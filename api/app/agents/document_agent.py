r"""A2 Document Agent (LangGraph): read -> extract -> validate, for one document.

    START --(llm / hybrid)--> read --> extract --> validate --> END
          \--(code / none)-----------^
"""
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from app.agents.extractors import EXTRACTORS, NEEDS_TEXT, ExtractContext
from app.agents.models import DocumentResult, FileResult, ReadFile, Upload
from app.agents.tools.reader import read_upload
from app.agents.tools.validation import check_fields
from app.config import settings


class DocumentTask(TypedDict):
    key: str
    document: dict[str, Any]  # product master entry, including `extraction`
    uploads: list[Upload]
    value: Any  # typed value, for form fields (code mode)
    attempt: int
    force_ocr: bool  # set by the Orchestrator on a retry
    previous: DocumentResult | None  # earlier attempt, kept if the retry is not better


class DocumentState(TypedDict, total=False):
    task: DocumentTask
    files: list[ReadFile]
    file_results: list[FileResult]
    result: DocumentResult


def _mode(state: DocumentState) -> str:
    return state["task"]["document"]["extraction"]["mode"]


# ---------- nodes ----------
def read(state: DocumentState) -> dict:
    task = state["task"]
    files = [
        read_upload(
            u,
            force_ocr=task["force_ocr"],
            max_pages=settings.extraction_max_pages,
            ocr_min_chars=settings.extraction_ocr_min_chars,
            dpi=settings.extraction_ocr_dpi,
        )
        for u in task["uploads"]
    ]
    return {"files": files}


def extract(state: DocumentState) -> dict:
    task = state["task"]
    ctx = ExtractContext(document=task["document"], uploads=task["uploads"],
                         files=state.get("files", []), value=task["value"])
    return {"file_results": EXTRACTORS[_mode(state)](ctx)}


def validate(state: DocumentState) -> dict:
    task = state["task"]
    doc = task["document"]
    files = state["file_results"]
    for fr in files:
        check_fields(doc["extraction"]["fields"], fr.fields)

    flagged = sum(len([f for f in fr.fields if f.applicable and f.flags]) for fr in files)
    failed_checks = sum(len([c for c in fr.checks if not c.passed]) for fr in files)
    errors = [fr for fr in files if fr.error]
    problems = []
    if flagged:
        problems.append(f"{flagged} field{'s' if flagged != 1 else ''} to review")
    if failed_checks:
        problems.append(f"{failed_checks} check{'s' if failed_checks != 1 else ''} failed")
    if errors:
        problems.append(f"{len(errors)} file{'s' if len(errors) != 1 else ''} could not be read")

    result = DocumentResult(
        key=task["key"],
        label=doc["label"],
        mode=_mode(state),
        status="needs_review" if problems else "extracted",
        message=", ".join(problems).capitalize() + "." if problems else None,
        files=files,
        attempt=task["attempt"],
    )
    previous = task.get("previous")
    if previous is not None and _problem_count(previous) < _problem_count(result):
        result = previous.model_copy(update={"attempt": task["attempt"]})  # the retry was not better
    return {"result": result}


def _problem_count(r: DocumentResult) -> int:
    return sum(
        len([f for f in fr.fields if f.applicable and f.flags]) + len([c for c in fr.checks if not c.passed]) + bool(fr.error)
        for fr in r.files
    )


# ---------- graph ----------
def _build():
    g = StateGraph(DocumentState)
    g.add_node("read", read)
    g.add_node("extract", extract)
    g.add_node("validate", validate)
    g.add_conditional_edges(START, lambda s: "read" if _mode(s) in NEEDS_TEXT else "extract", ["read", "extract"])
    g.add_edge("read", "extract")
    g.add_edge("extract", "validate")
    g.add_edge("validate", END)
    return g.compile()


DOCUMENT_AGENT = _build()


def run_document_agent(task: DocumentTask) -> DocumentResult:
    return DOCUMENT_AGENT.invoke({"task": task})["result"]
