# 🎤 AI Interview Coach

**It helps freshers prepare for AI/ML job interviews:** it interviews you for a real job description, grades every answer against trusted notes, coaches you with a model answer, and remembers your weak areas for next time.

*Final project of the 10-day Agentic AI training (Nirav Kansara). It reuses and connects my Day 1–9 assignments.*

![Architecture](docs/architecture.png)

## How one answer flows

```
your answer → guard (injection, secrets, limits) → Evaluator agent (grades vs. notes)
            → Coach agent (tools: notes search + MCP weak areas) → saved via MCP
            → decision: follow-up if weak · next question · final report
```

## Every concept has a place (and a reason)

| Concept | Where it's used | Why I chose it | Day |
|---|---|---|---|
| LLM calls + prompts | every agent has a structured prompt; JSON outputs | predictable, checkable outputs | 1–2 |
| Tool calling + agent loop | the **Coach** decides itself when to search notes or check weak areas | feedback needs facts and history, not guesses | 2–3 |
| RAG (hybrid: vectors + BM25 + RRF) | job description → topics and questions; my notes → grading reference and model answers | grades and model answers are grounded in trusted material | 4–5 |
| MCP | `interview-progress` server: `save_attempt`, `get_weak_areas`, `get_history` | long-term memory becomes a reusable tool (works in Claude Desktop too); the server enforces limits | 6 |
| LangGraph workflow | `app/workflow.py`: nodes, 4 named decisions, retries and fallbacks | an interview is a known process, so it should be predictable and testable | 7 |
| Multi-agent team | **Interviewer → Evaluator → Coach**, each with one job and a pydantic output contract | one job per agent = simpler prompts, separate tests, no grader bias from coaching | 8 |
| Memory | short-term: last 4 turns + one-line summaries · long-term: progress per candidate via MCP | adapts difficulty now, targets weak areas next session | 9 |
| Evaluation | `evals/`: retrieval, grading calibration, security, interviewer, end-to-end + 12 unit tests | proves the grader is fair and the guards work | 9 |
| Observability | LangSmith traces (latency, tokens, errors per agent) + `logs/calls.jsonl` + Monitoring tab | see what each agent did and what it cost | 9 |
| Security | answer guard (score manipulation, fake system messages), secrets redaction, rate/size/budget limits, MCP input limits | the candidate's answer goes to an AI grader, so it must not be able to cheat | 9 |

## Setup (Windows, about 5 minutes)

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env          (add your Groq, Gemini and LangSmith keys)
python ingest.py                (indexes the notes and the job description)
```

## Run

```
streamlit run app/main.py              the app
python -m app.cli --user nk            terminal version (demo backup)
python -m evals.evaluate               full evaluation (about 5 minutes) → docs/EVALUATION.md
python -m unittest discover tests -v   12 fast unit tests (no internet)
python -m app.draw_graph               LangGraph draws the workflow from the code → docs/workflow_graph.md
```

Use **any real job**: in the app sidebar, open *Add a real job description*, paste it, and it is indexed on the spot.

## Project structure

```
app/
  main.py            interface (Streamlit)        cli.py      terminal version
  workflow.py        orchestration (LangGraph)    memory.py   short-term memory
  agents/            interviewer.py · evaluator.py · coach.py · contracts.py
  tools/             progress_server.py (MCP server) · progress_client.py · progress_store.py
  rag/               knowledge.py + the Day 5 hybrid RAG engine
  security.py        guardrails                   observability.py  LLM calls, tracing, logs
data/notes/          my training notes, Days 1-10 (grading reference)
data/jobs/           job descriptions (sample: AI/ML intern)
evals/               test sets, evaluate.py, results/
tests/               unit tests
docs/                architecture.png · ARCHITECTURE.md · EVALUATION.md · DEMO_SCRIPT.md · screenshots/
```

## Honest limits

- The grader is an LLM: it can be inconsistent by about ±1 point. The calibration test measures how often it lands in the right band.
- The injection guard is pattern-based. A creative attack can get past it, which is why the grader prompt treats answers as data, and the evals include a subtle attack only the LLM can catch.
- Typed answers only (no voice yet). The model answer is limited to what is in my notes.
- Free-tier rate limits: a 429 makes a step slower (automatic retry), not broken.

**Next:** voice answers (speech-to-text), a reranker for retrieval, and per-company question banks.
