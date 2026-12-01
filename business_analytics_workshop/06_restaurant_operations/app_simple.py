"""Restaurant Operations Dashboard — simplified and commented version of app.py."""
from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd
import plotly.express as px
import seaborn as sns
import streamlit as st

st.set_page_config(page_title="Restaurant Operations Dashboard", page_icon=":bar_chart:", layout="wide")
st.title("Restaurant Operations Dashboard")
st.caption("Business Analytics Workshop | Currency: INR")
st.write("Connect order value, service time and customer ratings. Compare branches and meal periods to identify operational questions.")

# Business context, KPI formulas, and chart explanations used across the dashboard and report
CASE = (
    "A restaurant manager wants to improve service without losing sales. Branch totals alone "
    "cannot reveal whether large bills, slow service or meal-period differences are shaping the customer experience."
)
DECISION = (
    "Identify branch and meal-period combinations for service investigation, using sales, waiting time, "
    "ratings and food-cost contribution together."
)
DATA_CONTEXT = (
    "One row is one order. The dataset contains 600 orders over January to April 2025 across "
    "three branches, three meal periods and three channels. Guests are counted within each order; "
    "staffing, menu mix and customer history are unavailable."
)

FORMULAS = [
    {"Measure": "Sales", "Calculation": "Sum of bill amount", "Business meaning": "Selected billed sales in INR."},
    {"Measure": "Average bill", "Calculation": "Total bill amount / selected orders", "Business meaning": "Order-weighted mean, not spending per guest."},
    {"Measure": "Average wait", "Calculation": "Sum of waiting minutes / selected orders", "Business meaning": "Order-weighted mean. Compare with median and 90th percentile for slow orders."},
    {"Measure": "Average rating", "Calculation": "Sum of ratings / selected orders", "Business meaning": "Mean recorded score on the 1-5 scale."},
    {"Measure": "Food-cost contribution", "Calculation": "Sales - food cost", "Business meaning": "Excludes staffing, rent, delivery fees and tax; not net profit."},
    {"Measure": "Sales per guest", "Calculation": "Total sales / total guests", "Business meaning": "Weighted across all guests, not the average of order-level ratios."},
]

FIELD_GUIDE = {
    "order_id": "Order identifier; one row per order.",
    "date": "Order date.",
    "branch": "Restaurant branch.",
    "meal_period": "Meal period during which the order was placed.",
    "channel": "Order channel.",
    "guests": "Number of guests associated with the order.",
    "bill_amount": "Sales amount for the order in INR.",
    "food_cost": "Food cost for the order in INR; excludes staffing and overhead.",
    "wait_minutes": "Recorded service wait in minutes.",
    "rating": "Customer rating from 1 to 5; higher means a better rating.",
}

VISUAL_GUIDE = [
    {
        "title": "Daily sales by branch",
        "purpose": "Compare branch sales patterns across the selected dates.",
        "reading": "The x-axis is date, y-axis is sales in INR, and color is branch. Each point sums that branch's orders for that date.",
        "question": "Which branches and dates account for the selected sales?",
        "caution": "Missing dates do not automatically mean zero sales; the chart connects observed dates.",
    },
    {
        "title": "Wait time and rating",
        "purpose": "Explore the association between service time and customer scores.",
        "reading": "Each bubble is an order: x is wait in minutes, y is 1-5 rating, color is channel, and bubble size is guests.",
        "question": "Do longer waits tend to coincide with lower ratings?",
        "caution": "Points overlap on the discrete 1-5 rating scale. Association does not prove waiting caused a rating.",
    },
    {
        "title": "Order value distribution",
        "purpose": "Show the spread of customer bills.",
        "reading": "The histogram counts orders across 20 bill ranges in INR.",
        "question": "Does the average bill describe a typical order?",
        "caution": "A larger bill can simply mean a larger group of guests. Check sales per guest too.",
    },
    {
        "title": "Service time by meal period",
        "purpose": "Compare typical waits and variation across service periods.",
        "reading": "The middle line is median wait, boxes contain the middle 50%, and y-axis is minutes.",
        "question": "Which meal periods have longer or less consistent service?",
        "caution": "Different branches, channels and party sizes are mixed together here.",
    },
    {
        "title": "Branch and meal-period rating heatmap",
        "purpose": "Locate differences hidden by an overall mean rating.",
        "reading": "Rows are branches, columns are meal periods, and cells are mean ratings on a fixed 1-5 scale.",
        "question": "Which branch/meal-period combinations deserve a closer look?",
        "caution": "Means can hide variation and small samples. Check the sample-size table in Full report.",
    },
]

