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

# The neutral provenance layer — files, hashes, git, console; nothing about SQ1.
import core_io

# --- reuse the SQ3 STATE module's shared infrastructure (by file path, since
#     "11_SQ3_statecomparison" is not a valid import identifier). Importing it also
#     transitively loads 09_SQ1_national + 10_SQ2_indicators exactly ONCE, so this
#     file's coastal/inland cuts run off the identical primitives as PART 1 and the
#     national analyses. Nothing here duplicates that machinery. ---
_SQ3 = core_io.load_sibling("11_SQ3_statecomparison.py", "_sq3_comparison")

# Shared constants / helpers / loaders pulled from the SQ3 STATE module, so the
# moved coastal/inland functions below reference the SAME names they did when they
# lived in 11_SQ3_statecomparison.py.
US_STATES_AND_DC          = _SQ3.US_STATES_AND_DC
REFERENCE_UNIVERSE_LABEL  = _SQ3.REFERENCE_UNIVERSE_LABEL
TERRITORY_STATE_FIPS      = _SQ3.TERRITORY_STATE_FIPS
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
    inputs = _SQ3.stage_inputs(base_dir)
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
            "config": {"years": list(YEARS),
                       "grouping": "coastal / inland state groups from the NRI table",
                       "sections": ["2A grouping", "2B FIAR", "2C indicators"],
                       "threshold_arm": "retired (D-E9, 2026-08-11)"},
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
