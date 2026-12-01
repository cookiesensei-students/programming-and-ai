"""Marketing Campaign Lab — simplified and commented version of app.py."""
from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd
import plotly.express as px
import seaborn as sns
import streamlit as st

st.set_page_config(page_title="Marketing Campaign Lab", page_icon=":bar_chart:", layout="wide")
st.title("Marketing Campaign Lab")
st.caption("Business Analytics Workshop | Currency: INR")
st.write("Compare reach, conversions and acquisition cost. Learn why campaign rates must use totals instead of averages of row percentages.")

# Business context, KPI formulas, and chart explanations used across the dashboard and report
CASE = (
    "A marketing team must allocate a limited advertising budget. A channel with many clicks may "
    "generate few purchases, while a high-return channel may operate at a very small scale."
)
DECISION = (
    "Choose which channel and campaign combinations to investigate for controlled budget experiments, "
    "balancing return, acquisition cost and conversion volume."
)
DATA_CONTEXT = (
    "One row is one channel/campaign observation for one day. There are 360 observations across "
    "90 days in January to March 2025. Revenue is attributed to campaigns; the data does not identify "
    "individual customers or prove incremental sales."
)

FORMULAS = [
    {"Measure": "Ad spend", "Calculation": "Sum of selected spend", "Business meaning": "The total advertising cost in INR."},
    {"Measure": "ROAS", "Calculation": "Total attributed revenue / total ad spend", "Business meaning": "INR of attributed sales per INR spent; a ratio of 3 means INR 3 revenue per INR 1 spend, not INR 3 profit."},
    {"Measure": "Cost per acquisition", "Calculation": "Total spend / total conversions", "Business meaning": "Advertising cost per attributed conversion. N/A when there are no conversions."},
    {"Measure": "Conversion rate", "Calculation": "Total conversions / total clicks x 100", "Business meaning": "Weighted by clicks. Averaging daily percentages can mislead."},
    {"Measure": "Click-through rate", "Calculation": "Total clicks / total impressions x 100", "Business meaning": "Engagement with the advertisement, not final business return."},
]

FIELD_GUIDE = {
    "date": "Observation date; one row per channel/campaign/day.",
    "channel": "Marketing channel receiving attributed results.",
    "campaign": "Campaign label within the channel.",
    "impressions": "Number of ad displays, not unique people.",
    "clicks": "Number of recorded ad clicks, not unique visitors.",
    "conversions": "Number of attributed conversions.",
    "spend": "Advertising expense in INR.",
    "revenue": "Attributed sales in INR; not profit or proven incremental revenue.",
}

VISUAL_GUIDE = [
    {
        "title": "Daily spend and attributed revenue",
        "purpose": "Compare the timing and scale of advertising cost and attributed sales.",
        "reading": "The x-axis is date and the y-axis is INR. The two lines sum all selected observations for each date.",
        "question": "Were high-revenue dates also high-spend dates?",
        "caution": "This is not a profit chart. Revenue may lag advertising, and attribution rules can assign sales that would have happened anyway.",
    },
    {
        "title": "Return per rupee by channel",
        "purpose": "Compare channel efficiency using weighted aggregate ROAS.",
        "reading": "Each bar is a channel. Its height is total attributed revenue divided by total spend. Hover shows spend, conversions and CTR.",
        "question": "Which selected channel reports the highest ROAS, and at what scale?",
        "caution": "A high ratio with little spend may not hold up when scaled.",
    },
    {
        "title": "Observation spend distribution",
        "purpose": "Understand budget concentration among daily observations.",
        "reading": "Each histogram bin counts observations with spend in an INR range.",
        "question": "Is spend spread evenly or concentrated in a few large daily observations?",
        "caution": "These are channel/campaign-day records, not separate customers or total company budgets.",
    },
    {
        "title": "Conversion distribution by channel",
        "purpose": "Compare the typical daily conversion count and its variability.",
        "reading": "The line inside each box is the median, the box spans the middle 50%, and points outside the whiskers are potential outliers.",
        "question": "Which channel brings more conversions per observation, and how consistent is it?",
        "caution": "Conversion counts depend on spend and traffic. A taller box does not automatically mean better efficiency.",
    },
    {
        "title": "Spend versus attributed revenue",
        "purpose": "Investigate individual campaign observations and their scale.",
        "reading": "Each bubble is one daily observation: x is spend, y is revenue, color is channel, and bubble size is conversions.",
        "question": "Which observations combine meaningful conversion volume with strong attributed revenue?",
        "caution": "A relationship between spend and revenue does not prove that extra spend will cause extra revenue.",
    },
]

