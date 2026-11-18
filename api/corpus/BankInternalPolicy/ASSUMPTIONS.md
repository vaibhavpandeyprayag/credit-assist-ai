# ASSUMPTIONS

This log captures assumptions made while generating the Swadeshi Bank Credit Assist AI PoC corpus autonomously, per `INSRTUCTIONS.md`.

## General
- **Source of truth:** A single parameter set is treated as the authoritative source for all numeric policy values used in documents; where documents state "bank policy", values are illustrative internal thresholds for the PoC.
- **Regulatory references:** Regulations and directions are cited by name (e.g., RBI KYC Directions, EBLR/RLLR-linked pricing framework, SMA/NPA norms). Where a regulation-fixed figure is uncertain, the placeholder `[verify against latest RBI Directions]` is used instead of guessing.
- **Disclaimer:** All policy documents include a standard internal-use disclaimer indicating illustrative PoC content and no representation of any actual bank/regulator communication.
- **Clause citation model:** "Defined" clause IDs are those appearing in headings or as bold clause markers (e.g., `**P01-4.1**`) and are unique/citable within the corpus. Cross-references to clause IDs of other documents may appear in text.
- **Validation interpretation:** "Block labelled \"Example\"" was implemented as content under headings containing "Example" (including worked-example sections) to exempt illustrative computed values from parameter-traceability checks, consistent with rule 7.

## Parameters and Extensions
- **Extended parameters:** The parameter set was extended sensibly (without changing required specified values) to support traceability and validation, including EMI detection tolerance, scorecard weights, SMA/NPA day buckets, and governance flags.
- **Processing fee caps:** Personal loan processing fee has no cap specified in the provided parameter set; this is reflected explicitly in documents/rules where relevant.
- **PD bands:** Indicative PD band labels (Low, Low-Moderate, Moderate, High, etc.) were added in parameters/documents as qualitative descriptors aligned to grades; they are illustrative bank-policy mappings.

## Document and Process Assumptions
- **Eligibility vs. sanction:** Examples demonstrate policy-based eligibility/assessment calculations; final sanction is always subject to verification, KYC/AML, property/security due diligence (where applicable), grading, authority per DoP, and maker-checker.
- **Retail LTV/regulatory alignment:** LTV slabs are applied as per internal policy parameters (bank policy) with an explicit note to follow applicable RBI housing finance/LTV directions and verify current figures if different.
- **MSME assessment applicability:** Turnover method and MPBF Method II applicability is stated by limit thresholds per parameters; actual sanction remains subject to DP, margins, conduct, and underwriting judgment.
- **Sector/exposure caps:** Specific numeric portfolio concentration caps are not prescribed in provided inputs; documents state that caps follow internal concentration framework/latest approved circulars and regulatory norms by name.
- **Placeholders replaced:** Temporary Phase 1/2 placeholder stubs (P05-P13, P15) were replaced with full documents in subsequent phases to satisfy cross-reference and validation requirements.

## Computation and Tooling
- **Arithmetic:** All worked-example calculations (EMI, reverse EMI, FOIR, LTV, stress test, turnover method, MPBF, ratios, holding levels/operating cycle) were computed using Python and then transcribed into documents.
- **`validate.py`:** Implemented to enforce required checks (front matter, disclaimer, clause ID definition/match/uniqueness, table formatting, related-document existence, and INR/% traceability to parameters or example sections). The validator was refined to distinguish defined clause IDs from cross-references.
- **`rules.json`:** Contains a machine-readable subset of key thresholds derived from the parameter set with mapped `source_clause` references and `severity` (`hard`/`refer`) for use in the PoC; it is not an exhaustive encoding of every narrative condition.
