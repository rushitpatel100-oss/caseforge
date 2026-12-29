import argparse
import json
import sys
import tempfile
import tomllib
from importlib.resources import as_file, files
from pathlib import Path

from . import agent, demo, record, report
from .workspace import Workspace

ALLOW = ("network", "files", "programs")
SETTINGS = {"model": str, "ollama": str, "effort": str, "min_coverage": float, "min_mutation": float,
            "max_tests": int, "max_turns": int, "max_mutants": int, "timeout": int, "allow": list, "fail_on_bugs": bool}


def percent(value: str) -> float:
    number = float(value)
    if not 0 <= number <= 100:
        raise argparse.ArgumentTypeError("must be between 0 and 100")
    return number


def positive(value: str) -> int:
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return number


def settings(folder: Path) -> dict:
    """[tool.caseforge] in pyproject.toml of the current folder, so that a team keeps its targets in one place."""
    file = folder / "pyproject.toml"
    if not file.is_file():
        return {}
    try:
        found = tomllib.loads(file.read_text(encoding="utf-8")).get("tool", {}).get("caseforge", {})
    except tomllib.TOMLDecodeError as e:
        raise ValueError(f"{file}: {e}") from e
    result = {k.replace("-", "_"): v for k, v in found.items()}
    for key, value in result.items():
        if key not in SETTINGS:
            raise ValueError(f"{file}: unknown setting {key} in [tool.caseforge]. Use one of {', '.join(SETTINGS)}")
        kind = SETTINGS[key]
        if not isinstance(value, (int, float) if kind is float else kind) or (
                isinstance(value, bool) and kind is not bool):
            raise ValueError(f"{file}: {key} must be a {kind.__name__}")
        if kind is float and not 0 <= value <= 100:
            raise ValueError(f"{file}: {key} must be between 0 and 100")
        if kind is int and value < 1:
            raise ValueError(f"{file}: {key} must be at least 1")
        if key == "allow" and not set(value) <= set(ALLOW):
            raise ValueError(f"{file}: allow may contain {', '.join(ALLOW)}")
    return result


def parser(defaults: dict) -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(prog="caseforge", description="AI agent that writes and proves test cases")
    top.add_argument("--version", action="version", version=f"%(prog)s {record.installed_version()}")
    commands = top.add_subparsers(dest="command", required=True)
    gen = commands.add_parser("generate", help="generate tests for a Python module with an AI model")
    chk = commands.add_parser("check", help="put existing tests through the same quality gate; no AI, no API key")
    dem = commands.add_parser("demo", help="run the whole pipeline on a sample; scripted model, no API key")
    rep = commands.add_parser("report", help="build report.html and summary.md again from a run.json")

    gen.add_argument("--model", default="claude-opus-5-6")
    gen.add_argument("--ollama", metavar="MODEL", help="use this local Ollama model instead of Claude; no API key")
    gen.add_argument("--effort", default="medium", choices=["low", "medium", "high", "xhigh", "max"],
                     help="how hard the model thinks; with --ollama, low switches thinking off, which is much faster")
    gen.add_argument("--max-tests", type=positive, default=40, help="upper limit on test functions")
    gen.add_argument("--max-turns", type=positive, default=40, help="upper limit on model calls, which caps cost")
    chk.add_argument("--tests", type=Path, nargs="+", required=True, help="test files for this module")
    chk.add_argument("--plan", type=Path, help="run.json of the run that wrote the tests, for traceability")
    for command in (gen, chk):
        command.add_argument("target", type=Path, help="Python file to test")
        command.add_argument("--requirements", type=Path, help="text or Markdown file with IDs such as REQ-1")
        command.add_argument("--root", type=Path, help="project folder that is copied and that imports start from "
                             + ("(default: the target's folder)" if command is gen else "(default: this folder)"))
        command.add_argument("--min-coverage", type=percent, default=90)
        command.add_argument("--min-mutation", type=percent, default=80)
        command.add_argument("--max-mutants", type=positive, default=80, help="planted bugs per measurement")
        command.add_argument("--timeout", type=positive, default=60, help="seconds one run of the tests may take")
        command.add_argument("--allow", action="append", choices=ALLOW, default=[],
                             help="let the tests use the network, change files outside the copy, or start programs")
        command.add_argument("--fail-on-bugs", action="store_true", help="exit with 1 if a defect is known")
        known = {a.dest for a in command._actions}
        command.set_defaults(**{k: v for k, v in defaults.items() if k in known})
    rep.add_argument("run", type=Path, help="run.json")
    for command in (gen, chk, dem, rep):
        command.add_argument("--out", type=Path, default=None if command is rep else Path("caseforge-out"))
    return top


