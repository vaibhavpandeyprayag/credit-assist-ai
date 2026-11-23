# P09 Document Checklist and Verification SOP

## 1 Purpose and Scope

For the Home Loan, Personal Loan and MSME Working Capital (CC/OD) products this section applies to every applicant category. This SOP defines document outcomes, accepted formats, required documents, fields to extract, external data fields, cross-verification checks and document validity rules. It shall be read with P01, P02, P03, P04a, P04b, P07, P08, P11 and P15.

**P09-1.1** The Bank shall collect, verify and record every document listed in section 3 before the case is placed for a credit decision.

**P09-1.2** The Bank shall use each field key defined in sections 4 and 5 in the rules, checks and metrics that reference it.

## 2 Outcome Definitions and Conventions

For the Home Loan, Personal Loan and MSME Working Capital (CC/OD) products this section applies to every applicant category and to every document in section 3.

| outcome | definition |
|---|---|
| Pass | The document is present, legible, unaltered, within its recency limit, and every extracted field is verified. |
| Refer | The document is present but a cross-verification check in section 6 falls outside its tolerance and manual review is required. |
| Fail | A mandatory document is absent, illegible, altered, expired, or a section 6 check returns Fail. |
| Unknown | A required field cannot be obtained, or a low-confidence extraction remains unresolved. |

**P09-2.1** The Bank shall accept original sighting, certified copy, digitally signed PDF and verified electronic statement from an authenticated source as the accepted formats.

**P09-2.2** The Bank shall reject a file larger than 10 MB per file (bank policy) and shall require re-submission in an accepted format.

**P09-2.3** The Bank shall record one outcome from this section for every document listed in section 3.

**P09-2.4** The Bank shall treat a document that is illegible or altered as Fail and shall not use it for a decision.

## 3 Required Documents

For the Home Loan, Personal Loan and MSME Working Capital (CC/OD) products this section applies to every applicant category. Every document in a row is mandatory for the category named in that row. A row with a condition applies only when the stated comparison on a field from the product policy is true.

### 3.1 Home Loan

For the Home Loan product this subsection applies to Salaried, Self-employed professional and Self-employed non-professional applicants.

| document ID | document | required for category | recency or validity | condition |
|---|---|---|---|---|
| HL-DOC-01 | Identity and address proof (OVD) | All categories | Valid on verification date | — |
| HL-DOC-02 | PAN card or Form 60 | All categories | Valid on verification date | — |
| HL-DOC-03 | Photographs | All categories | Captured at application date | — |
| HL-DOC-04 | Salary slips | Salaried | Within 3 months of application date (bank policy) | — |
| HL-DOC-05 | Employment proof | Salaried | Current employment | — |
| HL-DOC-06 | Income tax returns and financial statements | Self-employed professional; Self-employed non-professional | Latest completed assessment year and financial year | — |
| HL-DOC-07 | Bank statements | All categories | 6 months for Salaried; 12 months for self-employed categories | — |
| HL-DOC-08 | Property title documents | All categories | Valid on verification date | — |
| HL-DOC-09 | Sale agreement | All categories | Executed for the proposed property | — |

### 3.2 Personal Loan

For the Personal Loan product this subsection applies to Salaried applicants.

| document ID | document | required for category | recency or validity | condition |
|---|---|---|---|---|
| PL-DOC-01 | Identity and address proof (OVD) | Salaried | Valid on verification date | — |
| PL-DOC-02 | PAN card or Form 60 | Salaried | Valid on verification date | — |
| PL-DOC-03 | Photographs | Salaried | Captured at application date | — |
| PL-DOC-04 | Salary slips | Salaried | Within 3 months of application date (bank policy) | — |
| PL-DOC-05 | Employment proof and employer ID | Salaried | Current employment | — |
| PL-DOC-06 | Bank statements | Salaried | 6 months | — |
| PL-DOC-07 | Bureau consent | Salaried | Signed at application date | — |
| PL-DOC-08 | Signed declaration | Salaried | Signed at application date | — |

