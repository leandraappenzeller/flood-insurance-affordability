"""11b_SQ3_coverage_gaps.py - SQ3 addendum: tracts without a policy; state risk vs uptake

PURPOSE   Two descriptive questions, answered only from files the pipeline
          already builds. Nothing here enters an SQ3 verdict, and the logit
          makes no causal claim: it describes which tract characteristics go
          together with holding no policy.
            Q1  Which census tracts hold no NFIP policy, and what characterises
                them?
            Q2  Which states combine high flood risk with few policies?
            Q3  The 4.1 overview (Figures 1-3 of Section 4.1): where the
                policies are, how poor those tracts are, and how the tracts
                where policies are differ from all tracts
INPUTS    data/processed/acs_analysis_<year>.parquet  <- 06
          data/processed/acs_race_<year>.parquet  <- 04b
          data/processed/nfip_sfh_analysis.parquet  <- 03
          data/processed/nri_flood_index_state.parquet  <- 08
          data/processed/nri_flood_index_tract.parquet  <- 08
          data/raw/FimaNfipPoliciesV2.parquet  <- raw download
          data/raw/acs22_cousub22_tract22_st09.txt  <- raw download
          data/raw/geo/us_tracts/cb_<year>_us_tract_500k.shp  <- raw download
          data/raw/tab20_tract20_tract10_natl.txt  <- raw download
          data/raw/us-states.geojson  <- raw download
OUTPUTS   output/figures/sq3/sq3_income_brackets_all_policies_<year>.png
          output/figures/sq3/sq3_income_brackets_universe_<year>.png
          output/figures/sq3/sq3_map_poverty_all_policies_<year>.png
          output/figures/sq3/sq3_map_poverty_universe_<year>.png
          output/figures/sq3/sq3_map_presence_all_policies_<year>.png
          output/figures/sq3/sq3_map_presence_universe_<year>.png
          output/figures/sq3/sq3_profile_all_policies_<year>.png
          output/figures/sq3/sq3_profile_universe_<year>.png
          output/figures/sq3/sq3_state_risk_vs_uptake.png
          output/figures/sq3/sq3_zero_policy_profile.png
          output/figures/sq3/sq3_zero_policy_profile_common.png
          output/tables/sq3/primary/sq3_coverage_gaps_manifest.json
          output/tables/sq3/primary/sq3_overview_income_brackets.csv
          output/tables/sq3/primary/sq3_overview_profile.csv
          output/tables/sq3/primary/sq3_overview_summary.csv
          output/tables/sq3/primary/sq3_state_risk_vs_uptake.csv
          output/tables/sq3/primary/sq3_zero_policy_counts.csv
          output/tables/sq3/primary/sq3_zero_policy_logit.csv
          output/tables/sq3/primary/sq3_zero_policy_profile.csv
            sq3_zero_policy_profile_common.png: one common 0-to-bound y-axis for every percentage
            panel (CL-4.6). Tables and manifest under the run root, figures under the repository's
            output/figures/
RUN       python src/11b_SQ3_coverage_gaps.py [--allow-dirty]; after 03, 06,
            04b and 08. Refuses a dirty working tree unless --allow-dirty is
            given; the manifest records which.
CONTENTS  THE RESCUE-CODE SUCCESSORS        rescue_successors
          Q1 - THE TRACT FRAME AND TABLES   build_tract_frame
          Q2 - STATES                       state_table
          Q3 - THE 4.1 OVERVIEW             count_all_policies .. overview_profile_table
          FIGURES                           _common_axes
          (main last)
CONTRACT  Fits and diagnoses with 11_SQ3_equity's own code, loaded through
          core_io.load_sibling (county_key, safe_div, fit_model,
          coefficient_rows, diagnostics, FAMILY_LABEL), so the six diagnostics
          come out in 11's format. 11 loads THIS module for rescue_successors
          (the set 11's H4a/H6a exclude). The count, the universe and the
          rules follow.
REGISTER  CL-4.5; CL-4.6; CL-4.9; D-CU

THE POLICY COUNT. In-force single-family policies at the 31 December 2024
snapshot (config.IN_FORCE_SNAPSHOT_MONTH_DAY = "12-31", cancelled policies
excluded per config.EXCLUDE_CANCELLED_AT_SNAPSHOT), counted per tract code the
policy carries, from data/processed/nfip_sfh_analysis.parquet. The count comes
from sq2_core.aggregate_outcome_year_ct_harmonised (n_policies = COUNT(*)), which
asks 07_acs_nfip_match.in_force_predicate for the condition through
sq2_core.in_force_sql; no in-force condition is written here. The function also
renames Connecticut's legacy tract codes to the planning-region codes ACS 2024
uses; without that rename every Connecticut tract would look empty.

THE UNIVERSE (Q1). Every tract in data/processed/acs_analysis_2024.parquet with
owner_occupied > 0 (B25003_002E, owner-occupied housing units). That file is
06's analysis set: tracts whose median household income is suppressed are not
in it. The 633 FIAR-2024 tracts that 11_SQ3_equity's header notes as absent
from ACS 2024 are therefore not in this universe either. A tract is a
zero-policy tract when no in-force policy carries its code.

THE SAME COUNT AS H4a. Since CL-4.5, 11_SQ3_equity's H4a ("any observed
policy", sample owner_units) uses this count on this universe, and since CL-4.9
it excludes the same rescue successors (owner_units_excl). Its fitted n is
smaller only by the complete-case rule of its controls.

THE RESCUE-CODE CONFOUND. A 2020 tract whose policies are still recorded under a
retired 2010 code looks empty. The relationship file 07 reads,
data/raw/tab20_tract20_tract10_natl.txt (GEOID_TRACT_10, GEOID_TRACT_20;
GEOID_TRACT_20 renamed for Connecticut as 07 does), identifies them: a 2010 code
is RETIRED when it is not also a 2020 code, and every GEOID_TRACT_20 paired with
a retired code that carries at least one in-force policy is its successor. A
zero-policy tract that is such a successor is counted in its own row of
sq3_zero_policy_counts.csv (n and share) and excluded from the profile and the
logit. The number is printed at run time and recorded in the manifest.

FLOOD RISK. data/processed/nri_flood_index_tract.parquet, column FLOOD_EALT:
FEMA National Risk Index expected annual loss from coastal plus inland flooding
(CFLD_EALT + IFLD_EALT), USD per year, built by 08_NRI.py. It is the total loss
to buildings, population (as a monetary equivalent) and agriculture, not a
residential loss; per owner-occupied unit it is a scale measure of exposure,
not a household's expected loss. NRI tract codes go through the same
Connecticut rename before the join. Tracts without an NRI row keep a missing
EAL and drop out of the logit; their number is recorded.

DENSITY is omitted: the NRI tract file carries POPULATION but no area column.

THE LOGIT is descriptive. One GLM Binomial (logit), y = zero-policy tract,
cluster-robust on county, fitted and diagnosed with 11_SQ3_equity's own
fit_model and diagnostics, so the six diagnostics come out in its format.
FLOOD_EALT has an exact-zero mass (tracts with no modelled flood exposure), so
the risk regressor is log1p_eal_per_owner_unit = log(1 + EAL per owner-occupied
unit); zero-EAL tracts stay in, and n_eal_zero on the model row counts them.
The profile carries all five race/ethnicity shares from acs_race_2024
(white_nh_share, black_nh_share, hispanic_share, asian_nh_share, other_share);
the logit keeps black_nh_share and hispanic_share only. The five shares sum to
one, so adding every share would make the design collinear with the constant.

Q2. Per state: in-force policies (the Q1 count summed by the first two digits
of the tract code, including policies in tracts outside the ACS universe),
owner-occupied units (owner_occupied summed over acs_analysis_2024), and
FLOOD_EALT from data/processed/nri_flood_index_state.parquet. Uptake = policies
per 1,000 owner-occupied units; risk = FLOOD_EALT per owner-occupied unit, USD
per year. 08's state file carries no building value, so the second risk column
(EAL as a share of building value) is omitted. Ranks are 1 = highest.

Q3. THE 4.1 OVERVIEW (author rulings 2026-10-18). Eight figures, each in two
VERSIONS that differ only in which policies are counted and what they are set
against (OVERVIEW_VERSIONS):
  universe      the Q1 count (the analysis universe of Section 3.2.1) per
                owner-occupied housing unit (B25003_002E, the Q1 universe's own
                column);
  all_policies  every NFIP record of the raw extract in force at the
                31 December snapshot, with no other filter, per occupied housing
                unit (B25003_001E). A record counts as ALL_POLICIES_COUNT says.
                Its in-force condition is 07's, through the checked wrapper
                (_in_force_sql, this stage's one SQL site).
Both versions use the Q1 tract universe and the Q1 tract codes (padded,
Connecticut-renamed). Policies under a code outside the universe - a retired 2010
code, a tract outside the universe, no code at all - are not placed and are
counted in sq3_overview_summary.csv and the footnotes. Rescue successors with no
policy stay grey (ruling 4a/1b: no special colour).
  Figure 1  sq3_map_presence_<version>_<year>: policies per 1,000 units, fixed
            classes DENSITY_BREAKS; sq3_map_poverty_<version>_<year>: poverty
            share, fixed classes POVERTY_BREAKS (20 % = the Census "poverty
            area"). Contiguous US only (as every national map in 13); tracts
            without a policy grey, tracts outside the universe or without an
            estimate hatched white.
  Figure 2  sq3_income_brackets_<version>_<year>: the share of households in
            each B19001 bracket, averaged over tracts weighted by their
            policies (insured) or by their units (all).
  Figure 3  sq3_profile_<version>_<year>: weighted means of tract shares and the
            weighted median of flood EAL per unit, same two weights.
No interval is drawn: the tracts are the whole universe, not a sample.
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from typing import Any, NamedTuple

import matplotlib

matplotlib.use("Agg")
import matplotlib.patches as mpatches  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.collections import PolyCollection  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core_geo  # noqa: E402
import core_io  # noqa: E402
import core_stats  # noqa: E402
import labels as GL  # noqa: E402

SCRIPT = "11b_SQ3_coverage_gaps.py"
BASE_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR is
# set, in which case data/processed, output/tables and
# output/logs move under the pass tree (core_io.run_root).
RUN_ROOT: str = core_io.run_root()

# 11's model, sample and diagnostics code, so both stages fit the same way.
E11 = core_io.load_sibling("11_SQ3_equity.py", "_sq3_equity_for_coverage_gaps")
# 07, for its checked in-force wrapper (the Q3 all-policies count is this stage's
# one in-force SQL site), its relationship-file names and its CT rename inputs.
_MATCH = core_io.load_sibling("07_acs_nfip_match.py", "_acs_nfip_match_for_coverage_gaps")
_in_force_sql = _MATCH.in_force_sql_checked
# 13, for its tract-shapefile reader, projection, state outlines and B19001 bracket
# labels, so the overview maps draw as 13's maps do (13 reads no file on import).
E13 = core_io.load_sibling("13_figures.py", "_figures_for_coverage_gaps")

# The snapshot year and the inputs 11 reads, taken from 11 so the two stages
# cannot drift apart.
YEAR: int = E11.POLICY_YEAR
IN_NFIP = E11.IN_NFIP
IN_ACS = E11.IN_ACS
IN_RACE = E11.IN_RACE
IN_NRI_TRACT = E11.IN_NRI
IN_NRI_STATE = os.path.join("data", "processed", core_io.NRI_STATE_FILENAME)
RAW_DIR = os.path.join("data", "raw")

OUT_TABLES = os.path.join("output", "tables", "sq3", "primary")
OUT_FIGURES = os.path.join("output", "figures", "sq3")
OUT_LOG = os.path.join("output", "logs", "11b_SQ3_coverage_gaps.log")
OUT_COUNTS = "sq3_zero_policy_counts.csv"
OUT_PROFILE = "sq3_zero_policy_profile.csv"
OUT_LOGIT = "sq3_zero_policy_logit.csv"
OUT_STATE = "sq3_state_risk_vs_uptake.csv"
OUT_MANIFEST = "sq3_coverage_gaps_manifest.json"
FIG_PROFILE = "sq3_zero_policy_profile.png"
FIG_PROFILE_COMMON = "sq3_zero_policy_profile_common.png"
FIG_STATE = "sq3_state_risk_vs_uptake.png"

Z95: float = 1.959963984540054
LOW_POLICY_MAX: int = 9
LOG_AXIS_RATIO: float = 100.0      # an axis goes logarithmic above this max/min

#: (column, variable_label). The labels come from the glossary; the table keeps
#: the values as they are computed (shares as fractions), so the table label
#: carries no unit and the figure scales and labels via PROFILE_FIGURE.
_EAL_PER_UNIT: str = GL.label("eal_per_owner_unit", False)
PROFILE_VARS: tuple[tuple[str, str], ...] = (
    ("poverty_rate", GL.label("poverty", False)),
    ("median_hh_income", GL.label("income", False)),
    # the glossary's own race format, without its unit
    *((GL.RACE_COLUMN[k], GL.label(k).removesuffix(f" ({GL.UNIT[k]})"))
      for k in GL.RACE_KEYS),
    ("eal_per_owner_unit", _EAL_PER_UNIT),
    ("owner_share", GL.label("owner_occupancy", False)),
    ("occupied_units", GL.cap(GL.label("occupied_units"))),
)
#: column -> (multiplier, axis label) for the profile figure.
PROFILE_FIGURE: dict[str, tuple[float, str]] = {
    "poverty_rate": (100.0, GL.label("poverty")),
    "median_hh_income": (1.0, GL.label("income")),
    **{GL.RACE_COLUMN[k]: (100.0, GL.label(k)) for k in GL.RACE_KEYS},
    "eal_per_owner_unit": (1.0, GL.label("eal_per_owner_unit")),
    "owner_share": (100.0, GL.label("owner_occupancy")),
    "occupied_units": (1.0, GL.cap(GL.label("occupied_units"))),
}
#: The profile groups the figure draws, in drawing order.
PROFILE_DRAWN_GROUPS: tuple[str, ...] = ("zero", "positive")
LOGIT_X: tuple[str, ...] = ("poverty_rate", "log_income", "black_nh_share",
                            "hispanic_share", "log1p_eal_per_owner_unit",
                            "owner_share", "log_occupied_units")

COUNTS_COLUMNS: tuple[str, ...] = (
    "scope", "n_universe", "n_zero", "share_zero", "n_rescue_successor",
    "share_rescue_successor_of_zero", "n_zero_excl_successor",
    "share_zero_excl_successor")
PROFILE_COLUMNS: tuple[str, ...] = (
    "variable", "variable_label", "group", "n", "mean", "ci_low", "ci_high", "median")
STATE_COLUMNS: tuple[str, ...] = (
    "state_abbr", "state_fips", "policies", "owner_units", "uptake_per_1000_units",
    "flood_eal_usd", "risk_eal_per_owner_unit", "rank_uptake", "rank_risk",
    "high_risk_low_uptake")
LOGIT_COLUMNS: tuple[str, ...] = (
    "row_kind", "hypothesis", "outcome", "outcome_label", "model", "term",
    "coef", "se", "z", "p_two_sided", "odds_ratio", "ame", "n", "n_counties",
    "pseudo_r2_mcfadden", "n_eal_zero", "r2", "deviance", "dispersion",
    "resid_share_top1", "resid_share_top10", "resid_share_top100", "cooks_max",
    "cooks_n_above_4n", "form_test", "form_stat", "form_p", "vif_max",
    "calibration_max_rel_gap", "diag_failures")

# ---------------------------------------------------------------------------
# Q3 - THE 4.1 OVERVIEW
# ---------------------------------------------------------------------------
#: The raw OpenFEMA extract (the file 15_nfip_long_run_policy_count reads as
#: RAW_RELPATH); the all-policies version counts from it.
RAW_NFIP = os.path.join("data", "raw", "FimaNfipPoliciesV2.parquet")
US_TRACT_SHP = os.path.join("data", "raw", "geo", "us_tracts", "cb_2020_us_tract_500k.shp")
US_STATES_GEOJSON = os.path.join("data", "raw", "us-states.geojson")
OUT_OVERVIEW_SUMMARY = "sq3_overview_summary.csv"
OUT_OVERVIEW_BRACKETS = "sq3_overview_income_brackets.csv"
OUT_OVERVIEW_PROFILE = "sq3_overview_profile.csv"

#: How the all-policies version counts a raw record: "policyCount" (insured units,
#: the unit of FEMA's policies-in-force series and of stage 15, so a condominium
#: master policy counts once per unit it insures) or "rows" (once per record).
ALL_POLICIES_COUNT: str = "policyCount"
_COUNT_SQL: dict[str, str] = {"policyCount": "COALESCE(policyCount, 0)", "rows": "1"}

#: ACS five-year span: the release of YEAR covers YEAR - 4 .. YEAR.
ACS_SPAN_YEARS: int = 5
ACS_PERIOD: str = f"{YEAR - ACS_SPAN_YEARS + 1}–{YEAR}"


class OverviewVersion(NamedTuple):
    """One version of the overview: which policies, set against which units."""
    key: str              # file-name part
    policies: str         # tract-frame column: policies in force
    units: str            # tract-frame column: the units the policies are set against
    policies_text: str    # what is counted, for titles
    policies_short: str   # the same, short, for legends
    units_text: str       # the units, for titles and legends
    eal_key: str          # glossary key of the profile's EAL-per-unit row


OVERVIEW_VERSIONS: tuple[OverviewVersion, ...] = (
    OverviewVersion("universe", "n_policies", "owner_occupied",
                    "NFIP policies of the analysis universe (owner-occupied "
                    "single-family primary residences)",
                    "analysis-universe policies", "owner-occupied housing units",
                    "eal_per_owner_unit"),
    OverviewVersion("all_policies", "n_policies_all", "tenure_total",
                    "all NFIP policies in force", "all NFIP policies",
                    "occupied housing units", "eal_per_occupied_unit"),
)

#: Class bounds; a class includes its lower bound (np.digitize, right=False).
DENSITY_BREAKS: tuple[float, ...] = (1.0, 5.0, 20.0, 100.0)       # per 1,000 units
DENSITY_LABELS: tuple[str, ...] = ("< 1", "1–5", "5–20", "20–100", "≥ 100")
POVERTY_BREAKS: tuple[float, ...] = (0.10, 0.20, 0.30, 0.40)      # shares
POVERTY_LABELS: tuple[str, ...] = ("< 10 %", "10–20 %", "20–30 %", "30–40 %",
                                   "≥ 40 %")
# Sequential single-hue ramps (ColorBrewer Blues / Oranges, five steps).
DENSITY_COLORS: tuple[str, ...] = ("#deebf7", "#9ecae1", "#6baed6", "#3182bd", "#08519c")
POVERTY_COLORS: tuple[str, ...] = ("#feedde", "#fdbe85", "#fd8d3c", "#e6550d", "#a63603")
NO_POLICY_CLASS: int = -1
NO_ESTIMATE_CLASS: int = -2
NO_POLICY_COLOR: str = "#bdbdbd"
NO_DATA_COLOR: str = "#ffffff"
NO_DATA_HATCH: str = "////"
HATCH_COLOR: str = "#bdbdbd"
STATE_LINE_COLOR: str = "#4d4d4d"
# Okabe-Ito blue / orange (the project's 2023 / 2024 pair), CVD-safe.
INSURED_COLOR: str = "#0072B2"
ALL_COLOR: str = "#E69F00"
CONNECTOR_COLOR: str = "#bdbdbd"

#: The ACS columns of acs_analysis_<year> the overview reads beyond build_tract_frame's.
OVERVIEW_ACS_COLUMNS: tuple[str, ...] = (
    *E13.B19001_BINS, "hh_total", "owner_occ_sfh_detached", "owner_occ_sfh_attached",
    "owner_occ_structure_total", "with_mortgage", "owner_units_total")
#: (column, glossary key) of the profile's share rows, in drawing order.
OVERVIEW_SHARES: tuple[tuple[str, str], ...] = (
    ("poverty_rate", "poverty"),
    *((GL.RACE_COLUMN[k], k) for k in GL.RACE_KEYS),
    ("owner_share", "owner_occupancy"),
    ("sfh_share", "sfh_share"),
    ("mortgage_share", "mortgage_share"),
)
SUMMARY_COLUMNS: tuple[str, ...] = ("version", "metric", "value")
BRACKET_COLUMNS: tuple[str, ...] = ("version", "bracket", "bracket_label", "share_insured",
                                    "share_all", "n_tracts_insured", "n_tracts_all")
OVERVIEW_PROFILE_COLUMNS: tuple[str, ...] = ("version", "variable", "variable_label",
                                             "statistic", "insured", "all")


# ===========================================================================
# THE RESCUE-CODE SUCCESSORS
# ===========================================================================
def retired_codes(rel: pd.DataFrame) -> set[str]:
    """The RETIRED 2010 tract codes of *rel*: 2010 codes that are not also 2020 codes."""
    return set(rel["GEOID_TRACT_10"]) - set(rel["GEOID_TRACT_20"])


def rescue_successors(rel: pd.DataFrame, codes_with_policies: set[str]) -> set[str]:
    """2020 tracts paired with a RETIRED 2010 code that carries policies.

    *rel* has GEOID_TRACT_10 and GEOID_TRACT_20 (Connecticut already renamed).
    A 2010 code is retired when it is not also a 2020 code.
    """
    carrying = retired_codes(rel) & set(codes_with_policies)
    return set(rel.loc[rel["GEOID_TRACT_10"].isin(carrying), "GEOID_TRACT_20"])


# ===========================================================================
# Q1 - THE TRACT FRAME AND ITS TABLES
# ===========================================================================
def build_tract_frame(acs: pd.DataFrame, race: pd.DataFrame, nri: pd.DataFrame,
                      counts: pd.DataFrame, successors: set[str]) -> pd.DataFrame:
    """One row per universe tract with its count, flags and profile variables.

    *acs* holds the ACS tract variables (the universe: owner_occupied > 0),
    *race* the composition shares, *nri* the CT-renamed tract flood EAL,
    *counts* the 2024 policies per tract and *successors* the rescue-successor
    codes. Returns the tract frame with zero_policy, rescue_successor and the
    derived profile columns."""
    a = acs.loc[acs["owner_occupied"] > 0,
                ["fips11", "state_fips", "county_fips", "state_abbr", "owner_occupied",
                 "tenure_total", "below_poverty", "poverty_total",
                 "median_hh_income"]].copy()
    a["fips11"] = a["fips11"].astype(str)
    a["county"] = E11.county_key(a["state_fips"], a["county_fips"]).to_numpy()
    r = race[["fips11", *(GL.RACE_COLUMN[k] for k in GL.RACE_KEYS)]].copy()
    r["fips11"] = r["fips11"].astype(str)
    e = nri[["fips11", "FLOOD_EALT"]].copy()
    e["fips11"] = e["fips11"].astype(str)
    c = counts[["fips11", "n_policies"]].copy()
    c["fips11"] = c["fips11"].astype(str)
    t = (a.merge(r, on="fips11", how="left").merge(e, on="fips11", how="left")
          .merge(c, on="fips11", how="left"))
    t["n_policies"] = t["n_policies"].fillna(0).astype(int)
    t["zero_policy"] = (t["n_policies"] == 0).astype(int)
    t["rescue_successor"] = (t["zero_policy"] == 1) & t["fips11"].isin(successors)
    t["poverty_rate"] = E11.safe_div(t["below_poverty"], t["poverty_total"])
    t["owner_share"] = E11.safe_div(t["owner_occupied"], t["tenure_total"])
    t["occupied_units"] = t["tenure_total"].astype(float)
    t["eal_per_owner_unit"] = t["FLOOD_EALT"] / t["owner_occupied"]
    t["log_income"] = np.log(t["median_hh_income"].where(t["median_hh_income"] > 0))
    t["log1p_eal_per_owner_unit"] = np.log1p(t["eal_per_owner_unit"])
    t["log_occupied_units"] = np.log(t["occupied_units"].where(t["occupied_units"] > 0))
    return t


def counts_table(t: pd.DataFrame) -> pd.DataFrame:
    """Universe, zero-policy and rescue-successor counts, for the US and by state.

    *t* is the tract frame. Returns the US row first, then one row per state."""
    def row(scope: str, g: pd.DataFrame) -> dict[str, Any]:
        n = len(g)
        n_zero = int(g["zero_policy"].sum())
        n_succ = int(g["rescue_successor"].sum())
        excl = n_zero - n_succ
        return {"scope": scope, "n_universe": n, "n_zero": n_zero,
                "share_zero": n_zero / n if n else np.nan,
                "n_rescue_successor": n_succ,
                "share_rescue_successor_of_zero": n_succ / n_zero if n_zero else np.nan,
                "n_zero_excl_successor": excl,
                "share_zero_excl_successor": excl / n if n else np.nan}
    rows = [row("US", t)]
    rows += [row(s, g) for s, g in t.groupby("state_abbr", sort=True)]
    return pd.DataFrame(rows, columns=list(COUNTS_COLUMNS))


def _groups(t: pd.DataFrame) -> dict[str, pd.DataFrame]:
    kept = t[~t["rescue_successor"]]
    return {"zero": kept[kept["zero_policy"] == 1],
            "positive": kept[kept["n_policies"] > 0],
            "1-9": kept[(kept["n_policies"] > 0) & (kept["n_policies"] <= LOW_POLICY_MAX)]}


def profile_table(t: pd.DataFrame) -> pd.DataFrame:
    """Mean with 95 % CI (normal, of the mean) and median, per variable and group.

    *t* is the tract frame; infinite values are dropped per variable. Returns
    one row per variable and group."""
    rows = []
    for var, label in PROFILE_VARS:
        for grp, g in _groups(t).items():
            v = g[var].replace([np.inf, -np.inf], np.nan).dropna().astype(float)
            n = len(v)
            mean = float(v.mean()) if n else np.nan
            se = float(v.std(ddof=1) / np.sqrt(n)) if n > 1 else np.nan
            rows.append({"variable": var, "variable_label": label, "group": grp,
                         "n": n, "mean": mean, "ci_low": mean - Z95 * se,
                         "ci_high": mean + Z95 * se,
                         "median": float(v.median()) if n else np.nan})
    return pd.DataFrame(rows, columns=list(PROFILE_COLUMNS))


def logit_table(t: pd.DataFrame) -> tuple[pd.DataFrame, str | None]:
    """The zero-policy logit with odds ratios, AMEs and 11's six diagnostics.

    *t* is the tract frame; rescue successors are left out of the fit. Returns
    (the term rows and one model row, None), or (an empty frame, the reason)
    when the logit cannot be estimated."""
    frame = t[~t["rescue_successor"]]
    fitted, why = E11.fit_model(frame, "zero_policy", LOGIT_X, "binomial")
    if fitted is None:
        return pd.DataFrame(columns=list(LOGIT_COLUMNS)), why
    res, d, g = fitted
    n, nc = len(d), int(pd.Series(g).nunique())
    label = f"{GL.label('presence_none')} in force at 31 December 2024"
    terms = E11.coefficient_rows("Q1", label, "zero_policy", LOGIT_X, "binomial",
                                 res, n, nc)
    p = np.asarray(res.fittedvalues, dtype=float)
    scale = float(np.mean(p * (1.0 - p)))       # logit: dP/dx_j = b_j p (1 - p)
    for r in terms:
        r["row_kind"] = "term"
        if r["term"] in LOGIT_X:
            r["odds_ratio"] = float(np.exp(r["coef"]))
            r["ame"] = float(r["coef"] * scale)
        else:
            r["odds_ratio"] = float(np.exp(r["coef"])) if r["term"] == "const" else np.nan
            r["ame"] = np.nan
    dg, _ = E11.diagnostics(res, d, "zero_policy", LOGIT_X, "binomial", g)
    if dg["diag_failures"]:
        print(f"  WARNING Q1 zero_policy: diagnostics failed ({dg['diag_failures']})")
    model = {"row_kind": "model", "hypothesis": "Q1", "outcome": "zero_policy",
             "outcome_label": label, "model": E11.FAMILY_LABEL["binomial"],
             "n": n, "n_counties": nc,
             "pseudo_r2_mcfadden": float(res.pseudo_rsquared(kind="mcf")),
             "n_eal_zero": int((d["log1p_eal_per_owner_unit"] == 0).sum()), **dg}
    return pd.DataFrame([*terms, model], columns=list(LOGIT_COLUMNS)), None


# ===========================================================================
# Q2 - STATES
# ===========================================================================
def state_table(counts: pd.DataFrame, acs: pd.DataFrame,
                nri_state: pd.DataFrame) -> pd.DataFrame:
    """Uptake and risk per state, their ranks (1 = highest) and the quadrant flag.

    *counts* are the 2024 policies per tract, *acs* the ACS tract variables
    (owner units per state), *nri_state* 08's state flood index. Returns one row
    per state, sorted by abbreviation; high_risk_low_uptake = risk above and
    uptake below the state medians."""
    c = counts.assign(state_fips=counts["fips11"].astype(str).str[:2])
    pol = c.groupby("state_fips")["n_policies"].sum().rename("policies")
    units = (acs.assign(state_fips=acs["state_fips"].astype(str).str.zfill(2))
             .groupby("state_fips")["owner_occupied"].sum().rename("owner_units"))
    s = nri_state[["STATEABBRV", "state_fips", "FLOOD_EALT"]].copy()
    s["state_fips"] = s["state_fips"].astype(str).str.zfill(2)
    s = (s.rename(columns={"STATEABBRV": "state_abbr", "FLOOD_EALT": "flood_eal_usd"})
          .merge(pol, on="state_fips", how="left")
          .merge(units, on="state_fips", how="left"))
    s["policies"] = s["policies"].fillna(0).astype(int)
    s["uptake_per_1000_units"] = 1000.0 * s["policies"] / s["owner_units"]
    s["risk_eal_per_owner_unit"] = s["flood_eal_usd"] / s["owner_units"]
    s["rank_uptake"] = s["uptake_per_1000_units"].rank(ascending=False, method="min")
    s["rank_risk"] = s["risk_eal_per_owner_unit"].rank(ascending=False, method="min")
    s["high_risk_low_uptake"] = (
        (s["risk_eal_per_owner_unit"] > s["risk_eal_per_owner_unit"].median())
        & (s["uptake_per_1000_units"] < s["uptake_per_1000_units"].median()))
    return s.sort_values("state_abbr")[list(STATE_COLUMNS)].reset_index(drop=True)


# ===========================================================================
# Q3 - THE 4.1 OVERVIEW: COUNTS AND TABLES
# ===========================================================================
def count_all_policies(con: Any, raw_path: str, year: int, crosswalk_path: str,
                       ct_relationship_path: str) -> tuple[pd.DataFrame, dict[str, Any]]:
    """The all-policies version: every NFIP record of the raw extract in force at
    the *year* snapshot, per tract code, with no other filter (ruling 1a).

    The in-force condition is 07's, through the checked wrapper; nothing else is
    asked of a record, so every occupancy type, rental, condominium and
    non-residential policy counts, each as ALL_POLICIES_COUNT says. Records
    without a tract code cannot be placed and enter the totals only. Codes are
    padded and Connecticut-renamed like the universe count; a code that padding
    makes a duplicate is summed. *con* is a DuckDB connection, *raw_path* the
    extract. Returns (one row per code: fips11, n_policies_all, n_sfha_all) and
    the national totals with the CT report."""
    measure = _COUNT_SQL[ALL_POLICIES_COUNT]
    raw_sql = raw_path.replace("\\", "/")
    df = con.execute(f"""
        SELECT censusTract AS fips11,
               SUM({measure})::BIGINT AS n_policies_all,
               SUM(CASE WHEN ratedFloodZone LIKE 'A%' OR ratedFloodZone LIKE 'V%'
                        THEN {measure} ELSE 0 END)::BIGINT AS n_sfha_all
        FROM read_parquet('{raw_sql}')
        WHERE {_in_force_sql(year)}
        GROUP BY censusTract""").df()
    located = df["fips11"].notna()
    totals: dict[str, Any] = {
        "count_unit": ALL_POLICIES_COUNT,
        "policies_total": int(df["n_policies_all"].sum()),
        "policies_no_tract_code": int(df.loc[~located, "n_policies_all"].sum())}
    df = df[located].copy()
    padded = core_geo.geoids(df["fips11"].astype(str), "tract")
    harmonised, report = core_geo.harmonize_ct_tracts(padded, crosswalk_path,
                                                      ct_relationship_path)
    df["fips11"] = pd.Series(harmonised).to_numpy()
    df = df.groupby("fips11", as_index=False)[["n_policies_all", "n_sfha_all"]].sum()
    totals["ct_report"] = {k: v for k, v in report.items() if k != "unmapped_geoids"}
    return df, totals


def overview_frame(t: pd.DataFrame, acs: pd.DataFrame,
                   counts_all: pd.DataFrame) -> pd.DataFrame:
    """The tract frame of the overview: build_tract_frame's universe with its
    universe count, plus the all-policies count and the ACS columns the overview
    reads. No tract is added or dropped. *t* is the Q1 tract frame, *acs* the ACS
    tract variables, *counts_all* count_all_policies' table. Returns the frame."""
    extra = acs.loc[:, ["fips11", *OVERVIEW_ACS_COLUMNS]].copy()
    extra["fips11"] = extra["fips11"].astype(str)
    b = counts_all[["fips11", "n_policies_all"]]
    o = (t.merge(extra, on="fips11", how="left", validate="one_to_one")
          .merge(b, on="fips11", how="left", validate="one_to_one"))
    o["n_policies_all"] = o["n_policies_all"].fillna(0).astype("int64")
    o["sfh_share"] = E11.safe_div(o["owner_occ_sfh_detached"] + o["owner_occ_sfh_attached"],
                                  o["owner_occ_structure_total"])
    o["mortgage_share"] = E11.safe_div(o["with_mortgage"], o["owner_units_total"])
    o["eal_per_occupied_unit"] = E11.safe_div(o["FLOOD_EALT"], o["tenure_total"])
    return o


