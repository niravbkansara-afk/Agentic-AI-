"""
agents.py — the 4 specialised agents. Each one:
  * has ONE job (its system prompt says what it must and must NOT do)
  * may use only ITS tools
  * must hand over an OUTPUT CONTRACT (contracts.py), checked by code
  * catches its own failures and reports them in the state (never crashes)

  Researcher  -> finds 5 facts with sources        tool: rag_search (my notes)
  Analyst     -> trends / risks / opportunities    tool: calculator
  Writer      -> ~200-word summary                 tools: none
  Reviewer    -> PASS, or FAIL with reasons        tools: none
"""

import json
import re

from pydantic import ValidationError

import faults
import llm
from contracts import (MAX_WORDS, MIN_WORDS, AnalysisOutput, Calculation, ResearchOutput, Review, word_count)
from llm import LLMError, chat, chat_json, chat_tools, parse_json
from tools import CALCULATOR_SCHEMA, ToolError, calculator, rag_search

AGENT_TRIES = 2        # each agent gets 1 extra try if its output breaks the contract
ANALYST_STEPS = 6      # max tool-calling rounds for the Analyst
AUDIENCE = "a beginner AI intern (simple English)"
# Evaluation questions ("is X worth it?", "is A better than B?") need MEASURED evidence, so the
# Researcher always searches the results table first (a code rule, not just a prompt request).
EVALUATION_WORDS = ("worth", "better", "compare", "comparison", " vs", "versus", "improve", "effective", "faster", "worse")
EVIDENCE_QUERY = "results Hit@1 MRR basic vs hybrid before after"


def _facts_text(facts: list[dict]) -> str:
    return "\n".join(f"{f['id']}: {f['fact']}  (source: {f['source']})" for f in facts)


def _short_errors(e: ValidationError) -> str:
    return "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in e.errors()[:4])


# =================================================================== RESEARCHER ===
PLAN_PROMPT = """You are the RESEARCHER's planner. Write 2 or 3 short search queries (3-8 words each)
that would find facts in AI training notes to answer the question.
If the question compares, evaluates or asks "is it worth it", one query MUST look for measured
results and numbers (for example: "Hit@1 MRR basic vs hybrid results").
JSON format: {"queries": ["...", "..."]}"""

EXTRACT_PROMPT = """You are the RESEARCHER. Your only job: find facts and their sources.
Rules:
- Use ONLY the numbered passages. Copy facts faithfully; keep every number exactly as written.
- NEVER give opinions, advice or conclusions. Facts only.
- Pick the 5 facts most useful for the question. Each fact must say which passage it came from.
- If the passages contain measured results (numbers, percentages, scores), at least 2 of your
  facts MUST include those numbers, copied exactly.
- For a comparison, give BOTH sides of the same measure in one fact
  (e.g. "Hit@1: basic 65%, hybrid 76%"), so the before AND after are never separated.
- If the passages do not contain enough information about the question, set "enough" to false.
JSON format: {"enough": true, "facts": [{"fact": "...", "passage": 1}, ... exactly 5 items]}"""


