"""Inventory Planning Desk — simplified and commented version of app.py."""
from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd
import plotly.express as px
import seaborn as sns
import streamlit as st

st.set_page_config(page_title="Inventory Planning Desk", page_icon=":bar_chart:", layout="wide")
st.title("Inventory Planning Desk")
st.caption("Business Analytics Workshop | Currency: INR")
st.write("Find products that may need replenishment and compare inventory value across warehouses. Change the safety buffer to explore a simple planning scenario.")

# Business context, KPI formulas, and chart explanations used across the dashboard and report
CASE = (
    "An operations team must balance stock availability with cash tied up in products. Total "
    "stock can look healthy even when individual SKU locations are close to stockout."
)
DECISION = (
    "Create a transparent replenishment review list and examine how an extra safety buffer changes "
    "the proposed units and purchase cost."
)
DATA_CONTEXT = (
    "One row is one SKU at one warehouse. The 180 rows cover 60 SKUs across Delhi, Mumbai and "
    "Bengaluru. Repeated SKU codes across warehouses are valid, not duplicate errors. Demand is "
    "an assumed average, not a forecast fitted by this app."
)

FORMULAS = [
    {"Measure": "Stock value", "Calculation": "Sum of stock on hand x unit cost", "Business meaning": "Cost value of current stock, not selling value or cash on hand."},
    {"Measure": "Reorder point", "Calculation": "Daily demand x (lead time days + extra buffer days) + safety stock", "Business meaning": "Simple threshold in units."},
    {"Measure": "Suggested units", "Calculation": "Maximum of (reorder point - stock on hand) and 0", "Business meaning": "Proposed top-up to the threshold, ignoring open purchase orders."},
    {"Measure": "Days cover", "Calculation": "Stock on hand / daily demand", "Business meaning": "How many days current stock would last if daily demand stayed constant."},
    {"Measure": "Estimated purchase", "Calculation": "Sum of suggested units x unit cost", "Business meaning": "Approximate purchase cost, excluding shipping, discounts and minimum order quantities."},
]

FIELD_GUIDE = {
    "sku": "Stock keeping unit; the same SKU can appear in different warehouses.",
    "warehouse": "Stock location; SKU plus warehouse identifies the row.",
    "category": "Product category.",
    "stock_on_hand": "Units currently held at this location.",
    "daily_demand": "Assumed demand in units per day.",
    "lead_time_days": "Assumed replenishment lead time in days.",
    "safety_stock": "Baseline safety inventory in units.",
    "unit_cost": "Purchase cost per unit in INR.",
}

VISUAL_GUIDE = [
    {
        "title": "Inventory value by warehouse",
        "purpose": "Show where inventory cost is concentrated.",
        "reading": "Each stacked bar is a warehouse. Total bar height is stock at cost in INR, split by product category.",
        "question": "Which warehouse and category hold the most inventory value?",
        "caution": "High value alone does not mean excess stock: demand, lead time and service targets also matter.",
    },
    {
        "title": "Demand versus stock",
        "purpose": "Compare stock levels with daily demand for individual SKU locations.",
        "reading": "Each bubble is a SKU/warehouse pair: x is daily demand, y is stock on hand, color flags reorder needs, and bubble size is unit cost.",
        "question": "Which locations combine high demand with low stock under this buffer scenario?",
        "caution": "The reorder flag depends on the slider buffer. This is not a probabilistic stockout forecast.",
    },
    {
        "title": "Days of cover distribution",
        "purpose": "Spot short-cover and long-cover SKU locations.",
        "reading": "The histogram counts SKU locations in ranges of days cover (stock divided by daily demand).",
        "question": "Is inventory evenly distributed relative to demand?",
        "caution": "Assumes constant demand. Locations with zero demand have undefined cover and are skipped.",
    },
    {
        "title": "Coverage spread by category",
        "purpose": "Compare typical cover and variability across product categories.",
        "reading": "The center line is median days cover, the box spans the middle 50%, and points beyond the whiskers are possible outliers.",
        "question": "Which categories have very different stock coverage across locations?",
        "caution": "Longer lead times can justify holding more days of cover.",
    },
    {
        "title": "Share of locations needing reorder",
        "purpose": "Summarize the breadth of replenishment needs by warehouse and category.",
        "reading": "Each heatmap cell is the percentage of SKU locations in that warehouse/category with suggested units above zero (0-100 scale).",
        "question": "Is the reorder workload concentrated in a specific warehouse or category?",
        "caution": "Counts locations equally without showing units or purchase cost; check the worklist alongside it.",
    },
]

