
# rag/indexer.py
"""
FAISS index creation, persistence, and search.
"""

import logging
from pathlib import Path
from typing import List, Dict, Tuple
import json
import sqlite3
import numpy as np

logger = logging.getLogger(__name__)


class FAISSIndexer:
    """FAISS vector index with metadata persistence."""
    
    def __init__(self, index_dir: str = "./index", embedding_dim: int = 384):
        self.index_dir = Path(index_dir)
        self.index_dir.mkdir(parents=True, exist_ok=True)
        self.index_path = self.index_dir / "faiss.index"
        self.metadata_db = self.index_dir / "metadata.db"
        self.embedding_dim = embedding_dim
        self.index = None
        self._init_metadata_db()
    
    def _init_metadata_db(self):
        """Initialize SQLite metadata store."""
        with sqlite3.connect(self.metadata_db) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS chunks (
                    faiss_id INTEGER PRIMARY KEY,
                    chunk_id TEXT UNIQUE NOT NULL,
                    file_name TEXT NOT NULL,
                    page_or_slide INTEGER,
                    chunk_text TEXT NOT NULL,
                    metadata JSON,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("CREATE INDEX IF NOT EXISTS idx_chunk_id ON chunks(chunk_id)")
            conn.commit()
    
    def create_index(self, embeddings: np.ndarray, metadatas: List[Dict], chunk_texts: List[str]):
        """
        Create FAISS index from embeddings and save metadata.
        
        Args:
            embeddings: (N, dim) array of embedding vectors
            metadatas: list of metadata dicts with keys: chunk_id, file_name, page_or_slide
            chunk_texts: list of chunk text strings
        """
        try:
            import faiss
        except ImportError:
            raise ImportError("faiss-cpu not installed. Install with: pip install faiss-cpu")
        
        if len(embeddings) == 0:
            logger.warning("No embeddings provided")
            return
        
        # Create index
        embeddings = embeddings.astype(np.float32)
        index = faiss.IndexFlatL2(embeddings.shape[1])
        index.add(embeddings)
        
        # Save index
        faiss.write_index(index, str(self.index_path))
        logger.info(f"FAISS index saved to {self.index_path}")
        
        # Save metadata to SQLite
        with sqlite3.connect(self.metadata_db) as conn:
            for faiss_id, (meta, text) in enumerate(zip(metadatas, chunk_texts)):
                conn.execute("""
                    INSERT OR REPLACE INTO chunks (faiss_id, chunk_id, file_name, page_or_slide, chunk_text, metadata)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    faiss_id,
                    meta.get("chunk_id", f"c_{faiss_id}"),
                    meta.get("file_name", "unknown"),
                    meta.get("page_or_slide"),
                    text,
                    json.dumps(meta)
                ))
            conn.commit()
        
        logger.info(f"Metadata for {len(metadatas)} chunks saved to {self.metadata_db}")
        self.index = index
    
    def load_index(self):
        """Load FAISS index from disk."""
        try:
            import faiss
        except ImportError:
            raise ImportError("faiss-cpu not installed")
        
        if not self.index_path.exists():
            logger.warning(f"Index not found at {self.index_path}")
            return False
        
        self.index = faiss.read_index(str(self.index_path))
        logger.info(f"Loaded FAISS index from {self.index_path}")
        return True
    
    def search(self, query_vector: np.ndarray, top_k: int = 5) -> List[Tuple[Dict, float, str]]:
        """
        Search index with query vector.
        
        Args:
            query_vector: (1, dim) embedding vector
            top_k: number of results to return
        
        Returns:
            list of (metadata_dict, score, chunk_text) tuples
            Note: score is L2 distance (lower = better); converts to similarity [0, 1]
        """
        if self.index is None:
            logger.warning("Index not loaded")
            return []
        
        query_vector = query_vector.astype(np.float32).reshape(1, -1)
        distances, indices = self.index.search(query_vector, top_k)
        
        results = []
        with sqlite3.connect(self.metadata_db) as conn:
            conn.row_factory = sqlite3.Row
            for dist, idx in zip(distances[0], indices[0]):
                if idx == -1:  # Invalid result
                    continue
                
                row = conn.execute(
                    "SELECT * FROM chunks WHERE faiss_id = ?",
                    (int(idx),)
                ).fetchone()
                
                if row:
                    metadata = json.loads(row["metadata"])
                    # Convert L2 distance to similarity score [0, 1]
                    # L2 distance ranges from 0 to infinity; map to [1, 0] (1 = exact match, 0 = far)
                    similarity = 1.0 / (1.0 + float(dist))
                    results.append((metadata, similarity, row["chunk_text"]))
        
        return results
    
    def keyword_search(self, keywords: List[str], top_k: int = 5) -> List[Tuple[Dict, float, str]]:
        """
        SQLite keyword search (LIKE).  Used as fallback alongside vector search.

        Args:
            keywords: list of strings to match (OR logic)
            top_k: max results

        Returns:
            list of (metadata_dict, score, chunk_text) — score fixed at 0.45 (keyword hit)
        """
        if not keywords:
            return []
        conditions = " OR ".join(["chunk_text LIKE ?" for _ in keywords])
        params = [f"%{kw}%" for kw in keywords] + [top_k]
        results = []
        with sqlite3.connect(self.metadata_db) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                f"SELECT * FROM chunks WHERE ({conditions}) LIMIT ?", params
            ).fetchall()
            for row in rows:
                metadata = json.loads(row["metadata"])
                results.append((metadata, 0.45, row["chunk_text"]))
        return results

    def get_stats(self) -> Dict:
        """Get index statistics."""
        if self.index is None:
            return {"loaded": False}
        
        with sqlite3.connect(self.metadata_db) as conn:
            count = conn.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
            files = conn.execute("SELECT COUNT(DISTINCT file_name) FROM chunks").fetchone()[0]
        
        return {
            "loaded": True,
            "total_chunks": count,
            "unique_files": files,
            "index_dim": self.index.d if hasattr(self.index, 'd') else None
        }