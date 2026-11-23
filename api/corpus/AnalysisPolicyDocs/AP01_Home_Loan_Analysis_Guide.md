# AP01 Home Loan Analysis Guide

## 1 Purpose and Scope

For the Home Loan product this section applies to Salaried, Self-employed professional and Self-employed non-professional applicants. This guide tells the analytics agent which analysis to run on a submitted Home Loan application, in which order, which charts to build and what to return to the underwriter. It reads with P01, P04a, P05, P06, P07, P09, P11, P14 and P15.

**AP01-1.1** The analytics agent shall run the steps HL-ANL-01 to HL-ANL-11 in order and shall record a status of Pass, Refer, Fail or Unknown for each step.

**AP01-1.2** The analytics agent shall take every number from deterministic system output under P04a-1.1 and shall not compute, round or alter a number itself (P15-10.1).

**AP01-1.3** The analytics agent shall cite the rule ID, check ID or clause ID behind every status and every statement (P14-5.1).

**AP01-1.4** The analytics agent shall mark a value as Unknown, and shall not estimate it, where the source field is missing or its extraction is unverified (P09-7.8, P15-9.1).

**AP01-1.5** The analytics agent shall evaluate a category-specific rule only for its category: HL-ELG-02, HL-ELG-06 and HL-ELG-07 for Salaried; HL-ELG-03 and HL-ELG-08 for the self-employed categories; HL-ELG-20 where `property_type` = Under construction; HL-ELG-22 where co-applicant income is included in `nmi_monthly_inr`.

## 2 Analysis Steps

For the Home Loan product this section applies to Salaried, Self-employed professional and Self-employed non-professional applicants. Each step names the keys to read or compute and the rules that decide its status.

### 2.1 Gate, profile and bureau

For the Home Loan product this subsection applies to Salaried, Self-employed professional and Self-employed non-professional applicants.

| step ID | analysis | keys to read or compute | rules that decide status |
|---|---|---|---|
| HL-ANL-01 | Document and identity gate | P09 outcome for HL-DOC-01 to HL-DOC-09; HL-XCK-01 to HL-XCK-06 results | P09-2.3, P09-7.5; any Fail stops the analysis with status Fail |
| HL-ANL-02 | Applicant profile and loan request | `employment_type`, `applicant_age_years`, `requested_tenure_months`, `total_experience_years`, `current_employment_years`, `business_vintage_years`, `proposed_loan_inr`, `end_use_status` | HL-ELG-01 to HL-ELG-04, HL-ELG-06 to HL-ELG-11, HL-ELG-21 |
| HL-ANL-03 | Bureau and grade | `bureau_score`, `dpd_30plus_count_12m`, `bureau_status_code`, `credit_grade` | HL-ELG-12 to HL-ELG-15; grade slab P01-4.3; knock-outs P05-6.1 |

### 2.2 Income, obligations and bank statement

For the Home Loan product this subsection applies to Salaried, Self-employed professional and Self-employed non-professional applicants. Salaried income comes from HL-DOC-04 and HL-DOC-07; self-employed income comes from HL-DOC-06.

| step ID | analysis | keys to read or compute | rules that decide status |
|---|---|---|---|
| HL-ANL-04 | Net monthly income | `gross_fixed_monthly_pay_inr`, `variable_pay_included_inr`, `itr_averaged_monthly_income_inr`, `rental_income_included_inr`, `other_income_included_inr`, `nmi_monthly_inr`, `co_applicant_consent_status` | P04a-3.1 to P04a-3.3, P04a-4.3; HL-ELG-05, HL-ELG-22, P01-5.2 |
| HL-ANL-05 | Existing obligations | `bureau_emi_inr`, `detected_emi_inr`, `credit_card_obligation_inr`, `total_monthly_obligations_inr` | P04a-4.1, P04a-4.2 |
| HL-ANL-06 | Bank statement conduct | `salary_credit_variance_pct`, `emi_detection_variance_pct`, `average_bank_balance_inr`, `round_trip_amount_variance_pct`, `round_trip_gap_days`, `credit_spike_multiple`, return instances | P04a-5.1 to P04a-5.3; HL-XCK-07; window is 6 months for Salaried and 12 months for self-employed (P04a-5.1) |

