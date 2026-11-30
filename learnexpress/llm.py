"""Minimal client for any OpenAI-compatible chat API (Gemini, OpenAI, Groq, ...).

We ask the model for one JSON object and parse it defensively, because models
sometimes wrap JSON in markdown fences or add a sentence around it.

Models form a ladder: the main model first, then the backups in
LLM_FALLBACK_MODEL (comma-separated), each tried once inside one time budget
(LLM_TIMEOUT_SECONDS). If the main model was only busy or slow, it gets one
more try at the end. Each Gemini model has its own free quota, so a model that
answers HTTP 429 "out of quota" is skipped for a while (for the retry time
Google gives, or 30 minutes when the daily quota is used up) and the next model
answers instead. A wrong key stops at once, and the app falls back to its
keyword check. Every failed step is listed in the error, so the cause is clear.

Gemini 3 models think before they answer; less thinking means a faster reply.
Not every model accepts every thinking level (gemini-3.8-flash: low, medium,
high; gemini-3.6-flash also minimal), so each model starts at the lowest level
and steps up once if the model refuses it. The level that worked is remembered.
"""
import json
import re
import time

import requests

from . import config

BUSY_STATUSES = {429, 500, 502, 503, 504}


class LLMError(Exception):
    """Raised whenever the AI call fails; callers fall back to demo mode."""


class BusyError(LLMError):
    """The provider is busy or rate-limited, so another try may work."""


class KeyProblem(LLMError):
    """The API key was refused: no other model or retry can help."""


class RateLimited(BusyError):
    """HTTP 429: this model's quota is used up for now."""

    def __init__(self, message, wait_seconds):
        super().__init__(message)
        self.wait_seconds = wait_seconds


_cooldown = {}  # model name -> time.monotonic() until which the model is skipped


THINKING_LEVELS = ["minimal", "low", None]  # None: leave the model's own default
_thinking = {}  # model name -> index into THINKING_LEVELS that the model accepts


ATTEMPT_SECONDS = 15  # one slow attempt may not use up the whole budget
TRANSCRIBE_ATTEMPT_SECONDS = 30  # a 3-minute recording takes longer than a text reply
TRANSCRIBE_BUDGET_SECONDS = 60


def _ladder(first=None):
    """Models to try, in order, without repeats: an optional first choice, the main model, the backups."""
    backups = [m.strip() for m in (config.LLM_FALLBACK_MODEL or "").split(",")]
    ladder = []
    for model in [first, config.LLM_MODEL, *backups]:
        if model and model not in ladder:
            ladder.append(model)
    return ladder


def _quota_wait_seconds(text):
    """How long to leave a model alone after HTTP 429."""
    flat = text.lower().replace(" ", "").replace("_", "")
    if "perday" in flat:
        return 30 * 60  # daily free quota used up (it resets at midnight Pacific time)
    match = re.search(r"retry(?:delay)?[\"':\sin]*([0-9]+(?:\.[0-9]+)?)s", flat)
    return min(max(float(match.group(1)), 5.0), 300.0) if match else 60.0


def chat_json(system_prompt, user_prompt):
    """Ask for one JSON object (follow-up questions and grading)."""
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
    return parse_json_block(_complete(messages))


def transcribe(wav_base64, lang):
    """Turn a spoken answer (16 kHz mono WAV, base64) into text, exactly as spoken."""
    if lang.lower().startswith("hi"):
        script = ("Write Hindi words in Devanagari script and keep English technical "
                  "terms in English, as the student said them.")
    else:
        script = ("Write in English (Latin script). If the student says Hindi words, "
                  "write them in Roman script (Hinglish), as spoken.")
    prompt = (
        "Transcribe this Indian college student's spoken answer word for word. "
        "The student may mix Hindi and English. " + script + " Keep technical terms, "
        "symbols and numbers as spoken (for example u(t), PN junction, t = 0). Do not "
        "correct, summarise, translate or add anything. Reply with the transcript only. "
        "If there is no speech, reply with nothing."
    )
    messages = [{"role": "user", "content": [
        {"type": "text", "text": prompt},
        {"type": "input_audio", "input_audio": {"data": wav_base64, "format": "wav"}},
    ]}]
    text = _complete(
        messages,
        temperature=0.0,
        attempt_seconds=TRANSCRIBE_ATTEMPT_SECONDS,
        budget=max(config.LLM_TIMEOUT_SECONDS, TRANSCRIBE_BUDGET_SECONDS),
        first=config.LLM_TRANSCRIBE_MODEL,
    ).strip()
    if text.startswith("```"):
        text = text.strip("`").strip()
    return text.strip().strip('"').strip()


