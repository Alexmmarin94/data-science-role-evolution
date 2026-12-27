"""Allow only aggregate counts and known dimension labels on the history branch."""

import json
import sys
from datetime import date
from pathlib import Path

from .fetch import panel
from .signals import ROLES, TASKS, TERMS, VERSION


def validate(r, boards, day):
    labels = set(ROLES) | {"Other"}

    def check(value):
        if not value:
            raise ValueError("Invalid public aggregate report")

    def counts(values, allowed):
        check(set(values) <= allowed)
        check(all(type(n) is int and n >= 0 for n in values.values()))

    check(
        set(r)
        == {"date", "method", "summary", "boards", "geography", "roles", "sectors"}
    )
    check(r["date"] == day and r["method"] == VERSION)
    counts(
        r["summary"],
        {
            "boards",
            "successful",
            "with_us_ads",
            "sectors",
            "listed",
            "repeated_ids",
            "exact_duplicates",
            "us_ads",
            "described",
            "candidates",
            "by_title",
            "tasks_outside_titles",
        },
    )
    counts(r["geography"], {"country", "country_text", "place"})
    counts(r["sectors"], {b.sector for b in boards})
    check(set(r["boards"]) == {b.key for b in boards})

    def validate_roles(roles):
        check(set(roles) <= labels)
        for row in roles.values():
            counts(row["tasks"], set(TASKS))
            counts(row["skills"], set(TERMS))
            counts(
                {k: v for k, v in row.items() if k not in ("skills", "tasks")},
                {"ads", "described"},
            )

    validate_roles(r["roles"])
    for board in boards:
        entry = r["boards"][board.key]
        check(entry["sector"] == board.sector)
        status = entry["status"]
        if status == "ok":
            validate_roles(entry["roles"])
            counts(
                {
                    k: v
                    for k, v in entry.items()
                    if k not in ("status", "roles", "sector")
                },
                {"listed", "us_ads", "described", "candidates"},
            )
            check(sum(v["ads"] for v in entry["roles"].values()) == entry["us_ads"])
        else:
            check(set(entry) == {"sector", "status"})
            # Avoid exposing exception strings, even if a future adapter changes.
            entry["status"] = "unavailable"
    successful = sum(e["status"] == "ok" for e in r["boards"].values())
    check(successful == r["summary"]["successful"] and successful >= len(boards) * 0.9)
    check(
        sum(r["sectors"].values())
        == sum(r["geography"].values())
        == r["summary"]["us_ads"]
        == sum(e.get("us_ads", 0) for e in r["boards"].values())
        == sum(e["ads"] for e in r["roles"].values())
    )


def overview(report):
    """Render the latest aggregate snapshot for readers on GitHub."""
    day = report["date"]
    s = report["summary"]
    lines = [
        "# US job postings · " + day,
        "",
        (
            f"**{s['us_ads']:,} ads** across **{s['with_us_ads']:,} hiring boards** and **{s['sectors']} sectors**. "
            f"{s['successful']}/{s['boards']} boards responded successfully."
        ),
        "",
        (
            f"{s['by_title']:,} ads matched a role family by title. Another {s['tasks_outside_titles']:,} "
            "ads mentioned a tracked activity under a different title. These are leads for review."
        ),
        "",
        (
            "[Data Science Atlas](atlas/) · [Text signals](semantic/) · "
            f"[Download counts by board and role]({day}.json) · "
            "[Methods and code](https://github.com/Alexmmarin94/data-science-role-evolution/tree/main)"
        ),
        "",
        "## Title families",
        "",
        "| Family | US ads | With text | Most frequent skill mentions (ads) |",
        "|---|---:|---:|---|",
    ]
    for label, group in sorted(
        report["roles"].items(), key=lambda item: -item[1]["ads"]
    ):
        if label == "Other":
            continue
        ordered = sorted(group["skills"].items(), key=lambda x: (-x[1], x[0]))[:3]
        top = ", ".join(f"{term} ({n:,})" for term, n in ordered) or "—"
        lines.append(f"| {label} | {group['ads']:,} | {group['described']:,} | {top} |")
    lines.extend(
        [
            "",
            "## Sector coverage",
            "",
            "| Sector | Boards with US ads | US ads | Title matches |",
            "|---|---:|---:|---:|",
        ]
    )
    for sector, total in sorted(report["sectors"].items(), key=lambda x: -x[1]):
        entries = [
            b
            for b in report["boards"].values()
            if b["sector"] == sector and b.get("us_ads")
        ]
        title_matches = sum(
            b["us_ads"] - b["roles"].get("Other", {}).get("ads", 0) for b in entries
        )
        lines.append(f"| {sector} | {len(entries)} | {total:,} | {title_matches:,} |")
    lines.extend(
        [
            "",
            "## Reading the numbers",
            "",
            (
                f"Of the {s['us_ads']:,} US ads, {s['described']:,} had text for analysis. "
                "SmartRecruiters text is requested only for matching titles. A mention may be optional or incidental."
            ),
            "",
            (
                "These are open listings in a selected panel. An ad can appear on multiple days. "
                "Compare common boards and method versions across dates. Avoid summing days or extrapolating to national hiring."
            ),
            "",
        ]
    )
    return "\n".join(lines)


def publish(day, destination):
    day = date.fromisoformat(day).isoformat()
    report = json.loads(Path("data/reports", day + ".json").read_text())
    validate(report, panel("configs/boards.csv"), day)
    target = Path(destination) / f"{day}.json"
    if (
        target.exists()
        and json.loads(target.read_text())["summary"]["successful"]
        >= report["summary"]["successful"]
    ):
        print("Keeping the first snapshot with equal or higher coverage.")
        return
    (Path(destination) / "README.md").write_text(overview(report))
    target.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    publish(*sys.argv[1:])
