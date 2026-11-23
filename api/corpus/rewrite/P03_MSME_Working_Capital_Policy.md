# P03 MSME Working Capital Credit Policy

## 1 Purpose and Scope

For the MSME Working Capital (CC/OD) product this section applies to Proprietorship, Partnership or LLP and Private limited company applicants. This policy defines the applicant categories, the details to collect, the eligibility rules, the assessment method, pricing inputs, post-sanction requirements and the exception path for fund-based working capital limits. It shall be read with P01, P04b, P05, P06, P07, P08, P09, P11, P12, P13 and P15.

**P03-1.1** The Bank shall apply every rule in section 4 with deterministic system logic and shall record the inputs and the outcome in the case file.

**P03-1.2** The Bank shall apply this policy to new, renewal and enhancement proposals for fund-based Cash Credit and Overdraft limits.

## 2 Applicant Categories

For the MSME Working Capital (CC/OD) product this section applies to Proprietorship, Partnership or LLP and Private limited company applicants. The Bank shall assign exactly one category before any eligibility rule is evaluated.

| category | definition |
|---|---|
| Proprietorship | An MSME entity owned by one promoter and registered under Udyam as a proprietorship. |
| Partnership or LLP | An MSME entity constituted under a partnership deed or a limited liability partnership agreement and registered under Udyam. |
| Private limited company | An MSME entity incorporated as a private limited company and registered under Udyam. |

## 3 Application Details to Collect

For the MSME Working Capital (CC/OD) product this section applies to Proprietorship, Partnership or LLP and Private limited company applicants. The Bank shall ask each question below and shall store the answer under the stated field key. The remaining inputs are read under the keys defined in P01, P04b and P09.

| field key | question to ask | type and allowed values | asked when |
|---|---|---|---|
| `proposed_limit_inr` | What working capital limit is requested? | INR, 2 decimals | At loan detail capture |
| `ms_business_vintage_years` | How many years has the business been in operation? | Number, 1 decimal | At entity detail capture |
| `ms_sector_status` | What is the sector classification of the activity? | Clear, Sensitive, Negative | At login |
| `cgtmse_cover` | Is CGTMSE cover requested for this facility? | Yes, No | At security detail capture |

## 4 Eligibility Rules

For the MSME Working Capital (CC/OD) product this section applies to Proprietorship, Partnership or LLP and Private limited company applicants. Each condition compares the stated keys; threshold keys are supplied by the table in subsection 4.1. A waivable rule requires the approving authority recorded in P07. Grade decisions follow P05 and the credit grade slab in P01.

| field key | description | type and format | slab table |
|---|---|---|---|
| `ms_min_current_ratio` | Minimum current ratio | Times | Financial and conduct threshold table |
| `ms_max_tol_tnw` | Maximum TOL/TNW | Times | Financial and conduct threshold table |
| `ms_min_dscr` | Minimum debt service coverage ratio | Times | Financial and conduct threshold table |
| `ms_min_icr` | Minimum interest coverage ratio | Times | Financial and conduct threshold table |
| `ms_gst_itr_tolerance_pct` | Maximum GST versus ITR turnover variance | Percent | Financial and conduct threshold table |
| `ms_bank_credit_ratio_min` | Minimum bank credits to GST turnover ratio | Times | Financial and conduct threshold table |
| `ms_bank_credit_ratio_max` | Maximum bank credits to GST turnover ratio | Times | Financial and conduct threshold table |
| `ms_cash_deposit_flag_pct` | Maximum cash deposit ratio before review | Percent | Financial and conduct threshold table |
| `ms_utilization_min_pct` | Minimum expected limit utilization | Percent | Financial and conduct threshold table |
| `ms_utilization_max_pct` | Maximum expected limit utilization | Percent | Financial and conduct threshold table |

