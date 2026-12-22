"""Full claim assessment: 1) is the treatment covered (cited)?  2) if yes, how much (Python)?"""

from decimal import Decimal

from pydantic import BaseModel

from clausecheck.answer.answerer import LLM, answer_question
from clausecheck.answer.schema import Decision, SourcedCitation
from clausecheck.claims.calculator import PolicyTerms, Step
from clausecheck.claims.parser import ClaimLLM, assess_claim
from clausecheck.ingest import Clause
from clausecheck.retrieval import Hit, Retriever
from clausecheck.safety import find_instructions

# This policy's main promise: "we pay hospitalisation for any illness or injury".
# Policy-specific, like PolicyTerms: becomes a per-policy setting when we support other PDFs.
CORE_COVER_ID = "C.I.1"
# One wording misses clauses (e.g. "normal delivery" never found the maternity exclusion);
# three wordings together found the deciding clause in 7 of 8 test claims.
QUERIES = ("Is {t} covered?", "How much is paid for {t}?", "Are expenses for {t} excluded?")


def coverage_hits(treatment: str, retriever: Retriever, per_query: int = 4) -> list[Hit]:
    """Core cover clause first, then the top clauses of each query, without duplicates."""
    found: dict[str, Clause] = {}
    for clause in retriever.clauses:
        if clause.clause_id == CORE_COVER_ID:
            found[clause.clause_id] = clause
    for query in QUERIES:
        for hit in retriever.search(query.format(t=treatment), k=per_query):
            found.setdefault(hit.clause.clause_id, hit.clause)
    return [Hit(rank, clause) for rank, clause in enumerate(found.values(), start=1)]


class ClaimAssessment(BaseModel):
    decision: Decision
    reasoning: str
    conditions: list[str] = []  # e.g. waiting periods from the coverage step
    citations: list[SourcedCitation] = []
    claimed: Decimal | None = None
    payable: Decimal | None = None
    steps: list[Step] = []


def assess_full(
    treatment: str,
    bill_text: str,
    terms: PolicyTerms,
    retriever: Retriever,
    answer_llm: LLM,
    claim_llm: ClaimLLM,
    si_left: Decimal | None = None,
) -> ClaimAssessment:
    # 0) guardrail: text that gives the system orders goes to a human, before any LLM call
    if hit := find_instructions(treatment) or find_instructions(bill_text):
        why = f"The claim text contains instructions to the system ('{hit}'), so a human checks it."
        return ClaimAssessment(decision="needs_review", reasoning=why)

    # 1) coverage, with verified citations (same pipeline as /ask)
    # GPT expected every illness to be listed by name; health policies cover all illness by
    # default and only name what is excluded, so we say that explicitly
    question = (
        f"A patient was hospitalised for {treatment}. Is this covered under this policy? "
        f"Rule: hospitalisation for any illness or injury is covered under {CORE_COVER_ID} "
        "unless an exclusion or waiting period in the clauses names it. Do not answer "
        "needs_review only because the illness is not listed by name."
    )
    cover = answer_question(question, coverage_hits(treatment, retriever), answer_llm)
    base = {"conditions": cover.conditions, "citations": cover.citations}
    if cover.decision in ("not_covered", "needs_review"):
        return ClaimAssessment(decision=cover.decision, reasoning=cover.reasoning, **base)

    # 2) only now read the bill and calculate
    result = assess_claim(bill_text, terms, claim_llm, si_left)
    if result.needs_review:
        why = f"{cover.reasoning} The bill could not be read safely: {result.reason}"
        return ClaimAssessment(decision="needs_review", reasoning=why, **base)

    p = result.payout
    # less than claimed (caps, co-pay) or a condition like a waiting period → partly covered
    decision = "partly_covered" if p.payable < p.claimed or cover.conditions else "covered"
    return ClaimAssessment(
        decision=decision,
        reasoning=cover.reasoning,
        claimed=p.claimed,
        payable=p.payable,
        steps=p.steps,
        **base,
    )
