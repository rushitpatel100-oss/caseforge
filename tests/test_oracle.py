import json

import pytest
from helpers import mismatch, module

from caseforge import demo, oracle
from caseforge.runner import run_tests


def test_limits_are_found_in_the_requirements(ws):
    assert oracle.limits(ws.requirements) == [
        ("REQ-2", 1), ("REQ-2", 99), ("REQ-3", 100), ("REQ-4", 0), ("REQ-5", 50)]
    assert oracle.limits("A-1: Up to 1,500 items, 20% off.\nA-2: Costs 5 each.") == [("A-1", 1500)]


def test_missing_limits_are_asked_for_and_good_answers_kept(ws):
    store = {}
    tool = ws.expectation_tool(store)
    without = [e for e in demo.EXPECTATIONS if e["limit"] != "100.00"]
    with pytest.raises(ValueError, match="exactly on these limits: REQ-3 100") as error:
        tool.call({"examples": [*without, demo.AT_LIMIT | {"expected": "TBD"}]})
    assert "TBD" in str(error.value) and len(store) == len(without)
    assert tool.call({"examples": [demo.AT_LIMIT]}).startswith("Recorded")


@pytest.mark.parametrize("wrap", [lambda e: e, json.dumps])
def test_numbers_and_json_text_are_accepted(ws, wrap):
    store = {}
    tool = ws.expectation_tool(store, need_all=False)
    tool.call({"examples": wrap([demo.AT_LIMIT | {"expected": 9000, "limit": 100}])})
    assert store["order_total([(10000, 1)])"].expected == "9000"


def test_interface_hides_the_implementation():
    text, names = oracle.interface('"""Cents."""\nLIMIT = 7\ndef f(a: int = 1) -> int:\n    """Doc."""\n'
                                   "    return a > 7  # why\ndef _g(): pass\n")
    assert names == {"f"} and "f(a: int=1) -> int" in text and "Doc." in text and "Cents." in text
    assert "7" not in text and "why" not in text


@pytest.mark.parametrize("text, expected", [
    ("__import__('os').getcwd()", "1"), ("order_total(open('x'))", "1"), ("order_total([])", "1 if x else 2"),
    ("order_total(", "1"), ("other([])", "1")])
def test_only_literal_calls_of_the_target_are_run(ws, text, expected):
    with pytest.raises(ValueError, match="cannot use"):
        call_example = oracle.Example(requirement="R", call=text, working="", outcome="returns", expected=expected)
        oracle.validate(call_example, ws.functions)


def test_a_call_that_does_not_fit_the_signature_proves_nothing(ws):
    bad = mismatch("order_total()", "ValueError", "raises").example
    assert oracle.compare(ws.project, ws.module, [bad])[0][1] is None


def test_only_ids_that_name_a_requirement_count():
    text = "# Export (see ISO-8601)\n- REQ-1: Write UTF-8 text.\n  Dates follow ISO-8601.\n" \
           "- REQ-10: At most 5, see REQ-1."
    assert oracle.requirement_ids(text) == ["REQ-1", "REQ-10"]
    assert oracle.requirement_texts(text) == {"REQ-1": "Write UTF-8 text. Dates follow ISO-8601.",
                                              "REQ-10": "At most 5, see REQ-1."}
    assert oracle.limits(text) == [("REQ-10", 5)]
    assert oracle.requirement_ids("The shop (US-7) sells.") == ["US-7"]  # no line starts with an ID


@pytest.mark.parametrize("line, text", [
    ("- **REQ-1**: Sum.", "Sum"), ("## REQ-1 Sum.", "Sum"), ("| REQ-1 | Sum. |", "Sum"), ("1. [REQ-1] Sum.", "Sum"),
    ("REQ-1 \N{EN DASH} Sum.", "Sum")])
def test_requirement_text_is_found_in_common_layouts(line, text):
    assert oracle.requirement_texts(line)["REQ-1"].rstrip(".") == text


@pytest.mark.parametrize("text, expected", [
    ("Decimal('1.50')", "1.50"), ("[date(2026, 1, 31), -1.5, {'a': (None, True)}]", "2026"),
    ("timedelta(days=-1)", "-1 day")])
def test_plain_values_include_dates_and_decimals(text, expected):
    assert expected in str(oracle.value(text)) or expected in repr(oracle.value(text))


@pytest.mark.parametrize("text", [
    "open('x')", "Decimal.__class__", "[x for x in (1,)]", "[0] * 9", "date(2026, 13, 1)", "Decimal('x')", "f'{1}'",
    "{**{}}", "Decimal(*[1])", "lambda: 1"])
def test_anything_else_is_not_a_plain_value(text):
    with pytest.raises((ValueError, SyntaxError)):
        oracle.value(text)


def test_requirements_on_decimals_and_dates_are_checked_and_proved(tmp_path):
    source = ("from datetime import date\nfrom decimal import Decimal\n"
              "def fee(amount, day):\n    return amount * 2 if day > date(2026, 1, 31) else amount\n")
    ws = module(tmp_path, source, requirements="- REQ-1: Fees double from 2026-01-31.")
    e = oracle.validate(oracle.Example(
        requirement="REQ-1", call="fee(Decimal('1.50'), date(2026, 1, 31))", working="", outcome="returns",
        expected="Decimal('3.00')"), ws.functions)
    assert oracle.compare(ws.project, ws.module, [e]) == [("returns Decimal('1.50')", False)]
    fixed = ws.project.copy(tmp_path / "fixed", oracle.corrected(source, oracle.Checked(e, "", "conflict")))
    (fixed.root / "test_x.py").write_text(
        "from datetime import date\nfrom decimal import Decimal\nfrom m import fee\n"
        "def test_a(): assert fee(Decimal('1.5'), date(2026, 1, 31)) == 3 and fee(1, date(2026, 1, 30)) == 1")
    assert run_tests(fixed, ["test_x.py"]).ok


def test_the_code_under_test_is_guarded_during_the_check(tmp_path):
    outside = tmp_path / "outside"
    ws = module(tmp_path, f"def f(a):\n    open({str(outside)!r}, 'w')\n    return a\n")
    e = oracle.Example(requirement="R", call="f(1)", working="", outcome="returns", expected="1")
    [(actual, same)] = oracle.compare(ws.project, ws.module, [e])
    assert same is None and "CaseForge blocked files" in actual  # unusable, not a difference to the requirement
    assert not outside.exists()
