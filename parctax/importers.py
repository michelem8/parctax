"""Platform-specific CSV importers for parctax.

Each platform exports CSV differently. These parsers normalize them into
the shared Transaction model.

Supported platforms:
  - Etsy (Download from: Finances > Payment Account CSV)
  - Shopify (Download from: Analytics > Reports > Finances Summary CSV)
  - Faire (Download from: Payments > Download CSV)
  - TikTok Shop (Download from: Seller Center > Orders > Export)
  - Instagram / Meta (Download from: Commerce Manager > Payouts > Export)
  - In-Person (Square, generic CSV, or manual entry template)
"""

import csv
import io
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import List, Optional

from .models import Platform, Transaction


def _dec(value: str, default: str = "0") -> Decimal:
    """Parse a dollar string to Decimal, stripping $ and commas."""
    try:
        cleaned = str(value).replace("$", "").replace(",", "").strip()
        if cleaned in ("", "-", "N/A", "None"):
            return Decimal(default)
        return Decimal(cleaned)
    except InvalidOperation:
        return Decimal(default)


def _date(value: str, fmt: str) -> Optional[datetime.date]:
    try:
        return datetime.strptime(value.strip(), fmt).date()
    except (ValueError, AttributeError):
        return None


# ---------------------------------------------------------------------------
# Etsy
# ---------------------------------------------------------------------------

