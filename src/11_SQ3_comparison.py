"""
11_SQ3_comparison.PY — SQ3: cross-geography comparison of the FIAR burden
==========================================================================
SUBQUESTION 3
-------------
Does the flood-insurance affordability burden differ SYSTEMATICALLY across
geographies — between a high-burden and a low-burden state (FL vs AZ), and
between coastal and inland states — rather than being uniform nationally?

This file is deliberately split into TWO self-contained parts:

  PART 1 — STATE COMPARISON (FL vs AZ).  Three complementary cuts:
           1A. The FL-vs-AZ rank gap and the 51-state median-rank vs FEMA-NRI-
               flood-EAL correlation (H2). "Do FL's tracts sit systematically
               higher in the national FIAR distribution than AZ's, and does a
               state's typical rank track its flood risk?" Migrated from the old
               monolithic 07_fiar.py (Step H).
           1B. The burden-THRESHOLD re-run: the SQ2 Hansen (2000) estimator from
               10_SQ2_threshold.py, run on the FL and AZ subsamples so the high-
               burden and low-burden state can be contrasted on the SAME
               machinery used nationally (one full Hansen fit per state — own
               tau_hat, CI, existence test, H3 slope verdict).
           1C. The DOSE-RESPONSE cut: 09_SQ1_national.py's FIAR x coverage-
               response gradient (CER/CDI/DII), run on the FL and AZ subsamples,
               so the burden->erosion gradient can be contrasted between the two
               states on the SAME machinery used nationally in SQ1.

  PART 2 — COASTAL vs INLAND.  Whether the tract-level FIAR distribution differs
           between coastal and inland states (coastal = CFLD_EALT > 0 in FEMA
           NRI for at least one tract). Migrated from 07_fiar.py (Step K); it is
           the old 13_coastal_inland_comparison.py analysis, folded in here as
           the second geographic cut of the same subquestion.

PARTS 1A and 2 read the SHARED FIAR tract file written by 09_SQ1_national.py and
are purely a re-slicing of it by geography. PARTS 1B and 1C reuse the SQ2/SQ1
estimators (imported from 10_SQ2_threshold.py / 09_SQ1_national.py) at FL/AZ scope.

SCOPE NOTE
----------
PART 1B does NOT re-implement the Hansen estimator: it imports 10_SQ2_threshold.py
and re-runs that module's pipeline with the scope config flipped to
REPORT_SCOPES=["FL","AZ"] / ANALYSIS_STATES=["FL","AZ"] (exactly as that file's
docstring anticipates), so the FL/AZ threshold is the identical estimator on state
subsamples, not a different method. Every output path is redirected onto a *_flaz
name (and figures into an output/figures/sq3_flaz/ subfolder) so the national SQ2
artifacts are never overwritten.

INPUT
-----
  data/processed/fiar_tract_{YEAR}.parquet      (09_SQ1_national.py) — the SHARED
                                                per-tract FIAR file (propertyState,
                                                FIAR_median, n_policies, ...)
  data/raw/NRI_Table_CensusTracts.csv           FEMA National Risk Index, Census
                                                Tract table (manual download; see
                                                08_NRI.py for the source URL)

OUTPUT
------
  PART 1A (state rank comparison, H2)
    data/processed/fiar_h2_state_rank_summary.csv   per (year, state) median
                                                    national FIAR rank + NRI EAL
    data/processed/fiar_h2_fl_az_rank_test.csv      FL-AZ rank-gap bootstrap test
    data/processed/fiar_h2_state_rank_eal_corr.csv  rank vs EAL Spearman/perm test
  PART 1B (FL/AZ threshold re-run — written by 10_SQ2_threshold.py's main() under
           redirected *_flaz names, one Hansen fit per state)
    data/processed/threshold_estimates_flaz.csv     per-state tau_hat/CI/slope
    data/processed/threshold_h2_outcome_change_flaz.csv
    data/processed/threshold_hbs_flaz.csv
    data/processed/threshold_income_tercile_interaction_flaz.csv
    data/processed/threshold_external_comparison_flaz.csv
    data/processed/threshold_lr_sequence_flaz_{outcome}.csv
    data/processed/threshold_regime_panel_flaz*.parquet
    output/figures/sq3_flaz/threshold_lr_{outcome}.png / .pdf
  PART 1C (FL/AZ dose-response — written by 09_SQ1_national.py's dose-response
           machinery under redirected *_flaz names)
    data/processed/fiar_response_gradient_flaz.csv     FL/AZ dose-response curves
    data/processed/fiar_response_association_flaz.csv  FL/AZ rank/slope/semi-elast
    output/figures/sq3_flaz/fiar_response_flaz_{outcome}_{def}.png / .pdf
  PART 2 (coastal vs inland)
    data/processed/fiar_coastal_inland_comparison.csv   PW-P50 gap + Mann-Whitney

Run order: 07 → 09 (writes fiar_tract) → 11_SQ3.
"""

# %%
# =============================================================
# SETUP
# =============================================================
import sys
import os
import math
import importlib.util

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import YEARS, PROCESSED_DATA_DIR, RAW_DATA_DIR, OUTPUT_FIGURES_DIR

import numpy as np
import pandas as pd
import duckdb

# --- reuse shared functions from the numbered sibling scripts (importlib, since
#     "09_SQ1_national" is not a valid import identifier) ---
_SRC_DIR = os.path.dirname(os.path.abspath(__file__))


def _load_sibling(filename: str, alias: str):
    """Import a numbered sibling module by file path and return the module."""
    spec = importlib.util.spec_from_file_location(alias, os.path.join(_SRC_DIR, filename))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_SQ1 = _load_sibling("09_SQ1_national.py", "_sq1_national")
policy_weighted_quantiles = _SQ1.policy_weighted_quantiles

