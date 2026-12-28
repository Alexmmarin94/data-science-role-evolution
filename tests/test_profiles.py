"""Optional interaction test with Playwright and a system Chromium browser."""

import csv
import json
import shutil
from datetime import date, timedelta
from pathlib import Path

import pytest

from app.render import offline


@pytest.fixture
def page():
    playwright = pytest.importorskip("playwright.sync_api")
    chromium = shutil.which("chromium") or shutil.which("google-chrome")
    if not chromium:
        pytest.skip("No system Chromium browser")
    with playwright.sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=chromium)
        page = browser.new_page(viewport={"width": 390, "height": 844})
        yield page
        browser.close()


def test_title_profile_and_return_to_chart(page):
    sample = json.loads(Path("app/baseline.json").read_text())
    initial, earlier, current = sample["days"][:3]
    # Simulate one missing capture between tracked days.
    sample["days"] = [initial, earlier, {**current, "date": "2026-12-29"}]
    group = initial["all"]
    page.set_content(offline(sample))
    page.locator("#atmainmap .more").click()
    title = "Applied Scientist"
    opener = page.locator("#atdetailmap .end button").filter(has_text=title)
    opener.press("Enter")
    dialog = page.get_by_role("dialog", name=title)
    dialog.wait_for()
    assert dialog.locator("#atdescription").inner_text().startswith("Applied")
    assert dialog.evaluate("d => d.scrollWidth <= d.clientWidth")
    jobs = group["titles"][title]
    assert dialog.locator("strong").inner_text() == str(jobs)
    assert "Python 9/12" in dialog.locator(".role-skills").text_content()
    duty = dialog.locator(".duty").filter(has_text="Build predictive models")
    models = group["links"][f"Modeling & prediction|{title}"]
    assert duty.locator("b").inner_text() == f"{models / jobs:.1%}"
    assert not dialog.get_by_role("slider").count()
    assert dialog.locator("tbody td:last-child").all_inner_texts() == [
        "0",
        "0",
        "Baseline",
    ]
    page.keyboard.press("Escape")
    dialog.wait_for(state="hidden")
    assert opener.evaluate("e => e.matches(':focus')")
    assert page.locator("#atadditional").is_visible()

    page.locator("#atjunior").click()
    page.locator("#atmainmap .end button").filter(
        has_text="Data Scientist"
    ).first.click()
    profile = page.get_by_role("dialog", name="Data Scientist")
    assert "2 jobs" in profile.locator(".profile-work .sub").inner_text()
    assert not profile.locator(".archive-note").count()
    profile.get_by_role("button", name="Close role profile").click()
    profile.wait_for(state="hidden")
    page.locator("#atall").click()
    assert page.locator(".facts b").first.inner_text() == "1,036"
    page.locator("#atfresh").click()
    assert page.locator(".facts b").first.inner_text() == "1"
    assert "Product Manager" in page.locator("#atmainmap .end").inner_text()
    page.locator("#atto").fill(earlier["date"])
    assert page.locator(".empty").is_visible()
    page.locator("#atpool").click()
    assert page.locator(".facts b").first.inner_text() == "1,035"


def test_period_and_daily_samples_are_separate(page):
    sample = json.loads(Path("app/baseline.json").read_text())
    sample["days"] = sample["days"][:3]
    page.set_content(offline(sample))
    caption = page.locator(".mapbox .sample-caption").first
    assert (
        "1,036 jobs · All listings · All levels · Dec 26–28, 2026"
        in caption.inner_text()
    )
    assert page.locator("#atspan").input_value() == "0"
    assert page.locator("#atspan option[value='7']").is_disabled()
    assert not page.locator("#atvolume").count()
    assert page.locator(".archive").is_hidden()
    page.locator("#atdaily").click()
    assert page.locator("#atvolume table").first.is_visible()
    assert page.locator("#atvolume tbody td").all_inner_texts() == [
        "1,032",
        "1",
        "1,035",
        "0",
        "1,035",
        "Baseline",
    ]
    assert not page.locator("#atplot, #atmainmap").count()
    assert page.locator("#atsample").is_hidden()
    assert page.locator(".archive").is_hidden()
    page.locator("[data-mix=requested]").click()
    page.locator("#atfindterm").fill("Python")
    assert "690 jobs" in page.locator("button.mixrow").inner_text()
    page.locator("[data-mix=topics]").click()
    page.locator("#atfindterm").fill("A/B testing")
    topic = page.locator("button.mixrow")
    topic.click()
    assert "388 jobs" in topic.inner_text()
    assert "A/B testing (160)" in page.locator(".mix-evidence").inner_text()
    assert "13 AI estimates" in page.locator(".mix-evidence").inner_text()
    page.locator("#atestimates input").uncheck()
    assert "375 jobs" in topic.inner_text()
    assert "AI estimates" not in page.locator(".mix-evidence").inner_text()
    page.locator("#atfrom").fill("2026-12-28")
    page.locator("#atroles").click()
    assert (
        "1,032 jobs · All listings · All levels · Dec 28, 2026" in caption.inner_text()
    )
    page.locator("#atfresh").click()
    assert "1 job · New only" in caption.inner_text()
    page.locator("#attrends").click()
    page.locator("#atjunior").click()
    assert page.locator(".archive").is_hidden()
    page.locator("#atall").click()
    page.locator("#atroles").click()
    assert "1 job · New only" in caption.inner_text()
    page.locator("#atto").fill("2026-12-26")
    assert "baseline" in page.locator(".empty").inner_text()


