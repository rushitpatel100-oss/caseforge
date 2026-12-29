import { clamp, go } from "./lib.js";
import { scenes } from "./scenes.js";

const get = (f) => fetch(f).then((r) => r.json());
const names = ["run", "demo", "check", "agrees", "probes", "values", "first"];
const [timing, ...data] = await Promise.all([get("../build/timing.json"), ...names.map((n) => get(`../recordings/${n}.json`))]);
const D = Object.fromEntries(names.map((n, i) => [n, data[i]]));
await Promise.all([document.fonts.load("600 20px Inter"), document.fonts.load("500 20px 'JetBrains Mono'")]);

const root = document.getElementById("scene"), backdrop = document.getElementById("backdrop");
let current = null;

/** Build one scene. `sounds` are the effects that belong to its movements, in seconds from its start. */
window.open_scene = async (video, index) => {
  const scene = timing[video].scenes[index];
  root.replaceChildren();
  const L = scene.lines, sounds = [];
  const make = scenes[scene.id + (scene.variant ? `_${scene.variant}` : "")] ?? scenes[scene.id];
  const draw = await make(root, { L, D, end: scene.seconds, short: scene.variant === "short", sound: (name, t, level = 1) => sounds.push({ name, t, level }) });
  current = { scene, draw };
  return { ...scene, sounds };
};
window.draw = async (t) => {
  const { scene, draw } = current, all = scene.start + t;
  await draw(t);
  const p = Math.min(go(t, 0, 0.45), 1 - clamp((t - scene.seconds + 0.35) / 0.35));
  root.style.opacity = p;
  root.style.transform = `scale(${1 + 0.02 * clamp((t - scene.seconds + 0.35) / 0.35) - 0.02 * (1 - go(t, 0, 0.7))})`;
  backdrop.style.transform = `translate(${Math.sin(all / 9) * 40}px,${Math.cos(all / 11) * 40}px)`;
};

// To try a scene by hand: studio/index.html#caseforge-demo/3 plays it.
const [video, index, still] = location.hash.slice(1).split("/");
if (index !== undefined) {
  const s = await window.open_scene(video, +index), start = performance.now();
  if (still) await window.draw(+still);
  else (async function play() { await window.draw(((performance.now() - start) / 1000) % s.seconds); requestAnimationFrame(play); })();
}
window.ready = true;