RECOMMENDATIONS = [
    "Investigate the slowest branch alongside meal period, sales channel and order size before changing staff schedules.",
    "Review the slowest 10% of orders with operational logs and customer comments to spot bottlenecks.",
    "Pilot a specific service change with a comparison group, tracking wait, ratings, cost and sales together.",
]

LIMITATIONS = (
    "No staffing, capacity, food preparation time, opening-hours or customer-comment data is included. "
    "Correlation does not prove that reducing wait will cause a specific rating change; contribution is not net profit."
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


# Load and validate the CSV next to this script
DATA_FILE = Path(__file__).resolve().with_name("restaurant_orders.csv")
required_columns = ["order_id", "date", "branch", "meal_period", "channel", "guests", "bill_amount", "food_cost", "wait_minutes", "rating"]
numeric_columns = ["guests", "bill_amount", "food_cost", "wait_minutes", "rating"]

try:
    frame = pd.read_csv(DATA_FILE)
    frame["date"] = pd.to_datetime(frame["date"], errors="raise")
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

# Sidebar filters
st.sidebar.header("Filter the data")
all_branches = sorted(frame["branch"].unique())
all_meals = sorted(frame["meal_period"].unique())

selected_branch = st.sidebar.multiselect("Branches", all_branches, default=all_branches, key="06_restaurant_operations_branch")
selected_meal = st.sidebar.multiselect("Meal periods", all_meals, default=all_meals, key="06_restaurant_operations_meal_period")

min_date = frame["date"].min().date()
max_date = frame["date"].max().date()
dates = st.sidebar.date_input("Date range", (min_date, max_date), min_value=min_date, max_value=max_date, key="06_restaurant_operations_dates")

if len(dates) != 2:
    st.info("Choose both a start and an end date.")
    st.stop()

filtered = frame[
    frame["branch"].isin(selected_branch)
    & frame["meal_period"].isin(selected_meal)
    & frame["date"].dt.date.between(dates[0], dates[1])
].copy()

st.sidebar.caption(f"Showing {len(filtered):,} of {len(frame):,} rows")
if filtered.empty:
    st.info("No rows match these filters. Select at least one value or widen the date range.")
    st.stop()

# Derive food-cost contribution and operational KPIs
filtered["contribution"] = filtered["bill_amount"] - filtered["food_cost"]
sales = filtered["bill_amount"].sum()
avg_bill = filtered["bill_amount"].mean()
avg_wait = filtered["wait_minutes"].mean()
avg_rating = filtered["rating"].mean()
sales_per_guest = ratio(sales, filtered["guests"].sum())

# Top KPI cards
c1, c2, c3, c4 = st.columns(4)
c1.metric("Sales (INR)", f"{sales:,.0f}")
c2.metric("Average bill (INR)", f"{avg_bill:,.0f}")
c3.metric("Average wait", f"{avg_wait:.1f} min")
c4.metric("Average rating", f"{avg_rating:.2f} / 5")
st.caption("One row is one order. Contribution = bill - food cost, before staffing, rent, delivery fees and tax.")

with st.expander("KPI definitions and calculation rules"):
    st.dataframe(pd.DataFrame(FORMULAS), hide_index=True, use_container_width=True)
    st.caption("All cards, charts and findings use the same selected rows. Ratios use summed numerators and denominators.")

# Group summaries and wait-vs-rating correlation for dynamic insights
branch_summary = filtered.groupby("branch").agg(
    orders=("order_id", "size"),
    sales=("bill_amount", "sum"),
    contribution=("contribution", "sum"),
    average_wait=("wait_minutes", "mean"),
    rating=("rating", "mean"),
)
sales_leader = branch_summary["sales"].idxmax()
slowest = branch_summary["average_wait"].idxmax()

association = filtered["wait_minutes"].corr(filtered["rating"]) if len(filtered) > 1 else float("nan")
association_text = (
    f"Pearson correlation is {association:.2f}. This describes a linear association, not a causal effect."
    if pd.notna(association)
    else "Correlation cannot be estimated because there is insufficient variation or too few observations."
)
cell_counts = filtered.groupby(["branch", "meal_period"]).size()

insights = [
    ("What business is represented?", f"{len(filtered):,} orders for {filtered['guests'].sum():,} guests generated INR {sales:,.2f} of sales. Food-cost contribution is INR {filtered['contribution'].sum():,.2f}, before other operating costs."),
    ("Which branch leads sales?", f"{sales_leader} records INR {branch_summary.loc[sales_leader, 'sales']:,.2f} across {branch_summary.loc[sales_leader, 'orders']:,.0f} orders."),
    ("Where is average service slowest?", f"{slowest} has the longest selected mean wait at {branch_summary.loc[slowest, 'average_wait']:.1f} minutes across {branch_summary.loc[slowest, 'orders']:,.0f} orders."),
    ("What does the service tail look like?", f"Median wait is {filtered['wait_minutes'].median():.1f} minutes; the 90th percentile is {filtered['wait_minutes'].quantile(0.9):.1f} minutes."),
    ("Are wait time and rating related?", association_text),
    ("How much is spent per guest?", f"Sales per guest are INR {sales_per_guest:,.2f}, compared with INR {avg_bill:,.2f} per order."),
    ("How much evidence supports subgroup ratings?", f"The smallest branch/meal-period cell has {int(cell_counts.min())} orders. {int((cell_counts < 20).sum())} cells have fewer than 20 orders."),
]

scope = (
    f"branch: {', '.join(sorted(filtered['branch'].unique()))}; "
    f"meal period: {', '.join(sorted(filtered['meal_period'].unique()))}; "
    f"channel: {', '.join(sorted(filtered['channel'].unique()))}; "
    f"date: {filtered['date'].min():%Y-%m-%d} to {filtered['date'].max():%Y-%m-%d}; "
    f"Requested date window: {dates[0]} to {dates[1]} (inclusive)"
)

st.subheader("What the selected data answers")
for question, answer in insights[:3]:
    st.markdown(f"**{question}** {answer}")
st.caption(f"Analysis scope: {len(filtered):,} of {len(frame):,} source rows. {scope}")

# Build the downloadable Markdown report
kpi_table = "\n".join([
    f"| Sales (INR) | {sales:,.2f} |",
    f"| Average bill (INR) | {avg_bill:,.2f} |",
    f"| Average wait (minutes) | {avg_wait:.2f} |",
    f"| Average rating | {avg_rating:.2f}/5 |",
    f"| Sales per guest (INR) | {sales_per_guest:,.2f} |",
])
formula_table = "\n".join(f"| {f['Measure']} | {f['Calculation']} | {f['Business meaning']} |" for f in FORMULAS)
field_table = "\n".join(f"| `{k}` | {v} |" for k, v in FIELD_GUIDE.items())
qa_block = "\n\n".join(f"### {q}\n{a}" for q, a in insights)
visuals_block = "\n\n".join(
    f"### {g['title']}\n**Purpose:** {g['purpose']}\n\n**How to read:** {g['reading']}\n\n**Question answered:** {g['question']}\n\n**Caution:** {g['caution']}"
    for g in VISUAL_GUIDE
)
rec_block = "\n".join(f"{i}. {text}" for i, text in enumerate(RECOMMENDATIONS, 1))

full_report = f"""# 06 Restaurant Operations - full analytical report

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
overview, explore, data_tab, report_tab = st.tabs(["Operations dashboard", "Explore the data", "Data and quality", "Full report"])

with overview:
    daily = filtered.groupby(["date", "branch"], as_index=False)["bill_amount"].sum()
    fig_daily = px.line(daily, x="date", y="bill_amount", color="branch", title="Daily sales by branch", labels={"bill_amount": "Sales (INR)"})
    st.plotly_chart(fig_daily, use_container_width=True)
    explain_visual(VISUAL_GUIDE[0])

    fig_scatter = px.scatter(filtered, x="wait_minutes", y="rating", color="channel", size="guests", hover_data=["order_id", "branch", "bill_amount"], opacity=0.6, title="Wait time and rating")
    st.plotly_chart(fig_scatter, use_container_width=True)
    explain_visual(VISUAL_GUIDE[1])

    st.dataframe(branch_summary.round(2), use_container_width=True)
    st.caption("Compare order counts alongside averages, and use the data tab to inspect individual orders.")

with explore:
    left, right = st.columns(2)

    # Order value histogram
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.hist(filtered["bill_amount"], bins=20, color="#e11d48", edgecolor="white")
    ax.set(title="Order value distribution", xlabel="Bill amount (INR)", ylabel="Orders")
    left.pyplot(fig)
    plt.close(fig)
    explain_visual(VISUAL_GUIDE[2], left)

    # Service time boxplot by meal period
    fig, ax = plt.subplots(figsize=(7, 4))
    sns.boxplot(data=filtered, x="meal_period", y="wait_minutes", ax=ax, color="#fecdd3")
    ax.set_title("Service time by meal period")
    right.pyplot(fig)
    plt.close(fig)
    explain_visual(VISUAL_GUIDE[3], right)

    # Branch x Meal Period rating heatmap
    rating_grid = filtered.pivot_table(index="branch", columns="meal_period", values="rating", aggfunc="mean")
    fig, ax = plt.subplots(figsize=(9, 4))
    sns.heatmap(rating_grid, annot=True, fmt=".2f", vmin=1, vmax=5, cmap="YlGnBu", ax=ax)
    ax.set_title("Average rating by branch and meal period")
    st.pyplot(fig)
    plt.close(fig)
    explain_visual(VISUAL_GUIDE[4])

with data_tab:
    st.subheader("Source field dictionary")
    st.dataframe(pd.DataFrame(FIELD_GUIDE.items(), columns=["Field", "Meaning and units"]), hide_index=True, use_container_width=True)

    st.subheader("Filtered records")
    st.write("These are the exact selected orders used for the KPIs and charts.")
    st.dataframe(filtered, hide_index=True, use_container_width=True)
    st.download_button("Download filtered CSV", filtered.to_csv(index=False), "filtered_restaurant_orders.csv", "text/csv")

    st.subheader("Numeric summary")
    st.dataframe(filtered.select_dtypes(include="number").describe().round(2), use_container_width=True)

    st.subheader("Source data quality")
    st.write(f"Rows: {len(frame):,} | Exact duplicates: {frame.duplicated().sum():,} | Missing cells: {frame.isna().sum().sum():,}")
    quality_df = pd.DataFrame({"column": frame.columns, "type": frame.dtypes.astype(str).values, "missing": frame.isna().sum().values})
    st.dataframe(quality_df, hide_index=True, use_container_width=True)

with report_tab:
    st.download_button("Download full report (Markdown)", full_report, "06_restaurant_operations_report.md", "text/markdown")
    st.markdown(full_report)
    st.subheader("Branch and meal-period sample sizes")
    st.dataframe(cell_counts.rename("orders").reset_index(), hide_index=True, use_container_width=True)

with st.expander("Workshop exercises and chart guide"):
    st.markdown(
        "1. Find the branch with the longest average wait.\n"
        "2. Add a channel filter and compare delivery with dine in.\n"
        "3. Calculate sales per guest using totals.\n"
        "4. Compare group sizes before recommending a staffing change."
    )
    st.write("Matplotlib teaches figure and axes control. Seaborn compares distributions and relationships. Plotly charts support hover, zoom, legend toggles and image download.")
