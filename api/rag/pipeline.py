from .config import RagSettings
from .generator import Generator
from .llm import LLM
from .memory import recent, standalone_query
from .models import Chunk, RagAnswer, RetrievedChunk, Turn
from .retrieval import Retriever
from .store import ChunkStore, Filters


class RagPipeline:
    """Single entry point for the module.

        rag = RagPipeline()
        rag.ensure_indexes()            # once
        rag.ingest(chunks)              # chunks come from your own chunker
        rag.answer("What is the max FOIR?")
    """

    def __init__(self, settings: RagSettings | None = None):
        self.settings = settings or RagSettings()
        self.store = ChunkStore(self.settings)
        self.llm = LLM(self.settings)
        self.retriever = Retriever(self.settings, self.store, self.llm)
        self.generator = Generator(self.settings, self.llm)

    def ensure_indexes(self) -> None:
        self.store.ensure_indexes()

    def ingest(self, chunks: list[Chunk]) -> int:
        """Embed and store chunks. Re-ingesting an existing chunk id overwrites it."""
        if not chunks:
            return 0
        embeddings = self.llm.embed([c.text for c in chunks])
        return self.store.upsert(chunks, embeddings)

    def delete_source(self, source: str) -> int:
        return self.store.delete_source(source)

    def delete_all(self) -> int:
        """Remove every chunk (indexes are kept)."""
        return self.store.delete_all()

    def replace_all(self, chunks: list[Chunk]) -> tuple[int, int]:
        """Swap the whole corpus for `chunks`. Returns (deleted, ingested).

        Embeds and creates indexes first, so a failure in either leaves the
        existing corpus untouched.
        """
        embeddings = self.llm.embed([c.text for c in chunks]) if chunks else []
        self.store.ensure_indexes()
        deleted = self.store.delete_all()
        ingested = self.store.upsert(chunks, embeddings)
        return deleted, ingested

    def get_chunk(self, chunk_id: str) -> Chunk | None:
        """One stored chunk by id (e.g. to preview a citation), or None."""
        return self.store.get(chunk_id)

    def retrieve(self, query: str, filters: Filters = None, top_n: int | None = None) -> list[RetrievedChunk]:
        return self.retriever.retrieve(query, filters, top_n)

    def answer(
        self, query: str, filters: Filters = None, history: list[Turn] | None = None
    ) -> RagAnswer:
        """Answer `query`. `history` = earlier turns, oldest first; only the last
        RAG_HISTORY_MAX_TURNS are used. Follow-ups are rewritten into a standalone
        query for retrieval, and the turns are shown to the model for context."""
        turns = recent(history, self.settings.history_max_turns)
        search_query = standalone_query(self.llm, query, turns)
        return self.generator.answer(query, self.retrieve(search_query, filters), turns)
