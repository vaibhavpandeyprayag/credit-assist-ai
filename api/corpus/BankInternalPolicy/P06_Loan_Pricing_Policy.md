# P06 Loan Pricing Policy

## P06-1 Purpose
**P06-1.1** This policy shall define the pricing framework for retail and MSME credit products, including RLLR linkage, spread build-up, fees, concessions, and reset rules.

## P06-2 Scope
**P06-2.1** This policy applies to `retail_home`, `retail_pl`, and `msme_wc` products and must be read with P01, P02, P03, P05, and P07.

## P06-3 Definitions
**P06-3.1** "RLLR" shall mean the external benchmark-linked lending rate placeholder of 8.50% per annum used in this corpus (bank policy placeholder; as per the EBLR/RLLR-linked pricing framework).

**P06-3.2** "Product Spread" means the product-level margin over RLLR (bank policy).

**P06-3.3** "Risk Spread" means the borrower/risk-grade margin over RLLR as per P05 grade (bank policy).

**P06-3.4** "Final Rate" means RLLR + product spread + risk spread.

## P06-4 RLLR and Spread Build-up
**P06-4.1** All eligible floating-rate loans shall be priced with reference to RLLR in accordance with applicable external benchmark-linked lending practices.

**P06-4.2** Risk spreads over RLLR by grade shall be: CR1 0.00%, CR2 0.25%, CR3 0.50%, CR4 1.00%, CR5 1.75%, CR6 2.50% (bank policy). Grades below CR6 are not eligible for standard pricing approval.

**P06-4.3** Product spreads shall be: home loan 0.00%, personal loan 3.00%, MSME working capital 1.00% (bank policy).

| Grade | Risk Spread over RLLR (%) |
|---|---:|
| CR1 | 0.00 |
| CR2 | 0.25 |
| CR3 | 0.50 |
| CR4 | 1.00 |
| CR5 | 1.75 |
| CR6 | 2.50 |

Summary: Risk spread increases progressively from CR1 to CR6 as borrower risk grade weakens.

## P06-5 Fee Schedule
**P06-5.1** Processing fees (bank policy): Home loan 0.35% of loan amount with cap INR 15000; Personal loan 1.00% of loan amount; MSME working capital 0.50% of limit/amount with cap INR 100000. Applicable taxes and statutory charges shall be levied additionally.

**P06-5.2** Other charges (documentation, valuation, legal, CERSAI, inspection, renewal, penal charges) may apply as per product terms and schedule of charges and must be disclosed as per the RBI Fair Practices Code and Key Fact Statement requirements.

| Product | Processing Fee (%) | Cap (INR) |
|---|---:|---:|
| Home Loan | 0.35 | 15000 |
| Personal Loan | 1.00 | Not specified |
| MSME Working Capital | 0.50 | 100000 |

Summary: Processing fees vary by product with caps applicable to home loan and MSME working capital.

## P06-6 Concessions and Approvals
**P06-6.1** Pricing or fee concessions may be considered only for eligible cases with documented justification (relationship value, collateral strength, strategic segment) and must be approved per P07.

**P06-6.2** Concessions must not breach minimum pricing guardrails or regulatory disclosure requirements.

## P06-7 Reset Rules
**P06-7.1** RLLR-linked rates shall reset as per benchmark reset periodicity and account terms communicated in sanction/KFS, in line with external benchmark-linked lending norms.

**P06-7.2** Spread changes, if any, shall follow contracted terms and internal approval governance; borrowers must be notified as required.

**P06-7.3** Arrears, restructuring, or risk migration may trigger repricing or penal provisions as per policy and applicable directions.

## P06-8 Exceptions & Approvals
**P06-8.1** Any deviation from standard spread, fee, or reset terms must be approved under P07 and recorded with effective dates and rationale.

## P06-9 Related Documents
- P01 Home Loan Scheme & Credit Policy
- P02 Personal Loan Scheme & Credit Policy
- P03 MSME Working Capital Policy
- P05 Credit Rating & Scorecard Methodology
- P07 Delegation of Powers Matrix

## P06-10 Version History
| Version | Effective Date | Change Summary | Approved By |
|---:|---|---|---|
| 1.0 | 2026-04-01 | Initial release for Credit Assist AI PoC corpus | Head - Asset & Liability Pricing |

Summary: Version 1.0 defines benchmark linkage, spread build-up, fees, concessions, and reset governance.

## P06-11 Worked Examples: Pricing Build-up
### Example 1 - Home Loan (CR2)
**Inputs:** RLLR 8.50%, product spread 0.00% (home loan), risk spread 0.25% (CR2).
**Computation:** Final rate = 8.50% + 0.00% + 0.25% = 8.75% p.a.

### Example 2 - Personal Loan (CR3, Corp A)
**Inputs:** RLLR 8.50%, product spread 3.00% (personal loan), risk spread 0.50% (CR3).
**Computation:** Final rate = 8.50% + 3.00% + 0.50% = 12.00% p.a.

### Example 3 - MSME Working Capital (CR1)
**Inputs:** RLLR 8.50%, product spread 1.00% (MSME WC), risk spread 0.00% (CR1).
**Computation:** Final rate = 8.50% + 1.00% + 0.00% = 9.50% p.a.
