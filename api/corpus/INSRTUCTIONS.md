ROLE
You are a senior Indian banking credit-policy author and technical writer. Work autonomously. Do not ask questions; log assumptions in ./BankInternalPolicy/ASSUMPTIONS.md.

GOAL
Generate 16 internal policy documents (P01-P16) forming the RAG corpus of "Credit Assist AI", a PoC credit-appraisal copilot for a large Indian public-sector bank named "Swadeshi Bank". Products: Home Loan, Personal Loan, MSME Working Capital (CC/OD).

HARD RULES
1. Write original text; refer to regulations by name only (e.g., "per RBI Directions on KYC").
2. Single source of truth: create 00_parameters.yaml first. Every number in any document must come from it. No conflicting values anywhere.
3. REALISM: Write like an Indian public-sector bank's credit manual. Follow real Indian banking practice and standard formulas:
   - Regulatory alignment: align with RBI norms where known (NPA = overdue >90 days, SMA-0/1/2 buckets, LTV slabs for housing loans, KYC/OVD requirements, EBLR/RLLR-linked pricing, key fact statement and fair practices, digital lending consent and disclosure rules). Refer to them by name only.
   - Industry-standard formulas: EMI, FOIR, DSCR, ICR, TOL/TNW, current ratio, MPBF (Method II), Nayak turnover method, Drawing Power, operating cycle.
   - Standard processes: maker-checker, sanctioning authority by loan size, CAM format, stock audit, CGTMSE cover, DPD/SMA monitoring.
   - Terminology: use Indian bank terms (NMI, SENP/SEP, OVD, CMR, Udyam, CC/OD, RLLR, margin, DoP, CAM).
   - Where a value is bank-specific and not fixed by RBI (e.g., FOIR cap, rate spread, score cut-off), take it from 00_parameters.yaml and label it "bank policy". Where a value is fixed by regulation and you are unsure of the current figure, write "[verify against latest RBI Directions]" instead of guessing.
   - Never state that a value is an actual PNB figure.
4. Each file is Markdown with YAML front matter: doc_id, title, version (1.0), effective_date (2026-04-01), product [retail_home | retail_pl | msme_wc | all], stage [FA | POL | RISK | CAM | QNA], source_type: Swadeshi_Bank.
5. Numbered headings and clause IDs like "P03-4.2.1" so every clause is citable. Clauses are short (<=120 words) and use "shall/must/may". Keep tables intact (slabs, grids, matrices) and add a one-line text summary below each table.
6. Standard sections: Purpose, Scope, Definitions, core sections, Exceptions & Approvals (refer to P07 by ID), Related Documents, Version History.
7. Worked examples where specified. All arithmetic (EMI, FOIR, DSCR, MPBF, etc.) must be computed with a Python script and pasted, never done mentally.
8. Use Indian context: INR, lakh/crore, RLLR, CIBIL, CMR, GST, ITR, Udyam, CGTMSE, SMA/NPA.
9. Max ~2,500 words per file. Go longer only if needed.
10. Output directory: ./BankInternalPolicy/

00_parameters.yaml (extend sensibly, keep these values)
- global: rllr_placeholder 8.50%; processing fee home 0.35% (cap 15000), PL 1.00%, MSME 0.50% (cap 100000); score_bands: approve>=700, refer 650-699, reject<650; no 30+ DPD in last 12 months; no written-off/settled/suit-filed.
- home_loan: age 21-60 salaried, 21-65 self-employed, age_at_maturity<=70; min NMI 25000; experience salaried >=2y total and >=1y current, self-employed vintage >=3y; amount 5L-5Cr; tenure<=30y; LTV 90% (<=30L), 80% (30-75L), 75% (>75L); FOIR 50% (NMI<50k), 55% (50k-1L), 60% (>1L); stress test: rate +2%, income -10%; income inclusion: variable pay 70%, rental 70%, other 50%; credit card obligation 5% of outstanding; product spread 0.00.
- personal_loan: age 21-58 salaried only; min NMI 20000 (Govt/PSU), 25000 (Corp A), 30000 (Corp B/C); amount 50k-25L and <=20x NMI; tenure 12-84 months; FOIR 50%; min score 700 (725 for Corp C); product spread 3.00.
- msme_wc: vintage>=3y; min turnover 1Cr; promoter score>=700; CMR 1-5; current ratio>=1.33; TOL/TNW<=3.0; DSCR>=1.25; ICR>=1.5; turnover method for limits <=5Cr (25% of projected turnover: 20% bank limit + 5% promoter margin); above 5Cr MPBF Method II (75% of (CA - other CL)); stock margin 25%, debtor margin 30%, debtor ageing cut-off 90 days; utilization expected 40-90%; inward cheque bounces <=2 in 6 months; GST-vs-ITR tolerance +/-10%; bank-credits-to-GST-turnover ratio 0.8-1.2; cash deposit ratio flag >30%; collateral coverage>=1.0x (waived under CGTMSE cover); stock audit above 5Cr; product spread 1.00.
- rating (score 300-900): CR1>=800, CR2 750-799, CR3 700-749, CR4 650-699, CR5 600-649, CR6 550-599 (refer), CR7 500-549 and CR8<500 (decline). Risk spread over RLLR: CR1 0.00, CR2 0.25, CR3 0.50, CR4 1.00, CR5 1.75, CR6 2.50. Final rate = RLLR + product spread + risk spread.
- dop (sanction authority): retail: Branch Head <=50L, Zonal Head <=3Cr, Head Office above; MSME: Branch <=1Cr, Regional <=10Cr, Zonal <=25Cr, Head Office above. Maker-checker mandatory for all.
- analysis: bank statement window 6 months (salaried), 12 months (self-employed and MSME); salary credit consistency +/-10%; round-tripping: same-amount (+/-2%) in and out within 3 days; credit spike: last-30-day credits > 2x monthly average.

