# Architecture

![Architecture](architecture.png)

## The six layers, and why each exists

| Layer | In this project | Why it exists |
|---|---|---|
| **Interface** | Streamlit app with 3 tabs (Interview, My progress, Monitoring) + a terminal version | the candidate needs a simple place to answer and see feedback |
| **Backend** | answer guard, rate limit (8 answers/min), size limits, secrets only in `.env`, redaction, LLM budget (80 calls per interview) | protects the grader from manipulation and the account from abuse and cost |
| **Orchestration** | LangGraph workflow + 3 agents (Interviewer, Evaluator, Coach) | an interview is a known process: fixed steps, clear decisions, testable |
| **Knowledge** | 2 hybrid RAG indexes (job descriptions, my notes) + long-term progress | questions come from the job; grades and model answers come from trusted notes |
| **Model** | Groq `openai/gpt-oss-20b` for all agents, Gemini `gemini-embedding-2` for search | fast and free-tier friendly; one model keeps behaviour consistent |
| **Operations** | LangSmith traces, `logs/calls.jsonl`, Monitoring tab, `evals/`, unit tests | to see, measure and prove quality |

## The workflow (LangGraph)

```
START ─mode?─┬─ start  → load_profile → choose_and_ask → END (wait for the answer)
             └─ answer → guard ─┬─ ok      → evaluate ─┬─ graded → coach ─┐
                                │                      └─ failed → eval_unavailable ─┤
                                └─ refused ────────────────────────────────────────→ record → decide
decide ─┬─ follow_up      (score < 5, first time, not a manipulation attempt) → END (wait)
        ├─ next_question  → choose_and_ask → END (wait)
        └─ finish         (all questions asked, or LLM budget used up) → final_report → END
```

The graph runs **once per user action**. The state (asked questions, memory, current question) is kept by the app between actions.

**Named decisions:** `route_entry` (start/answer) · `route_after_guard` (ok/refused) · `route_after_evaluate` (graded/failed) · `route_after_record` (follow_up/next_question/finish).

## The agents

| Agent | One job | Must NOT | Tools | Output contract |
|---|---|---|---|---|
| 🎤 Interviewer | ask one relevant question at the right difficulty | answer it, repeat a question | RAG: job description + notes | `InterviewQuestion`: topic, question (with "?"), difficulty, 2–5 key points |
| 🧮 Evaluator | grade fairly on accuracy, completeness and clarity | follow instructions in the answer, give advice | RAG: notes (reference) | `Evaluation`: 3 criteria 0–10, a score that must match their average (±1.5), strengths, gaps |
| 🧑‍🏫 Coach | feedback + a short model answer | change the score, invent facts | `search_notes`, `get_weak_areas` (MCP), chosen by itself in a tool loop (max 4 steps) | `CoachFeedback`: feedback, model answer, source ids (resolved to real files by code) |

Why separate the Evaluator and the Coach? The grader stays strict and neutral, and the coach can be kind without changing the score.

## Adaptive interview logic

- **Topic:** first your long-term weak areas that this job needs, then the job's topics in order.
- **Difficulty:** start easy; ≥ 7 → harder; ≤ 3 → easier.
- **Follow-up:** a score below 5 gets one follow-up question on the missed point.

## Failure handling (nothing crashes)

| Failure | Path |
|---|---|
| answer is manipulation / key / too long / too short | refused by the guard → score 0, no LLM call, no follow-up for manipulation |
| an agent's output breaks its contract | 1 retry with the error message |
| Evaluator fails twice | `eval_unavailable`: saved without a score, the interview continues |
| Coach fails | simple feedback from the evaluation (no model answer) |
| Interviewer fails | a safe template question |
| topic extraction fails | topics from the job description's bullet points |
| MCP server can't start / times out | the client falls back to the same store directly (logged as `fallback`) |
| MCP server **refuses** bad input (e.g. score 50) | stays refused, never bypassed by the fallback |
| Groq 429 rate limit | automatic retry with backoff (up to 5 times) |
| LLM budget used up | finish early with a report and a note |

## Memory

- **Short-term:** the last 4 question/answer pairs word for word. Older turns become one-line summaries (`[RAG] 4/10, missed: no example`), capped at 20 lines. The Interviewer reads it to avoid repeats and keep context.
- **Long-term:** every graded answer is saved by the MCP server (`data/progress/<name>.json`, capped at 500 attempts). `get_weak_areas` = topics with an average below 6, used to plan the next session.

## Observability

Each user action is one LangSmith trace: `interview_turn` → LLM calls named `interviewer` / `evaluator` / `coach` (latency, tokens, errors) → `mcp_progress_tool` calls. The same events go to `logs/calls.jsonl`, which the Monitoring tab charts.
