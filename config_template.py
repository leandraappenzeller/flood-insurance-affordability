"""
config_template.py — configuration template
============================================
SETUP:
  1. Copy this file to the repo root as config.py
  2. Paste your Census API key into CENSUS_API_KEY
  3. Place FimaNfipPoliciesV2.parquet under data/raw/
  4. config.py is gitignored and is never committed

Every name a stage module imports from config is defined here with the
project's canonical value. Thirty-four modules import from config; the names
they use are: CENSUS_API_KEY, EXCLUDE_CANCELLED_AT_SNAPSHOT, IN_FORCE_MODE,
IN_FORCE_SNAPSHOT_MONTH_DAY, MIN_POLICIES_PER_TRACT, NFIP_PATH, OCCUPANCY_TYPE,
OUTPUT_FIGURES_DIR, PROCESSED_DATA_DIR, RAW_DATA_DIR, YEARS.
"""

import os

# =============================================================
# PATHS
# =============================================================
# Repo root = the directory this file lives in. Relative paths are resolved by
# the stage scripts against the repo root.
_BASE_DIR = os.path.dirname(os.path.abspath(__file__))

RAW_DATA_DIR       = "data/raw/"
PROCESSED_DATA_DIR = "data/processed/"
OUTPUT_FIGURES_DIR = "output/figures/"

# Raw OpenFEMA NFIP Redacted Policies v2 extract.
NFIP_PATH = os.path.join(_BASE_DIR, "data", "raw", "FimaNfipPoliciesV2.parquet")

# =============================================================
# CREDENTIALS
# =============================================================
CENSUS_API_KEY = "YOUR_CENSUS_API_KEY_HERE"

# =============================================================
# ANALYSIS YEARS AND UNIVERSE
# =============================================================
YEARS = [2023, 2024]

# occupancyType codes retained at stage 00. 1 = single-family residence
# (legacy, pre-RR2.0 coding) | 11 = single-family residential building
# excluding mobile homes (RR2.0 coding). Legacy mobile homes are excluded in
# stage 00 via numberOfFloorsInInsuredBuilding = 5 (FEMA's legacy proxy).
OCCUPANCY_TYPE = [1, 11]

# =============================================================
# IN-FORCE DEFINITION (counting unit)
# =============================================================
# What one NFIP record counts as. NFIP terms are annual (03 Filter 19:
# policyTermIndicator = 1), so the two modes count different things:
#
#   "snapshot"  policies in force on a SINGLE date. One record = one policy in
#               force. This is the analysis definition.
#   "window"    every policy term OVERLAPPING the calendar year; counts policy
#               TERMS, not policies (measured ratio window/snapshot 1.9993-2.0421,
#               03b_counting_unit_A_window_vs_snapshot.csv). RETAINED ONLY for
#               regression-testing against pre-correction results.
IN_FORCE_MODE: str = "snapshot"                    # "snapshot" | "window"

# Month-day of the snapshot, applied to each analysis year. 31 December is the
# year-end stock and the closest calendar match to the ACS 5-year reference
# period; see docs/preregistration_sq1.md, decision 2. Ignored in "window" mode.
IN_FORCE_SNAPSHOT_MONTH_DAY: str = "12-31"

# Exclude records already cancelled on the snapshot date. Cancelled records
# keep their scheduled termination date (163,310 of 163,313 cancelled 2023
# records; 03b_counting_unit_B_cancellation.csv). Snapshot mode only.
EXCLUDE_CANCELLED_AT_SNAPSHOT: bool = True

# Validate at import: a typo in a counting-unit setting must fail immediately.
_IN_FORCE_MODES = ("snapshot", "window")
if IN_FORCE_MODE not in _IN_FORCE_MODES:
    raise ValueError(
        f"config.IN_FORCE_MODE = {IN_FORCE_MODE!r} is not one of {_IN_FORCE_MODES}")
if not isinstance(EXCLUDE_CANCELLED_AT_SNAPSHOT, bool):
    raise TypeError(
        "config.EXCLUDE_CANCELLED_AT_SNAPSHOT must be a bool, got "
        f"{type(EXCLUDE_CANCELLED_AT_SNAPSHOT).__name__}")
try:
    import datetime as _dt
    _dt.datetime.strptime(f"2024-{IN_FORCE_SNAPSHOT_MONTH_DAY}", "%Y-%m-%d")
except (ValueError, TypeError) as _exc:
    raise ValueError(
        f"config.IN_FORCE_SNAPSHOT_MONTH_DAY = {IN_FORCE_SNAPSHOT_MONTH_DAY!r} "
        "is not a valid MM-DD month-day") from _exc

# =============================================================
# TRACT ELIGIBILITY
# =============================================================
# Floor on policies IN FORCE per tract per year. Governs the SQ1 universe and
# the SQ2 CDI/DII both-years rule; CER is exempt; SQ3 applies no floor in its
# primary designs.
MIN_POLICIES_PER_TRACT = 10

# =============================================================
# TIME PASSES AND UNIVERSES  (environment, not config)
# =============================================================
# Two OPTIONAL environment variables select an alternative run. Neither belongs
# in this file: a pass spans a dozen stages, each its own process, so the choice
# has to be set once for the sequence rather than edited into a config that a
# later run would silently inherit.
#
#   FIA_PAIR      primary | 2022_2023 | 2024_2025      (default: primary)
#   FIA_UNIVERSE  owner_sfh | mobile_home | rental_sfh (default: owner_sfh)
#
# With both UNSET everything behaves exactly as it did before they existed:
# core_io.run_root() == core_io.repo_root(), YEARS below governs, and every path
# is character-identical to the primary tree.
#
# When one is set, `data/processed`, `output/tables` and `output/logs` move under
#   <repo>/pairs/<pair>/...        or      <repo>/universes/<universe>/...
# while `data/raw`, `data/reference` and `output/figures` stay shared, and
# `YEARS` for a pass comes from core_io.PAIR_YEARS rather than from the value
# below. A universe may only be combined with the primary pair
# (docs/decisions_sq1.md, D-K item K6).
#
# Nine stages are defined for the primary run only and refuse to start under
# either variable — see core_io.PRIMARY_ONLY_STAGES and
# docs/decisions_sq4.md D-J.
#
#   Windows:  set FIA_PAIR=2022_2023   ...   set FIA_PAIR=
#   POSIX:    FIA_PAIR=2022_2023 python src/11_SQ3_equity.py
