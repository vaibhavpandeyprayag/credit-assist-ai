# P04a Financial Analysis Manual - Retail

## 1 Purpose and Scope

For the Home Loan product this section applies to Salaried, Self-employed professional and Self-employed non-professional applicants; for the Personal Loan product it applies to Salaried applicants. This manual defines computed metrics, income and obligation rules, bank statement rules and assessment methods used at the financial analysis stage. It shall be read with P01, P02, P05, P06, P07, P09, P10, P11 and P15.

**P04a-1.1** The Bank shall compute every metric in this manual with deterministic system logic and shall record the inputs and results in the case file.

**P04a-1.2** A number computed by a language model shall not be used for a credit decision.

## 2 Computed Metrics

For the Home Loan product this section applies to Salaried, Self-employed professional and Self-employed non-professional applicants; for the Personal Loan product it applies to Salaried applicants. Each metric key below is defined once in this manual and shall be referenced by key in P01, P02 and P09.

| metric key | formula | input field keys | unit and rounding |
|---|---|---|---|
| `variable_pay_included_inr` | `variable_pay_monthly_inr × 70 / 100` | `variable_pay_monthly_inr` | INR, 2 decimals |
| `rental_income_included_inr` | `rental_income_monthly_inr × 70 / 100` | `rental_income_monthly_inr` | INR, 2 decimals |
| `other_income_included_inr` | `other_income_monthly_inr × 50 / 100` | `other_income_monthly_inr` | INR, 2 decimals |
| `itr_adjusted_annual_income_inr` | `itr_profit_inr + depreciation_inr + interest_inr` | `itr_profit_inr`, `depreciation_inr`, `interest_inr` | INR, 2 decimals |
| `itr_averaged_monthly_income_inr` | `average(itr_adjusted_annual_income_inr) / 12` | `itr_adjusted_annual_income_inr` | INR, 2 decimals |
| `nmi_monthly_inr` | `gross_fixed_monthly_pay_inr + variable_pay_included_inr + rental_income_included_inr + other_income_included_inr + itr_averaged_monthly_income_inr` | `gross_fixed_monthly_pay_inr`, `variable_pay_included_inr`, `rental_income_included_inr`, `other_income_included_inr`, `itr_averaged_monthly_income_inr` | INR, 2 decimals |
| `credit_card_obligation_inr` | `credit_card_outstanding_inr × 5 / 100` | `credit_card_outstanding_inr` | INR, 2 decimals |
| `total_monthly_obligations_inr` | `bureau_emi_inr + detected_emi_inr + credit_card_obligation_inr` | `bureau_emi_inr`, `detected_emi_inr`, `credit_card_obligation_inr` | INR, 2 decimals |
| `emi_inr` | `principal_inr × r × (1+r)^n / ((1+r)^n - 1)` | `principal_inr`, `r`, `n` | INR, 2 decimals |
| `foir_pct` | `total_monthly_obligations_inr / nmi_monthly_inr × 100` | `total_monthly_obligations_inr`, `nmi_monthly_inr` | percent, 2 decimals |
| `max_eligible_emi_inr` | `nmi_monthly_inr × foir_cap_pct / 100 - total_monthly_obligations_inr` | `nmi_monthly_inr`, `foir_cap_pct`, `total_monthly_obligations_inr` | INR, 2 decimals |
| `max_eligible_loan_inr` | `max_eligible_emi_inr × ((1+r)^n - 1) / (r × (1+r)^n)` | `max_eligible_emi_inr`, `r`, `n` | INR, 2 decimals |
| `property_value_for_ltv_inr` | `min(agreement_value_inr, valuer_value_inr)` | `agreement_value_inr`, `valuer_value_inr` | INR, 2 decimals |
| `ltv_pct` | `proposed_loan_inr / property_value_for_ltv_inr × 100` | `proposed_loan_inr`, `property_value_for_ltv_inr` | percent, 2 decimals |
| `stressed_rate_pct` | `base_rate_pct + 2.00` | `base_rate_pct` | percent, 2 decimals |
| `stressed_income_inr` | `nmi_monthly_inr × (1 - 10.00 / 100)` | `nmi_monthly_inr` | INR, 2 decimals |
| `stressed_emi_inr` | `emi_inr` recomputed with `stressed_rate_pct` | `stressed_rate_pct`, `n`, `proposed_loan_inr` | INR, 2 decimals |
| `stressed_foir_pct` | `(stressed_emi_inr + total_monthly_obligations_inr) / stressed_income_inr × 100` | `stressed_emi_inr`, `total_monthly_obligations_inr`, `stressed_income_inr` | percent, 2 decimals |
| `salary_credit_variance_pct` | `abs(salary_credit_inr - average_salary_credit_inr) / average_salary_credit_inr × 100` | `salary_credit_inr`, `average_salary_credit_inr` | percent, 2 decimals |
| `round_trip_amount_variance_pct` | `abs(inflow_inr - outflow_inr) / inflow_inr × 100` | `inflow_inr`, `outflow_inr` | percent, 2 decimals |
| `round_trip_gap_days` | `outflow_date - inflow_date` | `inflow_date`, `outflow_date` | days, integer |
| `credit_spike_multiple` | `last_30_day_credits_inr / monthly_average_credits_inr` | `last_30_day_credits_inr`, `monthly_average_credits_inr` | times, 2 decimals |
| `emi_detection_variance_pct` | `abs(detected_debit_inr - declared_emi_inr) / declared_emi_inr × 100` | `detected_debit_inr`, `declared_emi_inr` | percent, 2 decimals |
| `average_bank_balance_inr` | `sum(daily_closing_balance_inr) / number_of_days` | `daily_closing_balance_inr` | INR, 2 decimals |

