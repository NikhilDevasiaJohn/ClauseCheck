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


def make(decision="not_covered", cites=(("D.I.18", "Maternity Expenses"),), conditions=()):
    citations = [Citation(clause_id=c, quote=q) for c, q in cites]
    return Answer(
        decision=decision,
        reasoning="r",
        payable_amount=None,
        conditions=list(conditions),
        citations=citations,
    )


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


def test_clause_id_in_brackets_is_accepted():
    result = answer_question("q", HITS, FakeLLM(make(cites=[("[D.I.18]", "Maternity Expenses")])))
    assert not result.abstained and result.citations[0].clause_id == "D.I.18"


def test_quote_with_dots_needs_every_piece_in_the_clause():
    real = make(cites=[("D.I.18", "18. Maternity ... are excluded")])
    fake = make(cites=[("D.I.18", "Maternity Expenses ... fully paid")])
    assert not answer_question("q", HITS, FakeLLM(real)).abstained
    assert answer_question("q", HITS, FakeLLM(fake)).abstained


def test_tiny_quote_is_not_enough():
    assert answer_question("q", HITS, FakeLLM(make(cites=[("D.I.18", "excluded")]))).abstained


def test_not_covered_without_an_exclusion_clause_becomes_needs_review():
    hits = [Hit(1, Clause("C.I.title", "Coverage", 6, 6, "COVERAGE The covers listed below"))]
    answer = make(decision="not_covered", cites=[("C.I.title", "COVERAGE The covers listed")])
    result = answer_question("pet dog vet bills?", hits, FakeLLM(answer))
    assert result.decision == "needs_review" and result.abstained


def test_exclusion_section_heading_is_not_an_exclusion():
    # eval q055: "gym membership" → not_covered citing only the Exclusions heading
    text = "D. EXCLUSIONS The Company shall not be liable to make any payment in respect of:"
    hits = [Hit(1, Clause("D.title", "Exclusions", 9, 9, text))]
    answer = make(
        decision="not_covered", cites=[("D.title", "shall not be liable to make any payment")]
    )
    result = answer_question("gym membership?", hits, FakeLLM(answer))
    assert result.decision == "needs_review" and result.abstained


def test_dropped_citations_are_kept_with_a_reason():
    cites = [("D.I.18", "fully covered"), ("Z.9", "Maternity Expenses")]
    result = answer_question("q", HITS, FakeLLM(make(cites=cites)))
    assert [d.reason for d in result.dropped] == ["quote not in clause", "clause not given"]


def test_needs_review_always_abstains():
    assert answer_question("q", HITS, FakeLLM(make(decision="needs_review"))).abstained


def test_prompt_contains_clause_id_and_page():
    prompt = build_prompt("Is maternity covered?", HITS)
    assert "[D.I.18] (page 10)" in prompt and "Question: Is maternity covered?" in prompt


def test_covered_with_a_limit_becomes_partly_covered():
    answer = make(decision="covered", conditions=["max Rs.10,000/day"])
    assert answer_question("q", HITS, FakeLLM(answer)).decision == "partly_covered"


def test_covered_without_conditions_stays_covered():
    assert answer_question("q", HITS, FakeLLM(make(decision="covered"))).decision == "covered"


def test_not_covered_is_never_upgraded():
    answer = make(decision="not_covered", conditions=["24 month wait"])
    assert answer_question("q", HITS, FakeLLM(answer)).decision == "not_covered"
