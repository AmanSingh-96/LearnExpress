"""Audio handling around the speech models. The models themselves are measured in eval/."""
import io
import unittest
import wave
from unittest import mock

from learnexpress import speech

try:
    import numpy as np
except ImportError:
    np = None


def wav(rate=16000, channels=1, frames=b"\0\x40" * 1600):
    out = io.BytesIO()
    with wave.open(out, "wb") as file:
        file.setnchannels(channels)
        file.setsampwidth(2)
        file.setframerate(rate)
        file.writeframes(frames)
    return out.getvalue()


@unittest.skipUnless(np, "numpy is not installed")
class AudioTests(unittest.TestCase):
    def test_reads_16_khz_mono_and_nothing_else(self):
        samples = speech.read_wav(wav())
        self.assertEqual(len(samples), 1600)
        self.assertEqual(float(samples[0]), 0.5)
        for other in (wav(rate=44100), wav(channels=2)):
            with self.assertRaises(ValueError):
                speech.read_wav(other)

    def test_long_audio_is_cut_in_a_pause_and_nothing_is_lost(self):
        rng = np.random.default_rng(1)
        samples = rng.normal(size=100 * speech.RATE).astype(np.float32) * 0.1
        samples[50 * speech.RATE:51 * speech.RATE] *= 0.01  # a pause after 50 seconds
        cut = list(speech.pieces(samples, 60))
        self.assertEqual(len(cut), 2)
        self.assertTrue(50 <= len(cut[0]) / speech.RATE <= 51)
        self.assertTrue(np.array_equal(np.concatenate(cut), samples))
        self.assertEqual(len(list(speech.pieces(samples[:60 * speech.RATE], 60))), 1)

    def test_every_language_goes_to_its_own_model_with_silence_around_it(self):
        with mock.patch.object(speech, "_english", return_value=" In  forward bias ") as english, \
                mock.patch.object(speech, "_hindi", return_value="करंट बहता है") as hindi:
            self.assertEqual(speech.transcribe(np.ones(speech.RATE, np.float32), "en-IN")[0], "In forward bias")
            self.assertEqual(speech.transcribe(np.ones(speech.RATE, np.float32), "hi-IN")[0], "करंट बहता है")
        for call in (english, hindi):
            heard = call.call_args.args[0]
            self.assertAlmostEqual(len(heard) / speech.RATE, 1 + sum(speech.PADDING), places=2)
            self.assertEqual((heard[0], heard[-1]), (0, 0))

    def test_too_little_voice_gives_no_voiceprint(self):
        with mock.patch.dict("sys.modules", sherpa_onnx=mock.Mock()):
            self.assertIsNone(speech.voiceprint(np.zeros(2 * speech.RATE, np.float32)))

    def test_likeness_is_the_cosine(self):
        a, b = np.array([1.0, 0.0]), np.array([0.6, 0.8])
        self.assertEqual((speech.likeness(a, a), speech.likeness(a, b)), (1.0, 0.6))


class WithoutModelsTests(unittest.TestCase):
    def test_nothing_is_promised_without_the_files(self):
        self.assertFalse(speech.can_transcribe())
        self.assertFalse(speech.can_check_voice())


if __name__ == "__main__":
    unittest.main()
