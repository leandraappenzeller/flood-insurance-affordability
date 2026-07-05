"""
12_NFIP_FLOOD_RISK_DISTRIBUTION.PY — Distribution of rated flood risk, by state
============================================================================
INPUT:  data/processed/nfip_sfh_analysis.parquet  (03_nfip_filters_applied.py)
OUTPUT: output/figures/flood_risk_distribution.png
        output/tables/flood_risk_classification.csv

Categorises each in-force policy's ratedFloodZone into the risk groups
established in 02_nfip_quality_check.py::check_rated_flood_zone (Undetermined,
Minimal, Moderate, Moderate/Minimal, High (SFHA)) and plots the share of
policies falling into each category, one panel per state, split by analysis
year. Each state-year is additionally classified as "High Risk" or
"Low/Moderate Risk" based on whether a majority of its policies are rated in
a Special Flood Hazard Area (see classify_state_risk below).

STATES_OF_INTEREST controls the output: list one, two, or any number of USPS
state abbreviations below and rerun the script — no other changes needed.
"""

# %%
# =============================================================
# SETUP
# =============================================================
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import YEARS, PROCESSED_DATA_DIR, OUTPUT_FIGURES_DIR, OUTPUT_TABLES_DIR

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import duckdb

BASE_DIR  = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROC_DIR  = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)
FIG_DIR   = os.path.join(BASE_DIR, OUTPUT_FIGURES_DIR)
TABLE_DIR = os.path.join(BASE_DIR, OUTPUT_TABLES_DIR)
os.makedirs(FIG_DIR, exist_ok=True)
os.makedirs(TABLE_DIR, exist_ok=True)

NFIP_ANALYSIS_FILE = "nfip_sfh_analysis.parquet"

# The 51 analysis states (50 states + DC) — excludes NFIP territory codes
# (GU, MP, PR, VI) not covered by the ACS state-level analysis elsewhere in
# this project (e.g. 07_fiar.py::_ACS_MEDIAN_INCOME). Assign this to
# STATES_OF_INTEREST below for a full-coverage run across all analysis states.
US_STATES_AND_DC: list[str] = [
    "AK", "AL", "AR", "AZ", "CA", "CO", "CT", "DC", "DE", "FL", "GA", "HI",
    "IA", "ID", "IL", "IN", "KS", "KY", "LA", "MA", "MD", "ME", "MI", "MN",
    "MO", "MS", "MT", "NC", "ND", "NE", "NH", "NJ", "NM", "NV", "NY", "OH",
    "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VA", "VT", "WA",
    "WI", "WV", "WY",
]

# --- STATES OF INTEREST ---
# List the USPS state abbreviations to show below — one, two, or any number.
# Set to US_STATES_AND_DC for a full-coverage run across all 51 analysis states.
STATES_OF_INTEREST: list[str] = ["FL", "AZ"]

# Risk categories, in display order — same scheme as
# 02_nfip_quality_check.py::check_rated_flood_zone.
RISK_CATEGORIES: list[str] = [
    "Undetermined", "Minimal", "Moderate", "Moderate/Minimal", "High (SFHA)",
]

# Majority-share threshold for classify_state_risk below.
RISK_CLASS_THRESHOLD = 0.5

print("Script started.")
print(f"States of interest: {', '.join(STATES_OF_INTEREST)}")


# =============================================================
# Categorise ratedFloodZone into risk groups
# =============================================================

def categorize_flood_zone(rated_flood_zone: pd.Series) -> pd.Series:
    """
    Map ratedFloodZone codes to risk categories.

    Same scheme as 02_nfip_quality_check.py::check_rated_flood_zone:
      Undetermined     — null or 'D'
      Minimal          — 'C'
      Moderate         — 'B'
      Moderate/Minimal — 'X'
      High (SFHA)      — starts with 'A' or 'V'
    """
    z = rated_flood_zone.astype(str)
    conditions = [
        rated_flood_zone.isnull() | (z == "D"),
        z == "C",
        z == "B",
        z == "X",
        z.str.startswith(("A", "V")),
    ]
    return pd.Series(
        np.select(conditions, RISK_CATEGORIES, default="Unknown"),
        index=rated_flood_zone.index,
    )


def classify_state_risk(shares: pd.Series) -> str:
    """
    Classify a state-year's flood-risk profile from its category shares.

    Binary majority rule (RISK_CLASS_THRESHOLD = 0.5), based on the share of
    policies rated in a Special Flood Hazard Area (High (SFHA) category — a
    direct proxy for SFHA status, since SFHA = zones starting with 'A' or 'V'):
      "High Risk"         — High (SFHA) share > threshold
      "Low/Moderate Risk" — otherwise (non-SFHA majority)
    """
    if shares["High (SFHA)"] > RISK_CLASS_THRESHOLD:
        return "High Risk"
    return "Low/Moderate Risk"


