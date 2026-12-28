"""Count first appearances without publishing identifiers or adding daily stocks."""

import argparse
import hashlib
import json
import struct
from collections import Counter
from datetime import date
from pathlib import Path

import polars as pl

from app.render import offline
from app.trend_data import checked_hiring

from .atlas import check, dump, series, validate, write_summary
from .cohort import LEVELS, VERSION, empty, record

# Store one aggregate Bloom bitmap per observation across the whole panel.
# Its bits carry no title, skill, board label, individual digest or raw ID.
# At most 20/128 of the bits can be set. A hit can very rarely suppress a new ad.
PROBES = 20


def buckets(board, namespace, value):
    data = json.dumps([board, namespace, value], separators=(",", ":")).encode()
    return struct.unpack("<20I", hashlib.shake_256(data).digest(PROBES * 4))


def contains(mask, probes):
    bits = len(mask) * 8
    for value in probes:
        byte, bit = divmod(value % bits, 8)
        if not (mask[byte] & (1 << bit)):
            return False
    return True


def bitmap(keys):
    output = bytearray(max(2048, len(keys) * 16))
    for probes in keys:
        for index in probes:
            byte, bit = divmod(index % (len(output) * 8), 8)
            output[byte] |= 1 << bit
    return bytes(output)


def arrivals(rows, masks):
    """Test both keys against all earlier days, including non-canonical IDs."""
    fresh = set()
    additions = set()
    for board, job_id, fingerprint, has_text, canonical in rows:
        keys = [buckets(board, "id", job_id)]
        if has_text:
            keys.append(buckets(board, "content", fingerprint))
        missing = [k for k in keys if not any(contains(m, k) for m in masks)]
        additions.update(missing)
        if masks and canonical and has_text and len(keys) == len(missing):
            fresh.add((board, job_id))
    return fresh, bitmap(additions)


def qualifications(skills, title):
    return [
        f"{s}|{title}"
        for s, kind in skills.items()
        if kind in ("required", "qualification")
    ]


def tally(selected, fresh, opened):
    """Build board-level counts so every date can use the same reporting panel."""
    by_board = {}
    seen = set()
    for ad in selected:
        b, title = ad["board"], ad["title"]
        key = b, ad["job_id"]
        check(key not in seen and b in opened["boards"])
        seen.add(key)
        if b not in by_board:
            by_board[b] = {
                level: {"openSkills": Counter(), "newSkills": Counter(), "new": empty()}
                for level in LEVELS
            }
        for level in LEVELS:
            if level == "junior" and not ad["junior"]:
                continue
            group = by_board[b][level]
            links = qualifications(ad["skills"], title)
            group["openSkills"].update(links)
            if key in fresh:
                group["newSkills"].update(links)
                record(group["new"], title, ad["areas"], ad["skills"])
                group["new"]["inferred"].update(ad["topics"])
    check(len(seen) == sum(b["all"]["n"] for b in opened["boards"].values()))
    return by_board


def verify_links(links, group):
    totals = Counter()
    for label, n in links.items():
        skill, title = label.split("|")
        check(type(n) is int and 0 < n <= group["titles"].get(title, 0))
        totals[skill] += n
    check(dict(totals) == group["requested"])


def validate_counts(counts, opened, coverage):
    check(set(counts) == {b for b, v in opened["boards"].items() if v["all"]["n"]})
    boards = {}
    for board, live in opened["boards"].items():
        target = boards[board] = {"text": live["text"]}
        if board not in counts:
            target.update({k: empty() for k in LEVELS})
            continue
        row = counts[board]
        check(set(row) == set(LEVELS))
        for level, group in row.items():
            check(set(group) == {"openSkills", "newSkills", "new"})
            new = target[level] = group["new"]
            check(new["n"] <= live[level]["n"])
            verify_links(group["openSkills"], live[level])
            verify_links(group["newSkills"], new)
            check(Counter(group["newSkills"]) <= Counter(group["openSkills"]))
            for field in empty().keys() - {"n"}:
                check(Counter(new[field]) <= Counter(live[level][field]))
    validate({**opened, "boards": boards}, coverage)
    return boards


