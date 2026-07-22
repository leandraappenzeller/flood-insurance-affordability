"""
09b_SQ1_robustness.PY — SQ1 robustness battery for the national FIAR results
============================================================================
Robustness companion to 09_SQ1_national.py. Stress-tests the national FIAR
distribution and the H1 benchmark comparison against alternative income
vintages, subsamples, and the minimum-policies threshold. Kept separate from the
headline SQ1 file so the main narrative stays clean.

INPUT
-----
  data/processed/fiar_tract_{YEAR}.parquet      (09_SQ1_national.py) — the FIAR
                                                tract file (full sample)
  data/processed/nfip_sfh_analysis.parquet      (03_) — re-aggregated for the
                                                building-only / min-policies runs
  data/processed/acs_analysis_{YEAR}.parquet    (06_) — income for the inline joins
  hardcoded B19013 ACS 1-yr & 5-yr income constants (income-vintage robustness)
  data/processed/fiar_unmatched_tracts.csv      (07_ACSNFIPMatch.py) — dropped tracts
                                                by cause, for the ROB4 crosswalk check
  data/raw/tab20_tract20_tract10_natl.txt       Census 2020<->2010 tract relationship
                                                file (optional manual download; ROB4 is
                                                skipped if absent)

OUTPUT
------
  data/processed/fiar_robustness_oneyear.csv          ACS 1-yr vs 5-yr income (ROB1)
  data/processed/fiar_robustness_building_only.csv    building-only subsample (ROB2)
  data/processed/fiar_robustness_min_policies.csv     min-policies threshold (ROB3)
  data/processed/fiar_robustness_vintage_crosswalk.csv  vintage-tract ground-truth check (ROB4)
  data/processed/fiar_concentration_full_sample.csv   full-sample concentration (ROB5)

ROBUSTNESS CHECKS  (ROB1-3 migrated from the old monolithic 07_fiar.py;
                    ROB4 migrated from the former diag_vintage_crosswalk_check.py;
                    ROB5 migrated from 09_SQ1_national.py's dispersion/concentration work)
------------------------------------------------------------------------------
  ROB1  run_robustness_oneyear()
        ACS 1-year vs 5-year income denominator at national + state level. ACS
        1-year has no tract-level data, so this operates on aggregate premium
        statistics only, using hardcoded B19013 constants; emits a CBO/Choi
        benchmark comparison table.
  ROB2  compute_building_only_robustness()
        Building-only subsample (totalContentsInsuranceCoverage == 0): re-runs the
        aggregation + a simple ACS join, compares FIAR_median/FIAR_mean to the full
        sample. Descriptive only (the subsample is non-representative by construction).
  ROB3  compute_min_policies_robustness()
        Stricter minimum-policies threshold (25 per tract, CBO 2017 analog) vs the
        main threshold (config MIN_POLICIES_PER_TRACT); isolates threshold sensitivity
        (no cross-year or crosswalk rescue).
  ROB4  run_vintage_crosswalk_check()
        Validates 07_ACSNFIPMatch.py's "vintage" unmatched-tract classification
        against the Census Bureau's 2020<->2010 tract relationship file (ground
        truth): confirms each vintage code is a genuinely retired 2010 code, flags
        any that are actually still-valid 2020 tracts, and reports the successor-tract
        fan-out. Optional (skipped if the crosswalk file is absent).
  ROB5  run_concentration_robustness()
        Policy-weighted P90/P50 & P95/P50 concentration ratios in the FULL national
        cross-section (all retained tracts each year, NOT the balanced panel), with
        bootstrap CIs per year plus an unpaired cross-year change test. Composition-
        unrestricted complement to 09's balanced-panel dispersion (Step 3), and a
        full-year extension of 09's Step 4 upper-tail concentration (Step 4 reports
        the headline year only). Migrated from 09_SQ1_national.py.

NOTE ON FL/AZ
-------------
SQ1 is national. The only place a state appears here is ROB1's state-level arm,
which uses FL and AZ purely as ILLUSTRATIVE states to show the income-vintage
(1-yr vs 5-yr) sensitivity — it is a robustness of the income denominator, not an
FL/AZ analysis (that is SQ3, 11_SQ3_statecomparison.py). Set ROBUSTNESS_STATES = [] to
drop the state arm entirely and keep ROB1 national-only.

CROSS-FILE REUSE
----------------
aggregate_year (the NFIP in-force tract aggregation, Steps A+B) is imported from
07_ACSNFIPMatch.py, and policy_weighted_quantiles from 09_SQ1_national.py, via
importlib (their module names start with a digit, so a plain import is not
possible). This keeps a single definition of each rather than duplicating them.
Run order: 07 → 09 → 09b.
"""

# =============================================================
# IMPORTS
# =============================================================
import sys
import os
import importlib.util

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import (
    YEARS,
    PROCESSED_DATA_DIR,
    RAW_DATA_DIR,
    MIN_POLICIES_PER_TRACT,
)

import numpy as np
import pandas as pd
import duckdb

# --- reuse shared functions from the numbered sibling scripts (importlib, since
#     "07_ACSNFIPMatch" / "09_SQ1_national" are not valid import identifiers) ---
_SRC_DIR = os.path.dirname(os.path.abspath(__file__))


def _load_sibling(filename: str, alias: str):
    """Import a numbered sibling module by file path and return the module."""
    spec = importlib.util.spec_from_file_location(alias, os.path.join(_SRC_DIR, filename))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_MATCH = _load_sibling("07_ACSNFIPMatch.py", "_acsnfip_match")
_SQ1   = _load_sibling("09_SQ1_national.py", "_sq1_national")
aggregate_year            = _MATCH.aggregate_year
policy_weighted_quantiles = _SQ1.policy_weighted_quantiles

# =============================================================
# CONSTANTS
# =============================================================
# Literature benchmarks (same values/sources as 09_SQ1_national.py) — reported in
# the robustness tables for reference, not recomputed.
CBO_BENCHMARK:  float = 0.008   # CBO (2017), p. 21
CHOI_BENCHMARK: float = 0.010   # Choi et al. (2024); aggregation unclear

# Bootstrap seed for ROB5. Same value as 09_SQ1_national.py::RANDOM_SEED so the
# concentration CIs are reproducible and directly comparable across the two files.
RANDOM_SEED: int = 42

# Stricter minimum-policies threshold for ROB3 (CBO 2017 analog).
ROBUSTNESS3_MIN_POLICIES: int = 25

# States shown in ROB1's state-level arm — ILLUSTRATIVE income-vintage sensitivity,
# not an FL/AZ analysis (see module docstring). Set to [] for national-only ROB1.
ROBUSTNESS_STATES: list[str] = ["FL", "AZ"]

