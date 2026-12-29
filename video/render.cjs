// Draw the film frame by frame in Chromium (three.js, no graphics card needed) and encode it.
//   node video/render.cjs info  <film>                      the acts with their times
//   node video/render.cjs still <film> <second> [second...] single frames, for checking, in build/still
//   node video/render.cjs film  <film> [from to]            build/<film>/part-*.mp4 and build/<film>.sounds.json
//   node video/render.cjs thumbnails                        out/<film>.png
// WORKERS sets how many browsers draw at once. THREE is the folder of the npm package "three".
const { chromium } = require("playwright"), http = require("http"), fs = require("fs"), path = require("path"), { spawn } = require("child_process");
const HERE = __dirname, REPO = path.dirname(HERE), BUILD = path.join(HERE, "build"), FPS = 30, PART = 150;
const THREE = process.env.THREE || path.dirname(require.resolve("three/package.json", { paths: [HERE, REPO, process.cwd()] }));
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".woff2": "font/woff2", ".txt": "text/plain", ".jpg": "image/jpeg", ".png": "image/png" };
const server = http.createServer((q, r) => {
  const url = path.normalize(decodeURIComponent(q.url.split("?")[0])), file = url.startsWith("/three/") ? path.join(THREE, url.slice(6)) : path.join(REPO, url);
  fs.readFile(file, (e, data) => { r.writeHead(e ? 404 : 200, { "Content-Type": TYPES[path.extname(file)] || "application/octet-stream" }); r.end(e ? "" : data); });
});
const encode = (file) => spawn("ffmpeg", ["-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", FPS, "-c:v", "mjpeg", "-i", "-", "-vf", "scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "14", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-threads", "1", file], { stdio: ["pipe", "inherit", "inherit"] });

(async () => {
  const [mode, film, ...rest] = process.argv.slice(2);
  await new Promise((ok) => server.listen(0, "127.0.0.1", ok));
  const launch = async (name = film) => {
    const browser = await chromium.launch({ args: ["--force-color-profile=srgb"] }), page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
    page.on("pageerror", (e) => { console.error("PAGE", e.stack || e.message); process.exitCode = 1; }); page.on("console", (m) => { if (m.type() === "error" && !m.text().includes("404")) console.error("PAGE", m.text().slice(0, 400)); });
    await page.goto(`http://127.0.0.1:${server.address().port}/video/studio/index.html`); await page.waitForFunction(() => window.ready);
    const info = await page.evaluate((n) => window.open_film(n), name);
    return { browser, page, info, shot: async (t, quality = 95) => { await page.evaluate((x) => window.draw_film(x), t); return page.screenshot({ type: "jpeg", quality }); } };
  };
  if (mode === "info") { const b = await launch(); for (const a of b.info.acts) console.log(a.id.padEnd(9), a.start.toFixed(1), a.end.toFixed(1)); console.log(b.info.seconds, "s,", b.info.sounds.length, "sounds"); fs.writeFileSync(path.join(BUILD, `${film}.sounds.json`), JSON.stringify(b.info.sounds)); await b.browser.close(); }
  else if (mode === "thumbnails") {
    // The moment is given as part of an act, so it stays right when the timing changes.
    const pictures = [["demo", "reject", 0.62, "Every test<br>was green.<br><em>The code<br>was wrong.</em><span>CaseForge</span>", 0.225, 0.95], ["promo", "attack1", 0.93, "28 bugs.<br><em>12 got<br>through.</em><span>CaseForge in one minute</span>", 0.2, 0.95]];
    fs.mkdirSync(path.join(HERE, "out"), { recursive: true });
    for (const [name, act, part, words, shift, zoom] of pictures) {
      const b = await launch(name), a = b.info.acts.find((x) => x.id === act); await b.page.evaluate((x) => window.thumbnail(...x), [name, a.start + (a.end - a.start) * part, words, shift, zoom]);
      await b.page.screenshot({ path: path.join(HERE, "out", `caseforge-${name}.png`) }); await b.browser.close();
    }
  } else if (mode === "still") {
    fs.mkdirSync(path.join(BUILD, "still"), { recursive: true }); const b = await launch();
    for (const t of rest.map(Number)) fs.writeFileSync(path.join(BUILD, "still", `${film}-${t.toFixed(1).padStart(5, "0")}.jpg`), await b.shot(t, 85)); await b.browser.close();
  } else {
    const dir = path.join(BUILD, film); fs.mkdirSync(dir, { recursive: true }); let queue = null, total = 0, done = 0; const begun = Date.now();
    await Promise.all(Array.from({ length: +(process.env.WORKERS || 3) }, async () => {
      const b = await launch();
      if (!queue) { const last = Math.round(b.info.seconds * FPS), [from, to] = rest.length ? rest.map((x) => Math.round(x * FPS)) : [0, last]; queue = []; fs.writeFileSync(path.join(BUILD, `${film}.sounds.json`), JSON.stringify(b.info.sounds));
        for (let f = Math.floor(from / PART) * PART; f < Math.min(to, last); f += PART) queue.push([f, Math.min(f + PART, last)]); total = queue.length; }
      while (queue.length) {
        const [from, to] = queue.shift(), name = path.join(dir, `part-${String(from).padStart(5, "0")}.mp4`), ff = encode(name + ".tmp.mp4");
        for (let f = from; f < to; f++) if (!ff.stdin.write(await b.shot(f / FPS))) await new Promise((ok) => ff.stdin.once("drain", ok));
        ff.stdin.end(); await new Promise((ok) => ff.on("close", ok)); fs.renameSync(name + ".tmp.mp4", name);
        console.log(`${film} ${++done}/${total} at ${(from / FPS).toFixed(0)} s, ${((Date.now() - begun) / 60000).toFixed(1)} min`);
      }
      await b.browser.close();
    }));
  }
  server.close();
})();