def test_yearly_trends_are_accessible_with_daily_filters(page):
    sample = json.loads(Path("app/baseline.json").read_text())
    page.set_content(offline(sample))
    page.locator("#atfrom").fill("2026-12-28")
    page.locator("#atjunior").click()
    yearly = page.get_by_role("button", name="Yearly trends")
    yearly.click()
    assert page.locator("#atrange").is_hidden()
    assert page.locator("#atresults").is_hidden()
    assert "1,343" in page.locator("#atsubtitle").inner_text()
    assert "USAJOBS" in page.locator(".sourcechange").inner_text()
    assert page.locator(".years small").all_inner_texts() == [
        "n=279",
        "n=349",
        "n=383",
        "n=68",
        "n=264",
    ]
    page.locator("#atsearch").fill("A/B testing")
    page.locator(".concept").click()
    assert "A/B testing" in page.locator(".evidence").inner_text()
    page.locator("[data-mode=requested]").click()
    page.locator("#atsearch").fill("Python")
    assert page.locator(".concept .spark circle").count() == 5
    page.locator(".concept").click()
    assert page.locator(".readingnow span").last.inner_text() == "153"
    page.locator("[data-mode=titles]").click()
    page.locator("#atsearch").fill("Data Scientist")
    page.locator(".concept").click()
    assert page.locator(".readingnow span").all_inner_texts()[1:] == [
        "144",
        "253",
        "259",
        "45",
        "194",
    ]
    with page.expect_download() as download:
        page.locator("#atcsv").click()
    with download.value.path().open() as stream:
        rows = list(csv.DictReader(stream))
    assert {row["source"] for row in rows} == {"USAJOBS"}
    assert max(row["opened_through"] for row in rows) == "2026-11-30"

    page.locator("#attrends").click()
    assert page.locator(".archive").is_hidden()
    assert page.locator("#atjunior").get_attribute("aria-pressed") == "true"
    assert page.locator("#atfrom").input_value() == "2026-12-28"
    assert "daily" in page.locator("#atcsv").get_attribute("aria-label")
    yearly.click()
    assert page.locator("#atsearch").input_value() == "Data Scientist"
    assert page.locator(".evidence").is_visible()


def test_yearly_link_opens_the_archive_directly(page):
    sample = json.loads(Path("app/baseline.json").read_text())
    report = offline(sample)
    page.route(
        "**/atlas.html*",
        lambda route: route.fulfill(
            content_type="text/html; charset=utf-8", body=report
        ),
    )
    page.goto("http://localhost/atlas.html?view=yearly")
    assert page.locator("#atyearly").get_attribute("aria-pressed") == "true"
    assert page.locator(".archive").is_visible()
    assert page.locator("#atrange").is_hidden()
    page.locator("#atroles").click()
    assert page.locator("#atmainmap").is_visible()


def test_longer_history_breaks_lines_at_missing_dates(page):
    sample = json.loads(Path("app/baseline.json").read_text())
    initial, earlier, current = sample["days"][:3]
    start = date.fromisoformat(initial["date"])
    sample["days"] = [initial, earlier] + [
        {**current, "date": (start + timedelta(days=i)).isoformat()}
        for i in range(2, 10)
        if i != 4
    ]
    page.set_content(offline(sample))
    page.locator("#attrends").click()
    chart = page.locator("#atplot")
    assert chart.locator("path").get_attribute("d").count("M") == 2
    chart.press("Home")
    assert "0 new jobs" in chart.get_attribute("aria-valuetext")
    chart.press("End")
    assert "1 new job" in chart.get_attribute("aria-valuetext")
    assert "7 in this period" in page.locator("#atreading").inner_text()
    assert page.locator(".mixlabels small").count() == 3
    page.locator("button.mixrow").first.click()
    assert page.locator("#attermhistory .graph").get_attribute("aria-valuemax") == "9"
    page.locator("#atspan").select_option("7")
    assert not chart.count()
    assert "omitted" in page.locator("#atvolume").inner_text()
