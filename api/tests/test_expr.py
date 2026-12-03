import math
from datetime import date

import pytest

from app.specs import expr
from app.specs.expr import UNKNOWN, ExprError, evaluate


# ---------- whitelist ----------
@pytest.mark.parametrize("src", [
    "__import__('os').system('dir')",
    "x.__class__",
    "open('secrets.txt')",
    "eval('1+1')",
    "(lambda: 1)()",
    "x[0]",
    "x ** 2",
    "x // 2",
    "[i for i in range(3)]",
    "f'{x}'",
    "x if y else z",
    "None",
    "min(*values)",
    "max(**kw)",
    "slab(table, x)",
    "a; b",
    "x := 1",
    "Foo + 1",
])
def test_whitelist_rejects(src):
    with pytest.raises(ExprError):
        expr.validate(src)


@pytest.mark.parametrize("src", [
    "applicant_age_years >= 21",
    "employment_type = 'Salaried'",
    "bureau_status_code not in ['written-off', 'settled', 'suit-filed']",
    "if(property_type == 'Under construction', hl_plan_approval_status == 'Yes', true)",
    "min(agreement_value_inr, valuer_value_inr)",
    "emi(principal_inr, base_rate_pct, requested_tenure_months)",
    "slab('nmi_foir', nmi_monthly_inr)",
    "years_between(hl_ovd_date_of_birth, today()) >= 21",
    "proposed_loan_inr / property_value_for_ltv_inr × 100",
    "not (a > 1) or b < 2",
])
def test_whitelist_accepts(src):
    expr.validate(src)


def test_unknown_slab_table_rejected():
    with pytest.raises(ExprError):
        expr.validate("slab('missing', x)", slab_tables={"other"})


def test_names():
    assert expr.names("emi(principal_inr, rate_pct, n) + min(a, 2)") == {"principal_inr", "rate_pct", "n", "a"}


# ---------- Unknown propagation ----------
def test_missing_input_is_unknown():
    assert evaluate("x + 1", {}) is UNKNOWN
    assert evaluate("x >= 21", {"x": None}) is UNKNOWN
    assert evaluate("x >= 21", {"x": ""}) is UNKNOWN


@pytest.mark.parametrize("src", [
    "a * 2 + b", "a > 1 and b > 1", "a > 10 or b > 1", "not b", "min(a, b)", "abs(b)",
    "emi(a, b, 12)", "b in ['x']", "round(b, 2)", "if(b > 1, 1, 0)",
])
def test_unknown_propagates(src):
    assert evaluate(src, {"a": 5}) is UNKNOWN


def test_if_evaluates_only_selected_branch():
    src = "if(property_type == 'Under construction', plan == 'Yes', true)"
    assert evaluate(src, {"property_type": "Completed"}) is True
    assert evaluate(src, {"property_type": "Under construction"}) is UNKNOWN
    assert evaluate(src, {"property_type": "under construction", "plan": "yes"}) is True


def test_known_part_decides_and_or():
    # False and Unknown is False; True or Unknown is True; otherwise a missing part stays Unknown.
    assert evaluate("a > 10 and b < 3", {"a": 5}) is False
    assert evaluate("a > 1 or b < 3", {"a": 5}) is True
    assert evaluate("a > 1 and b < 3", {"a": 5}) is UNKNOWN
    assert evaluate("a > 10 or b < 3", {"a": 5}) is UNKNOWN
    assert evaluate("a > 1 and b < 3", {"a": 5, "b": 1}) is True
    assert evaluate("a > 10 or b < 3", {"a": 5, "b": 9}) is False
    # The round-tripping rule: amounts differ by 52.42 %, gap in days missing -> the rule passes.
    src = "not (round_trip_amount_variance_pct <= 2 and round_trip_gap_days <= 3)"
    assert evaluate(src, {"round_trip_amount_variance_pct": 52.42}) is True
    assert evaluate(src, {"round_trip_amount_variance_pct": 1.5}) is UNKNOWN


def test_division_by_zero_is_unknown():
    assert evaluate("a / b", {"a": 1, "b": 0}) is UNKNOWN


