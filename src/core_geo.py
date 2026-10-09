"""core_geo.py - Census geography: Connecticut GEOIDs, tract vintages, GEOID keys

PURPOSE   Answers the geography questions every tract join depends on, each
          independent of the others: the one legacy-to-planning-region rename
          of Connecticut tract GEOIDs, the shape of each 2010 tract's
          relationship to the 2020 tracts, and the spelling of a GEOID key and
          the joins on it. Pure geography: nothing here knows what a policy, a
          premium, an income or a counting unit is. Used by 07, 07b, 09b, 09c,
          10_SQ2_indicators, 10_SQ2_threshold, 11, 11b, 13 and sq2_core.
INPUTS    none (library). Reads only when called, from paths the caller
          passes: tab20_tract20_tract10_natl.txt and
          acs22_cousub22_tract22_st09.txt (Census downloads in data/raw/).
OUTPUTS   1 Connecticut  ct_tract_map, build_ct_tract_map, harmonize_ct_tracts,
                         format_ct_report, ct_water_tract_geoids,
                         CT_RELATIONSHIP_FILENAME, CT_LEGACY_COUNTY_FIPS,
                         CT_PLANNING_REGION_FIPS, CT_STATE_FIPS,
                         CT_EXPECTED_TRACT_PAIRS, CT_HARMONISATION_METHOD
          2 topology     classify_vintage_topology, TOPOLOGY_*,
                         VINTAGE_TOPOLOGIES, EXACT_PARTITION_TOPOLOGIES,
                         EXHAUSTION_ABS_M2, EXHAUSTION_REL
          3 GEOID keys   GEOID_WIDTH, geoid, geoids, parent_geoid, join_tracts,
                         successor_rescue
CONTENTS  1 CONNECTICUT IDENTIFIER HARMONISATION   ct_water_tract_geoids
          2 TRACT-VINTAGE TOPOLOGY 2010 -> 2020     _load_relationship
          3 GEOID KEYS AND TRACT JOINS              geoid
CONTRACT  Core layer: see core_io's LAYERING RULE. Importing this module prints
          nothing, reads or writes no data file, runs no subprocess and mutates
          no global state; the CT mapping is built on the first CALL and cached
          per (crosswalk_path, ct_relationship_path) pair. Tests monkeypatch
          ct_tract_map (test_fiar_response, test_sq2_ct_harmonisation), so
          harmonize_ct_tracts reads it through the module global.
REGISTER  C20; C22 (CL-3.5); D-SQ4-CT (archive)
"""

from __future__ import annotations

from typing import Any

