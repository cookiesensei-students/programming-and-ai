"""Customer Churn Explorer — simplified and commented version of app.py."""
from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd
import plotly.express as px
import seaborn as sns
import streamlit as st

st.set_page_config(page_title="Customer Churn Explorer", page_icon=":bar_chart:", layout="wide")
st.title("Customer Churn Explorer")
st.caption("Business Analytics Workshop | Currency: INR")
st.write("Explore a customer snapshot and compare churn across contracts, tenure and satisfaction. This is descriptive analysis, not a prediction model.")

# Business context, KPI formulas, and chart explanations used across the dashboard and report
CASE = (
    "A subscription team wants to understand which customer groups show more churn. Overall "
    "churn hides differences in contract type, tenure, support experience and satisfaction."
)
DECISION = (
    "Prioritize customer research and retention experiments in clearly defined segments, while checking "
    "sample sizes and avoiding unsupported claims about what causes churn."
)
DATA_CONTEXT = (
    "One row is one customer in a single snapshot of 480 customers. churned is 1 for churned and "
    "0 for retained. There is no churn date or observation window, so this is not a monthly churn-rate dataset."
)

FORMULAS = [
    {"Measure": "Customers", "Calculation": "Count of selected rows", "Business meaning": "Each customer ID represents one customer."},
    {"Measure": "Snapshot churn rate", "Calculation": "Sum of churned / number of customers x 100", "Business meaning": "Share marked churned in this snapshot; not a monthly or annual rate."},
    {"Measure": "Average satisfaction", "Calculation": "Sum of satisfaction scores / customers", "Business meaning": "Mean score on a 1-10 scale; compare group sizes and distributions."},
    {"Measure": "Churned monthly fees", "Calculation": "Sum of monthly fee where churned = 1", "Business meaning": "Descriptive total of those customers' listed fees, not measured revenue loss or a forecast."},
]

FIELD_GUIDE = {
    "customer_id": "Customer identifier in a single snapshot.",
    "region": "Customer region.",
    "contract": "Contract category.",
    "tenure_months": "Recorded customer tenure in months.",
    "monthly_fee": "Monthly charge in INR; not lifetime revenue.",
    "support_tickets": "Recorded support ticket count; no common time window is supplied.",
    "satisfaction_score": "Satisfaction on a 1 to 10 scale; higher means more satisfied.",
    "churned": "1 identifies a churned customer, 0 a retained customer.",
}

VISUAL_GUIDE = [
    {
        "title": "Churn by contract",
        "purpose": "Compare the share churned in each contract group.",
        "reading": "The x-axis is contract type and the y-axis is percentage churned. Hover shows how many customers are in each group.",
        "question": "Which contract group has the highest observed churn proportion?",
        "caution": "Groups differ in size and characteristics. A contract association does not prove that changing a contract prevents churn.",
    },
    {
        "title": "Tenure and monthly fee",
        "purpose": "Locate customer segments in tenure and price space.",
        "reading": "Each point is a customer: x is tenure in months, y is monthly fee in INR, and color separates retained from churned.",
        "question": "Do churned and retained customers occupy visibly different parts of tenure and fee space?",
        "caution": "Points overlap, so visual density is approximate. This is descriptive, not a classifier.",
    },
    {
        "title": "Tenure distribution by churn status",
        "purpose": "Compare how long customers in each status have been subscribed.",
        "reading": "Both histograms share the same 12 bins from 0 to 60 months. Bar heights are customer counts.",
        "question": "Are many churned customers early or late in their subscription history?",
        "caution": "The larger retained group naturally has taller bars because it has more members. Compare medians too.",
    },
    {
        "title": "Satisfaction and churn",
        "purpose": "Compare the center and spread of satisfaction between groups.",
        "reading": "The line inside each box is the median satisfaction (1-10 scale) and the box spans the middle 50%.",
        "question": "Do churned customers report different satisfaction in this snapshot?",
        "caution": "Timing is unknown. Low satisfaction could come before or after churn.",
    },
    {
        "title": "Contract and region churn heatmap",
        "purpose": "Look beyond overall averages to combined segments.",
        "reading": "Rows are contracts, columns are regions, and each cell is the percentage churned on a fixed 0-100 scale.",
        "question": "Which contract-region combinations warrant investigation?",
        "caution": "Small cells can be unstable. Check the segment sample-size table in the Full report tab before comparing percentages.",
    },
]

RECOMMENDATIONS = [
    "Investigate the highest-churn contract group with interviews and support-history review before changing policy.",
    "Report customer counts with every subgroup percentage. Pool or investigate very small groups rather than ranking them.",
    "Collect observation dates, cancellation dates and pre-churn measurements; use a controlled retention experiment to test changes.",
]

