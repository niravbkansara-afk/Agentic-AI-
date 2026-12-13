# Day 9 – Making my RAG study assistant production-ready

I took my **Day 5 RAG app** (hybrid search over my training notes, Gemini embeddings + Groq) and added the **four production pillars**:

| Pillar | What I added | Where |
|---|---|---|
| 🧠 **Memory** | bounded short-term window (last 3 Q&A pairs) + an LLM **summary** of older turns (≤ 800 chars) + **long-term** save per session; follow-ups like "what constant does *it* use?" are rewritten into standalone questions | `memory.py`, `assistant.py` |
| 📏 **Evaluation** | 3 test sets (20 Q&A, 3 memory conversations, 8 security attacks + a rate-limit check), automatic scoring, **results saved** | `evaluate.py`, `tests/`, `eval/`, `docs/EVALUATION.md` |
| 🔭 **Observability** | every call traced in **LangSmith** (latency, tokens, errors, nested trace tree) + a local JSON log + a Monitoring tab | `observability.py`, `logs/calls.jsonl`, `app.py` |
| 🛡️ **Security** | direct + indirect **prompt-injection** guards, canary, **secret redaction**, keys only in `.env`, **limits** (rate, length, top-k, tokens, timeout) | `security.py`, `rag/config.py` |

Details and design decisions: [docs/PRODUCTION.md](docs/PRODUCTION.md) · Latest scores: [docs/EVALUATION.md](docs/EVALUATION.md)

## One question, step by step

```
question → rate limit → input guard → condense (memory) → hybrid search → drop poisoned chunks
         → answer with citations → output guard → remember → log + LangSmith trace
```

## Setup (Windows)

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env        (add Groq, Gemini and LangSmith keys)
python ingest.py
```

LangSmith: free account at https://smith.langchain.com → Settings → API Keys → create a key → paste it into `.env` as `LANGSMITH_API_KEY`.

## Run

```
streamlit run app.py          web app: Chat + Monitoring tabs, memory panel
python chat.py                terminal chat (/memory shows what it remembers)
python evaluate.py            full evaluation (about 6-8 minutes) → eval/results_*.json + docs/EVALUATION.md
python evaluate.py --quick    smaller run (about 2 minutes)
```

## Files

| File | Job |
|---|---|
| `assistant.py` | one turn = the 9 steps above |
| `memory.py` | bounded window + summary + save/load |
| `security.py` | injection patterns, redaction, canary, rate limiter, limits |
| `observability.py` | traced Groq calls (LangSmith) + `logs/calls.jsonl` |
| `evaluate.py` | test sets → scores → saved results |
| `app.py`, `chat.py` | web app and terminal chat |
| `rag/`, `data/`, `ingest.py` | my Day 5 hybrid RAG (reused) |
| `data/zz_security_test_note.md` | a **planted** prompt injection, used to test the indirect-injection guard |

## Security notes

Keys live only in `.env` (git-ignored). `logs/`, `memory_store/` and `vector_db/` are also git-ignored. Anything that looks like an API key is masked before it reaches the LLM, the logs or LangSmith.
