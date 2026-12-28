import json
from pathlib import Path

import pytest

from app.trend_data import checked_hiring
from observatory.cohort import empty
from observatory.intake import arrivals, tally, verify_links


def test_baseline_edits_returns_exact_copies_and_board_identity():
    baseline = [
        ("board", "old", "abc", True, True),
        ("board", "copy", "abc", True, False),
        ("board", "blank", "xyz", False, True),
    ]
    first, mask = arrivals(baseline, [])
    assert first == set()
    _, missing = arrivals([], [mask])
    ids, next_mask = arrivals(
        [
            ("board", "old", "edited", True, True),
            ("board", "copy", "updated", True, True),
            ("board", "replacement", "abc", True, True),
            ("board", "blank", "now-described", True, True),
            ("other", "old", "abc", True, True),
            ("board", "new", "def", True, True),
        ],
        [mask, missing],
    )
    assert ids == {("board", "new"), ("other", "old")}
    repeated, _ = arrivals(
        [
            ("board", "new", "different", True, True),
            ("board", "later", "edited", True, True),
            ("board", "replacement", "another", True, True),
        ],
        [mask, missing, next_mask],
    )
    assert not repeated


def test_new_and_initial_skills_by_role_are_separate_and_anonymous():
    ad = {
        "board": "example",
        "job_id": "private-id",
        "junior": True,
        "title": "Product Analyst",
        "skills": {"SQL": "qualification", "R": "preferred"},
        "areas": ["Product & business analysis", "Dashboards & reporting"],
        "topics": [],
    }
    existing = {**ad, "job_id": "private-2", "junior": False}
    totals = {"boards": {"example": {"all": {"n": 2}}}}
    result = tally([ad, existing], {("example", "private-id")}, totals)
    assert "private" not in json.dumps(result)
    board = result["example"]
    assert board["all"]["openSkills"] == {"SQL|Product Analyst": 2}
    for level in ("all", "junior"):
        row = board[level]
        assert row["new"]["n"] == 1
        assert sum(row["new"]["links"].values()) == 2
        assert row["newSkills"] == {"SQL|Product Analyst": 1}
        verify_links(row["newSkills"], row["new"])
        with pytest.raises(ValueError):
            verify_links({"R|Product Analyst": 1}, row["new"])


@pytest.mark.parametrize("damage", ["baseline", "label", "total", "cross", "skill"])
def test_check_hiring_rejects_bad_arrivals(damage):
    source = json.loads(Path("app/baseline.json").read_text())
    checked_hiring(source)
    row = source["days"][-1]["new"]["all"]
    if damage == "baseline":
        source["days"][0]["new"] = source["days"][1]["new"]
    if damage == "label":
        row["titles"] = {"<tag>": 1}
    if damage == "total":
        row["n"] = 99999
    if damage == "cross":
        bad = {**empty(), "titleSkills": {}}
        source["days"][-1]["all"] = bad
        source["days"][-1]["junior"] = bad
    if damage == "skill":
        row["titleSkills"]["SQL|Fake Title"] = 1
    with pytest.raises(ValueError):
        checked_hiring(source)
