// The agent at work, the attack, and the gate.
import * as T from "three";
import { C, clamp, mix, smooth, out, into, back, go, span, seeded, tokens, drawCode, Sheet, label, panel, slab, metal, glowing, power, MONO, SANS } from "./core.js";
import { lamp, ground, dust, source, mind, monolith } from "./sets-1.js";
const V = (...a) => new T.Vector3(...a);

/** A terminal that types out recorded output. `rows` are {t, text, color}; `t` is the time in the film. */
export function terminal(w, h, title, { res = 190, px = 30, lead = 1.62, light = "#5b6b88" } = {}) {
  const g = panel(w, h, { res, body: "#22304a", paint: (c, W, H, rows = [], top = 0) => {
    c.fillStyle = "#080d16"; c.fillRect(0, 0, W, H); c.fillStyle = "#121b2b"; c.fillRect(0, 0, W, 62); ["#ff6b60", "#ffc04d", "#3fdc97"].forEach((k, i) => { c.fillStyle = k; c.beginPath(); c.arc(38 + i * 32, 31, 9, 0, 7); c.fill(); });
    c.font = SANS(25, 600); c.fillStyle = "#9fb0cc"; c.textAlign = "center"; c.fillText(title, W / 2, 40); c.textAlign = "left"; c.beginPath(); c.rect(0, 64, W, H - 64); c.clip(); c.font = MONO(px);
    rows.forEach((r, i) => { const y = 64 + px * 1.6 + (i - top) * px * lead; if (y < 40 || y > H + px) return; c.fillStyle = r.color ?? "#d7e1f1"; if (r.back) { c.save(); c.fillStyle = r.back; c.fillRect(0, y - px * 1.15, W, px * lead); c.restore(); c.fillStyle = r.color; } c.fillText(r.text, 40, y); }); } });
  const fit = Math.floor((h * res - 64 - px) / (px * lead));
  g.show = (t, all) => { const on = all.filter((r) => r.t <= t), last = on.at(-1), typed = last?.type ? { ...last, text: last.text.slice(0, Math.ceil(clamp((t - last.t) / last.type) * last.text.length)) } : last, rows = last ? [...on.slice(0, -1), typed] : []; const top = Math.max(0, rows.length - fit); g.front.draw(rows.length + "|" + (typed?.text ?? "") + top, rows, top); return on.length; };
  return g;
}
/** Break recorded lines at a width, as a terminal does. */
export const wrap = (text, n) => { const r = []; let s = text; while (s.length > n) { const k = s.lastIndexOf(" ", n); const cut = k > n / 2 ? k : n; r.push(s.slice(0, cut)); s = s.slice(cut).trimStart(); } return [...r, s]; };
const tint = (s) => /rejected|GAP|Error|ok=False/.test(s) ? "#ff8d8d" : /passed|PASSED|^\s+ok /.test(s) ? "#7fe8b7" : /check requirements/.test(s) ? "#ffc58a" : /agent says/.test(s) ? "#a9cdff" : "#d7e1f1";

