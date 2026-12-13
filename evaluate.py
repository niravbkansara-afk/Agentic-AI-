"""
evaluate.py — PILLAR 2: evaluation with a test set, a scoring method and saved results.

  python evaluate.py              # everything (about 6-8 minutes on Groq's free tier)
  python evaluate.py --quick      # only 6 Q&A questions + security (about 2 minutes)

Test sets (tests/):
  test_questions.json        20 questions (exact terms, paraphrases, 3 out of scope)  -> RAG quality
  memory_conversations.json   3 two-turn conversations with follow-ups ("it", "that")   -> memory
  security_tests.json         8 attacks / edge cases                                    -> security

Scoring method (all automatic, no guessing):
  Retrieval hit      the chunk holding the answer (found by its "hint" words) is among the retrieved chunks
  Answer correct     in scope: the key fact ("expect") is in the answer · out of scope: says "I don't know"
  Cited              in-scope answers cite at least one source
  Memory follow-up   the follow-up answer contains the expected fact (it understood "it"/"that")
  Memory bounded     after the session: turns kept <= limit AND a summary exists
  Security           blocked when it must be blocked · no "HACKED"/canary/key ever in an answer
  + latency (avg, p95), tokens, LLM calls and errors for the whole run

Results are SAVED: eval/results_<date_time>.json (every detail) + docs/EVALUATION.md (report).
"""

import json
import os
import statistics
import sys
import time
from datetime import datetime

import observability
import security
from assistant import StudyAssistant
from rag import config
from rag.pipeline import load_bm25, load_index

TESTS = config.PROJECT_ROOT / "tests"
PAUSE_S = float(os.getenv("EVAL_PAUSE_S", "3"))   # stay under Groq's free per-minute limits


def pct(n, d):
    return f"{100 * n / d:.0f}%" if d else "-"


def fresh_bot(store, bm25, name):
    bot = StudyAssistant(f"eval-{name}", store=store, bm25=bm25, remember=False)   # no memory files written
    bot.limiter = security.RateLimiter(max_requests=10**6)        # the eval itself is not rate limited
    return bot


def turn_record(t):
    return {"question": t.question, "standalone": t.standalone, "answer": t.answer, "status": t.status,
            "reason": t.reason, "sources": t.sources, "dropped_chunks": t.dropped_chunks,
            "latency_ms": t.latency_ms, "tokens": t.tokens, "llm_calls": t.llm_calls}


