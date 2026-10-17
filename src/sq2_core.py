"""sq2_core.py - the SQ2 family core: in-force outcome aggregation and indicators

PURPOSE   Defines once how a tract's coverage and deductible outcomes are
          aggregated from the in-force NFIP records (with the Connecticut key
          harmonised on request), the six change indicators, their roll-ups,
          and the resampling and rank statistics the indicator stages share.
          Imported by 07b, 10_SQ2_indicators, 10_SQ2_threshold, 11, 11b and 14,
          by two SQ2 diagnostic scripts and by six test modules.
INPUTS    none (library). Loads 07_acs_nfip_match.py at import for its in-force
          predicate. aggregate_outcome_year and
          aggregate_outcome_year_ct_harmonised read, when called, the NFIP
          parquet (and for Connecticut the crosswalk and CT relationship file)
          whose paths the caller passes.
OUTPUTS   1 in force      in_force_sql
          2 aggregation   aggregate_outcome_year,
                          aggregate_outcome_year_ct_harmonised
          3 vocabulary    SUM_COLS, DII_SIGN, ZONE_KEY_SEP, PANEL_TRACT_KEY,
                          INDICATOR_META,
                          INDICATORS
          4 formulas      safe_ratio, indicators_from_component_sums,
                          ratio_of_sums_indicators
          5 roll-up       rollup_geo, rollup_cache
          6 resampling    rows_by_group, cluster_bootstrap_ci,
                          state_county_bootstrap
          7 rank stats    average_ranks, mwu_normal_approx, holm_pvalues
          8 console       print_comparison
CONTENTS  1 THE IN-FORCE PREDICATE                 in_force_sql
          2 THE THRESHOLD-FAMILY OUTCOME AGGREGATION aggregate_outcome_year
          3 THE INDICATOR VOCABULARY               (constants)
          4 INDICATOR FORMULAS                     safe_ratio
          5 GEO ROLL-UP                            _geo_key
          6 CLUSTER RESAMPLING                     rows_by_group
          7 RANK STATISTICS                        average_ranks
          8 CONSOLE - the group-comparison table   print_comparison
CONTRACT  Family core: see core_io's LAYERING RULE. Importing this module prints
          nothing, reads or writes no data file, runs no subprocess and mutates
          no global state, with ONE qualification: it EXECUTES
          07_acs_nfip_match.py through core_io.load_sibling (alias
          "_acsnfip_match_for_sq2_core"), see section 1. Everything else is
          pure, and the two bootstrap helpers consume only the Generator they
          are handed. aggregate_outcome_year and print_comparison print to the
          console. No pipeline number: a library has no position in the
          data-dependency order and a numbered module can only be reached
          through load_sibling, so consumers write `import sq2_core`.
          tests/test_in_force_single_definition.py counts exactly one in-force
          wrapper here.
REGISTER  Package A; D4; CL-1 B4b; CL-4.3; C20; D-SQ4-CT (archive)
"""

from __future__ import annotations

import math
import os
import sys
from typing import Any

import duckdb
import numpy as np
import pandas as pd

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
# The neutral geography layer. core_geo declares itself "the CORE layer, beside
# core_io and core_stats: importable by anything, importing nothing from the
# project", so this is the same layering relationship as core_io above. It is
# needed by aggregate_outcome_year_ct_harmonised() below, and by nothing else
# here: this module knows what a policy is, not what a planning region is.
import core_geo

# The neutral provenance layer, for load_sibling only. core_io knows about files,
# hashes, git and the console and nothing about any question family.
import core_io

# The glossary (core layer): the indicator names below are read from it.
import labels as GL

# The NFIP schema layer: the one deductible code -> USD table (F-125).
import nfip_universes

# =============================================================
# 1  THE IN-FORCE PREDICATE
# =============================================================
# THE ONE IMPORT-TIME QUALIFICATION. Importing this module EXECUTES
# 07_acs_nfip_match.py, through core_io.load_sibling, to reach the single
# definition of the in-force predicate (_MATCH below). 07 guards its pipeline
# behind `if __name__ == "__main__"`, so that load reads no data, runs no
# analysis, prints nothing and writes nothing -- but it is a module execution.
#
# WHAT DELIBERATELY DOES NOT LIVE IN THIS MODULE
#   aggregate_year, crosswalk_harmonize, build_panel, sample_mask
#       the SQ2 national PIPELINE. They read the NFIP parquet and the Census
#       relationship file; they are stage work, not shared vocabulary.
#   morans_i_county_block
#       still in 10_SQ2_indicators.py, because nothing outside it calls it. It
#       is a disclosure attached to the national run, and moving a symbol with
#       one caller into a shared core would make the core describe the stage
#       rather than the other way round.
#   weighted_quantiles, national_income_tercile_cuts, morans_i_block_residuals
#       neutral algorithms with callers in more than one QUESTION FAMILY. They
#       are in core_stats, one layer down, and this module does not re-export
#       them: a caller that wants one writes `import core_stats`, so there is
#       exactly one address for each.

# --- 07_acs_nfip_match, by file path, for ONE DEFINITION HELPER: the in-force
#     predicate. Every query below aggregates raw NFIP records, and each must ask
#     the project's single definition of "in force in year Y" rather than spell
#     the condition out. 07 guards its module-level code, so this loads no data,
#     runs no analysis, prints nothing and writes nothing — see the IMPORT
#     CONTRACT note above, which this line qualifies rather than breaks. ---
_MATCH = core_io.load_sibling("07_acs_nfip_match.py", "_acsnfip_match_for_sq2_core")


