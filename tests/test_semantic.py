import json
import os

import pytest

from observatory.semantic.language import extract


def test_sections_and_negation():
    skills, pairs = extract(
        "About us: Our platform uses AWS. What you'll do: Build ETL pipelines in Python. "
        "Required skills: SQL. Qualifications: Proficiency in scikit-learn. "
        "Nice to have: Docker. You won't deploy ML models in production."
    )
    assert skills == {
        "AWS": "mention",
        "Python": "work",
        "SQL": "required",
        "scikit-learn": "qualification",
        "Docker": "preferred",
    }
    assert [task for task, _ in pairs] == ["Data pipelines"]


def test_preference_and_disclosure():
    skills, pairs = extract(
        "SQL required, Python preferred. Prior experience with A/B tests. "
        "We use predictive analytics for application screening. R&D projects."
    )
    assert skills == {
        "SQL": "required",
        "Python": "preferred",
        "A/B testing": "qualification",
    }
    assert pairs == []


def test_priority_and_background():
    skills, pairs = extract(
        "Our clients build models using PyTorch. SQL is a plus. SQL is mandatory. "
        "We offer a platform to train models with Python. No AWS experience required."
    )
    assert skills == {
        "PyTorch": "mention",
        "SQL": "required",
        "Python": "mention",
        "AWS": "mention",
    }
    assert not pairs


def test_an_action_in_an_unexpected_title():
    _, pairs = extract(
        "Responsibilities: Design and run randomized A/B tests to measure the impact on retention."
    )
    assert pairs[0][0] == "Experimentation"


def sample(day="2026-12-26", n=20, hits=1, board="ashby/notion"):
    from observatory.semantic.pipeline import aggregate

    text = "Build a data pipeline. Contact person@example.com"
    task = "Data pipelines"
    coverage = {
        "date": day,
        "boards": {
            board: {
                "status": "ok",
                "described": n,
                "roles": {"Data science": {"described": n}},
            }
        },
    }
    rows = [
        (
            board,
            f"secret-{i}",
            "Data science",
            {"SQL": "required"},
            [(task, text)] * 2 if i < hits else [],
        )
        for i in range(n)
    ]
    report, audit = aggregate(
        rows, {(task, text): (0.80, 0.30)}, coverage["boards"], day
    )
    return report, coverage, audit


def test_privacy_and_deduplication():
    pytest.importorskip("numpy")
    from observatory.semantic.report import validate

    report, coverage, audit = sample()
    validate(report, coverage)
    assert audit[0]["evidence"].endswith("example.com")
    assert "secret" not in json.dumps(report) and "@" not in json.dumps(report)
    group = report["boards"]["ashby/notion"]["roles"]["Data science"]
    assert group["tasks"] == {"Data pipelines": 1}
    assert group["with_duty"] == 1
    group["skills"]["SQL"]["work"] = 5
    with pytest.raises(ValueError):
        validate(report, coverage)
    group["skills"] = {"secret-1": {"mention": 1}}
    with pytest.raises(ValueError):
        validate(report, coverage)


def test_comparison_requires_same_method_and_common_text():
    pytest.importorskip("numpy")
    from observatory.semantic.report import comparison, markdown

    first = sample()[0]
    second = sample("2026-12-27", hits=3)[0]
    other = sample("2026-12-27", hits=20, board="lever/zoox")[0]
    assert "baseline" in markdown(first)
    with pytest.raises(ValueError):
        comparison(first, other)
    second["boards"].update(other["boards"])
    assert "1/20 | 3/20 | +10.0 pp" in markdown(second, first)
    second["version"] += 1
    with pytest.raises(ValueError):
        comparison(first, second)
    with pytest.raises(ValueError):
        comparison(first, first)


def test_role_attribution_and_cutoffs():
    pytest.importorskip("numpy")
    from observatory.semantic.model import accepted
    from observatory.semantic.pipeline import family

    assert family("Other", "Software Engineer, Growth") == "Software engineering"
    assert family("Data science", "Data Scientist - Marketing") == "Data science"
    assert not accepted("Data pipelines", "Build ETL pipelines", (0.6, 0.59))
    assert not accepted(
        "Predictive modeling",
        "Forecast customer renewals for the sales team",
        (0.8, 0.5),
    )


