"""Writes the results: the tests, a test case document, an HTML report and the raw run as JSON."""

import json
from dataclasses import asdict
from html import escape
from pathlib import Path

from .agent import Result
from .workspace import Workspace

CSS = """
:root{color-scheme:light dark;--line:light-dark(#d5dae1,#38404b);--soft:light-dark(#f4f6f8,#1b2027);
--good:light-dark(#116b3a,#5fd39a);--bad:light-dark(#a92419,#ff9a8f)}
body{font:16px/1.55 system-ui,sans-serif;max-width:1040px;margin:0 auto;padding:2rem 1rem;
background:light-dark(#fff,#12161b);color:light-dark(#1a2027,#e6eaef)}
h1{margin:0}h2{margin-top:2.5rem;font-size:1.25rem}.good{color:var(--good)}.bad{color:var(--bad)}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:.75rem;margin:1.5rem 0}
.tiles div{background:var(--soft);border-radius:8px;padding:.9rem 1rem}.tiles b{display:block;font-size:1.6rem}
.scroll{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:.92rem}
th,td{text-align:left;vertical-align:top;padding:.5rem .6rem;border-bottom:1px solid var(--line)}
pre{background:var(--soft);padding:1rem;border-radius:8px;overflow-x:auto;font-size:.85rem;white-space:pre-wrap}
td:first-child{white-space:nowrap}summary{cursor:pointer;padding:.3rem 0}
"""


VERDICTS = {"agrees": "matches", "conflict": "differs", "withdrawn": "withdrawn: first answer was wrong",
            "unresolved": "unclear: two different answers", "unusable": "the call could not be judged"}


def table(headers: list[str], rows: list[list[str]]) -> str:
    head = "".join(f"<th scope=col>{escape(h)}</th>" for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{escape(str(c))}</td>" for c in row) + "</tr>" for row in rows)
    return f"<div class=scroll><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"


def html(ws: Workspace, result: Result, label: str) -> str:
    run, mutation = ws.last_run, ws.last_mutation
    outcomes = run.outcomes if run else {}
    tiles = [(f"{run.coverage:.0f}%" if run else "-", "branch coverage"),
             (f"{mutation.score:.0f}%" if mutation else "-", "mutation score"),
             (len(ws.cases), "test cases"), (len(ws.bugs), "bugs found"),
             (f"{result.input_tokens + result.output_tokens:,}", "tokens used")]
    parts = [
        f"<h1>Test report: {escape(ws.module)}</h1>",
        f"<p>Model: {escape(label)}. Quality gate: <strong class={'good' if result.passed else 'bad'}>"
        f"{escape(result.status)}</strong> after {result.turns} turns and {result.gate_checks} gate checks.</p>",
        "<div class=tiles>" + "".join(f"<div><b>{v}</b>{n}</div>" for v, n in tiles) + "</div>",
    ]
    if result.review:
        parts.append("<h2>Needs your review</h2><p>The model's answer from the requirements differs from the code, and "
                     "no reported bug settles it. Either one may be wrong.</p>"
                     + "".join(f"<pre>{escape(r)}</pre>" for r in result.review))
    if result.gaps:
        parts.append("<h2>Open gaps</h2>" + "".join(f"<pre>{escape(g)}</pre>" for g in result.gaps))
    if ws.bugs:
        parts.append("<h2>Bugs found</h2>" + table(
            ["Requirement", "Summary", "Expected", "Actual", "Test"],
            [[b.requirement, b.summary, b.expected, b.actual, b.test_name] for b in ws.bugs.values()]))
    if ws.requirements:
        parts.append(f"<h2>Checked against the requirements</h2><p>{escape(ws.check_summary())}. Results were worked "
                     "out before the model saw the code.</p>")
        if ws.checked:
            parts.append(table(["Requirement", "Call", "Required", "The code", "Verdict", "Working"],
                               [[c.example.requirement, c.example.call, f"{c.example.outcome} {c.example.expected}",
                                 c.actual, VERDICTS[c.verdict], c.example.working] for c in ws.checked]))
    parts.append("<h2>How the suite improved</h2>" + table(
        ["Version", "Tests", "Failed", "Branch coverage", "Mutation score"],
        [[i, h["tests"], h["failed"], f"{h['coverage']:.1f}%",
          "not measured" if h["mutation"] is None else f"{h['mutation']:.1f}%"]
         for i, h in enumerate(ws.history, 1)]))
    parts.append("<h2>Test cases</h2>" + table(
        ["ID", "Requirement", "Title", "Technique", "Priority", "Steps", "Expected", "Result"],
        [[c.id, c.requirement, c.title, c.technique, c.priority, c.steps, c.expected,
          outcomes.get(c.test_name, "not run")] for c in ws.cases.values()]))
    if mutation and mutation.survivors:
        parts.append("<h2>Surviving mutants</h2><pre>" + escape("\n".join(mutation.survivors)) + "</pre>")
    parts.append("<h2>What the agent did</h2>" + "".join(
        f"<details><summary>{t['turn']}. {escape(t['kind'])}: {escape(t['name'])}</summary>"
        f"<pre>{escape(t['detail'])}</pre></details>" for t in result.trace))
    parts.append(f"<h2>Generated tests</h2><pre>{escape(ws.test_code)}</pre>")
    return ("<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width'>"
            f"<title>Test report: {escape(ws.module)}</title><style>{CSS}</style><body>{''.join(parts)}</body></html>")


def markdown(ws: Workspace) -> str:
    def row(*cells: str) -> str:
        return "| " + " | ".join(c.replace("|", "\\|").replace("\n", "<br>") for c in cells) + " |"

    lines = [f"# Test cases: {ws.module}", "",
             row("ID", "Requirement", "Title", "Technique", "Priority", "Steps", "Expected", "Automated by"),
             row(*["---"] * 8)]
    lines += [row(c.id, c.requirement, c.title, c.technique, c.priority, c.steps, c.expected, f"`{c.test_name}`")
              for c in ws.cases.values()]
    return "\n".join(lines) + "\n"


def write(ws: Workspace, result: Result, label: str, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    raw = {"model": label, "module": ws.module, **asdict(result), "history": ws.history,
           "cases": [c.model_dump() for c in ws.cases.values()],
           "requirements_check": [asdict(c) | {"example": c.example.model_dump()} for c in ws.checked],
           "bugs": [b.model_dump() for b in ws.bugs.values()]}
    for name, text in {"report.html": html(ws, result, label), "TEST_CASES.md": markdown(ws),
                       "run.json": json.dumps(raw, indent=2)}.items():
        (out / name).write_text(text, encoding="utf-8")
    if ws.test_code:
        (out / ws.test_file).write_text(ws.test_code, encoding="utf-8")
