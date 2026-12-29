import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace

import pytest

from caseforge import agent, demo, record, report


def test_a_wrong_blind_answer_forces_no_bug_but_is_no_clean_pass(ws):
    """Seen with a 9B model: it took the subtotal for the final price, twice."""
    wrong = demo._example("REQ-1", "order_total([(5, 2)])", "5 * 2 = 10", "10")
    script = [[("record_expectations", {"examples": [*demo.EXPECTATIONS, wrong]})],
              [("record_expectations", {"examples": [demo.AT_LIMIT, wrong]})], *demo.SCRIPT[2:]]
    result = agent.run(ws, demo.scripted_model(script), log=lambda _: None)
    assert (result.status, result.passed, result.gaps) == ("needs review", False, [])
    assert len(result.review) == 1 and "order_total([(5, 2)])" in result.review[0]
    assert [b.requirement for b in ws.bugs.values()] == ["REQ-3"]
    assert "### Needs a person" in report.summary(record.build(ws, result, "x", "live"))


@pytest.mark.parametrize("second, verdict", [
    ("9000", "conflict"), ("10000", "withdrawn"), ("8000", "unresolved"), (None, "unresolved")])
def test_a_mismatch_needs_two_equal_blind_answers(ws, second, verdict):
    first = [("record_expectations", {"examples": demo.EXPECTATIONS})]
    again = [("record_expectations", {"examples": [demo.AT_LIMIT | {"expected": second}]})] if second else "Not sure."
    agent.run(ws, demo.scripted_model([first, again, "Done."]), max_gate_checks=1, log=lambda _: None)
    assert [c.verdict for c in ws.checked if c.example.call == "order_total([(10000, 1)])"] == [verdict]


def test_a_model_that_repeats_itself_in_the_blind_step_is_stopped(ws):
    """Seen with a 4B model: it sent the same results again and again and never the missing ones."""
    same = [("record_expectations", {"examples": demo.EXPECTATIONS[:1]})]
    result = agent.run(ws, demo.scripted_model([same, same, same, "Done."]), max_gate_checks=1, log=lambda _: None)
    assert [t["name"] for t in result.trace].count("record_expectations") == 3
    assert [c.verdict for c in ws.checked] == ["agrees"]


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
    assert "### Needs a person" in report.summary(record.build(ws, result, "x", "live"))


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


def test_thinking_can_be_switched_off_for_ollama(ws, api):
    for think in (True, False):
        agent.ollama("qwen:9b", api.url, think=think)([{"role": "user", "content": "x"}], [])
    assert [r.get("thinking") for r in api.requests] == [None, {"type": "disabled"}]


@pytest.mark.parametrize("host, url", [
    ("", "http://localhost:11434"), ("0.0.0.0", "http://localhost:11434"),  # noqa: S104
    (":9000", "http://localhost:9000"),
    ("10.0.0.5:11434", "http://10.0.0.5:11434"), ("https://ai.example.com/", "https://ai.example.com:443")])
def test_ollama_is_found_through_its_own_variable(monkeypatch, host, url):
    monkeypatch.setenv("OLLAMA_HOST", host)
    assert agent.ollama_url() == url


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


def quiet(ws, script, **options):
    return agent.run(ws, demo.scripted_model(script), log=lambda _: None, **options)


def cut_off(content):
    return demo.message(content).model_copy(update={"stop_reason": "max_tokens"})


def test_a_reply_cut_off_at_the_length_limit_is_dropped_and_asked_for_again(ws):
    ws.requirements, seen = "", []
    replies = iter([cut_off([("write_tests", {"code": "def test_half(): assert 1"})]), demo.message("Done.")])

    def model(messages, tools):
        seen.append(list(messages))
        return next(replies)

    result = agent.run(ws, model, max_gate_checks=1, log=lambda _: None)
    assert result.status == "quality gate not met" and ws.test_code == ""
    assert "cut off" in seen[1][-1]["content"] and all(m["role"] == "user" for m in seen[1])


def test_replies_that_are_cut_off_again_and_again_end_the_run(ws):
    ws.requirements = ""
    replies = iter([cut_off("...")] * 9)
    result = agent.run(ws, lambda *_: next(replies), log=lambda _: None)
    assert result.status == "model stopped: max_tokens" and result.turns == agent.CUT_OFF + 1


def test_an_interrupted_run_keeps_its_results(ws):
    first = iter([demo.message([("write_tests", {"code": demo.HAPPY_PATH})], n) for n in range(1)])
    ws.requirements = ""

    def model(messages, tools):
        try:
            return next(first)
        except StopIteration:
            raise KeyboardInterrupt from None

    result = agent.run(ws, model, log=lambda _: None)
    assert result.status == "interrupted" and not result.passed
    data = record.build(ws, result, "x", "live")
    assert data["run"]["coverage"] == 84 and data["history"][0]["tests"] == 3


def test_an_unexpected_error_in_a_tool_goes_back_to_the_model(ws, monkeypatch):
    ws.requirements = ""
    monkeypatch.setattr(ws, "save_tests", lambda code: 1 // 0)
    result = quiet(ws, [[("write_tests", {"code": "x"})], "Done."], max_gate_checks=1)
    assert result.trace[0]["detail"].startswith("Error: ZeroDivisionError")


def test_usage_is_recorded_per_call_and_adds_up(ws):
    ws.requirements = ""
    reply = demo.message("Done.")
    reply.usage.input_tokens, reply.usage.cache_read_input_tokens, reply.usage.output_tokens = 10, 200, 5
    result = agent.run(ws, lambda *_: reply, max_gate_checks=2, log=lambda _: None)
    assert (result.input_tokens, result.output_tokens) == (420, 10)
    assert [(u["turn"], u["input"], u["cache_read"], u["output"]) for u in result.usage] == [
        (1, 10, 200, 5), (2, 10, 200, 5)]


def test_a_module_without_functions_says_that_nothing_was_checked_beforehand(ws):
    ws.functions = set()
    result = quiet(ws, ["Done."], max_gate_checks=1)
    assert "no public functions" in result.trace[0]["detail"]
