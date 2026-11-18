"""Conversation memory: recent turns for follow-up questions."""
import logging
import re

from .llm import LLM
from .models import Turn

log = logging.getLogger(__name__)

_CITATION_MARK = re.compile(r"\s*\[\d+\]")

REWRITE_SYSTEM = (
    "You turn the user's latest question into a standalone search query. "
    "Use the conversation only to resolve references such as 'it', 'that', 'the same' "
    "or 'and for MSME?'. Do not answer the question and do not add facts. "
    "If the question is already standalone, return it unchanged. "
    'Reply with JSON: {"query": "<standalone query>"}.'
)


def recent(history: list[Turn] | None, max_turns: int) -> list[Turn]:
    """The last `max_turns` turns (none when max_turns <= 0)."""
    if not history or max_turns <= 0:
        return []
    return history[-max_turns:]


def format_history(turns: list[Turn]) -> str:
    """Plain transcript. [n] markers are removed so they cannot be confused
    with the passage numbers of the current answer."""
    lines: list[str] = []
    for t in turns:
        lines.append(f"User: {t.question.strip()}")
        lines.append(f"Assistant: {_CITATION_MARK.sub('', t.answer).strip()}")
    return "\n".join(lines)


def standalone_query(llm: LLM, query: str, turns: list[Turn]) -> str:
    """Rewrite a follow-up into a self-contained search query. Falls back to the
    original question if the rewrite fails, so memory never breaks answering."""
    if not turns:
        return query
    try:
        data = llm.chat_json(
            REWRITE_SYSTEM,
            f"Conversation:\n{format_history(turns)}\n\nLatest question: {query}",
        )
        rewritten = str(data.get("query", "")).strip()
        return rewritten or query
    except Exception:
        log.exception("Query rewrite failed; searching with the original question")
        return query
