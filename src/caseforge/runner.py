"""Runs tests in a subprocess and measures how good they are (branch coverage, mutation score)."""

import ast
import json
import os
import queue
import shutil
import signal
import site
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from .mutation import Mutant, mutants, sample

INSIDE = Path(__file__).parent / "inside"
# Generated tests are untrusted code: they get no API keys or other variables from our environment.
SAFE_ENV = ("PATH", "LANG", "SYSTEMROOT", "SYSTEMDRIVE", "COMSPEC", "PATHEXT", "WINDIR", "VIRTUAL_ENV", "TZ")
WORKERS = os.cpu_count() or 2
RANK = ["passed", "xfailed", "skipped", "failed"]


def _memory() -> int:
    """Bytes per test process, so that all workers together leave room: a mutant can make a loop fill the memory."""
    try:
        total = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except (AttributeError, ValueError, OSError):  # not Unix
        return 0
    return max(1024**3, min(4 * 1024**3, total // (WORKERS + 2)))


MEMORY = _memory()


@dataclass
class Project:
    """What it takes to run tests: a folder, the module under test, and what the tests may touch."""
    root: Path
    target: str  # relative to root
    import_root: str = "."  # "src" for a src layout
    allow: tuple[str, ...] = ()

    def copy(self, to: Path, source: str) -> "Project":
        """A copy whose module under test has other source code."""
        shutil.copytree(self.root, to)
        copied = Project(to, self.target, self.import_root, self.allow)
        copied.replace_target(source)
        return copied

    def replace_target(self, source: str) -> None:
        (self.root / self.target).write_text(source, encoding="utf-8")


@dataclass
class TestRun:
    __test__ = False
    outcomes: dict[str, str] = field(default_factory=dict)  # test function -> passed/failed/xfailed/skipped
    details: list[dict] = field(default_factory=list)  # one per parameter set, see _caseforge_probe.py
    coverage: float = 0.0
    missing_lines: list[int] = field(default_factory=list)
    missing_branches: list[list[int]] = field(default_factory=list)
    covered_lines: list[int] = field(default_factory=list)
    excluded_lines: list[int] = field(default_factory=list)
    reached: bool = False  # the tests ran some of the module
    ok: bool = False
    timed_out: bool = False
    seconds: float = 0.0
    output: str = ""


@dataclass
class MutationRun:
    mutants: list[Mutant] = field(default_factory=list)
    generated: int = 0  # before sampling
    complete: bool = True  # every test ran against every mutant, so killed_by lists all of them
    unstable: str = ""  # why the score means nothing: the tests fail without any mutant
    seconds: float = 0.0

    @property
    def total(self) -> int:
        return len(self.mutants)

    @property
    def killed(self) -> int:
        return sum(m.status in ("killed", "timeout") for m in self.mutants)

    @property
    def survivors(self) -> list[str]:
        return [str(m) + (" (no test runs this line)" if m.status == "not covered" else "")
                for m in self.mutants if m.status in ("survived", "not covered")]

    @property
    def score(self) -> float:
        if self.unstable:
            return 0.0
        return 100.0 * self.killed / self.total if self.total else 100.0


def _stop(process: subprocess.Popen) -> None:
    """Stop the process and everything it started."""
    if os.name == "posix":
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    elif process.poll() is None:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True)  # noqa: S607
    process.wait()


def python(project: Project, args: list[str], timeout: float, scratch: Path, extra: dict | None = None,
           ) -> tuple[int, str]:
    """Run Python in the project with the guard's limits. Returns the exit code (124 = timed out) and the output."""
    root = project.root
    env = {k: os.environ[k] for k in SAFE_ENV if k in os.environ}
    env |= {
        "PYTHONPATH": os.pathsep.join([str(root / project.import_root), str(root), str(INSIDE)]),
        "PYTHONUSERBASE": site.getuserbase(),
        # No .pyc files: a mutant with the same size and mtime would silently reuse the original's bytecode.
        "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1",
        # Own home and temporary folder: `~/.aws` is not found by accident, and nothing is left behind.
        **dict.fromkeys(("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TMPDIR", "TEMP", "TMP"), str(scratch)),
        "CASEFORGE_ALLOW": ",".join(project.allow), "CASEFORGE_MEMORY": str(MEMORY),
        "CASEFORGE_WRITABLE": os.pathsep.join([str(root), str(scratch)]),
    } | (extra or {})
    with tempfile.TemporaryFile() as output:  # not a pipe: a left-over child could keep that open for ever
        process = subprocess.Popen([sys.executable, *args], cwd=root, env=env, stdin=subprocess.DEVNULL,
                                   stdout=output, stderr=subprocess.STDOUT, start_new_session=os.name == "posix")
        try:
            code = process.wait(timeout)
        except subprocess.TimeoutExpired:
            code = 124
        finally:
            _stop(process)
        size = output.seek(0, os.SEEK_END)
        output.seek(max(0, size - 100_000))
        text = output.read().decode("utf-8", "replace").replace("\r\n", "\n")
    return code, text + (f"\nTimed out after {timeout:.0f}s." if code == 124 else "")


# The user's own pytest options and an assert-free optimisation level must not change the result.
PYTEST = ["-m", "pytest", "-q", "--tb=short", "-p", "_caseforge_probe", "-p", "no:cacheprovider", "-o", "addopts="]
COVERAGE_RC = """[run]
branch = True
[report]
exclude_also =
    if __name__ == .__main__.:
    if (typing\\.)?TYPE_CHECKING:
"""


@dataclass
class Raw:
    code: int
    output: str
    tests: dict[str, dict]
    broken: list[str]  # files that could not be imported
    finished: bool

    @property
    def ok(self) -> bool:
        return self.code == 0 and self.finished

    @property
    def outcomes(self) -> dict[str, str]:
        """Parametrized cases collapse into their function; the worst outcome wins."""
        result: dict[str, str] = {}
        for test in self.tests.values():
            name = test["function"]
            result[name] = max(result.get(name, "passed"), test["outcome"], key=RANK.index)
        return result

    def of(self, outcome: str) -> list[str]:
        return [name for name, o in self.outcomes.items() if o == outcome]


def _pytest(project: Project, tests: list[str], timeout: float, scratch: Path, before: list[str] | None = None,
            stop_early: bool = False, reverse: bool = False) -> Raw:
    results = scratch / "results.json"
    results.unlink(missing_ok=True)
    extra = {"CASEFORGE_RESULTS": str(results), "CASEFORGE_TARGET": str(project.root / project.target)}
    if reverse:
        extra["CASEFORGE_REVERSE"] = "1"
    code, output = python(project, [*(before or []), *PYTEST, *(["-x"] if stop_early else []), *tests], timeout,
                          scratch, extra)
    try:
        found = json.loads(results.read_text(encoding="utf-8"))
    except (OSError, ValueError):  # it crashed, was stopped, or a test ended the process
        found = None
    return Raw(code, output, found["tests"] if found else {}, found["broken"] if found else [], found is not None)


def run_tests(project: Project, tests: list[str], timeout: float = 60) -> TestRun:
    started = time.monotonic()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        scratch = Path(tmp).resolve()
        rc, data, report = (scratch / n for n in ("coveragerc", "coverage", "coverage.json"))
        rc.write_text(COVERAGE_RC, encoding="utf-8")
        target = project.root / project.target
        raw = _pytest(project, tests, timeout, scratch, [
            "-m", "coverage", "run", f"--rcfile={rc}", f"--include={target}", f"--data-file={data}"])
        output = raw.output
        if raw.code == 0 and not raw.finished:
            output += "\nThe test process ended before pytest finished. A test must not call os._exit."
        run = TestRun(ok=raw.ok, output=output[-6000:], outcomes=raw.outcomes, timed_out=raw.code == 124,
                      details=[{"id": k, **v} for k, v in raw.tests.items()],
                      seconds=round(time.monotonic() - started, 3))
        python(project, ["-m", "coverage", "json", f"--rcfile={rc}", f"--data-file={data}", "-o", str(report)],
               60, scratch)
        if report.exists():
            for file in json.loads(report.read_text(encoding="utf-8"))["files"].values():
                run.coverage = file["summary"]["percent_covered"]
                run.missing_lines, run.missing_branches = file["missing_lines"], file["missing_branches"]
                run.covered_lines, run.excluded_lines = file["executed_lines"], file["excluded_lines"]
                run.reached = True
    return run


def outcomes_with(project: Project, source: str, tests: list[str], timeout: float = 60) -> dict[str, str]:
    """Outcomes of the same tests against a copy of the project whose module has other source code."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        scratch = Path(tmp).resolve()
        return _pytest(project.copy(scratch / "p", source), tests, timeout, scratch).outcomes


def _unstable(project: Project, source: str, tests: list[str], timeout: float) -> str:
    """Why these tests cannot be trusted: they fail on correct code when run once more, or in another order.

    Every mutant would then count as caught, and the score would be 100% for tests that catch nothing."""
    first = ""
    for reverse in (True, False):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            scratch = Path(tmp).resolve()
            raw = _pytest(project.copy(scratch / "p", source), tests, timeout, scratch, reverse=reverse)
        if raw.ok:
            # Backwards fails and forwards passes: the tests depend on each other.
            return "" if reverse else (f"in reverse order, these fail: {first}. "
                                       "Each test must set up what it needs itself")
        if raw.code == 124:
            return "a second run did not finish in time"
        first = ", ".join(raw.of("failed")[:10]) or "the tests"
    return f"when run a second time on the same code, {first} fail. The result must be the same every time"


def run_mutation(project: Project, tests: list[str], run: TestRun, limit: int = 80,
                 progress: Callable[[int, int], None] = lambda done, total: None) -> MutationRun:
    """Plant bugs one at a time; a good suite fails (kills the mutant) every time."""
    started = time.monotonic()
    source = (project.root / project.target).read_text(encoding="utf-8")
    found = [m for m in mutants(source) if m.statement not in run.excluded_lines]
    todo = sample(found, limit)
    # A fixed limit would count a slow suite's every mutant as caught.
    timeout = max(10.0, run.seconds * 4 + 5)
    # The full table of which test catches what costs little for quick tests.
    complete = sum(t["seconds"] for t in run.details) < 2
    result = MutationRun(todo, len(found), complete)
    # The control uses the same rewritten source as the mutants, so only the planted bug differs.
    result.unstable = _unstable(project, ast.unparse(ast.parse(source)), tests, timeout)
    if result.unstable:
        result.mutants = []
        return result
    missing, was = set(run.missing_lines), run.outcomes
    pending = []
    for m in todo:
        if m.statement in missing:  # no need to run anything: a line that never runs cannot fail a test
            m.status = "not covered"
        else:
            pending.append(m)

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        folders: queue.SimpleQueue = queue.SimpleQueue()  # one copy of the project per worker, not per mutant
        for n in range(min(WORKERS, len(pending))):
            scratch = Path(tmp).resolve() / str(n)
            scratch.mkdir()
            folders.put((project.copy(scratch / "p", source), scratch))

        def judge(mutant: Mutant) -> None:
            copy, scratch = folders.get()
            try:
                copy.replace_target(mutant.source)
                raw = _pytest(copy, tests, timeout, scratch, stop_early=not complete)
            finally:
                folders.put((copy, scratch))
            mutant.status = "survived" if raw.ok else "timeout" if raw.code == 124 else "killed"
            mutant.killed_by = [name for name in raw.of("failed") if was.get(name) != "failed"]

        with ThreadPoolExecutor(WORKERS) as pool:
            for done, _ in enumerate(pool.map(judge, pending), 1):
                progress(done, len(pending))
    for m in todo:
        m.source = ""  # not needed any more
    result.seconds = round(time.monotonic() - started, 3)
    return result
