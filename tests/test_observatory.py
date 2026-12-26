import gzip
import json
from unittest.mock import Mock

import duckdb
import httpx
import pytest

from observatory.collect import analyze, persist
from observatory.fetch import Board, FeedError, download, get_jobs, panel, snapshot
from observatory.normalize import geo_evidence, normalize
from observatory.signals import without_templates


@pytest.mark.parametrize(
    "location,country,accepted",
    [
        ("NYC", "", "place"),
        ("US-CA-Sunnyvale", "", "country_text"),
        ("Remote", "US", "country"),
        ("Remote", "", ""),
        ("Vancouver, CA", "", ""),
        ("United Kingdom", "", ""),
        ("Santa Fe, New Mexico", "", "place"),
        ("San Jose, Costa Rica", "", ""),
        ("Boston", "GB", ""),
        ("Remote, CA", "", ""),
        ("Bastrop, TX", "", "place"),
        ("Canada and United States", "", "country_text"),
        ("Sydney, AU", "", ""),
    ],
)
def test_geo(location, country, accepted):
    assert geo_evidence(location, country) == accepted


def test_lever_lists():
    j = {
        "id": "job",
        "text": "Analyst",
        "country": "US",
        "categories": {"location": "NYC"},
        "descriptionPlain": "Role",
        "lists": [{"text": "Skills", "content": "<li>Python</li>"}],
        "createdAt": 1000,
    }
    row = normalize(Board("lever", "x", "Health"), j, "now")
    assert row["description"] == "Role Skills Python"
    assert row["source_date"].startswith("1970-01-01")


def test_ashby_secondary_and_unlisted():
    jobs = [
        {
            "id": "job",
            "title": "AI Engineer",
            "address": {"postalAddress": {"addressCountry": "UK"}},
            "secondaryLocations": [
                {
                    "location": "Seattle",
                    "address": {"postalAddress": {"addressCountry": "US"}},
                }
            ],
        },
        {"id": "private", "isListed": False},
    ]
    board = Board("ashby", "x", "AI")
    client = Mock()
    client.get.return_value = httpx.Response(200, json={"jobs": jobs})
    rows = get_jobs(client, board, Mock())
    assert len(rows) == 1
    assert normalize(board, rows[0], "now")["evidence"] == "country"


def test_smart_pages():
    board = Board("smartrecruiters", "x", "AI")
    client = Mock()
    client.get.side_effect = [
        httpx.Response(
            200, json={"offset": i, "totalFound": 2, "content": [{"id": i + 1}]}
        )
        for i in range(2)
    ]
    assert len(get_jobs(client, board, Mock())) == 2
    assert client.get.call_args.args[0].endswith("&offset=1")
    client.get.side_effect = [
        httpx.Response(
            200, json={"offset": 0, "totalFound": 2, "content": [{"id": 1}]}
        ),
        httpx.Response(200, json={"offset": 1, "totalFound": 2, "content": []}),
    ]
    with pytest.raises(FeedError, match="incomplete"):
        get_jobs(client, board, Mock())


def test_429_and_cache(tmp_path):
    board = Board("lever", "x", "AI")
    client = Mock()
    throttle = Mock()
    client.get.side_effect = [
        httpx.Response(429, headers={"Retry-After": "120"}),
        httpx.Response(200, json=[]),
    ]
    assert download(client, board, tmp_path, throttle) == "http_429"
    throttle.pause.assert_called_once_with(120)
    assert not snapshot(tmp_path, board).exists()
    assert download(client, board, tmp_path, throttle) == "empty"
    assert download(client, board, tmp_path, throttle) == "cached"
    assert client.get.call_count == 2


def test_template():
    footer = "We use predictive analytics when screening applications for all jobs at this company."
    ads = [f"Job {i}. {footer}" for i in range(10)]
    assert without_templates(ads) == [f"Job {i}." for i in range(10)]
    assert without_templates(ads[:2]) == ads[:2]


def fixture(root, b, day, postings):
    path = snapshot(root, b)
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt") as f:
        json.dump({"observed_at": day + "T12:00:00+00:00", "jobs": postings}, f)


