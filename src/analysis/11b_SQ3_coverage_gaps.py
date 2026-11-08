"""Describe tracts without an NFIP policy and state flood risk against uptake.

The SQ3 addendum answers three descriptive questions from files the
pipeline already builds: which census tracts hold no NFIP policy and what
characterises them (Q1), which states combine high flood risk with few
policies (Q2), and where the policies are, for the Section 4.1 overview
and Figure 4 (Q3). Nothing here enters an SQ3 verdict, and the Q1 logit
makes no causal claim; it describes which tract characteristics go
together with holding no policy.

Notes
-----
Run::

    python src/analysis/11b_SQ3_coverage_gaps.py [--allow-dirty]

Run after 03, 04b, 06 and 08, on the primary run only. On a dirty working
tree it warns, and the manifest records the commit and the changed files.

The policy count is the in-force single-family policies at the 31 December
2024 snapshot (config.IN_FORCE_SNAPSHOT_MONTH_DAY, cancelled policies
excluded per config.EXCLUDE_CANCELLED_AT_SNAPSHOT) per tract code, from
sq2_core.aggregate_outcome_year_ct_harmonised; no in-force condition is
written here. That function renames Connecticut's legacy tract codes to
the planning-region codes of ACS 2024, without which every Connecticut
tract would look empty. The Q1 universe is every tract of
acs_analysis_2024 with owner_occupied > 0 (B25003_002E), so tracts with a
suppressed median income are not in it. 11_SQ3_equity's H4a uses the same
count on the same universe and excludes the same rescue successors; its
fitted n is smaller only by the complete-case rule of its controls.

The stage fits and diagnoses with 11_SQ3_equity's own code, loaded through
core_io.load_sibling, so the six diagnostics come out in 11's format; 11
loads this module for rescue_successors. Population density is not a
regressor, because the NRI tract file has no area column. draw_class_map is also 11c's map
function.

Inputs:

data/processed/acs_analysis_<year>.parquet
    From 06.
data/processed/acs_race_<year>.parquet
    From 04b.
data/processed/nfip_sfh_analysis.parquet
    From 03.
data/processed/nri_flood_index_state.parquet
    From 08.
data/processed/nri_flood_index_tract.parquet
    From 08.
data/raw/FimaNfipPoliciesV2.parquet
    Raw download.
data/raw/acs22_cousub22_tract22_st09.txt
    Raw download.
data/raw/geo/us_tracts/cb_<year>_us_tract_500k.shp
    Raw download.
data/raw/tab20_tract20_tract10_natl.txt
    Raw download.
data/raw/us-states.geojson
    Raw download.

Outputs:

output/figures/sq3/sq3_map_presence_universe_<year>.png
output/tables/sq3/primary/sq3_coverage_gaps_manifest.json
output/tables/sq3/primary/sq3_overview_summary.csv
output/tables/sq3/primary/sq3_state_risk_vs_uptake.csv
output/tables/sq3/primary/sq3_zero_policy_counts.csv
output/tables/sq3/primary/sq3_zero_policy_logit.csv
output/tables/sq3/primary/sq3_zero_policy_profile.csv

The map is Figure 4 of the thesis. Tables and manifest go under the run
root, the figure under the repository's output/figures/.
"""
from __future__ import annotations

import sys  # noqa: E402
from pathlib import Path  # noqa: E402

# The repository root holds config.py; src/lib holds the shared modules and
# the other src/ folders hold the stages that load each other.
REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO_ROOT)] + [str(REPO_ROOT / "src" / folder) for folder in
                                   ("lib", "preprocessing", "analysis", "figures",
                                    "validation")]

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

import core_geo  # noqa: E402
import core_io  # noqa: E402
import core_stats  # noqa: E402
import labels as GL  # noqa: E402

SCRIPT = "11b_SQ3_coverage_gaps.py"
BASE_DIR: str = os.fspath(REPO_ROOT)
# Data and output root. It equals BASE_DIR unless FIA_PAIR is set; then
# data/processed, output/tables and output/logs move under the pass tree
# (core_io.run_root).
RUN_ROOT: str = core_io.run_root()

