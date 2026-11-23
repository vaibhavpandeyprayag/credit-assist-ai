"""Display formatting shared by the agents, the chat blocks and the report: Indian amounts and masking."""
import re
from typing import Any

PAN = re.compile(r"\b([A-Z]{5})([0-9]{4})([A-Z])\b")
LONG_NUMBER = re.compile(r"\b(\d[\d ]{7,}\d)\b")  # account / Aadhaar-like numbers (dates have hyphens)
MASKED_KEYS = re.compile(r"(pan|account|aadhaar|acct)", re.I)


def indian_digits(n: float, decimals: int = 0) -> str:
    """4000000 -> 40,00,000."""
    sign = "-" if n < 0 else ""
    whole, _, frac = f"{abs(n):.{decimals}f}".partition(".")
    head, tail = whole[:-3], whole[-3:]
    groups: list[str] = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    text = ",".join(groups + [tail]) if groups else tail
    return sign + text + (f".{frac}" if frac and int(frac) else "")


def words(n: float) -> str | None:
    """25,00,000 -> '25 lakh'; 5,00,00,000 -> '5 crore'."""
    a = abs(n)
    for unit, size in (("crore", 1e7), ("lakh", 1e5)):
        if a >= size:
            v = a / size
            return f"{v:.2f}".rstrip("0").rstrip(".") + f" {unit}"
    return None


def inr(n: float | int | None) -> str:
    """₹25,00,000 (25 lakh)."""
    if n is None:
        return "-"
    decimals = 0 if float(n).is_integer() else 2
    text = "₹" + indian_digits(float(n), decimals)
    w = words(float(n))
    return f"{text} ({w})" if w else text


def mask_pan(text: str) -> str:
    """ABCDE1234F -> ABCDE****F."""
    return PAN.sub(lambda m: f"{m.group(1)}****{m.group(3)}", text)


def mask_number(text: str) -> str:
    """Long digit runs keep their last 4 digits: 123456789012 -> ********9012."""
    def repl(m: re.Match[str]) -> str:
        digits = re.sub(r"\D", "", m.group(1))
        return "*" * (len(digits) - 4) + digits[-4:] if len(digits) >= 8 else m.group(1)
    return LONG_NUMBER.sub(repl, text)


def mask(text: str) -> str:
    return mask_number(mask_pan(text))


def display(key: str, value: Any, unit: str | None = None) -> str:
    """A value as shown in chat and the report (masked, amounts in rupees)."""
    if value is None or value == "":
        return "-"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, (int, float)):
        if key.endswith("_inr") or (unit or "").lower() in ("inr", "rupees"):
            return inr(value)
        if key.endswith("_pct") or (unit or "").lower() in ("percent", "%"):
            return f"{value:.2f}".rstrip("0").rstrip(".") + "%"
        return f"{value:,.2f}".rstrip("0").rstrip(".") if isinstance(value, float) else str(value)
    return mask(str(value)) if MASKED_KEYS.search(key) or PAN.search(str(value)) else str(value)
