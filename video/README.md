# The demo films

The scripts that make the two films about CaseForge. The finished files are not part of the repository; the steps below write them to `video/out`:

| File | |
|---|---|
| `caseforge-demo.mp4` | The whole story |
| `caseforge-promo.mp4` | The same in about a minute |
| `*.srt`, `*.vtt` | English subtitles, also inside the MP4 files |
| `*.png` | Title pictures, 1920 x 1080 |

1920 x 1080, 30 frames per second, H.264 and AAC, which every current browser and player can open.

## What is real

- **Terminal, tests, planted bugs, coverage, gate, defect, cheating attempts:** drawn from `recordings/`, which `record.py` writes by running the program. The sets check the recorded figures against what the narration says, and stop the render if they differ.
- **Report:** the real `report.html` of the recorded run, opened in Chromium and used with real clicks. The mouse pointer is drawn.
- **The model's replies** in the main run are scripted. The narration and the pictures say so.
- **The live run** near the end is `docs/evidence/live-qwen3.5-4b`: a real model on an ordinary processor, with nothing scripted. Its waiting time is cut, and the picture says so.
- **Timing** of the terminal follows the narration.
- **The opening** is a story: the shop and the receipt are drawn. The test shown there was really run, and it really passes on the faulty code.
- **The machinery** (the gate, the shields, the forge) is a picture of what the program does, not of its interface. CaseForge has a command line and a report.

The narrator is a synthetic voice.

## How it is made

| File | What it holds |
|---|---|
| `script.json` | The narration for both films, line by line, with the pause before each line and how it is written in the subtitles |
| `narrate.py` | Speaks the lines and picks the best takes. Writes the timing that everything else follows |
| `studio/film.js`, `studio/core.js` | The timeline, camera, text panels, sparks and picture finishing |
| `studio/sets-*.js` | One 3D set for each part of the story. Moments are placed relative to the narration, so a changed text moves the pictures along |
| `report.cjs` | Uses the real report in a browser and records it |
| `render.cjs` | Draws every frame in Chromium |
| `score.py` | The music, composed for the parts of the film |
| `sound.py` | Sound effects, mixing, subtitles |
| `record.py` | Runs the program and records it |

## Make the films again

Needs Python 3.11, Node with Playwright and Chromium, and ffmpeg. No graphics card and no paid service.

```bash
pip install -e . qwen-tts faster-whisper tinysoundfont soundfile scipy
```

```bash
npm install -g playwright three && npx playwright install chromium
```

The instruments of the music come from FluidR3, on Debian and Ubuntu in this package:

```bash
apt-get install fluid-soundfont-gm
```

Record the program again only after it has changed (needs macOS or Linux):

```bash
python video/record.py
```

Then build everything:

```bash
export NODE_PATH=$(npm root -g) THREE=$(npm root -g)/three
video/make.sh /usr/share/sounds/sf2/FluidR3_GM.sf2
```

On four processor cores the narration takes about an hour and the pictures one to two hours. Finished takes are kept, so a later change costs only what it touches. To look at single moments while changing a set:

```bash
node video/render.cjs still demo 12 84.5 130
```

To make only a part again, give its seconds, then join the film:

```bash
node video/render.cjs film demo 80 95 && video/assemble.sh demo
```

## Licences

| What | Licence |
|---|---|
| [Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS), voice "Ryan" | Apache 2.0 |
| [three.js](https://github.com/mrdoob/three.js) | MIT |
| FluidR3 soundfont by Frank Wen | MIT |
| Inter, JetBrains Mono (in `studio/fonts`) | Open Font License |

The music is original. The sound effects are calculated, without samples.