# 11's model, sample and diagnostics code, so both stages fit the same way.
E11 = core_io.load_sibling("11_SQ3_equity.py", "_sq3_equity_for_coverage_gaps")
# 07, for its checked in-force wrapper (the Q3 all-policies count is this stage's
# one in-force SQL site), its relationship-file names and its CT rename inputs.
_MATCH = core_io.load_sibling("07_acs_nfip_match.py", "_acs_nfip_match_for_coverage_gaps")
_in_force_sql = _MATCH.in_force_sql_checked
# 13, for its tract-shapefile reader, projection and state outlines. 13 draws
# no map itself; it keeps these helpers for this stage (13 reads no file on
# import).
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
#: carries no unit.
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
LOGIT_X: tuple[str, ...] = ("poverty_rate", "log_income", "black_nh_share",
                            "hispanic_share", "log1p_eal_per_owner_unit",
                            "owner_share", "log_occupied_units")

# The scale of each average marginal effect in column ame: the change in the
# probability (0-1) that a tract holds no policy, per one-unit change of the
# regressor. A share runs from 0 to 1, so one unit is 100 percentage points; a
# logged regressor changes by one log point (a factor of about 2.7).
_PER_SHARE: str = "probability (0-1) per +1.0 of the share (+100 pp)"
AME_UNIT: dict[str, str] = {
    "poverty_rate": _PER_SHARE,
    "black_nh_share": _PER_SHARE,
    "hispanic_share": _PER_SHARE,
    "owner_share": _PER_SHARE,
    "log_income": "probability (0-1) per +1 log point of median household income",
    "log1p_eal_per_owner_unit": "probability (0-1) per +1 log point of (1 + EAL per owner unit)",
    "log_occupied_units": "probability (0-1) per +1 log point of occupied housing units",
}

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
    "coef", "se", "z", "p_two_sided", "odds_ratio", "ame", "ame_unit", "n", "n_counties",
    "pseudo_r2_mcfadden", "n_eal_zero", "r2", "deviance", "dispersion",
    "resid_share_top1", "resid_share_top10", "resid_share_top100", "cooks_max",
    "cooks_n_above_4n", "form_test", "form_stat", "form_p", "vif_max",
    "calibration_max_rel_gap", "diag_failures")

# ---------------------------------------------------------------------------
# Q3 - THE 4.1 OVERVIEW
# ---------------------------------------------------------------------------
#: The raw OpenFEMA extract (15_nfip_long_run_policy_count's RAW_RELPATH); the
#: all-policies version counts from it.
RAW_NFIP = os.path.join("data", "raw", "FimaNfipPoliciesV2.parquet")
US_TRACT_SHP = os.path.join("data", "raw", "geo", "us_tracts", "cb_2020_us_tract_500k.shp")
US_STATES_GEOJSON = os.path.join("data", "raw", "us-states.geojson")
OUT_OVERVIEW_SUMMARY = "sq3_overview_summary.csv"

#: How the all-policies version counts a raw record: "policyCount" (insured units,
#: the unit of FEMA's policies-in-force series and of stage 15, so a condominium
#: master policy counts once per unit it insures) or "rows" (once per record).
ALL_POLICIES_COUNT: str = "policyCount"
_COUNT_SQL: dict[str, str] = {"policyCount": "COALESCE(policyCount, 0)", "rows": "1"}


class OverviewVersion(NamedTuple):
    """One version of the overview: which policies, set against which units.

    The two versions in OVERVIEW_VERSIONS differ only in these choices.
    "universe" sets the Q1 count (the analysis universe of Section 3.2.1)
    against owner-occupied units (B25003_002E). "all_policies" sets every
    NFIP record of the raw extract in force at the snapshot, with no other
    filter, against occupied units (B25003_001E). Both use the Q1 tract
    universe and codes; policies under any other code are not placed but
    are counted in sq3_overview_summary.csv.

    Attributes
    ----------
    key : str
        File-name part.
    policies : str
        Tract-frame column with the policies in force.
    units : str
        Tract-frame column with the units the policies are set against.
    units_text : str
        The units, for the map's legend title.
    """
    key: str
    policies: str
    units: str
    units_text: str


