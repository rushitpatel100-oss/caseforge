import argparse
import sys
import tempfile
from importlib.resources import as_file, files
from pathlib import Path

from . import agent, demo, report
from .workspace import Workspace


def percent(value: str) -> float:
    number = float(value)
    if not 0 <= number <= 100:
        raise argparse.ArgumentTypeError("must be between 0 and 100")
    return number


def main(argv: list[str] | None = None) -> int:
    """Exit code: 0 = quality gate passed, 1 = gaps or open reviews remain, 2 = could not run."""
    parser = argparse.ArgumentParser(prog="caseforge", description="AI agent that writes and proves test cases")
    commands = parser.add_subparsers(dest="command", required=True)
    gen = commands.add_parser("generate", help="generate tests for a Python module with Claude")
    gen.add_argument("target", type=Path, help="Python file to test")
    gen.add_argument("--requirements", type=Path, help="text or Markdown file with IDs such as REQ-1")
    gen.add_argument("--root", type=Path, help="folder that imports start from (default: the target's folder)")
    gen.add_argument("--model", default="claude-opus-5-6")
    gen.add_argument("--ollama", metavar="MODEL", help="use this local Ollama model instead of Claude; no API key")
    gen.add_argument("--effort", default="medium", choices=["low", "medium", "high", "xhigh", "max"])
    gen.add_argument("--min-coverage", type=percent, default=90)
    gen.add_argument("--min-mutation", type=percent, default=80)
    gen.add_argument("--max-tests", type=int, default=40, help="upper limit on test functions")
    gen.add_argument("--max-turns", type=int, default=40, help="upper limit on model calls, which caps cost")
    dem = commands.add_parser("demo", help="run the whole pipeline on a sample; scripted model, no API key")
    for command in (gen, dem):
        command.add_argument("--out", type=Path, default=Path("caseforge-out"))
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(errors="replace")  # Windows consoles that are not UTF-8

    try:
        with tempfile.TemporaryDirectory() as tmp, as_file(files("caseforge") / "sample") as sample:
            if args.command == "demo":
                ws = Workspace(sample, sample / "pricing.py", sample / "requirements.md", Path(tmp))
                result, label = agent.run(ws, demo.scripted_model()), "scripted demo (no AI call)"
            else:
                ws = Workspace(args.root or args.target.parent, args.target, args.requirements, Path(tmp),
                               args.min_coverage, args.min_mutation, args.max_tests)
                model = agent.ollama(args.ollama) if args.ollama else agent.claude(args.model, args.effort)
                result, label = agent.run(ws, model, args.max_turns), args.ollama or args.model
            report.write(ws, result, label, args.out)
    except (OSError, ValueError, SyntaxError) as e:
        print(f"caseforge: {e}", file=sys.stderr)
        return 2

    print(f"\n{result.status.upper()}: {len(ws.cases)} test cases, {len(ws.bugs)} bugs found, "
          f"{result.input_tokens + result.output_tokens} tokens. Report: {args.out / 'report.html'}")
    if ws.requirements:
        print(f"Requirements check: {ws.check_summary()}.")
    for item in result.review:
        print(f"Review: {item}")
    if result.status.startswith("API error"):
        return 2
    return 0 if result.passed else 1


