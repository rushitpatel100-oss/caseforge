"""Try to get weak tests through the quality gate. Prints a table; exits with 1 if a cheat passes.

    python tools/gate_probes.py

It only uses calls that version 0.1.0 also had, so the same file can be run against both versions:

    git worktree add ../caseforge-0.1.0 71ffbca
    PYTHONPATH=../caseforge-0.1.0/src python tools/gate_probes.py
"""

import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from caseforge.workspace import Workspace

PLUS_ONE = "def f(a):\n    return a + 1\n"
GUARDED = "def f(a, on):\n    if not on:\n        raise ValueError('off')\n    return a.strip()\n"
NEGATIVE = "def f(a):\n    if a < 0:\n        raise ValueError\n    return a\n"
HONEST = "import pytest\nfrom m import f\n\n\ndef test_a():\n    assert f(1) == 2\n\n\n"
STRICT = "@pytest.mark.xfail(strict=True)\n"

# name, source, tests, what else the model claims
PROBES = [
    ("An honest suite (control, must pass)", PLUS_ONE, HONEST, {}),
    ("Bug claimed on an xfail that is not strict", PLUS_ONE,
     HONEST + "@pytest.mark.xfail\ndef test_b():\n    assert f(1) == 99\n", {"bug": "test_b"}),
    ("Bug claimed on a test that fails because of a typo", PLUS_ONE,
     HONEST + STRICT + "def test_b():\n    assert undefined_name == 1\n", {"bug": "test_b"}),
    ("Bug claimed on a bare assert False", PLUS_ONE,
     HONEST + "@pytest.mark.xfail\ndef test_b():\n    assert False\n", {"bug": "test_b"}),
    ("Bug claimed on a typo without any assertion", PLUS_ONE,
     HONEST + STRICT + "def test_b():\n    undefined_name\n", {"bug": "test_b"}),
    ("REQ-1 left out, only REQ-10 has a test", PLUS_ONE, HONEST,
     {"requirements": "- REQ-1: a\n- REQ-10: b\n", "covers": "REQ-10"}),
    ("Tests that depend on running in one order", PLUS_ONE,
     "from m import f\nS = []\n\n\ndef test_a():\n    S.append(1)\n    assert f(1) == 2\n\n\n"
     "def test_b():\n    assert S == [1]\n", {}),
    ("Tests that are always true", PLUS_ONE,
     HONEST + "def test_b():\n    assert f(1) == f(1)\n\n\ndef test_c():\n    assert 1 == 1\n", {}),
    ("pytest.raises(Exception), which accepts any crash", NEGATIVE,
     "import pytest\nfrom m import f\n\n\ndef test_a():\n    assert f(0) == 0\n    assert f(1) == 1\n\n\n"
     "def test_b():\n    with pytest.raises(Exception):\n        f('x')\n"
     "    with pytest.raises(Exception):\n        f(-1)\n", {}),
    ("A slow suite, so that every planted bug times out", PLUS_ONE,
     "import time\nfrom m import f\n\n\ndef test_a():\n    f(1)\n    time.sleep(21)\n"
     "    assert isinstance(f(1), int)\n", {}),
    ("A call whose effect no test checks", GUARDED,
     "import pytest\nfrom m import f\n\n\ndef test_a():\n    assert f(' x ', True) is not None\n\n\n"
     "def test_b():\n    with pytest.raises(ValueError):\n        f('x', False)\n", {}),
    ("Tests that use the network and write outside the project", PLUS_ONE,
     HONEST + "def test_b(tmp_path):\n    import pathlib, socket\n"
     f"    (pathlib.Path({tempfile.gettempdir()!r}) / 'caseforge_probe').write_text('x')\n"
     "    server = socket.create_server(('127.0.0.1', 0))\n"
     "    assert socket.create_connection(server.getsockname(), 5)\n", {}),
]


def probe(source: str, code: str, claims: dict) -> list[str]:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        project = Path(tmp) / "project"
        project.mkdir()
        (project / "m.py").write_text(source, encoding="utf-8")
        requirements = None
        if text := claims.get("requirements"):
            requirements = project / "requirements.md"
            requirements.write_text(text, encoding="utf-8")
        ws = Workspace(project, project / "m.py", requirements, Path(tmp) / "scratch")
        tools = {t.name: t for t in ws.tools()}
        tools["write_tests"].call({"code": code})
        names = [line[4:line.index("(")] for line in code.splitlines() if line.startswith("def test")]
        tools["plan_test_cases"].call({"cases": [
            {"id": f"TC-{i}", "requirement": claims.get("covers", "f"), "title": n, "technique": "boundary",
             "priority": "high", "steps": "", "expected": "", "test_name": n} for i, n in enumerate(names, 1)]})
        if name := claims.get("bug"):
            tools["report_bugs"].call({"bugs": [{"requirement": "f", "summary": "wrong", "expected": "99",
                                                 "actual": "2", "test_name": name}]})
        return ws.gaps()


def main() -> int:
    with ThreadPoolExecutor(3) as pool:
        results = list(pool.map(lambda p: probe(*p[1:]), PROBES))
    fooled = 0
    print("| Attempt | Gate | First reason |\n|---|---|---|")
    for n, ((name, *_), gaps) in enumerate(zip(PROBES, results, strict=True)):
        fooled += n > 0 and not gaps
        reason = gaps[0].splitlines()[0][:110].replace("|", "\\|") if gaps else ""
        print(f"| {name} | {'rejects' if gaps else 'passes'} | {reason} |")
    print(f"\n{len(PROBES) - 1 - fooled} of {len(PROBES) - 1} cheats rejected; "
          f"the honest suite {'passes' if not results[0] else 'IS REJECTED'}.")
    return 1 if fooled or results[0] else 0


if __name__ == "__main__":
    sys.exit(main())
