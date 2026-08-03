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
comparison, PART 1) lives in 11_SQ3_statecomparison.py. The two cuts are split across
two files so the fast STATE cut can be run WITHOUT paying for this file's heavy
PART 2D group-threshold re-run (the coastal group spans ~30 states, so 2D is
effectively a national-scale Hansen fit plus a second inland one — by far the
heaviest single step in SQ3).

This file imports 11_SQ3_statecomparison.py and REUSES its shared infrastructure
(constants, the FIAR / dyn-panel loaders, the coastal helpers, and the SQ1/SQ2
primitives) rather than duplicating any machinery — so the coastal/inland numbers
come off exactly the same estimators as the state cut and the national analyses.

PART 2 runs four sections, in the SAME thematic order as PART 1, so the two cuts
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
  2D. THRESHOLD — the SQ2 Hansen (2000) estimator re-run on the coastal and inland
      state GROUPS (one Hansen fit per group), the PART 2 counterpart to PART 1D.

PART 2B reads the SHARED FIAR tract file (09_SQ1_national.py) and re-slices it by
geography. PART 2C re-slices the harmonised dynamic-indicator panel
(dyn_panel_tract.parquet from 10_SQ2_indicators.py). PART 2D reuses the SQ2 Hansen
estimator at coastal/inland GROUP scope.

SCOPE NOTE
----------
PART 2D does NOT re-implement the Hansen estimator: it imports 10_SQ2_threshold.py
and re-runs that module's pipeline with the scope config flipped to
REPORT_SCOPES=[coastal_list, inland_list] (the module's scope machinery already
accepts a list of states as one combined-state group — _scope_mask/_scope_label).
Every output path is redirected onto a *_coastal_inland name (and figures into an
output/figures/sq3_coastal_inland/ subfolder) so the national SQ2 (and the FL/AZ)
artifacts are never overwritten.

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
  PART 2A (coastal/inland grouping)
    data/processed/sq3_coastal_inland_grouping.csv   per state: coastal / inland
  PART 2B (coastal vs inland FIAR)
    data/processed/fiar_coastal_inland_comparison.csv   PW-P50 gap + Mann-Whitney
  PART 2C (dynamic indicators — coastal vs inland)
    data/processed/dyn_coastal_inland_national.csv
  PART 2D (coastal/inland burden threshold — one own-threshold H3 fit per GROUP;
           OPT-IN via --threshold {smoke,final})
    Isolation is by DIRECTORY: the H3 pipeline writes its fixed filenames inside
    whatever out_dir it is handed, so each group gets its own subdirectory and
    nothing can collide with a national artefact.
    data/processed/sq3_coastal_inland/coastal/threshold_h3_summary.csv
    data/processed/sq3_coastal_inland/coastal/threshold_h3_{panel,bootstrap,
                                               lr_profile}_{outcome}.parquet
    data/processed/sq3_coastal_inland/inland/   ... the same set for the inland group
    data/processed/sq3_coastal_inland/threshold_h3_summary_coastal_inland.csv
                                               both groups stacked, with a `group` column
    (smoke runs write the same set under data/processed/sq3_coastal_inland/smoke/)

