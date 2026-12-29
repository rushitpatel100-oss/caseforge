"""Compose the music, place the sound effects, lower the music under the voice, and mix.

    python video/sound.py            writes build/<video>.wav and the subtitles

Everything is calculated here from sine waves and noise, so nothing in the soundtrack belongs to anybody else.
"""

import json
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, fftconvolve, resample_poly, sosfilt

HERE = Path(__file__).resolve().parent
BUILD = HERE / "build"
SR = 48000
BPM = 92
BEAT = 60 / BPM
rng = np.random.default_rng(7)


def hz(note: float) -> float:
    return 440 * 2 ** ((note - 69) / 12)


def filtered(x: np.ndarray, low: float | None = None, high: float | None = None) -> np.ndarray:
    if low:
        x = sosfilt(butter(2, low, "low", fs=SR, output="sos"), x)
    if high:
        x = sosfilt(butter(2, high, "high", fs=SR, output="sos"), x)
    return x


def add(track: np.ndarray, sound: np.ndarray, at: float, level: float = 1, pan: float = 0) -> None:
    i = int(at * SR)
    if i < 0 or i >= track.shape[1]:
        return
    part = sound[:track.shape[1] - i]
    track[0, i:i + len(part)] += part * level * np.sqrt((1 - pan) / 2) * 1.414
    track[1, i:i + len(part)] += part * level * np.sqrt((1 + pan) / 2) * 1.414


def pad(note: int, seconds: float) -> np.ndarray:
    t = np.arange(int((seconds + 2.5) * SR)) / SR
    voice = sum(np.sin(2 * np.pi * hz(note) * (1 + d) * t * k + p) / k ** 1.7
                for d, p in ((-0.0022, 0), (0.0019, 1), (0.0004, 2)) for k in (1, 2, 3, 4))
    envelope = np.minimum(1, t / 1.6) * np.clip((seconds + 2.5 - t) / 2.5, 0, 1)
    return voice * envelope * (0.85 + 0.15 * np.sin(2 * np.pi * 0.13 * t)) * 0.06


def pluck(note: int) -> np.ndarray:
    t = np.arange(int(1.1 * SR)) / SR
    return sum(np.sin(2 * np.pi * hz(note) * k * t) * np.exp(-t * (4 + 3.2 * k)) / k for k in (1, 2, 3, 5)) * \
        np.minimum(1, t / 0.004) * 0.16


def bass(note: int, seconds: float) -> np.ndarray:
    t = np.arange(int(seconds * SR)) / SR
    x = np.tanh(1.6 * np.sin(2 * np.pi * hz(note) * t)) * 0.2 + 0.05 * np.sin(4 * np.pi * hz(note) * t)
    return x * np.minimum(1, t / 0.02) * np.clip((seconds - t) / 0.12, 0, 1) * np.exp(-t * 0.6)


def kick() -> np.ndarray:
    t = np.arange(int(0.4 * SR)) / SR
    return np.sin(2 * np.pi * (46 * t + 5.5 * (1 - np.exp(-t * 26)))) * np.exp(-t * 11) * 0.5


def hat() -> np.ndarray:
    t = np.arange(int(0.09 * SR)) / SR
    return filtered(rng.standard_normal(len(t)), high=7500) * np.exp(-t * 60) * 0.05


