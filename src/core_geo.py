"""Census geography: Connecticut GEOIDs, tract vintages and GEOID keys.

The module answers the geography questions every tract join depends on:
the rename of Connecticut tract GEOIDs from legacy counties to planning
regions, the shape of each 2010 tract's relationship to the 2020 tracts,
and the spelling of a GEOID key and the joins on it. It knows nothing
about policies, premiums, incomes or counting units. Stages 07, 07b, 09b,
10_SQ2_indicators, 10_SQ2_threshold, 11, 11b and 13 and the library
sq2_core use it.

Notes
-----
The module belongs to the core layer (see the layering rule in core_io).
Importing it prints nothing, reads or writes no file, runs no subprocess
and changes no global state; pandas is imported inside the functions.
The functions read only the Census files whose paths the caller passes
(tab20_tract20_tract10_natl.txt and acs22_cousub22_tract22_st09.txt in
data/raw/). The CT mapping and the topology are built on the first call
and cached per input paths. Tests monkeypatch ct_tract_map, so
harmonize_ct_tracts reads it through the module global.
"""

from __future__ import annotations

from typing import Any

# ===========================================================================
# 1  CONNECTICUT IDENTIFIER HARMONISATION
# ===========================================================================
# With the 2022 vintage the U.S. Census Bureau replaced Connecticut's eight
# counties with nine Councils of Governments / Planning Regions as the
# county-equivalent geography. Tract GEOIDs are
# `state + county-equivalent + tract`, so every Connecticut tract identifier
# changed: `09001`-`09015` became `09110`-`09190`. The ACS extracts (06) and
# the FEMA NRI artefact (08) use the new GEOIDs; the NFIP policy records (03)
# and the Census 2020<->2010 crosswalk use the legacy ones. Without a mapping
# every NFIP-to-ACS or NFIP-to-NRI join fails for Connecticut, and every stage
# that makes such a join calls this one mapping, so that no two paths disagree
# about which tracts exist.
#
# The mapping is a rename, not a crosswalk: it allocates, weights and
# aggregates nothing. It is a bijection on the 879 non-water Connecticut
# tracts, and it is forced rather than chosen, because (i) the official 2020
# and 2022 CT tract universes have identical sets of six-digit tract codes and
# (ii) within each universe every non-99xx tract code occurs exactly once.
# build_ct_tract_map asserts both on every build, so a changed input file
# raises instead of mapping fewer tracts. No Census file maps old to new tracts
# directly (none of the seven files in the 2022 Connecticut collection does),
# which is why the mapping is derived from the two universes.
#
# The mapping is tract-level only. Planning regions are built from towns, and
# towns cross the old county lines (legacy Fairfield County, 09001, spreads
# over four planning regions), so a county-level recode would be wrong. The
# four legacy 99xx water tracts (09001990000, 09007990100, 09009990000,
# 09011990100) stay unmapped: 09001990000 splits into 09120990000 +
# 09190990000 and the 9901 pair is a 2->2 re-partition, so mapping them would
# need an allocation rule. They carry no NFIP policy, coverage or deductible in
# either analysis year; ct_water_tract_geoids lets callers assert that. The
# 2010->2020 vintage allocation belongs to 07, 07b and 10_SQ2_indicators.
#
# SOURCES. Both files are official U.S. Census Bureau products.
#
#   tab20_tract20_tract10_natl.txt
#       Census 2020-to-2010 national tract relationship file. Its 2020 columns
#       carry Connecticut under the legacy county codes.
#
#   acs22_cousub22_tract22_st09.txt
#       Census 2022 Connecticut relationship file, published for this
#       county-equivalent change:
#       https://www.census.gov/geographies/reference-files/time-series/geo/relationship-files.2022.html
#       Its tract columns carry the planning-region GEOIDs.
#
#   Background: ACS user note 2023-01, "Change to County-Equivalents in the State
#   of Connecticut for 2022 ACS"; "Final Change to County Equivalents in
#   Connecticut" (www2.census.gov/geo/pdfs/reference/ct_county_equiv_change.pdf).

