"""Deterministic arithmetic for the Phase 4 Home Loan product policy.

Not part of the corpus. Run: python rewrite/_calc/home_loan_examples.py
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
        label = f"{rounded / 10_000_000:.2f} crore".rstrip("0").rstrip(".")
    elif rounded >= 100_000:
        label = f"{rounded / 100_000:.2f} lakh".rstrip("0").rstrip(".")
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


gross_fixed = 80_000
variable_pay = 10_000
variable_included = variable_pay * 70 / 100
nmi = gross_fixed + variable_included
cc_outstanding = 20_000
cc_obligation = cc_outstanding * 5 / 100
existing_emi = 5_000
total_obligations = existing_emi + cc_obligation
foir_cap = 55
max_emi = nmi * foir_cap / 100 - total_obligations
rate = 8.50
months = 240
income_limit = max_loan(max_emi, rate, months)

agreement_value = 6_000_000
valuer_value = 6_500_000
property_value = min(agreement_value, valuer_value)
ltv_cap = 80
ltv_limit = property_value * ltv_cap / 100
requested = 4_000_000
eligible = min(income_limit, ltv_limit, requested)

requested_emi = emi(requested, rate, months)
actual_foir = (requested_emi + total_obligations) / nmi * 100

stress_rate = rate + 2.00
stressed_income = nmi * (1 - 10.00 / 100)
stressed_emi = emi(requested, stress_rate, months)
stressed_foir = (stressed_emi + total_obligations) / stressed_income * 100

processing_fee = min(requested * 0.35 / 100, 15_000)
final_rate = 8.50 + 0.00 + 0.25

print("variable_pay_included_inr:", indian(variable_included))
print("nmi_monthly_inr:", indian(nmi))
print("credit_card_obligation_inr:", indian(cc_obligation))
print("total_monthly_obligations_inr:", indian(total_obligations))
print("max_eligible_emi_inr:", indian(max_emi))
print("income_based_limit:", indian(income_limit))
print("property_value_for_ltv_inr:", indian(property_value))
print("ltv_based_limit:", indian(ltv_limit))
print("eligible_amount:", indian(eligible))
print("requested_emi:", indian(requested_emi))
print("actual_foir_pct:", f"{actual_foir:.2f}")
print("stress_rate_pct:", f"{stress_rate:.2f}")
print("stressed_income_inr:", indian(stressed_income))
print("stressed_emi_inr:", indian(stressed_emi))
print("stressed_foir_pct:", f"{stressed_foir:.2f}")
print("stressed_emi <= max_eligible_emi:", stressed_emi <= max_emi)
print("processing_fee_inr:", indian(processing_fee))
print("final_rate_pct:", f"{final_rate:.2f}")
