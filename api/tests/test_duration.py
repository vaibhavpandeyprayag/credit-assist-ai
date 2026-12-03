"""Duration answers ('2 years 3 months') for '..._years' and '..._months' questions."""
import pytest

from app.agents.intake.tools import validate
from app.services.parsing import parse_duration
from app.specs.models import ApplicationDetail


def detail(key: str, type_: str = "number", lo: float | None = None, hi: float | None = None) -> ApplicationDetail:
    return ApplicationDetail(source_chunk_id="c1", key=key, question="?", type=type_, allowed_values=[],
                             min_value=lo, max_value=hi, asked_when="true")


@pytest.mark.parametrize("raw,unit,expected", [
    ("2 years 3 months", "years", 2.25),
    ("2 years 3 months", "months", 27),
    ("2 yrs 6 mos", "years", 2.5),
    ("2y 3m", "years", 2.25),
    ("18 months", "years", 1.5),
    ("1.5 years", "months", 18),
    ("24", "years", None),  # no unit: left to parse_number
])
def test_parse_duration(raw, unit, expected):
    assert parse_duration(raw, unit) == (pytest.approx(expected) if expected is not None else None)


def test_experience_keeps_the_months():
    assert validate(detail("total_experience_years"), "2 years 3 months") == (True, pytest.approx(2.25), "")
    assert validate(detail("current_employment_years"), "2 years") == (True, 2, "")


def test_plain_number_unchanged():
    assert validate(detail("applicant_age_years", "integer", 21, 70), "24") == (True, 24, "")


def test_tenure_in_years_becomes_months():
    assert validate(detail("requested_tenure_months", "integer", 12, 360), "2 years") == (True, 24, "")


def test_non_duration_questions_unchanged():
    ok, v, _ = validate(detail("loan_amount_inr", "amount"), "25 lakh")
    assert ok and v == 2_500_000
