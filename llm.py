"""
llm.py — every call to the Groq LLM goes through here.

chat()        -> plain text
chat_json()   -> a dict (agents that must fill in a form / output contract)
chat_tools()  -> one call that may ask to use a tool (the Analyst's calculator)

Any failure (network, rate limit, bad JSON) becomes LLMError, so each agent can
catch it and the team can route it instead of crashing.
A counter tracks how many calls a run has used: the team has a BUDGET (a limit).
"""

import json
import re

from groq import Groq

import faults
from rag import config


class LLMError(RuntimeError):
    pass


calls = 0          # LLM calls used in the current run (reset by team.run)
_client = None


def reset_counter() -> None:
    global calls
    calls = 0


def _groq() -> Groq:
    global _client
    if _client is None:
        if not config.GROQ_API_KEY:
            raise LLMError("GROQ_API_KEY is not set in .env")
        _client = Groq(api_key=config.GROQ_API_KEY, max_retries=4)   # waits and retries on rate limits (429)
    return _client


def _create(**kwargs):
    global calls
    calls += 1
    if faults.active("llm"):
        raise LLMError("simulated LLM outage (--fail llm)")
    try:
        return _groq().chat.completions.create(model=config.GROQ_MODEL, **kwargs)
    except Exception as e:
        raise LLMError(f"{type(e).__name__}: {e}") from e


def chat(system: str, user: str, temperature: float = 0.3, max_tokens: int = 4000) -> str:
    response = _create(messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                       temperature=temperature, max_tokens=max_tokens)
    text = (response.choices[0].message.content or "").strip()
    if not text:
        raise LLMError("the model returned an empty reply (it may have used all its tokens thinking)")
    return text


def parse_json(text: str) -> dict:
    match = re.search(r"\{.*\}", text or "", re.DOTALL)
    if not match:
        raise LLMError(f"expected JSON, got: {(text or '')[:80]!r}")
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError as e:
        raise LLMError(f"could not parse JSON: {e}") from e


def chat_json(system: str, user: str, max_tokens: int = 4000) -> dict:
    text = chat(system + "\nReply with ONE JSON object only, no other text.", user,
                temperature=0.0, max_tokens=max_tokens)
    return parse_json(text)


def chat_tools(messages: list[dict], tools: list[dict]):
    """One step of a tool-calling loop. Returns the assistant message (may contain tool_calls)."""
    response = _create(messages=messages, tools=tools, tool_choice="auto", temperature=0.0, max_tokens=4000)
    return response.choices[0].message
