
# rag/llm.py
"""
LLM wrapper: OpenAI and HuggingFace backends.
"""

import logging
from typing import List
import os

logger = logging.getLogger(__name__)


class LLMProvider:
    """Abstract base for LLM providers."""
    
    def generate(self, prompt: str, temperature: float = 0.7, max_tokens: int = 500) -> str:
        """Generate response from prompt."""
        raise NotImplementedError


class OpenAILLM(LLMProvider):
    """OpenAI ChatCompletion API."""
    
    def __init__(self, api_key: str = None, model: str = "gpt-3.5-turbo"):
        try:
            import openai
        except ImportError:
            raise ImportError("openai not installed. Install with: pip install openai")
        
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError("OpenAI API key required. Set OPENAI_API_KEY env var.")
        
        self.model = model
        self.client = openai.OpenAI(api_key=self.api_key)
        logger.info(f"OpenAI LLM initialized. Model: {model}")
    
    def generate(self, prompt: str, temperature: float = 0.7, max_tokens: int = 500) -> str:
        """Generate response using OpenAI API."""
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": "You are a helpful assistant that answers questions based on provided context."},
                    {"role": "user", "content": prompt}
                ],
                temperature=temperature,
                max_tokens=max_tokens
            )
            answer = response.choices[0].message.content
            logger.info(f"Generated response ({len(answer)} chars) from OpenAI")
            return answer
        except Exception as e:
            logger.error(f"Error calling OpenAI API: {e}")
            raise


class HuggingFaceLLM(LLMProvider):
    """Local HuggingFace model via transformers pipeline."""
    
    def __init__(self, model_name: str = "mistralai/Mistral-7B-Instruct-v0.1"):
        try:
            from transformers import pipeline
        except ImportError:
            raise ImportError("transformers not installed. Install with: pip install transformers torch")
        
        self.model_name = model_name
        logger.info(f"Loading HuggingFace model: {model_name}")
        
        try:
            self.pipeline = pipeline(
                "text-generation",
                model=model_name,
                device=0  # Use GPU if available, otherwise CPU
            )
        except Exception as e:
            logger.warning(f"Failed to load with GPU, falling back to CPU: {e}")
            self.pipeline = pipeline(
                "text-generation",
                model=model_name,
                device=-1  # Force CPU
            )
        
        logger.info(f"HuggingFace LLM initialized. Model: {model_name}")
    
    def generate(self, prompt: str, temperature: float = 0.7, max_tokens: int = 500) -> str:
        """Generate response using HuggingFace pipeline."""
        try:
            outputs = self.pipeline(
                prompt,
                temperature=temperature,
                max_length=max_tokens,
                do_sample=True,
                top_p=0.9,
                return_full_text=False
            )
            answer = outputs[0]["generated_text"].strip()
            logger.info(f"Generated response ({len(answer)} chars) from HuggingFace")
            return answer
        except Exception as e:
            logger.error(f"Error calling HuggingFace pipeline: {e}")
            raise


def get_llm_provider(backend: str = "openai", **kwargs) -> LLMProvider:
    """Factory function to get LLM provider."""
    if backend == "openai":
        api_key = kwargs.get("api_key")
        model = kwargs.get("model", "gpt-3.5-turbo")
        return OpenAILLM(api_key, model)
    elif backend == "huggingface":
        model = kwargs.get("model", "mistralai/Mistral-7B-Instruct-v0.1")
        return HuggingFaceLLM(model)
    else:
        raise ValueError(f"Unknown LLM backend: {backend}")