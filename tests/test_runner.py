import os
import time

import pytest
from helpers import call, module

from caseforge.runner import run_mutation, run_tests
from caseforge.workspace import Workspace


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
    assert run_tests(ws.project, ["test_x.py"]).ok


def test_endless_test_is_stopped(ws):
    (ws.root / "test_x.py").write_text("def test_a():\n    while True: pass")
    run = run_tests(ws.project, ["test_x.py"], timeout=3)
    assert not run.ok and "Timed out" in run.output


def attempt(ws, body, **options):
    (ws.root / "test_x.py").write_text(
        f"import os, pathlib, socket, subprocess, sys, tempfile\ndef test_a():\n    {body}\n")
    return run_tests(ws.project, ["test_x.py"], **options)


@pytest.mark.parametrize("body, kind", [
    ("socket.create_connection(('example.com', 443), 5)", "network"),
    ("socket.create_connection(('192.0.2.1', 443), 5)", "network"),
    ("subprocess.run([sys.executable, '-c', ''])", "programs"),
    ("os.system('echo hi')", "programs"),
    ("open(OUTSIDE, 'w')", "files"), ("os.open(OUTSIDE, os.O_CREAT | os.O_WRONLY)", "files"),
    ("os.remove(OUTSIDE)", "files"), ("os.rename('m.py', OUTSIDE)", "files"),
    ("pathlib.Path(OUTSIDE + '-folder').mkdir()", "files"),
])
def test_side_effects_are_refused(tmp_path, body, kind):
    outside = tmp_path / "outside"
    outside.write_text("precious")
    ws = module(tmp_path, "X = 1")
    run = attempt(ws, body.replace("OUTSIDE", repr(str(outside))))
    assert not run.ok and f"CaseForge blocked {kind}" in run.output and f"--allow {kind}" in run.output
    assert outside.read_text() == "precious" and not (tmp_path / "outside-folder").exists()


@pytest.mark.parametrize("body", [
    "s = socket.create_server(('127.0.0.1', 0)); socket.create_connection(s.getsockname()).close(); s.close()",
    "pathlib.Path('here.txt').write_text('x'); os.remove('here.txt')",
    "tempfile.TemporaryDirectory().cleanup(); pathlib.Path.home().joinpath('x').write_text('x')",
    "open(os.devnull, 'w').close(); open(__file__).close()",
])
def test_harmless_work_is_allowed(ws, body):
    run = attempt(ws, body)
    assert run.ok, run.output


def test_the_guard_can_be_opened(tmp_path):
    ws = module(tmp_path, "X = 1", allow=("programs", "files"))
    outside = tmp_path / "outside"
    assert attempt(ws, f"subprocess.run([sys.executable, '-c', '']); open({str(outside)!r}, 'w')").ok
    assert outside.exists()


def test_programs_that_a_test_left_running_are_stopped(tmp_path):
    ws = module(tmp_path, "X = 1", allow=("programs", "files"))
    alive = tmp_path / "alive"
    child = f"import time\nwhile True: open({str(alive)!r}, 'w').close(); time.sleep(.05)"
    run = attempt(ws, f"subprocess.Popen([sys.executable, '-c', {child!r}])\n    while True: pass", timeout=4)
    assert run.timed_out and alive.exists()
    time.sleep(.3)
    alive.unlink()
    time.sleep(.5)
    assert not alive.exists()


def test_a_test_cannot_fake_success_by_ending_the_process(ws):
    run = attempt(ws, "os._exit(0)")
    assert not run.ok and "before pytest finished" in run.output


@pytest.mark.skipif(os.uname().sysname != "Linux" if hasattr(os, "uname") else True, reason="limit is Linux only")
def test_memory_is_limited(ws):
    run = attempt(ws, "bytearray(5 * 1024 ** 3)")
    assert not run.ok and "MemoryError" in run.output


def test_details_are_recorded_per_parameter_set(ws):
    (ws.root / "test_x.py").write_text(
        "import pytest\n@pytest.mark.parametrize('n', [1, 2])\ndef test_a(n): assert n == 1\n"
        "@pytest.mark.xfail(strict=True)\ndef test_b(): assert 0, 'why'\n"
        "class TestC:\n    @pytest.mark.skip\n    def test_c(self): pass\n")
    run = run_tests(ws.project, ["test_x.py"])
    assert run.outcomes == {"test_a": "failed", "test_b": "xfailed", "test_c": "skipped"}
    assert [(d["name"], d["outcome"], d["error"]) for d in run.details][:3] == [
        ("test_a[1]", "passed", ""), ("test_a[2]", "failed", "AssertionError"), ("test_b", "xfailed", "AssertionError")]
    assert run.details[2]["strict"] and "why" in run.details[2]["message"]


def test_the_main_block_counts_neither_for_coverage_nor_as_a_mutant(tmp_path):
    ws = module(tmp_path, "def f(a):\n    return a + 1\n\nif __name__ == '__main__':\n    print(f(1) + 5)\n",
                "from m import f\ndef test_a(): assert f(1) == 2\n")
    ws.measure(mutation=True)
    assert (ws.last_run.coverage, ws.last_mutation.score) == (100, 100)
    assert {m.line for m in ws.last_mutation.mutants} == {2}


def test_every_mutant_knows_which_tests_caught_it(tmp_path):
    ws = module(tmp_path, "def f(a):\n    return a + 1\n\ndef g(a):\n    return a - 5\n\ndef h():\n    return 7\n",
                "from m import f, g\ndef test_f(): assert f(1) == 2\ndef test_g(): g(1)\n")
    ws.measure(mutation=True)
    found = {str(m): (m.status, m.killed_by) for m in ws.last_mutation.mutants}
    assert found["line 2: `a + 1` -> `a - 1`"] == ("killed", ["test_f"])
    assert found["line 5: `a - 5` -> `a + 5`"] == ("survived", [])
    assert found["line 8: `7` -> `8`"] == ("not covered", [])
    assert sum("no test runs this line" in s for s in ws.last_mutation.survivors) == 2


def test_an_endless_mutant_is_stopped_and_counted_apart(tmp_path):
    ws = module(tmp_path, "def f(n):\n    i = 0\n    while i < n:\n        i += 1\n    return i\n",
                "from m import f\ndef test_f(): assert (f(0), f(3)) == (0, 3)\n")
    ws.measure(mutation=True)
    assert [str(m) for m in ws.last_mutation.mutants if m.status == "timeout"] == ["line 4: `i += 1` -> `i -= 1`"]
    assert ws.last_mutation.score == 100


def test_the_time_limit_for_mutants_grows_with_the_suite(tmp_path, monkeypatch):
    """With a fixed limit, a slow suite timed out on every mutant and so scored 100% without checking anything."""
    ws = module(tmp_path, "def f(a):\n    return a + 1\n", "from m import f\ndef test_f(): assert f(1) != 'x'\n")
    run = run_tests(ws.project, ws.test_files)
    run.seconds = 30
    limits = []
    original = __import__("caseforge.runner", fromlist=["_pytest"])._pytest
    monkeypatch.setattr("caseforge.runner._pytest",
                        lambda p, t, timeout, *a, **k: limits.append(timeout) or original(p, t, timeout, *a, **k))
    assert run_mutation(ws.project, ws.test_files, run).score < 50
    assert set(limits) == {125}
