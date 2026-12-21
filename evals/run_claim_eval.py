"""Score claim assessment on the golden claims: is the payable amount EXACTLY right?

python evals/run_claim_eval.py
"""

import json
from decimal import Decimal
from pathlib import Path

from dotenv import load_dotenv

from clausecheck.claims.calculator import PolicyTerms
from clausecheck.claims.parser import OpenAIClaimLLM, assess_claim

ROOT = Path(__file__).resolve().parents[1]


def main():
    load_dotenv()
    llm = OpenAIClaimLLM()
    rows = [
        json.loads(line) for line in (ROOT / "evals/golden/claims.jsonl").open() if line.strip()
    ]

    right = 0
    for row in rows:
        result = assess_claim(
            row["text"], PolicyTerms(sum_insured=Decimal(row["sum_insured"])), llm
        )
        want = row["expected_payable"]
        if want is None:  # should refuse
            ok, got = (
                result.needs_review,
                "needs_review" if result.needs_review else result.payout.payable,
            )
        elif result.needs_review:
            ok, got = False, f"needs_review ({result.reason})"
        else:
            ok, got = result.payout.payable == Decimal(want), result.payout.payable
        right += ok
        print(f"{'ok ' if ok else 'X  '}{row['id']} want={want} got={got}")

    print(f"\nExactly right: {right}/{len(rows)} ({right / len(rows):.0%})")


if __name__ == "__main__":
    main()
