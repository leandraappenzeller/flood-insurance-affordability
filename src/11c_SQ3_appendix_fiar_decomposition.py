"""
11c_SQ3_APPENDIX_FIAR_DECOMPOSITION.PY
SQ3 appendix — socioeconomic decomposition of the FIAR gradient
============================================================================
SUPPLEMENTARY.  APPENDIX ONLY.  NO SQ3 HYPOTHESIS VERDICT.
DOES NOT AFFECT H6a OR H6b.  DOES NOT TEST NFIP TAKE-UP.
DOES NOT CLAIM A CAUSAL MECHANISM.
============================================================================

ROLE
----
This file answers exactly one narrow, transparency-motivated question:

    Is the observed socioeconomic gradient in FIAR associated primarily with
    variation in its PREMIUM NUMERATOR or its INCOME DENOMINATOR?

That is a DECOMPOSITION / INTERPRETATION exercise. It is not a causal mechanism
test, not a test of insurance take-up, not a test that poverty causes income or
that premiums cause NFIP participation, not a robustness check of H6a/H6b, not a
new hypothesis, and not a confirmatory analysis.

WHY IT IS AN APPENDIX AND NOT A HYPOTHESIS  (AUTHOR DECISION, 2026-08-13)
------------------------------------------------------------------------
Until 2026-08-13 this analysis was a PRIMARY SQ3 hypothesis: it was the
preregistered H6 (docs/preregistration_sq4.md §1) and, after the 2026-08-13
relabelling, the thesis-facing H6c (append A5, decisions entry D-H6-SPLIT). The
author removed it from the primary hypothesis structure on the same day — see
docs/decisions_sq4.md, entry D-H6C-APPENDIX, and docs/preregistration_sq4.md
append A6. The reasons recorded there are that the income component is closely
tied to the socioeconomic regressor and is partly definitional in FIAR (income
IS the denominator), while the decomposition remains useful for transparency
about the FIAR numerator/denominator structure. It is therefore supplementary
rather than a primary equity hypothesis.

Nothing in this file is a hypothesis result. The final primary H6 block is H6a
(NFIP market presence, Section D1 Part 1) and H6b (insurance protection, Section
D1 Part 2), both owned by 11_SQ3_equity.py. There is no H6c.

THE IDENTITY IS A DIAGNOSTIC, NOT A RESULT
------------------------------------------
Because FIAR_median = median_premium / median_hh_income inside
fiar_tract_B19013_{YEAR}.parquet, taking all three logs from that same file makes

    log(FIAR) = log(premium) - log(income)

an algebraic identity per tract. OLS is linear, so on identical samples and
designs

    beta_FIAR = beta_premium - beta_income

EXACTLY, in every specification. That is a wiring property of the decomposition —
it says the three regressions ran on one sample and one join — and it is reported
as such. It is not evidence about a mechanism and it is not a hypothesis test.

WHAT MAY AND MAY NOT BE SAID ABOUT THESE NUMBERS
------------------------------------------------
ALLOWED:
  * "The analysis decomposes the observed tract-level socioeconomic gradient in
     FIAR into corresponding associations with its premium numerator and income
     denominator."
  * "Because poverty rate and median household income are closely related
     socioeconomic measures, the income-side association is primarily
     interpretive rather than evidence of an independent behavioural channel."
  * "The analysis is algebraic / descriptive / associational."
NOT ALLOWED, anywhere in this file, its outputs or its console:
  poverty causes income; poverty causes premiums; premium causes take-up; FIAR
  causes take-up; the income coefficient is an independent mechanism; the
  decomposition identifies causal mediation.

WHAT THIS FILE DOES NOT DO
--------------------------
  * state, restate, qualify or contradict ANY SQ3 hypothesis verdict — H6a, H6b,
    H7a (SQ3's only confirmatory test), H7b, H8 or H9;
  * write anywhere except output/tables/sq3/appendix/ and its own log — the
    assert_appendix_only() guard makes that a property of the code, and every
    upstream file it reads is re-hashed after the run;
  * rebuild a sample or an estimator of its own. It reaches 11_SQ3_equity.py for
    prepare_analysis_universe(), _design(), ols() and the CT-harmonised risk
    controls, so the numbers here are the numbers that stage would have produced.

SCOPE OF THE MOVE  (see docs/decisions_sq4.md, D-H6C-APPENDIX)
--------------------------------------------------------------
Every specification and outcome the former primary block computed is preserved
here, UNCHANGED, and each is labelled with its appendix role rather than silently
kept or silently dropped:

  CORE DECOMPOSITION         spec 1_raw x {log median premium, log median
                             household income, log FIAR} + the identity check.
                             This is the minimum needed to answer numerator vs
                             denominator.
  APPENDIX SENSITIVITY       spec 2_risk — does the premium-side association
                             change after conditioning on modeled flood risk?
  REQUIRES AUTHOR DECISION   spec 3_coverage (coverage per policy), spec
                             2s_risk_2023 (2023 risk-control vintage), and the
                             log mean-premium outcome. Each is retained and
                             computed; whether the appendix reports it is an
                             open author decision, not one taken here.

RETIRED with the move (framing, not numbers): the "mechanism block" / "gradient
ladder" language, the sequential-attenuation reading, the treatment of the A3
expectations as live expectations, the W6 family-A diagnostic battery rows and
the R16 HC1-vs-cluster SE rows that existed only to service a PRIMARY version of
this analysis. See docs/decisions_sq4.md.

ESTIMANDS
---------
For each specification, the county-clustered OLS association between the tract
poverty rate (linear, in percentage points) and each of

    log median premium              the FIAR NUMERATOR
    log median household income     the FIAR DENOMINATOR
    log FIAR_median                 the ratio
    log mean premium                (numerator sensitivity; author decision open)

with State fixed effects throughout. The reported quantity is the poverty
coefficient per +1 pp and per +10 pp, with its county-clustered standard error
and 95 % confidence interval.

INFERENCE
---------
County-clustered standard errors (the SQ3 stage convention), normal-approximation
95 % intervals. No bootstrap, no p-value threshold, no verdict. This stage draws
no randomness, so its manifest records seed = null.

INPUT   (read-only; every file re-hashed after the run)
------
  data/processed/fiar_tract_B19013_{YEAR}.parquet   the FIAR cross-section (09)
  data/processed/acs_analysis_{YEAR}.parquet        poverty / tenure (06)
  data/processed/dyn_panel_tract.parquet            coverage per policy (10)
  data/processed/nri_flood_index_tract.parquet      flood EAL (08)
  data/processed/nfip_sfh_analysis.parquet          risk controls (03)
  data/raw/NRI_Table_CensusTracts.csv               NRI equivalence diagnostic
  data/raw/tab20_tract20_tract10_natl.txt           Connecticut harmonisation
  data/raw/acs22_cousub22_tract22_st09.txt          Connecticut harmonisation
  (the declared list is 12_SQ4_equity.stage_inputs(), minus the two SQ1/SQ3
   result tables only H7 reads — see stage_inputs() below)

OUTPUT  (appendix directory ONLY; output/tables/sq3/appendix/)
------
  a01_fiar_decomposition_sample_{YEAR}.csv       sample definition and per-spec n
  a02_fiar_decomposition_gradients_{YEAR}.csv    poverty gradients, all outcomes
  a03_fiar_decomposition_identity_{YEAR}.csv     beta_FIAR = beta_prem - beta_inc
  a04_fiar_decomposition_sensitivity_{YEAR}.csv  non-core rows vs the core row
  sq3_fiar_decomposition_manifest.json           provenance
  output/logs/sq3_appendix_fiar_decomposition.log

No file written here may land under output/tables/sq3/primary/ or
output/tables/sq3/robustness/, and no output of 12 or 12b is ever overwritten.

RUN
---
  python src/11_SQ3_equity.py                       (primary; must succeed first)
  python src/11c_SQ3_appendix_fiar_decomposition.py [--mode smoke|final]
                                                    [--allow-dirty] [--force]

--mode smoke mirrors every write under data/processed/smoke/ at the same
project-relative path, exactly as 12 and 12b do, so a smoke run can never
overwrite the published appendix.

The analysis is descriptive / associational; no causal claims are made.
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
import time

# Repo root first, as every other stage does: sq3_equity_core resolves the run's
# years at import, which imports config from the root (X-018).
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import pandas as pd
from scipy import stats

import core_io

# The primary stage. Loaded by PATH because its module name starts with a digit;
# core_io.load_sibling is the project's ONE loader for that. Loading it executes
# nothing — 12 guards its pipeline behind `if __name__ == "__main__":`.
#
# EVERYTHING analytical is reached through this handle: the universe builder, the
# design-matrix helper, the OLS routine, the CT-harmonised risk controls and the
# two NRI equivalence diagnostics. This file owns no estimator and no sample
# definition of its own, which is what makes "the move did not change the
# estimator" checkable rather than asserted.
# The Equity stage's shared helpers, reached through the compatibility layer
# rather than by loading the 11_SQ3_equity STAGE. This appendix is deliberately
# NOT redesigned by the Equity reconstruction, so it must keep running the same
# sample assembly, the same design helper and the same OLS it always ran; the
# compat layer holds those objects themselves, so nothing here moves.
import sq3_equity_compat as _EQ

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR or
# FIA_UNIVERSE is set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass or universe tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()
PROC_DIR = _EQ.PROC_DIR
YEAR: int = _EQ.YEAR

log = logging.getLogger("sq3.appendix.fiar")

# =============================================================
# PROVENANCE / ROLE
# =============================================================
ANALYSIS_NAME: str = ("SQ3 appendix — socioeconomic decomposition of the FIAR "
                      "gradient")

APPENDIX_PURPOSE: str = (
    "Decompose the observed tract-level socioeconomic gradient in FIAR into the "
    "corresponding associations with its premium numerator and its income "
    "denominator, on one sample and one design, so the numerator/denominator "
    "structure of FIAR is transparent to a reader.")

# The three machine-readable role flags §16 of the refactor brief requires. They
# are written into the manifest and asserted by the test suite: a future edit
# that turned this stage into a hypothesis would have to flip one of them, and
# flipping one is visible in a diff in a way that adding a sentence is not.
ANALYSIS_ROLE: str = "appendix (supplementary)"
STATES_HYPOTHESIS_VERDICT: bool = False
AFFECTS_PRIMARY_HYPOTHESIS: bool = False
CAUSAL_CLAIM_PERMITTED: bool = False
CONFIRMATORY: bool = False

# What this appendix may NOT be read as. Printed verbatim in the console banner
# and stored in the manifest, so the artefact carries its own limits.
APPENDIX_PROHIBITIONS: tuple[str, ...] = (
    "This appendix states no SQ3 hypothesis verdict.",
    "It does not affect H6a (NFIP market presence) or H6b (insurance "
    "protection), and it is not a robustness check of either.",
    "It does not test NFIP take-up: the FIAR panel measures premium relative to "
    "income, not whether a household bought a policy.",
    "It claims no causal mechanism and identifies no mediation. Poverty is not "
    "claimed to cause income or premiums, and neither premium nor FIAR is "
    "claimed to cause participation.",
    "Because the tract poverty rate and median household income are closely "
    "related socioeconomic measures, and income is FIAR's denominator by "
    "construction, the income-side association is primarily interpretive.",
)

# =============================================================
# DESIGN — moved unchanged from the former primary block
# =============================================================
# Every constant below arrived here from 11_SQ3_equity.py's SECTION H6 in the
# 2026-08-13 move. The VALUES are untouched; only the names lost their "H6"
# prefix, because H6 now means H6a/H6b and those are D1's, not this file's.
#
#   H6_OUTCOMES                       -> DECOMP_OUTCOMES
#   H6_SPECS                          -> DECOMP_SPECS
#   H6_BASE_CONTROLS                  -> DECOMP_BASE_CONTROLS
#   H6_RISK_CONTROLS                  -> DECOMP_RISK_CONTROLS
#   H6_COVERAGE_CONTROL               -> DECOMP_COVERAGE_CONTROL
#   H6_RISK_CONTROLS_2023             -> DECOMP_RISK_CONTROLS_2023
#   H6_RISK_VINTAGE_SENSITIVITY_YEAR  -> DECOMP_RISK_VINTAGE_SENSITIVITY_YEAR
#   H6_PRIMARY_SPEC_IDS               -> DECOMP_CORE_SPEC_ID + the role map below
#   H6_A3_EXPECTATIONS                -> A3_HISTORICAL_EXPECTATIONS
#   build_h6_sample                   -> build_decomposition_sample
#   compute_h6_gradients              -> compute_fiar_decomposition
#   print_h6_section                  -> print_appendix_section
#   load_fiar_panel / _h6_coverage_per_policy  -> same names, moved
#
# `_h6_risk_controls` did NOT move: H8b uses it in 12, so it is 12's, and this
# file calls it through _EQ exactly as 12b does.

# (column in the FIAR panel, outcome name, decomposition role, table label)
DECOMP_OUTCOMES: list[tuple[str, str, str, str]] = [
    ("median_premium",   "log_median_premium",   "numerator",
     "log median premium (FIAR numerator)"),
    # NOTE the source is the FIAR panel's OWN income column (renamed on load to
    # keep it distinct from the ACS copy in du). Taking it from anywhere else
    # would break the per-tract identity log FIAR = log premium - log income,
    # because FIAR_median was formed from THIS denominator.
    ("fiar_median_hh_income", "log_median_hh_income", "denominator",
     "log median household income (FIAR denominator)"),
    ("FIAR_median",      "log_fiar_median",      "ratio",
     "log FIAR (median)"),
    ("mean_premium",     "log_mean_premium",     "numerator_alternative",
     "log mean premium (alternative numerator)"),
]

# Base controls for the core specification. flood_eal is deliberately NOT here:
# in 12's _CONTROL_COLS it is a standing control, but the decomposition's core
# question is about the raw numerator/denominator split, so the flood term
# belongs to the risk sensitivity introduced in specification 2.
DECOMP_BASE_CONTROLS: list[str] = ["owner_share", "mortgage_share", "log_pop"]
DECOMP_RISK_CONTROLS: list[str] = ["sfha_share", "prefirm_share", "flood_eal"]
DECOMP_COVERAGE_CONTROL: str = "log_cov_per_policy"

# R3 (ratified 2026-07-31, unchanged by the appendix move): the risk covariates
# use the CROSS-SECTION year, 2024. Only sfha_share and prefirm_share carry a
# year; flood_eal comes from 08's NRI artefact, a single release, so it is
# identical in the primary specification and in the vintage row.
DECOMP_RISK_VINTAGE_SENSITIVITY_YEAR: int = 2023
DECOMP_RISK_CONTROLS_2023: list[str] = ["sfha_share_2023", "prefirm_share_2023",
                                        "flood_eal"]

DECOMP_SPECS: list[tuple[str, str, list[str]]] = [
    ("1_raw", "raw (poverty + base controls + state FE)", DECOMP_BASE_CONTROLS),
    ("2_risk", "+ risk: sfha_share, prefirm_share, NRI FLOOD_EALT",
     DECOMP_BASE_CONTROLS + DECOMP_RISK_CONTROLS),
    ("3_coverage", "+ log total (building + contents) coverage per policy",
     DECOMP_BASE_CONTROLS + DECOMP_RISK_CONTROLS + [DECOMP_COVERAGE_CONTROL]),
    ("2s_risk_2023", "sensitivity: spec 2, 2023-vintage risk controls",
     DECOMP_BASE_CONTROLS + DECOMP_RISK_CONTROLS_2023),
]

# THE CORE SPECIFICATION. One rung, not a ladder: the core decomposition question
# ("numerator or denominator?") is answered on the unconditional association, and
# everything beyond it is a labelled sensitivity or an open author decision. The
# former primary block read specs 1 -> 2 -> 3 SEQUENTIALLY as an attenuation;
# that reading belonged to the mechanism framing and was retired with it.
DECOMP_CORE_SPEC_ID: str = "1_raw"

# Appendix role of every specification (§7 of the 2026-08-13 refactor brief).
# CORE                     necessary to answer numerator vs denominator
# SENSITIVITY              asks whether the premium-side association changes
#                          after conditioning on modeled flood risk
# REQUIRES_AUTHOR_DECISION retained and computed; whether the thesis reports it
#                          is not decided here
SPEC_ROLES: dict[str, str] = {
    "1_raw":        "CORE",
    "2_risk":       "SENSITIVITY",
    "3_coverage":   "REQUIRES_AUTHOR_DECISION",
    "2s_risk_2023": "REQUIRES_AUTHOR_DECISION",
}

# Same three-way classification for the OUTCOMES. The three CORE outcomes are the
# ones the identity is written about; the mean-premium numerator is an
# alternative statistic, not part of the identity, and its retention is open.
OUTCOME_ROLES: dict[str, str] = {
    "log_median_premium":   "CORE",
    "log_median_hh_income": "CORE",
    "log_fiar_median":      "CORE",
    "log_mean_premium":     "REQUIRES_AUTHOR_DECISION",
}

# Why each non-core component is where it is — one sentence each, carried into
# a04 so the CSV explains its own classification.
ROLE_REASONS: dict[str, str] = {
    "1_raw": ("core decomposition: the poverty association with the numerator, "
              "the denominator and their ratio on one sample"),
    "2_risk": ("appendix sensitivity: does the premium-side association change "
               "after conditioning on modeled flood risk?"),
    "3_coverage": ("REQUIRES AUTHOR DECISION: conditioning on insured coverage "
                   "per policy was part of the retired mechanism ladder; it is "
                   "retained and computed, but whether an appendix about "
                   "numerator vs denominator should report it is not decided "
                   "here"),
    "2s_risk_2023": ("REQUIRES AUTHOR DECISION: a covariate-vintage sensitivity "
                     "of an appendix sensitivity; retained unchanged so the "
                     "2023 path stays exercised, but its appendix value is not "
                     "decided here"),
    "log_mean_premium": ("REQUIRES AUTHOR DECISION: an alternative numerator "
                         "statistic, outside the log FIAR = log premium - log "
                         "income identity; retained and computed"),
}

# 95 % normal-approximation interval, the same convention 12 uses for its
# county-clustered OLS coefficients.
CI_Z: float = float(stats.norm.ppf(0.975))

# The identity is exact in arithmetic and float64-noisy on a design this size.
# The tolerance is a NUMERICAL tolerance, not a substantive one: anything above
# it means the three regressions did not run on one sample.
IDENTITY_TOLERANCE: float = 1e-9

# HISTORICAL. Verbatim from docs/preregistration_sq4.md append A3, recorded
# 2026-07-31, when this analysis was the preregistered primary H6. It is kept so
# the analysis trail stays readable — the expectations WERE written before any
# estimate was read, and deleting them would erase that fact. They are NOT
# appendix claims: the appendix asks only whether the FIAR gradient sits with the
# numerator or the denominator, and makes no attenuation or pricing claim.
A3_HISTORICAL_EXPECTATIONS: tuple[str, ...] = (
    "Specification 2 (adding sfha_share, prefirm_share, NRI FLOOD_EALT): the "
    "poverty gradient on log premium is expected to attenuate toward zero if "
    "the raw gradient mainly reflects risk sorting; a persistent negative "
    "coefficient indicates a within-risk pricing gradient.",
    "Specification 3 (adding log total coverage per policy): further "
    "attenuation toward zero is expected if the remaining gradient reflects "
    "coverage volume rather than price.",
    "These are EXPECTATIONS, not verdicts — H6 remains descriptive, and "
    "non-occurrence is itself a reportable finding.",
)

A3_HISTORICAL_NOTE: str = (
    "HISTORICAL CONTEXT ONLY — preregistration A3, recorded 2026-07-31, when "
    "this analysis was the preregistered primary H6. Reproduced so the analysis "
    "trail is complete. They are not appendix claims and no appendix output is "
    "read against them: this stage reports a numerator/denominator "
    "decomposition and states no expectation, no verdict and no mechanism.")


# =============================================================
# OUTPUT LAYOUT
# =============================================================
# The appendix tree, resolved through 12's OWN resolve_run_paths so smoke/final
# cannot disagree between the three SQ3 stages. 12 gained "appendix_dir" and
# "appendix_manifest" in the same 2026-08-13 change that created this file.
OUT_SAMPLE      = f"a01_fiar_decomposition_sample_{YEAR}.csv"
OUT_GRADIENTS   = f"a02_fiar_decomposition_gradients_{YEAR}.csv"
OUT_IDENTITY    = f"a03_fiar_decomposition_identity_{YEAR}.csv"
OUT_SENSITIVITY = f"a04_fiar_decomposition_sensitivity_{YEAR}.csv"
LOG_FILENAME    = "sq3_appendix_fiar_decomposition.log"

# Directories this stage must NEVER write into, checked by name rather than
# trusted: they belong to 12 and 12b.
FORBIDDEN_WRITE_DIRS: tuple[str, ...] = (
    os.path.join("output", "tables", "sq3", "primary"),
    os.path.join("output", "tables", "sq3", "robustness"),
)

ALLOW_DIRTY: bool = False
FORCE_STALE: bool = False


def resolve_appendix_paths(run_mode: str, base_dir: str = BASE_DIR) -> dict[str, str]:
    """Where THIS stage writes, for *run_mode*. Delegates to 12."""
    p = _EQ.resolve_run_paths(run_mode, base_dir)
    return {"appendix_dir": p["appendix_dir"],
            "appendix_manifest": p["appendix_manifest"],
            "log_dir": p["log_dir"]}


def stage_inputs(base_dir: str) -> list:
    """Every file this stage declares it reads.

    Derived from 12's declaration rather than retyped, minus the two entries only
    H7 needs (SQ1's FIAR distribution table carries the H7 reference; this
    appendix never reads a reference value). Deriving it keeps the two stages'
    provenance from drifting apart while still declaring only what is read here.
    """
    h7_only = (os.path.join(base_dir, "output", "tables", "sq1", "primary",
                            f"02_fiar_distribution_{YEAR}.csv"),)
    return [si for si in _EQ.stage_inputs(base_dir) if si.path not in h7_only]


def assert_appendix_only(written: list[str], appendix_dir_rel: str,
                         log_rel: str) -> None:
    """Every path this run wrote must sit under the appendix directory or be the
    run log.

    This is what makes "appendix only" a property of the code rather than of the
    docstring. The forbidden-directory check is a second, redundant line: a path
    under sq4/primary/ would already fail the first test, and naming the two
    owned directories explicitly makes the failure say WHOSE file was about to be
    written.
    """
    allowed = (appendix_dir_rel, log_rel)
    stray = [p for p in written if not p.startswith(allowed)]
    if stray:
        raise RuntimeError(
            f"APPENDIX-ONLY VIOLATION: 12c wrote outside {appendix_dir_rel}: "
            f"{stray}. The FIAR decomposition owns no primary or robustness "
            f"output.")
    for p in written:
        for forbidden in FORBIDDEN_WRITE_DIRS:
            if p.replace("/", os.sep).startswith(forbidden):
                raise RuntimeError(
                    f"APPENDIX-ONLY VIOLATION: {p} lies under {forbidden}, which "
                    f"is owned by 11_SQ3_equity.py / 11b_SQ3_robustness.py.")


def assert_upstream_unchanged(hashes: dict[str, str], base_dir: str) -> None:
    """Re-hash every declared input and fail loudly on any difference — the
    mechanical form of "this appendix reads and never writes upstream"."""
    for rel, digest in hashes.items():
        path = os.path.join(base_dir, rel.replace("/", os.sep))
        if not os.path.exists(path):
            raise RuntimeError(f"UPSTREAM FILE DISAPPEARED during the appendix run: {rel}")
        now = core_io.sha256_file(path)
        if now != digest:
            raise RuntimeError(
                f"UPSTREAM INPUT MODIFIED: {rel} changed during the appendix run "
                f"({digest[:12]} -> {now[:12]}). 12c must never write an input.")


def _setup_logging(log_dir: str) -> str:
    """File log at DEBUG, console at WARNING+. Returns the log-file path."""
    os.makedirs(log_dir, exist_ok=True)
    path = os.path.join(log_dir, LOG_FILENAME)
    root = logging.getLogger("sq3.appendix")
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


# =============================================================
# SAMPLE
# =============================================================

def load_fiar_panel() -> pd.DataFrame:
    """The decomposition sample: the {YEAR} FIAR cross-section, one row per tract.

    Hard-asserts the row count against 12's FIAR_PANEL_EXPECTED_N. The premise was
    measured on this exact tree, so a difference means the upstream panel moved
    and every number here would be about a different sample than the one this
    module's header claims. The constant is 12's, not a second copy.
    """
    cols = ["fips11", "median_premium", "mean_premium", "FIAR_median",
            "median_hh_income"]
    df = pd.read_parquet(_EQ.FIAR_PANEL, columns=cols).rename(
        columns={"fips11": "fips", "median_hh_income": "fiar_median_hh_income"})
    n_fiar = int(df["FIAR_median"].notna().sum())
    if len(df) != _EQ.FIAR_PANEL_EXPECTED_N or n_fiar != _EQ.FIAR_PANEL_EXPECTED_N:
        raise AssertionError(
            f"{os.path.basename(_EQ.FIAR_PANEL)} has {len(df):,} rows "
            f"({n_fiar:,} with non-null FIAR_median); "
            f"{_EQ.FIAR_PANEL_EXPECTED_N:,} expected on this tree. The "
            f"decomposition sample changed upstream — STOP and re-establish the "
            f"premise before reading any estimate.")
    return df


def _coverage_per_policy() -> pd.DataFrame:
    """log total (building + contents) coverage per policy, from the SQ2 panel.

    Read-only from dyn_panel_tract.parquet — never re-aggregated from the raw
    extract, so the coverage convention is the panel's (cov_sum = building +
    contents, the CDI convention). Tracts with no in-force policies in the
    comparison year have no per-policy coverage and are simply absent, which is
    why specification 3 reports its own n.
    """
    panel = os.path.join(PROC_DIR, "dyn_panel_tract.parquet")
    df = pd.read_parquet(panel, columns=["fips11_2020", "cov_sum_y1",
                                         "n_policies_y1"])
    df = df[df["n_policies_y1"] > 0].copy()
    df[DECOMP_COVERAGE_CONTROL] = np.log(
        df["cov_sum_y1"].astype(float) / df["n_policies_y1"].astype(float))
    df = df[np.isfinite(df[DECOMP_COVERAGE_CONTROL])]
    return df.rename(columns={"fips11_2020": "fips"})[["fips",
                                                       DECOMP_COVERAGE_CONTROL]]


def build_decomposition_sample(du: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """The decomposition estimation frame: FIAR panel x poverty/controls, plus
    the risk and coverage blocks. Returns (frame, info).

    Byte-for-byte the former 12_SQ4_equity.build_h6_sample: same joins, same
    order, same dropna, same CT-harmonised risk aggregate (reached through
    _EQ._h6_risk_controls, which stayed in 12 because H8b uses it).
    """
    fiar = load_fiar_panel()
    base = du[["fips", "poverty_pct", "state_fips"] + DECOMP_BASE_CONTROLS
              + ["flood_eal"]].copy()
    df = fiar.merge(base, on="fips", how="inner")

    # All four outcomes from the SAME file, so the identity holds per tract.
    for src, name, _role, _lbl in DECOMP_OUTCOMES:
        df[name] = np.log(df[src].astype(float))
    df = df[np.isfinite(df[[n for _s, n, _r, _l in DECOMP_OUTCOMES]]).all(axis=1)]

    df = df.merge(_EQ._h6_risk_controls(), on="fips", how="left")
    # R3 sensitivity: the same two covariates at the 2023 vintage.
    df = df.merge(
        _EQ._h6_risk_controls(DECOMP_RISK_VINTAGE_SENSITIVITY_YEAR, "_2023"),
        on="fips", how="left")
    df = df.merge(_coverage_per_policy(), on="fips", how="left")
    info = {
        "n_fiar_panel": len(fiar),
        "n_after_join": len(df),
        "n_with_risk": int(df["sfha_share"].notna().sum()),
        "n_with_risk_2023": int(df["sfha_share_2023"].notna().sum()),
        "n_with_coverage": int(df[DECOMP_COVERAGE_CONTROL].notna().sum()),
    }
    return df.reset_index(drop=True), info


# =============================================================
# ESTIMATION
# =============================================================

def compute_fiar_decomposition(du: pd.DataFrame) -> dict:
    """The decomposition: poverty gradient on log premium / log income / log FIAR
    (plus the mean-premium alternative), for every retained specification.

    Each (outcome, specification) is one row; every specification is estimated on
    the tracts where ALL its covariates are observed, so its n is its own and is
    reported. Inference is county-clustered, exactly as the former primary block
    ran it — the estimator did not change with the move.

    The per-specification identity beta_FIAR = beta_premium - beta_income is
    computed and checked here. It is a WIRING DIAGNOSTIC: a non-zero gap means
    the join or the sample drifted between the three regressions, not that
    anything substantive happened.
    """
    df, info = build_decomposition_sample(du)
    rows, identity, sample_rows = [], [], []
    for spec_id, spec_label, controls in DECOMP_SPECS:
        need = ["poverty_pct"] + controls
        sub = df.dropna(subset=need).reset_index(drop=True)
        if len(sub) == 0:
            continue
        sd = pd.get_dummies(sub["state_fips"], prefix="state", drop_first=True)
        X, names = _EQ._design(sub, need, sd)
        p_idx = names.index("poverty_pct")
        county = sub["fips"].str[:5].to_numpy()
        betas: dict[str, float] = {}
        for _src, name, decomp_role, label in DECOMP_OUTCOMES:
            res = _EQ.ols(sub[name].to_numpy(float), X, names, cluster=county)
            r = res.iloc[p_idx]
            coef, se = float(r["coef"]), float(r["se"])
            betas[name] = coef
            rows.append({
                "spec": spec_id, "spec_label": spec_label,
                "spec_role": SPEC_ROLES[spec_id],
                "outcome": name, "outcome_label": label,
                # `role` keeps its former-primary name and its former values so
                # the two appendix figures that filter on role == "primary"
                # continue to select the three identity outcomes. What it means
                # is "part of the core decomposition", never "a primary result".
                "role": "primary" if OUTCOME_ROLES[name] == "CORE"
                        else "sensitivity",
                "outcome_role": OUTCOME_ROLES[name],
                "fiar_component": decomp_role,
                "poverty_coef_per_pp": coef,
                "poverty_coef_per_10pp": coef * 10.0,
                "se_cluster": se, "t_cluster": float(r["t"]),
                "p_cluster": float(r["p"]), "stars": _EQ._stars(float(r["p"])),
                "ci_lo_per_pp": coef - CI_Z * se,
                "ci_hi_per_pp": coef + CI_Z * se,
                "ci_lo_per_10pp": (coef - CI_Z * se) * 10.0,
                "ci_hi_per_10pp": (coef + CI_Z * se) * 10.0,
                "n": int(res.attrs["n"]),
                "n_counties": int(pd.unique(county).size),
                "r2": float(res.attrs["r2"]),
                "analysis_role": ANALYSIS_ROLE,
                "states_hypothesis_verdict": STATES_HYPOTHESIS_VERDICT,
            })
        gap = abs(betas["log_fiar_median"]
                  - (betas["log_median_premium"] - betas["log_median_hh_income"]))
        identity.append({
            "spec": spec_id, "spec_role": SPEC_ROLES[spec_id],
            "beta_premium": betas["log_median_premium"],
            "beta_income": betas["log_median_hh_income"],
            "beta_fiar": betas["log_fiar_median"],
            "beta_premium_minus_income": (betas["log_median_premium"]
                                          - betas["log_median_hh_income"]),
            "max_abs_identity_gap": gap,
            "identity_tolerance": IDENTITY_TOLERANCE,
            "identity_holds": bool(gap < IDENTITY_TOLERANCE),
            "n": int(len(sub)),
            "n_counties": int(pd.unique(county).size),
        })
        sample_rows.append({
            "spec": spec_id, "spec_label": spec_label,
            "spec_role": SPEC_ROLES[spec_id],
            "controls": ", ".join(controls),
            "n_tracts": int(len(sub)),
            "n_counties": int(pd.unique(county).size),
            "reason": ROLE_REASONS[spec_id],
        })

    ident = pd.DataFrame(identity)
    # HARD FAIL, not a warning. The identity is the one property that proves the
    # three regressions describe one sample; an appendix that reported a
    # decomposition whose parts do not add up would be worse than no appendix.
    bad = ident[~ident["identity_holds"]]
    if len(bad):
        raise AssertionError(
            "IDENTITY BROKEN — beta_FIAR != beta_premium - beta_income beyond "
            f"{IDENTITY_TOLERANCE:g} for specification(s) "
            f"{bad['spec'].tolist()} (max gap "
            f"{float(bad['max_abs_identity_gap'].max()):.3e}). The three "
            "regressions are no longer on one sample or one join.")

    return {"gradients": pd.DataFrame(rows),
            "identity": ident,
            "sample": pd.DataFrame(sample_rows),
            "info": info,
            "nri_equivalence": _EQ.nri_equivalence_max_diff(),
            "nri_population_equivalence": _EQ.nri_population_equivalence_max_diff()}


def build_sample_table(res: dict) -> pd.DataFrame:
    """a01 — what the decomposition is estimated on, one row per specification
    plus the join provenance the specifications share."""
    info = res["info"]
    head = pd.DataFrame([{
        "spec": "(sample)", "spec_label": os.path.basename(_EQ.FIAR_PANEL),
        "spec_role": "PROVENANCE",
        "controls": "",
        "n_tracts": int(info["n_after_join"]),
        "n_counties": np.nan,
        "reason": (f"FIAR cross-section {info['n_fiar_panel']:,} tracts; "
                   f"{info['n_after_join']:,} after the poverty/controls join; "
                   f"{info['n_with_risk']:,} with the risk block; "
                   f"{info['n_with_risk_2023']:,} with the 2023 risk block; "
                   f"{info['n_with_coverage']:,} with coverage per policy"),
    }])
    out = pd.concat([head, res["sample"]], ignore_index=True)
    out["analysis_role"] = ANALYSIS_ROLE
    out["states_hypothesis_verdict"] = STATES_HYPOTHESIS_VERDICT
    return out


def build_sensitivity_table(res: dict) -> pd.DataFrame:
    """a04 — every NON-CORE row beside the core estimate it should be read
    against, with its classification and the reason for it.

    This exists so a reader cannot mistake a REQUIRES_AUTHOR_DECISION row for a
    settled appendix result: the file that carries those rows also carries, in
    the same row, what they are and what is undecided about them.
    """
    grad = res["gradients"]
    core = grad[(grad["spec"] == DECOMP_CORE_SPEC_ID)
                & (grad["outcome_role"] == "CORE")].set_index("outcome")
    rows = []
    for _, r in grad.iterrows():
        is_core = (r["spec"] == DECOMP_CORE_SPEC_ID
                   and r["outcome_role"] == "CORE")
        if is_core:
            continue
        ref = (float(core.loc[r["outcome"], "poverty_coef_per_10pp"])
               if r["outcome"] in core.index else np.nan)
        classification = (SPEC_ROLES[r["spec"]]
                          if r["outcome_role"] == "CORE"
                          else OUTCOME_ROLES[r["outcome"]])
        reason = (ROLE_REASONS[r["spec"]] if r["outcome_role"] == "CORE"
                  else ROLE_REASONS[r["outcome"]])
        rows.append({
            "spec": r["spec"], "spec_label": r["spec_label"],
            "outcome": r["outcome"], "outcome_label": r["outcome_label"],
            "classification": classification,
            "reason": reason,
            "poverty_coef_per_10pp": float(r["poverty_coef_per_10pp"]),
            "se_cluster": float(r["se_cluster"]),
            "ci_lo_per_10pp": float(r["ci_lo_per_10pp"]),
            "ci_hi_per_10pp": float(r["ci_hi_per_10pp"]),
            "core_coef_per_10pp": ref,
            "difference_from_core_per_10pp": float(r["poverty_coef_per_10pp"]) - ref,
            "n": int(r["n"]), "n_counties": int(r["n_counties"]),
            "analysis_role": ANALYSIS_ROLE,
            "states_hypothesis_verdict": STATES_HYPOTHESIS_VERDICT,
        })
    return pd.DataFrame(rows)


# =============================================================
# REPORT
# =============================================================
_W = 78


def print_appendix_banner() -> None:
    print()
    print("=" * _W)
    print("  SQ3 APPENDIX — SOCIOECONOMIC DECOMPOSITION OF THE FIAR GRADIENT")
    print("  SUPPLEMENTARY · APPENDIX ONLY · NO SQ3 HYPOTHESIS VERDICT")
    print("=" * _W)
    for line in _wrap(APPENDIX_PURPOSE, 74):
        print(f"  {line}")
    print()
    for p in APPENDIX_PROHIBITIONS:
        for i, line in enumerate(_wrap(p, 70)):
            print(f"  {'*' if i == 0 else ' '} {line}")


def print_appendix_section(res: dict) -> None:
    """Sample provenance, the core decomposition, the identity diagnostic and the
    classification of everything that is not core. No verdict is stated."""
    info, ident, grad = res["info"], res["identity"], res["gradients"]
    print()
    print("-" * _W)
    print("  SAMPLE")
    print("-" * _W)
    print(f"  {os.path.basename(_EQ.FIAR_PANEL)} — {info['n_fiar_panel']:,} tracts; "
          f"{info['n_after_join']:,} after the poverty/controls join")
    print(f"    with risk block observed     : {info['n_with_risk']:,}")
    print(f"    with coverage-per-policy     : {info['n_with_coverage']:,}")

    core = grad[(grad["spec"] == DECOMP_CORE_SPEC_ID)
                & (grad["outcome_role"] == "CORE")]
    print()
    print("-" * _W)
    print(f"  CORE DECOMPOSITION — specification {DECOMP_CORE_SPEC_ID}, "
          f"county-clustered")
    print("-" * _W)
    print(f"  {'FIAR component':<14} {'outcome':<22} {'per +10 pp':>11} "
          f"{'95% CI':>22}")
    for _, r in core.iterrows():
        print(f"  {r['fiar_component']:<14} {r['outcome']:<22} "
              f"{r['poverty_coef_per_10pp']:>+11.5f} "
              f"[{r['ci_lo_per_10pp']:>+8.5f}, {r['ci_hi_per_10pp']:>+8.5f}]")
    c0 = ident[ident["spec"] == DECOMP_CORE_SPEC_ID].iloc[0]
    print(f"  n = {int(c0['n']):,} tracts across {int(c0['n_counties']):,} "
          f"county clusters")
    print()
    for line in _wrap(
            "Reading: the FIAR association is the numerator association minus "
            "the denominator association, by construction. The decomposition "
            "says which of the two the observed FIAR gradient sits with; it "
            "makes no claim that either side causes the other, and no claim "
            "about take-up.", 74):
        print(f"  {line}")

    print()
    print("-" * _W)
    print("  IDENTITY DIAGNOSTIC — beta_FIAR = beta_premium - beta_income")
    print("-" * _W)
    print(f"  (wiring check only; tolerance {IDENTITY_TOLERANCE:g})")
    for _, r in ident.iterrows():
        print(f"    {r['spec']:<12} [{r['spec_role']:<24}] n={int(r['n']):>7,}  "
              f"max |gap| = {r['max_abs_identity_gap']:.3e}  "
              f"{'OK' if r['identity_holds'] else 'FAIL'}")

    print()
    print("-" * _W)
    print("  NON-CORE COMPONENTS — classification (a04 carries the reasons)")
    print("-" * _W)
    for spec_id, spec_role in SPEC_ROLES.items():
        if spec_id == DECOMP_CORE_SPEC_ID:
            continue
        print(f"    spec {spec_id:<14} {spec_role}")
    for outcome, orole in OUTCOME_ROLES.items():
        if orole != "CORE":
            print(f"    outcome {outcome:<11} {orole}")

    print()
    print("-" * _W)
    print("  WIRING DIAGNOSTICS")
    print("-" * _W)
    eq_ = res["nri_equivalence"]
    print(f"    NRI equivalence (08 artefact vs the retired raw-CSV derivation), "
          f"on the joined live panel:")
    print(f"      n = {eq_['n_joined']:,}, max abs diff = {eq_['max_abs_diff']:.10g}")
    pe = res["nri_population_equivalence"]
    print(f"    POPULATION, same comparison: n = {pe['n_joined']:,}, "
          f"max abs diff = {pe['max_abs_diff']:.10g}, "
          f"NULL disagreements = {pe['n_null_disagreements']}")

    print()
    print("-" * _W)
    print("  HISTORICAL CONTEXT")
    print("-" * _W)
    for line in _wrap(A3_HISTORICAL_NOTE, 74):
        print(f"  {line}")
    for sentence in A3_HISTORICAL_EXPECTATIONS:
        print()
        for line in _wrap(sentence, 70):
            print(f"    {line}")


def _wrap(text: str, width: int) -> list[str]:
    """Minimal greedy wrap — this module prints fixed-width report blocks and
    does not otherwise depend on textwrap."""
    words, lines, cur = text.split(), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > width:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        lines.append(cur)
    return lines


# =============================================================
# MAIN
# =============================================================

def main(allow_dirty: bool = False, force: bool = False,
         run_mode: str = "final") -> None:
    started = time.time()
    paths = resolve_appendix_paths(run_mode)
    app_dir, log_dir = paths["appendix_dir"], paths["log_dir"]
    if run_mode == "smoke":
        print(f"  *** SMOKE RUN: every write under "
              f"{core_io.project_relative(os.path.join(BASE_DIR, _EQ.SMOKE_SUBDIR), BASE_DIR)}/. "
              f"NOT the published appendix. ***")

    git = core_io.require_clean_working_tree(
        BASE_DIR, allow_dirty, "11c_SQ3_appendix_fiar_decomposition.py")
    inputs = stage_inputs(BASE_DIR)
    declared = core_io.validate_inputs(inputs, BASE_DIR)
    stale = core_io.assert_inputs_not_stale(
        inputs, BASE_DIR, force, "11c_SQ3_appendix_fiar_decomposition.py")

    # Hash every input BEFORE any work, so "this appendix wrote no upstream file"
    # is checked at the end rather than promised in the docstring.
    input_hashes = {core_io.project_relative(i.path, BASE_DIR):
                    core_io.sha256_file(i.path)
                    for i in inputs if os.path.exists(i.path)}

    log_path = _setup_logging(log_dir)
    os.makedirs(app_dir, exist_ok=True)

    print_appendix_banner()

    du, _universe = _EQ.prepare_analysis_universe()
    log.info("Universe: %d tracts.", len(du))
    res = compute_fiar_decomposition(du)
    print_appendix_section(res)

    written: list[str] = []

    def _save(df_: pd.DataFrame, fname: str, label: str) -> None:
        p = os.path.join(app_dir, fname)
        df_.to_csv(p, index=False)
        written.append(core_io.project_relative(p, BASE_DIR))
        log.info("Saved %s (%d rows).", p, len(df_))
        print(f"  {label:<52s} {core_io.project_relative(p, BASE_DIR)}")

    print()
    print("-" * _W)
    print("  OUTPUT FILES  (appendix only)")
    print("-" * _W)
    _save(build_sample_table(res), OUT_SAMPLE, "sample definition / per-spec n")
    _save(res["gradients"], OUT_GRADIENTS, "poverty gradients, all outcomes")
    _save(res["identity"], OUT_IDENTITY, "identity beta_FIAR = beta_prem - beta_inc")
    _save(build_sensitivity_table(res), OUT_SENSITIVITY,
          "non-core rows vs the core estimate")

    app_rel = core_io.project_relative(app_dir, BASE_DIR)
    log_rel = core_io.project_relative(log_path, BASE_DIR)
    assert_appendix_only(written + [log_rel], app_rel, log_rel)

    core_row = res["identity"][
        res["identity"]["spec"] == DECOMP_CORE_SPEC_ID].iloc[0]
    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="11c_SQ3_appendix_fiar_decomposition.py",
        base_dir=BASE_DIR,
        input_paths=[i.path for i in inputs if os.path.exists(i.path)],
        outputs=sorted(written + [log_rel]),
        runtime_seconds=time.time() - started,
        git=git,
        seed=None,          # this stage draws no randomness
        stale_inputs=stale,
        extra={
            "role": ANALYSIS_ROLE,
            "purpose": APPENDIX_PURPOSE,
            "analysis_role": ANALYSIS_ROLE,
            "states_hypothesis_verdict": STATES_HYPOTHESIS_VERDICT,
            "affects_primary_hypothesis": AFFECTS_PRIMARY_HYPOTHESIS,
            "confirmatory": CONFIRMATORY,
            "causal_claim_permitted": CAUSAL_CLAIM_PERMITTED,
            "prohibitions": list(APPENDIX_PROHIBITIONS),
            "declared_inputs": declared,
            "config": {"year": YEAR, "run_mode": run_mode,
                       "core_spec": DECOMP_CORE_SPEC_ID,
                       "spec_roles": SPEC_ROLES,
                       "outcome_roles": OUTCOME_ROLES},
            "identity_diagnostic": {
                "expression": "beta_FIAR = beta_premium - beta_income",
                "tolerance": IDENTITY_TOLERANCE,
                "core_spec_max_abs_gap": float(core_row["max_abs_identity_gap"]),
                "holds_for_every_specification": bool(
                    res["identity"]["identity_holds"].all()),
                "interpretation": ("algebraic wiring check that the three "
                                   "regressions ran on one sample and one join; "
                                   "not a substantive finding"),
            },
            "nri_equivalence": res["nri_equivalence"],
            "nri_population_equivalence": res["nri_population_equivalence"],
            "history": ("This analysis was the preregistered SQ3 H6 and, from "
                        "2026-08-13, the thesis-facing H6c. The author removed "
                        "it from the primary SQ3 hypothesis structure on "
                        "2026-08-13 (docs/decisions_sq4.md, D-H6C-APPENDIX; "
                        "docs/preregistration_sq4.md, A6) and retained it here "
                        "as a supplementary decomposition. There is no H6c."),
        },
    )
    manifest_rel = core_io.write_manifest(paths["appendix_manifest"], manifest,
                                          BASE_DIR)
    print(f"  {'provenance manifest':<52s} {manifest_rel}")
    print(f"  {'detailed log':<52s} {log_rel}")

    # The appendix touched nothing upstream — checked, not claimed.
    assert_upstream_unchanged(input_hashes, BASE_DIR)
    print()
    print("  Upstream inputs re-hashed: unchanged. No primary or robustness "
          "output was written.")


if __name__ == "__main__":
    _parser = argparse.ArgumentParser(
        description="SQ3 appendix — socioeconomic decomposition of the FIAR "
                    "gradient (SUPPLEMENTARY; states no hypothesis verdict).")
    _parser.add_argument("--mode", choices=list(_EQ._VALID_RUN_MODES),
                         default="final",
                         help="run mode. 'smoke' mirrors every write under "
                              "data/processed/smoke/; it is a wiring check. "
                              "'final' (default) writes the citable appendix "
                              "paths.")
    _parser.add_argument("--allow-dirty", action="store_true",
                         help="run even though the git working tree is dirty.")
    _parser.add_argument("--force", action="store_true",
                         help="run even though a declared input is older than "
                              "something it was derived from.")
    _args = _parser.parse_args()
    ALLOW_DIRTY = _args.allow_dirty
    FORCE_STALE = _args.force
    main(allow_dirty=_args.allow_dirty, force=_args.force, run_mode=_args.mode)
