# Credit Assist AI: Core Demo Design (PoC for PNB)

> All thresholds below are **illustrative values for a mock internal credit policy**, not actual PNB policy. Products in scope: **Retail (Home/Personal Loan)** and **MSME Working Capital (Cash Credit/OD)**.

---

## 1. Must-Have Features (Core Demo)

| # | Feature | Key Capabilities |
|---|---------|------------------|
| 1 | Document intake & extraction | Upload KYC, salary slips/ITR, bank statements, GST returns, balance sheet. OCR + LLM structured JSON extraction, field-level confidence, cross-document validation (name/PAN/address mismatch) |
| 2 | Applicant 360 view | Profile, mock bureau score and obligations, bank relationship, extracted financials on a single screen |
| 3 | Financial analysis engine | **Deterministic code only (no LLM math)**: bank-statement analytics and ratios (Section 5) |
| 4 | Eligibility & risk scoring | Rule engine for policy checks, scorecard/XGBoost on synthetic data with SHAP reason codes. Output: risk grade, recommended amount, tenure, rate (RLLR + spread) |
| 5 | Policy RAG with citations | Corpus: PNB product pages, RBI directions, mock internal credit policy. Hybrid retrieval (BM25 + embeddings) + reranker, section citations, "not found" fallback |
| 6 | Agentic appraisal workflow | LangGraph orchestrator + specialist agents + tools, with the **agent trace visible in UI** |
| 7 | Auto-generated CAM | Credit Appraisal Memo: summary, financials, strengths, risks, mitigants, policy compliance, recommendation. Editable, PDF/DOCX export, claims linked to sources |
| 8 | Human-in-the-loop decisioning | Approve / Reject / Refer back, override reason, maker-checker, full audit trail |

---

## 2. Application Lifecycle (with Agent Placement)

```
Application → Docs → KYC/Verify → Bureau & Data Pull → Financial Analysis
   → Policy Check → Risk Scoring → CAM → Maker Review → Checker Approval
   → Sanction → Disbursal (mock) → Monitoring (P2)
```

### Cross-cutting layer: Orchestrator (Agent 1)

The Orchestrator is **not a stage**. It runs continuously from submission (stage 1) to the human gates (stages 9–10), and in LangGraph it is the graph itself (supervisor node + conditional edges around stages 2–8).

- **Starts and routes:** creates the case state on submission, decides which agent runs next, and passes shared state between agents.
- **Handles loops:** missing or low-confidence documents go back to stage 2, a policy fail goes to refer-back or a "reject" CAM, and tool failures are retried.
- **Enforces gates:** the case cannot reach sanction without maker and checker approval.
- **Logs the trace:** every handoff goes into the agent trace and audit log.

### Stage-wise lifecycle

| Stage | Activity | Who/What does it | Agent? |
|-------|----------|------------------|--------|
| 1 | **Application capture**: applicant/RM enters product, amount, tenure, purpose | Web form | No |
| 2 | **Document collection & completeness check**: checklist per product (retail vs MSME) | Doc Agent | **Agent 2** |
| 3 | **Extraction & validation**: OCR, structured JSON, confidence scoring, cross-doc mismatch detection, prompt-injection scan | Doc Agent + OCR tool | **Agent 2** |
| 4 | **KYC & external data pull**: mock KYC/CKYC, PAN, bureau (CIBIL/CMR), GST, Account Aggregator APIs | API tools (called by Doc/Financial agents) | Tools |
| 5 | **Financial analysis**: bank-statement analytics, income/ratio computation (code), then narrative interpretation of trends | Financial Analyst Agent invokes calculators | **Agent 3** |
| 6 | **Policy & compliance check**: deterministic rule engine for hard rules + RAG over policy/RBI docs for clauses, exceptions, and cited justification | Policy Agent + rule engine + RAG | **Agent 4** |
| 7 | **Risk assessment**: scorecard/ML score, SHAP reasons, red-flag synthesis, recommended amount/tenure/rate | Risk Agent + ML model tool | **Agent 5** |
| 8 | **CAM drafting**: compile all outputs into a cited memo | Memo Writer Agent | **Agent 6** |
| 9 | **Maker review**: officer edits CAM, checks flags, may override with reason | Human | No (HITL) |
| 10 | **Checker / sanctioning authority**: approve, reject, or refer back (authority by loan size) | Human | No (HITL) |
| 11 | **Sanction letter & terms**: generated from approved CAM template | Template engine | No |
| 12 | **Documentation & disbursal**: mocked CBS/LOS handoff | Stub | No |
| 13 | **Post-disbursal monitoring (EWS)**: *P2, optional* | Monitoring job | Optional |

