# rag/embeddings.py
"""
Pluggable embedding backends: local (sentence-transformers) and OpenAI.
"""

import logging
from typing import List
from pathlib import Path
import numpy as np
import os

logger = logging.getLogger(__name__)


class EmbeddingProvider:
    """Abstract base for embedding providers."""
    
    def embed(self, texts: List[str], batch_size: int = 32) -> np.ndarray:
        """Embed texts. Returns (N, dim) array."""
        raise NotImplementedError


class LocalEmbeddings(EmbeddingProvider):
    """Local sentence-transformers embeddings."""
    
    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        """Initialize sentence-transformers model."""
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError:
            raise ImportError(
                "sentence-transformers not installed. "
                "Install with: pip install sentence-transformers"
            )
        
        self.model_name = model_name
        logger.info(f"Loading local embedding model: {model_name}")
        self.model = SentenceTransformer(model_name)
        self.dim = self.model.get_sentence_embedding_dimension()
        logger.info(f"Model loaded. Embedding dimension: {self.dim}")
    
    def embed(self, texts: List[str], batch_size: int = 32) -> np.ndarray:
        """Embed texts with batching."""
        if not texts:
            return np.array([])
        
        logger.info(f"Embedding {len(texts)} texts with batch_size={batch_size}")
        embeddings = self.model.encode(
            texts,
            batch_size=batch_size,
            show_progress_bar=True,
            convert_to_numpy=True
        )
        return embeddings


class OpenAIEmbeddings(EmbeddingProvider):
    """OpenAI embedding API."""
    
    def __init__(self, api_key: str = None, model: str = "text-embedding-3-small"):
        """Initialize OpenAI embeddings."""
        try:
            import openai
        except ImportError:
            raise ImportError("openai not installed. Install with: pip install openai")
        
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        if not self.api_key:
            raise ValueError(
                "OpenAI API key required. Set OPENAI_API_KEY env var or pass api_key."
            )
        
        self.model = model
        self.client = openai.OpenAI(api_key=self.api_key)
        
        # Get embedding dimension by embedding a test string
        test_embedding = self.client.embeddings.create(
            input="test",
            model=self.model
        )
        self.dim = len(test_embedding.data[0].embedding)
        logger.info(f"OpenAI embeddings initialized. Model: {model}, dim: {self.dim}")
    
    def embed(self, texts: List[str], batch_size: int = 32) -> np.ndarray:
        """Embed texts using OpenAI API with batching."""
        if not texts:
            return np.array([])
        
        embeddings = []
        logger.info(f"Embedding {len(texts)} texts via OpenAI")
        
        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            response = self.client.embeddings.create(
                input=batch,
                model=self.model
            )
            
            # Extract embeddings from response
            for item in response.data:
                embeddings.append(item.embedding)
            
            logger.info(f"Embedded batch {i // batch_size + 1}/{(len(texts) + batch_size - 1) // batch_size}")
        
        return np.array(embeddings, dtype=np.float32)


def get_embedding_provider(backend: str = "local", **kwargs) -> EmbeddingProvider:
    """Factory function to get embedding provider."""
    if backend == "local":
        model = kwargs.get("model", "all-MiniLM-L6-v2")
        return LocalEmbeddings(model)
    elif backend == "openai":
        api_key = kwargs.get("api_key")
        model = kwargs.get("model", "text-embedding-3-small")
        return OpenAIEmbeddings(api_key, model)
    else:
        raise ValueError(f"Unknown embedding backend: {backend}")