RECOMMENDATIONS = [
    "Review zero-stock locations and the largest proposed replenishments against customer commitments and stock already on order.",
    "Compare buffer scenarios and their extra cash requirement before adopting a company-wide rule.",
    "Add demand variability, service targets, minimum order quantities and open purchase orders before placing real orders.",
]

LIMITATIONS = (
    "This model assumes constant daily demand and fixed lead time. It ignores seasonality, open purchase "
    "orders, supplier capacity, order multiples, expiry and transfers. No purchase is placed by this dashboard."
)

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
    """Divide safely so a zero denominator returns 0 instead of crashing."""
    return numerator / denominator if denominator else 0.0


# Load and validate the CSV next to this script (single snapshot, so no date column)
DATA_FILE = Path(__file__).resolve().with_name("inventory.csv")
required_columns = ["sku", "warehouse", "category", "stock_on_hand", "daily_demand", "lead_time_days", "safety_stock", "unit_cost"]
numeric_columns = ["stock_on_hand", "daily_demand", "lead_time_days", "safety_stock", "unit_cost"]

try:
    frame = pd.read_csv(DATA_FILE)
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

# Sidebar filters and scenario slider
st.sidebar.header("Filter the data")
all_warehouses = sorted(frame["warehouse"].unique())
all_categories = sorted(frame["category"].unique())

selected_warehouse = st.sidebar.multiselect("Warehouses", all_warehouses, default=all_warehouses, key="04_inventory_planning_warehouse")
selected_category = st.sidebar.multiselect("Categories", all_categories, default=all_categories, key="04_inventory_planning_category")
buffer = st.sidebar.slider("Extra safety buffer (days)", 0, 14, 0, key="inventory_buffer")

filtered = frame[
    frame["warehouse"].isin(selected_warehouse)
    & frame["category"].isin(selected_category)
].copy()

st.sidebar.caption(f"Showing {len(filtered):,} of {len(frame):,} rows")
if filtered.empty:
    st.info("No rows match these filters. Select at least one value.")
    st.stop()

# Calculate reorder threshold, suggested replenishment, stock value, and days of cover
filtered["reorder_point"] = filtered["daily_demand"] * (filtered["lead_time_days"] + buffer) + filtered["safety_stock"]
filtered["reorder_units"] = (filtered["reorder_point"] - filtered["stock_on_hand"]).clip(lower=0)
filtered["inventory_value"] = filtered["stock_on_hand"] * filtered["unit_cost"]
filtered["days_cover"] = filtered["stock_on_hand"] / filtered["daily_demand"].replace(0, float("nan"))
filtered["needs_reorder"] = filtered["reorder_units"] > 0

stock_value = filtered["inventory_value"].sum()
reorder_locations = int(filtered["needs_reorder"].sum())
suggested_units = filtered["reorder_units"].sum()
purchase = (filtered["reorder_units"] * filtered["unit_cost"]).sum()

# Top KPI cards
c1, c2, c3, c4 = st.columns(4)
c1.metric("Stock value (INR)", f"{stock_value:,.0f}")
c2.metric("Locations needing reorder", f"{reorder_locations:,}")
c3.metric("Suggested units", f"{suggested_units:,.0f}")
c4.metric("Estimated purchase (INR)", f"{purchase:,.0f}")
st.caption("One row is one SKU at one warehouse. Reorder point = demand x (lead time + extra buffer) + safety stock.")

with st.expander("KPI definitions and calculation rules"):
    st.dataframe(pd.DataFrame(FORMULAS), hide_index=True, use_container_width=True)
    st.caption("All cards, charts and findings use the same selected rows.")