### 3.3 MSME Working Capital

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

| document ID | document | required for category | recency or validity | condition |
|---|---|---|---|---|
| MS-DOC-01 | Promoter identity and address proof (OVD) | All categories | Valid on verification date | — |
| MS-DOC-02 | Entity identity and address proof (OVD) | Partnership or LLP; Private limited company | Valid on verification date | — |
| MS-DOC-03 | PAN of entity and promoters | All categories | Valid on verification date | — |
| MS-DOC-04 | Udyam registration and constitution documents | All categories | Valid on verification date | — |
| MS-DOC-05 | GST returns | All categories | Latest filed return period | — |
| MS-DOC-06 | Income tax returns | All categories | Latest completed assessment year | — |
| MS-DOC-07 | Financial statements | All categories | Latest completed financial year | — |
| MS-DOC-08 | Projections | All categories | Prepared for the proposed facility | — |
| MS-DOC-09 | Bank statements | All categories | 12 months | — |
| MS-DOC-10 | Stock and book-debt statement | All categories | Current position at application date | — |
| MS-DOC-11 | Security documents | All categories | Executed for the proposed facility | — |
| MS-DOC-12 | CGTMSE documents | All categories | Current scheme version | `cgtmse_cover` = yes |

## 4 Fields to Extract

For the Home Loan, Personal Loan and MSME Working Capital (CC/OD) products this section applies to every applicant category. Each field key is defined once and is read from the named document.

### 4.1 HL-DOC-01 Identity and address proof

For the Home Loan product this subsection applies to all applicant categories.

| field key | description | type and format | purpose |
|---|---|---|---|
| `hl_ovd_name` | Name on OVD | Text | Name check |
| `hl_ovd_date_of_birth` | Date of birth on OVD | Date (DD-MM-YYYY) | DOB check |
| `hl_ovd_address` | Address on OVD | Text | Address check |
| `hl_ovd_valid_until` | OVD expiry date | Date (DD-MM-YYYY) | Validity rule |

### 4.2 HL-DOC-02 PAN card or Form 60

For the Home Loan product this subsection applies to all applicant categories.

| field key | description | type and format | purpose |
|---|---|---|---|
| `hl_pan_number` | PAN | 10-character alphanumeric | PAN check |
| `hl_pan_name` | Name on PAN | Text | Name check |
| `hl_pan_date_of_birth` | Date of birth on PAN | Date (DD-MM-YYYY) | DOB check |
| `hl_form60_reference` | Form 60 reference | Text | PAN alternative |

### 4.3 HL-DOC-03 Photographs

For the Home Loan product this subsection applies to all applicant categories.

| field key | description | type and format | purpose |
|---|---|---|---|
| `hl_photo_match_result` | Face match outcome | Pass or Fail | Identity check |

### 4.4 HL-DOC-04 Salary slips

For the Home Loan product this subsection applies to Salaried applicants.

| field key | description | type and format | purpose |
|---|---|---|---|
| `gross_fixed_monthly_pay_inr` | Gross fixed monthly pay | INR, 2 decimals | Income computation |
| `variable_pay_monthly_inr` | Average monthly variable pay | INR, 2 decimals | Income computation |
| `hl_employer_name` | Employer name on slip | Text | Employment check |
| `hl_salary_slip_month` | Salary slip month | Month and year | Recency check |

### 4.5 HL-DOC-05 Employment proof

For the Home Loan product this subsection applies to Salaried applicants.

| field key | description | type and format | purpose |
|---|---|---|---|
| `hl_employment_employer_name` | Employer name on proof | Text | Employment check |
| `hl_employment_designation` | Designation on proof | Text | Profile check |
| `hl_employment_joining_date` | Joining date | Date (DD-MM-YYYY) | Experience check |

### 4.6 HL-DOC-06 Income tax returns and financial statements

For the Home Loan product this subsection applies to Self-employed professional and Self-employed non-professional applicants.

