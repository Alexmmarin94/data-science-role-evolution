"""Public output consists only of known dimensions and integer counts."""

import json
from collections import Counter
from pathlib import Path

from observatory.signals import ROLES

from .language import CUES, PRIORITY, SKILLS
from .pipeline import FAMILIES, VERSION


def validate(metrics, coverage):
    def check(value):
        if not value:
            raise ValueError("Invalid semantic report")

    def counts(group, allowed, limit):
        check(isinstance(group, dict) and set(group) <= set(allowed))
        check(all(type(n) is int and 0 <= n <= limit for n in group.values()))

    check(set(metrics) == {"date", "version", "boards"})
    check(type(metrics["version"]) is int)
    check(metrics["version"] == VERSION and metrics["date"] == coverage["date"])
    check(set(metrics["boards"]) == set(coverage["boards"]))
    for key, b in metrics["boards"].items():
        source = coverage["boards"][key]
        check(set(b) == {"status", "roles"} and set(b["roles"]) <= FAMILIES)
        if source["status"] != "ok":
            check(b == {"status": "unavailable", "roles": {}})
            continue
        check(b["status"] == "ok")
        described = Counter()
        for role, group in b["roles"].items():
            check(set(group) == {"described", "with_duty", "tasks", "skills"})
            n = group["described"]
            check(type(n) is int and n > 0)
            check(type(group["with_duty"]) is int and 0 <= group["with_duty"] <= n)
            counts(group["tasks"], CUES, group["with_duty"])
            check(sum(group["tasks"].values()) >= group["with_duty"])
            check(set(group["skills"]) <= set(SKILLS))
            for labels in group["skills"].values():
                counts(labels, PRIORITY, n)
                check(sum(labels.values()) <= n)
            described[role if role in ROLES else "Other"] += n
        check(sum(described.values()) == source["described"])
        check(
            described
            == Counter({k: v["described"] for k, v in source["roles"].items()})
        )


def active(report):
    return {
        k for k, b in report["boards"].items() if b["status"] == "ok" and b["roles"]
    }


def totals(report, boards=None):
    counts = Counter()
    for key, board in report["boards"].items():
        if boards is not None and key not in boards:
            continue
        for role, group in board["roles"].items():
            counts[role, "ads"] += group["described"]
            counts[role, "with_duty"] += group["with_duty"]
            for task, n in group["tasks"].items():
                counts[role, task] += n
            for skill, labels in group["skills"].items():
                for label, n in labels.items():
                    counts[role, skill, label] += n
    return counts


DS = "Data science"


def comparison(before, after, snapshots=None):
    """Use only the intersection of boards with text on both dates."""
    if before["version"] != after["version"] or before["date"] >= after["date"]:
        raise ValueError("Expected distinct chronological dates with the same method")
    common = active(before) & active(after)
    if not common:
        raise ValueError("No common boards with text")
    series = [totals(report, common) for report in (before, after)]
    lines = [
        f"## Change since {before['date']}",
        "",
        (
            "Both dates have text from "
            f"{len(common)} common boards. Changes are percentage points (pp). DS rates use described Data science ads. Outside DS shares use all ads matched to the given activity. "
            "Hiring volume can change the mix of employers within this group."
        ),
        "",
        "| Measure | Earlier | Latest | Change |",
        "|---|---:|---:|---:|",
    ]

    def add(label, pairs):
        (a, n), (b, m) = pairs
        if min(n, m) < 20:
            return
        lines.append(
            f"| {label} | {a:,}/{n:,} | {b:,}/{m:,} | {100 * (b / m - a / n):+.1f} pp |"
        )

    if snapshots:
        old, new = snapshots
        if (old["date"], new["date"]) != (before["date"], after["date"]) or old[
            "method"
        ] != new["method"]:
            raise ValueError("Incompatible title snapshots")
        # Title shares use all US ads, including those without a description.
        panel = set.intersection(
            *[
                {k for k, b in snap["boards"].items() if b["status"] == "ok"}
                for snap in snapshots
            ]
        )
        lines[2] += (
            f" Title shares use all US listings from the {len(panel)} boards that responded on both dates."
        )
        for role in sorted(ROLES):
            add(
                role + " title share",
                [
                    (
                        sum(
                            snap["boards"][k]["roles"].get(role, {}).get("ads", 0)
                            for k in panel
                        ),
                        sum(snap["boards"][k]["us_ads"] for k in panel),
                    )
                    for snap in snapshots
                ],
            )
    for task in CUES:
        add("DS · " + task, [(c[DS, task], c[DS, "ads"]) for c in series])
        add(
            "Share of " + task + " outside DS",
            [
                (
                    sum(c[k, task] for k in FAMILIES - {DS}),
                    sum(c[k, task] for k in FAMILIES),
                )
                for c in series
            ],
        )
    for skill in SKILLS:
        pairs = [
            (c[DS, skill, "required"] + c[DS, skill, "qualification"], c[DS, "ads"])
            for c in series
        ]
        if any(n for n, _ in pairs):
            add("DS qualifications · " + skill, pairs)
    return lines