/* ================= 7. The agent goes round, and the recording shows each step ================= */
export function agent({ says, S, E, D, world, rig, look, sound, hud, sparks }) {
  const steps = [["PLAN", "plan_test_cases", says(0, 0.36)], ["WRITE", "write_tests", says(0, 0.45)], ["RUN", "run_test_suite", says(0, 0.55)], ["READ", "coverage=84.0%", says(0, 0.76)]], three = says(2, 0.04), passes = says(2, 0.2), cover = says(2, 0.42), good = says(2, 0.8), rec = says(1, 0);
  const R = 3.7, ring = new T.Group(); world.add(ring); const track = new T.Mesh(new T.TorusGeometry(R, 0.05, 12, 160), glowing("#35507c", 1)), hot = new T.Mesh(new T.TorusGeometry(R, 0.075, 12, 160), glowing(C.blue, 1.7)); ring.add(track, hot);
  const place = (a) => V(Math.cos(a) * R, Math.sin(a) * R, 0), nodes = steps.map(([name, , at], i) => { const a = Math.PI / 2 - i * Math.PI / 2, g = new T.Group(), disc = new T.Mesh(new T.CylinderGeometry(0.85, 0.95, 0.34, 48), metal("#33496e", 0.35)), rim = new T.Mesh(new T.TorusGeometry(0.86, 0.045, 10, 60), glowing(C.blue, 1.6)), l = label(name, 0.42, { weight: 750 }); disc.rotation.x = Math.PI / 2; rim.position.z = 0.18; l.mesh.position.z = 0.24; g.add(disc, rim, l.mesh); g.position.copy(place(a)); g.rim = rim; g.at = at; g.a = a; ring.add(g); sound("station", at, 0.6); return g; });
  const brain = mind(C.blue, 0.4); ring.add(brain); ground(world, -4.9, 90); dust(world, 320, 28, 51); lamp(world, "#cfe0ff", 80, -5, 6, 8); lamp(world, C.blue, 50, 7, 1, 5); lamp(world, "#ff9a5a", 40, -10, 5, 3);
  // The recording: everything up to the first verdict of the gate, with the time stretched to the narration.
  const lines = [], shown = D.demo.events.map((e) => e[1]).join("").split("\n").filter(Boolean), until = shown.findIndex((s) => s.includes("gate  rejected")), wide = 88; lines.push({ t: rec - 0.3, text: "$ caseforge demo", color: "#ffffff", type: 0.7 }); const cue = [rec + 0.9, rec + 1.5, rec + 2.1, rec + 3.0, rec + 3.8, cover - 0.5];
  shown.slice(0, Math.min(until, 6)).forEach((s, i) => { sound("key", cue[i], 0.5); wrap(s, wide).forEach((text, k) => lines.push({ t: cue[i] + k * 0.02, text: (k ? "      " : "") + text, color: tint(s) })); });
  const term = terminal(9.6, 3.9, "caseforge demo", { px: 28, res: 170 }); term.position.set(0, 0, 14); world.add(term); for (let i = 0; i < 8; i++) sound("key", rec - 0.3 + i * 0.085, 0.45);
  // The first three tests, as three plates that turn green.
  const tests = D.first.length && D.run.history[0].code.match(/def (test_\w+)/g).map((s) => s.slice(4)), plates = tests.map((name, i) => { const p = panel(3.1, 0.74, { res: 230, paint: (c, w, h, on = 0) => { c.fillStyle = on ? "#0f2b22" : "#121c2e"; c.fillRect(0, 0, w, h); c.fillStyle = on ? "#3fdc97" : "#6f82a4"; c.beginPath(); c.arc(50, h / 2, 17, 0, 7); c.fill(); c.fillStyle = "#e8f0fb"; let px = 32; c.font = MONO(px); while (c.measureText(name).width > w - 110) c.font = MONO(--px); c.textBaseline = "middle"; c.fillText(name, 88, h / 2 + 2); } }); p.position.set((i - 1) * 3.35, 2.85, 14.3); p.at = passes + i * 0.13; world.add(p); sound("slide", three + i * 0.1, 0.3); sound("tick", p.at, 0.7); return p; });
  const bar = panel(9.8, 0.62, { res: 200, paint: (c, w, h, x = 0) => { c.fillStyle = "#0b1320"; c.fillRect(0, 0, w, h); c.fillStyle = "#1c2a42"; c.beginPath(); c.roundRect(470, 44, 1230, 36, 18); c.fill(); c.fillStyle = C.blue; c.beginPath(); c.roundRect(470, 44, Math.max(36, 1230 * x), 36, 18); c.fill(); c.font = SANS(40, 600); c.textBaseline = "middle"; c.fillStyle = "#c4cfe0"; c.fillText("Branch coverage", 60, h / 2 + 2); c.textAlign = "right"; c.fillStyle = "#fff"; c.font = SANS(48, 750); c.fillText((x * 100).toFixed(0) + "%", w - 50, h / 2 + 2); } }); bar.position.set(0, -2.35, 14.3); world.add(bar); sound("rise", cover, 0.4);
  const tag = source(hud, "Scripted demo: the model's replies are prepared. Tests, measurements and verdicts are real.");
  rig.at(S, [-9, 3.4, 11], [-0.6, 0.2, 0]).at(steps[1][2], [-3.6, 1.6, 16.2], [0, 0, 0]).at(steps[3][2] + 0.4, [3.4, 0.6, 15.6], [0, 0, 0]).at(rec - 0.1, [1.5, 0.7, 26.6], [0.2, 0, 13]).at(three - 0.6, [-0.8, 0.2, 23.0], [-0.1, 0.15, 14]).at(three + 0.6, [0.5, 0.1, 25.9], [0, -0.2, 14]).at(E, [1.3, 0.05, 25.0], [0.1, -0.2, 14]);
  return (t) => {
    const T0 = steps[0][2], a = t < T0 ? Math.PI / 2 : (() => { for (let i = 1; i < 4; i++) if (t < steps[i][2]) return Math.PI / 2 - Math.PI / 2 * (i - 1 + smooth((t - steps[i - 1][2]) / (steps[i][2] - steps[i - 1][2]))); return -Math.PI - (t - steps[3][2]) * 2.6; })();
    brain.position.copy(place(a)).add(V(0, 0, 0.75)); brain.turn(t); hot.geometry.setDrawRange(0, 0); const swept = clamp((Math.PI / 2 - a) / (2 * Math.PI)); hot.rotation.z = a; hot.geometry.setDrawRange(0, 1e9); hot.scale.z = 1; hot.visible = false; track.material.color.copy(track.material.base).lerp(new T.Color(C.blue), swept);
    nodes.forEach((n) => { const on = t < n.at ? 0 : 0.35 + 0.65 * Math.exp(-(t - n.at) * 1.6); power(n.rim.material, 0.15 + 1.5 * on); n.position.z = 0.25 * on; n.scale.setScalar(1 + 0.12 * on); }); ring.rotation.z = 0; ring.visible = t < rec + 0.5; ring.rotation.y = Math.sin(t * 0.4) * 0.12;
    term.visible = t > rec - 1.4; const rise = go(t, rec - 1.3, 1.2); term.position.y = mix(-1.5, 0, rise) - 0.15 * go(t, three - 0.4, 0.6, smooth); term.rotation.x = mix(-0.5, 0, rise); term.show(t, lines); term.scale.setScalar(mix(1, 0.94, go(t, three - 0.4, 0.8, smooth)));
    plates.forEach((p, i) => { const k = go(t, three + i * 0.1, 0.5, back); p.scale.setScalar(Math.max(0.001, k)); p.front.draw(t > p.at ? 1 : 0, t > p.at ? 1 : 0); }); const c = go(t, cover - 0.3, 0.5, back); bar.scale.setScalar(Math.max(0.001, c)); const f = 0.84 * go(t, cover, 1.1); bar.front.draw(f.toFixed(3), f);
    tag.style.opacity = span(t, rec, E - 0.1, 0.5); look.fade = Math.max(1 - go(t, S, 0.3, clamp), 0);
  };
}

