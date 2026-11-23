"""Bank statements in code: parse the transaction table into rows, label narrations by keywords, and
compute every numeric aggregate (reused from the existing extractors/bank_statement.py parser).

The LLM never computes a number here: it only labels narrations the keywords leave ambiguous
(agents/extraction), and these functions do the arithmetic.
"""
from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any

from app.services.pages import Line, Page, read_lines

MONTHS = "jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec"
DATE = rf"(\d{{1,2}}[/.-]\d{{1,2}}[/.-]\d{{2,4}}|\d{{1,2}}[ -]?(?:{MONTHS})[a-z]*[ -]?\d{{2,4}}|\d{{4}}-\d{{2}}-\d{{2}})"
DATE_AT_START = re.compile(rf"^\s*{DATE}(.*)$", re.I)
DATE_ONLY = re.compile(rf"^\s*{DATE}\s*$", re.I)
AMOUNT = re.compile(r"^(?:rs\.?|inr|₹)?\s*(\()?(-)?((?:\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d{1,2})?)\)?\s*(cr|dr)?$", re.I)
DATE_FORMATS = ["%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%d/%m/%y", "%d-%m-%y", "%d.%m.%y", "%Y-%m-%d",
                "%d %b %Y", "%d-%b-%Y", "%d%b%Y", "%d %b %y", "%d-%b-%y", "%d %B %Y", "%d-%B-%Y"]
OPENING = re.compile(r"opening\s*balance|balance\s*(?:b/?f|brought\s*forward)", re.I)
CLOSING = re.compile(r"closing\s*balance|balance\s*(?:c/?f|carried\s*forward)", re.I)
HEADER_WORDS = {"debit": ("debit", "withdrawal", "withdrawals", "dr"), "credit": ("credit", "deposit", "deposits", "cr"),
                "balance": ("balance",)}
TOLERANCE = 0.01


def parse_amount(text: str) -> float | None:
    m = AMOUNT.match(text.strip())
    if not m or ("." not in m.group(3) and "," not in m.group(3)):
        return None  # plain integers (cheque or reference numbers) are not amounts
    value = float(m.group(3).replace(",", ""))
    negative = bool(m.group(1) or m.group(2)) or (m.group(4) or "").lower() == "dr"
    return -value if negative else value


def parse_date(text: str) -> str | None:
    t = re.sub(r"\s+", " ", text.strip())
    spaced = re.sub(r"(?<=\d)(?=[A-Za-z])|(?<=[A-Za-z])(?=\d)", " ", t)
    for candidate in dict.fromkeys((t, spaced)):
        for fmt in DATE_FORMATS:
            try:
                return datetime.strptime(candidate, fmt).date().isoformat()
            except ValueError:
                continue
    return None


@dataclass
class Row:
    date: str
    page: int
    narration: list[str] = field(default_factory=list)
    debit: float | None = None
    credit: float | None = None
    balance: float | None = None
    issue: str | None = None  # a problem: the row does not reconcile or cannot be read
    note: str | None = None  # read and reconciled, but something about it is worth showing

    def as_dict(self) -> dict[str, Any]:
        return {"date": self.date, "page": self.page, "narration": " ".join(self.narration).strip(),
                "debit": self.debit, "credit": self.credit, "balance": self.balance,
                "note": self.issue or self.note}


def _letters(text: str) -> str:
    return re.sub(r"[^a-z]", "", text.lower())


def _header_columns(line: Line) -> dict[str, float] | None:
    cols: dict[str, float] = {}
    for cell in line.cells:
        word = _letters(cell.text)
        for col, names in HEADER_WORDS.items():
            if col not in cols and (word in names or any(len(n) > 2 and n in word for n in names)):
                cols[col] = cell.center
    return cols if "balance" in cols and ("debit" in cols or "credit" in cols) else None


def _cells(line: Line) -> list[tuple[str, float]]:
    """(text, x centre) per cell; a trailing amount fused with other text ("SAMPLE 4,500.00") is split off."""
    out: list[tuple[str, float]] = []
    for c in line.cells:
        head, _, last = c.text.rpartition(" ")
        if head and parse_amount(last) is not None and parse_amount(c.text) is None:
            share = len(last) / max(len(c.text), 1)
            out.append((head, c.x0 + (c.x1 - c.x0) * (1 - share) / 2))
            out.append((last, c.x1 - (c.x1 - c.x0) * share / 2))
        else:
            out.append((c.text, c.center))
    return out


