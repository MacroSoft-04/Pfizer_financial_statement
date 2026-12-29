# %%
# 1. Imports and configuration
import os
import json
from pathlib import Path

import requests, pandas as pd
from dotenv import load_dotenv
import numpy as np
from IPython.display import display

RAW_DIR = Path("data/raw")
PROCESSED_DIR = Path("data/processed")
RAW_DIR.mkdir(parents=True, exist_ok=True)
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

# %%
# 2. Search SEC Company code
load_dotenv()
HEADERS = {"User-Agent": os.environ["GM"]}


def get_cik_by_name(
    company_name: str,
    tickers_url: str = "https://www.sec.gov/files/company_tickers.json",
) -> str:
    response = requests.get(tickers_url, headers=HEADERS)
    response.raise_for_status()
    data = response.json()

    query = company_name.strip().lower()
    for entry in data.values():
        title = entry["title"].lower()
        ticker = entry["ticker"].lower()
        if query == title or query == ticker or query in title:
            return f"CIK{int(entry['cik_str']):010d}"

    raise ValueError(f"No CIK found for {company_name!r}")


def fetch_company_facts(company_name: str) -> dict:
    cik = get_cik_by_name(company_name)
    url = f"https://data.sec.gov/api/xbrl/companyfacts/{cik}.json"
    response = requests.get(url, headers=HEADERS)
    response.raise_for_status()
    return response.json()


COMPANIES = ["pfizer", "nvidia"]
facts_by_company = {name: fetch_company_facts(name) for name in COMPANIES}

company_codes = {
    v["entityName"]: f"CIK{v['cik']:010d}" for v in facts_by_company.values()
}
# %%
# 3. Load SEC Company Facts data
url = f"https://data.sec.gov/api/xbrl/companyfacts/{company_codes['PFIZER INC']}.json"
response = requests.get(url, headers=HEADERS)
response.raise_for_status()

facts = response.json()

TAG = {
    "Revenues": "Revenues",
    "R&D": "ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost",
    "pretax": "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
    "other": "OtherNonoperatingIncomeExpense",
    "sold": "CostOfGoodsAndServicesSold",
    "sold_alt": "CostOfGoodsSold",
}

OPEX_CANDIDATES = {
    "sga": "SellingGeneralAndAdministrativeExpense",
    "rnd": "ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost",
    "iprd": "ResearchAndDevelopmentInProcess",
    "iprd_asset": "ResearchAndDevelopmentAssetAcquiredOtherThanThroughBusinessCombinationWrittenOff",
    "amortization": "AmortizationOfIntangibleAssets",
    "amortization_alt": "FiniteLivedIntangibleAssetsAmortizationExpense",
    "restructuring": "RestructuringCharges",
}

REVENUE_CANDIDATES = {
    "revenues": "Revenues",
    "contract": "RevenueFromContractWithCustomerExcludingAssessedTax",
    "collab": "RevenueFromCollaborativeArrangementExcludingRevenueFromContractWithCustomer",
    "sales_net": "SalesRevenueNet",
    "goods_net": "SalesRevenueGoodsNet",
    "royalty": "RoyaltyIncomeNonoperating",
}


# %%
# 4. Define XBRL tags
def report_dataset_metadata():
    print(f"facts.keys() : {list(facts.keys())}")

    print(f"cik : {facts["cik"]}")
    print(f"entityName : {facts["entityName"]}")
    print(f"facts : {list(facts["facts"].keys())}")

    print("\n---facts---")
    print(f"dei : {list(facts["facts"]["dei"].keys())}")
    print(f"srt : {list(facts["facts"]["srt"].keys())}")
    print(f"ffd : {list(facts["facts"]["ffd"].keys())}")
    print(f"us-gaap cnt: {len(list(facts["facts"]["us-gaap"].keys()))}")


# %%
# 5. Find relevant XBRL tags
def find_matching_tags(keyword):
    us_gaap = facts["facts"]["us-gaap"]
    matches = [tag for tag in us_gaap if keyword.lower() in tag.lower()]
    if not matches:
        print("None of the tags contain that keyword.")
    else:
        return matches


