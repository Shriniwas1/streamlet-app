# Marketing ROI & Budget Optimization Dashboard

A Streamlit application for exploring marketing campaign performance by channel and creating a simple, ROI-based budget allocation plan. It can run with a built-in synthetic dataset or a CSV you upload.

> **Important:** The sample data is generated for demonstration. Uploaded data is analyzed locally by the app; the recommendation is a planning estimate based on historical results, not a forecast or a connection to an advertising platform.

## Contents

- [Features](#features)
- [Requirements and installation](#requirements-and-installation)
- [Run the dashboard](#run-the-dashboard)
- [Using the dashboard](#using-the-dashboard)
- [CSV format](#csv-format)
- [Metrics and allocation method](#metrics-and-allocation-method)
- [Code guide](#code-guide)
- [Dependencies and configuration](#dependencies-and-configuration)
- [Run the checks](#run-the-checks)
- [Project files](#project-files)

## Features

- Generates a repeatable sample dataset of campaigns across five marketing channels.
- Accepts campaign data from a CSV file and validates and cleans usable rows.
- Filters the dashboard to selected channels.
- Summarizes spend, revenue, profit, ROI, conversions, CTR, conversion rate, and CPA.
- Visualizes spend versus revenue, selectable channel metrics, ROI, and current versus recommended budget mix with Seaborn and Matplotlib.
- Lets you choose a channel metric and switch its chart between vertical bars, horizontal bars, and a line chart.
- Estimates channel revenue under a new budget using each channel's historical revenue per dollar.
- Downloads the sample dataset, filtered campaign rows, and recommended allocation as CSV files.

## Requirements and installation

- Python 3.9 or newer
- The packages listed in [`requirements.txt`](requirements.txt)

From the project directory, create and activate a virtual environment, then install the dependencies:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

In Command Prompt, activate the environment with:

```bat
.venv\Scripts\activate.bat
```

## Run the dashboard

```powershell
streamlit run app.py
```

Streamlit prints a local URL (usually `http://localhost:8501`) to open in your browser. Stop the server with `Ctrl+C` in the terminal.

## Using the dashboard

1. Choose **Sample dataset** or **Upload CSV** in the sidebar.
2. Use **Download sample CSV** to get an example file with the expected columns. When **Upload CSV** is selected but no file is chosen, the sample data remains visible.
3. If uploading, select a `.csv` file in **Campaign CSV**. Invalid or unreadable files produce an error in the dashboard.
4. Choose one or more channels in **Marketing channels**. Selecting no channels stops the analysis until at least one is selected.
5. Set **Total marketing budget** (from $1,000 to $10,000,000) and, when available, the **Minimum share per channel** slider.
6. In **Channel performance**, choose a metric and chart view. The spend/revenue comparison, ROI analysis, and budget charts remain visible alongside the selected view.
7. Review the tables and allocation. Use the download buttons to export the sample data, filtered campaign rows, or allocation plan.

The dashboard includes:

- **Summary metrics:** total spend, total revenue, conversions, overall ROI, and profit.
- **Channel performance:** grouped spend/revenue bars and a metric explorer for conversions, spend, revenue, profit, ROI, CTR, conversion rate, CPA, or revenue per dollar. The explorer supports vertical bars, horizontal bars, and line charts.
- **ROI analysis:** highest- and lowest-ROI channel cards, a ranked ROI chart, and a channel performance table.
- **Budget optimization:** projected revenue, comparison against the same budget using the historical spend mix, recommended allocation charts, and an allocation table.
- **Campaign rows:** an expandable table of the filtered campaign-level input data.
- **Explanations:** expandable panels describing ROI and the allocation calculation.

Seaborn and Matplotlib charts are static images. Streamlit filters and controls update the charts when changed, but chart-level hover tooltips, zoom, pan, and clickable bars are not available. Plotly is not used or required. The current campaign schema has no date column, so the dashboard does not provide date filtering.

## CSV format

The CSV must include these columns (column name matching is case-insensitive and surrounding whitespace is ignored):

| Column | Required | Meaning |
| --- | --- | --- |
| `Channel` | Yes | Marketing channel name |
| `Spend` | Yes | Campaign spend; must be greater than zero |
| `Impressions` | Yes | Number of impressions; must be zero or greater |
| `Clicks` | Yes | Number of clicks; must be zero or greater |
| `Conversions` | Yes | Number of conversions; must be zero or greater |
| `Revenue` | Yes | Campaign revenue; must be zero or greater |
| `Campaign` | No | Campaign name; missing names are generated from the channel and row order |

Rows with missing required values, an empty channel, negative numeric values, or zero spend are skipped. Numeric fields are parsed as numbers; non-numeric values become missing and cause that row to be skipped. Impressions, clicks, and conversions are rounded to whole numbers. If no usable rows remain, the app displays a validation error.

The validator does not enforce relationships such as clicks being less than impressions or conversions being less than clicks. Make sure uploaded figures use consistent definitions and periods before interpreting the results.

## Metrics and allocation method

For each channel, the app first aggregates campaign totals and then calculates:

| Metric | Calculation |
| --- | --- |
| Profit | Revenue − Spend |
| ROI | ((Revenue − Spend) / Spend) × 100 |
| Revenue per $1 | Revenue / Spend |
| CTR | Clicks / Impressions |
| Conversion rate | Conversions / Clicks |
| CPA | Spend / Conversions |

CTR, conversion rate, and CPA are shown as unavailable where their denominator is zero. ROI is not ROAS: revenue per $1 is the ROAS-like multiple, while ROI subtracts the original spend before expressing the result as a percentage. For example, ROI of 100% means revenue equals twice the spend.

The budget recommendation is a straightforward heuristic:

1. Each selected channel is reserved the configured minimum share of the total budget. The minimum is capped so the combined reserved shares cannot exceed 100%.
2. The remainder is distributed in proportion to channels' **positive ROI**.
3. A channel with zero or negative ROI receives only its reserved minimum. With a minimum of 0%, it receives no allocation.
4. If no channel has positive ROI, the remainder is divided evenly across selected channels.
5. Allocations are rounded to cents, with any rounding difference assigned to the channel with the largest unrounded allocation.

Projected revenue is `recommended budget × historical revenue per $1`. The historical-mix comparison applies each channel's current spend share to the same total budget. These figures assume past channel performance continues; the app does not account for saturation, seasonality, attribution differences, margins, or changing campaign conditions.

## Code guide

Application logic and UI are in [`app.py`](app.py).

### Data setup and calculations

| Function / constant | Purpose |
| --- | --- |
| `REQUIRED_COLUMNS` | Canonical required input columns. |
| `PROFILES` | Synthetic channel profiles: campaign names, spend ranges, target ROAS, CTR, conversion rate, and average order value. LinkedIn's sample target is intentionally below break-even to demonstrate negative ROI. |
| `generate_sample_data(seed=42)` | Builds deterministic synthetic campaign rows. Uses NumPy's random generator; spend and funnel rates drive impressions, clicks, conversions, and revenue. |
| `prepare_campaigns(df)` | Normalizes column names, checks required columns, converts numeric fields, removes unusable rows, rounds count fields, and fills in missing campaign names. Returns the cleaned DataFrame and number of dropped rows; raises `ValueError` if required columns are absent or no usable rows remain. |
| `channel_summary(df)` | Aggregates campaign rows by channel, calculates the performance metrics, and sorts channels by ROI from highest to lowest. |
| `allocate_budget(summary, budget, min_share_pct)` | Creates recommended and historical budget shares and projected revenue using positive-ROI weights and the minimum-share rule described above. |

### Presentation helpers

| Function / constant | Purpose |
| --- | --- |
| `CHANNEL_COLORS` | Preferred chart colors for the five sample channels. |
| `FALLBACK_COLORS` | Repeating color palette for channel names not in `CHANNEL_COLORS`. |
| `channel_options(df)` | Returns present channels in the preferred sample order, followed by any other channel names. |
| `color_map(channels)` | Builds a channel-to-color mapping, applying fallback colors to unknown names. |
| `money(value, decimals=0)` | Formats a number as a dollar amount, including negative values. |
| `money_md(value, decimals=0)` | Formats currency for Markdown and escapes the dollar sign so Streamlit does not parse it as math. |
| `style_chart(fig, ax, title, ...)` | Applies shared layout, typography, spacing, and grid styling to a Matplotlib figure. |
| `metric_chart(summary, metric, chart_view, colors)` | Builds the selected metric chart in the selected bar or line view; missing values are omitted. |
| `spend_revenue_chart(summary)` | Builds the grouped spend-versus-revenue bar chart. |
| `conversions_chart(summary, colors)` | Builds the conversions-by-channel bar chart. |
| `roi_chart(summary, colors)` | Builds a horizontal ROI chart with a zero reference line and negative ROI support. |
| `comparison_chart(plan, budget)` | Compares the historical channel mix, scaled to the chosen budget, with the recommended budget. |
| `allocation_chart(plan, colors)` | Builds the doughnut chart of recommended budget shares. |
| `render_chart(fig)` | Renders a Matplotlib figure in Streamlit and closes it afterward. |
| `apply_theme()` | Adds dashboard-specific CSS for content width, metric cards, and headings. |
| `performance_table(summary)` | Displays the channel performance table with formatted numbers and percentages. |
| `budget_table(plan)` | Displays the recommended allocation and projection table with formatted values. |
| `render_extremes(summary)` | Renders cards for the highest- and lowest-ROI channels (or just the highest when only one channel is selected). |

### Application entry point

`main()` configures the Streamlit page, renders the title and sidebar controls, loads sample or uploaded data, validates and filters it, computes metrics and allocations, and renders the charts, tables, explanations, and CSV downloads. The `if __name__ == "__main__":` guard calls `main()` when Streamlit runs `app.py`.

## Dependencies and configuration

[`requirements.txt`](requirements.txt) lists the direct dependencies:

- **Streamlit** — web app, interactive controls, tables, and downloads.
- **Pandas** — campaign data cleaning, aggregation, and CSV handling.
- **NumPy** — reproducible sample generation and allocation calculations.
- **Seaborn** — statistical chart rendering.
- **Matplotlib** — chart figures, formatting, and Streamlit rendering.

The [`.streamlit/config.toml`](.streamlit/config.toml) file sets the light theme colors and disables Streamlit usage-stat collection for this app. No API keys or advertising-platform integrations are required.

## Run the checks

Run the lightweight calculation and data-cleaning check:

```powershell
python _check_math.py
```

It verifies that generated data has valid channel/funnel counts, ROI calculations and sorting are consistent, budget allocations sum to the requested budget (including zero-minimum behavior), and invalid or incomplete campaign rows are handled.

Run the chart checks independently:

```powershell
python _check_charts.py
```

The chart check exercises each chart helper and all selectable metric/view combinations, verifies empty and missing-value handling, and confirms that figures can be closed cleanly.

## Project files

| File | Purpose |
| --- | --- |
| [`app.py`](app.py) | Dashboard calculations, chart helpers, and Streamlit UI. |
| [`requirements.txt`](requirements.txt) | Python package requirements. |
| [`_check_math.py`](_check_math.py) | Focused assertions for calculations and data validation. |
| [`_check_charts.py`](_check_charts.py) | Chart rendering and empty-data checks. |
| [`.streamlit/config.toml`](.streamlit/config.toml) | Streamlit theme and browser settings. |
| [`.gitignore`](.gitignore) | Excludes virtual environments, Python caches, and local Streamlit secrets from Git. |
