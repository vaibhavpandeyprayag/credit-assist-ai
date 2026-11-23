# CHANGES

This log records content removed from the source corpus and values changed during the rewrite. Source files were not edited. It is written in Phase 5 after full validation of the Markdown corpus.

## Removed optional and non-mandatory wording

Instruction 5.3 bans hedging wording, and instruction 5.1 makes every listed document mandatory. The following source wording was removed or replaced with a deterministic requirement.

| Source | Source wording removed | Rewritten treatment |
|---|---|---|
| P09-4.1 | "The following checklists are indicative minimums; additional documents may be required based on profile, property, or risk." | Deleted. Section 3 of P09 states that every document in a row is mandatory for the named category. |
| P09-4.1 table | "Key Documents (indicative)" heading and "6 or 12 months bank statements as applicable" | Replaced by one row per document with an explicit category and an explicit 6 month or 12 month recency. |
| P09-5.1 | "Salary slips should generally be latest available (typically within 3 months)" | Replaced by a mandatory 3 month recency marked "(bank policy)" in P09-2 and P09-7.2. |
| P09-5 row | "Recent (preferably within 3 months)" | Replaced by "Within 3 months of application date (bank policy)" for PL-DOC-04 and HL-DOC-04. |
| P09-5 row | "6 or 12 months as applicable" | Split into "6 months for Salaried; 12 months for self-employed categories" and "6 months". |
| P09-6.1 | "GST/ITR (where applicable)" | Replaced by named fields in the cross-verification tables of P09 section 6. |
| P05-4.2 | "CR1-CR3 are generally eligible for approve (subject to policy/product checks)" | Replaced by grade decision rules HL-ELG-15, PL-ELG-10 and MS-ELG-17 against the credit grade slab. |
| P05-4.1 | "indicative PD bands" | Kept as "PD band" in the grade slab; the hedge was removed. |
| P05-5 | "Illustrative weight allocation" and the scorecard weight sets 30/25/20/15/10, 35/30/20/15 and 25/30/25/20 | Removed. These are model-governance parameters with no owning section in the required structures; they remain in the untouched source. No product policy asks the assistant to compute a score. |
| P05-6.1 | "(as applicable)" | Replaced by separate hygiene rules HL-ELG-12/13, PL-ELG-08/09. |
| P05-7.2 | "CGTMSE cover where applicable" | Replaced by the conditional waiver in P03-7.7 using `cgtmse_cover` = Yes. |
| P06-5.2 | "Other charges ... may apply as per product terms" | Replaced by mandatory disclosure clauses P01-6.5, P02-6.5 and P03-6.5. |
| P02-6.2 | "declined or referred as per prevailing internal circulars" | Replaced by PL-ELG-04 with outcome Fail and a login and pre-sanction recheck in P02-7.3. |
| P02-6.3 | "must be treated conservatively and may be referred for manual verification" | Replaced by PL-ELG-05 with outcome Refer and waivable Yes — P07. |
| P02-7.3 | "subject to product terms, lock-in if any, and charges as disclosed" | Replaced by mandatory disclosure in P02-6.5. |
| P02-7.4 | "Part-prepayment, if offered, must follow system-configured rules" | Replaced by P02-6.6, which applies when part-prepayment is offered. |
| P01-6.1 | "approved building plan where applicable" | Replaced by HL-ELG-20, which applies to `property_type` = Under construction. |
| P01-8.2 | "ITRs and financials as applicable per P04a and P09" | Replaced by category-specific document rows in P09 section 3. |
| P03-4.1 | "and other MSME entities as per Udyam registration and bank norms" | Removed; only the three permitted category names are retained. |
| P03-5.4 | "shall generally be within 0.80 to 1.20" | Replaced by MS-ELG-12 with explicit lower and upper threshold keys. |
| P03-5.5 | "shall generally be within 40% to 90%" | Replaced by MS-ELG-14 with explicit lower and upper threshold keys. |
| P03-7.3 | "creditor/set-off adjustments as applicable" | Replaced by `other_deductions_inr` in P03-7.3 and the `drawing_power_inr` metric in P04b. |
| P03-7.4 | "Primary security shall typically include hypothecation" | Replaced by mandatory P03-7.5. |
| P03-7.5 | "which may be waived under CGTMSE cover where applicable and approved" | Replaced by conditional mandatory P03-7.7. |
| P08-4.2 | "Indicative haircuts/margins ... and may be tightened" | Not restated in a product policy. P03 states mandatory 25 percent and 30 percent margins. |
| P13-5.1 | "Sensitive sectors may include, illustratively, real estate ... gems and jewellery ..." | No sector names added. Replaced by the `ms_sector_status` application detail and MS-ELG-15/16. |
| P12-4.4 | "or as otherwise classified per applicable asset classification and provisioning norms" and the placeholder "[verify against latest RBI Directions]" | Replaced by the bank-policy overdue threshold of more than 90 days in the shared SMA/NPA table in P01-7.8. |
| P04b-4.2 | "other non-cash charges as applicable" and "lease rentals as applicable" | Replaced by the named inputs `non_cash_charges_inr` and `lease_rentals_inr` in the `dscr` metric. |
| P04b table | "Formula (indicative)" heading | Replaced by "formula". |
| P11-5.3 | "AML/fraud reporting as applicable" | Replaced by P04a-5.4.3 and P04b-5.4.3, which require escalation of Medium and High severity under P07. |
| All rewritten documents | "Summary:" paragraphs and "Inputs (illustrative)" labels | Removed as meta text. Examples show inputs and results only. |

