from clausecheck.answer.answerer import answer_question
from clausecheck.answer.prompt import build_prompt
from clausecheck.answer.schema import Answer, Citation
from clausecheck.ingest import Clause
from clausecheck.retrieval import Hit

HITS = [Hit(1, Clause("D.I.18", "Maternity", 10, 10, "18. Maternity Expenses are excluded"))]


class FakeLLM:
    def __init__(self, answer):
        self.answer = answer

    def ask(self, system, prompt):
        return self.answer


def make(decision="not_covered", cites=(("D.I.18", "Maternity Expenses"),)):
    citations = [Citation(clause_id=c, quote=q) for c, q in cites]
    return Answer(decision=decision, reasoning="r", payable_amount=None, citations=citations)


def test_valid_citation_kept_with_page():
    result = answer_question("maternity?", HITS, FakeLLM(make()))
    assert result.decision == "not_covered" and not result.abstained
    assert result.citations[0].page == 10


def test_made_up_clause_id_is_dropped_and_we_abstain():
    result = answer_question("q", HITS, FakeLLM(make(cites=[("Z.9", "Maternity Expenses")])))
    assert result.abstained and result.decision == "needs_review" and result.citations == []


def test_made_up_quote_is_dropped():
    result = answer_question("q", HITS, FakeLLM(make(cites=[("D.I.18", "fully covered")])))
    assert result.abstained


def test_needs_review_always_abstains():
    assert answer_question("q", HITS, FakeLLM(make(decision="needs_review"))).abstained


def test_prompt_contains_clause_id_and_page():
    prompt = build_prompt("Is maternity covered?", HITS)
    assert "[D.I.18] (page 10)" in prompt and "Question: Is maternity covered?" in prompt
