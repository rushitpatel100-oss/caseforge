import pytest
from helpers import bug, call, mismatch, module

from caseforge import demo
from caseforge.workspace import Workspace


@pytest.mark.parametrize("code, complaints", [
    ("import pytest\n@pytest.mark.skip\ndef test_a(): pass\ndef test_b(): assert 0",
     ["test_a is skipped", "test run fails"]),
    ("import pytest\n@pytest.mark.xfail\ndef test_a(): assert 0\ndef test_b(): assert 0", ["no bug was reported"]),
    ("def test_a(): pass", ["Branch coverage is 0.0%", "Mutation score is 0.0%", "REQ-1 has no test case",
                            "no planned test case: test_a", "check nothing: test_a"]),
])
def test_gate_rejects_cheating(ws, code, complaints):
    call(ws, "write_tests", code=code)
    gaps = "\n".join(ws.gaps())
    assert [c for c in complaints if c not in gaps] == []


XFAIL = "import pytest\nfrom pricing import order_total\n@pytest.mark.xfail(strict=True)\ndef test_bug():\n    "


def review(ws, code, bug=False):
    if bug:
        call(ws, "report_bugs", bugs=[{"requirement": "REQ-3", "summary": "", "expected": "", "actual": "",
                                       "test_name": "test_bug"}])
    call(ws, "write_tests", code=code)
    ws.measure(mutation=False)
    return "\n".join(ws.review())


def test_a_test_that_repeats_the_codes_wrong_answer_is_shown_for_review(ws):
    ws.checked = [mismatch()]
    code = "from pricing import order_total\ndef test_wrong():\n    assert order_total([(10000, 1)], None) == 10000"
    assert "expect what the code does: test_wrong" in review(ws, code)


@pytest.mark.parametrize("body, settled", [
    ("assert order_total([(10000, 1)]) == 9000", True),
    ("assert order_total([(10000, 1)]) == 1", False),  # xfail for a wrong reason
    ("assert False", False),
])
def test_only_a_bug_test_that_proves_the_mismatch_settles_it(ws, body, settled):
    ws.checked = [mismatch()]
    assert (review(ws, XFAIL + body, bug=True) == "") is settled


def test_required_exception_replaces_the_result(ws):
    ws.checked = [mismatch("order_total([])", "ValueError", "raises", "REQ-1")]
    code = "from pricing import order_total\ndef test_a(): assert order_total([]) == 799"
    assert "expect what the code does: test_a" in review(ws, code)


def test_files_outside_the_project_cannot_be_read(ws):
    for path in ("../../etc/passwd", "/etc/passwd", "../project-other/x"):
        with pytest.raises(ValueError, match="no such project file"):
            call(ws, "read_file", path=path)


def test_hidden_files_are_not_copied(tmp_path):
    project = tmp_path / "p"
    project.mkdir()
    (project / ".env").write_text("SECRET=1")
    (project / "m.py").write_text("X = 1")
    assert call(Workspace(project, project / "m.py", None, tmp_path / "s"), "list_files") == "m.py"


def test_a_passing_run_says_what_is_still_missing(ws):
    call(ws, "write_tests", code=demo.FULL_SUITE.format(marker=demo.XFAIL))
    answer = call(ws, "run_test_suite")
    assert "Still missing" in answer and "Use report_bugs" in answer and "exact function name" in answer
    call(ws, "plan_test_cases", cases=demo.FULL_PLAN)
    call(ws, "report_bugs", bugs=[demo.BUG])
    assert "Stop calling tools now" in call(ws, "run_test_suite")


def test_too_many_tests_are_kept_but_fail_the_gate(ws):
    ws.max_tests = 2
    assert "delete duplicates" in call(ws, "write_tests", code="".join(f"def test_{n}(): pass\n" for n in range(4)))
    assert any("There are 4 test functions, the limit is 2" in g for g in ws.gaps())
    assert "limit" not in call(ws, "edit_tests", remove="test_0, test_1, ")
    assert not any("test functions" in g for g in ws.gaps())


def test_the_whole_file_can_be_rewritten_only_until_it_works(ws):
    write = next(t for t in ws.tools() if t.name == "write_tests")
    for code in ("def test_a(): assert missing", "def test_a(): pass"):  # the first version does not work
        write.call({"code": code})
        ws.measure(mutation=False)
    assert "write_tests" not in [t.name for t in ws.tools()]
    with pytest.raises(ValueError, match="edit_tests"):
        write.call({"code": "def test_b(): pass"})
    assert ws.test_code == "def test_a(): pass"


OK = "import pytest\nfrom m import f\ndef test_ok(): assert f(1) == 2\n"
ADD_ONE = "def f(a):\n    return a + 1\n"


def test_an_honest_suite_passes_every_check(tmp_path):
    ws = module(tmp_path, ADD_ONE, OK)
    assert [c.key for c in ws.gate() if not c.passed] == []
    assert {c.key: c.measured for c in ws.gate()}["mutation"] == "100.0%"


