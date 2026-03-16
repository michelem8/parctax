"""
parctax — Streamlit web app
Miami dog accessories brand tax filing tool
"""

import io
import tempfile
from decimal import Decimal
from pathlib import Path

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from parctax.aggregator import aggregate, quarterly_breakdown
from parctax.deductions import EXPENSE_CATEGORIES, build_schedule_c
from parctax.estimated_tax import calculate_estimated_taxes, check_1099k_expectations
from parctax.importers import Platform, load_transactions
from parctax.models import Expense
from parctax.sales_tax import (
    FL_TOTAL_RATE,
    analyze_nexus,
    florida_sales_tax_due,
    get_nexus_warnings,
)

# ── Page config ───────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="parctax — Dog Brand Tax Filing",
    page_icon="🐾",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Custom CSS ────────────────────────────────────────────────────────────────

st.markdown("""
<style>
  .metric-card {
    background: #1e1e2e;
    border: 1px solid #313244;
    border-radius: 12px;
    padding: 1.2rem 1.5rem;
    margin-bottom: 0.5rem;
  }
  .metric-label { color: #a6adc8; font-size: 0.8rem; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 0.2rem; }
  .metric-value { color: #cdd6f4; font-size: 1.8rem; font-weight: 700; }
  .metric-value.green { color: #a6e3a1; }
  .metric-value.red { color: #f38ba8; }
  .metric-value.yellow { color: #f9e2af; }
  .metric-value.blue { color: #89b4fa; }
  .platform-badge {
    display: inline-block;
    padding: 0.2rem 0.6rem;
    border-radius: 999px;
    font-size: 0.75rem;
    font-weight: 600;
    margin-right: 0.3rem;
  }
  .section-header {
    font-size: 1.1rem;
    font-weight: 700;
    color: #cdd6f4;
    margin: 1.5rem 0 0.75rem;
    padding-bottom: 0.4rem;
    border-bottom: 1px solid #313244;
  }
  .warning-box {
    background: #2a1f0a;
    border-left: 4px solid #f9e2af;
    border-radius: 6px;
    padding: 0.8rem 1rem;
    margin: 0.5rem 0;
    color: #f9e2af;
    font-size: 0.88rem;
  }
  .info-box {
    background: #0a1a2a;
    border-left: 4px solid #89b4fa;
    border-radius: 6px;
    padding: 0.8rem 1rem;
    margin: 0.5rem 0;
    color: #89b4fa;
    font-size: 0.88rem;
  }
  .success-box {
    background: #0a1a10;
    border-left: 4px solid #a6e3a1;
    border-radius: 6px;
    padding: 0.8rem 1rem;
    margin: 0.5rem 0;
    color: #a6e3a1;
    font-size: 0.88rem;
  }
  div[data-testid="stTabs"] button { font-weight: 600; }
  div[data-testid="metric-container"] { background: #1e1e2e; border: 1px solid #313244; border-radius: 10px; padding: 1rem; }
</style>
""", unsafe_allow_html=True)

PLATFORM_COLORS = {
    "Etsy": "#F16521",
    "Shopify": "#96BF48",
    "Faire": "#4A3728",
    "TikTok": "#FF0050",
    "Instagram": "#C13584",
    "In-Person": "#7B68EE",
}

# ── Helpers ───────────────────────────────────────────────────────────────────

def _save_upload(uploaded_file) -> str:
    """Save a Streamlit uploaded file to a temp path and return it."""
    suffix = Path(uploaded_file.name).suffix
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as f:
        f.write(uploaded_file.getbuffer())
        return f.name


def _load_expenses_from_upload(uploaded_file) -> list:
    import csv
    from datetime import datetime
    expenses = []
    text = uploaded_file.getvalue().decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text))
    for row in reader:
        try:
            raw = row.get("Date", "").strip()
            try:
                exp_date = datetime.strptime(raw, "%Y-%m-%d").date()
            except ValueError:
                exp_date = datetime.strptime(raw, "%m/%d/%Y").date()
            amount_str = row.get("Amount", "0").replace("$", "").replace(",", "").strip()
            amount = Decimal(amount_str)
        except Exception:
            continue
        expenses.append(Expense(
            date=exp_date,
            category=row.get("Category", "Other").strip(),
            description=row.get("Description", "").strip(),
            amount=amount,
            vendor=row.get("Vendor", "").strip(),
            schedule_c_line=row.get("Schedule C Line", "other").strip(),
            notes=row.get("Notes", "").strip(),
        ))
    return expenses


