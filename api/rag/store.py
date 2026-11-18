"""MongoDB Atlas storage plus the two search primitives (vector and lexical)."""
from typing import Any

from pymongo import MongoClient, ReplaceOne
from pymongo.collection import Collection
from pymongo.operations import SearchIndexModel

from .config import RagSettings
from .models import Chunk, RetrievedChunk

Filters = dict[str, Any] | None  # {"doc_type": "rbi"} -> metadata.doc_type == "rbi"


class ChunkStore:
    def __init__(self, settings: RagSettings):
        self.s = settings
        self._client: MongoClient | None = None

    @property
    def collection(self) -> Collection:
        if self._client is None:
            self._client = MongoClient(self.s.mongodb_uri, serverSelectionTimeoutMS=5000)
        return self._client[self.s.mongodb_dbname][self.s.collection]

    # ---------- indexes ----------
    def ensure_indexes(self) -> None:
        """Create the Atlas vector and search indexes if missing.

        Atlas builds them in the background; queries work once they are READY.
        """
        col = self.s.collection
        if col not in self.collection.database.list_collection_names():
            self.collection.database.create_collection(col)

        existing = {i["name"] for i in self.collection.list_search_indexes()}
        fields = self.s.filter_field_list

        if self.s.vector_index not in existing:
            definition = {
                "fields": [
                    {
                        "type": "vector",
                        "path": "embedding",
                        "numDimensions": self.s.embedding_dimensions,
                        "similarity": self.s.vector_similarity,
                    },
                    *({"type": "filter", "path": f"metadata.{f}"} for f in fields),
                ]
            }
            self.collection.create_search_index(
                SearchIndexModel(definition=definition, name=self.s.vector_index, type="vectorSearch")
            )

        if self.s.lexical_backend == "text":
            # Standard MongoDB text index: not an Atlas Search index, so it does not
            # count towards the free-tier limit of 3 search indexes per cluster.
            if self.s.search_index not in self.collection.index_information():
                self.collection.create_index(
                    [("text", "text")],
                    name=self.s.search_index,
                    default_language=self.s.text_index_language,
                )
        elif self.s.search_index not in existing:
            definition = {
                "mappings": {
                    "dynamic": False,
                    "fields": {
                        "text": {"type": "string"},
                        "metadata": {
                            "type": "document",
                            "fields": {f: {"type": "token"} for f in fields},
                        },
                    },
                }
            }
            self.collection.create_search_index(
                SearchIndexModel(definition=definition, name=self.s.search_index, type="search")
            )

    # ---------- write ----------
    def upsert(self, chunks: list[Chunk], embeddings: list[list[float]]) -> int:
        ops = [
            ReplaceOne(
                {"_id": c.id},
                {
                    "text": c.text,
                    "source": c.source,
                    "section": c.section,
                    "page": c.page,
                    "metadata": c.metadata,
                    "embedding": vec,
                    "embedding_model": self.s.embedding_model,  # lets you spot chunks to re-embed
                },
                upsert=True,
            )
            for c, vec in zip(chunks, embeddings, strict=True)
        ]
        if not ops:
            return 0
        self.collection.bulk_write(ops, ordered=False)
        return len(ops)

    def delete_source(self, source: str) -> int:
        return self.collection.delete_many({"source": source}).deleted_count

    def delete_all(self) -> int:
        return self.collection.delete_many({}).deleted_count

    # ---------- read ----------
    def get(self, chunk_id: str) -> Chunk | None:
        doc = self.collection.find_one({"_id": chunk_id}, {"embedding": 0})
        if not doc:
            return None
        return Chunk(
            id=str(doc["_id"]),
            text=doc["text"],
            source=doc["source"],
            section=doc.get("section"),
            page=doc.get("page"),
            metadata=doc.get("metadata", {}),
        )

    # ---------- search ----------
    def vector_search(self, vector: list[float], filters: Filters = None) -> list[RetrievedChunk]:
        stage: dict[str, Any] = {
            "index": self.s.vector_index,
            "path": "embedding",
            "queryVector": vector,
            "numCandidates": max(self.s.num_candidates, self.s.vector_top_k),
            "limit": self.s.vector_top_k,
        }
        if filters:
            clauses = [{f"metadata.{k}": {"$eq": v}} for k, v in filters.items()]
            stage["filter"] = clauses[0] if len(clauses) == 1 else {"$and": clauses}
        pipeline = [
            {"$vectorSearch": stage},
            {"$project": {"embedding": 0, "score": {"$meta": "vectorSearchScore"}}},
        ]
        return [self._to_chunk(d) for d in self.collection.aggregate(pipeline)]

    def lexical_search(self, query: str, filters: Filters = None) -> list[RetrievedChunk]:
        if self.s.lexical_backend == "text":
            return self._text_index_search(query, filters)
        compound: dict[str, Any] = {"must": [{"text": {"query": query, "path": "text"}}]}
        if filters:
            compound["filter"] = [
                {"equals": {"path": f"metadata.{k}", "value": v}} for k, v in filters.items()
            ]
        pipeline = [
            {"$search": {"index": self.s.search_index, "compound": compound}},
            {"$limit": self.s.lexical_top_k},
            {"$project": {"embedding": 0, "score": {"$meta": "searchScore"}}},
        ]
        return [self._to_chunk(d) for d in self.collection.aggregate(pipeline)]

    def _text_index_search(self, query: str, filters: Filters = None) -> list[RetrievedChunk]:
        match: dict[str, Any] = {"$text": {"$search": query}}
        for k, v in (filters or {}).items():
            match[f"metadata.{k}"] = v
        pipeline = [
            {"$match": match},
            {"$addFields": {"score": {"$meta": "textScore"}}},
            {"$sort": {"score": -1}},
            {"$limit": self.s.lexical_top_k},
            {"$project": {"embedding": 0}},
        ]
        return [self._to_chunk(d) for d in self.collection.aggregate(pipeline)]

    @staticmethod
    def _to_chunk(doc: dict[str, Any]) -> RetrievedChunk:
        return RetrievedChunk(
            id=str(doc["_id"]),
            text=doc["text"],
            source=doc["source"],
            section=doc.get("section"),
            page=doc.get("page"),
            metadata=doc.get("metadata", {}),
            score=float(doc.get("score", 0.0)),
        )