OVERVIEW_VERSIONS: tuple[OverviewVersion, ...] = (
    OverviewVersion("universe", "n_policies", "owner_occupied",
                    "owner-occupied housing units"),
    OverviewVersion("all_policies", "n_policies_all", "tenure_total",
                    "occupied housing units"),
)

#: Class bounds; a class includes its lower bound (np.digitize, right=False).
DENSITY_BREAKS: tuple[float, ...] = (1.0, 5.0, 20.0, 100.0)       # per 1,000 units
DENSITY_LABELS: tuple[str, ...] = ("< 1", "1–5", "5–20", "20–100", "≥ 100")
# Sequential single-hue ramp (ColorBrewer Blues, five steps).
DENSITY_COLORS: tuple[str, ...] = ("#deebf7", "#9ecae1", "#6baed6", "#3182bd", "#08519c")
NO_POLICY_CLASS: int = -1
NO_ESTIMATE_CLASS: int = -2
NO_POLICY_COLOR: str = "#bdbdbd"
NO_DATA_COLOR: str = "#ffffff"
NO_DATA_HATCH: str = "////"
HATCH_COLOR: str = "#bdbdbd"
STATE_LINE_COLOR: str = "#4d4d4d"
MAP_DPI: int = 600                 # tract maps at text width: fine coastal tracts stay legible
#: Height of the legend band below every tract map (inches): a title and up to
#: three rows of entries at STYLE_LEGEND.
MAP_LEGEND_BAND_IN: float = 0.85
#: Margin around the state outlines, as a share of their width.
MAP_FRAME_PAD: float = 0.005

SUMMARY_COLUMNS: tuple[str, ...] = ("version", "metric", "value")


# ===========================================================================
# THE RESCUE-CODE SUCCESSORS
# ===========================================================================
def retired_codes(rel: pd.DataFrame) -> set[str]:
    """Return the retired 2010 tract codes: those that are not 2020 codes.

    Parameters
    ----------
    rel : pandas.DataFrame
        Relationship file with GEOID_TRACT_10 and GEOID_TRACT_20.

    Returns
    -------
    set of str
        Retired 2010 codes.
    """
    return set(rel["GEOID_TRACT_10"]) - set(rel["GEOID_TRACT_20"])


def rescue_successors(rel: pd.DataFrame, codes_with_policies: set[str]) -> set[str]:
    """Return the 2020 tracts paired with a retired 2010 code that has policies.

    A 2020 tract whose policies are still recorded under a retired 2010 code
    looks empty; these successors identify such tracts. The stage counts
    the zero-policy successors in the n_rescue_successor column of
    sq3_zero_policy_counts.csv and leaves them out of the profile and the
    logit.

    Parameters
    ----------
    rel : pandas.DataFrame
        Relationship file (data/raw/tab20_tract20_tract10_natl.txt, as 07
        reads it) with GEOID_TRACT_10 and GEOID_TRACT_20, Connecticut
        already renamed.
    codes_with_policies : set of str
        Tract codes that carry at least one in-force policy.

    Returns
    -------
    set of str
        GEOID_TRACT_20 codes paired with a retired code in
        `codes_with_policies`.
    """
    carrying = retired_codes(rel) & set(codes_with_policies)
    return set(rel.loc[rel["GEOID_TRACT_10"].isin(carrying), "GEOID_TRACT_20"])