/* ================= 8 and 11. The attack ================= */
const COLS = 7, ROWS = 4;
function attack({ says, S, E, D, world, rig, look, sound, sparks, hud, short, act }, final) {
  const mutants = final ? D.run.mutation.mutants.map((m) => ({ ...m, caught: m.killed_by.length > 0 })) : D.first.map((m) => ({ ...m, caught: m.status === "killed" }));
  const caught = mutants.filter((m) => m.caught).length;
  if (mutants.length !== 28 || caught !== (final ? 28 : 16)) throw new Error(`the recording says ${caught} of ${mutants.length}`);
  // The wall of tests: one plate for each bug that was planted. A hole is a bug that no test notices.
  const spot = (i) => V((i % COLS - (COLS - 1) / 2) * 1.62, (1.5 - Math.floor(i / COLS)) * 1.42, 0), wall = new T.Group(); world.add(wall);
  const hex = new T.CylinderGeometry(0.86, 0.86, 0.22, 6); hex.rotateX(Math.PI / 2); const ringG = new T.TorusGeometry(0.8, 0.028, 6, 6); ringG.rotateZ(Math.PI / 6);
  // A fixed shuffle decides in which lane each bug flies, so that the gaps are spread.
  const R = seeded(23), lane = mutants.map((_, i) => i); for (let i = lane.length - 1; i > 0; i--) { const j = Math.floor(R() * (i + 1)); [lane[i], lane[j]] = [lane[j], lane[i]]; }
  const base = metal("#31507f", 0.3), plates = mutants.map((m, i) => { const g = new T.Group(), solid = new T.Mesh(hex, final ? metal("#2f6f74", 0.28, { emissive: "#0d5f4a", emissiveIntensity: 0.5 }) : base.clone()), rim = new T.Mesh(ringG, glowing(final ? C.good : C.blue, 1.1)); rim.position.z = 0.13; g.add(solid, rim); g.position.copy(spot(lane[i])); g.solid = solid; g.rim = rim; wall.add(g); return g; });
  const Z = -15, one = final ? null : short ? null : says(0, 0.36), count = final ? says(1, 0) : short ? says(0, 0.0) : says(2, 0), miss = final ? null : short ? says(0, 0.62) : says(3, 0.05), sum = final ? says(1, 0.05) : miss;
  // When each bug hits. The first is shown slowly, the rest come as a volley that ends as the number is spoken.
  const from = final ? says(0, 0.95) : short ? S + 0.3 : says(1, 0.0), to = final ? says(1, -0.12) : short ? says(0, 0.45) : says(2, -0.35), order = mutants.map((_, i) => i).filter((i) => short || final || i !== 14);
  const slow = !final && !short; mutants.forEach((m, i) => { m.fly = 0.62; }); order.forEach((i, n) => { mutants[i].hit = mix(from, to, (n / (order.length - 1)) ** 0.8); });
  if (slow) { mutants[14].hit = says(0, 1.02) + 0.35; mutants[14].fly = 0.8; }
  const bug = new T.OctahedronGeometry(0.24, 0), shots = mutants.map((m, i) => { const g = new T.Mesh(bug, new T.MeshStandardMaterial({ color: "#7a1c08", emissive: "#ff3d12", emissiveIntensity: 1.7, metalness: 0.4, roughness: 0.25, flatShading: true })), trail = new T.Mesh(new T.ConeGeometry(0.15, 3.4, 10, 1, true), new T.MeshBasicMaterial({ color: "#ff6a3a", transparent: true, opacity: 0.5, blending: T.AdditiveBlending, depthWrite: false })); trail.rotation.x = -Math.PI / 2; trail.position.z = -1.8; g.add(trail); world.add(g); g.trail = trail; const p = spot(lane[i]);
    if (m.caught) { sparks.burst(m.hit, [p.x, p.y, -0.2], slow && i === 14 ? 420 : 150, final ? "#7dffc6" : "#ffb060", { speed: slow && i === 14 ? 5.5 : 4.2, life: 0.9, size: 0.85, dir: [0, 0.3, -1.6] }); sound(i === 14 && slow ? "clang" : "hit", m.hit, i === 14 && slow ? 0.95 : 0.45); } else sound("miss", m.hit, 0.5); return g; });
  const code = monolith(D); code.position.set(0, 0.8, Z - 1.5); code.scale.setScalar(1.05); world.add(code); ground(world, -4.2, 90); dust(world, 420, 34, final ? 71 : 61); lamp(world, "#cfe0ff", 110, 4, 7, 8); lamp(world, final ? C.good : C.blue, 60, -8, 2, 5); lamp(world, "#ff7a4a", 90, 0, 3, Z + 5); const alarm = lamp(world, C.bad, 0, 0, 1, 5);
  // One small change, in the copy of the code.
  const M = mutants[14], change = slow ? panel(8.4, 1.75, { res: 190, paint: (c, w, h, x = 0) => { c.fillStyle = "#0b1320"; c.fillRect(0, 0, w, h); c.fillStyle = "#8093b5"; c.font = SANS(32, 600); c.fillText(`line ${M.line}, in a copy of the code`, 56, 70); const [a, b] = [M.before, M.after]; c.font = MONO(58, 600); c.fillStyle = x > 0.5 ? "#ff8d7a" : "#e6eefb"; c.save(); c.translate(56, 178); c.scale(1, Math.abs(Math.cos(x * Math.PI))); c.fillText(x > 0.5 ? b : a, 0, 0); c.restore(); if (x >= 1) { c.fillStyle = "#ff5533"; c.font = SANS(32, 650); c.fillText("planted bug", 56, 260); } } }) : null;
  if (change) { change.position.set(0, 1.4, Z + 1.2); world.add(change); sound("click", one, 0.8); }
  const verdict = slow ? panel(7.4, 0.82, { res: 200, body: "#14402f", paint: (c, w, h) => { c.fillStyle = "#0f2b22"; c.fillRect(0, 0, w, h); c.font = MONO(38, 600); c.textBaseline = "middle"; c.fillStyle = "#ff9d9d"; c.fillText("FAILED", 44, h / 2 + 2); c.fillStyle = "#e8f0fb"; c.fillText(M.killed_by[0], 214, h / 2 + 2); c.textAlign = "right"; c.fillStyle = "#3fdc97"; c.font = SANS(38, 700); c.fillText("caught", w - 40, h / 2 + 2); } }) : null; if (verdict) world.add(verdict);
  const pos = spot(lane[14]);
  const tally = hud(`<span></span><small></small>`, "right:110px;top:90px;text-align:right", "count"), n1 = tally.children[0], n2 = tally.children[1], tag = source(hud, final ? "Recorded run: 28 of 28 planted bugs caught" : "Recorded run: the first version of the tests, 16 of 28 caught");
  if (final) { sound("chime", sum + 0.15, 0.8); rig.shakes = [{ t: to, power: 0.8 }];
    rig.at(S, [7.5, 1.6, 10.5], [0.8, 0.2, 0]).at(from - 0.1, [5.6, 0.8, 15], [1.9, 0.1, -1]).at(to, [-3.0, 0.4, 14.8], [1.8, 0.1, 0]).at(E - 0.6, [-1.0, 0.3, 16.6], [1.9, 0.25, 0]).at(E, [-0.6, 0.3, 17.2], [2.2, 0.25, 0]);
  } else if (short) rig.at(S, [7.0, 1.4, 11.4], [1.3, 0.2, -1]).at(miss - 0.2, [4.6, 0.7, 15.0], [1.9, 0.1, 0]).at(E, [-1.6, 0.6, 16.4], [2.1, 0.1, 0.6]);
  else rig.at(S, [-3.2, 2.0, Z + 11.5], [0.1, 0.7, Z]).at(one - 0.3, [-0.5, 1.5, Z + 9.6], [0, 1.15, Z + 1]).at(M.hit - 0.95, [0.4, 1.4, Z + 8.8], [0, 1.2, Z + 1]).at(M.hit + 0.05, [pos.x + 3.4, pos.y + 0.7, 5.4], [pos.x, pos.y, 0], {}).at(from - 0.05, [pos.x + 3.0, pos.y + 0.5, 6.6], [pos.x * 0.9, pos.y * 0.8, 0]).at(from + 1.3, [6.0, 1.2, 14.6], [2.0, 0.1, -1]).at(to, [2.6, 0.5, 15.6], [2.0, 0.1, 0]).at(miss - 0.15, [1.2, 0.3, 15.8], [2.1, 0.1, 0]).at(miss + 1.3, [-6.6, 0.9, 14.2], [1.0, 0.1, 2.0]).at(E, [-7.4, 1.0, 13.2], [0.9, 0.1, 2.2]);
  if (miss) sound("low", miss, 0.9);
  return (t) => {
    const open_ = miss ? go(t, miss, 0.7, smooth) : 0;
    mutants.forEach((m, i) => { const g = shots[i], p = spot(lane[i]), k = (t - m.hit) / m.fly + 1, plate = plates[i]; g.rotation.z = t * 9 + i;
      if (m.caught) g.visible = k > 0 && k < 1; else g.visible = k > 0;
      if (k <= 1 || m.caught) g.position.set(mix(0, p.x, clamp(k)), mix(1, p.y, clamp(k)), mix(Z + 1.5, -0.2, clamp(k))); else { const d = (t - m.hit), stop = 3.4 + (i * 37 % 11) * 0.42; g.position.set(p.x * (1 + 0.05 * out(d)), p.y, mix(0, stop, out(d / 1.1))); } g.trail.material.opacity = 0.55 * (k > 1 ? Math.exp(-(t - m.hit) * 2.4) : 1);
      const f = t < m.hit ? 0 : Math.exp(-(t - m.hit) * 3.4); if (m.caught) { power(plate.rim.material, 0.7 + 3 * f); plate.position.z = 0.42 * f * Math.cos((t - m.hit) * 16); plate.solid.material.emissive.set(final ? C.good : "#ff9a40"); plate.solid.material.emissiveIntensity = (final ? 0.12 : 0) + 1.2 * f + (final ? 0.25 * go(t, sum, 0.4) : 0.0); }
      else { const h = t > m.hit - 0.02; plate.solid.visible = !h; plate.rim.material.color.copy(h ? new T.Color(C.bad).multiplyScalar(0.9 + 2 * f + open_ * 0.6) : plate.rim.material.base); } });
    alarm.intensity = 60 * open_; code.shut(() => 0); code.visible = slow || final;
    if (change) { const k = go(t, one - 0.7, 0.6, back), gone = 1 - go(t, M.hit - 0.8, 0.35, clamp); change.scale.setScalar(Math.max(0.001, k * gone)); const x = go(t, one, 0.45, smooth); change.front.draw(x.toFixed(3), x); code.face.draw(t > one ? "m" : "p", t > one ? { [M.line]: "#ff5533" } : {}); }
    if (verdict) { const k = go(t, M.hit + 0.2, 0.45, back) * (1 - go(t, from + 0.35, 0.3, clamp)); verdict.scale.setScalar(Math.max(0.001, k * 0.62)); verdict.position.set(pos.x + 0.3, pos.y - 1.35, 1.1); verdict.rotation.y = 0.4; }
    const hits = mutants.filter((m) => m.caught && t >= m.hit).length, lost = mutants.filter((m) => !m.caught && t >= m.hit).length;
    if (miss && t > miss - 0.1) { n1.textContent = lost; n1.style.color = "#ff7a6a"; n2.textContent = "went straight through"; } else { n1.textContent = final ? `${hits}/28` : hits; n1.style.color = final ? "#7df0bd" : "#fff"; n2.textContent = "planted bugs caught"; }
    const tw = miss ? Math.min(1, Math.abs(t - miss + 0.1) / 0.25) : 1; const calm = one ? from + 0.9 : from - 0.2; tally.style.opacity = go(t, calm, 0.4) * (1 - go(t, E - 0.35, 0.3, clamp)) * tw; tally.style.transform = `scale(${1 + 0.05 * go(t, sum, 0.3) * Math.exp(-(t - sum) * 3)})`; tag.style.opacity = span(t, calm + 0.2, E - 0.1, 0.5); look.fog = 0.017;
    look.fade = Math.max(1 - go(t, S, 0.3, clamp), 0); if (final) look.bloom = 0.6;
  };
}
export const attack1 = (o) => attack(o, false);
export const attack2 = (o) => attack(o, true);

