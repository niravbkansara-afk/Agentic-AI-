"""
STAGE 5 — Retrieval, in two versions so we can compare them fairly.

  mode="basic"  (Day 4, BEFORE)
      vector search only -> top K chunks above MIN_SCORE

  mode="hybrid" (Day 5, AFTER)
      vector search  -> ranked list 1  (meaning)
      BM25 search    -> ranked list 2  (exact words)
      RRF fusion     -> one list: score = sum of 1 / (60 + rank) over both lists
      -> top K chunks
"""

from dataclasses import dataclass

import numpy as np

from app.rag.bm25 import BM25Index
from app.rag.chunker import Chunk
from app.rag.embedder import embed_query
from app.rag.vector_store import VectorStore

RRF_K = 60          # the standard constant from the RRF formula
CANDIDATES = 10     # how many results each search contributes before fusion


@dataclass
class RetrievedChunk:
    number: int                       # [1], [2], ... used for citations
    chunk: Chunk
    score: float                      # what the list was sorted by (cosine for basic, RRF for hybrid)
    vector_score: float | None = None # cosine similarity, if vector search found it
    vector_rank: int | None = None    # position in the vector list (1 = best)
    keyword_rank: int | None = None   # position in the BM25 list (1 = best)


def retrieve(store: VectorStore, question: str, top_k: int, min_score: float, mode: str = "basic",
             bm25: BM25Index | None = None, query_vector: np.ndarray | None = None) -> list[RetrievedChunk]:
    qv = embed_query(question) if query_vector is None else query_vector

    if mode == "basic":
        results = [(c, s) for c, s in store.search(qv, top_k) if s >= min_score]
        return [RetrievedChunk(i + 1, c, s, vector_score=s, vector_rank=i + 1) for i, (c, s) in enumerate(results)]

    if mode != "hybrid":
        raise ValueError(f"Unknown retrieval mode: {mode}")
    if bm25 is None:
        bm25 = BM25Index(store.chunks)

    # list 1: vector search (meaning). Same MIN_SCORE filter as basic, to keep the comparison fair.
    vector_list = [(c, s) for c, s in store.search(qv, CANDIDATES) if s >= min_score]
    # list 2: BM25 search (exact words)
    keyword_list = [(store.chunks[i], s) for i, s in bm25.search(question, CANDIDATES)]

    # RRF: each list adds 1 / (60 + rank) for every chunk it found
    fused: dict[str, dict] = {}
    for rank, (c, s) in enumerate(vector_list, 1):
        entry = fused.setdefault(c.id, {"chunk": c, "rrf": 0.0})
        entry["rrf"] += 1 / (RRF_K + rank)
        entry["vector_rank"], entry["vector_score"] = rank, s
    for rank, (c, s) in enumerate(keyword_list, 1):
        entry = fused.setdefault(c.id, {"chunk": c, "rrf": 0.0})
        entry["rrf"] += 1 / (RRF_K + rank)
        entry["keyword_rank"] = rank

    best = sorted(fused.values(), key=lambda e: e["rrf"], reverse=True)[:top_k]
    return [RetrievedChunk(i + 1, e["chunk"], e["rrf"], e.get("vector_score"), e.get("vector_rank"),
                           e.get("keyword_rank")) for i, e in enumerate(best)]