# Connecticut's eight legacy counties: Fairfield, Hartford, Litchfield,
# Middlesex, New Haven, New London, Tolland, Windham.
CT_LEGACY_COUNTY_FIPS: frozenset[str] = frozenset({   # [-] Census definitions -- do not edit
    "09001", "09003", "09005", "09007", "09009", "09011", "09013", "09015",
})

# The nine Councils of Governments / Planning Regions that replaced them.
CT_PLANNING_REGION_FIPS: frozenset[str] = frozenset({  # [-] Census definitions -- do not edit
    "09110", "09120", "09130", "09140", "09150", "09160", "09170", "09180",
    "09190",
})

CT_STATE_FIPS: str = "09"

# The Census 2022 Connecticut relationship file, a manual download (URL under
# SOURCES above).
CT_RELATIONSHIP_FILENAME: str = "acs22_cousub22_tract22_st09.txt"

# The number of non-water Connecticut tracts the bijection must cover, checked
# against both official files. A build with another count raises, because the
# change would alter which tracts enter every national analysis.
CT_EXPECTED_TRACT_PAIRS: int = 879

# Provenance string, stamped into the harmonisation report so that an artefact
# records the method that produced its keys.
CT_HARMONISATION_METHOD: str = (
    "Connecticut legacy-county to planning-region tract GEOID rename, forced "
    "bijection over the official Census 2020 and 2022 tract universes "
    "(tab20_tract20_tract10_natl.txt x acs22_cousub22_tract22_st09.txt); "
    "no allocation, no weighting, no imputation"
)

# Cache keyed by the two source paths, so that a caller passing other files
# (a test fixture, say) never receives another caller's mapping.
_MAP_CACHE: dict[tuple[str, str], dict[str, str]] = {}


def ct_water_tract_geoids() -> frozenset[str]:
    """Return the four legacy Connecticut 99xx water tracts.

    The mapping excludes them because their successor is not forced. The
    exclusion is harmless only while they carry nothing, so callers that
    harmonise NFIP quantities should assert that they are empty.

    Returns
    -------
    frozenset of str
        The four legacy water-tract GEOIDs.
    """
    return frozenset({"09001990000", "09007990100", "09009990000", "09011990100"})


def _read_ct_universes(crosswalk_path: str, ct_relationship_path: str):
    """Read the two official Connecticut tract universes.

    Only the GEOID column is read from each file, because the mapping rests
    on the two code sets alone. A caller can therefore pass any file with
    that column, as the crosswalk unit tests do. Both returned frames have
    the columns geoid, tract6 and is_water.

    Parameters
    ----------
    crosswalk_path : str
        Census 2020-to-2010 tract relationship file.
    ct_relationship_path : str
        Census 2022 Connecticut relationship file.

    Returns
    -------
    legacy : pandas.DataFrame
        Connecticut tracts with legacy county GEOIDs.
    new : pandas.DataFrame
        Connecticut tracts with planning-region GEOIDs.
    """
    import pandas as pd  # local: keeps the module import free of pandas

    legacy = pd.read_csv(
        crosswalk_path, sep="|", dtype=str, encoding="utf-8-sig",
        usecols=["GEOID_TRACT_20"],
    )
    legacy = legacy[legacy["GEOID_TRACT_20"].str[:2] == CT_STATE_FIPS]
    legacy = legacy.drop_duplicates(subset=["GEOID_TRACT_20"]).reset_index(drop=True)
    legacy = legacy.rename(columns={"GEOID_TRACT_20": "geoid"})

    new = pd.read_csv(
        ct_relationship_path, sep="|", dtype=str, encoding="utf-8-sig",
        usecols=["GEOID_TRACT_22"],
    )
    new = new.drop_duplicates(subset=["GEOID_TRACT_22"]).reset_index(drop=True)
    new = new.rename(columns={"GEOID_TRACT_22": "geoid"})

    for frame in (legacy, new):
        frame["geoid"] = frame["geoid"].str.zfill(11)
        frame["tract6"] = frame["geoid"].str[5:]
        frame["is_water"] = frame["tract6"].str.startswith("99")
    return legacy, new


