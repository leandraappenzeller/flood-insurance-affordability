"""
10_FIGURES.PY — Descriptive figures for the analysis dataset
==============================================================
INPUT:  data/processed/nfip_sfh_analysis.parquet  (03_nfip_filters_applied.py)
        data/raw/acs_B19013_{YEAR}.parquet  (ACS median household income)
        data/raw/acs_B19001_{YEAR}.parquet  (ACS household income distribution)
        data/raw/acs_B25003_{YEAR}.parquet  (ACS tenure: owner vs. renter)
        data/raw/acs_B25091_{YEAR}.parquet  (ACS mortgage status of owner-occupied units)
        data/raw/acs_B17001_{YEAR}.parquet  (ACS poverty status)
        data/processed/fiar_unmatched_tracts.csv  (07_fiar.py, Step D drops)
OUTPUT: output/figures/*.png

Figures:
  income_distribution_by_state_B19013 — B19013 median household income
  histogram, per state (50 states + DC), 2023 vs. 2024.
  income_distribution_national — B19001 household income distribution, all
  50 states + DC, 2023 vs. 2024.
  owner_occupied_share_by_state_B25003 — B25003 owner-occupied share of
  housing units (owner_occupied / tenure_total), per state (50 states +
  DC), 2023 vs. 2024.
  free_and_clear_share_by_state_B25091 — B25091 free-and-clear share of
  owner-occupied units (without_mortgage / owner_units_total), per state
  (50 states + DC), 2023 vs. 2024.
  poverty_share_by_state_B17001 — B17001 share of population below the
  poverty level (below_poverty / poverty_total), per state (50 states +
  DC), 2023 vs. 2024.
  nfip_policies_per_tract_distribution — histogram of in-force NFIP
  policies per census tract before the minimum-policies filter, with
  vertical lines at candidate MIN_POLICIES_PER_TRACT thresholds (3, 5, 10);
  one panel per analysis year. Used to evaluate the sensitivity of the
  sample to the threshold choice.
  acs_mismatch_by_state_{YEAR} — two figures (2023, 2024), one each. Number
  of Step D ACS-unmatched tracts per state, stacked by cause (territory /
  CT county reorg / ACS income suppressed / 2010-vs-2020 tract-vintage
  mismatch / other).
  tract_corr_income_vs_fiar_median — scatter plot of median household income
  (B19013, x-axis, in USD thousands) vs. FIAR_median (y-axis, as %), one
  panel per analysis year. OLS trend line with Pearson r and p-value.
  tract_corr_income_vs_fiar_choi — same as above but for FIAR_mean
  (mean premium / median household income; Choi et al. 2024 analog).
  tract_corr_poverty_vs_flood_risk_by_hazard — scatter of poverty share
  (ACS B17001, x-axis, as %) vs. FEMA NRI EAL Score (y-axis, 0–100) for
  three flood hazard types: Coastal Flooding (CFLD), Inland Flooding (IFLD),
  Tsunami (TSUN). Different colors and markers per hazard; OLS trend line
  with Pearson r per hazard; only tracts where the hazard is applicable.
  tract_corr_income_vs_fiar_median_by_contents — same x/y axes as
  tract_corr_income_vs_fiar_median but colour-coded by contents coverage:
  building-only tracts (share_with_contents == 0) vs. tracts with ≥1
  contents policy (share_with_contents > 0). FEMA NRI vintage shown in
  subtitle for reference. One panel per analysis year.
  tract_corr_income_vs_fiar_choi_by_contents — same as above for FIAR_mean
  (Choi et al. 2024 analog).
"""

# %%
# =============================================================
# SETUP
# =============================================================
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import YEARS, RAW_DATA_DIR, PROCESSED_DATA_DIR, OUTPUT_FIGURES_DIR, MIN_POLICIES_PER_TRACT

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import duckdb
from scipy import stats

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR  = os.path.join(BASE_DIR, RAW_DATA_DIR)
FIG_DIR  = os.path.join(BASE_DIR, OUTPUT_FIGURES_DIR)
os.makedirs(FIG_DIR, exist_ok=True)

