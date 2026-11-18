# P04b Financial Analysis Manual - MSME

## P04b-1 Purpose
**P04b-1.1** This manual shall define financial analysis methods for MSME working capital proposals, including turnover reconciliation, ratio analysis, holding levels, assessment methods, Drawing Power, and conduct analytics.

## P04b-2 Scope
**P04b-2.1** This manual applies to `msme_wc` proposals at FA stage and must be used with P03, P05, P06, P07, P11, P12, and P13.

## P04b-3 Definitions
**P04b-3.1** "CA" means Current Assets; "CL" means Current Liabilities; "OCL" means Other Current Liabilities.

**P04b-3.2** "TNW" means Tangible Net Worth; "TOL" means Total Outside Liabilities.

**P04b-3.3** "DP" means Drawing Power computed on eligible current assets after margins and exclusions.

## P04b-4 Turnover Reconciliation and Conduct Analytics
**P04b-4.1** Turnover shall be reconciled across GST returns, ITR/financial statements, and bank credits. GST-vs-ITR variance must be within +/-10% (bank policy) or supported by documented explanation.

**P04b-4.2** Bank-credits-to-GST-turnover ratio shall generally be within 0.80 to 1.20 (bank policy). Values outside range require investigation.

**P04b-4.3** Cash deposit ratio above 30% of total credits shall be flagged (bank policy). Round-tripping and credit spike indicators per global analysis parameters must be reviewed.

**P04b-4.4** Bank statement analysis window for MSME is 12 months (bank policy). Credit summation shall compare routed credits to declared turnover and GST.

## P04b-5 Profitability, Leverage, and Liquidity Ratios
**P04b-5.1** DSCR = (PAT + Depreciation + Interest + other non-cash charges as applicable) / (Principal repayments + Interest obligations + lease rentals as applicable). Minimum benchmark 1.25 (bank policy).

**P04b-5.2** ICR = EBIT / Interest (or equivalent earnings available for interest coverage). Minimum benchmark 1.50 (bank policy).

**P04b-5.3** Current Ratio = Current Assets / Current Liabilities. Minimum benchmark 1.33 (bank policy). Quick ratio may be used as supplementary measure.

**P04b-5.4** TOL/TNW maximum benchmark 3.00 (bank policy). Debt/Equity and TNW adequacy must be assessed for leverage and capital support.

**P04b-5.5** Profitability trends (margins, PAT, cash accruals) must be reviewed for sustainability.

| Ratio / Metric | Formula (indicative) | Benchmark (bank policy) |
|---|---|---|
| Current Ratio | CA / CL | >= 1.33 |
| TOL/TNW | TOL / TNW | <= 3.00 |
| DSCR | (PAT + Depreciation + Interest) / (Principal + Interest) | >= 1.25 |
| ICR | EBIT / Interest | >= 1.50 |

Summary: MSME appraisal requires minimum liquidity, leverage, and debt-service coverage benchmarks alongside trend analysis.

## P04b-6 Holding Levels, Operating Cycle, and WC Gap
**P04b-6.1** Inventory days = (Inventory / COGS) × 365. Debtor days = (Debtors / Sales) × 365. Creditor days = (Creditors / COGS) × 365.

**P04b-6.2** Operating Cycle = Inventory days + Debtor days - Creditor days.

**P04b-6.3** Working Capital Gap may be assessed from projected holding levels and NWC build-up; assumptions must be reasonable against historical trends and industry benchmarks.

| Industry Segment | Inventory Days (typical) | Debtor Days (typical) | Creditor Days (typical) | Operating Cycle (typical) |
|---|---:|---:|---:|---:|
| Manufacturing | 60-90 | 45-75 | 30-60 | 75-120 |
| Trading | 30-60 | 30-60 | 20-45 | 40-90 |
| Services | 10-30 | 45-90 | 15-45 | 40-90 |

Summary: Holding-level benchmarks vary by segment and shall be used as reasonableness checks, not rigid caps.

## P04b-7 Assessment Methods: Turnover Method and MPBF
**P04b-7.1 Turnover Method (limits <= INR 50000000):** WC requirement = 25% of projected turnover; bank limit = 20% and promoter margin = 5% (bank policy). Projections must be supported by past performance and orders.

**P04b-7.2 MPBF Method II (limits > INR 50000000):** MPBF = 75% of (CA - OCL) (bank policy), subject to permissible inventory/receivable levels and DP.