def import_etsy(filepath: str) -> List[Transaction]:
    """
    Parse Etsy Payment Account CSV.

    Expected columns (Etsy's export):
      Date, Type, Title, Info, Currency, Amount, Fees & Taxes, Net
    Note: Etsy remits sales tax itself (marketplace facilitator), so
    tax_collected from buyer shows as a separate line type 'Tax'.
    """
    transactions = []
    path = Path(filepath)
    text = path.read_text(encoding="utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))

    # Group rows by order — Etsy may have separate Sale / Shipping / Tax rows
    orders: dict = {}
    for row in reader:
        txn_type = row.get("Type", "").strip()
        title = row.get("Title", "").strip()
        info = row.get("Info", "").strip()
        amount = _dec(row.get("Amount", "0"))
        net = _dec(row.get("Net", "0"))
        fees = _dec(row.get("Fees & Taxes", "0"))
        raw_date = row.get("Date", "").strip()
        txn_date = _date(raw_date, "%b %d, %Y") or _date(raw_date, "%Y-%m-%d")

        # Use the order ID embedded in Title/Info as grouping key
        order_id = info if info else title
        if not order_id:
            continue

        if order_id not in orders:
            orders[order_id] = {
                "date": txn_date,
                "id": order_id,
                "gross": Decimal("0"),
                "fees": Decimal("0"),
                "shipping": Decimal("0"),
                "tax": Decimal("0"),
                "refund": Decimal("0"),
            }

        entry = orders[order_id]
        if entry["date"] is None and txn_date:
            entry["date"] = txn_date

        if txn_type in ("Sale", "Listing"):
            entry["gross"] += amount if amount > 0 else Decimal("0")
            entry["fees"] += abs(fees)
        elif txn_type == "Shipping":
            entry["shipping"] += amount if amount > 0 else Decimal("0")
        elif txn_type in ("Tax", "Sales Tax"):
            entry["tax"] += amount if amount > 0 else Decimal("0")
        elif txn_type in ("Refund", "Return"):
            entry["refund"] += abs(amount)

    for oid, data in orders.items():
        if data["date"] is None:
            continue
        txn = Transaction(
            platform=Platform.ETSY,
            transaction_id=oid,
            date=data["date"],
            gross_sales=data["gross"],
            fees=data["fees"],
            refunds=data["refund"],
            shipping_collected=data["shipping"],
            shipping_paid=Decimal("0"),  # Enter separately in expenses
            tax_collected=data["tax"],
            buyer_state=None,  # Not in payment CSV; use orders CSV for state
        )
        transactions.append(txn)

    return transactions


# ---------------------------------------------------------------------------
# Shopify
# ---------------------------------------------------------------------------

def import_shopify(filepath: str) -> List[Transaction]:
    """
    Parse Shopify Finances Summary or Orders CSV.

    Shopify Orders CSV columns (subset used):
      Name, Email, Financial Status, Paid at, Fulfillment Status,
      Total, Subtotal, Shipping, Taxes, Refunded Amount,
      Billing Province, Billing Country Code,
      Lineitem name, ...
    """
    transactions = []
    path = Path(filepath)
    text = path.read_text(encoding="utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))

    for row in reader:
        order_id = row.get("Name", row.get("Order", "")).strip()
        paid_at = row.get("Paid at", row.get("Created at", "")).strip()
        txn_date = (
            _date(paid_at, "%Y-%m-%d %H:%M:%S %z")
            or _date(paid_at[:10], "%Y-%m-%d")
        )
        if txn_date is None or not order_id:
            continue

        financial_status = row.get("Financial Status", "").lower()
        if financial_status in ("voided", "pending"):
            continue

        gross = _dec(row.get("Subtotal", row.get("Total", "0")))
        shipping = _dec(row.get("Shipping", "0"))
        taxes = _dec(row.get("Taxes", "0"))
        refund = _dec(row.get("Refunded Amount", "0"))

        # Shopify charges multiple fees; approximate transaction fee
        # The actual fee detail comes from the Shopify Payouts CSV
        fees = _dec(row.get("Transaction Fees", row.get("Fees", "0")))

        state = row.get("Billing Province", row.get("Shipping Province", "")).strip().upper()
        country = row.get("Billing Country Code", row.get("Shipping Country Code", "US")).strip().upper()
        # Normalize state: Shopify may give full name or code
        if len(state) > 2:
            state = state[:2]

        txn = Transaction(
            platform=Platform.SHOPIFY,
            transaction_id=order_id,
            date=txn_date,
            gross_sales=gross,
            fees=fees,
            refunds=refund,
            shipping_collected=shipping,
            shipping_paid=Decimal("0"),
            tax_collected=taxes,
            buyer_state=state or None,
            buyer_country=country,
        )
        transactions.append(txn)

    return transactions


# ---------------------------------------------------------------------------
# Faire
# ---------------------------------------------------------------------------

def import_faire(filepath: str) -> List[Transaction]:
    """
    Parse Faire Payments CSV (wholesale orders).

    Faire CSV columns:
      Payment Date, Invoice ID, Brand Name, Order Total, Commission,
      Net Payout, Shipping Cost, Taxes Collected
    """
    transactions = []
    path = Path(filepath)
    text = path.read_text(encoding="utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))

    for row in reader:
        order_id = row.get("Invoice ID", row.get("Order ID", "")).strip()
        raw_date = row.get("Payment Date", row.get("Order Date", "")).strip()
        txn_date = _date(raw_date, "%Y-%m-%d") or _date(raw_date, "%m/%d/%Y")
        if txn_date is None:
            continue

        gross = _dec(row.get("Order Total", row.get("Subtotal", "0")))
        commission = _dec(row.get("Commission", row.get("Fees", "0")))
        shipping = _dec(row.get("Shipping Cost", row.get("Shipping Collected", "0")))
        taxes = _dec(row.get("Taxes Collected", "0"))

        txn = Transaction(
            platform=Platform.FAIRE,
            transaction_id=order_id,
            date=txn_date,
            gross_sales=gross,
            fees=commission,
            refunds=Decimal("0"),
            shipping_collected=shipping,
            shipping_paid=Decimal("0"),
            tax_collected=taxes,
            buyer_state=None,
        )
        transactions.append(txn)

    return transactions


# ---------------------------------------------------------------------------
# TikTok Shop
# ---------------------------------------------------------------------------

def import_tiktok(filepath: str) -> List[Transaction]:
    """
    Parse TikTok Shop Seller Center Orders CSV.

    TikTok CSV columns:
      Order ID, Order Date, Order Status, Product Revenue,
      TikTok Fee, Shipping Fee Charged to Buyer, Refund Amount,
      Customer State
    """
    transactions = []
    path = Path(filepath)
    text = path.read_text(encoding="utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))

    for row in reader:
        order_id = row.get("Order ID", "").strip()
        raw_date = row.get("Order Date", row.get("Paid Time", "")).strip()
        txn_date = (
            _date(raw_date, "%Y-%m-%d %H:%M:%S")
            or _date(raw_date[:10], "%Y-%m-%d")
            or _date(raw_date, "%m/%d/%Y")
        )
        if txn_date is None:
            continue

        status = row.get("Order Status", "").strip().lower()
        if status in ("cancelled", "cancel"):
            continue

        gross = _dec(row.get("Product Revenue", row.get("Item Total", "0")))
        fees = _dec(row.get("TikTok Fee", row.get("Platform Fee", "0")))
        shipping = _dec(row.get("Shipping Fee Charged to Buyer", row.get("Shipping Revenue", "0")))
        refund = _dec(row.get("Refund Amount", "0"))
        taxes = _dec(row.get("Sales Tax", row.get("Tax", "0")))
        state = row.get("Customer State", row.get("Buyer State", "")).strip().upper()

        txn = Transaction(
            platform=Platform.TIKTOK,
            transaction_id=order_id,
            date=txn_date,
            gross_sales=gross,
            fees=fees,
            refunds=refund,
            shipping_collected=shipping,
            shipping_paid=Decimal("0"),
            tax_collected=taxes,
            buyer_state=state[:2] if len(state) >= 2 else None,
        )
        transactions.append(txn)

    return transactions


# ---------------------------------------------------------------------------
# Instagram / Meta Commerce
# ---------------------------------------------------------------------------

def import_instagram(filepath: str) -> List[Transaction]:
    """
    Parse Meta Commerce Manager Payouts CSV.

    Meta CSV columns:
      Payout ID, Transaction Date, Order ID, Gross Sales, Meta Fee,
      Shipping Revenue, Tax Collected, Refund Amount, Buyer State
    """
    transactions = []
    path = Path(filepath)
    text = path.read_text(encoding="utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))

    for row in reader:
        order_id = row.get("Order ID", row.get("Payout ID", "")).strip()
        raw_date = row.get("Transaction Date", row.get("Date", "")).strip()
        txn_date = (
            _date(raw_date, "%Y-%m-%d")
            or _date(raw_date, "%m/%d/%Y")
            or _date(raw_date, "%b %d, %Y")
        )
        if txn_date is None:
            continue

        gross = _dec(row.get("Gross Sales", row.get("Order Amount", "0")))
        fees = _dec(row.get("Meta Fee", row.get("Selling Fee", "0")))
        shipping = _dec(row.get("Shipping Revenue", row.get("Shipping", "0")))
        taxes = _dec(row.get("Tax Collected", row.get("Sales Tax", "0")))
        refund = _dec(row.get("Refund Amount", row.get("Refunds", "0")))
        state = row.get("Buyer State", row.get("Ship To State", "")).strip().upper()

        txn = Transaction(
            platform=Platform.INSTAGRAM,
            transaction_id=order_id,
            date=txn_date,
            gross_sales=gross,
            fees=fees,
            refunds=refund,
            shipping_collected=shipping,
            shipping_paid=Decimal("0"),
            tax_collected=taxes,
            buyer_state=state[:2] if len(state) >= 2 else None,
        )
        transactions.append(txn)

    return transactions


# ---------------------------------------------------------------------------
# In-Person (Square / generic CSV / manual)
# ---------------------------------------------------------------------------

def import_in_person(filepath: str) -> List[Transaction]:
    """
    Parse Square Sales Report CSV or the parctax manual in-person template.

    Square CSV columns:
      Date, Time, Transaction ID, Category, Item, Qty, Price Point,
      Net Sales, Fees, Tax, Tip, Partial Refunds, Gross Sales

    parctax manual template columns:
      Date, Transaction ID, Gross Sales, Fees, Tax, Refunds, Notes
    """
    transactions = []
    path = Path(filepath)
    text = path.read_text(encoding="utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    fieldnames = reader.fieldnames or []

    for row in reader:
        # Auto-detect Square vs manual template
        if "Gross Sales" in fieldnames and "Net Sales" in fieldnames:
            # Square format
            raw_date = f"{row.get('Date', '')} {row.get('Time', '')}".strip()
            txn_date = (
                _date(raw_date, "%Y-%m-%d %H:%M:%S")
                or _date(row.get("Date", ""), "%Y-%m-%d")
                or _date(row.get("Date", ""), "%m/%d/%Y")
            )
            order_id = row.get("Transaction ID", "").strip()
            gross = _dec(row.get("Gross Sales", "0"))
            fees = _dec(row.get("Fees", "0"))
            taxes = _dec(row.get("Tax", "0"))
            refund = _dec(row.get("Partial Refunds", "0"))
        else:
            # Manual template
            raw_date = row.get("Date", "").strip()
            txn_date = _date(raw_date, "%Y-%m-%d") or _date(raw_date, "%m/%d/%Y")
            order_id = row.get("Transaction ID", "").strip()
            gross = _dec(row.get("Gross Sales", "0"))
            fees = _dec(row.get("Fees", "0"))
            taxes = _dec(row.get("Tax", "0"))
            refund = _dec(row.get("Refunds", "0"))

        if txn_date is None or gross == 0:
            continue

        txn = Transaction(
            platform=Platform.IN_PERSON,
            transaction_id=order_id,
            date=txn_date,
            gross_sales=gross,
            fees=fees,
            refunds=refund,
            shipping_collected=Decimal("0"),
            shipping_paid=Decimal("0"),
            tax_collected=taxes,
            buyer_state="FL",  # Miami in-person = Florida
        )
        transactions.append(txn)

    return transactions


# ---------------------------------------------------------------------------
# Unified loader
# ---------------------------------------------------------------------------

PLATFORM_IMPORTERS = {
    Platform.ETSY: import_etsy,
    Platform.SHOPIFY: import_shopify,
    Platform.FAIRE: import_faire,
    Platform.TIKTOK: import_tiktok,
    Platform.INSTAGRAM: import_instagram,
    Platform.IN_PERSON: import_in_person,
}


def load_transactions(platform: Platform, filepath: str) -> List[Transaction]:
    """Load and parse transactions for a given platform."""
    importer = PLATFORM_IMPORTERS.get(platform)
    if not importer:
        raise ValueError(f"No importer available for platform: {platform}")
    return importer(filepath)
