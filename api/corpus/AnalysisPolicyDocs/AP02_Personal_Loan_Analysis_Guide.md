# AP02 Personal Loan Analysis Guide

## 1 Purpose and Scope

For the Personal Loan product this section applies to Salaried applicants. This guide tells the analytics agent which analysis to run on a submitted Personal Loan application, in which order, which charts to build and what to return to the underwriter. It reads with P01, P02, P04a, P05, P06, P07, P09, P11, P14 and P15.

**AP02-1.1** The analytics agent shall run the steps PL-ANL-01 to PL-ANL-10 in order and shall record a status of Pass, Refer, Fail or Unknown for each step.

**AP02-1.2** The analytics agent shall take every number from deterministic system output under P04a-1.1 and shall not compute, round or alter a number itself (P15-10.1).

**AP02-1.3** The analytics agent shall cite the rule ID, check ID or clause ID behind every status and every statement (P14-5.1).

**AP02-1.4** The analytics agent shall mark a value as Unknown, and shall not estimate it, where the source field is missing or its extraction is unverified (P09-7.8, P15-9.1).

**AP02-1.5** The analytics agent shall treat the Personal Loan as unsecured and shall not run a property, LTV or collateral analysis.

## 2 Analysis Steps

For the Personal Loan product this section applies to Salaried applicants. Each step names the keys to read or compute and the rules that decide its status.

### 2.1 Gate, profile and bureau

For the Personal Loan product this subsection applies to Salaried applicants.

| step ID | analysis | keys to read or compute | rules that decide status |
|---|---|---|---|
| PL-ANL-01 | Document, identity and consent gate | P09 outcome for PL-DOC-01 to PL-DOC-08; PL-XCK-01 to PL-XCK-07 results | P09-2.3, P09-7.5; PL-ELG-18, PL-ELG-19; any Fail stops the analysis with status Fail |
| PL-ANL-02 | Applicant and employer profile | `employment_type`, `applicant_age_years`, `pl_negative_employer_list_status`, `pl_employer_category_code`, `pl_proposal_type` | PL-ELG-01 to PL-ELG-05; P02-4.1 |
| PL-ANL-03 | Employer-category thresholds | `pl_min_nmi_inr` and `pl_min_score` from slab P02-4.1 for the established category | P02-4.1; PL-XCK-08 |
| PL-ANL-04 | Bureau and grade | `bureau_score`, `dpd_30plus_count_12m`, `bureau_status_code`, `credit_grade` | PL-ELG-07 to PL-ELG-10; grade slab P01-4.3; knock-outs P05-6.1 |

### 2.2 Income, obligations and bank statement

For the Personal Loan product this subsection applies to Salaried applicants. Income comes from PL-DOC-04 and PL-DOC-06 under the field keys that P09 defines for those documents.

| step ID | analysis | keys to read or compute | rules that decide status |
|---|---|---|---|
| PL-ANL-05 | Net monthly income | `gross_fixed_monthly_pay_inr`, `variable_pay_included_inr`, `nmi_monthly_inr` | P04a-3.1, P04a-4.3; PL-ELG-06 against `pl_min_nmi_inr` |
| PL-ANL-06 | Existing obligations | `bureau_emi_inr`, `detected_emi_inr`, `credit_card_obligation_inr`, `total_monthly_obligations_inr` | P04a-4.1, P04a-4.2 |
| PL-ANL-07 | Bank statement conduct over 6 months | `pl_statement_months`, `salary_credit_variance_pct`, `emi_detection_variance_pct`, `average_bank_balance_inr`, `pl_bounce_count`, `round_trip_amount_variance_pct`, `round_trip_gap_days`, `credit_spike_multiple` | PL-ELG-17; P04a-5.1.1, P04a-5.2, P04a-5.3; P09-7.3 |

### 2.3 Affordability, amount and pricing

For the Personal Loan product this subsection applies to Salaried applicants.

| step ID | analysis | keys to read or compute | rules that decide status |
|---|---|---|---|
| PL-ANL-08 | Affordability and reverse EMI | `foir_cap_pct` at 50 percent (P02-5.1), `foir_pct`, `max_eligible_emi_inr`, `max_eligible_loan_inr` at `requested_tenure_months` | PL-ELG-16; P04a-6.1 |
| PL-ANL-09 | Eligible amount, tenure, pricing and authority | `income_multiple_cap_inr` = 20 × `nmi_monthly_inr` (PL-ELG-13); `eligible_loan_inr` = lowest of `proposed_loan_inr`, `income_multiple_cap_inr`, `max_eligible_loan_inr` (P02-5.3); `emi_inr`; final rate and processing fee | PL-ELG-11 to PL-ELG-15; P02-6.3, P02-6.4; authority P02-8.1 |
| PL-ANL-10 | Red flags and overall status | every flag raised in PL-ANL-07; P11 indicators | P04a-5.4, P11-5, P11-6; status rules AP02-3.1 to AP02-3.3 |

## 3 Flags and Overall Status

For the Personal Loan product this section applies to Salaried applicants.

### 3.1 Red-flag catalogue

For the Personal Loan product this subsection applies to Salaried applicants. The analytics agent shall list every raised flag with its evidence and severity.