| field key | description | type and format | purpose |
|---|---|---|---|
| `itr_profit_inr` | Profit declared in ITR | INR, 2 decimals | Income computation |
| `depreciation_inr` | Depreciation claimed | INR, 2 decimals | Income adjustment |
| `interest_inr` | Interest expense claimed | INR, 2 decimals | Income adjustment |
| `itr_name` | Name on ITR | Text | Name check |
| `itr_address` | Address on ITR | Text | Address check |
| `itr_assessment_year` | Assessment year | AY YYYY-YY | Recency check |
| `rental_income_monthly_inr` | Rental income declared | INR, 2 decimals | Income computation |
| `other_income_monthly_inr` | Other income declared | INR, 2 decimals | Income computation |

### 4.7 HL-DOC-07 Bank statements

For the Home Loan product this subsection applies to all applicant categories.

| field key | description | type and format | purpose |
|---|---|---|---|
| `salary_credit_inr` | Monthly salary credit | INR, 2 decimals | Salary consistency |
| `average_salary_credit_inr` | Average monthly salary credit | INR, 2 decimals | Salary consistency |
| `daily_closing_balance_inr` | Daily closing balance | INR, 2 decimals | Average balance |
| `number_of_days` | Days in statement window | Integer | Average balance |
| `inflow_inr` | Matched inflow amount | INR, 2 decimals | Round-trip check |
| `outflow_inr` | Matched outflow amount | INR, 2 decimals | Round-trip check |
| `inflow_date` | Matched inflow date | Date (DD-MM-YYYY) | Round-trip check |
| `outflow_date` | Matched outflow date | Date (DD-MM-YYYY) | Round-trip check |
| `last_30_day_credits_inr` | Credits in last 30 days | INR, 2 decimals | Credit spike check |
| `monthly_average_credits_inr` | Monthly average credits | INR, 2 decimals | Credit spike check |
| `detected_debit_inr` | Recurring debit detected | INR, 2 decimals | EMI detection |
| `declared_emi_inr` | EMI declared by applicant | INR, 2 decimals | EMI detection |
| `detected_emi_inr` | Recurring debit accepted as EMI | INR, 2 decimals | Obligation computation |
| `hl_bounce_count` | Return instances in window | Integer | Conduct check |

### 4.8 HL-DOC-08 Property title documents

For the Home Loan product this subsection applies to all applicant categories.

| field key | description | type and format | purpose |
|---|---|---|---|
| `hl_title_status` | Title status | Clear or encumbered | Property check |
| `hl_plan_approval_status` | Building plan approval | Yes or No | Property check |

### 4.9 HL-DOC-09 Sale agreement

For the Home Loan product this subsection applies to all applicant categories.

| field key | description | type and format | purpose |
|---|---|---|---|
| `agreement_value_inr` | Agreement value | INR, 2 decimals | LTV computation |
| `hl_agreement_date` | Agreement date | Date (DD-MM-YYYY) | Recency check |
| `hl_property_address` | Property address | Text | Property check |

### 4.10 PL-DOC-01 Identity and address proof

For the Personal Loan product this subsection applies to Salaried applicants.

| field key | description | type and format | purpose |
|---|---|---|---|
| `pl_ovd_name` | Name on OVD | Text | Name check |
| `pl_ovd_date_of_birth` | Date of birth on OVD | Date (DD-MM-YYYY) | DOB check |
| `pl_ovd_address` | Address on OVD | Text | Address check |
| `pl_ovd_valid_until` | OVD expiry date | Date (DD-MM-YYYY) | Validity rule |

### 4.11 PL-DOC-02 PAN card or Form 60

For the Personal Loan product this subsection applies to Salaried applicants.

| field key | description | type and format | purpose |
|---|---|---|---|
| `pl_pan_number` | PAN | 10-character alphanumeric | PAN check |
| `pl_pan_name` | Name on PAN | Text | Name check |
| `pl_pan_date_of_birth` | Date of birth on PAN | Date (DD-MM-YYYY) | DOB check |
| `pl_form60_reference` | Form 60 reference | Text | PAN alternative |

