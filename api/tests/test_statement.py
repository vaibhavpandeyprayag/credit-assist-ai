"""Bank statement parsing: a row is a debit or a credit, never both; ordinary rows are unchanged."""
from pathlib import Path

import pytest

from app.services import statement as s
from app.services.statement import Row

SAMPLE = Path(__file__).resolve().parents[1] / "corpus" / "Uploadables" / "Customer1" / "BankStatements.pdf"


def rows(*items):
    return [Row(date="2025-08-01", page=1, narration=[n], debit=d, credit=c, balance=b) for n, d, c, b in items]


def test_ordinary_rows_are_unchanged():
    rs = rows(("UPI GROCERIES", 3100.0, None, 371900.0), ("SALARY", None, 55000.0, 426900.0))
    assert s.reconcile(rs, 375000.0) == []
    assert [(r.debit, r.credit, r.note) for r in rs] == [(3100.0, None, None), (None, 55000.0, None)]


def test_wrong_column_is_still_swapped():
    rs = rows(("SALARY", 55000.0, None, 430000.0))  # read under Debit, but the balance went up
    assert s.reconcile(rs, 375000.0) == []
    assert (rs[0].debit, rs[0].credit) == (None, 55000.0)


def test_same_amount_in_both_columns_with_unchanged_balance_is_left_out():
    rs = rows(("INTEREST CREDIT", 661.0, 661.0, 408911.0))
    assert s.reconcile(rs, 408911.0) == []  # the balances agree: not a reconciliation problem
    r = rs[0]
    assert (r.debit, r.credit) == (None, None)
    assert "both debit and credit" in r.note and r.issue is None


def test_both_columns_keeps_the_amount_the_balance_confirms():
    rs = rows(("INTEREST CREDIT", 661.0, 661.0, 409572.0))  # the balance rose by 661: it is a credit
    assert s.reconcile(rs, 408911.0) == []
    assert (rs[0].debit, rs[0].credit) == (None, 661.0)


def test_different_amounts_in_both_columns_are_flagged():
    rs = rows(("ODD ROW", 100.0, 250.0, 1000.0))
    problems = s.reconcile(rs, 5000.0)
    assert problems and "both a debit and a credit" in problems[0]


@pytest.mark.skipif(not SAMPLE.is_file(), reason="sample statement not present")
def test_sample_statement_figures():
    st = s.parse(SAMPLE.read_bytes(), "pdf")
    assert len(st.rows) == 27 and st.reliable
    assert not any(r["debit"] and r["credit"] for r in st.rows)
    salary = s.aggregate(st, {"op": "last", "column": "credit", "label": None, "window_days": None}, [None] * 27)
    assert salary == 55000.0  # was 702.00: an interest row read as both debit and credit
