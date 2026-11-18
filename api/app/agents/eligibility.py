"""A4 Policy Agent, part 2: check one home loan application against the fetched policy rules.

Deterministic. Every applicant figure (age, NMI, EMI, FOIR, LTV...) is computed here from the
extracted document values and the form, never by the LLM (P04a-8.2). Each check reports the
applicant value, the policy limit, the clause it comes from and the document fields it used.

Status per check:  pass | fail | refer (cannot be confirmed: data or rule missing, or flagged)
Decision:          not_eligible if any check fails, else refer if any refers, else eligible.
"""
import re
from dataclasses import dataclass, field
from datetime import date
from statistics import median
from typing import Any, Literal

from pydantic import BaseModel

from app.agents.models import DocumentResult, FieldResult, FileResult
from app.agents.policy_rules import PolicyRule, RulePack, RuleSet

Status = Literal["pass", "fail", "refer"]
Decision = Literal["eligible", "refer", "not_eligible"]


# ---------- results (sent to the UI) ----------
class Source(BaseModel):
    """An input a check used: an extracted document field or a form value."""

    document: str
    field: str
    file: str | None = None
    page: int | None = None
    confidence: float | None = None
    needs_review: bool = False


class Citation(BaseModel):
    chunk_id: str
    source: str
    section: str | None
    page: int | None
    clause: str | None
    quote: str


class EligibilityCheck(BaseModel):
    key: str
    label: str
    status: Status
    applicant: str | None  # the applicant's value, formatted
    requirement: str  # the policy limit, formatted ("Not found in policy" if missing)
    detail: str
    citations: list[Citation] = []
    sources: list[Source] = []


class Figure(BaseModel):
    """A computed number shown above the checklist (EMI, FOIR, eligible amount...)."""

    key: str
    label: str
    value: str
    detail: str


class RulesInfo(BaseModel):
    queries: list[str]
    passages: list[str]  # chunk ids shown to the LLM
    found: int
    missing: list[str]  # criteria with no grounded rule
    rejected: list[str]
    cached: bool


class EligibilityResult(BaseModel):
    product_code: str
    product_name: str
    decision: Decision
    summary: str
    employment: Literal["salaried", "self_employed"] | None
    checks: list[EligibilityCheck]
    figures: list[Figure]
    rules: RulesInfo
    trace: list[dict[str, Any]]
    checked_on: str


