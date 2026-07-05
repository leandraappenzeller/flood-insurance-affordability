"""
Coastal vs. inland state comparison of FIAR.

Groups the 50 US states + DC into coastal and inland, then compares the
tract-level FIAR distribution between the two groups for each analysis year.

Classification
--------------
A state is classified as "coastal" if at least one of its census tracts has
a positive Coastal Flood Expected Annual Loss (CFLD_EALT) in the FEMA
National Risk Index (NRI_Table_CensusTracts.csv, queried 2026-06-24).

This yields 31 coastal states + DC:
    AK, AL, CA, CT, DC, DE, FL, GA, HI, IL, IN, LA, MA, MD, ME,
    MI, MN, MS, NC, NH, NJ, NY, OH, OR, PA, RI, SC, TX, VA, WA, WI

Note: the set includes Great-Lakes states (IL, IN, MI, MN, OH, WI) and
PA/DC, which carry small but nonzero CFLD_EALT in the NRI due to freshwater
lake and tidal-river exposure. Results are robust to excluding them (the
effect size and significance are unchanged; see analysis notes).

The classification is derived directly from the project data (no hardcoded
geographic assumptions) and is therefore fully reproducible.

INPUT
-----
data/raw/NRI_Table_CensusTracts.csv          (FEMA NRI, source: msc.fema.gov)
data/processed/fiar_tract_{year}.parquet     (Step D output from 07_fiar.py)

OUTPUT
------
data/processed/fiar_coastal_inland_summary.csv
    One row per (year x group): n_tracts, n_policies, PW-P50/P90/P95,
    equally-weighted median and mean FIAR.

data/processed/fiar_coastal_inland_test.csv
    One row per year: Mann-Whitney U test (tract-level, unweighted),
    rank-biserial effect size r, and two-sample bootstrap CI + p-value
    for the policy-weighted P50 gap (coastal - inland).
"""

from __future__ import annotations

import os
import sys
import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# Paths / settings
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROC_DIR = os.path.join(BASE_DIR, "data", "processed")
RAW_DIR  = os.path.join(BASE_DIR, "data", "raw")

YEARS    = [2023, 2024]
N_BOOT   = 5_000
RNG_SEED = 42

# US territory state FIPS codes — excluded from ACS/NFIP analysis universe.
_TERRITORY_FIPS: set[str] = {"60", "66", "69", "72", "78"}

# ---------------------------------------------------------------------------
# State classification — derived from NRI data
# ---------------------------------------------------------------------------
def _load_coastal_states(nri_csv_path: str) -> set[str]:
    """
    Return the set of state abbreviations where at least one census tract
    has CFLD_EALT > 0 in the FEMA NRI. Territories are excluded.
    """
    df = pd.read_csv(
        nri_csv_path,
        usecols=["STATEABBRV", "STATEFIPS", "CFLD_EALT"],
        low_memory=False,
    )
    df["STATEFIPS"] = df["STATEFIPS"].astype(str).str.zfill(2)
    df = df[~df["STATEFIPS"].isin(_TERRITORY_FIPS)]
    return set(df.loc[df["CFLD_EALT"] > 0, "STATEABBRV"].unique())

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def policy_weighted_quantiles(
    fiar: np.ndarray,
    weights: np.ndarray,
    quantiles: list[float],
) -> list[float]:
    """Policy-weighted quantiles using midpoint-based CDF (mirrors 07_fiar.py)."""
    order   = np.argsort(fiar)
    f_sort  = fiar[order]
    w_sort  = weights[order].astype(float)
    w_total = w_sort.sum()
    cumw    = np.cumsum(w_sort)
    midpt   = (cumw - 0.5 * w_sort) / w_total
    return [float(np.interp(q / 100.0, midpt, f_sort)) for q in quantiles]


