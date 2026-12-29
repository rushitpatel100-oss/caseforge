"""A pytest plugin that records what each test did, in more detail than JUnit XML does."""

import _caseforge_guard  # noqa: F401, I001 - must come first

import json
import os

import pytest

RESULTS = os.environ.pop("CASEFORGE_RESULTS", "")
TARGET = os.path.realpath(os.environ.pop("CASEFORGE_TARGET", ""))
REVERSE = bool(os.environ.pop("CASEFORGE_REVERSE", ""))
tests: dict[str, dict] = {}
broken: list[str] = []


def pytest_collection_modifyitems(items):
    if REVERSE:
        items.reverse()


def pytest_collectreport(report):
    if report.failed:
        broken.append(report.nodeid)


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    entry = tests.setdefault(item.nodeid, {
        "name": item.nodeid.split("::")[-1], "function": getattr(item, "originalname", None) or item.name,
        "outcome": "passed", "seconds": 0.0, "error": "", "message": "", "strict": False, "from_code": False})
    entry["seconds"] = round(entry["seconds"] + report.duration, 4)
    known = hasattr(report, "wasxfail")
    if known and (mark := item.get_closest_marker("xfail")):
        entry["strict"] = bool(mark.kwargs.get("strict", item.config.getini("xfail_strict")))
    if report.failed:
        entry["outcome"] = "failed"
    elif report.skipped and entry["outcome"] == "passed":
        entry["outcome"] = "xfailed" if known else "skipped"
    if call.excinfo is not None and not entry["error"]:
        entry["error"] = call.excinfo.typename
        entry["message"] = str(call.excinfo.value)[:600]
        # An error raised inside the module under test is its behaviour. One raised in the test file is a broken test.
        entry["from_code"] = any(os.path.realpath(str(t.path)) == TARGET for t in call.excinfo.traceback)
    elif report.failed and not entry["error"]:  # a strict xfail that passed
        entry["error"], entry["message"] = "XPASS", str(report.longrepr)[:600]
    return report


def pytest_sessionfinish(session):
    if RESULTS:
        with open(RESULTS, "w", encoding="utf-8") as f:
            json.dump({"tests": tests, "broken": broken}, f)
