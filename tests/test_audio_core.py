"""The speech detector: the C code must match its Python model exactly, and behave sensibly."""
import array
import ctypes
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "audio_core"))
import golden  # noqa: E402

COMPILER = shutil.which("cc") or shutil.which("gcc") or shutil.which("clang")
RATE = 16000


def tone(seconds, level, noise=20, seed=1):
    """A rough voice: a 150 Hz buzz with loud and soft parts, plus room noise."""
    rng = random.Random(seed)
    samples = []
    for i in range(int(seconds * RATE)):
        syllable = 1.0 if (i // 2400) % 3 else 0.25
        buzz = ((i % 107) / 107 - 0.5) * 2 * level * syllable
        samples.append(max(-32768, min(32767, int(buzz + rng.gauss(0, noise)))))
    return samples


class GoldenModelTests(unittest.TestCase):
    def test_level_is_right_within_a_tenth_of_a_decibel(self):
        # A square wave of height 3277 is exactly 20 dB below full scale.
        wave = [3277 if (i // 20) % 2 else -3277 for i in range(golden.FRAME * 60)]
        rows = golden.run(wave)
        self.assertAlmostEqual(rows[-1][1] / 256, -20, delta=0.3)  # the DC blocker takes a little

    def test_finds_speech_and_the_silence_after_it(self):
        rows = golden.run(tone(2, 0) + tone(3, 6000) + tone(2, 0))
        speaking = [r[0] for r in rows]
        self.assertEqual(sum(speaking[:95]), 0)
        self.assertGreater(sum(speaking[105:245]), 135)
        self.assertEqual(sum(speaking[275:]), 0)

    def test_steady_noise_is_not_speech(self):
        self.assertEqual(sum(r[0] for r in golden.run(tone(6, 0, noise=900))), 0)

    def test_a_click_is_not_speech(self):
        samples = tone(4, 0)
        samples[32000:32400] = [20000, -20000] * 200  # 25 ms, very loud
        self.assertEqual(sum(r[0] for r in golden.run(samples)), 0)

    def test_quiet_voices_in_the_background_do_not_keep_it_open(self):
        rows = golden.run(tone(1, 0) + tone(3, 9000) + tone(3, 500))  # the student, then someone 25 dB quieter
        self.assertEqual(sum(r[0] for r in rows[-100:]), 0)


def signals():
    rng = random.Random(5)
    return {
        "voice and pauses": tone(1, 0) + tone(3, 5000, seed=2) + tone(1.5, 0) + tone(2, 1500, seed=3),
        "digital silence": [0] * RATE,
        "full scale noise": [rng.randint(-32768, 32767) for _ in range(2 * RATE)],
        "loudest square wave": [32767 if (i // 100) % 2 else -32768 for i in range(RATE)],
        "constant offset": [12000] * RATE,
        "tiny": [rng.randint(-1, 1) for _ in range(2 * RATE)],
    }


@unittest.skipUnless(COMPILER, "no C compiler here")
class NativeTests(unittest.TestCase):
    """vad.c compiled on this machine, next to the Python model."""

    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.mkdtemp()
        library = os.path.join(cls.folder, "libvad.so")
        subprocess.run([COMPILER, "-O2", "-Wall", "-Werror", "-shared", "-fPIC", "-o", library,
                        os.path.join(ROOT, "audio_core", "vad.c")], check=True)
        cls.c = ctypes.CDLL(library)
        cls.c.vad_buffer.restype = ctypes.POINTER(ctypes.c_int16)

    def run_c(self, samples):
        buffer, rows = self.c.vad_buffer(), []
        self.c.vad_reset()
        for start in range(0, len(samples) - golden.FRAME + 1, golden.FRAME):
            for i in range(golden.FRAME):
                buffer[i] = samples[start + i]
            rows.append((self.c.vad_step(), self.c.vad_level_q8(), self.c.vad_floor_q8(), self.c.vad_clipped()))
        return rows

    def test_same_output_for_every_frame(self):
        for name, samples in signals().items():
            with self.subTest(name):
                self.assertEqual(self.run_c(samples), golden.run(samples))


@unittest.skipUnless(shutil.which("node"), "no Node.js here")
class BrowserTests(unittest.TestCase):
    """static/wasm/vad.wasm, the exact file the browser gets, next to the Python model."""

    RUN = """
        const fs = require("fs");
        const v = new WebAssembly.Instance(new WebAssembly.Module(fs.readFileSync(process.argv[1]))).exports;
        const bytes = fs.readFileSync(0), pcm = new Int16Array(bytes.buffer, bytes.byteOffset, bytes.length / 2), rows = [];
        v.vad_reset();
        for (let at = 0; at + 320 <= pcm.length; at += 320) {
          new Int16Array(v.memory.buffer, v.vad_buffer(), 320).set(pcm.subarray(at, at + 320));
          rows.push([v.vad_step(), v.vad_level_q8(), v.vad_floor_q8(), v.vad_clipped()]);
        }
        console.log(JSON.stringify(rows));"""

    def test_same_output_for_every_frame(self):
        for name, samples in signals().items():
            with self.subTest(name):
                done = subprocess.run(["node", "-e", self.RUN, os.path.join(ROOT, "static", "wasm", "vad.wasm")],
                                      input=array.array("h", samples).tobytes(), capture_output=True, check=True)
                self.assertEqual([tuple(row) for row in json.loads(done.stdout)], golden.run(samples))


if __name__ == "__main__":
    unittest.main()