# Filenames (relative to PROCESSED_DATA_DIR)
NFIP_ANALYSIS_FILENAME = "nfip_sfh_analysis.parquet"
ACS_ANALYSIS_FILENAME_TMPL = "acs_analysis_{year}.parquet"
FIAR_TRACT_FILENAME_TMPL = "fiar_tract_{year}.parquet"
FIAR_ROBUSTNESS_FILENAME = "fiar_robustness_oneyear.csv"
FIAR_BUILDING_ONLY_FILENAME = "fiar_robustness_building_only.csv"
FIAR_ROBUSTNESS_MINPOL_FILENAME = "fiar_robustness_min_policies.csv"
FIAR_ROBUSTNESS_VINTAGE_FILENAME = "fiar_robustness_vintage_crosswalk.csv"   # ROB4
FIAR_CONCENTRATION_FULL_FILENAME = "fiar_concentration_full_sample.csv"      # ROB5

# ROB4 — vintage-tract crosswalk ground-truth check inputs.
UNMATCHED_TRACTS_FILENAME = "fiar_unmatched_tracts.csv"          # from 07_ACSNFIPMatch.py
CROSSWALK_FILENAME = "tab20_tract20_tract10_natl.txt"           # relative to RAW_DATA_DIR
CROSSWALK_SOURCE_URL = (                                        # optional manual download
    "https://www2.census.gov/geo/docs/maps-data/data/rel2020/tract/"
    "tab20_tract20_tract10_natl.txt"
)

# B19013_001E median household income (USD) — Census Bureau published values.
# Source: Census Data API (api.census.gov/data/{year}/acs/{dataset}), queried 2026-06-16.
# 5-year vintages: 2023 = ACS 2019–2023; 2024 = ACS 2020–2024.
# 1-year vintages: single-year estimates (≥ 65,000 population geographies only).
# Keys: "National", then 2-letter state abbreviations for all 50 states + DC.
# [~] to add a state to ROB1, add its entry here then add the abbr to ROBUSTNESS_STATES.
_ACS_MEDIAN_INCOME: dict[str, dict[int, dict[str, float]]] = {
    "National": {2023: {"acs5":  78_538, "acs1":  77_719}, 2024: {"acs5":  80_734, "acs1":  81_604}},
    "AK": {2023: {"acs5":  89_336, "acs1":  86_631}, 2024: {"acs5":  92_788, "acs1":  95_665}},
    "AL": {2023: {"acs5":  62_027, "acs1":  62_212}, 2024: {"acs5":  63_999, "acs1":  66_659}},
    "AR": {2023: {"acs5":  58_773, "acs1":  58_700}, 2024: {"acs5":  60_773, "acs1":  62_106}},
    "AZ": {2023: {"acs5":  76_872, "acs1":  77_315}, 2024: {"acs5":  79_964, "acs1":  81_486}},
    "CA": {2023: {"acs5":  96_334, "acs1":  95_521}, 2024: {"acs5":  99_122, "acs1": 100_149}},
    "CO": {2023: {"acs5":  92_470, "acs1":  92_911}, 2024: {"acs5":  95_470, "acs1":  97_113}},
    "CT": {2023: {"acs5":  93_760, "acs1":  91_665}, 2024: {"acs5":  95_781, "acs1":  96_049}},
    "DC": {2023: {"acs5": 106_287, "acs1": 108_210}, 2024: {"acs5": 109_870, "acs1": 109_707}},
    "DE": {2023: {"acs5":  82_855, "acs1":  81_361}, 2024: {"acs5":  84_954, "acs1":  87_534}},
    "FL": {2023: {"acs5":  71_711, "acs1":  73_311}, 2024: {"acs5":  74_568, "acs1":  77_735}},
    "GA": {2023: {"acs5":  74_664, "acs1":  74_632}, 2024: {"acs5":  77_353, "acs1":  79_991}},
    "HI": {2023: {"acs5":  98_317, "acs1":  95_322}, 2024: {"acs5": 100_389, "acs1": 100_745}},
    "IA": {2023: {"acs5":  73_147, "acs1":  71_433}, 2024: {"acs5":  75_059, "acs1":  75_501}},
    "ID": {2023: {"acs5":  74_636, "acs1":  74_942}, 2024: {"acs5":  77_800, "acs1":  81_166}},
    "IL": {2023: {"acs5":  81_702, "acs1":  80_306}, 2024: {"acs5":  83_390, "acs1":  83_211}},
    "IN": {2023: {"acs5":  70_051, "acs1":  69_477}, 2024: {"acs5":  71_957, "acs1":  71_959}},
    "KS": {2023: {"acs5":  72_639, "acs1":  70_333}, 2024: {"acs5":  74_275, "acs1":  75_514}},
    "KY": {2023: {"acs5":  62_417, "acs1":  61_118}, 2024: {"acs5":  63_726, "acs1":  64_526}},
    "LA": {2023: {"acs5":  60_023, "acs1":  58_229}, 2024: {"acs5":  60_756, "acs1":  60_986}},
    "MA": {2023: {"acs5": 101_341, "acs1":  99_858}, 2024: {"acs5": 103_960, "acs1": 104_828}},
    "MD": {2023: {"acs5": 101_652, "acs1":  98_678}, 2024: {"acs5": 103_678, "acs1": 102_905}},
    "ME": {2023: {"acs5":  71_773, "acs1":  73_733}, 2024: {"acs5":  74_733, "acs1":  76_442}},
    "MI": {2023: {"acs5":  71_149, "acs1":  69_183}, 2024: {"acs5":  72_875, "acs1":  72_389}},
    "MN": {2023: {"acs5":  87_556, "acs1":  85_086}, 2024: {"acs5":  89_062, "acs1":  87_117}},
    "MO": {2023: {"acs5":  68_920, "acs1":  68_545}, 2024: {"acs5":  70_702, "acs1":  71_589}},
    "MS": {2023: {"acs5":  54_915, "acs1":  54_203}, 2024: {"acs5":  56_447, "acs1":  59_127}},
    "MT": {2023: {"acs5":  69_922, "acs1":  70_804}, 2024: {"acs5":  72_509, "acs1":  75_340}},
    "NC": {2023: {"acs5":  69_904, "acs1":  70_804}, 2024: {"acs5":  72_388, "acs1":  73_958}},
    "ND": {2023: {"acs5":  75_949, "acs1":  76_525}, 2024: {"acs5":  76_657, "acs1":  77_871}},
    "NE": {2023: {"acs5":  74_985, "acs1":  74_590}, 2024: {"acs5":  76_475, "acs1":  76_376}},
    "NH": {2023: {"acs5":  95_628, "acs1":  96_838}, 2024: {"acs5":  99_031, "acs1":  99_782}},
    "NJ": {2023: {"acs5": 101_050, "acs1":  99_781}, 2024: {"acs5": 103_556, "acs1": 104_294}},
    "NM": {2023: {"acs5":  62_125, "acs1":  62_268}, 2024: {"acs5":  64_059, "acs1":  67_816}},
    "NV": {2023: {"acs5":  75_561, "acs1":  76_364}, 2024: {"acs5":  78_260, "acs1":  81_134}},
    "NY": {2023: {"acs5":  84_578, "acs1":  82_095}, 2024: {"acs5":  85_974, "acs1":  85_820}},
    "OH": {2023: {"acs5":  69_680, "acs1":  67_769}, 2024: {"acs5":  71_389, "acs1":  72_212}},
    "OK": {2023: {"acs5":  63_603, "acs1":  62_138}, 2024: {"acs5":  65_039, "acs1":  66_148}},
    "OR": {2023: {"acs5":  80_426, "acs1":  80_160}, 2024: {"acs5":  83_011, "acs1":  85_220}},
    "PA": {2023: {"acs5":  76_081, "acs1":  73_824}, 2024: {"acs5":  77_971, "acs1":  77_545}},
    "RI": {2023: {"acs5":  86_372, "acs1":  84_972}, 2024: {"acs5":  87_796, "acs1":  83_504}},
    "SC": {2023: {"acs5":  66_818, "acs1":  67_804}, 2024: {"acs5":  69_324, "acs1":  72_350}},
    "SD": {2023: {"acs5":  72_421, "acs1":  71_810}, 2024: {"acs5":  75_081, "acs1":  76_881}},
    "TN": {2023: {"acs5":  67_097, "acs1":  67_631}, 2024: {"acs5":  69_595, "acs1":  71_997}},
    "TX": {2023: {"acs5":  76_292, "acs1":  75_780}, 2024: {"acs5":  78_476, "acs1":  79_721}},
    "UT": {2023: {"acs5":  91_750, "acs1":  93_421}, 2024: {"acs5":  95_166, "acs1":  96_658}},
    "VA": {2023: {"acs5":  90_974, "acs1":  89_931}, 2024: {"acs5":  93_170, "acs1":  92_090}},
    "VT": {2023: {"acs5":  78_024, "acs1":  81_211}, 2024: {"acs5":  81_203, "acs1":  82_730}},
    "WA": {2023: {"acs5":  94_952, "acs1":  94_605}, 2024: {"acs5":  98_141, "acs1":  99_389}},
    "WI": {2023: {"acs5":  75_670, "acs1":  74_631}, 2024: {"acs5":  77_485, "acs1":  77_488}},
    "WV": {2023: {"acs5":  57_917, "acs1":  55_948}, 2024: {"acs5":  59_608, "acs1":  60_798}},
    "WY": {2023: {"acs5":  74_815, "acs1":  72_415}, 2024: {"acs5":  76_176, "acs1":  75_532}},
}