# B19001 income bins, in order, with display labels
B19001_BINS = {
    "hh_lt10k":     "<10k",
    "hh_10k_15k":   "10-15k",
    "hh_15k_20k":   "15-20k",
    "hh_20k_25k":   "20-25k",
    "hh_25k_30k":   "25-30k",
    "hh_30k_35k":   "30-35k",
    "hh_35k_40k":   "35-40k",
    "hh_40k_45k":   "40-45k",
    "hh_45k_50k":   "45-50k",
    "hh_50k_60k":   "50-60k",
    "hh_60k_75k":   "60-75k",
    "hh_75k_100k":  "75-100k",
    "hh_100k_125k": "100-125k",
    "hh_125k_150k": "125-150k",
    "hh_150k_200k": "150-200k",
    "hh_200k_plus": "200k+",
}

print("Script started.")


# %%
# =============================================================
# FIGURE: national household income distribution (B19001)
# =============================================================

bin_cols = list(B19001_BINS.keys())
bar_width = 0.8 / len(YEARS)
x = range(len(bin_cols))

fig, ax = plt.subplots(figsize=(10, 6))

for i, year in enumerate(YEARS):
    b19001 = pd.read_parquet(
        os.path.join(RAW_DIR, f"acs_B19001_{year}.parquet"),
        columns=bin_cols,
    )
    bin_totals = b19001[bin_cols].sum()

    offset = (i - (len(YEARS) - 1) / 2) * bar_width
    ax.bar(
        [xi + offset for xi in x], bin_totals.to_numpy(dtype=float),
        width=bar_width, label=str(year),
    )

ax.set_xticks(list(x))
ax.set_xticklabels(list(B19001_BINS.values()), rotation=45, ha="right")
ax.set_xlabel("Household income bracket (USD)")
ax.set_ylabel("Number of households")
ax.set_title("B19001: National household income distribution")
ax.legend(title="Analysis year")

fig.tight_layout()
output_path = os.path.join(FIG_DIR, "income_distribution_national.png")
fig.savefig(output_path, dpi=150)
plt.close(fig)

print(f"Saved: {output_path}")


# %%
# =============================================================
# FIGURE: owner-occupied share of housing units, by state (B25003)
# =============================================================

state_ratios = {}
for year in YEARS:
    b25003 = pd.read_parquet(
        os.path.join(RAW_DIR, f"acs_B25003_{year}.parquet"),
        columns=["state_abbr", "tenure_total", "owner_occupied"],
    )
    state_totals = b25003.groupby("state_abbr")[["tenure_total", "owner_occupied"]].sum()
    state_ratios[year] = state_totals["owner_occupied"] / state_totals["tenure_total"]

ratio_df = pd.DataFrame(state_ratios)
sort_col = ratio_df.columns[-1]
ratio_df = ratio_df.sort_values(by=[sort_col])

bar_height = 0.8 / len(YEARS)
y = range(len(ratio_df))

fig, ax = plt.subplots(figsize=(8, 14))

for i, year in enumerate(YEARS):
    offset = (i - (len(YEARS) - 1) / 2) * bar_height
    ax.barh(
        [yi + offset for yi in y], ratio_df[year].to_numpy(dtype=float),
        height=bar_height, label=str(year),
    )

ax.set_yticks(list(y))
ax.set_yticklabels(ratio_df.index.tolist())
ax.set_xlim(0, 1)
ax.set_xlabel("Owner-occupied share of housing units (owner_occupied / tenure_total)")
ax.set_ylabel("State")
ax.set_title("B25003: Owner-occupied share of housing units, by state")
ax.legend(title="Analysis year")

fig.tight_layout()
output_path = os.path.join(FIG_DIR, "owner_occupied_share_by_state_B25003.png")
fig.savefig(output_path, dpi=150)
plt.close(fig)

print(f"Saved: {output_path}")


# %%
# =============================================================
# FIGURE: free-and-clear share of owner-occupied units, by state (B25091)
# =============================================================

state_ratios = {}
for year in YEARS:
    b25091 = pd.read_parquet(
        os.path.join(RAW_DIR, f"acs_B25091_{year}.parquet"),
        columns=["state_abbr", "owner_units_total", "without_mortgage"],
    )
    state_totals = b25091.groupby("state_abbr")[["owner_units_total", "without_mortgage"]].sum()
    state_ratios[year] = state_totals["without_mortgage"] / state_totals["owner_units_total"]

ratio_df = pd.DataFrame(state_ratios)
sort_col = ratio_df.columns[-1]
ratio_df = ratio_df.sort_values(by=[sort_col])

bar_height = 0.8 / len(YEARS)
y = range(len(ratio_df))

fig, ax = plt.subplots(figsize=(8, 14))

