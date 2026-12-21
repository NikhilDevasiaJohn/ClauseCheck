"""Ask the LLM, then check its citations before trusting the answer."""

import os
import re
from typing import Protocol

from openai import OpenAI

from clausecheck.answer.prompt import SYSTEM, build_prompt
from clausecheck.answer.schema import Answer, FinalAnswer, SourcedCitation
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
            model=self.model, instructions=system, input=prompt, text_format=Answer
        )
        return response.output_parsed


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("’", "'")).lower().strip()


def answer_question(question: str, hits: list[Hit], llm: LLM) -> FinalAnswer:
    raw = llm.ask(SYSTEM, build_prompt(question, hits))
    given = {h.clause.clause_id: h.clause for h in hits}

    checked = []
    for c in raw.citations:
        clause = given.get(c.clause_id)
        # keep a citation only if we gave that clause AND the quote really is in it
        if clause and _norm(c.quote) and _norm(c.quote) in _norm(clause.text):
            checked.append(SourcedCitation(**c.model_dump(), page=clause.page_start))

    abstain = raw.decision == "needs_review" or not checked
    return FinalAnswer(
        decision="needs_review" if abstain else raw.decision,
        reasoning=raw.reasoning,
        payable_amount=raw.payable_amount,
        citations=checked,
        abstained=abstain,
    )
