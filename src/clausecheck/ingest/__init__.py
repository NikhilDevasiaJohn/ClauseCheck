"""PDF → lines → clauses."""

from clausecheck.ingest.chunker import Clause, split_into_clauses
from clausecheck.ingest.pdf import read_lines


def load_clauses(pdf_path) -> list[Clause]:
    return split_into_clauses(read_lines(pdf_path))


__all__ = ["Clause", "load_clauses", "read_lines", "split_into_clauses"]
