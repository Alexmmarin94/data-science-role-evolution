"""One JSON feed per board, with bounded parallelism and per-host throttling."""

import csv
import gzip
import json
import re
import ssl
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from threading import Lock

import httpx

URLS = {
    "smartrecruiters": "https://api.smartrecruiters.com/v1/companies/{}/postings?country=us&limit=100",
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{}/jobs?content=true",
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{}",
    "lever": "https://api.lever.co/v0/postings/{}?mode=json",
}


@dataclass(frozen=True)
class Board:
    source: str
    board: str
    sector: str

    @property
    def key(self):
        return f"{self.source}/{self.board}"

    @property
    def url(self):
        return URLS[self.source].format(self.board)


def panel(path):
    with open(path, newline="", encoding="utf-8") as f:
        boards = [Board(**row) for row in csv.DictReader(f)]
    if not boards or len({b.key for b in boards}) != len(boards):
        raise ValueError("Empty panel or duplicate board")
    for b in boards:
        if (
            b.source not in URLS
            or not re.fullmatch(r"[a-zA-Z0-9_-]+", b.board)
            or not b.sector
        ):
            raise ValueError(b)
    return boards


class Throttle:
    def __init__(self):
        self.lock = Lock()
        self.after = 0

    def wait(self):
        with self.lock:
            time.sleep(max(0, self.after - time.monotonic()))
            self.after = time.monotonic() + 1

    def pause(self, seconds):
        with self.lock:
            self.after = max(self.after, time.monotonic() + seconds)


def snapshot(root, board):
    return root / (board.key + ".json.gz")


def read(path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)


class FeedError(Exception):
    pass


def request(client, url, throttle):
    for attempt in range(3):
        throttle.wait()
        try:
            r = client.get(url)
        except httpx.TransportError as exc:
            if attempt == 2:
                raise FeedError(type(exc).__name__) from exc
            time.sleep(2 ** (attempt + 1))
            continue
        if r.status_code == 429:
            delay = r.headers.get("retry-after", "60")
            if delay.isdigit():
                seconds = int(delay)
            else:
                try:
                    seconds = parsedate_to_datetime(delay).timestamp() - time.time()
                except (ValueError, TypeError):
                    seconds = 60
            throttle.pause(max(1, seconds))
        if r.status_code in (408, 500, 502, 503, 504) and attempt < 2:
            time.sleep(2 ** (attempt + 1))
            continue
        if r.status_code != 200:
            raise FeedError(f"http_{r.status_code}")
        return r.json()


def get_jobs(client, board, throttle):
    data = request(client, board.url, throttle)
    match board.source:
        case "lever":
            jobs = data
        case "greenhouse":
            jobs = data["jobs"]
            if data.get("meta", {}).get("total", len(jobs)) != len(jobs):
                raise FeedError("incomplete")
        case "ashby":
            jobs = [j for j in data["jobs"] if j.get("isListed", True)]
        case "smartrecruiters":
            jobs = data["content"]
            total = data["totalFound"]
            while len(jobs) < total:
                page = request(client, board.url + f"&offset={len(jobs)}", throttle)
                if (
                    not page["content"]
                    or page["offset"] != len(jobs)
                    or page["totalFound"] != total
                ):
                    raise FeedError("incomplete")
                jobs.extend(page["content"])
            if len({j["id"] for j in jobs}) != total:
                raise FeedError("incomplete")
    if not isinstance(jobs, list) or any(
        not isinstance(j, dict) or not j.get("id") for j in jobs
    ):
        raise FeedError("invalid_schema")
    return jobs


def download(client, board, root, throttle):
    path = snapshot(root, board)
    if path.exists():
        return "cached"
    try:
        jobs = get_jobs(client, board, throttle)
    except FeedError as exc:
        return str(exc)
    except (ValueError, TypeError, KeyError, AttributeError):
        return "invalid_schema"
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = path.with_suffix(".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8", compresslevel=3) as f:
        json.dump(
            {"observed_at": datetime.now(UTC).isoformat(), "jobs": jobs},
            f,
            ensure_ascii=False,
        )
    tmp.replace(path)
    return "ok" if jobs else "empty"


def fetch(boards, root):
    root.mkdir(exist_ok=True, parents=True)
    limits = {s: Throttle() for s in URLS}
    results = {}
    with (
        httpx.Client(
            verify=ssl.create_default_context(),
            timeout=45,
            headers={"User-Agent": "DS-Role-Observatory/0.1 (job market research)"},
        ) as client,
        ThreadPoolExecutor(max_workers=5) as pool,
    ):
        tasks = {
            pool.submit(download, client, b, root, limits[b.source]): b for b in boards
        }
        for task in as_completed(tasks):
            b = tasks[task]
            results[b.key] = task.result()
            print(b.key, results[b.key], flush=True)
    return results


if __name__ == "__main__":
    import sys

    fetch(panel(sys.argv[1]), Path(sys.argv[2]))
