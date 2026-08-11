"""
11_SQ3_coastal_inland.PY — SQ3: COASTAL vs INLAND cut of the FIAR burden (H5, descriptive)
==========================================================================
SUBQUESTION 3, PART 2
---------------------
Does the flood-insurance affordability burden differ between COASTAL and INLAND
states (coastal = CFLD_EALT > 0 in FEMA NRI for at least one census tract),
rather than being uniform nationally?

STATUS: DESCRIPTIVE (author decision D-E2, 2026-07-30)
------------------------------------------------------
H5 — the coastal/inland cut — is DESCRIPTIVE. No confirmatory verdict machinery
is attached to it: the comparison CSVs carry a constant role="descriptive"
column, and nothing here returns a "supported"/"not supported" verdict. Read the
gaps and p-values as descriptive contrasts, not as a hypothesis test with a
pre-registered decision rule.

A note on the grouping (author decision D-E1, 2026-07-30): the coastal/inland
split is settled by the EMPIRICAL rule below, not by an intuition about which
states "feel" coastal. Great-Lakes shoreline carries coastal-flood (CFLD) EAL in
the FEMA NRI, so Illinois classifies COASTAL — measured, not assumed. The
counterpart of "coastal" here is "inland" (the term "fluvial" is not used).

This is the second geographic cut of SQ3. The FIRST cut (the FL-vs-AZ STATE
comparison, PART 1) lives in 11_SQ3_statecomparison.py.

This file imports 11_SQ3_statecomparison.py and REUSES its shared infrastructure
(constants, the FIAR / dyn-panel loaders, the coastal helpers, and the SQ1/SQ2
primitives) rather than duplicating any machinery — so the coastal/inland numbers
come off exactly the same estimators as the state cut and the national analyses.

PART 2 runs three sections, in the SAME thematic order as PART 1, so the two cuts
read in parallel:
  2A. GROUPING — the coastal-vs-inland grouping itself (which of the 50 states + DC
      are coastal vs inland). The PART 2 counterpart to PART 1's flood-risk profile
      opener: it shows HOW the analysis universe splits before any contrast.
  2B. FIAR — whether the tract-level FIAR distribution differs between coastal and
      inland states. Migrated from 07_fiar.py (Step K); the old
      13_coastal_inland_comparison.py analysis.
  2C. INDICATORS — the coastal-vs-inland contrast of the national dynamic
      coverage-erosion indicators (CER/CDI/DII/CTU), state-as-unit, reusing
      10_SQ2_indicators.py's rollup / bootstrap primitives.

PART 2B reads the SHARED FIAR tract file (09_SQ1_national.py) and re-slices it by
geography. PART 2C re-slices the harmonised dynamic-indicator panel
(dyn_panel_tract.parquet from 10_SQ2_indicators.py).

RETIRED — PART 2D, the coastal/inland Hansen threshold arm (D-E9, 2026-08-11)
----------------------------------------------------------------------------
There WAS a fourth section: the SQ2 Hansen (2000) estimator re-run once per state
group, giving an own-threshold H3 fit for coastal and for inland. It is RETIRED by
author decision D-E9, which supersedes D-2D. The reasons, in the order they matter:

  * its artefacts were produced by a superseded SQ2 method generation — before the
    D3 one-sided slope test, the D4 equal-tract migration, the D6 Hansen LR set and
    the D7/D8 method lock — so they could not be quoted beside the frozen SQ2
    chapter without contradicting it on both estimator and sample;
  * the burden threshold is reported NATIONALLY by 10_SQ2_threshold.py, and that
    analysis is final and frozen;
  * D-2D's own justification rested on a county-cluster-bootstrap argument that D4
    removed, so the decision to keep the arm no longer had the footing it was made
    on;
  * the coastal group is 31 of 51 states and reproduced the national sample rather
    than testing it independently, so the arm bought at most one new number (the
    inland fit) for by far the heaviest step in SQ3.

Nothing in 10_SQ2_threshold.py was changed by the retirement, and no group-scope
threshold result is produced by any executable path in SQ3 any more. The historical
reasoning is preserved in docs/decisions_sq3.md (D-2D, marked SUPERSEDED).

INPUT
-----
  data/processed/fiar_tract_B19013_{YEAR}.parquet      (09_SQ1_national.py) — the SHARED
                                                per-tract FIAR file
  data/processed/dyn_panel_tract.parquet        (10_SQ2_indicators.py) — the
                                                harmonised dynamic-indicator panel
  data/processed/nri_flood_index_tract.parquet  (08_NRI.py) — the canonical NRI
                                                Flood Risk Indicator per tract; the
                                                coastal/inland grouping is derived
                                                from its CFLD_EALT column

OUTPUT
------
These are RESULT tables, so under the D-RULE they live beside every other SQ3
result rather than in data/processed/. They moved there on 2026-08-11 (D-E10); the
state-comparison cut had followed the rule since 2026-08-02 and this file had not.
  PART 2A (coastal/inland grouping)
    output/tables/sq3/coastal_inland/sq3_coastal_inland_grouping.csv
  PART 2B (coastal vs inland FIAR)
    output/tables/sq3/coastal_inland/fiar_coastal_inland_comparison.csv
  PART 2C (dynamic indicators — coastal vs inland)
    output/tables/sq3/coastal_inland/dyn_coastal_inland_national.csv
  Provenance and transcript
    output/tables/sq3/coastal_inland/sq3_coastal_inland_manifest.json
    output/logs/sq3_coastal_inland.log

Run order: 07 → 08_NRI (writes the flood index) → 09 (writes fiar_tract) →
10_SQ2_indicators (writes dyn panel) → 11_SQ3_statecomparison (state) →
11_SQ3_coastal_inland (this file). 10_SQ2_threshold is NOT an input of this stage.
"""

# %%
# =============================================================
# SETUP
# =============================================================
import argparse
import sys
import os
import time

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from config import YEARS, PROCESSED_DATA_DIR

import numpy as np
import pandas as pd
# Phase 2 (D-E22, D-E29) reads POLICY-level records for the market-structure and
# premium blocks. Those are exact group-wise aggregations over ~7.7M rows, so they
# run in DuckDB against the parquet rather than loading it into pandas.
import duckdb

# The neutral provenance layer — files, hashes, git, console; nothing about SQ1.
import core_io

# --- reuse the SQ3 STATE module's shared infrastructure (by file path, since
#     "11_SQ3_statecomparison" is not a valid import identifier). Importing it also
#     transitively loads 09_SQ1_national + 10_SQ2_indicators exactly ONCE, so this
#     file's coastal/inland cuts run off the identical primitives as PART 1 and the
#     national analyses. Nothing here duplicates that machinery. ---
_SQ3 = core_io.load_sibling("11_SQ3_statecomparison.py", "_sq3_comparison")

# 07_acs_nfip_match owns the ONE definition of "in force in year Y" and the
# canonical name of the policy file. The Phase 2 policy-level blocks must use that
# definition rather than re-spelling the predicate, or a State premium median would
# silently describe a different policy universe from every other number in the
# thesis.
#
# They reach it through sq2_core.in_force_sql(), NOT by calling 07 directly. That
# wrapper asserts the returned predicate matches config.IN_FORCE_MODE before any
# query runs -- the failure it catches is silent, because a predicate that drifted
# back to the annual window would count policy TERMS here and policies-in-force
# everywhere else, and no number would look wrong.
# tests/test_in_force_single_definition.py enforces this routing.
_MATCH = core_io.load_sibling("07_acs_nfip_match.py", "_sq3_nfip_match")

# Shared constants / helpers / loaders pulled from the SQ3 STATE module, so the
# moved coastal/inland functions below reference the SAME names they did when they
# lived in 11_SQ3_statecomparison.py.
US_STATES_AND_DC          = _SQ3.US_STATES_AND_DC
REFERENCE_UNIVERSE_LABEL  = _SQ3.REFERENCE_UNIVERSE_LABEL
TERRITORY_STATE_FIPS      = _SQ3.TERRITORY_STATE_FIPS
# Phase 2 PART 2H keys the dyn panel's state rollup on FIPS, while the coastal
# grouping is keyed on the abbreviation; this is the shared crosswalk between them.
STATE_ABBR_TO_FIPS        = _SQ3.STATE_ABBR_TO_FIPS
RANDOM_SEED               = _SQ3.RANDOM_SEED
policy_weighted_quantiles = _SQ3.policy_weighted_quantiles
_coastal_states_from_nri      = _SQ3._coastal_states_from_nri
_coastal_state_fips_from_nri  = _SQ3._coastal_state_fips_from_nri
load_fiar_by_year         = _SQ3.load_fiar_by_year
_load_dyn_panel           = _SQ3._load_dyn_panel

# SQ2 dynamic-indicator primitives. Until 2026-08-02 these were re-aliased a SECOND
# time off 11_SQ3_statecomparison.py, which had itself aliased them off private
# symbols of 10_SQ2_indicators.py — so a change to an SQ2 internal reached this file
# through two hops of indirection, and the two 11er files disagreed about which of
# them owned the binding. They are now public in sq2_core and imported directly; the
# _ind_* spelling is kept at the call sites below to mark the machinery as shared
# with the national run.
import sq2_core
_ind_rollup_cache       = sq2_core.rollup_cache
_ind_cluster_boot_ci    = sq2_core.cluster_bootstrap_ci
_ind_holm_pvalues       = sq2_core.holm_pvalues
_ind_mwu_normal_approx  = sq2_core.mwu_normal_approx   # NaN-filtering; used by 2B (FIAR) and 2C (indicators)
_ind_print_comparison   = sq2_core.print_comparison
_IND_INDICATORS         = sq2_core.INDICATORS

# The 10_SQ2_indicators MODULE is still needed, for the two public run-configuration
# constants N_BOOT_GRID and RANDOM_SEED (PART 2C bootstraps at the same replicate
# count and seed as the national run). Reached through _SQ3, which already loaded it.
_IND                    = _SQ3._IND

# =============================================================
# CONSTANTS (coastal/inland outputs)
# =============================================================
# PART 2A opener (grouping) / 2B FIAR / 2C indicators
COASTAL_INLAND_GROUPING_FILENAME = "sq3_coastal_inland_grouping.csv"
FIAR_COASTAL_INLAND_FILENAME     = "fiar_coastal_inland_comparison.csv"
DYN_COASTAL_INLAND_FILENAME      = "dyn_coastal_inland_national.csv"

# D-E10 (2026-08-11): the three CSVs above are RESULTS, not intermediates, so they
# live under output/tables/ with every other question family's results. The
# state-comparison cut moved there under the D-RULE on 2026-08-02 and this file did
# not, which left output/tables/sq3/coastal_inland/ holding a manifest and no
# tables. ONE definition of the directory, used by the writers, the manifest and
# 13_figures.py's reader — the split path is exactly how the 11b input path came to
# rot, and repeating the string here would set that up again.
SQ3_RESULT_SUBDIR: str = os.path.join("output", "tables", "sq3", "coastal_inland")


def result_dir(base_dir: str) -> str:
    """Absolute path to this stage's canonical result directory (D-E10)."""
    return os.path.join(base_dir, SQ3_RESULT_SUBDIR)

# D-E2: H5 is descriptive. Every comparison CSV carries this constant so a reader
# of the artefact alone cannot mistake it for a confirmatory test result.
COASTAL_INLAND_ROLE: str = "descriptive"

