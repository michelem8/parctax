"""
Florida sales tax compliance and multi-state economic nexus analyzer.

Key rules for your business:
─────────────────────────────────────────────────────────────────────────────
FLORIDA (home state):
  - State rate: 6%
  - Miami-Dade county surtax: 1% → total 7%
  - You must collect & remit on ALL Florida sales (in-person + online to FL)
  - Filing: Monthly (if > $1,000/mo average) or Quarterly
  - File via Florida DR-15: https://floridarevenue.com

MARKETPLACE FACILITATOR STATES (platform collects & remits FOR you):
  - Etsy, Shopify, TikTok Shop, Instagram/Meta, Faire: all are marketplace
    facilitators in all 50 states. They collect and remit sales tax on your
    behalf. YOU still owe Florida sales tax on your own Shopify direct sales
    and in-person sales (Square collects FL tax for you if configured).

ECONOMIC NEXUS (post-South Dakota v. Wayfair, 2018):
  - If you exceed a state's threshold, you must register and file there too.
  - Most common threshold: $100,000 in sales OR 200 transactions per year.
  - Key states to watch as you grow:
    CA: $500,000; TX: $500,000; NY: $500,000; FL (home): always.
  - Small sellers: if <$100k/$200 txns in every state, you're likely OK for
    now but watch your growth.

1099-K REPORTING (2024+ IRS rules):
  - $600 threshold for federal 1099-K (phased in; check current IRS guidance)
  - Etsy, Shopify, PayPal, etc. will send you a 1099-K
  - Report ALL income regardless of whether you receive a 1099-K
─────────────────────────────────────────────────────────────────────────────
"""

from decimal import Decimal
from typing import Dict, List, Tuple

from .models import Transaction

# Florida rates
FL_STATE_RATE = Decimal("0.06")
MIAMI_DADE_SURTAX = Decimal("0.01")
FL_TOTAL_RATE = FL_STATE_RATE + MIAMI_DADE_SURTAX  # 7%

# Economic nexus thresholds by state (sales $, transaction count)
# Source: State revenue departments, updated for 2024
NEXUS_THRESHOLDS: Dict[str, Tuple[int, int]] = {
    "AL": (250_000, 0),
    "AK": (100_000, 200),
    "AZ": (100_000, 0),
    "AR": (100_000, 200),
    "CA": (500_000, 0),
    "CO": (100_000, 0),
    "CT": (100_000, 200),
    "DE": (0, 0),       # No sales tax
    "FL": (100_000, 200),
    "GA": (100_000, 200),
    "HI": (100_000, 200),
    "ID": (100_000, 0),
    "IL": (100_000, 200),
    "IN": (100_000, 200),
    "IA": (100_000, 200),
    "KS": (100_000, 0),
    "KY": (100_000, 200),
    "LA": (100_000, 200),
    "ME": (100_000, 200),
    "MD": (100_000, 200),
    "MA": (100_000, 0),
    "MI": (100_000, 200),
    "MN": (100_000, 200),
    "MS": (250_000, 0),
    "MO": (100_000, 0),
    "MT": (0, 0),       # No sales tax
    "NE": (100_000, 200),
    "NV": (100_000, 200),
    "NH": (0, 0),       # No sales tax
    "NJ": (100_000, 200),
    "NM": (100_000, 0),
    "NY": (500_000, 100),
    "NC": (100_000, 200),
    "ND": (100_000, 200),
    "OH": (100_000, 200),
    "OK": (100_000, 0),
    "OR": (0, 0),       # No sales tax
    "PA": (100_000, 0),
    "RI": (100_000, 200),
    "SC": (100_000, 200),
    "SD": (100_000, 200),
    "TN": (100_000, 200),
    "TX": (500_000, 0),
    "UT": (100_000, 200),
    "VT": (100_000, 200),
    "VA": (100_000, 200),
    "WA": (100_000, 0),
    "WV": (100_000, 200),
    "WI": (100_000, 200),
    "WY": (100_000, 200),
}

# Marketplace facilitator platforms (they remit tax for you)
MARKETPLACE_FACILITATORS = {"Etsy", "TikTok", "Instagram", "Faire"}
# Shopify is a facilitator in most states for Shopify Payments; your own
# Shopify store requires you to collect/remit in FL (home state) and nexus states.


