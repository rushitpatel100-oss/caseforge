import * as T from "three";
import { C, clamp, mix, smooth, out, into, back, go, span, seeded, tokens, drawCode, Sheet, label, panel, slab, metal, glowing, power, MONO, SANS } from "./core.js";

const V = (...a) => new T.Vector3(...a);
export const lamp = (world, color, strength, ...p) => { const l = new T.PointLight(color, strength, 0, 1.8); l.position.set(...p); world.add(l); return l; };
/** A dark floor that catches light, with a fine grid. */
export function ground(world, y = -2, size = 80, color = "#0d1420") {
  const m = new T.Mesh(new T.PlaneGeometry(size, size), new T.MeshStandardMaterial({ color, metalness: 0.75, roughness: 0.42 })); m.rotation.x = -Math.PI / 2; m.position.y = y; world.add(m); return m;
}
/** Dust that makes the camera's movement felt. */
export function dust(world, n = 260, size = 26, seed = 3, color = "#6f8fc4") {
  const R = seeded(seed), a = new Float32Array(n * 3); for (let i = 0; i < n * 3; i++) a[i] = (R() - 0.5) * size;
  const g = new T.BufferGeometry(); g.setAttribute("position", new T.BufferAttribute(a, 3));
  const p = new T.Points(g, new T.PointsMaterial({ color, size: 0.022, transparent: true, opacity: 0.55, depthWrite: false, blending: T.AdditiveBlending })); world.add(p); return p;
}
export const source = (hud, text, cls = "") => hud(`<i></i>${text}`, "", `source ${cls}`);
/** The model: a small bright mind with two turning rings. */
export function mind(color = C.blue, r = 0.34) {
  const g = new T.Group(), core = new T.Mesh(new T.IcosahedronGeometry(r * 0.62, 4), glowing(color, 2.1)), rings = [1, 1.35].map((k) => new T.Mesh(new T.TorusGeometry(r * k, r * 0.035, 10, 72), glowing(color, 1.3)));
  const light = new T.PointLight(color, 9, 0, 1.8); g.add(core, ...rings, light); g.core = core; g.light = light;
  g.turn = (t, on = 1) => { rings[0].rotation.set(t * 1.1, t * 0.7, 0); rings[1].rotation.set(-t * 0.6, t * 0.4, t * 0.9); const k = 1 + Math.sin(t * 5) * 0.05 * on; core.scale.setScalar(k * mix(0.6, 1, on)); light.intensity = 9 * on; };
  return g;
}
const SOURCE = (D) => D.run.source.split("\n");

