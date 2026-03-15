"""Core tests for parctax."""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from datetime import date
from decimal import Decimal

import pytest

from parctax.models import Platform, Transaction, TaxSummary
from parctax.aggregator import aggregate, quarterly_breakdown
from parctax.estimated_tax import calculate_estimated_taxes
from parctax.sales_tax import analyze_nexus, florida_sales_tax_due, FL_TOTAL_RATE


def make_txn(
    platform=Platform.ETSY,
    txn_date=date(2024, 3, 15),
    gross=Decimal("100.00"),
    fees=Decimal("7.00"),
    refunds=Decimal("0"),
    shipping_collected=Decimal("5.00"),
    shipping_paid=Decimal("3.00"),
    tax=Decimal("7.00"),
    state="FL",
) -> Transaction:
    return Transaction(
        platform=platform,
        transaction_id="T001",
        date=txn_date,
        gross_sales=gross,
        fees=fees,
        refunds=refunds,
        shipping_collected=shipping_collected,
        shipping_paid=shipping_paid,
        tax_collected=tax,
        buyer_state=state,
    )


# ── Transaction model ────────────────────────────────────────────────────────

class TestTransactionModel:
    def test_net_sales(self):
        t = make_txn(gross=Decimal("100"), refunds=Decimal("10"))
        assert t.net_sales == Decimal("90")

    def test_net_revenue(self):
        t = make_txn(gross=Decimal("100"), fees=Decimal("7"), refunds=Decimal("0"))
        assert t.net_revenue == Decimal("93")

    def test_net_shipping(self):
        t = make_txn(shipping_collected=Decimal("5"), shipping_paid=Decimal("3"))
        assert t.net_shipping == Decimal("2")


# ── Aggregator ───────────────────────────────────────────────────────────────

class TestAggregator:
    def test_aggregate_basic(self):
        txns = [
            make_txn(gross=Decimal("100"), fees=Decimal("7"), shipping_collected=Decimal("5"), shipping_paid=Decimal("3"), tax=Decimal("7")),
            make_txn(gross=Decimal("200"), fees=Decimal("14"), shipping_collected=Decimal("8"), shipping_paid=Decimal("5"), tax=Decimal("14")),
        ]
        s = aggregate(txns, 2024)
        assert s.total_gross_sales == Decimal("300")
        assert s.total_platform_fees == Decimal("21")
        assert s.total_shipping_collected == Decimal("13")
        assert s.net_sales == Decimal("300")

    def test_aggregate_excludes_wrong_year(self):
        txns = [
            make_txn(txn_date=date(2023, 6, 1), gross=Decimal("100")),
            make_txn(txn_date=date(2024, 6, 1), gross=Decimal("200")),
        ]
        s = aggregate(txns, 2024)
        assert s.total_gross_sales == Decimal("200")

    def test_aggregate_net_profit(self):
        txns = [make_txn(
            gross=Decimal("1000"),
            fees=Decimal("70"),
            refunds=Decimal("0"),
            shipping_collected=Decimal("50"),
            shipping_paid=Decimal("30"),
            tax=Decimal("70"),
        )]
        s = aggregate(txns, 2024)
        # gross_income = net_sales + shipping_collected = 1000 + 50 = 1050
        # total_deductions = fees + shipping_paid = 70 + 30 = 100
        # net_profit = 1050 - 100 = 950
        assert s.gross_income == Decimal("1050")
        assert s.net_profit == Decimal("950")

    def test_quarterly_breakdown(self):
        txns = [
            make_txn(txn_date=date(2024, 1, 15), gross=Decimal("100")),
            make_txn(txn_date=date(2024, 4, 15), gross=Decimal("200")),
            make_txn(txn_date=date(2024, 7, 15), gross=Decimal("300")),
            make_txn(txn_date=date(2024, 10, 15), gross=Decimal("400")),
        ]
        q = quarterly_breakdown(txns, 2024)
        assert q["Q1 (Jan–Mar)"] == Decimal("100")
        assert q["Q2 (Apr–May)"] == Decimal("200")
        assert q["Q3 (Jun–Aug)"] == Decimal("300")
        assert q["Q4 (Sep–Dec)"] == Decimal("400")

    def test_sales_by_platform(self):
        txns = [
            make_txn(platform=Platform.ETSY, gross=Decimal("100")),
            make_txn(platform=Platform.SHOPIFY, gross=Decimal("200")),
            make_txn(platform=Platform.ETSY, gross=Decimal("150")),
        ]
        s = aggregate(txns, 2024)
        assert s.sales_by_platform[Platform.ETSY.value] == Decimal("250")
        assert s.sales_by_platform[Platform.SHOPIFY.value] == Decimal("200")


# ── Estimated Tax ────────────────────────────────────────────────────────────

