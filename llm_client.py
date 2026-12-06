"""
llm_client.py — the "backend" of the app.

This file does three jobs:
  1. Builds the PROMPT (system instructions + chat history + new question)
  2. Calls the LLM API (Groq)
  3. Handles the RESPONSE (pulls out the answer text + token usage, catches errors)

Keeping this separate from app.py means the UI never talks to the API directly.
"""

import os
from dataclasses import dataclass

from dotenv import load_dotenv
from groq import Groq

# Read GROQ_API_KEY and GROQ_MODEL from the .env file (never hard-code keys!)
load_dotenv()

DEFAULT_MODEL = "openai/gpt-oss-20b"

SYSTEM_PROMPT = (
    "You are a helpful, friendly assistant. "
    "Answer clearly and concisely. "
    "If you are not sure about something, say so instead of guessing."
)

# Only send the last N messages so the prompt (and token cost) doesn't grow forever
MAX_HISTORY_MESSAGES = 10


@dataclass
class LLMResult:
    """Everything the UI needs back from one model call."""
    answer: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    model: str = ""
    error: str | None = None


def get_model_name() -> str:
    return os.getenv("GROQ_MODEL", DEFAULT_MODEL)


def get_client() -> Groq:
    """Create the Groq client. Fails early with a clear message if the key is missing."""
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError(
            "GROQ_API_KEY is not set. Copy .env.example to .env and paste your key."
        )
    return Groq(api_key=api_key)


def build_messages(history: list[dict], user_input: str) -> list[dict]:
    """
    STEP: Prompt construction.
    The model has no memory of its own, so every call we send:
      system prompt  +  recent chat history  +  the new user message
    """
    recent = history[-MAX_HISTORY_MESSAGES:]
    return (
        [{"role": "system", "content": SYSTEM_PROMPT}]
        + recent
        + [{"role": "user", "content": user_input}]
    )


def ask_llm(history: list[dict], user_input: str, client=None) -> LLMResult:
    """
    STEP: Call the LLM API and handle the response.
    Returns an LLMResult instead of raising, so the UI can always show something.
    """
    model = get_model_name()
    try:
        client = client or get_client()
        messages = build_messages(history, user_input)

        response = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=0.7,   # a little creativity, still mostly factual
            max_tokens=1024,   # cap the answer length (and cost)
        )

        # Response handling: pull out the text and the token counts
        answer = (response.choices[0].message.content or "").strip()
        usage = response.usage
        return LLMResult(
            answer=answer or "(The model returned an empty answer.)",
            prompt_tokens=getattr(usage, "prompt_tokens", 0) or 0,
            completion_tokens=getattr(usage, "completion_tokens", 0) or 0,
            total_tokens=getattr(usage, "total_tokens", 0) or 0,
            model=model,
        )

    except Exception as e:  # network error, bad key, rate limit, etc.
        return LLMResult(
            answer="Sorry, something went wrong while contacting the model.",
            model=model,
            error=f"{type(e).__name__}: {e}",
        )
