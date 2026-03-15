"""Sales aggregation and tax summary engine."""
from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import List, Optional

from .models import Platform, TaxSummary, Transaction


def aggregate(
    transactions: List[Transaction],
    tax_year: int,
    expenses: Optional[list] = None,
) -> TaxSummary:
    """
    Aggregate transactions into a TaxSummary for the given tax year.

    Only transactions whose date falls within January 1 – December 31
    of tax_year are included.
    """
    summary = TaxSummary(tax_year=tax_year)
    year_start = date(tax_year, 1, 1)
    year_end = date(tax_year, 12, 31)

    sales_by_platform: dict[str, Decimal] = defaultdict(Decimal)
    sales_by_state: dict[str, Decimal] = defaultdict(Decimal)

    for txn in transactions:
        if not (year_start <= txn.date <= year_end):
            continue

        summary.total_gross_sales += txn.gross_sales
        summary.total_refunds += txn.refunds
        summary.total_platform_fees += txn.fees
        summary.total_shipping_collected += txn.shipping_collected
        summary.total_shipping_paid += txn.shipping_paid
        summary.total_sales_tax_collected += txn.tax_collected

        sales_by_platform[txn.platform.value] += txn.net_sales
        if txn.buyer_state:
            sales_by_state[txn.buyer_state] += txn.net_sales

    summary.sales_by_platform = dict(sales_by_platform)
    summary.sales_by_state = dict(sorted(sales_by_state.items(), key=lambda x: x[1], reverse=True))

    # Aggregate expenses
    if expenses:
        expenses_by_category: dict[str, Decimal] = defaultdict(Decimal)
        for exp in expenses:
            year_exp = exp.date.year if hasattr(exp.date, "year") else tax_year
            if year_exp == tax_year:
                summary.total_expenses += exp.amount
                expenses_by_category[exp.category] += exp.amount
        summary.expenses_by_category = dict(expenses_by_category)

    return summary


def filter_by_platform(
    transactions: List[Transaction], platform: Platform
) -> List[Transaction]:
    return [t for t in transactions if t.platform == platform]


def filter_by_date_range(
    transactions: List[Transaction], start: date, end: date
) -> List[Transaction]:
    return [t for t in transactions if start <= t.date <= end]


def quarterly_breakdown(
    transactions: List[Transaction], tax_year: int
) -> dict:
    """
    Break down net sales by IRS quarter for estimated tax purposes.

    Q1: Jan 1 – Mar 31
    Q2: Apr 1 – May 31
    Q3: Jun 1 – Aug 31
    Q4: Sep 1 – Dec 31
    """
    quarters = {
        "Q1 (Jan–Mar)": (date(tax_year, 1, 1), date(tax_year, 3, 31)),
        "Q2 (Apr–May)": (date(tax_year, 4, 1), date(tax_year, 5, 31)),
        "Q3 (Jun–Aug)": (date(tax_year, 6, 1), date(tax_year, 8, 31)),
        "Q4 (Sep–Dec)": (date(tax_year, 9, 1), date(tax_year, 12, 31)),
    }

    result = {}
    for label, (start, end) in quarters.items():
        q_txns = filter_by_date_range(transactions, start, end)
        net = sum(t.net_sales for t in q_txns)
        result[label] = net

    return result
