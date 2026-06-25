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
  attrition_waterfall — horizontal waterfall of tract counts from the raw
  in-force universe (74k/73k) down to the final analysis sample (40k), with
  each filter step (≥10-policy threshold, four ACS unmatched causes, crosswalk
  rescue) as a bar segment; twin bars for 2023 vs 2024. Inset shows the
  policy-count collapse in the stable vintage-orphan overlap set.
  unmatched_tracts_by_cause_and_state — two-panel figure (absolute counts +
  composition %) showing the four Step D unmatched-tract causes per state,
  2023 + 2024 combined. vintage_rescued shown in lighter blue. CT highlighted
  to make the reorg story clear; high-vintage states sorted to the top.
  premium_vs_income_growth — two indexed lines (first year = 100) for the
  policy-weighted median premium and median household income (both from
  tract-level parquets, weighted by n_policies), with the widening gap
  shaded in red and a real-terms premium-change annotation (CPI-U deflated).
  Premium metric matches the cross-year comparison in 07_fiar.py so the
  +real-% annotation equals the "Cross-year real-terms premium comparison"
  block output exactly. Communicates the affordability mechanism in one glance.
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



# %%
# =============================================================
# FIGURE: attrition waterfall — in-force universe → final sample
# =============================================================
import matplotlib.patches as mpatches

_PROC = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)

_df_pct = pd.read_csv(os.path.join(_PROC, "fiar_national_percentiles.csv"))
_df_unm = pd.read_csv(
    os.path.join(_PROC, "fiar_unmatched_tracts.csv"),
    dtype={"fips11": str},
)
_df_unm["fips11"] = _df_unm["fips11"].str.zfill(11)

# Per-year breakdown derived entirely from the two output files
_att: dict = {}
for _yr in YEARS:
    _pr = _df_pct[_df_pct["year"] == _yr].iloc[0]
    _u  = _df_unm[_df_unm["year"] == _yr]
    _n_raw   = int(_pr["n_tracts_raw"])
    _n_final = int(_pr["n_tracts"])
    _n_terr  = int((_u["category"] == "territory").sum())
    _n_ct    = int((_u["category"] == "ct_reorg").sum())
    _n_supp  = int((_u["category"] == "suppressed").sum())
    _n_vint  = int(_u["category"].isin(["vintage", "vintage_rescued"]).sum())
    _n_resc  = int((_u["category"] == "vintage_rescued").sum())
    # post-C count: work backwards (final + everything lost in D that wasn't rescued)
    _n_post_c = _n_final + _n_terr + _n_ct + _n_supp + (_n_vint - _n_resc)
    _att[_yr] = dict(
        n_raw=_n_raw, n_post_c=_n_post_c, n_c_rem=_n_raw - _n_post_c,
        n_terr=_n_terr, n_ct=_n_ct, n_supp=_n_supp,
        n_vint=_n_vint, n_resc=_n_resc, n_final=_n_final,
    )

# Inset: policy-count collapse in the stable vintage-orphan overlap
_vdf = _df_unm[_df_unm["category"].isin(["vintage", "vintage_rescued"])].copy()
_stable_fips = set.intersection(*(set(_vdf[_vdf["year"] == y]["fips11"]) for y in YEARS))
_inset_pol = {
    y: int(_vdf[(_vdf["year"] == y) & _vdf["fips11"].isin(_stable_fips)]["n_policies"].sum())
    for y in YEARS
}

# Build the step sequence (label, {year: remaining_after}, type)
_steps: list[tuple] = []
_run = {y: _att[y]["n_raw"] for y in YEARS}
_steps.append(("In-force\nuniverse",                      dict(_run), "start"))
for y in YEARS: _run[y] -= _att[y]["n_c_rem"]
_steps.append((f"< {MIN_POLICIES_PER_TRACT} policies\nin all years", dict(_run), "remove"))
for y in YEARS: _run[y] -= _att[y]["n_terr"]
_steps.append(("Territory\n(no ACS data)",                dict(_run), "remove"))
for y in YEARS: _run[y] -= _att[y]["n_ct"]
_steps.append(("CT county\nreorg",                        dict(_run), "remove"))
for y in YEARS: _run[y] -= _att[y]["n_supp"]
_steps.append(("Income\nsuppressed",                      dict(_run), "remove"))
for y in YEARS: _run[y] -= _att[y]["n_vint"]
_steps.append(("Vintage mismatch\n2010 vs 2020 (gross)",  dict(_run), "remove"))
for y in YEARS: _run[y] += _att[y]["n_resc"]
_steps.append(("+ Crosswalk\nrescue",                     dict(_run), "add"))
_steps.append(("Final analysis\nsample",                  {y: _att[y]["n_final"] for y in YEARS}, "end"))

# "before" for each step = "after" of the previous step
_bef = [dict(_steps[max(0, i - 1)][1]) for i in range(len(_steps))]
_bef[0] = dict(_steps[0][1])  # start: before == after (drawn as full bar)

_NS   = len(_steps)
_YSPAC = 2.0
_BH    = 0.34
_C_REM = "#c0392b"
_C_ADD = "#27ae60"
_C_YR  = {YEARS[0]: "#2166ac", YEARS[1]: "#d6604d"}

fig_wf = plt.figure(figsize=(13, 8))
# Main axis occupies left ~72 %; inset floats in the lower-right quadrant
ax_wf = fig_wf.add_axes([0.19, 0.06, 0.60, 0.88])
ax_in = fig_wf.add_axes([0.83, 0.08, 0.14, 0.26])

ytick_pos, ytick_lab = [], []