/* ================= 1. One order, exactly one hundred dollars ================= */
export function cold({ L, says, S, E, D, world, rig, look, hud, sound, short }) {
  const T_ = { price: says(0, short ? 0.35 : 0.45), rule: short ? says(0, 0.45) : says(1, 0), off: short ? says(0, 0.6) : says(1, 0.75), full: short ? says(0, 0.78) : says(2, 0.35), green: short ? says(1, 0.45) : says(3, 0.55) };
  const total = "$" + (D.values[1][1] / 100).toFixed(2);
  const receipt = new Sheet(3, 4.6, { res: 300, side: T.DoubleSide, paint: (c, w, h, stamp = 0) => {
    const r = 300, R = seeded(4); c.fillStyle = "#e9e3d6"; c.beginPath(); c.moveTo(0, 0); for (let i = 0; i <= 24; i++) c.lineTo(w * i / 24, i % 2 ? 16 : 0); c.lineTo(w, h); for (let i = 24; i >= 0; i--) c.lineTo(w * i / 24, h - (i % 2 ? 16 : 0)); c.fill();
    for (let i = 0; i < 2600; i++) { c.fillStyle = `rgba(90,80,60,${R() * 0.06})`; c.fillRect(R() * w, R() * h, 2, 2); }
    const L = 0.28 * r, X = w - 0.28 * r, row = (y, a, b, px = 50, bold = 500, ink = "#23252b") => { c.fillStyle = ink; c.font = MONO(px, bold); c.textAlign = "left"; c.fillText(a, L, y * r); c.textAlign = "right"; c.fillText(b, X, y * r); };
    const line = (y) => { c.strokeStyle = "#8d877a"; c.setLineDash([10, 8]); c.lineWidth = 3; c.beginPath(); c.moveTo(L, y * r); c.lineTo(X, y * r); c.stroke(); c.setLineDash([]); };
    c.textAlign = "center"; c.fillStyle = "#23252b"; c.font = MONO(66, 700); c.fillText("ORDER", w / 2, 0.68 * r); line(0.92);
    row(1.3, "1 item", "$100.00"); line(1.6); row(2.0, "Subtotal", "$100.00"); row(2.4, "Discount", "$0.00"); row(2.8, "Shipping", "$0.00"); line(3.05); row(3.5, "TOTAL", total, 74, 700);
    if (stamp > 0) { c.save(); c.globalAlpha = stamp; c.strokeStyle = "#d62f2f"; c.lineWidth = 9; c.beginPath(); c.ellipse(2.12 * r, 3.42 * r, 0.86 * r, 0.32 * r, -0.05, 0.2, 0.2 + 6.1 * stamp); c.stroke(); c.restore(); }
  } });
  receipt.mesh.geometry = new T.PlaneGeometry(3, 4.6, 24, 48); const base = receipt.mesh.geometry.attributes.position.array.slice();
  receipt.material.dispose(); const paper = new T.MeshStandardMaterial({ map: receipt.texture, side: T.DoubleSide, roughness: 0.95, transparent: true }); receipt.mesh.material = paper; world.add(receipt.mesh); receipt.draw("0");
  ground(world, -2.75, 60); dust(world, 220, 18);
  const key = lamp(world, "#ffe2bd", 60, 3.2, 3.2, 5); lamp(world, "#3a62ff", 40, -6, 1, -3); const red = lamp(world, "#ff2a2a", 0, 2, -1.6, 2.4);
  // The promise, as a sign behind the order.
  const sign = new T.Group(), a = label("10% OFF", 1.5, { weight: 800, color: "#ffb877", glow: 0 }), b = label("orders of $100.00 or more", 0.46, { color: "#ffd9b0", glow: 0 }); b.mesh.position.y = -1.15; sign.add(a.mesh, b.mesh); sign.position.set(-5.4, 0.9, -3.2); sign.rotation.y = 0.2; world.add(sign); const glow = lamp(world, "#ff8a3c", 0, -4, 0.6, -2.4);
  // And every test is green: the pytest line is a recording of that very test.
  const row = new T.Group(); row.position.set(4.1, -0.4, -1.6); row.rotation.y = -0.34; world.add(row);
  const test = panel(5.4, 2.5, { res: 220, paint: (c, w, h, n = 1) => { c.fillStyle = "#0a101b"; c.fillRect(0, 0, w, h); drawCode(c, tokens("def test_discount():\n    assert order_total([(10000, 1)]) == 10000"), 60, 105, 39, {}); c.font = MONO(42); c.fillStyle = "#5f7396"; c.fillText("$ pytest test_agrees.py", 60, 330); if (n > 1) { c.font = MONO(58, 700); c.fillStyle = "#3fdc97"; c.fillText("1 passed", 60, 445); } } }); row.add(test);
  const lampG = lamp(world, C.good, 0, 4, 0, 1.4);
  const tag = source(hud, "Example test, really run against the sample code");
  sound("print", S + 0.6, 0.5); sound("tick", T_.price, 0.5); sound("neon", T_.off - 0.15, 0.7); sound("low", T_.full, 0.8); sound("pass", T_.green, 0.8);
  rig.at(S, [0.9, 1.9, 3.1], [0.35, 0.75, 0]).at(T_.price + 0.6, [0.5, 0.2, 4.4], [0.1, 0.1, 0]).at(T_.rule + 0.4, [0.0, 0.2, 5.9], [-0.4, 0.1, 0]).at(T_.off + 0.5, [-1.5, 0.4, 9.4], [-2.5, 0.25, -1])
    .at(T_.full - 0.5, [-1.5, 0.25, 8.9], [-2.5, 0.2, -1]).at(T_.full + 0.7, [1.2, -0.95, 3.3], [0.45, -1.2, 0]).at(Math.max(T_.full + 1.1, T_.green - 0.9), [1.0, -0.9, 3.4], [0.45, -1.15, 0]).at(T_.green + 0.7, [2.7, 0.1, 8.0], [2.9, -0.3, -0.6]).at(E, [3.2, -0.2, 5.6], [3.8, -0.5, -1.4]);
  return (t) => {
    const p = receipt.mesh.geometry.attributes.position, in_ = go(t, S, 2.4, smooth);
    for (let i = 0; i < p.count; i++) { const x = base[i * 3], y = base[i * 3 + 1]; p.array[i * 3 + 2] = Math.sin(y * 1.1 + t * 0.7) * 0.06 + 0.05 * (y + 2.3) ** 2 * 0.12 + Math.cos(x * 0.9 + t * 0.5) * 0.05; }
    p.needsUpdate = true; receipt.mesh.geometry.computeVertexNormals(); receipt.mesh.position.y = mix(2.4, 0, in_) ; receipt.mesh.rotation.z = Math.sin(t * 0.5) * 0.012;
    const f = clamp((t - T_.off) / 0.9), flicker = f <= 0 ? 0 : f >= 1 ? 1 : [0.9, 0.1, 0.7, 0.05, 1, 0.4, 1][Math.floor(f * 6.99)];
    for (const s of [a, b]) s.material.color.setScalar(0.05 + 1.5 * flicker); glow.intensity = 34 * flicker;
    const s = go(t, T_.full, 0.7, smooth); receipt.draw("s" + s.toFixed(2), s); red.intensity = 14 * s * (1 - go(t, T_.green - 0.4, 0.8)); key.intensity = mix(60, 26, s);
    const g = go(t, T_.green, 0.35); test.front.draw(g > 0.5 ? 2 : 1, g > 0.5 ? 2 : 1); test.visible = t > T_.full + 0.9; test.position.y = mix(-3.4, 0, go(t, T_.green - 1.2, 1.1)); lampG.intensity = 34 * g * (1 + 0.6 * Math.exp(-(t - T_.green) * 4));
    tag.style.opacity = span(t, T_.green - 0.4, E - 0.1, 0.4); look.fade = go(t, E - 0.28, 0.28, clamp);
  };
}

