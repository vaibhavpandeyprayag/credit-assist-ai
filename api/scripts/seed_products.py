"""Seed the product master (`products` collection). Run from the api folder:

    .venv\\Scripts\\python -m scripts.seed_products

Checklists follow P09-4.1 (Product-wise Document Checklists); recency and format
hints follow P09-5. Every product is validated before anything is written, and
re-running the script updates the products in place.
"""
from typing import Any

from app.config import settings
from app.db import get_db
from app.models.product import Product

# ---------- shared building blocks ----------
DOCS = [".pdf", ".jpg", ".jpeg", ".png"]
IMAGES = [".jpg", ".jpeg", ".png"]
# Home Loan: uploads are PDF only, except the identity proof (KYC / OVD: PDF or image)
# and photographs (images only).
PDF_ONLY = [".pdf"]
PDF_OR_IMAGE = [".pdf", ".jpg", ".jpeg", ".png"]
MAX_MB = 10

IDENTITY = "Identity & KYC"
INCOME = "Income & employment"
BANKING = "Banking"
PROPERTY = "Property"
LOAN = "Loan request"
BUSINESS = "Business & financials"
SECURITY = "Security"
CONSENTS = "Consents & declarations"

SOURCE = "P09-4.1 Product-wise Document Checklists"
NOTE = (
    "Indicative minimum checklist. More documents may be requested based on the "
    "applicant's profile, property or risk (P09-4.1)."
)
KYC_HELP = "Proof of identity and address, valid on the date of verification (P09-5.1)."
STATEMENT_FORMAT = "Bank-generated PDF or e-statement preferred (P09-5.3)."


def file(key: str, label: str, group: str, *, help: str | None = None, required: bool = True,
         max_files: int = 5, accept: list[str] = DOCS) -> dict[str, Any]:
    return {"key": key, "label": label, "type": "file", "group": group, "required": required,
            "help": help, "accept": accept, "max_files": max_files, "max_size_mb": MAX_MB}


def pan(label: str = "PAN", help: str = "Must match the PAN on KYC and bureau records exactly (P09-6.2).") -> dict[str, Any]:
    return {"key": "pan", "label": label, "type": "text", "group": IDENTITY, "required": True,
            "help": help, "placeholder": "ABCDE1234F", "uppercase": True, "max_length": 10,
            "pattern": r"^[A-Z]{5}[0-9]{4}[A-Z]$", "pattern_message": "Enter a valid PAN, e.g. ABCDE1234F."}


def confirm(key: str, label: str, help: str | None = None) -> dict[str, Any]:
    return {"key": key, "label": label, "type": "boolean", "group": CONSENTS, "required": True, "help": help}


