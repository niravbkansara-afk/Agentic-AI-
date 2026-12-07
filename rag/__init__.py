"""
The RAG pipeline, one file per stage:

  loader.py        STAGE 1  Document   -> read the files in data/
  chunker.py       STAGE 2  Chunking   -> cut them into small pieces
  embedder.py      STAGE 3  Embeddings -> turn each piece into numbers (Gemini)
  vector_store.py  STAGE 4  Vector DB  -> save the numbers and search them
  retriever.py     STAGE 5  Retrieval  -> find the pieces closest to a question
  generator.py     STAGE 6  LLM        -> answer using only those pieces (Groq)

pipeline.py joins the stages together.
"""
