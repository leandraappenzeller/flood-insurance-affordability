"""Fit the SQ3 equity models H4-H7 and write their tables and figures.

SQ3 asks how observed NFIP protection is distributed and changing across
socioeconomic and racial-ethnic lines, and how far tract-level
affordability measures hide within-tract burden. The stage fits standard
statsmodels models only: one call per outcome type, cluster-robust on the
five-digit county FIPS, with the same six diagnostics for every model. It
writes the coefficient, diagnostic, marginal-effect, verdict, sample and
misclassification tables and two figures.

Notes
-----
Run::

    python src/11_SQ3_equity.py [--allow-dirty] [--force]

Run after 07b, 08, 09 and 10_SQ2_indicators. The stage refuses a dirty
working tree unless --allow-dirty and a stale input unless --force, and
the manifest records either override. In a pass (FIA_PAIR set) it fits
only the change models H5a-d and EXIT; the levels stay the primary run's
2024.

The level models (H4, H6, H7) run on the tract table, the change models
(H5, EXIT) on 07b's merged tract units, because FEMA's re-geocoding
between the snapshots would otherwise read as exit at the old code and
gain at the new ones. H4b-d and H6b-d are conditional on observed
policies, and H4a says poverty predicts that selection, so the estimand
is conditional by construction. Section 3 states the models, samples,
controls and the verdict rule.

11b, 11c and the tests load this module through core_io.load_sibling, so
its public names are an interface. Importing it reads no file, prints
nothing and writes nothing: sq2_core, 10b, 11b and 11c are loaded inside
functions that main() calls, and 11c loads this module too.

Inputs:

data/processed/acs_analysis_<year>.parquet
    From 06.
data/processed/acs_race_<year>.parquet
    From 04b.
data/processed/dyn_panel_tract.parquet
    From 10_SQ2_indicators.
data/processed/dyn_panel_unit.parquet
    From 10_SQ2_indicators.
data/processed/fiar_tract_B19013_<year>.parquet
    From 09.
data/processed/nfip_sfh_analysis.parquet
    From 03.
data/processed/nri_flood_index_tract.parquet
    From 08.
data/processed/unit_panel_<year>_<year>.parquet
    From 07b.
data/raw/acs22_cousub22_tract22_st09.txt
    Raw download.
data/raw/tab20_tract20_tract10_natl.txt
    Raw download.

nfip_sfh_analysis gives the 2024 presence count, dyn_panel_tract the
levels and dyn_panel_unit the changes. A pass reads only the two
change-model files, under the run root.

Outputs:

output/figures/sq3/sq3_H4_poverty.png
output/figures/sq3/sq3_misclassification.png
output/tables/sq3/primary/sq3_coefficients.csv
output/tables/sq3/primary/sq3_diagnostics.csv
output/tables/sq3/primary/sq3_h6_poverty.csv
output/tables/sq3/primary/sq3_manifest.json
output/tables/sq3/primary/sq3_marginal_effects.csv
output/tables/sq3/primary/sq3_misclassification.csv
output/tables/sq3/primary/sq3_sample.csv
output/tables/sq3/primary/sq3_verdicts.csv

The two figures are drawn here, not by 13, in the primary run only; the
manifest records their sha256 under figure_sha256. A pass writes
sq3_marginal_effects.csv for EXIT and draws no figure.

Log output/logs/11_SQ3_equity.log.
"""

# #####################################################################
# 1  IMPORTS AND RUN CONTEXT
# #####################################################################

from __future__ import annotations

import argparse
import functools
import os
import sys
import time
from collections.abc import Sequence

import numpy as np
import pandas as pd

import core_geo
import core_io
import core_stats
import labels as GL
import nfip_universes

SCRIPT = "11_SQ3_equity.py"
ANALYSIS_NAME = "SQ3 equity: H4-H7 with standard models"
BASE_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The repo root on sys.path, as every other stage has it: run_years() reads
# config lazily, and `python src/11_SQ3_equity.py` puts only src/ on the path.
if BASE_DIR not in sys.path:
    sys.path.append(BASE_DIR)
# The data and output root: BASE_DIR in the primary run, pairs/<pair> in a
# pass, where this stage's tables, figures, log and change-model inputs live.
# The level inputs are always the primary tree's (BASE_DIR).
RUN_ROOT: str = core_io.run_root()

# #####################################################################
# 2  INPUTS AND OUTPUTS
# #####################################################################

# --- inputs -----------------------------------------------------------------
#: ACS 2024 in every run: y1 of the primary pair, y0 of the 2024->2025 pass.
UNIT_ACS_YEAR: int = 2024
IN_ACS = os.path.join("data", "processed",
                      core_io.ACS_ANALYSIS_FILENAME_TMPL.format(year=UNIT_ACS_YEAR))
IN_RACE = os.path.join("data", "processed",
                       core_io.ACS_RACE_FILENAME_TMPL.format(year=UNIT_ACS_YEAR))
IN_DYN = os.path.join("data", "processed", core_io.DYN_PANEL_TRACT_FILENAME)
# The change side: dyn_panel_unit is 10_SQ2_indicators' unit panel; the unit
# covariates come from 07b's unit panel of the run's pair (unit_panel_relpath).
IN_DYN_UNIT = os.path.join("data", "processed", core_io.DYN_PANEL_UNIT_FILENAME)


def run_years() -> tuple[int, ...]:
    """Return the run's pair of years.

    The years are resolved at call time, because resolving them reads
    config, which a clean-interpreter import of this module must not need.

    Returns
    -------
    tuple of int
        (2023, 2024) in the primary run, (2024, 2025) in the pass.
    """
    return tuple(sorted(core_io.run_context().years))


def unit_panel_relpath() -> str:
    """Return the path of 07b's unit panel for the run's pair.

    Returns
    -------
    str
        Project-relative path data/processed/unit_panel_<y0>_<y1>.parquet.
    """
    y = run_years()
    return os.path.join("data", "processed", f"unit_panel_{y[0]}_{y[-1]}.parquet")


#: The samples fitted on the unit table (the change models H5a-d and EXIT).
UNIT_SAMPLES: tuple[str, ...] = ("cer", "cdidii", "exit", "exit2")
IN_FIAR24 = os.path.join(
    "data", "processed",
    core_io.FIAR_TRACT_FILENAME_TMPL.format(basis="B19013", year=UNIT_ACS_YEAR))
IN_NRI = os.path.join("data", "processed", core_io.NRI_TRACT_FILENAME)
# The policy table 03 writes, for the 2024 presence count (policy_counts_2024).
IN_NFIP = os.path.join("data", "processed", core_io.NFIP_ANALYSIS_FILENAME)
POLICY_YEAR: int = 2024
# The two Census files 07 reads, for the Connecticut rename of the NRI codes.
IN_CROSSWALK = os.path.join("data", "raw", core_io.CROSSWALK_FILENAME)
IN_CT_REL = os.path.join("data", "raw", core_geo.CT_RELATIONSHIP_FILENAME)

# --- outputs ----------------------------------------------------------------
OUT_TABLES = os.path.join("output", "tables", "sq3", "primary")
OUT_FIGURES = os.path.join("output", "figures", "sq3")
#: Every figure this run saved, hashed into the manifest (figure_sha256).
#: Figures are untracked, so the manifest is the only record of which PNG is
#: current. Cleared at the start of main().
FIGURES_WRITTEN: list[str] = []
OUT_LOG = os.path.join("output", "logs", "11_SQ3_equity.log")
OUT_COEF = "sq3_coefficients.csv"
OUT_DIAG = "sq3_diagnostics.csv"
OUT_MIS = "sq3_misclassification.csv"
OUT_H6_POVERTY = "sq3_h6_poverty.csv"
OUT_AME = "sq3_marginal_effects.csv"
AME_COLUMNS: tuple[str, ...] = ("hypothesis", "spec", "term", "ame", "se", "p",
                                "ci95_low", "ci95_high", "n", "scale", "registration")
#: Two-sided level of the confidence intervals of the coefficient and AME rows.
CI_ALPHA: float = 0.05
OUT_SAMPLE = "sq3_sample.csv"
OUT_VERDICTS = "sq3_verdicts.csv"
OUT_MANIFEST = "sq3_manifest.json"


# #####################################################################
# 3  THE MODEL SPECIFICATION
# #####################################################################
# MODELS lists every model with its outcome, regressors, family and sample:
#   H4a-d    2024 levels against the poverty rate: any observed policy (GLM
#            Binomial, logit), max-coverage share and contents coverage share
#            (GLM Binomial on a share = fractional logit; Papke & Wooldridge
#            1996, Sec. 2, eqs. 4, 5 and 9), mean building deductible (GLM
#            Gamma, log link). H4b-USD, mean coverage per policy (Gamma), is a
#            sensitivity.
#   H5a-d    2023->2024 changes on tract units by OLS, positive = adverse: CER
#            (share of the 2023 base lost), CDI (decline in mean coverage per
#            policy), CTU (decline in the contents coverage share), DII (change
#            in the mean building deductible). H5b-MAX, the decline in the
#            max-coverage share, is a sensitivity.
#   EXIT     presence exit (every policy lost), the robustness check of H5a
#            (methods 3.5, "complete exit"); GLM Binomial on units with at
#            least one policy at the first year end. Not preregistered.
#   H6a-d    the H4 outcomes against four shares (Black NH, Hispanic, Asian NH,
#            other; White NH omitted), tested by a JOINT Wald test of the four.
#            H6a-P..H6d-P add the linear poverty share as a control; the JOINT
#            test stays over the four shares.
#   H7a-b    the CRS class used to rate the policy (crsClassCode, never
#            "community participation"), from the same 2024 count as
#            has_policy. H7a: class 1-9 policies over policies in force (NULL
#            and class 10 = no discount), fractional logit. H7b: the
#            policy-weighted mean class among class 1-9 policies (lower =
#            deeper, class units, no percentage mapping), OLS. SQ4's
#            preregistered H9 (D-SPEC, D-M1, A2); 11c reports its tercile
#            descriptives.
#   MIS      the tract-median affordability rule against the household
#            brackets (see misclassification); descriptive, the preregistered
#            confirmatory test is not implemented.
#
# Controls: every model conditions on the B1 set of docs/decisions_sq4.md
# (D1), log_owner_occ = log1p(owner_occupied, B25003_002E) and flood_eal =
# log1p(FLOOD_EALT) from 08 (FLOOD_EALT = CFLD_EALT + IFLD_EALT, Connecticut
# codes renamed before the join), plus State fixed effects (first State
# dropped). For H4a-d this is the recorded specification
# (preregistration_sq4.md A5, A8-A10; decisions_sq4.md:825-826, 1135, 1338).
# For H5a-d, H6a-d, H7 and EXIT the controls are an author choice, not
# preregistered. Tracts without an NRI row drop from every fit
# (n_no_nri_eal in the manifest). The State dummies appear as one STATE_FE
# row, their joint Wald test.
#
# Poverty forms: H4a-d, H4b-USD and H7 are also fitted with log(poverty_pct +
# 1) and poverty + poverty^2 (POVERTY_SPECS); linear is the preregistered
# primary (preregistration_sq4.md A5, A8-A10), and the diagnostics are the
# linear fit's. sq3_diagnostics.csv carries the AIC and deviance of the three
# forms and best_spec_by_aic, which the H4 figure draws per panel.

RACE_SHARES: tuple[str, ...] = ("black_nh_share", "hispanic_share",
                                "asian_nh_share", "other_share")
#: Shown wherever shares are shown, never modelled (the H6 reference group).
DISPLAY_ONLY_SHARES: tuple[str, ...] = ("white_nh_share",)
BURDEN_GRID: tuple[float, ...] = (0.01, 0.02, 0.03, 0.05, 0.10)
BRACKETS: tuple[str, ...] = (
    "lt10k", "10k_15k", "15k_20k", "20k_25k", "25k_30k", "30k_35k",
    "35k_40k", "40k_45k", "45k_50k", "50k_60k", "60k_75k", "75k_100k",
    "100k_125k", "125k_150k", "150k_200k", "200k_plus")

# The NFIP Regular Program coverage limits for a 1-4 family residential building,
# the denominator of the max-coverage share. Source: 44 CFR 61.6 (Regular
# Program limits, 1-4 family residential): USD 250,000 building.
BLDG_MAX_USD: float = float(nfip_universes.NFIP_MAX_BUILDING_COVERAGE_USD)
# Source: 44 CFR 61.6 (Regular Program limits, 1-4 family residential):
# USD 100,000 contents.
CONT_MAX_USD: float = float(nfip_universes.NFIP_MAX_CONTENTS_COVERAGE_USD)
#: A max-coverage share above 1 + SHARE_TOL is a data defect and stops the run;
#: the float excess below it is clipped to 1 and counted.
SHARE_TOL: float = 1e-12

# The B1 control set (docs/decisions_sq4.md:825-826): the two controls and
# State fixed effects on FE_COL.
CONTROLS: tuple[str, ...] = ("log_owner_occ", "flood_eal")
FE_COL: str = "state_fips"

# H4's poverty forms: spec -> (design columns, their values at poverty rate p).
# linear is the preregistered primary; the order is the drawing order.
POVERTY_SPECS: dict[str, tuple[tuple[str, ...], object]] = {
    "linear": (("poverty",), lambda p: [p]),
    "log": (("log_poverty_pct1",), lambda p: [np.log(100.0 * p + 1.0)]),
    "quadratic": (("poverty", "poverty_sq"), lambda p: [p, p ** 2]),
}