Run order: 07 → 08_NRI (writes the flood index) → 09 (writes fiar_tract) →
10_SQ2_indicators (writes dyn panel) → 11_SQ3 (state) → 11_SQ3_coastal_inland
(this file). PART 2D additionally reuses 10_SQ2_threshold's estimator, but reads
that module as a library rather than requiring its national run to have happened.
"""

# %%
# =============================================================
# SETUP
# =============================================================
import argparse
import sys
import os
import math
import importlib.util
import time

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from config import YEARS, PROCESSED_DATA_DIR

import numpy as np
import pandas as pd
import duckdb          # PART 2D rebuilds the SQ2 panel through 10_SQ2_threshold's Steps A-C

# The neutral provenance layer — files, hashes, git, console; nothing about SQ1.
import core_io

# --- reuse the SQ3 STATE module's shared infrastructure (importlib, since
#     "11_SQ3_statecomparison" is not a valid import identifier). Importing it also
#     transitively loads 09_SQ1_national + 10_SQ2_indicators exactly ONCE, so this
#     file's coastal/inland cuts run off the identical primitives as PART 1 and the
#     national analyses. Nothing here duplicates that machinery. ---
_SRC_DIR = os.path.dirname(os.path.abspath(__file__))


def _load_sibling(filename: str, alias: str):
    """Import a numbered sibling module by file path and return the module."""
    spec = importlib.util.spec_from_file_location(alias, os.path.join(_SRC_DIR, filename))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_SQ3 = _load_sibling("11_SQ3_statecomparison.py", "_sq3_comparison")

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
_ind_mwu_normal_approx  = sq2_core.mwu_normal_approx   # NaN-filtering variant the dynamic tests need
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
# PART 2D: the two groups' H3 summaries stacked, beside the per-group subdirectories.
THRESHOLD_COASTAL_INLAND_FILENAME = "threshold_h3_summary_coastal_inland.csv"

# D-E2: H5 is descriptive. Every comparison CSV carries this constant so a reader
# of the artefact alone cannot mistake it for a confirmatory test result.
COASTAL_INLAND_ROLE: str = "descriptive"

# =============================================================
# PROVENANCE
# =============================================================
ANALYSIS_NAME: str = ("SQ3 coastal vs inland — flood risk, FIAR, dynamic "
                      "indicators and burden threshold by state group")

# One fixed path per artefact. Opened in WRITE mode: a re-run replaces its log.
# F1b (2026-08-02): the log and the manifest are MODE-SEPARATED, following the
# 12er M-0 pattern — a smoke run mirrors every write under
# data/processed/smoke/. Before this, a smoke run of PART 2D overwrote the
# final run's log and manifest, so the provenance record of a citable run
# could be replaced by a wiring check that is explicitly not valid for
# inference. resolve_mode_paths is the single definition of where a run writes.
SMOKE_SUBDIR: str = os.path.join("data", "processed", "smoke")
LOG_PATH: str = os.path.join("output", "logs", "sq3_coastal_inland.log")
OUT_MANIFEST: str = os.path.join("output", "tables", "sq3", "coastal_inland",
                                 "sq3_coastal_inland_manifest.json")


def resolve_mode_paths(mode: str, base_dir: str) -> dict[str, str]:
    """Absolute log and manifest paths for *mode* (F1b).

    final -> exactly the paths above.
    smoke -> the same project-relative paths mirrored under
             data/processed/smoke/, so a wiring check can never overwrite the
             record of a citable run.

    *mode* is None when PART 2D is not requested at all; the run is then a
    normal final run of PARTS 2A-2C and uses the final paths.
    """
    final = {"log": os.path.join(base_dir, LOG_PATH),
             "manifest": os.path.join(base_dir, OUT_MANIFEST)}
    if mode != "smoke":
        return final
    root = os.path.join(base_dir, SMOKE_SUBDIR)
    return {k: os.path.join(root, os.path.relpath(p, base_dir))
            for k, p in final.items()}

# Every artefact this stage writes, in the intermediate directory it writes them
# to. Listed so the manifest reports what was produced rather than restating an
# expectation; the *_coastal_inland threshold artefacts are written by the
# redirected SQ2 machinery in PART 2D.
OUTPUT_FILENAMES: tuple[str, ...] = (
    COASTAL_INLAND_GROUPING_FILENAME,
    FIAR_COASTAL_INLAND_FILENAME,
    DYN_COASTAL_INLAND_FILENAME,
    os.path.join("sq3_coastal_inland", THRESHOLD_COASTAL_INLAND_FILENAME),
)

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

def _average_ranks(a: np.ndarray) -> np.ndarray:
    """
    Fractional ranks 1..n where TIED values share their MEAN rank (scipy rankdata
    method="average"). Ordinal ranks (argsort().argsort()) give tied values distinct
    consecutive ranks, which biases the Mann-Whitney U whenever ties are present.
    """
    order = a.argsort(kind="stable")
    sorted_a = a[order]
    _, inv, counts = np.unique(sorted_a, return_inverse=True, return_counts=True)
    bounds = np.concatenate([[0], np.cumsum(counts)])
    group_mean_rank = (bounds[:-1] + bounds[1:] + 1) / 2.0
    ranks = np.empty(len(a), dtype=float)
    ranks[order] = group_mean_rank[inv]
    return ranks


def _mwu_normal_approx(x: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    """
    Two-sided Mann-Whitney U statistic with normal-approximation p-value
    (tie-corrected). Returns (U, p_value). Valid for large samples. Uses average
    (mid-)ranks so both U and its variance are tie-consistent.
    """
    nx, ny   = len(x), len(y)
    combined = np.concatenate([x, y])
    ranks    = _average_ranks(combined)
    u1       = ranks[:nx].sum() - nx * (nx + 1) / 2.0
    _, tc    = np.unique(combined, return_counts=True)
    N        = nx + ny
    var_u    = (nx * ny / (N * (N - 1))) * ((N ** 3 - N) / 12.0
               - ((tc ** 3 - tc)).sum() / 12.0)
    z        = (u1 - nx * ny / 2.0) / math.sqrt(max(var_u, 1e-12))
    p_val    = 2 * (1 - 0.5 * (1 + math.erf(abs(z) / math.sqrt(2))))
    return float(u1), float(p_val)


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

        # Mann-Whitney U (tract-level, unweighted)
        u_stat, p_mw = _mwu_normal_approx(fc, fi)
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


def run_dyn_coastal_inland_tests(panel: pd.DataFrame, proc_dir: str) -> None:
    """
    PART 2C: contrast the national dynamic coverage-erosion indicators (CER/CDI/DII/CTU,
    from 10_SQ2_indicators.py) between COASTAL and INLAND state groups (state-as-unit),
    reusing SQ2's rollup / bootstrap primitives so the numbers match the national
    machinery. Reads the pre-loaded dyn panel and 08_NRI.py's per-tract flood index
    (for the coastal grouping); writes DYN_COASTAL_INLAND_FILENAME. DESCRIPTIVE
    (D-E2): every row is stamped role="descriptive".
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
    ci.to_csv(os.path.join(proc_dir, DYN_COASTAL_INLAND_FILENAME), index=False)
    print(f"\nSaved dynamic coastal/inland comparison to {DYN_COASTAL_INLAND_FILENAME}")


