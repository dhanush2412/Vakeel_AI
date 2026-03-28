
# api/main.py
"""
FastAPI RAG application with query, upload, and health endpoints.
"""

import logging
import os
import tempfile
from pathlib import Path
from datetime import datetime

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

# Import RAG modules (adjust import paths if using separate package)
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from api.models import QueryRequest, QueryResponse, SourceItem, UploadResponse, HealthResponse
from rag.ingest import DocumentIngester
from rag.embeddings import get_embedding_provider
from rag.indexer import FAISSIndexer
from rag.retriever import Retriever
from rag.llm import get_llm_provider
from rag.prompt import compose_rag_prompt, compose_confidence_disclaimer
from rag.confidence import compute_confidence, is_low_confidence

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="Local RAG Chatbot",
    description="Retrieval-Augmented Generation system for local document querying",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

# Global state
state = {
    "indexer": None,
    "retriever": None,
    "llm": None,
    "embedding_provider": None
}


@app.on_event("startup")
def startup_event():
    """Initialize RAG components on startup."""
    logger.info("Initializing RAG system...")
    
    # Read configuration from environment
    embedding_backend = os.getenv("EMBEDDING_BACKEND", "local")
    embedding_model = os.getenv("EMBEDDING_MODEL", "all-MiniLM-L6-v2")
    llm_backend = os.getenv("LLM_BACKEND", "huggingface")
    llm_model = os.getenv("HF_MODEL", "HuggingFaceTB/SmolLM2-135M-Instruct")
    index_dir = os.getenv("INDEX_DIR", "./index")
    
    try:
        # Initialize embedding provider
        logger.info(f"Loading embedding provider: {embedding_backend} ({embedding_model})")
        state["embedding_provider"] = get_embedding_provider(
            backend=embedding_backend,
            model=embedding_model
        )
        
        # Initialize indexer
        embedding_dim = state["embedding_provider"].dim
        state["indexer"] = FAISSIndexer(index_dir=index_dir, embedding_dim=embedding_dim)
        state["indexer"].load_index()
        
        # Initialize retriever
        state["retriever"] = Retriever(state["indexer"], state["embedding_provider"])
        
        # Initialize LLM provider
        logger.info(f"Loading LLM provider: {llm_backend} ({llm_model})")
        state["llm"] = get_llm_provider(
            backend=llm_backend,
            model=llm_model
        )
        
        logger.info("RAG system initialization complete")
    except Exception as e:
        logger.error(f"Failed to initialize RAG system: {e}")
        raise


@app.get("/health", response_model=HealthResponse)
def health_check():
    """Health check endpoint."""
    try:
        stats = state["indexer"].get_stats()
        return HealthResponse(
            status="healthy",
            index_loaded=stats.get("loaded", False),
            chunks_in_index=stats.get("total_chunks", 0)
        )
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        raise HTTPException(status_code=503, detail="Service unavailable")


@app.post("/query", response_model=QueryResponse)
def query_rag(request: QueryRequest):
    """
    Query the RAG system and retrieve an answer with citations.
    """
    try:
        logger.info(f"Query: {request.query}")
        
        # Retrieve relevant chunks
        retrieved = state["retriever"].retrieve(request.query, top_k=request.top_k)
        
        if not retrieved:
            logger.warning("No relevant chunks found")
            return QueryResponse(
                answer="No relevant information found in the indexed documents.",
                sources=[],
                confidence=0.0,
                low_confidence=True
            )
        
        # Compose prompt
        rag_prompt = compose_rag_prompt(request.query, retrieved)
        
        # Generate answer
        answer = state["llm"].generate(rag_prompt, temperature=0.7, max_tokens=500)
        
        # Compute confidence
        scores = [chunk["score"] for chunk in retrieved]
        confidence = compute_confidence(scores)
        low_conf = is_low_confidence(confidence)
        
        # Add disclaimer if low confidence
        if low_conf:
            answer += compose_confidence_disclaimer(confidence)
        
        # Format sources
        sources = [
            SourceItem(
                file=chunk["file"],
                page=chunk["page_or_slide"] or 0,
                chunk_id=chunk["chunk_id"],
                text_snippet=chunk["snippet"],
                score=chunk["score"]
            )
            for chunk in retrieved
        ]
        
        # Prepare extracted text used (for debugging)
        extracted_text = "\n---\n".join([
            f"[{chunk['file']} p.{chunk['page_or_slide']}] {chunk['full_text'][:300]}..."
            for chunk in retrieved
        ])
        
        logger.info(f"Query processed. Confidence: {confidence:.3f}, Sources: {len(sources)}")
        
        return QueryResponse(
            answer=answer,
            sources=sources,
            confidence=confidence,
            low_confidence=low_conf,
            extracted_text_used=extracted_text
        )
    
    except Exception as e:
        logger.error(f"Query failed: {e}")
        raise HTTPException(status_code=500, detail=f"Query processing failed: {str(e)}")


@app.post("/upload", response_model=UploadResponse)
def upload_document(file: UploadFile = File(...)):
    """
    Upload and ingest a PDF or PPTX document.
    """
    try:
        # Validate file type
        if not file.filename.lower().endswith((".pdf", ".pptx")):
            raise HTTPException(
                status_code=400,
                detail="File must be PDF or PPTX"
            )
        
        logger.info(f"Uploading file: {file.filename}")
        
        # Save to temporary file
        with tempfile.NamedTemporaryFile(delete=False, suffix=Path(file.filename).suffix) as tmp:
            tmp.write(file.file.read())
            tmp_path = tmp.name
        
        try:
            # Ingest file
            ingester = DocumentIngester(chunk_size=800, chunk_overlap=120)
            chunks = ingester.ingest_file(tmp_path)
            
            if not chunks:
                raise HTTPException(
                    status_code=400,
                    detail="Failed to extract text from file"
                )
            
            # Extract texts and metadata
            chunk_texts = [chunk["chunk_text"] for chunk in chunks]
            metadatas = [
                {
                    "chunk_id": chunk["chunk_id"],
                    "file_name": file.filename,
                    "page_or_slide": chunk["metadata"].get("page") or chunk["metadata"].get("slide"),
                    **chunk["metadata"]
                }
                for chunk in chunks
            ]
            
            # Embed chunks
            embeddings = state["embedding_provider"].embed(chunk_texts)
            
            # Create/update index
            state["indexer"].create_index(embeddings, metadatas, chunk_texts)
            
            # Reload retriever
            state["indexer"].load_index()
            state["retriever"] = Retriever(state["indexer"], state["embedding_provider"])
            
            doc_id = f"doc_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{Path(file.filename).stem}"
            logger.info(f"File ingested successfully. Chunks: {len(chunks)}")
            
            return UploadResponse(
                doc_id=doc_id,
                chunks_created=len(chunks),
                status="indexed"
            )
        
        finally:
            # Clean up temporary file
            Path(tmp_path).unlink(missing_ok=True)
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Upload failed: {e}")
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")


# Serve frontend — must come after all API routes
import os as _os
_frontend_dir = _os.path.join(_os.path.dirname(__file__), "..", "frontend")
if _os.path.isdir(_frontend_dir):
    app.mount("/", StaticFiles(directory=_frontend_dir, html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)