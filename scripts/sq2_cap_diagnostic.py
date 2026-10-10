"""sq2_cap_diagnostic.py - the SQ2 coverage-cap diagnostic

PURPOSE   Measures how many policies sit at the statutory building and contents
          caps and whether that censoring drives the threshold analysis.
          Measurement and labelled sensitivity only.
INPUTS    data/processed/acs_analysis_<year>.parquet  <- 06
          data/processed/fiar_tract_B19013_<year>.parquet  <- 09
          data/processed/nfip_sfh_analysis.parquet  <- 03
          data/processed/tract_units_<year>_<year>.parquet  <- 07b
          data/processed/unit_panel_<year>_<year>.parquet  <- 07b
          data/raw/acs22_cousub22_tract22_st09.txt  <- raw download
          data/raw/tab20_tract20_tract10_natl.txt  <- raw download
          output/tables/sq2/diagnostics/hls_mandatory_points/sq2_hls_mandatory_points.csv
              <- sq2_hls
          output/tables/sq2/primary/threshold_h3_summary.csv  <- 10_SQ2_threshold
            10_SQ2_threshold's own inputs (the panel through 10's builders) and its
            summary (the frozen tau); stage_inputs (D4.7b)
OUTPUTS   output/figures/diagnostics/sq2_cap_share_diagnostic.png
          output/tables/sq2/diagnostics/cap/sq2_cap_diagnostic_manifest.json
          output/tables/sq2/diagnostics/cap/sq2_cap_sensitivity.csv
          output/tables/sq2/diagnostics/cap/sq2_cap_share_by_fiar.csv
          output/tables/sq2/diagnostics/cap/sq2_cap_shares_tract_<year>.parquet
          output/tables/sq2/diagnostics/cap/sq2_cdi_by_cap_bin.csv
RUN       python scripts/sq2_cap_diagnostic.py - a measurement record, not
          re-run; test_sq2_controls compares 10's censoring shares with its
          tract file
REGISTER  C20; CL-4.7; D-E

SQ2 coverage-cap diagnostic -- MEASUREMENT AND LABELLED SENSITIVITY ONLY.

Author's question (2026-08-20): do tracts whose policies sit at the statutory
NFIP coverage maximum distort the threshold analysis, and do affordability-
burdened households in fact choose maximum coverage?

THE CAPS ARE COMPONENT-WISE (42 U.S.C. 4013): building $250,000, contents
$100,000. "At cap" is NEVER evaluated on the $350,000 sum. A policy at $350,000
total is at BOTH caps, but a policy at $250,000 total may be at the building cap
with no contents cover OR below both caps while carrying contents, and the two
are different facts. The flags below are exact equality on the two component
columns, separately.

THIS SCRIPT CHANGES NOTHING. It does not touch 10_SQ2_threshold.py or
10b_SQ2_robustness.py, adds no filter anywhere, and writes only under
output/tables/sq2/diagnostics/cap/ and output/figures/diagnostics/.

Filters 6 and 7 in 03_nfip_filters_applied.py DROP over-cap policies (they do
not truncate them), so on nfip_sfh_analysis.parquet building <= 250,000 and
contents <= 100,000 hold exactly and at-cap is a well-defined equality test.
"""
from __future__ import annotations

import importlib.util
import os
import sys
import time
from typing import Any

import duckdb
import numpy as np
import pandas as pd
from scipy import stats

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(BASE_DIR, "src")
sys.path.insert(0, SRC_DIR)
sys.path.insert(0, BASE_DIR)

OUT_TABLES = os.path.join(BASE_DIR, "output", "tables", "sq2", "diagnostics", "cap")
OUT_FIGS = os.path.join(BASE_DIR, "output", "figures", "diagnostics")

# 42 U.S.C. 4013 -- component-wise statutory maxima for a single-family dwelling.
BUILDING_CAP = 250_000
CONTENTS_CAP = 100_000

# Diagnostic bootstrap size, stated in every artefact. The frozen primary run
# uses FINAL_N_BOOT; these rows do not replace it.
N_BOOT_DIAG = 500

CAP_BINS = [(-np.inf, 0.25, "<25%"), (0.25, 0.50, "25-50%"),
            (0.50, 0.75, "50-75%"), (0.75, np.inf, "75-100%")]


def _load_numeric_module(name: str, filename: str):
    """Import a src/ module whose filename starts with a digit."""
    spec = importlib.util.spec_from_file_location(name, os.path.join(SRC_DIR, filename))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


# The estimand string each variant outcome actually identifies. Kept here rather
# than taken from 10_SQ2_threshold._realised_estimand(), whose else-branch
# returns the DEDUCTIBLE wording for any name it does not recognise -- which for
# a coverage variant would be simply false.
VARIANT_ESTIMAND: dict[str, str] = {
    "CDI": "per-policy coverage decline among survivor tracts (intensive margin)",
    "CDI_belowcap": ("per-policy TOTAL coverage decline computed over policies strictly "
                     "below the $250,000 building cap only (intensive margin)"),
    "CDI_contents": ("per-policy CONTENTS coverage decline, contents counted as $0 where "
                     "none was purchased (intensive margin)"),
}