def density_class(o: pd.DataFrame, v: OverviewVersion) -> np.ndarray:
    """Per tract of *o*, Version *v*'s policies per 1,000 units as a class index
    over DENSITY_BREAKS (0 = lowest), NO_POLICY_CLASS where it holds none."""
    pol = o[v.policies].to_numpy(dtype=float)
    dens = 1000.0 * pol / o[v.units].to_numpy(dtype=float)
    cls = np.digitize(dens, DENSITY_BREAKS)
    cls[pol == 0] = NO_POLICY_CLASS
    return cls


def poverty_class(o: pd.DataFrame, v: OverviewVersion) -> np.ndarray:
    """Per tract of *o*, the poverty share as a class index over POVERTY_BREAKS,
    NO_ESTIMATE_CLASS without an estimate, NO_POLICY_CLASS where Version *v*
    counts no policy (the grey of the map)."""
    pov = o["poverty_rate"].to_numpy(dtype=float)
    cls = np.where(np.isfinite(pov), np.digitize(np.nan_to_num(pov), POVERTY_BREAKS),
                   NO_ESTIMATE_CLASS)
    cls[o[v.policies].to_numpy(dtype=float) == 0] = NO_POLICY_CLASS
    return cls


def _weighted_mean(values: Any, weights: Any) -> float:
    """sum(w v) / sum(w) over finite values with positive weight; NaN if none."""
    v = np.asarray(values, dtype=float)
    w = np.asarray(weights, dtype=float)
    ok = np.isfinite(v) & np.isfinite(w) & (w > 0)
    return float(np.sum(v[ok] * w[ok]) / np.sum(w[ok])) if ok.any() else float("nan")