def metric(label, value, color="", prefix="$", suffix=""):
    color_class = f" {color}" if color else ""
    val_str = f"{prefix}{value:,.2f}{suffix}" if isinstance(value, Decimal) else f"{value}{suffix}"
    st.markdown(f"""
    <div class="metric-card">
      <div class="metric-label">{label}</div>
      <div class="metric-value{color_class}">{val_str}</div>
    </div>""", unsafe_allow_html=True)


# ── Sidebar ───────────────────────────────────────────────────────────────────

with st.sidebar:
    st.image("https://em-content.zobj.net/source/twitter/376/paw-prints_1f43e.png", width=48)
    st.title("parctax")
    st.caption("Tax filing for your dog brand")
    st.divider()

    tax_year = st.selectbox("Tax Year", [2024, 2023, 2022], index=0)

    st.markdown("#### Upload Sales CSVs")
    st.caption("Leave blank to use sample data")

    etsy_file    = st.file_uploader("Etsy Payment CSV",       type="csv", key="etsy")
    shopify_file = st.file_uploader("Shopify Orders CSV",     type="csv", key="shopify")
    faire_file   = st.file_uploader("Faire Payments CSV",     type="csv", key="faire")
    tiktok_file  = st.file_uploader("TikTok Shop Orders CSV", type="csv", key="tiktok")
    ig_file      = st.file_uploader("Instagram Payouts CSV",  type="csv", key="instagram")
    ip_file      = st.file_uploader("In-Person Sales CSV",    type="csv", key="inperson")
    exp_file     = st.file_uploader("Expenses CSV",           type="csv", key="expenses")

    st.divider()
    st.markdown("#### Business Details")

    filing_status = st.radio("Filing Status", ["Single", "Married"], horizontal=True)
    inv_begin     = st.number_input("Beginning Inventory ($)", min_value=0.0, value=3500.0, step=100.0)
    inv_end       = st.number_input("Ending Inventory ($)",   min_value=0.0, value=2100.0, step=100.0)
    prior_year_tax = st.number_input("Prior Year Federal Tax ($)", min_value=0.0, value=0.0, step=100.0,
                                      help="Used for safe harbor quarterly estimate")
    home_office_sqft = st.number_input("Home Office (sq ft)", min_value=0, value=150, step=10,
                                        help="Max 300 sq ft for simplified method ($5/sq ft)")
    home_sqft = st.number_input("Total Home (sq ft)", min_value=0, value=900, step=50)

    st.divider()
    use_sample = st.checkbox("Use sample data", value=True,
                              help="Load built-in sample CSVs if no files uploaded")

    run = st.button("Calculate Taxes 🐾", type="primary", use_container_width=True)

# ── Main area ─────────────────────────────────────────────────────────────────

st.markdown("# 🐾 parctax")
st.markdown("**Tax filing for your Miami dog accessories brand** — Etsy · Shopify · Faire · TikTok · Instagram · In-Person")
st.divider()

if not run:
    # Landing / instructions
    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown("### 📂 Step 1: Upload CSVs")
        st.markdown("""
Upload your annual sales exports from each platform using the sidebar.
Or check **Use sample data** to see a demo right away.
        """)
    with col2:
        st.markdown("### ⚙️ Step 2: Set Details")
        st.markdown("""
Enter your filing status, inventory values, and home office details
in the sidebar to get accurate Schedule C numbers.
        """)
    with col3:
        st.markdown("### 🧾 Step 3: Calculate")
        st.markdown("""
Hit **Calculate Taxes** to see your full Schedule C, estimated
quarterly payments, Florida sales tax due, and nexus analysis.
        """)

    st.divider()
    st.markdown("### Supported Platforms")
    cols = st.columns(6)
    platforms = [("🛍️", "Etsy"), ("🟢", "Shopify"), ("🏪", "Faire"),
                 ("🎵", "TikTok"), ("📸", "Instagram"), ("🤝", "In-Person")]
    for col, (icon, name) in zip(cols, platforms):
        with col:
            st.markdown(f"**{icon} {name}**")
    st.stop()

# ── Load data ─────────────────────────────────────────────────────────────────