# =============================================================
# PHASE 2 (D-E14 .. D-E36) — constants
# =============================================================
# GROUP LABELS. The classification varies at STATE level and is broadcast to the
# tracts and policies inside each state; it does NOT say that a given tract or
# property is physically coastal. The labels say so.
GROUP_COASTAL: str = "coastal_exposure"
GROUP_INLAND: str = "no_coastal_exposure"
GROUP_ORDER: tuple[str, str] = (GROUP_COASTAL, GROUP_INLAND)

# Phase 2 output tables, all under SQ3_RESULT_SUBDIR (D-E10).
STATE_FIAR_FILENAME              = "sq3_state_fiar.csv"
FIAR_GROUP_COMPARISON_FILENAME   = "sq3_fiar_group_comparison.csv"
INCOME_CONTEXT_FILENAME          = "sq3_income_context_2024.csv"
MARKET_STRUCTURE_FILENAME        = "sq3_market_structure_2024.csv"
STATE_INDICATOR_FILENAME         = "sq3_state_indicator_comparison.csv"
# D-E42: the per-state INPUTS to the focused comparison above, persisted. The
# comparison file holds three summary rows; this holds the 153 state values those
# rows are computed from. Two files rather than one because they are different
# shapes and answer different questions -- "what did the family conclude?" and
# "what did each state contribute?" -- and because the summary's schema is
# published and should not change to accommodate a long-format companion.
STATE_INDICATOR_VALUES_FILENAME  = "sq3_state_indicator_values.csv"
STATE_PREMIUM_FILENAME           = "sq3_state_premium_2023_2024.csv"
PREMIUM_DEVELOPMENT_FILENAME     = "sq3_premium_development.csv"

# The policy-level source for the market-structure (D-E22) and premium (D-E29)
# blocks. Named from 07's own constant so one rename reaches every reader.
NFIP_ANALYSIS_FILENAME: str = _MATCH.NFIP_ANALYSIS_FILENAME

# D-E18: 2024 is the primary FIAR year; 2023 is a stability comparison.
PRIMARY_FIAR_YEAR: int = 2024

# D-E25: the locked bootstrap for every Phase 2 group difference.
GROUP_DIFF_N_BOOT: int = 5_000
GROUP_DIFF_CI_PCT: tuple[float, float] = (2.5, 97.5)

# Role strings, written into every Phase 2 artefact so a reader of the CSV alone
# can tell a locked confirmatory test from a robustness or descriptive line.
ROLE_PRIMARY_2024: str = "confirmatory_primary_2024"
ROLE_STABILITY_2023: str = "stability_2023"
ROLE_ROBUSTNESS_WEIGHTING: str = "robustness_to_within_state_weighting"
ROLE_POOLED_DESCRIPTIVE: str = "pooled_policy_weighted_fiar_descriptive"
ROLE_DESCRIPTIVE_MARKET: str = "descriptive_market_level"
ROLE_CONFIRMATORY_FOCUSED: str = "confirmatory_focused_family"

# D-E24 / D-E26: the NEW confirmatory family, fixed prospectively. DII_building,
# DII_contents and CTU are NOT members -- they stay in the historical six-outcome
# PART 2C output (D-E26) and in the appendix (D-E27).
FOCUSED_OUTCOMES: tuple[str, str, str] = ("CER", "CDI", "DII_combined")

# D-E24: what a POSITIVE coastal-minus-inland difference means, per outcome. The
# six indicators are built upstream so that positive is adverse, so the reading is
# uniform -- but it is written out per outcome because a sign convention that lives
# only in a docstring is a sign convention that gets misquoted.
FOCUSED_SIGN_MEANING: dict[str, str] = {
    "CER":          "positive = greater policy erosion in coastal-exposure states",
    "CDI":          "positive = greater coverage decline in coastal-exposure states",
    "DII_combined": "positive = greater deductible increase in coastal-exposure states",
}

# D-E28: the premium design. Written into the artefacts and the manifest so the
# forbidden readings cannot be attached to the numbers later.
PREMIUM_DESIGN: str = "repeated_cross_section"
PREMIUM_DESIGN_NOTE: str = (
    "repeated cross-section: the 2023 and 2024 in-force snapshots are compared as "
    "distributions. NOT a within-policy change, NOT same-policy repricing, NOT an "
    "individual premium transition -- no persistent policy identifier links the two "
    "snapshots (D-E28).")

# D-E37: the premium group test is deliberately omitted by author decision.
# The artefact states this explicitly rather than leaving a silent gap.
PREMIUM_TEST_STATUS: str = "not implemented - omitted by author decision D-E37"

# =============================================================
# PROVENANCE
# =============================================================
ANALYSIS_NAME: str = ("SQ3 coastal vs inland — flood risk, FIAR, dynamic "
                      "indicators and burden threshold by state group")

# One fixed path per artefact. Opened in WRITE mode: a re-run replaces its log.
# The mode-separated smoke mirror that used to sit here went with PART 2D (D-E9):
# it existed so a reduced-bootstrap threshold wiring check could not overwrite the
# record of a citable run, and sections 2A-2C have no smoke/final distinction to
# protect. There is now exactly one place this stage writes.
LOG_PATH: str = os.path.join("output", "logs", "sq3_coastal_inland.log")
OUT_MANIFEST: str = os.path.join(SQ3_RESULT_SUBDIR, "sq3_coastal_inland_manifest.json")


class WrittenArtefacts:
    """The artefacts THIS invocation actually wrote, in write order.

    WHY THIS EXISTS. Until 2026-08-11 the manifest's output list was built by
    testing os.path.exists() against a fixed tuple of expected filenames. That
    conflates two different claims -- "this run produced X" and "X is on disk" --
    and the difference is not academic: the 2026-08-09 manifest claimed
    threshold_h3_summary_coastal_inland.csv as its own output, in a 34.6-second run
    that never executed PART 2D, because a file left behind by a run two days
    earlier still existed. A provenance record that adopts whatever it finds cannot
    support the reproducibility claim it is written to support.

    So the list is now built by RECORDING WRITES. `save()` is the only way an
    artefact enters it, and it enters only after the write returns. A section that
    is skipped, or that raises, contributes nothing -- which is the whole point.
    """

    def __init__(self, base_dir: str) -> None:
        self._base_dir = base_dir
        self._paths: list[str] = []

    def save(self, df: pd.DataFrame, path: str) -> str:
        """Write *df* to *path* and record it. Returns the project-relative path."""
        os.makedirs(os.path.dirname(path), exist_ok=True)
        df.to_csv(path, index=False)
        return self.record(path)

    def record(self, path: str) -> str:
        """Record an artefact written by other means (a log, a delegated writer)."""
        rel = core_io.project_relative(path, self._base_dir)
        if rel not in self._paths:
            self._paths.append(rel)
        return rel

    def as_list(self) -> list[str]:
        return list(self._paths)

    def __len__(self) -> int:
        return len(self._paths)

# Set from the CLI in __main__; read by main().
ALLOW_DIRTY: bool = False
FORCE_STALE: bool = False


# %%
# =============================================================
# =============================================================
# PART 2 — COASTAL vs INLAND
#   2A. Grouping: which states are coastal vs inland
#   2B. FIAR: coastal-vs-inland FIAR comparison
#   2C. Indicators: coastal-vs-inland dynamic-indicator contrast
#   2D. Threshold: Hansen burden-threshold re-run at coastal/inland scope
# =============================================================
# =============================================================

# -------------------------------------------------------------
# PART 2A — Grouping: derive and report the coastal vs inland split
# -------------------------------------------------------------

def describe_coastal_inland_grouping(proc_dir: str) -> pd.DataFrame:
    """
    PART 2A opener: the coastal-vs-inland GROUPING itself -- the organizing cut
    that the rest of PART 2 (FIAR, indicators, threshold) re-slices by. It is the
    PART 2 counterpart to PART 1's flood-risk profile opener: instead of profiling
    two named states, it derives and reports HOW the 50 states + DC split into the
    coastal and inland groups, so the reader sees the grouping before any contrast.

    A state is COASTAL if at least one of its census tracts has CFLD_EALT > 0 in the
    FEMA NRI (fully data-driven, no hardcoded lists -- the same rule as
    _coastal_states_from_nri); INLAND otherwise. Restricted to US_STATES_AND_DC
    (50 states + DC), the analysis universe.

    Parameters
    ----------
    proc_dir : str
        Absolute path to PROCESSED_DATA_DIR; must contain 08_NRI.py's
        nri_flood_index_tract.parquet.

    Returns
    -------
    pd.DataFrame
        One row per analysis state: state_abbr, group ("coastal"/"inland").
        Persisted to sq3_coastal_inland_grouping.csv.
    """
    coastal = sorted(_coastal_states_from_nri(proc_dir) & set(US_STATES_AND_DC))
    inland  = sorted(set(US_STATES_AND_DC) - set(coastal))

    print(f"\n  Coastal/inland grouping (CFLD_EALT > 0 in FEMA NRI; {REFERENCE_UNIVERSE_LABEL}):")
    print(f"    coastal ({len(coastal)}): {', '.join(coastal)}")
    print(f"    inland  ({len(inland)}): {', '.join(inland)}")

    rows = ([{"state_abbr": s, "group": "coastal"} for s in coastal]
            + [{"state_abbr": s, "group": "inland"} for s in inland])
    return pd.DataFrame(rows)


# %%
# -------------------------------------------------------------
# PART 2B — FIAR: coastal vs inland FIAR comparison
# -------------------------------------------------------------