class TestEstimatedTax:
    def test_zero_profit(self):
        est = calculate_estimated_taxes(net_profit=Decimal("0"))
        assert est["total_tax"] == Decimal("0")
        assert est["quarterly_payment"] == Decimal("0")

    def test_se_tax_calculation(self):
        # SE tax = 15.3% * 92.35% of profit
        profit = Decimal("50000")
        est = calculate_estimated_taxes(net_profit=profit)
        expected_se = (profit * Decimal("0.9235") * Decimal("0.153")).quantize(Decimal("0.01"))
        assert est["self_employment_tax"] == expected_se

    def test_qbi_deduction_applied(self):
        est = calculate_estimated_taxes(net_profit=Decimal("100000"))
        assert est["qbi_deduction"] > 0

    def test_quarterly_is_quarter_of_total(self):
        est = calculate_estimated_taxes(net_profit=Decimal("60000"))
        assert est["quarterly_payment"] == (est["total_tax"] / 4).quantize(Decimal("0.01"))

    def test_safe_harbor(self):
        est = calculate_estimated_taxes(
            net_profit=Decimal("60000"),
            prior_year_tax=Decimal("8000"),
        )
        assert est["safe_harbor_quarterly"] == Decimal("2000.00")

    def test_married_uses_higher_standard_deduction(self):
        est_single = calculate_estimated_taxes(Decimal("80000"), filing_status="single")
        est_married = calculate_estimated_taxes(Decimal("80000"), filing_status="married")
        assert est_married["standard_deduction"] > est_single["standard_deduction"]
        assert est_married["taxable_income"] < est_single["taxable_income"]


# ── Sales Tax / Nexus ────────────────────────────────────────────────────────

class TestSalesTax:
    def test_fl_always_has_nexus(self):
        txns = [make_txn(platform=Platform.IN_PERSON, state="FL", gross=Decimal("100"))]
        nexus = analyze_nexus(txns, 2024, home_state="FL")
        assert nexus["FL"]["has_nexus"] is True
        assert nexus["FL"]["is_home_state"] is True

    def test_threshold_not_met(self):
        txns = [make_txn(platform=Platform.SHOPIFY, state="CA", gross=Decimal("10000"))]
        nexus = analyze_nexus(txns, 2024, home_state="FL")
        # CA threshold is $500k; $10k should not trigger
        assert nexus["CA"]["has_nexus"] is False

    def test_nexus_triggered_by_sales(self):
        txns = [make_txn(platform=Platform.SHOPIFY, state="GA", gross=Decimal("150000"))]
        nexus = analyze_nexus(txns, 2024, home_state="FL")
        # GA threshold is $100k
        assert nexus["GA"]["has_nexus"] is True

    def test_fl_sales_tax_on_direct_shopify(self):
        txns = [make_txn(platform=Platform.SHOPIFY, state="FL", gross=Decimal("1000"))]
        monthly = florida_sales_tax_due(txns, 2024)
        # Should have tax due: $1000 * 7% = $70
        total = sum(monthly.values())
        assert total == Decimal("70.00")

    def test_fl_sales_tax_not_on_etsy(self):
        # Etsy is a marketplace facilitator; they remit, so we owe $0
        txns = [make_txn(platform=Platform.ETSY, state="FL", gross=Decimal("1000"))]
        monthly = florida_sales_tax_due(txns, 2024)
        assert sum(monthly.values()) == Decimal("0")

    def test_fl_sales_tax_on_in_person(self):
        txns = [make_txn(platform=Platform.IN_PERSON, state="FL", gross=Decimal("500"))]
        monthly = florida_sales_tax_due(txns, 2024)
        total = sum(monthly.values())
        assert total == Decimal("35.00")  # 500 * 0.07


# ── Importers (smoke tests with sample data) ─────────────────────────────────

class TestImporters:
    SAMPLE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "sample_data")

    def test_import_etsy(self):
        from parctax.importers import import_etsy
        path = os.path.join(self.SAMPLE_DIR, "etsy_sample.csv")
        txns = import_etsy(path)
        assert len(txns) > 0
        for t in txns:
            assert t.platform == Platform.ETSY
            assert t.date is not None
            assert t.gross_sales >= 0

    def test_import_shopify(self):
        from parctax.importers import import_shopify
        path = os.path.join(self.SAMPLE_DIR, "shopify_sample.csv")
        txns = import_shopify(path)
        assert len(txns) > 0

    def test_import_faire(self):
        from parctax.importers import import_faire
        path = os.path.join(self.SAMPLE_DIR, "faire_sample.csv")
        txns = import_faire(path)
        assert len(txns) > 0
        assert all(t.platform == Platform.FAIRE for t in txns)

    def test_import_inperson(self):
        from parctax.importers import import_in_person
        path = os.path.join(self.SAMPLE_DIR, "inperson_sample.csv")
        txns = import_in_person(path)
        assert len(txns) > 0
        assert all(t.buyer_state == "FL" for t in txns)

    def test_import_wrong_year_excluded(self):
        from parctax.importers import import_etsy
        path = os.path.join(self.SAMPLE_DIR, "etsy_sample.csv")
        txns = import_etsy(path)
        s = aggregate(txns, 2025)  # All sample data is 2024
        assert s.total_gross_sales == Decimal("0")