def build_ct_tract_map(crosswalk_path: str,
                       ct_relationship_path: str) -> dict[str, str]:
    """Build the legacy-to-planning-region tract mapping and check it.

    Parameters
    ----------
    crosswalk_path : str
        Census 2020-to-2010 tract relationship file.
    ct_relationship_path : str
        Census 2022 Connecticut relationship file.

    Returns
    -------
    dict
        {legacy_fips11: new_fips11} over the 879 non-water Connecticut
        tracts.

    Raises
    ------
    ValueError
        If any of the five conditions below fails, so that a changed input
        file fails loudly rather than mapping a subset.

    Notes
    -----
    The conditions are: (1) and (2) every non-99xx tract code is unique
    within the 2020 and within the 2022 universe; (3) the two code sets are
    identical; (4) the result is a bijection of CT_EXPECTED_TRACT_PAIRS
    pairs; (5) every source lies in a legacy county and every target in a
    planning region. Conditions 1-3 force the pairing, so no choice is made
    and no GEOID structure is assumed; 4 and 5 confirm the result.
    """
    legacy, new = _read_ct_universes(crosswalk_path, ct_relationship_path)
    leg = legacy[~legacy["is_water"]]
    nw = new[~new["is_water"]]

    dup_leg = leg.loc[leg["tract6"].duplicated(keep=False), "geoid"].tolist()
    if dup_leg:
        raise ValueError(
            "CT geography: tract codes are not unique in the 2020 universe "
            f"({len(dup_leg)} duplicated GEOIDs, e.g. {sorted(dup_leg)[:5]}). The "
            "correspondence is only forced while they are; refusing to guess.")
    dup_new = nw.loc[nw["tract6"].duplicated(keep=False), "geoid"].tolist()
    if dup_new:
        raise ValueError(
            "CT geography: tract codes are not unique in the 2022 universe "
            f"({len(dup_new)} duplicated GEOIDs, e.g. {sorted(dup_new)[:5]}). The "
            "correspondence is only forced while they are; refusing to guess.")

    only_legacy = sorted(set(leg["tract6"]) - set(nw["tract6"]))
    only_new = sorted(set(nw["tract6"]) - set(leg["tract6"]))
    if only_legacy or only_new:
        raise ValueError(
            "CT geography: the 2020 and 2022 tract-code sets differ "
            f"({len(only_legacy)} only in 2020, e.g. {only_legacy[:5]}; "
            f"{len(only_new)} only in 2022, e.g. {only_new[:5]}). Without "
            "identical sets the mapping would require choosing a successor, "
            "which this module does not do.")

    # Pair each legacy GEOID with the 2022 GEOID of the same tract code;
    # conditions 1-3 make that GEOID unique.
    by_code = nw.set_index("tract6")["geoid"]
    mapping = dict(zip(leg["geoid"], leg["tract6"].map(by_code), strict=True))

    if len(mapping) != len(set(mapping.values())):
        raise ValueError("CT geography: the mapping is not injective.")
    if len(mapping) != CT_EXPECTED_TRACT_PAIRS:
        raise ValueError(
            f"CT geography: expected {CT_EXPECTED_TRACT_PAIRS} tract pairs, built "
            f"{len(mapping)}. The Census inputs have changed shape; re-check that "
            "the 2020 and 2022 tract-code sets are still identical and unique "
            "before changing this constant.")
    bad_src = [k for k in mapping if k[:5] not in CT_LEGACY_COUNTY_FIPS]
    bad_dst = [v for v in mapping.values() if v[:5] not in CT_PLANNING_REGION_FIPS]
    if bad_src or bad_dst:
        raise ValueError(
            f"CT geography: {len(bad_src)} sources outside the legacy counties "
            f"and {len(bad_dst)} targets outside the planning regions.")
    return mapping


