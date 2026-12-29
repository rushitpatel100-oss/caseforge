from pathlib import Path

import caseforge
from caseforge import oracle
from caseforge.workspace import Workspace

SAMPLE = Path(caseforge.__file__).parent / "sample"


def call(ws, tool, **args):
    return next(t for t in ws.tools() if t.name == tool).call(args)


def mismatch(call="order_total([(10000, 1)])", expected="9000", outcome="returns", req="REQ-3", verdict="conflict"):
    example = oracle.Example(requirement=req, call=call, working="", outcome=outcome, expected=expected)
    return oracle.Checked(example, "returns 10000", verdict)


def case(test_name, requirement="any"):
    return {"id": test_name, "requirement": requirement, "title": "t", "technique": "boundary", "priority": "high",
            "steps": "", "expected": "", "test_name": test_name}


def bug(test_name, requirement="any"):
    return {"requirement": requirement, "summary": "", "expected": "", "actual": "", "test_name": test_name}


def module(tmp_path, source, tests="", requirements=None, **options):
    """A workspace for a module `m`, with its tests written and planned."""
    project = tmp_path / "p"
    project.mkdir()
    (project / "m.py").write_text(source)
    if requirements:
        (project / "r.md").write_text(requirements)
    ws = Workspace(project, project / "m.py", project / "r.md" if requirements else None, tmp_path / "s", **options)
    if tests:
        call(ws, "write_tests", code=tests)
        names = [line.split("def ")[1].split("(")[0] for line in tests.splitlines() if "def test" in line]
        call(ws, "plan_test_cases", cases=[case(n) for n in names])
    return ws
