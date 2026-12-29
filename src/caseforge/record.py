"""Everything a run measured, as plain data. run.json, the HTML report and the summary are all made from this."""

import platform
import sys
from dataclasses import asdict
from datetime import UTC, datetime
from importlib.metadata import PackageNotFoundError, version

from . import oracle
from .agent import Result
from .workspace import Workspace

SCHEMA = 2


def installed_version() -> str:
    try:
        return version("caseforge")
    except PackageNotFoundError:
        return "unknown"


def _bugs(ws: Workspace) -> list[dict]:
    confirmed, details = ws.confirmed_bugs(), {}
    for test in ws.last_run.details if ws.last_run else []:
        if test["outcome"] == "xfailed":
            details.setdefault(test["function"], test)
    found = []
    for name, bug in ws.bugs.items():
        entry = bug.model_dump() | {
            "evidence": "confirmed" if name in confirmed else "claimed", "call": "", "required": "", "observed": "",
            "working": "", "script": "",
            "test_error": f"{details[name]['error']}: {details[name]['message']}" if name in details else "",
            "command": f"pytest {' '.join(ws.test_files)} -k {name} --runxfail"}
        if c := confirmed.get(name):
            e = c.example
            types = oracle.TYPES_IMPORT if any(f"{t}(" in e.call for t in oracle.TYPES) else ""
            entry |= {"call": e.call, "required": f"{e.outcome} {e.expected}", "observed": c.actual,
                      "working": e.working, "limit": e.limit,
                      "script": f"{types}from {ws.module} import {e.call.split('(')[0]}\n\nprint({e.call})\n"
                                f"# required by {e.requirement}: {e.outcome} {e.expected}\n# actual: {c.actual}"}
        found.append(entry)
    return found


def _requirements(ws: Workspace, review: list[str]) -> list[dict]:
    outcomes, found = ws.last_run.outcomes if ws.last_run else {}, []
    all_limits = oracle.limits(ws.requirements)
    for req, text in oracle.requirement_texts(ws.requirements).items():
        cases = [c for c in ws.cases.values() if req in oracle.ids(c.requirement)]
        results = [outcomes.get(c.test_name, "not run") for c in cases]
        if any(req in oracle.ids(b.requirement) and outcomes.get(b.test_name) == "xfailed" for b in ws.bugs.values()):
            status = "defect"
        elif any(req in oracle.ids(r.split(":")[0]) for r in review):
            status = "review"
        elif not cases:
            status = "untested"
        else:
            status = "tested" if all(r == "passed" for r in results) else "failing"
        examples = [c for c in ws.checked if req in oracle.ids(c.example.requirement)]
        found.append({
            "id": req, "text": text, "status": status, "cases": [c.id for c in cases],
            "tests": [c.test_name for c in cases],
            "agreed": sum(c.verdict == "agrees" for c in examples), "checked": len(examples),
            "limits": [{"value": f"{n:g}", "on_limit": any(n in oracle._numbers(c.example.limit) for c in examples)}
                       for r, n in all_limits if r == req]})
    return found


def build(ws: Workspace, result: Result, model: str, mode: str) -> dict:
    """`mode` is scripted (a demo), live (an AI model chose every step) or check (existing tests, no AI)."""
    run, mutation = ws.last_run, ws.last_mutation
    return {
        "schema": SCHEMA, "caseforge": installed_version(), "created": datetime.now(UTC).isoformat(timespec="seconds"),
        "python": platform.python_version(), "platform": sys.platform, "mode": mode, "model": model,
        "module": ws.module, "target": ws.target, "test_files": ws.test_files,
        "options": {"min_coverage": ws.min_coverage, "min_mutation": ws.min_mutation, "max_tests": ws.max_tests,
                    "max_mutants": ws.max_mutants, "allow": list(ws.project.allow)},
        **asdict(result),
        "gate": [asdict(c) | {"passed": c.passed} for c in ws.gate()],
        "run": asdict(run) if run else None,
        "mutation": {
            "score": mutation.score, "killed": mutation.killed, "total": mutation.total,
            "generated": mutation.generated, "complete": mutation.complete, "unstable": mutation.unstable,
            "seconds": mutation.seconds, "idle_tests": ws.idle_tests(),
            "mutants": [{k: v for k, v in asdict(m).items() if k != "source"} for m in mutation.mutants],
        } if mutation else None,
        "requirements": _requirements(ws, result.review),
        "requirements_check": [asdict(c) | {"example": c.example.model_dump()} for c in ws.checked],
        "check_summary": ws.check_summary() if ws.checked else "",
        "cases": [c.model_dump() | {"result": run.outcomes.get(c.test_name, "not run") if run else "not run"}
                  for c in ws.cases.values()],
        "bugs": _bugs(ws), "history": ws.history, "source": ws.source, "test_code": ws.test_code,
    }
