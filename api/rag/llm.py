import json
import logging
import re
import time
from typing import Any, Callable, TypeVar

from openai import OpenAI, RateLimitError

from .config import RagSettings

log = logging.getLogger(__name__)
T = TypeVar("T")

# Providers often say how long to wait, e.g. "Please retry in 39.97s".
_RETRY_IN = re.compile(r"retry in ([\d.]+)\s*s", re.I)


class LLM:
    """Thin wrapper over the OpenAI API: embeddings and JSON chat."""

    def __init__(self, settings: RagSettings):
        self.s = settings
        self._client: OpenAI | None = None
        self._embed_client: OpenAI | None = None

    @property
    def client(self) -> OpenAI:
        if self._client is None:
            self._client = OpenAI(api_key=self.s.openai_api_key)
        return self._client

    @property
    def embed_client(self) -> OpenAI:
        if self._embed_client is None:
            self._embed_client = OpenAI(
                api_key=self.s.embedding_api_key or self.s.openai_api_key,
                base_url=self.s.embedding_base_url,  # None = default OpenAI URL
            )
        return self._embed_client

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        # Ask the provider for the size the vector index expects.
        kwargs: dict[str, Any] = {"dimensions": self.s.embedding_dimensions}
        size = self.s.embedding_batch_size
        for i in range(0, len(texts), size):
            batch = texts[i : i + size]
            resp = self._with_rate_limit_retry(
                lambda: self.embed_client.embeddings.create(
                    model=self.s.embedding_model, input=batch, **kwargs
                )
            )
            vectors.extend(item.embedding for item in resp.data)

        got = len(vectors[0]) if vectors else self.s.embedding_dimensions
        if got != self.s.embedding_dimensions:
            raise ValueError(
                f"Embedding model returned {got} dimensions but RAG_EMBEDDING_DIMENSIONS="
                f"{self.s.embedding_dimensions}. Fix the setting and recreate the vector index."
            )
        return vectors

    def _with_rate_limit_retry(self, call: Callable[[], T]) -> T:
        """Run `call`, waiting and retrying when the provider returns 429."""
        for attempt in range(self.s.rate_limit_max_retries + 1):
            try:
                return call()
            except RateLimitError as e:
                if attempt == self.s.rate_limit_max_retries:
                    raise
                m = _RETRY_IN.search(str(e))
                wait = float(m.group(1)) + 1 if m else self.s.rate_limit_default_wait
                wait = min(wait, self.s.rate_limit_max_wait)
                log.warning("Rate limited (attempt %d), waiting %.0fs", attempt + 1, wait)
                time.sleep(wait)
        raise AssertionError("unreachable")

    def embed_query(self, text: str) -> list[float]:
        return self.embed([text])[0]

    def chat_json(self, system: str, user: str) -> dict[str, Any]:
        kwargs: dict[str, Any] = {}
        if self.s.llm_temperature is not None:
            kwargs["temperature"] = self.s.llm_temperature
        resp = self.client.chat.completions.create(
            model=self.s.llm_model,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            **kwargs,
        )
        return json.loads(resp.choices[0].message.content or "{}")
