
# rag/__init__.py
"""
Local-First RAG Chatbot Package

Core modules:
- ingest: PDF/PPTX extraction and chunking
- embeddings: Pluggable embedding backends (local/OpenAI)
- indexer: FAISS vector index with SQLite metadata
- retriever: Query retrieval with similarity search
- llm: LLM backends (local HuggingFace / OpenAI)
- prompt: Prompt templates and composition
- confidence: Confidence scoring from retrieval results
"""

__version__ = "1.0.0"
__author__ = "Local RAG Team"

# Public API
from rag.ingest import DocumentIngester, chunk_text, DocumentExtractor
from rag.embeddings import get_embedding_provider, EmbeddingProvider, LocalEmbeddings, OpenAIEmbeddings
from rag.indexer import FAISSIndexer
from rag.retriever import Retriever
from rag.llm import get_llm_provider, LLMProvider, OpenAILLM, HuggingFaceLLM
from rag.prompt import compose_rag_prompt, compose_confidence_disclaimer
from rag.confidence import compute_confidence, is_low_confidence

__all__ = [
    "DocumentIngester",
    "chunk_text",
    "DocumentExtractor",
    "get_embedding_provider",
    "EmbeddingProvider",
    "LocalEmbeddings",
    "OpenAIEmbeddings",
    "FAISSIndexer",
    "Retriever",
    "get_llm_provider",
    "LLMProvider",
    "OpenAILLM",
    "HuggingFaceLLM",
    "compose_rag_prompt",
    "compose_confidence_disclaimer",
    "compute_confidence",
    "is_low_confidence",
]