# %%
# 6. Inspect observations for selected years
# the value for the CostOfGoodsAndServiceSold is missing some years
def report_tag_observations(tag: str, years):
    concepts = facts["facts"]["us-gaap"][tag]

    for unit, records in concepts["units"].items():
        df = pd.DataFrame(records).copy()

        print(f"\nUnit: {unit}")
        print("Total observations:", len(df))

        df["start"] = pd.to_datetime(df["start"], errors="coerce")
        df["end"] = pd.to_datetime(df["end"], errors="coerce")
        df["days"] = (df["end"] - df["start"]).dt.days

        df = df[df["end"].dt.year.isin(years)]
        print(f"\nObservations in {tag} for {years}:")
        print(
            df[["fy", "fp", "filed", "start", "end", "days", "val", "form"]]
            .sort_values(["end", "filed"])
            .to_string(index=False)
        )


# %%
# 7. Retrieve annual observations
def get_annual_observations(tag, unit="USD") -> pd.DataFrame:
    concepts = facts["facts"]["us-gaap"][tag]

    df = pd.DataFrame(concepts["units"][unit])
    df = df[df["form"].eq("10-K")].copy()
    df = df.dropna(subset=["start", "end"])

    df["start"] = pd.to_datetime(df["start"])
    df["end"] = pd.to_datetime(df["end"])
    df["days"] = (df["end"] - df["start"]).dt.days

    df = df[(df["days"] >= 350) & (df["days"] <= 380)]

    df = df.sort_values("filed")
    df = df.drop_duplicates(subset=["start", "end"], keep="last")

    return df.set_index("end").sort_index()


def summarize_missing_years(s) -> list:
    if s.empty:
        return []

    years = set(s.index.year)

    expected_years = set(range(min(years), max(years) + 1))

    return sorted(expected_years - years)


# %%
# 8. Report tag coverage
def report_tag_coverage(tag: dict | str):

    if isinstance(tag, str):
        tag = {tag: tag}

    concepts = facts["facts"]["us-gaap"]

    for label, concept_tag in tag.items():
        print(f"\n---{label}---")
        print(concept_tag)

        if concept_tag not in concepts:
            print("Concept not found")
            continue

        s = get_annual_observations(concept_tag)

        if s.empty:
            print("No annual observations found")
            continue

        start_year = s["start"].dt.year
        end_year = s.index.year

        if (start_year == end_year).all():
            print("Start and end years are the same")
        else:
            print("Start and end years differ")

        print(f"FY range: {s.index.year.min()} ~ {s.index.year.max()}")
        print(f"Number of years: {len(s)}")
        print(f"Missing years: {summarize_missing_years(s)}")


# %%
# 9. Compare alternative XBRL tags
def report_series_comparison(
    series: dict[str, pd.Series], pairs: list[tuple[str, str]]
):
    for key_compare, key_target in pairs:
        comparison = pd.concat(
            [
                series[key_compare].rename(key_compare),
                series[key_target].rename(key_target),
            ],
            axis=1,
            join="inner",
        )
        print(f"\n--- {key_compare} vs {key_target} ---")
        if comparison.empty:
            print("No overlapping years")
            continue

        comparison["Difference"] = comparison[key_compare] - comparison[key_target]
        comparison["Diff %"] = comparison["Difference"] / comparison[key_target] * 100
        comparison.index = comparison.index.year
        comparison.index.name = "Year"

        money_cols = [key_compare, key_target, "Difference"]
        out = comparison[money_cols].div(1_000_000).map(lambda x: f"{x:,.0f}M")
        out["Diff %"] = comparison["Diff %"].map(lambda x: f"{x:+.2f}%")
        print(out.to_string())


def report_revenue_tag_checks():
    revenue_series = {
        key: get_annual_observations(tag)["val"]
        for key, tag in REVENUE_CANDIDATES.items()
    }
    # NaN wherever either tag lacks a year; drop so those rows don't reach the inner join.
    revenue_series["contract + collab"] = (
        revenue_series["contract"] + revenue_series["collab"]
    ).dropna()
    revenue_series["contract + collab + royalty"] = (
        revenue_series["contract"]
        + revenue_series["collab"]
        + revenue_series["royalty"]
    ).dropna()

    report_series_comparison(
        revenue_series,
        [
            ("revenues", "contract"),
            ("goods_net", "sales_net"),
            ("contract", "goods_net"),
            ("revenues", "contract + collab"),
            ("revenues", "contract + collab + royalty"),
        ],
    )
    report_tag_coverage({"royalty": REVENUE_CANDIDATES["royalty"]})


