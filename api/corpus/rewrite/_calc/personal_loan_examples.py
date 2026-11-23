"""Deterministic arithmetic for the Phase 4 Personal Loan product policy.

Not part of the corpus. Run: python rewrite/_calc/personal_loan_examples.py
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


def emi(principal: float, annual_pct: float, months: int) -> float:
    r = annual_pct / 100 / 12
    factor = (1 + r) ** months
    return principal * r * factor / (factor - 1)


def max_loan(target_emi: float, annual_pct: float, months: int) -> float:
    r = annual_pct / 100 / 12
    factor = (1 + r) ** months
    return target_emi * (factor - 1) / (r * factor)


# Example 9.1 - Salaried, employer category Corp A
age = 32
employer_category = "Corp A"
nmi = 45_000
bureau_emi = 3_000
cc_outstanding = 0
bureau_score = 735
proposed = 500_000
months = 48

nmi_floor_corp_a = 25_000
score_floor_corp_a = 700
product_cap = 2_500_000
multiple_cap = 20 * nmi

cc_obligation = cc_outstanding * 5 / 100
total_obligations = bureau_emi + cc_obligation
foir_cap = 50
max_emi = nmi * foir_cap / 100 - total_obligations

base_rate = 8.50
product_spread = 3.00
credit_grade = "CR3"
risk_spread_cr3 = 0.50
final_rate = base_rate + product_spread + risk_spread_cr3

income_limit = max_loan(max_emi, final_rate, months)
requested_emi = emi(proposed, final_rate, months)
actual_foir = (requested_emi + total_obligations) / nmi * 100
eligible = min(product_cap, multiple_cap, income_limit)

print("--- Example 9.1 eligibility ---")
print("min_nmi_corp_a:", indian(nmi_floor_corp_a))
print("min_score_corp_a:", score_floor_corp_a)
print("bureau_score:", bureau_score)
print("product_cap:", indian(product_cap))
print("income_multiple_cap:", indian(multiple_cap))
print("credit_card_obligation_inr:", indian(cc_obligation))
print("total_monthly_obligations_inr:", indian(total_obligations))
print("foir_cap_pct:", f"{foir_cap:.2f}")
print("max_eligible_emi_inr:", indian(max_emi))
print("final_rate_pct:", f"{final_rate:.2f}")
print("max_eligible_loan_inr:", indian(income_limit))
print("requested_emi_inr:", indian(requested_emi))
print("foir_pct:", f"{actual_foir:.2f}")
print("eligible_amount:", indian(eligible))

# Example 9.2 - Pricing build-up and processing fee
sanctioned = 500_000
processing_fee = sanctioned * 1.00 / 100

print("--- Example 9.2 pricing ---")
print("base_rate_pct:", f"{base_rate:.2f}")
print("product_spread_pct:", f"{product_spread:.2f}")
print("risk_spread_pct:", f"{risk_spread_cr3:.2f}")
print("final_rate_pct:", f"{final_rate:.2f}")
print("processing_fee_inr:", indian(processing_fee))