def ct_tract_map(crosswalk_path: str, ct_relationship_path: str) -> dict[str, str]:
    """Return the Connecticut tract mapping, cached per source-file pair.

    The cache only saves run time: the stages call this several times per
    run, the files are about 18.7 MB and 136 kB, and the builder returns the
    same mapping every time.

    Parameters
    ----------
    crosswalk_path : str
        Census 2020-to-2010 tract relationship file.
    ct_relationship_path : str
        Census 2022 Connecticut relationship file.

    Returns
    -------
    dict
        A copy of the cached {legacy_fips11: new_fips11}, so that a caller
        cannot change the cache.
    """
    key = (str(crosswalk_path), str(ct_relationship_path))
    if key not in _MAP_CACHE:
        _MAP_CACHE[key] = build_ct_tract_map(*key)
    return dict(_MAP_CACHE[key])


def harmonize_ct_tracts(fips11, crosswalk_path: str, ct_relationship_path: str,
                        mapping: dict[str, str] | None = None):
    """Rename legacy Connecticut tract GEOIDs to planning-region GEOIDs.

    Every value outside Connecticut's legacy counties passes through
    unchanged, so the function is safe on a national frame. It substitutes
    key values only: it creates and drops no row and reads no numeric
    column. Because the mapping is injective, a later group-by on the
    renamed key cannot merge two Connecticut tracts.

    Parameters
    ----------
    fips11 : pandas.Series
        11-digit tract GEOIDs.
    crosswalk_path : str
        Census 2020-to-2010 tract relationship file.
    ct_relationship_path : str
        Census 2022 Connecticut relationship file.
    mapping : dict or None, optional
        Mapping to use instead of `ct_tract_map`'s.

    Returns
    -------
    mapped : pandas.Series
        The harmonised GEOIDs.
    report : dict
        The counts n_input; n_ct_legacy (rows with a legacy CT county prefix);
        n_ct_mapped and n_ct_unmapped (of those, renamed and left alone:
        water tracts or 2010-vintage codes); unmapped_geoids (sorted list);
        n_non_ct; and method (CT_HARMONISATION_METHOD).
    """
    import pandas as pd  # local: keeps the module import free of pandas

    if mapping is None:
        mapping = ct_tract_map(crosswalk_path, ct_relationship_path)

    s = pd.Series(fips11).astype(str)
    is_ct = s.str[:5].isin(CT_LEGACY_COUNTY_FIPS)
    mapped = s.where(~is_ct, s.map(mapping))
    # .map() yields NaN for a legacy CT GEOID outside the bijection (water
    # tracts, 2010-vintage codes); those keep their value, so nothing is lost.
    unmapped_mask = is_ct & mapped.isna()
    mapped = mapped.where(~unmapped_mask, s)

    report: dict[str, Any] = {
        "n_input": int(len(s)),
        "n_ct_legacy": int(is_ct.sum()),
        "n_ct_mapped": int((is_ct & ~unmapped_mask).sum()),
        "n_ct_unmapped": int(unmapped_mask.sum()),
        "unmapped_geoids": sorted(s[unmapped_mask].unique().tolist()),
        "n_non_ct": int((~is_ct).sum()),
        "method": CT_HARMONISATION_METHOD,
    }
    return mapped, report


def format_ct_report(report: dict, context: str = "") -> str:
    """Format a harmonisation report as a console line.

    Parameters
    ----------
    report : dict
        The report returned by `harmonize_ct_tracts`.
    context : str, default ""
        Name of the caller, shown in the label.

    Returns
    -------
    str
        The line; when GEOIDs are left unrenamed, a second indented line
        lists up to six of them. Nothing is printed.
    """
    label = f"CT geography [{context}]" if context else "CT geography"
    if not report["n_ct_legacy"]:
        return f"  {label}: no legacy Connecticut GEOIDs present."
    line = (f"  {label}: {report['n_ct_mapped']:,} of {report['n_ct_legacy']:,} "
            f"legacy CT tracts renamed to planning-region GEOIDs "
            f"({report['n_non_ct']:,} non-CT rows untouched).")
    if report["n_ct_unmapped"]:
        shown = ", ".join(report["unmapped_geoids"][:6])
        more = ("" if len(report["unmapped_geoids"]) <= 6
                else f", ... ({len(report['unmapped_geoids'])} total)")
        line += (f"\n    {report['n_ct_unmapped']:,} left unrenamed (water tract "
                 f"or 2010-vintage code): {shown}{more}")
    return line


