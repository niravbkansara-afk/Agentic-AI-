"""
config.py — every setting in one place.

Secrets (API keys) and settings are read from the .env file,
so nothing secret is ever written in the code.
"""

import logging
import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

# --- API keys (live only in .env) -------------------------------------------
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

# --- Models ------------------------------------------------------------------
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")            # writes the answer
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "gemini-embedding-2")  # turns text into numbers
EMBEDDING_DIM = int(os.getenv("EMBEDDING_DIM", "768"))                # how many numbers per chunk

# --- Pipeline settings ---------------------------------------------------------
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "700"))       # max characters per chunk
TOP_K = int(os.getenv("TOP_K", "4"))                   # how many chunks to retrieve
MIN_SCORE = float(os.getenv("MIN_SCORE", "0.35"))      # ignore chunks less similar than this
RETRIEVAL_MODE = os.getenv("RETRIEVAL_MODE", "hybrid") # "basic" (Day 4) or "hybrid" (Day 5)

# --- Folders -------------------------------------------------------------------
DATA_DIR = PROJECT_ROOT / "data"                       # your documents
INDEX_PATH = PROJECT_ROOT / "vector_db" / "index.json" # the saved vector database

# --- Logging: every step is printed in the terminal ---------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("rag")

# --- Day 9: production settings (limits keep the app safe and cheap) ------------
LANGSMITH_ENABLED = os.getenv("LANGSMITH_TRACING", "false").lower() == "true" and bool(os.getenv("LANGSMITH_API_KEY"))
LLM_TIMEOUT_S = float(os.getenv("LLM_TIMEOUT_S", "30"))          # give up on a stuck LLM call
MAX_OUTPUT_TOKENS = int(os.getenv("MAX_OUTPUT_TOKENS", "1500"))   # cap on answer length (and cost)
MAX_QUESTION_CHARS = int(os.getenv("MAX_QUESTION_CHARS", "800"))  # very long inputs are refused
MAX_TOP_K = 8                                                     # tool limit for the search
RATE_LIMIT_PER_MIN = int(os.getenv("RATE_LIMIT_PER_MIN", "10"))   # questions per minute, per session
MEMORY_TURNS = int(os.getenv("MEMORY_TURNS", "3"))                # short-term window (Q&A pairs)
MEMORY_SUMMARY_CHARS = int(os.getenv("MEMORY_SUMMARY_CHARS", "800"))
