"""Cut long clauses into small overlapping pieces for searching.

One vector for a 2,000-character clause is a blurry average of everything in it. Searching ~40-word
pieces and giving each clause its BEST piece's score finds the right clause far more often, while
citations still point to the whole clause.
"""

from dataclasses import dataclass

import numpy as np

from clausecheck.ingest import Clause


@dataclass
class Piece:
    clause_index: int  # position of the parent clause in the clause list
    text: str


def make_pieces(clauses: list[Clause], size: int = 40, overlap: int = 10) -> list[Piece]:
    pieces: list[Piece] = []
    for ci, clause in enumerate(clauses):
        words = clause.text.split()
        if len(words) <= size:
            pieces.append(Piece(ci, clause.text))
            continue
        # overlap so a sentence cut at a piece border still appears whole in one piece
        for start in range(0, len(words), size - overlap):
            pieces.append(Piece(ci, " ".join(words[start : start + size])))
            if start + size >= len(words):
                break
    return pieces


def best_per_clause(piece_scores: np.ndarray, owner: np.ndarray, n_clauses: int) -> np.ndarray:
    """Clause score = max score over its pieces."""
    best = np.full(n_clauses, -np.inf)
    np.maximum.at(best, owner, piece_scores)
    return best
