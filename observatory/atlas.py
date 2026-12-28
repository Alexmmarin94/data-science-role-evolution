"""Publish the work-first series using only validated aggregate counts."""

import argparse
import json
from datetime import date
from pathlib import Path

from app.trend_data import check_topics

from .cohort import (
    AREAS,
    LEVELS,
    OCCUPATIONS,
    OTHER,
    SUPPORTING,
    VERSION,
    eligible,
    empty,
    extract_day,
)
from .concepts import TERMS
from .fetch import panel
from .publish import validate as validate_coverage
from .topics import TOPICS


def check(ok):
    if not ok:
        raise ValueError("Invalid work-based aggregate")


def validate(report, coverage):
    check(set(report) == {"version", "date", "boards"})
    check(
        report["date"] == coverage["date"]
        and date.fromisoformat(report["date"]).isoformat() == report["date"]
    )
    check(type(report["version"]) is int and report["version"] == VERSION)
    described = eligible(coverage)
    check(report["boards"].keys() == described.keys())
    allowed = {
        "titles": set(OCCUPATIONS) | {OTHER},
        "areas": set(AREAS) | SUPPORTING,
        "mentions": TERMS,
        "inferred": set(TOPICS),
        "requested": TERMS,
        "preferred": TERMS,
    }
    allowed["links"] = {
        f"{area}|{title}" for area in allowed["areas"] for title in allowed["titles"]
    }
    for key, board in report["boards"].items():
        check(set(board) == {"text", *LEVELS})
        check(type(board["text"]) is int and board["text"] == described[key])
        for level in LEVELS:
            g = board[level]
            check(set(g) == {"n", *allowed})
            n = g["n"]
            check(type(n) is int and 0 <= n <= board["all"]["n"] <= board["text"])
            for field, labels in allowed.items():
                check(isinstance(g[field], dict) and set(g[field]) <= labels)
                for label, num in g[field].items():
                    check(type(num) is int and 0 < num <= n)
                    full = board["all"][field].get(label, 0)
                    check(0 <= full - num <= board["all"]["n"] - n)
            check(sum(g["titles"].values()) == n)
            check(sum(g["areas"].get(area, 0) for area in AREAS) >= n)
            for area in allowed["areas"]:
                check(
                    sum(
                        num for k, num in g["links"].items() if k.startswith(area + "|")
                    )
                    == g["areas"].get(area, 0)
                )
            for title in g["titles"]:
                counts = {
                    a: g["links"].get(f"{a}|{title}", 0) for a in allowed["areas"]
                }
                check(
                    max(counts.values())
                    <= g["titles"][title]
                    <= sum(counts[a] for a in AREAS)
                )
            check(all(k.split("|")[1] in g["titles"] for k in g["links"]))
            check_topics(g)


def series(reports):
    ordered = sorted(reports, key=lambda r: r["date"])
    check(len({r["date"] for r in ordered}) == len(ordered) > 0)
    check(all(r["version"] == VERSION for r in ordered))
    common = set.intersection(*(set(r["boards"]) for r in ordered))
    check(common)
    days = []
    for report in ordered:
        # Keep the original total even when a later outage shrinks the panel.
        observed = report["boards"].values()
        boards = [report["boards"][b] for b in sorted(common)]
        day = {
            "date": report["date"],
            "text": sum(b["text"] for b in boards),
            "active": sum(bool(b["text"]) for b in boards),
            "observed": {
                "boards": len(observed),
                "text": sum(b["text"] for b in observed),
                **{level: sum(b[level]["n"] for b in observed) for level in LEVELS},
            },
        }
        for level in LEVELS:
            total = empty()
            for b in boards:
                counts = b[level]
                total["n"] += counts["n"]
                for key in (
                    "titles",
                    "areas",
                    "links",
                    "mentions",
                    "inferred",
                    "requested",
                    "preferred",
                ):
                    total[key].update(counts[key])
            day[level] = total
        days.append(day)
    return {"version": VERSION, "panel": len(common), "days": days}


def dump(path, report):
    path.write_text(json.dumps(report, sort_keys=True, separators=(",", ":")) + "\n")


