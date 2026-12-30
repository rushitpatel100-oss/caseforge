"""Mix the film: narration, the score, and a sound for each thing that visibly happens. Writes the subtitles too.

    python video/sound.py <film> FluidR3_GM.sf2        build/<film>.wav, .srt and .vtt, and the music alone

The effects are calculated here from sine waves and noise. The render says when each one happens.
"""

import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from narrate import words
from scipy.signal import resample_poly
from score import SR, band, boom, compose, put

BUILD = Path(__file__).resolve().parent / "build"
rng = np.random.default_rng(7)


def time(seconds: float) -> np.ndarray:
    return np.arange(int(seconds * SR)) / SR


def ring(freqs, seconds: float, decay: float) -> np.ndarray:
    t = time(seconds)
    return sum(np.sin(2 * np.pi * f * t + i) * np.exp(-t * decay * (1 + 0.35 * i)) / (1 + 0.5 * i)
               for i, f in enumerate(freqs)) * np.minimum(1, t / 0.0015)


def air(seconds: float, low: float, high: float, shape) -> np.ndarray:
    t = time(seconds)
    return band(rng.standard_normal(len(t)), low=low, high=high) * shape(t)


def effect(name: str) -> np.ndarray:
    if name in ("tick", "station"):
        return ring((1660, 3320), 0.12, 55) * 0.13 + (ring((415, 830), 0.35, 14) * 0.10 if name == "station" else 0) \
            if name == "tick" else ring((415, 830, 1660), 0.4, 13) * 0.16
    if name == "key":
        return air(0.03, 5200, 1100, lambda t: np.exp(-t * 200)) * 0.22
    if name == "click":
        x = ring((1250, 2100), 0.1, 85) * 0.16
        x[int(0.05 * SR):] += ring((820, 1500), 0.1, 95)[:len(x) - int(0.05 * SR)] * 0.12
        return x
    if name in ("slide", "card"):
        return air(0.28, 4200, 700, lambda t: np.sin(np.pi * t / 0.28) ** 2) * 0.13
    if name == "whoosh":
        return air(0.9, 2400, 260, lambda t: np.sin(np.pi * t / 0.9) ** 3) * 0.30
    if name == "miss":  # something small flies past
        t = time(0.5)
        fall = np.sin(2 * np.pi * (900 * t - 700 * t * t)) * np.exp(-((t - 0.12) / 0.09) ** 2)
        return fall * 0.045 + air(0.5, 5000, 900, lambda t: np.exp(-((t - 0.12) / 0.07) ** 2)) * 0.22
    if name in ("hit", "clang"):  # a bug strikes the shield
        big = name == "clang"
        x = ring((523 * 1.02, 1187, 1873, 2711), 1.4 if big else 0.45, 5 if big else 14) * (0.20 if big else 0.11)
        x += np.pad(ring((92, 140), 0.25, 18) * 0.35, (0, len(x) - int(0.25 * SR)))
        return x + air(len(x) / SR, 7000, 1500, lambda t: np.exp(-t * 70)) * 0.22
    if name == "anvil":
        x = ring((784, 1397, 2217, 3520, 4699), 2.2, 3.1) * 0.16
        x += air(2.2, 9000, 2500, lambda t: np.exp(-t * 16)) * 0.10
        return x + np.pad(ring((70, 105), 0.5, 9) * 0.5, (0, len(x) - int(0.5 * SR)))
    if name in ("impact", "low"):
        return boom(1.2 if name == "impact" else 0.8) * (0.62 if name == "impact" else 0.42)
    if name in ("slam", "stamp"):
        x = boom(1.7) * 1.0
        x[:int(0.9 * SR)] += ring((147, 233, 311, 466, 1109), 0.9, 6) * 0.30
        x[:int(0.25 * SR)] += air(0.25, 3800, 200, lambda t: np.exp(-t * 26)) * 0.7
        return x * (1 if name == "slam" else 0.6)
    if name in ("lock", "unlock", "shutter"):
        x = air(0.5, 3000, 300, lambda t: np.exp(-t * 48)) * 0.5 + ring((196, 415), 0.5, 20) * 0.22
        if name == "unlock":
            x = np.pad(x, (0, int(0.9 * SR)))
            for k in range(6):
                put(z := np.zeros((2, len(x))), ring((330 + 40 * k, 990), 0.1, 40) * 0.12, 0.12 + k * 0.1)
                x += z[0]
        return x * (0.35 if name == "shutter" else 1)
    if name == "wrong":
        t = time(0.55)
        return (np.sin(2 * np.pi * 155 * t) + 0.6 * np.sin(2 * np.pi * 164.8 * t) + 0.3 * np.sin(2 * np.pi * 310 * t)) \
            * np.exp(-t * 7) * np.minimum(1, t / 0.004) * 0.24
    if name in ("pass", "pin", "chime"):
        notes = {"pass": (587, 880), "pin": (440, 1320), "chime": (587, 740, 880, 1175)}[name]
        x = np.zeros(int(2.4 * SR))
        for i, f in enumerate(notes):
            y, at = ring((f, 2 * f, 3 * f), 1.8, 3.4), int(i * 0.09 * SR)
            x[at:at + len(y)] += y * 0.11
        return x
    if name == "rise":
        t = time(1.5)
        x = np.sin(2 * np.pi * (170 * t + 140 * t * t)) * 0.05 + band(rng.standard_normal(len(t)), 3500, 500) * 0.10
        return x * (t / 1.5) ** 2 * np.clip((1.5 - t) / 0.08, 0, 1)
    if name == "tension":
        t = time(2.6)
        return sum(np.sin(2 * np.pi * f * t) for f in (233, 247, 466.5)) * np.sin(np.pi * t / 2.6) ** 2 * 0.035
    if name in ("neon", "lights"):
        t = time(1.0)
        on = np.where((t < 0.05) | ((t > 0.12) & (t < 0.15)) | ((t > 0.2) & (t < 0.28)) | (t > 0.36), 1.0, 0.05)
        hum = np.sign(np.sin(2 * np.pi * 120 * t)) * 0.4 + np.sin(2 * np.pi * 240 * t)
        x = band(hum, low=1800) * on * np.exp(-t * 2.2) * 0.10
        x += air(1.0, 9000, 3000, lambda t: on * np.exp(-t * 9)) * 0.08
        return x + (np.pad(ring((98, 196), 0.6, 7) * 0.35, (0, len(t) - int(0.6 * SR))) if name == "lights" else 0)
    if name == "print":
        t = time(1.6)
        steps = (np.sin(2 * np.pi * 27 * t) > 0.2).astype(float)
        return band(rng.standard_normal(len(t)), 5200, 1400) * steps * np.clip((1.6 - t) / 0.2, 0, 1) * 0.10
    if name == "bloom":
        t = time(3.2)
        x = sum(np.sin(2 * np.pi * f * t * d) for f in (293.7, 440, 587.3, 740) for d in (0.998, 1.002))
        return x * np.minimum(1, t / 0.5) * np.exp(-t * 1.1) * 0.035
    raise ValueError(name)