SAMPLE_DIR = Path(__file__).parent / "sample_data"

transactions = []
loaded_platforms = []
expenses = []

with st.spinner("Loading your data..."):
    platform_map = [
        (Platform.ETSY,      etsy_file,    "etsy_sample.csv"),
        (Platform.SHOPIFY,   shopify_file, "shopify_sample.csv"),
        (Platform.FAIRE,     faire_file,   "faire_sample.csv"),
        (Platform.TIKTOK,    tiktok_file,  None),
        (Platform.INSTAGRAM, ig_file,      None),
        (Platform.IN_PERSON, ip_file,      "inperson_sample.csv"),
    ]

    load_status = []
    for platform, upload, sample_name in platform_map:
        filepath = None
        source = None
        if upload:
            filepath = _save_upload(upload)
            source = "uploaded"
        elif use_sample and sample_name and (SAMPLE_DIR / sample_name).exists():
            filepath = str(SAMPLE_DIR / sample_name)
            source = "sample"

        if filepath:
            try:
                txns = load_transactions(platform, filepath)
                transactions.extend(txns)
                loaded_platforms.append(platform.value)
                load_status.append((platform.value, len(txns), source, True))
            except Exception as e:
                load_status.append((platform.value, 0, source, False))

    if exp_file:
        expenses = _load_expenses_from_upload(exp_file)
    elif use_sample and (SAMPLE_DIR / "expenses_sample.csv").exists():
        expenses = _load_expenses_from_upload(
            type("F", (), {
                "getvalue": lambda self: (SAMPLE_DIR / "expenses_sample.csv").read_bytes(),
            })()
        )

# Status row
status_cols = st.columns(len(load_status) if load_status else 1)
for col, (name, count, source, ok) in zip(status_cols, load_status):
    with col:
        icon = "✅" if ok else "❌"
        label = f"{source}" if source else "—"
        st.metric(f"{icon} {name}", f"{count} txns", label)

if not transactions:
    st.error("No transactions loaded. Upload CSV files or enable sample data.")
    st.stop()

st.divider()

# ── Compute ───────────────────────────────────────────────────────────────────

summary = aggregate(transactions, tax_year, expenses)

sc = build_schedule_c(
    summary, expenses,
    inventory_beginning=Decimal(str(inv_begin)),
    inventory_ending=Decimal(str(inv_end)),
    home_office_sqft=home_office_sqft,
    total_home_sqft=home_sqft,
)

net_profit = sc["totals"]["net_profit"]

est = calculate_estimated_taxes(
    net_profit=net_profit,
    filing_status=filing_status.lower(),
    prior_year_tax=Decimal(str(prior_year_tax)) if prior_year_tax > 0 else None,
)

nexus = analyze_nexus(transactions, tax_year)
fl_monthly = florida_sales_tax_due(transactions, tax_year)
quarters = quarterly_breakdown(transactions, tax_year)
k_list = check_1099k_expectations(summary.sales_by_platform, tax_year)

# ── Tabs ──────────────────────────────────────────────────────────────────────

tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "📊 Overview",
    "🧾 Schedule C",
    "📅 Estimated Tax",
    "🏖️ Florida Sales Tax",
    "🗺️ Nexus",
    "✅ Checklist",
])