| rule ID | rule | input field keys | condition | if met | if not met | waivable |
|---|---|---|---|---|---|---|
| MS-ELG-01 | Eligible constitution | `ms_entity_constitution` | `ms_entity_constitution` in Proprietorship, Partnership, LLP, Private limited company | Pass | Fail | No |
| MS-ELG-02 | Minimum business vintage | `ms_business_vintage_years` | `ms_business_vintage_years` >= 3 years | Pass | Fail | No |
| MS-ELG-03 | Minimum annual turnover | `itr_turnover_inr` | `itr_turnover_inr` >= INR 1,00,00,000 (1 crore) | Pass | Fail | No |
| MS-ELG-04 | Minimum promoter bureau score | `bureau_score` | `bureau_score` >= 700 | Pass | Fail | Yes — P07 |
| MS-ELG-05 | CIBIL MSME Rank | `cmr_rank` | `cmr_rank` in 1, 2, 3, 4, 5 | Pass | Fail | Yes — P07 |
| MS-ELG-06 | Inward cheque bounces | `inward_cheque_bounce_count_6m` | `inward_cheque_bounce_count_6m` <= 2 | Pass | Fail | No |
| MS-ELG-07 | Current ratio | `current_ratio`, `ms_min_current_ratio` | `current_ratio` >= `ms_min_current_ratio` | Pass | Fail | Yes — P07 |
| MS-ELG-08 | Total outside liabilities to tangible net worth | `tol_tnw`, `ms_max_tol_tnw` | `tol_tnw` <= `ms_max_tol_tnw` | Pass | Fail | Yes — P07 |
| MS-ELG-09 | Debt service coverage ratio | `dscr`, `ms_min_dscr` | `dscr` >= `ms_min_dscr` | Pass | Fail | Yes — P07 |
| MS-ELG-10 | Interest coverage ratio | `icr`, `ms_min_icr` | `icr` >= `ms_min_icr` | Pass | Fail | Yes — P07 |
| MS-ELG-11 | GST versus ITR turnover variance | `gst_itr_variance_pct`, `ms_gst_itr_tolerance_pct` | `gst_itr_variance_pct` <= `ms_gst_itr_tolerance_pct` | Pass | Refer | No |
| MS-ELG-12 | Bank credits to GST turnover | `bank_credits_to_gst_ratio`, `ms_bank_credit_ratio_min`, `ms_bank_credit_ratio_max` | `bank_credits_to_gst_ratio` >= `ms_bank_credit_ratio_min` and `bank_credits_to_gst_ratio` <= `ms_bank_credit_ratio_max` | Pass | Refer | No |
| MS-ELG-13 | Cash deposit ratio | `cash_deposit_ratio_pct`, `ms_cash_deposit_flag_pct` | `cash_deposit_ratio_pct` <= `ms_cash_deposit_flag_pct` | Pass | Refer | No |
| MS-ELG-14 | Limit utilization | `utilization_pct`, `ms_utilization_min_pct`, `ms_utilization_max_pct` | `utilization_pct` >= `ms_utilization_min_pct` and `utilization_pct` <= `ms_utilization_max_pct` | Pass | Refer | No |
| MS-ELG-15 | Negative sector exclusion | `ms_sector_status` | `ms_sector_status` != Negative | Pass | Fail | No |
| MS-ELG-16 | Sensitive sector review | `ms_sector_status` | `ms_sector_status` = Clear | Pass | Refer | Yes — P07 |
| MS-ELG-17 | Grade decision | `credit_grade` | `credit_grade` in CR1, CR2, CR3 | Pass | Refer | Yes — P07 |

### 4.1 Financial and conduct threshold table

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants. This table supplies the threshold keys to MS-ELG-07 through MS-ELG-14.

| Threshold | Requirement | Supplied key |
|---|---|---|
| Current ratio | At least 1.33 times | `ms_min_current_ratio` |
| TOL/TNW | At most 3.00 times | `ms_max_tol_tnw` |
| DSCR | At least 1.25 times | `ms_min_dscr` |
| ICR | At least 1.50 times | `ms_min_icr` |
| GST versus ITR turnover variance | At most 10.00 percent | `ms_gst_itr_tolerance_pct` |
| Bank credits to GST turnover, lower bound | At least 0.80 times | `ms_bank_credit_ratio_min` |
| Bank credits to GST turnover, upper bound | At most 1.20 times | `ms_bank_credit_ratio_max` |
| Cash deposit ratio flag | At most 30.00 percent | `ms_cash_deposit_flag_pct` |
| Utilization, lower bound | At least 40.00 percent | `ms_utilization_min_pct` |
| Utilization, upper bound | At most 90.00 percent | `ms_utilization_max_pct` |

## 5 Loan Limits and Tenure

For the MSME Working Capital (CC/OD) product this section applies to Proprietorship, Partnership or LLP and Private limited company applicants. The limit is determined by the assessment method selected for `proposed_limit_inr`, and the facility is subject to annual review under P03-7.14.

### 5.1 Assessment method applicability

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants. The Bank shall select exactly one method from this table.

