"""
Schedule C deduction categories and helper for a dog accessories brand.

IRS Schedule C – Profit or Loss from Business
Business type: Retail – Dog Accessories (NAICS 459910 / SIC 5999)

This module maps your expense types to the correct Schedule C lines and
provides guidance on what is deductible for a product-based e-commerce brand.
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import List

from .models import Expense


# ---------------------------------------------------------------------------
# Schedule C line definitions for a product-based brand
# ---------------------------------------------------------------------------

SCHEDULE_C_LINES = {
    # Part I – Income (reference only; computed from transactions)
    "gross_receipts": ("Line 1", "Gross receipts or sales"),
    "returns": ("Line 2", "Returns and allowances"),
    "cogs": ("Line 4", "Cost of goods sold (from Part III)"),

    # Part II – Expenses
    "advertising": ("Line 8", "Advertising"),
    "car_truck": ("Line 9", "Car and truck expenses"),
    "commissions": ("Line 10", "Commissions and fees (platform fees)"),
    "insurance": ("Line 15", "Insurance (other than health)"),
    "legal_professional": ("Line 17", "Legal and professional services"),
    "office": ("Line 18", "Office expense"),
    "rent_lease_equipment": ("Line 20b", "Rent or lease – machinery/equipment"),
    "repairs": ("Line 21", "Repairs and maintenance"),
    "supplies": ("Line 22", "Supplies"),
    "taxes_licenses": ("Line 23", "Taxes and licenses"),
    "travel": ("Line 24a", "Travel"),
    "meals": ("Line 24b", "Meals (50% deductible)"),
    "utilities": ("Line 25", "Utilities"),
    "wages": ("Line 26", "Wages"),
    "other": ("Line 27a", "Other expenses"),
    "home_office": ("Line 30", "Home office deduction"),

    # Part III – Cost of Goods Sold
    "inventory_beginning": ("COGS – Line 35", "Inventory at beginning of year"),
    "purchases": ("COGS – Line 36", "Purchases less cost of items withdrawn"),
    "labor": ("COGS – Line 37", "Cost of labor"),
    "materials_supplies": ("COGS – Line 38", "Materials and supplies"),
    "inventory_ending": ("COGS – Line 41", "Inventory at end of year"),
}


# ---------------------------------------------------------------------------
# Common deduction categories for a dog accessories brand
# ---------------------------------------------------------------------------

EXPENSE_CATEGORIES = {
    # Cost of Goods Sold
    "Inventory / Product Cost": {
        "schedule_c": "purchases",
        "notes": "Wholesale cost of dog accessories you buy to resell.",
        "examples": ["Faire orders", "wholesale suppliers", "manufacturer invoices"],
    },
    "Packaging / Supplies": {
        "schedule_c": "materials_supplies",
        "notes": "Tissue paper, poly mailers, boxes, labels, tape, stickers.",
        "examples": ["Uline", "EcoEnclose", "Etsy packaging suppliers"],
    },

    # Platform & Payment Fees
    "Platform Fees": {
        "schedule_c": "commissions",
        "notes": "Etsy listing/transaction fees, Shopify subscription, Faire commission, "
                 "TikTok Shop fees, Meta selling fees.",
        "examples": ["Etsy $0.20 listing fees", "Shopify $39/mo", "Faire 15% commission"],
    },
    "Payment Processing": {
        "schedule_c": "commissions",
        "notes": "Stripe, PayPal, Square processing fees (usually 2.6%–3.5%).",
        "examples": ["Stripe fees", "PayPal fees", "Square processing"],
    },

    # Shipping
    "Shipping Postage": {
        "schedule_c": "other",
        "notes": "USPS, UPS, FedEx, Pirateship postage paid to ship orders.",
        "examples": ["Pirateship labels", "USPS click-n-ship", "UPS account"],
    },
    "Shipping Supplies": {
        "schedule_c": "supplies",
        "notes": "Bubble wrap, packing peanuts, void fill, fragile stickers.",
        "examples": [],
    },

    # Marketing & Advertising
    "Advertising": {
        "schedule_c": "advertising",
        "notes": "Etsy Ads, Meta/Instagram Ads, TikTok Ads, influencer payments.",
        "examples": ["Etsy Offsite Ads", "Meta Ads Manager", "TikTok ad spend"],
    },
    "Photography / Content": {
        "schedule_c": "advertising",
        "notes": "Product photography, video production, props, editing software.",
        "examples": ["Adobe Lightroom", "Canva Pro", "photographer invoices"],
    },
    "Brand / Design": {
        "schedule_c": "advertising",
        "notes": "Logo design, brand identity, packaging design.",
        "examples": ["Fiverr designer", "99designs", "Canva subscription"],
    },

    # Software & Technology
    "Software Subscriptions": {
        "schedule_c": "office",
        "notes": "Shopify, inventory mgmt, accounting software, email marketing.",
        "examples": ["Shopify", "Klaviyo", "QuickBooks", "Mailchimp"],
    },
    "Website / Domain": {
        "schedule_c": "office",
        "notes": "Domain registration, web hosting, SSL certificates.",
        "examples": ["GoDaddy", "Cloudflare", "Squarespace"],
    },

    # Home Office (if applicable)
    "Home Office": {
        "schedule_c": "home_office",
        "notes": "Deduct the business-use % of home expenses (rent, utilities, internet). "
                 "Use Form 8829 or Simplified Method ($5/sq ft, max 300 sq ft = $1,500/yr). "
                 "Must be used REGULARLY and EXCLUSIVELY for business.",
        "examples": ["Rent portion", "Internet", "Electricity"],
    },

    # Professional Services
    "Accounting / Tax Prep": {
        "schedule_c": "legal_professional",
        "notes": "CPA fees, tax software (TurboTax Self-Employed, TaxAct), bookkeeper.",
        "examples": ["CPA invoice", "TurboTax Self-Employed"],
    },
    "Legal": {
        "schedule_c": "legal_professional",
        "notes": "Trademark filing, contract review, business formation.",
        "examples": ["USPTO trademark filing", "attorney fees"],
    },

    # Physical / Events
    "Market / Trade Show": {
        "schedule_c": "other",
        "notes": "Booth fees, travel to in-person markets, display fixtures.",
        "examples": ["Wynwood market booth fee", "display shelving", "banner printing"],
    },
    "Vehicle / Mileage": {
        "schedule_c": "car_truck",
        "notes": "Driving to post office, markets, suppliers. Keep a mileage log. "
                 "2024 IRS rate: 67 cents/mile. Or deduct actual expenses.",
        "examples": ["Post office trips", "market drives", "supply pickups"],
    },

    # Other
    "Bank Fees": {
        "schedule_c": "other",
        "notes": "Business checking account fees, wire fees.",
        "examples": [],
    },
    "Education / Training": {
        "schedule_c": "other",
        "notes": "Business courses, books, workshops directly related to your business.",
        "examples": ["Etsy seller course", "e-commerce masterclass"],
    },
    "Insurance": {
        "schedule_c": "insurance",
        "notes": "Product liability insurance, business insurance.",
        "examples": [],
    },
    "Meals (50%)": {
        "schedule_c": "meals",
        "notes": "Business meals with clients/partners. Only 50% is deductible.",
        "examples": [],
    },
}


@dataclass
class ScheduleCLine:
    line: str
    description: str
    amount: Decimal


def build_schedule_c(
    summary,  # TaxSummary
    expenses: List[Expense],
    inventory_beginning: Decimal = Decimal("0"),
    inventory_ending: Decimal = Decimal("0"),
    home_office_sqft: int = 0,
    total_home_sqft: int = 0,
    annual_home_rent: Decimal = Decimal("0"),
    home_office_use_actual: bool = False,
) -> dict:
    """
    Build a Schedule C summary with all lines populated.

    Returns a dict with sections: income, cogs, expenses, totals.
    """
    # ── Part I: Income ──────────────────────────────────────────────────────
    gross_receipts = summary.net_sales + summary.total_shipping_collected
    returns_allowances = summary.total_refunds  # already subtracted in net_sales but for clarity

    # ── Part III: Cost of Goods Sold ────────────────────────────────────────
    purchases = sum(
        e.amount for e in expenses if e.schedule_c_line == "purchases"
    )
    materials = sum(
        e.amount for e in expenses if e.schedule_c_line == "materials_supplies"
    )
    cogs = inventory_beginning + purchases + materials - inventory_ending

    # ── Part II: Expenses ───────────────────────────────────────────────────
    by_line: dict = {}

    # Platform fees go to commissions (Line 10)
    by_line["commissions"] = summary.total_platform_fees + sum(
        e.amount for e in expenses
        if e.schedule_c_line == "commissions" and e.category != "Platform Fees"
    )

    # Shipping paid goes to "other expenses"
    shipping_deduction = summary.total_shipping_paid + sum(
        e.amount for e in expenses if e.schedule_c_line == "other" and "ship" in e.category.lower()
    )

    # Map all other expenses to lines
    expense_line_totals: dict = {}
    for exp in expenses:
        line = exp.schedule_c_line or "other"
        if line in ("purchases", "materials_supplies"):
            continue  # already in COGS
        if line == "commissions":
            continue  # already handled
        expense_line_totals[line] = expense_line_totals.get(line, Decimal("0")) + exp.amount

    # Home office deduction
    home_office = Decimal("0")
    if home_office_sqft > 0 and total_home_sqft > 0:
        if home_office_use_actual:
            pct = Decimal(str(home_office_sqft / total_home_sqft))
            home_office = (annual_home_rent * pct).quantize(Decimal("0.01"))
        else:
            # Simplified method: $5/sq ft, max 300 sq ft
            qualifying_sqft = min(home_office_sqft, 300)
            home_office = Decimal(str(qualifying_sqft * 5))

    # Assemble all deductions
    all_deductions = {
        "advertising": expense_line_totals.get("advertising", Decimal("0")),
        "car_truck": expense_line_totals.get("car_truck", Decimal("0")),
        "commissions": by_line["commissions"],
        "insurance": expense_line_totals.get("insurance", Decimal("0")),
        "legal_professional": expense_line_totals.get("legal_professional", Decimal("0")),
        "office": expense_line_totals.get("office", Decimal("0")),
        "supplies": expense_line_totals.get("supplies", Decimal("0")),
        "taxes_licenses": expense_line_totals.get("taxes_licenses", Decimal("0")),
        "travel": expense_line_totals.get("travel", Decimal("0")),
        "meals": expense_line_totals.get("meals", Decimal("0")) * Decimal("0.5"),  # 50% limit
        "utilities": expense_line_totals.get("utilities", Decimal("0")),
        "wages": expense_line_totals.get("wages", Decimal("0")),
        "other": (
            expense_line_totals.get("other", Decimal("0"))
            + shipping_deduction
        ),
        "home_office": home_office,
    }

    total_expenses = sum(all_deductions.values())
    gross_profit = gross_receipts - cogs
    net_profit = gross_profit - total_expenses

    return {
        "part_i": {
            "gross_receipts": gross_receipts,
            "returns_allowances": returns_allowances,
            "cogs": cogs,
            "gross_profit": gross_profit,
        },
        "part_ii": all_deductions,
        "part_iii": {
            "inventory_beginning": inventory_beginning,
            "purchases": purchases,
            "materials": materials,
            "inventory_ending": inventory_ending,
            "cogs": cogs,
        },
        "totals": {
            "total_expenses": total_expenses,
            "net_profit": net_profit,
        },
        "home_office": {
            "sqft": home_office_sqft,
            "total_sqft": total_home_sqft,
            "deduction": home_office,
        },
    }
