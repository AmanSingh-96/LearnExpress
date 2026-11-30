"""Minimal client for any OpenAI-compatible chat API (Gemini, OpenAI, Groq, ...).

We ask the model for one JSON object and parse it defensively, because models
sometimes wrap JSON in markdown fences or add a sentence around it.

A busy or rate-limited reply (HTTP 429 or 5xx) is tried once more, then sent to
a backup model (LLM_FALLBACK_MODEL), all inside one time budget. Any other
failure raises LLMError at once, and the app falls back to its keyword check.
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


def _attempts():
    """(model, seconds to wait first): the main model twice, then the backup model."""
    plan = [(config.LLM_MODEL, 0.0), (config.LLM_MODEL, 1.0)]
    backup = config.LLM_FALLBACK_MODEL
    if backup and backup != config.LLM_MODEL:
        plan.append((backup, 0.0))
    return plan


def chat_json(system_prompt, user_prompt):
    deadline = time.monotonic() + config.LLM_TIMEOUT_SECONDS
    last_error = LLMError("no time left for the AI call")
    for model, wait in _attempts():
        time.sleep(wait)
        remaining = deadline - time.monotonic()
        if remaining < 2:
            break
        try:
            return _ask(model, system_prompt, user_prompt, remaining)
        except BusyError as exc:
            last_error = exc  # busy: try again, or move on to the backup model
    raise LLMError(str(last_error))


def _ask(model, system_prompt, user_prompt, timeout):
    url = config.LLM_BASE_URL.rstrip("/") + "/chat/completions"
    payload = {
        "model": model,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    if "generativelanguage.googleapis.com" in url:
        payload["reasoning_effort"] = "low"  # quicker replies from Gemini
    headers = {"Authorization": f"Bearer {config.LLM_API_KEY}"}
    try:
        response = requests.post(url, json=payload, headers=headers, timeout=timeout)
    except requests.Timeout as exc:
        raise LLMError(f"{model} took too long") from exc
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
    return parse_json_block(content)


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