# sample -> the words for it, for every table, footnote and console line (11c
# reads this too). select_sample defines each sample. has_policy counts any
# in-force 2024 policy, whatever the FIAR set. Of the FIAR-2024 tracts, 633
# are in neither ACS 2024 file and drop from "observed" for missing
# covariates, not for the outcome.
SAMPLE_NAME: dict[str, str] = {
    "owner_units": "ACS tracts with owner-occupied units",
    "owner_units_excl": ("ACS tracts with owner-occupied units, rescue successors "
                         "excluded"),
    "observed": ("tracts with at least 10 in-force policies in 2023 or 2024 "
                 "(the FIAR-2024 set)"),
    "cer": f"{GL.abbr('CER')} sample of {GL.label('tract_unit_plural', False)}",
    "cdidii": (f"{GL.abbr('CDI')}/{GL.abbr('DII')} sample of "
               f"{GL.label('tract_unit_plural', False)}"),
    # H7b: the observed tracts whose mean class exists, and the sensitivity
    # on at least CRS_DEPTH_MIN_SENS such policies
    "observed_crs": ("observed tracts with at least one policy rated with a CRS "
                     "discount class (1-9)"),
    "observed_crs5": ("observed tracts with at least 5 policies rated with a CRS "
                      "discount class (1-9)"),
    # EXIT: presence exit, on the merged tract units
    "exit": (f"{GL.label('tract_unit_plural', False)} with at least one policy in "
             f"force at the first year end"),
    "exit2": (f"{GL.label('tract_unit_plural', False)} with at least two policies in "
              f"force at the first year end"),
}
#: H7b's sensitivity floor: class 1-9 policies per tract.
CRS_DEPTH_MIN_SENS: int = 5

# (hypothesis, label, outcome column, regressors, family, sample, controls)
# family: 'binomial' | 'gamma' | 'fractional' | 'ols'
# controls: True = CONTROLS plus State fixed effects
RACE_POV: tuple[str, ...] = (*RACE_SHARES, "poverty")
MODELS: tuple[tuple[str, str, str, tuple[str, ...], str, str, bool], ...] = (
    ("H4a", GL.label("presence", False),            "has_policy",        ("poverty",), "binomial",
     "owner_units_excl", True),
    ("H4b", GL.label("coverage_max_share", False),  "max_share_y1",      ("poverty",), "fractional",
     "observed", True),
    ("H4b-USD", GL.label("coverage", False),        "mean_cov_y1",       ("poverty",), "gamma",
     "observed", True),
    ("H4c", GL.label("contents", False),            "share_contents_y1", ("poverty",), "fractional",
     "observed", True),
    ("H4d", GL.label("deductible_building", False), "mean_dedb_y1",      ("poverty",), "gamma",
     "observed", True),
    ("H7a", GL.label("crs_discount_share", False), "crs_discount_share", ("poverty",),
     "fractional", "observed", True),
    ("H7b", GL.label("crs_class_depth", False), "crs_depth", ("poverty",), "ols",
     "observed_crs", True),
    ("H7b-5", GL.label("crs_class_depth", False), "crs_depth", ("poverty",), "ols",
     "observed_crs5", True),
    ("H5a", GL.label("CER", False),                 "CER",               ("poverty",), "ols",
     "cer",      True),
    ("H5b", GL.label("CDI", False),                 "CDI",               ("poverty",), "ols",
     "cdidii",   True),
    ("H5b-MAX", GL.label("max_share_change", False), "max_share_decline", ("poverty",), "ols",
     "cdidii",   True),
    ("H5c", GL.label("CTU", False),                 "CTU",               ("poverty",), "ols",
     "cdidii",   True),
    ("H5d", GL.label("DII_building", False),        "DII_building",      ("poverty",), "ols",
     "cdidii",   True),
    ("EXIT", GL.label("presence_exit", False),       "presence_exit",     ("poverty",), "binomial",
     "exit",     True),
    ("EXIT-nosize", GL.label("presence_exit", False), "presence_exit",    ("poverty",), "binomial",
     "exit",     True),
    ("EXIT-2", GL.label("presence_exit", False),     "presence_exit",     ("poverty",), "binomial",
     "exit2",    True),
    ("H6a", GL.label("presence", False),            "has_policy",        RACE_SHARES,  "binomial",
     "owner_units_excl", True),
    ("H6b", GL.label("coverage_max_share", False),  "max_share_y1",      RACE_SHARES,  "fractional",
     "observed", True),
    ("H6b-USD", GL.label("coverage", False),        "mean_cov_y1",       RACE_SHARES,  "gamma",
     "observed", True),
    ("H6c", GL.label("contents", False),            "share_contents_y1", RACE_SHARES,  "fractional",
     "observed", True),
    ("H6d", GL.label("deductible_building", False), "mean_dedb_y1",      RACE_SHARES,  "gamma",
     "observed", True),
    ("H6a-P", GL.label("presence", False),          "has_policy",        RACE_POV,     "binomial",
     "owner_units_excl", True),
    ("H6b-P", GL.label("coverage_max_share", False), "max_share_y1",     RACE_POV,     "fractional",
     "observed", True),
    ("H6c-P", GL.label("contents", False),          "share_contents_y1", RACE_POV,     "fractional",
     "observed", True),
    ("H6d-P", GL.label("deductible_building", False), "mean_dedb_y1",    RACE_POV,     "gamma",
     "observed", True),
)

#: hypothesis -> role of its rows; every model not listed is "primary".
ROLE: dict[str, str] = {
    "H4b-USD": "sensitivity", "H6b-USD": "sensitivity", "H5b-MAX": "sensitivity",
    **{f"H6{x}-P": "poverty control" for x in "abcd"},
    "H7b-5": "sensitivity",
    # presence exit is the robustness check of H5a (methods 3.5)
    "EXIT": "robustness", "EXIT-nosize": "robustness", "EXIT-2": "robustness",
}
#: hypothesis -> its registration status, written into the coefficient,
#: diagnostic, AME and verdict rows (column registration; empty for every
#: other model).
H7_REGISTRATION: str = ("preregistered as SQ4 H9 (D-SPEC, D-M1, A2); estimated by "
                         "author decision 2026-10-09")
EXIT_REGISTRATION: str = "not preregistered (author decision 2026-10-09)"
REGISTRATION: dict[str, str] = {
    **{h: H7_REGISTRATION for h in ("H7a", "H7b", "H7b-5")},
    **{h: EXIT_REGISTRATION for h in ("EXIT", "EXIT-nosize", "EXIT-2")},
}
#: Controls a model adds to CONTROLS. EXIT conditions on the unit's book size,
#: since without it presence exit is mostly book size (1,120 of 1,300 exits in
#: 2023->2024 are one-policy units); EXIT-nosize is the sensitivity without it,
#: EXIT-2 keeps it on units with >= 2 policies.
EXTRA_CONTROLS: dict[str, tuple[str, ...]] = {
    "EXIT": ("log_n_policies_y0",), "EXIT-2": ("log_n_policies_y0",),
}


def model_controls(hyp: str, ctl: bool) -> tuple[str, ...]:
    """Return the control columns of a model.

    Parameters
    ----------
    hyp : str
        Model id.
    ctl : bool
        Whether the model is controlled.

    Returns
    -------
    tuple of str
        CONTROLS plus the model's EXTRA_CONTROLS, in order; empty when
        `ctl` is False.
    """
    return (*CONTROLS, *EXTRA_CONTROLS.get(hyp, ())) if ctl else ()
#: The regressors the JOINT Wald row of a model tests: the four shares, also
#: when poverty is a control (H6a-P..H6d-P). Default: all focal regressors.
JOINT_TERMS: dict[str, tuple[str, ...]] = {f"H6{x}-P": RACE_SHARES for x in "abcd"}


def role(hyp: str) -> str:
    """Return a model's role in the tables.

    Parameters
    ----------
    hyp : str
        Model id.

    Returns
    -------
    str
        Its ROLE entry, "primary" when it has none.
    """
    return ROLE.get(hyp, "primary")

#: A pass fits the change models only. The SQ3 levels (H4, H6, H7) and MIS
#: stay the primary run's 2024; the pass's manifest says so.
PASS_MODELS = tuple(m for m in MODELS if m[5] in UNIT_SAMPLES)
PASS_SKIPPED_NOTE = ("H4, H6, H7 and MIS skipped (PASS-1 R4): the SQ3 levels stay the "
                     "primary run's 2024; a pass fits the change models H5a-d and EXIT "
                     "only")
#: The models fitted in the three poverty forms: the level models on the
#: poverty rate alone (H4a-d, H4b-USD, H7a, H7b, H7b-5).
POVERTY_FORM_HYPS: tuple[str, ...] = tuple(
    m[0] for m in MODELS if m[3] == ("poverty",) and m[5] not in UNIT_SAMPLES)

# THE VERDICT RULE (methods 3.4; docs/decisions_sq1.md, SQ3-DIR), written in
# the methods chapter before this code and applied as written: alpha 5 %, the
# two-sided county-cluster p of the existing fits, no correction across
# hypotheses. A directed model is "supported" when its focal coefficient has
# the stated sign and p < alpha, "contradicted" when it has the opposite sign
# and p < alpha, "not supported" otherwise; an undirected one is "supported"
# when p < alpha whatever the sign. The focal estimate is the linear poverty
# slope for H4, H5, H7 and EXIT, and the JOINT Wald test over the four shares
# for H6. Sensitivities and robustness rows take their parent's direction,
# carry their role and enter no main verdict. Signs: every H5 outcome is
# oriented so that positive = erosion; a higher CRS class is a smaller
# discount.
NEGATIVE, POSITIVE, UNDIRECTED = "negative", "positive", "undirected"
DIRECTION: dict[str, str] = {
    "H4a": NEGATIVE, "H4b": NEGATIVE, "H4b-USD": NEGATIVE, "H4c": NEGATIVE,
    "H4d": UNDIRECTED,
    "H7a": NEGATIVE, "H7b": POSITIVE, "H7b-5": POSITIVE,
    "H5a": POSITIVE, "H5b": POSITIVE, "H5b-MAX": POSITIVE, "H5c": POSITIVE,
    "H5d": UNDIRECTED,
    "EXIT": POSITIVE, "EXIT-nosize": POSITIVE, "EXIT-2": POSITIVE,
    **{f"H6{x}{v}": UNDIRECTED for x in "abcd" for v in ("", "-P")},
    "H6b-USD": UNDIRECTED,
}
VERDICT_ALPHA: float = 0.05
VERDICT_RULE: str = "methods 3.4; two-sided county-cluster p; alpha 0.05; no correction"
#: The verdict table's role: its model's role, the poverty-control models as the
#: sensitivities they are.
VERDICT_ROLE: dict[str, str] = {"poverty control": "sensitivity"}
VERDICT_COLUMNS: tuple[str, ...] = (
    "hypothesis", "role", "outcome", "term", "expected_direction", "coef", "se", "p",
    "n", "verdict", "registration", "rule")

DYN_PRODUCER = "10_SQ2_indicators.py"


# #####################################################################
# 4  PURE FUNCTIONS - no file I/O, testable on small frames
# #####################################################################

def safe_div(a, b) -> np.ndarray:
    """Divide elementwise, with NaN where the divisor is not positive.

    Parameters
    ----------
    a : array-like
        Numerators, coerced to float (unparseable values become NaN).
    b : array-like
        Denominators aligned with `a`, coerced the same way.

    Returns
    -------
    numpy.ndarray
        The quotient, NaN where b is not a positive finite number.
    """
    a = pd.to_numeric(pd.Series(a), errors="coerce").to_numpy(dtype=float)
    b = pd.to_numeric(pd.Series(b), errors="coerce").to_numpy(dtype=float)
    ok = np.isfinite(b) & (b > 0)
    out = np.full(len(a), np.nan)
    out[ok] = a[ok] / b[ok]
    return out


def county_key(state_fips, county_fips) -> pd.Series:
    """Build the five-digit county FIPS.

    acs_analysis carries the 3-digit code within the state, so county 001
    in Florida and county 001 in Texas would otherwise be one cluster.

    Parameters
    ----------
    state_fips : array-like
        State FIPS codes.
    county_fips : array-like
        County FIPS codes within the state, aligned with `state_fips`.

    Returns
    -------
    pandas.Series
        Zero-padded state plus county code.
    """
    return (pd.Series(state_fips).astype(str).str.zfill(2)
            + pd.Series(county_fips).astype(str).str.zfill(3))


