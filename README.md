# LearnExpress · Don’t write it. Express it.

[![CI](https://github.com/AmanSingh-96/learnexpress/actions/workflows/ci.yml/badge.svg)](https://github.com/AmanSingh-96/learnexpress/actions/workflows/ci.yml)

**Live demo:** https://learnexpress.onrender.com (use Google Chrome)

**Voice-first assignments that show who really understood.**
Students explain each answer by speaking, in English or Hindi. An AI examiner asks one follow-up question about what they actually said, like a mini viva. Teachers see which ideas each student explained, which ones the class missed, and they give the final marks.

Made for **India Runs on Voice** (Scaler × Wispr Flow) · Theme: Inclusive education

![Student explains by voice, then answers a follow-up; the teacher sees the gaps](docs/screenshots/overview.png)

---

## Run it (one command, no keys needed)

```bash
docker compose up --build
```

Open **http://localhost:3000** in **Google Chrome** and allow the microphone.

- No secret keys are needed. Without a key the app runs in **demo mode**, and every screen works.
- Three sample assignments and four sample student answers are loaded, so the teacher dashboard is never empty.
- Stop with `Ctrl + C`. Data is kept in a Docker volume (`learnexpress-data`).

To turn on the AI examiner, copy `.env.example` to `.env`, add a key (a free Gemini key works), and run `docker compose up --build` again. The badge at the top right changes from **Demo mode** to **AI examiner on**.

---

## The problem

Written assignments no longer prove learning. In an internal survey at IIT Delhi, about [80% of students said they regularly use AI tools](https://theprint.in/india/education/to-use-or-not-is-no-longer-the-question-from-iits-to-du-universities-are-fighting-unethical-ai-use/2639104). Teachers at [Delhi University and NLSIU have added viva voce next to written assignments](https://news.careers360.com/no-ugc-rules-ai-chatbot-chatgpt-nlsiu-bangalore-delhi-university-du-hnlu-amu-shiv-nadar-add-viva-voce-oral-test-policy-assignment), and [engineering professors in Bengaluru now run oral quizzes](https://asianews.network/indian-colleges-alarmed-by-ai-misuse-professors-fight-back-with-oral-quizzes-live-handwritten-exams/) to check who understood.

But a viva for every student takes time no teacher has: India has about [4.5 crore higher-education students and 17.3 lakh teachers (AISHE 2023-24)](https://news.careers360.com/union-ministry-of-education-aishe-2022-23-24-report-higher-education-ger-heis-enrolment-female-ger-stem-students-enrolments). And a student who understands but writes weak English loses marks for language, not for understanding.

**LearnExpress gives every student a short viva, by voice, in their own language, and gives the teacher the result in one screen.**

---

## How it works

```mermaid
flowchart LR
    A[Student opens the link] --> B[Explains the answer by voice<br/>English or Hindi]
    B --> C[AI examiner asks one follow-up<br/>about what the student said]
    C --> D[Student answers by voice]
    D --> E[Ideas explained / missed<br/>score out of 10]
    E --> F[Teacher dashboard<br/>class gaps + final marks]
```

1. **Teacher** creates an assignment (questions plus the key ideas a good answer must explain). The questions and ideas can be dictated by voice.
2. **Student** opens the shared link on a phone, taps the mic and explains in their own words. The question can be read aloud to them.
3. **Follow-up:** the examiner asks one question built on the student's own answer, usually about an idea they skipped. This is what copied answers cannot survive.
4. **Result:** the student sees which ideas they explained and what to revise.
5. **Teacher dashboard:** transcripts, follow-ups, ideas covered or missed, flags (very short answer, follow-up skipped), the ideas most of the class missed, and a box for the final marks.

### Fair marks, by a published rule

- Every key idea is an equal share of 10 marks.
- An idea explained only after the follow-up earns **half** its share (the student needed a hint).
- The AI decides which ideas were explained, but it can only **deduct** from the rule's marks (for wrong facts). It can never give more.
- Grammar, accent and language are never marked. Hindi, English and Hinglish answers are judged the same way.
- The AI score is only a guide. **The teacher gives the final marks.**

---

## Two modes, same app

| | Demo mode (default) | AI examiner |
|---|---|---|
| Needs a key | No | `LLM_API_KEY` |
| Follow-up question | Asks about the first key idea the student skipped | Written by the AI from the student's own words |
| Grading | Transparent keyword check (English, Hindi, Hinglish; number words; simple stemming) | AI judges each key idea; marks follow the rule above |
| If the AI is busy or fails | — | Retries, then tries a backup model, then falls back to demo mode, so a class is never stuck |

Speech-to-text runs in the browser with the Web Speech API, so the app needs **no speech key**.

---

## Configuration

All settings are environment variables. Copy `.env.example` to `.env`; Docker Compose reads it automatically.

| Variable | Default | What it does |
|---|---|---|
| `LLM_API_KEY` | empty | Key for any OpenAI-compatible chat API. Empty means demo mode. |
| `LLM_BASE_URL` | `https://generativelanguage.googleapis.com/v1beta/openai/` | API endpoint (Gemini by default; OpenAI, Groq and others also work). |
| `LLM_MODEL` | `gemini-3.8-flash` | Model used for follow-ups and grading. |
| `LLM_FALLBACK_MODEL` | `gemini-3.7-flash` (with Gemini) | Backup model tried when the main one is busy (HTTP 429/5xx). |
| `LLM_TIMEOUT_SECONDS` | `25` | How long to wait for the AI before falling back to demo mode. |
| `PORT` | `3000` | Port the server listens on. |
| `DATA_DIR` | `/app/data` in Docker | Where the JSON data file is kept. |

---

## Built with

- **Backend:** Python 3.13, Flask, Gunicorn. A small JSON-file database with atomic writes (no database server to set up).
- **Frontend:** plain HTML, CSS and JavaScript. No build step and no framework, so pages stay small and fast on phones.
- **Voice:** browser Web Speech API for speech-to-text (`en-IN`, `hi-IN`) and text-to-speech.
- **AI:** any OpenAI-compatible chat API, called with a strict JSON reply format and checked before use.

```
app.py                  web server and JSON API
learnexpress/config.py       settings from environment variables
learnexpress/evaluator.py    the examiner: follow-up questions, grading, class insights
learnexpress/keyword_check.py  demo-mode checker (English + Hindi + Hinglish)
learnexpress/llm.py          small client for OpenAI-compatible APIs
learnexpress/store.py        JSON-file database with safe writes
learnexpress/seed_data.py    sample assignments and sample answers
static/                 pages, styles and browser code (voice.js, student.js, teacher.js)
tests/test_core.py      27 tests: checker, marking rule, AI path and retries (mocked), API
```

Run the tests without Docker:

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m unittest -v
python app.py            # dev server on http://localhost:3000
```

---

## Privacy and limits (honest list)

- **No audio is stored.** Only the text transcript is saved. Chrome's speech recognition sends audio to Google's speech service to turn it into text, so voice input needs internet.
- **Browser support:** voice input works in Google Chrome (desktop and Android). Other browsers can use the "Type instead" box.
- **The microphone needs HTTPS or localhost.** `localhost` works out of the box; a deployed copy must use HTTPS.
- **Prototype storage:** one JSON file, one server process. A college-wide version would move to PostgreSQL and add teacher and student logins.
- A student could read a copied answer aloud. The follow-up question, which depends on what they said, and the teacher's view of answer times and follow-up replies are there to catch exactly that.

---

## License

MIT