# =============================================================
# ROBUSTNESS 1 — 1-year ACS income denominator
# =============================================================

def run_robustness_oneyear(
    df_fiar_by_year: dict[int, pd.DataFrame],
) -> pd.DataFrame:
    """
    Robustness 1: compare FIAR computed with 5-year vs. 1-year ACS income denominator
    at national and state level (states controlled by ROBUSTNESS_STATES).

    National/state-level computations only — ACS 1-year has no tract-level data.

    Parameters
    ----------
    df_fiar_by_year : dict[int, pd.DataFrame]
        Mapping year → tract-level FIAR DataFrame (fiar_tract_{year}.parquet).

    Returns
    -------
    pd.DataFrame
        Comparison table for fiar_robustness_oneyear.csv.
    """
    print("\n--- ROBUSTNESS 1: 1-YEAR ACS INCOME ---")
    print("  Note: all metrics in this section are national/state-level only.")
    print("  ACS 1-year does not provide tract-level data.")

    rows = []
    geographies: list[tuple[str, str]] = [("National", "national")]
    for state_abbr in ROBUSTNESS_STATES:
        geographies.append((state_abbr, "state"))

    for year in YEARS:
        df = df_fiar_by_year[year]

        # National aggregate premium from retained tracts
        # mean: exact weighted sum; median: approx. (policy-weighted median of tract medians)
        total_policies   = float(df["n_policies"].to_numpy(dtype=float).sum())
        nat_mean_premium = float(
            np.dot(df["mean_premium"].to_numpy(dtype=float),
                   df["n_policies"].to_numpy(dtype=float)) / total_policies
        )
        nat_median_premium_approx = float(
            policy_weighted_quantiles(
                df["median_premium"].to_numpy(dtype=float),
                df["n_policies"].to_numpy(dtype=float),
                [50],
            )[0]
        )

        # Policy-weighted P50 FIAR from 09's Step 2 (tract distribution)
        pwm_p50 = float(
            policy_weighted_quantiles(
                df["FIAR_median"].to_numpy(dtype=float),
                df["n_policies"].to_numpy(dtype=float),
                [50],
            )[0]
        )

        for geo_label, geo_type in geographies:
            # State-level: restrict premium stats to tracts in that state
            if geo_type == "state":
                df_state     = df[df["propertyState"] == geo_label]
                if len(df_state) == 0:
                    continue
                st_total     = float(df_state["n_policies"].to_numpy(dtype=float).sum())
                mean_premium = float(
                    np.dot(df_state["mean_premium"].to_numpy(dtype=float),
                           df_state["n_policies"].to_numpy(dtype=float)) / st_total
                )
                median_prem  = float(
                    policy_weighted_quantiles(
                        df_state["median_premium"].to_numpy(dtype=float),
                        df_state["n_policies"].to_numpy(dtype=float),
                        [50],
                    )[0]
                )
                pwm_p50_geo = float(
                    policy_weighted_quantiles(
                        df_state["FIAR_median"].to_numpy(dtype=float),
                        df_state["n_policies"].to_numpy(dtype=float),
                        [50],
                    )[0]
                )
            else:
                mean_premium = nat_mean_premium
                median_prem  = nat_median_premium_approx
                pwm_p50_geo  = pwm_p50

            income_5y = _ACS_MEDIAN_INCOME[geo_label][year]["acs5"]
            income_1y = _ACS_MEDIAN_INCOME[geo_label][year]["acs1"]
            fiar_5y   = mean_premium / income_5y
            fiar_1y   = mean_premium / income_1y

            print(f"\n  {geo_label} {year}:")
            print(f"    Mean premium:       ${mean_premium:>10,.2f}")
            print(f"    ACS 5-yr income:    ${income_5y:>10,.0f}")
            print(f"    ACS 1-yr income:    ${income_1y:>10,.0f}")
            print(f"    FIAR (5-yr):        {fiar_5y:.4f} ({100*fiar_5y:.2f}%)")
            print(f"    FIAR (1-yr):        {fiar_1y:.4f} ({100*fiar_1y:.2f}%)")
            print(f"    Tract-distr P50:    {pwm_p50_geo:.4f} ({100*pwm_p50_geo:.2f}%)"
                  if np.isfinite(pwm_p50_geo) else "    Tract-distr P50:    N/A")

            rows.append({
                "year":                           year,
                "geography":                      geo_label,
                "mean_premium":                   round(mean_premium, 2),
                "median_premium_approx":          round(median_prem, 2),
                "income_acs5":                    round(income_5y, 0),
                "income_acs1":                    round(income_1y, 0),
                "FIAR_national_5y":               round(fiar_5y, 6),
                "FIAR_national_1y":               round(fiar_1y, 6),
                "FIAR_pwm_p50":                   round(pwm_p50_geo, 6),
                "CBO_benchmark":                  CBO_BENCHMARK,
                "Choi_benchmark":                 CHOI_BENCHMARK,
            })

    return pd.DataFrame(rows)


