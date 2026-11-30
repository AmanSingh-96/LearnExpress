"""Minimal client for any OpenAI-compatible chat API (Gemini, OpenAI, Groq, ...).

We ask the model for one JSON object and parse it defensively, because models
sometimes wrap JSON in markdown fences or add a sentence around it.
"""
import json
import re

import requests

from . import config


class LLMError(Exception):
    """Raised whenever the AI call fails; callers fall back to demo mode."""


def chat_json(system_prompt, user_prompt):
    url = config.LLM_BASE_URL.rstrip("/") + "/chat/completions"
    payload = {
        "model": config.LLM_MODEL,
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
        response = requests.post(url, json=payload, headers=headers, timeout=config.LLM_TIMEOUT_SECONDS)
    except requests.RequestException as exc:
        raise LLMError(f"network error ({exc.__class__.__name__})") from exc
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
