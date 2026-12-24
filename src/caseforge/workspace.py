"""The agent's world: an isolated copy of the project, the tools it may use, and the quality gate."""

import ast
import re
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal

from anthropic import beta_tool
from pydantic import BaseModel

from . import editing, oracle
from .runner import MutationRun, TestRun, outcomes_with, run_mutation, run_tests

IGNORE = shutil.ignore_patterns(".*", "__pycache__", "node_modules", "venv", "env", "caseforge-out")
MAX_FILE_CHARS = 60_000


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
    ids = [set(re.findall(oracle.ID, text)) for text in (a, b)]
    return bool(ids[0] & ids[1]) or a == b


class Workspace:
    def __init__(self, root: Path, target: Path, requirements: Path | None, scratch: Path,
                 min_coverage: float = 90, min_mutation: float = 80, max_tests: int = 40):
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
        self.requirement_ids = sorted(set(re.findall(oracle.ID, self.requirements)))
        self.min_coverage, self.min_mutation = min_coverage, min_mutation
        self.max_tests = max_tests
        self.cases: dict[str, TestCase] = {}
        self.bugs: dict[str, Bug] = {}
        self.interface, self.functions = oracle.interface((self.root / self.target).read_text(encoding="utf-8"))
        self.checked: list[oracle.Checked] = []
        self.corrected_outcomes: list[dict[str, str]] | None = None  # one per mismatch
        self.test_code = ""
        self.has_worked = False  # some version of the test file ran and at least one test passed
        self.last_run: TestRun | None = None
        self.last_mutation: MutationRun | None = None
        self.history: list[dict] = []

    def measure(self, mutation: bool) -> None:
        """Results are cached until the tests change."""
        if self.last_run is None:
            self.last_run = run_tests(self.root, self.target, self.test_file)
            self.has_worked |= "passed" in self.last_run.outcomes.values()
            self.history.append({"coverage": self.last_run.coverage, "tests": len(self.last_run.outcomes),
                                 "failed": sum(o == "failed" for o in self.last_run.outcomes.values()),
                                 "mutation": None})
        if mutation and self.last_run.ok and self.last_mutation is None:
            self.last_mutation = run_mutation(self.root, self.target, self.test_file)
            self.history[-1]["mutation"] = self.last_mutation.score

    @property
    def mismatches(self) -> list[oracle.Checked]:
        return [c for c in self.checked if c.verdict in ("conflict", "unresolved")]

    def check_summary(self) -> str:
        if not self.checked:
            return "no expected results could be checked against the requirements"
        count = [f"{sum(c.verdict == v for c in self.checked)} {text}" for v, text in (
            ("agrees", "match the code"), ("conflict", "differ from the code"),
            ("unresolved", "unclear"), ("withdrawn", "withdrawn after a second look"), ("unusable", "unusable"))]
        return f"{len(self.checked)} expected results: " + ", ".join(count)

    def review(self, confirmed_only: bool = False) -> list[str]:
        """Mismatches that a person must settle: neither withdrawn nor proved by a reported bug's test.

        Works without a usable test suite too, so that a run that fails still shows what it found.
        The model's answer may be the wrong one, so these are never sent back as gaps to close."""
        if not self.mismatches:
            return []
        before, found = self.last_run.outcomes if self.last_run else {}, []
        if not before:
            self.corrected_outcomes = [{} for _ in self.mismatches]
        elif self.corrected_outcomes is None:
            source = (self.root / self.target).read_text(encoding="utf-8")
            with ThreadPoolExecutor(8) as pool:  # the same tests, against code that gives the worked-out result
                self.corrected_outcomes = list(pool.map(lambda c: outcomes_with(
                    self.root, self.target, oracle.corrected(source, c), self.test_file), self.mismatches))
        for c, after in zip(self.mismatches, self.corrected_outcomes, strict=True):
            e = c.example
            if confirmed_only and c.verdict != "conflict":
                continue
            proof = [n for n, b in self.bugs.items() if before.get(n) == "xfailed"
                     # A strict xfail fails once the bug is fixed. A required exception's message is unknown,
                     # so there the requirement ID has to do.
                     and (after.get(n) == "failed"
                          or (e.outcome == "raises" and _shares_id(b.requirement, e.requirement)))]
            if proof:
                continue
            same = [n for n, outcome in before.items() if outcome == "passed" and after.get(n) != "passed"]
            found.append(f"{e.requirement}: {e.call}. From the requirements: {e.outcome} {e.expected}. The code: "
                         f"{c.actual}."
                         + (f" These tests expect what the code does: {', '.join(same)}." if same else ""))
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
        if (tests := editing.count_tests(self.test_code)) > self.max_tests:
            found.append(f"There are {tests} test functions, the limit is {self.max_tests}. Use `remove` in edit_tests "
                         "to delete duplicates and tests that check nothing.")
        for req in self.requirement_ids:
            if not any(req in c.requirement for c in self.cases.values()):
                found.append(f"{req} has no test case.")
        if empty := editing.without_checks(self.test_code):
            found.append(f"These tests check nothing: {', '.join(empty)}. Add an assert or remove them.")
        planned = {c.test_name for c in self.cases.values()}
        fix = "Send the whole plan again with plan_test_cases, one case per test, with its exact function name."
        if absent := sorted(planned - run.outcomes.keys()):
            found.append(f"The plan names tests that did not run: {', '.join(absent)}. {fix}")
        if unplanned := [name for name in run.outcomes if name not in planned]:
            found.append(f"These tests have no planned test case: {', '.join(unplanned)}. {fix}")
        for name, outcome in run.outcomes.items():
            if outcome == "skipped":
                found.append(f"{name} is skipped. Skipping is not allowed.")
            if outcome == "xfailed" and name not in self.bugs:
                found.append(f"{name} is marked xfail but no bug was reported for it. Use report_bugs.")
        for name in self.bugs:
            if run.outcomes.get(name) != "xfailed":
                found.append(f"A bug was reported for {name}, so that test must be a strict xfail.")
        return found

    def save_tests(self, code: str) -> str:
        """Check and store the test file. Nothing changes if it is refused."""
        try:
            tests = editing.count_tests(code)
        except SyntaxError as e:
            raise ValueError(f"syntax error, nothing was written: {e}") from e
        (self.root / self.test_file).write_text(code, encoding="utf-8")
        self.test_code, self.last_run, self.last_mutation = code, None, None
        self.corrected_outcomes = None
        extra = "" if tests <= self.max_tests else (
            f" The limit is {self.max_tests}: delete duplicates with `remove` in edit_tests.")
        return f"Saved. {self.test_file} now has {tests} test functions.{extra}"

    def expectation_tool(self, store: dict[str, oracle.Example], need_all: bool = True):
        """The only tool in the blind step, so the model cannot look at the code."""
        @beta_tool
        def record_expectations(examples: oracle.Examples) -> str:
            """Record exact results that the requirements demand.

            Args:
                examples: One entry per call. `requirement` is the requirement ID. `call` is one Python call with
                    literal arguments, such as f([(1, 2)], "x"). `working` is the calculation, step by step, in the
                    units the function uses, ending with the final result. `outcome` is returns or raises.
                    `expected` is that final result as a Python literal, or the exception's class name. `limit` is
                    the number from the requirements that this call sits exactly on, or empty.
            """
            problems = []
            for e in examples:
                try:
                    valid = oracle.validate(e, self.functions)
                except ValueError as error:  # keep the good ones
                    problems.append(str(error))
                    continue
                if valid.call in store or len(store) < oracle.MAX_EXAMPLES:
                    store[valid.call] = valid
            missing = [r for r in self.requirement_ids if not any(r in e.requirement for e in store.values())]
            if need_all and missing:
                problems.append(f"There is no example for {', '.join(missing)}.")
            if need_all and (on_limit := oracle.missing_limits(self.requirements, list(store.values()))):
                problems.append(f"No example sits exactly on these limits: {', '.join(on_limit)}. For each, choose "
                                "arguments that reach exactly that number and put the number in `limit`.")
            if problems:
                raise ValueError(f"{len(store)} results are recorded and kept. Send only what is still missing, or "
                                 "stop if it cannot be shown by one call.\n" + "\n".join(problems))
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
            """Write the whole test file. Only for the first version: once a version runs, use edit_tests.

            Args:
                code: The complete pytest module.
            """
            if self.has_worked:
                raise ValueError("the test file already works, so nothing was written. Change it with edit_tests.")
            return self.save_tests(code)

        @beta_tool
        def edit_tests(code: str = "", remove: str = "") -> str:
            """Change, add or remove single tests. All other tests stay as they are, so send only what changes.

            Args:
                code: One or more complete test functions with their decorators, and any new imports or constants.
                    Each replaces the one with the same name; a new name is added. To add a method to a class,
                    send it inside that class.
                remove: Names of test functions to delete, separated by commas.
            """
            if not self.test_code:
                raise ValueError("write tests first")
            names = [name.strip() for name in remove.split(",") if name.strip()]
            if not code.strip() and not names:
                raise ValueError("send code, remove or both")
            try:
                changed, unknown = editing.edit(self.test_code, code, names)
            except SyntaxError as e:
                where = f"\nThe line is: {e.text.rstrip()}" if e.text else ""
                raise ValueError(f"syntax error, nothing was written: {e}{where}") from e
            if unknown and changed == self.test_code:
                raise ValueError(f"nothing was changed: there is no test named {', '.join(unknown)}")
            return self.save_tests(changed) + (f" There was no test named {', '.join(unknown)}." if unknown else "")

        @beta_tool
        def run_test_suite() -> str:
            """Run the tests. Returns outcomes, branch coverage and what is not covered."""
            if not self.test_code:
                raise ValueError("write tests first")
            self.measure(mutation=False)
            run = self.last_run
            if not run.ok:
                advice = "Change only the tests that are wrong, with edit_tests."
            elif gaps := self.gaps():  # small models may never stop, and so never hear from the gate
                advice = "The tests pass. Still missing:\n- " + "\n- ".join(gaps)
            else:
                advice = "Everything is complete. Stop calling tools now."
            return (f"ok={run.ok} coverage={run.coverage:.1f}% missing_lines={run.missing_lines} "
                    f"missing_branches={run.missing_branches}\noutcomes={run.outcomes}\n{run.output}"
                    f"\n{advice}")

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

        # Taking write_tests away works better than a refusal: small models resend the whole file regardless.
        return [list_files, read_file, plan_test_cases, *([] if self.has_worked else [write_tests]), edit_tests,
                run_test_suite, run_mutation_test, report_bugs]
