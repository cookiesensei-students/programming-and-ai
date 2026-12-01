"""Retail Sales Explorer — simplified and commented version of app.py."""
from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd
import plotly.express as px
import seaborn as sns
import streamlit as st

st.set_page_config(page_title="Retail Sales Explorer", page_icon=":bar_chart:", layout="wide")
st.title("Retail Sales Explorer")
st.caption("Business Analytics Workshop | Currency: INR")
st.write("Follow revenue from individual orders to regional performance. Compare sales volume, discounts and gross profit.")

# Business context, KPI formulas, and chart explanations used across the dashboard and report
CASE = (
    "A retail manager sees sales totals but cannot tell which regions and categories create "
    "profitable demand. More revenue can hide heavy discounts, costly products, or a small "
    "number of unusually large orders."
)
DECISION = (
    "Decide which categories and regions deserve a closer pricing, merchandising or cost review "
    "before changing stock or promotions."
)
DATA_CONTEXT = (
    "One row is one order with a single category, channel and region. The dataset contains 720 "
    "orders over January to June 2025. It does not contain customer-level repeat purchases, "
    "refunds, operating expenses or taxes."
)

FORMULAS = [
    {"Measure": "Net sales", "Calculation": "Sum of units x unit price x (1 - discount % / 100)", "Business meaning": "Sales after the stated discount; not cash collected."},
    {"Measure": "Gross profit", "Calculation": "Net sales - sum of units x unit cost", "Business meaning": "Contribution after product cost, before operating expenses and tax."},
    {"Measure": "Gross margin", "Calculation": "Total gross profit / total net sales x 100", "Business meaning": "Weighted total margin, not the average of each order margin."},
    {"Measure": "Average order", "Calculation": "Total net sales / number of selected orders", "Business meaning": "Compare with the median because large orders can pull the mean up."},
]

FIELD_GUIDE = {
    "order_id": "Order identifier; one row per order.",
    "order_date": "Order date; filters are inclusive.",
    "region": "Sales region used to group orders.",
    "category": "Product category represented by the order.",
    "channel": "Sales channel used for the order.",
    "units": "Number of units sold.",
    "unit_price": "List price per unit in INR before discount.",
    "discount_pct": "Discount percentage, from 0 to 100.",
    "unit_cost": "Product cost per unit in INR.",
}

VISUAL_GUIDE = [
    {
        "title": "Monthly sales and gross profit",
        "purpose": "Identify when selected sales and product-level profit are strongest.",
        "reading": "The horizontal axis is calendar month and the vertical axis is INR. Each line sums one measure across selected orders in that month.",
        "question": "Which month contributed the most sales, and did product profit move in the same direction?",
        "caution": "Boundary months may contain fewer selected days. A larger total is not necessarily a higher daily growth rate.",
    },
    {
        "title": "Regional category mix",
        "purpose": "Separate the size of a region from the categories contributing to it.",
        "reading": "Each stacked bar is a region. Total height is regional net sales in INR; colors split that total by category.",
        "question": "Where are selected sales concentrated, and which products explain that concentration?",
        "caution": "This chart measures totals, not margin, customer loyalty, or causal effects of location.",
    },
    {
        "title": "Order value distribution",
        "purpose": "Show whether a typical order is small or whether large orders drive the average.",
        "reading": "Orders are grouped into 20 intervals. The x-axis is net sales per order in INR and the y-axis counts orders in each interval.",
        "question": "How representative is the average order value of an ordinary order?",
        "caution": "Bin choices change the appearance. A high-value order is not automatically a data error.",
    },
    {
        "title": "Profit spread by category",
        "purpose": "Compare typical profit and variability, not just totals.",
        "reading": "The middle line of each box is the median, the box covers the middle 50% of order profits, and points outside the whiskers are possible outliers.",
        "question": "Which categories have consistently profitable orders or wide variation?",
        "caution": "Categories can have unequal sample sizes. Points outside the whiskers should be inspected, not deleted automatically.",
    },
    {
        "title": "Correlation between measures",
        "purpose": "Explore linear relationships among quantity, discounts, sales and profit.",
        "reading": "Cells show Pearson correlation from -1 to +1. Positive values move together; negative values move in opposite directions.",
        "question": "Which measures move together within the selected orders?",
        "caution": "Sales and profit share mathematical inputs, so correlation is partly built into the formulas and does not prove causation.",
    },
]

RECOMMENDATIONS = [
    "Review the sales-leading category alongside the margin-leading category; investigate cost and discount differences before changing prices.",
    "Inspect unusually large or negative-profit orders in the data table and confirm they are valid business transactions.",
    "Compare equal-length periods and add refunds, operating costs and customer counts before making a profitability or growth decision.",
]