# =============================================================
# ROBUSTNESS 2 — building-only premium
# =============================================================

def compute_building_only_robustness(
    con: duckdb.DuckDBPyConnection,
    nfip_path: str,
    proc_dir: str,
    years: list[int],
    df_fiar_by_year: dict[int, pd.DataFrame],
    min_policies: int,
) -> pd.DataFrame:
    """
    Robustness 2: building-only premium check.

    policyCost in the main analysis includes any contents premium where contents
    coverage was purchased (totalContentsInsuranceCoverage > 0). The redacted
    NFIP data carry no building/contents premium split, so the building-only
    subsample (totalContentsInsuranceCoverage == 0) is the only available check
    on how much the contents component inflates the measured burden. This step
    re-runs Steps A–D on that subsample (no cross-year rescue; same ACS join and
    minimum-policies threshold), then reports the CBO/Choi-analog equally-weighted
    medians and policy-weighted P50/P90/P95 alongside the full-sample equivalents.

    No hypothesis test is conducted: the building-only subsample (18% of total) is by construction
    a non-representative slice of NFIP policies (households without contents coverage
    tend to carry lower coverage amounts and may differ systematically in risk and
    income), so any departure from the full-sample values reflects both the contents
    premium effect AND selection. The comparison is therefore purely descriptive.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Active DuckDB connection.
    nfip_path : str
        Absolute path to nfip_sfh_analysis.parquet.
    proc_dir : str
        Absolute path to the processed-data directory.
    years : list[int]
        Analysis years.
    df_fiar_by_year : dict[int, pd.DataFrame]
        Full-sample tract-level FIAR DataFrames — used to compute the comparison
        full-sample statistics without re-running the pipeline.
    min_policies : int
        Minimum in-force policies per tract (MIN_POLICIES_PER_TRACT). Applied
        to the building-only subsample per year without cross-year rescue.

    Returns
    -------
    pd.DataFrame
        One row per year: n_tracts and n_policies for building-only and full
        sample; CBO-analog, mean-analog, and PW-P50/P90/P95 for both.
        Persisted to fiar_robustness_building_only.csv.
    """
    print("\n--- ROBUSTNESS 2: BUILDING-ONLY PREMIUM ---")
    print("  Subsample: totalContentsInsuranceCoverage == 0.")
    print("  No cross-year rescue; same min-policies threshold and ACS join as Steps A–D.")
    print("  Comparison is DESCRIPTIVE only — see docstring for the selection caveat.")

    rows = []
    for year in years:
        # Step A/B: building-only aggregate
        df_bo = aggregate_year(con, nfip_path, year, building_only=True)
        df_bo["fips11"] = df_bo["fips11"].astype(str).str.split(".").str[0].str.zfill(11)

        # Step C (no cross-year rescue for this robustness check)
        n_before_c = len(df_bo)
        df_bo = df_bo[df_bo["n_policies"] >= min_policies].copy()
        print(f"  [{year}] min-policies filter: {n_before_c:,} → {len(df_bo):,} tracts")

        # Step D: ACS join
        acs_path     = os.path.join(proc_dir, ACS_ANALYSIS_FILENAME_TMPL.format(year=year))
        df_acs = pd.read_parquet(acs_path, columns=["fips11", "median_hh_income"])
        df_acs["fips11"]    = df_acs["fips11"].astype(str).str.split(".").str[0].str.zfill(11)
        acs_fips = set(df_acs["fips11"])
        n_before_d = len(df_bo)
        df_bo = df_bo[df_bo["fips11"].isin(acs_fips)].merge(df_acs, on="fips11", how="inner")
        print(f"  [{year}] ACS join: {n_before_d:,} → {len(df_bo):,} tracts")

        df_bo["FIAR_median"] = df_bo["median_premium"] / df_bo["median_hh_income"]
        df_bo["FIAR_mean"]   = df_bo["mean_premium"]   / df_bo["median_hh_income"]

        fiar_bo = df_bo["FIAR_median"].to_numpy(dtype=float)
        mean_bo = df_bo["FIAR_mean"].to_numpy(dtype=float)
        wts_bo  = df_bo["n_policies"].to_numpy(dtype=float)

        cbo_ew_bo   = float(np.nanmedian(fiar_bo))
        choi_ew_bo  = float(np.nanmedian(mean_bo))
        p50_bo, p90_bo, p95_bo = policy_weighted_quantiles(fiar_bo, wts_bo, [50, 90, 95])

        # Full-sample comparison values
        df_full      = df_fiar_by_year[year]
        fiar_full    = df_full["FIAR_median"].to_numpy(dtype=float)
        mean_full    = df_full["FIAR_mean"].to_numpy(dtype=float)
        wts_full     = df_full["n_policies"].to_numpy(dtype=float)
        cbo_ew_full  = float(np.nanmedian(fiar_full))
        choi_ew_full = float(np.nanmedian(mean_full))
        p50_full, p90_full, p95_full = policy_weighted_quantiles(fiar_full, wts_full, [50, 90, 95])

        print(f"\n  [{year}] Building-only vs full sample:")
        print(f"    n_tracts:         BO = {len(df_bo):>6,}     full = {len(df_full):>6,}")
        print(f"    n_policies:       BO = {int(wts_bo.sum()):>9,}  full = {int(wts_full.sum()):>9,}")
        print(f"    CBO-analog (ew median):  BO={cbo_ew_bo:.4f}  full={cbo_ew_full:.4f}  "
              f"benchmark={CBO_BENCHMARK:.4f}")
        print(f"    Choi-analog (ew median): BO={choi_ew_bo:.4f}  full={choi_ew_full:.4f}  "
              f"benchmark={CHOI_BENCHMARK:.4f}")
        print(f"    PW-P50:      BO={p50_bo:.4f}  full={p50_full:.4f}")
        p90p50_bo   = p90_bo / p50_bo   if p50_bo   else float("nan")
        p95p50_bo   = p95_bo / p50_bo   if p50_bo   else float("nan")
        p90p50_full = p90_full / p50_full if p50_full else float("nan")
        p95p50_full = p95_full / p50_full if p50_full else float("nan")
        print(f"    PW-P90/P50:  BO={p90p50_bo:.3f}  full={p90p50_full:.3f}")
        print(f"    PW-P95/P50:  BO={p95p50_bo:.3f}  full={p95p50_full:.3f}")

        rows.append({
            "year":                      year,
            "n_tracts_building_only":    len(df_bo),
            "n_policies_building_only":  int(wts_bo.sum()),
            "n_tracts_full":             len(df_full),
            "n_policies_full":           int(wts_full.sum()),
            "CBO_ew_median_bo":          round(cbo_ew_bo,    6),
            "CBO_ew_median_full":        round(cbo_ew_full,  6),
            "Choi_ew_median_bo":         round(choi_ew_bo,   6),
            "Choi_ew_median_full":       round(choi_ew_full, 6),
            "pwm_P50_bo":                round(p50_bo,   6),
            "pwm_P50_full":              round(p50_full, 6),
            "pwm_P90_P50_bo":            round(p90p50_bo,   4),
            "pwm_P90_P50_full":          round(p90p50_full, 4),
            "pwm_P95_P50_bo":            round(p95p50_bo,   4),
            "pwm_P95_P50_full":          round(p95p50_full, 4),
            "CBO_benchmark":             CBO_BENCHMARK,
            "Choi_benchmark":            CHOI_BENCHMARK,
        })

    return pd.DataFrame(rows)