# %%
# =============================================================
# LOAD — in-force policies for the selected states, all analysis years
# =============================================================

nfip_path_sql = os.path.join(PROC_DIR, NFIP_ANALYSIS_FILE).replace("\\", "/")
states_sql    = ", ".join(f"'{s}'" for s in STATES_OF_INTEREST)

con = duckdb.connect()
con.execute("SET memory_limit='3GB'")
con.execute("SET threads=2")

year_frames = []
for year in YEARS:
    df_year = con.execute(f"""
        SELECT propertyState, ratedFloodZone, {year} AS analysis_year
        FROM read_parquet('{nfip_path_sql}')
        WHERE propertyState IN ({states_sql})
          AND policyEffectiveDate   <= '{year}-12-31'
          AND policyTerminationDate >= '{year}-01-01'
    """).df()
    year_frames.append(df_year)
con.close()

df = pd.concat(year_frames, ignore_index=True)
df["risk_category"] = categorize_flood_zone(df["ratedFloodZone"])

for state in STATES_OF_INTEREST:
    if (df["propertyState"] == state).sum() == 0:
        print(f"WARNING: no in-force policies found for '{state}' — "
              f"check the abbreviation in STATES_OF_INTEREST.")


# %%
# =============================================================
# FIGURE: rated flood risk distribution, by state and year
# =============================================================

shares_by_state: dict[str, pd.DataFrame] = {}
for state in STATES_OF_INTEREST:
    df_state    = df[df["propertyState"] == state]
    year_shares = {}
    for year in YEARS:
        counts = df_state.loc[df_state["analysis_year"] == year, "risk_category"] \
            .value_counts().reindex(RISK_CATEGORIES, fill_value=0)
        total = counts.sum()
        year_shares[year] = counts / total if total > 0 else counts.astype(float)
    shares_by_state[state] = pd.DataFrame(year_shares)

    print(f"\n  {state} — share of in-force policies by risk category:")
    print(shares_by_state[state].round(4))

n_states  = len(STATES_OF_INTEREST)
fig, axes = plt.subplots(1, n_states, figsize=(6 * n_states, 6), sharey=True)
if n_states == 1:
    axes = [axes]

bar_width = 0.8 / len(YEARS)
x = range(len(RISK_CATEGORIES))

for ax, state in zip(axes, STATES_OF_INTEREST):
    df_shares = shares_by_state[state]
    for i, year in enumerate(YEARS):
        offset = (i - (len(YEARS) - 1) / 2) * bar_width
        ax.bar(
            [xi + offset for xi in x], df_shares[year].to_numpy(dtype=float),
            width=bar_width, label=str(year),
        )
    ax.set_xticks(list(x))
    ax.set_xticklabels(RISK_CATEGORIES, rotation=30, ha="right")
    ax.set_ylim(0, 1)
    ax.set_title(state)
    ax.legend(title="Analysis year")

axes[0].set_ylabel("Share of in-force policies")
fig.suptitle(
    "Distribution of rated flood risk, by state\n"
    "(ratedFloodZone categorised per 02_nfip_quality_check.py)",
    y=1.02,
)
fig.tight_layout()
output_path = os.path.join(FIG_DIR, "flood_risk_distribution.png")
fig.savefig(output_path, dpi=150, bbox_inches="tight")
plt.close(fig)

print(f"\nSaved: {output_path}")


# %%
# =============================================================
# CLASSIFY — single risk label per state and year
# =============================================================

classification_rows = []
for state in STATES_OF_INTEREST:
    df_shares = shares_by_state[state]
    for year in YEARS:
        shares = df_shares[year]
        classification_rows.append({
            "state":                  state,
            "year":                   year,
            "share_minimal":          shares["Minimal"],
            "share_moderate":         shares["Moderate"],
            "share_moderate_minimal": shares["Moderate/Minimal"],
            "share_high_sfha":        shares["High (SFHA)"],
            "risk_class":             classify_state_risk(shares),
        })

df_classification = pd.DataFrame(classification_rows)
print(f"\nRisk classification (> {int(100*RISK_CLASS_THRESHOLD)}% majority share):")
print(df_classification.round(4).to_string(index=False))

table_path = os.path.join(TABLE_DIR, "flood_risk_classification.csv")
df_classification.to_csv(table_path, index=False)
print(f"\nSaved: {table_path}")

print("\nScript finished.")
