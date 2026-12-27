import json
from copy import deepcopy
from pathlib import Path

import polars as pl
import pytest

from app.render import offline
from app.trend_data import checked
from observatory.atlas import series, validate
from observatory.cohort import (
    OCCUPATIONS,
    classify_ads,
    is_junior,
    occupation,
    responsibilities,
)

BOARD = "greenhouse/example"
DAY = "2026-12-26"


def example(day=DAY, title="Senior Product Analyst", tasks=()):
    coverage = {
        "date": day,
        "boards": {
            BOARD: {"status": "ok", "described": 2},
            "smartrecruiters/biased": {"status": "ok", "described": 1},
            "lever/down": {"status": "unavailable"},
        },
    }
    desc = "Analyze product metrics with SQL. Maintain dashboards in Tableau. Contact person@example.com"
    frame = pl.DataFrame(
        [
            (BOARD, "secret-1", True, desc, title),
            (BOARD, "secret-2", True, "Promote office equipment.", "Data Scientist"),
            (BOARD, "secret-3", False, desc, "Data Scientist"),
            (BOARD, "secret-4", True, "", "Data Scientist"),
            ("smartrecruiters/biased", "secret-5", True, desc, title),
        ],
        schema=["board", "job_id", "canonical", "description", "title"],
        orient="row",
    )
    skill_rows = pl.DataFrame(
        [
            (BOARD, i, s, label)
            for i in ("secret-1", "secret-2", "secret-3", "secret-4")
            for s, label in (
                ("SQL", "qualification"),
                ("Tableau", "work"),
                ("R", "preferred"),
            )
        ],
        schema=["board", "job_id", "skill", "context"],
        orient="row",
    )
    evidence = pl.DataFrame(
        [(BOARD, "secret-1", task, accepted) for task, accepted in tasks],
        schema=["board", "job_id", "task", "accepted"],
        orient="row",
    )
    return classify_ads(frame, evidence, skill_rows, coverage), coverage


def test_select_before_title_count_once_and_protect_text():
    report, coverage = example()
    validate(report, coverage)
    assert set(report["boards"]) == {BOARD}
    group = report["boards"][BOARD]["all"]
    assert group["titles"] == {"Product Analyst": 1}
    assert group["requested"] == {"SQL": 1}
    assert group["preferred"] == {"R": 1}
    assert sum(group["areas"].values()) == 2 and group["n"] == 1
    assert group["links"]["Dashboards & reporting|Product Analyst"] == 1
    for secret in ("person@example.com", "secret-1", "Senior Product Analyst"):
        assert secret not in json.dumps(report)
    renamed, _ = example(title="Junior Data Scientist")
    assert renamed["boards"][BOARD]["junior"]["n"] == 1
    assert renamed["boards"][BOARD]["all"]["areas"] == group["areas"]
    assert renamed["boards"][BOARD]["all"]["titles"] == {"Data Scientist": 1}


@pytest.mark.parametrize(
    ("work", "skills", "expected"),
    [
        (
            "Maintain dashboards for operations",
            {"Tableau": "work"},
            "Dashboards & reporting",
        ),
        (
            "Train machine learning models with Python",
            {"Python": "work"},
            "Modeling & prediction",
        ),
        (
            "Analyze user behavior with SQL",
            {"SQL": "required"},
            "Product & business analysis",
        ),
        (
            "Design A/B tests for retention",
            {"SQL": "qualification", "A/B testing": "work"},
            "Experimentation & causality",
        ),
    ],
)
def test_work_spans_multiple_specialties(work, skills, expected):
    assert expected in responsibilities(work, set(), skills)


def test_activity_and_corroborating_skills_are_needed():
    assert not responsibilities(
        "View dashboards to track sales.", set(), {"Tableau": "work"}
    )
    assert not responsibilities("Maintain dashboards.", set(), {"Tableau": "preferred"})
    assert not responsibilities("We build ML models.", set(), {"Python": "required"})
    assert not responsibilities(
        "Run regression tests.", set(), {"Python": "qualification"}
    )
    assert not responsibilities(
        "Build AI agents.", {"Generative AI systems"}, {"Python": "required"}
    )
    assert not responsibilities(
        "Design laboratory experiments.",
        set(),
        {"Python": "work", "Statistics": "required"},
    )
    assert not responsibilities("No duties.", {"Data pipelines"}, {"SQL": "required"})
    assert "Modeling & prediction" in responsibilities(
        "", {"Predictive modeling"}, {"Python": "required", "Machine learning": "work"}
    )


