"""Every setting comes from environment variables, so the app starts with zero setup.

Three ways to run, same app:
    nothing set          rules only: live captions from the browser, the rule reader examines
    LLM_API_KEY          cloud AI: an LLM writes down the audio, reads the answers and asks
    models/ downloaded   edge AI: speech to text and the voice check run on this machine's own CPU
The last two can be combined, and each one falls back to the next when something fails.
"""
import os

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PORT = int(os.environ.get("PORT", "3000"))
DATA_DIR = os.environ.get("DATA_DIR", os.path.join(_ROOT, "data"))

# ---- cloud AI: any OpenAI-compatible chat API (default: Google Gemini) ----
LLM_API_KEY = os.environ.get("LLM_API_KEY", "").strip()
LLM_BASE_URL = os.environ.get(
    "LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/"
).strip()
LLM_MODEL = os.environ.get("LLM_MODEL", "gemini-3.8-flash").strip()
_GEMINI = "generativelanguage.googleapis.com" in LLM_BASE_URL
# Backup models (comma-separated), tried in order when the main model is busy, out of
# quota or cannot answer. Each Gemini model has its own free quota: in December 2026 20 calls
# a day for the first two, 500 for the "lite" ones. Empty means: the defaults below for
# Gemini, none for other providers.
_LITE = "gemini-3.5-flash-lite,gemini-3.1-flash-lite"
LLM_FALLBACK_MODEL = os.environ.get("LLM_FALLBACK_MODEL", "").strip() or (f"gemini-3.6-flash,{_LITE}" if _GEMINI else "")
# Models tried first for turning recorded answers into text: light and fast, with a big quota,
# so transcription does not use up the quota of the examiner.
LLM_TRANSCRIBE_MODEL = os.environ.get("LLM_TRANSCRIBE_MODEL", "").strip() or (_LITE if _GEMINI else "")
LLM_TIMEOUT_SECONDS = float(os.environ.get("LLM_TIMEOUT_SECONDS", "40"))

# ---- edge AI: models that run on this machine (see tools/get_models.py) ----
MODELS_DIR = os.environ.get("MODELS_DIR", os.path.join(_ROOT, "models"))
EDGE_THREADS = int(os.environ.get("EDGE_THREADS", "0")) or min(4, os.cpu_count() or 1)
# "auto": the cloud if a key is set, else the edge model, else the browser's captions.
# "edge": never send audio to the cloud, even when a key is set.
SPEECH = os.environ.get("SPEECH", "auto").strip().lower()

# AI calls allowed per visitor: BURST at once, then this many a minute. Protects the free quota.
AI_CALLS_BURST = int(os.environ.get("AI_CALLS_BURST", "30"))
AI_CALLS_PER_MINUTE = float(os.environ.get("AI_CALLS_PER_MINUTE", "8"))

_PLACEHOLDER_HINTS = ("your", "placeholder", "changeme", "<", "xxx")


def ai_enabled():
    """True only when a real-looking API key is set (placeholders don't count)."""
    key = LLM_API_KEY.lower()
    return bool(key) and not any(hint in key for hint in _PLACEHOLDER_HINTS)
