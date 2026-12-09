"""
The RAG pipeline, one file per stage:

  loader.py        STAGE 1  Document   -> read the files in data/
  chunker.py       STAGE 2  Chunking   -> cut them into small pieces
  embedder.py      STAGE 3  Embeddings -> turn each piece into numbers (Gemini)
  vector_store.py  STAGE 4  Vector DB  -> save the numbers and search them
  bm25.py          DAY 5    Keyword index -> exact-word search (BM25)
  retriever.py     STAGE 5  Retrieval  -> basic (vector only) or hybrid (vector + BM25, fused with RRF)
  generator.py     STAGE 6  LLM        -> answer using only those pieces (Groq)

pipeline.py joins the stages together.
Day 6: mcp_server.py offers this search to any MCP client as the search_notes tool.
"""
