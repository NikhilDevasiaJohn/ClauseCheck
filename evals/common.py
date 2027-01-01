"""Shared by the LLM evals: --provider/--model options, the retriever, and parallel rows."""

import argparse
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from clausecheck.ingest import load_clauses
from clausecheck.retrieval import Retriever
from clausecheck.retrieval.models import CrossEncoderReranker, SentenceTransformerEmbedder

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / "data/raw/arogya_sanjeevani_godigit.pdf"


class OneAtATimeRetriever(Retriever):
    """Local models already use every CPU core, so searches queue; only LLM calls overlap."""

    _lock = threading.Lock()

    def search(self, *args, **kwargs):
        with self._lock:
            return super().search(*args, **kwargs)


def add_llm_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--provider", choices=["openai", "gemini"], help="default: LLM_PROVIDER")
    parser.add_argument("--model", help="default: the provider's model from .env")
    parser.add_argument("--workers", type=int, default=6, help="questions running at once")


def load_retriever(pdf: Path = PDF) -> Retriever:
    return OneAtATimeRetriever(
        load_clauses(pdf), SentenceTransformerEmbedder(), CrossEncoderReranker()
    )


def run_all(fn, rows: list, workers: int) -> list:
    """fn(row) for every row in parallel; results come back in the original order."""
    with ThreadPoolExecutor(workers) as pool:
        return list(pool.map(fn, rows))