/* ================= 2. A test that only mirrors the code ================= */
export function mirror({ says, S, E, world, rig, look, sound, sparks }) {
  const code = "if subtotal > 10_000:\n    subtotal -= subtotal // 10", test = "assert order_total(\n    [(10000, 1)]) == 10000", at = says(0, 0.58), bug = says(0, 0.9), who = says(1, 0.1);
  const make = (rows, name) => (c, w, h, hot = 0, n = Infinity) => { c.fillStyle = "#0c1422"; c.fillRect(0, 0, w, h); c.fillStyle = "#7689ab"; c.font = SANS(36, 600); c.fillText(name, 62, 84); drawCode(c, rows, 62, 205, 50, { count: n });
    if (hot > 0) { c.globalAlpha = hot; c.strokeStyle = "#ff4b4b"; c.lineWidth = 6; const cw = 30.0; c.beginPath(); if (name === "the code") c.roundRect(62 + cw * 11.6, 152, cw * 1.9, 72, 12); else c.roundRect(62 + cw * 20.7, 230, cw * 5.7, 72, 12); c.stroke(); } };
  const A = panel(5.6, 1.9, { res: 200, paint: make(tokens(code), "the code") }), B = panel(5.6, 1.9, { res: 200, paint: make(tokens(test), "the test") });
  A.position.set(-3.5, 0.4, 0); A.rotation.y = 0.42; B.position.set(3.5, 0.4, 0); B.rotation.y = -0.42; world.add(A, B);
  const glass = new T.Mesh(new T.PlaneGeometry(4.4, 4.4), new T.MeshPhysicalMaterial({ color: "#7fa8e8", metalness: 0.2, roughness: 0.05, transparent: true, opacity: 0.12, side: T.DoubleSide })); glass.rotation.y = Math.PI / 2; glass.position.set(0, 0.4, 0); world.add(glass);
  const rim = new T.Mesh(new T.TorusGeometry(2.25, 0.028, 8, 96), glowing(C.blue, 1.6)); rim.rotation.y = Math.PI / 2; rim.position.y = 0.4; world.add(rim);
  ground(world, -1.9); dust(world, 300, 20, 8); lamp(world, C.blue, 40, 0, 3.4, 2.6); const red = lamp(world, C.bad, 0, -2.4, 0.6, 2.2), red2 = lamp(world, C.bad, 0, 2.6, 0.6, 2.2); lamp(world, "#ffb27a", 24, -7, 2, 4);
  // Characters of the code fly through the glass and settle as the test.
  const bits = [], R = seeded(12), chars = "subtotal>10_000=10000if".split("");
  for (let i = 0; i < 70; i++) { const s = label(chars[i % chars.length], 0.2, { mono: true, color: i % 5 ? "#8fc0ff" : "#ffb469", glow: 1.8, res: 160 }); s.from = V(-5.2 + R() * 3.6, 0.1 + R() * 0.8, 0.5 + R() * 0.3); s.to = V(1.7 + R() * 3.6, 0.1 + R() * 0.8, 0.5); s.at = at + R() * 1.5; s.up = (R() - 0.3) * 1.6; world.add(s.mesh); bits.push(s); }
  const tick = new T.Group(), disc = new T.Mesh(new T.CylinderGeometry(0.42, 0.42, 0.09, 48), metal("#0f3d2a", 0.35, { emissive: C.good, emissiveIntensity: 0.9 })); disc.rotation.x = Math.PI / 2; const shape = new T.Mesh(new T.TubeGeometry(new T.CatmullRomCurve3([V(-0.18, 0.01, 0), V(-0.05, -0.13, 0), V(0.2, 0.16, 0)], false, "catmullrom", 0), 40, 0.038, 8), glowing("#eafff4", 2.4)); shape.position.z = 0.07; tick.add(disc, shape); tick.position.set(5.2, 1.62, 1.05); tick.rotation.y = -0.42; world.add(tick); const g = lamp(world, C.good, 0, 5.2, 1.4, 2);
  sound("whoosh", at, 0.6); sound("low", bug, 0.7); sound("pass", bug + 0.75, 0.6); sound("rise", who - 0.5, 0.8);
  rig.at(S, [-4.4, 0.5, 6.2], [-3.4, 0.35, 0]).at(at, [-1.6, 0.9, 9.6], [-1.3, 0.3, 0]).at(bug, [0.6, 0.7, 11.2], [0.1, 0.3, 0]).at(who - 0.2, [2.4, 1.0, 7.4], [3.0, 0.5, 0]).at(E - 0.1, [4.4, 1.62, 2.9], [5.2, 1.62, 1.0]);
  return (t) => {
    const hot = go(t, bug, 0.4), n = Math.round(clamp((t - at - 0.9) / 1.5) * 47); A.front.draw(`${hot.toFixed(2)}`, hot); B.front.draw(`${n}|${hot.toFixed(2)}`, go(t, bug + 0.35, 0.4), n);
    for (const s of bits) { const p = clamp((t - s.at) / 1.15), q = smooth(p); s.mesh.position.lerpVectors(s.from, s.to, q); s.mesh.position.y += Math.sin(q * Math.PI) * s.up; s.mesh.position.z += Math.sin(q * Math.PI) * 0.9; s.mesh.rotation.y = q * Math.PI * 2; s.opacity = Math.sin(p * Math.PI) ** 0.6; }
    B.position.y = mix(-0.6, 0.4, go(t, at, 1)); rim.material.color.copy(rim.material.base).multiplyScalar(1 + 1.6 * span(t, at, at + 2.4, 0.4));
    red.intensity = 18 * hot; red2.intensity = 18 * go(t, bug + 0.35, 0.4); const k = go(t, bug + 0.75, 0.45, back); tick.scale.setScalar(Math.max(0.001, k)); g.intensity = 14 * clamp(k); tick.rotation.z = Math.sin(t) * 0.02;
    look.fade = Math.max(1 - go(t, S, 0.35, clamp), go(t, E - 0.5, 0.45, clamp));
  };
}

