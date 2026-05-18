# rag/groq_client.py
"""
Thin wrapper around Groq's chat completions API used by all agents.
"""

import os
import logging
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)


class GroqClient:
    """Singleton-style client; one instance shared across all agents."""

    def __init__(self, api_key: Optional[str] = None):
        try:
            from groq import Groq
        except ImportError:
            raise ImportError("groq not installed. Install with: pip install groq")

        self.api_key = api_key or os.getenv("GROQ_API_KEY")
        if not self.api_key:
            raise ValueError("GROQ_API_KEY env var is required for multi-agent mode.")

        self.client = Groq(api_key=self.api_key)
        logger.info("Groq client initialized.")

    def chat(
        self,
        model: str,
        messages: List[Dict],
        temperature: float = 0.4,
        max_tokens: int = 800,
    ) -> str:
        """Run a chat completion against the given Groq model."""
        try:
            response = self.client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
            )
            content = response.choices[0].message.content or ""
            logger.info(
                f"Groq {model}: {len(content)} chars returned"
            )
            return content.strip()
        except Exception as e:
            logger.error(f"Groq API error ({model}): {e}")
            raise


_singleton: Optional[GroqClient] = None


def get_groq_client() -> GroqClient:
    """Return a shared GroqClient instance (lazy init)."""
    global _singleton
    if _singleton is None:
        _singleton = GroqClient()
    return _singleton
