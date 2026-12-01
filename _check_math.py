from io import StringIO

import pandas as pd

# Import real data-cleaning and allocation functions for focused assertions.
from app import allocate_budget, channel_summary, generate_sample_data, prepare_campaigns

# Verify deterministic sample generation and required funnel relationships.
df = generate_sample_data()
clean, dropped = prepare_campaigns(df)
assert dropped == 0
assert set(clean["Channel"]) == {
    "Google Ads",
    "Facebook Ads",
    "Instagram Ads",
    "Email Marketing",
    "LinkedIn Ads",
}
assert (clean["Clicks"] <= clean["Impressions"]).all()
assert (clean["Conversions"] <= clean["Clicks"]).all()
assert (clean["Spend"] > 0).all()

uploaded, upload_dropped = prepare_campaigns(pd.read_csv(StringIO(clean.to_csv(index=False))))
assert upload_dropped == 0
pd.testing.assert_frame_equal(clean, uploaded, check_dtype=False)

summary = channel_summary(clean)
columns = ["Channel", "Spend", "Revenue", "Profit", "ROI"]
print(summary[columns].to_string(index=False))
# The sample is intentionally ordered so Email ranks highest and LinkedIn ranks lowest.
assert summary.iloc[0]["Channel"] == "Email Marketing"
assert summary.iloc[-1]["Channel"] == "LinkedIn Ads"
assert summary.iloc[-1]["ROI"] < 0
for _, row in summary.iterrows():
    expected = (row["Revenue"] - row["Spend"]) / row["Spend"] * 100
    assert abs(expected - row["ROI"]) < 1e-9

plan = allocate_budget(summary, 100000, 5)
# Verify both the rounded total and per-channel minimum constraint.
print("alloc sum", round(plan["Recommended budget"].sum(), 2))
print(plan[["Channel", "ROI", "Recommended budget", "Recommended share"]].to_string(index=False))
assert abs(plan["Recommended budget"].sum() - 100000) < 0.02
assert (plan["Recommended budget"] >= 5000 - 0.05).all()
allocation_export = pd.read_csv(
    StringIO(
        plan[
            [
                "Channel",
                "ROI",
                "Historical share",
                "Recommended share",
                "Recommended budget",
                "Projected revenue",
            ]
        ].to_csv(index=False)
    )
)
assert abs(allocation_export["Recommended budget"].sum() - 100000) < 0.02
linkedin = plan.set_index("Channel").loc["LinkedIn Ads"]
assert abs(linkedin["Recommended budget"] - 5000) < 0.05

plan0 = allocate_budget(summary, 100000, 0)
# Verify that a zero minimum removes the negative-ROI channel's budget.
assert abs(plan0["Recommended budget"].sum() - 100000) < 0.02
assert plan0.set_index("Channel").loc["LinkedIn Ads", "Recommended budget"] == 0

bad = pd.DataFrame(
    {
        "channel": ["A"],
        "spend": [0],
        "impressions": [1],
        "clicks": [1],
        "conversions": [1],
        "revenue": [1],
    }
)
# Invalid spend must make the full validation step fail.
try:
    prepare_campaigns(bad)
    raise SystemExit("should have failed")
except ValueError:
    pass

mixed = pd.DataFrame(
    {
        "Channel": ["A", "B", "C"],
        "Spend": [10, 0, 5],
        "Impressions": [100, 10, None],
        "Clicks": [10, 1, 2],
        "Conversions": [1, 1, 1],
        "Revenue": [30, 1, 2],
    }
)
# Mixed valid and invalid rows should drop only unusable campaigns.
cleaned, dropped_rows = prepare_campaigns(mixed)
assert dropped_rows == 2 and len(cleaned) == 1 and cleaned.iloc[0]["Channel"] == "A"
print("ok", len(clean), "campaigns")
