"""Speak video/script.json with Qwen3-TTS (Apache 2.0), a free speech model that runs locally, also on a processor.

    python video/narrate.py takes [number]   records every line, and up to that many takes of the weak ones
    python video/narrate.py cut              picks the best take of each line and writes build/timing.json

A take is recorded again only if its text or its direction changed. `cut` listens to every take with a speech
recogniser, drops takes in which a word is wrong, and prefers the ones that fit the rest of the performance in
pitch and pace. takes.json overrules it: {"first 24 characters of the line": take number}.
"""

import hashlib
import json
import re
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
BUILD = HERE / "build"
SPEAKER, MODEL = "Ryan", "Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice"
DIRECTION = ("An experienced technology presenter telling a story to a small room. Warm, confident, natural "
             "conversational pace, clear emphasis on the words that matter. ")
MOOD = {"cold": "Quiet and intriguing.", "mirror": "Wry, with a knowing smile.", "title": "Assured, with quiet pride.",
        "blind": "Curious.", "edge": "Curious and precise.", "compare": "Building tension.", "agent": "Energetic.",
        "attack1": "Low, tense and controlled.", "reject": "Firm and serious.",
        "forge": "Determined, gathering energy.", "defect": "Focused, a discovery.",
        "attack2": "Quiet suspense, controlled, then quiet satisfaction.",
        "open": "Uplifting.", "report": "Clear and helpful.", "trust": "Confident, dry and matter of fact.",
        "live": "Candid and dry.", "close": "Sincere and calm.", "end": "Calm, low and conclusive."}


def lines(script: dict) -> list[dict]:
    found = []
    for name, video in script.items():
        for act, say, pause, *text in video["lines"]:
            direction = DIRECTION + MOOD[act]
            key = hashlib.sha256(f"{MODEL}|{SPEAKER}|{direction}|{say}".encode()).hexdigest()[:12]
            found.append({"video": name, "act": act, "say": say, "pause": pause, "text": text[0] if text else say,
                          "direction": direction, "key": key})
    return found