def register_variant_outcomes(th: Any) -> None:
    """Teach the IMPORTED module object the two variant outcome names.

    estimate_outcome_h3() labels its result through H3_OUTCOME_LABEL[outcome]
    and H3_OUTCOME_SAMPLE[outcome], which carry CER/CDI/DII only, so it raises
    KeyError on a variant column. (This is why 10b_SQ2_robustness.py runs its
    variants through its own _variant_estimate() instead.) The brief asks for
    the full five stages via estimate_outcome_h3, so the two names are
    registered on THIS PROCESS'S module object.

    This writes nothing to src/10_SQ2_threshold.py, affects no other process,
    and does not change any estimator: both dicts are display strings only, read
    by _realised_outcome_label() and _sample_definition_string(). The sample
    rule itself is untouched -- apply_outcome_base_filters() branches on the
    literal name "CER", so every variant here takes the same intensive-margin
    floors the primary CDI takes.
    """
    floor, y0, y1 = th.MIN_POLICIES_BOTH_YEARS, *th.OUTCOME_YEARS
    intensive = (f"intensive margin: survivor tracts with >= {floor} "
                 f"in-force policies in BOTH {y0} and {y1}")
    th.H3_OUTCOME_LABEL.setdefault(
        "CDI_belowcap", "Coverage Decline Index, below-cap policies only (DIAGNOSTIC)")
    th.H3_OUTCOME_LABEL.setdefault(
        "CDI_contents", "Coverage Decline Index, contents coverage only (DIAGNOSTIC)")
    th.H3_OUTCOME_SAMPLE.setdefault(
        "CDI_belowcap",
        f"{intensive}, counting only policies below the $250,000 building cap")
    th.H3_OUTCOME_SAMPLE.setdefault("CDI_contents", intensive)


# =============================================================
# C20 -- the unit map (CL-4.7)
# =============================================================
# Since C20 (95b925a) the threshold panel is keyed by 07b's unit_id, so every
# per-tract aggregate here is grouped by UNIT: the policy rows are joined to
# 07b's tract_units map (nfip_code -> unit_id; Connecticut's legacy aliases are
# rows of the map, so no separate CT rename is needed) BEFORE GROUP BY, exactly
# as 07b builds its unit panel. Output files keep their names; their key column
# is unit_id.
UNIT_MAP_VIEW = "_c20_tract_units"


def register_unit_map(con: duckdb.DuckDBPyConnection, proc_dir: str,
                      years) -> pd.DataFrame:
    """Register 07b's tract_units map for the pair on *con* as UNIT_MAP_VIEW and
    return it (the DII diagnostic also needs its 2020 members)."""
    units = _load_numeric_module("_tract_units_for_cap_diag", "07b_tract_units.py")
    tu, _up = units.read_unit_files(proc_dir, tuple(years))
    con.register(UNIT_MAP_VIEW, tu[["nfip_code", "unit_id"]].drop_duplicates("nfip_code"))
    return tu


def unit_join_sql(nfip_path_sql: str) -> str:
    """FROM clause: the policy rows joined to the registered unit map."""
    return (f"read_parquet('{nfip_path_sql}') n JOIN {UNIT_MAP_VIEW} m "
            "ON m.nfip_code = lpad(split_part(CAST(n.censusTract AS VARCHAR), '.', 1), 11, '0')")


# =============================================================
# TASK 1 -- policy-level cap flags rolled up to unit x year
# =============================================================

def cap_aggregate_year(con: duckdb.DuckDBPyConnection, nfip_path: str, year: int,
                       th: Any, core_geo: Any, sq2_core: Any) -> pd.DataFrame:
    """Unit-level cap shares for *year* (C20: grouped by 07b's unit_id through
    the registered unit map, see register_unit_map), on the SAME in-force
    population the CER/CDI/DII panels use.

    The predicate is not restated here: it comes from sq2_core.in_force_sql(),
    which is 07_acs_nfip_match.in_force_predicate, the project's single
    definition of "in force in year Y".
    """
    where_sql = sq2_core.in_force_sql(year)
    nfip_path_sql = nfip_path.replace("'", "''")
    q = f"""
    SELECT
        m.unit_id AS unit_id,
        COUNT(*) AS n_policies,
        AVG(CASE WHEN totalBuildingInsuranceCoverage = {BUILDING_CAP}
                 THEN 1.0 ELSE 0.0 END)                       AS share_at_building_cap,
        AVG(CASE WHEN COALESCE(totalContentsInsuranceCoverage, 0) > 0
                 THEN 1.0 ELSE 0.0 END)                       AS share_with_contents,
        AVG(CASE WHEN COALESCE(totalContentsInsuranceCoverage, 0) > 0
                 THEN CASE WHEN totalContentsInsuranceCoverage = {CONTENTS_CAP}
                           THEN 1.0 ELSE 0.0 END
                 ELSE NULL END) AS share_at_contents_cap_among_contents,
        SUM(CASE WHEN COALESCE(totalContentsInsuranceCoverage, 0) > 0
                 THEN 1 ELSE 0 END)                           AS n_with_contents,
        SUM(CASE WHEN totalBuildingInsuranceCoverage = {BUILDING_CAP}
                 THEN 1 ELSE 0 END)                           AS n_at_building_cap,
        SUM(CASE WHEN totalContentsInsuranceCoverage = {CONTENTS_CAP}
                 THEN 1 ELSE 0 END)                           AS n_at_contents_cap,
        AVG(totalBuildingInsuranceCoverage)                   AS mean_building_cov,
        AVG(COALESCE(totalContentsInsuranceCoverage, 0))      AS mean_contents_cov,
        AVG(CASE WHEN totalBuildingInsuranceCoverage = {BUILDING_CAP}
                      AND buildingReplacementCost > 0
                 THEN CASE WHEN buildingReplacementCost > {BUILDING_CAP}
                           THEN 1.0 ELSE 0.0 END
                 ELSE NULL END)                               AS share_capped_below_replacement,
        AVG(CASE WHEN totalBuildingInsuranceCoverage = {BUILDING_CAP}
                      AND buildingReplacementCost > 0
                 THEN CASE WHEN buildingReplacementCost <= {BUILDING_CAP}
                           THEN 1.0 ELSE 0.0 END
                 ELSE NULL END) AS share_capped_at_or_above_replacement,
        SUM(CASE WHEN totalBuildingInsuranceCoverage = {BUILDING_CAP}
                      AND buildingReplacementCost > 0
                 THEN 1 ELSE 0 END)                           AS n_at_cap_with_replacement_cost
    FROM {unit_join_sql(nfip_path_sql)}
    WHERE {where_sql}
    GROUP BY m.unit_id
    """
    df = con.execute(q).df()
    df["unit_id"] = df["unit_id"].astype(str)
    report = {"note": "C20: Connecticut aliases are rows of 07b's unit map"}

    # DETERMINISTIC ROW ORDER. DuckDB's GROUP BY returns rows in whatever order
    # the hash aggregate finishes them, and under SET threads=2 that order is
    # thread-scheduling dependent, so two runs on identical data wrote
    # byte-different parquet files (measured 2026-08-20: the 2023 cap file's
    # sha256 moved between consecutive runs while its order-independent content
    # hash did not). The DATA was never at risk; the ARTEFACT's reproducibility
    # was. Sorting here makes the written file a function of its contents alone.
    df = df.sort_values("unit_id").reset_index(drop=True)

    df["year"] = year
    df["counting_unit"] = where_sql
    df.attrs["ct_harmonisation"] = report
    return df


