"""Marketing ROI & Budget Optimization Dashboard.

Run from this folder:

    streamlit run app.py
"""

from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import streamlit as st
from matplotlib.ticker import FuncFormatter, PercentFormatter

# Data validation and chart options are kept as constants so UI and checks use
# the same canonical names.
REQUIRED_COLUMNS = ["Channel", "Spend", "Impressions", "Clicks", "Conversions", "Revenue"]

CHANNEL_COLORS = {
    "Google Ads": "#2563EB",
    "Facebook Ads": "#7C3AED",
    "Instagram Ads": "#DB2777",
    "Email Marketing": "#0F766E",
    "LinkedIn Ads": "#EA580C",
}
FALLBACK_COLORS = ["#0891B2", "#CA8A04", "#4F46E5", "#BE123C", "#65A30D", "#0369A1"]
CHART_METRICS = [
    "Conversions",
    "Spend",
    "Revenue",
    "Profit",
    "ROI",
    "CTR",
    "Conversion rate",
    "CPA",
    "Revenue per $1",
]
CHART_VIEWS = ["Vertical bars", "Horizontal bars", "Line"]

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
    """Build a deterministic campaign table: spend drives the funnel and revenue."""
    # A NumPy generator makes regenerated sample data reproducible.
    rng = np.random.default_rng(seed)
    rows: list[dict] = []

    # Create several campaigns for every sample channel profile.
    for profile in PROFILES:
        for name in profile["campaigns"]:
            # Randomize each campaign while keeping it within its channel profile.
            spend = round(float(rng.uniform(*profile["spend"])), 2)
            roas = profile["roas"] * float(rng.uniform(0.92, 1.08))
            aov = round(profile["aov"] * float(rng.uniform(0.92, 1.08)), 2)
            revenue_target = spend * roas
            conversions = max(1, int(round(revenue_target / aov)))
            revenue = round(conversions * aov, 2)

            # Derive funnel counts from channel CTR and conversion-rate profiles.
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
    """Normalize, validate, and clean an uploaded or generated campaign table."""
    # Normalize column names before locating required fields.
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

    # Preserve only the fields used by calculations and the dashboard.
    out = renamed[REQUIRED_COLUMNS + (["Campaign"] if "Campaign" in renamed.columns else [])].copy()
    out["Channel"] = out["Channel"].astype("string").str.strip()
    # Convert numeric text into numbers; invalid values become missing data.
    for column in REQUIRED_COLUMNS[1:]:
        out[column] = pd.to_numeric(out[column], errors="coerce")

    # Remove missing, unnamed, negative, or invalid-spend rows and report the count.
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

    # Generate campaign labels when the optional Campaign column is absent or blank.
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
    """Aggregate campaigns by channel and calculate all display metrics."""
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
    """Return available channels in preferred sample order, then alphabetic discovery order."""
    present = set(df["Channel"])
    ordered = [channel for channel in CHANNEL_COLORS if channel in present]
    ordered.extend(channel for channel in dict.fromkeys(df["Channel"]) if channel not in ordered)
    return ordered


def color_map(channels: list[str]) -> dict[str, str]:
    """Map each channel to a stable chart color, with fallbacks for new names."""
    mapping = dict(CHANNEL_COLORS)
    unknown = [channel for channel in channels if channel not in mapping]
    for index, channel in enumerate(unknown):
        mapping[channel] = FALLBACK_COLORS[index % len(FALLBACK_COLORS)]
    return mapping


def money(value: float, decimals: int = 0) -> str:
    """Format a numeric value as an explicitly signed or unsigned dollar amount."""
    sign = "-" if value < 0 else ""
    return f"{sign}${abs(value):,.{decimals}f}"


def money_md(value: float, decimals: int = 0) -> str:
    """Currency for Markdown text. Streamlit treats bare $...$ as math."""
    return money(value, decimals).replace("$", r"\$")


def style_chart(
    fig: plt.Figure,
    ax: plt.Axes,
    title: str,
    xlabel: str = "",
    ylabel: str = "",
    height: int = 420,
    grid_axis: str = "y",
) -> plt.Figure:
    """Apply the shared Seaborn/Matplotlib size, typography, grid, and spine styles."""
    fig.set_size_inches(10, height / 100, forward=True)
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")
    ax.set_title(title, loc="left", fontsize=14, fontweight="semibold", pad=14, color="#142033")
    ax.set_xlabel(xlabel, color="#475569")
    ax.set_ylabel(ylabel, color="#475569")
    ax.tick_params(colors="#475569")
    if grid_axis == "y":
        ax.tick_params(axis="x", labelrotation=25)
    ax.set_axisbelow(True)
    ax.grid(axis=grid_axis, color="#E6E8EE", linewidth=0.8)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    fig.tight_layout()
    return fig


