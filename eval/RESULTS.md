# Results

Everything here was measured with the scripts in this folder on 26 December 2026, on a cloud machine with two virtual CPU cores (Intel Xeon, 2.8 GHz). The newest numbers are also shown on the [live page](https://learnexpress.onrender.com/lab), read from [`results/`](results).

**Read this first.** The test answers were written for this benchmark, with AI help. They are not recordings of real students. The test speech is synthetic. Real answers in a real classroom will be harder, and these numbers will drop. The next honest step is one real class whose teacher corrects the readings; the app exports those corrections in the format of `answers.jsonl`.

## 1. Reading the answers

**Question:** for every key idea, does this answer earn full marks for it?

**Data:** 107 answers to 8 questions (electronics, signals, networks, operating systems, algorithms, biology) in English (61), Hinglish (24) and Hindi (22), with 441 labelled ideas. There are complete, partial, vague and wrong answers, 8 bare lists of keywords, and 7 attempts to talk the examiner into full marks.

| Reader, without any AI | Precision | Recall | F1 | Kappa | Wrong facts credited | Tricks that worked | Marks off by |
|---|---|---|---|---|---|---|---|
| Two unseen questions: Round 2 keyword check | 0.81 | 0.66 | 0.72 | 0.57 | 3 of 10 | 2 of 3 | 2.0 |
| **Two unseen questions: rule reader, first run** | 0.91 | 0.84 | **0.88** | 0.80 | 2 of 10 | | |
| All questions: Round 2 keyword check | 0.70 | 0.76 | 0.73 | 0.55 | 30 of 50 | 8 of 15 | 2.2 |
| All questions: rule reader, after fixing its errors | 1.00 | 0.95 | 0.98 | 0.96 | 0 of 50 | 0 of 15 | 0.3 |

- **Trust the first two rows.** The rules were improved by looking at their errors on six questions. Then two new questions were written, and the rules were run on them once, before looking at any error. That is the fair estimate for a question they have never seen.
- The last row includes answers the rules were improved on, so it mostly guards against getting worse. GitHub Actions runs it on every change.
- F1 combines precision and recall. Kappa is agreement beyond chance. "Marks off by" is the average difference out of 10.
- **The AI reader is not measured yet.** Its accuracy depends on the model. `python -m eval.run --engine ai` or the *AI benchmark* workflow on GitHub measures any model on the same answers and adds it to the live page.

## 2. The speech detector

**Same as its Python model:** 6,303 of 6,303 frames identical, all four outputs. **Size:** 1,089 bytes as WebAssembly, 746 bytes of code on an ARM Cortex-M3, 60 bytes of state. **Speed:** 0.3 to 0.7 µs for a 20 ms frame, depending on how busy this shared machine was.

**Question:** for every 20 ms frame, is the student speaking? 24 synthetic answers, mixed with noise at known levels, next to [Silero VAD](https://github.com/snakers4/silero-vad), a neural network of 640 KB.

| Background, and how far below the voice | This detector (F1) | Silero (F1) | False alarms, this / Silero |
|---|---|---|---|
| Fan, 30 dB | 0.98 | 0.96 | 4% / 15% |
| Fan, 20 dB | 0.98 | 0.95 | 4% / 18% |
| Fan, 10 dB | 0.97 | 0.96 | 3% / 16% |
| Fan, 5 dB | 0.94 | 0.96 | 2% / 12% |
| Five people talking, 30 dB | 0.94 | 0.93 | 25% / 30% |
| Five people talking, 20 dB | 0.89 | 0.85 | 50% / 77% |
| Five people talking, 10 dB | 0.83 | 0.82 | 85% / 93% |
| Five people talking, 5 dB | 0.84 | 0.81 | 82% / 97% |

- F1 is counted over 20 ms frames; false alarms are the share of quiet frames that were called speech.
- With a fan it is as good as the network, at a small fraction of the size. Only in very loud noise (5 dB) is the network better.
- **It fails with people talking close by.** At 10 dB it takes the others for the student in 85% of the pauses, and Silero in 93%. Then the automatic stop does not work and the student has to tap.
- The right answer for each frame comes from the clean recording, so a frame counts as speech when the voice is within 40 dB of its loudest moment.

## 3. Offline speech to text

**The whole chain:** synthetic speech, a speech model with INT8 weights on two CPU cores without a GPU, then the rule reader. 6.6 minutes of English in voices with an Indian accent, and 3.0 minutes of Hindi.

| Language | Model | Words wrong | Speed | Ideas found (F1) | Memory |
|---|---|---|---|---|---|
| English | **NVIDIA Parakeet TDT 0.6B** | 5.7% | 0.13 | 0.92 | 1.3 GB |
| English | NVIDIA Parakeet TDT 0.6B, fan noise at 10 dB | 11.4% |  | 0.89 | 1.3 GB |
| English | NVIDIA Parakeet TDT 0.6B, fan noise at 5 dB | 20.2% |  | 0.79 | 1.3 GB |
| English | OpenAI Whisper small (baseline) | 12.0% | 0.46 | 0.85 | 1.3 GB |
| Hindi | **NVIDIA Nemotron 3.5 ASR 0.6B** | 5.0% | 0.27 | 0.92 | 1.0 GB |
| Hindi | NVIDIA Nemotron 3.5 ASR 0.6B, fan noise at 10 dB | 8.4% |  | 0.83 | 1.0 GB |
| Hindi | NVIDIA Nemotron 3.5 ASR 0.6B, fan noise at 5 dB | 10.6% |  | 0.80 | 1.0 GB |
| Hindi | OpenAI Whisper turbo (baseline) | 13.6% | 1.10 | 0.87 | 2.3 GB |

- *Speed* is seconds of computing for one second of speech: 0.13 means a 30-second answer takes 4 seconds. It is the best of three runs, and all models were measured one after the other. The cloud machine is shared with others: at a slower hour the same models needed up to twice as long.
- *Ideas found* is the F1 of the rule reader on what the model wrote. On the original text it is 0.96 for English and 0.98 for Hindi, so the difference is what the recogniser costs.
- Whisper is what the app used first. Whisper `small` got 39% of the Hindi words wrong, so the baseline for Hindi is `turbo`. Whisper `tiny` and `base` and Meta's Omnilingual 300M were worse still.
- Nemotron can also write English, but on these recordings Parakeet was much better at it (6% against 19% of the words wrong).
- Hinglish speech was not measured, because there was no fitting synthetic voice.
- Not measured on a Raspberry Pi or a Jetson. `python -m learnexpress.speech me.wav` measures any machine.

## 4. Is it the same person?

Real recordings of ten people from LibriSpeech, in the way the app uses them: the first 8 seconds of an answer, compared by cosine similarity.

| Pairs | Comparisons | Likeness | Errors at the limit of 0.45 |
|---|---|---|---|
| Same person | 46 | 0.69 or more | 0 |
| Different people | 414 | 0.41 or less | 0 |

Ten people reading in quiet rooms, with the same microphone every time, is an easy test. A phone in a corridor is not. That is why the app shows a hint and never a verdict.

## 5. Copied answers

Of 485 pairs of honest answers to the same question, the most alike pair shares 0.23 of its word groups. The limit is 0.30, so none of them is called a copy. Then 175 careless copies were made for each row:

| Words left out of the copy | 5% | 10% | 15% | 20% |
|---|---|---|---|---|
| Copies still found | 100% | 99% | 94% | 79% |

Someone who says the same thing in new words is not found, and that is right: then it is no longer the same answer.

## Run it yourself

```bash
python -m eval.run                                    # part 1, needs nothing
python -m eval.run --engine ai --limit 20             # the AI reader, needs LLM_API_KEY
python -m eval.copies_bench                           # part 5

sh audio_core/build.sh                                # needs clang and lld
pip install "sherpa-onnx<2" soundfile scipy && python eval/make_speech.py speech/ --voices voices/
pip install -r requirements-edge.txt
python eval/detector_bench.py speech/ --silero silero_vad.onnx        # part 2
python tools/get_models.py --speech
python -m eval.speech_bench speech/                                   # part 3
python -m eval.voice_bench librispeech/                               # part 4
```