# ===========================================================================
# 2  TRACT-VINTAGE TOPOLOGY — 2010 -> 2020
# ===========================================================================
# Stage 07 reconstructs a retired 2010 tract's ACS income by summing its 2020
# successors' B19001 bracket counts. The sum is exact when the successors
# partition the legacy tract and nothing else, and wrong when a successor also
# contains another legacy tract: the sum then describes a larger geography. On
# the relationship file the second case covers most retired tracts, and the
# over-counted geography reaches a median factor of about 1.5. The distinction
# depends only on the official relationship file, so it is decided once, here.
#
# Every relationship row counts toward the predecessor count, including rows
# whose AREALAND_PART is zero: a zero-land intersection is still an official
# statement that the two tracts meet. A land-only reading would reclassify
# about 73 more tracts per year as pure; it would need its own function, not a
# parameter that changes what "pure" means.

TOPOLOGY_ONE_TO_ONE: str = "one_to_one"
TOPOLOGY_PURE_SPLIT: str = "pure_split"
TOPOLOGY_MERGE: str = "merge"
TOPOLOGY_MANY_TO_MANY: str = "many_to_many"
TOPOLOGY_UNMAPPED: str = "unmapped"

VINTAGE_TOPOLOGIES: tuple[str, ...] = (
    TOPOLOGY_ONE_TO_ONE, TOPOLOGY_PURE_SPLIT, TOPOLOGY_MERGE,
    TOPOLOGY_MANY_TO_MANY, TOPOLOGY_UNMAPPED,
)

# The two topologies for which summing whole successors reconstructs the legacy
# tract exactly. Every other topology would need an allocation rule, which the
# project does not have.
EXACT_PARTITION_TOPOLOGIES: frozenset[str] = frozenset(
    {TOPOLOGY_ONE_TO_ONE, TOPOLOGY_PURE_SPLIT})

# Land-area exhaustion tolerance. The relationship rows partition the legacy
# tract exactly; the tolerance absorbs float representation and the rounding
# of the published integers and is not a tuning knob.
EXHAUSTION_ABS_M2: float = 1.0
EXHAUSTION_REL: float = 1e-9

_TOPOLOGY_CACHE: dict[str, pd.DataFrame] = {}   # noqa: F821


def _load_relationship(crosswalk_path: str):
    """Read the official 2020<->2010 tract relationship file.

    Parameters
    ----------
    crosswalk_path : str
        Census 2020-to-2010 tract relationship file.

    Returns
    -------
    pandas.DataFrame
        GEOID_TRACT_20 and GEOID_TRACT_10 zero-padded to 11 digits, and
        AREALAND_TRACT_10 and AREALAND_PART as floats.

    Raises
    ------
    ValueError
        If a (2020, 2010) pair occurs twice, which would inflate a
        predecessor count and turn a pure split into a many-to-many, or if
        a legacy tract states more than one land area.
    """
    import pandas as pd  # local: keeps the module import free of pandas

    rel = pd.read_csv(
        crosswalk_path, sep="|", dtype=str, encoding="utf-8-sig",
        usecols=["GEOID_TRACT_20", "GEOID_TRACT_10",
                 "AREALAND_TRACT_10", "AREALAND_PART"])
    rel["GEOID_TRACT_20"] = rel["GEOID_TRACT_20"].str.zfill(11)
    rel["GEOID_TRACT_10"] = rel["GEOID_TRACT_10"].str.zfill(11)
    rel["AREALAND_TRACT_10"] = rel["AREALAND_TRACT_10"].astype(float)
    rel["AREALAND_PART"] = rel["AREALAND_PART"].astype(float)

    dup = rel.duplicated(subset=["GEOID_TRACT_20", "GEOID_TRACT_10"], keep=False)
    if dup.any():
        offenders = (rel.loc[dup, ["GEOID_TRACT_10", "GEOID_TRACT_20"]]
                     .drop_duplicates().head(10).to_dict("records"))
        raise ValueError(
            f"{crosswalk_path}: {int(dup.sum())} duplicated (2020, 2010) "
            f"relationship rows, e.g. {offenders}. Predecessor counts would be "
            "inflated and a pure split could be misread as many-to-many; "
            "refusing to classify.")
    # A second land area for one legacy tract would make exhaustion
    # untestable.
    multi_area = (rel.groupby("GEOID_TRACT_10")["AREALAND_TRACT_10"]
                  .nunique(dropna=False))
    bad = sorted(multi_area[multi_area > 1].index)
    if bad:
        raise ValueError(
            f"{crosswalk_path}: {len(bad)} legacy tracts carry more than one "
            f"AREALAND_TRACT_10, e.g. {bad[:10]}; the file is malformed.")
    return rel