def empty_chart(title: str) -> plt.Figure:
    """Create a neutral Matplotlib figure for selections with no available data."""
    fig, ax = plt.subplots(figsize=(10, 4.2))
    fig.patch.set_facecolor("white")
    ax.set_facecolor("white")
    ax.axis("off")
    ax.set_title(title, loc="left", fontsize=14, fontweight="semibold", pad=14, color="#142033")
    ax.text(
        0.5,
        0.5,
        "No chart data is available for the current selection.",
        ha="center",
        va="center",
        color="#64748B",
        transform=ax.transAxes,
    )
    fig.tight_layout()
    return fig


def render_chart(fig: plt.Figure) -> None:
    """Render a Matplotlib figure in Streamlit, then release the figure from memory."""
    try:
        st.pyplot(fig, use_container_width=True)
    finally:
        plt.close(fig)


def _set_value_formatter(ax: plt.Axes, axis: str, metric: str) -> None:
    """Apply the appropriate currency, percentage, or count format to a chart axis."""
    formatter: FuncFormatter | PercentFormatter
    if metric == "ROI":
        formatter = FuncFormatter(lambda value, _: f"{value:,.1f}%")
    elif metric in ("CTR", "Conversion rate"):
        formatter = PercentFormatter(xmax=1, decimals=0)
    elif metric in ("Spend", "Revenue", "Profit", "CPA", "Projected revenue"):
        decimals = 2 if metric == "CPA" else 0
        formatter = FuncFormatter(lambda value, _: money(value, decimals))
    elif metric == "Revenue per $1":
        formatter = FuncFormatter(lambda value, _: money(value, 2))
    else:
        formatter = FuncFormatter(lambda value, _: f"{value:,.0f}")

    if axis == "x":
        ax.xaxis.set_major_formatter(formatter)
    else:
        ax.yaxis.set_major_formatter(formatter)


def spend_revenue_chart(summary: pd.DataFrame) -> plt.Figure:
    """Build grouped Seaborn bars comparing spend and revenue for each channel."""
    if summary.empty:
        return empty_chart("Spend and revenue by channel")
    data = (
        summary.melt(
            id_vars="Channel",
            value_vars=["Spend", "Revenue"],
            var_name="Metric",
            value_name="Amount",
        )
        .replace([np.inf, -np.inf], np.nan)
        .dropna(subset=["Amount"])
    )
    if data.empty:
        return empty_chart("Spend and revenue by channel")

    fig, ax = plt.subplots()
    sns.barplot(
        data=data,
        x="Channel",
        y="Amount",
        hue="Metric",
        hue_order=["Spend", "Revenue"],
        order=summary["Channel"].tolist(),
        palette={"Spend": "#94A3B8", "Revenue": "#1D4ED8"},
        errorbar=None,
        ax=ax,
    )
    ax.legend(title=None, frameon=False, ncol=2, loc="upper left", bbox_to_anchor=(0, 1.02))
    _set_value_formatter(ax, "y", "Spend")
    return style_chart(fig, ax, "Spend and revenue by channel", ylabel="Amount ($)")


