"""Text extraction and overlapping chunking utilities for uploaded documents."""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Iterable


SUPPORTED_TEXT_EXTENSIONS = {".txt", ".md", ".markdown", ".csv", ".json", ".log"}


def extract_text_from_upload(uploaded_file) -> tuple[str, str]:
    """Return `(extracted_text, file_type)` from a Django UploadedFile."""
    filename = getattr(uploaded_file, "name", "document.txt") or "document.txt"
    ext = Path(filename).suffix.lower()
    raw_bytes = uploaded_file.read()

    if ext == ".pdf":
        return _extract_pdf_text(raw_bytes), "pdf"

    if ext in SUPPORTED_TEXT_EXTENSIONS or ext == "":
        text = _decode_bytes(raw_bytes)
        if ext == ".json":
            try:
                parsed = json.loads(text)
                text = json.dumps(parsed, indent=2, ensure_ascii=False)
            except json.JSONDecodeError:
                pass
        return text, (ext.lstrip(".") or "txt")

    raise ValueError(
        f"Unsupported file format '{ext}'. Supported types: .txt, .md, .csv, .json, .pdf"
    )


def _decode_bytes(raw_bytes: bytes) -> str:
    for encoding in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            return raw_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw_bytes.decode("utf-8", errors="replace")


def _extract_pdf_text(raw_bytes: bytes) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise ValueError(
            "PDF extraction requires 'pypdf'. Install it with `pip install pypdf` or upload .txt/.md files."
        ) from exc

    reader = PdfReader(io.BytesIO(raw_bytes))
    pages = [page.extract_text() or "" for page in reader.pages]
    return "\n\n".join(p.strip() for p in pages if p.strip())


def chunk_text(text: str, chunk_size: int = 850, overlap: int = 150) -> list[str]:
    """Split text into overlapping character chunks while respecting paragraph/sentence breaks."""
    cleaned = "\n".join(line.rstrip() for line in text.replace("\r\n", "\n").splitlines()).strip()
    if not cleaned:
        return []

    if len(cleaned) <= chunk_size:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    text_len = len(cleaned)

    while start < text_len:
        end = min(start + chunk_size, text_len)
        if end < text_len:
            boundary = _find_split_boundary(cleaned, start, end)
            if boundary > start + chunk_size // 3:
                end = boundary

        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)

        if end >= text_len:
            break
        start = max(end - overlap, start + 1)

    return chunks


def _find_split_boundary(text: str, start: int, end: int) -> int:
    window = text[start:end]
    for sep in ("\n\n", "\n", ". ", "? ", "! ", " "):
        idx = window.rfind(sep)
        if idx != -1:
            return start + idx + len(sep)
    return end


def estimate_tokens(text: str) -> int:
    """Approximate token count for display and budgeting."""
    return max(1, len(text) // 4)
