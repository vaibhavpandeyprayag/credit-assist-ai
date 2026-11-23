"""Intake agent: map the customer's words to a product and a category, and parse detail answers."""
from __future__ import annotations

from typing import Any

from app import llm
from app.agents.intake import prompts, tools
from app.agents.intake.schemas import CategoryChoice, ParsedAnswers, ProductChoice
from app.specs.models import ApplicationDetail, Category, Product

validate = tools.validate
display = tools.display
parse_number = tools.parse_number
parse_date = tools.parse_date


async def pick_product(message: str, products: list[Product]) -> Product | None:
    if not message.strip() or not products:
        return None
    listing = "PRODUCTS\n" + "\n".join(f"- {p.product_id}: {p.name}. {p.description}" for p in products)
    r = await llm.structured(ProductChoice, llm.messages(listing, prompts.PICK_PRODUCT.format(message=message)), "low")
    return next((p for p in products if p.product_id == r.product_id), None)


async def pick_category(message: str, categories: list[Category]) -> Category | None:
    if len(categories) == 1:
        return categories[0]
    if not message.strip() or not categories:
        return None
    listing = "APPLICANT CATEGORIES\n" + "\n".join(f"- {c.name}: {c.definition}" for c in categories)
    r = await llm.structured(CategoryChoice, llm.messages(listing, prompts.PICK_CATEGORY.format(message=message)),
                             "low")
    return next((c for c in categories if r.category and c.name.casefold() == r.category.casefold()), None)


async def parse_answers(message: str, details: list[ApplicationDetail], current: ApplicationDetail) -> dict[str, Any]:
    """Raw answers by key for the open questions the message answers (validated by the caller)."""
    listing = "OPEN QUESTIONS\n" + "\n".join(
        f"- {d.key}: {d.question}" + (f" Options: {', '.join(d.allowed_values)}." if d.allowed_values else "")
        for d in details)
    r = await llm.structured(ParsedAnswers, llm.messages(
        listing, prompts.PARSE_ANSWERS.format(current=current.question, message=message)), "low")
    keys = {d.key for d in details}
    return {a.key: a.value for a in r.answers if a.key in keys and a.value.strip()}
