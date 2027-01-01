"""Try it:
python -m clausecheck.claims "4 days in a Rs.6,000 room, surgeon Rs.30,000" --si 300000
"""

import argparse
from decimal import Decimal

from dotenv import load_dotenv

from clausecheck.claims.calculator import PolicyTerms
from clausecheck.claims.parser import assess_claim
from clausecheck.llm import get_llm


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("claim", help="the claim in plain words, with amounts")
    parser.add_argument("--si", required=True, help="sum insured, e.g. 300000")
    args = parser.parse_args()

    load_dotenv()
    result = assess_claim(args.claim, PolicyTerms(sum_insured=Decimal(args.si)), get_llm())
    if result.needs_review:
        print("needs_review:", result.reason)
        return
    for s in result.payout.steps:
        print(f"{s.amount:>12}  [{s.clause_id:8}] {s.what}")
    print(f"Claimed {result.payout.claimed}  ->  Payable {result.payout.payable}")


if __name__ == "__main__":
    main()
