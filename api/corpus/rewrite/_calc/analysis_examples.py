"""Deterministic arithmetic for the Phase 2 analysis manuals.

Not part of the corpus. Run: python rewrite/_calc/analysis_examples.py
"""
from __future__ import annotations


def inr(amount: float) -> str:
    """Format with Indian digit grouping and a lakh/crore parenthetical."""
    rounded = int(round(amount))
    s = f"{rounded:,}"
    # Convert comma-grouped Western string to Indian grouping manually.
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
        value = rounded / 10_000_000
        label = f"{value:.2f} crore".rstrip("0").rstrip(".")
    elif rounded >= 100_000:
        value = rounded / 100_000
        label = f"{value:.2f} lakh".rstrip("0").rstrip(".")
    else:
        label = f"{rounded:,}"
    return f"INR {grouped} ({label})"


def inr2(amount: float) -> str:
    rounded = round(amount + 1e-9, 2)
    whole = int(rounded)
    frac = f"{rounded - whole:.2f}"[1:]
    s = f"{whole:,}"
    digits = f"{whole}"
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
    if whole >= 10_000_000:
        label = f"{whole / 10_000_000:.2f} crore".rstrip("0").rstrip(".")
    elif whole >= 100_000:
        label = f"{whole / 100_000:.2f} lakh".rstrip("0").rstrip(".")
    else:
        label = f"{whole:,}"
    return f"INR {grouped}{frac} ({label})"


def emi(principal: float, annual_pct: float, months: int) -> float:
    r = annual_pct / 100 / 12
    if r == 0:
        return principal / months
    factor = (1 + r) ** months
    return principal * r * factor / (factor - 1)


def max_loan(target_emi: float, annual_pct: float, months: int) -> float:
    r = annual_pct / 100 / 12
    if r == 0:
        return target_emi * months
    factor = (1 + r) ** months
    return target_emi * (factor - 1) / (r * factor)


print("RETAIL")
gross = 75_000
variable = 15_000
variable_included = variable * 0.70
nmi_salaried = gross + variable_included
print("salaried variable included:", inr(variable_included))
print("salaried eligible income:", inr(nmi_salaried))

y1 = 1_200_000 + 200_000 + 100_000
y2 = 1_400_000 + 220_000 + 120_000
avg_annual = (y1 + y2) / 2
print("SEP adjusted year 1:", inr(y1))
print("SEP adjusted year 2:", inr(y2))
print("SEP average annual:", inr(avg_annual))
print("SEP monthly equivalent:", inr(avg_annual / 12))

cc_obligation = 20_000 * 0.05
print("credit card obligation:", inr(cc_obligation))
print("total obligations example 3:", inr(5_000 + cc_obligation))

income = 60_000
cap = 0.55
existing = 8_000
max_emi = income * cap - existing
rate = 8.50
tenure = 240
print("max eligible EMI:", inr2(max_emi))
print("max eligible loan:", inr2(max_loan(max_emi, rate, tenure)))
print("EMI for 25 lakh:", inr2(emi(2_500_000, rate, tenure)))

agreement = 6_200_000
valuer = 6_000_000
property_value = min(agreement, valuer)
print("property value for LTV:", inr(property_value))
print("LTV:", f"{(4_800_000 / property_value) * 100:.2f} %")

stress_income = 87_000 * (1 - 0.10)
stress_rate = 8.50 + 2.00
stress_emi = emi(4_000_000, stress_rate, 240)
stress_foir = (stress_emi + 6_000) / stress_income * 100
print("stressed rate:", f"{stress_rate:.2f} %")
print("stressed income:", inr2(stress_income))
print("stressed EMI:", inr2(stress_emi))
print("stressed FOIR:", f"{stress_foir:.2f} %")

print("\nMSME")
turnover = 20_000_000
wc_req = turnover * 0.25
bank_limit = turnover * 0.20
promoter_margin = turnover * 0.05
print("WC requirement:", inr(wc_req))
print("bank limit:", inr(bank_limit))
print("promoter margin:", inr(promoter_margin))
print("turnover method applies:", bank_limit <= 50_000_000)

ca = 90_000_000
ocl = 10_000_000
mpbf_ii = 0.75 * ca - ocl
mpbf_i = 0.75 * (ca - ocl)
print("75% of CA:", inr(0.75 * ca))
print("MPBF Method II:", inr(mpbf_ii))
print("MPBF Method I:", inr(mpbf_i))
print("Method II applies:", mpbf_ii > 50_000_000)

pat = 1_500_000
depreciation = 300_000
interest = 400_000
installments = 1_000_000
dscr = (pat + depreciation + interest) / (installments + interest)
icr = (pat + interest) / interest
current_ratio = 8_000_000 / 5_000_000
tol_tnw = 12_000_000 / 5_000_000
inventory_days = 3_000_000 / 14_000_000 * 365
debtor_days = 2_500_000 / 20_000_000 * 365
creditor_days = 1_500_000 / 14_000_000 * 365
operating_cycle = inventory_days + debtor_days - creditor_days
print("DSCR:", f"{dscr:.2f}")
print("ICR:", f"{icr:.2f}")
print("current ratio:", f"{current_ratio:.2f}")
print("TOL/TNW:", f"{tol_tnw:.2f}")
print("inventory days:", f"{inventory_days:.2f}")
print("debtor days:", f"{debtor_days:.2f}")
print("creditor days:", f"{creditor_days:.2f}")
print("operating cycle:", f"{operating_cycle:.2f}")

dscr2 = (1_200_000 + 300_000 + 500_000) / (800_000 + 500_000)
print("DSCR obligation-focused:", f"{dscr2:.2f}")

print("bank-credits-to-GST ratio:", 1.05)
print("cash deposit ratio:", "18 %")
