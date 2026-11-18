# P14 CAM Guidelines & Templates

## P14-1 Purpose
**P14-1.1** This guideline shall standardize the structure, writing quality, citation practice, and recommendation format for Credit Appraisal Memoranda (CAM) across retail and MSME products.

## P14-2 Scope
**P14-2.1** This guideline applies to CAM preparation for `retail_home`, `retail_pl`, and `msme_wc` proposals and must be read with P01-P13 and P15.

## P14-3 Definitions
**P14-3.1** "CAM" means the Credit Appraisal Memorandum documenting applicant profile, analysis, risks, mitigants, policy compliance, and recommendation.

**P14-3.2** "Clause Citation" means referencing the relevant policy clause ID (e.g., P01-5.1) as evidence for a statement or decision.

## P14-4 Mandatory CAM Sections by Product
**P14-4.1 Retail (Home/Personal Loan):** Applicant and facility details; purpose; KYC/profile summary; income and obligation analysis (P04a); bureau/grade and key factors (P05); property/security details where applicable (P01, P08); pricing and fees (P06); deviations/exceptions; risk and mitigants; compliance checks; recommendation and terms.

**P14-4.2 MSME Working Capital:** Entity/promoter profile; facility structure and purpose; business model and sector view (P13); financial analysis and ratios (P04b); banking conduct and reconciliation; assessment method and DP/security (P03, P08); grade/pricing (P05, P06); covenants and monitoring; deviations; risks and mitigants; recommendation.

| Product | Mandatory CAM Sections (minimum) |
|---|---|
| Retail Home/PL | Applicant & facility, KYC/profile, income/FOIR, bureau/grade, property/security (if applicable), pricing, deviations, risks/mitigants, recommendation |
| MSME WC | Entity/promoter, facility, financials/ratios, banking conduct, assessment/DP/security, grade/pricing, covenants, deviations, risks/mitigants, recommendation |

Summary: CAM sections must comprehensively cover profile, analysis, compliance, security, risks, and a clear recommendation tailored to product type.

## P14-5 Writing Standards and Citation Rule
**P14-5.1** CAM writing must be factual, concise, and evidence-based. Each key eligibility, ratio, pricing, and deviation statement must cite the applicable clause ID(s).

**P14-5.2** Computed figures must be sourced from system/Python-derived outputs; manual mental arithmetic and LLM-computed numbers are prohibited (P15).

**P14-5.3** Unverified information must be clearly marked as pending verification; assumptions must be explicit.

## P14-6 Standard Risk/Mitigant Phrases
**P14-6.1** Risk phrases (illustrative): "Income variability may impact repayment capacity under stress." "High utilization of existing limits indicates tight liquidity." "Property/title due diligence observations require closure before disbursement." "Turnover reconciliation variance requires substantiation."

**P14-6.2** Mitigant phrases (illustrative): "Adequate collateral coverage and insurance mitigate security risk (P08)." "Bureau grade and stable banking conduct support repayment ability (P05, P04a/P04b)." "Sanction covenants and periodic monitoring will track conduct (P03, P12)." "Deviation approved under delegated authority with documented rationale (P07)."

## P14-7 Recommendation Format
**P14-7.1** The recommendation must state: Approve / Refer / Decline, sanctioned amount/limit, tenure/review period, pricing (RLLR linkage and spreads as applicable), key conditions precedent, covenants, and approving authority as per P07.

**P14-7.2** Conditions precedent and post-disbursement conditions must be specific, time-bound, and monitorable.

## P14-8 Exceptions & Approvals
**P14-8.1** CAMs proposing deviations must include a dedicated deviations table referencing policy clause IDs, proposed relaxation, justification, mitigants, and approving authority per P07.

