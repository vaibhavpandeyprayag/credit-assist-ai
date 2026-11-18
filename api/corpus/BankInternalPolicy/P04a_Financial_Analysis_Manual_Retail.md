# P04a Financial Analysis Manual - Retail

## P04a-1 Purpose
**P04a-1.1** This manual shall prescribe standardized methods for retail income computation, obligation assessment, eligibility metrics, and bank statement analysis for home loan and personal loan proposals.

## P04a-2 Scope
**P04a-2.1** This manual applies to `retail_home` and `retail_pl` cases at the financial analysis (FA) stage and must be used with P01, P02, P05, P06, and P09.

## P04a-3 Definitions
**P04a-3.1** "NMI" means Net Monthly Income considered for eligibility after applicable inclusions and exclusions.

**P04a-3.2** "FOIR" means the ratio of total fixed monthly obligations to eligible monthly income, expressed as a percentage.

**P04a-3.3** "ABB" means Average Bank Balance observed over the analysis period.

## P04a-4 Income Computation Rules
**P04a-4.1 Salaried (Fixed and Variable):** Fixed salary components shall be based on latest salary slips and bank credits with consistency checks. Variable pay may be averaged over 3 to 6 months where evidenced and included at 70% (bank policy).

**P04a-4.2 Self-Employed Professionals/Non-Professionals:** Income shall be assessed using ITR-based profits averaged over available years as per policy practice, with add-backs for depreciation and interest and application of haircuts as warranted by stability and documentation.

**P04a-4.3 Rental and Other Income:** Rental income may be included at 70% and other eligible income at 50% (bank policy), subject to proof and continuity.

**P04a-4.4 Salary Credit Consistency:** Salary credits in bank statements must be consistent within +/-10% tolerance (bank policy); unexplained deviations require clarification.

| Income Type | Treatment / Inclusion (bank policy) |
|---|---|
| Salaried fixed pay | Consider based on verified net/fixed components |
| Salaried variable pay | Average 3-6 months evidence; include at 70% |
| Rental income | Include at 70% with proof |
| Other eligible income | Include at 50% with proof |
| Self-employed (SEP/SENP) | ITR averaging with add-backs (depreciation, interest) and prudent haircuts |

Summary: Retail income must be evidenced, averaged where required, and haircut per policy before FOIR computation.

## P04a-5 Obligation Rules
**P04a-5.1** Existing obligations shall include bureau-reported EMIs and detected recurring EMIs from bank statements.

**P04a-5.2** Credit card obligation shall be taken as 5% of outstanding balance (bank policy) unless actual EMI/statement terms require higher treatment.

**P04a-5.3** Own-account transfers, loan disbursal credits, and reversals must be excluded from income; only genuine recurring credits may be considered.

## P04a-6 EMI, FOIR, and Eligibility Formulas
**P04a-6.1 EMI Formula:** For principal `P`, monthly interest rate `r`, and tenure `n` months, EMI = `P*r*(1+r)^n / ((1+r)^n - 1)`.

**P04a-6.2 FOIR:** FOIR (%) = (Total monthly obligations / Eligible monthly income) × 100.

**P04a-6.3 Max Eligible EMI:** Max EMI = (Eligible monthly income × Applicable FOIR cap %) - Existing obligations.

**P04a-6.4 Max Eligible Loan (Reverse EMI):** Max Loan = `EMI*r_inv_factor` derived from EMI formula rearranged for principal using applicable rate and tenure.

**P04a-6.5 LTV:** LTV (%) = (Proposed loan amount / Property value for LTV) × 100, where property value is lower of agreement value and valuer assessment per P01.

**P04a-6.6 Stress Test:** Affordability must be tested at rate +2.00% and income -10.00% (bank policy); stressed repayment capacity must remain acceptable per product norms.

## P04a-7 Bank Statement Rules
**P04a-7.1 Analysis Window:** Use 6 months for salaried and 12 months for self-employed/MSME-linked retail analysis where applicable (bank policy).

**P04a-7.2 Genuine Credits vs Exclusions:** Identify salary/business credits as genuine; exclude own-account transfers, loan proceeds, bounced/reversed entries, and non-recurring inflows unless substantiated.

**P04a-7.3 Cash Treatment:** Cash deposits may be considered only with corroboration; unexplained cash spikes must be flagged.

**P04a-7.4 EMI Detection and Bounces:** Detect recurring debit patterns as EMIs with matching tolerance of +/-5% where needed (bank policy parameter). Cheque/ECS/NACH bounces and return charges must be recorded and assessed.

