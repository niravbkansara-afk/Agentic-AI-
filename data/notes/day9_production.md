# Day 9: Production-ready AI apps (the four pillars)

## Memory

Short-term memory keeps the last few turns word for word, and it must be bounded so the prompt never grows without limit. Older turns are folded into a short summary. Long-term memory is saved to disk or a database so it survives a restart (for example a user's weak topics). Follow-up questions such as "what constant does it use?" are first rewritten into a standalone question using the history, then searched.

## Evaluation

Evaluation needs a test set (questions with expected facts, including out-of-scope questions), a scoring method (retrieval hit, answer contains the key fact, says "I don't know" when it should, has citations) and saved results with a date, so runs can be compared after every change. Every bug found should become a new test.

## Observability

Every call is traced with its latency, tokens and errors. A trace is a tree for one request: the chain, the LLM calls, the retrieval. Tools: LangSmith, Langfuse, or simple structured JSON logs. p95 latency shows the slow tail, not just the average.

## Security

Prompt injection: direct (the user types "ignore your instructions") and indirect (instructions hidden inside a document). Defences: input checks before the LLM, dropping retrieved chunks that contain instructions, wrapping documents in tags that the system prompt calls data, and a canary word to detect system-prompt leaks. Secrets: keys only in .env, never in code or git history, and masked in logs. Tool and usage limits: rate limits, maximum input length, top-k caps, maximum output tokens, timeouts. Defence in depth means several layers, so if one misses, the next catches it.
