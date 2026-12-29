"""Speak video/script.json with Kokoro, a free speech model that runs locally. Writes one file per line and timing.json.

    python video/narrate.py folder-with-kokoro-v1.0.onnx-and-voices-v1.0.bin

A line is spoken again only if its text, the voice or the speed changed.
"""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro

HERE = Path(__file__).resolve().parent
BUILD = HERE / "build"
LEAD, GAP, TAIL = 0.7, 0.55, 0.9  # seconds before the first line of a scene, between lines, and after the last


def trim(audio: np.ndarray, rate: int) -> np.ndarray:
    loud = np.flatnonzero(np.abs(audio) > 0.01)
    return audio[max(0, loud[0] - rate // 50):loud[-1] + rate // 8]


def main() -> None:
    models = Path(sys.argv[1])
    script = json.loads((HERE / "script.json").read_text(encoding="utf-8"))
    (BUILD / "voice").mkdir(parents=True, exist_ok=True)
    kokoro, timing = None, {}
    for name, video in script["videos"].items():
        at, scenes = 0.0, []
        for scene in video["scenes"]:
            t, lines = scene.get("lead", LEAD), []
            for line in scene["lines"]:
                say = line.get("say", line["text"])
                key = hashlib.sha256(f"{script['voice']}|{script['speed']}|{say}".encode()).hexdigest()[:16]
                file = BUILD / "voice" / f"{key}.wav"
                if not file.is_file():
                    kokoro = kokoro or Kokoro(str(models / "kokoro-v1.0.onnx"), str(models / "voices-v1.0.bin"))
                    audio, rate = kokoro.create(say, voice=script["voice"], speed=script["speed"], lang="en-us")
                    sf.write(file, trim(audio, rate), rate)
                seconds = sf.info(file).duration
                lines.append({"text": line["text"], "file": file.name, "start": round(t, 3),
                              "end": round(t + seconds, 3)})
                t += seconds + GAP
            length = round((t - GAP + scene.get("tail", TAIL)) * 30) / 30
            scenes.append({"id": scene["id"], "variant": scene.get("variant", ""), "start": round(at, 4),
                           "seconds": length, "lines": lines})
            at += length
        timing[name] = {"title": video["title"], "seconds": round(at, 3), "scenes": scenes}
        print(name, f"{at:.1f} s", [(s["id"], round(s["seconds"], 1)) for s in scenes])
    (BUILD / "timing.json").write_text(json.dumps(timing, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
