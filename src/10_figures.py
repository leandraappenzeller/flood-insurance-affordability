"""
10_FIGURES.PY — Descriptive figures for the analysis dataset
==============================================================
INPUT:  data/raw/acs_B19013_{YEAR}.parquet  (ACS median household income)
        data/raw/acs_B19001_{YEAR}.parquet  (ACS household income distribution)
        data/raw/acs_B25003_{YEAR}.parquet  (ACS tenure: owner vs. renter)
        data/raw/acs_B25091_{YEAR}.parquet  (ACS mortgage status of owner-occupied units)
        data/raw/acs_B17001_{YEAR}.parquet  (ACS poverty status)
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
"""

# %%
# =============================================================
# SETUP
# =============================================================
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import YEARS, RAW_DATA_DIR, OUTPUT_FIGURES_DIR

import pandas as pd
import matplotlib.pyplot as plt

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

print("\nScript finished.")

