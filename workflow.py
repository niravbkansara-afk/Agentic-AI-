"""
workflow.py — Day 7: a multi-step study-question workflow, built with LangGraph.

The workflow answers questions about my training notes, step by step:

  classify ──greeting──► small_talk ──► END
     │study
     ▼
  search ──search failed (after retries)──► escalate ──► END
     │found
     ▼
  grade ──relevant──► generate ──ok──► check_answer ──passed──► finish ──► END
     │                   │ failed: retry once  │ failed: regenerate once
     │not relevant       └──► escalate         └──► escalate
     ├──tries left──► rewrite_query ──► search   (loop, max 2 searches)
     └──no tries left──► not_covered ──► END

Words:
  STATE  = the shared notebook every node reads and writes (StudyState below)
  NODE   = one step: a Python function that gets the state, returns updates
  EDGE   = the arrow to the next node
  DECISION (conditional edge) = a router function that picks the next node
"""

import json
import operator
import re
import time
import uuid
from datetime import datetime
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph

import faults
from llm import LLMError, chat, chat_json
from rag import config
from rag.bm25 import tokenize
from rag.pipeline import load_bm25, load_index
from rag.retriever import retrieve

MAX_SEARCHES = 2        # original query + one rewritten query
MAX_GENERATIONS = 2     # first answer + one retry
SEARCH_TRIES = 3        # quick retries inside search for temporary errors (1s, then 2s wait)
ESCALATION_FILE = config.PROJECT_ROOT / "escalations" / "escalations.jsonl"
GREETINGS = ("hi", "hello", "hey", "good morning", "good evening", "thanks", "thank you", "bye")


# ======================================================================= STATE ===
class StudyState(TypedDict, total=False):
    question: str            # what the user asked
    kind: str                # "greeting" or "study"         (set by classify)
    query: str               # what we actually search for    (rewrite_query can change it)
    searches: int            # how many searches so far
    passages: list[dict]     # what search found
    relevant: bool           # grader's verdict
    grade_reason: str
    answer: str
    generations: int         # how many answer attempts so far
    check_feedback: str      # what check_answer complained about ("" = passed)
    error: str               # last failure message ("" = no error)
    status: str              # final: answered | not_covered | escalated | small_talk
    ticket: str              # escalation ticket id
    log: Annotated[list[str], operator.add]   # every node ADDS lines here (a trace of the path)


# ======================================================================= PROMPTS ===
CLASSIFY_PROMPT = """You sort messages sent to a study assistant for AI training notes.
If the message is only a greeting, thanks or goodbye, the type is "greeting".
Anything else (any real question) is "study".
JSON format: {"type": "greeting"} or {"type": "study"}"""

GRADE_PROMPT = """You check search results. Decide if the passages contain enough information
to answer the question. Be strict: related words are not enough, the actual answer must be there.
JSON format: {"relevant": true or false, "reason": "one short sentence"}"""

REWRITE_PROMPT = """A search in AI training notes did not find the answer. Rewrite the question
as a short keyword search query (3 to 8 words) using the technical terms the notes would use.
JSON format: {"query": "..."}"""

ANSWER_PROMPT = """You are a study assistant. Answer ONLY from the numbered passages.
Cite every fact with its passage number like [1] or [2].
If the passages do not contain the answer, reply exactly: "I don't know based on my notes."
Keep it short and in simple English."""


# ======================================================================= helpers ===
_index = None


def _get_index():
    global _index
    if _index is None:
        if not config.INDEX_PATH.exists():
            raise FileNotFoundError("index not found: run `python ingest.py` first")
        store = load_index()
        _index = (store, load_bm25(store))
    return _index


def _numbered(passages: list[dict]) -> str:
    return "\n\n".join(f"[{i + 1}] ({p['source']} > {p['section']})\n{p['text']}" for i, p in enumerate(passages))


# ======================================================================= NODES ===
def classify(state: StudyState) -> dict:
    """DECISION 1 input: is this small talk or a real study question?"""
    q = state["question"].strip()
    try:
        kind = "greeting" if chat_json(CLASSIFY_PROMPT, q).get("type") == "greeting" else "study"
        how = "LLM"
    except LLMError as e:
        # FALLBACK: a simple rule instead of the LLM
        kind = "greeting" if q.lower().strip("!. ") in GREETINGS else "study"
        how = f"fallback rule, LLM failed: {e}"
    return {"kind": kind, "query": q, "searches": 0, "generations": 0, "error": "",
            "log": [f"classify → {kind} ({how})"]}