def test_junior_is_explicit_and_never_assumed():
    assert all(
        is_junior(t)
        for t in [
            "Data Scientist I",
            "Junior Analyst",
            "Jr. Data Analyst",
            "New Grad Software Engineer",
        ]
    )
    assert not any(
        is_junior(t)
        for t in [
            "Data Scientist II",
            "Analyst",
            "Data Science Intern",
            "Senior Analyst I",
        ]
    )
    assert occupation("Senior Data Scientist, Finance") == "Data Scientist"
    assert occupation("New title nobody expected") == "Other titles"


@pytest.mark.parametrize(
    "damage", ["unknown", "count", "title", "skills", "level", "flow", "extra"]
)
def test_output_boundary(damage):
    report, coverage = example()
    board = report["boards"][BOARD]
    group = board["all"]
    if damage == "unknown":
        group["titles"] = {"secret-1": 1}
    if damage == "count":
        group["n"] = True
    if damage == "title":
        group["titles"]["Analyst"] = 1
    if damage == "skills":
        group["preferred"]["SQL"] = 1
    if damage == "level":
        board["junior"]["n"] = 2
    if damage == "flow":
        group["links"].clear()
    if damage == "extra":
        report["raw"] = "text"
    with pytest.raises(ValueError):
        validate(report, coverage)


def test_shared_boards_only_and_no_fake_dates():
    a, _ = example()
    b, _ = example("2026-12-27")
    b["boards"]["ashby/new"] = deepcopy(a["boards"][BOARD])
    actual = series([b, a])
    assert [day["all"]["n"] for day in actual["days"]] == [1, 1]
    assert [day["observed"]["all"] for day in actual["days"]] == [1, 2]
    assert [day["observed"]["boards"] for day in actual["days"]] == [1, 2]
    assert checked(actual) == actual
    assert actual["panel"] == 1
    assert len(series([a])["days"]) == 1
    with pytest.raises(ValueError):
        series([a, a])
    b["version"] += 1
    with pytest.raises(ValueError):
        series([a, b])
    b["version"] -= 1
    del b["boards"][BOARD]
    with pytest.raises(ValueError):
        series([a, b])


def test_daily_volume_preserves_zero_gaps_and_original_coverage():
    a, _ = example(title="Junior Product Analyst")
    b, _ = example("2026-12-28", title="Data Scientist")
    c, _ = example("2026-12-29")
    a["boards"]["ashby/missing"] = deepcopy(a["boards"][BOARD])
    c["boards"][BOARD]["all"] = deepcopy(c["boards"][BOARD]["junior"])
    days = checked(series([c, a, b]))["days"]
    assert [d["date"] for d in days] == [DAY, "2026-12-28", "2026-12-29"]
    assert [d["all"]["n"] for d in days] == [1, 1, 0]
    assert [d["junior"]["n"] for d in days] == [1, 0, 0]
    assert days[0]["observed"] == {"boards": 2, "text": 4, "all": 2, "junior": 2}
    assert days[2]["observed"]["all"] == 0
    assert [d["text"] for d in days] == [2, 2, 2]


@pytest.mark.parametrize(
    "damage",
    [
        {"boards": 0},
        {"all": 0},
        {"junior": 1},
        {"all": True},
        {"text": 3},
        {"boards": 2, "text": 4, "all": 2, "junior": 2},
        {"id": "secret"},
    ],
)
def test_reject_inconsistent_daily_volume(damage):
    a, _ = example()
    timeline = series([a])
    timeline["days"][0]["observed"].update(damage)
    with pytest.raises(ValueError):
        checked(timeline)


def test_every_named_occupation_has_a_role_profile():
    descriptions = json.loads(Path("app/role_descriptions.json").read_text())
    assert descriptions.keys() == OCCUPATIONS.keys()
    assert all(text.strip() for text in descriptions.values())
    assert "Other titles" not in descriptions


def test_app_validates_and_exports_only_counts():
    saved = json.loads(Path("app/baseline.json").read_text())
    page = offline(saved)
    assert "drawAtlas(" in page and "Junior" in page and "Data science" in page
    assert "secret-1" not in page
    assert "Open jobs over time" in page
    # The previously deployed feed did not include full-coverage counts.
    saved["days"] = saved["days"][:1]
    observed = saved["days"][0].pop("observed")
    assert checked(saved)["days"][0]["observed"] == observed
    assert "observed" not in saved["days"][0]
    saved["days"].append({**saved["days"][0], "date": "2026-12-27"})
    assert all("observed" not in d for d in checked(saved)["days"])
    saved["days"][0]["all"]["titles"]["<img src=x>"] = 1
    with pytest.raises(ValueError):
        checked(saved)