for _i, (_lbl, _aft_d, _stype) in enumerate(_steps):
    _yc  = (_NS - 1 - _i) * _YSPAC
    ytick_pos.append(_yc)
    ytick_lab.append(_lbl)

    _bef_d = _bef[_i]

    for _ji, _yr in enumerate(YEARS):
        _ybar = _yc + (0.5 - _ji) * (_BH + 0.06)
        _b    = _bef_d[_yr]
        _a    = _aft_d[_yr]
        _yc_  = _C_YR[_yr]

        if _stype in ("start", "end"):
            ax_wf.barh(_ybar, _a, height=_BH, color=_yc_, alpha=0.88, zorder=3)
        elif _stype == "remove":
            ax_wf.barh(_ybar, _a,       height=_BH, color=_yc_,  alpha=0.30, zorder=3)
            ax_wf.barh(_ybar, _b - _a,  height=_BH, color=_C_REM, alpha=0.85,
                       left=_a, zorder=3)
        elif _stype == "add":
            ax_wf.barh(_ybar, _b,       height=_BH, color=_yc_,  alpha=0.30, zorder=3)
            ax_wf.barh(_ybar, _a - _b,  height=_BH, color=_C_ADD, alpha=0.85,
                       left=_b, zorder=3)

    # Text annotations inside bars (white) and change labels (right margin)
    _a0, _b0 = _aft_d[YEARS[0]], _bef[_i][YEARS[0]]
    _a1, _b1 = _aft_d[YEARS[1]], _bef[_i][YEARS[1]]

    if _stype == "remove":
        for _yr2, _a_, _b_ in [(YEARS[0], _a0, _b0), (YEARS[1], _a1, _b1)]:
            _chg  = _b_ - _a_
            _xmid = _a_ + _chg / 2
            _ji2  = YEARS.index(_yr2)
            _ybar2 = _yc + (0.5 - _ji2) * (_BH + 0.06)
            if _chg > 600:
                ax_wf.text(_xmid, _ybar2, f"−{_chg:,}", ha="center", va="center",
                           fontsize=6.5, color="white", fontweight="bold", zorder=5)
        _x_right = max(_b0, _b1) + 900
        ax_wf.text(_x_right, _yc + 0.19, f"−{_b0-_a0:,}", ha="left", va="center",
                   fontsize=7, color=_C_YR[YEARS[0]])
        ax_wf.text(_x_right, _yc - 0.19, f"−{_b1-_a1:,}", ha="left", va="center",
                   fontsize=7, color=_C_YR[YEARS[1]])

    elif _stype == "add":
        for _yr2, _a_, _b_ in [(YEARS[0], _a0, _b0), (YEARS[1], _a1, _b1)]:
            _chg  = _a_ - _b_
            _xmid = _b_ + _chg / 2
            _ji2  = YEARS.index(_yr2)
            _ybar2 = _yc + (0.5 - _ji2) * (_BH + 0.06)
            if _chg > 200:
                ax_wf.text(_xmid, _ybar2, f"+{_chg:,}", ha="center", va="center",
                           fontsize=6.5, color="white", fontweight="bold", zorder=5)
        _x_right = max(_a0, _a1) + 900
        ax_wf.text(_x_right, _yc + 0.19, f"+{_a0-_b0:,}", ha="left", va="center",
                   fontsize=7, color=_C_YR[YEARS[0]])
        ax_wf.text(_x_right, _yc - 0.19, f"+{_a1-_b1:,}", ha="left", va="center",
                   fontsize=7, color=_C_YR[YEARS[1]])

    elif _stype in ("start", "end"):
        ax_wf.text(_a0 + 900, _yc + 0.19, f"{_a0:,}", ha="left", va="center",
                   fontsize=8, color=_C_YR[YEARS[0]], fontweight="bold")
        ax_wf.text(_a1 + 900, _yc - 0.19, f"{_a1:,}", ha="left", va="center",
                   fontsize=8, color=_C_YR[YEARS[1]], fontweight="bold")

# Axis formatting
ax_wf.set_yticks(ytick_pos)
ax_wf.set_yticklabels(ytick_lab, fontsize=9)
ax_wf.set_xlim(0, 84_000)
ax_wf.set_xlabel("Census tracts", fontsize=10)
ax_wf.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{int(v/1000)}k"))
ax_wf.set_title(
    "Sample attrition: in-force universe → analysis sample\n"
    f"(NFIP SFH policies; ACS 5-yr 2020-boundary tracts; min. {MIN_POLICIES_PER_TRACT} policies; crosswalk rescue applied)",
    fontsize=9.5, loc="left", pad=8,
)
ax_wf.spines[["top", "right"]].set_visible(False)
ax_wf.tick_params(axis="y", length=0)
ax_wf.axvline(0, color="black", lw=0.7)
ax_wf.grid(axis="x", lw=0.4, alpha=0.35, color="gray")

_handles = [
    mpatches.Patch(color=_C_YR[YEARS[0]], alpha=0.88, label=str(YEARS[0])),
    mpatches.Patch(color=_C_YR[YEARS[1]], alpha=0.88, label=str(YEARS[1])),
    mpatches.Patch(color=_C_REM, alpha=0.85, label="Removed at this step"),
    mpatches.Patch(color=_C_ADD, alpha=0.85, label="Rescued (crosswalk)"),
]
ax_wf.legend(handles=_handles, loc="lower right", fontsize=8.5, frameon=True,
             framealpha=0.9, edgecolor="lightgray")

# ---- Inset: policy-count collapse in stable vintage-orphan tracts ----
_iy  = [0, 1]
_ib  = [_inset_pol[y] / 1_000 for y in YEARS]
_ic  = [_C_YR[y] for y in YEARS]
ax_in.bar(_iy, _ib, color=_ic, alpha=0.85, width=0.55, zorder=3)
ax_in.set_xticks(_iy)
ax_in.set_xticklabels([str(y) for y in YEARS], fontsize=7.5)
ax_in.set_ylabel("Policies (thousands)", fontsize=7)
ax_in.set_title(
    f"Policy collapse\nvintage orphans\n({len(_stable_fips):,} stable tracts)",
    fontsize=7, loc="left",
)
ax_in.spines[["top", "right"]].set_visible(False)
ax_in.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.0f}k"))
ax_in.tick_params(labelsize=7)
ax_in.grid(axis="y", lw=0.4, alpha=0.35)
for _bi, (_yv, _col) in enumerate(zip(_ib, _ic)):
    ax_in.text(_bi, _yv + max(_ib) * 0.03, f"{_yv:.0f}k",
               ha="center", va="bottom", fontsize=7.5, color=_col, fontweight="bold")
ax_in.set_ylim(0, max(_ib) * 1.20)

_wf_path = os.path.join(FIG_DIR, "attrition_waterfall.png")
fig_wf.savefig(_wf_path, dpi=150, bbox_inches="tight")
plt.close(fig_wf)
print(f"Saved: {_wf_path}")


