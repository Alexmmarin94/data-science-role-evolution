"""Archived postings have different dates and denominators from Role Atlas."""

import json
from pathlib import Path

import pytest

from app.trend_data import check_federal, dashboard_data
from observatory import federal
from observatory.cohort import OCCUPATIONS, OTHER
from observatory.concepts import TERMS


def announcement(key, code="1560", day="2023-02-01"):
    return {
        "usajobsControlNumber": key,
        "positionOpenDate": day,
        "jobcategories": [{"series": code}],
    }


def test_pagination_requires_complete_distinct_announcements(tmp_path):
    pages = [
        {
            "data": [announcement(1)],
            "paging": {
                "metadata": {"totalCount": 2},
                "next": "/api/historicjoa?continuationtoken=test",
            },
        },
        {"data": [announcement(2)]},
    ]

    def write():
        for i, page in enumerate(pages):
            (tmp_path / f"1560-2023-info_{i}.json").write_text(json.dumps(page))

    write()
    assert set(federal.pages(None, 2023, "1560", "info", tmp_path)) == {1, 2}
    for rows in [
        [],
        [announcement(1)],
        [announcement(3, "1530")],
        [announcement(3, day="2025-01-30")],
    ]:
        pages[1]["data"] = rows
        write()
        with pytest.raises(ValueError):
            federal.pages(None, 2023, "1560", "info", tmp_path)


def test_merge_multiple_codes_before_removing_duplicates(monkeypatch):
    common = {"positionOpenDate": "2024-06-05", "hiringAgencyCode": "AA"}
    ad = {
        **common,
        "positionTitle": "Product Analyst",
        "positionlocations": [{"positionLocationCountry": "United States"}],
    }
    body = {
        **common,
        "summary": "<b>Analytics</b>",
        "duties": "Maintain dashboards.",
        "majorDutiesList": None,
        "requirementsQualifications": "SQL",
        "requirementsEducation": None,
    }
    meta = {
        1: ad,
        2: ad,
        3: {**ad, "positionlocations": [{"positionLocationCountry": "Germany"}]},
    }
    descriptions = {i: body for i in meta}
    monkeypatch.setattr(
        federal,
        "pages",
        lambda client, year, code, kind: meta if kind == "info" else descriptions,
    )
    ads = federal.collect_year(None, 2024)
    assert len(ads) == 3
    groups, us = federal.unique_us(ads)
    assert us == 2 and len(groups["AA"]) == 1
    title, text = groups["AA"][0]
    assert (
        title == "Product Analyst"
        and "Qualifications: SQL" in text
        and "<b>" not in text
    )
    del descriptions[1]
    with pytest.raises(ValueError):
        federal.collect_year(None, 2024)


def test_annual_reference_is_separate_from_daily_history():
    baseline = json.loads(Path("app/baseline.json").read_text())
    payload = dashboard_data(baseline)
    assert "federal" not in baseline and payload["days"] == baseline["days"]
    rows = payload["federal"]["years"]
    assert [r["year"] for r in rows] == list(federal.YEARS)
    for row in rows:
        assert set(row["titles"]) <= set(OCCUPATIONS) | {OTHER}
        assert row["requested"].keys() <= row["mentions"].keys() <= TERMS
    baseline["days"][0]["date"] = "2026-11-30"
    assert "federal" not in dashboard_data(baseline)


@pytest.mark.parametrize(
    "damage",
    [
        {"n": 0},
        {"us": 0},
        {"requested": {"Python": True}},
        {"titles": {"Data Scientist": 1}},
        {"requested": {"<script>": 1}},
        {"requested": {"A/B testing": 1}},
        {"inferred": {"Experimentation": 279}},
        {"inferred": {"A/B testing": 1}},
        {"job_id": "private"},
    ],
)
def test_archive_rejects_bad_counts_and_free_text(damage):
    archive = json.loads(Path("app/federal.json").read_text())
    archive["years"][0].update(damage)
    with pytest.raises(ValueError):
        check_federal(archive)
