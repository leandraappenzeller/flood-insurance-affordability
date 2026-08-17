"""
SQ3 robustness & diagnostics (2024) — companion to src/11_SQ3_equity.py.

Everything here is sensitivity analysis, specification robustness, or model
validation for the PRIMARY SQ3 results; nothing in this file changes the primary
estimates.  The primary script does NOT execute this file; run it separately:

    python src/11b_SQ3_robustness.py

Shared estimation code (load_sample, design matrices, OLS with sandwich SEs, the
pooled design) is imported from 11_SQ3_equity.py by file path (module names that
start with a digit cannot be imported directly) — the project convention used by
09b/10b/11b.  Nothing is re-implemented, so the two files cannot drift apart.

Blocks
------
BLOCK CLASSIFICATION (since D1 was committed, 2026-08-13)
---------------------------------------------------------
Three kinds of block live here, and they must not be read as one kind:

  [PRIMARY ROBUSTNESS]  robustness OF a current primary model —
                        R12/R13/R15 (Section 1.3) and R18 (Section D1 Part 1).
  [PENDING DIAGNOSTIC]  evidence FOR the upcoming contract-term
                        model-specification review — R6, and the
                        contents_takeup rows of R1-R4/R8/R9.
  [LEGACY / SUPERSEDED] diagnostics of models that are no longer a current
                        primary estimand — R11, and the tract-total coverage
                        and deductible rows of R1-R4/R8/R9.

R1-R9 iterate the full METRICS list, which since D1 contains NO current primary
outcome: the policy count is R11's legacy comparison, total coverage is
superseded by D1 Part 2, the three tract-total deductibles are not contract-term
estimands, and the contents-share row is a SUPERSEDED historical candidate — its
outcome is current, this legacy-control fit of it is not. They are therefore
[SUPERSEDED] / [LEGACY] evidence — they are NOT robustness of D1, which has its
own R18, and they do not validate the D1 specification.

THE CONSOLE AND THE SAVED TABLES SAY SO (2026-08-13, reporting cleanup). Until
then this classification lived only here, while R8 announced "the primary
adjusted specification, per metric" and R1 announced "primary tables use
county-cluster" — wording that invited a reader to take tract-total coverage,
the tract-total deductibles and the legacy policy-count model for active primary
estimands. R1/R2-R6/R8/R9 now print their block status and a per-metric
[LEGACY] / [SUPERSEDED] / [PENDING] tag, and every row they save carries
`architecture_status` and `architecture_note` from the single mapping in
metric_architecture_status(). No estimator, sample, control, transform,
coefficient, standard error or output filename changed with it.

R1   [LEGACY/PENDING] SE comparison: poverty t/p under HC1 vs county-cluster SE
     per outcome, over the legacy/pending Section-1.4 outcomes.
R2   [LEGACY/PENDING] County fixed effects (within-county demeaning) vs state FE.
R3   [LEGACY/PENDING] Population-weighted WLS (ACS small-tract attenuation).
R4   [LEGACY/PENDING] Zero-inclusive sample: all ACS tracts, metrics = 0 where no
     policy observed ($/count metrics only; the contents share is undefined
     without policies).
R5   [SUPERSEDED] Extensive margin: any-observed-policy (0/1) LPM on the full
     universe, under the LEGACY control set. The current extensive-margin model
     is D1 Part 1 (logit) and its estimator-form robustness is R18; this row is
     kept for continuity with the pre-D1 tables, not as D1 evidence.
R6   [PENDING DIAGNOSTIC] Fractional logit (Papke-Wooldridge QMLE) for the
     contents-coverage share. NOT a selected estimator: it is one candidate
     model family for the pending contents-takeup specification review, kept as
     evidence for that decision. See §7 of the alignment brief.
R7   Extreme-case screen sensitivity: alternative poverty_total floors
     (0 / 250 / 500 / 1000) for the joint high-poverty x high-flood x
     no-observed-policy count.
R8   [LEGACY/PENDING] Assumption & relevance tests: overall F, VIF, within-county
     block Moran's I of the residuals (the spatial-dependence finding that
     motivates the county-cluster convention).
R9   [LEGACY/PENDING] Influence: leverage and Cook's distance summaries;
     per-tract diagnostic datasets for the figure suite.
R10  NOT APPLICABLE since D1. A pooled synthesis averages ACROSS outcomes and
     Section 1.4 has one pending outcome, so the primary module returns an empty
     frame, nothing is printed beyond that statement, and no r10 artefact is
     written. The legacy multi-outcome pooled model is R11's.
R11  Legacy log1p(n_policies)-on-POVERTY OLS + the legacy six-outcome pooled
     model, reproduced and clearly labelled (the primary policy-count result
     is the Section 1.3 log-linear OLS on flood x income in 11_SQ3_equity.py).
     The n_policies rows of R1-R6/R8/R9 are part of this legacy comparison.
R12  [PRIMARY ROBUSTNESS] NB2 count model (ROUNDED counts, headline spec) — the pre-simplification
     primary, now THE robustness check for Section 1.3: does the substantive
     conclusion (direction of the three group associations, joint-test
     conclusion, income-group ordering) survive the NB2 specification?
     Compares against the primary log-linear OLS; a material divergence is
     flagged loudly (stop-and-consult rule, simplification §7).
R13  [PRIMARY ROBUSTNESS] Owner-occupied-stock OFFSET specification (NB2; coefficient fixed at 1;
     only tracts with owner_occupied > 0; size-standardised robustness).
R15  [PRIMARY ROBUSTNESS] Alternative tract-size control specifications
     (OLS, specs B/C vs A).
R18  [PRIMARY ROBUSTNESS] Section D1 Part 1 as a linear probability model
     (identical covariates, county-clustered) — estimator-form robustness
     for the presence logit.
$350k STATUTORY-CEILING ROBUSTNESS  [PRIMARY ROBUSTNESS]  (author-approved
     2026-08-13) — TWO standalone blocks, deliberately outside the legacy
     R1-R9 metric battery and deliberately WITHOUT an R number (R19/R20 belong
     to the retired R17-R25 threshold sensitivities):
       A. coverage per policy, refitted without the tracts whose average
          observed coverage per policy equals $350,000 exactly;
       B. H6b (D1 Part 2), the UNCHANGED log-total-coverage model refitted on
          the same cap-excluded sample.
     $350,000 is the combined statutory maximum for a single-family NFIP
     policy. Cap tracts are NOT errors and this is NOT a censoring correction:
     no Tobit, censored or bounded model is fitted. Both primaries retain them.
     -> r_coverage_per_policy_cap_exclusion_{YEAR}.csv, r_h6b_cap_exclusion_{YEAR}.csv
(No R19. The Part-2 spatial-HAC covariance grid is a SEPARATE DIAGNOSTIC under
 scripts/sq4_d1_spatial_inference.py, deliberately OUTSIDE this canonical path:
 canonical robustness must not depend on an untracked artefact or on a geometry
 stack this stage does not carry. It may be promoted to an official appendix
 robustness block later, if its pipeline is formalised and tracked. County
 clustering remains primary either way.)
(Former R14 Poisson-vs-NB2 comparison and R16 unrounded-QMLE/HC1 checks were
 REMOVED by the 2026-07-23 simplification: no Poisson is estimated anywhere
 anymore, and the primary outcome is now itself unrounded.  The former R12
 separate-group models were removed with them; the numbers are retired.)
(NUMBERING: the retired R12/R14/R16 and R17-R25 above are the OLD battery. The
 R16 and R17 blocks that run TODAY are different checks that reuse the numbers:
 live R16 is the HC1-vs-county-cluster SE comparison for the Phase-4 primaries
 (H8b; the H6 rows left with the 2026-08-13 appendix move — see below) and live
 R17 is the W6 family-A diagnostics battery. A retired number
 and a live one can therefore share a label; the OUTPUT list below is what
 actually gets written.)
(The former R17-R25 income-specific FIAR threshold sensitivities were removed
 on 2026-07-24 together with the whole threshold analysis and its
 12a_SQ4_income_thresholds.py source.)

WHAT THIS STAGE IS ROBUSTNESS *OF*  (AUTHOR DECISION, 2026-08-13)
-----------------------------------------------------------------
This file holds robustness and diagnostics of the CURRENT PRIMARY SQ3 analyses.
On 2026-08-13 the premium / income / FIAR poverty-gradient block — the
preregistered H6, briefly relabelled H6c — stopped being a primary SQ3
hypothesis and became a supplementary appendix decomposition in
src/11c_SQ3_appendix_fiar_decomposition.py.

Two blocks here existed ONLY to service that analysis as a PRIMARY one, and both
were RETIRED with it rather than relabelled:

  * the 16 H6 rows of the W6 family-A battery (R17). The battery is the uniform
    diagnostic sweep over the Phase-4 PRIMARY models; a full RESET / BP / VIF /
    Moran sweep over an algebraic numerator-versus-denominator decomposition
    adds machinery without clarifying which side of FIAR the gradient sits with.
    Family A is now H7b + H8b + H9 (6 models, was 22).
  * the 4 H6 rows of R16. That table is called new_primary_se_comparison and
    says so in its filename; leaving rows for an analysis that is no longer
    primary in it would misstate their status. The appendix reports the
    county-clustered SE that the project uses everywhere, and an HC1 companion
    for a descriptive appendix table was judged to add nothing.

Neither retirement changes an estimate: no H8b, H7b, H9, H7a, D1 or Section 1.3
number depends on the removed rows, and 12c re-runs the decomposition itself
with 12's own estimator. If the author later wants diagnostics for the appendix
decomposition, they belong in 12c, not here.

OUTPUT (output/tables/sq3/robustness/)
--------------------------------------
r01_standard_error_comparison_2024.csv
r02_county_fixed_effects_2024.csv
r03_population_weighting_2024.csv
r04_zero_inclusive_2024.csv
r05_extensive_margin_2024.csv
r06_fractional_logit_2024.csv              PENDING-review evidence, not a
                                           selected estimator
r07_extreme_case_thresholds_2024.csv       (extreme-case poverty-floor sensitivity)
r08_diagnostics_2024.csv,  r08_vif_2024.csv
r09_influence_2024.csv
r10_pooled_consistency_2024.csv            NOT WRITTEN since D1 (see R10)
r16_new_primary_se_comparison_2024.csv     HC1 vs county-cluster SE for the
                                           Phase-4 primary H8b — the LIVE R16,
                                           not the retired one above
r18_d1_part1_lpm_2024.csv                  R18 D1 Part-1 LPM vs the logit APE
r_coverage_per_policy_cap_exclusion_2024.csv   $350k ceiling robustness for the
                                           coverage-per-policy primary outcome
r_h6b_cap_exclusion_2024.csv               H6b targeted $350k sample robustness
r17_new_model_battery_2024.csv             W6 family-A diagnostics battery (long)
r17_new_model_vif_2024.csv                 W6 per-predictor VIF, per model
r_policy_count_log1p_ols_2024.csv          R11 legacy OLS + legacy pooled rows
r_policy_count_nb2_vs_ols_2024.csv         R12 NB2 (rounded) vs primary OLS
r_policy_count_offset_2024.csv             R13
r_policy_count_alternative_controls_2024.csv     R15
Legacy compatibility copies (consumed by 13_figures.py, identical content):
output/tables/equity_diagnostic_tests_2024.csv, equity_vif_2024.csv,
output/tables/equity_robustness_2024.csv,
data/processed/equity_diagnostics_2024.parquet,
data/processed/equity_combined_diagnostics_2024.parquet
W6 per-observation export (NEW file; the existing two parquets are NOT widened,
so every current 13_figures consumer keeps working unchanged):
data/processed/sq3_new_model_diagnostics_2024.parquet
Log: output/logs/sq3_equity_robustness_2024.log
"""

from __future__ import annotations

import logging
import os

import argparse
import sys
import time
from typing import Any

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import pandas as pd
from scipy import stats

# The neutral provenance layer — files, hashes, git, console; nothing about SQ1.
import core_io
# The neutral numerical layer — block Moran's I lives here since the W6 move.
import core_stats

# ---------------------------------------------------------------------------
# Import the primary module (module name starts with a digit -> by file path)
# ---------------------------------------------------------------------------
_EQ = core_io.load_sibling("11_SQ3_equity.py", "_sq3_equity")

YEAR          = _EQ.YEAR
METRICS       = _EQ.METRICS
_CONTROL_COLS = _EQ._CONTROL_COLS
BASE_DIR      = _EQ.BASE_DIR
PROC_DIR      = _EQ.PROC_DIR
TAB_DIR       = _EQ.TAB_DIR
LOG_DIR       = _EQ.LOG_DIR
ROB_DIR       = os.path.join(TAB_DIR, "sq3", "robustness")

# Updated 2026-08-13: the old name ("R1-R15 alternative specifications for the
# equity models") described a file whose blocks all served current primary
# models. Since D1 they do not — see BLOCK CLASSIFICATION in the module header —
# and the manifest's `analysis` field is the one line a reader of the artefact
# alone sees. The FILE and the MANIFEST FILENAME are unchanged.
ANALYSIS_NAME: str = ("SQ3 robustness and diagnostics — current-primary "
                      "robustness plus legacy/pending specification diagnostics")

# The provenance record, beside the robustness tables this stage already writes.
OUT_MANIFEST: str = os.path.join("output", "tables", "sq3",
                                 "sq3_robustness_manifest.json")

# Set from the CLI in __main__; read by main().
ALLOW_DIRTY: bool = False
FORCE_STALE: bool = False

load_sample       = _EQ.load_sample
_design           = _EQ._design
_combined_design  = _EQ._combined_design
_fit_ols          = _EQ._fit_ols
_cov_sandwich     = _EQ._cov_sandwich
_stars            = _EQ._stars
# The Papke-Wooldridge fractional logit, 12's since 2026-08-13 (see the note at
# R6's former definition site). Same function, same numbers, one definition.
_frac_logit       = _EQ._frac_logit
load_poverty_universe = _EQ.load_poverty_universe
MIN_POV_UNIVERSE  = _EQ.MIN_POV_UNIVERSE
INCOME_GROUPS     = _EQ.INCOME_GROUPS
PRIMARY_OLS_METRICS = _EQ.PRIMARY_OLS_METRICS

# RUN MODE (smoke/final) — the layout is 12's, imported rather than re-derived, so
# the two stages can never disagree about where a smoke run lands. This module has
# no REPORT_MODE, so `run_mode` here has no competing `mode` to be confused with;
# the name is kept identical to 12's for symmetry.
resolve_run_paths = _EQ.resolve_run_paths
apply_smoke_mask  = _EQ.apply_smoke_mask
_VALID_RUN_MODES  = _EQ._VALID_RUN_MODES
SMOKE_SUBDIR      = _EQ.SMOKE_SUBDIR

# READ-side directory for 12's primary tables, which this battery both DECLARES as
# inputs and reads to check its numbers against. Bound to the FINAL layout and never
# rebound: a smoke run redirects only what it WRITES, and reads exactly what a final
# run reads. Without this, TAB_DIR — which serves both roles here — would send a
# smoke run looking for its inputs inside the smoke tree, so the staleness guard
# would be checking provisional copies of the very tables it exists to police.
PRIM_READ_DIR: str = os.path.join(_EQ.resolve_run_paths("final", BASE_DIR)["prim_dir"])

log = logging.getLogger("sq3.robustness")

# 12's console wrapper, borrowed rather than re-implemented: this module prints
# fixed-width blocks in exactly the same style and had no wrapper of its own.
_wrap = _EQ._wrap


# ---------------------------------------------------------------------------
# ARCHITECTURE STATUS  (reporting only — 2026-08-13)
# ---------------------------------------------------------------------------
# ONE mapping, used by R1, R2-R6, R8 and R9. It exists because those four blocks
# all iterate METRICS, and since D1 that list contains NO current primary SQ3
# outcome — so every console line and every saved row they produce needs to say
# what it is. Before this, R8 called its fits "the primary adjusted
# specification, per metric" and R1 said "primary tables use county-cluster",
# which invited a reader to take tract-total coverage, the tract-total
# deductibles and the legacy policy-count model for active primary estimands.
#
# NOTHING NUMERICAL DEPENDS ON THIS. It adds two columns and changes printed
# words; no coefficient, SE, sample, control, transform or estimator moves.
#
# WHY NOT _EQ._metric_status(). 12's vocabulary is 12's, and it disagrees here
# on one metric: it still returns "PRIMARY" for n_policies, because in 12 that
# name refers to the Section 1.3 count model. In THIS file `n_policies` is the
# R11 legacy log1p-OLS comparison, which is a different model. Mapping one to
# the other would hide exactly the distinction this block exists to make.
ARCH_LEGACY: str = "legacy"
ARCH_SUPERSEDED: str = "superseded"
ARCH_PENDING: str = "pending"
#: A model whose OUTCOME is now a current primary SQ3 result, but whose own
#: SPECIFICATION was superseded when the author approved a different one. This
#: is the contents-coverage-share case since 2026-08-13 and the distinction is
#: the whole point of the label: the outcome is live, this fit of it is not.
ARCH_SUPERSEDED_DIAGNOSTIC: str = "superseded_diagnostic"

_ARCH_TAG: dict[str, str] = {
    ARCH_LEGACY: "[LEGACY]",
    ARCH_SUPERSEDED: "[SUPERSEDED]",
    ARCH_PENDING: "[PENDING]",
    ARCH_SUPERSEDED_DIAGNOSTIC: "[SUPERSEDED DIAG]",
}

# metric -> (status, note). Deterministic from the metric name alone.
_METRIC_ARCHITECTURE: dict[str, tuple[str, str]] = {
    "n_policies": (
        ARCH_LEGACY,
        "legacy log1p policy-count OLS, the R11 functional-form comparison; the "
        "current primary count result is the Section 1.3 log-linear OLS in "
        "11_SQ3_equity.py"),
    "total_coverage": (
        ARCH_SUPERSEDED,
        "superseded by the D1 Part 2 total-coverage model (log-OLS on "
        "positive-coverage tracts, 11_SQ3_equity.py)"),
    "building_ded": (
        ARCH_SUPERSEDED,
        "TRACT-TOTAL building deductible. Still SUPERSEDED, and for the "
        "unchanged reason: a tract total is not a contract term, it moves with "
        "how many policies a tract has. Since 2026-08-13 the contract term "
        "HAS a current model - the BUILDING DEDUCTIBLE PER POLICY block in "
        "11_SQ3_equity.py, ded_b_sum_y1 / n_ded_b_y1 on D1's B1 controls. That "
        "is a DIFFERENT QUANTITY, not a newer fit of this one, so this row is "
        "not promoted and its coefficient is never reused or quoted"),
    "contents_ded": (
        ARCH_SUPERSEDED,
        "TRACT-TOTAL contents deductible: not a contract-term estimand. The "
        "PER-CONTENTS-POLICY estimand was reviewed on 2026-08-14 and retained "
        "as APPENDIX DESCRIPTIVE evidence with NO fitted coefficient — "
        "reviewed and deliberately unfitted, which is neither pending nor "
        "dropped"),
    "combined_ded": (
        ARCH_SUPERSEDED,
        "TRACT-TOTAL combined deductible. Still SUPERSEDED, and for the "
        "unchanged reason: a tract total moves with how many policies a tract "
        "has. Since 2026-08-14 the contract term HAS a current model — the "
        "COMBINED DEDUCTIBLE block in 11_SQ3_equity.py, on the STRICT "
        "valid-code SQ3 equity estimand. That is a DIFFERENT QUANTITY on a "
        "DIFFERENT CONVENTION, not a newer fit of this one, so this row is not "
        "promoted and its coefficient is never reused or quoted"),
    "contents_takeup": (
        ARCH_SUPERSEDED_DIAGNOSTIC,
        "NO LONGER PENDING (author approval 2026-08-13). The OUTCOME is now a "
        "current SQ3 result — the Contents coverage share, a fractional logit "
        "on D1's B1 controls in 11_SQ3_equity.py. THIS Section-1.4 fit is a "
        "superseded historical candidate: it is an OLS on the LEGACY control "
        "set (owner_share, mortgage_share, log_pop, flood_eal), which is not "
        "the approved specification"),
}

