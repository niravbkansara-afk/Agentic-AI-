# Architecture: RAG pipeline

The app answers questions from my own training notes (`data/`). It works in two phases:

- **Indexing** (once, `python ingest.py`): document → chunking → embeddings → vector DB
- **Asking** (every question, `streamlit run app.py`): question → embedding → retrieval → LLM response

## Full pipeline

```mermaid
flowchart TB
    subgraph INDEX["① INDEXING — run once: python ingest.py"]
        direction LR
        D["📄 Documents<br/>data/*.md<br/>loader.py"] --> C["✂️ Chunking<br/>split by heading,<br/>≤700 characters<br/>chunker.py"]
        C --> E1["🔢 Embeddings<br/>each chunk → 768 numbers<br/>embedder.py"]
        E1 --> V[("🗄️ Vector DB<br/>vector_db/index.json<br/>vector_store.py")]
    end

    subgraph ASK["② ASKING — every question: streamlit run app.py"]
        direction LR
        U(["👤 User question<br/>app.py"]) --> E2["🔢 Embed question<br/>embedder.py"]
        E2 --> R["🔍 Retrieval<br/>top 4 chunks by<br/>cosine similarity<br/>retriever.py"]
        R --> P["📝 Prompt<br/>rules + numbered chunks<br/>+ question<br/>generator.py"]
        P --> L["🧠 LLM<br/>Groq · openai/gpt-oss-20b"]
        L --> A(["💬 Answer + [1][2] sources<br/>or I don't know<br/>app.py"])
    end

    V -. searched by .-> R
    E1 <-->|HTTPS| G["☁️ Google Gemini API<br/>gemini-embedding-2"]
    E2 <-->|HTTPS| G

    K["🔑 .env file — on my laptop only<br/>GEMINI_API_KEY · GROQ_API_KEY<br/>listed in .gitignore, never on GitHub"]
    K -. Gemini key .-> G
    K -. Groq key .-> L
```

## What happens to one question

```mermaid
sequenceDiagram
    actor User
    participant UI as app.py (Streamlit)
    participant RT as retriever.py
    participant GEM as Gemini Embedding API
    participant DB as Vector DB (index.json)
    participant GEN as generator.py
    participant GROQ as Groq LLM API
    User->>UI: "Which two tools did my Day 3 agent have?"
    UI->>RT: retrieve(question, top_k=4)
    RT->>GEM: embed question (key from .env)
    GEM-->>RT: 768 numbers
    RT->>DB: find the most similar chunks
    DB-->>RT: chunks + similarity scores
    RT-->>UI: chunks above MIN_SCORE
    alt no chunk above MIN_SCORE
        UI-->>User: "I don't know based on the provided documents."
    else chunks found
        UI->>GEN: question + numbered chunks
        GEN->>GROQ: system rules + excerpts + question (key from .env)
        GROQ-->>GEN: answer with [1][2] citations + token usage
        GEN-->>UI: answer
        UI-->>User: answer + sources + retrieved chunks + tokens
    end
```

## Components

| Stage | File | Job |
|---|---|---|
| 1. Document | `rag/loader.py` | Reads every `.md` / `.txt` file in `data/` |
| 2. Chunking | `rag/chunker.py` | Splits each document at headings, then packs paragraphs into chunks of ≤700 characters, with a short overlap |
| 3. Embeddings | `rag/embedder.py` | Sends chunks (and later the question) to Gemini, which returns 768 numbers per text that capture its meaning |
| 4. Vector DB | `rag/vector_store.py` | Stores chunks + vectors in `vector_db/index.json`, and finds the closest ones with cosine similarity |
| 5. Retrieval | `rag/retriever.py` | Embeds the question, gets the top K chunks, drops those below `MIN_SCORE` |
| 6. LLM response | `rag/generator.py` | Builds a grounded prompt and calls Groq: answer only from the chunks, cite `[n]`, otherwise say "I don't know" |
| Orchestration | `rag/pipeline.py` | `build_index()` runs stages 1–4, `ask()` runs stages 5–6 and logs each step |
| UI | `app.py` | Question box, answer, sources, retrieved chunks with scores, token usage |
| Testing | `evaluate.py` | Runs `tests/test_questions.json` and saves `docs/EVALUATION.md` |
| Config & keys | `.env` (from `.env.example`) | API keys and settings. **On my laptop only**, listed in `.gitignore` |

## Where the keys live

Both API keys live **only in the `.env` file on my laptop**. `rag/config.py` reads them with `python-dotenv`. The code never contains a key, `.env` is listed in `.gitignore`, and GitHub only gets `.env.example` with placeholder values.
