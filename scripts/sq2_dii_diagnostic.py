"""sq2_dii_diagnostic.py - the SQ2 DII diagnostic

PURPOSE   Asks whether DII as measured could show a threshold: code scale,
          floor and ceiling, lender restrictions, panel turnover. Measurement
          only.
INPUTS    data/processed/acs_analysis_<year>.parquet  <- 06
          data/processed/fiar_tract_B19013_<year>.parquet  <- 09
          data/processed/nfip_sfh_analysis.parquet  <- 03
          data/processed/threshold_h3_residual_diagnostics_DII_FIAR_censoring_controls.parquet
              <- 10_SQ2_threshold
          data/processed/tract_units_<year>_<year>.parquet  <- 07b
          data/processed/unit_panel_<year>_<year>.parquet  <- 07b
          data/raw/FimaNfipPoliciesV2.parquet  <- raw download
          data/raw/acs22_cousub22_tract22_st09.txt  <- raw download
          data/raw/tab20_tract20_tract10_natl.txt  <- raw download
          output/tables/sq2/diagnostics/hls_mandatory_points/sq2_hls_mandatory_points.csv
              <- sq2_hls
          output/tables/sq2/primary/threshold_h3_summary.csv  <- 10_SQ2_threshold
            10_SQ2_threshold's own inputs (the panel through 10's builders), the raw
            extract (D7), its summary and the DII thesis-primary residual diagnostics
            (D9); stage_inputs (D4.7b)
OUTPUTS   output/figures/diagnostics/sq2_dii_diagnostic.png
          output/tables/sq2/diagnostics/dii/sq2_dii_binned_means.csv
          output/tables/sq2/diagnostics/dii/sq2_dii_by_mortgage_share.csv
          output/tables/sq2/diagnostics/dii/sq2_dii_cdi_substitution.csv
          output/tables/sq2/diagnostics/dii/sq2_dii_code_distribution.csv
          output/tables/sq2/diagnostics/dii/sq2_dii_diagnostic_manifest.json
          output/tables/sq2/diagnostics/dii/sq2_dii_floor_ceiling_by_fiar.csv
          output/tables/sq2/diagnostics/dii/sq2_dii_floor_ceiling_tract_<year>.parquet
          output/tables/sq2/diagnostics/dii/sq2_dii_granularity.csv
          output/tables/sq2/diagnostics/dii/sq2_dii_lowess.csv
          output/tables/sq2/diagnostics/dii/sq2_dii_new_business.csv
          output/tables/sq2/diagnostics/dii/sq2_dii_residual_structure.csv
          output/tables/sq2/diagnostics/dii/sq2_dii_sensitivity.csv
RUN       python scripts/sq2_dii_diagnostic.py - a measurement record, not
          re-run; test_sq2_controls compares 10's censoring shares with its
          tract file
REGISTER  C20; CL-4.7; D8; D4.1 (parked 2026-08-21: classification below)

WHICH PART DEPENDS ON THE FIT (D4.1, read from the code; parked 2026-08-21)
  part  depends on the frozen DII fit?   what it reads of the fit
  D1    no  (fit-free)                    the deductible codes of the sample only
  D2    YES                               FIAR bins split at the frozen tau_hat
  D3    no  (fit-free)                    code granularity of the sample
  D4    YES                               the frozen alpha/beta below and above
  D5    no  (fit-free)                    DII and CDI of the same sample
  D6    YES                               bins split at the frozen tau_hat
  D7    no  (fit-free)                    the B25091 mortgage share of the sample
  D8    YES (it re-estimates)             compares with the frozen row
  D9    YES - already the thesis-primary DII cell (2026-08-21)
  D2, D4, D6 and D8 describe the FIAR/bivariate DII cell (pinned 2026-08-21);
  re-pointing them at the thesis-primary cell is a re-run of this script with
  the cell selection changed, not done here: the script is a measurement record.

SQ2 DII diagnostic -- MEASUREMENT ONLY.

DII is the one H3 outcome with no threshold evidence: existence p = 0.377, an LR
confidence set that spans the FULL admissible support, and beta_above = -0.007.
Before "no effect" is concluded, this script asks whether DII AS MEASURED could
show one. It is built from

  * a DISCRETE deductible code scale (six codes occur in this sample),
  * with a floor and a ceiling that most policies sit on,
  * under lender restrictions this project observes only through a proxy,
  * from policies that are not the same individuals in both years.

Each of those is measured here. Nothing is concluded and nothing is recommended.

C20 (95b925a; CL-4.7). The threshold panel is keyed by 07b's unit_id, so every
per-tract aggregate below is grouped by UNIT: the policy rows are joined to 07b's
tract_units map (sq2_cap_diagnostic.register_unit_map; Connecticut's legacy
aliases are rows of the map) before GROUP BY, as 07b builds its unit panel. The
mortgage share is the ratio of ACS counts summed over a unit's 2020 member
tracts. Output files keep their names; their key column is unit_id.

THIS SCRIPT CHANGES NOTHING. No constant, filter or artefact of
10_SQ2_threshold.py / 10b_SQ2_robustness.py is touched; both are imported and
called as they stand. Writes go only to output/tables/sq2/diagnostics/dii/ and
output/figures/diagnostics/.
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

# The one deductible code -> USD table (F-125).
import nfip_universes  # noqa: E402

OUT_TABLES = os.path.join(BASE_DIR, "output", "tables", "sq2", "diagnostics", "dii")
OUT_FIGS = os.path.join(BASE_DIR, "output", "figures", "diagnostics")

N_BOOT_DIAG = 500
N_VIGINTILES = 20
LOWESS_FRAC = 0.3

# The floor is the EMPIRICAL MODE, not a statutory minimum: the NFIP Flood
# Insurance Manual is not in this project (Phase 0.3), so the applicable minimum
# by coverage amount and pre-FIRM status cannot be quoted and is not
# reconstructed from memory. $1,250 (code F) is the modal building deductible in
# the 2023 in-force sample. Policies BELOW it exist (code 1 = $1,000), so this is
# a mode, not a bound, and the artefacts carry both readings side by side.
FLOOR_USD_EMPIRICAL = 1_250.0
# Highest building deductible that occurs in this sample. The schedule also
# defines B/C/D/E ($15k-$50k); none of them occurs on an in-force SFH policy in
# either year, which the artefact records rather than assumes.
CEILING_USD_EMPIRICAL = 10_000.0


def _load_numeric_module(name: str, filename: str, directory: str = SRC_DIR):
    spec = importlib.util.spec_from_file_location(name, os.path.join(directory, filename))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def register_variant_outcomes(th: Any) -> None:
    """Register the diagnostic outcome names on THIS PROCESS'S module object.

    estimate_outcome_h3() labels its result through H3_OUTCOME_LABEL[outcome] and
    H3_OUTCOME_SAMPLE[outcome], which carry CER/CDI/DII only. Both dicts are
    display strings; nothing here changes an estimator or a sample rule
    (apply_outcome_base_filters branches on the literal name "CER", so every
    variant takes the same intensive-margin floors DII takes). Writes nothing to
    src/.
    """
    floor, y0, y1 = th.MIN_POLICIES_BOTH_YEARS, *th.OUTCOME_YEARS
    intensive = (f"intensive margin: survivor tracts with >= {floor} "
                 f"in-force policies in BOTH {y0} and {y1}")
    for name, label in (
        ("DII_building", "Deductible Increase Index, building only (DIAGNOSTIC)"),
        ("DII_contents", "Deductible Increase Index, contents only (DIAGNOSTIC)"),
    ):
        th.H3_OUTCOME_LABEL.setdefault(name, label)
        th.H3_OUTCOME_SAMPLE.setdefault(name, intensive)


# =============================================================
# DEDUCTIBLE AGGREGATES
# =============================================================

def _ded_case(code_col: str, ded_usd: dict[str, float]) -> str:
    """Code -> USD CASE expression built from nfip_universes.DEDUCTIBLE_USD itself.

    Not a second copy of the schedule: the map is passed in, so a change there
    changes this and the primary pipeline together, which is what
    tests/test_sq2_dii_diagnostic.py pins.
    """
    return ("CASE " + " ".join(f"WHEN {code_col} = '{c}' THEN {v}"
                               for c, v in ded_usd.items()) + " ELSE NULL END")


#: Deductible columns 07b's unit panel also carries (C20), replaced by this
#: script's computation in build_panel.
UNIT_PANEL_TWINS: tuple[str, ...] = ("n_ded_b", "n_ded_c", "share_at_min_deductible",
                                     "share_at_max_deductible", "share_below_mode")


def _capmod() -> Any:
    """scripts/sq2_cap_diagnostic.py, for the C20 unit map (register_unit_map,
    unit_join_sql, UNIT_MAP_VIEW): one definition of the unit join for both
    diagnostics."""
    if "_cap_diag_for_units" not in sys.modules:
        _load_numeric_module("_cap_diag_for_units", "sq2_cap_diagnostic.py",
                             directory=os.path.dirname(os.path.abspath(__file__)))
    return sys.modules["_cap_diag_for_units"]


def code_distribution(con: duckdb.DuckDBPyConnection, nfip_path: str, year: int,
                      sq2_core: Any) -> pd.DataFrame:
    """D1: policy-level code distribution for both code columns, one year."""
    where_sql = sq2_core.in_force_sql(year)
    p = nfip_path.replace("'", "''")
    frames = []
    for col, kind in (("buildingDeductibleCode", "building"),
                      ("contentsDeductibleCode", "contents")):
        q = f"""
        SELECT {col} AS code, COUNT(*) AS n_policies,
               SUM(CASE WHEN COALESCE(totalContentsInsuranceCoverage,0) > 0
                        THEN 1 ELSE 0 END) AS n_with_contents_cover
        FROM read_parquet('{p}') WHERE {where_sql} GROUP BY 1
        """
        d = con.execute(q).df()
        d["code_column"] = col
        d["kind"] = kind
        frames.append(d)
    out = pd.concat(frames, ignore_index=True)
    out["year"] = year
    out["usd"] = out["code"].map(nfip_universes.DEDUCTIBLE_USD)
    out["is_gfip_code_H"] = out["code"].eq("H")
    out["share"] = out.groupby("code_column")["n_policies"].transform(lambda s: s / s.sum())
    return out


def deductible_tract_aggregate(con: duckdb.DuckDBPyConnection, nfip_path: str, year: int,
                               th: Any, core_geo: Any, sq2_core: Any) -> pd.DataFrame:
    """D2/D3 tract aggregate, on the SAME in-force population and tract key the
    CER/CDI/DII panels use.

    Carries, per tract:
      n_policies, n_ded_b (known building code), n_ded_c (contents holders with a
      known contents code), the floor/ceiling/interior shares on the BUILDING
      deductible, mean building / contents / combined deductible in USD, and the
      distinct-USD multiset summary D3 needs (min adjacent step within the
      tract's own code mix).
    """
    where_sql = sq2_core.in_force_sql(year)
    p = nfip_path.replace("'", "''")
    bcase = _ded_case("buildingDeductibleCode", nfip_universes.DEDUCTIBLE_USD)
    ccase = _ded_case("contentsDeductibleCode", nfip_universes.DEDUCTIBLE_USD)
    # The COMBINED per-policy deductible, replicated from sq2_core exactly:
    # building$ + (contents$ COALESCEd to 0, ONLY when contents cover > 0);
    # NULL exactly when the BUILDING code is NULL/unmapped.
    kcase = (f"{bcase} + CASE WHEN totalContentsInsuranceCoverage > 0 "
             f"THEN COALESCE({ccase}, 0) ELSE 0 END")
    q = f"""
    SELECT
        m.unit_id AS unit_id,
        COUNT(*)                                            AS n_policies,
        SUM(CASE WHEN ({bcase}) IS NOT NULL THEN 1 ELSE 0 END)  AS n_ded_b,
        SUM(CASE WHEN totalContentsInsuranceCoverage > 0
                      AND ({ccase}) IS NOT NULL THEN 1 ELSE 0 END) AS n_ded_c,
        AVG({bcase})                                        AS mean_ded_building,
        AVG({kcase})                                        AS mean_ded_combined,
        AVG(CASE WHEN totalContentsInsuranceCoverage > 0 THEN {ccase} ELSE NULL END)
                                                            AS mean_ded_contents,
        -- floor / ceiling / interior on the BUILDING deductible, over policies
        -- with a KNOWN building code (the denominator the DII means use)
        AVG(CASE WHEN ({bcase}) IS NULL THEN NULL
                 WHEN ({bcase}) = {FLOOR_USD_EMPIRICAL} THEN 1.0 ELSE 0.0 END)
                                                            AS share_at_min_deductible,
        AVG(CASE WHEN ({bcase}) IS NULL THEN NULL
                 WHEN ({bcase}) = {CEILING_USD_EMPIRICAL} THEN 1.0 ELSE 0.0 END)
                                                            AS share_at_max_deductible,
        AVG(CASE WHEN ({bcase}) IS NULL THEN NULL
                 WHEN ({bcase}) > {FLOOR_USD_EMPIRICAL}
                      AND ({bcase}) < {CEILING_USD_EMPIRICAL} THEN 1.0 ELSE 0.0 END)
                                                            AS share_interior,
        -- the mode is not a bound: policies strictly BELOW it are counted too
        AVG(CASE WHEN ({bcase}) IS NULL THEN NULL
                 WHEN ({bcase}) < {FLOOR_USD_EMPIRICAL} THEN 1.0 ELSE 0.0 END)
                                                            AS share_below_mode,
        MIN({bcase})                                        AS min_ded_building,
        MAX({bcase})                                        AS max_ded_building,
        COUNT(DISTINCT {bcase})                             AS n_distinct_ded_building,
        LIST(DISTINCT {bcase})                              AS distinct_ded_building
    FROM {_capmod().unit_join_sql(p)} WHERE {where_sql} GROUP BY m.unit_id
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

    df["year"] = year
    return df


def min_adjacent_step(distinct_usd: Any, global_steps: np.ndarray) -> float:
    """D3: smallest USD move available WITHIN a tract's own observed code mix.

    A tract whose policies all carry one code has no step of its own; the
    smallest step anywhere in the sample's code ladder is used instead and the
    caller records that substitution in its own column, so the two cases are
    never silently pooled.
    """
    v = np.array([x for x in (distinct_usd if distinct_usd is not None else [])
                  if x is not None and np.isfinite(x)], dtype=float)
    v = np.unique(v)
    if len(v) >= 2:
        return float(np.min(np.diff(v)))
    return float(np.min(global_steps)) if len(global_steps) else float("nan")


# =============================================================
# BINNED MEANS (D4)
# =============================================================

def summary_primary_cell(summary: pd.DataFrame, outcome: str) -> pd.Series:
    """The THESIS-PRIMARY cell for *outcome*, taken from the summary's own flag.

    The primary specification is D-E's decision and lives in
    10_SQ2_threshold.PRIMARY_SPECIFICATION; `is_thesis_primary_cell` is that
    decision written onto the row. Reading the flag rather than naming
    "censoring_controls" here means this file follows the decision if it moves,
    instead of continuing to describe whatever was primary on the day it was
    written. Raises if the flag does not identify exactly one row.
    """
    m = summary[(summary["outcome"] == outcome)
                & summary["is_thesis_primary_cell"].astype(bool)]
    if len(m) != 1:
        raise RuntimeError(
            f"{outcome}: is_thesis_primary_cell marks {len(m)} rows, expected 1. "
            f"threshold_h3_summary.csv does not identify a primary cell, and this "
            f"diagnostic will not choose one for it.")
    return m.iloc[0]


def _select_cell(summary: pd.DataFrame, outcome: str, threshold_variable: str,
                 specification: str, label: str) -> pd.Series:
    """Take EXACTLY the named cell out of threshold_h3_summary.csv, or raise.

    The summary has carried twelve rows since D-F (two threshold candidates x
    three outcomes x two specifications). Any selection narrower than all three
    keys -- `[outcome == "DII"].iloc[0]` being the one this file used -- picks a
    cell by write order. There is NO FALLBACK: a diagnostic that quietly analyses
    a different specification than the one it names is worse than one that stops.
    """
    m = summary[(summary["outcome"] == outcome)
                & (summary["threshold_variable"] == threshold_variable)
                & (summary["specification"] == specification)]
    if len(m) != 1:
        raise RuntimeError(
            f"{label}: expected exactly one summary row for "
            f"{outcome}/{threshold_variable}/{specification}, found {len(m)}. "
            f"Re-run 10_SQ2_threshold.py; this diagnostic does not guess a cell.")
    return m.iloc[0]


def _hc0_mean_ci(y: np.ndarray) -> tuple[float, float, float, float]:
    """Mean with its HC0 standard error and 95% normal CI.

    HC0 on a constant-only design is sqrt(sum(e^2))/n, i.e. the POPULATION sd
    over sqrt(n) -- not the ddof=1 sample sd. Spelled out rather than
    approximated so the interval matches the estimator named in the artefact.
    """
    y = y[np.isfinite(y)]
    n = len(y)
    if n == 0:
        return (np.nan,) * 4
    m = float(y.mean())
    if n == 1:
        return m, np.nan, np.nan, np.nan
    se = float(np.sqrt(np.sum((y - m) ** 2)) / n)
    return m, se, m - 1.96 * se, m + 1.96 * se


def binned_means(sub: pd.DataFrame, q_col: str, outcomes: list[str],
                 n_bins: int = N_VIGINTILES) -> pd.DataFrame:
    """Mean and CI of each outcome per quantile bin of *q_col*."""
    rows: list[dict[str, Any]] = []
    q = sub[q_col].to_numpy(dtype=float)
    binid = pd.qcut(sub[q_col], n_bins, labels=False, duplicates="drop").to_numpy()
    for outcome in outcomes:
        if outcome not in sub.columns:
            continue
        y = sub[outcome].to_numpy(dtype=float)
        for b in sorted(pd.Series(binid).dropna().unique()):
            m = (binid == b)
            yy = y[m & np.isfinite(y)]
            mean, se, lo, hi = _hc0_mean_ci(yy)
            rows.append({
                "outcome": outcome, "bin": int(b) + 1, "n": int(len(yy)),
                "fiar_min": float(np.nanmin(q[m])), "fiar_max": float(np.nanmax(q[m])),
                "fiar_mean": float(np.nanmean(q[m])), "fiar_median": float(np.nanmedian(q[m])),
                "mean": mean, "hc0_se": se, "ci_low": lo, "ci_high": hi,
                "median": float(np.nanmedian(yy)) if len(yy) else np.nan,
            })
    out = pd.DataFrame(rows)
    out["ci_method"] = "mean +/- 1.96 * HC0 SE (constant-only design)"
    out["n_bins_requested"] = n_bins
    return out


def lowess_curve(sub: pd.DataFrame, q_col: str, outcome: str,
                 frac: float = LOWESS_FRAC) -> pd.DataFrame:
    """LOWESS of *outcome* on FIAR, computed TWICE and labelled.

    statsmodels' lowess defaults to it=3 ROBUSTIFYING iterations, which
    iteratively downweight large residuals. On a variable with a heavy tail --
    and DII has one, since a deductible can multiply while it cannot fall below
    the floor -- that estimates something much closer to a conditional MEDIAN
    than to E[y|x], and it plots well below the binned means it would be set
    beside. Both are returned:

      lowess_mean    it=0, no robustifying -- the local-linear estimate of E[y|x],
                     which is the curve the binned means are comparable to;
      lowess_robust  it=3, the library default, kept so the difference between
                     the two is visible in the artefact rather than being a
                     silent choice made in the plotting code.
    """
    from statsmodels.nonparametric.smoothers_lowess import lowess
    d = sub[[q_col, outcome]].dropna()
    y = d[outcome].to_numpy(dtype=float)
    x = d[q_col].to_numpy(dtype=float)
    mean_fit = lowess(y, x, frac=frac, it=0, return_sorted=True)
    robust_fit = lowess(y, x, frac=frac, it=3, return_sorted=True)
    return pd.DataFrame({
        "fiar": mean_fit[:, 0],
        "lowess_mean": mean_fit[:, 1],
        "lowess_robust": robust_fit[:, 1],
        "outcome": outcome,
        "frac": frac,
    })


# =============================================================
# PANEL ASSEMBLY
# =============================================================

def build_panel(th: Any, core_geo: Any, sq2_core: Any, capmod: Any,
                proc_dir: str, nfip_path: str) -> dict[str, Any]:
    """The primary panel exactly as 10_SQ2_threshold.main() builds it, plus every
    diagnostic column this script needs."""
    y0, y1 = th.OUTCOME_YEARS
    con = duckdb.connect()
    try:
        con.execute("SET memory_limit='3GB'")
        con.execute("SET threads=2")
        df_base, _ = th.build_base_panel(proc_dir)
        df, _ = th.assemble_outcomes(df_base, con, nfip_path)
        df = th.build_controls(df, proc_dir)

        codes = pd.concat([code_distribution(con, nfip_path, y, sq2_core) for y in (y0, y1)],
                          ignore_index=True)
        tu = capmod.register_unit_map(con, proc_dir, (y0, y1))      # C20: group by unit
        ded = {y: deductible_tract_aggregate(con, nfip_path, y, th, core_geo, sq2_core)
               for y in (y0, y1)}
        caps = {y0: capmod.cap_aggregate_year(con, nfip_path, y0, th, core_geo, sq2_core)}
        newbiz = new_business_aggregate(con, nfip_path, y1, th, core_geo, sq2_core)
    finally:
        con.close()

    df["weight"] = df["n_policies"].astype(float)
    df["cluster"] = df["county5"]

    # --- deductible columns, both years, explicitly prefixed --------------
    ded_cols = ["n_ded_b", "n_ded_c", "mean_ded_building", "mean_ded_combined",
                "mean_ded_contents", "share_at_min_deductible", "share_at_max_deductible",
                "share_interior", "share_below_mode", "min_ded_building",
                "max_ded_building", "n_distinct_ded_building", "distinct_ded_building"]
    for year, tag in ((y0, "y0"), (y1, "y1")):
        s = ded[year][["unit_id"] + ded_cols].rename(
            columns={c: f"{c}_{tag}" for c in ded_cols})
        # C20: 07b's unit panel already carries these five as pooled sums over the
        # same unit's policies; this script's own computation replaces them, by
        # name, so the collision guard below still catches anything else.
        twins = [f"{c}_{tag}" for c in UNIT_PANEL_TWINS]
        df = df.drop(columns=[c for c in twins if c in df.columns])
        clash = sorted((set(s.columns) & set(df.columns)) - {"unit_id"})
        if clash:
            raise AssertionError(f"deductible columns collide with the panel: {clash}")
        df = df.merge(s, on="unit_id", how="left")

    # The controls D8 conditions on are BASELINE-year composition. C20: the panel
    # already carries them (07b); they are replaced by this script's own
    # computation, which is the same count over the same unit's policies.
    df["share_at_min_deductible_2023"] = df["share_at_min_deductible_y0"]
    df["share_at_max_deductible_2023"] = df["share_at_max_deductible_y0"]

    # DII_contents: contents deductible among CONTENTS HOLDERS, which is what
    # sq2_core.indicators_from_component_sums means by DII_contents
    # (ded_c_sum / n_ded_c). NOT contents-as-zero -- that treatment belongs to
    # the COMBINED deductible, where a no-contents policy contributes $0.
    df["DII_contents"] = sq2_core.DII_SIGN * (
        (df["mean_ded_contents_y1"] - df["mean_ded_contents_y0"]) / df["mean_ded_contents_y0"])

    # --- cap share (D8 R-1, for symmetry with the CDI diagnostic) ---------
    cap0 = caps[y0][["unit_id", "share_at_building_cap"]].rename(
        columns={"share_at_building_cap": "share_at_building_cap_2023"})
    df = df.drop(columns=["share_at_building_cap_2023"], errors="ignore").merge(
        cap0, on="unit_id", how="left")

    # --- mortgage share (D7) ---------------------------------------------
    # C20: the ratio of the two ACS counts SUMMED over the unit's 2020 member
    # tracts (07b's covariate rule), never an average of tract shares.
    acs = pd.read_parquet(
        os.path.join(proc_dir, th.ACS_ANALYSIS_FILENAME_TMPL.format(year=y0)),
        columns=["fips11", "owner_units_total", "with_mortgage"])
    acs["fips11"] = acs["fips11"].astype(str)
    members = tu[(tu["code_side"] != "2010") & (tu["nfip_code"] == tu["code"])][
        ["unit_id", "code"]]
    mu = (members.merge(acs, left_on="code", right_on="fips11", how="inner")
          .groupby("unit_id")[["owner_units_total", "with_mortgage"]].sum(min_count=1))
    den = mu["owner_units_total"].to_numpy(dtype=float)
    mu["mortgage_share"] = np.where(den > 0, mu["with_mortgage"].to_numpy(dtype=float)
                                    / np.where(den > 0, den, 1.0), np.nan)
    df = df.merge(mu[["mortgage_share"]].reset_index(), on="unit_id", how="left")

    # --- new business share (D6) -----------------------------------------
    if newbiz is not None:
        df = df.merge(newbiz, on="unit_id", how="left")
        df["DII_renewal"] = sq2_core.DII_SIGN * (
            (df["mean_ded_combined_renewal_y1"] - df["mean_ded_combined_y0"])
            / df["mean_ded_combined_y0"])

    return {"df": df, "codes": codes, "ded": ded, "caps": caps}


def new_business_aggregate(con: duckdb.DuckDBPyConnection, nfip_path: str, year: int,
                           th: Any, core_geo: Any, sq2_core: Any) -> pd.DataFrame | None:
    """D6: new-business share and renewals-only mean combined deductible.

    THE ASSUMPTION, STATED. The OpenFEMA API user guide is not in this project
    (Phase 0.4), so no documented new/renewal indicator can be quoted. The raw
    schema does carry `originalNBDate` -- the original new-business date -- and
    this function treats a record as NEW BUSINESS when originalNBDate falls
    inside its own policy term, and as a RENEWAL otherwise. That is an
    assumption about what the field means, not a documented definition, and it
    is recorded in the artefact and the manifest rather than buried here.

    Returns None if the raw file or the field is unavailable.
    """
    raw = os.path.join(BASE_DIR, "data", "raw", "FimaNfipPoliciesV2.parquet")
    if not os.path.exists(raw):
        return None
    # in_force_sql takes an ALIAS parameter, so the joined query gets the
    # predicate with "a." prefixes from the single definition itself rather than
    # from string surgery on the unaliased text.
    where_sql = sq2_core.in_force_sql(year, alias="a")
    a = nfip_path.replace("'", "''")
    r = raw.replace("'", "''")
    bcase = _ded_case("a.buildingDeductibleCode", nfip_universes.DEDUCTIBLE_USD)
    ccase = _ded_case("a.contentsDeductibleCode", nfip_universes.DEDUCTIBLE_USD)
    kcase = (f"{bcase} + CASE WHEN a.totalContentsInsuranceCoverage > 0 "
             f"THEN COALESCE({ccase}, 0) ELSE 0 END")
    q = f"""
    WITH nb AS (
        SELECT id, originalNBDate FROM read_parquet('{r}')
    )
    SELECT
        m.unit_id AS unit_id,
        COUNT(*) AS n_policies_y1_nb,
        AVG(CASE WHEN nb.originalNBDate IS NULL THEN NULL
                 WHEN nb.originalNBDate >= a.policyEffectiveDate THEN 1.0
                 ELSE 0.0 END)                            AS share_new_business,
        SUM(CASE WHEN nb.originalNBDate IS NULL THEN 1 ELSE 0 END) AS n_nb_date_missing,
        AVG(CASE WHEN nb.originalNBDate >= a.policyEffectiveDate
                 THEN {kcase} ELSE NULL END)              AS mean_ded_combined_new_y1,
        AVG(CASE WHEN nb.originalNBDate <  a.policyEffectiveDate
                 THEN {kcase} ELSE NULL END)              AS mean_ded_combined_renewal_y1
    FROM read_parquet('{a}') a
    JOIN {_capmod().UNIT_MAP_VIEW} m
      ON m.nfip_code = lpad(split_part(CAST(a.censusTract AS VARCHAR), '.', 1), 11, '0')
    LEFT JOIN nb ON nb.id = a.id
    WHERE {where_sql}
    GROUP BY m.unit_id
    """
    try:
        df = con.execute(q).df()
    except Exception as exc:  # noqa: BLE001 - reported, not swallowed
        print(f"  D6: new-business aggregate failed ({type(exc).__name__}: {exc})")
        return None
    df["unit_id"] = df["unit_id"].astype(str)

    # DETERMINISTIC ROW ORDER, for the same reason as the three aggregates above
    # (DuckDB's GROUP BY order is thread-scheduling dependent under threads=2).
    # NO EFFECT ON ANY NUMBER TODAY: this frame is only ever left-merged onto the
    # panel, and a pandas left merge takes its row order from the LEFT frame, so
    # the order here has never reached an artefact. It is sorted anyway so that
    # the day someone writes this aggregate out, it is reproducible by
    # construction rather than by luck. Verified no-effect: every artefact hash
    # is unchanged by this edit (commit 1a).
    df = df.sort_values("unit_id").reset_index(drop=True)
    return df


# =============================================================
# GROUPED DESCRIPTIONS
# =============================================================

def _describe(a: np.ndarray) -> dict[str, Any]:
    a = a[np.isfinite(a)]
    if len(a) == 0:
        return {"n": 0, "mean": np.nan, "median": np.nan, "p25": np.nan,
                "p75": np.nan, "iqr": np.nan}
    p25, p50, p75 = np.percentile(a, [25, 50, 75])
    return {"n": int(len(a)), "mean": float(a.mean()), "median": float(p50),
            "p25": float(p25), "p75": float(p75), "iqr": float(p75 - p25)}


def by_fiar_table(sub: pd.DataFrame, q_col: str, tau: float,
                  variables: list[tuple[str, str]], n_dec: int = 10) -> pd.DataFrame:
    """Each variable by FIAR decile, by regime at the FROZEN tau, and its
    Spearman correlation with FIAR. Nothing is re-estimated."""
    rows: list[dict[str, Any]] = []
    q = sub[q_col].to_numpy(dtype=float)
    dec = pd.qcut(sub[q_col], n_dec, labels=False, duplicates="drop").to_numpy()
    for col, var in variables:
        if col not in sub.columns:
            continue
        v = sub[col].to_numpy(dtype=float)
        for d in sorted(pd.Series(dec).dropna().unique()):
            m = (dec == d)
            rows.append({"variable": var, "grouping": "fiar_decile", "group": f"D{int(d) + 1}",
                         "fiar_min": float(np.nanmin(q[m])), "fiar_max": float(np.nanmax(q[m])),
                         **_describe(v[m])})
        for label, m in (("below_tau", q < tau), ("above_tau", q >= tau)):
            rows.append({"variable": var, "grouping": "regime_frozen_tau", "group": label,
                         "fiar_min": float(np.nanmin(q[m])) if m.any() else np.nan,
                         "fiar_max": float(np.nanmax(q[m])) if m.any() else np.nan,
                         **_describe(v[m])})
        ok = np.isfinite(v) & np.isfinite(q)
        rho, p = stats.spearmanr(v[ok], q[ok])
        rows.append({"variable": var, "grouping": "spearman_vs_fiar", "group": "all",
                     "n": int(ok.sum()), "mean": np.nan, "median": np.nan, "p25": np.nan,
                     "p75": np.nan, "iqr": np.nan, "fiar_min": np.nan, "fiar_max": np.nan,
                     "spearman_rho": float(rho), "spearman_p": float(p)})
    out = pd.DataFrame(rows)
    out["tau_hat_frozen"] = tau
    return out


def by_tercile(sub: pd.DataFrame, key_col: str, variables: list[str],
               label: str) -> pd.DataFrame:
    """Variables by tercile of *key_col*, cut on this sample's own distribution."""
    rows: list[dict[str, Any]] = []
    k = sub[key_col].to_numpy(dtype=float)
    ok = np.isfinite(k)
    edges = np.percentile(k[ok], [100 / 3, 200 / 3]) if ok.any() else [np.nan, np.nan]
    grp = np.where(~ok, "missing",
                   np.where(k <= edges[0], "T1_low",
                            np.where(k <= edges[1], "T2_mid", "T3_high")))
    for g in ("T1_low", "T2_mid", "T3_high", "missing"):
        m = (grp == g)
        if not m.any():
            continue
        row: dict[str, Any] = {"grouping": label, "group": g, "n_tracts": int(m.sum()),
                               f"{key_col}_mean": float(np.nanmean(k[m]))
                               if np.isfinite(k[m]).any() else np.nan}
        for v in variables:
            if v not in sub.columns:
                continue
            d = _describe(sub[v].to_numpy(dtype=float)[m])
            row[f"{v}_mean"] = d["mean"]
            row[f"{v}_median"] = d["median"]
            row[f"{v}_n"] = d["n"]
        rows.append(row)
    out = pd.DataFrame(rows)
    out["tercile_edges"] = f"{edges[0]:.6g} | {edges[1]:.6g}"
    return out


# =============================================================
# D8 -- re-estimations
# =============================================================

_BIVARIATE_KEYS = ("n_tracts", "n_counties", "tau_hat", "beta_below", "beta_above",
                   "delta_beta", "delta_beta_se", "existence_p_raw", "slope_p_one_sided",
                   "tau_ci_low", "tau_ci_high", "tau_ci_ok", "tau_ci_n_components",
                   "tau_ci_covers_full_support", "alpha_below", "alpha_above",
                   "estimation_ok")


def _mirror_p(r: dict[str, Any]) -> float:
    """The OTHER one-sided p: H0: delta_beta >= 0.

    slope_p_one_sided is sf(z) (H0: delta_beta <= 0). The mirror is cdf(z) =
    1 - sf(z); derived from the SAME z, not a second test on new draws.
    """
    z = r.get("delta_beta_z")
    if z is None or not np.isfinite(pd.to_numeric(z, errors="coerce")):
        se = pd.to_numeric(r.get("delta_beta_se"), errors="coerce")
        db = pd.to_numeric(r.get("delta_beta"), errors="coerce")
        if not (np.isfinite(se) and se > 0 and np.isfinite(db)):
            return float("nan")
        z = db / se
    return float(stats.norm.cdf(float(z)))


def _row(r: dict[str, Any], tag: str, outcome: str, estimator: str,
         controls: str, note: str) -> dict[str, Any]:
    row: dict[str, Any] = {"variant": tag, "outcome": outcome, "estimator": estimator,
                           "controls": controls, "note": note}
    for k in _BIVARIATE_KEYS:
        row[k] = r.get(k, np.nan)
    row["slope_p_one_sided_increase"] = row.pop("slope_p_one_sided")
    row["slope_p_one_sided_decrease"] = _mirror_p(r)
    tau = pd.to_numeric(row["tau_hat"], errors="coerce")
    row["tau_hat_pct"] = 100.0 * float(tau) if np.isfinite(tau) else np.nan
    return row


def _outputs_written(out_tables: str, figure: str, base_dir: str) -> list[str]:
    """Every file this diagnostic's table directory holds after the run, plus its
    figure, project-relative (the manifest's outputs). The directory is the
    diagnostic's own, so nothing of another stage is listed."""
    import core_io
    files = sorted(os.path.join(out_tables, f) for f in os.listdir(out_tables)
                   if not f.endswith("_manifest.json"))
    return [core_io.project_relative(p, base_dir) for p in files + [figure]]


def stage_inputs(base_dir: str = BASE_DIR) -> list[Any]:
    """Every file this diagnostic reads (D4.7b), as core_io.StageInput records.

    10_SQ2_threshold's own declaration - the panel is rebuilt through 10's
    builders - plus the raw extract (D7, originalNBDate), 10's summary (the
    frozen fit) and the residual diagnostics of the DII thesis-primary cell
    (D9), whose stem is 10's own intermediates_stem at PRIMARY_SPECIFICATION.
    main() refuses a run whose D9 file is not this one; the manifest records
    the declaration."""
    import core_io
    th = _load_numeric_module("_th10_for_dii_inputs", "10_SQ2_threshold.py")
    stem = th.intermediates_stem("DII", "FIAR", th.PRIMARY_SPECIFICATION["DII"])
    return [
        *th.stage_inputs(base_dir),
        core_io.StageInput(
            path=os.path.join(base_dir, "data", "raw", "FimaNfipPoliciesV2.parquet"),
            produced_by="(downloaded from OpenFEMA - FimaNfipPoliciesV2)"),
        core_io.StageInput(
            path=os.path.join(base_dir, "output", "tables", "sq2", "primary",
                              "threshold_h3_summary.csv"),
            produced_by="10_SQ2_threshold.py"),
        core_io.StageInput(
            path=os.path.join(base_dir, th.PROCESSED_DATA_DIR,
                              f"threshold_h3_residual_diagnostics_{stem}.parquet"),
            produced_by="10_SQ2_threshold.py"),
    ]


def main() -> None:
    """Run the DII diagnostic tasks and write their tables and figure."""
    started = time.time()
    os.makedirs(OUT_TABLES, exist_ok=True)
    os.makedirs(OUT_FIGS, exist_ok=True)

    th = _load_numeric_module("_th10", "10_SQ2_threshold.py")
    rob = _load_numeric_module("_rob10b", "10b_SQ2_robustness.py")
    capmod = _load_numeric_module("_capdiag", "sq2_cap_diagnostic.py",
                                  os.path.join(BASE_DIR, "scripts"))
    register_variant_outcomes(th)
    import core_geo
    import core_io
    import core_stats
    import sq2_core

    proc_dir = os.path.join(BASE_DIR, th.PROCESSED_DATA_DIR)
    nfip_path = os.path.join(proc_dir, th.NFIP_ANALYSIS_FILENAME)
    y0, y1 = th.OUTCOME_YEARS
    q_col, _premium = th.FIAR_DEFINITION_COLS["CBO"]

    print("=" * 76)
    print("PHASE 0 -- the definitions this diagnostic runs under")
    print("=" * 76)
    print(f"  DEDUCTIBLE_USD = {nfip_universes.DEDUCTIBLE_USD}")
    print(f"  DII_SIGN = {sq2_core.DII_SIGN:+.0f}   H3_OUTCOMES = {th.H3_OUTCOMES}")
    print(f"  in-force predicate {y0}: {sq2_core.in_force_sql(y0)}")
    print("  0.3 NFIP Flood Insurance Manual: NOT PRESENT in this project "
          "(no PDF anywhere in the tree).")
    print(f"      Floor is therefore the EMPIRICAL MODE ${FLOOR_USD_EMPIRICAL:,.0f} "
          f"(code F); ceiling is the observed max ${CEILING_USD_EMPIRICAL:,.0f} (code A).")
    print("  0.4 OpenFEMA apiuserguide.pdf: NOT PRESENT. Raw schema carries "
          "originalNBDate; D6 states its assumption.")

    print("\n" + "=" * 76)
    print("Rebuilding the primary panel and the deductible aggregates")
    print("=" * 76)
    built = build_panel(th, core_geo, sq2_core, capmod, proc_dir, nfip_path)
    df, codes = built["df"], built["codes"]

    sub_dii, meta_dii = th.prepare_outcome_sample(df, "DII", q_col)
    sub_cdi, _ = th.prepare_outcome_sample(df, "CDI", q_col)
    print(f"\n  DII estimation sample rebuilt: n = {len(sub_dii):,} tracts")

    frozen = pd.read_csv(os.path.join(BASE_DIR, "output", "tables", "sq2", "primary",
                                      "threshold_h3_summary.csv"))
    # WHICH DII CELL D1-D8 DESCRIBE (made explicit 2026-08-21).
    # `.iloc[0]` used to take whichever DII row came first, which since D-F's
    # twelve-cell summary is FIAR/bivariate -- an accident of write order, not a
    # decision. D1-D8 were built around that cell's tau_hat and continue to
    # describe it, so the selection is PINNED rather than moved; only D9 reads the
    # thesis primary (see there). Naming it costs nothing and stops the next
    # reordering of the summary from silently repointing eight sections.
    fz = _select_cell(frozen, "DII", "FIAR", th.SPEC_BIVARIATE,
                      "D1-D8 (bivariate DII cell)")
    tau_frozen = float(fz["tau_hat"])
    print(f"  frozen DII tau_hat = {100 * tau_frozen:.4f}%   existence p = "
          f"{float(fz['existence_p_raw']):.4f}   covers_full_support = "
          f"{fz['tau_ci_covers_full_support']}")

    # ---------------- D1 ----------------
    print("\n" + "=" * 76)
    print("D1 -- the deductible scale as observed")
    print("=" * 76)
    piv = codes.pivot_table(index=["kind", "code", "usd"], columns="year",
                            values=["n_policies", "share"], observed=True)
    piv.columns = [f"{a}_{b}" for a, b in piv.columns]
    piv = piv.reset_index().sort_values(["kind", "usd"])
    piv["share_change_pp"] = 100.0 * (piv[f"share_{y1}"] - piv[f"share_{y0}"])
    piv["n_change"] = piv[f"n_policies_{y1}"] - piv[f"n_policies_{y0}"]
    piv["is_gfip_code_H"] = piv["code"].eq("H")
    p1 = os.path.join(OUT_TABLES, "sq2_dii_code_distribution.csv")
    piv.to_csv(p1, index=False, lineterminator="\n")
    with pd.option_context("display.width", 200, "display.max_columns", 20):
        print(piv.to_string(index=False))
    print(f"  code H (GFIP) rows present: {int(piv['is_gfip_code_H'].sum())}")
    print(f"  -> {os.path.relpath(p1, BASE_DIR)}")

    # ---------------- D2 ----------------
    print("\n" + "=" * 76)
    print("D2 -- floor and ceiling shares by FIAR")
    print("=" * 76)
    for year, _tag in ((y0, "y0"), (y1, "y1")):
        d = built["ded"][year]
        n = d["n_ded_b"].to_numpy(dtype=float)
        print(f"  {year}: {len(d):,} tracts | pooled floor share "
              f"{float((d['share_at_min_deductible'] * n).sum() / n.sum()):.5f} | "
              f"ceiling {float((d['share_at_max_deductible'] * n).sum() / n.sum()):.5f} | "
              f"below-mode {float((d['share_below_mode'] * n).sum() / n.sum()):.5f}")
    # PER-TRACT EXPORT. The by-FIAR table above is an aggregate and cannot serve
    # as a test target: CENSORING_CONTROLS (C2.3) builds share_at_min_deductible_
    # 2023 / share_at_max_deductible_2023 inside 10_SQ2_threshold.assemble_
    # outcomes(), and tests/test_sq2_controls.py has to check those tract values
    # against an independently computed one at abs diff 0. This file is that
    # independent computation.
    #
    # Same in-force predicate (2023, via sq2_core.in_force_sql), the same 07b unit
    # map (C20), same DEDUCTIBLE_USD schedule, and sorted by unit_id so the
    # artefact is a function of its contents rather than of DuckDB's group-by
    # order (the defect fixed for the cap parquets on 2026-08-20).
    ded_tract = built["ded"][y0].sort_values("unit_id").reset_index(drop=True)
    p_tract = os.path.join(OUT_TABLES, f"sq2_dii_floor_ceiling_tract_{y0}.parquet")
    ded_tract.drop(columns=["distinct_ded_building"], errors="ignore").to_parquet(
        p_tract, index=False)
    print(f"  per-unit export: {len(ded_tract):,} units, sorted by unit_id "
          f"-> {os.path.relpath(p_tract, BASE_DIR)}")

    d2 = by_fiar_table(sub_dii, q_col, tau_frozen, [
        ("share_at_min_deductible_y0", "share_at_min_deductible"),
        ("share_at_max_deductible_y0", "share_at_max_deductible"),
        ("share_interior_y0", "share_interior"),
        ("mean_ded_combined_y0", "mean_deductible_usd"),
    ])
    p2 = os.path.join(OUT_TABLES, "sq2_dii_floor_ceiling_by_fiar.csv")
    d2.to_csv(p2, index=False, lineterminator="\n")
    with pd.option_context("display.width", 210, "display.max_columns", 25):
        print(d2[d2["grouping"] != "spearman_vs_fiar"][
            ["variable", "grouping", "group", "n", "mean", "median", "p25", "p75", "iqr"]
        ].to_string(index=False))
        print()
        print(d2[d2["grouping"] == "spearman_vs_fiar"][
            ["variable", "n", "spearman_rho", "spearman_p"]].to_string(index=False))
    print(f"  -> {os.path.relpath(p2, BASE_DIR)}")

    # ---------------- D3 ----------------
    print("\n" + "=" * 76)
    print("D3 -- discreteness and granularity")
    print("=" * 76)
    ladder = np.array(sorted({v for c, v in nfip_universes.DEDUCTIBLE_USD.items()
                              if c in set(codes.loc[codes["kind"] == "building",
                                                    "code"].dropna())}))
    global_steps = np.diff(ladder) if len(ladder) >= 2 else np.array([np.nan])
    print(f"  observed building ladder (USD): {ladder.tolist()}")
    print(f"  adjacent steps: {global_steps.tolist()}  -> smallest = {np.min(global_steps):,.0f}")

    g = sub_dii.copy()
    steps = np.array([min_adjacent_step(v, global_steps)
                      for v in g["distinct_ded_building_y0"].tolist()])
    g["min_step_usd"] = steps
    g["step_from_global_ladder"] = (g["n_distinct_ded_building_y0"].to_numpy(dtype=float) < 2)
    # One policy moving one code step changes the y1 mean by step/n_ded_b_y1, so
    # it changes DII by that over the BASELINE mean -- the denominator DII uses.
    g["single_policy_dii"] = (g["min_step_usd"]
                              / (g["n_ded_b_y1"].to_numpy(dtype=float)
                                 * g["mean_ded_combined_y0"].to_numpy(dtype=float)))
    g["abs_dii"] = np.abs(g["DII"].to_numpy(dtype=float))
    g["dii_in_steps"] = g["abs_dii"] / g["single_policy_dii"]

    bins = [(10, 19, "10-19"), (20, 49, "20-49"), (50, 99, "50-99"), (100, np.inf, "100+")]
    npol = g["n_policies"].to_numpy(dtype=float)
    rows: list[dict[str, Any]] = []
    for lo, hi, lbl in bins:
        m = (npol >= lo) & (npol <= hi)
        if not m.any():
            continue
        r = g[m]
        steps_ratio = r["dii_in_steps"].to_numpy(dtype=float)
        fin = np.isfinite(steps_ratio)
        rows.append({
            "policy_count_bin": lbl, "n_tracts": int(m.sum()),
            "mean_n_policies": float(np.nanmean(npol[m])),
            "median_min_step_usd": float(np.nanmedian(r["min_step_usd"])),
            "median_single_policy_dii": float(np.nanmedian(r["single_policy_dii"])),
            "median_abs_DII": float(np.nanmedian(r["abs_dii"])),
            "share_abs_DII_equals_one_step": float(np.mean(np.abs(steps_ratio[fin] - 1.0) <= 0.01)),
            "share_abs_DII_le_1_step": float(np.mean(steps_ratio[fin] <= 1.0)),
            "share_abs_DII_le_2_steps": float(np.mean(steps_ratio[fin] <= 2.0)),
            "share_abs_DII_le_3_steps": float(np.mean(steps_ratio[fin] <= 3.0)),
            "share_DII_exactly_zero": float(np.mean(r["DII"].to_numpy(dtype=float) == 0.0)),
            "median_DII_in_steps": float(np.nanmedian(steps_ratio[fin])),
            "share_step_from_global_ladder": float(np.mean(r["step_from_global_ladder"])),
        })
    d3 = pd.DataFrame(rows)
    d3["step_definition"] = ("smallest adjacent USD gap among the codes the tract's own "
                             "baseline policies carry; the sample-wide smallest gap where "
                             "the tract carries a single code (flagged)")
    d3["equality_tolerance"] = "|observed/step - 1| <= 0.01"
    p3 = os.path.join(OUT_TABLES, "sq2_dii_granularity.csv")
    d3.to_csv(p3, index=False, lineterminator="\n")
    with pd.option_context("display.width", 230, "display.max_columns", 25):
        print(d3.drop(columns=["step_definition", "equality_tolerance"]).to_string(index=False))
    print(f"  -> {os.path.relpath(p3, BASE_DIR)}")

    # ---------------- D4 ----------------
    print("\n" + "=" * 76)
    print("D4 -- E[DII | FIAR]")
    print("=" * 76)
    outcomes = ["DII", "DII_building", "DII_contents"]
    d4 = binned_means(sub_dii, q_col, outcomes)
    low = pd.concat([lowess_curve(sub_dii, q_col, o) for o in outcomes
                     if o in sub_dii.columns], ignore_index=True)
    for col, val in (("alpha_below", fz["alpha_below"]), ("beta_below", fz["beta_below"]),
                     ("alpha_above", fz["alpha_above"]), ("beta_above", fz["beta_above"]),
                     ("tau_hat_frozen", tau_frozen)):
        d4[col] = float(val)
    d4["lowess_frac"] = LOWESS_FRAC
    p4 = os.path.join(OUT_TABLES, "sq2_dii_binned_means.csv")
    d4.to_csv(p4, index=False, lineterminator="\n")
    low.to_csv(os.path.join(OUT_TABLES, "sq2_dii_lowess.csv"), index=False, lineterminator="\n")
    with pd.option_context("display.width", 200, "display.max_columns", 20):
        print(d4[d4["outcome"] == "DII"][
            ["bin", "n", "fiar_median", "mean", "hc0_se", "ci_low", "ci_high", "median"]
        ].to_string(index=False))
    print(f"  -> {os.path.relpath(p4, BASE_DIR)}")

    # ---------------- D5 ----------------
    print("\n" + "=" * 76)
    print("D5 -- substitution with CDI")
    print("=" * 76)
    both = sub_dii.merge(sub_cdi[["unit_id", "CDI"]].rename(columns={"CDI": "CDI_panel"}),
                         on="unit_id", how="inner")
    a = both["DII"].to_numpy(dtype=float)
    b = both["CDI_panel"].to_numpy(dtype=float)
    ok = np.isfinite(a) & np.isfinite(b)
    rho_s, p_s = stats.spearmanr(a[ok], b[ok])
    rho_p, p_p = stats.pearsonr(a[ok], b[ok])
    print(f"  tracts in BOTH panels: {int(ok.sum()):,}")
    print(f"  Spearman rho = {rho_s:+.4f} (p = {p_s:.3g})   "
          f"Pearson r = {rho_p:+.4f} (p = {p_p:.3g})")

    def _sgn(x: np.ndarray) -> np.ndarray:
        return np.where(x > 0, "positive", np.where(x < 0, "negative", "zero"))

    ct = pd.crosstab(pd.Series(_sgn(a[ok]), name="sign_DII"),
                     pd.Series(_sgn(b[ok]), name="sign_CDI"))
    print("\n  sign(DII) x sign(CDI)  [DII>0 = deductible rose; CDI>0 = coverage fell]")
    print(ct.to_string())

    dec = pd.qcut(both.loc[ok, q_col], 10, labels=False, duplicates="drop").to_numpy()
    sub_rows: list[dict[str, Any]] = []
    aa, bb, qq = a[ok], b[ok], both.loc[ok, q_col].to_numpy(dtype=float)
    for d in sorted(pd.Series(dec).dropna().unique()):
        m = (dec == d)
        sub_rows.append({
            "grouping": "fiar_decile", "group": f"D{int(d) + 1}", "n": int(m.sum()),
            "fiar_median": float(np.median(qq[m])),
            "share_DII_pos_and_CDI_neg": float(np.mean((aa[m] > 0) & (bb[m] < 0))),
            "share_DII_pos": float(np.mean(aa[m] > 0)),
            "share_CDI_neg": float(np.mean(bb[m] < 0)),
            "mean_DII": float(np.mean(aa[m])), "mean_CDI": float(np.mean(bb[m])),
        })
    d5 = pd.DataFrame(sub_rows)
    d5["spearman_rho"] = float(rho_s)
    d5["spearman_p"] = float(p_s)
    d5["pearson_r"] = float(rho_p)
    d5["pearson_p"] = float(p_p)
    for i in ct.index:
        for c in ct.columns:
            d5[f"xtab_DII_{i}_CDI_{c}"] = int(ct.loc[i, c])
    p5 = os.path.join(OUT_TABLES, "sq2_dii_cdi_substitution.csv")
    d5.to_csv(p5, index=False, lineterminator="\n")
    with pd.option_context("display.width", 200, "display.max_columns", 15):
        print()
        print(d5[["group", "n", "fiar_median", "share_DII_pos_and_CDI_neg",
                  "share_DII_pos", "share_CDI_neg"]].to_string(index=False))
    print(f"  -> {os.path.relpath(p5, BASE_DIR)}")

    # ---------------- D6 ----------------
    print("\n" + "=" * 76)
    print("D6 -- composition (new business vs renewal)")
    print("=" * 76)
    d6_path = None
    if "share_new_business" in sub_dii.columns:
        s = sub_dii["share_new_business"].to_numpy(dtype=float)
        print("  ASSUMPTION (undocumented -- apiuserguide.pdf absent): a record is NEW")
        print("  BUSINESS when originalNBDate >= its own policyEffectiveDate, else a RENEWAL.")
        print(f"  tract new-business share {y1}: mean {np.nanmean(s):.4f}  "
              f"median {np.nanmedian(s):.4f}  IQR "
              f"{np.nanpercentile(s, 25):.4f}-{np.nanpercentile(s, 75):.4f}")
        print(f"  mean deductible, new business  : "
              f"{np.nanmean(sub_dii['mean_ded_combined_new_y1']):,.2f} USD")
        print(f"  mean deductible, renewals      : "
              f"{np.nanmean(sub_dii['mean_ded_combined_renewal_y1']):,.2f} USD")
        print(f"  mean deductible, all {y1}       : "
              f"{np.nanmean(sub_dii['mean_deductible_combined_y1']):,.2f} USD")
        d6 = by_fiar_table(sub_dii, q_col, tau_frozen, [
            ("share_new_business", "share_new_business"),
            ("DII_renewal", "DII_renewal"),
            ("DII", "DII_all_policies"),
        ])
        d6_path = os.path.join(OUT_TABLES, "sq2_dii_new_business.csv")
        d6.to_csv(d6_path, index=False, lineterminator="\n")
        with pd.option_context("display.width", 200, "display.max_columns", 20):
            print()
            print(d6[d6["grouping"] == "spearman_vs_fiar"][
                ["variable", "n", "spearman_rho", "spearman_p"]].to_string(index=False))
        print(f"  -> {os.path.relpath(d6_path, BASE_DIR)}")
    else:
        print("  No new/renewal field available: composition cannot be separated. SKIPPED.")

    # ---------------- D7 ----------------
    print("\n" + "=" * 76)
    print("D7 -- lender restriction proxy (B25091 mortgage share)")
    print("=" * 76)
    print("  mortgage_share is NOT a column of the FIAR panel; it is constructed here as")
    print("  B25091_002E (with_mortgage) / B25091_001E (owner_units_total) from "
          f"acs_analysis_{y0}.parquet.")
    n_miss = int(sub_dii["mortgage_share"].isna().sum())
    print(f"  DII-panel tracts with no mortgage share: {n_miss:,} of {len(sub_dii):,}")
    d7 = by_tercile(sub_dii, "mortgage_share",
                    ["share_at_min_deductible_y0", "share_at_max_deductible_y0",
                     "DII", "DII_building", "mean_ded_combined_y0"],
                    "mortgage_share_tercile")
    rho7, p7 = stats.spearmanr(*[x[np.isfinite(sub_dii["mortgage_share"].to_numpy(dtype=float))
                                   & np.isfinite(sub_dii["DII"].to_numpy(dtype=float))]
                                 for x in (sub_dii["mortgage_share"].to_numpy(dtype=float),
                                           sub_dii["DII"].to_numpy(dtype=float))])
    d7["spearman_mortgage_vs_DII_rho"] = float(rho7)
    d7["spearman_mortgage_vs_DII_p"] = float(p7)
    p7path = os.path.join(OUT_TABLES, "sq2_dii_by_mortgage_share.csv")
    d7.to_csv(p7path, index=False, lineterminator="\n")
    with pd.option_context("display.width", 230, "display.max_columns", 25):
        print(d7.to_string(index=False))
    print(f"  -> {os.path.relpath(p7path, BASE_DIR)}")

    # ---------------- D8 ----------------
    print("\n" + "=" * 76)
    print(f"D8 -- labelled re-estimations (n_boot={N_BOOT_DIAG})")
    print("=" * 76)
    print("  NOTE ON THE ESTIMATOR. estimate_outcome_h3() hardcodes the design matrix as")
    print("  an (n, 0) array -- it is the BIVARIATE primary and takes no controls. R-0 and")
    print("  R-5..R-7 therefore run through it as the brief asks. R-1..R-4 are CONTROLLED")
    print("  specifications, which it cannot express, so they run through")
    print("  10b_SQ2_robustness._variant_estimate(control_cols=...) -- the project's own")
    print("  controlled path, same five stages, same primary-module estimator functions,")
    print("  same admissibility rule. The estimator used is recorded on every row.")

    rows8: list[dict[str, Any]] = [{
        "variant": "PRIMARY (frozen run, FINAL_N_BOOT)", "outcome": "DII",
        "estimator": "estimate_outcome_h3 (frozen artefact)", "controls": "(none)",
        "note": "read from output/tables/sq2/primary/threshold_h3_summary.csv; NOT re-estimated",
        **{k: fz.get(k, np.nan) for k in _BIVARIATE_KEYS},
        "tau_hat_pct": 100.0 * tau_frozen}]
    rows8[0]["slope_p_one_sided_increase"] = rows8[0].pop("slope_p_one_sided")
    rows8[0]["slope_p_one_sided_decrease"] = _mirror_p(dict(fz))

    r0 = th.estimate_outcome_h3("DII", sub_dii, q_col, N_BOOT_DIAG, th.RANDOM_SEED, meta_dii)
    rows8.append(_row(r0, "R-0: primary DII re-estimated", "DII",
                      "estimate_outcome_h3", "(none)",
                      "same sample as the frozen run; only the bootstrap size differs"))
    print(f"  R-0 : n={r0['n_tracts']:,} tau={100 * r0['tau_hat']:.4f}% "
          f"exist_p={r0['existence_p_raw']:.4f}")

    control_variants = [
        ("R-1: + share_at_building_cap_2023", ["share_at_building_cap_2023"],
         "the CDI diagnostic's control, included for symmetry; baseline-year composition"),
        ("R-2: + share_at_min_deductible_2023", ["share_at_min_deductible_2023"],
         "baseline-year floor composition; a level, not a function of the DII change"),
        ("R-3: + floor and ceiling shares",
         ["share_at_min_deductible_2023", "share_at_max_deductible_2023"],
         "baseline-year floor AND ceiling composition"),
        ("R-4: + mortgage_share", ["mortgage_share"],
         "lender-restriction proxy from B25091; ACS join misses drop from this variant only"),
    ]
    for tag, ctrls, note in control_variants:
        if any(c not in df.columns for c in ctrls):
            print(f"  {tag}: control unavailable, SKIPPED")
            continue
        r = rob._variant_estimate(th, df, "DII", q_col, th.MIN_REGIME_FRAC,
                                  N_BOOT_DIAG, th.RANDOM_SEED, control_cols=ctrls)
        rows8.append(_row(r, tag, "DII", "10b._variant_estimate", "+".join(ctrls), note))
        print(f"  {tag[:38]:<38}: n={r['n_tracts']:,} tau={100 * r['tau_hat']:.4f}% "
              f"exist_p={r['existence_p_raw']:.4f}")

    for tag, outcome, note in (
        ("R-5: DII_building as outcome", "DII_building",
         "building deductible only; bivariate"),
        ("R-6: DII_contents as outcome", "DII_contents",
         "contents deductible among CONTENTS HOLDERS (ded_c_sum / n_ded_c), which is what "
         "sq2_core.indicators_from_component_sums means by DII_contents; contents-as-$0 is "
         "the COMBINED deductible's treatment, not this one"),
    ):
        s, meta = th.prepare_outcome_sample(df, outcome, q_col)
        r = th.estimate_outcome_h3(outcome, s, q_col, N_BOOT_DIAG, th.RANDOM_SEED, meta)
        rows8.append(_row(r, tag, outcome, "estimate_outcome_h3", "(none)", note))
        print(f"  {tag[:38]:<38}: n={r['n_tracts']:,} tau={100 * r['tau_hat']:.4f}% "
              f"exist_p={r['existence_p_raw']:.4f}")

    m50 = ((df["n_policies"] >= 50) & (df["n_policies_y1"] >= 50)).to_numpy()
    s7 = df[m50].copy()
    s7, meta7 = th.prepare_outcome_sample(s7, "DII", q_col)
    r7 = th.estimate_outcome_h3("DII", s7, q_col, N_BOOT_DIAG, th.RANDOM_SEED, meta7)
    rows8.append(_row(r7, "R-7: >= 50 policies in both years", "DII",
                      "estimate_outcome_h3", "(none)",
                      "granularity cut; the sample condition is on the POLICY COUNT n, not "
                      "on the outcome y, so it is not conditioned on the dependent variable"))
    print(f"  R-7 : n={r7['n_tracts']:,} tau={100 * r7['tau_hat']:.4f}% "
          f"exist_p={r7['existence_p_raw']:.4f}")

    d8 = pd.DataFrame(rows8)
    d8["n_boot_diagnostic"] = N_BOOT_DIAG
    d8["admissibility_rule"] = th.ADMISSIBILITY_RULE
    d8["min_regime_frac"] = th.MIN_REGIME_FRAC
    p8 = os.path.join(OUT_TABLES, "sq2_dii_sensitivity.csv")
    d8.to_csv(p8, index=False, lineterminator="\n")
    with pd.option_context("display.width", 260, "display.max_columns", 40):
        print()
        print(d8[["variant", "outcome", "n_tracts", "tau_hat_pct", "existence_p_raw",
                  "beta_below", "beta_above", "delta_beta",
                  "slope_p_one_sided_increase", "slope_p_one_sided_decrease",
                  "tau_ci_covers_full_support"]].to_string(index=False))
    print(f"  -> {os.path.relpath(p8, BASE_DIR)}")

    # ---------------- D9 ----------------
    print("\n" + "=" * 76)
    print("D9 -- residual structure at the frozen fit")
    print("=" * 76)
    # D9 READS THE DII THESIS PRIMARY (2026-08-21).
    # Which cell that is comes from the summary's own `is_thesis_primary_cell`
    # flag, not from a specification named here: if D-E's primary ever changes,
    # this section follows it instead of quietly describing the old one. Before
    # today 10 wrote intermediates for FIAR/bivariate only, so this section
    # analysed the BIVARIATE fit while calling it "the frozen fit" -- for DII the
    # thesis headlines the CONTROLLED cell, so the residual structure and the
    # Moran's I reported here described a specification the thesis does not lead
    # with. Every cell writes now, and this one is selected by name.
    _prim = summary_primary_cell(frozen, "DII")
    _stem = str(_prim["intermediates_stem"])
    print(f"  reading the DII thesis-primary cell: {_prim['threshold_variable']}"
          f"/{_prim['specification']}  (stem {_stem})")
    rpath = os.path.join(proc_dir, f"threshold_h3_residual_diagnostics_{_stem}.parquet")
    declared = stage_inputs(BASE_DIR)
    if os.path.normpath(rpath) not in {os.path.normpath(i.path) for i in declared}:
        raise RuntimeError(
            f"D9: the summary's DII thesis-primary cell ({_stem}) is not the cell "
            f"stage_inputs() declares; the declaration and the run must agree.")
    if not os.path.exists(rpath):
        raise RuntimeError(
            f"D9: {os.path.basename(rpath)} is absent. It is written by "
            f"10_SQ2_threshold.py for every estimated cell; re-run that stage. "
            f"This section does NOT fall back to another cell -- doing so is how "
            f"it came to report the bivariate fit as the primary one.")
    d9 = None
    res = pd.read_parquet(rpath)
    binid = pd.qcut(res["fiar"], N_VIGINTILES, labels=False, duplicates="drop").to_numpy()
    rr: list[dict[str, Any]] = []
    rv = res["resid"].to_numpy(dtype=float)
    fv = res["fiar"].to_numpy(dtype=float)
    for b in sorted(pd.Series(binid).dropna().unique()):
        m = (binid == b)
        mean, se, lo, hi = _hc0_mean_ci(rv[m])
        rr.append({"bin": int(b) + 1, "n": int(m.sum()),
                   "fiar_median": float(np.nanmedian(fv[m])),
                   "resid_mean": mean, "hc0_se": se, "ci_low": lo, "ci_high": hi,
                   "share_ci_excludes_zero": float((lo > 0) or (hi < 0))})
    d9 = pd.DataFrame(rr)
    n_excl = int(d9["share_ci_excludes_zero"].sum())
    print(f"  residual mean by FIAR vigintile: {n_excl} of {len(d9)} bins have a 95% "
          f"HC0 CI excluding zero")
    with pd.option_context("display.width", 200):
        print(d9[["bin", "n", "fiar_median", "resid_mean", "ci_low", "ci_high"]]
              .to_string(index=False))

    # Moran's I. core_stats.morans_i_block_residuals(values, blocks) takes a
    # VECTOR and its block labels; it does not take county means directly. It
    # is therefore run twice: on tract residuals with COUNTY blocks (its
    # native use, and what 10_SQ2_threshold's own W6 stage does), and on
    # county-MEAN residuals with STATE blocks, which is the closest the
    # helper can come to the county-mean question the brief asks.
    i_t = core_stats.morans_i_block_residuals(res["resid"].to_numpy(dtype=float),
                                              res["county5"].to_numpy())
    cm = res.groupby("county5")["resid"].mean()
    i_c = core_stats.morans_i_block_residuals(
        cm.to_numpy(dtype=float), np.array([c[:2] for c in cm.index]))
    print(f"\n  Moran's I, tract residuals / county blocks : I={i_t[0]:+.5f} "
          f"E[I]={i_t[1]:+.5f} z={i_t[2]:+.3f} p={i_t[3]:.4g}  (n={len(res):,})")
    print(f"  Moran's I, county-mean resid / state blocks: I={i_c[0]:+.5f} "
          f"E[I]={i_c[1]:+.5f} z={i_c[2]:+.3f} p={i_c[3]:.4g}  (n={len(cm):,})")
    d9["morans_i_tract_county_blocks"] = i_t[0]
    d9["morans_i_tract_county_blocks_p"] = i_t[3]
    d9["morans_i_countymean_state_blocks"] = i_c[0]
    d9["morans_i_countymean_state_blocks_p"] = i_c[3]
    p9 = os.path.join(OUT_TABLES, "sq2_dii_residual_structure.csv")
    d9.to_csv(p9, index=False, lineterminator="\n")
    print(f"  -> {os.path.relpath(p9, BASE_DIR)}")

    # ---------------- FIGURE ----------------
    print("\n" + "=" * 76)
    print("FIGURE")
    print("=" * 76)
    fig_path = make_figure(d2, d4, low, both, tau_frozen, fz)
    print(f"  -> {os.path.relpath(fig_path, BASE_DIR)}")

    extra = {
        "script": "scripts/sq2_dii_diagnostic.py",
        # tests/test_environment_agreement.py reads EVERY manifest under output/
        # and asks which interpreter produced it. A diagnostic manifest is not
        # exempt: an artefact that cannot name its environment cannot be
        # attributed to one.
        "environment": core_io.environment_info(),
        "status": ("DIAGNOSTIC -- measurement only; no constant, filter or artefact of "
                   "10_SQ2_threshold.py / 10b_SQ2_robustness.py changed"),
        "deductible_usd_map": nfip_universes.DEDUCTIBLE_USD,
        "dii_sign": sq2_core.DII_SIGN,
        "dii_headline_definition": ("H3 'DII' = DII_combined = DII_SIGN * "
                                    "(mean_deductible_combined_y1 - mean_deductible_combined_y0) "
                                    "/ mean_deductible_combined_y0, where the per-policy combined "
                                    "deductible is building$ + (contents$ only when contents "
                                    "coverage > 0), NULL when the building code is NULL/unmapped"),
        "manual_available": False,
        "manual_note": ("The NFIP Flood Insurance Manual is not in this project; no PDF exists "
                        "anywhere in the tree. The statutory minimum by coverage amount and "
                        "pre-FIRM status is therefore NOT quoted and NOT reconstructed. The "
                        "floor used is the empirical mode."),
        "floor_usd_empirical_mode": FLOOR_USD_EMPIRICAL,
        "ceiling_usd_observed_max": CEILING_USD_EMPIRICAL,
        "api_user_guide_available": False,
        "new_renewal_field_note": ("apiuserguide.pdf is not in the project, so no documented "
                                   "new/renewal indicator can be quoted. The raw schema carries "
                                   "originalNBDate, policyTermIndicator, waitingPeriodType and "
                                   "rolloverTransferCode. D6 uses originalNBDate under a STATED "
                                   "assumption (new business iff originalNBDate >= that record's "
                                   "policyEffectiveDate); the code meanings of the other three "
                                   "are undocumented here and are not used."),
        "frozen_dii_tau_hat": tau_frozen,
        "frozen_dii_existence_p": float(fz["existence_p_raw"]),
        "n_dii_panel": int(len(sub_dii)),
        "n_boot_diagnostic": N_BOOT_DIAG,
    }
    # D4.1 (parked 2026-08-21; F-50): a core_io.stage_manifest like every stage's -
    # executed_utc, git block, input and output hashes, the figure's sha256.
    for key in ("script", "environment", "outputs"):
        extra.pop(key, None)
    manifest = core_io.stage_manifest(
        analysis="SQ2 DII diagnostic D1-D9 (measurement only)",
        script="scripts/sq2_dii_diagnostic.py", base_dir=BASE_DIR,
        input_paths=[i.path for i in declared if os.path.exists(i.path)],
        outputs=_outputs_written(OUT_TABLES, fig_path, BASE_DIR),
        runtime_seconds=time.time() - started,
        git=core_io.git_state(BASE_DIR), seed=None,
        extra={**extra, "figure_sha256": core_io.figure_hashes([fig_path], BASE_DIR)})
    core_io.write_manifest(os.path.join(OUT_TABLES, "sq2_dii_diagnostic_manifest.json"),
                           manifest, BASE_DIR)
    print("\nDone.")


def make_figure(d2: pd.DataFrame, d4: pd.DataFrame, low: pd.DataFrame,
                both: pd.DataFrame, tau: float, fz: pd.Series) -> str:
    """Draw the three-panel DII figure and return its path."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axes = plt.subplots(1, 3, figsize=(18.5, 5.6))
    axA, axB, axC = axes

    # --- A: floor and ceiling share by FIAR decile (all numbers from d2) ---
    for var, colour, marker, label in (
        ("share_at_min_deductible", "#1f4e79", "o", "at floor ($1,250, modal)"),
        ("share_at_max_deductible", "#a33", "s", "at ceiling ($10,000)"),
        ("share_interior", "#5a7d3a", "^", "interior"),
    ):
        d = d2[(d2["variable"] == var) & (d2["grouping"] == "fiar_decile")].reset_index(drop=True)
        if not len(d):
            continue
        x = np.arange(len(d))
        axA.plot(x, d["mean"], marker=marker, color=colour, label=label)
        axA.fill_between(x, d["p25"], d["p75"], color=colour, alpha=0.12)
    dref = d2[(d2["variable"] == "share_at_min_deductible")
              & (d2["grouping"] == "fiar_decile")].reset_index(drop=True)
    axA.set_xticks(np.arange(len(dref)))
    axA.set_xticklabels(dref["group"], fontsize=8)
    hit = dref[(dref["fiar_min"] <= tau) & (dref["fiar_max"] >= tau)]
    if len(hit):
        i = int(hit.index[0])
        lo, hi = float(hit["fiar_min"].iloc[0]), float(hit["fiar_max"].iloc[0])
        frac = (tau - lo) / (hi - lo) if hi > lo else 0.5
        axA.axvline(i - 0.5 + frac, color="k", ls=":", lw=1.4)
        axA.annotate(f"frozen tau-hat = {100 * tau:.2f}%", xy=(i - 0.5 + frac, 0.02),
                     xytext=(4, 0), textcoords="offset points", rotation=90,
                     fontsize=8, va="bottom")
    axA.set_xlabel("FIAR decile (low burden -> high burden)")
    axA.set_ylabel("share of baseline policies")
    axA.set_title("A. Building deductible: floor / ceiling / interior, 2023",
                  fontsize=11, loc="left")
    axA.legend(fontsize=8, frameon=False)

    # --- B: E[DII | FIAR] with LOWESS and the frozen two-regime fit ---
    d = d4[d4["outcome"] == "DII"].reset_index(drop=True)
    axB.errorbar(d["fiar_median"], d["mean"],
                 yerr=1.96 * d["hc0_se"], fmt="o", ms=4, color="#1f4e79",
                 ecolor="#1f4e79", elinewidth=1, capsize=2, label="vigintile mean (95% HC0)")
    axB.plot(d["fiar_median"], d["median"], ls="--", lw=1, color="#888", label="vigintile median")
    lw = low[low["outcome"] == "DII"]
    if len(lw):
        axB.plot(lw["fiar"], lw["lowess_mean"], color="#a33", lw=1.8,
                 label=f"LOWESS mean (frac={LOWESS_FRAC}, it=0)")
        axB.plot(lw["fiar"], lw["lowess_robust"], color="#a33", lw=1.2, ls=":",
                 label="LOWESS robust (it=3, tail-downweighted)")
    xs = np.linspace(float(d["fiar_min"].min()), float(d["fiar_max"].max()), 200)
    fitted = np.where(xs <= tau,
                      float(fz["alpha_below"]) + float(fz["beta_below"]) * xs,
                      float(fz["alpha_above"]) + float(fz["beta_above"]) * xs)
    axB.plot(xs, fitted, color="k", lw=1.4, label="frozen two-regime fit")
    axB.axvline(tau, color="k", ls=":", lw=1.2)
    axB.axhline(0.0, color="#bbb", lw=0.8)
    axB.set_xlim(float(d["fiar_min"].min()), float(np.nanpercentile(d["fiar_max"], 95)))
    axB.set_xlabel("FIAR (tract median premium / median income)")
    axB.set_ylabel("DII  ( >0 = mean deductible rose )")
    axB.set_title("B. E[DII | FIAR], 20 vigintiles", fontsize=11, loc="left")
    axB.legend(fontsize=8, frameon=False)

    # --- C: DII vs CDI ---
    a = both["DII"].to_numpy(dtype=float)
    b = both["CDI_panel"].to_numpy(dtype=float)
    ok = np.isfinite(a) & np.isfinite(b)
    lim_a = float(np.nanpercentile(np.abs(a[ok]), 99))
    lim_b = float(np.nanpercentile(np.abs(b[ok]), 99))
    m = ok & (np.abs(a) <= lim_a) & (np.abs(b) <= lim_b)
    hb = axC.hexbin(b[m], a[m], gridsize=55, cmap="Blues", bins="log", mincnt=1)
    fig.colorbar(hb, ax=axC, label="tracts (log scale)")
    axC.axhline(0.0, color="#a33", lw=1.0)
    axC.axvline(0.0, color="#a33", lw=1.0)
    axC.set_xlabel("CDI  ( >0 = coverage per policy fell )")
    axC.set_ylabel("DII  ( >0 = mean deductible rose )")
    axC.set_title(f"C. DII vs CDI, {int(m.sum()):,} tracts (central 99%)",
                  fontsize=11, loc="left")

    fig.suptitle("SQ2 diagnostic: can DII as measured show a threshold? "
                 "(measurement only -- nothing re-specified)", fontsize=12)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    path = os.path.join(OUT_FIGS, "sq2_dii_diagnostic.png")
    fig.savefig(path, dpi=200)
    plt.close(fig)
    return path


if __name__ == "__main__":
    main()
