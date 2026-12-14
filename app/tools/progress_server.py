"""
progress_server.py — an MCP SERVER: "interview-progress" (Day 6).

It owns the long-term memory of how a candidate is doing, and offers it as tools:
  save_attempt(user, job, topic, question, score, gaps)   write one graded answer
  get_weak_areas(user, limit)                              topics with average score below 6
  get_history(user, limit)                                 the latest attempts

Why MCP? Because ANY MCP client can now use my progress data: my coach app, Claude Desktop,
or another agent, without new code. The server also enforces the limits (score 0-10, sizes),
so a client can't write rubbish into memory.

Started automatically by app/tools/progress_client.py (stdio). Never print() here: stdout is the protocol.
"""

import sys
from pathlib import Path
from typing import Annotated

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))      # so "app" can be imported when run directly

from pydantic import BaseModel, Field

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

from app.tools import progress_store as store

server = MCPServer(name="interview-progress",
                   instructions="Long-term interview practice memory for a candidate: save graded answers, "
                                "and read weak areas and history. Use get_weak_areas before choosing what to practise.")

User = Annotated[str, Field(description="Candidate id, e.g. 'nk'", min_length=1, max_length=40)]


class WeakArea(BaseModel):
    topic: str
    average: float
    attempts: int


class WeakAreas(BaseModel):
    user: str
    weak_areas: list[WeakArea]
    note: str


class Attempt(BaseModel):
    time: str
    job: str
    topic: str
    question: str
    score: int
    gaps: list[str]


class History(BaseModel):
    user: str
    attempts: list[Attempt]


class SaveResult(BaseModel):
    saved: bool
    total_attempts: int


@server.tool(annotations=ToolAnnotations(title="Save a graded answer", read_only_hint=False, destructive_hint=False))
def save_attempt(user: User,
                 job: Annotated[str, Field(max_length=60)],
                 topic: Annotated[str, Field(min_length=2, max_length=80)],
                 question: Annotated[str, Field(min_length=5, max_length=400)],
                 score: Annotated[int, Field(ge=0, le=10, description="0-10")],
                 gaps: Annotated[list[str], Field(max_length=3, description="up to 3 missing points")] = []) -> SaveResult:
    """Save one graded interview answer to the candidate's long-term progress."""
    try:
        return SaveResult(**store.save_attempt(user, job, topic, question, score, gaps))
    except OSError as e:
        raise ToolError(f"could not save progress: {e}") from e


@server.tool(annotations=ToolAnnotations(title="Get weak areas", read_only_hint=True))
def get_weak_areas(user: User, limit: Annotated[int, Field(ge=1, le=10)] = 5) -> WeakAreas:
    """Topics where the candidate's average score is below 6, weakest first. Use it to choose what to practise."""
    rows = store.weak_areas(user, limit)
    note = "No weak areas yet." if not rows else f"{len(rows)} weak topic(s), weakest first."
    return WeakAreas(user=user, weak_areas=[WeakArea(**r) for r in rows], note=note)


@server.tool(annotations=ToolAnnotations(title="Get practice history", read_only_hint=True))
def get_history(user: User, limit: Annotated[int, Field(ge=1, le=20)] = 10) -> History:
    """The candidate's latest graded answers, newest first."""
    return History(user=user, attempts=[Attempt(**a) for a in store.history(user, limit)])


if __name__ == "__main__":
    server.run(transport="stdio")
