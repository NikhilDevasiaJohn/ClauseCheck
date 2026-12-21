"""Hybrid clause search: BM25 + embeddings fused with RRF, then an optional cross-encoder rerank.

Best setup on the 44-question golden set (notebook 01): hybrid + pieces + rerank.
"""

import re
from dataclasses import dataclass
from typing import Literal

import numpy as np
from rank_bm25 import BM25Okapi

from clausecheck.ingest import Clause
from clausecheck.retrieval.models import Embedder, Reranker
from clausecheck.retrieval.pieces import best_per_clause, make_pieces

Method = Literal["bm25", "vector", "hybrid"]


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def order_by(scores: np.ndarray) -> list[int]:
    """Indexes sorted best-first (stable, so ties keep document order)."""
    return [int(i) for i in np.argsort(-scores, kind="stable")]


def rrf(rankings: list[list[int]], k: int = 60) -> list[int]:
    """Reciprocal Rank Fusion: score = sum of 1 / (k + rank). Uses ranks only, so the lists'
    raw scores (BM25 ~0-15, cosine ~0-1) never need to be on the same scale."""
    fused: dict[int, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            fused[item] = fused.get(item, 0.0) + 1 / (k + rank)
    return sorted(fused, key=lambda item: -fused[item])


@dataclass
class Hit:
    rank: int
    clause: Clause


class Retriever:
    def __init__(
        self,
        clauses: list[Clause],
        embedder: Embedder | None = None,
        reranker: Reranker | None = None,
        piece_size: int = 40,
        piece_overlap: int = 10,
        rerank_top_n: int = 20,
    ):
        self.clauses = clauses
        self.embedder = embedder
        self.reranker = reranker
        self.rerank_top_n = rerank_top_n
        self.pieces = make_pieces(clauses, piece_size, piece_overlap)
        self.owner = np.array([p.clause_index for p in self.pieces])  # piece → its clause
        self.bm25 = BM25Okapi([tokenize(p.text) for p in self.pieces])
        self.piece_vecs = (
            embedder.embed_documents([p.text for p in self.pieces]) if embedder else None
        )

    def _to_clauses(self, piece_scores: np.ndarray) -> list[int]:
        return order_by(best_per_clause(piece_scores, self.owner, len(self.clauses)))

    def bm25_rank(self, query: str) -> list[int]:
        return self._to_clauses(self.bm25.get_scores(tokenize(query)))

    def vector_rank(self, query: str) -> list[int]:
        if self.embedder is None or self.piece_vecs is None:
            raise ValueError("vector search needs an embedder")
        return self._to_clauses(self.piece_vecs @ self.embedder.embed_query(query))

    def _rerank(self, query: str, order: list[int]) -> list[int]:
        assert self.reranker is not None
        candidates = order[: self.rerank_top_n]
        wanted = set(candidates)
        cand_pieces = [p for p in self.pieces if p.clause_index in wanted]  # pieces fit 512 tokens
        scores = self.reranker.score(query, [p.text for p in cand_pieces])
        best: dict[int, float] = {}
        for piece, score in zip(cand_pieces, scores, strict=True):
            best[piece.clause_index] = max(best.get(piece.clause_index, -np.inf), float(score))
        return sorted(candidates, key=lambda ci: -best[ci]) + order[self.rerank_top_n :]

    def rank(self, query: str, method: Method = "hybrid", rerank: bool = True) -> list[int]:
        """All clause indexes, best first."""
        if method == "bm25":
            order = self.bm25_rank(query)
        elif method == "vector":
            order = self.vector_rank(query)
        else:
            if self.embedder is None:  # no embedder → hybrid falls back to keyword search
                order = self.bm25_rank(query)
            else:
                order = rrf([self.bm25_rank(query), self.vector_rank(query)])
        if rerank and self.reranker is not None:
            order = self._rerank(query, order)
        return order

    def search(
        self, query: str, k: int = 5, method: Method = "hybrid", rerank: bool = True
    ) -> list[Hit]:
        order = self.rank(query, method, rerank)
        return [Hit(rank=r, clause=self.clauses[i]) for r, i in enumerate(order[:k], start=1)]
