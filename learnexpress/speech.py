"""Speech on this machine: the words, and "is it the same person?". No internet, no GPU.

Three NVIDIA models, run on a normal CPU through ONNX Runtime (inside the sherpa-onnx package):

    English   Parakeet TDT 0.6B    hears the whole answer at once
    Hindi     Nemotron ASR 0.6B    works through it in steps of 1.1 seconds; English words are fine too
    Voice     TitaNet small        turns a voice into 192 numbers

Their weights are stored as 8-bit integers instead of 32-bit floats (INT8). That makes the files
about four times smaller, and the CPU does more of the maths per instruction.

The models are optional. tools/get_models.py downloads them; without them the app uses the cloud
or the browser's own captions. Voiceprints are compared in memory and never saved: only the
likeness number is kept.
"""
import io
import os
import sys
import threading
import time
import wave

from . import config

RATE = 16000
MODELS = {"en": "NVIDIA Parakeet TDT 0.6B", "hi": "NVIDIA Nemotron 3.5 ASR 0.6B"}
FILES = ("encoder.int8.onnx", "decoder.int8.onnx", "joiner.int8.onnx", "tokens.txt")
PADDING = (0.6, 1.2)  # seconds of silence before and after: without it the first and last words get lost
LONGEST_PIECE = 60  # seconds; Parakeet's memory grows with the square of the length

SAME_VOICE = 0.45  # in eval/RESULTS.md the same person scored 0.69 or more, other people 0.41 or less
VOICE_SECONDS = (3, 8)  # shorter says too little; longer only costs memory (8 s fits a 512 MB server)

_lock = threading.Lock()  # one recognition at a time: they would only slow each other down
_loaded = {}


def _path(*parts):
    return os.path.join(config.MODELS_DIR, *parts)


def _installed():
    try:
        import numpy  # noqa: F401
        import sherpa_onnx  # noqa: F401
        return True
    except ImportError:
        return False


def can_transcribe():
    return all(os.path.exists(_path(lang, name)) for lang in MODELS for name in FILES) and _installed()


def can_check_voice():
    return os.path.exists(_path("voice.onnx")) and _installed()


# ---------- audio in ----------

def read_wav(data):
    """16 kHz mono 16-bit WAV bytes -> float samples between -1 and 1."""
    import numpy as np
    with wave.open(io.BytesIO(data)) as file:
        if (file.getframerate(), file.getnchannels(), file.getsampwidth()) != (RATE, 1, 2):
            raise ValueError("expected 16 kHz mono 16-bit audio")
        return np.frombuffer(file.readframes(file.getnframes()), dtype=np.int16).astype(np.float32) / 32768


def pieces(samples, longest):
    """Cut long audio at the quietest moment, so no word is cut in half."""
    import numpy as np
    window = RATE // 5
    while len(samples) > (longest + 1) * RATE:
        start = int(longest * 0.6) * RATE
        energy = [float(np.square(samples[i:i + window]).mean()) for i in range(start, longest * RATE, window // 2)]
        cut = start + int(np.argmin(energy)) * (window // 2) + window // 2
        yield samples[:cut]
        samples = samples[cut:]
    yield samples


# ---------- speech to text ----------

def _recognizer(lang):
    if lang not in _loaded:
        import sherpa_onnx
        files = {name.split(".")[0]: _path(lang, name) for name in FILES}
        if lang == "en":
            _loaded[lang] = sherpa_onnx.OfflineRecognizer.from_transducer(
                **files, num_threads=config.EDGE_THREADS, model_type="nemo_transducer")
        else:
            _loaded[lang] = sherpa_onnx.OnlineRecognizer.from_transducer(**files, num_threads=config.EDGE_THREADS)
    return _loaded[lang]


def _english(samples):
    recognizer = _recognizer("en")
    stream = recognizer.create_stream()
    stream.accept_waveform(RATE, samples)
    recognizer.decode_stream(stream)
    return stream.result.text


def _hindi(samples):
    recognizer = _recognizer("hi")
    stream = recognizer.create_stream()
    stream.set_option("language", "hi")
    stream.accept_waveform(RATE, samples)
    stream.input_finished()
    while recognizer.is_ready(stream):  # one step of 1.1 seconds
        recognizer.decode_stream(stream)
    return recognizer.get_result(stream)


def transcribe(samples, lang):
    """Returns (text, seconds it took)."""
    import numpy as np
    began, words = time.perf_counter(), []
    hindi = lang == "hi-IN"
    with _lock:
        for piece in [samples] if hindi else pieces(samples, LONGEST_PIECE):
            piece = np.pad(piece, [int(seconds * RATE) for seconds in PADDING])
            words += (_hindi if hindi else _english)(piece).split()
    return " ".join(words), time.perf_counter() - began


# ---------- the same voice? ----------

def voiceprint(samples):
    """A voice as a list of numbers (an embedding). Voices that sound alike point the same way."""
    import numpy as np
    import sherpa_onnx
    if len(samples) < VOICE_SECONDS[0] * RATE:
        return None
    with _lock:
        if "voice" not in _loaded:
            _loaded["voice"] = sherpa_onnx.SpeakerEmbeddingExtractor(
                sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=_path("voice.onnx"), num_threads=1))
        extractor = _loaded["voice"]
        stream = extractor.create_stream()
        stream.accept_waveform(RATE, samples[:VOICE_SECONDS[1] * RATE])
        stream.input_finished()
        vector = np.array(extractor.compute(stream), dtype=np.float32)
    return vector / (np.linalg.norm(vector) + 1e-9)


def likeness(a, b):
    """Cosine similarity: 1 for the same direction, about 0 for two unrelated voices."""
    return round(float((a * b).sum()), 2)


def main():
    """In the terminal: python -m learnexpress.speech me.wav [hi]   (words and speed on this machine)"""
    sys.stdout.reconfigure(encoding="utf-8")  # for Hindi in a Windows terminal
    if len(sys.argv) < 2 or not can_transcribe():
        sys.exit("First: python tools/get_models.py --speech\n"
                 "Then:  python -m learnexpress.speech me.wav       (add hi for Hindi or Hinglish)")
    with open(sys.argv[1], "rb") as file:
        samples = read_wav(file.read())
    lang = "hi-IN" if "hi" in sys.argv[2:] else "en-IN"
    print(transcribe(samples, lang)[0])  # this first run also loads the model
    speed = min(transcribe(samples, lang)[1] for _ in range(3)) / (len(samples) / RATE)
    print(f"{speed:.2f} s of computing for one second of sound "
          f"({MODELS[lang[:2]]}, {config.EDGE_THREADS} CPU threads, best of 3 runs)")


if __name__ == "__main__":
    main()
