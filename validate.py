# %%
# 1. Imports and configuration
import pandas as pd


# %%
# 3. validate the data
def check_metrics(metrics: pd.DataFrame, tolerance: float = 1.0) -> list[str]:
    warnings = []
    if not metrics.index.is_unique:
        warnings.append("Duplicate years in index")

    gp_gap = metrics["revenue"] - metrics["cogs"] - metrics["gross_profit"]
    for d, g in gp_gap.dropna().items():
        if abs(g) > tolerance:
            warnings.append(
                f"{d.year}: gross profit doesn't equal revenue - cogs ({g:+,.0f})"
            )

    bad_margin = metrics["gross_margin_pct"].dropna().loc[lambda s: ~s.between(0, 100)]
    warnings += [
        f"{d.year}: gross margin out of range ({v:.1f}%)" for d, v in bad_margin.items()
    ]

    # Large swings aren't errors, but each one should have a known explanation.
    jumps = metrics["revenue"].pct_change().abs().dropna().loc[lambda s: s > 0.2]
    warnings += [
        f"{d.year}: revenue moved {v:.0%} year over year" for d, v in jumps.items()
    ]
    return warnings


# %%
# 3. Run selected reports
if __name__ == "__main__":
    metrics = pd.read_csv(
        "data/processed/pfizer_metrics.csv", index_col="end", parse_dates=["end"]
    )
    for w in check_metrics(metrics):
        print(f"WARN {w}")
