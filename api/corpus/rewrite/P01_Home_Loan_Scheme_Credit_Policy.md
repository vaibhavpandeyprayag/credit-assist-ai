# P01 Home Loan Scheme Credit Policy

## 1 Purpose and Scope

For the Home Loan product this section applies to Salaried, Self-employed professional and Self-employed non-professional applicants. This policy defines the applicant categories, the details to collect, the eligibility rules, the loan limits, pricing inputs, post-sanction requirements and the exception path. It shall be read with P04a, P05, P06, P07, P08, P09, P11, P12, P13 and P15.

**P01-1.1** The Bank shall apply every rule in section 4 with deterministic system logic and shall record the inputs and the outcome in the case file.

**P01-1.2** The Bank shall apply this policy to new Home Loan proposals, takeovers and top-up requests.

## 2 Applicant Categories

For the Home Loan product this section applies to Salaried, Self-employed professional and Self-employed non-professional applicants. The Bank shall assign exactly one category before any eligibility rule is evaluated.

| category | definition |
|---|---|
| Salaried | An applicant in paid employment with an employer, with income evidenced by salary slips and salary credits. |
| Self-employed professional | An applicant earning professional income from a practice or consultancy, with income evidenced by income tax returns and financial statements. |
| Self-employed non-professional | An applicant earning business income from trade or business, with income evidenced by income tax returns and financial statements. |

## 3 Application Details to Collect

For the Home Loan product this section applies to Salaried, Self-employed professional and Self-employed non-professional applicants. The Bank shall ask each question below and shall store the answer under the stated field key.

| field key | question to ask | type and allowed values | asked when |
|---|---|---|---|
| `applicant_age_years` | What is the applicant's age in years at application? | Integer, 21 to 70 | At login |
| `employment_type` | Is the applicant salaried or self-employed? | Salaried, Self-employed professional, Self-employed non-professional | At login |
| `total_experience_years` | What is the total work experience in years? | Number, 1 decimal | At income detail capture |
| `current_employment_years` | How many years has the applicant served the current employer? | Number, 1 decimal | At income detail capture |
| `business_vintage_years` | How many years has the business or practice been in operation? | Number, 1 decimal | At income detail capture |
| `requested_tenure_months` | What tenure in months is requested? | Integer, 12 to 360 | At loan detail capture |
| `proposed_loan_inr` | What loan amount is requested? | INR, 2 decimals | At loan detail capture |
| `principal_inr` | What principal is used for the EMI computation? | INR, 2 decimals | At financial analysis |
| `property_type` | Is the property completed or under construction? | Completed, Under construction | At property detail capture |
| `end_use_status` | Is the end-use of the loan established? | Clear, Restricted, Prohibited | At login |
| `co_applicant_consent_status` | Has each co-applicant consented to income clubbing? | Yes, No | At co-applicant capture |
| `credit_grade` | Which internal credit grade applies? | CR1, CR2, CR3, CR4, CR5, CR6, CR7, CR8 | After bureau score is available |

## 4 Eligibility Rules

For the Home Loan product this section applies to Salaried, Self-employed professional and Self-employed non-professional applicants. Each condition compares the stated keys; slab lookups name the slab table in this section. A waivable rule requires the approving authority recorded in P07.

| field key | description | type and format | slab table |
|---|---|---|---|
| `foir_cap_pct` | Maximum FOIR from the NMI slab | Percent | NMI and FOIR slab |
| `ltv_cap_pct` | Maximum LTV from the property-value slab | Percent | Property value and LTV slab |

