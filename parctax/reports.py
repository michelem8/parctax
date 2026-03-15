"""Rich terminal reports for parctax."""
from decimal import Decimal
from typing import List, Optional

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich import box
from rich.text import Text

console = Console()


def _fmt(amount: Decimal, color: str = "green") -> str:
    if amount < 0:
        return f"[red](${abs(amount):,.2f})[/red]"
    return f"[{color}]${amount:,.2f}[/{color}]"


def print_income_summary(summary) -> None:
    """Print a full income summary table."""
    console.print()
    console.print(Panel(
        f"[bold cyan]Tax Year {summary.tax_year} — Income Summary[/bold cyan]",
        box=box.DOUBLE_EDGE,
    ))

    # Sales by platform
    t = Table("Platform", "Net Sales", box=box.SIMPLE_HEAVY)
    t.columns[0].style = "bold"
    t.columns[1].justify = "right"
    for platform, sales in sorted(summary.sales_by_platform.items(), key=lambda x: x[1], reverse=True):
        t.add_row(platform, _fmt(sales))
    console.print(t)

    # Totals
    t2 = Table("Line Item", "Amount", box=box.SIMPLE_HEAVY)
    t2.columns[0].style = "dim"
    t2.columns[1].justify = "right"
    rows = [
        ("Gross Sales", summary.total_gross_sales, "white"),
        ("  – Refunds", summary.total_refunds, "red"),
        ("Net Sales", summary.net_sales, "cyan"),
        ("  + Shipping Collected", summary.total_shipping_collected, "white"),
        ("Gross Income", summary.gross_income, "cyan"),
        ("  – Platform Fees", summary.total_platform_fees, "red"),
        ("  – Shipping Paid", summary.total_shipping_paid, "red"),
        ("  – Other Expenses", summary.total_expenses, "red"),
        ("Net Profit (Sch. C L.31)", summary.net_profit, "bold green"),
        ("Sales Tax Collected", summary.total_sales_tax_collected, "yellow"),
        ("Self-Employment Tax", summary.self_employment_tax, "red"),
        ("SE Tax Deduction (½)", summary.se_tax_deduction, "green"),
    ]
    for label, amount, color in rows:
        t2.add_row(label, _fmt(amount, color))
    console.print(t2)


def print_schedule_c(sc: dict) -> None:
    """Print Schedule C summary."""
    console.print()
    console.print(Panel("[bold cyan]Schedule C – Profit or Loss from Business[/bold cyan]", box=box.DOUBLE_EDGE))

    # Part I
    t = Table("Part I – Income", "Amount", box=box.SIMPLE_HEAVY)
    t.columns[0].style = "dim"
    t.columns[1].justify = "right"
    pi = sc["part_i"]
    t.add_row("Line 1 – Gross receipts", _fmt(pi["gross_receipts"]))
    t.add_row("Line 4 – Cost of goods sold", f"[red]({_fmt(pi['cogs'])})[/red]")
    t.add_row("[bold]Gross Profit[/bold]", _fmt(pi["gross_profit"], "bold cyan"))
    console.print(t)

    # Part II
    t2 = Table("Part II – Expenses", "Amount", box=box.SIMPLE_HEAVY)
    t2.columns[0].style = "dim"
    t2.columns[1].justify = "right"
    from .deductions import SCHEDULE_C_LINES
    pii = sc["part_ii"]
    for key, amount in pii.items():
        if amount == 0:
            continue
        line_info = SCHEDULE_C_LINES.get(key, ("", key.replace("_", " ").title()))
        label = f"{line_info[0]} – {line_info[1]}"
        t2.add_row(label, f"[red]({_fmt(amount)})[/red]")
    t2.add_row("[bold]Total Expenses[/bold]", f"[red]({_fmt(sc['totals']['total_expenses'])})[/red]")
    console.print(t2)

    # Net profit
    net = sc["totals"]["net_profit"]
    color = "bold green" if net >= 0 else "bold red"
    console.print(f"\n  [bold]Line 31 – Net Profit / (Loss):[/bold] [{color}]${net:,.2f}[/{color}]")

    # COGS detail
    piii = sc["part_iii"]
    if piii["purchases"] > 0 or piii["inventory_beginning"] > 0:
        t3 = Table("Part III – Cost of Goods Sold", "Amount", box=box.SIMPLE_HEAVY)
        t3.columns[0].style = "dim"
        t3.columns[1].justify = "right"
        t3.add_row("Line 35 – Beginning inventory", _fmt(piii["inventory_beginning"]))
        t3.add_row("Line 36 – Purchases", _fmt(piii["purchases"]))
        t3.add_row("Line 38 – Materials & supplies", _fmt(piii["materials"]))
        t3.add_row("Line 41 – Ending inventory", f"[red]({_fmt(piii['inventory_ending'])})[/red]")
        t3.add_row("[bold]COGS[/bold]", _fmt(piii["cogs"], "bold cyan"))
        console.print(t3)