# ────────────────────────────────────────────────────────────────────────────
# TAB 1 — OVERVIEW
# ────────────────────────────────────────────────────────────────────────────
with tab1:
    st.markdown("### Key Metrics")

    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        st.metric("Gross Sales", f"${summary.total_gross_sales:,.2f}")
    with c2:
        st.metric("Net Sales", f"${summary.net_sales:,.2f}",
                  delta=f"-${summary.total_refunds:,.2f} refunds" if summary.total_refunds else None,
                  delta_color="inverse")
    with c3:
        st.metric("Net Profit", f"${net_profit:,.2f}",
                  delta="loss" if net_profit < 0 else "profit",
                  delta_color="inverse" if net_profit < 0 else "normal")
    with c4:
        st.metric("Platform Fees", f"${summary.total_platform_fees:,.2f}")
    with c5:
        st.metric("Sales Tax Collected", f"${summary.total_sales_tax_collected:,.2f}")

    st.divider()
    col_left, col_right = st.columns(2)

    # Sales by platform — donut chart
    with col_left:
        st.markdown("#### Sales by Platform")
        if summary.sales_by_platform:
            labels = list(summary.sales_by_platform.keys())
            values = [float(v) for v in summary.sales_by_platform.values()]
            colors = [PLATFORM_COLORS.get(l, "#cdd6f4") for l in labels]
            fig = go.Figure(go.Pie(
                labels=labels, values=values,
                hole=0.55,
                marker=dict(colors=colors, line=dict(color="#1e1e2e", width=2)),
                textfont=dict(color="#cdd6f4"),
            ))
            fig.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#cdd6f4"),
                legend=dict(font=dict(color="#cdd6f4")),
                margin=dict(t=10, b=10, l=10, r=10),
                height=300,
            )
            st.plotly_chart(fig, use_container_width=True)

    # Quarterly bar chart
    with col_right:
        st.markdown("#### Quarterly Sales")
        q_labels = list(quarters.keys())
        q_values = [float(v) for v in quarters.values()]
        fig2 = go.Figure(go.Bar(
            x=q_labels, y=q_values,
            marker_color=["#89b4fa", "#a6e3a1", "#f9e2af", "#cba6f7"],
            text=[f"${v:,.0f}" for v in q_values],
            textposition="outside",
            textfont=dict(color="#cdd6f4"),
        ))
        fig2.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#cdd6f4"),
            xaxis=dict(color="#a6adc8"),
            yaxis=dict(color="#a6adc8", gridcolor="#313244"),
            margin=dict(t=30, b=10, l=10, r=10),
            height=300,
        )
        st.plotly_chart(fig2, use_container_width=True)

    # 1099-K table
    st.markdown("#### 1099-K Expectations")
    for item in k_list:
        icon = "✅" if item["will_receive_1099k"] else "—"
        col_a, col_b, col_c = st.columns([1, 2, 4])
        col_a.write(icon)
        col_b.write(f"**{item['platform']}** — ${item['sales']:,.2f}")
        col_c.caption(item["note"])

# ────────────────────────────────────────────────────────────────────────────
# TAB 2 — SCHEDULE C
# ────────────────────────────────────────────────────────────────────────────
with tab2:
    st.markdown("### Schedule C — Profit or Loss from Business")
    st.caption("NAICS 459910 · Dog Accessories Retail · Sole Proprietor / Single-Member LLC")

    col_a, col_b = st.columns(2)

    # Part I: Income
    with col_a:
        st.markdown("#### Part I — Income")
        pi = sc["part_i"]
        rows_i = {
            "Line 1 – Gross Receipts": pi["gross_receipts"],
            "Line 4 – Cost of Goods Sold": -pi["cogs"],
            "Gross Profit": pi["gross_profit"],
        }
        for label, val in rows_i.items():
            cols = st.columns([3, 1])
            cols[0].write(f"{'**' + label + '**' if 'Profit' in label else label}")
            color = "green" if val >= 0 else "red"
            cols[1].markdown(f"<span style='color:{'#a6e3a1' if val >= 0 else '#f38ba8'};font-weight:600'>${abs(val):,.2f}</span>",
                             unsafe_allow_html=True)

        st.divider()
        st.markdown("#### Part III — COGS")
        piii = sc["part_iii"]
        cogs_rows = {
            "Beginning Inventory (L.35)": piii["inventory_beginning"],
            "+ Purchases (L.36)": piii["purchases"],
            "+ Materials & Supplies (L.38)": piii["materials"],
            "− Ending Inventory (L.41)": -piii["inventory_ending"],
            "= Cost of Goods Sold": piii["cogs"],
        }
        for label, val in cogs_rows.items():
            cols = st.columns([3, 1])
            is_total = "=" in label
            cols[0].write(f"{'**' + label + '**' if is_total else label}")
            cols[1].markdown(
                f"<span style='{'font-weight:700;' if is_total else ''}color:#cdd6f4'>${val:,.2f}</span>",
                unsafe_allow_html=True,
            )

    # Part II: Expenses + waterfall
    with col_b:
        st.markdown("#### Part II — Expenses")
        pii = sc["part_ii"]
        from parctax.deductions import SCHEDULE_C_LINES

        exp_labels, exp_values = [], []
        for key, amount in pii.items():
            if amount == 0:
                continue
            line_info = SCHEDULE_C_LINES.get(key, ("", key.replace("_", " ").title()))
            label = f"{line_info[0]} – {line_info[1]}"
            cols = st.columns([3, 1])
            cols[0].write(label)
            cols[1].markdown(f"<span style='color:#f38ba8'>(${amount:,.2f})</span>", unsafe_allow_html=True)
            exp_labels.append(line_info[1])
            exp_values.append(float(amount))

        st.divider()
        total_exp = sc["totals"]["total_expenses"]
        net = sc["totals"]["net_profit"]
        cols = st.columns([3, 1])
        cols[0].markdown("**Total Expenses**")
        cols[1].markdown(f"<span style='color:#f38ba8;font-weight:700'>(${total_exp:,.2f})</span>", unsafe_allow_html=True)
        cols = st.columns([3, 1])
        cols[0].markdown("### Line 31 — Net Profit / (Loss)")
        color = "#a6e3a1" if net >= 0 else "#f38ba8"
        cols[1].markdown(f"<span style='color:{color};font-size:1.2rem;font-weight:700'>${net:,.2f}</span>",
                         unsafe_allow_html=True)

    # Expense breakdown chart
    if exp_values:
        st.divider()
        st.markdown("#### Expense Breakdown")
        fig3 = px.bar(
            x=exp_values, y=exp_labels,
            orientation="h",
            labels={"x": "Amount ($)", "y": ""},
            color=exp_values,
            color_continuous_scale=["#89dceb", "#cba6f7"],
        )
        fig3.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#cdd6f4"),
            xaxis=dict(color="#a6adc8", gridcolor="#313244"),
            yaxis=dict(color="#a6adc8"),
            showlegend=False,
            coloraxis_showscale=False,
            margin=dict(t=10, b=10, l=10, r=10),
            height=max(200, len(exp_values) * 42),
        )
        st.plotly_chart(fig3, use_container_width=True)

    if net < 0:
        st.markdown("""
        <div class="info-box">
        💡 <b>Net loss this year?</b> A Schedule C loss offsets your other income (W-2, etc.),
        reducing your overall tax bill. Keep all receipts — losses are auditable.
        Growing businesses often show losses in early years; that's normal.
        </div>
        """, unsafe_allow_html=True)