# %%
# =============================================================
# FIGURE: unmatched-tract composition by cause and state (combined 2023+2024)
# =============================================================
# Combines both analysis years (sum) into one figure.  Two panels:
#   Left  — absolute tract counts, sorted so high-vintage states are at top.
#   Right — percentage composition within each state, immediately showing that
#           CT is uniquely 100 % ct_reorg, nearly all other states are 100 %
#           vintage, and territories are entirely gray.
# vintage_rescued is included as a lighter-blue band separate from unrescued
# vintage, showing how much the crosswalk rescue recovered.

_UC_ORDER  = ["vintage", "vintage_rescued", "suppressed", "ct_reorg", "territory", "other"]
_UC_LABELS = {
    "vintage":         "Vintage mismatch — unrescued (2010 vs 2020 boundary)",
    "vintage_rescued": "Vintage mismatch — rescued via crosswalk",
    "suppressed":      "ACS income suppressed (exists in raw ACS)",
    "ct_reorg":        "CT county reorg (8 → 9 planning regions)",
    "territory":       "US territory (no ACS tract income data)",
    "other":           "Other / unexplained",
}
_UC_COLORS = {
    "vintage":         "#1a4878",   # dark navy
    "vintage_rescued": "#6aaed6",   # lighter blue (same family → visual link)
    "suppressed":      "#31a354",   # green
    "ct_reorg":        "#e6550d",   # orange
    "territory":       "#969696",   # medium gray
    "other":           "#d1d1d1",   # very light gray
}

# df_unmatched is already loaded in the acs_mismatch section above.
# Pivot: sum across both years → each row = one state, each col = cause count.
_cats_present = [c for c in _UC_ORDER if c in df_unmatched["category"].unique()]
_piv = (
    df_unmatched
    .groupby(["propertyState", "category"])["fips11"]
    .count()
    .unstack(fill_value=0)
    .reindex(columns=_cats_present, fill_value=0)
)
_piv = _piv[_piv.sum(axis=1) > 0].copy()

# Sort: territories at bottom (they are a different story from boundary issues);
# non-territories sorted ascending by vintage total so the most-affected states
# land at the top of the chart (natural reading direction: worst case at top).
_piv["_vt"]  = _piv.get("vintage", pd.Series(0, index=_piv.index)) \
              + _piv.get("vintage_rescued", pd.Series(0, index=_piv.index))
_piv["_ter"] = (_piv.get("territory", pd.Series(0, index=_piv.index)) > 0).astype(int)
# ascending=[False, True]: territories (1) before non-territories (0) so they sit
# at lower y-positions (bottom of barh); within each group lowest vintage first.
_piv = _piv.sort_values(["_ter", "_vt"], ascending=[False, True])
_piv = _piv.drop(columns=["_vt", "_ter"])

_piv_pct  = _piv.div(_piv.sum(axis=1), axis=0) * 100
_row_tot  = _piv.sum(axis=1).to_numpy(dtype=float)
_states   = list(_piv.index)
_NS_UC    = len(_piv)
_BH_UC    = 0.65
_max_abs  = float(_row_tot.max())

fig_uc, (ax_uc_abs, ax_uc_pct) = plt.subplots(
    1, 2,
    figsize=(15, max(7, _NS_UC * 0.36)),
    sharey=True,
    gridspec_kw={"width_ratios": [3, 2]},
)
fig_uc.subplots_adjust(wspace=0.04)

for _ax_uc, _dat_uc, _norm in [
    (ax_uc_abs, _piv,     False),
    (ax_uc_pct, _piv_pct, True),
]:
    _lft_uc = np.zeros(_NS_UC)
    for _c_uc in _cats_present:
        _v_uc = _dat_uc[_c_uc].to_numpy(dtype=float)
        if _v_uc.sum() == 0:
            continue
        _ax_uc.barh(
            range(_NS_UC), _v_uc, left=_lft_uc,
            height=_BH_UC, color=_UC_COLORS[_c_uc],
            label=_UC_LABELS[_c_uc],
        )
        _lft_uc = _lft_uc + _v_uc

    _ax_uc.spines[["top", "right"]].set_visible(False)
    _ax_uc.tick_params(axis="y", length=0)
    _ax_uc.grid(axis="x", lw=0.4, alpha=0.30, color="gray")

# Left panel formatting
ax_uc_abs.set_xlim(0, _max_abs * 1.24)
ax_uc_abs.set_xlabel(
    "Census tracts removed at Step D (2023 + 2024 combined)", fontsize=9
)
ax_uc_abs.set_title("Absolute tract count by cause", fontsize=9, pad=4)
ax_uc_abs.set_yticks(range(_NS_UC))
ax_uc_abs.set_yticklabels(_states, fontsize=7.5)

# Total count labels to the right of each absolute bar
for _i_uc, _t_uc in enumerate(_row_tot):
    ax_uc_abs.text(
        _t_uc + _max_abs * 0.013, _i_uc, f"{int(_t_uc):,}",
        va="center", ha="left", fontsize=6.5, color="#555555",
    )

# Right panel formatting
ax_uc_pct.set_xlim(0, 115)
ax_uc_pct.set_xlabel("Share of state's Step D removals (%)", fontsize=9)
ax_uc_pct.set_title("Composition within state (%)", fontsize=9, pad=4)
ax_uc_pct.xaxis.set_major_formatter(
    mticker.FuncFormatter(lambda v, _: f"{v:.0f}%")
)

# CT highlight: thin background shading + label in right margin
if "CT" in _states:
    _ct_yi = _states.index("CT")
    for _ax_uc in [ax_uc_abs, ax_uc_pct]:
        _ax_uc.axhspan(
            _ct_yi - _BH_UC / 2 - 0.08, _ct_yi + _BH_UC / 2 + 0.08,
            color="#e6550d", alpha=0.09, zorder=0,
        )
    ax_uc_pct.text(
        112, _ct_yi, "CT", va="center", ha="left",
        fontsize=8, color="#e6550d", fontweight="bold",
    )

# Dividing line between territories and non-territories
_n_terr = int((df_unmatched["state_fips"].isin(["60", "66", "69", "72", "78"])).sum() > 0)
# Count territories present in _piv
_n_terr_states = sum(1 for s in _states
                     if _piv.loc[s, "territory"] > 0 if "territory" in _piv.columns)