def classify_vintage_topology(crosswalk_path: str,
                              ct_relationship_path: str | None = None):
    """Classify every 2010 tract's relationship to the 2020 tract universe.

    Parameters
    ----------
    crosswalk_path : str
        Census 2020-to-2010 tract relationship file.
    ct_relationship_path : str or None, optional
        Census 2022 Connecticut relationship file. When given, the 2020
        successor GEOIDs are renamed to planning-region GEOIDs, so that a
        caller can reach the ACS/NRI universe directly; the topology does
        not change.

    Returns
    -------
    pandas.DataFrame
        One row per legacy tract with legacy_fips11, n_successors,
        max_predecessors_per_successor, successors (comma-separated),
        exhausts_legacy_land, vintage_topology (one of VINTAGE_TOPOLOGIES)
        and is_exact_partition.

    Notes
    -----
    one_to_one: one successor with one predecessor, which is the legacy
    tract itself. pure_split: two or more successors, each with one
    predecessor, whose land parts exhaust the legacy tract, so they
    partition it without gap or overlap. merge: one successor with more
    than one predecessor, whose counts also describe another legacy tract.
    many_to_many: two or more successors, at least one with more than one
    predecessor. unmapped: the legacy GEOID is absent from the file. Each
    class is a cardinality read off the file plus one land-area identity.
    """
    import pandas as pd  # local: keeps the module import free of pandas

    key = f"{crosswalk_path}||{ct_relationship_path or ''}"
    if key in _TOPOLOGY_CACHE:
        return _TOPOLOGY_CACHE[key].copy()

    rel = _load_relationship(crosswalk_path)
    if ct_relationship_path:
        rel["GEOID_TRACT_20"], _ = harmonize_ct_tracts(
            rel["GEOID_TRACT_20"], crosswalk_path, ct_relationship_path)

    # Every official relationship row counts, zero-land rows included.
    pred_per_successor = rel.groupby("GEOID_TRACT_20")["GEOID_TRACT_10"].nunique()
    rel["_preds"] = rel["GEOID_TRACT_20"].map(pred_per_successor)

    g = rel.groupby("GEOID_TRACT_10")
    out = pd.DataFrame({
        "legacy_fips11": g.size().index,
        "n_successors": g["GEOID_TRACT_20"].nunique().to_numpy(),
        "max_predecessors_per_successor": g["_preds"].max().to_numpy(),
        "successors": g["GEOID_TRACT_20"].apply(
            lambda s: ", ".join(sorted(set(s)))).to_numpy(),
        "_land_whole": g["AREALAND_TRACT_10"].first().to_numpy(),
        "_land_parts": g["AREALAND_PART"].sum().to_numpy(),
    })
    gap = (out["_land_parts"] - out["_land_whole"]).abs()
    out["exhausts_legacy_land"] = (
        (gap <= EXHAUSTION_ABS_M2)
        | ((out["_land_whole"] > 0) & (gap / out["_land_whole"] <= EXHAUSTION_REL))
    )

    single = out["max_predecessors_per_successor"] == 1
    one = out["n_successors"] == 1
    topo = pd.Series(TOPOLOGY_MANY_TO_MANY, index=out.index, dtype=object)
    topo[one & single] = TOPOLOGY_ONE_TO_ONE
    topo[one & ~single] = TOPOLOGY_MERGE
    topo[(~one) & single & out["exhausts_legacy_land"]] = TOPOLOGY_PURE_SPLIT
    out["vintage_topology"] = topo
    out["is_exact_partition"] = out["vintage_topology"].isin(
        EXACT_PARTITION_TOPOLOGIES)
    out = out.drop(columns=["_land_whole", "_land_parts"])

    _TOPOLOGY_CACHE[key] = out
    return out.copy()


