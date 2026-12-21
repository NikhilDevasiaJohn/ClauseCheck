"""The shape of an answer LLM answer"""

from typing import Literal

from pydantic import BaseModel, Field

Decision = Literal["covered", "partly_covered", "not_covered", "needs_review"]


class Citation(BaseModel):
    clause_id: str = Field(description="Clause ID exactly as given, e.g. D.I.18")
    quote: str = Field(description="Short quote copied EXACTLY from that clause")


class Answer(BaseModel):
    """What the LLM returns."""

    decision: Decision
    reasoning: str = Field(description="2-4 plain sentences explaining the decision")
    payable_amount: str | None = Field(description="Limit or amount with the maths, or null")
    citations: list[Citation]


class SourcedCitation(Citation):
    page: int  # added by us from the clause, not by the LLM


class FinalAnswer(BaseModel):
    """What we return after checking the LLM's citations."""

    decision: Decision
    reasoning: str
    payable_amount: str | None
    citations: list[SourcedCitation]
    abstained: bool  # True = we don't trust the answer → human review
