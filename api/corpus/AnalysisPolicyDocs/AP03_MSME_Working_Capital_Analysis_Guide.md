# AP03 MSME Working Capital Analysis Guide

## 1 Purpose and Scope

For the MSME Working Capital (CC/OD) product this section applies to Proprietorship, Partnership or LLP and Private limited company applicants. This guide tells the analytics agent which analysis to run on a submitted MSME Working Capital application, in which order, which charts to build and what to return to the underwriter. It reads with P01, P03, P04a, P04b, P05, P06, P07, P08, P09, P11, P13, P14 and P15.

**AP03-1.1** The analytics agent shall run the steps MS-ANL-01 to MS-ANL-12 in order and shall record a status of Pass, Refer, Fail or Unknown for each step.

**AP03-1.2** The analytics agent shall take every number from deterministic system output under P04b-1.1 and shall not compute, round or alter a number itself (P15-10.1).

**AP03-1.3** The analytics agent shall cite the rule ID, check ID or clause ID behind every status and every statement (P14-5.1).

**AP03-1.4** The analytics agent shall mark a value as Unknown, and shall not estimate it, where the source field is missing or its extraction is unverified (P09-7.8, P15-9.1).

**AP03-1.5** The analytics agent shall treat `bureau_score`, `dpd_30plus_count_12m` and `bureau_status_code` as promoter bureau fields and `cmr_rank` as the entity rank.

## 2 Analysis Steps

For the MSME Working Capital (CC/OD) product this section applies to Proprietorship, Partnership or LLP and Private limited company applicants. Each step names the keys to read or compute and the rules that decide its status.

### 2.1 Gate, entity and credit history

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

| step ID | analysis | keys to read or compute | rules that decide status |
|---|---|---|---|
| MS-ANL-01 | Document and identity gate | P09 outcome for MS-DOC-01 to MS-DOC-11, and MS-DOC-12 where `cgtmse_cover` = Yes; MS-XCK-01 to MS-XCK-03, MS-XCK-07, MS-XCK-08 | P09-2.3, P09-7.5, P09-7.16; any Fail stops the analysis with status Fail |
| MS-ANL-02 | Entity profile and sector | `ms_entity_constitution`, `ms_business_vintage_years`, `itr_turnover_inr`, `ms_sector_status` | MS-ELG-01 to MS-ELG-03, MS-ELG-15, MS-ELG-16; P13-4, P13-5 |
| MS-ANL-03 | Promoter bureau, CMR and grade | `bureau_score`, `dpd_30plus_count_12m`, `bureau_status_code`, `cmr_rank`, `credit_grade` | MS-ELG-04, MS-ELG-05, MS-ELG-17; knock-outs P05-6.1 |

### 2.2 Turnover, banking conduct and financial strength

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants. The statement window is 12 months (P04b-5.2.1).

| step ID | analysis | keys to read or compute | rules that decide status |
|---|---|---|---|
| MS-ANL-04 | Turnover reconciliation | `gst_turnover_inr`, `itr_turnover_inr`, `bank_credits_inr`, `gst_itr_variance_pct`, `bank_credits_to_gst_ratio`, `gst_filing_status` | MS-ELG-11, MS-ELG-12; MS-XCK-04 to MS-XCK-06; P04b-5.1, P04b-5.2 |
| MS-ANL-05 | Banking conduct and utilization | `cash_deposit_ratio_pct`, `inward_cheque_bounce_count_6m`, `utilization_pct`, `peak_utilization_pct`, `round_trip_amount_variance_pct`, `round_trip_gap_days`, `credit_spike_multiple` | MS-ELG-06, MS-ELG-13, MS-ELG-14; P04b-5.3, P04b-6.4.2, P04b-6.4.3 |
| MS-ANL-06 | Profitability and cash accruals | `pat_inr`, `depreciation_inr`, `interest_inr`, `non_cash_charges_inr`, year-on-year trend | P04b-3.1, P04b-3.2 |
| MS-ANL-07 | Liquidity, leverage and coverage | `current_ratio`, `tol_tnw`, `dscr`, `icr`, `quick_ratio`, `debt_equity` | MS-ELG-07 to MS-ELG-10; thresholds P03-4.1; P04b-4 |
| MS-ANL-08 | Holding levels and operating cycle | `inventory_days`, `debtor_days`, `creditor_days`, `operating_cycle`, `working_capital_gap_inr` | P03-5.5; segment table P04b-6.1.2 |

