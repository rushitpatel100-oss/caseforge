"""The agent's world: an isolated copy of the project, the tools it may use, and the quality gate."""

import ast
import re
import shutil
from pathlib import Path
from typing import Literal

from anthropic import beta_tool
from pydantic import BaseModel

from . import oracle
from .runner import MutationRun, TestRun, outcomes_with, run_mutation, run_tests

IGNORE = shutil.ignore_patterns(".*", "__pycache__", "node_modules", "venv", "env", "caseforge-out")
MAX_FILE_CHARS = 60_000
ID = r"\b[A-Z][A-Z0-9]*-\d+\b"


class TestCase(BaseModel):
    __test__ = False
    id: str
    title: str
    requirement: str
    technique: Literal["equivalence", "boundary", "negative", "decision-table", "state-transition", "error-guessing"]
    priority: Literal["high", "medium", "low"]
    steps: str
    expected: str
    test_name: str


class Bug(BaseModel):
    requirement: str
    summary: str
    expected: str
    actual: str
    test_name: str


def _shares_id(a: str, b: str) -> bool:
    ids = [set(re.findall(ID, text)) for text in (a, b)]
    return bool(ids[0] & ids[1]) or a == b


class Workspace:
    def __init__(self, root: Path, target: Path, requirements: Path | None, scratch: Path,
                 min_coverage: float = 90, min_mutation: float = 80):
        root, target = root.resolve(), target.resolve()
        if not target.is_file() or target.suffix != ".py":
            raise ValueError(f"{target} is not a Python file")
        if not target.is_relative_to(root):
            raise ValueError(f"{target} is outside the project root {root}")
        ast.parse(target.read_text(encoding="utf-8"))  # fail before spending tokens
        self.root = scratch.resolve() / "project"  # the user's own files are never touched
        shutil.copytree(root, self.root, ignore=IGNORE)
        self.target = target.relative_to(root).as_posix()
        if not (self.root / self.target).exists():
            raise ValueError(f"{self.target} is in a hidden or ignored folder")
        self.module = self.target.removesuffix(".py").removesuffix("/__init__").replace("/", ".")
        self.test_file = f"test_{self.module.replace('.', '_')}_caseforge.py"
        self.requirements = requirements.read_text(encoding="utf-8") if requirements else ""
        self.requirement_ids = sorted(set(re.findall(ID, self.requirements)))
        self.min_coverage, self.min_mutation = min_coverage, min_mutation
        self.cases: dict[str, TestCase] = {}
        self.bugs: dict[str, Bug] = {}
        self.interface, self.functions = oracle.interface((self.root / self.target).read_text(encoding="utf-8"))
        self.checked: list[oracle.Checked] = []
        self.corrected_outcomes: dict[str, str] | None = None
        self.test_code = ""
        self.last_run: TestRun | None = None
        self.last_mutation: MutationRun | None = None
        self.history: list[dict] = []

    def measure(self, mutation: bool) -> None:
        """Results are cached until the tests change."""
        if self.last_run is None:
            self.last_run = run_tests(self.root, self.target, self.test_file)
            self.history.append({"coverage": self.last_run.coverage, "tests": len(self.last_run.outcomes),
                                 "failed": sum(o == "failed" for o in self.last_run.outcomes.values()),
                                 "mutation": None})
        if mutation and self.last_run.ok and self.last_mutation is None:
            self.last_mutation = run_mutation(self.root, self.target, self.test_file)
            self.history[-1]["mutation"] = self.last_mutation.score

    @property
    def conflicts(self) -> list[oracle.Checked]:
        return [c for c in self.checked if c.verdict == "conflict"]

    def check_summary(self) -> str:
        if not self.checked:
            return "no expected results could be checked against the requirements"
        count = [f"{sum(c.verdict == v for c in self.checked)} {text}" for v, text in (
            ("agrees", "match the code"), ("conflict", "break a requirement"),
            ("withdrawn", "withdrawn after a second look"), ("unresolved", "need a person"))]
        return f"{len(self.checked)} expected results: " + ", ".join(count)

    def conflict_gaps(self) -> list[str]:
        """Rerun the tests against code that gives the required results: right tests notice, wrong ones break."""
        if not self.conflicts or not self.last_run.ok:
            return []
        if self.corrected_outcomes is None:
            source = (self.root / self.target).read_text(encoding="utf-8")
            self.corrected_outcomes = outcomes_with(
                self.root, self.target, oracle.corrected(source, self.conflicts), self.test_file)
        before, after, found = self.last_run.outcomes, self.corrected_outcomes, []
        facts = "\n".join(f"{c.example.requirement}: {c.example.call} must be: {c.example.outcome} "
                          f"{c.example.expected}. The code {c.actual}." for c in self.conflicts)
        for name, outcome in before.items():
            if outcome == "passed" and after.get(name) != "passed":
                found.append(f"{name} expects what the code does, but the requirements say otherwise. Assert the "
                             f"required result, mark it strict xfail and report the bug.\n{facts}")
        for req in sorted({c.example.requirement for c in self.conflicts}):
            mine = [c for c in self.conflicts if c.example.requirement == req]
            proof = [n for n, b in self.bugs.items() if before.get(n) == "xfailed" and _shares_id(b.requirement, req)]
            # A required exception's message is unknown, so only required values can be proved by rerunning.
            if any(c.example.outcome == "returns" for c in mine):
                proof = [n for n in proof if after.get(n) == "failed"]  # a strict xfail fails once the bug is fixed
            if not proof:
                found.append(f"The code breaks {req}, but no reported bug has a strict xfail test that asserts the "
                             f"required result.\n{facts}")
        return found

    def gaps(self) -> list[str]:
        """The quality gate. Measured by us, never taken from the model's word."""
        if not self.test_code:
            return ["No tests have been written."]
        self.measure(mutation=True)
        run, found = self.last_run, []
        if not run.ok:
            found.append(f"The test run fails:\n{run.output}")
        if run.coverage < self.min_coverage:
            found.append(f"Branch coverage is {run.coverage:.1f}%, target {self.min_coverage:g}%. "
                         f"Missing lines {run.missing_lines}, branches {run.missing_branches}.")
        if self.last_mutation and self.last_mutation.score < self.min_mutation:
            found.append(f"Mutation score is {self.last_mutation.score:.1f}%, target {self.min_mutation:g}%. "
                         "Surviving mutants:\n" + "\n".join(self.last_mutation.survivors))
        for req in self.requirement_ids:
            if not any(req in c.requirement for c in self.cases.values()):
                found.append(f"{req} has no test case.")
        for case in self.cases.values():
            if case.test_name not in run.outcomes:
                found.append(f"Test case {case.id} names {case.test_name}, which did not run.")
        planned = {c.test_name for c in self.cases.values()}
        for name, outcome in run.outcomes.items():
            if name not in planned:
                found.append(f"{name} has no planned test case.")
            if outcome == "skipped":
                found.append(f"{name} is skipped. Skipping is not allowed.")
            if outcome == "xfailed" and name not in self.bugs:
                found.append(f"{name} is marked xfail but no bug was reported for it.")
        for name in self.bugs:
            if run.outcomes.get(name) != "xfailed":
                found.append(f"A bug was reported for {name}, so that test must be a strict xfail.")
        return found + self.conflict_gaps()

    def expectation_tool(self, store: dict[str, oracle.Example], need_all: bool = True):
        """The only tool in the blind step, so the model cannot look at the code."""
        reminded = False

        @beta_tool
        def record_expectations(examples: list[oracle.Example]) -> str:
            """Record exact results that the requirements demand.

            Args:
                examples: One entry per call. `requirement` is the requirement ID. `call` is one Python call with
                    literal arguments, such as f([(1, 2)], "x"). `working` is the calculation, step by step, in the
                    units the function uses. `outcome` is returns or raises. `expected` is the final result as a
                    Python literal, or the exception's class name.
            """
            nonlocal reminded
            for e in examples[:oracle.MAX_EXAMPLES]:
                valid = oracle.validate(e, self.functions)
                store[valid.call] = valid
            missing = [r for r in self.requirement_ids if not any(r in e.requirement for e in store.values())]
            if need_all and missing and not reminded:
                reminded = True
                raise ValueError(f"recorded, but there is no example for {', '.join(missing)}. Add them, "
                                 "or stop if they cannot be shown by one call.")
            return f"Recorded {len(store)} expected results."

        return record_expectations

    def tools(self) -> list:
        @beta_tool
        def list_files() -> str:
            """List the project's files."""
            files = sorted(p.relative_to(self.root).as_posix() for p in self.root.rglob("*") if p.is_file())
            return "\n".join(files[:500]) + (f"\n... {len(files) - 500} more" if len(files) > 500 else "")

        @beta_tool
        def read_file(path: str) -> str:
            """Read one project file, for example a helper that the target imports.

            Args:
                path: Path relative to the project root.
            """
            file = (self.root / path).resolve()
            if not file.is_relative_to(self.root) or not file.is_file():
                raise ValueError(f"no such project file: {path}")
            text = file.read_text(encoding="utf-8", errors="replace")
            return text[:MAX_FILE_CHARS] + ("\n[file cut here]" if len(text) > MAX_FILE_CHARS else "")

        @beta_tool
        def plan_test_cases(cases: list[TestCase]) -> str:
            """Record the test design. Replaces the whole earlier plan, so always send every case.

            Args:
                cases: One entry per test function. `requirement` holds the requirement ID, or a short
                    description of the behaviour when there are no requirements. `test_name` is the exact
                    pytest function name.
            """
            if len({c.id for c in cases}) != len(cases):
                raise ValueError("test case ids must be unique")
            self.cases = {c.id: c for c in cases}
            return f"Recorded {len(cases)} test cases."

        @beta_tool
        def write_tests(code: str) -> str:
            """Replace the test file with this code.

            Args:
                code: The complete pytest module.
            """
            try:
                ast.parse(code)
            except SyntaxError as e:
                raise ValueError(f"syntax error, nothing was written: {e}") from e
            (self.root / self.test_file).write_text(code, encoding="utf-8")
            self.test_code, self.last_run, self.last_mutation = code, None, None
            self.corrected_outcomes = None
            return f"Wrote {self.test_file}."

        @beta_tool
        def run_test_suite() -> str:
            """Run the tests. Returns outcomes, branch coverage and what is not covered."""
            if not self.test_code:
                raise ValueError("write tests first")
            self.measure(mutation=False)
            run = self.last_run
            return (f"ok={run.ok} coverage={run.coverage:.1f}% missing_lines={run.missing_lines} "
                    f"missing_branches={run.missing_branches}\noutcomes={run.outcomes}\n{run.output}")

        @beta_tool
        def run_mutation_test() -> str:
            """Plant small bugs in the target and see which ones the tests miss. Needs a passing test run."""
            if not self.test_code:
                raise ValueError("write tests first")
            self.measure(mutation=True)
            if self.last_mutation is None:
                raise ValueError("the test run must pass first")
            m = self.last_mutation
            return f"Killed {m.killed} of {m.total} ({m.score:.1f}%). Survivors:\n" + "\n".join(m.survivors)

        @beta_tool
        def report_bugs(bugs: list[Bug]) -> str:
            """Report where the target breaks a requirement. Replaces the earlier list, so send every bug;
            leave one out to withdraw it. Each bug's test must assert the required behaviour and carry
            @pytest.mark.xfail(strict=True, reason=...).

            Args:
                bugs: The defects, each with the pytest function that demonstrates it.
            """
            self.bugs = {b.test_name: b for b in bugs}
            return f"Recorded {len(bugs)} bugs."

        return [list_files, read_file, plan_test_cases, write_tests, run_test_suite, run_mutation_test, report_bugs]