def _weighted_median(values: Any, weights: Any) -> float:
    """core_stats.weighted_quantiles' median over finite values with positive weight."""
    v = np.asarray(values, dtype=float)
    w = np.asarray(weights, dtype=float)
    ok = np.isfinite(v) & np.isfinite(w) & (w > 0)
    if not ok.any():
        return float("nan")
    return float(core_stats.weighted_quantiles(v[ok], w[ok], [50])[0])


def overview_counts(o: pd.DataFrame, v: OverviewVersion, codes: pd.DataFrame,
                    retired: set[str], successors: set[str]) -> dict[str, float]:
    """The numbers Version *v*'s figures and the text state.

    *o* is the overview frame, *codes* the version's policies per tract code (all
    codes: fips11, v.policies, n_sfha), *retired* the retired 2010 codes,
    *successors* the version's rescue successors. Returns a flat dict."""
    code = codes["fips11"].astype(str)
    pol = codes[v.policies].to_numpy(dtype=float)
    sfha = codes["n_sfha"].to_numpy(dtype=float)
    inside = code.isin(set(o["fips11"])).to_numpy()
    on_retired = ~inside & code.isin(retired).to_numpy()
    noncontig = core_geo.parent_geoid(o["fips11"], "state").isin(E13._NONCONTIG_FIPS)
    zero = o[v.policies].to_numpy(dtype=float) == 0
    with_pol = ~zero
    dens = 1000.0 * o[v.policies].to_numpy(dtype=float) / o[v.units].to_numpy(dtype=float)
    return {
        "policies_total": float(pol.sum()),
        "policies_in_universe_tracts": float(pol[inside].sum()),
        "policies_retired_2010_code": float(pol[on_retired].sum()),
        "policies_other_code_outside_universe": float(pol[~inside & ~on_retired].sum()),
        "n_tracts_universe": float(len(o)),
        "n_tracts_with_policy": float(with_pol.sum()),
        "n_tracts_no_policy": float(zero.sum()),
        "n_tracts_no_policy_rescue_successor": float(
            (zero & o["fips11"].isin(successors).to_numpy()).sum()),
        "n_tracts_not_drawn_ak_hi": float(noncontig.sum()),
        "policies_not_drawn_ak_hi": float(o.loc[noncontig.to_numpy(), v.policies].sum()),
        "sfha_share_of_policies_in_universe_tracts": float(sfha[inside].sum() / pol[inside].sum()),
        "median_density_per_1000_tracts_with_policy": float(np.median(dens[with_pol])),
        "median_income_policy_weighted": _weighted_median(o["median_hh_income"], o[v.policies]),
        "median_income_unit_weighted": _weighted_median(o["median_hh_income"], o[v.units]),
    }


