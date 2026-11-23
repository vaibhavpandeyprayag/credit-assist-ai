# P04b Financial Analysis Manual - MSME

## 1 Purpose and Scope

For the MSME Working Capital (CC/OD) product this section applies to Proprietorship, Partnership or LLP and Private limited company applicants. This manual defines computed metrics, income and obligation rules, bank statement rules and assessment methods used at the financial analysis stage. It shall be read with P03, P05, P06, P07, P09, P10, P11, P12, P13 and P15.

**P04b-1.1** The Bank shall compute every metric in this manual with deterministic system logic and shall record the inputs and results in the case file.

**P04b-1.2** A number computed by a language model shall not be used for a credit decision.

## 2 Computed Metrics

For the MSME Working Capital (CC/OD) product this section applies to Proprietorship, Partnership or LLP and Private limited company applicants. Each metric key below is defined once in the corpus and shall be referenced by key in P03 and P09. Transaction-pattern metrics named in P04b-5.3 are defined in P04a.

| metric key | formula | input field keys | unit and rounding |
|---|---|---|---|
| `gst_itr_variance_pct` | `abs(gst_turnover_inr - itr_turnover_inr) / itr_turnover_inr × 100` | `gst_turnover_inr`, `itr_turnover_inr` | percent, 2 decimals |
| `bank_credits_to_gst_ratio` | `bank_credits_inr / gst_turnover_inr` | `bank_credits_inr`, `gst_turnover_inr` | times, 2 decimals |
| `cash_deposit_ratio_pct` | `cash_deposits_inr / total_credits_inr × 100` | `cash_deposits_inr`, `total_credits_inr` | percent, 2 decimals |
| `dscr` | `(pat_inr + depreciation_inr + interest_inr + non_cash_charges_inr) / (principal_repayment_inr + interest_obligation_inr + lease_rentals_inr)` | `pat_inr`, `depreciation_inr`, `interest_inr`, `non_cash_charges_inr`, `principal_repayment_inr`, `interest_obligation_inr`, `lease_rentals_inr` | times, 2 decimals |
| `icr` | `ebit_inr / interest_obligation_inr` | `ebit_inr`, `interest_obligation_inr` | times, 2 decimals |
| `current_ratio` | `current_assets_inr / current_liabilities_inr` | `current_assets_inr`, `current_liabilities_inr` | times, 2 decimals |
| `quick_ratio` | `(current_assets_inr - inventory_inr) / current_liabilities_inr` | `current_assets_inr`, `inventory_inr`, `current_liabilities_inr` | times, 2 decimals |
| `tol_tnw` | `total_outside_liabilities_inr / tangible_net_worth_inr` | `total_outside_liabilities_inr`, `tangible_net_worth_inr` | times, 2 decimals |
| `debt_equity` | `total_debt_inr / tangible_net_worth_inr` | `total_debt_inr`, `tangible_net_worth_inr` | times, 2 decimals |
| `inventory_days` | `inventory_inr / cogs_inr × 365` | `inventory_inr`, `cogs_inr` | days, 2 decimals |
| `debtor_days` | `debtors_inr / sales_inr × 365` | `debtors_inr`, `sales_inr` | days, 2 decimals |
| `creditor_days` | `creditors_inr / cogs_inr × 365` | `creditors_inr`, `cogs_inr` | days, 2 decimals |
| `operating_cycle` | `inventory_days + debtor_days - creditor_days` | `inventory_days`, `debtor_days`, `creditor_days` | days, 2 decimals |
| `working_capital_gap_inr` | `current_assets_inr - current_liabilities_inr` | `current_assets_inr`, `current_liabilities_inr` | INR, 2 decimals |
| `turnover_method_wc_requirement_inr` | `projected_turnover_inr × 25 / 100` | `projected_turnover_inr` | INR, 2 decimals |
| `turnover_method_bank_limit_inr` | `projected_turnover_inr × 20 / 100` | `projected_turnover_inr` | INR, 2 decimals |
| `turnover_method_promoter_margin_inr` | `projected_turnover_inr × 5 / 100` | `projected_turnover_inr` | INR, 2 decimals |
| `mpbf_method_i_inr` | `75 / 100 × (current_assets_inr - other_current_liabilities_inr)` | `current_assets_inr`, `other_current_liabilities_inr` | INR, 2 decimals |
| `mpbf_method_ii_inr` | `(75 / 100 × current_assets_inr) - other_current_liabilities_inr` | `current_assets_inr`, `other_current_liabilities_inr` | INR, 2 decimals |
| `drawing_power_inr` | `eligible_stock_inr × 75 / 100 + eligible_debtors_inr × 70 / 100 - other_deductions_inr` | `eligible_stock_inr`, `eligible_debtors_inr`, `other_deductions_inr` | INR, 2 decimals |
| `utilization_pct` | `average_utilized_limit_inr / sanctioned_limit_inr × 100` | `average_utilized_limit_inr`, `sanctioned_limit_inr` | percent, 2 decimals |
| `peak_utilization_pct` | `peak_utilized_limit_inr / sanctioned_limit_inr × 100` | `peak_utilized_limit_inr`, `sanctioned_limit_inr` | percent, 2 decimals |
| `inward_cheque_bounce_count_6m` | `count(inward_cheque_bounce_event)` over 6 months | `inward_cheque_bounce_event` | count, integer |

