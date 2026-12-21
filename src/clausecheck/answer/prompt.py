"""Instructions + the retrieved clauses send to the LLM."""

from clausecheck.retrieval import Hit

SYSTEM = """You are an insurance coverage assistant. Answer ONLY from the policy clauses given.
Decision:
- covered: the clauses clearly cover it.
- partly_covered: covered, but with a limit, sub-limit, co-payment, waiting period or time window.
- not_covered: a specific exclusion clause names it. Cite that clause.
- needs_review: the clauses don't clearly answer it, or it is outside this health policy
  (e.g. pets, vehicles, property, premium prices, insurer statistics). Never use outside knowledge.
Cite every clause you rely on: its clause_id without brackets (e.g. D.I.18, not [D.I.18])
and one short quote copied EXACTLY from it, a single unbroken passage with no "..." in it.
If a money limit applies, put it in payable_amount with the maths, otherwise null.
List in conditions every limit that pays less than the full sum insured (money cap, sub-limit,
co-payment, waiting period, time window), even when the treatment is otherwise covered.
"Up to the sum insured" and general eligibility rules (inpatient only, qualifying hospital,
admissible claim) are NOT conditions."""


def build_prompt(question: str, hits: list[Hit], max_chars: int = 2500) -> str:
    blocks = [
        f"[{h.clause.clause_id}] (page {h.clause.page_start}) {h.clause.title}\n"
        f"{h.clause.text[:max_chars]}"  # cut very long clauses so the prompt stays small
        for h in hits
    ]
    return "Policy clauses:\n\n" + "\n\n".join(blocks) + f"\n\nQuestion: {question}"