def build_tract_table(acs: pd.DataFrame, race: pd.DataFrame,
                      dyn: pd.DataFrame, analysis_fips: Sequence[str],
                      policy_counts: pd.DataFrame) -> pd.DataFrame:
    """Build the tract table of the level models.

    Parameters
    ----------
    acs : pandas.DataFrame
        ACS tract variables.
    race : pandas.DataFrame
        Race and ethnicity shares per tract.
    dyn : pandas.DataFrame
        The dyn_panel_tract frame; it supplies columns, never the sample.
    analysis_fips : sequence of str
        The 2024 FIAR tract set, which decides in_fiar_sample (the H4b-d
        and H6b-d sample).
    policy_counts : pandas.DataFrame
        The fips11 and n_policies of `policy_counts_2024`, which decide
        has_policy (at least one in-force 2024 policy); with the CRS
        columns, `add_crs` adds the H7 measures.

    Returns
    -------
    pandas.DataFrame
        One row per ACS tract with poverty, composition, the 2023/2024
        panel sums and the sample flags.
    """
    a = acs[["fips11", "state_fips", "county_fips", "poverty_total",
             "below_poverty"]].copy()
    a["fips11"] = a["fips11"].astype(str)
    a["poverty"] = safe_div(a["below_poverty"], a["poverty_total"])
    a["county"] = county_key(a["state_fips"], a["county_fips"])

    # white_nh_share is drawn in the share panels (the reference group of the H6
    # models, never a regressor); it is carried only when the race file has it.
    r = race[["fips11", *RACE_SHARES,
              *[c for c in DISPLAY_ONLY_SHARES if c in race.columns]]].copy()
    r["fips11"] = r["fips11"].astype(str)

    d = dyn.copy()
    d["fips11"] = d["fips11_2020"].astype(str)
    keep = ["fips11", "n_policies_y0", "n_policies_y1", "n_contents_y0",
            "n_contents_y1", "cov_sum_y0",
            "cov_sum_y1", "ded_b_sum_y0", "ded_b_sum_y1", "n_ded_b_y0",
            "n_ded_b_y1", "share_contents_y0", "share_contents_y1",
            "in_cer_sample", "in_cdidii_sample"]
    d = d[[c for c in keep if c in d.columns]].drop_duplicates("fips11")

    t = a.merge(r, on="fips11", how="left").merge(d, on="fips11", how="left")
    universe = set(str(f) for f in analysis_fips)
    t["in_analysis"] = t["fips11"].isin(universe).astype(int)
    t["in_fiar_sample"] = ((t["in_analysis"] == 1)
                           & (t["n_policies_y1"].fillna(0) > 0))
    n24 = (policy_counts.assign(fips11=policy_counts["fips11"].astype(str))
           .set_index("fips11")["n_policies"])
    t["has_policy"] = (t["fips11"].map(n24).fillna(0) >= 1).astype(int)
    for flag in ("in_cer_sample", "in_cdidii_sample"):
        t[flag] = t[flag].fillna(False).astype(bool) if flag in t else False
    if "n_crs_discount" in policy_counts.columns:
        t = add_crs(t, policy_counts)
    return t


#: The CRS columns of sq2_core.aggregate_outcome_year(include_crs=True).
CRS_COUNTS: tuple[str, ...] = ("n_crs_discount", "n_crs_class10", "n_crs_null",
                               "crs_class_mean_discount")


def add_crs(t: pd.DataFrame, policy_counts: pd.DataFrame) -> pd.DataFrame:
    """Add the two H7 measures of the CRS class used to rate the policy.

    Parameters
    ----------
    t : pandas.DataFrame
        Tract table.
    policy_counts : pandas.DataFrame
        The 2024 counts of `policy_counts_2024`, with the CRS_COUNTS columns.

    Returns
    -------
    pandas.DataFrame
        A copy with the CRS_COUNTS columns, crs_discount_share (class 1-9
        policies over policies in force) and crs_depth (policy-weighted
        mean class among class 1-9 policies; NaN where the tract has none).

    Raises
    ------
    ValueError
        If class 1-9, class 10 and NULL do not add up to the policies in
        force, which means a class outside 1-10.
    """
    c = policy_counts.assign(fips11=policy_counts["fips11"].astype(str)).set_index("fips11")
    tot = c["n_crs_discount"] + c["n_crs_class10"] + c["n_crs_null"]
    bad = int((tot != c["n_policies"]).sum())
    if bad:
        raise ValueError(f"{bad} tract(s) where CRS class 1-9 + class 10 + NULL != "
                         "policies in force: a crsClassCode outside 1-10")
    t = t.copy()
    for col in CRS_COUNTS:
        t[col] = t["fips11"].map(c[col])
    t["crs_discount_share"] = safe_div(t["n_crs_discount"], t["fips11"].map(c["n_policies"]))
    t["crs_depth"] = pd.to_numeric(t["crs_class_mean_discount"], errors="coerce")
    return t


def max_coverage_share(cov_sum, n_policies, n_contents) -> np.ndarray:
    """Compute the coverage in force over the maximum the policies could carry.

    The share is cov_sum / (BLDG_MAX_USD * n_policies + CONT_MAX_USD *
    n_contents), the Regular Program maximum of 44 CFR 61.6. The inputs are
    the panel sums of 10_SQ2_indicators, where n_contents counts the
    policies with contents coverage > 0.

    Parameters
    ----------
    cov_sum : array-like
        Building plus contents coverage in force.
    n_policies : array-like
        Policies, aligned with `cov_sum`.
    n_contents : array-like
        Policies with contents coverage, aligned with `cov_sum`.

    Returns
    -------
    numpy.ndarray
        The share, NaN where the denominator is not positive; float excess
        up to SHARE_TOL is clipped to 1.

    Raises
    ------
    ValueError
        If a share exceeds 1 + SHARE_TOL, because coverage above the limits
        is a data defect, not rounding.
    """
    den = (BLDG_MAX_USD * pd.to_numeric(pd.Series(n_policies), errors="coerce")
           + CONT_MAX_USD * pd.to_numeric(pd.Series(n_contents), errors="coerce"))
    share = safe_div(cov_sum, den)
    bad = share > 1.0 + SHARE_TOL
    if bad.any():
        raise ValueError(f"max-coverage share above 1 + {SHARE_TOL:g} in "
                         f"{int(bad.sum())} row(s); max {np.nanmax(share):.6g}")
    return np.minimum(share, 1.0)


def n_share_above_one(t: pd.DataFrame, sfx: str) -> int:
    """Count rows whose max-coverage share exceeds 1 before the clip.

    Every such row is within SHARE_TOL, or `max_coverage_share` would have
    stopped the run.

    Parameters
    ----------
    t : pandas.DataFrame
        Tract or unit table with the panel sums.
    sfx : str
        Snapshot suffix, "y0" or "y1".

    Returns
    -------
    int
        Number of rows.
    """
    den = (BLDG_MAX_USD * pd.to_numeric(t[f"n_policies_{sfx}"], errors="coerce")
           + CONT_MAX_USD * pd.to_numeric(t[f"n_contents_{sfx}"], errors="coerce"))
    return int((safe_div(t[f"cov_sum_{sfx}"], den) > 1.0).sum())


def add_outcomes(t: pd.DataFrame) -> pd.DataFrame:
    """Add the level outcomes and the change margins from the panel sums.

    Parameters
    ----------
    t : pandas.DataFrame
        Tract or unit table with the panel sums of both snapshots.

    Returns
    -------
    pandas.DataFrame
        A copy with the max-coverage shares, mean coverage and deductible,
        and CER, CDI, CTU, DII_building and max_share_decline, each change
        oriented so that positive = adverse.
    """
    t = t.copy()
    for sfx in ("y0", "y1"):
        t[f"max_share_{sfx}"] = max_coverage_share(
            t[f"cov_sum_{sfx}"], t[f"n_policies_{sfx}"], t[f"n_contents_{sfx}"])
    # H5b-MAX: positive = adverse, the share fell
    t["max_share_decline"] = -(t["max_share_y1"] - t["max_share_y0"])
    t["mean_cov_y1"] = safe_div(t["cov_sum_y1"], t["n_policies_y1"])
    t["mean_cov_y0"] = safe_div(t["cov_sum_y0"], t["n_policies_y0"])
    t["mean_dedb_y1"] = safe_div(t["ded_b_sum_y1"], t["n_ded_b_y1"])
    t["mean_dedb_y0"] = safe_div(t["ded_b_sum_y0"], t["n_ded_b_y0"])
    t["CER"] = safe_div(t["n_policies_y0"] - t["n_policies_y1"],
                        t["n_policies_y0"])
    t["CDI"] = safe_div(t["mean_cov_y0"] - t["mean_cov_y1"], t["mean_cov_y0"])
    t["CTU"] = (pd.to_numeric(t["share_contents_y0"], errors="coerce")
                - pd.to_numeric(t["share_contents_y1"], errors="coerce"))
    t["DII_building"] = safe_div(t["mean_dedb_y1"] - t["mean_dedb_y0"],
                                 t["mean_dedb_y0"])
    return t


def add_controls(t: pd.DataFrame, acs: pd.DataFrame, nri: pd.DataFrame,
                 crosswalk: str, ct_relationship: str) -> tuple[pd.DataFrame, dict]:
    """Add the B1 controls to the tract table.

    The flood index's Connecticut codes are renamed before the join, as in
    11b_SQ3_coverage_gaps.py.

    Parameters
    ----------
    t : pandas.DataFrame
        Tract table.
    acs : pandas.DataFrame
        ACS tract variables with owner_occupied (B25003_002E).
    nri : pandas.DataFrame
        08's tract flood index with FLOOD_EALT.
    crosswalk : str
        Path of the Census tract relationship file.
    ct_relationship : str
        Path of the Connecticut relationship file.

    Returns
    -------
    table : pandas.DataFrame
        The table with log_owner_occ = log1p(owner_occupied) and flood_eal
        = log1p(FLOOD_EALT).
    report : dict
        Connecticut rename report.
    """
    o = acs[["fips11", "owner_occupied"]].copy()
    o["fips11"] = o["fips11"].astype(str)
    e = nri[["fips11", "FLOOD_EALT"]].copy()
    e["fips11"], report = core_geo.harmonize_ct_tracts(
        e["fips11"].astype(str), crosswalk, ct_relationship)
    t = t.merge(o, on="fips11", how="left").merge(e, on="fips11", how="left")
    t["log_owner_occ"] = np.log1p(t["owner_occupied"])
    t["flood_eal"] = np.log1p(t["FLOOD_EALT"])
    return t, report


def add_poverty_forms(t: pd.DataFrame) -> pd.DataFrame:
    """Add the two extra poverty columns of the alternative forms.

    Parameters
    ----------
    t : pandas.DataFrame
        Tract or unit table; not modified.

    Returns
    -------
    pandas.DataFrame
        A copy with log_poverty_pct1 = log(100 * poverty + 1) and
        poverty_sq = poverty^2.
    """
    t = t.copy()
    t["log_poverty_pct1"] = np.log(100.0 * t["poverty"] + 1.0)
    t["poverty_sq"] = t["poverty"] ** 2
    return t


def build_unit_table(dyn_unit: pd.DataFrame, unit_panel: pd.DataFrame) -> pd.DataFrame:
    """Build the unit table of the change models H5a-d and EXIT.

    Rates are recomputed from the sums; the outcomes and control transforms
    are the ones the tract table uses.

    Parameters
    ----------
    dyn_unit : pandas.DataFrame
        The dyn_panel_unit frame: the pooled sums of both snapshots and the
        in_cer_sample and in_cdidii_sample flags.
    unit_panel : pandas.DataFrame
        07b's unit panel: covariates as sums of counts over the unit's 2020
        member tracts (ACS UNIT_ACS_YEAR), and the unit's State and county.

    Returns
    -------
    pandas.DataFrame
        One row per tract unit with outcomes, controls, poverty forms and
        the presence-exit columns.
    """
    keep = ["unit_id", "n_policies_y0", "n_policies_y1", "n_contents_y0",
            "n_contents_y1", "cov_sum_y0", "cov_sum_y1",
            "ded_b_sum_y0", "ded_b_sum_y1", "n_ded_b_y0", "n_ded_b_y1",
            "share_contents_y0", "share_contents_y1", "in_cer_sample", "in_cdidii_sample"]
    d = dyn_unit[keep].copy()
    d["unit_id"] = d["unit_id"].astype(str)
    y = UNIT_ACS_YEAR
    u = unit_panel[["unit_id", "is_merged", "n_tracts_2020", "state_fips", "county",
                    f"below_poverty_acs{y}", f"poverty_total_acs{y}",
                    f"owner_occupied_acs{y}", "FLOOD_EALT"]].copy()
    u["unit_id"] = u["unit_id"].astype(str)
    t = d.merge(u, on="unit_id", how="left", validate="one_to_one")
    t["poverty"] = safe_div(t[f"below_poverty_acs{y}"], t[f"poverty_total_acs{y}"])
    t["owner_occupied"] = t[f"owner_occupied_acs{y}"]
    t["county"] = t["county"].astype(str)
    t["state_fips"] = t["state_fips"].astype(str)
    t["is_merged"] = t["is_merged"].fillna(False).astype(bool)
    for flag in ("in_cer_sample", "in_cdidii_sample"):
        t[flag] = t[flag].fillna(False).astype(bool)
    t = add_outcomes(t)
    t["log_owner_occ"] = np.log1p(t["owner_occupied"])
    t["flood_eal"] = np.log1p(t["FLOOD_EALT"])
    return add_poverty_forms(add_exit(t))


def add_exit(t: pd.DataFrame) -> pd.DataFrame:
    """Add the EXIT outcome and its book-size control to the unit table.

    Parameters
    ----------
    t : pandas.DataFrame
        Unit table with n_policies_y0 and n_policies_y1.

    Returns
    -------
    pandas.DataFrame
        A copy with presence_exit (1 when the unit had at least one policy
        in force at the first year end and none at the second, 0 when it
        kept at least one, NaN when it had none at the first) and
        log_n_policies_y0 = log(policies at the first year end).
    """
    t = t.copy()
    n0 = pd.to_numeric(t["n_policies_y0"], errors="coerce")
    n1 = pd.to_numeric(t["n_policies_y1"], errors="coerce")
    t["presence_exit"] = np.where(n0 >= 1, (n1 == 0).astype(float), np.nan)
    t["log_n_policies_y0"] = np.log(n0.where(n0 >= 1))
    return t


def load_unit_table(base_dir: str) -> pd.DataFrame:
    """Read the unit files and build the unit table.

    Parameters
    ----------
    base_dir : str
        Root that both IN_DYN_UNIT and the run's unit panel are read under
        (the run root).

    Returns
    -------
    pandas.DataFrame
        The unit table of `build_unit_table`.
    """
    return build_unit_table(pd.read_parquet(os.path.join(base_dir, IN_DYN_UNIT)),
                            pd.read_parquet(os.path.join(base_dir, unit_panel_relpath())))