# ────────────────────────────────────────────────────────────────────────────
# TAB 3 — ESTIMATED TAX
# ────────────────────────────────────────────────────────────────────────────
with tab3:
    st.markdown("### 1040-ES — Federal Estimated Tax")
    st.markdown("""
    <div class="success-box">
    🌴 <b>Florida has no state income tax.</b> You only owe federal estimated taxes —
    no state quarterly payments needed.
    </div>
    """, unsafe_allow_html=True)

    if net_profit <= 0:
        st.info("Net profit is $0 or less — no estimated tax payments required.")
    else:
        c1, c2, c3 = st.columns(3)
        with c1:
            st.metric("Total Federal Tax", f"${est['total_tax']:,.2f}")
            st.metric("Self-Employment Tax", f"${est['self_employment_tax']:,.2f}",
                      help="15.3% on 92.35% of net profit (Social Security + Medicare)")
        with c2:
            st.metric("QBI Deduction", f"${est['qbi_deduction']:,.2f}",
                      help="Section 199A — up to 20% of net profit, deducted before income tax")
            st.metric("Taxable Income", f"${est['taxable_income']:,.2f}")
        with c3:
            st.metric("Effective Rate", f"{est['effective_rate']}%",
                      help="Total federal tax as % of net profit")
            st.metric("Per Quarter", f"${est['quarterly_payment']:,.2f}")

        st.divider()

        # Waterfall: how we get from gross profit to taxes
        st.markdown("#### How Your Tax Is Calculated")
        wf_labels = [
            "Net Profit", "SE Tax Deduction",
            "Standard Deduction", "QBI Deduction",
            "Taxable Income", "Income Tax", "SE Tax", "Total Tax"
        ]
        wf_values = [
            float(net_profit),
            -float(est["se_deduction"]),
            -float(est["standard_deduction"]),
            -float(est["qbi_deduction"]),
            float(est["taxable_income"]),
            -float(est["income_tax"]),
            -float(est["self_employment_tax"]),
            float(est["total_tax"]),
        ]
        wf_measure = ["absolute", "relative", "relative", "relative",
                      "total", "relative", "relative", "total"]
        wf_colors = ["#89b4fa", "#a6e3a1", "#a6e3a1", "#a6e3a1",
                     "#f9e2af", "#f38ba8", "#f38ba8", "#f38ba8"]

        fig4 = go.Figure(go.Waterfall(
            name="Tax Calc",
            orientation="v",
            measure=wf_measure,
            x=wf_labels,
            y=wf_values,
            connector={"line": {"color": "#585b70"}},
            decreasing={"marker": {"color": "#a6e3a1"}},
            increasing={"marker": {"color": "#f38ba8"}},
            totals={"marker": {"color": "#89b4fa"}},
            textposition="outside",
            text=[f"${abs(v):,.0f}" for v in wf_values],
            textfont=dict(color="#cdd6f4"),
        ))
        fig4.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#cdd6f4"),
            xaxis=dict(color="#a6adc8"),
            yaxis=dict(color="#a6adc8", gridcolor="#313244"),
            margin=dict(t=30, b=10, l=10, r=10),
            height=380,
        )
        st.plotly_chart(fig4, use_container_width=True)

        st.divider()
        st.markdown("#### Quarterly Due Dates")
        q_data = [
            ("Q1", est["q1_due"], est["quarterly_payment"]),
            ("Q2", est["q2_due"], est["quarterly_payment"]),
            ("Q3", est["q3_due"], est["quarterly_payment"]),
            ("Q4", est["q4_due"], est["quarterly_payment"]),
        ]
        cols = st.columns(4)
        for col, (q, due, amt) in zip(cols, q_data):
            with col:
                st.metric(f"{q} — {due}", f"${amt:,.2f}")

        if est.get("safe_harbor_quarterly"):
            shq = est["safe_harbor_quarterly"]
            rec = min(est["quarterly_payment"], shq)
            st.markdown(f"""
            <div class="warning-box">
            🛡️ <b>Safe Harbor:</b> Pay <b>${shq:,.2f}/quarter</b> based on your prior year tax to
            avoid underpayment penalties — even if your actual tax ends up higher.
            Recommended quarterly payment: <b>${rec:,.2f}</b>
            </div>
            """, unsafe_allow_html=True)

        st.markdown("""
        <div class="info-box">
        💳 Pay via <b>IRS Direct Pay</b>: irs.gov/payments/direct-pay
        Select: <i>1040-ES Estimated Tax</i> → <i>Tax Year</i> → pay from your bank account (free).
        </div>
        """, unsafe_allow_html=True)