def overview_summary_table(counts: dict[str, dict[str, float]]) -> pd.DataFrame:
    """*counts* (version key -> overview_counts) as long rows (version, metric, value)."""
    rows = [{"version": k, "metric": m, "value": val}
            for k, c in counts.items() for m, val in c.items()]
    return pd.DataFrame(rows, columns=list(SUMMARY_COLUMNS))


def bracket_table(o: pd.DataFrame, v: OverviewVersion) -> pd.DataFrame:
    """Figure 2's numbers: per B19001 bracket, the share of households, averaged
    over tracts with each tract weighted by Version *v*'s policies (insured) or
    units (all). Tracts without households or weight are left out. Returns one
    row per bracket; each share column sums to one."""
    keys = list(E13.B19001_BINS)
    hh = o["hh_total"].to_numpy(dtype=float)
    out = {}
    for side, col in (("insured", v.policies), ("all", v.units)):
        w = o[col].to_numpy(dtype=float)
        ok = (hh > 0) & (w > 0)
        shares = o.loc[ok, keys].to_numpy(dtype=float) / hh[ok, None]
        out[side] = (shares * w[ok, None]).sum(axis=0) / w[ok].sum()
        out[f"n_{side}"] = int(ok.sum())
    for side in ("insured", "all"):
        if abs(out[side].sum() - 1.0) > 1e-9:
            raise AssertionError(f"{v.key}: the {side} bracket shares sum to "
                                 f"{out[side].sum()!r}, not 1 - B19001 brackets do not "
                                 f"add up to hh_total.")
    return pd.DataFrame({"version": v.key, "bracket": keys,
                         "bracket_label": list(E13.B19001_BINS.values()),
                         "share_insured": out["insured"], "share_all": out["all"],
                         "n_tracts_insured": out["n_insured"],
                         "n_tracts_all": out["n_all"]}, columns=list(BRACKET_COLUMNS))