def mannwhitneyu_twosided(
    x: np.ndarray,
    y: np.ndarray,
) -> tuple[float, float]:
    """
    Two-sided Mann-Whitney U statistic and exact normal-approximation p-value.
    Uses the standard normal approximation (valid for large samples).
    Returns (U, p_value).
    """
    nx, ny = len(x), len(y)
    combined = np.concatenate([x, y])
    ranks    = combined.argsort().argsort() + 1.0  # 1-based ranks
    r1       = ranks[:nx].sum()
    u1       = r1 - nx * (nx + 1) / 2.0
    mu_u     = nx * ny / 2.0
    # Variance with tie correction
    n        = nx + ny
    _, tie_counts = np.unique(combined, return_counts=True)
    tie_corr = ((tie_counts ** 3 - tie_counts)).sum() / 12.0
    var_u    = (nx * ny / (n * (n - 1))) * (n ** 3 - n) / 12.0 - \
               (nx * ny / (n * (n - 1))) * tie_corr
    z        = (u1 - mu_u) / np.sqrt(max(var_u, 1e-12))
    # Two-tailed p via normal CDF approximation
    p_val    = 2 * (1 - _norm_cdf(abs(z)))
    return float(u1), float(p_val)


def _norm_cdf(z: float) -> float:
    """Standard normal CDF via error function."""
    import math
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def group_stats(df: pd.DataFrame) -> dict:
    fiar = df["FIAR_median"].to_numpy(dtype=float)
    wts  = df["n_policies"].to_numpy(dtype=float)
    p50, p90, p95 = policy_weighted_quantiles(fiar, wts, [50, 90, 95])
    return {
        "n_tracts":   len(df),
        "n_policies": int(wts.sum()),
        "pw_p50":     round(p50, 6),
        "pw_p90":     round(p90, 6),
        "pw_p95":     round(p95, 6),
        "ew_median":  round(float(np.median(fiar)), 6),
        "ew_mean":    round(float(np.mean(fiar)), 6),
    }


