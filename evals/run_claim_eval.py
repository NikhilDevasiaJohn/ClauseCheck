"""Score full claim assessment (coverage check → payout) on the golden claims.

python evals/run_claim_eval.py
python evals/run_claim_eval.py --provider gemini --model gemini-3.8-flash

A claim is right when the payable amount is EXACTLY right, or, for claims that must not be paid,
when there is no payout and the decision matches.
"""

import argparse
import json
from decimal import Decimal

from common import ROOT, add_llm_args, load_retriever, run_all
from dotenv import load_dotenv

from clausecheck.claims.assess import assess_full
from clausecheck.claims.calculator import PolicyTerms
from clausecheck.llm import get_llm


def main():
    parser = argparse.ArgumentParser()
    add_llm_args(parser)
    args = parser.parse_args()

    load_dotenv()
    retriever = load_retriever()
    llm = get_llm(args.provider, args.model)
    golden = ROOT / "evals/golden/claims.jsonl"
    rows = [json.loads(line) for line in golden.open() if line.strip()]

    def assess(row):
        terms = PolicyTerms(sum_insured=Decimal(row["sum_insured"]))
        return assess_full(row["treatment"], row["text"], terms, retriever, llm, llm)

    right = 0
    for row, a in zip(rows, run_all(assess, rows, args.workers), strict=True):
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

    print(f"\nUsage: {llm.usage()}")
    print(f"Exactly right: {right}/{len(rows)} ({right / len(rows):.0%})")


if __name__ == "__main__":
    main()