if _n_terr_states > 0:
    _div_y = _n_terr_states - 0.5
    for _ax_uc in [ax_uc_abs, ax_uc_pct]:
        _ax_uc.axhline(_div_y, color="gray", lw=0.8, ls=":", alpha=0.7)
    ax_uc_abs.text(
        _max_abs * 1.01, _div_y + 0.1,
        "← US territories", fontsize=7, color="gray", va="bottom", style="italic",
    )

# Legend on the absolute panel (lower right)
_uc_handles = [
    mpatches.Patch(color=_UC_COLORS[_c], label=_UC_LABELS[_c])
    for _c in _cats_present
    if _piv[_c].sum() > 0
]
ax_uc_abs.legend(
    handles=_uc_handles, loc="lower right", fontsize=7.5,
    frameon=True, framealpha=0.92, edgecolor="lightgray",
)

fig_uc.suptitle(
    "Step D unmatched-tract composition by cause and state  "
    "(ACS 5-yr 2020 boundaries · 2023 + 2024 combined)\n"
    "Vintage-rescued tracts were initially unmatched but recovered via the "
    "Census 2020↔2010 tract relationship file",
    fontsize=9.5, y=1.01,
)
fig_uc.tight_layout()
_uc_path = os.path.join(FIG_DIR, "unmatched_tracts_by_cause_and_state.png")
fig_uc.savefig(_uc_path, dpi=150, bbox_inches="tight")
plt.close(fig_uc)
print(f"Saved: {_uc_path}")



# %%
# =============================================================
# FIGURE: premium growth vs income growth (indexed, first year = 100)
# =============================================================
# CPI-U annual averages, All Urban Consumers, All Items (BLS CUUR0000SA0,
# 1982-84=100). Same values as in 07_fiar.py CPI_U dict.
_CPI_U_PG: dict[int, float] = {2023: 304.702, 2024: 314.175}

_proc_pg = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)

_pw_prem: dict[int, float] = {}
_pw_inc:  dict[int, float] = {}

for _yr in YEARS:
    _df_pg = pd.read_parquet(
        os.path.join(_proc_pg, f"fiar_tract_{_yr}.parquet"),
        columns=["n_policies", "median_premium", "median_hh_income"],
    )
    _df_pg = _df_pg[
        _df_pg["n_policies"].gt(0)
        & _df_pg["median_premium"].notna()
        & _df_pg["median_hh_income"].notna()
        & _df_pg["median_hh_income"].gt(0)
    ]
    _wts_pg = _df_pg["n_policies"].to_numpy(dtype=float)
    # Use median_premium (matching the cross-year comparison in 07_fiar.py line ~3141:
    # sum(median_premium * n_policies) / sum(n_policies)), so the +real-% annotation
    # is identical to the "Cross-year real-terms premium comparison" block output.
    _pw_prem[_yr] = float(np.average(_df_pg["median_premium"],   weights=_wts_pg))
    _pw_inc[_yr]  = float(np.average(_df_pg["median_hh_income"], weights=_wts_pg))

_yr0 = YEARS[0]
_yr1 = YEARS[-1]
_prem_idx = {y: 100.0 * _pw_prem[y] / _pw_prem[_yr0] for y in YEARS}
_inc_idx  = {y: 100.0 * _pw_inc[y]  / _pw_inc[_yr0]  for y in YEARS}

# Real-terms premium change (deflate to last year's dollars)
if len(YEARS) >= 2 and all(y in _CPI_U_PG for y in YEARS):
    _cpi_ref_pg = _CPI_U_PG[_yr1]
    _real_prem0 = _pw_prem[_yr0] * (_cpi_ref_pg / _CPI_U_PG[_yr0])
    _real_prem1 = _pw_prem[_yr1] * (_cpi_ref_pg / _CPI_U_PG[_yr1])
    _real_chg   = 100.0 * (_real_prem1 - _real_prem0) / _real_prem0
else:
    _real_chg = float("nan")

_xs_pg = list(YEARS)
_pv_pg = [_prem_idx[y] for y in YEARS]
_iv_pg = [_inc_idx[y]  for y in YEARS]

fig_pg, ax_pg = plt.subplots(figsize=(5.5, 4.2))

# Shaded gap: premium rises faster than income
ax_pg.fill_between(_xs_pg, _iv_pg, _pv_pg, alpha=0.13, color="#c0392b", zorder=0)

# Baseline at 100
ax_pg.axhline(100, color="gray", lw=0.75, ls="--", alpha=0.55, zorder=1)

# Indexed series
ax_pg.plot(_xs_pg, _pv_pg, "o-", color="#c0392b", lw=2.2, ms=7, zorder=3,
           label="Policy-wtd median premium")
ax_pg.plot(_xs_pg, _iv_pg, "s-", color="#2166ac", lw=2.2, ms=7, zorder=3,
           label="Policy-wtd median household income")

# End-point value labels (right margin)
_x_right = _yr1 + 0.06 * (_yr1 - _yr0 + 1)
ax_pg.text(_x_right, _pv_pg[-1], f"{_pv_pg[-1]:.1f}",
           va="center", ha="left", fontsize=8.5, color="#c0392b", fontweight="bold")
ax_pg.text(_x_right, _iv_pg[-1], f"{_iv_pg[-1]:.1f}",
           va="center", ha="left", fontsize=8.5, color="#2166ac", fontweight="bold")

# Gap label in the middle of the shaded area at rightmost year
if len(YEARS) >= 2:
    _gap_mid = 0.5 * (_pv_pg[-1] + _iv_pg[-1])
    _gap_size = _pv_pg[-1] - _iv_pg[-1]
    ax_pg.annotate(
        "", xy=(_xs_pg[-1], _iv_pg[-1]), xytext=(_xs_pg[-1], _pv_pg[-1]),
        arrowprops=dict(arrowstyle="<->", color="#c0392b", lw=1.1),
    )
    ax_pg.text(_xs_pg[-1] - 0.05 * (_yr1 - _yr0 + 1), _gap_mid,
               f"gap\n+{_gap_size:.1f} pts",
               va="center", ha="right", fontsize=7.5, color="#c0392b", style="italic")

