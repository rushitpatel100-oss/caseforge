import json

import pytest
from helpers import SAMPLE

from caseforge import cli, demo
from caseforge.cli import main


def test_demo_end_to_end(tmp_path):
    assert main(["demo", "--out", str(tmp_path)]) == 0
    run = json.loads((tmp_path / "run.json").read_text())
    assert [t["name"] for t in run["trace"] if t["kind"] == "gate"] == ["rejected", "passed"]
    assert run["bugs"][0]["requirement"] == "REQ-3"
    assert run["history"][-1]["mutation"] > run["history"][0]["mutation"]
    assert "Scripted demo" in (tmp_path / "report.html").read_text()
    assert "TC-10" in (tmp_path / "TEST_CASES.md").read_text()
    assert (tmp_path / "test_pricing_caseforge.py").exists()


def test_bad_input_exits_with_2(tmp_path, capsys):
    assert main(["generate", str(tmp_path / "missing.py"), "--out", str(tmp_path)]) == 2
    assert "not a Python file" in capsys.readouterr().err


def test_missing_credentials_are_explained(tmp_path, capsys, monkeypatch):
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert main(["generate", str(SAMPLE / "pricing.py"), "--out", str(tmp_path)]) == 2
    assert "SET ANTHROPIC_API_KEY" in capsys.readouterr().out.upper()


@pytest.fixture
def project(tmp_path, monkeypatch):
    """The sample as a user's project, with tests in their own folder."""
    (tmp_path / "tests").mkdir()
    for name in ("pricing.py", "requirements.md"):
        (tmp_path / name).write_text((SAMPLE / name).read_text())
    monkeypatch.chdir(tmp_path)
    return tmp_path


def check(*extra):
    return main(["check", "pricing.py", "--tests", "tests/test_pricing.py", "--out", "out", *extra])


GOOD = demo.FULL_SUITE.format(marker=demo.XFAIL)


def test_check_rejects_weak_tests_and_says_why(project, capsys):
    (project / "tests" / "test_pricing.py").write_text(demo.HAPPY_PATH)
    assert check("--requirements", "requirements.md") == 1
    out = capsys.readouterr().out
    assert "GAP Branch coverage: 84.0%" in out and "GAP Every requirement has a test: 0 of 5" in out
    data = json.loads((project / "out" / "run.json").read_text())
    assert (data["mode"], data["turns"], data["status"]) == ("check", 0, "quality gate not met")
    assert "raise ValueError('unknown coupon')" in (project / "out" / "summary.md").read_text()


def test_check_accepts_good_tests_and_leaves_them_alone(project):
    test = project / "tests" / "test_pricing.py"
    test.write_text(GOOD)
    assert check() == 0
    assert test.read_text() == GOOD and not (project / "out" / "TEST_CASES.md").exists()
    assert check("--fail-on-bugs") == 1  # the strict xfail stands for a known defect


def test_check_links_tests_by_requirement_ids_in_the_test_or_by_a_plan(project, tmp_path):
    test = project / "tests" / "test_pricing.py"
    test.write_text(GOOD.replace("def test_sums_price", "# REQ-1\ndef test_sums_price")
                    .replace("def test_unknown_coupon", "def test_req_4_unknown_coupon"))
    check("--requirements", "requirements.md")
    status = {r["id"]: r["tests"] for r in json.loads((project / "out" / "run.json").read_text())["requirements"]}
    assert status == {"REQ-1": ["test_sums_price_times_quantity"], "REQ-2": [],
                      "REQ-3": ["test_discount_applies_at_exactly_100_dollars"],
                      "REQ-4": ["test_req_4_unknown_coupon_is_rejected"], "REQ-5": []}
    test.write_text(GOOD)
    (project / "plan.json").write_text(json.dumps({"cases": demo.FULL_PLAN}))
    assert check("--requirements", "requirements.md", "--plan", "plan.json") == 0


@pytest.mark.parametrize("path, message", [("tests/none.py", "no such test file"), ("../x.py", "outside the project")])
def test_check_explains_wrong_test_paths(project, capsys, path, message):
    (project.parent / "x.py").write_text("")
    assert main(["check", "pricing.py", "--tests", path]) == 2
    assert message in capsys.readouterr().err


def test_settings_come_from_pyproject_and_the_command_line_wins(tmp_path):
    (tmp_path / "pyproject.toml").write_text(
        "[tool.caseforge]\nmin-coverage = 75\nmin_mutation = 60.5\nallow = ['network']\nmodel = 'm'\n")
    parse = cli.parser(cli.settings(tmp_path)).parse_args
    args = parse(["generate", "x.py", "--min-mutation", "99"])
    assert (args.min_coverage, args.min_mutation, args.allow, args.model) == (75, 99, ["network"], "m")
    assert not hasattr(parse(["check", "x.py", "--tests", "t.py"]), "model")


@pytest.mark.parametrize("line, message", [
    ("speed = 1", "unknown setting speed"), ("max-turns = 'x'", "must be a int"), ("max-turns = true", "must be a int"),
    ("max-turns = 0", "at least 1"), ("min-coverage = 101", "between 0 and 100"), ("allow = ['all']", "may contain"),
    ("oops", "pyproject.toml")])
def test_wrong_settings_are_explained(tmp_path, line, message):
    (tmp_path / "pyproject.toml").write_text(f"[tool.caseforge]\n{line}\n")
    with pytest.raises(ValueError, match=message):
        cli.settings(tmp_path)


def test_no_settings_are_fine(tmp_path):
    assert cli.settings(tmp_path) == {}


@pytest.mark.parametrize("option", ["--min-coverage=-1", "--min-mutation=101", "--max-turns=0", "--max-mutants=x"])
def test_limits_out_of_range_are_refused(option):
    with pytest.raises(SystemExit):
        cli.parser({}).parse_args(["generate", "x.py", option])


def test_a_report_can_be_built_again_from_its_data(tmp_path, demo_data, capsys):
    (tmp_path / "run.json").write_text(json.dumps(demo_data))
    assert main(["report", str(tmp_path / "run.json"), "--out", str(tmp_path / "new")]) == 0
    assert "pricing" in (tmp_path / "new" / "report.html").read_text()
    (tmp_path / "old.json").write_text('{"model": "x"}')
    assert main(["report", str(tmp_path / "old.json")]) == 2
    assert "Run it again" in capsys.readouterr().err


@pytest.mark.parametrize("args, message", [
    (["generate", "missing.py"], "it does not exist"), (["generate", "notes.md"], "is not a Python file"),
    (["report", "notes.md"], "is not a run.json")])
def test_wrong_paths_get_a_clear_message(tmp_path, monkeypatch, capsys, args, message):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "notes.md").write_text("notes")
    assert cli.main(args) == 2
    assert message in capsys.readouterr().err


def test_version(capsys):
    with pytest.raises(SystemExit) as done:
        cli.main(["--version"])
    assert done.value.code == 0 and capsys.readouterr().out.startswith("caseforge 0.")


def test_the_time_limit_for_slow_tests_can_be_raised(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "m.py").write_text("def f(a):\n    return a + 1\n")
    (tmp_path / "test_m.py").write_text("import time\nfrom m import f\ndef test_f():\n    time.sleep(3)\n"
                                        "    assert f(1) == 2\n")
    assert cli.main(["check", "m.py", "--tests", "test_m.py", "--timeout", "2"]) == 1
    assert "timed out" in capsys.readouterr().out
    assert cli.main(["check", "m.py", "--tests", "test_m.py", "--timeout", "30"]) == 0