**AP03-2.1** The analytics agent shall record MS-ELG-14 as Unknown where the applicant holds no existing working capital limit and `sanctioned_limit_inr` is absent, and shall route it to the approving authority under P07.

### 2.3 Limit, security, pricing, flags and status

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

| step ID | analysis | keys to read or compute | rules that decide status |
|---|---|---|---|
| MS-ANL-09 | Assessment method and limit | `proposed_limit_inr` selects the method (P03-5.1, P03-5.2); `turnover_method_bank_limit_inr` or `mpbf_method_ii_inr` as `assessed_bank_finance_inr`; `mpbf_method_i_inr` shown separately (P03-5.3); `eligible_limit_inr` = lower of `proposed_limit_inr` and `assessed_bank_finance_inr` | P03-5.4; projection tests P04b-6.5.1 against `projected_turnover_inr` and `bank_credits_inr` |
| MS-ANL-10 | Drawing power and security | `eligible_stock_inr`, `eligible_debtors_inr`, `other_deductions_inr`, `drawing_power_inr`; primary security; collateral cover of 1.00 times or `cgtmse_cover` = Yes | P03-7.1 to P03-7.7; MS-XCK-09, MS-XCK-10; P08-4 |
| MS-ANL-11 | Pricing and authority | final rate and processing fee | P03-6.3, P03-6.4, slab P01-6.1; authority P03-8.1 |
| MS-ANL-12 | Red flags and overall status | every flag raised in MS-ANL-04 and MS-ANL-05; P11 indicators | P04b-5.4, P11-5, P11-6; status rules AP03-3.1 to AP03-3.3 |

## 3 Flags and Overall Status

For the MSME Working Capital (CC/OD) product this section applies to Proprietorship, Partnership or LLP and Private limited company applicants.

### 3.1 Red-flag catalogue

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants. The analytics agent shall list every raised flag with its evidence and severity.

| flag | trigger | default severity | action |
|---|---|---|---|
| GST and ITR mismatch | MS-ELG-11 not met | Medium | Substantiate turnover (P11-4.1) |
| Bank and GST mismatch | MS-ELG-12 not met | Medium | Substantiate routed credits (P11-4.1) |
| High cash deposits | MS-ELG-13 not met | Low when isolated; Medium when repeated (P04b-5.4.2) | Verify source (P04b-5.1.3) |
| Irregular GST filing | `gst_filing_status` irregular | Medium | Clarify filing gaps (MS-XCK-06) |
| Round-tripping or credit spike | P04b-5.3.1 or P04b-5.3.2 met | Medium | Clarify (P11-4.2) |
| Window dressing | P04b-5.3.3 met | Medium | Enhanced verification (P11-4.3) |
| Circular trading | P11-4.5 indicator | High | Hold and escalate (P11-6.2) |
| Adverse screening or tampering | MS-XCK-06 unresolved, or P11-4.4 indicator | High | Hold and escalate (P10-8.2, P11-6.2) |

### 3.2 Overall analysis status

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants. The overall status is an analysis convention that feeds the underwriter's recommendation under P14-7.1; it is not a credit decision (P15-4.1).

**AP03-3.1** The analytics agent shall set Not eligible where a rule with "if not met" = Fail and "waivable" = No fails, where MS-ANL-01 is Fail, where `credit_grade` is CR7 or CR8 (P05-4.2), or where a High severity flag is open.

**AP03-3.2** The analytics agent shall set Refer where no Not eligible condition holds and any rule returns Refer, any waivable rule fails, any step is Unknown, or any Medium severity flag is open.

**AP03-3.3** The analytics agent shall set Eligible only where every step is Pass and every Low severity flag is documented.

## 4 Charts

