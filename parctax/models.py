"""Core data models for parctax."""
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Optional


class Platform(str, Enum):
    ETSY = "Etsy"
    SHOPIFY = "Shopify"
    FAIRE = "Faire"
    TIKTOK = "TikTok"
    INSTAGRAM = "Instagram"
    IN_PERSON = "In-Person"
    OTHER = "Other"


class TaxCategory(str, Enum):
    PRODUCT_SALES = "Product Sales"
    SHIPPING = "Shipping"
    REFUND = "Refund"
    FEE = "Platform Fee"
    ADVERTISING = "Advertising"
    OTHER = "Other"


@dataclass
class Transaction:
    """A single sales transaction from any platform."""
    platform: Platform
    transaction_id: str
    date: date
    gross_sales: Decimal          # Revenue before fees/refunds
    fees: Decimal                 # Platform fees, processing fees
    refunds: Decimal              # Refunds issued
    shipping_collected: Decimal   # Shipping charged to buyer
    shipping_paid: Decimal        # Actual shipping cost paid by seller
    tax_collected: Decimal        # Sales tax collected from buyer
    buyer_state: Optional[str]    # 2-letter state code (None = unknown/in-person)
    buyer_country: str = "US"
    notes: str = ""

    @property
    def net_sales(self) -> Decimal:
        """Gross sales minus refunds."""
        return self.gross_sales - self.refunds

    @property
    def net_revenue(self) -> Decimal:
        """Net sales minus platform fees (your actual income)."""
        return self.net_sales - self.fees

    @property
    def net_shipping(self) -> Decimal:
        """Shipping collected minus shipping paid (profit/loss on shipping)."""
        return self.shipping_collected - self.shipping_paid


@dataclass
class Expense:
    """A business expense."""
    date: date
    category: str
    description: str
    amount: Decimal
    vendor: str = ""
    notes: str = ""
    # Schedule C line mapping
    schedule_c_line: str = ""


@dataclass
class TaxSummary:
    """Aggregated tax data for a period."""
    tax_year: int
    total_gross_sales: Decimal = Decimal("0")
    total_refunds: Decimal = Decimal("0")
    total_platform_fees: Decimal = Decimal("0")
    total_shipping_collected: Decimal = Decimal("0")
    total_shipping_paid: Decimal = Decimal("0")
    total_sales_tax_collected: Decimal = Decimal("0")
    total_expenses: Decimal = Decimal("0")
    sales_by_platform: dict = field(default_factory=dict)
    sales_by_state: dict = field(default_factory=dict)
    expenses_by_category: dict = field(default_factory=dict)

    @property
    def net_sales(self) -> Decimal:
        return self.total_gross_sales - self.total_refunds

    @property
    def gross_income(self) -> Decimal:
        """Net sales + shipping collected (what you report as income)."""
        return self.net_sales + self.total_shipping_collected

    @property
    def total_deductions(self) -> Decimal:
        """All deductible expenses including platform fees and shipping paid."""
        return (
            self.total_platform_fees
            + self.total_shipping_paid
            + self.total_expenses
        )

    @property
    def net_profit(self) -> Decimal:
        """Taxable profit (Schedule C line 31)."""
        return self.gross_income - self.total_deductions

    @property
    def self_employment_tax(self) -> Decimal:
        """SE tax = 15.3% on 92.35% of net profit."""
        if self.net_profit <= 0:
            return Decimal("0")
        se_base = self.net_profit * Decimal("0.9235")
        return (se_base * Decimal("0.153")).quantize(Decimal("0.01"))

    @property
    def se_tax_deduction(self) -> Decimal:
        """Half of SE tax is deductible on Schedule 1."""
        return (self.self_employment_tax / 2).quantize(Decimal("0.01"))