def check(ws: Workspace, args: argparse.Namespace) -> agent.Result:
    plan = json.loads(args.plan.read_text(encoding="utf-8"))["cases"] if args.plan else []
    ws.load_tests(args.tests, plan)
    result = agent.Result(gate_checks=1)
    result.gaps = ws.gaps()
    result.passed = not result.gaps
    result.status = "passed" if result.passed else "quality gate not met"
    result.seconds = round(ws.last_run.seconds + (ws.last_mutation.seconds if ws.last_mutation else 0), 2)
    return result


def execute(args: argparse.Namespace, scratch: Path) -> dict:
    if args.command == "demo":
        with as_file(files("caseforge") / "sample") as sample:
            ws = Workspace(sample, sample / "pricing.py", sample / "requirements.md", scratch)
        return record.build(ws, agent.run(ws, demo.scripted_model()), "scripted demo (no AI call)", "scripted")
    root = args.root or (Path.cwd() if args.command == "check" else args.target.parent)
    ws = Workspace(root, args.target, args.requirements, scratch, args.min_coverage, args.min_mutation,
                   getattr(args, "max_tests", 40), args.max_mutants, tuple(args.allow), args.timeout)
    if args.command == "check":
        return record.build(ws, check(ws, args), "none", "check")
    if args.ollama:
        model = agent.ollama(args.ollama, think=args.effort != "low")
    else:
        model = agent.claude(args.model, args.effort)
    result = agent.run(ws, model, args.max_turns)
    return record.build(ws, result, f"{args.ollama} (Ollama)" if args.ollama else args.model, "live")


def main(argv: list[str] | None = None) -> int:
    """Exit code: 0 = quality gate passed, 1 = gaps or open reviews remain, 2 = could not run or finish."""
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")  # Windows consoles that are not UTF-8
    try:
        args = parser(settings(Path.cwd())).parse_args(argv)
        if args.command == "report":
            out = args.out or args.run.parent
            data = report.load(args.run)
            out.mkdir(parents=True, exist_ok=True)
            (out / "report.html").write_text(report.html(data), encoding="utf-8")
            (out / "summary.md").write_text(report.summary(data), encoding="utf-8")
            print(f"Report: {out / 'report.html'}")
            return 0
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            data = execute(args, Path(tmp))
        report.write(data, args.out)
    except (OSError, ValueError, SyntaxError, KeyError) as e:
        print(f"caseforge: {e}", file=sys.stderr)
        return 2

    name, colon, detail = data["status"].partition(":")
    print(f"\n{name.upper()}{colon}{detail}: {report.verdict(data)}")
    for item in data["gate"]:
        print(f"  {'ok ' if item['passed'] else 'GAP'} {item['title']}: {item['measured']} (target {item['target']})")
        for gap in item["gaps"]:  # the first lines say what is wrong, the report has the rest
            lines = gap.partition("\nOutput of pytest:")[0].splitlines()[:8]
            print("\n".join(f"        {line[:400]}" for line in lines))
    if data["check_summary"]:
        print(f"Requirements check: {data['check_summary']}.")
    for item in data["review"]:
        print(f"Review: {item}")
    if tokens := data["input_tokens"] + data["output_tokens"]:
        print(f"{tokens:,} tokens in {data['turns']} model calls, {data['seconds']:.0f} s.")
    print(f"Report: {args.out / 'report.html'}")
    if data["status"].startswith("API error") or data["status"] == "interrupted":
        return 2
    if getattr(args, "fail_on_bugs", False) and data["bugs"]:
        return 1
    return 0 if data["passed"] else 1