## 3 Income Computation

For the MSME Working Capital (CC/OD) product this section applies to Proprietorship, Partnership or LLP and Private limited company applicants. Profit and cash accruals shall be derived from the financial statements and shall support the metrics in section 2.

### 3.1 Profit and cash accruals

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

**P04b-3.1.1** The Bank shall use `pat_inr` as the starting profit figure for `dscr`.

**P04b-3.1.2** The Bank shall add `depreciation_inr`, `interest_inr` and `non_cash_charges_inr` to `pat_inr` when computing cash accruals.

### 3.2 Profitability trend review

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

**P04b-3.2.1** The Bank shall review margin trends, `pat_inr` trends and cash accrual trends for sustainability.

**P04b-3.2.2** The Bank shall test `turnover_method_wc_requirement_inr` against historical working capital intensity.

## 4 Obligation Computation

For the MSME Working Capital (CC/OD) product this section applies to Proprietorship, Partnership or LLP and Private limited company applicants. Debt-service and leverage obligations shall be computed with the formulas in section 2 before any limit is assessed.

### 4.1 Debt service and interest cover

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

**P04b-4.1.1** The Bank shall compute `dscr` with principal repayment, interest obligation and lease rentals in the denominator.

**P04b-4.1.2** The Bank shall treat `dscr >= 1.25` as the benchmark for this product.

**P04b-4.1.3** The Bank shall treat `icr >= 1.50` as the benchmark for this product.

### 4.2 Liquidity and leverage

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

**P04b-4.2.1** The Bank shall treat `current_ratio >= 1.33` as the benchmark for this product.

**P04b-4.2.2** The Bank shall treat `tol_tnw <= 3.00` as the benchmark for this product.

**P04b-4.2.3** The Bank shall compute `quick_ratio` and `debt_equity` as supplementary leverage measures.

## 5 Bank Statement Analysis

For the MSME Working Capital (CC/OD) product this section applies to Proprietorship, Partnership or LLP and Private limited company applicants. Statement analysis shall use a 12 month window and shall reconcile turnover across the sources named in P09.

### 5.1 Turnover reconciliation and conduct

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

**P04b-5.1.1** The Bank shall treat `gst_itr_variance_pct <= 10.00 %` as a reconciled turnover variance.

**P04b-5.1.2** The Bank shall treat `0.80 times <= bank_credits_to_gst_ratio <= 1.20 times` as a reconciled banking ratio.

**P04b-5.1.3** The Bank shall flag `cash_deposit_ratio_pct > 30.00 %` for review.

**P04b-5.1.4** The Bank shall treat `inward_cheque_bounce_count_6m <= 2` as an acceptable conduct level.

### 5.2 Credit summation and statement window

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

**P04b-5.2.1** The Bank shall use a 12 month statement window for this product.

**P04b-5.2.2** The Bank shall compare routed credits with `gst_turnover_inr` and `itr_turnover_inr`.

**P04b-5.2.3** The Bank shall exclude own-account transfers, loan proceeds and reversed entries from routed credits.

### 5.3 Transaction-pattern indicators

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

**P04b-5.3.1** The Bank shall flag a matched in-and-out pair where `round_trip_amount_variance_pct <= 2.00 %` and `round_trip_gap_days <= 3 days`.