| Assessment method | Applicability | Basis |
|---|---|---|
| Turnover Method | `proposed_limit_inr` <= INR 5,00,00,000 (5 crore) | `turnover_method_wc_requirement_inr` at 25 percent of `projected_turnover_inr`; `turnover_method_bank_limit_inr` at 20 percent; `turnover_method_promoter_margin_inr` at 5 percent |
| MPBF Method II | `proposed_limit_inr` > INR 5,00,00,000 (5 crore) | `mpbf_method_ii_inr` = (75 / 100 × `current_assets_inr`) − `other_current_liabilities_inr` |

**P03-5.1** The Bank shall apply the Turnover Method where `proposed_limit_inr` is at most INR 5,00,00,000 (5 crore) and shall compute the three turnover metrics under P04b-6.2.

**P03-5.2** The Bank shall apply MPBF Method II where `proposed_limit_inr` exceeds INR 5,00,00,000 (5 crore) and shall compute `mpbf_method_ii_inr` under P04b-6.3.2.

**P03-5.3** The Bank shall keep `mpbf_method_i_inr` as a separate calculation and shall not substitute it for `mpbf_method_ii_inr`.

**P03-5.4** The Bank shall not sanction a limit above the bank finance computed under the applicable method in the table in this subsection.

**P03-5.5** The Bank shall compare `inventory_days`, `debtor_days`, `creditor_days` and `operating_cycle` with the segment reference table in P04b-6.1.2 before fixing the limit.

## 6 Pricing and Fees

For the MSME Working Capital (CC/OD) product this section applies to Proprietorship, Partnership or LLP and Private limited company applicants. The rate and fee inputs below follow P06 and are bank-policy values.

**P03-6.1** The Bank shall use `base_rate_pct` defined in P01 as the RLLR-linked base rate.

**P03-6.2** The Bank shall set the MSME Working Capital product spread at 1.00 percent over `base_rate_pct`.

**P03-6.3** The Bank shall compute the final rate as `base_rate_pct` plus the product spread in P03-6.2 plus the risk spread under P01-6.3.

**P03-6.4** The Bank shall charge a processing fee of 0.50 percent of the sanctioned limit, subject to a cap of INR 1,00,000 (1 lakh) (bank policy), plus taxes.

**P03-6.5** The Bank shall disclose the rate build-up and all charges in the sanction letter and the Key Fact Statement before disbursement.

**P03-6.6** The Bank shall not breach a minimum pricing guardrail under P06 when approving a fee or spread concession.

## 7 Post-Sanction Requirements

For the MSME Working Capital (CC/OD) product this section applies to Proprietorship, Partnership or LLP and Private limited company applicants. These requirements apply after sanction and before or during disbursement.

### 7.1 Margins and drawing power

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

**P03-7.1** The Bank shall apply a 25 percent margin on `eligible_stock_inr` and a 30 percent margin on `eligible_debtors_inr` under P04b-6.4.1.

**P03-7.2** The Bank shall exclude debtors beyond 90 days of ageing from `eligible_debtors_inr`.

**P03-7.3** The Bank shall compute `drawing_power_inr` under P04b after margins, ageing exclusions and deductions for `other_deductions_inr`.

**P03-7.4** The Bank shall restrict drawings to `drawing_power_inr` and shall recompute it at each stock-statement submission.

### 7.2 Security and collateral

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

**P03-7.5** The Bank shall obtain primary security by hypothecation of stock and book debts.

**P03-7.6** The Bank shall obtain collateral coverage of at least 1.00 times the sanctioned limit (bank policy), except where P03-7.7 applies.

**P03-7.7** The Bank shall waive the collateral requirement where `cgtmse_cover` = Yes and the CGTMSE cover is verified under P09 and approved under P07.

**P03-7.8** The Bank shall obtain independent valuation, legal opinion and insurance for mortgage-backed collateral and shall create and perfect the charge under P08 before disbursement or within the timeline recorded in the sanction.

**P03-7.9** The Bank shall retain the security documents and charge-registration records in the credit file under P09.

### 7.3 Stock audit and account monitoring

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

**P03-7.10** The Bank shall require a stock audit where the sanctioned limit exceeds INR 5,00,00,000 (5 crore) (bank policy), at the frequency recorded in the sanction.

**P03-7.11** The Bank shall monitor the account with the classification buckets and monitoring actions recorded in P01-7.8.

**P03-7.12** The Bank shall monitor `utilization_pct`, `peak_utilization_pct`, cheque returns, GST filing regularity, delinquency signals and early-warning triggers under P12.