def _split_line(line: Line) -> tuple[str | None, list[str], list[tuple[float, float]]]:
    cells = _cells(line)
    day = None
    m = DATE_AT_START.match(cells[0][0])
    if m and (day := parse_date(m.group(1))):
        rest = m.group(2).strip()
        cells = ([(rest, cells[0][1])] if rest else []) + cells[1:]
    texts, amounts = [], []
    for text, x in cells:
        value = parse_amount(text)
        if value is None:
            if not DATE_ONLY.match(text):  # a value-date column is not narration
                texts.append(text)
        else:
            amounts.append((value, x))
    return day, texts, amounts


def _assign(row: Row, amounts: list[tuple[float, float]], cols: dict[str, float] | None) -> None:
    if not amounts:
        row.issue = "no amounts"
        return
    if cols:
        used: set[str] = set()
        for value, x in amounts:
            col = min(cols, key=lambda k: abs(cols[k] - x))
            if col in used:
                row.issue = "two amounts under one heading"
            used.add(col)
            setattr(row, col, value if col == "balance" else abs(value))
        return
    row.balance = amounts[-1][0]
    if len(amounts) == 2:
        row.debit, row.issue = abs(amounts[0][0]), "direction unknown"
    elif len(amounts) > 2:
        row.issue = "too many amounts"


MAX_WRAPPED_LINES = 2  # narration continuation lines kept per row


def parse_rows(pages: list[Page]) -> tuple[list[Row], dict[str, tuple[float, str | None]]]:
    rows: list[Row] = []
    printed: dict[str, tuple[float, str | None]] = {}
    for page in pages:
        cols, wrapped, ended = None, 0, False
        for line in page.lines:
            if header := _header_columns(line):
                cols, ended = header, False
                continue
            day, texts, amounts = _split_line(line)
            label = " ".join(texts)
            if OPENING.search(label) or OPENING.search(line.text):
                if amounts:
                    printed.setdefault("opening", (amounts[-1][0], day))
                ended = False
            elif CLOSING.search(label) or CLOSING.search(line.text):
                if amounts:
                    printed["closing"] = (amounts[-1][0], day)
                ended = True  # anything after the closing line is page footer
            elif day and amounts and not ended:
                row = Row(day, page.number, texts)
                _assign(row, amounts, cols)
                rows.append(row)
                wrapped = 0
            elif (rows and texts and not amounts and not day and not ended and rows[-1].page == page.number and cols
                  and wrapped < MAX_WRAPPED_LINES):
                rows[-1].narration += texts
                wrapped += 1
    return rows, printed


PERIOD = re.compile(rf"(?:period|from)\s*[:\-]?\s*{DATE}\s*(?:to|till|until|-|–)\s*{DATE}", re.I)


def printed_period(pages: list[Page]) -> tuple[str | None, str | None]:
    for page in pages[:2]:
        m = PERIOD.search(page.text.replace("   ", " "))
        if m:
            return parse_date(m.group(1)), parse_date(m.group(2))
    return None, None


def _both_columns(r: Row, prev: float | None) -> None:
    """A transaction is a debit or a credit, never both. When a row shows an amount in both columns, keep the
    one the running balance confirms. The same amount printed in both columns, with the balance unchanged, is
    left out of every total (its direction cannot be known) and noted on the row; the balances still agree,
    so it is not a reconciliation problem. Anything else is flagged."""
    if r.debit is None or r.credit is None or r.issue:
        return
    unchanged = prev is not None and r.balance is not None and abs(prev - r.balance) <= TOLERANCE
    if abs(r.debit - r.credit) <= TOLERANCE and (unchanged or prev is None or r.balance is None):
        r.note = f"{r.debit:,.2f} is shown as both debit and credit; left out of the totals"
        r.debit = r.credit = None
        if not unchanged:
            r.issue = "the same amount is shown as both debit and credit"
        return
    if prev is not None and r.balance is not None:
        if abs(prev - r.debit - r.balance) <= TOLERANCE:
            r.credit = None
            return
        if abs(prev + r.credit - r.balance) <= TOLERANCE:
            r.debit = None
            return
    r.issue = "both a debit and a credit are shown"


def reconcile(rows: list[Row], opening: float | None) -> list[str]:
    problems: list[str] = []
    prev = opening
    for r in rows:
        _both_columns(r, prev)
        if r.issue == "direction unknown" and prev is not None and r.balance is not None:
            amount = r.debit or 0
            if abs(prev - amount - r.balance) <= TOLERANCE:
                r.issue = None
            elif abs(prev + amount - r.balance) <= TOLERANCE:
                r.debit, r.credit, r.issue = None, amount, None
        if r.issue is None and prev is not None and r.balance is not None:
            if abs(prev - (r.debit or 0) + (r.credit or 0) - r.balance) > TOLERANCE:
                single = r.debit if r.credit is None else r.credit if r.debit is None else None
                if single is not None and abs(prev + (single if r.debit is not None else -single) - r.balance) \
                        <= TOLERANCE:
                    r.debit, r.credit = (None, single) if r.debit is not None else (single, None)  # wrong column
                else:
                    r.issue = "balance does not reconcile"
        if r.issue:
            problems.append(f"{r.date}: {r.issue}")
        if r.balance is not None:
            prev = r.balance
    return problems


