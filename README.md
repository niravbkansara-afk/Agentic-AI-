# Day 7 – Multi-step Agent Workflow (LangGraph)

A study assistant that answers questions about my Agentic AI training notes **in clear steps**, makes **named decisions** between them, and **never crashes**: failures are retried, replaced by a fallback, or escalated to a human.

Built with **LangGraph** on top of my Day 5 hybrid RAG (Gemini embeddings + BM25 + RRF) and Groq.

![Workflow diagram](docs/workflow_diagram.png)

## What it does (in one line per step)

1. **classify** – is this small talk or a study question?
2. **search** – hybrid search over my notes (retries 3 times if it errors)
3. **grade** – do the passages really contain the answer?
4. **rewrite_query** – if not, rewrite the question into better keywords and search again (once)
5. **generate** – write the answer with citations [1], [2]
6. **check_answer** – are the citations real? If not, regenerate once
7. Ends at one of 4 places: **finish** (answer + sources), **not_covered**, **small_talk**, or **escalate** (ticket saved for a human)

Full design (state, 5 decisions, error table): [docs/WORKFLOW.md](docs/WORKFLOW.md)

## Rubric mapping

| Rubric | Where |
|---|---|
| Clear nodes, named decisions, every path ends | `docs/WORKFLOW.md`, decisions D1–D5, 4 end nodes → END |
| Code matches the diagram | `python draw_graph.py` draws the graph from the compiled code → `docs/workflow_graph.md` |
| Runs end to end | `python run.py "..."` and `python demo.py` |
| Failures caught and routed | retry (search, generate), fallback (classify, grade, rewrite), escalate (ticket in `escalations/`). Proved with `--fail search` / `--fail llm` |
| Demo | `python demo.py` → `docs/DEMO.md` (6 scenarios covering every path) |

## Setup (Windows)

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env        (then put your Groq + Gemini keys in .env)
python ingest.py              (builds the search index from data/)
```

## Run

```
python run.py "What constant does RRF use, and why?"
python run.py                                  (chat mode)
python run.py --fail search "What is HNSW?"    (simulated search outage -> escalate)
python run.py --fail llm "What is top-k?"      (simulated LLM outage -> fallbacks -> escalate)
python demo.py                                 (all 6 scenarios, saves docs/DEMO.md)
python draw_graph.py                           (diagram from the code)
```

Every run prints the **path** it took, for example:

```
Path:
   1. classify → study (LLM)
   2. search #1 → 4 passages for 'What constant does RRF use, and why?'
   3. grade → relevant: ...
   4. generate #1 → answer written
   5. check_answer → passed
   6. finish → answered with sources
Status: ANSWERED
```

## Files

| File | Job |
|---|---|
| `workflow.py` | **the workflow**: State, 10 nodes, 5 router functions, `build_graph()` |
| `llm.py` | Groq helpers; every failure becomes `LLMError` so nodes can catch it |
| `faults.py` | switches for simulated failures (`--fail`) |
| `run.py` | ask a question, print the path |
| `demo.py` | 6 scenarios → `docs/DEMO.md` |
| `draw_graph.py` | Mermaid diagram generated from the code |
| `ingest.py`, `rag/`, `data/` | Day 5 hybrid RAG, reused |

## Security

API keys live only in `.env` (ignored by git). `.env.example` has placeholders.
