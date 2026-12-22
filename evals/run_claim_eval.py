"""Score full claim assessment (coverage check → payout) on the golden claims.

python evals/run_claim_eval.py

A claim is right when the payable amount is EXACTLY right, or, for claims that must not be paid,
when there is no payout and the decision matches.
"""

import json
from decimal import Decimal
from pathlib import Path

from dotenv import load_dotenv

from clausecheck.answer.answerer import OpenAILLM
from clausecheck.claims.assess import assess_full
from clausecheck.claims.calculator import PolicyTerms
from clausecheck.claims.parser import OpenAIClaimLLM
from clausecheck.ingest import load_clauses
from clausecheck.retrieval import Retriever
from clausecheck.retrieval.models import CrossEncoderReranker, SentenceTransformerEmbedder

ROOT = Path(__file__).resolve().parents[1]


def main():
    load_dotenv()
    clauses = load_clauses(ROOT / "data/raw/arogya_sanjeevani_godigit.pdf")
    retriever = Retriever(clauses, SentenceTransformerEmbedder(), CrossEncoderReranker())
    answer_llm, claim_llm = OpenAILLM(), OpenAIClaimLLM()
    golden = ROOT / "evals/golden/claims.jsonl"
    rows = [json.loads(line) for line in golden.open() if line.strip()]

    right = 0
    for row in rows:
        terms = PolicyTerms(sum_insured=Decimal(row["sum_insured"]))
        a = assess_full(row["treatment"], row["text"], terms, retriever, answer_llm, claim_llm)
        want = row["expected_payable"]
        if want is None:  # must NOT pay, with the right decision
            ok = a.payable is None and a.decision == row["expected_decision"]
        else:
            ok = a.payable == Decimal(want)
        right += ok
        cited = [c.clause_id for c in a.citations]
        print(
            f"{'ok ' if ok else 'X  '}{row['id']} want={want or row['expected_decision']} "
            f"got={a.payable or a.decision} cited={cited}"
        )
        if not ok:
            print(f"     why: {a.reasoning[:200]}")

    print(f"\nExactly right: {right}/{len(rows)} ({right / len(rows):.0%})")


if __name__ == "__main__":
    main()