def trim(audio: np.ndarray, rate: int) -> np.ndarray:
    loud = np.flatnonzero(np.abs(audio) > 0.012 * np.abs(audio).max() / 0.6)
    return audio[max(0, loud[0] - rate // 40):loud[-1] + rate // 7]


def heard_so_far() -> dict:
    store = BUILD / "takes" / "judged.json"
    return json.loads(store.read_text()) if store.is_file() else {}


def good(take: dict, line: dict) -> bool:
    """Every word right, not oddly high or low, and neither rushed nor dragging."""
    return take["right"] and 105 < take["pitch"] < 215 and 7.8 < len(line["say"]) / take["seconds"] < 16.5


def record(wanted: list[dict], takes: int) -> None:
    import torch
    from qwen_tts import Qwen3TTSModel
    model = Qwen3TTSModel.from_pretrained(MODEL, device_map="cpu", dtype=torch.float32)
    for take in range(1, takes + 1):
        known = heard_so_far() if take > 1 else {}
        for line in wanted:
            file = BUILD / "takes" / f"{line['key']}-{take}.wav"
            if file.is_file() or any(good(v, line) for k, v in known.items() if k.startswith(line["key"])):
                continue
            torch.manual_seed(take)
            audio, rate = model.generate_custom_voice(text=line["say"], language="English", speaker=SPEAKER,
                                                      instruct=line["direction"], max_new_tokens=600)
            sf.write(file, trim(audio[0], rate), rate)
            print(take, line["act"], round(len(audio[0]) / rate, 1), line["say"][:60], flush=True)


NUMBERS = {w: str(n) for n, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve".split())} | {
    "fourteen": "14", "sixteen": "16", "eighty-four": "84", "twenty-eight": "28", "thirty-five": "35",
    "seventy-nine": "79", "one hundred": "100"}


def words(text: str) -> list[str]:
    for old, new in {"a.i.": "ai", "$": "", "%": " percent", "caseforge": "case forge", "model's": "model"}.items():
        text = text.lower().replace(old, new)
    for word, digit in sorted(NUMBERS.items(), key=lambda x: -len(x[0])):
        text = re.sub(rf"\b{word}\b", digit, text)
    return re.sub(r"[^a-z0-9 ]", "", text.replace("-", " ").replace(" dollars", "")).split()


def align(line: dict, spoken: list, seconds: float) -> tuple[list, list]:
    """When each word is said, and which part of the text (0 to 1) has been said at which second."""
    say = line["say"]
    count, ends = 0, []
    for m in re.finditer(r"\s|$", say):  # where each word of the text ends
        n = len(words(say[:m.start()]))
        ends += [m.start()] * (n - count)
        count = max(n, count)
    starts, heard, text = [], [], ""
    for start, end, word in spoken:
        text += word
        n = len(words(text))
        starts += [start] * (n - len(starts))
        heard += [end] * (n - len(heard))
    if len(starts) != len(ends):
        raise SystemExit(f"cannot align: {say}\n{text}")
    beats, last = [[0, 0]], 0.0
    for i, end in enumerate(ends):
        begin = say.rfind(" ", 0, max(0, end - 1)) + 1
        for at, second in ((begin, starts[i]), (end, heard[i])):
            if second > last + 0.01 and at / len(say) > beats[-1][0] and second < seconds:
                beats.append([round(at / len(say), 3), round(second, 2)])
                last = second
    if beats[-1][0] >= 1:
        beats.pop()
    return [round(x, 2) for x in starts], [*beats, [1, seconds]]


def pitch(audio: np.ndarray, rate: int) -> float:
    found = []
    size = rate // 20
    for i in range(0, len(audio) - size, rate // 50):
        x = audio[i:i + size]
        if np.sqrt(np.mean(x ** 2)) > 0.02:
            match = np.correlate(x, x, "full")[size - 1:]
            k = rate // 400 + int(np.argmax(match[rate // 400:rate // 60]))
            if match[k] > 0.45 * match[0]:
                found.append(rate / k)
    return float(np.median(found)) if found else 0.0


def judge(wanted: list[dict], known: dict) -> dict:
    from faster_whisper import WhisperModel
    from scipy.signal import resample_poly
    model = None
    for line in wanted:
        for file in sorted((BUILD / "takes").glob(f"{line['key']}-*.wav")):
            if file.stem in known:
                continue
            model = model or WhisperModel("small.en", compute_type="int8", cpu_threads=3)
            audio, rate = sf.read(file, dtype="float32")
            step = rate // 20
            level = np.sqrt((audio[:len(audio) // step * step].reshape(-1, step) ** 2).mean(1))
            if (lead := int(np.argmax(level > 0.028)) * step - rate // 6) > rate // 10:  # breath
                audio = audio[lead:]
                audio[:rate // 25] *= np.linspace(0, 1, rate // 25)
                sf.write(file, audio, rate)
            small = resample_poly(audio, 2, 3).astype("float32")
            found = list(model.transcribe(small, beam_size=3, word_timestamps=True)[0])
            heard = " ".join(s.text for s in found).strip()
            spoken = [[float(w.start), float(w.end), w.word] for s in found for w in s.words]
            known[file.stem] = {"heard": heard, "right": words(heard) == words(line["say"]), "spoken": spoken,
                                "seconds": round(len(audio) / rate, 2), "pitch": round(pitch(audio, rate))}
    return known


def cut(script: dict, wanted: list[dict]) -> None:
    store = BUILD / "takes" / "judged.json"
    known = judge(wanted, heard_so_far())
    store.write_text(json.dumps(known, indent=1))
    usual = np.median([known[k]["pitch"] for k in known])
    timing, choose = {}, json.loads((HERE / "takes.json").read_text()) if (HERE / "takes.json").is_file() else {}
    for name, video in script.items():
        at, found = 0.0, []
        for line in (x for x in wanted if x["video"] == name):
            takes = {k: v for k, v in known.items() if k.startswith(line["key"])}
            pace = {k: len(line["say"]) / v["seconds"] for k, v in takes.items()}

            def cost(k: str, takes: dict = takes, pace: dict = pace) -> float:
                return (0 if takes[k]["right"] else 10) + abs(12 * np.log2(takes[k]["pitch"] / usual)) / 2 \
                    + abs(pace[k] - 14) / 3

            best = min(takes, key=cost)
            if number := choose.get(line["say"][:24]):
                best = f"{line['key']}-{number}"
            at += line["pause"]
            seconds = known[best]["seconds"]
            said, beats = align(line, known[best]["spoken"], seconds)
            found.append({"act": line["act"], "text": line["text"], "file": f"takes/{best}.wav",
                          "start": round(at, 3), "end": round(at + seconds, 3), "words": said, "beats": beats})
            flag = "" if known[best]["right"] else "  HEARD: " + known[best]["heard"]
            print(f"{at:6.1f} {seconds:5.1f}s {known[best]['pitch']:4d}Hz {pace[best]:4.1f}c/s take {best[-1]} "
                  f"{line['say'][:50]}{flag}")
            at += seconds
        timing[name] = {"title": video["title"], "seconds": round(at + video["tail"], 2), "lines": found}
        print(name, timing[name]["seconds"])
    (BUILD / "timing.json").write_text(json.dumps(timing, indent=1), encoding="utf-8")


def main() -> None:
    script = json.loads((HERE / "script.json").read_text(encoding="utf-8"))
    (BUILD / "takes").mkdir(parents=True, exist_ok=True)
    if sys.argv[1] == "takes":
        record(lines(script), int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    else:
        cut(script, lines(script))


if __name__ == "__main__":
    main()
