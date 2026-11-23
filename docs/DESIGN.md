# Credit Assist: Design

Chat-based loan assistant (PoC). A customer asks policy questions or applies for a loan in one chat.
Products, categories, questions, documents, fields, metrics and rules are read from the policy PDFs
at runtime (RAG + spec compiler); nothing product-specific lives in code, JSON or MongoDB.

## Module map (`api/app`)

| Module | Role |
|---|---|
| `config.py`, `db.py` | Settings from `.env`; MongoDB (`policy_chunks`, `sessions`, `files` + GridFS bucket `files`, `applications`) |
| `llm.py` | The only OpenAI client. `structured(model_or_schema, messages, effort)` (strict JSON schema), `stream_text`, `embed`; semaphore of `MAX_CONCURRENCY`, one retry |
| `rag/` | `models.py` (existing `Chunk`), `store.py` (Atlas vector + Atlas Search), `retriever.py` (hybrid, RRF, filters, sibling table parts), `ingest.py` (existing `chunk_pdf` → embed → upsert) |
| `specs/` | `models.py` (Product … Rule), `expr.py` (whitelisted AST evaluator, Unknown), `compiler.py` (chunks → typed specs; cache in memory + `./.cache/specs/<corpus-hash>/`) |
| `agents/orchestrator/` | `state.py` (session state), `router.py` (qna / apply / answer / other; typed commands for a step's buttons), `graph.py` (LangGraph nodes, blocks, transitions) |
| `agents/qna` | Rewrite question → retrieve → streamed answer with citations, or "not found" |
| `agents/intake` | Map text to product / category; parse and validate detail answers |
| `agents/classification` | One call per file → per-page `{page, doc_id, confidence}` → segments |
| `agents/extraction` | One call per segment with a runtime JSON schema; snippet check; statement rows via `services/statement.py` |
| `agents/eligibility` | Evaluate metrics, slabs, rules and checks in dependency order; LLM writes only the explanation |
| `services/` | `files.py` (GridFS, page reading), `statement.py` (row parser + aggregates), `external_data.py` (fixtures), `application.py` (number, snapshot), `report_pdf.py` (PyMuPDF), `chunking.py` (existing) |
| `api/` | `chat.py` (SSE), `upload.py`, `applications.py` (queue), `report.py` (PDF) |

Import rules (enforced by `tests/test_layering.py`): agents import only `app.rag`, `app.specs`,
`app.services`, `app.llm` (and their own package); no agent imports another; only the orchestrator imports agents.

## Spec compiler

For (product, category): several retrieval queries per item type → dedupe → structured LLM calls
(medium effort) in parallel: details, documents, rules + slabs, external fields, cross-checks; then
fields per document and metrics for every key the rules need (up to 3 rounds). Code then drops items
whose `source_chunk_id` is missing or not among the retrieved chunks, and items whose expression fails
`expr.validate`. No documents or no rules → "this product cannot be processed yet".
`list_products()` / `list_categories()` use the same path and cache.

## Graph (one invocation per user turn; state saved in `sessions`)

```
START → router ─┬─ qna ───────────────→ (application in progress? reprompt pending step) → END
                ├─ product → category → details ⟲ → requirements → documents ⟲ → extract ⟲
                │        → eligibility ─┬─ blocked (non-waivable Fail) → edit details → …
                │                       └─ confirm ─┬─ Submit → submit → END
                │                                   └─ Edit → details | documents | extract
                └─ other → help text → END
```
`pending_step` decides which node consumes the next answer. Each node emits blocks through the
LangGraph custom stream; a node that needs input ends the turn.

## API

| Method | Path | Body / result |
|---|---|---|
| POST | `/api/chat` | `{session_id, message?, action?}` → SSE: `message` (new agent bubble), `token` (text delta), `block` (structured block), `why` (citations for the streamed text), `error`, `done` |
| POST | `/api/upload` | multipart `session_id`, `files[]` → file records `{file_id, name, size, pages, content_type}` |
| GET | `/api/underwriter/queue` | submitted applications (list) |
| GET | `/api/applications/{number}/report` | PDF |

Blocks: `text`, `table`, `buttons`, `status`, `upload`, `assignments`, `editable_table`,
`meter`, `progress`, `result_card`, `application_card`. Typed answers go in the chat box (there is no
inline answer field). A block with an `id` that is sent again replaces the one already shown (used by
`status`: a loader while busy, then a check when done). Any block may carry `why` (citations, rule IDs),
shown only inside a "Why?" expander. Actions: `{type, label, ...}`; the label is shown as the user's message.
At a step with buttons (confirm answers, documents, verification, eligibility, summary, edit), a typed message can
stand for a button: `router.typed_action` picks one of that step's actions (or none) with one low-effort LLM
call, and `graph._checked_action` keeps it only if every key, file and document id it names exists. "Submit" is
picked only for a clear instruction, never for a question about submitting.

## Numbers

Every number shown comes from code: the expression evaluator (metrics, slabs, rules), the statement
aggregator, or validated user input. The LLM extracts values and writes prose only; explanations whose
numbers are not in the results JSON are regenerated once, then replaced by a template.
