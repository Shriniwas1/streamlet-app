"""Marketing ROI & Budget Optimization Dashboard.

Run from this folder:

    streamlit run app.py
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

REQUIRED_COLUMNS = ["Channel", "Spend", "Impressions", "Clicks", "Conversions", "Revenue"]

CHANNEL_COLORS = {
    "Google Ads": "#2563EB",
    "Facebook Ads": "#7C3AED",
    "Instagram Ads": "#DB2777",
    "Email Marketing": "#0F766E",
    "LinkedIn Ads": "#EA580C",
}
FALLBACK_COLORS = ["#0891B2", "#CA8A04", "#4F46E5", "#BE123C", "#65A30D", "#0369A1"]

# Base ROAS is the revenue multiple each channel is built around.
# LinkedIn is intentionally below 1 so the dashboard has one unprofitable channel.
PROFILES = [
    {
        "channel": "Google Ads",
        "spend": (6000, 14000),
        "roas": 2.80,
        "ctr": 0.045,
        "cvr": 0.050,
        "aov": 110,
        "campaigns": [
            "Brand search",
            "Non-brand search",
            "Competitor terms",
            "Performance Max",
            "Shopping",
            "YouTube",
            "Remarketing",
            "Display prospecting",
        ],
    },
    {
        "channel": "Facebook Ads",
        "spend": (4000, 9000),
        "roas": 2.10,
        "ctr": 0.015,
        "cvr": 0.035,
        "aov": 90,
        "campaigns": [
            "Prospecting — lookalikes",
            "Prospecting — interests",
            "Retargeting site visitors",
            "Retargeting engagers",
            "Lead form campaign",
            "Catalog sales",
            "Seasonal promo",
        ],
    },
    {
        "channel": "Instagram Ads",
        "spend": (3500, 8000),
        "roas": 1.55,
        "ctr": 0.010,
        "cvr": 0.025,
        "aov": 80,
        "campaigns": [
            "Stories awareness",
            "Reels traffic",
            "Feed conversions",
            "Influencer whitelisting",
            "Product launch",
            "Retargeting viewers",
            "Collection ads",
        ],
    },
    {
        "channel": "Email Marketing",
        "spend": (1200, 2800),
        "roas": 4.60,
        "ctr": 0.040,
        "cvr": 0.090,
        "aov": 65,
        "campaigns": [
            "Welcome series",
            "Monthly newsletter",
            "Abandoned cart",
            "Win-back",
            "Product launch",
            "Referral invite",
        ],
    },
    {
        "channel": "LinkedIn Ads",
        "spend": (4500, 9000),
        "roas": 0.82,
        "ctr": 0.007,
        "cvr": 0.020,
        "aov": 240,
        "campaigns": [
            "Sponsored content",
            "Lead gen forms",
            "Job title targeting",
            "Industry targeting",
            "Webinar promotion",
            "Account list",
        ],
    },
]


def generate_sample_data(seed: int = 42) -> pd.DataFrame:
    """Build a coherent campaign table: spend drives a funnel and revenue."""
    rng = np.random.default_rng(seed)
    rows: list[dict] = []

    for profile in PROFILES:
        for name in profile["campaigns"]:
            spend = round(float(rng.uniform(*profile["spend"])), 2)
            roas = profile["roas"] * float(rng.uniform(0.92, 1.08))
            aov = round(profile["aov"] * float(rng.uniform(0.92, 1.08)), 2)
            revenue_target = spend * roas
            conversions = max(1, int(round(revenue_target / aov)))
            revenue = round(conversions * aov, 2)

            cvr = float(np.clip(profile["cvr"] * rng.uniform(0.9, 1.1), 0.005, 0.5))
            ctr = float(np.clip(profile["ctr"] * rng.uniform(0.9, 1.1), 0.001, 0.3))
            clicks = max(conversions, int(round(conversions / cvr)))
            impressions = max(clicks, int(round(clicks / ctr)))

            rows.append(
                {
                    "Channel": profile["channel"],
                    "Campaign": name,
                    "Spend": spend,
                    "Impressions": impressions,
                    "Clicks": clicks,
                    "Conversions": conversions,
                    "Revenue": revenue,
                }
            )

    return pd.DataFrame(rows)


def prepare_campaigns(df: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Validate an uploaded or generated table and drop unusable rows."""
    renamed = df.rename(
        columns={
            column: {name.lower(): name for name in REQUIRED_COLUMNS + ["Campaign"]}.get(
                str(column).strip().lower(), str(column).strip()
            )
            for column in df.columns
        }
    )
    missing = [column for column in REQUIRED_COLUMNS if column not in renamed.columns]
    if missing:
        raise ValueError(
            "The file is missing required columns: "
            + ", ".join(missing)
            + ". Expected columns are Channel, Spend, Impressions, Clicks, Conversions, and Revenue."
        )

    out = renamed[REQUIRED_COLUMNS + (["Campaign"] if "Campaign" in renamed.columns else [])].copy()
    out["Channel"] = out["Channel"].astype("string").str.strip()
    for column in REQUIRED_COLUMNS[1:]:
        out[column] = pd.to_numeric(out[column], errors="coerce")

    before = len(out)
    out = out.dropna(subset=REQUIRED_COLUMNS)
    out = out[out["Channel"].ne("")]
    numeric_ok = out[REQUIRED_COLUMNS[1:]].ge(0).all(axis=1) & out["Spend"].gt(0)
    out = out.loc[numeric_ok].copy()
    dropped = before - len(out)
    if out.empty:
        raise ValueError(
            "No usable rows. Each row needs a channel and a spend amount greater than zero."
        )

    for column in ["Impressions", "Clicks", "Conversions"]:
        out[column] = out[column].round().astype(int)
    out["Spend"] = out["Spend"].astype(float)
    out["Revenue"] = out["Revenue"].astype(float)

    if "Campaign" not in out.columns:
        out["Campaign"] = pd.Series(pd.NA, index=out.index, dtype="string")
    else:
        out["Campaign"] = out["Campaign"].astype("string").str.strip()

    generated = out["Channel"] + " " + (out.groupby("Channel").cumcount() + 1).astype(str)
    missing_name = out["Campaign"].isna() | out["Campaign"].eq("")
    out.loc[missing_name, "Campaign"] = generated[missing_name]
    out["Campaign"] = out["Campaign"].astype(str)
    out["Channel"] = out["Channel"].astype(str)
    return out.reset_index(drop=True), dropped