## 3 Income Computation

For the Home Loan product this section applies to Salaried, Self-employed professional and Self-employed non-professional applicants; for the Personal Loan product it applies to Salaried applicants. Income shall be evidenced, averaged where this manual requires averaging, and included at the percentages defined in `variable_pay_included_inr`, `rental_income_included_inr` and `other_income_included_inr`.

### 3.1 Salaried income

For the Home Loan and Personal Loan products this subsection applies to Salaried applicants. Fixed salary components shall be taken from the latest salary slips and verified salary credits.

**P04a-3.1.1** The Bank shall compute `variable_pay_included_inr` from variable pay evidenced over 3 to 6 months.

**P04a-3.1.2** The Bank shall use `gross_fixed_monthly_pay_inr` at its evidenced value.

### 3.2 Self-employed professional and non-professional income

For the Home Loan product this subsection applies to Self-employed professional and Self-employed non-professional applicants.

**P04a-3.2.1** The Bank shall compute `itr_adjusted_annual_income_inr` by adding `depreciation_inr` and `interest_inr` to `itr_profit_inr` for each available year.

**P04a-3.2.2** The Bank shall compute `itr_averaged_monthly_income_inr` by averaging the available yearly `itr_adjusted_annual_income_inr` values and dividing by 12.

### 3.3 Rental and other income

For the Home Loan product this subsection applies to Salaried, Self-employed professional and Self-employed non-professional applicants.

**P04a-3.3.1** The Bank shall compute `rental_income_included_inr` at 70 percent of evidenced rental receipts.

**P04a-3.3.2** The Bank shall compute `other_income_included_inr` at 50 percent of evidenced other income.

### 3.4 Salary credit consistency

For the Home Loan and Personal Loan products this subsection applies to Salaried applicants.

**P04a-3.4.1** The Bank shall treat `salary_credit_variance_pct <= 10.00 %` as consistent salary credit.

**P04a-3.4.2** The Bank shall refer a case for clarification where `salary_credit_variance_pct > 10.00 %`.

## 4 Obligation Computation

For the Home Loan product this section applies to Salaried, Self-employed professional and Self-employed non-professional applicants; for the Personal Loan product it applies to Salaried applicants. Obligations shall be assembled from bureau records and verified bank statement debits before `foir_pct` is computed.

### 4.1 Bureau and detected EMIs

For the Home Loan and Personal Loan products this subsection applies to Salaried, Self-employed professional and Self-employed non-professional applicants.

**P04a-4.1.1** The Bank shall include `bureau_emi_inr` and `detected_emi_inr` in `total_monthly_obligations_inr`.

**P04a-4.1.2** The Bank shall treat a recurring debit as `detected_emi_inr` where `emi_detection_variance_pct <= 5.00 %`.

### 4.2 Credit card obligation

For the Home Loan and Personal Loan products this subsection applies to Salaried, Self-employed professional and Self-employed non-professional applicants.

**P04a-4.2.1** The Bank shall compute `credit_card_obligation_inr` at 5 percent of `credit_card_outstanding_inr`.

**P04a-4.2.2** The Bank shall use the higher stated contract instalment where that instalment exceeds `credit_card_obligation_inr`.

### 4.3 Excluded credits

For the Home Loan and Personal Loan products this subsection applies to Salaried, Self-employed professional and Self-employed non-professional applicants.

**P04a-4.3.1** The Bank shall exclude own-account transfers, loan disbursal credits and reversed entries from `nmi_monthly_inr`.

**P04a-4.3.2** The Bank shall include a non-recurring credit in `nmi_monthly_inr` only with documentary substantiation.

## 5 Bank Statement Analysis

For the Home Loan product this section applies to Salaried, Self-employed professional and Self-employed non-professional applicants; for the Personal Loan product it applies to Salaried applicants. Statement analysis shall cover the window defined in P09 and shall produce the metrics defined in section 2.

