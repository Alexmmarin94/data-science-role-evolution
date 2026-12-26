"""Build exactly one snapshot per UTC date. Only the aggregate JSON may leave data/."""

import argparse
import gzip
import json
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import polars as pl

from . import signals
from .details import detail_path, enrich
from .fetch import fetch, panel, read, snapshot
from .normalize import normalize


def counts(frame, key):
    return dict(sorted(Counter(frame[key].to_list()).items()))


def breakdown(frame):
    result = {}
    for (role,), subset in frame.group_by("role"):
        described = subset.filter(pl.col("description") != "")
        result[role] = {
            "ads": subset.height,
            "described": described.height,
            "skills": dict(
                Counter(s for group in described["skills"].to_list() for s in group)
            ),
            "tasks": dict(
                Counter(t for group in described["tasks"].to_list() for t in group)
            ),
        }
    return result


def analyze(boards, root, errors, day):
    coverage = {}
    records = []
    for b in boards:
        path = snapshot(root, b)
        status = coverage[b.key] = {"sector": b.sector}
        if not path.exists():
            status["status"] = errors.get(b.key, "missing")
            continue
        try:
            item = read(path)
            stamp = item["observed_at"]
            if stamp[:10] != day:
                status["status"] = "wrong_date"
                continue
            if b.source == "smartrecruiters":
                for job in item["jobs"]:
                    path = detail_path(root, b, job["id"])
                    if path.is_file():
                        job["detail_text"] = json.loads(path.read_text())
            rows = [normalize(b, j, stamp) for j in item["jobs"]]
        except (
            KeyError,
            AttributeError,
            TypeError,
            ValueError,
            OverflowError,
            EOFError,
            gzip.BadGzipFile,
        ):
            status["status"] = "invalid_data"
            continue
        status.update(
            status="ok", listed=len(rows), us_ads=0, described=0, candidates=0, roles={}
        )
        for row in rows:
            if row["evidence"]:
                records.append(row)
    if not records:
        raise RuntimeError("Zero US ads. Refusing to write an empty snapshot.")
    observations = (
        pl.DataFrame(records)
        .unique(["board", "job_id"], keep="last")
        .sort(["board", "job_id"])
    )
    # Preserve IDs in the private history. Collapse identical ads for metrics only.
    observations = observations.with_columns(
        (
            (pl.col("description") == "")
            | pl.struct("board", "content_hash").is_first_distinct()
        ).alias("canonical")
    )
    observations = signals.classify(observations)
    ads = observations.filter("canonical")
    for (key,), frame in ads.group_by("board"):
        coverage[key].update(
            us_ads=frame.height,
            described=int((frame["description"] != "").sum()),
            candidates=int(frame["candidate"].sum()),
            roles=breakdown(frame),
        )
    summary = {
        "boards": len(boards),
        "successful": sum(c["status"] == "ok" for c in coverage.values()),
        "with_us_ads": ads["board"].n_unique(),
        "sectors": ads["sector"].n_unique(),
        "listed": sum(c.get("listed", 0) for c in coverage.values()),
        "repeated_ids": len(records) - observations.height,
        "exact_duplicates": observations.height - ads.height,
        "us_ads": ads.height,
        "described": int((ads["description"] != "").sum()),
        "candidates": int(ads["candidate"].sum()),
        "by_title": int((ads["role"] != "Other").sum()),
        "tasks_outside_titles": ads.filter(
            (pl.col("role") == "Other") & pl.col("candidate")
        ).height,
    }
    report = {
        "date": day,
        "method": signals.VERSION,
        "summary": summary,
        "boards": coverage,
        "sectors": counts(ads, "sector"),
        "geography": counts(ads, "evidence"),
        "roles": breakdown(ads),
    }
    return observations, report


def persist(data, observations, report):
    day = report["date"]
    snapshots = data / "snapshots"
    reports = data / "reports"
    snapshots.mkdir(exist_ok=True, parents=True)
    reports.mkdir(exist_ok=True, parents=True)
    out = reports / f"{day}.json"
    if (
        out.exists()
        and json.loads(out.read_text())["summary"]["successful"]
        > report["summary"]["successful"]
    ):
        raise RuntimeError("A more complete report already exists for this day")
    temp = snapshots / f"{day}.tmp"
    observations.write_parquet(temp, compression="zstd")
    temp.replace(snapshots / f"{day}.parquet")
    # Views query local Parquet history without copying descriptions into DuckDB.
    with duckdb.connect(str(data / "observatory.duckdb")) as db:
        db.read_parquet(str(snapshots.resolve() / "*.parquet")).create_view(
            "observations", replace=True
        )
        db.execute("""
        CREATE OR REPLACE VIEW jobs AS
        SELECT board,job_id,min(observed_at) first_seen_at,max(observed_at) last_seen_at,
               count(*) observations,count(distinct content_hash) versions,
               arg_max(title,observed_at) title,arg_max(role,observed_at) AS latest_role
        FROM observations GROUP BY board,job_id
        """)
        db.execute(
            "CREATE OR REPLACE VIEW candidates AS SELECT * FROM observations WHERE canonical AND candidate"
        )
    tmp = out.with_suffix(".tmp")
    tmp.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    tmp.replace(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel", type=Path, default=Path("configs/boards.csv"))
    parser.add_argument("--data", type=Path, default=Path("data"))
    parser.add_argument(
        "--replay",
        type=lambda s: datetime.strptime(s, "%Y-%m-%d").date().isoformat(),
        help="Rebuild from the cached responses for a UTC date, without network",
    )
    args = parser.parse_args()
    boards = panel(args.panel)
    day = args.replay or datetime.now(UTC).date().isoformat()
    raw = args.data / "raw" / day
    errors = {} if args.replay else fetch(boards, raw)
    if not args.replay:
        enrich(boards, raw)
    observations, report = analyze(boards, raw, errors, day)
    persist(args.data, observations, report)
    summary = report["summary"]
    print(json.dumps(summary, indent=2))
    if summary["successful"] < 0.90 * summary["boards"]:
        sys.exit("Under 90% coverage. Snapshot kept locally. Publication blocked.")


if __name__ == "__main__":
    main()