for i, year in enumerate(YEARS):
    offset = (i - (len(YEARS) - 1) / 2) * bar_height
    ax.barh(
        [yi + offset for yi in y], ratio_df[year].to_numpy(dtype=float),
        height=bar_height, label=str(year),
    )

ax.set_yticks(list(y))
ax.set_yticklabels(ratio_df.index.tolist())
ax.set_xlim(0, 1)
ax.set_xlabel("Free-and-clear share of owner-occupied units (without_mortgage / owner_units_total)")
ax.set_ylabel("State")
ax.set_title("B25091: Free-and-clear share of owner-occupied units, by state")
ax.legend(title="Analysis year")

fig.tight_layout()
output_path = os.path.join(FIG_DIR, "free_and_clear_share_by_state_B25091.png")
fig.savefig(output_path, dpi=150)
plt.close(fig)

print(f"Saved: {output_path}")


# %%
# =============================================================
# FIGURE: poverty share of population, by state (B17001)
# =============================================================

state_ratios = {}
for year in YEARS:
    b17001 = pd.read_parquet(
        os.path.join(RAW_DIR, f"acs_B17001_{year}.parquet"),
        columns=["state_abbr", "poverty_total", "below_poverty"],
    )
    state_totals = b17001.groupby("state_abbr")[["poverty_total", "below_poverty"]].sum()
    state_ratios[year] = state_totals["below_poverty"] / state_totals["poverty_total"]

ratio_df = pd.DataFrame(state_ratios)
sort_col = ratio_df.columns[-1]
ratio_df = ratio_df.sort_values(by=[sort_col])

bar_height = 0.8 / len(YEARS)
y = range(len(ratio_df))

fig, ax = plt.subplots(figsize=(8, 14))

for i, year in enumerate(YEARS):
    offset = (i - (len(YEARS) - 1) / 2) * bar_height
    ax.barh(
        [yi + offset for yi in y], ratio_df[year].to_numpy(dtype=float),
        height=bar_height, label=str(year),
    )

ax.set_yticks(list(y))
ax.set_yticklabels(ratio_df.index.tolist())
ax.set_xlim(0, 1)
ax.set_xlabel("Poverty share of population (below_poverty / poverty_total)")
ax.set_ylabel("State")
ax.set_title("B17001: Poverty share of population, by state")
ax.legend(title="Analysis year")

fig.tight_layout()
output_path = os.path.join(FIG_DIR, "poverty_share_by_state_B17001.png")
fig.savefig(output_path, dpi=150)
plt.close(fig)

print(f"Saved: {output_path}")

# %%
# =============================================================
# FIGURE: tract-level correlation — owner-occupied rate vs. free-and-clear rate
# =============================================================

fig, axes = plt.subplots(1, len(YEARS), figsize=(6 * len(YEARS), 6), sharey=True)
if len(YEARS) == 1:
    axes = [axes]

for ax, year in zip(axes, YEARS):
    b25003 = pd.read_parquet(
        os.path.join(RAW_DIR, f"acs_B25003_{year}.parquet"),
        columns=["fips11", "tenure_total", "owner_occupied"],
    )
    b25091 = pd.read_parquet(
        os.path.join(RAW_DIR, f"acs_B25091_{year}.parquet"),
        columns=["fips11", "owner_units_total", "without_mortgage"],
    )

    df = b25003.merge(b25091, on="fips11")
    df = df.dropna(subset=["tenure_total", "owner_occupied", "owner_units_total", "without_mortgage"])
    df = df[(df["tenure_total"] > 0) & (df["owner_units_total"] > 0)]

    df["owner_rate"] = df["owner_occupied"] / df["tenure_total"]
    df["fnc_rate"]   = df["without_mortgage"] / df["owner_units_total"]
    df = df[df["owner_rate"].between(0, 1) & df["fnc_rate"].between(0, 1)]

    corr = df[["owner_rate", "fnc_rate"]].corr().iloc[0, 1]

    ax.scatter(df["owner_rate"], df["fnc_rate"], alpha=0.08, s=3, rasterized=True, color="steelblue")

    m, b = np.polyfit(df["owner_rate"], df["fnc_rate"], 1)
    x_range = np.array([0.0, 1.0])
    ax.plot(x_range, m * x_range + b, color="red", linewidth=1.5, label=f"OLS  r = {corr:.2f}")

    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_xlabel("Owner-occupied rate")
    ax.set_title(f"ACS {year}")
    ax.legend(loc="upper left")

