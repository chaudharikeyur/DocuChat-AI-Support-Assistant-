"""Gemini API client with SDK support, stdlib REST fallback, and offline mode."""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from typing import Any

from django.conf import settings

logger = logging.getLogger(__name__)

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"


def is_gemini_configured() -> bool:
    """Return True when a non-empty GEMINI_API_KEY is configured."""
    return bool(getattr(settings, "GEMINI_API_KEY", "").strip())


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Generate embeddings for a list of strings using Gemini, or empty lists offline."""
    if not texts or not is_gemini_configured():
        return [[] for _ in texts]

    api_key = settings.GEMINI_API_KEY
    model = settings.GEMINI_EMBED_MODEL

    try:
        return _embed_with_sdk(texts, api_key, model)
    except ImportError:
        return _embed_with_rest(texts, api_key, model)
    except Exception as exc:
        logger.warning("Gemini embedding failed, falling back to keyword retrieval: %s", exc)
        return [[] for _ in texts]


def _embed_with_sdk(texts: list[str], api_key: str, model: str) -> list[list[float]]:
    from google import genai  # type: ignore

    client = genai.Client(api_key=api_key)
    vectors: list[list[float]] = []
    for text in texts:
        response = client.models.embed_content(model=model, contents=text)
        values = response.embeddings[0].values if response.embeddings else []
        vectors.append(list(values))
    return vectors


def _embed_with_rest(texts: list[str], api_key: str, model: str) -> list[list[float]]:
    vectors: list[list[float]] = []
    url = f"{GEMINI_API_BASE}/models/{model}:embedContent?key={api_key}"
    for text in texts:
        payload = {
            "model": f"models/{model}",
            "content": {"parts": [{"text": text}]},
        }
        data = _post_json(url, payload)
        values = data.get("embedding", {}).get("values", [])
        vectors.append([float(v) for v in values])
    return vectors


def generate_support_reply(
    query: str,
    retrieved_chunks: list[dict[str, Any]],
    history: list[dict[str, str]] | None = None,
) -> tuple[str, str]:
    """Generate a grounded support reply using Gemini, or an extractive fallback offline.

    Returns `(reply_text, model_used)`.
    """
    if not retrieved_chunks:
        return (
            "I couldn't find any indexed support documents matching your question yet. "
            "Try uploading a guide or clicking **Load Sample Docs** in the Knowledge Base panel.",
            "local-no-context",
        )

    if not is_gemini_configured():
        return _offline_extractive_reply(query, retrieved_chunks), "local-extractive-fallback"

    prompt = _build_grounded_prompt(query, retrieved_chunks, history or [])
    api_key = settings.GEMINI_API_KEY
    model = settings.GEMINI_CHAT_MODEL

    try:
        text = _chat_with_sdk(prompt, api_key, model)
        if text:
            return text, model
    except ImportError:
        try:
            text = _chat_with_rest(prompt, api_key, model)
            if text:
                return text, model
        except Exception as exc:
            logger.warning("Gemini REST chat failed: %s", exc)
    except Exception as exc:
        logger.warning("Gemini SDK chat failed: %s", exc)

    return _offline_extractive_reply(query, retrieved_chunks, api_error=True), "local-extractive-fallback"


def _build_grounded_prompt(
    query: str,
    retrieved_chunks: list[dict[str, Any]],
    history: list[dict[str, str]],
) -> str:
    context_blocks = []
    for idx, item in enumerate(retrieved_chunks, start=1):
        context_blocks.append(
            f"[Source {idx}] Document: {item['document_title']} (Chunk {item['chunk_index']})\n"
            f"{item['content']}"
        )
    context_text = "\n\n---\n\n".join(context_blocks)

    history_lines = []
    for turn in history[-6:]:
        label = "User" if turn.get("role") == "user" else "Assistant"
        history_lines.append(f"{label}: {turn.get('content', '')}")
    history_text = "\n".join(history_lines) if history_lines else "None"

    return (
        "You are DocuChat, a precise and helpful AI Customer & Product Support Assistant.\n"
        "Answer the user's question using ONLY the provided knowledge-base sources below.\n"
        "Rules:\n"
        "1. Cite relevant sources inline like [Source 1], [Source 2].\n"
        "2. If the sources do not contain enough information, clearly state what is missing and do not invent policy details.\n"
        "3. Keep steps clear, actionable, and concise.\n\n"
        f"Recent Conversation:\n{history_text}\n\n"
        f"Knowledge Base Sources:\n{context_text}\n\n"
        f"User Question: {query}\n"
        "Assistant Answer:"
    )


def _chat_with_sdk(prompt: str, api_key: str, model: str) -> str:
    from google import genai  # type: ignore

    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(model=model, contents=prompt)
    return (response.text or "").strip()


def _chat_with_rest(prompt: str, api_key: str, model: str) -> str:
    url = f"{GEMINI_API_BASE}/models/{model}:generateContent?key={api_key}"
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2},
    }
    data = _post_json(url, payload)
    candidates = data.get("candidates", [])
    if not candidates:
        return ""
    parts = candidates[0].get("content", {}).get("parts", [])
    return "".join(part.get("text", "") for part in parts).strip()


def _post_json(url: str, payload: dict[str, Any]) -> dict[str, Any]:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _offline_extractive_reply(
    query: str,
    retrieved_chunks: list[dict[str, Any]],
    api_error: bool = False,
) -> str:
    notice = (
        "*Gemini API could not be reached right now — showing grounded excerpts from your local vector store.*"
        if api_error
        else "*Gemini API key is not configured yet (`GEMINI_API_KEY` in `backend/.env`) — showing top matched knowledge-base excerpts.*"
    )
    bullets = []
    for idx, chunk in enumerate(retrieved_chunks[:3], start=1):
        excerpt = chunk["content"].strip().replace("\n", " ")
        if len(excerpt) > 260:
            excerpt = excerpt[:257] + "..."
        bullets.append(
            f"- **[Source {idx}] {chunk['document_title']}** (relevance {chunk['score']:.0%}): {excerpt}"
        )
    return f"{notice}\n\nRelevant documentation for **\"{query}\"**:\n" + "\n".join(bullets)
