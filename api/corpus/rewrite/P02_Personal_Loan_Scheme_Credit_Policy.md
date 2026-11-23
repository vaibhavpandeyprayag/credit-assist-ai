# P02 Personal Loan Scheme Credit Policy

## 1 Purpose and Scope

For the Personal Loan product this section applies to Salaried applicants. This policy defines the application details, eligibility rules, loan limits, pricing inputs, post-sanction requirements and exception path for unsecured new and top-up Personal Loan proposals. It shall be read with P01, P04a, P05, P06, P07 and P09.

**P02-1.1** The Bank shall apply every rule in section 4 with deterministic system logic and shall record the inputs and the outcome in the case file.

**P02-1.2** The Bank shall apply this policy to new and top-up Personal Loan proposals under the Personal Loan product.

## 2 Applicant Categories

For the Personal Loan product this section applies to Salaried applicants. The Bank shall assign the Salaried category before any eligibility rule is evaluated.

| category | definition |
|---|---|
| Salaried | An applicant in paid employment with an employer, with income evidenced by salary slips and verified salary credits. |

## 3 Application Details to Collect

For the Personal Loan product this section applies to Salaried applicants. The Bank shall ask each question below and shall store the answer under the stated field key. The remaining inputs are read under the keys defined in P01, P04a and P09.

| field key | question to ask | type and allowed values | asked when |
|---|---|---|---|
| `pl_proposal_type` | Is this a new loan or a top-up? | New, Top-up | At login |
| `pl_negative_employer_list_status` | Is the applicant's employer on the Bank's negative employer list? | Yes, No | At login |

## 4 Eligibility Rules

For the Personal Loan product this section applies to Salaried applicants. Each condition compares the stated keys; the slab lookup names the slab table in this section. A waivable rule requires the approving authority recorded in P07. Grade decisions follow P05 and the credit grade slab in P01.

| field key | description | type and format | slab table |
|---|---|---|---|
| `pl_min_nmi_inr` | Minimum NMI for the employer category | INR | Employer category NMI and score slab |
| `pl_min_score` | Minimum bureau score for the employer category | Score | Employer category NMI and score slab |

| rule ID | rule | input field keys | condition | if met | if not met | waivable |
|---|---|---|---|---|---|---|
| PL-ELG-01 | Salaried only | `employment_type` | `employment_type` = Salaried | Pass | Fail | No |
| PL-ELG-02 | Minimum age at application | `applicant_age_years` | `applicant_age_years` >= 21 years | Pass | Fail | No |
| PL-ELG-03 | Maximum age at application | `applicant_age_years` | `applicant_age_years` <= 58 years | Pass | Fail | No |
| PL-ELG-04 | Negative employer list | `pl_negative_employer_list_status` | `pl_negative_employer_list_status` = No | Pass | Fail | No |
| PL-ELG-05 | Employer category established | `pl_employer_category_code` | `pl_employer_category_code` in Govt/PSU, Corp A, Corp B, Corp C | Pass | Refer | Yes — P07 |
| PL-ELG-06 | Minimum net monthly income | `nmi_monthly_inr`, `pl_min_nmi_inr` | `nmi_monthly_inr` >= `pl_min_nmi_inr` | Pass | Fail | No |
| PL-ELG-07 | Minimum bureau score | `bureau_score`, `pl_min_score` | `bureau_score` >= `pl_min_score` | Pass | Fail | Yes — P07 |
| PL-ELG-08 | Bureau delinquency hygiene | `dpd_30plus_count_12m` | `dpd_30plus_count_12m` = 0 | Pass | Fail | No |
| PL-ELG-09 | Bureau status hygiene | `bureau_status_code` | `bureau_status_code` not in written-off, settled, suit-filed | Pass | Fail | No |
| PL-ELG-10 | Grade decision | `credit_grade` | `credit_grade` in CR1, CR2, CR3 | Pass | Refer | Yes — P07 |
| PL-ELG-11 | Minimum loan amount | `proposed_loan_inr` | `proposed_loan_inr` >= INR 50,000 | Pass | Fail | No |
| PL-ELG-12 | Maximum loan amount | `proposed_loan_inr` | `proposed_loan_inr` <= INR 25,00,000 (25 lakh) | Pass | Fail | No |
| PL-ELG-13 | Income multiple cap | `proposed_loan_inr`, `nmi_monthly_inr` | `proposed_loan_inr` <= 20 × `nmi_monthly_inr` | Pass | Fail | No |
| PL-ELG-14 | Minimum tenure | `requested_tenure_months` | `requested_tenure_months` >= 12 months | Pass | Fail | No |
| PL-ELG-15 | Maximum tenure | `requested_tenure_months` | `requested_tenure_months` <= 84 months | Pass | Fail | Yes — P07 |
| PL-ELG-16 | Fixed obligation to income ratio | `foir_pct`, `foir_cap_pct` | `foir_pct` <= `foir_cap_pct` | Pass | Fail | Yes — P07 |
| PL-ELG-17 | Salary credit consistency | `salary_credit_variance_pct` | `salary_credit_variance_pct` <= 10.00 percent | Pass | Refer | No |
| PL-ELG-18 | Bureau consent | `bureau_consent_status` | `bureau_consent_status` = Yes | Pass | Fail | No |
| PL-ELG-19 | Signed declaration | `application_declaration_status` | `application_declaration_status` = Yes | Pass | Fail | No |