# 10_SQ2_indicators.py computes the national dynamic coverage-erosion indicators and writes
# the harmonised tract panel (dyn_panel_tract.parquet). The FL-vs-AZ and coastal-vs-inland
# CONTRASTS of those indicators are comparisons, so they live here in SQ3 (SQ2 is national-
# only). We reuse SQ2's own rollup / bootstrap primitives so the numbers match the national
# machinery exactly (same pattern as policy_weighted_quantiles above).
_IND = _load_sibling("10_SQ2_indicators.py", "_sq2_indicators")
_ind_rollup_cache        = _IND._rollup_cache
_ind_state_county_boot   = _IND._state_county_bootstrap
_ind_cluster_boot_ci     = _IND._cluster_bootstrap_ci
_ind_holm_pvalues        = _IND._holm_pvalues
_ind_mwu_normal_approx   = _IND._mwu_normal_approx   # NaN-filtering variant the dynamic tests need
_ind_print_comparison    = _IND._print_comparison
_IND_INDICATORS          = _IND._INDICATORS

# =============================================================
# CONSTANTS
# =============================================================
RANDOM_SEED: int = 42      # [~] freely adjustable -- affects bootstrap draws, not point estimates

# The 51 standard analysis states (50 states + DC), same universe as every other
# script in this project. US territories (AS/GU/MP/PR/VI) are excluded.
US_STATES_AND_DC: list[str] = [
    "AK", "AL", "AR", "AZ", "CA", "CO", "CT", "DC", "DE", "FL", "GA", "HI", "IA",
    "ID", "IL", "IN", "KS", "KY", "LA", "MA", "MD", "ME", "MI", "MN", "MO", "MS",
    "MT", "NC", "ND", "NE", "NH", "NJ", "NM", "NV", "NY", "OH", "OK", "OR", "PA",
    "RI", "SC", "SD", "TN", "TX", "UT", "VA", "VT", "WA", "WI", "WV", "WY",
]

# Census STATEFIPS of the five US territories excluded everywhere in this project.
TERRITORY_STATE_FIPS: set[str] = {"60", "66", "69", "72", "78"}   # [-] Census definitions -- do not edit

# The project's canonical flood EAL = CFLD + IFLD + TSUN (same three hazards as
# 08_NRI.py's FLOOD_EALT; HRCN excluded for the documented storm-surge reason).
NRI_FLOOD_HAZARD_PREFIXES: list[str] = ["CFLD", "IFLD", "TSUN"]
NRI_CSV_FILENAME = "NRI_Table_CensusTracts.csv"

# Filenames (relative to PROCESSED_DATA_DIR)
FIAR_TRACT_FILENAME_TMPL = "fiar_tract_{year}.parquet"
# PART 1 (state comparison, H2)
FIAR_H2_STATE_RANK_FILENAME = "fiar_h2_state_rank_summary.csv"
FIAR_H2_FLAZ_TEST_FILENAME = "fiar_h2_fl_az_rank_test.csv"
FIAR_H2_CORR_FILENAME = "fiar_h2_state_rank_eal_corr.csv"
# PART 2 (coastal vs inland)
FIAR_COASTAL_INLAND_FILENAME = "fiar_coastal_inland_comparison.csv"


def policy_weighted_rank(fiar: np.ndarray, weights: np.ndarray) -> np.ndarray:
    """
    For each tract, its own percentile rank (0-100) within the policy-
    weighted national distribution formed by ALL valid (fiar, weights) pairs
    — the inverse of policy_weighted_quantiles(): that function answers
    "what FIAR value sits at quantile q"; this answers "what quantile does
    THIS tract's own FIAR value sit at". Uses the same midpoint-of-weight-
    interval convention, so a tract exactly at the policy-weighted P90 gets
    rank ~90 from either function. Used by PART 1 (H2) to rank every tract
    within the national distribution before summarising by state.

    Parameters
    ----------
    fiar : np.ndarray
        Per-tract FIAR_median values (or any other ratio to rank).
    weights : np.ndarray
        Per-tract policy counts (n_policies).

    Returns
    -------
    np.ndarray
        Same shape as *fiar*. NaN where fiar/weights are invalid (NaN FIAR
        or non-positive weight) — that tract is excluded from the national
        distribution it would otherwise be ranked within.
    """
    rank  = np.full(fiar.shape, np.nan, dtype=float)
    valid = np.isfinite(fiar) & np.isfinite(weights) & (weights > 0)
    v_fiar, v_w = fiar[valid], weights[valid]

    sorter   = np.argsort(v_fiar)
    w_sorted = v_w[sorter]
    cum      = np.cumsum(w_sorted)
    cum_mid  = (cum - 0.5 * w_sorted) / cum[-1]

    valid_ranks = np.empty_like(cum_mid)
    valid_ranks[sorter] = cum_mid * 100.0
    rank[valid] = valid_ranks
    return rank


# %%
# =============================================================
# =============================================================
# PART 1 — STATE COMPARISON (FL vs AZ)
#   1A. Rank gap & 51-state NRI-EAL correlation (H2)   — immediately below
#   1B. Hansen burden-threshold re-run at FL/AZ scope  — further below
# =============================================================
# =============================================================

# -------------------------------------------------------------
# PART 1A — FL vs AZ rank gap and 51-state NRI-EAL correlation (H2)
# -------------------------------------------------------------

def load_fema_nri_state_eal(raw_dir: str) -> pd.DataFrame:
    """
    PART 1 support: state-level FEMA NRI flood EAL (Expected Annual Loss),
    summed over CFLD + IFLD + TSUN — the project's canonical flood definition
    (same three hazards as 08_NRI.py). Read directly from the raw NRI Census
    Tract CSV so this script has no run-order dependency on 08_NRI.py.

    Parameters
    ----------
    raw_dir : str
        Absolute path to RAW_DATA_DIR; must contain NRI_Table_CensusTracts.csv
        — see 08_NRI.py's module docstring for the download URL
        (hazards.fema.gov is not reachable from this environment, so the
        download cannot be automated here).

    Returns
    -------
    pd.DataFrame
        One row per state (51 states + DC): state_abbr, FLOOD_EALT ($/yr,
        summed over all tracts in the state), n_tracts_nri,
        FLOOD_EALT_per_tract ($/yr per tract — a size-normalised companion
        figure, since the state TOTAL is partly just a function of how many
        tracts/how much area a state has, not flood risk per se).
    """
    nri_path = os.path.join(raw_dir, NRI_CSV_FILENAME)
    if not os.path.exists(nri_path):
        raise FileNotFoundError(
            f"{nri_path} not found — see 08_NRI.py's module docstring for the "
            f"download URL."
        )
    nri_path_sql = nri_path.replace("\\", "/")
    eal_sum_sql  = " + ".join(f"COALESCE({p}_EALT, 0)" for p in NRI_FLOOD_HAZARD_PREFIXES)

    con = duckdb.connect()
    df = con.execute(f"""
        SELECT
            STATEABBRV         AS state_abbr,
            SUM({eal_sum_sql}) AS FLOOD_EALT,
            COUNT(*)           AS n_tracts_nri
        FROM read_csv('{nri_path_sql}')
        WHERE CAST(STATEFIPS AS INTEGER) <= 56
        GROUP BY STATEABBRV
    """).df()
    con.close()

    df["FLOOD_EALT_per_tract"] = df["FLOOD_EALT"] / df["n_tracts_nri"]
    return df


