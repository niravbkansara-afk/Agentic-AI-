"""
memory.py — MEMORY (Day 9), two kinds:

  short-term (this interview)  : the last MEMORY_TURNS question/answer pairs word for word (bounded),
                                 older ones squeezed into one-line summaries like "[RAG] 4/10: missed top-k"
                                 -> the Interviewer sees it, so it doesn't repeat itself and can adapt
  long-term  (across sessions) : every graded answer is saved by the MCP progress server
                                 -> weak areas decide what to ask NEXT time

The memory is a plain dict, so it can live in the workflow state and in Streamlit's session.
"""

from app import config

MAX_SUMMARY_LINES = 20


def new_memory() -> dict:
    return {"turns": [], "summary": []}


def remember(memory: dict, topic: str, question: str, answer: str, score, gap: str = "") -> dict:
    turns = memory["turns"] + [{"topic": topic, "question": question, "answer": answer[:600], "score": score,
                                "gap": gap[:120]}]
    summary = list(memory["summary"])
    while len(turns) > config.MEMORY_TURNS:                    # bounded window: oldest turn -> one summary line
        old = turns.pop(0)
        line = f"[{old['topic']}] {old['score'] if old['score'] is not None else '?'}/10"
        summary.append(line + (f", missed: {old['gap']}" if old.get("gap") else ""))
    return {"turns": turns, "summary": summary[-MAX_SUMMARY_LINES:]}   # summary is bounded too


def as_text(memory: dict) -> str:
    parts = []
    if memory["summary"]:
        parts.append("Earlier in this interview: " + "; ".join(memory["summary"]))
    for t in memory["turns"]:
        parts.append(f"Q [{t['topic']}]: {t['question']}\nCandidate: {t['answer']}\nScore: {t['score']}/10")
    return "\n\n".join(parts)
