"""Tests "is it the same person?" on real recordings.

    python -m eval.voice_bench FOLDER      one folder per person with a few 16 kHz WAV or FLAC files

Used for the published numbers: the ten LibriSpeech speakers (CC BY 4.0) in
github.com/resemble-ai/Resemblyzer, audio_data/librispeech_test-other. Like in the app, only the first
8 seconds of an answer are used: a person's first five clips joined together act as the first answer,
and their other clips (3 to 8 seconds) act as follow-up answers.
"""
import argparse
import glob
import json
import os
import time

import numpy as np
import soundfile

from learnexpress import speech

from .run import HERE


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder")
    args = parser.parse_args()
    people = {}
    for person in sorted(os.listdir(args.folder)):
        files = sorted(f for f in glob.glob(os.path.join(args.folder, person, "**", "*"), recursive=True)
                       if f.endswith((".wav", ".flac")))
        if len(files) > 5:
            people[person] = [soundfile.read(f, dtype="float32")[0] for f in files]
    first = {p: speech.voiceprint(np.concatenate(clips[:5])) for p, clips in people.items()}
    same, different, audio, busy = [], [], 0.0, 0.0
    for person, clips in people.items():
        for clip in clips[5:]:
            clip = clip[:speech.VOICE_SECONDS[1] * speech.RATE]
            if len(clip) < speech.VOICE_SECONDS[0] * speech.RATE:
                continue
            began = time.perf_counter()
            vector = speech.voiceprint(clip)
            busy, audio = busy + time.perf_counter() - began, audio + len(clip) / speech.RATE
            for other in people:
                (same if other == person else different).append(float((first[other] * vector).sum()))
    limit = speech.SAME_VOICE
    result = {"people": len(people), "same": len(same), "different": len(different), "limit": limit,
              "sameLowest": round(min(same), 2), "differentHighest": round(max(different), 2),
              "falseAlarms": sum(s < limit for s in same), "missed": sum(d >= limit for d in different),
              "rtf": round(busy / audio, 3)}
    print(result)
    with open(os.path.join(HERE, "results", "voice.json"), "w") as file:
        json.dump(result, file, indent=1)


if __name__ == "__main__":
    main()
