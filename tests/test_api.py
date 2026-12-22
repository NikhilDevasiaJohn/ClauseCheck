from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from clausecheck.answer.schema import Answer, Citation
from clausecheck.api.main import Services, app, get_services
from clausecheck.claims.parser import ParsedClaim, ParsedItem
from clausecheck.ingest import Clause
from clausecheck.retrieval import Retriever

CLAUSES = [
    Clause("D.I.18", "Maternity", 10, 10, "18. Maternity Expenses are excluded"),
    Clause("C.I.1", "Hospitalization", 6, 6, "Room rent up to 2% of the sum insured"),
]


class FakeAnswerLLM:
    def ask(self, system, prompt):
        cite = Citation(clause_id="D.I.18", quote="Maternity Expenses are excluded")
        return Answer(
            decision="not_covered",
            reasoning="Excluded.",
            payable_amount=None,
            conditions=[],
            citations=[cite],
        )


class FakeClaimLLM:
    def extract(self, system, text):
        return ParsedClaim(
            room_days=2,
            room_rate=4000,
            icu_days=0,
            icu_rate=None,
            items=[ParsedItem(name="Surgery", category="other", amount=20000)],
            procedure=None,
            eyes=1,
        )


@pytest.fixture
def client():
    # no PDF, no models, no OpenAI: BM25-only search over 2 clauses + fake LLMs
    services = Services(Retriever(CLAUSES), FakeAnswerLLM(), FakeClaimLLM())
    app.dependency_overrides[get_services] = lambda: services
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_ask_returns_cited_answer_with_disclaimer(client):
    body = client.post("/ask", json={"question": "Is maternity covered?"}).json()
    assert body["answer"]["decision"] == "not_covered"
    assert body["answer"]["citations"][0]["page"] == 10
    assert "insurer decides" in body["disclaimer"]


def test_assess_claim_returns_exact_payout(client):
    claim = "2 days in a Rs.4,000 per day room, surgery Rs.20,000."
    body = client.post("/assess-claim", json={"claim": claim, "sum_insured": 500000}).json()
    assert not body["needs_review"]
    assert Decimal(body["payable"]) == Decimal("26600.00")  # (8,000 + 20,000) - 5%
    assert body["steps"][-1]["clause_id"] == "E.II.27"


def test_number_not_in_claim_goes_to_review(client):
    claim = "2 days in a room, surgery Rs.20,000."  # the fake says 4000, the text doesn't
    body = client.post("/assess-claim", json={"claim": claim, "sum_insured": 500000}).json()
    assert body["needs_review"] and body["payable"] is None


def test_too_long_question_is_rejected(client):
    assert client.post("/ask", json={"question": "x" * 501}).status_code == 422


def test_bad_sum_insured_is_rejected(client):
    claim = "2 days in a Rs.4,000 per day room."
    assert client.post("/assess-claim", json={"claim": claim, "sum_insured": -5}).status_code == 422
