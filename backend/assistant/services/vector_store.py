"""Local SQLite-backed hybrid vector & keyword store for DocumentChunks."""

from __future__ import annotations

import math
import re
from typing import Any

from assistant.models import Document, DocumentChunk
from assistant.services.chunker import chunk_text, estimate_tokens
from assistant.services.gemini_client import embed_texts

TOKEN_RE = re.compile(r"[a-z0-9]+")
STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "for",
    "from", "how", "i", "in", "is", "it", "my", "of", "on", "or", "our",
    "that", "the", "this", "to", "what", "when", "where", "which", "who",
    "why", "with", "you", "your",
}


def index_document(title: str, content: str, filename: str = "", file_type: str = "txt") -> Document:
    """Create a Document, split it into chunks, embed via Gemini, and persist chunks."""
    chunks = chunk_text(content)
    embeddings = embed_texts(chunks) if chunks else []

    doc = Document.objects.create(
        title=title.strip() or filename or "Untitled Document",
        filename=filename,
        file_type=file_type,
        content=content,
        char_count=len(content),
        chunk_count=len(chunks),
    )

    chunk_objects = [
        DocumentChunk(
            document=doc,
            chunk_index=idx,
            content=text,
            embedding=embeddings[idx] if idx < len(embeddings) else [],
            token_estimate=estimate_tokens(text),
        )
        for idx, text in enumerate(chunks)
    ]
    DocumentChunk.objects.bulk_create(chunk_objects)
    return doc


def search_chunks(
    query: str,
    top_k: int = 4,
    document_ids: list[int] | None = None,
) -> list[dict[str, Any]]:
    """Return top-k relevant chunks ranked by hybrid vector cosine + keyword overlap."""
    qs = DocumentChunk.objects.select_related("document").all()
    if document_ids:
        qs = qs.filter(document_id__in=document_ids)

    chunks = list(qs)
    if not chunks:
        return []

    query_vecs = embed_texts([query])
    query_vec = query_vecs[0] if query_vecs else []
    query_tokens = _tokenize(query)

    scored: list[dict[str, Any]] = []
    for chunk in chunks:
        kw_score = _keyword_overlap(query_tokens, chunk.content, chunk.document.title)
        vec_score = (
            _cosine_similarity(query_vec, chunk.embedding)
            if query_vec and chunk.embedding
            else None
        )

        if vec_score is not None:
            combined = 0.72 * max(0.0, vec_score) + 0.28 * kw_score
        else:
            combined = kw_score

        scored.append(
            {
                "chunk_id": chunk.id,
                "document_id": chunk.document_id,
                "document_title": chunk.document.title,
                "file_type": chunk.document.file_type,
                "chunk_index": chunk.chunk_index,
                "content": chunk.content,
                "score": round(float(combined), 4),
            }
        )

    scored.sort(key=lambda item: item["score"], reverse=True)
    positive = [item for item in scored if item["score"] > 0]
    selected = positive[:top_k] if positive else scored[: min(2, top_k)]
    return selected


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def _tokenize(text: str) -> set[str]:
    return {t for t in TOKEN_RE.findall(text.lower()) if t not in STOPWORDS and len(t) > 1}


def _keyword_overlap(query_tokens: set[str], content: str, title: str) -> float:
    if not query_tokens:
        return 0.0
    doc_tokens = _tokenize(f"{title} {content}")
    if not doc_tokens:
        return 0.0
    matches = query_tokens.intersection(doc_tokens)
    coverage = len(matches) / len(query_tokens)
    density = len(matches) / math.sqrt(len(doc_tokens))
    return min(1.0, 0.75 * coverage + 0.25 * density)
