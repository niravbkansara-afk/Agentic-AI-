"""
mcp_server.py — Day 6: my RAG search, offered as an MCP server.

MCP (Model Context Protocol) is a standard "plug socket" for AI tools.
This program is the SERVER: it offers tools. Any MCP CLIENT (my Python agent,
Claude Desktop, Cursor...) can connect, DISCOVER the tools and CALL them.

Tools offered:
  search_notes(query, top_k, mode)  -> the most relevant passages from my training notes
  list_documents()                  -> which notes the server can search

The server only SEARCHES. It does not write answers: the client's own LLM
reads the passages and answers. (Same split as RAG: retrieval here, generation there.)

Transport: stdio. The client starts this file as a small background program and
they talk through its standard input/output. So NEVER print() to stdout here:
logs go to stderr (rag/config.py sets that up).

Run it yourself only to test:  python mcp_server.py   (it then waits silently for a client)
Normally the client starts it for you: python check_server.py  or  python agent.py
"""

from typing import Annotated, Literal

from pydantic import BaseModel, Field

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from rag import config
from rag.embedder import EmbeddingError
from rag.pipeline import load_bm25, load_index
from rag.retriever import retrieve

server = MCPServer(
    name="training-notes",
    instructions=(
        "Searches NK's Agentic AI training notes (Days 1 to 5: LLM basics, prompts and tool calling, "
        "agents, RAG, advanced RAG). Call search_notes before answering any question about these topics, "
        "and answer only from the passages it returns."
    ),
)


# ---------------------------------------------------------------- output shapes ---
# Typed outputs: the client gets clean JSON with these exact fields.
class Passage(BaseModel):
    rank: int = Field(description="1 = most relevant")
    source: str = Field(description="File the passage comes from, e.g. day4_rag_basics.md")
    section: str = Field(description="Heading the passage sits under")
    text: str = Field(description="The passage itself")
    score: float = Field(description="Relevance score (RRF score in hybrid mode, cosine similarity in basic mode)")


class SearchResult(BaseModel):
    query: str
    mode: str
    passages: list[Passage]
    note: str = Field(description="Guidance for the caller, e.g. when nothing relevant was found")


class Document(BaseModel):
    name: str
    chunks: int


class DocumentList(BaseModel):
    documents: list[Document]
    total_chunks: int


# ---------------------------------------------------------------- the index (loaded once) ---
_store = None
_bm25 = None


def _index():
    """Load the vector DB and BM25 index the first time a tool needs them."""
    global _store, _bm25
    if _store is None:
        if not config.INDEX_PATH.exists():
            raise ToolError(
                "The notes index does not exist yet. On the server machine, run `python ingest.py` "
                "in the project folder, then call this tool again."
            )
        _store = load_index()
        _bm25 = load_bm25(_store)
    return _store, _bm25


# ---------------------------------------------------------------- tool 1 ---
@server.tool(annotations=ToolAnnotations(title="Search training notes", read_only_hint=True))
def search_notes(
    query: Annotated[str, Field(
        description="What to look for, as a question or keywords. Example: 'What does RRF stand for?' "
                    "or 'chunk overlap 800 characters'.",
        min_length=2, max_length=300)],
    top_k: Annotated[int, Field(
        description="How many passages to return, from 1 to 8. Use 3 to 5 for most questions.",
        ge=1, le=8)] = 4,
    mode: Annotated[Literal["hybrid", "basic"], Field(
        description="'hybrid' = meaning search + exact-keyword search fused with RRF (best for codes and "
                    "names like 'ERR-4031' or '429'). 'basic' = meaning search only.")] = "hybrid",
) -> SearchResult:
    """Search NK's Agentic AI training notes (Days 1-5) and return the most relevant passages.

    Use this before answering any question about LLMs, tokens, prompts, tool calling, agents,
    RAG, chunking, embeddings, vector databases, hybrid search, BM25, RRF or reranking.
    Answer only from the returned passages and cite them as [source > section].
    If no passages come back, the notes do not cover the question: say so instead of guessing.
    """
    query = query.strip()
    if not query:
        raise ToolError("The query is empty. Pass a question or keywords, for example 'what is top-k'.")

    store, bm25 = _index()
    try:
        found = retrieve(store, query, top_k, config.MIN_SCORE, mode=mode, bm25=bm25)
    except EmbeddingError as e:
        raise ToolError(f"Could not turn the query into a vector (Gemini embedding API): {e}. "
                        "Check GEMINI_API_KEY in the server's .env file, or try again in a minute "
                        "if it was a rate limit.") from e

    passages = [Passage(rank=r.number, source=r.chunk.source, section=r.chunk.section,
                        text=r.chunk.text, score=round(r.score, 4)) for r in found]
    note = (f"{len(passages)} passage(s) found. Answer only from them and cite [source > section]."
            if passages else
            "No passage in the notes matches this query. Tell the user the notes do not cover it; do not guess.")
    config.log.info("MCP search_notes | %s | %r -> %d passages", mode, query, len(passages))
    return SearchResult(query=query, mode=mode, passages=passages, note=note)


# ---------------------------------------------------------------- tool 2 ---
@server.tool(annotations=ToolAnnotations(title="List searchable notes", read_only_hint=True))
def list_documents() -> DocumentList:
    """List the training-note files this server can search, with how many chunks each has.

    Use this when the user asks what the notes cover, or to check that the index is loaded.
    """
    store, _ = _index()
    docs = [Document(name=s, chunks=sum(1 for c in store.chunks if c.source == s)) for s in store.sources()]
    return DocumentList(documents=docs, total_chunks=len(store))


if __name__ == "__main__":
    server.run(transport="stdio")