def flag_rescue_successors(t: pd.DataFrame, successors) -> pd.DataFrame:
    """Flag the rescue successors that owner_units_excl drops.

    A tract whose policies still carry a retired 2010 code reads as holding
    none under has_policy, so these tracts are excluded from H4a and H6a,
    as 11b excludes them.

    Parameters
    ----------
    t : pandas.DataFrame
        Tract table with has_policy.
    successors : iterable of str
        2020 tracts that succeed a retired 2010 code carrying 2024 policies
        (11b's rescue_successors).

    Returns
    -------
    pandas.DataFrame
        A copy with the flag rescue_successor, true where has_policy is 0
        and the tract is in `successors`.
    """
    t = t.copy()
    t["rescue_successor"] = ((t["has_policy"] == 0)
                             & t["fips11"].astype(str).isin(set(successors)))
    return t


def select_sample(t: pd.DataFrame, sample: str) -> pd.DataFrame:
    """Select the rows of one named model sample.

    Parameters
    ----------
    t : pandas.DataFrame
        Tract or unit table.
    sample : str
        One of owner_units (tracts with owner-occupied units), owner_units_excl
        (without rescue successors), observed (the FIAR tracts), cer and
        cdidii (the flags of dyn_panel_unit), observed_crs and
        observed_crs5 (FIAR tracts with at least one or CRS_DEPTH_MIN_SENS
        CRS-discounted policies), exit and exit2 (at least one or two
        policies at the first year end).

    Returns
    -------
    pandas.DataFrame
        The selected rows.

    Raises
    ------
    ValueError
        If `sample` is unknown.
    """
    if sample == "owner_units":
        return t[t["owner_occupied"] > 0]
    if sample == "owner_units_excl":
        return t[(t["owner_occupied"] > 0) & ~t["rescue_successor"].astype(bool)]
    if sample == "observed":
        return t[t["in_fiar_sample"]]
    if sample == "cer":
        return t[t["in_cer_sample"]]
    if sample == "cdidii":
        return t[t["in_cdidii_sample"]]
    if sample == "observed_crs":
        return t[t["in_fiar_sample"] & (t["n_crs_discount"].fillna(0) >= 1)]
    if sample == "observed_crs5":
        return t[t["in_fiar_sample"] & (t["n_crs_discount"].fillna(0) >= CRS_DEPTH_MIN_SENS)]
    if sample == "exit":
        return t[pd.to_numeric(t["n_policies_y0"], errors="coerce") >= 1]
    if sample == "exit2":
        return t[pd.to_numeric(t["n_policies_y0"], errors="coerce") >= 2]
    raise ValueError(sample)


def household_fiar(fiar24: pd.DataFrame) -> np.ndarray:
    """Compute the household FIAR per tract and income bracket.

    The tract's median_premium is divided by the bracket midpoint
    (core_stats.B19001_MIDPOINTS), so MIS uses the median premium on both
    sides (preregistration_sq4.md G1).

    Parameters
    ----------
    fiar24 : pandas.DataFrame
        The 2024 fiar_tract file with median_premium.

    Returns
    -------
    numpy.ndarray
        Array of shape (tracts, len(BRACKETS)).
    """
    mp = pd.to_numeric(fiar24["median_premium"], errors="coerce").to_numpy(dtype=float)
    mid = np.array([core_stats.B19001_MIDPOINTS[f"hh_{b}"] for b in BRACKETS])
    return mp[:, None] / mid[None, :]


def misclassification(fiar24: pd.DataFrame,
                         grid: Sequence[float] = BURDEN_GRID) -> pd.DataFrame:
    """Compare the tract-median burden rule with the household brackets (MIS).

    A tract is burdened when FIAR_median exceeds the threshold, a household
    when the FIAR of its own income bracket does (`household_fiar`). The
    weights are the sixteen bracket counts. Descriptive; no test.

    Parameters
    ----------
    fiar24 : pandas.DataFrame
        The 2024 fiar_tract file with FIAR_median, median_premium and the hh_*
        bracket counts.
    grid : sequence of float, default BURDEN_GRID
        Burden thresholds.

    Returns
    -------
    pandas.DataFrame
        One row per threshold with household counts and shares; "missed"
        are burdened households in tracts the rule does not flag,
        "wrongly flagged" the reverse.
    """
    hh = fiar24[[f"hh_{b}" for b in BRACKETS]].to_numpy(dtype=float)
    fh = household_fiar(fiar24)
    fm = pd.to_numeric(fiar24["FIAR_median"], errors="coerce").to_numpy(dtype=float)
    ok = np.isfinite(fm) & np.isfinite(hh).all(axis=1)
    hh, fh, fm = hh[ok], fh[ok], fm[ok]
    total = float(np.nansum(hh))
    rows = []
    for thr in grid:
        tract_b = fm > thr
        hh_b = np.where(np.isfinite(fh), fh > thr, False)
        w_tract = float(np.nansum(hh[tract_b]))
        w_hh = float(np.nansum(np.where(hh_b, hh, 0.0)))
        fn = float(np.nansum(np.where(hh_b & ~tract_b[:, None], hh, 0.0)))
        fp = float(np.nansum(np.where(~hh_b & tract_b[:, None], hh, 0.0)))
        rows.append({
            "threshold": thr,
            "n_tracts": int(ok.sum()),
            "households_total": total,
            "hh_burdened_tract_rule": w_tract,
            "hh_burdened_household_rule": w_hh,
            "hh_missed": fn,
            "hh_wrongly_flagged": fp,
            "hh_net_difference": w_tract - w_hh,
            "share_tract_rule": w_tract / total if total else np.nan,
            "share_household_rule": w_hh / total if total else np.nan,
            "share_missed": fn / total if total else np.nan,
            "share_wrongly_flagged": fp / total if total else np.nan,
            "share_net_difference": (w_tract - w_hh) / total if total else np.nan,
        })
    return pd.DataFrame(rows)


# #####################################################################
# 5  ESTIMATION AND DIAGNOSTICS
# #####################################################################

def _family(name: str):
    """Return the statsmodels GLM family of a model family name.

    Parameters
    ----------
    name : str
        "gamma" or a binomial family ("binomial", "fractional").

    Returns
    -------
    statsmodels.genmod.families.Family
        Gamma with log link for "gamma", Binomial otherwise.
    """
    import statsmodels.api as sm
    if name == "gamma":
        return sm.families.Gamma(sm.families.links.Log())
    return sm.families.Binomial()


def design(d: pd.DataFrame, xcols: Sequence[str], controls: Sequence[str] = (),
           fe_col: str | None = None) -> tuple[np.ndarray, list[str]]:
    """Build the design matrix of a model.

    Parameters
    ----------
    d : pandas.DataFrame
        Sample.
    xcols : sequence of str
        Focal regressors.
    controls : sequence of str, optional
        Control columns.
    fe_col : str or None, optional
        Fixed-effect column; no fixed effects when None.

    Returns
    -------
    X : numpy.ndarray
        Columns const, the focal regressors, the controls, then one dummy
        per value of `fe_col` with the first dropped.
    names : list of str
        Column names of `X`.
    """
    import statsmodels.api as sm
    Xdf = d[[*xcols, *controls]].astype(float)
    if fe_col is not None:
        fe = pd.get_dummies(d[fe_col].astype(str), prefix="fe", drop_first=True,
                            dtype=float)
        Xdf = pd.concat([Xdf, fe], axis=1)
    X = sm.add_constant(Xdf.to_numpy(dtype=float), has_constant="add")
    return X, ["const", *Xdf.columns]


def fit_model(frame: pd.DataFrame, ycol: str, xcols: Sequence[str],
              family: str, controls: Sequence[str] = (),
              fe_col: str | None = None):
    """Fit one model, cluster-robust on county.

    Parameters
    ----------
    frame : pandas.DataFrame
        Sample with county, the outcome and the regressors.
    ycol : str
        Outcome column.
    xcols : sequence of str
        Focal regressors.
    family : str
        "ols", "binomial", "fractional" or "gamma".
    controls : sequence of str, optional
        Control columns.
    fe_col : str or None, optional
        Fixed-effect column; no fixed effects when None.

    Returns
    -------
    fitted : tuple or None
        (results, design frame, county groups); None when the model is not
        estimated.
    reason : str or None
        Why the model was not estimated: fewer than 100 usable rows, a
        fractional outcome outside [0, 1] or a non-positive Gamma outcome.
    """
    import statsmodels.api as sm
    cols = ["county", ycol, *xcols, *controls, *([fe_col] if fe_col else [])]
    d = frame[cols].replace([np.inf, -np.inf], np.nan).dropna()
    if len(d) < 100:
        return None, f"only {len(d)} usable rows"
    y = d[ycol].to_numpy(dtype=float)
    X, _ = design(d, xcols, controls, fe_col)
    g = pd.factorize(d["county"])[0]
    if family == "fractional" and (y.min() < 0 or y.max() > 1):
        return None, "outcome outside [0, 1]"
    if family == "gamma" and y.min() <= 0:
        return None, f"{int((y <= 0).sum())} non-positive outcome value(s)"
    kw = {"cov_type": "cluster", "cov_kwds": {"groups": g}}
    if family == "ols":
        res = sm.OLS(y, X).fit(**kw)
    else:
        res = sm.GLM(y, X, family=_family(family)).fit(**kw)
    return (res, d, g), None


def deviance(res) -> float:
    """Return the deviance of a fit.

    Parameters
    ----------
    res : statsmodels results
        Fitted GLM or OLS results.

    Returns
    -------
    float
        A GLM's own deviance, or the residual sum of squares of an OLS fit
        (the Gaussian deviance; H7b is an OLS level model).
    """
    return float(res.deviance if hasattr(res, "deviance") else res.ssr)


FAMILY_LABEL = {
    "ols": "OLS",
    "binomial": "GLM Binomial (logit)",
    "fractional": "fractional logit (Papke-Wooldridge)",
    "gamma": "GLM Gamma (log link)",
}


def coefficient_rows(hyp: str, label: str, ycol: str, xcols: Sequence[str],
                     family: str, res, n: int, n_counties: int,
                     controls: Sequence[str] = (),
                     spec: str = "linear",
                     joint_terms: Sequence[str] | None = None) -> list[dict]:
    """Build the coefficient-table rows of one fit.

    Parameters
    ----------
    hyp : str
        Model id.
    label : str
        Outcome label.
    ycol : str
        Outcome column.
    xcols : sequence of str
        Focal regressors, in design order.
    family : str
        Model family, a key of FAMILY_LABEL.
    res : statsmodels results
        Fitted results.
    n : int
        Sample size.
    n_counties : int
        Number of county clusters.
    controls : sequence of str, optional
        Controls, in design order.
    spec : str, default "linear"
        Poverty form.
    joint_terms : sequence of str or None, optional
        Regressors of the JOINT Wald row; the focal regressors when None.

    Returns
    -------
    list of dict
        One row per regressor (const, focal, controls), a JOINT row when
        `joint_terms` has more than one term, and a STATE_FE row, the joint
        Wald test of every fixed-effect dummy, when the fit has any.
        ci95_low and ci95_high are the results' own conf_int(CI_ALPHA) on
        the county-clustered covariance, NaN on the Wald rows.
    """
    names = ["const", *xcols, *controls]
    ci = np.asarray(res.conf_int(alpha=CI_ALPHA), dtype=float)
    rows = []
    for j, nm in enumerate(names):
        rows.append({
            "hypothesis": hyp, "spec": spec, "outcome": ycol, "outcome_label": label,
            "model": FAMILY_LABEL[family], "term": nm,
            "coef": float(res.params[j]), "se": float(res.bse[j]),
            "z": float(res.params[j] / res.bse[j]) if res.bse[j] else np.nan,
            "p_two_sided": float(res.pvalues[j]),
            "ci95_low": float(ci[j, 0]), "ci95_high": float(ci[j, 1]),
            "n": n, "n_counties": n_counties,
        })
    joint = list(xcols if joint_terms is None else joint_terms)
    if len(joint) > 1:
        k = len(res.params)
        R = np.zeros((len(joint), k))
        for i, term in enumerate(joint):
            R[i, 1 + list(xcols).index(term)] = 1.0
        w = res.wald_test(R, scalar=True)
        rows.append({
            "hypothesis": hyp, "spec": spec, "outcome": ycol, "outcome_label": label,
            "model": FAMILY_LABEL[family], "term": "JOINT",
            "coef": np.nan, "se": np.nan, "z": float(w.statistic),
            "p_two_sided": float(w.pvalue), "ci95_low": np.nan, "ci95_high": np.nan,
            "n": n, "n_counties": n_counties,
        })
    k = len(res.params)
    first_fe = 1 + len(xcols) + len(controls)
    if k > first_fe:
        R = np.zeros((k - first_fe, k))
        for i in range(k - first_fe):
            R[i, first_fe + i] = 1.0
        w = res.wald_test(R, scalar=True)
        rows.append({
            "hypothesis": hyp, "spec": spec, "outcome": ycol, "outcome_label": label,
            "model": FAMILY_LABEL[family], "term": "STATE_FE",
            "coef": np.nan, "se": np.nan, "z": float(w.statistic),
            "p_two_sided": float(w.pvalue), "ci95_low": np.nan, "ci95_high": np.nan,
            "n": n, "n_counties": n_counties,
        })
    return rows


def diagnostic_errors() -> tuple[type[BaseException], ...]:
    """Return the numerical failures a diagnostic may meet.

    These are a singular matrix, a perfectly separated or degenerate
    auxiliary fit, and a decile split that cannot be made. `diagnostics`
    records them in diag_failures; anything else is a programming error and
    raises.

    Returns
    -------
    tuple of type
        The exception classes.
    """
    from statsmodels.tools.sm_exceptions import MissingDataError, PerfectSeparationError
    return (np.linalg.LinAlgError, ValueError, ZeroDivisionError, FloatingPointError,
            PerfectSeparationError, MissingDataError)