# Real-terms premium change annotation (upper-left box)
if np.isfinite(_real_chg):
    _sign = "+" if _real_chg >= 0 else ""
    ax_pg.text(
        0.04, 0.97,
        f"{_sign}{_real_chg:.1f}% real-premium change\n"
        f"({_yr0}→{_yr1}, CPI-U deflated)",
        transform=ax_pg.transAxes, ha="left", va="top", fontsize=8, color="#c0392b",
        bbox=dict(boxstyle="round,pad=0.35", facecolor="white",
                  edgecolor="#c0392b", alpha=0.88, lw=0.9),
    )

ax_pg.set_xlim(_yr0 - 0.35, _yr1 + 0.45)
ax_pg.set_xticks(YEARS)
ax_pg.set_xticklabels([str(y) for y in YEARS], fontsize=10)
ax_pg.set_ylabel("Index  (first year = 100)", fontsize=9)
ax_pg.set_title(
    "NFIP median premium vs. median household income growth\n"
    "(policy-weighted medians, indexed to first analysis year)",
    fontsize=9.5, pad=6,
)
ax_pg.legend(fontsize=8, loc="lower right", framealpha=0.92)
ax_pg.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.0f}"))
ax_pg.tick_params(axis="y", labelsize=9)

fig_pg.tight_layout()
_pg_path = os.path.join(FIG_DIR, "premium_vs_income_growth.png")
fig_pg.savefig(_pg_path, dpi=150, bbox_inches="tight")
plt.close(fig_pg)
print(f"Saved: {_pg_path}")
print(f"  {_yr0}: premium=${_pw_prem[_yr0]:,.0f}  income=${_pw_inc[_yr0]:,.0f}")
print(f"  {_yr1}: premium=${_pw_prem[_yr1]:,.0f}  income=${_pw_inc[_yr1]:,.0f}")
print(f"  Nominal premium index {_yr1}: {_prem_idx[_yr1]:.1f}  income index: {_inc_idx[_yr1]:.1f}")
if np.isfinite(_real_chg):
    print(f"  Real premium change ({_yr0}->{_yr1}): {_real_chg:+.1f}%")



# %%
# =============================================================
# FIGURE: H1 headline — policy-weighted FIAR_median distribution vs benchmarks
# =============================================================
_yr_h1   = max(YEARS)
_proc_h1 = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)

_df_h1   = pd.read_parquet(
    os.path.join(_proc_h1, f"fiar_tract_{_yr_h1}.parquet"),
    columns=["FIAR_median", "n_policies"],
)
_mask_h1  = _df_h1["FIAR_median"].notna() & _df_h1["n_policies"].gt(0)
_fiar_h1  = _df_h1.loc[_mask_h1, "FIAR_median"].to_numpy(dtype=float) * 100  # → %
_wts_h1   = _df_h1.loc[_mask_h1, "n_policies"].to_numpy(dtype=float)
_wts_h1   = _wts_h1 / _wts_h1.sum()

# Exact percentile values from fiar_national_percentiles.csv
_pct_h1_csv = pd.read_csv(os.path.join(_proc_h1, "fiar_national_percentiles.csv"))
_pct_h1_row = _pct_h1_csv[_pct_h1_csv["year"] == _yr_h1].iloc[0]
_p50_h1 = float(_pct_h1_row["P50"]) * 100   # e.g. 0.9157%
_p90_h1 = float(_pct_h1_row["P90"]) * 100   # 1.8401%
_p95_h1 = float(_pct_h1_row["P95"]) * 100   # 2.3801%
_CBO_H1  = 0.80   # pre-reform benchmark, %
_CHOI_H1 = 1.00   # pre-reform benchmark, %
_n_tracts_h1   = int(_mask_h1.sum())
_n_policies_h1 = int(_df_h1.loc[_mask_h1, "n_policies"].sum())

# Policy-weighted KDE (Scott bandwidth — reliable for 40k+ tracts)
_kde_h1 = stats.gaussian_kde(_fiar_h1, weights=_wts_h1, bw_method="scott")
_x_h1   = np.linspace(0.0, 6.0, 3000)
_y_h1   = np.clip(_kde_h1(_x_h1), 0, None)
_ym_h1  = float(_y_h1.max())

fig_h1, ax_h1 = plt.subplots(figsize=(8.5, 4.5))

# ── upper-tail shading (>P90) ─────────────────────────────────────────────
ax_h1.fill_between(
    _x_h1, _y_h1,
    where=(_x_h1 >= _p90_h1),
    color="#c0392b", alpha=0.20, zorder=1,
)

# ── density curve ─────────────────────────────────────────────────────────
ax_h1.plot(_x_h1, _y_h1, color="#1d4e89", lw=2.0, zorder=3)

# ── vertical reference lines ──────────────────────────────────────────────
ax_h1.axvline(_CBO_H1,  color="#d35400", lw=2.0, ls="-",  zorder=4)  # solid, orange
ax_h1.axvline(_CHOI_H1, color="#1a9850", lw=2.0, ls="-",  zorder=4)  # solid, green
ax_h1.axvline(_p50_h1,  color="#2166ac", lw=1.5, ls="--", zorder=4)  # dashed, blue
ax_h1.axvline(_p90_h1,  color="#c0392b", lw=1.7, ls="--", zorder=4)  # dashed, red
ax_h1.axvline(_p95_h1,  color="#7f0000", lw=1.4, ls=":",  zorder=4)  # dotted, dark red

# ── annotations for the clustered region (CBO ≈ 0.80%, P50 ≈ 0.92%, Choi ≈ 1.00%) ──
# Offset text labels left/right to prevent overlap; thin connectors point to lines.
_ann_tip = _ym_h1 * 1.02   # arrow tip: just above density peak
_ann_txt = _ym_h1 * 1.16   # label text: in headroom above the density

for _xline, _xtext, _col, _lbl, _ha in [
    (_CBO_H1,  _CBO_H1  - 0.30, "#d35400", f"CBO 2017\n{_CBO_H1:.2f}%",   "right"),
    (_p50_h1,  _p50_h1,          "#2166ac", f"P50 = {_p50_h1:.2f}%",        "center"),
    (_CHOI_H1, _CHOI_H1 + 0.30,  "#1a9850", f"Choi 2024\n{_CHOI_H1:.2f}%", "left"),
]:
    ax_h1.annotate(
        _lbl,
        xy=(_xline, _ann_tip), xytext=(_xtext, _ann_txt),
        ha=_ha, va="bottom", fontsize=7.5, color=_col, fontweight="bold",
        arrowprops=dict(arrowstyle="-", color=_col, lw=0.9, shrinkA=0, shrinkB=2),
    )

