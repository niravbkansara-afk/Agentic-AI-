"""
cli.py — the interview in the terminal (handy as a demo backup).

    python -m app.cli --user nk --questions 3
"""

import argparse

from app import observability
from app.rag.knowledge import list_jobs
from app.security import RateLimiter
from app.workflow import start_interview, submit_answer


def show_turn(t: dict) -> None:
    ev, fb = t["evaluation"], t["feedback"]
    score = "not graded" if ev["score"] is None else f"{ev['score']}/10 ({ev['verdict']})"
    print(f"\n  Score: {score}")
    if ev["score"] is not None and ev.get("accuracy") is not None:
        print(f"  accuracy {ev['accuracy']} · completeness {ev['completeness']} · clarity {ev['clarity']}")
    for s in ev.get("strengths", []):
        print(f"  + {s}")
    for g in ev.get("gaps", []):
        print(f"  - {g}")
    print(f"\n  Coach: {fb['feedback']}")
    if fb.get("model_answer"):
        print(f"\n  Model answer: {fb['model_answer']}")
        print(f"  Sources: {', '.join(fb['sources']) or '-'}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--user", default="guest")
    p.add_argument("--job", default=None, help=f"one of: {', '.join(list_jobs())}")
    p.add_argument("--questions", type=int, default=3)
    p.add_argument("--trace", action="store_true", help="print the workflow path")
    a = p.parse_args()
    job = a.job or list_jobs()[0]
    limiter = RateLimiter()
    try:
        state = start_interview(a.user, job, a.questions)
        if a.trace:
            print("\n".join("  · " + l for l in state["log"]))
        while state.get("status") == "waiting_for_answer":
            q = state["current"]
            tag = "FOLLOW-UP" if q.get("is_followup") else f"{q['difficulty'].upper()}"
            print(f"\n[{q['topic']} · {tag}] {q['question']}")
            answer = input("Your answer: ")
            ok, wait = limiter.allow()
            if not ok:
                print(f"(Too fast: please wait {wait} seconds and answer again.)")
                continue
            state = submit_answer(state, answer)
            if a.trace:
                print("\n".join("  · " + l for l in state["log"]))
            show_turn(state["asked"][-1])
        r = state["report"]
        avg = f"{r['average']}/10" if r["average"] is not None else "not available"
        print(f"\n===== REPORT =====\nAverage: {avg} over {r['graded']} graded answers")
        if r["strongest"]:
            print(f"Strongest: {r['strongest'][0]} ({r['strongest'][1]})   Weakest: {r['weakest'][0]} ({r['weakest'][1]})")
        for g in r["top_gaps"]:
            print(f"  - fix: {g}")
        print(f"Practise next: {', '.join(r['practise_next']) or 'nothing weak yet'}")
        if r["note"]:
            print(r["note"])
    finally:
        observability.flush()


if __name__ == "__main__":
    main()
