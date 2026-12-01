# Assumptions

Decisions taken without asking, as the brief requires.

## Codebase and layout
- The new app lives beside the existing one, in `assist/api` (FastAPI) and `assist/web` (React + TypeScript + Vite + Tailwind, the existing stack). Moving or deleting the old `api/` and `client/` code was blocked as too risky (they hold uncommitted work), so they are left untouched. Reused code was copied: `chunk_pdf` and its constants, the `Chunk` model, the Atlas store and RRF merge, the page reader, layout and RapidOCR helpers, the bank-statement row parser, the PyMuPDF report machinery, and the chat composer, markdown renderer and icons.
- The corpus folder lives in the new project at `assist/api/corpus`. `POLICY_DIR=/api/corpus/IndexedPolicyDocs/` does not exist on Windows as an absolute path, so a leading `/` that is not found is read relative to the project root (`assist/`). The old app's `CORPUS_DIR` points to the same folder (`../assist/api/corpus/IndexedPolicyDocs`).
- Same MongoDB database as before. The new app reads and writes only `policy_chunks`, `sessions`, `files` (+ GridFS `files.files` / `files.chunks`) and `applications`. Old collections (`cases`, `chats`, `products`, ...) were not dropped.
- Ingestion makes `policy_chunks` equal to POLICY_DIR (stale ids are removed). The old app's RAG reads the same collection.
- Ports: API 8001, web 5174, so the old app (8000 / 5173) can still run.

## Retrieval
- `RETRIEVAL_MIN_SCORE` applies to the best Atlas vector score ((1 + cosine) / 2) of the retrieved chunks, because RRF scores are rank-based. With `gemini-embedding-001` (1024 dimensions) in-policy questions scored 0.837–0.855 and out-of-policy ones 0.715–0.736, so it is set to **0.76**. (With `gemini-embedding-2` the groups were 0.872–0.922 and 0.772–0.845, and 0.86 was used.) The answer prompt is a second guard: the model replies `NOT_FOUND` when the passages do not answer.
- The compiler retrieves with `expand_parts=True`: when a chunk is one part of a table that `chunk_pdf` split ("part i/n"), the other parts are returned too, so a rules or slab table is always complete.

## Spec compiler
- The policy states "asked when" as a stage ("At login"), not a condition, so `asked_when` is `true` unless the policy gives a condition, and `false` when the policy uses the detail only for other categories (e.g. business vintage for Salaried applicants). Details the policy lists are asked even when no compiled rule reads them (e.g. the MSME requested limit).
- A detail whose answer follows from the category (e.g. `employment_type` for Salaried, also when its options include the category name) is pre-filled and not asked. A detail the policy can compute (e.g. `credit_grade` from the credit grade slab) or read from a document is not asked.
- A product policy may reuse keys defined in another policy (Personal Loan reuses the Home Loan age, tenure and amount questions); the compiler resolves missing keys by retrieval across the whole corpus.
- Rule conditions that restate the category (`... and employment_type = Salaried`) are compiled per category: rules for other categories are left out and the category clause is dropped. A condition that combines a case and a requirement (`property_type = Under construction and hl_plan_approval_status = Yes`) is compiled as `if(case, requirement, true)`.
- Threshold tables that supply one value per key become constant metrics; score-band tables (credit grade) become slabs with text outputs.
- Unknown keys in an expression are allowed (they evaluate to Unknown); only syntax and whitelist failures drop an item.
- Specs are cached per (product, category) under `./.cache/specs/<corpus hash>-v<compiler version>/`. The first compilation of a product takes about two minutes.

## Expression language
- `=` in policy text means equality; `×`, `−`, `≤`, `≥` are normalised. Text comparisons ignore case and extra spaces.
- `and` / `or` with an Unknown operand are Unknown (strict propagation). `if()` evaluates only the branch it selects.
- `years_between` returns calendar years (whole years exact, the rest as a fraction).

## Eligibility
- Numeric fields of documents the category does not provide (e.g. ITR income for a Salaried applicant) count as 0 in formulas; that income is not part of the application. Other missing values stay Unknown.
- Cross-verification checks are evaluated with the rules and shown in the same table. They are not waivable (the SOP gives no waiver), so a failed check with outcome Fail blocks submission.
- The policy reads `valuer_value_inr` from a post-sanction valuation report, so LTV is Unknown at application and goes to the underwriter.
- Meters are shown for rules on percentages and ratios (keys ending `_pct`, `ratio`, or metrics in percent or times).

## Documents
- Accepted files: PDF, PNG, JPG up to 10 MB each, at most 20 pages read per file (technical limits, not policy).
- Snippet check: exact (letters and digits, case-insensitive) on text-layer pages; on image pages the snippet is compared with local OCR text and accepted when 80 % of it matches one block. A value without a snippet is rejected.
- Bank-statement aggregate fields (sum, monthly average, count, latest, recurring debit, daily balance, days or months covered) come from code; the compiler picks the aggregate for each field. With no matching rows, sums, counts and recurring debits are 0; other aggregates are Unknown.
- The applicant's PAN for the external-data lookup is the first PAN-shaped extracted value whose key contains `pan`; the name is the `*_name` field of the same document.
- `fixtures/external_data.json` was created by one LLM call after the first compilation. Its `default` record uses `{applicant_pan}` and `{applicant_name}` so bureau identity fields echo the applicant. **Review it**: it proposed a bureau EMI of ₹18,000, which makes the stress-test rule fail for the sample salary at higher loan amounts.

## Samples and e2e
- `samples/home_loan/` holds the Customer1 files from `assist/api/corpus/Uploadables` plus a synthetic PAN card (`PAN_Card.pdf`), since the policy requires a PAN document and none was provided.
- `PropertyDocuments.pdf` is a "property particulars form" that says it is not a title record. The classifier correctly leaves it unassigned; the e2e script assigns it to the still-missing document, as a customer would in the tray.
- The e2e answers (age 26, ₹10,00,000 over 240 months, ...) are test data for that applicant.

## Not done (out of scope or not listed)
- No authentication: every endpoint, including the underwriter queue and reports, is open. Add access control before any non-local use.
- No session reload in the UI: a page refresh starts a new chat.