axes[0].set_ylabel("Free-and-clear rate")
fig.suptitle(
    "Tract-level correlation: owner-occupied rate vs. free-and-clear rate\n"
    "(B25003 × B25091, one dot = one Census tract)",
    y=1.02,
)
fig.tight_layout()
output_path = os.path.join(FIG_DIR, "tract_corr_owner_occupied_vs_free_and_clear.png")
fig.savefig(output_path, dpi=150, bbox_inches="tight")
plt.close(fig)

print(f"Saved: {output_path}")


# %%
# =============================================================
# FIGURE: NFIP policies per tract — threshold sensitivity
# =============================================================

_NFIP_ANALYSIS_FILE = "nfip_sfh_analysis.parquet"
_PROC_DIR           = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)
_THRESHOLDS         = [3, 5, 10]
_THRESH_COLORS      = ["#d62728", "#2ca02c", "#9467bd"]  # red, green, purple
_INDIVIDUAL_MAX     = 20  # individual bars 1–20; then 21–50 and 51+ are grouped

_counts_by_year: dict[int, np.ndarray] = {}
for year in YEARS:
    _path_sql = os.path.join(_PROC_DIR, _NFIP_ANALYSIS_FILE).replace("\\", "/")
    _con = duckdb.connect()
    _df  = _con.execute(f"""
        SELECT COUNT(*) AS n_policies
        FROM read_parquet('{_path_sql}')
        WHERE policyEffectiveDate  <= '{year}-12-31'
          AND policyTerminationDate >= '{year}-01-01'
        GROUP BY censusTract
    """).df()
    _con.close()
    _counts_by_year[year] = _df["n_policies"].to_numpy(dtype=int)

fig, axes = plt.subplots(1, len(YEARS), figsize=(8 * len(YEARS), 5), sharey=True)
if len(YEARS) == 1:
    axes = [axes]

_BAR_COLORS = ["steelblue", "darkorange"]

for ax, year, bcolor in zip(axes, YEARS, _BAR_COLORS):
    n = _counts_by_year[year]

    bar_counts  = [int((n == v).sum()) for v in range(1, _INDIVIDUAL_MAX + 1)]
    bar_counts += [int(((n > _INDIVIDUAL_MAX) & (n <= 50)).sum())]
    bar_counts += [int((n > 50).sum())]
    bar_labels  = [str(v) for v in range(1, _INDIVIDUAL_MAX + 1)] + ["21–50", "51+"]
    x_pos       = list(range(len(bar_counts)))

    ax.bar(x_pos, bar_counts, color=bcolor, alpha=0.75, width=0.8)
    y_top = max(bar_counts)

    for thresh, lc in zip(_THRESHOLDS, _THRESH_COLORS):
        # Line sits at the LEFT edge of the bar for `thresh` policies:
        # bar for k policies is at position k-1, so the cut is at k-1-0.5 = k-1.5
        x_cut        = thresh - 1.5
        pct_tracts   = 100.0 * float((n >= thresh).sum())  / float(len(n))
        pct_policies = 100.0 * float(n[n >= thresh].sum()) / float(n.sum())
        is_current   = (thresh == MIN_POLICIES_PER_TRACT)
        ax.axvline(x=x_cut, color=lc,
                   linestyle="-" if is_current else "--",
                   linewidth=2.0 if is_current else 1.4)
        label = (f"≥{thresh}{'*' if is_current else ''}\n"
                 f"{pct_tracts:.0f}% tracts\n"
                 f"{pct_policies:.0f}% policies")
        ax.text(x_cut + 0.15, y_top * 0.99, label,
                color=lc, fontsize=7.5, va="top", linespacing=1.35)

    ax.set_xticks([0, 4, 9, 14, 19, 20, 21])
    ax.set_xticklabels(["1", "5", "10", "15", "20", "21–50", "51+"],
                       rotation=30, ha="right")
    ax.set_xlabel("In-force NFIP policies per tract")
    ax.set_title(f"{year} — {len(n):,} tracts, {int(n.sum()):,} policies")

axes[0].set_ylabel("Number of tracts")
fig.suptitle(
    "Distribution of in-force NFIP policies per census tract (pre-filter)\n"
    "* = current MIN_POLICIES_PER_TRACT  |  dashed = alternative thresholds",
    y=1.02,
)
fig.tight_layout()
output_path = os.path.join(FIG_DIR, "nfip_policies_per_tract_distribution.png")
fig.savefig(output_path, dpi=150, bbox_inches="tight")
plt.close(fig)

