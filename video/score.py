"""The music: an original score, written for the acts of the film and played by a soundfont and by formulas.

One idea of five notes runs through it. A lone piano asks it in D minor, the strings hunt with it while the tests are
attacked, and it comes home in D major when the gate opens. Each act gets a whole number of bars, so the music changes
exactly when the picture does. The instruments are FluidR3 (MIT licence); drums, bass and pulse are calculated here.
"""

import numpy as np
import tinysoundfont
from scipy.signal import butter, fftconvolve, sosfilt

SR = 48000
rng = np.random.default_rng(11)
PROGRAM = {"piano": 0, "celesta": 8, "vibes": 11, "bass": 43, "cello": 42, "tremolo": 44, "pizz": 45, "harp": 46,
           "timpani": 47, "strings": 48, "slow": 49, "choir": 52, "trombone": 57, "horn": 60, "taiko": 116}
PAN = {"piano": -0.1, "celesta": 0.35, "vibes": -0.35, "bass": 0.2, "cello": 0.3, "tremolo": -0.3, "pizz": 0.25,
       "harp": -0.4, "timpani": 0, "strings": -0.15, "slow": 0.1, "choir": 0, "trombone": 0.3, "horn": -0.3, "taiko": 0}
LEVEL = {"piano": 1.15, "celesta": 0.6, "vibes": 0.6, "bass": 0.9, "cello": 0.85, "tremolo": 0.5, "pizz": 0.95,
         "harp": 0.8, "timpani": 0.9, "strings": 0.75, "slow": 0.7, "choir": 0.55, "trombone": 0.6, "horn": 0.7,
         "taiko": 1.1}
# Chords as bass note and voicing. Minor for the trouble, major for the answer.
MINOR = [(38, (57, 62, 65)), (34, (58, 62, 65)), (41, (57, 60, 65)), (36, (55, 60, 64))]
DARK = [(38, (57, 62, 65)), (38, (58, 62, 67)), (34, (58, 62, 65)), (33, (57, 61, 64))]
MAJOR = [(38, (57, 62, 66)), (43, (59, 62, 67)), (35, (59, 62, 66)), (45, (57, 61, 64))]
IDEA = [(0, 69), (1, 74), (1.5, 77), (2, 76), (3, 72)]  # beat, note: the question
HOME = [(0, 69), (1, 74), (1.5, 78), (2, 76), (3, 81)]  # and the answer


def band(x: np.ndarray, low: float | None = None, high: float | None = None) -> np.ndarray:
    if low:
        x = sosfilt(butter(2, low, "low", fs=SR, output="sos"), x)
    if high:
        x = sosfilt(butter(2, high, "high", fs=SR, output="sos"), x)
    return x


def put(track: np.ndarray, sound: np.ndarray, at: float, level: float = 1, pan: float = 0) -> None:
    i = int(at * SR)
    if 0 <= i < track.shape[1]:
        part = sound[:track.shape[1] - i]
        track[0, i:i + len(part)] += part * level * np.cos((pan + 1) * np.pi / 4) * 1.414
        track[1, i:i + len(part)] += part * level * np.sin((pan + 1) * np.pi / 4) * 1.414


def boom(size: float = 1) -> np.ndarray:
    t = np.arange(int(1.6 * SR)) / SR
    body = np.sin(2 * np.pi * (40 * t + 5 * (1 - np.exp(-t * 22)))) * np.exp(-t * (4.2 / size))
    return body * 0.8 + band(rng.standard_normal(len(t)), low=900) * np.exp(-t * 26) * 0.5


def kick() -> np.ndarray:
    t = np.arange(int(0.35 * SR)) / SR
    return np.sin(2 * np.pi * (47 * t + 5.5 * (1 - np.exp(-t * 28)))) * np.exp(-t * 11) * 0.75


def shaker() -> np.ndarray:
    t = np.arange(int(0.07 * SR)) / SR
    return band(rng.standard_normal(len(t)), high=6500) * np.exp(-t * 62) * np.minimum(1, t / 0.004) * 0.10


