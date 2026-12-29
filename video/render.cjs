// Draw the scenes frame by frame in Chromium and encode them.
//   node video/render.cjs still <video> <scene number> <seconds> [seconds...]   one picture each, for checking
//   node video/render.cjs thumbnails                                            out/<video>-thumbnail.png
//   node video/render.cjs video <video> [scene numbers...]                      build/<video>-<scene>.mp4, and sounds
const { chromium } = require("playwright"), http = require("http"), fs = require("fs"), path = require("path"), { spawn } = require("child_process");
const HERE = __dirname, BUILD = path.join(HERE, "build"), FPS = 30;
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".woff2": "font/woff2" };

const server = http.createServer((q, r) => {
  const file = path.join(HERE, path.normalize(decodeURIComponent(q.url.split("?")[0])));
  fs.readFile(file, (e, data) => { r.writeHead(e ? 404 : 200, { "Content-Type": TYPES[path.extname(file)] || "application/octet-stream" }); r.end(e ? "" : data); });
});

async function open(browser, port, scale = 1) {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: scale, colorScheme: "light" });
  page.on("pageerror", (e) => { console.error("PAGE", e.message); process.exitCode = 1; });
  await page.goto(`http://127.0.0.1:${port}/studio/index.html`);
  await page.waitForFunction(() => window.ready);
  return page;
}

(async () => {
  const [mode, video, ...rest] = process.argv.slice(2);
  await new Promise((ok) => server.listen(0, "127.0.0.1", ok));
  const port = server.address().port, browser = await chromium.launch({ args: ["--force-color-profile=srgb"] });
  const timing = JSON.parse(fs.readFileSync(path.join(BUILD, "timing.json")))[video];
  if (mode === "thumbnails") {
    fs.mkdirSync(path.join(HERE, "out"), { recursive: true });
    for (const kind of ["demo", "promo"]) {
      const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
      await page.goto(`http://127.0.0.1:${port}/studio/thumbnail.html#${kind}`);
      await page.waitForFunction(() => window.ready);
      await page.screenshot({ path: path.join(HERE, "out", `caseforge-${kind}-thumbnail.png`) });
    }
  } else if (mode === "still") {
    const page = await open(browser, port), [scene, ...times] = rest.map(Number), info = await page.evaluate(([v, i]) => window.open_scene(v, i), [video, scene]);
    fs.mkdirSync(path.join(BUILD, "still"), { recursive: true });
    let t = 0;
    for (const stop of times.length ? times : info.lines.map((l) => l.end)) { // pass through the earlier frames, because clicks happen on the way
      for (; t < stop; t += 0.1) await page.evaluate((x) => window.draw(x), t);
      await page.evaluate((x) => window.draw(x), stop);
      await page.screenshot({ path: path.join(BUILD, "still", `${video}-${scene}-${stop}.png`) });
    }
  } else {
    const wanted = rest.length ? rest.map(Number) : timing.scenes.map((_, i) => i);
    const queue = [...wanted];
    const worker = async () => {
      const page = await open(browser, port);
      while (queue.length) {
        const i = queue.shift(), info = await page.evaluate(([v, n]) => window.open_scene(v, n), [video, i]), frames = Math.round(info.seconds * FPS);
        const name = path.join(BUILD, `${video}-${String(i).padStart(2, "0")}`);
        fs.writeFileSync(`${name}.json`, JSON.stringify(info.sounds));
        const ff = spawn("ffmpeg", ["-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", FPS, "-c:v", "mjpeg", "-i", "-", "-vf", "scale=in_range=pc:out_range=tv:out_color_matrix=bt709,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "15", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-threads", "2", `${name}.mp4`], { stdio: ["pipe", "inherit", "inherit"] });
        const start = Date.now();
        for (let f = 0; f < frames; f++) {
          await page.evaluate((t) => window.draw(t), f / FPS);
          const shot = await page.screenshot({ type: "jpeg", quality: 95 });
          if (!ff.stdin.write(shot)) await new Promise((ok) => ff.stdin.once("drain", ok));
        }
        ff.stdin.end(); await new Promise((ok) => ff.on("close", ok));
        console.log(`${video} scene ${i} ${info.id}: ${frames} frames in ${((Date.now() - start) / 1000).toFixed(0)} s`);
      }
      await page.close();
    };
    await Promise.all(Array.from({ length: +(process.env.WORKERS || 3) }, worker));
  }
  await browser.close(); server.close();
})();