| rule ID | rule | input field keys | condition | if met | if not met | waivable |
|---|---|---|---|---|---|---|
| HL-ELG-01 | Minimum age at application | `applicant_age_years` | `applicant_age_years` >= 21 years | Pass | Fail | No |
| HL-ELG-02 | Maximum age for Salaried | `applicant_age_years`, `employment_type` | `applicant_age_years` <= 60 years and `employment_type` = Salaried | Pass | Fail | No |
| HL-ELG-03 | Maximum age for self-employed | `applicant_age_years`, `employment_type` | `applicant_age_years` <= 65 years and `employment_type` != Salaried | Pass | Fail | No |
| HL-ELG-04 | Maximum age at maturity | `applicant_age_years`, `requested_tenure_months` | `applicant_age_years` + `requested_tenure_months` / 12 <= 70 years | Pass | Fail | Yes — P07 |
| HL-ELG-05 | Minimum net monthly income | `nmi_monthly_inr` | `nmi_monthly_inr` >= INR 25,000 | Pass | Fail | No |
| HL-ELG-06 | Minimum total experience for Salaried | `total_experience_years`, `employment_type` | `total_experience_years` >= 2 years and `employment_type` = Salaried | Pass | Fail | Yes — P07 |
| HL-ELG-07 | Minimum current employment for Salaried | `current_employment_years`, `employment_type` | `current_employment_years` >= 1 year and `employment_type` = Salaried | Pass | Fail | Yes — P07 |
| HL-ELG-08 | Minimum business vintage for self-employed | `business_vintage_years`, `employment_type` | `business_vintage_years` >= 3 years and `employment_type` != Salaried | Pass | Fail | Yes — P07 |
| HL-ELG-09 | Minimum loan amount | `proposed_loan_inr` | `proposed_loan_inr` >= INR 5,00,000 (5 lakh) | Pass | Fail | No |
| HL-ELG-10 | Maximum loan amount | `proposed_loan_inr` | `proposed_loan_inr` <= INR 5,00,00,000 (5 crore) | Pass | Fail | No |
| HL-ELG-11 | Maximum tenure | `requested_tenure_months` | `requested_tenure_months` <= 360 months | Pass | Fail | Yes — P07 |
| HL-ELG-12 | Bureau delinquency hygiene | `dpd_30plus_count_12m` | `dpd_30plus_count_12m` = 0 | Pass | Fail | No |
| HL-ELG-13 | Bureau status hygiene | `bureau_status_code` | `bureau_status_code` not in written-off, settled, suit-filed | Pass | Fail | No |
| HL-ELG-14 | Minimum bureau score | `bureau_score` | `bureau_score` >= 700 | Pass | Fail | Yes — P07 |
| HL-ELG-15 | Grade decision | `credit_grade` | `credit_grade` in CR1, CR2, CR3 | Pass | Refer | Yes — P07 |
| HL-ELG-16 | Fixed obligation to income ratio | `foir_pct`, `foir_cap_pct` | `foir_pct` <= `foir_cap_pct` | Pass | Fail | Yes — P07 |
| HL-ELG-17 | Loan to value | `ltv_pct`, `ltv_cap_pct` | `ltv_pct` <= `ltv_cap_pct` | Pass | Fail | Yes — P07 |
| HL-ELG-18 | Interest rate and income stress | `stressed_emi_inr`, `max_eligible_emi_inr` | `stressed_emi_inr` <= `max_eligible_emi_inr` | Pass | Fail | No |
| HL-ELG-19 | Clear property title | `hl_title_status` | `hl_title_status` = clear | Pass | Fail | No |
| HL-ELG-20 | Approved building plan | `property_type`, `hl_plan_approval_status` | `property_type` = Under construction and `hl_plan_approval_status` = Yes | Pass | Fail | No |
| HL-ELG-21 | Established end-use | `end_use_status` | `end_use_status` = Clear | Pass | Fail | No |
| HL-ELG-22 | Income clubbing eligibility | `co_applicant_consent_status` | `co_applicant_consent_status` = Yes | Pass | Fail | No |

### 4.1 NMI and FOIR slab

For the Home Loan product this subsection applies to Salaried, Self-employed professional and Self-employed non-professional applicants. This table supplies `foir_cap_pct` to HL-ELG-16.

| NMI slab (INR) | maximum FOIR (%) |
|---|---:|
| Up to 50,000 | 50 |
| Above 50,000 and up to 1,00,000 | 55 |
| Above 1,00,000 | 60 |

### 4.2 Property value and LTV slab

For the Home Loan product this subsection applies to Salaried, Self-employed professional and Self-employed non-professional applicants. This table supplies `ltv_cap_pct` to HL-ELG-17.

| Property value slab (INR) | maximum LTV (%) |
|---|---:|
| Up to 30,00,000 | 90 |
| Above 30,00,000 and up to 75,00,000 | 80 |
| Above 75,00,000 | 75 |

### 4.3 Credit grade slab

For the Home Loan product this subsection applies to Salaried, Self-employed professional and Self-employed non-professional applicants. This table assigns `credit_grade` from the bureau score.

| Grade | Score band | PD band | decision |
|---|---|---|---|
| CR1 | 800-900 | Low | Approve |
| CR2 | 750-799 | Low-Moderate | Approve |
| CR3 | 700-749 | Moderate | Approve |
| CR4 | 650-699 | Moderate-High | Refer |
| CR5 | 600-649 | High | Refer |
| CR6 | 550-599 | Very High | Refer |
| CR7 | 500-549 | Elevated | Decline |
| CR8 | 300-499 | Highest | Decline |

## 5 Loan Limits and Tenure

