import matplotlib.pyplot as plt
import numpy as np

# Import public chart helpers so this check verifies the real app behavior.
from app import (
    CHART_METRICS,
    CHART_VIEWS,
    allocate_budget,
    allocation_chart,
    channel_summary,
    color_map,
    comparison_chart,
    conversions_chart,
    empty_chart,
    generate_sample_data,
    metric_chart,
    prepare_campaigns,
    roi_chart,
    spend_revenue_chart,
)


campaigns, _ = prepare_campaigns(generate_sample_data())
summary = channel_summary(campaigns)
colors = color_map(summary["Channel"].tolist())
plan = allocate_budget(summary, 100_000, 5)

# Track successful figures and close each one immediately after verification.
figure_count = [0]


def check_chart(figure):
    assert isinstance(figure, plt.Figure)
    plt.close(figure)
    figure_count[0] += 1


for figure in [
    spend_revenue_chart(summary),
    conversions_chart(summary, colors),
    roi_chart(summary, colors),
    comparison_chart(plan, 100_000),
    allocation_chart(plan, colors),
]:
    check_chart(figure)
# Exercise every selectable metric and chart-view combination.
for metric in CHART_METRICS:
    for chart_view in CHART_VIEWS:
        check_chart(metric_chart(summary, metric, chart_view, colors))

empty_summary = summary.iloc[0:0]
empty_plan = plan.iloc[0:0]
# Verify empty selections and missing-value cases return usable chart figures.
for figure in [
    empty_chart("Empty selection"),
    spend_revenue_chart(empty_summary),
    metric_chart(empty_summary, "Conversions", "Vertical bars", colors),
    metric_chart(summary.assign(ROI=np.nan), "ROI", "Horizontal bars", colors),
    roi_chart(summary.assign(ROI=np.nan), colors),
    comparison_chart(empty_plan, 100_000),
    allocation_chart(empty_plan, colors),
    allocation_chart(plan.assign(**{"Recommended budget": 0}), colors),
    spend_revenue_chart(summary.assign(Spend=np.nan, Revenue=np.nan)),
]:
    check_chart(figure)

assert figure_count[0] == 41
assert not plt.get_fignums()
print(f"ok {figure_count[0]} chart figures")