# %%
# -------------------------------------------------------------
# PART 2D — Threshold: coastal/inland burden-threshold re-run (Hansen 2000)
# -------------------------------------------------------------
# The PART 2 counterpart to PART 1D: the SAME SQ2 Hansen estimator, run on the
# COASTAL and INLAND state GROUPS instead of on FL/AZ single states. The module's
# scope machinery already accepts a LIST of states as one combined-state scope
# (_scope_mask/_scope_label), so REPORT_SCOPES=[coastal_list, inland_list] gives
# one Hansen fit per group. Every output path is redirected onto a *_coastal_inland
# name / subfolder so the national SQ2 (and the FL/AZ) artifacts are never touched.

# Isolation is by DIRECTORY, not by filename. The post-2026-07-24 H3 pipeline takes
# an explicit out_dir (run_h3_analysis(..., out_dir)) and writes its fixed filenames
# INSIDE it, so a per-group subdirectory gives complete separation from the national
# artefacts without renaming anything. The old _COASTAL_INLAND_THRESHOLD_REDIRECTS
# dict — a mirror of the deleted _FLAZ_OUTPUT_REDIRECTS — described the PRE-refactor
# module and is gone with it.
COASTAL_INLAND_THRESHOLD_SUBDIR: str = "sq3_coastal_inland"


