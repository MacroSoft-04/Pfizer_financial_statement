# %%
# 1. Imports and configuration
import os

import requests, pandas as pd
from dotenv import load_dotenv
import numpy as np

# %%
# 2. Load SEC Company Facts data
load_dotenv()
HEADERS = {"User-Agent": os.environ["GM"]}
TARGET = "CIK0000078003"

url = f"https://data.sec.gov/api/xbrl/companyfacts/{TARGET}.json"
response = requests.get(url, headers=HEADERS)
response.raise_for_status()

facts = response.json()

TAG = {
    "Revenues": "Revenues",
    "R&D": "ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost",
    "pretax": "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
    "other": "OtherNonoperatingIncomeExpense",
    "sold": "CostOfGoodsAndServicesSold",
}


# %%
# 3. Define XBRL tags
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


report_dataset_metadata()


# %%
# 4. Find relevant XBRL tags
def find_matching_tags():
    us_gaap = facts["facts"]["us-gaap"]

    for tag in us_gaap:
        if "Revenue" in tag or "Sales" in tag:
            print(tag)


find_matching_tags()


# %%
# 5. Inspect observations for selected years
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


report_tag_observations(TAG["sold"], [2014, 2015])


# %%
# 6. Retrieve annual observations
def get_annual_observations(tag, unit="USD") -> pd.DataFrame:
    concepts = facts["facts"]["us-gaap"][tag]

    df = pd.DataFrame(concepts["units"][unit])
    df = df[df["form"].eq("10-K")].copy()
    df = df.dropna(subset=["start", "end"])

    df["start"] = pd.to_datetime(df["start"])
    df["end"] = pd.to_datetime(df["end"])
    df["days"] = (df["end"] - df["start"]).dt.days

    # companies don't necessarily follow the calendar year.
    df = df[(df["days"] >= 350) & (df["days"] <= 380)]

    # Keep the latest filed observation for each reporting period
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
# 7. Report tag coverage
def report_tag_coverage(tag: dict):
    concepts = facts["facts"]["us-gaap"]

    for label, concept_tag in tag.items():
        print(f"\n---{label}---")
        print(list(tag.values()))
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


report_tag_coverage({"pretax": TAG["pretax"]})

# %%
# 8. Report coverage of alternative tags
cost_alternative = ["costofgoods", "costofrevenue", "costofsales", "costofservices"]


def report_alternative_tag_coverage(tag):
    concepts = facts["facts"]["us-gaap"]
    cost_tags = [
        tag for tag in concepts if any(word in tag.lower() for word in cost_alternative)
    ]

    for tag in cost_tags:
        try:
            s = get_annual_observations(tag)
            print(f"\n{tag}: ")
            print(f"FY range: {s.index.year.min()} ~ {s.index.year.max()}")
            print(f"Number of years: {len(s)}")
            print(f"Missing years: {summarize_missing_years(s)}")
        except Exception as e:
            print(f"{tag}: {e}")


report_alternative_tag_coverage(TAG["sold"])


# %%
# 9. Compare alternative XBRL tags
def report_tag_comparision(compare: str, target: str):
    compare_tag = get_annual_observations(compare)["val"]
    target_tag = get_annual_observations(target)["val"]

    comparison = pd.concat(
        [compare_tag.rename(compare), target_tag.rename(target)], axis=1, join="inner"
    )

    comparison["Difference"] = comparison[compare] - comparison[target]

    comparison = comparison[comparison.index.year.isin(range(2012, 2018))]
    comparison.index = comparison.index.year
    comparison.index.name = "Year"

    comparison = comparison.div(1_000_000).round(0)
    comparison = comparison.map(lambda x: f"{x:,.0f}M")

    print(comparison.to_string())


report_tag_comparision("CostOfGoodsAndServicesSold", "CostOfGoodsSold")


# %%
# 10. Build annual Series using fallback tags
def build_annual_with_fallback(
    primary_tag: str, fallback_tag: str, fallback_years: list[int]
) -> pd.Series:
    primary = get_annual_observations(primary_tag)["val"]
    fallback = get_annual_observations(fallback_tag)["val"]

    result = primary.copy()

    fallback_values = fallback[fallback.index.year.isin(fallback_years)]

    result = pd.concat([primary, fallback_values])
    result = result.sort_index()
    return result


# %%
# 11. Calculate financial statement metrics
def summarize_financial_metrics():
    pretax = get_annual_observations(TAG["pretax"])["val"]
    other = get_annual_observations(TAG["other"])["val"]
    operating_income = pretax - other
    gross_profit = get_annual_observations(TAG["Revenues"]) - get_annual_observations(
        TAG["sold"]
    )


sold = build_annual_with_fallback(
    "CostOfGoodsAndServicesSold", "CostOfGoodsSold", [2014, 2015]
)
# %%
# 12. Run selected reports
if __name__ == "__main__":
    summarize_financial_metrics()