### 4.1 Employer category NMI and score slab

For the Personal Loan product this subsection applies to Salaried applicants. This table supplies `pl_min_nmi_inr` and `pl_min_score` to the eligibility rules in this section.

| Employer category | Minimum NMI (INR) | Minimum score |
|---|---:|---:|
| Govt/PSU | 20,000 | 700 |
| Corp A | 25,000 | 700 |
| Corp B | 30,000 | 700 |
| Corp C | 30,000 | 725 |

**P02-4.1** The Bank shall assign the employer category from `pl_employer_category_code` under P09.

## 5 Loan Limits and Tenure

For the Personal Loan product this section applies to Salaried applicants. The amount and tenure limits are fixed by PL-ELG-11, PL-ELG-12, PL-ELG-13, PL-ELG-14 and PL-ELG-15.

**P02-5.1** The Bank shall set `foir_cap_pct` at 50 percent for the Personal Loan product (bank policy).

**P02-5.2** The Bank shall compute `nmi_monthly_inr`, `total_monthly_obligations_inr`, `foir_pct`, `max_eligible_emi_inr` and `max_eligible_loan_inr` under P04a.

**P02-5.3** The Bank shall cap the sanctioned amount at the lowest of `proposed_loan_inr`, the income multiple cap in PL-ELG-13 and `max_eligible_loan_inr`.

## 6 Pricing and Fees

For the Personal Loan product this section applies to Salaried applicants. The rate and fee inputs below follow P06 and are bank-policy values.

**P02-6.1** The Bank shall use `base_rate_pct` defined in P01 as the RLLR-linked base rate.

**P02-6.2** The Bank shall set the Personal Loan product spread at 3.00 percent over `base_rate_pct`.

**P02-6.3** The Bank shall compute the final rate as `base_rate_pct` plus the product spread in P02-6.2 plus the risk spread under P01-6.3.

**P02-6.4** The Bank shall charge a processing fee of 1.00 percent of the sanctioned loan amount with no cap (bank policy), plus taxes.

**P02-6.5** The Bank shall disclose prepayment, foreclosure, part-prepayment and lock-in terms and all charges in the sanction letter and the Key Fact Statement before disbursement.

**P02-6.6** The Bank shall not waive a mandatory disclosure where part-prepayment is offered under system-configured rules.

## 7 Post-Sanction Requirements

For the Personal Loan product this section applies to Salaried applicants. These requirements apply after sanction and before or during disbursement.

### 7.1 Disbursement and records

For the Personal Loan product this subsection applies to Salaried applicants.

**P02-7.1** The Bank shall obtain a signed loan agreement and an acknowledgement of the Key Fact Statement before the first disbursement.

**P02-7.2** The Bank shall complete the KYC and AML checks recorded in P09 before the first disbursement.

**P02-7.3** The Bank shall recheck the negative employer list under PL-ELG-04 prior to sanction.

**P02-7.4** The Bank shall retain the sanction letter, Key Fact Statement, loan agreement and bureau consent record in the credit file under P09.