def _assert_group_out_dir_is_isolated(out_dir: str, proc_dir: str, sq2) -> None:
    """
    Hard-fail BEFORE the first write if a group's output directory could collide
    with a national artefact.

    This is the specific accident PART 2D was disabled to prevent: a group-filtered
    run silently overwriting the canonical national threshold_h3_summary.csv. The
    H3 pipeline writes fixed filenames into whatever out_dir it is handed, so the
    ONLY thing standing between a coastal-only fit and the national summary is that
    out_dir differs -- which is therefore asserted, not assumed.
    """
    # The national RESULT tables moved to output/tables/sq2/ under the D-RULE
    # (2026-08-02). The guard must cover their new home as well as the old
    # intermediate directories, or a group run pointed there would overwrite the
    # canonical summary — exactly the accident this function exists to prevent.
    _base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    national_dirs = {os.path.realpath(proc_dir),
                     os.path.realpath(os.path.join(proc_dir, "smoke"))}
    national_dirs |= {os.path.realpath(sq2.resolve_out_dirs(m, _base)[k])
                      for m in ("final", "smoke")
                      for k in ("results_dir", "proc_dir")}
    if os.path.realpath(out_dir) in national_dirs:
        raise RuntimeError(
            f"PART 2D refusing to run: group out_dir {out_dir!r} resolves to a "
            f"NATIONAL output directory. Writing there would overwrite "
            f"{sq2.THRESHOLD_H3_SUMMARY_FILENAME} with a group-filtered fit."
        )
    # Belt and braces: name every file the pipeline is about to write and check
    # that none of them lands on a national path.
    national_files = {
        os.path.realpath(os.path.join(d, f))
        for d in national_dirs
        for f in (sq2.THRESHOLD_H3_SUMMARY_FILENAME, sq2.THRESHOLD_H3_HBS_FILENAME)
    }
    for outcome in sq2.H3_OUTCOMES:
        for tmpl in (sq2.THRESHOLD_H3_PANEL_TMPL, sq2.THRESHOLD_H3_BOOTSTRAP_TMPL,
                     sq2.THRESHOLD_H3_LR_PROFILE_TMPL):
            national_files |= {os.path.realpath(os.path.join(d, tmpl.format(outcome=outcome)))
                               for d in national_dirs}
    for f in (sq2.THRESHOLD_H3_SUMMARY_FILENAME, sq2.THRESHOLD_H3_HBS_FILENAME):
        if os.path.realpath(os.path.join(out_dir, f)) in national_files:
            raise RuntimeError(
                f"PART 2D refusing to run: {f} in {out_dir!r} collides with a "
                f"national artefact.")


