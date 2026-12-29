# %%
# 1. Imports and configuration
import pandas as pd
import json
from pathlib import Path

RAW_PATH = Path("data/raw/pfizer_companyfacts.json")
PROCESSED_PATH = Path("data/processed/pfizer_metrics.csv")


def get_saved_company_facts(path: Path = RAW_PATH) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# %%
# 2. validate the data
def find_outliers_iqr(s: pd.Series, k: float = 1.5) -> pd.Series:
    # Tukey's rule: flag values more than k * IQR outside the middle 50% of the data.
    s = s.dropna()
    q1, q3 = s.quantile([0.25, 0.75])
    iqr = q3 - q1
    return s[(s < q1 - k * iqr) | (s > q3 + k * iqr)]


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

    rev_moves = find_outliers_iqr(metrics["revenue"].pct_change() * 100)
    warnings += [f"{d.year}: revenue moved {v:+.1f}%" for d, v in rev_moves.items()]

    om_moves = find_outliers_iqr(metrics["operating_margin_pct"].diff())
    warnings += [
        f"{d.year}: operating margin moved {v:+.1f}pp" for d, v in om_moves.items()
    ]

    implied_opex = metrics["gross_profit"] - metrics["operating_income"]
    opex_moves = find_outliers_iqr(implied_opex.pct_change() * 100)
    warnings += [
        f"{d.year}: implied opex moved {v:+.1f}%" for d, v in opex_moves.items()
    ]

    return warnings


# %%
# 3. look up the tag in suspicious years
def find_tags_by_value(
    facts: dict, end_date: str, target: float, tolerance: float
) -> list[tuple[str, float]]:
    hits = []
    for tag, concept in facts["facts"]["us-gaap"].items():
        if "USD" not in concept["units"]:
            continue
        df = pd.DataFrame(concept["units"]["USD"])
        rows = df[df["form"].eq("10-K") & df["end"].eq(end_date)]
        if "start" in rows:
            # Balance-sheet items are point-in-time (no start); a missing gain must be a full-year amount.
            days = (pd.to_datetime(rows["end"]) - pd.to_datetime(rows["start"])).dt.days
            rows = rows[days.between(350, 380)]
        for val in rows["val"].unique():
            if abs(abs(val) - target) <= tolerance:
                hits.append((tag, val))
    return hits


def estimate_missing_amount(implied_opex: pd.Series, year: int) -> float:
    by_year = implied_opex.groupby(implied_opex.index.year).first()
    # Assume a normal year's opex sits between its neighbors; the shortfall is what's missing.
    expected = by_year.loc[[year - 1, year + 1]].mean()
    return expected - by_year.loc[year]


def estimate_typical_change(series: pd.Series, year: int) -> float:
    changes = series.diff().abs()
    # Changes into and out of the year under investigation both include its value,
    # so leave both out to measure a normal year's movement.
    normal = changes[~changes.index.year.isin([year, year + 1])]
    return normal.median()


# %%
# 4. Run selected reports
if __name__ == "__main__":

    facts = get_saved_company_facts()
    metrics = pd.read_csv(PROCESSED_PATH, index_col="end", parse_dates=["end"])

    RUN_VALUE_CHECKS = True
    if RUN_VALUE_CHECKS:
        for w in check_metrics(metrics):
            print(f"WARN {w}")

    implied_opex = metrics["gross_profit"] - metrics["operating_income"]
    gap = estimate_missing_amount(implied_opex, 2019)

    # Heuristic search window, not a confidence interval: ±10% of the estimated gap.
    # Matches are candidates only; each one is confirmed against the 10-K before use.
    tolerance = 0.1 * gap

    RUN_2019_CHECKS = False
    if RUN_2019_CHECKS:
        for tag, val in find_tags_by_value(
            facts, "2019-12-31", target=gap, tolerance=tolerance
        ):
            print(f"{tag}: {val / 1e6:,.0f}M")
