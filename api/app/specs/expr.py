"""The expression language used by every condition, formula and rule (section 6).

Allowed: numbers, strings, field and metric keys, + - * / ( ), comparisons, and, or, not, in,
if(cond, a, b), min, max, abs, round, emi(principal, annual_rate_percent, months),
pv(emi, annual_rate_percent, months), years_between(date1, date2), months_between(date1, date2), today(),
slab(table_key, value).

Parsed with Python's `ast` against a strict whitelist and evaluated by walking the tree; nothing is
ever passed to eval(). A missing input yields UNKNOWN, and UNKNOWN propagates: any arithmetic,
comparison, function or and/or with an UNKNOWN operand is UNKNOWN. `if` evaluates only the branch
it selects, so an input used only by the other branch does not make the result unknown.

Policy notation is normalised first: `=` -> `==`, `×` -> `*`, `−` -> `-`, `≤`/`≥`, true/false/yes/no
literals stay strings except true/false. String comparisons ignore case and extra spaces.
"""
from __future__ import annotations

import ast
import math
import re
from collections.abc import Callable, Mapping
from datetime import date, datetime
from typing import Any


class _Unknown:
    _instance: "_Unknown | None" = None

    def __new__(cls) -> "_Unknown":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __repr__(self) -> str:
        return "Unknown"

    def __bool__(self) -> bool:
        raise TypeError("Unknown has no truth value; check `is UNKNOWN` first")


UNKNOWN = _Unknown()

FUNCTIONS = {"if": 3, "min": None, "max": None, "abs": 1, "round": (1, 2), "emi": 3, "pv": 3,
             "years_between": 2, "months_between": 2, "today": 0, "slab": 2}
KEY = re.compile(r"^[a-z_][a-z0-9_]*$")


class ExprError(ValueError):
    """The expression is not valid in the language."""


# ---------- parsing ----------
def normalise(src: str) -> str:
    s = str(src).strip().replace("`", "")
    s = s.translate(str.maketrans({"×": "*", "−": "-", "–": "-", "÷": "/", "≤": "<=", "≥": ">=", "≠": "!=",
                                   "“": '"', "”": '"', "‘": "'", "’": "'"}))
    s = re.sub(r"(?<![<>=!])=(?!=)", "==", s)  # policy '=' means equality
    s = re.sub(r"\bif\s*\(", "_if(", s)  # `if` is a Python keyword
    s = re.sub(r"\btrue\b", "True", s, flags=re.I)
    s = re.sub(r"\bfalse\b", "False", s, flags=re.I)
    return s


_ALLOWED = (ast.Expression, ast.BoolOp, ast.And, ast.Or, ast.UnaryOp, ast.Not, ast.USub, ast.UAdd, ast.BinOp,
            ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Compare, ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE,
            ast.In, ast.NotIn, ast.Call, ast.Name, ast.Load, ast.Constant, ast.List, ast.Tuple)


def parse(src: str) -> ast.Expression:
    """Parse and check against the whitelist. Raises ExprError."""
    if not isinstance(src, str) or not src.strip():
        raise ExprError("empty expression")
    if len(src) > 2000:
        raise ExprError("expression too long")
    try:
        tree = ast.parse(normalise(src), mode="eval")
    except SyntaxError as e:
        raise ExprError(f"syntax error: {e.msg}") from None
    for node in ast.walk(tree):
        if not isinstance(node, _ALLOWED):
            raise ExprError(f"not allowed: {type(node).__name__}")
        if isinstance(node, ast.Constant) and not isinstance(node.value, (bool, int, float, str)):
            raise ExprError("only numbers, strings, true and false are allowed as literals")
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name):
                raise ExprError("only plain function calls are allowed")
            name = node.func.id.removeprefix("_")
            if name not in FUNCTIONS or (node.func.id.startswith("_") and name != "if"):
                raise ExprError(f"unknown function: {name}")
            if node.keywords:
                raise ExprError("keyword arguments are not allowed")
            arity, n = FUNCTIONS[name], len(node.args)
            if (isinstance(arity, int) and n != arity) or (isinstance(arity, tuple) and n not in arity) or (
                    arity is None and n < 1):
                raise ExprError(f"{name}() takes {arity} arguments, got {n}")
            if name == "slab" and not (isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str)):
                raise ExprError("slab() needs the table key as a string")
    calls = {id(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call)}
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and id(node) not in calls and not KEY.match(node.id):
            raise ExprError(f"invalid key: {node.id}")
    return tree