def compute_coastal_inland_comparison(
    df_fiar_by_year: dict[int, pd.DataFrame],
    years: list[int],
    proc_dir: str,
    n_boot: int = 5_000,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """
    PART 2B (H5, DESCRIPTIVE — see D-E2): does FIAR differ between coastal and
    inland states?

    Coastal classification is derived from the FEMA NRI (CFLD_EALT > 0 in at
    least one census tract per state). Two contrasts are computed per year;
    neither carries a confirmatory verdict, and every row is stamped
    role="descriptive":
      - Mann-Whitney U (tract-level, unweighted, two-sided): overall rank shift
        (sq2_core.mwu_normal_approx — the same implementation as PART 2C)
      - Nonparametric bootstrap for the policy-weighted P50 gap (coastal minus
        inland), with 95% percentile CI and two-tailed p-value.

    Parameters
    ----------
    df_fiar_by_year : dict[int, pd.DataFrame]
        Tract-level FIAR DataFrames (fiar_tract_{year}.parquet).
    years : list[int]
        Analysis years.
    proc_dir : str
        Absolute path to PROCESSED_DATA_DIR; must contain 08_NRI.py's
        nri_flood_index_tract.parquet.
    n_boot : int
        Bootstrap replicates (default 5,000).
    seed : int
        np.random.default_rng seed.

    Returns
    -------
    pd.DataFrame
        One row per year: group sizes, PW-P50 for each group, gap, SE,
        95% CI, bootstrap p-value, Mann-Whitney U and p-value, and
        rank-biserial effect size r. Persisted to fiar_coastal_inland_comparison.csv.
    """
    coastal_states = _coastal_states_from_nri(proc_dir)
    n_coastal      = len(coastal_states)
    rng            = np.random.default_rng(seed)

    print(f"\n--- PART 2B: COASTAL vs. INLAND FIAR COMPARISON (H5, descriptive) ---")
    print(f"  Classification: CFLD_EALT > 0 in FEMA NRI ({n_coastal} coastal states)")
    print(f"  {sorted(coastal_states)}")

    rows = []
    for year in years:
        df = df_fiar_by_year[year].copy()
        df["_coastal"] = df["propertyState"].isin(coastal_states)

        coast = df[df["_coastal"]]
        inl   = df[~df["_coastal"]]

        fc = coast["FIAR_median"].to_numpy(dtype=float)
        wc = coast["n_policies"].to_numpy(dtype=float)
        fi = inl["FIAR_median"].to_numpy(dtype=float)
        wi = inl["n_policies"].to_numpy(dtype=float)

        # The PW quantile drops non-finite values internally, but the bootstrap
        # index draws, the MWU sample sizes and the reported tract counts do not
        # — so restrict everything to finite-FIAR tracts once, up front.
        mc = np.isfinite(fc)
        mi = np.isfinite(fi)
        fc, wc = fc[mc], wc[mc]
        fi, wi = fi[mi], wi[mi]

        p50c = policy_weighted_quantiles(fc, wc, [50])[0]
        p50i = policy_weighted_quantiles(fi, wi, [50])[0]
        gap  = p50c - p50i

        # Bootstrap for PW-P50 gap
        nc, ni = len(fc), len(fi)
        boot   = np.empty(n_boot)
        for b in range(n_boot):
            ic = rng.integers(nc, size=nc)
            ii = rng.integers(ni, size=ni)
            boot[b] = (
                policy_weighted_quantiles(fc[ic], wc[ic], [50])[0]
                - policy_weighted_quantiles(fi[ii], wi[ii], [50])[0]
            )
        ci_lo, ci_hi = float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))
        p_boot = min(2 * min((boot <= 0).mean(), (boot >= 0).mean()), 1.0)

        # Mann-Whitney U (tract-level, unweighted; shared sq2_core implementation)
        u_stat, p_mw = _ind_mwu_normal_approx(fc, fi)
        r_rb = 1.0 - 2.0 * u_stat / (nc * ni)

        print(f"\n  {year}: coastal n={nc:,}  inland n={ni:,}")
        print(f"    PW-P50 coastal={p50c:.4f}  inland={p50i:.4f}  gap={gap:+.4f}")
        print(f"    95%-CI [{ci_lo:.4f}, {ci_hi:.4f}]  p={p_boot:.4f}")
        print(f"    Mann-Whitney U={u_stat:.0f}  p={p_mw:.4f}  r={r_rb:+.3f}")

        rows.append({
            "year":                           year,
            "role":                           COASTAL_INLAND_ROLE,   # D-E2: H5 is descriptive
            "n_coastal_states":               n_coastal,
            "n_tracts_coastal":               nc,
            "n_tracts_inland":                ni,
            "pw_p50_coastal":                 round(p50c, 6),
            "pw_p50_inland":                  round(p50i, 6),
            "pw_p50_gap_coastal_minus_inland": round(gap,  6),
            "pw_p50_gap_se":                  round(float(boot.std()), 6),
            "pw_p50_gap_ci_lo":               round(ci_lo, 6),
            "pw_p50_gap_ci_hi":               round(ci_hi, 6),
            "pw_p50_gap_p_value":             round(float(p_boot), 6),
            "mw_u_stat":                      round(u_stat, 0),
            "mw_p_value":                     round(p_mw, 6),
            "rank_biserial_r":                round(r_rb, 4),
        })

    return pd.DataFrame(rows)


# %%
# -------------------------------------------------------------
# PART 2C — Indicators: coastal vs inland dynamic-indicator contrast
# -------------------------------------------------------------

def dyn_coastal_inland_tests(panel: pd.DataFrame, mask_cer: pd.Series, mask_cdidii: pd.Series,
                             coastal_fips: frozenset[str], n_boot: int, seed: int) -> pd.DataFrame:
    """
    Coastal vs inland STATE GROUPS on the dynamic indicators -- the group-level companion
    to 11_SQ3_statecomparison.py's dyn_fl_az_tests.

    Grouping: COASTAL = states with any positive coastal-flood EAL (CFLD) in the FEMA NRI;
    INLAND = the rest. UNIT OF ANALYSIS = STATE (deliberately, NOT county): each state's
    ratio-of-sums aggregate is ONE observation, compared by Mann-Whitney -- removing the
    within-state spatial correlation that makes a county-as-unit test anti-conservative.
    Each group's POOLED ratio-of-sums is also reported, with a state-cluster bootstrap CI.

    Caveats: states within a group still share regional exposure, and the pooled aggregate
    is dominated by the largest coastal states (FL, TX) -- read it beside the state median.
    """
    rng = np.random.default_rng(seed)
    roll = _ind_rollup_cache(panel)   # state / pooled rollups shared across indicators
    panel_states = set(panel["state_fips"].unique()) - TERRITORY_STATE_FIPS
    coastal = frozenset(coastal_fips & panel_states)
    inland = frozenset(panel_states - coastal_fips)
    rows = []
    for name, stag, samp in ([("CER", "cer", mask_cer)] +
                             [(n, "cdidii", mask_cdidii) for n in _IND_INDICATORS if n != "CER"]):
        by_state_full = roll(f"{stag}:state", samp, "state")
        by_state = by_state_full[np.isfinite(by_state_full[name].to_numpy(dtype=float))]
        for group, gfips in [("coastal", coastal), ("inland", inland)]:
            vals = by_state.loc[by_state["geo_key"].isin(gfips), name].to_numpy(dtype=float)
            pooled = roll(f"{stag}:pooled:{group}", samp & panel["state_fips"].isin(gfips), "national")
            point = float(pooled[name].iloc[0]) if len(pooled) else float("nan")
            lo, hi = _ind_cluster_boot_ci(panel[samp & panel["state_fips"].isin(gfips)],
                                          "state_fips", name, n_boot, rng)
            rows.append({
                "indicator": name, "group": group, "n_states": int(len(vals)),
                "state_median": float(np.median(vals)) if len(vals) else np.nan,
                "state_mean": float(np.mean(vals)) if len(vals) else np.nan,
                "pooled_aggregate": point, "agg_ci_lo": lo, "agg_ci_hi": hi,
            })
        cvals = by_state.loc[by_state["geo_key"].isin(coastal), name].to_numpy(dtype=float)
        ivals = by_state.loc[by_state["geo_key"].isin(inland), name].to_numpy(dtype=float)
        u, p = _ind_mwu_normal_approx(cvals, ivals)
        rows.append({"indicator": name, "group": "coastal_vs_inland_MWU",
                     "n_states": int(len(cvals) + len(ivals)), "mwu_U": u, "mwu_p": p})
    p_holm = _ind_holm_pvalues({r["indicator"]: r["mwu_p"]
                                for r in rows if r["group"] == "coastal_vs_inland_MWU"})
    for r in rows:
        if r["group"] == "coastal_vs_inland_MWU":
            r["mwu_p_holm"] = p_holm[r["indicator"]]
    out = pd.DataFrame(rows)
    out.insert(0, "role", COASTAL_INLAND_ROLE)   # D-E2: H5 is descriptive
    return out


def run_dyn_coastal_inland_tests(panel: pd.DataFrame, out_dir: str, proc_dir: str,
                                 written: "WrittenArtefacts") -> None:
    """
    PART 2C: contrast the national dynamic coverage-erosion indicators (CER/CDI/DII/CTU,
    from 10_SQ2_indicators.py) between COASTAL and INLAND state groups (state-as-unit),
    reusing SQ2's rollup / bootstrap primitives so the numbers match the national
    machinery. Reads the pre-loaded dyn panel and 08_NRI.py's per-tract flood index
    (for the coastal grouping); writes DYN_COASTAL_INLAND_FILENAME into *out_dir*.
    DESCRIPTIVE (D-E2): every row is stamped role="descriptive".

    *proc_dir* is still needed — it is where 08_NRI.py's tract index is READ from —
    and it is deliberately separate from *out_dir*, which is where the RESULT goes
    (D-E10). The early return on a missing NRI index records nothing in *written*,
    which is what keeps a skipped section out of the manifest.
    """
    mask_cer, mask_cdidii = panel["in_cer_sample"], panel["in_cdidii_sample"]
    n_boot, seed = _IND.N_BOOT_GRID, _IND.RANDOM_SEED

    print(f"\n{'=' * 70}")
    print("PART 2C — dynamic indicators (CER/CDI/DII/CTU): coastal vs inland "
          "(state-as-unit; H5, descriptive)")
    print(f"{'=' * 70}")
    nri_tract = os.path.join(proc_dir, _SQ3.NRI_TRACT_INDEX_FILENAME)
    if not os.path.exists(nri_tract):
        print(f"[PART 2C skipped] 08_NRI.py's tract index not found: {nri_tract}")
        return
    coastal_fips = _coastal_state_fips_from_nri(proc_dir)
    ci = dyn_coastal_inland_tests(panel, mask_cer, mask_cdidii, coastal_fips, n_boot, seed)
    _ind_print_comparison(ci, "group", ["coastal", "inland"], "pooled_aggregate",
                          "coastal_vs_inland_MWU", "mwu_p_holm", "coast/inland")
    rel = written.save(ci, os.path.join(out_dir, DYN_COASTAL_INLAND_FILENAME))
    print(f"\nSaved dynamic coastal/inland comparison to {rel}")


# %%
# =============================================================
# =============================================================
# PHASE 2 — the substantive blocks locked in D-E14 .. D-E36
#   2E. State FIAR       — primary (policy-weighted) + robustness (equal-tract)
#   2F. Income context   — 2024, descriptive
#   2G. Market structure — 2024, policy-level
#   2H. Focused CER / CDI / DII_combined direct differences
#   2I. Premium          — true policy-level State medians, 2023 -> 2024
# =============================================================
# =============================================================
# EVERY block below shares one design, and it is the whole point of Phase 2:
# the geographic classification varies at STATE level, so the STATE is the
# independent inferential unit. Tracts and policies are used to BUILD a state's
# value; they are never counted as independent observations of a state-level
# label. See D-E14.


def state_group_map(proc_dir: str) -> dict[str, str]:
    """{state_abbr -> coastal_exposure | no_coastal_exposure} for the 51 units.

    The primary classification is unchanged (D-E1, reaffirmed by the Phase 2 lock):
    a state joins the coastal-exposure group if at least one of its tracts carries
    CFLD_EALT > 0 in the FEMA NRI. Derived here from the same helper the rest of
    SQ3 uses, so there is one rule and not two.
    """
    coastal = set(_coastal_states_from_nri(proc_dir)) & set(US_STATES_AND_DC)
    return {s: (GROUP_COASTAL if s in coastal else GROUP_INLAND)
            for s in US_STATES_AND_DC}


def _mwu_with_effect(x: np.ndarray, y: np.ndarray) -> dict[str, float]:
    """Mann-Whitney U, its two-sided p, and the rank-biserial effect size.

    Shared by every Phase 2 group comparison so the statistic and the effect size
    are computed identically everywhere. The implementation is the project's only
    MWU (sq2_core.mwu_normal_approx); the effect size is the same rank-biserial
    transform PART 2B has always used, r = 1 - 2U/(n_x n_y).

    WHAT THE TEST IS (D-E20). Mann-Whitney U tests RANK / DISTRIBUTIONAL SEPARATION
    -- probabilistic dominance, the tendency of a draw from one group to exceed a
    draw from the other. It is NOT a test of equality of medians, and nothing that
    consumes this function may describe it as one.
    """
    x = np.asarray(x, dtype=float); y = np.asarray(y, dtype=float)
    x = x[np.isfinite(x)]; y = y[np.isfinite(y)]
    u, p = _ind_mwu_normal_approx(x, y)
    n_x, n_y = len(x), len(y)
    r = (1.0 - 2.0 * u / (n_x * n_y)) if (n_x and n_y) else float("nan")
    return {"n_coastal": n_x, "n_inland": n_y, "mwu_U": float(u),
            "mwu_p_raw": float(p), "rank_biserial_r": float(r)}