def compute_state_rank_summary(
    df_fiar_by_year: dict[int, pd.DataFrame],
    years: list[int],
    df_nri: pd.DataFrame,
) -> pd.DataFrame:
    """
    PART 1: H2 point estimates. For each analysis year (independently — H2
    is explicitly not pooled across years), ranks every tract within that
    year's national policy-weighted FIAR_median distribution
    (policy_weighted_rank()), then takes the EQUAL-TRACT-WEIGHTED median of
    those ranks within each state. "FL and AZ differ in where their tracts
    fall in the national rank distribution" is a statement about the
    distribution of per-tract ranks within each state, so tracts (not
    policies) are the unit here — matching the CBO-style
    equal-tract-weighted aggregates used in 09_SQ1_national.py.

    Restricted to US_STATES_AND_DC (50 states + DC) — the same analysis-
    state universe as the rest of this project — then merged with the FEMA
    NRI flood EAL for those same states.

    Parameters
    ----------
    df_fiar_by_year : dict[int, pd.DataFrame]
        Mapping year -> tract-level FIAR DataFrame (fiar_tract_{year}.parquet);
        must include propertyState, FIAR_median, n_policies.
    years : list[int]
        Analysis years to summarise independently.
    df_nri : pd.DataFrame
        Output of load_fema_nri_state_eal().

    Returns
    -------
    pd.DataFrame
        One row per (year, state): n_tracts, median_rank, FLOOD_EALT,
        FLOOD_EALT_per_tract. Persisted to fiar_h2_state_rank_summary.csv.
    """
    rows = []
    for year in years:
        df = df_fiar_by_year[year]
        df = df[df["propertyState"].isin(US_STATES_AND_DC)].copy()
        df["fiar_rank"] = policy_weighted_rank(
            df["FIAR_median"].to_numpy(dtype=float),
            df["n_policies"].to_numpy(dtype=float),
        )
        state_summary = (
            df.groupby("propertyState")["fiar_rank"]
            .agg(median_rank="median", n_tracts="count")
            .reset_index()
            .rename(columns={"propertyState": "state_abbr"})
        )
        state_summary["year"] = year
        rows.append(state_summary)

    df_out = pd.concat(rows, ignore_index=True)
    df_out = df_out.merge(df_nri, on="state_abbr", how="left")

    missing = df_out.loc[df_out["FLOOD_EALT"].isna(), "state_abbr"].unique()
    if len(missing):
        print(f"  WARNING: no FEMA NRI flood EAL match for: {', '.join(missing)} — "
              f"excluded from the H2 state correlation.")

    return df_out