def overview_profile_table(o: pd.DataFrame, v: OverviewVersion) -> pd.DataFrame:
    """Figure 3's numbers: the weighted mean of every share row and the weighted
    median of flood EAL per unit, with each tract weighted by Version *v*'s
    policies (insured) or units (all). Returns one row per variable."""
    rows = [{"version": v.key, "variable": col, "variable_label": GL.cap(GL.label(key, False)),
              "statistic": "weighted mean",
              "insured": _weighted_mean(o[col], o[v.policies]),
              "all": _weighted_mean(o[col], o[v.units])}
            for col, key in OVERVIEW_SHARES]
    rows.append({"version": v.key, "variable": v.eal_key,
                 "variable_label": GL.cap(GL.label(v.eal_key, False)),
                 "statistic": "weighted median",
                 "insured": _weighted_median(o[v.eal_key], o[v.policies]),
                 "all": _weighted_median(o[v.eal_key], o[v.units])})
    return pd.DataFrame(rows, columns=list(OVERVIEW_PROFILE_COLUMNS))


# ===========================================================================
# FIGURES
# ===========================================================================
def _common_axes(profile: pd.DataFrame) -> dict[str, tuple[float, float]]:
    """CL-4.6: the y-range of every panel in the common-axis figure. Every
    percentage panel (multiplier 100) shares 0 to the largest upper CI bound
    among them, rounded up to the next 10; each USD or count panel starts at 0
    with its own upper bound (its largest upper CI bound, 5 % headroom)."""
    profile = profile[profile["group"].isin(PROFILE_DRAWN_GROUPS)]   # the drawn points
    pct = [v for v, _ in PROFILE_VARS if PROFILE_FIGURE[v][0] == 100.0]
    top = float(np.nanmax([100.0 * profile.loc[profile["variable"] == v, "ci_high"].max()
                           for v in pct]))
    common = (0.0, float(np.ceil(top / 10.0) * 10.0))
    out: dict[str, tuple[float, float]] = {}
    for var, _lab in PROFILE_VARS:
        mult = PROFILE_FIGURE[var][0]
        if var in pct:
            out[var] = common
        else:
            hi = float(mult * profile.loc[profile["variable"] == var, "ci_high"].max())
            out[var] = (0.0, 1.05 * hi)
    return out