print(f"Saved: {output_path}")


# %%
# =============================================================
# FIGURE: ACS mismatch (Step D drops) by state — one figure per year
# =============================================================
# Data: data/processed/fiar_unmatched_tracts.csv, written by 07_fiar.py's
# diagnose_unmatched_tracts(). Each unmatched tract is classified into one
# of four confirmed causes (see 07_fiar.py for the full explanation):
#   territory   — US territory, no ACS tract-level income data.
#   ct_reorg    — Connecticut's 8 legacy counties, replaced by 9 planning
#                 regions in the ACS tract universe.
#   suppressed  — the tract DOES exist in the raw ACS extract, but
#                 06_acs_filters_applied.py dropped it for suppressed/missing
#                 median_hh_income — not a geography mismatch at all.
#   vintage     — 2010-vs-2020 Census tract-boundary mismatch: the tract was
#                 never published under this ACS vintage (the dominant cause
#                 nationally).
# "other" (unexplained) is included for completeness but was empty in the
# 2026-06-19 production run.

_UNMATCHED_FILENAME = "fiar_unmatched_tracts.csv"
_unmatched_path     = os.path.join(_PROC_DIR, _UNMATCHED_FILENAME)

df_unmatched = pd.read_csv(_unmatched_path)

_CATEGORY_ORDER  = ["territory", "ct_reorg", "suppressed", "vintage", "other"]
_CATEGORY_LABELS = {
    "territory":  "Territory (AS/GU/MP/PR/VI)",
    "ct_reorg":   "CT county reorg (8 -> 9 regions)",
    "suppressed": "ACS income suppressed (exists in raw ACS)",
    "vintage":    "Tract-vintage mismatch (2010 vs 2020)",
    "other":      "Other/unexplained",
}
_CATEGORY_COLORS = {
    "territory":  "#7f7f7f",
    "ct_reorg":   "#ff7f0e",
    "suppressed": "#2ca02c",
    "vintage":    "#1f77b4",
    "other":      "#d62728",
}

for year in YEARS:
    df_year = df_unmatched[df_unmatched["year"] == year]
    pivot = (
        df_year.groupby(["propertyState", "category"])["fips11"]
        .count()
        .unstack(fill_value=0)
        .reindex(columns=_CATEGORY_ORDER, fill_value=0)
    )
    pivot["total"] = pivot.sum(axis=1)
    pivot = pivot.sort_values("total")

    fig, ax = plt.subplots(figsize=(8, 14))
    y = list(range(len(pivot)))
    left = np.zeros(len(pivot))
    for cat in _CATEGORY_ORDER:
        values = pivot[cat].to_numpy(dtype=float)
        if values.sum() == 0:
            continue
        ax.barh(y, values, left=left, height=0.8,
                label=_CATEGORY_LABELS[cat], color=_CATEGORY_COLORS[cat])
        left += values

    ax.set_yticks(y)
    ax.set_yticklabels(pivot.index.tolist())
    ax.set_xlabel("Number of tracts with no ACS match (Step D, 07_fiar.py)")
    ax.set_ylabel("State")
    ax.set_title(f"ACS mismatch by state, {year} — {int(pivot['total'].sum()):,} tracts total")
    ax.legend(title="Cause", loc="lower right")

    fig.tight_layout()
    output_path = os.path.join(FIG_DIR, f"acs_mismatch_by_state_{year}.png")
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)

    print(f"Saved: {output_path}")


# %%
# =============================================================
# FIGURE: tract-level correlation — median household income vs. FIAR_median
# =============================================================

_PROC_DIR_FIAR = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)

fig, axes = plt.subplots(1, len(YEARS), figsize=(6 * len(YEARS), 6), sharey=True)
if len(YEARS) == 1:
    axes = [axes]