# ===========================================================================
# 1  CONNECTICUT IDENTIFIER HARMONISATION
# ===========================================================================
# WHAT THIS IS FOR. The U.S. Census Bureau replaced Connecticut's eight counties
# with nine Councils of Governments / Planning Regions as the county-equivalent
# geography, effective with the 2022 vintage. Tract GEOIDs are
# `state + county-equivalent + tract`, so every Connecticut tract identifier
# changed: `09001`-`09015` became `09110`-`09190`.
#
# The project's inputs sit on BOTH sides of that change:
#
#     ACS extracts (06)                  -> 2022-vintage planning-region GEOIDs
#     FEMA NRI artefact (08)             -> 2022-vintage planning-region GEOIDs
#     NFIP policy records (03)           -> legacy county-based GEOIDs
#     Census 2020<->2010 crosswalk       -> legacy county-based GEOIDs
#
# so any NFIP-to-ACS or NFIP-to-NRI tract join fails for all of Connecticut. This
# section holds the ONE mapping that closes that gap, and every stage that joins
# NFIP tract keys to ACS or NRI calls it (07, 07b, 09b, 09c, 10_SQ2_indicators,
# 11, 11b, and sq2_core's outcome aggregation). Two copies of a geography rule is
# how two paths would come to disagree about which tracts exist.
#
# WHY THIS IS A RENAME AND NOT A CROSSWALK. Nothing here allocates, weights,
# imputes, splits or aggregates. The mapping is a BIJECTION on the 879 non-water
# Connecticut tracts, and it is *forced* rather than chosen:
#
#   (i)  the official 2020 CT tract universe and the official 2022 CT tract
#        universe have IDENTICAL sets of six-digit tract codes;
#   (ii) within each universe every non-99xx tract code occurs EXACTLY ONCE.
#
# Two finite sets with identical elements, each unique on both sides, admit exactly
# one correspondence. There is no successor to select and no prefix rule to assume.
# Both conditions are ASSERTED in build_ct_tract_map() on every build, so the day
# an input file changes shape this raises instead of quietly mapping fewer tracts.
#
# WHAT THIS DELIBERATELY DOES NOT DO.
#   * It does not map the legacy COUNTY codes. It cannot: planning regions are
#     built from towns, and towns cross the old county lines, so legacy Fairfield
#     County (09001) distributes across FOUR planning regions. A county-level
#     recode would be wrong. The mapping is tract-level and only tract-level.
#
#   * It does not touch the four legacy 99xx WATER tracts (09001990000,
#     09007990100, 09009990000, 09011990100). They are the only place where the
#     correspondence is not forced -- 09001990000 genuinely splits into
#     09120990000 + 09190990000, and the 9901 pair is a 2->2 re-partition -- and
#     resolving them would require an allocation rule. They carry no NFIP policy,
#     coverage or deductible in either analysis year, so excluding them costs
#     nothing and asserting they carry nothing is cheaper than assuming it.
#     ct_water_tract_geoids() exposes them so callers can assert that.
#
#   * It does not allocate across the 2010->2020 tract vintage. 07
#     (rescue_vintage_tracts), 07b (the merged tract units) and
#     10_SQ2_indicators (crosswalk_harmonize, level inputs) own that; section 2
#     only classifies the topology, and section 3 carries rows to successors by a
#     caller's ranking rule.
#
#   * It does not know what a policy, a premium or a FIAR ratio is.
#
# SOURCES. Both files are official U.S. Census Bureau products.
#
#   tab20_tract20_tract10_natl.txt
#       Census 2020-to-2010 national tract relationship file, the tract-vintage
#       crosswalk input of the stages that join NFIP to ACS/NRI. Its 2020 columns
#       carry Connecticut under the LEGACY county codes together with each
#       tract's TIGER-published land and water area.
#
#   acs22_cousub22_tract22_st09.txt
#       Census 2022 Connecticut relationship file, published FOR this
#       county-equivalent change:
#       https://www.census.gov/geographies/reference-files/time-series/geo/relationship-files.2022.html
#       Its tract columns carry the planning-region GEOIDs and the same TIGER area
#       attributes.
#
#   Background: ACS user note 2023-01, "Change to County-Equivalents in the State
#   of Connecticut for 2022 ACS"; "Final Change to County Equivalents in
#   Connecticut" (www2.census.gov/geo/pdfs/reference/ct_county_equiv_change.pdf).
#
# A direct old-tract-to-new-tract Census relationship file does NOT exist; the
# 2022 Connecticut collection contains seven files and none of them is one. That
# is why the correspondence is established from the two universes rather than read
# off a crosswalk, and why conditions (i) and (ii) are asserted rather than
# trusted.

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

# The Census 2022 Connecticut relationship file. A manual Census download, like
# NRI_Table_CensusTracts.csv; see SOURCES above for the URL.
CT_RELATIONSHIP_FILENAME: str = "acs22_cousub22_tract22_st09.txt"

# The number of non-water Connecticut census tracts the bijection must cover.
# Asserted, not assumed: a build that produces a different count raises, because
# a silent change here would silently change which tracts enter every national
# analysis. Verified against both official files.
CT_EXPECTED_TRACT_PAIRS: int = 879

# Human-readable provenance string, stamped into the harmonisation report so an
# artefact carries the method that produced its keys.
CT_HARMONISATION_METHOD: str = (
    "Connecticut legacy-county to planning-region tract GEOID rename, forced "
    "bijection over the official Census 2020 and 2022 tract universes "
    "(tab20_tract20_tract10_natl.txt x acs22_cousub22_tract22_st09.txt); "
    "no allocation, no weighting, no imputation"
)

# Cache keyed by the two source paths, so a caller that passes different files
# (a test fixture, say) never receives another caller's mapping.
_MAP_CACHE: dict[tuple[str, str], dict[str, str]] = {}


def ct_water_tract_geoids() -> frozenset[str]:
    """The four legacy Connecticut 99xx water tracts, which the mapping excludes.

    Callers that harmonise NFIP quantities should assert these carry nothing:
    they are the only tracts whose successor is not forced, and the exclusion is
    only harmless while they stay empty.
    """
    return frozenset({"09001990000", "09007990100", "09009990000", "09011990100"})


