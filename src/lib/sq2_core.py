"""Shared SQ2 code: in-force outcome aggregation, indicators, statistics.

The module defines once how a tract's coverage and deductible outcomes are
aggregated from the in-force NFIP records (with the Connecticut key
harmonised on request), the six change indicators and their roll-ups, and
the resampling and rank statistics the indicator stages share, and the
definitions of the H2 test (section 9). Stages 10_SQ2_indicators,
10_SQ2_threshold, 11, 11b, 12 and sq2_h2a_breadth and several test modules
import it.

Notes
-----
The module is a family core (see the layering rule in core_io). Importing
it prints nothing, reads or writes no data file, runs no subprocess and
changes no global state, with one qualification: it executes
07_acs_nfip_match.py through core_io.load_sibling to reach the in-force
predicate (section 1). The aggregation functions read the NFIP parquet,
and for Connecticut the crosswalk and CT relationship file, only when
called. The bootstrap helpers consume only the Generator they are given.
The file name has no pipeline number because a numbered module can only be
reached through load_sibling, so consumers write `import sq2_core`.
tests/test_in_force_single_definition.py counts exactly one in-force
wrapper here.
"""

from __future__ import annotations

import math
from typing import Any

import duckdb
import numpy as np
import pandas as pd

# Core geography layer, used only by aggregate_outcome_year_ct_harmonised:
# this module knows what a policy is, not what a planning region is.
import core_geo

# Core provenance layer, for load_sibling only.
import core_io

# The glossary (core layer): the indicator names below are read from it.
import labels as GL

# The NFIP schema layer: the one deductible code -> USD table.
import nfip_universes

# =============================================================
# 1  THE IN-FORCE PREDICATE
# =============================================================
# Importing this module executes 07_acs_nfip_match.py through
# core_io.load_sibling to reach the single definition of "in force in year Y".
# 07 guards its pipeline behind `if __name__ == "__main__"`, so the load reads
# no data, prints nothing and writes nothing.
#
# Kept out of this module: aggregate_year, crosswalk_harmonize, build_panel
# and sample_mask, which read the NFIP parquet and the Census relationship
# file and are stage work; morans_i_county_block, which only
# 10_SQ2_indicators calls; and the neutral algorithms of core_stats
# (weighted_quantiles, national_income_tercile_cuts,
# morans_i_block_residuals), which this module does not re-export, so each
# has one address.

_MATCH = core_io.load_sibling("07_acs_nfip_match.py", "_acsnfip_match_for_sq2_core")


#: 07's checked in-force wrapper, the one copy. Callers outside this file
#: borrow it as sq2_core.in_force_sql.
in_force_sql = _MATCH.in_force_sql_checked


# =============================================================
# 2  THE THRESHOLD-FAMILY OUTCOME AGGREGATION
# =============================================================

#: crsClassCode is the CRS class used to rate the policy: 1-9 carry a
#: discount, 10 participates without one, NULL is outside the CRS
#: (docs/decisions_sq4.md, D-M1). Both no-discount forms are one group.
CRS_FIELD: str = "crsClassCode"
CRS_DISCOUNT_CLASSES: tuple[int, int] = (1, 9)
CRS_NO_DISCOUNT_CLASS: int = 10


