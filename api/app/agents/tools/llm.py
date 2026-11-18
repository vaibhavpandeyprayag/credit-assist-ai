"""OpenAI chat call that must return JSON matching a schema (structured outputs, strict)."""
import json
from functools import lru_cache
from typing import Any

from openai import OpenAI

from app.config import settings


class LLM:
    def __init__(self, api_key: str, model: str, timeout: float):
        self.model = model
        self.client = OpenAI(api_key=api_key, timeout=timeout, max_retries=2)

    def json(self, system: str, user: str, schema: dict[str, Any], name: str = "extraction") -> dict[str, Any]:
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            response_format={"type": "json_schema", "json_schema": {"name": name, "strict": True, "schema": schema}},
        )
        return json.loads(resp.choices[0].message.content or "{}")


@lru_cache
def get_llm() -> LLM:
    return LLM(settings.openai_api_key, settings.openai_model, settings.openai_timeout_seconds)