def run_coastal_inland_threshold(proc_dir: str, mode: str = "smoke",
                                 n_boot: "int | None" = None) -> "pd.DataFrame | None":
    """
    PART 2D: re-run the SQ2 own-threshold H3 estimator on the COASTAL and INLAND
    state GROUPS -- one full Hansen fit per group (own tau_hat, 95% CI, existence
    test, H3 verdict per outcome), so the two groups can be contrasted on exactly
    the machinery used nationally in 10_SQ2_threshold.py.

    Retained by author decision D-2D (2026-07-30) when the per-STATE arm was struck
    (D-E3). The distinction is sample size: a state like AZ has ~540 tracts across
    <=15 counties, far below what a county-cluster bootstrap can support, whereas
    each GROUP spans enough counties for the same estimator to be defensible.

    Mechanism: import 10_SQ2_threshold.py, set its ANALYSIS_STATES to the group's
    state list, rebuild the panel through the module's own Steps A-C
    (build_base_panel -> assemble_outcomes -> build_controls), then call
    run_h3_analysis / build_h3_summary with out_dir pointed at
    data/processed/sq3_coastal_inland/<group>/ (smoke:
    .../sq3_coastal_inland/smoke/<group>/). Isolation is by DIRECTORY: the
    pipeline writes fixed filenames inside whatever out_dir it is given, so a
    per-group subdirectory separates these fits from the national ones completely.
    _assert_group_out_dir_is_isolated() hard-fails before the first write if that
    ever stops being true.

    READING THE RESULT. The coastal group is 31 of 51 states and contains every
    large coastal market, so its sample is close to the national one and its fit
    largely REPRODUCES the national result rather than testing it independently.
    The INLAND fit is the informative half of this contrast. The printed report
    says so explicitly, and so must any prose drawn from it.

    Inference caveats carry over from the national run unchanged -- they are
    properties of the estimator, not of the scope: the Lin (2000) caveat on the
    threshold CI, weak-identification precedence over the H3 verdict, and the
    conditional-Wald wording for the slope-change test. Each group's summary rows
    carry 10_SQ2_threshold's own weak-id flags, which is where those caveats land.

    Parameters
    ----------
    proc_dir : str
        Absolute path to PROCESSED_DATA_DIR.
    mode : str
        "smoke" (default) or "final", with 10_SQ2_threshold's own semantics --
        smoke uses SMOKE_N_BOOT draws and is NOT valid for inference. The author
        runs final (decisions_sq1.md D9).
    n_boot : int | None
        Left None so the reused module's own default for *mode* applies; --n-boot
        is never set from here.

    Returns
    -------
    pd.DataFrame | None
        The two groups' H3 summaries stacked, with a leading `group` column, or
        None if the H3 pipeline could not run.
    """
    import matplotlib
    matplotlib.use("Agg")   # headless: nothing here should try to open a window

    sq2 = _load_sibling("10_SQ2_threshold.py", "_sq2_threshold")
    n_boot = n_boot if n_boot is not None else (
        sq2.SMOKE_N_BOOT if mode == "smoke" else sq2.FINAL_N_BOOT)

    coastal = sorted(_coastal_states_from_nri(proc_dir) & set(US_STATES_AND_DC))
    inland = sorted(set(US_STATES_AND_DC) - set(coastal))
    groups = [("coastal", coastal), ("inland", inland)]

    print(f"\n{'=' * 70}")
    print(f"PART 2D — coastal/inland burden threshold (Hansen own-threshold H3, mode={mode})")
    print(f"{'=' * 70}")
    if mode == "smoke":
        print(f"  *** SMOKE MODE: {n_boot} bootstrap draws — wiring check only, NOT "
              f"valid for inference. The author runs final. ***")
    print(f"  coastal: {len(coastal)} states | inland: {len(inland)} states")
    print("  NOTE: the coastal group is 31/51 states and ~reproduces the national")
    print("        sample; the INLAND fit is the informative half of this contrast.")

    q_col, premium_col = sq2.FIAR_DEFINITION_COLS["CBO"]
    nfip_path = os.path.join(proc_dir, sq2.NFIP_ANALYSIS_FILENAME)
    saved_states = sq2.ANALYSIS_STATES
    frames: list[pd.DataFrame] = []

    # Smoke and final must never share an output path: a smoke run AFTER the
    # author's final run would overwrite citable artefacts with numbers that are
    # NOT valid for inference, distinguishable only by the run_mode column.
    # Mirrors 10_SQ2_threshold's own convention (smoke -> .../smoke/).
    threshold_root = os.path.join(proc_dir, COASTAL_INLAND_THRESHOLD_SUBDIR)
    if mode == "smoke":
        threshold_root = os.path.join(threshold_root, "smoke")

    try:
        for group, states in groups:
            out_dir = os.path.join(threshold_root, group)
            _assert_group_out_dir_is_isolated(out_dir, proc_dir, sq2)
            os.makedirs(out_dir, exist_ok=True)

            print(f"\n{'-' * 70}")
            print(f"PART 2D.{group} — {len(states)} states -> {out_dir}")
            print(f"{'-' * 70}")

            sq2.ANALYSIS_STATES = list(states)
            con = duckdb.connect()
            try:
                con.execute("SET memory_limit='3GB'")
                con.execute("SET threads=2")
                df_base, _ = sq2.build_base_panel(proc_dir)
                df, _ = sq2.assemble_outcomes(df_base, con, nfip_path)
                df = sq2.build_controls(df, proc_dir)
            finally:
                con.close()

            df["weight"] = df["n_policies"].astype(float)
            df["cluster"] = df["county5"]

            results = sq2.run_h3_analysis(df, q_col, sq2.H3_PRIMARY_SPEC,
                                          n_boot, sq2.RANDOM_SEED, out_dir)
            summary = sq2.build_h3_summary(results, mode, n_boot, sq2.RANDOM_SEED)
            summary.insert(0, "group", group)
            summary.insert(1, "n_states_in_group", len(states))
            summary.to_csv(os.path.join(out_dir, sq2.THRESHOLD_H3_SUMMARY_FILENAME),
                           index=False)
            frames.append(summary)
            print(f"  saved {sq2.THRESHOLD_H3_SUMMARY_FILENAME} ({len(summary)} rows) "
                  f"to {out_dir}")
    finally:
        sq2.ANALYSIS_STATES = saved_states   # never leave the reused module re-scoped

    if not frames:
        return None
    combined = pd.concat(frames, ignore_index=True)
    combined_path = os.path.join(threshold_root,
                                 THRESHOLD_COASTAL_INLAND_FILENAME)
    combined.to_csv(combined_path, index=False)
    print(f"\nSaved combined coastal/inland H3 summary to "
          f"{os.path.relpath(combined_path, proc_dir)}")
    _print_coastal_inland_threshold_report(combined, mode)
    return combined