LIMITATIONS = (
    "This single snapshot cannot estimate time-to-churn, monthly churn, customer lifetime value, causal "
    "drivers or individual future risk. No statistical significance test or predictive model is included."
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


# Load and validate the CSV next to this script (single snapshot, so no date column)
DATA_FILE = Path(__file__).resolve().with_name("customer_churn.csv")
required_columns = ["customer_id", "region", "contract", "tenure_months", "monthly_fee", "support_tickets", "satisfaction_score", "churned"]
numeric_columns = ["tenure_months", "monthly_fee", "support_tickets", "satisfaction_score", "churned"]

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

# Sidebar filters
st.sidebar.header("Filter the data")
all_regions = sorted(frame["region"].unique())
all_contracts = sorted(frame["contract"].unique())

selected_region = st.sidebar.multiselect("Regions", all_regions, default=all_regions, key="03_customer_churn_region")
selected_contract = st.sidebar.multiselect("Contracts", all_contracts, default=all_contracts, key="03_customer_churn_contract")

filtered = frame[
    frame["region"].isin(selected_region)
    & frame["contract"].isin(selected_contract)
].copy()

st.sidebar.caption(f"Showing {len(filtered):,} of {len(frame):,} rows")
if filtered.empty:
    st.info("No rows match these filters. Select at least one value.")
    st.stop()

# Map 0/1 churn flag to readable text labels for charts and summaries
filtered["status"] = filtered["churned"].map({0: "Retained", 1: "Churned"})
churned = int(filtered["churned"].sum())
churn_rate = filtered["churned"].mean()
avg_satisfaction = filtered["satisfaction_score"].mean()
churned_fees = filtered.loc[filtered["churned"] == 1, "monthly_fee"].sum()

# Top KPI cards
c1, c2, c3, c4 = st.columns(4)
c1.metric("Customers", f"{len(filtered):,}")
c2.metric("Snapshot churn rate", f"{churn_rate:.1%}")
c3.metric("Average satisfaction", f"{avg_satisfaction:.1f} / 10")
c4.metric("Churned monthly fees (INR)", f"{churned_fees:,.0f}")
st.caption("One row is one customer in a single snapshot. Churned fees are a descriptive total, not a forecast or recognized revenue.")

with st.expander("KPI definitions and calculation rules"):
    st.dataframe(pd.DataFrame(FORMULAS), hide_index=True, use_container_width=True)
    st.caption("All cards, charts and findings use the same selected rows.")

# Segment summaries for insights
contract_summary = filtered.groupby("contract").agg(customers=("churned", "size"), churn_rate=("churned", "mean"))
highest_contract = contract_summary["churn_rate"].idxmax()

status_summary = filtered.groupby("status").agg(
    customers=("churned", "size"),
    median_satisfaction=("satisfaction_score", "median"),
    median_tenure=("tenure_months", "median"),
)
status_details = "; ".join(
    f"{label}: {int(row['customers'])} customers, median satisfaction {row['median_satisfaction']:.1f}/10, median tenure {row['median_tenure']:.1f} months"
    for label, row in status_summary.iterrows()
)
segment_counts = filtered.groupby(["contract", "region"]).size()

insights = [
    ("How much churn is observed?", f"{churned:,} of {len(filtered):,} selected customers are marked churned, a snapshot share of {churn_rate:.2%}. No monthly rate is implied."),
    ("Which contract group has the highest share?", f"{highest_contract}: {contract_summary.loc[highest_contract, 'churn_rate']:.1%} among {contract_summary.loc[highest_contract, 'customers']:,.0f} customers. This identifies a segment for research, not a cause."),
    ("How do retained and churned groups compare?", f"{status_details}. If only one status is selected, no comparison between statuses is possible."),
    ("What monthly fees are associated with churned customers?", f"Their listed fees total INR {churned_fees:,.2f}. Without cancellation dates or billing history, this is not recognized lost revenue."),
    ("How reliable are the combined segments?", f"There are {len(segment_counts)} contract-region cells. The smallest has {int(segment_counts.min())} customers; {int((segment_counts < 20).sum())} cells have fewer than 20."),
    ("What has the dashboard answered?", "It describes where churn is concentrated and how tenure and satisfaction differ. It does not predict individual churn or prove a causal effect."),
]

scope = (
    f"region: {', '.join(sorted(filtered['region'].unique()))}; "
    f"contract: {', '.join(sorted(filtered['contract'].unique()))}"
)

st.subheader("What the selected data answers")
for question, answer in insights[:3]:
    st.markdown(f"**{question}** {answer}")
st.caption(f"Analysis scope: {len(filtered):,} of {len(frame):,} source rows. {scope}")

# Build the downloadable Markdown report
kpi_table = "\n".join([
    f"| Customers | {len(filtered)} |",
    f"| Churned customers | {churned} |",
    f"| Snapshot churn rate | {churn_rate:.2%} |",
    f"| Average satisfaction | {avg_satisfaction:.2f}/10 |",
])
formula_table = "\n".join(f"| {f['Measure']} | {f['Calculation']} | {f['Business meaning']} |" for f in FORMULAS)
field_table = "\n".join(f"| `{k}` | {v} |" for k, v in FIELD_GUIDE.items())
qa_block = "\n\n".join(f"### {q}\n{a}" for q, a in insights)
visuals_block = "\n\n".join(
    f"### {g['title']}\n**Purpose:** {g['purpose']}\n\n**How to read:** {g['reading']}\n\n**Question answered:** {g['question']}\n\n**Caution:** {g['caution']}"
    for g in VISUAL_GUIDE
)
rec_block = "\n".join(f"{i}. {text}" for i, text in enumerate(RECOMMENDATIONS, 1))

full_report = f"""# 03 Customer Churn - full analytical report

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
overview, explore, data_tab, report_tab = st.tabs(["Retention dashboard", "Explore the data", "Data and quality", "Full report"])

with overview:
    contracts = filtered.groupby("contract", as_index=False).agg(customers=("churned", "size"), churn_rate=("churned", "mean"))
    contracts["churn_pct"] = 100 * contracts["churn_rate"]
    fig_contract = px.bar(contracts, x="contract", y="churn_pct", color="contract", hover_data=["customers"], title="Churn by contract", labels={"churn_pct": "Customers churned (%)"})
    st.plotly_chart(fig_contract, use_container_width=True)
    explain_visual(VISUAL_GUIDE[0])

    fig_scatter = px.scatter(filtered, x="tenure_months", y="monthly_fee", color="status", hover_data=["customer_id", "contract", "satisfaction_score"], opacity=0.65, title="Tenure and monthly fee")
    st.plotly_chart(fig_scatter, use_container_width=True)
    explain_visual(VISUAL_GUIDE[1])

    st.dataframe(contracts[["contract", "customers", "churn_pct"]].round(2), hide_index=True, use_container_width=True)
    st.caption("Compare customer counts alongside percentages, and use the data tab to inspect individual customers.")

with explore:
    left, right = st.columns(2)

    # Overlaid tenure histogram by status
    fig, ax = plt.subplots(figsize=(7, 4))
    for status, group in filtered.groupby("status"):
        ax.hist(group["tenure_months"], bins=12, range=(0, 60), alpha=0.6, label=status)
    ax.set(title="Customer tenure distribution", xlabel="Tenure (months)", ylabel="Customers")
    ax.legend()
    left.pyplot(fig)
    plt.close(fig)
    explain_visual(VISUAL_GUIDE[2], left)

    # Satisfaction boxplot
    fig, ax = plt.subplots(figsize=(7, 4))
    sns.boxplot(data=filtered, x="status", y="satisfaction_score", ax=ax, color="#a5f3fc")
    ax.set_title("Satisfaction and churn")
    right.pyplot(fig)
    plt.close(fig)
    explain_visual(VISUAL_GUIDE[3], right)

    # Contract x Region churn heatmap
    segments = filtered.pivot_table(index="contract", columns="region", values="churned", aggfunc="mean") * 100
    fig, ax = plt.subplots(figsize=(9, 4))
    sns.heatmap(segments, annot=True, fmt=".1f", cmap="YlOrRd", vmin=0, vmax=100, ax=ax)
    ax.set_title("Churn percentage by contract and region")
    st.pyplot(fig)
    plt.close(fig)
    explain_visual(VISUAL_GUIDE[4])

with data_tab:
    st.subheader("Source field dictionary")
    st.dataframe(pd.DataFrame(FIELD_GUIDE.items(), columns=["Field", "Meaning and units"]), hide_index=True, use_container_width=True)

    st.subheader("Filtered records")
    st.write("These are the exact selected customers used for the KPIs and charts.")
    st.dataframe(filtered, hide_index=True, use_container_width=True)
    st.download_button("Download filtered CSV", filtered.to_csv(index=False), "filtered_customer_churn.csv", "text/csv")

    st.subheader("Numeric summary")
    st.dataframe(filtered.select_dtypes(include="number").describe().round(2), use_container_width=True)

    st.subheader("Source data quality")
    st.write(f"Rows: {len(frame):,} | Exact duplicates: {frame.duplicated().sum():,} | Missing cells: {frame.isna().sum().sum():,}")
    quality_df = pd.DataFrame({"column": frame.columns, "type": frame.dtypes.astype(str).values, "missing": frame.isna().sum().values})
    st.dataframe(quality_df, hide_index=True, use_container_width=True)

with report_tab:
    st.download_button("Download full report (Markdown)", full_report, "03_customer_churn_report.md", "text/markdown")
    st.markdown(full_report)
    st.subheader("Contract and region sample sizes")
    st.dataframe(segment_counts.rename("customers").reset_index(), hide_index=True, use_container_width=True)

with st.expander("Workshop exercises and chart guide"):
    st.markdown(
        "1. Compare contract groups and report their sample sizes.\n"
        "2. Add a support-ticket filter.\n"
        "3. Compare the median satisfaction of retained and churned customers.\n"
        "4. Explain why this snapshot cannot prove that contract type causes churn."
    )
    st.write("Matplotlib teaches figure and axes control. Seaborn compares distributions and relationships. Plotly charts support hover, zoom, legend toggles and image download.")
