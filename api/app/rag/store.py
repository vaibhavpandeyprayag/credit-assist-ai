"""Chunk collections in MongoDB Atlas: indexes, upsert, vector search and Atlas Search (adapted from the
existing rag/store.py).

Two corpora use the same code and the same index definitions, each in its own collection:
POLICY (the bank policy, policy_chunks) and ANALYSIS (the underwriter analysis guides,
analysis_policy_chunks). Every function takes the corpus and defaults to POLICY. A corpus without an
Atlas Search index (ANALYSIS_SEARCH_INDEX empty) is searched by vector only.
"""
import hashlib
from dataclasses import dataclass
from typing import Any

from pymongo import ReplaceOne
from pymongo.collection import Collection
from pymongo.operations import SearchIndexModel

from app.config import settings
from app.db import ANALYSIS_CHUNKS, POLICY_CHUNKS, collection
from app.rag.models import Chunk, RetrievedChunk

Filters = dict[str, Any] | None  # {"doc_id": "P01"} -> metadata.doc_id == "P01"
FILTER_FIELDS = ("doc_id", "chunk_type")
CANDIDATES = 200  # ANN candidates scanned by $vectorSearch
FUSION_DEPTH = 20  # results taken from each search before fusion


@dataclass(frozen=True)
class Corpus:
    collection: str
    vector_index: str
    search_index: str | None  # None: no Atlas Search index, retrieval is vector-only


POLICY = Corpus(POLICY_CHUNKS, settings.vector_index, settings.search_index)
ANALYSIS = Corpus(ANALYSIS_CHUNKS, settings.analysis_vector_index, settings.analysis_search_index or None)


def _col(corpus: Corpus = POLICY) -> Collection:
    return collection(corpus.collection)


def vector_index_definition() -> dict[str, Any]:
    return {"fields": [
        {"type": "vector", "path": "embedding", "numDimensions": settings.embedding_dimensions, "similarity": "cosine"},
        *({"type": "filter", "path": f"metadata.{f}"} for f in FILTER_FIELDS),
    ]}


def search_index_definition() -> dict[str, Any]:
    return {"mappings": {"dynamic": False, "fields": {
        "text": {"type": "string"},
        "metadata": {"type": "document", "fields": {f: {"type": "token"} for f in FILTER_FIELDS}},
    }}}


def ensure_indexes(corpus: Corpus = POLICY) -> list[str]:
    """Create the two Atlas indexes if missing (Atlas builds them in the background)."""
    col = _col(corpus)
    if corpus.collection not in col.database.list_collection_names():
        col.database.create_collection(corpus.collection)
    existing = {i["name"] for i in col.list_search_indexes()}
    created = []
    if corpus.vector_index not in existing:
        col.create_search_index(SearchIndexModel(definition=vector_index_definition(), name=corpus.vector_index,
                                                 type="vectorSearch"))
        created.append(corpus.vector_index)
    if corpus.search_index and corpus.search_index not in existing:
        col.create_search_index(SearchIndexModel(definition=search_index_definition(), name=corpus.search_index,
                                                 type="search"))
        created.append(corpus.search_index)
    return created


def upsert(chunks: list[Chunk], embeddings: list[list[float]], corpus: Corpus = POLICY) -> int:
    ops = [ReplaceOne({"_id": c.id}, {"text": c.text, "source": c.source, "section": c.section, "page": c.page,
                                       "metadata": c.metadata, "embedding": v,
                                       "embedding_model": settings.embedding_model}, upsert=True)
           for c, v in zip(chunks, embeddings, strict=True)]
    if ops:
        _col(corpus).bulk_write(ops, ordered=False)
    return len(ops)


def stored_texts(corpus: Corpus = POLICY) -> dict[str, tuple[str, str | None]]:
    """chunk id -> (text, embedding model), for skipping unchanged chunks on re-ingest."""
    return {d["_id"]: (d["text"], d.get("embedding_model"))
            for d in _col(corpus).find({}, {"text": 1, "embedding_model": 1})}


def delete_all(corpus: Corpus = POLICY) -> int:
    return _col(corpus).delete_many({}).deleted_count


def delete_except(ids: set[str], corpus: Corpus = POLICY) -> int:
    return _col(corpus).delete_many({"_id": {"$nin": sorted(ids)}}).deleted_count


def corpus_hash(corpus: Corpus = POLICY) -> str:
    """Hash of every chunk id and text: changes whenever the ingested corpus changes."""
    h = hashlib.sha256()
    for d in _col(corpus).find({}, {"text": 1}).sort("_id", 1):
        h.update(d["_id"].encode())
        h.update(d["text"].encode())
    return h.hexdigest()[:16]


def _to_chunk(d: dict[str, Any], score_key: str) -> RetrievedChunk:
    return RetrievedChunk(id=str(d["_id"]), text=d["text"], source=d["source"], section=d.get("section"),
                          page=d.get("page"), metadata=d.get("metadata", {}),
                          vector_score=float(d["score"]) if score_key == "vector" else None)


def vector_search(vector: list[float], filters: Filters = None, corpus: Corpus = POLICY) -> list[RetrievedChunk]:
    stage: dict[str, Any] = {"index": corpus.vector_index, "path": "embedding", "queryVector": vector,
                             "numCandidates": CANDIDATES, "limit": FUSION_DEPTH}
    if filters:
        clauses = [{f"metadata.{k}": {"$eq": v}} for k, v in filters.items()]
        stage["filter"] = clauses[0] if len(clauses) == 1 else {"$and": clauses}
    pipeline = [{"$vectorSearch": stage}, {"$project": {"embedding": 0, "score": {"$meta": "vectorSearchScore"}}}]
    return [_to_chunk(d, "vector") for d in _col(corpus).aggregate(pipeline)]


def text_search(query: str, filters: Filters = None, corpus: Corpus = POLICY) -> list[RetrievedChunk]:
    if not corpus.search_index:
        return []  # vector-only corpus: fusion then ranks by the vector results alone
    compound: dict[str, Any] = {"must": [{"text": {"query": query, "path": "text"}}]}
    if filters:
        compound["filter"] = [{"equals": {"path": f"metadata.{k}", "value": v}} for k, v in filters.items()]
    pipeline = [{"$search": {"index": corpus.search_index, "compound": compound}}, {"$limit": FUSION_DEPTH},
                {"$project": {"embedding": 0, "score": {"$meta": "searchScore"}}}]
    return [_to_chunk(d, "text") for d in _col(corpus).aggregate(pipeline)]


def table_parts(chunk: Chunk, corpus: Corpus = POLICY) -> list[RetrievedChunk]:
    """The other parts of a table or section that chunk_pdf split into "(part i/n)" chunks."""
    path = chunk.metadata.get("heading_path")
    if not path or "(part " not in (chunk.section or ""):
        return []
    docs = _col(corpus).find({"metadata.doc_id": chunk.metadata.get("doc_id"), "metadata.heading_path": path,
                              "_id": {"$ne": chunk.id}}, {"embedding": 0})
    return [_to_chunk(d, "text") for d in docs]


def document_chunks(doc_id: str, corpus: Corpus = POLICY) -> list[RetrievedChunk]:
    """Every chunk of one source document (metadata.doc_id), in chunk-id order: for reading a short document,
    such as one analysis guide, in full rather than by search."""
    docs = _col(corpus).find({"metadata.doc_id": doc_id}, {"embedding": 0}).sort("_id", 1)
    return [_to_chunk(d, "text") for d in docs]
