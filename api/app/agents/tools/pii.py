"""PII masking. Long numbers (Aadhaar, account and mobile numbers) are masked before any
text goes to the LLM; values in `*_masked` fields are always stored masked."""
import re

AADHAAR = re.compile(r"\b\d{4}[ -]\d{4}[ -]\d{4}\b")
LONG_NUMBER = re.compile(r"\b\d{9,18}\b")
KEEP = 4  # trailing characters left visible


def mask(value: str) -> str:
    """Keep the last four letters/digits, replace the rest with X (separators dropped)."""
    chars = re.sub(r"[^0-9A-Za-z]", "", value)
    if len(chars) <= KEEP:
        return value
    return "X" * (len(chars) - KEEP) + chars[-KEEP:]


def mask_text(text: str) -> str:
    text = AADHAAR.sub(lambda m: mask(m.group()), text)
    return LONG_NUMBER.sub(lambda m: mask(m.group()), text)


def is_masked_field(key: str) -> bool:
    return key.endswith("_masked")