def validate(src: str, slab_tables: set[str] | None = None) -> None:
    """Raise ExprError if `src` is not a valid expression (or names an unknown slab table)."""
    tree = parse(src)
    if slab_tables is not None:
        for t in slab_names(tree):
            if t not in slab_tables:
                raise ExprError(f"unknown slab table: {t}")


def names(src: str | ast.AST) -> set[str]:
    """Field and metric keys the expression reads."""
    tree = parse(src) if isinstance(src, str) else src
    calls = {id(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call)}
    return {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and id(n) not in calls
            and n.id not in ("True", "False")}


def slab_names(tree: ast.AST) -> set[str]:
    return {n.args[0].value for n in ast.walk(tree)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "slab"}


# ---------- financial and date functions ----------
def emi(principal: float, annual_rate_percent: float, months: float) -> float:
    n = int(round(months))
    if n <= 0:
        raise ExprError("months must be positive")
    r = annual_rate_percent / 1200
    if r == 0:
        return principal / n
    f = (1 + r) ** n
    return principal * r * f / (f - 1)


def pv(payment: float, annual_rate_percent: float, months: float) -> float:
    n = int(round(months))
    if n <= 0:
        raise ExprError("months must be positive")
    r = annual_rate_percent / 1200
    if r == 0:
        return payment * n
    f = (1 + r) ** n
    return payment * (f - 1) / (r * f)


def to_date(v: Any) -> date:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v).strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y", "%Y-%m", "%m-%Y", "%b %Y", "%B %Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    raise ExprError(f"not a date: {s}")


def _anniversary(d: date, year: int) -> date:
    try:
        return d.replace(year=year)
    except ValueError:  # 29 February
        return d.replace(year=year, day=28)


def years_between(d1: Any, d2: Any) -> float:
    """Calendar years from d1 to d2 (whole years exact, the remainder as a fraction of a year)."""
    a, b = to_date(d1), to_date(d2)
    sign = 1
    if b < a:
        a, b, sign = b, a, -1
    whole = b.year - a.year - ((b.month, b.day) < (a.month, a.day))
    last = _anniversary(a, a.year + whole)
    nxt = _anniversary(a, a.year + whole + 1)
    return sign * (whole + (b - last).days / ((nxt - last).days or 365))


def months_between(d1: Any, d2: Any) -> int:
    """Whole calendar months from d1's month to d2's month; the day is ignored.
    2026-09 -> 2026-12-03 is 3, so a September salary slip is within 3 months all through December."""
    a, b = to_date(d1), to_date(d2)
    return (b.year - a.year) * 12 + (b.month - a.month)


# ---------- slab tables ----------
class SlabLookup:
    """slab(table_key, value) over rows {lower, upper, lower_inclusive, upper_inclusive, match, value}."""

    def __init__(self, tables: Mapping[str, list[Mapping[str, Any]]]):
        self.tables = tables

    def __call__(self, table: str, value: Any) -> Any:
        rows = self.tables.get(table)
        if rows is None:
            raise ExprError(f"unknown slab table: {table}")
        for row in rows:
            if row.get("match") not in (None, ""):
                if isinstance(value, str) and _norm(row["match"]) == _norm(value):
                    return row["value"]
                continue
            if not isinstance(value, (int, float)):
                continue
            lo, hi = row.get("lower"), row.get("upper")
            if lo is not None and (value < lo or (value == lo and not row.get("lower_inclusive", False))):
                continue
            if hi is not None and (value > hi or (value == hi and not row.get("upper_inclusive", True))):
                continue
            return row["value"]
        return UNKNOWN  # no row covers the value


# ---------- evaluation ----------
def _norm(v: Any) -> Any:
    return re.sub(r"\s+", " ", v).strip().casefold() if isinstance(v, str) else v


def _num(v: Any) -> Any:
    if isinstance(v, bool):
        return v
    if isinstance(v, str):
        try:
            return float(v.replace(",", ""))
        except ValueError:
            return v
    return v


_CMP: dict[type, Callable[[Any, Any], bool]] = {
    ast.Eq: lambda a, b: _norm(a) == _norm(b), ast.NotEq: lambda a, b: _norm(a) != _norm(b),
    ast.Lt: lambda a, b: a < b, ast.LtE: lambda a, b: a <= b, ast.Gt: lambda a, b: a > b,
    ast.GtE: lambda a, b: a >= b,
    ast.In: lambda a, b: _norm(a) in [_norm(x) for x in b],
    ast.NotIn: lambda a, b: _norm(a) not in [_norm(x) for x in b],
}