for ax, year in zip(axes, YEARS):
    fiar = pd.read_parquet(
        os.path.join(_PROC_DIR_FIAR, f"fiar_tract_{year}.parquet"),
        columns=["fips11", "median_hh_income", "FIAR_median"],
    )
    fiar = fiar.dropna(subset=["median_hh_income", "FIAR_median"])
    fiar = fiar[(fiar["median_hh_income"] > 0) & (fiar["FIAR_median"] > 0)]

    x = fiar["median_hh_income"].to_numpy(dtype=float) / 1_000
    y = fiar["FIAR_median"].to_numpy(dtype=float) * 100

    r, p = stats.pearsonr(x, y)

    ax.scatter(x, y, alpha=0.06, s=3, rasterized=True, color="steelblue")

    m, b = np.polyfit(x, y, 1)
    x_range = np.linspace(x.min(), x.max(), 200)
    p_label = "p<0.001" if p < 0.001 else f"p={p:.3f}"
    ax.plot(x_range, m * x_range + b, color="red", linewidth=1.5,
            label=f"OLS  r = {r:.2f}, {p_label}")

    ax.set_xlabel("Median household income (USD thousands)")
    ax.set_title(f"ACS {year}  —  n = {len(fiar):,} tracts")
    ax.legend(loc="upper right", fontsize=9)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"${v:.0f}k"))
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.1f}%"))

axes[0].set_ylabel("FIAR_median (annual premium / median household income)")
fig.suptitle(
    "Tract-level correlation: median household income vs. FIAR_median\n"
    "(B19013 × NFIP, one dot = one Census tract)",
    y=1.02,
)
fig.tight_layout()
output_path = os.path.join(FIG_DIR, "tract_corr_income_vs_fiar_median.png")
fig.savefig(output_path, dpi=150, bbox_inches="tight")
plt.close(fig)

print(f"Saved: {output_path}")


# %%
# =============================================================
# FIGURE: tract-level correlation — median household income vs. FIAR_mean
# =============================================================

fig, axes = plt.subplots(1, len(YEARS), figsize=(6 * len(YEARS), 6), sharey=True)
if len(YEARS) == 1:
    axes = [axes]

for ax, year in zip(axes, YEARS):
    fiar = pd.read_parquet(
        os.path.join(_PROC_DIR_FIAR, f"fiar_tract_{year}.parquet"),
        columns=["fips11", "median_hh_income", "FIAR_mean"],
    )
    fiar = fiar.dropna(subset=["median_hh_income", "FIAR_mean"])
    fiar = fiar[(fiar["median_hh_income"] > 0) & (fiar["FIAR_mean"] > 0)]

    x = fiar["median_hh_income"].to_numpy(dtype=float) / 1_000
    y = fiar["FIAR_mean"].to_numpy(dtype=float) * 100

    r, p = stats.pearsonr(x, y)

    ax.scatter(x, y, alpha=0.06, s=3, rasterized=True, color="darkorange")

    m, b = np.polyfit(x, y, 1)
    x_range = np.linspace(x.min(), x.max(), 200)
    p_label = "p<0.001" if p < 0.001 else f"p={p:.3f}"
    ax.plot(x_range, m * x_range + b, color="red", linewidth=1.5,
            label=f"OLS  r = {r:.2f}, {p_label}")

    ax.set_xlabel("Median household income (USD thousands)")
    ax.set_title(f"ACS {year}  —  n = {len(fiar):,} tracts")
    ax.legend(loc="upper right", fontsize=9)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"${v:.0f}k"))
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.1f}%"))

axes[0].set_ylabel("FIAR_mean (mean premium / median household income)")
fig.suptitle(
    "Tract-level correlation: median household income vs. FIAR_mean\n"
    "(B19013 × NFIP, one dot = one Census tract)",
    y=1.02,
)
fig.tight_layout()
output_path = os.path.join(FIG_DIR, "tract_corr_income_vs_fiar_choi.png")
fig.savefig(output_path, dpi=150, bbox_inches="tight")
plt.close(fig)

print(f"Saved: {output_path}")


# %%
# =============================================================
# FIGURE: tract income vs. FIAR_median — by contents coverage (2 groups)
# =============================================================
# Colour-coded version of tract_corr_income_vs_fiar_median:
#   building-only tracts  (share_with_contents == 0) → steelblue
#   tracts with contents  (share_with_contents  > 0) → orange
# FEMA NRI vintage shown in subtitle for reference; NRI data not used here.
# Update _NRI_VINTAGE below if a newer NRI release is downloaded.

_NRI_VINTAGE = "November 2024"  # FEMA NRI release used in this analysis

_CONTENTS_PALETTE = {
    "has_contents": ("Has contents coverage (share > 0)", "#e07b39", 0.05),
    "no_contents":  ("Building-only (share = 0)",         "steelblue", 0.45),
}

fig, axes = plt.subplots(1, len(YEARS), figsize=(7 * len(YEARS), 6), sharey=True)
if len(YEARS) == 1:
    axes = [axes]