def metric_chart(
    summary: pd.DataFrame,
    metric: str,
    chart_view: str,
    colors: dict[str, str],
) -> plt.Figure:
    """Build a vertical, horizontal, or line chart for one selectable channel metric."""
    if metric not in CHART_METRICS:
        raise ValueError(f"Unsupported chart metric: {metric}")
    if chart_view not in CHART_VIEWS:
        raise ValueError(f"Unsupported chart view: {chart_view}")
    if summary.empty or metric not in summary.columns or "Channel" not in summary.columns:
        return empty_chart(f"{metric} by channel")

    data = summary[["Channel", metric]].copy()
    data[metric] = pd.to_numeric(data[metric], errors="coerce")
    data[metric] = data[metric].replace([np.inf, -np.inf], np.nan)
    data = data.dropna(subset=[metric])
    if data.empty:
        return empty_chart(f"{metric} by channel")

    channels = data["Channel"].tolist()
    fig, ax = plt.subplots()
    if chart_view == "Horizontal bars":
        sns.barplot(
            data=data,
            x=metric,
            y="Channel",
            hue="Channel",
            order=channels,
            hue_order=channels,
            palette=colors,
            dodge=False,
            errorbar=None,
            ax=ax,
        )
        if ax.get_legend() is not None:
            ax.get_legend().remove()
        ax.axvline(0, color="#94A3B8", linewidth=1, linestyle=":")
        _set_value_formatter(ax, "x", metric)
    elif chart_view == "Line":
        sns.lineplot(data=data, x="Channel", y=metric, marker="o", linewidth=2.5, color="#1D4ED8", ax=ax)
        _set_value_formatter(ax, "y", metric)
    else:
        sns.barplot(
            data=data,
            x="Channel",
            y=metric,
            hue="Channel",
            order=channels,
            hue_order=channels,
            palette=colors,
            dodge=False,
            errorbar=None,
            ax=ax,
        )
        if ax.get_legend() is not None:
            ax.get_legend().remove()
        _set_value_formatter(ax, "y", metric)
    grid_axis = "x" if chart_view == "Horizontal bars" else "y"
    return style_chart(fig, ax, f"{metric} by channel", height=380, grid_axis=grid_axis)


def conversions_chart(summary: pd.DataFrame, colors: dict[str, str]) -> plt.Figure:
    """Build the dedicated conversions bar chart used by the ROI dashboard section."""
    return metric_chart(summary, "Conversions", "Vertical bars", colors)


def roi_chart(summary: pd.DataFrame, colors: dict[str, str]) -> plt.Figure:
    """Build a horizontal, zero-centered ROI chart sorted from lowest to highest."""
    if summary.empty:
        return empty_chart("ROI by channel")
    ordered = summary[["Channel", "ROI"]].copy()
    ordered["ROI"] = pd.to_numeric(ordered["ROI"], errors="coerce")
    ordered = ordered.replace([np.inf, -np.inf], np.nan).dropna(subset=["ROI"])
    if ordered.empty:
        return empty_chart("ROI by channel")
    ordered = ordered.sort_values("ROI", ascending=True)

    fig, ax = plt.subplots()
    channels = ordered["Channel"].tolist()
    sns.barplot(
        data=ordered,
        x="ROI",
        y="Channel",
        hue="Channel",
        order=channels,
        hue_order=channels,
        palette=colors,
        dodge=False,
        errorbar=None,
        ax=ax,
    )
    if ax.get_legend() is not None:
        ax.get_legend().remove()
    ax.axvline(0, color="#94A3B8", linewidth=1, linestyle=":")
    _set_value_formatter(ax, "x", "ROI")
    return style_chart(fig, ax, "ROI by channel", xlabel="ROI", height=380, grid_axis="x")


def comparison_chart(plan: pd.DataFrame, budget: float) -> plt.Figure:
    """Compare the historical spend mix with the recommended budget for the same total."""
    if plan.empty:
        return empty_chart("Historical mix vs recommended budget")
    data = plan[["Channel", "Historical share", "Recommended budget"]].copy()
    data["Historical mix"] = budget * data.pop("Historical share")
    data = (
        data.melt(
            id_vars="Channel",
            value_vars=["Historical mix", "Recommended budget"],
            var_name="Metric",
            value_name="Budget",
        )
        .replace([np.inf, -np.inf], np.nan)
        .dropna(subset=["Budget"])
    )
    if data.empty:
        return empty_chart("Historical mix vs recommended budget")
    data["Metric"] = data["Metric"].replace({"Recommended budget": "Recommended"})

    fig, ax = plt.subplots()
    sns.barplot(
        data=data,
        x="Channel",
        y="Budget",
        hue="Metric",
        hue_order=["Historical mix", "Recommended"],
        order=plan["Channel"].tolist(),
        palette={"Historical mix": "#94A3B8", "Recommended": "#0F766E"},
        errorbar=None,
        ax=ax,
    )
    ax.legend(title=None, frameon=False, ncol=2, loc="upper left", bbox_to_anchor=(0, 1.02))
    _set_value_formatter(ax, "y", "Spend")
    return style_chart(fig, ax, "Historical mix vs recommended budget", ylabel="Budget ($)")


