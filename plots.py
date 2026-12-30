# plots.py
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
import pandas as pd

PROCESSED_PATH = Path("data/processed/pfizer_metrics.csv")
FIGURE_DIR = Path("output")

SERIES_1 = "#257de0"
SERIES_2 = "#f47230"
SERIES_3 = "#00b894"
SERIES_4 = "#f2a600"
SURFACE = "#ffffff"
TEXT_PRIMARY = "#191919"
TEXT_SECONDARY = "#666666"
GRID = "#e5e5e5"

# All chart text lives here so every chart can be rendered in either language.
# "events" are years where the series changes scope or business mix (see README).
LABELS = {
    "ko": {
        "revenue_title": "화이자 매출액·매출총이익·영업이익",
        "revenue_ylabel": "금액 (십억 달러)",
        "revenue": "매출액",
        "gross_profit": "매출총이익",
        "operating_income": "영업이익",
        "margin_title": "화이자 매출총이익률·영업이익률",
        "margin_ylabel": "매출 대비 비율 (%)",
        "gross_margin": "매출총이익률",
        "operating_margin": "영업이익률",
        "index_title": "화이자 매출액·매출원가·연구개발비 지수",
        "index_ylabel": "지수 ({base}=100)",
        "index_series": {"revenue": "매출액", "cogs": "매출원가", "rnd": "연구개발비"},
        "rnd_title": "화이자 연구개발비와 매출 대비 비중",
        "rnd_amount_ylabel": "연구개발비 (십억 달러)",
        "rnd_pct_ylabel": "매출 대비 (%)",
        "bridge_title": "화이자 영업이익 변동 요인",
        "bridge_ylabel": "금액 (십억 달러)",
        "bridge_note": "막대: 영업이익에 미친 영향 (비용이 줄면 +)   괄호: 각 항목 자체의 증감",
        "bridge_steps": {
            "start": "영업이익",
            "revenue": "매출액",
            "cogs": "매출원가",
            "rnd": "연구개발비",
            "other_opex": "기타 영업비용\n(잔여)",
            "end": "영업이익",
        },
        "cost_title": "화이자 매출 대비 비용 구성",
        "cost_ylabel": "매출 대비 비율 (%)",
        "cost_parts": {
            "cogs": "매출원가",
            "rnd": "연구개발비",
            "other_opex": "기타 영업비용",
            "operating_income": "영업이익",
        },
        "events": {
            2010: "와이어스 인수",
            2018: "업존·컨슈머헬스 분리 반영",
            2021: "코로나 제품 매출",
        },
    },
    "en": {
        "revenue_title": "Pfizer revenue, gross profit and operating income",
        "revenue_ylabel": "USD billions",
        "revenue": "Revenue",
        "gross_profit": "Gross profit",
        "operating_income": "Operating income",
        "margin_title": "Pfizer gross and operating margin",
        "margin_ylabel": "Share of revenue (%)",
        "gross_margin": "Gross margin",
        "operating_margin": "Operating margin",
        "index_title": "Pfizer revenue, COGS and R&D indexed",
        "index_ylabel": "Index ({base} = 100)",
        "index_series": {"revenue": "Revenue", "cogs": "COGS", "rnd": "R&D"},
        "rnd_title": "Pfizer R&D spending and R&D as a share of revenue",
        "rnd_amount_ylabel": "R&D (USD billions)",
        "rnd_pct_ylabel": "Share of revenue (%)",
        "bridge_title": "Pfizer operating income bridge",
        "bridge_ylabel": "USD billions",
        "bridge_note": "Bars: effect on operating income (a cost that falls shows as +)   Brackets: change in the line itself",
        "bridge_steps": {
            "start": "Operating income",
            "revenue": "Revenue",
            "cogs": "COGS",
            "rnd": "R&D",
            "other_opex": "Other opex\n(residual)",
            "end": "Operating income",
        },
        "cost_title": "Pfizer cost structure as a share of revenue",
        "cost_ylabel": "Share of revenue (%)",
        "cost_parts": {
            "cogs": "COGS",
            "rnd": "R&D",
            "other_opex": "Other operating expenses",
            "operating_income": "Operating income",
        },
        "events": {
            2010: "Wyeth acquisition",
            2018: "Upjohn/Consumer Health recast",
            2021: "COVID products",
        },
    },
}

# Malgun Gothic covers Korean on Windows; DejaVu Sans is the fallback elsewhere.
plt.rcParams["font.family"] = ["Malgun Gothic", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False  # Malgun Gothic has no Unicode minus sign


def style_axes(ax, years: pd.Index):
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(GRID)
    ax.tick_params(colors=TEXT_SECONDARY)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    # Whole years only, and no ticks past the data (the margin chart widens the axis for labels).
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))
    ax.set_xticks([t for t in ax.get_xticks() if years.min() <= t <= years.max()])


