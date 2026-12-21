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
    conditions: list[str] = Field(
        description="Only limits that pay LESS than the full sum insured: a money cap or "
        "sub-limit, a co-payment, a waiting period, or a time window, e.g. 'ICU max "
        "Rs.10,000/day' or 'only 30 days before admission'. NOT 'up to the sum insured' and "
        "NOT general eligibility rules (must be inpatient, hospital must qualify, claim must "
        "be admissible). "
        "Empty list if none."
    )
    citations: list[Citation]


class SourcedCitation(Citation):
    page: int  # added by us from the clause, not by the LLM


class DroppedCitation(Citation):
    reason: Literal["clause not given", "quote not in clause"]  # why the check threw it out


class FinalAnswer(BaseModel):
    """What we return after checking the LLM's citations."""

    decision: Decision
    reasoning: str
    payable_amount: str | None
    conditions: list[str] = []
    citations: list[SourcedCitation]
    dropped: list[DroppedCitation] = []  # kept for debugging, never shown as evidence
    abstained: bool  # True = we don't trust the answer → human review
