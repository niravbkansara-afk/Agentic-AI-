# Architecture: Day 6 MCP server + Groq agent

The agent and the RAG search are now **two separate programs** that talk through MCP. The agent knows nothing about RAG; it only knows how to discover and call MCP tools.

## Big picture

```mermaid
flowchart LR
    U(["👤 User"]) --> A

    subgraph CLIENT["MCP CLIENT · agent.py"]
        A["🤖 Agent loop<br/>think → act → observe<br/>max 5 steps"]
        G["🧠 Groq LLM<br/>openai/gpt-oss-20b"]
        A <--> G
    end

    subgraph SERVER["MCP SERVER · mcp_server.py"]
        T1["🔧 search_notes<br/>query · top_k · mode"]
        T2["🔧 list_documents"]
        R["🔎 Day 5 hybrid retrieval<br/>vector + BM25 → RRF"]
        T1 --> R
    end

    A <-->|"MCP over stdio<br/>1. list_tools (discover)<br/>2. call_tool (use)"| SERVER
    R --> V[("🗄️ vector_db/index.json<br/>53 chunks")]
    R <-->|embed query| GEM["☁️ Gemini embeddings"]

    KEY["🔑 .env on my laptop<br/>GROQ_API_KEY · GEMINI_API_KEY"]
    KEY -.-> G
    KEY -.-> GEM
```

## One question, step by step

```mermaid
sequenceDiagram
    actor User
    participant Agent as agent.py (MCP client)
    participant Groq as Groq LLM
    participant Server as mcp_server.py (MCP server)
    participant RAG as Hybrid retrieval

    Agent->>Server: start server (stdio) + list_tools
    Server-->>Agent: search_notes, list_documents (names, docstrings, input schemas)
    User->>Agent: "What constant does RRF use?"
    Agent->>Groq: question + system rules + discovered tools
    Groq-->>Agent: tool call: search_notes(query="RRF constant", top_k=3)
    Agent->>Server: call_tool("search_notes", {...})
    Server->>RAG: embed query, vector + BM25 search, RRF
    RAG-->>Server: top passages
    Server-->>Agent: SearchResult JSON (passages + note)
    Agent->>Groq: tool result
    Groq-->>Agent: final answer with [source > section]
    Agent-->>User: answer
```

## Components

| Part | File | Job |
|---|---|---|
| MCP server | `mcp_server.py` | Offers `search_notes` and `list_documents`; typed inputs and outputs; `ToolError` messages that say how to fix the problem |
| Test client | `check_server.py` | Connects without any AI: discovers tools, calls them, shows a deliberate error |
| Agent (MCP client) | `agent.py` | Discovers tools, converts them to Groq's tool format, runs the think → act → observe loop (max 5 steps) |
| Retrieval | `rag/retriever.py`, `rag/bm25.py` | Day 5 hybrid search: vector + BM25 fused with RRF |
| Index | `ingest.py` → `vector_db/index.json` | Day 4 indexing: load → chunk → embed → store |
| Keys | `.env` | On my laptop only, in `.gitignore`; the server reads Gemini, the agent reads Groq |