def load(path):
    return json.loads(path.read_text())


def enrich(timeline, folder, records):
    panel = set.intersection(*(set(report["boards"]) for report in records))
    check(len(panel) == timeline["panel"])
    for i, (day, opened) in enumerate(zip(timeline["days"], records, strict=True)):
        stamp = day["date"]
        check(stamp == opened["date"])
        counts = load(folder / "intake" / f"{stamp}.json")
        boards = validate_counts(counts, opened, load(folder.parent / f"{stamp}.json"))
        current = {b: boards[b] for b in panel}
        new = series([{**opened, "boards": current}])["days"][0]
        for level in LEVELS:
            for dest, key in [(day, "openSkills"), (new, "newSkills")]:
                skills = Counter()
                for b in panel & counts.keys():
                    skills.update(counts[b][level][key])
                verify_links(skills, dest[level])
                dest[level]["titleSkills"] = skills
        if not i:
            check(new["all"]["n"] == 0)
        day["new"] = {level: new[level] for level in LEVELS} if i else None
    return timeline


def index_day(data, folder, stamp, earlier):
    opened = load(folder / f"{stamp}.json")
    coverage = load(folder.parent / f"{stamp}.json")
    validate(opened, coverage)
    private = load(data / "atlas" / f"{stamp}.json")
    # Independent historical captures can differ in non-matching descriptions.
    for b, row in opened["boards"].items():
        check(all(private["boards"][b][k] == row[k] for k in LEVELS))
    target = folder / "intake"
    target.mkdir(exist_ok=True)
    masks = []
    for day in earlier:
        mask = (target / f"{day}.bin").read_bytes()
        check(len(mask) >= 2048 and len(mask) % 16 == 0)
        masks.append(mask)
    frame = pl.read_parquet(
        data / "snapshots" / f"{stamp}.parquet",
        columns=["board", "job_id", "content_hash", "description", "canonical"],
    )
    rows = frame.filter(pl.col("board").is_in(list(opened["boards"]))).select(
        "board", "job_id", "content_hash", pl.col("description").ne(""), "canonical"
    )
    fresh, mask = arrivals(rows.iter_rows(), masks)
    selected = load(data / "atlas" / f"{stamp}.selected.json")
    counts = tally(selected, fresh, opened)
    validate_counts(counts, opened, coverage)
    dump(target / f"{stamp}.json", counts)
    (target / f"{stamp}.bin").write_bytes(mask)


def publish(data, destination, stamp, *, backfill=False):
    folder = destination / "atlas"
    timeline = load(folder / "series.json")
    dates = [d["date"] for d in timeline["days"]]
    if not (folder / f"{stamp}.json").exists():
        return
    check(stamp == dates[-1] and timeline["version"] == VERSION)
    if not backfill and (folder / "intake" / f"{stamp}.json").exists():
        # A second capture on the same UTC date must never change first sightings.
        return
    for i, day in enumerate(dates):
        if backfill or day == stamp:
            index_day(data, folder, day, dates[:i])
    reports = [load(folder / f"{day}.json") for day in dates]
    enriched = enrich(timeline, folder, reports)
    page = offline(checked_hiring(enriched))
    dump(folder / "hiring.json", enriched)
    (folder / "atlas.html").write_text(page)
    write_summary(folder, enriched)
    for day in enriched["days"]:
        print(day["date"], "new", day["new"]["all"]["n"] if day["new"] else "baseline")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("day", type=lambda s: date.fromisoformat(s).isoformat())
    cli.add_argument("destination", type=Path)
    cli.add_argument("--data", type=Path, default=Path("data"))
    cli.add_argument("--backfill", action="store_true")
    args = cli.parse_args()
    publish(args.data, args.destination, args.day, backfill=args.backfill)
