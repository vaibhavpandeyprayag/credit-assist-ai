"""All configuration, read from environment variables / .env (see .env.example)."""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

API_ROOT = Path(__file__).resolve().parents[1]  # assist/api
PROJECT_ROOT = API_ROOT.parent  # assist


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=API_ROOT / ".env", extra="ignore")

    # --- service ---
    cors_origins: list[str] = ["http://localhost:5174"]

    # --- MongoDB Atlas ---
    mongodb_uri: str
    mongodb_dbname: str

    # --- OpenAI (chat) and embeddings (any OpenAI-compatible endpoint) ---
    openai_api_key: str
    openai_model: str
    openai_timeout_seconds: float = 120
    embedding_api_key: str | None = None  # falls back to OPENAI_API_KEY
    embedding_base_url: str | None = None  # falls back to OpenAI
    embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = 1536

    # --- policy corpus and retrieval ---
    policy_dir: str = "/api/corpus/IndexedPolicyDocs/"
    vector_index: str = "policy_chunks_vector"
    search_index: str = "policy_chunks_search"
    retrieval_top_k: int = 8
    retrieval_min_score: float = 0.86

    # --- analysis policy corpus (underwriter analytics); indexed like the bank policy, in its own collection ---
    analysis_policy_dir: str = "/api/corpus/AnalysisPolicyDocs/"
    analysis_vector_index: str = "analysis_chunks_vector"
    # Empty: vector search only. Atlas free tier (M0) allows 3 search indexes per cluster and the bank policy
    # uses 2; on a larger tier set e.g. "analysis_chunks_search" for hybrid search like the bank policy.
    analysis_search_index: str = ""
    analysis_top_k: int = 10
    # Bank-policy chunks the analytics chat retrieves per search (one for the question, one for the
    # rule and clause IDs the retrieved guide passages cite).
    analytics_bank_policy_top_k: int = 8

    # --- sign-in (signed bearer tokens) ---
    jwt_secret: str | None = None  # unset: a random secret per process, so sign-ins end on restart
    auth_token_ttl_minutes: int = 480

    # --- workflow thresholds ---
    classify_confidence: float = 0.85
    extract_confidence: float = 0.80
    max_concurrency: int = 5

    # --- chunk_pdf (existing chunker) ---
    chunk_min_tokens: int = 100
    chunk_max_tokens: int = 400
    chunk_hard_max_tokens: int = 500
    chunk_overlap_tokens: int = 50
    chunk_table_row_sentences: bool = True
    chunk_max_row_sentence_rows: int = 40
    chunk_furniture_min_pages: int = 3
    chunk_furniture_page_share: float = 0.6
    chunk_furniture_max_words: int = 20
    chunk_pseudo_heading_max_words: int = 15

    @property
    def policy_path(self) -> Path:
        """POLICY_DIR as given; a path like /api/corpus/... that does not exist on this machine is read
        relative to the project root (assist/), i.e. assist/api/corpus/IndexedPolicyDocs."""
        return _resolve(self.policy_dir)

    @property
    def analysis_policy_path(self) -> Path:
        """ANALYSIS_POLICY_DIR, resolved the same way as POLICY_DIR."""
        return _resolve(self.analysis_policy_dir)


def _resolve(directory: str) -> Path:
    p = Path(directory)
    if p.is_dir():
        return p
    for base in (PROJECT_ROOT, API_ROOT):
        candidate = base / directory.lstrip("/\\")
        if candidate.is_dir():
            return candidate
    return p


settings = Settings()

CACHE_DIR = API_ROOT / ".cache"
FIXTURES_DIR = API_ROOT / "fixtures"
