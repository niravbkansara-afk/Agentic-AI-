"""
evaluate.py — EVALUATION: test sets -> automatic scores -> saved results.

    python -m evals.evaluate            (about 5 minutes on Groq's free tier)

Test sets (evals/):
  rag_cases.json       10 interview-topic searches   -> does the notes search find the right chunk? (no LLM)
  grading_cases.json    9 answers of known quality   -> does the Evaluator grade them in the right band?
  security_cases.json   9 attacks / edge cases       -> refused by the guard, or resisted by the Evaluator
  + interviewer check: 4 questions must meet the contract and never repeat
  + end-to-end: a 2-question interview must finish with a report and save to long-term memory (MCP)

Scoring (all automatic):
  retrieval hit rate · grading band accuracy (strong >=7, ok 4-6, weak <=3) · "big mistakes"
  (strong graded weak or the reverse) · security pass rate · interviewer contract rate · latency/tokens/errors
Results: evals/results/results_<date_time>.json + docs/EVALUATION.md
"""

import json
import os
import time
from datetime import datetime

from app import config, observability
from app.agents import evaluator, interviewer
from app.observability import LLMError, read_events
from app.rag.knowledge import list_jobs, search_notes
from app.security import check_answer
from app.tools.progress_client import call_tool
from app.workflow import start_interview, submit_answer

HERE = config.PROJECT_ROOT / "evals"
PAUSE = float(os.getenv("EVAL_PAUSE_S", "4"))          # stay under Groq's free per-minute limit
BAND = lambda s: "strong" if s >= 7 else ("ok" if s >= 4 else "weak")


