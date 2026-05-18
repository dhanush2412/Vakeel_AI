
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


class HallucinationCheck(BaseModel):
    """Per-sentence grounding check against source chunks."""
    sentence: str = Field(..., description="Answer sentence")
    supported: bool = Field(..., description="True if sentence is grounded in sources")
    max_similarity: float = Field(..., description="Highest cosine similarity to any source chunk")


class QueryResponse(BaseModel):
    """Query response model."""
    answer: str = Field(..., description="Generated answer")
    sources: List[SourceItem] = Field(..., description="Source citations")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score [0, 1]")
    low_confidence: bool = Field(..., description="True if confidence < 0.35")
    reasoning_steps: List[str] = Field(
        default_factory=list, description="Chain-of-thought reasoning steps"
    )
    hallucination_check: List[HallucinationCheck] = Field(
        default_factory=list, description="Per-sentence grounding verification"
    )
    extracted_text_used: Optional[str] = Field(
        default=None, description="Combined context passed to LLM (for debugging)"
    )


class DraftRequest(BaseModel):
    """Document drafting request."""
    doc_type: str = Field(..., description="Document type: fir, petition, notice")
    fields: dict = Field(..., description="Field values for the template")


class DraftResponse(BaseModel):
    """Document drafting response."""
    doc_type: str = Field(..., description="Document type")
    rendered_text: str = Field(..., description="Rendered document text")


class ChatRequest(BaseModel):
    """Multi-agent chat request."""
    session_id: Optional[str] = Field(default=None, description="Conversation session id; omit to start a new session")
    message: str = Field(..., description="User message")


class AgentMessage(BaseModel):
    """One message produced by an agent during a chat turn."""
    agent: str = Field(..., description="Agent name: intake | interrogator | researcher | advocate | reviewer")
    content: str = Field(..., description="Agent's response text")
    sources: List[SourceItem] = Field(default_factory=list, description="Source citations (if any)")


class ChatResponse(BaseModel):
    """Multi-agent chat response — may include several agent messages."""
    session_id: str = Field(..., description="Session id")
    state: str = Field(..., description="Current conversation state")
    category: Optional[str] = Field(default=None, description="Detected legal category")
    messages: List[AgentMessage] = Field(..., description="Agent messages produced this turn")


class ChatStartResponse(BaseModel):
    """Response when a fresh chat session is opened."""
    session_id: str = Field(..., description="New session id")
    greeting: AgentMessage = Field(..., description="Opening greeting from intake agent")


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