# Agent responsibilities

| Agent | Responsibility | Must NOT | Tools | Output contract (checked by code) |
|---|---|---|---|---|
| 🔎 **Researcher** | Find facts and their sources in my notes | give opinions or advice | RAG search (hybrid, Day 5) | exactly **5 facts**, each with a **source** (`file > section`) |
| 🧮 **Analyst** | Find patterns: trends, risks, opportunities | invent new facts; do maths in its head | **calculator** | **JSON** `trends / risks / opportunities` (1–3 each), every point cites fact ids (F1–F5) |
| ✍️ **Writer** | Explain the findings clearly for a beginner | add facts or numbers that aren't given | none | **~200-word summary** (150–230), cites facts like [F2], ends with "Bottom line:" |
| ✅ **Reviewer** | Check every claim against the facts and analysis | rewrite the text | none | **PASS**, or **FAIL with reasons** |

## How each contract is enforced

- **Researcher:** the LLM only says *which passage* each fact came from. Code fills in the source from that passage, so a source **can't be invented**. Pydantic checks for exactly 5 facts.
- **Analyst:** pydantic checks the JSON shape. Code rejects any fact id that doesn't exist (an "invented fact"). The calculator results are recorded by code from the real tool calls.
- **Writer:** the Reviewer's code checks run first: word count, citations present, and only real fact ids cited.
- **Reviewer:** pydantic checks that a FAIL always has at least one reason.

If a contract breaks, that agent gets **one more try**, with the error message. If it breaks again, the team escalates.
