import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import SimpleNamespace

import pytest

import caseforge
from caseforge import agent, demo, oracle, report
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
                            "test_a has no planned test case"]),
])
def test_gate_rejects_cheating(ws, code, complaints):
    call(ws, "write_tests", code=code)
    gaps = "\n".join(ws.gaps())
    assert [c for c in complaints if c not in gaps] == []


def conflict(call="order_total([(10000, 1)])", expected="9000", outcome="returns", req="REQ-3"):
    example = oracle.Example(requirement=req, call=call, working="", outcome=outcome, expected=expected)
    return oracle.Checked(example, "returns 10000", "conflict")


XFAIL = "import pytest\nfrom pricing import order_total\n@pytest.mark.xfail(strict=True)\ndef test_bug():\n    "


def conflict_gaps(ws, code, bug="REQ-3"):
    ws.checked = [conflict()]
    if bug:
        call(ws, "report_bugs", bugs=[{"requirement": bug, "summary": "", "expected": "", "actual": "",
                                       "test_name": "test_bug"}])
    call(ws, "write_tests", code=code)
    ws.measure(mutation=False)
    return "\n".join(ws.conflict_gaps())


def test_gate_rejects_a_test_that_repeats_the_codes_wrong_answer(ws):
    code = "from pricing import order_total\ndef test_wrong():\n    assert order_total([(10000, 1)], None) == 10000"
    gaps = conflict_gaps(ws, code, bug=None)
    assert "test_wrong expects what the code does" in gaps and "The code breaks REQ-3" in gaps


@pytest.mark.parametrize("body, bug, accepted", [
    ("assert order_total([(10000, 1)]) == 9000", "REQ-3", True),
    ("assert order_total([(10000, 1)]) == 9000", "REQ-1", False),  # filed under another requirement
    ("assert order_total([(10000, 1)]) == 1", "REQ-3", False),  # xfail for a wrong reason
    ("assert False", "REQ-3", False),
])
def test_gate_accepts_only_a_bug_test_that_proves_the_requirement(ws, body, bug, accepted):
    assert (conflict_gaps(ws, XFAIL + body, bug) == "") is accepted


def test_required_exception_replaces_the_result(ws):
    ws.checked = [conflict("order_total([])", "ValueError", "raises", "REQ-1")]
    call(ws, "write_tests", code="from pricing import order_total\ndef test_a(): assert order_total([]) == 799")
    ws.measure(mutation=False)
    assert "test_a expects what the code does" in "\n".join(ws.conflict_gaps())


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
    bad = conflict("order_total()", "ValueError", "raises").example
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
    state = SimpleNamespace(requests=[], context=32768)
    replies = [demo.message(content, n) for n, content in enumerate(demo.SCRIPT)]

    class Api(BaseHTTPRequestHandler):
        def do_GET(self):
            self.reply(json.dumps({"models": [{"name": "qwen:9b", "context_length": state.context}]}))

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["content-length"])))
            if self.path == "/api/generate":
                return self.reply("{}", 200 if body["model"] == "qwen:9b" else 404)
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
    main_requests = api.requests[2:]
    assert {t["name"] for t in main_requests[0]["tools"]} >= {"write_tests", "report_bugs"}
    # History is append-only, which prompt caching and the API's thinking checks both rely on.
    for before, after in zip(main_requests, main_requests[1:], strict=False):
        assert after["messages"][: len(before["messages"])] == before["messages"]


def test_ollama_over_http(ws, api):
    assert agent.run(ws, agent.ollama("qwen:9b", api.url), log=lambda _: None).passed
    assert api.requests[0]["model"] == "qwen:9b"
    assert not {"fallbacks", "output_config", "cache_control"} & set(api.requests[0])


def test_ollama_setup_problems_are_explained(api):
    api.context = 4096
    with pytest.raises(ValueError, match="only 4096 tokens"):
        agent.ollama("qwen:9b", api.url)
    with pytest.raises(ValueError, match="ollama list"):
        agent.ollama("missing", api.url)
    with pytest.raises(ValueError, match="Is Ollama running"):
        agent.ollama("qwen:9b", "http://127.0.0.1:1")