For the Home Loan product this section applies to Salaried, Self-employed professional and Self-employed non-professional applicants. The amount and tenure limits are fixed by HL-ELG-09, HL-ELG-10 and HL-ELG-11.

**P01-5.1** The Bank shall compute the margin as the property value less the sanctioned loan amount and shall not fund that margin.

**P01-5.2** The Bank shall include a co-applicant's income in `nmi_monthly_inr` only where HL-ELG-22 is met and the co-applicant's income is verifiable under P04a.

**P01-5.3** The Bank shall compute the property value for LTV with `property_value_for_ltv_inr` defined in P04a.

**P01-5.4** The Bank shall apply the income inclusion percentages and the credit card obligation rule defined in P04a when computing `nmi_monthly_inr` and `total_monthly_obligations_inr`.

## 6 Pricing and Fees

For the Home Loan product this section applies to Salaried, Self-employed professional and Self-employed non-professional applicants. The rate and fee inputs below are bank-policy values.

| field key | description | type and format | source |
|---|---|---|---|
| `base_rate_pct` | Applicable RLLR-linked base rate | Percent | RLLR placeholder |

**P01-6.1** The Bank shall set `base_rate_pct` at 8.50 percent per annum (bank policy placeholder).

**P01-6.2** The Bank shall set the Home Loan product spread at 0.00 percent over `base_rate_pct`.

**P01-6.3** The Bank shall compute the final rate as `base_rate_pct` plus the product spread plus the risk spread from the grade and risk-spread slab.

**P01-6.4** The Bank shall charge a processing fee of 0.35 percent of the sanctioned loan amount, subject to a cap of INR 15,000 (bank policy), plus taxes.

**P01-6.5** The Bank shall disclose legal, valuation, CERSAI, documentation and penal charges in the Key Fact Statement before sanction.

**P01-6.6** The Bank shall reset the rate at the benchmark reset periodicity stated in the sanction and shall notify the borrower of a spread change under the contracted terms.

### 6.1 Grade and risk-spread slab

For the Home Loan product this subsection applies to Salaried, Self-employed professional and Self-employed non-professional applicants. This table supplies the risk spread to P01-6.3.

| Grade | Risk spread over base rate (%) |
|---|---:|
| CR1 | 0.00 |
| CR2 | 0.25 |
| CR3 | 0.50 |
| CR4 | 1.00 |
| CR5 | 1.75 |
| CR6 | 2.50 |

**P01-6.7** The Bank shall not grant standard pricing approval for a grade below CR6.

## 7 Post-Sanction Requirements

For the Home Loan product this section applies to Salaried, Self-employed professional and Self-employed non-professional applicants. These requirements apply after sanction and before or during disbursement.

### 7.1 Property and security documentation

For the Home Loan product this subsection applies to Salaried, Self-employed professional and Self-employed non-professional applicants.

**P01-7.1** The Bank shall obtain a legal opinion confirming clear and marketable title and enforceability of the security before disbursement.

**P01-7.2** The Bank shall obtain an independent valuation at sanction and shall revalue the property at least once in 3 years or earlier on a trigger event.

**P01-7.3** The Bank shall create and perfect the mortgage charge, including CERSAI filing, before disbursement or within the timeline recorded in the sanction.

**P01-7.4** The Bank shall retain the legal opinion, valuation report, security agreement and charge-registration record in the credit file under P09.

**P01-7.5** The Bank shall obtain insurance on the secured property with the Bank's interest noted and shall keep the insurance in force for the outstanding exposure period.

### 7.2 Construction and monitoring

For the Home Loan product this subsection applies to Salaried, Self-employed professional and Self-employed non-professional applicants.

**P01-7.6** The Bank shall permit stage-wise disbursement for an under-construction property only after builder due diligence, an approved plan and progress verification.

**P01-7.7** The Bank shall complete the KYC and AML checks recorded in P09 before the first disbursement.

**P01-7.8** The Bank shall monitor the account with the classification buckets and actions in the table below.

| Classification | Overdue days | Monitoring action |
|---|---|---|
| SMA-0 | Up to 30 | Issue reminders, carry out cause analysis and monitor for regularization. |
| SMA-1 | 31 to 60 | Intensify follow-up, obtain a repayment plan and review security. |
| SMA-2 | 61 to 90 | Start structured recovery, restrict further drawings and escalate for corrective action. |
| NPA | More than 90 | Apply recovery, resolution and provisioning processes. |

## 8 Exceptions and Approvals

For the Home Loan product this section applies to Salaried, Self-employed professional and Self-employed non-professional applicants.

### 8.1 Sanction authority

For the Home Loan product this subsection applies to Salaried, Self-employed professional and Self-employed non-professional applicants. Amount thresholds in this table include the stated limit.