def test_fl_az_rank_gap(
    df_fiar_by_year: dict[int, pd.DataFrame],
    years: list[int],
    n_boot: int = 5_000,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """
    PART 1 significance test (H2, part 1): do FL and AZ differ systematically
    in their median national FIAR_median rank, separately in each year, beyond
    what tract-level sampling noise could produce? Two-sided test — no
    directional assumption is made about which state ranks higher.

    FL and AZ tracts are not the same units across years, so this is an
    unpaired, two-sample bootstrap: FL's tracts and AZ's tracts are resampled
    with replacement INDEPENDENTLY of each other, the median rank is recomputed
    for each state in each replicate, and the FL-minus-AZ gap is recorded
    (signed: positive means FL ranks higher nationally). Run once per year — H2
    is tested independently per year, not pooled.

    Parameters
    ----------
    df_fiar_by_year : dict[int, pd.DataFrame]
        Mapping year -> tract-level FIAR DataFrame (fiar_tract_{year}.parquet);
        must include propertyState, FIAR_median, n_policies.
    years : list[int]
        Analysis years, tested independently.
    n_boot : int
        Bootstrap replicates per year. Default 5,000.
    seed : int
        np.random.default_rng seed, for a reproducible bootstrap distribution.

    Returns
    -------
    pd.DataFrame
        One row per year: FL/AZ n_tracts and two versions of the gap test —
        (a) equal-tract-weighted median of per-tract national ranks (CBO-
        comparable; columns: median_rank_FL/AZ, gap_FL_minus_AZ, ci_lo/hi,
        p_value) and (b) policy-weighted median of the same ranks (consistent
        with how the national rank distribution itself is constructed; columns
        prefixed pw_). Persisted to fiar_h2_fl_az_rank_test.csv.
    """
    rng = np.random.default_rng(seed)
    rows = []
    for year in years:
        # Filter to the same 51-state reference universe as compute_state_rank_summary
        # so FL and AZ ranks are comparable between the two functions.
        df    = df_fiar_by_year[year]
        df    = df[df["propertyState"].isin(US_STATES_AND_DC)].copy()
        ranks = policy_weighted_rank(
            df["FIAR_median"].to_numpy(dtype=float),
            df["n_policies"].to_numpy(dtype=float),
        )
        # Equal-tract-weighted (CBO-comparable): "where does the median TRACT
        # in FL/AZ sit nationally?" — consistent with compute_state_rank_summary.
        fl_mask  = (df["propertyState"] == "FL").to_numpy() & np.isfinite(ranks)
        az_mask  = (df["propertyState"] == "AZ").to_numpy() & np.isfinite(ranks)
        fl_ranks = ranks[fl_mask]
        az_ranks = ranks[az_mask]
        fl_wts   = df["n_policies"].to_numpy(dtype=float)[fl_mask]
        az_wts   = df["n_policies"].to_numpy(dtype=float)[az_mask]

        # Equal-tract-weighted gap and bootstrap
        gap_point = float(np.median(fl_ranks) - np.median(az_ranks))
        boot_gap  = np.empty(n_boot)
        for b in range(n_boot):
            fl_draw = rng.choice(fl_ranks, size=len(fl_ranks), replace=True)
            az_draw = rng.choice(az_ranks, size=len(az_ranks), replace=True)
            boot_gap[b] = np.median(fl_draw) - np.median(az_draw)

        lo, hi = np.percentile(boot_gap, [2.5, 97.5])
        p_val  = min(2 * min((boot_gap <= 0).mean(), (boot_gap >= 0).mean()), 1.0)

        # Policy-weighted gap: "where does the median POLICY in FL/AZ sit
        # nationally?" — consistent with how policy_weighted_rank() builds the
        # national distribution; gives less weight to low-policy rescued tracts.
        pw_fl_med = policy_weighted_quantiles(fl_ranks, fl_wts, [50])[0]
        pw_az_med = policy_weighted_quantiles(az_ranks, az_wts, [50])[0]
        pw_gap_point = float(pw_fl_med - pw_az_med)
        pw_boot_gap  = np.empty(n_boot)
        rng2 = np.random.default_rng(seed + 1)  # separate seed so pw bootstrap is reproducible
        for b in range(n_boot):
            fl_idx = rng2.integers(0, len(fl_ranks), size=len(fl_ranks))
            az_idx = rng2.integers(0, len(az_ranks), size=len(az_ranks))
            pw_boot_gap[b] = (
                policy_weighted_quantiles(fl_ranks[fl_idx], fl_wts[fl_idx], [50])[0]
                - policy_weighted_quantiles(az_ranks[az_idx], az_wts[az_idx], [50])[0]
            )
        pw_lo, pw_hi = np.percentile(pw_boot_gap, [2.5, 97.5])
        pw_p_val     = min(2 * min((pw_boot_gap <= 0).mean(), (pw_boot_gap >= 0).mean()), 1.0)

        rows.append({
            "year":               year,
            "n_tracts_FL":        len(fl_ranks),
            "n_tracts_AZ":        len(az_ranks),
            # equal-tract-weighted (CBO-comparable)
            "median_rank_FL":     round(float(np.median(fl_ranks)), 2),
            "median_rank_AZ":     round(float(np.median(az_ranks)), 2),
            "gap_FL_minus_AZ":    round(gap_point, 2),
            "se_gap":             round(float(np.std(boot_gap)), 2),
            "ci_lo":              round(float(lo), 2),
            "ci_hi":              round(float(hi), 2),
            "p_value":            round(float(p_val), 4),
            # policy-weighted (consistent with national rank construction)
            "pw_median_rank_FL":  round(float(pw_fl_med), 2),
            "pw_median_rank_AZ":  round(float(pw_az_med), 2),
            "pw_gap_FL_minus_AZ": round(pw_gap_point, 2),
            "pw_se_gap":          round(float(np.std(pw_boot_gap)), 2),
            "pw_ci_lo":           round(float(pw_lo), 2),
            "pw_ci_hi":           round(float(pw_hi), 2),
            "pw_p_value":         round(float(pw_p_val), 4),
        })
        print(f"  [{year}] equal-tract-weighted:  "
              f"FL rank={np.median(fl_ranks):.1f}  AZ rank={np.median(az_ranks):.1f}  "
              f"gap={gap_point:+.2f} [{lo:+.2f},{hi:+.2f}] p={p_val:.4f}")
        print(f"  [{year}] policy-weighted:        "
              f"FL rank={pw_fl_med:.1f}  AZ rank={pw_az_med:.1f}  "
              f"gap={pw_gap_point:+.2f} [{pw_lo:+.2f},{pw_hi:+.2f}] p={pw_p_val:.4f}")

    return pd.DataFrame(rows)


def test_state_rank_eal_correlation(
    df_state_rank_summary: pd.DataFrame,
    years: list[int],
    eal_col: str = "FLOOD_EALT",
    n_perm: int = 5_000,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """
    PART 1 significance test (H2, part 2): across the 50 states + DC, does a
    state's median national FIAR_median rank correlate positively with its
    FEMA NRI flood EAL — separately in each year, not pooled?

    Spearman's rho (Pearson correlation of the two variables' own across-
    state ranks) is used rather than Pearson's r on the raw values, since
    FLOOD_EALT is a dollar total and heavily right-skewed (a handful of
    large/high-risk states dominate); H2 only claims a monotonic association
    ("correlates positively"), which rho tests directly without that skew
    distorting the result the way Pearson's r would.

    Significance is from a permutation test (shuffle which state each
    median_rank belongs to relative to its EAL, recompute rho, repeat n_perm
    times) rather than the textbook t-based formula for rho's significance —
    avoids adding a scipy dependency and makes no distributional assumption
    beyond exchangeability under the null of "no association", consistent
    with the bootstrap approach used for H2 part 1 above.

    Parameters
    ----------
    df_state_rank_summary : pd.DataFrame
        Output of compute_state_rank_summary(); must include year,
        median_rank, and *eal_col*.
    years : list[int]
        Analysis years, tested independently.
    eal_col : str
        Which EAL column to correlate against: "FLOOD_EALT" (state total —
        the literal reading of H2) or "FLOOD_EALT_per_tract" (size-
        normalised companion, since the state total is partly just a
        function of tract count/area, not flood risk per se).
    n_perm : int
        Permutation replicates per year. Default 5,000.
    seed : int
        np.random.default_rng seed, for reproducibility.

    Returns
    -------
    pd.DataFrame
        One row per year: n_states, Spearman's rho, and a two-sided
        permutation p-value. Persisted to fiar_h2_state_rank_eal_corr.csv
        (covers both eal_col choices — see main()).
    """
    rng = np.random.default_rng(seed)
    rows = []
    for year in years:
        df = df_state_rank_summary[
            (df_state_rank_summary["year"] == year) & df_state_rank_summary[eal_col].notna()
        ]
        rank_a = df["median_rank"].rank().to_numpy()
        rank_b = df[eal_col].rank().to_numpy()
        n = len(df)

        rho_point = float(np.corrcoef(rank_a, rank_b)[0, 1])

        # Permutation null: shuffle the EAL-rank pairing: under H0 ("no
        # association"), this null distribution is centred at rho = 0, so
        # the two-sided p-value is the share of |perm rho| at least as
        # extreme as the observed |rho| — NOT the same "reflect around the
        # point estimate" formula used for the bootstraps above, which are
        # centred at the point estimate rather than at a fixed null.
        perm_rho = np.empty(n_perm)
        for p in range(n_perm):
            perm_rho[p] = np.corrcoef(rank_a, rng.permutation(rank_b))[0, 1]
        p_val = float((np.abs(perm_rho) >= abs(rho_point)).mean())

        rows.append({
            "year":         year,
            "eal_col":      eal_col,
            "n_states":     n,
            "spearman_rho": round(rho_point, 4),
            "p_value":      round(p_val, 4),
        })
        print(f"  [{year}] n_states={n}  Spearman rho({eal_col})={rho_point:+.4f}  p={p_val:.4f}")

    return pd.DataFrame(rows)


# %%
# -------------------------------------------------------------
# PART 1B — FL/AZ burden-threshold re-run (Hansen 2000)
# -------------------------------------------------------------
# SQ3's threshold arm is the SAME estimator as SQ2, run on the FL and AZ
# subsamples instead of the national panel. Rather than duplicate the ~1,700
# lines of Hansen machinery, we import 10_SQ2_threshold.py and re-run its
# pipeline with the scope config flipped to FL/AZ — exactly the reuse that
# file's docstring anticipates. Every output path is redirected onto a *_flaz
# name / subfolder so the national SQ2 artifacts are never overwritten.

# 10_SQ2 output constants -> their FL/AZ-specific replacement names. Held as data
# so the full redirect is auditable in one place; *_TMPL entries keep their
# {outcome} placeholder (str.format is applied downstream by 10_SQ2, untouched).
_FLAZ_OUTPUT_REDIRECTS: dict[str, str] = {
    "THRESHOLD_H2_FILENAME":                  "threshold_h2_outcome_change_flaz.csv",
    "THRESHOLD_ESTIMATES_FILENAME":           "threshold_estimates_flaz.csv",
    "THRESHOLD_LR_SEQ_FILENAME_TMPL":         "threshold_lr_sequence_flaz_{outcome}.csv",
    "THRESHOLD_HBS_FILENAME":                 "threshold_hbs_flaz.csv",
    "THRESHOLD_EXTERNAL_COMPARISON_FILENAME": "threshold_external_comparison_flaz.csv",
    "THRESHOLD_INCOME_TERCILE_FILENAME":      "threshold_income_tercile_interaction_flaz.csv",
    "THRESHOLD_REGIME_PANEL_FILENAME":        "threshold_regime_panel_flaz.parquet",
    "THRESHOLD_REGIME_PANEL_FS_FILENAME":     "threshold_regime_panel_flaz_fully_switching.parquet",
    "THRESHOLD_REGIME_PANEL_OUTCOME_TMPL":    "threshold_regime_panel_flaz_{outcome}.parquet",
    "THRESHOLD_REGIME_PANEL_OUTCOME_FS_TMPL": "threshold_regime_panel_flaz_{outcome}_fully_switching.parquet",
}

FLAZ_THRESHOLD_SCOPES: list[str] = ["FL", "AZ"]   # two separate single-state Hansen fits
FLAZ_THRESHOLD_PRIMARY: str = "FL"                # high-burden state drives the imposed-tau extras
FLAZ_FIGURE_SUBDIR: str = "sq3_flaz"              # LR figures land here, not over the national ones


def run_flaz_threshold() -> None:
    """
    PART 1B: re-run the SQ2 Hansen burden-threshold estimator on the FL and AZ
    subsamples (the two states contrasted in SQ3), producing one full Hansen fit
    per state — own tau_hat, 95% CI, existence test, and the H3 slope verdict —
    so the high-burden state (FL) and the low-burden state (AZ) can be compared
    on the SAME machinery used nationally in 10_SQ2_threshold.py.

    Mechanism (anticipated by 10_SQ2_threshold.py's docstring): import that
    module and flip its scope config to REPORT_SCOPES=["FL","AZ"] /
    ANALYSIS_STATES=["FL","AZ"], with PRIMARY_SCOPE="FL" driving the imposed-tau
    extras (CDI/DII imposition, HBS, income-tercile, external comparison). Its
    main() then runs the identical Steps A-G. Every output path is redirected
    onto a *_flaz name (see _FLAZ_OUTPUT_REDIRECTS) and figures into an
    output/figures/sq3_flaz/ subfolder, so the national SQ2 artifacts are left
    untouched. Reads the same inputs as SQ2 (fiar_tract, nfip_sfh_analysis,
    acs_analysis, fiar_national_percentiles) — so 09 and 10_SQ2 must have run.
    """
    import matplotlib
    matplotlib.use("Agg")   # headless: the LR figures are written, never shown
    sq2 = _load_sibling("10_SQ2_threshold.py", "_sq2_threshold")

    # --- flip the scope config to the FL/AZ comparison ---
    sq2.ANALYSIS_STATES = list(FLAZ_THRESHOLD_SCOPES)   # load only FL/AZ tracts into the panel
    sq2.REPORT_SCOPES   = list(FLAZ_THRESHOLD_SCOPES)   # one first-class Hansen fit per state
    sq2.PRIMARY_SCOPE   = FLAZ_THRESHOLD_PRIMARY        # FL drives the imposed-tau extras

    # --- redirect every output so the national SQ2 files are not clobbered ---
    sq2.OUTPUT_FIGURES_DIR = os.path.join(sq2.OUTPUT_FIGURES_DIR, FLAZ_FIGURE_SUBDIR)
    for attr, flaz_name in _FLAZ_OUTPUT_REDIRECTS.items():
        setattr(sq2, attr, flaz_name)

    print(f"\n{'=' * 70}")
    print("PART 1B — FL/AZ burden-threshold re-run (Hansen 2000, SQ2 machinery)")
    print(f"{'=' * 70}")
    sq2.main()


# %%
# -------------------------------------------------------------
# PART 1C — FL/AZ dose-response cut (SQ1 machinery at FL/AZ scope)
# -------------------------------------------------------------
# The FIAR x coverage-response gradient (SQ1's dose-response premise) computed on
# the FL and AZ subsamples: does erosion rise with burden more steeply in the
# high-burden state than the low-burden one? The estimator lives in
# 09_SQ1_national.py (national by default); SQ3 reuses it via importlib with
# RESPONSE_SCOPES=["FL","AZ"], redirecting outputs to *_flaz names / the sq3_flaz
# figure subfolder so the national SQ1 dose-response artifacts are not clobbered.

# 09_SQ1 dose-response output constants -> their FL/AZ-specific replacements.
_FLAZ_DOSE_REDIRECTS: dict[str, str] = {
    "GRADIENT_FILENAME":    "fiar_response_gradient_flaz.csv",
    "ASSOCIATION_FILENAME": "fiar_response_association_flaz.csv",
    "FIGURE_BASENAME":      "fiar_response_flaz",
}


def run_flaz_dose_response(proc_dir: str, fig_dir: str) -> None:
    """
    PART 1C: re-run 09_SQ1_national.py's dose-response link (build_link_panel ->
    gradient -> association -> figure) on the FL and AZ subsamples, so the FIAR ->
    coverage-response gradient can be contrasted between the high-burden and low-
    burden state on the SAME machinery used nationally in SQ1.

    Mechanism (mirrors PART 1B): the _SQ1 module is already imported at the top of
    this file; flip its RESPONSE_SCOPES to ["FL","AZ"], redirect the two dose-
    response CSV names and the figure basename to *_flaz, route figures into the
    sq3_flaz subfolder, then call _SQ1.run_dose_response(). Reads the shared
    fiar_tract + nfip_sfh_analysis (so 09 must have run).

    Writes:
      data/processed/fiar_response_gradient_flaz.csv       FL/AZ dose-response curves
      data/processed/fiar_response_association_flaz.csv    FL/AZ rank/slope/semi-elast
      output/figures/sq3_flaz/fiar_response_flaz_{outcome}_{def}.png / .pdf
    """
    import matplotlib
    matplotlib.use("Agg")   # headless: the dose-response figures are written, never shown

    _SQ1.RESPONSE_SCOPES = ["FL", "AZ"]                       # the two states SQ3 contrasts
    for attr, flaz_name in _FLAZ_DOSE_REDIRECTS.items():
        setattr(_SQ1, attr, flaz_name)
    flaz_fig_dir = os.path.join(fig_dir, FLAZ_FIGURE_SUBDIR)  # alongside the PART 1B LR figures

    print(f"\n{'=' * 70}")
    print("PART 1C — FL/AZ dose-response cut (FIAR x response gradient, SQ1 machinery)")
    print(f"{'=' * 70}")
    _SQ1.run_dose_response(proc_dir, flaz_fig_dir)


# %%
# =============================================================
# =============================================================
# PART 2 — COASTAL vs INLAND FIAR comparison
# =============================================================
# =============================================================

def _coastal_states_from_nri(nri_csv_path: str) -> set[str]:
    """
    Derive coastal states from FEMA NRI: a state is coastal if at least one
    of its census tracts has CFLD_EALT > 0. US territories are excluded.
    Classification is fully data-driven — no hardcoded state lists.
    """
    df = pd.read_csv(
        nri_csv_path,
        usecols=["STATEABBRV", "STATEFIPS", "CFLD_EALT"],
        low_memory=False,
    )
    df["STATEFIPS"] = df["STATEFIPS"].astype(str).str.zfill(2)
    df = df[~df["STATEFIPS"].isin(TERRITORY_STATE_FIPS)]
    return set(df.loc[df["CFLD_EALT"] > 0, "STATEABBRV"].unique())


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
    nri_csv_path: str,
    n_boot: int = 5_000,
    seed: int = RANDOM_SEED,
) -> pd.DataFrame:
    """
    PART 2: test whether FIAR differs between coastal and inland states.

    Coastal classification is derived from the FEMA NRI (CFLD_EALT > 0 in at
    least one census tract per state). Two tests are run per year:
      - Mann-Whitney U (tract-level, unweighted, two-sided): overall rank shift
      - Nonparametric bootstrap for the policy-weighted P50 gap (coastal minus
        inland), with 95% percentile CI and two-tailed p-value.

    Parameters
    ----------
    df_fiar_by_year : dict[int, pd.DataFrame]
        Tract-level FIAR DataFrames (fiar_tract_{year}.parquet).
    years : list[int]
        Analysis years.
    nri_csv_path : str
        Absolute path to NRI_Table_CensusTracts.csv.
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
    coastal_states = _coastal_states_from_nri(nri_csv_path)
    n_coastal      = len(coastal_states)
    rng            = np.random.default_rng(seed)

    print(f"\n--- PART 2: COASTAL vs. INLAND FIAR COMPARISON ---")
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
# =============================================================
# SHARED INPUT LOADING
# =============================================================

def load_fiar_by_year(proc_dir: str, years: list[int]) -> dict[int, pd.DataFrame]:
    """
    Load the SHARED per-tract FIAR file written by 09_SQ1_national.py, one per
    year. Both parts of this comparison are a re-slicing of this file by
    geography; nothing here recomputes FIAR.
    """
    df_fiar_by_year: dict[int, pd.DataFrame] = {}
    for year in years:
        fiar_path = os.path.join(proc_dir, FIAR_TRACT_FILENAME_TMPL.format(year=year))
        if not os.path.exists(fiar_path):
            raise FileNotFoundError(
                f"{fiar_path} not found — run 09_SQ1_national.py first (it writes "
                f"the shared fiar_tract_{{year}}.parquet)."
            )
        df_fiar_by_year[year] = pd.read_parquet(fiar_path)
    return df_fiar_by_year


# %%
# =============================================================
# MAIN
# =============================================================

# =============================================================
# PART 3 — dynamic coverage-erosion indicator comparisons (moved from 10_SQ2_indicators.py
# Steps I / I2; SQ2 is national-only). Reads dyn_panel_tract.parquet and reuses SQ2's
# rollup / bootstrap primitives (bound above) so the contrasts match the national machinery.
# =============================================================

DYN_PANEL_FILENAME          = "dyn_panel_tract.parquet"
DYN_FLAZ_FILENAME           = "dyn_fl_az.csv"
DYN_COASTAL_INLAND_FILENAME = "dyn_coastal_inland_national.csv"


def _coastal_state_fips_from_nri(nri_csv_path: str) -> frozenset[str]:
    """
    Coastal states as 2-digit FIPS: a state is coastal if >=1 census tract has
    CFLD_EALT > 0 in the FEMA NRI; territories excluded. FIPS-keyed companion to
    _coastal_states_from_nri (which returns abbreviations) -- the dynamic-indicator
    panel is keyed on state_fips, so the group membership test needs FIPS.
    """
    df = pd.read_csv(nri_csv_path, usecols=["STATEFIPS", "CFLD_EALT"], low_memory=False)
    df["STATEFIPS"] = df["STATEFIPS"].astype(str).str.zfill(2)
    df = df[~df["STATEFIPS"].isin(TERRITORY_STATE_FIPS)]
    return frozenset(df.loc[df["CFLD_EALT"] > 0, "STATEFIPS"].unique())


def dyn_fl_az_tests(panel: pd.DataFrame, mask_cer: pd.Series, mask_cdidii: pd.Series,
                    n_boot: int, seed: int) -> pd.DataFrame:
    """
    FL (12) vs AZ (04) on the dynamic indicators, both tests (P6).

    (1) County-as-unit test — each county's own CER/CDI/DII is one observation;
        FL (67 counties) vs AZ (15) distributions via Mann-Whitney. Legitimate
        because the unit is the county, not the state. Caveats: counties within a
        state are spatially correlated (effective n < nominal), and AZ's nominal 15
        (fewer after MIN_POLICIES) is thin -> suggestive only.
    (2) Descriptive — each state's aggregate indicator with a within-state
        county-bootstrap CI, plus the county-level distributions.
    """
    rng = np.random.default_rng(seed)
    roll = _ind_rollup_cache(panel)   # one groupby per (sample, state, level), shared across indicators
    states = [("12", "FL"), ("04", "AZ")]
    rows = []
    for name, stag, indicator_sample in ([("CER", "cer", mask_cer)] +
                                         [(n, "cdidii", mask_cdidii) for n in _IND_INDICATORS if n != "CER"]):
        for state_fips, state in states:
            m = indicator_sample & (panel["state_fips"] == state_fips)
            county_ind = roll(f"{stag}:{state_fips}", m, "county")
            vals = county_ind[name].to_numpy(dtype=float)
            vals = vals[np.isfinite(vals)]
            agg = roll(f"{stag}:{state_fips}", m, "state")
            point = float(agg[name].iloc[0]) if len(agg) else float("nan")
            ci_lo, ci_hi = _ind_state_county_boot(panel, m, name, n_boot, rng)
            rows.append({
                "indicator": name, "state": state,
                "n_counties_eff": int(len(vals)),
                "county_median": float(np.median(vals)) if len(vals) else np.nan,
                "county_mean": float(np.mean(vals)) if len(vals) else np.nan,
                "state_aggregate": point,
                "agg_ci_lo": ci_lo, "agg_ci_hi": ci_hi,
            })
        fl_vals = roll(f"{stag}:12", indicator_sample & (panel["state_fips"] == "12"), "county")[name].to_numpy(dtype=float)
        az_vals = roll(f"{stag}:04", indicator_sample & (panel["state_fips"] == "04"), "county")[name].to_numpy(dtype=float)
        u, p = _ind_mwu_normal_approx(fl_vals, az_vals)
        rows.append({
            "indicator": name, "state": "FL_vs_AZ_MWU",
            "n_counties_eff": int(np.isfinite(fl_vals).sum() + np.isfinite(az_vals).sum()),
            "mwu_U": u, "mwu_p": p,
        })
    return pd.DataFrame(rows)


def dyn_coastal_inland_tests(panel: pd.DataFrame, mask_cer: pd.Series, mask_cdidii: pd.Series,
                             coastal_fips: frozenset[str], n_boot: int, seed: int) -> pd.DataFrame:
    """
    Coastal vs inland STATE GROUPS on the dynamic indicators -- the group-level companion
    to dyn_fl_az_tests.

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
    return pd.DataFrame(rows)


def run_dyn_indicator_comparisons(proc_dir: str, raw_dir: str) -> None:
    """
    PART 3: contrast the national dynamic coverage-erosion indicators (CER/CDI/DII/CTU,
    from 10_SQ2_indicators.py) across FL vs AZ and coastal vs inland states. Reads the
    harmonised panel from dyn_panel_tract.parquet (so 10_SQ2_indicators.py must have run)
    and uses the same bootstrap replicate count / seed as the national machinery.
    """
    panel_path = os.path.join(proc_dir, DYN_PANEL_FILENAME)
    if not os.path.exists(panel_path):
        print(f"\n[PART 3 skipped] {DYN_PANEL_FILENAME} not found -- run 10_SQ2_indicators.py first.")
        return
    panel = pd.read_parquet(panel_path)
    mask_cer, mask_cdidii = panel["in_cer_sample"], panel["in_cdidii_sample"]
    n_boot, seed = _IND.N_BOOT_GRID, _IND.RANDOM_SEED

    print(f"\n{'=' * 70}")
    print("PART 3A — dynamic indicators (CER/CDI/DII/CTU): FL vs AZ (county-as-unit test)")
    print(f"{'=' * 70}")
    flaz = dyn_fl_az_tests(panel, mask_cer, mask_cdidii, n_boot, seed)
    _ind_print_comparison(flaz, "state", ["FL", "AZ"], "state_aggregate",
                          "FL_vs_AZ_MWU", "mwu_p", "FL vs AZ")
    flaz.to_csv(os.path.join(proc_dir, DYN_FLAZ_FILENAME), index=False)
    print(f"\nSaved dynamic FL/AZ comparison to {DYN_FLAZ_FILENAME}")

    print(f"\n{'=' * 70}")
    print("PART 3B — dynamic indicators (CER/CDI/DII/CTU): coastal vs inland (state-as-unit)")
    print(f"{'=' * 70}")
    nri_path = os.path.join(raw_dir, NRI_CSV_FILENAME)
    if not os.path.exists(nri_path):
        print(f"[PART 3B skipped] FEMA NRI not found: {nri_path}")
        return
    coastal_fips = _coastal_state_fips_from_nri(nri_path)
    ci = dyn_coastal_inland_tests(panel, mask_cer, mask_cdidii, coastal_fips, n_boot, seed)
    _ind_print_comparison(ci, "group", ["coastal", "inland"], "pooled_aggregate",
                          "coastal_vs_inland_MWU", "mwu_p_holm", "coast/inland")
    ci.to_csv(os.path.join(proc_dir, DYN_COASTAL_INLAND_FILENAME), index=False)
    print(f"\nSaved dynamic coastal/inland comparison to {DYN_COASTAL_INLAND_FILENAME}")


def main() -> None:
    """
    SQ3 cross-geography comparison. Loads the shared FIAR tract files, then runs
    PART 1 (FL vs AZ rank gap + 51-state NRI-EAL correlation, H2) and PART 2
    (coastal vs inland). National FIAR must already be computed (09_SQ1_national.py).
    """
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    proc_dir = os.path.join(base_dir, PROCESSED_DATA_DIR)
    raw_dir  = os.path.join(base_dir, RAW_DATA_DIR)
    fig_dir  = os.path.join(base_dir, OUTPUT_FIGURES_DIR)
    os.makedirs(proc_dir, exist_ok=True)

    print("Script started.")
    df_fiar_by_year = load_fiar_by_year(proc_dir, YEARS)
    for year in YEARS:
        print(f"  {year}: loaded {len(df_fiar_by_year[year]):,} FIAR tracts")

    # ------------------------------------------------------------------
    # PART 1A: FL vs AZ rank gap and 51-state NRI-EAL correlation (H2)
    # ------------------------------------------------------------------
    print(f"\n{'=' * 70}")
    print("PART 1A — state comparison: FL vs AZ rank gap and 51-state NRI-EAL correlation (H2)")
    print(f"{'=' * 70}")

    df_nri = load_fema_nri_state_eal(raw_dir)
    df_state_rank = compute_state_rank_summary(df_fiar_by_year, YEARS, df_nri)
    state_rank_path = os.path.join(proc_dir, FIAR_H2_STATE_RANK_FILENAME)
    df_state_rank.to_csv(state_rank_path, index=False)
    print(f"\nSaved state rank summary to {FIAR_H2_STATE_RANK_FILENAME}")

    print("\nH2 part 1 — FL vs AZ median national rank gap (bootstrap test):")
    df_flaz = test_fl_az_rank_gap(df_fiar_by_year, YEARS)
    flaz_path = os.path.join(proc_dir, FIAR_H2_FLAZ_TEST_FILENAME)
    df_flaz.to_csv(flaz_path, index=False)
    print(f"\nSaved FL-AZ rank test to {FIAR_H2_FLAZ_TEST_FILENAME}")

    print("\nH2 part 2 — state median rank vs. FEMA NRI flood EAL (permutation test):")
    df_corr = pd.concat([
        test_state_rank_eal_correlation(df_state_rank, YEARS, eal_col="FLOOD_EALT"),
        test_state_rank_eal_correlation(df_state_rank, YEARS, eal_col="FLOOD_EALT_per_tract"),
    ], ignore_index=True)
    corr_path = os.path.join(proc_dir, FIAR_H2_CORR_FILENAME)
    df_corr.to_csv(corr_path, index=False)
    print(f"\nSaved state rank-EAL correlation test to {FIAR_H2_CORR_FILENAME}")

    # ------------------------------------------------------------------
    # PART 1B: FL/AZ burden-threshold re-run (SQ2 Hansen machinery at FL/AZ scope)
    # ------------------------------------------------------------------
    run_flaz_threshold()

    # ------------------------------------------------------------------
    # PART 1C: FL/AZ dose-response cut (SQ1 dose-response machinery at FL/AZ scope)
    # ------------------------------------------------------------------
    run_flaz_dose_response(proc_dir, fig_dir)

    # ------------------------------------------------------------------
    # PART 2: coastal vs. inland FIAR comparison
    # ------------------------------------------------------------------
    print(f"\n{'=' * 70}")
    print("PART 2 — coastal vs. inland FIAR comparison (CFLD_EALT > 0 in FEMA NRI)")
    print(f"{'=' * 70}")
    nri_path = os.path.join(raw_dir, NRI_CSV_FILENAME)
    df_coastal_inland = compute_coastal_inland_comparison(
        df_fiar_by_year, YEARS, nri_path
    )
    coastal_path = os.path.join(proc_dir, FIAR_COASTAL_INLAND_FILENAME)
    df_coastal_inland.to_csv(coastal_path, index=False)
    print(f"\nSaved coastal/inland comparison to {FIAR_COASTAL_INLAND_FILENAME}")

    # ------------------------------------------------------------------
    # PART 3: dynamic coverage-erosion indicators (CER/CDI/DII/CTU), FL/AZ + coastal/inland
    # (moved here from 10_SQ2_indicators.py Steps I/I2; reads dyn_panel_tract.parquet)
    # ------------------------------------------------------------------
    run_dyn_indicator_comparisons(proc_dir, raw_dir)

    print("\nDone.")


if __name__ == "__main__":
    main()