def mark_events(ax, years: pd.Index, events: dict[int, str]):
    visible = [
        (y, label)
        for y, label in sorted(events.items())
        if years.min() <= y <= years.max()
    ]
    for i, (year, label) in enumerate(visible):
        ax.axvline(year, color=TEXT_SECONDARY, linestyle="--", linewidth=0.8)
        # Alternate label heights so events a few years apart don't overlap.
        height = 1 if i % 2 == 0 else 0.93
        ax.annotate(
            label,
            xy=(year, height),
            xycoords=("data", "axes fraction"),
            xytext=(4, -2),
            textcoords="offset points",
            va="top",
            fontsize=8,
            color=TEXT_SECONDARY,
        )


def plot_revenue(metrics: pd.DataFrame, lang: str) -> plt.Figure:
    text = LABELS[lang]
    years = metrics.index.year
    fig, ax = plt.subplots(figsize=(9, 4.5))
    # Same unit (USD), so all three share one axis; the margin chart shows the same lines as ratios.
    series = {
        text["revenue"]: ("revenue", SERIES_1),
        text["gross_profit"]: ("gross_profit", SERIES_2),
        text["operating_income"]: ("operating_income", SERIES_3),
    }
    for label, (column, color) in series.items():
        s = metrics[column].dropna() / 1e9
        ax.plot(s.index.year, s, color=color, linewidth=2, marker="o", markersize=5)
        # Label each line at its last point instead of using a legend.
        ax.annotate(
            label,
            xy=(s.index.year[-1], s.iloc[-1]),
            xytext=(6, 0),
            textcoords="offset points",
            va="center",
            fontsize=9,
            color=TEXT_PRIMARY,
        )
    # Leave room on the right for the end labels and at the top for the event labels.
    span = years.max() - years.min()
    ax.set_xlim(right=years.max() + span * 0.18)
    ax.set_ylim(bottom=0, top=metrics["revenue"].max() / 1e9 * 1.15)
    ax.set_title(
        f"{text['revenue_title']} ({years.min()}–{years.max()})",
        loc="left",
        color=TEXT_PRIMARY,
    )
    ax.set_ylabel(text["revenue_ylabel"], color=TEXT_SECONDARY)
    style_axes(ax, years)
    mark_events(ax, years, text["events"])
    fig.tight_layout()
    return fig


def plot_margins(metrics: pd.DataFrame, lang: str) -> plt.Figure:
    text = LABELS[lang]
    years = metrics.index.year
    fig, ax = plt.subplots(figsize=(9, 4.5))
    series = {
        text["gross_margin"]: ("gross_margin_pct", SERIES_1),
        text["operating_margin"]: ("operating_margin_pct", SERIES_2),
    }
    for label, (column, color) in series.items():
        s = metrics[column].dropna()
        ax.plot(s.index.year, s, color=color, linewidth=2, marker="o", markersize=5)
        # Label each line at its last point instead of using a legend.
        ax.annotate(
            label,
            xy=(s.index.year[-1], s.iloc[-1]),
            xytext=(6, 0),
            textcoords="offset points",
            va="center",
            fontsize=9,
            color=TEXT_PRIMARY,
        )
    # Leave room on the right for the end labels and at the top for the event labels.
    span = years.max() - years.min()
    ax.set_xlim(right=years.max() + span * 0.18)
    ax.set_ylim(
        bottom=0,
        top=metrics[["gross_margin_pct", "operating_margin_pct"]].max().max() * 1.15,
    )
    ax.set_title(
        f"{text['margin_title']} ({years.min()}–{years.max()})",
        loc="left",
        color=TEXT_PRIMARY,
    )
    ax.set_ylabel(text["margin_ylabel"], color=TEXT_SECONDARY)
    style_axes(ax, years)
    mark_events(ax, years, text["events"])
    fig.tight_layout()
    return fig


