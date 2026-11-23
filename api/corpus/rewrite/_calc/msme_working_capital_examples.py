"""Deterministic arithmetic for the Phase 4 MSME Working Capital product policy.

Not part of the corpus. Run: python rewrite/_calc/msme_working_capital_examples.py
"""
from __future__ import annotations


def indian(amount: float) -> str:
    rounded = int(round(amount + 1e-9))
    digits = f"{rounded}"
    if len(digits) <= 3:
        grouped = digits
    else:
        last3 = digits[-3:]
        rest = digits[:-3]
        parts = []
        while len(rest) > 2:
            parts.insert(0, rest[-2:])
            rest = rest[:-2]
        if rest:
            parts.insert(0, rest)
        grouped = ",".join(parts + [last3])
    if rounded >= 10_000_000:
        number = f"{rounded / 10_000_000:.2f}".rstrip("0").rstrip(".")
        label = f"{number} crore"
    elif rounded >= 100_000:
        number = f"{rounded / 100_000:.2f}".rstrip("0").rstrip(".")
        label = f"{number} lakh"
    else:
        label = f"{rounded:,}"
    return f"INR {grouped} ({label})"


# Example 9.1 - Turnover Method (limit <= INR 5 crore)
projected_turnover = 20_000_000
requirement = projected_turnover * 25 / 100
bank_limit = projected_turnover * 20 / 100
promoter_margin = projected_turnover * 5 / 100

print("--- Example 9.1 Turnover Method ---")
print("projected_turnover_inr:", indian(projected_turnover))
print("turnover_method_wc_requirement_inr:", indian(requirement))
print("turnover_method_bank_limit_inr:", indian(bank_limit))
print("turnover_method_promoter_margin_inr:", indian(promoter_margin))
print("bank_limit <= 5 crore:", bank_limit <= 50_000_000)
print("bank_limit + promoter_margin = requirement:", abs(bank_limit + promoter_margin - requirement) < 1e-9)

# Example 9.2 - MPBF Method II (limit > INR 5 crore)
current_assets = 90_000_000
other_current_liabilities = 10_000_000
finance_eligible_ca = current_assets * 75 / 100
mpbf_ii = (75 / 100 * current_assets) - other_current_liabilities
mpbf_i = 75 / 100 * (current_assets - other_current_liabilities)

print("--- Example 9.2 MPBF Method II ---")
print("current_assets_inr:", indian(current_assets))
print("other_current_liabilities_inr:", indian(other_current_liabilities))
print("75 percent of current assets:", indian(finance_eligible_ca))
print("mpbf_method_ii_inr:", indian(mpbf_ii))
print("mpbf_method_i_inr:", indian(mpbf_i))
print("mpbf_ii > 5 crore:", mpbf_ii > 50_000_000)