**P03-7.13** The Bank shall review the limit where `utilization_pct` falls outside the band in the table in subsection 4.1 or where a ratio, conduct or security-value deterioration occurs.

### 7.4 Renewal, covenants and KYC

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

**P03-7.14** The Bank shall review and renew the working capital limit at least annually, and earlier on a risk trigger, with updated financials, stock statements and a conduct review.

**P03-7.15** The Bank shall include covenants for stock and book-debt statements, insurance, compliance certificates and routing of proportionate business through the Bank in the sanction.

**P03-7.16** The Bank shall complete the KYC and AML checks recorded in P09 before the first disbursement.

## 8 Exceptions and Approvals

For the MSME Working Capital (CC/OD) product this section applies to Proprietorship, Partnership or LLP and Private limited company applicants.

### 8.1 Sanction authority and exceptions

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants. Amount thresholds in this table include the stated limit.

| Authority | Maximum sanctioned limit |
|---|---|
| Branch | Up to INR 1,00,00,000 (1 crore) |
| Regional | Above INR 1,00,00,000 (1 crore) and up to INR 10,00,00,000 (10 crore) |
| Zonal | Above INR 10,00,00,000 (10 crore) and up to INR 25,00,00,000 (25 crore) |
| Head Office | Above INR 25,00,00,000 (25 crore) |

**P03-8.1** The Bank shall sanction within the authority table in this subsection and shall apply mandatory maker-checker under P07.

**P03-8.2** The Bank shall approve a deviation in margin, collateral coverage, assessment method applicability or a threshold relaxation at a level not lower than the sanctioning authority and higher where risk severity warrants, under P07.

**P03-8.3** The Bank shall record for each exception the clause deviated, the rationale, the mitigants, the validity period and the approver.

**P03-8.4** The Bank shall apply CGTMSE waivers under the scheme terms, P09 and P07.

**P03-8.5** The Bank shall apply the grade override requirements recorded in P01-8.5.

**P03-8.6** The Bank shall not waive a mandatory KYC, AML or regulatory requirement.

**P03-8.7** The Bank shall apply the prohibited-attribute restriction recorded in P01-8.6 to every decision and override.

## 9 Worked Examples

For the MSME Working Capital (CC/OD) product this section applies to Proprietorship, Partnership or LLP and Private limited company applicants. Each example lists inputs and results computed outside the corpus.

### 9.1 Turnover Method for a Proprietorship applicant

For the MSME Working Capital (CC/OD) product this example applies to Proprietorship applicants. The resulting `turnover_method_bank_limit_inr` is at most INR 5,00,00,000 (5 crore), so the Turnover Method applies.

**Inputs:** `projected_turnover_inr` INR 2,00,00,000 (2 crore).

**Results:** `turnover_method_wc_requirement_inr` INR 50,00,000 (50 lakh); `turnover_method_bank_limit_inr` INR 40,00,000 (40 lakh); `turnover_method_promoter_margin_inr` INR 10,00,000 (10 lakh). The bank limit and promoter margin sum to the working capital requirement.

### 9.2 MPBF Method II for a Partnership or LLP applicant

For the MSME Working Capital (CC/OD) product this example applies to Partnership or LLP applicants. The resulting `mpbf_method_ii_inr` exceeds INR 5,00,00,000 (5 crore), so MPBF Method II applies.

**Inputs:** `current_assets_inr` INR 9,00,00,000 (9 crore); `other_current_liabilities_inr` INR 1,00,00,000 (1 crore).

**Results:** 75 percent of `current_assets_inr` is INR 6,75,00,000 (6.75 crore); `mpbf_method_ii_inr` INR 5,75,00,000 (5.75 crore); `mpbf_method_i_inr` INR 6,00,00,000 (6 crore). MPBF Method II is the applicable figure and is lower than MPBF Method I.

## 10 Related Documents

For the MSME Working Capital (CC/OD) product this section applies to Proprietorship, Partnership or LLP and Private limited company applicants. The identifiers below are the only cross-references used by this policy.

- P01
- P04b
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

For the MSME Working Capital (CC/OD) product this section applies to Proprietorship, Partnership or LLP and Private limited company applicants. This table records the version of this policy.

| Version | Effective Date | Change Summary | Approved By |
|---|---|---|---|
| 1.0 | 2026-04-01 | MSME Working Capital policy rewritten for retrieval-based use | Head - MSME Credit Policy |