# ===========================================================================
# Q1 - THE TRACT FRAME AND ITS TABLES
# ===========================================================================
def build_tract_frame(acs: pd.DataFrame, race: pd.DataFrame, nri: pd.DataFrame,
                      counts: pd.DataFrame, successors: set[str]) -> pd.DataFrame:
    """Build one row per universe tract with its count, flags and variables.

    Parameters
    ----------
    acs : pandas.DataFrame
        ACS tract variables; the universe is owner_occupied > 0.
    race : pandas.DataFrame
        Race and ethnicity shares from acs_race_2024.
    nri : pandas.DataFrame
        Tract FLOOD_EALT, Connecticut-renamed.
    counts : pandas.DataFrame
        2024 policies per tract code (fips11, n_policies).
    successors : set of str
        Rescue-successor codes.

    Returns
    -------
    pandas.DataFrame
        The tract frame with n_policies, zero_policy, rescue_successor and
        the derived profile and logit columns.

    Notes
    -----
    FLOOD_EALT is the FEMA National Risk Index expected annual loss from
    coastal plus inland flooding (CFLD_EALT + IFLD_EALT), USD per year,
    built by 08_NRI.py. It covers buildings, population (as a monetary
    equivalent) and agriculture, so per owner-occupied unit it is a scale
    measure of exposure, not a household's expected loss. A tract without
    an NRI row keeps a missing EAL and drops out of the logit.
    """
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
    """Count universe, zero-policy and rescue-successor tracts.

    Parameters
    ----------
    t : pandas.DataFrame
        Tract frame from `build_tract_frame`.

    Returns
    -------
    pandas.DataFrame
        The US row first, then one row per state.
    """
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
    """Split the tracts without rescue successors into the profile groups."""
    kept =t[~t["rescue_successor"]]
    return {"zero": kept[kept["zero_policy"] == 1],
            "positive": kept[kept["n_policies"] > 0],
            "1-9": kept[(kept["n_policies"] > 0) & (kept["n_policies"] <= LOW_POLICY_MAX)]}


def profile_table(t: pd.DataFrame) -> pd.DataFrame:
    """Profile each variable by group: mean with 95 % CI and median.

    Parameters
    ----------
    t : pandas.DataFrame
        Tract frame; infinite and missing values are dropped per variable.

    Returns
    -------
    pandas.DataFrame
        One row per variable and group; the CI is the normal interval of
        the mean.
    """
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
    """Fit the zero-policy logit with odds ratios, AMEs and 11's diagnostics.

    Parameters
    ----------
    t : pandas.DataFrame
        Tract frame; rescue successors are left out of the fit.

    Returns
    -------
    table : pandas.DataFrame
        Term rows and one model row; empty when the logit cannot be
        estimated.
    reason : str or None
        Why the logit was not estimated, else None.

    Notes
    -----
    One GLM Binomial (logit), y = zero-policy tract, cluster-robust on
    county. FLOOD_EALT has an exact-zero mass, so the risk regressor is
    log(1 + EAL per owner-occupied unit); zero-EAL tracts stay in, and
    n_eal_zero counts them. The logit keeps black_nh_share and
    hispanic_share only, by the author's choice (CL-3.16 in
    docs/decisions_sq1.md); the profile shows all five race shares.
    """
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
            r["ame_unit"] = AME_UNIT[r["term"]]
        else:
            r["odds_ratio"] = float(np.exp(r["coef"])) if r["term"] == "const" else np.nan
            r["ame"] = np.nan
            r["ame_unit"] = ""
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
    """Compute uptake and flood risk per state, with ranks and a flag.

    Parameters
    ----------
    counts : pandas.DataFrame
        2024 policies per tract code, including tracts outside the ACS
        universe.
    acs : pandas.DataFrame
        ACS tract variables, summed to owner-occupied units per state.
    nri_state : pandas.DataFrame
        08's state flood index with FLOOD_EALT.

    Returns
    -------
    pandas.DataFrame
        One row per state, sorted by abbreviation. Uptake is policies per
        1,000 owner-occupied units, risk is FLOOD_EALT per owner-occupied
        unit (USD per year), ranks are 1 = highest, and
        high_risk_low_uptake marks risk above and uptake below the state
        medians.

    Notes
    -----
    08's state file has no building value, so EAL as a share of building
    value is omitted.
    """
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
    """Count every raw NFIP record in force at the snapshot, per tract code.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        DuckDB connection.
    raw_path : str
        Raw OpenFEMA extract.
    year : int
        Snapshot year.
    crosswalk_path : str
        Census 2020-to-2010 tract relationship file.
    ct_relationship_path : str
        Census 2022 Connecticut relationship file.

    Returns
    -------
    counts : pandas.DataFrame
        One row per code with fips11, n_policies_all and n_sfha_all.
    totals : dict
        National totals, the records without a tract code and the
        Connecticut report.

    Notes
    -----
    The in-force condition is 07's, through the checked wrapper, and
    nothing else is asked of a record: every occupancy type, rental,
    condominium and non-residential policy counts, each as
    ALL_POLICIES_COUNT says. Records without a tract code enter the totals
    only. Codes are padded and Connecticut-renamed like the universe count,
    and codes that padding makes duplicates are summed.
    """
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