# (metric, spec) -> (status, note), for the two rows whose status is decided by
# the SPECIFICATION rather than by the outcome name.
_SPEC_ARCHITECTURE: dict[tuple[str, str], tuple[str, str]] = {
    ("any_nfip_policy", "extensive_lpm"): (
        ARCH_SUPERSEDED,
        "legacy-control LPM kept for continuity with the pre-D1 tables; the "
        "current extensive margin is D1 Part 1 (logit) and its estimator-form "
        "robustness is R18, on the D1 covariate set"),
    ("contents_takeup", "frac_logit"): (
        ARCH_SUPERSEDED_DIAGNOSTIC,
        "R6, the historical fractional-logit candidate. The FAMILY was approved "
        "on 2026-08-13 and is now the Contents coverage share PRIMARY in "
        "11_SQ3_equity.py — but on D1's B1 controls, not R6's LEGACY control "
        "set, so this row is a superseded historical candidate and NOT the "
        "approved model. Its estimator is literally the same function "
        "(_EQ._frac_logit); only the conditioning set differs"),
}

_ARCH_UNKNOWN: tuple[str, str] = (
    ARCH_LEGACY,
    "not a current primary SQ3 estimand; see BLOCK CLASSIFICATION in the module "
    "header")


def metric_architecture_status(metric: str, spec: str | None = None) -> dict[str, str]:
    """Where one (metric, specification) row sits in the CURRENT SQ3 architecture.

    NOTE THE TWO KINDS OF "SUPERSEDED". `superseded` means the OUTCOME is no
    longer a current estimand (tract-total coverage, the tract-total
    deductibles). `superseded_diagnostic` means the outcome IS current but THIS
    fit of it is not the approved specification — contents take-up since the
    2026-08-13 approval of the Contents coverage share. Collapsing the two would
    say the contents outcome had been dropped, which is the opposite of what
    happened.

    Returns {"architecture_status", "architecture_note"}. The (metric, spec) pair
    wins over the metric alone, which is what distinguishes the two rows whose
    status comes from the design rather than from the outcome: `extensive_lpm`
    on any_nfip_policy is SUPERSEDED by D1 Part 1, and `frac_logit` on the
    contents share is a PENDING candidate family.

    Deterministic and total: an unmapped name falls back to legacy rather than
    raising, because this is reporting metadata and a KeyError here would abort a
    battery over a label.
    """
    st, note = _SPEC_ARCHITECTURE.get(
        (metric, spec or ""), _METRIC_ARCHITECTURE.get(metric, _ARCH_UNKNOWN))
    return {"architecture_status": st, "architecture_note": note}


def architecture_tag(metric: str, spec: str | None = None) -> str:
    """The compact console label, e.g. "[SUPERSEDED]"."""
    return _ARCH_TAG[metric_architecture_status(metric, spec)["architecture_status"]]


def print_architecture_status_map(indent: str = "  ") -> None:
    """The status of every METRICS row, printed by each block that iterates them.

    Printed rather than left to the CSV on purpose: the console is where the
    misreading happened, and a status that only exists in a column is a status a
    reader of the transcript never sees.
    """
    print(f"{indent}STATUS OF EVERY METRIC BELOW — none of these FITS is a "
          f"current primary SQ3 model.")
    print(f"{indent}(contents_takeup's OUTCOME is current since 2026-08-13 — see "
          f"the Contents")
    print(f"{indent} coverage share block in 11_SQ3_equity.py; this Section-1.4 "
          f"fit is not.)")
    for name, _c, _k, _label in METRICS:
        st = metric_architecture_status(name)
        print(f"{indent}  {name:<16s} {_ARCH_TAG[st['architecture_status']]}")
        for line in _wrap(st["architecture_note"], 66):
            print(f"{indent}      {line}")