LIMITATIONS = (
    "No customer acquisition costs, returns, store sizes or repeat-customer identifiers are included. "
    "Gross profit is not net profit. This descriptive dashboard cannot estimate the causal impact "
    "of a discount or forecast demand."
)

# Show the business context box at the top of the page
with st.expander("Business problem and context", expanded=True):
    st.markdown(f"**The problem:** {CASE}")
    st.markdown(f"**Decision this dashboard supports:** {DECISION}")
    st.markdown(f"**What one row means:** {DATA_CONTEXT}")
    st.write(
        "Start with the KPI cards, read the explanation under each visual, inspect the source data, "
        "then open Full report for the complete analysis and a downloadable copy. Filters recalculate everything."
    )


def explain_visual(guide, container=st):
    """Print the standard explanation block below a chart."""
    container.markdown(f"**{guide['title']}: what this visual explains**")
    container.write(guide["purpose"])
    container.markdown(f"**How to read it:** {guide['reading']}")
    container.markdown(f"**Question it answers:** {guide['question']}")
    container.caption(f"Interpretation limit: {guide['caution']}")


def ratio(numerator, denominator):
    """Divide safely so an empty or zero denominator returns 0 instead of crashing."""
    return numerator / denominator if denominator else 0.0


# Load the CSV next to this script (uncached so CSV edits show up immediately on rerun)
DATA_FILE = Path(__file__).resolve().with_name("retail_sales.csv")
required_columns = ["order_id", "order_date", "region", "category", "channel", "units", "unit_price", "discount_pct", "unit_cost"]
numeric_columns = ["units", "unit_price", "discount_pct", "unit_cost"]

try:
    frame = pd.read_csv(DATA_FILE)
    frame["order_date"] = pd.to_datetime(frame["order_date"], errors="raise")
    if not set(required_columns).issubset(frame.columns):
        raise ValueError("The CSV is missing required columns.")
    if frame.empty:
        raise ValueError("The CSV contains no rows.")
    for col in numeric_columns:
        frame[col] = pd.to_numeric(frame[col], errors="raise")
    if frame[required_columns].isna().any().any():
        raise ValueError("Fill missing values in the required analysis columns first.")
except (OSError, ValueError, KeyError) as error:
    st.error(f"Could not load {DATA_FILE.name}: {error}")
    st.stop()

# Sidebar filters — apply all selections before calculating KPIs or charts
st.sidebar.header("Filter the data")
regions = sorted(frame["region"].unique())
categories = sorted(frame["category"].unique())

selected_region = st.sidebar.multiselect("Regions", regions, default=regions, key="01_retail_sales_region")
selected_category = st.sidebar.multiselect("Categories", categories, default=categories, key="01_retail_sales_category")

min_date = frame["order_date"].min().date()
max_date = frame["order_date"].max().date()
dates = st.sidebar.date_input("Date range", (min_date, max_date), min_value=min_date, max_value=max_date, key="01_retail_sales_dates")

if len(dates) != 2:
    st.info("Choose both a start and an end date.")
    st.stop()

filtered = frame[
    frame["region"].isin(selected_region)
    & frame["category"].isin(selected_category)
    & frame["order_date"].dt.date.between(dates[0], dates[1])
].copy()

st.sidebar.caption(f"Showing {len(filtered):,} of {len(frame):,} rows")
if filtered.empty:
    st.info("No rows match these filters. Select at least one value or widen the date range.")
    st.stop()

# Calculate net sales and gross profit for every selected order
filtered["revenue"] = filtered["units"] * filtered["unit_price"] * (1 - filtered["discount_pct"] / 100)
filtered["gross_profit"] = filtered["revenue"] - (filtered["units"] * filtered["unit_cost"])

revenue = filtered["revenue"].sum()
profit = filtered["gross_profit"].sum()
margin = ratio(profit, revenue)
avg_order = filtered["revenue"].mean()
median_order = filtered["revenue"].median()

# Top KPI cards
c1, c2, c3, c4 = st.columns(4)
c1.metric("Net sales (INR)", f"{revenue:,.0f}")
c2.metric("Gross profit (INR)", f"{profit:,.0f}")
c3.metric("Gross margin", f"{margin:.1%}")
c4.metric("Average order (INR)", f"{avg_order:,.0f}")
st.caption("One row is one order. Sales are after discounts; gross profit excludes operating expenses and tax.")

with st.expander("KPI definitions and calculation rules"):
    st.dataframe(pd.DataFrame(FORMULAS), hide_index=True, use_container_width=True)
    st.caption("All cards, charts and findings use the same selected rows. Ratios use summed numerators and denominators.")