/* ================= 3. The name, forged ================= */
/** The mark of CaseForge as two hot bars and a check. `heat` is 1 when it glows and 0 when it is cold. */
export function emblem() {
  const g = new T.Group(), tube = (pts, r, m) => new T.Mesh(new T.TubeGeometry(new T.CatmullRomCurve3(pts, false, "catmullrom", 0.02), 160, r, 14), m);
  const side = (s) => { const p = []; const c = (x, y) => V(s * x, y, 0); p.push(c(0.36, 1), c(0.66, 1)); for (let i = 0; i <= 8; i++) { const a = Math.PI / 2 * (1 - i / 8); p.push(c(0.66 + 0.34 * Math.cos(a), 0.66 + 0.34 * Math.sin(a))); } for (let i = 0; i <= 8; i++) { const a = -Math.PI / 2 * (i / 8); p.push(c(0.66 + 0.34 * Math.cos(a), -0.66 + 0.34 * Math.sin(a))); } p.push(c(0.36, -1)); return p; };
  const frame = new T.MeshStandardMaterial({ color: "#3f8ff0", metalness: 0.75, roughness: 0.28, emissive: "#ff6a1f" }), check = new T.MeshStandardMaterial({ color: "#2fcf88", metalness: 0.6, roughness: 0.3, emissive: "#ff6a1f" });
  const l = tube(side(-1), 0.11, frame), r = tube(side(1), 0.11, frame), k = tube([V(-0.48, -0.04, 0), V(-0.13, -0.42, 0), V(0.55, 0.42, 0)], 0.135, check); g.add(l, r, k);
  for (const p of [[-0.36, 1], [0.36, 1], [-0.36, -1], [0.36, -1]]) { const b = new T.Mesh(new T.SphereGeometry(0.11, 16, 12), frame); b.position.set(p[0], p[1], 0); g.add(b); }
  for (const p of [[-0.48, -0.04], [0.55, 0.42]]) { const b = new T.Mesh(new T.SphereGeometry(0.135, 16, 12), check); b.position.set(p[0], p[1], 0); g.add(b); }
  Object.assign(g, { left: l, right: r, tick: k });
  g.heat = (a, b = a) => { for (let [m, x, cool] of [[frame, a, "#0d3f86"], [check, b, "#0b6b42"]]) { x = clamp(x); m.home ??= m.color.clone(); m.color.set("#1a0d06").lerp(m.home, (1 - x) ** 2.5); if (x > 0.12) { m.emissive.set("#ff4a0c").lerp(new T.Color("#ffb45a"), clamp(x * 1.6 - 0.6)); m.emissiveIntensity = 3.4 * (x - 0.12) / 0.88; } else { m.emissive.set(cool); m.emissiveIntensity = 0.75 * (1 - x / 0.12); } } };
  return g;
}
export function title({ says, S, E, world, rig, look, sound, sparks, short }) {
  const hit = [0, 0.62, 1.24].map((x) => S + 0.45 + x * (short ? 0.62 : 1)), name = says(0, short ? 0.02 : 0.35), trial = short ? says(0, 0.72) : says(1, 0.55);
  const logo = emblem(); logo.position.set(0, 1.05, 0); world.add(logo);
  const word = label("CaseForge", 1.25, { weight: 750, spacing: -0.03, glow: 0.86, res: 300 }); word.mesh.position.set(0, -0.95, 0.2); world.add(word.mesh);
  ground(world, -1.75, 60, "#141a24"); dust(world, 260, 16, 5, "#ff9a5a"); const fire = lamp(world, "#ff7a2a", 0, 0, 0.6, 2.4); lamp(world, "#4d8dff", 26, -5, 3, 4); lamp(world, "#4d8dff", 16, 6, 4, -2);
  hit.forEach((h, i) => { sound("anvil", h, [0.8, 0.9, 1][i]); sparks.burst(h, [[-1, 0.4, 0.1], [1, 1.5, 0.1], [0, 0.8, 0.1]][i], 520, "#ff9238", { speed: 6.5, life: 1.3, size: 0.8 }); sparks.burst(h, [[-1, 0.4, 0.1], [1, 1.5, 0.1], [0, 0.8, 0.1]][i], 90, "#fff0d0", { speed: 9, life: 0.5, size: 1 }); });
  rig.shakes = hit.map((t, i) => ({ t, power: 0.8 + i * 0.3 })); sound("impact", trial, 0.7); rig.shakes.push({ t: trial, power: 1 });
  // On trial: a row of cold beams lights the name from above.
  const beams = Array.from({ length: 7 }, (_, i) => { const m = new T.Mesh(new T.CylinderGeometry(0.12, 0.75, 9, 24, 1, true), new T.ShaderMaterial({ transparent: true, depthWrite: false, side: T.DoubleSide, blending: T.AdditiveBlending, uniforms: { o: { value: 0 } }, vertexShader: "varying vec2 u; varying vec3 n, e; void main(){ u=uv; n=normalize(normalMatrix*normal); vec4 m=modelViewMatrix*vec4(position,1.); e=normalize(-m.xyz); gl_Position=projectionMatrix*m; }", fragmentShader: "uniform float o; varying vec2 u; varying vec3 n, e; void main(){ float a=pow(u.y,1.6)*pow(abs(dot(normalize(n),normalize(e))),2.2)*o; gl_FragColor=vec4(vec3(.45,.68,1.)*a,1.); }" })); m.position.set((i - 3) * 1.9, 2.7, -1.5); world.add(m); return m; });
  rig.at(S, [-1.7, 0.9, 3.0], [-0.6, 0.9, 0]).at(hit[1] + 0.1, [1.9, 1.5, 3.3], [0.5, 1.1, 0]).at(hit[2], [0.5, 0.9, 4.4], [0, 0.9, 0]).at(name + 0.8, [0, 0.35, 8.2], [0, 0.2, 0]).at(E, [0.5, 0.3, 7.3], [0.1, 0.2, 0]);
  return (t) => {
    const cool = (h) => t < h ? 0 : Math.exp(-(t - h) * 0.75); logo.left.visible = t > hit[0]; logo.right.visible = t > hit[1]; logo.tick.visible = t > hit[2]; logo.children.slice(3).forEach((b, i) => { b.visible = t > hit[i === 4 || i === 5 ? 2 : i % 2]; });
    logo.heat(Math.max(cool(hit[0]) * (t < hit[1] ? 1 : 0), cool(hit[1])), cool(hit[2])); fire.intensity = 5 + 90 * Math.max(...hit.map((h) => (t < h ? 0 : Math.exp(-(t - h) * 3.2)))) + 14 * cool(hit[2]);
    word.opacity = go(t, name, 0.7); word.mesh.position.y = mix(-1.2, -0.95, go(t, name, 0.9)); logo.rotation.y = mix(-0.35, 0, go(t, S, 3, smooth)) + Math.sin(t * 0.6) * 0.05;
    beams.forEach((b, i) => { b.material.uniforms.o.value = 0.5 * go(t, trial + Math.abs(i - 3) * 0.09, 0.12); });
    look.bloom = 0.6; look.fade = Math.max(1 - go(t, S, 0.3, clamp), go(t, E - 0.35, 0.35, clamp));
  };
}

