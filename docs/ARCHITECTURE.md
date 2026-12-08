# Architecture: Day 5 hybrid RAG

Indexing is the same as Day 4. Day 5 changes only **retrieval**: a keyword search (BM25) runs next to the vector search, and the two lists are fused with Reciprocal Rank Fusion.

## Full pipeline

```mermaid
flowchart TB
    subgraph INDEX["① INDEXING (python ingest.py), same as Day 4"]
        direction LR
        D["📄 Documents<br/>5 notes, data/*.md"] --> C["✂️ Chunking<br/>by heading, ≤700 chars<br/>53 chunks"]
        C --> E1["🔢 Embeddings<br/>Gemini, 768 numbers"]
        E1 --> V[("🗄️ Vector DB<br/>vector_db/index.json")]
        C --> K[("🔤 Keyword index<br/>BM25, built in memory")]
    end

    subgraph ASK["② ASKING (every question)"]
        direction LR
        U(["👤 Question"]) --> E2["🔢 Embed question"]
        U --> T["🔤 Split into keywords"]
        E2 --> VS["Vector search<br/>top 10 by meaning<br/>cosine ≥ 0.35"]
        T --> KS["BM25 search<br/>top 10 by exact words"]
        VS --> F["⚖️ RRF fusion<br/>Σ 1 / (60 + rank)<br/>keep top 4"]
        KS --> F
        F --> P["📝 Grounded prompt<br/>only context · cite [n] · I don't know"]
        P --> L["🧠 Groq LLM"]
        L --> A(["💬 Answer + sources"])
    end

    V -. searched by .-> VS
    K -. searched by .-> KS

    KEY["🔑 .env on my laptop only<br/>GEMINI_API_KEY · GROQ_API_KEY"]
    KEY -.-> E1
    KEY -.-> E2
    KEY -.-> L
```

**Basic mode (Day 4)** skips the BM25 branch and the fusion: vector search → top 4 → prompt.

## RRF in one example

| Chunk | Vector rank | Keyword rank | RRF score |
|---|---|---|---|
| A | 2 | 1 | 1/62 + 1/61 = 0.0325 |
| B | 1 | not found | 1/61 = 0.0164 |
| C | not found | 2 | 1/62 = 0.0161 |

A chunk found by **both** searches beats a chunk found by only one. RRF uses ranks, not scores, because BM25 scores and cosine scores are on different scales.

## Components

| Stage | File | Job |
|---|---|---|
| 1. Documents | `rag/loader.py` | Reads the `.md` notes in `data/` |
| 2. Chunking | `rag/chunker.py` | Splits at headings, packs paragraphs to ≤700 characters, short overlap |
| 3. Embeddings | `rag/embedder.py` | Gemini turns each chunk (and each question) into 768 numbers |
| 4a. Vector DB | `rag/vector_store.py` | Stores chunks + vectors; cosine-similarity search |
| 4b. Keyword index | `rag/bm25.py` | **Day 5.** BM25 scores: frequent words, rare words weigh more, no bonus for long chunks |
| 5. Retrieval | `rag/retriever.py` | `basic` = vector only; `hybrid` = vector + BM25 fused with RRF (k = 60) |
| 6. Generation | `rag/generator.py` | Grounded prompt to Groq: only the context, cite `[n]`, otherwise "I don't know" |
| Comparison | `compare.py` | Same questions on both modes → Hit@1, Hit@4, MRR, key fact, "I don't know" |
| UI | `app.py` | Basic/Hybrid switch, chunk ranks and scores, token usage |
| Keys | `.env` | On my laptop only, listed in `.gitignore` |
