"""The LLM providers: OpenAI, or Gemini on Vertex AI. Pick one with LLM_PROVIDER.

Both fill the same Pydantic forms, so search, citation checks and the calculator don't care which
one answered. Settings (environment or .env):
  LLM_PROVIDER = openai (default) | gemini
  OpenAI: OPENAI_API_KEY, OPENAI_MODEL
  Gemini: GOOGLE_CLOUD_PROJECT, GEMINI_MODEL, GEMINI_LOCATION. No API key: it signs in with Google's
          Application Default Credentials.
"""

import os
import threading
import time
from typing import Any

from pydantic import BaseModel

from clausecheck.answer.schema import Answer
from clausecheck.claims.parser import ParsedClaim


class StructuredLLM:
    """Shared part: what we ask for, and how much it used. Each provider only adds `_call`."""

    def __init__(self, model: str):
        self.model = model
        self.calls = self.input_tokens = self.output_tokens = 0
        self.seconds = 0.0
        self._lock = threading.Lock()  # evals and the API call this from several threads

    def _call[T: BaseModel](self, system: str, text: str, form: type[T]) -> tuple[T, int, int]:
        """Returns the filled form, input tokens and output tokens."""
        raise NotImplementedError

    def _parse[T: BaseModel](self, system: str, text: str, form: type[T]) -> T:
        start = time.perf_counter()
        filled, tokens_in, tokens_out = self._call(system, text, form)
        with self._lock:
            self.calls += 1
            self.input_tokens += tokens_in
            self.output_tokens += tokens_out
            self.seconds += time.perf_counter() - start
        return filled

    def ask(self, system: str, prompt: str) -> Answer:
        return self._parse(system, prompt, Answer)

    def extract(self, system: str, text: str) -> ParsedClaim:
        return self._parse(system, text, ParsedClaim)

    def usage(self) -> str:
        avg = self.seconds / self.calls if self.calls else 0
        return (
            f"{self.model}: {self.calls} calls, {self.input_tokens} tokens in, "
            f"{self.output_tokens} out, {avg:.1f}s per call"
        )


class OpenAILLM(StructuredLLM):
    def __init__(self, model: str | None = None, client: Any = None):
        from openai import OpenAI

        super().__init__(model or os.getenv("OPENAI_MODEL", "gpt-4.1-mini"))
        self.client = client or OpenAI()  # reads OPENAI_API_KEY from the environment

    def _call[T: BaseModel](self, system: str, text: str, form: type[T]) -> tuple[T, int, int]:
        r = self.client.responses.parse(
            model=self.model, instructions=system, input=text, text_format=form, temperature=0
        )
        if r.output_parsed is None:  # e.g. the model refused
            raise RuntimeError(f"{self.model} returned no answer")
        return r.output_parsed, r.usage.input_tokens, r.usage.output_tokens


class GeminiLLM(StructuredLLM):
    def __init__(self, model: str | None = None, client: Any = None):
        super().__init__(model or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"))
        self.client = client or self._vertex_client()

    @staticmethod
    def _vertex_client():
        from google import genai
        from google.genai import types

        project = os.getenv("GOOGLE_CLOUD_PROJECT")
        if not project:  # fail here with a clear message, not on the first question
            raise RuntimeError("Set GOOGLE_CLOUD_PROJECT to use Gemini")
        return genai.Client(
            vertexai=True,
            project=project,
            location=os.getenv("GEMINI_LOCATION", "global"),
            # timeout is in milliseconds; retry short-lived errors such as 429 (too many requests)
            http_options=types.HttpOptions(
                timeout=60_000, retry_options=types.HttpRetryOptions(attempts=4)
            ),
        )

    def _call[T: BaseModel](self, system: str, text: str, form: type[T]) -> tuple[T, int, int]:
        r = self.client.models.generate_content(
            model=self.model,
            contents=text,
            config={
                "system_instruction": system,
                "temperature": 0,
                "response_mime_type": "application/json",
                "response_json_schema": form.model_json_schema(),
            },
        )
        if not r.text:  # blocked or cut off
            reason = r.candidates[0].finish_reason if r.candidates else "blocked prompt"
            raise RuntimeError(f"{self.model} returned no answer ({reason})")
        u = r.usage_metadata
        # "thinking" tokens are billed as output, so count them
        out = (u.candidates_token_count or 0) + (u.thoughts_token_count or 0)
        return form.model_validate_json(r.text), u.prompt_token_count or 0, out


PROVIDERS = {"openai": OpenAILLM, "gemini": GeminiLLM}


def get_llm(provider: str | None = None, model: str | None = None) -> StructuredLLM:
    name = (provider or os.getenv("LLM_PROVIDER") or "openai").lower()
    if name not in PROVIDERS:
        raise ValueError(f"Unknown LLM_PROVIDER {name!r}, use one of {sorted(PROVIDERS)}")
    return PROVIDERS[name](model)
