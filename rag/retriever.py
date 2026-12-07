"""
STAGE 5 — Retrieval.

1. Turn the question into numbers (the same embedding model as the chunks).
2. Ask the vector database for the TOP_K closest chunks.
3. Drop any chunk whose score is below MIN_SCORE (too unrelated to help).
"""

from dataclasses import dataclass

from rag.chunker import Chunk
from rag.embedder import embed_query
from rag.vector_store import VectorStore


@dataclass
class RetrievedChunk:
    number: int     # [1], [2], ... used for citations
    chunk: Chunk
    score: float    # cosine similarity, higher = more relevant


def retrieve(store: VectorStore, question: str, top_k: int, min_score: float) -> list[RetrievedChunk]:
    query_vector = embed_query(question)
    results = store.search(query_vector, top_k)
    kept = [(chunk, score) for chunk, score in results if score >= min_score]
    return [RetrievedChunk(i + 1, chunk, score) for i, (chunk, score) in enumerate(kept)]
