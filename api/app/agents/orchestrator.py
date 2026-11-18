r"""A1 Orchestrator (LangGraph): plans the document work, runs one Document Agent per
document in parallel, reviews the results and sends weak ones back once with OCR forced.

    START -> plan --(one Send per document)--> document_agent -> review --(retries)--> document_agent
               \--(nothing to do)--> END                                \--(done)--> END

Every decision is written to `trace`, ready for the Agent Trace panel.
"""
import logging
import operator
from typing import Annotated, Any, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from app.agents.document_agent import DocumentTask, run_document_agent
from app.agents.extractors import NEEDS_TEXT
from app.agents.models import DocumentResult, FileResult, Upload
from app.config import settings

log = logging.getLogger(__name__)


class OrchestratorState(TypedDict, total=False):
    product: dict[str, Any]
    uploads: dict[str, list[Upload]]  # document key -> files
    values: dict[str, Any]  # typed form values
    tasks: list[DocumentTask]  # this round's work
    results: Annotated[dict[str, DocumentResult], operator.or_]
    trace: Annotated[list[dict[str, Any]], operator.add]


def _step(agent: str, action: str, detail: str, document: str | None = None) -> dict[str, Any]:
    return {"agent": agent, "action": action, "document": document, "detail": detail}


def _immediate(doc: dict[str, Any], status: str, message: str) -> DocumentResult:
    return DocumentResult(key=doc["key"], label=doc["label"], status=status, message=message,
                          mode=(doc.get("extraction") or {}).get("mode"))


# ---------- nodes ----------
def plan(state: OrchestratorState) -> dict:
    tasks: list[DocumentTask] = []
    results: dict[str, DocumentResult] = {}
    uploads, values = state.get("uploads", {}), state.get("values", {})
    for doc in state["product"]["documents"]:
        key = doc["key"]
        if not doc.get("extraction"):
            results[key] = _immediate(doc, "not_configured", "Extraction is not set up for this document.")
            continue
        files = uploads.get(key, [])
        value = values.get(key)
        given = bool(files) if doc["type"] == "file" else value not in (None, "", False)
        if not given:
            missing = "Required, but not provided." if doc.get("required") else "Optional; not provided."
            results[key] = _immediate(doc, "missing" if doc.get("required") else "skipped", missing)
            continue
        tasks.append(DocumentTask(key=key, document=doc, uploads=files, value=value,
                                  attempt=1, force_ocr=False, previous=None))
    detail = f"{len(tasks)} document(s) to extract; {len(results)} without work."
    return {"tasks": tasks, "results": results, "trace": [_step("A1", "plan", detail)]}


def document_agent(task: DocumentTask) -> dict:
    """Runs the A2 Document Agent for one document (one Send each, in parallel)."""
    try:
        result = run_document_agent(task)
    except Exception:
        log.exception("Document Agent failed on %s", task["key"])
        result = _immediate(task["document"], "error", "Extraction failed unexpectedly. Try again.")
    detail = f"attempt {task['attempt']}{' with OCR forced' if task['force_ocr'] else ''}: {result.status}"
    if result.message:
        detail += f" ({result.message})"
    return {"results": {task["key"]: result}, "trace": [_step("A2", "extract", detail, task["key"])]}


def _ocr_could_help(result: DocumentResult) -> bool:
    """OCR is worth a second pass when some pages were read from the PDF text layer and either
    a value was read with low confidence, or something is missing from a page that has images."""
    def worth_it(fr: FileResult) -> bool:
        if len(fr.ocr_pages) >= fr.pages:
            return False  # already OCR'd everything
        fields = [f for f in fr.fields if f.applicable]
        low = any(f.value is not None and f.confidence is not None and f.confidence < f.min_confidence for f in fields)
        missing = any(f.value is None and f.flags for f in fields) or bool(fr.error)
        return low or (missing and bool(fr.image_pages))
    return any(worth_it(fr) for fr in result.files)


def review(state: OrchestratorState) -> dict:
    retries: list[DocumentTask] = []
    trace = []
    if settings.extraction_retry_low_confidence:
        docs = {d["key"]: d for d in state["product"]["documents"]}
        for key, result in state.get("results", {}).items():
            doc = docs.get(key)
            if (doc and result.attempt == 1 and result.status == "needs_review"
                    and result.mode in NEEDS_TEXT and _ocr_could_help(result)):
                retries.append(DocumentTask(key=key, document=doc, uploads=state["uploads"].get(key, []),
                                            value=None, attempt=2, force_ocr=True, previous=result))
                trace.append(_step("A1", "retry", "Low confidence: back to the Document Agent with OCR.", key))
    trace.append(_step("A1", "review", f"{len(retries)} document(s) sent back." if retries else "All results accepted."))
    return {"tasks": retries, "trace": trace}


def _fan_out(state: OrchestratorState):
    tasks = state.get("tasks") or []
    return [Send("document_agent", t) for t in tasks] if tasks else END


# ---------- graph ----------
def _build():
    g = StateGraph(OrchestratorState)
    g.add_node("plan", plan)
    g.add_node("document_agent", document_agent)
    g.add_node("review", review)
    g.add_edge(START, "plan")
    g.add_conditional_edges("plan", _fan_out, ["document_agent", END])
    g.add_edge("document_agent", "review")
    g.add_conditional_edges("review", _fan_out, ["document_agent", END])
    return g.compile()


ORCHESTRATOR = _build()


def stream_extraction(product: dict[str, Any], uploads: dict[str, list[Upload]], values: dict[str, Any]):
    """Yield events as the graph runs: queued, result (one per document), retry, done."""
    state: OrchestratorState = {"product": product, "uploads": uploads, "values": values}
    trace: list[dict[str, Any]] = []
    config = {"max_concurrency": settings.extraction_concurrency}
    for chunk in ORCHESTRATOR.stream(state, stream_mode="updates", config=config):
        for node, update in chunk.items():
            if not update:
                continue
            trace += update.get("trace", [])
            if node in ("plan", "review") and update.get("tasks"):
                kind = "queued" if node == "plan" else "retry"
                yield {"type": kind, "keys": [t["key"] for t in update["tasks"]]}
            for key, result in (update.get("results") or {}).items():
                yield {"type": "result", "key": key, "result": result.model_dump()}
    yield {"type": "done", "trace": trace}