# Compare against the 0-day extra buffer baseline for insights
value_by_warehouse = filtered.groupby("warehouse")["inventory_value"].sum()
top_warehouse = value_by_warehouse.idxmax()
stockouts = int((filtered["stock_on_hand"] == 0).sum())
base_reorder = (filtered["daily_demand"] * filtered["lead_time_days"] + filtered["safety_stock"] - filtered["stock_on_hand"]).clip(lower=0)
base_purchase = (base_reorder * filtered["unit_cost"]).sum()
largest = filtered.sort_values("reorder_units", ascending=False).iloc[0]

largest_text = (
    f"{largest['sku']} at {largest['warehouse']}: {largest['reorder_units']:,.0f} units, from stock {largest['stock_on_hand']:,.0f} toward threshold {largest['reorder_point']:,.0f}."
    if largest["reorder_units"] > 0
    else "No selected location has a positive reorder suggestion."
)

insights = [
    ("What does the selected stock represent?", f"{len(filtered)} SKU locations representing {filtered['sku'].nunique()} distinct SKUs hold INR {stock_value:,.2f} of stock at cost."),
    ("Where is the most inventory value?", f"{top_warehouse} holds INR {value_by_warehouse[top_warehouse]:,.2f}, or {ratio(value_by_warehouse[top_warehouse], stock_value):.1%} of selected stock value."),
    ("How many locations need attention?", f"{reorder_locations} of {len(filtered)} locations need a top-up under the current rule. {stockouts} currently have zero stock."),
    ("What would the proposed top-up cost?", f"The rule suggests {suggested_units:,.0f} units at an estimated INR {purchase:,.2f}. This is a planning calculation, not a placed order."),
    ("What changes when the buffer changes?", f"With {buffer} extra safety days, purchase cost is INR {purchase - base_purchase:,.2f} above the zero-extra-buffer scenario."),
    ("Which record has the largest suggested quantity?", largest_text),
]

scope = (
    f"warehouse: {', '.join(sorted(filtered['warehouse'].unique()))}; "
    f"category: {', '.join(sorted(filtered['category'].unique()))}; "
    f"extra safety buffer: {buffer} days"
)

st.subheader("What the selected data answers")
for question, answer in insights[:3]:
    st.markdown(f"**{question}** {answer}")
st.caption(f"Analysis scope: {len(filtered):,} of {len(frame):,} source rows. {scope}")

# Build the downloadable Markdown report
kpi_table = "\n".join([
    f"| Stock value (INR) | {stock_value:,.2f} |",
    f"| Locations needing reorder | {reorder_locations} |",
    f"| Suggested units | {suggested_units:,.0f} |",
    f"| Estimated purchase (INR) | {purchase:,.2f} |",
    f"| Extra safety buffer (days) | {buffer} |",
])
formula_table = "\n".join(f"| {f['Measure']} | {f['Calculation']} | {f['Business meaning']} |" for f in FORMULAS)
field_table = "\n".join(f"| `{k}` | {v} |" for k, v in FIELD_GUIDE.items())
qa_block = "\n\n".join(f"### {q}\n{a}" for q, a in insights)
visuals_block = "\n\n".join(
    f"### {g['title']}\n**Purpose:** {g['purpose']}\n\n**How to read:** {g['reading']}\n\n**Question answered:** {g['question']}\n\n**Caution:** {g['caution']}"
    for g in VISUAL_GUIDE
)
rec_block = "\n".join(f"{i}. {text}" for i, text in enumerate(RECOMMENDATIONS, 1))

full_report = f"""# 04 Inventory Planning - full analytical report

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
Open `{DATA_FILE.name}`, apply the filters and safety buffer listed above, and verify a few rows against the formulas. Use the Data and quality tab to download the filtered CSV.
"""

# Main 4 tabs
overview, explore, data_tab, report_tab = st.tabs(["Inventory dashboard", "Explore the data", "Data and quality", "Full report"])