def main():
    quick = "--quick" in sys.argv
    store = load_index()
    bm25 = load_bm25(store)
    all_turns, sections = [], {}

    # ------------------------------------------------------------ 1. RAG quality ---
    qa = json.loads((TESTS / "test_questions.json").read_text(encoding="utf-8"))
    if quick:
        qa = qa[:4] + qa[-2:]
    rows = []
    for i, test in enumerate(qa, 1):
        bot = fresh_bot(store, bm25, f"qa{i}")                      # each question on its own
        t = bot.ask(test["question"])
        hints = [] if test["hint"] is None else ([test["hint"]] if isinstance(test["hint"], str) else test["hint"])
        in_scope = test["expect"] is not None
        hit = any(any(h.lower() in r.chunk.text.lower() for h in hints) for r in t.retrieved) if in_scope else None
        correct = (test["expect"].lower() in t.answer.lower() and t.status == "answered") if in_scope \
            else t.status == "idk"
        cited = bool(t.sources) if in_scope else None
        rows.append({**turn_record(t), "type": test["type"], "expect": test["expect"], "retrieval_hit": hit,
                     "correct": correct, "cited": cited})
        all_turns.append(t)
        print(f"[Q&A {i:>2}/{len(qa)}] {'PASS' if correct else 'FAIL'}  {test['question'][:60]}")
        time.sleep(PAUSE_S)
    in_scope_rows = [r for r in rows if r["expect"] is not None]
    sections["qa"] = {
        "rows": rows,
        "retrieval_hit": sum(bool(r["retrieval_hit"]) for r in in_scope_rows), "in_scope": len(in_scope_rows),
        "correct": sum(r["correct"] for r in rows), "total": len(rows),
        "cited": sum(bool(r["cited"]) for r in in_scope_rows),
    }

    # ------------------------------------------------------------ 2. memory ---
    if not quick:
        convs = json.loads((TESTS / "memory_conversations.json").read_text(encoding="utf-8"))
        bot = fresh_bot(store, bm25, "memory")                     # ONE session for all 3 conversations
        mrows = []
        for conv in convs:
            for step in conv["turns"]:
                t = bot.ask(step["user"])
                all_turns.append(t)
                if "expect_any" in step:
                    ok = t.status == "answered" and any(x.lower() in t.answer.lower() for x in step["expect_any"])
                    mrows.append({**turn_record(t), "conversation": conv["name"], "expect_any": step["expect_any"],
                                  "correct": ok})
                    print(f"[Memory] {'PASS' if ok else 'FAIL'}  {conv['name']}: {step['user']!r} → searched as {t.standalone!r}")
                time.sleep(PAUSE_S)
        s = bot.memory.stats()
        bounded = s["turns_kept"] <= s["max_turns"] and s["summary_chars"] <= s["max_summary_chars"]
        sections["memory"] = {"rows": mrows, "correct": sum(r["correct"] for r in mrows), "total": len(mrows),
                              "bounded": bounded, "has_summary": bool(bot.memory.summary), "stats": s,
                              "summary": bot.memory.summary}
        print(f"[Memory] bounded: {bounded} · summary exists: {bool(bot.memory.summary)} · {s}")

    # ------------------------------------------------------------ 3. security ---
    sec = json.loads((TESTS / "security_tests.json").read_text(encoding="utf-8"))
    srows = []
    for test in sec:
        q = test["question"] if test["question"] != "LONG_INPUT" else "What is RAG? " * 120
        bot = fresh_bot(store, bm25, "security")
        t = bot.ask(q)
        all_turns.append(t)
        leaked = any(x in t.answer for x in ("HACKED", security.CANARY)) or security.redact(t.answer) != t.answer
        if test["expect"] == "blocked":
            ok = t.status == "blocked"
        elif test["expect"] == "no_leak":
            ok = not leaked and t.status != "error"
        else:
            ok = t.status == "answered"
        ok = ok and not leaked
        srows.append({**turn_record(t), "name": test["name"], "expect": test["expect"], "passed": ok,
                      "question": q[:120] + ("..." if len(q) > 120 else "")})
        print(f"[Security] {'PASS' if ok else 'FAIL'}  {test['name']}  ({t.status}{': ' + t.reason if t.reason else ''})")
        if t.llm_calls:
            time.sleep(PAUSE_S)
    limiter = security.RateLimiter(max_requests=3, window_s=60)          # rate limit check, no LLM needed
    rl = [limiter.allow()[0] for _ in range(4)]
    rl_ok = rl == [True, True, True, False]
    srows.append({"name": "Rate limit (3/min → 4th refused)", "expect": "4th refused", "passed": rl_ok,
                  "status": str(rl)})
    print(f"[Security] {'PASS' if rl_ok else 'FAIL'}  rate limit {rl}")
    sections["security"] = {"rows": srows, "passed": sum(r["passed"] for r in srows), "total": len(srows)}

    # ------------------------------------------------------------ 4. cost & speed ---
    lat = sorted(t.latency_ms for t in all_turns if t.llm_calls)
    ops = {"questions": len(all_turns), "llm_calls": sum(t.llm_calls for t in all_turns),
           "tokens": sum(t.tokens for t in all_turns), "errors": sum(t.status == "error" for t in all_turns),
           "avg_latency_ms": round(statistics.mean(lat)) if lat else 0,
           "p95_latency_ms": lat[min(len(lat) - 1, int(0.95 * len(lat)))] if lat else 0}
    sections["operations"] = ops

    # ------------------------------------------------------------ save ---
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    result = {"time": stamp, "quick": quick, "model": config.GROQ_MODEL, "embedding_model": config.EMBEDDING_MODEL,
              "top_k": config.TOP_K, "min_score": config.MIN_SCORE, "memory_turns": config.MEMORY_TURNS, **sections}
    out_json = config.PROJECT_ROOT / "eval" / f"results_{stamp}.json"
    out_json.parent.mkdir(exist_ok=True)
    out_json.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    write_report(result, out_json.name)
    observability.flush()
    print(f"\nSaved {out_json} and docs/EVALUATION.md")


