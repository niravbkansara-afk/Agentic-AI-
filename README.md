# 🔎 Day 5: Advanced RAG, hybrid search (before vs after)

My Day 4 RAG app, improved with **hybrid search**, and a fair **before/after test** that proves whether it helped.

- **Before (basic, Day 4):** vector search only, which matches *meaning*.
- **After (hybrid, Day 5):** vector search **+ BM25 keyword search**, which matches *exact words*. The two ranked lists are fused with **Reciprocal Rank Fusion (RRF)**.

Everything else is identical between the two versions: same documents, same chunks, same embeddings, same top K, same prompt and LLM. So any difference comes from retrieval alone.

- 📊 Results: [docs/COMPARISON.md](docs/COMPARISON.md) (created by `python compare.py`)
- 📐 Architecture: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

## Why hybrid search?

| | Vector search (embeddings) | Keyword search (BM25) |
|---|---|---|
| Matches | meaning | exact words |
| Strong at | paraphrases: "very long reply" finds "max tokens" | codes, IDs, names: "429", "HNSW", "ERR-4031", "gpt-oss-20b" |
| Weak at | exact rare terms, which get blurred | synonyms and rephrasing |

Hybrid search runs both and fuses them with RRF: every chunk gets `1 / (60 + rank)` from each list that found it, and the scores are added. A chunk ranked high in **both** lists wins.

## What changed from Day 4

| File | Change |
|---|---|
| `rag/bm25.py` | **New.** BM25 keyword index, written by hand (no extra library) |
| `rag/retriever.py` | `mode="basic"` (Day 4) or `mode="hybrid"` (vector + BM25 + RRF) |
| `rag/pipeline.py` | `ask()` takes the retrieval mode |
| `app.py` | Sidebar switch: Hybrid vs Basic; shows each chunk's vector rank, keyword rank and RRF score |
| `compare.py` | **New.** Runs the same questions on both versions and writes the report |
| `tests/test_questions.json` | 20 harder questions: 11 exact-term, 6 paraphrase, 3 out of scope |
| `data/` | Added my Day 4 and Day 5 notes (5 documents, 53 chunks) |

## How the comparison is scored

Each test question has a **hint**: words found only in the chunk that holds the answer. The test finds where that chunk lands in each version's results.

| Metric | Meaning |
|---|---|
| **Hit@1** | the answer chunk was ranked **first** |
| **Hit@4** | the answer chunk was anywhere in the top 4 |
| **MRR** | mean reciprocal rank: 1/rank averaged over questions (1.00 = always first) |
| **Key fact** | the final answer contains the expected fact (a simple word check) |
| **I don't know** | out-of-scope questions are refused, not made up |

Each question is embedded **once**, and both versions use that same vector, so the comparison is fair.

## Setup (Windows)

```bash
git clone -b Day-5---Advanced-RAG https://github.com/niravbkansara-afk/Agentic-AI-.git day5-rag
cd day5-rag
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```
Put your **Groq** and **Gemini** keys in `.env`.

```bash
python ingest.py                     # build the vector database (5 documents, 53 chunks)
python compare.py --retrieval-only   # quick test: retrieval only, no LLM calls
python compare.py                    # full test: retrieval + answers → docs/COMPARISON.md
streamlit run app.py                 # try it yourself, switch Basic / Hybrid in the sidebar
```

## Security

Both API keys live only in `.env`, which is in `.gitignore`. Only `.env.example` with placeholders is in the repo.