def diagnostics(res, d: pd.DataFrame, ycol: str, xcols: Sequence[str],
                family: str, g: np.ndarray, controls: Sequence[str] = (),
                fe_col: str | None = None,
                vif_each: bool = False) -> dict:
    """Run the six diagnostics on the full design the model was fitted on.

    The checks are fit (R2 for OLS; deviance and Pearson dispersion for a
    GLM), the share of the squared residuals in the largest 1/10/100,
    Cook's D from a plain refit (influence is a property of the design,
    not of the standard errors), a Pregibon link test (GLM) or RESET on
    fitted^2 and fitted^3 with county-clustered covariance, VIF, and
    calibration by decile of the fitted value.

    Parameters
    ----------
    res : statsmodels results
        Fitted results.
    d : pandas.DataFrame
        Design frame of the fit.
    ycol : str
        Outcome column.
    xcols : sequence of str
        Focal regressors.
    family : str
        Model family.
    g : numpy.ndarray
        County cluster codes.
    controls : sequence of str, optional
        Controls.
    fe_col : str or None, optional
        Fixed-effect column.
    vif_each : bool, default False
        Add one vif_<regressor> per focal regressor.

    Returns
    -------
    dict
        The numbers. VIF covers the focal regressors and the controls, not
        the fixed-effect dummies. A check that fails numerically
        (`diagnostic_errors`) leaves its numbers NaN and is named in
        diag_failures, which is "" when every check ran.
    """
    import statsmodels.api as sm
    errors = diagnostic_errors()
    failures: list[str] = []
    y = d[ycol].to_numpy(dtype=float)
    X, _ = design(d, xcols, controls, fe_col)
    n = len(y)
    out: dict[str, object] = {}
    fitted = np.asarray(res.fittedvalues, dtype=float)

    if family == "ols":
        resid = np.asarray(res.resid, dtype=float)
        out["r2"] = float(res.rsquared)
        out["dispersion"] = np.nan
        out["deviance"] = np.nan
    else:
        resid = np.asarray(res.resid_deviance, dtype=float)
        out["r2"] = np.nan
        out["deviance"] = float(res.deviance)
        out["dispersion"] = float(res.pearson_chi2) / float(res.df_resid)

    sq = resid ** 2
    tot = float(np.nansum(sq))
    o = np.argsort(-sq)
    for k in (1, 10, 100):
        out[f"resid_share_top{k}"] = (float(np.nansum(sq[o[:k]])) / tot
                                      if tot > 0 else np.nan)

    cook = None
    try:
        plain = (sm.OLS(y, X).fit() if family == "ols"
                 else sm.GLM(y, X, family=_family(family)).fit())
        cook = np.asarray(plain.get_influence().cooks_distance[0], dtype=float)
        out["cooks_max"] = float(np.nanmax(cook))
        out["cooks_n_above_4n"] = int(np.nansum(cook > 4.0 / n))
    except errors as exc:
        out["cooks_max"] = np.nan
        out["cooks_n_above_4n"] = np.nan
        failures.append(f"cooks: {type(exc).__name__}: {exc}")

    try:
        if family == "ols":
            # RESET exactly as statsmodels linear_reset(power=3, test_type="fitted"), built
            # here because linear_reset (statsmodels 0.14.6) does not pass cov_kwargs on to
            # OLS.fit and so cannot use the county-clustered covariance.
            Z = np.column_stack([X, fitted ** 2, fitted ** 3])
            aux = sm.OLS(y, Z).fit(cov_type="cluster", cov_kwds={"groups": g})
            k = X.shape[1]
            R = np.zeros((2, Z.shape[1]))
            R[0, k] = 1.0
            R[1, k + 1] = 1.0
            w = aux.wald_test(R, scalar=True)
            out["form_test"] = "RESET"
            out["form_stat"] = float(w.statistic)
            out["form_p"] = float(w.pvalue)
        else:
            eta = np.asarray(res.predict(which="linear"), dtype=float)
            Z = sm.add_constant(np.column_stack([eta, eta ** 2]))
            aux = sm.GLM(y, Z, family=_family(family)).fit(cov_type="cluster",
                                                           cov_kwds={"groups": g})
            out["form_test"] = "Pregibon link"
            out["form_stat"] = float(aux.params[2])
            out["form_p"] = float(aux.pvalues[2])
    except errors as exc:
        out["form_test"], out["form_stat"], out["form_p"] = "n/a", np.nan, np.nan
        failures.append(f"form: {type(exc).__name__}: {exc}")

    out["vif_max"] = np.nan
    n_reg = len(xcols) + len(controls)
    if n_reg > 1:
        try:
            from statsmodels.stats.outliers_influence import variance_inflation_factor as vif
            out["vif_max"] = float(max(vif(X, j + 1)
                                       for j in range(n_reg)))
            if vif_each:
                for j, nm in enumerate(xcols):
                    out[f"vif_{nm}"] = float(vif(X, j + 1))
        except errors as exc:
            failures.append(f"vif: {type(exc).__name__}: {exc}")

    cal = None
    try:
        q = pd.qcut(pd.Series(fitted), 10, duplicates="drop", labels=False)
        c = pd.DataFrame({"q": q, "obs": y, "pred": fitted})
        cal = c.groupby("q", observed=True).agg(obs=("obs", "mean"),
                                                pred=("pred", "mean"))
        gap = (np.abs(cal["obs"] - cal["pred"])
               / np.where(np.abs(cal["pred"]) > 0, np.abs(cal["pred"]), np.nan))
        out["calibration_max_rel_gap"] = float(np.nanmax(gap))
    except errors as exc:
        out["calibration_max_rel_gap"] = np.nan
        failures.append(f"calibration: {type(exc).__name__}: {exc}")

    out["diag_failures"] = "; ".join(failures)
    return out


# #####################################################################
# 6  FIGURES
# #####################################################################

#: Outcomes in USD whose diagnostic figures plot fitted and calibration values
#: in USD thousand: column -> (multiplier, unit).
DIAG_SCALE: dict[str, tuple[float, str]] = {
    "mean_cov_y1": (1e-3, GL.USD_THOUSAND),
    "mean_dedb_y1": (1e-3, GL.USD_THOUSAND),
}


def draw_misclassification(mis: pd.DataFrame, path: str) -> None:
    """Draw the MIS figure.

    The figure shows, by burden threshold, the share of households the
    tract-median rule misses or wrongly flags, and the absolute net
    difference. The file is recorded in FIGURES_WRITTEN.

    Parameters
    ----------
    mis : pandas.DataFrame
        The table of `misclassification`.
    path : str
        PNG path.
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    x = mis["threshold"]
    ax.plot(x, 100 * mis["share_missed"], "o-",
            label="missed by the tract rule")
    ax.plot(x, 100 * mis["share_wrongly_flagged"], "s-",
            label="wrongly flagged")
    ax.plot(x, 100 * mis["share_net_difference"].abs(), "^--",
            label="net difference")
    ax.set_xlabel(f"burden threshold, {GL.abbr('FIAR')} (premium / income)")
    ax.set_ylabel(f"share of households ({GL.PCT})")
    ax.set_title("Households the tract-median rule misclassifies, "
                 "by burden threshold")
    ax.legend(frameon=False, fontsize=8)
    foot = GL.wrap("Misclassification appendix (MIS). Household "
                   f"{GL.abbr('FIAR')}: tract median premium / income-bracket "
                   "midpoint (B19001). Descriptive.", fig.get_figwidth(), 8)
    fig.text(0.5, 0.005, foot, ha="center", va="bottom", fontsize=GL.STYLE_ANNOT)
    fig.tight_layout(rect=(0, 0.01 + GL.text_height(foot, fig.get_figheight(), 8), 1, 1))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=150)
    FIGURES_WRITTEN.append(path)
    plt.close(fig)


# (column) -> (panel title, multiplier, unit) for the result figures
PANEL_UNITS: dict[str, tuple[str, float, str]] = {
    "has_policy":        (GL.label("presence", False), 100.0, GL.UNIT["presence"]),
    "max_share_y1":      (GL.label("coverage_max_share", False), 100.0,
                          GL.UNIT["coverage_max_share"]),
    "mean_cov_y1":       (GL.label("coverage", False), 1e-3, GL.USD_THOUSAND),
    "share_contents_y1": (GL.label("contents", False), 100.0, GL.UNIT["contents"]),
    "mean_dedb_y1":      (GL.label("deductible_building", False), 1.0,
                          GL.UNIT["deductible_building"]),
    "CER":               (GL.label("CER", False), 100.0, GL.UNIT["CER"]),
    "CDI":               (GL.label("CDI", False), 100.0, GL.UNIT["CDI"]),
    "CTU":               (GL.label("CTU", False), 100.0, GL.UNIT["CTU"]),
    "DII_building":      (GL.label("DII_building", False), 100.0,
                          GL.UNIT["DII_building"]),
    "crs_discount_share": (GL.label("crs_discount_share", False), 100.0,
                           GL.UNIT["crs_discount_share"]),
    "crs_depth":         (GL.label("crs_class_depth", False), 1.0,
                          GL.UNIT["crs_class_depth"]),
    "presence_exit":     (GL.label("presence_exit", False), 100.0,
                          GL.UNIT["presence_exit"]),
}
#: Change-figure panels whose quantity is a rate over the period, not a change
#: of a level: the axis names the period without "change".
RATE_PANELS: frozenset[str] = frozenset({"presence_exit"})
MIN_BIN_N: int = 30   # a share class with fewer tracts is not drawn
Z95: float = 1.96     # every whisker is a 95 % confidence interval
#: The bin-mean CI of every result figure: county-clustered, from 11c's
#: cluster_mean.
CI_KEY: str = "mean_county_cluster"
#: Model curves run between these quantiles of the panel's poverty share.
CURVE_QUANTILES: tuple[float, float] = (0.05, 0.95)


@functools.lru_cache(maxsize=1)
def _cluster_mean():
    """Load 11c's cluster_mean, the one county-clustered mean of SQ3.

    The load is lazy because 11c loads this module.

    Returns
    -------
    callable
        The function cluster_mean (OLS on a constant, cluster-robust on
        county).
    """
    return core_io.load_sibling("11c_SQ3_group_means.py",
                                "_group_means_for_sq3_equity").cluster_mean


def _bin_means(d: pd.DataFrame, xcol: str, ycol: str, bins) -> pd.DataFrame:
    """Compute bin means with a county-clustered standard error.

    Parameters
    ----------
    d : pandas.DataFrame
        Sample with county, `xcol` and `ycol`.
    xcol : str
        Column whose bin mean is the x position.
    ycol : str
        Outcome column.
    bins : pandas.Series
        Bin of each row.

    Returns
    -------
    pandas.DataFrame
        Per bin: x (mean of `xcol`), y (mean of `ycol`), n and se, the
        county-clustered standard error of the `ycol` mean.
    """
    cm = _cluster_mean()
    rows = {}
    for key, g in d.groupby(bins, observed=True):
        n, m, se = cm(g[ycol], g["county"])
        rows[key] = {"x": float(g[xcol].mean()), "y": m, "n": n, "se": se}
    return pd.DataFrame.from_dict(rows, orient="index", columns=["x", "y", "n", "se"])


def _curve_range_note() -> str:
    """Describe the poverty range the model curves cover.

    Returns
    -------
    str
        Footnote fragment naming the CURVE_QUANTILES as percentiles.
    """
    lo, hi = (int(round(100 * q)) for q in CURVE_QUANTILES)
    return (f"drawn from the {lo}th to the {hi}th percentile of the "
            f"{GL.label('poverty', False)}")


CURVE_NOTE: str = (f"Model curve: average prediction over the fitted sample with "
                   f"the {GL.label('poverty', False)} set to each value; each tract "
                   f"keeps its own controls and State; {_curve_range_note()}. "
                   f"Whiskers: {GL.ci(CI_KEY)}.")


def h4_curve_note(best: dict) -> str:
    """Write the H4 figure footnote with the form drawn in each panel.

    Parameters
    ----------
    best : dict
        Each H4 panel's model mapped to its lowest-AIC poverty form.

    Returns
    -------
    str
        The footnote text.
    """
    forms = ", ".join(f"{h} {best.get(h, 'none')}" for h in sorted(best))
    return (f"Model curve per panel: the {GL.label('poverty', False)} form (linear, "
            f"log, quadratic) with the lowest AIC, read from best_spec_by_aic in "
            f"sq3_diagnostics.csv ({forms}); the preregistered form is linear, all "
            f"three are in sq3_coefficients.csv. Average prediction over the fitted "
            f"sample with the {GL.label('poverty', False)} set to each value; each "
            f"tract keeps its own controls and State; {_curve_range_note()}. "
            f"Whiskers: {GL.ci(CI_KEY)}.")


def draw_poverty_panels(t: pd.DataFrame, fits: dict, hyps: Sequence[str],
                        title: str, path: str, zero_line: bool,
                        specs: Sequence[str] = ("linear",),
                        note: str = CURVE_NOTE,
                        best: dict | None = None) -> None:
    """Draw one panel per hypothesis against the poverty rate.

    Each panel shows 20 poverty-quantile bin means with their 95 %
    county-clustered confidence intervals and the fitted model's curve. At
    each poverty value the curve sets poverty to that value for every tract
    in the fitted sample, keeps each tract's own controls and State, and
    averages the predictions on the response scale (the construction of an
    average partial effect; for OLS it equals the prediction at the means).
    The file is recorded in FIGURES_WRITTEN.

    Parameters
    ----------
    t : pandas.DataFrame
        Tract table.
    fits : dict
        Map hypothesis -> poverty form -> {"res", "X"} of the fits.
    hyps : sequence of str
        Hypotheses, one panel each, in MODELS order.
    title : str
        Figure title.
    path : str
        PNG path.
    zero_line : bool
        Draw a zero line and label the y axis as a change over the period.
    specs : sequence of str, default ("linear",)
        Poverty forms drawn.
    note : str, default CURVE_NOTE
        Footnote text before the panel list.
    best : dict or None, optional
        Map hypothesis -> form; overrides `specs` per panel.
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rows = [m for m in MODELS if m[0] in hyps]
    fig, axes = plt.subplots(1, len(rows), figsize=(3.9 * len(rows), 3.8))
    axes = np.atleast_1d(axes)
    for ax, (hyp, _lab, ycol, _x, _fam, samp, _ctl) in zip(axes, rows, strict=False):
        name, k, unit = PANEL_UNITS[ycol]
        d = select_sample(t, samp)[["poverty", "county", ycol]].replace(
            [np.inf, -np.inf], np.nan).dropna()
        if len(d) >= 100:
            gg = _bin_means(d, "poverty", ycol,
                            pd.qcut(d["poverty"], 20, duplicates="drop"))
            ax.errorbar(100 * gg["x"], k * gg["y"], yerr=k * Z95 * gg["se"],
                        fmt="o", ms=3.5, lw=0.9, capsize=2, color="C0",
                        label=f"bin mean, 20 {GL.label('poverty', False)} bins "
                              f"(95 % CI)")
            if hyp in fits:
                p = np.linspace(d["poverty"].quantile(CURVE_QUANTILES[0]),
                                d["poverty"].quantile(CURVE_QUANTILES[1]), 100)
                drawn = (best[hyp],) if best and hyp in best else specs
                for spec, fit in fits[hyp].items():
                    if spec not in drawn:
                        continue
                    cols, values = POVERTY_SPECS[spec]
                    colour, style, name_ = CURVE_STYLE[spec]
                    curve = []
                    for pv in p:
                        Xp = fit["X"].copy()
                        # the poverty columns follow const (design order)
                        Xp[:, 1:1 + len(cols)] = values(pv)
                        curve.append(float(np.mean(fit["res"].predict(Xp))))
                    ax.plot(100 * p, k * np.asarray(curve), color=colour,
                            linestyle=style, lw=1.6, label=name_)
        if zero_line:
            ax.axhline(0.0, color="0.6", lw=0.8)
        ax.set_xlabel(GL.label("poverty"))
        # a change panel (H5) names its quantity on the axis: one quantity, one unit
        # (a rate over the period, such as presence exit, is not a "change")
        if zero_line:
            what = "" if ycol in RATE_PANELS else "change "
            ax.set_ylabel(f"{what}{GL.period(*run_years())} ({unit})")
        else:
            ax.set_ylabel(unit)
        ax.set_title(GL.cap(name), fontsize=GL.STYLE_PANEL)
    axes[0].legend(frameon=False, fontsize=8, loc="best")
    fig.suptitle(title, fontsize=11)
    sign = GL.sign_note([m[2] for m in rows]) if zero_line else ""
    foot = GL.wrap(f"{note} {sign} Panels, left to right: models "
                   f"{', '.join(m[0] for m in rows)}.".replace("  ", " "),
                   fig.get_figwidth(), 8)
    fig.text(0.5, 0.01, foot, ha="center", va="bottom", fontsize=GL.STYLE_ANNOT)
    fig.tight_layout(rect=(0, 0.02 + GL.text_height(foot, fig.get_figheight(), 8), 1, 1))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=150)
    FIGURES_WRITTEN.append(path)
    plt.close(fig)


