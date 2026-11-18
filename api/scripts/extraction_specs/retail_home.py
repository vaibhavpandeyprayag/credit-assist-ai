"""Extraction specs for the Home Loan product (`retail_home`).

DOCUMENTS maps each documents[].key to its `extraction` object.
DB_LOOKUPS are values fetched from mock data sources; they are never extracted.

Assumptions (implied by the field list, not named in it):
- Three slots hold two kinds of document, so each starts with a classifier:
  income_document_type (salary slip / ITR), proof_type (employment / business),
  report_type (valuation / legal). Type-specific fields are required=False with a
  "Required when ..." rule.
- Enum values: OVD types (Aadhaar, passport, voter ID, driving licence, as listed in the
  form help); ITR forms ITR-1 to ITR-7; encumbrance (no_encumbrance / encumbered);
  title opinion (clear / not_clear).
- Row columns: deductions {name, amount}; earnings components {name, amount, nature};
  name lists {name}.
- "registration" -> registration_number; "month" -> pay_month (YYYY-MM).
- db_lookups read from `external_data`, the mock collection named in the design (not created yet).

Unmatched: the PAN row also lists name and DOB from "any PAN card", but this product has
no PAN card upload slot (PAN is a form field), so only the PAN value is specified.
"""
from typing import Any

# ---------- helpers ----------
DATE = "YYYY-MM-DD"
INR = "Amount in INR as a plain number, no symbols or separators"
PAN_PATTERN = r"^[A-Z]{5}[0-9]{4}[A-Z]$"  # same as the form field
PAST = "Must not be after today."
ENVELOPE = "Each field is returned with its value, confidence, page and source snippet."


