// The scenes. Every figure comes from ../recordings; every moment is placed relative to the narration (L).
import { box, clamp, ease, go, h, icon, lines, logo, mix, path, python, show, svg } from "./lib.js";

const card = (x, y, w, ht, title, ...body) => h("div", { class: "card", css: box(x, y, w, ht) }, title && h("header", { html: title }), ...body);
/** A moment inside a narrated line: 0 is its first word, 1 its last. */
const at = (l, part) => l.start + (l.end - l.start) * part;
const money = (cents) => `$${(cents / 100).toFixed(2)}`;
const strip = (s) => s.replace(/\x1b\[[0-9;]*m/g, "");
const REQ3 = "Orders with a subtotal of $100.00 or more get a 10% discount.";

function problem(root, { L, D, short, sound }) {
  const T = short
    ? { code: 0.3, test: at(L[0], 0.35), run: at(L[0], 0.55), agree: at(L[0], 0.62), req: at(L[0], 0.76) }
    : { code: 0.4, test: at(L[0], 0.45), run: L[1].start, agree: at(L[1], 0.55), req: at(L[2], 0.62) };
  const code = lines(D.run.source.split("\n").slice(13, 15).join("\n").replace(/^ {4}/gm, ""));
  const left = card(120, 170, 780, 330, "<b>pricing.py</b>", h("div", { class: "code", css: "padding-top:62px;font-size:35px" }, code));
  const test = "def test_discount():\n    assert order_total(\n        [(10000, 1)]\n    ) == 10000";
  const typed = h("div", { class: "code" });
  const result = h("div", { class: "abs mono", css: "left:0;right:0;bottom:0;height:70px;padding:0 28px;display:flex;align-items:center;gap:16px;background:#123528;font-size:26px" }, icon(true), strip(D.agrees.events.map((e) => e[1]).join("")).trim().split("\n").at(-1));
  const right = card(1020, 170, 780, 330, "<b>test_discount.py</b>&ensp;written from the code", typed, result);
  const s = svg(5), arrow = path(s, "M915 335H1000M982 317L1002 335L982 353", "var(--blue)");
  const req = card(120, 600, 1680, 250, "<b>REQ-3</b>&ensp;what it should do", h("div", { css: "font:600 46px Inter;padding:48px 40px", html: REQ3.replace("$100.00 or more", '<span class="mark" id="more">$100.00 or more</span>') }));
  const not = h("div", { class: "abs", css: "left:120px;top:890px;font:600 32px Inter" }, h("span", { class: "bad", html: `At exactly $100.00 the code charges ${money(D.values[1][1])}. The requirement demands $90.00. The test passes anyway.` }));
  root.append(left, right, s, req, not, h("div", { class: "tag" }, "Example. The code is the sample that comes with CaseForge, and the test really passes on it."));
  sound("tick", T.run + 0.1); sound("low", T.agree); sound("whoosh", T.req, 0.6);
  const gt = [...left.querySelectorAll(".code div")][0]; gt.innerHTML = gt.innerHTML.replace("&gt;", '<span class="mark gt">&gt;</span>');
  return (t) => {
    show(left, t, T.code); show(right, t, T.test - 0.3); arrow.draw(go(t, T.test - 0.5));
    const low = 170 * (1 - go(t, T.req - 0.5, 0.8, ease)); // centred until the requirement needs the room
    left.style.translate = right.style.translate = s.style.translate = `0 ${low}px`;
    typed.innerHTML = python(test.slice(0, Math.round(test.length * clamp((t - T.test) / (short ? 1 : 2)))));
    show(result, t, T.run, { y: 40 }); show(req, t, T.req); show(not, t, T.req + (short ? 0.7 : 1.2));
    const wrong = go(t, T.agree);
    gt.querySelector(".gt").style.background = `rgba(255,107,107,${0.45 * wrong})`;
    left.style.borderColor = right.style.borderColor = wrong > 0 ? `color-mix(in srgb, var(--bad) ${wrong * 80}%, var(--line))` : "";
    req.querySelector("#more").style.background = `rgba(62,207,142,${0.35 * go(t, T.req + 0.7)})`;
  };
}

function brand(size = 150) {
  const mark = h("div", { html: logo(size), css: "display:grid" });
  const name = h("div", { css: `font:750 ${size * 0.86}px/1 Inter;letter-spacing:-.04em` }, "CaseForge");
  const all = h("div", { class: "abs", css: "left:0;right:0;display:flex;justify-content:center;align-items:center;gap:44px" }, mark, name);
  const frame = mark.querySelector(".frame"), check = mark.querySelector(".check");
  return { all, draw(t, from) {
    for (const [p, start, len] of [[frame, from, 0.9], [check, from + 0.6, 0.5]]) {
      const n = p.getTotalLength(); p.style.strokeDasharray = `${n} ${n}`; p.style.strokeDashoffset = n * (1 - go(t, start, len, ease)); p.style.opacity = t > start ? 1 : 0;
    }
    show(name, t, from + 0.35, { x: -40, y: 0 });
  } };
}

function title(root, { L, sound }) {
  const b = brand(); b.all.style.top = "330px";
  const line = h("div", { class: "abs soft", css: "left:0;right:0;top:530px;text-align:center;font:500 42px Inter" }, "Tests that prove themselves");
  const dots = Array.from({ length: 28 }, () => h("i", { class: "dot", css: "width:30px;height:30px" }));
  const row = h("div", { class: "abs", css: "left:0;right:0;top:690px;display:flex;justify-content:center;gap:20px" }, dots);
  root.append(b.all, line, row);
  const T = at(L[0], 0.62);
  sound("rise", 0); sound("chime", at(L[0], 0.95), 0.7);
  return (t) => {
    b.draw(t, 0.15); show(line, t, at(L[0], 0.2)); show(row, t, T - 1);
    dots.forEach((d, i) => { const p = go(t, T + i * 0.07, 0.25); d.style.background = `rgba(62,207,142,${p})`; d.style.borderColor = p > 0 ? "var(--good)" : "var(--bad)"; d.style.transform = `scale(${1 + 0.5 * Math.sin(Math.PI * p)})`; });
  };
}

function blind(root, { L, D, short, sound }) {
  const T = short
    ? { hide: 0.3, rows: at(L[0], 0.32), code: at(L[0], 0.86), again: Infinity }
    : { hide: 0.5, rows: at(L[1], 0.05), code: at(L[2], 0.05), again: at(L[2], 0.42) };
  const reqs = D.run.requirements.map((r) => h("div", { css: "padding:13px 26px;font:500 23px/1.35 Inter;border-bottom:1.5px solid var(--line)", html: `<span class="mono blue" style="font-weight:600">${r.id}</span>&ensp;${r.text.replace("$100.00 or more", '<span class="mark lim">$100.00 or more</span>')}` }));
  const left = card(72, 110, 560, 590, "<b>Requirements</b>&ensp;the model reads this", reqs);
  const src = card(72, 740, 560, 210, "<b>pricing.py</b>", h("div", { class: "code", css: "font-size:20px;filter:blur(5px)" }, lines(D.run.source.split("\n").slice(7, 13).join("\n"))));
  const shut = h("div", { class: "abs", css: "inset:58px 0 0;display:grid;place-items:center;background:repeating-linear-gradient(135deg,#1b2740 0 22px,#22304c 22px 44px);font:650 32px Inter" }, "Hidden from the model");
  src.append(shut);
  const cols = "grid-template-columns:1fr 170px 170px 60px;";
  const checks = D.run.requirements_check;
  const rows = checks.map((c) => {
    const r = h("div", { class: "row mono", css: `${cols}height:74px;font-size:23px` }, h("span", {}, c.example.call), h("b", {}, c.example.expected), h("span", {}, c.actual.replace(/^(returns|raises) /, "").split("(")[0].split(":")[0]), h("span", {}, icon(c.verdict === "agrees")));
    return r;
  });
  const table = card(720, 130, 1128, 58 + 62 + 74 * rows.length + 4, "<b>Expected results</b>&ensp;worked out before the model saw the code",
    h("div", { class: "row soft", css: `${cols}height:62px;font:500 22px Inter` }, h("span", {}, "Call (amounts in cents)"), h("span", {}, "Required"), h("span", {}, "The code"), ""), rows);
  const s = svg(4), links = [path(s, "M640 410H706M692 396L708 410L692 424", "var(--blue)")];
  const second = h("div", { class: "chip abs", css: "left:720px;top:968px;border-color:var(--orange);font-size:26px" }, h("b", { class: "orange" }, "Asked again, from zero:"), `${checks.find((c) => c.verdict === "conflict").example.expected}. Two separate answers agree, and the code differs.`);
  const sig = D.run.source.split("\n").slice(5, 7).join("\n").replace("coupon: str", "\n                coupon: str");
  const seen = card(760, 330, 1060, 330, "<b>All it gets about the code</b>&ensp;name, arguments, description", h("div", { class: "code", css: "font-size:23px;padding-top:48px", html: python(sig) }));
  if (!short) root.append(seen);
  root.append(left, src, table, s, second);
  const step = Math.min(0.42, (T.code - T.rows - 0.6) / rows.length);
  rows.forEach((_, i) => sound("tick", T.rows + i * step, 0.35));
  const bad = checks.findIndex((c) => c.verdict === "conflict");
  sound("whoosh", T.hide + 0.5, 0.5); sound("low", T.code + (short ? 0.1 : 0.25) + bad * (short ? 0.05 : 0.16) + 0.2, 0.8);
  if (!short) sound("chime", T.again + 2.6, 0.5);
  return (t) => {
    show(left, t, short ? 0 : 0.2, { x: -30, y: 0 }); show(src, t, T.hide, { x: -30, y: 0 });
    show(seen, t, at(L[0], 0.4), { end: T.rows - 0.9 });
    const lift = go(t, T.code - 0.35, 0.7, ease);
    shut.style.transform = `translateY(${(1 - go(t, T.hide + 0.5, 0.6, ease)) * -110 + lift * 110}%)`;
    src.querySelector(".code").style.filter = `blur(${5 * (1 - lift)}px)`;
    show(table, t, T.rows - 0.7); links[0].draw(go(t, T.rows - 0.4));
    left.querySelector(".lim").style.background = `rgba(90,165,255,${0.45 * go(t, T.rows + bad * step)})`;
    rows.forEach((r, i) => {
      const [call, want, got, mark] = r.children, c = T.code + (short ? 0.05 : 0.2) + i * (short ? 0.05 : 0.16);
      show(call, t, T.rows + i * step, { y: 0, x: -16 }); show(want, t, T.rows + i * step + 0.2, { y: 0 });
      show(got, t, c, { y: 0 }); show(mark, t, c + 0.1, { y: 0, scale: 0.4 });
      if (i === bad) r.style.background = `rgba(255,107,107,${0.2 * go(t, c + 0.2)})`;
    });
    show(second, t, T.again);
  };
}

function loop(root, { L, sound }) {
  const c = [830, 520], R = 330;
  const names = [["Plan", "plan_test_cases"], ["Write", "write_tests, edit_tests"], ["Run", "run_test_suite"], ["Plant bugs", "run_mutation_test"]];
  const times = [at(L[0], 0.36), at(L[0], 0.52), at(L[0], 0.63), at(L[0], 0.75)];
  const spots = [[c[0], c[1] - R], [c[0] + R + 60, c[1]], [c[0], c[1] + R], [c[0] - R - 60, c[1]]];
  const nodes = names.map(([n, tool], i) => h("div", { class: "node", css: box(spots[i][0] - 170, spots[i][1] - 62, 340, 124) }, h("div", {}, n, h("div", { class: "mono soft", css: "font-size:19px;font-weight:500;margin-top:6px" }, tool))));
  const s = svg(6), ring = path(s, `M${c[0]} ${c[1] - R}A${R + 60} ${R} 0 1 1 ${c[0] - 0.1} ${c[1] - R}`, "var(--line)");
  const lit = path(s, `M${c[0]} ${c[1] - R}A${R + 60} ${R} 0 1 1 ${c[0] - 0.1} ${c[1] - R}`, "var(--blue)");
  const agent = h("div", { class: "abs", css: box(c[0] - 150, c[1] - 80, 300, 160, "display:grid;place-items:center;text-align:center;font:650 38px/1.25 Inter") }, h("div", {}, "The agent", h("div", { class: "soft", css: "font:500 24px Inter" }, "decides the next step")));
  const packet = h("i", { class: "abs", css: "width:34px;height:34px;margin:-17px;border-radius:50%;background:var(--blue);box-shadow:0 0 34px var(--blue)" });
  const out = path(s, `M${c[0] + R + 240} ${c[1]}H1440M1420 ${c[1] - 20}L1442 ${c[1]}L1420 ${c[1] + 20}`, "var(--good)");
  const gate = h("div", { class: "node", css: box(1460, c[1] - 110, 340, 220, "border-color:var(--good)") }, h("div", {}, h("div", { html: logo(64), css: "display:grid;justify-content:center;margin-bottom:14px" }), "Quality gate"));
  const n = L.length > 1 ? L[1].start : L[0].end;
  root.append(s, nodes[0], nodes[1], nodes[2], nodes[3], agent, packet, gate);
  times.forEach((x) => sound("tick", x, 0.7)); sound("whoosh", at(L[1], 0.55), 0.6);
  return (t) => {
    show(agent, t, 0.3); ring.draw(go(t, 0.5, 1.2, ease)); nodes.forEach((e, i) => show(e, t, 0.6 + i * 0.12));
    // the packet reaches each node when the narration names it, then keeps going round
    let a = 0;
    if (t < times[3]) { for (let i = 0; i < 3; i++) if (t > times[i]) a = i + go(t, times[i], times[i + 1] - times[i], ease); } else a = 3 + (t - times[3]) / 1.15;
    a = Math.min(a, 9);
    const w = (a / 4) * 2 * Math.PI;
    packet.style.left = `${c[0] + (R + 60) * Math.sin(w)}px`; packet.style.top = `${c[1] - R * Math.cos(w)}px`;
    packet.style.opacity = go(t, times[0] - 0.3) * (1 - go(t, at(L[1], 0.75)));
    lit.draw(Math.min(1, a / 4)); lit.style.opacity = a > 0 ? 0.8 : 0;
    nodes.forEach((e, i) => { const d = Math.abs(((a - i + 2) % 4) - 2), p = t > times[0] - 0.1 ? clamp(1 - d * 2.2) : 0; e.style.borderColor = p > 0 ? `color-mix(in srgb,var(--blue) ${p * 100}%,var(--line))` : ""; e.style.background = `color-mix(in srgb,var(--blue) ${p * 28}%,var(--card2))`; });
    out.draw(go(t, at(L[1], 0.55), 0.6)); show(gate, t, at(L[1], 0.6), { x: 30, y: 0 });
  };
}

function screen(rows, size = 25) {
  const body = h("div", { class: "mono", css: `position:absolute;left:34px;right:34px;top:84px;bottom:20px;overflow:hidden;font-size:${size}px;line-height:1.62;white-space:pre` });
  const inner = h("div"); body.append(inner);
  const els = rows.map(([, text]) => {
    const kind = /^\[ ?\d+\] (gate|agent|check|tool)/.exec(text)?.[1], bad = /rejected|ok=False/.test(text), good = /gate {2}passed|^PASSED|^ {2}ok/.test(text);
    const e = h("div", { css: `border-radius:6px;margin:0 -10px;padding:0 10px;color:${bad ? "var(--bad)" : good ? "var(--good)" : kind === "tool" ? "#c8d3e6" : "var(--ink)"}` }, text || " ");
    inner.append(e); return e;
  });
  return { body, inner, els };
}
const events = (cast) => { // whole lines, each with the second at which it was complete
  const rows = []; let text = "";
  for (const [time, piece] of cast.events) for (const ch of strip(piece)) if (ch === "\n") { rows.push([time, text]); text = ""; } else text += ch;
  return rows;
};

function terminal(root, { L, D, sound }) {
  const all = events(D.demo), stop = all.findIndex(([, x]) => x.includes("rejected"));
  const rows = all.slice(0, stop + 1), run = screen(rows, 31), cmd = `$ ${D.demo.command}`;
  const typed = h("div", { class: "mono", css: "position:absolute;left:34px;top:88px;font:600 34px var(--mono)" });
  run.body.style.top = "156px"; run.body.style.lineHeight = "1.95";
  const win = card(110, 90, 1700, 820, "<b>Terminal</b>", typed, run.body);
  const note = h("div", { class: "tag" }, "Recorded run of the scripted demo. Shown slower than it ran.");
  const facts = h("div", { class: "abs", css: "left:144px;top:800px;display:flex;gap:22px" }, h("div", { class: "chip" }, icon(true), "3 of 3 tests pass"), h("div", { class: "chip" }, icon(false), "Gate: rejected"));
  root.append(win, note, facts);
  const no = at(L[1], 0.8), first = 2.2, times = rows.map((_, i) => i === stop ? no : mix(first, L[1].start - 0.6, i / (stop - 1)));
  times.forEach((x, i) => sound(i === stop ? "low" : "tick", x, i === stop ? 1 : 0.3)); for (let i = 0; i < 7; i++) sound("key", 0.8 + i * 0.13, 0.5);
  const passed = rows.findIndex(([, x]) => x.includes("coverage=84.0%"));
  return (t) => {
    show(win, t, 0.1);
    typed.textContent = cmd.slice(0, 2 + Math.round((cmd.length - 2) * clamp((t - 0.7) / 0.95))) + (t < first && t % 0.8 < 0.45 ? "▏" : "");
    run.els.forEach((e, i) => { e.style.opacity = t >= times[i] ? 1 : 0; });
    const z = go(t, L[1].start - 0.2, 1.1, ease);
    win.style.transformOrigin = "0 62%"; if (z > 0) win.style.transform = `scale(${1 + 0.16 * z})`;
    run.els[passed].style.background = `rgba(62,207,142,${0.22 * go(t, L[1].start + 0.3)})`;
    run.els[stop].style.background = `rgba(255,107,107,${0.25 * go(t, no)})`;
    show(facts.children[0], t, at(L[1], 0.35)); show(facts.children[1], t, no + 0.15);
  };
}

/** The source with one dot per planted bug on its line. */
function planted(source, mutants, x, y, w, size = 23) {
  const ls = lines(source), c = card(x, y, w, 58 + ls.length * size * 1.5 + 30, "<b>pricing.py</b>&ensp;one dot for each planted bug");
  const dots = [];
  ls.forEach((l, i) => {
    const d = mutants.map((m, k) => [m, k]).filter(([m]) => m.line === i + 1).map(([, k]) => (dots[k] = h("i", { class: "dot", css: "width:17px;height:17px;border-width:3px" })));
    l.style.margin = 0;
    c.append(h("div", { css: `display:grid;grid-template-columns:130px 1fr;align-items:center;height:${size * 1.5}px;padding:0 14px 0 24px;${i ? "" : "margin-top:14px"}` }, h("span", { css: "display:flex;gap:6px" }, d), h("div", { class: "mono", css: `font-size:${size}px;white-space:pre` }, l)));
  });
  return { c, ls, dots };
}
const paint = (dot, caught, p) => { dot.style.background = caught ? `rgba(62,207,142,${p})` : "transparent"; dot.style.borderColor = p > 0 ? `var(--${caught ? "good" : "bad"})` : ""; dot.style.transform = `scale(${1 + 0.6 * Math.sin(Math.PI * clamp(p))})`; };
const meter = (label, colour) => {
  const value = h("b", { css: "font:700 64px/1 Inter;font-variant-numeric:tabular-nums;letter-spacing:-.02em" }), bar = h("div", { css: `height:100%;border-radius:0 5px 5px 0;background:${colour}` });
  const e = h("div", { css: "display:grid;gap:14px" }, h("div", { css: "display:flex;justify-content:space-between;align-items:end" }, h("span", { css: "font:500 29px Inter" }, label), value), h("div", { css: "height:22px;background:var(--card2);border-radius:5px;overflow:hidden" }, bar));
  return { e, set(percent, text) { bar.style.width = `${percent}%`; value.textContent = text; } };
};

function mutation(root, { L, D, short, sound }) {
  const M = D.first, names = D.run.history[0].outcomes, tests = Object.keys(names);
  const caught = (m) => ["killed", "timeout"].includes(m.status);
  const total = M.filter(caught).length;
  const T = short
    ? { one: at(L[0], 0.42), run1: at(L[0], 0.62), two: Infinity, run2: Infinity, all: L[1].start - 0.2 }
    : { one: at(L[0], 0.35), run1: L[1].start - 0.2, two: at(L[1], 0.38), run2: at(L[1], 0.55), all: L[2].start - 0.3 };
  const src = planted(D.run.source, M, 72, 80, 960);
  const picks = [M.findIndex((m) => m.before === "price * quantity"), M.findIndex((m) => m.before === "quantity > 99")];
  const panel = picks.map((k) => {
    const m = M[k];
    const list = tests.map((n) => h("div", { css: "display:flex;gap:18px;align-items:center;font:500 24px var(--mono);height:58px" }, icon(!m.killed_by.includes(n), 32), n));
    const verdict = h("div", { css: "margin-top:20px;padding:20px 24px;border-radius:12px;font:650 32px Inter;background:" + (caught(m) ? "#123528" : "#3b1c24") }, caught(m) ? "Tests fail: this bug is caught" : "All green: nobody would notice");
    const e = card(1090, 80, 758, 640, `<b>Planted bug in line ${m.line}</b>`, h("div", { css: "padding:26px 30px" },
      h("div", { class: "mono", css: "font-size:29px;padding:14px 20px;background:var(--card2);border-radius:10px" }, m.before),
      h("div", { class: "mono", css: "font-size:29px;padding:14px 20px;margin-top:12px;background:#4a3015;border-radius:10px;color:#ffd0a8" }, m.after),
      h("div", { class: "soft", css: "font-size:24px;margin:24px 0 8px" }, "The three tests, run again"), list, verdict));
    return { e, list, verdict, k, line: src.ls[m.line - 1], html: src.ls[m.line - 1].innerHTML, m };
  });
  const cov = meter("Code that the tests run", "var(--blue)"), mut = meter("Planted bugs caught", "var(--orange)");
  const score = card(1090, 80, 758, 640, "<b>First version</b>&ensp;3 tests, all passing", h("div", { css: "padding:50px 40px;display:grid;gap:64px" }, cov.e, mut.e, h("div", { class: "bad last", css: "font:650 40px/1.3 Inter" }, `${M.length - total} bugs would slip through`)));
  root.append(src.c, panel[0].e, panel[1].e, score, h("div", { class: "tag" }, "Measured on the first version of the tests in the recorded run."));
  if (short) panel[1].e.remove();
  sound("click", T.one, 0.8); sound("tick", T.run1 + 0.7); if (!short) { sound("click", T.two, 0.8); sound("low", T.run2 + 0.7); }
  M.forEach((m, i) => sound("tick", T.all + 0.3 + i * 0.055, 0.25)); sound("low", at(L.at(-1), 0.95));
  const change = (html, m) => m.before === "price * quantity" ? html.replace("*", '<span class="mark" style="background:#a8561f">+</span>') : html.replace(/&gt;(?= *<span class="n">99)/, '<span class="mark" style="background:#a8561f">&gt;=</span>');
  return (t) => {
    show(src.c, t, 0.1, { x: -30, y: 0 });
    panel.forEach((p, i) => {
      const from = i ? T.two : T.one, to = i ? T.all : Math.min(T.two, T.all), run = i ? T.run2 : T.run1, on = t >= from && t < to;
      show(p.e, t, from, { x: 30, y: 0, end: to - 0.25, seconds: 0.45 });
      p.line.innerHTML = on ? change(p.html, p.m) : p.html; p.line.style.background = on ? "rgba(255,138,76,.16)" : "";
      p.list.forEach((e, j) => show(e, t, run + j * 0.2, { y: 0, x: -14 })); show(p.verdict, t, run + 0.7);
    });
    src.dots.forEach((d, k) => { const early = panel.find((p) => p.k === k && (!short || k === picks[0])), from = early ? (k === picks[0] ? T.run1 : T.run2) + 0.7 : T.all + 0.3 + k * 0.055; paint(d, caught(M[k]), go(t, Math.min(from, T.all + 0.3 + k * 0.055), 0.3)); });
    show(score, t, T.all + 0.1, { x: 30, y: 0 });
    const a = go(t, short ? T.all + 0.2 : at(L.at(-1), 0.12), 0.9), b = go(t, short ? T.all + 0.9 : at(L.at(-1), 0.5), 1.2);
    cov.set(D.run.history[0].coverage * a, `${Math.round(D.run.history[0].coverage * a)}%`);
    mut.set((100 * total / M.length) * b, `${Math.round(total * b)} of ${M.length}`);
    show(score.querySelector(".last"), t, at(L.at(-1), 0.92));
  };
}

function improve(root, { L, D, short, sound }) {
  const v1 = D.run.history[0], v3 = D.run.history.at(-1), M = D.first;
  const code = lines(v3.code), LH = 36, view = h("div", { class: "code", css: `font-size:22px;line-height:${LH}px;padding:16px 28px` }, code);
  const c = card(72, 80, 1000, 840, "<b>test_pricing_caseforge.py</b>&ensp;final version", h("div", { css: "height:780px;overflow:hidden" }, view));
  const find = (s) => code.findIndex((l) => l.textContent.includes(s));
  const T = short ? null : [at(L[0], 0.42), at(L[0], 0.67), at(L[0], 0.83)];
  const marks = short ? [[0.7, find("def test_discount_applies_at_exactly"), 1, 2]] : [[T[0], find("def test_quantity_outside"), 1, 3], [T[1], find("def test_unknown_coupon"), 0, 3], [T[2], find("def test_free_shipping"), 1, 2]];
  const cov = meter("Code that the tests run", "var(--blue)"), mut = meter("Planted bugs caught", "var(--orange)"), num = meter("Tests", "var(--soft)");
  const dots = M.map(() => h("i", { class: "dot", css: "width:34px;height:34px;border-width:4px" }));
  const right = card(1130, 80, 718, 840, "<b>First version</b>&ensp;to&ensp;<b>final version</b>", h("div", { css: "padding:40px;display:grid;gap:46px" }, num.e, cov.e, mut.e, h("div", { css: "display:grid;grid-template-columns:repeat(14,34px);gap:12px;justify-content:space-between" }, dots)));
  root.append(c, right, h("div", { class: "tag" }, "Tests and figures from the recorded run. The model's replies in it are scripted."));
  const up = short ? 0.5 : L[1].start; marks.forEach((m) => sound("click", m[0], 0.7)); sound("rise", up); sound("chime", short ? at(L[0], 0.5) : at(L[1], 0.95));
  const max = code.length * LH + 32 - 780;
  return (t) => {
    show(c, t, 0.1, { x: -30, y: 0 }); show(right, t, 0.25, { x: 30, y: 0 });
    let y = 0; for (const [when, line] of marks) y = mix(y, clamp(line * LH - 300, 0, max), go(t, when - 0.7, 0.8, ease));
    view.style.transform = `translateY(${-y}px)`;
    code.forEach((e) => { e.style.background = ""; });
    for (const [when, line, before, after] of marks) for (let i = line - before; i < line + after; i++) code[i].style.background = `rgba(90,165,255,${0.24 * go(t, when)})`;
    const p = go(t, up, 1.6, ease), k = mix(v1.killed, v3.killed, p);
    num.set(mix(v1.tests, v3.tests, p) * 10, String(Math.round(mix(v1.tests, v3.tests, p))));
    cov.set(mix(v1.coverage, v3.coverage, p), `${Math.round(mix(v1.coverage, v3.coverage, p))}%`); mut.set(100 * k / M.length, `${Math.round(k)} of ${M.length}`);
    let late = 0;
    dots.forEach((d, i) => { const ok = M[i].status === "killed", q = ok ? 1 : go(t, up + 0.2 + late++ * 0.11, 0.3); d.style.background = `rgba(62,207,142,${ok ? 1 : q})`; d.style.borderColor = q > 0 ? "var(--good)" : "var(--bad)"; d.style.transform = `scale(${ok ? 1 : 1 + 0.5 * Math.sin(Math.PI * q)})`; });
  };
}

function defect(root, { L, D, sound }) {
  const H = D.run.history[1], bug = D.run.bugs[0], names = Object.keys(H.outcomes);
  const T = { req: L[1].start, code: at(L[1], 0.33), point: at(L[1], 0.6), proof: L[2].start, copy: at(L[2], 0.5), done: at(L[2], 0.97) };
  // part 1: the run in which one test failed
  const list = card(460, 150, 1000, 760, `<b>Second version</b>&ensp;${H.tests} tests, ${H.failed} fails`, names.map((n) => h("div", { class: "row mono", css: "grid-template-columns:60px 1fr;height:70px;font-size:26px" }, icon(H.outcomes[n] === "passed"), n)));
  const failing = list.children[1 + names.findIndex((n) => H.outcomes[n] !== "passed")];
  // part 2: the limit
  const two = h("div", { class: "abs", css: "inset:0" });
  const req = card(120, 110, 1680, 150, "", h("div", { css: "padding:34px 40px;font:600 42px Inter", html: `<span class="mono blue">REQ-3</span>&ensp;Orders with a subtotal of <span class="mark" style="background:#1d5b42">$100.00 or more</span> get a 10% discount.` }));
  const src = card(120, 290, 1680, 130, "", h("div", { class: "mono", css: "padding:32px 40px;font-size:42px", html: `<span class="k">if</span> subtotal <span class="mark" style="background:#8c2f3a">&gt;</span> <span class="n">10_000</span>:&ensp;<span class="c"># cents, so more than $100.00</span>` }));
  const s = svg(6), axis = path(s, "M260 760H1660", "var(--line)");
  const pts = D.values.map(([n, got], i) => {
    const x = 460 + i * 500, want = n >= 10000 ? n - Math.floor(n / 10) : n, ok = want === got;
    return { ok, dot: h("i", { class: "abs", css: `left:${x - 22}px;top:738px;width:44px;height:44px;border-radius:50%;background:var(--${ok ? "good" : "bad"})` }),
      label: h("div", { class: "abs", css: `left:${x - 220}px;top:530px;width:440px;text-align:center;font:500 28px/1.6 Inter` }, h("b", { css: "font-size:44px" }, money(n)), h("div", { class: "soft" }, `required: ${money(want)}`), h("div", { class: ok ? "good" : "bad", css: "font-weight:650" }, `the code: ${money(got)}`)) };
  });
  const halo = h("i", { class: "abs", css: "left:910px;top:710px;width:100px;height:100px;border-radius:50%;border:5px solid var(--bad)" });
  two.append(req, src, s, ...pts.flatMap((p) => [p.dot, p.label]), halo);
  // part 3: the proof
  const three = h("div", { class: "abs", css: "inset:0" });
  const test = card(360, 90, 1200, 210, `<b>${bug.test_name}</b>`, h("div", { class: "code", css: "font-size:34px;padding-top:44px", html: python("assert order_total([(10000, 1)]) == 9000") }));
  const side = (x, head, value, ok) => card(x, 440, 760, 330, `<b>${head}</b>`, h("div", { css: "padding:44px 40px;display:grid;gap:30px" }, h("div", { class: "mono", css: "font-size:36px" }, `returns ${value}`), h("div", { css: "display:flex;gap:20px;align-items:center;font:650 38px Inter" }, icon(ok, 48), ok ? "The test passes" : "The test fails")));
  const now = side(160, "Your code", bug.observed.replace("returns ", ""), false), then = side(1000, "A copy that gives the required result", bug.required.replace("returns ", ""), true);
  const s3 = svg(5), a = path(s3, "M800 310L560 425", "var(--line)"), b = path(s3, "M1120 310L1360 425", "var(--line)");
  const stamp = h("div", { class: "abs", css: "left:0;right:0;top:830px;display:flex;justify-content:center" }, h("div", { class: "chip", css: "font:700 40px Inter;padding:20px 38px;border:3px solid var(--bad);background:#3b1c24" }, "Confirmed defect in REQ-3"));
  three.append(s3, test, now, then, stamp);
  root.append(list, two, three);
  sound("low", at(L[0], 0.35)); sound("whoosh", T.req - 0.2, 0.6); sound("tick", T.point - 0.8); sound("low", T.point + 0.3); sound("whoosh", T.proof - 0.2, 0.6); sound("tick", T.copy - 1.2); sound("tick", T.copy + 0.9); sound("chime", T.done, 0.8);
  return (t) => {
    show(list, t, 0.1, { end: T.req - 0.4 });
    [...list.children].slice(1).forEach((r, i) => show(r, t, 0.2 + i * 0.05, { x: -14, y: 0 }));
    failing.style.background = `rgba(255,107,107,${0.25 * go(t, at(L[0], 0.35))})`;
    two.style.opacity = 1 - go(t, T.proof - 0.4, 0.35); show(req, t, T.req - 0.1); show(src, t, T.code); axis.draw(go(t, T.point - 1.2, 0.8, ease));
    pts.forEach((p, i) => { show(p.dot, t, T.point - 0.8 + i * 0.25, { scale: 0.2, y: 0 }); show(p.label, t, T.point - 0.7 + i * 0.25); });
    const q = go(t, T.point + 0.4, 0.5); halo.style.opacity = q; halo.style.transform = `scale(${mix(2.2, 1, q) + 0.06 * Math.sin(t * 5)})`;
    show(test, t, T.proof); a.draw(go(t, T.copy - 1.6)); show(now, t, T.copy - 1.3); b.draw(go(t, T.copy + 0.4)); show(then, t, T.copy + 0.7); show(stamp, t, T.done, { scale: 1.3, y: 0 });
  };
}

function gate(root, { L, D, short, sound }) {
  const T = short ? { says: 0.2, gate: at(L[0], 0.5), probe: Infinity } : { says: 0.3, gate: at(L[0], 0.62), probe: L[2].start - 0.2 };
  const one = h("div", { class: "abs", css: "inset:0" });
  const quote = D.run.trace.filter((x) => x.kind === "agent" || x.name === "says").at(-1)?.detail ?? "Every requirement is covered.";
  const bubble = card(72, 385, 600, 190, "<b>The model says</b>", h("div", { css: "padding:34px 32px;font:600 34px/1.4 Inter" }, `“${quote.split(". ")[0].replace(/\.$/, "")}.”`));
  const checks = D.run.gate, list = card(860, 70, 988, 58 + 80 * checks.length + 4, "<b>Quality gate</b>&ensp;measured by ordinary Python code", checks.map((c) => h("div", { class: "row", css: "grid-template-columns:58px 1fr auto;height:80px;font:500 28px Inter" }, icon(c.passed), c.title, h("b", {}, String(c.measured)))));
  const s = svg(5), arrow = path(s, "M690 480H840M820 460L842 480L820 500", "var(--blue)");
  one.append(bubble, s, list);
  const rows = [...list.children].slice(1), key = (k) => rows[checks.findIndex((c) => c.key === k)];
  const spots = short ? [] : [["stable", at(L[1], 0.05)], ["idle", at(L[1], 0.42)], ["defects", at(L[1], 0.66)], ["requirements", at(L[1], 0.8)]].map(([k, x]) => [key(k), x]).filter((x) => x[0]);
  const names = ["Bug claim on a mark that never expires", "Bug claim on a test with a typo", "Bug claim on assert False", "Bug claim without any assertion", "A requirement left out", "Tests that need one fixed order", "Tests that are always true", "pytest.raises(Exception)", "A suite too slow for planted bugs", "A result that nobody checks", "Tests that use network and files"];
  const cell = (ok) => h("span", { css: "display:flex;gap:16px;align-items:center;font:600 26px Inter" }, icon(ok, 32), ok ? "Rejected" : "Fooled");
  const table = card(240, 60, 1440, 58 + 60 + 66 * names.length + 4, "<b>Eleven ways to cheat</b>&ensp;the same script against both versions",
    h("div", { class: "row soft", css: "grid-template-columns:1fr 280px 240px;height:60px;font:500 24px Inter" }, "Attempt", h("span", {}, "Version 0.1.0"), h("span", {}, "This version")),
    names.map((n, i) => h("div", { class: "row", css: "grid-template-columns:1fr 280px 240px;height:66px;font:500 27px Inter" }, h("span", {}, n), cell(D.probes.old[i + 1][1] === "rejects"), cell(D.probes.new[i + 1][1] === "rejects"))));
  const attempts = [...table.children].slice(2);
  root.append(one, ...(short ? [] : [table, h("div", { class: "tag src" }, "Repeat it: python tools/gate_probes.py")]));
  const old = at(L.at(-1), 0.4), now = at(L.at(-1), 0.72);
  sound("whoosh", T.gate - 0.2, 0.5); checks.forEach((_, i) => sound("tick", T.gate + 0.3 + i * 0.12, 0.35)); spots.forEach(([, x]) => sound("click", x, 0.6));
  if (!short) { sound("whoosh", T.probe, 0.5); names.forEach((_, i) => { sound("low", old + i * 0.1, 0.25); sound("tick", now + i * 0.09, 0.4); }); sound("chime", now + 1.3, 0.8); }
  return (t) => {
    one.style.opacity = 1 - go(t, T.probe - 0.3, 0.4); show(bubble, t, T.says, { x: -30, y: 0 }); arrow.draw(go(t, T.gate - 0.4)); show(list, t, T.gate - 0.2, { x: 30, y: 0 });
    rows.forEach((r, i) => show(r, t, T.gate + 0.2 + i * 0.12, { y: 0, x: -14 }));
    spots.forEach(([r, x], i) => { r.style.background = `rgba(90,165,255,${0.28 * go(t, x) * (1 - 0.6 * go(t, spots[i + 1]?.[1] ?? Infinity))})`; });
    if (short) return;
    show(table, t, T.probe); show(root.querySelector(".src"), t, T.probe + 0.4);
    attempts.forEach((r, i) => { show(r.children[0], t, T.probe + 0.2 + i * 0.06, { y: 0, x: -14 }); show(r.children[1], t, old + i * 0.1, { y: 0, scale: 0.8 }); show(r.children[2], t, now + i * 0.09, { y: 0, scale: 0.8 }); });
  };
}

/** The real report, opened in a frame and used with real clicks. */
async function report(root, { L, short, sound }) {
  const Z = 1.42, W = 1200, HT = 640, X = (1920 - W * Z) / 2, Y = 118;
  const frame = h("iframe", { css: `width:${W}px;height:${HT}px;transform:scale(${Z})` });
  const win = h("div", { class: "card", css: box(X, Y - 58, W * Z, HT * Z + 58, "background:#fff") }, h("header", { css: "background:var(--card);color:var(--soft)", html: "<b>report.html</b>&ensp;from the recorded run, a single file" }), frame);
  const cursor = h("div", { class: "cursor", html: `<svg viewBox="0 0 24 24" style="position:static;width:44px;height:44px"><path d="M4 2l15 11.5-6.7.9L8.700 21z" fill="#111" stroke="#fff" stroke-width="1.6"/></svg>` });
  const ring = h("i", { class: "ring" });
  root.append(win, cursor, ring);
  await new Promise((ok) => { frame.onload = ok; frame.src = "../recordings/report.html#overview"; });
  const w = frame.contentWindow, d = frame.contentDocument;
  await d.fonts.ready;
  const nav = (id) => Object.assign(() => d.querySelector(`#nav a[href="#${id}"]`), { nav: true });
  // Each step: when, what to point at, and what to do there. Scrolling moves smoothly to a position.
  const steps = short
    ? [{ t: 0.2, to: nav("mutants"), click: true }, { t: at(L[0], 0.25), scroll: () => 290, over: 0.8 }, { t: at(L[0], 0.55), to: () => d.querySelectorAll("section:not([hidden]) .dot")[12], click: true }]
    : [{ t: at(L[0], 0.35), scroll: () => 380, over: 1.8 },
      { t: L[1].start - 0.5, to: nav("requirements"), click: true }, { t: at(L[1], 0.25), scroll: () => 250, over: 0.9 }, { t: at(L[1], 0.65), to: () => [...d.querySelectorAll("section:not([hidden]) td")].find((e) => e.textContent.includes("10000")) },
      { t: L[2].start - 0.5, to: nav("defects"), click: true }, { t: at(L[2], 0.45), scroll: () => 300, over: 1.2 }, { t: at(L[2], 0.62), to: () => d.querySelector("section:not([hidden]) pre") },
      { t: L[3].start - 0.5, to: nav("mutants"), click: true }, { t: at(L[3], 0.12), scroll: () => 290, over: 1 }, { t: at(L[3], 0.42), to: () => d.querySelectorAll("section:not([hidden]) .dot")[12], click: true }, { t: at(L[3], 0.74), to: () => [...d.querySelectorAll("section:not([hidden]) a")].find((e) => e.textContent.startsWith("test_")) },
      { t: L[4].start - 0.5, to: nav("iterations"), click: true }, { t: at(L[4], 0.4), scroll: () => 430, over: 1.3 }];
  const MOVE = 0.7;
  steps.forEach((s) => s.click && sound("click", s.t + MOVE));
  let pos = [1250, 760], next = 0, moving = null, scrolling = null, clicked = -9;
  return async (t) => {
    show(win, t, 0.05);
    while (next < steps.length && t >= steps[next].t) {
      const s = steps[next++];
      if (s.scroll) { scrolling = { t: s.t, from: w.scrollY, to: s.scroll(), over: s.over }; continue; }
      const e = s.to(); if (!e) throw new Error(`report step ${next} finds nothing to point at`);
      const r = e.getBoundingClientRect();
      moving = { ...s, from: pos, target: [X + (r.x + Math.min(r.width * 0.5, 90)) * Z, Y + (r.y + Math.min(r.height * 0.55, 26)) * Z], e, done: false };
    }
    if (scrolling) w.scrollTo({ top: mix(scrolling.from, scrolling.to, go(t, scrolling.t, scrolling.over, ease)), behavior: "instant" });
    if (moving) {
      const p = go(t, moving.t, MOVE, ease); pos = [0, 1].map((i) => mix(moving.from[i], moving.target[i], p));
      if (moving.click && !moving.done && t >= moving.t + MOVE) { moving.done = true; moving.e.click(); if (moving.to.nav) { scrolling = null; w.scrollTo({ top: 0, behavior: "instant" }); } clicked = t; await new Promise((ok) => w.requestAnimationFrame(() => w.requestAnimationFrame(ok))); }
    }
    cursor.style.left = `${pos[0]}px`; cursor.style.top = `${pos[1]}px`; show(cursor, t, 0.4, { y: 0 });
    const q = clamp((t - clicked) / 0.45), size = 20 + 70 * q; ring.style.cssText += `;left:${pos[0] + 4 - size / 2}px;top:${pos[1] + 2 - size / 2}px;width:${size}px;height:${size}px;opacity:${q < 1 ? 1 - q : 0}`;
    const z = short ? go(t, at(L[0], 0.45), 1, ease) * 0.12 : 0.14 * (go(t, at(L[3], 0.32), 1, ease) - go(t, L[4].start - 1.1, 0.7, ease));
    root.style.transformOrigin = "50% 50%"; win.style.transformOrigin = cursor.style.transformOrigin = "50% 50%";
    if (z > 0) { // zoom towards the source code: move the whole picture, cursor included
      const cx = 1000, cy = 560, f = (x, c) => c + (x - c) * (1 + z);
      win.style.transformOrigin = `${cx - X}px ${cy - (Y - 58)}px`; win.style.transform = `scale(${1 + z})`;
      cursor.style.left = `${f(pos[0], cx)}px`; cursor.style.top = `${f(pos[1], cy)}px`; ring.style.left = `${f(pos[0], cx) + 4 - size / 2}px`; ring.style.top = `${f(pos[1], cy) + 2 - size / 2}px`;
    }
  };
}

function workflow(root, { L, D, sound }) {
  const cmd = "caseforge generate shop/pricing.py --requirements requirements.md";
  const typed = h("span", {}), top = card(120, 90, 1680, 130, "", h("div", { class: "mono", css: "padding:40px;font-size:34px" }, h("span", { class: "good" }, "$ "), typed));
  const models = [["Claude", "Paid. Your code goes to the Claude API"], ["Ollama", "Free. Your code stays on your machine"]].map(([a, b], i) => h("div", { class: "node", css: box(120 + i * 860, 260, 820, 120) }, h("div", {}, a, h("div", { class: "soft", css: "font:500 25px Inter;margin-top:4px" }, b))));
  const flow = ["Generate", "Review", "Commit", "caseforge check", "Merge"].map((n, i) => h("div", { class: `node ${i === 3 ? "mono" : ""}`, css: box(120 + i * 345, 460, 300, 100, i === 1 ? "border-color:var(--orange)" : i === 3 ? "border-color:var(--good);font-size:25px;padding:0" : "") }, n));
  const who = h("div", { class: "abs soft", css: "left:465px;top:566px;width:300px;text-align:center;font:500 24px Inter" }, "by a person");
  const s = svg(5), arrows = flow.slice(1).map((_, i) => path(s, `M${428 + i * 345} 510H${454 + i * 345}`, "var(--soft)"));
  const rows = [[0, `$ ${D.check.command}`], ...events(D.check).filter(([, x]) => x.trim() && !x.startsWith("Report"))], run = screen(rows, 23);
  run.body.style.top = "76px";
  const win = card(120, 620, 1680, 425, "<b>Recorded run</b>&ensp;existing tests, no AI", run.body);
  root.append(top, ...models, ...flow, who, s, win);
  const T = L[1].start, when = [at(L[0], 0.2), at(L[0], 0.3), at(L[0], 0.4), T - 0.1, T + 0.2]; for (let i = 0; i < 9; i++) sound("key", 0.5 + i * 0.13, 0.4);
  sound("click", at(L[0], 0.55), 0.6); sound("click", at(L[0], 0.72), 0.6); rows.forEach((_, i) => sound("tick", T + 0.9 + i * 0.2, 0.3)); sound("chime", T + 3, 0.6);
  return (t) => {
    show(top, t, 0.1); typed.innerHTML = cmd.slice(0, Math.round(cmd.length * clamp((t - 0.5) / 1.6)));
    show(models[0], t, at(L[0], 0.52)); show(models[1], t, at(L[0], 0.68));
    flow.forEach((e, i) => show(e, t, when[i])); show(who, t, when[1] + 0.2); arrows.forEach((a, i) => a.draw(go(t, when[i + 1] - 0.1, 0.3)));
    show(win, t, T + 0.5); run.els.forEach((e, i) => { e.style.opacity = t > T + 0.9 + i * 0.2 ? 1 : 0; });
  };
}

function end(root, { L, short, sound }) {
  const limits = ["An early version", "One Python module at a time", "Unit tests only", "A person reviews the result"].map((x, i) => h("div", { class: "node", css: box(210 + (i % 2) * 770, 340 + Math.floor(i / 2) * 200, 730, 160, "font-size:38px") }, x));
  const head = h("h2", { class: "abs", css: "left:0;right:0;top:200px;text-align:center" }, "What it does not do for you");
  const b = brand(); b.all.style.top = "270px";
  const line = h("div", { class: "abs soft", css: "left:0;right:0;top:470px;text-align:center;font:500 44px Inter" }, "Tests that prove themselves");
  const cmd = h("div", { class: "abs", css: "left:0;right:0;top:620px;display:flex;justify-content:center" }, h("div", { class: "card mono", css: "position:static;padding:28px 46px;font-size:36px", html: '<span class="good">$</span> caseforge demo' }));
  const url = h("div", { class: "abs", css: "left:0;right:0;top:790px;text-align:center;font:500 34px Inter" }, "github.com/rushitpatel100-oss/caseforge");
  const credit = h("div", { class: "abs soft", css: "left:0;right:0;top:985px;text-align:center;font:500 21px Inter" }, "Narration: synthetic voice, made with Kokoro. Music and sounds: generated for this video.");
  if (!short) root.append(head, ...limits);
  root.append(b.all, line, cmd, url, credit);
  const T = short ? 0.1 : at(L[1], 0.42), when = [0.13, 0.28, 0.55, 0.78];
  if (!short) when.forEach((x) => sound("tick", at(L[0], x), 0.6));
  sound("rise", T - 0.2); sound("chime", T + 1.1);
  return (t) => {
    if (!short) { show(head, t, 0.2, { end: T - 0.6 }); limits.forEach((e, i) => show(e, t, at(L[0], when[i]), { end: T - 0.6 })); }
    b.draw(t, T); show(line, t, T + 0.7); show(cmd, t, T + (short ? 1.8 : 1.3)); show(url, t, T + (short ? 2.2 : 1.7)); show(credit, t, T + (short ? 2.2 : 1.9));
  };
}

export const scenes = { problem, title, blind, loop, terminal, mutation, improve, defect, gate, report, workflow, end };