def print_estimated_tax(est: dict) -> None:
    """Print estimated tax breakdown."""
    console.print()
    console.print(Panel("[bold cyan]1040-ES – Federal Estimated Tax[/bold cyan]", box=box.DOUBLE_EDGE))
    console.print("[dim]Florida has no state income tax — no state estimated payments needed.[/dim]\n")

    t = Table("Item", "Amount", box=box.SIMPLE_HEAVY)
    t.columns[0].style = "dim"
    t.columns[1].justify = "right"
    rows = [
        ("Net Profit (Schedule C)", "net_profit"),
        ("Self-Employment Tax (15.3%)", "self_employment_tax"),
        ("SE Tax Deduction (½)", "se_deduction"),
        ("Adjusted Gross Income", "adjusted_gross_income"),
        ("QBI Deduction (20%, Sec. 199A)", "qbi_deduction"),
        ("Standard Deduction", "standard_deduction"),
        ("Taxable Income", "taxable_income"),
        ("Federal Income Tax", "income_tax"),
        ("Total Federal Tax", "total_tax"),
        ("Effective Rate on Net Profit", "effective_rate"),
    ]
    for label, key in rows:
        val = est.get(key, Decimal("0"))
        if key == "effective_rate":
            t.add_row(label, f"{val}%")
        else:
            t.add_row(label, _fmt(val))
    console.print(t)

    console.print()
    console.print("[bold]Quarterly Payment Schedule:[/bold]")
    qp = est["quarterly_payment"]
    for q, due in [("Q1", est["q1_due"]), ("Q2", est["q2_due"]),
                    ("Q3", est["q3_due"]), ("Q4", est["q4_due"])]:
        console.print(f"  {q} – Due [cyan]{due}[/cyan]: [green]${qp:,.2f}[/green]")

    if est.get("safe_harbor_quarterly"):
        shq = est["safe_harbor_quarterly"]
        console.print(f"\n  [yellow]Safe Harbor Option:[/yellow] ${shq:,.2f}/quarter (based on prior year tax)")

    console.print(f"\n  [bold]{est['recommendation']}[/bold]")


def print_nexus_report(nexus: dict) -> None:
    """Print multi-state nexus analysis."""
    console.print()
    console.print(Panel("[bold cyan]Sales Tax Nexus Analysis[/bold cyan]", box=box.DOUBLE_EDGE))

    nexus_states = [(s, d) for s, d in nexus.items() if d["has_nexus"]]
    watching_states = [(s, d) for s, d in nexus.items() if not d["has_nexus"] and not d.get("no_sales_tax")]

    if nexus_states:
        t = Table("State", "Net Sales", "Txns", "Self-Remit Sales", "Status", box=box.SIMPLE_HEAVY)
        t.columns[1].justify = "right"
        t.columns[2].justify = "right"
        t.columns[3].justify = "right"
        for state, data in sorted(nexus_states, key=lambda x: x[1]["total_sales"], reverse=True):
            status = "[bold green]Home State[/bold green]" if data["is_home_state"] else "[bold red]NEXUS[/bold red]"
            t.add_row(
                state,
                f"${data['total_sales']:,.2f}",
                str(data["txn_count"]),
                f"${data['self_remit_sales']:,.2f}",
                status,
            )
        console.print("\n[bold]States Where You Have Nexus:[/bold]")
        console.print(t)

    if watching_states:
        t2 = Table("State", "Net Sales", "Threshold", "% of Threshold", box=box.SIMPLE_HEAVY)
        t2.columns[1].justify = "right"
        t2.columns[2].justify = "right"
        t2.columns[3].justify = "right"
        for state, data in sorted(watching_states, key=lambda x: x[1]["total_sales"], reverse=True)[:10]:
            threshold = data["threshold_sales"]
            pct = int(data["total_sales"] / threshold * 100) if threshold else 0
            t2.add_row(
                state,
                f"${data['total_sales']:,.2f}",
                f"${threshold:,}",
                f"{pct}%",
            )
        console.print("\n[bold]States to Watch (top 10 by sales):[/bold]")
        console.print(t2)


