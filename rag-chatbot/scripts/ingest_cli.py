# scripts/ingest_cli.py
"""
Command-line tool for ingesting documents and building FAISS index.
"""

import argparse
import logging
import sys
from pathlib import Path
import json
from datetime import datetime

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from rag.ingest import DocumentIngester
from rag.embeddings import get_embedding_provider
from rag.indexer import FAISSIndexer


def main():
    parser = argparse.ArgumentParser(
        description="Ingest documents and build FAISS index"
    )
    parser.add_argument(
        "--data-dir",
        default="./data",
        help="Directory containing PDF/PPTX files"
    )
    parser.add_argument(
        "--index-dir",
        default="./index",
        help="Directory to save FAISS index"
    )
    parser.add_argument(
        "--embedding-backend",
        choices=["local", "openai"],
        default="local",
        help="Embedding backend to use"
    )
    parser.add_argument(
        "--embedding-model",
        default="all-MiniLM-L6-v2",
        help="Embedding model name"
    )
    parser.add_argument(
        "--chunk-size",
        type=int,
        default=800,
        help="Chunk size in characters"
    )
    parser.add_argument(
        "--chunk-overlap",
        type=int,
        default=120,
        help="Chunk overlap in characters"
    )
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="Rebuild index from scratch"
    )
    
    args = parser.parse_args()
    
    data_dir = Path(args.data_dir)
    index_dir = Path(args.index_dir)
    
    if not data_dir.exists():
        logger.error(f"Data directory not found: {data_dir}")
        return 1
    
    logger.info(f"Starting ingestion from {data_dir}")
    logger.info(f"Index will be saved to {index_dir}")
    
    try:
        # Ingest all documents
        ingester = DocumentIngester(
            chunk_size=args.chunk_size,
            chunk_overlap=args.chunk_overlap
        )
        ingest_result = ingester.ingest_all(str(data_dir), str(index_dir))
        
        logger.info(f"Ingestion complete: {ingest_result['doc_count']} files, {ingest_result['chunk_count']} chunks")
        
        if ingest_result['chunk_count'] == 0:
            logger.warning("No chunks created. Check if data files exist and are valid.")
            return 1
        
        # Extract texts and metadata
        all_chunks = ingest_result['chunks']
        chunk_texts = [chunk['chunk_text'] for chunk in all_chunks]
        metadatas = [
            {
                'chunk_id': chunk['chunk_id'],
                'file_name': chunk['metadata'].get('file_name', 'unknown'),
                'page_or_slide': chunk['metadata'].get('page') or chunk['metadata'].get('slide'),
                **chunk['metadata']
            }
            for chunk in all_chunks
        ]
        
        # Initialize embedding provider
        logger.info(f"Initializing embedding provider: {args.embedding_backend}")
        embedding_provider = get_embedding_provider(
            backend=args.embedding_backend,
            model=args.embedding_model
        )
        
        # Embed chunks
        logger.info(f"Embedding {len(chunk_texts)} chunks...")
        embeddings = embedding_provider.embed(chunk_texts)
        logger.info(f"Embedding complete. Shape: {embeddings.shape}")
        
        # Create FAISS index
        logger.info("Building FAISS index...")
        indexer = FAISSIndexer(
            index_dir=str(index_dir),
            embedding_dim=embedding_provider.dim
        )
        indexer.create_index(embeddings, metadatas, chunk_texts)
        
        # Print statistics
        stats = indexer.get_stats()
        logger.info(f"\nIngestion Summary:")
        logger.info(f"  Total chunks: {stats['total_chunks']}")
        logger.info(f"  Unique files: {stats['unique_files']}")
        logger.info(f"  Index dimension: {stats['index_dim']}")
        logger.info(f"  Index file: {index_dir / 'faiss.index'}")
        logger.info(f"  Metadata DB: {index_dir / 'metadata.db'}")
        logger.info(f"  Manifest: {index_dir / 'chunks_manifest.json'}")
        
        logger.info("\n✅ Ingestion successful! Ready to query.")
        return 0
    
    except Exception as e:
        logger.error(f"Ingestion failed: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())