"""Runs tests in a subprocess and measures how good they are (branch coverage, mutation score)."""

import ast
import json
import os
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

# Generated tests are untrusted code: they get no API keys or other variables from our environment.
SAFE_ENV = ("PATH", "HOME", "LANG", "SYSTEMROOT", "TEMP", "TMP", "TMPDIR", "USERPROFILE", "APPDATA", "VIRTUAL_ENV")
MAX_MUTANTS = 80


@dataclass
class TestRun:
    __test__ = False
    outcomes: dict[str, str] = field(default_factory=dict)  # test function -> passed/failed/xfailed/skipped
    coverage: float = 0.0
    missing_lines: list[int] = field(default_factory=list)
    missing_branches: list[list[int]] = field(default_factory=list)
    ok: bool = False
    output: str = ""


@dataclass
class MutationRun:
    killed: int
    total: int
    survivors: list[str]

    @property
    def score(self) -> float:
        return 100.0 * self.killed / self.total if self.total else 100.0


def _python(args: list[str], cwd: Path, timeout: int) -> tuple[int, str]:
    env = {k: os.environ[k] for k in SAFE_ENV if k in os.environ}
    # No .pyc files: a mutant with the same size and mtime would silently reuse the original's bytecode.
    env |= {"PYTHONPATH": str(cwd), "PYTHONDONTWRITEBYTECODE": "1", "PYTHONIOENCODING": "utf-8"}
    try:
        done = subprocess.run(
            [sys.executable, *args], cwd=cwd, env=env, timeout=timeout, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace",
        )
    except subprocess.TimeoutExpired:
        return 124, f"Timed out after {timeout}s"
    return done.returncode, done.stdout


PYTEST = ["-m", "pytest", "-q", "--tb=short", "-p", "no:cacheprovider", "-o", "addopts="]


def run_tests(root: Path, target: str, test_file: str, timeout: int = 60) -> TestRun:
    with tempfile.TemporaryDirectory() as tmp:
        junit, data, report = (Path(tmp, n) for n in ("junit.xml", "coverage", "coverage.json"))
        code, output = _python(
            ["-m", "coverage", "run", "--branch", f"--include={root / target}", f"--data-file={data}",
             *PYTEST, f"--junitxml={junit}", test_file], root, timeout)
        run = TestRun(ok=code == 0, output=output[-6000:])
        if junit.exists():
            run.outcomes = _outcomes(junit)
        _python(["-m", "coverage", "json", f"--data-file={data}", "-o", str(report)], root, timeout)
        if report.exists():
            files = list(json.loads(report.read_text())["files"].values())
            if files:
                run.coverage = files[0]["summary"]["percent_covered"]
                run.missing_lines = files[0]["missing_lines"]
                run.missing_branches = files[0]["missing_branches"]
        return run


def outcomes_with(root: Path, target: str, source: str, test_file: str, timeout: int = 60) -> dict[str, str]:
    """Outcomes of the same tests against a copy of the project whose target has other source code."""
    with tempfile.TemporaryDirectory() as tmp:
        copy, junit = Path(tmp, "p"), Path(tmp, "junit.xml")
        shutil.copytree(root, copy)
        (copy / target).write_text(source, encoding="utf-8")
        _python([*PYTEST, f"--junitxml={junit}", test_file], copy, timeout)
        return _outcomes(junit) if junit.exists() else {}


def _outcomes(junit: Path) -> dict[str, str]:
    """Parametrized cases collapse into their function; the worst outcome wins."""
    rank = ["passed", "xfailed", "skipped", "failed"]
    result: dict[str, str] = {}
    for case in ET.parse(junit).iter("testcase"):  # noqa: S314 - written by our own pytest process
        name = case.get("name", "").split("[")[0]
        skipped = case.find("skipped")
        if case.find("failure") is not None or case.find("error") is not None:
            outcome = "failed"
        elif skipped is not None:
            outcome = "xfailed" if skipped.get("type") == "pytest.xfail" else "skipped"
        else:
            outcome = "passed"
        result[name] = max(result.get(name, "passed"), outcome, key=rank.index)
    return result


SWAPS = {
    ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq,
    ast.In: ast.NotIn, ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is,
    ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.Add, ast.Div: ast.Mult, ast.FloorDiv: ast.Mult,
    ast.Mod: ast.Mult, ast.And: ast.Or, ast.Or: ast.And,
}


def mutants(source: str) -> Iterator[tuple[str, str]]:
    """Yield (description, mutated source), each with exactly one small bug planted."""
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare):
            for i, op in enumerate(node.ops):
                if type(op) in SWAPS:
                    before = ast.unparse(node)
                    node.ops[i] = SWAPS[type(op)]()
                    yield f"line {node.lineno}: `{before}` -> `{ast.unparse(node)}`", ast.unparse(tree)
                    node.ops[i] = op
        elif isinstance(node, (ast.BinOp, ast.BoolOp, ast.AugAssign)) and type(node.op) in SWAPS:
            before, op = ast.unparse(node), node.op
            node.op = SWAPS[type(op)]()
            yield f"line {node.lineno}: `{before}` -> `{ast.unparse(node)}`", ast.unparse(tree)
            node.op = op
        elif isinstance(node, ast.Constant) and isinstance(node.value, (bool, int, float)):
            old = node.value
            node.value = not old if isinstance(old, bool) else old + 1
            yield f"line {node.lineno}: `{old}` -> `{node.value}`", ast.unparse(tree)
            node.value = old


def run_mutation(root: Path, target: str, test_file: str, timeout: int = 20) -> MutationRun:
    """Plant bugs one at a time; a good suite fails (kills the mutant) every time."""
    todo = list(mutants((root / target).read_text(encoding="utf-8")))
    # shortcut: even sample of 80 mutants and one project copy each; use mutmut for very large modules.
    if len(todo) > MAX_MUTANTS:
        todo = [todo[i * len(todo) // MAX_MUTANTS] for i in range(MAX_MUTANTS)]

    def killed(mutant: tuple[str, str]) -> bool:
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp, "p")
            shutil.copytree(root, copy)
            (copy / target).write_text(mutant[1], encoding="utf-8")
            return _python([*PYTEST, "-x", test_file], copy, timeout)[0] != 0

    with ThreadPoolExecutor(os.cpu_count()) as pool:
        results = list(pool.map(killed, todo))
    return MutationRun(sum(results), len(todo), [m[0] for m, dead in zip(todo, results, strict=True) if not dead])
