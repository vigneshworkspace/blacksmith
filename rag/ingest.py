"""Ingest documents into an agent's RAG store.

Parse (pdf/docx/text) -> chunk -> embed locally with fastembed -> store each
chunk's float32 vector as bytes. fastembed is imported lazily so Phase 1 never
pays for it.
"""
from __future__ import annotations

import io
from pathlib import Path

from django.conf import settings

from .models import Chunk, Document

_embedder = None


def get_embedder():
    """Cached fastembed model (downloads ~50MB on first use)."""
    global _embedder
    if _embedder is None:
        from fastembed import TextEmbedding

        _embedder = TextEmbedding(model_name=settings.BLACKSMITH["EMBED_MODEL"])
    return _embedder


def embed_texts(texts):
    """Return a list of float32 numpy vectors for the given texts."""
    import numpy as np

    return [np.asarray(v, dtype="float32") for v in get_embedder().embed(list(texts))]


def extract_text(filename: str, data: bytes) -> str:
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        return "\n".join((p.extract_text() or "") for p in reader.pages)
    if ext == ".docx":
        import docx

        doc = docx.Document(io.BytesIO(data))
        return "\n".join(p.text for p in doc.paragraphs)
    return data.decode("utf-8", errors="ignore")


def chunk_text(text: str, size: int = 800, overlap: int = 120):
    text = text.strip()
    if not text:
        return []
    chunks, start = [], 0
    while start < len(text):
        chunks.append(text[start : start + size])
        start += size - overlap
    return chunks


def ingest_bytes(agent, filename: str, data: bytes) -> Document:
    text = extract_text(filename, data)
    pieces = chunk_text(text)
    if not pieces:
        raise ValueError(f"no extractable text in {filename}")
    vectors = embed_texts(pieces)
    doc = Document.objects.create(agent=agent, filename=filename)
    Chunk.objects.bulk_create(
        [
            Chunk(document=doc, idx=i, text=t, embedding=v.tobytes())
            for i, (t, v) in enumerate(zip(pieces, vectors))
        ]
    )
    return doc


def ingest_file(agent, uploaded_file) -> Document:
    """Ingest a Django UploadedFile (multipart upload)."""
    return ingest_bytes(agent, uploaded_file.name, uploaded_file.read())


def ingest_path(agent, path) -> Document:
    """Ingest a file from disk (CLI)."""
    path = Path(path)
    return ingest_bytes(agent, path.name, path.read_bytes())
