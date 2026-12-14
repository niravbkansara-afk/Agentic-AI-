"""
ingest.py — build the KNOWLEDGE layer: my notes index + one index per job description.

    python ingest.py
"""

from app.rag.knowledge import build_job_index, build_notes_index, list_jobs

if __name__ == "__main__":
    notes = build_notes_index()
    print(f"Notes: {len(notes)} chunks from {len(notes.sources())} files")
    for job in list_jobs():
        store = build_job_index(job)
        print(f"Job '{job}': {len(store)} chunks")
    print("\nNext:  streamlit run app/main.py     (or  python -m app.cli  for the terminal version)")
