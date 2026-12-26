"""Private per-ad evidence and mergeable public counts for the same observation."""

import json
import re
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

import polars as pl

from observatory.signals import ROLES, without_templates

from .language import extract
from .model import accepted, classify

# Preserve all v1 title labels. Split the residual group only for attribution.
ADJACENT = {
    "Software engineering": r"software|full.stack|back.end|front.end|developer|platform engineer|site reliability|infrastructure engineer",
    "Product management": r"product manager|product (?:lead|management|owner)|director of product|product,",
    "Marketing & growth": r"marketing|growth|acquisition|media buyer|campaign",
    "Research & science": r"research|scientist|statistician|economist|biostatistic",
    "Operations & strategy": r"operations|strategy|business analyst|insights|finance|planning",
    "Other engineering": r"engineer|architect",
}
FAMILIES = set(ROLES) | set(ADJACENT) | {"Other"}
VERSION = 1


def family(role, title):
    if role != "Other":
        return role
    return next(
        (
            name
            for name, pattern in ADJACENT.items()
            if re.search(pattern, title, re.IGNORECASE)
        ),
        "Other",
    )


def parse_board(rows):
    cleaned = without_templates([r[-1] for r in rows])
    return [
        (b, i, family(role, title), *extract(text))
        for (b, i, title, role, _), text in zip(rows, cleaned, strict=True)
    ]


def parse(frame):
    selected = frame.filter(pl.col("canonical") & pl.col("description").ne(""))
    groups = selected.select(
        "board", "job_id", "title", "role", "description"
    ).partition_by("board")
    with ProcessPoolExecutor(max_workers=3, mp_context=get_context("spawn")) as workers:
        return [
            row
            for result in workers.map(parse_board, (g.rows() for g in groups))
            for row in result
        ]


def increment(container, label):
    container[label] = container.get(label, 0) + 1


def aggregate(rows, scores, coverage, day):
    boards = {
        key: {"status": "ok" if b["status"] == "ok" else "unavailable", "roles": {}}
        for key, b in coverage.items()
    }
    audit = []
    for board, job_id, role, skills, pairs in rows:
        group = boards[board]["roles"].setdefault(
            role, {"described": 0, "with_duty": 0, "tasks": {}, "skills": {}}
        )
        group["described"] += 1
        for skill, kind in skills.items():
            increment(group["skills"].setdefault(skill, {}), kind)
        found = set()
        for task, text in pairs:
            score = scores[(task, text)]
            match = accepted(task, text, score)
            if match:
                found.add(task)
            audit.append(
                {
                    "board": board,
                    "job_id": job_id,
                    "family": role,
                    "task": task,
                    "evidence": text,
                    "positive": score[0],
                    "negative": score[1],
                    "accepted": match,
                }
            )
        if found:
            group["with_duty"] += 1
            for task in found:
                increment(group["tasks"], task)
    return {"date": day, "version": VERSION, "boards": boards}, audit


def run(data, day):
    from .encoder import Encoder
    from .report import validate

    frame = pl.read_parquet(data / "snapshots" / f"{day}.parquet")
    coverage = json.loads((data / "reports" / f"{day}.json").read_text())
    rows = parse(frame)
    pairs = {pair for row in rows for pair in row[-1]}
    print(
        f"Analyzing {len(pairs):,} distinct candidate clauses across {len(rows):,} descriptions",
        flush=True,
    )
    scores = classify(pairs, Encoder(data / "minilm"))
    metrics, audit = aggregate(rows, scores, coverage["boards"], day)
    validate(metrics, coverage)
    out = data / "semantic"
    out.mkdir(exist_ok=True, parents=True)
    pl.DataFrame(audit).write_parquet(out / f"{day}.evidence.parquet")
    surface = [
        {"board": b, "job_id": i, "family": role, "skill": s, "context": c}
        for b, i, role, skills, _ in rows
        for s, c in skills.items()
    ]
    pl.DataFrame(surface).write_parquet(out / f"{day}.skills.parquet")
    (out / f"{day}.json").write_text(
        json.dumps(metrics, sort_keys=True, separators=(",", ":")) + "\n"
    )
    print(f"Saved private evidence and validated aggregates under {out}")
