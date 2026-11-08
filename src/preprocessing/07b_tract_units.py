"""Merge retired 2010 tract codes with their 2020 successors into units.

Between two snapshots FEMA re-geocodes many policies from retired 2010
tract codes to 2020 codes, which per code reads as an exit at the old
code and a gain at its successors. The stage merges every retired code
that carries policies with its 2020 successors into one unit (treatment
A) and writes the unit map and the per-unit pooled sums from which every
change outcome (CER, CDI, DII, CTU) is computed. Level outcomes (09's
FIAR levels, 11's H4/H6, 11b, 13's level figures) do not read these
files.

Notes
-----
Run::

    python src/preprocessing/07b_tract_units.py [--allow-dirty] [--force]

Run after 07 and 08. The stage refuses a stale input unless --force, and
the manifest records the override. It also runs in a pass (FIA_PAIR
set), with the NFIP file from the pass tree and the shared inputs from
the primary tree (section 5). 10_SQ2_indicators and 10_SQ2_threshold
load the module through core_io.load_sibling to read the unit files. On
a dirty working tree it warns, and the manifest records the commit and
the changed files.

Inputs:

data/processed/acs_analysis_<year>.parquet
    From 06.
data/processed/matched_tract_B19013_<year>.parquet
    From 07.
data/processed/nfip_sfh_analysis.parquet
    From 03.
data/processed/nri_flood_index_tract.parquet
    From 08.
data/raw/acs22_cousub22_tract22_st09.txt
    Raw download.
data/raw/tab20_tract20_tract10_natl.txt
    Raw download.

In a pass: the run's own NFIP file; acs_analysis and the baseline tract
file from the primary tree, with fiar_tract_B19013_<y0> (09) in place of
matched_tract.

Outputs:

data/processed/tract_units_<year>_<year>.parquet
    Read by 10_SQ2_indicators, sq2_hls, 10_SQ2_threshold, 10b, 10d, 10e,
    13.
data/processed/unit_panel_<year>_<year>.parquet
    Read by 10_SQ2_indicators, sq2_hls, 10_SQ2_threshold, 10b, 10d, 10e,
    11, 11c, sq2_h2a_breadth.
output/tables/provenance/tract_units_manifest.json

tract_units has one row per NFIP code form; unit_panel has one row per
unit with at least one policy at either snapshot.

Log output/logs/tract_units.log.
"""
from __future__ import annotations

import sys  # noqa: E402
from pathlib import Path  # noqa: E402

# The repository root holds config.py; src/lib holds the shared modules and
# the other src/ folders hold the stages that load each other.
REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO_ROOT)] + [str(REPO_ROOT / "src" / folder) for folder in
                                   ("lib", "preprocessing", "analysis", "figures",
                                    "validation")]

import argparse
import os
import sys
import time

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import core_geo  # noqa: E402
import core_io  # noqa: E402
import core_stats  # noqa: E402
from config import (  # noqa: E402
    MIN_POLICIES_PER_TRACT,
    PROCESSED_DATA_DIR,
    RAW_DATA_DIR,
)

# =============================================================
# 1  CONFIGURATION
# =============================================================
SCRIPT = "07b_tract_units.py"
ANALYSIS_NAME = "C20 treatment A: merged tract units for the change outcomes"
BASE_DIR: str = os.fspath(REPO_ROOT)
RUN_ROOT: str = core_io.run_root()

# 07 supplies the in-force predicate and snapshot date, the income
# interpolation, the crosswalk file name, the state abbreviations and the
# counting-unit label. Importing it has no side effects.
_MATCH = core_io.load_sibling("07_acs_nfip_match.py", "_acsnfip_match_for_units")

NFIP_ANALYSIS_FILENAME = core_io.NFIP_ANALYSIS_FILENAME
ACS_ANALYSIS_TMPL = core_io.ACS_ANALYSIS_FILENAME_TMPL
NRI_TRACT_FILENAME = core_io.NRI_TRACT_FILENAME
MATCHED_TRACT_TMPL = core_io.MATCHED_TRACT_FILENAME_TMPL.format(basis="B19013",
                                                                year="{year}")
FIAR_TRACT_TMPL = core_io.FIAR_TRACT_FILENAME_TMPL.format(basis="B19013",
                                                          year="{year}")  # pass check
CROSSWALK_FILENAME = _MATCH.CROSSWALK_FILENAME
CT_RELATIONSHIP_FILENAME = core_geo.CT_RELATIONSHIP_FILENAME

TRACT_UNITS_TMPL = "tract_units_{pair}.parquet"
UNIT_PANEL_TMPL = "unit_panel_{pair}.parquet"
#: The dtypes the two unit files are written with, stated rather than
#: inferred from DuckDB, which returns BIGINT, HUGEINT, DECIMAL or DOUBLE for
#: a SUM depending on the SQL literals. Strings stay strings, these columns
#: are int64 and bool, and every other number is float64.
UNIT_INT_COLUMNS: tuple[str, ...] = ("n_codes_2010", "n_tracts_2020", "n_states",
                                     "n_member_acs_missing")
UNIT_BOOL_COLUMNS: tuple[str, ...] = ("is_merged", "cross_state", "in_fiar_panel")
OUT_MANIFEST = os.path.join("output", "tables", "provenance", "tract_units_manifest.json")
LOG_PATH = os.path.join("output", "logs", "tract_units.log")

B19001_COLS: list[str] = list(core_stats.B19001_COLS)
ACS_COUNT_COLS: tuple[str, ...] = ("below_poverty", "poverty_total",
                                   "owner_occupied", "tenure_total")
SIZE_CLASSES = (("1", 1, 1), ("2", 2, 2), ("3-5", 3, 5), ("6-10", 6, 10),
                ("11-50", 11, 50), (">50", 51, 10 ** 9))
INCOME_TRACT = "tract_B19013"
INCOME_UNIT = "unit_B19001_interpolated"
INCOME_NONE = "none"