def group_median_difference_bootstrap(
    x: np.ndarray, y: np.ndarray, n_boot: int = GROUP_DIFF_N_BOOT,
    seed: int = RANDOM_SEED,
) -> dict[str, float]:
    """Percentile CI for median(x) - median(y), resampling STATES within each group.

    THE LOCKED DESIGN (D-E25). Per draw: resample the coastal states with
    replacement, resample the inland states with replacement, PRESERVE each group's
    original state count, recompute each group's median, take the difference.
    B = 5,000, percentile 95% interval.

    The resampling unit is the STATE because the group label varies at state level
    and nowhere else. Resampling the ~22,000 coastal tracts instead would treat one
    label as if it had been drawn 22,000 times and would return an interval roughly
    sqrt(22229/31) ~ 27 times too narrow. The docstring says this because the
    mistake is easy, invisible in the output, and fatal to the inference.

    Percentile, not BCa or basic: percentile at 2.5/97.5 is the only interval type
    anywhere in this repository, and Phase 2 introduces no new method (D-E25).
    """
    x = np.asarray(x, dtype=float); y = np.asarray(y, dtype=float)
    x = x[np.isfinite(x)]; y = y[np.isfinite(y)]
    n_x, n_y = len(x), len(y)
    point = float(np.median(x) - np.median(y)) if (n_x and n_y) else float("nan")
    if n_x == 0 or n_y == 0:
        return {"diff_median": point, "ci_lo": float("nan"), "ci_hi": float("nan"),
                "n_boot": 0, "boot_seed": seed}
    rng = np.random.default_rng(seed)
    boot = np.empty(n_boot, dtype=float)
    for b in range(n_boot):
        bx = x[rng.integers(n_x, size=n_x)]      # size preserved, by design
        by = y[rng.integers(n_y, size=n_y)]
        boot[b] = np.median(bx) - np.median(by)
    lo, hi = np.percentile(boot, GROUP_DIFF_CI_PCT)
    return {"diff_median": point, "ci_lo": float(lo), "ci_hi": float(hi),
            "n_boot": int(n_boot), "boot_seed": int(seed)}


def _group_values(frame: pd.DataFrame, col: str,
                  group_col: str = "group") -> tuple[np.ndarray, np.ndarray]:
    """The coastal and inland vectors of *col*, one entry per state."""
    return (frame.loc[frame[group_col] == GROUP_COASTAL, col].to_numpy(dtype=float),
            frame.loc[frame[group_col] == GROUP_INLAND, col].to_numpy(dtype=float))


# %%
# -------------------------------------------------------------
# PART 2E — State FIAR: primary (policy-weighted) and robustness (equal-tract)
# -------------------------------------------------------------

def state_fiar_summaries(df_fiar_by_year: "dict[int, pd.DataFrame]",
                         years: "list[int]", proc_dir: str) -> pd.DataFrame:
    """One FIAR value per State per year, in BOTH locked weightings.

    PRIMARY (D-E14)   state_fiar_pw_median = weightedMedian(FIAR_median, n_policies)
                      over the eligible tracts of the state -- the tract-level
                      affordability burden at the typical INSURED-POLICY location.
    ROBUSTNESS (D-E17) state_fiar_ew_median = median(FIAR_median), one vote per
                      tract -- the typical TRACT.

    The two differ only in the within-state aggregation. Both produce exactly one
    row per (state, year), which is what makes the state the inferential unit: the
    comparison downstream never sees a tract again.

    The weighted median comes from core_stats.weighted_quantiles via the module's
    existing `policy_weighted_quantiles` binding -- the project's single
    implementation, shared with SQ1. No new quantile code is written here.
    """
    grp = state_group_map(proc_dir)
    rows = []
    for year in years:
        df = df_fiar_by_year[year]
        df = df[df["propertyState"].isin(US_STATES_AND_DC)]
        for st, sub in df.groupby("propertyState", sort=True):
            f = sub["FIAR_median"].to_numpy(dtype=float)
            w = sub["n_policies"].to_numpy(dtype=float)
            # One finite-FIAR restriction for both summaries, so the primary and the
            # robustness describe the SAME tract set and any difference between them
            # is the weighting alone -- which is the only thing D-E17 varies.
            m = np.isfinite(f)
            f, w = f[m], w[m]
            if f.size == 0:
                continue
            rows.append({
                "state_abbr": st,
                "group": grp[st],
                "year": year,
                "n_tracts": int(f.size),
                "n_policies": float(np.nansum(w)),
                "state_fiar_pw_median": float(policy_weighted_quantiles(f, w, [50])[0]),
                "state_fiar_ew_median": float(np.median(f)),
            })
    out = pd.DataFrame(rows).sort_values(["year", "state_abbr"], ignore_index=True)
    return out


def _fiar_comparison_row(state_fiar: pd.DataFrame, year: int, col: str,
                         role: str, weighting: str) -> dict:
    """One comparison row: group summaries, MWU, effect size, median difference.

    The MWU and the median-difference bootstrap are BOTH reported because they
    answer different questions (D-E20): the first is a rank/dominance test, the
    second a location magnitude with an interval. They are complementary, and the
    row keeps them in separate, differently-named columns so no reader can take the
    p-value as a test of the difference.
    """
    sub = state_fiar[state_fiar["year"] == year]
    x, y = _group_values(sub, col)
    test = _mwu_with_effect(x, y)
    boot = group_median_difference_bootstrap(x, y)
    return {
        "role": role,
        "year": year,
        "fiar_statistic": col,
        "within_state_weighting": weighting,
        "inferential_unit": "state",
        "n_coastal_states": test["n_coastal"],
        "n_inland_states": test["n_inland"],
        "coastal_state_median": float(np.median(x)) if len(x) else np.nan,
        "inland_state_median": float(np.median(y)) if len(y) else np.nan,
        "coastal_state_mean": float(np.mean(x)) if len(x) else np.nan,
        "inland_state_mean": float(np.mean(y)) if len(y) else np.nan,
        "diff_state_median_coastal_minus_inland": boot["diff_median"],
        "diff_ci_lo": boot["ci_lo"],
        "diff_ci_hi": boot["ci_hi"],
        "diff_n_boot": boot["n_boot"],
        "diff_boot_seed": boot["boot_seed"],
        "mwu_U": test["mwu_U"],
        "mwu_p_raw": test["mwu_p_raw"],
        "rank_biserial_r": test["rank_biserial_r"],
        "mwu_interpretation": ("rank / distributional separation (probabilistic "
                               "dominance); NOT a test of equality of medians"),
    }


def compare_state_fiar(state_fiar: pd.DataFrame,
                       df_fiar_by_year: "dict[int, pd.DataFrame]",
                       proc_dir: str) -> pd.DataFrame:
    """The three locked FIAR comparisons plus the pooled descriptive quantity.

    Rows, in the order the decision record fixes them:
      1. PRIMARY 2024, policy-weighted state median               (D-E14, D-E18)
      2. STABILITY 2023, policy-weighted state median             (D-E18)
      3. ROBUSTNESS 2024, equal-tract state median                (D-E17)
      4. ROBUSTNESS 2023, equal-tract -- stored for completeness, NOT promoted
      5-6. POOLED policy-weighted descriptive, per year           (D-E19)

    Rows 1-4 are STATE-level: n = 31 vs 20, one observation per state, Florida and
    Rhode Island weighted identically. Rows 5-6 are a different estimand entirely --
    an insured-population quantity over all tracts -- and carry `inferential_unit =
    none (descriptive)` plus NaN in every test column, so the file cannot be read as
    though the state test were testing the pooled gap (D-E19).

    NO Holm correction is applied across these rows. There is exactly ONE
    confirmatory FIAR test (row 1); the stability, robustness and descriptive rows
    are not members of a confirmatory family (D-E18).
    """
    rows = [
        _fiar_comparison_row(state_fiar, PRIMARY_FIAR_YEAR, "state_fiar_pw_median",
                             ROLE_PRIMARY_2024, "policy-weighted (n_policies)"),
        _fiar_comparison_row(state_fiar, 2023, "state_fiar_pw_median",
                             ROLE_STABILITY_2023, "policy-weighted (n_policies)"),
        _fiar_comparison_row(state_fiar, PRIMARY_FIAR_YEAR, "state_fiar_ew_median",
                             ROLE_ROBUSTNESS_WEIGHTING, "equal-tract"),
        _fiar_comparison_row(state_fiar, 2023, "state_fiar_ew_median",
                             f"{ROLE_ROBUSTNESS_WEIGHTING}_2023_stored_not_promoted",
                             "equal-tract"),
    ]
    # The pooled insured-population quantity (D-E19). Same numbers PART 2B has
    # always reported, carried here so the two estimands sit side by side and
    # visibly differ -- but never in the same columns as the state test.
    grp = state_group_map(proc_dir)
    for year in sorted(df_fiar_by_year):
        df = df_fiar_by_year[year]
        df = df[df["propertyState"].isin(US_STATES_AND_DC)].copy()
        g = df["propertyState"].map(grp)
        pooled = {}
        for label in GROUP_ORDER:
            sel = (g == label).to_numpy()
            f = df.loc[sel, "FIAR_median"].to_numpy(dtype=float)
            w = df.loc[sel, "n_policies"].to_numpy(dtype=float)
            m = np.isfinite(f)
            pooled[label] = (float(policy_weighted_quantiles(f[m], w[m], [50])[0])
                             if m.any() else np.nan)
            pooled[f"{label}_n_tracts"] = int(m.sum())
        rows.append({
            "role": ROLE_POOLED_DESCRIPTIVE,
            "year": year,
            "fiar_statistic": "pooled_policy_weighted_p50",
            "within_state_weighting": "n/a - pooled across all tracts in the group",
            "inferential_unit": "none (descriptive)",
            "n_coastal_states": np.nan, "n_inland_states": np.nan,
            "coastal_state_median": pooled[GROUP_COASTAL],
            "inland_state_median": pooled[GROUP_INLAND],
            "coastal_state_mean": np.nan, "inland_state_mean": np.nan,
            "diff_state_median_coastal_minus_inland":
                pooled[GROUP_COASTAL] - pooled[GROUP_INLAND],
            "diff_ci_lo": np.nan, "diff_ci_hi": np.nan,
            "diff_n_boot": np.nan, "diff_boot_seed": np.nan,
            "mwu_U": np.nan, "mwu_p_raw": np.nan, "rank_biserial_r": np.nan,
            "mwu_interpretation": ("not tested here - this is the insured-population "
                                   "descriptive estimand, not the state comparison"),
            "n_tracts_coastal": pooled[f"{GROUP_COASTAL}_n_tracts"],
            "n_tracts_inland": pooled[f"{GROUP_INLAND}_n_tracts"],
        })
    return pd.DataFrame(rows)


# %%
# -------------------------------------------------------------
# PART 2F — 2024 income context (D-E21, DESCRIPTIVE ONLY)
# -------------------------------------------------------------

