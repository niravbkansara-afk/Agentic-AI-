"""
app.py — the Streamlit web page for the RAG app.

Run:  streamlit run app.py
(Build the index first with:  python ingest.py)
"""

import streamlit as st

from rag import config
from rag.pipeline import ask, build_index, load_index

st.set_page_config(page_title="RAG over my training notes", page_icon="📚")
st.title("📚 Ask my training notes")
st.caption(f"RAG pipeline · embeddings: `{config.EMBEDDING_MODEL}` · LLM: `{config.GROQ_MODEL}` (Groq)")

# --- Load the vector database once and keep it in the session ------------------
if "store" not in st.session_state:
    st.session_state.store = load_index() if config.INDEX_PATH.exists() else None
if "turns" not in st.session_state:
    st.session_state.turns = []

# --- Sidebar: index status and settings --------------------------------------------
with st.sidebar:
    st.header("🗂️ Knowledge base")
    store = st.session_state.store
    if store:
        st.success(f"{len(store)} chunks from {len(store.sources())} documents")
        for source in store.sources():
            st.write(f"• {source}")
    else:
        st.warning("No index yet. Click the button below, or run `python ingest.py`.")

    if st.button("🔄 Build / rebuild index"):
        with st.spinner("Loading → chunking → embedding → saving..."):
            try:
                st.session_state.store = build_index()
                st.rerun()
            except Exception as e:
                st.error(f"{type(e).__name__}: {e}")

    st.header("⚙️ Retrieval settings")
    top_k = st.slider("Chunks to retrieve (top K)", 1, 8, config.TOP_K)
    min_score = st.slider("Minimum similarity score", 0.0, 1.0, config.MIN_SCORE, 0.05)

    if st.button("🗑️ Clear answers"):
        st.session_state.turns = []
        st.rerun()

# --- Show earlier questions and answers --------------------------------------------
def show_turn(result):
    with st.chat_message("user"):
        st.markdown(result.question)
    with st.chat_message("assistant"):
        st.markdown(result.answer)
        if result.error:
            st.error(result.error)
            return
        if result.cited:
            st.markdown("**Sources:** " + " · ".join(
                f"[{r.number}] {r.chunk.source} › {r.chunk.section}" for r in result.cited))
        if result.retrieved:
            with st.expander(f"🔍 Retrieved chunks ({len(result.retrieved)})"):
                for r in result.retrieved:
                    st.markdown(f"**[{r.number}] {r.chunk.source} › {r.chunk.section}** · score `{r.score:.3f}`")
                    st.text(r.chunk.text)
        if result.total_tokens:
            st.caption(f"Tokens — prompt: {result.prompt_tokens} · completion: "
                       f"{result.completion_tokens} · total: {result.total_tokens}")


for turn in st.session_state.turns:
    show_turn(turn)

# --- New question ---------------------------------------------------------------------
question = st.chat_input("Ask a question about my training notes...")
if question:
    if not st.session_state.store:
        st.error("Build the index first (button in the sidebar).")
    else:
        with st.spinner("Searching the notes and writing the answer..."):
            result = ask(st.session_state.store, question, top_k=top_k, min_score=min_score)
        st.session_state.turns.append(result)
        st.rerun()
