# 🔌 Day 6: My RAG search as an MCP server, used by a Groq agent

I turned my Day 5 RAG search (hybrid: meaning search + BM25 keyword search, fused with RRF) into an **MCP server**. A **Python agent using Groq** connects to it, **discovers** its tools and **calls** them to answer questions about my training notes.

- 📐 Architecture: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)

## What is MCP, in one line?

**MCP (Model Context Protocol)** is a standard "plug socket" for AI tools: a tool is built **once** as an MCP server, and **any** MCP client (my Python agent, Claude Desktop, Cursor) can discover it and use it, with no tool code copied into the agent.

| | Day 3 agent | Day 6 agent |
|---|---|---|
| Where the tools live | written inside the agent's own file | in a separate **MCP server** |
| How the agent knows them | hard-coded list | **discovers** them at start-up (`list_tools`) |
| Reuse | only this agent | any MCP client |

## The tools

| Tool | Inputs | Returns |
|---|---|---|
| `search_notes` | `query` (text, 2-300 chars, required) · `top_k` (1-8, default 4) · `mode` (`hybrid` or `basic`, default `hybrid`) | the most relevant passages: rank, source, section, text, score + a note for the caller |
| `list_documents` | none | the note files the server can search and their chunk counts |

**Tool design:**
- **Clear names and docstrings:** the docstring tells the model *when* to use the tool and *how* to use the result (answer only from the passages, cite them, say so if nothing is found).
- **Typed inputs:** every input has a type, limits and a description (`Annotated` + `Field`). Bad input is refused before the tool runs.
- **Typed outputs:** results are Pydantic models, so clients get clean JSON with fixed field names.
- **Helpful errors:** each failure explains how to fix it (`ToolError`), for example: *"The notes index does not exist yet. Run `python ingest.py`..."*, *"The query is empty. Pass a question or keywords..."*, or a Gemini key or rate-limit hint.
- **Read-only:** both tools are marked `read_only_hint=True`, since they never change anything.
- **The server only searches.** It never calls an LLM. The client's own LLM writes the answer, which keeps the same split as RAG: retrieval in the server, generation in the client.

## Project structure

```
.
├── mcp_server.py       # MCP SERVER: offers search_notes + list_documents (stdio)
├── check_server.py     # simple MCP CLIENT, no AI: discover tools, call them, show an error
├── agent.py            # Groq AGENT: discovers the MCP tools, think → act → observe loop
├── ingest.py           # builds the vector DB from data/ (same as Day 4-5)
├── rag/                # Day 5 RAG pipeline (chunking, Gemini embeddings, BM25, RRF)
├── data/               # my Day 1-5 training notes
├── docs/ARCHITECTURE.md
├── requirements.txt
└── .env.example
```

## Setup (Windows)

```bash
git clone -b Day-6---MCP-Server https://github.com/niravbkansara-afk/Agentic-AI-.git day6-mcp
cd day6-mcp
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```
Put your **Groq** and **Gemini** keys in `.env`, then:

```bash
python ingest.py          # 1. build the index (5 notes → 53 chunks)
python check_server.py    # 2. test the server without AI: discovery, calls, a helpful error
python agent.py           # 3. chat with the agent (or: python agent.py "What constant does RRF use?")
```

You never start `mcp_server.py` yourself: the client starts it in the background and talks to it through stdin/stdout (the **stdio** transport).

## Example run

```
Connected to MCP server. Discovered tools: search_notes, list_documents

You: What constant does RRF use?
   [step 1] calls search_notes({"query": "RRF constant", "top_k": 3})
            -> 3 passages, top: day5_advanced_rag.md > Reciprocal Rank Fusion
   [step 2] answer ready

Agent: RRF uses the constant 60: each document scores 1 / (60 + rank) ... [day5_advanced_rag.md > Reciprocal Rank Fusion]
```

## Using it from Claude Desktop (optional)

The same server works in any MCP app. In Claude Desktop's config file (`claude_desktop_config.json`), add:

```json
{
  "mcpServers": {
    "training-notes": {
      "command": "C:\\full\\path\\to\\day6-mcp\\venv\\Scripts\\python.exe",
      "args": ["C:\\full\\path\\to\\day6-mcp\\mcp_server.py"]
    }
  }
}
```

## Troubleshooting

- **`pip install` fails on `pywin32`** (a Windows helper the MCP library needs): this usually means your Python version is too new for a ready-made package. Install Python 3.13 and create the venv with it: `py -3.13 -m venv venv`.
- **"The notes index does not exist yet"**: run `python ingest.py` first.

## Security

API keys live only in `.env` (in `.gitignore`). The server reads them itself; they are never sent to the client or committed.