def researcher(state: dict) -> dict:
    question = state["question"]
    log = []
    # 1) plan search queries (fallback: just use the question)
    try:
        queries = [str(q).strip() for q in chat_json(PLAN_PROMPT, question).get("queries", []) if str(q).strip()][:3]
    except LLMError as e:
        queries = []
        log.append(f"Researcher: planner failed ({e}), searching with the question itself")
    queries = queries or [question]
    if question not in queries:
        queries.append(question)
    if any(w in question.lower() for w in EVALUATION_WORDS):
        queries.insert(0, EVIDENCE_QUERY)          # evidence first, so it is never cut off
        log.append("Researcher: evaluation question → searching the measured results first")

    # 2) use the tool: hybrid RAG search over my notes
    passages, seen = [], set()
    try:
        for q in queries:
            for p in rag_search(q):
                if p["id"] not in seen:
                    seen.add(p["id"])
                    passages.append(p)
    except ToolError as e:
        return {"error": f"Researcher's search tool failed: {e}", "llm_calls": llm.calls,
                "log": log + [f"Researcher: search FAILED: {e}"]}
    passages = passages[:8]
    log.append(f"Researcher: searched {len(queries)} queries → {len(passages)} passages")
    if len(passages) < 2:
        return {"research_outcome": "no_data", "error": "", "llm_calls": llm.calls,
                "log": log + ["Researcher: not enough passages in my notes"]}

    # 3) extract exactly 5 facts; the SOURCE is filled in by code from the passage number (can't be invented)
    numbered = "\n\n".join(f"[{i}] ({p['source']} > {p['section']})\n{p['text']}" for i, p in enumerate(passages, 1))
    feedback, problem = "", ""
    for attempt in range(1, AGENT_TRIES + 1):
        try:
            data = chat_json(EXTRACT_PROMPT, f"Question: {question}\n\nPassages:\n{numbered}{feedback}")
            if data.get("enough") is False:
                return {"research_outcome": "no_data", "error": "", "llm_calls": llm.calls,
                        "log": log + ["Researcher: the notes do not cover this question"]}
            facts = []
            for i, f in enumerate(data.get("facts", []), 1):
                n = int(f.get("passage", 0))
                if not 1 <= n <= len(passages):
                    raise ValueError(f"fact {i} points to passage {n}, which does not exist")
                p = passages[n - 1]
                facts.append({"id": f"F{i}", "fact": str(f.get("fact", "")).strip(),
                              "source": f"{p['source']} > {p['section']}"})
            ResearchOutput(facts=facts)                                    # <- contract check
            log.append(f"Researcher: contract OK (5 facts with sources, try {attempt})")
            return {"facts": facts, "research_outcome": "ok", "error": "", "llm_calls": llm.calls, "log": log,
                    "handoffs": [f"Researcher → Analyst: {len(facts)} facts, each with a source"]}
        except ValidationError as e:
            problem = _short_errors(e)
        except (ValueError, TypeError) as e:
            problem = str(e)
        except LLMError as e:
            problem = str(e)
        log.append(f"Researcher: try {attempt} rejected: {problem}")
        feedback = f"\n\nYour last answer was rejected: {problem}. Follow the JSON format exactly, 5 facts."
    return {"error": f"Researcher could not meet its contract: {problem}", "llm_calls": llm.calls, "log": log}


# =================================================================== ANALYST ===
ANALYST_PROMPT = """You are the ANALYST. Your only job: find patterns in the facts you are given.
Rules:
- NEVER invent new facts. Every point must be backed by fact ids like "F2".
- Use the calculator tool for EVERY number you work out. Never do maths in your head.
- Only calculate MEANINGFUL things: the change between two values of the SAME measure
  (e.g. hybrid minus basic, and % change). Never average unrelated numbers.
- Only call something an "improvement" if a fact gives the before AND the after value.
- When you are finished, reply with ONE JSON object only:
{"trends": [{"point": "...", "fact_ids": ["F1"]}],
 "risks": [{"point": "...", "fact_ids": ["F3"]}],
 "opportunities": [{"point": "...", "fact_ids": ["F2", "F4"]}]}
1 to 3 items in each list. Write calculator results into the points (e.g. "MRR rose by 12.5%")."""