# ── P90 and P95 labels (right of lines, in the low-density tail) ──────────
ax_h1.text(_p90_h1 + 0.10, _ym_h1 * 0.58,
           f"P90 = {_p90_h1:.2f}%",
           ha="left", va="center", fontsize=7.5, color="#c0392b", fontweight="bold")
ax_h1.text(_p95_h1 + 0.10, _ym_h1 * 0.40,
           f"P95 = {_p95_h1:.2f}%",
           ha="left", va="center", fontsize=7.5, color="#7f0000", fontweight="bold")

# ── italic label inside the shaded upper-tail region ─────────────────────
_x_tail   = _p90_h1 + 1.6                       # e.g. ~3.4%
_y_tail   = float(_kde_h1(np.array([_x_tail]))[0]) * 0.38
ax_h1.text(
    _x_tail, _y_tail,
    f"upper tail  (> P90 = {_p90_h1:.2f}%)",
    ha="center", va="bottom", fontsize=7.5, color="#c0392b",
    style="italic", alpha=0.88,
)

# ── axes formatting ───────────────────────────────────────────────────────
ax_h1.set_ylim(0, _ym_h1 * 1.30)
ax_h1.set_xlim(0.0, 6.0)
ax_h1.set_xlabel(
    "FIAR$_{\\mathrm{median}}$ = annual flood premium ÷ median household income (%)",
    fontsize=9.5,
)
ax_h1.set_ylabel("Policy-weighted density", fontsize=9)
ax_h1.set_title(
    f"H1: Policy-weighted FIAR$_{{\\mathrm{{median}}}}$ distribution"
    f" vs. pre-reform benchmarks  ({_yr_h1})\n"
    f"{_n_tracts_h1:,} census tracts  ·  {_n_policies_h1:,} in-force NFIP policies",
    fontsize=9.5, pad=6,
)
ax_h1.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.0f}%"))
ax_h1.xaxis.set_major_locator(mticker.MultipleLocator(1.0))
ax_h1.xaxis.set_minor_locator(mticker.MultipleLocator(0.5))
ax_h1.tick_params(axis="x", labelsize=9, which="both")
ax_h1.set_yticks([])
ax_h1.spines[["top", "right", "left"]].set_visible(False)

fig_h1.tight_layout()
_h1_path = os.path.join(FIG_DIR, "h1_fiar_distribution_vs_benchmarks.png")
fig_h1.savefig(_h1_path, dpi=150, bbox_inches="tight")
plt.close(fig_h1)
print(f"Saved: {_h1_path}")
print(f"  KDE bw factor (Scott × data-std, in %-units): "
      f"{_kde_h1.factor * float(np.sqrt(np.cov(_fiar_h1, aweights=_wts_h1))):.4f}%")



# %%
# =============================================================
# FIGURE 4: Distribution shift 2023→2024 — policy-weighted ECDF overlay
# =============================================================
_proc_ds = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)

# Load both years: sort by FIAR, build cumulative policy-weight series
_ecdf_data: dict[int, tuple[np.ndarray, np.ndarray]] = {}
for _yr_ds in YEARS:
    _df_ds   = pd.read_parquet(
        os.path.join(_proc_ds, f"fiar_tract_{_yr_ds}.parquet"),
        columns=["FIAR_median", "n_policies"],
    )
    _mask_ds = _df_ds["FIAR_median"].notna() & _df_ds["n_policies"].gt(0)
    _v_ds    = _df_ds.loc[_mask_ds, "FIAR_median"].to_numpy(dtype=float) * 100  # → %
    _w_ds    = _df_ds.loc[_mask_ds, "n_policies"].to_numpy(dtype=float)
    _i_ds    = np.argsort(_v_ds)
    _ecdf_data[_yr_ds] = (_v_ds[_i_ds], np.cumsum(_w_ds[_i_ds]) / _w_ds.sum() * 100)

# Exact percentile values from CSV (already produced by 07_fiar.py)
_pct_ds_csv = pd.read_csv(os.path.join(_proc_ds, "fiar_national_percentiles.csv"))
_pctiles_ds: dict[int, dict[str, float]] = {}
for _yr_ds in YEARS:
    _row = _pct_ds_csv[_pct_ds_csv["year"] == _yr_ds].iloc[0]
    _pctiles_ds[_yr_ds] = {k: float(_row[k]) * 100 for k in ("P50", "P90", "P95")}

_yr0_ds, _yr1_ds = YEARS[0], YEARS[1]
_dp50_ds = _pctiles_ds[_yr1_ds]["P50"] - _pctiles_ds[_yr0_ds]["P50"]
_dp90_ds = _pctiles_ds[_yr1_ds]["P90"] - _pctiles_ds[_yr0_ds]["P90"]
_dp95_ds = _pctiles_ds[_yr1_ds]["P95"] - _pctiles_ds[_yr0_ds]["P95"]

_col23_ds = "#2166ac"
_col24_ds = "#c0392b"

fig_ds, ax_ds = plt.subplots(figsize=(8.5, 5.2))

# ── Shading between the two ECDFs (gap caused by rightward shift) ─────────
_x23_ds, _cw23_ds = _ecdf_data[_yr0_ds]
_x24_ds, _cw24_ds = _ecdf_data[_yr1_ds]
_xg = np.linspace(0.0, 5.5, 6000)
_e23g = np.interp(_xg, _x23_ds, _cw23_ds, left=0.0, right=100.0)
_e24g = np.interp(_xg, _x24_ds, _cw24_ds, left=0.0, right=100.0)
ax_ds.fill_between(
    _xg, _e23g, _e24g,
    where=(_e23g >= _e24g),
    color="#f4a460", alpha=0.30, zorder=1,
)

# ── ECDF curves ────────────────────────────────────────────────────────────
ax_ds.plot(_x23_ds, _cw23_ds, color=_col23_ds, lw=2.0, zorder=3,
           label=f"{_yr0_ds}")
ax_ds.plot(_x24_ds, _cw24_ds, color=_col24_ds, lw=2.0, zorder=3,
           label=f"{_yr1_ds}")

# ── Horizontal guide lines at 50th / 90th / 95th ─────────────────────────
for _lvl, _ls in [(50, "--"), (90, ":"), (95, ":")]:
    ax_ds.axhline(_lvl, color="gray", ls=_ls, lw=0.75, alpha=0.55, zorder=2)

