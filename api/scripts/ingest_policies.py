"""Ingest the policy PDFs in POLICY_DIR into policy_chunks (idempotent).

    cd assist/api
    python -m scripts.ingest_policies
"""
import asyncio
import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.rag.ingest import ingest  # noqa: E402
from app.rag.store import search_index_definition, vector_index_definition  # noqa: E402


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    result = asyncio.run(ingest())
    print(json.dumps(result, indent=2))
    if result["indexes_created"]:
        print("Atlas is building the new indexes; retrieval works once they are READY.")
        print("Vector index:", json.dumps(vector_index_definition()))
        print("Search index:", json.dumps(search_index_definition()))


if __name__ == "__main__":
    main()
