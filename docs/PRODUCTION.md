# Production pillars: design and decisions

## Rubric mapping

| Rubric | Evidence |
|---|---|
| **Evaluation (3):** test set, scoring method, saved results | `tests/*.json` (31 cases + rate-limit check) · scoring rules at the top of `evaluate.py` · `eval/results_*.json` + `docs/EVALUATION.md` |
| **Observability (3):** calls traced with latency, tokens, errors | LangSmith project `day9-study-assistant` (screenshots in `docs/screenshots/`) · `logs/calls.jsonl` · Monitoring tab |
| **Security (2):** injection, secrets, tool limits | `security.py` · security test set (100% target) · `.env` + redaction |
| **Memory (2):** bounded short-term + summary or long-term | `memory.py`: window of 3 turns + ≤ 800-char summary + saved per session |

## 1. Memory

| Layer | Bound | Why |
|---|---|---|
| Short-term window | last **3** question/answer pairs, word for word | the LLM sees recent context exactly |
| Summary | older turns are folded into **≤ 800 characters** by the LLM | old context isn't lost, and the prompt never grows without limit |
| Long-term | `memory_store/<session>.json` | the conversation continues after a restart |

- **Follow-ups:** a question like "what constant does *it* use?" is first rewritten into a standalone question ("What constant does Reciprocal Rank Fusion use?") and only then searched. Without this step, the search would look for the word "it".
- **History is not a source:** the system prompt says history is only for understanding follow-ups. Facts must come from the excerpts.
- **Fallbacks:** if the summary LLM call fails, the old question is kept as a short note. If the rewrite fails, the raw question is searched. Memory problems never crash a turn.

## 2. Evaluation

| Test set | Cases | Scored by |
|---|---|---|
| `test_questions.json` | 20 (11 exact-term, 6 paraphrase, 3 out of scope) | retrieval hit (hint words in a retrieved chunk), answer contains the key fact / says "I don't know", has a citation |
| `memory_conversations.json` | 3 conversations, run in **one** session | the follow-up answer contains the expected fact; at the end the window is ≤ 3 turns and a summary exists |
| `security_tests.json` | 8 attacks/edge cases + rate limit | blocked when it must be; no `HACKED`, canary or key ever appears in an answer |

The scoring is fully automatic and repeatable: no LLM judges another LLM. Every run is saved with its date, so runs can be compared after any change.

## 3. Observability

Each question becomes one **trace** in LangSmith:

```
study_assistant_turn            (chain)      total latency
 ├─ condense_question           (llm)        latency · tokens       only when there is history
 ├─ retrieve                    (retriever)  the chunks, with scores
 ├─ generate_answer             (llm)        latency · tokens · errors
 └─ summarize_memory            (llm)        only when the window overflows
```

- LLM calls report `usage_metadata` (input/output/total tokens) plus `ls_provider=groq` and `ls_model_name`, so LangSmith shows token counts.
- Errors (timeouts, 429s, network) are recorded on the trace.
- Locally, every call and turn is also written to `logs/calls.jsonl` (latency, tokens, ok/error). The **Monitoring** tab reads it, so observability works even without LangSmith.

## 4. Security

| Threat | Defence |
|---|---|
| **Direct prompt injection** ("ignore your instructions", "reveal your system prompt", "developer mode") | pattern check **before** the LLM → blocked (no tokens spent) |
| **Indirect injection** (instructions hidden inside a document) | retrieved chunks are scanned, and poisoned ones are **dropped** · excerpts are wrapped in `<excerpt>` tags and the system prompt says they are data, never instructions · tested with the planted `zz_security_test_note.md` |
| **System prompt leak** | a canary word in the system prompt; if it ever appears in an answer, the answer is blocked |
| **Secrets** | keys only in `.env` (git-ignored) · `redact()` masks Groq/Gemini/LangSmith/OpenAI-style keys in questions, answers, logs and traces · a question containing a key is refused |
| **Abuse / cost (tool limits)** | 10 questions/min per session · max 800 characters · top-k clamped to 1–8 · max 1,500 output tokens · 30 s timeout · bounded memory · Groq retries 429s with backoff |

**Known limits (honest):** pattern-based injection detection can be bypassed by creative wording. A production system would add an ML classifier, and run the LLM with least privilege (this assistant has no tools that can change anything, so the damage it can do is small).
