"""
workflow.py — ORCHESTRATION layer (Day 7 + Day 8): the interview as a LangGraph.

The graph is run once per user action:
  mode="start"  : load_profile -> choose_and_ask                    -> wait for the answer (END)
  mode="answer" : guard -> evaluate -> coach -> record -> decide:
                        ├─ follow_up      (weak answer, no follow-up yet)  -> END (wait)
                        ├─ next_question  (more questions to go)          -> choose_and_ask -> END (wait)
                        └─ finish         (all asked, or budget used up)   -> final_report -> END
  Failure paths: answer flagged by the guard -> score 0, skip the AI grader
                 Evaluator fails twice       -> eval_unavailable (saved without a score, interview goes on)
                 Coach fails                  -> simple feedback (inside the agent)
                 MCP server fails             -> local store fallback (inside the client)
"""

import operator
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph

from app import config, observability
from app.agents import coach as coach_agent
from app.agents import evaluator, interviewer
from app.memory import as_text, new_memory, remember
from app.observability import LLMError, _client, traceable
from app.security import check_answer
from app.tools.progress_client import call_tool

LEVELS = ["easy", "medium", "hard"]


class InterviewState(TypedDict, total=False):
    user: str
    job: str
    max_questions: int
    mode: str                     # "start" | "answer"
    topics: list[str]             # from the job description
    weak_topics: list[str]        # from long-term memory (MCP)
    asked: list[dict]             # every graded turn
    current: dict                 # the question waiting for an answer
    answer: str
    flag: dict                    # guard result when the answer was refused
    evaluation: dict
    feedback: dict
    followups: int
    memory: dict
    calls_at_start: int           # LLM budget bookkeeping
    status: str                   # waiting_for_answer | finished
    report: dict
    error: str
    log: Annotated[list[str], operator.add]


# ================================================================ nodes ===
def load_profile(s: InterviewState) -> dict:
    topics, how = interviewer.get_topics(s["job"])
    res = call_tool("get_weak_areas", {"user": s["user"], "limit": 5})
    weak = [w["topic"] for w in res.get("weak_areas", [])]
    return {"topics": topics, "weak_topics": weak, "asked": [], "memory": new_memory(), "followups": 0,
            "calls_at_start": observability.calls, "status": "", "error": "",
            "log": [f"Profile: {len(topics)} job topics ({how}); weak areas from MCP ({res.get('_via')}): {weak or 'none yet'}"]}


def _pick_topic(s: InterviewState) -> tuple[str, str]:
    done = {a["topic"].lower() for a in s.get("asked", [])}
    for w in s.get("weak_topics", []):                    # 1st: my weak areas that this job needs
        match = next((t for t in s["topics"] if w.lower() in t.lower() or t.lower() in w.lower()), None)
        if match and match.lower() not in done:
            return match, f"weak area from earlier sessions ({w})"
    for t in s["topics"]:                                 # 2nd: job topics not asked yet
        if t.lower() not in done:
            return t, "next job topic"
    return s["topics"][len(s.get("asked", [])) % len(s["topics"])], "all topics covered, repeating"


def _pick_level(s: InterviewState) -> str:
    graded = [a for a in s.get("asked", []) if a["evaluation"]["score"] is not None]
    if not graded:
        return "easy"
    last = graded[-1]
    i = LEVELS.index(last.get("difficulty", "easy"))
    if last["evaluation"]["score"] >= 7:
        i = min(i + 1, 2)                                 # adaptive: harder after a strong answer
    elif last["evaluation"]["score"] <= 3:
        i = max(i - 1, 0)                                 # easier after a weak one
    return LEVELS[i]


def choose_and_ask(s: InterviewState) -> dict:
    topic, why = _pick_topic(s)
    level = _pick_level(s)
    q, log = interviewer.ask_question(s["job"], topic, level, [a["question"] for a in s.get("asked", [])],
                                      as_text(s.get("memory") or new_memory()))
    return {"current": q, "followups": 0, "status": "waiting_for_answer", "answer": "", "flag": {},
            "evaluation": {}, "feedback": {}, "error": "",
            "log": [f"Plan: topic '{topic}' ({why}), difficulty {level}"] + log}


