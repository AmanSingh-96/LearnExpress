"""Turns the written benchmark answers into speech, so the whole chain can be tested without people.

    pip install "sherpa-onnx<2" numpy soundfile scipy
    python eval/make_speech.py SPEECH_FOLDER --voices VOICES_FOLDER

English answers are spoken by the four Hindi-speaking voices of the L2-ARCTIC model, so they have an
Indian accent. Hindi answers use three Hindi voices. Synthetic speech is cleaner than a real student
on a real phone, so expect real results to be worse. The audio is not part of this repository
because some of the voices are for non-commercial use only.
"""
import argparse
import json
import os
import tarfile
import urllib.request

import numpy as np

BASE = "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/"
ENGLISH = ("vits-piper-en_US-l2arctic-medium", "en_US-l2arctic-medium", [10, 19, 2, 9])  # speakers ASI, RRBI, SVBI, TNI
HINDI = [(f"vits-piper-hi_IN-{n}-medium", f"hi_IN-{n}-medium", [0]) for n in ("pratham", "priyamvada", "rohan")]
HERE = os.path.dirname(os.path.abspath(__file__))


def voice(folder, package, model):
    import sherpa_onnx
    path = os.path.join(folder, package)
    if not os.path.isdir(path):
        print("Downloading", package, flush=True)
        archive, _ = urllib.request.urlretrieve(BASE + package + ".tar.bz2")
        with tarfile.open(archive, "r:bz2") as tar:
            tar.extractall(folder, filter="data")
    vits = sherpa_onnx.OfflineTtsVitsModelConfig(model=f"{path}/{model}.onnx", tokens=f"{path}/tokens.txt",
                                                 data_dir=f"{path}/espeak-ng-data")
    return sherpa_onnx.OfflineTts(sherpa_onnx.OfflineTtsConfig(
        model=sherpa_onnx.OfflineTtsModelConfig(vits=vits, num_threads=os.cpu_count() or 2)))


def main():
    import soundfile
    from scipy.signal import resample_poly
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder")
    parser.add_argument("--voices", default="voices")
    args = parser.parse_args()
    os.makedirs(args.folder, exist_ok=True)
    os.makedirs(args.voices, exist_ok=True)
    speakers = {"en": [(voice(args.voices, *ENGLISH[:2]), sid) for sid in ENGLISH[2]],
                "hi": [(voice(args.voices, *item[:2]), 0) for item in HINDI]}
    count = {"en": 0, "hi": 0}
    with open(os.path.join(HERE, "answers.jsonl"), encoding="utf-8") as file:
        for line in file:
            answer = json.loads(line)
            # Hinglish in Latin letters is read out letter by letter by these voices; the Hindi answers
            # already mix English terms. Keyword lists and injections are text tests.
            if answer["lang"] not in speakers or answer["kind"] in ("stuffed", "injection"):
                continue
            engine, sid = speakers[answer["lang"]][count[answer["lang"]] % len(speakers[answer["lang"]])]
            count[answer["lang"]] += 1
            audio = engine.generate(answer["text"], sid=sid, speed=1.0)
            samples = resample_poly(np.array(audio.samples), 16000, audio.sample_rate)
            soundfile.write(os.path.join(args.folder, answer["id"] + ".wav"), samples / np.abs(samples).max() * 0.5,
                            16000, subtype="PCM_16")
    print(count, "clips in", args.folder)


if __name__ == "__main__":
    main()
