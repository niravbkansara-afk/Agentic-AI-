"""
STAGE 3 — Embeddings.

An embedding turns a piece of text into a list of numbers (a "vector").
Texts with similar MEANING get similar numbers, even if they use
different words. "How long can the answer be?" lands close to a chunk
about "max_tokens", even though the words are different.

We use Google's Gemini embedding model through its REST API.
Every chunk becomes EMBEDDING_DIM (768) numbers.
"""

import time

import numpy as np
import requests

from rag import config

API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:batchEmbedContents"
BATCH_SIZE = 50  # texts per API call


class EmbeddingError(RuntimeError):
    pass


def _format_text(text: str, kind: str, title: str | None) -> str:
    """
    gemini-embedding-2 wants a small hint saying whether the text is a
    question or a document. (Older models use a 'taskType' field instead.)
    """
    if not config.EMBEDDING_MODEL.startswith("gemini-embedding-2"):
        return text
    if kind == "query":
        return f"task: search result | query: {text}"
    return f"title: {title or 'none'} | text: {text}"


def _call_api(texts: list[str], kind: str) -> list[list[float]]:
    model = config.EMBEDDING_MODEL
    requests_body = []
    for text in texts:
        item = {
            "model": f"models/{model}",
            "content": {"parts": [{"text": text}]},
            "outputDimensionality": config.EMBEDDING_DIM,
        }
        if not model.startswith("gemini-embedding-2"):
            item["taskType"] = "RETRIEVAL_QUERY" if kind == "query" else "RETRIEVAL_DOCUMENT"
        requests_body.append(item)

    for attempt in range(4):
        response = requests.post(
            API_URL.format(model=model),
            headers={"x-goog-api-key": config.GEMINI_API_KEY, "Content-Type": "application/json"},
            json={"requests": requests_body},
            timeout=60,
        )
        if response.status_code == 429 and attempt < 3:       # rate limit: wait and retry
            wait = 10 * (attempt + 1)
            config.log.warning("Gemini rate limit hit, waiting %ss...", wait)
            time.sleep(wait)
            continue
        if response.status_code != 200:
            raise EmbeddingError(f"Gemini API error {response.status_code}: {response.text[:300]}")
        return [e["values"] for e in response.json()["embeddings"]]

    raise EmbeddingError("Gemini API rate limit: too many retries")


def embed_texts(texts: list[str], kind: str = "document", titles: list[str] | None = None) -> np.ndarray:
    """Return one row of numbers per text. kind is 'document' or 'query'."""
    if not config.GEMINI_API_KEY:
        raise EmbeddingError("GEMINI_API_KEY is not set. Copy .env.example to .env and add your key.")

    titles = titles or [None] * len(texts)
    formatted = [_format_text(t, kind, title) for t, title in zip(texts, titles)]

    vectors: list[list[float]] = []
    for start in range(0, len(formatted), BATCH_SIZE):
        vectors.extend(_call_api(formatted[start:start + BATCH_SIZE], kind))

    matrix = np.array(vectors, dtype=np.float32)
    # Normalise every vector to length 1, so a simple dot product = cosine similarity
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    return matrix / np.where(norms == 0, 1, norms)


def embed_query(question: str) -> np.ndarray:
    return embed_texts([question], kind="query")[0]
