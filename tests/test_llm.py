from types import SimpleNamespace as NS

import pytest

from clausecheck.answer.schema import Answer
from clausecheck.llm import GeminiLLM, OpenAILLM, get_llm

ANSWER = Answer(decision="covered", reasoning="r", payable_amount=None, conditions=[], citations=[])


def gemini(text, candidates=()):
    """GeminiLLM with a fake Google client that always replies `text` and records the request."""
    sent = {}
    usage = NS(prompt_token_count=100, candidates_token_count=20, thoughts_token_count=30)

    def generate_content(**kwargs):
        sent.update(kwargs)
        return NS(text=text, candidates=list(candidates), usage_metadata=usage)

    client = NS(models=NS(generate_content=generate_content))
    return GeminiLLM("gemini-test", client=client), sent


def test_gemini_reply_becomes_our_answer_and_tokens_are_counted():
    llm, sent = gemini(ANSWER.model_dump_json())
    assert llm.ask("rules", "question") == ANSWER
    assert sent["contents"] == "question" and sent["config"]["system_instruction"] == "rules"
    assert sent["config"]["temperature"] == 0
    # thinking tokens are billed as output
    assert (llm.calls, llm.input_tokens, llm.output_tokens) == (1, 100, 50)


def test_gemini_empty_reply_is_a_clear_error():
    llm, _ = gemini(None, [NS(finish_reason="SAFETY")])
    with pytest.raises(RuntimeError, match="SAFETY"):
        llm.ask("rules", "question")


def test_openai_reply_becomes_our_answer():
    reply = NS(output_parsed=ANSWER, usage=NS(input_tokens=10, output_tokens=5))
    llm = OpenAILLM("gpt-test", client=NS(responses=NS(parse=lambda **_: reply)))
    assert llm.ask("rules", "question") == ANSWER
    assert (llm.input_tokens, llm.output_tokens) == (10, 5)


def test_provider_comes_from_the_environment(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)
    with pytest.raises(RuntimeError, match="GOOGLE_CLOUD_PROJECT"):
        get_llm()


def test_unknown_provider_is_rejected():
    with pytest.raises(ValueError, match="Unknown LLM_PROVIDER"):
        get_llm("bedrock")
