"""
Quarterly estimated tax calculator (IRS Form 1040-ES).

As a self-employed business owner, you must pay estimated taxes quarterly
if you expect to owe ≥ $1,000 in federal taxes for the year.

─────────────────────────────────────────────────────────────────────────────
2025 IRS Quarterly Due Dates:
  Q1: April 15, 2025  (Jan 1 – Mar 31)
  Q2: June 16, 2025   (Apr 1 – May 31)
  Q3: September 15, 2025  (Jun 1 – Aug 31)
  Q4: January 15, 2026    (Sep 1 – Dec 31)

Florida: NO state income tax → no FL estimated tax payments needed.
─────────────────────────────────────────────────────────────────────────────
"""

from decimal import Decimal
from typing import List, Optional


# 2024/2025 federal income tax brackets (single filer)
# Adjust if filing jointly by doubling bracket thresholds
SINGLE_BRACKETS_2024 = [
    (Decimal("11600"), Decimal("0.10")),
    (Decimal("47150"), Decimal("0.12")),
    (Decimal("100525"), Decimal("0.22")),
    (Decimal("191950"), Decimal("0.24")),
    (Decimal("243725"), Decimal("0.32")),
    (Decimal("609350"), Decimal("0.35")),
    (Decimal("999999999"), Decimal("0.37")),
]

STANDARD_DEDUCTION_SINGLE_2024 = Decimal("14600")
STANDARD_DEDUCTION_MFJ_2024 = Decimal("29200")

QBI_DEDUCTION_RATE = Decimal("0.20")  # 20% of qualified business income (Section 199A)
SE_TAX_RATE = Decimal("0.153")
SE_ADJUSTMENT_FACTOR = Decimal("0.9235")  # 92.35% of net profit is SE income


def calculate_income_tax(
    taxable_income: Decimal,
    brackets=None,
) -> Decimal:
    """Calculate federal income tax using progressive brackets."""
    if brackets is None:
        brackets = SINGLE_BRACKETS_2024
    if taxable_income <= 0:
        return Decimal("0")

    tax = Decimal("0")
    prev_limit = Decimal("0")
    for limit, rate in brackets:
        if taxable_income <= prev_limit:
            break
        taxable_in_bracket = min(taxable_income, limit) - prev_limit
        tax += taxable_in_bracket * rate
        prev_limit = limit

    return tax.quantize(Decimal("0.01"))


