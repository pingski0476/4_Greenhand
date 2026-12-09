"""Client for the tutor's LLM, which runs as a SEPARATE service (vLLM, Ollama, llama.cpp server, ...).

The web app no longer loads any model. It calls an OpenAI-compatible endpoint:

    POST {LLM_BASE_URL}/chat/completions      e.g. LLM_BASE_URL=http://10.0.1.4:8001/v1

* settings.LLM_BASE_URL / LLM_API_KEY / LLM_MODEL_ID select the server, its bearer key and the model name.
* Greedy decoding (temperature 0, same as the A6/A7 benchmarks), at most MAX_NEW_TOKENS new tokens, and
  settings.TUTOR_TIMEOUT_SECONDS seconds per request.
* Prefix caching of the fixed system prompt + examples is now the server's job (vLLM: --enable-prefix-caching;
  llama.cpp and Ollama cache the prompt prefix by default).

Public API:
    generate(messages) -> str     raw model text; raises LLMUnavailable if the service cannot answer
    usage() -> (prompt_tokens, completion_tokens) of the last generate() in this thread, or (None, None)
"""
import logging
import threading

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

MAX_NEW_TOKENS = 220

_local = threading.local()


class LLMUnavailable(Exception):
    """The LLM service could not be reached or could not produce an answer."""


def headers():
    return {"Authorization": f"Bearer {settings.LLM_API_KEY}"} if settings.LLM_API_KEY else {}


def usage():
    """Token counts reported by the server for this thread's last generate() call."""
    return getattr(_local, "usage", (None, None))


def generate(messages):
    """Send chat messages to the LLM service and return the raw reply text."""
    _local.usage = (None, None)
    try:
        response = requests.post(
            f"{settings.LLM_BASE_URL}/chat/completions", headers=headers(), timeout=settings.TUTOR_TIMEOUT_SECONDS,
            json={"model": settings.LLM_MODEL_ID, "messages": messages, "temperature": 0, "max_tokens": MAX_NEW_TOKENS})
        response.raise_for_status()
        body = response.json()
        text = body["choices"][0]["message"]["content"].strip()
    except (requests.RequestException, ValueError, KeyError, IndexError, AttributeError) as exc:
        logger.exception("LLM service failed")
        raise LLMUnavailable(str(exc)) from exc
    counts = body.get("usage") or {}
    _local.usage = (counts.get("prompt_tokens"), counts.get("completion_tokens"))
    return text
