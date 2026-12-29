// The film: one timeline, one camera, and a set for each part of the story.
import * as T from "three";
import { picture, Rig, Sparks, clamp } from "./core.js";
import { sets } from "./sets.js";

const json = (f) => fetch(f).then((r) => r.json());
const names = ["run", "demo", "check", "agrees", "probes", "values", "first", "rejected"];
const [timing, live, ...data] = await Promise.all([json("/video/build/timing.json"), json("/docs/evidence/live-qwen3.5-4b/run.json"), ...names.map((n) => json(`/video/recordings/${n}.json`))]);
const D = { live, ...Object.fromEntries(names.map((n, i) => [n, data[i]])) };
D.output = await fetch("/docs/evidence/live-qwen3.5-4b/output.txt").then((r) => r.text());
await Promise.all(["500 20px Inter", "700 20px Inter", "500 20px 'JetBrains Mono'", "700 20px 'JetBrains Mono'"].map((f) => document.fonts.load(f)));
const P = picture(document.getElementById("stage")), overlay = document.getElementById("overlay");

/** The second at which a part of a line (0 to 1, counted in letters) is reached. Beyond 1 it goes on at the same pace. */
export function spoken(beats, x) {
  const i = beats.findIndex(([part]) => part >= x), total = beats.at(-1)[1]; if (x <= 0 || i < 0) return x * total;
  const [p0, t0] = beats[Math.max(0, i - 1)], [p1, t1] = beats[i]; return p1 > p0 ? t0 + (t1 - t0) * (x - p0) / (p1 - p0) : t1;
}

export async function open(name) {
  const video = timing[name], short = name === "promo", acts = [];
  for (const line of video.lines) { if (acts.at(-1)?.id !== line.act) acts.push({ id: line.act, L: [] }); acts.at(-1).L.push(line); }
  acts.forEach((a, i) => { a.start = i ? (acts[i - 1].L.at(-1).end * 0.35 + a.L[0].start * 0.65) : 0; });
  acts.forEach((a, i) => { a.end = acts[i + 1]?.start ?? video.seconds; });
  const sounds = [], shared = {}, fade = Object.assign(document.createElement("div"), { id: "fade" }), flash = Object.assign(document.createElement("div"), { id: "flash" });
  overlay.replaceChildren(); P.scene.clear(); P.scene.fog = new T.FogExp2("#04070d", 0.02); P.scene.background = new T.Color("#04070d");
  let lights = []; 
  for (const act of acts) {
    const world = new T.Group(); world.visible = false; P.scene.add(world);
    act.rig = new Rig(P.camera); act.sparks = new Sparks(act.id.length * 7 + act.start | 0); act.world = world;
    const look = act.look = { exposure: 1.12, bloom: 0.55, vignette: 1, fog: 0.02, bg: "#04070d", env: 1.25 };
    const hud = (html, css = "", cls = "") => { const e = document.createElement("div"); e.innerHTML = html; e.className = cls; e.style.cssText = css; overlay.append(e); return e; };
    const says = (i, x = 0) => { const l = act.L[Math.min(i, act.L.length - 1)]; return l.start + spoken(l.beats, x); };
    act.draw = await sets[act.id]({ act, L: act.L, says, S: act.start, E: act.end, D, world, rig: act.rig, sparks: act.sparks, look, short, shared, P, hud, sound: (n, t, level = 1) => sounds.push({ name: n, t: +t.toFixed(3), level }) });
    act.sparks.build(world); act.hud = [...overlay.children].filter((e) => !e.owned); act.hud.forEach((e) => { e.owned = true; });
  }
  overlay.append(fade, flash);
  let shown = null;
  const draw = async (t) => {
    const act = acts.findLast((a) => t >= a.start) ?? acts[0];
    if (act !== shown) for (const a of acts) { a.world.visible = a === act; if (a !== act) a.hud.forEach((e) => { e.style.opacity = 0; }); }
    shown = act; act.sparks.time = t; act.rig.update(t);
    const k = act.look; Object.assign(k, { fade: 0, flash: 0 });
    await act.draw(t);
    if (t < 1.2) k.fade = Math.max(k.fade, 1 - t / 1.2);
    if (t > video.seconds - 1.6) k.fade = Math.max(k.fade, clamp((t - video.seconds + 1.6) / 1.3));
    P.final.exposure.value = k.exposure; P.final.vignette.value = k.vignette; P.final.split.value = 0.0012 * k.vignette; P.final.time.value = (t * 30 | 0) % 97; P.bloom.strength = k.bloom;
    P.scene.fog.density = k.fog; P.scene.fog.color.set(k.bg); P.scene.background.set(k.bg); P.scene.environmentIntensity = k.env;
    fade.style.opacity = k.fade; flash.style.opacity = k.flash;
    P.composer.render();
  };
  return { seconds: video.seconds, title: video.title, acts: acts.map(({ id, start, end }) => ({ id, start, end })), sounds: sounds.sort((a, b) => a.t - b.t), draw };
}
/** A title picture: one moment of the film moved to the right, with words beside it. */
window.thumbnail = async (name, t, words, shift, zoom) => {
  const f = await open(name), c = P.camera; c.setViewOffset(1920, 1080, -1920 * shift, 0, 1920, 1080); c.zoom = zoom; c.updateProjectionMatrix();
  await f.draw(t); overlay.querySelectorAll(":scope > *").forEach((e) => { e.style.opacity = 0; });
  const e = document.createElement("div"); e.className = "title"; e.innerHTML = words; e.style.opacity = 1; overlay.append(e); await f.draw(t); overlay.querySelectorAll(":scope > :not(.title)").forEach((x) => { x.style.opacity = 0; });
};
window.open_film = async (name) => { const f = await open(name); window.draw_film = f.draw; const { draw, ...info } = f; return info; };

const [name, still] = location.hash.slice(1).split("/");
if (name) {
  const f = await open(name), start = performance.now();
  if (still) await f.draw(+still);
  else (async function play() { await f.draw(((performance.now() - start) / 1000) % f.seconds); requestAnimationFrame(play); })();
}
window.ready = true;
