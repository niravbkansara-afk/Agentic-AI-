"""
STAGE 4 — Vector database.

Stores every chunk together with its embedding (its numbers), saves
them to vector_db/index.json, and can search them.

Searching = comparing the question's numbers with every chunk's numbers
using cosine similarity:
    1.0  -> same meaning
    0.0  -> unrelated
The chunks with the highest scores are the most relevant.

This is a small, simple vector database written with numpy, so every
step is visible. Bigger projects use ready-made ones (Chroma, FAISS,
Pinecone), which work the same way but scale to millions of chunks.
"""

import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

import numpy as np

from app.rag.chunker import Chunk


class VectorStore:
    def __init__(self, embedding_model: str = "", dim: int = 0):
        self.embedding_model = embedding_model
        self.chunks: list[Chunk] = []
        self.vectors = np.zeros((0, dim), dtype=np.float32)

    def __len__(self) -> int:
        return len(self.chunks)

    def add(self, chunks: list[Chunk], vectors: np.ndarray) -> None:
        if len(chunks) != len(vectors):
            raise ValueError("Number of chunks and vectors must match")
        self.chunks.extend(chunks)
        self.vectors = vectors if len(self.vectors) == 0 else np.vstack([self.vectors, vectors])

    def search(self, query_vector: np.ndarray, top_k: int) -> list[tuple[Chunk, float]]:
        if not self.chunks:
            return []
        scores = self.vectors @ query_vector            # cosine similarity (vectors are normalised)
        best = np.argsort(scores)[::-1][:top_k]         # highest scores first
        return [(self.chunks[i], float(scores[i])) for i in best]

    def sources(self) -> list[str]:
        return sorted({c.source for c in self.chunks})

    def save(self, path: Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "embedding_model": self.embedding_model,
            "dim": int(self.vectors.shape[1]) if len(self.vectors) else 0,
            "created": datetime.now().isoformat(timespec="seconds"),
            "chunks": [asdict(c) for c in self.chunks],
            "vectors": [[round(float(x), 6) for x in v] for v in self.vectors],
        }
        path.write_text(json.dumps(data), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "VectorStore":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        store = cls(data["embedding_model"], data["dim"])
        store.add([Chunk(**c) for c in data["chunks"]], np.array(data["vectors"], dtype=np.float32))
        return store
