# rag/ollama_client.py
"""
Wrapper around a locally-running Ollama server.
Same `chat(model, messages, ...)` interface as GroqClient so agents
can swap providers via env var.
"""

import os
import logging
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)


class OllamaClient:
    """Local LLM client backed by a running `ollama serve` process."""

    def __init__(self, host: Optional[str] = None):
        try:
            import ollama
        except ImportError:
            raise ImportError("ollama not installed. Run: pip install ollama")

        self.host = host or os.getenv("OLLAMA_HOST", "http://localhost:11434")
        self.client = ollama.Client(host=self.host)
        logger.info(f"Ollama client initialized → {self.host}")

    def chat(
        self,
        model: str,
        messages: List[Dict],
        temperature: float = 0.4,
        max_tokens: int = 800,
    ) -> str:
        """Run a chat completion against the local Ollama model."""
        try:
            response = self.client.chat(
                model=model,
                messages=messages,
                options={
                    "temperature": temperature,
                    "num_predict": max_tokens,
                },
            )
            content = response.get("message", {}).get("content", "") or ""
            logger.info(f"Ollama {model}: {len(content)} chars returned")
            return content.strip()
        except Exception as e:
            msg = str(e)
            if "model" in msg.lower() and ("not found" in msg.lower() or "pull" in msg.lower()):
                raise RuntimeError(
                    f"Ollama model '{model}' is not pulled. Run: ollama pull {model}"
                ) from e
            logger.error(f"Ollama error ({model}): {e}")
            raise
