"""Hybrid retrieval: vector + lexical search merged with rank fusion."""
from .config import RagSettings
from .llm import LLM
from .models import RetrievedChunk
from .store import ChunkStore, Filters


def reciprocal_rank_fusion(
    ranked_lists: list[list[RetrievedChunk]], weights: list[float], k: int
) -> list[RetrievedChunk]:
    """Merge ranked lists. Each chunk scores sum(weight / (k + rank)) across lists."""
    scores: dict[str, float] = {}
    by_id: dict[str, RetrievedChunk] = {}
    for results, weight in zip(ranked_lists, weights, strict=True):
        for rank, chunk in enumerate(results, start=1):
            scores[chunk.id] = scores.get(chunk.id, 0.0) + weight / (k + rank)
            by_id.setdefault(chunk.id, chunk)
    ordered = sorted(scores, key=scores.__getitem__, reverse=True)
    return [by_id[i].model_copy(update={"score": scores[i]}) for i in ordered]


class Retriever:
    def __init__(self, settings: RagSettings, store: ChunkStore, llm: LLM):
        self.s = settings
        self.store = store
        self.llm = llm

    def retrieve(self, query: str, filters: Filters = None, top_n: int | None = None) -> list[RetrievedChunk]:
        top_n = top_n or self.s.final_top_n

        vector_hits = self.store.vector_search(self.llm.embed_query(query), filters)
        lexical_hits = self.store.lexical_search(query, filters)
        fused = reciprocal_rank_fusion(
            [vector_hits, lexical_hits],
            [self.s.vector_weight, self.s.lexical_weight],
            self.s.rrf_k,
        )
        return fused[:top_n]
