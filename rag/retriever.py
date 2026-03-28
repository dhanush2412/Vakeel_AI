
# rag/retriever.py
"""
Query retrieval using embeddings and FAISS.
"""

import logging
from typing import List, Dict, Tuple
import numpy as np

logger = logging.getLogger(__name__)


class Retriever:
    """Retrieve relevant chunks using embeddings and FAISS."""
    
    def __init__(self, indexer, embedding_provider):
        """
        Args:
            indexer: FAISSIndexer instance
            embedding_provider: EmbeddingProvider instance
        """
        self.indexer = indexer
        embedding_provider_inst = embedding_provider
        self.embedding_provider = embedding_provider_inst
    
    def retrieve(self, query: str, top_k: int = 5) -> List[Dict]:
        """
        Retrieve top-k relevant chunks for a query.
        
        Args:
            query: query text
            top_k: number of chunks to retrieve
        
        Returns:
            list of dicts with keys: {chunk_id, file, page_or_slide, snippet, score}
        """
        # Embed query
        query_embedding = self.embedding_provider.embed([query])
        query_vector = query_embedding[0]
        
        # Search index
        results = self.indexer.search(query_vector, top_k=top_k)
        
        retrieved = []
        for metadata, score, chunk_text in results:
            retrieved.append({
                "chunk_id": metadata.get("chunk_id"),
                "file": metadata.get("file_name"),
                "page_or_slide": metadata.get("page_or_slide"),
                "snippet": chunk_text[:200] + ("..." if len(chunk_text) > 200 else ""),
                "full_text": chunk_text,
                "score": score,
                "metadata": metadata
            })
        
        logger.info(f"Retrieved {len(retrieved)} chunks for query: {query[:50]}...")
        return retrieved