### 4.12 PL-DOC-03 Photographs

For the Personal Loan product this subsection applies to Salaried applicants.

| field key | description | type and format | purpose |
|---|---|---|---|
| `pl_photo_match_result` | Face match outcome | Pass or Fail | Identity check |

### 4.13 PL-DOC-04 Salary slips

For the Personal Loan product this subsection applies to Salaried applicants. The income fields `gross_fixed_monthly_pay_inr` and `variable_pay_monthly_inr` defined under HL-DOC-04 are read from this document for the Personal Loan product.

| field key | description | type and format | purpose |
|---|---|---|---|
| `pl_employer_name` | Employer name on slip | Text | Employment check |
| `pl_salary_slip_month` | Salary slip month | Month and year | Recency check |

### 4.14 PL-DOC-05 Employment proof and employer ID

For the Personal Loan product this subsection applies to Salaried applicants.

| field key | description | type and format | purpose |
|---|---|---|---|
| `pl_employment_employer_name` | Employer name on proof | Text | Employment check |
| `pl_employment_designation` | Designation on proof | Text | Profile check |
| `pl_employer_category_code` | Employer category on ID | Govt/PSU, Corp A, Corp B or Corp C | Employer category check |

### 4.15 PL-DOC-06 Bank statements

For the Personal Loan product this subsection applies to Salaried applicants. The statement metrics defined under HL-DOC-07 are read from this document for the Personal Loan product.

| field key | description | type and format | purpose |
|---|---|---|---|
| `pl_bounce_count` | Return instances in window | Integer | Conduct check |
| `pl_statement_months` | Months covered by statement | Integer | Recency check |

### 4.16 PL-DOC-07 Bureau consent

For the Personal Loan product this subsection applies to Salaried applicants.

| field key | description | type and format | purpose |
|---|---|---|---|
| `bureau_consent_status` | Signed consent present | Yes or No | Bureau data check |

### 4.17 PL-DOC-08 Signed declaration

For the Personal Loan product this subsection applies to Salaried applicants.

| field key | description | type and format | purpose |
|---|---|---|---|
| `application_declaration_status` | Signed declaration present | Yes or No | Application check |

### 4.18 MS-DOC-01 Promoter identity and address proof

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

| field key | description | type and format | purpose |
|---|---|---|---|
| `ms_promoter_ovd_name` | Promoter name on OVD | Text | Name check |
| `ms_promoter_ovd_date_of_birth` | Promoter date of birth on OVD | Date (DD-MM-YYYY) | DOB check |
| `ms_promoter_ovd_address` | Promoter address on OVD | Text | Address check |
| `ms_promoter_ovd_valid_until` | OVD expiry date | Date (DD-MM-YYYY) | Validity rule |

### 4.19 MS-DOC-02 Entity identity and address proof

For the MSME Working Capital (CC/OD) product this subsection applies to Partnership or LLP and Private limited company applicants.

| field key | description | type and format | purpose |
|---|---|---|---|
| `ms_entity_name` | Entity name on OVD | Text | Entity check |
| `ms_entity_registration_number` | Entity registration number | Text | Entity check |
| `ms_entity_constitution` | Constitution type | Proprietorship, Partnership, LLP or Private limited company | Constitution check |
| `ms_entity_ovd_valid_until` | OVD expiry date | Date (DD-MM-YYYY) | Validity rule |

### 4.20 MS-DOC-03 PAN of entity and promoters

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

| field key | description | type and format | purpose |
|---|---|---|---|
| `ms_pan_number` | Entity PAN | 10-character alphanumeric | PAN check |
| `ms_promoter_pan_number` | Promoter PAN | 10-character alphanumeric | PAN check |
| `ms_pan_name` | Name on PAN | Text | Name check |

### 4.21 MS-DOC-04 Udyam registration and constitution documents

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

