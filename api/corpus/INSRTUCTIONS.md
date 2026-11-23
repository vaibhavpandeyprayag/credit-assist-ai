ROLE
You are rewriting an Indian public-sector bank's internal credit policy documents. A chat assistant will read these documents ONLY through retrieval (RAG). It must be able to learn from them alone: which details to ask the applicant, which documents to request, which fields to read from each document, and which eligibility rules to apply. No database or JSON configuration exists. Work without asking questions. Record every assumption in ASSUMPTIONS.md.

1. SCOPE
1.1 Loans: Home Loan, Personal Loan, MSME Working Capital (CC/OD). No other loan.
1.2 Rewrite in md files. After completing md files, convert them into PDF.

2. FILE DISCOVERY (do this first)
2.1 List every file in the input folder and read the first 60 lines of each.
2.2 Assign each file to exactly one role from section 3, or to "untouched".
2.3 Write MAPPING.md with columns: file, role, loan product(s). Then continue.
2.4 Files in role "untouched" are not rewritten. Keep every document ID unchanged so references to untouched files stay valid.

3. OWNERSHIP OF CONTENT
Each fact is written in exactly one role. Every other file refers to it by document ID, rule ID or field key and never restates it.
| Role | Owns |
| Product policy (one per loan) | Applicant categories; application details to collect; eligibility rules and slab tables; loan limits and tenure; pricing inputs and fees; post-sanction requirements; exceptions and approvals |
| Document SOP (one, shared) | Outcome definitions; accepted file formats and size; required documents per product and category; fields to extract per document; external data fields; cross-verification checks; document validity rules |
| Analysis manual (retail, MSME) | Computed metrics (formula, inputs, unit, rounding); income, obligation and bank-statement rules; assessment methods |

4. FIXED INPUTS
4.1 Applicant categories (use only these names):
- Home Loan: Salaried; Self-employed professional; Self-employed non-professional.
- Personal Loan: Salaried.
- MSME Working Capital: Proprietorship; Partnership or LLP; Private limited company.
4.2 Required documents come only from the documents listed in the current files. Add none. Where current text offers alternatives (for example salary slips or ITR), assign each alternative to the category it belongs to (salary slips to Salaried, ITR to the self-employed categories).
4.3 Documents the current files describe as needed after sanction or before disbursement go to the product policy section "Post-Sanction Requirements", never to the application-stage list.
4.4 If a category appears to lack a document that real bank practice would need, do not add it. List it in ASSUMPTIONS.md under "Possible missing documents".

5. REQUIREMENT WORDING
5.1 Every listed document is mandatory for the category named in its row.
5.2 A document that depends on a case condition states it as `field_key = value`, using a field from "Application Details to Collect".
5.3 Banned in all rewritten files: optional, preferably, preferred, indicative, may be requested, if available, where applicable, as applicable, etc., and so on, typically, generally, usually, approximately.

6. REQUIRED STRUCTURE PER ROLE (exact headings, in this order)
6.1 Product policy:
1 Purpose and Scope | 2 Applicant Categories (table: category, definition) | 3 Application Details to Collect (table: field key, question to ask, type and allowed values, asked when) | 4 Eligibility Rules (table: rule ID, rule, input field keys, condition, if met, if not met, waivable) with each slab as its own H3 table | 5 Loan Limits and Tenure | 6 Pricing and Fees | 7 Post-Sanction Requirements | 8 Exceptions and Approvals | 9 Worked Examples | 10 Related Documents | 11 Version History
6.2 Document SOP:
1 Purpose and Scope | 2 Outcome Definitions and Conventions (Pass, Refer, Fail, Unknown; accepted formats; maximum file size) | 3 Required Documents (one H3 per product; table: document ID, document, required for category, recency or validity, condition) | 4 Fields to Extract (one H3 per document; table: field key, description, type and format, purpose) | 5 External Data Fields (table: field key, source, description) | 6 Cross-Verification Checks (table: check ID, fields compared, tolerance, if mismatch) | 7 Document Validity Rules | 8 Related Documents | 9 Version History
6.3 Analysis manual:
1 Purpose and Scope | 2 Computed Metrics (table: metric key, formula, input field keys, unit and rounding) | 3 Income Computation | 4 Obligation Computation | 5 Bank Statement Analysis | 6 Assessment Method | 7 Worked Examples | 8 Related Documents | 9 Version History

