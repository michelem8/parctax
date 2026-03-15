"""
parctax CLI — Tax filing tool for a Miami dog accessories brand.

Usage examples:
  python -m parctax summary --year 2024 --etsy etsy.csv --shopify shopify.csv
  python -m parctax checklist --year 2024
  python -m parctax estimated --profit 45000
  python -m parctax template --platform in_person
"""

import sys
from decimal import Decimal
from pathlib import Path
from typing import Optional

import click
from rich.console import Console

from .aggregator import aggregate, quarterly_breakdown
from .deductions import EXPENSE_CATEGORIES, build_schedule_c
from .estimated_tax import calculate_estimated_taxes, check_1099k_expectations
from .importers import Platform, load_transactions
from .models import Expense, Transaction
from .reports import (
    console as rich_console,
    print_checklist,
    print_estimated_tax,
    print_florida_sales_tax,
    print_income_summary,
    print_nexus_report,
    print_schedule_c,
)
from .sales_tax import analyze_nexus, florida_sales_tax_due

console = Console()


@click.group()
@click.version_option("1.0.0", prog_name="parctax")
def cli():
    """parctax — Tax filing tool for a Miami dog accessories brand.

    Supports: Etsy, Shopify, Faire, TikTok, Instagram, In-Person sales.
    """
    pass


# ---------------------------------------------------------------------------
# summary command
# ---------------------------------------------------------------------------

@cli.command()
@click.option("--year", "-y", type=int, required=True, help="Tax year (e.g. 2024)")
@click.option("--etsy", type=click.Path(exists=True), default=None, help="Etsy Payment CSV")
@click.option("--shopify", type=click.Path(exists=True), default=None, help="Shopify Orders CSV")
@click.option("--faire", type=click.Path(exists=True), default=None, help="Faire Payments CSV")
@click.option("--tiktok", type=click.Path(exists=True), default=None, help="TikTok Shop Orders CSV")
@click.option("--instagram", type=click.Path(exists=True), default=None, help="Meta/Instagram Payouts CSV")
@click.option("--inperson", type=click.Path(exists=True), default=None, help="Square/In-Person Sales CSV")
@click.option("--expenses", type=click.Path(exists=True), default=None, help="Expenses CSV (parctax format)")
@click.option("--inv-begin", type=float, default=0.0, help="Beginning inventory value ($)")
@click.option("--inv-end", type=float, default=0.0, help="Ending inventory value ($)")
@click.option("--home-office-sqft", type=int, default=0, help="Home office square footage")
@click.option("--home-sqft", type=int, default=0, help="Total home square footage")
@click.option("--home-rent", type=float, default=0.0, help="Annual home rent/mortgage ($)")
@click.option("--filing-status", type=click.Choice(["single", "married"]), default="single")
@click.option("--prior-year-tax", type=float, default=None, help="Prior year total federal tax paid")
def summary(
    year, etsy, shopify, faire, tiktok, instagram, inperson, expenses,
    inv_begin, inv_end, home_office_sqft, home_sqft, home_rent,
    filing_status, prior_year_tax,
):
    """Full tax summary: income, Schedule C, estimated taxes, nexus analysis."""

    transactions: list[Transaction] = []

    platform_files = [
        (Platform.ETSY, etsy),
        (Platform.SHOPIFY, shopify),
        (Platform.FAIRE, faire),
        (Platform.TIKTOK, tiktok),
        (Platform.INSTAGRAM, instagram),
        (Platform.IN_PERSON, inperson),
    ]

    for platform, filepath in platform_files:
        if filepath:
            try:
                txns = load_transactions(platform, filepath)
                transactions.extend(txns)
                console.print(f"[green]✓[/green] Loaded {len(txns)} transactions from {platform.value}")
            except Exception as e:
                console.print(f"[red]✗ Error loading {platform.value}: {e}[/red]")

    if not transactions:
        console.print("[yellow]No transactions loaded. Run with CSV file paths to analyze your data.[/yellow]")
        console.print("  Example: parctax summary --year 2024 --etsy etsy_payments.csv --shopify orders.csv")
        console.print("\nShowing estimated tax calculator only based on --profit flag.\n")

    # Load expenses CSV
    expense_list: list[Expense] = []
    if expenses:
        expense_list = _load_expenses_csv(expenses)
        console.print(f"[green]✓[/green] Loaded {len(expense_list)} expense records")

    # Aggregate
    tax_summary = aggregate(transactions, year, expense_list)

    # Reports
    print_income_summary(tax_summary)

    # Schedule C
    sc = build_schedule_c(
        tax_summary,
        expense_list,
        inventory_beginning=Decimal(str(inv_begin)),
        inventory_ending=Decimal(str(inv_end)),
        home_office_sqft=home_office_sqft,
        total_home_sqft=home_sqft,
        annual_home_rent=Decimal(str(home_rent)),
    )
    print_schedule_c(sc)

    # Estimated taxes
    net_profit = sc["totals"]["net_profit"]
    est = calculate_estimated_taxes(
        net_profit=net_profit,
        filing_status=filing_status,
        prior_year_tax=Decimal(str(prior_year_tax)) if prior_year_tax else None,
    )
    print_estimated_tax(est)

    # Quarterly income breakdown
    if transactions:
        quarters = quarterly_breakdown(transactions, year)
        console.print("\n[bold]Quarterly Sales Breakdown:[/bold]")
        for q, sales in quarters.items():
            console.print(f"  {q}: [cyan]${sales:,.2f}[/cyan]")

    # Nexus analysis
    if transactions:
        nexus = analyze_nexus(transactions, year)
        print_nexus_report(nexus)

        # FL sales tax
        fl_monthly = florida_sales_tax_due(transactions, year)
        print_florida_sales_tax(fl_monthly)

    # 1099-K expectations
    if tax_summary.sales_by_platform:
        console.print()
        console.print("[bold]1099-K Expectations:[/bold]")
        k_list = check_1099k_expectations(tax_summary.sales_by_platform, year)
        for item in k_list:
            icon = "[green]✓[/green]" if item["will_receive_1099k"] else "[dim]–[/dim]"
            console.print(f"  {icon} {item['platform']}: ${item['sales']:,.2f} — {item['note']}")


