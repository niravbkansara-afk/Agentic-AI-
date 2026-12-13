"""
pipeline.py — joins the stages together.

Two flows:

  build_index()  (run once, or when documents change)
      load documents -> chunk -> embed -> save in vector DB

  ask()          (every question)
      embed question -> retrieve chunks -> LLM answer with citations
      retrieval mode "basic"  = Day 4: vector search only
      retrieval mode "hybrid" = Day 5: vector search + BM25 keyword search, fused with RRF
"""

import re
from dataclasses import dataclass, field

from rag import config
from rag.bm25 import BM25Index
from rag.chunker import chunk_document
from rag.embedder import embed_texts
from rag.generator import IDK_ANSWER, generate_answer
from rag.loader import load_documents
from rag.retriever import RetrievedChunk, retrieve
from rag.vector_store import VectorStore

log = config.log


# ---------------------------------------------------------------- indexing ---
def build_index(data_dir=config.DATA_DIR, index_path=config.INDEX_PATH) -> VectorStore:
    documents = load_documents(data_dir)
    log.info("STAGE 1 Document  | loaded %d documents: %s", len(documents), [d.source for d in documents])

    chunks = [c for d in documents for c in chunk_document(d.source, d.text, config.CHUNK_SIZE)]
    log.info("STAGE 2 Chunking  | created %d chunks (max %d characters each)", len(chunks), config.CHUNK_SIZE)

    vectors = embed_texts(
        [c.text for c in chunks],
        kind="document",
        titles=[f"{c.source} > {c.section}" for c in chunks],
    )
    log.info("STAGE 3 Embedding | %d vectors of %d numbers (model: %s)", *vectors.shape, config.EMBEDDING_MODEL)

    store = VectorStore(config.EMBEDDING_MODEL, vectors.shape[1])
    store.add(chunks, vectors)
    store.save(index_path)
    log.info("STAGE 4 Vector DB | saved to %s", index_path)
    return store


def load_bm25(store: VectorStore) -> BM25Index:
    """The keyword index is built from the same chunks, in memory (it takes milliseconds)."""
    return BM25Index(store.chunks)


def load_index(index_path=config.INDEX_PATH) -> VectorStore:
    store = VectorStore.load(index_path)
    if store.embedding_model != config.EMBEDDING_MODEL:
        log.warning("Index was built with %s but .env says %s. Rebuild the index!",
                    store.embedding_model, config.EMBEDDING_MODEL)
    return store


# ---------------------------------------------------------------- asking -----
@dataclass
class RAGResult:
    question: str
    answer: str
    mode: str = "basic"
    retrieved: list[RetrievedChunk] = field(default_factory=list)
    cited: list[RetrievedChunk] = field(default_factory=list)   # chunks the answer actually cites
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    error: str | None = None

    @property
    def is_idk(self) -> bool:
        return self.answer.strip().startswith("I don't know")


def ask(store: VectorStore, question: str, top_k: int = config.TOP_K,
        min_score: float = config.MIN_SCORE, mode: str = config.RETRIEVAL_MODE, bm25=None,
        query_vector=None, llm_client=None) -> RAGResult:
    """mode = "basic" (Day 4, vector only) or "hybrid" (Day 5, vector + BM25 + RRF)."""
    try:
        retrieved = retrieve(store, question, top_k, min_score, mode=mode, bm25=bm25, query_vector=query_vector)
    except Exception as e:
        return RAGResult(question, "Sorry, the search step failed.", mode=mode, error=f"{type(e).__name__}: {e}")

    log.info("STAGE 5 Retrieval | %s | %r -> %s", mode, question,
             [(r.chunk.id, round(r.score, 3)) for r in retrieved])

    # Nothing relevant found: don't even ask the LLM, just say so.
    if not retrieved:
        log.info("STAGE 6 LLM       | skipped (no chunk above MIN_SCORE=%s)", min_score)
        return RAGResult(question, IDK_ANSWER, mode=mode)

    generated = generate_answer(question, retrieved, client=llm_client)
    log.info("STAGE 6 LLM       | tokens prompt=%d completion=%d total=%d",
             generated.prompt_tokens, generated.completion_tokens, generated.total_tokens)

    cited_numbers = {int(n) for n in re.findall(r"\[(\d+)\]", generated.text)}
    cited = [r for r in retrieved if r.number in cited_numbers]

    return RAGResult(
        question=question,
        answer=generated.text,
        mode=mode,
        retrieved=retrieved,
        cited=cited,
        prompt_tokens=generated.prompt_tokens,
        completion_tokens=generated.completion_tokens,
        total_tokens=generated.total_tokens,
        error=generated.error,
    )