/* ================= the code as a monolith, with shutters over its body ================= */
export function monolith(D, { h = 7.2, w = 8.4, res = 170, px = 27 } = {}) {
  const rows = tokens(D.run.source.trimEnd()), n = rows.length, g = new T.Group(), body = slab(w + 0.4, h + 0.4, 0.7, 0.1, metal("#1a2538", 0.4)); body.position.z = -0.02; g.add(body);
  const y0 = 0.55, step = (h - 0.9) / (n - 1);
  const face = new Sheet(w, h, { res, paint: (c, W, H, marks = {}) => { c.fillStyle = "#0b1320"; c.fillRect(0, 0, W, H);
    rows.forEach((r, i) => { const y = (y0 + i * step) * res, m = marks[i + 1]; if (m) { c.fillStyle = m; c.globalAlpha = 0.24; c.fillRect(0, y - px * 1.02, W, px * 1.45); c.globalAlpha = 1; c.fillRect(0, y - px * 1.02, 8, px * 1.45); }
      c.font = MONO(px * 0.8); c.fillStyle = "#4d5d7c"; c.textAlign = "right"; c.fillText(i + 1, 62, y); c.textAlign = "left"; drawCode(c, [r], 92, y, px, {}); }); } });
  face.mesh.position.z = 0.02; g.add(face.mesh); face.draw("plain");
  g.y = (line) => h / 2 - y0 - (line - 1) * step + px / res * 0.33; g.face = face; g.w = w; g.h = h;
  // The body of the function is everything after its docstring.
  const first = rows.findIndex((r) => r.map((x) => x[0]).join("").includes('"""Return')) + 2, blades = [];
  for (let i = first; i <= n; i += 2) { const b = new T.Mesh(new T.BoxGeometry(w + 0.42, step * 2 * 0.985, 0.12), metal("#2c3b55", 0.33)); b.home = g.y(i) - step / 2; b.position.set(0, b.home, 0.12); g.add(b); blades.push(b); }
  /** 0 is open, 1 is closed. */
  g.shut = (f) => blades.forEach((b, i) => { const x = clamp(f(i / blades.length)); b.visible = x > 0.001; b.rotation.x = (1 - x) * 1.5; b.position.z = 0.1 + (1 - x) * 0.55; b.scale.y = Math.max(0.02, x); b.position.y = b.home + (1 - x) * step * 0.9; });
  return g;
}
const RULES = (D) => D.run.requirements;