def report_opex_tag_checks():
    opex_series = {
        k: get_annual_observations(t)["val"] for k, t in OPEX_CANDIDATES.items()
    }
    report_series_comparison(
        opex_series,
        [
            ("iprd", "iprd_asset"),
            ("amortization", "amortization_alt"),
        ],
    )


# %%
# 11. Trace every filed version of a period across tags
def get_period_values(
    tags: dict[str, str], keys: list[str], end_dates: list[str]
) -> pd.DataFrame:
    us_gaap = facts["facts"]["us-gaap"]
    found = [(k, tags[k]) for k in keys if tags[k] in us_gaap]
    if not found:
        raise ValueError(f"None of {keys} found in us-gaap")

    df = pd.concat(
        pd.DataFrame(us_gaap[tag]["units"]["USD"]).assign(key=k) for k, tag in found
    )
    df = df[df["form"].eq("10-K") & df["end"].isin(end_dates)].copy()
    df["days"] = (pd.to_datetime(df["end"]) - pd.to_datetime(df["start"])).dt.days
    df = df[df["days"].between(350, 380)]
    return df.sort_values(["end", "filed"])[
        ["end", "key", "val", "fy", "filed", "accn"]
    ].reset_index(drop=True)


def format_millions(s: pd.Series, signed: bool = False) -> pd.Series:
    fmt = "{:+,.0f}M" if signed else "{:,.0f}M"
    return s.div(1_000_000).map(lambda x: "" if pd.isna(x) else fmt.format(x))


def report_restatements(
    df: pd.DataFrame, label: str, show: bool = True
) -> pd.DataFrame:
    df = df.sort_values(["key", "end", "filed"]).copy()
    grouped = df.groupby(["key", "end"])
    df["prev_val"] = grouped["val"].shift()
    df["change"] = df["val"] - df["prev_val"]
    df["pct"] = df["change"] / df["prev_val"].abs() * 100

    # A key whose first filing for a period is later than that period's first filing
    # was added afterward, e.g. a new line item introduced in a recast.
    key_first = grouped["filed"].transform("min")
    period_first = df.groupby("end")["filed"].transform("min")
    df["new_key"] = df["filed"].eq(key_first) & key_first.gt(period_first)

    flagged = df[df["change"].fillna(0).ne(0) | df["new_key"]]
    if not show:
        return flagged
    if flagged.empty:
        print("No restatements found")
        return flagged

    period_shown = df.assign(
        val=format_millions(df["val"]),
    )

    print(f"\n---{label} get_period_values---")
    print(period_shown[["end", "key", "val", "fy", "filed", "accn"]])

    flagged_shown = flagged.assign(
        prev_val=format_millions(flagged["prev_val"]),
        val=format_millions(flagged["val"]),
        change=format_millions(flagged["change"], signed=True),
        pct=flagged["pct"].map(lambda x: "" if pd.isna(x) else f"{x:+.2f}%"),
        new_key=flagged["new_key"].map({True: "new", False: ""}),
    )

    print(f"\n---{label} report_restatements---")
    print(
        flagged_shown[
            [
                "end",
                "key",
                "prev_val",
                "val",
                "change",
                "pct",
                "new_key",
                "filed",
                "accn",
            ]
        ].to_string(index=False)
    )
    return flagged


def find_reclassifications(
    a: pd.DataFrame,
    b: pd.DataFrame,
    name_a: str,
    name_b: str,
    tolerance: float = 2_000_000,
    show: bool = True,
) -> pd.DataFrame:
    pairs = a.merge(b, on=["end", "accn"], suffixes=("_a", "_b"))
    pairs["net"] = pairs["change_a"] + pairs["change_b"]
    matched = pairs[pairs["net"].abs() <= tolerance]
    if not show:
        return matched
    if matched.empty:
        print("No offsetting restatements found")
        return matched

    shown = matched.assign(
        change_a=format_millions(matched["change_a"], signed=True),
        change_b=format_millions(matched["change_b"], signed=True),
        net=format_millions(matched["net"], signed=True),
    )
    print(f"\n---{name_a} vs {name_b}---")
    print(
        shown[
            ["end", "key_a", "change_a", "key_b", "change_b", "net", "accn"]
        ].to_string(index=False)
    )
    matched = pairs[pairs["net"].abs() <= tolerance]
    return matched