def allocation_chart(plan: pd.DataFrame, colors: dict[str, str]) -> plt.Figure:
    """Build a donut chart showing only channels with a positive recommended budget."""
    if plan.empty or "Recommended budget" not in plan.columns:
        return empty_chart("Recommended budget share")
    values = pd.to_numeric(plan["Recommended budget"], errors="coerce")
    valid = values.notna() & np.isfinite(values) & values.gt(0)
    data = plan.loc[valid, ["Channel"]].copy()
    data["Recommended budget"] = values.loc[valid]
    if data.empty:
        return empty_chart("Recommended budget share")

    chart_colors = [colors.get(channel, "#64748B") for channel in data["Channel"]]
    fig, ax = plt.subplots()
    wedges, _, _ = ax.pie(
        data["Recommended budget"],
        colors=chart_colors,
        startangle=90,
        counterclock=False,
        wedgeprops={"width": 0.55, "edgecolor": "white", "linewidth": 2},
        autopct=lambda percent: f"{percent:.0f}%" if percent >= 4 else "",
        pctdistance=0.78,
        textprops={"color": "#142033", "fontsize": 10},
    )
    ax.text(0, 0, "Recommended\nbudget", ha="center", va="center", fontsize=11, color="#475569")
    labels = [
        f"{channel}: {money(value)}"
        for channel, value in zip(data["Channel"], data["Recommended budget"])
    ]
    ax.legend(wedges, labels, title=None, frameon=False, loc="center left", bbox_to_anchor=(0.88, 0.5))
    ax.set_title("Recommended budget share", loc="left", fontsize=14, fontweight="semibold", pad=14, color="#142033")
    fig.set_size_inches(10, 4.2, forward=True)
    fig.patch.set_facecolor("white")
    fig.tight_layout()
    return fig


