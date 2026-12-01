# Credit Assist

A chat-based loan assistant (proof of concept). A customer asks policy questions or applies for a loan in one chat: the agent asks for details and documents, classifies and reads them, checks eligibility, and submits the application to an underwriter with an application number and a PDF report.

Everything product-specific (products, categories, questions, documents, fields, metrics, rules) is read from the policy PDFs at runtime. See [docs/DESIGN.md](docs/DESIGN.md) and [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md).

| Folder | What |
|---|---|
| `assist/api` | FastAPI + LangGraph backend |
| `assist/web` | React + TypeScript + Vite chat UI |
| `assist/api/corpus/IndexedPolicyDocs` | Policy PDFs (`POLICY_DIR`), also used by the old app's Re-index button |
| `api/`, `client/` | Earlier app, unchanged |

## Setup

Requirements: Python 3.12, Node 20+, a MongoDB Atlas cluster, an OpenAI API key, and an embeddings endpoint (OpenAI or any OpenAI-compatible provider).

```powershell
cd assist/api
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.lock.txt   # exact versions of the working environment (requirements.txt: direct deps)
copy .env.example .env        # then fill in MONGODB_*, OPENAI_*, EMBEDDING_*
python -m scripts.fetch_face_models   # face match models (about 39 MB) into api/models/face
```

### Revert follow-up (Relationship Manager's Action tab)

When an underwriter reverts an application, the first opening of its Action tab starts the revert follower agent (`app/agents/revert_follower`). It reads the underwriter's remark with the application and lists what is needed: values, mapped to the application's fields where possible (including rule inputs nothing provided yet, such as `valuer_value_inr` for LTV), and documents. The RM types values or attaches PDFs / images in the chat; code validates each value, and a value read from a document must appear on its page. A value for one of the application's fields is written into the application at once (it is also kept on the revert record), eligibility is re-checked and shown, and when everything is in the RM is asked to resubmit. The same application goes back to awaiting review with a history entry and a record per revert in `reverts` (remark, requests, answers, files, conversation, original values, eligibility when reverted and after). The report (section 8) and the underwriter's analytics chat include every revert.

In the analytics chat, an underwriter can let an Unknown or Refer check pass ("the valuer value is 80 lakh, pass HL-ELG-17", "the photo comparison is fine, allow it"). After they confirm the card, the check passes with an "Allowed by underwriter" marker (who, when, their note), the outcome is summarised again and the history gets an entry. The field value is not written. Allowances are kept in `allowances` and re-applied whenever eligibility is re-checked; a Fail is never overridden.

### Face match (identity document vs PAN card)

When eligibility is checked, the face on the identity document (the OVD, for example Aadhaar) is compared with the face on the PAN card: OpenCV YuNet detects the largest face on each document, SFace embeds it, and the two embeddings are compared by cosine similarity. The similarity (clamped to 0–100%) is reported as the match confidence. There is no pass/fail threshold: the policy's photo match check (`HL-XCK-06`, `PL-XCK-06`) shows the confidence with status Refer, so the underwriter judges it. When a document is missing, has no detectable face, or the models are not downloaded, the check is Unknown with the reason. The result is in the chat's eligibility table, the report (web and PDF, section 6) and the underwriter's analytics context.

The environment lives in `assist/api/.venv`; run every backend command from `assist/api` with it activated.

```powershell
cd assist/web
npm install
```

All configuration is in `assist/api/.env` (see `.env.example`).

## Ingest the policies

```powershell
cd assist/api
python -m scripts.ingest_policies
```

Or click **Re-index policies** at the top right of the chat (`POST /api/corpus/reindex`): it deletes every policy chunk, then chunks, embeds and stores all PDFs in `POLICY_DIR` again. Embedding runs before the delete, so if the embedding service fails the old index stays as it was. Chat sessions and submitted applications are kept.

The script chunks every PDF in `POLICY_DIR` with `chunk_pdf`, embeds the chunks, and upserts them into `policy_chunks` by chunk id. It is idempotent: unchanged chunks are not re-embedded and chunks no longer produced are removed. It also creates the two Atlas indexes if they are missing (Atlas builds them in the background; wait until both are READY).

### Atlas index definitions

Vector Search index `policy_chunks_vector` on `policy_chunks` (set `numDimensions` to `EMBEDDING_DIMENSIONS`):

```json
{
  "fields": [
    { "type": "vector", "path": "embedding", "numDimensions": 1024, "similarity": "cosine" },
    { "type": "filter", "path": "metadata.doc_id" },
    { "type": "filter", "path": "metadata.chunk_type" }
  ]
}
```

Atlas Search index `policy_chunks_search` on `policy_chunks`:

```json
{
  "mappings": {
    "dynamic": false,
    "fields": {
      "text": { "type": "string" },
      "metadata": { "type": "document", "fields": { "doc_id": { "type": "token" }, "chunk_type": { "type": "token" } } }
    }
  }
}
```

Query embeddings are not cached: every retrieval embeds its query. Mind the embedding provider's quota: the Gemini free tier allows 1,000 embedding requests a day, and compiling all three products uses about 75 queries each time the specs are rebuilt.

### Tuning `RETRIEVAL_MIN_SCORE`

The QnA agent answers only when the best vector score ((1 + cosine) / 2) of the retrieved chunks reaches `RETRIEVAL_MIN_SCORE`. With `gemini-embedding-001` (1024 dimensions), in-policy questions scored 0.84–0.86 and out-of-policy questions 0.71–0.74, so it is 0.76. (With `gemini-embedding-2` the groups were 0.87–0.92 and 0.77–0.85, and 0.86 was used.) Re-check it if you change the embedding model: ask a few questions of each kind and set the value between the two groups.

## Run

```powershell
cd assist/api
uvicorn app.main:app --port 8001
```

```powershell
cd assist/web
npm run dev        # http://localhost:5174 (proxies /api to port 8001)
```

The first application for a product and category compiles its spec from the policy (about two minutes); later ones use the cache in `assist/api/.cache/specs`. After the first compilation the app creates `assist/api/fixtures/external_data.json` (bureau and registry data) with one LLM call. Review it.

API: `POST /api/chat` (server-sent events), `POST /api/upload`, `GET /api/underwriter/queue`, `GET /api/applications/{number}/report`, `POST /api/corpus/reindex`. There is no authentication, so anyone who can reach the API can also wipe and rebuild the index; do not expose this beyond your machine.

## Tests

```powershell
cd assist/api
python -m pytest -q tests                # expression language, compiler validation, import rules
python -m scripts.e2e_demo               # needs the API running; scenarios (a) to (f)
```

## Add a new policy PDF

1. Write the policy in the same structure as the existing ones (tables for application details, required documents, fields to extract, rules, slabs and metrics; snake_case keys; rule IDs).
2. Put the PDF in `POLICY_DIR` with a unique file-name prefix (for example `P17_...pdf`); the prefix becomes the chunk-id prefix.
3. Run `python -m scripts.ingest_policies`.
4. Restart the API. The corpus hash changes, so products, categories and specs are compiled again from the new corpus on first use.
