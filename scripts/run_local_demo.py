# scripts/run_local_demo.py
"""
Local demo script: ingest sample data and test RAG queries.
"""

import logging
import sys
from pathlib import Path
from datetime import datetime

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

sys.path.insert(0, str(Path(__file__).parent.parent))

from rag.ingest import DocumentIngester, chunk_text
from rag.embeddings import get_embedding_provider
from rag.indexer import FAISSIndexer
from rag.retriever import Retriever
from rag.llm import get_llm_provider
from rag.prompt import compose_rag_prompt, compose_confidence_disclaimer
from rag.confidence import compute_confidence, is_low_confidence


def create_sample_documents():
    """Create sample documents for demo."""
    data_dir = Path("./data")
    data_dir.mkdir(exist_ok=True)
    
    # Create a sample text file (we'll treat it as plain text)
    sample_text = """
    MACHINE LEARNING FUNDAMENTALS
    
    Chapter 1: Introduction to Machine Learning
    
    Machine learning is a subset of artificial intelligence that enables systems to learn from data.
    There are three main types of machine learning:
    
    1. Supervised Learning: Learning from labeled data
       - The model learns from input-output pairs
       - Common applications: classification, regression
       - Examples: image recognition, price prediction
    
    2. Unsupervised Learning: Learning from unlabeled data
       - The model finds hidden patterns
       - Common applications: clustering, dimensionality reduction
       - Examples: customer segmentation, recommendation systems
    
    3. Reinforcement Learning: Learning through interaction
       - The model learns by taking actions and receiving rewards
       - Common applications: game playing, robotics
       - Examples: AlphaGo, autonomous vehicles
    
    Chapter 2: Key Algorithms
    
    Linear Regression:
    - Used for predicting continuous values
    - Assumes linear relationship between features and target
    - Formula: y = mx + b
    
    Decision Trees:
    - Hierarchical models that split data recursively
    - Easy to interpret and visualize
    - Prone to overfitting without proper pruning
    
    Neural Networks:
    - Inspired by biological neurons
    - Multiple layers of interconnected nodes
    - Capable of learning complex patterns
    
    Support Vector Machines (SVM):
    - Finds optimal hyperplane to separate classes
    - Effective in high-dimensional spaces
    - Good for binary and multiclass classification
    
    Chapter 3: Data Preprocessing
    
    Data preprocessing is critical for machine learning success:
    
    1. Data Cleaning: Remove duplicates, handle missing values
    2. Feature Scaling: Normalize or standardize features
    3. Feature Engineering: Create new meaningful features
    4. Data Splitting: Divide into train, validation, and test sets
    5. Data Augmentation: Generate additional training samples
    
    Best practices:
    - Always keep test set separate
    - Use cross-validation for robust evaluation
    - Handle class imbalance appropriately
    - Document data preprocessing steps
    
    Chapter 4: Model Evaluation
    
    Accuracy Metrics:
    - Accuracy: (TP + TN) / (TP + TN + FP + FN)
    - Precision: TP / (TP + FP) - how many predicted positives are correct
    - Recall: TP / (TP + FN) - how many actual positives are found
    - F1 Score: Harmonic mean of precision and recall
    
    For regression problems:
    - Mean Squared Error (MSE)
    - Root Mean Squared Error (RMSE)
    - Mean Absolute Error (MAE)
    - R-squared coefficient
    
    Cross-validation strategies:
    - K-fold cross-validation
    - Stratified cross-validation
    - Time series cross-validation
    
    Chapter 5: Common Challenges
    
    Overfitting:
    - Model learns training data too well, poor generalization
    - Solutions: regularization, early stopping, more data
    
    Underfitting:
    - Model is too simple to capture data patterns
    - Solutions: more complex model, better features, more training
    
    Imbalanced Data:
    - One class dominates the dataset
    - Solutions: oversampling, undersampling, weighted loss functions
    
    Feature Selection:
    - Too many features can hurt performance
    - Solutions: correlation analysis, feature importance, domain knowledge
    """
    
    # Save as text file (we'll convert this conceptually to PDF-like content)
    sample_file = data_dir / "ML_Fundamentals.txt"
    with open(sample_file, "w") as f:
        f.write(sample_text)
    
    logger.info(f"Created sample document: {sample_file}")
    return str(sample_file)