def small_talk(state: StudyState) -> dict:
    return {"answer": "Hi! Ask me anything about my AI training notes (Days 1 to 5).",
            "status": "small_talk", "log": ["small_talk → replied without searching"]}


def search(state: StudyState) -> dict:
    """Hybrid RAG search (Day 5). RETRY: up to 3 tries with a growing wait."""
    n = state.get("searches", 0) + 1
    query = state["query"]
    notes = []
    for attempt in range(1, SEARCH_TRIES + 1):
        try:
            if faults.active("search"):
                raise ConnectionError("simulated search outage (--fail search)")
            store, bm25 = _get_index()
            found = retrieve(store, query, config.TOP_K, config.MIN_SCORE, mode="hybrid", bm25=bm25)
            passages = [{"source": r.chunk.source, "section": r.chunk.section, "text": r.chunk.text} for r in found]
            notes.append(f"search #{n} → {len(passages)} passages for {query!r}")
            return {"searches": n, "passages": passages, "error": "", "log": notes}
        except Exception as e:
            notes.append(f"search #{n} try {attempt}/{SEARCH_TRIES} failed: {e}")
            if attempt < SEARCH_TRIES:
                time.sleep(attempt)          # wait 1s, then 2s (backoff)
    return {"searches": n, "passages": [], "error": f"search failed {SEARCH_TRIES} times", "log": notes}


def grade(state: StudyState) -> dict:
    """DECISION 2 input: do the passages really contain the answer?"""
    passages = state.get("passages", [])
    if not passages:
        return {"relevant": False, "grade_reason": "no passage was similar enough",
                "log": ["grade → not relevant (no passages)"]}
    try:
        verdict = chat_json(GRADE_PROMPT, f"Question: {state['question']}\n\nPassages:\n{_numbered(passages)}")
        relevant, reason = bool(verdict.get("relevant")), str(verdict.get("reason", ""))
    except LLMError as e:
        # FALLBACK: grader unavailable, passages exist, so continue; check_answer still guards the answer
        relevant, reason = True, f"grader unavailable ({e}), continuing because passages exist"
    return {"relevant": relevant, "grade_reason": reason,
            "log": [f"grade → {'relevant' if relevant else 'not relevant'}: {reason}"]}


def rewrite_query(state: StudyState) -> dict:
    """CORRECTIVE STEP: turn the question into better search keywords, then search again."""
    old = state["query"]
    try:
        new = str(chat_json(REWRITE_PROMPT, f"Question: {state['question']}\nLast search: {old}").get("query", "")).strip()
        how = "LLM"
    except LLMError as e:
        new, how = "", f"fallback keywords, LLM failed: {e}"
    if not new or new.lower() == old.lower():
        new = " ".join(tokenize(state["question"])) or state["question"]   # FALLBACK: plain keywords
        how = how if how != "LLM" else "fallback keywords"
    return {"query": new, "log": [f"rewrite_query → {new!r} ({how})"]}


def generate(state: StudyState) -> dict:
    """Write the answer from the passages. Errors are caught and routed (retry, then escalate)."""
    n = state.get("generations", 0) + 1
    feedback = state.get("check_feedback", "")
    user = f"Passages:\n{_numbered(state['passages'])}\n\nQuestion: {state['question']}"
    if feedback:
        user += f"\n\nYour previous answer was rejected because: {feedback}. Fix that."
    try:
        answer = chat(ANSWER_PROMPT, user)
        return {"answer": answer, "generations": n, "error": "", "log": [f"generate #{n} → answer written"]}
    except LLMError as e:
        return {"answer": "", "generations": n, "error": f"answer generation failed: {e}",
                "log": [f"generate #{n} → FAILED: {e}"]}


def check_answer(state: StudyState) -> dict:
    """DECISION 4 input: is the answer grounded (cites passages that exist)?"""
    answer = state.get("answer", "")
    if answer.lower().startswith("i don't know"):
        return {"check_feedback": "", "log": ["check_answer → model says the notes don't contain it"]}
    cited = {int(x) for x in re.findall(r"\[(\d+)\]", answer)}
    valid = set(range(1, len(state["passages"]) + 1))
    problems = []
    if not cited:
        problems.append("it cites no passage number like [1]")
    if cited - valid:
        problems.append(f"it cites passages that do not exist: {sorted(cited - valid)}")
    feedback = "; ".join(problems)
    return {"check_feedback": feedback,
            "log": [f"check_answer → {'passed' if not feedback else 'FAILED: ' + feedback}"]}