# =============================================================
# 2  FILE NAMES AND THE UNIT READER
# =============================================================
def pair_label(years) -> str:
    """Return the pair label the unit files are named with.

    Parameters
    ----------
    years : iterable of int
        Years; the two smallest are used.

    Returns
    -------
    str
        The two smallest years, sorted and joined with an underscore, e.g.
        "2023_2024".
    """
    y0, y1 = sorted(years)[:2]
    return f"{y0}_{y1}"


def tract_units_path(run_root: str, years) -> str:
    """Return the path of the pair's tract-units file.

    Parameters
    ----------
    run_root : str
        The run's data root (the pass tree in a pass).
    years : iterable of int
        The pair, as for `pair_label`.

    Returns
    -------
    str
        <run_root>/data/processed/tract_units_<pair>.parquet; nothing is
        read or checked.
    """
    return os.path.join(run_root, PROCESSED_DATA_DIR,
                        TRACT_UNITS_TMPL.format(pair=pair_label(years)))


def unit_panel_path(run_root: str, years) -> str:
    """Return the path of the pair's unit-panel file.

    Parameters
    ----------
    run_root : str
        The run's data root (the pass tree in a pass).
    years : iterable of int
        The pair, as for `pair_label`.

    Returns
    -------
    str
        <run_root>/data/processed/unit_panel_<pair>.parquet; nothing is
        read or checked.
    """
    return os.path.join(run_root, PROCESSED_DATA_DIR,
                        UNIT_PANEL_TMPL.format(pair=pair_label(years)))