def demo_ingest_and_query():
    """Run full demo: ingest data and test queries."""
    
    logger.info("=" * 60)
    logger.info("LOCAL RAG CHATBOT DEMO")
    logger.info("=" * 60)
    
    # Create sample data
    sample_file = create_sample_documents()
    
    # Configuration
    data_dir = "./data"
    index_dir = "./index"
    embedding_backend = "local"
    embedding_model = "all-MiniLM-L6-v2"
    llm_backend = "huggingface"
    llm_model = "HuggingFaceTB/SmolLM2-135M-Instruct"  # Smaller, faster model
    
    try:
        # Step 1: Ingest and chunk
        logger.info("\n1️⃣  INGESTION PHASE")
        logger.info("-" * 60)
        
        ingester = DocumentIngester(chunk_size=800, chunk_overlap=120)
        
        # For demo, create chunks directly from the sample text
        import json
        with open(sample_file) as f:
            text = f.read()
        
        chunks = chunk_text(
            text,
            chunk_size=800,
            chunk_overlap=120,
            metadata={
                "file_name": "ML_Fundamentals.txt",
                "page": 1,
                "file_type": "text"
            }
        )
        
        for i, chunk in enumerate(chunks):
            chunk["chunk_id"] = f"chunk_{i:03d}"
        
        chunk_texts = [c["chunk_text"] for c in chunks]
        metadatas = [
            {
                "chunk_id": c["chunk_id"],
                "file_name": "ML_Fundamentals.txt",
                "page_or_slide": 1,
                **c["metadata"]
            }
            for c in chunks
        ]
        
        logger.info(f"✓ Created {len(chunks)} chunks")
        logger.info(f"  Sample chunk 0: {chunk_texts[0][:100]}...")
        
        # Step 2: Create embeddings
        logger.info("\n2️⃣  EMBEDDING PHASE")
        logger.info("-" * 60)
        logger.info(f"Using backend: {embedding_backend}")
        logger.info(f"Model: {embedding_model}")
        
        embedding_provider = get_embedding_provider(
            backend=embedding_backend,
            model=embedding_model
        )
        
        logger.info("Embedding chunks...")
        embeddings = embedding_provider.embed(chunk_texts, batch_size=32)
        logger.info(f"✓ Created embeddings: shape {embeddings.shape}")
        
        # Step 3: Create FAISS index
        logger.info("\n3️⃣  INDEXING PHASE")
        logger.info("-" * 60)
        
        indexer = FAISSIndexer(index_dir=index_dir, embedding_dim=embeddings.shape[1])
        indexer.create_index(embeddings, metadatas, chunk_texts)
        
        stats = indexer.get_stats()
        logger.info(f"✓ Index created:")
        logger.info(f"  Total chunks: {stats['total_chunks']}")
        logger.info(f"  Index dimension: {stats['index_dim']}")
        
        # Step 4: Initialize retriever and LLM
        logger.info("\n4️⃣  SETUP RETRIEVER & LLM")
        logger.info("-" * 60)
        
        indexer.load_index()
        retriever = Retriever(indexer, embedding_provider)
        
        logger.info(f"Using LLM backend: {llm_backend}")
        logger.info(f"Model: {llm_model}")
        
        try:
            llm = get_llm_provider(backend=llm_backend, model=llm_model)
        except Exception as e:
            logger.warning(f"Could not load LLM: {e}")
            logger.info("Using mock LLM for demo instead")
            llm = None
        
        # Step 5: Test queries
        logger.info("\n5️⃣  QUERYING PHASE")
        logger.info("-" * 60)
        
        test_queries = [
            "What are the three main types of machine learning?",
            "How do neural networks work?",
            "What is overfitting and how to prevent it?",
            "Explain decision trees",
        ]
        
        for query in test_queries:
            logger.info(f"\n📝 Query: {query}")
            
            # Retrieve
            retrieved = retriever.retrieve(query, top_k=3)
            logger.info(f"   Retrieved {len(retrieved)} chunks:")
            
            for i, chunk in enumerate(retrieved, 1):
                logger.info(f"   [{i}] {chunk['file']} (score: {chunk['score']:.3f})")
                logger.info(f"       {chunk['snippet'][:80]}...")
            
            # Compute confidence
            scores = [c["score"] for c in retrieved]
            confidence = compute_confidence(scores)
            low_conf = is_low_confidence(confidence)
            
            logger.info(f"   Confidence: {confidence:.3f} {'⚠️ LOW' if low_conf else '✓ OK'}")
            
            # Generate answer if LLM available
            if llm:
                try:
                    prompt = compose_rag_prompt(query, retrieved)
                    answer = llm.generate(prompt, temperature=0.7, max_tokens=300)
                    logger.info(f"   Answer: {answer[:200]}...")
                    
                    if low_conf:
                        logger.info(f"   {compose_confidence_disclaimer(confidence)}")
                except Exception as e:
                    logger.warning(f"   Could not generate answer: {e}")
        
        logger.info("\n" + "=" * 60)
        logger.info("✅ DEMO COMPLETE")
        logger.info("=" * 60)
        logger.info("\nNext steps:")
        logger.info("1. Start the API: python -m uvicorn api.main:app --reload")
        logger.info("2. Query at: http://localhost:8000/docs")
        logger.info("3. Upload documents via POST /upload")
        logger.info("4. Query via POST /query")
        
        return 0
    
    except Exception as e:
        logger.error(f"Demo failed: {e}", exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(demo_ingest_and_query())