def plot_growth_index(metrics: pd.DataFrame, lang: str) -> plt.Figure:
    text = LABELS[lang]
    columns = list(text["index_series"])
    data = metrics[columns].dropna()
    years = data.index.year
    base_year = years.min()
    # Index every series to its first year so growth is comparable regardless of size;
    # year-over-year % would be dominated by single jumps (e.g. COGS +263% in 2021).
    index = data / data.iloc[0] * 100

    fig, ax = plt.subplots(figsize=(9, 4.5))
    for (column, label), color in zip(
        text["index_series"].items(), [SERIES_1, SERIES_2, SERIES_3]
    ):
        ax.plot(
            years,
            index[column],
            color=color,
            linewidth=2,
            marker="o",
            markersize=5,
            label=label,
        )
    ax.axhline(100, color=TEXT_SECONDARY, linewidth=0.8)
    ax.set_ylim(bottom=0, top=index.max().max() * 1.15)
    ax.set_title(
        f"{text['index_title']} ({years.min()}–{years.max()})",
        loc="left",
        color=TEXT_PRIMARY,
    )
    ax.set_ylabel(text["index_ylabel"].format(base=base_year), color=TEXT_SECONDARY)
    style_axes(ax, years)
    mark_events(ax, years, text["events"])
    ax.legend(
        loc="upper left",
        bbox_to_anchor=(1.01, 1),
        frameon=False,
        labelcolor=TEXT_PRIMARY,
    )
    fig.tight_layout()
    return fig


def plot_rnd(metrics: pd.DataFrame, lang: str) -> plt.Figure:
    text = LABELS[lang]
    years = metrics.index.year
    # Amount and share have different units, so they get separate panels instead of two y-axes.
    fig, (ax_amount, ax_pct) = plt.subplots(
        2, 1, figsize=(9, 6), sharex=True, gridspec_kw={"height_ratios": [3, 2]}
    )
    ax_amount.bar(years, metrics["rnd"] / 1e9, width=0.6, color=SERIES_1)
    ax_amount.set_ylabel(text["rnd_amount_ylabel"], color=TEXT_SECONDARY)
    ax_amount.set_ylim(bottom=0, top=metrics["rnd"].max() / 1e9 * 1.2)
    ax_amount.set_title(
        f"{text['rnd_title']} ({years.min()}–{years.max()})",
        loc="left",
        color=TEXT_PRIMARY,
    )

    ax_pct.plot(
        years, metrics["rnd_pct"], color=SERIES_1, linewidth=2, marker="o", markersize=5
    )
    ax_pct.set_ylabel(text["rnd_pct_ylabel"], color=TEXT_SECONDARY)
    ax_pct.set_ylim(bottom=0, top=metrics["rnd_pct"].max() * 1.2)

    for ax in (ax_amount, ax_pct):
        style_axes(ax, years)
    mark_events(ax_amount, years, text["events"])
    for year in text["events"]:
        if years.min() <= year <= years.max():
            ax_pct.axvline(year, color=TEXT_SECONDARY, linestyle="--", linewidth=0.8)
    fig.tight_layout()
    return fig


def build_income_bridge(metrics: pd.DataFrame, start: int, end: int) -> pd.Series:
    by_year = metrics.groupby(metrics.index.year).first()
    a, b = by_year.loc[start], by_year.loc[end]
    other_opex_a = a["gross_profit"] - a["operating_income"] - a["rnd"]
    other_opex_b = b["gross_profit"] - b["operating_income"] - b["rnd"]
    # Costs enter with a minus sign: a cost that falls adds to operating income.
    bridge = pd.Series(
        {
            "revenue": b["revenue"] - a["revenue"],
            "cogs": -(b["cogs"] - a["cogs"]),
            "rnd": -(b["rnd"] - a["rnd"]),
            "other_opex": -(other_opex_b - other_opex_a),
        }
    )
    # Revenue, COGS and R&D are reported tags; other opex is the residual
    # (gross profit - operating income - R&D), so the steps always sum to the change.
    return bridge