## Changed values

| Item | Source value | Rewritten value | Reason |
|---|---|---|---|
| Personal Loan worked-example interest rate | 12.50 percent per annum labelled "indicative" in P02-12 | 12.00 percent per annum | Score 735 maps to CR3; P02-7.1 and P06 give 8.50 + 3.00 + 0.50 = 12.00. The 12.50 value matches no grade under the pricing rule. |
| Home Loan worked-example rate presentation | One "indicative rate" of 8.50 percent used for affordability and pricing | 8.50 percent `base_rate_pct` for affordability in P01-9.1 and 8.75 percent final rate in P01-9.2 | Separates the base rate used in the reverse-EMI calculation from the priced rate 8.50 + 0.00 + 0.25 shown in P06-11. |
| Personal Loan negative-list outcome | Declined or referred under internal circulars | Fail under PL-ELG-04 | Instruction 7.4 requires "if not met" to be exactly Fail or Refer. |
| Salary slip recency | "preferably within 3 months" | Mandatory 3 months, marked "(bank policy)" | Instruction 5.1 makes every listed document mandatory. |
| Bureau hygiene decision | "declined or mandatorily referred (as applicable)" | Separate Fail rules for 30+ DPD and disallowed status | Instruction 7.4 requires a single outcome per rule. |
| LTV and NPA regulatory placeholders | "[verify against latest RBI Directions]" | Bank-policy LTV slabs in P01-4.2 and more than 90 days overdue in P01-7.8 | No placeholder text is permitted in the rewritten corpus; both are listed under "Regulatory values to confirm". |

## Added numbers (bank policy)

| Item | Value | Where written |
|---|---|---|
| Maximum file size | 10 MB per file | P09-2.2 and P09-7.5 |
| Salary slip recency | 3 months from the application date | P09-3.1, P09-3.2, P09-7.2 |
| Personal Loan product spread | 3.00 percent | P02-6.2 |
| Home Loan product spread | 0.00 percent | P01-6.2 |
| MSME Working Capital product spread | 1.00 percent | P03-6.2 |
| Home Loan base-rate placeholder | 8.50 percent | P01-6.1 |

All product spreads, fees, slabs and thresholds other than the four items above were carried from the source files and parameter set without change.

## Document consolidation and cross-references

- **P10:** the KYC and AML procedure is consolidated into P09 sections 2, 5 and 7. Rewritten documents cross-reference P09 instead of P10. References to P10 in the untouched analysis sources resolve to the unchanged source ID and were retained there.
- **P05, P06, P07, P08, P12, P13:** their eligibility inputs, pricing inputs, authority levels, security process, monitoring buckets and sector guardrails are owned by the three product policies or the analysis manuals. P01 is added to the related-documents lists of P02 and P03 because the rewritten policies reference shared keys and tables defined in P01.
- **Category alternatives:** salary slips and employment proof are assigned to Salaried applicants; ITR and financial statements are assigned to the self-employed categories, as required by instruction 4.2. No document was added.
- **Post-sanction items:** legal opinion, independent valuation execution, charge creation and CERSAI filing, insurance, stock audit, renewal, stock-statement covenants and compliance certificates are excluded from the application-stage document list and placed in the product policies' Post-Sanction Requirements.

## Possible missing documents

Documents expected in Indian public-sector bank practice but not named in the current files were not added. They are listed in ASSUMPTIONS.md under "Possible missing documents".