#: 07's checked in-force wrapper (D4.4: the one copy). The name stays, so the
#: call sites below and the callers outside this file keep reading it.
in_force_sql = _MATCH.in_force_sql_checked


# =============================================================
# 2  THE THRESHOLD-FAMILY OUTCOME AGGREGATION
# =============================================================

#: D-M1 (docs/decisions_sq4.md): crsClassCode is the CRS class used to rate the
#: policy; 1-9 carry a discount, 10 participates without one, NULL is outside
#: the CRS. Both no-discount forms are one group.
CRS_FIELD: str = "crsClassCode"
CRS_DISCOUNT_CLASSES: tuple[int, int] = (1, 9)
CRS_NO_DISCOUNT_CLASS: int = 10


def _crs_columns_sql() -> str:
    """D4.9 (H4e): the CRS class counts of include_crs, in policies per tract.
    crs_class_mean_discount is the policy-weighted mean class among class 1-9
    policies (preregistration_sq4.md A2: lower class = deeper discount); NULL
    where the tract has none."""
    lo, hi = CRS_DISCOUNT_CLASSES
    f = CRS_FIELD
    return f""",
        COUNT(CASE WHEN {f} BETWEEN {lo} AND {hi} THEN 1 END)      AS n_crs_discount,
        COUNT(CASE WHEN {f} = {CRS_NO_DISCOUNT_CLASS} THEN 1 END)  AS n_crs_class10,
        COUNT(CASE WHEN {f} IS NULL THEN 1 END)                    AS n_crs_null,
        AVG(CASE WHEN {f} BETWEEN {lo} AND {hi}
                 THEN CAST({f} AS DOUBLE) END)                     AS crs_class_mean_discount"""