def snap() -> np.ndarray:
    t = np.arange(int(0.25 * SR)) / SR
    return band(rng.standard_normal(len(t)), low=5200, high=900) * np.exp(-t * 24) * 0.26


def pulse(note: int, seconds: float, bright: float) -> np.ndarray:
    """A soft saw through a filter that closes: the electronic heartbeat under the orchestra."""
    t = np.arange(int(seconds * SR)) / SR
    f = 440 * 2 ** ((note - 69) / 12)
    x = sum(np.sin(2 * np.pi * f * d * k * t) / k * np.exp(-t * k * (5 - 3.5 * bright))
            for k in range(1, 9) for d in (0.998, 1.003))
    return x * np.minimum(1, t / 0.004) * np.clip((seconds - t) / 0.03, 0, 1) * 0.10


class Score:
    def __init__(self, seconds: float) -> None:
        self.notes: dict[str, list] = {}
        self.own = np.zeros((2, int(seconds * SR)))
        self.seconds = seconds

    def play(self, who: str, at: float, note: int, length: float, force: float) -> None:
        self.notes.setdefault(who, []).append((at + float(rng.normal(0, 0.004)), note, length, min(1, force)))

    def chord(self, who: str, at: float, notes, length: float, force: float) -> None:
        for n in notes:
            self.play(who, at, n, length, force)

    def render(self, soundfont: str) -> np.ndarray:
        mix = self.own.copy()
        for who, notes in self.notes.items():
            synth = tinysoundfont.Synth(samplerate=SR, gain=0)
            synth.program_select(0, synth.sfload(soundfont), 0, PROGRAM[who])
            events = sorted([(t, 1, n, f) for t, n, _, f in notes] + [(t + d, 0, n, 0) for t, n, d, _ in notes])
            out, done = [], 0
            for t, on, note, force in events:
                at = max(done, int(t * SR))
                if at > done:
                    out.append(np.frombuffer(synth.generate(at - done), np.float32).reshape(-1, 2).copy())
                    done = at
                if on:
                    synth.noteon(0, note, int(force * 127))
                else:
                    synth.noteoff(0, note)
            out.append(np.frombuffer(synth.generate(SR * 4), np.float32).reshape(-1, 2).copy())
            stem = np.concatenate(out).T[:, :mix.shape[1]] * LEVEL[who]
            left, right = np.cos((PAN[who] + 1) * np.pi / 4) * 1.3, np.sin((PAN[who] + 1) * np.pi / 4) * 1.3
            mix[0, :stem.shape[1]] += stem[0] * left
            mix[1, :stem.shape[1]] += stem[1] * right
        t = np.arange(int(2.6 * SR)) / SR
        for c in range(2):  # a hall, different on each side
            hall = band(rng.standard_normal(len(t)), low=5200, high=220) * np.exp(-t * 2.3) * np.minimum(1, t / 0.02)
            wet = fftconvolve(mix[c], hall / np.sqrt(np.sum(hall ** 2)))[:mix.shape[1]]
            mix[c] = band(mix[c] + 0.30 * wet, high=30)
        return mix


