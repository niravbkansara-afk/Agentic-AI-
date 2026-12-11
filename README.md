# Day 8 – A small multi-agent system (LangGraph)

A team of **4 specialised agents** answers research questions about my Agentic AI training notes and my own Day 5 results:

**Researcher → Analyst → Writer → Reviewer**, with a review loop (FAIL sends the draft back to the Writer) and hard limits so it always stops.

![Architecture](docs/architecture.png)

| Agent | One job | Tool | Output contract |
|---|---|---|---|
| 🔎 Researcher | find facts + sources | RAG search (my notes) | 5 facts, each with a source |
| 🧮 Analyst | find patterns, never invent facts | calculator | JSON: trends, risks, opportunities |
| ✍️ Writer | explain clearly for a beginner | none | ~200-word summary |
| ✅ Reviewer | check claims against the facts | none | PASS, or FAIL with reasons |

Full responsibilities: [docs/AGENTS.md](docs/AGENTS.md) · Design, communication and limits: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

## Rubric mapping

| Rubric | Where |
|---|---|
| **Agent design (3):** clear roles, tools, output contracts | `agents.py` (one prompt per role), `tools.py`, `contracts.py` (pydantic), `docs/AGENTS.md` |
| **Communication (3):** work passes cleanly, no lost context | one shared state (case file); contracts are checked before each handoff; the HANDOFFS list; the full case file saved in `runs/` |
| **Orchestration (4):** coordinated reliably, with limits | `team.py` (LangGraph): named decisions, max 3 drafts, a 20-LLM-call budget, 2 tries per agent, retries, escalation |

## Setup (Windows)

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env                  (add your Groq + Gemini keys)
copy ..\path\to\day5\docs\COMPARISON.md data\day5_comparison.md
python ingest.py
```

## Run

```
python run.py                                            (default: "Is hybrid search worth using instead of basic vector search?")
python run.py "How does chunk size affect RAG quality?"
python run.py --fail draft "..."    (draft 1 too short on purpose → Reviewer FAIL → rewrite)
python run.py --fail search "..."   (search tool down → retries → escalate)
python run.py --fail llm "..."      (LLM down → escalate)
python demo.py                      (4 scenarios → docs/DEMO.md)
python draw_graph.py                (diagram from the code → docs/team_graph.md)
```

Each run prints the **work log** (who did what), the **handoffs** (who passed what to whom), the status, and the final report.

## Files

| File | Job |
|---|---|
| `agents.py` | the 4 agents |
| `contracts.py` | each agent's output contract (pydantic) |
| `tools.py` | `rag_search` (Researcher) and a safe `calculator` (Analyst) |
| `team.py` | the LangGraph team: state, routers, limits, end nodes |
| `llm.py` | Groq calls + the call counter (budget) |
| `run.py`, `demo.py`, `draw_graph.py` | run, demo, diagram |
| `ingest.py`, `rag/`, `data/` | my notes + hybrid RAG (Days 4–5), reused |

## Security

API keys live only in `.env` (ignored by git). `runs/` and `vector_db/` are also ignored.