# =============================================================
# SCOPED COVERAGE MEANS -- the S-c and S-d ingredients
# =============================================================

def scoped_coverage_means(con: duckdb.DuckDBPyConnection, nfip_path: str, year: int,
                          th: Any, core_geo: Any, sq2_core: Any) -> pd.DataFrame:
    """Unit mean coverage for *year* under two extra scopes, same population/key
    (C20: grouped by unit_id through the registered unit map).

      mean_cov_belowcap  mean TOTAL (building + contents-as-0) coverage over
                         policies STRICTLY BELOW the building cap, with the count
                         of such policies -- the S-c ingredient.
      mean_cov_contents  mean COALESCE(contents, 0) over ALL in-force policies --
                         identical to 10_SQ2_indicators._coverage_expr("contents"),
                         so it decomposes exactly against the headline total.
    """
    where_sql = sq2_core.in_force_sql(year)
    nfip_path_sql = nfip_path.replace("'", "''")
    q = f"""
    SELECT
        m.unit_id AS unit_id,
        AVG(CASE WHEN totalBuildingInsuranceCoverage < {BUILDING_CAP}
                 THEN totalBuildingInsuranceCoverage
                      + COALESCE(totalContentsInsuranceCoverage, 0)
                 ELSE NULL END)                          AS mean_cov_belowcap,
        SUM(CASE WHEN totalBuildingInsuranceCoverage < {BUILDING_CAP}
                 THEN 1 ELSE 0 END)                      AS n_belowcap,
        AVG(COALESCE(totalContentsInsuranceCoverage, 0)) AS mean_cov_contents
    FROM {unit_join_sql(nfip_path_sql)}
    WHERE {where_sql}
    GROUP BY m.unit_id
    """
    df = con.execute(q).df()
    df["unit_id"] = df["unit_id"].astype(str)

    # DETERMINISTIC ROW ORDER. DuckDB's GROUP BY returns rows in whatever order
    # the hash aggregate finishes them, and under SET threads=2 that order is
    # thread-scheduling dependent, so two runs on identical data wrote
    # byte-different parquet files (measured 2026-08-20: the 2023 cap file's
    # sha256 moved between consecutive runs while its order-independent content
    # hash did not). The DATA was never at risk; the ARTEFACT's reproducibility
    # was. Sorting here makes the written file a function of its contents alone.
    df = df.sort_values("unit_id").reset_index(drop=True)
    return df


# =============================================================
# TASK 2 -- cap share against FIAR
# =============================================================

def _describe(a: np.ndarray) -> dict[str, Any]:
    a = a[np.isfinite(a)]
    if len(a) == 0:
        return {"n": 0, "mean": np.nan, "median": np.nan,
                "p25": np.nan, "p75": np.nan, "iqr": np.nan}
    p25, p50, p75 = np.percentile(a, [25, 50, 75])
    return {"n": int(len(a)), "mean": float(a.mean()), "median": float(p50),
            "p25": float(p25), "p75": float(p75), "iqr": float(p75 - p25)}


def task2_cap_share_by_fiar(sub: pd.DataFrame, q_col: str, tau_hat: float) -> pd.DataFrame:
    """share_at_building_cap and share_with_contents by FIAR decile and by regime.

    The regime split uses the FROZEN CDI tau_hat read off threshold_h3_summary.csv;
    nothing is re-estimated here, so this table describes the primary partition
    rather than a partition of its own.
    """
    rows: list[dict[str, Any]] = []
    q = sub[q_col].to_numpy(dtype=float)
    dec = pd.qcut(sub[q_col], 10, labels=False, duplicates="drop").to_numpy()
    # (panel column, name reported in the artefact). The panel columns carry the
    # cap2023_ prefix the merge gave them; the artefact reports the plain names
    # the brief uses.
    for col, var in (("cap2023_share_at_building_cap", "share_at_building_cap"),
                     ("cap2023_share_with_contents", "share_with_contents")):
        v = sub[col].to_numpy(dtype=float)
        for d in sorted(pd.Series(dec).dropna().unique()):
            m = (dec == d)
            rows.append({"variable": var, "grouping": "fiar_decile", "group": f"D{int(d) + 1}",
                         "fiar_min": float(np.nanmin(q[m])), "fiar_max": float(np.nanmax(q[m])),
                         **_describe(v[m])})
        for label, m in (("below_tau", q < tau_hat), ("above_tau", q >= tau_hat)):
            rows.append({"variable": var, "grouping": "regime_frozen_tau", "group": label,
                         "fiar_min": float(np.nanmin(q[m])) if m.any() else np.nan,
                         "fiar_max": float(np.nanmax(q[m])) if m.any() else np.nan,
                         **_describe(v[m])})
        ok = np.isfinite(v) & np.isfinite(q)
        rho, p = stats.spearmanr(v[ok], q[ok])
        rows.append({"variable": var, "grouping": "spearman_vs_fiar", "group": "all",
                     "n": int(ok.sum()), "mean": np.nan, "median": np.nan,
                     "p25": np.nan, "p75": np.nan, "iqr": np.nan,
                     "spearman_rho": float(rho), "spearman_p": float(p),
                     "fiar_min": np.nan, "fiar_max": np.nan})
    out = pd.DataFrame(rows)
    out["tau_hat_frozen"] = tau_hat
    out["note"] = ("descriptive; cap shares are 2023 (baseline-year) policy composition and "
                   "FIAR is the frozen threshold variable; no model is fitted here")
    return out