def aggregate_outcome_year(
    con: duckdb.DuckDBPyConnection, nfip_path: str, year: int, include_controls: bool,
    include_crs: bool = False,
) -> pd.DataFrame:
    """
    Tract-level coverage/deductible/(SFHA/pre-FIRM) aggregates for
    *year*, using the SAME in-force filter as 07_acs_nfip_match.py's
    aggregate_year(), because it asks the same function for it:
    07_acs_nfip_match.in_force_predicate, the project's single definition of "in
    force in year Y" (a point-in-time snapshot under config.IN_FORCE_MODE =
    "snapshot"), reached through in_force_sql() so a divergence from config
    raises instead of quietly counting a different unit. The condition is not
    restated here.

    Coverage is measured two ways. The HEADLINE mean_coverage is per-policy
    TOTAL coverage = totalBuildingInsuranceCoverage + contents (NULL contents
    -> 0), matching 10_SQ2_indicators.py's COVERAGE_SCOPE="total"
    headline so CDI is the SAME estimand in both scripts; contents is already
    capped at $100k upstream (03_ Filter 7), so no cap is re-applied here.
    mean_coverage_building (totalBuildingInsuranceCoverage only -- the real
    column name, NOT "buildingCoverage") is carried alongside as the CDI
    building-only sensitivity variant (== 10_SQ2_indicators's COVERAGE_SCOPE="building").
    The coverage/replacement-cost ratio excludes policies with NULL/non-
    positive buildingReplacementCost from that ratio only. Re-measured
    2026-07-29 on nfip_sfh_analysis.parquet, over the in-force population the
    query aggregates, counting NULL and non-positive values (both fail the
    `> 0` test):
        2023  489,867 NULL (19.61%) + 40,079 non-positive (1.60%) = 21.22%
        2024  664,645 NULL (26.98%) + 36,182 non-positive (1.47%) = 28.45%
    This affects the CDI_ratio robustness variant only, never the headline CDI.

    NULL RATE OF THE TWO CONTROLS (measured 2026-07-29). ratedFloodZone and
    postFIRMConstructionIndicator are NEVER NULL -- 0 of 7,696,049 rows in the
    file, and 0 in each in-force year -- so sfha_share's ELSE branch and
    prefirm_share's ELSE branch impute nothing. postFIRMConstructionIndicator
    is a two-valued boolean (3,910,187 False / 3,785,862 True). The HEADLINE deductible
    (SQ2-DED, 2026-10-17) is the per-policy BUILDING deductible, mean_deductible_building
    (== 10_SQ2_indicators's DII_building). The per-policy TOTAL (combined) deductible =
    building$ + (contents$ if contents coverage > 0), matching 10_SQ2_indicators's
    DII_combined/Dk (see the CASE-builder comment below), is carried alongside as
    mean_deductible_combined, the robustness outcome (the headline from C1 until
    SQ2-DED). Deductible codes map
    through nfip_universes.DEDUCTIBLE_USD; a NULL/unmapped BUILDING code drops the policy from
    both deductible means (AVG-ignores-NULL), a NULL/unmapped CONTENTS code
    contributes $0 to the combined deductible -- both matching 10_SQ2_indicators.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
    nfip_path : str
        Absolute path to nfip_sfh_analysis.parquet.
    year : int
    include_controls : bool
        If True, also compute sfha_share and prefirm_share (only needed for
        BASELINE_YEAR -- these are predetermined controls, not outcome-year
        aggregates).
    include_crs : bool
        D4.9 (H4e): if True, also the CRS class counts of _crs_columns_sql
        (n_crs_discount, n_crs_class10, n_crs_null, crs_class_mean_discount) -
        on the same rows and the same in-force predicate as n_policies, so H4e
        has no second counting definition. Off by default: no other caller's
        query changes.

    Returns
    -------
    pd.DataFrame
        One row per tract with fips11, n_policies, mean_coverage (total),
        mean_coverage_building, mean_coverage_ratio, mean_deductible_building
        (the headline, SQ2-DED), mean_deductible_combined (building+contents,
        robustness),
        and (if include_controls) sfha_share, prefirm_share.
    """
    # Deductible-code -> USD CASE expressions, one per code column, built from
    # the SAME nfip_universes.DEDUCTIBLE_USD map (10_SQ2_indicators.py "V9: identical
    # code universe"). The COMBINED per-policy deductible
    # replicates 10_SQ2_indicators's Dk exactly:
    #   Dk_i = building$_i + (contents$_i COALESCE'd to 0, ONLY when
    #          totalContentsInsuranceCoverage > 0)
    # Dk_i is NULL exactly when the BUILDING code is NULL/unmapped, so AVG(Dk)
    # equals 10_SQ2_indicators's ded_k_sum / n_ded_b (mean over policies with a known building
    # code) -- DuckDB's AVG drops the building-NULL rows, matching that script's
    # "denominator-consistent count". A NULL/unmapped CONTENTS code contributes
    # $0 to Dk (COALESCE), never a fabricated dollar amount (283 such rows in
    # the real data). Contents 'H' does not occur; building 'H' removed upstream
    # (03 Filter 8). mean_deductible_building is the headline since SQ2-DED
    # (== 10_SQ2_indicators's DII_building); the combined mean is the robustness
    # outcome.
    def _deductible_case(code_col: str) -> str:
        return "CASE " + " ".join(
            f"WHEN {code_col} = '{code}' THEN {amt}" for code,
            amt in nfip_universes.DEDUCTIBLE_USD.items()
        ) + " ELSE NULL END"

    # Escape single quotes in the parquet path before interpolating it into the
    # SQL string literal below. DuckDB's read_parquet() takes the filename as a
    # string literal (not a bind parameter), so a path containing an apostrophe
    # would otherwise terminate the literal early / corrupt the query. `year` is
    # an int config constant and needs no escaping.
    nfip_path_sql = nfip_path.replace("'", "''")

    building_ded_case = _deductible_case("buildingDeductibleCode")
    contents_ded_case = _deductible_case("contentsDeductibleCode")
    combined_ded_case = (
        f"{building_ded_case} + CASE WHEN totalContentsInsuranceCoverage > 0 "
        f"THEN COALESCE({contents_ded_case}, 0) ELSE 0 END"
    )

    where_sql = in_force_sql(year)

    extra_cols_sql = ""
    if include_controls:
        extra_cols_sql = """,
        AVG(CASE WHEN ratedFloodZone LIKE 'A%' OR ratedFloodZone LIKE 'V%'
                 THEN 1.0 ELSE 0.0 END)                          AS sfha_share,
        AVG(CASE WHEN postFIRMConstructionIndicator THEN 0.0 ELSE 1.0 END) AS prefirm_share"""
    if include_crs:
        extra_cols_sql += _crs_columns_sql()

    query = f"""
    SELECT
        censusTract AS fips11,
        COUNT(*) AS n_policies,
        AVG(totalBuildingInsuranceCoverage
            + COALESCE(totalContentsInsuranceCoverage, 0)) AS mean_coverage,
        AVG(totalBuildingInsuranceCoverage)               AS mean_coverage_building,
        AVG(CASE WHEN buildingReplacementCost > 0
                 THEN totalBuildingInsuranceCoverage * 1.0 / buildingReplacementCost
                 ELSE NULL END) AS mean_coverage_ratio,
        AVG({building_ded_case}) AS mean_deductible_building,
        AVG({combined_ded_case}) AS mean_deductible_combined,
        -- contents take-up: share of in-force policies that carry contents
        -- coverage, for the CTU margin (CTU = share_contents_y0 - share_contents_y1).
        AVG(CASE WHEN totalContentsInsuranceCoverage > 0 THEN 1.0 ELSE 0.0 END)
            AS share_contents{extra_cols_sql}
    FROM read_parquet('{nfip_path_sql}')
    WHERE {where_sql}
    GROUP BY censusTract
    ORDER BY censusTract
    """
    df = con.execute(query).df()
    # Carry the predicate this aggregate was actually built under, so a caller
    # that has to name the counting unit in an error message can read it back
    # instead of asking 07 a second time (the second ask is what
    # tests/test_in_force_single_definition.py forbids: a call the config check
    # in the wrapper has not seen).
    df.attrs["in_force_predicate"] = where_sql
    df["fips11"] = df["fips11"].astype(str).str.split(".").str[0].str.zfill(11)
    print(f"  Year {year}: {len(df):,} tracts with >=1 in-force policy "
          f"({'controls included' if include_controls else 'coverage/deductible only'})")
    return df