def income_context(df_fiar_by_year: "dict[int, pd.DataFrame]", year: int,
                   proc_dir: str) -> pd.DataFrame:
    """Equal-tract median of tract median household income, per geographic group.

        Income_tract50[g] = median( median_hh_income[i] )   over eligible tracts i in g

    DESCRIPTIVE ONLY -- no test is run, and none may be added without a separate
    decision (D-E21).

    TERMINOLOGY, which the artefact carries in its own `quantity` column: this is
    the MEDIAN TRACT MEDIAN HOUSEHOLD INCOME. It is NOT the median household income
    of coastal states. The inputs are ACS B19013 tract medians, and a median of
    tract medians cannot recover the pooled household-level median -- the
    within-tract distribution was discarded before this stage ever sees the data.
    """
    grp = state_group_map(proc_dir)
    df = df_fiar_by_year[year]
    df = df[df["propertyState"].isin(US_STATES_AND_DC)].copy()
    df["group"] = df["propertyState"].map(grp)
    rows = []
    for label in GROUP_ORDER:
        v = df.loc[df["group"] == label, "median_hh_income"].to_numpy(dtype=float)
        v = v[np.isfinite(v)]
        rows.append({
            "group": label,
            "year": year,
            "quantity": "median_tract_median_household_income",
            "source": "ACS B19013 tract median household income (median_hh_income)",
            "weighting": "equal-tract",
            "role": "descriptive",
            "n_tracts": int(v.size),
            "median_tract_median_household_income": float(np.median(v)) if v.size else np.nan,
            "q25": float(np.percentile(v, 25)) if v.size else np.nan,
            "q75": float(np.percentile(v, 75)) if v.size else np.nan,
            "note": ("median of TRACT medians; not the household-level median income "
                     "of the group (D-E21)"),
        })
    return pd.DataFrame(rows)


# %%
# -------------------------------------------------------------
# PART 2G — 2024 market structure (D-E22, D-E23)
# -------------------------------------------------------------

def _policy_state_aggregates(proc_dir: str, year: int) -> pd.DataFrame:
    """Per-state policy count and coverage sums, straight from the policy records.

    Reads nfip_sfh_analysis.parquet through DuckDB under 07's in-force predicate,
    restricted to the 51 analysis units. Territories (PR, VI, GU, MP) are excluded
    from the numerator AND the denominator, which is what makes every share in this
    block a share of the 51-unit analytical sample (D-E22).

    COVERAGE CONVENTION. Combined = building + COALESCE(contents, 0), the project's
    P3 headline (10_SQ2_indicators.COVERAGE_SCOPE = "total", _coverage_expr). A
    policy with no contents cover contributes ZERO contents dollars, not a missing
    value: not buying contents cover is a fact about the policy, not absent data.
    This is the same convention that underlies CDI, so coverage-per-policy here and
    CDI's mean coverage are the same construct.
    """
    nfip = os.path.join(proc_dir, NFIP_ANALYSIS_FILENAME).replace(os.sep, "/")
    if not os.path.exists(nfip):
        raise FileNotFoundError(
            f"required input not found: {NFIP_ANALYSIS_FILENAME}\n"
            f"  produced by : 03_nfip_filters_applied.py\n"
            f"  needed for  : the 2024 market-structure and premium blocks")
    states = ",".join("'" + s + "'" for s in US_STATES_AND_DC)
    predicate = sq2_core.in_force_sql(year, alias="p")
    con = duckdb.connect()
    try:
        con.execute("SET memory_limit='4GB'")
        return con.execute(f"""
            SELECT p.propertyState                                   AS state_abbr,
                   COUNT(*)                                          AS n_policies,
                   SUM(p.totalBuildingInsuranceCoverage)             AS building_coverage,
                   SUM(COALESCE(p.totalContentsInsuranceCoverage,0)) AS contents_coverage,
                   SUM(p.totalBuildingInsuranceCoverage
                       + COALESCE(p.totalContentsInsuranceCoverage,0))
                                                                     AS combined_coverage
            FROM read_parquet('{nfip}') p
            WHERE {predicate} AND p.propertyState IN ({states})
            GROUP BY 1 ORDER BY 1""").df()
    finally:
        con.close()


def market_structure(proc_dir: str, year: int) -> pd.DataFrame:
    """2024 market structure: state rows, then pooled and distribution group rows.

    THREE ROW KINDS, distinguished by `row_kind`, deliberately not merged (D-E23):

      state    one per state -- count, coverage, coverage per policy, shares
      pooled   one per group -- the group's TOTALS and its share of the 51-unit
               sample; this describes MARKET SIZE
      state_distribution
               one per group -- n states, median, Q25, Q75 (and mean) of the STATE
               values; this describes geographic differences independently of the
               very unequal group sizes

    Both group kinds are required because the classification produces a ~95/5 split
    by policy: a pooled total alone would present a group-size artefact as a
    geographic finding. Median and IQR lead for the count and coverage totals
    because those are strongly right-skewed; the mean is carried beside them but
    does not replace them.
    """
    agg = _policy_state_aggregates(proc_dir, year)
    grp = state_group_map(proc_dir)
    agg["group"] = agg["state_abbr"].map(grp)
    tot_pol = float(agg["n_policies"].sum())
    tot_cov = float(agg["combined_coverage"].sum())
    agg["coverage_per_policy"] = agg["combined_coverage"] / agg["n_policies"]
    agg["policy_share_pct"] = 100.0 * agg["n_policies"] / tot_pol
    agg["combined_coverage_share_pct"] = 100.0 * agg["combined_coverage"] / tot_cov

    rows = [{"row_kind": "state", "year": year, **r}
            for r in agg.to_dict("records")]

    for label in GROUP_ORDER:
        sub = agg[agg["group"] == label]
        n_pol = float(sub["n_policies"].sum())
        c_comb = float(sub["combined_coverage"].sum())
        rows.append({
            "row_kind": "pooled", "year": year, "state_abbr": "", "group": label,
            "n_states": int(len(sub)),
            "n_policies": n_pol,
            "building_coverage": float(sub["building_coverage"].sum()),
            "contents_coverage": float(sub["contents_coverage"].sum()),
            "combined_coverage": c_comb,
            "coverage_per_policy": c_comb / n_pol if n_pol else np.nan,
            "policy_share_pct": 100.0 * n_pol / tot_pol,
            "combined_coverage_share_pct": 100.0 * c_comb / tot_cov,
            "denominator": ("final analytical NFIP sample, 50 states + DC "
                            "(territories excluded)"),
        })
        for metric in ("n_policies", "combined_coverage", "coverage_per_policy"):
            v = sub[metric].to_numpy(dtype=float)
            rows.append({
                "row_kind": "state_distribution", "year": year, "state_abbr": "",
                "group": label, "metric": metric, "n_states": int(len(v)),
                "median": float(np.median(v)), "q25": float(np.percentile(v, 25)),
                "q75": float(np.percentile(v, 75)), "mean": float(np.mean(v)),
                "min": float(np.min(v)), "max": float(np.max(v)),
            })
    return pd.DataFrame(rows)


# %%
# -------------------------------------------------------------
# PART 2H — focused CER / CDI / DII_combined direct differences (D-E24 .. D-E27)
# -------------------------------------------------------------

def _assert_state_indicator_values(values: pd.DataFrame,
                                   group_by_abbr: "dict[str, str]") -> None:
    """Refuse to publish a per-state indicator artefact that is not what it claims.

    D-E42 persists the values the focused family is ALREADY computed from, so the
    artefact's whole worth is that it is exactly that set — nothing added, nothing
    dropped. These checks are what make that a verified statement rather than an
    intention. They fail loudly and are never relaxed: a missing state or a stray
    outcome means the frame is not the one the published medians came from, and a
    figure drawn from it would show a different population than the numbers beside
    it. Diagnose rather than weaken.

    The expected group split is READ OUT OF *group_by_abbr* — the same
    state_group_map() the values were labelled from — never carried as the literal
    "31 / 20". A hardcoded denominator is how the section-2.3 count came to be wrong
    before the V1 fix of 2026-08-02 (D-E4), and a check that asserts a constant
    stops testing the thing it was written for the moment the data legitimately
    move. What is pinned here is AGREEMENT between the artefact and the grouping.
    """
    n_coastal_expected = sum(1 for g in group_by_abbr.values() if g == GROUP_COASTAL)
    n_inland_expected = sum(1 for g in group_by_abbr.values() if g == GROUP_INLAND)
    got_outcomes = set(values["outcome"])
    if got_outcomes != set(FOCUSED_OUTCOMES):
        raise RuntimeError(
            f"the state-value artefact carries outcomes {sorted(got_outcomes)}, but "
            f"the focused family is exactly {list(FOCUSED_OUTCOMES)} (D-E24/D-E26). "
            f"DII_building, DII_contents and CTU belong to the historical "
            f"six-outcome PART 2C output, not here.")

    dup = values.duplicated(subset=["state_abbr", "outcome"])
    if bool(dup.any()):
        raise RuntimeError(
            f"{int(dup.sum())} duplicate state x outcome rows in the state-value "
            f"artefact: {values.loc[dup, ['state_abbr', 'outcome']].to_dict('records')}. "
            f"One state contributes exactly one observation per outcome (D-E14).")

    n_expected = len(US_STATES_AND_DC)
    for outcome, block in values.groupby("outcome", sort=False):
        if len(block) != n_expected:
            missing = sorted(set(US_STATES_AND_DC) - set(block["state_abbr"]))
            raise RuntimeError(
                f"{outcome} has {len(block)} states, expected {n_expected}. "
                f"Missing: {missing}. A state absent here is a state absent from the "
                f"published comparison; find out why before changing this check.")
        counts = block["group"].value_counts().to_dict()
        got = (counts.get(GROUP_COASTAL, 0), counts.get(GROUP_INLAND, 0))
        if got != (n_coastal_expected, n_inland_expected):
            raise RuntimeError(
                f"{outcome} splits {got[0]} coastal / {got[1]} no-coastal-exposure, "
                f"but state_group_map gives {n_coastal_expected} / "
                f"{n_inland_expected}. The grouping is D-E1's and is not changed by "
                f"this artefact; the two disagreeing means the labels were not taken "
                f"from it.")

    v = values["value"].to_numpy(dtype=float)
    if not bool(np.isfinite(v).all()):
        bad = values.loc[~np.isfinite(v), ["state_abbr", "outcome", "value"]]
        raise RuntimeError(
            f"non-finite values in the state-value artefact:\n{bad.to_string(index=False)}\n"
            f"The comparison drops non-finite values before testing, so a row here "
            f"that the comparison never saw would make the two disagree.")