def overview_frame(t: pd.DataFrame, counts_all: pd.DataFrame) -> pd.DataFrame:
    """Add the all-policies count to the Q1 tract frame.

    Parameters
    ----------
    t : pandas.DataFrame
        Q1 tract frame from `build_tract_frame`.
    counts_all : pandas.DataFrame
        Table from `count_all_policies`.

    Returns
    -------
    pandas.DataFrame
        `t` with n_policies_all (0 where no record); no tract is added or
        dropped.
    """
    b = counts_all[["fips11", "n_policies_all"]]
    o = t.merge(b, on="fips11", how="left", validate="one_to_one")
    o["n_policies_all"] = o["n_policies_all"].fillna(0).astype("int64")
    return o


def density_class(o: pd.DataFrame, v: OverviewVersion) -> np.ndarray:
    """Classify each tract's policies per 1,000 units over DENSITY_BREAKS.

    Parameters
    ----------
    o : pandas.DataFrame
        Overview frame.
    v : OverviewVersion
        Version whose policies and units are used.

    Returns
    -------
    numpy.ndarray
        Class index per tract (0 = lowest), NO_POLICY_CLASS where the tract
        holds no policy.
    """
    pol = o[v.policies].to_numpy(dtype=float)
    dens = 1000.0 * pol / o[v.units].to_numpy(dtype=float)
    cls = np.digitize(dens, DENSITY_BREAKS)
    cls[pol == 0] = NO_POLICY_CLASS
    return cls


def _weighted_median(values: Any, weights: Any) -> float:
    """Return the weighted median over finite values with positive weight."""
    v = np.asarray(values, dtype=float)
    w = np.asarray(weights, dtype=float)
    ok = np.isfinite(v) & np.isfinite(w) & (w > 0)
    if not ok.any():
        return float("nan")
    return float(core_stats.weighted_quantiles(v[ok], w[ok], [50])[0])


def overview_counts(o: pd.DataFrame, v: OverviewVersion, codes: pd.DataFrame,
                    retired: set[str], successors: set[str]) -> dict[str, float]:
    """Compute the numbers that one version's figure and text state.

    Parameters
    ----------
    o : pandas.DataFrame
        Overview frame.
    v : OverviewVersion
        Version.
    codes : pandas.DataFrame
        The version's policies per tract code, all codes (fips11,
        v.policies, n_sfha).
    retired : set of str
        Retired 2010 codes.
    successors : set of str
        The version's rescue successors.

    Returns
    -------
    dict of str to float
        Policy totals by where they are placed, tract counts, the tracts
        and policies outside the contiguous US, the SFHA share, the median
        density and the policy- and unit-weighted median incomes.
    """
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
    """Turn the overview numbers into long rows.

    Parameters
    ----------
    counts : dict
        Version key to the dict from `overview_counts`.

    Returns
    -------
    pandas.DataFrame
        One row per version and metric: version, metric, value.
    """
    rows = [{"version": k, "metric": m, "value": val}
            for k, c in counts.items() for m, val in c.items()]
    return pd.DataFrame(rows, columns=list(SUMMARY_COLUMNS))


# ===========================================================================
# FIGURES
# ===========================================================================
def overview_figure_name(kind: str, v: OverviewVersion) -> str:
    """Return the PNG name of an overview figure.

    Parameters
    ----------
    kind : str
        Figure kind, e.g. "map_presence".
    v : OverviewVersion
        Version.

    Returns
    -------
    str
        The name sq3_<kind>_<version key>_<YEAR>.png.
    """
    return f"sq3_{kind}_{v.key}_{YEAR}.png"


