"""Downloads the models that run on this machine (no internet needed after this).

    python tools/get_models.py             voice check only (40 MB)
    python tools/get_models.py --speech    + speech to text for English and Hindi
                                           (1 GB to download, 1.3 GB on disk, 1.2 GB of memory per language)

Sources: the official sherpa-onnx releases on GitHub. Every file is checked against its SHA-256
before it is used. All three models were made by NVIDIA. Licences: TitaNet small and Parakeet TDT
0.6B v2 CC BY 4.0, Nemotron 3.5 ASR OpenMDW 1.1.
"""
import argparse
import hashlib
import os
import sys
import tarfile
import tempfile
import urllib.request

BASE = "https://github.com/k2-fsa/sherpa-onnx/releases/download/"
VOICE = ("speaker-recongition-models/nemo_en_titanet_small.onnx",  # the release name is spelled like this
         "ad4a1802485d8b34c722d2a9d04249662f2ece5d28a7a039063ca22f515a789e")
SPEECH = {
    "en": ("asr-models/sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8.tar.bz2",
           "32138e576b4f074155bb3c51f3a7c242c741948b5fce2c6e670cfbf43ccd4775"),
    "hi": ("asr-models/sherpa-onnx-nemotron-3.5-asr-streaming-0.6b-1120ms-int8-2026-06-11.tar.bz2",
           "adbdd5e9fef87300c37cebfcfc4f1ebe56845c860c8a760af0a1dd65ce9beed3"),
}
WANTED = (".int8.onnx", ".int8.weights", "tokens.txt", "ort.config")


def download(name, sha256, target, accept_new=False):
    print(f"Downloading {name} ...", flush=True)
    digest = hashlib.sha256()
    with urllib.request.urlopen(BASE + name, timeout=60) as response, open(target, "wb") as file:
        while chunk := response.read(1 << 20):
            digest.update(chunk)
            file.write(chunk)
    if digest.hexdigest() != sha256 and not accept_new:
        os.remove(target)
        sys.exit(f"{name} is not the file this project was tested with, so it was deleted. Try again. If sherpa-onnx "
                 "has published a new version that you trust, add --accept-new.")


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--speech", action="store_true", help="also download speech to text for English and Hindi")
    parser.add_argument("--accept-new", action="store_true", help="use a file even if its checksum has changed")
    parser.add_argument("--folder", default=os.environ.get("MODELS_DIR", os.path.join(root, "models")))
    args = parser.parse_args()
    os.makedirs(args.folder, exist_ok=True)

    voice = os.path.join(args.folder, "voice.onnx")
    if not os.path.exists(voice):
        download(*VOICE, voice + ".part", args.accept_new)
        os.replace(voice + ".part", voice)

    for lang, (name, sha256) in SPEECH.items() if args.speech else ():
        folder = os.path.join(args.folder, lang)
        if os.path.exists(os.path.join(folder, "tokens.txt")):
            continue
        with tempfile.TemporaryDirectory(dir=args.folder) as temporary:
            archive, unpacked = os.path.join(temporary, "model.tar.bz2"), os.path.join(temporary, lang)
            download(name, sha256, archive, args.accept_new)
            print("Unpacking ...", flush=True)
            with tarfile.open(archive, "r:bz2") as tar:
                for member in tar:
                    if member.isfile() and member.name.endswith(WANTED):
                        member.name, member.mode = os.path.basename(member.name), 0o644
                        tar.extract(member, unpacked, filter="data")
            os.replace(unpacked, folder)
    print("Ready:", args.folder)


if __name__ == "__main__":
    main()