# ===========================================================================
# 3  GEOID KEYS AND TRACT JOINS
# ===========================================================================
# The spelling of a Census key and the joins on it, in one place; 13_figures
# pads, slices and joins tract codes only through these functions. None of
# them renames a Connecticut tract or maps a 2010 tract to 2020: a join that
# needs the CT rename must call harmonize_ct_tracts first.

#: Digits in a Census GEOID at each level.
GEOID_WIDTH: dict[str, int] = {"state": 2, "county": 5, "tract": 11}


def geoid(value, level: str) -> str:
    """Return one GEOID as a string zero-padded to the width of its level.

    Parameters
    ----------
    value : int or str
        The code.
    level : str
        "state", "county" or "tract" (2, 5 and 11 digits, GEOID_WIDTH).

    Returns
    -------
    str
        The value as a string padded with leading zeros; a longer value is
        returned unchanged, never truncated.
    """
    return str(value).zfill(GEOID_WIDTH[level])


def geoids(values, level: str):
    """Return GEOIDs zero-padded to the width of their level.

    Parameters
    ----------
    values : array-like
        The codes.
    level : str
        "state", "county" or "tract".

    Returns
    -------
    pandas.Series
        The padded GEOIDs. String values are padded as they are, so a
        missing value stays missing; other dtypes go through astype(str)
        first.
    """
    import pandas as pd  # local: keeps the module import free of pandas

    s = pd.Series(values)
    if not pd.api.types.is_string_dtype(s):
        s = s.astype(str)
    return s.str.zfill(GEOID_WIDTH[level])


def parent_geoid(values, level: str):
    """Return the prefix of padded GEOIDs at a parent level.

    A tract's county is its first five digits, its state the first two.

    Parameters
    ----------
    values : str or array-like
        Padded GEOIDs.
    level : str
        "state", "county" or "tract".

    Returns
    -------
    str or pandas.Series
        A str for a str input, otherwise a Series.
    """
    import pandas as pd  # local: keeps the module import free of pandas

    width = GEOID_WIDTH[level]
    if isinstance(values, str):
        return values[:width]
    return pd.Series(values).str[:width]


def join_tracts(left, right, on: str, how: str = "inner"):
    """Join two tract-level frames on a padded key column.

    Both frames must carry the key in the same vintage and the same
    Connecticut coding; the function checks and changes neither.

    Parameters
    ----------
    left : pandas.DataFrame
        Left frame.
    right : pandas.DataFrame
        Right frame.
    on : str
        Key column.
    how : str, default "inner"
        The pandas merge type.

    Returns
    -------
    pandas.DataFrame
        The merged frame.
    """
    return left.merge(right, on=on, how=how)


def successor_rescue(relationship, frame, rank: str):
    """Carry 2010-keyed rows onto their 2020 successor tracts.

    Where several 2010 tracts feed one successor, the row with the highest
    `rank` wins. The function does not classify the topology.

    Parameters
    ----------
    relationship : pandas.DataFrame
        Rows of the Census 2020-to-2010 tract relationship file with padded
        GEOID_TRACT_10 and GEOID_TRACT_20 columns.
    frame : pandas.DataFrame
        Rows keyed by GEOID_TRACT_10.
    rank : str
        Column of the joined frame by which the successor's row is chosen.

    Returns
    -------
    pandas.DataFrame
        One row per GEOID_TRACT_20, with the columns of both inputs.
    """
    return (relationship.merge(frame, on="GEOID_TRACT_10")
            .sort_values(rank, ascending=False)
            .drop_duplicates("GEOID_TRACT_20", keep="first"))
