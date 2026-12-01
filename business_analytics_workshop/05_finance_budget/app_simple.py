"""Budget versus Actuals — simplified and commented version of app.py."""
from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd
import plotly.express as px
import seaborn as sns
import streamlit as st

st.set_page_config(page_title="Budget versus Actuals", page_icon=":bar_chart:", layout="wide")
st.title("Budget versus Actuals")
st.caption("Business Analytics Workshop | Currency: INR")
st.write("Track expense budgets, find overspending and compare departments. Practice financial aggregation and variance analysis.")

# Business context, KPI formulas, and chart explanations used across the dashboard and report
CASE = (
    "A finance manager needs to know where expenses exceed the plan. An overall total can hide "
    "departments or expense categories that are overspending while others remain under budget."
)
DECISION = (
    "Identify budget lines requiring explanation, distinguish spend concentration from overspend, "
    "and prepare questions for department owners."
)
DATA_CONTEXT = (
    "One row is one month, department and expense category. There are 192 expense lines for the "
    "12 months of 2025, four departments and four categories. These are budget-versus-actual expense "
    "records, not a balance sheet or cash-flow statement."
)

FORMULAS = [
    {"Measure": "Budget", "Calculation": "Sum of selected budget amounts", "Business meaning": "Planned expense in INR for the selected lines."},
    {"Measure": "Actual spend", "Calculation": "Sum of selected actual expenses", "Business meaning": "Recorded expense in INR, not necessarily cash paid."},
    {"Measure": "Unspent budget / variance", "Calculation": "Total budget - total actual spend", "Business meaning": "Positive means under budget; negative means overspend."},
    {"Measure": "Budget utilization", "Calculation": "Total actual spend / total budget x 100", "Business meaning": "Over 100% means aggregate overspend. Weighted by budget, not an average of monthly ratios."},
]

FIELD_GUIDE = {
    "month": "Budget month recorded on its first day; date filters select whole budget lines.",
    "department": "Department responsible for expense.",
    "expense_category": "Expense classification.",
    "budget": "Planned expense in INR for this month, department and category.",
    "actual": "Recorded expense in INR for this budget line.",
}

VISUAL_GUIDE = [
    {
        "title": "Monthly expense plan and actuals",
        "purpose": "Compare actual expenses with the plan over time.",
        "reading": "The x-axis is month and the y-axis is INR. An actual line above budget means aggregate monthly overspend.",
        "question": "In which months does the selected activity exceed its plan?",
        "caution": "Lines show monthly totals, not cumulative totals. Each budget line is dated on the 1st of its month.",
    },
    {
        "title": "Department variance",
        "purpose": "Locate aggregate over- and underspending by department.",
        "reading": "Bar height is budget minus actual in INR. Positive (green) bars are under budget; negative (red) bars are overspent.",
        "question": "Which department needs the largest expense-variance explanation?",
        "caution": "A large department can have a big INR variance with a small percentage variance. Check utilization too.",
    },
    {
        "title": "Variance distribution",
        "purpose": "See the balance of under- and overspent individual budget lines.",
        "reading": "Each bin counts budget lines in an INR variance range. Left of the dashed zero line is overspend; right is unspent budget.",
        "question": "Is overspend widespread or driven by a few large lines?",
        "caution": "Budget lines vary in size. Negative variance alone does not prove waste.",
    },
    {
        "title": "Expense distribution by category",
        "purpose": "Compare typical expense size and variability by type.",
        "reading": "Boxes show actual INR expenses: middle line is the median, box covers the middle 50%.",
        "question": "Which categories have larger or more variable recorded expense?",
        "caution": "Compares spend levels, not budget adherence. Read alongside the variance charts.",
    },
    {
        "title": "Department and category variance heatmap",
        "purpose": "Find combinations hidden by aggregate department totals.",
        "reading": "Each cell sums budget minus actual across selected months. Negative values mean overspend; positive values mean unspent budget.",
        "question": "Which department/category combinations explain the overall variance?",
        "caution": "Positive and negative months can offset inside a cell. Inspect individual months before calling it recurring.",
    },
]

RECOMMENDATIONS = [
    "Ask owners of the largest negative-variance lines to explain timing, volume and one-off events.",
    "Compare both INR variance and utilization percentage so department size does not dominate the discussion.",
    "Add commitments, accrual policy, business output and approved forecast revisions before changing budgets.",
]

