// Helpers. A scene builds its elements once and then draws itself for any time t, so every frame can be repeated.
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const ease = (x) => { x = clamp(x); return x < 0.5 ? 4 * x ** 3 : 1 - (-2 * x + 2) ** 3 / 2; };
export const out = (x) => 1 - (1 - clamp(x)) ** 3;
export const mix = (a, b, x) => a + (b - a) * x;
/** Progress from 0 to 1, starting at `from` and taking `seconds`. */
export const go = (t, from, seconds = 0.6, f = out) => f((t - from) / seconds);

export function h(tag, props = {}, ...children) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "css") e.style.cssText = v; else if (k === "html") e.innerHTML = v; else e.setAttribute(k, v);
  }
  e.append(...children.flat().filter((c) => c !== null && c !== undefined));
  return e;
}
export const box = (x, y, w, ht, more = "") => `left:${x}px;top:${y}px;width:${w}px;height:${ht}px;${more}`;

/** Fade and slide in at `at`, and out again at `end`. */
export function show(e, t, at, { y = 26, x = 0, seconds = 0.6, end = Infinity, scale = 1, max = 1 } = {}) {
  const p = go(t, at, seconds), q = 1 - go(t, end, 0.4);
  e.style.opacity = p * q * max;
  e.style.transform = `translate(${(1 - p) * x}px,${(1 - p) * y}px) scale(${mix(scale, 1, p)})`;
}

const esc = (s) => s.replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" })[c]);
const TOKEN = /("""[\s\S]*?"""|"[^"\n]*"|'[^'\n]*')|(#.*)|\b(def|return|if|or|and|not|in|is|for|raise|import|from|with|assert|None|True|False)\b|\b(\d[\d_]*)\b/g;
export const python = (code) => {
  let html = "", last = 0;
  for (const m of code.matchAll(TOKEN)) {
    html += esc(code.slice(last, m.index)) + `<span class="${m[1] ? "s" : m[2] ? "c" : m[3] ? "k" : "n"}">${esc(m[0])}</span>`;
    last = m.index + m[0].length;
  }
  return html + esc(code.slice(last));
};
/** Code as one element per line, so that lines can be marked and changed. */
export const lines = (code) => code.replace(/\n$/, "").split("\n").map((l) => h("div", { html: python(l) || " ", css: "border-radius:6px;margin:0 -12px;padding:0 12px" }));

export const icon = (ok, size = 34) => h("span", { css: `display:inline-grid;place-items:center;flex:none;width:${size}px;height:${size}px;border-radius:50%;background:var(--${ok ? "good" : "bad"})`,
  html: `<svg viewBox="0 0 24 24" style="position:static;width:${size * 0.62}px;height:${size * 0.62}px" fill="none" stroke="#0b1220" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"><path d="${ok ? "M4 13l5 5L20 6" : "M5 5l14 14M19 5L5 19"}"/></svg>` });

export function svg(width = 4) {
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  s.setAttribute("viewBox", "0 0 1920 1080"); s.setAttribute("fill", "none"); s.setAttribute("stroke-width", width);
  s.setAttribute("stroke-linecap", "round"); s.setAttribute("stroke-linejoin", "round");
  return s;
}
export function path(s, d, color = "var(--line)", more = {}) {
  const p = document.createElementNS("http://www.w3.org/2000/svg", "path");
  p.setAttribute("d", d); p.style.stroke = color;
  for (const [k, v] of Object.entries(more)) p.setAttribute(k, v);
  s.append(p);
  p.length = p.getTotalLength();
  /** Draw the first part of the line. */
  p.draw = (x) => { p.style.strokeDasharray = `${p.length} ${p.length}`; p.style.strokeDashoffset = p.length * (1 - clamp(x)); p.style.opacity = x > 0 ? 1 : 0; };
  return p;
}
export const logo = (size) => `<svg viewBox="0 0 100 100" style="position:static;width:${size}px;height:${size}px" fill="none" stroke-linecap="round" stroke-linejoin="round"><path class="frame" d="M34 10H24Q10 10 10 24V76Q10 90 24 90H34M66 10H76Q90 10 90 24V76Q90 90 76 90H66" stroke="#5aa5ff" stroke-width="9"/><path class="check" d="M30 53L45 68L72 34" stroke="#3ecf8e" stroke-width="11"/></svg>`;