# ── Shift annotations: double-headed arrow + label ────────────────────────
# Place the text label just to the right of the 2024 marker to avoid overlap.
for _lvl, _pkey, _dp_ds, _txt_dx, _txt_dy in [
    (50, "P50", _dp50_ds,  0.07,  0.0),
    (90, "P90", _dp90_ds,  0.07,  0.0),
    (95, "P95", _dp95_ds,  0.07, -3.5),   # shift label below to clear the top margin
]:
    _x_lo_ds = _pctiles_ds[_yr0_ds][_pkey]
    _x_hi_ds = _pctiles_ds[_yr1_ds][_pkey]
    # tick marks
    for _xv, _col_t in [(_x_lo_ds, _col23_ds), (_x_hi_ds, _col24_ds)]:
        ax_ds.plot([_xv, _xv], [_lvl - 1.2, _lvl + 1.2],
                   color=_col_t, lw=1.3, solid_capstyle="butt", zorder=5)
    # arrow
    ax_ds.annotate(
        "", xy=(_x_hi_ds, _lvl), xytext=(_x_lo_ds, _lvl),
        arrowprops=dict(arrowstyle="<->", color="#444444", lw=0.9, mutation_scale=8),
        zorder=5,
    )
    # label
    ax_ds.text(
        _x_hi_ds + _txt_dx, _lvl + _txt_dy,
        f"{_pkey}: +{_dp_ds:.2f} pp",
        ha="left", va="center", fontsize=7.5, color="#222222",
        bbox=dict(boxstyle="round,pad=0.22", facecolor="white", edgecolor="none", alpha=0.88),
        zorder=6,
    )

# ── Right-axis percentile labels ──────────────────────────────────────────
_ax_ds_r = ax_ds.twinx()
_ax_ds_r.set_ylim(ax_ds.get_ylim())
_ax_ds_r.set_yticks([50, 90, 95])
_ax_ds_r.set_yticklabels(["50th", "90th", "95th"], fontsize=8, color="gray")
_ax_ds_r.tick_params(axis="y", length=0, pad=3)
_ax_ds_r.spines[["top", "right", "bottom", "left"]].set_visible(False)

# ── Formatting ────────────────────────────────────────────────────────────
ax_ds.set_xlim(0.0, 5.5)
ax_ds.set_ylim(0, 100)
ax_ds.set_xlabel(
    "FIAR$_{\\mathrm{median}}$ = annual flood premium / median household income (%)",
    fontsize=9.5,
)
ax_ds.set_ylabel("Cumulative policy share (%)", fontsize=9)
ax_ds.set_title(
    f"Fig. 4: Policy-weighted ECDF of FIAR$_{{\\mathrm{{median}}}}$ "
    f"  ({_yr0_ds} vs. {_yr1_ds})\n"
    f"Rightward shift at all percentiles; upper tail widens more than the median",
    fontsize=9.5, pad=6,
)
ax_ds.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.0f}%"))
ax_ds.xaxis.set_major_locator(mticker.MultipleLocator(1.0))
ax_ds.xaxis.set_minor_locator(mticker.MultipleLocator(0.5))
ax_ds.tick_params(axis="x", labelsize=9, which="both")
ax_ds.tick_params(axis="y", labelsize=8.5)
ax_ds.legend(fontsize=9, framealpha=0.88, edgecolor="none", loc="lower right")
ax_ds.spines[["top", "right"]].set_visible(False)

fig_ds.tight_layout()
_ds_path = os.path.join(FIG_DIR, "fiar_distribution_shift_2023_2024.png")
fig_ds.savefig(_ds_path, dpi=150, bbox_inches="tight")
plt.close(fig_ds)
print(f"Saved: {_ds_path}")
print(f"  P50 shift: {_dp50_ds:+.4f} pp  "
      f"P90 shift: {_dp90_ds:+.4f} pp  "
      f"P95 shift: {_dp95_ds:+.4f} pp")



# %%
# =============================================================
# FIGURE: Dispersion ratios by RR2.0 stratum — dumbbell + bootstrap CI panel
# =============================================================
_proc_dr = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)

_disp_df  = pd.read_csv(os.path.join(_proc_dr, "fiar_panel_dispersion.csv"))
_boot_dr  = pd.read_csv(os.path.join(_proc_dr, "fiar_panel_dispersion_bootstrap.csv")).set_index("bin")
_disp23_dr = _disp_df[_disp_df["year"] == 2023].set_index("bin")
_disp24_dr = _disp_df[_disp_df["year"] == 2024].set_index("bin")

# Y-axis layout — bottom→top within each group, gap between groups
_dr_strata   = ["RR2-T3", "RR2-T2", "RR2-T1", "pooled"]
_dr_labels   = {"pooled": "Pooled", "RR2-T1": "T1", "RR2-T2": "T2", "RR2-T3": "T3"}
_dr_y90 = {s: float(i)        for i, s in enumerate(_dr_strata)}    # 0,1,2,3
_dr_y95 = {s: float(i) + 4.6  for i, s in enumerate(_dr_strata)}    # 4.6,5.6,6.6,7.6

_dr_col23 = "#2166ac"
_dr_col24 = "#c0392b"
_dr_col_sig = "#c0392b"   # p < 0.05
_dr_col_ns  = "#555555"   # CI crosses zero

fig_dr, (ax_dr_l, ax_dr_r) = plt.subplots(
    1, 2, figsize=(9.5, 5.8),
    gridspec_kw={"width_ratios": [2.5, 1.5], "wspace": 0.06},
    sharey=True,
)
fig_dr.subplots_adjust(left=0.30, right=0.96, top=0.87, bottom=0.12)