def _crs_columns_sql() -> str:
    """Return the SQL columns of the CRS class counts for H7."""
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
    """Aggregate a year's in-force policies to tract outcome means.

    The in-force filter is 07's in_force_predicate, the project's single
    definition of "in force in year Y" (a point-in-time snapshot under
    config.IN_FORCE_MODE = "snapshot"), reached through in_force_sql() so
    a divergence from config raises; 07's aggregate_year() uses the same
    filter, and the condition is not restated here.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Open DuckDB connection.
    nfip_path : str
        Absolute path to nfip_sfh_analysis.parquet.
    year : int
        Year whose in-force policies are aggregated.
    include_controls : bool
        If True, also compute sfha_share and prefirm_share. Only the
        baseline year needs them: they are predetermined controls, not
        outcome-year aggregates.
    include_crs : bool, default False
        If True, also add the H7 CRS class counts of `_crs_columns_sql` on
        the same rows and in-force predicate as n_policies, so H7 has no
        second counting definition.

    Returns
    -------
    pandas.DataFrame
        One row per tract with fips11, n_policies, mean_coverage (total),
        mean_coverage_building, mean_coverage_ratio,
        mean_deductible_building (headline), mean_deductible_combined
        (robustness), share_contents and, if requested, sfha_share,
        prefirm_share and the CRS columns. attrs["in_force_predicate"]
        holds the predicate used.

    Notes
    -----
    The headline mean_coverage is total coverage per policy, building plus
    contents (NULL contents counts as 0), as in 10_SQ2_indicators'
    COVERAGE_SCOPE="total", so CDI is the same estimand in both; contents
    is already capped at $100k (03, Filter 7). mean_coverage_building is
    the CDI building-only variant. The coverage ratio leaves out policies
    with NULL or non-positive buildingReplacementCost; measured on
    nfip_sfh_analysis.parquet over the in-force population:

        2023  490,403 NULL (19.63%) + 40,198 non-positive (1.61%) = 21.24%
        2024  665,312 NULL (27.00%) + 36,296 non-positive (1.47%) = 28.48%

    This affects only the CDI_ratio robustness variant. ratedFloodZone and
    postFIRMConstructionIndicator are never NULL (0 of 7,699,152 rows),
    so the ELSE branches of sfha_share and prefirm_share impute nothing;
    postFIRMConstructionIndicator is boolean (3,911,773 False / 3,787,379
    True).

    The headline deductible is the building deductible per policy
    (10_SQ2_indicators' DII_building); the combined deductible, building
    plus contents when contents coverage > 0, is the robustness outcome.
    Codes map through nfip_universes.DEDUCTIBLE_USD. A NULL or unmapped
    building code drops the policy from both deductible means; a NULL or
    unmapped contents code adds $0 to the combined one, as in
    10_SQ2_indicators.
    """
    # The combined deductible replicates 10_SQ2_indicators' Dk:
    #   Dk_i = building$_i + (contents$_i COALESCE'd to 0, only when
    #          totalContentsInsuranceCoverage > 0)
    # Dk_i is NULL exactly when the building code is NULL or unmapped, so
    # AVG(Dk) equals 10_SQ2_indicators' ded_k_sum / n_ded_b, the mean over
    # policies with a known building code. An unmapped contents code adds $0,
    # never a fabricated amount (no such row in the current data). Contents 'H'
    # does not occur; building 'H' is removed upstream (03, Filter 8).
    def _deductible_case(code_col: str) -> str:
        return "CASE " + " ".join(
            f"WHEN {code_col} = '{code}' THEN {amt}" for code,
            amt in nfip_universes.DEDUCTIBLE_USD.items()
        ) + " ELSE NULL END"

    # read_parquet() takes the file name as a string literal, not a bind
    # parameter, so an apostrophe in the path would end the literal early.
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
    # Carry the predicate used, so a caller that names the counting unit in an
    # error message reads it back instead of asking 07 a second time, a call
    # tests/test_in_force_single_definition.py forbids.
    df.attrs["in_force_predicate"] = where_sql
    df["fips11"] = df["fips11"].astype(str).str.split(".").str[0].str.zfill(11)
    print(f"  Year {year}: {len(df):,} tracts with >=1 in-force policy "
          f"({'controls included' if include_controls else 'coverage/deductible only'})")
    return df


