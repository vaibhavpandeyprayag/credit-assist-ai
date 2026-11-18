import logging
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from openai import RateLimitError

from app.agents.policy_rules import clear_cache as clear_rules_cache
from app.config import settings
from app.db import get_db
from app.routers.rag import get_pipeline
from app.security import require_roles
from app.services.corpus import reindex_corpus

log = logging.getLogger(__name__)

router = APIRouter(prefix="/api/corpus", tags=["corpus"])


# RM keeps access because the Re-index button lives in the RM menu.
@router.post("/reindex", dependencies=[Depends(require_roles("RM", "Admin"))])
def reindex() -> dict[str, Any]:
    try:
        result = reindex_corpus(
            get_pipeline(),
            get_db(),
            Path(settings.corpus_dir),
            settings.corpus_first,
            settings.corpus_last,
            settings.chats_collection,
        )
        clear_rules_cache()  # eligibility rules are re-read from the new chunks
        return result
    except FileNotFoundError as e:
        raise HTTPException(404, str(e)) from e
    except RateLimitError as e:
        log.exception("Re-index failed: embedding rate limit")
        raise HTTPException(
            429,
            "Embedding provider quota exceeded. Existing index is unchanged; try again in a few minutes.",
        ) from e
    except Exception as e:
        log.exception("Re-index failed")
        raise HTTPException(502, f"Re-index failed: {type(e).__name__}. See server log.") from e
