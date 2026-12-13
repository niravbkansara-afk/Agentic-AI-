"""
observability.py — PILLAR 3: see every call (latency, tokens, errors).

Two places, so we can always look back at what happened:
  1. LangSmith (website)  -> a trace tree for every question:
         study_assistant_turn
           ├─ condense_question   (LLM)       latency, tokens
           ├─ retrieve            (retriever) which chunks came back
           └─ generate_answer     (LLM)       latency, tokens, errors
  2. logs/calls.jsonl (local) -> one JSON line per call, even without LangSmith.

Secrets are never written: everything is passed through security.redact() first.
"""

import json
import time
from datetime import datetime

from groq import Groq

from rag import config            # loads .env BEFORE langsmith reads its settings
import security

try:
    from langsmith import Client, traceable
    _client = Client() if config.LANGSMITH_ENABLED else None
except Exception:                  # langsmith missing or misconfigured: keep working without it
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


class LLMError(RuntimeError):
    pass


def log_event(kind: str, **fields) -> None:
    """Append one line to logs/calls.jsonl (never crashes the app)."""
    record = {"time": datetime.now().isoformat(timespec="seconds"), "kind": kind, **fields}
    try:
        LOG_FILE.parent.mkdir(exist_ok=True)
        with LOG_FILE.open("a", encoding="utf-8") as f:
            f.write(security.redact(json.dumps(record, ensure_ascii=False)) + "\n")
    except OSError:
        pass


def read_events(limit: int = 200) -> list[dict]:
    if not LOG_FILE.exists():
        return []
    lines = LOG_FILE.read_text(encoding="utf-8").splitlines()[-limit:]
    out = []
    for line in lines:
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
        # SECURITY / LIMITS: a timeout per call, and automatic waiting on 429 rate limits
        _groq = Groq(api_key=config.GROQ_API_KEY, timeout=config.LLM_TIMEOUT_S, max_retries=5)
    return _groq


@traceable(run_type="llm", name="groq_chat", client=_client,
           metadata={"ls_provider": "groq", "ls_model_name": config.GROQ_MODEL})
def _groq_chat(messages: list[dict], temperature: float, max_tokens: int) -> dict:
    """The raw LLM call. Returns the OpenAI-style shape LangSmith understands (so it shows tokens)."""
    response = _client_groq().chat.completions.create(model=config.GROQ_MODEL, messages=messages,
                                                      temperature=temperature, max_tokens=max_tokens)
    usage = response.usage
    text = (response.choices[0].message.content or "").strip()
    return {
        "choices": [{"message": {"role": "assistant", "content": text}}],
        "usage_metadata": {"input_tokens": getattr(usage, "prompt_tokens", 0) or 0,
                           "output_tokens": getattr(usage, "completion_tokens", 0) or 0,
                           "total_tokens": getattr(usage, "total_tokens", 0) or 0},
    }


def llm_chat(purpose: str, messages: list[dict], temperature: float = 0.2,
             max_tokens: int = config.MAX_OUTPUT_TOKENS) -> tuple[str, dict]:
    """Every LLM call in the app goes through here: timed, token-counted, traced and logged."""
    messages = [{**m, "content": security.redact(m["content"])} for m in messages]   # no secrets leave
    start = time.perf_counter()
    try:
        out = _groq_chat(messages, temperature, max_tokens,
                         langsmith_extra={"name": purpose, "metadata": {"purpose": purpose}})
        text, usage = out["choices"][0]["message"]["content"], out["usage_metadata"]
        if not text:
            raise LLMError("empty reply (the model may have used all its tokens thinking)")
    except Exception as e:
        ms = round((time.perf_counter() - start) * 1000)
        err = f"{type(e).__name__}: {e}"
        log_event("llm_call", purpose=purpose, model=config.GROQ_MODEL, latency_ms=ms, ok=False, error=err[:300])
        raise LLMError(err) from e
    ms = round((time.perf_counter() - start) * 1000)
    log_event("llm_call", purpose=purpose, model=config.GROQ_MODEL, latency_ms=ms, ok=True,
              input_tokens=usage["input_tokens"], output_tokens=usage["output_tokens"],
              total_tokens=usage["total_tokens"])
    return text, {**usage, "latency_ms": ms}


def flush() -> None:
    """Make sure LangSmith has received every trace before a script exits."""
    try:
        if _client is not None:
            _client.flush()
    except Exception:
        pass