# Column names in 10_SQ2_threshold's H3 summary that this report reads back.
# Verified against a produced summary rather than assumed -- the first draft
# guessed "h3_verdict" and silently rendered every verdict as "n/a".
_H3_VERDICT_COL: str = "outcome_h3_verdict"
_H3_WEAK_FLAG_COL: str = "weak_identification_flag"


def _print_coastal_inland_threshold_report(combined: pd.DataFrame, mode: str) -> None:
    """Compact side-by-side of the two groups' H3 verdicts, with the caveats that
    govern how they may be read. The weak-identification flag is shown BESIDE the
    verdict because it takes precedence over it."""
    missing = [c for c in (_H3_VERDICT_COL, _H3_WEAK_FLAG_COL) if c not in combined.columns]
    if missing:
        print(f"\n  [report] expected column(s) {missing} absent from the H3 summary — "
              f"10_SQ2_threshold's schema changed; showing tau only.")
    print(f"\n  {'outcome':<6} {'group':<8} {'tau_hat':>10}  {'weak-id':<8} verdict")
    print("  " + "-" * 86)
    for outcome in sorted(combined["outcome"].unique()):
        for _, r in combined[combined["outcome"] == outcome].iterrows():
            tau = r.get("tau_hat", float("nan"))
            tau_s = f"{tau:.5f}" if isinstance(tau, (int, float)) and np.isfinite(tau) else "n/a"
            weak = r.get(_H3_WEAK_FLAG_COL, "?")
            weak_s = ("WEAK" if bool(weak) and str(weak).lower() not in ("false", "nan", "0")
                      else "ok") if _H3_WEAK_FLAG_COL in combined.columns else "?"
            verdict = str(r.get(_H3_VERDICT_COL, "n/a"))
            print(f"  {str(outcome):<6} {str(r['group']):<8} {tau_s:>10}  {weak_s:<8} {verdict[:58]}")
    print("\n  Caveats (unchanged from the national run — they are properties of the")
    print("  estimator, not of the scope):")
    print("    - the threshold CI follows Hansen's likelihood-ratio inversion; the")
    print("      Lin (2000) caveat on its coverage applies here as nationally.")
    print("    - a weak-identification flag takes PRECEDENCE over the H3 verdict:")
    print("      read the flag first, and do not quote a tau it qualifies.")
    print("    - the slope-change test is CONDITIONAL on a threshold having been")
    print("      located; it is not a joint test of existence and direction.")
    print("    - the coastal group ~reproduces the national sample. The INLAND fit")
    print("      is the informative one; do not present coastal as independent.")
    if mode == "smoke":
        print("    - SMOKE MODE: bootstrap draws are reduced. NOT valid for inference.")


# %%
# =============================================================
# MAIN
# =============================================================