def _setup_logging() -> str:
    os.makedirs(LOG_DIR, exist_ok=True)
    path = os.path.join(LOG_DIR, f"sq3_equity_robustness_{YEAR}.log")
    root = logging.getLogger("sq3")
    root.setLevel(logging.DEBUG)
    root.handlers.clear()
    fh = logging.FileHandler(path, mode="w", encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s"))
    sh = logging.StreamHandler()
    sh.setLevel(logging.WARNING)
    sh.setFormatter(logging.Formatter("[%(levelname)s] %(message)s"))
    root.addHandler(fh)
    root.addHandler(sh)
    return path


# ---------------------------------------------------------------------------
# Per-observation diagnostics (moved verbatim from 11_SQ3_equity.py)
# ---------------------------------------------------------------------------
def collect_diagnostics(df: pd.DataFrame, state_dummies: pd.DataFrame) -> pd.DataFrame:
    """
    For each individual model (metric ~ poverty + controls, same design matrix X),
    return one long table with the per-tract quantities the diagnostic plots need:
    fitted, residual, internally-studentised residual, leverage (hat diagonal),
    Cook's distance, and the poverty partial residual (resid + b_pov * poverty) for
    a component-plus-residual / added-variable view.

    The design X is identical across the six metrics (only y changes), so the hat
    matrix and its leverage diagonal are computed once.
    """
    reg_cols = ["poverty_pct"] + _CONTROL_COLS
    X, names = _design(df, reg_cols, state_dummies)
    n, k = X.shape
    try:
        XtX_inv = np.linalg.inv(X.T @ X)
    except np.linalg.LinAlgError:
        XtX_inv = np.linalg.pinv(X.T @ X)

    # leverage h_i = diag(X (X'X)^-1 X'); 1 - h bounded away from 0 for safety.
    lev = np.einsum("ij,ij->i", X @ XtX_inv, X)
    one_minus_h = np.clip(1.0 - lev, 1e-12, None)

    p_idx = names.index("poverty_pct")
    pov = df["poverty_pct"].to_numpy(float)
    fips = df["fips"].to_numpy()

    frames = []
    for name, _col, kind, label in METRICS:
        y = df[name].to_numpy(float)             # regression outcome (log1p $/count, or pp)
        y_raw = df[_col].to_numpy(float)         # untransformed metric (raw $/count/share)
        beta = XtX_inv @ (X.T @ y)
        fitted = X @ beta
        resid = y - fitted
        s = np.sqrt((resid @ resid) / (n - k))
        std_resid = resid / (s * np.sqrt(one_minus_h))
        cooks = (std_resid ** 2 / k) * (lev / one_minus_h)
        partial = resid + beta[p_idx] * pov
        frames.append(pd.DataFrame({
            "metric": name, "label": label, "transform": kind,
            "fips": fips, "poverty_pct": pov,
            "y_outcome": y, "y_raw": y_raw,
            "fitted": fitted, "resid": resid, "std_resid": std_resid,
            "leverage": lev, "cooks_d": cooks, "partial_resid": partial,
            "poverty_beta": beta[p_idx], "n_obs": n, "k_params": k,
        }))
    return pd.concat(frames, ignore_index=True)


def collect_combined_diagnostics(df: pd.DataFrame, state_dummies: pd.DataFrame) -> pd.DataFrame:
    """LEGACY / FIGURE COMPATIBILITY ONLY.

    Per-row fitted values and residuals of the pooled interaction model, for the
    combined Tukey-Anscombe (residual-vs-fitted) figure in 13_figures.py.  The model
    stacks the LEGACY_FIGURE_METRICS z-standardised outcomes, so both fitted and
    residuals are on the standardised (SD) scale and are directly comparable across
    metrics.  std_resid divides by the pooled residual SD (a cheap standardisation;
    a TA plot needs the raw residual scale, the leverage-based studentisation is
    unnecessary here).

    The metric set is passed EXPLICITLY. Since D1 the _combined_design default
    (PRIMARY_OLS_METRICS) is a single pending diagnostic, which would silently turn
    this artefact into a one-metric plot. No primary interpretation rests on it:
    every outcome stacked here is superseded or pending."""
    D = _combined_design(df, state_dummies, _EQ.LEGACY_FIGURE_METRICS)
    beta, resid, _ = _fit_ols(D["y"], D["X"])
    fitted = D["X"] @ beta
    n_rows, k = D["X"].shape
    s = float(np.sqrt((resid @ resid) / (n_rows - k)))
    return pd.DataFrame({
        "metric": D["metric_row"],
        "poverty_z": np.tile(D["pov_z"], D["m"]),
        "z_outcome": D["y"],
        "fitted": fitted,
        "resid": resid,
        "std_resid": resid / s if s > 0 else resid,
    })


# ---------------------------------------------------------------------------
# Assumption & relevance tests (moved verbatim from 11_SQ3_equity.py)
# ---------------------------------------------------------------------------
def _vif(X, names, targets):
    """Variance inflation factor VIF_j = 1/(1-R^2_j) for each continuous predictor,
    regressed on the intercept + every OTHER column of the design (state FE included)."""
    out = {}
    for t in targets:
        j = names.index(t)
        xj = X[:, j]
        _, r, _ = _fit_ols(xj, np.delete(X, j, axis=1))
        sst = float(((xj - xj.mean()) ** 2).sum())
        ssr = float(r @ r)
        # VIF = 1/(1 - R^2) = SST/SSR (the aux regression keeps the intercept, so the
        # centred SST is the right total sum of squares).
        out[t] = sst / ssr if ssr > 0 else np.nan
    return out


# Block Moran's I MOVED to core_stats on 2026-07-31 (W6 task 2): 09c and the
# threshold family became callers, so three question-families now need the same
# statistic and the alternative was three copies of one formula. The arithmetic
# is unchanged — tests/test_sq1_response_diagnostics.py compares it against the
# pre-move implementation bit-for-bit rather than taking "moved verbatim" on trust.
#
# The `_morans_i_block = core_stats.morans_i_block_residuals` alias W6 left here
# to keep the call sites spelled as before was retired on 2026-08-02: it gave a
# neutral-layer function a private-looking local name, which is the opposite of
# what a reader needs at the two sites below. They now name the layer they call.


# ===========================================================================
# W6 — the uniform diagnostic battery (family A: the 12/12b Phase-4 models)
# ===========================================================================
# Academic anchors, for the methods chapter: Wooldridge ch. 9 (functional form),
# Ramsey (1969) RESET, Breusch-Pagan (1979) with Koenker's (1981) studentisation,
# Cook (1977), Cliff & Ord (1972) Moran's I, and the Census Bureau Statistical
# Quality Standard D2-2(4)/D2-3, which makes residual diagnostics a REQUIRED part
# of model assessment rather than an optional extra.
#
# TWO FRAMING DECISIONS ARE BUILT INTO WHAT IS AND IS NOT COMPUTED HERE.
#
# 1. NORMALITY IS NOT TESTED. At n in the tens of thousands with cluster-robust
#    SEs, residual normality is not an inference assumption — the CLT carries the
#    sampling distribution of the coefficients. A normality TEST at this n rejects
#    on trivial departures and says nothing about the inference actually reported.
#    The per-observation export below therefore carries the residuals so
#    13_figures can draw a QQ plot as an OUTLIER SCREEN; no Jarque-Bera, no
#    Shapiro-Wilk, here or anywhere.
#
# 2. BREUSCH-PAGAN IS INFORMATIONAL ONLY. Every coefficient this project reports
#    is already inferred with a cluster-robust sandwich, which is valid under
#    arbitrary heteroskedasticity. A BP rejection therefore changes nothing about
#    the inference; it is reported because describing the residual variance is
#    part of model assessment, and every row says so in its own label column.
#
# RESET applies to this family (and to family B in 09c) but NOT to the threshold
# family — see the comment at the family-C hook in 10_SQ2_threshold.py.
#
# Diagnostics are REPORTED. Any reaction to them is the author's later, documented
# decision (Census D2-3); nothing here changes a specification or a verdict.

RESET_POWERS: tuple[int, ...] = (2, 3)

# Above this many rows the per-observation export is stored as float32. Diagnostic
# quantities are read at 3-4 significant digits by eye and by every figure that
# consumes them, so float32 (7 digits) is lossless for the purpose; the guard
# exists so the file cannot grow into a memory problem unnoticed.
DIAG_EXPORT_FLOAT32_ROW_LIMIT: int = 2_500_000

BP_LABEL: str = ("informational; inference is cluster-robust by design "
                 "(Koenker-studentised BP, no normality assumption)")
RESET_LABEL: str = ("classical F, homoskedastic form (Ramsey 1969); the reported "
                    "inference elsewhere is county-cluster-robust")


def _influence_arrays(y: np.ndarray, X: np.ndarray) -> dict[str, np.ndarray]:
    """fitted / residual / internally-studentised residual / leverage / Cook's D.

    The same arithmetic collect_diagnostics uses for the Section-1 models, factored
    out so the Phase-4 battery cannot drift from it. Leverage is the hat diagonal
    h_i = x_i'(X'X)^-1 x_i; 1-h is clipped away from zero so a near-singular row
    yields a large-but-finite studentised residual instead of an inf.
    """
    n, k = X.shape
    try:
        XtX_inv = np.linalg.inv(X.T @ X)
    except np.linalg.LinAlgError:
        XtX_inv = np.linalg.pinv(X.T @ X)
    beta = XtX_inv @ (X.T @ y)
    fitted = X @ beta
    resid = y - fitted
    lev = np.einsum("ij,ij->i", X @ XtX_inv, X)
    one_minus_h = np.clip(1.0 - lev, 1e-12, None)
    s = np.sqrt((resid @ resid) / max(n - k, 1))
    std_resid = resid / (s * np.sqrt(one_minus_h)) if s > 0 else np.zeros_like(resid)
    cooks = (std_resid ** 2 / k) * (lev / one_minus_h)
    return {"beta": beta, "fitted": fitted, "resid": resid, "leverage": lev,
            "std_resid": std_resid, "cooks_d": cooks}


def reset_test(y: np.ndarray, X: np.ndarray, fitted: np.ndarray,
               powers: tuple[int, ...] = RESET_POWERS) -> dict[str, float]:
    """Ramsey (1969) RESET: are powers of the fitted values jointly redundant?

    H0: the coefficients on yhat^2 … yhat^p are all zero, i.e. the linear
    functional form is adequate. Rejection says the conditional mean is misspecified
    (an omitted nonlinearity or interaction), NOT that the estimates are biased in
    any particular direction.

    The fitted values are rescaled by their SD before powering. That is purely
    numerical: scaling by a constant c maps yhat^j to c^j·yhat^j, which spans the
    identical column space, so the F statistic is unchanged while yhat^3 stays
    inside float range for outcomes on a dollar scale.

    Returns the classical (homoskedastic) F, its df and p. The estimator is named
    in RESET_LABEL and printed with the row: the project's reported inference is
    cluster-robust, and this test is a specification screen, not an inference claim.
    """
    n, k = X.shape
    sd = float(np.std(fitted))
    f = fitted / sd if sd > 0 else fitted
    extra = np.column_stack([f ** p for p in powers])
    X_aug = np.column_stack([X, extra])
    q = extra.shape[1]
    _, r0, _ = _fit_ols(y, X)
    _, r1, _ = _fit_ols(y, X_aug)
    ssr0, ssr1 = float(r0 @ r0), float(r1 @ r1)
    df2 = n - k - q
    if df2 <= 0 or ssr1 <= 0:
        return {"reset_F": float("nan"), "reset_df1": q, "reset_df2": max(df2, 0),
                "reset_p": float("nan")}
    F = ((ssr0 - ssr1) / q) / (ssr1 / df2)
    return {"reset_F": float(F), "reset_df1": int(q), "reset_df2": int(df2),
            "reset_p": float(stats.f.sf(F, q, df2))}


def breusch_pagan(resid: np.ndarray, X: np.ndarray) -> dict[str, float]:
    """Breusch-Pagan (1979) in Koenker's (1981) studentised form.

    Auxiliary regression of the SQUARED residuals on the same design; the statistic
    is LM = n·R²_aux ~ chi²(k-1) under homoskedasticity. Koenker's form is used
    rather than the original 0.5·ESS/sigma^4 because the original is derived under
    NORMAL errors, and this project explicitly does not assume residual normality
    (see the framing comment above).

    INFORMATIONAL ONLY — see BP_LABEL. Every reported SE in this project is already
    heteroskedasticity-robust, so a rejection here motivates no change.
    """
    n, k = X.shape
    u = resid ** 2
    _, r_aux, _ = _fit_ols(u, X)
    sst = float(((u - u.mean()) ** 2).sum())
    ssr = float(r_aux @ r_aux)
    if sst <= 0:
        return {"bp_lm": float("nan"), "bp_df": max(k - 1, 0), "bp_p": float("nan")}
    r2_aux = 1.0 - ssr / sst
    lm = n * r2_aux
    df = max(k - 1, 1)
    return {"bp_lm": float(lm), "bp_df": int(df),
            "bp_p": float(stats.chi2.sf(lm, df))}


def _battery_for_model(model_id: str, family: str, label: str,
                       y: np.ndarray, X: np.ndarray, names: list[str],
                       county: np.ndarray, vif_targets: list[str],
                       fips: np.ndarray) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    """The full battery for ONE model. Returns (summary row, vif rows, per-obs frame).

    Everything is computed from (y, X) alone, so the battery is identical for every
    family-A model regardless of which hypothesis it belongs to — that uniformity is
    the point of the exercise.
    """
    n, k = X.shape
    inf = _influence_arrays(y, X)
    resid, fitted = inf["resid"], inf["fitted"]

    sst = float(((y - y.mean()) ** 2).sum())
    ssr = float(resid @ resid)
    r2 = 1.0 - ssr / sst if sst > 0 else float("nan")
    adj = 1 - (1 - r2) * (n - 1) / (n - k) if n > k else float("nan")
    F = ((r2 / (k - 1)) / ((1 - r2) / (n - k))
         if (n > k and k > 1 and r2 < 1) else float("nan"))
    pF = float(stats.f.sf(F, k - 1, n - k)) if np.isfinite(F) else float("nan")

    mI, mE, mz, mp = core_stats.morans_i_block_residuals(resid, county)
    vif = _vif(X, names, [t for t in vif_targets if t in names])
    row = {
        "model_id": model_id, "family": family, "label": label,
        "n": int(n), "k_params": int(k),
        "n_counties": int(pd.unique(county).size),
        "r2": r2, "adj_r2": adj,
        "F_overall": F, "F_df1": int(k - 1), "F_df2": int(n - k), "F_p": pF,
        "F_variance_estimator": "classical (homoskedastic)",
        "moran_I": mI, "moran_E": mE, "moran_z": mz, "moran_p": mp,
        "leverage_max": float(inf["leverage"].max()),
        "leverage_p99": float(np.percentile(inf["leverage"], 99)),
        "cooks_d_max": float(inf["cooks_d"].max()),
        "cooks_d_p99": float(np.percentile(inf["cooks_d"], 99)),
        "vif_max": float(max(vif.values())) if vif else float("nan"),
        **reset_test(y, X, fitted),
        "reset_variance_estimator": RESET_LABEL,
        **breusch_pagan(resid, X),
        "bp_note": BP_LABEL,
        "normality_note": ("not tested: n is large and inference is cluster-robust "
                           "(CLT); the QQ plot is an outlier screen, drawn later "
                           "from the per-observation export"),
    }
    vif_rows = pd.DataFrame({"model_id": model_id, "family": family,
                             "predictor": list(vif), "vif": list(vif.values())})

    per_obs = pd.DataFrame({
        "model_id": model_id, "family": family, "fips": fips,
        "y_outcome": y, "fitted": fitted, "resid": resid,
        "std_resid": inf["std_resid"], "leverage": inf["leverage"],
        "cooks_d": inf["cooks_d"],
    })
    # Poverty partial residual (component-plus-residual view) wherever poverty is
    # in the design; NaN elsewhere, so the column means one thing in every row.
    if "poverty_pct" in names:
        p_idx = names.index("poverty_pct")
        per_obs["poverty_partial_resid"] = resid + inf["beta"][p_idx] * X[:, p_idx]
    else:
        per_obs["poverty_partial_resid"] = np.nan
    return row, vif_rows, per_obs


def build_family_a_designs(du: pd.DataFrame) -> list[dict]:
    """Every family-A model as (model_id, family, label, y, X, names, county, fips).

    Each block REBUILDS the design with the primary module's own helpers
    (_EQ._design, _EQ._h8_tract_indicators, _EQ.H8B_OUTCOMES, …) rather than
    re-deriving a sample here, so a specification change in 12 propagates instead
    of silently diverging. The design is the one 12 fits; only the diagnostics
    are new.

    Inventory (verified on the live tree, W6 task 0; H6 rows removed 2026-08-13):
      H8b  3 outcomes                     H9   2 measures
      H7b  1 descriptive companion

    THE 16 H6 ROWS ARE GONE, NOT MOVED. Family A is the uniform battery over the
    Phase-4 PRIMARY models. The premium/income/FIAR block left the primary
    hypothesis structure on 2026-08-13 for the appendix stage
    11c_SQ3_appendix_fiar_decomposition.py, and its battery rows were retired
    with it (see the module header). Nothing here reads or writes an appendix
    artefact.
    """
    out: list[dict] = []

    # --- H7b (M-3): mirrors the companion in _EQ.compute_h7b ---------------
    panel = _EQ._h7a_panel()
    # The SAME fixed reference 12 uses (AUTHOR DECISION 2026-08-09): the
    # national 2024 policy-weighted median FIAR, read from SQ1's canonical
    # table through 12's own reader so the two can never diverge.
    reference_fiar = _EQ.read_h7_reference()["reference_fiar"]
    counts = panel[_EQ.core_stats.B19001_COLS].to_numpy(float)
    y_star = panel["median_premium"].to_numpy(float) / reference_fiar
    panel = panel.assign(
        overlooked_share=_EQ.bracket_mass_below(counts, y_star)
        / panel["hh_total"].to_numpy(float),
        bracket_cv=_EQ.bracket_cv(counts),
        distance_pct=100.0 * (panel["median_hh_income"].to_numpy(float) - y_star)
        / y_star)
    un = panel[panel["FIAR_median"].to_numpy(float) <= reference_fiar]
    reg = un.dropna(subset=["overlooked_share", "bracket_cv", "distance_pct"]).copy()
    if len(reg):
        # No state FE — the companion is descriptive, exactly as 12 fits it.
        X, names = _EQ._design(reg, ["bracket_cv", "distance_pct"],
                               pd.DataFrame(index=reg.index))
        out.append({
            "model_id": "H7b/companion", "family": "H7b (M-3)",
            "label": "overlooked ~ bracket_cv + distance_pct (descriptive)",
            "y": reg["overlooked_share"].to_numpy(float), "X": X, "names": names,
            "county": reg["fips"].str[:5].to_numpy(), "fips": reg["fips"].to_numpy(),
            "vif_targets": ["bracket_cv", "distance_pct"],
        })

    # --- H8b (M-4): mirrors _EQ.compute_h8b --------------------------------
    ind = _EQ._h8_tract_indicators()
    base = du[["fips", "free_clear_share", "owner_share", "poverty_pct"]].copy()
    h8 = ind.merge(base, on="fips", how="inner").merge(
        _EQ._h6_risk_controls(), on="fips", how="left")
    h8["fc_x_sfha"] = h8["free_clear_share"] * h8["sfha_share"]
    reg_cols = ["free_clear_share", "sfha_share", "fc_x_sfha"] + _EQ.H8B_CONTROLS
    for outcome, out_label in _EQ.H8B_OUTCOMES:
        sub = h8.dropna(subset=[outcome] + reg_cols)
        sub = sub[np.isfinite(sub[outcome])].reset_index(drop=True)
        if not len(sub):
            continue
        sd = pd.get_dummies(sub["fips"].str[:2], prefix="state", drop_first=True)
        X, names = _EQ._design(sub, reg_cols, sd)
        out.append({
            "model_id": f"H8b/{outcome}", "family": "H8b (M-4)",
            "label": f"{out_label} ~ free_clear x sfha (ecological)",
            "y": sub[outcome].to_numpy(float), "X": X, "names": names,
            "county": sub["fips"].str[:5].to_numpy(), "fips": sub["fips"].to_numpy(),
            "vif_targets": reg_cols,
        })

    # --- H9 (M-5): mirrors the gradient block in _EQ.compute_h9 ------------
    crs = _EQ.compute_h9_tract_measures()
    base9 = du[["fips", "poverty_pct", "state_fips"] + _EQ._CONTROL_COLS].copy()
    df9 = crs.merge(base9, on="fips", how="inner")
    for outcome, out_label in (("crs_participation_share", "CRS participation share"),
                               ("crs_depth_mean_class", "CRS depth (mean class)")):
        need = ["poverty_pct"] + _EQ._CONTROL_COLS
        sub = df9.dropna(subset=[outcome] + need).reset_index(drop=True)
        if not len(sub):
            continue
        sd = pd.get_dummies(sub["state_fips"], prefix="state", drop_first=True)
        X, names = _EQ._design(sub, need, sd)
        out.append({
            "model_id": f"H9/{outcome}", "family": "H9 (M-5)",
            "label": f"{out_label} ~ poverty + SQ2 controls",
            "y": sub[outcome].to_numpy(float), "X": X, "names": names,
            "county": sub["fips"].str[:5].to_numpy(), "fips": sub["fips"].to_numpy(),
            "vif_targets": need,
        })
    return out


def assemble_battery(designs: list[dict]) -> dict[str, Any]:
    """Run _battery_for_model over *designs* and stack the three frames.

    Separated from run_family_a_battery so the assembly INVARIANT — every model_id
    appears in the per-observation export with exactly n rows — is testable on
    synthetic designs, without the live ACS/NFIP inputs.

    The float32 guard lives here: diagnostic quantities are read at three or four
    significant digits by every consumer, so above DIAG_EXPORT_FLOAT32_ROW_LIMIT
    rows the export is downcast rather than allowed to grow unnoticed.
    """
    rows, vifs, obs = [], [], []
    for d in designs:
        row, vif_rows, per_obs = _battery_for_model(
            d["model_id"], d["family"], d["label"], d["y"], d["X"], d["names"],
            d["county"], d["vif_targets"], d["fips"])
        rows.append(row)
        vifs.append(vif_rows)
        obs.append(per_obs)

    battery = pd.DataFrame(rows)
    vif_df = (pd.concat(vifs, ignore_index=True) if vifs
              else pd.DataFrame(columns=["model_id", "family", "predictor", "vif"]))
    per_obs = (pd.concat(obs, ignore_index=True) if obs
               else pd.DataFrame(columns=["model_id", "family", "fips"]))

    downcast = len(per_obs) > DIAG_EXPORT_FLOAT32_ROW_LIMIT
    if downcast:
        for c in per_obs.columns:
            if pd.api.types.is_float_dtype(per_obs[c]):
                per_obs[c] = per_obs[c].astype("float32")
    return {"battery": battery, "vif": vif_df, "per_obs": per_obs,
            "float32": downcast}


def run_family_a_battery(du: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """W6 task 1: the battery over every family-A model + the per-obs export.

    H7a IS DELIBERATELY ABSENT, and its absence needs no masking hook: H7a is a
    one-sided county-cluster BOOTSTRAP contrast between two shares, not an OLS fit,
    so it has no design matrix, no residual and no leverage. Nothing in this
    function can produce an H7a quantity as a by-product. (run_new_primary_se_
    comparison makes the same point for the SE comparison.)
    """
    designs = build_family_a_designs(du)
    assembled = assemble_battery(designs)
    battery, vif_df, per_obs = (assembled["battery"], assembled["vif"],
                                assembled["per_obs"])
    n_rows, downcast = len(per_obs), assembled["float32"]

    print("\n" + "=" * 78)
    print(f"W6  DIAGNOSTIC BATTERY — family A ({len(designs)} models)   {YEAR}")
    print("-" * 78)
    print("  normality: NOT tested (large n + cluster-robust SE = CLT); the QQ plot")
    print("             is an outlier screen, drawn later from the per-obs export.")
    print(f"  RESET:     fitted powers {RESET_POWERS} — {RESET_LABEL}")
    print(f"  BP:        {BP_LABEL}")
    print("  Diagnostics are REPORTED; any reaction is a later documented decision.")
    print("=" * 78)
    print(f"  {'model_id':<34}{'n':>8}{'R2':>8}{'RESET p':>10}{'BP p':>10}"
          f"{'Moran p':>10}{'maxCook':>10}")
    print("  " + "-" * 88)
    for _, r in battery.iterrows():
        print(f"  {r['model_id']:<34}{int(r['n']):>8,}{r['r2']:>8.3f}"
              f"{r['reset_p']:>10.1e}{r['bp_p']:>10.1e}{r['moran_p']:>10.1e}"
              f"{r['cooks_d_max']:>10.4f}")
    print(f"\n  per-observation export: {n_rows:,} rows"
          f"{' — stored as float32 (above the ' + f'{DIAG_EXPORT_FLOAT32_ROW_LIMIT:,}' + '-row guard)' if downcast else ''}")
    return {"battery": battery, "vif": vif_df, "per_obs": per_obs,
            "n_models": len(designs), "float32": downcast}


def run_assumption_tests(df: pd.DataFrame, state_dummies: pd.DataFrame):
    """Per individual model: overall F-test (relevance), the poverty slope under HC1 and
    county-cluster SE, and block Moran's I on the residuals.  VIF is computed once (the
    design X is shared).  Returns (tests_df, vif_df).

    Trimmed on purpose: HC3, the joint Wald test, Breusch-Pagan and residual skew/kurtosis
    were dropped — on tract data heteroskedasticity is a given (so we just use robust SE),
    HC3 barely moves from HC1 at this n, and the paper reports HC1 + county-cluster only."""
    reg_cols = ["poverty_pct"] + _CONTROL_COLS
    X, names = _design(df, reg_cols, state_dummies)
    n, k = X.shape
    XtX_inv = np.linalg.pinv(X.T @ X)
    p_idx = names.index("poverty_pct")
    county = df["fips"].str[:5].to_numpy()

    vif = _vif(X, names, reg_cols)
    vif_df = pd.DataFrame({"predictor": list(vif), "vif": list(vif.values())})

    print("\n" + "=" * 78)
    print(f"R8  LEGACY / PENDING DIAGNOSTICS  ({YEAR})   n={n:,}  k={k}  "
          f"clusters(county)={pd.unique(county).size:,}")
    print("-" * 78)
    print("Diagnostic fits for the historical Section-1.4 metric family.")
    print("These rows are NOT current primary D1 models: they do not validate the")
    print("D1 specification and are not robustness of it. D1 Part 1's robustness")
    print("is R18; Section 1.3's is R12/R13/R15.")
    print("    transform(metric_i) = b0 + b_pov*poverty_i + controls_i + stateFE_i + e_i")
    print("-" * 78)
    print_architecture_status_map()
    print("=" * 78)

    rows = []
    for name, _col, _kind, label in METRICS:
        y = df[name].to_numpy(float)
        beta, resid, _ = _fit_ols(y, X)

        # --- overall relevance ---
        sst = float(((y - y.mean()) ** 2).sum())
        ssr = float(resid @ resid)
        r2 = 1 - ssr / sst
        adj = 1 - (1 - r2) * (n - 1) / (n - k)
        F = (r2 / (k - 1)) / ((1 - r2) / (n - k))
        pF = float(stats.f.sf(F, k - 1, n - k))

        # --- poverty slope under HC1 and county-cluster SE ---
        b = beta[p_idx]
        se = {}
        for kk, cl in [("HC1", None), ("cluster", county)]:
            cov, dof = _cov_sandwich(X, resid, XtX_inv, kk if cl is None else "cluster",
                                     cluster=cl)
            s = np.sqrt(max(cov[p_idx, p_idx], 0.0))
            se[kk] = (s, b / s if s > 0 else np.nan, 2 * stats.t.sf(abs(b / s), dof))

        # --- spatial autocorrelation of residuals ---
        mI, mE, mz, mp = core_stats.morans_i_block_residuals(resid, county)

        # --- W6 retrofit: RESET + BP, so the Section-1 models carry the SAME
        #     battery as the Phase-4 models and the chapter can state one canon
        #     rather than one per family. Labels travel with the numbers.
        reset = reset_test(y, X, X @ beta)
        bp = breusch_pagan(resid, X)

        _arch = metric_architecture_status(name)
        print(f"\n{label}  {_ARCH_TAG[_arch['architecture_status']]}")
        print(f"  Overall F({k-1},{n-k}) = {F:,.1f}, p={pF:.1e}   R2={r2:.3f}  adjR2={adj:.3f}")
        print(f"  Poverty slope {b:+.4f}:  t/p  HC1 {se['HC1'][1]:6.2f}/{se['HC1'][2]:.1e}"
              f" | county-cluster {se['cluster'][1]:6.2f}/{se['cluster'][2]:.1e}")
        print(f"  Moran's I(resid, county-block) = {mI:+.4f}, z={mz:,.1f}, p={mp:.1e}"
              f" {'[spatial dep. -> county-cluster SE]' if np.isfinite(mp) and mp < 0.05 else ''}")
        print(f"  RESET F({reset['reset_df1']},{reset['reset_df2']}) = "
              f"{reset['reset_F']:,.1f}, p={reset['reset_p']:.1e}   |   "
              f"BP chi2({bp['bp_df']}) = {bp['bp_lm']:,.1f}, p={bp['bp_p']:.1e}")

        rows.append({
            "metric": name, "label": label, "n": n, "k": k, "r2": r2, "adj_r2": adj,
            "F_overall": F, "F_df1": k - 1, "F_df2": n - k, "F_p": pF,
            "poverty_coef": b,
            "se_hc1": se["HC1"][0], "t_hc1": se["HC1"][1], "p_hc1": se["HC1"][2],
            "se_cluster_county": se["cluster"][0], "t_cluster": se["cluster"][1], "p_cluster": se["cluster"][2],
            "moran_I": mI, "moran_E": mE, "moran_z": mz, "moran_p": mp,
            **reset, "reset_variance_estimator": RESET_LABEL,
            **bp, "bp_note": BP_LABEL,
            # Reporting metadata, appended AFTER every numeric column so the
            # existing consumers (13_figures reads this frame back as
            # equity_diagnostic_tests_{YEAR}.csv, by column NAME) are unaffected.
            **_arch,
        })

    print("\nVariance inflation factors (continuous predictors):")
    for _, r in vif_df.iterrows():
        print(f"  {r['predictor']:16s} VIF = {r['vif']:.2f}")
    print("  (VIF < 5 uncritical, > 10 problematic.)")

    return pd.DataFrame(rows), vif_df


# ---------------------------------------------------------------------------
# Robustness battery (moved verbatim from 11_SQ3_equity.py)
# ---------------------------------------------------------------------------
def _cluster_slope(y, X, p_idx, cluster):
    """OLS poverty slope with county-cluster-robust SE.  Returns (coef, se, t, p, n)."""
    beta, resid, XtX_inv = _fit_ols(y, X)
    cov, dof = _cov_sandwich(X, resid, XtX_inv, "cluster", cluster=cluster)
    b = float(beta[p_idx]); se = float(np.sqrt(max(cov[p_idx, p_idx], 0.0)))
    t = b / se if se > 0 else np.nan
    return b, se, t, float(2 * stats.t.sf(abs(t), dof)), len(y)


def _demean_by_group(mat: np.ndarray, group: np.ndarray) -> np.ndarray:
    """Subtract the group mean from every column (within transformation for FE)."""
    d = pd.DataFrame(mat)
    return (d - d.groupby(group).transform("mean")).to_numpy(float)


# _frac_logit MOVED to 11_SQ3_equity.py on 2026-08-13, when the author approved
# the fractional logit as the PRIMARY estimator for the contents coverage share.
# It is aliased below beside the other borrowed estimators, so R6 keeps calling
# exactly the same function it always called and the two stages cannot grow two
# fractional logits. The estimator body did not change; only its address did.
# 12 cannot import 12b (12b imports 12), so the shared definition has to live in
# 12 — the same reason `ols`, `_design` and `_cov_sandwich` live there.


def run_robustness(df: pd.DataFrame, state_dummies: pd.DataFrame,
                   du: pd.DataFrame) -> pd.DataFrame:
    """Robustness battery, all with county-cluster SE:
      baseline        state FE, tracts with observed policies. The machine
                      identifier is unchanged; it is the HISTORICAL Section-1.4
                      baseline, not a current primary specification
      county_fe       county FE (within) instead of state FE — absorbs spatial structure
      pop_weighted    population-weighted WLS — guards against ACS small-tract attenuation
      zero_inclusive  full tract universe with zeros where no policy is observed
                      (extensive + intensive combined) — the $/count metrics only
      extensive_lpm   any-observed-policy (0/1) LPM on the universe — pure extensive margin
      frac_logit      Papke-Wooldridge fractional logit for the contents-coverage share
    """
    cols = ["poverty_pct"] + _CONTROL_COLS
    county = df["fips"].str[:5].to_numpy()

    def _row(spec, metric, kind, res, note=""):
        b, se, t, p, nn = res
        # `spec` stays the machine identifier it has always been — "baseline"
        # included — because consumers slice on it (main() writes r02-r06 by
        # `spec` value). The row's STATUS travels in its own two columns instead
        # of being encoded in a renamed identifier.
        return {"spec": spec, "metric": metric, "transform": kind, "poverty_coef": b,
                "se": se, "t": t, "p": p, "n": nn, "note": note,
                **metric_architecture_status(metric, spec)}

    rows = []
    print("\n" + "=" * 78)
    print(f"R2-R6  LEGACY / PENDING SPECIFICATION DIAGNOSTICS ({YEAR}) — poverty "
          f"slope across")
    print("       specifications, county-cluster SE")
    print("-" * 78)
    print("These rows are NOT robustness of a current primary SQ3 model. D1 Part 1's")
    print("robustness is R18; Section 1.3's is R12/R13/R15.")
    print("    historical baseline  transform(metric) ~ poverty + controls + stateFE  (observed-policy tracts)")
    print("    zero_inclusive       the same equation on ALL ACS tracts (metric = 0 where no policy observed)")
    print("    county_fe            within-county demeaned (county FE instead of state FE)")
    print("    pop_weighted         the historical baseline, WLS with weights = sqrt(population)")
    print("    extensive_lpm        [SUPERSEDED] 1[any observed policy] ~ poverty + LEGACY controls + stateFE")
    print("                         (universe). The current extensive margin is D1 Part 1 (logit) and its")
    print("                         estimator-form robustness is R18, on the D1 covariate set.")
    print("    frac_logit           [PENDING DIAGNOSTIC] contents share ~ logistic( poverty + controls +")
    print("                         stateFE ). NOT A SELECTED ESTIMATOR — one candidate family for the")
    print("                         pending contents-takeup specification review.")
    print("  (`baseline` remains the machine identifier in the `spec` column; each")
    print("   row's status travels in architecture_status / architecture_note.)")
    print("-" * 78)
    print_architecture_status_map()
    print("=" * 78)

    # --- conditional-sample specifications (tracts with observed policies) ---
    X_s, names_s = _design(df, cols, state_dummies)
    p_s = names_s.index("poverty_pct")
    Md = _demean_by_group(df[cols].to_numpy(float), county)          # within-county design
    sw = np.sqrt(df["population"].clip(lower=1.0).to_numpy(float))   # WLS weights
    for name, _c, kind, _label in METRICS:
        y = df[name].to_numpy(float)
        rows.append(_row("baseline",     name, kind, _cluster_slope(y, X_s, p_s, county)))
        yd = _demean_by_group(y.reshape(-1, 1), county).ravel()
        rows.append(_row("county_fe",    name, kind, _cluster_slope(yd, Md, 0, county)))
        rows.append(_row("pop_weighted", name, kind, _cluster_slope(y * sw, X_s * sw[:, None], p_s, county)))

    # --- universe specifications (all ACS-valid tracts, zeros where unobserved) ---
    cu = du["fips"].str[:5].to_numpy()
    sd_u = pd.get_dummies(du["state_fips"], prefix="state", drop_first=True)
    Xu, names_u = _design(du, cols, sd_u)
    pu = names_u.index("poverty_pct")
    n_pres = int(du["any_nfip_policy"].sum())
    print(f"  Universe: {len(du):,} tracts, {n_pres:,} with observed policies "
          f"({100*n_pres/len(du):.1f}%), {len(du)-n_pres:,} without.")
    for name, _c, kind, _label in METRICS:
        if name == "contents_takeup":
            continue                                                 # a share needs policies
        rows.append(_row("zero_inclusive", name, kind, _cluster_slope(du[name].to_numpy(float), Xu, pu, cu)))
    rows.append(_row("extensive_lpm", "any_nfip_policy", "pp",
                     _cluster_slope(du["any_nfip_policy"].to_numpy(float) * 100.0, Xu, pu, cu),
                     "prob(any observed policy), pp per +1pp poverty"))

    # --- fractional logit for the contents-coverage share (conditional sample) ---
    yf = df["share_contents_y1"].astype(float).to_numpy()
    beta_f, cov_f, mu_f = _frac_logit(yf, X_s, county)
    ape = float(beta_f[p_s] * np.mean(mu_f * (1 - mu_f)) * 100.0)     # pp of share per +1pp
    se_b = float(np.sqrt(max(cov_f[p_s, p_s], 0.0)))
    t_b = beta_f[p_s] / se_b if se_b > 0 else np.nan
    p_b = float(2 * stats.norm.sf(abs(t_b)))
    rows.append({"spec": "frac_logit", "metric": "contents_takeup", "transform": "logit",
                 "poverty_coef": float(beta_f[p_s]), "se": se_b, "t": t_b, "p": p_b,
                 "n": len(yf), "note": f"APE {ape:+.3f} pp/pp"})

    out = pd.DataFrame(rows)
    _sh = {"n_policies": "npol", "total_coverage": "cover", "building_ded": "bded",
           "contents_ded": "cded", "combined_ded": "kded", "contents_takeup": "take"}
    _spec_label = {"baseline": "historical baseline"}
    for spec in ["baseline", "county_fe", "pop_weighted", "zero_inclusive"]:
        sub = out[out["spec"] == spec]
        vals = "  ".join(f"{_sh.get(mm, mm)}:{cc:+.4f}"
                         for mm, cc in zip(sub["metric"], sub["poverty_coef"]))
        print(f"  {_spec_label.get(spec, spec):20s} {vals}")
    _lpm = out[out["spec"] == "extensive_lpm"].iloc[0]
    _fl = out[out["spec"] == "frac_logit"].iloc[0]
    print(f"  extensive_lpm {architecture_tag('any_nfip_policy', 'extensive_lpm')}   "
          f"prob(any observed policy): {float(_lpm['poverty_coef']):+.4f} pp/pp "
          f"(p={float(_lpm['p']):.1e}){_stars(float(_lpm['p']))}")
    print(f"      R5 is the SUPERSEDED LEGACY-CONTROL LPM. Current D1 Part-1")
    print(f"      robustness is R18, which uses the D1 covariate set.")
    print(f"  frac_logit {architecture_tag('contents_takeup', 'frac_logit')}   "
          f"contents share: logit beta {float(_fl['poverty_coef']):+.4f} "
          f"(p={float(_fl['p']):.1e}){_stars(float(_fl['p']))}, {_fl['note']}")
    print(f"      R6 is a PENDING DIAGNOSTIC and NOT A SELECTED ESTIMATOR: it is")
    print(f"      evidence for the contents-takeup specification review, not")
    print(f"      robustness of a current primary contents model.")
    return out


# ---------------------------------------------------------------------------
# R7 — extreme-case screen sensitivity (poverty_total floors)
# ---------------------------------------------------------------------------
def run_extreme_threshold_sensitivity() -> pd.DataFrame:
    """How the joint high-poverty x high-flood x no-2024-policy count moves with
    the poverty_total stability floor.  The primary screen (11_SQ3_equity.py) uses
    floor = MIN_POV_UNIVERSE; the floor is a stability rule against tiny denominators,
    not a substantive threshold — this table documents its (small) influence."""
    pov = load_poverty_universe()
    pov_hi_cut = float(pov["poverty_pct"].quantile(2.0 / 3.0))
    fld_hi_cut = float(pov["flood_eal"].quantile(2.0 / 3.0))
    joint = ((pov["poverty_pct"] >= pov_hi_cut)
             & (pov["flood_eal"] >= fld_hi_cut)
             & (pov["n_policies"] == 0))
    rows = []
    for floor in (0, 250, 500, 1000):
        m = joint & (pov["poverty_total"] >= floor)
        rows.append({"min_poverty_total": floor,
                     "n_qualifying_tracts": int(m.sum()),
                     "n_states": int(pov.loc[m, "state_abbr"].nunique()),
                     "is_primary_floor": floor == MIN_POV_UNIVERSE})
    out = pd.DataFrame(rows)
    print("\n" + "=" * 78)
    print(f"R7  EXTREME-CASE SCREEN SENSITIVITY ({YEAR}) - poverty_total floor")
    print("-" * 78)
    print(f"  Screen: poverty >= {pov_hi_cut:.1f}% AND flood EAL >= ${fld_hi_cut:,.0f} "
          f"AND no NFIP policy in force observed in {YEAR}.")
    for _, r in out.iterrows():
        tag = "  <- primary" if r["is_primary_floor"] else ""
        print(f"  floor >= {int(r['min_poverty_total']):>5,}: "
              f"{int(r['n_qualifying_tracts']):>6,} tracts in "
              f"{int(r['n_states'])} states{tag}")
    return out


# ---------------------------------------------------------------------------
# R9 — influence summary
# ---------------------------------------------------------------------------
def summarize_influence(diagnostics: pd.DataFrame) -> pd.DataFrame:
    """Leverage is uniformly ~k/n because the design is dominated by state FE, and no
    single tract is influential (max Cook's D << 0.5 everywhere) — the reason the
    leverage/Cook's figure was dropped in favour of this table."""
    kn = float(diagnostics["k_params"].iloc[0]) / float(diagnostics["n_obs"].iloc[0])
    print("\n" + "=" * 78)
    print(f"R9  INFLUENCE — LEGACY / PENDING  (leverage ~ k/n = {kn:.5f}; "
          f"max Cook's D per metric)")
    print("-" * 78)
    print("  Influence diagnostics for the historical Section-1.4 metric family;")
    print("  none of these outcomes is a current primary SQ3 estimand.")
    print("=" * 78)
    rows = []
    for nm, g in diagnostics.groupby("metric", sort=False):
        n_hi = int((g["cooks_d"] > 4.0 / g["n_obs"].iloc[0]).sum())
        _arch = metric_architecture_status(nm)
        print(f"  {nm:16s} {_ARCH_TAG[_arch['architecture_status']]:<13s} "
              f"max Cook's D = {g['cooks_d'].max():.4f}   "
              f"(mean leverage {g['leverage'].mean():.5f}, tracts > 4/n: {n_hi:,})")
        rows.append({"metric": nm, "max_cooks_d": float(g["cooks_d"].max()),
                     "mean_leverage": float(g["leverage"].mean()),
                     "n_cooks_gt_4_over_n": n_hi,
                     "k_over_n": kn,
                     # reporting metadata only; every numeric column above is
                     # unchanged and unmoved.
                     **_arch})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# R10 — pooled model detail + shared-controls consistency check
# ---------------------------------------------------------------------------
def print_pooled_detail(pooled: pd.DataFrame) -> None:
    """Full per-metric pooled slopes (computed by the primary module, printed here) and
    the consistency check: std_slope_individual = individual coef * sd_pov/sd_metric.
    Close values => the shared-control simplification of the pooled model is harmless;
    a gap signals the controls would need to be interacted with the metric too.

    NOT APPLICABLE under the current architecture: a pooled synthesis averages
    ACROSS outcomes, and Section 1.4 holds a single PENDING diagnostic since D1,
    so the primary module returns an empty frame. This prints that fact rather
    than fabricating a one-outcome 'average'."""
    print("\n" + "=" * 78)
    print(f"R10  POOLED MODEL DETAIL ({YEAR}) - z(metric) ~ poverty_z x C(metric) + "
          "shared controls")
    print("-" * 78)
    if pooled.empty:
        print("  NOT APPLICABLE — no current Section-1.4 pooled synthesis exists.")
        print("  Since Section D1 took presence and coverage, Section 1.4 holds a")
        print("  SINGLE retained diagnostic — the contents coverage share on the")
        print("  LEGACY control set, superseded by the approved fractional-logit")
        print("  primary in 11_SQ3_equity.py — and an average across one outcome")
        print("  is not a synthesis. The legacy six-outcome pooled model is")
        print("  reported under R11, labelled legacy.")
        return
    print("  Slopes in metric-SD per +1 SD poverty; SE clustered by county.")
    print("  'indiv' = individually-fit standardised slope (consistency check).")
    for _, r in pooled[pooled["model"] == "interaction"].iterrows():
        d = r["poverty_slope_sd"] - r["std_slope_individual"]
        print(f"  {r['metric']:16s} pooled {r['poverty_slope_sd']:+.4f} "
              f"(SE {r['se']:.4f}, p={r['p']:.2g}){r['stars']}"
              f"  | indiv {r['std_slope_individual']:+.4f}  (diff {d:+.4f})")
    avg = pooled[pooled["model"] == "average"].iloc[0]
    print("-" * 78)
    print(f"  AVERAGE effect   {avg['poverty_slope_sd']:+.4f}  "
          f"(SE {avg['se']:.4f}, p={avg['p']:.2g}){avg['stars']}")


# ---------------------------------------------------------------------------
# R11 — Legacy log1p-OLS functional-form comparison (policy count)
# ---------------------------------------------------------------------------
def run_legacy_count_ols(df: pd.DataFrame,
                         state_dummies: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """R11: the pre-refactor log1p(n_policies)-on-POVERTY OLS and the legacy
    six-outcome pooled model, recomputed with the primary module's estimator on
    the identical conditional sample.  These are FUNCTIONAL-FORM comparisons
    only — the primary result for the policy count is the Section 1.3
    log-linear OLS on flood x income (11_SQ3_equity.py), which models the FULL
    universe including zero-policy tracts; this legacy poverty-gradient OLS
    conditions on observed policies."""
    models6 = _EQ.compute_primary_poverty_models(df, state_dummies,
                                                 metrics=_EQ.METRICS)
    ind = models6["individual"]
    leg = ind[ind["metric"] == "n_policies"].copy()
    leg.insert(0, "block", "Legacy log1p-OLS functional-form comparison")
    pooled6 = models6["pooled"].copy()
    pooled6.insert(0, "block", "Legacy six-outcome pooled model")
    out = pd.concat([leg, pooled6], ignore_index=True)

    r = leg.iloc[0]
    print("\n" + "=" * 78)
    print(f"R11  LEGACY log1p-OLS FUNCTIONAL-FORM COMPARISON ({YEAR})")
    print("-" * 78)
    print("  The policy count is now modelled by the primary Section 1.3 "
          "log-linear OLS")
    print("  (flood x income, full universe incl. zero-policy tracts; 12_SQ4).")
    print("  Legacy OLS below: log1p(n_policies) ~ poverty + controls + state FE, "
          "conditional")
    print("  sample (tracts with observed policies) - retained for functional-form "
          "continuity")
    print("  only; a different design and sample from the primary model.")
    print(f"    poverty slope {r['poverty_coef_per_pp']:+.4f}/pp "
          f"(cluster SE {r['se_cluster']:.4f}, p {r['p_cluster']:.2g}); "
          f"effect per +10pp poverty {r['effect_per_10pp']:+.1f}%")
    print("  The n_policies rows of R1-R6/R8/R9 belong to this legacy comparison.")
    return out, models6


# ---------------------------------------------------------------------------
# R12/R13/R15 — Section 1.3 robustness (companion to the primary log-linear OLS)
# ---------------------------------------------------------------------------
# The NB2 estimator lives HERE since the 2026-07-23 simplification (option A):
# the primary script fits only the log-linear OLS and never estimates a count
# family; 12b answers ONE question — does the substantive Section 1.3
# conclusion survive the NB2 (rounded-count) specification and the alternative
# tract-size controls?

def fit_nb2_count_model(y: np.ndarray, X: np.ndarray, names: list[str],
                        county: np.ndarray,
                        offset: "np.ndarray | None" = None) -> dict:
    """NB2 count model with county-clustered covariance (moved verbatim from
    the pre-simplification 12_SQ4_equity.fit_count_model, NB2 branch only).
    The internal Poisson GLM exists purely to produce START VALUES for the NB2
    optimizer — it is never reported and no model selection happens here."""
    import warnings as _w
    import statsmodels.api as sm
    n, k = X.shape
    G = int(pd.unique(county).size)
    ck = {"cov_type": "cluster", "cov_kwds": {"groups": county}}
    caught: list[str] = []
    with _w.catch_warnings(record=True) as wlist:
        _w.simplefilter("always")
        pois = sm.GLM(y, X, family=sm.families.Poisson(), offset=offset).fit()
        mu0 = np.asarray(pois.fittedvalues)
        a0 = float(np.clip(((y - mu0) ** 2 - mu0).sum() / (mu0 ** 2).sum(),
                           1e-3, 50.0))
        start = np.r_[np.asarray(pois.params), a0]
        mod = sm.NegativeBinomial(y, X, loglike_method="nb2", offset=offset)
        res = None
        for method, maxiter in (("bfgs", 1000), ("newton", 300), ("nm", 8000)):
            try:
                cand = mod.fit(disp=0, method=method, maxiter=maxiter,
                               start_params=start, **ck)
                ok = (np.all(np.isfinite(np.asarray(cand.params)))
                      and np.all(np.isfinite(np.asarray(cand.cov_params())))
                      and bool(cand.mle_retvals.get("converged", False)))
            except Exception as e:                       # noqa: BLE001
                caught.append(f"NB2 {method}: {e}")
                continue
            res = cand
            if ok:
                break
            caught.append(f"NB2 {method}: no clean convergence, trying fallback")
            start = np.asarray(cand.params)              # warm-start the fallback
        if res is None:
            raise ValueError("NB2 estimation failed under all optimizers "
                             f"(bfgs/newton/nm): {caught}")
        params = np.asarray(res.params)[:-1]             # mean parameters
        alpha = float(np.asarray(res.params)[-1])
        alpha_se = float(np.sqrt(max(np.asarray(res.cov_params())[-1, -1], 0.0)))
        conv = bool(res.mle_retvals.get("converged", False))
        caught += sorted({str(w.message) for w in wlist})
    cov = np.asarray(res.cov_params())[:k, :k]
    if not np.all(np.isfinite(params)) or not np.all(np.isfinite(cov)):
        raise ValueError("NB2: non-finite coefficients or covariance.")
    return {"family": "nb2", "names": names, "params": params, "cov": cov,
            "alpha": alpha, "alpha_se": alpha_se, "n": n, "k": k, "G": G,
            "converged": conv, "warnings": "; ".join(caught) if caught else ""}


def _conclusion_fields(effects: pd.DataFrame, joint_p: float) -> dict:
    """The three substantive-comparison fields (§7): per-group direction signs,
    the joint-test conclusion at 5%, and the income-group ordering."""
    ef = effects.set_index("income_group")
    est = ef.loc[list(INCOME_GROUPS), "estimate"].astype(float)
    return {"signs": tuple(np.sign(est).astype(int)),
            "joint_significant": bool(joint_p < 0.05),
            "ordering": tuple(est.sort_values(ascending=False).index)}


def run_count_model_robustness() -> dict[str, pd.DataFrame]:
    """Section 1.3 robustness.  Reuses the primary module's sample/design
    functions (single calculation path) and cross-checks the OLS refit against
    the primary CSV.

    R12  NB2 (rounded counts, headline spec) vs the primary log-linear OLS:
         direction of the three group associations, joint-test conclusion,
         income-group ordering.  Material divergence => loud STOP warning.
    R13  owner-occupied-stock offset (NB2; coefficient fixed at 1;
         owner_occupied > 0 only) — alternative handling of zero housing stock
    R15  alternative tract-size control specifications (OLS, B/C vs A)
    """
    du, _info = _EQ.prepare_analysis_universe()
    cs, _excl = _EQ.prepare_policy_count_sample(du)
    _EQ.validate_policy_count_sample(cs, du)
    sd = pd.get_dummies(cs["state_fips"], prefix="state", drop_first=True)
    county = cs["county_fips"].to_numpy()
    spec = _EQ.COUNT_HEADLINE_SPEC

    out: dict[str, pd.DataFrame] = {}
    print("\n" + "=" * 78)
    print(f"R12/R13/R15  SECTION 1.3 ROBUSTNESS ({YEAR}) - flood x income, "
          f"headline spec {spec}")
    print("=" * 78)

    # --- primary OLS refit + cross-check against the primary CSV -------------
    fit_ols = _EQ.fit_policy_count_ols(cs, spec, sd)
    ef_ols = _EQ.compute_group_specific_flood_effects(fit_ols)
    joint_ols = _EQ.compute_interaction_test(fit_ols)
    prim_path = os.path.join(PRIM_READ_DIR,
                             f"01_policy_count_income_effects_{YEAR}.csv")
    if os.path.exists(prim_path):
        prim = pd.read_csv(prim_path).set_index("income_group")
        ours = _EQ.compute_income_effects(fit_ols, cs).set_index("income_group")
        d = float((prim["delta_log1p"] - ours["delta_log1p"]).abs().max())
        assert d < 1e-9, (f"OLS refit diverges from the primary CSV "
                          f"(max delta diff {d:.2e}).")
        print(f"  Primary OLS refit consistency vs primary CSV: OK "
              f"(max delta diff {d:.1e}).")
    else:
        log.warning("%s not found — consistency check skipped; "
                    "run 11_SQ3_equity.py first.", prim_path)

    # --- R12: NB2 (rounded counts) vs primary OLS ----------------------------
    y_round = cs["n_policies_count"].to_numpy(float)
    X, names = _EQ.build_policy_count_design(cs, spec, sd)
    fit_nb = fit_nb2_count_model(y_round, X, names, county)
    sl_nb = _EQ.compute_group_specific_flood_effects(fit_nb)
    joint_nb = _EQ.compute_interaction_test(fit_nb)
    c_ols = _conclusion_fields(ef_ols, joint_ols["p"])
    c_nb = _conclusion_fields(sl_nb, joint_nb["p"])
    agree = (c_ols["signs"] == c_nb["signs"]
             and c_ols["joint_significant"] == c_nb["joint_significant"]
             and c_ols["ordering"] == c_nb["ordering"])
    r12 = pd.concat([ef_ols.assign(variant="primary_log_ols_unrounded",
                                   joint_p=joint_ols["p"]),
                     sl_nb.assign(variant="nb2_rounded", joint_p=joint_nb["p"],
                                  nb2_alpha=fit_nb["alpha"],
                                  nb2_alpha_se=fit_nb["alpha_se"])],
                    ignore_index=True)
    r12["substantive_agreement"] = agree
    out["r_policy_count_nb2_vs_ols"] = r12
    print("\nR12  NB2 count model (ROUNDED counts) vs primary log-linear OLS:")
    so, sn = ef_ols.set_index("income_group"), sl_nb.set_index("income_group")
    for g in INCOME_GROUPS:
        print(f"  {g:8s} OLS slope {so.loc[g, 'estimate']:+.3f} "
              f"(SE {so.loc[g, 'se']:.3f})  |  NB2 "
              f"{sn.loc[g, 'estimate']:+.3f} (SE {sn.loc[g, 'se']:.3f})")
    print(f"  Joint interaction p: OLS {joint_ols['p']:.2g}  |  NB2 "
          f"{joint_nb['p']:.2g};  NB2 alpha {fit_nb['alpha']:.3f} "
          f"(SE {fit_nb['alpha_se']:.3f}).")
    print(f"  Substantive comparison — signs {c_ols['signs']} vs {c_nb['signs']}; "
          f"joint sig. {c_ols['joint_significant']} vs {c_nb['joint_significant']};")
    print(f"  ordering {'/'.join(c_ols['ordering'])} vs "
          f"{'/'.join(c_nb['ordering'])}  ->  "
          + ("AGREE (conclusion robust to the NB2 specification)." if agree else
             "DIVERGE"))
    if not agree:
        log.warning("R12: NB2 and the primary OLS reach MATERIALLY DIFFERENT "
                    "substantive conclusions — STOP and consult before writing "
                    "the final interpretation (simplification §7).")
        print("  *** WARNING: materially different substantive conclusions — "
              "STOP and consult before the final interpretation. ***")

    # --- R13: owner-occupied-stock offset spec (NB2) -------------------------
    m_pos = cs["owner_occupied"].astype(float) > 0
    subo = cs[m_pos].reset_index(drop=True)
    n_dropped = int(len(cs) - len(subo))
    _EQ._COUNT_SPECS.setdefault("R13_offset", ["owner_share", "mortgage_share"])
    sd_o = pd.get_dummies(subo["state_fips"], prefix="state", drop_first=True)
    Xo, names_o = _EQ.build_policy_count_design(subo, "R13_offset", sd_o)
    # Remove the temporary spec immediately: it must not leak into the R15
    # specification loop (there it would be fitted WITHOUT the offset).
    _EQ._COUNT_SPECS.pop("R13_offset", None)
    off = np.log(subo["owner_occupied"].astype(float).to_numpy())
    fo = fit_nb2_count_model(subo["n_policies_count"].to_numpy(float), Xo,
                             names_o, subo["county_fips"].to_numpy(), offset=off)
    sl_o = _EQ.compute_group_specific_flood_effects(fo)
    sl_o.insert(0, "spec", "offset_log_owner_occ")
    sl_o["n_dropped_zero_stock"] = n_dropped
    out["r_policy_count_offset"] = sl_o
    print(f"\nR13  Offset spec offset(log(owner_occupied)), coefficient fixed at 1 "
          f"(size-standardised, NB2):")
    print(f"  {n_dropped:,} tracts with owner_occupied == 0 dropped "
          f"({len(subo):,} remain).")
    slo = sl_o.set_index("income_group")
    for g in INCOME_GROUPS:
        print(f"  {g:8s} flood slope {slo.loc[g, 'estimate']:+.3f} "
              f"(SE {slo.loc[g, 'se']:.3f}, p {slo.loc[g, 'p']:.2g})  |  NB2 "
              f"headline {sn.loc[g, 'estimate']:+.3f}")

    # --- R15: alternative tract-size controls (OLS, B/C vs A) ----------------
    rows = []
    for alt_spec in _EQ._COUNT_SPECS:
        f = fit_ols if alt_spec == spec else _EQ.fit_policy_count_ols(cs, alt_spec, sd)
        sl = _EQ.compute_group_specific_flood_effects(f).set_index("income_group")
        jt = _EQ.compute_interaction_test(f)
        rows.append({"spec": alt_spec, "model": "log_ols", "n": f["n"],
                     "r2": f["r2"],
                     **{f"slope_{g}": float(sl.loc[g, "estimate"])
                        for g in INCOME_GROUPS},
                     **{f"se_{g}": float(sl.loc[g, "se"]) for g in INCOME_GROUPS},
                     **{f"p_{g}": float(sl.loc[g, "p"]) for g in INCOME_GROUPS},
                     "joint_interaction_p": jt["p"]})
    r15 = pd.DataFrame(rows)
    out["r_policy_count_alternative_controls"] = r15
    print("\nR15  Alternative tract-size controls (log-linear OLS):")
    for _, r in r15.iterrows():
        print(f"  {r['spec']:16s} slopes {r['slope_low']:+.3f}/"
              f"{r['slope_medium']:+.3f}/{r['slope_high']:+.3f}  "
              f"joint p {r['joint_interaction_p']:.2g}  R2 {r['r2']:.3f}")
    return out


# ---------------------------------------------------------------------------
# $350,000 STATUTORY-CEILING ROBUSTNESS  (author-approved 2026-08-13)
# ---------------------------------------------------------------------------
# TWO STANDALONE BLOCKS, deliberately outside the R1-R9 metric battery.
#
# Both are [PRIMARY ROBUSTNESS] of a CURRENT primary SQ3 outcome — one of
# coverage per policy, one of H6b — and the R1-R9 battery is the legacy/pending
# Section-1.4 family. Putting them there would file current-primary robustness
# under a heading that says the opposite, which is exactly what the 2026-08-13
# reporting cleanup existed to stop. They also carry no R number: R19 and R20
# were used by the retired R17-R25 income-specific threshold sensitivities, and
# main() still globs r1[7-9]_threshold_* / r2[0-5]_threshold_* to delete their
# leftovers, so reusing those numbers would be actively confusing. Descriptive
# filenames instead, in the `r_<name>` form r_policy_count_log1p_ols already
# uses.
#
# WHAT THE $350,000 CEILING IS. The combined statutory maximum for a
# single-family NFIP policy (building + contents). A tract's average coverage
# per policy equals it exactly when every policy in its book is written at the
# maximum — a contractual fact about an observed book of business. THESE ARE NOT
# ERRORS, and excluding them is NOT a censoring correction: no Tobit, no
# censored or bounded model is fitted anywhere, here or in 12. Both blocks are
# TARGETED SAMPLE ROBUSTNESS and are labelled that way in their own output.

#: The exclusion rule, one definition for both blocks: exact equality with 12's
#: statutory-ceiling constant. Never ">=", never a band.
CAP_EXCLUSION_LABEL: str = (
    "TARGETED SAMPLE ROBUSTNESS TO THE $350,000 STATUTORY COVERAGE CEILING")


def _cap_excluded_frame(p2: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(full D1 Part-2 frame with the outcome and flag, cap-excluded subset).

    Built through 12's own build_coverage_per_policy_sample, so the outcome, the
    ceiling constant and the exact-equality rule are the primary stage's and not
    a second copy. Both blocks below start here, which is what makes "the same
    tracts are excluded from both" true by construction rather than by care.
    """
    full = _EQ.build_coverage_per_policy_sample(p2)
    return full, full[~full["at_cap"]].reset_index(drop=True)


def run_coverage_per_policy_cap_exclusion(du: pd.DataFrame) -> pd.DataFrame:
    """[PRIMARY ROBUSTNESS] Coverage per policy, refitted without the exact-cap
    tracts.

    Identical in every other respect to the primary in 11_SQ3_equity.py: same
    outcome and formula, same raw dollar scale, same linear poverty term, same
    D1 B1 controls, same State FE, same county clustering. Only the sample
    changes, and only by the exact-equality rule.

    The question is "does the poverty gradient persist among tracts whose
    average observed NFIP coverage per policy lies below the combined statutory
    maximum?" — not "what is the estimate after correcting for censoring".
    """
    _p1, p2, _val = _EQ.build_d1_samples(du)
    full, sub = _cap_excluded_frame(p2)

    rows = []
    for label, frame, spec in (("primary (cap tracts retained)", full, "primary"),
                               ("exclude coverage_per_policy == $350,000", sub,
                                "exclude_cap")):
        y = frame[_EQ.CPP_OUTCOME].to_numpy(float)
        county = frame["county"].to_numpy()
        X, names = _EQ._d1_design(frame, _EQ.D1_PRIMARY)
        tidy = _EQ.ols(y, X, names, cluster=county)
        i = names.index("poverty_pct")
        r = tidy.iloc[i]
        dof = int(tidy.attrs["df_t"])
        tcrit = float(stats.t.ppf(0.975, dof))
        b, se = float(r["coef"]), float(r["se"])
        n, k = X.shape
        r2 = float(tidy.attrs["r2"])
        rows.append({
            "block": "coverage_per_policy_cap_exclusion",
            "label": CAP_EXCLUSION_LABEL,
            "spec": spec, "spec_label": label,
            "outcome": _EQ.CPP_OUTCOME,
            "outcome_formula": _EQ.CPP_OUTCOME_FORMULA,
            "scale": "raw dollars (no transformation)",
            "poverty_form": "linear",
            "controls": " + ".join(_EQ.D1_PRIMARY[1:]) + " + State FE",
            "inference": "county-clustered",
            "n": n, "n_counties": int(pd.unique(county).size),
            "poverty_coef_dollars_per_pp": b, "se_cluster": se,
            "t_cluster": float(r["t"]), "p_cluster": float(r["p"]),
            "dof_cluster": dof,
            "ci_lo_per_pp": b - tcrit * se, "ci_hi_per_pp": b + tcrit * se,
            "dollars_per_10pp": 10.0 * b,
            "ci_lo_per_10pp": 10.0 * (b - tcrit * se),
            "ci_hi_per_10pp": 10.0 * (b + tcrit * se),
            "r2": r2, "adj_r2": 1.0 - (1.0 - r2) * (n - 1) / (n - k),
            "architecture_status": "current_primary_outcome_robustness",
            "architecture_note": (
                "robustness OF the coverage-per-policy primary in "
                "11_SQ3_equity.py; NOT part of the legacy R1-R9 Section-1.4 "
                "battery"),
            "confirmatory": False,
        })
    out = pd.DataFrame(rows)
    a, b_ = out.iloc[0], out.iloc[1]
    ba = float(a["poverty_coef_dollars_per_pp"])
    bb = float(b_["poverty_coef_dollars_per_pp"])
    out["n_excluded"] = int(full["at_cap"].sum())
    out["share_excluded"] = float(full["at_cap"].mean())
    out["abs_beta_difference"] = abs(bb - ba)
    out["pct_beta_difference"] = 100.0 * (bb - ba) / abs(ba)
    out["same_sign"] = bool(np.sign(ba) == np.sign(bb))
    out["ci_overlap"] = bool(not (a["ci_hi_per_pp"] < b_["ci_lo_per_pp"]
                                  or b_["ci_hi_per_pp"] < a["ci_lo_per_pp"]))
    out["both_significant_at_5pct"] = bool(a["p_cluster"] < 0.05
                                           and b_["p_cluster"] < 0.05)
    out["same_substantive_conclusion"] = bool(
        out["same_sign"].iloc[0] and out["both_significant_at_5pct"].iloc[0])
    out["question"] = ("does the poverty gradient persist among tracts whose "
                       "average observed NFIP coverage per policy lies below "
                       "the combined statutory maximum?")
    out["not_a_censoring_correction"] = True
    return out


def run_h6b_cap_exclusion(du: pd.DataFrame) -> pd.DataFrame:
    """[PRIMARY ROBUSTNESS] H6b targeted $350k sample robustness.

    The UNCHANGED D1 Part-2 model — log(total observed coverage) on poverty,
    log_owner_occ, flood_eal and State FE, county-clustered — refitted on the
    Part-2 sample minus the tracts whose coverage PER POLICY equals the
    statutory maximum. Outcome, transformation, covariates, estimator and
    inference are all H6b's; only the sample changes.

    THE CAVEAT TRAVELS WITH THE NUMBER. The exclusion is defined on coverage per
    POLICY while H6b explains the tract TOTAL, so the rule is not a function of
    H6b's outcome alone: it removes tracts whose whole book is written at the
    maximum, which are also, mechanically, tracts whose total scales exactly
    with policy count. This is a targeted SAMPLE robustness answering "does the
    H6b gradient persist among tracts not writing every policy at the cap?" —
    never a correction to the H6b primary estimate, which is unchanged.
    """
    _p1, p2, _val = _EQ.build_d1_samples(du)
    full, sub = _cap_excluded_frame(p2)

    rows = []
    for label, frame, spec in (("H6b primary (D1 Part 2, unchanged)", full,
                                "primary"),
                               ("exclude coverage_per_policy == $350,000", sub,
                                "exclude_cap")):
        y = frame["log_total_coverage"].to_numpy(float)
        county = frame["county"].to_numpy()
        X, names = _EQ._d1_design(frame, _EQ.D1_PRIMARY)
        tidy = _EQ.ols(y, X, names, cluster=county)
        i = names.index("poverty_pct")
        r = tidy.iloc[i]
        dof = int(tidy.attrs["df_t"])
        tcrit = float(stats.t.ppf(0.975, dof))
        b, se = float(r["coef"]), float(r["se"])
        lo, hi = b - tcrit * se, b + tcrit * se
        n, k = X.shape
        r2 = float(tidy.attrs["r2"])
        rows.append({
            "block": "h6b_cap_exclusion",
            "label": "H6b targeted $350k sample robustness",
            "spec": spec, "spec_label": label,
            "outcome": _EQ.D1_PART2_OUTCOME_LABEL,
            "scale": "log outcome scale only - no dollar retransformation",
            "poverty_form": "linear",
            "controls": " + ".join(_EQ.D1_PRIMARY[1:]) + " + State FE",
            "inference": "county-clustered",
            "n": n, "n_counties": int(pd.unique(county).size),
            "poverty_coef_per_pp": b, "se_cluster": se,
            "t_cluster": float(r["t"]), "p_cluster": float(r["p"]),
            "dof_cluster": dof, "ci_lo_log": lo, "ci_hi_log": hi,
            # EXACT semi-elasticity, the same convention 12 reports for H6b.
            "pct_per_1pp": _EQ._pct_from_log(b),
            "pct_per_10pp": _EQ._pct_from_log(10.0 * b),
            "pct_per_10pp_ci_lo": _EQ._pct_from_log(10.0 * lo),
            "pct_per_10pp_ci_hi": _EQ._pct_from_log(10.0 * hi),
            "r2": r2, "adj_r2": 1.0 - (1.0 - r2) * (n - 1) / (n - k),
            "architecture_status": "current_primary_robustness",
            "architecture_note": (
                "robustness OF H6b (Section D1 Part 2) in 11_SQ3_equity.py; "
                "NOT part of the legacy R1-R9 Section-1.4 battery"),
            "confirmatory": False,
        })
    out = pd.DataFrame(rows)
    a, b_ = out.iloc[0], out.iloc[1]
    ba, bb = float(a["poverty_coef_per_pp"]), float(b_["poverty_coef_per_pp"])
    out["n_excluded"] = int(full["at_cap"].sum())
    out["share_excluded"] = float(full["at_cap"].mean())
    out["exclusion_rule"] = "coverage_per_policy == 350000 (exact)"
    out["abs_beta_difference"] = abs(bb - ba)
    out["pct_beta_difference"] = 100.0 * (bb - ba) / abs(ba)
    out["same_sign"] = bool(np.sign(ba) == np.sign(bb))
    out["ci_overlap"] = bool(not (a["ci_hi_log"] < b_["ci_lo_log"]
                                  or b_["ci_hi_log"] < a["ci_lo_log"]))
    out["both_significant_at_5pct"] = bool(a["p_cluster"] < 0.05
                                           and b_["p_cluster"] < 0.05)
    out["same_substantive_conclusion"] = bool(
        out["same_sign"].iloc[0] and out["both_significant_at_5pct"].iloc[0])
    out["question"] = ("does the H6b poverty gradient persist among tracts "
                       "whose average observed NFIP coverage per policy is "
                       "below the combined statutory maximum?")
    out["caveat"] = (
        "the exclusion is defined using coverage per policy, while H6b explains "
        "tract-total coverage; therefore this is a targeted sample robustness, "
        "not a correction to the H6b primary model")
    out["h6b_primary_changed"] = False
    out["not_a_censoring_correction"] = True
    return out


# ---------------------------------------------------------------------------
# CONTENTS COVERAGE SHARE ROBUSTNESS  (author-approved 2026-08-13)
# ---------------------------------------------------------------------------
# [PRIMARY ROBUSTNESS] of the contents coverage share primary in
# 11_SQ3_equity.py. Standalone, deliberately outside the legacy R1-R9 metric
# battery and deliberately without an R number (R19/R20 belong to the retired
# R17-R25 threshold sensitivities).
#
# TWO CHECKS, PLUS ONE OPTIONAL STRONGER SENSITIVITY:
#   1. RAW-SHARE OLS       estimator-form robustness. Same sample, same
#                          controls, same clustering; the share regressed
#                          directly. NOT an equally preferred primary — it puts
#                          a small share of fitted values above 1, which is why
#                          the fractional logit is the approved model.
#   2. >= 5 POLICIES       TARGETED SMALL-DENOMINATOR SAMPLE ROBUSTNESS. The
#                          SAME fractional logit on tracts with at least five
#                          observed policies. This is a DIFFERENT POPULATION —
#                          larger NFIP books — not a cleaned version of the
#                          primary one, and it is neither a correction nor a
#                          preferred sample.
#   3. >= 10 POLICIES      RETIRED 2026-08-14. It was reported
#                          beneath the >= 5 check and never beside it as an
#                          equal. It retains only ~37% of tracts (though ~94% of
#                          policies), so it restates the question at a much
#                          larger book size.
#
# NO binomial likelihood, NO count rounding, NO policy weighting anywhere here:
# the counts are crosswalk-adjusted and fractional for about one tract in six.

CCS_ROBUSTNESS_LABEL: str = (
    "TARGETED SMALL-DENOMINATOR SAMPLE ROBUSTNESS — >=5 OBSERVED POLICIES")
#: The floor examined. ONE, not a ladder.
#:
#: A >= 10 view existed here between the 2026-08-13 CCS approval and the
#: 2026-08-14 freeze. It was retired for the same reason its
#: contents-composition twin was: it repeated what >= 5 says on a smaller share
#: of the book, so it added a number without adding a fact. The historical
#: evidence remains in the pre-approval diagnostics; it simply no longer
#: appears as part of the final analysis. NEITHER floor is imposed on the
#: primary.
CCS_FLOORS: tuple[int, ...] = (5,)


def run_contents_coverage_share_robustness(du: pd.DataFrame) -> pd.DataFrame:
    """[PRIMARY ROBUSTNESS] Contents coverage share: OLS form + policy floors.

    Every row is built from 12's own `build_ccs_sample` and, for the fractional
    logit rows, 12's own `compute_contents_coverage_share` — so the robustness
    cannot drift from the primary specification, and the >= 5 rows differ from
    the primary in the SAMPLE and in nothing else.
    """
    _p1, p2, _val = _EQ.build_d1_samples(du)
    full = _EQ.build_ccs_sample(p2)
    rows = []

    def _fl_row(frame, spec, spec_label, role, note):
        r = _EQ.compute_contents_coverage_share(
            p2, sub=frame, spec=spec, spec_label=spec_label)["table"].iloc[0]
        return {
            "block": "contents_coverage_share_robustness",
            "spec": spec, "spec_label": spec_label,
            "model": _EQ.CCS_MODEL_LABEL, "estimator_form": "fractional logit",
            "outcome": _EQ.CCS_OUTCOME, "outcome_label": _EQ.CCS_OUTCOME_LABEL,
            "scale": r["scale"], "poverty_form": "linear",
            "weighting": "equal tract (no policy weighting)",
            "controls": r["controls"], "inference": r["inference"],
            "n": int(r["n"]), "n_counties": int(r["n_counties"]),
            "n_states": int(r["n_states"]),
            "n_policies_represented": float(r["n_policies_represented"]),
            "share_at_zero": float(r["share_at_zero"]),
            "share_at_one": float(r["share_at_one"]),
            "poverty_logit_coef": float(r["poverty_logit_coef"]),
            "se_cluster": float(r["se_cluster"]),
            "p_cluster": float(r["p_cluster"]),
            "poverty_ape_pp_per_pp": float(r["poverty_ape_pp_per_pp"]),
            "poverty_ape_pp_per_10pp": float(r["poverty_ape_pp_per_10pp"]),
            "ape_ci_lo_pp_per_10pp": float(r["ape_ci_lo_pp_per_10pp"]),
            "ape_ci_hi_pp_per_10pp": float(r["ape_ci_hi_pp_per_10pp"]),
            "fitted_min": float(r["fitted_min"]), "fitted_max": float(r["fitted_max"]),
            "n_fitted_outside_unit": 0,
            "r2": np.nan, "adj_r2": np.nan,
            "architecture_status": role, "architecture_note": note,
            "binomial_likelihood_used": False, "counts_rounded": False,
            "policy_weighted": False, "confirmatory": False,
        }

    rows.append(_fl_row(
        full, "primary", "primary (all NFIP-positive tracts, no floor)",
        "current_primary", "the approved primary, reproduced here for comparison"))

    # --- 1. raw-share OLS, the estimator-form robustness ------------------
    y = full[_EQ.CCS_OUTCOME].to_numpy(float)
    county = full["county"].to_numpy()
    X, names = _EQ._d1_design(full, _EQ.D1_PRIMARY)
    tidy = _EQ.ols(y, X, names, cluster=county)
    i = names.index("poverty_pct")
    r = tidy.iloc[i]
    dof = int(tidy.attrs["df_t"])
    tcrit = float(stats.t.ppf(0.975, dof))
    b, se = float(r["coef"]), float(r["se"])
    fitted = X @ np.asarray(tidy.attrs["beta"], float)
    n, k = X.shape
    r2 = float(tidy.attrs["r2"])
    rows.append({
        "block": "contents_coverage_share_robustness",
        "spec": "ols", "spec_label": "raw-share OLS (estimator-form robustness)",
        "model": "OLS on the raw share in [0, 1]", "estimator_form": "OLS",
        "outcome": _EQ.CCS_OUTCOME, "outcome_label": _EQ.CCS_OUTCOME_LABEL,
        "scale": "raw fraction in [0, 1] (no transformation)",
        "poverty_form": "linear",
        "weighting": "equal tract (no policy weighting)",
        "controls": " + ".join(_EQ.D1_PRIMARY[1:]) + " + State FE",
        "inference": "county-clustered",
        "n": n, "n_counties": int(pd.unique(county).size),
        "n_states": int(full["state_fips"].nunique()),
        "n_policies_represented": float(full["n_policies_y1"].sum()),
        "share_at_zero": float(full["ccs_at_zero"].mean()),
        "share_at_one": float(full["ccs_at_one"].mean()),
        "poverty_logit_coef": np.nan,
        "se_cluster": se, "p_cluster": float(r["p"]),
        # reported on the SAME scale as the primary's APE, in share points
        "poverty_ape_pp_per_pp": 100.0 * b,
        "poverty_ape_pp_per_10pp": 100.0 * 10.0 * b,
        "ape_ci_lo_pp_per_10pp": 100.0 * 10.0 * (b - tcrit * se),
        "ape_ci_hi_pp_per_10pp": 100.0 * 10.0 * (b + tcrit * se),
        "fitted_min": float(fitted.min()), "fitted_max": float(fitted.max()),
        "n_fitted_outside_unit": int(((fitted < 0) | (fitted > 1)).sum()),
        "r2": r2, "adj_r2": 1.0 - (1.0 - r2) * (n - 1) / (n - k),
        "architecture_status": "current_primary_outcome_robustness",
        "architecture_note": (
            "estimator-form robustness to the fractional-logit primary. NOT an "
            "equally preferred model: it does not constrain fitted values to "
            "[0, 1]"),
        "binomial_likelihood_used": False, "counts_rounded": False,
        "policy_weighted": False, "confirmatory": False,
    })

    # --- 2/3. the two floors ----------------------------------------------
    for floor in CCS_FLOORS:
        sub_ = full[full["n_policies_y1"] >= floor].reset_index(drop=True)
        label = (CCS_ROBUSTNESS_LABEL if floor == 5 else CCS_SENSITIVITY_LABEL)
        note = (
            f"a DIFFERENT POPULATION — tracts with at least {floor} observed "
            f"policies, i.e. larger NFIP books. NOT cleaning, NOT a correction "
            f"and NOT a preferred sample. "
            + ("Named targeted robustness." if floor == 5 else
               "Stronger sensitivity, reported beneath the >=5 check and not "
               "as an equal to it."))
        rows.append(_fl_row(sub_, f"floor{floor}", label,
                            "current_primary_outcome_robustness" if floor == 5
                            else "secondary_sensitivity", note))

    out = pd.DataFrame(rows)
    prim = out[out["spec"] == "primary"].iloc[0]
    out["primary_n"] = int(prim["n"])
    out["primary_ape_pp_per_10pp"] = float(prim["poverty_ape_pp_per_10pp"])
    out["primary_policies"] = float(prim["n_policies_represented"])
    out["share_tracts_retained"] = out["n"] / float(prim["n"])
    out["share_policies_retained"] = (out["n_policies_represented"]
                                      / float(prim["n_policies_represented"]))
    out["ape_difference_pp_per_10pp"] = (out["poverty_ape_pp_per_10pp"]
                                         - float(prim["poverty_ape_pp_per_10pp"]))
    out["ape_pct_difference"] = 100.0 * (
        out["ape_difference_pp_per_10pp"] / abs(float(prim["poverty_ape_pp_per_10pp"])))
    out["same_sign_as_primary"] = (np.sign(out["poverty_ape_pp_per_10pp"])
                                   == np.sign(prim["poverty_ape_pp_per_10pp"]))
    out["significant_at_5pct"] = out["p_cluster"] < 0.05
    out["same_substantive_conclusion"] = (out["same_sign_as_primary"]
                                          & out["significant_at_5pct"])
    return out


def print_ccs_robustness_block(t: pd.DataFrame) -> None:
    print("\n" + "=" * 78)
    print(f"CONTENTS COVERAGE SHARE — PRIMARY ROBUSTNESS   {YEAR}")
    print("-" * 78)
    print("  Robustness OF the contents coverage share primary in")
    print("  11_SQ3_equity.py (fractional logit, D1 B1 controls, county-")
    print("  clustered, equal tract, no floor). NOT part of the legacy R1-R9")
    print("  battery, and NOT the historical R6 row — see the status map above.")
    print("  All effects are the poverty APE in percentage points of the share.")
    print(f"  {'spec':<14} {'n':>8} {'tracts':>8} {'policies':>9} "
          f"{'pp/+10pp':>10} {'95% CI':>20} {'p':>10}")
    for _, r in t.iterrows():
        ci = (f"[{r['ape_ci_lo_pp_per_10pp']:+.2f}, "
              f"{r['ape_ci_hi_pp_per_10pp']:+.2f}]")
        print(f"  {r['spec']:<14} {int(r['n']):>8,} "
              f"{100*r['share_tracts_retained']:>7.1f}% "
              f"{100*r['share_policies_retained']:>8.1f}% "
              f"{r['poverty_ape_pp_per_10pp']:>+10.3f} {ci:>20} "
              f"{r['p_cluster']:>10.2e}")
    o = t[t["spec"] == "ols"].iloc[0]
    print(f"  OLS fitted support [{o['fitted_min']:.4f}, {o['fitted_max']:.4f}]; "
          f"{int(o['n_fitted_outside_unit']):,} fitted values outside [0,1] — "
          f"which")
    print("  is why the fractional logit is the approved primary and OLS is the")
    print("  estimator-form robustness, not an equally preferred model.")
    for spec, lab in (("floor5", CCS_ROBUSTNESS_LABEL),):
        r = t[t["spec"] == spec].iloc[0]
        print(f"  {lab}")
        print(f"    keeps {100*r['share_tracts_retained']:.1f}% of tracts and "
              f"{100*r['share_policies_retained']:.1f}% of policies — a "
              f"DIFFERENT POPULATION")
        print(f"    (larger NFIP books), not a cleaned primary. APE "
              f"{r['poverty_ape_pp_per_10pp']:+.3f} pp/+10pp "
              f"({r['ape_pct_difference']:+.1f}% vs primary); same sign "
              f"{bool(r['same_sign_as_primary'])}; same substantive conclusion "
              f"{bool(r['same_substantive_conclusion'])}")
    print("  No binomial likelihood, no count rounding, no policy weighting.")


# ---------------------------------------------------------------------------
# BUILDING DEDUCTIBLE — ESTIMATOR-FORM ROBUSTNESS  [PRIMARY ROBUSTNESS]
# ---------------------------------------------------------------------------
# The NAMED robustness of the building-deductible primary in 11_SQ3_equity.py:
# the same association refitted on log(bd_per_policy).
#
# log(), NOT log1p(). The outcome's minimum is $1,000, so no offset is needed
# and log1p would quietly change the quantity for no reason.
#
# THE SAMPLE IS BUILT ONCE AND HANDED TO BOTH FITS, so "same sample, same
# poverty term, same controls, same State FE, same clustering, same equal-tract
# weighting — only the scale differs" is true by construction rather than by
# care. Both rows come out of 12's own compute_building_deductible, so this
# block cannot drift from the primary specification either.
#
# THE LOG FIT IS NOT AN EQUALLY PREFERRED MODEL. Raw dollars is the approved
# primary; this row exists to show whether the substantive reading survives a
# different functional form of the same association. NO segmented regression,
# threshold search, spline or quadratic term is fitted here.
BD_ROBUSTNESS_LABEL: str = (
    "ESTIMATOR-FORM ROBUSTNESS TO THE RAW-DOLLAR BUILDING-DEDUCTIBLE PRIMARY")


def run_building_deductible_log_robustness(du: pd.DataFrame) -> pd.DataFrame:
    """[PRIMARY ROBUSTNESS] Building deductible per policy: raw vs log dollars.

    Two rows — the primary as 12 fits it, and the log-dollar refit — plus the
    explicit comparison the author asked to be stated rather than left to the
    reader: does the SIGN agree, and does the SUBSTANTIVE CONCLUSION agree.
    """
    _p1, p2, _val = _EQ.build_d1_samples(du)
    sample = _EQ.build_bd_sample(p2)

    raw = _EQ.compute_building_deductible(
        p2, sub=sample, spec="primary",
        spec_label="primary (raw dollars, as fitted in 11_SQ3_equity.py)")
    log_ = _EQ.compute_building_deductible(
        p2, sub=sample, spec="log_dollars",
        spec_label="estimator-form robustness (log dollars)", log_scale=True)
    out = pd.concat([raw["table"], log_["table"]], ignore_index=True)

    r0, r1 = out.iloc[0], out.iloc[1]
    b_raw = float(r0["dollars_per_10pp"])
    b_log = float(r1["pct_per_10pp"])
    approx = float(r1["approx_dollars_per_10pp_at_sample_mean"])
    out["block"] = "building_deductible_scale_robustness"
    out["label"] = BD_ROBUSTNESS_LABEL
    out["same_sample"] = bool(int(r0["n"]) == int(r1["n"]))
    out["same_sign"] = bool(np.sign(b_raw) == np.sign(b_log))
    out["both_significant_at_5pct"] = bool(float(r0["p_cluster"]) < 0.05
                                           and float(r1["p_cluster"]) < 0.05)
    out["same_substantive_conclusion"] = bool(out["same_sign"].iloc[0]
                                              and out["both_significant_at_5pct"].iloc[0])
    # The two scales are compared IN DOLLARS at the sample mean. That is a
    # comparison aid, not a retransformation: no smearing or Duan factor is
    # applied and no dollar prediction is claimed for the log model.
    out["raw_dollars_per_10pp"] = b_raw
    out["log_implied_dollars_per_10pp_at_sample_mean"] = approx
    out["dollar_gap_between_scales"] = abs(approx - b_raw)
    out["pct_gap_between_scales"] = 100.0 * (approx - b_raw) / abs(b_raw)
    out["architecture_status"] = "current_primary_outcome_robustness"
    out["architecture_note"] = (
        "robustness OF the building-deductible primary in 11_SQ3_equity.py; NOT "
        "part of the legacy R1-R9 Section-1.4 battery, and NOT the superseded "
        "tract-total building-deductible row in it")
    out["log_is_equally_preferred"] = False
    out["question"] = ("does the poverty association survive a log-dollar "
                       "functional form of the same outcome, sample and "
                       "conditioning set?")
    out["confirmatory"] = False
    return out


def print_bd_robustness_block(t: pd.DataFrame) -> None:
    print("\n" + "=" * 78)
    print(f"BUILDING DEDUCTIBLE — ESTIMATOR-FORM ROBUSTNESS   "
          f"[PRIMARY ROBUSTNESS]   {YEAR}")
    print("-" * 78)
    r0, r1 = t.iloc[0], t.iloc[1]
    print("  Robustness OF the building-deductible primary in 11_SQ3_equity.py")
    print("  (raw-dollar OLS, ded_b_sum_y1 / n_ded_b_y1, D1 B1 controls,")
    print("  county-clustered, equal tract, no policy floor). NOT the legacy")
    print("  tract-total building-deductible row — see the status map above.")
    print(f"  outcome        {r0['outcome_formula']}")
    print(f"  same sample    n={int(r0['n']):,} both fits "
          f"({int(r0['n_counties']):,} county clusters); log() not log1p()")
    print()
    print(f"  {'':<22} {'RAW DOLLARS (primary)':>24} {'LOG DOLLARS':>22}")
    print(f"  {'poverty beta':<22} {r0['poverty_coef']:>24,.4f} "
          f"{r1['poverty_coef']:>22.6f}")
    print(f"  {'cluster SE':<22} {r0['se_cluster']:>24,.4f} "
          f"{r1['se_cluster']:>22.6f}")
    print(f"  {'p':<22} {r0['p_cluster']:>24.2e} {r1['p_cluster']:>22.2e}")
    print(f"  {'effect per +10 pp':<22} "
          f"{'$' + format(r0['dollars_per_10pp'], '+,.1f'):>24} "
          f"{format(r1['pct_per_10pp'], '+.3f') + '%':>22}")
    print(f"  {'95% CI (+10 pp)':<22} "
          f"{'[' + format(r0['ci_lo_per_10pp'], '+,.0f') + ', ' + format(r0['ci_hi_per_10pp'], '+,.0f') + ']':>24} "
          f"{'[' + format(r1['pct_per_10pp_ci_lo'], '+.2f') + ', ' + format(r1['pct_per_10pp_ci_hi'], '+.2f') + ']%':>22}")
    print(f"  {'R2':<22} {r0['r2']:>24.4f} {r1['r2']:>22.4f}")
    print(f"  {'fitted below $0':<22} "
          f"{int(r0['n_fitted_below_zero_dollars']):>24,} "
          f"{'impossible':>22}")
    print()
    print(f"  At the sample mean of ${r0['mean_outcome_dollars']:,.0f}, the log "
          f"estimate implies about")
    print(f"  ${t['log_implied_dollars_per_10pp_at_sample_mean'].iloc[0]:+,.0f} "
          f"per +10 pp poverty against the raw model's "
          f"${t['raw_dollars_per_10pp'].iloc[0]:+,.0f} — a gap of "
          f"{t['pct_gap_between_scales'].iloc[0]:+.1f}%.")
    print("  (A comparison aid only: no smearing or Duan retransformation is")
    print("  applied and the log model makes no dollar prediction.)")
    print(f"  SIGN AGREES: {bool(t['same_sign'].iloc[0])}.  SAME SUBSTANTIVE "
          f"CONCLUSION: "
          f"{bool(t['same_substantive_conclusion'].iloc[0])}.")
    print("  The log fit is the NAMED estimator-form robustness, not an equally")
    print("  preferred model: the approved primary is raw dollars, because the")
    print("  estimand is a contracted dollar amount and is directly comparable")
    print("  with the coverage-per-policy outcome on the same sample.")
    print("  No segmented regression, threshold search, spline or quadratic term")
    print("  is fitted for this outcome anywhere.")


# ---------------------------------------------------------------------------
# FINAL PROTECTION-MARGIN ROBUSTNESS  [PRIMARY ROBUSTNESS]
# (author approval 2026-08-14)
# ---------------------------------------------------------------------------
# Three standalone blocks, none of them part of the legacy R1-R9 battery:
#
#   * the COMBINED DEDUCTIBLE scale robustness (log dollars), the named
#     estimator-form check on the primary retained-risk metric;
#   * the CONTENTS COMPOSITION policy-floor sensitivities, which describe a
#     DIFFERENT POPULATION rather than a cleaned one; and
#   * the LEAVE-ONE-STATE-OUT sweep over the APPROVED contents-coverage-share
#     specification, which exists because the NFIP book is geographically
#     concentrated enough that one State could otherwise carry the result.
#
# Every fit goes through 12's own functions, so none of these can drift from the
# specification it is supposed to be checking, and none can overwrite a primary.
CD_ROBUSTNESS_LABEL: str = (
    "ESTIMATOR-FORM ROBUSTNESS TO THE RAW-DOLLAR COMBINED-DEDUCTIBLE PRIMARY")
CCP_FLOOR_LABEL: str = (
    "TARGETED SAMPLE SENSITIVITY — CONTENTS COMPOSITION AT A MINIMUM BOOK SIZE")
CCP_LOO_LABEL: str = (
    "LEAVE-ONE-STATE-OUT SWEEP OF THE APPROVED CONTENTS-COVERAGE-SHARE MODEL")
#: The floor examined. ONE targeted small-denominator sensitivity, not a
#: ladder of them.
#:
#: A >= 10 view was fitted during the pre-approval work and RETIRED from the
#: final architecture on 2026-08-14. It said the same thing >= 5 says while
#: keeping only 94% of policies against 98%, so it added a second number and no
#: second fact. The historical evidence stays in
#: scripts/sq4_contents_composition_diagnostic.py and its diagnostics tables;
#: what it must not do is appear in the final analysis as though it were part
#: of it.
CCP_FLOORS: tuple[int, ...] = (5,)
#: Retired on 2026-08-14. main() deletes any canonical copy left behind by an
#: earlier run, because an artefact that is no longer produced must not stay
#: where a reader looks for current robustness.
RETIRED_ROBUSTNESS_OUTPUTS: tuple[str, ...] = (
    "r_contents_composition_floor10",
    "r_contents_coverage_share_floor10",
)


def run_combined_deductible_log_robustness(du: pd.DataFrame) -> pd.DataFrame:
    """[PRIMARY ROBUSTNESS] Combined deductible: raw vs log dollars.

    log(), NOT log1p() — the outcome's minimum is a real contract amount well
    above zero. The SAMPLE IS BUILT ONCE and handed to both fits, so "same
    sample, same poverty term, same controls, same State FE, same clustering,
    same equal-tract weighting — only the scale differs" is true by construction
    rather than by care.

    The log fit is the NAMED estimator-form robustness and is NOT an equally
    preferred model. NO segmented regression, threshold search, spline or
    quadratic term is fitted for this outcome anywhere.
    """
    _p1, p2, _val = _EQ.build_d1_samples(du)
    sample = _EQ.build_cd_sample(p2)
    raw = _EQ.compute_combined_deductible(
        p2, sub=sample, spec="primary",
        spec_label="primary (raw dollars, strict valid-code, as fitted in 12)")
    log_ = _EQ.compute_combined_deductible(
        p2, sub=sample, spec="log_dollars",
        spec_label="estimator-form robustness (log dollars)", log_scale=True)
    out = pd.concat([raw["table"], log_["table"]], ignore_index=True)
    r0, r1 = out.iloc[0], out.iloc[1]
    b_raw = float(r0["dollars_per_10pp"])
    b_log = float(r1["pct_per_10pp"])
    approx = float(r1["approx_dollars_per_10pp_at_sample_mean"])
    out["block"] = "combined_deductible_scale_robustness"
    out["label"] = CD_ROBUSTNESS_LABEL
    out["same_sample"] = bool(int(r0["n"]) == int(r1["n"]))
    out["same_sign"] = bool(np.sign(b_raw) == np.sign(b_log))
    out["both_significant_at_5pct"] = bool(float(r0["p_cluster"]) < 0.05
                                           and float(r1["p_cluster"]) < 0.05)
    out["same_substantive_conclusion"] = bool(
        out["same_sign"].iloc[0] and out["both_significant_at_5pct"].iloc[0])
    # Compared IN DOLLARS at the sample mean as a reading aid only: no smearing
    # or Duan retransformation is applied and the log model claims no dollar
    # prediction.
    out["raw_dollars_per_10pp"] = b_raw
    out["log_implied_dollars_per_10pp_at_sample_mean"] = approx
    out["pct_gap_between_scales"] = 100.0 * (approx - b_raw) / abs(b_raw)
    out["log_is_equally_preferred"] = False
    out["architecture_status"] = "current_primary_outcome_robustness"
    out["architecture_note"] = (
        "robustness OF the combined-deductible primary in 11_SQ3_equity.py — "
        "the STRICT valid-code SQ3 equity estimand, NOT SQ2's ded_k_sum "
        "convention, and NOT part of the legacy R1-R9 battery")
    out["confirmatory"] = False
    return out


def run_contents_composition_floors(du: pd.DataFrame) -> pd.DataFrame:
    """[PRIMARY ROBUSTNESS] Contents composition at minimum book sizes.

    A TARGETED SAMPLE SENSITIVITY. It describes a DIFFERENT POPULATION — tracts
    holding larger NFIP books — and is neither a cleaned sample, a corrected
    sample nor a preferred population. It exists because the composition
    BOUNDARY states (every policy with contents, or none) are dominated by
    one- and two-policy tracts, while the policy-weighted composition gradient
    is not; separating those two facts is the whole point.

    Built from 12's own composition helper, so the columns and the weighting
    conventions are the primary block's.
    """
    _p1, p2, _val = _EQ.build_d1_samples(du)
    full = _EQ.build_ccs_sample(p2).merge(
        _EQ.sq4_contract_term_aggregate(), on="fips", how="left",
        validate="1:1")
    rows = []
    for floor in (0,) + CCP_FLOORS:
        sub = full[full["n_policies_y1"] >= floor] if floor else full
        g = sub.assign(poverty_decile=_EQ._bd_deciles(sub["poverty_pct"]))
        c = _EQ._ccp_rows(g, "poverty_decile", "poverty_decile")
        c.insert(0, "floor", floor)
        c.insert(1, "spec", "primary_full_sample" if not floor
                 else f"floor{floor}")
        c["share_tracts_retained"] = float(len(sub) / len(full))
        c["share_policies_retained"] = float(
            sub["n_policies_y1"].sum() / full["n_policies_y1"].sum())
        pw = c["policy_weighted_building_only_share"].to_numpy(float)
        c["building_only_gap_d1_to_d10"] = float(pw[-1] - pw[0])
        rows.append(c)
    out = pd.concat(rows, ignore_index=True)
    out["label"] = CCP_FLOOR_LABEL
    out["is_a_cleaning_step"] = False
    out["is_a_corrected_sample"] = False
    out["is_the_preferred_population"] = False
    out["replaces_approved_primary"] = False
    out["note"] = (
        "a minimum-book-size view describes a DIFFERENT POPULATION, not a "
        "cleaned version of the primary one")
    out["is_the_only_small_denominator_sensitivity"] = True
    out["architecture_status"] = "current_primary_outcome_robustness"
    out["confirmatory"] = False
    return out


def run_contents_composition_leave_one_state_out(du: pd.DataFrame) -> pd.DataFrame:
    """[PRIMARY ROBUSTNESS] The APPROVED CCS poverty APE, one State at a time.

    Every fit is 12's own `compute_contents_coverage_share` on a subsample, so
    this is the approved specification and cannot be a different model. It can
    never overwrite the primary: the full-sample row travels with it, labelled,
    and the summary columns say so.

    Stored rather than printed in full — 51 estimates belong in a table, and the
    main text needs one sentence about the range, not the list.
    """
    _p1, p2, _val = _EQ.build_d1_samples(du)
    d = _EQ.build_ccs_sample(p2)
    full = _EQ.compute_contents_coverage_share(
        None, sub=d.reset_index(drop=True), spec="full_sample",
        spec_label="approved CCS primary, full sample")
    base = float(full["table"].iloc[0]["poverty_ape_pp_per_10pp"])
    tot = float(d["n_policies_y1"].sum())
    shares = d.groupby("state_fips")["n_policies_y1"].sum() / tot
    rows = [{"omitted_state": "(none)", "spec": "full_sample_reference",
             "n": int(full["table"].iloc[0]["n"]),
             "state_policy_share": np.nan,
             "poverty_ape_pp_per_10pp": base, "pct_change_vs_full": 0.0,
             "sign_reversed": False,
             "p_cluster": float(full["table"].iloc[0]["p_cluster"])}]
    for st in sorted(shares.index):
        sub = d[d["state_fips"] != st].reset_index(drop=True)
        if sub["state_fips"].nunique() < 2:
            continue
        t = _EQ.compute_contents_coverage_share(
            None, sub=sub, spec=f"omit_{st}",
            spec_label=f"approved CCS specification, State {st} omitted"
        )["table"].iloc[0]
        ape = float(t["poverty_ape_pp_per_10pp"])
        rows.append({
            "omitted_state": st, "spec": f"omit_{st}", "n": int(t["n"]),
            "state_policy_share": float(shares[st]),
            "poverty_ape_pp_per_10pp": ape,
            "pct_change_vs_full": 100.0 * (ape - base) / abs(base),
            "sign_reversed": bool(np.sign(ape) != np.sign(base)),
            "p_cluster": float(t["p_cluster"])})
    out = pd.DataFrame(rows)
    loo = out[out["omitted_state"] != "(none)"]
    out["label"] = CCP_LOO_LABEL
    out["full_sample_ape"] = base
    out["loo_min_ape"] = float(loo["poverty_ape_pp_per_10pp"].min())
    out["loo_max_ape"] = float(loo["poverty_ape_pp_per_10pp"].max())
    out["loo_median_ape"] = float(loo["poverty_ape_pp_per_10pp"].median())
    out["n_states_omitted"] = int(len(loo))
    out["n_sign_reversals"] = int(loo["sign_reversed"].sum())
    out["all_significant_at_5pct"] = bool((loo["p_cluster"] < 0.05).all())
    out["can_overwrite_primary"] = False
    out["replaces_approved_ccs"] = False
    out["architecture_status"] = "current_primary_outcome_robustness"
    out["confirmatory"] = False
    return out


def print_protection_margin_robustness(cd_rob: pd.DataFrame,
                                       floors: pd.DataFrame,
                                       loo: pd.DataFrame) -> None:
    print("\n" + "=" * 78)
    print(f"FINAL PROTECTION-MARGIN ROBUSTNESS   [PRIMARY ROBUSTNESS]   {YEAR}")
    print("-" * 78)
    r0, r1 = cd_rob.iloc[0], cd_rob.iloc[1]
    print("  A. COMBINED DEDUCTIBLE — estimator form (raw vs log dollars)")
    print(f"     strict valid-code SQ3 equity estimand, NOT SQ2's convention")
    print(f"     same sample n={int(r0['n']):,} both fits; log() not log1p()")
    print(f"     {'':<18} {'RAW (primary)':>18} {'LOG':>18}")
    print(f"     {'poverty beta':<18} {r0['poverty_coef']:>18,.4f} "
          f"{r1['poverty_coef']:>18.6f}")
    print(f"     {'cluster SE':<18} {r0['se_cluster']:>18,.4f} "
          f"{r1['se_cluster']:>18.6f}")
    print(f"     {'p':<18} {r0['p_cluster']:>18.2e} {r1['p_cluster']:>18.2e}")
    print(f"     {'per +10 pp':<18} "
          f"{'$' + format(r0['dollars_per_10pp'], '+,.1f'):>18} "
          f"{format(r1['pct_per_10pp'], '+.3f') + '%':>18}")
    print(f"     {'R2':<18} {r0['r2']:>18.4f} {r1['r2']:>18.4f}")
    print(f"     sign agrees {bool(cd_rob['same_sign'].iloc[0])}; same "
          f"substantive conclusion "
          f"{bool(cd_rob['same_substantive_conclusion'].iloc[0])}; log is NOT "
          f"equally preferred")

    print("\n  B. CONTENTS COMPOSITION — minimum book size (DIFFERENT population)")
    print(f"     {'spec':<20} {'tracts kept':>12} {'policies kept':>14} "
          f"{'bldg-only d1':>13} {'d10':>8} {'gap':>8}")
    for spec in ("primary_full_sample", "floor5"):
        f = floors[floors["spec"] == spec]
        if not len(f):
            continue
        a, b = f.iloc[0], f.iloc[-1]
        print(f"     {spec:<20} "
              f"{100*float(a['share_tracts_retained']):>11.1f}% "
              f"{100*float(a['share_policies_retained']):>13.1f}% "
              f"{100*a['policy_weighted_building_only_share']:>12.2f}% "
              f"{100*b['policy_weighted_building_only_share']:>7.2f}% "
              f"{100*float(a['building_only_gap_d1_to_d10']):>+7.2f}")
    print("     Boundary states are small-book sensitive; the policy-weighted")
    print("     composition gradient is not. NOT cleaning, NOT a corrected "
          "sample.")

    print("\n  C. APPROVED CCS MODEL — leave-one-State-out")
    print(f"     full sample APE {float(loo['full_sample_ape'].iloc[0]):+.4f} pp "
          f"per +10 pp poverty")
    print(f"     across {int(loo['n_states_omitted'].iloc[0])} omissions: range "
          f"[{float(loo['loo_min_ape'].iloc[0]):+.4f}, "
          f"{float(loo['loo_max_ape'].iloc[0]):+.4f}], median "
          f"{float(loo['loo_median_ape'].iloc[0]):+.4f}")
    print(f"     sign reversals {int(loo['n_sign_reversals'].iloc[0])}; all "
          f"significant at 5%: "
          f"{bool(loo['all_significant_at_5pct'].iloc[0])}")
    big = loo[loo["omitted_state"] != "(none)"].reindex(
        loo[loo["omitted_state"] != "(none)"]["pct_change_vs_full"]
        .abs().sort_values(ascending=False).index).head(3)
    for _, r in big.iterrows():
        print(f"       omit {r['omitted_state']} ("
              f"{100*r['state_policy_share']:.1f}% of policies): "
              f"{r['poverty_ape_pp_per_10pp']:+.4f} "
              f"({r['pct_change_vs_full']:+.2f}%)")
    print("     The full 51-estimate table is the CSV; this is the summary.")


def print_cap_exclusion_blocks(cpp_cap: pd.DataFrame,
                               h6b_cap: pd.DataFrame) -> None:
    """One console block for both, printed as CURRENT PRIMARY robustness."""
    print("\n" + "=" * 78)
    print(f"{CAP_EXCLUSION_LABEL}   [PRIMARY ROBUSTNESS]   {YEAR}")
    print("-" * 78)
    print("  $350,000 is the combined statutory maximum for a single-family NFIP")
    print("  policy. Tracts sitting exactly there write every policy at the")
    print("  maximum — a contractual fact, NOT an error and NOT censoring. They")
    print("  are RETAINED in both primaries; these two blocks refit without them.")
    print("  No Tobit, censored or bounded model is fitted.")

    c0, c1 = cpp_cap.iloc[0], cpp_cap.iloc[1]
    print("\n  A. COVERAGE PER POLICY (raw dollars) — the additional "
          "associational")
    print("     equity outcome; not a numbered H6 hypothesis.")
    print(f"     {'':<18} {'PRIMARY':>18} {'EXCLUDE $350K':>18}")
    for lbl, key, fmt in (("n", "n", "{:,.0f}"),
                          ("counties", "n_counties", "{:,.0f}"),
                          ("$ per +1 pp", "poverty_coef_dollars_per_pp", "{:+,.2f}"),
                          ("cluster SE", "se_cluster", "{:,.2f}"),
                          ("p", "p_cluster", "{:.2e}"),
                          ("$ per +10 pp", "dollars_per_10pp", "{:+,.0f}"),
                          ("R2", "r2", "{:.4f}"),
                          ("adj R2", "adj_r2", "{:.4f}")):
        print(f"     {lbl:<18} {fmt.format(c0[key]):>18} {fmt.format(c1[key]):>18}")
    print(f"     95% CI (+1 pp)     [{c0['ci_lo_per_pp']:+,.2f}, "
          f"{c0['ci_hi_per_pp']:+,.2f}]   [{c1['ci_lo_per_pp']:+,.2f}, "
          f"{c1['ci_hi_per_pp']:+,.2f}]")
    print(f"     excluded {int(c0['n_excluded']):,} tracts "
          f"({100*c0['share_excluded']:.2f}%);  beta moves "
          f"{c0['abs_beta_difference']:,.2f} ({c0['pct_beta_difference']:+.2f}%);"
          f"  same sign {bool(c0['same_sign'])};  CI overlap "
          f"{bool(c0['ci_overlap'])}")
    print(f"     same substantive conclusion: "
          f"{bool(c0['same_substantive_conclusion'])}")

    h0, h1 = h6b_cap.iloc[0], h6b_cap.iloc[1]
    print("\n  B. H6b — log total observed coverage (D1 Part 2), UNCHANGED model")
    print(f"     {'':<18} {'PRIMARY':>18} {'EXCLUDE $350K':>18}")
    for lbl, key, fmt in (("n", "n", "{:,.0f}"),
                          ("counties", "n_counties", "{:,.0f}"),
                          ("beta (log)", "poverty_coef_per_pp", "{:+.6f}"),
                          ("cluster SE", "se_cluster", "{:.6f}"),
                          ("p", "p_cluster", "{:.2e}"),
                          ("% per +10 pp", "pct_per_10pp", "{:+.2f}"),
                          ("R2", "r2", "{:.4f}"),
                          ("adj R2", "adj_r2", "{:.4f}")):
        print(f"     {lbl:<18} {fmt.format(h0[key]):>18} {fmt.format(h1[key]):>18}")
    print(f"     excluded {int(h0['n_excluded']):,} tracts "
          f"({100*h0['share_excluded']:.2f}%);  beta moves "
          f"{h0['pct_beta_difference']:+.2f}%;  same sign "
          f"{bool(h0['same_sign'])};  CI overlap {bool(h0['ci_overlap'])}")
    print(f"     same substantive conclusion: "
          f"{bool(h0['same_substantive_conclusion'])}")
    print("     CAVEAT: the exclusion is defined using coverage per policy while")
    print("     H6b explains tract-total coverage, so this is a targeted SAMPLE")
    print("     robustness, not a correction to the H6b primary model. The H6b")
    print("     primary is unchanged.")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def run_new_primary_se_comparison(du: pd.DataFrame) -> pd.DataFrame:
    """R16 — HC1 vs county-cluster SE for the M-4 primary (H8b).

    The SAME question R1 asks of the Section 1.4 outcomes, extended to the model
    family added in Phase 4, and nothing more: no new specification, no new
    estimand, NO NEW INFERENCE FAMILY. Every row is a comparison of two standard
    errors around a coefficient the primary stage already reports.

    THE FOUR H6 ROWS WERE REMOVED ON 2026-08-13, not relabelled. This table is
    called new_primary_se_comparison; the premium/income/FIAR gradient is no
    longer a primary SQ3 analysis, so a row for it here would misstate its
    status. The analysis now lives in 11c_SQ3_appendix_fiar_decomposition.py and
    reports the county-clustered SE the project uses throughout.

    H7a is deliberately ABSENT. It is SQ3's only confirmatory test, its interval
    is a one-sided cluster bootstrap rather than a sandwich SE, and a robustness
    row quoting its quantities would both mean nothing here and route the
    confirmatory numbers into a second console. Nothing in this battery touches
    H7a, so no masking is required on this path.
    """
    rows: list[dict] = []

    # --- H8b: the interaction term of each outcome gradient ---
    ind = _EQ._h8_tract_indicators()
    base = du[["fips", "free_clear_share", "owner_share", "poverty_pct"]].copy()
    h8 = ind.merge(base, on="fips", how="inner").merge(
        _EQ._h6_risk_controls(), on="fips", how="left")
    h8["fc_x_sfha"] = h8["free_clear_share"] * h8["sfha_share"]
    reg_cols = ["free_clear_share", "sfha_share", "fc_x_sfha"] + _EQ.H8B_CONTROLS
    for outcome, label in _EQ.H8B_OUTCOMES:
        s2 = h8.dropna(subset=[outcome] + reg_cols)
        s2 = s2[np.isfinite(s2[outcome])].reset_index(drop=True)
        if not len(s2):
            continue
        sd = pd.get_dummies(s2["fips"].str[:2], prefix="state", drop_first=True)
        X, names = _design(s2, reg_cols, sd)
        i = names.index("fc_x_sfha")
        county = s2["fips"].str[:5].to_numpy()
        y = s2[outcome].to_numpy(float)
        h1 = _EQ.ols(y, X, names)
        cl = _EQ.ols(y, X, names, cluster=county)
        rows.append({
            "family": "H8b (M-4)", "model": "free_clear_share x sfha_share",
            "outcome": outcome, "label": label, "role": "interaction term",
            "coef": float(h1.iloc[i]["coef"]),
            "se_hc1": float(h1.iloc[i]["se"]),
            "se_cluster_county": float(cl.iloc[i]["se"]),
            "n": int(h1.attrs["n"]), "n_counties": int(pd.unique(county).size),
        })

    out = pd.DataFrame(rows)
    if len(out):
        out["se_ratio_cluster_over_hc1"] = (out["se_cluster_county"]
                                            / out["se_hc1"])
    return out


# ---------------------------------------------------------------------------
# R18 — Section D1 robustness
# ---------------------------------------------------------------------------
# The D1 PRIMARIES (Part-1 logit, Part-2 log-OLS) live in 11_SQ3_equity.py.
# R18 may not become primary. There is no R19 here — see the header.

def run_d1_part1_lpm(du: pd.DataFrame) -> pd.DataFrame:
    """R18: the D1 Part-1 covariates fitted as a linear probability model.

    Estimator-form robustness only — the primary Part-1 estimator is the logit.
    R5's LPM is a different check (different control set), so this one is
    reported separately rather than folded into it."""
    p1, _p2, _val = _EQ.build_d1_samples(du)
    y = p1["any_nfip"].to_numpy(float)
    county = p1["county"].to_numpy()
    logit = _EQ.compute_d1_part1(p1)["table"]
    rows = []
    for spec, cols in _EQ.D1_SPECS.items():
        X, names = _EQ._d1_design(p1, cols)
        tidy = _EQ.ols(y, X, names, cluster=county)
        i = names.index("poverty_pct")
        r = tidy.iloc[i]
        fitted = X @ np.asarray(tidy.attrs["beta"], float)
        lg = logit[logit["spec"] == spec].iloc[0]
        tcrit = float(stats.t.ppf(0.975, tidy.attrs["df_t"]))
        rows.append({
            "spec": spec, "estimator": "LPM (OLS on 0/1)", "role": "ROBUSTNESS ONLY",
            "n": int(tidy.attrs["n"]), "n_counties": int(pd.unique(county).size),
            "poverty_coef_per_pp": float(r["coef"]), "se_cluster": float(r["se"]),
            # STORED on the probability (0-1) scale, as D1 Part 1 stores its APE;
            # REPORTED in percentage points via the *_pp columns.
            "poverty_effect_per_10pp": 10.0 * float(r["coef"]),
            "ci_10pp_lo": 10.0 * (float(r["coef"]) - tcrit * float(r["se"])),
            "ci_10pp_hi": 10.0 * (float(r["coef"]) + tcrit * float(r["se"])),
            "unit_stored": "probability (0-1) per +1 pp of poverty",
            "poverty_effect_pp_per_10pp": 1000.0 * float(r["coef"]),
            "ci_10pp_lo_pp": 1000.0 * (float(r["coef"]) - tcrit * float(r["se"])),
            "ci_10pp_hi_pp": 1000.0 * (float(r["coef"]) + tcrit * float(r["se"])),
            "unit_reported": "percentage points of NFIP-presence probability "
                             "per +1 pp of poverty",
            "logit_ape_per_pp": float(lg["poverty_ape_per_pp"]),
            "logit_ape_per_10pp": float(lg["poverty_ape_per_10pp"]),
            "lpm_minus_logit_ape_10pp": 10.0 * float(r["coef"]) - float(lg["poverty_ape_per_10pp"]),
            "logit_ape_pp_per_10pp": float(lg["poverty_ape_pp_per_10pp"]),
            "lpm_minus_logit_ape_10pp_pp": (1000.0 * float(r["coef"])
                                            - float(lg["poverty_ape_pp_per_10pp"])),
            "n_fitted_outside_unit_interval": int(((fitted < 0) | (fitted > 1)).sum()),
            "share_fitted_outside_unit_interval": float(((fitted < 0) | (fitted > 1)).mean()),
            "fitted_min": float(fitted.min()), "fitted_max": float(fitted.max()),
            "r2": float(tidy.attrs["r2"]),
        })
    out = pd.DataFrame(rows)
    out["note"] = ("estimator-form robustness for D1 Part 1; the LPM is NOT "
                   "promoted to primary")
    return out


def main(allow_dirty: bool = False, force: bool = False,
         run_mode: str = "final") -> None:
    _started = time.time()

    # Rebind every write-side global before any file is opened. NOTE these were
    # bound from 12's module globals at IMPORT time, so rebinding 12's copies in
    # its own main() would not reach them — this module resolves its own.
    global ROB_DIR, TAB_DIR, LOG_DIR, PROC_DIR
    _paths = resolve_run_paths(run_mode)
    ROB_DIR, TAB_DIR = _paths["rob_dir"], _paths["tab_dir"]
    LOG_DIR, PROC_DIR = _paths["log_dir"], _paths["proc_out_dir"]
    # Create EVERY write target. In final mode these all exist already, which is
    # why their absence never surfaced until a smoke run pointed them at a fresh
    # tree: this stage writes its diagnostics parquets straight into PROC_DIR and
    # its compat copies into TAB_DIR, neither of which any other line creates.
    for _d in (ROB_DIR, TAB_DIR, LOG_DIR, PROC_DIR):
        os.makedirs(_d, exist_ok=True)
    if run_mode == "smoke":
        print(f"  *** SMOKE RUN: every write under {SMOKE_SUBDIR}/, "
              f"NOT VALID FOR INFERENCE. ***")

    # Artefacts that correspond to no commit cannot support a reproducibility
    # claim; an input superseded by something it was derived from produces
    # numbers about a sample that no longer exists. Both checked before any work.
    # Two kinds of input. The battery rebuilds 12's samples through that module,
    # so 12's own declared inputs apply unchanged; and it READS two of 12's
    # primary tables to check its numbers against them, so those are inputs too —
    # each derived from what 12 consumed, which is what lets the staleness guard
    # catch a robustness run against a primary table 12 has not refreshed.
    _git = core_io.require_clean_working_tree(BASE_DIR, allow_dirty,
                                              "11b_SQ3_robustness.py")
    _upstream = _EQ.stage_inputs(BASE_DIR)
    _derived_from = tuple(i.path for i in _upstream)
    _primary_dir = PRIM_READ_DIR
    _inputs = _upstream + [
        core_io.StageInput(
            path=os.path.join(_primary_dir, f"{stem}_{YEAR}.csv"),
            produced_by="11_SQ3_equity.py",
            depends_on=_derived_from,
            optional=True)          # each read site already degrades gracefully
        for stem in ("01_policy_count_income_effects", "01_primary_poverty_models")
    ]
    _declared = core_io.validate_inputs(_inputs, BASE_DIR)
    _stale = core_io.assert_inputs_not_stale(_inputs, BASE_DIR, force,
                                             "11b_SQ3_robustness.py")

    log_path = _setup_logging()
    os.makedirs(ROB_DIR, exist_ok=True)

    print("=" * 78)
    print(f"SQ3 ROBUSTNESS & DIAGNOSTICS ({YEAR}) - companion to 11_SQ3_equity.py")
    print("=" * 78)

    # Same samples as the primary run (universe + its observed-policy subset).
    du = load_sample(include_zeros=True)
    df = du[du["any_nfip_policy"] == 1].reset_index(drop=True)
    state_dummies = pd.get_dummies(df["state_fips"], prefix="state", drop_first=True)
    log.info("Universe: %d tracts; conditional sample: %d tracts.", len(du), len(df))

    # R8 — assumption & relevance tests (incl. the HC1-vs-cluster comparison, R1).
    # [LEGACY / PENDING] — over the historical Section-1.4 metric family; not
    # robustness of D1 (that is R18) or of Section 1.3 (R12/R13/R15).
    tests, vif = run_assumption_tests(df, state_dummies)

    # R16 — the same SE comparison for the Phase-4 primary H8b. No new inference
    # family; H7a is not touched here (see the function docstring). The H6 rows
    # were retired on 2026-08-13 with the appendix move.
    new_se = run_new_primary_se_comparison(du)
    if len(new_se):
        print()
        print("R16 STANDARD-ERROR COMPARISON, Phase-4 primary H8b "
              "(HC1 vs county-cluster):")
        for _, r in new_se.iterrows():
            print(f"  {r['family']:<10} {r['outcome']:<22} "
                  f"se HC1 {r['se_hc1']:.5f} vs cluster "
                  f"{r['se_cluster_county']:.5f}   "
                  f"(ratio {r['se_ratio_cluster_over_hc1']:.2f})")
    # The r01 CSV is this column subset of R8's frame. architecture_status /
    # architecture_note travel with it, so the saved table says the same thing
    # the console does; every numeric column is the same column, unchanged.
    se_cmp = tests[["metric", "label", "poverty_coef",
                    "se_hc1", "t_hc1", "p_hc1",
                    "se_cluster_county", "t_cluster", "p_cluster",
                    "architecture_status", "architecture_note"]].copy()
    print("\nR1  LEGACY / PENDING SE COMPARISON")
    print("  HC1 vs county-cluster for the historical Section-1.4 metric family.")
    print("  These rows are NOT D1 primary robustness. County clustering remains the")
    print("  project convention wherever a CURRENT primary table reports an SE; that")
    print("  is not what is being demonstrated here.")
    for _, r in se_cmp.iterrows():
        print(f"  {r['metric']:16s} {_ARCH_TAG[r['architecture_status']]:<13s} "
              f"coef {r['poverty_coef']:+.4f}   "
              f"se HC1 {r['se_hc1']:.4f} vs cluster {r['se_cluster_county']:.4f}   "
              f"(ratio {r['se_cluster_county'] / r['se_hc1']:.2f})")

    # COMPATIBILITY CONTINUITY CHECK (not a primacy claim).
    #
    # The historical-baseline coefficients and cluster SEs recomputed here must
    # match 01_primary_poverty_models_2024.csv to numerical precision. That file
    # keeps its name for continuity — 12 writes it, 12b declares it as an input,
    # 13_figures reads its compat copy — but since D1 its `status` column is what
    # states primacy, and today none of its rows is a current primary result:
    # total coverage is superseded by D1 Part 2, the tract-total deductibles are
    # not contract-term estimands, and the contents share is pending review.
    #
    # So this check verifies NUMERICAL CONTINUITY between the two modules and
    # nothing else. It does not confer primary status on any metric, and the
    # console below says so. The upstream CSV is NOT renamed in this task.
    prim_path = os.path.join(PRIM_READ_DIR,
                             f"01_primary_poverty_models_{YEAR}.csv")
    if os.path.exists(prim_path):
        # The primary CSV carries the FIVE primary outcomes since the count-model
        # refactor; the R8 recomputation additionally covers the legacy n_policies
        # model (R11), so the check runs over the shared metrics only.
        prim = pd.read_csv(prim_path).set_index("metric")
        chk = tests.set_index("metric")
        shared = [m for m in prim.index if m in chk.index]
        d_coef = float((prim.loc[shared, "poverty_coef_per_pp"]
                        - chk.loc[shared, "poverty_coef"]).abs().max())
        d_se = float((prim.loc[shared, "se_cluster"]
                      - chk.loc[shared, "se_cluster_county"]).abs().max())
        assert d_coef < 1e-8 and d_se < 1e-8, (
            f"Robustness recomputation diverges from the retained Section-1.4 CSV "
            f"(max coef diff {d_coef:.2e}, max cluster-SE diff {d_se:.2e}) — "
            "did the sample or specification change in only one of the two scripts?")
        print(f"\n  Compatibility consistency check vs the retained Section-1.4 CSV "
              f"({len(shared)} shared metrics): OK")
        print(f"  (max coef diff {d_coef:.1e}, max cluster-SE diff {d_se:.1e}). This "
              f"verifies numerical")
        print("  continuity between 12 and 12b only; it does NOT confer primary "
              "status on")
        print("  these metrics — see the R8 status map above.")
        log.info("Section-1.4 compatibility continuity check passed.")
    else:
        log.warning("Retained Section-1.4 CSV %s not found — compatibility "
                    "continuity check skipped; run 11_SQ3_equity.py first.",
                    prim_path)

    # R2-R6 — specification battery
    robustness = run_robustness(df, state_dummies, du)

    # R7 — extreme-case screen sensitivity
    thresholds = run_extreme_threshold_sensitivity()

    # R9 — per-tract diagnostics (figure inputs) + influence summary
    diagnostics = collect_diagnostics(df, state_dummies)
    combined_diag = collect_combined_diagnostics(df, state_dummies)
    influence = summarize_influence(diagnostics)

    # R10 — pooled model detail. NOT APPLICABLE since D1: PRIMARY_OLS_METRICS
    # holds one PENDING diagnostic, so `pooled` comes back empty and there is no
    # cross-outcome synthesis to report. The legacy multi-outcome pooled model is
    # R11's, labelled legacy there.
    models = _EQ.compute_primary_poverty_models(df, state_dummies)
    print_pooled_detail(models["pooled"])

    # R11 — legacy log1p(n_policies) OLS + legacy six-outcome pooled model
    legacy, _models6 = run_legacy_count_ols(df, state_dummies)

    # R12/R13/R15 — Section 1.3 robustness (NB2 lives here since 2026-07-23)
    count_rob = run_count_model_robustness()

    # R17 (W6) — the uniform diagnostic battery over the Phase-4 models, plus the
    # per-observation export the later 13_figures step reads for QQ / TA /
    # scale-location panels. NOTE FOR THAT STEP: the figures are NOT drawn here —
    # this stage exports data only (W6 figures prohibition).
    family_a = run_family_a_battery(du)

    # R18 — Section D1 robustness (primaries live in 11_SQ3_equity.py)
    d1_lpm = run_d1_part1_lpm(du)

    # $350k statutory-ceiling robustness (author-approved 2026-08-13):
    # [PRIMARY ROBUSTNESS] of the coverage-per-policy outcome and of H6b.
    # Standalone blocks — deliberately NOT inside the legacy R1-R9 battery.
    cpp_cap = run_coverage_per_policy_cap_exclusion(du)
    h6b_cap = run_h6b_cap_exclusion(du)
    print_cap_exclusion_blocks(cpp_cap, h6b_cap)

    # Contents coverage share robustness (author-approved 2026-08-13):
    # [PRIMARY ROBUSTNESS] of the CCS primary. Standalone, not in R1-R9.
    ccs_rob = run_contents_coverage_share_robustness(du)
    print_ccs_robustness_block(ccs_rob)

    # Building-deductible scale robustness (author-approved 2026-08-13):
    # [PRIMARY ROBUSTNESS] of the building-deductible primary. Standalone.
    bd_rob = run_building_deductible_log_robustness(du)
    print_bd_robustness_block(bd_rob)

    # Final protection-margin architecture (author-approved 2026-08-14):
    # [PRIMARY ROBUSTNESS] of the combined-deductible primary and of the
    # contents-composition core interpretation. All standalone, none in R1-R9.
    cd_rob = run_combined_deductible_log_robustness(du)
    ccp_floors = run_contents_composition_floors(du)
    ccp_loo = run_contents_composition_leave_one_state_out(du)
    print_protection_margin_robustness(cd_rob, ccp_floors, ccp_loo)

    # ---- save --------------------------------------------------------------
    def _rsave(df_, fname):
        p = os.path.join(ROB_DIR, fname)
        df_.to_csv(p, index=False)
        log.info("Saved %s (%d rows).", p, len(df_))
        return p

    paths = [
        _rsave(se_cmp, f"r01_standard_error_comparison_{YEAR}.csv"),
        _rsave(new_se, f"r16_new_primary_se_comparison_{YEAR}.csv"),
        _rsave(robustness[robustness["spec"].isin(["baseline", "county_fe"])],
               f"r02_county_fixed_effects_{YEAR}.csv"),
        _rsave(robustness[robustness["spec"].isin(["baseline", "pop_weighted"])],
               f"r03_population_weighting_{YEAR}.csv"),
        _rsave(robustness[robustness["spec"].isin(["baseline", "zero_inclusive"])],
               f"r04_zero_inclusive_{YEAR}.csv"),
        _rsave(robustness[robustness["spec"] == "extensive_lpm"],
               f"r05_extensive_margin_{YEAR}.csv"),
        _rsave(robustness[robustness["spec"] == "frac_logit"],
               f"r06_fractional_logit_{YEAR}.csv"),
        _rsave(thresholds, f"r07_extreme_case_thresholds_{YEAR}.csv"),
        _rsave(tests, f"r08_diagnostics_{YEAR}.csv"),
        _rsave(vif, f"r08_vif_{YEAR}.csv"),
        _rsave(influence, f"r09_influence_{YEAR}.csv"),
        _rsave(family_a["battery"], f"r17_new_model_battery_{YEAR}.csv"),
        _rsave(family_a["vif"], f"r17_new_model_vif_{YEAR}.csv"),
        _rsave(legacy, f"r_policy_count_log1p_ols_{YEAR}.csv"),
        _rsave(d1_lpm, f"r18_d1_part1_lpm_{YEAR}.csv"),
        # Descriptive names, no R number: R19/R20 belong to the retired
        # R17-R25 threshold sensitivities whose leftovers main() still deletes.
        _rsave(cpp_cap, f"r_coverage_per_policy_cap_exclusion_{YEAR}.csv"),
        _rsave(h6b_cap, f"r_h6b_cap_exclusion_{YEAR}.csv"),
        _rsave(ccs_rob[ccs_rob["spec"].isin(["primary", "ols"])],
               f"r_contents_coverage_share_ols_{YEAR}.csv"),
        _rsave(ccs_rob[ccs_rob["spec"].isin(["primary", "floor5"])],
               f"r_contents_coverage_share_floor5_{YEAR}.csv"),
        _rsave(bd_rob, f"r_building_deductible_log_{YEAR}.csv"),
        _rsave(cd_rob, f"r_combined_deductible_log_{YEAR}.csv"),
        _rsave(ccp_floors[ccp_floors["spec"].isin(
                   ["primary_full_sample", "floor5"])],
               f"r_contents_composition_floor5_{YEAR}.csv"),
        _rsave(ccp_loo, f"r_contents_composition_leave_one_state_out_{YEAR}.csv"),
    ] + [_rsave(df_, f"{stub}_{YEAR}.csv") for stub, df_ in count_rob.items()]
    # R10 is written ONLY when a cross-outcome synthesis exists. Since D1 it does
    # not, and an empty r10_pooled_consistency file would read as a result.
    if not models["pooled"].empty:
        paths.append(_rsave(models["pooled"], f"r10_pooled_consistency_{YEAR}.csv"))
    else:
        _stale_r10 = os.path.join(ROB_DIR, f"r10_pooled_consistency_{YEAR}.csv")
        if os.path.exists(_stale_r10):
            os.remove(_stale_r10)
            log.info("Removed superseded %s (no current pooled synthesis).",
                     os.path.basename(_stale_r10))

    # Deprecated pre-simplification robustness outputs: the former R12 separate-
    # group models, R14 Poisson-vs-NB2, R16 unrounded/HC1 (2026-07-23), and the
    # R17-R25 income-specific threshold sensitivities (removed with the whole
    # threshold analysis on 2026-07-24).  Delete so no orphaned file lingers.
    import glob as _glob
    stale = [os.path.join(ROB_DIR, f) for f in (
        f"r_policy_count_separate_income_models_{YEAR}.csv",
        f"r_policy_count_poisson_nb_comparison_{YEAR}.csv",
        f"r_policy_count_unrounded_hc1_{YEAR}.csv",
        # RETIRED 2026-08-14 with the final freeze: the >= 10 contents
        # sensitivity left the architecture, so any copy an earlier run wrote
        # must leave the robustness tree with it.
        *(f"{stem}_{YEAR}.csv" for stem in RETIRED_ROBUSTNESS_OUTPUTS),
    )] + _glob.glob(os.path.join(ROB_DIR, "r1[7-9]_threshold_*")) \
       + _glob.glob(os.path.join(ROB_DIR, "r2[0-5]_threshold_*"))
    for sp in stale:
        if os.path.exists(sp):
            os.remove(sp)
            log.info("Removed deprecated/orphaned output %s.", os.path.basename(sp))

    # Legacy compatibility copies (13_figures.py reads these names/paths).
    legacy = [
        (tests,      os.path.join(TAB_DIR, f"equity_diagnostic_tests_{YEAR}.csv")),
        (vif,        os.path.join(TAB_DIR, f"equity_vif_{YEAR}.csv")),
        (robustness, os.path.join(TAB_DIR, f"equity_robustness_{YEAR}.csv")),
    ]
    for df_, p in legacy:
        df_.to_csv(p, index=False)
        log.info("Saved legacy copy %s.", p)
        paths.append(p)
    p_diag  = os.path.join(PROC_DIR, f"equity_diagnostics_{YEAR}.parquet")
    p_cdiag = os.path.join(PROC_DIR, f"equity_combined_diagnostics_{YEAR}.parquet")
    diagnostics.to_parquet(p_diag, index=False)
    combined_diag.to_parquet(p_cdiag, index=False)
    paths += [p_diag, p_cdiag]
    # W6: a NEW parquet, deliberately NOT a widening of the two above — every
    # 13_figures consumer of those keeps reading the columns it already knows.
    # The later 13_figures step reads THIS file for the family-A QQ / TA /
    # scale-location panels; no figure is drawn in this stage.
    p_newdiag = os.path.join(PROC_DIR, f"sq3_new_model_diagnostics_{YEAR}.parquet")
    family_a["per_obs"].to_parquet(p_newdiag, index=False)
    paths.append(p_newdiag)

    print("\n" + "=" * 78)
    print("OUTPUT FILES")
    print("=" * 78)
    for p in paths:
        print(f"  {os.path.relpath(p, BASE_DIR)}")
    print(f"  {os.path.relpath(log_path, BASE_DIR)}")

    # The provenance record. The OUTPUT FILES block above is a printed list; it
    # carries no digest, no git state and no environment.
    _manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="11b_SQ3_robustness.py",
        base_dir=BASE_DIR,
        input_paths=[i.path for i in _inputs if os.path.exists(i.path)],
        outputs=sorted(core_io.project_relative(str(x), BASE_DIR)
                       for x in list(paths) + [log_path]),
        runtime_seconds=time.time() - _started,
        git=_git,
        seed=None,          # this battery draws no randomness
        stale_inputs=_stale,
        extra={
            "role": "SQ3 robustness",
            "states_hypothesis_verdict": False,
            "declared_inputs": _declared,
            "config": {"year": YEAR, "primary_script": "11_SQ3_equity.py",
                       "run_mode": run_mode},
        },
    )
    _manifest_rel = core_io.write_manifest(
        _paths["robustness_manifest"], _manifest, BASE_DIR)
    print(f"  {_manifest_rel}")


if __name__ == "__main__":
    _parser = argparse.ArgumentParser(description="SQ3 robustness and diagnostics.")
    # PROJECT CONVENTION: --mode is the RUN mode (the 10er family's smoke/final).
    # Report verbosity is a separate concept (REPORT_MODE in 12; --report-mode if
    # ever exposed) and is never merged into this flag.
    _parser.add_argument("--mode", choices=list(_VALID_RUN_MODES), default="final",
                         help="run mode. 'smoke' mirrors every write under "
                              "data/processed/smoke/; it is a wiring check and is "
                              "NOT valid for inference. 'final' (default) writes "
                              "the citable paths.")
    _parser.add_argument("--allow-dirty", action="store_true",
                         help="run even though the git working tree is dirty. Outputs from "
                              "such a run correspond to no commit and must not be cited as "
                              "reproducible from one.")
    _parser.add_argument("--force", action="store_true",
                         help="run even though a declared input is older than something it "
                              "was derived from. The manifest records which.")
    _args = _parser.parse_args()
    ALLOW_DIRTY = _args.allow_dirty
    FORCE_STALE = _args.force
    # No console tee: this stage already routes its full detail to
    # output/logs/sq3_equity_robustness_{YEAR}.log through _setup_logging(), at a
    # fixed path, in write mode. A second tee would duplicate every line.
    main(allow_dirty=_args.allow_dirty, force=_args.force, run_mode=_args.mode)