@dataclass
class Statement:
    rows: list[dict[str, Any]]
    opening: float | None
    start: str | None
    end: str | None
    problems: list[str]

    @property
    def reliable(self) -> bool:
        return bool(self.rows) and not self.problems


def parse(data: bytes, kind: str, wanted_pages: list[int] | None = None) -> Statement:
    pages = read_lines(data, kind, set(wanted_pages) if wanted_pages else None)
    rows, printed = parse_rows(pages)
    opening = printed.get("opening", (None, None))
    problems = reconcile(rows, opening[0])
    if "closing" in printed and rows and rows[-1].balance is not None \
            and abs(printed["closing"][0] - rows[-1].balance) > TOLERANCE:
        problems.append("the closing balance does not match the rows")
    dates = [r.date for r in rows] + [d for _, d in printed.values() if d]
    start, end = printed_period(pages)
    return Statement(rows=[r.as_dict() for r in rows], opening=opening[0],
                     start=start or (min(dates) if dates else None), end=end or (max(dates) if dates else None),
                     problems=problems)


# ---------- narration labels ----------
def keyword_labels(rows: list[dict[str, Any]], labels: list[dict[str, Any]]) -> list[str | None]:
    """Per row: the one label whose keywords match its narration; None when none or several match."""
    out: list[str | None] = []
    for r in rows:
        text = r["narration"].lower()
        hits = {lb["name"] for lb in labels for k in lb.get("keywords", []) if k and k.lower() in text}
        out.append(next(iter(hits)) if len(hits) == 1 else None)
    return out


# ---------- aggregates ----------
def _d(iso: str) -> date:
    return date.fromisoformat(iso)


def days_covered(st: Statement) -> int | None:
    if not st.start or not st.end:
        return None
    return (_d(st.end) - _d(st.start)).days + 1


def months_covered(st: Statement) -> int | None:
    days = days_covered(st)
    return max(1, round(days / 30.4375)) if days else None


def daily_balances(st: Statement) -> list[float]:
    """Closing balance of every calendar day in the statement (carried forward)."""
    if not st.start or not st.end:
        return []
    by_day: dict[str, float] = {}
    for r in st.rows:
        if r["balance"] is not None:
            by_day[r["date"]] = r["balance"]
    balance = st.opening
    out, day = [], _d(st.start)
    while day <= _d(st.end):
        balance = by_day.get(day.isoformat(), balance)
        if balance is not None:
            out.append(balance)
        day += timedelta(days=1)
    return out


def aggregate(st: Statement, spec: dict[str, Any], row_labels: list[str | None]) -> float | int | None:
    """Compute one field from the rows. spec = {op, column, label, window_days}. None = cannot compute."""
    op, column, label, window = spec["op"], spec.get("column"), spec.get("label"), spec.get("window_days")
    if op == "days_covered":
        return days_covered(st)
    if op == "months_covered":
        return months_covered(st)
    if op in ("daily_balance_sum", "daily_balance_average"):
        bal = daily_balances(st)
        if not bal:
            return None
        return round(sum(bal), 2) if op == "daily_balance_sum" else round(sum(bal) / len(bal), 2)
    if not st.rows:
        return None
    cutoff = (_d(st.end) - timedelta(days=window - 1)).isoformat() if window and st.end else None
    picked = [(r, lb) for r, lb in zip(st.rows, row_labels)
              if (not label or lb == label) and (not cutoff or r["date"] >= cutoff)]
    col = column if column in ("debit", "credit", "balance") else None
    amounts = [r[col] for r, _ in picked if col and r[col] is not None] if col else []
    if op == "count":
        return len([r for r, _ in picked if not col or r[col] is not None])
    if op == "sum":
        return round(sum(amounts), 2)
    if op == "monthly_average":
        months = months_covered(st)
        return round(sum(amounts) / months, 2) if months else None
    if op == "recurring_debit":
        months_by_amount: dict[float, set[str]] = defaultdict(set)
        for r, _ in picked:
            if r["debit"]:
                months_by_amount[round(r["debit"], 2)].add(r["date"][:7])
        return round(sum(a for a, m in months_by_amount.items() if len(m) >= 2), 2)
    if not amounts:
        return None
    if op == "last":
        return amounts[-1]
    if op == "average":
        return round(sum(amounts) / len(amounts), 2)
    if op == "max":
        return max(amounts)
    if op == "min":
        return min(amounts)
    return None