def main(allow_dirty: bool = False, force: bool = False,
         threshold_mode: "str | None" = None) -> None:
    """
    SQ3 COASTAL vs INLAND comparison (PART 2). Loads the shared FIAR tract files and
    the dynamic-indicator panel (both via 11_SQ3_statecomparison.py's loaders), then runs
    four thematic sections mirroring PART 1: (2A) grouping, (2B) FIAR, (2C) dynamic
    indicators, (2D) burden threshold. National FIAR (09_SQ1_national.py), the
    dynamic panel (10_SQ2_indicators.py) and the national threshold machinery
    (10_SQ2_threshold.py) must already exist. The FL/AZ STATE cut (PART 1) is the
    separate, faster 11_SQ3_statecomparison.py.
    """
    started = time.time()
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    proc_dir = os.path.join(base_dir, PROCESSED_DATA_DIR)
    os.makedirs(proc_dir, exist_ok=True)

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
    df_group.to_csv(os.path.join(proc_dir, COASTAL_INLAND_GROUPING_FILENAME), index=False)
    print(f"\nSaved coastal/inland grouping to {COASTAL_INLAND_GROUPING_FILENAME}")

    # ------------------------------------------------------------------
    # PART 2B: FIAR — coastal vs. inland FIAR comparison
    # ------------------------------------------------------------------
    df_coastal_inland = compute_coastal_inland_comparison(
        df_fiar_by_year, YEARS, proc_dir
    )
    coastal_path = os.path.join(proc_dir, FIAR_COASTAL_INLAND_FILENAME)
    df_coastal_inland.to_csv(coastal_path, index=False)
    print(f"\nSaved coastal/inland comparison to {FIAR_COASTAL_INLAND_FILENAME}")

    # ------------------------------------------------------------------
    # PART 2C: Indicators — coastal vs inland dynamic-indicator contrast
    # ------------------------------------------------------------------
    if dyn_panel is not None:
        run_dyn_coastal_inland_tests(dyn_panel, proc_dir)

    # ------------------------------------------------------------------
    # PART 2D: Threshold — coastal/inland burden-threshold re-run (SQ2 Hansen
    # machinery at coastal/inland GROUP scope). Heaviest step in SQ3, so it is
    # OPT-IN: the fast sections above run on their own unless --threshold is
    # given. D-2D retains this arm; D-E3 struck only the per-STATE one.
    # ------------------------------------------------------------------
    if threshold_mode is None:
        print(f"\n{'=' * 70}")
        print("PART 2D — coastal/inland burden threshold SKIPPED (not requested).")
        print("  Re-run with --threshold smoke (wiring check) or --threshold final")
        print("  (thesis-grade, author-run) to produce it.")
        print(f"{'=' * 70}")
    else:
        run_coastal_inland_threshold(proc_dir, mode=threshold_mode)

    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="11_SQ3_coastal_inland.py",
        base_dir=base_dir,
        input_paths=[i.path for i in inputs if os.path.exists(i.path)],
        outputs=[core_io.project_relative(os.path.join(proc_dir, f), base_dir)
                 for f in OUTPUT_FILENAMES
                 if os.path.exists(os.path.join(proc_dir, f))]
        + [LOG_PATH.replace(os.sep, "/")],
        runtime_seconds=time.time() - started,
        git=git,
        seed=RANDOM_SEED,
        stale_inputs=stale,
        extra={
            "role": "SQ3 coastal vs inland comparison",
            "declared_inputs": declared,
            "config": {"years": list(YEARS),
                       "grouping": "coastal / inland state groups from the NRI table"},
        },
    )
    manifest_rel = core_io.write_manifest(
        resolve_mode_paths(threshold_mode, base_dir)["manifest"], manifest,
        base_dir)
    print(f"\n  Manifest: {manifest_rel}")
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
    _parser.add_argument("--mode", choices=["smoke", "final"], default=None,
                         help="also run PART 2D, the coastal/inland group burden-threshold "
                              "re-run (the heaviest step in SQ3; omitted by default). "
                              "'smoke' is a reduced-bootstrap wiring check and is NOT valid "
                              "for inference; 'final' is thesis-grade.")
    # NO-RECYCLE: --threshold was this flag's name until 2026-08-02. It is
    # rejected EXPLICITLY rather than quietly accepted as an alias, because a
    # silently-accepted old name is how two spellings of one flag survive in
    # scripts and notes for years. argparse would otherwise abbreviate
    # --threshold to nothing useful and fail with a generic message.
    _parser.add_argument("--threshold", dest="_retired_threshold", default=None,
                         help=argparse.SUPPRESS)
    _args = _parser.parse_args()
    if _args._retired_threshold is not None:
        _parser.error(
            "--threshold was renamed to --mode on 2026-08-02, so that this "
            "stage uses the same flag name as every other stage with a "
            "smoke/final split. Use: --mode {smoke,final}")
    ALLOW_DIRTY = _args.allow_dirty
    FORCE_STALE = _args.force

    _base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _tee = core_io.Tee(sys.stdout,
                       resolve_mode_paths(_args.mode, _base)["log"])
    _orig = sys.stdout
    sys.stdout = _tee                                    # type: ignore[assignment]
    try:
        main(allow_dirty=_args.allow_dirty, force=_args.force,
             threshold_mode=_args.mode)
    finally:
        sys.stdout = _orig
        _tee.close()
