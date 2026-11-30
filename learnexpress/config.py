"""Every setting comes from environment variables, so the app starts with zero setup.

With no API key the app runs in "demo mode" (a keyword check that needs no
internet service). Add LLM_API_KEY to switch on the real AI examiner.
"""
import os

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PORT = int(os.environ.get("PORT", "3000"))
DATA_DIR = os.environ.get("DATA_DIR", os.path.join(_ROOT, "data"))

# Any OpenAI-compatible chat API works. The default points at Google Gemini's
# OpenAI-compatible endpoint (free key from Google AI Studio).
LLM_API_KEY = os.environ.get("LLM_API_KEY", "").strip()
LLM_BASE_URL = os.environ.get(
    "LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/"
).strip()
LLM_MODEL = os.environ.get("LLM_MODEL", "gemini-3.8-flash").strip()
_GEMINI = "generativelanguage.googleapis.com" in LLM_BASE_URL
# Backup models (comma-separated), tried in order when the main model is busy, out of
# quota or cannot answer. Each Gemini model has its own free quota. Empty means: the
# defaults below for Gemini, none for other providers.
_DEFAULT_FALLBACK = "gemini-3.6-flash,gemini-3.5-flash-lite" if _GEMINI else ""
LLM_FALLBACK_MODEL = os.environ.get("LLM_FALLBACK_MODEL", "").strip() or _DEFAULT_FALLBACK
# Model tried first for turning recorded answers into text: a light, fast model with
# its own quota, so transcription does not use up the quota of the grading model.
_DEFAULT_TRANSCRIBE = "gemini-3.5-flash-lite" if _GEMINI else ""
LLM_TRANSCRIBE_MODEL = os.environ.get("LLM_TRANSCRIBE_MODEL", "").strip() or _DEFAULT_TRANSCRIBE
LLM_TIMEOUT_SECONDS = float(os.environ.get("LLM_TIMEOUT_SECONDS", "40"))

_PLACEHOLDER_HINTS = ("your", "placeholder", "changeme", "<", "xxx")


def ai_enabled():
    """True only when a real-looking API key is set (placeholders don't count)."""
    key = LLM_API_KEY.lower()
    return bool(key) and not any(hint in key for hint in _PLACEHOLDER_HINTS)