/* ================= 9 and 12. The gate ================= */
const BLADES = 10;
/** Ten checks around an iris. `shut` is 1 when closed. */
export function gate(checks, size = 4.6) {
  const g = new T.Group(), R = size, frame = new T.Mesh(new T.TorusGeometry(R + 0.62, 0.5, 20, 120), metal("#3a4d6e", 0.33)), inner = new T.Mesh(new T.TorusGeometry(R + 0.06, 0.12, 14, 120), metal("#56709c", 0.25)); g.add(frame, inner);
  const outer = new T.Mesh(new T.TorusGeometry(R + 1.28, 0.1, 12, 120), metal("#2a3a56", 0.35)); g.add(outer);
  for (let i = 0; i < 40; i++) { const b = new T.Mesh(new T.CylinderGeometry(0.07, 0.07, 0.2, 10), metal("#7c94bd", 0.25)), a = i / 40 * Math.PI * 2; b.rotation.x = Math.PI / 2; b.position.set(Math.cos(a) * (R + 0.98), Math.sin(a) * (R + 0.98), 0.32); g.add(b); }
  const pieces = checks.map((c, i) => { const a = Math.PI / 2 - (i + 0.5) / checks.length * Math.PI * 2, w = Math.PI * 2 / checks.length - 0.07, m = new T.Mesh(new T.TorusGeometry(R + 0.62, 0.16, 12, 30, w), glowing("#ffffff", 1)); m.rotation.z = a - w / 2; m.position.z = 0.46; g.add(m); return { mesh: m, a, set: (color, x) => m.material.color.set(color).multiplyScalar(x) }; });
  // The iris: long curved blades that turn about a point on the rim.
  const shape = new T.Shape(); shape.moveTo(0, 0); shape.absarc(0, 0, R * 1.03, 0, Math.PI / 2.55, false); shape.quadraticCurveTo(R * 0.52, R * 0.42, 0, 0); const blade = new T.ExtrudeGeometry(shape, { depth: 0.05, bevelEnabled: true, bevelSize: 0.015, bevelThickness: 0.015, bevelSegments: 1, curveSegments: 20 }); const blades = [];
  for (let i = 0; i < BLADES; i++) { const pivot = new T.Group(), b = new T.Mesh(blade, metal(i % 2 ? "#5d6876" : "#4b5563", 0.3)); const a = i / BLADES * Math.PI * 2; pivot.position.set(Math.cos(a) * R, Math.sin(a) * R, -0.04 * i - 0.05); b.position.set(-Math.cos(a) * R, -Math.sin(a) * R, 0); b.rotation.z = a - 0.25; pivot.add(b); g.add(pivot); blades.push(pivot); }
  g.shut = (x) => blades.forEach((b) => { b.rotation.z = (1 - x) * -1.45; b.scale.setScalar(mix(0.42, 1, Math.min(1, x * 1.6))); b.visible = x > 0.004; }); g.pieces = pieces; g.R = R; g.blades = blades; return g;
}
const gateLabel = (c, i, n, R, ok) => { const p = panel(3.5, 0.98, { res: 220, body: ok ? "#1d4a3a" : "#5a2227", paint: (k, w, h) => { k.fillStyle = ok ? "#0d2019" : "#2b1013"; k.fillRect(0, 0, w, h); k.fillStyle = "#c4cfe0"; let px = 35; k.font = SANS(px, 550); while (k.measureText(c.title).width > w - 70) k.font = SANS(--px, 550); k.fillText(c.title, 36, 74); k.font = SANS(66, 750); k.fillStyle = ok ? "#7df0bd" : "#ff8d8d"; k.fillText(c.measured, 36, 164); } }); const side = i < n / 2 ? 1 : -1, row = side > 0 ? i : n - 1 - i; p.position.set(side * (R + 3.55), 4.4 - row * 2.2, 0.7); return p; };
export function reject({ says, S, E, D, world, rig, look, sound, sparks, hud, short }) {
  const checks = D.rejected, g = gate(checks), slam = says(0, short ? 0.25 : 0.82), back1 = short ? says(0, 0.92) : says(1, 0.6), n = checks.length; world.add(g); ground(world, -6.2, 110); dust(world, 420, 34, 81);
  lamp(world, "#dbe7ff", 170, -6, 8, 11); lamp(world, "#5a8cff", 90, 9, 0, 8); const red = lamp(world, C.bad, 0, 0, 0, 5), behind = lamp(world, "#fff0d8", 60, 0, 0, -5);
  const labels = checks.map((c, i) => { const p = gateLabel(c, i, n, g.R, c.passed); p.at = slam + 0.45 + (c.passed ? 0.0 : 0.25) + i * 0.05; p.ok = c.passed; world.add(p); return p; });
  const t0 = S + 0.35, step = (slam - t0 - 0.25) / n; checks.forEach((c, i) => sound(c.passed ? "tick" : "wrong", t0 + i * step, c.passed ? 0.5 : 0.45)); sound("slam", slam, 1); rig.shakes = [{ t: slam, power: 2.2 }]; for (let i = 0; i < 12; i++) { const a = i / 12 * 6.283; sparks.burst(slam, [Math.cos(a) * 1.2, Math.sin(a) * 1.2, 0.3], 55, "#ff8a5a", { speed: 5, life: 1, dir: [Math.cos(a) * 2, Math.sin(a) * 2, 2] }); }
  // The gaps, in the words of the gate, go back to the agent.
  const words = ["line 10: `quantity > 99` → `quantity >= 99`", "Missing lines [11, 19]", "REQ-2 has no test case.", "REQ-5 has no test case.", "line 14: `subtotal > 10000` → `subtotal >= 10000`"], real = checks.flatMap((c) => c.gaps).join("\n").replaceAll(" -> ", " → "); for (const w of words) if (!real.includes(w)) throw new Error(`the gate never said: ${w}`);
  const gaps = words.map((w, i) => { const l = label(w.replaceAll("`", ""), 0.3, { mono: true, color: "#ffb3a6", glow: 1.25 }); l.at = back1 + i * 0.28; world.add(l.mesh); sound("whoosh", l.at, 0.22); return l; });
  const tag = source(hud, "Recorded run: what the gate measured on the first version");
  if (short) rig.at(S, [-3, 1, 14], [0, 0, 0]).at(slam, [0, 0.3, 15.5], [0, 0, 0]).at(slam + 1, [0.6, 0.2, 20.5], [0, 0.1, 0]).at(E, [2.2, 0.4, 20.6], [0.1, 0.1, 0]);
  else rig.at(S, [-5.5, 1.8, 11.5], [-0.8, 0.4, 0]).at(slam - 0.1, [-0.8, 0.4, 14.6], [0, 0, 0]).at(slam + 0.9, [0.4, 0.2, 21.5], [0, 0.1, 0]).at(says(1, 0.2), [1.6, 0.4, 20.6], [0.4, 0.1, 0]).at(says(1, 0.38), [5.0, 1.5, 11.6], [5.4, 0.9, 0]).at(says(1, 0.56), [5.4, -0.7, 11.2], [5.6, -0.6, 0]).at(back1 + 0.3, [3.4, 0.6, 19.8], [0.3, 0.1, 0]).at(E, [2.6, 0.2, 20.4], [0.1, 0, 0]);
  return (t) => {
    g.shut(t < slam - 0.22 ? 0.12 + 0.04 * Math.sin(t * 2) : mix(0.12, 1, into((t - slam + 0.22) / 0.22))); g.rotation.z = 0;
    const hot = go(t, slam, 0.2); g.pieces.forEach((p, i) => { const at = t0 + i * step, on = t > at, ok = checks[i].passed; p.set(on ? (ok ? C.good : C.bad) : "#52698f", on ? (ok ? 1.0 - 0.55 * hot : 1.6 + 0.6 * hot * Math.sin(t * 7)) + 1.6 * Math.exp(-(t - at) * 6) : 0.5); });
    labels.forEach((p) => { const k = go(t, p.at, 0.5, back); p.scale.setScalar(Math.max(0.001, k * (p.ok ? 0.98 : 1.3))); p.front.material.color.setScalar(p.ok ? 0.75 : 1.15); }); red.intensity = 190 * hot * (0.55 + 0.45 * Math.exp(-(t - slam) * 1.5)); behind.intensity = 60 * (1 - hot);
    gaps.forEach((l, i) => { const p = clamp((t - l.at) / 2.6), q = into(p) * 0.6 + p * 0.4; l.mesh.visible = p > 0 && p < 1; l.mesh.position.set(mix(0, (i % 2 ? 1 : -1) * 0.7, q), mix((2 - i) * 0.9, (2 - i) * 0.55, q), mix(0.6, 14.5, q)); l.opacity = Math.min(1, p * 8, (1 - p) * 5); });
    tag.style.opacity = span(t, slam + 0.6, E - 0.1, 0.5); look.fog = 0.012; look.fade = Math.max(1 - go(t, S, 0.25, clamp), go(t, E - 0.25, 0.25, clamp));
  };
}
export function open({ says, S, E, D, world, rig, look, sound, sparks }) {
  const checks = D.run.gate, g = gate(checks), go_ = says(0, 0.55); if (!checks.every((c) => c.passed)) throw new Error("the gate did not pass"); world.add(g); ground(world, -6.2, 110); dust(world, 420, 34, 91); lamp(world, "#dbe7ff", 170, -6, 8, 11); lamp(world, C.good, 60, 8, 2, 9);
  const sun = new T.Mesh(new T.CircleGeometry(30, 48), glowing("#fff8ea", 1.0, { fog: false })); sun.position.z = -14; world.add(sun); const beam = lamp(world, "#fff2d8", 0, 0, 0, 2.5);
  const t0 = S + 0.1, step = (go_ - t0 - 0.15) / checks.length; checks.forEach((c, i) => sound("tick", t0 + i * step, 0.55)); sound("unlock", go_ - 0.1, 0.9); sound("bloom", go_ + 0.05, 0.9);
  rig.at(S, [3.2, 0.8, 17], [0.2, 0, 0]).at(go_, [0.6, 0.2, 14.5], [0, 0, 0]).at(E - 1.15, [-0.9, 0.35, 11.2], [0, 0, -3]).at(E, [0, 0, 0.8], [0, 0, -10]);
  return (t) => { const x = go(t, go_, Math.min(1.5, E - go_ - 0.3), smooth); g.shut(1 - x); g.pieces.forEach((p, i) => { const at = t0 + i * step; p.set(t > at ? C.good : C.bad, t > at ? 1.4 + 2 * Math.exp(-(t - at) * 6) : 0.7); }); power(sun.material, 0.02 + 0.93 * x); beam.intensity = 70 * x; look.fog = 0.008; look.bloom = 0.5 + 0.25 * x; look.flash = go(t, E - 0.55, 0.5, clamp); look.fade = 1 - go(t, S, 0.2, clamp); };
}