### 5.1 Analysis window and genuine credits

For the Home Loan and Personal Loan products this subsection applies to Salaried, Self-employed professional and Self-employed non-professional applicants.

**P04a-5.1.1** The Bank shall use a 6 month statement window for Salaried applicants.

**P04a-5.1.2** The Bank shall use a 12 month statement window for Self-employed professional and Self-employed non-professional applicants.

**P04a-5.1.3** The Bank shall treat cash deposits as income only with corroborating evidence.

### 5.2 EMI detection, bounces and average balance

For the Home Loan and Personal Loan products this subsection applies to Salaried, Self-employed professional and Self-employed non-professional applicants.

**P04a-5.2.1** The Bank shall record each cheque, ECS or NACH return and its return charges in the case file.

**P04a-5.2.2** The Bank shall compute `average_bank_balance_inr` over every day in the analysis window.

**P04a-5.2.3** The Bank shall review minimum balance breaches and balance volatility alongside `average_bank_balance_inr`.

### 5.3 Round-tripping and credit spike

For the Home Loan and Personal Loan products this subsection applies to Salaried, Self-employed professional and Self-employed non-professional applicants.

**P04a-5.3.1** The Bank shall flag a matched in-and-out pair where `round_trip_amount_variance_pct <= 2.00 %` and `round_trip_gap_days <= 3 days`.

**P04a-5.3.2** The Bank shall flag a credit spike where `credit_spike_multiple > 2.00 times`.

**P04a-5.3.3** The Bank shall require clarification for every flag raised under P04a-5.3.1 and P04a-5.3.2.

### 5.4 Fraud indicators and severity

For the Home Loan and Personal Loan products this subsection applies to Salaried, Self-employed professional and Self-employed non-professional applicants.

**P04a-5.4.1** The Bank shall classify window dressing, tampered documents, circular trading and income inflation as red flags under P11.

**P04a-5.4.2** The Bank shall assign Low severity to an isolated mismatch supported by evidence, Medium severity to repeated anomalies, and High severity to confirmed tampering or identity fraud indicators.

**P04a-5.4.3** The Bank shall record every red flag with evidence and disposition and shall escalate Medium and High severity cases under P07.

## 6 Assessment Method

For the Home Loan product this section applies to Salaried, Self-employed professional and Self-employed non-professional applicants; for the Personal Loan product it applies to Salaried applicants. The assessment shall combine affordability, collateral value where relevant and a stress test before any recommendation is made under P01 or P02.

### 6.1 Affordability and reverse EMI

For the Home Loan and Personal Loan products this subsection applies to Salaried, Self-employed professional and Self-employed non-professional applicants.

**P04a-6.1.1** The Bank shall compute `max_eligible_emi_inr` from `nmi_monthly_inr`, the product FOIR cap in P01 or P02 and `total_monthly_obligations_inr`.

**P04a-6.1.2** The Bank shall compute `max_eligible_loan_inr` by rearranging the `emi_inr` formula for the applicable rate and tenure.

### 6.2 LTV and property value

For the Home Loan product this subsection applies to Salaried, Self-employed professional and Self-employed non-professional applicants.

**P04a-6.2.1** The Bank shall compute `property_value_for_ltv_inr` as the lower of `agreement_value_inr` and `valuer_value_inr`.

**P04a-6.2.2** The Bank shall compute `ltv_pct` and shall compare it with the slab table in P01.

### 6.3 Stress test

For the Home Loan product this subsection applies to Salaried, Self-employed professional and Self-employed non-professional applicants.

**P04a-6.3.1** The Bank shall compute `stressed_rate_pct` by adding 2.00 percent to `base_rate_pct`.

**P04a-6.3.2** The Bank shall compute `stressed_income_inr` by reducing `nmi_monthly_inr` by 10.00 percent.

**P04a-6.3.3** The Bank shall compute `stressed_foir_pct` and shall apply the product decision rule in P01.

### 6.4 Computation control

For the Home Loan and Personal Loan products this subsection applies to Salaried, Self-employed professional and Self-employed non-professional applicants.

**P04a-6.4.1** The Bank shall obtain approval under P07 for a deviation from an income inclusion percentage or an averaging period.

**P04a-6.4.2** The Bank shall refer a case with an unverifiable credit to manual review under P15.

## 7 Worked Examples

For the Home Loan product this section applies to Salaried and Self-employed professional applicants; for the Personal Loan product it applies to Salaried applicants. Each example lists inputs and results.

### 7.1 Salaried income

For the Home Loan and Personal Loan products this example applies to Salaried applicants.

**Inputs:** gross fixed monthly pay `INR 75,000 (0.75 lakh)`; average monthly variable pay `INR 15,000 (0.15 lakh)`.