def bootstrap_pw_p50_gap(
    fiar_c: np.ndarray,
    wts_c:  np.ndarray,
    fiar_i: np.ndarray,
    wts_i:  np.ndarray,
) -> tuple[float, float, float, float, float]:
    """
    Two-sample bootstrap for PW-P50(coastal) − PW-P50(inland).

    Returns
    -------
    point : float
    se    : float
    ci_lo : float  (2.5th percentile)
    ci_hi : float  (97.5th percentile)
    p_val : float  (two-tailed)
    """
    point = (
        policy_weighted_quantiles(fiar_c, wts_c, [50])[0]
        - policy_weighted_quantiles(fiar_i, wts_i, [50])[0]
    )
    rng  = np.random.default_rng(RNG_SEED)
    nc, ni = len(fiar_c), len(fiar_i)
    boot = np.empty(N_BOOT)
    for b in range(N_BOOT):
        ic = rng.integers(nc, size=nc)
        ii = rng.integers(ni, size=ni)
        boot[b] = (
            policy_weighted_quantiles(fiar_c[ic], wts_c[ic], [50])[0]
            - policy_weighted_quantiles(fiar_i[ii], wts_i[ii], [50])[0]
        )
    ci_lo, ci_hi = np.percentile(boot, [2.5, 97.5])
    p_val = min(2 * min((boot <= 0).mean(), (boot >= 0).mean()), 1.0)
    return point, float(boot.std()), float(ci_lo), float(ci_hi), float(p_val)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    """Compute coastal vs. inland FIAR comparison for each analysis year."""
    nri_path       = os.path.join(RAW_DIR, "NRI_Table_CensusTracts.csv")
    coastal_states = _load_coastal_states(nri_path)

    print("\n=== COASTAL vs. INLAND FIAR COMPARISON ===")
    print(f"  Classification: CFLD_EALT > 0 in FEMA NRI ({nri_path})")
    print(f"  Coastal states ({len(coastal_states)}): "
          f"{', '.join(sorted(coastal_states))}")
    print(f"  Inland: all remaining states + DC")

    summary_rows: list[dict] = []
    test_rows:    list[dict] = []

    for year in YEARS:
        path = os.path.join(PROC_DIR, f"fiar_tract_{year}.parquet")
        df   = pd.read_parquet(path)

        df["group"] = np.where(
            df["propertyState"].isin(coastal_states), "coastal", "inland"
        )

        # ------------------------------------------------------------------
        # Summary statistics
        # ------------------------------------------------------------------
        for group_name, sub in df.groupby("group"):
            row = {"year": year, "group": group_name}
            row.update(group_stats(sub))
            summary_rows.append(row)

        coastal = df[df["group"] == "coastal"]
        inland  = df[df["group"] == "inland"]

        fiar_c = coastal["FIAR_median"].to_numpy(dtype=float)
        wts_c  = coastal["n_policies"].to_numpy(dtype=float)
        fiar_i = inland["FIAR_median"].to_numpy(dtype=float)
        wts_i  = inland["n_policies"].to_numpy(dtype=float)

        # ------------------------------------------------------------------
        # Mann-Whitney U  (tract-level, unweighted, two-sided)
        # Effect size: rank-biserial r = 1 − 2U / (n_c × n_i)
        # ------------------------------------------------------------------
        u_stat, p_mw = mannwhitneyu_twosided(fiar_c, fiar_i)
        n_c, n_i     = len(fiar_c), len(fiar_i)
        r_rb         = 1.0 - 2.0 * u_stat / (n_c * n_i)

        # ------------------------------------------------------------------
        # Bootstrap for policy-weighted P50 gap
        # ------------------------------------------------------------------
        point, se, ci_lo, ci_hi, p_boot = bootstrap_pw_p50_gap(
            fiar_c, wts_c, fiar_i, wts_i
        )

        test_rows.append({
            "year":                           year,
            "n_tracts_coastal":               n_c,
            "n_tracts_inland":                n_i,
            "mw_u_stat":                      round(u_stat, 0),
            "mw_p_value":                     round(p_mw, 6),
            "rank_biserial_r":                round(r_rb, 4),
            "pw_p50_coastal":                 round(
                policy_weighted_quantiles(fiar_c, wts_c, [50])[0], 6),
            "pw_p50_inland":                  round(
                policy_weighted_quantiles(fiar_i, wts_i, [50])[0], 6),
            "pw_p50_gap_coastal_minus_inland": round(point, 6),
            "pw_p50_gap_se":                  round(se, 6),
            "pw_p50_gap_ci_lo":               round(ci_lo, 6),
            "pw_p50_gap_ci_hi":               round(ci_hi, 6),
            "pw_p50_gap_p_value":             round(p_boot, 6),
        })

        print(f"\n--- {year} ---")
        print(f"  Coastal: {n_c:,} tracts  |  Inland: {n_i:,} tracts")
        print(f"  Mann-Whitney: U={u_stat:.0f}, p={p_mw:.4f}, r={r_rb:+.3f}")
        print(f"  PW-P50 gap (coastal-inland): {point:+.4f}  "
              f"95%-CI [{ci_lo:.4f}, {ci_hi:.4f}]  p={p_boot:.4f}")

    # ------------------------------------------------------------------
    # Save
    # ------------------------------------------------------------------
    df_summary = pd.DataFrame(summary_rows)
    df_test    = pd.DataFrame(test_rows)

    summary_path = os.path.join(PROC_DIR, "fiar_coastal_inland_summary.csv")
    test_path    = os.path.join(PROC_DIR, "fiar_coastal_inland_test.csv")
    df_summary.to_csv(summary_path, index=False)
    df_test.to_csv(test_path, index=False)

    print(f"\nSaved: {os.path.basename(summary_path)}")
    print(f"Saved: {os.path.basename(test_path)}")


if __name__ == "__main__":
    main()