# ---------- products ----------
PRODUCTS: list[dict[str, Any]] = [
    {
        "code": "retail_home",
        "name": "Home Loan",
        "description": "New home loans, takeovers and top-ups (P01).",
        "order": 1,
        "loan_fields": [
            {"key": "loan_purpose", "label": "Loan purpose", "type": "select", "group": LOAN, "required": True,
             "options": [
                 {"value": "new", "label": "New home loan"},
                 {"value": "takeover", "label": "Takeover"},
                 {"value": "top_up", "label": "Top-up"},
             ],
             "help": "Proposal type covered by the home loan scheme (P01-2.1)."},
            {"key": "loan_amount", "label": "Loan amount", "type": "number", "group": LOAN, "required": True,
             "min": 500000, "max": 50000000, "integer": True, "unit": "INR", "placeholder": "e.g. 4000000",
             "help": "Between INR 5 lakh and INR 5 crore, subject to eligibility and LTV (P01-4.5)."},
            {"key": "loan_tenure_years", "label": "Tenure", "type": "number", "group": LOAN, "required": True,
             "min": 1, "max": 30, "integer": True, "unit": "years", "placeholder": "e.g. 20",
             "help": "Up to 30 years, and the applicant's age at maturity must not exceed 70 (P01-4.2, P01-4.6)."},
        ],
        "documents": [
            file("kyc_ovd", "KYC / Officially Valid Documents (OVDs)", IDENTITY, help=KYC_HELP, max_files=4, accept=PDF_OR_IMAGE),
            pan(),
            file("photographs", "Photographs", IDENTITY, accept=IMAGES, max_files=2,
                 help="Recent photographs of the applicant(s)."),
            file("income_proofs", "Income proofs (salary slips / ITR)", INCOME, accept=PDF_ONLY, max_files=6,
                 help="Latest salary slips, preferably within 3 months, or ITR for the latest completed year (P09-5.1)."),
            file("employer_business_proof", "Employer / business proof", INCOME, accept=PDF_ONLY, max_files=3),
            file("bank_statements", "Bank statements", BANKING, accept=PDF_ONLY, max_files=12,
                 help=f"6 months for salaried, 12 months for self-employed applicants (P09-5.2). {STATEMENT_FORMAT}"),
            file("property_documents", "Property documents", PROPERTY, accept=PDF_ONLY, max_files=10,
                 help="Title documents and approved building plan where applicable (P01-6.1)."),
            file("property_agreement", "Property agreement", PROPERTY, accept=PDF_ONLY, max_files=3,
                 help="Agreement for the property being financed."),
            file("valuation_legal_reports", "Valuation / legal reports", PROPERTY, required=False, accept=PDF_ONLY, max_files=4,
                 help="Needed before disbursement (P01-6.2). Upload now if already available."),
        ],
    },
    {
        "code": "retail_pl",
        "name": "Personal Loan",
        "description": "Unsecured personal loans for salaried individuals (P02).",
        "order": 2,
        "documents": [
            file("kyc_ovd", "KYC / Officially Valid Documents (OVDs)", IDENTITY, help=KYC_HELP, max_files=4),
            pan(),
            file("photographs", "Photographs", IDENTITY, accept=IMAGES, max_files=2,
                 help="Recent photographs of the applicant."),
            file("salary_slips", "Salary slips", INCOME, max_files=6,
                 help="Latest slips, preferably within the last 3 months (P09-5.1)."),
            file("employment_proof", "Employment proof", INCOME, max_files=3, help="Proof of current employment."),
            file("bank_statements", "Bank statements", BANKING, max_files=6,
                 help=f"Last 6 months (P09-5.2). {STATEMENT_FORMAT}"),
            confirm("bureau_consent", "Applicant has consented to a credit bureau check"),
            confirm("declarations", "Applicant has signed the required declarations"),
        ],
    },
    {
        "code": "msme_wc",
        "name": "MSME Working Capital",
        "description": "Fund-based working capital limits (CC/OD) for MSME borrowers (P03).",
        "order": 3,
        "documents": [
            file("kyc_entity_promoters", "KYC / OVDs of entity and promoters", IDENTITY, max_files=10,
                 help="For the business and each promoter, valid on the date of verification (P09-5.1)."),
            pan("PAN (entity)", "PAN of the business. Must match records exactly (P09-6.2)."),
            file("udyam_constitution", "Udyam / constitution documents", BUSINESS, max_files=5,
                 help="Udyam registration and constitution documents of the business."),
            file("gst_returns", "GST returns", BUSINESS, max_files=12,
                 help="Used to reconcile turnover with ITR and bank credits (P09-6.3)."),
            file("itr_financials", "ITR / financial statements", BUSINESS, max_files=6,
                 help="Latest completed financial year (P09-5.1)."),
            file("bank_statements", "Bank statements", BANKING, max_files=12,
                 help=f"Last 12 months (P09-5.2). {STATEMENT_FORMAT}"),
            file("stock_debtor_statements", "Stock / debtor statements", BUSINESS, max_files=6),
            file("security_documents", "Security documents", SECURITY, max_files=10),
            file("cgtmse_documents", "CGTMSE documents", SECURITY, required=False, max_files=4,
                 help="Only if the facility is covered under CGTMSE."),
        ],
    },
]


# Added to products by other scripts (scripts/seed_extraction.py); kept when re-seeding.
KEEP_ON_DOCUMENT = ("extraction",)
KEEP_ON_PRODUCT = ("db_lookups",)


def _keep_added(new: dict[str, Any], old: dict[str, Any] | None) -> dict[str, Any]:
    """Carry over data that this script does not own, so re-seeding never wipes it."""
    if not old:
        return new
    old_docs = {d["key"]: d for d in old.get("documents", [])}
    for d in new["documents"]:
        for k in KEEP_ON_DOCUMENT:
            if k in old_docs.get(d["key"], {}):
                d[k] = old_docs[d["key"]][k]
    for k in KEEP_ON_PRODUCT:
        if k in old:
            new[k] = old[k]
    return new


def main() -> None:
    products = [Product(**p, source=SOURCE, note=NOTE) for p in PRODUCTS]  # validate everything first
    col = get_db()[settings.products_collection]
    col.create_index([("active", 1), ("order", 1)])
    for p in products:
        doc = p.model_dump(exclude_none=True)
        code = doc.pop("code")
        doc.pop("applicant_fields")  # shared by every product (app/models/product.py), not stored
        if not doc["loan_fields"]:
            doc.pop("loan_fields")  # only stored for products that ask for loan details
        col.replace_one({"_id": code}, _keep_added(doc, col.find_one({"_id": code})), upsert=True)
        print(f"seeded {p.code}: {p.name} ({len(p.documents)} documents)")


if __name__ == "__main__":
    main()
