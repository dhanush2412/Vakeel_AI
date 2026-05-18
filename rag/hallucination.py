# rag/hallucination.py
"""
Hallucination detector: verifies each answer sentence is grounded
in the retrieved source chunks via cosine similarity.
"""

import re
import logging
from typing import List, Dict
import numpy as np

logger = logging.getLogger(__name__)


def _split_into_sentences(text: str) -> List[str]:
    """Split text into sentences, dropping very short fragments."""
    raw = re.split(r'(?<=[.!?])\s+', text)
    return [s.strip() for s in raw if len(s.strip()) > 15]


def check_hallucinations(
    answer: str,
    retrieved_chunks: List[Dict],
    embedding_provider,
    threshold: float = 0.5,
) -> List[Dict]:
    """
    For each sentence in the answer, find its max cosine similarity
    against any retrieved chunk. Flag as unsupported if below threshold.

    Returns:
        list of {sentence, supported: bool, max_similarity: float}
    """
    sentences = _split_into_sentences(answer)
    if not sentences or not retrieved_chunks:
        return []

    chunk_texts = [c["full_text"] for c in retrieved_chunks]

    sent_emb = embedding_provider.embed(sentences)
    chunk_emb = embedding_provider.embed(chunk_texts)

    sent_norm = sent_emb / (np.linalg.norm(sent_emb, axis=1, keepdims=True) + 1e-8)
    chunk_norm = chunk_emb / (np.linalg.norm(chunk_emb, axis=1, keepdims=True) + 1e-8)

    sims = sent_norm @ chunk_norm.T
    max_sims = sims.max(axis=1)

    results = [
        {
            "sentence": s,
            "supported": bool(score >= threshold),
            "max_similarity": float(score),
        }
        for s, score in zip(sentences, max_sims)
    ]

    unsupported = sum(1 for r in results if not r["supported"])
    logger.info(
        f"Hallucination check: {len(results)} sentences, "
        f"{unsupported} flagged as unsupported (threshold={threshold})"
    )
    return results