**P04b-5.3.2** The Bank shall flag a credit spike where `credit_spike_multiple > 2.00 times`.

**P04b-5.3.3** The Bank shall identify period-end spikes and deposits reversed after the statement cut-off as window dressing under P11.

### 5.4 Fraud indicators and severity

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

**P04b-5.4.1** The Bank shall classify circular trading, tampered documents, window dressing and income inflation as red flags under P11.

**P04b-5.4.2** The Bank shall assign Low severity to an isolated mismatch supported by evidence, Medium severity to repeated anomalies, and High severity to confirmed tampering or identity fraud indicators.

**P04b-5.4.3** The Bank shall record every red flag with evidence and disposition and shall escalate Medium and High severity cases under P07.

## 6 Assessment Method

For the MSME Working Capital (CC/OD) product this section applies to Proprietorship, Partnership or LLP and Private limited company applicants. The Bank shall select the assessment method by the sanctioned limit and shall compute drawing power before recommending a limit under P03.

### 6.1 Holding levels and operating cycle

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

**P04b-6.1.1** The Bank shall compute `inventory_days`, `debtor_days` and `creditor_days` with a 365 day year.

**P04b-6.1.2** The Bank shall compute `operating_cycle` from those three metrics and shall compare it with the segment reference table below.

| Industry Segment | Inventory Days (reference) | Debtor Days (reference) | Creditor Days (reference) | Operating Cycle (reference) |
|---|---:|---:|---:|---:|
| Manufacturing | 60-90 | 45-75 | 30-60 | 75-120 |
| Trading | 30-60 | 30-60 | 20-45 | 40-90 |
| Services | 10-30 | 45-90 | 15-45 | 40-90 |

### 6.2 Turnover Method

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

**P04b-6.2.1** The Bank shall apply the Turnover Method where the sanctioned limit is at most `INR 5,00,00,000 (5 crore)`.

**P04b-6.2.2** The Bank shall compute `turnover_method_wc_requirement_inr` at 25 percent of `projected_turnover_inr`.

**P04b-6.2.3** The Bank shall compute `turnover_method_bank_limit_inr` at 20 percent and `turnover_method_promoter_margin_inr` at 5 percent of `projected_turnover_inr`.

### 6.3 MPBF Method II

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

**P04b-6.3.1** The Bank shall apply MPBF Method II where the sanctioned limit exceeds `INR 5,00,00,000 (5 crore)`.

**P04b-6.3.2** The Bank shall compute `mpbf_method_ii_inr` as `(75 / 100 × current_assets_inr) - other_current_liabilities_inr`.

**P04b-6.3.3** The Bank shall keep `mpbf_method_i_inr`, defined as `75 / 100 × (current_assets_inr - other_current_liabilities_inr)`, as a separate calculation and shall not substitute it for MPBF Method II.

### 6.4 Drawing power and utilization

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

**P04b-6.4.1** The Bank shall compute `drawing_power_inr` after a 25 percent margin on stock and a 30 percent margin on debtors within 90 days of ageing.

**P04b-6.4.2** The Bank shall treat `40.00 % <= utilization_pct <= 90.00 %` as the expected utilization band.

**P04b-6.4.3** The Bank shall review `peak_utilization_pct` alongside `utilization_pct`.

### 6.5 Projection reasonableness and control

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

**P04b-6.5.1** The Bank shall test growth realism, margin consistency, working capital intensity and reconciliation to `bank_credits_inr` for every projection.

**P04b-6.5.2** The Bank shall obtain approval under P07 for a deviation from a benchmark or an assessment assumption.

**P04b-6.5.3** The Bank shall refer a case with unresolved material uncertainty to manual review under P15.

## 7 Worked Examples

For the MSME Working Capital (CC/OD) product this section applies to Proprietorship, Partnership or LLP and Private limited company applicants. Each example lists inputs and results.

### 7.1 Turnover Method

For the MSME Working Capital (CC/OD) product this example applies to Proprietorship, Partnership or LLP and Private limited company applicants. The resulting `turnover_method_bank_limit_inr` is at most `INR 5,00,00,000 (5 crore)`, so the Turnover Method applies.

**Inputs:** `projected_turnover_inr` `INR 2,00,00,000 (2 crore)`.

