"""
config.py — every setting in one place. Secrets come from .env, never from code.
"""

import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

# --- API keys (only in .env) -----------------------------------------------------
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
LANGSMITH_ENABLED = os.getenv("LANGSMITH_TRACING", "false").lower() == "true" and bool(os.getenv("LANGSMITH_API_KEY"))

# --- Model layer -------------------------------------------------------------------
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "gemini-embedding-2")
EMBEDDING_DIM = int(os.getenv("EMBEDDING_DIM", "768"))

# --- Knowledge layer (RAG) ----------------------------------------------------------
CHUNK_SIZE = 700
TOP_K = 4
MIN_SCORE = 0.35
NOTES_DIR = PROJECT_ROOT / "data" / "notes"          # my training notes  -> model answers, grading reference
JOBS_DIR = PROJECT_ROOT / "data" / "jobs"            # job descriptions   -> interview questions
INDEX_DIR = PROJECT_ROOT / "vector_db"
NOTES_INDEX = INDEX_DIR / "notes.json"
PROGRESS_DIR = PROJECT_ROOT / "data" / "progress"    # long-term memory (written ONLY by the MCP server)

# --- Limits (security, cost, reliability) -------------------------------------------
LLM_TIMEOUT_S = 30
MAX_OUTPUT_TOKENS = 3000            # gpt-oss "thinks" first, so leave room for the reply
MAX_ANSWER_CHARS = 2500             # a candidate answer longer than this is refused
MIN_ANSWER_WORDS = 5                # shorter = "no real answer", scored 0 without an LLM call
MAX_JD_CHARS = 15000                # pasted job description limit
RATE_LIMIT_PER_MIN = 8              # answers per minute per session
MAX_QUESTIONS = 8                   # questions per interview (1-8)
MAX_FOLLOWUPS_PER_QUESTION = 1      # one follow-up when an answer is weak
FOLLOWUP_BELOW_SCORE = 5            # score < 5 -> follow-up question
MAX_LLM_CALLS_PER_SESSION = 80      # budget for one interview
AGENT_TRIES = 2                     # each agent: 1 extra try if its output breaks the contract
COACH_MAX_STEPS = 4                 # tool-calling rounds for the Coach agent
MEMORY_TURNS = 4                    # short-term: last N question/answer pairs kept word for word

# --- MCP server (tools layer) ---------------------------------------------------------
MCP_SERVER_CMD = [sys.executable, str(PROJECT_ROOT / "app" / "tools" / "progress_server.py")]

# --- Logging -------------------------------------------------------------------------
logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s", datefmt="%H:%M:%S",
                    stream=sys.stderr)          # stderr: never mixes with the MCP server's stdout
log = logging.getLogger("coach")
for noisy in ("httpx", "mcp"):
    logging.getLogger(noisy).setLevel(logging.WARNING)