def aggregate_outcome_year_ct_harmonised(
    con: duckdb.DuckDBPyConnection, nfip_path: str, year: int, include_controls: bool,
    crosswalk_path: str, ct_relationship_path: str, context: str = "",
    include_crs: bool = False,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """aggregate_outcome_year(), with the tract key on the SAME Connecticut
    identifier vintage as 07_acs_nfip_match.py's fiar_tract panel.

    THE PROBLEM THIS EXISTS TO FIX
    ------------------------------
    Raw NFIP `censusTract` carries Connecticut's LEGACY county-based GEOIDs
    (09001-09015). 07_acs_nfip_match.py renames its tract key through
    core_geo.harmonize_ct_tracts, so fiar_tract carries the 2022 PLANNING-REGION
    GEOIDs (09110-09190). aggregate_outcome_year() above re-aggregates raw NFIP
    and does not rename, so the two sides of every Connecticut join miss each
    other completely: measured on the 2026-08-10 tree, 282 of 25,505 baseline
    tracts, all Connecticut, all NaN on the fresh side, zero elsewhere.
    10_SQ2_threshold.py's _assert_cer_denominator_agrees() raises on exactly
    that mismatch.

    WHAT THIS IS, AND WHAT IT DELIBERATELY IS NOT
    ---------------------------------------------
    It is a RENAME of a key column and nothing else. core_geo's mapping is a
    BIJECTION on the 879 non-water Connecticut tracts, asserted on every build,
    so the relabel cannot collide and cannot merge two tracts into one. No row is
    created, no row is dropped, no numeric column is read, recomputed, weighted
    or allocated. Every additive quantity — n_policies above all — and every
    per-policy mean is carried through untouched, and every non-Connecticut row
    passes through bit-identically.

    It is NOT the 2010->2020 vintage crosswalk. It does not area-weight, does not
    fractionally allocate, and does not touch tract vintage. The Connecticut
    question is a different question with a different Census file, and this
    answers only it.

    WHY IT IS A SEPARATE FUNCTION AND NOT A CHANGE TO aggregate_outcome_year()
    --------------------------------------------------------------------------
    The harmonisation is a SEPARATE ENTRY POINT that a caller opts into, rather
    than a change to aggregate_outcome_year() itself, because harmonising inside
    the shared function would silently move every caller's output. A caller's
    sample is that caller's decision, so each one opts in explicitly and the
    change is visible at the call site. That reason stands and this function is
    not to be folded into the base aggregate.

    WHO OPTS IN
    -----------
    * 10_SQ2_threshold.assemble_outcomes — both outcome years, as the
      cross-check of 07b's unit-panel counts.
    * 11_SQ3_equity.policy_counts_2024 and 11b_SQ3_coverage_gaps (the 2024
      presence count).
    Opting in fixes a GEOID-convention mismatch, not a sample criterion
    (author ruling D-SQ4-CT, docs/decisions_sq4.md).

    aggregate_outcome_year() itself remains UNHARMONISED and is the right thing
    to call wherever the raw NFIP tract key is the intended key.

    Returns
    -------
    tuple[pd.DataFrame, dict]
        (aggregate with harmonised fips11, the core_geo harmonisation report).
        The report is returned rather than printed so the caller decides what its
        console shows; core_geo.format_ct_report() renders it in house style.

    Raises
    ------
    AssertionError
        If the rename produces a duplicate tract key. That cannot happen for a
        bijection, so it is checked rather than assumed: a duplicate would mean
        two aggregates silently claiming one tract, which is the one way a pure
        relabel could corrupt a count.

    The arguments are aggregate_outcome_year's (*con*, *nfip_path*, *year*,
    *include_controls*, *include_crs*) plus *crosswalk_path* and
    *ct_relationship_path*, the two Census files the rename is built from, and
    *context*, which names the caller in an error message.
    """
    df = aggregate_outcome_year(con, nfip_path, year, include_controls, include_crs)
    predicate = df.attrs.get("in_force_predicate", "")

    harmonised, report = core_geo.harmonize_ct_tracts(
        df["fips11"], crosswalk_path, ct_relationship_path)
    out = df.copy()
    # .astype(df["fips11"].dtype) keeps the column's ORIGINAL dtype. Without it
    # pandas 3.0 hands back the new `str` dtype where the aggregate had `object`,
    # and the only difference between before and after would no longer be the
    # Connecticut values — it would also be a dtype, silently, on a join key.
    out["fips11"] = pd.Series(harmonised.to_numpy(), index=out.index).astype(
        df["fips11"].dtype)

    dup = out["fips11"].duplicated()
    if bool(dup.any()):
        offenders = sorted(out.loc[dup, "fips11"].unique().tolist())[:8]
        raise AssertionError(
            f"Connecticut harmonisation produced {int(dup.sum())} duplicate tract "
            f"key(s) in the {year} aggregate: {offenders}. core_geo's mapping is a "
            f"bijection, so this cannot happen unless the relationship files "
            f"changed shape; the aggregate is NOT summed here, so a duplicate "
            f"would mean two rows claiming one tract.")

    # attrs do not survive .copy() in every pandas version; restore explicitly so
    # the caller can still read back the predicate this aggregate was built under.
    out.attrs["in_force_predicate"] = predicate
    out.attrs["ct_harmonisation"] = report
    return out, report


# =============================================================
# 3  THE INDICATOR VOCABULARY
# =============================================================

# The numeric columns that flow through crosswalk allocation and roll-up. All are
# extensive (counts or sums), so fractional area-weight allocation is valid and
# summing across many-to-one merges is correct. Means are recomputed from these.
SUM_COLS: list[str] = [
    "n_policies", "n_contents", "n_ded_b", "n_ded_c",
    "cov_sum", "ded_b_sum", "ded_c_sum", "ded_k_sum",
]

# LOCKED: positive = deductible increase. Read together with INDICATOR_META
# below, whose whole content is that a positive value is adverse for all six.
# It is a CONSTANT and not a stage knob: flipping it would invert the sign
# convention of three published indicators. 10_SQ2_indicators.py validates it
# against {+1, -1} at run time and records it in its manifest.
DII_SIGN: float = +1

# Composite panel key separator: "<11-digit tract><SEP><zone>". The tract stays
# FIRST so that county_fips = key[:5] and state_fips = key[:2] keep working
# unchanged, which is what lets the zone panel reuse build_panel and sample_mask
# rather than owning a second copy of the outer-join and floor logic.
ZONE_KEY_SEP: str = "|"

# The panel's tract-unit key column. The name carries the 2020 tract
# vintage the panel is harmonised to (STEP B of 10_SQ2_indicators); since C20
# its values are 07b unit ids. 10_SQ2_indicators and this module read it from
# here (D4.2); 11 reads the column from 10's panel file.
PANEL_TRACT_KEY: str = "fips11_2020"

# The six coverage-erosion indicators — the SINGLE source for their order. Their
# names and one-line meanings come from the glossary (src/labels.py), so a console
# table and a figure call an indicator the same thing. Convention (LOCKED): for ALL
# six a POSITIVE value is adverse, i.e. coverage erosion. (name, one-line meaning.)
INDICATOR_META: dict[str, tuple[str, str]] = {
    code: (GL.label(code), GL.definition(code))
    for code in ("CER", "CDI", "DII_building", "DII_contents", "DII_combined", "CTU")
}
# Canonical indicator order, derived from INDICATOR_META so the two never drift.
INDICATORS: list[str] = list(INDICATOR_META)


# =============================================================
# 4  INDICATOR FORMULAS — the single computation site
# =============================================================
# WHY THIS FILE EXISTS. Several stages need the same indicator formulas,
# roll-up, bootstrap and rank statistics. A leading-underscore symbol in one
# stage that other stages use gives a false "safe to change" signal, and
# reaching it means loading that stage by file path, which executes it. The
# formulas are why the appendix case studies (14) must share them: an FL-vs-AZ
# CER computed from a second implementation would differ from the national CER
# for reasons belonging to the code, not the states.
#
# The formulas below are the ONLY place the six indicators are computed. Every
# other consumer — the vectorized geo rollup (ratio_of_sums_indicators), both
# county-cluster bootstraps (10_SQ2_indicators.county_bootstrap,
# cluster_bootstrap_ci) and the appendix case-study contrasts (14) — routes through
# indicators_from_component_sums. To add or retire an indicator, edit that
# function and INDICATORS; nothing else needs to know.
#
# Everything here is shape-agnostic, so the same code gives identical formulas
# and NaN semantics whether given numpy arrays (one value per geo unit, the
# rollup) or scalar sums (one bootstrap resample).

def safe_ratio(numerator: Any, denominator: Any) -> Any:
    """
    numerator / denominator, NaN wherever denominator <= 0 -- a zero/empty
    denominator yields NaN, never a fabricated finite value. Shape-agnostic:
    array-like in -> ndarray out; scalar in -> numpy scalar out (so the vectorized
    rollup and the scalar bootstrap loops share one definition).
    """
    num = np.asarray(numerator, dtype=float)
    den = np.asarray(denominator, dtype=float)
    result = np.divide(num, den,
                       out=np.full(np.broadcast_shapes(num.shape, den.shape), np.nan),
                       where=den > 0)
    return result if result.ndim else result[()]


def _signed_rel_change(base: Any, later: Any, sign: float = 1.0) -> Any:
    """
    Signed relative change sign * (later - base) / base, NaN where base <= 0.
    sign = -1 makes a DECLINE read positive (CER/CDI: positive = erosion); sign = +1
    makes a RISE read positive (DII: positive = deductible increase).

    Private: the only caller is indicators_from_component_sums below, which is
    where the sign CONVENTION is decided. A stage that reached for this directly
    would be choosing its own convention.
    """
    base_arr = np.asarray(base, dtype=float)
    later_arr = np.asarray(later, dtype=float)
    return safe_ratio(sign * (later_arr - base_arr), base_arr)


def indicators_from_component_sums(cer_p0: Any, cer_p1: Any, sums: Any,
                                   dii_sign: float = DII_SIGN) -> dict[str, Any]:
    """
    The six indicators from summed components -- the one place their formulas live.

    *dii_sign* defaults to the module-level (LOCKED) DII_SIGN so every pipeline caller
    is unchanged; it is a parameter only so the formulas can be unit-tested independently
    of the module global.

    CER is computed from the CER-sample policy counts (cer_p0, cer_p1); every
    intensive-margin indicator from *sums*, a mapping (dict OR DataFrame) of the
    CDI/DII/CTU-sample component sums keyed "{col}_{y0|y1}" for col in SUM_COLS.
    When one sample feeds every indicator (the geo rollup and the per-state
    bootstrap), pass the same policy counts as cer_p0/cer_p1 and inside *sums*.

    Means: coverage = cov_sum / n_policies; building deductible = ded_b_sum / n_ded_b;
    contents deductible = ded_c_sum / n_ded_c (holders only); combined deductible =
    ded_k_sum / n_ded_b -- NOT / n_policies: ded_k_sum is NULL exactly when the building
    code is (~0.14% of policies), so n_ded_b is the denominator-consistent count (matches
    Db/Dc, and the "combined" variant in deductible_distribution which also drops NULL
    building codes); contents take-up = n_contents / n_policies. Every division is
    guarded (-> NaN) by safe_ratio.

    Returns {CER, CDI, DII_building, DII_contents, DII_combined, CTU}, each a
    scalar or a Series as the inputs are, positive = adverse.
    """
    p0, p1 = sums["n_policies_y0"], sums["n_policies_y1"]
    cov_mean0, cov_mean1 = safe_ratio(sums["cov_sum_y0"], p0),   safe_ratio(sums["cov_sum_y1"], p1)
    ded_bldg0, ded_bldg1 = safe_ratio(sums["ded_b_sum_y0"],
                                      sums["n_ded_b_y0"]), safe_ratio(sums["ded_b_sum_y1"],
                                                                      sums["n_ded_b_y1"])
    ded_cont0, ded_cont1 = safe_ratio(sums["ded_c_sum_y0"],
                                      sums["n_ded_c_y0"]), safe_ratio(sums["ded_c_sum_y1"],
                                                                      sums["n_ded_c_y1"])
    ded_comb0, ded_comb1 = safe_ratio(sums["ded_k_sum_y0"],
                                      sums["n_ded_b_y0"]), safe_ratio(sums["ded_k_sum_y1"],
                                                                      sums["n_ded_b_y1"])
    takeup0,   takeup1   = safe_ratio(sums["n_contents_y0"], p0), safe_ratio(sums["n_contents_y1"],
                                                                             p1)
    return {
        # fewer policies = erosion
        "CER":          _signed_rel_change(cer_p0, cer_p1, sign=-1.0),
        # thinner coverage = positive
        "CDI":          _signed_rel_change(cov_mean0, cov_mean1, sign=-1.0),
        "DII_building": dii_sign * _signed_rel_change(ded_bldg0, ded_bldg1, sign=1.0),
        "DII_contents": dii_sign * _signed_rel_change(ded_cont0, ded_cont1, sign=1.0),
        "DII_combined": dii_sign * _signed_rel_change(ded_comb0, ded_comb1, sign=1.0),
        # take-up fall positive
        "CTU":          takeup0 - takeup1,
    }


def ratio_of_sums_indicators(g: pd.DataFrame) -> pd.DataFrame:
    """
    Vectorized ratio-of-sums indicators from a frame of already-summed columns
    (one row per geo unit; columns SUM_COLS x {_y0,_y1}), plus the descriptive
    P_y0/P_y1 and contents-take-up columns the distribution and figure steps read.
    Indicator formulas are delegated to indicators_from_component_sums (single
    source of truth); a single sample feeds all six here, so the CER-sample policy
    counts equal the intensive-margin ones.
    """
    p0, p1 = g["n_policies_y0"], g["n_policies_y1"]
    out = pd.DataFrame({"geo_key": g["geo_key"].to_numpy()})
    out["n_tracts"] = g["n_tracts"].to_numpy() if "n_tracts" in g else np.nan
    out["P_y0"], out["P_y1"] = p0.to_numpy(), p1.to_numpy()
    for name, values in indicators_from_component_sums(p0, p1, g).items():
        out[name] = values
    out["share_contents_y0"] = safe_ratio(g["n_contents_y0"], p0)
    out["share_contents_y1"] = safe_ratio(g["n_contents_y1"], p1)
    return out


# =============================================================
# 5  GEO ROLL-UP
# =============================================================

def _geo_key(panel: pd.DataFrame, geo_level: str) -> pd.Series:
    """Map the panel to the reporting key for *geo_level*.

    Private: the only caller is rollup_geo below. A stage that needs a different
    grouping asks rollup_geo for a level rather than building a key itself.
    """
    if geo_level == "zone":
        # Only valid on a zone panel (10's _unit_panel_for(by_zone=True)), whose rows
        # are unit x zone cells. Lets the zone contrast reuse rollup_geo and therefore the canonical
        # indicator formulas, instead of a second roll-up implementation.
        return panel["zone"]
    if geo_level == "zone_tercile":
        # The same zone cells crossed with the income tercile the cell's tract
        # falls in (column income_group, attached by
        # 10_SQ2_indicators.zone_tercile_matrix). The composite key means the
        # zone x tercile matrix runs through rollup_geo unchanged, so its cells
        # are ratio-of-sums exactly as the zone rows they must sum to.
        return panel["zone"] + ZONE_KEY_SEP + panel["income_group"]
    if geo_level == "tract":
        return panel[PANEL_TRACT_KEY]
    if geo_level == "county":
        return panel["county_fips"]
    if geo_level == "state":
        return panel["state_fips"]
    if geo_level == "national":
        return pd.Series(["ALL"] * len(panel), index=panel.index)
    raise ValueError(f"GEO_LEVEL must be tract/county/state/national/zone/"
                     f"zone_tercile, got {geo_level!r}")


def rollup_geo(panel: pd.DataFrame, mask: pd.Series, geo_level: str) -> pd.DataFrame:
    """Sum SUM_COLS to the geo key over the masked panel, then compute indicators.

    *panel* is the tract (or unit) panel of component sums, *mask* the rows to use
    and *geo_level* the level the key is built at (_geo_key: tract, county,
    State or national). Returns one row per key with the summed components,
    n_tracts and the indicators of ratio_of_sums_indicators."""
    sub = panel[mask].copy()
    sub["geo_key"] = _geo_key(sub, geo_level)
    cols = [f"{c}_{y}" for c in SUM_COLS for y in ("y0", "y1")]
    g = sub.groupby("geo_key", as_index=False)[cols].sum()
    # n_tracts via a keyed merge (NOT positional): join on geo_key so the count can never
    # misalign with the summed rows even if group ordering ever changed.
    sizes = sub.groupby("geo_key", as_index=False).size().rename(columns={"size": "n_tracts"})
    g = g.merge(sizes, on="geo_key", how="left")
    return ratio_of_sums_indicators(g)


def rollup_cache(panel: pd.DataFrame):
    """
    Memoized rollup_geo over *panel*: returns get(tag, mask, level) -> frame, computing
    each groupby once and reusing it for every indicator that shares the (sample & group)
    mask. rollup_geo computes ALL six indicators and carries no randomness, so caching is
    a pure compute saving with byte-identical results. *tag* is a stable string that must
    uniquely identify *mask*; the memo is per-call (no cross-call staleness). Used by
    10_SQ2_indicators' income-group tests and 14_casestudies' FL-AZ tests, which
    otherwise recompute the same rollup once per indicator. Bootstrap CIs are
    NOT routed through this (they consume the RNG in order).
    """
    cache: dict = {}

    def get(tag: str, mask: pd.Series, level: str) -> pd.DataFrame:
        key = (tag, level)
        if key not in cache:
            cache[key] = rollup_geo(panel, mask, level)
        return cache[key]

    return get


# =============================================================
# 6  CLUSTER RESAMPLING
# =============================================================

def rows_by_group(keys: np.ndarray) -> tuple[np.ndarray, dict[Any, np.ndarray]]:
    """
    (uniq_keys, {key -> ascending row indices}) for cluster resampling, built in
    O(n log n) via one argsort + searchsorted -- far cheaper than a per-key np.where
    when there are thousands of groups (the county bootstrap runs once per grid cell).
    uniq is np.unique's sorted order and each key maps to exactly the row indices np.where
    would give, so the resampled draws and sums are byte-identical to the per-key version.

    *keys* is the cluster key of every row. Returns (uniq_keys, {key: row
    indices}).
    """
    uniq = np.unique(keys)
    order = np.argsort(keys, kind="stable")
    sorted_keys = keys[order]
    lo = np.searchsorted(sorted_keys, uniq, side="left")
    hi = np.searchsorted(sorted_keys, uniq, side="right")
    return uniq, {uniq[i]: order[lo[i]:hi[i]] for i in range(len(uniq))}


def cluster_bootstrap_ci(sub: pd.DataFrame, cluster_col: str, indicator: str,
                         n_boot: int, rng: np.random.Generator) -> tuple[float, float]:
    """
    95% percentile CI for ONE ratio-of-sums *indicator*, resampling the clusters in
    *cluster_col* with replacement over the already-masked subset *sub*. Core of
    state_county_bootstrap (cluster=county) -- one resample per replicate, recompute
    the indicator from the summed components. Unknown indicator name -> NaN. Returns
    (nan, nan) if the subset or every replicate is empty.

    (10_SQ2_indicators.county_bootstrap is deliberately NOT routed through this: it
    feeds ALL six indicators from a single resample using a split CER / CDI-DII sample.)
    """
    if len(sub) == 0:
        return float("nan"), float("nan")
    uniq, key_to_rows = rows_by_group(sub[cluster_col].to_numpy())
    sum_cols = [f"{c}_{y}" for c in SUM_COLS for y in ("y0", "y1")]
    M = sub[sum_cols].to_numpy(dtype=float)
    idx = {name: i for i, name in enumerate(sum_cols)}

    boot = np.empty(n_boot)
    n_clusters = len(uniq)
    for b in range(n_boot):
        draw = uniq[rng.integers(n_clusters, size=n_clusters)]
        rows = np.concatenate([key_to_rows[k] for k in draw])
        sums = {name: float(M[rows, idx[name]].sum()) for name in sum_cols}
        boot[b] = indicators_from_component_sums(
            sums["n_policies_y0"], sums["n_policies_y1"], sums).get(indicator, np.nan)
    boot = boot[np.isfinite(boot)]
    if len(boot) == 0:
        return float("nan"), float("nan")
    return float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5))