# spec -> (colour, line style, legend label)
CURVE_STYLE: dict[str, tuple[str, str, str]] = {
    "linear": ("C3", "-", "model curve, linear (preregistered)"),
    "log": ("C3", "-", f"model curve, log({GL.label('poverty', False)} + 1)"),
    "quadratic": ("C1", ":", "model curve, quadratic"),
}


def h6_side_by_side(coef: pd.DataFrame) -> pd.DataFrame:
    """Set H6a-d without and with the poverty control side by side.

    Parameters
    ----------
    coef : pandas.DataFrame
        Coefficient table of this run.

    Returns
    -------
    pandas.DataFrame
        One row per hypothesis and term (the four shares, poverty, and
        JOINT over the four shares), with coef, se, z, p_two_sided and n
        of both specifications.
    """
    rows = []
    for x in "abcd":
        base, pov = f"H6{x}", f"H6{x}-P"
        a = coef[(coef["hypothesis"] == base) & (coef["spec"] == "linear")].set_index("term")
        b = coef[(coef["hypothesis"] == pov) & (coef["spec"] == "linear")].set_index("term")
        if a.empty and b.empty:
            continue
        for term in (*RACE_SHARES, "poverty", "JOINT"):
            row = {"hypothesis": base, "outcome": (a if not a.empty else b)["outcome"].iloc[0],
                   "term": term}
            for tag, src in (("without_poverty", a), ("with_poverty", b)):
                hit = src.loc[term] if term in src.index else None
                for col in ("coef", "se", "z", "p_two_sided", "n"):
                    row[f"{col}_{tag}"] = (float(hit[col]) if hit is not None
                                           else np.nan)
            rows.append(row)
    return pd.DataFrame(rows)


@functools.cache
def verdict_words() -> dict[str, str]:
    """Return the verdict words of 10b_SQ2_robustness.

    SQ2 and SQ3 thus say the same thing in the same words. 10b is loaded on
    first use, never at import.

    Returns
    -------
    dict
        "supported", "contradicted", "not supported" and "descriptive"
        (the no-verdict marker) mapped to H2's words.
    """
    rob = core_io.load_sibling("10b_SQ2_robustness.py", "_rob_for_sq3_verdicts")
    return {"supported": rob.H2_VERDICT_SUPPORTED,
            "contradicted": rob.H2_VERDICT_CONTRADICTED,
            "not supported": rob.H2_VERDICT_NOT_SUPPORTED,
            "descriptive": rob.H2_VERDICT_DESCRIPTIVE}


def assign_verdict(coef: float, p: float, direction: str,
                   alpha: float = VERDICT_ALPHA) -> str:
    """Assign the verdict of one focal estimate under THE VERDICT RULE.

    Parameters
    ----------
    coef : float
        Focal coefficient; ignored when undirected, NaN for a joint test.
    p : float
        Two-sided p-value.
    direction : str
        NEGATIVE, POSITIVE or UNDIRECTED.
    alpha : float, default VERDICT_ALPHA
        Level, applied strictly: p == alpha is not significant.

    Returns
    -------
    str
        One of the three verdict words.

    Raises
    ------
    ValueError
        If `direction` is unknown.
    """
    w = verdict_words()
    if not np.isfinite(p) or p >= alpha:
        return w["not supported"]
    if direction == UNDIRECTED:
        return w["supported"]
    if direction not in (NEGATIVE, POSITIVE):
        raise ValueError(f"unknown direction {direction!r}")
    if not np.isfinite(coef) or coef == 0:
        return w["not supported"]
    stated = coef < 0 if direction == NEGATIVE else coef > 0
    return w["supported"] if stated else w["contradicted"]


def verdict_rows(coef: pd.DataFrame, h6: pd.DataFrame | None) -> pd.DataFrame:
    """Build sq3_verdicts.csv from the fitted coefficients.

    The focal estimate is the linear poverty row for H4, H5, H7 and EXIT.
    For H6a-d and H6a-P..H6d-P it is the JOINT Wald p of the H6-poverty
    table, which must equal the coefficient table's JOINT row; H6b-USD,
    which is not in that table, uses its JOINT row. No model is re-fitted.

    Parameters
    ----------
    coef : pandas.DataFrame
        Coefficient table of this run.
    h6 : pandas.DataFrame or None
        H6-poverty table; None in a pass, which fits no H6 model.

    Returns
    -------
    pandas.DataFrame
        In VERDICT_COLUMNS, one verdict row per fitted model in MODELS
        order and, for the primary H6 models, one row per share with its
        sign and p and no verdict.

    Raises
    ------
    AssertionError
        If the two tables disagree on a JOINT p.
    """
    lin = coef[coef["spec"] == "linear"]
    fitted = set(lin["hypothesis"])
    rows: list[dict] = []

    def row(hyp: str, r: pd.Series, term: str, p: float, verdict: str) -> dict:
        rl = role(hyp)
        return {"hypothesis": hyp, "role": VERDICT_ROLE.get(rl, rl),
                "outcome": r["outcome"], "term": term,
                "expected_direction": DIRECTION[hyp],
                "coef": float(r["coef"]), "se": float(r["se"]), "p": float(p),
                "n": int(r["n"]), "verdict": verdict,
                "registration": REGISTRATION.get(hyp, ""), "rule": VERDICT_RULE}

    for hyp, _lab, _y, xcols, *_ in MODELS:
        if hyp not in fitted:
            continue
        m = lin[lin["hypothesis"] == hyp].set_index("term")
        if len(xcols) > 1:                             # H6: the joint Wald test
            r = m.loc["JOINT"]
            p = float(r["p_two_sided"])
            base, pov = hyp.removesuffix("-P"), hyp.endswith("-P")
            if h6 is not None and base in set(h6["hypothesis"]):
                hit = h6[(h6["hypothesis"] == base) & (h6["term"] == "JOINT")].iloc[0]
                p6 = float(hit["p_two_sided_with_poverty" if pov
                               else "p_two_sided_without_poverty"])
                if p6 != p:
                    raise AssertionError(f"{hyp}: the H6-poverty table's JOINT p {p6} "
                                         f"is not the coefficient table's {p}")
                p = p6
            rows.append(row(hyp, r, "JOINT", p,
                            assign_verdict(np.nan, p, DIRECTION[hyp])))
            if role(hyp) == "primary":                 # info: each share, no verdict
                for share in RACE_SHARES:
                    s_r = m.loc[share]
                    rows.append(row(hyp, s_r, share, float(s_r["p_two_sided"]),
                                    verdict_words()["descriptive"]))
        else:
            r = m.loc[xcols[0]]
            rows.append(row(hyp, r, xcols[0], float(r["p_two_sided"]),
                            assign_verdict(float(r["coef"]), float(r["p_two_sided"]),
                                           DIRECTION[hyp])))
    return pd.DataFrame(rows, columns=list(VERDICT_COLUMNS))


# #####################################################################
# 7  AVERAGE MARGINAL EFFECTS OF THE LOGITS
# #####################################################################
# sq3_marginal_effects.csv carries the AME of every regressor of the binomial
# and fractional logits, in every poverty form fitted: statsmodels
# get_margeff(at="overall", method="dydx") on the fitted GLM, on the same
# county-clustered covariance as the coefficients, with a 95 % CI. A pass
# writes the table for EXIT.

#: The binomial and fractional logits whose AMEs sq3_marginal_effects.csv carries.
AME_HYPS: tuple[str, ...] = ("H4a", "H4b", "H4c", "H7a", "EXIT", "EXIT-nosize",
                             "EXIT-2", "H6a", "H6b", "H6c", "H6a-P", "H6b-P", "H6c-P")
#: The outcome as the scale text names it.
AME_OUTCOME_NOUN: dict[str, str] = {
    "has_policy": "presence",
    "max_share_y1": GL.label("coverage_max_share", False),
    "share_contents_y1": GL.label("contents", False),
    "crs_discount_share": GL.label("crs_discount_share", False),
    "presence_exit": "presence exit",
}
#: Regressors in log points (log1p of a count or a loss, log of poverty % + 1,
#: log of the policies at the first year end).
AME_LOG_TERMS: frozenset[str] = frozenset({"log_owner_occ", "flood_eal",
                                           "log_poverty_pct1", "log_n_policies_y0"})


def _ame_term_noun(term: str) -> str:
    """Name a regressor in the AME scale text.

    Parameters
    ----------
    term : str
        Regressor column.

    Returns
    -------
    str
        Its label; the column name itself when it has none.
    """
    if term == "poverty":
        return GL.label("poverty", False)
    if term in RACE_SHARES:
        key = next(k for k, c in GL.RACE_COLUMN.items() if c == term)
        return f"{GL.label(key, False)} share"
    return {"log_owner_occ": "owner-occupied units (log1p)",
            "flood_eal": f"{GL.label('flood_eal_short', False)} (log1p)",
            "log_poverty_pct1": f"({GL.label('poverty', False)} in % + 1)",
            "log_n_policies_y0": "policies in force at the first year end (log)",
            }.get(term, term)


def ame_scale(ycol: str, term: str, total: bool = False) -> tuple[float, str]:
    """Return the scale of an AME row.

    The outcome is a 0-1 share or probability, written in pp. A share
    regressor is per pp of the share, which leaves the 0-1 dydx unchanged;
    a log regressor is per log point (x 100).

    Parameters
    ----------
    ycol : str
        Outcome column.
    term : str
        Regressor column.
    total : bool, default False
        Mark the quadratic total effect in the text.

    Returns
    -------
    multiplier : float
        Factor applied to the 0-1 dydx.
    text : str
        Scale text.
    """
    outcome = AME_OUTCOME_NOUN.get(ycol, ycol)
    if term in AME_LOG_TERMS:
        return 100.0, f"pp of {outcome} per log point of {_ame_term_noun(term)}"
    text = f"pp of {outcome} per pp of {_ame_term_noun(term)}"
    return 1.0, text + ("; total effect, linear + quadratic" if total else "")


