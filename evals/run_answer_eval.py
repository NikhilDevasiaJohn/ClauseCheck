"""Score the full answer step (search → LLM → citation check) on the golden set.

python evals/run_answer_eval.py            # all 55 questions (~55 GPT calls)
python evals/run_answer_eval.py --limit 5  # quick try on the first 5
"""

import argparse
import json
from pathlib import Path

from dotenv import load_dotenv

from clausecheck.answer.answerer import OpenAILLM, _norm, answer_question
from clausecheck.ingest import load_clauses
from clausecheck.retrieval import Retriever
from clausecheck.retrieval.models import CrossEncoderReranker, SentenceTransformerEmbedder

ROOT = Path(__file__).resolve().parents[1]


def pct(good: int, total: int) -> str:
    return f"{good}/{total} ({good / total:.0%})" if total else "n/a"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", default=ROOT / "data/raw/arogya_sanjeevani_godigit.pdf")
    parser.add_argument("--golden", default=ROOT / "evals/golden/questions.jsonl")
    parser.add_argument("--out", default=ROOT / "evals/results/answer_eval.jsonl")
    parser.add_argument("-k", type=int, default=5)
    parser.add_argument("--limit", type=int, help="only the first N questions")
    args = parser.parse_args()

    load_dotenv()
    clauses = load_clauses(args.pdf)
    by_id = {c.clause_id: c for c in clauses}
    retriever = Retriever(clauses, SentenceTransformerEmbedder(), CrossEncoderReranker())
    llm = OpenAILLM()

    rows = [json.loads(line) for line in Path(args.golden).read_text().splitlines() if line]
    rows = rows[: args.limit] if args.limit else rows

    dec_ok = dec_n = cite_ok = cite_n = abst_ok = dropped_n = unans_ok = unans_n = 0
    results = []
    for row in rows:
        ans = answer_question(row["question"], retriever.search(row["question"], k=args.k), llm)

        # decision: skip info-only questions (expected_decision is null)
        dec_right = None
        if row["expected_decision"]:
            dec_right = ans.decision == row["expected_decision"]
            dec_n += 1
            dec_ok += dec_right

        # citation: some checked citation's clause contains a gold evidence quote
        cite_right = None
        if not row["should_abstain"]:
            cited = [by_id[c.clause_id].text for c in ans.citations]
            cite_right = any(_norm(g["evidence"]) in _norm(t) for g in row["gold"] for t in cited)
            cite_n += 1
            cite_ok += cite_right

        abst_right = ans.abstained == row["should_abstain"]
        abst_ok += abst_right
        if row["should_abstain"]:  # Phase 4 gate: abstain recall on the unanswerable set
            unans_n += 1
            unans_ok += ans.abstained

        mark = "ok " if dec_right is not False and cite_right is not False and abst_right else "X  "
        print(
            f"{mark}{row['id']} want={row['expected_decision']} got={ans.decision} "
            f"cited={[c.clause_id for c in ans.citations]}"
        )
        for d in ans.dropped:  # show what the citation check threw out, and why
            print(f"     dropped {d.clause_id} ({d.reason}): {d.quote!r}")
        dropped_n += len(ans.dropped)
        results.append(
            {
                "id": row["id"],
                "question": row["question"],
                "expected": row["expected_decision"],
                "decision_ok": dec_right,
                "citation_ok": cite_right,
                "abstain_ok": abst_right,
                **ans.model_dump(),
            }
        )

    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text("\n".join(json.dumps(r) for r in results) + "\n")

    print(f"\nDecision accuracy : {pct(dec_ok, dec_n)}")
    print(f"Citation hit      : {pct(cite_ok, cite_n)}")
    print(f"Abstain accuracy  : {pct(abst_ok, len(rows))}")
    print(f"Unanswerable      : {pct(unans_ok, unans_n)} abstained (gate ≥ 90%)")
    print(f"Dropped citations : {dropped_n}")
    print(f"Saved → {args.out}")


if __name__ == "__main__":
    main()