/* ================= 4. It covers its eyes ================= */
export function blind({ says, S, E, D, world, rig, look, sound, sparks }) {
  const shut = says(0, 0.06), dark = says(0, 0.33), rules = says(0, 0.62), outline = says(0, 0.83);
  const m = monolith(D); m.position.set(-3.0, 0.6, 0); m.rotation.y = 0.3; m.scale.setScalar(0.84); world.add(m); ground(world, -3.2); dust(world, 300, 24, 21);
  const key = lamp(world, "#cfe0ff", 90, -1, 4, 6), rim = lamp(world, C.blue, 36, -8, 3, -3); const warm = lamp(world, "#ffc890", 0, 4, 1.5, 4);
  const cards = D.run.requirements.map((r, i) => { const text = r.text, p = panel(4.3, 1.02, { res: 220, body: "#33291d", paint: (c, w, h) => { c.fillStyle = "#1e1912"; c.fillRect(0, 0, w, h); c.fillStyle = "#ffb469"; c.font = MONO(36, 700); c.fillText(r.id, 40, 62); c.fillStyle = "#f4ead9"; c.font = SANS(31, 500); let line = "", y = 108; for (const word of text.split(" ")) { if (c.measureText(line + word).width > w - 90) { c.fillText(line, 40, y); y += 42; line = ""; } line += word + " "; } c.fillText(line, 40, y); } });
    p.home = V(3.3 + Math.sin(i * 0.9) * 0.18, 2.75 - i * 1.16, 0.6 + Math.cos(i * 1.2) * 0.25); p.rotation.y = -0.26; world.add(p); return p; });
  const brain = mind(); brain.position.set(0.75, 0.6, 2.1); world.add(brain);
  const wire = panel(5.2, 0.62, { res: 220, paint: (c, w, h) => { c.fillStyle = "#0b1a30"; c.fillRect(0, 0, w, h); drawCode(c, tokens("def order_total(items, coupon=None) -> int"), 40, 84, 40, {}); } }); world.add(wire);
  const N = 10; for (let i = 0; i < N; i++) sound("shutter", shut + 0.75 * i / N, 0.35); sound("lock", shut + 0.95, 0.9); cards.forEach((_, i) => sound("slide", rules + i * 0.11, 0.35)); sound("tick", outline, 0.6);
  // Words stream from the rules into the mind.
  const motes = new T.Group(), R = seeded(9); for (let i = 0; i < 90; i++) { const b = new T.Mesh(new T.SphereGeometry(0.022, 6, 5), glowing("#ffc58a", 2)); b.k = [R(), Math.floor(R() * 5), R() - 0.5, R()]; motes.add(b); } world.add(motes);
  rig.shakes = [{ t: shut + 0.95, power: 0.7 }];
  rig.at(S, [-3.6, 1.6, 5.4], [-2.9, 0.9, 0]).at(shut + 0.7, [-2.7, 0.8, 10.4], [-2.6, 0.5, 0]).at(rules - 0.2, [-0.8, 0.6, 12.6], [-0.7, 0.35, 0]).at(outline, [-0.2, 0.9, 13.2], [-0.4, 0.4, 0]).at(E, [0.9, 0.8, 11.6], [0.1, 0.45, 0.5]);
  return (t) => {
    m.shut((x) => go(t, shut + x * 0.75, 0.28, smooth)); const d = go(t, dark - 0.6, 1.1, smooth); key.intensity = mix(90, 16, d); warm.intensity = 46 * go(t, rules, 1);
    m.face.material.color.setScalar(mix(1, 0.25, d));
    cards.forEach((c, i) => { const p = go(t, rules + i * 0.11, 0.8, back); c.position.set(mix(9, c.home.x, p), c.home.y, c.home.z); c.visible = t > rules + i * 0.11; });
    const b = go(t, dark - 0.2, 0.9); brain.scale.setScalar(Math.max(0.001, b * 1.15)); brain.turn(t, b);
    const o = go(t, outline, 0.9, smooth); wire.visible = o > 0; wire.position.set(mix(-2.7, -2.2, o), mix(m.y(7) + 0.6, 1.9, o), mix(0.2, 1.9, o)); wire.rotation.y = 0.3; wire.scale.setScalar(mix(0.8, 0.86, o));
    motes.children.forEach((s) => { const [a, i, y, z] = s.k, p = (t * 0.55 + a) % 1, on = t > rules + 0.8 + a, c = cards[i].home; s.visible = on; const q = into(p) * 0.5 + p * 0.5; s.position.set(mix(c.x - 2, 0.75, q), mix(c.y + y * 0.6, 0.6, q) + Math.sin(q * 3.14) * 0.3 * y, mix(c.z + 0.3, 2.1, q) + z * 0.2 * (1 - q)); });
    look.fade = 1 - go(t, S, 0.35, clamp);
  };
}