class Evaluator:
    def __init__(self, values: Mapping[str, Any], slabs: Mapping[str, list[Mapping[str, Any]]] | None = None,
                 today_fn: Callable[[], date] = date.today):
        self.values = values
        self.slab = SlabLookup(slabs or {})
        self.today_fn = today_fn

    def eval(self, src: str | ast.Expression) -> Any:
        tree = parse(src) if isinstance(src, str) else src
        try:
            return self._ev(tree.body)
        except (ZeroDivisionError, OverflowError, TypeError, ExprError):
            return UNKNOWN

    def _ev(self, n: ast.AST) -> Any:
        if isinstance(n, ast.Constant):
            return n.value
        if isinstance(n, ast.Name):
            if n.id in ("True", "False"):
                return n.id == "True"
            v = self.values.get(n.id, UNKNOWN)
            return UNKNOWN if v is None or v == "" else _num(v)
        if isinstance(n, (ast.List, ast.Tuple)):
            items = [self._ev(e) for e in n.elts]
            return UNKNOWN if any(i is UNKNOWN for i in items) else items
        if isinstance(n, ast.UnaryOp):
            v = self._ev(n.operand)
            if v is UNKNOWN:
                return UNKNOWN
            return (not v) if isinstance(n.op, ast.Not) else (-v if isinstance(n.op, ast.USub) else +v)
        if isinstance(n, ast.BinOp):
            a, b = self._ev(n.left), self._ev(n.right)
            if a is UNKNOWN or b is UNKNOWN:
                return UNKNOWN
            if isinstance(a, str) or isinstance(b, str):
                raise TypeError("arithmetic on text")
            if isinstance(n.op, ast.Add):
                return a + b
            if isinstance(n.op, ast.Sub):
                return a - b
            if isinstance(n.op, ast.Mult):
                return a * b
            return a / b
        if isinstance(n, ast.BoolOp):
            # Three-valued logic: a known part that decides the result wins over a missing one
            # (False and Unknown -> False; True or Unknown -> True). Otherwise a missing part is Unknown.
            vals = [self._ev(v) for v in n.values]
            known = [bool(v) for v in vals if v is not UNKNOWN]
            if isinstance(n.op, ast.And):
                if not all(known):
                    return False
            elif any(known):
                return True
            if len(known) < len(vals):
                return UNKNOWN
            return isinstance(n.op, ast.And)
        if isinstance(n, ast.Compare):
            left = self._ev(n.left)
            result = True
            for op, comp in zip(n.ops, n.comparators):
                right = self._ev(comp)
                if left is UNKNOWN or right is UNKNOWN:
                    return UNKNOWN
                if type(op) in (ast.Lt, ast.LtE, ast.Gt, ast.GtE) and (isinstance(left, str) or isinstance(right, str)):
                    raise TypeError("ordering on text")
                result = result and _CMP[type(op)](left, right)
                left = right
            return result
        if isinstance(n, ast.Call):
            return self._call(n.func.id.removeprefix("_"), n.args)
        raise ExprError(f"not allowed: {type(n).__name__}")

    def _call(self, name: str, args: list[ast.AST]) -> Any:
        if name == "if":
            cond = self._ev(args[0])
            if cond is UNKNOWN:
                return UNKNOWN
            return self._ev(args[1] if cond else args[2])
        if name == "today":
            return self.today_fn().isoformat()
        if name == "slab":
            v = self._ev(args[1])
            return UNKNOWN if v is UNKNOWN else self.slab(args[0].value, v)
        vals = [self._ev(a) for a in args]
        if any(v is UNKNOWN for v in vals):
            return UNKNOWN
        if name == "years_between":
            return years_between(*vals)
        if name == "months_between":
            return months_between(*vals)
        if any(isinstance(v, str) for v in vals):
            raise TypeError(f"{name}() needs numbers")
        if name == "min":
            return min(vals)
        if name == "max":
            return max(vals)
        if name == "abs":
            return abs(vals[0])
        if name == "round":
            return round(vals[0], int(vals[1])) if len(vals) == 2 else round(vals[0])
        if name == "emi":
            return emi(*vals)
        if name == "pv":
            return pv(*vals)
        raise ExprError(f"unknown function: {name}")


def evaluate(src: str, values: Mapping[str, Any], slabs: Mapping[str, list[Mapping[str, Any]]] | None = None,
             today_fn: Callable[[], date] = date.today) -> Any:
    return Evaluator(values, slabs, today_fn).eval(src)


def is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
