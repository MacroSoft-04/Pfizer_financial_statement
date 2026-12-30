from pathlib import Path

import pandas as pd

PROCESSED_PATH = Path("data/processed/pfizer_metrics.csv")
SHARES_PATH = Path("data/processed/pfizer_cost_shares.csv")
CHANGES_PATH = Path("data/processed/pfizer_changes.csv")

# First year of the COVID product cycle; splits the summary into before/after (see README).
COVID_START = 2021


def summarize_cost_shares(metrics: pd.DataFrame) -> pd.DataFrame:
    shares = (
        pd.DataFrame(
            {
                "cogs": metrics["cogs"],
                "rnd": metrics["rnd"],
                # Residual: gross profit - operating income - R&D (see README).
                "other_opex": metrics["gross_profit"]
                - metrics["operating_income"]
                - metrics["rnd"],
            }
        ).div(metrics["revenue"], axis=0)
        * 100
    )
    shares["gross_margin"] = metrics["gross_margin_pct"]
    shares["operating_margin"] = metrics["operating_margin_pct"]
    # Keep only years where every share exists, so all ranges cover the same period.
    return shares.dropna()


def summarize_period_ranges(shares: pd.DataFrame, split_year: int) -> pd.DataFrame:
    before = shares[shares.index.year < split_year]
    summary = before.agg(["min", "median", "max"]).T
    summary.columns.name = f"{before.index.year.min()}–{before.index.year.max()}"
    return summary


def format_millions(s: pd.Series, signed: bool = False) -> pd.Series:
    fmt = "{:+,.0f}M" if signed else "{:,.0f}M"
    return s.div(1_000_000).map(lambda x: "" if pd.isna(x) else fmt.format(x))


def summarize_change(metrics: pd.DataFrame, column: str) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "value": metrics[column],
            "change": metrics[column].diff(),
            "yoy_pct": metrics[column].pct_change() * 100,
        }
    )


def format_change_table(table: pd.DataFrame) -> pd.DataFrame:
    return table.assign(
        value=format_millions(table["value"]),
        change=format_millions(table["change"], signed=True),
        yoy_pct=table["yoy_pct"].map("{:+.1f}%".format),
    )


if __name__ == "__main__":
    metrics = pd.read_csv(PROCESSED_PATH, index_col="end", parse_dates=["end"])
    shares = summarize_cost_shares(metrics)
    changes = {
        column: summarize_change(metrics, column)
        for column in ["revenue", "cogs", "rnd"]
    }

    SHOW_SUMMARY = True
    if SHOW_SUMMARY:
        print("---before COVID---")
        print(summarize_period_ranges(shares, COVID_START).round(1))
        print(f"\n---{COVID_START} onward---")
        print(shares[shares.index.year >= COVID_START].round(1))

    SHOW_CHANGES = True
    if SHOW_CHANGES:
        print(f"\n---revenue, COGS and R&D changes: {COVID_START} onward---")
        recent = {
            column: format_change_table(table[table.index.year >= COVID_START])
            for column, table in changes.items()
        }
        print(pd.concat(recent, axis=1).to_string())

    SAVE = True
    if SAVE:
        shares.to_csv(SHARES_PATH, index_label="end")
        changes_table = pd.concat(changes, axis=1)
        # Flatten (revenue, yoy_pct) -> revenue_yoy_pct so the CSV has a single header row.
        changes_table.columns = [
            f"{column}_{field}" for column, field in changes_table.columns
        ]
        changes_table.to_csv(CHANGES_PATH, index_label="end")
