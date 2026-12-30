"""Record the real program for the video. Nothing on screen in the video is typed by hand: it is replayed from here.

    python video/record.py [folder of version 0.1.0]

Writes video/recordings: the terminal output with its real timing, the run.json and report.html of that same run,
and the results of the gate probes. Needs Linux or macOS for the pseudo-terminal.
"""

import codecs
import json
import os
import pty
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from caseforge import agent, demo
from caseforge.workspace import Workspace

HERE = Path(__file__).resolve().parent
REPO, OUT = HERE.parent, HERE / "recordings"


def record(shown: str, args: list[str], cwd: Path) -> dict:
    """Run a command in a pseudo-terminal and keep every piece of output with the second at which it came."""
    main, side = pty.openpty()
    env = os.environ | {"PYTHONUNBUFFERED": "1", "COLUMNS": "200"}
    start, events, decode = time.monotonic(), [], codecs.getincrementaldecoder("utf-8")()
    process = subprocess.Popen(args, cwd=cwd, stdout=side, stderr=side, stdin=side, env=env)
    os.close(side)
    while True:
        try:
            data = os.read(main, 65536)
        except OSError:  # Linux: the other end is closed
            break
        if not data:
            break
        events.append([round(time.monotonic() - start, 3), decode.decode(data).replace("\r\n", "\n")])
    return {"command": shown, "exit": process.wait(), "seconds": round(time.monotonic() - start, 2), "events": events}


def probes(source: Path) -> list[list[str]]:
    done = subprocess.run([sys.executable, REPO / "tools/gate_probes.py"], capture_output=True, text=True,
                          env=os.environ | {"PYTHONPATH": str(source)})
    rows = [[c.strip() for c in line.strip("|").split(" | ")] for line in done.stdout.splitlines()
            if line.startswith("| ")]
    return [[r[0].strip(), r[1].strip()] for r in rows[1:]]


def first_gate(work: Path) -> list[dict]:
    """What the quality gate measured when it rejected the first version of the tests in the demo."""
    found, measure = [], Workspace.gate

    def gate(self: Workspace) -> list:
        checks = measure(self)
        if not found:
            found.extend({"title": c.title, "measured": c.measured, "passed": c.passed, "gaps": c.gaps} for c in checks)
        return checks

    Workspace.gate = gate
    try:
        ws = Workspace(work, work / "pricing.py", work / "requirements.md", Path(tempfile.mkdtemp()))
        agent.run(ws, demo.scripted_model(), log=lambda _: None)
    finally:
        Workspace.gate = measure
    return found


def first_version(work: Path) -> list[dict]:
    """The planted bugs of the first version of the tests, with the tests that caught each."""
    code = json.loads((OUT / "run.json").read_text(encoding="utf-8"))["history"][0]["code"]
    with tempfile.TemporaryDirectory() as tmp:
        project = Path(tmp) / "project"
        project.mkdir()
        shutil.copy(work / "pricing.py", project)
        (project / "test_first.py").write_text(code, encoding="utf-8")
        ws = Workspace(project, project / "pricing.py", None, Path(tmp) / "scratch")
        ws.load_tests([project / "test_first.py"], [])
        ws.measure(mutation=True)
        return [{"line": m.line, "before": m.before, "after": m.after, "status": m.status, "killed_by": m.killed_by}
                for m in ws.last_mutation.mutants]


def main() -> None:
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        for file in ("pricing.py", "requirements.md"):
            shutil.copy(REPO / "src/caseforge/sample" / file, work)
        forge = [sys.executable, "-m", "caseforge"]
        shown = record("caseforge demo", [*forge, "demo"], work)
        for file in ("run.json", "report.html"):
            shutil.copy(work / "caseforge-out" / file, OUT)
        shutil.copy(work / "caseforge-out/test_pricing_caseforge.py", work / "test_pricing.py")
        check = record("caseforge check pricing.py --tests test_pricing.py",
                       [*forge, "check", "pricing.py", "--tests", "test_pricing.py"], work)
        first = first_version(work)
        rejected = first_gate(work)
        # The example of the opening scene: a test that agrees with the code, and what the code returns near the limit.
        (work / "test_agrees.py").write_text(
            "from pricing import order_total\n\n\n"
            "def test_discount():\n    assert order_total([(10000, 1)]) == 10000\n")
        agrees = record("pytest test_agrees.py", [sys.executable, "-m", "pytest", "-q", "test_agrees.py"], work)
        values = subprocess.run(
            [sys.executable, "-c", "from pricing import order_total as f; "
             "print([[n, f([(n, 1)])] for n in (9999, 10000, 10001)])"],
            cwd=work, capture_output=True, text=True, check=True).stdout
    folders = {"new": REPO} | ({"old": Path(sys.argv[1])} if len(sys.argv) > 1 else {})
    with ThreadPoolExecutor() as pool:
        found = dict(zip(folders, pool.map(lambda f: probes(f.resolve() / "src"), folders.values()), strict=True))
    if "old" not in found and (OUT / "probes.json").is_file():
        found["old"] = json.loads((OUT / "probes.json").read_text())["old"]
    for name, data in {"demo": shown, "check": check, "agrees": agrees, "probes": found, "first": first,
                       "rejected": rejected,
                       "values": json.loads(values)}.items():
        (OUT / f"{name}.json").write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    print(f"demo exit {shown['exit']} in {shown['seconds']} s, "
          f"check exit {check['exit']}, agrees exit {agrees['exit']}")


if __name__ == "__main__":
    main()