def channel_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate campaigns and compute ROI from channel totals."""
    summary = (
        df.groupby("Channel", as_index=False)
        .agg(
            Campaigns=("Campaign", "nunique"),
            Spend=("Spend", "sum"),
            Impressions=("Impressions", "sum"),
            Clicks=("Clicks", "sum"),
            Conversions=("Conversions", "sum"),
            Revenue=("Revenue", "sum"),
        )
    )
    summary["Profit"] = summary["Revenue"] - summary["Spend"]
    summary["ROI"] = summary["Profit"] / summary["Spend"] * 100
    summary["Revenue per $1"] = summary["Revenue"] / summary["Spend"]
    summary["CTR"] = np.where(
        summary["Impressions"] > 0, summary["Clicks"] / summary["Impressions"], np.nan
    )
    summary["Conversion rate"] = np.where(
        summary["Clicks"] > 0, summary["Conversions"] / summary["Clicks"], np.nan
    )
    summary["CPA"] = np.where(
        summary["Conversions"] > 0, summary["Spend"] / summary["Conversions"], np.nan
    )
    return summary.sort_values("ROI", ascending=False).reset_index(drop=True)


def allocate_budget(summary: pd.DataFrame, budget: float, min_share_pct: float) -> pd.DataFrame:
    """Split ``budget`` across channels.

    Each channel receives a minimum share. The remaining money is split in
    proportion to positive ROI. Channels with zero or negative ROI receive
    only the minimum share. When every ROI is non-positive, the remainder
    is split evenly.
    """
    plan = summary.copy()
    count = len(plan)
    budget = float(budget)
    min_share = min(max(float(min_share_pct), 0.0) / 100.0, 1.0 / count)
    floor = budget * min_share
    remainder = budget - floor * count

    scores = plan["ROI"].clip(lower=0).to_numpy(dtype=float)
    if scores.sum() <= 0:
        weights = np.full(count, 1.0 / count)
    else:
        weights = scores / scores.sum()

    raw = floor + remainder * weights
    allocation = np.round(raw, 2)
    largest = int(np.argmax(raw))
    allocation[largest] = round(float(allocation[largest] + (budget - allocation.sum())), 2)

    plan["Recommended budget"] = allocation
    plan["Recommended share"] = plan["Recommended budget"] / budget
    plan["Historical share"] = plan["Spend"] / plan["Spend"].sum()
    plan["Projected revenue"] = plan["Recommended budget"] * plan["Revenue per $1"]
    plan["Historical mix revenue"] = budget * plan["Historical share"] * plan["Revenue per $1"]
    return plan


def channel_options(df: pd.DataFrame) -> list[str]:
    present = set(df["Channel"])
    ordered = [channel for channel in CHANNEL_COLORS if channel in present]
    ordered.extend(channel for channel in dict.fromkeys(df["Channel"]) if channel not in ordered)
    return ordered


def color_map(channels: list[str]) -> dict[str, str]:
    mapping = dict(CHANNEL_COLORS)
    unknown = [channel for channel in channels if channel not in mapping]
    for index, channel in enumerate(unknown):
        mapping[channel] = FALLBACK_COLORS[index % len(FALLBACK_COLORS)]
    return mapping


def money(value: float, decimals: int = 0) -> str:
    sign = "-" if value < 0 else ""
    return f"{sign}${abs(value):,.{decimals}f}"


def money_md(value: float, decimals: int = 0) -> str:
    """Currency for Markdown text. Streamlit treats bare $...$ as math."""
    return money(value, decimals).replace("$", r"\$")


def style_chart(fig: go.Figure, height: int = 420) -> go.Figure:
    fig.update_layout(
        height=height,
        margin=dict(l=8, r=8, t=36, b=8),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Segoe UI, sans-serif", size=13, color="#142033"),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, title_text=""),
        hoverlabel=dict(font_size=13),
    )
    return fig


def spend_revenue_chart(summary: pd.DataFrame) -> go.Figure:
    fig = go.Figure()
    fig.add_bar(
        name="Spend",
        x=summary["Channel"],
        y=summary["Spend"],
        marker_color="#94A3B8",
        hovertemplate="%{x}<br>Spend: $%{y:,.0f}<extra></extra>",
    )
    fig.add_bar(
        name="Revenue",
        x=summary["Channel"],
        y=summary["Revenue"],
        marker_color="#1D4ED8",
        hovertemplate="%{x}<br>Revenue: $%{y:,.0f}<extra></extra>",
    )
    fig.update_layout(barmode="group", bargap=0.28, bargroupgap=0.08)
    fig.update_yaxes(tickprefix="$", tickformat=",", gridcolor="#E6E8EE", title="")
    fig.update_xaxes(showgrid=False)
    return style_chart(fig)


def conversions_chart(summary: pd.DataFrame, colors: dict[str, str]) -> go.Figure:
    fig = go.Figure(
        go.Bar(
            x=summary["Channel"],
            y=summary["Conversions"],
            marker_color=[colors[channel] for channel in summary["Channel"]],
            hovertemplate="%{x}<br>%{y:,.0f} conversions<extra></extra>",
        )
    )
    fig.update_yaxes(tickformat=",", gridcolor="#E6E8EE", title="")
    fig.update_xaxes(showgrid=False)
    return style_chart(fig)


def roi_chart(summary: pd.DataFrame, colors: dict[str, str]) -> go.Figure:
    ordered = summary.sort_values("ROI", ascending=True)
    minimum = float(ordered["ROI"].min())
    maximum = float(ordered["ROI"].max())
    pad = max(abs(minimum), abs(maximum), 1) * 0.2
    fig = go.Figure(
        go.Bar(
            x=ordered["ROI"],
            y=ordered["Channel"],
            orientation="h",
            marker_color=[colors[channel] for channel in ordered["Channel"]],
            text=[f"{value:,.1f}%" for value in ordered["ROI"]],
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{y}<br>ROI: %{x:,.1f}%<extra></extra>",
        )
    )
    fig.add_vline(x=0, line_width=1, line_dash="dot", line_color="#94A3B8")
    fig.update_xaxes(range=[min(0, minimum) - pad * 0.25, max(0, maximum) + pad], ticksuffix="%")
    fig.update_yaxes(showgrid=False)
    fig.update_layout(margin=dict(l=8, r=64, t=12, b=8))
    return style_chart(fig, height=380)


def comparison_chart(plan: pd.DataFrame, budget: float) -> go.Figure:
    historical = budget * plan["Historical share"]
    fig = go.Figure()
    fig.add_bar(
        name="Historical mix",
        x=plan["Channel"],
        y=historical,
        marker_color="#94A3B8",
        hovertemplate="%{x}<br>Historical mix: $%{y:,.0f}<extra></extra>",
    )
    fig.add_bar(
        name="Recommended",
        x=plan["Channel"],
        y=plan["Recommended budget"],
        marker_color="#0F766E",
        hovertemplate="%{x}<br>Recommended: $%{y:,.0f}<extra></extra>",
    )
    fig.update_layout(barmode="group", bargap=0.28, bargroupgap=0.08)
    fig.update_yaxes(tickprefix="$", tickformat=",", gridcolor="#E6E8EE")
    fig.update_xaxes(showgrid=False)
    return style_chart(fig)


def allocation_chart(plan: pd.DataFrame, colors: dict[str, str]) -> go.Figure:
    fig = go.Figure(
        go.Pie(
            labels=plan["Channel"],
            values=plan["Recommended budget"],
            hole=0.58,
            sort=False,
            marker_colors=[colors[channel] for channel in plan["Channel"]],
            textinfo="percent",
            hovertemplate="%{label}<br>$%{value:,.0f}<br>%{percent}<extra></extra>",
        )
    )
    fig.update_layout(showlegend=True, margin=dict(l=8, r=8, t=36, b=8))
    return style_chart(fig, height=420)


def apply_theme() -> None:
    st.markdown(
        """
        <style>
          .block-container { padding-top: 1.4rem; padding-bottom: 2.5rem; max-width: 1180px; }
          [data-testid="stMetric"] {
            background: #ffffff;
            border: 1px solid #e6eaf0;
            border-radius: 14px;
            padding: 0.85rem 1rem 0.7rem 1rem;
          }
          [data-testid="stMetricValue"] { font-variant-numeric: tabular-nums; }
          h1, h2, h3 { letter-spacing: -0.02em; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def performance_table(summary: pd.DataFrame) -> None:
    table = summary[
        [
            "Channel",
            "Campaigns",
            "Spend",
            "Impressions",
            "Clicks",
            "CTR",
            "Conversions",
            "Conversion rate",
            "CPA",
            "Revenue",
            "Profit",
            "ROI",
        ]
    ]
    st.dataframe(
        table,
        hide_index=True,
        use_container_width=True,
        column_config={
            "Campaigns": st.column_config.NumberColumn(format="%d"),
            "Spend": st.column_config.NumberColumn(format="$%.0f"),
            "Impressions": st.column_config.NumberColumn(format="%d"),
            "Clicks": st.column_config.NumberColumn(format="%d"),
            "CTR": st.column_config.NumberColumn(format="percent"),
            "Conversions": st.column_config.NumberColumn(format="%d"),
            "Conversion rate": st.column_config.NumberColumn("Conv. rate", format="percent"),
            "CPA": st.column_config.NumberColumn(format="$%.2f"),
            "Revenue": st.column_config.NumberColumn(format="$%.0f"),
            "Profit": st.column_config.NumberColumn(format="$%.0f"),
            "ROI": st.column_config.NumberColumn(format="%.1f%%"),
        },
    )


def budget_table(plan: pd.DataFrame) -> None:
    table = plan[
        [
            "Channel",
            "ROI",
            "Revenue per $1",
            "Historical share",
            "Recommended share",
            "Recommended budget",
            "Projected revenue",
        ]
    ]
    st.dataframe(
        table,
        hide_index=True,
        use_container_width=True,
        column_config={
            "ROI": st.column_config.NumberColumn(format="%.1f%%"),
            "Revenue per $1": st.column_config.NumberColumn(format="$%.2f"),
            "Historical share": st.column_config.NumberColumn(format="percent"),
            "Recommended share": st.column_config.NumberColumn(format="percent"),
            "Recommended budget": st.column_config.NumberColumn(format="$%.0f"),
            "Projected revenue": st.column_config.NumberColumn(format="$%.0f"),
        },
    )


def render_extremes(summary: pd.DataFrame) -> None:
    best = summary.iloc[0]
    worst = summary.iloc[-1]
    columns = st.columns(2 if len(summary) > 1 else 1)
    cards = [(columns[0], "Highest ROI", best)]
    if len(summary) > 1:
        cards.append((columns[1], "Lowest ROI", worst))
    for column, label, row in cards:
        with column:
            with st.container(border=True):
                st.caption(label)
                st.subheader(row["Channel"])
                st.markdown(
                    f"**{row['ROI']:.1f}% ROI** · {money_md(row['Profit'])} profit "
                    f"on {money_md(row['Spend'])} spend"
                )


def main() -> None:
    st.set_page_config(
        page_title="Marketing ROI Dashboard",
        page_icon="📈",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    apply_theme()

    st.markdown(
        """
        <p style="letter-spacing:.08em;text-transform:uppercase;color:#5B6B7C;
        font-size:.75rem;margin:0;">Marketing analytics</p>
        <h1 style="margin:.15rem 0 .4rem 0;">ROI &amp; Budget Optimization</h1>
        <p style="color:#3D4C5C;max-width:48rem;margin:0 0 1rem 0;">
        Compare what each channel costs and what it returns, then split a budget
        toward the channels that have earned more per dollar.
        </p>
        """,
        unsafe_allow_html=True,
    )

    sample = generate_sample_data()
    st.sidebar.header("Controls")
    source = st.sidebar.radio("Data", ["Sample dataset", "Upload CSV"], index=0)
    st.sidebar.download_button(
        "Download sample CSV",
        sample.to_csv(index=False).encode("utf-8"),
        "marketing_campaigns.csv",
        "text/csv",
        help="Use this file to see the expected columns, then upload an edited copy.",
    )

    uploaded = None
    if source == "Upload CSV":
        uploaded = st.sidebar.file_uploader("Campaign CSV", type=["csv"])

    if uploaded is not None:
        try:
            campaigns, dropped = prepare_campaigns(pd.read_csv(uploaded))
        except ValueError as error:
            st.error(str(error))
            st.stop()
        except (pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError):
            st.error("The file could not be read. Save it as a CSV and try again.")
            st.stop()
        data_label = "Uploaded file"
    else:
        campaigns, dropped = prepare_campaigns(sample)
        data_label = "Sample dataset"
        if source == "Upload CSV":
            st.info("Upload a CSV when you are ready. The sample dataset is shown until then.")

    if dropped:
        st.warning(f"Skipped {dropped} row{'s' if dropped != 1 else ''} with missing values, blank channels, or spend of zero.")

    options = channel_options(campaigns)
    option_key = tuple(options)
    if st.session_state.get("_channel_options") != option_key:
        st.session_state._channel_options = option_key
        st.session_state.channels = list(options)

    selected = st.sidebar.multiselect("Marketing channels", options, key="channels")
    filtered = campaigns[campaigns["Channel"].isin(selected)].copy()
    channel_count = int(filtered["Channel"].nunique()) if not filtered.empty else 0
    max_min_share = int(100 / channel_count) if channel_count else 0

    spend_now = float(filtered["Spend"].sum()) if not filtered.empty else 0.0
    budget = st.sidebar.number_input(
        "Total marketing budget",
        min_value=1000,
        max_value=10_000_000,
        value=100_000,
        step=1000,
        help="The recommendation splits this amount across the selected channels.",
    )
    st.sidebar.caption(f"Selected channels spent {money(spend_now)} in this dataset.")

    if max_min_share <= 0:
        min_share = 0
        if channel_count > 100:
            st.sidebar.caption("Minimum share is 0% because more than 100 channels are selected.")
    else:
        if "min_share" not in st.session_state:
            st.session_state.min_share = min(5, max_min_share)
        else:
            st.session_state.min_share = int(min(max(st.session_state.min_share, 0), max_min_share))
        min_share = st.sidebar.slider(
            "Minimum share per channel (%)",
            min_value=0,
            max_value=max_min_share,
            key="min_share",
            help=(
                "Every selected channel receives at least this share. "
                "The rest is split in proportion to positive ROI. "
                "At 0%, a channel with negative ROI receives no budget."
            ),
        )

    if data_label == "Sample dataset":
        st.sidebar.caption("Sample numbers are synthetic. They are for learning, not a live ad account.")

    if channel_count == 0:
        st.warning("Select at least one marketing channel to see results.")
        st.stop()

    summary = channel_summary(filtered)
    colors = color_map(list(summary["Channel"]))
    plan = allocate_budget(summary, float(budget), float(min_share))
    total_spend = float(filtered["Spend"].sum())
    total_revenue = float(filtered["Revenue"].sum())
    total_conversions = int(filtered["Conversions"].sum())
    profit = total_revenue - total_spend
    overall_roi = profit / total_spend * 100
    projected = float(plan["Projected revenue"].sum())
    historical_projection = float(plan["Historical mix revenue"].sum())
    lift = projected - historical_projection
    lift_pct = (lift / historical_projection * 100) if historical_projection else 0.0

    metric_cols = st.columns(4)
    metric_cols[0].metric("Total spend", money(total_spend))
    metric_cols[1].metric("Total revenue", money(total_revenue))
    metric_cols[2].metric("Conversions", f"{total_conversions:,}")
    metric_cols[3].metric("Overall ROI", f"{overall_roi:.1f}%")
    st.caption(
        f"{data_label} · {len(filtered):,} campaigns · {channel_count} channels. "
        f"Profit is {money_md(profit)}. "
        f"Overall ROI = (({money_md(total_revenue)} − {money_md(total_spend)}) / {money_md(total_spend)}) × 100 "
        f"= {overall_roi:.1f}%."
    )

    st.subheader("Channel performance")
    st.caption("Revenue above spend means the channel contributed more than it cost.")
    left, right = st.columns(2)
    with left:
        st.markdown("**Spend and revenue**")
        st.plotly_chart(spend_revenue_chart(summary), use_container_width=True)
    with right:
        st.markdown("**Conversions**")
        st.plotly_chart(conversions_chart(summary, colors), use_container_width=True)

    st.subheader("ROI analysis")
    st.caption("ROI = ((Revenue − Spend) / Spend) × 100, calculated from each channel's totals.")
    render_extremes(summary)
    st.plotly_chart(roi_chart(summary, colors), use_container_width=True)
    performance_table(summary)

    with st.expander("How ROI is calculated"):
        st.markdown(
            """
            ROI uses channel totals, so one strong campaign cannot hide a weak one:

            **ROI = ((Revenue − Spend) / Spend) × 100**

            A result of 100% means the channel returned its spend plus the same amount again.
            A result below 0% means revenue did not cover spend.

            **Revenue per $1** is Revenue ÷ Spend. ROI is that multiple, minus 1, times 100.
            CTR is clicks ÷ impressions. Conversion rate is conversions ÷ clicks.
            CPA is spend ÷ conversions.
            """
        )

    st.subheader("Budget optimization")
    st.caption(
        "Each selected channel keeps its minimum share. The remaining budget is split "
        "in proportion to positive ROI, so a channel below break-even keeps only the minimum."
    )
    projection_cols = st.columns(3)
    projection_cols[0].metric("Budget to allocate", money(budget))
    projection_cols[1].metric("Projected revenue", money(projected))
    projection_cols[2].metric("Vs historical mix", money(lift), delta=f"{lift_pct:.1f}%")
    st.caption(
        "If each channel keeps earning its historical revenue per dollar, "
        f"the recommended mix projects to {money_md(projected)}. "
        f"The same budget in today's spend shares projects to {money_md(historical_projection)}."
    )

    chart_left, chart_right = st.columns((1.35, 1))
    with chart_left:
        st.markdown("**Historical mix vs recommended**")
        st.plotly_chart(comparison_chart(plan, float(budget)), use_container_width=True)
    with chart_right:
        st.markdown("**Recommended share**")
        st.plotly_chart(allocation_chart(plan, colors), use_container_width=True)

    budget_table(plan)
    export = plan[
        ["Channel", "ROI", "Historical share", "Recommended share", "Recommended budget", "Projected revenue"]
    ]
    st.download_button(
        "Download allocation CSV",
        export.to_csv(index=False).encode("utf-8"),
        "budget_allocation.csv",
        "text/csv",
    )

    with st.expander("How the recommendation is calculated"):
        st.markdown(
            f"""
            1. Reserve the minimum share for every selected channel
               ({min_share:.0f}% each, {money_md(budget * min_share / 100)} here).
            2. Give the remaining {money_md(budget * (1 - channel_count * min_share / 100))}
               to channels with a positive ROI, in proportion to that ROI.
            3. A channel with ROI at or below 0% receives only the reserved minimum.
               With the minimum at 0%, it receives nothing.
            4. Projected revenue multiplies the new budget by historical revenue per dollar.
               It is a planning estimate from this dataset.

            The comparison rescales today's spend shares to the same {money_md(budget)} budget,
            so the chart compares the mix itself.
            """
        )

    with st.expander("Campaign rows"):
        st.dataframe(
            filtered.sort_values(["Channel", "Campaign"]),
            hide_index=True,
            use_container_width=True,
            column_config={
                "Spend": st.column_config.NumberColumn(format="$%.0f"),
                "Impressions": st.column_config.NumberColumn(format="%d"),
                "Clicks": st.column_config.NumberColumn(format="%d"),
                "Conversions": st.column_config.NumberColumn(format="%d"),
                "Revenue": st.column_config.NumberColumn(format="$%.0f"),
            },
        )


if __name__ == "__main__":
    main()
