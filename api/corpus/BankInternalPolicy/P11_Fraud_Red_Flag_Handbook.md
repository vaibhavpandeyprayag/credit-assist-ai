# P11 Fraud & Red-Flag Handbook

## P11-1 Purpose
**P11-1.1** This handbook shall provide an indicator catalogue, detection logic, severity classification, and mandated actions to identify and respond to potential fraud and misrepresentation in credit proposals.

## P11-2 Scope
**P11-2.1** This handbook applies to `retail_home`, `retail_pl`, and `msme_wc` proposals across sourcing, appraisal, sanction, and monitoring stages, and must be read with P04a, P04b, P09, P10, and P12.

## P11-3 Definitions
**P11-3.1** "Red Flag" means a warning indicator suggesting elevated risk of fraud, misstatement, or suspicious conduct requiring investigation.

**P11-3.2** "Window Dressing" means temporary manipulation of accounts or statements to present an improved financial position.

**P11-3.3** "Round-tripping" means circular movement of funds to create artificial turnover or balances.

## P11-4 Indicator Catalogue and Detection Logic
**P11-4.1** GST/Bank Mismatch: Compare GST turnover with bank credits and ITR/declared turnover. Variance beyond +/-10% (GST vs ITR tolerance, bank policy) or bank-credits-to-GST-turnover ratio outside 0.80 to 1.20 (bank policy) shall trigger review.

**P11-4.2** Round-tripping: Detect same-amount (within +/-2% tolerance) credits and debits between related accounts or patterns moving in and out within 3 days (bank policy) indicating circular flows.

**P11-4.3** Window Dressing: Identify month-end/period-end spikes, temporary deposits withdrawn shortly after statement dates, or inflated balances not supported by business activity.

**P11-4.4** Tampered Documents: Look for inconsistent fonts, altered totals, mismatched metadata in digital files, unverifiable stamps/signatures, or discrepancies against source/portal data; low-confidence extraction must be escalated per P09 and P15.

**P11-4.5** Circular Trading: Detect sales/purchases concentrated among related entities with limited real movement of goods/services, repeated same-value invoices, or receivable/payable loops.

**P11-4.6** Income Inflation: Salary credits inconsistent beyond +/-10% (bank policy), unverifiable cash deposits, inflated ITR/projections, or obligations not disclosed but detected in bureau/bank statements.

| Indicator | Detection Logic (illustrative) | Data Sources |
|---|---|---|
| GST/Bank mismatch | GST vs ITR variance > +/-10%; credits-to-GST ratio outside 0.80-1.20 | GST returns, ITR, bank statements |
| Round-tripping | Similar amounts within +/-2% in/out within 3 days | Bank statements |
| Window dressing | Period-end spikes; quick reversal after cut-off | Bank statements, financials |
| Tampered documents | Visual/digital anomalies; mismatch with verified records | KYC, income, property docs |
| Circular trading | Related-party loops; repetitive invoice patterns | GST, invoices, statements |
| Income inflation | Salary variance > +/-10%; unexplained credits/spikes | Salary slips, bank statements, bureau |

Summary: Red flags are detected through reconciliation, transaction-pattern analysis, document verification, and cross-source consistency checks.

## P11-5 Severity Levels
**P11-5.1** Low: Minor inconsistency explainable with evidence; requires clarification and documentation.

**P11-5.2** Medium: Material inconsistency or pattern suggesting heightened risk; requires enhanced verification, possible field check, and higher-level review.

**P11-5.3** High: Strong indicators of fabrication, circularity, identity issues, or deliberate concealment; requires immediate escalation, hold/decline consideration, and AML/fraud reporting as applicable.

| Severity | Typical Triggers | Decision Posture |
|---|---|---|
| Low | Isolated mismatch with plausible explanation | Clarify and document |
| Medium | Repeated anomalies, unresolved variances, suspicious patterns | Enhanced due diligence/refer |
| High | Confirmed tampering, circular trading, identity fraud indicators | Escalate, hold/decline, report as needed |

Summary: Severity increases with evidence strength and impact, driving stricter verification and escalation.

## P11-6 Mandated Actions
**P11-6.1** All identified red flags must be recorded in the case file/CAM with evidence, analysis, and disposition.

**P11-6.2** Medium and High severity cases must be escalated to the appropriate credit/risk authority per P07 and, where relevant, to compliance/fraud control teams.

**P11-6.3** Suspected AML concerns must be handled per P10 (screening/STR escalation) without customer tipping-off.

**P11-6.4** Confirmed fraud attempts shall result in decline/exit actions and reporting per internal governance and applicable regulatory expectations.

## P11-7 Exceptions & Approvals
**P11-7.1** Overrides in presence of unresolved red flags are prohibited unless exceptional mitigants are independently verified and approved per P07 with senior concurrence.

## P11-8 Related Documents
- P03 MSME Working Capital Policy
- P04a Financial Analysis Manual - Retail
- P04b Financial Analysis Manual - MSME
- P07 Delegation of Powers Matrix
- P09 Document Checklist & Verification SOP
- P10 KYC/AML Procedure
- P12 Stressed Assets & Early Warning SOP
- P15 AI Governance & Model Risk Policy

## P11-9 Version History
| Version | Effective Date | Change Summary | Approved By |
|---:|---|---|---|
| 1.0 | 2026-04-01 | Initial release for Credit Assist AI PoC corpus | Head - Fraud Risk Management |

Summary: Version 1.0 establishes fraud indicators, detection logic, severity grading, and mandatory response actions.
