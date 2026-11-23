"""Ingestion: chunk every PDF in a folder with the existing chunk_pdf, embed, upsert by chunk id.

reindex(): wipe policy_chunks and index everything in POLICY_DIR again (POST /api/corpus/reindex).
reindex_analysis(): the same for the analysis guides in ANALYSIS_POLICY_DIR, in analysis_policy_chunks
(POST /api/corpus/analysis/reindex). Both use the same chunker, embeddings and index definitions.
ingest(), idempotent: unchanged chunks (same id, text and embedding model) are not re-embedded, and chunks
whose id is no longer produced by the corpus are removed, so the collection always equals POLICY_DIR.
"""
import asyncio
import logging
from pathlib import Path

from app import llm
from app.config import settings
from app.rag import store
from app.rag.models import Chunk
from app.services.chunking import chunk_pdf

log = logging.getLogger(__name__)


def policy_pdfs(directory: Path | None = None) -> list[Path]:
    directory = directory or settings.policy_path
    if not directory.is_dir():
        raise FileNotFoundError(f"Policy folder not found: {directory}")
    return sorted(directory.glob("*.pdf"), key=lambda p: p.name.lower())


async def _chunk_all(directory: Path | None) -> tuple[list[Path], list[Chunk]]:
    files = policy_pdfs(directory)
    if not files:
        raise FileNotFoundError(f"No PDF files in {directory or settings.policy_path}.")
    chunks: list[Chunk] = []
    for f in files:
        part = await asyncio.to_thread(chunk_pdf, f)
        log.info("%s: %d chunks", f.name, len(part))
        chunks.extend(part)
    if not chunks:
        raise ValueError("Chunking produced no chunks.")
    ids = [c.id for c in chunks]
    if len(set(ids)) != len(ids):
        raise ValueError("Two PDFs produce the same chunk ids; give each file a unique name prefix.")
    return files, chunks


async def reindex(directory: Path | None = None, corpus: store.Corpus = store.POLICY) -> dict[str, object]:
    """Delete every chunk of the corpus and index all PDFs in the folder again (the Re-index buttons).

    Chunking and embedding run before anything is deleted, so a failure (for example the embedding
    quota) leaves the existing index unchanged."""
    files, chunks = await _chunk_all(directory)
    vectors = await llm.embed([c.text for c in chunks])
    created = await asyncio.to_thread(store.ensure_indexes, corpus)
    deleted = await asyncio.to_thread(store.delete_all, corpus)
    ingested = await asyncio.to_thread(store.upsert, chunks, vectors, corpus)
    return {"files": [f.name for f in files], "chunks_deleted": deleted, "chunks_ingested": ingested,
            "indexes_created": created, "corpus_hash": await asyncio.to_thread(store.corpus_hash, corpus)}


async def reindex_analysis() -> dict[str, object]:
    """Re-index the underwriter analysis guides (AnalysisPolicyDocs) in their own collection."""
    return await reindex(settings.analysis_policy_path, store.ANALYSIS)


async def ingest(directory: Path | None = None) -> dict[str, object]:
    """Incremental ingestion (scripts/ingest_policies.py): only changed chunks are embedded."""
    files, chunks = await _chunk_all(directory)
    ids = [c.id for c in chunks]

    stored = await asyncio.to_thread(store.stored_texts)
    changed = [c for c in chunks if stored.get(c.id) != (c.text, settings.embedding_model)]
    vectors = await llm.embed([c.text for c in changed]) if changed else []
    created = await asyncio.to_thread(store.ensure_indexes)
    upserted = await asyncio.to_thread(store.upsert, changed, vectors)
    removed = await asyncio.to_thread(store.delete_except, set(ids))
    return {"files": [f.name for f in files], "chunks": len(chunks), "embedded": upserted,
            "unchanged": len(chunks) - upserted, "removed": removed, "indexes_created": created,
            "corpus_hash": await asyncio.to_thread(store.corpus_hash)}
