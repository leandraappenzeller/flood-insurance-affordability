"""
14_FIGURES.PY — Descriptive figures for the analysis dataset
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


# %%
# =============================================================
# FIGURE: CER burden-threshold regime fit — "a level shift, not a
# steeper slope" (companion to 10_threshold_reg.py, Hansen 2000)
# =============================================================
# Visualises the estimated Hansen (2000) threshold in the FIAR -> CER (net
# market-exit) relationship. Policy-weighted binned CER is plotted against
# FIAR, and the two fitted regime lines (switching_intercept spec, evaluated at
# the sample-mean control contribution) are overlaid. The point of the figure:
# the discontinuity at tau_hat is a LEVEL jump (intercept) with a FLATTER slope
# above it — i.e. exit jumps then saturates, rather than the FIAR->exit slope
# steepening as H3 predicted. Inputs are written by 10_threshold_reg.py; the
# block skips cleanly if that script has not been run yet.

def _plot_cer_threshold_regime(panel: pd.DataFrame, est: pd.DataFrame, fig_dir: str) -> "str | None":
    scope = str(panel["scope"].iloc[0])
    spec  = str(panel["spec"].iloc[0])
    fdef  = str(panel["fiar_definition"].iloc[0])
    tau   = float(panel["tau_hat"].iloc[0])

    if "alpha1" not in panel.columns or "ci_lo_cluster" not in panel.columns:
        print("  Skipped cer_threshold_regime figure: regime_panel is a pre-C5 "
              "version without alpha/beta/ci_cluster columns -- re-run 10_threshold_reg.py.")
        return None
    # Regime coefficients + honest cluster CI now come from the SELF-CONTAINED
    # panel (10_threshold_reg.py C5): they are the switching_intercept fit AT
    # tau_hat_cer, so the two lines and the tau line align exactly. Re-matching
    # threshold_estimates.csv by spec would pick switching_intercept's OWN argmin
    # tau, which after the fully_switching H3 headline differs from tau_hat_cer.
    a1, a2 = float(panel["alpha1"].iloc[0]), float(panel["alpha2"].iloc[0])
    b1, b2 = float(panel["beta1"].iloc[0]),  float(panel["beta2"].iloc[0])
    disc   = (a2 - a1) + (b2 - b1) * tau          # switching_intercept level jump at tau
    # HONEST width: the county-block cluster CI, not the narrower het-robust LR CI.
    ci_lo, ci_hi = float(panel["ci_lo_cluster"].iloc[0]), float(panel["ci_hi_cluster"].iloc[0])

    # Optional annotation: this decomposition's own (switching_intercept) H3
    # slope-test p. The HEADLINE H3 verdict is reported under the pre-registered
    # fully_switching spec in threshold_estimates.csv, NOT read off this figure.
    sel = ((est["outcome"] == "CER") & (est["sample"] == "full")
           & (est["spec"] == spec) & (est["scope"] == scope)
           & (est["weighting"] == "policy") & (est["fiar_definition"] == fdef))
    hit = est[sel]
    p1 = float(hit.iloc[0]["p_one_sided"]) if not hit.empty else float("nan")

    fiar   = panel["fiar"].to_numpy(dtype=float)
    cer    = panel["cer"].to_numpy(dtype=float)
    wt     = panel["weight"].to_numpy(dtype=float)
    fitted = panel["fitted"].to_numpy(dtype=float)
    below  = fiar <= tau

    # Common control baseline: X'g per tract = fitted - (alpha_r + beta_r*fiar).
    # Its policy-weighted mean anchors both regime lines at the same control
    # level, so their vertical gap at tau_hat equals the model discontinuity.
    xg = np.where(below, fitted - (a1 + b1 * fiar), fitted - (a2 + b2 * fiar))
    offset = float(np.average(xg, weights=wt))
    line1 = lambda qq: a1 + offset + b1 * qq
    line2 = lambda qq: a2 + offset + b2 * qq

    # Policy-weighted binned CER (equal-count FIAR bins), display-trimmed 1/99%.
    qlo, qhi = np.quantile(fiar, [0.01, 0.99])
    disp = (fiar >= qlo) & (fiar <= qhi)
    edges = np.unique(np.quantile(fiar[disp], np.linspace(0.0, 1.0, 31)))
    idx = np.clip(np.digitize(fiar, edges) - 1, 0, len(edges) - 2)
    bx, by, bw = [], [], []
    for b in range(len(edges) - 1):
        m = disp & (idx == b)
        if m.sum() < 5:
            continue
        bx.append(np.average(fiar[m], weights=wt[m]))
        by.append(np.average(cer[m], weights=wt[m]))
        bw.append(float(wt[m].sum()))
    bx, by, bw = np.array(bx), np.array(by), np.array(bw)

    fig, ax = plt.subplots(figsize=(9.5, 5.8))
    ax.axhline(0.0, color="0.8", lw=0.8, zorder=0)
    ax.axvspan(ci_lo, ci_hi, color="0.5", alpha=0.12, zorder=1,
               label=f"τ̂ 95% CI (cluster) [{ci_lo * 100:.2f}%, {ci_hi * 100:.2f}%]")
    ax.axvline(tau, color="black", ls="--", lw=1.3, zorder=2)

    sizes = 25 + 200 * (bw / bw.max())
    ax.scatter(bx, by, s=sizes, color="#5B8FB9", alpha=0.75, edgecolor="white",
               linewidth=0.5, zorder=3, label="policy-weighted binned CER (marker ∝ policies)")

    g1 = np.linspace(min(qlo, bx.min()), tau, 100)
    g2 = np.linspace(tau, max(qhi, bx.max()), 100)
    ax.plot(g1, line1(g1), color="#2E7D32", lw=2.6, zorder=4,
            label=f"below τ̂:  slope β₁ = {b1:+.2f}  (CER rises with burden)")
    ax.plot(g2, line2(g2), color="#C62828", lw=2.6, zorder=4,
            label=f"above τ̂:  slope β₂ = {b2:+.2f}  (flat — saturation)")

    y1t, y2t = float(line1(tau)), float(line2(tau))
    ax.annotate("", xy=(tau, y2t), xytext=(tau, y1t),
                arrowprops=dict(arrowstyle="<->", color="black", lw=1.6), zorder=5)
    ax.annotate(f"level jump\nΔ = {disc:+.2f}", xy=(tau, (y1t + y2t) / 2),
                xytext=(14, 0), textcoords="offset points", va="center",
                fontsize=9, fontweight="bold", zorder=6)

    if np.isfinite(p1):
        _verdict = "not supported" if p1 >= 0.05 else "slope steeper above"
        _h3line = f"{spec} slope test (β₂ > β₁): one-sided p = {p1:.2f}  →  {_verdict}\n"
    else:
        _h3line = ""
    ax.text(0.985, 0.04,
            f"{_h3line}the break is the intercept jump, not a steeper slope\n"
            f"(headline H3 verdict: pre-registered fully_switching spec, see estimates table)",
            transform=ax.transAxes, ha="right", va="bottom", fontsize=8.5,
            bbox=dict(boxstyle="round", fc="white", ec="0.7", alpha=0.92), zorder=6)

    lo = min(by.min(), y1t, y2t, float(line1(g1.min())))
    hi = max(by.max(), y1t, y2t, float(line2(g2.max())))
    pad = 0.08 * (hi - lo if hi > lo else 1.0)
    ax.set_ylim(lo - pad, hi + pad)
    ax.xaxis.set_major_formatter(mticker.PercentFormatter(xmax=1.0, decimals=1))
    ax.set_xlabel("FIAR  —  median premium / median household income")
    ax.set_ylabel("CER  —  net policy erosion 2023→2024   (1.0 = full market exit)")
    ax.grid(True, alpha=0.25, zorder=0)
    ax.legend(loc="upper left", fontsize=8.3, framealpha=0.92)
    fig.suptitle("Burden threshold in flood-insurance market exit: a level shift, not a steeper slope",
                 fontsize=11.5, fontweight="bold", y=0.98)
    ax.set_title(f"Hansen (2000) two-regime fit · spec={spec} · scope={scope} · {fdef} FIAR · "
                 f"τ̂ = {tau * 100:.2f}% of income",
                 fontsize=8.8, color="0.35")
    fig.tight_layout()

    out = os.path.join(fig_dir, "cer_threshold_regime_level_shift.png")
    fig.savefig(out, dpi=150, bbox_inches="tight")
    fig.savefig(out.replace(".png", ".pdf"), bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {out}")
    print(f"  tau_hat={tau:.4f}  beta1={b1:+.3f}  beta2={b2:+.3f}  "
          f"discontinuity={disc:+.3f}  H3 p_one_sided={p1:.3f}")
    return out


_PROC_DIR   = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)
_panel_path = os.path.join(_PROC_DIR, "threshold_regime_panel.parquet")
_est_path   = os.path.join(_PROC_DIR, "threshold_estimates.csv")
if os.path.exists(_panel_path) and os.path.exists(_est_path):
    _plot_cer_threshold_regime(pd.read_parquet(_panel_path), pd.read_csv(_est_path), FIG_DIR)
else:
    print(f"  Skipped cer_threshold_regime figure: run 10_threshold_reg.py first "
          f"(need {os.path.basename(_panel_path)} + {os.path.basename(_est_path)}).")


# %%
# =============================================================
# FIGURE: CER β₂−β₁ spec sensitivity (dot-and-whisker)
# =============================================================
# The H3 slope contrast (β₂−β₁) for CER can change sign across the three
# threshold specifications. The headline verdict is fixed ex ante on the
# pre-registered fully_switching spec (10_threshold_reg.py C3); this figure
# discloses the full cross-spec band (± cluster-robust 95%) openly, so "the
# result depends on the spec" is shown rather than buried in a print statement.

def _plot_cer_spec_sensitivity(est: pd.DataFrame, scope: str, fdef: str, fig_dir: str) -> "str | None":
    order = ["fully_switching", "switching_intercept", "common_intercept"]
    sel = ((est["outcome"] == "CER") & (est["sample"] == "full")
           & (est["scope"] == scope) & (est["weighting"] == "policy")
           & (est["fiar_definition"] == fdef))
    sub = est[sel]
    data = []
    for sp in order:
        r = sub[sub["spec"] == sp]
        if r.empty:
            continue
        r0 = r.iloc[0]
        # The pre-registered primary CER row is the only one carrying a Holm p.
        primary = bool(pd.notna(r0.get("holm_p_one_sided", np.nan)))
        data.append((sp, float(r0["beta_diff"]), float(r0["beta_diff_se"]), primary))
    if not data:
        print("  Skipped cer_spec_sensitivity figure: no CER/full rows for scope/definition.")
        return None

    fig, ax = plt.subplots(figsize=(8.6, 3.4))
    ys = np.arange(len(data))[::-1]
    labelled = False
    for y, (sp, bd, se, primary) in zip(ys, data):
        lbl = "pre-registered primary (H3 verdict)" if (primary and not labelled) else None
        if primary:
            labelled = True
        ax.errorbar(bd, y, xerr=1.96 * se, fmt="o",
                    color=("#C62828" if primary else "#5B8FB9"),
                    ms=(10 if primary else 7), capsize=4, lw=1.9, zorder=3, label=lbl)
    ax.axvline(0.0, color="black", lw=1.0, ls="--", zorder=1)
    ax.set_yticks(ys)
    ax.set_yticklabels([sp + ("  ★" if primary else "") for (sp, _, _, primary) in data], fontsize=9)
    ax.set_xlabel("CER  β₂ − β₁   (slope contrast; > 0 ⇒ steeper above τ̂)   ± cluster-robust 95%")
    ax.set_ylim(-0.6, len(data) - 0.4)
    ax.grid(True, axis="x", alpha=0.25, zorder=0)
    ax.set_title(f"CER slope contrast across threshold specs · scope={scope} · {fdef} FIAR\n"
                 f"(headline read off the ★ pre-registered spec only, not the sign that suits H3)",
                 fontsize=9.2)
    if labelled:
        ax.legend(loc="best", fontsize=8, framealpha=0.92)
    fig.tight_layout()
    out = os.path.join(fig_dir, "cer_spec_sensitivity.png")
    fig.savefig(out, dpi=150, bbox_inches="tight")
    fig.savefig(out.replace(".png", ".pdf"), bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {out}")
    return out


if os.path.exists(_panel_path) and os.path.exists(_est_path):
    _p_meta = pd.read_parquet(_panel_path)
    _plot_cer_spec_sensitivity(pd.read_csv(_est_path), str(_p_meta["scope"].iloc[0]),
                               str(_p_meta["fiar_definition"].iloc[0]), FIG_DIR)
else:
    print("  Skipped cer_spec_sensitivity figure: run 10_threshold_reg.py first.")


# %%
# =============================================================
# FIGURE: HBS(τ̂) affordability burden by income tercile (equity)
# =============================================================
# The affordability-burden-falls-on-low-income story: Household Burden Share at
# the estimated threshold, split by within-tract income tercile. Reads
# threshold_hbs.csv (10_threshold_reg.py, Step E). This is the equity figure for
# the results chapter; a high Low-income bar relative to High-income is the
# distributional finding.

_hbs_path = os.path.join(_PROC_DIR, "threshold_hbs.csv")


def _plot_hbs_equity(hbs: pd.DataFrame, fig_dir: str) -> "str | None":
    fdef = str(hbs["fiar_definition"].iloc[0]) if "fiar_definition" in hbs.columns else ""
    sub = hbs[hbs["fiar_definition"] == fdef] if "fiar_definition" in hbs.columns else hbs
    cats = [("Low\nincome", "HBS_low", "#C62828"), ("Mid\nincome", "HBS_mid", "#EF9A4D"),
            ("High\nincome", "HBS_high", "#2E7D32"), ("Overall", "HBS", "#5B8FB9")]
    labels = [c[0] for c in cats]
    means = [float(sub[c[1]].mean()) for c in cats]
    colors = [c[2] for c in cats]

    fig, ax = plt.subplots(figsize=(7.4, 4.6))
    bars = ax.bar(labels, means, color=colors, edgecolor="white", linewidth=0.8, zorder=3)
    for b, m in zip(bars, means):
        ax.text(b.get_x() + b.get_width() / 2, m, f"{m:.2f}", ha="center", va="bottom",
                fontsize=9.5, fontweight="bold")
    ax.set_ylabel("Household Burden Share at τ̂\n(fraction of tract households with premium ≥ τ̂ · income)")
    ax.set_ylim(0, max(means) * 1.18 if means and max(means) > 0 else 1.0)
    ax.grid(True, axis="y", alpha=0.25, zorder=0)
    ax.set_title(f"Affordability burden at the estimated threshold, by income tercile\n"
                 f"({fdef} FIAR · mean over {len(sub):,} tracts)", fontsize=10)
    fig.tight_layout()
    out = os.path.join(fig_dir, "hbs_equity_by_tercile.png")
    fig.savefig(out, dpi=150, bbox_inches="tight")
    fig.savefig(out.replace(".png", ".pdf"), bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {out}  (Low={means[0]:.3f} Mid={means[1]:.3f} High={means[2]:.3f} Overall={means[3]:.3f})")
    return out


if os.path.exists(_hbs_path):
    _plot_hbs_equity(pd.read_csv(_hbs_path), FIG_DIR)
else:
    print(f"  Skipped hbs_equity figure: run 10_threshold_reg.py first (need "
          f"{os.path.basename(_hbs_path)}).")


# %%
# =============================================================
# FIGURE: FL vs AZ within the national FIAR distribution (H2)
# =============================================================
# Two-panel "where do FL and AZ sit nationally" figure for H2.
#   LEFT  — policy-weighted ECDFs of FIAR_median for FL and AZ in the latest
#           analysis year, with the national policy-weighted P50/P90 as
#           vertical reference lines. Reads how each state's whole burden
#           distribution lines up against the national one.
#   RIGHT — each state's median national rank (equal-tract-weighted, the
#           CBO-comparable H2 headline) with its bootstrap 95% CI. An inset
#           plots the FL-minus-AZ gap against zero so the 2024 gap CI touching
#           zero (gap no longer distinguishable from zero) is visible directly;
#           faint 2023 markers show the year-over-year compression.
#
# Rank methodology mirrors 07_fiar.py Step H exactly (policy_weighted_rank +
# equal-tract-weighted median). The gap point estimate and CI are read from
# fiar_h2_fl_az_rank_test.csv so the numbers match the thesis test verbatim;
# only the per-state level CIs (not stored in any CSV) are bootstrapped here.

_FLAZ_LATEST   = max(YEARS)
_FLAZ_STATES   = ["FL", "AZ"]
_FLAZ_COLORS   = {"FL": "#1f77b4", "AZ": "#d95f02"}  # coastal blue / desert orange
_FLAZ_NBOOT    = 5_000
_FLAZ_SEED     = 42
_PROC_DIR_FLAZ = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)


def _policy_weighted_rank(fiar: np.ndarray, weights: np.ndarray) -> np.ndarray:
    """Per-tract percentile rank (0-100) in the policy-weighted national
    distribution. Identical construction to 07_fiar.py::policy_weighted_rank."""
    rank  = np.full(fiar.shape, np.nan, dtype=float)
    valid = np.isfinite(fiar) & np.isfinite(weights) & (weights > 0)
    v_fiar, v_w = fiar[valid], weights[valid]
    sorter   = np.argsort(v_fiar)
    w_sorted = v_w[sorter]
    cum      = np.cumsum(w_sorted)
    cum_mid  = (cum - 0.5 * w_sorted) / cum[-1]
    valid_ranks = np.empty_like(cum_mid)
    valid_ranks[sorter] = cum_mid * 100.0
    rank[valid] = valid_ranks
    return rank


def _pw_ecdf(values: np.ndarray, weights: np.ndarray):
    """Policy-weighted ECDF: sorted values and cumulative policy share."""
    order = np.argsort(values)
    xs    = values[order]
    cw    = np.cumsum(weights[order]) / weights.sum()
    # Prepend a (xs[0], 0) anchor so the step starts on the axis.
    return np.concatenate([[xs[0]], xs]), np.concatenate([[0.0], cw])


# --- Load per-year FL/AZ tract ranks + national percentiles + gap CIs --------
_flaz_ranks: dict[int, dict[str, np.ndarray]] = {}
_flaz_ecdf:  dict[str, tuple] = {}
for _yr in YEARS:
    _dff = pd.read_parquet(
        os.path.join(_PROC_DIR_FLAZ, f"fiar_tract_{_yr}.parquet"),
        columns=["propertyState", "FIAR_median", "n_policies"],
    )
    _ranks = _policy_weighted_rank(
        _dff["FIAR_median"].to_numpy(dtype=float),
        _dff["n_policies"].to_numpy(dtype=float),
    )
    _flaz_ranks[_yr] = {}
    for _st in _FLAZ_STATES:
        _m = (_dff["propertyState"] == _st).to_numpy() & np.isfinite(_ranks)
        _flaz_ranks[_yr][_st] = _ranks[_m]
        if _yr == _FLAZ_LATEST:
            _sub = _dff[(_dff["propertyState"] == _st)
                        & _dff["FIAR_median"].notna()
                        & (_dff["n_policies"] > 0)]
            _flaz_ecdf[_st] = _pw_ecdf(
                _sub["FIAR_median"].to_numpy(dtype=float),
                _sub["n_policies"].to_numpy(dtype=float),
            )

_np_df   = pd.read_csv(os.path.join(_PROC_DIR_FLAZ, "fiar_national_percentiles.csv"))
_np_row  = _np_df[_np_df["year"] == _FLAZ_LATEST].iloc[0]
_nat_p50 = float(_np_row["P50"])
_nat_p90 = float(_np_row["P90"])

_gap_df = pd.read_csv(os.path.join(_PROC_DIR_FLAZ, "fiar_h2_fl_az_rank_test.csv"))

# Bootstrap per-state median-rank 95% CIs (levels; not stored in any CSV).
# Same resampling design as test_fl_az_rank_gap so the levels are consistent
# with the gap CI read from the CSV.
_flaz_ci: dict[int, dict[str, tuple]] = {}
for _yr in YEARS:
    _rng = np.random.default_rng(_FLAZ_SEED)
    _boot = {_st: np.empty(_FLAZ_NBOOT) for _st in _FLAZ_STATES}
    for _b in range(_FLAZ_NBOOT):
        for _st in _FLAZ_STATES:
            _r = _flaz_ranks[_yr][_st]
            _boot[_st][_b] = np.median(_rng.choice(_r, size=len(_r), replace=True))
    _flaz_ci[_yr] = {
        _st: (float(np.median(_flaz_ranks[_yr][_st])),
              *np.percentile(_boot[_st], [2.5, 97.5]))
        for _st in _FLAZ_STATES
    }

# --- Draw ---------------------------------------------------------------------
fig, (axL, axR) = plt.subplots(1, 2, figsize=(14, 6))

# LEFT: policy-weighted ECDFs -------------------------------------------------
for _st in _FLAZ_STATES:
    _x, _y = _flaz_ecdf[_st]
    axL.step(_x * 100, _y, where="post", color=_FLAZ_COLORS[_st], lw=2.2,
             label=f"{_st}  (n = {len(_flaz_ranks[_FLAZ_LATEST][_st]):,} tracts)")

for _pval, _plab in [(_nat_p50, "National P50"), (_nat_p90, "National P90")]:
    axL.axvline(_pval * 100, color="0.35", ls="--", lw=1.3, zorder=1)
    axL.text(_pval * 100 - 0.07, 0.55, f"{_plab} = {_pval*100:.2f}%", rotation=90,
             ha="right", va="center", fontsize=8.5, color="0.35",
             bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.75))

axL.set_xlim(0, 4.5)
axL.set_ylim(0, 1.0)
axL.set_xticks([0, 1, 2, 3, 4])
axL.set_xlabel("FIAR_median  (annual premium / median household income)")
axL.set_ylabel("Policy-weighted cumulative share of policies")
axL.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.0f}%"))
axL.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.0%}"))
axL.grid(True, alpha=0.25)
axL.legend(loc="lower right", fontsize=9, title=f"Policy-weighted ECDF, {_FLAZ_LATEST}")
axL.set_title(f"Where FL and AZ sit in the national burden distribution ({_FLAZ_LATEST})",
              fontsize=10)

# RIGHT: median national rank with 95% CI -------------------------------------
_ypos = {"FL": 1.0, "AZ": 0.0}
_dy   = 0.16  # vertical offset for the faint earlier-year markers
_earlier, _latest = min(YEARS), max(YEARS)

for _st in _FLAZ_STATES:
    # latest year (solid)
    _pt, _lo, _hi = _flaz_ci[_latest][_st]
    axR.errorbar(_pt, _ypos[_st], xerr=[[_pt - _lo], [_hi - _pt]], fmt="o",
                 color=_FLAZ_COLORS[_st], ecolor=_FLAZ_COLORS[_st], elinewidth=2.2,
                 capsize=5, markersize=9, zorder=4,
                 label=f"{_st} {_latest}" if _st == "FL" else None)
    axR.text(_pt, _ypos[_st] + 0.07, f"{_pt:.1f}", ha="center", va="bottom",
             fontsize=9, fontweight="bold", color=_FLAZ_COLORS[_st])
    # earlier year (faint, offset up)
    _pt0, _lo0, _hi0 = _flaz_ci[_earlier][_st]
    axR.errorbar(_pt0, _ypos[_st] + _dy, xerr=[[_pt0 - _lo0], [_hi0 - _pt0]],
                 fmt="o", mfc="white", color=_FLAZ_COLORS[_st],
                 ecolor=_FLAZ_COLORS[_st], elinewidth=1.2, capsize=3,
                 markersize=6, alpha=0.5, zorder=3)

axR.set_yticks([_ypos[s] for s in _FLAZ_STATES])
axR.set_yticklabels(_FLAZ_STATES, fontsize=11)
axR.set_xlim(43, 59)
axR.set_ylim(-0.5, 1.55)
axR.set_xlabel("Median national rank of a state's tracts\n"
               "(equal-tract-weighted; policy-weighted FIAR distribution, 0–100)")
axR.grid(True, axis="x", alpha=0.25)
axR.set_title(f"Median national rank, FL vs AZ  ·  solid = {_latest}, faint = {_earlier}",
              fontsize=10)

# proxy legend entries for solid vs faint markers
from matplotlib.lines import Line2D
_rank_handles = [
    Line2D([0], [0], marker="o", color="0.35", lw=0, markersize=9, label=f"{_latest} (95% CI)"),
    Line2D([0], [0], marker="o", color="0.35", mfc="white", lw=0, markersize=6,
           alpha=0.6, label=f"{_earlier} (95% CI)"),
]
axR.legend(handles=_rank_handles, loc="upper right", fontsize=8.5, framealpha=0.9)

# Inset: FL - AZ gap vs zero (gap point + CI read from the thesis test CSV).
# Placed in the empty band between the FL (top) and AZ (bottom) rows so it
# never overlaps their markers.
ax_gap = axR.inset_axes([0.27, 0.40, 0.48, 0.26], facecolor="white")
ax_gap.patch.set_alpha(0.92)
_gy = {_latest: 1.0, _earlier: 0.0}
_gap_txt = []
for _yr in YEARS:
    _g   = _gap_df[_gap_df["year"] == _yr].iloc[0]
    _sol = (_yr == _latest)
    _gcol = "0.15" if _sol else "0.55"
    ax_gap.errorbar(
        _g["gap_FL_minus_AZ"], _gy[_yr],
        xerr=[[_g["gap_FL_minus_AZ"] - _g["ci_lo"]], [_g["ci_hi"] - _g["gap_FL_minus_AZ"]]],
        fmt="o", color=_gcol, ecolor=_gcol,
        elinewidth=2.0 if _sol else 1.2, capsize=4, markersize=7 if _sol else 5,
        alpha=1.0 if _sol else 0.6, zorder=4,
    )
    _gap_txt.append((f"{_yr}:  {_g['gap_FL_minus_AZ']:+.1f}  "
                     f"[{_g['ci_lo']:+.1f}, {_g['ci_hi']:+.1f}]   p={_g['p_value']:.3f}", _gcol))
ax_gap.axvline(0, color="#c0392b", lw=1.4, zorder=2)
ax_gap.set_yticks([_gy[_earlier], _gy[_latest]])
ax_gap.set_yticklabels([str(_earlier), str(_latest)], fontsize=7.5)
ax_gap.set_ylim(-0.7, 2.6)
ax_gap.set_xlim(-4, 15)
ax_gap.tick_params(labelsize=7)
ax_gap.set_title("FL − AZ rank gap vs 0", fontsize=7.8, loc="left", fontweight="bold")
ax_gap.grid(True, axis="x", alpha=0.3)
ax_gap.spines[["top", "right"]].set_visible(False)
# stacked value labels anchored top-left inside the inset (no overflow)
for _i, (_t, _c) in enumerate(_gap_txt):
    ax_gap.text(0.02, 0.95 - _i * 0.13, _t, transform=ax_gap.transAxes,
                ha="left", va="top", fontsize=7.0, color=_c)

fig.suptitle(
    f"Florida vs Arizona within the national flood-insurance burden distribution ({_FLAZ_LATEST})\n"
    f"H2 — coastal (FL) vs inland (AZ); the {_FLAZ_LATEST} rank gap's 95% CI now touches zero",
    fontsize=12, fontweight="bold", y=1.02,
)
fig.tight_layout()
_flaz_out = os.path.join(FIG_DIR, "fl_az_national_distribution.png")
fig.savefig(_flaz_out, dpi=150, bbox_inches="tight")
fig.savefig(_flaz_out.replace(".png", ".pdf"), bbox_inches="tight")
plt.close(fig)
print(f"Saved: {_flaz_out}")


# %%
# =============================================================
# FIGURE: risk vs burden across states — normalisation dependence (H2 pt 2)
# =============================================================
# H2 part 2 asks whether a state's median national FIAR rank rises with its
# FEMA NRI flood EAL. The answer flips with the EAL normalisation, and this
# figure makes that dependence visible:
#   MAIN  — median rank vs PER-TRACT flood EAL (log x). Positive, significant
#           monotonic association (Spearman rho > 0): once exposure is put on a
#           per-tract basis, higher-risk states do rank higher on burden.
#   SMALL — median rank vs TOTAL flood EAL (log x). Slope ~ 0 (rho ~ 0): the
#           unnormalised dollar total is dominated by a few large states and
#           carries no rank signal.
# Spearman rho / p are read from fiar_h2_state_rank_eal_corr.csv so the
# annotations match 07_fiar.py's permutation test verbatim; the drawn line is
# an OLS-on-log(EAL) visual trend only. FL and AZ are highlighted for continuity
# with the FL-vs-AZ figure.

_RB_YEAR     = max(YEARS)
_RB_COLORS   = {"FL": "#1f77b4", "AZ": "#d95f02"}
_PROC_DIR_RB = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)

_rb = pd.read_csv(os.path.join(_PROC_DIR_RB, "fiar_h2_state_rank_summary.csv"))
_rb = _rb[_rb["year"] == _RB_YEAR].dropna(
    subset=["FLOOD_EALT", "FLOOD_EALT_per_tract", "median_rank"]
).copy()

_rb_corr = pd.read_csv(os.path.join(_PROC_DIR_RB, "fiar_h2_state_rank_eal_corr.csv"))


def _rb_rho_p(col: str) -> tuple[float, float]:
    _r = _rb_corr[(_rb_corr["year"] == _RB_YEAR) & (_rb_corr["eal_col"] == col)].iloc[0]
    return float(_r["spearman_rho"]), float(_r["p_value"])


def _usd_fmt(v: float, _pos=None) -> str:
    if v >= 1e9:
        return f"${v/1e9:.0f}B"
    if v >= 1e6:
        return f"${v/1e6:.0f}M"
    if v >= 1e3:
        return f"${v/1e3:.0f}k"
    return f"${v:.0f}"


def _rb_panel(ax, xcol, xlabel, rho, p, show_ylabel, ticks):
    x = _rb[xcol].to_numpy(dtype=float)
    y = _rb["median_rank"].to_numpy(dtype=float)
    ax.scatter(x, y, s=34, color="0.62", alpha=0.65, edgecolor="white",
               linewidth=0.4, zorder=3)

    # OLS trend on log10(EAL) — a visual monotone trend consistent with the
    # rank-based Spearman test annotated below (not itself the test statistic).
    lx = np.log10(x)
    m, b = np.polyfit(lx, y, 1)
    xs = np.linspace(x.min(), x.max(), 200)
    ax.plot(xs, m * np.log10(xs) + b, color="#c0392b", lw=2.0, zorder=4)

    for _st in ["FL", "AZ"]:
        _row = _rb[_rb["state_abbr"] == _st]
        if _row.empty:
            continue
        _xv = float(_row[xcol].iloc[0])
        _yv = float(_row["median_rank"].iloc[0])
        ax.scatter([_xv], [_yv], s=95, color=_RB_COLORS[_st], edgecolor="black",
                   linewidth=0.8, zorder=5)
        ax.annotate(_st, (_xv, _yv), textcoords="offset points", xytext=(8, 6),
                    fontsize=11, fontweight="bold", color=_RB_COLORS[_st], zorder=6)

    ax.set_xscale("log")
    ax.set_xlabel(xlabel)
    if show_ylabel:
        ax.set_ylabel("State median national FIAR rank  (0–100)")
    ax.xaxis.set_major_locator(mticker.FixedLocator(ticks))
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(_usd_fmt))
    ax.xaxis.set_minor_formatter(mticker.NullFormatter())
    ax.grid(True, which="both", alpha=0.22)
    _sig = "significant" if p < 0.05 else "not significant"
    ax.text(0.04, 0.97, f"Spearman ρ = {rho:+.2f}\np = {p:.3f}\n({_sig}; n = {len(_rb)})",
            transform=ax.transAxes, va="top", ha="left", fontsize=9.5,
            bbox=dict(boxstyle="round", fc="white", ec="0.7", alpha=0.92))


_rho_pt,  _p_pt  = _rb_rho_p("FLOOD_EALT_per_tract")
_rho_tot, _p_tot = _rb_rho_p("FLOOD_EALT")

fig = plt.figure(figsize=(14, 6.5))
_gs = fig.add_gridspec(1, 2, width_ratios=[1.7, 1.0], wspace=0.05)
axM = fig.add_subplot(_gs[0, 0])
axS = fig.add_subplot(_gs[0, 1], sharey=axM)

_rb_panel(axM, "FLOOD_EALT_per_tract",
          "Per-tract NRI flood EAL  —  USD per tract (log scale)", _rho_pt, _p_pt, True,
          ticks=[4e5, 6e5, 1e6, 2e6])
_rb_panel(axS, "FLOOD_EALT",
          "Total NRI flood EAL  —  USD (log scale)", _rho_tot, _p_tot, False,
          ticks=[1e8, 1e9, 1e10])
plt.setp(axS.get_yticklabels(), visible=False)

axM.set_ylim(0, 100)
axM.set_title("Normalised by exposure (per tract):  burden rank rises with flood risk",
              fontsize=10)
axS.set_title("Unnormalised dollar total:  slope ≈ 0",
              fontsize=10)

fig.suptitle(
    f"Risk vs burden across states: H2's flood-risk correlation depends on how EAL is normalised ({_RB_YEAR})\n"
    "50 states + DC · same rank as the FL-vs-AZ figure · red line = OLS-on-log trend",
    fontsize=12, fontweight="bold", y=1.02,
)
_rb_out = os.path.join(FIG_DIR, "risk_vs_burden_normalisation.png")
fig.savefig(_rb_out, dpi=150, bbox_inches="tight")
fig.savefig(_rb_out.replace(".png", ".pdf"), bbox_inches="tight")
plt.close(fig)
print(f"Saved: {_rb_out}")


# %%
# =============================================================
# FIGURE: dynamic indicators across income groups (low/medium/high)
# =============================================================
# Small-multiples of the six coverage-erosion indicators (CER, CDI, DII_building,
# DII_contents, DII_combined, CTU) across the low/medium/high income-tercile groups
# from 08_CER_CDI_DII_Indicators.py Step I3 (dyn_income_group_{scope}.csv). Each panel
# shows the group's POLICY-WEIGHTED ratio-of-sums aggregate with its county-cluster
# bootstrap 95% CI; a low-vs-high Mann-Whitney significance flag (Holm-corrected across
# the six indicators) is annotated. All indicators are signed "positive = adverse /
# erosion", so a downward low->high slope = erosion concentrated in low-income tracts.
# Skips cleanly if 08 has not been run with the income split.

_IG_SCOPE     = "national"          # headline scope tag (matches 08's SCOPE=NATIONAL)
_PROC_DIR_IG  = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)
_ig_path      = os.path.join(_PROC_DIR_IG, f"dyn_income_group_{_IG_SCOPE}.csv")

_IG_ORDER   = ["CER", "CDI", "DII_building", "DII_contents", "DII_combined", "CTU"]
_IG_TITLES  = {
    "CER":          "CER — policy erosion",
    "CDI":          "CDI — coverage decline",
    "DII_building": "DII$_{bldg}$ — building deductible ↑",
    "DII_contents": "DII$_{cont}$ — contents deductible ↑",
    "DII_combined": "DII$_{comb}$ — total deductible ↑",
    "CTU":          "CTU — contents take-up fall",
}
_IG_GROUPS  = ["low", "medium", "high"]
_IG_GLABELS = {"low": "Low", "medium": "Mid", "high": "High"}
# Sequential: low income = deepest red (most adverse if the gradient is negative-sloped).
_IG_GCOLORS = {"low": "#b2182b", "medium": "#ef8a62", "high": "#2166ac"}

if not os.path.exists(_ig_path):
    print(f"  Skipped income-group figure: run 08_CER_CDI_DII_Indicators.py first "
          f"(need {os.path.basename(_ig_path)}).")
else:
    _ig_df = pd.read_csv(_ig_path)
    _ig_grp = _ig_df[_ig_df["group"].isin(_IG_GROUPS)].copy()
    _ig_mwu = _ig_df[_ig_df["group"] == "low_vs_high_MWU"].set_index("indicator")

    # Income band edges (same for every indicator) for the subtitle.
    _ig_lo_cut = float(_ig_grp.loc[_ig_grp["group"] == "medium", "income_lo"].iloc[0])
    _ig_hi_cut = float(_ig_grp.loc[_ig_grp["group"] == "high",   "income_lo"].iloc[0])

    fig_ig, axes_ig = plt.subplots(2, 3, figsize=(13.5, 7.6))
    axes_ig = axes_ig.flatten()

    for _axi, _ind in zip(axes_ig, _IG_ORDER):
        _sub = _ig_grp[_ig_grp["indicator"] == _ind].set_index("group")
        _xs  = list(range(len(_IG_GROUPS)))
        for _xi, _g in zip(_xs, _IG_GROUPS):
            if _g not in _sub.index:
                continue
            _pt = float(_sub.loc[_g, "pooled_aggregate"])
            _lo = float(_sub.loc[_g, "agg_ci_lo"])
            _hi = float(_sub.loc[_g, "agg_ci_hi"])
            _axi.errorbar(
                _xi, _pt, yerr=[[_pt - _lo], [_hi - _pt]],
                fmt="o", ms=8, color=_IG_GCOLORS[_g], ecolor=_IG_GCOLORS[_g],
                elinewidth=2.0, capsize=4, zorder=4,
            )
            _axi.text(_xi, _hi, f"{_pt:+.3f}", ha="center", va="bottom",
                      fontsize=7.5, color=_IG_GCOLORS[_g])

        _axi.axhline(0.0, color="0.6", lw=0.9, ls="--", zorder=1)
        _axi.set_xticks(_xs)
        _axi.set_xticklabels([_IG_GLABELS[_g] for _g in _IG_GROUPS], fontsize=9)
        _axi.set_xlim(-0.45, len(_IG_GROUPS) - 0.55)
        _axi.set_title(_IG_TITLES[_ind], fontsize=9.5, pad=4)
        _axi.grid(axis="y", lw=0.4, alpha=0.30, color="gray")
        _axi.spines[["top", "right"]].set_visible(False)
        _axi.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:+.3f}"))

        # low-vs-high Mann-Whitney (Holm-adjusted) significance flag, top-left of panel.
        if _ind in _ig_mwu.index:
            _pv = float(_ig_mwu.loc[_ind, "mwu_p_holm"])
            _star = ("***" if _pv < 0.001 else "**" if _pv < 0.01
                     else "*" if _pv < 0.05 else "n.s.")
            _plab = "p<0.001" if _pv < 0.001 else f"p={_pv:.3f}"
            _axi.text(0.97, 0.05, f"low vs high: {_star}\n{_plab}",
                      transform=_axi.transAxes, ha="right", va="bottom", fontsize=7.5,
                      color="#222222",
                      bbox=dict(boxstyle="round,pad=0.28", fc="white",
                                ec="0.75", alpha=0.9))

    fig_ig.suptitle(
        "Dynamic coverage-erosion indicators across tract income groups "
        f"(policy-weighted terciles: low ≤ ${_ig_lo_cut:,.0f} < mid ≤ ${_ig_hi_cut:,.0f} < high)\n"
        "Points = policy-weighted ratio-of-sums aggregate · whiskers = county-cluster "
        "bootstrap 95% CI · all indicators signed so positive = erosion",
        fontsize=10.5, y=1.02,
    )
    fig_ig.tight_layout()
    _ig_out = os.path.join(FIG_DIR, "dyn_indicators_by_income_group.png")
    fig_ig.savefig(_ig_out, dpi=150, bbox_inches="tight")
    fig_ig.savefig(_ig_out.replace(".png", ".pdf"), bbox_inches="tight")
    plt.close(fig_ig)
    print(f"Saved: {_ig_out}")
    for _ind in _IG_ORDER:
        _sub = _ig_grp[_ig_grp["indicator"] == _ind].set_index("group")
        _vals = "  ".join(
            f"{_g}={float(_sub.loc[_g, 'pooled_aggregate']):+.4f}"
            for _g in _IG_GROUPS if _g in _sub.index)
        _pv = float(_ig_mwu.loc[_ind, "mwu_p_holm"]) if _ind in _ig_mwu.index else float("nan")
        print(f"  {_ind:<13} {_vals}   low-vs-high Holm p={_pv:.3f}")


print("\nScript finished.")