# ────────────────────────────────────────────────────────────────────────────
# TAB 4 — FLORIDA SALES TAX
# ────────────────────────────────────────────────────────────────────────────
with tab4:
    st.markdown("### Florida Sales Tax — DR-15")
    st.markdown("""
    <div class="info-box">
    🏖️ <b>Miami-Dade Rate: 7%</b> (6% Florida state + 1% Miami-Dade county surtax)
    </div>
    """, unsafe_allow_html=True)

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("#### What YOU must remit to FDOR")
        st.caption("Marketplace facilitator sales excluded — Etsy, TikTok, Faire, Instagram remit on your behalf.")

        if fl_monthly:
            total_fl = sum(fl_monthly.values())
            months = list(fl_monthly.keys())
            amounts = [float(v) for v in fl_monthly.values()]

            fig5 = go.Figure(go.Bar(
                x=months, y=amounts,
                marker_color="#89b4fa",
                text=[f"${v:,.2f}" for v in amounts],
                textposition="outside",
                textfont=dict(color="#cdd6f4"),
            ))
            fig5.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#cdd6f4"),
                xaxis=dict(color="#a6adc8"),
                yaxis=dict(color="#a6adc8", gridcolor="#313244"),
                margin=dict(t=30, b=10, l=10, r=10),
                height=280,
            )
            st.plotly_chart(fig5, use_container_width=True)
            st.metric("Annual FL Sales Tax Due", f"${total_fl:,.2f}")
        else:
            st.markdown("""
            <div class="success-box">
            ✅ No Florida sales tax obligations detected from direct (non-facilitator) sales.
            All your sales ran through marketplace facilitators who remit tax for you.
            </div>
            """, unsafe_allow_html=True)

    with c2:
        st.markdown("#### Who remits FL tax for you?")
        facilitator_data = [
            ("Etsy", "✅ Marketplace Facilitator", "They collect & remit in all 50 states"),
            ("TikTok Shop", "✅ Marketplace Facilitator", "They collect & remit in all 50 states"),
            ("Instagram/Meta", "✅ Marketplace Facilitator", "They collect & remit in all 50 states"),
            ("Faire", "✅ Marketplace Facilitator", "They collect & remit in all 50 states"),
            ("Shopify (direct)", "⚠️ YOU", "You must collect & remit FL tax on FL buyers"),
            ("In-Person", "⚠️ YOU", "Square can auto-collect; you must remit to FDOR"),
        ]
        for platform, status, note in facilitator_data:
            col_p, col_s, col_n = st.columns([2, 2, 3])
            col_p.write(f"**{platform}**")
            col_s.write(status)
            col_n.caption(note)

        st.divider()
        st.markdown("#### Filing in Florida")
        st.markdown("""
        - **File:** Florida DR-15 (Sales and Use Tax Return)
        - **Frequency:** Monthly (if avg tax > $100/month) or Quarterly
        - **Due:** 1st of following month; penalty-free through 20th
        - **Portal:** [floridarevenue.com](https://floridarevenue.com/taxes/eservices)
        - **Registration:** [Register for a FL Sales Tax # (free)](https://floridarevenue.com/taxes/taxesfees/Pages/sales_tax.aspx)
        """)

