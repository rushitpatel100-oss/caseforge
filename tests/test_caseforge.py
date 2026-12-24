import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest

import caseforge
from caseforge import agent, demo, editing, oracle, report
from caseforge.cli import main
from caseforge.runner import mutants, run_tests
from caseforge.workspace import Workspace

SAMPLE = Path(caseforge.__file__).parent / "sample"


@pytest.fixture
def ws(tmp_path):
    return Workspace(SAMPLE, SAMPLE / "pricing.py", SAMPLE / "requirements.md", tmp_path)


def call(ws, tool, **args):
    return next(t for t in ws.tools() if t.name == tool).call(args)


def test_demo_end_to_end(tmp_path):
    assert main(["demo", "--out", str(tmp_path)]) == 0
    run = json.loads((tmp_path / "run.json").read_text())
    assert [t["name"] for t in run["trace"] if t["kind"] == "gate"] == ["rejected", "passed"]
    assert run["bugs"][0]["requirement"] == "REQ-3"
    assert run["history"][-1]["mutation"] > run["history"][0]["mutation"]
    assert "scripted demo" in (tmp_path / "report.html").read_text()
    assert "TC-10" in (tmp_path / "TEST_CASES.md").read_text()
    assert (tmp_path / "test_pricing_caseforge.py").exists()


def test_mutants_plant_one_bug_each_and_leave_the_source_alone():
    found = dict(mutants("def f(a, b):\n    return a < b and a + 1 > 0\n"))
    assert "line 2: `a < b` -> `a <= b`" in found
    assert all(code.count("\n") == 1 for code in found.values())
    assert len(set(found.values())) == len(found) == 6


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


def mismatch(call="order_total([(10000, 1)])", expected="9000", outcome="returns", req="REQ-3"):
    example = oracle.Example(requirement=req, call=call, working="", outcome=outcome, expected=expected)
    return oracle.Checked(example, "returns 10000", "conflict")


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


def test_a_wrong_blind_answer_forces_no_bug_but_is_no_clean_pass(ws):
    """Seen with a 9B model: it took the subtotal for the final price, twice."""
    wrong = demo._example("REQ-1", "order_total([(5, 2)])", "5 * 2 = 10", "10")
    script = [[("record_expectations", {"examples": [*demo.EXPECTATIONS, wrong]})],
              [("record_expectations", {"examples": [demo.AT_LIMIT, wrong]})], *demo.SCRIPT[2:]]
    result = agent.run(ws, demo.scripted_model(script), log=lambda _: None)
    assert (result.status, result.passed, result.gaps) == ("needs review", False, [])
    assert len(result.review) == 1 and "order_total([(5, 2)])" in result.review[0]
    assert [b.requirement for b in ws.bugs.values()] == ["REQ-3"]
    assert "Needs your review" in report.html(ws, result, "x")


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


def test_required_exception_replaces_the_result(ws):
    ws.checked = [mismatch("order_total([])", "ValueError", "raises", "REQ-1")]
    code = "from pricing import order_total\ndef test_a(): assert order_total([]) == 799"
    assert "expect what the code does: test_a" in review(ws, code)


@pytest.mark.parametrize("second, verdict", [
    ("9000", "conflict"), ("10000", "withdrawn"), ("8000", "unresolved"), (None, "unresolved")])
def test_a_mismatch_needs_two_equal_blind_answers(ws, second, verdict):
    first = [("record_expectations", {"examples": demo.EXPECTATIONS})]
    again = [("record_expectations", {"examples": [demo.AT_LIMIT | {"expected": second}]})] if second else "Not sure."
    agent.run(ws, demo.scripted_model([first, again, "Done."]), max_gate_checks=1, log=lambda _: None)
    assert [c.verdict for c in ws.checked if c.example.call == "order_total([(10000, 1)])"] == [verdict]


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
    assert oracle.compare(ws.root, ws.module, [bad])[0][1] is None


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


SUITE = """\"\"\"Doc.\"\"\"
from m import f

# keep me
class TestA:
    @staticmethod
    def helper(): pass

    @mark
    def test_a(self):
        assert f(1) == 1

    def test_b(self): pass

class TestB:
    def test_c(self): pass

def test_d(): pass
"""


def test_single_tests_are_replaced_added_and_removed():
    sent = ("import pytest\nfrom m import f\n\n@pytest.mark.x\ndef test_a(self):\n    assert f(2)\n\n"
            "def test_e():\n    pass\n")
    new, _ = editing.edit(SUITE, sent, ["test_c", "test_d"])
    assert new.startswith('"""Doc."""\nimport pytest\nfrom m import f\n') and new.count("import f") == 1
    assert "    @pytest.mark.x\n    def test_a(self):\n        assert f(2)\n\n    def test_b" in new
    assert "# keep me" in new and "@mark\n" not in new and "TestB" not in new and "test_d" not in new
    assert editing.count_tests(new) == 3