/* ================= 5. The edge: the rule as a cliff ================= */
export function edge({ says, S, E, D, world, rig, look, sound, sparks, hud }) {
  // The real rule: what the requirements ask for, for one item of each price. Height is what the customer pays.
  const X = (cents) => (cents - 10000) / 1000 * 2.1, Y = (c) => (c - 9000) / 1000 * 1.5, required = (c) => (c >= 10000 ? c - Math.floor(c / 10) : c);
  const solid = (from, to, color, hot) => { const s = new T.Shape(); s.moveTo(X(from), -4); s.lineTo(X(from), Y(required(from))); s.lineTo(X(to), Y(to >= 10000 && from < 10000 ? to : required(to))); s.lineTo(X(to), -4); const g = new T.ExtrudeGeometry(s, { depth: 3.2, bevelEnabled: false }); g.translate(0, 0, -1.6); const m = new T.Mesh(g, metal(color, 0.5)); world.add(m);
    const l = new T.Mesh(new T.CylinderGeometry(0.035, 0.035, Math.hypot(X(to) - X(from), Y(to >= 10000 && from < 10000 ? to : required(to)) - Y(required(from))), 8), glowing(hot, 1.7)); const a = V(X(from), Y(required(from)), 1.61), b = V(X(to), Y(to >= 10000 && from < 10000 ? to : required(to)), 1.61); l.position.lerpVectors(a, b, 0.5); l.quaternion.setFromUnitVectors(V(0, 1, 0), b.clone().sub(a).normalize()); world.add(l); return m; };
  solid(6000, 10000, "#3a5580", C.blue); solid(10000, 14000, "#2a6a55", C.good);
  const wall = new T.Mesh(new T.PlaneGeometry(3.2, Y(10000) - Y(9000)), new T.MeshBasicMaterial({ color: "#ffb060", transparent: true, opacity: 0.0, side: T.DoubleSide })); wall.rotation.y = Math.PI / 2; wall.position.set(0.012, (Y(10000) + Y(9000)) / 2, 0); world.add(wall);
  const put = (text, size, x, y, z, more) => { const s = label(text, size, more); s.mesh.position.set(x, y, z); world.add(s.mesh); return s; };
  const a = put("full price", 0.5, -2.6, -1.75, 1.66, { color: "#cfe0ff" }), b = put("10% off", 0.5, 2.6, -0.1, 1.66, { color: "#bff5da" }), mark = put("$100.00", 0.52, 0, -2.6, 1.72, { color: "#ffd9a8", mono: true, weight: 700 });
  const edgeLine = new T.Mesh(new T.BoxGeometry(0.03, 3.7, 0.03), glowing("#ffb060", 1.1)); edgeLine.position.set(0, -0.35, 1.62); world.add(edgeLine);
  const brain = mind(C.blue, 0.36); world.add(brain); dust(world, 320, 26, 31); lamp(world, "#bcd3ff", 90, -4, 7, 6); lamp(world, "#ffb27a", 50, 6, 5, 5); const under = lamp(world, "#ff9a4a", 0, 0.8, 1, 0);
  const t0 = says(0, 0.12), brink = says(0, 0.44), below = says(0, 0.64), exact = says(0, 0.86);
  // Two answers, set down as pins with the genuine worked-out values.
  const pins = [[9999, below, "$99.99", "→ $99.99", "#cfe0ff"], [10000, exact, "$100.00", "→ $90.00", "#bff5da"]].map(([c, at, l, r, color], i) => { const g = new T.Group(), post = new T.Mesh(new T.CylinderGeometry(0.03, 0.03, 1.1, 10), glowing(color, 1.5)), head = new T.Mesh(new T.SphereGeometry(0.11, 20, 14), glowing(color, 2)), p = panel(2.5, 0.92, { res: 230, paint: (k, w, h) => { k.fillStyle = "#0d1626"; k.fillRect(0, 0, w, h); k.fillStyle = "#9fb0cc"; k.font = MONO(50, 600); k.fillText(l, 40, 82); k.fillStyle = color; k.font = MONO(74, 700); k.fillText(r, 40, 168); } }); post.position.y = 0.55; head.position.y = 0; p.position.set(i ? 1.35 : -1.35, i ? 2.5 : 1.55, 0); if (i) { post.scale.y = 2.2; post.position.y = 1.21; } g.add(post, head, p); g.at = at; g.position.set(i ? 0.09 : -0.09, i ? Y(9000) : Y(9999), 1.1); world.add(g); sound("pin", at, 0.8); sparks.burst(at, [g.position.x, g.position.y, 1.1], 90, color, { speed: 2.6, life: 0.8, size: 0.7 }); return g; });
  const tag = source(hud, "REQ-3 of the sample project, worked out from the text alone"); sound("whoosh", t0, 0.5); sound("tension", brink - 0.6, 0.6);
  rig.at(S, [-10, 2.6, 11], [-5, -1.2, 0]).at(t0 + 1.6, [-7, 3.4, 12.2], [-1.8, 0.1, 0]).at(brink + 0.5, [-3.6, 4.2, 8.6], [-0.3, 1.2, 0]).at(below + 0.3, [-2.6, 3.2, 8.2], [-0.5, 1.9, 0.8]).at(exact + 0.4, [1.4, 3.0, 9.4], [0.3, 1.6, 0.8]).at(E, [2.4, 2.8, 12.4], [0.1, 0.8, 0.5]);
  return (t) => {
    const walk = [[S, 6400], [t0 + 0.8, 7900], [brink + 0.2, 9650], [below, 9990], [below + 0.9, 9990], [exact, 10000]]; let c = walk.at(-1)[1]; for (let i = 1; i < walk.length; i++) if (t < walk[i][0]) { c = mix(walk[i - 1][1], walk[i][1], smooth((t - walk[i - 1][0]) / (walk[i][0] - walk[i - 1][0]))); break; }
    const drop = go(t, exact - 0.35, 0.4, into); brain.position.set(X(c) + 0.55 * go(t, exact + 0.2, 1, smooth), mix(Y(Math.min(c, 9999)) + 0.95, Y(9000) + 0.95, drop) + Math.sin(t * 2.2) * 0.05, -0.2); brain.turn(t); brain.rotation.z = -Math.sin(clamp((t - brink) / 1.2) * Math.PI) * 0.3;
    wall.material.opacity = 0.5 * go(t, brink, 0.6); under.intensity = 26 * go(t, brink, 0.6); power(edgeLine.material, 0.5 + 1.2 * go(t, brink, 0.4));
    pins.forEach((p) => { const k = go(t, p.at - 0.12, 0.5, back); p.scale.setScalar(Math.max(0.001, k)); }); tag.style.opacity = span(t, t0, E - 0.1, 0.5); look.fade = 0; look.fog = 0.028;
  };
}