def contrasts(c):
    roles = [DS, "Machine learning", "AI engineering", "Data & product analytics"]
    roles = [r for r in roles if c[r, "ads"] >= 20]
    if len(roles) < 2:
        return []
    lines = [
        "## How profiles differ",
        "",
        "Shares use described ads within each title family. Skills combine requirements and qualifications, including alternatives. Duties use the semantic classifier.",
        "",
        "| Signal | " + " | ".join(f"{r} ({c[r, 'ads']:,})" for r in roles) + " |",
        "|---|" + "---:|" * len(roles),
    ]
    for kind, fields in [
        ("Skill", ["Python", "SQL", "Statistics", "Machine learning", "LLMs"]),
        ("Duty", list(CUES)),
    ]:
        for name in fields:
            cells = []
            for r in roles:
                n = (
                    c[r, name, "required"] + c[r, name, "qualification"]
                    if kind == "Skill"
                    else c[r, name]
                )
                cells.append(f"{n / c[r, 'ads']:.1%}")
            lines.append(f"| {kind} · {name} | " + " | ".join(cells) + " |")
    return [*lines, ""]


def markdown(report, previous=None, snapshots=None):
    day = report["date"]
    c = totals(report)
    n = sum(c[k, "ads"] for k in FAMILIES)
    matched = sum(c[k, "with_duty"] for k in FAMILIES)
    outside = sum(c[k, "with_duty"] for k in FAMILIES - set(ROLES))
    lines = [
        f"# Data science work in US job ads · {day}",
        "",
        (
            f"**{matched:,} of {n:,} described ads** contain a likely responsibility in one or more tracked areas. "
            f"**{outside:,}** of these have titles outside the original 11 families. "
            "Examples of adjacent work include dashboard reporting and data engineering. "
            "These overlaps alone cannot establish that jobs have moved."
        ),
        "",
        f"[Download the interactive comparison in Spanish](https://raw.githubusercontent.com/Alexmmarin94/data-science-role-evolution/history/semantic/compare.html) · [Counts by board]({day}.json) · [Method and caveats](https://github.com/Alexmmarin94/data-science-role-evolution/blob/main/SEMANTICS.md)",
        "",
        *contrasts(c),
        "## Where the work appears",
        "",
        (
            "Counts are distinct ads per activity. One ad can include several activities. "
            "The last column is the largest family outside Data science by count."
        ),
        "",
        "| Responsibility | Data science | Other titles | Largest other family |",
        "|---|---:|---:|---|",
    ]
    for task in CUES:
        best = max(sorted(FAMILIES - {DS}), key=lambda k: c[k, task])
        text = f"{best} ({c[best, task]:,})" if c[best, task] else "—"
        lines.append(
            f"| {task} | {c[DS, task]:,} | {sum(c[k, task] for k in FAMILIES - {DS}):,} | {text} |"
        )
    lines.extend(
        [
            "",
            "## Responsibilities by title",
            "",
            "| Title family | Described | Matched ads | Leading activities (ads) |",
            "|---|---:|---:|---|",
        ]
    )
    for role in sorted(FAMILIES, key=lambda k: (-c[k, "ads"], k)):
        if not c[role, "ads"]:
            continue
        top = sorted((t for t in CUES if c[role, t]), key=lambda k: -c[role, k])[:3]
        items = ", ".join(f"{t} ({c[role, t]})" for t in top) or "—"
        lines.append(
            f"| {role} | {c[role, 'ads']:,} | {c[role, 'with_duty']:,} | {items} |"
        )
    lines.extend(
        [
            "",
            "## Skills in Data science titles",
            "",
            (
                f"Each skill is counted once per ad across {c[DS, 'ads']:,} descriptions. "
                "Required indicates explicit language or a minimum requirements section. "
                "Qualifications can include alternatives. Work indicates use on the job. Mentions lack clear context."
            ),
            "",
            "| Skill | Required | Qualification | Preferred | Work | Mention |",
            "|---|---:|---:|---:|---:|---:|",
        ]
    )
    order = ("required", "qualification", "preferred", "work", "mention")
    for skill in sorted(SKILLS, key=lambda s: -sum(c[DS, s, lbl] for lbl in order)):
        if any(c[DS, skill, lbl] for lbl in order):
            lines.append(
                f"| {skill} | "
                + " | ".join(str(c[DS, skill, lbl]) for lbl in order)
                + " |"
            )
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            (
                "English-language rules and local MiniLM similarity scores produce exploratory labels. "
                "SmartRecruiters text is available only for matching titles. This panel overrepresents technology employers. "
                "Counts refer to open listings and can include the same ad on successive dates."
            ),
            "",
        ]
    )
    if previous:
        lines.extend(comparison(previous, report, snapshots))
    else:
        lines.append(
            "This date is the baseline. Change estimates require a second comparable snapshot."
        )
    return "\n".join(lines) + "\n"


