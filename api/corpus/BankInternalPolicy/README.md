# Swadeshi Bank Credit Assist AI - RAG Corpus (PoC)

This directory contains the Phase 1-3 internal policy corpus for "Credit Assist AI", a PoC credit-appraisal copilot for Swadeshi Bank (illustrative). Products covered: Home Loan, Personal Loan, and MSME Working Capital (CC/OD).

## Index

| doc_id | title | product | stage | clause count |
|---|---|---|---|---:|
| P01 | Home Loan Scheme & Credit Policy | retail_home | POL | 47 |
| P02 | Personal Loan Scheme & Credit Policy | retail_pl | POL | 37 |
| P03 | MSME Working Capital Policy | msme_wc | POL | 44 |
| P04a | Financial Analysis Manual - Retail | all | FA | 21 |
| P04b | Financial Analysis Manual - MSME | msme_wc | FA | 35 |
| P05 | Credit Rating & Scorecard Methodology | all | RISK | 29 |
| P06 | Loan Pricing Policy | all | POL | 28 |
| P07 | Delegation of Powers Matrix | all | POL | 31 |
| P08 | Collateral & Valuation Policy | all | POL | 32 |
| P09 | Document Checklist & Verification SOP | all | POL | 26 |
| P10 | KYC/AML Procedure | all | POL | 33 |
| P11 | Fraud & Red-Flag Handbook | all | RISK | 28 |
| P12 | Stressed Assets & Early Warning SOP | all | RISK | 28 |
| P13 | Sector & Industry Guidelines | all | RISK | 25 |
| P14 | CAM Guidelines & Templates | all | CAM | 23 |
| P15 | AI Governance & Model Risk Policy | all | POL | 33 |
| P16 | Customer FAQs & Product Brochures | all | QNA | 16 |

## Key Artifacts
- Parameter file: Single source of truth for numeric policy parameters used across documents.
- `validate.py`: Corpus validation checks (clause IDs, tables, related documents, parameter/number traceability).
- `rules.json`: Machine-readable thresholds derived from the parameter set with `source_clause` references and severity.
- `ASSUMPTIONS.md`: Assumptions and interpretation notes logged during autonomous generation.

## Notes
- Regulations are cited by name; values stated as "bank policy" are illustrative internal thresholds for this PoC.
- All worked-example arithmetic was computed using Python scripts and pasted into example sections.
- Clause IDs are defined in headings/bold clause markers and are intended to be citable (cross-references to other documents may appear in text).
