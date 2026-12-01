"""Hybrid retrieval: Atlas Vector Search + Atlas Search, merged by reciprocal rank fusion.

Answers and specs use only the chunks returned here. Each chunk keeps its source, section and page.
`expand_parts=True` also returns the other parts of any table that chunk_pdf split into
"(part i/n)" chunks, so a retrieved table is always complete.
"""
import asyncio

from app import llm
from app.config import settings
from app.rag import store
from app.rag.models import RetrievedChunk
from app.rag.store import Filters

RRF_K = 60


def reciprocal_rank_fusion(ranked_lists: list[list[RetrievedChunk]], k: int = RRF_K) -> list[RetrievedChunk]:
    scores: dict[str, float] = {}
    by_id: dict[str, RetrievedChunk] = {}
    for results in ranked_lists:
        for rank, chunk in enumerate(results, start=1):
            scores[chunk.id] = scores.get(chunk.id, 0.0) + 1.0 / (k + rank)
            kept = by_id.setdefault(chunk.id, chunk)
            if chunk.vector_score is not None:
                kept.vector_score = chunk.vector_score
    ordered = sorted(scores, key=scores.__getitem__, reverse=True)
    return [by_id[i].model_copy(update={"score": scores[i]}) for i in ordered]


async def _vector(query: str) -> list[float]:
    """The query's embedding, computed on every retrieval (not cached)."""
    return (await llm.embed([query]))[0]


async def retrieve(query: str, filters: Filters = None, top_k: int | None = None,
                   expand_parts: bool = False, corpus: store.Corpus = store.POLICY) -> list[RetrievedChunk]:
    """Hybrid search in one corpus: the bank policy (default) or the analysis guides (store.ANALYSIS)."""
    vector = await _vector(query)
    vec, lex = await asyncio.gather(asyncio.to_thread(store.vector_search, vector, filters, corpus),
                                    asyncio.to_thread(store.text_search, query, filters, corpus))
    fused = reciprocal_rank_fusion([vec, lex])[: top_k or settings.retrieval_top_k]
    if not expand_parts:
        return fused
    seen = {c.id for c in fused}
    out = list(fused)
    for c in fused:
        for part in await asyncio.to_thread(store.table_parts, c, corpus):
            if part.id not in seen:
                seen.add(part.id)
                out.append(part)
    return out


def best_score(chunks: list[RetrievedChunk]) -> float:
    """The highest vector score among the chunks; compared with RETRIEVAL_MIN_SCORE."""
    return max((c.vector_score or 0.0 for c in chunks), default=0.0)
