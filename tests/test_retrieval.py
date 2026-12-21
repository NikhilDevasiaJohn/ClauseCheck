import numpy as np
import pytest

from clausecheck.ingest import Clause
from clausecheck.retrieval import Retriever, rrf, tokenize
from clausecheck.retrieval.pieces import best_per_clause, make_pieces


def clause(cid, text):
    return Clause(cid, cid, 1, 1, text)


CLAUSES = [
    clause("C.I.1", "Room rent up to 2% of the sum insured subject to maximum of Rs.5000 per day"),
    clause("C.I.3", "Cataract treatment subject to a limit of 25% of sum insured per eye"),
    clause("D.I.18", "Maternity expenses for childbirth and caesarean sections are excluded"),
]


class FakeEmbedder:
    """Bag-of-words vectors: enough to test the plumbing without downloading a model."""

    def __init__(self):
        self.vocab = {
            w: i for i, w in enumerate(sorted({w for c in CLAUSES for w in tokenize(c.text)}))
        }

    def _vec(self, text):
        v = np.zeros(len(self.vocab))
        for w in tokenize(text):
            if w in self.vocab:
                v[self.vocab[w]] += 1
        return v / (np.linalg.norm(v) or 1)

    def embed_documents(self, texts):
        return np.array([self._vec(t) for t in texts])

    def embed_query(self, text):
        return self._vec(text)


class PreferMaternity:
    def score(self, query, texts):
        return np.array([1.0 if "Maternity" in t else 0.0 for t in texts])


def test_rrf_rewards_agreement():
    # item 2 is 2nd in both lists; items 0 and 3 are 1st in one list but LAST in the other
    assert rrf([[0, 2, 1, 3], [3, 2, 1, 0]])[0] == 2
    assert rrf([[5, 6]], k=60) == [5, 6]


def test_short_clause_is_one_piece_long_clause_overlaps():
    long = clause("X", " ".join(f"w{i}" for i in range(100)))
    pieces = make_pieces([CLAUSES[0], long], size=40, overlap=10)
    assert pieces[0].text == CLAUSES[0].text
    long_pieces = [p for p in pieces if p.clause_index == 1]
    assert len(long_pieces) == 3  # starts at words 0, 30, 60
    assert long_pieces[1].text.split()[0] == "w30"  # 10-word overlap with the first piece


def test_best_per_clause_takes_max_piece():
    scores = best_per_clause(np.array([0.1, 0.9, 0.5]), np.array([0, 1, 1]), 2)
    assert scores.tolist() == [0.1, 0.9]


def test_bm25_finds_keyword_clause():
    hits = Retriever(CLAUSES).search("room rent limit", k=1, method="bm25")
    assert hits[0].clause.clause_id == "C.I.1"


def test_hybrid_with_embedder():
    retriever = Retriever(CLAUSES, embedder=FakeEmbedder())
    assert retriever.search("cataract eye limit", k=1)[0].clause.clause_id == "C.I.3"


def test_reranker_reorders_top_results():
    retriever = Retriever(CLAUSES, embedder=FakeEmbedder(), reranker=PreferMaternity())
    assert retriever.search("room rent", k=1)[0].clause.clause_id == "D.I.18"
    assert retriever.search("room rent", k=1, rerank=False)[0].clause.clause_id == "C.I.1"


def test_vector_search_without_embedder_fails_clearly():
    with pytest.raises(ValueError):
        Retriever(CLAUSES).rank("anything", method="vector")