def _read_ct_universes(crosswalk_path: str, ct_relationship_path: str):
    """The two official CT tract universes, as (legacy, new) DataFrames.

    ONLY THE GEOID COLUMN IS READ from each file. The mapping is established
    from the two code sets and their uniqueness (see build_ct_tract_map), so the
    TIGER area attributes are not an input to it: they were the diagnostic's
    independent CORROBORATION, not a column this function would read and never
    use. Reading less also means a caller can hand in any file carrying the
    GEOID column -- which is what the crosswalk unit tests do.
    """
    import pandas as pd  # local: see IMPORT CONTRACT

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
    """The legacy-to-planning-region tract mapping, with its proof.

    Returns {legacy_fips11: new_fips11} over the 879 non-water Connecticut
    tracts. Raises ValueError if the forced-bijection conditions do not hold, so
    a changed input file fails loudly rather than mapping a subset.

    The five conditions checked here ARE the argument that this is a rename:

      1. every non-99xx tract code is unique within the 2020 universe;
      2. every non-99xx tract code is unique within the 2022 universe;
      3. the two code sets are identical;
      4. the result is a bijection (as many distinct targets as sources);
      5. every target sits in a planning region and every source in a legacy
         county, i.e. nothing maps to itself or across states.

    Conditions 1-3 are what makes the correspondence forced: given them, there
    is exactly one way to pair the two universes, so no choice is made and no
    assumption about the GEOID's structure is introduced. 4 and 5 then confirm
    the object that came out is the object that was intended.

    *crosswalk_path* is the Census 2020-2010 tract relationship file,
    *ct_relationship_path* the 2022 Connecticut relationship file; both are read
    through _read_ct_universes.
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

    # The pairing itself: each legacy GEOID to the single 2022 GEOID carrying the
    # same tract code. Conditions 1-3 above are what make that single.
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
    """build_ct_tract_map(), cached per source-file pair.

    The harmonising stages call this several times per run and the underlying
    files are ~18.7 MB and ~136 kB, so the cache is a runtime courtesy, not a
    correctness device: the builder is pure and returns the same mapping every
    time.

    *crosswalk_path* and *ct_relationship_path* as for build_ct_tract_map.
    Returns a copy of the cached {legacy_fips11: new_fips11}, so a caller cannot
    change the cache.
    """
    key = (str(crosswalk_path), str(ct_relationship_path))
    if key not in _MAP_CACHE:
        _MAP_CACHE[key] = build_ct_tract_map(*key)
    return dict(_MAP_CACHE[key])


def harmonize_ct_tracts(fips11, crosswalk_path: str, ct_relationship_path: str,
                        mapping: dict[str, str] | None = None):
    """Rename legacy Connecticut tract GEOIDs to their planning-region GEOIDs.

    *fips11* is a pandas Series of 11-digit tract GEOIDs. Every value outside
    Connecticut's legacy counties is returned UNCHANGED and untouched, so this
    is safe to apply to a national frame: 49 states and DC pass through
    bit-identically, which is what the regression tests pin.

    Returns (harmonised_series, report), where *report* carries the counts a
    caller should print and the method string an artefact should record:

        n_input                rows handed in
        n_ct_legacy            rows carrying a legacy CT county prefix
        n_ct_mapped            of those, renamed
        n_ct_unmapped          of those, left alone (water tracts, or a 2010-
                               vintage CT code that has no 2020 identity)
        unmapped_geoids        the unmapped ones, sorted -- a list, never a count
                               alone, because "a few didn't map" is not a finding
        n_non_ct               rows left untouched
        method                 CT_HARMONISATION_METHOD

    NOTHING IS AGGREGATED HERE. The operation is a value substitution on a key
    column: no row is created, no row is dropped, no numeric column is read. A
    caller that afterwards groups by the harmonised key is doing its own
    aggregation and owns that decision -- but for Connecticut it cannot collide,
    because the mapping is injective (asserted in build_ct_tract_map).
    """
    import pandas as pd  # local: see IMPORT CONTRACT

    if mapping is None:
        mapping = ct_tract_map(crosswalk_path, ct_relationship_path)

    s = pd.Series(fips11).astype(str)
    is_ct = s.str[:5].isin(CT_LEGACY_COUNTY_FIPS)
    mapped = s.where(~is_ct, s.map(mapping))
    # .map() yields NaN for a legacy CT GEOID that is not in the bijection --
    # the water tracts, and any 2010-vintage CT code. Those keep their original
    # value rather than becoming NaN: this function renames, it never deletes.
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
    """One console line for a harmonisation report, in the stages' house style.

    *report* is the dict harmonize_ct_tracts returns (n_ct_legacy, n_ct_mapped,
    n_non_ct, n_ct_unmapped, unmapped_geoids); *context* names the caller in the
    label. Returns the line, with a second indented line listing up to six
    unrenamed GEOIDs when some are left; nothing is printed here."""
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
# WHY THIS EXISTS. Stage 07 reconstructs a retired 2010 tract's ACS income by
# summing its 2020 successors' B19001 bracket counts. That is EXACT when the
# successors partition the legacy tract and nothing else, and it is WRONG when a
# successor also contains another legacy tract: the sum then describes a larger
# geography than the tract it is attributed to. Measured on the live relationship
# file, the second case is the majority of retired tracts, and the over-counted
# geography reaches a median factor of about 1.5.
#
# The distinction is a property of the official Census relationship and of
# nothing else — not of the income, not of the sample, not of any result — so it
# is decided once, here, from the file, and every consumer reads the answer.
#
# STRICT BY DESIGN. Every relationship row counts toward the predecessor count,
# including rows whose AREALAND_PART is zero. A zero-land intersection is still
# an official statement that the two tracts meet, and treating it as absent
# would be a judgement about which official rows matter. A land-only reading
# reclassifies a further ~73 tracts per year as pure; it is a legitimate
# alternative and is NOT what this function implements. If it is ever wanted it
# belongs beside this function under its own name, never as a parameter that
# quietly changes what "pure" means.

TOPOLOGY_ONE_TO_ONE: str = "one_to_one"
TOPOLOGY_PURE_SPLIT: str = "pure_split"
TOPOLOGY_MERGE: str = "merge"
TOPOLOGY_MANY_TO_MANY: str = "many_to_many"
TOPOLOGY_UNMAPPED: str = "unmapped"

VINTAGE_TOPOLOGIES: tuple[str, ...] = (
    TOPOLOGY_ONE_TO_ONE, TOPOLOGY_PURE_SPLIT, TOPOLOGY_MERGE,
    TOPOLOGY_MANY_TO_MANY, TOPOLOGY_UNMAPPED,
)

# The two topologies for which summing WHOLE successors reconstructs the legacy
# tract exactly. Everything else would need an allocation rule, and this project
# does not have one.
EXACT_PARTITION_TOPOLOGIES: frozenset[str] = frozenset(
    {TOPOLOGY_ONE_TO_ONE, TOPOLOGY_PURE_SPLIT})

# Land-area exhaustion tolerance. The Census relationship rows partition the
# legacy tract exactly; this exists for float representation and for the
# published integers' own rounding, not as a tuning knob. Both forms must hold.
EXHAUSTION_ABS_M2: float = 1.0
EXHAUSTION_REL: float = 1e-9

_TOPOLOGY_CACHE: dict[str, pd.DataFrame] = {}   # noqa: F821


def _load_relationship(crosswalk_path: str):
    """The official 2020<->2010 tract relationship file, as a tidy frame.

    Hard-fails on a duplicated (2020, 2010) pair: the topology is a cardinality
    statement, and a duplicated row would inflate a predecessor count and silently
    turn a pure split into a many-to-many.
    """
    import pandas as pd  # local: see IMPORT CONTRACT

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
    # One legacy tract must state one land area. A second value would make
    # exhaustion untestable.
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

    Returns a DataFrame indexed by nothing, one row per legacy tract, with:

        legacy_fips11                   the retired 2010 GEOID
        vintage_topology                one of VINTAGE_TOPOLOGIES
        n_successors                    distinct 2020 successors
        max_predecessors_per_successor  the number that decides the topology
        successors                      comma-separated, harmonised
        exhausts_legacy_land            whether the parts sum to the whole
        is_exact_partition              topology in EXACT_PARTITION_TOPOLOGIES

    *ct_relationship_path*, when given, harmonises the 2020 successor GEOIDs
    through the Connecticut rename BEFORE they are returned, so a caller can use
    them to reach the ACS/NRI universe directly. It does not affect the topology
    itself: renaming an identifier changes no cardinality.

    THE CLASSIFICATION, and why each condition is there:

      one_to_one    exactly one successor, and that successor has exactly one
                    predecessor. Summing it reconstructs the legacy tract because
                    it IS the legacy tract.

      pure_split    two or more successors, every one of them with exactly one
                    predecessor, and their parts exhausting the legacy tract's
                    land. Summing them reconstructs the legacy tract because they
                    partition it: no gap (exhaustion) and no overlap with another
                    legacy tract (the predecessor condition).

      merge         one successor that has more than one predecessor. Its counts
                    describe the legacy tract PLUS at least one other, so summing
                    it over-attributes.

      many_to_many  two or more successors, at least one of which has more than
                    one predecessor. Same problem, distributed.

      unmapped      the legacy GEOID appears nowhere in the relationship file.

    Nothing here is a judgement call. Every branch is a cardinality read off the
    official file, plus one arithmetic identity.
    """
    import pandas as pd  # local: see IMPORT CONTRACT

    key = f"{crosswalk_path}||{ct_relationship_path or ''}"
    if key in _TOPOLOGY_CACHE:
        return _TOPOLOGY_CACHE[key].copy()

    rel = _load_relationship(crosswalk_path)
    if ct_relationship_path:
        rel["GEOID_TRACT_20"], _ = harmonize_ct_tracts(
            rel["GEOID_TRACT_20"], crosswalk_path, ct_relationship_path)

    # STRICT: every official relationship row counts, zero-land rows included.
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
# 3  GEOID KEYS AND TRACT JOINS  (CL-3.5)
# ===========================================================================
# The spelling of a Census key and the joins on it, in one place. 13_figures
# pads, slices and joins tract codes only through the functions below.
#
# NOTHING HERE HARMONISES. geoids() pads a code to its width and parent_geoid()
# cuts one to its parent level; neither renames a Connecticut tract nor maps a
# 2010 tract to 2020. The CT rename is harmonize_ct_tracts() above, and a join
# that needs it must call it first. successor_rescue() applies a caller's
# ranking rule to the Census 2010->2020 relationship rows it is handed; it does
# not classify topology (that is classify_vintage_topology's question).