def state_county_bootstrap(panel: pd.DataFrame, mask: pd.Series, indicator: str,
                           n_boot: int, rng: np.random.Generator) -> tuple[float, float]:
    """Within-state county-cluster bootstrap CI for one state aggregate indicator.

    *panel* is the tract panel of component sums, *mask* the rows of one State,
    *indicator* the indicator name (CER, CDI, ...), *n_boot* the replicates and
    *rng* the generator. Returns cluster_bootstrap_ci's 95 % percentile (lower,
    upper), resampling counties (county_fips) within the State."""
    return cluster_bootstrap_ci(panel[mask], "county_fips", indicator, n_boot, rng)


# =============================================================
# 7  RANK STATISTICS
# =============================================================

def average_ranks(a: np.ndarray) -> np.ndarray:
    """
    Fractional ranks 1..n where TIED values share their MEAN rank (the scipy
    rankdata method="average" convention). Ordinal ranks (argsort().argsort())
    give tied values distinct consecutive ranks, which biases the Mann-Whitney U
    whenever ties are present -- and CER == 1.0 for every full-exit unit, so ties
    are guaranteed in the group comparisons that call mwu_normal_approx. Inputs
    are assumed finite (the caller strips NaN).
    """
    order = a.argsort(kind="stable")
    sorted_a = a[order]
    _, inv, counts = np.unique(sorted_a, return_inverse=True, return_counts=True)
    # 1-based sorted positions occupied by each tie group -> their mean rank.
    bounds = np.concatenate([[0], np.cumsum(counts)])
    group_mean_rank = (bounds[:-1] + bounds[1:] + 1) / 2.0
    ranks = np.empty(len(a), dtype=float)
    ranks[order] = group_mean_rank[inv]
    return ranks