@pytest.mark.parametrize("tests, bugs, check, complaint", [
    ("def test_b(): assert f(1) == f(1)\n", [], "assertions", "check nothing: test_b"),
    ("def test_b(): assert f(1) == 3 or True\n", [], "assertions", "check nothing: test_b"),
    ("def test_b():\n    with pytest.raises(Exception): f('x')\n", [], "assertions", "accept any error: test_b"),
    ("S = []\ndef test_b(): S.append(1); assert f(0) == 1\ndef test_c(): assert S == [1]\n", [],
     "stable", "in reverse order, these fail: test_c"),
    ("import pathlib\ndef test_b():\n    p = pathlib.Path('left'); n = p.exists(); p.write_text('x')\n"
     "    assert not n\n", [], "stable", "second time"),
    ("@pytest.mark.xfail\ndef test_b(): assert f(1) == 99\n", ["test_b"], "defects", "strict=True"),
    ("@pytest.mark.xfail(strict=True)\ndef test_b(): assert undefined == 1\n", ["test_b"], "defects",
     "the test itself is wrong: NameError"),
])
def test_ways_to_fool_the_first_version_of_the_gate(tmp_path, tests, bugs, check, complaint):
    """Every one of these passed the gate of version 0.1."""
    ws = module(tmp_path, ADD_ONE, OK + tests)
    call(ws, "report_bugs", bugs=[bug(b) for b in bugs])
    failed = {c.key: c.gaps for c in ws.gate() if not c.passed}
    assert list(failed) == [check] and complaint in failed[check][0]


def test_a_crash_inside_the_module_is_a_genuine_defect(tmp_path):
    ws = module(tmp_path, "def f(a):\n    return 10 // a\n", "import pytest\nfrom m import f\n"
                "def test_ok(): assert (f(2), f(11)) == (5, 0)\n"
                "@pytest.mark.xfail(strict=True)\ndef test_zero(): assert f(0) == 0\n")
    call(ws, "report_bugs", bugs=[bug("test_zero")])
    assert [c.key for c in ws.gate() if not c.passed] == []


def test_a_requirement_is_not_covered_by_a_longer_id(tmp_path):
    ws = module(tmp_path, ADD_ONE, OK, requirements="- REQ-1: a\n- REQ-10: b\n")
    ws.cases["test_ok"].requirement = "REQ-10"
    assert "REQ-1 has no test case." in ws.gaps() and "REQ-10 has no test case." not in ws.gaps()


def test_a_bug_that_only_the_model_claims_needs_a_person(tmp_path):
    """f(1) == 99 is required by nothing. The first version reported it as a found bug and passed."""
    ws = module(tmp_path, ADD_ONE, OK + "@pytest.mark.xfail(strict=True)\ndef test_b(): assert f(1) == 99\n")
    call(ws, "report_bugs", bugs=[bug("test_b", "REQ-1")])
    assert ws.gaps() == [] and ws.confirmed_bugs() == {}
    assert len(ws.review()) == 1 and "test_b" in ws.review()[0]


def test_a_bug_that_the_blind_check_supports_is_confirmed(ws):
    ws.checked = [mismatch()]
    assert review(ws, XFAIL + "assert order_total([(10000, 1)]) == 9000", bug=True) == ""
    assert ws.confirmed_bugs()["test_bug"].example.expected == "9000"


def test_tests_that_never_import_the_module_are_told_so(tmp_path):
    ws = module(tmp_path, ADD_ONE, "def test_a(): assert len('ab') == 2\n")
    assert any("never ran m.py" in g for g in ws.gaps())


def test_idle_tests_are_named(tmp_path):
    ws = module(tmp_path, ADD_ONE, OK + "def test_type(): assert isinstance(len('x'), int)\n")
    ws.measure(mutation=True)
    assert ws.idle_tests() == ["test_type"]
    assert "caught no mutant" in call(ws, "run_mutation_test")


def test_a_src_layout_is_imported_by_its_package_name(tmp_path):
    package = tmp_path / "p" / "src" / "shop"
    package.mkdir(parents=True)
    (package / "__init__.py").touch()
    (package / "tax.py").write_text("def tax(x):\n    return x * 2\n")
    ws = Workspace(tmp_path / "p", package / "tax.py", None, tmp_path / "s")
    call(ws, "write_tests", code="from shop.tax import tax\ndef test_a(): assert tax(3) == 6")
    ws.measure(mutation=True)
    assert (ws.module, ws.last_run.coverage, ws.last_mutation.score) == ("shop.tax", 100, 100)


def test_a_dangling_link_does_not_stop_the_copy(tmp_path):
    project = tmp_path / "p"
    project.mkdir()
    (project / "m.py").write_text("X = 1")
    try:
        (project / "gone").symlink_to(tmp_path / "nothing")
    except OSError:
        pytest.skip("this system does not allow links")
    assert call(Workspace(project, project / "m.py", None, tmp_path / "s"), "list_files") == "m.py"


def test_a_failing_run_leads_with_the_reasons_and_does_not_tick_the_mutation_score(tmp_path):
    noise = ("import warnings\ndef test_z():\n    for n in range(300): warnings.warn(f'number {n} ' + 'x' * 80)\n"
             "    assert f(1)")
    checks = {c.key: c for c in module(tmp_path, ADD_ONE, OK + "import subprocess, sys\ndef test_a():\n"
                                       "    assert not subprocess.call([sys.executable, '-V'])\n" + noise).gate()}
    reason = checks["tests"].gaps[0].splitlines()[1]
    assert reason.startswith("- test_a: PermissionError") and "--allow programs" in reason
    assert checks["mutation"].measured == "not measured" and not checks["mutation"].passed