| field key | description | type and format | purpose |
|---|---|---|---|
| `ms_udyam_number` | Udyam registration number | Text | MSME status check |
| `ms_constitution_document_type` | Constitution document | Partnership deed, LLP agreement, MoA or AoA | Constitution check |
| `ms_constitution_date` | Constitution date | Date (DD-MM-YYYY) | Vintage check |

### 4.22 MS-DOC-05 GST returns

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

| field key | description | type and format | purpose |
|---|---|---|---|
| `gst_turnover_inr` | Turnover declared in GST returns | INR, 2 decimals | Turnover reconciliation |
| `gst_return_period` | Return period | Month and year | Recency check |
| `gst_taxpayer_name` | Taxpayer name on return | Text | Name check |

### 4.23 MS-DOC-06 Income tax returns

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

| field key | description | type and format | purpose |
|---|---|---|---|
| `itr_turnover_inr` | Turnover declared in ITR | INR, 2 decimals | Turnover reconciliation |
| `ms_itr_name` | Name on ITR | Text | Name check |
| `ms_itr_assessment_year` | Assessment year | AY YYYY-YY | Recency check |

### 4.24 MS-DOC-07 Financial statements

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

| field key | description | type and format | purpose |
|---|---|---|---|
| `current_assets_inr` | Current assets total | INR, 2 decimals | MPBF and ratios |
| `current_liabilities_inr` | Current liabilities total | INR, 2 decimals | Ratios |
| `other_current_liabilities_inr` | Other current liabilities | INR, 2 decimals | MPBF |
| `inventory_inr` | Inventory closing balance | INR, 2 decimals | DP and holding levels |
| `debtors_inr` | Debtors closing balance | INR, 2 decimals | DP and holding levels |
| `creditors_inr` | Creditors closing balance | INR, 2 decimals | Holding levels |
| `sales_inr` | Sales for the year | INR, 2 decimals | Debtor days |
| `cogs_inr` | Cost of goods sold | INR, 2 decimals | Inventory and creditor days |
| `pat_inr` | Profit after tax | INR, 2 decimals | DSCR |
| `ebit_inr` | Earnings before interest and tax | INR, 2 decimals | Interest cover |
| `tangible_net_worth_inr` | Tangible net worth | INR, 2 decimals | Leverage ratios |
| `total_outside_liabilities_inr` | Total outside liabilities | INR, 2 decimals | Leverage ratios |
| `total_debt_inr` | Total debt | INR, 2 decimals | Debt-equity ratio |
| `non_cash_charges_inr` | Non-cash charges | INR, 2 decimals | Cash accruals |
| `principal_repayment_inr` | Principal repayment due | INR, 2 decimals | DSCR |
| `interest_obligation_inr` | Interest obligation due | INR, 2 decimals | DSCR and interest cover |
| `lease_rentals_inr` | Lease rentals due | INR, 2 decimals | DSCR |
| `ms_financial_year` | Financial year of statements | FY YYYY-YY | Recency check |

### 4.25 MS-DOC-08 Projections

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

| field key | description | type and format | purpose |
|---|---|---|---|
| `projected_turnover_inr` | Projected annual turnover | INR, 2 decimals | Turnover Method |
| `projection_year` | Projection year | FY YYYY-YY | Recency check |

### 4.26 MS-DOC-09 Bank statements

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants. The transaction-pattern metrics defined in P04a are read from this document for the MSME Working Capital product.

| field key | description | type and format | purpose |
|---|---|---|---|
| `bank_credits_inr` | Routed bank credits | INR, 2 decimals | Turnover reconciliation |
| `cash_deposits_inr` | Cash deposits in window | INR, 2 decimals | Cash deposit ratio |
| `total_credits_inr` | Total credits in window | INR, 2 decimals | Cash deposit ratio |
| `average_utilized_limit_inr` | Average utilized limit | INR, 2 decimals | Utilization |
| `peak_utilized_limit_inr` | Peak utilized limit | INR, 2 decimals | Peak utilization |
| `sanctioned_limit_inr` | Existing sanctioned limit | INR, 2 decimals | Utilization |
| `inward_cheque_bounce_event` | Inward cheque return event | Event record | Conduct count |