**Results:** `turnover_method_wc_requirement_inr` = `INR 50,00,000 (50 lakh)`; `turnover_method_bank_limit_inr` = `INR 40,00,000 (40 lakh)`; `turnover_method_promoter_margin_inr` = `INR 10,00,000 (10 lakh)`.

### 7.2 MPBF Method II

For the MSME Working Capital (CC/OD) product this example applies to Proprietorship, Partnership or LLP and Private limited company applicants. The resulting `mpbf_method_ii_inr` exceeds `INR 5,00,00,000 (5 crore)`, so MPBF Method II applies.

**Inputs:** `current_assets_inr` `INR 9,00,00,000 (9 crore)`; `other_current_liabilities_inr` `INR 1,00,00,000 (1 crore)`.

**Results:** 75 percent of `current_assets_inr` = `INR 6,75,00,000 (6.75 crore)`; `mpbf_method_ii_inr` = `INR 5,75,00,000 (5.75 crore)`; `mpbf_method_i_inr` = `INR 6,00,00,000 (6 crore)`.

### 7.3 Ratios and holding levels

For the MSME Working Capital (CC/OD) product this example applies to Proprietorship, Partnership or LLP and Private limited company applicants.

**Inputs:** `pat_inr` `INR 15,00,000 (15 lakh)`; `depreciation_inr` `INR 3,00,000 (3 lakh)`; `interest_inr` `INR 4,00,000 (4 lakh)`; `principal_repayment_inr` `INR 10,00,000 (10 lakh)`; `current_assets_inr` `INR 80,00,000 (80 lakh)`; `current_liabilities_inr` `INR 50,00,000 (50 lakh)`; `total_outside_liabilities_inr` `INR 1,20,00,000 (1.20 crore)`; `tangible_net_worth_inr` `INR 50,00,000 (50 lakh)`; `inventory_inr` `INR 30,00,000 (30 lakh)`; `debtors_inr` `INR 25,00,000 (25 lakh)`; `creditors_inr` `INR 15,00,000 (15 lakh)`; `sales_inr` `INR 2,00,00,000 (2 crore)`; `cogs_inr` `INR 1,40,00,000 (1.40 crore)`.

**Results:** `dscr` = 1.57; `icr` = 4.75; `current_ratio` = 1.60; `tol_tnw` = 2.40; `inventory_days` = 78.21 days; `debtor_days` = 45.62 days; `creditor_days` = 39.11 days; `operating_cycle` = 84.73 days.

### 7.4 Debt-service coverage

For the MSME Working Capital (CC/OD) product this example applies to Proprietorship, Partnership or LLP and Private limited company applicants.

**Inputs:** `pat_inr` `INR 12,00,000 (12 lakh)`; `depreciation_inr` `INR 3,00,000 (3 lakh)`; `interest_inr` `INR 5,00,000 (5 lakh)`; `principal_repayment_inr` `INR 8,00,000 (8 lakh)`; `interest_obligation_inr` `INR 5,00,000 (5 lakh)`; `lease_rentals_inr` `INR 0`.

**Results:** `dscr` = 1.54.

### 7.5 Turnover reconciliation

For the MSME Working Capital (CC/OD) product this example applies to Proprietorship, Partnership or LLP and Private limited company applicants.

**Inputs:** `gst_itr_variance_pct` within 10.00 percent; `bank_credits_to_gst_ratio` 1.05 times; `cash_deposit_ratio_pct` 18.00 percent; projected turnover supported by historical trend and order pipeline.

**Results:** turnover variance reconciled; banking ratio reconciled; cash deposit ratio below the 30.00 percent flag; projection reasonableness test satisfied.

## 8 Related Documents

For the MSME Working Capital (CC/OD) product this section applies to Proprietorship, Partnership or LLP and Private limited company applicants. The identifiers below are the only cross-references used by this manual.

- P03
- P05
- P06
- P07
- P09
- P10
- P11
- P12
- P13
- P15

## 9 Version History

For the MSME Working Capital (CC/OD) product this section applies to Proprietorship, Partnership or LLP and Private limited company applicants. This table records the version of this manual.

| Version | Effective Date | Change Summary | Approved By |
|---|---|---|---|
| 1.0 | 2026-04-01 | MSME analysis manual rewritten for retrieval-based use | Head - MSME Credit Analytics |
