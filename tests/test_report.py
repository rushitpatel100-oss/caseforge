import copy
import json
import re

from caseforge import report


def embedded(html):
    return json.loads(re.search(r'<script type="application/json" id="data">(.*?)</script>', html, re.DOTALL)[1])


def test_the_page_holds_exactly_the_measured_data(demo_data):
    assert embedded(report.html(demo_data)) == json.loads(json.dumps(demo_data))


def test_report_escapes_html(demo_data):
    data = copy.deepcopy(demo_data)
    evil = "</script><script>alert(1)</script>{{JS}}<!--"
    data["module"] = data["test_code"] = data["bugs"][0]["summary"] = data["status"] = evil
    page = report.html(data)
    assert "<script>alert" not in page and embedded(page)["test_code"] == evil


def test_nothing_is_loaded_from_elsewhere(demo_data):
    page = report.html(demo_data).split('id="data"')[0]
    assert not re.search(r"(src|href)=[\"']?https?:|@import|url\(", page)
    assert "default-src 'none'" in page


def test_the_record_agrees_with_itself(demo_data):
    m, run = demo_data["mutation"], demo_data["run"]
    assert m["killed"] == sum(x["status"] in ("killed", "timeout") for x in m["mutants"]) and m["total"] == 28
    assert set(run["outcomes"]) == {c["test_name"] for c in demo_data["cases"]}
    assert {r["id"]: r["status"] for r in demo_data["requirements"]} == {
        "REQ-1": "tested", "REQ-2": "tested", "REQ-3": "defect", "REQ-4": "tested", "REQ-5": "tested"}
    assert demo_data["requirements"][2]["limits"] == [{"value": "100", "on_limit": True}]
    assert [h["turn"] for h in demo_data["history"]] == [3, 5, 6]


def test_a_confirmed_bug_can_be_reproduced(demo_data, tmp_path, monkeypatch, capsys):
    bug = demo_data["bugs"][0]
    assert (bug["evidence"], bug["required"], bug["observed"]) == ("confirmed", "returns 9000", "returns 10000")
    (tmp_path / "pricing.py").write_text(demo_data["source"])
    monkeypatch.syspath_prepend(str(tmp_path))
    exec(bug["script"], {})  # noqa: S102
    assert capsys.readouterr().out == "10000\n"


def test_the_summary_reads_well_and_survives_awkward_text(demo_data):
    text = report.summary(demo_data)
    assert "10 tests for pricing caught 28 of 28 deliberately planted bugs and show 1 real defect in the code." in text
    data = copy.deepcopy(demo_data)
    data["bugs"][0] |= {"summary": "a | b\nc", "evidence": "claimed"}
    assert "a \\| b<br>c" in report.summary(data) and "1 possible defect." in report.summary(data)


def test_a_run_without_tests_still_has_a_report(demo_data):
    data = copy.deepcopy(demo_data)
    data |= {"run": None, "mutation": None, "gate": [], "history": [], "cases": [], "bugs": [], "test_code": ""}
    assert "No tests could be run" in report.html(data)
