# P05 Credit Rating & Scorecard Methodology

## P05-1 Purpose
**P05-1.1** This policy shall define the credit scoring framework, score-to-grade mapping, probability-of-default (PD) bands, knock-out and override rules, and reason-code guidance for retail and MSME proposals.

## P05-2 Scope
**P05-2.1** This policy applies to all proposals under `retail_home`, `retail_pl`, and `msme_wc` products and must be used with P01, P02, P03, P04a, P04b, P06, and P07.

## P05-3 Definitions
**P05-3.1** "Bureau Score" means the credit bureau score on a scale of 300 to 900, as available.

**P05-3.2** "Credit Grade" means the internal grade CR1 to CR8 derived from score bands (bank policy).

**P05-3.3** "Knock-out Rule" means a condition that mandates decline or mandatory refer irrespective of score.

## P05-4 Score Range and Grade Mapping
**P05-4.1** The bureau score range considered is 300 to 900. Internal grades and indicative PD bands shall be assigned as per the table below (bank policy).

**P05-4.2** Decision guidance: CR1-CR3 are generally eligible for approve (subject to policy/product checks), CR4-CR6 are refer grades (CR6 specifically refer), and CR7-CR8 are decline grades.

| Grade | Score Band | Indicative PD Band | Decision Guidance |
|---|---:|---|---|
| CR1 | 800-900 | Low | Approve (subject to norms) |
| CR2 | 750-799 | Low-Moderate | Approve (subject to norms) |
| CR3 | 700-749 | Moderate | Approve (subject to norms) |
| CR4 | 650-699 | Moderate-High | Refer |
| CR5 | 600-649 | High | Refer |
| CR6 | 550-599 | Very High | Refer |
| CR7 | 500-549 | Elevated | Decline |
| CR8 | 300-499 | Highest | Decline |

Summary: Grades CR1-CR3 indicate approve-eligible risk bands, CR4-CR6 require referral, and CR7-CR8 indicate decline.

## P05-5 Product-wise Scorecard Variables and Weights
**P05-5.1 Retail Home Loan:** Key variables may include bureau score/history, FOIR, LTV, income stability, employment/business vintage, banking conduct, and property quality. Illustrative weight allocation: bureau and repayment history 30%, affordability (FOIR/income) 25%, collateral/LTV 20%, profile stability 15%, conduct and other factors 10% (bank policy).

**P05-5.2 Personal Loan:** Key variables may include bureau score/history, FOIR, employer category, income level/stability, existing leverage, and banking conduct. Illustrative weights: bureau and repayment history 35%, affordability and leverage 30%, employer/income stability 20%, conduct and other factors 15% (bank policy).

**P05-5.3 MSME Working Capital:** Key variables may include promoter/entity bureau behavior, financial ratios (DSCR, ICR, current ratio, TOL/TNW), turnover quality and reconciliation, banking conduct/utilization, collateral/CGTMSE cover, and industry risk. Illustrative weights: repayment/bureau and conduct 25%, financial strength ratios 30%, turnover and banking quality 25%, security and mitigants 20% (bank policy).

| Product | Key Variable Groups | Illustrative Weight (%) |
|---|---|---:|
| Retail Home | Bureau/history; affordability (FOIR/income); collateral/LTV; profile stability; conduct | 30, 25, 20, 15, 10 |
| Retail Personal | Bureau/history; affordability/leverage; employer/income stability; conduct | 35, 30, 20, 15 |
| MSME WC | Repayment/conduct; financial ratios; turnover/banking quality; security/mitigants | 25, 30, 25, 20 |

Summary: Scorecards combine bureau behavior, affordability/financial strength, stability, conduct, and security with product-specific weights.

## P05-6 Knock-out Rules
**P05-6.1** Proposals must be declined or mandatorily referred (as applicable) where global bureau hygiene fails: 30+ DPD in last 12 months or written-off/settled/suit-filed status.

**P05-6.2** Product-specific hard minimums apply (e.g., personal loan minimum score thresholds, MSME promoter score and ratio thresholds) as per P01, P02, and P03.

**P05-6.3** KYC/AML non-compliance, adverse screening outcomes without clearance, or proven fraud indicators shall trigger rejection or hold as per P10 and P11.

## P05-7 Override Rules
**P05-7.1** Score/grade-based outcomes may be overridden only within P07 authority with documented rationale, mitigants, and maker-checker approval.

**P05-7.2** Positive overrides (approve despite refer-grade) must cite compensating factors such as strong collateral, low leverage, stable income, or CGTMSE cover where applicable.

**P05-7.3** Negative overrides (decline despite approve-grade) must cite adverse conduct, verification concerns, sector risk, or fraud red flags.

**P05-7.4** Prohibited features (gender, religion, caste, etc.) must not be used in scoring or overrides (P15).

## P05-8 Reason-Code Wording Guide
**P05-8.1** Reason codes must be plain-language, factual, and tied to verifiable factors. Avoid opaque jargon and avoid implying use of prohibited attributes.

**P05-8.2** Examples of reason text: "Bureau score is below the minimum required for this product." "Existing monthly obligations are high compared to verified income." "Property loan-to-value is within policy limit but close to the maximum." "Recent repayment delays were observed in credit bureau records." "Business cash flows show irregular credits requiring clarification." "Collateral coverage is adequate and supports the requested limit."

## P05-9 Exceptions & Approvals
**P05-9.1** Any override, deviation, or manual grade adjustment shall follow P07 and be recorded with reason codes and supporting evidence.

**P05-9.2** Model/scorecard changes and governance controls are governed by P15.

## P05-10 Related Documents
- P01 Home Loan Scheme & Credit Policy
- P02 Personal Loan Scheme & Credit Policy
- P03 MSME Working Capital Policy
- P04a Financial Analysis Manual - Retail
- P04b Financial Analysis Manual - MSME
- P06 Loan Pricing Policy
- P07 Delegation of Powers Matrix
- P10 KYC/AML Procedure
- P11 Fraud & Red-Flag Handbook
- P15 AI Governance & Model Risk Policy

## P05-11 Version History
| Version | Effective Date | Change Summary | Approved By |
|---:|---|---|---|
| 1.0 | 2026-04-01 | Initial release for Credit Assist AI PoC corpus | Chief Risk Officer (Designate) |

Summary: Version 1.0 establishes score bands, grade mapping, scorecard structure, and override governance.