# =============================================================
# TASK 3 -- CDI by cap-share bin
# =============================================================

def cap_bin(v: float) -> str:
    """The CAP_BINS label of a cap share, or 'missing'."""
    if not np.isfinite(v):
        return "missing"
    for lo, hi, label in CAP_BINS:
        if lo <= v < hi or (hi == np.inf and v >= lo):
            return label
    return "missing"


def task3_cdi_by_cap_bin(sub: pd.DataFrame, q_col: str, outcome: str = "CDI") -> pd.DataFrame:
    """CDI location and DIRECTION by 2023 cap-share bin, with the FIAR spread.

    The direction split is the point. CDI > 0 means coverage per policy FELL. A
    tract whose policies already sit on the statutory ceiling cannot buy more, so
    it can only move down or stay; if CDI > 0 concentrates in the high-cap bins,
    part of the measured decline is that one-sidedness rather than a behavioural
    response to burden.
    """
    rows: list[dict[str, Any]] = []
    b = sub["cap_bin"].to_numpy()
    y = sub[outcome].to_numpy(dtype=float)
    q = sub[q_col].to_numpy(dtype=float)
    cap_share = sub["cap2023_share_at_building_cap"].to_numpy(dtype=float)
    n_pol = sub["n_policies"].to_numpy(dtype=float)
    for label in [lbl for _, _, lbl in CAP_BINS] + ["missing"]:
        m = (b == label)
        if not m.any():
            continue
        yy, qq = y[m], q[m]
        fin = np.isfinite(yy)
        rows.append({
            "cap_bin": label, "n_tracts": int(m.sum()),
            "mean_CDI": float(np.nanmean(yy)), "median_CDI": float(np.nanmedian(yy)),
            "sd_CDI": float(np.nanstd(yy, ddof=1)) if int(fin.sum()) > 1 else np.nan,
            "share_CDI_positive_decline": float(np.mean(yy[fin] > 0)) if fin.any() else np.nan,
            "share_CDI_negative_increase": float(np.mean(yy[fin] < 0)) if fin.any() else np.nan,
            "share_CDI_exactly_zero": float(np.mean(yy[fin] == 0)) if fin.any() else np.nan,
            "fiar_mean": float(np.nanmean(qq)), "fiar_median": float(np.nanmedian(qq)),
            "fiar_p25": float(np.nanpercentile(qq, 25)),
            "fiar_p75": float(np.nanpercentile(qq, 75)),
            "mean_share_at_building_cap": float(np.nanmean(cap_share[m])),
            "mean_n_policies_2023": float(np.nanmean(n_pol[m])),
        })
    out = pd.DataFrame(rows)
    out["sign_convention"] = "CDI > 0 = coverage per policy FELL (erosion); CDI < 0 = it grew"
    out["bin_variable"] = "share_at_building_cap (2023, exact equality at $250,000)"
    return out


# =============================================================
# TASK 4 -- labelled sensitivities
# =============================================================

_RESULT_KEYS = ("n_tracts", "n_counties", "tau_hat", "beta_below", "beta_above",
                "delta_beta", "existence_p_raw", "slope_p_one_sided",
                "tau_ci_low", "tau_ci_high", "tau_ci_ok", "tau_ci_n_components",
                "alpha_below", "alpha_above", "estimation_ok")


def _row_from_result(r: dict[str, Any], sample: str, outcome_label: str,
                     note: str) -> dict[str, Any]:
    row: dict[str, Any] = {"sample": sample, "outcome": outcome_label, "note": note,
                           "estimand": VARIANT_ESTIMAND.get(outcome_label, "")}
    for k in _RESULT_KEYS:
        row[k] = r.get(k, np.nan)
    tau = pd.to_numeric(row["tau_hat"], errors="coerce")
    row["tau_hat_pct"] = 100.0 * float(tau) if np.isfinite(tau) else np.nan
    return row