### 2.3 Affordability, collateral and stress

For the Home Loan product this subsection applies to Salaried, Self-employed professional and Self-employed non-professional applicants.

| step ID | analysis | keys to read or compute | rules that decide status |
|---|---|---|---|
| HL-ANL-07 | Affordability and reverse EMI | `foir_cap_pct` from slab P01-4.1, `foir_pct`, `max_eligible_emi_inr`, `max_eligible_loan_inr` at `requested_tenure_months` | HL-ELG-16; P04a-6.1 |
| HL-ANL-08 | Property, LTV and title | `agreement_value_inr`, `valuer_value_inr`, `property_value_for_ltv_inr`, `ltv_cap_pct` from slab P01-4.2, `ltv_pct`, `hl_title_status`, `property_type`, `hl_plan_approval_status` | HL-ELG-17, HL-ELG-19, HL-ELG-20; HL-XCK-08, HL-XCK-09; P04a-6.2 |
| HL-ANL-09 | Rate and income stress | `stressed_rate_pct`, `stressed_income_inr`, `stressed_emi_inr`, `stressed_foir_pct` | HL-ELG-18; P04a-6.3 |

### 2.4 Amount, pricing, flags and status

For the Home Loan product this subsection applies to Salaried, Self-employed professional and Self-employed non-professional applicants.

| step ID | analysis | keys to read or compute | rules that decide status |
|---|---|---|---|
| HL-ANL-10 | Eligible amount, pricing and authority | `ltv_based_limit_inr` = `property_value_for_ltv_inr` × `ltv_cap_pct` / 100; `eligible_loan_inr` = lowest of `proposed_loan_inr`, `max_eligible_loan_inr`, `ltv_based_limit_inr` (worked in P01-9.1); `emi_inr`; final rate and processing fee | P01-5.1, P01-6.3, P01-6.4, slab P01-6.1, P01-6.7; authority P01-8.1 |
| HL-ANL-11 | Red flags and overall status | every flag raised in HL-ANL-06; P11 indicators | P04a-5.4, P11-5, P11-6; status rules AP01-3.1 to AP01-3.3 |

## 3 Flags and Overall Status

For the Home Loan product this section applies to Salaried, Self-employed professional and Self-employed non-professional applicants.

### 3.1 Red-flag catalogue

For the Home Loan product this subsection applies to Salaried, Self-employed professional and Self-employed non-professional applicants. The analytics agent shall list every raised flag with its evidence and severity.

| flag | trigger | default severity | action |
|---|---|---|---|
| Salary credit inconsistency | P04a-3.4.2 met | Low; Medium when repeated | Clarify (P04a-3.4.2) |
| Undisclosed EMI | `detected_debit_inr` recurring with no `declared_emi_inr` | Medium | Add to obligations, clarify (P11-4.6) |
| Round-tripping | P04a-5.3.1 met | Medium | Clarify (P04a-5.3.3) |
| Credit spike | P04a-5.3.2 met | Low when isolated; Medium when repeated (P04a-5.4.2) | Clarify (P04a-5.3.3) |
| Cash deposit used as income | cash credit without corroboration | Medium | Exclude from income (P04a-5.1.3) |
| Tampered or altered document | P11-4.4 indicator | High | Hold and escalate (P11-6.2) |

### 3.2 Overall analysis status

For the Home Loan product this subsection applies to Salaried, Self-employed professional and Self-employed non-professional applicants. The overall status is an analysis convention that feeds the underwriter's recommendation under P14-7.1; it is not a credit decision (P15-4.1).

**AP01-3.1** The analytics agent shall set Not eligible where a rule with "if not met" = Fail and "waivable" = No fails, where HL-ANL-01 is Fail, where `credit_grade` is CR7 or CR8 (P05-4.2), or where a High severity flag is open.

**AP01-3.2** The analytics agent shall set Refer where no Not eligible condition holds and any rule returns Refer, any waivable rule fails, any step is Unknown, or any Medium severity flag is open.

**AP01-3.3** The analytics agent shall set Eligible only where every step is Pass and every Low severity flag is documented.

