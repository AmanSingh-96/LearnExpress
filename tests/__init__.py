"""All tests:  python -m unittest

This file runs before every test: an empty database, no models and no key, whatever is set on
your own machine. Nothing here needs the internet.
"""
import os
import tempfile

for _name in ("LLM_BASE_URL", "LLM_MODEL", "LLM_FALLBACK_MODEL", "LLM_TRANSCRIBE_MODEL", "LLM_TIMEOUT_SECONDS"):
    os.environ.pop(_name, None)
os.environ.update(DATA_DIR=tempfile.mkdtemp(prefix="learnexpress-test-"), MODELS_DIR="/no/models/here",
                  LLM_API_KEY="", SPEECH="auto")