RECOMMENDATIONS = [
    "Compare the ROAS leader with the conversion-volume leader before proposing a budget change.",
    "Run a bounded holdout or randomized budget experiment to test incrementality; define a spend limit and success metric in advance.",
    "Add contribution margin, repeat purchase value, attribution windows and conversion lag before setting an acquisition-cost target.",
]

LIMITATIONS = (
    "Campaign attribution is not causal evidence. The data has no customer deduplication, lifetime value, "
    "product margin, refunds or experiment assignment. A channel cannot be declared universally best from these observations."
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
DATA_FILE = Path(__file__).resolve().with_name("marketing_campaigns.csv")
required_columns = ["date", "channel", "campaign", "impressions", "clicks", "conversions", "spend", "revenue"]
numeric_columns = ["impressions", "clicks", "conversions", "spend", "revenue"]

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
all_channels = sorted(frame["channel"].unique())
all_campaigns = sorted(frame["campaign"].unique())

selected_channel = st.sidebar.multiselect("Channels", all_channels, default=all_channels, key="02_marketing_campaigns_channel")
selected_campaign = st.sidebar.multiselect("Campaigns", all_campaigns, default=all_campaigns, key="02_marketing_campaigns_campaign")

min_date = frame["date"].min().date()
max_date = frame["date"].max().date()
dates = st.sidebar.date_input("Date range", (min_date, max_date), min_value=min_date, max_value=max_date, key="02_marketing_campaigns_dates")

if len(dates) != 2:
    st.info("Choose both a start and an end date.")
    st.stop()

filtered = frame[
    frame["channel"].isin(selected_channel)
    & frame["campaign"].isin(selected_campaign)
    & frame["date"].dt.date.between(dates[0], dates[1])
].copy()

st.sidebar.caption(f"Showing {len(filtered):,} of {len(frame):,} rows")
if filtered.empty:
    st.info("No rows match these filters. Select at least one value or widen the date range.")
    st.stop()

# Sum totals first so ROAS, CPA, CTR, and conversion rate are properly weighted
spend = filtered["spend"].sum()
revenue = filtered["revenue"].sum()
impressions = filtered["impressions"].sum()
clicks = filtered["clicks"].sum()
conversions = filtered["conversions"].sum()

roas = ratio(revenue, spend)
cpa = ratio(spend, conversions) if conversions else None
conv_rate = ratio(conversions, clicks)
ctr = ratio(clicks, impressions)

# Top KPI cards
c1, c2, c3, c4 = st.columns(4)
c1.metric("Ad spend (INR)", f"{spend:,.0f}")
c2.metric("ROAS", f"{roas:.2f}x")
c3.metric("Cost per acquisition (INR)", f"{cpa:,.0f}" if cpa is not None else "N/A")
c4.metric("Conversion rate", f"{conv_rate:.1%}")
st.caption("One row is a channel/campaign observation for one day. ROAS = attributed revenue / spend; conversion rate = conversions / clicks. ROAS is not profit.")

with st.expander("KPI definitions and calculation rules"):
    st.dataframe(pd.DataFrame(FORMULAS), hide_index=True, use_container_width=True)
    st.caption("All cards, charts and findings use the same selected rows. Ratios use summed numerators and denominators.")

# Group by channel to find the efficiency (ROAS) leader and volume (conversions) leader
channel_summary = filtered.groupby("channel")[["spend", "revenue", "clicks", "impressions", "conversions"]].sum()
channel_summary["roas"] = channel_summary["revenue"] / channel_summary["spend"].replace(0, float("nan"))
best_channel = channel_summary["roas"].idxmax()
volume_channel = channel_summary["conversions"].idxmax()

cpa_text = (
    f"Total spend per conversion is INR {cpa:,.2f}. Product margin and customer lifetime value are needed to judge whether that cost is acceptable."
    if cpa is not None
    else "There are no selected conversions, so cost per acquisition is undefined."
)

insights = [
    ("What return does the selected activity report?", f"INR {spend:,.2f} of spend is associated with INR {revenue:,.2f} of attributed revenue: ROAS {roas:.2f}x. This is an attribution ratio, not profit."),
    ("How well does traffic convert?", f"The selected records contain {impressions:,} impressions, {clicks:,} clicks and {conversions:,} conversions. Weighted CTR is {ctr:.2%}; click-to-conversion rate is {conv_rate:.2%}."),
    ("Which channel leads reported efficiency?", f"{best_channel} reports ROAS {channel_summary.loc[best_channel, 'roas']:.2f}x on INR {channel_summary.loc[best_channel, 'spend']:,.2f} of spend. Review scale before reallocating budget."),
    ("Which channel brings most conversions?", f"{volume_channel} contributes {channel_summary.loc[volume_channel, 'conversions']:,.0f} conversions, or {ratio(channel_summary.loc[volume_channel, 'conversions'], conversions):.1%} of the total."),
    ("What is acquisition costing?", cpa_text),
    ("How variable is spending?", f"The median observation spends INR {filtered['spend'].median():,.2f}; the maximum spends INR {filtered['spend'].max():,.2f}."),
]

scope = (
    f"channel: {', '.join(sorted(filtered['channel'].unique()))}; "
    f"campaign: {', '.join(sorted(filtered['campaign'].unique()))}; "
    f"date: {filtered['date'].min():%Y-%m-%d} to {filtered['date'].max():%Y-%m-%d}; "
    f"Requested date window: {dates[0]} to {dates[1]} (inclusive)"
)

st.subheader("What the selected data answers")
for question, answer in insights[:3]:
    st.markdown(f"**{question}** {answer}")
st.caption(f"Analysis scope: {len(filtered):,} of {len(frame):,} source rows. {scope}")

# Build the downloadable Markdown report
kpi_table = "\n".join([
    f"| Ad spend (INR) | {spend:,.2f} |",
    f"| Attributed revenue (INR) | {revenue:,.2f} |",
    f"| ROAS | {roas:.2f}x |",
    f"| Cost per acquisition (INR) | {f'{cpa:,.2f}' if cpa is not None else 'N/A'} |",
    f"| Conversion rate | {conv_rate:.2%} |",
])
formula_table = "\n".join(f"| {f['Measure']} | {f['Calculation']} | {f['Business meaning']} |" for f in FORMULAS)
field_table = "\n".join(f"| `{k}` | {v} |" for k, v in FIELD_GUIDE.items())
qa_block = "\n\n".join(f"### {q}\n{a}" for q, a in insights)
visuals_block = "\n\n".join(
    f"### {g['title']}\n**Purpose:** {g['purpose']}\n\n**How to read:** {g['reading']}\n\n**Question answered:** {g['question']}\n\n**Caution:** {g['caution']}"
    for g in VISUAL_GUIDE
)
rec_block = "\n".join(f"{i}. {text}" for i, text in enumerate(RECOMMENDATIONS, 1))

full_report = f"""# 02 Marketing Campaigns - full analytical report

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
overview, explore, data_tab, report_tab = st.tabs(["Campaign dashboard", "Explore the data", "Data and quality", "Full report"])

with overview:
    daily = filtered.groupby("date", as_index=False)[["spend", "revenue"]].sum()
    fig_daily = px.line(daily, x="date", y=["spend", "revenue"], title="Daily spend and attributed revenue", labels={"value": "INR"})
    st.plotly_chart(fig_daily, use_container_width=True)
    explain_visual(VISUAL_GUIDE[0])

    channels = filtered.groupby("channel", as_index=False)[["impressions", "clicks", "conversions", "spend", "revenue"]].sum()
    channels["ROAS"] = channels["revenue"] / channels["spend"].replace(0, float("nan"))
    channels["CTR_pct"] = 100 * channels["clicks"] / channels["impressions"].replace(0, float("nan"))
    fig_roas = px.bar(channels, x="channel", y="ROAS", color="channel", title="Return per rupee spent", hover_data=["spend", "conversions", "CTR_pct"])
    st.plotly_chart(fig_roas, use_container_width=True)
    explain_visual(VISUAL_GUIDE[1])

    st.dataframe(channels.round(2), hide_index=True, use_container_width=True)
    st.caption("Compare counts alongside totals or rates, and use the data tab to inspect individual daily records.")

with explore:
    left, right = st.columns(2)

    # Daily spend histogram
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.hist(filtered["spend"], bins=20, color="#7c3aed", edgecolor="white")
    ax.set(title="Daily observation spend", xlabel="Spend (INR)", ylabel="Observations")
    left.pyplot(fig)
    plt.close(fig)
    explain_visual(VISUAL_GUIDE[2], left)

    # Conversions boxplot by channel
    fig, ax = plt.subplots(figsize=(7, 4))
    sns.boxplot(data=filtered, x="channel", y="conversions", ax=ax, color="#ddd6fe")
    ax.set_title("Conversion distribution by channel")
    right.pyplot(fig)
    plt.close(fig)
    explain_visual(VISUAL_GUIDE[3], right)

    # Spend vs revenue bubble chart
    fig_scatter = px.scatter(filtered, x="spend", y="revenue", color="channel", size="conversions", hover_data=["campaign", "date"], title="Spend versus revenue: hover to investigate")
    st.plotly_chart(fig_scatter, use_container_width=True)
    explain_visual(VISUAL_GUIDE[4])

with data_tab:
    st.subheader("Source field dictionary")
    st.dataframe(pd.DataFrame(FIELD_GUIDE.items(), columns=["Field", "Meaning and units"]), hide_index=True, use_container_width=True)

    st.subheader("Filtered records")
    st.write("These are the exact selected observations used for the KPIs and charts.")
    st.dataframe(filtered, hide_index=True, use_container_width=True)
    st.download_button("Download filtered CSV", filtered.to_csv(index=False), "filtered_marketing_campaigns.csv", "text/csv")

    st.subheader("Numeric summary")
    st.dataframe(filtered.select_dtypes(include="number").describe().round(2), use_container_width=True)

    st.subheader("Source data quality")
    st.write(f"Rows: {len(frame):,} | Exact duplicates: {frame.duplicated().sum():,} | Missing cells: {frame.isna().sum().sum():,}")
    quality_df = pd.DataFrame({"column": frame.columns, "type": frame.dtypes.astype(str).values, "missing": frame.isna().sum().values})
    st.dataframe(quality_df, hide_index=True, use_container_width=True)

with report_tab:
    st.download_button("Download full report (Markdown)", full_report, "02_marketing_campaigns_report.md", "text/markdown")
    st.markdown(full_report)

with st.expander("Workshop exercises and chart guide"):
    st.markdown(
        "1. Calculate click-through rate as total clicks / total impressions.\n"
        "2. Compare high-ROAS and high-volume channels.\n"
        "3. Add a budget recommendation and explain its assumptions.\n"
        "4. Investigate whether one unusually strong day changes your conclusion."
    )
    st.write("Matplotlib teaches figure and axes control. Seaborn compares distributions and relationships. Plotly charts support hover, zoom, legend toggles and image download.")