def read_unit_files(proc_dir: str, years) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Read the pair's two unit files.

    10_SQ2_indicators and 10_SQ2_threshold use this reader; 11 and 13
    read the files directly.

    Parameters
    ----------
    proc_dir : str
        The run's data/processed directory.
    years : iterable of int
        The pair, as for `pair_label`.

    Returns
    -------
    tract_units : pandas.DataFrame
        Unit map, with unit_id and code as strings.
    unit_panel : pandas.DataFrame
        Per-unit panel, with unit_id as string.

    Raises
    ------
    FileNotFoundError
        If either file is absent; the message names this stage.
    """
    pair = pair_label(years)
    paths = [os.path.join(proc_dir, t.format(pair=pair))
             for t in (TRACT_UNITS_TMPL, UNIT_PANEL_TMPL)]
    for p in paths:
        if not os.path.exists(p):
            raise FileNotFoundError(f"{p} not found - run src/{SCRIPT} first (C20).")
    tu, up = (pd.read_parquet(p) for p in paths)
    for f in (tu, up):
        f["unit_id"] = f["unit_id"].astype(str)
    tu["code"] = tu["code"].astype(str)
    return tu, up


# =============================================================
# 3  PURE UNIT RULES
# =============================================================
# A rescue code is a GEOID_TRACT_10 that is not a GEOID_TRACT_20 after the
# Connecticut rename.
#
# The rule:
#   graph      bipartite, 2010 codes on one side and 2020 codes on the other;
#              an edge is a row of data/raw/tab20_tract20_tract10_natl.txt
#              (GEOID_TRACT_20 Connecticut-renamed) whose 2010 code is a rescue
#              code with at least one in-force policy at either snapshot
#   unit       a connected component of that graph; every 2020 tract in no
#              component is its own unit. No size cap.
#   unit_id    the smallest 2010 code of the component, otherwise the tract code
#   location   state_fips / county5 / propertyState of the 2020 member tract with
#              the most policies at the first snapshot (ties: smallest code);
#              n_states and cross_state record a component spanning states (the
#              relationship file carries cross-state boundary-correction rows)
# Codes in neither vintage belong to no unit and are dropped, as
# 10_SQ2_indicators drops them.

def normalise_codes(values) -> pd.Series:
    """Normalise NFIP tract codes as 10 does.

    Parameters
    ----------
    values : array-like
        Raw censusTract values.

    Returns
    -------
    pandas.Series
        Codes as text, decimal suffix dropped, zero-padded to 11 digits.
    """
    return pd.Series(values).astype(str).str.split(".").str[0].str.zfill(11)


def build_units(rel: pd.DataFrame, codes_with_policies: set[str]) -> pd.DataFrame:
    """Build the units by union-find over the relationship-file edges.

    Only rescue codes that carry policies add edges.

    Parameters
    ----------
    rel : pandas.DataFrame
        GEOID_TRACT_10 and GEOID_TRACT_20 (the latter Connecticut-renamed).
    codes_with_policies : set of str
        Connecticut-renamed codes with at least one in-force policy at
        either snapshot.

    Returns
    -------
    pandas.DataFrame
        One row per member code: code, code_side ("2010", "2020" or
        "both"), unit_id, n_codes_2010, n_tracts_2020 and is_merged.
    """
    codes20 = set(rel["GEOID_TRACT_20"].dropna())
    codes10 = set(rel["GEOID_TRACT_10"].dropna())
    carrying = (codes10 - codes20) & set(codes_with_policies)
    edges = rel[rel["GEOID_TRACT_10"].isin(carrying)]

    parent: dict[tuple[str, str], tuple[str, str]] = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for a, b in zip(edges["GEOID_TRACT_10"], edges["GEOID_TRACT_20"], strict=True):
        ra, rb = find(("10", a)), find(("20", b))
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)
    groups: dict[tuple[str, str], list[tuple[str, str]]] = {}
    for node in list(parent):
        groups.setdefault(find(node), []).append(node)

    rows = []
    in_component: set[str] = set()
    for nodes in groups.values():
        c10 = sorted(c for side, c in nodes if side == "10")
        c20 = sorted(c for side, c in nodes if side == "20")
        uid = c10[0]
        for c in c10:
            rows.append((c, "2010", uid, len(c10), len(c20), True))
        for c in c20:
            rows.append((c, "2020", uid, len(c10), len(c20), True))
        in_component.update(c20)
    for c in sorted(codes20 - in_component):
        rows.append((c, "2020", c, 0, 1, False))
    out = pd.DataFrame(rows, columns=["code", "code_side", "unit_id", "n_codes_2010",
                                      "n_tracts_2020", "is_merged"])
    both = out["code_side"].eq("2020") & out["code"].isin(codes10)
    out.loc[both, "code_side"] = "both"
    return out


def locate_units(units: pd.DataFrame, n0: pd.Series) -> pd.DataFrame:
    """Locate each unit at its 2020 member with the most policies.

    Parameters
    ----------
    units : pandas.DataFrame
        Unit map from `build_units`.
    n0 : pandas.Series
        Policies per code at the first snapshot.

    Returns
    -------
    pandas.DataFrame
        Indexed by unit_id: state_fips and county of the lead member (ties
        go to the smallest code), n_states over all member codes and
        cross_state.
    """
    m = units[units["code_side"] != "2010"].copy()
    m["_n0"] = m["code"].map(n0).fillna(0.0)
    m = m.sort_values(["unit_id", "_n0", "code"], ascending=[True, False, True])
    lead = m.drop_duplicates("unit_id").set_index("unit_id")["code"]
    states = units.assign(_st=units["code"].str[:2]).groupby("unit_id")["_st"].nunique()
    loc = pd.DataFrame({"state_fips": lead.str[:2], "county": lead.str[:5]})
    loc["n_states"] = states.reindex(loc.index).astype(int)
    loc["cross_state"] = loc["n_states"] > 1
    return loc


def unit_income(members: pd.DataFrame, acs: pd.DataFrame) -> pd.DataFrame:
    """Compute each unit's household income.

    Parameters
    ----------
    members : pandas.DataFrame
        The 2020 member codes with unit_id, code and is_merged.
    acs : pandas.DataFrame
        The acs_analysis of the income year, with fips11, median_hh_income,
        the B19001 columns and hh_total.

    Returns
    -------
    pandas.DataFrame
        One row per unit: B19001 sums, hh_total, median_hh_income,
        income_method and n_member_acs_missing.
    """
    a = acs.set_index(acs["fips11"].astype(str))
    rows = []
    for uid, g in members.groupby("unit_id", sort=True):
        present = [c for c in g["code"] if c in a.index]
        missing = int(len(g) - len(present))
        sub = a.loc[present]
        sums = {c: float(sub[c].sum()) if c in sub else np.nan for c in B19001_COLS}
        hh = float(sub["hh_total"].sum()) if len(sub) else np.nan
        merged = bool(g["is_merged"].iloc[0])
        if not merged:
            med = float(sub["median_hh_income"].iloc[0]) if len(sub) else np.nan
            method = INCOME_TRACT if np.isfinite(med) else INCOME_NONE
        elif len(sub) and bool((sub["hh_total"] > 0).any()):
            med = _MATCH.interpolate_median_from_b19001(sums)
            method = INCOME_UNIT if np.isfinite(med) and med > 0 else INCOME_NONE
        else:
            med, method = np.nan, INCOME_NONE
        if method == INCOME_NONE:
            med = np.nan
        rows.append({"unit_id": uid, **sums, "hh_total": hh, "median_hh_income": med,
                     "income_method": method, "n_member_acs_missing": missing})
    return pd.DataFrame(rows)


def sum_covariates(members: pd.DataFrame, frame: pd.DataFrame, cols,
                   suffix: str) -> pd.DataFrame:
    """Sum covariate counts over each unit's member codes.

    Parameters
    ----------
    members : pandas.DataFrame
        Each unit_id with its member codes (code).
    frame : pandas.DataFrame
        Covariates keyed by fips11.
    cols : sequence of str
        Columns of `frame` to sum.
    suffix : str
        Appended to every column name.

    Returns
    -------
    pandas.DataFrame
        One row per unit_id; NaN where no member code has a row.
    """
    f = frame[["fips11", *cols]].copy()
    f["fips11"] = f["fips11"].astype(str)
    j = members[["unit_id", "code"]].merge(f, left_on="code", right_on="fips11",
                                           how="left")
    out = j.groupby("unit_id")[list(cols)].sum(min_count=1)
    return out.rename(columns={c: f"{c}{suffix}" for c in cols})


def size_distribution(tu: pd.DataFrame) -> pd.DataFrame:
    """Count merged units by their number of 2020 tracts.

    Parameters
    ----------
    tu : pandas.DataFrame
        Tract-units table, with is_merged and n_tracts_2020 per unit.

    Returns
    -------
    pandas.DataFrame
        One row per class of SIZE_CLASSES: size_class, n_units and the
        n_tracts_2020 they span, each merged unit counted once.
    """
    u = tu[tu["is_merged"]].drop_duplicates("unit_id")
    rows = []
    for lab, lo, hi in SIZE_CLASSES:
        s = u[(u["n_tracts_2020"] >= lo) & (u["n_tracts_2020"] <= hi)]
        rows.append({"size_class": lab, "n_units": int(len(s)),
                     "n_tracts_2020": int(s["n_tracts_2020"].sum())})
    return pd.DataFrame(rows)


# =============================================================
# 4  DATA STEPS
# =============================================================
# Policies are grouped by unit_id in one DuckDB query per snapshot, under
# 07_acs_nfip_match.in_force_predicate through the checked wrapper. Every
# mean a change outcome uses is carried as a sum and its non-null count, so a
# unit mean is the mean over the unit's pooled policies, never an average of
# tract means; the median premium is a SQL MEDIAN over the pooled policies.
# The deductible schedule is nfip_universes.DEDUCTIBLE_USD; the censoring
# constants are read from 10_SQ2_threshold.
#
# Unit income uses the first snapshot's ACS year. An unmerged unit keeps its
# tract's published B19013 median, so its FIAR equals fiar_tract's. A merged
# unit sums the B19001 brackets of its 2020 members with an acs_analysis row
# (at least one with hh_total > 0) and interpolates the median with 07's
# interpolate_median_from_b19001. The bracket sums skip NaN, so a member row
# with a missing B19001 bracket would add zero to that bracket; 07's
# rescue_vintage_tracts instead refuses a successor with a missing bracket. No
# member row of acs_analysis_2023 or acs_analysis_2024 has a missing bracket,
# so the two rules agree on these years; a new ACS year needs the same check.
# The FIAR ratios come from
# sq1_core.compute_fiar_ratios, as in 09's build_fiar_tract.
#
# Covariates are sums of counts over the 2020 members with a row, per ACS
# year (suffix _acs{year}); the rates are recomputed from the sums, and
# FLOOD_EALT (08) is summed the same way. A unit with no member row keeps NaN.
#
# in_fiar_panel requires at least MIN_POLICIES_PER_TRACT policies at either
# snapshot (07's threshold) and a finite FIAR_median. The run checks that the
# unmerged units reproduce the tract membership of 07's
# matched_tract_B19013_{first year}, in a pass the primary tree's
# fiar_tract_B19013_{first year} from 09, and records the differences in the
# manifest.

#: 07's checked in-force wrapper, bound to the name the call sites use.
_in_force_sql = _MATCH.in_force_sql_checked



def _ded_case(code_col: str) -> str:
    """Build the SQL CASE that maps a deductible code to USD."""
    import nfip_universes
    return ("CASE " + " ".join(f"WHEN {code_col} = '{c}' THEN {float(v)}"
                               for c, v in nfip_universes.DEDUCTIBLE_USD.items())
            + " ELSE NULL END")


def code_counts(con, nfip_path: str, years) -> pd.DataFrame:
    """Count in-force policies per tract code and snapshot.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Open DuckDB connection.
    nfip_path : str
        NFIP analysis extract.
    years : iterable of int
        Snapshot years.

    Returns
    -------
    pandas.DataFrame
        One row per (nfip_code, year) with n; nfip_code is normalised as
        10 normalises it.
    """
    p = nfip_path.replace("'", "''")
    frames = []
    for y in years:
        d = con.execute(f"""
            SELECT censusTract AS nfip_code, COUNT(*) AS n
            FROM read_parquet('{p}') WHERE {_in_force_sql(y)}
            GROUP BY censusTract ORDER BY censusTract""").df()
        d["nfip_code"] = normalise_codes(d["nfip_code"]).to_numpy()
        d = d.groupby("nfip_code", as_index=False)["n"].sum()
        d["year"] = y
        frames.append(d)
    return pd.concat(frames, ignore_index=True)


def unit_aggregates(con, nfip_path: str, code_map: pd.DataFrame, year: int,
                    caps: dict[str, float]) -> pd.DataFrame:
    """Aggregate the in-force policies of one snapshot per unit.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Open DuckDB connection.
    nfip_path : str
        NFIP analysis extract.
    code_map : pandas.DataFrame
        Map from nfip_code to unit_id.
    year : int
        Snapshot year.
    caps : dict
        Censoring constants from `censoring_caps`.

    Returns
    -------
    pandas.DataFrame
        One row per unit_id with every sum and non-null count a change
        outcome needs, the premium sum and the median premium.
    """
    con.register("_c20_code_map", code_map[["nfip_code", "unit_id"]])
    p = nfip_path.replace("'", "''")
    db, dc = _ded_case("buildingDeductibleCode"), _ded_case("contentsDeductibleCode")
    has_c = "(totalContentsInsuranceCoverage > 0)"
    q = f"""
    WITH pol AS (
        SELECT m.unit_id,
               totalBuildingInsuranceCoverage AS bldg,
               totalContentsInsuranceCoverage AS cont,
               buildingReplacementCost AS rc,
               ratedFloodZone AS zone, postFIRMConstructionIndicator AS postfirm,
               policyCost AS cost,
               {db} AS ded_b, {dc} AS ded_c, {has_c} AS has_c
        FROM read_parquet('{p}') n
        JOIN _c20_code_map m
          ON m.nfip_code = lpad(split_part(CAST(n.censusTract AS VARCHAR), '.', 1), 11, '0')
        WHERE {_in_force_sql(year)}
    )
    SELECT unit_id,
        COUNT(*)                                                    AS n_policies,
        SUM(CASE WHEN has_c THEN 1 ELSE 0 END)                      AS n_contents,
        SUM(bldg + COALESCE(cont, 0))                               AS cov_sum,
        SUM(bldg)                                                   AS cov_b_sum,
        COUNT(bldg)                                                 AS n_cov,
        SUM(CASE WHEN rc > 0 THEN bldg * 1.0 / rc END)              AS ratio_sum,
        COUNT(CASE WHEN rc > 0 THEN bldg * 1.0 / rc END)            AS n_ratio,
        SUM(ded_b)                                                  AS ded_b_sum,
        COUNT(ded_b)                                                AS n_ded_b,
        SUM(CASE WHEN has_c THEN ded_c END)                         AS ded_c_sum,
        SUM(CASE WHEN has_c AND ded_c IS NOT NULL THEN 1 ELSE 0 END) AS n_ded_c,
        SUM(ded_b + CASE WHEN has_c THEN COALESCE(ded_c, 0) ELSE 0 END) AS ded_k_sum,
        SUM(CASE WHEN zone LIKE 'A%' OR zone LIKE 'V%' THEN 1 ELSE 0 END) AS n_sfha,
        SUM(CASE WHEN postfirm THEN 0 ELSE 1 END)                   AS n_prefirm,
        SUM(CASE WHEN bldg = {caps['building_cap']} THEN 1 ELSE 0 END) AS n_at_building_cap,
        SUM(CASE WHEN ded_b = {caps['ded_floor']} THEN 1 ELSE 0 END) AS n_at_min_ded,
        SUM(CASE WHEN ded_b = {caps['ded_ceiling']} THEN 1 ELSE 0 END) AS n_at_max_ded,
        SUM(CASE WHEN ded_b < {caps['ded_floor']} THEN 1 ELSE 0 END) AS n_below_mode,
        SUM(cost)                                                   AS premium_sum,
        COUNT(cost)                                                 AS n_premium,
        MEDIAN(cost)                                                AS median_premium
    FROM pol GROUP BY unit_id ORDER BY unit_id
    """
    out = con.execute(q).df()
    con.unregister("_c20_code_map")
    return out


def add_means(p: pd.DataFrame, sfx: str) -> pd.DataFrame:
    """Add the means of one snapshot as ratios of the pooled sums.

    The column names and ratios are those of 10_SQ2_indicators, pooled
    over the unit.

    Parameters
    ----------
    p : pandas.DataFrame
        Per-unit sums and counts; modified in place.
    sfx : str
        Snapshot suffix, "_y0" or "_y1".

    Returns
    -------
    pandas.DataFrame
        `p` with the means added; NaN where the denominator is zero.
    """
    def r(a, b):
        num = p[f"{a}{sfx}"].astype(float)
        den = p[f"{b}{sfx}"].astype(float)
        return np.where(den > 0, num / den.where(den > 0), np.nan)
    p[f"mean_coverage{sfx}"] = r("cov_sum", "n_cov")
    p[f"mean_coverage_building{sfx}"] = r("cov_b_sum", "n_cov")
    p[f"mean_coverage_ratio{sfx}"] = r("ratio_sum", "n_ratio")
    p[f"mean_deductible_building{sfx}"] = r("ded_b_sum", "n_ded_b")
    p[f"mean_deductible_combined{sfx}"] = r("ded_k_sum", "n_ded_b")
    p[f"share_contents{sfx}"] = r("n_contents", "n_policies")
    p[f"sfha_share{sfx}"] = r("n_sfha", "n_policies")
    p[f"prefirm_share{sfx}"] = r("n_prefirm", "n_policies")
    p[f"share_at_building_cap{sfx}"] = r("n_at_building_cap", "n_policies")
    p[f"share_at_min_deductible{sfx}"] = r("n_at_min_ded", "n_ded_b")
    p[f"share_at_max_deductible{sfx}"] = r("n_at_max_ded", "n_ded_b")
    p[f"share_below_mode{sfx}"] = r("n_below_mode", "n_ded_b")
    p[f"mean_premium{sfx}"] = r("premium_sum", "n_premium")
    return p


def with_written_dtypes(df: pd.DataFrame) -> pd.DataFrame:
    """Return a copy of a unit frame in the dtypes the stage writes.

    Parameters
    ----------
    df : pandas.DataFrame
        The tract_units or unit_panel frame.

    Returns
    -------
    pandas.DataFrame
        UNIT_INT_COLUMNS as int64, UNIT_BOOL_COLUMNS as bool, every other
        non-bool number as float64, strings unchanged.

    Raises
    ------
    ValueError
        If an int or bool column has a missing value, because casting it
        would invent a number or a truth value.
    """
    out = df.copy()
    for c in out.columns:
        s = out[c]
        if c in UNIT_INT_COLUMNS or c in UNIT_BOOL_COLUMNS:
            if s.isna().any():
                raise ValueError(f"07b: {c} has missing values; it is written as "
                                 f"{'int64' if c in UNIT_INT_COLUMNS else 'bool'}")
            out[c] = s.astype("int64" if c in UNIT_INT_COLUMNS else "bool")
        elif pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s):
            out[c] = s.astype("float64")
    return out


def write_unit_file(df: pd.DataFrame, path: str) -> None:
    """Write a unit file in the stated dtypes, without an index.

    The parquet writer is byte-deterministic for an identical frame, and
    the stated dtypes and the ORDER BY of both aggregates keep the frame
    identical (tests/test_tract_units.py compares the bytes of two writes).

    Parameters
    ----------
    df : pandas.DataFrame
        The tract_units or unit_panel frame.
    path : str
        Parquet path; its directory is created.
    """
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with_written_dtypes(df).to_parquet(path, index=False)


def censoring_caps() -> dict[str, float]:
    """Read the censoring constants from 10_SQ2_threshold.

    The module is loaded lazily, because 10 loads this module at import
    and a module-level load here would cycle.

    Returns
    -------
    dict
        The keys building_cap, ded_floor and ded_ceiling, in USD.
    """
    th = core_io.load_sibling("10_SQ2_threshold.py", "_threshold_for_units")
    return {"building_cap": float(th.CENSORING_BUILDING_CAP_USD),
            "ded_floor": float(th.CENSORING_DED_FLOOR_USD),
            "ded_ceiling": float(th.CENSORING_DED_CEILING_USD)}


def build_unit_sums(nfip_path: str, rel: pd.DataFrame, years, caps: dict[str, float],
                    xw: str, ctrel: str):
    """Build the unit map and the per-unit pooled sums of both snapshots.

    Parameters
    ----------
    nfip_path : str
        NFIP analysis extract.
    rel : pandas.DataFrame
        GEOID_TRACT_10 and GEOID_TRACT_20 as read from the relationship
        file; GEOID_TRACT_20 is Connecticut-renamed here.
    years : iterable of int
        The pair.
    caps : dict
        Censoring constants from `censoring_caps`.
    xw : str
        Path of the Census tract relationship file.
    ctrel : str
        Path of the Connecticut relationship file.

    Returns
    -------
    tract_units : pandas.DataFrame
        One row per NFIP code form.
    panel : pandas.DataFrame
        Per-unit sums and means of both snapshots, indexed by unit_id, for
        units with a policy at either snapshot; no income, FIAR or
        covariate yet.
    per_unit : pandas.DataFrame
        Per-unit counts and location.
    ct_report : dict
        Connecticut harmonisation report of the policy codes.

    Raises
    ------
    AssertionError
        If an NFIP code maps to more than one unit.
    """
    import duckdb
    y0, y1 = sorted(years)[:2]
    rel = rel[["GEOID_TRACT_10", "GEOID_TRACT_20"]].copy()
    rel["GEOID_TRACT_20"], _ = core_geo.harmonize_ct_tracts(rel["GEOID_TRACT_20"], xw, ctrel)
    rel["GEOID_TRACT_20"] = rel["GEOID_TRACT_20"].to_numpy()
    con = duckdb.connect()
    # One thread. With several, DuckDB adds the per-unit float sums (ratio_sum
    # and the mean coverage ratio built from it) in an order that depends on
    # its thread partitioning, and two runs of the pass on identical inputs
    # wrote sums that differed in the last bit (decision DUCKDB-THREADS,
    # docs/decisions_sq1.md). With one thread the order is the file order.
    con.execute("SET threads TO 1")
    try:
        cc = code_counts(con, nfip_path, (y0, y1))
        cc["code"], ct_report = core_geo.harmonize_ct_tracts(cc["nfip_code"], xw, ctrel)
        cc["code"] = cc["code"].to_numpy()
        with_pol = set(cc.loc[cc["n"] > 0, "code"])
        units = build_units(rel, with_pol)
        n0 = cc[cc["year"] == y0].groupby("code")["n"].sum()
        per_unit = (units.groupby("unit_id")
                    .agg(n_codes_2010=("n_codes_2010", "first"),
                         n_tracts_2020=("n_tracts_2020", "first"),
                         is_merged=("is_merged", "first")))
        per_unit = per_unit.join(locate_units(units, n0))

        # nfip_code: the raw censusTract form; a Connecticut code also answers
        # to its legacy alias, so the SQL join can happen before GROUP BY.
        legacy = {new: old for old, new in core_geo.ct_tract_map(xw, ctrel).items()}
        tu = units.copy()
        tu["nfip_code"] = tu["code"]
        alias = tu[tu["code"].isin(legacy)].copy()
        alias["nfip_code"] = alias["code"].map(legacy)
        tu = pd.concat([tu, alias], ignore_index=True)
        tu = tu.drop(columns=["n_codes_2010", "n_tracts_2020", "is_merged"]).merge(
            per_unit[["n_codes_2010", "n_tracts_2020", "is_merged", "n_states",
                      "cross_state", "state_fips", "county"]],
            left_on="unit_id", right_index=True, how="left")
        tu = tu[["code", "nfip_code", "code_side", "unit_id", "is_merged", "n_codes_2010",
                 "n_tracts_2020", "n_states", "cross_state", "state_fips", "county"]]
        if tu["nfip_code"].duplicated().any():
            raise AssertionError("an NFIP code maps to more than one unit")

        panel = None
        for y, sfx in ((y0, "_y0"), (y1, "_y1")):
            a = unit_aggregates(con, nfip_path, tu, y, caps).set_index("unit_id")
            a = a.add_suffix(sfx)
            panel = a if panel is None else panel.join(a, how="outer")
    finally:
        con.close()
    sums = [c for c in panel.columns if c not in ("median_premium_y0", "median_premium_y1")]
    panel[sums] = panel[sums].fillna(0.0)
    panel = panel[(panel["n_policies_y0"] > 0) | (panel["n_policies_y1"] > 0)].copy()
    for sfx in ("_y0", "_y1"):
        panel = add_means(panel, sfx)
    panel = panel.join(per_unit, how="left")
    panel["county5"] = panel["county"]
    panel["propertyState"] = panel["state_fips"].map(_MATCH.FIPS_TO_STATE_ABBR)
    panel.index.name = "unit_id"
    return tu, panel, per_unit, ct_report


# =============================================================
# 5  DECLARED INPUTS AND MANIFEST
# =============================================================
# In a pass (FIA_PAIR set) the NFIP file is the pass's own (00 and 03 run in
# the pass). The shared inputs are the primary tree's, read through
# core_io.primary_input and recorded as primary-tree reads: acs_analysis of
# the reference year y0 (there is no ACS for y1, whose covariates are
# recorded as absent), the NRI tract index and fiar_tract_B19013_{y0}. The
# run stops unless every unmerged unit's FIAR_median and n_policies equal
# that file's values exactly, because FIAR at y0 is read, never recomputed.
# It also stops unless the pass file's in-force count at y0 equals the
# primary file's; the manifest records both.

def _acs_years(years) -> tuple[int, ...]:
    """Return the ACS years this run reads."""
    return tuple(years) if core_io.run_context().is_primary else (min(years),)


def stage_inputs(base_dir: str, years, run_root: str | None = None
                 ) -> list[core_io.StageInput]:
    """Return every file this stage reads.

    Parameters
    ----------
    base_dir : str
        Repository root.
    years : iterable of int
        The pair.
    run_root : str or None, optional
        Data root of the run, which holds the NFIP file; `base_dir` when
        None. The shared inputs come from the primary tree
        (core_io.primary_input), the same path in the primary run.

    Returns
    -------
    list of core_io.StageInput
        The NFIP analysis file, acs_analysis of each ACS year, the
        membership file (07's matched_tract, or 09's fiar_tract in a pass),
        the NRI tract index and the two Census relationship files.
    """
    proc = os.path.join(run_root or base_dir, PROCESSED_DATA_DIR)
    raw = os.path.join(base_dir, RAW_DATA_DIR)
    inputs = [core_io.StageInput(os.path.join(proc, NFIP_ANALYSIS_FILENAME),
                                 "03_nfip_filters_applied.py")]
    for y in _acs_years(years):
        inputs.append(core_io.StageInput(
            core_io.primary_input(PROCESSED_DATA_DIR + ACS_ANALYSIS_TMPL.format(year=y)),
            "06_acs_filters_applied.py"))
    inputs.append(core_io.StageInput(core_io.primary_input(
        PROCESSED_DATA_DIR + _membership_file(years)), _membership_producer()))
    inputs.append(core_io.StageInput(
        core_io.primary_input(PROCESSED_DATA_DIR + NRI_TRACT_FILENAME), "08_NRI.py"))
    inputs.append(core_io.StageInput(
        os.path.join(raw, CROSSWALK_FILENAME),
        "(downloaded from the Census tract relationship files)"))
    inputs.append(core_io.StageInput(
        os.path.join(raw, CT_RELATIONSHIP_FILENAME),
        "(downloaded from the Census 2022 Connecticut relationship files)"))
    return inputs


def _membership_file(years) -> str:
    """Return the tract file the unmerged units are checked against."""
    y0 = min(years)
    if core_io.run_context().is_primary:
        return MATCHED_TRACT_TMPL.format(year=y0)
    return FIAR_TRACT_TMPL.format(year=y0)


def _pass_record(inputs, years, pass_checks: dict) -> dict:
    """Build the manifest block that only a pass adds."""
    return {**core_io.primary_reads_extra([i.path for i in inputs]),
            "acs_years_read": list(_acs_years(years)),
            "acs_years_absent": [y for y in years if y not in _acs_years(years)],
            "pass_checks": pass_checks}


def _membership_producer() -> str:
    """Return the producer of the membership file."""
    return ("07_acs_nfip_match.py" if core_io.run_context().is_primary
            else "09_SQ1_national.py (primary tree)")


# =============================================================
# 6  CLI
# =============================================================
def main(allow_dirty: bool = False, force: bool = False) -> None:
    """Build and write the merged tract units of the run's pair.

    The function writes tract_units_<pair>.parquet and
    unit_panel_<pair>.parquet (sums, counts, premiums, income, FIAR and
    covariates per unit) under the run root, with the manifest.

    Parameters
    ----------
    allow_dirty : bool, default False
        Mark the run as deliberately dirty in the manifest; the run is not refused.
    force : bool, default False
        Run even though a declared input is older than what it was derived
        from; the manifest records the overridden inputs.

    Raises
    ------
    RuntimeError
        In a pass, if the unmerged units differ from the primary
        fiar_tract file or the in-force counts at y0 differ.
    """
    core_io.utf8_console()      # UTF-8 console, whatever the caller set
    import sq1_core

    started = time.time()
    years = tuple(sorted(core_io.run_context().years))
    y0, y1 = years
    proc = os.path.join(RUN_ROOT, PROCESSED_DATA_DIR)
    raw = os.path.join(BASE_DIR, RAW_DATA_DIR)
    git = core_io.require_clean_working_tree(BASE_DIR, allow_dirty, SCRIPT)
    inputs = stage_inputs(BASE_DIR, years, RUN_ROOT)
    declared = core_io.validate_inputs(inputs, BASE_DIR)
    ctx = core_io.run_context()
    stale = core_io.assert_inputs_not_stale(inputs, BASE_DIR, force, SCRIPT)
    print(f"[{SCRIPT}] {ANALYSIS_NAME}; pair {pair_label(years)}")
    print(f"  commit {git.get('commit')}  {git.get('reproducibility_status')}")

    xw = os.path.join(raw, CROSSWALK_FILENAME)
    ctrel = os.path.join(raw, CT_RELATIONSHIP_FILENAME)
    nfip = os.path.join(proc, NFIP_ANALYSIS_FILENAME)
    caps = censoring_caps()
    rel = core_geo._load_relationship(xw)[["GEOID_TRACT_10", "GEOID_TRACT_20"]]
    tu, panel, per_unit, ct_report = build_unit_sums(nfip, rel, years, caps, xw, ctrel)

    # --- income (ACS y0), FIAR, covariates -----------------------------------
    members20 = tu[(tu["code_side"] != "2010") & (tu["nfip_code"] == tu["code"])][
        ["unit_id", "code", "is_merged"]]
    members20 = members20[members20["unit_id"].isin(panel.index)]
    acs = {y: pd.read_parquet(core_io.primary_input(
               PROCESSED_DATA_DIR + ACS_ANALYSIS_TMPL.format(year=y)))
           for y in _acs_years(years)}
    inc = unit_income(members20, acs[y0]).set_index("unit_id")
    panel = panel.join(inc, how="left")
    fiar_in = pd.DataFrame({"median_premium": panel["median_premium_y0"],
                            "mean_premium": panel["mean_premium_y0"],
                            "median_hh_income": panel["median_hh_income"]},
                           index=panel.index)
    fiar = sq1_core.compute_fiar_ratios(fiar_in, core_stats.B19001_MIDPOINTS)
    for c in fiar.columns:
        if c.startswith("FIAR_"):
            panel[c] = fiar[c]
    for y in _acs_years(years):
        cov = sum_covariates(members20, acs[y], ACS_COUNT_COLS, f"_acs{y}")
        panel = panel.join(cov, how="left")
        panel[f"poverty_rate_acs{y}"] = (panel[f"below_poverty_acs{y}"]
                                         / panel[f"poverty_total_acs{y}"].where(
                                             panel[f"poverty_total_acs{y}"] > 0))
        panel[f"homeownership_rate_acs{y}"] = (panel[f"owner_occupied_acs{y}"]
                                               / panel[f"tenure_total_acs{y}"].where(
                                                   panel[f"tenure_total_acs{y}"] > 0))
    nri = pd.read_parquet(core_io.primary_input(PROCESSED_DATA_DIR + NRI_TRACT_FILENAME),
                          columns=["fips11", "FLOOD_EALT"])
    nri["fips11"], _ = core_geo.harmonize_ct_tracts(nri["fips11"].astype(str), xw, ctrel)
    nri["fips11"] = nri["fips11"].to_numpy()
    panel = panel.join(sum_covariates(members20, nri, ("FLOOD_EALT",), ""), how="left")
    panel = panel.copy()          # one block after the column-by-column joins
    n_min = MIN_POLICIES_PER_TRACT
    panel["in_fiar_panel"] = (((panel["n_policies_y0"] >= n_min)
                               | (panel["n_policies_y1"] >= n_min))
                              & np.isfinite(panel["FIAR_median"].astype(float)))
    panel = panel.reset_index().rename(columns={"index": "unit_id"})

    # --- the membership check: 07's matched set (primary) or, in a pass,
    #     fiar_tract_B19013_{y0} of the primary tree ---------------------------
    member_path = core_io.primary_input(PROCESSED_DATA_DIR + _membership_file(years))
    member_cols = ["fips11", "n_policies"] + ([] if ctx.is_primary else ["FIAR_median"])
    matched = pd.read_parquet(member_path, columns=member_cols)
    matched["fips11"] = matched["fips11"].astype(str)
    unmerged_codes = set(tu.loc[~tu["is_merged"], "code"])
    m_unmerged = set(matched["fips11"]) & unmerged_codes
    p_unmerged = set(panel.loc[panel["in_fiar_panel"] & ~panel["is_merged"], "unit_id"])
    only_panel = sorted(p_unmerged - m_unmerged)
    only_matched = sorted(m_unmerged - p_unmerged)
    both = sorted(p_unmerged & m_unmerged)
    mp = matched.set_index("fips11")["n_policies"]
    pp = panel.set_index("unit_id")["n_policies_y0"]
    n_diff = int(sum(float(mp[c]) != float(pp[c]) for c in both))
    check = {"matched_file": _membership_file(years),
             "n_unmerged_in_both": len(both),
             "n_only_in_unit_panel": len(only_panel), "only_in_unit_panel": only_panel[:50],
             "n_only_in_matched": len(only_matched), "only_in_matched": only_matched[:50],
             "n_policy_count_differences": n_diff,
             "n_matched_codes_now_merged": int(len(set(matched["fips11"]) - unmerged_codes))}
    print(f"  membership check (unmerged units vs {check['matched_file']}): "
          f"{len(both):,} in both, {len(only_panel):,} only in the unit panel, "
          f"{len(only_matched):,} only in the membership file, "
          f"{n_diff} policy-count differences")
    pass_checks: dict = {}
    if not ctx.is_primary:
        # FIAR at y0 is read; an unmerged unit is the tract, so its count and
        # its FIAR must be the file's, exactly.
        mf = matched.set_index("fips11")["FIAR_median"]
        pf = panel.set_index("unit_id")["FIAR_median"]
        n_fiar_diff = int(sum(float(mf[c]) != float(pf[c]) for c in both))
        check.update(n_fiar_median_differences=n_fiar_diff,
                     membership_rule="unmerged units: n_policies and FIAR_median == "
                                     "fiar_tract, exactly (PASS-1 R1)")
        if n_diff or n_fiar_diff:
            raise RuntimeError(
                f"Unmerged units differ from {check['matched_file']} (primary tree): "
                f"{n_diff} policy-count and {n_fiar_diff} FIAR_median differences. "
                "FIAR y0 must be read, never recomputed (PASS-1 R1).")
        # The pass shares y0 with the primary run, so its NFIP file must count
        # exactly the primary file's in-force policies at y0.
        import duckdb
        con = duckdb.connect()
        try:
            n_pass = int(code_counts(con, nfip, (y0,))["n"].sum())
            n_prim = int(code_counts(con, core_io.primary_input(
                PROCESSED_DATA_DIR + NFIP_ANALYSIS_FILENAME), (y0,))["n"].sum())
        finally:
            con.close()
        pass_checks = {"in_force_y0_pass_file": n_pass, "in_force_y0_primary_file": n_prim,
                       "snapshot": _MATCH.in_force_snapshot_date(y0)}
        print(f"  in force at {pass_checks['snapshot']}: pass file {n_pass:,}, "
              f"primary file {n_prim:,}")
        if n_pass != n_prim:
            raise RuntimeError(
                f"the pass NFIP file counts {n_pass:,} policies in force at "
                f"{pass_checks['snapshot']}, the primary file {n_prim:,}; the two runs "
                "must share y0 exactly (PASS-1, finding F-46). Re-run 00 and 03 in "
                "the pass.")

    # --- write ---------------------------------------------------------------
    written: list[str] = []
    for df, path in ((tu, tract_units_path(RUN_ROOT, years)),
                     (panel, unit_panel_path(RUN_ROOT, years))):
        write_unit_file(df, path)
        written.append(core_io.project_relative(path, BASE_DIR))

    merged = panel[panel["is_merged"]]
    sizes = size_distribution(tu)
    top = (tu[tu["is_merged"]].drop_duplicates("unit_id")
           .merge(panel[["unit_id", "n_policies_y0", "n_policies_y1"]], on="unit_id", how="left")
           .sort_values(["n_tracts_2020", "n_policies_y0", "unit_id"],
                        ascending=[False, False, True]).head(10))
    summary = {
        "pair": pair_label(years),
        "n_units_with_policies": int(len(panel)),
        "n_merged_units_with_policies": int(len(merged)),
        "n_units_in_fiar_panel": int(panel["in_fiar_panel"].sum()),
        "n_merged_units_in_fiar_panel": int((panel["in_fiar_panel"] & panel["is_merged"]).sum()),
        "n_tracts_2020_merged": int(tu.loc[tu["is_merged"] & (tu["code_side"] != "2010")
                                           & (tu["nfip_code"] == tu["code"]), "code"].nunique()),
        "n_rescue_codes_merged": int((tu["code_side"] == "2010").sum()),
        "size_distribution": sizes.to_dict("records"),
        "n_cross_state_units": int(per_unit.loc[per_unit["is_merged"], "cross_state"].sum()),
        "top10_by_size": top[["unit_id", "state_fips", "n_tracts_2020", "n_codes_2010",
                              "n_policies_y0", "n_policies_y1"]].to_dict("records"),
        "income_method_counts": panel["income_method"].value_counts().to_dict(),
    }
    for k, v in summary.items():
        if not isinstance(v, (list, dict)):
            print(f"  {k:<36} {v}")
    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME, script=SCRIPT, base_dir=BASE_DIR,
        input_paths=[i.path for i in inputs], outputs=written,
        runtime_seconds=time.time() - started, git=git, seed=None,
        stale_inputs=stale,
        extra={"declared_inputs": declared, "rule": "C20 treatment A; see the header",
               "in_force_definition": "07_acs_nfip_match.in_force_predicate",
               "counting_unit": {str(y): _MATCH.counting_unit_label(y) for y in years},
               "censoring_constants": caps, "min_policies": n_min,
               "ct_harmonisation_codes": {k: v for k, v in ct_report.items()
                                          if k != "unmapped_geoids"},
               "summary": summary, "membership_check": check,
               **({} if ctx.is_primary else _pass_record(inputs, years, pass_checks))})
    rel_m = core_io.write_manifest(os.path.join(RUN_ROOT, OUT_MANIFEST), manifest, BASE_DIR)
    print(f"  manifest {rel_m}")
    print(f"[{SCRIPT}] done in {time.time() - started:.1f} s")


if __name__ == "__main__":
    _p = argparse.ArgumentParser(description=ANALYSIS_NAME)
    _p.add_argument("--allow-dirty", action="store_true",
                    help="mark the run as deliberately dirty in the manifest; the "
                         "run is not refused. Results from such a run correspond to no "
                         "commit and must not be cited as reproducible from one.")
    _p.add_argument("--force", action="store_true",
                    help="run although a declared input is stale; the manifest records it")
    _a = _p.parse_args()
    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee
    try:
        main(allow_dirty=_a.allow_dirty, force=_a.force)
    finally:
        sys.stdout = _orig
        _tee.close()
