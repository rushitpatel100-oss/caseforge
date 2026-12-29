// The parts every set is made of. Everything is a function of the time t, so any frame can be drawn on its own.
import * as T from "three";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { ShaderPass } from "three/addons/postprocessing/ShaderPass.js";

export const C = { ink: "#eef3fb", soft: "#9fb0cc", blue: "#5aa5ff", ember: "#ff7a2f", good: "#3fdc97", bad: "#ff4b4b", steel: "#3b4c68", paper: "#f3efe6" };
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const mix = (a, b, x) => a + (b - a) * x;
export const smooth = (x) => { x = clamp(x); return x * x * x * (x * (x * 6 - 15) + 10); };
export const out = (x) => 1 - (1 - clamp(x)) ** 3;
export const into = (x) => clamp(x) ** 3;
export const back = (x) => { x = clamp(x); return 1 + 2.4 * (x - 1) ** 3 + 1.4 * (x - 1) ** 2; };
/** 0 before `from`, 1 after `from + seconds`. */
export const go = (t, from, seconds = 0.6, f = out) => f((t - from) / seconds);
/** 1 between the two times, with soft edges. */
export const span = (t, from, to, fade = 0.5) => clamp((t - from) / fade) * clamp((to - t) / fade);
export const seeded = (n) => () => { n = (n + 0x6d2b79f5) | 0; let x = Math.imul(n ^ (n >>> 15), 1 | n); x = (x + Math.imul(x ^ (x >>> 7), 61 | x)) ^ x; return ((x ^ (x >>> 14)) >>> 0) / 2 ** 32; };

/* ---------- text and code as textures ---------- */
const TOKEN = /("""[\s\S]*?"""|"[^"\n]*"|'[^'\n]*')|(#.*)|(@[\w.]+)|\b(def|return|if|else|or|and|not|in|is|for|raise|import|from|with|assert|None|True|False)\b|\b(\d[\d_]*)\b|\b([a-z_]\w*)(?=\()/g;
const INK = { s: "#94dca0", c: "#7f8fab", d: "#ffd27a", k: "#c99bff", n: "#ffb469", f: "#7cc0ff" };
/** Python source as rows of [text, colour]. */
export function tokens(code) {
  const parts = []; let last = 0;
  for (const m of code.matchAll(TOKEN)) {
    if (m.index > last) parts.push([code.slice(last, m.index), "#dfe7f4"]);
    parts.push([m[0], INK[m[1] ? "s" : m[2] ? "c" : m[3] ? "d" : m[4] ? "k" : m[5] ? "n" : "f"]]); last = m.index + m[0].length;
  }
  parts.push([code.slice(last), "#dfe7f4"]);
  const rows = [[]];
  for (const [text, colour] of parts) text.split("\n").forEach((piece, i) => { if (i) rows.push([]); if (piece) rows.at(-1).push([piece, colour]); });
  return rows;
}
const MONO = (px, w = 500) => `${w} ${px}px "JetBrains Mono"`, SANS = (px, w = 600) => `${w} ${px}px Inter`;
export { MONO, SANS };

