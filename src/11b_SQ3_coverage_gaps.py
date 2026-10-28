"""11b_SQ3_coverage_gaps.py - SQ3 addendum: tracts without a policy; state risk vs uptake

PURPOSE   Two descriptive questions, answered only from files the pipeline
          already builds. Nothing here enters an SQ3 verdict, and the logit
          makes no causal claim: it describes which tract characteristics go
          together with holding no policy.
            Q1  Which census tracts hold no NFIP policy, and what characterises
                them?
            Q2  Which states combine high flood risk with few policies?
            Q3  The overview of Section 3 (Figure 4 of the thesis and the
                overview tables): where the policies are, how poor those
                tracts are, and how the tracts where policies are differ from
                all tracts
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
OUTPUTS   output/figures/sq3/sq3_map_presence_universe_<year>.png
          output/tables/sq3/primary/sq3_coverage_gaps_manifest.json
          output/tables/sq3/primary/sq3_overview_income_brackets.csv
          output/tables/sq3/primary/sq3_overview_profile.csv
          output/tables/sq3/primary/sq3_overview_summary.csv
          output/tables/sq3/primary/sq3_state_risk_vs_uptake.csv
          output/tables/sq3/primary/sq3_zero_policy_counts.csv
          output/tables/sq3/primary/sq3_zero_policy_logit.csv
          output/tables/sq3/primary/sq3_zero_policy_profile.csv
            sq3_map_presence_universe_<year>.png is Figure 4 of the thesis, the only figure
            since CL-5.2. Tables and manifest under the run root, the figure under the
            repository's output/figures/
RUN       python src/11b_SQ3_coverage_gaps.py [--allow-dirty]; after 03, 06,
            04b and 08. Refuses a dirty working tree unless --allow-dirty is
            given; the manifest records which.
CONTENTS  THE RESCUE-CODE SUCCESSORS        rescue_successors
          Q1 - THE TRACT FRAME AND TABLES   build_tract_frame
          Q2 - STATES                       state_table
          Q3 - THE 4.1 OVERVIEW             count_all_policies .. overview_profile_table
          FIGURES                           overview_figure_name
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
            estimate hatched white. No title and no footnote (thesis
            convention, 2026-10-20): the caption carries them; its numbers
            are in sq3_overview_summary.csv. draw_class_map is also 11c's
            map function (majority group, CRS discount share).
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

Z95: float = 1.959963984540054
LOW_POLICY_MAX: int = 9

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
# Sequential single-hue ramps (ColorBrewer Blues / Oranges, five steps).
DENSITY_COLORS: tuple[str, ...] = ("#deebf7", "#9ecae1", "#6baed6", "#3182bd", "#08519c")
NO_POLICY_CLASS: int = -1
NO_ESTIMATE_CLASS: int = -2
NO_POLICY_COLOR: str = "#bdbdbd"
NO_DATA_COLOR: str = "#ffffff"
NO_DATA_HATCH: str = "////"
HATCH_COLOR: str = "#bdbdbd"
STATE_LINE_COLOR: str = "#4d4d4d"
MAP_DPI: int = 300                 # tract maps: fine coastal tracts stay legible in print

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
    dg = E11.diagnostics(res, d, "zero_policy", LOGIT_X, "binomial", g)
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
def overview_figure_name(kind: str, v: OverviewVersion) -> str:
    """The PNG name of overview figure *kind* in Version *v*."""
    return f"sq3_{kind}_{v.key}_{YEAR}.png"


def _ring_area(ring: list) -> float:
    """The unsigned shoelace area of a (lon, lat) ring, in square degrees: only
    used to order tracts by size."""
    r = np.asarray(ring, dtype=float)
    return float(abs(np.sum(r[:-1, 0] * r[1:, 1] - r[1:, 0] * r[:-1, 1])) / 2.0)


def overview_geometry(shp_path: str, states_path: str, crosswalk_path: str,
                      ct_relationship_path: str) -> tuple[list, list]:
    """The contiguous-US tracts and state outlines, projected once for all maps.

    Tracts come through 13's shapefile reader and Albers projection; their
    GEOIDs get the Connecticut rename, because the 2020 shapefile carries the
    legacy CT codes and the ACS 2024 tracts the planning-region ones. Larger
    tracts come first: the maps fill every ring, a hole included, so a tract
    inside another tract's hole (642 in the 2020 file) stays visible only when
    drawn after it, and it is always the smaller one. Returns
    ([(fips11, [ring array, ...]), ...], [state ring array, ...])."""
    _bbox, shapes = E13._read_tract_shapes(shp_path)
    keys, _ = core_geo.harmonize_ct_tracts(pd.Series([g for g, _r in shapes]),
                                           crosswalk_path, ct_relationship_path)
    tracts, size = [], []
    for (g, rings), key in zip(shapes, pd.Series(keys).tolist(), strict=True):
        if core_geo.parent_geoid(g, "state") in E13._NONCONTIG_FIPS:
            continue
        tracts.append((key, [np.column_stack(E13._albers([p[0] for p in r], [p[1] for p in r]))
                             for r in rings]))
        size.append(max((_ring_area(r) for r in rings), default=0.0))
    order = sorted(range(len(tracts)), key=lambda i: -size[i])
    tracts = [tracts[i] for i in order]
    states = []
    for feat in E13._load_json(states_path)["features"]:
        if str(feat.get("id")) in E13._NONCONTIG_FIPS:
            continue
        for ring in E13._exterior_rings(feat["geometry"]):
            states.append(np.column_stack(E13._albers([p[0] for p in ring],
                                                      [p[1] for p in ring])))
    return tracts, states


def draw_class_map(geometry: tuple[list, list], classes: dict[str, int],
                   colors: tuple, labels: tuple[str, ...], legend_title: str,
                   path: str, *, no_policy: bool = True,
                   outside: str = "outside the tract universe",
                   outside_hatched: bool = True) -> None:
    """One national tract map in fixed classes, without title or footnote (thesis
    convention of 20 October 2026: the caption carries both).

    *classes* maps fips11 to a class index into *colors* and *labels*;
    NO_POLICY_CLASS is grey and gets the legend entry "no policy" when
    *no_policy* is set. A tract without an entry, or with NO_ESTIMATE_CLASS, is
    white: hatched when *outside_hatched* (few such tracts), plain otherwise
    (most tracts, as on a map of a subsample), with *outside* as its legend
    entry. *path* is the PNG written. Returns nothing."""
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
    hatch = NO_DATA_HATCH if outside_hatched else None
    fig, ax = plt.subplots(figsize=(12.5, 8.0))
    # an edge in the fill colour closes the white seams between neighbours
    ax.add_collection(PolyCollection(polys, facecolors=faces, edgecolors=faces,
                                     linewidths=0.15))
    ax.add_collection(PolyCollection(blank, facecolors=NO_DATA_COLOR, edgecolors=HATCH_COLOR,
                                     linewidths=0.0, hatch=hatch))
    for ring in states:
        ax.plot(ring[:, 0], ring[:, 1], color=STATE_LINE_COLOR, lw=0.35, zorder=3)
    ax.autoscale_view()
    ax.set_aspect("equal")
    ax.axis("off")
    handles = [mpatches.Patch(facecolor=c, edgecolor="#9e9e9e", lw=0.4, label=lab)
               for c, lab in zip(colors, labels, strict=True)]
    if no_policy:
        handles.append(mpatches.Patch(facecolor=NO_POLICY_COLOR, edgecolor="#9e9e9e",
                                      lw=0.4, label=GL.label("presence_none")))
    handles.append(mpatches.Patch(facecolor=NO_DATA_COLOR, edgecolor=HATCH_COLOR, lw=0.4,
                                  hatch=hatch, label=outside))
    ax.legend(handles=handles, title=legend_title, loc="lower left", frameon=False,
              fontsize=GL.STYLE_LEGEND, title_fontsize=GL.STYLE_LEGEND)
    fig.tight_layout()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=MAP_DPI, bbox_inches="tight")
    plt.close(fig)


def draw_presence_map(geometry: tuple[list, list], o: pd.DataFrame, v: OverviewVersion,
                      path: str) -> None:
    """Figure 4 of the thesis for Version *v*: the policy-density map, without
    title or footnote; the numbers a caption needs are in
    sq3_overview_summary.csv. *path* is the PNG written."""
    keys = o["fips11"].tolist()
    draw_class_map(
        geometry, dict(zip(keys, density_class(o, v).tolist(), strict=True)),
        DENSITY_COLORS, DENSITY_LABELS, f"Policies per 1,000 {v.units_text}", path)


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
    # The one figure of the thesis (CL-5.2): Figure 4, the policy-density map
    # of the analysis universe.
    universe = next(v for v in OVERVIEW_VERSIONS if v.key == "universe")
    geometry = overview_geometry(ov_paths["shp"], ov_paths["states"], crosswalk, ct_rel)
    fig_paths = [os.path.join(figures_dir, overview_figure_name("map_presence", universe))]
    draw_presence_map(geometry, o, universe, fig_paths[0])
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