# ---------- formatting ----------
def inr(x: float) -> str:
    """INR with Indian digit grouping: 4000000 -> 'INR 40,00,000'."""
    n = round(x)
    sign, s = ("-" if n < 0 else ""), str(abs(n))
    head, tail = s[:-3], s[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    return f"INR {sign}{','.join(groups + [tail]) if groups else tail}"


def pct(x: float) -> str:
    return f"{x:.2f}%"


def years(x: float) -> str:
    return f"{x:g} year{'' if x == 1 else 's'}"


def _num(v: float) -> str:
    return f"{v:g}"


# ---------- inputs ----------
@dataclass
class Fact:
    value: Any
    sources: list[Source] = field(default_factory=list)

    @property
    def review(self) -> bool:
        return any(s.needs_review for s in self.sources)


def _needs_review(f: FieldResult) -> bool:
    return bool(f.flags) or (f.confidence is not None and f.confidence < f.min_confidence)


def _source(doc: DocumentResult, file: FileResult, f: FieldResult) -> Source:
    return Source(document=doc.label, field=f.label, file=file.name, page=f.page,
                  confidence=f.confidence, needs_review=_needs_review(f))


def _present(v: Any) -> bool:
    return v is not None and v != "" and v != []


class Documents:
    """Extracted values by document key and field key."""

    def __init__(self, documents: list[DocumentResult]):
        self.by_key = {d.key: d for d in documents}

    def files(self, doc_key: str) -> list[tuple[DocumentResult, FileResult]]:
        doc = self.by_key.get(doc_key)
        return [(doc, f) for f in doc.files if not f.error] if doc else []

    @staticmethod
    def field(file: FileResult, key: str) -> FieldResult | None:
        f = next((x for x in file.fields if x.key == key and x.applicable), None)
        return f if f and _present(f.value) else None

    def first(self, doc_key: str, key: str, where: tuple[str, str] | None = None) -> Fact | None:
        for doc, file in self.files(doc_key):
            if where and not self._is(file, *where):
                continue
            if f := self.field(file, key):
                return Fact(f.value, [_source(doc, file, f)])
        return None

    def _is(self, file: FileResult, key: str, value: str) -> bool:
        f = self.field(file, key)
        return bool(f and f.value == value)

    def where(self, doc_key: str, key: str, value: str) -> list[tuple[DocumentResult, FileResult]]:
        return [(d, f) for d, f in self.files(doc_key) if self._is(f, key, value)]


def _date(v: Any) -> date | None:
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def _years_between(start: date, end: date) -> float:
    return (end - start).days / 365.25


def _completed_years(start: date, end: date) -> int:
    return end.year - start.year - ((end.month, end.day) < (start.month, start.day))


def _number(v: Any) -> float | None:
    if isinstance(v, bool) or v is None or v == "":
        return None
    try:
        return float(str(v).replace(",", ""))
    except ValueError:
        return None


def _form(values: dict[str, Any], key: str, label: str) -> Fact | None:
    n = _number(values.get(key))
    return Fact(n, [Source(document="Loan details", field=label)]) if n is not None else None


# ---------- income and obligations ----------
@dataclass
class Income:
    nmi: float  # net monthly income used for the minimum-NMI check and the FOIR slab
    for_foir: float  # eligible monthly income for FOIR (variable pay after haircut)
    basis: str
    sources: list[Source]

    @property
    def review(self) -> bool:
        return any(s.needs_review for s in self.sources)


MAX_SLIPS = 6  # P04a-4.1: variable pay averaged over 3 to 6 months


def salaried_income(docs: Documents, variable_pct: float | None) -> Income | None:
    slips = []
    for doc, file in docs.where("income_proofs", "income_document_type", "salary_slip"):
        net = docs.field(file, "net_pay")
        if not net or _number(net.value) is None:
            continue
        month = docs.field(file, "pay_month")
        comps = docs.field(file, "earnings_components")
        variable = sum(_number(c.get("amount")) or 0 for c in (comps.value if comps else [])
                       if isinstance(c, dict) and c.get("nature") == "variable")
        used = [_source(doc, file, net)] + ([_source(doc, file, comps)] if comps else [])
        slips.append((str(month.value) if month else "", _number(net.value), variable, used))
    if not slips:
        return None
    slips = sorted(slips, key=lambda s: s[0], reverse=True)[:MAX_SLIPS]
    net = sum(s[1] for s in slips) / len(slips)
    variable = sum(s[2] for s in slips) / len(slips)
    fixed = max(net - variable, 0.0)
    share = (variable_pct or 0) / 100
    basis = f"Average net pay of {len(slips)} salary slip{'s' if len(slips) > 1 else ''}"
    if variable:
        basis += (f", less average variable pay {inr(variable)}; variable pay counted at "
                  f"{_num(variable_pct)}% for FOIR" if variable_pct is not None
                  else f", less average variable pay {inr(variable)} (inclusion % not found in policy, so excluded from FOIR)")
    return Income(fixed, fixed + variable * share, basis + ".", [s for slip in slips for s in slip[3]])


def self_employed_income(docs: Documents) -> Income | None:
    years_seen = []
    for doc, file in docs.where("income_proofs", "income_document_type", "itr"):
        base = docs.field(file, "business_professional_income") or docs.field(file, "total_income")
        if not base or _number(base.value) is None:
            continue
        used = [_source(doc, file, base)]
        annual = _number(base.value)
        for key in ("depreciation", "interest_paid"):  # P04a-4.2 add-backs
            if (f := docs.field(file, key)) and _number(f.value) is not None:
                annual += _number(f.value)
                used.append(_source(doc, file, f))
        years_seen.append((annual, used))
    if not years_seen:
        return None
    monthly = sum(a for a, _ in years_seen) / len(years_seen) / 12
    basis = (f"ITR business/professional income plus depreciation and interest add-backs, averaged over "
             f"{len(years_seen)} return{'s' if len(years_seen) > 1 else ''}, divided by 12.")
    return Income(monthly, monthly, basis, [s for _, used in years_seen for s in used])


EMI_NARRATION = re.compile(r"\bE\.?M\.?I\b|\bLOANS?\b", re.I)


def detected_emis(docs: Documents) -> Fact:
    """Recurring loan EMIs debited in the bank statements (P04a-5.1): per payee, the median monthly total."""
    by_payee: dict[str, dict[str, float]] = {}
    sources: list[Source] = []
    for doc, file in docs.files("bank_statements"):
        tx = docs.field(file, "transactions")
        if not tx:
            continue
        sources.append(_source(doc, file, tx))
        for row in tx.value:
            narration, debit = str(row.get("narration") or ""), _number(row.get("debit"))
            if debit and EMI_NARRATION.search(narration):
                payee = re.sub(r"[\W\d_]+", " ", narration).strip().upper()
                month = str(row.get("date") or "")[:7]
                by_payee.setdefault(payee, {}).setdefault(month, 0.0)
                by_payee[payee][month] += debit
    total = sum(median(months.values()) for months in by_payee.values())
    return Fact(total, sources)


def emi(principal: float, annual_rate_pct: float, months: int) -> float:
    """P04a-6.1: P*r*(1+r)^n / ((1+r)^n - 1)."""
    r = annual_rate_pct / 1200
    if r == 0:
        return principal / months
    f = (1 + r) ** months
    return principal * r * f / (f - 1)


def loan_for_emi(monthly: float, annual_rate_pct: float, months: int) -> float:
    """P04a-6.4: the principal an EMI can repay (the EMI formula solved for P)."""
    r = annual_rate_pct / 1200
    if monthly <= 0:
        return 0.0
    if r == 0:
        return monthly * months
    f = (1 + r) ** months
    return monthly * (f - 1) / (r * f)


def slab_limit(rule: PolicyRule, x: float) -> float:
    for s in rule.slabs:
        if s.up_to is None or x <= s.up_to:
            return s.limit
    return rule.slabs[-1].limit


def slab_text(rule: PolicyRule, unit: str) -> str:
    parts, low = [], None
    for s in rule.slabs:
        band = f"up to {inr(s.up_to)}" if low is None else (f"above {inr(low)}" if s.up_to is None
                                                              else f"{inr(low)} - {inr(s.up_to)}")
        parts.append(f"{_num(s.limit)}% {band}")
        low = s.up_to
    return "; ".join(parts) + f" ({unit})"


# ---------- checks ----------
def _cite(*rules: PolicyRule | None) -> list[Citation]:
    """One citation per clause (or per passage when no clause id is printed); quotes are merged."""
    out: dict[tuple[str, str | None], Citation] = {}
    for r in rules:
        if not r:
            continue
        key = (r.chunk_id, r.clause)
        if key not in out:
            out[key] = Citation(chunk_id=r.chunk_id, source=r.source, section=r.section, page=r.page,
                                clause=r.clause, quote=r.quote)
        elif r.quote not in out[key].quote:
            out[key].quote += " … " + r.quote
    return list(out.values())


NOT_IN_POLICY = "Not found in policy"
NOT_ENTERED = "{} was not entered in the loan details."
DOB = "Date of birth (KYC document)"


class Checks:
    def __init__(self) -> None:
        self.items: list[EligibilityCheck] = []

    def add(self, key: str, label: str, status: Status, applicant: str | None, requirement: str, detail: str,
            rules: tuple[PolicyRule | None, ...] = (), facts: tuple[Fact | Income | None, ...] = ()) -> None:
        sources = [s for f in facts if f for s in f.sources]
        flagged = any(s.needs_review for s in sources)
        if flagged and status == "pass":
            status = "refer"
            detail += " Confirm the extracted value first: it was flagged for review."
        elif flagged and status == "fail":
            detail += " This uses an extracted value that was flagged for review."
        self.items.append(EligibilityCheck(key=key, label=label, status=status, applicant=applicant,
                                           requirement=requirement, detail=detail, citations=_cite(*rules),
                                           sources=sources))

    def no_rule(self, key: str, label: str, applicant: str | None, what: str) -> None:
        self.add(key, label, "refer", applicant, NOT_IN_POLICY,
                 f"No {what} rule was found in the policy passages, so this cannot be checked automatically.")

    def no_data(self, key: str, label: str, requirement: str, why: str, rules: tuple[PolicyRule | None, ...]) -> None:
        self.add(key, label, "refer", None, requirement, why, rules)


def _not_in_docs(what: str) -> str:
    return f"{what} was not found in the documents."


def check_home_loan(rules: RuleSet, documents: list[DocumentResult], values: dict[str, Any],
                    bureau: dict[str, Any] | None, today: date | None = None) -> tuple[list[EligibilityCheck], list[Figure], str | None]:
    """All home loan checks. `bureau` is the applicant's bureau record, or None if not available."""
    today = today or date.today()
    docs = Documents(documents)
    c = Checks()
    figures: list[Figure] = []

    # ---- applicant profile ----
    proof = docs.first("employer_business_proof", "proof_type")
    income_type = docs.first("income_proofs", "income_document_type")
    employment = None
    if proof:
        employment = {"employment": "salaried", "business": "self_employed"}.get(proof.value)
    elif income_type:
        employment = {"salary_slip": "salaried", "itr": "self_employed"}.get(income_type.value)
    who = employment or "all"
    profile = {"salaried": "salaried", "self_employed": "self-employed"}.get(employment or "", "applicants")

    dob = docs.first("kyc_ovd", "date_of_birth")
    birth = _date(dob.value) if dob else None
    age = _years_between(birth, today) if birth else None
    completed = _completed_years(birth, today) if birth else None
    amount = _form(values, "loan_amount", "Loan amount")
    tenure = _form(values, "loan_tenure_years", "Tenure")

    # ---- age ----
    r = rules.get("min_age_years")
    if not r:
        c.no_rule("age_min", "Minimum age", years(completed) if completed is not None else None, "minimum age")
    elif completed is None:
        c.no_data("age_min", "Minimum age", f"At least {years(r.value)}", _not_in_docs(DOB), (r,))
    else:
        ok = completed >= r.value
        c.add("age_min", "Minimum age", "pass" if ok else "fail", years(completed), f"At least {years(r.value)}",
              f"Age at application is {completed} completed years.", (r,), (dob,))

    r_sal, r_se = rules.get("max_age_years", "salaried"), rules.get("max_age_years", "self_employed")
    r = rules.get("max_age_years", who) if employment else None
    if not (r_sal or r_se):
        c.no_rule("age_max", "Maximum age at application", years(completed) if completed is not None else None, "maximum age")
    elif completed is None:
        c.no_data("age_max", "Maximum age at application",
                  " / ".join(f"{years(x.value)} ({n})" for x, n in ((r_sal, "salaried"), (r_se, "self-employed")) if x),
                  _not_in_docs(DOB), (r_sal, r_se))
    elif r:
        ok = completed <= r.value
        c.add("age_max", "Maximum age at application", "pass" if ok else "fail", years(completed),
              f"At most {years(r.value)} ({profile})", f"Applies to {profile} applicants.", (r,), (dob, proof or income_type))
    else:  # employment type unknown: fine only if under both limits
        limit = min(x.value for x in (r_sal, r_se) if x)
        ok = completed <= limit
        c.add("age_max", "Maximum age at application", "pass" if ok else "refer", years(completed),
              " / ".join(f"{years(x.value)} ({n})" for x, n in ((r_sal, "salaried"), (r_se, "self-employed")) if x),
              "Employment type was not identified from the documents." + ("" if ok else " The limit depends on it."),
              (r_sal, r_se), (dob,))

    # ---- tenure and age at maturity ----
    r = rules.get("max_tenure_years")
    if not r:
        c.no_rule("tenure", "Loan tenure", years(tenure.value) if tenure else None, "maximum tenure")
    elif not tenure:
        c.no_data("tenure", "Loan tenure", f"At most {years(r.value)}", NOT_ENTERED.format("Tenure"), (r,))
    else:
        c.add("tenure", "Loan tenure", "pass" if tenure.value <= r.value else "fail", years(tenure.value),
              f"At most {years(r.value)}", "Requested tenure from the loan details.", (r,), (tenure,))

    r = rules.get("max_age_at_maturity_years")
    maturity = age + tenure.value if age is not None and tenure else None
    if not r:
        c.no_rule("age_maturity", "Age at loan maturity", None, "age-at-maturity")
    elif maturity is None:
        c.no_data("age_maturity", "Age at loan maturity", f"At most {years(r.value)}",
                  _not_in_docs(DOB) if age is None else NOT_ENTERED.format("Tenure"), (r,))
    else:
        c.add("age_maturity", "Age at loan maturity", "pass" if maturity <= r.value else "fail", f"{maturity:.1f} years",
              f"At most {years(r.value)}", f"Current age {age:.1f} years plus tenure {years(tenure.value)}.",
              (r,), (dob, tenure))

    # ---- loan amount ----
    r_min, r_max = rules.get("min_loan_amount_inr"), rules.get("max_loan_amount_inr")
    if not (r_min and r_max):
        c.no_rule("loan_amount", "Loan amount", inr(amount.value) if amount else None, "loan amount range")
    elif not amount:
        c.no_data("loan_amount", "Loan amount", f"{inr(r_min.value)} - {inr(r_max.value)}",
                  NOT_ENTERED.format("Loan amount"), (r_min, r_max))
    else:
        ok = r_min.value <= amount.value <= r_max.value
        c.add("loan_amount", "Loan amount", "pass" if ok else "fail", inr(amount.value),
              f"{inr(r_min.value)} - {inr(r_max.value)}", "Requested amount from the loan details.", (r_min, r_max), (amount,))

    # ---- income ----
    r_var = rules.get("variable_pay_inclusion_pct")
    income = (salaried_income(docs, r_var.value if r_var else None) if employment == "salaried"
              else self_employed_income(docs) if employment == "self_employed" else None)
    r = rules.get("min_nmi_inr")
    if not r:
        c.no_rule("nmi", "Net monthly income", inr(income.nmi) if income else None, "minimum NMI")
    elif not income:
        c.no_data("nmi", "Net monthly income", f"At least {inr(r.value)} per month",
                  _not_in_docs("Monthly income (net pay on salary slips, or ITR income)") if employment
                  else "Employment type was not identified, so income could not be assessed.", (r,))
    else:
        c.add("nmi", "Net monthly income", "pass" if income.nmi >= r.value else "fail", inr(income.nmi),
              f"At least {inr(r.value)} per month", income.basis, (r, r_var), (income,))

    # ---- experience / vintage ----
    if employment == "salaried":
        r_cur, r_tot = rules.get("min_current_experience_years", "salaried"), rules.get("min_total_experience_years", "salaried")
        doj = docs.first("employer_business_proof", "date_of_joining", ("proof_type", "employment"))
        joined = _date(doj.value) if doj else None
        served = round(_years_between(joined, today), 1) if joined else None
        shown = f"{served:g} years" if served is not None else None
        if not r_cur:
            c.no_rule("experience_current", "Experience in current job", shown, "current-employment")
        elif served is None:
            c.no_data("experience_current", "Experience in current job", f"At least {years(r_cur.value)}",
                      _not_in_docs("Date of joining (employment proof)"), (r_cur,))
        else:
            c.add("experience_current", "Experience in current job", "pass" if served >= r_cur.value else "fail", shown,
                  f"At least {years(r_cur.value)}", f"Since the date of joining, {joined.isoformat()}.", (r_cur,), (doj,))
        if not r_tot:
            c.no_rule("experience_total", "Total work experience", shown, "total-experience")
        elif served is not None and served >= r_tot.value:
            c.add("experience_total", "Total work experience", "pass", f"At least {shown}", f"At least {years(r_tot.value)}",
                  "The current job alone meets the minimum.", (r_tot,), (doj,))
        else:
            c.add("experience_total", "Total work experience", "refer", shown, f"At least {years(r_tot.value)}",
                  "Earlier employment is not in the documents; confirm total experience with the applicant.", (r_tot,), (doj,))
    elif employment == "self_employed":
        r = rules.get("min_business_vintage_years", "self_employed")
        start = docs.first("employer_business_proof", "business_start_date", ("proof_type", "business"))
        began = _date(start.value) if start else None
        vintage = round(_years_between(began, today), 1) if began else None
        if not r:
            c.no_rule("vintage", "Business vintage", f"{vintage:g} years" if vintage is not None else None, "business vintage")
        elif vintage is None:
            c.no_data("vintage", "Business vintage", f"At least {years(r.value)}",
                      _not_in_docs("Business start date (business proof)"), (r,))
        else:
            c.add("vintage", "Business vintage", "pass" if vintage >= r.value else "fail", f"{vintage:g} years",
                  f"At least {years(r.value)}", f"Since the business start date, {began.isoformat()}.", (r,), (start,))
    else:
        c.add("experience", "Experience / business vintage", "refer", None, "Depends on employment type",
              "Employment type was not identified: upload employment or business proof.")

    # ---- property value and LTV ----
    r_basis = rules.get("property_value_basis")
    agreement = docs.first("property_agreement", "agreement_value")
    market = docs.first("valuation_legal_reports", "market_value", ("report_type", "valuation"))
    values_seen = [f for f in (agreement, market) if f and _number(f.value) is not None]
    property_value = min(_number(f.value) for f in values_seen) if values_seen else None
    basis = ("Lower of agreement value and valuer's market value." if len(values_seen) == 2
             else "Agreement value only: no valuation report was uploaded, so re-check after valuation."
             if agreement and values_seen else "Valuer's market value only." if values_seen else "")

    r = rules.get("ltv_cap_pct")
    ltv = amount.value / property_value * 100 if amount and property_value else None
    if not r:
        c.no_rule("ltv", "Loan-to-value (LTV)", pct(ltv) if ltv is not None else None, "LTV")
    elif ltv is None:
        c.no_data("ltv", "Loan-to-value (LTV)", slab_text(r, "by property value"),
                  _not_in_docs("Property value (agreement value or valuer's market value)") if amount
                  else NOT_ENTERED.format("Loan amount"), (r,))
    else:
        cap = slab_limit(r, property_value)
        c.add("ltv", "Loan-to-value (LTV)", "pass" if ltv <= cap else "fail", pct(ltv), f"At most {_num(cap)}%",
              f"{inr(amount.value)} on a property value of {inr(property_value)}. {basis}",
              (r, r_basis), (amount, *values_seen))

    # ---- rate, EMI, FOIR ----
    r_rllr, r_spread = rules.get("rllr_pct"), rules.get("product_spread_pct")
    rate = r_rllr.value + r_spread.value if r_rllr and r_spread else None
    months = int(round(tenure.value * 12)) if tenure else None
    proposed = emi(amount.value, rate, months) if amount and rate is not None and months else None
    obligations = detected_emis(docs)
    bureau_emis = sum(_number(x.get("emi")) or 0 for x in (bureau or {}).get("active_loans") or [] if isinstance(x, dict))
    existing = obligations.value + bureau_emis
    obligations_note = (f"Existing EMIs {inr(existing)} ("
                        + ("bureau-reported loans plus " if bureau else "bureau not available; only ")
                        + "recurring EMI debits in the bank statements).")
    if rate is not None:
        figures.append(Figure(key="rate", label="Indicative rate", value=pct(rate),
                              detail=f"RLLR {_num(r_rllr.value)}% + home loan spread {_num(r_spread.value)}%. "
                                     "Risk spread by grade (P06-4.2) is added at pricing."))
    if proposed is not None:
        figures.append(Figure(key="emi", label="Proposed EMI", value=inr(proposed),
                              detail=f"{inr(amount.value)} over {months} months at {pct(rate)}."))
    figures.append(Figure(key="obligations", label="Existing obligations", value=inr(existing), detail=obligations_note))

    r = rules.get("foir_cap_pct")
    foir = (existing + proposed) / income.for_foir * 100 if income and income.for_foir > 0 and proposed is not None else None
    if not r:
        c.no_rule("foir", "FOIR", pct(foir) if foir is not None else None, "FOIR")
    elif foir is None:
        why = ("Monthly income could not be assessed." if not income
               else "The interest rate (RLLR or product spread) was not found in policy." if rate is None
               else "Loan amount or tenure was not entered in the loan details.")
        c.no_data("foir", "FOIR", slab_text(r, "by NMI"), why, (r,))
    else:
        cap = slab_limit(r, income.nmi)
        c.add("foir", "FOIR", "pass" if foir <= cap else "fail", pct(foir), f"At most {_num(cap)}%",
              f"(Existing EMIs {inr(existing)} + proposed EMI {inr(proposed)}) / eligible income {inr(income.for_foir)}. "
              f"Cap set by NMI {inr(income.nmi)}.", (r, r_rllr, r_spread), (income, amount, tenure, obligations))

    # ---- stress test ----
    r_up, r_down = rules.get("stress_rate_increase_pct"), rules.get("stress_income_reduction_pct")
    if not (r_up and r_down):
        c.no_rule("stress", "Stress test", None, "stress test")
    elif foir is None or not r:
        c.no_data("stress", "Stress test", f"Rate +{_num(r_up.value)}%, income -{_num(r_down.value)}%",
                  "Needs the FOIR inputs, which are incomplete (see FOIR).", (r_up, r_down))
    else:
        cap = slab_limit(r, income.nmi)
        stressed_emi = emi(amount.value, rate + r_up.value, months)
        stressed_income = income.for_foir * (1 - r_down.value / 100)
        stressed = (existing + stressed_emi) / stressed_income * 100
        c.add("stress", "Stress test", "pass" if stressed <= cap else "refer", pct(stressed),
              f"Rate +{_num(r_up.value)}%, income -{_num(r_down.value)}%",
              f"Stressed EMI {inr(stressed_emi)} at {pct(rate + r_up.value)} on income {inr(stressed_income)}. "
              + ("Within the FOIR cap." if stressed <= cap else
                 f"Above the {_num(cap)}% FOIR cap: the policy leaves stressed affordability to the underwriter."),
              (r_up, r_down, r), (income, amount, tenure))

    # ---- eligible amount (figures only) ----
    if income and rate is not None and months and r:
        cap = slab_limit(r, income.nmi)
        max_emi = income.for_foir * cap / 100 - existing
        by_income = loan_for_emi(max_emi, rate, months)
        limits = [("income", by_income)]
        r_ltv = rules.get("ltv_cap_pct")
        if property_value and r_ltv:
            limits.append(("LTV", property_value * slab_limit(r_ltv, property_value) / 100))
        if r_max:
            limits.append(("policy maximum", r_max.value))
        name, best = min(limits, key=lambda x: x[1])
        figures.append(Figure(key="eligible_amount", label="Maximum eligible loan", value=inr(max(best, 0)),
                              detail="Lowest of " + ", ".join(f"{n} {inr(max(v, 0))}" for n, v in limits) + f" (limited by {name})."))

    # ---- bureau ----
    r_ok, r_refer = rules.get("min_score_approve"), rules.get("min_score_refer")
    score = _number((bureau or {}).get("bureau_score"))
    bureau_src = Fact(score, [Source(document="Credit bureau", field="Bureau score")])
    if not r_ok:
        c.no_rule("bureau_score", "Bureau score", _num(score) if score is not None else None, "bureau score")
    elif score is None:
        c.add("bureau_score", "Bureau score", "refer", None, f"At least {_num(r_ok.value)} to approve",
              "No bureau record was found for this PAN. Pull the bureau report.", (r_ok, r_refer))
    else:
        status = "pass" if score >= r_ok.value else "refer" if r_refer and score >= r_refer.value else "fail"
        c.add("bureau_score", "Bureau score", status, _num(score), f"At least {_num(r_ok.value)} to approve"
              + (f"; {_num(r_refer.value)}+ is referred" if r_refer else ""),
              {"pass": "Approve-eligible grade.", "refer": "Refer grade.", "fail": "Decline grade."}[status],
              (r_ok, r_refer), (bureau_src,))

    r_dpd, r_adverse = rules.get("dpd_lookback_months"), rules.get("adverse_bureau_status")
    requirement = (f"No 30+ DPD in the last {_num(r_dpd.value)} months" if r_dpd else NOT_IN_POLICY) + \
                  ("; no written-off, settled or suit-filed status" if r_adverse else "")
    flags = [str(f) for f in (bureau or {}).get("dpd_flags") or []]
    if not (r_dpd or r_adverse):
        c.no_rule("bureau_hygiene", "Bureau hygiene", None, "bureau hygiene")
    elif bureau is None:
        c.add("bureau_hygiene", "Bureau hygiene", "refer", None, requirement,
              "No bureau record was found for this PAN. Pull the bureau report.", (r_dpd, r_adverse))
    else:
        bad = [f for f in flags if re.search(r"written|settled|suit|\b(?:[3-9]\d|\d{3,})\s*\+?\s*dpd", f, re.I)]
        status = "fail" if bad else "refer" if flags else "pass"
        c.add("bureau_hygiene", "Bureau hygiene", status, ", ".join(flags) or "No adverse flags", requirement,
              f"Bureau flags: {', '.join(flags)}." if flags else "The bureau record shows no DPD or adverse status.",
              (r_dpd, r_adverse), (Fact(flags, [Source(document="Credit bureau", field="DPD flags")]),))

    # ---- property title ----
    r = rules.get("clear_title_required")
    title = docs.first("valuation_legal_reports", "title_opinion", ("report_type", "legal"))
    encumbrance = docs.first("property_documents", "encumbrance_status")
    if not r:
        c.no_rule("title", "Clear property title", title.value if title else None, "property title")
    elif not title:
        c.add("title", "Clear property title", "refer", None, "Clear and marketable title, acceptable legal opinion",
              "No legal title report was uploaded." + (" Property documents show it as encumbered."
                                                      if encumbrance and encumbrance.value == "encumbered" else ""),
              (r,), (encumbrance,))
    else:
        clear = title.value == "clear"
        encumbered = bool(encumbrance and encumbrance.value == "encumbered")
        status = "fail" if not clear else "refer" if encumbered else "pass"
        c.add("title", "Clear property title", status, "Clear" if clear else "Not clear",
              "Clear and marketable title, acceptable legal opinion",
              "Legal opinion: title " + ("clear." if clear else "not clear.")
              + (" Property documents show an encumbrance to be released." if encumbered else ""),
              (r,), (title, encumbrance))

    return c.items, figures, employment


def assess(product_code: str, product_name: str, pack: RulePack, rules: RuleSet, documents: list[DocumentResult],
           values: dict[str, Any], bureau: dict[str, Any] | None, cached: bool) -> EligibilityResult:
    """The full eligibility result for one application."""
    checks, figures, employment = check_home_loan(rules, documents, values, bureau)
    decision, summary = decide(checks)
    found = {r.criterion for r in rules.rules}
    missing = [c.key for c in pack.criteria if c.key not in found]

    def step(action: str, detail: str) -> dict[str, Any]:
        return {"agent": "A4", "action": action, "document": None, "detail": detail}

    trace = [
        step("retrieve", f"{'Cached' if cached else 'Searched'} {len(rules.queries)} policy queries: "
                         f"{len(rules.passages)} passages ({', '.join(p.chunk_id for p in rules.passages)})."),
        step("rules", f"{len(rules.rules)} rules grounded in the policy text"
                      + (f", {len(rules.rejected)} rejected" if rules.rejected else "")
                      + (f"; not found: {', '.join(missing)}" if missing else "") + "."),
        step("bureau", "Bureau record found." if bureau else "No bureau record for this PAN."),
        step("check", summary),
    ]
    return EligibilityResult(
        product_code=product_code, product_name=product_name, decision=decision, summary=summary,
        employment=employment, checks=checks, figures=figures,
        rules=RulesInfo(queries=rules.queries, passages=[p.chunk_id for p in rules.passages], found=len(rules.rules),
                        missing=missing, rejected=rules.rejected, cached=cached),
        trace=trace, checked_on=date.today().isoformat(),
    )


def decide(checks: list[EligibilityCheck]) -> tuple[Decision, str]:
    fails = [c for c in checks if c.status == "fail"]
    refers = [c for c in checks if c.status == "refer"]
    passed = len(checks) - len(fails) - len(refers)
    counts = f"{passed} of {len(checks)} checks passed"
    if fails:
        return "not_eligible", f"Not eligible: {counts}; failed {', '.join(c.label for c in fails)}."
    if refers:
        return "refer", f"Refer: {counts}; {len(refers)} need{'s' if len(refers) == 1 else ''} review ({', '.join(c.label for c in refers)})."
    return "eligible", f"Eligible: all {len(checks)} checks passed."
