"""
compare.py — the Day 5 BEFORE vs AFTER test.

Runs the SAME questions (tests/test_questions.json) through:
    BASIC  = Day 4 retrieval: vector search only
    HYBRID = Day 5 retrieval: vector search + BM25 keyword search, fused with RRF
Everything else is identical: same chunks, same embeddings, same top K, same
MIN_SCORE, same LLM and prompt. So any difference comes from retrieval alone.

Each question is embedded ONCE and that same vector is used by both versions.

How a question is scored
  - "hint" = words that appear only in the chunk that holds the answer.
  - rank   = position of that chunk in the retrieved list (1 = top, none = missed).
  Retrieval:  Hit@1 (answer chunk ranked first), Hit@K (anywhere in top K),
              MRR   (mean reciprocal rank: 1/rank, averaged; 1.0 = always first)
  Answer:     contains the key fact ("expect"), and for out-of-scope questions,
              says "I don't know".

Run:
    python compare.py                    # full test (retrieval + answers)
    python compare.py --retrieval-only   # quicker: no LLM calls
Writes docs/COMPARISON.md and docs/comparison_results.json
"""

import json
import sys
import time

from rag import config
from rag.embedder import embed_query
from rag.pipeline import ask, load_bm25, load_index
from rag.retriever import retrieve

TESTS = config.PROJECT_ROOT / "tests" / "test_questions.json"
REPORT = config.PROJECT_ROOT / "docs" / "COMPARISON.md"
RAW = config.PROJECT_ROOT / "docs" / "comparison_results.json"
MODES = ["basic", "hybrid"]


def hints_of(test):
    h = test["hint"]
    return [] if h is None else ([h] if isinstance(h, str) else h)


def answer_rank(retrieved, hints):
    for r in retrieved:
        if any(h.lower() in r.chunk.text.lower() for h in hints):
            return r.number
    return None


def one_line(text, limit=150):
    text = " ".join(str(text).split()).replace("|", "/")
    return text if len(text) <= limit else text[:limit] + "..."


def pct(x):
    return f"{100 * x:.0f}%"


