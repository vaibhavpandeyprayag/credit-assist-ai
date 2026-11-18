# Credit Assist AI: Core Screens (PoC for PNB)

**Stack:** MongoDB Atlas (data + vector/lexical search) · OpenAI API (LLM, vision extraction, embeddings)
Screens are in **lifecycle order**. Agents: A1 Orchestrator, A2 Document, A3 Financial, A4 Policy, A5 Risk, A6 Memo.
Roles: **Maker** (credit officer/RM), **Checker** (sanctioning authority), **Admin**.

**Total: 10 screens + 1 global Agent Trace panel.**

| # | Screen | Lifecycle Stages | Merged From |
|---|--------|------------------|-------------|
| 1 | Login | Entry | n/a |
| 2 | Dashboard & Case Queue | Case selection | n/a |
| 3 | New Application | 1 Capture | n/a |
| 4 | Documents & Extraction | 2–3 | Upload + Extraction Review |
| 5 | KYC & Applicant 360 | 4 | KYC/Data Pull + Applicant 360 |
| 6 | Financial Analysis | 5 | n/a |
| 7 | Eligibility, Risk & Pricing | 6–7 | Policy Check + Risk Assessment |
| 8 | CAM Editor | 8 | n/a |
| 9 | Review & Decision | 9–10 | Maker Decision + Checker Approval |
| 10 | Sanction & Audit Trail | 11–13 | Sanction Letter + Audit Trail |
| G | Agent Trace (global panel) | 2–8 | Live Run Viewer |

---

## 1. Login
- Username/password (mock SSO), role selector (Maker / Checker / Admin)
- Banner: "AI-assisted, human decides"

## 2. Dashboard & Case Queue
- KPI tiles: open cases, pending my action, avg turnaround, approval rate
- Case table: Case ID, applicant, product, amount, stage, risk grade, flags, age
- Filters (product, stage, grade) and search (name/PAN)
- **New Application** button; click a row to open the case

## 3. New Application (Stage 1)
- Product selector: Home Loan / Personal Loan / MSME Working Capital
- Applicant details: name, PAN, DOB or constitution, mobile, address
- Loan request: amount, tenure, purpose (MSME: existing limit, turnover estimate)
- Employment/business details, optional co-applicant/guarantor
- Consent checkbox, **Submit** (starts A1 Orchestrator)

## 4. Documents & Extraction (Stages 2–3, A2)
**Upload tab**
- Checklist per product (Retail: KYC, salary slips, ITR, bank statement; MSME: KYC, GST returns, financials, bank statement)
- Drag-and-drop per item, status chip (Pending / Processing / Verified / Issue), completeness bar
- "Request missing documents" button, tamper/prompt-injection scan result per file

**Review tab**
- Split view: document preview (left), extracted fields (right)
- Per field: value, confidence %, edit; low confidence highlighted
- Cross-document validation panel: name/PAN/address/DOB mismatches with severity
- Actions: accept all, correct field, re-run extraction

## 5. KYC & Applicant 360 (Stage 4)
- Data-pull cards with status and timestamp: KYC/CKYC, PAN, bureau (CIBIL/CMR), GST, bank data (mock Account Aggregator); retry per card
- Tabs: **Profile**, **Bureau** (score, active loans, DPD, enquiries), **Bank relationship**, **Financials** (extracted), **Documents**
- Consent log, case event timeline

## 6. Financial Analysis (Stage 5, A3)
- **Retail view:** income summary, obligations, FOIR gauge, EMI calculator, LTV/margin, max eligible loan, stress test
- **MSME view:** turnover reconciliation (GST vs ITR vs bank), ratios (current ratio, TOL/TNW, DSCR, ICR), holding levels, MPBF/limit assessment, utilization
- **Bank statement analytics (both):** inflow/outflow chart, average balance, detected EMIs, bounces, cash-deposit ratio
- Tooltip on every number showing formula and source
- A3 narrative box labelled "AI-generated"