@pytest.mark.parametrize("code, remove, problem", [
    ("def test_new(self): self.x()", "", "uses self"), ("print(1)", "", "send only complete"),
    ("def test_a():\nassert 1", "", "The line is: assert 1"),
    ("", "test_x", "no test named test_x"), ("", "", "send code")])
def test_bad_edits_change_nothing(ws, code, remove, problem):
    call(ws, "write_tests", code=SUITE)
    with pytest.raises(ValueError, match=problem):
        call(ws, "edit_tests", code=code, remove=remove)
    assert ws.test_code == (ws.root / ws.test_file).read_text() == SUITE


@pytest.mark.parametrize("code, remove, expected", [
    ("def test_a(): X", "", "    def test_a(self): X"),  # self is added in a class
    ("def test_a(p): X", "", "    def test_a(self, p): X"),
    ("def test_d(self): X", "", "def test_d(): X"),  # and dropped outside one
    ("def test_d(self, p): X", "", "def test_d(p): X"),
    ("def test_a(self): X", "test_a", "    def test_a(self): X"),  # removed and sent: replaced where it was
    ("class TestA:\n    @mark2\n    def test_a(self): X", "", "    @mark2\n    def test_a(self): X\n\n    def test_b"),
    ("class TestA:\n    def test_new(self): X", "", "    def test_b(self): pass\n\n    def test_new(self): X\n"),
    ("class TestNew:\n    def test_d(self): X", "", "\n\n\nclass TestNew:\n    def test_d(self): X\n"),
    ("def test_d(): X", "test_x", "\ndef test_d(): X"),  # an unknown name does not stop the rest
])
def test_edits_are_taken_in_any_sensible_form(ws, code, remove, expected):
    """A 9B model had 21 of 27 edits refused over such details."""
    call(ws, "write_tests", code=SUITE)
    answer = call(ws, "edit_tests", code=code, remove=remove)
    assert expected in ws.test_code and ("no test named" in answer) == (remove == "test_x")
    name = expected.split("def ")[-1].split("(")[0] if "test_b" not in expected else "test_a"
    assert ws.test_code.count(f"def {name}(") == (0 if name == "test_b" else 1)


def test_constants_and_a_whole_file_can_be_sent_as_an_edit():
    old = "import a\n\nX = 1\n\ndef test_a(): pass\n"
    new, _ = editing.edit(old, '"""Doc."""\nimport a\nX = 2\nY = 3\ndef test_b(): pass', [])
    assert [line for line in new.splitlines() if line] == [
        "import a", "Y = 3", "X = 2", "def test_a(): pass", "def test_b(): pass"]


def test_tests_without_a_check_are_found():
    code = """
def check(x): assert x
def outer(x): check(x)
class TestA:
    def test_empty(self): "Doc."
    def test_method(self): self.assertEqual(1, 1)
def test_forgot(): expected = 1
def test_true(): assert True
def test_helper(): outer(1)
def test_raises():
    with pytest.raises(ValueError): f()
"""
    assert sorted(editing.without_checks(code)) == ["test_empty", "test_forgot", "test_true"]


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


@pytest.mark.parametrize("tests", ["", "def test_a(): assert missing", "import missing"])
def test_a_failed_run_still_shows_confirmed_differences(ws, tests):
    first = [*demo.EXPECTATIONS[1:], demo.EXPECTATIONS[0] | {"expected": "1"}]
    second = [demo.AT_LIMIT, demo.EXPECTATIONS[0] | {"expected": "2"}]
    script = [[("record_expectations", {"examples": first})],
              [("record_expectations", {"examples": second})],
              [("write_tests", {"code": tests})] if tests else "Done.", "Done."]
    result = agent.run(ws, demo.scripted_model(script), max_gate_checks=1, log=lambda _: None)
    assert result.status == "quality gate not met" and not result.passed
    assert len(result.review) == 1 and "order_total([(10000, 1)])" in result.review[0]  # the unclear one is left out
    assert "Needs your review" in report.html(ws, result, "x")


def test_module_inside_a_package(tmp_path):
    package = tmp_path / "p" / "shop"
    package.mkdir(parents=True)
    (package / "__init__.py").touch()
    (package / "tax.py").write_text("from shop import __name__ as n\ndef tax(x):\n    return x * 2\n")
    ws = Workspace(tmp_path / "p", package / "tax.py", None, tmp_path / "s")
    call(ws, "write_tests", code=f"from {ws.module} import tax\ndef test_a(): assert tax(3) == 6")
    ws.measure(mutation=True)
    assert ws.module == "shop.tax" and ws.last_run.coverage == 100 and ws.last_mutation.score == 100


def test_generated_tests_cannot_see_api_keys(ws, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "secret")
    (ws.root / "test_x.py").write_text("import os\ndef test_a(): assert 'ANTHROPIC_API_KEY' not in os.environ")
    assert run_tests(ws.root, ws.target, "test_x.py").ok