def stamp(seconds: float, dot: str) -> str:
    ms = round(seconds * 1000)
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02}{dot}{ms % 1000:03}"


def captions(lines: list[dict]) -> list[tuple[float, float, str]]:
    """Break each spoken line into pieces of at most two short rows, at the ends of sentences where possible."""
    found = []
    for line in lines:
        pieces, piece = [], ""
        for word in line["text"].split():
            if piece and (len(piece) + len(word) > 78 or (piece[-1] in ".?" and len(piece) > 26)):
                pieces.append(piece)
                piece = ""
            piece = f"{piece} {word}".strip()
        if pieces and len(piece) < 14 and len(pieces[-1]) + len(piece) < 80:
            pieces[-1] += " " + piece
        else:
            pieces.append(piece)
        begin = [line["start"] + line["words"][len(words(" ".join(pieces[:i])))] for i in range(len(pieces))]
        begin[0] = line["start"]
        for i, (at, text) in enumerate(zip(begin, pieces, strict=True)):
            stop = begin[i + 1] - 0.05 if i + 1 < len(pieces) else line["end"] + 0.1
            if len(text) > 42:
                middle = len(text) / 2
                cut = min((i for i, c in enumerate(text) if c == " "), key=lambda i, m=middle: abs(i - m))
                text = f"{text[:cut]}\n{text[cut + 1:]}"
            found.append((at, stop, text))
    return [(a, max(b, min(a + 1.0, found[i + 1][0] if i + 1 < len(found) else b + 1)), t)
            for i, (a, b, t) in enumerate(found)]


def smooth(target: np.ndarray, down: float, up: float) -> np.ndarray:
    gain, g = np.empty(len(target)), 1.0
    for i, x in enumerate(target):
        g += (x - g) * (down if x < g else up)
        gain[i] = g
    return gain