**P04b-7.3** Projections reasonableness tests shall include growth realism, margin consistency, working capital intensity, and reconciliation to GST/bank conduct.

## P04b-8 Drawing Power, Utilization, and Monitoring
**P04b-8.1** DP shall be calculated on eligible paid-up stock (after 25% margin) and eligible debtors up to 90 days ageing (after 30% margin), less unpaid creditors/other deductions as applicable (bank policy).

**P04b-8.2** Utilization and peak utilization shall be monitored against expected range of 40% to 90% (bank policy); persistent low utilization or frequent excess drawings require review.

**P04b-8.3** Credit summation and routing analysis must support assessed turnover and limit utilization behavior.

## P04b-9 Exceptions & Approvals
**P04b-9.1** Exceptions to ratio benchmarks, holding levels, or assessment assumptions may be approved only under P07 with mitigants (collateral, CGTMSE cover, covenants).

**P04b-9.2** All computations used for decisioning must be system/Python-derived and traceable; no mental arithmetic or LLM-computed numbers are permitted (P15).

## P04b-10 Related Documents
- P03 MSME Working Capital Policy
- P05 Credit Rating & Scorecard Methodology
- P06 Loan Pricing Policy
- P07 Delegation of Powers Matrix
- P11 Fraud & Red-Flag Handbook
- P12 Stressed Assets & Early Warning SOP
- P13 Sector & Industry Guidelines
- P15 AI Governance & Model Risk Policy

## P04b-11 Version History
| Version | Effective Date | Change Summary | Approved By |
|---:|---|---|---|
| 1.0 | 2026-04-01 | Initial release for Credit Assist AI PoC corpus | Head - MSME Credit Analytics |

Summary: Version 1.0 provides standardized MSME financial analysis, ratio, and assessment guidance.

## P04b-12 Worked Examples
### Example 1 - Turnover Method
**Inputs:** Projected turnover INR 20000000.
**Computation:** WC requirement (25%) = INR 5000000. Bank limit (20%) = INR 4000000. Promoter margin (5%) = INR 1000000.

### Example 2 - MPBF Method II
**Inputs:** Current Assets INR 90000000; Other Current Liabilities INR 10000000.
**Computation:** Eligible current assets finance = 75% of INR 90000000 = INR 67500000. MPBF = INR 67500000 - INR 10000000 = INR 57500000.

### Example 3 - Key Ratios and Holding Levels
**Inputs:** Net profit INR 1500000; depreciation INR 300000; interest INR 400000; installments INR 1000000; current assets INR 8000000; current liabilities INR 5000000; TOL INR 12000000; TNW INR 5000000; inventory INR 3000000; debtors INR 2500000; creditors INR 1500000; sales INR 20000000; COGS INR 14000000.
**Computation:** DSCR = (INR 1500000 + INR 300000 + INR 400000) / (INR 1000000 + INR 400000) = 1.5714. ICR = (INR 1500000 + INR 400000) / INR 400000 = 4.75. Current ratio = INR 8000000 / INR 5000000 = 1.60. TOL/TNW = INR 12000000 / INR 5000000 = 2.40. Inventory days = (INR 3000000 / INR 14000000) × 365 = 78.21 days. Debtor days = (INR 2500000 / INR 20000000) × 365 = 45.62 days. Creditor days = (INR 1500000 / INR 14000000) × 365 = 39.11 days. Operating cycle = 78.21 + 45.62 - 39.11 = 84.73 days.

### Example 4 - DSCR (Obligation-focused)
**Inputs:** PAT INR 1200000; depreciation INR 300000; interest INR 500000; principal repayment INR 800000; interest obligation INR 500000.
**Computation:** DSCR = (INR 1200000 + INR 300000 + INR 500000) / (INR 800000 + INR 500000) = INR 2000000 / INR 1300000 = 1.5385.

### Example 5 - Turnover Reconciliation and Projection Reasonableness (Illustrative)
**Scenario:** GST turnover and ITR turnover are compared and variance is within +/-10%; bank-credits-to-GST-turnover ratio is 1.05 (within 0.80-1.20); cash deposit ratio is 18% (below 30% flag). Projected turnover growth is supported by historical trend and order pipeline, and resulting working capital requirement is consistent with segment holding levels and operating cycle assumptions.