def quadratic_total_ame(res, X: np.ndarray, p_col: int = 1,
                        q_col: int = 2) -> tuple[float, float]:
    """Compute the total poverty AME of a quadratic logit-link GLM.

    The AME is mean(mu (1 - mu) (b_p + 2 b_q p)) over the fitted sample.
    The SE is by the delta method on the results' own county-clustered
    covariance, with a central-difference gradient.

    Parameters
    ----------
    res : statsmodels results
        Fitted GLM.
    X : numpy.ndarray
        Its design matrix.
    p_col : int, default 1
        Column of poverty.
    q_col : int, default 2
        Column of poverty^2.

    Returns
    -------
    ame : float
        Total derivative d mean / d poverty.
    se : float
        Its standard error.
    """
    X = np.asarray(X, dtype=float)
    beta = np.asarray(res.params, dtype=float)
    p = X[:, p_col]

    def ame(b: np.ndarray) -> float:
        mu = 1.0 / (1.0 + np.exp(-(X @ b)))
        return float(np.mean(mu * (1.0 - mu) * (b[p_col] + 2.0 * b[q_col] * p)))

    grad = np.zeros_like(beta)
    for j in range(len(beta)):
        h = 1e-6 * max(1.0, abs(beta[j]))
        up, dn = beta.copy(), beta.copy()
        up[j] += h
        dn[j] -= h
        grad[j] = (ame(up) - ame(dn)) / (2.0 * h)
    se = float(np.sqrt(grad @ np.asarray(res.cov_params(), dtype=float) @ grad))
    return ame(beta), se


def marginal_effect_rows(hyp: str, spec: str, ycol: str, xcols: Sequence[str],
                         res, X: np.ndarray, n: int,
                         controls: Sequence[str] = ()) -> list[dict]:
    """Build the AME rows of one fitted logit-link GLM.

    In the quadratic poverty form the single poverty row is the total
    derivative of `quadratic_total_ame`, with CI AME -/+ z(1 - CI_ALPHA/2)
    * SE (normal, as its p); every other row takes get_margeff's
    conf_int(CI_ALPHA).

    Parameters
    ----------
    hyp : str
        Model id.
    spec : str
        Poverty form.
    ycol : str
        Outcome column.
    xcols : sequence of str
        Focal regressors, in design order.
    res : statsmodels results
        Fitted GLM.
    X : numpy.ndarray
        Its design matrix.
    n : int
        Sample size.
    controls : sequence of str, optional
        Controls, in design order.

    Returns
    -------
    list of dict
        One row per focal regressor and control, in AME_COLUMNS.
    """
    from scipy import stats
    rows = []
    terms = [*xcols, *controls]
    m = res.get_margeff(at="overall", method="dydx")
    m_ci = np.asarray(m.conf_int(alpha=CI_ALPHA), dtype=float)
    z_crit = float(stats.norm.ppf(1.0 - CI_ALPHA / 2.0))
    for j, term in enumerate(terms):
        if spec == "quadratic" and term == "poverty_sq":
            continue
        if spec == "quadratic" and term == "poverty":
            a, se = quadratic_total_ame(res, X, 1 + j, 1 + terms.index("poverty_sq"))
            k, scale = ame_scale(ycol, term, total=True)
            p = float(2.0 * stats.norm.sf(abs(a / se))) if se > 0 else np.nan
            lo, hi = a - z_crit * se, a + z_crit * se
        else:
            a, se = float(m.margeff[j]), float(m.margeff_se[j])
            k, scale = ame_scale(ycol, term)
            p = float(m.pvalues[j])
            lo, hi = float(m_ci[j, 0]), float(m_ci[j, 1])
        rows.append({"hypothesis": hyp, "spec": spec, "term": term, "ame": k * a,
                     "se": k * se, "p": p, "ci95_low": k * lo, "ci95_high": k * hi,
                     "n": n, "scale": scale,
                     "registration": REGISTRATION.get(hyp, "")})
    return rows


# #####################################################################
# 8  THE STAGE
# #####################################################################

def policy_counts_2024(base_dir: str, context: str = SCRIPT
                       ) -> tuple[pd.DataFrame, dict]:
    """Count in-force policies per tract code at the POLICY_YEAR snapshot.

    The count is sq2_core.aggregate_outcome_year_ct_harmonised, the call
    11b_SQ3_coverage_gaps makes, with include_crs, so H7's CRS class counts
    come from the same rows and the same in-force predicate. Connecticut
    codes are renamed.

    Parameters
    ----------
    base_dir : str
        Root the inputs are read under.
    context : str, default SCRIPT
        Caller named in the Connecticut rename's messages.

    Returns
    -------
    counts : pandas.DataFrame
        Columns fips11, n_policies and CRS_COUNTS.
    report : dict
        Connecticut rename report.
    """
    import duckdb

    import sq2_core
    con = duckdb.connect()
    try:
        counts, report = sq2_core.aggregate_outcome_year_ct_harmonised(
            con, os.path.join(base_dir, IN_NFIP), POLICY_YEAR, False,
            os.path.join(base_dir, IN_CROSSWALK), os.path.join(base_dir, IN_CT_REL),
            context=context, include_crs=True)
    finally:
        con.close()
    counts = counts[["fips11", "n_policies", *CRS_COUNTS]].copy()
    counts["fips11"] = counts["fips11"].astype(str)
    return counts, report


def rescue_successor_set(counts: pd.DataFrame, base_dir: str) -> set[str]:
    """Return the 2020 tracts that succeed a retired 2010 code with policies.

    The set comes from 11b_SQ3_coverage_gaps's own rescue_successors and
    relationship reader, so it is the set 11b excludes;
    `flag_rescue_successors` applies it.

    Parameters
    ----------
    counts : pandas.DataFrame
        The 2024 counts of `policy_counts_2024`.
    base_dir : str
        Root the Census files are read under.

    Returns
    -------
    set of str
        Successor tract codes.
    """
    m11b = core_io.load_sibling("11b_SQ3_coverage_gaps.py", "_coverage_gaps_for_sq3")
    rel = m11b._read_relationship(os.path.join(base_dir, IN_CROSSWALK),
                                  os.path.join(base_dir, IN_CT_REL))
    return m11b.rescue_successors(rel, set(counts.loc[counts["n_policies"] > 0, "fips11"]))


def stage_inputs(base_dir: str, run_root: str | None = None
                 ) -> list[core_io.StageInput]:
    """Return every file this stage reads.

    Parameters
    ----------
    base_dir : str
        Repository root.
    run_root : str or None, optional
        Data root of a pass; `base_dir` when None.

    Returns
    -------
    list of core_io.StageInput
        In the primary run, the inputs of every model; in a pass only the
        two change-model files under `run_root`, because the level inputs
        belong to the primary run's H4, H6, H7 and MIS.
    """
    if not core_io.run_context().is_primary:
        r = lambda p: os.path.join(run_root or base_dir, p)  # noqa: E731
        return [core_io.StageInput(r(IN_DYN_UNIT), DYN_PRODUCER),
                core_io.StageInput(r(unit_panel_relpath()), "07b_tract_units.py")]
    j = lambda p: os.path.join(base_dir, p)  # noqa: E731
    return [
        core_io.StageInput(j(IN_NFIP), "03_nfip_filters_applied.py"),
        core_io.StageInput(j(IN_ACS), "06_acs_filters_applied.py"),
        core_io.StageInput(j(IN_RACE), "04b_acs_race_load.py"),
        core_io.StageInput(j(IN_DYN), DYN_PRODUCER),
        core_io.StageInput(j(IN_DYN_UNIT), DYN_PRODUCER),
        core_io.StageInput(j(unit_panel_relpath()), "07b_tract_units.py"),
        core_io.StageInput(j(IN_FIAR24), "09_SQ1_national.py"),
        core_io.StageInput(j(IN_NRI), "08_NRI.py"),
        core_io.StageInput(j(IN_CROSSWALK),
                           "(downloaded from the Census tract relationship files)"),
        core_io.StageInput(j(IN_CT_REL),
                           "(downloaded from the Census 2022 Connecticut relationship files)"),
    ]


