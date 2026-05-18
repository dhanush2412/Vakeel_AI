#!/usr/bin/env python3
"""
Download OpenNyAI Indian legal datasets from HuggingFace and append them
to the existing FAISS index used by the RAG chatbot.

Usage:
    python scripts/ingest_opennyai.py
    python scripts/ingest_opennyai.py --limit 500    # quick test with 500 entries
    python scripts/ingest_opennyai.py --datasets aalap,judgements
"""

import argparse
import json
import logging
import os
import sqlite3
import sys
from pathlib import Path

# Make the rag package importable
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

# Load .env (for HF_TOKEN)
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:
    pass

from rag.embeddings import get_embedding_provider
from rag.indexer import FAISSIndexer

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────────────────────
# Dataset configurations
# ─────────────────────────────────────────────────────────────

DATASETS = {
    "aalap": {
        "hf_name": "opennyaiorg/aalap_instruction_dataset",
        "file_name": "OpenNyAI_Aalap_Legal_QA",
        "to_text": lambda row: _format_qa(row),
    },
    "judgements": {
        "hf_name": "opennyaiorg/InJudgements_dataset",
        "file_name": "OpenNyAI_Indian_Judgements",
        "to_text": lambda row: _format_judgement(row),
    },
}


# Field name candidates for Aalap dataset (handles variations across versions)
_QUESTION_FIELDS = ["instruction", "prompt", "question", "query", "input_text", "user", "human"]
_CONTEXT_FIELDS  = ["input", "context", "background", "facts"]
_ANSWER_FIELDS   = ["output", "response", "answer", "completion", "output_text", "assistant", "gpt"]


def _first_nonempty(row: dict, candidates: list[str]) -> str:
    """Return the first non-empty value from any of the candidate field names."""
    for k in candidates:
        v = row.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return ""


def _format_qa(row: dict) -> str | None:
    """Format an Aalap Q&A pair as a chunk. Handles multiple field-name conventions."""
    question = _first_nonempty(row, _QUESTION_FIELDS)
    answer = _first_nonempty(row, _ANSWER_FIELDS)
    context = _first_nonempty(row, _CONTEXT_FIELDS)

    # Some datasets pack everything into a "messages" list (chat format)
    if not (question and answer) and isinstance(row.get("messages"), list):
        msgs = row["messages"]
        user_msg = next((m.get("content", "") for m in msgs if m.get("role") == "user"), "")
        asst_msg = next((m.get("content", "") for m in msgs if m.get("role") == "assistant"), "")
        if user_msg and asst_msg:
            question = question or user_msg.strip()
            answer = answer or asst_msg.strip()

    # Some datasets pack everything into a single "text" field
    if not (question and answer):
        text = (row.get("text") or "").strip()
        if len(text) > 50:
            return text  # use raw text as chunk

    if not question or not answer:
        return None
    parts = [f"Question: {question}"]
    if context:
        parts.append(f"Context: {context}")
    parts.append(f"Answer: {answer}")
    return "\n\n".join(parts)


def _format_judgement(row: dict) -> str | None:
    """Format a judgement entry as a chunk."""
    text = row.get("text") or row.get("judgement") or row.get("content") or ""
    text = text.strip()
    if len(text) < 50:
        return None
    # Truncate giant judgements to first ~3000 chars per chunk
    if len(text) > 3000:
        text = text[:3000] + "…"
    case = row.get("case_name") or row.get("title") or "Indian Court Judgement"
    court = row.get("court") or "Indian Court"
    date = row.get("date") or row.get("year") or ""
    header = f"[{court} · {case} · {date}]".strip()
    return f"{header}\n\n{text}"


# ─────────────────────────────────────────────────────────────
# Pipeline
# ─────────────────────────────────────────────────────────────

def authenticate_hf():
    """Login to HuggingFace if HF_TOKEN is in environment."""
    token = os.getenv("HF_TOKEN")
    if not token:
        logger.warning("HF_TOKEN not set in .env — gated datasets (like aalap) will fail.")
        return
    try:
        from huggingface_hub import login
        login(token, add_to_git_credential=False)
        logger.info("Authenticated with HuggingFace.")
    except Exception as e:
        logger.error(f"HF login failed: {e}")