def apply_theme() -> None:
    """Apply the shared Seaborn theme and dashboard CSS used throughout the app."""
    sns.set_theme(
        style="whitegrid",
        context="notebook",
        font="DejaVu Sans",
        rc={"axes.spines.top": False, "axes.spines.right": False},
    )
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
    """Render channel performance and its Streamlit-formatted numeric columns."""
    # Select only the columns intended for the visible performance table.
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
        # Streamlit column configuration supplies consistent currency and percent formats.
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
    """Render the budget recommendation and projection table."""
    # Select the allocation inputs and outputs that are useful to the user.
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
    """Render highest-ROI and, when available, lowest-ROI summary cards."""
    # The summary is sorted by ROI, so the first and last rows are the extremes.
    best = summary.iloc[0]
    worst = summary.iloc[-1]
    # Use two cards only when multiple channels are available.
    columns = st.columns(2 if len(summary) > 1 else 1)
    cards = [(columns[0], "Highest ROI", best)]
    # Append the lowest-ROI card for comparisons across multiple channels.
    if len(summary) > 1:
        cards.append((columns[1], "Lowest ROI", worst))
    # Render each extreme inside a bordered Streamlit card.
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
    """Configure the Streamlit app and coordinate data, controls, charts, and exports."""
    # Configure the browser title, icon, layout, and sidebar before rendering widgets.
    st.set_page_config(
        page_title="Marketing ROI Dashboard",
        page_icon="📈",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    apply_theme()

    # Render the dashboard title and a short explanation.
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

    # Generate a repeatable sample once and expose it as a downloadable CSV.
    sample = generate_sample_data()
    st.sidebar.header("Controls")
    source = st.sidebar.radio("Data", ["Sample dataset", "Upload CSV"], index=0)
    # The sample download remains available even when uploaded data is selected.
    st.sidebar.download_button(
        "Download sample CSV",
        sample.to_csv(index=False).encode("utf-8"),
        "marketing_campaigns.csv",
        "text/csv",
        help="Use this file to see the expected columns, then upload an edited copy.",
    )

    uploaded = None
    # A file uploader is shown only while upload mode is active.
    if source == "Upload CSV":
        uploaded = st.sidebar.file_uploader("Campaign CSV", type=["csv"])

    # Use uploaded data when present; otherwise fall back to the generated sample.
    if uploaded is not None:
        try:
            campaigns, dropped = prepare_campaigns(pd.read_csv(uploaded))
        except ValueError as error:
            # Validation errors explain which required fields or usable rows are missing.
            st.error(str(error))
            st.stop()
        except (pd.errors.EmptyDataError, pd.errors.ParserError, UnicodeDecodeError):
            # Parsing and decoding errors receive a separate user-friendly message.
            st.error("The file could not be read. Save it as a CSV and try again.")
            st.stop()
        data_label = "Uploaded file"
    else:
        # The sample source is already known to be valid.
        campaigns, dropped = prepare_campaigns(sample)
        data_label = "Sample dataset"
        if source == "Upload CSV":
            st.info("Upload a CSV when you are ready. The sample dataset is shown until then.")

    if dropped:
        st.warning(f"Skipped {dropped} row{'s' if dropped != 1 else ''} with missing values, blank channels, or spend of zero.")

    # Reset channel selections when the available channel list changes.
    options = channel_options(campaigns)
    option_key = tuple(options)
    if st.session_state.get("_channel_options") != option_key:
        st.session_state._channel_options = option_key
        st.session_state.channels = list(options)

    selected = st.sidebar.multiselect("Marketing channels", options, key="channels")
    # Filter campaign rows to the channels chosen in the sidebar.
    filtered = campaigns[campaigns["Channel"].isin(selected)].copy()
    channel_count = int(filtered["Channel"].nunique()) if not filtered.empty else 0
    max_min_share = int(100 / channel_count) if channel_count else 0

    spend_now = float(filtered["Spend"].sum()) if not filtered.empty else 0.0
    # Collect the total budget with bounds that keep allocations practical.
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
        # Keep the minimum-share setting within the limit imposed by channel count.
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

    # Calculate channel and budget outputs once, then reuse them across UI sections.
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

    # Render the top-level key performance indicators.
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
    # Split the performance section into grouped comparison and selectable chart views.
    left, right = st.columns(2)
    with left:
        st.markdown("**Spend and revenue**")
        render_chart(spend_revenue_chart(summary))
    with right:
        metric_col, view_col = st.columns(2)
        # Let the user choose both metric and presentation style independently.
        selected_metric = metric_col.selectbox(
            "Channel metric",
            CHART_METRICS,
            index=0,
            key="channel_chart_metric",
        )
        selected_view = view_col.selectbox(
            "Chart view",
            CHART_VIEWS,
            index=0,
            key="channel_chart_view",
        )
        render_chart(metric_chart(summary, selected_metric, selected_view, colors))

    st.subheader("ROI analysis")
    st.caption("ROI = ((Revenue − Spend) / Spend) × 100, calculated from each channel's totals.")
    # Display the ROI extremes, ranked chart, and detailed channel table.
    render_extremes(summary)
    render_chart(roi_chart(summary, colors))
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
    # Show allocation size, expected revenue, and the change from the historical mix.
    projection_cols[0].metric("Budget to allocate", money(budget))
    projection_cols[1].metric("Projected revenue", money(projected))
    projection_cols[2].metric("Vs historical mix", money(lift), delta=f"{lift_pct:.1f}%")
    st.caption(
        "If each channel keeps earning its historical revenue per dollar, "
        f"the recommended mix projects to {money_md(projected)}. "
        f"The same budget in today's spend shares projects to {money_md(historical_projection)}."
    )

    chart_left, chart_right = st.columns((1.35, 1))
    # Compare the two budget mixes side by side and show the recommended allocation.
    with chart_left:
        st.markdown("**Historical mix vs recommended**")
        render_chart(comparison_chart(plan, float(budget)))
    with chart_right:
        st.markdown("**Recommended share**")
        render_chart(allocation_chart(plan, colors))

    budget_table(plan)
    # Export only the planning fields needed for reuse outside the dashboard.
    export = plan[
        ["Channel", "ROI", "Historical share", "Recommended share", "Recommended budget", "Projected revenue"]
    ]
    download_cols = st.columns(2)
    # Offer separate downloads for allocation results and filtered source campaigns.
    with download_cols[0]:
        st.download_button(
            "Download allocation CSV",
            export.to_csv(index=False).encode("utf-8"),
            "budget_allocation.csv",
            "text/csv",
        )
    with download_cols[1]:
        st.download_button(
            "Download filtered campaigns CSV",
            filtered.to_csv(index=False).encode("utf-8"),
            "filtered_marketing_campaigns.csv",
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