# ---------------------------------------------------------------------------
# estimated command (standalone)
# ---------------------------------------------------------------------------

@cli.command()
@click.option("--profit", "-p", type=float, required=True, help="Expected net profit ($)")
@click.option("--other-income", type=float, default=0.0, help="Other income (W-2, etc.) ($)")
@click.option("--filing-status", type=click.Choice(["single", "married"]), default="single")
@click.option("--prior-year-tax", type=float, default=None, help="Prior year total federal tax paid ($)")
def estimated(profit, other_income, filing_status, prior_year_tax):
    """Calculate quarterly estimated federal tax payments (Form 1040-ES)."""
    est = calculate_estimated_taxes(
        net_profit=Decimal(str(profit)),
        other_income=Decimal(str(other_income)),
        filing_status=filing_status,
        prior_year_tax=Decimal(str(prior_year_tax)) if prior_year_tax else None,
    )
    print_estimated_tax(est)


# ---------------------------------------------------------------------------
# checklist command
# ---------------------------------------------------------------------------

@cli.command()
@click.option("--year", "-y", type=int, required=True, help="Tax year")
def checklist(year):
    """Print a complete tax prep checklist for a multi-platform dog brand."""
    print_checklist(year)


# ---------------------------------------------------------------------------
# categories command
# ---------------------------------------------------------------------------

@cli.command()
def categories():
    """List all deductible expense categories with Schedule C line mappings."""
    from .deductions import SCHEDULE_C_LINES
    console.print("\n[bold cyan]Deductible Expense Categories[/bold cyan]\n")
    for cat, info in EXPENSE_CATEGORIES.items():
        line_info = SCHEDULE_C_LINES.get(info["schedule_c"], ("", info["schedule_c"]))
        console.print(f"[bold]{cat}[/bold]")
        console.print(f"  Schedule C: {line_info[0]} – {line_info[1]}")
        console.print(f"  [dim]{info['notes']}[/dim]")
        if info["examples"]:
            console.print(f"  Examples: {', '.join(info['examples'])}")
        console.print()


# ---------------------------------------------------------------------------
# template command
# ---------------------------------------------------------------------------

@cli.command()
@click.option("--platform", type=click.Choice([p.value.lower().replace("-", "_") for p in Platform]),
              default="in_person", help="Platform to generate CSV template for")