# ────────────────────────────────────────────────────────────────────────────
# TAB 5 — NEXUS
# ────────────────────────────────────────────────────────────────────────────
with tab5:
    st.markdown("### Multi-State Sales Tax Nexus")
    st.markdown("""
    <div class="info-box">
    ⚖️ After <b>South Dakota v. Wayfair (2018)</b>, states can require you to collect and remit
    sales tax even without a physical presence. Most trigger at <b>$100,000 in sales
    OR 200 transactions</b> per year.
    </div>
    """, unsafe_allow_html=True)

    nexus_states = {s: d for s, d in nexus.items() if d["has_nexus"]}
    watch_states = {s: d for s, d in nexus.items() if not d["has_nexus"] and not d.get("no_sales_tax")}
    warnings = get_nexus_warnings(nexus)

    c1, c2, c3 = st.columns(3)
    c1.metric("States With Nexus", len(nexus_states))
    c2.metric("States to Watch", len(watch_states))
    c3.metric("Total States Reached", len(nexus))

    if warnings:
        st.divider()
        for w in warnings:
            if "⚠" in w:
                st.markdown(f'<div class="warning-box">{w.strip()}</div>', unsafe_allow_html=True)
            else:
                st.markdown(f'<div class="info-box">{w.strip()}</div>', unsafe_allow_html=True)

    st.divider()
    col_left, col_right = st.columns(2)

    with col_left:
        st.markdown("#### States With Nexus")
        if nexus_states:
            import pandas as pd
            df_nexus = pd.DataFrame([
                {
                    "State": s,
                    "Net Sales": f"${d['total_sales']:,.2f}",
                    "Transactions": d["txn_count"],
                    "You Must Remit": f"${d['self_remit_sales']:,.2f}",
                    "Status": "🏠 Home" if d["is_home_state"] else "⚠️ Nexus",
                }
                for s, d in sorted(nexus_states.items(), key=lambda x: x[1]["total_sales"], reverse=True)
            ])
            st.dataframe(df_nexus, use_container_width=True, hide_index=True)

    with col_right:
        st.markdown("#### States to Watch")
        if watch_states:
            import pandas as pd
            df_watch = pd.DataFrame([
                {
                    "State": s,
                    "Net Sales": f"${d['total_sales']:,.2f}",
                    "Threshold": f"${d['threshold_sales']:,}",
                    "% of Threshold": f"{int(d['total_sales'] / d['threshold_sales'] * 100) if d['threshold_sales'] else 0}%",
                }
                for s, d in sorted(watch_states.items(), key=lambda x: x[1]["total_sales"], reverse=True)[:15]
            ])
            st.dataframe(df_watch, use_container_width=True, hide_index=True)

    # US map of sales by state
    all_state_sales = {
        s: float(d["total_sales"])
        for s, d in nexus.items()
        if len(s) == 2 and d["total_sales"] > 0
    }
    if all_state_sales:
        st.divider()
        st.markdown("#### Sales by State")
        import pandas as pd
        df_map = pd.DataFrame(
            [{"state": s, "sales": v} for s, v in all_state_sales.items()]
        )
        fig_map = px.choropleth(
            df_map,
            locations="state",
            locationmode="USA-states",
            color="sales",
            scope="usa",
            color_continuous_scale=["#1e1e2e", "#89b4fa"],
            labels={"sales": "Net Sales ($)"},
        )
        fig_map.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            geo=dict(bgcolor="rgba(0,0,0,0)", lakecolor="rgba(0,0,0,0)"),
            font=dict(color="#cdd6f4"),
            margin=dict(t=10, b=10, l=0, r=0),
            coloraxis_colorbar=dict(tickfont=dict(color="#cdd6f4"), title=dict(font=dict(color="#cdd6f4"))),
            height=380,
        )
        st.plotly_chart(fig_map, use_container_width=True)

