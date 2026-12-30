// Use the real report of the recorded run in a browser, with real clicks and scrolling, and keep every frame that changes.
//   node video/report.cjs <film>     build/report-<film>/*.jpg and index.json (which picture belongs to which frame)
const { chromium } = require("playwright"), fs = require("fs"), path = require("path");
const film = process.argv[2], BUILD = path.join(__dirname, "build"), OUT = path.join(BUILD, `report-${film}`), FPS = 30, W = 1600, H = 900;
const ease = (x) => { x = Math.min(1, Math.max(0, x)); return x < 0.5 ? 4 * x ** 3 : 1 - (-2 * x + 2) ** 3 / 2; };
(async () => {
  fs.rmSync(OUT, { recursive: true, force: true }); fs.mkdirSync(OUT, { recursive: true });
  const L = JSON.parse(fs.readFileSync(path.join(BUILD, "timing.json")))[film].lines, mine = L.filter((l) => l.act === "report"), before = L[L.indexOf(mine[0]) - 1], after = L[L.indexOf(mine.at(-1)) + 1];
  const S = before.end * 0.35 + mine[0].start * 0.65, E = after.start, at = (i, x) => { const b = mine[i].beats, k = Math.max(1, b.findIndex(([part]) => part >= x)), [p0, t0] = b[k - 1], [p1, t1] = b[k]; return x <= 0 ? mine[i].start : mine[i].start + (x > 1 ? x * b.at(-1)[1] : t0 + (t1 - t0) * (x - p0) / (p1 - p0)); };
  const browser = await chromium.launch(), page = await browser.newPage({ viewport: { width: W, height: H }, deviceScaleFactor: 1.6, colorScheme: "light" });
  await page.goto("file://" + path.join(__dirname, "recordings/report.html")); await page.waitForTimeout(400);
  await page.addStyleTag({ content: "*{scroll-behavior:auto!important}" });
  await page.evaluate(() => { const c = document.createElement("div"); c.id = "film-cursor"; c.style.cssText = "position:fixed;left:0;top:0;z-index:99999;pointer-events:none"; c.innerHTML = '<svg width="34" height="34" viewBox="0 0 24 24" style="display:block;filter:drop-shadow(0 2px 3px #0006)"><path d="M4 2l15 11.5-6.6.9 3.9 7-3 1.6-3.8-7.1L4 20.600z" fill="#111" stroke="#fff" stroke-width="1.6"/></svg><i style="position:absolute;left:-22px;top:-22px;width:52px;height:52px;border:4px solid #257de0;border-radius:50%;opacity:0"></i>'; document.body.append(c); });
  const nav = (name) => `nav a[href$="#${name}"]`, seen = "section:not([hidden]) ";
  // zoom: the camera goes to this point of the page after the step. z is the magnification.
  const steps = film === "promo" ? [
    { t: at(0, 0.1), find: nav("mutants"), click: 1, z: 1.05 }, { t: at(0, 0.38), scroll: 300, over: 0.8 }, { t: at(0, 0.6), find: seen + ".dot", n: 12, click: 1, z: 1.4, x: 0.52, y: 0.34 },
  ] : [
    { t: at(0, 0.5), scroll: 380, over: 1.6, z: 1.15, x: 0.55, y: 0.5 }, { t: at(1, 0.0), scroll: 0, over: 0.8, z: 1.35, x: 0.38, y: 0.3 },
    { t: at(1, 0.34), find: nav("defects"), click: 1, z: 1.1 }, { t: at(1, 0.55), scroll: 330, over: 1.1, z: 1.4, x: 0.5, y: 0.5 }, { t: at(1, 0.78), find: seen + "pre", point: 1, z: 1.5 },
    { t: at(2, 0.02), find: nav("mutants"), click: 1, z: 1.0 }, { t: at(2, 0.17), scroll: 300, over: 1.0, z: 1.2, x: 0.5, y: 0.55 }, { t: at(2, 0.66), find: seen + ".dot", n: 12, click: 1, z: 1.4, x: 0.52, y: 0.32 }, { t: at(2, 0.93), find: seen + 'a[href*="test"],' + seen + "code", text: "test_", point: 1, z: 1.7, x: 0.66, y: 0.26 },
  ];
  let cur = { x: 900, y: 620 }, moveFrom = cur, moveTo = cur, move = null, scroll = 0, sf = 0, st = 0, sat = -9, sov = 1, clickAt = -9, next = 0, key = "", n = 0; const index = [], cues = [{ t: S, x: 0.5, y: 0.5, z: 0.92 }], clicks = [];
  const target = async (s) => page.evaluate(({ find, n, text }) => { let e = [...document.querySelectorAll(find)]; if (text) e = e.filter((x) => x.textContent.trim().startsWith(text) && x.getBoundingClientRect().left > 1000); e = e[n ?? 0]; if (!e) return null; const r = e.getBoundingClientRect(); return { x: r.left + Math.min(r.width / 2, 170), y: r.top + r.height / 2, h: innerHeight, what: e.textContent.trim().slice(0, 40) }; }, s);
  for (let f = 0; f <= Math.ceil((E - S) * FPS); f++) {
    const t = S + f / FPS, s = steps[next];
    if (s?.find && !move && t >= s.t - 0.65) { const p = await target(s); if (!p || p.y < 0 || p.y > H) throw new Error(`step ${next} finds nothing in view: ${JSON.stringify([s, p])}`); move = { from: { ...cur }, to: p, at: t }; console.log(`${t.toFixed(1)} s`, s.click ? "click" : "point", p.what); }
    if (move) { const k = ease((t - move.at) / 0.6); cur = { x: move.from.x + (move.to.x - move.from.x) * k, y: move.from.y + (move.to.y - move.from.y) * k }; }
    if (s && t >= s.t) {
      if (s.find) { cues.push({ t: s.t, x: s.x ?? move.to.x / W, y: s.y ?? move.to.y / H, z: s.z }); if (s.click) { await page.mouse.move(cur.x, cur.y); await page.mouse.click(cur.x, cur.y); clickAt = t; clicks.push(t); await page.waitForTimeout(150); sf = st = scroll = await page.evaluate(() => scrollY); sat = -9; } move = null; } else { sf = scroll; st = s.scroll; sat = t; sov = s.over; if (s.z) cues.push({ t: s.t, x: s.x, y: s.y, z: s.z }); }
      next++;
    }
    if (sat > 0) { scroll = sf + (st - sf) * ease((t - sat) / sov); await page.evaluate((y) => scrollTo(0, y), scroll); }
    const ring = t - clickAt < 0.5 ? (t - clickAt) / 0.5 : 1, now = [cur.x | 0, cur.y | 0, scroll.toFixed(1), ring.toFixed(2), next].join();
    if (now !== key) { key = now; n++; await page.evaluate(([x, y, r]) => { const c = document.getElementById("film-cursor"); c.style.transform = `translate(${x - 5}px,${y - 3}px)`; const i = c.lastChild; i.style.opacity = r < 1 ? 1 - r : 0; i.style.transform = `scale(${0.4 + r})`; }, [cur.x, cur.y, ring]); await page.screenshot({ path: path.join(OUT, `${String(n).padStart(4, "0")}.jpg`), type: "jpeg", quality: 92 }); }
    index.push(n);
  }
  fs.writeFileSync(path.join(OUT, "index.json"), JSON.stringify({ start: S, fps: FPS, frames: index, cues, clicks })); console.log(n, "pictures for", index.length, "frames"); await browser.close();
})();