def calculate_estimated_taxes(
    net_profit: Decimal,
    other_income: Decimal = Decimal("0"),
    filing_status: str = "single",
    prior_year_tax: Optional[Decimal] = None,
) -> dict:
    """
    Calculate quarterly estimated tax payments.

    Args:
        net_profit: Schedule C net profit
        other_income: W-2 wages, freelance, etc.
        filing_status: 'single' or 'married'
        prior_year_tax: If provided, uses safe harbor method (100% of prior year tax)

    Returns:
        Dict with full breakdown and per-quarter payment amounts.
    """
    if net_profit <= 0:
        return {
            "self_employment_tax": Decimal("0"),
            "se_deduction": Decimal("0"),
            "adjusted_gross_income": other_income,
            "qbi_deduction": Decimal("0"),
            "standard_deduction": STANDARD_DEDUCTION_SINGLE_2024,
            "taxable_income": max(Decimal("0"), other_income - STANDARD_DEDUCTION_SINGLE_2024),
            "income_tax": Decimal("0"),
            "total_tax": Decimal("0"),
            "effective_rate": Decimal("0"),
            "quarterly_payment": Decimal("0"),
            "q1_due": "April 15",
            "q2_due": "June 16",
            "q3_due": "September 15",
            "q4_due": "January 15 (next year)",
            "safe_harbor_quarterly": prior_year_tax / 4 if prior_year_tax else None,
            "recommendation": "Use safe harbor" if prior_year_tax else "No estimated payments needed",
        }

    # Step 1: Self-employment tax
    se_base = net_profit * SE_ADJUSTMENT_FACTOR
    se_tax = (se_base * SE_TAX_RATE).quantize(Decimal("0.01"))

    # Step 2: SE deduction (half of SE tax)
    se_deduction = (se_tax / 2).quantize(Decimal("0.01"))

    # Step 3: Adjusted Gross Income
    agi = net_profit + other_income - se_deduction

    # Step 4: QBI deduction (Section 199A — 20% of net profit, limited)
    # Simplified: dog accessories is a "qualified trade or business"
    qbi_deduction = min(
        net_profit * QBI_DEDUCTION_RATE,
        agi * QBI_DEDUCTION_RATE,
    ).quantize(Decimal("0.01"))

    # Step 5: Standard deduction
    std_deduction = (
        STANDARD_DEDUCTION_MFJ_2024
        if filing_status.lower() in ("married", "mfj")
        else STANDARD_DEDUCTION_SINGLE_2024
    )

    # Step 6: Taxable income
    taxable_income = max(Decimal("0"), agi - std_deduction - qbi_deduction)

    # Step 7: Income tax
    income_tax = calculate_income_tax(taxable_income)

    # Step 8: Total tax
    total_tax = income_tax + se_tax

    # Step 9: Effective rate
    effective_rate = (total_tax / net_profit * 100).quantize(Decimal("0.1")) if net_profit > 0 else Decimal("0")

    # Step 10: Quarterly payment (divide by 4)
    quarterly_payment = (total_tax / 4).quantize(Decimal("0.01"))

    # Safe harbor: pay 100% of prior year tax (110% if AGI > $150k) to avoid penalties
    safe_harbor_quarterly = None
    if prior_year_tax:
        safe_harbor_rate = Decimal("1.10") if agi > Decimal("150000") else Decimal("1.00")
        safe_harbor_quarterly = (prior_year_tax * safe_harbor_rate / 4).quantize(Decimal("0.01"))

    # Recommendation
    if prior_year_tax and safe_harbor_quarterly:
        rec_amount = min(quarterly_payment, safe_harbor_quarterly)
        recommendation = (
            f"Pay the LOWER of: current-year estimate (${quarterly_payment:,.2f}/qtr) "
            f"or safe harbor (${safe_harbor_quarterly:,.2f}/qtr). Recommended: ${rec_amount:,.2f}/qtr"
        )
    else:
        recommendation = f"Pay ${quarterly_payment:,.2f} per quarter"

    return {
        "net_profit": net_profit,
        "self_employment_tax": se_tax,
        "se_deduction": se_deduction,
        "adjusted_gross_income": agi,
        "qbi_deduction": qbi_deduction,
        "standard_deduction": std_deduction,
        "taxable_income": taxable_income,
        "income_tax": income_tax,
        "total_tax": total_tax,
        "effective_rate": effective_rate,
        "quarterly_payment": quarterly_payment,
        "q1_due": "April 15",
        "q2_due": "June 16",
        "q3_due": "September 15",
        "q4_due": "January 15 (next year)",
        "safe_harbor_quarterly": safe_harbor_quarterly,
        "recommendation": recommendation,
    }


# ---------------------------------------------------------------------------
# 1099-K tracker
# ---------------------------------------------------------------------------

FORM_1099K_THRESHOLD_2024 = Decimal("600")  # IRS phased-in threshold


def check_1099k_expectations(
    sales_by_platform: dict,
    tax_year: int,
) -> List[dict]:
    """
    Predict which platforms will issue you a 1099-K.

    Note: Platforms issue 1099-K if they process > $600 in payments to you
    (federal threshold for 2024+; state thresholds may be lower).
    """
    from typing import List
    results = []
    for platform, sales in sales_by_platform.items():
        will_receive = sales >= FORM_1099K_THRESHOLD_2024
        results.append({
            "platform": platform,
            "sales": sales,
            "will_receive_1099k": will_receive,
            "note": (
                "Expect a 1099-K. Reconcile against your own records."
                if will_receive
                else f"Below ${FORM_1099K_THRESHOLD_2024} threshold — may not receive 1099-K, but still report income."
            ),
        })
    return sorted(results, key=lambda x: x["sales"], reverse=True)