def draw_profile(profile: pd.DataFrame, n_zero: int, n_pos: int, n_succ: int,
                 path: str, common_axis: bool = False) -> None:
    """The zero-policy profile. *common_axis* (CL-4.6) draws the second version:
    see _common_axes; everything else is identical."""
    ylims = _common_axes(profile) if common_axis else {}
    nrow = -(-len(PROFILE_VARS) // 3)
    fig, axes = plt.subplots(nrow, 3, figsize=(13, 3.7 * nrow))
    groups = tuple(zip(PROFILE_DRAWN_GROUPS,
                       (GL.label("presence_none"), GL.label("presence_any")), strict=True))
    for ax in axes.flat[len(PROFILE_VARS):]:
        ax.set_visible(False)
    for ax, (var, label) in zip(axes.flat, PROFILE_VARS, strict=False):
        mult, ylab = PROFILE_FIGURE[var]
        for i, (grp, _glab) in enumerate(groups):
            r = profile[(profile["variable"] == var) & (profile["group"] == grp)].iloc[0]
            ax.errorbar([i], [mult * r["mean"]],
                        yerr=[[mult * (r["mean"] - r["ci_low"])],
                              [mult * (r["ci_high"] - r["mean"])]],
                        fmt="o", capsize=5, color=("tab:red", "tab:blue")[i])
        ax.set_xticks([0, 1])
        ax.set_xticklabels([g[1] for g in groups], fontsize=GL.STYLE_TICK)
        ax.set_xlim(-0.6, 1.6)
        ax.set_ylabel(ylab, fontsize=9)
        ax.set_title(GL.cap(label), fontsize=GL.STYLE_PANEL)
        if var in ylims:
            ax.set_ylim(*ylims[var])
    fig.suptitle("Census tracts with and without an NFIP policy in force, "
                 "31 December 2024")
    foot = GL.wrap(f"Points: mean; whiskers: {GL.ci('mean')}. "
                   f"n = {n_zero:,} tracts with {GL.label('presence_none')}, {n_pos:,} with "
                   f"{GL.label('presence_any')}; excluded as successors of retired 2010 "
                   f"codes that carry policies: {n_succ:,}. Descriptive."
                   + (" All percentage panels share one axis so that differences "
                      "are comparable across panels." if common_axis else ""),
                   fig.get_figwidth(), 9)
    fig.text(0.5, 0.01, foot, ha="center", va="bottom", fontsize=9)
    fig.tight_layout(rect=(0, 0.02 + GL.text_height(foot, fig.get_figheight(), 9), 1, 0.96))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def _log_axis(values: pd.Series) -> bool:
    v = values[values > 0]
    return bool(len(v) and v.max() / v.min() > LOG_AXIS_RATIO)


def draw_states(states: pd.DataFrame, path: str) -> None:
    """Draw Q2: flood EAL per owner-occupied unit against policies per 1,000
    owner-occupied units, one labelled point per State, the national medians
    dashed and the high-risk / low-uptake quadrant shaded.

    *states* is the state table (rows missing either measure are left out),
    *path* the PNG written. Returns nothing."""
    s = states.dropna(subset=["risk_eal_per_owner_unit", "uptake_per_1000_units"])
    x, y = s["risk_eal_per_owner_unit"], s["uptake_per_1000_units"]
    mx, my = float(x.median()), float(y.median())
    fig, ax = plt.subplots(figsize=(10, 7.5))
    if _log_axis(x):
        ax.set_xscale("log")
    if _log_axis(y):
        ax.set_yscale("log")
    ax.scatter(x, y, s=18, color="tab:blue", zorder=3)
    for _, r in s.iterrows():
        ax.annotate(r["state_abbr"], (r["risk_eal_per_owner_unit"],
                                      r["uptake_per_1000_units"]),
                    fontsize=GL.STYLE_ANNOT, xytext=(3, 3), textcoords="offset points")
    ax.axvline(mx, color="0.4", linestyle="--", linewidth=1)
    ax.axhline(my, color="0.4", linestyle="--", linewidth=1)
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    ax.fill_between([mx, x1], y0, my, color="tab:red", alpha=0.08, zorder=0,
                    label=f"{GL.abbr('flood_eal')} above and uptake below the "
                          f"national median")
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_xlabel(f"{GL.label('flood_eal', False)} per owner-occupied unit "
                  f"(FEMA NRI, {GL.UNIT['flood_eal']})")
    ax.set_ylabel(f"NFIP {GL.label('policies_in_force')} per 1,000 owner-occupied "
                  f"units, 31 December 2024")
    ax.set_title(f"{GL.title('flood_eal')} and NFIP uptake by State")
    ax.legend(loc="lower left", fontsize=GL.STYLE_LEGEND)
    fig.tight_layout()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def overview_figure_name(kind: str, v: OverviewVersion) -> str:
    """The PNG name of overview figure *kind* in Version *v*."""
    return f"sq3_{kind}_{v.key}_{YEAR}.png"


def overview_geometry(shp_path: str, states_path: str, crosswalk_path: str,
                      ct_relationship_path: str) -> tuple[list, list]:
    """The contiguous-US tracts and state outlines, projected once for all maps.

    Tracts come through 13's shapefile reader and Albers projection; their
    GEOIDs get the Connecticut rename, because the 2020 shapefile carries the
    legacy CT codes and the ACS 2024 tracts the planning-region ones. Returns
    ([(fips11, [ring array, ...]), ...], [state ring array, ...])."""
    _bbox, shapes = E13._read_tract_shapes(shp_path)
    keys, _ = core_geo.harmonize_ct_tracts(pd.Series([g for g, _r in shapes]),
                                           crosswalk_path, ct_relationship_path)
    tracts = []
    for (g, rings), key in zip(shapes, pd.Series(keys).tolist(), strict=True):
        if core_geo.parent_geoid(g, "state") in E13._NONCONTIG_FIPS:
            continue
        tracts.append((key, [np.column_stack(E13._albers([p[0] for p in r], [p[1] for p in r]))
                             for r in rings]))
    states = []
    for feat in E13._load_json(states_path)["features"]:
        if str(feat.get("id")) in E13._NONCONTIG_FIPS:
            continue
        for ring in E13._exterior_rings(feat["geometry"]):
            states.append(np.column_stack(E13._albers([p[0] for p in ring],
                                                      [p[1] for p in ring])))
    return tracts, states


def _count_note(v: OverviewVersion) -> str:
    """What one policy is and what the units are, for a footnote."""
    if v.key == "universe":
        return (f"Policies: owner-occupied single-family primary residences (Section 3.2.1) "
                f"in force at 31 December {YEAR}. Units: owner-occupied housing units of "
                f"every structure type (ACS {ACS_PERIOD}, B25003), so the density is "
                f"understated where condominiums and multi-unit buildings are common.")
    unit = ("counted as its policyCount, the insured units (a condominium master policy "
            "counts once per unit it insures)" if ALL_POLICIES_COUNT == "policyCount" else
            "counted once per record (a condominium master policy counts once for its "
            "whole building)")
    return (f"Policies: every NFIP record in force at 31 December {YEAR}, with no other "
            f"filter, {unit}. Units: occupied housing units (ACS {ACS_PERIOD}, B25003).")


def _placement_note(c: dict[str, float]) -> str:
    """The tract universe, what is not drawn and what is not placed, for a footnote."""
    note = (f"Tract universe: {c['n_tracts_universe']:,.0f} census tracts (2020) with "
            f"owner-occupied housing units and an ACS income estimate; Alaska and Hawaii "
            f"({c['n_tracts_not_drawn_ak_hi']:,.0f} tracts, "
            f"{c['policies_not_drawn_ak_hi']:,.0f} policies) are in it but not drawn. "
            f"Not placed: {c['policies_retired_2010_code']:,.0f} policies under retired "
            f"2010 tract codes and {c['policies_other_code_outside_universe']:,.0f} under "
            f"other codes outside the universe")
    if "policies_no_tract_code" in c:
        note += f", {c['policies_no_tract_code']:,.0f} without a tract code"
    return note + "."


def _grey_note(c: dict[str, float]) -> str:
    return (f"Grey: no policy in force ({c['n_tracts_no_policy']:,.0f} tracts, of which "
            f"{c['n_tracts_no_policy_rescue_successor']:,.0f} are 2020 tracts whose "
            f"policies are still recorded under a retired 2010 code).")


def _save_with_footnote(fig, foot: str, path: str, top: float = 0.93) -> None:
    """Footnote at the bottom, layout above it, PNG at 150 dpi."""
    text = GL.wrap(foot, fig.get_figwidth(), GL.STYLE_ANNOT)
    fig.text(0.5, 0.01, text, ha="center", va="bottom", fontsize=GL.STYLE_ANNOT)
    fig.tight_layout(rect=(0, 0.02 + GL.text_height(text, fig.get_figheight(),
                                                    GL.STYLE_ANNOT), 1, top))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def draw_class_map(geometry: tuple[list, list], classes: dict[str, int],
                   colors: tuple[str, ...], labels: tuple[str, ...], legend_title: str,
                   title: str, foot: str, path: str, no_estimate: bool = False) -> None:
    """One national tract map in fixed classes. *classes* maps fips11 to a class
    index (NO_POLICY_CLASS grey, NO_ESTIMATE_CLASS hatched white); a tract
    without an entry is outside the universe and hatched white too. *no_estimate* adds the white
    legend entry's "no estimate" wording."""
    tracts, states = geometry
    fill = {**dict(enumerate(colors)), NO_POLICY_CLASS: NO_POLICY_COLOR}
    polys, faces, blank = [], [], []
    for key, rings in tracts:
        k = classes.get(key, NO_ESTIMATE_CLASS)
        if k == NO_ESTIMATE_CLASS:
            blank += rings
            continue
        polys += rings
        faces += [fill[k]] * len(rings)
    fig, ax = plt.subplots(figsize=(12.5, 8.6))
    ax.add_collection(PolyCollection(polys, facecolors=faces, edgecolors="none"))
    ax.add_collection(PolyCollection(blank, facecolors=NO_DATA_COLOR, edgecolors=HATCH_COLOR,
                                     linewidths=0.0, hatch=NO_DATA_HATCH))
    for ring in states:
        ax.plot(ring[:, 0], ring[:, 1], color=STATE_LINE_COLOR, lw=0.35, zorder=3)
    ax.autoscale_view()
    ax.set_aspect("equal")
    ax.axis("off")
    white = "outside the tract universe" + (" or no estimate" if no_estimate else "")
    handles = [mpatches.Patch(facecolor=c, edgecolor="#9e9e9e", lw=0.4, label=lab)
               for c, lab in zip(colors, labels, strict=True)]
    handles += [mpatches.Patch(facecolor=NO_POLICY_COLOR, edgecolor="#9e9e9e", lw=0.4,
                               label=GL.label("presence_none")),
                mpatches.Patch(facecolor=NO_DATA_COLOR, edgecolor=HATCH_COLOR, lw=0.4,
                               hatch=NO_DATA_HATCH, label=white)]
    ax.legend(handles=handles, title=legend_title, loc="lower left", frameon=False,
              fontsize=GL.STYLE_LEGEND, title_fontsize=GL.STYLE_LEGEND)
    ax.set_title(title, fontsize=GL.STYLE_TITLE)
    _save_with_footnote(fig, foot + " Classes include their lower bound. Descriptive.", path)


def draw_overview_maps(geometry: tuple[list, list], o: pd.DataFrame, v: OverviewVersion,
                       c: dict[str, float], figures_dir: str) -> list[str]:
    """Figure 1 for Version *v*: the policy-density map and the poverty map.
    Returns the two PNG paths."""
    paths = [os.path.join(figures_dir, overview_figure_name(k, v))
             for k in ("map_presence", "map_poverty")]
    keys = o["fips11"].tolist()
    draw_class_map(
        geometry, dict(zip(keys, density_class(o, v).tolist(), strict=True)),
        DENSITY_COLORS, DENSITY_LABELS, f"Policies per 1,000 {v.units_text}",
        f"NFIP policies in force per 1,000 {v.units_text}, census tracts, "
        f"31 December {YEAR}\n{GL.cap(v.policies_text)}",
        f"{_count_note(v)} {_grey_note(c)} {_placement_note(c)}", paths[0])
    draw_class_map(
        geometry, dict(zip(keys, poverty_class(o, v).tolist(), strict=True)),
        POVERTY_COLORS, POVERTY_LABELS, GL.cap(GL.label("poverty")),
        f"{GL.title('poverty')} of census tracts, ACS {ACS_PERIOD}\n"
        f"grey: tracts without {v.policies_short} in force at 31 December {YEAR}",
        f"Poverty share: persons below the poverty line (ACS B17001). 20 % is the Census "
        f"Bureau's poverty-area threshold. {_grey_note(c)} {_placement_note(c)}",
        paths[1], no_estimate=True)
    return paths


def draw_overview_brackets(b: pd.DataFrame, v: OverviewVersion, path: str) -> None:
    """Figure 2 for Version *v*: per B19001 bracket, the share of households in the
    tracts where the policies are (insured) next to all tracts (all)."""
    x = np.arange(len(b))
    width = 0.39
    fig, ax = plt.subplots(figsize=(12, 6.4))
    ax.bar(x - 0.2, 100.0 * b["share_insured"], width, color=INSURED_COLOR,
           label=f"Insured: tracts weighted by {v.policies_short}")
    ax.bar(x + 0.2, 100.0 * b["share_all"], width, color=ALL_COLOR,
           label=f"All: tracts weighted by {v.units_text}")
    ax.set_xticks(x)
    ax.set_xticklabels(b["bracket_label"], rotation=45, ha="right")
    ax.set_xlabel(f"Household income bracket ({GL.USD}, ACS B19001, {ACS_PERIOD})")
    ax.set_ylabel(f"Share of households ({GL.PCT})")
    ax.grid(axis="y", color="#e6e6e6", lw=0.6)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.legend(loc="upper left", frameon=False, fontsize=GL.STYLE_LEGEND)
    ax.set_title(f"Household income in the tracts where NFIP policies are, and in all "
                 f"tracts, {YEAR}\n{GL.cap(v.policies_text)}", fontsize=GL.STYLE_TITLE)
    foot = (f"Bars: the share of a tract's households in each income bracket, averaged over "
            f"the tract universe with each tract weighted by the number of {v.policies_short} "
            f"in force in it at 31 December {YEAR} (insured; {int(b['n_tracts_insured'].iloc[0]):,} tracts) "
            f"or by its {v.units_text} (all; {int(b['n_tracts_all'].iloc[0]):,} tracts). "
            f"The incomes are those of all households in a tract, renters included, not "
            f"those of the policyholders. The brackets differ in width (USD 5,000 to "
            f"50,000), so compare the two bars within a bracket, not the bar heights "
            f"across brackets. {_count_note(v)} Descriptive.")
    _save_with_footnote(fig, foot, path)


def draw_overview_profile(p: pd.DataFrame, v: OverviewVersion, c: dict[str, float],
                          path: str) -> None:
    """Figure 3 for Version *v*: weighted means of the share rows (left) and the
    weighted median of flood EAL per unit (right), insured against all."""
    shares = p[p["statistic"] == "weighted mean"]
    eal = p[p["statistic"] == "weighted median"].iloc[0]
    fig = plt.figure(figsize=(12, 7.2))
    foot = (f"Each tract of the universe ({c['n_tracts_universe']:,.0f} tracts) is weighted "
            f"by the number of {v.policies_short} in force in it at 31 December {YEAR} "
            f"(insured) or by its {v.units_text} (all). Left: weighted means of tract shares (ACS {ACS_PERIOD}: "
            f"B17001, B03002, B25003, B25032, B25091). Right: weighted median of the tract's "
            f"flood EAL (FEMA NRI, coastal plus inland flooding) per unit; a median, because "
            f"the per-unit EAL has a long upper tail. No intervals: the tracts are the whole "
            f"universe, not a sample. Descriptive.")
    text = GL.wrap(foot, fig.get_figwidth(), GL.STYLE_ANNOT)
    fig.text(0.5, 0.01, text, ha="center", va="bottom", fontsize=GL.STYLE_ANNOT)
    bottom = 0.09 + GL.text_height(text, fig.get_figheight(), GL.STYLE_ANNOT)
    # the EAL panel is one row tall, centred, so it does not read as a tenth row
    grid = fig.add_gridspec(3, 2, width_ratios=(3.0, 1.2), height_ratios=(1.0, 0.3, 1.0),
                            wspace=0.12, left=0.24, right=0.97, top=0.80, bottom=bottom)
    ax = fig.add_subplot(grid[:, 0])
    y = np.arange(len(shares))[::-1]
    for yi, (_i, r) in zip(y, shares.iterrows(), strict=True):
        ax.plot([100.0 * r["insured"], 100.0 * r["all"]], [yi, yi], color=CONNECTOR_COLOR,
                lw=1.5, zorder=1)
    marker = {"s": 60, "zorder": 3, "edgecolors": "white", "linewidths": 1.0}
    ax.scatter(100.0 * shares["insured"], y, color=INSURED_COLOR,
               label=f"Insured: tracts weighted by {v.policies_short}", **marker)
    ax.scatter(100.0 * shares["all"], y, color=ALL_COLOR,
               label=f"All: tracts weighted by {v.units_text}", **marker)
    ax.set_yticks(y)
    ax.set_yticklabels([GL.wrap(lab, 2.3, GL.STYLE_TICK) for lab in shares["variable_label"]])
    ax.set_xlim(0, 100)
    ax.set_xlabel(f"Weighted mean of the tract shares ({GL.PCT})")
    ax.grid(axis="x", color="#e6e6e6", lw=0.6)
    ax.set_axisbelow(True)
    fig.legend(*ax.get_legend_handles_labels(), loc="upper center", ncol=2, frameon=False,
               fontsize=GL.STYLE_LEGEND, bbox_to_anchor=(0.5, 0.885))
    ax2 = fig.add_subplot(grid[1, 1])
    ax2.plot([eal["insured"], eal["all"]], [0, 0], color=CONNECTOR_COLOR, lw=1.5, zorder=1)
    ax2.scatter([eal["insured"]], [0], color=INSURED_COLOR, **marker)
    ax2.scatter([eal["all"]], [0], color=ALL_COLOR, **marker)
    ax2.set_yticks([])
    ax2.set_ylim(-1, 1)
    ax2.set_xlim(0, 1.2 * max(eal["insured"], eal["all"]))
    ax2.set_xlabel(f"Weighted median ({GL.UNIT[v.eal_key]})")
    ax2.set_title(GL.wrap(eal["variable_label"], 2.8, GL.STYLE_PANEL), fontsize=GL.STYLE_PANEL)
    ax2.grid(axis="x", color="#e6e6e6", lw=0.6)
    for a in (ax, ax2):
        for side in ("top", "right"):
            a.spines[side].set_visible(False)
    fig.suptitle(f"The tracts where NFIP policies are, compared with all tracts, {YEAR}\n"
                 f"{GL.cap(v.policies_text)}", fontsize=GL.STYLE_TITLE, y=0.985)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ===========================================================================
def _read_relationship(path: str, ct_relationship_path: str) -> pd.DataFrame:
    """The 2020<->2010 relationship file, read and CT-renamed as 07 reads it."""
    rel = pd.read_csv(path, sep="|", dtype=str, encoding="utf-8-sig",
                      usecols=["GEOID_TRACT_10", "GEOID_TRACT_20"])
    rel["GEOID_TRACT_10"] = rel["GEOID_TRACT_10"].str.zfill(11)
    rel["GEOID_TRACT_20"] = rel["GEOID_TRACT_20"].str.zfill(11)
    rel["GEOID_TRACT_20"], _ = core_geo.harmonize_ct_tracts(
        rel["GEOID_TRACT_20"], path, ct_relationship_path)
    return rel


def main(allow_dirty: bool = False) -> int:
    """Entry point: SQ3 addendum - the tracts without a policy and state risk vs
    uptake (descriptive; primary run only).

    Checks a clean working tree (unless *allow_dirty*); counts the 2024
    policies per tract (CT renamed), flags the rescue successors, writes the
    zero-policy counts, profile and logit and the state table under
    output/tables/sq3/primary/, the three figures under output/figures/sq3/ and
    the manifest; then the 4.1 overview (Q3): its three tables and its eight
    figures, two versions each. Returns 0."""
    # PASS-1 (R3): outside the 2024->2025 pass.
    core_io.utf8_console()      # F-48: UTF-8 console, whatever the caller set
    core_io.require_primary_run("11b_SQ3_coverage_gaps")
    import duckdb

    import sq2_core

    started = time.time()
    git = core_io.require_clean_working_tree(BASE_DIR, allow_dirty, SCRIPT)
    m07 = _MATCH
    crosswalk = os.path.join(BASE_DIR, RAW_DIR, m07.CROSSWALK_FILENAME)
    ct_rel = os.path.join(BASE_DIR, RAW_DIR, m07.CT_RELATIONSHIP_FILENAME)
    paths = {k: os.path.join(RUN_ROOT, v) for k, v in (
        ("nfip", IN_NFIP), ("acs", IN_ACS), ("race", IN_RACE),
        ("nri_tract", IN_NRI_TRACT), ("nri_state", IN_NRI_STATE))}

    con = duckdb.connect()
    # include_controls=True only adds sfha_share (Q3's SFHA share); n_policies is
    # the same count either way.
    counts_full, ct_report = sq2_core.aggregate_outcome_year_ct_harmonised(
        con, paths["nfip"], YEAR, True, crosswalk, ct_rel, context=SCRIPT)
    counts = counts_full[["fips11", "n_policies"]]
    acs = pd.read_parquet(paths["acs"])
    race = pd.read_parquet(paths["race"])
    nri = pd.read_parquet(paths["nri_tract"], columns=["fips11", "FLOOD_EALT"])
    nri["fips11"], _ = core_geo.harmonize_ct_tracts(nri["fips11"].astype(str),
                                                    crosswalk, ct_rel)
    nri_state = pd.read_parquet(paths["nri_state"])
    rel = _read_relationship(crosswalk, ct_rel)

    successors = rescue_successors(rel, set(counts.loc[counts["n_policies"] > 0, "fips11"]))
    t = build_tract_frame(acs, race, nri, counts, successors)
    cnt = counts_table(t)
    prof = profile_table(t)
    logit, why = logit_table(t)
    states = state_table(counts, acs, nri_state)

    us = cnt.iloc[0]
    n_pos = int((t["n_policies"] > 0).sum())
    print(f"Universe {int(us['n_universe']):,} tracts; zero-policy "
          f"{int(us['n_zero']):,} ({us['share_zero']:.1%}); of which rescue "
          f"successors {int(us['n_rescue_successor']):,}; missing NRI EAL "
          f"{int(t['FLOOD_EALT'].isna().sum()):,}.")
    if why:
        print(f"Logit not estimated: {why}")

    # Q3 - the 4.1 overview: the all-policies count, the frame, the numbers.
    ov_paths = {k: os.path.join(BASE_DIR, v) for k, v in (
        ("raw", RAW_NFIP), ("shp", US_TRACT_SHP), ("states", US_STATES_GEOJSON))}
    counts_all, all_totals = count_all_policies(con, ov_paths["raw"], YEAR, crosswalk, ct_rel)
    o = overview_frame(t, acs, counts_all)
    retired = retired_codes(rel)
    codes = {"universe": counts_full.assign(
                 n_sfha=counts_full["sfha_share"] * counts_full["n_policies"])[
                 ["fips11", "n_policies", "n_sfha"]],
             "all_policies": counts_all.rename(columns={"n_sfha_all": "n_sfha"})}
    succ = {"universe": successors,
            "all_policies": rescue_successors(
                rel, set(counts_all.loc[counts_all["n_policies_all"] > 0, "fips11"]))}
    ov_counts = {v.key: overview_counts(o, v, codes[v.key], retired, succ[v.key])
                 for v in OVERVIEW_VERSIONS}
    ov_counts["all_policies"]["policies_total"] = float(all_totals["policies_total"])
    ov_counts["all_policies"]["policies_no_tract_code"] = float(
        all_totals["policies_no_tract_code"])
    ov_summary = overview_summary_table(ov_counts)
    ov_brackets = pd.concat([bracket_table(o, v) for v in OVERVIEW_VERSIONS],
                            ignore_index=True)
    ov_profile = pd.concat([overview_profile_table(o, v) for v in OVERVIEW_VERSIONS],
                           ignore_index=True)
    for v in OVERVIEW_VERSIONS:
        c = ov_counts[v.key]
        print(f"Overview {v.key}: {c['policies_in_universe_tracts']:,.0f} of "
              f"{c['policies_total']:,.0f} policies in universe tracts; "
              f"{c['n_tracts_with_policy']:,.0f} tracts with a policy, "
              f"{c['n_tracts_no_policy']:,.0f} without; retired 2010 codes "
              f"{c['policies_retired_2010_code']:,.0f}, other codes "
              f"{c['policies_other_code_outside_universe']:,.0f}.")

    tables_dir = os.path.join(RUN_ROOT, OUT_TABLES)
    figures_dir = os.path.join(BASE_DIR, OUT_FIGURES)
    written: list[str] = []
    for frame, name in ((cnt, OUT_COUNTS), (prof, OUT_PROFILE), (logit, OUT_LOGIT),
                        (states, OUT_STATE), (ov_summary, OUT_OVERVIEW_SUMMARY),
                        (ov_brackets, OUT_OVERVIEW_BRACKETS),
                        (ov_profile, OUT_OVERVIEW_PROFILE)):
        core_io.write_table(frame, tables_dir, name, written, BASE_DIR)
    fig_paths = [os.path.join(figures_dir, FIG_PROFILE), os.path.join(figures_dir, FIG_STATE),
                 os.path.join(figures_dir, FIG_PROFILE_COMMON)]
    draw_profile(prof, int(us["n_zero_excl_successor"]), n_pos,
                 int(us["n_rescue_successor"]), fig_paths[0])
    draw_states(states, fig_paths[1])
    draw_profile(prof, int(us["n_zero_excl_successor"]), n_pos,
                 int(us["n_rescue_successor"]), fig_paths[2], common_axis=True)
    geometry = overview_geometry(ov_paths["shp"], ov_paths["states"], crosswalk, ct_rel)
    for v in OVERVIEW_VERSIONS:
        fig_paths += draw_overview_maps(geometry, o, v, ov_counts[v.key], figures_dir)
        p_brackets = os.path.join(figures_dir, overview_figure_name("income_brackets", v))
        draw_overview_brackets(ov_brackets[ov_brackets["version"] == v.key], v, p_brackets)
        p_profile = os.path.join(figures_dir, overview_figure_name("profile", v))
        draw_overview_profile(ov_profile[ov_profile["version"] == v.key], v,
                              ov_counts[v.key], p_profile)
        fig_paths += [p_brackets, p_profile]
    written += [core_io.project_relative(p, BASE_DIR) for p in fig_paths]

    manifest = core_io.stage_manifest(
        analysis="SQ3 addendum: tracts without a policy; state risk vs uptake",
        script=SCRIPT, base_dir=BASE_DIR,
        input_paths=[*paths.values(), crosswalk, ct_rel, *ov_paths.values()],
        outputs=written,
        runtime_seconds=time.time() - started, git=git, seed=None,
        extra={
            "descriptive_only": True,
            "snapshot_year": YEAR,
            "universe": "acs_analysis_2024 tracts with owner_occupied > 0",
            "n_universe": int(us["n_universe"]),
            "n_zero_policy": int(us["n_zero"]),
            "n_rescue_successor_excluded": int(us["n_rescue_successor"]),
            "n_missing_nri_eal": int(t["FLOOD_EALT"].isna().sum()),
            "ct_harmonisation": core_geo.CT_HARMONISATION_METHOD,
            "ct_report_policies": {k: v for k, v in ct_report.items()
                                   if k != "unmapped_geoids"},
            "logit_not_estimated": why,
            "overview": {"count_unit_all_policies": ALL_POLICIES_COUNT,
                         "ct_report_all_policies": all_totals["ct_report"],
                         "counts": ov_counts},
            "figure_sha256": core_io.figure_hashes(fig_paths, BASE_DIR),
        })
    written.append(core_io.write_manifest(os.path.join(tables_dir, OUT_MANIFEST),
                                          manifest, BASE_DIR))
    print(f"\nWrote {len(written)} outputs ({time.time() - started:.1f}s).")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="SQ3 addendum: tracts without a policy "
                                 "and state flood risk against NFIP uptake.")
    ap.add_argument("--allow-dirty", action="store_true",
                    help="run on a dirty working tree; the manifest records it")
    args = ap.parse_args()
    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, OUT_LOG))
    _orig = sys.stdout
    sys.stdout = _tee  # type: ignore[assignment]
    try:
        code = main(allow_dirty=args.allow_dirty)
    finally:
        sys.stdout = _orig
        _tee.close()
    raise SystemExit(code)