for ax, year in zip(axes, YEARS):
    fiar = pd.read_parquet(
        os.path.join(_PROC_DIR_FIAR, f"fiar_tract_{year}.parquet"),
        columns=["fips11", "median_hh_income", "FIAR_median", "share_with_contents"],
    )
    fiar = fiar.dropna(subset=["median_hh_income", "FIAR_median", "share_with_contents"])
    fiar = fiar[(fiar["median_hh_income"] > 0) & (fiar["FIAR_median"] > 0)]

    subsets = {
        "has_contents": fiar[fiar["share_with_contents"] >  0],
        "no_contents":  fiar[fiar["share_with_contents"] == 0],
    }

    for key, (label, color, alpha) in _CONTENTS_PALETTE.items():
        sub = subsets[key]
        if len(sub) < 2:
            continue
        x = sub["median_hh_income"].to_numpy(dtype=float) / 1_000
        y = sub["FIAR_median"].to_numpy(dtype=float) * 100

        r, p = stats.pearsonr(x, y)
        p_label = "p<0.001" if p < 0.001 else f"p={p:.3f}"

        ax.scatter(x, y, alpha=alpha, s=3, rasterized=True, color=color)
        m, b = np.polyfit(x, y, 1)
        x_range = np.linspace(x.min(), x.max(), 200)
        ax.plot(x_range, m * x_range + b, color=color, linewidth=1.8,
                label=f"{label}  (n={len(sub):,}, r={r:.2f}, {p_label})")

    ax.set_xlabel("Median household income (USD thousands)")
    ax.set_title(f"NFIP/ACS {year}  —  n = {len(fiar):,} tracts")
    ax.legend(loc="upper right", fontsize=8.5, framealpha=0.85)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"${v:.0f}k"))
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.1f}%"))

axes[0].set_ylabel("FIAR_median (annual premium / median household income)")
fig.suptitle(
    "Tract-level correlation: median household income vs. FIAR_median, by contents coverage\n"
    f"(B19013 × NFIP, one dot = one Census tract  |  FEMA NRI: {_NRI_VINTAGE})",
    y=1.02,
)
fig.tight_layout()
output_path = os.path.join(FIG_DIR, "tract_corr_income_vs_fiar_median_by_contents.png")
fig.savefig(output_path, dpi=150, bbox_inches="tight")
plt.close(fig)

print(f"Saved: {output_path}")


# %%
# =============================================================
# FIGURE: tract income vs. FIAR_mean — by contents coverage (2 groups)
# =============================================================

fig, axes = plt.subplots(1, len(YEARS), figsize=(7 * len(YEARS), 6), sharey=True)
if len(YEARS) == 1:
    axes = [axes]

for ax, year in zip(axes, YEARS):
    fiar = pd.read_parquet(
        os.path.join(_PROC_DIR_FIAR, f"fiar_tract_{year}.parquet"),
        columns=["fips11", "median_hh_income", "FIAR_mean", "share_with_contents"],
    )
    fiar = fiar.dropna(subset=["median_hh_income", "FIAR_mean", "share_with_contents"])
    fiar = fiar[(fiar["median_hh_income"] > 0) & (fiar["FIAR_mean"] > 0)]

    subsets = {
        "has_contents": fiar[fiar["share_with_contents"] >  0],
        "no_contents":  fiar[fiar["share_with_contents"] == 0],
    }

    for key, (label, color, alpha) in _CONTENTS_PALETTE.items():
        sub = subsets[key]
        if len(sub) < 2:
            continue
        x = sub["median_hh_income"].to_numpy(dtype=float) / 1_000
        y = sub["FIAR_mean"].to_numpy(dtype=float) * 100

        r, p = stats.pearsonr(x, y)
        p_label = "p<0.001" if p < 0.001 else f"p={p:.3f}"

        ax.scatter(x, y, alpha=alpha, s=3, rasterized=True, color=color)
        m, b = np.polyfit(x, y, 1)
        x_range = np.linspace(x.min(), x.max(), 200)
        ax.plot(x_range, m * x_range + b, color=color, linewidth=1.8,
                label=f"{label}  (n={len(sub):,}, r={r:.2f}, {p_label})")

    ax.set_xlabel("Median household income (USD thousands)")
    ax.set_title(f"NFIP/ACS {year}  —  n = {len(fiar):,} tracts")
    ax.legend(loc="upper right", fontsize=8.5, framealpha=0.85)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"${v:.0f}k"))
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.1f}%"))