def _complete(messages, temperature=0.2, attempt_seconds=ATTEMPT_SECONDS, budget=None, first=None):
    deadline = time.monotonic() + (budget or config.LLM_TIMEOUT_SECONDS)
    ladder = _ladder(first)
    now = time.monotonic()
    ready = [m for m in ladder if _cooldown.get(m, 0) <= now]
    if not ready:  # every model is resting: try the one that frees up first
        ready = [min(ladder, key=lambda m: _cooldown.get(m, 0))]
    main = ready[0]
    tries = [(m, 0.0) for m in ready]
    errors = []
    main_was_busy = False
    retried = False
    for index, (model, wait) in enumerate(tries):
        time.sleep(wait)
        remaining = deadline - time.monotonic()
        if remaining < 2:
            errors.append("no time left")
            break
        try:
            return _ask(model, messages, temperature, min(attempt_seconds, remaining))
        except KeyProblem:
            raise  # a wrong key: no model will work
        except RateLimited as exc:
            _cooldown[model] = time.monotonic() + exc.wait_seconds
            errors.append(str(exc))
        except BusyError as exc:
            errors.append(str(exc))
            main_was_busy = main_was_busy or model == main
        except LLMError as exc:
            errors.append(str(exc))  # this model cannot do it (e.g. not found): try the next one
        if index == len(tries) - 1 and main_was_busy and not retried:
            tries.append((main, 1.0))  # busy, not broken: the first model gets one more try
            retried = True
    raise LLMError("; ".join(errors) or "no AI model answered")


def _refuses_thinking_level(response):
    return response.status_code == 400 and "thinking" in response.text.lower()


def _key_refused(response):
    text = response.text.lower()
    return response.status_code in (401, 403) or "api key" in text or "api_key" in text


def _ask(model, messages, temperature, timeout):
    url = config.LLM_BASE_URL.rstrip("/") + "/chat/completions"
    gemini = "generativelanguage.googleapis.com" in url
    headers = {"Authorization": f"Bearer {config.LLM_API_KEY}"}
    while True:
        payload = {"model": model, "messages": messages}
        if gemini:
            # Least thinking the model accepts, for fast replies. Gemini 3 keeps its default
            # temperature (1.0): Google's guide warns that lower values can cause looping.
            level = THINKING_LEVELS[_thinking.get(model, 0)]
            if level:
                payload["reasoning_effort"] = level
        else:
            payload["temperature"] = temperature
        try:
            response = requests.post(url, json=payload, headers=headers, timeout=timeout)
        except requests.Timeout as exc:
            raise BusyError(f"{model} took longer than {timeout:.0f}s") from exc
        except requests.RequestException as exc:
            raise BusyError(f"network error ({exc.__class__.__name__})") from exc
        step = _thinking.get(model, 0)
        if gemini and _refuses_thinking_level(response) and step + 1 < len(THINKING_LEVELS):
            _thinking[model] = step + 1  # e.g. gemini-3.8-flash has no "minimal": use "low"
            continue
        break
    if response.status_code == 429:
        wait = _quota_wait_seconds(response.text)
        why = "daily free quota used up" if wait >= 30 * 60 else f"rate limit, retry in {wait:.0f}s"
        raise RateLimited(f"{model}: {why}", wait)
    if response.status_code in BUSY_STATUSES:
        raise BusyError(f"{model} busy, HTTP {response.status_code}: {response.text[:120]}")
    if response.status_code != 200:
        problem = KeyProblem if _key_refused(response) else LLMError
        raise problem(f"{model}: HTTP {response.status_code}: {response.text[:160]}")
    try:
        content = response.json()["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise LLMError("unexpected response format") from exc
    return content or ""


def parse_json_block(text):
    """Pull the first {...} object out of a model reply."""
    if not text or not text.strip():
        raise LLMError("empty reply")
    cleaned = re.sub(r"```(?:json)?", "", text.strip())
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start == -1 or end <= start:
        raise LLMError("no JSON object in reply")
    try:
        data = json.loads(cleaned[start : end + 1])
    except json.JSONDecodeError as exc:
        raise LLMError("invalid JSON in reply") from exc
    if not isinstance(data, dict):
        raise LLMError("reply was not a JSON object")
    return data
