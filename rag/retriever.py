
# rag/retriever.py
"""
Query retrieval using embeddings and FAISS.
"""

import logging
import re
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
    
    # ---------------------------------------------------------------------------
    # Query expansion: adds domain-specific legal keywords so the embedding
    # lands closer to definition chunks (e.g. "steals phone" → Section 378 def)
    # ---------------------------------------------------------------------------
    # Keyword fallback: when a legal crime term is detected, also search SQLite
    # for chunks that LITERALLY contain the primary section text.
    _KEYWORD_MAP = [
        (
            ['steal', 'theft', 'stolen', 'rob', 'snatch', 'phone', 'mobile', 'wallet', 'bag'],
            ['378. Theft', '379. Punishment for theft', 'whoever intending to take dishonestly']
        ),
        (
            ['murder', 'kill', 'death', 'homicide'],
            ['300. Murder', '302. Punishment for murder', 'whoever causes death']
        ),
        (
            ['assault', 'hurt', 'beat', 'attack', 'wound'],
            ['319. Hurt', '351. Assault', '352. Punishment for assault']
        ),
        (
            ['rape', 'sexual assault', 'molestation'],
            ['375. Rape', '376. Punishment for rape']
        ),
        (
            ['fraud', 'cheat', 'deceive', 'forgery', 'scam'],
            ['415. Cheating', '420. Cheating and dishonestly']
        ),
        (
            ['kidnap', 'abduct', 'hostage'],
            ['359. Kidnapping', '363. Punishment for kidnapping']
        ),
        (
            ['dowry', 'cruelty', 'domestic violence'],
            ['304B. Dowry death', '498A. Husband or relative']
        ),
    ]

    _LEGAL_EXPANSIONS = [
        # theft / stealing
        (
            ['steal', 'theft', 'stolen', 'rob', 'snatch', 'pocket', 'pickpocket',
             'mobile', 'phone', 'wallet', 'purse', 'chain', 'jewel', 'bag'],
            'theft IPC section 378 379 whoever intending take dishonestly moveable property'
        ),
        # murder / killing
        (
            ['murder', 'kill', 'killed', 'death', 'homicide', 'shoot', 'stab'],
            'murder IPC section 302 300 whoever causes death culpable homicide'
        ),
        # assault / hurt
        (
            ['assault', 'beat', 'hurt', 'injure', 'attack', 'slap', 'punch', 'wound'],
            'hurt assault IPC section 351 352 319 320 whoever causes bodily pain'
        ),
        # rape / sexual assault
        (
            ['rape', 'sexual assault', 'molestation', 'outrage modesty'],
            'rape sexual assault IPC section 375 376 whoever commits'
        ),
        # fraud / cheating
        (
            ['fraud', 'cheat', 'deceive', 'forgery', 'fake', 'scam'],
            'cheating fraud IPC section 415 420 417 whoever deceives induces'
        ),
        # kidnapping
        (
            ['kidnap', 'abduct', 'abduction', 'hostage'],
            'kidnapping abduction IPC section 359 360 361 363'
        ),
        # dowry
        (
            ['dowry', 'harassment', 'domestic violence', 'cruelty wife'],
            'dowry cruelty IPC section 304B 498A husband relative demand'
        ),
    ]

    def _expand_query(self, query: str) -> str:
        """Append legal keywords so the query embedding lands near definition chunks."""
        q_lower = query.lower()
        extras = []
        for keywords, expansion in self._LEGAL_EXPANSIONS:
            if any(kw in q_lower for kw in keywords):
                extras.append(expansion)
        if extras:
            expanded = query + '. ' + ' '.join(extras)
            logger.debug(f"Query expanded: {expanded[:120]}")
            return expanded
        return query

    def retrieve(self, query: str, top_k: int = 5) -> List[Dict]:
        """
        Retrieve top-k relevant chunks for a query.

        Args:
            query: query text
            top_k: number of chunks to retrieve

        Returns:
            list of dicts with keys: {chunk_id, file, page_or_slide, snippet, score}
        """
        # 1. Vector search with expanded query
        expanded = self._expand_query(query)
        query_embedding = self.embedding_provider.embed([expanded])
        query_vector = query_embedding[0]
        vector_results = self.indexer.search(query_vector, top_k=top_k)

        # 2. Keyword fallback — exact matches for primary law sections
        keyword_results = self._keyword_fallback(query)

        # 3. Merge: keyword hits first (always included), then fill with vector results
        seen_ids = set()
        merged = []

        # Keyword hits go first — they are guaranteed slots
        for metadata, score, chunk_text in keyword_results:
            cid = metadata.get("chunk_id") or chunk_text[:60]
            if cid not in seen_ids:
                seen_ids.add(cid)
                merged.append((metadata, score, chunk_text))

        # Vector results fill remaining slots
        for metadata, score, chunk_text in vector_results:
            cid = metadata.get("chunk_id") or chunk_text[:60]
            if cid not in seen_ids:
                seen_ids.add(cid)
                merged.append((metadata, score, chunk_text))

        # Cap at top_k (keyword slots + vector slots)
        merged = merged[:top_k]

        retrieved = []
        for metadata, score, chunk_text in merged:
            retrieved.append({
                "chunk_id": metadata.get("chunk_id"),
                "file": metadata.get("file_name"),
                "page_or_slide": metadata.get("page_or_slide"),
                "snippet": chunk_text[:200] + ("..." if len(chunk_text) > 200 else ""),
                "full_text": chunk_text,
                "score": score,
                "metadata": metadata
            })

        logger.info(f"Retrieved {len(retrieved)} chunks (vector + keyword) for: {query[:50]}...")
        return retrieved

    def _keyword_fallback(self, query: str) -> List[Tuple]:
        """Find chunks by exact keyword match for legal queries."""
        q_lower = query.lower()
        keywords = []

        # Explicit section numbers in query (e.g. "section 302")
        for num in re.findall(r'\b(?:section|sec\.?|s\.)\s*(\d{3}[a-z]?)\b', q_lower):
            keywords.append(f'{num}.')

        # Crime-type → primary section text mapping
        for crime_terms, section_keywords in self._KEYWORD_MAP:
            if any(term in q_lower for term in crime_terms):
                keywords.extend(section_keywords)
                break  # one match is enough

        if not keywords:
            return []

        return self.indexer.keyword_search(keywords, top_k=4)