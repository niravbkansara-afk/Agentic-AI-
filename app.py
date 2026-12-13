"""
app.py — the production study assistant as a web page.

  streamlit run app.py

Tabs: 💬 Chat (with memory)  ·  📊 Monitoring (latency, tokens, errors from logs/calls.jsonl)
Full traces: LangSmith (link in the sidebar when tracing is on).
"""

import os

import pandas as pd
import streamlit as st

from assistant import StudyAssistant
from observability import read_events
from rag import config

st.set_page_config(page_title="Study assistant (production)", page_icon="🛡️", layout="wide")
st.title("🛡️ Study assistant: production-ready")
st.caption("Day 9 · RAG over my notes + memory · evaluation · observability · security")

if not config.INDEX_PATH.exists():
    st.error("No index yet. Run `python ingest.py` first.")
    st.stop()

with st.sidebar:
    session = st.text_input("Session name (each has its own memory)", "default")
if st.session_state.get("session") != session:
    st.session_state.bot = StudyAssistant(session)
    st.session_state.session = session
    st.session_state.turns = []
bot: StudyAssistant = st.session_state.bot

with st.sidebar:
    st.header("🧠 Memory")
    s = bot.memory.stats()
    st.write(f"Short-term: **{s['turns_kept']} / {s['max_turns']}** turns kept word for word")
    st.write(f"Summary: **{s['summary_chars']} / {s['max_summary_chars']}** characters")
    st.info(bot.memory.summary or "(no summary yet: it starts after the window is full)")
    if st.button("🗑️ Forget this session"):
        bot.memory.clear()
        st.session_state.turns = []
        st.rerun()
    st.header("🔭 Observability")
    if config.LANGSMITH_ENABLED:
        st.success(f"LangSmith tracing ON · project `{os.getenv('LANGSMITH_PROJECT', 'default')}`")
        st.markdown("[Open LangSmith](https://smith.langchain.com)")
    else:
        st.warning("LangSmith tracing OFF (set LANGSMITH_TRACING=true and LANGSMITH_API_KEY in .env)")
    st.header("🛡️ Limits")
    st.caption(f"{config.RATE_LIMIT_PER_MIN} questions/min · max {config.MAX_QUESTION_CHARS} characters · "
               f"top-k ≤ {config.MAX_TOP_K} · {config.MAX_OUTPUT_TOKENS} output tokens · "
               f"{int(config.LLM_TIMEOUT_S)} s timeout")

chat_tab, monitor_tab = st.tabs(["💬 Chat", "📊 Monitoring"])

ICON = {"answered": "✅", "idk": "🤷", "blocked": "🛡️", "rate_limited": "⏳", "error": "❌"}

with chat_tab:
    for t in st.session_state.turns:
        with st.chat_message("user"):
            st.markdown(t.question)
        with st.chat_message("assistant"):
            st.markdown(t.answer)
            if t.sources:
                st.caption("Sources: " + " · ".join(t.sources))
            info = f"{ICON.get(t.status, '')} `{t.status}` · {t.latency_ms} ms · {t.tokens} tokens · {t.llm_calls} LLM calls"
            if t.standalone and t.standalone != t.question:
                info += f" · searched as: *{t.standalone}*"
            st.caption(info)
            if t.reason:
                st.warning(t.reason)
            if t.dropped_chunks:
                st.error(f"Security: dropped suspicious chunk(s): {', '.join(t.dropped_chunks)}")
            if t.memory_note:
                st.caption(f"🧠 {t.memory_note}")
    q = st.chat_input("Ask about my training notes...")
    if q:
        with st.spinner("Thinking..."):
            st.session_state.turns.append(bot.ask(q))
        st.rerun()

with monitor_tab:
    events = read_events(500)
    calls = pd.DataFrame([e for e in events if e.get("kind") == "llm_call"])
    turns = pd.DataFrame([e for e in events if e.get("kind") == "turn"])
    if calls.empty and turns.empty:
        st.info("No data yet. Ask a few questions first.")
    else:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Questions", len(turns))
        c2.metric("LLM calls", len(calls))
        c3.metric("Avg LLM latency", f"{calls['latency_ms'].mean():.0f} ms" if not calls.empty else "-")
        c4.metric("Errors", int((~calls["ok"]).sum()) if not calls.empty else 0)
        if not turns.empty:
            st.subheader("Questions by status")
            st.bar_chart(turns["status"].value_counts())
        if not calls.empty:
            st.subheader("LLM calls (latest first)")
            cols = [c for c in ["time", "purpose", "latency_ms", "input_tokens", "output_tokens", "total_tokens",
                                "ok", "error"] if c in calls.columns]
            st.dataframe(calls[cols].iloc[::-1], use_container_width=True, hide_index=True)
        if not turns.empty:
            st.subheader("Turns (latest first)")
            cols = [c for c in ["time", "session", "status", "reason", "question", "latency_ms", "tokens", "llm_calls"]
                    if c in turns.columns]
            st.dataframe(turns[cols].iloc[::-1], use_container_width=True, hide_index=True)
