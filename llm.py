"""
llm.py — small helpers for calling the Groq LLM from workflow nodes.

chat()       -> plain text answer
chat_json()  -> a dict, for nodes that must make a decision (classify, grade, rewrite)

Both raise LLMError on any failure (network, rate limit, bad JSON), so each node
can catch it and choose its own fallback. Nothing here crashes the workflow.
"""

import json
import re

from groq import Groq

import faults
from rag import config


class LLMError(RuntimeError):
    pass


_client = None


def _groq() -> Groq:
    global _client
    if _client is None:
        if not config.GROQ_API_KEY:
            raise LLMError("GROQ_API_KEY is not set in .env")
        _client = Groq(api_key=config.GROQ_API_KEY)
    return _client


def chat(system: str, user: str, temperature: float = 0.2, max_tokens: int = 1200) -> str:
    if faults.active("llm"):
        raise LLMError("simulated LLM outage (--fail llm)")
    try:
        response = _groq().chat.completions.create(
            model=config.GROQ_MODEL,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            temperature=temperature,
            max_tokens=max_tokens,
        )
        text = (response.choices[0].message.content or "").strip()
    except LLMError:
        raise
    except Exception as e:
        raise LLMError(f"{type(e).__name__}: {e}") from e
    if not text:
        raise LLMError("the model returned an empty reply")
    return text


def chat_json(system: str, user: str) -> dict:
    """Ask for a JSON object and parse it. Any problem becomes an LLMError."""
    text = chat(system + "\nReply with ONE JSON object only, no other text.", user, temperature=0.0, max_tokens=600)
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise LLMError(f"expected JSON, got: {text[:80]!r}")
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError as e:
        raise LLMError(f"could not parse JSON: {e}") from e