# ────────────────────────────────────────────────────────────────────────────
# TAB 6 — CHECKLIST
# ────────────────────────────────────────────────────────────────────────────
with tab6:
    st.markdown(f"### Tax Prep Checklist — {tax_year} Filing")

    sections = [
        ("📥 Income Documents", [
            f"Download annual statements / CSV from all platforms ({', '.join(loaded_platforms) or 'Etsy, Shopify, Faire, TikTok, Instagram'})",
            "Collect all 1099-K forms (expect one from each platform that paid you ≥ $600)",
            "Export Square / POS report for in-person sales",
            "Reconcile 1099-K totals against your own records (discrepancies are normal; use your records)",
        ]),
        ("💸 Expense Records", [
            "Inventory purchase receipts / invoices (your COGS)",
            "Packaging supplies receipts (mailers, tissue paper, boxes, labels, stickers)",
            "Postage / shipping label costs (Pirateship, USPS, UPS)",
            "Platform subscription fees (Shopify, Klaviyo, email tools, etc.)",
            "Advertising spend summaries (Meta Ads, TikTok Ads, Etsy Ads — download year-end reports)",
            "Photography / content creation costs",
            "Business insurance premiums",
            "Home office measurements (sq ft) if claiming deduction",
            "Mileage log (post office, market events, supplier pickups) — IRS rate: $0.67/mile (2024)",
            "Market / trade show booth fees",
            "Software subscriptions (Shopify, QuickBooks, etc.)",
            "Bank & payment processing fees",
        ]),
        ("📦 Inventory", [
            "Physical count of inventory as of December 31",
            "Cost value of beginning inventory (Jan 1) and ending inventory (Dec 31)",
        ]),
        ("🏖️ Florida Sales Tax", [
            "Confirm Shopify is configured to collect FL sales tax on FL buyers",
            "Confirm Square is collecting FL sales tax on in-person sales (7% Miami-Dade)",
            "File DR-15 for all months where you have self-remit obligations",
            "Confirm each marketplace platform remitted on your behalf (check their tax summary reports)",
        ]),
        ("🇺🇸 Federal Filing", [
            "File Schedule C (Profit or Loss from Business) with your Form 1040",
            "File Schedule SE (Self-Employment Tax)",
            "Check qualification for QBI deduction (Section 199A — Form 8995)",
            "Verify all 4 quarterly estimated tax payments were made (Forms 1040-ES)",
            "Consider SEP-IRA or Solo 401(k) contribution to reduce taxable income (deadline: Oct 15 with extension)",
        ]),
        ("🏢 Business Structure Review", [
            "Sole proprietor: file Schedule C using your SSN",
            "Single-member LLC: same treatment as sole prop (disregarded entity)",
            "S-Corp: file Form 1120-S + issue yourself a W-2 for reasonable salary",
            f"{'⭐ Consider S-Corp election — net profit likely exceeds $50k threshold for meaningful SE tax savings' if net_profit > 50000 else 'S-Corp election may be worth exploring as your revenue grows past ~$50,000 net profit'}",
        ]),
    ]

    for section_title, items in sections:
        with st.expander(section_title, expanded=True):
            for item in items:
                st.checkbox(item, key=f"chk_{hash(item)}")

    st.divider()
    st.caption("⚠️ This tool is for organizational and educational purposes. Consult a licensed CPA for advice specific to your situation.")