## P14-9 Related Documents
- P01 Home Loan Scheme & Credit Policy
- P02 Personal Loan Scheme & Credit Policy
- P03 MSME Working Capital Policy
- P04a Financial Analysis Manual - Retail
- P04b Financial Analysis Manual - MSME
- P05 Credit Rating & Scorecard Methodology
- P06 Loan Pricing Policy
- P07 Delegation of Powers Matrix
- P08 Collateral & Valuation Policy
- P09 Document Checklist & Verification SOP
- P10 KYC/AML Procedure
- P11 Fraud & Red-Flag Handbook
- P12 Stressed Assets & Early Warning SOP
- P13 Sector & Industry Guidelines
- P15 AI Governance & Model Risk Policy

## P14-10 Version History
| Version | Effective Date | Change Summary | Approved By |
|---:|---|---|---|
| 1.0 | 2026-04-01 | Initial release for Credit Assist AI PoC corpus | Head - Credit Underwriting |

Summary: Version 1.0 standardizes CAM structure, citation discipline, risk/mitigant language, and recommendation format.

## P14-11 Sample CAM Skeletons
### Example 1 - Retail Home Loan CAM Skeleton (Placeholders)
- **P14-11.1 Applicant & Facility:** `[Applicant Name]`, `[Age]`, `[Employment Type]`, Product: Home Loan, Requested Amount `[INR Amount]`, Tenure `[Months/Years]`, Property `[Address/Type]`.
- **P14-11.2 KYC & Profile:** KYC status `[Complete/Pending]` (P10, P09); employer/business vintage `[Details]` (P01-4.x).
- **P14-11.3 Income & Obligations:** NMI `[Value]`, income inclusions `[Details]`, obligations `[Value]`, FOIR `[Value%]` vs cap `[Value%]` (P04a, P01-5.x).
- **P14-11.4 Property & LTV:** Property value `[Agreement/Valuer/Lower]`, LTV `[Value%]` vs cap `[Value%]`, legal/valuation status `[Status]` (P01-6.x, P08).
- **P14-11.5 Bureau & Grade:** Score `[Value]`, Grade `[CRx]`, key factors `[Reasons]` (P05).
- **P14-11.6 Pricing & Fees:** Proposed rate `[RLLR+Spreads]`, processing fee `[Value]` (P06).
- **P14-11.7 Risks & Mitigants:** `[Risk 1]` / `[Mitigant 1]`; `[Risk 2]` / `[Mitigant 2]`.
- **P14-11.8 Deviations:** `[Clause ID]` | `[Deviation]` | `[Rationale]` | `[Approving Authority]` (P07).
- **P14-11.9 Recommendation:** `[Approve/Refer/Decline]` for `[Amount/Tenure]` with conditions `[CPs/Covenants]` and authority `[As per P07]`.

### Example 2 - MSME Working Capital CAM Skeleton (Placeholders)
- **P14-11.10 Entity & Facility:** `[Entity Name]`, `[Constitution]`, `[Vintage]`, `[Sector]`, Facility: CC/OD, Proposed Limit `[INR Amount]`, Purpose `[Working Capital Needs]`.
- **P14-11.11 Financial & Conduct Analysis:** Turnover reconciliation `[GST/ITR/Bank]`, ratios `[Current Ratio/TOL-TNW/DSCR/ICR]`, banking conduct `[Summary]` (P04b, P03).
- **P14-11.12 Assessment & Security:** Method `[Turnover/MPBF II]`, assessed limit `[Value]`, DP basis `[Stock/Debtors/Margins]`, collateral/CGTMSE `[Details]` (P03, P08).
- **P14-11.13 Grade, Pricing & Covenants:** Grade `[CRx]`, pricing `[RLLR+Spreads]`, covenants `[Stock statements/Insurance/Review]` (P05, P06, P03).
- **P14-11.14 Risks & Mitigants:** `[Risk 1]` / `[Mitigant 1]`; `[Risk 2]` / `[Mitigant 2]` (P11, P12, P13).
- **P14-11.15 Deviations:** `[Clause ID]` | `[Deviation]` | `[Rationale]` | `[Approving Authority]` (P07).
- **P14-11.16 Recommendation:** `[Approve/Refer/Decline]` for `[Limit/Review Terms]` with conditions `[CPs/Monitoring]` and authority `[As per P07]`.