def main() -> None:
    name, soundfont = sys.argv[1:3]
    film = json.loads((BUILD / "timing.json").read_text(encoding="utf-8"))[name] | {"short": name == "promo"}
    lines, acts = film["lines"], []
    for line in lines:
        if not acts or acts[-1]["id"] != line["act"]:
            acts.append({"id": line["act"], "lines": []})
        acts[-1]["lines"].append(line)
    for i, act in enumerate(acts):  # the same rule as in studio/film.js
        act["start"] = acts[i - 1]["lines"][-1]["end"] * 0.35 + act["lines"][0]["start"] * 0.65 if i else 0.0
    for i, act in enumerate(acts):
        act["end"] = acts[i + 1]["start"] if i + 1 < len(acts) else film["seconds"]

    def cue(act: str, line: int, part: float) -> float:
        found = next(a for a in acts if a["id"] == act)["lines"]
        x = found[min(line, len(found) - 1)]
        return x["start"] + float(np.interp(part, *zip(*x["beats"], strict=True)))

    voice, effects = np.zeros(int(film["seconds"] * SR)), np.zeros((2, int(film["seconds"] * SR)))
    for line in lines:
        x, rate = sf.read(BUILD / line["file"])
        x = band(resample_poly(x, SR // 1000, rate // 1000), high=70)
        x *= 0.1 / np.sqrt(np.mean(x[np.abs(x) > 0.015] ** 2))  # every line equally loud
        i = int(line["start"] * SR)
        voice[i:i + len(x)] += x[:len(voice) - i]
    voice = np.tanh(voice * 1.5) / 1.5  # takes the edge off the loudest syllables
    presence = voice - band(voice, low=2800)
    voice = voice + 0.18 * presence
    cached: dict[str, np.ndarray] = {}
    for i, s in enumerate(json.loads((BUILD / f"{name}.sounds.json").read_text())):
        if s["name"] not in cached:
            cached[s["name"]] = effect(s["name"])
        put(effects, cached[s["name"]], s["t"], s["level"], 0.35 * np.sin(i * 2.4))
    tune = compose(film, acts, cue, soundfont)
    # Even out the acts a little, so that quiet passages stay audible and loud ones leave room.
    step = SR // 100
    level = np.sqrt(np.mean(tune[:, :tune.shape[1] // step * step].reshape(2, -1, step) ** 2, axis=(0, 2)))
    slow = np.convolve(level, np.ones(400) / 400, "same") + 1e-4
    ride = np.clip((np.median(slow) / slow) ** 0.32, 0.5, 2.0)
    tune *= np.interp(np.arange(tune.shape[1]), np.arange(len(ride)) * step, ride)
    tune *= 0.082 / np.sqrt(np.mean(tune ** 2))
    talking = np.zeros(len(voice) // step + 1)
    for line in lines:
        talking[max(0, int((line["start"] - 0.25) * 100)):int((line["end"] + 0.1) * 100)] = 1
    dip = smooth(1 - 0.82 * talking, 0.12, 0.022)
    small = smooth(1 - 0.35 * talking, 0.2, 0.05)
    at = np.arange(len(voice))
    tune *= np.interp(at, np.arange(len(dip)) * step, dip)
    fade = np.clip((film["seconds"] - at / SR) / 2.6, 0, 1) ** 1.3 * np.minimum(1, at / SR / 0.6)
    effects *= np.interp(at, np.arange(len(small)) * step, small)
    mix = voice + (tune + effects * 0.62) * fade
    sf.write(BUILD / f"{name}.wav", (np.tanh(mix * 1.15) / 1.15).T, SR, subtype="PCM_24")
    sf.write(BUILD / f"{name}-music.wav", (tune * fade).T, SR, subtype="PCM_24")
    cues = captions(lines)
    (BUILD / f"{name}.srt").write_text("".join(
        f"{i}\n{stamp(a, ',')} --> {stamp(b, ',')}\n{t}\n\n" for i, (a, b, t) in enumerate(cues, 1)), encoding="utf-8")
    (BUILD / f"{name}.vtt").write_text("WEBVTT\n\n" + "".join(
        f"{stamp(a, '.')} --> {stamp(b, '.')}\n{t}\n\n" for a, b, t in cues), encoding="utf-8")
    talk = np.interp(at, np.arange(len(talking)) * step, talking) > 0.5
    rms = {k: 20 * np.log10(np.sqrt(np.mean(v[..., talk] ** 2))) for k, v in
           {"voice": voice, "music": tune, "effects": effects * 0.62}.items()}
    print(name, f"{film['seconds']:.1f} s, while talking in dB:", {k: round(float(v), 1) for k, v in rms.items()})


if __name__ == "__main__":
    main()
