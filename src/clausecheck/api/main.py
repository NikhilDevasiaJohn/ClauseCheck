"""HTTP API: /health, /ask (policy questions), /assess-claim (coverage check → payout)."""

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
from clausecheck.answer.answerer import LLM, answer_question
from clausecheck.answer.schema import FinalAnswer
from clausecheck.claims.assess import ClaimAssessment, assess_full
from clausecheck.claims.calculator import PolicyTerms
from clausecheck.claims.parser import ClaimLLM
from clausecheck.ingest import load_clauses
from clausecheck.llm import get_llm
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
    llm = get_llm()  # OpenAI or Gemini, from LLM_PROVIDER
    return Services(retriever, llm, llm)


ServicesDep = Annotated[Services, Depends(get_services)]


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    k: int = Field(default=5, ge=1, le=10)


class AskResponse(BaseModel):
    answer: FinalAnswer
    disclaimer: str = DISCLAIMER


class ClaimRequest(BaseModel):
    treatment: str = Field(min_length=3, max_length=200)  # e.g. "appendix surgery"
    claim: str = Field(min_length=10, max_length=2000)
    sum_insured: Decimal = Field(gt=0, le=10_000_000)
    sum_insured_left: Decimal | None = Field(default=None, ge=0)


class ClaimResponse(BaseModel):
    assessment: ClaimAssessment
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
    assessment = assess_full(
        req.treatment,
        req.claim,
        PolicyTerms(sum_insured=req.sum_insured),
        services.retriever,
        services.answer_llm,
        services.claim_llm,
        req.sum_insured_left,
    )
    return ClaimResponse(assessment=assessment)