def test_asset_verification(tmp_path):
    pytest.importorskip("onnxruntime")
    from observatory.semantic.encoder import asset

    (tmp_path / "model.onnx").write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="Checksum"):
        asset(tmp_path, "model.onnx")


@pytest.mark.skipif(
    not os.environ.get("TEST_ENCODER"), reason="requires pinned model files"
)
def test_embedding_disambiguation():
    from observatory.semantic.encoder import Encoder
    from observatory.semantic.model import accepted, classify

    tasks = {
        "Experimentation": "Run randomized A/B tests to measure the effect of new features on customer retention.",
        "Causal inference": "Estimate treatment effects using matched controls and causal inference.",
        "Predictive modeling": "Train predictive models for fraud detection using transaction histories.",
        "Model deployment": "Deploy machine learning models to production and monitor latency.",
        "Model evaluation": "Build an evaluation harness to benchmark LLM accuracy and safety.",
        "Statistical analysis": "Apply statistical methods to measure uncertainty from survey data.",
        "Data pipelines": "Build ETL pipelines that ingest order data into the warehouse.",
        "Reporting & metrics": "Design customer dashboards for tracking product metrics and user retention.",
        "Generative AI systems": "Develop AI agents for customer support with retrieval augmented generation.",
    }
    confusions = [
        "Forecast quarterly revenue and update the sales pipeline in Salesforce.",
        "Build financial models for a new acquisition.",
        "Run regression tests and flag software defects.",
        "Conduct experiments on wet lab tissue samples.",
        "Use dashboards to meet sales quotas.",
    ]
    good = {(task, text.rstrip(".")) for task, text in tasks.items()}
    candidates = {
        pair for line in [*tasks.values(), *confusions] for pair in extract(line)[1]
    }
    scores = classify(candidates, Encoder())
    assert {key for key, score in scores.items() if accepted(*key, score)} == good


def test_overlapping_duties_and_past_experience():
    _, pairs = extract(
        "Build and deploy machine learning models in production using Python."
    )
    assert {task for task, _ in pairs} == {"Model deployment", "Predictive modeling"}
    skills, pairs = extract(
        "Experience deploying machine learning models to production."
    )
    assert not pairs
    assert skills["Machine learning"] == "qualification"


def test_title_comparison_includes_missing_descriptions():
    pytest.importorskip("numpy")
    from observatory.semantic.report import comparison

    a, first, _ = sample()
    b, second, _ = sample("2026-12-27")
    for snap, n in [(first, 40), (second, 50)]:
        snap["method"] = 1
        board = snap["boards"]["ashby/notion"]
        board["us_ads"] = n
        board["roles"]["Data science"]["ads"] = 20
    lines = comparison(a, b, (first, second))
    assert "| Data science title share | 20/40 | 20/50 | -10.0 pp |" in lines
    second["method"] = 2
    with pytest.raises(ValueError):
        comparison(a, b, (first, second))


def test_publish_uses_exact_retained_report(tmp_path, monkeypatch):
    pytest.importorskip("numpy")
    from observatory.semantic.report import publish

    a, first, _ = sample()
    day = first["date"]
    dest = tmp_path / "history"
    for folder, obj in [
        (dest, first),
        (tmp_path / "reports", first),
        (tmp_path / "semantic", a),
    ]:
        folder.mkdir()
        (folder / f"{day}.json").write_text(json.dumps(obj))
    monkeypatch.setattr("observatory.publish.validate", lambda *_: None)
    publish(tmp_path, day, dest)
    assert "baseline" in (dest / "semantic/README.md").read_text()
    stored = dest / "semantic" / f"{day}.json"
    assert json.loads(stored.read_text()) == a
    first["summary"] = {"us_ads": 300}
    (tmp_path / "reports" / f"{day}.json").write_text(json.dumps(first))
    (tmp_path / "semantic" / f"{day}.json").write_text("invalid")
    publish(tmp_path, day, dest)
    assert json.loads(stored.read_text()) == a


def test_chart_contains_only_aggregate_data():
    pytest.importorskip("numpy")
    from observatory.semantic.report import interactive

    page = interactive(sample()[0])
    assert '"Data science":{"n":20' in page
    assert "secret-" not in page and "example.com" not in page
    assert "__DAY__" not in page and "__PROFILES__" not in page