@click.option("--output", "-o", type=click.Path(), default=None, help="Output file path")
def template(platform, output):
    """Generate a blank CSV template for manual data entry."""
    templates = {
        "in_person": {
            "filename": "in_person_sales_template.csv",
            "header": "Date,Transaction ID,Gross Sales,Fees,Tax,Refunds,Notes",
            "example": "2024-01-15,TXN001,45.00,1.17,3.15,0.00,Wynwood Market",
        },
        "etsy": {
            "filename": "etsy_payments_template.csv",
            "header": "Date,Type,Title,Info,Currency,Amount,Fees & Taxes,Net",
            "example": "Jan 15, 2024,Sale,Dog Bandana,Order #1234,USD,25.00,-1.85,23.15",
        },
        "shopify": {
            "filename": "shopify_orders_template.csv",
            "header": "Name,Paid at,Financial Status,Subtotal,Shipping,Taxes,Refunded Amount,Fees,Billing Province,Billing Country Code",
            "example": "#1001,2024-01-15 10:30:00 -0500,paid,35.00,5.00,2.45,0.00,1.05,FL,US",
        },
        "faire": {
            "filename": "faire_payments_template.csv",
            "header": "Payment Date,Invoice ID,Order Total,Commission,Net Payout,Shipping Cost,Taxes Collected",
            "example": "2024-01-15,INV-001,120.00,18.00,102.00,0.00,0.00",
        },
        "tiktok": {
            "filename": "tiktok_orders_template.csv",
            "header": "Order ID,Order Date,Order Status,Product Revenue,TikTok Fee,Shipping Fee Charged to Buyer,Refund Amount,Sales Tax,Customer State",
            "example": "TT001,2024-01-15 10:00:00,Completed,29.99,1.50,4.99,0.00,2.10,CA",
        },
        "instagram": {
            "filename": "instagram_payouts_template.csv",
            "header": "Order ID,Transaction Date,Gross Sales,Meta Fee,Shipping Revenue,Tax Collected,Refund Amount,Buyer State",
            "example": "IG001,2024-01-15,39.99,2.00,5.99,2.80,0.00,NY",
        },
    }

    # normalize
    key = platform.replace("-", "_")
    tmpl = templates.get(key, templates["in_person"])

    content = f"{tmpl['header']}\n{tmpl['example']}\n"

    outfile = output or tmpl["filename"]
    Path(outfile).write_text(content)
    console.print(f"[green]✓[/green] Template written to: [cyan]{outfile}[/cyan]")
    console.print(f"\n[dim]Fill in your data and run:[/dim]")
    console.print(f"  parctax summary --year 2024 --{key} {outfile}")


# ---------------------------------------------------------------------------
# expenses template command
# ---------------------------------------------------------------------------

@cli.command("expenses-template")
@click.option("--output", "-o", type=click.Path(), default="expenses_template.csv")
def expenses_template(output):
    """Generate a blank expenses CSV template."""
    from .deductions import SCHEDULE_C_LINES
    header = "Date,Category,Description,Amount,Vendor,Schedule C Line,Notes"
    examples = [
        "2024-01-10,Inventory / Product Cost,Dog bandana wholesale order,850.00,Miami Pet Wholesale,purchases,January restock",
        "2024-01-15,Packaging / Supplies,Tissue paper and mailers,45.00,Uline,materials_supplies,",
        "2024-01-31,Platform Fees,Shopify monthly plan,39.00,Shopify,commissions,",
        "2024-02-01,Shipping Postage,Pirateship labels Jan,78.50,Pirateship,other,",
        "2024-02-14,Advertising,Meta Ads Feb,120.00,Meta,advertising,Valentine's Day campaign",
        "2024-03-01,Home Office,Home office - simplified method,1500.00,Landlord,home_office,300 sqft x $5",
        "2024-06-01,Market / Trade Show,Wynwood Marketplace booth,200.00,Wynwood Arts,other,",
        "2024-07-04,Vehicle / Mileage,Post office and market trips - 450 miles,301.50,IRS mileage,car_truck,450 miles @ $0.67",
    ]
    content = header + "\n" + "\n".join(examples) + "\n"
    Path(output).write_text(content)
    console.print(f"[green]✓[/green] Expenses template written to: [cyan]{output}[/cyan]")
    console.print("\n[bold]Valid Schedule C line values:[/bold]")
    for key in SCHEDULE_C_LINES:
        line, desc = SCHEDULE_C_LINES[key]
        console.print(f"  [cyan]{key}[/cyan] → {line}: {desc}")


# ---------------------------------------------------------------------------
# Helper: load expenses CSV
# ---------------------------------------------------------------------------

def _load_expenses_csv(filepath: str) -> list:
    import csv
    from datetime import datetime
    expenses = []
    with open(filepath, encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                exp_date = (
                    datetime.strptime(row.get("Date", "").strip(), "%Y-%m-%d").date()
                    or datetime.strptime(row.get("Date", "").strip(), "%m/%d/%Y").date()
                )
            except ValueError:
                try:
                    exp_date = datetime.strptime(row.get("Date", "").strip(), "%m/%d/%Y").date()
                except ValueError:
                    continue
            amount_str = row.get("Amount", "0").replace("$", "").replace(",", "").strip()
            try:
                amount = Decimal(amount_str)
            except Exception:
                continue
            expense = Expense(
                date=exp_date,
                category=row.get("Category", "Other").strip(),
                description=row.get("Description", "").strip(),
                amount=amount,
                vendor=row.get("Vendor", "").strip(),
                schedule_c_line=row.get("Schedule C Line", "other").strip(),
                notes=row.get("Notes", "").strip(),
            )
            expenses.append(expense)
    return expenses


def main():
    cli()


if __name__ == "__main__":
    main()
