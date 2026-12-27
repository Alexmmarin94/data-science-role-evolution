"""One-off, annual USAJOBS reference sample. Never appended to daily snapshots."""

import json
import time
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import httpx

from .cohort import OCCUPATIONS, OTHER, VERSION, occupation, responsibilities
from .concepts import TERMS, concepts
from .normalize import clean, strip_html
from .semantic.language import extract
from .signals import without_templates
from .topics import candidates, infer

ORIGIN = "https://data.usajobs.gov"
CODES = ("1515", "1530", "1560")
YEARS = range(2022, 2027)
CUTOFF = date(2026, 11, 30)
CACHE = Path("data/retrospective/federal")


def fetch(client, path, url):
    """Reuse private API pages. Never put response text in the public sample."""
    if path.exists():
        return json.loads(path.read_bytes())
    for attempt in range(4):
        try:
            time.sleep(2**attempt)
            response = client.get(ORIGIN + url)
            response.raise_for_status()
            page = response.json()
            if isinstance(page["data"], list):
                path.write_bytes(response.content)
                return page
            raise ValueError("Unexpected USAJOBS payload")
        except (httpx.HTTPError, ValueError):
            if attempt == 3:
                raise


def pages(client, year, code, kind, root=CACHE):
    endpoint = "/api/historicjoa" + ("/announcementtext" if kind == "text" else "")
    end = min(CUTOFF, date(year, 12, 31))
    url = f"{endpoint}?PositionSeries={code}&StartPositionOpenDate={year}-01-01&EndPositionOpenDate={end}"
    records = {}
    seen = set()
    while url:
        if not url.startswith(endpoint + "?") or url in seen:
            raise ValueError("Invalid USAJOBS pagination")
        path = root / f"{code}-{year}-{kind}_{len(seen)}.json"
        page = fetch(client, path, url)
        paging = page.get("paging", {})
        if not seen:
            expected = paging.get("metadata", {}).get("totalCount", len(page["data"]))
        seen.add(url)
        for row in page["data"]:
            opened = date.fromisoformat(row["positionOpenDate"])
            key = row["usajobsControlNumber"]
            if (
                opened.year != year
                or opened > end
                or key in records
                or code not in {category["series"] for category in row["jobcategories"]}
            ):
                raise ValueError("Inconsistent USAJOBS page")
            records[key] = row
        url = paging.get("next")
    if len(records) != expected or not records:
        raise ValueError(f"Incomplete {kind} coverage for {code} in {year}")
    return records


def listing(meta, body):
    if any(meta[k] != body[k] for k in ("positionOpenDate", "hiringAgencyCode")):
        raise ValueError("Mismatched USAJOBS records")
    locations = tuple(
        sorted(
            {
                (
                    loc.get("positionLocationState") or "",
                    loc.get("positionLocationCity") or "",
                )
                for loc in meta["positionlocations"] or []
                if loc.get("positionLocationCountry") == "United States"
            }
        )
    )

    def field(key):
        return clean(strip_html(body[key] or "")).replace(" | ", " • ")

    text = " ".join(
        [
            field("summary"),
            "Responsibilities:",
            field("duties"),
            field("majorDutiesList"),
            "Qualifications:",
            field("requirementsQualifications"),
            field("requirementsEducation"),
        ]
    )
    return meta["hiringAgencyCode"], locations, clean(meta["positionTitle"]), text


def collect_year(client, year):
    ads = {}
    for code in CODES:
        meta = pages(client, year, code, "info")
        text = pages(client, year, code, "text")
        if meta.keys() != text.keys():
            raise ValueError("Missing announcements or metadata")
        for key in meta:
            ad = listing(meta[key], text[key])
            if ads.setdefault(key, ad) != ad:
                raise ValueError("Conflicting copies of a multi-series posting")
    return ads.values()


def unique_us(ads):
    groups = defaultdict(list)
    unique = set()
    us = 0
    for agency, locations, title, text in ads:
        if not locations:
            continue
        us += 1
        key = (agency, locations, title.casefold(), text.casefold())
        if key not in unique:
            unique.add(key)
            groups[agency].append((title, text))
    return groups, us


def summarize(ads, year, encoder):
    from .semantic.model import accepted, classify

    groups, us = unique_us(ads)
    rows = []
    for group in groups.values():
        cleaned = without_templates([text for _, text in group])
        rows.extend(
            (title, text, *extract(text))
            for (title, _), text in zip(group, cleaned, strict=True)
        )
    scores = classify({pair for _, _, _, pairs in rows for pair in pairs}, encoder)
    titles, requested, mentions = Counter(), Counter(), Counter()
    pending = []
    for title, text, skills, pairs in rows:
        duties = {task for task, t in pairs if accepted(task, t, scores[task, t])}
        if responsibilities(text, duties, skills):
            titles[occupation(title)] += 1
            skills = concepts(text, skills)
            mentions.update(skills.keys())
            pending.append(list(candidates(text, skills)))
            requested.update(
                k for k, c in skills.items() if c in ("required", "qualification")
            )
    inferred = Counter(topic for group in infer(pending, encoder) for topic in group)
    if not titles.keys() <= set(OCCUPATIONS) | {OTHER} or not mentions.keys() <= TERMS:
        raise ValueError("Unrecognized dimension")
    return {
        "year": year,
        "announcements": len(ads),
        "us": us,
        "unique": len(rows),
        "n": titles.total(),
        "titles": titles,
        "mentions": mentions,
        "inferred": inferred,
        "requested": requested,
    }


def main():
    from app.trend_data import check_federal

    from .semantic.encoder import Encoder

    CACHE.mkdir(parents=True, exist_ok=True)
    encoder = Encoder()
    archive = {"version": VERSION, "through": CUTOFF.isoformat(), "years": []}
    with httpx.Client(timeout=100) as client:
        for year in YEARS:
            counts = summarize(collect_year(client, year), year, encoder)
            print(year, counts["n"], "matched from", counts["unique"], flush=True)
            archive["years"].append(counts)
    check_federal(archive)
    Path("app/federal.json").write_text(
        json.dumps(archive, sort_keys=True, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