def aggregate_outcome_year_ct_harmonised(
    con: duckdb.DuckDBPyConnection, nfip_path: str, year: int, include_controls: bool,
    crosswalk_path: str, ct_relationship_path: str, include_crs: bool = False,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Aggregate a year's outcomes with Connecticut keys as in fiar_tract.

    Raw NFIP censusTract carries Connecticut's legacy county-based GEOIDs
    (09001-09015), while 07 renames its key to the 2022 planning-region
    GEOIDs (09110-09190) through core_geo.harmonize_ct_tracts. Without the
    rename every Connecticut join with fiar_tract misses, and
    10_SQ2_threshold's _assert_cer_denominator_agrees() raises.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Open DuckDB connection.
    nfip_path : str
        Absolute path to nfip_sfh_analysis.parquet.
    year : int
        Year whose in-force policies are aggregated.
    include_controls : bool
        As in `aggregate_outcome_year`.
    crosswalk_path : str
        Census tract crosswalk, passed to core_geo.harmonize_ct_tracts.
    ct_relationship_path : str
        Census Connecticut relationship file, passed on likewise.
    include_crs : bool, default False
        As in `aggregate_outcome_year`.

    Returns
    -------
    out : pandas.DataFrame
        The aggregate with harmonised fips11 in its original dtype.
    report : dict
        The core_geo harmonisation report, returned rather than printed so
        the caller decides what its console shows
        (core_geo.format_ct_report() renders it).

    Raises
    ------
    AssertionError
        If the rename produces a duplicate tract key, which would mean two
        aggregates claiming one tract.

    Notes
    -----
    The function only renames the key column. core_geo's mapping is a
    bijection on the 879 non-water Connecticut tracts, so no row is
    created, dropped or merged, every count and mean is carried through,
    and non-Connecticut rows pass unchanged. It is not the 2010-2020 vintage
    crosswalk: nothing is area-weighted or allocated.

    It is a separate entry point because harmonising inside
    `aggregate_outcome_year` would move every caller's output; each caller
    opts in at the call site, and the base aggregate keeps the raw NFIP
    key. Callers are 10_SQ2_threshold.assemble_outcomes (both outcome
    years, cross-checking 07b's unit-panel counts),
    11_SQ3_equity.policy_counts_2024 and 11b_SQ3_coverage_gaps. Opting in
    fixes a GEOID convention, not a sample criterion
    (docs/decisions_sq4.md, D-SQ4-CT).
    """
    df = aggregate_outcome_year(con, nfip_path, year, include_controls, include_crs)
    predicate = df.attrs.get("in_force_predicate", "")

    harmonised, report = core_geo.harmonize_ct_tracts(
        df["fips11"], crosswalk_path, ct_relationship_path)
    out = df.copy()
    # Keep the original dtype: pandas 3.0 would otherwise return `str` where
    # the aggregate had `object`, a silent dtype change on a join key.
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

    # attrs do not survive .copy() in every pandas version; restore them.
    out.attrs["in_force_predicate"] = predicate
    out.attrs["ct_harmonisation"] = report
    return out, report


# =============================================================
# 3  THE INDICATOR VOCABULARY
# =============================================================

# The numeric columns that flow through crosswalk allocation and roll-up. All
# are counts or sums, so area-weight allocation and summing across many-to-one
# merges are valid; means are recomputed from them.
SUM_COLS: list[str] = [
    "n_policies", "n_contents", "n_ded_b", "n_ded_c",
    "cov_sum", "ded_b_sum", "ded_c_sum", "ded_k_sum",
]

# Fixed: positive = deductible increase, so that a positive value is adverse
# for all six indicators (INDICATOR_META). It is a constant, not a stage
# option, because flipping it would invert three published indicators.
# 10_SQ2_indicators validates it against {+1, -1} and records it in its
# manifest.
DII_SIGN: float = +1

# The panel's tract-unit key column. The name carries the 2020 tract vintage
# the panel is harmonised to (step B of 10_SQ2_indicators); its values are
# 07b unit ids. 10_SQ2_indicators and this module read it from here; 11 reads
# the column from 10's panel file.
PANEL_TRACT_KEY: str = "fips11_2020"

# The six coverage-erosion indicators, the single source of their order, as
# (name, one-line meaning) from the glossary (src/lib/labels.py), so a console
# table and a figure name an indicator alike. For all six a positive value is
# adverse, i.e. coverage erosion.
INDICATOR_META: dict[str, tuple[str, str]] = {
    code: (GL.label(code), GL.definition(code))
    for code in ("CER", "CDI", "DII_building", "DII_contents", "DII_combined", "CTU")
}
# Canonical indicator order, derived from INDICATOR_META so the two never drift.
INDICATORS: list[str] = list(INDICATOR_META)


# =============================================================
# 4  INDICATOR FORMULAS, the single computation site
# =============================================================
# Several stages need the same formulas; a private symbol in one stage that
# others use would mean loading that stage by path, and a second
# implementation could give a subgroup indicator that differs from the
# national one for reasons of code, not of the data.
#
# Every consumer (the geo roll-up ratio_of_sums_indicators and both
# county-cluster bootstraps 10_SQ2_indicators.county_bootstrap and
# cluster_bootstrap_ci) routes through indicators_from_component_sums. To add
# or retire an indicator, edit that function and INDICATORS.
#
# The code is shape-agnostic: numpy arrays (one value per geo unit) and
# scalar sums (one bootstrap resample) get the same formulas and NaN rules.

def safe_ratio(numerator: Any, denominator: Any) -> Any:
    """Divide, with NaN wherever the denominator is not positive.

    Parameters
    ----------
    numerator : array_like or float
        Numerator.
    denominator : array_like or float
        Denominator, broadcast against `numerator`.

    Returns
    -------
    numpy.ndarray or numpy.float64
        The ratio, NaN where the denominator is <= 0: an array for
        array-like input, a numpy scalar for scalar input, so the roll-up
        and the scalar bootstrap loops share one definition.
    """
    num = np.asarray(numerator, dtype=float)
    den = np.asarray(denominator, dtype=float)
    result = np.divide(num, den,
                       out=np.full(np.broadcast_shapes(num.shape, den.shape), np.nan),
                       where=den > 0)
    return result if result.ndim else result[()]


def _signed_rel_change(base: Any, later: Any, sign: float = 1.0) -> Any:
    """Return the signed relative change, NaN where the base is not positive.

    Notes
    -----
    The function is private because `indicators_from_component_sums` is
    where the sign convention is decided.
    """
    base_arr = np.asarray(base, dtype=float)
    later_arr = np.asarray(later, dtype=float)
    return safe_ratio(sign * (later_arr - base_arr), base_arr)


def indicators_from_component_sums(cer_p0: Any, cer_p1: Any, sums: Any,
                                   dii_sign: float = DII_SIGN) -> dict[str, Any]:
    """Compute the six indicators from summed components.

    This is the one place the indicator formulas live.

    Parameters
    ----------
    cer_p0 : array_like or float
        Policy count of the CER sample in the base year.
    cer_p1 : array_like or float
        Policy count of the CER sample in the later year.
    sums : dict or pandas.DataFrame
        Component sums of the CDI/DII/CTU sample keyed "{col}_y0" and
        "{col}_y1" for col in SUM_COLS. When one sample feeds every
        indicator (the geo roll-up, the subset bootstrap), pass the same
        policy counts here and as `cer_p0`, `cer_p1`.
    dii_sign : float, default DII_SIGN
        Sign of the DII indicators; a parameter only so the formulas can be
        unit-tested apart from the module constant.

    Returns
    -------
    dict
        CER, CDI, DII_building, DII_contents, DII_combined and CTU, each a
        scalar or array as the inputs are; positive = adverse.

    Notes
    -----
    Means: coverage = cov_sum / n_policies; building deductible =
    ded_b_sum / n_ded_b; contents deductible = ded_c_sum / n_ded_c
    (holders only); combined deductible = ded_k_sum / n_ded_b, not
    / n_policies, because ded_k_sum is NULL exactly when the building code
    is (~0.14% of policies), as in the "combined" variant of
    deductible_distribution; contents take-up = n_contents / n_policies.
    Every division goes through `safe_ratio`.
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
    """Compute ratio-of-sums indicators for every geo unit.

    One sample feeds all six indicators here, so the CER policy counts
    equal the intensive-margin ones.

    Parameters
    ----------
    g : pandas.DataFrame
        One row per geo unit with geo_key, optionally n_tracts, and the
        summed columns SUM_COLS x {_y0, _y1}.

    Returns
    -------
    pandas.DataFrame
        Columns geo_key, n_tracts (NaN when absent), P_y0, P_y1, the six
        indicators and share_contents_y0/_y1, which the distribution and
        figure steps read.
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
    """Map the panel to the reporting key of a geo level.

    Raises
    ------
    ValueError
        If `geo_level` is not a known level.

    Notes
    -----
    The only caller is `rollup_geo`; a stage that needs a different
    grouping asks it for a level instead of building a key itself.
    """
    if geo_level == "tract":
        return panel[PANEL_TRACT_KEY]
    if geo_level == "county":
        return panel["county_fips"]
    if geo_level == "state":
        return panel["state_fips"]
    if geo_level == "national":
        return pd.Series(["ALL"] * len(panel), index=panel.index)
    raise ValueError(f"GEO_LEVEL must be tract/county/state/national, got {geo_level!r}")


def rollup_geo(panel: pd.DataFrame, mask: pd.Series, geo_level: str) -> pd.DataFrame:
    """Sum the components to a geo level and compute the indicators.

    Parameters
    ----------
    panel : pandas.DataFrame
        Tract (or unit) panel of component sums.
    mask : pandas.Series
        Boolean mask of the rows to use.
    geo_level : str
        Level of the key, as accepted by `_geo_key`.

    Returns
    -------
    pandas.DataFrame
        One row per key, as returned by `ratio_of_sums_indicators`.
    """
    sub = panel[mask].copy()
    sub["geo_key"] = _geo_key(sub, geo_level)
    cols = [f"{c}_{y}" for c in SUM_COLS for y in ("y0", "y1")]
    g = sub.groupby("geo_key", as_index=False)[cols].sum()
    # n_tracts by a keyed merge, not by position, so the count cannot misalign
    # with the summed rows.
    sizes = sub.groupby("geo_key", as_index=False).size().rename(columns={"size": "n_tracts"})
    g = g.merge(sizes, on="geo_key", how="left")
    return ratio_of_sums_indicators(g)


def rollup_cache(panel: pd.DataFrame):
    """Return a memoised `rollup_geo` over a panel.

    `rollup_geo` computes all six indicators and uses no randomness, so the
    cache saves compute and gives byte-identical results. 10_SQ2_indicators'
    income-group tests use it; bootstrap CIs do not, because they consume
    the RNG in order.

    Parameters
    ----------
    panel : pandas.DataFrame
        Panel passed to every `rollup_geo` call.

    Returns
    -------
    callable
        Function get(tag, mask, level) returning the roll-up frame. `tag`
        is a stable string that must identify `mask` uniquely; the memo
        lives as long as the returned function.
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
    """Group row indices by cluster key for cluster resampling.

    One argsort and searchsorted, O(n log n), is far cheaper than a per-key
    np.where with thousands of groups; the county bootstrap runs once per
    grid cell.

    Parameters
    ----------
    keys : numpy.ndarray
        Cluster key of every row.

    Returns
    -------
    uniq : numpy.ndarray
        Unique keys in np.unique's sorted order.
    rows : dict
        Maps each key to its ascending row indices, exactly those np.where
        would give, so resampled draws and sums are byte-identical.
    """
    uniq = np.unique(keys)
    order = np.argsort(keys, kind="stable")
    sorted_keys = keys[order]
    lo = np.searchsorted(sorted_keys, uniq, side="left")
    hi = np.searchsorted(sorted_keys, uniq, side="right")
    return uniq, {uniq[i]: order[lo[i]:hi[i]] for i in range(len(uniq))}


def cluster_bootstrap_ci(sub: pd.DataFrame, cluster_col: str, indicator: str,
                         n_boot: int, rng: np.random.Generator) -> tuple[float, float]:
    """Return a cluster-bootstrap 95% percentile CI for one indicator.

    Each replicate resamples the clusters with replacement and recomputes
    the indicator from the summed components.

    Parameters
    ----------
    sub : pandas.DataFrame
        Already-masked panel rows with the SUM_COLS x {_y0, _y1} columns.
    cluster_col : str
        Column holding the cluster key.
    indicator : str
        Indicator name; an unknown name gives NaN replicates.
    n_boot : int
        Number of replicates.
    rng : numpy.random.Generator
        Random generator, consumed in order.

    Returns
    -------
    lo : float
        2.5th percentile; NaN when the subset or every replicate is empty.
    hi : float
        97.5th percentile; NaN in the same cases.

    Notes
    -----
    10_SQ2_indicators.county_bootstrap does not use this function: it feeds
    all six indicators from one resample with a split CER / CDI-DII sample.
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


def county_cluster_bootstrap_ci(panel: pd.DataFrame, mask: pd.Series, indicator: str,
                                n_boot: int, rng: np.random.Generator) -> tuple[float, float]:
    """Return a county-cluster bootstrap CI for one indicator on a row subset.

    Parameters
    ----------
    panel : pandas.DataFrame
        Tract panel of component sums.
    mask : pandas.Series
        Boolean mask of any row subset, such as one income group.
    indicator : str
        Indicator name (CER, CDI, ...).
    n_boot : int
        Number of replicates.
    rng : numpy.random.Generator
        Random generator.

    Returns
    -------
    tuple of float
        Lower and upper 95% percentile bounds from `cluster_bootstrap_ci`,
        resampling counties (county_fips) among the rows of the subset.
    """
    return cluster_bootstrap_ci(panel[mask], "county_fips", indicator, n_boot, rng)


# =============================================================
# 7  RANK STATISTICS
# =============================================================

def average_ranks(a: np.ndarray) -> np.ndarray:
    """Return ranks 1..n with tied values sharing their mean rank.

    This is scipy's rankdata method="average". Ordinal ranks would give
    ties distinct ranks and bias the Mann-Whitney U, and ties are certain
    in the group comparisons because CER == 1.0 for every full-exit unit.

    Parameters
    ----------
    a : numpy.ndarray
        Finite values; the caller strips NaN.

    Returns
    -------
    numpy.ndarray
        Float ranks aligned with `a`.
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
    """Run a two-sided Mann-Whitney U test with a tie-corrected normal p.

    Mid-ranks from `average_ranks` make both U and its variance
    tie-consistent; with no continuity correction the result matches
    scipy's method="asymptotic", use_continuity=False.

    Parameters
    ----------
    x : numpy.ndarray
        Values of the first group.
    y : numpy.ndarray
        Values of the second group.

    Returns
    -------
    u : float
        U statistic of `x`; NaN when either group has no finite value.
    p : float
        Two-sided p-value; NaN in the same case.

    Notes
    -----
    Non-finite values are stripped from each group before ranking,
    because an indicator is NaN wherever its denominator was zero. This is
    the project's only Mann-Whitney implementation (10_SQ2_indicators,
    income terciles).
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
    """Adjust a small family of p-values by the Holm-Bonferroni step-down.

    Parameters
    ----------
    pvals : dict of {str : float}
        Raw p-value of each test.

    Returns
    -------
    dict
        The same keys with Holm-adjusted values, monotone non-decreasing
        in sorted order and capped at 1.0. A non-finite input is left out
        of the family and returned as NaN.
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
# 8  CONSOLE: the group-comparison table
# =============================================================
# ASCII only, because Windows consoles default to cp1252.

def print_comparison(df: pd.DataFrame, key_col: str, groups: list[str],
                     agg_col: str, test_row: str, p_col: str,
                     test_title: str, indent: str = "    ") -> None:
    """Print a compact per-indicator group comparison.

    One row per indicator, one column per group with its pooled aggregate,
    then the test p-value and a '*' when p < 0.05. The full per-group
    detail goes to the CSV.

    Parameters
    ----------
    df : pandas.DataFrame
        Results frame from 10_SQ2_indicators.income_group_tests.
    key_col : str
        Column naming the group, e.g. "group".
    groups : list of str
        Group labels to show as columns, e.g. ["low", "medium", "high"].
    agg_col : str
        Pooled-aggregate column, e.g. "pooled_aggregate".
    test_row : str
        `key_col` value of the test row, e.g. "low_vs_high_MWU".
    p_col : str
        Column of the p-value to show (Holm-adjusted where available).
    test_title : str
        Test name for the p-value column header.
    indent : str, default "    "
        Prefix of every printed line.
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


# =============================================================
# 9  H2: THE YEAR-CHANGE TEST
# =============================================================
# The rule is docs/preregistration_sq2.md, Entry 5, fixed before any test of
# this null was computed, with the raw p of docs/decisions_sq2.md, D-A.
# 10_SQ2_indicators runs the test; 11, 12 and sq2_h2a_breadth read the
# definitions below, so the verdict words and the statistic exist once.
#: The H2 table, written by 10_SQ2_indicators to output/tables/sq2/primary/.
H2_FILENAME: str = "h2_year_change.csv"

# The three confirmatory outcomes, each decided on its own raw two-sided p,
# and the descriptive companion, which takes no verdict.
H2_FAMILY: list[str] = ["CER", "CDI", "DII"]
H2_DESCRIPTIVE: list[str] = ["CTU"]
# DII is the building deductible; the combined (building plus contents)
# deductible runs beside it as a robustness row with a verdict by the same
# rule that confirms nothing.
H2_ROBUSTNESS: list[str] = ["DII_combined"]
# CER without a baseline floor (decision 2026-11-03): a sensitivity row with a
# verdict by the same rule, which confirms nothing.
H2_CER_NO_FLOOR: str = "CER_no_baseline_floor"

# mean_change_x100 and its interval are 100 x the mean change. The net policy
# loss, coverage and deductible change rates are relative changes, so 100 x is
# percent; the contents take-up change is a difference of two shares, so
# 100 x is percentage points. The column unit says which.
H2_UNIT_PP_OUTCOMES: frozenset[str] = frozenset({"CTU"})

H2_VERDICT_SUPPORTED: str = "supported"
H2_VERDICT_CONTRADICTED: str = "contradicted"
H2_VERDICT_NOT_SUPPORTED: str = "not supported"
H2_VERDICT_DESCRIPTIVE: str = "descriptive -- no verdict"

# Entry 5's text, carried into every verdict row and the CSV. Edit the
# preregistration first: a test compares the two.
H2_CAVEAT: str = (
    "At this sample size (~22,900–24,600 tracts per outcome, ~1,900–2,000 county "
    "clusters), statistical significance is a weak filter: p-values shrink "
    "mechanically as samples grow (Lin, Lucas & Shmueli 2013), so the effect-size "
    "column, not the verdict, is the substantive quantity.")


def assign_h2_verdict(p_two_raw: float, mean_change: float, alpha: float) -> str:
    """Return Entry 5's H2 verdict (raw p, D-A) for one outcome.

    Parameters
    ----------
    p_two_raw : float
        Raw two-sided p; no multiplicity correction, since CER, CDI and
        DII are separate questions about separate margins.
    mean_change : float
        Point estimate, oriented so that positive is adverse.
    alpha : float
        Significance level.

    Returns
    -------
    str
        "supported" if p_two_raw < alpha and the estimate is adverse
        (> 0), "contradicted" if p_two_raw < alpha and it is favourable
        (< 0), otherwise "not supported".

    Notes
    -----
    A significant favourable result is "contradicted", because the data
    speak against the hypothesis rather than failing to speak. A zero or
    non-finite estimate falls to "not supported". The function is pure and
    mirrors the shape of 10_SQ2_threshold.assign_h3_verdict.
    """
    if not np.isfinite(p_two_raw) or not np.isfinite(mean_change):
        return H2_VERDICT_NOT_SUPPORTED
    if p_two_raw >= alpha:
        return H2_VERDICT_NOT_SUPPORTED
    if mean_change > 0:
        return H2_VERDICT_SUPPORTED
    if mean_change < 0:
        return H2_VERDICT_CONTRADICTED
    return H2_VERDICT_NOT_SUPPORTED


def h2_weighted_mean(v: np.ndarray, w: np.ndarray) -> float:
    """Return the policy-weighted mean of the H2 test.

    Parameters
    ----------
    v : numpy.ndarray
        Outcome per tract unit.
    w : numpy.ndarray
        Weight per tract unit (baseline in-force policies).

    Returns
    -------
    float
        The mean sum(v * w) / sum(w), or NaN when the weights sum to zero.
    """
    sw = float(w.sum())
    return float(np.sum(v * w) / sw) if sw > 0 else float("nan")


def h2_cluster_bootstrap(
    v: np.ndarray, w: np.ndarray, cluster_ids: np.ndarray, n_boot: int, seed: int,
) -> np.ndarray:
    """Bootstrap the policy-weighted mean by resampling whole counties.

    Parameters
    ----------
    v : numpy.ndarray
        Outcome per tract unit.
    w : numpy.ndarray
        Weight per tract unit.
    cluster_ids : numpy.ndarray
        County of each tract unit.
    n_boot : int
        Number of draws.
    seed : int
        Seed of the generator.

    Returns
    -------
    numpy.ndarray
        The weighted mean of each draw, length `n_boot`.

    Notes
    -----
    One seeded generator, a row index per county built once, and in each
    draw rng.choice over the county labels with replacement, as many as
    there are counties.
    """
    rng = np.random.default_rng(seed)
    clusters = np.unique(cluster_ids)
    idx_by_cluster = {c: np.flatnonzero(cluster_ids == c) for c in clusters}
    out = np.empty(n_boot)
    for b in range(n_boot):
        drawn = rng.choice(clusters, size=len(clusters), replace=True)
        rows = np.concatenate([idx_by_cluster[c] for c in drawn])
        out[b] = h2_weighted_mean(v[rows], w[rows])
    return out