**Human gates:** stages 9 and 10 are mandatory. The AI recommends, the officer decides, and every step is audit-logged.

### Agent flow

```
Orchestrator (A1): runs continuously, routes, loops, enforces gates, logs trace
┌──────────────────────────────────────────────────────────────────────────────┐
│ Doc (A2) → Financial (A3) → Policy (A4) → Risk (A5) → Memo (A6) → Human gates │
│    │            │               │             │           │                   │
│ OCR, KYC,   Calculators,    Rule engine,  Scorecard/XGB, CAM template,        │
│ bureau, GST bank analytics  RAG retriever SHAP, flags    PDF/DOCX export      │
└──────────────────────────────────────────────────────────────────────────────┘
        ↑ referral / missing-docs loops return to A2 via the Orchestrator
```

---

## 3. Total Number of Agents

**Total = 6 agents** (1 supervisor + 5 specialists), all in the core demo.

| # | Agent | Role | Tools |
|---|-------|------|-------|
| A1 | Orchestrator (Supervisor) | Plans, routes, handles retries/referrals, enforces human gates | Sub-agents, state store |
| A2 | Document Agent | Checklist, OCR, extraction, validation | OCR, KYC/bureau/GST mocks |
| A3 | Financial Analyst Agent | Runs analytics, interprets trends | Calculators, bank-statement analyzer |
| A4 | Policy & Compliance Agent | Eligibility checks and policy citations | Rule engine, RAG retriever |
| A5 | Risk Agent | Score, grade, pricing, reason codes | ML model, SHAP, anomaly checks |
| A6 | Memo Writer Agent | Drafts CAM with source links | Template engine, exporter |

*Not agents (deterministic components):* rule engine, calculators, scorecard model, OCR.
*Optional P1 agents (+2 = 8 total):* Fraud/Red-Flag Agent, Case Copilot Chat Agent.

---

## 4. Eligibility Criteria Terminology

### i. Retail (Home / Personal Loan)

| Term | Meaning | Sample Rule (illustrative) |
|------|---------|----------------------------|
| Age / Age at maturity | Applicant age at entry and at loan end | 21–60 (salaried), 21–65 (self-employed); maturity ≤ 70 |
| Nationality / Residency | Resident Indian (NRI product separate) | Resident Indian |
| Employment type | Salaried, self-employed professional (SEP), self-employed non-professional (SENP) | Defined per type |
| Work experience / Business vintage | Total and current employer / years in business | ≥ 2 yrs total, ≥ 1 yr current (salaried); ≥ 3 yrs business |
| NMI (Net Monthly Income) | Take-home income after deductions | ≥ ₹25,000 |
| Credit (CIBIL) score | Bureau score | ≥ 700 (approve), 650–699 (refer), < 650 (reject) |
| Credit history flags | DPD, SMA, written-off, settled, suit-filed, wilful defaulter | No DPD 30+ in last 12 months; no written-off/suit-filed |
| FOIR | Fixed Obligation to Income Ratio incl. proposed EMI | ≤ 50–60% depending on income slab |
| LTV (Loan-to-Value) | Loan ÷ property value (home loan) | ≤ 90% for ≤ ₹30L, 80% for ₹30–75L, 75% above (follows RBI LTV norms) |
| Margin / Down payment | Borrower's own contribution | ≥ 10–25% |
| Loan-to-Income multiple | Max loan as a multiple of annual income (personal loan) | ≤ 20× monthly NMI |
| Min / Max loan and tenure | Product limits | Home: up to 30 yrs; Personal: up to 7 yrs |
| KYC compliance | PAN, Aadhaar/OVD, address proof, photo | All verified |
| Co-applicant / Guarantor | Income clubbing eligibility | Allowed for spouse/parents |
| Property title & valuation | Legal and technical report (home loan) | Clear title, valuation = lower of agreement value and valuer's value |
| Existing relationship | Salary account with the bank, vintage | Pricing benefit (not mandatory) |
| Negative lists | Blacklisted employers, restricted pin codes/negative areas | Not in list |