**P04a-7.5 ABB and Conduct:** Compute ABB and review minimum balance breaches, return instances, and volatility. Round-tripping indicators (same amount within +/-2% moving in and out within 3 days) and credit spikes (last 30 days credits > 2 times monthly average) must be flagged (bank policy).

## P04a-8 Exceptions & Approvals
**P04a-8.1** Deviations from income inclusion, averaging period, or obligation treatment require documented rationale and approval per P07.

**P04a-8.2** Low-confidence extraction or unverifiable credits must be escalated for manual review; no LLM-computed numbers may be used for credit decisions (P15).

## P04a-9 Related Documents
- P01 Home Loan Scheme & Credit Policy
- P02 Personal Loan Scheme & Credit Policy
- P05 Credit Rating & Scorecard Methodology
- P06 Loan Pricing Policy
- P07 Delegation of Powers Matrix
- P09 Document Checklist & Verification SOP
- P15 AI Governance & Model Risk Policy

## P04a-10 Version History
| Version | Effective Date | Change Summary | Approved By |
|---:|---|---|---|
| 1.0 | 2026-04-01 | Initial release for Credit Assist AI PoC corpus | Head - Retail Credit Analytics |

Summary: Version 1.0 standardizes retail income, obligation, and bank statement analysis methods.

## P04a-11 Worked Examples
### Example 1 - Salaried Income Computation
**Inputs:** Gross fixed monthly pay INR 75000; average monthly variable pay INR 15000.
**Computation:** Variable pay inclusion at 70% = INR 15000 × 0.70 = INR 10500. Eligible monthly income = INR 75000 + INR 10500 = INR 85500.

### Example 2 - Self-Employed (SEP) Income Computation
**Inputs (2-year ITR basis):** Year 1 profit INR 1200000, depreciation INR 200000, interest INR 100000. Year 2 profit INR 1400000, depreciation INR 220000, interest INR 120000.
**Computation:** Adjusted Year 1 = INR 1200000 + INR 200000 + INR 100000 = INR 1500000. Adjusted Year 2 = INR 1400000 + INR 220000 + INR 120000 = INR 1740000. Average annual adjusted income = (INR 1500000 + INR 1740000) / 2 = INR 1620000. Monthly equivalent = INR 1620000 / 12 = INR 135000.00.

### Example 3 - Obligation Assessment
**Inputs:** Existing EMI INR 5000; credit card outstanding INR 20000.
**Computation:** Credit card obligation at 5% = INR 20000 × 5% = INR 1000. Total considered obligations = INR 5000 + INR 1000 = INR 6000.

### Example 4 - EMI, FOIR, Max Eligible EMI and Loan (Reverse EMI)
**Inputs:** Eligible monthly income INR 60000; applicable FOIR cap 55%; existing obligations INR 8000; interest rate 8.50% p.a.; tenure 240 months.
**Computation:** Max eligible EMI = (INR 60000 × 55%) - INR 8000 = INR 33000 - INR 8000 = INR 25000.00. Max eligible loan (reverse EMI) at 8.50% for 240 months = INR 2880771.00. EMI for INR 2500000 at 8.50% for 240 months = INR 21695.58.

### Example 5 - LTV Computation
**Inputs:** Agreement value INR 6200000; valuer market value INR 6000000; proposed loan INR 4800000.
**Computation:** Property value for LTV = lower of INR 6200000 and INR 6000000 = INR 6000000. LTV = (INR 4800000 / INR 6000000) × 100 = 80.00%.

### Example 6 - Stress Test
**Inputs:** Eligible income INR 87000; obligations INR 6000; requested loan INR 4000000; base rate 8.50%; tenure 240 months.
**Computation:** Stressed rate = 8.50% + 2.00% = 10.50%. Stressed income = INR 87000 × (1 - 10.00%) = INR 78300.00. Stressed EMI at 10.50% = INR 39935.20. Stressed FOIR = (INR 39935.20 + INR 6000) / INR 78300.00 = 58.67%.

### Example 7 - Bank Statement Analysis Rules (Illustrative)
**Scenario:** 6-month salaried statement shows salary credits generally stable within +/-10%, one own-account transfer excluded from income, one recurring debit detected as EMI within +/-5% tolerance, and no return instances. ABB is computed over 6 months. A last-30-day inflow equal to 2.10 times monthly average is flagged as a credit spike for clarification; paired in-out entries of similar amount within +/-2% occurring within 3 days are flagged for round-tripping review.