### 7.2 Account monitoring

For the Personal Loan product this subsection applies to Salaried applicants.

**P02-7.5** The Bank shall monitor the account with the classification buckets and monitoring actions recorded in P01-7.8.

**P02-7.6** The Bank shall record each early-warning trigger, borrower communication and monitoring decision with dates and the responsible official.

## 8 Exceptions and Approvals

For the Personal Loan product this section applies to Salaried applicants.

### 8.1 Sanction authority and exceptions

For the Personal Loan product this subsection applies to Salaried applicants.

**P02-8.1** The Bank shall sanction within the retail authority and mandatory maker-checker requirements recorded in P01-8.1.

**P02-8.2** The Bank shall approve an exception to NMI, score, FOIR, amount multiple or tenure at a level not lower than the sanctioning authority and higher where risk severity warrants, under P07.

**P02-8.3** The Bank shall record for each exception the clause deviated, the rationale, the mitigants, the validity period and the approver.

**P02-8.4** The Bank shall refer a proposal back to the maker, or escalate it to the next authority, where the sanctioning authority cannot approve it for limit, grade, policy or information reasons.

**P02-8.5** The Bank shall apply the credit grade override requirements recorded in P01-8.5.

**P02-8.6** The Bank shall not waive a mandatory KYC, AML, bureau hygiene disallow status or regulatory disclosure requirement.

**P02-8.7** The Bank shall apply the prohibited-attribute restriction recorded in P01-8.6 to every decision and override.

## 9 Worked Examples

For the Personal Loan product this section applies to Salaried applicants. Each example lists inputs and results computed outside the corpus.

### 9.1 Salaried Corp A applicant eligibility

For the Personal Loan product this example applies to Salaried applicants. All inputs satisfy their applicability rules: age 32 is within 21 to 58 years, tenure 48 months is within 12 to 84 months, the requested amount is within INR 50,000 and INR 25,00,000 (25 lakh), employer category Corp A has `pl_min_nmi_inr` of INR 25,000 and `pl_min_score` of 700, and `credit_grade` CR3 is an approve grade.

**Inputs:** `applicant_age_years` 32; `pl_employer_category_code` Corp A; `nmi_monthly_inr` INR 45,000; `bureau_emi_inr` INR 3,000; `bureau_score` 735; `proposed_loan_inr` INR 5,00,000 (5 lakh); `requested_tenure_months` 48; `credit_grade` CR3; `base_rate_pct` 8.50 percent; product spread 3.00 percent; risk spread 0.50 percent.

**Results:** `nmi_monthly_inr` INR 45,000 meets `pl_min_nmi_inr` INR 25,000; `bureau_score` 735 meets `pl_min_score` 700; the income multiple cap is INR 9,00,000 (9 lakh); `total_monthly_obligations_inr` INR 3,000; `foir_cap_pct` 50 percent; `max_eligible_emi_inr` INR 19,500; final rate 12.00 percent per annum; `max_eligible_loan_inr` INR 7,40,492 (7.40 lakh); requested EMI INR 13,167; `foir_pct` 35.93 percent; eligible amount INR 7,40,492 (7.40 lakh). PL-ELG-16 passes because `foir_pct` is below `foir_cap_pct`.

### 9.2 Pricing build-up and processing fee

For the Personal Loan product this example applies to Salaried applicants.

**Inputs:** `base_rate_pct` 8.50 percent; product spread 3.00 percent; `credit_grade` CR3 with risk spread 0.50 percent; sanctioned loan INR 5,00,000 (5 lakh).

**Results:** final rate 12.00 percent per annum; processing fee INR 5,000 with no cap applied.

## 10 Related Documents

For the Personal Loan product this section applies to Salaried applicants. The identifiers below are the only cross-references used by this policy.

- P01
- P04a
- P05
- P06
- P07
- P09

## 11 Version History

For the Personal Loan product this section applies to Salaried applicants. This table records the version of this policy.

| Version | Effective Date | Change Summary | Approved By |
|---|---|---|---|
| 1.0 | 2026-04-01 | Personal Loan policy rewritten for retrieval-based use | Head - Retail Credit Policy |
