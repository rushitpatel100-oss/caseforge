"""Opens the report in a real browser. Skipped where Playwright or its browser is not installed."""

import copy
import os

import pytest

from caseforge import report

sync_api = pytest.importorskip("playwright.sync_api")


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as p:
        try:
            chromium = p.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
        except sync_api.Error as e:
            if os.environ.get("CASEFORGE_REQUIRE_BROWSER"):
                raise
            pytest.skip(f"no browser: {e}")
        yield chromium
        chromium.close()


def show(browser, tmp_path, data, view="", width=1280):
    (tmp_path / "report.html").write_text(report.html(data), encoding="utf-8")
    page = browser.new_page(viewport={"width": width, "height": 800})
    page.problems = []
    page.on("pageerror", lambda e: page.problems.append(str(e)))
    page.on("console", lambda m: page.problems.append(m.text) if m.type == "error" else None)
    page.goto((tmp_path / "report.html").as_uri() + f"#{view}")
    return page


@pytest.mark.parametrize("width", [360, 768, 1440])
def test_every_view_opens_and_fits(browser, tmp_path, demo_data, width):
    page = show(browser, tmp_path, demo_data, width=width)
    links = page.locator("#nav a")
    assert links.count() == 8
    for i in range(8):
        links.nth(i).click()
        assert page.locator("main > section:visible").count() == 1
        assert page.locator("main > section:visible h1, main > section:visible h2").first.is_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), links.nth(i).inner_text()
    assert page.problems == []


def test_the_numbers_shown_are_the_numbers_measured(browser, tmp_path, demo_data):
    page = show(browser, tmp_path, demo_data)
    assert page.locator("h1").inner_text().replace("\n", " ") == report.verdict(demo_data)
    gate = page.locator(".gate li")
    assert gate.count() == len(demo_data["gate"])
    for i, check in enumerate(demo_data["gate"]):
        assert check["measured"] in gate.nth(i).inner_text()
    assert "prepared" in page.locator("#origin").inner_text()


def test_filters_and_links_work(browser, tmp_path, demo_data):
    page = show(browser, tmp_path, demo_data, "tests")
    page.get_by_label("Requirement").select_option("REQ-3")
    assert page.locator("#view-tests details.item").count() == 2
    page.get_by_label("Search").fill("exactly")
    assert page.locator("#view-tests output").inner_text() == "1 of 10"
    page.goto(page.url.split("#")[0] + "#tests/test_unknown_coupon_is_rejected")
    page.reload()
    assert page.locator("details[open] h2, details[open] summary").first.inner_text().startswith("TC-08")
    page.goto(page.url.split("#")[0] + "#mutants")
    page.locator(".dot").first.click()
    assert "Line 3" in page.locator(".picked").inner_text()
    page.get_by_label("Show", exact=True).select_option("missed")
    assert page.locator("#view-mutants output").inner_text() == "0 of 28"


@pytest.mark.parametrize("change", [
    {"run": None, "mutation": None, "gate": [], "history": [], "cases": [], "bugs": [], "test_code": "",
     "requirements": [], "status": "API error: x", "passed": False, "gaps": ["No tests have been written."]},
    {"requirements": [], "requirements_check": [], "bugs": [], "trace": [], "usage": [], "mode": "check"},
    {"mutation": None, "review": ["REQ-1: f(1). Unclear."], "status": "needs review", "passed": False},
    {"module": "<img src=x onerror=alert(1)>", "status": "</script><b>", "test_code": "def test_a(): '<!--'"},
])
def test_unusual_runs_are_shown_without_errors(browser, tmp_path, demo_data, change):
    page = show(browser, tmp_path, copy.deepcopy(demo_data) | change)
    for link in page.locator("#nav a").all():
        link.click()
    assert page.problems == [] and page.locator("main img, main b img").count() == 0


def test_a_long_file_is_folded_around_the_missed_bugs(browser, tmp_path, demo_data):
    data = copy.deepcopy(demo_data)
    data["source"] += "\n" * 300 + "last = 1\n"
    data["mutation"]["mutants"][0]["status"] = "survived"
    data["mutation"]["mutants"][0]["killed_by"] = []
    data["mutation"]["score"] = 91.25  # Python prints this as 91.2
    data["history"] = [data["history"][-1] | {"mutation": 91.25}]
    page = show(browser, tmp_path, data)
    assert "What the tests missed" in page.locator("main > section:visible").inner_text()
    page.goto(page.url.split("#")[0] + "#mutants")
    view, lines = page.locator("main > section:visible"), page.locator(".src li:not(.fold)")
    assert lines.count() <= 7 and view.locator(".dot.survived").is_visible()
    view.locator(".fold button").last.click()
    assert "last = 1" in view.locator(".src").inner_text()
    view.get_by_label("Show", exact=True).select_option("")
    assert 7 < lines.count() < 60 and "28 of 28" in view.locator("output").inner_text()
    view.get_by_role("button", name="Show all").click()
    assert lines.count() == len(data["source"].split("\n"))
    assert page.evaluate("[pct(91.25), pct(91.35), pct(100), pct(56.52)]") == ["91.2%", "91.3%", "100%", "56.5%"]
    assert page.problems == []


def test_filters_with_nothing_to_choose_are_left_out(browser, tmp_path, demo_data):
    data = copy.deepcopy(demo_data)
    data["requirements"], data["cases"] = [], [c | {"technique": "not recorded"} for c in data["cases"]]
    page = show(browser, tmp_path, data, "tests")
    labels = page.locator("section:visible .filters label").all_inner_texts()
    assert "Search" in labels and "Requirement" not in labels and "Technique" not in labels
    assert "not recorded" not in page.locator("section:visible summary").first.inner_text()