/** A flat surface that is painted with a 2D canvas. `w` and `h` are in world units, `res` is pixels per unit. */
export class Sheet {
  constructor(w, h, { res = 200, paint = null, glow = 1, opaque = false, side = T.FrontSide, fog = true } = {}) {
    Object.assign(this, { w, h, res, painter: paint, key: null });
    this.canvas = Object.assign(document.createElement("canvas"), { width: Math.round(w * res), height: Math.round(h * res) });
    this.c = this.canvas.getContext("2d");
    this.texture = new T.CanvasTexture(this.canvas);
    Object.assign(this.texture, { colorSpace: T.SRGBColorSpace, anisotropy: 8, generateMipmaps: true, minFilter: T.LinearMipmapLinearFilter });
    this.material = new T.MeshBasicMaterial({ map: this.texture, transparent: !opaque, side, fog, depthWrite: opaque });
    this.material.color.setScalar(glow);
    this.mesh = new T.Mesh(new T.PlaneGeometry(w, h), this.material);
    if (paint) this.draw("first");
  }
  /** Paint again, but only if `key` changed. */
  draw(key, ...args) {
    if (key === this.key) return; this.key = key;
    const { c, canvas } = this; c.save(); c.clearRect(0, 0, canvas.width, canvas.height); c.letterSpacing = "0.05px"; // any spacing turns ligatures off, so that >= stays two characters
    
    this.painter(c, canvas.width, canvas.height, ...args); c.restore(); this.texture.needsUpdate = true;
  }
  set opacity(x) { this.material.opacity = x; this.mesh.visible = x > 0.002; }
}
/** One line of text as a sheet that fits it. */
export function label(text, size, { color = C.ink, weight = 600, mono = false, align = "center", res = 260, glow = 1, spacing = 0, fog = true } = {}) {
  const px = size * res, font = mono ? MONO(px, weight) : SANS(px, weight), probe = document.createElement("canvas").getContext("2d");
  probe.font = font; probe.letterSpacing = `${spacing * px}px`;
  const w = probe.measureText(text).width / res + size * 0.5, s = new Sheet(w, size * 1.6, { res, glow, fog, paint: (c, W, H) => {
    c.font = font; c.letterSpacing = `${spacing * px || 0.05}px`; c.fillStyle = color; c.textBaseline = "middle"; c.textAlign = "center"; c.fillText(text, W / 2, H / 2); } });
  if (align === "left") s.mesh.geometry.translate(w / 2 - size * 0.25, 0, 0);
  if (align === "right") s.mesh.geometry.translate(-w / 2 + size * 0.25, 0, 0);
  return s;
}
/** Draws rows of code. `count` characters are visible, `mark(row, column, text)` may give another colour. */
export function drawCode(c, rows, x, y, px, { count = Infinity, lead = 1.55, numbers = false, dim = 1, cursor = false } = {}) {
  c.font = MONO(px); c.textBaseline = "alphabetic"; c.textAlign = "left"; const cw = c.measureText("0").width; let left = count, cx = x, cy = y;
  rows.forEach((row, i) => {
    cy = y + i * px * lead; cx = x;
    if (numbers) { c.fillStyle = "#56678a"; c.fillText(String(i + 1).padStart(2), x, cy); cx += cw * 4; }
    if (left <= 0) return;
    for (const [text, colour] of row) { if (left <= 0) break; const part = text.slice(0, left); c.globalAlpha = dim; c.fillStyle = colour; c.fillText(part, cx, cy); cx += part.length * cw; left -= part.length; }
    c.globalAlpha = 1; if (left > 0) left -= 1;
    if (left <= 0 && cursor) { c.fillStyle = "#cfe3ff"; c.fillRect(cx + cw * 0.1, cy - px * 0.85, cw * 0.55, px * 1.1); }
  });
  return cw;
}
export const length = (code) => code.length;

/* ---------- solid things ---------- */
export const metal = (color = "#26344b", rough = 0.36, more = {}) => new T.MeshStandardMaterial({ color, metalness: 0.55, roughness: rough, ...more });
export const glowing = (color, power = 1, more = {}) => { const m = new T.MeshBasicMaterial({ color, ...more }); m.color.multiplyScalar(power); m.base = m.color.clone(); return m; };
/** Set the brightness of a glowing material. */
export const power = (m, x) => m.color.copy(m.base).multiplyScalar(x);
export function slab(w, h, d = 0.18, r = 0.12, material = metal("#141d2d", 0.5)) {
  const s = new T.Shape(), x = -w / 2, y = -h / 2;
  s.moveTo(x + r, y); s.lineTo(x + w - r, y); s.quadraticCurveTo(x + w, y, x + w, y + r); s.lineTo(x + w, y + h - r); s.quadraticCurveTo(x + w, y + h, x + w - r, y + h); s.lineTo(x + r, y + h); s.quadraticCurveTo(x, y + h, x, y + h - r); s.lineTo(x, y + r); s.quadraticCurveTo(x, y, x + r, y);
  const g = new T.ExtrudeGeometry(s, { depth: d - 0.04, bevelEnabled: true, bevelSize: 0.02, bevelThickness: 0.02, bevelSegments: 2, curveSegments: 6 }); g.translate(0, 0, -d);
  return new T.Mesh(g, material);
}
/** A dark panel with a painted front. */
export function panel(w, h, options = {}) {
  const g = new T.Group(), body = slab(w, h, 0.16, 0.14, metal(options.body ?? "#172235", 0.46)), front = new Sheet(w, h, options);
  front.mesh.position.z = 0.012; g.add(body, front.mesh);
  return Object.assign(g, { body, front });
}