### 4.27 MS-DOC-10 Stock and book-debt statement

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

| field key | description | type and format | purpose |
|---|---|---|---|
| `eligible_stock_inr` | Paid stock after exclusions | INR, 2 decimals | Drawing power |
| `eligible_debtors_inr` | Debtors within 90 days ageing | INR, 2 decimals | Drawing power |
| `other_deductions_inr` | Creditor and set-off deductions | INR, 2 decimals | Drawing power |
| `stock_statement_date` | Statement date | Date (DD-MM-YYYY) | Recency check |

### 4.28 MS-DOC-11 Security documents

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

| field key | description | type and format | purpose |
|---|---|---|---|
| `security_document_type` | Security instrument executed | Hypothecation, pledge or guarantee | Security check |
| `security_charge_status` | Charge registration status | Registered or pending | Security check |

### 4.29 MS-DOC-12 CGTMSE documents

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

| field key | description | type and format | purpose |
|---|---|---|---|
| `cgtmse_cover_reference` | CGTMSE cover reference | Text | Cover check |
| `cgtmse_eligibility_status` | Scheme eligibility outcome | Pass or Fail | Cover check |

### 4.30 Independent valuation report

For the Home Loan product this subsection applies to Salaried, Self-employed professional and Self-employed non-professional applicants. The requirement for this document is recorded in the product policy section for post-sanction requirements.

| field key | description | type and format | purpose |
|---|---|---|---|
| `valuer_value_inr` | Valuer assessed market value | INR, 2 decimals | LTV computation |

## 5 External Data Fields

For the Home Loan, Personal Loan and MSME Working Capital (CC/OD) products this section applies to every applicant category. The Bank shall obtain these fields from the named source and shall not restate them in the product policies.

| field key | source | description |
|---|---|---|
| `bureau_pan` | Credit bureau | PAN on the bureau record |
| `bureau_name` | Credit bureau | Name on the bureau record |
| `bureau_score` | Credit bureau | Applicant credit score |
| `bureau_emi_inr` | Credit bureau | Monthly EMI on the bureau record |
| `credit_card_outstanding_inr` | Credit bureau | Credit card outstanding |
| `dpd_30plus_count_12m` | Credit bureau | Count of 30+ DPD months in 12 months |
| `bureau_status_code` | Credit bureau | Written-off, settled or suit-filed status |
| `cmr_rank` | CIBIL MSME Rank | MSME rank from 1 to 10 |
| `gst_filing_status` | GST portal | Return filing regularity |
| `entity_registry_record` | Company or Udyam registry | Constitution and ownership record |
| `adverse_media_result` | Screening provider | Sanctions and adverse-media match outcome |

## 6 Cross-Verification Checks

For the Home Loan, Personal Loan and MSME Working Capital (CC/OD) products this section applies to every applicant category. Each check compares defined keys and returns Pass, Refer or Fail.

### 6.1 Home Loan checks

For the Home Loan product this subsection applies to Salaried, Self-employed professional and Self-employed non-professional applicants.

| check ID | fields compared | tolerance | if mismatch |
|---|---|---|---|
| HL-XCK-01 | `hl_ovd_name`, `hl_pan_name`, `itr_name`, `bureau_name` | Minor spelling or initial differences with evidence; material difference is a mismatch | Refer |
| HL-XCK-02 | `hl_ovd_date_of_birth`, `hl_pan_date_of_birth` | Exact match | Fail |
| HL-XCK-03 | `hl_pan_number`, `bureau_pan` | Exact match | Fail |
| HL-XCK-04 | `hl_ovd_address`, `itr_address` | Exact match, or current address evidenced | Refer |
| HL-XCK-05 | `hl_employer_name`, `hl_employment_employer_name` | Exact match | Refer |
| HL-XCK-06 | `hl_photo_match_result` | Pass | Fail |
| HL-XCK-07 | `gross_fixed_monthly_pay_inr`, `average_salary_credit_inr` | Plus or minus 10.00 percent | Refer |
| HL-XCK-08 | `agreement_value_inr`, `valuer_value_inr` | LTV slab in P01 governs | Refer |
| HL-XCK-09 | `hl_title_status`, `hl_plan_approval_status` | Clear title and Yes | Fail |