#: Digits in a Census GEOID at each level.
GEOID_WIDTH: dict[str, int] = {"state": 2, "county": 5, "tract": 11}


def geoid(value, level: str) -> str:
    """One GEOID as a string zero-padded to the width of *level*.

    *value* is the code (int or str); *level* is "state", "county" or "tract"
    (GEOID_WIDTH: 2, 5 and 11 digits). Returns str(value) padded with leading
    zeros; a longer value is returned unchanged, never truncated."""
    return str(value).zfill(GEOID_WIDTH[level])


def geoids(values, level: str):
    """A Series of GEOIDs zero-padded to the width of *level*.

    Values already held as strings are padded as they are, so a missing value
    stays missing; any other dtype is converted with astype(str) first.
    """
    import pandas as pd  # local: see IMPORT CONTRACT

    s = pd.Series(values)
    if not pd.api.types.is_string_dtype(s):
        s = s.astype(str)
    return s.str.zfill(GEOID_WIDTH[level])


def parent_geoid(values, level: str):
    """The *level* prefix of already-padded GEOIDs: a str for a str, else a
    Series (a tract's county is its first five digits, its state the first
    two)."""
    import pandas as pd  # local: see IMPORT CONTRACT

    width = GEOID_WIDTH[level]
    if isinstance(values, str):
        return values[:width]
    return pd.Series(values).str[:width]


def join_tracts(left, right, on: str, how: str = "inner"):
    """Join two tract-level frames on their already-padded key column *on*.

    Both frames must carry the key in the same vintage and the same Connecticut
    coding; this function checks neither and changes neither.

    *left* and *right* are the two frames, *how* the pandas merge type
    (default "inner"). Returns the merged frame.
    """
    return left.merge(right, on=on, how=how)


def successor_rescue(relationship, frame, rank: str):
    """Carry 2010-keyed rows of *frame* onto their 2020 successor tracts.

    *relationship* holds padded GEOID_TRACT_10 / GEOID_TRACT_20 columns (the
    Census 2020-to-2010 tract relationship file); *frame* is keyed by
    GEOID_TRACT_10. Every relationship row is joined to *frame*, the result is
    sorted by *rank* descending, and each 2020 successor keeps its first row:
    where several 2010 tracts feed one successor, the one with the highest
    *rank* wins.

    Returns one row per 2020 successor (GEOID_TRACT_20), with the columns of
    *relationship* and *frame*.
    """
    return (relationship.merge(frame, on="GEOID_TRACT_10")
            .sort_values(rank, ascending=False)
            .drop_duplicates("GEOID_TRACT_20", keep="first"))
