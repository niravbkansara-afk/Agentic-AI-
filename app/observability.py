"""
observability.py — OPERATIONS layer: every LLM and tool call is timed, token-counted, traced and logged.

  LangSmith : one trace tree per interview turn (chain -> agents -> LLM calls, retrieval, MCP tool calls)
  logs/calls.jsonl : one JSON line per call, works even without LangSmith (the Monitoring tab reads it)

Secrets never leave: messages are passed through security.redact() first.
"""

import json
import time
from datetime import datetime

from groq import Groq

from app import config          # loads .env BEFORE langsmith reads its settings
from app import security

try:
    from langsmith import Client, traceable
    _client = Client() if config.LANGSMITH_ENABLED else None
except Exception:                # LangSmith missing or misconfigured: keep working without it
    _client = None

    def traceable(*dargs, **dkwargs):
        def wrap(fn):
            def inner(*a, langsmith_extra=None, **kw):
                return fn(*a, **kw)
            inner.__name__ = fn.__name__
            return inner
        return wrap

LOG_FILE = config.PROJECT_ROOT / "logs" / "calls.jsonl"
_groq = None
calls = 0                        # LLM calls in this process (the workflow enforces a per-session budget)


class LLMError(RuntimeError):
    pass


def log_event(kind: str, **fields) -> None:
    record = {"time": datetime.now().isoformat(timespec="seconds"), "kind": kind, **fields}
    try:
        LOG_FILE.parent.mkdir(exist_ok=True)
        with LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(security.redact(json.dumps(record, ensure_ascii=False, default=str)) + "\n")
    except OSError:
        pass


def read_events(limit: int = 500) -> list[dict]:
    if not LOG_FILE.exists():
        return []
    out = []
    for line in LOG_FILE.read_text(encoding="utf-8").splitlines()[-limit:]:
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    return out


def _client_groq() -> Groq:
    global _groq
    if _groq is None:
        if not config.GROQ_API_KEY:
            raise LLMError("GROQ_API_KEY is not set in .env")
        _groq = Groq(api_key=config.GROQ_API_KEY, timeout=config.LLM_TIMEOUT_S, max_retries=5)
    return _groq


@traceable(run_type="llm", name="groq_chat", client=_client,
           metadata={"ls_provider": "groq", "ls_model_name": config.GROQ_MODEL})
def _groq_chat(messages: list[dict], temperature: float, max_tokens: int, tools: list | None = None) -> dict:
    kwargs = {"model": config.GROQ_MODEL, "messages": messages, "temperature": temperature, "max_tokens": max_tokens}
    if tools:
        kwargs.update(tools=tools, tool_choice="auto")
    response = _client_groq().chat.completions.create(**kwargs)
    msg, usage = response.choices[0].message, response.usage
    tool_calls = [{"id": tc.id, "type": "function",
                   "function": {"name": tc.function.name, "arguments": tc.function.arguments}}
                  for tc in (getattr(msg, "tool_calls", None) or [])]
    message = {"role": "assistant", "content": (msg.content or "").strip()}
    if tool_calls:
        message["tool_calls"] = tool_calls
    return {"choices": [{"message": message}],
            "usage_metadata": {"input_tokens": getattr(usage, "prompt_tokens", 0) or 0,
                               "output_tokens": getattr(usage, "completion_tokens", 0) or 0,
                               "total_tokens": getattr(usage, "total_tokens", 0) or 0}}


def llm_call(purpose: str, messages: list[dict], temperature: float = 0.2,
             max_tokens: int = config.MAX_OUTPUT_TOKENS, tools: list | None = None) -> tuple[dict, dict]:
    """Every LLM call goes through here. Returns (assistant message dict, usage incl. latency)."""
    global calls
    calls += 1
    clean = [{**m, "content": security.redact(m.get("content") or "")} for m in messages]
    start = time.perf_counter()
    try:
        out = _groq_chat(clean, temperature, max_tokens, tools,
                         langsmith_extra={"name": purpose, "metadata": {"purpose": purpose}})
        message, usage = out["choices"][0]["message"], out["usage_metadata"]
        if not message["content"] and not message.get("tool_calls"):
            raise LLMError("empty reply (the model may have used all its tokens thinking)")
    except Exception as e:
        ms = round((time.perf_counter() - start) * 1000)
        err = f"{type(e).__name__}: {e}"
        log_event("llm_call", purpose=purpose, latency_ms=ms, ok=False, error=err[:300])
        raise LLMError(err) from e
    ms = round((time.perf_counter() - start) * 1000)
    log_event("llm_call", purpose=purpose, latency_ms=ms, ok=True, input_tokens=usage["input_tokens"],
              output_tokens=usage["output_tokens"], total_tokens=usage["total_tokens"])
    return message, {**usage, "latency_ms": ms}


def llm_text(purpose: str, system: str, user: str, **kw) -> str:
    message, _ = llm_call(purpose, [{"role": "system", "content": system}, {"role": "user", "content": user}], **kw)
    return message["content"]


def parse_json(text: str) -> dict:
    import re
    match = re.search(r"\{.*\}", text or "", re.DOTALL)
    if not match:
        raise LLMError(f"expected JSON, got: {(text or '')[:80]!r}")
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError as e:
        raise LLMError(f"could not parse JSON: {e}") from e


def llm_json(purpose: str, system: str, user: str, **kw) -> dict:
    return parse_json(llm_text(purpose, system + "\nReply with ONE JSON object only, no other text.", user,
                               temperature=0.0, **kw))


def flush() -> None:
    try:
        if _client is not None:
            _client.flush()
    except Exception:
        pass
