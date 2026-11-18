# P02 Personal Loan Scheme & Credit Policy

## P02-1 Purpose
**P02-1.1** This policy shall define eligibility, assessment, pricing inputs, documentation, and control requirements for unsecured Personal Loan proposals to salaried individuals.

## P02-2 Scope
**P02-2.1** This policy shall apply to new and top-up personal loan proposals under the `retail_pl` product.

**P02-2.2** This policy must be read with P04a, P05, P06, P07, P09, and P10.

## P02-3 Definitions
**P02-3.1** "Employer Category" shall mean the classification of the applicant's employer as Govt/PSU, Corp A, Corp B, or Corp C for policy thresholds (bank policy).

**P02-3.2** "Income Multiple Cap" shall mean the maximum loan amount expressed as a multiple of NMI as per this policy.

## P02-4 Eligibility
**P02-4.1** Applicants must be salaried individuals only; self-employed applicants are not eligible under this product (bank policy).

**P02-4.2** Applicant age must be at least 21 years and must not exceed 58 years at application (bank policy).

**P02-4.3** Minimum NMI thresholds by employer category shall be: Govt/PSU INR 20000, Corp A INR 25000, and Corp B/C INR 30000 (bank policy).

**P02-4.4** Bureau hygiene must meet global norms: no 30+ DPD in last 12 months and no written-off, settled, or suit-filed status.

**P02-4.5** Minimum credit score shall be 700 for Govt/PSU, Corp A, and Corp B categories, and 725 for Corp C category (bank policy), subject to P05 scoring and overrides.

| Employer Category | Minimum NMI (INR) | Minimum Score |
|---|---:|---:|
| Govt/PSU | 20000 | 700 |
| Corp A | 25000 | 700 |
| Corp B | 30000 | 700 |
| Corp C | 30000 | 725 |

Summary: Personal loan eligibility requires salaried status with category-wise minimum NMI and score thresholds.

## P02-5 Loan Amount, Tenure, and FOIR
**P02-5.1** Loan amount shall be between INR 50000 and INR 2500000 (bank policy).

**P02-5.2** Loan amount must not exceed 20 times NMI (bank policy).

**P02-5.3** Tenure shall be between 12 months and 84 months (bank policy).

**P02-5.4** Maximum FOIR shall be 50% of NMI (bank policy), computed as per P04a including bureau EMIs, detected EMIs, and credit card obligation rules.

## P02-6 Employer Categories and Negative Employer List
**P02-6.1** Employer categorization (Govt/PSU, Corp A, Corp B, Corp C) shall be maintained by the bank based on approved internal lists and periodic reviews.

**P02-6.2** Applications from employers on the negative employer list shall be declined or referred as per prevailing internal circulars; the negative list must be checked at login and prior to sanction.

**P02-6.3** Where employer category cannot be established with confidence, the proposal must be treated conservatively and may be referred for manual verification.

## P02-7 Pricing, Fees, and Prepayment
**P02-7.1** Personal loan pricing shall be RLLR plus product spread of 3.00% plus applicable risk spread per P06 (bank policy).

**P02-7.2** Processing fee shall be 1.00% of loan amount (bank policy), plus applicable taxes; no cap applies.

**P02-7.3** Prepayment and foreclosure shall be permitted subject to product terms, lock-in if any, and charges as disclosed in the sanction letter and Key Fact Statement as per the RBI Fair Practices Code.

**P02-7.4** Part-prepayment, if offered, must follow system-configured rules and shall not waive mandatory disclosures.

## P02-8 Documents and Verification
**P02-8.1** Required documents shall include KYC/OVDs, salary slips, bank statements, employer ID/proof, and bureau consent as per P09 and P10.

**P02-8.2** Income and obligation verification must follow P04a, including salary credit consistency and EMI detection rules.

## P02-9 Exceptions & Approvals
**P02-9.1** Exceptions to NMI, score, FOIR, amount multiple, or tenure may be considered only through P07 with documented rationale and maker-checker compliance.

**P02-9.2** No exception shall waive mandatory KYC/AML, bureau hygiene disallow statuses, or regulatory disclosure requirements.

## P02-10 Related Documents
- P04a Financial Analysis Manual - Retail
- P05 Credit Rating & Scorecard Methodology
- P06 Loan Pricing Policy
- P07 Delegation of Powers Matrix
- P09 Document Checklist & Verification SOP
- P10 KYC/AML Procedure

## P02-11 Version History
| Version | Effective Date | Change Summary | Approved By |
|---:|---|---|---|
| 1.0 | 2026-04-01 | Initial release for Credit Assist AI PoC corpus | Head - Retail Credit Policy |

Summary: Version 1.0 defines baseline personal loan eligibility, caps, pricing inputs, and controls.

## P02-12 Worked Example: Personal Loan Eligibility
### Example 1 - Salaried Corp A Applicant
**Inputs (illustrative):** Age 32 years, employer category Corp A, NMI INR 45000, existing EMI INR 3000, bureau score 735, requested amount INR 500000, tenure 48 months, indicative rate 12.50% p.a.

**Step 1 - Eligibility Checks:** Age 32 is within 21-58. Corp A minimum NMI is INR 25000 and applicant NMI INR 45000 meets threshold. Minimum score for Corp A is 700 and score 735 meets threshold.

**Step 2 - Amount Caps:** Product cap is INR 2500000. Income multiple cap is 20 × INR 45000 = INR 900000. Requested INR 500000 is within both caps.

**Step 3 - FOIR Capacity:** Maximum FOIR 50%. Maximum EMI = (INR 45000 × 50%) - INR 3000 = INR 22500 - INR 3000 = INR 19500.

**Step 4 - Income-Based Loan Capacity:** At 12.50% p.a. for 48 months, maximum loan supported by EMI INR 19500 = INR 733634.34.

**Step 5 - Requested EMI:** EMI for INR 500000 at 12.50% for 48 months = INR 13290.00, which is within available EMI capacity.

**Assessment:** Proposal is within age, NMI, score, amount, multiple, tenure, and FOIR norms; final sanction remains subject to P05 grade, employer negative-list check, documentation (P09), KYC/AML (P10), and P07 authority.
