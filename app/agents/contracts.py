"""
contracts.py — the OUTPUT CONTRACT of each agent (Day 8). Pydantic checks the form;
a broken form is rejected before it reaches the next agent.
"""

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class InterviewQuestion(BaseModel):
    """Interviewer's contract."""
    topic: str = Field(min_length=2, max_length=80)
    question: str = Field(min_length=15, max_length=400)
    difficulty: Literal["easy", "medium", "hard"]
    key_points: list[str] = Field(min_length=2, max_length=5)   # what a good answer should mention

    @field_validator("question")
    @classmethod
    def must_be_a_question(cls, v: str) -> str:
        if "?" not in v:
            raise ValueError("the question must end with a question mark")
        return v.strip()


class Evaluation(BaseModel):
    """Evaluator's contract: three criteria, a total and specific evidence."""
    accuracy: int = Field(ge=0, le=10)       # is what they said correct?
    completeness: int = Field(ge=0, le=10)   # did they cover the key points?
    clarity: int = Field(ge=0, le=10)        # could a non-technical person follow it?
    score: int = Field(ge=0, le=10)
    strengths: list[str] = Field(default_factory=list, max_length=3)
    gaps: list[str] = Field(default_factory=list, max_length=3)

    @field_validator("score")
    @classmethod
    def score_matches_criteria(cls, v, info):
        parts = [info.data.get(k) for k in ("accuracy", "completeness", "clarity")]
        if None not in parts and abs(v - sum(parts) / 3) > 1.5:
            raise ValueError(f"score {v} does not match the criteria average {sum(parts) / 3:.1f}")
        return v

    @property
    def verdict(self) -> str:
        return "strong" if self.score >= 7 else ("ok" if self.score >= 4 else "weak")


class CoachFeedback(BaseModel):
    """Coach's contract."""
    feedback: str = Field(min_length=20, max_length=700)
    model_answer: str = Field(min_length=30, max_length=1200)
    source_ids: list[str] = Field(default_factory=list, max_length=5)