**Results:** `variable_pay_included_inr` = `INR 10,500 (0.105 lakh)`; `nmi_monthly_inr` = `INR 85,500 (0.855 lakh)`.

### 7.2 Self-employed professional income

For the Home Loan product this example applies to Self-employed professional applicants.

**Inputs:** year 1 profit `INR 12,00,000 (12 lakh)`, depreciation `INR 2,00,000 (2 lakh)`, interest `INR 1,00,000 (1 lakh)`; year 2 profit `INR 14,00,000 (14 lakh)`, depreciation `INR 2,20,000 (2.20 lakh)`, interest `INR 1,20,000 (1.20 lakh)`.

**Results:** adjusted year 1 `INR 15,00,000 (15 lakh)`; adjusted year 2 `INR 17,40,000 (17.40 lakh)`; average annual adjusted income `INR 16,20,000 (16.20 lakh)`; `itr_averaged_monthly_income_inr` = `INR 1,35,000 (1.35 lakh)`.

### 7.3 Obligation assessment

For the Home Loan product this example applies to Salaried and Self-employed professional applicants.

**Inputs:** existing EMI `INR 5,000 (0.05 lakh)`; credit card outstanding `INR 20,000 (0.20 lakh)`.

**Results:** `credit_card_obligation_inr` = `INR 1,000 (0.01 lakh)`; `total_monthly_obligations_inr` = `INR 6,000 (0.06 lakh)`.

### 7.4 Affordability and reverse EMI

For the Home Loan product this example applies to Salaried applicants.

**Inputs:** `nmi_monthly_inr` `INR 60,000 (0.60 lakh)`; FOIR cap 55 percent; `total_monthly_obligations_inr` `INR 8,000 (0.08 lakh)`; rate 8.50 percent per year; tenure 240 months.

**Results:** `max_eligible_emi_inr` = `INR 25,000.00 (0.25 lakh)`; `max_eligible_loan_inr` = `INR 28,80,771.00 (28.81 lakh)`; `emi_inr` for `INR 25,00,000 (25 lakh)` = `INR 21,695.58 (0.22 lakh)`.

### 7.5 LTV

For the Home Loan product this example applies to Salaried, Self-employed professional and Self-employed non-professional applicants.

**Inputs:** `agreement_value_inr` `INR 62,00,000 (62 lakh)`; `valuer_value_inr` `INR 60,00,000 (60 lakh)`; `proposed_loan_inr` `INR 48,00,000 (48 lakh)`.

**Results:** `property_value_for_ltv_inr` = `INR 60,00,000 (60 lakh)`; `ltv_pct` = 80.00 percent.

### 7.6 Stress test

For the Home Loan product this example applies to Salaried applicants.

**Inputs:** `nmi_monthly_inr` `INR 87,000 (0.87 lakh)`; `total_monthly_obligations_inr` `INR 6,000 (0.06 lakh)`; `proposed_loan_inr` `INR 40,00,000 (40 lakh)`; `base_rate_pct` 8.50 percent; tenure 240 months.

**Results:** `stressed_rate_pct` = 10.50 percent; `stressed_income_inr` = `INR 78,300.00 (0.78 lakh)`; `stressed_emi_inr` = `INR 39,935.20 (0.40 lakh)`; `stressed_foir_pct` = 58.67 percent.

### 7.7 Bank statement indicators

For the Home Loan and Personal Loan products this example applies to Salaried applicants.

**Inputs:** 6 month statement; salary credits with `salary_credit_variance_pct` within 10.00 percent; one own-account transfer; one recurring debit with `emi_detection_variance_pct` within 5.00 percent; no return instances; `credit_spike_multiple` 2.10 times; matched in-and-out entries with `round_trip_amount_variance_pct` 1.80 percent and `round_trip_gap_days` 2 days.

**Results:** own-account transfer excluded from `nmi_monthly_inr`; recurring debit accepted as `detected_emi_inr`; credit spike flagged; round-tripping flagged for clarification.

## 8 Related Documents

For the Home Loan product this section applies to Salaried, Self-employed professional and Self-employed non-professional applicants; for the Personal Loan product it applies to Salaried applicants. The identifiers below are the only cross-references used by this manual.

- P01
- P02
- P05
- P06
- P07
- P09
- P10
- P11
- P12
- P15

## 9 Version History

For the Home Loan product this section applies to Salaried, Self-employed professional and Self-employed non-professional applicants; for the Personal Loan product it applies to Salaried applicants. This table records the version of this manual.

| Version | Effective Date | Change Summary | Approved By |
|---|---|---|---|
| 1.0 | 2026-04-01 | Retail analysis manual rewritten for retrieval-based use | Head - Retail Credit Analytics |