def _ring_area(ring: list) -> float:
    """Return the unsigned shoelace area of a (lon, lat) ring."""
    r = np.asarray(ring, dtype=float)
    return float(abs(np.sum(r[:-1, 0] * r[1:, 1] - r[1:, 0] * r[:-1, 1])) / 2.0)


def overview_geometry(shp_path: str, states_path: str, crosswalk_path: str,
                      ct_relationship_path: str) -> tuple[list, list]:
    """Read and project the contiguous-US tracts and state outlines once.

    Parameters
    ----------
    shp_path : str
        Census 2020 tract shapefile.
    states_path : str
        State outlines as GeoJSON.
    crosswalk_path : str
        Census 2020-to-2010 tract relationship file.
    ct_relationship_path : str
        Census 2022 Connecticut relationship file.

    Returns
    -------
    tracts : list of tuple
        (fips11, list of projected ring arrays) per tract, largest first.
    states : list of numpy.ndarray
        Projected exterior rings of the states.

    Notes
    -----
    Tracts come through 13's shapefile reader and Albers projection. Their
    GEOIDs get the Connecticut rename, because the 2020 shapefile carries
    the legacy codes and the ACS 2024 tracts the planning-region ones. The
    maps fill every ring, a hole included, so a tract inside another
    tract's hole (642 in the 2020 file) is visible only when drawn after
    it; larger tracts therefore come first.
    """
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
    """Draw one national tract map in fixed classes.

    The map has no title or footnote; the thesis caption carries both.

    Parameters
    ----------
    geometry : tuple of list
        (tracts, states) from `overview_geometry`.
    classes : dict of str to int
        Map from fips11 to a class index into `colors` and `labels`, or to
        NO_POLICY_CLASS (grey) or NO_ESTIMATE_CLASS.
    colors : tuple
        Fill colour per class.
    labels : tuple of str
        Legend label per class.
    legend_title : str
        Legend title.
    path : str
        PNG to write.
    no_policy : bool, default True
        Add the legend entry for NO_POLICY_CLASS.
    outside : str, default "outside the tract universe"
        Legend entry of the white tracts: those without an entry or with
        NO_ESTIMATE_CLASS.
    outside_hatched : bool, default True
        Hatch the white tracts; suits few such tracts, while plain white
        suits a map of a subsample.
    """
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
    # One fixed layout for every map: the frame is the extent of the state
    # outlines, the figure is the text width, and the legend has a band of
    # fixed height below the map. A legend's width therefore never changes
    # the size of the map, and the three maps of the thesis print alike.
    pts = np.vstack(states)
    x0, y0 = pts.min(axis=0)
    x1, y1 = pts.max(axis=0)
    pad = MAP_FRAME_PAD * (x1 - x0)
    x0, x1, y0, y1 = x0 - pad, x1 + pad, y0 - pad, y1 + pad
    map_h = GL.PRINT_WIDTH_IN * (y1 - y0) / (x1 - x0)
    fig_h = map_h + MAP_LEGEND_BAND_IN
    fig = plt.figure(figsize=(GL.PRINT_WIDTH_IN, fig_h))
    ax = fig.add_axes((0.0, MAP_LEGEND_BAND_IN / fig_h, 1.0, map_h / fig_h))
    # an edge in the fill colour closes the white seams between neighbours
    ax.add_collection(PolyCollection(polys, facecolors=faces, edgecolors=faces,
                                     linewidths=0.15))
    ax.add_collection(PolyCollection(blank, facecolors=NO_DATA_COLOR, edgecolors=HATCH_COLOR,
                                     linewidths=0.0, hatch=hatch))
    for ring in states:
        ax.plot(ring[:, 0], ring[:, 1], color=STATE_LINE_COLOR, lw=0.35, zorder=3)
    ax.set_xlim(x0, x1)
    ax.set_ylim(y0, y1)
    ax.set_aspect("equal")
    ax.axis("off")
    handles = [mpatches.Patch(facecolor=c, edgecolor="#9e9e9e", lw=0.4, label=lab)
               for c, lab in zip(colors, labels, strict=True)]
    if no_policy:
        handles.append(mpatches.Patch(facecolor=NO_POLICY_COLOR, edgecolor="#9e9e9e",
                                      lw=0.4, label=GL.label("presence_none")))
    handles.append(mpatches.Patch(facecolor=NO_DATA_COLOR, edgecolor=HATCH_COLOR, lw=0.4,
                                  hatch=hatch, label=outside))
    # below the map: at the text width a legend inside covers the Southwest
    fig.legend(handles=handles, title=legend_title, loc="upper center",
               bbox_to_anchor=(0.5, MAP_LEGEND_BAND_IN / fig_h), ncol=3, frameon=False,
               fontsize=GL.STYLE_LEGEND, title_fontsize=GL.STYLE_LEGEND)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=MAP_DPI)
    plt.close(fig)


