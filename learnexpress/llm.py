"""Minimal client for any OpenAI-compatible chat API (Gemini, OpenAI, Groq, ...).

We ask the model for one JSON object and parse it defensively, because models
sometimes wrap JSON in markdown fences or add a sentence around it.

If the main model is busy, rate-limited (HTTP 429 or 5xx) or too slow, the
same question goes to a backup model (LLM_FALLBACK_MODEL), then once more to
the main model, all inside one time budget (LLM_TIMEOUT_SECONDS). A model that
cannot answer at all (for example, not found) is skipped for the rest of that
question. A wrong key stops at once, and the app falls back to its keyword check.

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


THINKING_LEVELS = ["minimal", "low", None]  # None: leave the model's own default
_thinking = {}  # model name -> index into THINKING_LEVELS that the model accepts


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
    broken = set()  # models that failed for a reason a retry cannot fix
    for model, wait in _attempts():
        if model in broken:
            continue
        time.sleep(wait)
        remaining = deadline - time.monotonic()
        if remaining < 2:
            break
        try:
            return _ask(model, messages, temperature, min(attempt_seconds, remaining))
        except BusyError as exc:
            last_error = exc  # busy or slow: move on to the next attempt
        except KeyProblem:
            raise  # a wrong key: no model will work
        except LLMError as exc:
            broken.add(model)  # this model cannot do it (e.g. not found): try the other one
            last_error = exc
    raise LLMError(str(last_error))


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