def interactive(report):
    """Populate an offline chart from fixed labels and aggregate counts only."""
    c = totals(report)
    profiles = {
        role: {
            "n": c[role, "ads"],
            "tasks": {task: c[role, task] for task in CUES},
            "skills": {
                skill: {label: c[role, skill, label] for label in PRIORITY}
                for skill in SKILLS
            },
        }
        for role in sorted(FAMILIES)
        if c[role, "ads"]
    }
    template = Path(__file__).with_name("compare.html").read_text()
    data = json.dumps(profiles, separators=(",", ":")).replace("<", r"\u003c")
    return template.replace("__PROFILES__", data).replace("__DAY__", report["date"])


def publish(data, day, destination):
    from observatory.fetch import panel
    from observatory.publish import validate as validate_coverage

    # Compare against the actual public snapshot. Never combine unrelated runs.
    coverage = json.loads((destination / f"{day}.json").read_text())
    local = json.loads((data / "reports" / f"{day}.json").read_text())
    for item in (coverage, local):
        validate_coverage(item, panel("configs/boards.csv"), day)
    if coverage != local:
        print("Skipping semantic publication. The retained daily snapshot differs.")
        return
    report = json.loads((data / "semantic" / f"{day}.json").read_text())
    validate(report, coverage)
    folder = destination / "semantic"
    folder.mkdir(exist_ok=True)
    target = folder / f"{day}.json"
    past = sorted(p for p in folder.glob("????-??-??.json") if p.stem < day)
    previous, snapshots = None, None
    for p in past:
        candidate = json.loads(p.read_text())
        if candidate["version"] == VERSION and active(candidate) & active(report):
            original = json.loads((destination / p.name).read_text())
            if original["method"] != coverage["method"]:
                continue
            validate(candidate, original)
            previous, snapshots = candidate, (original, coverage)
            break
    text = markdown(report, previous, snapshots)
    target.write_text(json.dumps(report, sort_keys=True, separators=(",", ":")) + "\n")
    if target == max(folder.glob("????-??-??.json")):
        (folder / "README.md").write_text(text)
        (folder / "compare.html").write_text(interactive(report))