| Authority | Maximum loan amount |
|---|---|
| Branch Head | Up to INR 50,00,000 (50 lakh) |
| Zonal Head | Above INR 50,00,000 (50 lakh) and up to INR 3,00,00,000 (3 crore) |
| Head Office | Above INR 3,00,00,000 (3 crore) |

**P01-8.1** The Bank shall sanction within the authority table above and shall apply mandatory maker-checker.

**P01-8.2** The Bank shall approve an exception at a level not lower than the sanctioning authority and higher where risk severity warrants.

**P01-8.3** The Bank shall record for each exception the clause deviated, the rationale, the mitigants, the validity period and the approver.

**P01-8.4** The Bank shall refer a proposal back to the maker, or escalate it to the next authority, where the sanctioning authority cannot approve it for limit, grade, policy or information reasons.

**P01-8.5** The Bank shall allow a grade override only under P07 with a documented rationale and maker-checker approval, and shall cite compensating factors for a positive override and adverse conduct or verification concerns for a negative override.

**P01-8.6** The Bank shall not use gender, religion, caste or any other prohibited attribute in a decision or an override.

**P01-8.7** The Bank shall not waive a mandatory KYC, AML or regulatory requirement.

**P01-8.8** The Bank shall not permit one user to perform both maker and checker roles for the same transaction.

## 9 Worked Examples

For the Home Loan product this section applies to Salaried, Self-employed professional and Self-employed non-professional applicants. Each example lists inputs and results computed outside the corpus.

### 9.1 Salaried applicant eligibility

For the Home Loan product this example applies to Salaried applicants. All inputs satisfy their applicability rules: age 35 is within 21 to 60 years, maturity age 55 is within 70 years, tenure 240 months is within 360 months, and the requested amount is within the product limits.

**Inputs:** `gross_fixed_monthly_pay_inr` INR 80,000 (0.80 lakh); `variable_pay_monthly_inr` INR 10,000 (0.10 lakh); `bureau_emi_inr` INR 5,000 (0.05 lakh); `credit_card_outstanding_inr` INR 20,000 (0.20 lakh); `agreement_value_inr` INR 60,00,000 (60 lakh); `valuer_value_inr` INR 65,00,000 (65 lakh); `proposed_loan_inr` INR 40,00,000 (40 lakh); `requested_tenure_months` 240; `base_rate_pct` 8.50 percent; `credit_grade` CR2.

**Results:** `variable_pay_included_inr` INR 7,000 (0.07 lakh); `nmi_monthly_inr` INR 87,000 (0.87 lakh); `credit_card_obligation_inr` INR 1,000 (0.01 lakh); `total_monthly_obligations_inr` INR 6,000 (0.06 lakh); `foir_cap_pct` 55 percent from the NMI slab; `max_eligible_emi_inr` INR 41,850 (0.42 lakh); income-based limit INR 48,22,411 (48.22 lakh); `property_value_for_ltv_inr` INR 60,00,000 (60 lakh); `ltv_cap_pct` 80 percent from the property-value slab; LTV-based limit INR 48,00,000 (48 lakh); eligible amount INR 40,00,000 (40 lakh); `emi_inr` INR 34,713 (0.35 lakh); `foir_pct` 46.80 percent; `stressed_rate_pct` 10.50 percent; `stressed_income_inr` INR 78,300 (0.78 lakh); `stressed_emi_inr` INR 39,935 (0.40 lakh); `stressed_foir_pct` 58.67 percent. HL-ELG-18 passes because `stressed_emi_inr` is below `max_eligible_emi_inr`.

### 9.2 Pricing build-up

For the Home Loan product this example applies to Salaried applicants.

**Inputs:** `base_rate_pct` 8.50 percent; product spread 0.00 percent; `credit_grade` CR2 with risk spread 0.25 percent; sanctioned loan INR 40,00,000 (40 lakh).

**Results:** final rate 8.75 percent per annum; processing fee INR 14,000 (0.14 lakh) after the INR 15,000 cap test.

## 10 Related Documents

For the Home Loan product this section applies to Salaried, Self-employed professional and Self-employed non-professional applicants. The identifiers below are the only cross-references used by this policy.

- P04a
- P05
- P06
- P07
- P08
- P09
- P11
- P12
- P13
- P15

## 11 Version History

For the Home Loan product this section applies to Salaried, Self-employed professional and Self-employed non-professional applicants. This table records the version of this policy.

| Version | Effective Date | Change Summary | Approved By |
|---|---|---|---|
| 1.0 | 2026-04-01 | Home Loan policy rewritten for retrieval-based use | Head - Retail Credit Policy |