/* ---------- sparks: all of them in one buffer, moved by the graphics card ---------- */
export class Sparks {
  constructor(seed = 5) { this.list = []; this.random = seeded(seed); }
  /** `count` sparks at the time `at`. `dir` pushes them, `spread` scatters them. */
  burst(at, pos, count, color, { speed = 3, spread = 1, dir = [0, 0, 0], life = 1.1, size = 1, gravity = 1, jitter = 0.05 } = {}) {
    const R = this.random, k = new T.Color(color);
    for (let i = 0; i < count; i++) {
      const a = R() * 6.283, z = R() * 2 - 1, s = Math.sqrt(1 - z * z), v = speed * (0.25 + R() ** 2 * 1.3) * spread;
      this.list.push([at + R() * 0.03, life * (0.4 + R()), size * (0.5 + R()), gravity, ...pos.map((p) => p + (R() - 0.5) * jitter), Math.cos(a) * s * v + dir[0], z * v + dir[1], Math.sin(a) * s * v + dir[2], k.r, k.g, k.b]);
    }
  }
  build(scene) {
    const n = this.list.length, g = new T.BufferGeometry(), a = new Float32Array(n * 4), p = new Float32Array(n * 3), v = new Float32Array(n * 3), k = new Float32Array(n * 3);
    this.list.forEach((s, i) => { a.set(s.slice(0, 4), i * 4); p.set(s.slice(4, 7), i * 3); v.set(s.slice(7, 10), i * 3); k.set(s.slice(10, 13), i * 3); });
    g.setAttribute("position", new T.BufferAttribute(p, 3)); g.setAttribute("a", new T.BufferAttribute(a, 4)); g.setAttribute("v", new T.BufferAttribute(v, 3)); g.setAttribute("k", new T.BufferAttribute(k, 3));
    this.material = new T.ShaderMaterial({ transparent: true, depthWrite: false, blending: T.AdditiveBlending, uniforms: { t: { value: 0 } },
      vertexShader: `uniform float t; attribute vec4 a; attribute vec3 v, k; varying vec4 c; void main(){ float s=t-a.x, q=s/a.y; vec3 p=position+v*(1.-exp(-1.9*s))/1.9; p.y-=a.w*1.6*s*s*(1.-.3*q);
        vec4 m=modelViewMatrix*vec4(p,1.); gl_Position=(s<0.||q>1.)?vec4(9.,9.,9.,1.):projectionMatrix*m; gl_PointSize=clamp(a.z*62./-m.z,1.6,26.)*(1.-.6*q); c=vec4(k*(3.4*pow(1.-clamp(q,0.,1.),1.4)),1.); }`,
      fragmentShader: `varying vec4 c; void main(){ float d=length(gl_PointCoord-.5); gl_FragColor=vec4(c.rgb*smoothstep(.5,.05,d),1.); }` });
    this.points = new T.Points(g, this.material); this.points.frustumCulled = false; scene.add(this.points);
  }
  set time(t) { this.material.uniforms.t.value = t; }
}

/* ---------- camera ---------- */
/** Keys are {t, p, l, fov, roll, cut}. Between keys the camera follows a smooth curve; `cut` jumps. */
export class Rig {
  constructor(camera) { this.camera = camera; this.keys = []; this.p = new T.Vector3(); this.l = new T.Vector3(); }
  at(t, p, l, more = {}) { this.keys.push({ t, p, l, fov: 35, roll: 0, ...more }); return this; }
  update(t) {
    const K = this.keys; let i = K.findIndex((k) => k.t > t); if (i < 0) i = K.length; const a = K[Math.max(0, i - 1)], b = K[Math.min(K.length - 1, i)];
    const x = b === a || b.cut ? 0 : (b.linear ? clamp : smooth)((t - a.t) / (b.t - a.t)), f = (k) => mix(a[k], b[k], x);
    const drift = [Math.sin(t * 0.43) * 0.5 + Math.sin(t * 0.97) * 0.22, Math.sin(t * 0.51 + 1) * 0.4 + Math.sin(t * 1.13) * 0.18]; // never quite still
    const far = Math.hypot(...a.p.map((v, n) => mix(v, b.p[n], x) - mix(a.l[n], b.l[n], x))) * 0.006;
    this.p.set(...[0, 1, 2].map((n) => mix(a.p[n], b.p[n], x))); this.l.set(...[0, 1, 2].map((n) => mix(a.l[n], b.l[n], x)));
    let shake = 0; for (const s of this.shakes ?? []) if (t > s.t && t < s.t + 1.2) shake += s.power * Math.exp(-(t - s.t) * 5) * Math.sin((t - s.t) * 62);
    this.p.x += drift[0] * far; this.p.y += drift[1] * far + shake * 0.1;
    const c = this.camera; c.position.copy(this.p); c.up.set(Math.sin(f("roll")), Math.cos(f("roll")), 0); c.lookAt(this.l); c.rotateZ(shake * 0.012);
    if (c.fov !== f("fov")) { c.fov = f("fov"); c.updateProjectionMatrix(); }
  }
}

