"""Retrieval and prompt helpers for the QnA agent."""
import re

from app.rag.models import Citation, RetrievedChunk

CITE = re.compile(r"\[(\d+)\]")
MAX_CONTEXT_CHARS = 14000
HISTORY_TURNS = 3


def passages(chunks: list[RetrievedChunk]) -> tuple[str, list[RetrievedChunk]]:
    """Numbered passages for the prompt, within a size budget."""
    parts, used, total = [], [], 0
    for c in chunks:
        label = c.source + (f", {c.section}" if c.section else "") + (f", p.{c.page}" if c.page else "")
        block = f"[{len(used) + 1}] ({label})\n{c.text}"
        if used and total + len(block) > MAX_CONTEXT_CHARS:
            break
        parts.append(block)
        used.append(c)
        total += len(block)
    return "POLICY PASSAGES\n\n" + "\n\n".join(parts) + "\n\nEND OF PASSAGES", used


def cited(answer: str, used: list[RetrievedChunk]) -> list[Citation]:
    numbers = sorted({int(n) for n in CITE.findall(answer) if 1 <= int(n) <= len(used)})
    return [Citation.of(used[n - 1]) for n in numbers]


def history_text(history: list[dict]) -> str:
    """The last few turns as plain text, for query rewriting (markers stripped)."""
    turns = [h for h in history if h.get("text")][-2 * HISTORY_TURNS:]
    return "\n".join(f"{'Customer' if h['role'] == 'user' else 'Assistant'}: {CITE.sub('', h['text'])[:600]}"
                     for h in turns)
