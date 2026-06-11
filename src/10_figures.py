"""
10_FIGURES.PY — Descriptive figures for the analysis dataset
==============================================================
INPUT:  data/processed/nfip_sfh_analysis.parquet  (NFIP, analysis-ready)
        data/raw/acs_B19013_{YEAR}.parquet        (ACS median household income)
OUTPUT: output/figures/*.png

Figures:
  income_vs_deductible — tract-level median household income (ACS B19013)
  vs. mean NFIP building deductible, for STATE_CODE.
"""

# %%
# =============================================================
# SETUP
# =============================================================
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import (
    STATE_CODE, YEARS, NFIP_PROCESSED_PATH,
    RAW_DATA_DIR, OUTPUT_FIGURES_DIR,
)

import pandas as pd
import matplotlib.pyplot as plt

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR  = os.path.join(BASE_DIR, RAW_DATA_DIR)
FIG_DIR  = os.path.join(BASE_DIR, OUTPUT_FIGURES_DIR)
os.makedirs(FIG_DIR, exist_ok=True)

# Building deductible code -> dollar amount (FEMA NFIP Technical Documentation).
# Same mapping as used in 02_nfip_quality_check.py (check_building_deductible_code).
DEDUCTIBLE_MAP = {
    '0': 500,   '1': 1000,  '2': 2000,  '3': 3000,  '4': 4000,
    '5': 5000,  '9': 750,   'A': 10000, 'B': 15000, 'C': 20000,
    'D': 25000, 'E': 50000, 'F': 1250,  'G': 1500,  'H': 200,
}

print("Script started.")

# %%
# =============================================================
# FIGURE: median household income vs. NFIP building deductible
# =============================================================

# --- Load NFIP analysis data, restrict to STATE_CODE ---
nfip = pd.read_parquet(
    NFIP_PROCESSED_PATH,
    columns=["censusTract", "propertyState", "policyEffectiveDate", "buildingDeductibleCode"],
)
nfip = nfip[nfip["propertyState"] == STATE_CODE].copy()

# Map deductible codes to dollar amounts; drop unmapped (e.g. missing codes)
nfip["deductible"] = nfip["buildingDeductibleCode"].astype(str).map(DEDUCTIBLE_MAP)
nfip = nfip.dropna(subset=["deductible"])

# Assign each policy to an analysis year (calendar year of policyEffectiveDate)
nfip["analysis_year"] = nfip["policyEffectiveDate"].dt.year
nfip = nfip[nfip["analysis_year"].isin(YEARS)]

# Tract-level mean deductible per analysis year
tract_deductible = (
    nfip.groupby(["censusTract", "analysis_year"])["deductible"]
    .mean()
    .reset_index()
    .rename(columns={"censusTract": "fips11"})
)

# --- Load ACS median household income, restrict to STATE_CODE, merge by year ---
income_frames = []
for year in YEARS:
    acs = pd.read_parquet(
        os.path.join(RAW_DIR, f"acs_B19013_{year}.parquet"),
        columns=["fips11", "state_abbr", "median_hh_income", "analysis_year"],
    )
    acs = acs[acs["state_abbr"] == STATE_CODE]
    income_frames.append(acs)
income = pd.concat(income_frames, ignore_index=True)

merged = tract_deductible.merge(income, on=["fips11", "analysis_year"], how="inner")
merged = merged.dropna(subset=["median_hh_income", "deductible"])

print(f"Merged dataset: {len(merged):,} tract-year observations for {STATE_CODE}")

# --- Plot ---
fig, ax = plt.subplots(figsize=(8, 6))

for year, group in merged.groupby("analysis_year"):
    ax.scatter(
        group["median_hh_income"], group["deductible"],
        alpha=0.4, s=12, label=str(year),
    )

ax.set_xlabel("Median household income (USD, ACS 5-year estimate)")
ax.set_ylabel("Mean building deductible (USD, NFIP)")
ax.set_title(f"Median household income vs. NFIP building deductible — {STATE_CODE}")
ax.legend(title="Analysis year")
ax.ticklabel_format(style="plain", axis="x")

fig.tight_layout()
output_path = os.path.join(FIG_DIR, f"income_vs_deductible_{STATE_CODE}.png")
fig.savefig(output_path, dpi=150)
plt.close(fig)

print(f"Saved: {output_path}")

print("\nScript finished.")

# %%
