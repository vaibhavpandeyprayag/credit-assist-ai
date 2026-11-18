import re
from pathlib import Path
from typing import Any

from rag import RagPipeline

from app.services.chunking import chunk_pdf

_NAME = re.compile(r"^P(\d+)", re.IGNORECASE)


def find_policy_pdfs(directory: Path, first: int, last: int) -> list[Path]:
    """PDFs named P<first>... to P<last>..., in order. Lettered parts (P04a, P04b) are all included."""
    if not directory.is_dir():
        raise FileNotFoundError(f"Corpus folder not found: {directory.name}")
    numbered = [
        (int(m.group(1)), p)
        for p in directory.glob("*.pdf")
        if (m := _NAME.match(p.name)) and first <= int(m.group(1)) <= last
    ]
    return [p for _, p in sorted(numbered, key=lambda t: (t[0], t[1].name))]


def reindex_corpus(
    pipeline: RagPipeline,
    db: Any,
    directory: Path,
    first: int,
    last: int,
    chats_collection: str,
) -> dict[str, Any]:
    """Wipe all chunks and chats, then ingest the corpus PDFs again."""
    files = find_policy_pdfs(directory, first, last)
    if not files:
        raise FileNotFoundError(f"No PDF files P{first:02d} to P{last:02d} found in the corpus folder")

    # Chunk and embed before deleting anything, so a failure leaves existing data untouched.
    chunks = [c for f in files for c in chunk_pdf(f)]
    if not chunks:
        raise ValueError("Chunking produced no chunks; existing index left unchanged")

    chunks_deleted, ingested = pipeline.replace_all(chunks)
    chats_deleted = db[chats_collection].delete_many({}).deleted_count

    return {
        "files": [f.name for f in files],
        "chunks_deleted": chunks_deleted,
        "chats_deleted": chats_deleted,
        "chunks_ingested": ingested,
    }
