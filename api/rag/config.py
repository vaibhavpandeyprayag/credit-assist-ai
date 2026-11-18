"""All RAG settings, read from environment variables / .env.

Every setting uses the RAG_ prefix. Mongo and OpenAI credentials also fall
back to the common names (MONGODB_URI, OPENAI_API_KEY, ...) so the module
works unchanged in projects that already define them.
"""
from typing import Literal

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class RagSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="RAG_", extra="ignore")

    # --- MongoDB Atlas ---
    mongodb_uri: str = Field(validation_alias=AliasChoices("RAG_MONGODB_URI", "MONGODB_URI"))
    mongodb_dbname: str = Field(validation_alias=AliasChoices("RAG_MONGODB_DBNAME", "MONGODB_DBNAME"))
    collection: str = "policy_chunks"
    vector_index: str = "policy_chunks_vector"
    search_index: str = "policy_chunks_search"
    vector_similarity: str = "cosine"  # cosine | euclidean | dotProduct
    # Comma-separated metadata keys that can be used as filters, e.g. "source,doc_type".
    # Changing this requires re-creating the indexes.
    filter_fields: str = ""
    # Lexical search engine:
    #   "atlas" = Atlas Search ($search, BM25). Uses one of the cluster's search-index slots
    #             (free M0 clusters allow only 3 in total).
    #   "text"  = standard MongoDB text index ($text). No slot used; simpler ranking.
    lexical_backend: Literal["atlas", "text"] = "atlas"
    text_index_language: str = "english"  # stemming/stop words for the "text" backend

    # --- OpenAI ---
    openai_api_key: str = Field(validation_alias=AliasChoices("RAG_OPENAI_API_KEY", "OPENAI_API_KEY"))
    llm_model: str = Field(
        default="gpt-4o-mini",
        validation_alias=AliasChoices("RAG_LLM_MODEL", "OPENAI_MODEL"),
    )
    llm_temperature: float | None = None  # unset = model default
    # Embeddings use their own endpoint, so any OpenAI-compatible provider works.
    # The API key falls back to the OpenAI key; the base URL falls back to OpenAI's.
    embedding_api_key: str | None = Field(
        default=None, validation_alias=AliasChoices("EMBEDDING_API_KEY", "RAG_EMBEDDING_API_KEY")
    )
    embedding_base_url: str | None = Field(
        default=None, validation_alias=AliasChoices("EMBEDDING_BASE_URL", "RAG_EMBEDDING_BASE_URL")
    )
    embedding_model: str = Field(
        default="text-embedding-3-small",
        validation_alias=AliasChoices("EMBEDDING_MODEL", "RAG_EMBEDDING_MODEL"),
    )
    embedding_dimensions: int = 1536  # must match the model's output size

    # Rate limits (HTTP 429): wait and retry instead of failing.
    rate_limit_max_retries: int = 5
    rate_limit_default_wait: float = 30.0  # seconds, when the provider gives no hint
    rate_limit_max_wait: float = 90.0  # never sleep longer than this per retry
    embedding_batch_size: int = 64

    # --- Retrieval ---
    vector_top_k: int = 20  # candidates from vector search
    lexical_top_k: int = 20  # candidates from lexical (BM25) search
    num_candidates: int = 200  # ANN candidates scanned by $vectorSearch (>= vector_top_k)
    vector_weight: float = 1.0  # weight in rank fusion
    lexical_weight: float = 1.0
    rrf_k: int = 60  # reciprocal rank fusion constant
    final_top_n: int = 5  # fused chunks used as answer context

    # --- Generation ---
    max_context_chars: int = 12000
    not_found_message: str = "Not found in policy."

    # --- Conversation memory ---
    history_max_turns: int = 3  # earlier question/answer pairs considered; 0 = no memory

    @property
    def filter_field_list(self) -> list[str]:
        return [f.strip() for f in self.filter_fields.split(",") if f.strip()]
