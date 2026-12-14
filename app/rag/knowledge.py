"""
knowledge.py — the KNOWLEDGE layer: two searchable collections.

  notes  (data/notes/*.md)  -> my training notes: used to build MODEL ANSWERS and to GRADE answers
  jobs   (data/jobs/*.md)   -> job descriptions: used to pick TOPICS and write QUESTIONS

Each collection is hybrid search (Day 5): vectors (Gemini) + BM25 keywords, fused with RRF.
A real job description can be pasted in the app: add_job() saves it and indexes it on the spot.
"""

import json
import re

from app import config
from app.rag.bm25 import BM25Index
from app.rag.chunker import chunk_document
from app.rag.embedder import embed_texts
from app.rag.loader import load_documents
from app.rag.retriever import retrieve
from app.rag.vector_store import VectorStore

log = config.log
_cache: dict[str, tuple[VectorStore, BM25Index]] = {}


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")[:40] or "job"


def _build(docs: list[tuple[str, str]], path) -> VectorStore:
    chunks = [c for source, text in docs for c in chunk_document(source, text, config.CHUNK_SIZE)]
    vectors = embed_texts([c.text for c in chunks], kind="document",
                          titles=[f"{c.source} > {c.section}" for c in chunks])
    store = VectorStore(config.EMBEDDING_MODEL, vectors.shape[1])
    store.add(chunks, vectors)
    path.parent.mkdir(parents=True, exist_ok=True)
    store.save(path)
    _cache.pop(str(path), None)
    log.info("indexed %d chunks from %d document(s) -> %s", len(chunks), len(docs), path.name)
    return store


def _load(path) -> tuple[VectorStore, BM25Index]:
    key = str(path)
    if key not in _cache:
        if not path.exists():
            raise FileNotFoundError(f"{path.name} not found: run `python ingest.py` first")
        store = VectorStore.load(path)
        _cache[key] = (store, BM25Index(store.chunks))
    return _cache[key]


def _search(path, query: str, top_k: int) -> list[dict]:
    store, bm25 = _load(path)
    top_k = max(1, min(int(top_k), 8))                                   # tool limit
    found = retrieve(store, query, top_k, config.MIN_SCORE, mode="hybrid", bm25=bm25)
    return [{"source": r.chunk.source, "section": r.chunk.section, "text": r.chunk.text, "score": round(float(r.score), 4)}
            for r in found]


# ------------------------------------------------------------------- notes ---
def build_notes_index() -> VectorStore:
    docs = [(d.source, d.text) for d in load_documents(config.NOTES_DIR)]
    return _build(docs, config.NOTES_INDEX)


def search_notes(query: str, top_k: int = config.TOP_K) -> list[dict]:
    return _search(config.NOTES_INDEX, query, top_k)


# ------------------------------------------------------------------- jobs ---
def job_index_path(job: str):
    return config.INDEX_DIR / "jobs" / f"{job}.json"


def list_jobs() -> list[str]:
    return sorted(p.stem for p in config.JOBS_DIR.glob("*.md"))


def job_text(job: str) -> str:
    return (config.JOBS_DIR / f"{job}.md").read_text(encoding="utf-8")


def build_job_index(job: str) -> VectorStore:
    return _build([(f"{job}.md", job_text(job))], job_index_path(job))


def add_job(name: str, text: str) -> str:
    """Save a pasted job description and index it. Returns its id."""
    text = (text or "").strip()
    if len(text) < 200:
        raise ValueError("The job description is too short (paste at least a few paragraphs).")
    if len(text) > config.MAX_JD_CHARS:
        raise ValueError(f"The job description is too long (limit {config.MAX_JD_CHARS} characters).")
    job = _slug(name)
    if not text.startswith("#"):
        text = f"# {name.strip()}\n\n## Job description\n\n{text}"
    config.JOBS_DIR.mkdir(parents=True, exist_ok=True)
    (config.JOBS_DIR / f"{job}.md").write_text(text, encoding="utf-8")
    build_job_index(job)
    topics_path(job).unlink(missing_ok=True)
    return job


def search_job(job: str, query: str, top_k: int = 3) -> list[dict]:
    if not job_index_path(job).exists():
        build_job_index(job)
    return _search(job_index_path(job), query, top_k)


def topics_path(job: str):
    return config.INDEX_DIR / "jobs" / f"{job}.topics.json"


def fallback_topics(job: str, limit: int = 8) -> list[str]:
    """No LLM needed: take the bullet points of the job description."""
    bullets = re.findall(r"^\s*[-*•]\s+(.+)$", job_text(job), re.MULTILINE)
    topics = [re.split(r"[:(—–]", b)[0].strip()[:60] for b in bullets]
    return [t for t in topics if len(t) > 3][:limit] or ["the main skills in this job description"]


def save_topics(job: str, topics: list[str]) -> None:
    topics_path(job).parent.mkdir(parents=True, exist_ok=True)
    topics_path(job).write_text(json.dumps(topics, indent=2), encoding="utf-8")


def cached_topics(job: str) -> list[str] | None:
    try:
        return json.loads(topics_path(job).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
