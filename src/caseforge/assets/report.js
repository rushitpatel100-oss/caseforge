"use strict";
const D = JSON.parse(document.getElementById("data").textContent);
const $ = (id) => document.getElementById(id);

/* ---------- building blocks. Text from the run only ever becomes text nodes. ---------- */
function h(tag, props, ...kids) {
  const svg = ["svg", "g", "path", "line", "rect", "circle", "text", "title"].includes(tag);
  const el = svg ? document.createElementNS("http://www.w3.org/2000/svg", tag) : document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? "" : v);
  }
  el.append(...kids.flat(9).filter((k) => k != null && k !== false).map((k) => (k instanceof Node ? k : String(k))));
  return el;
}
const tenth = (n) => (n % 1 === 0.25 ? n - 0.05 : n).toFixed(1).replace(/\.0$/, ""); // like Python, which writes 91.25 as 91.2
const pct = (n) => (n == null ? "not measured" : `${tenth(+n)}%`);
const plural = (n, one, many) => `${n.toLocaleString("en")} ${n === 1 ? one : many || one + "s"}`;
const time = (s) => (s < 1 ? `${Math.round(s * 1000)} ms` : s < 90 ? `${s.toFixed(1)} s` : s < 5400 ? `${(s / 60).toFixed(1)} min` : `${(s / 3600).toFixed(1)} h`);
const ids = (t) => t.match(/\b[A-Z][A-Z0-9]*-\d+\b/g) || [];
const status = (kind, text, extra = "") => h("span", { class: `st ${kind} ${extra}`, "data-i": { good: "✓", bad: "✕", warn: "!" }[kind] || "–" }, text);
const RESULT = { passed: ["good", "Passed"], xfailed: ["bad", "Shows a defect"], failed: ["bad", "Failed"], skipped: ["warn", "Skipped"], "not run": ["warn", "Not run"] };
const REQ = { tested: ["good", "Tested"], defect: ["bad", "Defect found"], review: ["warn", "Needs a person"], untested: ["bad", "No test"], failing: ["bad", "Tests failing"] };
const MUT = { killed: ["good", "Caught"], timeout: ["good", "Caught (endless loop)"], survived: ["bad", "Missed"], "not covered": ["bad", "Missed, line never runs"] };
const caught = (m) => m.status === "killed" || m.status === "timeout";