### ii. MSME Working Capital

| Term | Meaning | Sample Rule (illustrative) |
|------|---------|----------------------------|
| Constitution | Proprietorship / Partnership / LLP / Pvt Ltd | Permitted constitutions only |
| MSME classification | Micro/Small/Medium by investment and turnover (Udyam) | Valid Udyam registration |
| Business vintage | Years of operation | ≥ 3 years |
| Min turnover | Annual turnover (GST / audited) | ≥ ₹1 Cr for fresh limit |
| Promoter credit score | Bureau score of promoters/guarantors | ≥ 700 |
| Commercial credit score (CMR) | Bureau rank of the entity | CMR 1–5 |
| Asset classification | Existing NPA/SMA status across lenders | Standard only (no SMA-2/NPA) |
| GST compliance | Registration, return filing regularity, GSTR-1 vs 3B match | No gaps > 2 months; mismatch < 10% |
| Banking conduct | Account vintage, limit utilization, cheque returns, overdrawn days | Utilization 40–90%; ≤ 2 inward bounces in 6 months |
| DSCR | Debt Service Coverage Ratio | ≥ 1.25 |
| Current ratio | Current assets ÷ current liabilities | ≥ 1.33 |
| TOL/TNW | Total Outside Liabilities ÷ Tangible Net Worth | ≤ 3.0 |
| Assessed WC limit | MPBF / Turnover method (Nayak: 25% of projected turnover, of which 5% promoter's margin, for limits up to ₹5 Cr) | Limit ≤ assessed need |
| Promoter's margin | Own contribution towards working capital | ≥ 5% of turnover / 25% of WC gap |
| Collateral & coverage | Primary (stock/debtors) + collateral security, coverage ratio | ≥ 1.0–1.25× (waived under CGTMSE cover) |
| CGTMSE eligibility | Credit guarantee for collateral-free loans | Applicable for eligible limits |
| Drawing Power (DP) | Eligible stock + debtors after margin and creditors | Monitored monthly |
| Industry / sector risk | Negative or sensitive sectors, CRE/NBFC exposure caps | Not in negative list |
| Group exposure | Total exposure across connected entities | Within single/group borrower limits |
| KYC / UBO / adverse media | Entity KYC, beneficial owners, screening results | Clean |

---

## 5. Financial Analysis Calculations

### i. Retail

| Category | Calculation | Formula / Method |
|----------|-------------|------------------|
| **Income** | Gross and net monthly income (salaried) | Average of last 3–6 salary slips; cross-check with salary credits in bank statement |
| | Income (self-employed) | Average of 2–3 years ITR: net profit + depreciation + interest on loans (add-backs) ÷ 12 |
| | Eligible (considered) income | Fixed income 100%, variable/rental/other income at 50–70% haircut |
| **Obligations** | Existing monthly obligations | Sum of EMIs from bureau and detected EMIs in statement; credit card dues at 5% of outstanding |
| **EMI** | Proposed EMI | `EMI = P·r·(1+r)^n / ((1+r)^n − 1)` where r = annual rate/12, n = months |
| **Ratios** | FOIR | `(Existing obligations + Proposed EMI) / NMI × 100` |
| | Max eligible EMI | `(NMI × FOIR cap) − Existing obligations` |
| | Max eligible loan | PV of max EMI over tenure at the offered rate (reverse EMI formula) |
| | LTV | `Loan amount / Property value × 100` |
| | Down payment / margin | `Property value − Loan amount` |
| | Loan-to-Income | `Loan / Annual income` |
| | Stress test | Recompute FOIR with rate +2% and income −10% |
| | Age at maturity | `Age + Tenure` vs. policy cap |
| **Bank statement** | Average Monthly Balance (AMB) | Mean of month-end/daily balances (last 6 months) |
| | Inflow / outflow trend | Monthly total credits and debits, trend slope |
| | Salary credit regularity | Count of months with salary credit, variance in amount |
| | EMI detection | Recurring fixed debits matched to known lenders/NACH |
| | Cheque/ECS bounces | Count of inward returns in 6–12 months |
| | Cash deposit ratio | `Cash deposits / Total credits` |
| | Minimum balance / overdraft days | Days with balance below threshold |
| | Net surplus | `Credits − Debits` (monthly average) |
| **Validation** | Income consistency | Declared income vs. slip vs. bank credits (tolerance ±10%) |

### ii. MSME Working Capital

| Category | Calculation | Formula / Method |
|----------|-------------|------------------|
| **Turnover** | Turnover per source | GST returns, ITR/audited P&L, bank credits (annualised) |
| | Turnover reconciliation | `GST turnover vs ITR vs Bank credits` mismatch % |
| | Sales growth | `(Sales_t − Sales_t−1) / Sales_t−1 × 100` |
| **Profitability** | EBITDA and margin | `EBITDA / Sales` |
| | Net profit margin | `PAT / Sales × 100` |
| | Cash accruals | `PAT + Depreciation` |
| **Liquidity** | Current ratio | `CA / CL` |
| | Quick ratio | `(CA − Inventory) / CL` |
| | Net Working Capital (NWC) | `CA − CL` |
| **Leverage** | TOL/TNW | `Total Outside Liabilities / Tangible Net Worth` |
| | Debt-Equity ratio | `Total debt / Net worth` |
| | TNW | `Net worth − Intangibles` |
| **Coverage** | DSCR | `(PAT + Depreciation + Interest) / (Interest + Principal repayment)` |
| | ICR | `EBIT / Interest` |
| **Activity / holding levels** | Inventory days | `Inventory / COGS × 365` |
| | Debtor days | `Receivables / Sales × 365` |
| | Creditor days | `Payables / Purchases × 365` |
| | Operating cycle | `Inventory days + Debtor days − Creditor days` |
| **Limit assessment** | Working Capital Gap | `Current assets − Current liabilities (excl. bank borrowings)` |
| | MPBF (Method II) | `75% × (CA − Other CL)` |
| | Turnover method (≤ ₹5 Cr) | `25% of projected turnover` (borrower margin 5%, bank limit 20%) |
| | Recommended limit | Lower of requested limit, MPBF/turnover-method limit, and DP-supported limit |
| | Drawing Power | `(Stock + Debtors < 90 days − Creditors) × (1 − margin)` |
| **Bank conduct** | Limit utilization | `Avg. utilised / Sanctioned limit × 100` |
| | Peak vs average utilization | Max and mean daily balance in the limit |
| | Credit summation vs turnover | `Annual account credits / Declared turnover` (target ≥ 0.8–1.0) |
| | Cheque returns, overdrawn/out-of-order days | Count in 6–12 months |
| | Cash deposit ratio, round-tripping check | Cash credits ÷ total credits; matching same-day in/out |
| **Security** | Collateral coverage | `Value of security / Sanctioned limit` |
| **Projections** | Projected vs historical | Growth and margin assumptions vs actual trend (reasonableness) |

---

## 6. Guardrails (Applies to All Stages)

- All numbers come from calculators and the rule engine, **never from the LLM**.
- Every AI claim carries a source (document/page/policy clause). If evidence is missing, the system says **"Not found"**.
- PII masked before LLM calls. Uploaded documents are scanned for prompt injection.
- No protected attributes (gender, religion, caste) in scoring features.
- Audit log: input, output, agent trace, officer action, timestamp.