def publish(data, day, destination, panel_path="configs/boards.csv"):
    from app.render import offline

    source = json.loads((destination / f"{day}.json").read_text())
    local = json.loads((data / "reports" / f"{day}.json").read_text())
    for item in (source, local):
        validate_coverage(item, panel(panel_path), day)
    if source != local:
        print("Keeping the original daily observation. Different capture skipped.")
        return
    report = json.loads((data / "atlas" / f"{day}.json").read_text())
    validate(report, source)
    folder = destination / "atlas"
    folder.mkdir(exist_ok=True)
    daily = [report]
    for path in sorted(folder.glob("????-??-??.json")):
        if path.stem == day:
            continue
        old = json.loads(path.read_text())
        if old["version"] != VERSION:
            continue
        original = json.loads((destination / path.name).read_text())
        if original["method"] != source["method"]:
            continue
        check(path.stem == original["date"])
        validate(old, original)
        daily.append(old)
    timeline = series(daily)
    page = offline(timeline)
    dump(folder / f"{day}.json", report)
    dump(folder / "series.json", timeline)
    (folder / "atlas.html").write_text(page)
    write_summary(folder, timeline)


def write_summary(folder, timeline):
    latest = timeline["days"][-1]
    group = latest["all"]
    top = sorted(
        (t for t in group["titles"] if t != OTHER),
        key=lambda t: (-group["titles"][t], t),
    )
    lines = [
        "# Data Science Atlas · " + latest["date"],
        "",
        f"**{group['n']:,}** open listings matched data science work among {latest['text']:,} descriptions from {latest['active']:,} US hiring boards. Titles are read after selection.",
        "",
        "[Open Role Atlas](https://alexmmarin94-data-science-role-evolutio-appstreamlit-app-snijga.streamlit.app/) · [Download the interactive report](https://raw.githubusercontent.com/Alexmmarin94/data-science-role-evolution/history/atlas/atlas.html) · [Time series](series.json) · [Method](https://github.com/Alexmmarin94/data-science-role-evolution/blob/main/ATLAS.md)",
        "",
        "## Open jobs over time",
        "",
        f"Compare the same {timeline['panel']:,} boards across dates. Each ad counts once on each date it remains open. The last column also includes boards that only responded on some dates.",
        "",
        "| Date (UTC) | Open jobs on common boards | Open jobs on all reporting boards |",
        "|---|---:|---:|",
        *(
            f"| {d['date']} | {d['all']['n']:,} | {d['observed']['all']:,} |"
            for d in reversed(timeline["days"])
        ),
        "",
        "## Latest titles",
        "",
        "| Normalized title | Listings | Share |",
        "|---|---:|---:|",
    ]
    for title in [*top, OTHER]:
        n = group["titles"].get(title, 0)
        if n:
            lines.append(f"| {title} | {n:,} | {n / group['n']:.1%} |")
    lines += [
        "",
        "The sample includes overlapping types of work. Counts cannot establish an occupation change for an individual employer or worker.",
        "",
    ]
    if "new" in latest:
        lines[6:6] = [
            "## New jobs by day",
            "",
            "Count each listing when first observed. The initial capture establishes the baseline. Publication can precede discovery. [Download the daily series with new jobs and skills by title](hiring.json).",
            "",
            "| Date (UTC) | First appearances |",
            "|---|---:|",
            *(
                f"| {d['date']} | {d['new']['all']['n'] if d['new'] else 'Baseline'} |"
                for d in reversed(timeline["days"])
            ),
            "",
        ]
    (folder / "README.md").write_text("\n".join(lines))


def run(data, day):
    coverage = json.loads((data / "reports" / f"{day}.json").read_text())
    check(coverage["date"] == day)
    selected = []
    report = extract_day(data, coverage, selected)
    validate(report, coverage)
    (data / "atlas").mkdir(exist_ok=True)
    dump(data / "atlas" / f"{day}.json", report)
    # Private input for first-seen attribution. Only aggregates can be published.
    dump(data / "atlas" / f"{day}.selected.json", selected)
    print("Selected", series([report])["days"][0]["all"]["n"], "listings by work")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("day", type=lambda s: date.fromisoformat(s).isoformat())
    cli.add_argument("--data", type=Path, default=Path("data"))
    cli.add_argument("--publish", type=Path)
    cli.add_argument("--panel", default="configs/boards.csv")
    args = cli.parse_args()
    if args.publish:
        publish(args.data, args.day, args.publish, args.panel)
    else:
        run(args.data, args.day)
