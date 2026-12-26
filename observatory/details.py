"""Retrieve only job requirements and responsibilities for matching SmartRecruiters titles."""

import json
import re
import ssl
from concurrent.futures import ThreadPoolExecutor

import httpx
import polars as pl

from .fetch import FeedError, Throttle, read, request, snapshot
from .normalize import clean, strip_html
from .signals import ROLES, matches


def detail_path(root, board, job_id):
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", str(job_id)):
        raise ValueError("Invalid posting ID")
    return root / "details" / board.board / (str(job_id) + ".json")


def load_detail(client, throttle, root, item):
    board, job_id = item
    path = detail_path(root, board, job_id)
    if path.exists():
        return True
    url = (
        f"https://api.smartrecruiters.com/v1/companies/{board.board}/postings/{job_id}"
    )
    try:
        job = request(client, url, throttle)
        if str(job["id"]) != str(job_id):
            return False
        sections = job["jobAd"]["sections"]
        text = clean(
            " ".join(
                strip_html((sections.get(k) or {}).get("text"))
                for k in ("jobDescription", "qualifications")
            )
        )
        if not text:
            return False
    except (FeedError, ValueError, TypeError, KeyError, AttributeError):
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(text))
    tmp.replace(path)
    return True


def enrich(boards, root):
    lookup = {b.key: b for b in boards if b.source == "smartrecruiters"}
    items = []
    for b in lookup.values():
        path = snapshot(root, b)
        if path.exists():
            items.extend(
                (b.key, j["id"], clean(j.get("name"))) for j in read(path)["jobs"]
            )
    if not items:
        return
    frame = pl.DataFrame(items, schema=["board", "id", "title"], orient="row")
    selected = frame.filter(
        pl.any_horizontal(matches("title", p) for p in ROLES.values())
    )
    targets = [(lookup[key], job_id) for key, job_id, _ in selected.iter_rows()]
    limit = Throttle()
    with (
        httpx.Client(
            verify=ssl.create_default_context(),
            timeout=30,
            headers={"User-Agent": "DS-Role-Observatory/0.1 (job market research)"},
        ) as client,
        ThreadPoolExecutor(max_workers=3) as pool,
    ):
        ok = sum(pool.map(lambda item: load_detail(client, limit, root, item), targets))
    print(f"SmartRecruiters details: {ok}/{len(targets)}", flush=True)
