"""Ask the LLM, then check its citations before trusting the answer."""

import os
import re
from typing import Protocol

from openai import OpenAI

from clausecheck.answer.prompt import SYSTEM, build_prompt
from clausecheck.answer.schema import Answer, DroppedCitation, FinalAnswer, SourcedCitation
from clausecheck.retrieval import Hit


class LLM(Protocol):
    def ask(self, system: str, prompt: str) -> Answer: ...


class OpenAILLM:
    def __init__(self, model: str | None = None):

        self.client = OpenAI()  # reads OPENAI_API_KEY from the environment
        self.model = model or os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

    def ask(self, system: str, prompt: str) -> Answer:
        # structured output: the reply is parsed straight into our Answer model
        response = self.client.responses.parse(
            model=self.model,
            instructions=system,
            input=prompt,
            text_format=Answer,
            temperature=0,
        )
        return response.output_parsed


# Section D = Exclusions, Annexure A = lists of items the policy does not pay for
EXCLUSION_PREFIXES = ("D.", "ANNEX-A.")
# Section headings ("D. EXCLUSIONS The Company shall not be liable ... in respect of:") name
# nothing: the model cited D.title to call gym fees "not covered" (eval q055), so they don't count.
EXCLUSION_HEADINGS = ("D.title", "D.I.title", "D.II.title", "ANNEX-A.title")


def _is_exclusion(clause_id: str) -> bool:
    return clause_id.startswith(EXCLUSION_PREFIXES) and clause_id not in EXCLUSION_HEADINGS


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("’", "'")).lower().strip()


def _letters(text: str) -> str:
    # only letters and digits, so spaces, dashes and brackets from the PDF don't matter
    return "".join(re.findall(r"[a-z0-9]+", text.lower()))


def _quote_found(quote: str, clause_text: str, min_chars: int = 15) -> bool:
    # GPT may skip words with "..."; then every piece must be in the clause, in any order
    parts = [_letters(p) for p in re.split(r"\.\.\.|…", quote)]
    parts = [p for p in parts if p]
    text = _letters(clause_text)
    # min_chars: a tiny quote like "covered" proves nothing
    return sum(map(len, parts)) >= min_chars and all(p in text for p in parts)


def answer_question(question: str, hits: list[Hit], llm: LLM) -> FinalAnswer:
    raw = llm.ask(SYSTEM, build_prompt(question, hits))
    given = {h.clause.clause_id: h.clause for h in hits}

    checked, dropped = [], []
    for c in raw.citations:
        c = c.model_copy(update={"clause_id": c.clause_id.strip("[] ")})  # "[C.I.1]" → "C.I.1"
        clause = given.get(c.clause_id)
        # keep a citation only if we gave that clause AND the quote really is in it
        if not clause:
            dropped.append(DroppedCitation(**c.model_dump(), reason="clause not given"))
        elif _quote_found(c.quote, clause.text):
            checked.append(SourcedCitation(**c.model_dump(), page=clause.page_start))
        else:
            dropped.append(DroppedCitation(**c.model_dump(), reason="quote not in clause"))

    # "not covered" must point at an exclusion; otherwise the policy just doesn't mention it
    no_exclusion = raw.decision == "not_covered" and not any(
        _is_exclusion(c.clause_id) for c in checked
    )
    abstain = raw.decision == "needs_review" or not checked or no_exclusion
    decision = "needs_review" if abstain else raw.decision
    # rule in Python, not in the prompt: covered + any limit/wait/co-pay = partly covered
    if decision == "covered" and raw.conditions:
        decision = "partly_covered"

    return FinalAnswer(
        decision=decision,
        reasoning=raw.reasoning,
        payable_amount=raw.payable_amount,
        conditions=raw.conditions,
        citations=checked,
        dropped=dropped,
        abstained=abstain,
    )
