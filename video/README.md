# The demo video

The scripts that make the demo video. The finished files are not part of the repository; the steps below write them to `video/out`:

| File | |
|---|---|
| `caseforge-demo.mp4` | 3:41, the whole story |
| `caseforge-promo.mp4` | 46 seconds |
| `*.srt`, `*.vtt` | English subtitles, also inside the MP4 files |
| `*-thumbnail.png` | Title pictures, 1920 x 1080 |

1920 x 1080, 30 frames per second, H.264 and AAC, which every current browser and player can open.

## What is real

- **Terminal, tests, planted bugs, coverage, gate, defect, cheating attempts:** replayed from `recordings/`, which `record.py` writes by running the program. No figure is typed into the scenes.
- **Report:** the real `report.html` of the recorded run, opened in Chromium and used with real clicks. The mouse pointer is drawn.
- **The model's replies** in that run are scripted, and the narration and the pictures say so.
- **Timing** of the terminal is changed to follow the narration, and the picture says so.
- **The first scene** is an example, marked as one. The test shown there was really run, and it really passes on the faulty code.

The narration is a synthetic voice, [Kokoro](https://github.com/thewh1teagle/kokoro-onnx) (`af_heart`), which runs locally. The music and all sounds are calculated by `sound.py`; there are no samples. The fonts are Inter and JetBrains Mono, both under the Open Font License, included in `studio/fonts`.

## Change it

| File | What it holds |
|---|---|
| `script.json` | The narration, line by line, for both videos |
| `studio/scenes.js` | One function per scene. Moments are placed relative to the narration, so a changed text moves the pictures along |
| `sound.py` | Music, effects, mixing, subtitles |
| `record.py` | Runs the program and records it |
| `render.cjs` | Draws every frame in Chromium |

Needs Python 3.11, Node with Playwright and Chromium, and ffmpeg:

```bash
pip install -e . kokoro-onnx soundfile scipy
npm install -g playwright && npx playwright install chromium
```

Download `kokoro-v1.0.onnx` and `voices-v1.0.bin` from the [releases of kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx/releases) into a folder. Then:

```bash
python video/record.py            # only after the program changed; needs macOS or Linux
```

```bash
export NODE_PATH=$(npm root -g)
video/make.sh path/to/model-folder
```

This took about ten minutes on four processor cores. To look at one scene while changing it, serve this folder with `python -m http.server` and open `studio/index.html#caseforge-demo/3` (video, scene number). To get single pictures:

```bash
node video/render.cjs still caseforge-demo 3 5 8.5
```