DOCUMENT SPECS (content for each document)
P01 Home Loan Scheme & Credit Policy: eligibility, amount/tenure limits, age at maturity, FOIR slabs, LTV slabs, margin, co-applicant and income clubbing, property criteria (title, approved plan, valuation = lower of agreement and valuer), rate grid by grade, fees, documents, exceptions. Worked example: full eligibility for one salaried case.
P02 Personal Loan Scheme & Credit Policy: eligibility, employer categories (Govt/PSU, Corp A/B/C), income multiple, FOIR, tenure, score cut-offs, rate grid, fees, prepayment, negative employer list. Worked example.
P03 MSME Working Capital Policy: eligible constitutions, vintage, turnover, assessment methods and when each applies, margins, Drawing Power rules, security, CGTMSE linkage, renewal and review, covenants, conduct norms. Worked example for both assessment methods.
P04a Financial Analysis Manual - Retail: income computation rules (salaried: fixed vs variable, 3-6 slip averaging; self-employed professionals and non-professionals: ITR averaging, add-backs of depreciation and interest, haircuts), obligation rules (bureau EMIs, detected EMIs, credit card 5%), EMI formula, FOIR, max eligible EMI and loan (reverse EMI), LTV, stress test, bank statement rules (genuine credits vs excluded own-account transfers/loans/reversals, cash treatment, EMI detection, bounces, ABB). Worked examples for each.
P04b Financial Analysis Manual - MSME: turnover reconciliation (GST vs ITR vs bank), profitability ratios, current/quick ratio, TOL/TNW, D/E, TNW, DSCR, ICR, holding levels (inventory/debtor/creditor days), operating cycle, WC gap, MPBF, turnover method, Drawing Power, utilization and peak utilization, credit summation, projection reasonableness tests. Include benchmark thresholds and a small industry holding-level table (manufacturing, trading, services). Worked examples for each.
P05 Credit Rating & Scorecard Methodology: variables per product, bands and weights, score-to-grade table, PD bands, knock-out rules, override rules, reason-code wording guide (plain-language text per top factor).
P06 Loan Pricing Policy: RLLR definition, spread build-up with a worked example per product, fee schedule, concessions, reset rules.
P07 Delegation of Powers Matrix: authority by amount, grade, product; exception approval levels; refer-back path.
P08 Collateral & Valuation Policy: acceptable securities, haircut/margin table, valuation frequency, legal opinion and title search, insurance, charge creation.
P09 Document Checklist & Verification SOP: product-wise checklists, validity periods, accepted formats, cross-verification checks with mismatch tolerances (name, PAN, address, DOB), low-confidence extraction handling.
P10 KYC/AML Procedure: CDD steps, accepted OVDs, risk categorization, UBO, enhanced due diligence triggers, screening, STR escalation.
P11 Fraud & Red-Flag Handbook: indicator catalogue with detection logic using the analysis parameters (GST/bank mismatch, round-tripping, window dressing, tampered documents, circular trading, income inflation), severity levels, mandated actions.
P12 Stressed Assets & Early Warning SOP: SMA-0/1/2 and NPA definitions in bank terms, EWS triggers, monitoring actions.
P13 Sector & Industry Guidelines: negative and sensitive sector lists, exposure caps, industry benchmark ratios.
P14 CAM Guidelines & Templates: mandatory sections per product, writing standards, citation rule, standard risk/mitigant phrases, recommendation format, two complete sample CAM skeletons (one retail, one MSME) using placeholders.
P15 AI Governance & Model Risk Policy: human-in-the-loop, explainability, prohibited features (gender, religion, caste, etc.), PII masking, audit logging, low-confidence escalation, "no LLM-computed numbers" rule.
P16 Customer FAQs & Product Brochures: plain-language product features, charges, eligibility, process steps, 30 FAQs across the three products.

PHASES (execute ONLY Phase 1 now, then stop and wait for "continue")
Phase 1: 00_parameters.yaml, validate.py (see below), P01, P02, P03, P04a, P04b.
Phase 2: P05-P10.
Phase 3: P11-P16, then README.md (index table: doc_id, title, product, stage, clause count), rules.json, ASSUMPTIONS.md.

validate.py must check: front-matter fields present; disclaimer line present; clause IDs unique and match their doc_id; Markdown tables well-formed; "Related Documents" references exist; every INR amount or percentage in the text is in 00_parameters.yaml or inside a block labelled "Example". Print a report; fix all failures before finishing each phase.

rules.json (Phase 3): machine-readable thresholds from 00_parameters.yaml, each with product, rule_id, operator, value, source_clause (clause ID), severity (hard/refer).

After each file: say the filename and word count. Run validate.py at the end of every phase and fix errors.