# =============================================================
# ROBUSTNESS 3 — stricter minimum-policies threshold (CBO analog)
# =============================================================

def compute_min_policies_robustness(
    df_tracts_by_year: dict[int, pd.DataFrame],
    proc_dir: str,
    years: list[int],
    df_fiar_by_year: dict[int, pd.DataFrame],
    min_policies_rob: int,
    main_min_policies: int,
) -> pd.DataFrame:
    """
    Robustness 3: re-run Steps C–D with a stricter minimum-policies threshold.

    CBO (2017) required at least 25 policies per tract; the main analysis uses
    10 (MIN_POLICIES_PER_TRACT from config). This check tests whether the FIAR
    distribution is sensitive to that design choice.

    Applied per year independently with no cross-year rescue and no crosswalk
    rescue, so the threshold effect is isolated: adding those features on top
    would conflate threshold sensitivity with rescue sensitivity.

    Parameters
    ----------
    df_tracts_by_year : dict[int, pd.DataFrame]
        Steps A+B output (all years), FIPS-normalised.
    proc_dir : str
        Absolute path to the processed-data directory.
    years : list[int]
        Analysis years.
    df_fiar_by_year : dict[int, pd.DataFrame]
        Full-sample tract-level FIAR DataFrames — used to compute comparison
        statistics without re-running the main pipeline.
    min_policies_rob : int
        Stricter threshold to apply (e.g. 25 for the CBO analog).
    main_min_policies : int
        The threshold used in the main analysis (for the comparison label).

    Returns
    -------
    pd.DataFrame
        One row per year: n_tracts/n_policies for Rob3 and main sample;
        CBO/Choi-analog equally-weighted medians and PW-P50/P90/P95 for both.
        Persisted to fiar_robustness_min_policies.csv.
    """
    print(f"\n--- ROBUSTNESS 3: STRICTER MIN-POLICIES THRESHOLD "
          f"({min_policies_rob} per tract, CBO analog) ---")
    print(f"  Per-year threshold applied independently; no cross-year rescue.")
    print(f"  ACS join as in Step D; no crosswalk rescue (isolates threshold sensitivity).")

    rows = []
    for year in years:
        df_y = df_tracts_by_year[year].copy()
        df_y["fips11"] = df_y["fips11"].astype(str).str.split(".").str[0].str.zfill(11)

        n_before = len(df_y)
        df_y = df_y[df_y["n_policies"] >= min_policies_rob].copy()
        print(f"  [{year}] min-policies filter ({min_policies_rob}): {n_before:,} → {len(df_y):,} tracts")

        # ACS join (inline, no verbose diagnose output)
        acs_path = os.path.join(proc_dir, ACS_ANALYSIS_FILENAME_TMPL.format(year=year))
        df_acs_r = pd.read_parquet(acs_path, columns=["fips11", "median_hh_income"])
        df_acs_r["fips11"] = df_acs_r["fips11"].astype(str).str.split(".").str[0].str.zfill(11)
        n_before_d = len(df_y)
        df_y = (
            df_y[df_y["fips11"].isin(set(df_acs_r["fips11"]))]
            .merge(df_acs_r, on="fips11", how="inner")
        )
        print(f"  [{year}] ACS join: {n_before_d:,} → {len(df_y):,} tracts")

        df_y["FIAR_median"] = df_y["median_premium"] / df_y["median_hh_income"]
        df_y["FIAR_mean"]   = df_y["mean_premium"]   / df_y["median_hh_income"]

        fiar_r = df_y["FIAR_median"].to_numpy(dtype=float)
        mean_r = df_y["FIAR_mean"].to_numpy(dtype=float)
        wts_r  = df_y["n_policies"].to_numpy(dtype=float)

        cbo_ew_r  = float(np.nanmedian(fiar_r))
        choi_ew_r = float(np.nanmedian(mean_r))
        p50_r, p90_r, p95_r = policy_weighted_quantiles(fiar_r, wts_r, [50, 90, 95])

        df_full      = df_fiar_by_year[year]
        fiar_full    = df_full["FIAR_median"].to_numpy(dtype=float)
        mean_full    = df_full["FIAR_mean"].to_numpy(dtype=float)
        wts_full     = df_full["n_policies"].to_numpy(dtype=float)
        cbo_ew_full  = float(np.nanmedian(fiar_full))
        choi_ew_full = float(np.nanmedian(mean_full))
        p50_full, p90_full, p95_full = policy_weighted_quantiles(fiar_full, wts_full, [50, 90, 95])

        p90p50_r    = p90_r    / p50_r    if p50_r    else float("nan")
        p95p50_r    = p95_r    / p50_r    if p50_r    else float("nan")
        p90p50_full = p90_full / p50_full if p50_full else float("nan")
        p95p50_full = p95_full / p50_full if p50_full else float("nan")

        print(f"\n  [{year}] Min-{min_policies_rob} vs full sample (min-{main_min_policies}):")
        print(f"    n_tracts:         Rob3 = {len(df_y):>6,}     full = {len(df_full):>6,}")
        print(f"    n_policies:       Rob3 = {int(wts_r.sum()):>9,}  full = {int(wts_full.sum()):>9,}")
        print(f"    CBO-analog (ew median):  Rob3={cbo_ew_r:.4f}  full={cbo_ew_full:.4f}  "
              f"benchmark={CBO_BENCHMARK:.4f}")
        print(f"    Choi-analog (ew median): Rob3={choi_ew_r:.4f}  full={choi_ew_full:.4f}  "
              f"benchmark={CHOI_BENCHMARK:.4f}")
        print(f"    PW-P50:      Rob3={p50_r:.4f}  full={p50_full:.4f}")
        print(f"    PW-P90/P50:  Rob3={p90p50_r:.3f}  full={p90p50_full:.3f}")
        print(f"    PW-P95/P50:  Rob3={p95p50_r:.3f}  full={p95p50_full:.3f}")

        rows.append({
            "year":                  year,
            "min_policies_rob":      min_policies_rob,
            "min_policies_main":     main_min_policies,
            "n_tracts_rob":          len(df_y),
            "n_policies_rob":        int(wts_r.sum()),
            "n_tracts_full":         len(df_full),
            "n_policies_full":       int(wts_full.sum()),
            "CBO_ew_median_rob":     round(cbo_ew_r,    6),
            "CBO_ew_median_full":    round(cbo_ew_full, 6),
            "Choi_ew_median_rob":    round(choi_ew_r,   6),
            "Choi_ew_median_full":   round(choi_ew_full,6),
            "pwm_P50_rob":           round(p50_r,   6),
            "pwm_P50_full":          round(p50_full,6),
            "pwm_P90_P50_rob":       round(p90p50_r,   4),
            "pwm_P90_P50_full":      round(p90p50_full,4),
            "pwm_P95_P50_rob":       round(p95p50_r,   4),
            "pwm_P95_P50_full":      round(p95p50_full,4),
            "CBO_benchmark":         CBO_BENCHMARK,
            "Choi_benchmark":        CHOI_BENCHMARK,
        })

    return pd.DataFrame(rows)