### 6.2 Personal Loan checks

For the Personal Loan product this subsection applies to Salaried applicants.

| check ID | fields compared | tolerance | if mismatch |
|---|---|---|---|
| PL-XCK-01 | `pl_ovd_name`, `pl_pan_name`, `bureau_name` | Minor spelling or initial differences with evidence; material difference is a mismatch | Refer |
| PL-XCK-02 | `pl_ovd_date_of_birth`, `pl_pan_date_of_birth` | Exact match | Fail |
| PL-XCK-03 | `pl_pan_number`, `bureau_pan` | Exact match | Fail |
| PL-XCK-04 | `pl_ovd_address`, `bureau_name` | Current address evidenced | Refer |
| PL-XCK-05 | `pl_employer_name`, `pl_employment_employer_name` | Exact match | Refer |
| PL-XCK-06 | `pl_photo_match_result` | Pass | Fail |
| PL-XCK-07 | `bureau_consent_status`, `application_declaration_status` | Yes for both | Fail |
| PL-XCK-08 | `pl_employer_category_code`, `bureau_score` | Category score floor in P02 governs | Refer |

### 6.3 MSME Working Capital checks

For the MSME Working Capital (CC/OD) product this subsection applies to Proprietorship, Partnership or LLP and Private limited company applicants.

| check ID | fields compared | tolerance | if mismatch |
|---|---|---|---|
| MS-XCK-01 | `ms_entity_name`, `ms_pan_name`, `ms_itr_name`, `gst_taxpayer_name` | Exact match | Refer |
| MS-XCK-02 | `ms_promoter_ovd_name`, `ms_promoter_pan_number`, `entity_registry_record` | Exact match | Refer |
| MS-XCK-03 | `ms_pan_number`, `bureau_pan` | Exact match | Fail |
| MS-XCK-04 | `gst_turnover_inr`, `itr_turnover_inr` | Plus or minus 10.00 percent | Refer |
| MS-XCK-05 | `bank_credits_inr`, `gst_turnover_inr` | 0.80 times to 1.20 times | Refer |
| MS-XCK-06 | `gst_filing_status`, `adverse_media_result` | No unresolved adverse match | Refer |
| MS-XCK-07 | `ms_entity_constitution`, `entity_registry_record` | Exact match | Refer |
| MS-XCK-08 | `ms_udyam_number`, `entity_registry_record` | Exact match | Refer |
| MS-XCK-09 | `security_document_type`, `security_charge_status` | Registered | Refer |
| MS-XCK-10 | `cgtmse_cover_reference`, `cgtmse_eligibility_status` | Pass when `cgtmse_cover` = yes | Refer |

## 7 Document Validity Rules

For the Home Loan, Personal Loan and MSME Working Capital (CC/OD) products this section applies to every applicant category.

### 7.1 Recency, format and rejection

For all three products this subsection applies to every applicant category.

**P09-7.1** The Bank shall accept an OVD only when `hl_ovd_valid_until`, `pl_ovd_valid_until`, `ms_promoter_ovd_valid_until` or `ms_entity_ovd_valid_until` falls on or after the verification date.

**P09-7.2** The Bank shall accept salary slips only when `hl_salary_slip_month` or `pl_salary_slip_month` falls within 3 months of the application date.

**P09-7.3** The Bank shall accept a bank statement only when it covers 6 months for a Salaried applicant and 12 months for a self-employed or MSME applicant.