def make_figure(t2: pd.DataFrame, t3: pd.DataFrame, sub: pd.DataFrame,
                tau: float) -> str:
    """Draw the two-panel cap figure and return its path."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 5.4))

    # Panel A -- every number read off the Task-2 artefact, not recomputed.
    dec = t2[(t2["variable"] == "share_at_building_cap")
             & (t2["grouping"] == "fiar_decile")].reset_index(drop=True)
    x = np.arange(len(dec))
    ax1.fill_between(x, dec["p25"], dec["p75"], color="#1f4e79", alpha=0.15, label="IQR")
    ax1.plot(x, dec["mean"], marker="o", color="#1f4e79", label="mean")
    ax1.plot(x, dec["median"], marker="s", ls="--", color="#a33", label="median")
    ax1.set_xticks(x)
    ax1.set_xticklabels(dec["group"], fontsize=8)
    ax1.set_xlabel("FIAR decile (low burden -> high burden)")
    ax1.set_ylabel("tract share of policies at the $250,000 building cap")
    ax1.set_title("A. Cap share by FIAR decile, 2023", fontsize=11, loc="left")

    hit = dec[(dec["fiar_min"] <= tau) & (dec["fiar_max"] >= tau)]
    if len(hit):
        i = int(hit.index[0])
        lo, hi = float(hit["fiar_min"].iloc[0]), float(hit["fiar_max"].iloc[0])
        frac = (tau - lo) / (hi - lo) if hi > lo else 0.5
        xt = i - 0.5 + frac
        ax1.axvline(xt, color="k", ls=":", lw=1.4)
        ax1.annotate(f"frozen tau-hat = {100 * tau:.2f}%", xy=(xt, ax1.get_ylim()[0]),
                     xytext=(4, 10), textcoords="offset points",
                     rotation=90, fontsize=8, va="bottom")
    ax1.legend(fontsize=8, frameon=False, loc="best")

    # Panel B -- CDI distribution by cap bin; counts and direction from Task 3.
    present = [o for _, _, o in CAP_BINS if (sub["cap_bin"] == o).any()]
    data = [sub.loc[sub["cap_bin"] == o, "CDI"].dropna().to_numpy() for o in present]
    bp = ax2.boxplot(data, tick_labels=present, showfliers=False, patch_artist=True,
                     medianprops={"color": "black"})
    for patch in bp["boxes"]:
        patch.set_facecolor("#cfe0ef")
    ax2.axhline(0.0, color="#a33", lw=1.0)
    ax2.set_xlabel("2023 share of policies at the building cap")
    ax2.set_ylabel("CDI  ( >0 = coverage per policy fell )")
    ax2.set_title("B. CDI by cap-share bin", fontsize=11, loc="left")
    # Headroom for the per-bin annotations, which otherwise sit on the tallest
    # whisker (the <25% bin's).
    lo, hi = ax2.get_ylim()
    ax2.set_ylim(lo, hi + 0.22 * (hi - lo))
    top = ax2.get_ylim()[1]
    for i, o in enumerate(present):
        r = t3[t3["cap_bin"] == o].iloc[0]
        ax2.annotate(f"n={int(r['n_tracts']):,}\n"
                     f"{100 * float(r['share_CDI_positive_decline']):.0f}% > 0",
                     xy=(i + 1, top), xytext=(0, -24), textcoords="offset points",
                     ha="center", fontsize=7.5)

    fig.suptitle("SQ2 diagnostic: the NFIP statutory coverage cap and the CDI threshold "
                 "(measurement only -- no exclusion applied)", fontsize=11.5)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    path = os.path.join(OUT_FIGS, "sq2_cap_share_diagnostic.png")
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path


def build_panel_with_cap_columns(th: Any, core_geo: Any, sq2_core: Any,
                                 proc_dir: str, nfip_path: str,
                                 ) -> tuple[pd.DataFrame, dict[int, pd.DataFrame]]:
    """The primary panel exactly as 10_SQ2_threshold.main() builds it, plus the
    cap shares, the below-cap means and the contents-only means merged on."""
    y0, y1 = th.OUTCOME_YEARS
    con = duckdb.connect()
    try:
        con.execute("SET memory_limit='3GB'")
        con.execute("SET threads=2")
        df_base, _ = th.build_base_panel(proc_dir)
        df, _ = th.assemble_outcomes(df_base, con, nfip_path)
        df = th.build_controls(df, proc_dir)

        register_unit_map(con, proc_dir, (y0, y1))          # C20: group by unit
        caps = {y: cap_aggregate_year(con, nfip_path, y, th, core_geo, sq2_core)
                for y in (y0, y1)}
        scoped = {y: scoped_coverage_means(con, nfip_path, y, th, core_geo, sq2_core)
                  for y in (y0, y1)}
    finally:
        con.close()

    df["weight"] = df["n_policies"].astype(float)
    df["cluster"] = df["county5"]

    # Every cap column is renamed with a cap2023_ prefix BEFORE the merge.
    # fiar_tract_2023.parquet already carries a column called
    # share_with_contents (07_acs_nfip_match writes it), so an unprefixed merge
    # suffixes one side to _x/_y and the downstream code silently reads whichever
    # one it happens to hit. Prefixing makes the provenance of each column
    # explicit and lets the collision guard below be an assertion rather than a
    # hope.
    cap_cols = ["share_at_building_cap", "share_with_contents",
                "share_at_contents_cap_among_contents", "mean_building_cov",
                "mean_contents_cov", "share_capped_below_replacement",
                "n_at_building_cap"]
    cap0 = caps[y0][["unit_id"] + cap_cols].rename(
        columns={c: f"cap2023_{c}" for c in cap_cols})
    clash = sorted(set(cap0.columns) & set(df.columns) - {"unit_id"})
    if clash:
        raise AssertionError(f"cap columns would collide with the panel: {clash}")
    df = df.merge(cap0, on="unit_id", how="left")

    # Cross-check against the contents share 07b already put on the unit panel
    # (share_contents, its baseline snapshot; C20). Same quantity, same year,
    # computed independently upstream: if these disagree, the two sides are not
    # counting the same in-force population and nothing below is comparable to
    # the primary run.
    if "share_contents" in df.columns:
        a = df["share_contents"].to_numpy(dtype=float)
        b = df["cap2023_share_with_contents"].to_numpy(dtype=float)
        ok = np.isfinite(a) & np.isfinite(b)
        worst = float(np.max(np.abs(a[ok] - b[ok]))) if ok.any() else 0.0
        print(f"  cross-check vs 07b's share_contents on the unit panel: "
              f"max |diff| = {worst:.3e} over {int(ok.sum()):,} units")
        if worst > 1e-9:
            raise AssertionError(
                f"contents share disagrees with 07b's unit panel by {worst:.3e}; "
                "the cap aggregate is not on the same in-force population as the panel")
    df["cap_bin"] = [cap_bin(v) for v in df["cap2023_share_at_building_cap"].to_numpy(dtype=float)]

    for year, tag in ((y0, "y0"), (y1, "y1")):
        s = scoped[year].rename(columns={
            "mean_cov_belowcap": f"mean_cov_belowcap_{tag}",
            "n_belowcap": f"n_belowcap_{tag}",
            "mean_cov_contents": f"mean_cov_contents_{tag}"})
        df = df.merge(s, on="unit_id", how="left")
    # A unit absent from the later year is a full exit: zero below-cap policies
    # there, not a missing value. The baseline leg is never filled -- a tract
    # missing from the baseline aggregate is not in the panel at all.
    df["n_belowcap_y1"] = df["n_belowcap_y1"].fillna(0.0)

    # Same sign convention as CDI: positive = coverage per policy fell.
    df["CDI_belowcap"] = ((df["mean_cov_belowcap_y0"] - df["mean_cov_belowcap_y1"])
                          / df["mean_cov_belowcap_y0"])
    df["CDI_contents"] = ((df["mean_cov_contents_y0"] - df["mean_cov_contents_y1"])
                          / df["mean_cov_contents_y0"])
    return df, caps


def _outputs_written(out_tables: str, figure: str, base_dir: str) -> list[str]:
    """Every file this diagnostic's table directory holds after the run, plus its
    figure, project-relative (the manifest's outputs). The directory is the
    diagnostic's own, so nothing of another stage is listed."""
    import core_io
    files = sorted(os.path.join(out_tables, f) for f in os.listdir(out_tables)
                   if not f.endswith("_manifest.json"))
    return [core_io.project_relative(p, base_dir) for p in files + [figure]]


def stage_inputs(base_dir: str = BASE_DIR) -> list[Any]:
    """Every file this diagnostic reads (D4.7b), as core_io.StageInput records:
    10_SQ2_threshold's own declaration - the panel and 07b's unit map are built
    through 10's builders - plus 10's summary (the frozen CDI fit). The
    manifest records the declaration."""
    import core_io
    th = _load_numeric_module("_th10_for_cap_inputs", "10_SQ2_threshold.py")
    return [
        *th.stage_inputs(base_dir),
        core_io.StageInput(
            path=os.path.join(base_dir, "output", "tables", "sq2", "primary",
                              "threshold_h3_summary.csv"),
            produced_by="10_SQ2_threshold.py"),
    ]


def main() -> None:
    """Run the cap diagnostic tasks and write their tables and figure."""
    started = time.time()
    os.makedirs(OUT_TABLES, exist_ok=True)
    os.makedirs(OUT_FIGS, exist_ok=True)

    th = _load_numeric_module("_th10", "10_SQ2_threshold.py")
    register_variant_outcomes(th)
    import core_geo
    import core_io
    import sq2_core

    proc_dir = os.path.join(BASE_DIR, th.PROCESSED_DATA_DIR)
    nfip_path = os.path.join(proc_dir, th.NFIP_ANALYSIS_FILENAME)
    y0, y1 = th.OUTCOME_YEARS
    q_col, _premium = th.FIAR_DEFINITION_COLS["CBO"]

    print("=" * 74)
    print("PHASE 0 -- the definitions this diagnostic runs under")
    print("=" * 74)
    print(f"  in-force predicate {y0}: {sq2_core.in_force_sql(y0)}")
    print(f"  CDI = -(cov_mean_{y1} - cov_mean_{y0}) / cov_mean_{y0}")
    print("  cov_mean = mean(totalBuildingInsuranceCoverage "
          "+ COALESCE(totalContentsInsuranceCoverage, 0)) per in-force policy")
    print(f"  caps (component-wise): building ${BUILDING_CAP:,}  contents ${CONTENTS_CAP:,}")

    print("\n" + "=" * 74)
    print("Rebuilding the primary panel and the cap aggregates")
    print("=" * 74)
    df, caps = build_panel_with_cap_columns(th, core_geo, sq2_core, proc_dir, nfip_path)

    print("\n" + "=" * 74)
    print("TASK 1 -- cap shares, policy -> tract, both years")
    print("=" * 74)
    for year in (y0, y1):
        cap = caps[year]
        path = os.path.join(OUT_TABLES, f"sq2_cap_shares_tract_{year}.parquet")
        cap.to_parquet(path, index=False)
        n_pol = float(cap["n_policies"].sum())
        print(f"  {year}: {len(cap):,} tracts, {int(n_pol):,} policies")
        print(f"     pooled share at building cap                  = "
              f"{cap['n_at_building_cap'].sum() / n_pol:.5f}")
        print(f"     pooled share with contents cover              = "
              f"{cap['n_with_contents'].sum() / n_pol:.5f}")
        print(f"     pooled share at contents cap | has contents   = "
              f"{cap['n_at_contents_cap'].sum() / float(cap['n_with_contents'].sum()):.5f}")
        n_rc = float(cap["n_at_cap_with_replacement_cost"].sum())
        w = cap["n_at_cap_with_replacement_cost"].to_numpy(dtype=float)
        s = cap["share_capped_below_replacement"].to_numpy(dtype=float)
        ok = np.isfinite(s) & (w > 0)
        print(f"     at-cap policies with a usable replacement cost = {int(n_rc):,}")
        print(f"     of those, replacement cost ABOVE the cap       = "
              f"{float((s[ok] * w[ok]).sum() / w[ok].sum()):.5f}  "
              f"(capped AND underinsured)")
        print(f"     -> {os.path.relpath(path, BASE_DIR)}")

    sub_cdi, meta_cdi = th.prepare_outcome_sample(df, "CDI", q_col)
    print(f"\n  CDI estimation sample rebuilt: n = {len(sub_cdi):,} tracts")

    frozen = pd.read_csv(os.path.join(BASE_DIR, "output", "tables", "sq2", "primary",
                                      "threshold_h3_summary.csv"))
    fz = frozen[frozen["outcome"] == "CDI"].iloc[0]
    tau_frozen = float(fz["tau_hat"])
    lo_pct, hi_pct = 100.0 * float(fz["tau_ci_low"]), 100.0 * float(fz["tau_ci_high"])
    print(f"  frozen CDI tau_hat = {100 * tau_frozen:.4f}%   "
          f"LR outer envelope [{lo_pct:.4f}%, {hi_pct:.4f}%]")
    print(f"  CDI-panel tracts with no 2023 cap share: "
          f"{int(sub_cdi['cap2023_share_at_building_cap'].isna().sum())}")

    print("\n" + "=" * 74)
    print("TASK 2 -- does the cap share fall with FIAR?")
    print("=" * 74)
    t2 = task2_cap_share_by_fiar(sub_cdi, q_col, tau_frozen)
    p2 = os.path.join(OUT_TABLES, "sq2_cap_share_by_fiar.csv")
    t2.to_csv(p2, index=False, lineterminator="\n")
    with pd.option_context("display.width", 200, "display.max_columns", 30):
        print(t2[t2["grouping"] != "spearman_vs_fiar"][
            ["variable", "grouping", "group", "n", "mean", "median", "p25", "p75",
             "iqr", "fiar_min", "fiar_max"]].to_string(index=False))
        print()
        print(t2[t2["grouping"] == "spearman_vs_fiar"][
            ["variable", "n", "spearman_rho", "spearman_p"]].to_string(index=False))
    print(f"  -> {os.path.relpath(p2, BASE_DIR)}")

    print("\n" + "=" * 74)
    print("TASK 3 -- censoring of CDI by cap share")
    print("=" * 74)
    t3 = task3_cdi_by_cap_bin(sub_cdi, q_col)
    p3 = os.path.join(OUT_TABLES, "sq2_cdi_by_cap_bin.csv")
    t3.to_csv(p3, index=False, lineterminator="\n")
    with pd.option_context("display.width", 230, "display.max_columns", 30):
        print(t3.drop(columns=["sign_convention", "bin_variable"]).to_string(index=False))
    print(f"  -> {os.path.relpath(p3, BASE_DIR)}")

    print("\n" + "=" * 74)
    print(f"TASK 4 -- labelled sensitivities (free tau, n_boot={N_BOOT_DIAG})")
    print("=" * 74)
    rows: list[dict[str, Any]] = [{
        "sample": "PRIMARY (frozen run, FINAL_N_BOOT)", "outcome": "CDI",
        "note": "read from output/tables/sq2/primary/threshold_h3_summary.csv; NOT re-estimated "
                "here",
        "estimand": VARIANT_ESTIMAND["CDI"],
        **{k: fz.get(k, np.nan) for k in _RESULT_KEYS},
        "tau_hat_pct": 100.0 * tau_frozen}]

    r_ref = th.estimate_outcome_h3("CDI", sub_cdi, q_col, N_BOOT_DIAG,
                                   th.RANDOM_SEED, meta_cdi)
    rows.append(_row_from_result(
        r_ref, f"PRIMARY re-estimated (n_boot={N_BOOT_DIAG})", "CDI",
        "same sample as the frozen run; only the bootstrap size differs -- this is the "
        "row the sensitivities below should be compared against"))
    print(f"  primary re-estimated : n={r_ref['n_tracts']:,}  "
          f"tau={100 * r_ref['tau_hat']:.4f}%  dbeta={r_ref['delta_beta']:+.4f}")

    cond_note = ("SENSITIVITY ONLY: this sample is conditioned on a function of the level "
                 "of the coverage variable the CDI outcome is built from, so it is not an "
                 "exogenous subsample and its tau is not an alternative estimate of the "
                 "primary estimand")

    mask_a = (sub_cdi["cap2023_share_at_building_cap"] < 0.50).to_numpy()
    for tag, mask, note in (
        ("S-a: 2023 share_at_building_cap < 0.50", mask_a, cond_note),
        ("S-b: 2023 share_at_building_cap >= 0.50", ~mask_a, cond_note),
    ):
        s = sub_cdi[mask].copy()
        meta = {"n_before_completeness_filter": len(s), "n_full_exit_retained": 0}
        r = th.estimate_outcome_h3("CDI", s, q_col, N_BOOT_DIAG, th.RANDOM_SEED, meta)
        rows.append(_row_from_result(r, tag, "CDI", note))
        print(f"  {tag:<42}: n={r['n_tracts']:,}  tau={100 * r['tau_hat']:.4f}%  "
              f"dbeta={r['delta_beta']:+.4f}")

    floor = th.MIN_POLICIES_BOTH_YEARS
    sc_mask = ((df["n_belowcap_y0"] >= floor) & (df["n_belowcap_y1"] >= floor)
               & np.isfinite(df["CDI_belowcap"]) & np.isfinite(df[q_col])).to_numpy()
    s_c = df[sc_mask].copy()
    meta_c = {"n_before_completeness_filter": len(s_c), "n_full_exit_retained": 0}
    r_c = th.estimate_outcome_h3("CDI_belowcap", s_c, q_col, N_BOOT_DIAG,
                                 th.RANDOM_SEED, meta_c)
    rows.append(_row_from_result(
        r_c, f"S-c: CDI from below-cap policies only (>= {floor} such policies in both years)",
        "CDI_belowcap",
        cond_note + "; at-cap policies excluded at POLICY level in each year, then tract means"))
    print(f"  S-c below-cap policies only               : n={r_c['n_tracts']:,}  "
          f"tau={100 * r_c['tau_hat']:.4f}%  dbeta={r_c['delta_beta']:+.4f}")

    sub_d, meta_d = th.prepare_outcome_sample(df, "CDI_contents", q_col)
    r_d = th.estimate_outcome_h3("CDI_contents", sub_d, q_col, N_BOOT_DIAG,
                                 th.RANDOM_SEED, meta_d)
    rows.append(_row_from_result(
        r_d, "S-d: outcome = contents-coverage change alone", "CDI_contents",
        "contents counted as $0 where none was purchased, matching "
        "10_SQ2_indicators._coverage_expr('contents'); same >=10-in-both-years floor as "
        "the primary CDI sample; this sample is NOT conditioned on any cap quantity"))
    print(f"  S-d contents-coverage change alone        : n={r_d['n_tracts']:,}  "
          f"tau={100 * r_d['tau_hat']:.4f}%  dbeta={r_d['delta_beta']:+.4f}")

    t4 = pd.DataFrame(rows)
    t4["n_boot_diagnostic"] = N_BOOT_DIAG
    t4["frozen_lr_envelope_low_pct"] = lo_pct
    t4["frozen_lr_envelope_high_pct"] = hi_pct
    t4["tau_inside_frozen_envelope"] = ((t4["tau_hat_pct"] >= lo_pct)
                                        & (t4["tau_hat_pct"] <= hi_pct))
    t4["envelope_note"] = ("the frozen CDI LR set is 39 DISCONNECTED components; "
                           "[low, high] is its OUTER envelope only, so being inside it "
                           "is a weak statement and interior values were rejected")
    p4 = os.path.join(OUT_TABLES, "sq2_cap_sensitivity.csv")
    t4.to_csv(p4, index=False, lineterminator="\n")
    with pd.option_context("display.width", 250, "display.max_columns", 40):
        print()
        print(t4[["sample", "outcome", "n_tracts", "tau_hat_pct", "beta_below",
                  "beta_above", "delta_beta", "existence_p_raw", "slope_p_one_sided",
                  "tau_inside_frozen_envelope"]].to_string(index=False))
    print(f"  -> {os.path.relpath(p4, BASE_DIR)}")

    print("\n" + "=" * 74)
    print("TASK 5 -- figure")
    print("=" * 74)
    fig_path = make_figure(t2, t3, sub_cdi, tau_frozen)
    print(f"  -> {os.path.relpath(fig_path, BASE_DIR)}")

    extra = {
        "script": "scripts/sq2_cap_diagnostic.py",
        # tests/test_environment_agreement.py reads EVERY manifest under output/
        # and asks which interpreter produced it. A diagnostic manifest is not
        # exempt: an artefact that cannot name its environment cannot be
        # attributed to one.
        "environment": core_io.environment_info(),
        "status": ("DIAGNOSTIC -- measurement and labelled sensitivity only; no filter "
                   "added anywhere, no primary artefact rewritten"),
        "building_cap_usd": BUILDING_CAP,
        "contents_cap_usd": CONTENTS_CAP,
        "cap_authority": ("42 U.S.C. 4013; component-wise, never evaluated on the "
                          "$350,000 sum"),
        "in_force_predicate_y0": sq2_core.in_force_sql(y0),
        "in_force_predicate_y1": sq2_core.in_force_sql(y1),
        "cdi_definition": ("CDI = -(cov_mean_y1 - cov_mean_y0)/cov_mean_y0 with cov_mean "
                           "= mean(totalBuildingInsuranceCoverage + "
                           "COALESCE(totalContentsInsuranceCoverage,0)) per in-force policy"),
        "frozen_cdi_tau_hat": tau_frozen,
        "frozen_cdi_lr_envelope_pct": [lo_pct, hi_pct],
        "n_boot_diagnostic": N_BOOT_DIAG,
        "n_cdi_panel": int(len(sub_cdi)),
        "outputs": [os.path.relpath(p, BASE_DIR) for p in
                    [os.path.join(OUT_TABLES, f"sq2_cap_shares_tract_{y}.parquet")
                     for y in (y0, y1)] + [p2, p3, p4, fig_path]],
    }
    # D4.1 (parked 2026-08-21; F-50): a core_io.stage_manifest like every stage's -
    # executed_utc, git block, input and output hashes, the figure's sha256.
    for key in ("script", "environment", "outputs"):
        extra.pop(key, None)
    manifest = core_io.stage_manifest(
        analysis="SQ2 coverage-cap diagnostic (measurement and labelled sensitivity)",
        script="scripts/sq2_cap_diagnostic.py", base_dir=BASE_DIR,
        input_paths=[i.path for i in stage_inputs(BASE_DIR) if os.path.exists(i.path)],
        outputs=_outputs_written(OUT_TABLES, fig_path, BASE_DIR),
        runtime_seconds=time.time() - started,
        git=core_io.git_state(BASE_DIR), seed=None,
        extra={**extra, "figure_sha256": core_io.figure_hashes([fig_path], BASE_DIR)})
    core_io.write_manifest(os.path.join(OUT_TABLES, "sq2_cap_diagnostic_manifest.json"),
                           manifest, BASE_DIR)
    print("\nDone.")


if __name__ == "__main__":
    main()