## 7. Eligibility, Risk & Pricing (Stages 6–7, A4 + A5)
**Eligibility section**
- Criteria table: criterion, applicant value, policy limit, status (Pass / Fail / Refer), citation link
- Overall badge: Eligible / Refer / Not eligible
- Citation drawer (policy clause, source, page); "Not found in policy" warning when evidence is missing
- Exception request field

**Risk & pricing section**
- Risk grade, score, default-probability band
- SHAP reason-code chart with plain-language text
- Recommendation card: amount, tenure, rate (RLLR + spread), EMI
- Red-flag list with evidence links (GST/bank mismatch, round-tripping, credit spikes)

## 8. CAM Editor (Stage 8, A6)
- Section navigator: Borrower summary, Financials, Strengths, Risks, Mitigants, Policy compliance, Recommendation
- Editable text per section, AI-generated badge, "Regenerate section"
- Source chips on each claim (click opens document page or policy clause)
- Version history, **Export PDF/DOCX**

## 9. Review & Decision (Stages 9–10, human gates)
Role-based view of one screen:
- **Common:** summary strip (grade, terms, flags, policy status), read-only CAM link, AI recommendation vs final decision comparison
- **Maker:** Recommend Approve / Reject / Refer Back, override amount/tenure/rate with mandatory reason, comments, **Submit to Checker**
- **Checker:** maker remarks and overrides highlighted, Approve / Reject / Refer Back, authority-level check by loan amount, mandatory remarks, mock e-sign

## 10. Sanction & Audit Trail (Stages 11–13)
**Sanction tab**
- Auto-generated sanction letter preview (terms, conditions, security, validity), download PDF
- Mock CBS/LOS handoff status: Documentation → Disbursal

**Audit tab**
- Filterable log: timestamp, user/agent, action, input/output reference, outcome
- Per-case view (Maker/Checker) and global view (Admin)
- "AI output vs final decision" diff, export CSV

## G. Agent Trace (Global Panel, A1)
Collapsible side panel available on screens 4–9, also openable full page.
- Timeline: Document → Financial → Policy → Risk → Memo, with status and duration
- Expandable steps: tool called, input, output, retries
- Orchestrator decisions (e.g., "Low confidence → back to Document Agent")

---

## Screen → Data & AI Mapping

| Screen | MongoDB Atlas Collections | OpenAI Usage |
|--------|---------------------------|--------------|
| 1 Login | `users` | none |
| 2 Dashboard | `cases` (aggregation pipelines for KPIs) | none |
| 3 New Application | `cases`, `applicants` | none |
| 4 Docs & Extraction | `documents` (files in GridFS or object storage), `extractions` | Vision/LLM with structured outputs for field extraction; injection scan |
| 5 KYC & 360 | `external_data` (mock KYC/bureau/GST/AA) | none |
| 6 Financial Analysis | `analysis` | LLM only for the narrative (numbers from code) |
| 7 Eligibility, Risk & Pricing | `policy_chunks` (Atlas Vector Search + Atlas Search for hybrid), `policy_checks`, `risk_assessments` | Embeddings for RAG, LLM for cited justification and red-flag summary |
| 8 CAM Editor | `cams` (versioned) | LLM section drafting with source references |
| 9 Review & Decision | `decisions` | none |
| 10 Sanction & Audit | `audit_logs`, `sanctions` | none |
| G Agent Trace | `agent_runs` (steps, tool calls, state) | n/a (displays Orchestrator tool-calling output) |

## Implementation Notes
- **Hybrid RAG on Atlas:** Atlas Search (lexical/BM25-style) + Atlas Vector Search, merged with rank fusion, then reranked.
- **Embeddings:** an OpenAI embedding model, with the model name stored in chunk metadata for re-indexing. Verify current OpenAI model names before building.
- **Structured outputs:** use JSON-schema outputs for extraction, risk reasons, and CAM sections to keep parsing reliable.
- **PII masking** before every OpenAI call (PAN, Aadhaar, account numbers, mobile).
- **Data residency:** OpenAI API is a hosted service, so include a slide for an on-prem/private LLM option for PNB's production deployment.