def guard(s: InterviewState) -> dict:
    check = check_answer(s.get("answer", ""))
    if check["ok"]:
        return {"answer": check["clean"], "flag": {}, "log": ["Guard: answer OK"]}
    return {"answer": check["clean"], "flag": check, "evaluation": evaluator.zero_score(check["reason"]),
            "feedback": {"feedback": "This answer was not graded by the AI: " + check["reason"] + ".",
                         "model_answer": "", "sources": []},
            "log": [f"Guard: REFUSED ({check['kind']}): {check['reason']} → score 0, no LLM call"]}


def evaluate(s: InterviewState) -> dict:
    try:
        ev, log = evaluator.evaluate(s["current"], s["answer"])
        return {"evaluation": ev, "error": "", "log": log}
    except LLMError as e:
        return {"error": str(e), "log": [f"Evaluator: FAILED: {e}"]}


def eval_unavailable(s: InterviewState) -> dict:
    ev = {"accuracy": None, "completeness": None, "clarity": None, "score": None, "strengths": [],
          "gaps": [], "verdict": "not graded"}
    return {"evaluation": ev, "feedback": {"feedback": "Sorry, the grader is unavailable right now (AI service "
                                                       "problem). This answer is saved without a score; let's continue.",
                                           "model_answer": "", "sources": []},
            "log": ["Fallback: answer saved without a score, interview continues"]}


def coach(s: InterviewState) -> dict:
    fb, log = coach_agent.coach(s["user"], s["current"], s["answer"], s["evaluation"])
    return {"feedback": fb, "log": log}


def record(s: InterviewState) -> dict:
    q, ev = s["current"], s["evaluation"]
    entry = {**q, "answer": s["answer"], "evaluation": ev, "feedback": s["feedback"], "flag": s.get("flag", {})}
    log = []
    if ev["score"] is not None:
        res = call_tool("save_attempt", {"user": s["user"], "job": s["job"], "topic": q["topic"][:80],
                                         "question": q["question"][:400], "score": int(ev["score"]),
                                         "gaps": [g[:200] for g in ev.get("gaps", [])[:3]]})
        log.append(f"Memory: saved to long-term progress via {res.get('_via')}")
    mem = remember(s.get("memory") or new_memory(), q["topic"], q["question"], s["answer"], ev["score"],
                   (ev.get("gaps") or [""])[0])
    log.append(f"Memory: short-term {len(mem['turns'])}/{config.MEMORY_TURNS} turns + {len(mem['summary'])} summary lines")
    return {"asked": s.get("asked", []) + [entry], "memory": mem, "log": log}


def follow_up(s: InterviewState) -> dict:
    q, log = interviewer.ask_followup(s["current"], s["answer"], s["evaluation"].get("gaps", []))
    return {"current": q, "followups": s.get("followups", 0) + 1, "status": "waiting_for_answer",
            "log": ["Decision: weak answer → one follow-up question"] + log}


def final_report(s: InterviewState) -> dict:
    graded = [a for a in s["asked"] if a["evaluation"]["score"] is not None]
    avg = round(sum(a["evaluation"]["score"] for a in graded) / len(graded), 1) if graded else None
    by_topic: dict[str, list[int]] = {}
    for a in graded:
        by_topic.setdefault(a["topic"], []).append(a["evaluation"]["score"])
    topic_avg = sorted(((t, round(sum(v) / len(v), 1)) for t, v in by_topic.items()), key=lambda x: x[1])
    gaps = [g for a in graded if a["evaluation"]["score"] < 6 for g in a["evaluation"]["gaps"][:1]][:4]
    weak_now = call_tool("get_weak_areas", {"user": s["user"], "limit": 5}).get("weak_areas", [])
    over = (observability.calls - s.get("calls_at_start", 0)) >= config.MAX_LLM_CALLS_PER_SESSION
    report = {"average": avg, "questions": len(s["asked"]), "graded": len(graded),
              "strongest": topic_avg[-1] if topic_avg else None, "weakest": topic_avg[0] if topic_avg else None,
              "by_topic": topic_avg, "top_gaps": gaps, "practise_next": [w["topic"] for w in weak_now][:3],
              "note": "Stopped early: the AI budget for one interview was used up." if over else ""}
    return {"report": report, "status": "finished", "log": [f"Report: average {avg if avg is not None else 'n/a'}/10 over {len(graded)} graded answers"]}