def analyze_nexus(
    transactions: List[Transaction],
    tax_year: int,
    home_state: str = "FL",
) -> Dict[str, dict]:
    """
    Analyze economic nexus exposure across all states.

    Returns a dict keyed by state code with:
      - total_sales: net sales to that state
      - txn_count: number of transactions
      - threshold_sales: nexus sales threshold ($)
      - threshold_txns: nexus transaction threshold
      - has_nexus: bool (exceeded threshold)
      - facilitator_sales: sales handled by marketplace facilitators
      - self_remit_sales: sales YOU must collect/remit on
    """
    from datetime import date
    year_start = date(tax_year, 1, 1)
    year_end = date(tax_year, 12, 31)

    state_data: Dict[str, dict] = {}

    for txn in transactions:
        if not (year_start <= txn.date <= year_end):
            continue
        state = txn.buyer_state or "UNKNOWN"
        if state not in state_data:
            state_data[state] = {
                "total_sales": Decimal("0"),
                "txn_count": 0,
                "facilitator_sales": Decimal("0"),
                "self_remit_sales": Decimal("0"),
            }

        net = txn.net_sales
        state_data[state]["total_sales"] += net
        state_data[state]["txn_count"] += 1

        if txn.platform.value in MARKETPLACE_FACILITATORS:
            state_data[state]["facilitator_sales"] += net
        else:
            state_data[state]["self_remit_sales"] += net

    # Evaluate nexus for each state
    result = {}
    for state, data in state_data.items():
        if state == "UNKNOWN":
            continue
        thresholds = NEXUS_THRESHOLDS.get(state, (100_000, 200))
        sales_threshold, txn_threshold = thresholds

        has_nexus = (
            state == home_state
            or (sales_threshold > 0 and data["total_sales"] >= sales_threshold)
            or (txn_threshold > 0 and data["txn_count"] >= txn_threshold)
        )

        result[state] = {
            **data,
            "threshold_sales": sales_threshold,
            "threshold_txns": txn_threshold,
            "has_nexus": has_nexus,
            "is_home_state": state == home_state,
            "no_sales_tax": sales_threshold == 0 and txn_threshold == 0,
        }

    return result


def florida_sales_tax_due(
    transactions: List[Transaction],
    tax_year: int,
) -> Dict[str, Decimal]:
    """
    Calculate Florida sales tax you owe to FDOR.

    Only non-marketplace-facilitator sales to FL are your responsibility.
    Marketplace platforms remit on your behalf.
    Returns monthly breakdown.
    """
    from datetime import date
    from collections import defaultdict

    year_start = date(tax_year, 1, 1)
    year_end = date(tax_year, 12, 31)

    monthly: Dict[str, Decimal] = defaultdict(Decimal)

    for txn in transactions:
        if not (year_start <= txn.date <= year_end):
            continue
        if txn.buyer_state != "FL" and txn.platform != __import__("parctax.models", fromlist=["Platform"]).Platform.IN_PERSON:
            continue
        if txn.platform.value in MARKETPLACE_FACILITATORS:
            continue

        # You owe FL sales tax on in-person and direct Shopify FL sales
        taxable_amount = txn.net_sales
        tax_due = (taxable_amount * FL_TOTAL_RATE).quantize(Decimal("0.01"))
        month_key = txn.date.strftime("%Y-%m")
        monthly[month_key] += tax_due

    return dict(sorted(monthly.items()))


def get_nexus_warnings(nexus_analysis: Dict[str, dict]) -> List[str]:
    """Return list of human-readable nexus warnings."""
    warnings = []
    for state, data in nexus_analysis.items():
        if data.get("no_sales_tax"):
            continue
        if data["has_nexus"] and not data["is_home_state"]:
            self_remit = data["self_remit_sales"]
            if self_remit > 0:
                warnings.append(
                    f"  ⚠  {state}: You have nexus (${data['total_sales']:,.2f} sales, "
                    f"{data['txn_count']} txns). "
                    f"${self_remit:,.2f} in non-facilitator sales may require registration."
                )
        elif not data["has_nexus"] and not data["is_home_state"]:
            pct_sales = int(data["total_sales"] / data["threshold_sales"] * 100) if data["threshold_sales"] else 0
            if pct_sales >= 50:
                warnings.append(
                    f"  →  {state}: Approaching nexus threshold "
                    f"(${data['total_sales']:,.2f} of ${data['threshold_sales']:,} threshold, {pct_sales}%)"
                )
    return sorted(warnings)
