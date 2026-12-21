"""HTTP API: /health, /ask (policy questions), /assess-claim (claim → payout)."""

import os
from dataclasses import dataclass
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from dotenv import load_dotenv
from fastapi import Depends, FastAPI
from pydantic import BaseModel, Field

from clausecheck import __version__
from clausecheck.answer.answerer import LLM, OpenAILLM, answer_question
from clausecheck.answer.schema import FinalAnswer
from clausecheck.claims.calculator import PolicyTerms
from clausecheck.claims.parser import ClaimLLM, OpenAIClaimLLM, assess_claim
from clausecheck.ingest import load_clauses
from clausecheck.retrieval import Retriever

DISCLAIMER = "Guidance only, not a claim decision. Your insurer decides under your policy terms."

app = FastAPI(title="ClauseCheck", version=__version__)


@dataclass
class Services:
    retriever: Retriever
    answer_llm: LLM
    claim_llm: ClaimLLM


@lru_cache  # built once, on the first request; tests replace it with fakes
def get_services() -> Services:
    from clausecheck.retrieval.models import CrossEncoderReranker, SentenceTransformerEmbedder

    load_dotenv()
    pdf = Path(os.getenv("POLICY_PDF", "data/raw/arogya_sanjeevani_godigit.pdf"))
    retriever = Retriever(load_clauses(pdf), SentenceTransformerEmbedder(), CrossEncoderReranker())
    return Services(retriever, OpenAILLM(), OpenAIClaimLLM())


ServicesDep = Annotated[Services, Depends(get_services)]


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    k: int = Field(default=5, ge=1, le=10)


class AskResponse(BaseModel):
    answer: FinalAnswer
    disclaimer: str = DISCLAIMER


class ClaimRequest(BaseModel):
    claim: str = Field(min_length=10, max_length=2000)
    sum_insured: Decimal = Field(gt=0, le=10_000_000)
    sum_insured_left: Decimal | None = Field(default=None, ge=0)


class StepOut(BaseModel):
    what: str
    amount: Decimal
    clause_id: str


class ClaimResponse(BaseModel):
    needs_review: bool
    reason: str | None = None
    claimed: Decimal | None = None
    payable: Decimal | None = None
    steps: list[StepOut] = []
    disclaimer: str = DISCLAIMER


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__}


@app.post("/ask")
def ask(req: AskRequest, services: ServicesDep) -> AskResponse:
    hits = services.retriever.search(req.question, k=req.k)
    return AskResponse(answer=answer_question(req.question, hits, services.answer_llm))


@app.post("/assess-claim")
def assess(req: ClaimRequest, services: ServicesDep) -> ClaimResponse:
    terms = PolicyTerms(sum_insured=req.sum_insured)
    result = assess_claim(req.claim, terms, services.claim_llm, req.sum_insured_left)
    if result.needs_review:
        return ClaimResponse(needs_review=True, reason=result.reason)
    p = result.payout
    steps = [StepOut(what=s.what, amount=s.amount, clause_id=s.clause_id) for s in p.steps]
    return ClaimResponse(needs_review=False, claimed=p.claimed, payable=p.payable, steps=steps)
