
# api/models.py
"""
Pydantic models for API requests and responses.
"""

from pydantic import BaseModel, Field
from typing import List, Optional


class QueryRequest(BaseModel):
    """Query request model."""
    query: str = Field(..., min_length=1, description="User question")
    top_k: int = Field(default=5, ge=1, le=20, description="Number of chunks to retrieve")


class SourceItem(BaseModel):
    """Source citation item."""
    file: str = Field(..., description="Source file name")
    page: int = Field(..., description="Page number (PDF) or slide number (PPTX)")
    chunk_id: str = Field(..., description="Chunk identifier")
    text_snippet: str = Field(..., description="Text snippet from the source")
    score: float = Field(..., ge=0.0, le=1.0, description="Similarity score [0, 1]")


class QueryResponse(BaseModel):
    """Query response model."""
    answer: str = Field(..., description="Generated answer")
    sources: List[SourceItem] = Field(..., description="Source citations")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score [0, 1]")
    low_confidence: bool = Field(..., description="True if confidence < 0.35")
    extracted_text_used: Optional[str] = Field(
        default=None, description="Combined context passed to LLM (for debugging)"
    )


class UploadResponse(BaseModel):
    """File upload response."""
    doc_id: str = Field(..., description="Document identifier")
    chunks_created: int = Field(..., description="Number of chunks created")
    status: str = Field(..., description="Status message")


class HealthResponse(BaseModel):
    """Health check response."""
    status: str = Field(..., description="Health status")
    index_loaded: bool = Field(..., description="Whether FAISS index is loaded")
    chunks_in_index: int = Field(..., description="Total chunks in index")