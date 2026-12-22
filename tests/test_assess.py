from clausecheck.claims.assess import CORE_COVER_ID, coverage_hits
from clausecheck.ingest import Clause
from clausecheck.retrieval import Retriever

CLAUSES = [
    Clause("D.I.18", "Maternity", 10, 10, "18. Maternity Expenses childbirth delivery excluded"),
    Clause("C.I.1", "Hospitalization", 6, 6, "We pay hospitalisation for illness or injury"),
    Clause("C.I.3", "Cataract", 6, 6, "Cataract treatment up to 25% of sum insured"),
]


def test_core_cover_clause_is_always_first():
    hits = coverage_hits("food poisoning", Retriever(CLAUSES))  # no word in common with C.I.1
    assert hits[0].clause.clause_id == CORE_COVER_ID


def test_no_duplicate_clauses_across_queries():
    ids = [h.clause.clause_id for h in coverage_hits("delivery", Retriever(CLAUSES))]
    assert len(ids) == len(set(ids)) and "D.I.18" in ids