def music(seconds: float, levels: list[tuple[float, float]]) -> np.ndarray:
    """D minor, four bars in a circle. `levels` says from which second on how full the arrangement is, 0 to 1."""
    track = np.zeros((2, int(seconds * SR)))
    chords = [(38, (57, 62, 65, 69)), (34, (58, 62, 65, 70)), (41, (57, 60, 65, 69)), (36, (55, 60, 64, 67))]
    bar, kick_, hat_ = 4 * BEAT, kick(), hat()
    for n in range(int(seconds / bar) + 1):
        root, notes = chords[(n // 2) % 4]
        start = n * bar
        full = [v for t, v in levels if t <= start + bar / 2][-1]
        if n % 2 == 0:
            for i, note in enumerate(notes):
                add(track, pad(note, 2 * bar), start, 1, (i - 1.5) / 2.2)
            add(track, pad(root, 2 * bar), start, 1.1)
        if full > 0.25:
            order = (0, 2, 1, 3, 2, 0, 3, 1)
            for i in range(8):
                if full > 0.5 or i % 2 == 0:
                    note = notes[order[(i + n) % 8]] + (12 if i % 4 == 3 else 0)
                    for echo in range(3):
                        add(track, pluck(note), start + i * BEAT / 2 + echo * BEAT * 0.75, full * 0.5 ** echo * 0.8,
                            0.55 * (-1) ** (i + echo))
        if full > 0.4:
            for at, length in ((0, 1.4), (1.5, 0.9), (2.5, 1.3)):
                add(track, bass(root, length * BEAT), start + at * BEAT, full)
        if full > 0.6:
            for b in range(4):
                add(track, kick_, start + b * BEAT, full * (1 if b % 2 == 0 else 0.6))
                add(track, hat_, start + (b + 0.5) * BEAT, full, 0.3)
    tail = np.exp(-np.arange(int(2.2 * SR)) / SR * 2.6)
    for c in range(2):
        room = filtered(rng.standard_normal(len(tail)) * tail, low=4200, high=250)
        track[c] += 0.22 * fftconvolve(track[c], room / np.sqrt(np.sum(room ** 2)))[:track.shape[1]]
        track[c] = filtered(track[c], low=9000, high=32)
    t = np.arange(track.shape[1]) / SR
    return track * np.minimum(1, t / 1.5) * np.clip((seconds - t) / 3, 0, 1) ** 1.5


def effect(name: str) -> np.ndarray:
    def tone(f: float, seconds: float, decay: float) -> np.ndarray:
        t = np.arange(int(seconds * SR)) / SR
        return np.sin(2 * np.pi * f * t) * np.exp(-t * decay) * np.minimum(1, t / 0.002)

    if name == "tick":
        return tone(1850, 0.07, 75) * 0.12 + tone(3700, 0.07, 110) * 0.04
    if name == "key":
        noise = rng.standard_normal(int(0.03 * SR))
        return filtered(noise * np.exp(-np.arange(len(noise)) / SR * 190), low=5000, high=900) * 0.18
    if name == "click":
        x = tone(1200, 0.09, 80) * 0.18
        x[int(0.045 * SR):] += tone(800, 0.09, 90)[:len(x) - int(0.045 * SR)] * 0.12
        return x
    if name == "low":
        t = np.arange(int(0.7 * SR)) / SR
        return np.sin(2 * np.pi * (88 * t - 22 * t * t)) * np.exp(-t * 6) * np.minimum(1, t / 0.005) * 0.42
    if name == "whoosh":
        t = np.arange(int(0.8 * SR)) / SR
        return filtered(rng.standard_normal(len(t)), low=2600, high=350) * np.sin(np.pi * t / 0.8) ** 2 * 0.13
    if name == "rise":
        t = np.arange(int(1.4 * SR)) / SR
        return np.sin(2 * np.pi * (180 * t + 130 * t * t)) * (t / 1.4) ** 2 * np.clip((1.4 - t) / 0.15, 0, 1) * 0.06
    if name == "chime":
        x = np.zeros(int(1.8 * SR))
        for i, note in enumerate((74, 81, 86)):
            y, at = tone(hz(note), 1.4, 4) + 0.3 * tone(hz(note) * 2, 1.4, 7), int(i * 0.075 * SR)
            x[at:at + len(y)] += y * 0.085
        return x
    raise ValueError(name)


def stamp(seconds: float, dot: str) -> str:
    ms = round(seconds * 1000)
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02}{dot}{ms % 1000:03}"


def captions(video: dict) -> list[tuple[float, float, str]]:
    """Break each spoken line into pieces of at most two short rows, at the ends of sentences where possible."""
    found = []
    for scene in video["scenes"]:
        for line in scene["lines"]:
            pieces, piece = [], ""
            for word in line["text"].split():
                if piece and (len(piece) + len(word) > 78 or (piece[-1] in ".?" and len(piece) > 30)):
                    pieces.append(piece)
                    piece = ""
                piece = f"{piece} {word}".strip()
            pieces.append(piece)
            start, total = scene["start"] + line["start"], sum(map(len, pieces))
            for text in pieces:
                stop = start + (line["end"] - line["start"]) * len(text) / total
                if len(text) > 42:
                    middle = len(text) / 2
                    cut = min((i for i, c in enumerate(text) if c == " "), key=lambda i, m=middle: abs(i - m))
                    text = f"{text[:cut]}\n{text[cut + 1:]}"
                found.append((start, stop, text))
                start = stop
    return found


LEVELS = {"problem": 0.3, "title": 0.8, "blind": 0.5, "loop": 0.7, "terminal": 0.55, "mutation": 0.65, "improve": 0.85,
          "defect": 0.45, "gate": 0.75, "report": 0.7, "workflow": 0.8, "end": 0.6}


def main() -> None:
    timing = json.loads((BUILD / "timing.json").read_text(encoding="utf-8"))
    for name, video in timing.items():
        voice = np.zeros(int(video["seconds"] * SR))
        effects = np.zeros((2, len(voice)))
        for n, scene in enumerate(video["scenes"]):
            for line in scene["lines"]:
                x, rate = sf.read(BUILD / "voice" / line["file"])
                x = resample_poly(x, SR // 1000, rate // 1000)
                i = int((scene["start"] + line["start"]) * SR)
                voice[i:i + len(x)] += x[:len(voice) - i]
            for s in json.loads((BUILD / f"{name}-{n:02}.json").read_text()):
                add(effects, effect(s["name"]), scene["start"] + s["t"], s["level"])
        voice = filtered(voice, high=75)
        voice *= 0.1 / np.sqrt(np.mean(voice[np.abs(voice) > 0.01] ** 2))
        # Duck: follow the loudness of the voice, quickly down and slowly up again.
        step = SR // 200
        loud = np.abs(voice[:len(voice) // step * step]).reshape(-1, step).max(1) > 0.02
        gain, g = np.empty(len(loud)), 1.0
        ahead = np.convolve(loud, np.ones(61), "full")[60:60 + len(loud)] > 0  # begins 0.3 s before the voice
        for i, talking in enumerate(ahead):
            g += ((0.19 if talking else 1) - g) * (0.035 if talking else 0.008)
            gain[i] = g
        gain = np.interp(np.arange(len(voice)), np.arange(len(gain)) * step, gain)
        tune = music(video["seconds"], [(s["start"], LEVELS[s["id"]]) for s in video["scenes"]])
        tune *= 0.085 / np.sqrt(np.mean(tune ** 2))
        mix = voice + tune * gain + effects * 0.55
        mix = np.tanh(mix * 1.1 / 0.9) * 0.9
        sf.write(BUILD / f"{name}.wav", mix.T, SR, subtype="PCM_24")
        cues = captions(video)
        (BUILD / f"{name}.srt").write_text("".join(
            f"{i}\n{stamp(a, ',')} --> {stamp(b, ',')}\n{t}\n\n" for i, (a, b, t) in enumerate(cues, 1)),
            encoding="utf-8")
        (BUILD / f"{name}.vtt").write_text("WEBVTT\n\n" + "".join(
            f"{stamp(a, '.')} --> {stamp(b, '.')}\n{t}\n\n" for a, b, t in cues), encoding="utf-8")
        talk = np.repeat(ahead, step)
        under = np.sqrt(np.mean((tune * gain)[:, :len(talk)][:, talk] ** 2))
        print(f"{name}: {video['seconds']:.1f} s, voice {20 * np.log10(0.1 / under):.1f} dB above the music")


if __name__ == "__main__":
    main()