def report_moved_tag(matched: pd.DataFrame, every_value: list[str]) -> pd.DataFrame:
    every_value = every_value["val"].isin(matched["change_a"].abs())


def find_moved_line_item(
    matched: pd.DataFrame, candidates: pd.DataFrame, tolerance: float = 2_000_000
) -> pd.DataFrame:
    pool = candidates.drop_duplicates(["end", "key", "val"])
    pairs = matched[["end", "key_a", "change_a", "key_b", "change_b"]].merge(
        pool[["end", "key", "val", "filed"]], on="end"
    )
    pairs["gap"] = pairs["val"] - pairs["change_a"].abs()
    found = pairs[pairs["gap"].abs() <= tolerance]

    if found.empty:
        print("No line item matches the moved amount")
        return found

    shown = found.assign(
        change_a=format_millions(found["change_a"], signed=True),
        val=format_millions(found["val"]),
        gap=format_millions(found["gap"], signed=True),
    )
    print(f"\n---find replaced key---")
    print(
        shown[["end", "key_a", "change_a", "key", "val", "gap", "filed"]].to_string(
            index=False
        )
    )
    return found


END_DATES = ["2021-12-31", "2022-12-31", "2023-12-31"]
REVENUE_KEYS = ["revenues", "contract", "collab", "royalty"]


# %%
# 12. Build annual series using a fallback tag
def build_annual_with_fallback(*tags: str) -> pd.DataFrame:
    frames = [
        pd.DataFrame({"val": get_annual_observations(t)["val"], "source": t})
        for t in tags
    ]
    # Earlier tags take priority; later tags only fill years the earlier ones lack.
    result = frames[0]
    for frame in frames[1:]:
        result = result.combine_first(frame)
    return result.sort_index()


def build_adjusted(
    series: pd.Series, royalty: pd.Series, first_new_basis: pd.Timestamp, sign: int
) -> pd.DataFrame:
    # Before the recast, royalty sat in other income, not revenue. sign=+1 adds it to
    # revenue, sign=-1 removes it from other, so both lines match the current basis.
    out = series.to_frame("val")
    old_basis = out.index < first_new_basis
    out["royalty_shift"] = sign * royalty.reindex(out.index).where(old_basis)
    out["val_adjusted"] = out["val"].where(
        ~old_basis, out["val"] + out["royalty_shift"]
    )
    out["val_adjusted"] = out["val_adjusted"].fillna(out["val"])
    return out


revenue = build_annual_with_fallback(
    REVENUE_CANDIDATES["revenues"],
    REVENUE_CANDIDATES["contract"],
    REVENUE_CANDIDATES["goods_net"],
    REVENUE_CANDIDATES["sales_net"],
)

revenue = build_annual_with_fallback(
    REVENUE_CANDIDATES["revenues"],
    REVENUE_CANDIDATES["contract"],
    REVENUE_CANDIDATES["goods_net"],
    REVENUE_CANDIDATES["sales_net"],
)
gain = get_annual_observations("DeconsolidationGainOrLossAmount")["val"]
# Pfizer's 2019 consumer health JV gain (8.1B) is in pretax but not in the "other" tag.
# The tag is ~0 in every other year, so adding the full series only affects 2019.
other = get_annual_observations(TAG["other"])["val"]
other = other.add(gain, fill_value=0)
royalty = get_annual_observations(REVENUE_CANDIDATES["royalty"])["val"]

revenue_values = get_period_values(REVENUE_CANDIDATES, REVENUE_KEYS, END_DATES)
other_values = get_period_values(TAG, ["other"], END_DATES)
revenue_restatements = report_restatements(revenue_values, "revenue", show=False)
other_restatements = report_restatements(other_values, "other", show=False)

matched = find_reclassifications(
    revenue_restatements, other_restatements, "revenue", "other", show=False
)
first_new_basis = pd.to_datetime(matched["end"]).min()

revenue_adjusted = build_adjusted(revenue["val"], royalty, first_new_basis, sign=+1)
other_adjusted = build_adjusted(other, royalty, first_new_basis, sign=-1)

sold = build_annual_with_fallback(TAG["sold"], TAG["sold_alt"])

iprd = build_annual_with_fallback(
    OPEX_CANDIDATES["iprd_asset"], OPEX_CANDIDATES["iprd"]
)


