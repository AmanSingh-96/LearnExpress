"""The offline chain, end to end: speech -> text on this CPU -> rule reader -> key ideas.

    python tools/get_models.py --speech
    python -m eval.speech_bench SPEECH_FOLDER [--noise 10] [--lang hi]
    python -m eval.speech_bench SPEECH_FOLDER --whisper FOLDER --name small      the baseline

Prints word errors, speed (RTF = seconds of computing per second of speech), memory, and the number
that matters: how often the key ideas are still found after the recogniser's mistakes. Speed is the
best of three runs on five answers, because other programs on the machine can only make it slower.
Run it on a Raspberry Pi to see what the Pi can do. Results are collected in eval/results/speech.json.
"""
import argparse
import json
import os
import platform
import resource
import time

import numpy as np

from learnexpress import config, matcher, speech, text

from .run import HERE, load, score


def words(value):
    """Words as sound keys, so "depletion" and "डिप्लीशन" count as the same word."""
    return [text.main_key(token, value) for token in text.tokenize(value)]


def distance(a, b):
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, start=1):
        new = [i]
        for j, y in enumerate(b, start=1):
            new.append(min(row[j] + 1, new[-1] + 1, row[j - 1] + (x != y)))
        row = new
    return row[-1]


def with_noise(samples, snr, rng):
    """Room noise that is louder at low frequencies, like a fan."""
    spectrum = np.fft.rfft(rng.normal(size=len(samples)))
    noise = np.fft.irfft(spectrum / np.sqrt(np.arange(len(spectrum)) + 20), len(samples))
    noise *= np.sqrt((samples ** 2).mean() / (noise ** 2).mean()) * 10 ** (-snr / 20)
    return np.clip(samples + noise, -1, 1).astype(np.float32)


def whisper(folder):
    """What the app used first: Whisper with INT8 weights, from the sherpa-onnx releases.

    It hears at most 30 seconds at a time and needs three times more tokens per second for Hindi
    than for English, so Hindi has to be cut into shorter pieces with a higher token limit.
    """
    import sherpa_onnx
    files = {ending: next(os.path.join(folder, f) for f in os.listdir(folder) if f.endswith(ending))
             for ending in ("encoder.int8.onnx", "decoder.int8.onnx", "tokens.txt")}
    recognizer = sherpa_onnx.OfflineRecognizer.from_whisper(
        encoder=files["encoder.int8.onnx"], decoder=files["decoder.int8.onnx"], tokens=files["tokens.txt"],
        language="en", task="transcribe", num_threads=config.EDGE_THREADS, tail_paddings=800)

    def transcribe(samples, lang):
        began, said, hindi = time.perf_counter(), [], lang == "hi-IN"
        for piece in speech.pieces(samples, 13 if hindi else 27):
            stream = recognizer.create_stream()
            stream.set_option("language", "hi" if hindi else "en")
            stream.set_option("max_tokens_per_second", "25" if hindi else "8")
            stream.accept_waveform(speech.RATE, np.pad(piece, int(speech.PADDING[0] * speech.RATE)))
            recognizer.decode_stream(stream)
            said.append(stream.result.text.strip())
        return " ".join(said), time.perf_counter() - began
    return transcribe


class Kept:
    """Recognised texts in a JSON file, or nothing at all when no folder is given."""

    def __init__(self, folder, name):
        self.path, self.texts = folder and os.path.join(folder, name + ".json"), {}
        if self.path and os.path.exists(self.path):
            with open(self.path, encoding="utf-8") as file:
                self.texts = json.load(file)

    def get(self, key, recognise):
        if key not in self.texts:
            self.texts[key] = recognise()
            if self.path:
                os.makedirs(os.path.dirname(self.path), exist_ok=True)
                with open(self.path, "w", encoding="utf-8") as file:
                    json.dump(self.texts, file, ensure_ascii=False, indent=1)
        return self.texts[key]


def speed(transcribe, clips, lang):
    """Seconds of computing per second of speech."""
    best = [min(transcribe(clip, lang)[1] for _ in range(3)) for clip in clips]
    return round(sum(best) / sum(len(clip) / speech.RATE for clip in clips), 2)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder")
    parser.add_argument("--whisper", metavar="FOLDER", help="measure a Whisper model instead")
    parser.add_argument("--name", default="", help="its size, for the results table")
    parser.add_argument("--noise", type=float, help="signal to noise ratio in dB")
    parser.add_argument("--lang", choices=("en", "hi"))
    parser.add_argument("--texts", metavar="FOLDER", help="keep the recognised texts here, and use them again "
                        "when only the rule reader has changed")
    args = parser.parse_args()
    questions, answers = load()
    guides = {k: matcher.Guide(q["ideas"], q["text"]) for k, q in questions.items()}
    transcribe, rng = whisper(args.whisper) if args.whisper else speech.transcribe, np.random.default_rng(0)
    for lang in [args.lang] if args.lang else ["en", "hi"]:
        errors = total = audio = 0
        heard, perfect, clips = [], [], []
        code = "hi-IN" if lang == "hi" else "en-IN"
        name = f"OpenAI Whisper {args.name}".strip() if args.whisper else speech.MODELS[lang]
        kept = Kept(args.texts, f"{name}-{lang}-{args.noise}".replace(" ", "-"))
        for answer in answers:
            path = os.path.join(args.folder, answer["id"] + ".wav")
            if answer["lang"] != lang or not os.path.exists(path):
                continue
            with open(path, "rb") as file:
                samples = speech.read_wav(file.read())
            if args.noise is not None:
                samples = with_noise(samples, args.noise, rng)
            clips.append(samples)
            said = kept.get(answer["id"], lambda: transcribe(samples, code)[0])
            right = words(answer["text"])
            errors += distance(right, words(said))
            total += len(right)
            audio += len(samples) / speech.RATE
            heard += zip(answer["gold"], [f.status for f in guides[answer["q"]].read(said)])
            perfect += zip(answer["gold"], [f.status for f in guides[answer["q"]].read(answer["text"])])
        result = score(heard)
        row = {"model": name,
               "baseline": bool(args.whisper), "lang": lang, "noise": args.noise, "minutes": round(audio / 60, 1),
               "wer": round(errors / total, 3), "ideaF1": result["f1"],
               "rtf": speed(transcribe, clips[::max(1, len(clips) // 5)][:5], code) if args.noise is None else None,
               "ideaF1FromText": score(perfect)["f1"], "wrongCredited": result["wrongCredited"], "wrong": result["wrong"],
               "memoryMB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024}
        print(row, flush=True)
        save(row)


def save(row):
    path = os.path.join(HERE, "results", "speech.json")
    data = {"rows": []}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as file:
            data = json.load(file)
    key = ("model", "lang", "noise")
    data["rows"] = [r for r in data["rows"] if any(r[k] != row[k] for k in key)] + [row]
    data["rows"].sort(key=lambda r: (r["lang"], r["baseline"], r["model"], r["noise"] is not None, -(r["noise"] or 0)))
    data.update(cores=config.EDGE_THREADS, machine=platform.machine(), measured=time.strftime("%Y-%m-%d"))
    with open(path, "w", encoding="utf-8") as file:
        json.dump(data, file, indent=1)


if __name__ == "__main__":
    main()