def focused_indicator_comparison(panel: pd.DataFrame, mask_cer: pd.Series,
                                 mask_cdidii: pd.Series, proc_dir: str,
                                 ) -> "tuple[pd.DataFrame, pd.DataFrame]":
    """The NEW confirmatory family: CER, CDI, DII_combined at STATE level.

    Distinct from, and additional to, the historical six-outcome PART 2C output,
    which is retained unchanged with its own six-outcome Holm family (D-E26). This
    function does NOT rewrite that; it adds the prospectively locked family of
    three.

    Per outcome, using ONE ratio-of-sums value per state from SQ2's own rollup:
      * coastal and inland state medians;
      * the direct difference median(coastal) - median(inland), with a state
        resampling bootstrap CI (D-E25);
      * Mann-Whitney U with rank-biserial r;
      * Holm-adjusted p across EXACTLY {CER, CDI, DII_combined}.

    The bootstrap CI and the MWU are complementary and are never conflated: the
    interval is a magnitude for the median difference, the test is about rank
    separation (D-E20, D-E24).

    RETURNS TWO FRAMES (D-E42): the summary above, and the per-state values it is
    computed from, long by state x outcome. The second is a persistence of what the
    first already consumed -- the SAME `v` frame, per outcome, that supplies `x` and
    `y` -- so there is one source of truth and no second aggregation of the tract
    panel. Nothing about the computation changed when this was added.
    """
    group_by_abbr = state_group_map(proc_dir)
    grp_fips = {STATE_ABBR_TO_FIPS[s]: g
                for s, g in group_by_abbr.items()
                if s in STATE_ABBR_TO_FIPS}
    # The inverse of the SAME mapping the groups were built from, so the abbr a row
    # is published under and the group it is labelled with come from one dict. The
    # rollup keys on state FIPS; the abbreviation is not re-derived from anywhere
    # else and no second name table is introduced.
    abbr_by_fips = {STATE_ABBR_TO_FIPS[s]: s
                    for s in group_by_abbr
                    if s in STATE_ABBR_TO_FIPS}
    roll = _ind_rollup_cache(panel)
    rows, praw, value_frames = [], {}, []
    for name in FOCUSED_OUTCOMES:
        stag = "cer" if name == "CER" else "cdidii"
        samp = mask_cer if name == "CER" else mask_cdidii
        by_state = roll(f"{stag}:state", samp, "state")
        v = by_state[["geo_key", name]].copy()
        v["group"] = v["geo_key"].map(grp_fips)
        v = v[v["group"].notna() & np.isfinite(v[name].to_numpy(dtype=float))]
        x, y = _group_values(v, name)
        test = _mwu_with_effect(x, y)
        boot = group_median_difference_bootstrap(x, y)
        praw[name] = test["mwu_p_raw"]

        # D-E42: the exact rows `x` and `y` were just taken from, recorded for
        # publication. `v` ITSELF IS NOT REORDERED HERE, and that is not a style
        # preference: group_median_difference_bootstrap draws integer POSITIONS into
        # x and y, so permuting either vector before the bootstrap would hand the
        # same RNG stream a different sample and move a published CI. The frame is
        # copied and the copy is sorted for output, downstream of every statistic.
        value_frames.append(pd.DataFrame({
            "role": ROLE_CONFIRMATORY_FOCUSED,
            "state_abbr": v["geo_key"].map(abbr_by_fips).to_numpy(),
            "group": v["group"].to_numpy(),
            "outcome": name,
            "value": v[name].to_numpy(dtype=float),
        }))
        rows.append({
            "role": ROLE_CONFIRMATORY_FOCUSED,
            "outcome": name,
            "inferential_unit": "state",
            "n_coastal_states": test["n_coastal"],
            "n_inland_states": test["n_inland"],
            "coastal_state_median": float(np.median(x)) if len(x) else np.nan,
            "inland_state_median": float(np.median(y)) if len(y) else np.nan,
            "coastal_state_mean": float(np.mean(x)) if len(x) else np.nan,
            "inland_state_mean": float(np.mean(y)) if len(y) else np.nan,
            "diff_state_median_coastal_minus_inland": boot["diff_median"],
            "diff_ci_lo": boot["ci_lo"], "diff_ci_hi": boot["ci_hi"],
            "diff_n_boot": boot["n_boot"], "diff_boot_seed": boot["boot_seed"],
            "mwu_U": test["mwu_U"], "mwu_p_raw": test["mwu_p_raw"],
            "rank_biserial_r": test["rank_biserial_r"],
            "sign_interpretation": FOCUSED_SIGN_MEANING[name],
            "holm_family": " + ".join(FOCUSED_OUTCOMES),
            "mwu_interpretation": ("rank / distributional separation; the bootstrap "
                                   "CI is the magnitude for the median difference "
                                   "and the two are complementary, not the same test"),
        })
    holm = _ind_holm_pvalues(praw)
    for r in rows:
        r["mwu_p_holm"] = holm[r["outcome"]]

    # CANONICAL ORDER, stated once and tested: outcome in FOCUSED_OUTCOMES order
    # (CER, CDI, DII_combined -- the family's own order, not alphabetical), then
    # state_abbr alphabetically within outcome. Made explicit rather than inherited
    # from the rollup's groupby, because "whatever pandas returned" is not an order
    # a re-run can be held to and this file's bit-stability tests need one that is.
    values = pd.concat(value_frames, ignore_index=True)
    values["outcome"] = pd.Categorical(values["outcome"],
                                       categories=list(FOCUSED_OUTCOMES),
                                       ordered=True)
    values = (values.sort_values(["outcome", "state_abbr"], kind="mergesort")
                    .reset_index(drop=True))
    values["outcome"] = values["outcome"].astype(str)
    _assert_state_indicator_values(values, group_by_abbr)
    return pd.DataFrame(rows), values


# %%
# -------------------------------------------------------------
# PART 2I — premium: true policy-level State medians, 2023 -> 2024 (D-E28 .. D-E31)
# -------------------------------------------------------------

def state_premium_summaries(proc_dir: str, years: "list[int]") -> pd.DataFrame:
    """TRUE policy-level premium statistics per state and year.

    Computed directly over individual `policyCost` values with DuckDB's exact
    group-wise aggregates. `policyCost` is the project's final policy-level premium
    variable -- total household out-of-pocket cost, fees included, filtered to
    strictly positive upstream (03_nfip_filters_applied, Filter 5).

    THE PROHIBITED SHORTCUTS (D-E29), stated because the tract panel makes them
    easy: this is NOT a median of tract medians, NOT a weighted median of tract
    medians, and NOT a weighted mean of tract medians. A median of medians is not a
    median -- the tract medians have already discarded the within-tract distribution
    and no re-weighting recovers it. The policy records are the source, and
    tests/test_sq3_phase2.py constructs a skewed case where the two differ and
    asserts this function returns the true one.
    """
    nfip = os.path.join(proc_dir, NFIP_ANALYSIS_FILENAME).replace(os.sep, "/")
    if not os.path.exists(nfip):
        raise FileNotFoundError(
            f"required input not found: {NFIP_ANALYSIS_FILENAME}\n"
            f"  produced by : 03_nfip_filters_applied.py\n"
            f"  needed for  : true policy-level state premium statistics (D-E29)")
    states = ",".join("'" + s + "'" for s in US_STATES_AND_DC)
    con = duckdb.connect()
    frames = []
    try:
        con.execute("SET memory_limit='4GB'")
        for year in years:
            predicate = sq2_core.in_force_sql(year, alias="p")
            frames.append(con.execute(f"""
                SELECT p.propertyState                    AS state_abbr,
                       {year}                             AS year,
                       COUNT(*)                           AS n_policies,
                       avg(p.policyCost)                  AS mean_premium,
                       median(p.policyCost)               AS median_premium,
                       quantile_cont(p.policyCost, 0.25)  AS q25_premium,
                       quantile_cont(p.policyCost, 0.75)  AS q75_premium,
                       quantile_cont(p.policyCost, 0.90)  AS p90_premium,
                       stddev_samp(p.policyCost)          AS sd_premium
                FROM read_parquet('{nfip}') p
                WHERE {predicate} AND p.propertyState IN ({states})
                GROUP BY 1,2 ORDER BY 1""").df())
    finally:
        con.close()
    out = pd.concat(frames, ignore_index=True)
    grp = state_group_map(proc_dir)
    out.insert(1, "group", out["state_abbr"].map(grp))
    out["premium_variable"] = "policyCost"
    out["premium_basis"] = "true policy-level (individual policy records)"
    # BIT-STABILITY. DuckDB's aggregates are parallel, and floating-point addition
    # is not associative, so a sum over ~700k rows can differ in its last ULP
    # between two runs of identical code on identical data. Measured here on
    # 2026-08-11: stddev_samp returned 548.9996718307608 and 548.9996718307607 on
    # consecutive runs for DE, and the same one-ULP flutter for FL and LA. Nothing
    # else moved -- but an artefact that changes between identical runs cannot be
    # cited, which is the same standard 11_SQ3_statecomparison applies to the NRI
    # state rollup for exactly this reason.
    #
    # Rounding to 6 decimals is far below any meaningful precision for a dollar
    # premium (a millionth of a cent) and far above the jitter, so it costs nothing
    # and makes the file reproducible. It is applied to every float column rather
    # than only the one observed to move, because which aggregate flutters is an
    # accident of row count and thread scheduling, not a property worth tracking.
    for col in ("mean_premium", "median_premium", "q25_premium", "q75_premium",
                "p90_premium", "sd_premium"):
        out[col] = out[col].round(6)
    return out


def _pooled_premium(proc_dir: str, years: "list[int]") -> pd.DataFrame:
    """Pooled policy median and mean per GROUP and year (D-E22 descriptive).

    A pooled median over every policy in the group -- valid because the policy
    observations exist -- and explicitly NOT a summary of the state values. It is
    labelled `descriptive_market_level` and must never be used as a state-level
    inferential observation.
    """
    nfip = os.path.join(proc_dir, NFIP_ANALYSIS_FILENAME).replace(os.sep, "/")
    grp = state_group_map(proc_dir)
    con = duckdb.connect()
    rows = []
    try:
        con.execute("SET memory_limit='4GB'")
        for year in years:
            predicate = sq2_core.in_force_sql(year, alias="p")
            for label in GROUP_ORDER:
                sts = ",".join("'" + s + "'" for s, g in grp.items() if g == label)
                r = con.execute(f"""
                    SELECT COUNT(*) AS n_policies,
                           avg(p.policyCost) AS pooled_mean_premium,
                           median(p.policyCost) AS pooled_median_premium
                    FROM read_parquet('{nfip}') p
                    WHERE {predicate} AND p.propertyState IN ({sts})""").df().iloc[0]
                rows.append({"group": label, "year": year,
                             "n_policies": int(r["n_policies"]),
                             "pooled_mean_premium": float(r["pooled_mean_premium"]),
                             "pooled_median_premium": float(r["pooled_median_premium"])})
    finally:
        con.close()
    return pd.DataFrame(rows)