# Group data to pull out the top region, category, margin leader, and peak month
sales_by_region = filtered.groupby("region")["revenue"].sum()
category_summary = filtered.groupby("category").agg(
    orders=("revenue", "size"),
    units=("units", "sum"),
    sales=("revenue", "sum"),
    gross_profit=("gross_profit", "sum"),
)
category_summary["margin"] = category_summary["gross_profit"] / category_summary["sales"].replace(0, float("nan"))
monthly_totals = filtered.groupby(filtered["order_date"].dt.to_period("M"))["revenue"].sum()

top_region = sales_by_region.idxmax()
top_category = category_summary["sales"].idxmax()
margin_category = category_summary["margin"].idxmax()

insights = [
    ("How much business is represented?", f"The selected {len(filtered):,} orders generated INR {revenue:,.2f} of net sales and INR {profit:,.2f} of gross profit. Total gross margin is {margin:.2%}."),
    ("Which region leads sales?", f"{top_region} has INR {sales_by_region[top_region]:,.2f}, or {ratio(sales_by_region[top_region], revenue):.1%} of selected sales. This is a revenue concentration, not a productivity ranking."),
    ("Which category leads volume of sales?", f"{top_category} leads category revenue at INR {category_summary.loc[top_category, 'sales']:,.2f} across {category_summary.loc[top_category, 'orders']:,.0f} orders."),
    ("Does the revenue leader also lead margin?", f"The highest aggregate margin belongs to {margin_category} at {category_summary.loc[margin_category, 'margin']:.1%}. Inspect both revenue and margin before expanding a category."),
    ("What is a typical order worth?", f"Mean order value is INR {avg_order:,.2f}; the median is INR {median_order:,.2f}. Their difference shows how large orders pull the average."),
    ("Which month contributed most?", f"{monthly_totals.idxmax()} has the largest selected monthly sales total: INR {monthly_totals.max():,.2f}. Date filters can produce partial months, so compare equal periods."),
]

scope = (
    f"region: {', '.join(sorted(filtered['region'].unique()))}; "
    f"category: {', '.join(sorted(filtered['category'].unique()))}; "
    f"channel: {', '.join(sorted(filtered['channel'].unique()))}; "
    f"order_date: {filtered['order_date'].min():%Y-%m-%d} to {filtered['order_date'].max():%Y-%m-%d}; "
    f"Requested date window: {dates[0]} to {dates[1]} (inclusive)"
)

st.subheader("What the selected data answers")
for question, answer in insights[:3]:
    st.markdown(f"**{question}** {answer}")
st.caption(f"Analysis scope: {len(filtered):,} of {len(frame):,} source rows. {scope}")

# Build the downloadable Markdown report from the same filtered numbers
kpi_table = "\n".join([
    f"| Net sales (INR) | {revenue:,.2f} |",
    f"| Gross profit (INR) | {profit:,.2f} |",
    f"| Gross margin | {margin:.2%} |",
    f"| Average order (INR) | {avg_order:,.2f} |",
])
formula_table = "\n".join(f"| {f['Measure']} | {f['Calculation']} | {f['Business meaning']} |" for f in FORMULAS)
field_table = "\n".join(f"| `{k}` | {v} |" for k, v in FIELD_GUIDE.items())
qa_block = "\n\n".join(f"### {q}\n{a}" for q, a in insights)
visuals_block = "\n\n".join(
    f"### {g['title']}\n**Purpose:** {g['purpose']}\n\n**How to read:** {g['reading']}\n\n**Question answered:** {g['question']}\n\n**Caution:** {g['caution']}"
    for g in VISUAL_GUIDE
)
rec_block = "\n".join(f"{i}. {text}" for i, text in enumerate(RECOMMENDATIONS, 1))

full_report = f"""# 01 Retail Sales - full analytical report

## 1. Business problem
{CASE}

## 2. Context and decision
{DECISION}

{DATA_CONTEXT}

## 3. Data and analysis scope
Dataset: `{DATA_FILE.name}`. Selected rows: {len(filtered):,} of {len(frame):,}.

{scope}

## 4. Executive summary
{insights[0][1]}

{insights[1][1]}

{insights[2][1]}

## 5. KPI results
| Measure | Selected result |
| --- | --- |
{kpi_table}

### Source field dictionary
| Field | Meaning and units |
| --- | --- |
{field_table}

## 6. Definitions and methods
| Measure | Calculation | Interpretation |
| --- | --- | --- |
{formula_table}

## 7. Questions answered by the data
{qa_block}

## 8. Every visual explained
{visuals_block}

## 9. Data quality and aggregation
Source rows: {len(frame):,}; exact duplicate rows: {frame.duplicated().sum():,}; missing cells: {frame.isna().sum().sum():,}. Required numeric fields are parsed explicitly and no outliers are automatically removed.

## 10. Suggested next steps
{rec_block}

## 11. What this analysis cannot answer
{LIMITATIONS}

## 12. Reproduce and extend the analysis
Open `{DATA_FILE.name}`, apply the filters listed above, and verify a few rows against the formulas. Use the Data and quality tab to download the filtered CSV.
"""