@pytest.mark.parametrize(
    "term",
    [
        "A/B testing",
        "A/B tests",
        "A/B experiment",
        "experimentation A/B",
        "A/B experimentation",
        "AB testing",
        "split-test",
        "A/B/n experiments",
        "A–B testing",
    ],
)
def test_named_tests_roll_up_once(term):
    from observatory.concepts import concepts

    assert concepts("Required skills: " + term, {}) == {
        "A/B testing": "required",
        "Experimentation": "required",
    }


def test_umbrella_terms_and_reporting_contexts():
    from observatory.concepts import concepts
    from observatory.semantic.language import extract

    text = (
        "Responsibilities: Run randomized controlled trials. "
        "Required skills: Experimentation. "
        "Preferred skills: A/B tests and split tests."
    )
    old_skills = extract(text)[0]
    assert concepts(text, old_skills) == {
        "Experimental design": "work",
        "Experimentation": "required",
        "A/B testing": "preferred",
    }
    assert old_skills == {"A/B testing": "preferred"}
    assert concepts("Experimentation", {}) == {"Experimentation": "mention"}
    assert not concepts(
        "Experimental psychology. Root cause analysis. AP invoices.", {}
    )
    assert not concepts("No experience required for the hiring process with ML.", {})


@pytest.mark.parametrize(
    "term",
    [
        "difference-in-differences",
        "instrumental variables",
        "regression discontinuity",
        "propensity score matching",
        "causal modelling",
    ],
)
def test_named_causal_methods(term):
    from observatory.concepts import concepts

    assert concepts("Experience with " + term, {}) == {
        "Causal inference": "qualification"
    }


@pytest.mark.parametrize(
    "bad",
    [
        {"inferred": {"SQL": 1}},
        {"inferred": {"LLMs": 1}, "mentions": {"LLMs": 1, "SQL": 1, "R": 1}},
        {"mentions": {"SQL": 1, "R": 1, "A/B testing": 1}},
        {"mentions": {"SQL": 1, "R": 1, "Power BI": 1}},
        {"mentions": {"SQL": 1, "R": 1, "ML frameworks": 1}},
        {"mentions": {}},
    ],
)
def test_validated_counts_must_be_disjoint_and_consistent(bad):
    report, coverage = example()
    report["boards"][BOARD]["all"].update(bad)
    with pytest.raises(ValueError):
        validate(report, coverage)
    with pytest.raises(ValueError):
        checked(series([report]))


def test_reporting_versions_and_semantic_vocabulary_agree():
    from app import trend_data
    from observatory.cohort import VERSION
    from observatory.topics import TOPICS

    assert trend_data.VERSION == VERSION
    assert trend_data.MODELED == TOPICS.keys()


def test_additional_duties_change_links_only_after_admission():
    extra = {"Data pipelines", "Model deployment"}
    assert not responsibilities("", extra, {"Python": "required", "SQL": "work"})
    ref, _ = example(title="Junior Product Analyst")
    report, coverage = example(
        title="Junior Product Analyst",
        tasks=[
            ("Data pipelines", True),
            ("Model deployment", True),
            ("Data pipelines", True),
        ],
    )
    validate(report, coverage)
    for level in ("all", "junior"):
        original = ref["boards"][BOARD][level]
        group = report["boards"][BOARD][level]
        for key in group.keys() - {"areas", "links"}:
            assert group[key] == original[key]
        for area in extra:
            assert (
                group["areas"][area] == group["links"][area + "|Product Analyst"] == 1
            )
    ignored, _ = example(
        title="Junior Product Analyst", tasks=[("Model deployment", False)]
    )
    assert ignored == ref
    for level in ("all", "junior"):
        g = report["boards"][BOARD][level]
        g["areas"] = {"Data pipelines": 1}
        g["links"] = {"Data pipelines|Product Analyst": 1}
    with pytest.raises(ValueError):
        validate(report, coverage)


def test_topic_groups_count_each_job_once_and_keep_strongest_context():
    from observatory.cohort import empty, record
    from observatory.concepts import concepts
    from observatory.semantic.language import extract

    text = (
        "Requirements: A/B tests, experimental design, Azure, AWS and Tableau. "
        "Preferred skills: Experimentation, GCP, PyTorch, TensorFlow, Power BI."
    )
    group = empty()
    record(group, "Data Scientist", set(), concepts(text, extract(text)[0]))
    for topic in ["Experimentation", "BI tools", "Cloud platforms"]:
        assert group["mentions"][topic] == group["requested"][topic] == 1
        assert topic not in group["preferred"]
    assert (
        group["mentions"]["ML frameworks"] == group["preferred"]["ML frameworks"] == 1
    )
    assert (
        group["requested"]["A/B testing"]
        == group["requested"]["Experimental design"]
        == 1
    )
    assert "ML frameworks" not in group["requested"]