def compose(film: dict, acts: list[dict], cue, soundfont: str) -> np.ndarray:
    """`cue(act, line, part)` is the second at which that part of a spoken line is reached."""
    s = Score(film["seconds"])
    kick_, shake, snap_, boom_ = kick(), shaker(), snap(), boom()
    taken: dict[str, int] = {}

    def bars(act: dict, bpm: float) -> tuple[list[float], float]:
        n = max(1, round((act["end"] - act["start"]) * bpm / 240))
        size = (act["end"] - act["start"]) / n
        return [act["start"] + i * size for i in range(n)], size / 4

    def idea(who: str, at: float, beat: float, force: float, notes=IDEA, shift: int = 0, last: float = 2) -> None:
        for i, (b, n) in enumerate(notes):
            length = beat * (last if i == len(notes) - 1 else 0.95)
            s.play(who, at + b * beat, n + shift, length, force * (1 - 0.05 * i))

    def engine(at: float, beat: float, chord, force: float, who: str = "strings", sixteenths: bool = False) -> None:
        root, notes = chord
        steps, pattern = (16, (0, 2, 1, 2)) if sixteenths else (8, (0, 1, 2, 1))
        for i in range(steps):
            accent = 1 if i % 4 == 0 else 0.72
            s.play(who, at + i * 4 * beat / steps, notes[pattern[i % 4]], beat * 1.6 / (steps / 4), force * accent)

    def beat_(at: float, beat: float, force: float, busy: float = 0.5, chord=None) -> None:
        for b in range(4):
            put(s.own, kick_, at + b * beat, force * (1 if b % 2 == 0 else 0.7))
            if busy > 0.3:
                put(s.own, shake, at + (b + 0.5) * beat, force, 0.35)
            if busy > 0.6:
                put(s.own, shake, at + (b + 0.25) * beat, force * 0.6, -0.35)
                put(s.own, shake, at + (b + 0.75) * beat, force * 0.6, -0.35)
            if busy > 0.5 and b % 2:
                put(s.own, snap_, at + b * beat, force * 0.8, 0.1)
        if chord:
            for i in range(8):
                put(s.own, pulse(chord[0] + (12 if i % 4 == 3 else 0), beat * 0.48, busy), at + i * beat / 2,
                    force * (1 if i % 2 == 0 else 0.7), 0.15 * (-1) ** i)

    def drums(at: float, beat: float, force: float) -> None:
        for b, f in ((0, 1), (0.75, 0.5), (1.5, 0.75), (2, 0.9), (2.75, 0.5), (3, 0.6), (3.5, 0.8)):
            s.play("taiko", at + b * beat, 48 if f > 0.7 else 52, beat, force * f)

    for act in acts:
        name = act["id"]
        taken[name] = taken.get(name, 0) + 1
        start, end = act["start"], act["end"]
        if name == "cold":
            at, beat = bars(act, 72)
            for i, t in enumerate(at[:-1] if len(at) > 3 else at):
                idea("piano", t, beat, 0.42, shift=0 if i % 2 == 0 else -5, last=3)
                s.chord("slow", t, (38, 50), 4 * beat, 0.26 + 0.04 * i)
                if i:
                    s.play("celesta", t + 3.5 * beat, 86, beat, 0.3)
            s.chord("tremolo", end - 2.2, (57, 58), 2.0, 0.34)
        elif name == "mirror":
            at, beat = bars(act, 84)
            for i, t in enumerate(at):
                chord = DARK[i % 4]
                idea("pizz", t, beat, 0.6)
                idea("pizz", t + beat / 2, beat, 0.4, shift=12)  # the reflection
                s.play("cello", t, chord[0] + 12, 4 * beat, 0.42)
                s.chord("slow", t, chord[1], 4 * beat, 0.24)
            s.chord("tremolo", end - 2.4, (62, 65, 68), 2.3, 0.42)
        elif name == "title":
            at, beat = bars(act, 88)
            put(s.own, boom_, start + 0.45, 0.9)
            for i, t in enumerate(at):
                chord = MINOR[i % 4]
                s.chord("horn", t, (chord[1][0], chord[1][1]), 4 * beat, 0.62)
                s.chord("strings", t, [n + 12 for n in chord[1]], 4 * beat, 0.5)
                s.chord("trombone", t, (chord[0], chord[0] + 12), 4 * beat, 0.5)
                s.play("bass", t, chord[0], 4 * beat, 0.7)
                idea("strings", t, beat, 0.62, shift=12)
                s.play("timpani", t, 38, 2 * beat, 0.7)
        elif name in ("blind", "edge"):
            at, beat = bars(act, 84 if name == "blind" else 92)
            for i, t in enumerate(at):
                chord = DARK[i % 4]
                s.chord("tremolo", t, chord[1][:2], 4 * beat, 0.30)
                s.play("bass", t, chord[0], 4 * beat, 0.5)
                for k in range(8):
                    note = chord[1][k % 3] + 12 * (1 + (k // 3) % 2)
                    s.play("harp" if name == "blind" else "pizz", t + k * beat / 2, note, beat, 0.42 - 0.02 * (k % 4))
                if name == "edge":
                    idea("celesta", t, beat, 0.42, shift=12)
                    beat_(t, beat, 0.22, 0.2)
        elif name == "compare":
            at, beat = bars(act, 96)
            for i, t in enumerate(at):
                chord, grow = DARK[i % 4], i / max(1, len(at) - 1)
                engine(t, beat, chord, 0.34 + 0.2 * grow, "strings")
                s.play("cello", t, chord[0] + 12, 4 * beat, 0.5)
                s.play("bass", t, chord[0], 4 * beat, 0.55)
                beat_(t, beat, 0.25 + 0.25 * grow, 0.35)
        elif name == "agent":
            at, beat = bars(act, 104)
            for i, t in enumerate(at):
                chord, quiet = MINOR[i % 4], t > cue("agent", 1, 0) - 0.5 and t < cue("agent", 2, 0) - 0.5
                beat_(t, beat, 0.42 if quiet else 0.6, 0.45 if quiet else 0.75, chord)
                engine(t, beat, chord, 0.32 if quiet else 0.46, "pizz" if quiet else "strings")
                if not quiet and i % 2 == 0:
                    idea("vibes", t, beat, 0.5, shift=12)
                s.chord("slow", t, chord[1], 4 * beat, 0.26)
        elif name in ("attack1", "attack2"):
            final = name == "attack2"
            at, beat = bars(act, 116)
            stop = cue(name, 1, 0.9) if final else cue(name, 0, 0.4) if film["short"] else cue(name, 2, 0.6)
            for i, t in enumerate(at):
                chord = (MINOR if final else DARK)[i % 4]
                if t < stop:
                    engine(t, beat, chord, 0.52 + (0.12 if final else 0), "strings", True)
                    drums(t, beat, 0.75 + (0.15 if final else 0))
                    beat_(t, beat, 0.62, 0.75, chord)
                    s.chord("trombone", t, (chord[0], chord[0] + 12), beat * 1.2, 0.72)
                    if final or i % 2:
                        idea("horn", t, beat, 0.62, shift=-12)
                elif not final:  # twelve got through: the floor falls away
                    s.chord("slow", t, (38, 50, 57), 4 * beat, 0.3)
                    s.play("cello", t, 38, 4 * beat, 0.4)
                    idea("piano", t, beat, 0.34, shift=-12)
            if final:
                put(s.own, boom_, stop, 1.0)
                s.chord("strings", stop, (62, 66, 69, 74, 78), end - stop, 0.7)
                s.chord("horn", stop, (57, 62, 66), end - stop, 0.7)
                s.chord("choir", stop, (62, 66, 69), end - stop, 0.6)
                s.play("bass", stop, 38, end - stop, 0.8)
        elif name == "reject":
            slam = cue("reject", 0, 0.25 if film["short"] else 0.82)
            at, beat = bars(act, 80)
            s.chord("tremolo", start, (50, 57, 58), slam - start, 0.5)
            put(s.own, boom(1.6), slam, 1.3)
            s.chord("trombone", slam, (26, 38, 45), 3.4, 0.95)
            s.chord("timpani", slam, (38,), 2, 1)
            for i, t in enumerate(at):
                if t > slam + 0.5:
                    s.chord("slow", t, DARK[i % 4][1], 4 * beat, 0.32)
                    s.play("bass", t, DARK[i % 4][0], 4 * beat, 0.55)
                    engine(t, beat, DARK[i % 4], 0.36, "pizz")
                    beat_(t, beat, 0.3, 0.2)
        elif name == "forge":
            at, beat = bars(act, 108)
            for i, t in enumerate(at):
                chord, grow = MINOR[i % 4], i / max(1, len(at) - 1)
                engine(t, beat, chord, 0.4 + 0.22 * grow, "strings", grow > 0.45)
                beat_(t, beat, 0.4 + 0.25 * grow, 0.4 + 0.4 * grow, chord)
                idea("horn", t, beat, 0.4 + 0.2 * grow)
                if grow > 0.3:
                    drums(t, beat, 0.4 + 0.3 * grow)
        elif name == "defect":
            at, beat = bars(act, 76)
            green = cue("defect", 0, 0.93) if film["short"] else cue("defect", 3, 0.4)
            for i, t in enumerate(at):
                chord = (MAJOR if t >= green - 0.5 else DARK)[i % 4]
                warm = t >= green - 0.5
                s.chord("slow", t, chord[1], 4 * beat, 0.42 if warm else 0.3)
                s.play("cello", t, chord[0] + 12, 4 * beat, 0.45)
                idea("piano", t, beat, 0.46, HOME if warm else IDEA, last=3)
                if not warm:
                    for b in range(4):
                        put(s.own, kick_, t + b * beat, 0.22)
            s.chord("strings", green, (66, 69, 74), min(3.2, end - green), 0.5)
        elif name == "open":
            at, beat = bars(act, 92)
            for i, t in enumerate(at):
                s.chord("strings", t, [n + 12 for n in MAJOR[i % 4][1]], 4 * beat, 0.72)
                s.chord("horn", t, MAJOR[i % 4][1], 4 * beat, 0.7)
                s.chord("choir", t, [n + 12 for n in MAJOR[i % 4][1]], 4 * beat, 0.6)
                s.play("bass", t, MAJOR[i % 4][0], 4 * beat, 0.8)
                idea("strings", t, beat, 0.75, HOME, 12)
                s.play("timpani", t, 38, 4 * beat, 0.8)
        elif name in ("report", "trust"):
            at, beat = bars(act, 100 if name == "report" else 106)
            for i, t in enumerate(at):
                chord = (MAJOR if name == "report" else MINOR)[i % 4]
                beat_(t, beat, 0.34 if name == "report" else 0.5, 0.45 if name == "report" else 0.7, chord)
                engine(t, beat, chord, 0.4, "piano" if name == "report" else "pizz")
                s.chord("slow", t, chord[1], 4 * beat, 0.27)
                if i % 2 == 0:
                    idea("vibes" if name == "report" else "pizz", t, beat, 0.42, HOME if name == "report" else IDEA, 12)
        elif name == "live":
            at, beat = bars(act, 66)
            shut = cue("live", 1, 0.12)
            for i, t in enumerate(at):
                s.chord("slow", t, (38, 45, 50), 4 * beat, 0.3)
                for b in range(8):  # a clock
                    s.play("pizz", t + b * beat / 2, 74 if b % 2 == 0 else 69, 0.2, 0.32)
                if t < shut:
                    s.chord("tremolo", t, (57, 58) if i % 2 else (57, 62), 4 * beat, 0.26)
            put(s.own, boom(1.4), shut, 1.1)
            s.chord("trombone", shut, (26, 38, 45), 3, 0.8)
        elif name == "close":
            at, beat = bars(act, 72)
            for i, t in enumerate(at):
                idea("piano", t, beat, 0.46, HOME, 0 if i % 2 == 0 else -5, 3)
                s.chord("slow", t, MAJOR[i % 4][1], 4 * beat, 0.3 + 0.05 * i)
                s.play("cello", t, MAJOR[i % 4][0] + 12, 4 * beat, 0.4)
        elif name == "end":
            hit = cue("end", 0, 0) - 0.12
            put(s.own, boom_, hit, 1)
            long = film["seconds"] - hit
            idea("strings", hit, 0.62, 0.72, HOME, 12, 3)
            idea("horn", hit, 0.62, 0.62, HOME, -12, 3)
            s.chord("strings", hit, (62, 66, 69), 2.5, 0.62)
            s.play("bass", hit, 38, long, 0.75)
            s.play("timpani", hit, 38, 2, 0.85)
            last = cue("end", 0, 1)
            s.chord("strings", last, (62, 69, 74, 78), film["seconds"] - last, 0.55)
            s.chord("choir", last, (62, 66, 69), film["seconds"] - last, 0.5)
            for i, (_, n) in enumerate(HOME):
                s.play("piano", last + 0.5 + i * 0.42, n + 12, 2, 0.42)
    return s.render(soundfont)
