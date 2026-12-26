"""Tests the speech detector (audio_core/vad.c): same output as the Python model? fast? accurate?

    sh audio_core/build.sh && python eval/detector_bench.py SPEECH_FOLDER [--silero silero_vad.onnx]

SPEECH_FOLDER holds clean 16 kHz WAV files (eval/make_speech.py writes them). Noise is added at
known levels, so the right answer for every 20 ms frame is known from the clean file.
"""
import argparse
import ctypes
import glob
import json
import os
import sys
import time
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "audio_core"))
import golden  # noqa: E402

FRAME = golden.FRAME


def native():
    library = ctypes.CDLL(os.path.join(HERE, "..", "audio_core", "libvad.so"))
    library.vad_buffer.restype = ctypes.POINTER(ctypes.c_int16)
    return library


def run_c(library, samples):
    buffer, rows = library.vad_buffer(), []
    library.vad_reset()
    for start in range(0, len(samples) - FRAME + 1, FRAME):
        ctypes.memmove(buffer, samples[start:start + FRAME].astype(np.int16).tobytes(), FRAME * 2)
        rows.append((library.vad_step(), library.vad_level_q8(), library.vad_floor_q8(), library.vad_clipped()))
    return rows


def truth(clean):
    """Speech = louder than 40 dB below the loudest frame; gaps under 0.3 s belong to the speech."""
    frames = clean[:len(clean) // FRAME * FRAME].reshape(-1, FRAME).astype(float)
    level = 10 * np.log10((frames ** 2).mean(1) + 1e-9)
    mask = level > level.max() - 40
    on = np.flatnonzero(mask)
    for a, b in zip(on, on[1:]):
        if b - a <= 15:
            mask[a:b] = True
    return mask


def noise(kind, n, rng, talkers):
    if kind == "babble":  # five other people talking in the background
        mix = np.zeros(n)
        for clip in rng.choice(len(talkers), 5, replace=False):
            mix += np.resize(np.roll(talkers[clip], rng.integers(16000)), n)
        return mix
    white = np.fft.rfft(rng.normal(size=n))  # "fan": louder at low frequencies, like a room
    return np.fft.irfft(white / np.sqrt(np.arange(len(white)) + 20), n)


def silero_mask(path, samples):
    import sherpa_onnx
    config = sherpa_onnx.VadModelConfig()
    config.silero_vad.model, config.silero_vad.min_silence_duration, config.sample_rate = path, 0.3, 16000
    detector = sherpa_onnx.VoiceActivityDetector(config, buffer_size_in_seconds=120)
    mask, audio = np.zeros(len(samples) // FRAME, bool), samples.astype(np.float32) / 32768
    for i in range(0, len(audio) - 511, 512):
        detector.accept_waveform(audio[i:i + 512])
    detector.flush()
    while not detector.empty():
        part = detector.front
        mask[part.start // FRAME:(part.start + len(part.samples)) // FRAME] = True
        detector.pop()
    return mask


def scores(pairs):
    tp = sum((t & p).sum() for t, p in pairs)
    fp = sum((~t & p).sum() for t, p in pairs)
    fn = sum((t & ~p).sum() for t, p in pairs)
    tn = sum((~t & ~p).sum() for t, p in pairs)
    return {"f1": round(float(2 * tp / (2 * tp + fp + fn)), 4), "missed": round(float(fn / (fn + tp)), 3),
            "falseAlarm": round(float(fp / (fp + tn)), 3)}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder")
    parser.add_argument("--silero")
    parser.add_argument("--clips", type=int, default=24)
    args = parser.parse_args()
    library, rng = native(), np.random.default_rng(7)
    clips = []
    for path in sorted(glob.glob(os.path.join(args.folder, "*.wav")))[:args.clips]:
        with wave.open(path) as file:
            clips.append(np.frombuffer(file.readframes(file.getnframes()), np.int16).astype(float))

    result = {"wasmBytes": os.path.getsize(os.path.join(HERE, "..", "static", "wasm", "vad.wasm")),
              "stateBytes": library.vad_state_bytes(), "clips": len(clips), "rows": []}
    frames = equal = 0
    for snr in (30, 20, 10, 5):
        for kind in ("fan", "babble"):
            ours, theirs, ends = [], [], []
            for clip in clips:
                clean = np.concatenate([np.zeros(24000), clip, np.zeros(32000)])
                n = noise(kind, len(clean), rng, clips)
                n *= np.sqrt((clip ** 2).mean() / (n ** 2).mean()) * 10 ** (-snr / 20)
                samples = np.clip(clean + n, -32768, 32767).astype(np.int16)
                right, rows = truth(clean), run_c(library, samples)
                if frames < 6000:  # the Python model is slow, so it checks the first two minutes
                    slow = golden.run(samples.tolist())
                    frames, equal = frames + len(rows), equal + sum(a == b for a, b in zip(rows, slow))
                mask = np.array([r[0] for r in rows], bool)
                ours.append((right, mask))
                last = np.flatnonzero(right)[-1]
                quiet = np.flatnonzero(~mask[last:])
                if len(quiet):
                    ends.append(quiet[0] * 20)
                if args.silero:
                    theirs.append((right, silero_mask(args.silero, samples)))
            row = {"noise": kind, "snr": snr, **scores(ours), "endDelayMs": int(np.median(ends)) if ends else None}
            if theirs:
                row["silero"] = scores(theirs)
            result["rows"].append(row)
            print(row, flush=True)
    result["comparedFrames"], result["identicalFrames"] = frames, equal
    one = np.clip(clips[0][:FRAME], -32768, 32767)
    ctypes.memmove(library.vad_buffer(), one.astype(np.int16).tobytes(), FRAME * 2)
    began = time.perf_counter()
    for _ in range(300000):
        library.vad_step()
    result["microsecondsPerFrame"] = round((time.perf_counter() - began) / 300000 * 1e6, 2)
    print({k: v for k, v in result.items() if k != "rows"})
    with open(os.path.join(HERE, "results", "detector.json"), "w") as file:
        json.dump(result, file, indent=1)


if __name__ == "__main__":
    main()