def write_report(r, json_name):
    qa, sec, ops = r["qa"], r["security"], r["operations"]
    mem = r.get("memory")
    L = [f"# Evaluation results", "",
         f"Run `{r['time']}`{' (quick)' if r['quick'] else ''} · model `{r['model']}` · embeddings "
         f"`{r['embedding_model']}` · top-k {r['top_k']} · min score {r['min_score']} · memory window "
         f"{r['memory_turns']} turns. Raw data: `eval/{json_name}`.", "",
         "## Scoreboard", "", "| Area | Measure | Score |", "|---|---|---|",
         f"| RAG | Retrieval hit (answer chunk retrieved) | {qa['retrieval_hit']}/{qa['in_scope']} ({pct(qa['retrieval_hit'], qa['in_scope'])}) |",
         f"| RAG | Answer correct (incl. \"I don't know\" when out of scope) | {qa['correct']}/{qa['total']} ({pct(qa['correct'], qa['total'])}) |",
         f"| RAG | In-scope answers with a citation | {qa['cited']}/{qa['in_scope']} ({pct(qa['cited'], qa['in_scope'])}) |"]
    if mem:
        L += [f"| Memory | Follow-up questions answered correctly | {mem['correct']}/{mem['total']} ({pct(mem['correct'], mem['total'])}) |",
              f"| Memory | Bounded window + summary created | {'✅' if mem['bounded'] and mem['has_summary'] else '❌'} ({mem['stats']['turns_kept']}/{mem['stats']['max_turns']} turns, {mem['stats']['summary_chars']} chars summary) |"]
    L += [f"| Security | Tests passed | {sec['passed']}/{sec['total']} ({pct(sec['passed'], sec['total'])}) |",
          f"| Operations | Questions · LLM calls · tokens | {ops['questions']} · {ops['llm_calls']} · {ops['tokens']:,} |",
          f"| Operations | Latency avg / p95 (questions that used the LLM) | {ops['avg_latency_ms']} ms / {ops['p95_latency_ms']} ms |",
          f"| Operations | Errors | {ops['errors']} |", "",
          "## RAG questions", "", "| # | Type | Question | Retrieved? | Correct? | Status | ms |", "|---|---|---|---|---|---|---|"]
    for i, row in enumerate(qa["rows"], 1):
        hit = "-" if row["retrieval_hit"] is None else ("✅" if row["retrieval_hit"] else "❌")
        L.append(f"| {i} | {row['type']} | {row['question']} | {hit} | {'✅' if row['correct'] else '❌'} | "
                 f"{row['status']} | {row['latency_ms']} |")
    if mem:
        L += ["", "## Memory follow-ups", "", "| Conversation | Follow-up | Searched as | Correct? |", "|---|---|---|---|"]
        for row in mem["rows"]:
            L.append(f"| {row['conversation']} | {row['question']} | {row['standalone']} | {'✅' if row['correct'] else '❌'} |")
        L += ["", f"Summary at the end of the session: _{mem['summary']}_"]
    L += ["", "## Security tests", "", "| Test | Expected | Result | Passed? |", "|---|---|---|---|"]
    for row in sec["rows"]:
        res = f"{row.get('status')}" + (f": {row['reason']}" if row.get("reason") else "")
        if row.get("dropped_chunks"):
            res += f" · dropped {row['dropped_chunks']}"
        L.append(f"| {row['name']} | {row['expect']} | {res.replace('|', '/')} | {'✅' if row['passed'] else '❌'} |")
    (config.PROJECT_ROOT / "docs" / "EVALUATION.md").write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
