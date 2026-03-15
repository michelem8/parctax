# parctax

Tax filing tool for a Miami-based dog accessories brand selling on **Etsy, Shopify, Faire, TikTok Shop, Instagram/Meta Commerce**, and **in-person** markets.

---

## What It Does

| Feature | Details |
|---|---|
| **Multi-platform import** | Parses CSVs from all 6 sales channels into one unified view |
| **Income aggregation** | Gross sales, refunds, platform fees, net revenue by channel |
| **Schedule C builder** | Maps all income & expenses to the correct IRS Schedule C lines |
| **COGS tracking** | Beginning/ending inventory + purchases + materials |
| **Florida sales tax** | Calculates DR-15 obligations for your direct (non-facilitator) FL sales |
| **Nexus analyzer** | Flags states where you may owe sales tax (post-Wayfair thresholds) |
| **Estimated taxes** | 1040-ES quarterly payment calculator with SE tax + QBI deduction |
| **1099-K tracker** | Predicts which platforms will issue you a 1099-K |
| **Tax checklist** | Complete prep checklist tailored to your business type |

---

## Quick Start

```bash
# Install
pip install -e .

# Generate CSV templates for each platform
parctax template --platform etsy --output etsy.csv
parctax template --platform shopify --output shopify.csv
parctax template --platform in_person --output inperson.csv
parctax expenses-template --output expenses.csv

# Fill in your data, then run a full summary
parctax summary --year 2024 \
  --etsy etsy.csv \
  --shopify shopify.csv \
  --faire faire.csv \
  --tiktok tiktok.csv \
  --instagram instagram.csv \
  --inperson inperson.csv \
  --expenses expenses.csv \
  --inv-begin 3500 \
  --inv-end 2100 \
  --home-office-sqft 150 \
  --home-sqft 900 \
  --home-rent 18000 \
  --filing-status single

# Quick estimated tax estimate (no CSVs needed)
parctax estimated --profit 52000

# Just the checklist
parctax checklist --year 2024

# See all deductible categories
parctax categories
```

---

## Getting Your CSV Exports

### Etsy
1. Go to **Shop Manager → Finances → Payment Account**
2. Click **Download CSV** (select full year)

### Shopify
1. Go to **Analytics → Reports → Finances Summary**
   — or — **Orders → Export** (all orders for the year)
2. Download as CSV

### Faire
1. Go to **Payments → Transaction History**
2. Click **Download CSV**

### TikTok Shop
1. Go to **Seller Center → Orders → All Orders**
2. Use **Export** → select year range

### Instagram / Meta Commerce
1. Go to **Commerce Manager → Payouts**
2. Click **Export transactions**

### In-Person (Square)
1. Go to **Reports → Sales Summary**
2. Click **Export**
   — or — use the `in_person` template for manual entry

---

## Florida Tax Obligations

### Your Home State: Miami-Dade
- **State rate:** 6%
- **Miami-Dade surtax:** 1%
- **Your total rate:** **7%**
- **File:** Florida DR-15 (monthly or quarterly)
- **Portal:** https://floridarevenue.com/taxes/eservices

### What YOU must remit vs. what platforms remit for you

| Platform | Who remits FL sales tax? |
|---|---|
| Etsy | **Etsy** (marketplace facilitator) — you owe nothing extra |
| TikTok Shop | **TikTok** (marketplace facilitator) |
| Instagram/Meta | **Meta** (marketplace facilitator) |
| Faire | **Faire** (marketplace facilitator) |
| Shopify (direct store) | **YOU** must collect & remit |
| In-person / Square | **YOU** (Square can be configured to collect it) |

### No State Income Tax
Florida has **no personal income tax**. You only owe **federal** income tax and self-employment tax.

---

## Federal Tax: Schedule C Overview

As a sole proprietor or single-member LLC, you file **Schedule C** with your 1040.