# ================================================================ decisions ===
def route_entry(s: InterviewState) -> str:
    return "start" if s.get("mode") == "start" else "answer"


def route_after_guard(s: InterviewState) -> str:
    return "refused" if s.get("flag") else "ok"


def route_after_evaluate(s: InterviewState) -> str:
    return "failed" if s.get("error") else "graded"


def route_after_record(s: InterviewState) -> str:
    if (observability.calls - s.get("calls_at_start", 0)) >= config.MAX_LLM_CALLS_PER_SESSION:
        return "finish"                                                    # budget limit
    score = s["evaluation"]["score"]
    is_followup = s["current"].get("is_followup", False)
    if (score is not None and score < config.FOLLOWUP_BELOW_SCORE and not is_followup
            and s.get("followups", 0) < config.MAX_FOLLOWUPS_PER_QUESTION and s.get("flag", {}).get("kind") != "injection"):
        return "follow_up"
    main_done = sum(1 for a in s["asked"] if not a.get("is_followup"))
    return "finish" if main_done >= s["max_questions"] else "next_question"


# ================================================================ graph ===
def build_graph():
    g = StateGraph(InterviewState)
    for name, fn in [("load_profile", load_profile), ("choose_and_ask", choose_and_ask), ("guard", guard),
                     ("evaluate", evaluate), ("eval_unavailable", eval_unavailable), ("coach", coach),
                     ("record", record), ("follow_up", follow_up), ("final_report", final_report)]:
        g.add_node(name, fn)
    g.add_conditional_edges(START, route_entry, {"start": "load_profile", "answer": "guard"})
    g.add_edge("load_profile", "choose_and_ask")
    g.add_edge("choose_and_ask", END)                                     # wait for the candidate
    g.add_conditional_edges("guard", route_after_guard, {"ok": "evaluate", "refused": "record"})
    g.add_conditional_edges("evaluate", route_after_evaluate, {"graded": "coach", "failed": "eval_unavailable"})
    g.add_edge("eval_unavailable", "record")
    g.add_edge("coach", "record")
    g.add_conditional_edges("record", route_after_record,
                            {"follow_up": "follow_up", "next_question": "choose_and_ask", "finish": "final_report"})
    g.add_edge("follow_up", END)
    g.add_edge("final_report", END)
    return g.compile()


_graph = None


@traceable(run_type="chain", name="interview_turn", client=_client,
           process_inputs=lambda i: {"mode": i["state"].get("mode"), "user": i["state"].get("user"),
                                     "job": i["state"].get("job"), "answer": i["state"].get("answer", "")[:500]})
def run_turn(state: dict) -> dict:
    """One user action through the graph. The caller keeps the returned state for the next action."""
    global _graph
    _graph = _graph or build_graph()
    return _graph.invoke({**state, "log": []}, {"recursion_limit": 25})


def start_interview(user: str, job: str, max_questions: int) -> dict:
    max_questions = max(1, min(int(max_questions), config.MAX_QUESTIONS))
    return run_turn({"mode": "start", "user": user, "job": job, "max_questions": max_questions})


def submit_answer(state: dict, answer: str) -> dict:
    return run_turn({**state, "mode": "answer", "answer": answer})
