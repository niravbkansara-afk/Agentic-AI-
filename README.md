# 📚 Day 4: Basic RAG pipeline over my training notes

A Retrieval-Augmented Generation (RAG) app. You ask a question, it **finds the most relevant pieces of my own notes**, and an LLM answers **only from those pieces**, citing its sources. If the notes don't contain the answer, it says **"I don't know"**.

**Pipeline:** Document → Chunking → Embeddings → Vector DB → Retrieval → LLM response

- 📐 Architecture diagram: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- ✅ Test results: [docs/EVALUATION.md](docs/EVALUATION.md) (created by `python evaluate.py`)

## Tech stack

| Stage | Tool |
|---|---|
| Documents | My Day 1–3 training notes (`data/*.md`) |
| Chunking | Own code: split by headings, ≤700 characters, short overlap |
| Embeddings | Google Gemini `gemini-embedding-2` (768 numbers per chunk) |
| Vector DB | Own small vector store with numpy, saved as `vector_db/index.json` |
| Retrieval | Cosine similarity, top 4 chunks, minimum score 0.35 |
| LLM | Groq `openai/gpt-oss-20b` |
| UI | Streamlit |

## Project structure

```
.
├── app.py                  # UI — Streamlit page
├── ingest.py               # Builds the vector DB (stages 1–4)
├── evaluate.py             # Runs the test questions, writes docs/EVALUATION.md
├── rag/
│   ├── config.py           # Settings + keys read from .env
│   ├── loader.py           # 1. Document loading
│   ├── chunker.py          # 2. Chunking
│   ├── embedder.py         # 3. Embeddings (Gemini)
│   ├── vector_store.py     # 4. Vector DB
│   ├── retriever.py        # 5. Retrieval
│   ├── generator.py        # 6. LLM response (Groq)
│   └── pipeline.py         # Joins the stages
├── data/                   # My documents (Day 1–3 notes)
├── tests/test_questions.json
├── docs/ARCHITECTURE.md
├── requirements.txt
└── .env.example            # Template for the API keys
```

## Setup (Windows)

**1. Get two free API keys**
- Groq (writes the answers): [console.groq.com/keys](https://console.groq.com/keys)
- Google Gemini (embeddings): [aistudio.google.com/apikey](https://aistudio.google.com/apikey)

**2. Get the code and create a virtual environment**
```bash
git clone -b Day-4---RAG-Pipeline https://github.com/niravbkansara-afk/Agentic-AI-.git day4-rag
cd day4-rag
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

**3. Add your keys**
```bash
copy .env.example .env
```
Open `.env` and replace the two placeholder values with your real keys.

**4. Build the vector database** (stages 1–4)
```bash
python ingest.py
```

**5. Run the app**
```bash
streamlit run app.py
```
Open `http://localhost:8501` and ask, for example, *"Which two tools did my Day 3 agent have?"*

**6. Run the tests** (optional)
```bash
python evaluate.py
```

## How answers stay grounded

- The prompt tells the model to use **only** the retrieved chunks and to cite them as `[1]`, `[2]`.
- If no chunk is similar enough (score below `MIN_SCORE`), the app says **"I don't know based on the provided documents."** without calling the LLM.
- If chunks are found but don't contain the answer, the model is instructed to give the same "I don't know" reply.
- Each answer shows its **sources** and the **retrieved chunks with similarity scores**, so you can check them.

## Security

Both API keys live only in `.env`, which is listed in `.gitignore` and never committed. Only `.env.example` with placeholders is in the repo.