# Main 4 tabs
overview, explore, data_tab, report_tab = st.tabs(["Sales dashboard", "Explore the data", "Data and quality", "Full report"])

with overview:
    monthly = (
        filtered.assign(month=filtered["order_date"].dt.to_period("M").astype(str))
        .groupby("month", as_index=False)[["revenue", "gross_profit"]]
        .sum()
    )
    fig_monthly = px.line(monthly, x="month", y=["revenue", "gross_profit"], markers=True, title="Monthly sales and gross profit", labels={"value": "INR", "month": "Month"})
    st.plotly_chart(fig_monthly, use_container_width=True)
    explain_visual(VISUAL_GUIDE[0])

    by_region = filtered.groupby(["region", "category"], as_index=False)["revenue"].sum()
    fig_region = px.bar(by_region, x="region", y="revenue", color="category", title="Where do sales come from?", labels={"revenue": "Net sales (INR)"})
    st.plotly_chart(fig_region, use_container_width=True)
    explain_visual(VISUAL_GUIDE[1])

    st.dataframe(category_summary[["orders", "units", "sales", "gross_profit"]].round(2), use_container_width=True)
    st.caption("Compare order counts alongside totals or rates, and use the data tab to inspect individual orders.")

with explore:
    left, right = st.columns(2)

    # Order value histogram
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.hist(filtered["revenue"], bins=20, color="#2563eb", edgecolor="white")
    ax.set(title="Order value distribution", xlabel="Net sales per order (INR)", ylabel="Orders")
    left.pyplot(fig)
    plt.close(fig)
    explain_visual(VISUAL_GUIDE[2], left)

    # Profit boxplot by category
    fig, ax = plt.subplots(figsize=(7, 4))
    sns.boxplot(data=filtered, x="category", y="gross_profit", ax=ax, color="#a7f3d0")
    ax.set(title="Profit spread by category", xlabel="Category", ylabel="Gross profit (INR)")
    right.pyplot(fig)
    plt.close(fig)
    explain_visual(VISUAL_GUIDE[3], right)

    # Correlation heatmap
    fig, ax = plt.subplots(figsize=(8, 4))
    sns.heatmap(filtered[["units", "discount_pct", "revenue", "gross_profit"]].corr(), annot=True, fmt=".2f", cmap="RdBu_r", vmin=-1, vmax=1, ax=ax)
    ax.set_title("Correlation: which measures move together?")
    st.pyplot(fig)
    plt.close(fig)
    explain_visual(VISUAL_GUIDE[4])

with data_tab:
    st.subheader("Source field dictionary")
    st.dataframe(pd.DataFrame(FIELD_GUIDE.items(), columns=["Field", "Meaning and units"]), hide_index=True, use_container_width=True)

    st.subheader("Filtered records")
    st.write("These are the exact selected orders used for the KPIs and charts, including derived columns.")
    st.dataframe(filtered, hide_index=True, use_container_width=True)
    st.download_button("Download filtered CSV", filtered.to_csv(index=False), "filtered_retail_sales.csv", "text/csv")

    st.subheader("Numeric summary")
    st.dataframe(filtered.select_dtypes(include="number").describe().round(2), use_container_width=True)

    st.subheader("Source data quality")
    st.write(f"Rows: {len(frame):,} | Exact duplicates: {frame.duplicated().sum():,} | Missing cells: {frame.isna().sum().sum():,}")
    quality_df = pd.DataFrame({"column": frame.columns, "type": frame.dtypes.astype(str).values, "missing": frame.isna().sum().values})
    st.dataframe(quality_df, hide_index=True, use_container_width=True)

with report_tab:
    st.download_button("Download full report (Markdown)", full_report, "01_retail_sales_report.md", "text/markdown")
    st.markdown(full_report)

with st.expander("Workshop exercises and chart guide"):
    st.markdown(
        "1. Compare North and South with the same date range.\n"
        "2. Add a channel filter.\n"
        "3. Find categories with high revenue but low margin.\n"
        "4. Explain why correlation between sales and profit is partly built into the formulas."
    )
    st.write("Matplotlib teaches figure and axes control. Seaborn compares distributions and relationships. Plotly charts support hover, zoom, legend toggles and image download.")
