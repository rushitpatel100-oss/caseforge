"""Writes the results: the tests, a test case document, an HTML report, a summary for CI and the raw run as JSON."""

import json
from html import escape
from importlib.resources import files
from pathlib import Path

ORIGIN = {"scripted": "Scripted demo: the model's replies are prepared, every measurement is real",
          "live": "Live run: an AI model chose every step", "check": "Check of existing tests, no AI involved"}


def verdict(data: dict) -> str:
    """The run in one sentence, for people who do not know the terms."""
    if not data["run"]:
        return "No tests could be run."
    tests, bugs = len(data["run"]["outcomes"]), len(data["bugs"])
    start = f"{tests} test{'s' * (tests != 1)} for {data['module']}"
    if m := data["mutation"]:
        start += (f" caught {m['killed']} of {m['total']} deliberately planted bugs" if not m["unstable"]
                  else " do not give the same result every time")
    if bugs:
        start += f" and show {bugs} real defect{'s' * (bugs != 1)} in the code" if all(
            b["evidence"] == "confirmed" for b in data["bugs"]) else f" and {bugs} possible defect{'s' * (bugs != 1)}"
    return start + "."


def html(data: dict) -> str:
    assets = files("caseforge") / "assets"
    css, js, page = ((assets / f"report.{kind}").read_text(encoding="utf-8") for kind in ("css", "js", "html"))
    # `<` never appears in the embedded data, so no text from a run can end the script element.
    embedded = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c").replace("\u2028", " ").replace(
        "\u2029", " ")
    parts = {"TITLE": escape(f"CaseForge: {data['module']}"), "VERDICT": escape(verdict(data)),
             "STATUS": escape(data["status"]), "ORIGIN": escape(ORIGIN[data["mode"]]), "CSS": css, "JS": js,
             "DATA": embedded}
    before, *rest = page.split("{{")  # one pass, so that text from the run is never treated as a placeholder
    return before + "".join(parts[name] + tail for name, _, tail in (piece.partition("}}") for piece in rest))


def _row(*cells: object) -> str:
    return "| " + " | ".join(str(c).replace("|", "\\|").replace("\n", "<br>") for c in cells) + " |"


def test_cases(data: dict) -> str:
    lines = [f"# Test cases: {data['module']}", "",
             _row("ID", "Requirement", "Title", "Technique", "Priority", "Steps", "Expected", "Automated by"),
             _row(*["---"] * 8)]
    lines += [_row(c["id"], c["requirement"], c["title"], c["technique"], c["priority"], c["steps"], c["expected"],
                   f"`{c['test_name']}`") for c in data["cases"]]
    return "\n".join(lines) + "\n"


test_cases.__test__ = False


def summary(data: dict) -> str:
    """Short Markdown for a pull request or a CI job page."""
    lines = [f"## CaseForge: {data['module']} - {data['status']}", "", verdict(data), "",
             f"_{ORIGIN[data['mode']]}. Model: {data['model']}._", "",
             _row("Quality gate", "Measured", "Target", ""), _row(*["---"] * 4)]
    lines += [_row(c["title"], c["measured"], c["target"], "met" if c["passed"] else "**not met**")
              for c in data["gate"]]
    if data["bugs"]:
        lines += ["", "### Defects", "", _row("Requirement", "Summary", "Evidence", "Test"), _row(*["---"] * 4)]
        lines += [_row(b["requirement"], b["summary"], b["evidence"], f"`{b['test_name']}`") for b in data["bugs"]]
    if data["review"]:
        lines += ["", "### Needs a person", "", *(f"- {r}" for r in data["review"])]
    if gaps := data["gaps"]:
        lines += ["", "### Open gaps", "", *("- " + g.replace("\n", "\n  ") for g in gaps)]
    return "\n".join(lines) + "\n"


def write(data: dict, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    texts = {"report.html": html(data), "summary.md": summary(data), "run.json": json.dumps(data, indent=1)}
    if data["mode"] != "check":  # there the tests and their design are the user's own
        texts["TEST_CASES.md"] = test_cases(data)
        if data["test_code"]:
            texts[data["test_files"][0]] = data["test_code"]
    for name, text in texts.items():
        (out / name).write_text(text, encoding="utf-8")


def load(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        data = None
    if not isinstance(data, dict) or data.get("schema") != 2:
        raise ValueError(f"{path} is not a run.json of this CaseForge version. Run it again to get one")
    return data
