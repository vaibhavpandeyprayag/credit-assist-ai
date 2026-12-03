"""Model prices in USD per 1M tokens, and the cost of one call.

Prices are list prices as of December 2026 (OpenAI: gpt-6-luna; Groq: openai/gpt-oss-120b, cached input at
50%; Google AI Studio: gemini-embedding-2).
A model missing here is recorded without a cost (shown as "-" on the dashboard): add it to PRICES.
The cost is computed when the call is recorded, so a later price change does not rewrite history.
"""
from __future__ import annotations

from typing import TypedDict


class Price(TypedDict):
    input: float  # uncached input tokens
    cached_input: float  # input tokens served from the provider's prompt cache
    output: float  # output tokens (reasoning tokens included)


PRICES: dict[str, Price] = {
    "gpt-6-luna": {"input": 0.10, "cached_input": 0.01, "output": 0.50},
    "openai/gpt-oss-120b": {"input": 0.15, "cached_input": 0.075, "output": 0.60},  # Groq
    "gemini-embedding-2": {"input": 0.20, "cached_input": 0.20, "output": 0.0},
    "text-embedding-3-small": {"input": 0.02, "cached_input": 0.02, "output": 0.0},
}

PER = 1_000_000


def price_of(model: str) -> Price | None:
    return PRICES.get(model)


def cost(model: str, input_tokens: int | None, cached_tokens: int | None, output_tokens: int | None) -> float | None:
    """USD for one call; None when the model has no price or the provider reported no token usage."""
    p = price_of(model)
    if p is None or (input_tokens is None and output_tokens is None):
        return None
    cached = min(cached_tokens or 0, input_tokens or 0)
    uncached = (input_tokens or 0) - cached
    return (uncached * p["input"] + cached * p["cached_input"] + (output_tokens or 0) * p["output"]) / PER