def test_text_comparison_ignores_case_and_spaces():
    assert evaluate("t = 'Salaried'", {"t": " salaried "}) is True
    assert evaluate("t in ['CR1', 'CR2']", {"t": "cr2"}) is True
    assert evaluate("t not in ['written-off']", {"t": "Clean"}) is True


def test_policy_notation():
    assert evaluate("a × 70 / 100", {"a": 1000}) == pytest.approx(700)
    assert evaluate("a − 1 ≤ 9", {"a": 10}) is True


# ---------- emi / pv ----------
def test_emi_matches_standard_formula():
    p, rate, n = 3_000_000, 8.5, 240
    r = rate / 1200
    expected = p * r * (1 + r) ** n / ((1 + r) ** n - 1)
    assert evaluate("emi(p, rate, n)", {"p": p, "rate": rate, "n": n}) == pytest.approx(expected)
    assert round(expr.emi(3_000_000, 8.5, 240), 2) == pytest.approx(26034.70, abs=0.01)


def test_pv_inverts_emi():
    e = expr.emi(2_500_000, 9.0, 180)
    assert expr.pv(e, 9.0, 180) == pytest.approx(2_500_000, rel=1e-9)


def test_zero_rate():
    assert expr.emi(120_000, 0, 12) == pytest.approx(10_000)
    assert expr.pv(10_000, 0, 12) == pytest.approx(120_000)


def test_years_between_and_today():
    v = evaluate("years_between(dob, today())", {"dob": "2000-06-20"}, today_fn=lambda: date(2026, 6, 20))
    assert math.floor(v) == 26
    assert evaluate("years_between('20-06-2000', '2026-06-19') < 26", {}) is True


@pytest.mark.parametrize("month,today,months", [
    ("2026-09", date(2026, 12, 1), 3),
    ("2026-09", date(2026, 12, 31), 3),
    ("2026-08", date(2026, 12, 3), 4),
    ("2026-12", date(2026, 12, 3), 0),
    ("2025-11", date(2026, 1, 15), 2),  # across a year end
    ("2027-01", date(2026, 12, 3), -1),  # a month after today
])
def test_months_between_counts_calendar_months(month, today, months):
    assert evaluate("months_between(m, today())", {"m": month}, today_fn=lambda: today) == months


def test_salary_slip_recency_rule():
    rule = "months_between(slip_month, today()) <= 3"
    dec_3 = lambda: date(2026, 12, 3)  # noqa: E731
    assert evaluate(rule, {"slip_month": "2026-09"}, today_fn=dec_3) is True
    assert evaluate(rule, {"slip_month": "2026-08"}, today_fn=dec_3) is False
    assert evaluate(rule, {}, today_fn=dec_3) is UNKNOWN


# ---------- slab lookup ----------
FOIR = [
    {"lower": None, "upper": 50000, "lower_inclusive": False, "upper_inclusive": True, "match": None, "value": 50},
    {"lower": 50000, "upper": 100000, "lower_inclusive": False, "upper_inclusive": True, "match": None, "value": 55},
    {"lower": 100000, "upper": None, "lower_inclusive": False, "upper_inclusive": True, "match": None, "value": 60},
]
GRADE = [
    {"lower": None, "upper": None, "lower_inclusive": False, "upper_inclusive": False, "match": "CR1", "value": 0.0},
    {"lower": None, "upper": None, "lower_inclusive": False, "upper_inclusive": False, "match": "CR3", "value": 0.5},
]


@pytest.mark.parametrize("nmi,cap", [(25000, 50), (50000, 50), (50000.01, 55), (100000, 55), (100001, 60)])
def test_slab_ranges(nmi, cap):
    assert evaluate("slab('foir', nmi)", {"nmi": nmi}, {"foir": FOIR}) == cap


def test_slab_text_match():
    assert evaluate("slab('grade', g)", {"g": "cr3"}, {"grade": GRADE}) == 0.5


def test_slab_no_row_or_unknown_input():
    assert evaluate("slab('grade', g)", {"g": "CR9"}, {"grade": GRADE}) is UNKNOWN
    assert evaluate("slab('foir', nmi)", {}, {"foir": FOIR}) is UNKNOWN


def test_slab_in_rule():
    values = {"foir_pct": 52, "nmi": 80000}
    assert evaluate("foir_pct <= slab('foir', nmi)", values, {"foir": FOIR}) is True
