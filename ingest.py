"""
ingest.py — build the vector database from the documents in data/.

Run this once (and again whenever you change the documents):
    python ingest.py
"""

from rag import config
from rag.pipeline import build_index

if __name__ == "__main__":
    store = build_index()
    print()
    print(f"Done! {len(store)} chunks from {len(store.sources())} documents saved to {config.INDEX_PATH}")
    print('Next: copy your Day 5 COMPARISON.md into data\\ (if not done), then: python run.py')
