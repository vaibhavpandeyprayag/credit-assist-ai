"""Hybrid retrieval: Atlas Vector Search + Atlas Search, merged by reciprocal rank fusion.

Answers and specs use only the chunks returned here. Each chunk keeps its source, section and page.
`expand_parts=True` also returns the other parts of any table that chunk_pdf split into
"(part i/n)" chunks, so a retrieved table is always complete.
"""
import asyncio
import hashlib
import json
from pathlib import Path

from app import llm
from app.config import CACHE_DIR, settings
from app.rag import store
from app.rag.models import RetrievedChunk
from app.rag.store import Filters

RRF_K = 60
_query_vectors: dict[str, list[float]] = {}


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


def _cache_path(query: str) -> Path:
    key = hashlib.sha256(f"{settings.embedding_model}|{settings.embedding_dimensions}|{query}".encode()).hexdigest()
    return CACHE_DIR / "embeddings" / f"{key}.json"


async def _vector(query: str) -> list[float]:
    """Query embeddings are cached in memory and on disk (the compiler repeats the same queries)."""
    if query in _query_vectors:
        return _query_vectors[query]
    path = _cache_path(query)
    if path.is_file():
        try:
            _query_vectors[query] = json.loads(path.read_text(encoding="utf-8"))
            return _query_vectors[query]
        except ValueError:
            pass
    vector = (await llm.embed([query]))[0]
    _query_vectors[query] = vector
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(vector), encoding="utf-8")
    return vector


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