/* ================= 6. The lights come on: nine answers against the code ================= */
export function compare({ says, S, E, D, world, rig, look, sound, sparks, hud }) {
  const checks = D.run.requirements_check, lights = says(0, 0.3), eight = says(0, 0.52), one = says(0, 0.88), second = says(1, 0.1), same = says(1, 0.86);
  const m = monolith(D); m.position.set(6.6, 0.5, -2.6); m.rotation.y = -0.3; m.scale.setScalar(0.84); world.add(m); ground(world, -3.2); dust(world, 260, 24, 41); const key = lamp(world, "#dfe9ff", 6, 3, 4, 6); lamp(world, C.blue, 40, -7, 4, 4); const red = lamp(world, C.bad, 0, 0, 0, 3);
  const short = (v) => v.replace("raises ", "").replace("returns ", "");
  const bad = checks.findIndex((c) => c.verdict === "conflict"), tiles = checks.map((k, i) => { const p = panel(5.0, 0.62, { res: 210, paint: (c, w, h, state = 0) => { c.fillStyle = state === 1 ? "#0f2b22" : state === 2 ? "#3a1418" : "#101a2b"; c.fillRect(0, 0, w, h); drawCode(c, tokens(k.example.call), 34, 82, 34, {}); c.textAlign = "right"; c.font = MONO(38, 700); c.fillStyle = "#ffd9a8"; c.fillText(k.example.expected, w - 34, 82); c.textAlign = "left"; } }); p.position.set(-3.6, 3.3 - i * 0.78, 0); p.rotation.y = 0.24; p.at = i === bad ? one : eight + (i > bad ? i - 1 : i) * 0.13; world.add(p);
    const from = V(-1.15, p.position.y, 0.0), to = V(1.35, p.position.y * 0.95, 0.4), beam = new T.Mesh(new T.CylinderGeometry(0.014, 0.014, 1, 8), glowing(i === bad ? C.bad : C.good, 2)); beam.a = from; beam.b = to; world.add(beam); p.beam = beam;
    const v = new Sheet(1.75, 0.5, { res: 220, paint: (c, w, h) => { c.fillStyle = i === bad ? "#4a1519" : "#0f2b22"; c.beginPath(); c.roundRect(0, 0, w, h, 16); c.fill(); c.font = MONO(46, 700); c.fillStyle = i === bad ? "#ffb1b1" : "#bff5da"; c.textAlign = "center"; c.textBaseline = "middle"; c.fillText(short(k.actual), w / 2, h / 2 + 3); } }); v.mesh.position.copy(to).add(V(0.9, 0, 0.1)); world.add(v.mesh); p.value = v; sound(i === bad ? "wrong" : "tick", p.at, i === bad ? 0.9 : 0.5); if (i === bad) sparks.burst(p.at, [1.3, to.y, 0.5], 260, C.bad, { speed: 3.4, life: 1.1 }); return p; });
  const brain = mind("#ffb469", 0.4); world.add(brain); const Yb = tiles[bad].position.y;
  const note = panel(5.6, 1.5, { res: 220, body: "#33291d", paint: (c, w, h, n = 0) => { c.fillStyle = "#1e1912"; c.fillRect(0, 0, w, h); c.fillStyle = "#b59f82"; c.font = SANS(34, 600); c.fillText("second conversation", 46, 70); c.fillStyle = "#fff1dc"; c.font = MONO(38, 500); const text = checks[bad].example.working.slice(0, n), cutAt = checks[bad].example.working.indexOf(" Free"); c.fillText(text.slice(0, cutAt), 46, 160); c.fillText(text.slice(cutAt + 1), 46, 216); if (n >= checks[bad].example.working.length) { c.fillStyle = "#ffd9a8"; c.font = MONO(46, 700); c.fillText("= " + checks[bad].example.expected, 46, 296); } } }); world.add(note);
  sound("lights", lights, 0.9); sound("whoosh", second - 0.2, 0.5); sound("lock", same, 0.7); const tag = source(hud, "Recorded run: 9 expected results, 8 match, 1 differs");
  rig.at(S, [-4.6, 0.6, 6.4], [-3.3, 0.5, 0]).at(lights + 0.4, [0.2, 0.7, 15.2], [0.5, 0.2, 0]).at(one - 0.3, [0.1, 0.5, 14.0], [0.4, 0.2, 0]).at(one + 0.6, [-1.0, Yb + 0.4, 8.6], [-1.2, Yb + 0.1, 0]).at(second + 0.8, [-1.6, Yb + 0.3, 9.4], [-1.7, Yb - 0.5, 1]).at(same, [-1.6, Yb, 8.4], [-1.7, Yb - 0.6, 1]).at(E, [-1.0, Yb + 0.1, 9.6], [-1.2, Yb - 0.4, 0.6]);
  return (t) => {
    const on = go(t, lights, 0.25, clamp) * (t < lights + 0.32 && t > lights + 0.12 ? 0.25 : 1); key.intensity = mix(6, 110, on); m.shut((x) => 1 - go(t, lights + x * 0.35, 0.3, smooth)); m.face.material.color.setScalar(mix(0.25, 1, on)); m.face.draw(t > one ? "bad" : "plain", t > one ? { 14: "#ff4b4b" } : {});
    tiles.forEach((p, i) => { const k = go(t, S + 0.1 + i * 0.07, 0.6), hit = t > p.at; p.position.x = mix(-6, -3.6, k); p.front.draw(hit ? (i === bad ? 2 : 1) : 0, hit ? (i === bad ? 2 : 1) : 0); const q = go(t, p.at - 0.16, 0.2, clamp), e = p.beam.a.clone().lerp(p.beam.b, q), d = e.clone().sub(p.beam.a); p.beam.visible = q > 0; p.beam.position.copy(p.beam.a).addScaledVector(d, 0.5); p.beam.scale.set(1, Math.max(0.001, d.length()), 1); p.beam.quaternion.setFromUnitVectors(V(0, 1, 0), d.normalize()); p.value.opacity = go(t, p.at, 0.25); if (i !== bad) p.value.material.color.setScalar(1 - 0.6 * go(t, one + 0.2, 0.6)); const away = i > bad ? go(t, second - 0.5, 0.8, into) : 0; p.position.y = (p.y0 ??= p.position.y) - 7 * away; p.value.mesh.position.y = (p.y1 ??= p.value.mesh.position.y) - 7 * away; if (away > 0) p.beam.visible = false; power(p.beam.material, i === bad ? 1 + 0.5 * Math.sin(t * 9) : 1 - 0.7 * go(t, one, 0.6)); p.front.material.color.setScalar(i === bad ? 1.1 : 1 - 0.6 * go(t, one + 0.2, 0.6)); });
    red.position.set(0.6, Yb, 2.4); red.intensity = 26 * go(t, one, 0.3) * (1 - 0.6 * go(t, second, 1)); const b = go(t, second - 0.2, 0.9); brain.scale.setScalar(Math.max(0.001, b)); brain.turn(t, b); brain.position.set(mix(-5, -4.35, b), Yb - 1.15, 2.3);
    const n = go(t, second + 0.2, 0.7, back), len = checks[bad].example.working.length, chars = Math.round(clamp((t - second - 0.6) / (same - second - 0.7)) * len); note.visible = t > second + 0.2; note.position.set(-1.0, Yb - 1.15, 1.9); note.rotation.y = 0.05; note.scale.setScalar(Math.max(0.001, n * 0.92)); note.front.draw(chars, chars); tag.style.opacity = span(t, lights + 0.4, E - 0.1, 0.5);
    look.fade = Math.max(1 - go(t, S, 0.3, clamp), go(t, E - 0.3, 0.3, clamp));
  };
}