# =============================================================
# ROB4 — vintage-tract crosswalk ground-truth check
# =============================================================

def run_vintage_crosswalk_check(proc_dir: str, raw_dir: str) -> pd.DataFrame:
    """
    ROB4: validate 07_ACSNFIPMatch.py's "vintage" unmatched-tract classification
    against the Census Bureau's own 2020->2010 tract relationship file (ground
    truth), rather than trusting the FIPS-code inference alone. Migrated from the
    former standalone diag_vintage_crosswalk_check.py.

    07_ACSNFIPMatch.py::diagnose_unmatched_tracts() labels most ACS-match failures
    "vintage": the NFIP tract carries a 2010 Census tract code that the ACS
    2020-boundary universe no longer recognises. That label is inferred from the
    FIPS code alone (valid 5-digit county prefix, invalid 11-digit tract suffix).
    This check tests it against the crosswalk -- for each "vintage" tract, which
    column(s) does its code appear in?
      - GEOID_TRACT_10 only  -> confirmed: a genuinely retired 2010 code (expected).
      - GEOID_TRACT_20 only  -> RED FLAG: actually a still-valid 2020 tract, which
                                contradicts the label. Checked every run; never found.
      - both columns         -> valid AND unchanged 2010<->2020: NOT a vintage
                                mismatch, even though the FIPS-only classifier (which
                                cannot see the crosswalk) called it one. Reported
                                individually, never folded into "confirmed".
      - neither column       -> unexplained.

    KNOWN OUTLIER (documented so it is never silently lost): tract 36103146105
    (Suffolk County, NY; 12 NFIP policies) is the "both columns" case in both years
    (verified 2026-06-19) -- identical 2010/2020 boundaries, so not a vintage
    mismatch; its absence from raw acs_B19013 is unidentified (12 policies,
    immaterial). True confirmation rate is 3,552/3,553 (2023), 3,549/3,550 (2024)
    = 99.97%, not a clean 100%.

    Verification-oriented (prints the per-year report); the crosswalk is an optional
    manual download, so if it or the unmatched-tract CSV is absent the check is
    SKIPPED with a notice (like 07's crosswalk rescue). Returns a per-year summary
    DataFrame (empty if skipped).
    """
    unmatched_path = os.path.join(proc_dir, UNMATCHED_TRACTS_FILENAME)
    crosswalk_path = os.path.join(raw_dir, CROSSWALK_FILENAME)
    if not os.path.exists(unmatched_path):
        print(f"  SKIPPED: {UNMATCHED_TRACTS_FILENAME} not found "
              f"(run 07_ACSNFIPMatch.py first) -- vintage crosswalk check skipped.")
        return pd.DataFrame()
    if not os.path.exists(crosswalk_path):
        print(f"  SKIPPED: {CROSSWALK_FILENAME} not found in raw dir -- optional Census "
              f"crosswalk (download from {CROSSWALK_SOURCE_URL}); vintage check skipped.")
        return pd.DataFrame()

    df_unmatched = pd.read_csv(unmatched_path, dtype={"fips11": str})
    df_unmatched["fips11"] = df_unmatched["fips11"].str.zfill(11)

    rel = pd.read_csv(crosswalk_path, sep="|", dtype=str)
    rel["GEOID_TRACT_10"] = rel["GEOID_TRACT_10"].str.zfill(11)
    rel["GEOID_TRACT_20"] = rel["GEOID_TRACT_20"].str.zfill(11)
    rel["AREALAND_PART"]  = rel["AREALAND_PART"].astype(float)
    print(f"  Relationship file: {len(rel):,} rows, "
          f"{rel['GEOID_TRACT_10'].nunique():,} distinct 2010 tracts, "
          f"{rel['GEOID_TRACT_20'].nunique():,} distinct 2020 tracts.")

    geoid_10_set = set(rel["GEOID_TRACT_10"])
    geoid_20_set = set(rel["GEOID_TRACT_20"])

    rows = []
    for year in sorted(df_unmatched["year"].unique()):
        vintage = df_unmatched[(df_unmatched["year"] == year) & (df_unmatched["category"] == "vintage")]
        vintage_fips = set(vintage["fips11"])
        if not vintage_fips:
            continue

        # Set precedence: '-' binds tighter than '&', so 'a & b - c' == 'a & (b - c)'.
        retired_only = vintage_fips & geoid_10_set - geoid_20_set  # confirmed vintage mismatch
        current_only = vintage_fips & geoid_20_set - geoid_10_set  # red flag -- should be empty
        unchanged    = vintage_fips & geoid_10_set & geoid_20_set  # valid + unchanged -- not vintage
        unexplained  = vintage_fips - geoid_10_set - geoid_20_set  # not found anywhere

        print(f"\n  {year} -- {len(vintage_fips):,} tracts classified 'vintage'")
        print(f"    Confirmed retired 2010 code (GEOID_TRACT_10 only): "
              f"{len(retired_only):,} / {len(vintage_fips):,} "
              f"({100 * len(retired_only) / len(vintage_fips):.2f}%)")

        for code in sorted(unchanged):
            r = vintage[vintage["fips11"] == code].iloc[0]
            print(f"    OUTLIER: {code} ({r['propertyState']}, {int(r['n_policies'])} policies) -- "
                  f"boundary unchanged 2010->2020, NOT a vintage mismatch despite the label; "
                  f"real cause unidentified. Excluded from the confirmed count.")
        if current_only:
            print(f"    WARNING: {len(current_only):,} codes found ONLY as a CURRENT 2020 GEOID -- "
                  f"contradicts the 'vintage' label. Sample: {sorted(current_only)[:10]}")
        if unexplained:
            print(f"    NOT found in the crosswalk at all (unexplained): {len(unexplained):,}  "
                  f"Sample: {sorted(unexplained)[:10]}")

        # Successor-tract fan-out for the confirmed retired codes (relevant if an
        # area-weighted ACS rescue is ever implemented).
        sub = rel[rel["GEOID_TRACT_10"].isin(retired_only)]
        n_targets = sub.groupby("GEOID_TRACT_10")["GEOID_TRACT_20"].nunique()
        multi = n_targets[n_targets > 1].index
        max_share_mean = float("nan")
        if len(multi):
            sub_multi = sub[sub["GEOID_TRACT_10"].isin(multi)].copy()
            sub_multi["share"] = sub_multi.groupby("GEOID_TRACT_10")["AREALAND_PART"].transform(
                lambda x: x / x.sum())
            max_share = sub_multi.groupby("GEOID_TRACT_10")["share"].max()
            max_share_mean = float(max_share.mean())
            print(f"    Of {len(retired_only):,} confirmed retired codes, {len(multi):,} split into "
                  f">1 successor tract; largest successor land-area share "
                  f"mean={max_share.mean():.3f} median={max_share.median():.3f}.")

        rows.append({
            "year":                         year,
            "n_vintage":                    len(vintage_fips),
            "n_confirmed_retired":          len(retired_only),
            "confirmation_rate_pct":        round(100 * len(retired_only) / len(vintage_fips), 2),
            "n_unchanged_outlier":          len(unchanged),
            "n_current_only_redflag":       len(current_only),
            "n_unexplained":                len(unexplained),
            "n_split_multi_successor":      int(len(multi)),
            "largest_successor_share_mean": round(max_share_mean, 3) if np.isfinite(max_share_mean) else np.nan,
        })

    return pd.DataFrame(rows)


