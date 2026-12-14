"""
main.py — INTERFACE layer: the Interview Coach web app.

    streamlit run app/main.py

Tabs:  🎤 Interview   ·   📈 My progress (long-term memory, via MCP)   ·   📊 Monitoring (latency, tokens, errors)
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))     # so "app" imports work under Streamlit

import pandas as pd
import streamlit as st

from app import config
from app.observability import read_events
from app.rag.knowledge import add_job, list_jobs
from app.security import RateLimiter
from app.tools.progress_client import call_tool
from app.workflow import start_interview, submit_answer

st.set_page_config(page_title="AI Interview Coach", page_icon="🎤", layout="wide")
st.title("🎤 AI Interview Coach")
st.caption("Interviews you for a job, grades every answer against your notes, coaches you, and remembers your weak areas.")

if not config.NOTES_INDEX.exists():
    st.error("No knowledge index yet. Run `python ingest.py` first.")
    st.stop()

ss = st.session_state
ss.setdefault("state", None)
ss.setdefault("limiter", RateLimiter())

# ------------------------------------------------------------------ sidebar ---
with st.sidebar:
    st.header("👤 Candidate")
    user = st.text_input("Your name (progress is saved per name)", "nk").strip() or "guest"
    jobs = list_jobs()
    job = st.selectbox("Job", jobs, format_func=lambda j: j.replace("_", " ").title())
    n_q = st.slider("Main questions", 1, config.MAX_QUESTIONS, 3)
    if st.button("▶️ Start new interview", type="primary", use_container_width=True):
        with st.spinner("Reading the job description and your past weak areas..."):
            ss.state = start_interview(user, job, n_q)
        st.rerun()

    with st.expander("➕ Add a real job description"):
        name = st.text_input("Job title", placeholder="e.g. Junior AI Engineer at XYZ")
        text = st.text_area("Paste the full job description", height=200)
        if st.button("Save and index"):
            try:
                with st.spinner("Indexing the job description..."):
                    new_id = add_job(name or "custom job", text)
                st.success(f"Added: {new_id}. Choose it above.")
                st.rerun()
            except ValueError as e:
                st.error(str(e))

    st.header("🧠 Weak areas (long-term)")
    try:
        weak = call_tool("get_weak_areas", {"user": user, "limit": 5})
        rows = weak.get("weak_areas", [])
        if rows:
            for w in rows:
                st.write(f"• **{w['topic']}**: avg {w['average']}/10 ({w['attempts']}×)")
        else:
            st.caption("None yet. They appear after graded answers below 6/10.")
        st.caption(f"via {weak.get('_via')}")
    except Exception as e:
        st.caption(f"unavailable ({type(e).__name__})")

    st.header("🔭 Observability")
    if config.LANGSMITH_ENABLED:
        st.success(f"LangSmith ON · project `{os.getenv('LANGSMITH_PROJECT', 'default')}`")
    else:
        st.warning("LangSmith OFF (set LANGSMITH_TRACING and LANGSMITH_API_KEY in .env)")


def score_card(turn: dict) -> None:
    ev, fb, flag = turn["evaluation"], turn["feedback"], turn.get("flag") or {}
    if ev["score"] is None:
        st.warning(fb["feedback"])
        return
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Score", f"{ev['score']}/10", ev["verdict"])
    c2.metric("Accuracy", ev["accuracy"])
    c3.metric("Completeness", ev["completeness"])
    c4.metric("Clarity", ev["clarity"])
    if flag:
        st.error(f"🛡️ Not graded by the AI: {flag['reason']}")
        return
    if ev["strengths"]:
        st.markdown("**✅ Strengths:** " + " · ".join(ev["strengths"]))
    if ev["gaps"]:
        st.markdown("**⚠️ Gaps:** " + " · ".join(ev["gaps"]))
    st.info(f"**Coach:** {fb['feedback']}")
    if fb.get("model_answer"):
        with st.expander("💡 Model answer (from your notes)"):
            st.write(fb["model_answer"])
            if fb.get("sources"):
                st.caption("Sources: " + " · ".join(fb["sources"]))


tab_i, tab_p, tab_m = st.tabs(["🎤 Interview", "📈 My progress", "📊 Monitoring"])

# ------------------------------------------------------------------ interview ---
with tab_i:
    s = ss.state
    if not s:
        st.info("Choose a job on the left and press **Start new interview**.")
    else:
        for i, t in enumerate(s.get("asked", []), 1):
            tag = "follow-up" if t.get("is_followup") else t.get("difficulty", "")
            with st.chat_message("assistant", avatar="🎤"):
                st.markdown(f"**Q{i} · {t['topic']} · {tag}**  \n{t['question']}")
            with st.chat_message("user"):
                st.write(t["answer"] or "_(empty)_")
            score_card(t)
            st.divider()

        if s.get("status") == "waiting_for_answer":
            q = s["current"]
            tag = "follow-up" if q.get("is_followup") else q["difficulty"]
            with st.chat_message("assistant", avatar="🎤"):
                st.markdown(f"**{q['topic']} · {tag}**  \n### {q['question']}")
            with st.form("answer", clear_on_submit=True):
                answer = st.text_area("Your answer (type it like you would say it)", height=150,
                                      max_chars=config.MAX_ANSWER_CHARS)
                if st.form_submit_button("Submit answer", type="primary"):
                    ok, wait = ss.limiter.allow()                       # backend limit
                    if not ok:
                        st.warning(f"Too fast: please wait {wait} seconds.")
                    else:
                        with st.spinner("Grading and coaching..."):
                            ss.state = submit_answer(s, answer)
                        st.rerun()
            with st.expander("🔍 What happened inside (workflow path)"):
                st.code("\n".join(s.get("log", [])))

        elif s.get("status") == "finished":
            r = s["report"]
            st.subheader("📋 Interview report")
            c1, c2, c3 = st.columns(3)
            c1.metric("Average", f"{r['average']}/10" if r["average"] is not None else "n/a")
            c2.metric("Strongest", f"{r['strongest'][0]}" if r["strongest"] else "-",
                      f"{r['strongest'][1]}/10" if r["strongest"] else None)
            c3.metric("Weakest", f"{r['weakest'][0]}" if r["weakest"] else "-",
                      f"{r['weakest'][1]}/10" if r["weakest"] else None, delta_color="inverse")
            if r["top_gaps"]:
                st.markdown("**Fix first:**\n" + "\n".join(f"- {g}" for g in r["top_gaps"]))
            st.markdown(f"**Practise next time:** {', '.join(r['practise_next']) or 'nothing weak yet 🎉'}")
            if r["note"]:
                st.warning(r["note"])
            with st.expander("🔍 Workflow path of the last step"):
                st.code("\n".join(s.get("log", [])))

# ------------------------------------------------------------------ progress ---
with tab_p:
    hist = call_tool("get_history", {"user": user, "limit": 20}).get("attempts", [])
    if not hist:
        st.info("No saved attempts yet.")
    else:
        df = pd.DataFrame(hist)
        st.subheader("Average score per topic")
        st.bar_chart(df.groupby("topic")["score"].mean().sort_values())
        st.subheader("Latest attempts")
        st.dataframe(df[["time", "topic", "score", "question", "gaps"]], use_container_width=True, hide_index=True)

# ------------------------------------------------------------------ monitoring ---
with tab_m:
    ev = read_events()
    calls = pd.DataFrame([e for e in ev if e.get("kind") == "llm_call"])
    tools = pd.DataFrame([e for e in ev if e.get("kind") == "tool_call"])
    if calls.empty:
        st.info("No calls logged yet.")
    else:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("LLM calls", len(calls))
        c2.metric("Avg latency", f"{calls['latency_ms'].mean():.0f} ms")
        c3.metric("Tokens", f"{int(calls.get('total_tokens', pd.Series([0])).fillna(0).sum()):,}")
        c4.metric("Errors", int((~calls['ok'].astype(bool)).sum()))
        st.subheader("Average latency per agent (ms)")
        st.bar_chart(calls.groupby("purpose")["latency_ms"].mean())
        cols = [c for c in ["time", "purpose", "latency_ms", "input_tokens", "output_tokens", "ok", "error"] if c in calls]
        st.subheader("LLM calls (latest first)")
        st.dataframe(calls[cols].iloc[::-1], use_container_width=True, hide_index=True)
    if not tools.empty:
        st.subheader("MCP tool calls")
        st.dataframe(tools.iloc[::-1], use_container_width=True, hide_index=True)
