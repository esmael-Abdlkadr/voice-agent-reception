"""Text embeddings from the Gemini API, 768 numbers per text."""
from __future__ import annotations

from typing import Literal

import httpx

from app.config import settings

DIMENSIONS = 768
_BATCH_SIZE = 50
_URL = "https://generativelanguage.googleapis.com/v1beta/models"

Purpose = Literal["RETRIEVAL_DOCUMENT", "RETRIEVAL_QUERY"]


def embed(texts: list[str], purpose: Purpose) -> list[list[float]]:
    if not settings.gemini_api_key:
        raise RuntimeError("GEMINI_API_KEY is not set")
    vectors: list[list[float]] = []
    for start in range(0, len(texts), _BATCH_SIZE):
        vectors.extend(_embed_batch(texts[start : start + _BATCH_SIZE], purpose))
    return vectors


def _embed_batch(texts: list[str], purpose: Purpose) -> list[list[float]]:
    model = f"models/{settings.embedding_model}"
    response = httpx.post(
        f"{_URL}/{settings.embedding_model}:batchEmbedContents",
        headers={"x-goog-api-key": settings.gemini_api_key},
        json={
            "requests": [
                {
                    "model": model,
                    "content": {"parts": [{"text": text}]},
                    "taskType": purpose,
                    "outputDimensionality": DIMENSIONS,
                }
                for text in texts
            ]
        },
        timeout=30.0,
    )
    if response.is_error:
        raise RuntimeError(f"Embedding request failed with HTTP {response.status_code}")
    return [item["values"] for item in response.json()["embeddings"]]