def premium_development(state_premium: pd.DataFrame, pooled: pd.DataFrame,
                        proc_dir: str, years: "list[int]") -> pd.DataFrame:
    """2023 -> 2024 premium development: state growth, group summaries, difference.

    *pooled* is passed in rather than read here (it comes from _pooled_premium),
    so this function performs NO I/O beyond the grouping lookup. That keeps the
    growth arithmetic and the group difference testable on synthetic frames without
    a 7.7M-row policy file, which is how the percentage-growth definition gets a
    closed-form test at all.

    PRIMARY statistic (D-E29): the percentage change in the state's TRUE
    policy-level MEDIAN premium,
        g_median[s] = (median[s,2024] - median[s,2023]) / median[s,2023].
    The mean version is computed beside it as SECONDARY / DESCRIPTIVE (D-E30), and
    the choice between them was fixed before the numbers existed (D-E34).

    DESIGN: repeated cross-section (D-E28). The 2023 and 2024 snapshots are
    independent draws of whoever held a policy on each 31 December; no persistent
    policy identifier links them. Every row carries PREMIUM_DESIGN_NOTE so the
    forbidden readings cannot be attached to the numbers downstream.

    THE GROUP TEST IS DELIBERATELY ABSENT (D-E37). No Mann-Whitney U, no
    rank-biserial effect size, no further rank-based coastal-vs-no-coastal test on
    premium growth. The PRIMARY inferential quantity is the coastal-exposure minus
    no-coastal-exposure difference in state median premium growth, with its
    state-level bootstrap interval (the D-E25 design), and that interval is the
    complete inference rather than a first instalment of one: the estimand is a
    magnitude, and an interval is the instrument for it. A rank test would answer a
    different question -- whether the full distribution of state growth rates
    separates -- which the research question never asked, and would add a fourth
    confirmatory test outside the Holm family of three fixed by D-E24/D-E26.

    The omitted `mwu_U`, `mwu_p_raw` and `rank_biserial_r` columns are written as
    NaN and stamped with PREMIUM_TEST_STATUS, so the artefact records the omission
    explicitly instead of leaving a silent gap. An absent column and a column that
    says why it is empty read very differently to someone holding only the CSV.
    """
    y0, y1 = min(years), max(years)
    w = state_premium.pivot(index="state_abbr", columns="year",
                            values=["median_premium", "mean_premium", "n_policies"])
    w.columns = [f"{a}_{b}" for a, b in w.columns]
    w = w.reset_index()
    grp = state_group_map(proc_dir)
    w["group"] = w["state_abbr"].map(grp)
    w["g_median"] = ((w[f"median_premium_{y1}"] - w[f"median_premium_{y0}"])
                     / w[f"median_premium_{y0}"])
    w["g_mean"] = ((w[f"mean_premium_{y1}"] - w[f"mean_premium_{y0}"])
                   / w[f"mean_premium_{y0}"])
    w["row_kind"] = "state"
    w["design"] = PREMIUM_DESIGN
    w["design_note"] = PREMIUM_DESIGN_NOTE
    w["primary_statistic"] = "g_median"
    rows = w.to_dict("records")

    # Group summaries of the STATE growth values -- state is the unit (D-E31).
    for label in GROUP_ORDER:
        sub = w[w["group"] == label]
        for metric, role in (("g_median", "primary"), ("g_mean", "secondary_descriptive")):
            v = sub[metric].to_numpy(dtype=float)
            v = v[np.isfinite(v)]
            rows.append({
                "row_kind": "group_state_distribution", "group": label,
                "metric": metric, "metric_role": role, "n_states": int(v.size),
                "median": float(np.median(v)), "mean": float(np.mean(v)),
                "q25": float(np.percentile(v, 25)), "q75": float(np.percentile(v, 75)),
                "design": PREMIUM_DESIGN,
            })

    # The direct coastal-minus-inland difference, primary statistic only.
    x, y = _group_values(w, "g_median")
    boot = group_median_difference_bootstrap(x, y)
    rows.append({
        "row_kind": "group_difference", "metric": "g_median", "metric_role": "primary",
        "n_coastal_states": int(len(x)), "n_inland_states": int(len(y)),
        "coastal_state_median": float(np.median(x)) if len(x) else np.nan,
        "inland_state_median": float(np.median(y)) if len(y) else np.nan,
        "diff_state_median_coastal_minus_inland": boot["diff_median"],
        "diff_ci_lo": boot["ci_lo"], "diff_ci_hi": boot["ci_hi"],
        "diff_n_boot": boot["n_boot"], "diff_boot_seed": boot["boot_seed"],
        "sign_interpretation": ("positive = premiums grew faster in coastal-exposure "
                                "states"),
        "mwu_U": np.nan, "mwu_p_raw": np.nan, "rank_biserial_r": np.nan,
        "group_test_status": PREMIUM_TEST_STATUS,
        "design": PREMIUM_DESIGN, "design_note": PREMIUM_DESIGN_NOTE,
    })

    # Pooled market-level descriptives and their repeated-cross-sectional change.
    for label in GROUP_ORDER:
        p0 = pooled[(pooled.group == label) & (pooled.year == y0)].iloc[0]
        p1 = pooled[(pooled.group == label) & (pooled.year == y1)].iloc[0]
        rows.append({
            "row_kind": "pooled_descriptive", "group": label,
            "metric_role": ROLE_DESCRIPTIVE_MARKET,
            "n_policies_2023": int(p0["n_policies"]),
            "n_policies_2024": int(p1["n_policies"]),
            "pooled_median_premium_2023": p0["pooled_median_premium"],
            "pooled_median_premium_2024": p1["pooled_median_premium"],
            "pooled_mean_premium_2023": p0["pooled_mean_premium"],
            "pooled_mean_premium_2024": p1["pooled_mean_premium"],
            "pooled_median_pct_change": (p1["pooled_median_premium"]
                                         / p0["pooled_median_premium"] - 1.0),
            "pooled_mean_pct_change": (p1["pooled_mean_premium"]
                                       / p0["pooled_mean_premium"] - 1.0),
            "design": PREMIUM_DESIGN, "design_note": PREMIUM_DESIGN_NOTE,
            "note": ("pooled over policies; NOT a state-level inferential "
                     "observation (D-E22)"),
        })
    return pd.DataFrame(rows)


# %%
# -------------------------------------------------------------
# PHASE 2 — console reporting
# -------------------------------------------------------------
# Rendering only. Every number shown here is already in a CSV; these exist so a
# run is readable without opening the artefacts, and so the ROLE of each line is
# visible in the transcript.

def _print_fiar_comparison(cmp_df: pd.DataFrame) -> None:
    print(f"\n  {'role':46s} {'stat':22s} {'coastal':>10s} {'inland':>10s} "
          f"{'diff':>10s} {'p':>8s} {'r':>7s}")
    print("  " + "-" * 118)
    for _, r in cmp_df.iterrows():
        p = f"{r['mwu_p_raw']:8.4f}" if np.isfinite(r.get("mwu_p_raw", np.nan)) else "     n/a"
        rr = f"{r['rank_biserial_r']:+7.3f}" if np.isfinite(r.get("rank_biserial_r", np.nan)) else "    n/a"
        print(f"  {str(r['role'])[:46]:46s} {str(r['fiar_statistic'])[:22]:22s} "
              f"{r['coastal_state_median']:10.6f} {r['inland_state_median']:10.6f} "
              f"{r['diff_state_median_coastal_minus_inland']:+10.6f} {p} {rr}")
    print("\n  The pooled rows are a DIFFERENT ESTIMAND from the state rows (D-E19):")
    print("  an insured-population quantity over all tracts, not a state comparison.")
    print("  MWU tests rank separation, not equality of medians (D-E20).")


def _print_market_structure(m: pd.DataFrame) -> None:
    pooled = m[m["row_kind"] == "pooled"]
    print(f"\n  {'group':22s} {'states':>7s} {'policies':>11s} {'share%':>8s} "
          f"{'combined coverage':>20s} {'cov share%':>11s} {'cov/policy':>12s}")
    print("  " + "-" * 96)
    for _, r in pooled.iterrows():
        print(f"  {r['group']:22s} {int(r['n_states']):>7d} {int(r['n_policies']):>11,} "
              f"{r['policy_share_pct']:>8.2f} {r['combined_coverage']:>20,.0f} "
              f"{r['combined_coverage_share_pct']:>11.2f} {r['coverage_per_policy']:>12,.0f}")
    print("\n  Shares are of the FINAL ANALYTICAL NFIP SAMPLE (50 states + DC),")
    print("  not national NFIP market shares (D-E22).")
    dist = m[m["row_kind"] == "state_distribution"]
    print(f"\n  {'group':22s} {'metric':22s} {'median':>16s} {'Q25':>16s} {'Q75':>16s}")
    print("  " + "-" * 96)
    for _, r in dist.iterrows():
        print(f"  {r['group']:22s} {r['metric']:22s} {r['median']:>16,.2f} "
              f"{r['q25']:>16,.2f} {r['q75']:>16,.2f}")


def _print_focused(f: pd.DataFrame) -> None:
    print(f"\n  {'outcome':14s} {'coastal':>10s} {'inland':>10s} {'diff':>10s} "
          f"{'95% CI':>24s} {'p raw':>8s} {'p Holm':>8s} {'r':>7s}")
    print("  " + "-" * 106)
    for _, r in f.iterrows():
        ci = f"[{r['diff_ci_lo']:+.5f}, {r['diff_ci_hi']:+.5f}]"
        print(f"  {r['outcome']:14s} {r['coastal_state_median']:10.5f} "
              f"{r['inland_state_median']:10.5f} "
              f"{r['diff_state_median_coastal_minus_inland']:+10.5f} {ci:>24s} "
              f"{r['mwu_p_raw']:8.4f} {r['mwu_p_holm']:8.4f} "
              f"{r['rank_biserial_r']:+7.3f}")
    print(f"\n  Holm family: {' + '.join(FOCUSED_OUTCOMES)} (D-E24/D-E26).")
    print("  Positive difference = the ADVERSE movement is larger in "
          "coastal-exposure states.")
    print("  Unit = STATE; the bootstrap resamples states, never tracts (D-E25).")


def _print_premium(p: pd.DataFrame) -> None:
    dist = p[p["row_kind"] == "group_state_distribution"]
    print(f"\n  {'group':22s} {'metric':10s} {'role':22s} {'states':>7s} "
          f"{'median':>9s} {'mean':>9s}")
    print("  " + "-" * 86)
    for _, r in dist.iterrows():
        print(f"  {r['group']:22s} {r['metric']:10s} {r['metric_role']:22s} "
              f"{int(r['n_states']):>7d} {100*r['median']:>8.2f}% {100*r['mean']:>8.2f}%")
    diff = p[p["row_kind"] == "group_difference"]
    for _, r in diff.iterrows():
        print(f"\n  coastal - inland, median state g_median: "
              f"{100*r['diff_state_median_coastal_minus_inland']:+.3f} pp  "
              f"95% CI [{100*r['diff_ci_lo']:+.3f}, {100*r['diff_ci_hi']:+.3f}] pp")
        print(f"  group test: {r['group_test_status']}")
    pool = p[p["row_kind"] == "pooled_descriptive"]
    for _, r in pool.iterrows():
        print(f"  pooled {r['group']:20s} median ${r['pooled_median_premium_2023']:,.0f}"
              f" -> ${r['pooled_median_premium_2024']:,.0f} "
              f"({100*r['pooled_median_pct_change']:+.2f}%)   [descriptive]")
    print("\n  DESIGN: repeated cross-section. NOT a within-policy premium change "
          "(D-E28).")


# %%
# =============================================================
# MAIN
# =============================================================