def analyst(state: dict) -> dict:
    facts = state["facts"]
    valid_ids = {f["id"] for f in facts}
    messages = [{"role": "system", "content": ANALYST_PROMPT},
                {"role": "user", "content": f"Question: {state['question']}\n\nFacts:\n{_facts_text(facts)}"}]
    calcs, log, rejected, nudged = [], [], 0, False
    facts_have_numbers = len(re.findall(r"\d+(?:\.\d+)?\s*%|\b0\.\d+\b|\b\d{2,}\b", " ".join(f["fact"] for f in facts))) >= 2
    try:
        for step in range(1, ANALYST_STEPS + 1):
            msg = chat_tools(messages, [CALCULATOR_SCHEMA])
            if msg.tool_calls:                                   # the agent asks to use its tool
                messages.append({"role": "assistant", "content": msg.content or "", "tool_calls": [
                    {"id": tc.id, "type": "function",
                     "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                    for tc in msg.tool_calls]})
                for tc in msg.tool_calls:
                    try:
                        expr = str(json.loads(tc.function.arguments or "{}").get("expression", ""))
                    except json.JSONDecodeError:
                        expr = ""
                    result = calculator(expr) if tc.function.name == "calculator" else "error: unknown tool"
                    calcs.append({"expression": expr, "result": result})
                    log.append(f"Analyst: calculator({expr}) = {result}")
                    messages.append({"role": "tool", "tool_call_id": tc.id, "content": result})
                continue
            # no tool call -> this should be the final JSON: check the contract
            try:
                data = parse_json(msg.content or "")
                analysis = AnalysisOutput(**{k: data.get(k, []) for k in ("trends", "risks", "opportunities")},
                                          calculations=[Calculation(**c) for c in calcs])
                bad = {i for part in (analysis.trends, analysis.risks, analysis.opportunities)
                       for x in part for i in x.fact_ids} - valid_ids
                if bad:
                    raise ValueError(f"uses fact ids that do not exist: {sorted(bad)} (invented facts)")
            except (LLMError, ValidationError, ValueError, TypeError) as e:
                rejected += 1
                problem = _short_errors(e) if isinstance(e, ValidationError) else str(e)
                log.append(f"Analyst: output rejected: {problem}")
                if rejected >= AGENT_TRIES:
                    raise LLMError(f"contract broken twice: {problem}")
                messages += [{"role": "assistant", "content": msg.content or ""},
                             {"role": "user", "content": f"That broke the contract: {problem}. Reply with the JSON only."}]
                continue
            if not calcs and facts_have_numbers and not nudged:      # tool rule: numbers -> calculator
                nudged = True
                log.append("Analyst: sent back once: the facts have numbers but no calculator was used")
                messages += [{"role": "assistant", "content": msg.content or ""},
                             {"role": "user", "content": "The facts contain numbers. Use the calculator tool to work "
                              "out the changes (difference and % change), then reply with the final JSON."}]
                continue
            if not calcs and facts_have_numbers:
                log.append("Analyst: WARNING: still no calculator use after being reminded")
            out = analysis.model_dump()
            log.append(f"Analyst: contract OK ({len(out['trends'])} trends, {len(out['risks'])} risks, "
                       f"{len(out['opportunities'])} opportunities, {len(calcs)} calculations)")
            return {"analysis": out, "error": "", "llm_calls": llm.calls, "log": log,
                    "handoffs": ["Analyst → Writer: facts + trends/risks/opportunities JSON + calculator results"]}
        raise LLMError(f"no final answer within {ANALYST_STEPS} steps")
    except LLMError as e:
        return {"error": f"Analyst failed: {e}", "llm_calls": llm.calls, "log": log + [f"Analyst: FAILED: {e}"]}


# =================================================================== WRITER ===
WRITER_PROMPT = f"""You are the WRITER. Your only job: explain the findings clearly for {AUDIENCE}.
Rules:
- About 200 words ({MIN_WORDS} to {MAX_WORDS}). One title line, then short paragraphs.
- Use ONLY the facts and the analysis you are given. No new facts, no new numbers.
- Copy numbers exactly. Cite the facts you use like [F1] or [F2][F4].
- End with one line starting "Bottom line:"."""


def writer(state: dict) -> dict:
    draft_no = state.get("drafts", 0) + 1
    user = (f"Question: {state['question']}\n\nFacts:\n{_facts_text(state['facts'])}\n\n"
            f"Analysis (JSON):\n{json.dumps(state['analysis'], indent=1)}")
    review = state.get("review")
    if review and review["verdict"] == "FAIL":
        user += ("\n\nYour previous draft FAILED review for these reasons. Fix every one:\n- "
                 + "\n- ".join(review["reasons"]) + f"\n\nPrevious draft:\n{state['summary']}")
    log = []
    for attempt in range(1, AGENT_TRIES + 1):          # empty/failed reply -> try once more
        try:
            summary = chat(WRITER_PROMPT, user, temperature=0.4, max_tokens=4000)
            break
        except LLMError as e:
            last_error = str(e)
            log.append(f"Writer: draft {draft_no} try {attempt} FAILED: {e}")
    else:
        return {"drafts": draft_no, "error": f"Writer failed twice: {last_error}", "llm_calls": llm.calls, "log": log}
    if faults.active("draft") and draft_no == 1:              # demo switch: make draft 1 too short on purpose
        summary = " ".join(summary.split()[:60])
    return {"summary": summary, "drafts": draft_no, "error": "", "llm_calls": llm.calls,
            "log": log + [f"Writer: draft {draft_no} written ({word_count(summary)} words)"],
            "handoffs": [f"Writer → Reviewer: draft {draft_no} + the facts and analysis to check it against"]}


# =================================================================== REVIEWER ===
REVIEW_PROMPT = """You are the REVIEWER. Your only job: check every claim in the draft against the facts
and the analysis. You do not rewrite anything.
FAIL if: a claim is not supported by the facts/analysis, a number differs from the facts or the
calculator results, a fact is cited wrongly, or the text is unclear for a beginner.
Be strict about CONCLUSIONS: words like "improvement", "better", "worse", "clear gain" need facts
with values for BOTH sides of the comparison. A conclusion that goes beyond the facts is a FAIL.
Otherwise PASS. Give short, specific reasons for a FAIL.
JSON format: {"verdict": "PASS"} or {"verdict": "FAIL", "reasons": ["...", "..."]}"""


def reviewer(state: dict) -> dict:
    summary = state["summary"]
    n = word_count(summary)
    # 1) quick code checks (free, no LLM needed)
    problems = []
    if not MIN_WORDS <= n <= MAX_WORDS:
        problems.append(f"length is {n} words; it must be {MIN_WORDS}-{MAX_WORDS} (about 200)")
    cited = set(re.findall(r"F\d+", summary))
    valid = {f["id"] for f in state["facts"]}
    if not cited:
        problems.append("no fact is cited; cite like [F1]")
    elif cited - valid:
        problems.append(f"cites facts that do not exist: {sorted(cited - valid)}")
    if problems:
        review = Review(verdict="FAIL", reasons=problems).model_dump()
        return {"review": review, "error": "", "llm_calls": llm.calls,
                "log": [f"Reviewer: FAIL (code checks): {'; '.join(problems)}"],
                "handoffs": ["Reviewer → Writer: FAIL + reasons"]}
    # 2) the LLM checks the claims against the facts
    try:
        data = chat_json(REVIEW_PROMPT, f"Facts:\n{_facts_text(state['facts'])}\n\nAnalysis:\n"
                                        f"{json.dumps(state['analysis'], indent=1)}\n\nDraft:\n{summary}")
        review = Review(verdict=str(data.get("verdict", "")).upper(), reasons=data.get("reasons") or []).model_dump()
    except (LLMError, ValidationError) as e:
        problem = _short_errors(e) if isinstance(e, ValidationError) else str(e)
        return {"error": f"Reviewer failed: {problem}", "llm_calls": llm.calls,
                "log": [f"Reviewer: FAILED to review: {problem}"]}
    line = "PASS" if review["verdict"] == "PASS" else "FAIL: " + "; ".join(review["reasons"])
    return {"review": review, "error": "", "llm_calls": llm.calls, "log": [f"Reviewer: {line}"],
            "handoffs": ["Reviewer → Publisher: PASS" if review["verdict"] == "PASS" else "Reviewer → Writer: FAIL + reasons"]}