# =============================================================
# ROB5 — full-sample upper-tail concentration ratios
# =============================================================

def run_concentration_robustness(
    df_fiar_by_year: dict[int, pd.DataFrame],
    years: list[int],
    n_boot: int = 5_000,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """
    ROB5: bootstrap CIs and a cross-year significance test for the policy-weighted
    P90/P50 and P95/P50 concentration ratios in the FULL national cross-section
    (all tracts retained in each year, NOT restricted to the balanced panel that
    09_SQ1_national.py's Step 3 dispersion check uses). Migrated verbatim from that
    file so the numeric results are unchanged.

    Complements the balanced-panel test with a FULL-SAMPLE view: the balanced panel
    controls for composition by pairing the same tracts across years; this check
    makes no such restriction, so it also captures tracts entering or leaving the
    sample (crosswalk rescues, threshold passers). The two answer different
    questions:
      - Balanced panel (09 Step 3): "among permanently insured tracts, did
        within-tract burden dispersion increase?" (paired, controls composition)
      - Full sample (this check):   "did the national distribution's upper-tail
        concentration increase?" (unpaired, includes all compositional shifts)

    Outputs two row kinds:
      kind="level"  — per year, bootstrap CI for the ratio itself. Extends 09's
                      Step 4 P90_P50_pw / P95_P50_pw entries (computed there only for
                      the single headline year) to ALL analysis years, so the reader
                      can see whether concentration was already high in the earlier
                      year or only emerged later.
      kind="delta"  — per consecutive year pair (y0->y1), an unpaired two-sample
                      bootstrap for the change in the ratio. Resamples each year's
                      full cross-section independently; the one-sided p-value tests
                      H0: delta <= 0 (no increase) vs H1: delta > 0 (concentration
                      increased). A two-sided p-value is also reported.

    Parameters
    ----------
    df_fiar_by_year : dict[int, pd.DataFrame]
        Mapping year -> tract-level FIAR DataFrame; must include FIAR_median and
        n_policies.
    years : list[int]
        Analysis years. Level rows produced for each year; delta rows for each
        consecutive pair.
    n_boot : int
        Bootstrap replicates. Default 5,000.
    seed : int
        np.random.default_rng seed (RANDOM_SEED), for reproducibility.

    Returns
    -------
    pd.DataFrame
        Rows for level (per year) and delta (per year pair):
        kind, year / year_pair, n_tracts, P90_P50, P95_P50, se, ci_lo, ci_hi,
        p_value_one_sided (NaN for level rows), p_value_two_sided (NaN for level).
        Persisted to fiar_concentration_full_sample.csv.
    """
    rng  = np.random.default_rng(seed)
    rows = []

    # ── per-year level bootstrap ──────────────────────────────────────────
    print(f"\n--- CONCENTRATION RATIOS (full cross-section, {n_boot:,} bootstraps) ---")
    year_data: dict[int, tuple[np.ndarray, np.ndarray]] = {}
    for year in years:
        df   = df_fiar_by_year[year]
        fiar = df["FIAR_median"].to_numpy(dtype=float)
        wts  = df["n_policies"].to_numpy(dtype=float)
        n    = len(df)
        year_data[year] = (fiar, wts)

        p50, p90, p95 = policy_weighted_quantiles(fiar, wts, [50, 90, 95])
        pt90, pt95 = p90 / p50, p95 / p50

        boot90 = np.empty(n_boot)
        boot95 = np.empty(n_boot)
        for b in range(n_boot):
            idx = rng.integers(0, n, size=n)
            b50, b90, b95 = policy_weighted_quantiles(fiar[idx], wts[idx], [50, 90, 95])
            boot90[b] = b90 / b50
            boot95[b] = b95 / b50

        lo90, hi90 = np.percentile(boot90, [2.5, 97.5])
        lo95, hi95 = np.percentile(boot95, [2.5, 97.5])

        rows.append({
            "kind":               "level",
            "year":               year,
            "year_pair":          float("nan"),
            "n_tracts":           n,
            "P90_P50":            round(pt90, 4),
            "se_P90_P50":         round(float(np.std(boot90)), 4),
            "ci_lo_P90_P50":      round(float(lo90), 4),
            "ci_hi_P90_P50":      round(float(hi90), 4),
            "P95_P50":            round(pt95, 4),
            "se_P95_P50":         round(float(np.std(boot95)), 4),
            "ci_lo_P95_P50":      round(float(lo95), 4),
            "ci_hi_P95_P50":      round(float(hi95), 4),
            "p_value_one_sided":  float("nan"),
            "p_value_two_sided":  float("nan"),
        })
        print(f"  [{year}] n={n:,}  "
              f"P90/P50={pt90:.4f} [{lo90:.4f},{hi90:.4f}]  "
              f"P95/P50={pt95:.4f} [{lo95:.4f},{hi95:.4f}]")

    # ── cross-year delta bootstrap (unpaired) ─────────────────────────────
    for y0, y1 in zip(years[:-1], years[1:]):
        fiar0, wts0 = year_data[y0]
        fiar1, wts1 = year_data[y1]
        n0, n1 = len(fiar0), len(fiar1)

        p50_0, p90_0, p95_0 = policy_weighted_quantiles(fiar0, wts0, [50, 90, 95])
        p50_1, p90_1, p95_1 = policy_weighted_quantiles(fiar1, wts1, [50, 90, 95])
        pt_d90 = (p90_1 / p50_1) - (p90_0 / p50_0)
        pt_d95 = (p95_1 / p50_1) - (p95_0 / p50_0)

        rng2 = np.random.default_rng(seed + 99)
        boot_d90 = np.empty(n_boot)
        boot_d95 = np.empty(n_boot)
        for b in range(n_boot):
            idx0 = rng2.integers(0, n0, size=n0)
            idx1 = rng2.integers(0, n1, size=n1)
            b50_0, b90_0, b95_0 = policy_weighted_quantiles(fiar0[idx0], wts0[idx0], [50, 90, 95])
            b50_1, b90_1, b95_1 = policy_weighted_quantiles(fiar1[idx1], wts1[idx1], [50, 90, 95])
            boot_d90[b] = (b90_1 / b50_1) - (b90_0 / b50_0)
            boot_d95[b] = (b95_1 / b50_1) - (b95_0 / b50_0)

        lo_d90, hi_d90 = np.percentile(boot_d90, [2.5, 97.5])
        lo_d95, hi_d95 = np.percentile(boot_d95, [2.5, 97.5])
        # one-sided H0: delta <= 0 (no increase in concentration)
        p1_d90 = float((boot_d90 <= 0).mean())
        p1_d95 = float((boot_d95 <= 0).mean())
        p2_d90 = float(min(2 * min((boot_d90 <= 0).mean(), (boot_d90 >= 0).mean()), 1.0))
        p2_d95 = float(min(2 * min((boot_d95 <= 0).mean(), (boot_d95 >= 0).mean()), 1.0))

        rows.append({
            "kind":               "delta",
            "year":               float("nan"),
            "year_pair":          f"{y0}-{y1}",
            "n_tracts":           f"{n0}/{n1}",
            "P90_P50":            round(float(pt_d90), 4),
            "se_P90_P50":         round(float(np.std(boot_d90)), 4),
            "ci_lo_P90_P50":      round(float(lo_d90), 4),
            "ci_hi_P90_P50":      round(float(hi_d90), 4),
            "P95_P50":            round(float(pt_d95), 4),
            "se_P95_P50":         round(float(np.std(boot_d95)), 4),
            "ci_lo_P95_P50":      round(float(lo_d95), 4),
            "ci_hi_P95_P50":      round(float(hi_d95), 4),
            "p_value_one_sided":  round(min(p1_d90, p1_d95), 4),
            "p_value_two_sided":  round(min(p2_d90, p2_d95), 4),
        })
        print(f"  [{y0}->{y1}] UNPAIRED full-sample delta:  "
              f"dP90/P50={pt_d90:+.4f} [{lo_d90:+.4f},{hi_d90:+.4f}] "
              f"p_one={p1_d90:.4f} p_two={p2_d90:.4f}  |  "
              f"dP95/P50={pt_d95:+.4f} [{lo_d95:+.4f},{hi_d95:+.4f}] "
              f"p_one={p1_d95:.4f} p_two={p2_d95:.4f}")

    return pd.DataFrame(rows)


# =============================================================
# MAIN
# =============================================================

def main() -> None:
    """SQ1 robustness battery: ROB1 (income vintage), ROB2 (building-only),
    ROB3 (min-policies), ROB4 (vintage-tract crosswalk ground-truth check). Reads
    the FIAR tract files from 09_SQ1_national.py and re-aggregates the NFIP analysis
    file for the subsample checks."""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    proc_dir = os.path.join(base_dir, PROCESSED_DATA_DIR)
    raw_dir  = os.path.join(base_dir, RAW_DATA_DIR)
    nfip_path = os.path.join(proc_dir, NFIP_ANALYSIS_FILENAME)

    print("Script started.")

    # Load the FIAR tract files (full sample) produced by 09_SQ1_national.py.
    df_fiar_by_year: dict[int, pd.DataFrame] = {}
    for year in YEARS:
        df_fiar_by_year[year] = pd.read_parquet(
            os.path.join(proc_dir, FIAR_TRACT_FILENAME_TMPL.format(year=year)))
    print(f"  Loaded FIAR tract files for years {list(YEARS)}.")

    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'")
    con.execute("SET threads=2")

    # Steps A+B (all years) — the raw tract aggregate ROB3 re-filters at a stricter
    # threshold (ROB2 re-aggregates a building-only subsample on its own).
    print("\nSteps A+B — in-force tract aggregation (for ROB3)...")
    df_tracts_by_year: dict[int, pd.DataFrame] = {}
    for year in YEARS:
        df_raw = aggregate_year(con, nfip_path, year)
        df_raw["fips11"] = df_raw["fips11"].astype(str).str.split(".").str[0].str.zfill(11)
        df_tracts_by_year[year] = df_raw

    # ROB1 — 1-year vs 5-year ACS income
    print(f"\n{'=' * 70}\nRobustness 1 — 1-year ACS income (national/state level)\n{'=' * 70}")
    df_rob1 = run_robustness_oneyear(df_fiar_by_year)
    df_rob1.to_csv(os.path.join(proc_dir, FIAR_ROBUSTNESS_FILENAME), index=False)
    print(f"\nSaved robustness table to {FIAR_ROBUSTNESS_FILENAME}")

    # ROB2 — building-only premium
    print(f"\n{'=' * 70}\nRobustness 2 — building-only premium (totalContentsInsuranceCoverage == 0)\n{'=' * 70}")
    df_rob2 = compute_building_only_robustness(
        con, nfip_path, proc_dir, list(YEARS), df_fiar_by_year, MIN_POLICIES_PER_TRACT)
    df_rob2.to_csv(os.path.join(proc_dir, FIAR_BUILDING_ONLY_FILENAME), index=False)
    print(f"\nSaved building-only robustness table to {FIAR_BUILDING_ONLY_FILENAME}")

    # ROB3 — stricter minimum-policies threshold
    print(f"\n{'=' * 70}\nRobustness 3 — min-policies threshold = {ROBUSTNESS3_MIN_POLICIES} (CBO analog)\n{'=' * 70}")
    df_rob3 = compute_min_policies_robustness(
        df_tracts_by_year, proc_dir, list(YEARS), df_fiar_by_year,
        min_policies_rob=ROBUSTNESS3_MIN_POLICIES, main_min_policies=MIN_POLICIES_PER_TRACT)
    df_rob3.to_csv(os.path.join(proc_dir, FIAR_ROBUSTNESS_MINPOL_FILENAME), index=False)
    print(f"\nSaved min-policies robustness table to {FIAR_ROBUSTNESS_MINPOL_FILENAME}")

    # ROB4 — vintage-tract crosswalk ground-truth check (Census 2020<->2010 relationship file)
    print(f"\n{'=' * 70}\nRobustness 4 — vintage-tract crosswalk ground-truth check\n{'=' * 70}")
    df_rob4 = run_vintage_crosswalk_check(proc_dir, raw_dir)
    if not df_rob4.empty:
        df_rob4.to_csv(os.path.join(proc_dir, FIAR_ROBUSTNESS_VINTAGE_FILENAME), index=False)
        print(f"\nSaved vintage-crosswalk check summary to {FIAR_ROBUSTNESS_VINTAGE_FILENAME}")

    # ROB5 — full-sample upper-tail concentration ratios (per year + cross-year unpaired)
    print(f"\n{'=' * 70}\nRobustness 5 — full-sample upper-tail concentration ratios\n{'=' * 70}")
    df_rob5 = run_concentration_robustness(df_fiar_by_year, list(YEARS))
    df_rob5.to_csv(os.path.join(proc_dir, FIAR_CONCENTRATION_FULL_FILENAME), index=False)
    print(f"\nSaved full-sample concentration ratios to {FIAR_CONCENTRATION_FULL_FILENAME}")

    con.close()
    print("\nScript finished.")


if __name__ == "__main__":
    main()