def test_history_and_privacy(tmp_path):
    b = Board("greenhouse", "demo", "Health")
    m = Board("lever", "failed", "Other")
    titles = Board("smartrecruiters", "example", "Tech")
    row = {
        "id": 1,
        "title": "Senior Data Scientist",
        "location": {"name": "San Francisco, CA"},
        "content": "&lt;div&gt;SQL and Python. Contact person@example.com.&lt;/div&gt;",
    }
    for day in ("2026-01-01", "2026-01-02", "2026-01-02"):
        root = tmp_path / "raw" / day
        if day.endswith("02"):
            row["content"] = "SQL SQL"
        fixture(
            root,
            b,
            day,
            [
                row,
                row,
                {**row, "id": 2},
                {
                    **row,
                    "id": 3,
                    "title": "Product Designer",
                    "content": "Run A/B tests.",
                },
                {**row, "id": 4, "location": {"name": "Toronto, Canada"}},
            ],
        )
        fixture(
            root,
            titles,
            day,
            [{"id": "1", "name": "Data Scientist", "location": {"country": "us"}}],
        )
        frame, report = analyze([b, m, titles], root, {m.key: "http_403"}, day)
        assert report["summary"]["us_ads"] == 3
        assert report["summary"]["candidates"] == 3
        assert (
            report["summary"]["repeated_ids"]
            == report["summary"]["exact_duplicates"]
            == 1
        )
        assert report["boards"][m.key] == {"status": "http_403", "sector": "Other"}
        assert report["roles"]["Data science"]["described"] == 1
        assert report["roles"]["Data science"]["skills"]["SQL"] == 1
        assert report["roles"]["Other"]["tasks"]["Experimentation"] == 1
        assert report["roles"]["Data science"]["ads"] == 2
        persist(tmp_path, frame, report)
        public = (tmp_path / "reports" / f"{day}.json").read_text()
        assert "person@" not in public and "Product Designer" not in public
    with duckdb.connect(str(tmp_path / "observatory.duckdb")) as db:
        assert db.sql("select count(*) from observations").fetchone() == (8,)
        assert db.sql(
            "select observations,versions from jobs where board='greenhouse/demo' and job_id='1'"
        ).fetchone() == (2, 2)
        assert db.sql("select count(*) from candidates").fetchone() == (6,)


def test_empty_snapshot(tmp_path):
    with pytest.raises(RuntimeError, match="Zero US"):
        analyze([Board("ashby", "demo", "A")], tmp_path, {}, "2026-01-01")


def test_no_duplicate_panel(tmp_path):
    path = tmp_path / "test.csv"
    path.write_text("source,board,sector\nlever,test,A\nlever,test,B\n")
    with pytest.raises(ValueError, match="duplicate"):
        panel(path)


def test_office_only_when_generic():
    b = Board("greenhouse", "sample", "Example")
    row = {
        "id": 1,
        "title": "Developer",
        "offices": [{"name": "Austin, TX"}],
        "location": {"name": "Hybrid"},
    }
    assert normalize(b, row, "now")["evidence"] == "place"
    row["location"]["name"] = "Remote Canada"
    assert normalize(b, row, "now")["evidence"] == ""


def test_public_schema(tmp_path):
    from observatory.publish import validate

    b = Board("lever", "sample", "Example")
    day = "2026-01-01"
    fixture(
        tmp_path,
        b,
        day,
        [{"id": "job", "text": "Analyst", "country": "US", "descriptionPlain": "SQL"}],
    )
    _, report = analyze([b], tmp_path, {}, day)
    validate(report, [b], day)
    report["boards"][b.key]["description"] = "private"
    with pytest.raises(ValueError):
        validate(report, [b], day)


def test_smart_details_are_local_and_cached(tmp_path):
    from observatory.details import load_detail

    b = Board("smartrecruiters", "Sample", "Public administration")
    day = "2026-01-03"
    fixture(
        tmp_path,
        b,
        day,
        [{"id": "11", "name": "Senior Data Scientist", "location": {"country": "us"}}],
    )
    client = Mock()
    client.get.return_value = httpx.Response(
        200,
        json={
            "id": "11",
            "creator": {"email": "person@example.com"},
            "jobAd": {
                "sections": {
                    "qualifications": {"text": "<p>SQL</p>"},
                    "jobDescription": {"text": "A/B tests."},
                }
            },
        },
    )
    for _ in range(2):
        assert load_detail(client, Mock(), tmp_path, (b, "11"))
    assert client.get.call_count == 1
    frame, report = analyze([b], tmp_path, {}, day)
    assert frame["description"][0] == "A/B tests. SQL"
    assert report["roles"]["Data science"]["skills"] == {"SQL": 1}
    assert "person@" not in json.dumps(report)