7. RULE WRITING
7.1 ID formats: rules HL-ELG-01 / PL-ELG-01 / MS-ELG-01; documents HL-DOC-01 / PL-DOC-01 / MS-DOC-01; checks HL-XCK-01 / PL-XCK-01 / MS-XCK-01. Field and metric keys are snake_case.
7.2 A field key is defined once: application details in the product policy, document fields and external data in the Document SOP, computed metrics in the analysis manual. All other files only use the key.
7.3 Every "condition" is a comparison on defined keys with numbers and units. Slab lookups name the slab table. Prose-only conditions are not allowed.
7.4 "If not met" is exactly Fail or Refer. "Waivable" is exactly Yes or No; if Yes, name the document ID that holds the approving authority.
7.5 Every document field must be used by at least one rule, check or metric. Do not list unused fields.
7.6 Keep every numeric value from the current files. If two files disagree, use the product policy's value and record it in CHANGES.md. If a rule needs a number that no current file contains, add it, mark it "(bank policy)" in the text, and list it in ASSUMPTIONS.md.
7.7 Narrative clauses use a bold ID: **<DOCID>-<section>.<n>**, one requirement per clause, with "shall" or "must".

8. RETRIEVAL FORMATTING
8.1 One H1 (document title), H2 for numbered sections, H3 for subsections, nothing deeper.
8.2 Every H2 and H3 starts with one sentence naming the product and applicant category it applies to.
8.3 Each H3 is at most 300 words and holds at most one table of at most 25 rows. Split larger tables by category.
8.4 Refer to other content only by ID. Never write "above", "below", "previous section" or page numbers.
8.5 No meta text: never mention these instructions, file names, parameter files, or phrases such as "by name only".
8.6 Write amounts as `INR 25,00,000 (25 lakh)`.

9. REALISM
Follow Indian public-sector bank practice and standard formulas. State only regulatory facts you are certain of. For any other regulatory value, use the bank-policy value and add it to ASSUMPTIONS.md under "Regulatory values to confirm".

10. KNOWN CORRECTIONS (apply exactly)
10.1 MPBF Method I = 75% × (CA − OCL). MPBF Method II = (75% × CA) − OCL. Name the method precisely wherever one applies.
10.2 CMR = CIBIL MSME Rank (scale 1 to 10, 1 is best).
10.3 Refer to the bank only as "the Bank".

11. WORKED EXAMPLES
11.1 Each product policy and each analysis manual contains at least one example.
11.2 Compute all arithmetic with a Python script saved in ./corpus/rewrite/_calc/ (not part of the corpus). The document shows only inputs and results.
11.3 Every example must satisfy the applicability rule of the method it uses.

12. VALIDATION
Create validate.py and run it at the end of every phase. It must check: banned words (5.3); duplicate IDs; every key used in a condition, formula or check is defined exactly once; every document field is used (7.5); every required document has a field table; table width consistency; heading structure (8.1); H3 length (8.3); cross-references point to existing IDs. Fix every failure before finishing the phase. In phases before the last one, "undefined key" failures for keys owned by a later phase are expected.

13. PHASES (do only the current phase, then stop and wait for "continue")
Phase 1: sections 2 and 12 (MAPPING.md, validate.py).
Phase 2: the analysis manuals.
Phase 3: the Document SOP.
Phase 4: the product policies, one loan at a time.
Phase 5: full validation, then write CHANGES.md (removed optional items, changed values) and finalize ASSUMPTIONS.md.