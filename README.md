# LearnExpress

**A spoken viva for every student. Don't write it. Express it.**

[![CI](https://github.com/AmanSingh-96/LearnExpress/actions/workflows/ci.yml/badge.svg)](https://github.com/AmanSingh-96/LearnExpress/actions/workflows/ci.yml)

**Live demo:** https://learnexpress.onrender.com (use Google Chrome; the free server needs about a minute to wake up)

![A student answers by voice on a phone; the teacher sees who understood which idea, with the student's own words as proof](docs/screenshots/overview.png)

A copied assignment looks perfect. A copied explanation falls apart at the first question.

In LearnExpress a student explains an answer by speaking, in English, Hindi or Hinglish. An examiner asks one to three questions about what the student just said. The teacher sees who understood which idea, with the student's exact words as proof, and gives the final marks.

## Try it in three minutes

1. **[Take a viva.](https://learnexpress.onrender.com/student)** Turn on *Hands-free* and it works like a phone call.
2. **[Open the sample class.](https://learnexpress.onrender.com/teacher)** Look at the students on top: one has copied, one has another voice in the follow-up, one could not back up a perfect answer.
3. **[Look under the hood.](https://learnexpress.onrender.com/lab)** Speak and watch the speech detector work, and play with the filter that chooses the next question.

| Every mark points at the student's own words | The speech detector, live in the browser |
|---|---|
| ![One sample viva: the words that earned each idea are highlighted](docs/screenshots/evidence.png) | ![The live scope: loudness, room noise and the found speech](docs/screenshots/detector.png) |

## What is inside

The web pages are plain on purpose. The work is in these five parts:

| Part | How it works | Measured |
|---|---|---|
| **Speech detector**<br>[`audio_core/vad.c`](audio_core/vad.c) | About 100 lines of integer-only C, no libraries, 60 bytes of state. Runs in the browser as WebAssembly and compiles for an ARM Cortex-M3. | 1,089 bytes. Same output as its Python model in 6,303 of 6,303 frames. With a fan 10 dB below the voice F1 0.97, like Silero VAD (0.96), a neural network 600 times its size. |
| **Speech to text on the edge**<br>[`speech.py`](learnexpress/speech.py) | NVIDIA Parakeet for English and Nemotron ASR for Hindi, with INT8 weights on a normal CPU through ONNX Runtime. No internet, no GPU. | On two CPU cores: 0.13 s of computing per second of English and 0.27 s for Hindi, with 6% and 5% of the words wrong (synthetic voices). Less than half as many errors as Whisper, and 3.5 to 4 times faster. |
| **Same voice?**<br>[`speech.py`](learnexpress/speech.py) | NVIDIA TitaNet turns a voice into 192 numbers; two answers are compared by the angle between them. | 10 real speakers, 460 comparisons, no error. A small and easy test, so it is only a hint for the teacher. |
| **Reading an answer**<br>[`matcher.py`](learnexpress/matcher.py), [`evidence.py`](learnexpress/evidence.py) | Two different readers. The AI must quote the student's words, and code checks the quote. The rule reader works without any AI, across Devanagari and Latin script. | Without any AI: F1 0.88 on two questions it had never seen. The keyword check of the first version: 0.72. |
| **Choosing the next question**<br>[`belief.py`](learnexpress/belief.py) | A Bayes filter keeps the probability that the student understands each idea, and asks where an answer teaches the most (information gain in bits). | [Play with it](https://learnexpress.onrender.com/lab) |

The reasons behind each part, with the maths and a worked example: **[docs/DESIGN.md](docs/DESIGN.md)**. How everything was measured, and what the numbers don't show: **[eval/RESULTS.md](eval/RESULTS.md)**.

### Fair marks, by a rule anyone can check

Every key idea is an equal share of 10 marks. Explained in the first answer: full share. Explained only after a question: half. Explained but not backed up when asked: half, and the teacher is told. Grammar, accent and language are never marked. The AI never gives a number, and the teacher can change everything.

## Run it

```bash
docker compose up --build
```

Open **http://localhost:3000** in Google Chrome. No key is needed: the rule reader is the examiner, and a sample class is loaded.

| To get | Do this |
|---|---|
| The AI examiner | Copy `.env.example` to `.env` and add a key. A free Gemini key works, and so does any OpenAI-compatible API. |
| Everything offline | `OFFLINE=1 docker compose up --build`. It downloads the speech models (1 GB) once. |
| A live link | [docs/DEPLOY.md](docs/DEPLOY.md) |

Without Docker (Python 3.11 or newer):

```bash
python3 -m venv .venv && . .venv/bin/activate      # Windows, in Git Bash: python -m venv .venv && . .venv/Scripts/activate
pip install -r requirements.txt
python app.py                # http://localhost:3000
python -m unittest           # the tests, no internet needed
python -m eval.run           # the reading benchmark

python -m learnexpress.matcher "Forward bias mein current flow hota hai"   # the rule reader
python -m learnexpress.speech me.wav                                       # offline speech to text and its speed
```

## Where things are

```
audio_core/        the speech detector in C, its Python model, and the build script
learnexpress/      the examiner: text, matcher, evidence, belief, marking, speech, storage
app.py             web server and JSON API
static/            pages and browser code, no framework and no build step
eval/              questions, 107 labelled answers, benchmark scripts and results
tests/             unit tests, with a pretend AI provider
tools/             model download, and a check for a running site
```

**Built with** Python, C, WebAssembly, ONNX Runtime (through [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx)), NumPy, SQLite, Flask, plain JavaScript, Docker and GitHub Actions.

## Honest limits

- **Not yet tried with a real class.** The benchmark answers were written for the test, with AI help, and the test speech is synthetic. Real students will be harder.
- **The AI reader's accuracy depends on the model.** The numbers above are for the rule reader. [A GitHub Action](.github/workflows/ai-benchmark.yml) measures any AI model on the same answers.
- **Loud rooms are hard.** When people talk nearby, the detector can't tell who the student is, and the recording has to be stopped by hand.
- **Hints, not proof.** The voice check and the copy check only tell the teacher where to look.
- **Speaking needs HTTPS or localhost.** With an AI key, or with the browser's captions, the audio goes to the provider. Only the offline mode keeps it on the machine. The app itself never saves audio.

## Where it comes from

The first version was built for **India Runs on Voice** (Scaler × Wispr Flow, 2026) and was one of the top 500 finalists out of more than 5,000 teams in Round 2. It asked one follow-up question, counted keywords when no AI was available, and kept its data in a JSON file. This version was rebuilt after the event.

## Licence and credits

MIT, see [LICENSE](LICENSE). The models are downloaded, not part of this repository: Parakeet TDT 0.6B v2 and TitaNet small by NVIDIA (CC BY 4.0), Nemotron 3.5 ASR by NVIDIA (OpenMDW 1.1), all in the versions exported by sherpa-onnx. Fonts: Anek Devanagari by Ek Type and Kalam by the Indian Type Foundry (SIL Open Font License). Test voices: LibriSpeech (CC BY 4.0) and synthetic speech.