def draw_presence_map(geometry: tuple[list, list], o: pd.DataFrame, v: OverviewVersion,
                      path: str) -> None:
    """Draw the policy-density map, Figure 4 of the thesis for "universe".

    Parameters
    ----------
    geometry : tuple of list
        (tracts, states) from `overview_geometry`.
    o : pandas.DataFrame
        Overview frame.
    v : OverviewVersion
        Version.
    path : str
        PNG to write.

    Notes
    -----
    Policies per 1,000 units in the fixed classes DENSITY_BREAKS, for the
    contiguous US only. Tracts without a
    policy, rescue successors included, are grey; tracts outside the
    universe are hatched white. The numbers a caption needs, for both
    versions, are in sq3_overview_summary.csv.
    """
    keys = o["fips11"].tolist()
    draw_class_map(
        geometry, dict(zip(keys, density_class(o, v).tolist(), strict=True)),
        DENSITY_COLORS, DENSITY_LABELS, f"Policies per 1,000 {v.units_text}", path)


# ===========================================================================
def _read_relationship(path: str, ct_relationship_path: str) -> pd.DataFrame:
    """Read the 2020-2010 relationship file and rename Connecticut, as 07 does."""
    rel = pd.read_csv(path, sep="|", dtype=str, encoding="utf-8-sig",
                      usecols=["GEOID_TRACT_10", "GEOID_TRACT_20"])
    rel["GEOID_TRACT_10"] = rel["GEOID_TRACT_10"].str.zfill(11)
    rel["GEOID_TRACT_20"] = rel["GEOID_TRACT_20"].str.zfill(11)
    rel["GEOID_TRACT_20"], _ = core_geo.harmonize_ct_tracts(
        rel["GEOID_TRACT_20"], path, ct_relationship_path)
    return rel


def main(allow_dirty: bool = False) -> int:
    """Run the SQ3 addendum and write its tables, figure and manifest.

    Parameters
    ----------
    allow_dirty : bool, default False
        Mark the run as deliberately dirty in the manifest; the run is not refused.

    Returns
    -------
    int
        0.

    Notes
    -----
    The function counts the 2024 policies per tract, flags the rescue
    successors, and writes the zero-policy counts, profile and logit, the
    state table and the overview summary (both versions) under
    output/tables/sq3/primary/, then Figure 4 (the universe version) under
    output/figures/sq3/ and the manifest.
    """
    # Primary run only; the 2024->2025 pass refuses this stage.
    core_io.utf8_console()      # UTF-8 console, whatever the caller set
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
    # include_controls=True adds sfha_share and prefirm_share; only sfha_share
    # (Q3's SFHA share) is used. n_policies is the same count either way.
    counts_full, ct_report = sq2_core.aggregate_outcome_year_ct_harmonised(
        con, paths["nfip"], YEAR, True, crosswalk, ct_rel)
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
    o = overview_frame(t, counts_all)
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
                        (states, OUT_STATE), (ov_summary, OUT_OVERVIEW_SUMMARY)):
        core_io.write_table(frame, tables_dir, name, written, BASE_DIR)
    # Figure 4 of the thesis: the policy-density map of the analysis universe.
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
                    help="mark the run as deliberately dirty in the manifest; the "
                         "run is not refused. Results from such a run correspond to no "
                         "commit and must not be cited as reproducible from one.")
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
