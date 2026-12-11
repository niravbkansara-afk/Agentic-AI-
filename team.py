"""
team.py — Day 8: a small multi-agent system, coordinated with LangGraph.

                    ┌──────────── FAIL + reasons (max 2 rewrites) ───────────┐
                    ▼                                                        │
  Researcher ──► Analyst ──► Writer ──────────────────────────────────► Reviewer ──PASS──► publish
  (RAG tool)   (calculator)                                                  └─FAIL, no rewrites left──► publish_unapproved
     │ notes don't cover it ──► no_data
     └ any agent fails / budget used up ──► escalate

Coordination = a PIPELINE with a REVIEW LOOP. Communication = one shared STATE
(the team's case file): each agent reads what it needs and adds its own contract.
LIMITS: max 3 drafts, max 20 LLM calls per run, each agent max 2 tries, Analyst max 6 tool steps.
"""

import json
import operator
from datetime import datetime
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph

import llm
from agents import analyst, researcher, reviewer, writer
from rag import config

MAX_DRAFTS = 3          # first draft + 2 rewrites
MAX_LLM_CALLS = 20      # budget for one run
RUNS_DIR = config.PROJECT_ROOT / "runs"


class TeamState(TypedDict, total=False):
    question: str
    facts: list[dict]          # Researcher's contract
    research_outcome: str      # ok | no_data
    analysis: dict             # Analyst's contract
    summary: str               # Writer's draft
    drafts: int
    review: dict               # Reviewer's contract
    error: str                 # last failure ("" = none)
    llm_calls: int
    status: str                # published | needs_human_review | no_data | escalated
    report: str                # what the user gets
    log: Annotated[list[str], operator.add]        # every step (each agent ADDS lines)
    handoffs: Annotated[list[str], operator.add]   # who passed what to whom


# ================================================================ end nodes ===
def _facts_md(state):
    return "\n".join(f"- **{f['id']}** {f['fact']}  _(source: {f['source']})_" for f in state.get("facts", []))


def _save(state, extra: dict) -> str:
    """Save the whole case file of this run, so nothing is lost and it can be checked later."""
    try:
        RUNS_DIR.mkdir(exist_ok=True)
        path = RUNS_DIR / f"run_{datetime.now():%Y%m%d_%H%M%S_%f}.json"
        path.write_text(json.dumps({**state, **extra}, indent=2, ensure_ascii=False), encoding="utf-8")
        return path.name
    except OSError as e:
        return f"(not saved: {e})"


def publish(state):
    report = f"{state['summary']}\n\n---\nFacts used:\n{_facts_md(state)}\n\nReviewer: PASS ✅"
    saved = _save(state, {"status": "published"})
    return {"status": "published", "report": report, "log": [f"Publish: approved report saved to runs/{saved}"]}


def publish_unapproved(state):
    reasons = "; ".join(state["review"]["reasons"])
    report = (f"⚠️ NOT APPROVED after {state['drafts']} drafts. A human should check it.\n"
              f"Reviewer's last reasons: {reasons}\n\n{state['summary']}\n\n---\nFacts used:\n{_facts_md(state)}")
    saved = _save(state, {"status": "needs_human_review"})
    return {"status": "needs_human_review", "report": report,
            "log": [f"Publish (unapproved): draft limit reached, flagged for a human, saved runs/{saved}"]}


def no_data(state):
    return {"status": "no_data", "report": "My notes don't have enough information to research this question.",
            "log": ["No data: stopped before analysis (nothing reliable to analyse)"]}


def escalate(state):
    reason = state.get("error") or f"LLM budget of {MAX_LLM_CALLS} calls used up"
    saved = _save(state, {"status": "escalated", "reason": reason})
    return {"status": "escalated", "report": f"Sorry, the team could not finish ({reason}). "
                                             f"The case file is saved for a human: runs/{saved}",
            "log": [f"Escalate: {reason} → saved runs/{saved}"]}


# ================================================================ routers (decisions) ===
def _over_budget(state) -> bool:
    return state.get("llm_calls", 0) >= MAX_LLM_CALLS


def after_researcher(state) -> str:
    if state.get("error") or _over_budget(state):
        return "failed"
    return "no_data" if state.get("research_outcome") == "no_data" else "facts_ready"


def after_analyst(state) -> str:
    return "failed" if state.get("error") or _over_budget(state) else "analysis_ready"


def after_writer(state) -> str:
    return "failed" if state.get("error") or _over_budget(state) else "draft_ready"


def after_reviewer(state) -> str:
    if state.get("error"):
        return "failed"
    if state["review"]["verdict"] == "PASS":
        return "pass"
    if state["drafts"] >= MAX_DRAFTS or _over_budget(state):
        return "fail_limit_reached"
    return "fail_rewrite"


# ================================================================ the team ===
def build_team():
    g = StateGraph(TeamState)
    for name, fn in [("researcher", researcher), ("analyst", analyst), ("writer", writer), ("reviewer", reviewer),
                     ("publish", publish), ("publish_unapproved", publish_unapproved), ("no_data", no_data),
                     ("escalate", escalate)]:
        g.add_node(name, fn)
    g.add_edge(START, "researcher")
    g.add_conditional_edges("researcher", after_researcher,
                            {"facts_ready": "analyst", "no_data": "no_data", "failed": "escalate"})
    g.add_conditional_edges("analyst", after_analyst, {"analysis_ready": "writer", "failed": "escalate"})
    g.add_conditional_edges("writer", after_writer, {"draft_ready": "reviewer", "failed": "escalate"})
    g.add_conditional_edges("reviewer", after_reviewer,
                            {"pass": "publish", "fail_rewrite": "writer",
                             "fail_limit_reached": "publish_unapproved", "failed": "escalate"})
    for last in ("publish", "publish_unapproved", "no_data", "escalate"):
        g.add_edge(last, END)
    return g.compile()


def run(question: str) -> dict:
    llm.reset_counter()
    return build_team().invoke({"question": question, "drafts": 0, "llm_calls": 0, "log": [], "handoffs": []},
                               {"recursion_limit": 25})      # hard stop for LangGraph itself
