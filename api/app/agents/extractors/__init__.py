"""One extractor per extraction mode in the product master.

    llm     structured LLM extraction from the document text (text layer or OCR)
    hybrid  bank statement table parser in code; the LLM only fixes ambiguous narrations
    code    values typed into the form (e.g. PAN), checked in code
    none    nothing extracted; quality checks only (photographs)
"""
from collections.abc import Callable

from app.agents.extractors import bank_statement, code, llm, photo
from app.agents.extractors.base import ExtractContext
from app.agents.models import FileResult

Extractor = Callable[[ExtractContext], list[FileResult]]

EXTRACTORS: dict[str, Extractor] = {
    "llm": llm.extract,
    "hybrid": bank_statement.extract,
    "code": code.extract,
    "none": photo.extract,
}

# Modes that need the uploads read into text first.
NEEDS_TEXT = {"llm", "hybrid"}

__all__ = ["EXTRACTORS", "NEEDS_TEXT", "ExtractContext"]