def finish(state: StudyState) -> dict:
    cited = sorted({int(x) for x in re.findall(r"\[(\d+)\]", state["answer"])})
    sources = [f"[{i}] {state['passages'][i - 1]['source']} > {state['passages'][i - 1]['section']}"
               for i in cited if 0 < i <= len(state["passages"])]
    return {"answer": state["answer"] + "\n\nSources:\n" + "\n".join(sources), "status": "answered",
            "log": ["finish → answered with sources"]}


def not_covered(state: StudyState) -> dict:
    return {"answer": "My notes don't cover that.", "status": "not_covered",
            "log": [f"not_covered → stopped after {state.get('searches', 0)} search(es)"]}


def escalate(state: StudyState) -> dict:
    """ESCALATE: save a ticket for a human, tell the user politely. Never crash."""
    ticket = uuid.uuid4().hex[:8]
    reason = state.get("error") or state.get("check_feedback") or "unknown problem"
    record = {"ticket": ticket, "time": datetime.now().isoformat(timespec="seconds"),
              "question": state["question"], "reason": reason, "path": state.get("log", [])}
    try:
        ESCALATION_FILE.parent.mkdir(exist_ok=True)
        with ESCALATION_FILE.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        saved = f"saved to {ESCALATION_FILE.name}"
    except OSError as e:
        saved = f"could not save the ticket file ({e})"
    return {"answer": f"Sorry, I couldn't answer this reliably right now ({reason}). "
                      f"I've passed it to a human. Ticket #{ticket}.",
            "status": "escalated", "ticket": ticket, "log": [f"escalate → ticket #{ticket} {saved}"]}


# ======================================================================= DECISIONS (routers) ===
def route_after_classify(state: StudyState) -> str:
    return "greeting" if state["kind"] == "greeting" else "study"


def route_after_search(state: StudyState) -> str:
    return "search_failed" if state.get("error") else "found"


def route_after_grade(state: StudyState) -> str:
    if state["relevant"]:
        return "relevant"
    return "retry_search" if state["searches"] < MAX_SEARCHES else "give_up"


def route_after_generate(state: StudyState) -> str:
    if not state.get("error"):
        return "ok"
    return "retry" if state["generations"] < MAX_GENERATIONS else "failed"


def route_after_check(state: StudyState) -> str:
    if state.get("answer", "").lower().startswith("i don't know"):
        return "not_in_notes"
    if not state.get("check_feedback"):
        return "passed"
    return "regenerate" if state["generations"] < MAX_GENERATIONS else "failed"


# ======================================================================= THE GRAPH ===
def build_graph():
    g = StateGraph(StudyState)

    for name, fn in [("classify", classify), ("small_talk", small_talk), ("search", search), ("grade", grade),
                     ("rewrite_query", rewrite_query), ("generate", generate), ("check_answer", check_answer),
                     ("finish", finish), ("not_covered", not_covered), ("escalate", escalate)]:
        g.add_node(name, fn)

    g.add_edge(START, "classify")
    g.add_conditional_edges("classify", route_after_classify, {"greeting": "small_talk", "study": "search"})
    g.add_conditional_edges("search", route_after_search, {"found": "grade", "search_failed": "escalate"})
    g.add_conditional_edges("grade", route_after_grade,
                            {"relevant": "generate", "retry_search": "rewrite_query", "give_up": "not_covered"})
    g.add_edge("rewrite_query", "search")
    g.add_conditional_edges("generate", route_after_generate,
                            {"ok": "check_answer", "retry": "generate", "failed": "escalate"})
    g.add_conditional_edges("check_answer", route_after_check,
                            {"passed": "finish", "regenerate": "generate", "not_in_notes": "not_covered",
                             "failed": "escalate"})

    # every path ends: four finishing nodes, all go to END
    for last in ("small_talk", "finish", "not_covered", "escalate"):
        g.add_edge(last, END)

    return g.compile()


def run(question: str) -> dict:
    """Run the workflow once and return the final state."""
    return build_graph().invoke({"question": question, "log": []})