with overview:
    grouped = filtered.groupby(["warehouse", "category"], as_index=False)["inventory_value"].sum()
    fig_val = px.bar(grouped, x="warehouse", y="inventory_value", color="category", title="Inventory value by warehouse", labels={"inventory_value": "INR"})
    st.plotly_chart(fig_val, use_container_width=True)
    explain_visual(VISUAL_GUIDE[0])

    fig_scatter = px.scatter(filtered, x="daily_demand", y="stock_on_hand", color="needs_reorder", size="unit_cost", hover_data=["sku", "warehouse", "reorder_point"], title="Demand versus stock")
    st.plotly_chart(fig_scatter, use_container_width=True)
    explain_visual(VISUAL_GUIDE[1])

    st.subheader("Replenishment worklist")
    st.write("Only locations with a positive suggested top-up appear here, largest suggested quantity first.")
    worklist = filtered.loc[filtered["needs_reorder"], ["sku", "warehouse", "stock_on_hand", "reorder_point", "reorder_units"]].sort_values("reorder_units", ascending=False)
    st.dataframe(worklist, hide_index=True, use_container_width=True)
    st.caption("Use the Data and quality tab to inspect all filtered SKU locations.")

with explore:
    left, right = st.columns(2)

    # Days of cover histogram
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.hist(filtered["days_cover"].dropna(), bins=20, color="#059669", edgecolor="white")
    ax.set(title="Days of inventory cover", xlabel="Days (stock / daily demand)", ylabel="SKU locations")
    left.pyplot(fig)
    plt.close(fig)
    explain_visual(VISUAL_GUIDE[2], left)

    # Coverage boxplot by category
    fig, ax = plt.subplots(figsize=(7, 4))
    sns.boxplot(data=filtered, x="category", y="days_cover", ax=ax, color="#bbf7d0")
    ax.set_title("Coverage spread by category")
    right.pyplot(fig)
    plt.close(fig)
    explain_visual(VISUAL_GUIDE[3], right)

    # Reorder percentage heatmap
    reorder_grid = filtered.pivot_table(index="warehouse", columns="category", values="needs_reorder", aggfunc="mean") * 100
    fig, ax = plt.subplots(figsize=(9, 4))
    sns.heatmap(reorder_grid, annot=True, fmt=".1f", cmap="YlOrRd", vmin=0, vmax=100, ax=ax)
    ax.set_title("SKU locations needing reorder (%)")
    st.pyplot(fig)
    plt.close(fig)
    explain_visual(VISUAL_GUIDE[4])

with data_tab:
    st.subheader("Source field dictionary")
    st.dataframe(pd.DataFrame(FIELD_GUIDE.items(), columns=["Field", "Meaning and units"]), hide_index=True, use_container_width=True)

    st.subheader("Filtered records")
    st.write("These are the exact selected SKU locations used for the KPIs and charts.")
    st.dataframe(filtered, hide_index=True, use_container_width=True)
    st.download_button("Download filtered CSV", filtered.to_csv(index=False), "filtered_inventory.csv", "text/csv")

    st.subheader("Numeric summary")
    st.dataframe(filtered.select_dtypes(include="number").describe().round(2), use_container_width=True)

    st.subheader("Source data quality")
    st.write(f"Rows: {len(frame):,} | Exact duplicates: {frame.duplicated().sum():,} | Missing cells: {frame.isna().sum().sum():,}")
    quality_df = pd.DataFrame({"column": frame.columns, "type": frame.dtypes.astype(str).values, "missing": frame.isna().sum().values})
    st.dataframe(quality_df, hide_index=True, use_container_width=True)

with report_tab:
    st.download_button("Download full report (Markdown)", full_report, "04_inventory_planning_report.md", "text/markdown")
    st.markdown(full_report)

with st.expander("Workshop exercises and chart guide"):
    st.markdown(
        "1. Increase the safety buffer and record the extra cash required.\n"
        "2. Identify stockouts and high-cover products.\n"
        "3. Explain why SKU-location counts differ from unique SKU counts.\n"
        "4. Add incoming purchase orders to improve the reorder formula."
    )
    st.write("Matplotlib teaches figure and axes control. Seaborn compares distributions and relationships. Plotly charts support hover, zoom, legend toggles and image download.")
