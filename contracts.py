"""
contracts.py — the OUTPUT CONTRACT of every agent.

A contract is a form each agent must fill in exactly. Pydantic checks the form:
if an agent hands over something that doesn't fit, it is rejected (and the agent
gets one more try) instead of being passed on to the next agent.
"""

from typing import Literal

from pydantic import BaseModel, Field, field_validator


# ----------------------------------------------------------------- Researcher ---
class Fact(BaseModel):
    id: str                       # F1 .. F5
    fact: str = Field(min_length=10)
    source: str                   # "day4_rag_basics.md > Vector databases" (filled in by code, not the LLM)


class ResearchOutput(BaseModel):
    """Contract: exactly 5 facts, each with a source."""
    facts: list[Fact] = Field(min_length=5, max_length=5)


# ----------------------------------------------------------------- Analyst ---
class Insight(BaseModel):
    point: str = Field(min_length=10)
    fact_ids: list[str] = Field(min_length=1)    # which facts support it (no invented facts)


class Calculation(BaseModel):
    expression: str
    result: str


class AnalysisOutput(BaseModel):
    """Contract: JSON with trends, risks, opportunities (1-3 each), every point backed by fact ids."""
    trends: list[Insight] = Field(min_length=1, max_length=3)
    risks: list[Insight] = Field(min_length=1, max_length=3)
    opportunities: list[Insight] = Field(min_length=1, max_length=3)
    calculations: list[Calculation] = []           # filled in by code from the real calculator calls


# ----------------------------------------------------------------- Writer ---
MIN_WORDS, MAX_WORDS = 150, 230    # "about 200 words"


def word_count(text: str) -> int:
    return len(text.split())


# ----------------------------------------------------------------- Reviewer ---
class Review(BaseModel):
    """Contract: PASS, or FAIL with reasons."""
    verdict: Literal["PASS", "FAIL"]
    reasons: list[str] = []

    @field_validator("reasons")
    @classmethod
    def fail_needs_reasons(cls, v, info):
        if info.data.get("verdict") == "FAIL" and not v:
            raise ValueError("a FAIL must give at least one reason")
        return v
