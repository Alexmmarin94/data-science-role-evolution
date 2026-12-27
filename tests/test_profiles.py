"""Optional interaction test with Playwright and a system Chromium browser."""

import json
import shutil
from pathlib import Path

import pytest

from app.render import offline


def test_title_profile_and_return_to_chart():
    playwright = pytest.importorskip("playwright.sync_api")
    chromium = shutil.which("chromium") or shutil.which("google-chrome")
    if not chromium:
        pytest.skip("No system Chromium browser")

    sample = json.loads(Path("app/baseline.json").read_text())
    current = sample["days"][-1]
    group = current["all"]
    # An observed day without this role, followed by a missing day.
    earlier = {
        **current,
        "date": "2026-12-24",
        "all": current["junior"],
        "observed": {**current["observed"], "all": current["junior"]["n"]},
    }
    sample["days"] = [earlier, current]
    with playwright.sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=chromium)
        page = browser.new_page(viewport={"width": 390, "height": 844})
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
        duty = dialog.locator(".duty").filter(has_text="Build predictive models")
        models = group["links"][f"Modeling & prediction|{title}"]
        assert duty.locator("b").inner_text() == f"{models / jobs:.1%}"
        chart = dialog.get_by_role("slider")
        assert chart.locator("path").get_attribute("d").count("M") == 2
        chart.press("Home")
        assert "0 open jobs" in chart.get_attribute("aria-valuetext")
        assert page.locator("#atplot").get_attribute("aria-valuenow") == "2"
        page.keyboard.press("Escape")
        dialog.wait_for(state="hidden")
        assert opener.evaluate("e => e.matches(':focus')")
        assert page.locator("#atadditional").is_visible()

        page.locator("#atjunior").click()
        page.locator("#atmainmap .end button").filter(
            has_text="Data Scientist"
        ).first.click()
        profile = page.get_by_role("dialog", name="Data Scientist")
        assert profile.locator("strong").inner_text() == str(
            current["junior"]["titles"]["Data Scientist"]
        )
        assert not profile.locator(".archive-note").count()
        profile.get_by_role("button", name="Close role profile").click()
        profile.wait_for(state="hidden")
        browser.close()