def main():
    with_answers = "--retrieval-only" not in sys.argv
    store = load_index()
    bm25 = load_bm25(store)
    tests = json.loads(TESTS.read_text(encoding="utf-8"))
    k = config.TOP_K
    rows = []

    for i, test in enumerate(tests, 1):
        q, hints = test["question"], hints_of(test)
        qv = embed_query(q)                       # embedded once, shared by both versions
        row = {"n": i, "question": q, "type": test["type"], "expect": test["expect"]}
        for mode in MODES:
            if with_answers:
                res = ask(store, q, mode=mode, bm25=bm25, query_vector=qv)
                retrieved, answer, is_idk, err = res.retrieved, res.answer, res.is_idk, res.error
                time.sleep(2)                     # stay under the free-tier rate limits
            else:
                retrieved = retrieve(store, q, k, config.MIN_SCORE, mode=mode, bm25=bm25, query_vector=qv)
                answer, is_idk, err = None, not retrieved, None
            rank = answer_rank(retrieved, hints) if hints else None
            row[mode] = {
                "rank": rank,
                "top": [{"id": r.chunk.id, "section": r.chunk.section, "score": round(r.score, 4),
                         "vector_rank": r.vector_rank, "keyword_rank": r.keyword_rank} for r in retrieved],
                "answer": answer,
                "idk": is_idk,
                "error": err,
                "fact_ok": (bool(answer) and not is_idk and test["expect"].lower() in answer.lower())
                           if (hints and answer is not None) else None,
            }
        b, h = row["basic"]["rank"], row["hybrid"]["rank"]
        print(f"[{i:2}] {test['type']:<12} basic rank={b}  hybrid rank={h}  | {q}")
        rows.append(row)

    # ---------------------------------------------------------------- metrics ---
    def metrics(mode, subset):
        ranks = [r[mode]["rank"] for r in subset]
        n = len(subset) or 1
        return {
            "hit1": sum(1 for x in ranks if x == 1) / n,
            "hitk": sum(1 for x in ranks if x is not None) / n,
            "mrr": sum(1 / x for x in ranks if x) / n,
        }

    in_scope = [r for r in rows if r["type"] != "out of scope"]
    out_scope = [r for r in rows if r["type"] == "out of scope"]
    M = {m: metrics(m, in_scope) for m in MODES}
    by_type = {t: {m: metrics(m, [r for r in in_scope if r["type"] == t]) for m in MODES}
               for t in ("exact term", "paraphrase")}

    def answer_stats(mode):
        if not with_answers:
            return None, None
        facts = sum(1 for r in in_scope if r[mode]["fact_ok"]) / (len(in_scope) or 1)
        idk = sum(1 for r in out_scope if r[mode]["idk"]) / (len(out_scope) or 1)
        return facts, idk

    A = {m: answer_stats(m) for m in MODES}

    # ---------------------------------------------------------------- report ----
    def change(b, h, higher_is_better=True):
        if abs(h - b) < 1e-9:
            return "same"
        return ("+" if h > b else "") + f"{100 * (h - b):.0f} pts"

    lines = [
        "# Day 5: Basic RAG vs Hybrid RAG (before / after)",
        "",
        f"Generated by `python compare.py{'' if with_answers else ' --retrieval-only'}` · "
        f"{len(store)} chunks from {len(store.sources())} documents · embeddings `{config.EMBEDDING_MODEL}` · "
        f"LLM `{config.GROQ_MODEL}` · top K = {k} · MIN_SCORE = {config.MIN_SCORE}",
        "",
        "**The only difference between the two versions is retrieval:** BASIC = vector search only (Day 4); "
        "HYBRID = vector search + BM25 keyword search, fused with Reciprocal Rank Fusion (Day 5). "
        "Same questions, same chunks, same question vectors, same prompt and LLM.",
        "",
        f"## Results ({len(in_scope)} questions with an answer in the notes, {len(out_scope)} without)",
        "",
        "| Metric | Basic (before) | Hybrid (after) | Change |",
        "|---|---|---|---|",
        f"| Hit@1: answer chunk ranked first | {pct(M['basic']['hit1'])} | {pct(M['hybrid']['hit1'])} | {change(M['basic']['hit1'], M['hybrid']['hit1'])} |",
        f"| Hit@{k}: answer chunk in the top {k} | {pct(M['basic']['hitk'])} | {pct(M['hybrid']['hitk'])} | {change(M['basic']['hitk'], M['hybrid']['hitk'])} |",
        f"| MRR (1.00 = always first) | {M['basic']['mrr']:.2f} | {M['hybrid']['mrr']:.2f} | {M['hybrid']['mrr'] - M['basic']['mrr']:+.2f} |",
    ]
    if with_answers:
        lines += [
            f"| Answer contains the key fact | {pct(A['basic'][0])} | {pct(A['hybrid'][0])} | {change(A['basic'][0], A['hybrid'][0])} |",
            f"| Out-of-scope questions answered \"I don't know\" | {pct(A['basic'][1])} | {pct(A['hybrid'][1])} | {change(A['basic'][1], A['hybrid'][1])} |",
        ]
    lines += ["", "### By question type (Hit@1)", "", "| Type | Basic | Hybrid |", "|---|---|---|"]
    for t, v in by_type.items():
        lines.append(f"| {t} | {pct(v['basic']['hit1'])} | {pct(v['hybrid']['hit1'])} |")

    lines += ["", "## Every question", "",
              "Rank = position of the chunk that holds the answer (1 = top, miss = not retrieved).", "",
              "| # | Type | Question | Basic rank | Hybrid rank | Result |", "|---|---|---|---|---|---|"]
    for r in rows:
        b, h = r["basic"]["rank"], r["hybrid"]["rank"]
        if r["type"] == "out of scope":
            res = "n/a" if not with_answers else \
                f"basic {'IDK ✅' if r['basic']['idk'] else 'answered ❌'} · hybrid {'IDK ✅' if r['hybrid']['idk'] else 'answered ❌'}"
            lines.append(f"| {r['n']} | {r['type']} | {one_line(r['question'], 70)} | – | – | {res} |")
            continue
        bv, hv = (b or 99), (h or 99)
        res = "better ✅" if hv < bv else ("worse ⚠️" if hv > bv else "same")
        lines.append(f"| {r['n']} | {r['type']} | {one_line(r['question'], 70)} | {b or 'miss'} | {h or 'miss'} | {res} |")

    # examples: biggest improvements, plus any that got worse (honest evaluation)
    def gain(r):
        return (r["basic"]["rank"] or 99) - (r["hybrid"]["rank"] or 99)
    better = sorted([r for r in in_scope if gain(r) > 0], key=gain, reverse=True)[:3]
    worse = [r for r in in_scope if gain(r) < 0]

    def example(r):
        out = [f"### Q{r['n']}: {r['question']}", ""]
        for mode in MODES:
            x = r[mode]
            top = ", ".join(
                f"{t['id']} ({'RRF ' + str(t['score']) + ', vector #' + str(t['vector_rank']) + ', keyword #' + str(t['keyword_rank']) if mode == 'hybrid' else 'cosine ' + str(t['score'])})"
                for t in x["top"][:3]) or "nothing above MIN_SCORE"
            out.append(f"- **{mode.upper()}**: answer chunk at rank **{x['rank'] or 'miss'}** · top 3: {top}")
            if x["answer"] is not None:
                out.append(f"    - Answer: {one_line(x['answer'], 300)}")
        out.append("")
        return out

    lines += ["", "## Examples where hybrid search helped", ""]
    lines += sum((example(r) for r in better), []) or ["No question improved in this run.", ""]
    lines += ["## Examples where hybrid search got worse", ""]
    lines += sum((example(r) for r in worse), []) or ["None: no question got a worse rank.", ""]

    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    RAW.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")

    print()
    print(f"                Basic   Hybrid")
    print(f"Hit@1           {pct(M['basic']['hit1']):>5}   {pct(M['hybrid']['hit1']):>5}")
    print(f"Hit@{k}           {pct(M['basic']['hitk']):>5}   {pct(M['hybrid']['hitk']):>5}")
    print(f"MRR             {M['basic']['mrr']:5.2f}   {M['hybrid']['mrr']:5.2f}")
    if with_answers:
        print(f"Key fact        {pct(A['basic'][0]):>5}   {pct(A['hybrid'][0]):>5}")
        print(f"I don't know    {pct(A['basic'][1]):>5}   {pct(A['hybrid'][1]):>5}")
    print(f"\nReport saved to {REPORT}")


if __name__ == "__main__":
    main()