/* ---------- picture ---------- */
const FINAL = { uniforms: { tDiffuse: { value: null }, exposure: { value: 1 }, time: { value: 0 }, vignette: { value: 1 }, split: { value: 0.0012 } },
  vertexShader: "varying vec2 u; void main(){ u=uv; gl_Position=vec4(position.xy,0.,1.); }",
  fragmentShader: `varying vec2 u; uniform sampler2D tDiffuse; uniform float exposure,time,vignette,split;
    vec3 film(vec3 x){ x*=exposure; vec3 a=x*(2.51*x+.03), b=x*(2.43*x+.59)+.14; return clamp(a/b,0.,1.); }
    void main(){ vec2 d=u-.5; float r=dot(d,d); vec2 o=d*r*split*8.; vec3 x=vec3(texture2D(tDiffuse,u+o).r,texture2D(tDiffuse,u).g,texture2D(tDiffuse,u-o).b);
      x=mix(film(x),clamp(x*exposure,0.,1.),1.-vignette); x*=1.-vignette*.95*smoothstep(.12,.62,r); x=pow(x,vec3(1./2.2));
      float n=fract(sin(dot(gl_FragCoord.xy+vec2(time*61.,time*37.),vec2(12.9898,78.233)))*43758.5453); gl_FragColor=vec4(x+(n-.5)*.02*vignette,1.); }` };
export function picture(root) {
  const renderer = new T.WebGLRenderer({ antialias: false, preserveDrawingBuffer: true }); renderer.setSize(1920, 1080); renderer.setPixelRatio(1); renderer.toneMapping = T.NoToneMapping;
  root.prepend(renderer.domElement);
  const scene = new T.Scene(), camera = new T.PerspectiveCamera(35, 16 / 9, 0.05, 260);
  const composer = new EffectComposer(renderer, new T.WebGLRenderTarget(1920, 1080, { type: T.HalfFloatType, samples: 4 }));
  const bloom = new UnrealBloomPass(new T.Vector2(960, 540), 0.55, 0.55, 0.95), final = new ShaderPass(FINAL); final.material.toneMapped = false;
  composer.addPass(new RenderPass(scene, camera)); composer.addPass(bloom); composer.addPass(final);
  // Something for the metal to reflect: long soft lights in a dark room.
  const room = new T.Scene(), add = (color, x, y, z, w, h) => { const m = new T.Mesh(new T.PlaneGeometry(w, h), new T.MeshBasicMaterial({ color, side: T.DoubleSide })); m.position.set(x, y, z); m.lookAt(0, 0, 0); room.add(m); };
  room.background = new T.Color("#05080e"); add(new T.Color("#7fb2ff").multiplyScalar(2.4), -9, 5, 4, 3, 9); add(new T.Color("#ff9a55").multiplyScalar(2), 9, 1, 3, 2, 8); add(new T.Color("#cfe0ff").multiplyScalar(2.6), 0, 10, 0, 9, 3); add(new T.Color("#5b7bb0").multiplyScalar(1), 0, 2, -10, 12, 2);
  const pm = new T.PMREMGenerator(renderer); scene.environment = pm.fromScene(room, 0.03).texture; scene.environmentIntensity = 1.2;
  return { renderer, scene, camera, composer, bloom, final: final.material.uniforms };
}