LIMITATIONS = (
    "Expense classification and budget baselines are assumed consistent. The data does not include income, "
    "cash timing, commitments, forecast revisions or output delivered. Unspent budget is neither profit nor available cash."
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
DATA_FILE = Path(__file__).resolve().with_name("department_budget.csv")
required_columns = ["month", "department", "expense_category", "budget", "actual"]
numeric_columns = ["budget", "actual"]

try:
    frame = pd.read_csv(DATA_FILE)
    frame["month"] = pd.to_datetime(frame["month"], errors="raise")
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
all_departments = sorted(frame["department"].unique())
all_categories = sorted(frame["expense_category"].unique())

selected_department = st.sidebar.multiselect("Departments", all_departments, default=all_departments, key="05_finance_budget_department")
selected_category = st.sidebar.multiselect("Expense categories", all_categories, default=all_categories, key="05_finance_budget_expense_category")

min_date = frame["month"].min().date()
max_date = frame["month"].max().date()
dates = st.sidebar.date_input("Date range", (min_date, max_date), min_value=min_date, max_value=max_date, key="05_finance_budget_dates")

if len(dates) != 2:
    st.info("Choose both a start and an end date.")
    st.stop()

filtered = frame[
    frame["department"].isin(selected_department)
    & frame["expense_category"].isin(selected_category)
    & frame["month"].dt.date.between(dates[0], dates[1])
].copy()

st.sidebar.caption(f"Showing {len(filtered):,} of {len(frame):,} rows")
if filtered.empty:
    st.info("No rows match these filters. Select at least one value or widen the date range.")
    st.stop()

# Calculate variance (positive = under budget, negative = overspend) and utilization
filtered["variance"] = filtered["budget"] - filtered["actual"]
budget = filtered["budget"].sum()
actual = filtered["actual"].sum()
variance = budget - actual
utilization = ratio(actual, budget)

# Top KPI cards
c1, c2, c3, c4 = st.columns(4)
c1.metric("Budget (INR)", f"{budget:,.0f}")
c2.metric("Actual spend (INR)", f"{actual:,.0f}")
c3.metric("Unspent budget (INR)", f"{variance:,.0f}")
c4.metric("Budget utilization", f"{utilization:.1%}")
st.caption("One row is a department/expense category for one month. Variance = budget - actual: negative means overspend.")

with st.expander("KPI definitions and calculation rules"):
    st.dataframe(pd.DataFrame(FORMULAS), hide_index=True, use_container_width=True)
    st.caption("All cards, charts and findings use the same selected rows. Ratios use summed numerators and denominators.")

# Group summaries for dynamic insights
dept_summary = filtered.groupby("department")[["budget", "actual", "variance"]].sum()
worst_dept = dept_summary["variance"].idxmin()
monthly_summary = filtered.groupby("month")[["budget", "actual", "variance"]].sum()
overspent_lines = int((filtered["variance"] < 0).sum())
largest_line = filtered.loc[filtered["variance"].idxmin()]
net_label = "overspend" if actual > budget else "unspent budget"

largest_overspend_text = (
    f"{largest_line['department']} / {largest_line['expense_category']} in {largest_line['month']:%Y-%m}: INR {-largest_line['variance']:,.2f} above budget."
    if largest_line["variance"] < 0
    else "No selected individual budget line is overspent."
)

insights = [
    ("Is the selected activity within budget?", f"Budget is INR {budget:,.2f} and actual expense is INR {actual:,.2f}. The difference is INR {abs(variance):,.2f} of {net_label}; utilization is {utilization:.2%}."),
    ("How widespread is overspending?", f"{overspent_lines} of {len(filtered)} selected budget lines are overspent ({ratio(overspent_lines, len(filtered)):.1%})."),
    ("Which department has the lowest variance?", f"{worst_dept} has variance INR {dept_summary.loc[worst_dept, 'variance']:,.2f} and utilization {ratio(dept_summary.loc[worst_dept, 'actual'], dept_summary.loc[worst_dept, 'budget']):.1%}."),
    ("What is the largest individual overspend?", largest_overspend_text),
    ("How many selected months are over plan?", f"{int((monthly_summary['variance'] < 0).sum())} of {len(monthly_summary)} observed months have total actual expense above budget."),
    ("What has the dashboard answered?", "It quantifies the expense gap and locates the departments, categories and months behind it. It does not determine whether expenses were justified or what cash is available."),
]

scope = (
    f"department: {', '.join(sorted(filtered['department'].unique()))}; "
    f"expense category: {', '.join(sorted(filtered['expense_category'].unique()))}; "
    f"month: {filtered['month'].min():%Y-%m-%d} to {filtered['month'].max():%Y-%m-%d}; "
    f"Requested date window: {dates[0]} to {dates[1]} (inclusive)"
)

st.subheader("What the selected data answers")
for question, answer in insights[:3]:
    st.markdown(f"**{question}** {answer}")
st.caption(f"Analysis scope: {len(filtered):,} of {len(frame):,} source rows. {scope}")

# Build the downloadable Markdown report
kpi_table = "\n".join([
    f"| Budget (INR) | {budget:,.2f} |",
    f"| Actual expense (INR) | {actual:,.2f} |",
    f"| Budget minus actual (INR) | {variance:,.2f} |",
    f"| Utilization | {utilization:.2%} |",
])
formula_table = "\n".join(f"| {f['Measure']} | {f['Calculation']} | {f['Business meaning']} |" for f in FORMULAS)
field_table = "\n".join(f"| `{k}` | {v} |" for k, v in FIELD_GUIDE.items())
qa_block = "\n\n".join(f"### {q}\n{a}" for q, a in insights)
visuals_block = "\n\n".join(
    f"### {g['title']}\n**Purpose:** {g['purpose']}\n\n**How to read:** {g['reading']}\n\n**Question answered:** {g['question']}\n\n**Caution:** {g['caution']}"
    for g in VISUAL_GUIDE
)
rec_block = "\n".join(f"{i}. {text}" for i, text in enumerate(RECOMMENDATIONS, 1))

full_report = f"""# 05 Finance Budget - full analytical report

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
overview, explore, data_tab, report_tab = st.tabs(["Finance dashboard", "Explore the data", "Data and quality", "Full report"])

with overview:
    monthly = filtered.groupby("month", as_index=False)[["budget", "actual"]].sum()
    fig_monthly = px.line(monthly, x="month", y=["budget", "actual"], markers=True, title="Monthly expense plan and actuals", labels={"value": "INR"})
    st.plotly_chart(fig_monthly, use_container_width=True)
    explain_visual(VISUAL_GUIDE[0])

    departments = filtered.groupby("department", as_index=False)[["budget", "actual", "variance"]].sum()
    departments["utilization_pct"] = 100 * departments["actual"] / departments["budget"].replace(0, float("nan"))
    fig_dept = px.bar(
        departments,
        x="department",
        y="variance",
        color="variance",
        color_continuous_scale="RdYlGn",
        color_continuous_midpoint=0,
        title="Positive variance is under budget",
        labels={"variance": "Budget minus actual (INR)"},
    )
    st.plotly_chart(fig_dept, use_container_width=True)
    explain_visual(VISUAL_GUIDE[1])

    st.dataframe(departments.round(2), hide_index=True, use_container_width=True)
    st.caption("Compare budget sizes alongside variance and utilization, and use the data tab to inspect individual months.")

with explore:
    left, right = st.columns(2)

    # Variance histogram with dashed zero line
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.hist(filtered["variance"], bins=20, color="#ea580c", edgecolor="white")
    ax.axvline(0, color="black", linestyle="--")
    ax.set(title="Variance distribution", xlabel="Budget minus actual (INR)", ylabel="Budget lines")
    left.pyplot(fig)
    plt.close(fig)
    explain_visual(VISUAL_GUIDE[2], left)

    # Actual expense boxplot by category
    fig, ax = plt.subplots(figsize=(7, 4))
    sns.boxplot(data=filtered, x="expense_category", y="actual", ax=ax, color="#fed7aa")
    ax.set_title("Expense distribution by category")
    right.pyplot(fig)
    plt.close(fig)
    explain_visual(VISUAL_GUIDE[3], right)

    # Department x Expense Category variance heatmap
    variance_grid = filtered.pivot_table(index="department", columns="expense_category", values="variance", aggfunc="sum")
    fig, ax = plt.subplots(figsize=(9, 4))
    sns.heatmap(variance_grid, annot=True, fmt=".0f", cmap="RdYlGn", center=0, ax=ax)
    ax.set_title("Variance by department and expense category (INR)")
    st.pyplot(fig)
    plt.close(fig)
    explain_visual(VISUAL_GUIDE[4])

with data_tab:
    st.subheader("Source field dictionary")
    st.dataframe(pd.DataFrame(FIELD_GUIDE.items(), columns=["Field", "Meaning and units"]), hide_index=True, use_container_width=True)

    st.subheader("Filtered records")
    st.write("These are the exact selected budget lines used for the KPIs and charts.")
    st.dataframe(filtered, hide_index=True, use_container_width=True)
    st.download_button("Download filtered CSV", filtered.to_csv(index=False), "filtered_department_budget.csv", "text/csv")

    st.subheader("Numeric summary")
    st.dataframe(filtered.select_dtypes(include="number").describe().round(2), use_container_width=True)

    st.subheader("Source data quality")
    st.write(f"Rows: {len(frame):,} | Exact duplicates: {frame.duplicated().sum():,} | Missing cells: {frame.isna().sum().sum():,}")
    quality_df = pd.DataFrame({"column": frame.columns, "type": frame.dtypes.astype(str).values, "missing": frame.isna().sum().values})
    st.dataframe(quality_df, hide_index=True, use_container_width=True)

with report_tab:
    st.download_button("Download full report (Markdown)", full_report, "05_finance_budget_report.md", "text/markdown")
    st.markdown(full_report)

with st.expander("Workshop exercises and chart guide"):
    st.markdown(
        "1. Identify the largest overspend and inspect its source records.\n"
        "2. Compare the first and second halves of the year.\n"
        "3. Add a cumulative spend line.\n"
        "4. Explain why averaging monthly utilization percentages can mislead."
    )
    st.write("Matplotlib teaches figure and axes control. Seaborn compares distributions and relationships. Plotly charts support hover, zoom, legend toggles and image download.")