def print_florida_sales_tax(monthly: dict) -> None:
    """Print Florida DR-15 sales tax due by month."""
    console.print()
    console.print(Panel("[bold cyan]Florida Sales Tax (DR-15) — Your Remittance[/bold cyan]", box=box.DOUBLE_EDGE))
    console.print("[dim]Note: Marketplace facilitator sales (Etsy, TikTok, etc.) excluded — they remit for you.[/dim]\n")

    if not monthly:
        console.print("[green]  No Florida sales tax obligations detected from direct sales.[/green]")
        return

    t = Table("Month", "Tax Due (7%)", box=box.SIMPLE_HEAVY)
    t.columns[1].justify = "right"
    total = Decimal("0")
    for month, amount in sorted(monthly.items()):
        t.add_row(month, f"${amount:,.2f}")
        total += amount
    t.add_section()
    t.add_row("[bold]Annual Total[/bold]", f"[bold green]${total:,.2f}[/bold green]")
    console.print(t)
    console.print("\n  [yellow]File monthly via Florida DR-15: https://floridarevenue.com/taxes/eservices[/yellow]")


def print_checklist(tax_year: int) -> None:
    """Print a tax preparation checklist for a multi-platform dog brand."""
    console.print()
    console.print(Panel(
        f"[bold cyan]Tax Prep Checklist — {tax_year} Filing[/bold cyan]",
        box=box.DOUBLE_EDGE,
    ))
    items = [
        ("INCOME DOCUMENTS", [
            "Download annual statements / CSV from Etsy, Shopify, Faire, TikTok, Instagram",
            "Collect all 1099-K forms (expect one from each platform that paid you ≥ $600)",
            "Export Square / POS report for in-person sales",
            "Reconcile 1099-K totals against your own records (they may differ — use yours)",
        ]),
        ("EXPENSE RECORDS", [
            "Inventory purchase receipts / invoices (COGS)",
            "Packaging / shipping supplies receipts",
            "Postage / shipping label costs (Pirateship, USPS, UPS)",
            "Platform subscription fees (Shopify, Klaviyo, etc.)",
            "Advertising spend (Meta Ads, TikTok Ads, Etsy Ads) — download year summaries",
            "Professional photos / content creation costs",
            "Business insurance premiums",
            "Home office measurements (sqft) if claiming deduction",
            "Mileage log (post office runs, market events, supplier pickups)",
            "Market / trade show booth fees",
            "Software subscriptions",
            "Bank & payment processing fees",
        ]),
        ("INVENTORY", [
            "Physical inventory count as of December 31",
            "Cost value of beginning and ending inventory",
        ]),
        ("FLORIDA SALES TAX", [
            "Confirm Shopify is collecting FL sales tax on direct sales",
            "Confirm Square is collecting FL sales tax on in-person sales",
            "File DR-15 for all months with self-remit FL sales tax due",
            "Confirm marketplace platforms remitted on your behalf (check their tax reports)",
        ]),
        ("FEDERAL FILING", [
            "File Schedule C (Profit or Loss from Business) with your 1040",
            "File Schedule SE (Self-Employment Tax)",
            "Check if you qualify for QBI deduction (Section 199A, Form 8995)",
            "Check if you made 4 quarterly estimated tax payments (Forms 1040-ES)",
            "Consider SEP-IRA or Solo 401(k) contribution to reduce taxable income",
        ]),
        ("BUSINESS STRUCTURE", [
            "If sole proprietor: use your SSN; file Schedule C",
            "If single-member LLC: same as above (disregarded entity)",
            "If S-Corp: file Form 1120-S + pay yourself reasonable salary (W-2)",
            "Consider S-Corp election if net profit > ~$50,000 (saves SE tax)",
        ]),
    ]
    for section, tasks in items:
        console.print(f"\n[bold yellow]{section}[/bold yellow]")
        for task in tasks:
            console.print(f"  [dim]□[/dim]  {task}")
