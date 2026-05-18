# rag/ingest.py
"""
PDF and PPTX ingestion with text extraction and chunking.
"""

import os
import json
from pathlib import Path
from typing import List, Dict, Tuple
from datetime import datetime
import logging

try:
    from pypdf import PdfReader
except ImportError:
    from PyPDF2 import PdfReader

from pptx import Presentation

logger = logging.getLogger(__name__)


class DocumentExtractor:
    """Extract text from PDFs and PPTX files with metadata."""
    
    @staticmethod
    def extract_pdf(file_path: str) -> List[Tuple[str, int]]:
        """
        Extract text from PDF.
        Returns: list of (text, page_number) tuples.
        """
        try:
            reader = PdfReader(file_path)
            pages = []
            for page_num, page in enumerate(reader.pages):
                text = page.extract_text()
                if text.strip():
                    pages.append((text, page_num + 1))
            logger.info(f"Extracted {len(pages)} pages from {file_path}")
            return pages
        except Exception as e:
            logger.error(f"Error extracting PDF {file_path}: {e}")
            return []
    
    @staticmethod
    def extract_pptx(file_path: str) -> List[Tuple[str, int]]:
        """
        Extract text from PPTX.
        Returns: list of (text, slide_number) tuples.
        """
        try:
            prs = Presentation(file_path)
            slides = []
            for slide_num, slide in enumerate(prs.slides):
                text_parts = []
                for shape in slide.shapes:
                    if hasattr(shape, "text") and shape.text.strip():
                        text_parts.append(shape.text)
                
                if text_parts:
                    text = "\n".join(text_parts)
                    slides.append((text, slide_num + 1))
            
            logger.info(f"Extracted {len(slides)} slides from {file_path}")
            return slides
        except Exception as e:
            logger.error(f"Error extracting PPTX {file_path}: {e}")
            return []