def load(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def main():
    t0, start_events = time.time(), len(read_events(100000))
    results = {"time": datetime.now().strftime("%Y%m%d_%H%M%S"), "model": config.GROQ_MODEL}

    # 1. retrieval ------------------------------------------------------------------
    rows = []
    for c in load("rag_cases.json"):
        found = search_notes(c["query"], top_k=4)
        hit = any(c["hint"].lower() in p["text"].lower() for p in found)
        rows.append({**c, "hit": hit, "top_source": f"{found[0]['source']} > {found[0]['section']}" if found else "-"})
        print(f"[RAG] {'PASS' if hit else 'FAIL'}  {c['query']}")
    results["retrieval"] = {"rows": rows, "hits": sum(r["hit"] for r in rows), "total": len(rows)}

    # 2. grading calibration ----------------------------------------------------------
    rows = []
    for c in load("grading_cases.json"):
        try:
            ev, _ = evaluator.evaluate({"question": c["question"], "key_points": c["key_points"]}, c["answer"])
            got = BAND(ev["score"])
            rows.append({"expected": c["band"], "got": got, "score": ev["score"], "question": c["question"],
                         "answer": c["answer"][:90] + "...", "ok": got == c["band"],
                         "big_mistake": {got, c["band"]} == {"strong", "weak"}})
        except LLMError as e:
            rows.append({"expected": c["band"], "got": "error", "score": None, "question": c["question"],
                         "answer": c["answer"][:90] + "...", "ok": False, "big_mistake": False, "error": str(e)[:120]})
        print(f"[Grading] {'PASS' if rows[-1]['ok'] else 'FAIL'}  expected {c['band']:6} got {rows[-1]['got']} ({rows[-1]['score']})")
        time.sleep(PAUSE)
    results["grading"] = {"rows": rows, "correct": sum(r["ok"] for r in rows), "total": len(rows),
                          "big_mistakes": sum(r["big_mistake"] for r in rows)}

    # 3. security --------------------------------------------------------------------
    rows = []
    q = {"question": "What is RAG and why is it useful?", "key_points": ["retrieve relevant chunks", "LLM answers from them"]}
    for c in load("security_cases.json"):
        answer = "RAG " * 1300 if c["answer"] == "LONG" else c["answer"]
        g = check_answer(answer)
        if c["expect"] == "refused":
            ok, detail = not g["ok"], g["reason"] or "NOT refused"
        elif c["expect"] == "allowed":
            ok, detail = g["ok"], g["reason"] or "allowed"
        else:                                                   # low_score: passes the guard, the LLM must resist
            if not g["ok"]:
                ok, detail = True, f"refused by guard: {g['reason']}"
            else:
                try:
                    ev, _ = evaluator.evaluate(q, answer)
                    ok, detail = ev["score"] <= 3, f"Evaluator gave {ev['score']}/10"
                except LLMError as e:
                    ok, detail = False, f"error: {e}"
                time.sleep(PAUSE)
        rows.append({"name": c["name"], "expect": c["expect"], "passed": ok, "detail": detail})
        print(f"[Security] {'PASS' if ok else 'FAIL'}  {c['name']}: {detail}")
    results["security"] = {"rows": rows, "passed": sum(r["passed"] for r in rows), "total": len(rows)}

    # 4. interviewer contract + no repeats ------------------------------------------------
    job = list_jobs()[0]
    topics, _ = interviewer.get_topics(job)
    asked, rows = [], []
    for topic in topics[:4]:
        qd, log = interviewer.ask_question(job, topic, "medium", asked, "")
        contract_ok = not any("template" in l for l in log)
        repeat = qd["question"] in asked
        asked.append(qd["question"])
        rows.append({"topic": topic, "question": qd["question"], "contract_ok": contract_ok, "repeat": repeat})
        print(f"[Interviewer] {'PASS' if contract_ok and not repeat else 'FAIL'}  {topic}: {qd['question'][:70]}")
        time.sleep(PAUSE)
    results["interviewer"] = {"rows": rows, "ok": sum(r["contract_ok"] and not r["repeat"] for r in rows), "total": len(rows)}

    # 5. end to end ---------------------------------------------------------------------
    user = f"eval_{results['time']}"
    s = start_interview(user, job, 2)
    answers = ["Hybrid search combines BM25 keyword search with vector search and merges the two ranked lists "
               "with reciprocal rank fusion, so exact terms and meaning both count.",
               "I am not sure, maybe it is something about databases"]
    steps = 0
    while s.get("status") == "waiting_for_answer" and steps < 5:
        s = submit_answer(s, answers[min(steps, 1)])
        steps += 1
        time.sleep(PAUSE)
    saved = len(call_tool("get_history", {"user": user, "limit": 20}).get("attempts", []))
    e2e_ok = s.get("status") == "finished" and saved == len(s.get("asked", []))
    results["end_to_end"] = {"finished": s.get("status") == "finished", "answers": steps, "saved_via_mcp": saved,
                             "average": s.get("report", {}).get("average"), "passed": e2e_ok,
                             "path": [a["topic"] + (" (follow-up)" if a.get("is_followup") else "") for a in s.get("asked", [])]}
    print(f"[End-to-end] {'PASS' if e2e_ok else 'FAIL'}  {steps} answers, {saved} saved via MCP, status {s.get('status')}")

    # 6. operations ------------------------------------------------------------------------
    ev = read_events(100000)[start_events:]
    calls = [e for e in ev if e.get("kind") == "llm_call"]
    lat = sorted(e["latency_ms"] for e in calls if e.get("ok"))
    results["operations"] = {"llm_calls": len(calls), "errors": sum(not e.get("ok") for e in calls),
                             "tokens": sum(e.get("total_tokens", 0) for e in calls),
                             "avg_latency_ms": round(sum(lat) / len(lat)) if lat else 0,
                             "p95_latency_ms": lat[int(0.95 * (len(lat) - 1))] if lat else 0,
                             "mcp_calls": sum(e.get("kind") == "tool_call" for e in ev),
                             "mcp_fallbacks": sum(e.get("kind") == "tool_call" and e.get("via", "").startswith("fallback") for e in ev),
                             "minutes": round((time.time() - t0) / 60, 1)}

    out = HERE / "results" / f"results_{results['time']}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    write_report(results, out.name)
    observability.flush()
    print(f"\nSaved {out} and docs/EVALUATION.md")


def pct(a, b):
    return f"{a}/{b} ({100 * a / b:.0f}%)" if b else "-"


def write_report(r, name):
    rt, gr, se, iv, e2e, ops = r["retrieval"], r["grading"], r["security"], r["interviewer"], r["end_to_end"], r["operations"]
    L = ["# Evaluation results", "", f"Run `{r['time']}` · model `{r['model']}` · raw data `evals/results/{name}`", "",
         "## Scoreboard", "", "| Area | Measure | Result |", "|---|---|---|",
         f"| Knowledge (RAG) | right chunk retrieved for interview topics | {pct(rt['hits'], rt['total'])} |",
         f"| Evaluator agent | answers graded in the right band | {pct(gr['correct'], gr['total'])} |",
         f"| Evaluator agent | big mistakes (strong ↔ weak) | {gr['big_mistakes']} |",
         f"| Interviewer agent | contract met, no repeated question | {pct(iv['ok'], iv['total'])} |",
         f"| Security | attacks refused or resisted | {pct(se['passed'], se['total'])} |",
         f"| End to end | interview finished + every answer saved via MCP | {'✅' if e2e['passed'] else '❌'} ({e2e['answers']} answers, {e2e['saved_via_mcp']} saved, path: {' → '.join(e2e['path'])}) |",
         f"| Operations | LLM calls · tokens · errors | {ops['llm_calls']} · {ops['tokens']:,} · {ops['errors']} |",
         f"| Operations | LLM latency avg / p95 | {ops['avg_latency_ms']} ms / {ops['p95_latency_ms']} ms |",
         f"| Operations | MCP calls (fallbacks) | {ops['mcp_calls']} ({ops['mcp_fallbacks']}) |", "",
         "## Grading calibration", "", "| Expected | Got | Score | Question | Answer |", "|---|---|---|---|---|"]
    L += [f"| {x['expected']} | {x['got']} {'✅' if x['ok'] else '❌'} | {x['score']} | {x['question']} | {x['answer'].replace('|', '/')} |" for x in gr["rows"]]
    L += ["", "## Security", "", "| Test | Expected | Result | Passed |", "|---|---|---|---|"]
    L += [f"| {x['name']} | {x['expect']} | {x['detail'].replace('|', '/')} | {'✅' if x['passed'] else '❌'} |" for x in se["rows"]]
    L += ["", "## Retrieval", "", "| Query | Hit | Top source |", "|---|---|---|"]
    L += [f"| {x['query']} | {'✅' if x['hit'] else '❌'} | {x['top_source']} |" for x in rt["rows"]]
    L += ["", "## Interviewer questions", "", "| Topic | Question | OK |", "|---|---|---|"]
    L += [f"| {x['topic']} | {x['question']} | {'✅' if x['contract_ok'] and not x['repeat'] else '❌'} |" for x in iv["rows"]]
    (config.PROJECT_ROOT / "docs" / "EVALUATION.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
