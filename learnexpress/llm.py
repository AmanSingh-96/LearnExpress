"""Minimal client for any OpenAI-compatible chat API (Gemini, OpenAI, Groq, ...).

We ask the model for one JSON object and parse it defensively, because models
sometimes wrap JSON in markdown fences or add a sentence around it.

If the main model is busy, rate-limited (HTTP 429 or 5xx) or too slow, the
same question goes to a backup model (LLM_FALLBACK_MODEL), then once more to
the main model, all inside one time budget (LLM_TIMEOUT_SECONDS). Other errors
from the main model, such as a wrong key, stop at once, and the app falls back
to its keyword check.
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


ATTEMPT_SECONDS = 15  # one slow attempt may not use up the whole budget
TRANSCRIBE_ATTEMPT_SECONDS = 30  # a 3-minute recording takes longer than a text reply
TRANSCRIBE_BUDGET_SECONDS = 60


def _attempts():
    """(model, seconds to wait first): main model, backup model, then main again."""
    main, backup = config.LLM_MODEL, config.LLM_FALLBACK_MODEL
    if not backup or backup == main:
        return [(main, 0.0), (main, 1.0)]
    return [(main, 0.0), (backup, 0.0), (main, 1.0)]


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
    ).strip()
    if text.startswith("```"):
        text = text.strip("`").strip()
    return text.strip().strip('"').strip()


def _complete(messages, temperature=0.2, attempt_seconds=ATTEMPT_SECONDS, budget=None):
    deadline = time.monotonic() + (budget or config.LLM_TIMEOUT_SECONDS)
    last_error = LLMError("no time left for the AI call")
    for model, wait in _attempts():
        time.sleep(wait)
        remaining = deadline - time.monotonic()
        if remaining < 2:
            break
        try:
            return _ask(model, messages, temperature, min(attempt_seconds, remaining))
        except BusyError as exc:
            last_error = exc  # busy or slow: move on to the next attempt
        except LLMError as exc:
            if model == config.LLM_MODEL:
                raise  # e.g. a wrong key: trying again will not help
            last_error = exc  # the backup model failed: the main model gets one more try
    raise LLMError(str(last_error))


def _ask(model, messages, temperature, timeout):
    url = config.LLM_BASE_URL.rstrip("/") + "/chat/completions"
    payload = {"model": model, "messages": messages}
    if "generativelanguage.googleapis.com" in url:
        # Least thinking for fast replies. Gemini 3 keeps its default temperature (1.0):
        # Google's guide warns that lower values can cause looping.
        payload["reasoning_effort"] = "minimal"
    else:
        payload["temperature"] = temperature
    headers = {"Authorization": f"Bearer {config.LLM_API_KEY}"}
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=timeout)
    except requests.Timeout as exc:
        raise BusyError(f"{model} took longer than {timeout:.0f}s") from exc
    except requests.RequestException as exc:
        raise BusyError(f"network error ({exc.__class__.__name__})") from exc
    if response.status_code in BUSY_STATUSES:
        raise BusyError(f"{model} busy, HTTP {response.status_code}: {response.text[:120]}")
    if response.status_code != 200:
        raise LLMError(f"HTTP {response.status_code}: {response.text[:160]}")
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