| flag | trigger | default severity | action |
|---|---|---|---|
| Salary credit inconsistency | PL-ELG-17 not met | Low; Medium when repeated | Clarify (P04a-3.4.2) |
| Employer mismatch | PL-XCK-05 Refer | Medium | Verify employment before PL-ANL-03 |
| Undisclosed EMI | `detected_debit_inr` recurring with no `declared_emi_inr` | Medium | Add to obligations, clarify (P11-4.6) |
| Payment returns | `pl_bounce_count` > 0 | Low when isolated; Medium when repeated (P04a-5.4.2) | Record and clarify (P04a-5.2.1) |
| Round-tripping | P04a-5.3.1 met | Medium | Clarify (P04a-5.3.3) |
| Credit spike | P04a-5.3.2 met | Low when isolated; Medium when repeated (P04a-5.4.2) | Clarify (P04a-5.3.3) |
| Tampered or altered document | P11-4.4 indicator | High | Hold and escalate (P11-6.2) |

### 3.2 Overall analysis status

For the Personal Loan product this subsection applies to Salaried applicants. The overall status is an analysis convention that feeds the underwriter's recommendation under P14-7.1; it is not a credit decision (P15-4.1).

**AP02-3.1** The analytics agent shall set Not eligible where a rule with "if not met" = Fail and "waivable" = No fails, where PL-ANL-01 is Fail, where `credit_grade` is CR7 or CR8 (P05-4.2), or where a High severity flag is open.

**AP02-3.2** The analytics agent shall set Refer where no Not eligible condition holds and any rule returns Refer, any waivable rule fails, any step is Unknown, or any Medium severity flag is open.

**AP02-3.3** The analytics agent shall set Eligible only where every step is Pass and every Low severity flag is documented.

## 4 Charts

For the Personal Loan product this section applies to Salaried applicants. The analytics agent shall build exactly the three charts in this section, from system values only, and shall show the status as a text label on each chart so that colour is never the only signal. Colours follow the theme: Primary Blue `#1E8BC3`, Deep Blue `#0C6B9B`, Charcoal `#3B3B3B`, Light Gray `#CFCFCF`.

### 4.1 PL-CHT-01 Loan amount limits

For the Personal Loan product this chart applies to Salaried applicants and shows which limit binds the loan amount under P02-5.3.

| attribute | specification |
|---|---|
| type | Horizontal bar, 3 bars |
| bars | `proposed_loan_inr`, `income_multiple_cap_inr` (20 × NMI), `max_eligible_loan_inr` (FOIR limit) |
| reference lines | INR 50,000 and INR 25,00,000 (25 lakh) product bounds from PL-ELG-11 and PL-ELG-12, Light Gray dashed |
| highlight | Lowest bar in Deep Blue with label "Binding limit"; other bars in Primary Blue |
| read-out | "Eligible amount is limited by the {requested, income multiple or FOIR} limit (PL-ANL-09)." |

### 4.2 PL-CHT-02 Monthly obligations versus FOIR ceiling

For the Personal Loan product this chart applies to Salaried applicants and shows PL-ELG-16 as an amount.

| attribute | specification |
|---|---|
| type | Single stacked vertical bar |
| stack segments | `bureau_emi_inr`, `detected_emi_inr`, `credit_card_obligation_inr` in Light Gray shades; proposed `emi_inr` in Primary Blue |
| reference line | `foir_ceiling_inr` = `nmi_monthly_inr` × `foir_cap_pct` / 100, Charcoal dashed, labelled "FOIR cap 50 percent" |
| labels | `foir_pct` and PL-ELG-16 status above the bar |
| read-out | A bar above the line means the EMI exceeds `max_eligible_emi_inr` (P04a-6.1.1). |

### 4.3 PL-CHT-03 Salary credits over 6 months

For the Personal Loan product this chart applies to Salaried applicants over the 6 month window in P04a-5.1.1.

| attribute | specification |
|---|---|
| type | Column chart, 6 columns by calendar month |
| series | `salary_credit_inr` per month in Primary Blue; `gross_fixed_monthly_pay_inr` as a Deep Blue line |
| band | `average_salary_credit_inr` ± 10.00 percent as a Light Gray band (PL-ELG-17) |
| markers | Return instances counted in `pl_bounce_count`, credit spike month (P04a-5.3.2) and round-trip pairs (P04a-5.3.1), each with a text marker |
| read-out | Months outside the band, the gap between slip pay and credited salary, and every marker with its flag from AP02 section 3.1 |

## 5 Output to the Underwriter

For the Personal Loan product this section applies to Salaried applicants. The output maps to the retail CAM sections in P14-4.1.

**AP02-5.1** The analytics agent shall return a KPI strip with `pl_employer_category_code`, `nmi_monthly_inr` against `pl_min_nmi_inr`, `bureau_score` against `pl_min_score`, `credit_grade`, `foir_pct` against `foir_cap_pct`, `eligible_loan_inr`, `emi_inr` and the final rate.

**AP02-5.2** The analytics agent shall return a step table with step ID, status, key values and cited IDs for PL-ANL-01 to PL-ANL-10.

**AP02-5.3** The analytics agent shall return the payload for PL-CHT-01 to PL-CHT-03 as series of field keys and system values.

**AP02-5.4** The analytics agent shall return a narrative of at most 120 words, labelled "AI-generated", that states the overall status, the binding limit and each open flag with its cited ID, and that marks every pending verification (P14-5.3).

## 6 Related Documents

For the Personal Loan product this section applies to Salaried applicants.

- P01, P02, P04a, P05, P06, P07, P09, P11, P14, P15
