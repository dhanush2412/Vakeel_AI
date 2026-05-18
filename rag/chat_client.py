# rag/chat_client.py
"""
Provider-agnostic chat-client factory.

The LLM_PROVIDER env var (default: groq) selects between:
- groq    → cloud LLM via Groq API (fast LPU inference)
- ollama  → local LLM via Ollama server

Both clients expose the same .chat(model, messages, temperature, max_tokens) signature
so agents.py is provider-independent.
"""

import os
import logging

logger = logging.getLogger(__name__)


# Role → provider-specific model name
MODELS = {
    "groq": {
        "fast":   "llama-3.1-8b-instant",
        "smart":  "llama-3.3-70b-versatile",
        "review": "openai/gpt-oss-20b",
    },
    "ollama": {
        # Defaults assume the user has pulled these:
        #   ollama pull llama3.2:3b
        #   ollama pull qwen2.5:3b
        # Override via OLLAMA_MODEL_FAST / SMART / REVIEW env vars.
        "fast":   os.getenv("OLLAMA_MODEL_FAST",   "llama3.2:3b"),
        "smart":  os.getenv("OLLAMA_MODEL_SMART",  "llama3.2:3b"),
        "review": os.getenv("OLLAMA_MODEL_REVIEW", "qwen2.5:3b"),
    },
}


def _provider() -> str:
    return os.getenv("LLM_PROVIDER", "groq").lower().strip()


_singleton = None


def get_chat_client():
    """Return a singleton chat client matching the current LLM_PROVIDER."""
    global _singleton
    if _singleton is not None:
        return _singleton

    provider = _provider()
    if provider == "ollama":
        from rag.ollama_client import OllamaClient
        _singleton = OllamaClient()
        logger.info("Chat client: OLLAMA (local)")
    elif provider == "groq":
        from rag.groq_client import GroqClient
        _singleton = GroqClient()
        logger.info("Chat client: GROQ (cloud)")
    else:
        raise ValueError(
            f"Unknown LLM_PROVIDER '{provider}'. Set LLM_PROVIDER=groq or LLM_PROVIDER=ollama in .env"
        )
    return _singleton


def get_model(role: str) -> str:
    """Get the provider-specific model name for a logical role."""
    provider = _provider()
    if provider not in MODELS:
        raise ValueError(f"Unknown LLM_PROVIDER '{provider}'")
    if role not in MODELS[provider]:
        raise ValueError(f"Unknown role '{role}'. Valid: {list(MODELS[provider].keys())}")
    return MODELS[provider][role]