def main(allow_dirty: bool = False, force: bool = False,
         base_dir: str = BASE_DIR, run_root: str = RUN_ROOT) -> None:
    """Fit the SQ3 models and write the tables, figures and manifest.

    The primary run fits MODELS and writes every table under
    output/tables/sq3/primary/ and the H4 and MIS figures under
    output/figures/sq3/. A pass fits PASS_MODELS only, so it writes no
    H6-poverty or MIS table, verdicts for its H5 and EXIT rows only, and no
    figure.

    Parameters
    ----------
    allow_dirty : bool, default False
        Run even though the git working tree is dirty; the manifest records
        it.
    force : bool, default False
        Run even though a declared input is stale; the manifest records it.
    base_dir : str, default BASE_DIR
        Repository root.
    run_root : str, default RUN_ROOT
        Root the outputs are written under; `base_dir` in the primary run.
    """
    core_io.utf8_console()
    FIGURES_WRITTEN.clear()
    started = time.time()
    label = SCRIPT
    # Outputs under run_root (== base_dir in the primary run).
    tables_dir = os.path.join(run_root, OUT_TABLES)
    figures_dir = os.path.join(run_root, OUT_FIGURES)

    git = core_io.require_clean_working_tree(base_dir, allow_dirty, label)
    inputs = stage_inputs(base_dir, run_root)
    declared = core_io.validate_inputs(inputs, base_dir)
    stale = core_io.assert_inputs_not_stale(inputs, base_dir, force, label)
    # Levels in the primary run only; a pass runs the same loop over
    # PASS_MODELS.
    level = core_io.run_context().is_primary
    models = MODELS if level else PASS_MODELS

    print(f"[{label}] {ANALYSIS_NAME}")
    print(f"  commit {git.get('commit')}  {git.get('reproducibility_status')}")

    tu_t = load_unit_table(run_root)          # the change models' frame
    t = None
    level_rows: list[dict] = []
    if level:
        acs = pd.read_parquet(os.path.join(base_dir, IN_ACS))
        race = pd.read_parquet(os.path.join(base_dir, IN_RACE))
        dyn = pd.read_parquet(os.path.join(base_dir, IN_DYN))
        fiar24 = pd.read_parquet(os.path.join(base_dir, IN_FIAR24))
        fiar24["fips11"] = fiar24["fips11"].astype(str)

        counts24, ct_report_counts = policy_counts_2024(base_dir)
        t = add_outcomes(build_tract_table(acs, race, dyn, fiar24["fips11"], counts24))
        nri = pd.read_parquet(os.path.join(base_dir, IN_NRI), columns=["fips11", "FLOOD_EALT"])
        t, ct_report = add_controls(t, acs, nri, os.path.join(base_dir, IN_CROSSWALK),
                                    os.path.join(base_dir, IN_CT_REL))
        t = add_poverty_forms(t)
        t = flag_rescue_successors(t, rescue_successor_set(counts24, base_dir))
        n_no_nri_eal = int(((t["in_analysis"] == 1) & t["FLOOD_EALT"].isna()).sum())
        owner_units = select_sample(t, "owner_units")
        h4a_universe = select_sample(t, "owner_units_excl")
        n_owner_dropped = int(len(t) - len(owner_units))
        n_rescue_excluded = int(owner_units["rescue_successor"].sum())
        level_rows = [
            {"set": "acs_analysis_2024 tracts", "n": len(t)},
            {"set": f"with a {GL.label('poverty', False)}",
             "n": int(t["poverty"].notna().sum())},
            {"set": SAMPLE_NAME["owner_units"], "n": len(owner_units)},
            {"set": "of those, rescue successors (excluded)", "n": n_rescue_excluded},
            {"set": f"{SAMPLE_NAME['owner_units_excl']} (H4a, H6a)",
             "n": len(h4a_universe)},
            {"set": f"of those, with {GL.label('presence_any')} in {POLICY_YEAR}",
             "n": int(h4a_universe["has_policy"].sum())},
            {"set": "fiar_tract_2024 tracts", "n": int(fiar24["fips11"].nunique())},
            {"set": "in the 2024 analysis set", "n": int(t["in_analysis"].sum())},
            {"set": f"{SAMPLE_NAME['observed']} (H4b-d, H6b-d)",
             "n": int(t["in_fiar_sample"].sum())},
        ]

    unit_rows = [
        {"set": f"{SAMPLE_NAME['cer']} (H5a; "
                f"{int(tu_t.loc[tu_t['in_cer_sample'], 'is_merged'].sum()):,} merged)",
         "n": int(tu_t["in_cer_sample"].sum())},
        {"set": f"{SAMPLE_NAME['cdidii']} (H5b-d; "
                f"{int(tu_t.loc[tu_t['in_cdidii_sample'], 'is_merged'].sum()):,} merged)",
         "n": int(tu_t["in_cdidii_sample"].sum())},
    ]
    # The H7 and EXIT samples, appended so every earlier row keeps its place
    new_rows: list[dict] = []
    if level:
        new_rows += [{"set": f"{SAMPLE_NAME[s]} ({h})", "n": len(select_sample(t, s))}
                     for s, h in (("observed_crs", "H7b"),
                                  ("observed_crs5", "H7b-5"))]
    for s, h in (("exit", "EXIT, EXIT-nosize"), ("exit2", "EXIT-2")):
        u = select_sample(tu_t, s)
        new_rows.append({"set": f"{SAMPLE_NAME[s]} ({h}; {int(u['is_merged'].sum()):,} "
                                f"merged; {int(u['presence_exit'].sum()):,} exits)",
                         "n": len(u)})

    sample = pd.DataFrame(level_rows + unit_rows + new_rows)
    if level:
        print(f"  tracts without owner-occupied units (outside H4a/H6a): {n_owner_dropped}")
        print(f"  H4a tracts with no policy that succeed a retired 2010 code "
              f"carrying policies (excluded): {n_rescue_excluded}")
    else:
        print(f"  {PASS_SKIPPED_NOTE}")
    for _, r in sample.iterrows():
        print(f"  {r['set']:<28} {r['n']:>7}")
    if level:
        print(f"  analysis tracts without an NRI row (drop from every fit): "
              f"{n_no_nri_eal}")

    written: list[str] = []
    coef_rows: list[dict] = []
    ame_rows: list[dict] = []
    diag_rows: list[dict] = []
    warnings: list[str] = []
    fits: dict = {}
    best_by_aic: dict = {}

    for hyp, lab, ycol, xcols, family, samp, ctl in models:
        controls = model_controls(hyp, ctl)
        reg = REGISTRATION.get(hyp, "")
        fe_col = FE_COL if ctl else None
        frame = select_sample(tu_t if samp in UNIT_SAMPLES else t, samp)
        fitted, why = fit_model(frame, ycol, xcols, family, controls, fe_col)
        if fitted is None:
            warnings.append(f"{hyp} {ycol}: not estimated ({why})")
            print(f"  {hyp}  {lab:<36} SKIPPED: {why}")
            continue
        res, d, g = fitted
        n_merged = (int(frame.loc[d.index, "is_merged"].sum())
                    if "is_merged" in frame.columns else 0)
        fits[hyp] = {"linear": {"res": res, "n_merged": n_merged,
                                "X": design(d, xcols, controls, fe_col)[0]}}
        n, nc = len(d), int(pd.Series(g).nunique())
        rows = coefficient_rows(hyp, lab, ycol, xcols, family, res, n, nc,
                                controls, joint_terms=JOINT_TERMS.get(hyp))
        rows = [{**r, "role": role(hyp), "registration": reg} for r in rows]
        coef_rows.extend(rows)
        if hyp in AME_HYPS:
            ame_rows.extend(marginal_effect_rows(hyp, "linear", ycol, xcols, res,
                                                 fits[hyp]["linear"]["X"], n, controls))
        dg = diagnostics(res, d, ycol, xcols, family, g, controls, fe_col,
                                 vif_each=True)
        if dg["diag_failures"]:
            warnings.append(f"{hyp} {ycol}: diagnostics failed ({dg['diag_failures']})")
            print(f"  WARNING {hyp} {ycol}: diagnostics failed ({dg['diag_failures']})")
        dg = {"hypothesis": hyp, "role": role(hyp), "outcome": ycol,
              "model": FAMILY_LABEL[family], "n": n, "n_counties": nc, **dg}
        if hyp in POVERTY_FORM_HYPS:
            aic = {"linear": float(res.aic)}
            dev = {"linear": deviance(res)}
            for spec in ("log", "quadratic"):
                xs = POVERTY_SPECS[spec][0]
                alt, why_alt = fit_model(frame, ycol, xs, family, controls, fe_col)
                if alt is None:
                    warnings.append(f"{hyp} {spec}: not estimated ({why_alt})")
                    continue
                r_alt, d_alt, g_alt = alt
                fits[hyp][spec] = {"res": r_alt,
                                   "X": design(d_alt, xs, controls, fe_col)[0]}
                coef_rows.extend({**r, "role": role(hyp), "registration": reg}
                                 for r in coefficient_rows(
                    hyp, lab, ycol, xs, family, r_alt, len(d_alt),
                    int(pd.Series(g_alt).nunique()), controls, spec))
                if hyp in AME_HYPS:
                    ame_rows.extend(marginal_effect_rows(
                        hyp, spec, ycol, xs, r_alt, fits[hyp][spec]["X"], len(d_alt),
                        controls))
                aic[spec] = float(r_alt.aic)
                dev[spec] = deviance(r_alt)
            for spec in ("linear", "log", "quadratic"):
                dg[f"aic_{spec}"] = aic.get(spec, np.nan)
                dg[f"deviance_{spec}"] = dev.get(spec, np.nan)
            dg["best_spec_by_aic"] = best_by_aic[hyp] = min(aic, key=aic.get)
        dg["registration"] = reg
        diag_rows.append(dg)
        is_joint = len(JOINT_TERMS.get(hyp, xcols)) > 1
        focal = next(r for r in rows
                     if r["term"] == ("JOINT" if is_joint else xcols[0]))
        print(f"  {hyp:<7}  {lab:<36} n={n:>6}  "
              f"{'JOINT p' if is_joint else 'p'}={focal['p_two_sided']:.3g}")

    coef = pd.DataFrame(coef_rows)
    diag = pd.DataFrame(diag_rows)
    core_io.write_table(coef, tables_dir, OUT_COEF, written, base_dir)
    core_io.write_table(diag, tables_dir, OUT_DIAG, written, base_dir)
    h6 = h6_side_by_side(coef) if level else None
    if level:
        core_io.write_table(h6, tables_dir, OUT_H6_POVERTY, written, base_dir)
    # The methods-3.4 verdicts (a pass: its H5 and EXIT rows)
    verdicts = verdict_rows(coef, h6)
    core_io.write_table(verdicts, tables_dir, OUT_VERDICTS, written, base_dir)
    if level or ame_rows:
        # a pass has logit AMEs for EXIT
        core_io.write_table(pd.DataFrame(ame_rows, columns=list(AME_COLUMNS)),
                            tables_dir, OUT_AME, written, base_dir)
    if level:
        mis = misclassification(fiar24)
        core_io.write_table(mis, tables_dir, OUT_MIS, written, base_dir)
    # The EXIT samples' units without a control, dropped from the fit (the
    # model n is read from the fitted results); appended after every earlier row
    dropped = []
    for samp, hyp in (("exit", "EXIT"), ("exit2", "EXIT-2")):
        f = fits.get(hyp, {}).get("linear")
        if f is not None:
            n_samp = len(select_sample(tu_t, samp))
            dropped.append({"set": f"of those ({SAMPLE_NAME[samp]}), dropped from {hyp} "
                                   f"for a missing control (model n {int(f['res'].nobs):,})",
                            "n": n_samp - int(f["res"].nobs)})
    sample = pd.concat([sample, pd.DataFrame(dropped)], ignore_index=True)
    core_io.write_table(sample, tables_dir, OUT_SAMPLE, written, base_dir)

    # The two figures of the thesis: H4 with H7's two measures as its last
    # panels, and the misclassification figure.
    h4_panels = ("H4a", "H4b", "H4c", "H4d", "H7a", "H7b")
    if level:
        draw_misclassification(mis, os.path.join(figures_dir, "sq3_misclassification.png"))
        # the form per panel is read from the table this run wrote, not re-fitted
        written_diag = pd.read_csv(os.path.join(tables_dir, OUT_DIAG))
        best = {h: s for h, s in zip(written_diag["hypothesis"],
                                     written_diag["best_spec_by_aic"], strict=True)
                if h in h4_panels and isinstance(s, str)}
        draw_poverty_panels(t, fits, h4_panels,
                            f"Observed NFIP protection in 2024 by "
                            f"{GL.label('poverty', False)}",
                            os.path.join(figures_dir, "sq3_H4_poverty.png"), False,
                            note=h4_curve_note(best), best=best)
    if level:
        print(f"  MIS  tract-median rule vs household brackets  "
              f"{len(mis)} thresholds")

    level_extra = {} if not level else {
        "n_no_nri_eal": n_no_nri_eal,
        "presence_count": {
            "function": "sq2_core.aggregate_outcome_year_ct_harmonised "
                        "(n_policies = COUNT(*), 07 in_force_predicate)",
            "year": POLICY_YEAR,
            "rule": "has_policy = n_policies >= 1, independent of the FIAR set",
            "n_owner_units": int(len(owner_units)),
            "n_dropped_no_owner_units": n_owner_dropped,
            "n_rescue_successors_excluded": n_rescue_excluded,
            "rescue_successor_rule": ("has_policy = 0 and a successor of a retired "
                                      "2010 code carrying 2024 policies "
                                      "(11b_SQ3_coverage_gaps.rescue_successors)"),
            "n_owner_units_excl": int(len(h4a_universe)),
            "n_has_policy_in_owner_units_excl": int(h4a_universe["has_policy"].sum()),
            "n_in_fiar_sample": int(t["in_fiar_sample"].sum()),
            "ct_harmonisation": {k: v for k, v in ct_report_counts.items()
                                 if k != "unmapped_geoids"}},
        "ct_harmonisation_nri": {k: v for k, v in ct_report.items()
                                 if k != "unmapped_geoids"},
        "mis": {"household_fiar": "median_premium / B19001 bracket midpoint "
                                 "(core_stats.B19001_MIDPOINTS; preregistration_sq4.md "
                                 "G1)",
               "inference": "descriptive; the pre-registered confirmatory test "
                            "is not implemented"},
    }
    share_extra = {
        "max_coverage_share": {
            "formula": "cov_sum / (BLDG_MAX_USD * n_policies + CONT_MAX_USD * n_contents)",
            "bldg_max_usd": BLDG_MAX_USD, "cont_max_usd": CONT_MAX_USD,
            "source": "44 CFR 61.6 (Regular Program limits, 1-4 family residential)",
            "tolerance": SHARE_TOL,
            "n_above_1_clipped": {
                **({f"tracts_{s}": n_share_above_one(t, s) for s in ("y0", "y1")}
                   if level else {}),
                **({"observed_sample_y1": n_share_above_one(
                    select_sample(t, "observed"), "y1")} if level else {}),
                **{f"units_{s}": n_share_above_one(tu_t, s) for s in ("y0", "y1")},
            }}}
    pass_extra = {} if level else {
        "pass_scope": PASS_SKIPPED_NOTE,
        "unit_acs_year": UNIT_ACS_YEAR,
        **core_io.primary_reads_extra([i.path for i in inputs]),
    }
    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME, script=SCRIPT, base_dir=base_dir,
        input_paths=[i.path for i in inputs],
        outputs=written, runtime_seconds=time.time() - started,
        git=git, seed=None, warnings=warnings, stale_inputs=stale,
        extra={
            "declared_inputs": declared,
            "models": [{"hypothesis": h, "role": role(h), "outcome": y,
                        "regressors": list(x),
                        "joint_terms": list(JOINT_TERMS.get(h, x)),
                        "controls": list(model_controls(h, c)),
                        "state_fixed_effects": bool(c),
                        "family": FAMILY_LABEL[f], "sample": s,
                        **({"registration": REGISTRATION[h]} if h in REGISTRATION else {})}
                       for h, _, y, x, f, s, c in models],
            **share_extra,
            "control_set": {
                "controls": list(CONTROLS), "fixed_effects": FE_COL,
                "h4a_d": "restores D1 B1 (preregistration_sq4.md A5, A8-A10; "
                         "decisions_sq4.md:825-826, 1135, 1338)",
                "h5a_d_h6a_d": "new in CL-3.13, author decision 2026-09-29, "
                               "not preregistered",
                "h7": "a choice: the preregistration (D-SPEC H9) names no controls; "
                       "B1 + State FE as for H4a-d (author ruling 2026-10-09)",
                "exit": "B1 + State FE + log_n_policies_y0 (book size; EXIT-nosize "
                       "without it), author ruling 2026-10-09",
                "r1": "decisions_sq4.md:209-211 applies to no current model"},
            "h7_crs": {
                "field": "crsClassCode, the CRS class used to rate the policy "
                         "(never community participation)",
                "count": "sq2_core.aggregate_outcome_year_ct_harmonised(include_crs="
                         "True): the rows and in-force predicate of n_policies",
                "share": "class 1-9 policies / policies in force; NULL and class 10 "
                         "= no discount (D-M1)",
                "depth": "policy-weighted mean class among class 1-9 policies, lower = "
                         "deeper, class units (A2)",
                "depth_sensitivity_floor": CRS_DEPTH_MIN_SENS},
            "exit": {
                "outcome": "1 = >= 1 policy in force at the first year end and none at "
                           "the second; on 07b's merged tract units (C20)",
                "universe": ">= 1 policy at the first year end (EXIT-2: >= 2)"},
            **({"n_no_nri_eal": level_extra.pop("n_no_nri_eal")} if level else {}),
            "samples": {k: {"name": v, "hypotheses": [m[0] for m in models if m[5] == k]}
                        for k, v in SAMPLE_NAME.items()},
            **level_extra,
            **pass_extra,
            "vcov": "cluster-robust on five-digit county FIPS",
            "burden_grid": list(BURDEN_GRID),
            "figure_sha256": core_io.figure_hashes(FIGURES_WRITTEN, base_dir),
        })
    rel = core_io.write_manifest(os.path.join(tables_dir, OUT_MANIFEST),
                                 manifest, base_dir)
    print(f"  {'provenance manifest':<40} {rel}")
    print(f"[{label}] done in {time.time() - started:.1f} s")


if __name__ == "__main__":
    _parser = argparse.ArgumentParser(description=ANALYSIS_NAME)
    _parser.add_argument("--allow-dirty", action="store_true",
                         help="run even though the git working tree is dirty. "
                              "Outputs from such a run correspond to no commit "
                              "and must not be cited as reproducible from one.")
    _parser.add_argument("--force", action="store_true",
                         help="run even though a declared input is older than "
                              "something it was derived from. The manifest "
                              "records which.")
    _args = _parser.parse_args()
    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, OUT_LOG))
    sys.stdout = _tee
    try:
        main(allow_dirty=_args.allow_dirty, force=_args.force)
    finally:
        sys.stdout = _tee._stream
        _tee.close()