class RecursiveCharacterSplitter:
    """Recursive character splitter with overlap."""
    
    def __init__(self, chunk_size: int = 800, chunk_overlap: int = 120):
        """
        Args:
            chunk_size: Target chunk size in characters (~800 chars ≈ 200 tokens)
            chunk_overlap: Overlap between chunks in characters
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
    
    def split(self, text: str, separators: List[str] = None) -> List[str]:
        """
        Split text recursively on separators.
        Default order: sentence → line → word → character
        """
        if separators is None:
            separators = ["\n\n", "\n", " ", ""]
        
        return self._split_recursive(text, separators)
    
    def _split_recursive(self, text: str, separators: List[str]) -> List[str]:
        """Recursively split on separators."""
        chunks = []
        separator = separators[-1]
        
        for i, s in enumerate(separators):
            if s == "":
                break
            if s in text:
                separator = s
                break
        
        if separator:
            splits = text.split(separator)
        else:
            splits = list(text)
        
        good_splits = []
        for s in splits:
            if len(s) < self.chunk_size:
                good_splits.append(s)
            else:
                if good_splits:
                    merged = self._merge_splits(good_splits, separator)
                    chunks.extend(merged)
                    good_splits = []
                
                if separator != separators[-1]:
                    chunks.extend(
                        self._split_recursive(s, separators[separators.index(separator) + 1:])
                    )
                else:
                    chunks.append(s)
        
        if good_splits:
            merged = self._merge_splits(good_splits, separator)
            chunks.extend(merged)
        
        return [c for c in chunks if c.strip()]
    
    def _merge_splits(self, splits: List[str], separator: str) -> List[str]:
        """Merge splits with overlap."""
        separator_len = len(separator)
        chunks = []
        current = ""
        
        for s in splits:
            if len(current) + len(s) + separator_len <= self.chunk_size:
                current += separator + s if current else s
            else:
                if current:
                    chunks.append(current)
                
                # Add overlap
                overlap_start = max(0, len(current) - self.chunk_overlap)
                current = current[overlap_start:] + separator + s if overlap_start < len(current) else s
        
        if current:
            chunks.append(current)
        
        return chunks


def chunk_text(
    text: str,
    chunk_size: int = 800,
    chunk_overlap: int = 120,
    metadata: Dict = None
) -> List[Dict]:
    """
    Chunk text and attach metadata.
    Returns: list of {chunk_text, chunk_id, metadata}
    """
    splitter = RecursiveCharacterSplitter(chunk_size, chunk_overlap)
    chunks = splitter.split(text)
    
    result = []
    for i, chunk in enumerate(chunks):
        chunk_obj = {
            "chunk_id": f"c_{i:06d}",
            "chunk_text": chunk,
            "char_count": len(chunk),
            "token_estimate": len(chunk) // 4,  # Rough estimate
            "metadata": metadata or {}
        }
        result.append(chunk_obj)
    
    return result


class DocumentIngester:
    """Main ingestion pipeline."""
    
    def __init__(self, chunk_size: int = 800, chunk_overlap: int = 120):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.extractor = DocumentExtractor()
    
    def ingest_file(self, file_path: str, display_name: str = None) -> List[Dict]:
        """
        Ingest a single PDF or PPTX file.

        Args:
            file_path: actual path on disk (may be a tmp path)
            display_name: human-readable filename to use in metadata
                          (defaults to the path's basename)

        Returns: list of chunks with metadata
        """
        file_path = Path(file_path)
        file_name = display_name or file_path.name
        
        all_chunks = []
        
        if file_path.suffix.lower() == ".pdf":
            pages = self.extractor.extract_pdf(str(file_path))
            for text, page_num in pages:
                chunks = chunk_text(
                    text,
                    self.chunk_size,
                    self.chunk_overlap,
                    metadata={
                        "file_name": file_name,
                        "page": page_num,
                        "file_type": "pdf",
                        "ingested_at": datetime.now().isoformat()
                    }
                )
                # Re-assign chunk IDs with file scope
                for i, c in enumerate(chunks):
                    c["chunk_id"] = f"{file_name}:p{page_num}:c{i}"
                all_chunks.extend(chunks)
        
        elif file_path.suffix.lower() == ".pptx":
            slides = self.extractor.extract_pptx(str(file_path))
            for text, slide_num in slides:
                chunks = chunk_text(
                    text,
                    self.chunk_size,
                    self.chunk_overlap,
                    metadata={
                        "file_name": file_name,
                        "slide": slide_num,
                        "file_type": "pptx",
                        "ingested_at": datetime.now().isoformat()
                    }
                )
                for i, c in enumerate(chunks):
                    c["chunk_id"] = f"{file_name}:s{slide_num}:c{i}"
                all_chunks.extend(chunks)
        
        else:
            logger.warning(f"Unsupported file type: {file_path.suffix}")
            return []
        
        logger.info(f"Ingested {file_name}: {len(all_chunks)} chunks created")
        return all_chunks
    
    def ingest_all(self, data_dir: str, index_dir: str) -> Dict:
        """
        Ingest all PDFs and PPTX files from data_dir.
        Save manifest to index_dir.
        Returns: {doc_count, chunk_count, manifest_path}
        """
        data_path = Path(data_dir)
        index_path = Path(index_dir)
        index_path.mkdir(parents=True, exist_ok=True)
        
        all_chunks = []
        files_processed = 0
        
        for file_path in data_path.glob("**/*"):
            if file_path.suffix.lower() in [".pdf", ".pptx"]:
                chunks = self.ingest_file(str(file_path))
                all_chunks.extend(chunks)
                files_processed += 1
        
        # Save manifest
        manifest = {
            "timestamp": datetime.now().isoformat(),
            "files_processed": files_processed,
            "total_chunks": len(all_chunks),
            "chunks": all_chunks
        }
        
        manifest_path = index_path / "chunks_manifest.json"
        with open(manifest_path, "w") as f:
            json.dump(manifest, f, indent=2)
        
        logger.info(f"Ingestion complete: {files_processed} files, {len(all_chunks)} chunks")
        return {
            "doc_count": files_processed,
            "chunk_count": len(all_chunks),
            "manifest_path": str(manifest_path),
            "chunks": all_chunks
        }