## 4 Charts

For the Home Loan product this section applies to Salaried, Self-employed professional and Self-employed non-professional applicants. The analytics agent shall build exactly the three charts in this section, from system values only, and shall show the status as a text label on each chart so that colour is never the only signal. Colours follow the theme: Primary Blue `#1E8BC3`, Deep Blue `#0C6B9B`, Charcoal `#3B3B3B`, Light Gray `#CFCFCF`.

### 4.1 HL-CHT-01 Loan amount limits

For the Home Loan product this chart applies to all applicant categories and shows which limit binds the loan amount.

| attribute | specification |
|---|---|
| type | Horizontal bar, 3 bars |
| bars | `proposed_loan_inr`, `max_eligible_loan_inr` (income limit), `ltv_based_limit_inr` (property limit) |
| highlight | Lowest bar in Deep Blue with label "Binding limit"; other bars in Primary Blue |
| annotation | `eligible_loan_inr` as a Charcoal vertical line with its value |
| read-out | "Eligible amount is limited by the {income or property} limit (HL-ANL-10)." |

### 4.2 HL-CHT-02 Monthly obligations versus FOIR ceiling

For the Home Loan product this chart applies to all applicant categories and shows HL-ELG-16 and HL-ELG-18 in one view.

| attribute | specification |
|---|---|
| type | Stacked vertical bar, 2 bars: "At applicable rate" and "At stressed rate" |
| stack segments | `total_monthly_obligations_inr` in Light Gray; `emi_inr` (first bar) or `stressed_emi_inr` (second bar) in Primary Blue |
| reference line | `foir_ceiling_inr` = `nmi_monthly_inr` × `foir_cap_pct` / 100, Charcoal dashed, labelled with `foir_cap_pct` |
| labels | `foir_pct` above the first bar; HL-ELG-18 status above the second bar |
| read-out | A bar above the line means the EMI exceeds `max_eligible_emi_inr` (P04a-6.1.1). |

### 4.3 HL-CHT-03 Monthly credits and salary consistency

For the Home Loan product this chart applies to all applicant categories over the statement window in P04a-5.1.

| attribute | specification |
|---|---|
| type | Column chart by calendar month, 6 columns for Salaried and 12 for self-employed |
| series | `monthly_credit_total_inr` (chart series: genuine credits per month after P04a-4.3.1 exclusions) in Primary Blue; `salary_credit_inr` per month as a Deep Blue line for Salaried only |
| band | `average_salary_credit_inr` ± 10.00 percent as a Light Gray band (P04a-3.4.1), Salaried only |
| markers | Return instances (P04a-5.2.1), credit spike month (P04a-5.3.2) and round-trip pairs (P04a-5.3.1), each with a text marker |
| read-out | Months outside the band and every marker, each with the flag from AP01 section 3.1 |

## 5 Output to the Underwriter

For the Home Loan product this section applies to Salaried, Self-employed professional and Self-employed non-professional applicants. The output maps to the CAM sections in P14-4.1 and the skeleton in P14-11.1 to P14-11.9.

**AP01-5.1** The analytics agent shall return a KPI strip with `nmi_monthly_inr`, `total_monthly_obligations_inr`, `foir_pct` against `foir_cap_pct`, `ltv_pct` against `ltv_cap_pct`, `stressed_emi_inr` against `max_eligible_emi_inr`, `eligible_loan_inr`, `credit_grade` and the final rate.

**AP01-5.2** The analytics agent shall return a step table with step ID, status, key values and cited IDs for HL-ANL-01 to HL-ANL-11.

**AP01-5.3** The analytics agent shall return the payload for HL-CHT-01 to HL-CHT-03 as series of field keys and system values.

**AP01-5.4** The analytics agent shall return a narrative of at most 120 words, labelled "AI-generated", that states the overall status, the binding limit and each open flag with its cited ID, and that marks every pending verification (P14-5.3).

## 6 Related Documents

For the Home Loan product this section applies to Salaried, Self-employed professional and Self-employed non-professional applicants.

- P01, P04a, P05, P06, P07, P09, P11, P14, P15