def test_endless_test_is_stopped(ws):
    (ws.root / "test_x.py").write_text("def test_a():\n    while True: pass")
    run = run_tests(ws.root, ws.target, "test_x.py", timeout=3)
    assert not run.ok and "Timed out" in run.output


def test_tool_mistakes_go_back_to_the_model(ws):
    ws.requirements = ""  # no requirements, so no blind step
    script = [[("write_tests", {"code": "def ("}), ("no_such_tool", {}), ("read_file", {})], "Done."]
    result = agent.run(ws, demo.scripted_model(script), max_gate_checks=1, log=lambda _: None)
    assert [t["detail"].startswith("Error") for t in result.trace[:3]] == [True] * 3
    assert not result.passed and result.status == "quality gate not met"
    assert 'Sent: {"code": "def ("}' in result.trace[0]["detail"]


def test_turn_limit_stops_the_loop(ws):
    ws.requirements = ""
    result = agent.run(ws, demo.scripted_model([[("list_files", {})]] * 5), max_turns=2, log=lambda _: None)
    assert result.turns == 2 and result.status == "turn limit reached"


def test_report_escapes_html(ws):
    ws.test_code = "<script>alert(1)</script>"
    assert "<script>" not in report.html(ws, agent.Result(), "<b>x</b>")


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
def api(monkeypatch):
    """A local server that plays the scripted replies and records what the real SDK sends."""
    state = SimpleNamespace(requests=[], context=32768, drops=0)
    replies = [demo.message(content, n) for n, content in enumerate(demo.SCRIPT)]

    class Api(BaseHTTPRequestHandler):
        def do_GET(self):
            self.reply(json.dumps({"models": [{"name": "qwen:9b", "context_length": state.context}]}))

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["content-length"])))
            if self.path == "/api/generate":
                return self.reply("{}", 200 if body["model"] == "qwen:9b" else 404)
            if state.drops:
                state.drops -= 1
                self.close_connection = True
                return None
            state.requests.append(body)
            self.reply(replies[len(state.requests) - 1].model_dump_json())

        def reply(self, text, status=200):
            self.send_response(status)
            self.send_header("content-type", "application/json")
            self.send_header("content-length", str(len(text.encode())))
            self.end_headers()
            self.wfile.write(text.encode())

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Api)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    state.url = f"http://127.0.0.1:{server.server_port}"
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    yield state
    server.shutdown()


def test_claude_over_http(ws, api, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_BASE_URL", api.url)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    assert agent.run(ws, agent.claude("claude-opus-5-6", "medium"), log=lambda _: None).passed
    first = api.requests[0]
    assert first["output_config"] == {"effort": "medium"} and first["fallbacks"] == "default"
    # The first two conversations are blind: one tool, and nothing from the function body.
    for blind in api.requests[:2]:
        assert [t["name"] for t in blind["tools"]] == ["record_expectations"]
        assert "10_000" not in json.dumps(blind) and "COUPONS" not in json.dumps(blind)
    assert "9000" not in json.dumps(api.requests[1])  # the second look is not told the first answer
    assert "- REQ-3: order_total" not in json.dumps(api.requests[1])  # nor which requirement it was for
    main_requests = api.requests[2:]
    assert {t["name"] for t in main_requests[0]["tools"]} >= {"write_tests", "report_bugs"}
    # History is append-only, which prompt caching and the API's thinking checks both rely on.
    for before, after in zip(main_requests, main_requests[1:], strict=False):
        assert after["messages"][: len(before["messages"])] == before["messages"]


def test_ollama_over_http(ws, api):
    assert agent.run(ws, agent.ollama("qwen:9b", api.url), log=lambda _: None).passed
    assert api.requests[0]["model"] == "qwen:9b"
    assert not {"fallbacks", "output_config", "cache_control"} & set(api.requests[0])


def test_lost_connection_to_ollama_is_retried(ws, api):
    model = agent.ollama("qwen:9b", api.url, pause=0)
    api.drops = 2
    result = agent.run(ws, model, log=lambda _: None)
    assert result.passed and result.turns == len(demo.SCRIPT) and api.drops == 0


def test_ollama_that_stays_away_or_comes_back_too_small_ends_the_run(ws, api):
    model = agent.ollama("qwen:9b", api.url, pause=0)
    api.drops, api.context = 1, 4096
    assert "only 4096 tokens" in agent.run(ws, model, log=lambda _: None).status
    api.drops, api.context = 99, 32768
    assert agent.run(ws, model, log=lambda _: None).status.startswith("API error")
    assert api.drops == 99 - agent.RECONNECTS - 1


def test_ollama_setup_problems_are_explained(api):
    api.context = 4096
    with pytest.raises(ValueError, match="only 4096 tokens"):
        agent.ollama("qwen:9b", api.url)
    with pytest.raises(ValueError, match="ollama list"):
        agent.ollama("missing", api.url)
    with pytest.raises(ValueError, match="Is Ollama running"):
        agent.ollama("qwen:9b", "http://127.0.0.1:1")