def load_dataset_chunks(ds_key: str, limit: int | None) -> list[dict]:
    """Download a HuggingFace dataset and convert each row to a chunk."""
    try:
        from datasets import load_dataset
    except ImportError:
        raise SystemExit("datasets not installed. Run: pip install datasets")

    cfg = DATASETS[ds_key]
    logger.info(f"Downloading {cfg['hf_name']}...")
    ds = load_dataset(cfg["hf_name"])

    # Pick the largest split (usually 'train')
    split_name = max(ds.keys(), key=lambda k: len(ds[k]))
    rows = ds[split_name]
    if limit:
        rows = rows.select(range(min(limit, len(rows))))
    logger.info(f"Processing {len(rows)} rows from split '{split_name}'")
    logger.info(f"Column names in dataset: {list(rows.column_names)}")
    if len(rows) > 0:
        sample = rows[0]
        sample_preview = {k: (str(v)[:120] + "..." if isinstance(v, str) and len(str(v)) > 120 else v) for k, v in sample.items()}
        logger.info(f"First row preview: {sample_preview}")

    chunks = []
    skipped = 0
    for i, row in enumerate(rows):
        text = cfg["to_text"](row)
        if text is None:
            skipped += 1
            continue
        chunks.append({
            "chunk_id": f"{cfg['file_name']}:row_{i:06d}",
            "chunk_text": text,
            "metadata": {
                "chunk_id": f"{cfg['file_name']}:row_{i:06d}",
                "file_name": cfg["file_name"],
                "page_or_slide": i + 1,
                "source": cfg["hf_name"],
                "ingested_via": "opennyai_script",
            },
        })

    logger.info(f"Built {len(chunks)} chunks ({skipped} skipped as empty)")
    return chunks


def load_existing_chunks(index_dir: Path) -> list[dict]:
    """Read existing chunks out of the SQLite metadata store."""
    db = index_dir / "metadata.db"
    if not db.exists():
        return []
    chunks = []
    with sqlite3.connect(db) as conn:
        conn.row_factory = sqlite3.Row
        for row in conn.execute("SELECT chunk_id, file_name, page_or_slide, chunk_text, metadata FROM chunks"):
            meta = json.loads(row["metadata"]) if row["metadata"] else {}
            chunks.append({
                "chunk_id": row["chunk_id"],
                "chunk_text": row["chunk_text"],
                "metadata": meta or {
                    "chunk_id": row["chunk_id"],
                    "file_name": row["file_name"],
                    "page_or_slide": row["page_or_slide"],
                },
            })
    logger.info(f"Loaded {len(chunks)} existing chunks from {db}")
    return chunks


def main():
    parser = argparse.ArgumentParser(description="Ingest OpenNyAI datasets into the RAG FAISS index.")
    parser.add_argument(
        "--datasets",
        default="aalap",
        help="Comma-separated dataset keys: aalap, judgements (default: aalap)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Limit rows per dataset (useful for quick tests). Default: all rows.",
    )
    parser.add_argument(
        "--index-dir",
        default="./index",
        help="FAISS index directory (default: ./index)",
    )
    parser.add_argument(
        "--embedding-model",
        default="all-MiniLM-L6-v2",
        help="sentence-transformers model name",
    )
    args = parser.parse_args()

    authenticate_hf()

    selected = [k.strip() for k in args.datasets.split(",") if k.strip()]
    unknown = set(selected) - set(DATASETS.keys())
    if unknown:
        raise SystemExit(f"Unknown dataset keys: {unknown}. Valid: {list(DATASETS.keys())}")

    # 1. Collect new chunks from each requested dataset
    new_chunks = []
    for ds_key in selected:
        new_chunks.extend(load_dataset_chunks(ds_key, args.limit))

    if not new_chunks:
        raise SystemExit("No chunks built — nothing to ingest.")

    # 2. Combine with existing chunks (so index rebuild keeps old data)
    index_dir = Path(args.index_dir)
    existing = load_existing_chunks(index_dir)

    # De-dupe by chunk_id (favour newer)
    seen_ids = {c["chunk_id"] for c in new_chunks}
    merged = new_chunks + [c for c in existing if c["chunk_id"] not in seen_ids]
    logger.info(f"Total chunks after merge: {len(merged)} (added {len(new_chunks)}, kept {len(merged) - len(new_chunks)})")

    # 3. Embed everything
    logger.info("Loading embedding provider...")
    embedder = get_embedding_provider(backend="local", model=args.embedding_model)
    texts = [c["chunk_text"] for c in merged]
    logger.info(f"Embedding {len(texts)} chunks (this may take a while on CPU)...")
    embeddings = embedder.embed(texts, batch_size=32)
    logger.info(f"Embeddings shape: {embeddings.shape}")

    # 4. Rebuild FAISS index + metadata DB
    logger.info(f"Writing FAISS index to {index_dir}/")
    indexer = FAISSIndexer(index_dir=str(index_dir), embedding_dim=embedder.dim)
    indexer.create_index(
        embeddings,
        metadatas=[c["metadata"] for c in merged],
        chunk_texts=texts,
    )

    logger.info(f"✓ DONE. Index now contains {len(merged)} chunks.")
    logger.info(f"  → Restart your server (uvicorn) to load the new index.")


if __name__ == "__main__":
    main()