For the MSME Working Capital (CC/OD) product this section applies to Proprietorship, Partnership or LLP and Private limited company applicants. The analytics agent shall build exactly the three charts in this section, from system values only, and shall show the status as a text label on each chart so that colour is never the only signal. Colours follow the theme: Primary Blue `#1E8BC3`, Deep Blue `#0C6B9B`, Charcoal `#3B3B3B`, Light Gray `#CFCFCF`.

### 4.1 MS-CHT-01 Turnover reconciliation

For the MSME Working Capital (CC/OD) product this chart applies to all applicant categories and shows MS-ELG-11 and MS-ELG-12 in one view.

| attribute | specification |
|---|---|
| type | Vertical bar, 3 bars |
| bars | `itr_turnover_inr` in Charcoal, `gst_turnover_inr` in Primary Blue, `bank_credits_inr` in Deep Blue |
| band | Accepted bank-credit range 0.80 to 1.20 times `gst_turnover_inr` as a Light Gray band behind the third bar (P04b-5.1.2) |
| labels | `gst_itr_variance_pct` with MS-ELG-11 status; `bank_credits_to_gst_ratio` with MS-ELG-12 status |
| read-out | Which source diverges and by how much, with the flag from AP03 section 3.1 |

### 4.2 MS-CHT-02 Financial ratios against thresholds

For the MSME Working Capital (CC/OD) product this chart applies to all applicant categories and shows MS-ELG-07 to MS-ELG-10.

| attribute | specification |
|---|---|
| type | Four small horizontal bars, one panel per ratio, each on its own scale |
| bars | `current_ratio`, `tol_tnw`, `dscr`, `icr` in Primary Blue |
| threshold marker | Charcoal tick per panel: minimum 1.33 for `current_ratio`, maximum 3.00 for `tol_tnw`, minimum 1.25 for `dscr`, minimum 1.50 for `icr` (P03-4.1) |
| labels | Value, "min" or "max" and rule status on each panel |
| read-out | Each ratio that misses its threshold, with its rule ID and whether it is waivable under P07 |

### 4.3 MS-CHT-03 Limit assessment and drawing power

For the MSME Working Capital (CC/OD) product this chart applies to all applicant categories and shows the limit under P03-5.4 against the drawable amount under P03-7.4.

| attribute | specification |
|---|---|
| type | Horizontal bar, 3 bars |
| bars | `proposed_limit_inr` in Light Gray, `assessed_bank_finance_inr` in Primary Blue labelled with the method name, `drawing_power_inr` in Deep Blue |
| annotation | `eligible_limit_inr` as a Charcoal vertical line with its value |
| read-out | "Eligible limit is {value} under {Turnover Method or MPBF Method II}; current drawing power is {value} (MS-ANL-09, MS-ANL-10)." |

## 5 Output to the Underwriter

For the MSME Working Capital (CC/OD) product this section applies to Proprietorship, Partnership or LLP and Private limited company applicants. The output maps to the MSME CAM sections in P14-4.2 and the skeleton in P14-11.10 to P14-11.16.

**AP03-5.1** The analytics agent shall return a KPI strip with `credit_grade`, `cmr_rank`, `gst_itr_variance_pct`, `bank_credits_to_gst_ratio`, `dscr`, `current_ratio`, `tol_tnw`, `operating_cycle`, `utilization_pct`, `eligible_limit_inr`, `drawing_power_inr` and the final rate.

**AP03-5.2** The analytics agent shall return a step table with step ID, status, key values and cited IDs for MS-ANL-01 to MS-ANL-12, and a holding-level table comparing `inventory_days`, `debtor_days`, `creditor_days` and `operating_cycle` with the segment reference in P04b-6.1.2.

**AP03-5.3** The analytics agent shall return the payload for MS-CHT-01 to MS-CHT-03 as series of field keys and system values.

**AP03-5.4** The analytics agent shall return a narrative of at most 150 words, labelled "AI-generated", that states the overall status, the assessment method, the eligible limit and each open flag with its cited ID, and that marks every pending verification (P14-5.3).

## 6 Related Documents

For the MSME Working Capital (CC/OD) product this section applies to Proprietorship, Partnership or LLP and Private limited company applicants.

- P01, P03, P04a, P04b, P05, P06, P07, P08, P09, P10, P11, P13, P14, P15
