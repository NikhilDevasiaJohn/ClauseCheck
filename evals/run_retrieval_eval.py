"""Score clause search on the golden set.

    python evals/run_retrieval_eval.py              # all setups
    python evals/run_retrieval_eval.py --misses     # also list questions not found in the top 3

A hit = a retrieved clause CONTAINS a gold evidence quote, so labels survive chunking changes.
Metrics: hit@1, hit@3 (is a correct clause in the top 1 / top 3) and MRR (mean of 1/rank).
"""

import argparse
import json
import re
from pathlib import Path

from clausecheck.ingest import load_clauses
from clausecheck.retrieval import Retriever
from clausecheck.retrieval.models import CrossEncoderReranker, SentenceTransformerEmbedder

ROOT = Path(__file__).resolve().parents[1]


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("’", "'")).lower()


def first_hit(order, clauses, gold, max_rank=10):
    for rank, i in enumerate(order[:max_rank], start=1):
        if any(norm(g["evidence"]) in norm(clauses[i].text) for g in gold):
            return rank
    return None  # not in the top max_rank


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", default=ROOT / "data/raw/arogya_sanjeevani_godigit.pdf")
    parser.add_argument("--golden", default=ROOT / "evals/golden/questions.jsonl")
    parser.add_argument("--misses", action="store_true", help="list questions missed in the top 3")
    args = parser.parse_args()

    clauses = load_clauses(args.pdf)
    golden = [json.loads(line) for line in Path(args.golden).open()]
    tests = [g for g in golden if not g["should_abstain"]]  # out-of-scope ones have no clause
    print(f"{len(clauses)} clauses | {len(tests)} answerable questions of {len(golden)}\n")

    retriever = Retriever(clauses, SentenceTransformerEmbedder(), CrossEncoderReranker())
    setups = {
        "BM25": ("bm25", False),
        "Vector": ("vector", False),
        "Hybrid": ("hybrid", False),
        "Hybrid+rerank": ("hybrid", True),
    }

    print(f"{'setup':16}{'hit@1':>8}{'hit@3':>8}{'MRR':>7}")
    for name, (method, rerank) in setups.items():
        ranks = [
            first_hit(retriever.rank(t["question"], method, rerank), clauses, t["gold"])
            for t in tests
        ]
        n = len(tests)
        hit1 = sum(r == 1 for r in ranks)
        hit3 = sum(r is not None and r <= 3 for r in ranks)
        mrr = sum(1 / r for r in ranks if r) / n
        print(f"{name:16}{hit1:>5}/{n}{hit3:>5}/{n}{mrr:>7.2f}")
        if args.misses:
            for t, r in zip(tests, ranks, strict=True):
                if r is None or r > 3:
                    print(f"    miss (rank {r or '>10'}): {t['question']}")


if __name__ == "__main__":
    main()