axes[0].set_ylabel("FIAR_mean (mean premium / median household income)")
fig.suptitle(
    "Tract-level correlation: median household income vs. FIAR_mean, by contents coverage\n"
    f"(B19013 × NFIP, one dot = one Census tract  |  FEMA NRI: {_NRI_VINTAGE})",
    y=1.02,
)
fig.tight_layout()
output_path = os.path.join(FIG_DIR, "tract_corr_income_vs_fiar_choi_by_contents.png")
fig.savefig(output_path, dpi=150, bbox_inches="tight")
plt.close(fig)

print(f"Saved: {output_path}")


# %%
# =============================================================
# FIGURE: tract-level correlation — poverty share vs. flood risk (CFLD/IFLD/TSUN)
# =============================================================
# Y-axis: FEMA NRI EAL Score (0–100, normalized across all tracts nationally)
#   for each flood-type hazard: Coastal Flooding (CFLD), Inland Flooding (IFLD),
#   Tsunami (TSUN).
# X-axis: poverty share = below_poverty / poverty_total (ACS B17001, 2024).
# One dot = one census tract; one series per hazard type.
# Only tracts where the hazard is applicable (non-null EALS) are shown.

_NRI_PATH  = os.path.join(RAW_DIR, "NRI_Table_CensusTracts.csv")
_ACS_YEAR  = max(YEARS)  # most recent ACS year

_b17001 = pd.read_parquet(
    os.path.join(RAW_DIR, f"acs_B17001_{_ACS_YEAR}.parquet"),
    columns=["fips11", "poverty_total", "below_poverty"],
)
_b17001 = _b17001.dropna(subset=["poverty_total", "below_poverty"])
_b17001 = _b17001[_b17001["poverty_total"] > 0]
_b17001["poverty_share"] = _b17001["below_poverty"] / _b17001["poverty_total"] * 100

_nri = pd.read_csv(
    _NRI_PATH,
    usecols=["TRACTFIPS", "STATEABBRV", "CFLD_EALS", "IFLD_EALS", "TSUN_EALS"],
)
# Zero-pad TRACTFIPS (integer) to 11 digits to match ACS fips11 format
_nri["fips11"] = _nri["TRACTFIPS"].astype(str).str.zfill(11)

_merged = _b17001.merge(_nri[["fips11", "CFLD_EALS", "IFLD_EALS", "TSUN_EALS"]], on="fips11", how="inner")

_HAZARDS = {
    "CFLD": ("Coastal Flooding (CFLD)", "steelblue",  "o", 0.06),
    "IFLD": ("Inland Flooding (IFLD)",  "#2ca02c",    "^", 0.025),
    "TSUN": ("Tsunami (TSUN)",          "#d62728",    "s", 0.35),
}

fig, ax = plt.subplots(figsize=(9, 6))

for haz, (label, color, marker, alpha) in _HAZARDS.items():
    col = f"{haz}_EALS"
    sub = _merged[["poverty_share", col]].dropna(subset=[col])
    sub = sub[sub[col] > 0]  # exclude tracts where hazard EAL is effectively zero

    x = sub["poverty_share"].to_numpy(dtype=float)
    y = sub[col].to_numpy(dtype=float)

    r, p = stats.pearsonr(x, y)
    p_label = "p<0.001" if p < 0.001 else f"p={p:.3f}"

    ax.scatter(x, y, alpha=alpha, s=4, rasterized=True, color=color, marker=marker)

    m, b_coef = np.polyfit(x, y, 1)
    x_range = np.linspace(x.min(), x.max(), 200)
    ax.plot(x_range, m * x_range + b_coef, color=color, linewidth=1.8,
            label=f"{label}  (n={len(sub):,}, r={r:.2f}, {p_label})")

ax.set_xlabel(f"Poverty share — % population below poverty line (ACS B17001, {_ACS_YEAR})")
ax.set_ylabel("FEMA NRI EAL Score (0–100, normalized nationally per hazard)")
ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.0f}%"))
ax.set_title(
    "Tract-level correlation: poverty share vs. flood risk\n"
    "FEMA NRI EAL Score by hazard type (one dot = one Census tract)"
)
ax.legend(loc="upper right", fontsize=8.5, framealpha=0.85)

fig.tight_layout()
output_path = os.path.join(FIG_DIR, "tract_corr_poverty_vs_flood_risk_by_hazard.png")
fig.savefig(output_path, dpi=150, bbox_inches="tight")
plt.close(fig)

print(f"Saved: {output_path}")


print("\nScript finished.")