def main(allow_dirty: bool = False, force: bool = False) -> None:
    """
    SQ3 COASTAL vs INLAND comparison (PART 2). Loads the shared FIAR tract files and
    the dynamic-indicator panel (both via 11_SQ3_statecomparison.py's loaders), then runs
    three thematic sections mirroring PART 1: (2A) grouping, (2B) FIAR, (2C) dynamic
    indicators. National FIAR (09_SQ1_national.py) and the dynamic panel
    (10_SQ2_indicators.py) must already exist. The FL/AZ STATE cut (PART 1) is the
    separate 11_SQ3_statecomparison.py.

    The fourth section, the coastal/inland Hansen threshold, is RETIRED (D-E9) and
    has no execution path here; 10_SQ2_threshold.py is no longer reached from this
    stage at all.
    """
    started = time.time()
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    proc_dir = os.path.join(base_dir, PROCESSED_DATA_DIR)
    out_dir = result_dir(base_dir)
    os.makedirs(out_dir, exist_ok=True)

    # Only artefacts this invocation actually writes reach the manifest (D-E11).
    written = WrittenArtefacts(base_dir)

    # Artefacts that correspond to no commit cannot support a reproducibility
    # claim; an input superseded by something it was derived from produces
    # numbers about a sample that no longer exists. Both checked before any work.
    # The declared inputs are 11_SQ3_statecomparison's own, because this file
    # reads exactly those three through that module's loaders.
    git = core_io.require_clean_working_tree(base_dir, allow_dirty,
                                             "11_SQ3_coastal_inland.py")
    # The state module's three shared inputs, PLUS the policy-level file that the
    # Phase 2 market-structure and premium blocks read directly. Declared here
    # rather than in _SQ3.stage_inputs() because 11_SQ3_statecomparison.py and 11b
    # do not read it, and a stage should declare what it actually opens.
    inputs = _SQ3.stage_inputs(base_dir) + [
        core_io.StageInput(
            path=os.path.join(proc_dir, NFIP_ANALYSIS_FILENAME),
            produced_by="03_nfip_filters_applied.py",
            depends_on=(),
            optional=False),
    ]
    declared = core_io.validate_inputs(inputs, base_dir)
    stale = core_io.assert_inputs_not_stale(inputs, base_dir, force,
                                            "11_SQ3_coastal_inland.py")

    print("Script started.")
    df_fiar_by_year = load_fiar_by_year(proc_dir, YEARS)
    for year in YEARS:
        print(f"  {year}: loaded {len(df_fiar_by_year[year]):,} FIAR tracts")

    # The dynamic-indicator panel is loaded once for PART 2C.
    dyn_panel = _load_dyn_panel(proc_dir)

    # ==================================================================
    # PART 2 — COASTAL vs INLAND
    # ==================================================================
    print(f"\n{'=' * 70}")
    print("PART 2 — COASTAL vs INLAND")
    print(f"{'=' * 70}")

    # ------------------------------------------------------------------
    # PART 2A: Grouping — derive and report the coastal vs inland split (the
    # organizing cut, the PART 2 counterpart to PART 1A's flood-risk profile).
    # ------------------------------------------------------------------
    print(f"\n{'-' * 70}")
    print("PART 2A — grouping: coastal vs inland (CFLD_EALT > 0 in FEMA NRI)")
    print(f"{'-' * 70}")
    df_group = describe_coastal_inland_grouping(proc_dir)
    rel = written.save(df_group, os.path.join(out_dir, COASTAL_INLAND_GROUPING_FILENAME))
    print(f"\nSaved coastal/inland grouping to {rel}")

    # ------------------------------------------------------------------
    # PART 2B: FIAR — coastal vs. inland FIAR comparison
    # ------------------------------------------------------------------
    df_coastal_inland = compute_coastal_inland_comparison(
        df_fiar_by_year, YEARS, proc_dir
    )
    rel = written.save(df_coastal_inland,
                       os.path.join(out_dir, FIAR_COASTAL_INLAND_FILENAME))
    print(f"\nSaved coastal/inland comparison to {rel}")

    # ------------------------------------------------------------------
    # PART 2C: Indicators — coastal vs inland dynamic-indicator contrast
    # ------------------------------------------------------------------
    # Genuinely conditional: the dyn panel is optional and 2C is skipped without
    # it. That is exactly the case the manifest must get right — a skipped section
    # contributes no output, whatever is lying on disk from an earlier run.
    if dyn_panel is not None:
        run_dyn_coastal_inland_tests(dyn_panel, out_dir, proc_dir, written)

    # ==================================================================
    # PHASE 2 — the blocks locked in D-E14 .. D-E36
    # ==================================================================
    print(f"\n{'=' * 70}")
    print("PHASE 2 — state-level substantive blocks (D-E14 .. D-E36)")
    print(f"{'=' * 70}")

    # ---- 2E: State FIAR, primary + robustness ------------------------
    print(f"\n{'-' * 70}")
    print("PART 2E — state FIAR: policy-weighted (primary) and equal-tract "
          "(robustness)")
    print(f"{'-' * 70}")
    state_fiar = state_fiar_summaries(df_fiar_by_year, YEARS, proc_dir)
    rel = written.save(state_fiar, os.path.join(out_dir, STATE_FIAR_FILENAME))
    print(f"  {len(state_fiar)} state-year rows -> {rel}")
    fiar_cmp = compare_state_fiar(state_fiar, df_fiar_by_year, proc_dir)
    rel = written.save(fiar_cmp, os.path.join(out_dir, FIAR_GROUP_COMPARISON_FILENAME))
    _print_fiar_comparison(fiar_cmp)
    print(f"  saved -> {rel}")

    # ---- 2F: 2024 income context (descriptive) -----------------------
    print(f"\n{'-' * 70}")
    print("PART 2F — 2024 income context (descriptive)")
    print(f"{'-' * 70}")
    income = income_context(df_fiar_by_year, PRIMARY_FIAR_YEAR, proc_dir)
    for _, r in income.iterrows():
        print(f"  {r['group']:20s} n={int(r['n_tracts']):>6,}  median tract median "
              f"hh income ${r['median_tract_median_household_income']:>9,.0f}  "
              f"[Q25 ${r['q25']:,.0f} - Q75 ${r['q75']:,.0f}]")
    rel = written.save(income, os.path.join(out_dir, INCOME_CONTEXT_FILENAME))
    print(f"  saved -> {rel}")

    # ---- 2G: 2024 market structure -----------------------------------
    print(f"\n{'-' * 70}")
    print("PART 2G — 2024 market structure (policy-level, 51-unit sample)")
    print(f"{'-' * 70}")
    market = market_structure(proc_dir, PRIMARY_FIAR_YEAR)
    _print_market_structure(market)
    rel = written.save(market, os.path.join(out_dir, MARKET_STRUCTURE_FILENAME))
    print(f"  saved -> {rel}")

    # ---- 2H: focused CER / CDI / DII_combined ------------------------
    if dyn_panel is not None:
        print(f"\n{'-' * 70}")
        print("PART 2H — focused confirmatory family: CER, CDI, DII_combined")
        print(f"{'-' * 70}")
        focused, focused_values = focused_indicator_comparison(
            dyn_panel, dyn_panel["in_cer_sample"], dyn_panel["in_cdidii_sample"],
            proc_dir)
        _print_focused(focused)
        rel = written.save(focused, os.path.join(out_dir, STATE_INDICATOR_FILENAME))
        print(f"  saved -> {rel}")
        # D-E42: the per-state values the three rows above were computed from.
        rel = written.save(focused_values,
                           os.path.join(out_dir, STATE_INDICATOR_VALUES_FILENAME))
        print(f"  {len(focused_values)} state x outcome rows "
              f"({focused_values['state_abbr'].nunique()} states x "
              f"{focused_values['outcome'].nunique()} outcomes) -> {rel}")

    # ---- 2I: premium development -------------------------------------
    print(f"\n{'-' * 70}")
    print("PART 2I — premium: true policy-level state medians, 2023 -> 2024")
    print(f"{'-' * 70}")
    state_prem = state_premium_summaries(proc_dir, list(YEARS))
    rel = written.save(state_prem, os.path.join(out_dir, STATE_PREMIUM_FILENAME))
    print(f"  {len(state_prem)} state-year rows -> {rel}")
    pooled_prem = _pooled_premium(proc_dir, list(YEARS))
    prem_dev = premium_development(state_prem, pooled_prem, proc_dir, list(YEARS))
    _print_premium(prem_dev)
    rel = written.save(prem_dev, os.path.join(out_dir, PREMIUM_DEVELOPMENT_FILENAME))
    print(f"  saved -> {rel}")

    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="11_SQ3_coastal_inland.py",
        base_dir=base_dir,
        input_paths=[i.path for i in inputs if os.path.exists(i.path)],
        # WRITTEN THIS RUN, not "found on disk" — see WrittenArtefacts. The log is
        # appended because Tee opens it in __main__, before main() is entered.
        outputs=written.as_list() + [LOG_PATH.replace(os.sep, "/")],
        runtime_seconds=time.time() - started,
        git=git,
        seed=RANDOM_SEED,
        stale_inputs=stale,
        extra={
            "role": "SQ3 coastal vs inland comparison",
            "declared_inputs": declared,
            "config": {
                "years": list(YEARS),
                "grouping": "coastal / inland state groups from the NRI table",
                "sections": ["2A grouping", "2B FIAR", "2C indicators",
                             "2E state FIAR", "2F income context",
                             "2G market structure", "2H focused CER/CDI/DII",
                             "2I premium development"],
                "threshold_arm": "retired (D-E9, 2026-08-11)",
                # Phase 2: everything a reader needs to know what these numbers are
                # without opening the decision record (D-E14 .. D-E36).
                "primary_classification": (
                    "state-level: a state joins the coastal-exposure group if at "
                    "least one of its tracts has CFLD_EALT > 0 in the FEMA NRI"),
                "inferential_unit": "state",
                "fiar_primary_weighting": (
                    "policy-weighted median of tract FIAR_median within state "
                    "(state_fiar_pw_median, D-E14)"),
                "fiar_robustness_weighting": (
                    "equal-tract median of tract FIAR_median within state "
                    "(state_fiar_ew_median, D-E17)"),
                "fiar_primary_year": PRIMARY_FIAR_YEAR,
                "focused_confirmatory_family": list(FOCUSED_OUTCOMES),
                "focused_family_correction": "Holm",
                "group_difference_n_boot": GROUP_DIFF_N_BOOT,
                "group_difference_ci": "percentile 95% (2.5, 97.5)",
                "group_difference_resampling_unit": "state",
                "seed": RANDOM_SEED,
                "premium_variable": "policyCost",
                "premium_design": PREMIUM_DESIGN,
                "premium_primary_statistic": "g_median (percentage change in the "
                                             "true policy-level state median)",
                "premium_group_test": PREMIUM_TEST_STATUS,
                "market_structure_denominator": (
                    "final analytical NFIP sample, 50 states + DC; territories "
                    "excluded. NOT national NFIP market share"),
                "eal_dominance_sensitivity": "retired (D-E32)",
            },
        },
    )
    manifest_rel = core_io.write_manifest(
        os.path.join(base_dir, OUT_MANIFEST), manifest, base_dir)
    print(f"\n  Artefacts written this run: {len(written)}")
    print(f"  Manifest: {manifest_rel}")
    print(f"  Log:      {LOG_PATH.replace(os.sep, '/')}")
    print("\nDone.")


if __name__ == "__main__":
    _parser = argparse.ArgumentParser(
        description="SQ3 coastal vs inland comparison (PART 2).")
    _parser.add_argument("--allow-dirty", action="store_true",
                         help="run even though the git working tree is dirty. Outputs from "
                              "such a run correspond to no commit and must not be cited as "
                              "reproducible from one.")
    _parser.add_argument("--force", action="store_true",
                         help="run even though a declared input is older than something it "
                              "was derived from. The manifest records which.")
    # NO-RECYCLE. Both flags selected the retired PART 2D threshold arm and
    # nothing else: --threshold was the original spelling, renamed to --mode on
    # 2026-08-02, and both are now dead with the arm itself (D-E9). They are
    # rejected EXPLICITLY rather than dropped, because a flag that vanishes makes
    # argparse fail with "unrecognized arguments" — which reads like a typo and
    # sends the reader looking for the right spelling of a thing that no longer
    # exists. An error that names the decision ends the search immediately.
    for _dead, _dest in (("--mode", "_retired_mode"),
                         ("--threshold", "_retired_threshold")):
        _parser.add_argument(_dead, dest=_dest, default=None, help=argparse.SUPPRESS)
    _args = _parser.parse_args()
    if _args._retired_mode is not None or _args._retired_threshold is not None:
        _parser.error(
            "--mode / --threshold selected PART 2D, the coastal/inland group "
            "burden-threshold re-run. That arm was RETIRED on 2026-08-11 by author "
            "decision D-E9 (see docs/decisions_sq3.md); the burden threshold is "
            "reported nationally by 10_SQ2_threshold.py. This stage now runs "
            "sections 2A-2C only and takes no mode. Run it with no flag.")
    ALLOW_DIRTY = _args.allow_dirty
    FORCE_STALE = _args.force

    _base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _tee = core_io.Tee(sys.stdout, os.path.join(_base, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee                                    # type: ignore[assignment]
    try:
        main(allow_dirty=_args.allow_dirty, force=_args.force)
    finally:
        sys.stdout = _orig
        _tee.close()
