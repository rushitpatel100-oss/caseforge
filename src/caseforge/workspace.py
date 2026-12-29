"""The agent's world: an isolated copy of the project, the tools it may use, and the quality gate."""

import ast
import shutil
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from anthropic import beta_tool
from pydantic import BaseModel

from . import editing, lint, oracle
from .runner import WORKERS, MutationRun, Project, TestRun, outcomes_with, run_mutation, run_tests

IGNORE = shutil.ignore_patterns(".*", "__pycache__", "node_modules", "venv", "env", "caseforge-out", "*.egg-info")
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


@dataclass
class Check:
    """One criterion of the quality gate, with what was measured."""
    key: str
    title: str
    measured: str
    target: str
    gaps: list[str]  # what is wrong and how to close it, written for the model; empty means met

    @property
    def passed(self) -> bool:
        return not self.gaps


def _shares_id(a: str, b: str) -> bool:
    return bool(oracle.ids(a) & oracle.ids(b)) or a == b


class Workspace:
    def __init__(self, root: Path, target: Path, requirements: Path | None, scratch: Path,
                 min_coverage: float = 90, min_mutation: float = 80, max_tests: int = 40, max_mutants: int = 80,
                 allow: tuple[str, ...] = (), timeout: int = 60):
        root, target = root.resolve(), target.resolve()
        if not target.is_file():
            raise ValueError(f"{target} is not a Python file: it does not exist")
        if target.suffix != ".py":
            raise ValueError(f"{target} is not a Python file")
        if not target.is_relative_to(root):
            raise ValueError(f"{target} is outside the project root {root}")
        ast.parse(target.read_text(encoding="utf-8"))  # fail before spending tokens
        self.root = scratch.resolve() / "project"  # the user's own files are never touched
        shutil.copytree(root, self.root, ignore=IGNORE, ignore_dangling_symlinks=True)
        self.original_root = root
        self.target = target.relative_to(root).as_posix()
        if not (self.root / self.target).exists():
            raise ValueError(f"{self.target} is in a hidden or ignored folder")
        # In a src layout, src/shop/tax.py is imported as shop.tax.
        src = self.target.startswith("src/") and not (self.root / "src" / "__init__.py").exists()
        self.project = Project(self.root, self.target, "src" if src else ".", allow)
        self.module = (self.target.removeprefix("src/") if src else self.target).removesuffix(".py").removesuffix(
            "/__init__").replace("/", ".")
        self.test_file = f"test_{self.module.replace('.', '_')}_caseforge.py"
        self.test_files = [self.test_file]
        self.requirements = requirements.read_text(encoding="utf-8") if requirements else ""
        self.requirement_ids = oracle.requirement_ids(self.requirements)
        self.min_coverage, self.min_mutation = min_coverage, min_mutation
        self.max_tests, self.max_mutants, self.timeout = max_tests, max_mutants, timeout
        self.written_by_agent = True  # False when existing tests are only checked
        self.cases: dict[str, TestCase] = {}
        self.bugs: dict[str, Bug] = {}
        self.interface, self.functions = oracle.interface(self.source)
        self.checked: list[oracle.Checked] = []
        self.corrected_outcomes: list[dict[str, str]] | None = None  # one per mismatch
        self.test_code = ""
        self.has_worked = False  # some version of the test file ran and at least one test passed
        self.last_run: TestRun | None = None
        self.last_mutation: MutationRun | None = None
        self.turn = 0
        self.history: list[dict] = []

    @property
    def source(self) -> str:
        return (self.root / self.target).read_text(encoding="utf-8")

    def load_tests(self, files: list[Path], plan: list[dict]) -> None:
        """Take existing tests, to check them instead of writing new ones."""
        self.written_by_agent, self.test_files, texts = False, [], []
        for file in files:
            file = file.resolve()
            if not file.is_file():
                raise ValueError(f"no such test file: {file}")
            if not file.is_relative_to(self.original_root):
                raise ValueError(f"{file} is outside the project root {self.original_root}. Set --root")
            name = file.relative_to(self.original_root).as_posix()
            if not (self.root / name).exists():
                raise ValueError(f"{name} is in a hidden or ignored folder")
            self.test_files.append(name)
            texts.append(file.read_text(encoding="utf-8"))
        self.test_code = "\n\n".join(texts)
        planned = {c["test_name"]: c for c in plan}
        for n, (name, text) in enumerate(lint.sources(self.test_code).items(), 1):
            # Without a recorded plan, a requirement ID in the name, a marker, a comment or the docstring is the link.
            found = sorted(oracle.ids(text + " " + name.upper().replace("_", "-")) & set(self.requirement_ids))
            case = planned.get(name) or {
                "id": f"T-{n:02}", "requirement": ", ".join(found),
                "title": name.removeprefix("test_").replace("_", " "),
                "technique": "not recorded", "priority": "not recorded", "steps": "", "expected": "", "test_name": name}
            self.cases[case["id"]] = TestCase.model_construct(**case)

    def measure(self, mutation: bool) -> None:
        """Results are cached until the tests change."""
        if self.last_run is None:
            self.last_run = run = run_tests(self.project, self.test_files, self.timeout)
            self.has_worked |= "passed" in run.outcomes.values()
            self.history.append({"turn": self.turn, "coverage": run.coverage, "tests": len(run.outcomes),
                                 "failed": sum(o == "failed" for o in run.outcomes.values()),
                                 "outcomes": run.outcomes, "mutation": None, "killed": None, "mutants": None,
                                 "survivors": None, "code": self.test_code})
        if mutation and self.last_run.ok and self.last_mutation is None:
            self.last_mutation = m = run_mutation(self.project, self.test_files, self.last_run, self.max_mutants)
            if not m.unstable:
                self.history[-1] |= {"mutation": m.score, "killed": m.killed, "mutants": m.total,
                                     "survivors": m.survivors}
        if not self.written_by_agent and not self.bugs:  # in a team's own tests, a strict xfail is a known defect
            for test in self.last_run.details:
                if test["outcome"] == "xfailed":
                    found = next((c.requirement for c in self.cases.values() if c.test_name == test["function"]), "")
                    self.bugs[test["function"]] = Bug(
                        requirement=found, summary="Known failure recorded in the tests", expected="",
                        actual=test["message"].splitlines()[0] if test["message"] else test["error"],
                        test_name=test["function"])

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

    def _corrected(self) -> list[dict[str, str]]:
        """Per mismatch, the outcomes of the same tests against code that gives the worked-out result."""
        if not (self.last_run and self.last_run.outcomes):
            return [{} for _ in self.mismatches]
        if self.corrected_outcomes is None:
            with ThreadPoolExecutor(WORKERS) as pool:
                self.corrected_outcomes = list(pool.map(lambda c: outcomes_with(
                    self.project, oracle.corrected(self.source, c), self.test_files, self.timeout), self.mismatches))
        return self.corrected_outcomes

    def proof(self, checked: oracle.Checked, after: dict[str, str]) -> list[str]:
        """Reported bugs whose test shows exactly this difference between the requirements and the code."""
        before, e = self.last_run.outcomes if self.last_run else {}, checked.example
        return [n for n, b in self.bugs.items() if before.get(n) == "xfailed"
                # A strict xfail fails once the bug is fixed. A required exception's message is unknown,
                # so there the requirement ID has to do.
                and (after.get(n) == "failed"
                     or (e.outcome == "raises" and _shares_id(b.requirement, e.requirement)))]

    def confirmed_bugs(self) -> dict[str, oracle.Checked]:
        """Bugs that an answer worked out from the requirements alone supports, with that answer."""
        found: dict[str, oracle.Checked] = {}
        for c, after in zip(self.mismatches, self._corrected(), strict=True):
            for name in self.proof(c, after):
                if name not in found or c.verdict == "conflict":
                    found[name] = c
        return found

    def review(self, confirmed_only: bool = False) -> list[str]:
        """What a person must settle: mismatches that no reported bug proves, and bugs that nothing else supports.

        Works without a usable test suite too, so that a run that fails still shows what it found.
        The model's answer may be the wrong one, so these are never sent back as gaps to close."""
        found, before = [], self.last_run.outcomes if self.last_run else {}
        for c, after in zip(self.mismatches, self._corrected(), strict=True):
            e = c.example
            if (confirmed_only and c.verdict != "conflict") or self.proof(c, after):
                continue
            same = [n for n, outcome in before.items() if outcome == "passed" and after.get(n) != "passed"]
            found.append(f"{e.requirement}: {e.call}. From the requirements: {e.outcome} {e.expected}. The code: "
                         f"{c.actual}."
                         + (f" These tests expect what the code does: {', '.join(same)}." if same else ""))
        if self.written_by_agent and not confirmed_only:
            confirmed = self.confirmed_bugs()
            found += [f"{b.requirement}: a bug is reported by {name}, but no result worked out from the requirements "
                      f"alone supports it. Claimed: expected {b.expected or '?'}, actual {b.actual or '?'}. "
                      f"{b.summary}".strip() for name, b in self.bugs.items() if name not in confirmed]
        return found

    def gate(self) -> list[Check]:
        """The quality gate. Measured by us, never taken from the model's word."""
        if not self.test_code:
            return [Check("tests", "All tests pass", "no tests", "all", ["No tests have been written."])]
        self.measure(mutation=True)
        run, mutation, checks = self.last_run, self.last_mutation, []
        outcomes = list(run.outcomes.values())

        def add(key: str, title: str, measured: object, target: object, gaps: list[str]) -> None:
            checks.append(Check(key, title, str(measured), str(target), gaps))

        bad = outcomes.count("failed")
        add("tests", "All tests pass", "timed out" if run.timed_out else f"{len(outcomes) - bad} of {len(outcomes)}",
            "all", [] if run.ok else [f"The test run fails:\n{self._failures(run)}{run.output}"])
        reached = "" if run.reached or not run.ok else (
            f" The tests never ran {self.target}: they must import the module as `{self.module}`.")
        add("coverage", "Branch coverage", f"{run.coverage:.1f}%", f"{self.min_coverage:g}%",
            [] if run.coverage >= self.min_coverage else [
                f"Branch coverage is {run.coverage:.1f}%, target {self.min_coverage:g}%. "
                f"Missing lines {run.missing_lines}, branches {run.missing_branches}.{reached}"])
        if mutation and mutation.unstable:
            add("stable", "Same result every time and in any order", "no", "yes",
                [f"The tests are not reliable: {mutation.unstable}. The mutation score cannot be measured until "
                 "then."])
        elif mutation:
            add("stable", "Same result every time and in any order", "yes", "yes", [])
            add("mutation", "Mutation score", f"{mutation.score:.1f}%", f"{self.min_mutation:g}%",
                [] if mutation.score >= self.min_mutation else [
                    f"Mutation score is {mutation.score:.1f}%, target {self.min_mutation:g}%. "
                    "Surviving mutants:\n" + "\n".join(mutation.survivors)])
        else:
            add("mutation", "Mutation score", "not measured", f"{self.min_mutation:g}%",
                ["The mutation score can only be measured once all tests pass."])
        if self.written_by_agent:
            tests = lint.count_tests(self.test_code)
            add("size", "The suite stays small", tests, f"at most {self.max_tests}",
                [] if tests <= self.max_tests else [
                    f"There are {tests} test functions, the limit is {self.max_tests}. Use `remove` in edit_tests "
                    "to delete duplicates and tests that check nothing."])
        if self.requirement_ids:
            linked = {i for c in self.cases.values() for i in oracle.ids(c.requirement)}
            absent = [r for r in self.requirement_ids if r not in linked]
            add("requirements", "Every requirement has a test",
                f"{len(self.requirement_ids) - len(absent)} of {len(self.requirement_ids)}", "all",
                [f"{r} has no test case." for r in absent])
        gaps = []
        if empty := lint.without_checks(self.test_code):
            gaps.append(f"These tests check nothing: {', '.join(empty)}. Add an assert that can fail, or remove them.")
        if broad := lint.any_error_accepted(self.test_code, self.source):
            gaps.append(f"These tests accept any error: {', '.join(broad)}. Name the exact exception in "
                        "pytest.raises, because Exception would also hide a mistake in the test.")
        add("assertions", "Every test can fail", f"{len(empty) + len(broad)} cannot", "0 cannot", gaps)
        if self.written_by_agent:
            planned, gaps = {c.test_name for c in self.cases.values()}, []
            fix = "Send the whole plan again with plan_test_cases, one case per test, with its exact function name."
            if absent := sorted(planned - run.outcomes.keys()):
                gaps.append(f"The plan names tests that did not run: {', '.join(absent)}. {fix}")
            if unplanned := [name for name in run.outcomes if name not in planned]:
                gaps.append(f"These tests have no planned test case: {', '.join(unplanned)}. {fix}")
            add("plan", "Plan and tests match", "yes" if not gaps else "no", "yes", gaps)
        skipped = [name for name, o in run.outcomes.items() if o == "skipped"]
        add("skipped", "No test is skipped", len(skipped), "0",
            [f"{name} is skipped. Skipping is not allowed." for name in skipped])
        gaps = self._defect_gaps(run)
        add("defects", "Every expected failure shows a real defect", f"{len(self.bugs)} reported",
            "each with its own failing test", gaps)
        return checks

    @staticmethod
    def _failures(run: TestRun) -> str:
        """The reasons first: in pytest's own output they can be far from the end, or cut off."""
        failed = [t for t in run.details if t["outcome"] == "failed"]
        lines = [f"- {t['name']}: {t['error']}: {t['message'].strip()[:300]}\n" for t in failed[:10]]
        if len(failed) > 10:
            lines.append(f"- and {len(failed) - 10} more\n")
        return "".join(lines) + ("Output of pytest:\n" if lines else "")

    def _defect_gaps(self, run: TestRun) -> list[str]:
        """An expected failure is where a suite could hide anything, so each must be strict, reported and genuine."""
        found = [f"{name} is marked xfail but no bug was reported for it. Use report_bugs."
                 for name, outcome in run.outcomes.items() if outcome == "xfailed" and name not in self.bugs]
        found += [f"A bug was reported for {name}, so that test must be a strict xfail."
                  for name in self.bugs if run.outcomes.get(name) != "xfailed"]
        expected = {}
        for test in run.details:
            if test["outcome"] == "xfailed":
                expected.setdefault(test["function"], test)
        for name, test in expected.items():
            if not test["strict"]:
                found.append(f"{name} needs @pytest.mark.xfail(strict=True, ...), so that it fails once the bug is "
                             "fixed.")
            if test["error"] not in ("AssertionError", "Failed") and not test["from_code"]:
                found.append(f"{name} does not show a bug. It fails because the test itself is wrong: {test['error']}: "
                             f"{test['message'][:200]}")
        return found

    def idle_tests(self) -> list[str]:
        """Passing tests that no planted bug could upset. Known only if every test met every mutant."""
        m = self.last_mutation
        if not m or not m.complete or m.unstable:
            return []
        busy = {name for mutant in m.mutants for name in mutant.killed_by}
        return [n for n, o in self.last_run.outcomes.items() if o == "passed" and n not in busy]

    def gaps(self) -> list[str]:
        return [gap for check in self.gate() for gap in check.gaps]

    def save_tests(self, code: str) -> str:
        """Check and store the test file. Nothing changes if it is refused."""
        try:
            tests = lint.count_tests(code)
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
                    plain values as arguments, such as f([(1, 2)], "x") or f(Decimal("1.50"), date(2026, 1, 31)).
                    `working` is the calculation, step by step, in the units the function uses, ending with the
                    final result. `outcome` is returns or raises. `expected` is that final result as a Python value,
                    or the exception's class name. `limit` is the number from the requirements that this call sits
                    exactly on, or empty.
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
            covered = {i for e in store.values() for i in oracle.ids(e.requirement)}
            missing = [r for r in self.requirement_ids if r not in covered]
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
            if m.unstable:
                raise ValueError(f"the tests are not reliable: {m.unstable}")
            idle = self.idle_tests()
            return (f"Killed {m.killed} of {m.total} ({m.score:.1f}%). Survivors:\n" + "\n".join(m.survivors)
                    + (f"\nThese tests caught no mutant, so check that their assertions are exact: {', '.join(idle)}"
                       if idle else ""))

        @beta_tool
        def report_bugs(bugs: list[Bug]) -> str:
            """Report where the target breaks a requirement. Replaces the earlier list, so send every bug;
            leave one out to withdraw it. Each bug's test must assert the required behaviour and carry
            @pytest.mark.xfail(strict=True, reason=...).

            Args:
                bugs: The defects, each with the pytest function that demonstrates it.
            """
            self.bugs = {b.test_name: b for b in bugs}
            return f"Recorded {len(bugs)} bug report{'' if len(bugs) == 1 else 's'}."

        # Taking write_tests away works better than a refusal: small models resend the whole file regardless.
        return [list_files, read_file, plan_test_cases, *([] if self.has_worked else [write_tests]), edit_tests,
                run_test_suite, run_mutation_test, report_bugs]