const KEYWORDS = new Set("False None True and as assert async await break class continue def del elif else except finally for from global if import in is lambda match case nonlocal not or pass raise return try while with yield".split(" "));
function python(code) {
  const out = [], token = /("""[\s\S]*?"""|'''[\s\S]*?'''|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|(#[^\n]*)|(@[\w.]+)|\b(\d[\d_.]*)\b|\b([A-Za-z_]\w*)\b/g;
  let at = 0, m;
  while ((m = token.exec(code))) {
    const cls = m[1] ? "s" : m[2] ? "c" : m[3] ? "d" : m[4] ? "d" : KEYWORDS.has(m[5]) ? "k" : "";
    if (!cls) continue;
    out.push(code.slice(at, m.index), h("span", { class: cls }, m[0]));
    at = m.index + m[0].length;
  }
  return [...out, code.slice(at)];
}
function codeBox(code, copy = true) {
  const button = h("button", { class: "act", type: "button", onclick: async () => {
    try { await navigator.clipboard.writeText(code); button.textContent = "Copied"; }
    catch { getSelection().selectAllChildren(pre); button.textContent = "Selected, press Ctrl+C"; }
    setTimeout(() => (button.textContent = "Copy"), 1800);
  } }, "Copy");
  const pre = h("pre", { tabindex: 0 }, python(code));
  return h("div", { class: "copy" }, pre, copy && button);
}
function table(caption, heads, rows, stacked = true) {
  const n = (c) => (typeof c === "number" ? "n" : null);
  return h("div", { class: "scroll" }, h("table", { class: stacked ? "stacked" : null }, caption && h("caption", {}, caption),
    h("thead", {}, h("tr", {}, heads.map((t, i) => h("th", { scope: "col", class: rows[0] && n(rows[0][i]) }, t)))),
    h("tbody", {}, rows.map((r) => h("tr", {}, r.map((c, i) => h("td", { class: n(c), "data-h": heads[i] }, typeof c === "number" ? c.toLocaleString("en") : c)))))));
}
/* One tooltip for every mark that carries data-tip, for pointer and keyboard. */
const tip = $("tip");
function showTip(e) {
  const mark = e.target.closest?.("[data-tip]");
  if (!mark) return void (tip.hidden = true);
  tip.textContent = mark.dataset.tip; tip.hidden = false;
  const r = mark.getBoundingClientRect(), t = tip.getBoundingClientRect();
  tip.style.left = `${Math.max(8, Math.min(innerWidth - t.width - 8, r.left + r.width / 2 - t.width / 2))}px`;
  tip.style.top = `${r.top - t.height - 8 > 4 ? r.top - t.height - 8 : r.bottom + 8}px`;
}
for (const e of ["pointerover", "focusin"]) document.addEventListener(e, showTip);
document.addEventListener("focusout", () => (tip.hidden = true));
document.addEventListener("keydown", (e) => e.key === "Escape" && (tip.hidden = true));
addEventListener("scroll", () => (tip.hidden = true), true);

let fieldCount = 0;
function filterBar(fields, apply) {
  const inputs = {};
  const count = h("output", {});
  const run = () => (count.textContent = apply(Object.fromEntries(Object.entries(inputs).map(([k, i]) => [k, i.value]))));
  const bar = h("form", { class: "filters", onsubmit: (e) => e.preventDefault() }, fields.map(([key, label, options]) => {
    const id = `f${++fieldCount}`; // separate label and control: a wrapped select would be named after its options too
    const input = options ? h("select", { id, onchange: run }, options.map((o) => h("option", { value: Array.isArray(o) ? o[0] : o }, Array.isArray(o) ? o[1] : o)))
      : h("input", { id, type: "search", oninput: run, size: 18 });
    inputs[key] = input;
    if (options && options.length < 3 && options[0]?.[0] === "") return null; // "All" and one value: nothing to filter
    return h("div", {}, h("label", { for: id }, label), input);
  }), count);
  bar.set = (key, value) => { inputs[key].value = value; run(); };
  bar.run = run;
  return bar;
}

/* ---------- facts used in several places ---------- */
const run = D.run, mutation = D.mutation && !D.mutation.unstable ? D.mutation : null;
const mutants = mutation ? mutation.mutants : [];
const byTest = {};
for (const m of mutants) for (const t of m.killed_by) (byTest[t] ||= []).push(m);
const sources = {};
{ // the text of each generated test: from its decorators to the next statement at the same depth
  const lines = D.test_code.split("\n");
  lines.forEach((line, i) => {
    const m = /^(\s*)(?:async\s+)?def (test\w*)/.exec(line);
    if (!m) return;
    let from = i, to = i + 1;
    while (from && new RegExp(`^${m[1]}(@|#|\\)|\\])|^${m[1]}\\s+\\S`).test(lines[from - 1])) from--;
    while (to < lines.length && (!lines[to].trim() || /^\s*/.exec(lines[to])[0].length > m[1].length)) to++;
    sources[m[2]] = lines.slice(from, to).join("\n").trimEnd();
  });
}
const detailsOf = (name) => (run ? run.details.filter((d) => d.function === name) : []);

/* ---------- views ---------- */
function gateList() {
  return h("ul", { class: "gate" }, D.gate.map((c) => {
    const value = parseFloat(c.measured), target = parseFloat(c.target);
    const meter = (c.key === "coverage" || c.key === "mutation") && !isNaN(value);
    return h("li", {}, status(c.passed ? "good" : "bad", ""), h("span", {}, c.title, h("span", { class: "skip" }, c.passed ? " met" : " not met")),
      h("span", { class: "nowrap" }, h("b", {}, c.measured), h("span", { class: "soft small" }, meter ? ` of ${c.target} needed` : "")),
      meter && h("div", { class: "meter", "data-tip": `${c.title}: ${c.measured}, needed ${c.target}` }, h("i", { style: `width:${value}%` }), h("u", { style: `left:${target}%` })));
  }));
}
function progressChart() {
  const H = D.history, W = innerWidth < 640 ? 340 : 560, T = 26, B = 210, L = 38, R = W - (W < 400 ? 50 : 84);
  const x = (i) => (H.length === 1 ? (L + R) / 2 : L + 24 + (i * (R - L - 48)) / (H.length - 1)), y = (v) => B - ((B - T) * v) / 100;
  const series = [["Branch coverage", "coverage", "var(--s1)"], ["Mutation score", "mutation", "var(--s2)"]];
  const svg = h("svg", { viewBox: `0 0 ${W} 250`, style: "width:100%;max-width:40rem", role: "img", "aria-label": "Branch coverage and mutation score of each version of the tests. The table below has the numbers." });
  for (const v of [0, 50, 100]) svg.append(h("line", { class: "grid", x1: L, x2: R, y1: y(v), y2: y(v) }), h("text", { x: L - 6, y: y(v) + 4, "text-anchor": "end" }, v + "%"));
  const step = Math.ceil(H.length / 12);
  H.forEach((v, i) => (i % step === 0 || i === H.length - 1) && svg.append(h("text", { x: x(i), y: B + 20, "text-anchor": "middle" }, H.length > (W < 400 ? 3 : 6) ? i + 1 : `Version ${i + 1}`)));
  const ends = [];
  for (const [name, key, color] of series) {
    const pts = H.map((v, i) => [i, v[key]]).filter((p) => p[1] != null);
    if (!pts.length) continue;
    pts.slice(1).forEach((p, n) => svg.append(h("line", { x1: x(pts[n][0]), y1: y(pts[n][1]), x2: x(p[0]), y2: y(p[1]), style: `stroke:${color}`, "stroke-width": 2, "stroke-linecap": "round",
      "stroke-dasharray": p[0] - pts[n][0] > 1 ? "2 6" : null }))); // dotted across versions that were not measured
    for (const [i, v] of pts) svg.append(h("circle", { cx: x(i), cy: y(v), r: 5, style: `fill:${color};stroke:var(--surface);stroke-width:2` }));
    const last = pts.at(-1);
    ends.push([y(last[1]), pct(last[1]), x(last[0])]);
    if (pts.length > 1) svg.append(h("text", { class: "strong", x: x(pts[0][0]), y: y(pts[0][1]) + (key === "coverage" ? -11 : 21), "text-anchor": "middle" }, pct(pts[0][1])));
  }
  if (ends.length === 2 && Math.abs(ends[0][0] - ends[1][0]) < 15) ends[0][1] === ends[1][1] ? ends.pop() : (ends[0][0] <= ends[1][0] ? (ends[1][0] = ends[0][0] + 15) : (ends[0][0] = ends[1][0] + 15));
  for (const [py, text, px] of ends) svg.append(h("text", { class: "strong", x: px + 11, y: py + 4 }, text));
  H.forEach((v, i) => svg.append(h("rect", { x: x(i) - 22, y: T - 14, width: 44, height: B - T + 34, fill: "transparent", tabindex: 0,
    "data-tip": `Version ${i + 1} (turn ${v.turn})\n${plural(v.tests, "test")}, ${v.failed} failed\nBranch coverage ${pct(v.coverage)}\nMutation score ${pct(v.mutation)}` })));
  return h("figure", { class: "stack" }, h("div", { class: "legend" }, series.map(([n, , c]) => h("span", {}, h("i", { style: `background:${c}` }), n)),
      H.some((v, i) => v.mutation == null && i) && h("span", {}, "Dotted: versions in between were not measured, because a test failed")), svg,
    h("details", {}, h("summary", { class: "plain small" }, "Show as a table"), historyTable()));
}
const historyTable = () => table(null, ["Version", "Turn", "Tests", "Failed", "Branch coverage", "Mutation score", "Caught"],
  D.history.map((v, i) => [String(i + 1), String(v.turn || "-"), v.tests, v.failed, pct(v.coverage), pct(v.mutation), v.mutants == null ? "-" : `${v.killed} of ${v.mutants}`]));

function defectHead(b) {
  const required = b.required || b.expected || "see the test", observed = b.observed || b.actual || b.test_error;
  return [h("div", { class: "row" }, h("span", { class: "id" }, b.requirement), b.evidence === "confirmed" ? status("bad", "Confirmed defect") : status("warn", D.mode === "check" ? "Known failure" : "Claimed, needs a person")),
    h("h3", { class: "big" }, b.summary), b.call && h("code", {}, b.call),
    h("div", { class: "versus" }, h("div", { class: "want" }, h("span", { class: "small" }, "The requirement demands"), h("b", {}, required)), h("div", { class: "got" }, h("span", { class: "small" }, "The code"), h("b", {}, observed)))];
}
function overview() {
  const ok = D.passed, kind = ok ? "good" : D.status === "needs review" ? "warn" : "bad";
  const verdict = document.querySelector("noscript").textContent.match(/<h1>([\s\S]*?)<\/h1>/);
  const text = h("textarea", {}); text.innerHTML = verdict ? verdict[1] : ""; // our own escaped sentence, decoded as plain text
  const linked = D.requirements.filter((r) => r.cases.length).length;
  return [
    h("div", { class: "hero" }, status(kind, `Quality gate: ${D.status}`, "big"), h("h1", {}, text.value),
      h("p", { class: "lead" }, D.mode === "scripted" ? "This is a demonstration. The AI's replies were written in advance so that everyone gets the same run. The tests, coverage, planted bugs and gate decisions below were really executed."
        : D.mode === "check" ? "Existing tests were measured by the quality gate. No AI was involved."
        : `The model ${D.model} designed and wrote these tests. CaseForge ran them and measured the result; the model has no say in the verdict.`)),
    D.review.length > 0 && h("div", { class: "panel stack" }, h("h2", {}, "Needs a person"), h("p", { class: "soft" }, "The requirements and the code seem to disagree here, and the evidence does not settle which one is wrong."), D.review.map((r) => h("pre", { class: "wrap" }, r))),
    D.gaps.length > 0 && h("div", { class: "panel stack" }, h("h2", {}, "What is still open"), D.gaps.map((g) => h("pre", { class: "wrap" }, g))),
    D.bugs.slice(0, 3).map((b) => h("div", { class: "panel defect stack" }, defectHead(b), h("a", { href: "#defects" }, "How this was established, and how to reproduce it"))),
    h("div", { class: "cols" },
      h("div", { class: "panel" }, h("h2", {}, "Quality gate"), h("p", { class: "soft small" }, "Every line is measured by plain code. All must be met."), gateList()),
      h("div", { class: "stack" },
        D.history.length === 1 && missed.length > 0 && h("div", { class: "panel" }, h("h2", {}, "What the tests missed"), h("p", { class: "soft small" }, `${plural(missed.length, "planted bug")} went unnoticed. Each is a missing assertion, or a change that makes no real difference.`),
          missedTable(missed.slice(0, 6)), h("a", { href: "#mutants" }, missed.length > 6 ? `See all ${missed.length} in the code` : "See them in the code")),
        D.history.length > 1 && h("div", { class: "panel" }, h("h2", {}, "How the tests improved"), h("p", { class: "soft small" }, "Coverage: how much of the code the tests run. Mutation score: how many deliberately planted bugs they catch."), progressChart(), h("a", { href: "#iterations" }, "Compare versions")),
        D.requirements.length > 0 && h("div", { class: "panel" }, h("h2", {}, "Requirements"), h("p", { class: "soft small" }, `${linked} of ${D.requirements.length} have at least one test.`),
          h("ul", { class: "reqs" }, D.requirements.map((r) => h("li", {}, h("a", { href: `#requirements/${r.id}` }, h("b", { class: "id" }, r.id), h("span", {}, r.text), status(...REQ[r.status])))))))),
  ];
}

function requirements() {
  const V = { agrees: ["good", "Same as the code"], conflict: ["bad", "Differs, answered twice"], withdrawn: ["", "Withdrawn on a second look"], unresolved: ["warn", "Two different answers"], unusable: ["", "Could not be judged"] };
  const list = h("div", {});
  const bar = filterBar([["status", "Status", [["", "All"], ...[...new Set(D.requirements.map((r) => r.status))].map((s) => [s, REQ[s][1]])]], ["text", "Search"]], (f) => {
    const shown = D.requirements.filter((r) => (!f.status || r.status === f.status) && `${r.id} ${r.text}`.toLowerCase().includes(f.text.toLowerCase()));
    list.replaceChildren(...shown.map((r) => {
      const cases = D.cases.filter((c) => ids(c.requirement).includes(r.id));
      const checks = D.requirements_check.filter((c) => ids(c.example.requirement).includes(r.id));
      return h("details", { class: "item", id: `requirements/${r.id}`, style: "--grid:5.5rem 1fr auto", open: r.status !== "tested" },
        h("summary", {}, h("b", { class: "id" }, r.id), h("span", { class: "wide" }, r.text), status(...REQ[r.status])),
        h("div", {},
          r.limits.length > 0 && h("p", {}, "Limits named in the text: ", r.limits.map((l, i) => [i ? ", " : "", h("b", {}, l.value), D.requirements_check.length ? (l.on_limit ? " (checked exactly on it)" : " (never checked exactly on it)") : ""])),
          checks.length > 0 && table("Results worked out from the requirements, before the model saw the code", ["Call", "Required", "The code", "Verdict", "Working"],
            checks.map((c) => [h("code", {}, c.example.call), h("code", {}, `${c.example.outcome} ${c.example.expected}`), h("code", {}, c.actual), status(...V[c.verdict]), c.example.working])),
          cases.length ? table("Tests for this requirement", ["ID", "Case", "Technique", "Planted bugs caught", "Result"],
            cases.map((c) => [h("a", { href: `#tests/${c.test_name}` }, c.id), c.title, c.technique, mutation?.complete ? (byTest[c.test_name] || []).length : "-", status(...RESULT[c.result])]))
            : h("p", {}, "No test is linked to this requirement.")));
    }));
    return `${shown.length} of ${D.requirements.length}`;
  });
  bar.run();
  return [h("h2", {}, "Requirements and their evidence"), h("p", { class: "lead" }, "From each requirement to the results it demands, the tests that check it, and what they found.", D.check_summary && ` ${D.check_summary}.`), bar, list];
}

function defects() {
  return [h("h2", {}, plural(D.bugs.length, "defect")), h("p", { class: "lead" }, "Each defect keeps a test that asserts the correct behaviour. It is marked as an expected failure, so it turns red as soon as the code is fixed and the mark can go."),
    D.bugs.map((b) => h("article", { class: "panel defect stack" }, defectHead(b),
      b.evidence === "confirmed" ? [h("h3", {}, "Why this is believed"), h("ol", { class: "stack" },
        h("li", {}, "1. The result was worked out from the requirement alone, without seeing the code: ", h("em", {}, b.working || "no working recorded")),
        h("li", {}, "2. A second, separate conversation gave the same answer without being told that anything was wrong."),
        h("li", {}, "3. The test below fails on this code, and passes on a copy that returns the required result for this call.")),
        h("h3", {}, "Reproduce it"), h("p", { class: "soft small" }, `Save as a file next to the module's import root and run it with Python.`), codeBox(b.script)]
        : h("p", {}, D.mode === "check" ? "This failure is recorded in the tests as expected." : "Only the model that wrote the tests says so. No result worked out from the requirements alone supports it, so check it by hand first."),
      h("h3", {}, "Or run its test"), codeBox(b.command), sources[b.test_name] && h("details", {}, h("summary", { class: "plain" }, "Show the test"), codeBox(sources[b.test_name])),
      b.test_error && h("details", {}, h("summary", { class: "plain" }, "Show the test's error"), h("pre", { class: "wrap" }, b.test_error))))];
}

function tests() {
  const list = h("div", {}), uniq = (k) => [["", "All"], ...[...new Set(D.cases.map((c) => c[k]))].filter(Boolean).sort()];
  const only = (t) => (byTest[t] || []).filter((m) => m.killed_by.length === 1).length;
  const rows = D.cases.map((c) => ({ ...c, seconds: detailsOf(c.test_name).reduce((a, d) => a + d.seconds, 0), caught: (byTest[c.test_name] || []).length, only: only(c.test_name) }));
  const order = { plan: () => 0, caught: (a, b) => b.caught - a.caught, few: (a, b) => a.caught - b.caught, slow: (a, b) => b.seconds - a.seconds };
  const bar = filterBar([["text", "Search"], ["req", "Requirement", [["", "All"], ...D.requirements.map((r) => r.id)]], ["technique", "Technique", uniq("technique")], ["result", "Result", [["", "All"], ...[...new Set(D.cases.map((c) => c.result))].map((r) => [r, RESULT[r][1]])]],
    ["sort", "Order", [["plan", "As planned"], ["caught", "Most bugs caught"], ["few", "Fewest bugs caught"], ["slow", "Slowest"]]]], (f) => {
    const shown = rows.filter((c) => (!f.req || ids(c.requirement).includes(f.req)) && (!f.technique || c.technique === f.technique) && (!f.result || c.result === f.result)
      && `${c.id} ${c.title} ${c.test_name} ${c.steps}`.toLowerCase().includes(f.text.toLowerCase())).sort(order[f.sort]);
    list.replaceChildren(...shown.map((c) => h("details", { class: "item", id: `tests/${c.test_name}`, style: "--grid:4rem 1fr 9rem 10rem 9.5rem" },
      h("summary", {}, h("b", { class: "id" }, c.id), h("span", { class: "wide" }, c.title, " ", h("span", { class: "soft small" }, c.requirement)), h("span", { class: "soft small" }, c.technique === "not recorded" ? "" : c.technique),
        h("span", { class: "soft small" }, mutation?.complete ? `catches ${plural(c.caught, "bug")}` : ""), status(...RESULT[c.result])),
      h("div", {}, (c.steps || c.expected) && h("dl", { class: "facts" }, h("dt", {}, "Steps"), h("dd", {}, c.steps || "-"), h("dt", {}, "Expected"), h("dd", {}, c.expected || "-"), h("dt", {}, "Priority"), h("dd", {}, c.priority)),
        sources[c.test_name] && codeBox(sources[c.test_name]),
        detailsOf(c.test_name).length > 0 && table(null, ["Run", "Result", "Time", "Message"], detailsOf(c.test_name).map((d) => [h("code", {}, d.name), status(...RESULT[d.outcome]), time(d.seconds), d.message ? h("code", {}, d.message.split("\n")[0]) : "-"])),
        mutation?.complete && h("p", {}, c.caught ? `Catches ${plural(c.caught, "planted bug")}` + (c.only ? `, ${c.only} of them caught by no other test.` : ", all of them also caught by other tests.") : c.result === "passed" ? "Catches none of the planted bugs. Its assertions may be too loose, or it repeats what other tests prove." : "Catches no planted bug.")))));
    return `${shown.length} of ${rows.length}`;
  });
  bar.run();
  return [h("h2", {}, "Test cases"), h("p", { class: "lead" }, `${plural(D.cases.length, "test case")}. Open one for its steps, code and results.`), bar, list,
    h("details", {}, h("summary", { class: "plain" }, "Show the whole test file"), codeBox(D.test_code)),
    run && !run.ok && h("details", { open: true }, h("summary", { class: "plain" }, "Output of the last test run"), h("pre", { class: "wrap" }, run.output))];
}

function mutantCard(m) {
  return h("div", { class: "panel stack" }, h("div", { class: "row" }, h("b", {}, `Line ${m.line}`), status(...MUT[m.status])),
    h("div", { class: "ba" }, h("span", { class: "was" }, m.before), h("span", { class: "now" }, m.after)),
    h("p", { class: "small" }, m.status === "timeout" ? "The changed code never ended, so the tests did not pass." : caught(m) ? [mutation.complete ? "Caught by " : "First caught by ", m.killed_by.length ? m.killed_by.map((t) => h("a", { href: `#tests/${t}`, class: "line" }, t)) : "the test file failing to load"]
      : m.status === "survived" ? "All tests still pass with this bug in place. Either an assertion is missing, or the change makes no real difference." : "No test runs this line."));
}
const missed = mutation ? mutants.filter((m) => !caught(m)) : [];
const missedTable = (list) => table(null, ["Line", "Original", "Planted bug", "Why"], list.map((m) => [String(m.line), h("code", {}, m.before), h("code", {}, m.after), MUT[m.status][1]]));
function planted() {
  if (!mutation) return [h("h2", {}, "Planted bugs"), h("p", { class: "lead" }, D.mutation ? `Not measured, because the tests are unreliable: ${D.mutation.unstable}.` : "Not measured, because the tests did not pass.")];
  const picked = h("div", { class: "picked", "aria-live": "polite" }), missing = new Set(run.missing_lines), lines = D.source.split("\n");
  let current;
  const pick = (m, dot) => { current?.removeAttribute("aria-current"); (current = dot).setAttribute("aria-current", "true"); picked.replaceChildren(mutantCard(m)); };
  const dots = [], long = lines.length > 150; // long files show only the lines around the dots
  const rows = lines.map((text, i) => {
    const here = mutants.filter((m) => m.line === i + 1);
    return h("li", { class: missing.has(i + 1) ? "miss" : null }, h("span", {}, i + 1), h("span", { class: "marks" }, here.map((m) => {
      const dot = h("button", { type: "button", class: `dot ${m.status.replace("not covered", "nocover")}`, "aria-label": `Line ${m.line}: ${m.before} becomes ${m.after}. ${MUT[m.status][1]}`, "data-tip": `${m.before}\n→ ${m.after}\n${MUT[m.status][1]}`, onclick: () => pick(m, dot) });
      dots.push([m, dot]);
      return dot;
    })), h("span", {}, python(text)));
  });
  const code = h("ol", {}), src = h("div", { class: "src", tabindex: 0, role: "region", "aria-label": `Source code of ${D.target}` }, code);
  const fold = (all) => {
    if (!long || all) return code.replaceChildren(...rows);
    const near = new Set(dots.filter(([, dot]) => !dot.disabled).flatMap(([m]) => [-3, -2, -1, 0, 1, 2, 3].map((d) => m.line - 1 + d)));
    const out = [];
    for (let i = 0, from = 0; i < rows.length; i++) {
      if (near.has(i)) { out.push(rows[i]); continue; }
      if (!i || near.has(i - 1)) from = i;
      if (i + 1 < rows.length && !near.has(i + 1)) continue;
      const hidden = rows.slice(from, i + 1), item = h("li", { class: "fold" }, h("button", { type: "button", onclick: () => item.replaceWith(...hidden) }, `Show lines ${from + 1} to ${i + 1}`));
      out.push(item);
    }
    code.replaceChildren(...out);
  };
  const bar = filterBar([["status", "Show", [["", "All planted bugs"], ["caught", "Caught"], ["missed", "Missed"]]], ["operator", "Kind of bug", [["", "All"], ...[...new Set(mutants.map((m) => m.operator))].sort()]]], (f) => {
    let n = 0;
    for (const [m, dot] of dots) {
      const on = (!f.status || caught(m) === (f.status === "caught")) && (!f.operator || m.operator === f.operator);
      dot.classList.toggle("off", !on); dot.disabled = !on; n += on;
    }
    fold();
    return `${n} of ${dots.length}`;
  });
  long && missed.length ? bar.set("status", "missed") : bar.run();
  const first = dots.find(([m]) => !caught(m)) || dots.find(([m]) => m.operator === "comparison") || dots[0];
  if (first) pick(...first);
  return [h("h2", {}, `${mutation.killed} of ${mutation.total} planted bugs caught`),
    h("p", { class: "lead" }, "CaseForge changes the code in one small place at a time and runs the tests again. Good tests fail. Each dot is one such change; select it for details.",
      mutation.generated > mutation.total && ` ${mutation.total} of ${mutation.generated} possible changes were tried, spread evenly over the file.`),
    bar, h("div", { class: "legend" }, h("span", {}, h("i", { style: "background:var(--good);border-radius:50%" }), "Caught"), h("span", {}, h("i", { style: "border:3px solid var(--bad);border-radius:50%" }), "Missed"), missing.size > 0 && h("span", {}, h("i", { style: "background:var(--bad-wash)" }), "Line that no test runs")),
    h("div", { class: "split" }, h("div", { class: "stack" }, src, long && h("button", { type: "button", class: "act whole", onclick: () => fold(true) }, `Show all ${lines.length} lines`)), picked),
    missed.length > 0 && h("div", { class: "stack" }, h("h3", {}, "Missed"), missedTable(missed)),
    mutation.complete && Object.keys(byTest).length > 0 && matrix()];
}
function matrix() {
  const names = Object.keys(run.outcomes).sort((a, b) => (byTest[b] || []).length - (byTest[a] || []).length);
  const C = mutants.length > 50 ? 12 : 16, L = 330, W = L + mutants.length * C + 40, Hh = 26 + names.length * 20;
  const svg = h("svg", { width: W, height: Hh, viewBox: `0 0 ${W} ${Hh}`, style: "max-width:none", role: "img", "aria-label": "Which test catches which planted bug" });
  mutants.forEach((m, x) => { if (!x || mutants[x - 1].line !== m.line) svg.append(h("text", { x: L + x * C, y: 14 }, m.line)); if (!caught(m)) svg.append(h("rect", { x: L + x * C, y: 20, width: C - 2, height: names.length * 20, style: "fill:var(--bad-wash)" })); });
  names.forEach((t, y) => {
    const set = new Set(byTest[t] || []);
    svg.append(h("text", { x: L - 10, y: 35 + y * 20, "text-anchor": "end" }, t.replace(/^test_/, "").slice(0, 48)), h("line", { class: "grid", x1: L, x2: W - 40, y1: 40 + y * 20, y2: 40 + y * 20 }),
      h("text", { class: "strong", x: W - 32, y: 35 + y * 20 }, set.size));
    mutants.forEach((m, x) => set.has(m) && svg.append(h("rect", { x: L + x * C, y: 23 + y * 20, width: C - 2, height: 14, rx: 2, style: "fill:var(--s1)", "data-tip": `${t}\ncatches line ${m.line}: ${m.before} → ${m.after}` })));
  });
  return h("div", { class: "panel" }, h("h2", {}, "Which test catches what"), h("p", { class: "soft small" }, "One column per planted bug, labelled with its line. A row with few marks is a test that proves little; a column with one mark depends on a single test."),
    h("div", { class: "scroll", tabindex: 0, role: "region", "aria-label": "Table of tests and planted bugs" }, svg));
}

function diff(a, b) {
  a = a.split("\n"); b = b.split("\n");
  const T = Array.from({ length: a.length + 1 }, () => new Uint32Array(b.length + 1));
  for (let i = a.length - 1; i >= 0; i--) for (let j = b.length - 1; j >= 0; j--) T[i][j] = a[i] === b[j] ? T[i + 1][j + 1] + 1 : Math.max(T[i + 1][j], T[i][j + 1]);
  const out = []; let i = 0, j = 0;
  while (i < a.length || j < b.length) {
    if (i < a.length && j < b.length && a[i] === b[j]) out.push(["", a[i++], j++]);
    else if (j >= b.length || (i < a.length && T[i + 1][j] >= T[i][j + 1])) out.push(["del", a[i++]]);
    else out.push(["add", b[j++]]);
  }
  return out;
}
function iterations() {
  const H = D.history, out = h("div", { class: "stack" });
  const options = H.map((v, i) => [String(i), `Version ${i + 1} (${plural(v.tests, "test")}${v.failed ? `, ${v.failed} failed` : ""})`]);
  const change = (a, b) => (a == null || b == null || a === b ? null : h("span", { class: `delta ${b > a ? "up" : "down"}` }, ` ${b > a ? "+" : "−"}${Math.abs(b - a).toFixed(1).replace(/\.0$/, "")} points`));
  const bar = filterBar([["a", "Compare", options], ["b", "With", options]], (f) => {
    const a = H[+f.a], b = H[+f.b], A = Object.keys(a.outcomes), B = Object.keys(b.outcomes);
    const added = B.filter((t) => !A.includes(t)), removed = A.filter((t) => !B.includes(t)), now = a.survivors && b.survivors ? a.survivors.filter((s) => !b.survivors.includes(s)) : null;
    const lines = diff(a.code, b.code), keep = lines.map((l, i) => lines.slice(Math.max(0, i - 2), i + 3).some((x) => x[0]));
    out.replaceChildren(
      table(null, ["", `Version ${+f.a + 1}`, `Version ${+f.b + 1}`], [
        ["Tests", String(a.tests), [String(b.tests)]], ["Branch coverage", pct(a.coverage), [pct(b.coverage), change(a.coverage, b.coverage)]], ["Mutation score", pct(a.mutation), [pct(b.mutation), change(a.mutation, b.mutation)]],
      ], false),
      h("div", { class: "cols" }, h("div", { class: "panel stack" }, h("h3", {}, `${added.length} added, ${removed.length} removed`), h("ul", { class: "small" }, added.map((t) => h("li", {}, h("b", { class: "up" }, "+ "), h("code", {}, t))), removed.map((t) => h("li", {}, h("b", { class: "down" }, "− "), h("code", {}, t))))),
        h("div", { class: "panel stack" }, h("h3", {}, now ? `${plural(now.length, "planted bug")} caught that got through before` : "Planted bugs cannot be compared"), now ? h("ul", { class: "small" }, now.map((s) => h("li", {}, h("code", {}, s.replaceAll("`", ""))))) : h("p", { class: "soft small" }, "One of these versions had failing tests, so its mutation score was not measured."))),
      h("h3", {}, "Changes in the test file"),
      h("pre", { class: "diff", tabindex: 0 }, lines.some((l) => l[0]) ? lines.map(([k, t], i) => (keep[i] ? h("div", { class: k }, `${{ add: "+", del: "-" }[k] || " "} ${t}`) : i && !keep[i - 1] ? null : h("div", { class: "gap" }, "  ...")) ) : "No difference"));
    return "";
  });
  bar.set("b", String(H.length - 1));
  return [h("h2", {}, "How the tests changed"), h("p", { class: "lead" }, "Every version of the test file that was run, with what was measured at that moment."), h("div", { class: "panel" }, progressChart()), bar, out];
}

const KIND = { agent: "Model", tool: "Tool", gate: "Quality gate", check: "Check against the requirements" };
function log() {
  const list = h("ol", { class: "log" });
  const live = D.usage.filter((u) => u.input + u.cache_read + u.cache_write + u.output > 0);
  const bar = filterBar([["kind", "Show", [["", "Everything"], ["gate", "Quality gate"], ["tool", "Tool calls"], ["agent", "What the model said"], ["error", "Mistakes that were sent back"]]], ["text", "Search"]], (f) => {
    const wrong = (t) => t.kind === "tool" && t.detail.startsWith("Error");
    const shown = D.trace.filter((t) => (!f.kind || (f.kind === "error" ? wrong(t) : t.kind === f.kind)) && `${t.name} ${t.detail}`.toLowerCase().includes(f.text.toLowerCase()));
    list.replaceChildren(...[...new Set(shown.map((t) => t.turn))].map((n) => {
      const u = D.usage.find((x) => x.turn === n);
      return h("li", {}, h("div", {}, `Turn ${n}`, u && live.length > 0 && [h("br"), time(u.seconds), h("br"), `${u.output.toLocaleString("en")} tokens`]), h("div", {}, shown.filter((t) => t.turn === n).map((t) => {
        const [first, ...rest] = t.detail.split("\n"), ok = t.name === "passed";
        const head = [h("b", {}, t.kind === "tool" ? h("code", {}, t.name) : KIND[t.kind]), t.kind === "gate" ? ` ${t.name}. ` : " ", wrong(t) && status("warn", "sent back"), " ", h("span", { class: "soft" }, first)];
        return h("div", { class: `ev ${t.kind === "gate" ? "gate" : ""} ${ok ? "ok" : ""}` }, rest.length ? h("details", {}, h("summary", {}, head), h("pre", { class: "wrap" }, t.detail)) : h("div", {}, head));
      })));
    }));
    return `${shown.length} of ${D.trace.length} steps`;
  });
  bar.run();
  return [h("h2", {}, "What the agent did"), h("p", { class: "lead" }, `${plural(D.turns, "model call")}, ${plural(D.gate_checks, "gate check")}, ${time(D.seconds)} in total. The first conversation sees only the requirements, never the code.`),
    live.length > 0 ? usage(live) : h("p", { class: "panel small" }, D.mode === "scripted" ? "No tokens were used: the replies of the model are scripted in this demonstration." : "No token counts were recorded."), bar, list];
}
function usage(U) {
  const total = (k) => U.reduce((a, u) => a + u[k], 0), sum = total("input") + total("cache_read") + total("cache_write");
  const W = 720, B = 130, T = 12, L = 48, step = (W - L) / U.length, wide = Math.min(24, step - 2), max = Math.max(...U.map((u) => u.output));
  const svg = h("svg", { viewBox: `0 0 ${W} 156`, role: "img", "aria-label": "Tokens written by the model in each call" });
  svg.append(h("line", { class: "grid", x1: L, x2: W, y1: B, y2: B }), h("text", { x: L - 6, y: T + 5, "text-anchor": "end" }, max.toLocaleString("en")), h("line", { class: "grid", x1: L, x2: W, y1: T, y2: T }), h("text", { x: L - 6, y: B + 4, "text-anchor": "end" }, 0));
  U.forEach((u, i) => {
    const x = L + i * step + (step - wide) / 2, y = B - ((B - T) * u.output) / max, r = Math.min(4, B - y);
    svg.append(h("path", { d: `M${x} ${B}V${y + r}q0 ${-r} ${r} ${-r}h${wide - 2 * r}q${r} 0 ${r} ${r}V${B}z`, style: "fill:var(--s1)" }));
    if (U.length < 25 || i % 5 === 0) svg.append(h("text", { x: x + wide / 2, y: B + 18, "text-anchor": "middle" }, u.turn));
    svg.append(h("rect", { x: L + i * step, y: T, width: step, height: B - T, fill: "transparent", tabindex: 0, "data-tip": `Turn ${u.turn}, ${time(u.seconds)}\nWritten: ${u.output.toLocaleString("en")} tokens\nRead: ${(u.input + u.cache_read + u.cache_write).toLocaleString("en")} tokens${u.cache_read ? `, ${u.cache_read.toLocaleString("en")} from the cache` : ""}` }));
  });
  return h("div", { class: "panel" }, h("h2", {}, "Tokens written per model call"), h("p", { class: "soft small" }, `${total("output").toLocaleString("en")} written, ${sum.toLocaleString("en")} read${total("cache_read") ? ` (${Math.round((100 * total("cache_read")) / sum)}% from the prompt cache)` : ""}, ${time(U.reduce((a, u) => a + u.seconds, 0))} waiting for the model.`), svg,
    h("details", {}, h("summary", { class: "plain small" }, "Show as a table"), table(null, ["Turn", "Time", "Read", "From the cache", "Written", "Ended with"], U.map((u) => [String(u.turn), time(u.seconds), u.input + u.cache_read + u.cache_write, u.cache_read, u.output, u.stop || "-"]))));
}
function about() {
  const o = D.options, save = () => { const a = h("a", { href: URL.createObjectURL(new Blob([JSON.stringify(D, null, 1)], { type: "application/json" })), download: "run.json" }); a.click(); URL.revokeObjectURL(a.href); };
  return [h("h2", {}, "About this run"), h("dl", { class: "facts panel" }, [["Origin", $("origin").textContent], ["Model", D.model], ["Module", `${D.module} (${D.target})`], ["Test files", D.test_files.join(", ")], ["Finished", new Date(D.created).toLocaleString()], ["Duration", time(D.seconds)],
    ["Tokens", D.input_tokens + D.output_tokens ? `${D.input_tokens.toLocaleString("en")} read, ${D.output_tokens.toLocaleString("en")} written` : "none"], ["Targets", `${o.min_coverage}% branch coverage, ${o.min_mutation}% mutation score`], ["Side effects allowed", o.allow.join(", ") || "none"],
    ["Time for the tests", run ? time(run.seconds) : "-"], ["Time for planted bugs", D.mutation ? time(D.mutation.seconds) : "-"], ["Made with", `CaseForge ${D.caseforge}, Python ${D.python}, ${D.platform}`]].map(([k, v]) => [h("dt", {}, k), h("dd", {}, v)])),
    h("button", { class: "act", type: "button", onclick: save }, "Save the data as run.json"),
    h("div", { class: "panel stack" }, h("h2", {}, "How to read the measurements"), h("dl", { class: "stack" }, [
      ["Branch coverage", "The share of lines and decisions in the code that the tests run. It says nothing about whether the tests would notice a wrong result."],
      ["Mutation score", "The share of planted bugs that make at least one test fail. 100% does not mean that the code has no defects, only that these small changes would be noticed."],
      ["Missed bug", "Some changes make no real difference to what the code does. No test can catch those, so a score just below 100% can be the best possible."],
      ["Same result every time and in any order", "The tests are run again in a fresh copy, last test first. Tests that fail there would also fail on every planted bug and fake a perfect score."],
      ["Confirmed defect", "Two separate conversations worked out the same result from the requirements without seeing the code, and a test proves that the code differs. The model can still misread a requirement, so read the requirement before you change the code."]].map(([k, v]) => [h("dt", {}, h("b", {}, k)), h("dd", {}, v)])))];
}

/* ---------- navigation ---------- */
const VIEWS = [["overview", "Overview", overview], D.requirements.length && ["requirements", "Requirements", requirements, D.requirements.length], D.bugs.length && ["defects", "Defects", defects, D.bugs.length],
  D.cases.length && ["tests", "Test cases", tests, D.cases.length], D.mutation && ["mutants", "Planted bugs", planted, mutation ? `${mutation.killed}/${mutation.total}` : ""], D.history.length > 1 && ["iterations", "Iterations", iterations, D.history.length],
  D.trace.length && ["log", "Agent log", log, D.turns], ["about", "About this run", about]].filter(Boolean);
document.body.classList.add(D.mode);
$("brand").append("CaseForge", h("span", {}, D.module));
const built = {};
function build([id, , make]) {
  if (!built[id]) $("main").append((built[id] = h("section", { id: `view-${id}`, hidden: true }, make().flat(9).filter(Boolean))));
}
function go(first) {
  const [id, ...rest] = decodeURIComponent(location.hash.slice(1)).split("/"), view = VIEWS.find((v) => v[0] === id) || VIEWS[0];
  build(view);
  for (const [k, el] of Object.entries(built)) el.hidden = k !== view[0];
  for (const a of $("nav").children) a.toggleAttribute("aria-current", a.hash === `#${view[0]}`), a.hash === `#${view[0]}` && a.setAttribute("aria-current", "page");
  tip.hidden = true;
  const item = rest.length && document.getElementById(`${view[0]}/${rest.join("/")}`);
  if (item) { item.open = true; item.scrollIntoView({ block: "start" }); item.querySelector("summary").focus({ preventScroll: true }); }
  else if (first !== true) { scrollTo(0, 0); $("main").focus({ preventScroll: true }); }
  $("nav").querySelector("[aria-current]").scrollIntoView({ block: "nearest", inline: "center" });
}
$("nav").append(...VIEWS.map(([id, name, , n]) => h("a", { href: `#${id}` }, name, n != null && h("small", {}, n))));
addEventListener("hashchange", go);
addEventListener("beforeprint", () => VIEWS.forEach(build));
go(true);
