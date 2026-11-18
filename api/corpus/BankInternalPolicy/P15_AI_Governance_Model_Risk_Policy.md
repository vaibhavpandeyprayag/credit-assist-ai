# P15 AI Governance & Model Risk Policy

## P15-1 Purpose
**P15-1.1** This policy shall define governance, controls, and risk management requirements for the use of AI/LLM-assisted capabilities in the Credit Assist AI PoC, ensuring human oversight, fairness, explainability, data protection, and auditability.

## P15-2 Scope
**P15-2.1** This policy applies to all AI-assisted extraction, summarization, recommendation support, and workflow functions used for `retail_home`, `retail_pl`, and `msme_wc` credit appraisal processes.

## P15-3 Definitions
**P15-3.1** "Human-in-the-loop" means mandatory human review and decision authority for credit outcomes.

**P15-3.2** "PII" means personally identifiable information requiring protection and masking as per policy.

**P15-3.3** "Low-confidence output" means AI-extracted or generated content with uncertainty, ambiguity, or insufficient evidence.

## P15-4 Human-in-the-Loop and Decision Accountability
**P15-4.1** AI outputs are decision-support only. Final credit decisions must be made by authorized human users in accordance with P07 and product policies.

**P15-4.2** Maker-checker controls remain mandatory for all credit actions; AI cannot bypass approval workflows.

## P15-5 Explainability and Reason Presentation
**P15-5.1** AI-assisted recommendations must present clear reasons, supporting factors, and cited policy clause IDs where applicable (P14).

**P15-5.2** Explanations must be understandable to credit users and must not fabricate evidence or sources.

## P15-6 Prohibited Features and Fairness Controls
**P15-6.1** Use of prohibited attributes in scoring, recommendations, or explanations is forbidden, including gender, religion, caste, ethnicity, political affiliation, and other protected or irrelevant personal attributes.

**P15-6.2** Models and prompts must be designed to avoid proxy discrimination; detected bias concerns must be escalated for review and remediation.

## P15-7 PII Masking and Data Protection
**P15-7.1** PII must be masked or minimized in logs, prompts, displays, and exports unless access is explicitly authorized for the task.

**P15-7.2** Sensitive identifiers and customer data must be handled per bank information security and privacy controls and applicable regulatory expectations.

## P15-8 Audit Logging and Traceability
**P15-8.1** The system must maintain audit logs of key actions, inputs/outputs references, user reviews, overrides, and decisions with timestamps and user identifiers.

**P15-8.2** Policy citations, document sources, and computation sources (Python/system) used in CAMs must be traceable.

## P15-9 Low-Confidence Escalation
**P15-9.1** Low-confidence extractions, ambiguous document readings, or conflicting data must be flagged and escalated for manual verification per P09.

**P15-9.2** Cases with unresolved material uncertainty must not proceed to automated recommendation closure and may require refer/hold outcomes.

## P15-10 No LLM-Computed Numbers Rule
**P15-10.1** LLMs must not compute, infer, or alter numerical values used for credit decisions (including EMI, FOIR, DSCR, ratios, limits, pricing). All such values must be calculated by deterministic system logic or validated Python computations and presented as sourced outputs.

**P15-10.2** Any discrepancy between AI narrative and computed figures must be resolved in favor of verified computations, with correction logged.

## P15-11 Exceptions & Approvals
**P15-11.1** Exceptions to AI usage controls require documented risk assessment and approval by designated governance authority per P07; prohibited-feature usage is not permitted under any exception.

## P15-12 Related Documents
- P04a Financial Analysis Manual - Retail
- P04b Financial Analysis Manual - MSME
- P07 Delegation of Powers Matrix
- P09 Document Checklist & Verification SOP
- P10 KYC/AML Procedure
- P14 CAM Guidelines & Templates

## P15-13 Version History
| Version | Effective Date | Change Summary | Approved By |
|---:|---|---|---|
| 1.0 | 2026-04-01 | Initial release for Credit Assist AI PoC corpus | Head - Model Risk & AI Governance |

Summary: Version 1.0 establishes human oversight, fairness, explainability, PII protection, auditability, and prohibition of LLM-computed decision numbers.