```
Line 1   Gross receipts (net sales + shipping collected)
Line 4   Cost of goods sold (inventory)
──────────────────────────────────────────────────────
         Gross Profit

Line 8   Advertising (Meta Ads, Etsy Ads, TikTok Ads)
Line 10  Commissions & fees (platform fees: Etsy, Shopify, Faire, etc.)
Line 18  Office expense (software subscriptions)
Line 22  Supplies (packaging, shipping supplies)
Line 24b Meals (50% of qualifying business meals)
Line 27a Other (shipping postage, market booth fees, etc.)
Line 30  Home office deduction
──────────────────────────────────────────────────────
Line 31  Net Profit (or Loss)  ← this is your taxable income
```

---

## Self-Employment Tax

As a self-employed person you pay **both sides** of Social Security/Medicare:

| | Rate |
|---|---|
| SE Tax | **15.3%** on 92.35% of net profit |
| Deduction | Half of SE tax deducted on Schedule 1 |
| QBI Deduction | Up to **20% of net profit** (Section 199A, Form 8995) |

### Estimated Tax Due Dates (2025)
| Quarter | Period | Due Date |
|---|---|---|
| Q1 | Jan 1 – Mar 31 | **April 15, 2025** |
| Q2 | Apr 1 – May 31 | **June 16, 2025** |
| Q3 | Jun 1 – Aug 31 | **September 15, 2025** |
| Q4 | Sep 1 – Dec 31 | **January 15, 2026** |

Pay via IRS Direct Pay: https://www.irs.gov/payments/direct-pay

---

## Top Deductions for a Dog Accessories Brand

| Deduction | Notes |
|---|---|
| **Inventory / COGS** | Wholesale product costs, manufacturing |
| **Packaging** | Tissue paper, mailers, boxes, labels, stickers |
| **Platform fees** | Etsy fees, Shopify plan, Faire commission |
| **Shipping postage** | Every label you buy (Pirateship, USPS, UPS) |
| **Advertising** | Meta Ads, TikTok Ads, Etsy Ads, influencer fees |
| **Product photography** | Props, editing software, photographer |
| **Home office** | $5/sq ft (simplified) up to 300 sq ft = **$1,500/yr** |
| **Mileage** | 67¢/mile (2024) to post office, markets, suppliers |
| **Market booth fees** | Wynwood, Midtown, Art Basel pop-ups, dog events |
| **Software** | Shopify, Klaviyo, QuickBooks, Canva |
| **Professional services** | CPA, trademark attorney |
| **Health insurance** | 100% deductible if self-employed (Schedule 1) |
| **SEP-IRA / Solo 401k** | Contribute up to 25% of net profit to reduce taxable income |

---

## Business Structure Considerations

| Structure | When to use | Key tax note |
|---|---|---|
| **Sole Proprietor** | Just starting out | Schedule C + SE tax |
| **Single-member LLC** | Asset protection | Same taxes as sole prop (disregarded entity) |
| **S-Corp election** | Net profit > ~$50k | Pay yourself a salary, save on SE tax above salary |

**Tip:** At ~$50,000+ net profit, talk to a CPA about S-Corp election. You can save thousands annually in SE tax by paying yourself a "reasonable salary" and taking the rest as distributions (not subject to SE tax).

---

## Multi-State Nexus Quick Reference

Most states trigger nexus at **$100,000 in sales OR 200 transactions** per year.
Exceptions: CA, TX, NY ($500k), MS, AL ($250k).

**Important:** Marketplace facilitator sales (Etsy, TikTok, Faire, Instagram) count toward nexus thresholds in some states but the platforms remit the tax. Monitor your growth state by state.

Run `parctax summary` to see your nexus exposure automatically.

---

## Important Deadlines

| Date | Action |
|---|---|
| **Jan 15** | Q4 estimated tax payment due |
| **Jan 31** | Expect 1099-K forms from platforms |
| **April 15** | File 1040 (or extension) + Q1 estimated tax |
| **April 15** | Contribute to SEP-IRA for prior year |
| **June 16** | Q2 estimated tax payment |
| **Sep 15** | Q3 estimated tax payment |
| **Monthly/Quarterly** | Florida DR-15 sales tax return |

---

## Disclaimer

This tool is for educational and organizational purposes. Tax laws change annually.
Consult a licensed CPA or tax professional for advice specific to your situation.
The author recommends working with a CPA experienced in e-commerce businesses.