def plot_income_bridge(
    metrics: pd.DataFrame, start: int, end: int, lang: str
) -> plt.Figure:
    text = LABELS[lang]
    steps = text["bridge_steps"]
    by_year = metrics.groupby(metrics.index.year).first()
    bridge = build_income_bridge(metrics, start, end) / 1e9
    start_val = by_year.loc[start, "operating_income"] / 1e9
    end_val = by_year.loc[end, "operating_income"] / 1e9

    # Bars show the effect on operating income; the brackets show how the line itself moved,
    # so a falling cost reads as "(-8.9)" under a "+8.9" bar instead of looking like an error.
    line_change = bridge.where(bridge.index == "revenue", -bridge)
    step_labels = [f"{steps[k]}\n({line_change[k]:+.1f})" for k in bridge.index]
    labels = [f"{steps['start']}\n{start}"] + step_labels + [f"{steps['end']}\n{end}"]
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.bar(0, start_val, width=0.6, color=SERIES_1)
    level = start_val
    for i, value in enumerate(bridge, start=1):
        # Each step floats from the running total and shows its effect on operating income:
        # positive = it raised operating income (a cost that fell counts as positive).
        ax.bar(
            i,
            value,
            bottom=level,
            width=0.6,
            color=SERIES_3 if value >= 0 else SERIES_2,
        )
        ax.annotate(
            f"{value:+.1f}",
            xy=(i, level + max(value, 0)),
            xytext=(0, 3),
            textcoords="offset points",
            ha="center",
            fontsize=9,
            color=TEXT_PRIMARY,
        )
        level += value
    ax.bar(len(bridge) + 1, end_val, width=0.6, color=SERIES_1)
    for x, value in [(0, start_val), (len(bridge) + 1, end_val)]:
        ax.annotate(
            f"{value:.1f}",
            xy=(x, value),
            xytext=(0, 3),
            textcoords="offset points",
            ha="center",
            fontsize=9,
            color=TEXT_PRIMARY,
        )

    ax.set_xticks(range(len(labels)), labels, fontsize=9)
    ax.set_title(
        f"{text['bridge_title']} ({start}→{end})", loc="left", color=TEXT_PRIMARY
    )
    ax.set_ylabel(text["bridge_ylabel"], color=TEXT_SECONDARY)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(GRID)
    ax.tick_params(colors=TEXT_SECONDARY)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.axhline(0, color=GRID, linewidth=0.8)
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.text(0.01, 0.01, text["bridge_note"], fontsize=8, color=TEXT_SECONDARY)
    return fig


def plot_cost_structure(metrics: pd.DataFrame, lang: str) -> plt.Figure:
    text = LABELS[lang]
    # Revenue = COGS + R&D + other operating expenses + operating income, exactly,
    # because operating expenses are derived as gross profit - operating income.
    parts = (
        pd.DataFrame(
            {
                "cogs": metrics["cogs"],
                "rnd": metrics["rnd"],
                "other_opex": metrics["gross_profit"]
                - metrics["operating_income"]
                - metrics["rnd"],
                "operating_income": metrics["operating_income"],
            }
        )
        .div(metrics["revenue"], axis=0)
        .mul(100)
        .dropna()
    )
    years = parts.index.year

    fig, ax = plt.subplots(figsize=(9, 5))
    bottom = pd.Series(0.0, index=parts.index)
    colors = [SERIES_1, SERIES_2, SERIES_3, SERIES_4]
    for (column, label), color in zip(text["cost_parts"].items(), colors):
        # White edges keep a visible gap between stacked segments.
        ax.bar(
            years,
            parts[column],
            bottom=bottom,
            width=0.7,
            color=color,
            edgecolor=SURFACE,
            linewidth=1,
            label=label,
        )
        bottom += parts[column]

    ax.set_title(
        f"{text['cost_title']} ({years.min()}–{years.max()})",
        loc="left",
        color=TEXT_PRIMARY,
    )
    ax.set_ylabel(text["cost_ylabel"], color=TEXT_SECONDARY)
    ax.set_ylim(0, bottom.max())
    style_axes(ax, years)
    # Reverse the legend so it reads top to bottom in the same order as the stack.
    handles, labels = ax.get_legend_handles_labels()
    ax.legend(
        handles[::-1],
        labels[::-1],
        loc="upper left",
        bbox_to_anchor=(1.01, 1),
        frameon=False,
        labelcolor=TEXT_PRIMARY,
    )
    fig.tight_layout()
    return fig


if __name__ == "__main__":
    metrics = pd.read_csv(PROCESSED_PATH, index_col="end", parse_dates=["end"])
    FIGURE_DIR.mkdir(exist_ok=True)
    for lang in LABELS:
        plot_revenue(metrics, lang).savefig(FIGURE_DIR / f"revenue_{lang}.png", dpi=150)
        plot_margins(metrics, lang).savefig(FIGURE_DIR / f"margins_{lang}.png", dpi=150)
        plot_rnd(metrics, lang).savefig(FIGURE_DIR / f"rnd_{lang}.png", dpi=150)
        plot_growth_index(metrics, lang).savefig(
            FIGURE_DIR / f"growth_index_{lang}.png", dpi=150
        )
        plot_cost_structure(metrics, lang).savefig(
            FIGURE_DIR / f"cost_structure_{lang}.png", dpi=150
        )
        # Bridge from the recent low point of operating income to the latest year.
        oi_by_year = metrics["operating_income"].groupby(metrics.index.year).first()
        recent = oi_by_year[oi_by_year.index >= oi_by_year.index.max() - 4]
        low_year, last_year = int(recent.idxmin()), int(oi_by_year.index.max())
        plot_income_bridge(metrics, low_year, last_year, lang).savefig(
            FIGURE_DIR / f"income_bridge_{lang}.png", dpi=150
        )
