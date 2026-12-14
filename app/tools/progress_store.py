"""
progress_store.py — LONG-TERM MEMORY: every graded answer, per user, saved as JSON.

Only the MCP server (progress_server.py) writes here in normal use. The client falls back to
these functions directly if the MCP server cannot start, so the interview never stops.
"""

import json
import re
from datetime import datetime

from app import config

WEAK_BELOW = 6.0          # average score below this = weak area
MAX_ATTEMPTS_KEPT = 500   # bounded: the oldest attempts are dropped


def _user_file(user: str):
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", (user or "guest").strip())[:40] or "guest"
    return config.PROGRESS_DIR / f"{safe}.json"


def _load(user: str) -> list[dict]:
    try:
        return json.loads(_user_file(user).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []


def save_attempt(user: str, job: str, topic: str, question: str, score: int, gaps: list[str] | None = None) -> dict:
    if not 0 <= int(score) <= 10:
        raise ValueError("score must be between 0 and 10")
    gaps = gaps or []
    attempts = _load(user)
    attempts.append({"time": datetime.now().isoformat(timespec="seconds"), "job": job[:60], "topic": topic[:80],
                     "question": question[:400], "score": int(score), "gaps": [g[:200] for g in gaps[:3]]})
    attempts = attempts[-MAX_ATTEMPTS_KEPT:]
    path = _user_file(user)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(attempts, indent=2, ensure_ascii=False), encoding="utf-8")
    return {"saved": True, "total_attempts": len(attempts)}


def weak_areas(user: str, limit: int = 5) -> list[dict]:
    by_topic: dict[str, list[int]] = {}
    for a in _load(user):
        by_topic.setdefault(a["topic"], []).append(a["score"])
    rows = [{"topic": t, "average": round(sum(s) / len(s), 1), "attempts": len(s)} for t, s in by_topic.items()]
    weak = sorted((r for r in rows if r["average"] < WEAK_BELOW), key=lambda r: (r["average"], -r["attempts"]))
    return weak[:limit]


def history(user: str, limit: int = 20) -> list[dict]:
    return _load(user)[-limit:][::-1]


def topic_summary(user: str) -> list[dict]:
    by_topic: dict[str, list[int]] = {}
    for a in _load(user):
        by_topic.setdefault(a["topic"], []).append(a["score"])
    return sorted(({"topic": t, "average": round(sum(s) / len(s), 1), "attempts": len(s)}
                   for t, s in by_topic.items()), key=lambda r: r["average"])
