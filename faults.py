"""
faults.py — switch on fake failures, to PROVE the error paths work.

  python run.py --fail search "..."   -> the search step fails every time
  python run.py --fail llm "..."      -> every LLM call fails

Real failures (no internet, bad API key, rate limit) take the same paths.
"""

_active: set[str] = set()


def enable(*names: str) -> None:
    _active.update(names)


def reset() -> None:
    _active.clear()


def active(name: str) -> bool:
    return name in _active