**P09-7.4** The Bank shall accept ITR and financial statements only for the latest completed assessment year and financial year recorded in `itr_assessment_year`, `ms_itr_assessment_year` or `ms_financial_year`.

**P09-7.5** The Bank shall return a Fail outcome for a document that is illegible, altered, expired or larger than 10 MB per file (bank policy).

### 7.2 Low-confidence extraction handling

For all three products this subsection applies to every applicant category.

**P09-7.6** The Bank shall flag a field captured by optical character recognition or model extraction with insufficient confidence and shall verify it against the source document before use.

**P09-7.7** The Bank shall re-obtain a document, or refer the case under P07, where the extracted field remains unverified or the source is illegible.

**P09-7.8** The Bank shall not use an unverified extracted value for a decision and shall record each verification correction in the case file.

### 7.3 Customer due diligence and KYC

For all three products this subsection applies to every applicant category and to every related party.

**P09-7.9** The Bank shall identify the applicant and related parties, verify the OVD and PAN, capture photographs and signatures, record the address and contact details, and record the purpose and nature of the proposed relationship.

**P09-7.10** The Bank shall perform face-to-face, video or authorized verification under the applicable KYC directions.

**P09-7.11** The Bank shall accept passport, driving licence, proof of possession of Aadhaar number, voter ID, NREGA job card and letter from the National Population Register as identity and address documents, subject to current validity.

**P09-7.12** The Bank shall treat Form 60 as the substitute for PAN where `hl_form60_reference`, `pl_form60_reference` or the promoter PAN record is absent, and shall record the reference.

**P09-7.13** The Bank shall perform periodic KYC updation and re-verification on a risk trigger.

### 7.4 Risk categorization, UBO and EDD

For all three products this subsection applies to every applicant category.

**P09-7.14** The Bank shall categorize the customer as Low, Medium or High risk from the profile, product, geography, channel, entity structure and adverse information, and shall record the categorization.

**P09-7.15** The Bank shall apply Standard CDD to a Low risk customer, Standard CDD with closer monitoring to a Medium risk customer, and EDD with senior oversight to a High risk customer.

**P09-7.16** The Bank shall identify and verify the ultimate beneficial owner of a non-individual entity from declarations, constitutional documents and `entity_registry_record`.

**P09-7.17** The Bank shall apply EDD where the ownership structure is opaque, the ultimate beneficial owner cannot be established, an adverse-media match requires disposition, or the source of funds is unexplained.

### 7.5 Screening and escalation

For all three products this subsection applies to every applicant category.

**P09-7.18** The Bank shall screen every applicant and related party against sanctions lists, watchlists and adverse-information sources and shall record `adverse_media_result`.

**P09-7.19** The Bank shall disposition a potential match with evidence and shall refer a true match or an unresolved concern under P07.

**P09-7.20** The Bank shall escalate a suspected suspicious transaction to the AML and compliance function for a Suspicious Transaction Report decision and shall not inform the customer of the escalation.

### 7.6 Exceptions and approvals

For all three products this subsection applies to every applicant category.

**P09-7.21** The Bank shall record a waiver or deferral of a document under P07 with a defined end date, a risk assessment, a compensating control and a follow-up action.

**P09-7.22** The Bank shall not waive a mandatory KYC or AML requirement and shall not disburse before the KYC and AML checks and approvals are complete.

## 8 Related Documents

For the Home Loan, Personal Loan and MSME Working Capital (CC/OD) products this section applies to every applicant category. The identifiers below are the only cross-references used by this SOP.

- P01
- P02
- P03
- P04a
- P04b
- P07
- P08
- P11
- P15

## 9 Version History

For the Home Loan, Personal Loan and MSME Working Capital (CC/OD) products this section applies to every applicant category. This table records the version of this SOP.

| Version | Effective Date | Change Summary | Approved By |
|---|---|---|---|
| 1.0 | 2026-04-01 | Document SOP rewritten for retrieval-based use | Head - Credit Operations |