for _dr_metric, _dr_ydict in [("P90_P50", _dr_y90), ("P95_P50", _dr_y95)]:
    for _dr_s in _dr_strata:
        _dry = _dr_ydict[_dr_s]
        _v23 = float(_disp23_dr.loc[_dr_s, _dr_metric])
        _v24 = float(_disp24_dr.loc[_dr_s, _dr_metric])

        # ── Dumbbell: connecting line then markers ───────────────────────
        ax_dr_l.plot([_v23, _v24], [_dry, _dry], color="#c0c0c0", lw=1.6, zorder=1)
        ax_dr_l.scatter(_v23, _dry, color=_dr_col23, s=52, zorder=4, clip_on=False)
        ax_dr_l.scatter(_v24, _dry, color=_dr_col24, s=52, marker="s", zorder=4, clip_on=False)

        # ── Delta + 95% CI (forest-plot panel) ──────────────────────────
        _delta = float(_boot_dr.loc[_dr_s, f"delta_{_dr_metric}"])
        _ci_lo = float(_boot_dr.loc[_dr_s, f"ci_lo_{_dr_metric}"])
        _ci_hi = float(_boot_dr.loc[_dr_s, f"ci_hi_{_dr_metric}"])
        _pval  = float(_boot_dr.loc[_dr_s, f"p_value_{_dr_metric}"])
        _dc    = _dr_col_sig if _pval < 0.05 else _dr_col_ns
        ax_dr_r.errorbar(
            _delta, _dry,
            xerr=[[_delta - _ci_lo], [_ci_hi - _delta]],
            fmt="D", color=_dc, ms=5.5, capsize=3.0,
            elinewidth=1.3, markeredgewidth=0, zorder=3,
        )
        # p-value annotation right of CI
        ax_dr_r.text(
            _ci_hi + 0.004, _dry,
            f"p={_pval:.2f}" if _pval >= 0.01 else "p<0.01",
            ha="left", va="center", fontsize=6.5, color=_dc,
        )

# ── Group separator and metric-group labels ───────────────────────────────
_gap_y = 3.8  # midpoint of gap between groups
ax_dr_l.axhline(_gap_y, color="#dddddd", lw=0.8, zorder=0)
ax_dr_r.axhline(_gap_y, color="#dddddd", lw=0.8, zorder=0)

# Use get_yaxis_transform(): x in [0,1] axes fraction, y in data coords
_ytx = ax_dr_l.get_yaxis_transform()
for _gcy, _glbl in [(1.5, "P90/P50"), (6.1, "P95/P50")]:
    ax_dr_l.text(
        -0.30, _gcy, _glbl,
        transform=_ytx, ha="center", va="center",
        fontsize=9, fontweight="bold", color="#222222", rotation=90,
    )

# ── Zero reference line in CI panel ──────────────────────────────────────
ax_dr_r.axvline(0, color="#555555", lw=0.9, ls="--", zorder=1)
ax_dr_r.text(0.005, -0.4, "Δ = 0", ha="left", va="top",
             fontsize=7, color="#666666")

# ── Y-axis ticks and labels ───────────────────────────────────────────────
_all_yticks = sorted([_dr_y90[s] for s in _dr_strata] + [_dr_y95[s] for s in _dr_strata])
ax_dr_l.set_yticks(_all_yticks)
ax_dr_l.set_yticklabels(
    [_dr_labels[s] for s in _dr_strata] * 2,  # same label order for both groups
    fontsize=8.5,
)
ax_dr_l.tick_params(axis="y", length=0, pad=4)

# ── X-axis formatting ─────────────────────────────────────────────────────
ax_dr_l.set_xlim(1.78, 2.75)
ax_dr_l.xaxis.set_major_locator(mticker.MultipleLocator(0.10))
ax_dr_l.xaxis.set_minor_locator(mticker.MultipleLocator(0.05))
ax_dr_l.tick_params(axis="x", labelsize=8.5, which="both")
ax_dr_l.set_xlabel("Concentration ratio (level)", fontsize=9)

ax_dr_r.set_xlim(-0.12, 0.20)
ax_dr_r.xaxis.set_major_locator(mticker.MultipleLocator(0.05))
ax_dr_r.tick_params(axis="y", labelleft=False, length=0)
ax_dr_r.tick_params(axis="x", labelsize=8.5)
ax_dr_r.set_xlabel("Change 2023→2024  (Δ ratio)", fontsize=9)

# ── Spines ────────────────────────────────────────────────────────────────
for _ax in (ax_dr_l, ax_dr_r):
    _ax.spines[["top", "right", "left"]].set_visible(False)
    _ax.set_ylim(-0.6, 8.2)
    _ax.grid(axis="x", color="#e8e8e8", lw=0.6, zorder=0)

# ── Legend (left panel) ───────────────────────────────────────────────────
from matplotlib.lines import Line2D as _L2D
_leg_handles = [
    _L2D([0], [0], marker="o",  color="w", markerfacecolor=_dr_col23, ms=7, label="2023"),
    _L2D([0], [0], marker="s",  color="w", markerfacecolor=_dr_col24, ms=7, label="2024"),
    _L2D([0], [0], marker="D",  color="w", markerfacecolor=_dr_col_ns, ms=6,
         label="Δ  (95% CI, p ≥ 0.05)"),
    _L2D([0], [0], marker="D",  color="w", markerfacecolor=_dr_col_sig, ms=6,
         label="Δ  (95% CI, p < 0.05)"),
]
ax_dr_l.legend(
    handles=_leg_handles, fontsize=7.5,
    loc="lower right", framealpha=0.88, edgecolor="none",
)

# ── Title ─────────────────────────────────────────────────────────────────
fig_dr.suptitle(
    "Dispersion ratios by RR2.0 stratum  (balanced panel, 39 998 tracts)\n"
    "T1–T3 = terciles of 2023 share_RR2;  most 95% CIs cross zero",
    fontsize=9.5, y=0.97,
)

_dr_path = os.path.join(FIG_DIR, "fiar_dispersion_by_rr2_stratum.png")
fig_dr.savefig(_dr_path, dpi=150, bbox_inches="tight")
plt.close(fig_dr)
print(f"Saved: {_dr_path}")
# Print key values for verification
for _s in ["pooled", "RR2-T1", "RR2-T2", "RR2-T3"]:
    _r = _boot_dr.loc[_s]
    print(f"  {_s:<8}  P90/P50: {_r['delta_P90_P50']:+.4f} [{_r['ci_lo_P90_P50']:+.4f},{_r['ci_hi_P90_P50']:+.4f}] p={_r['p_value_P90_P50']:.3f} | "
          f"P95/P50: {_r['delta_P95_P50']:+.4f} [{_r['ci_lo_P95_P50']:+.4f},{_r['ci_hi_P95_P50']:+.4f}] p={_r['p_value_P95_P50']:.3f}")


print("\nScript finished.")

