# Pfizer Financial Statement Analysis (SEC XBRL, 2007–2025)

A Python pipeline that pulls Pfizer's annual figures from the SEC XBRL API, stitches
together tags that changed over the years, validates the result, and charts how
revenue, margins, costs and R&D evolved through the Wyeth acquisition, the 2018–2020
spin-offs and the COVID product cycle.

## How it works

| Step | File | What it does |
|---|---|---|
| 1. Build | `look_up.py` | Fetches company facts, stitches revenue/COGS tags, applies adjustments, saves `data/processed/pfizer_metrics.csv` |
| 2. Validate | `validate.py` | Runs offline on the saved CSV/JSON: arithmetic checks and year-over-year outlier flags (Tukey's IQR rule, k = 1.5) |
| 3. Summarize | `summary.py` | Cost shares and revenue changes quoted below; saves `data/processed/pfizer_cost_shares.csv` |
| 4. Chart | `plots.py` | Writes Korean and English charts to `output/` |

```bash
pip install pandas requests python-dotenv matplotlib
# .env: GM="Your Name your_email@example.com"   (SEC requires a User-Agent with contact info)
python look_up.py
python validate.py
python summary.py
python plots.py
```

## Findings

![Revenue, gross profit and operating income](output/revenue_en.png)

- **Low COGS, high operating costs (2009–2020).** COGS was 17–23% of revenue, so gross
  margin stayed around 80%. Gross margin only subtracts COGS; other operating expenses
  (37–48%) and R&D (13–21%) come out only in operating margin, which ranged from 14% to
  29% (median 23%).
- **COVID changed the cost structure.** Revenue rose 94% in 2021 and another 23% in 2022.
  COGS jumped to 34–42% of revenue in 2021–2023, so gross margin fell from ~80% to 58–66%,
  but gross profit in dollars still rose sharply (34B in 2020 to 67B in 2022). In 2023
  revenue fell 41% and operating margin dropped to 2%.

Figures from `summary.py` (saved to `data/processed/pfizer_cost_shares.csv`).

![Cost structure](output/cost_structure_en.png)

- **R&D held up through the COVID cycle.** When revenue fell 41% in 2023, R&D fell only 6.6%, after rising 19% and 10% in 2021–2022; Pfizer largely held its research spending through the COVID revenue cycle. R&D has eased from its 2022 peak (11.4B → 10.4B in 2025) but remains above pre-COVID levels, both in dollars and as a share of revenue (17–18% vs. a 2009–2020 median of 15%).

![R&D](output/rnd_en.png)

- **The 2023→2025 profit recovery came mostly from lower COGS.** Operating income rose from
  1.3B to 14.2B: lower COGS +8.9B, higher revenue +3.0B, lower R&D +0.2B, lower other opex
  +0.8B (residual). In 2025 revenue fell slightly, but every cost line fell too.

![Operating income bridge](output/income_bridge_en.png)

## Takeaways

1. **Most of Pfizer's cost base sits below gross profit.** 
  Before COVID, COGS was about 20%
   of revenue while R&D and other operating expenses together were about 55–65%. Operating
   margin, not gross margin, is where changes in Pfizer's profitability show up.
2. **COVID was a volume shock, not a margin gain.** 
  Revenue nearly doubled, but gross margin
   fell from ~80% to 58–66%. Profit grew in dollars because of volume; when the volume went
   away in 2023, operating margin fell to 2%.
3. **The 2023→2025 recovery came mainly from lower COGS.** 
   Operating income rose by 12.9B: 8.9B from lower COGS and 3.0B from higher revenue (bridge chart). Revenue grew 6.8% in 2024 and fell 1.6% in 2025 (data/processed/pfizer_changes.csv), so the recovery so far rests more on costs than on sales growth.
4. **Research spending was protected.** 
   R&D fell far less than revenue in 2023 and remains
   above pre-COVID levels, though it has eased from its 2022 peak.

**Open questions** (not answerable from this dataset)
- Is Pfizer's R&D intensity high or low **compared with peers**? Needs a peer group.
- Which **products** drove revenue after 2023 (COVID vs. non-COVID)? Needs the 10-K product
  revenue tables, which the companyfacts API does not include.
- How much growth investment goes through **acquisitions** rather than R&D?

## Data quality

**Tag stitching**
- Revenue: `Revenues` (2020+) → `RevenueFromContractWithCustomer…` → `SalesRevenueGoodsNet`
  → `SalesRevenueNet` (2007+). Every handoff year matches exactly.
- COGS 2014–2015 filled from `CostOfGoodsSold`. 2016–2017 were recast by ≤0.11% in the
  FY2018 10-K, so the series mixes original (≤2015) and restated (2016+) figures.

**Corrections and adjustments**
- **2019 operating income:** an 8.1B gain on the consumer health joint venture
  (`DeconsolidationGainOrLossAmount`) sat in pretax income but not in the "other income"
  tag, inflating 2019 operating margin to 37.2%. It was found by a top-down vs. bottom-up
  operating expense reconciliation and moved out of operating income (margin now ~18%).
- **Royalty reclassification:** in the FY2024 10-K (accn 0000078003-25-000054) Pfizer moved
  royalty income from other income into revenue and restated 2022–2023. Detected as
  offsetting changes in the same filing (revenue +845M / other −845M for 2022, ±1,057M for
  2023), matching the royalty amounts.

**Flagged years (all explained)**

| Year | Flag | Explanation |
|---|---|---|
| 2010 | revenue +32%, implied opex +37% | Wyeth acquisition |
| 2012 | implied opex −20% | integration costs winding down, divestitures |
| 2018 | revenue −22% | Upjohn / Consumer Health recast out of revenue (scope change) |
| 2021–2023 | revenue +94%, +23%, −41% | COVID products, then demand collapse |
| 2023–2024 | operating margin −33pp, +17pp | COVID revenue collapse with higher COGS, then recovery |

**Known limitations**
- Operating income is derived as pretax income − other income; Pfizer reports no
  operating income subtotal.
- Revenue scope changes (2010, 2018) are documented but not adjusted.
- Some expense tags have gaps (amortization 2016–2018 and 2025) or are rounded; they are
  used only for validation, not in the metrics.
- Segment data is not available from the companyfacts API (dimensional facts are excluded).