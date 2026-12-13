"""
memory.py — PILLAR 1: memory (bounded short-term + summary + long-term file).

Shop picture: the counter assistant keeps the LAST FEW messages on the counter
(short-term, bounded), and writes older ones into a short NOTEBOOK summary.
The notebook is saved to disk, so next time the customer comes back, it is still there.

  short-term : the last MAX_TURNS question/answer pairs, word for word (bounded)
  summary    : older turns squeezed into a few sentences by the LLM (bounded in length)
  long-term  : memory_store/<session>.json, loaded again when the app restarts
"""

import json
import re

from rag import config

STORE_DIR = config.PROJECT_ROOT / "memory_store"

SUMMARY_PROMPT = """You keep a short running summary of a study conversation about AI training notes.
Merge the old summary and the new exchange into ONE updated summary of at most 3 sentences.
Keep: topics discussed, key facts given, anything the user said about themselves or their goals.
Drop: greetings and filler. Write plain sentences, no lists."""


class ConversationMemory:
    def __init__(self, session_id: str = "default", max_turns: int = config.MEMORY_TURNS,
                 max_summary_chars: int = config.MEMORY_SUMMARY_CHARS):
        self.session_id = re.sub(r"[^A-Za-z0-9_-]", "_", session_id)[:40] or "default"
        self.max_turns, self.max_summary_chars = max_turns, max_summary_chars
        self.turns: list[dict] = []        # [{"user": ..., "assistant": ...}]
        self.summary = ""

    # ----------------------------------------------------------- what the LLM sees ---
    def has_history(self) -> bool:
        return bool(self.turns or self.summary)

    def as_text(self) -> str:
        parts = []
        if self.summary:
            parts.append(f"Summary of the earlier conversation: {self.summary}")
        for t in self.turns:
            parts.append(f"User: {t['user']}\nAssistant: {t['assistant']}")
        return "\n\n".join(parts)

    # ----------------------------------------------------------- update ---
    def add(self, user: str, assistant: str, summarize=None) -> str:
        """Add a turn. If the window is full, fold the oldest turn into the summary.
        `summarize(old_summary, user, assistant) -> str` is an LLM call; if it fails we fall back."""
        self.turns.append({"user": user, "assistant": assistant[:1500]})
        note = ""
        while len(self.turns) > self.max_turns:
            old = self.turns.pop(0)
            try:
                if summarize is None:
                    raise RuntimeError("no summarizer")
                new_summary = summarize(self.summary, old["user"], old["assistant"])
                note = "oldest turn folded into the summary"
            except Exception as e:      # FALLBACK: keep at least the topic of the question
                new_summary = (self.summary + f" Earlier the user asked: {old['user']}").strip()
                note = f"summary fallback ({type(e).__name__})"
            self.summary = new_summary.strip()[: self.max_summary_chars]    # bounded
        return note

    def clear(self) -> None:
        self.turns, self.summary = [], ""
        self.path().unlink(missing_ok=True)

    # ----------------------------------------------------------- long-term (disk) ---
    def path(self):
        return STORE_DIR / f"{self.session_id}.json"

    def save(self) -> None:
        try:
            STORE_DIR.mkdir(exist_ok=True)
            self.path().write_text(json.dumps({"summary": self.summary, "turns": self.turns}, indent=2,
                                              ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass

    def load(self) -> "ConversationMemory":
        try:
            data = json.loads(self.path().read_text(encoding="utf-8"))
            self.summary = str(data.get("summary", ""))[: self.max_summary_chars]
            self.turns = list(data.get("turns", []))[-self.max_turns:]
        except (OSError, json.JSONDecodeError):
            pass
        return self

    def stats(self) -> dict:
        return {"turns_kept": len(self.turns), "max_turns": self.max_turns,
                "summary_chars": len(self.summary), "max_summary_chars": self.max_summary_chars}