def field(
    key: str,
    label: str,
    type: str,
    description: str,
    *,
    required: bool = True,
    format: str | None = None,
    enum_values: list[str] | None = None,
    validation: dict[str, Any] | None = None,
    min_confidence: float = 0.8,
    pii: bool = False,
    fields: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    spec = {
        "key": key, "label": label, "type": type, "required": required, "description": description,
        "format": format, "enum_values": enum_values, "validation": validation,
        "min_confidence": min_confidence, "pii": pii,
    }
    if fields is not None:
        spec["fields"] = fields
    return spec


def when(discriminator: str, value: str, **extra: Any) -> dict[str, Any]:
    """Validation for a field that is required only for one kind of document."""
    rule = f"Required when {discriminator} is {value}."
    if extra.get("rule"):
        rule += " " + extra.pop("rule")
    return {**extra, "rule": rule}


def only(discriminator: str, value: str, **extra: Any) -> dict[str, Any]:
    """Validation for an optional field that applies to one kind of document only."""
    return {**extra, "rule": f"Applies only when {discriminator} is {value}."}


def names(key: str, label: str, description: str, item: str) -> dict[str, Any]:
    """A list of people's names (one column per row)."""
    return field(key, label, "array", description, min_confidence=0.85, pii=True,
                 fields=[field("name", "Name", "string", f"Extract one {item} name exactly as printed.", min_confidence=0.85, pii=True)])


# ---------- documents ----------
KYC_OVD = {
    "mode": "llm",
    "notes": f"Extract from each uploaded OVD separately. {ENVELOPE} Mask the ID number during extraction; never return it in full.",
    "fields": [
        field("document_type", "Document type", "enum", "Identify which officially valid document this is.",
              enum_values=["aadhaar", "passport", "voter_id", "driving_licence"],
              min_confidence=0.9),
        field("full_name", "Full name", "string", "Extract the holder's full name exactly as printed, without titles.",
              min_confidence=0.85, pii=True),
        field("date_of_birth", "Date of birth", "date", "Extract the holder's date of birth.",
              format=DATE, validation={"rule": PAST}, min_confidence=0.9, pii=True),
        field("address", "Address", "string", "Extract the full address as printed, joining all lines into one.",
              pii=True),
        field("id_number_masked", "ID number (masked)", "string",
              "Extract the document number with every character except the last four replaced by X.",
              format="XXXXXXXX1234", validation={"pattern": r"^X+[A-Z0-9]{4}$"},
              min_confidence=0.95, pii=True),
        field("expiry_date", "Expiry date", "date", "Extract the expiry date; return null if the document has none.",
              required=False, format=DATE, validation={"rule": "Must not be before the verification date."},
              min_confidence=0.9),
    ],
}

PAN = {
    "mode": "code",
    "notes": "The value comes from the form field, not a document. It is normalised and checked against the pattern in code; no LLM call.",
    "fields": [
        field("pan", "PAN", "string", "Take the PAN entered in the form, in capitals with no spaces.",
              format="ABCDE1234F", validation={"pattern": PAN_PATTERN},
              min_confidence=0.95, pii=True),
    ],
}

PHOTOGRAPHS = {
    "mode": "none",
    "notes": "No fields are extracted. Run image quality checks only: exactly one face is visible and the resolution is sufficient.",
    "fields": [],
}

SALARY, ITR = ("income_document_type", "salary_slip"), ("income_document_type", "itr")
INCOME_PROOFS = {
    "mode": "llm",
    "notes": f"This slot holds salary slips or income tax returns. Classify each file with income_document_type first, then extract only the fields for that type. {ENVELOPE}",
    "fields": [
        field("income_document_type", "Income document type", "enum", "Classify this file as a salary slip or an income tax return.",
              enum_values=["salary_slip", "itr"], min_confidence=0.9),
        # salary slip
        field("employee_name", "Employee name", "string", "Extract the employee's name as printed on the salary slip.",
              required=False, validation=when(*SALARY), min_confidence=0.85, pii=True),
        field("employer_name", "Employer name", "string", "Extract the employer's name as printed on the salary slip.",
              required=False, validation=when(*SALARY)),
        field("pay_month", "Month", "string", "Extract the month and year this salary slip is for.",
              required=False, format="YYYY-MM", validation=when(*SALARY, pattern=r"^\d{4}-(0[1-9]|1[0-2])$")),
        field("gross_pay", "Gross pay", "number", "Extract the total gross earnings for the month.",
              required=False, format=INR, validation=when(*SALARY, min=0), min_confidence=0.9),
        field("deductions", "Deductions", "array", "List every deduction line on the salary slip.",
              required=False, validation=when(*SALARY), min_confidence=0.85,
              fields=[
                  field("name", "Deduction", "string", "Extract the deduction name as printed."),
                  field("amount", "Amount", "number", "Extract the deduction amount.", format=INR,
                        validation={"min": 0}, min_confidence=0.9),
              ]),
        field("net_pay", "Net pay", "number", "Extract the net pay for the month.",
              required=False, format=INR, validation=when(*SALARY, min=0, rule="Should equal gross pay minus total deductions."),
              min_confidence=0.9),
        field("earnings_components", "Earnings components", "array",
              "List every earnings component and mark each one as fixed or variable.",
              required=False, validation=when(*SALARY), min_confidence=0.85,
              fields=[
                  field("name", "Component", "string", "Extract the earnings component name as printed."),
                  field("amount", "Amount", "number", "Extract the component amount.", format=INR,
                        validation={"min": 0}, min_confidence=0.9),
                  field("nature", "Fixed or variable", "enum", "Classify the component as fixed or variable pay.",
                        enum_values=["fixed", "variable"]),
              ]),
        # ITR
        field("assessment_year", "Assessment year", "string", "Extract the assessment year of the return, e.g. 2025-26.",
              required=False, format="YYYY-YY", validation=when(*ITR, pattern=r"^\d{4}-\d{2}$"),
              min_confidence=0.9),
        field("taxpayer_pan", "PAN", "string", "Extract the PAN printed on the return.",
              required=False, format="ABCDE1234F", validation=when(*ITR, pattern=PAN_PATTERN),
              min_confidence=0.95, pii=True),
        field("taxpayer_name", "Name", "string", "Extract the taxpayer's name as printed on the return.",
              required=False, validation=when(*ITR), min_confidence=0.85, pii=True),
        field("form_type", "Form type", "enum", "Identify the ITR form used for this return.",
              required=False, enum_values=["ITR-1", "ITR-2", "ITR-3", "ITR-4", "ITR-5", "ITR-6", "ITR-7"],
              validation=when(*ITR), min_confidence=0.9),
        field("business_professional_income", "Business / professional income", "number",
              "Extract income from business or profession; return null if the return reports none.",
              required=False, format=INR, validation=only(*ITR), min_confidence=0.9),
        field("depreciation", "Depreciation", "number", "Extract the depreciation claimed; return null if none is reported.",
              required=False, format=INR, validation=only(*ITR, min=0), min_confidence=0.9),
        field("interest_paid", "Interest paid", "number", "Extract the interest paid on loans; return null if none is reported.",
              required=False, format=INR, validation=only(*ITR, min=0), min_confidence=0.9),
        field("total_income", "Total income", "number", "Extract the total income as computed in the return.",
              required=False, format=INR, validation=when(*ITR), min_confidence=0.9),
        field("filing_date", "Filing date", "date", "Extract the date the return was filed.",
              required=False, format=DATE, validation=when(*ITR, rule=PAST)),
    ],
}

EMPLOYMENT, BUSINESS = ("proof_type", "employment"), ("proof_type", "business")
EMPLOYER_BUSINESS_PROOF = {
    "mode": "llm",
    "notes": f"This slot holds proof of employment or proof of business. Classify each file with proof_type first, then extract only the fields for that type. {ENVELOPE}",
    "fields": [
        field("proof_type", "Proof type", "enum", "Classify this file as proof of employment or proof of business.",
              enum_values=["employment", "business"], min_confidence=0.9),
        # employment
        field("employer_name", "Employer name", "string", "Extract the employer's name.",
              required=False, validation=when(*EMPLOYMENT)),
        field("designation", "Designation", "string", "Extract the applicant's designation or job title.",
              required=False, validation=only(*EMPLOYMENT)),
        field("date_of_joining", "Date of joining", "date", "Extract the applicant's date of joining.",
              required=False, format=DATE, validation=when(*EMPLOYMENT, rule=PAST), min_confidence=0.9),
        field("employment_type", "Employment type", "enum", "Classify the employment as permanent or contract.",
              required=False, enum_values=["permanent", "contract"], validation=when(*EMPLOYMENT),
              min_confidence=0.9),
        # business
        field("entity_name", "Entity name", "string", "Extract the business entity's registered name.",
              required=False, validation=when(*BUSINESS)),
        field("registration_number", "Registration", "string", "Extract the business registration number exactly as printed.",
              required=False, validation=when(*BUSINESS), min_confidence=0.9),
        field("business_start_date", "Start date", "date", "Extract the date the business started or was registered.",
              required=False, format=DATE, validation=when(*BUSINESS, rule=PAST), min_confidence=0.9),
    ],
}

BANK_STATEMENTS = {
    "mode": "hybrid",
    "notes": f"The statement table parser reads the header values and every transaction row. The LLM is used only for narrations the parser cannot read or split. {ENVELOPE}",
    "fields": [
        field("account_holder_name", "Holder name", "string", "Extract the account holder's name as printed on the statement.",
              min_confidence=0.85, pii=True),
        field("bank_name", "Bank", "string", "Extract the name of the bank that issued the statement."),
        field("account_number_masked", "Account number (masked)", "string",
              "Extract the account number with every digit except the last four replaced by X.",
              format="XXXXXX1234", validation={"pattern": r"^X+[0-9]{4}$"}, min_confidence=0.95, pii=True),
        field("period_start", "Period start", "date", "Extract the first date covered by the statement.",
              format=DATE, min_confidence=0.9),
        field("period_end", "Period end", "date", "Extract the last date covered by the statement.",
              format=DATE, validation={"rule": "Must be on or after period_start."}, min_confidence=0.9),
        field("opening_balance", "Opening balance", "number", "Extract the balance at the start of the statement period.",
              format=INR, min_confidence=0.9),
        field("closing_balance", "Closing balance", "number", "Extract the balance at the end of the statement period.",
              format=INR, min_confidence=0.9),
        field("transactions", "Transactions", "array", "List every transaction in the order it appears on the statement.",
              validation={"rule": "Each row has exactly one of debit or credit; previous balance minus debit plus credit "
                                  "equals balance; rows run from opening_balance to closing_balance."},
              min_confidence=0.9,
              fields=[
                  field("date", "Date", "date", "Extract the transaction date.", format=DATE,
                        validation={"rule": "Must fall within the statement period."}, min_confidence=0.9),
                  field("narration", "Narration", "string",
                        "Extract the transaction description exactly as printed, joining wrapped lines.",
                        pii=True),
                  field("debit", "Debit", "number", "Extract the withdrawal amount; return null if the row is a credit.",
                        required=False, format=INR, validation={"min": 0}, min_confidence=0.9),
                  field("credit", "Credit", "number", "Extract the deposit amount; return null if the row is a debit.",
                        required=False, format=INR, validation={"min": 0}, min_confidence=0.9),
                  field("balance", "Running balance", "number", "Extract the running balance after this transaction.",
                        format=INR, min_confidence=0.9),
              ]),
    ],
}

PROPERTY_DOCUMENTS = {
    "mode": "llm",
    "notes": f"Extract across all uploaded property documents. {ENVELOPE}",
    "fields": [
        names("owner_seller_names", "Owner / seller names", "List every owner or seller named in the property documents.", "owner or seller"),
        field("property_address", "Property address", "string", "Extract the full address of the property, joining all lines into one.",
              min_confidence=0.85, pii=True),
        field("survey_plot_number", "Survey / plot number", "string", "Extract the survey or plot number exactly as printed.",
              required=False, min_confidence=0.9),
        field("encumbrance_status", "Encumbrance status", "enum",
              "State whether the documents show the property as free of encumbrances or encumbered.",
              required=False, enum_values=["no_encumbrance", "encumbered"], min_confidence=0.9),
        field("approved_plan_authority", "Approved-plan authority", "string",
              "Extract the authority that approved the building plan; return null if not shown.",
              required=False),
        field("approved_plan_date", "Approved-plan date", "date",
              "Extract the date the building plan was approved; return null if not shown.",
              required=False, format=DATE, validation={"rule": PAST}),
    ],
}

PROPERTY_AGREEMENT = {
    "mode": "llm",
    "notes": f"Extract from the agreement for the property being financed. {ENVELOPE}",
    "fields": [
        names("buyer_names", "Buyers", "List every buyer named in the agreement.", "buyer"),
        names("seller_names", "Sellers", "List every seller named in the agreement.", "seller"),
        field("property_address", "Property address", "string", "Extract the full address of the property, joining all lines into one.",
              min_confidence=0.85, pii=True),
        field("agreement_value", "Agreement value", "number", "Extract the total agreement value or consideration.",
              format=INR, validation={"min": 0}, min_confidence=0.9),
        field("agreement_date", "Agreement date", "date", "Extract the date the agreement was signed.",
              format=DATE, validation={"rule": PAST}),
        field("advance_paid", "Advance paid", "number", "Extract the advance or booking amount already paid; return null if not stated.",
              required=False, format=INR, validation={"min": 0, "rule": "Must not exceed agreement_value."},
              min_confidence=0.9),
        field("builder_name", "Builder name", "string", "Extract the builder or developer name; return null if none is named.",
              required=False),
    ],
}

VALUATION, LEGAL = ("report_type", "valuation"), ("report_type", "legal")
VALUATION_LEGAL_REPORTS = {
    "mode": "llm",
    "notes": f"Optional slot holding valuation reports or legal title reports. Classify each file with report_type first, then extract only the fields for that type. {ENVELOPE}",
    "fields": [
        field("report_type", "Report type", "enum", "Classify this file as a valuation report or a legal title report.",
              enum_values=["valuation", "legal"], min_confidence=0.9),
        field("market_value", "Market value", "number", "Extract the market value assessed by the valuer.",
              required=False, format=INR, validation=when(*VALUATION, min=0), min_confidence=0.9),
        field("valuation_date", "Valuation date", "date", "Extract the date of the valuation.",
              required=False, format=DATE, validation=when(*VALUATION, rule=PAST)),
        field("valuer_name", "Valuer", "string", "Extract the name of the valuer or valuation firm.",
              required=False, validation=when(*VALUATION)),
        field("title_opinion", "Title opinion", "enum", "State whether the legal opinion finds the title clear or not clear.",
              required=False, enum_values=["clear", "not_clear"], validation=when(*LEGAL),
              min_confidence=0.95),
    ],
}

DOCUMENTS: dict[str, dict[str, Any]] = {
    "kyc_ovd": KYC_OVD,
    "pan": PAN,
    "photographs": PHOTOGRAPHS,
    "income_proofs": INCOME_PROOFS,
    "employer_business_proof": EMPLOYER_BUSINESS_PROOF,
    "bank_statements": BANK_STATEMENTS,
    "property_documents": PROPERTY_DOCUMENTS,
    "property_agreement": PROPERTY_AGREEMENT,
    "valuation_legal_reports": VALUATION_LEGAL_REPORTS,
}

# ---------- values fetched from mock data sources (never extracted) ----------
MOCK = "external_data"
DB_LOOKUPS: list[dict[str, str]] = [
    {"key": "bureau_score", "label": "Bureau score", "source_collection": MOCK},
    {"key": "active_loans", "label": "Active loans", "source_collection": MOCK},
    {"key": "dpd_flags", "label": "DPD flags", "source_collection": MOCK},
    {"key": "employer_category", "label": "Employer category", "source_collection": MOCK},
    {"key": "negative_list_flag", "label": "Negative-list flag", "source_collection": MOCK},
    {"key": "kyc_registry_status", "label": "KYC registry status", "source_collection": MOCK},
]
