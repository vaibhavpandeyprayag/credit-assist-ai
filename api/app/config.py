from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: list[str] = ["http://localhost:5173"]
    corpus_dir: str = "corpus/BankInternalPolicy"  # relative to the api folder
    corpus_first: int = 1  # index P01...
    corpus_last: int = 16  # ...to P16 (lettered parts like P04a/P04b included)
    chats_collection: str = "chats"
    products_collection: str = "products"  # product master (scripts/seed_products.py)
    application_master_collection: str = "application_master"  # one document per submitted application
    application_lifecycle_collection: str = "application_lifecycle"  # its full record: inputs, extraction, eligibility, events
    counters_collection: str = "counters"  # sequence numbers (application numbers)

    # PDF chunking
    chunk_min_tokens: int = 100  # smaller units are merged with a neighbour
    chunk_max_tokens: int = 400  # target ceiling for a chunk body
    chunk_hard_max_tokens: int = 500  # ceiling for atomic units (a table + caption)
    chunk_overlap_tokens: int = 50  # only used when one paragraph must be cut mid-text
    chunk_table_row_sentences: bool = True  # add "row: column = value" lines after tables
    chunk_max_row_sentence_rows: int = 40
    chunk_furniture_min_pages: int = 3  # header/footer removal needs at least this many pages
    chunk_furniture_page_share: float = 0.6  # short block on >= this share of pages = furniture
    chunk_furniture_max_words: int = 20
    chunk_pseudo_heading_max_words: int = 15  # bold-only line up to this long = sub-heading

    mongodb_uri: str
    mongodb_dbname: str

    # OpenAI (used by the Document Agent for extraction)
    openai_api_key: str
    openai_model: str = "gpt-4o-mini"
    openai_timeout_seconds: float = 120

    # Document extraction (A1 Orchestrator + A2 Document Agent)
    extraction_max_pages: int = Field(default=20, gt=0)  # pages read per file
    extraction_ocr_min_chars: int = 40  # a PDF page with less text than this is OCR'd
    extraction_ocr_dpi: int = 200  # page render resolution for OCR
    extraction_max_llm_chars: int = 60000  # document text sent to the LLM per file
    extraction_concurrency: int = Field(default=4, gt=0)  # documents processed at the same time
    extraction_max_total_mb: int = Field(default=100, gt=0)  # all uploads in one run
    extraction_retry_low_confidence: bool = True  # A1 re-runs weak results once with OCR forced
    photo_min_side_px: int = 300  # photograph quality check

    # Auth: signed JWT bearer tokens
    jwt_secret: str = Field(min_length=32)  # required; keep private
    auth_token_ttl_minutes: int = Field(default=180, gt=0)  # 3-hour login session
    auth_issuer: str = "credit-assist-api"


settings = Settings()