def mwu_normal_approx(x: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    """
    Two-sided Mann-Whitney U with a tie-corrected normal-approximation p-value.
    Uses average (mid-)ranks via average_ranks so BOTH the U statistic and its
    variance are tie-consistent (no continuity correction -> matches scipy
    method="asymptotic", use_continuity=False).

    This variant FILTERS NaN: it strips non-finite values from each group
    before ranking and returns (nan, nan) when either group is then empty.
    The dynamic-indicator comparisons need that, because an indicator is NaN
    wherever its denominator was zero.

    This is the project's ONLY Mann-Whitney implementation: 10_SQ2_indicators
    (income terciles) and 14_casestudies (the FL-vs-AZ contrasts) call it here.
    13_figures.py only consumes the p-values from the CSVs and computes no MWU
    of its own.

    *x* and *y* are the two groups' values. Returns (U of x, two-sided p).
    """
    x = x[np.isfinite(x)]
    y = y[np.isfinite(y)]
    nx, ny = len(x), len(y)
    if nx == 0 or ny == 0:
        return float("nan"), float("nan")
    combined = np.concatenate([x, y])
    ranks = average_ranks(combined)
    u1 = ranks[:nx].sum() - nx * (nx + 1) / 2.0
    _, tc = np.unique(combined, return_counts=True)
    N = nx + ny
    var_u = (nx * ny / (N * (N - 1))) * ((N ** 3 - N) / 12.0 - (tc ** 3 - tc).sum() / 12.0)
    z = (u1 - nx * ny / 2.0) / math.sqrt(max(var_u, 1e-12))
    p = 2 * (1 - 0.5 * (1 + math.erf(abs(z) / math.sqrt(2))))
    return float(u1), float(p)


def holm_pvalues(pvals: dict[str, float]) -> dict[str, float]:
    """
    Holm-Bonferroni step-down adjusted p-values across a small fixed family of tests
    (monotone non-decreasing in sorted order, capped at 1.0). Non-finite p-values are
    excluded from the family and returned as NaN.

    *pvals* maps each test to its raw p. Returns the same keys with Holm-adjusted
    values (NaN for a non-finite input).
    """
    finite = {k: v for k, v in pvals.items() if np.isfinite(v)}
    items = sorted(finite.items(), key=lambda kv: kv[1])
    m = len(items)
    adj = {k: float("nan") for k in pvals}
    running = 0.0
    for i, (k, p) in enumerate(items):
        running = max(running, min((m - i) * p, 1.0))
        adj[k] = running
    return adj


# =============================================================
# 8  CONSOLE — the group-comparison table
# =============================================================
# ASCII only (Windows consoles default to cp1252 and choke on box-drawing /
# arrow glyphs), matching the calling stage's console.

def print_comparison(df: pd.DataFrame, key_col: str, groups: list[str],
                     agg_col: str, test_row: str, p_col: str,
                     test_title: str, indent: str = "    ") -> None:
    """
    Compact per-indicator group comparison for
    10_SQ2_indicators.income_group_tests. One row per indicator; one column per
    group holding that group's POOLED aggregate; then
    the group-vs-group test p-value and a '*' when p < 0.05. The full per-group detail
    (CIs, medians, counts) still goes to the CSV; here we show only the comparison the
    step is actually making.

      df       results frame from 10_SQ2_indicators.income_group_tests
      key_col  column naming the group ("group")
      groups   descriptive group labels to show as columns (e.g. ["low","medium","high"])
      agg_col  pooled-aggregate column ("pooled_aggregate")
      test_row key_col value of the Mann-Whitney row (e.g. "low_vs_high_MWU")
      p_col    p-value column to show (Holm-adjusted where available)
    """
    gw = 11
    head = f"{'indicator':<14}" + "".join(f"{g:>{gw}}" for g in groups)
    head += f"{test_title + ' p':>16}"
    print(indent + head)
    print(indent + "-" * len(head))
    for name in INDICATORS:
        sub = df[df["indicator"] == name]
        cells = ""
        for g in groups:
            row = sub[sub[key_col] == g]
            v = (float(row[agg_col].iloc[0]) if len(row) and pd.notna(row[agg_col].iloc[0])
                 else float("nan"))
            cells += f"{v:>+{gw}.4f}" if np.isfinite(v) else f"{'--':>{gw}}"
        trow = sub[sub[key_col] == test_row]
        p = (float(trow[p_col].iloc[0]) if len(trow) and pd.notna(trow[p_col].iloc[0])
             else float("nan"))
        if np.isfinite(p):
            sig = " *" if p < 0.05 else "  "
            ptxt = f"{p:>14.3f}{sig}"
        else:
            ptxt = f"{'--':>16}"
        print(indent + f"{name:<14}" + cells + ptxt)
    print(indent + "values = pooled ratio-of-sums per group;  '*' = p < 0.05 (full detail in the "
                   "CSV)")
