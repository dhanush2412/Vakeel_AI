
# rag/prompt.py
"""
Prompt templates and composition for grounded answers.
"""

import logging
from typing import List, Dict

logger = logging.getLogger(__name__)


SYSTEM_PROMPT = """You are a helpful assistant that answers questions based STRICTLY on the provided context.

CRITICAL RULES:
1. ONLY use information from the provided context passages.
2. If the context does not contain relevant information, say: "I don't have enough information in the provided documents to answer this question."
3. Do NOT make up or infer information outside the context.
4. For each key fact in your answer, mentally note which passage it came from (this helps ensure grounding).
5. Keep your answer concise and factual.
"""


def compose_rag_prompt(query: str, retrieved_chunks: List[Dict], max_context_length: int = 8000) -> str:
    """
    Compose RAG prompt with query and context.
    
    Args:
        query: user question
        retrieved_chunks: list of dicts with 'full_text' key
        max_context_length: truncate context if needed
    
    Returns:
        composed prompt string
    """
    # Build context from retrieved chunks
    context_parts = []
    total_length = 0
    
    for i, chunk in enumerate(retrieved_chunks, 1):
        text = chunk.get("full_text", "")
        file = chunk.get("file", "unknown")
        page = chunk.get("page_or_slide", "?")
        
        # Format as "Passage N: [from FILE, page/slide X]"
        header = f"\n[Passage {i} - from {file}, page/slide {page}]"
        content = text[:1500] + ("..." if len(text) > 1500 else "")
        
        passage = header + "\n" + content
        
        if total_length + len(passage) <= max_context_length:
            context_parts.append(passage)
            total_length += len(passage)
        else:
            # Truncate if exceeding budget
            remaining = max_context_length - total_length
            if remaining > 100:
                truncated = passage[:remaining] + "..."
                context_parts.append(truncated)
            break
    
    context_section = "\n".join(context_parts) if context_parts else "No relevant context found."
    
    # Compose final prompt
    prompt = f"""{SYSTEM_PROMPT}

CONTEXT FROM DOCUMENTS:
{context_section}

USER QUESTION:
{query}

ANSWER (based strictly on the above context):
"""
    
    logger.debug(f"Composed RAG prompt ({len(prompt)} chars) with {len(retrieved_chunks)} chunks")
    return prompt


def compose_confidence_disclaimer(confidence: float, low_threshold: float = 0.35) -> str:
    """
    Generate optional disclaimer if confidence is low.
    
    Returns:
        disclaimer string (empty if confidence acceptable)
    """
    if confidence < low_threshold:
        return f"\n⚠️ Note: Low confidence ({confidence:.1%}) - This answer is based on limited matching information. Please verify independently."
    return ""