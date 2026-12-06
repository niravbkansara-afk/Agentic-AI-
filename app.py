"""
app.py — the UI (Streamlit web page).

Run with:   streamlit run app.py
"""

import streamlit as st

from llm_client import ask_llm, get_model_name

st.set_page_config(page_title="Groq Chatbot", page_icon="💬")
st.title("💬 Simple LLM Chatbot")
st.caption(f"Powered by Groq · model: `{get_model_name()}`")

# --- Session state: survives between button clicks / reruns ------------------
if "messages" not in st.session_state:
    st.session_state.messages = []      # chat history: [{"role", "content"}, ...]
if "usage_log" not in st.session_state:
    st.session_state.usage_log = []     # one row of token counts per question

# --- Sidebar: token usage ----------------------------------------------------
with st.sidebar:
    st.header("📊 Token usage")
    log = st.session_state.usage_log
    if log:
        total_prompt = sum(r["prompt_tokens"] for r in log)
        total_completion = sum(r["completion_tokens"] for r in log)
        st.metric("Total tokens (this session)", total_prompt + total_completion)
        st.write(f"Prompt (input): **{total_prompt}**")
        st.write(f"Completion (output): **{total_completion}**")
        st.write(f"Questions asked: **{len(log)}**")
        st.dataframe(log, use_container_width=True, hide_index=True)
    else:
        st.write("Ask a question to see token usage.")

    if st.button("🗑️ Clear chat"):
        st.session_state.messages = []
        st.session_state.usage_log = []
        st.rerun()

# --- Show previous messages ------------------------------------------------
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# --- Handle a new question ---------------------------------------------------
user_input = st.chat_input("Ask me anything...")

if user_input:
    # 1. Show the user's message
    with st.chat_message("user"):
        st.markdown(user_input)

    # 2. Send to backend -> prompt -> LLM API -> response
    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            result = ask_llm(st.session_state.messages, user_input)
        st.markdown(result.answer)
        if result.error:
            st.error(result.error)
        else:
            st.caption(
                f"Tokens — prompt: {result.prompt_tokens} · "
                f"completion: {result.completion_tokens} · "
                f"total: {result.total_tokens}"
            )

    # 3. Save to history (only successful answers, so errors don't pollute the prompt)
    if not result.error:
        st.session_state.messages.append({"role": "user", "content": user_input})
        st.session_state.messages.append({"role": "assistant", "content": result.answer})
        st.session_state.usage_log.append({
            "#": len(st.session_state.usage_log) + 1,
            "question": user_input[:40],
            "prompt_tokens": result.prompt_tokens,
            "completion_tokens": result.completion_tokens,
            "total_tokens": result.total_tokens,
        })
        st.rerun()  # refresh so the sidebar totals update