# %%
# 13. Calculate financial statement metrics
def summarize_financial_metrics(
    revenue: pd.Series, other: pd.Series, cogs: pd.Series, rnd: pd.Series
) -> pd.DataFrame:
    pretax = get_annual_observations(TAG["pretax"])["val"]
    metrics = pd.DataFrame(
        {
            "revenue": revenue,
            "cogs": cogs,
            "gross_profit": revenue - cogs,
            # Pfizer reports no operating-income subtotal; strip the "other" bucket out of pretax.
            "operating_income": pretax - other,
        }
    )
    metrics["gross_margin_pct"] = metrics["gross_profit"] / metrics["revenue"] * 100
    metrics["operating_margin_pct"] = (
        metrics["operating_income"] / metrics["revenue"] * 100
    )
    metrics["rnd"] = rnd
    metrics["rnd_pct"] = metrics["rnd"] / metrics["revenue"] * 100
    return metrics


rnd = get_annual_observations(TAG["R&D"])["val"]
metrics = summarize_financial_metrics(
    revenue_adjusted["val_adjusted"], other_adjusted["val_adjusted"], sold["val"], rnd
)
money_cols = ["revenue", "cogs", "gross_profit", "operating_income"]
pct_cols = ["gross_margin_pct", "operating_margin_pct"]
shown = metrics[money_cols].apply(format_millions)
shown[pct_cols] = metrics[pct_cols].map(lambda x: "" if pd.isna(x) else f"{x:.1f}%")
shown.index = shown.index.year


# %%
# 14. Build annual series using a summarize_financial_metrics
def report_opex_reconciliation(implied_opex: pd.Series, lines: dict[str, pd.Series]):
    table = pd.concat(lines, axis=1)
    missing = table.isna()
    table["sum_lines"] = table.sum(axis=1)  # missing lines count as 0 here
    table["implied_opex"] = implied_opex
    table["unexplained"] = table["implied_opex"] - table["sum_lines"]

    shown = table.apply(format_millions)
    shown["missing_lines"] = missing.apply(
        lambda row: ", ".join(row.index[row]), axis=1
    )
    shown.index = shown.index.year
    print(shown.to_string())


reported = summarize_financial_metrics(
    revenue=revenue["val"],
    other=other,
    cogs=sold["val"],
    rnd=rnd,
)
opex_lines = {
    key: get_annual_observations(OPEX_CANDIDATES[key])["val"]
    for key in ["sga", "rnd", "amortization", "restructuring"]
}
opex_lines["iprd"] = iprd["val"]

# %%
# 15. Run selected reports
if __name__ == "__main__":
    SAVE = True
    if SAVE:
        with open(RAW_DIR / "pfizer_companyfacts.json", "w") as f:
            json.dump(facts, f)
        metrics.to_csv(PROCESSED_DIR / "pfizer_metrics.csv", index_label="end")

    SHOW_METADATA = False
    if SHOW_METADATA:
        print(company_codes)

    if SHOW_METADATA:
        report_dataset_metadata()

    VALIDATE_REVENUE = False
    if VALIDATE_REVENUE:
        report_tag_observations(TAG["sold"], [2014, 2015])
        report_revenue_tag_checks()

    SHOW_RESTATEMENTS = False
    if SHOW_RESTATEMENTS:
        report_restatements(revenue_values, "revenue")
        report_restatements(other_values, "other")
        find_reclassifications(
            revenue_restatements, other_restatements, "revenue", "other"
        )
        all_values = pd.concat([revenue_values, other_values], ignore_index=True)
        find_moved_line_item(matched, all_values)

    RUN_OPEX_RECONCILIATION = False
    if RUN_OPEX_RECONCILIATION:
        report_tag_coverage(OPEX_CANDIDATES)
        report_opex_tag_checks()
        report_opex_reconciliation(
            reported["gross_profit"] - reported["operating_income"], opex_lines
        )

    VALIDATE_2019 = False
    if VALIDATE_2019:
        TAG["gain"] = "DeconsolidationGainOrLossAmount"
        report_tag_coverage(TAG["gain"])
        print(format_millions(get_annual_observations(TAG["gain"])["val"]))

    SHOW_METRICS = True
    if SHOW_METRICS:
        print(shown.to_string())
