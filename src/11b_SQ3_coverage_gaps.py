"""11b_SQ3_coverage_gaps.py - SQ3 addendum: tracts without a policy; state risk vs uptake

PURPOSE   Two descriptive questions, answered only from files the pipeline
          already builds. Nothing here enters an SQ3 verdict, and the logit
          makes no causal claim: it describes which tract characteristics go
          together with holding no policy.
            Q1  Which census tracts hold no NFIP policy, and what characterises
                them?
            Q2  Which states combine high flood risk with few policies?
INPUTS    data/processed/acs_analysis_<year>.parquet  <- 06
          data/processed/acs_race_<year>.parquet  <- 04b
          data/processed/nfip_sfh_analysis.parquet  <- 03
          data/processed/nri_flood_index_state.parquet  <- 08
          data/processed/nri_flood_index_tract.parquet  <- 08
          data/raw/acs22_cousub22_tract22_st09.txt  <- raw download
          data/raw/tab20_tract20_tract10_natl.txt  <- raw download
OUTPUTS   output/figures/sq3/sq3_state_risk_vs_uptake.png
          output/figures/sq3/sq3_zero_policy_profile.png
          output/figures/sq3/sq3_zero_policy_profile_common.png
          output/tables/sq3/primary/sq3_coverage_gaps_manifest.json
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
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core_geo  # noqa: E402
import core_io  # noqa: E402
import labels as GL  # noqa: E402

SCRIPT = "11b_SQ3_coverage_gaps.py"
BASE_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR is
# set, in which case data/processed, output/tables and
# output/logs move under the pass tree (core_io.run_root).
RUN_ROOT: str = core_io.run_root()

# 11's model, sample and diagnostics code, so both stages fit the same way.
E11 = core_io.load_sibling("11_SQ3_equity.py", "_sq3_equity_for_coverage_gaps")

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


# ===========================================================================
# THE RESCUE-CODE SUCCESSORS
# ===========================================================================
def rescue_successors(rel: pd.DataFrame, codes_with_policies: set[str]) -> set[str]:
    """2020 tracts paired with a RETIRED 2010 code that carries policies.

    *rel* has GEOID_TRACT_10 and GEOID_TRACT_20 (Connecticut already renamed).
    A 2010 code is retired when it is not also a 2020 code.
    """
    codes20 = set(rel["GEOID_TRACT_20"])
    retired = set(rel["GEOID_TRACT_10"]) - codes20
    carrying = retired & set(codes_with_policies)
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
    the manifest. Returns 0."""
    # PASS-1 (R3): outside the 2024->2025 pass.
    core_io.utf8_console()      # F-48: UTF-8 console, whatever the caller set
    core_io.require_primary_run("11b_SQ3_coverage_gaps")
    import duckdb

    import sq2_core

    started = time.time()
    git = core_io.require_clean_working_tree(BASE_DIR, allow_dirty, SCRIPT)
    m07 = core_io.load_sibling("07_acs_nfip_match.py", "_acs_nfip_match_for_coverage_gaps")
    crosswalk = os.path.join(BASE_DIR, RAW_DIR, m07.CROSSWALK_FILENAME)
    ct_rel = os.path.join(BASE_DIR, RAW_DIR, m07.CT_RELATIONSHIP_FILENAME)
    paths = {k: os.path.join(RUN_ROOT, v) for k, v in (
        ("nfip", IN_NFIP), ("acs", IN_ACS), ("race", IN_RACE),
        ("nri_tract", IN_NRI_TRACT), ("nri_state", IN_NRI_STATE))}

    con = duckdb.connect()
    counts, ct_report = sq2_core.aggregate_outcome_year_ct_harmonised(
        con, paths["nfip"], YEAR, False, crosswalk, ct_rel, context=SCRIPT)
    counts = counts[["fips11", "n_policies"]]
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

    tables_dir = os.path.join(RUN_ROOT, OUT_TABLES)
    figures_dir = os.path.join(BASE_DIR, OUT_FIGURES)
    written: list[str] = []
    for frame, name in ((cnt, OUT_COUNTS), (prof, OUT_PROFILE), (logit, OUT_LOGIT),
                        (states, OUT_STATE)):
        core_io.write_table(frame, tables_dir, name, written, BASE_DIR)
    fig_paths = [os.path.join(figures_dir, FIG_PROFILE), os.path.join(figures_dir, FIG_STATE),
                 os.path.join(figures_dir, FIG_PROFILE_COMMON)]
    draw_profile(prof, int(us["n_zero_excl_successor"]), n_pos,
                 int(us["n_rescue_successor"]), fig_paths[0])
    draw_states(states, fig_paths[1])
    draw_profile(prof, int(us["n_zero_excl_successor"]), n_pos,
                 int(us["n_rescue_successor"]), fig_paths[2], common_axis=True)
    written += [core_io.project_relative(p, BASE_DIR) for p in fig_paths]

    manifest = core_io.stage_manifest(
        analysis="SQ3 addendum: tracts without a policy; state risk vs uptake",
        script=SCRIPT, base_dir=BASE_DIR,
        input_paths=[*paths.values(), crosswalk, ct_rel], outputs=written,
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
