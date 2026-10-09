"""nfip_universes.py - the NFIP sample definition: occupancy selector and filters 13-26

PURPOSE   Holds the one SQL definition of the analysed NFIP universe, owner_sfh
          (owner-occupied single-family homes): stage 00's occupancy
          pre-filter and stage 03's filters 13-26, written next to each other
          so the two cannot drift. 01 and 02 restate the selector literally
          for exploration and quality checks. One universe is defined; the
          universe parameter and the registry are kept (author ruling U4).
INPUTS    none (library).
OUTPUTS   1 codes      MOBILE_HOME_FLOOR_CODE, BASE_BUILDING_DESCRIPTION_CODES,
                       PRIMARY_UNIVERSE, DEDUCTIBLE_USD,
                       NFIP_MAX_BUILDING_COVERAGE_USD,
                       NFIP_MAX_CONTENTS_COVERAGE_USD
          2 SQL        occupancy_predicate, explore_filter_clauses,
                       explore_filter_sql, failure_flag_sql
          3 registry   UNIVERSES, UNIVERSE_LABELS, FILTERS_NOT_APPLIED,
                       FILTERS_INVERTED, rule_set
CONTENTS  1 FIELD CODES AND THE PRIMARY UNIVERSE   (constants)
          2 SQL PREDICATES AND FILTERS             _occupancy_sql
          3 THE UNIVERSE REGISTRY                  rule_set
CONTRACT  Imported by 00, 03 and 15. DEDUCTIBLE_USD is the project's one
          deductible code -> USD table (F-125): 02, 07b, 09c,
          10_SQ2_indicators, sq2_core and scripts/sq2_dii_diagnostic.py read
          it from here. The two coverage limits (D4.2) are read from here
          by 02, 03, 03b, 09, 10_SQ2_threshold and 11, each keeping its
          own int or float. tests/test_universe_filters.py pins the
          clauses; tests/test_nfip_v2_provenance_pull.py derives the stage-03
          field list from explore_filter_sql.
REGISTER  D-K; CL-4.1 (U1, U4); F-125; D4.2
"""

from __future__ import annotations

from typing import Any

# ---------------------------------------------------------------------------
# 1  FIELD CODES AND THE PRIMARY UNIVERSE
# ---------------------------------------------------------------------------
# WHY THIS FILE EXISTS. Stage 00's selector and stage 03's filter 18 are opposite
# statements about the SAME field (`numberOfFloorsInInsuredBuilding = 5`, the
# legacy mobile-home proxy), so an edit to one that forgets the other produces a
# silently wrong sample. Here they are written next to each other and cannot
# drift.

#: The floor code FEMA used as the pre-RR2.0 mobile-home proxy. Verbatim from
#: the dictionary: "Manufactured (mobile) home or travel trailer on foundation".
MOBILE_HOME_FLOOR_CODE: int = 5

#: `buildingDescriptionCode` values filter 23 admits.
#: 1 = Main House, 20 = Townhouse/Rowhouse, 0 = undocumented (below).
#
# THE UNDOCUMENTED ZERO. owner_sfh admits `buildingDescriptionCode = 0`, which the
# production filter accepts and the OpenFEMA dictionary does not list (its values
# run 01..20). It is kept because removing it would move `owner_sfh`, and
# `owner_sfh` must not move. MEASURED (D4.1, 2026-10-06, raw extract): 0 of
# 2,503,867 (2023) and 0 of 2,462,392 (2024) owner-SFH policies in force carry
# code 0, so admitting it changes no count (docs/sq2_parked_items.md, closure).
BASE_BUILDING_DESCRIPTION_CODES: tuple[int, ...] = (1, 20, 0)

PRIMARY_UNIVERSE: str = "owner_sfh"

#: The NFIP Regular Program coverage limits for a 1-4 family residential
#: building (44 CFR 61.6; 42 U.S.C. 4013): USD 250,000 building, set in 1994
#: and never indexed, and USD 100,000 contents. 03's filters 6 and 7 drop
#: policies above them; 02 checks against them; 03b, 09, 10_SQ2_threshold and
#: 11 measure the share at them. The one copy (D4.2): a reader that has
#: always held a float converts at its own site, so no printed or written
#: value moved when the six copies were merged.
NFIP_MAX_BUILDING_COVERAGE_USD: int = 250_000
NFIP_MAX_CONTENTS_COVERAGE_USD: int = 100_000

# Deductible-code -> USD schedule, for building and contents codes alike: the
# project's ONE copy (F-125, CL-4.12; moved verbatim from sq2_core, which took it
# verbatim from the two former inline maps of 02_nfip_quality_check.py). Code
# 'H' (Group Flood only, $200) is excluded upstream by 03_nfip_filters_applied.py's
# Filter 8 and is verified absent from nfip_sfh_analysis.parquet (2026-06-22
# check: 9 distinct codes present, 'H' not among them) -- kept for parity with
# the FEMA code list, never matched by a query built from this map.
DEDUCTIBLE_USD: dict[str, float] = {
    "0": 500, "1": 1_000, "2": 2_000, "3": 3_000, "4": 4_000,
    "5": 5_000, "9": 750, "A": 10_000, "B": 15_000, "C": 20_000,
    "D": 25_000, "E": 50_000, "F": 1_250, "G": 1_500, "H": 200,
}


# ---------------------------------------------------------------------------
# 2  SQL PREDICATES AND FILTERS
# ---------------------------------------------------------------------------
# WHAT owner_sfh IS. Stages 00 and 03 read these predicates.
# tests/test_universe_filters.py pins them to the literals those stages carried
# at anchor 47a7d27 (load_and_filter() in 00_nfip_data_load.py,
# apply_explore_filters() in 03_nfip_filters_applied.py).
#
# TWO CONVENTIONS THE ATTRITION TABLE DEPENDS ON. Both are properties of
# `explore_filter_clauses()`, which is the primitive the WHERE of the join AND
# stage 03's per-filter breakdown are built from.
#
# **Absent, not zero.** A filter a universe does not apply is OMITTED from the
# clause list rather than present with a vacuously true predicate. A filter that
# appears in an attrition table with `removed = 0` says "applied, removed
# nothing"; a filter that never ran must not make that claim.
#
# **NULL is a removal.** `failure_flag_sql()` marks a row removed with
# `NOT COALESCE(<clause>, FALSE)`, not with `NOT <clause>`. In SQL a row survives
# `WHERE a AND b` only when every clause is TRUE, so a clause evaluating to NULL
# keeps the row out exactly as a FALSE one does. A breakdown flagging removal with
# plain `NOT clause` misses every NULL and under-reports; the per-filter numbers
# then fail to add up to the total, and the gap reads as a counting bug rather
# than as the three-valued logic it is. Stage 03 asserts that the breakdown and
# the applied conjunction end at the same row count.


def _occupancy_sql(universe: str) -> str:
    """The stage-00 occupancy selector, as a SQL boolean expression.

    Unaliased, no leading WHERE, no trailing semicolon — the same contract as
    `07_acs_nfip_match.in_force_predicate()`, so the two can compose.
    """
    proxy = (f"(occupancyType = 1 AND numberOfFloorsInInsuredBuilding = "
             f"{MOBILE_HOME_FLOOR_CODE})")
    if universe == "owner_sfh":
        return f"occupancyType IN (1, 11)\n      AND NOT {proxy}"
    raise ValueError(f"unknown universe {universe!r}")


def _building_description_codes(universe: str) -> tuple[int, ...]:
    return BASE_BUILDING_DESCRIPTION_CODES


def occupancy_predicate(universe: str) -> str:
    """Stage 00's occupancy pre-filter for *universe*, as a SQL boolean expression.

    *universe* is one of UNIVERSES (since CL-4.1 only the owner-occupied SFH
    universe is run); returns the WHERE-clause fragment 00 applies before writing
    nfip_sfh_primary.parquet. An unknown universe raises in _occupancy_sql."""
    return _occupancy_sql(universe)


def explore_filter_clauses(universe: str,
                           alias: str = "r") -> list[tuple[str, str]]:
    """Filters 13-26 for *universe*, as `(filter_id, sql_clause)` in order.

    The clause list is the primitive, and both consumers are built from it: the
    WHERE of the join (`explore_filter_sql`) and stage 03's per-filter attrition
    breakdown. That is deliberate. When the two were written separately, the
    breakdown treated a NULL flag as "not removed" while
    the applied conjunction removes it, so the per-filter numbers did not add up
    to the number of rows the filter actually kept.
    """
    if universe not in UNIVERSES:
        raise ValueError(f"unknown universe {universe!r}")
    p = f"{alias}." if alias else ""
    codes = ", ".join(str(c) for c in _building_description_codes(universe))

    out: list[tuple[str, str]] = [
        ("13", f"{p}agricultureStructureIndicator = false"),
        ("14", f"{p}condominiumCoverageTypeCode = 'N'"),
        ("15", f"{p}construction = false"),
        ("16", f"{p}houseOfWorshipIndicator = false"),
        ("17", f"{p}nonProfitIndicator = false"),
    ]
    # 18 — excludes the legacy mobile-home proxy
    out.append(("18",
                f"({p}numberOfFloorsInInsuredBuilding != "
                f"{MOBILE_HOME_FLOOR_CODE}"
                f" OR {p}numberOfFloorsInInsuredBuilding IS NULL)"))
    out.append(("19", f"{p}policyTermIndicator = 1"))
    out.append(("20", f"{p}primaryResidenceIndicator = true"))
    out += [
        ("21", f"{p}regularEmergencyProgramIndicator = 'R'"),
        ("22", f"{p}smallBusinessIndicatorBuilding = false"),
        ("23", f"({p}buildingDescriptionCode IN ({codes})"
               f" OR {p}buildingDescriptionCode IS NULL)"),
        ("24", f"{p}rentalPropertyIndicator = false"),
        ("25", f"{p}tenantIndicator = false"),
        ("26", f"{p}stateOwnedIndicator = false"),
    ]
    return out


def explore_filter_sql(universe: str, alias: str = "r") -> str:
    """Filters 13-26 for *universe*, as the SQL stage 03 joins on.

    *universe* selects the rule set, *alias* the table alias the clauses are
    written against (default "r", the raw extract in 03's join). Returns the
    clauses of explore_filter_clauses joined with AND, one per line."""
    return "\n          AND ".join(
        clause for _, clause in explore_filter_clauses(universe, alias))


def failure_flag_sql(clause: str) -> str:
    """`True` exactly for a row the applied conjunction REMOVES.

    In SQL a row survives `WHERE a AND b` only when every clause is
    TRUE; a clause that is NULL keeps the row out just as a FALSE one does.
    A breakdown that flags removal with plain `NOT clause` therefore misses
    every NULL and reports fewer removals than the filter performed — the
    per-filter numbers then do not reconcile with the total, and the gap looks
    like a counting bug rather than the three-valued logic it is.

    `NOT COALESCE(<clause>, FALSE)` is the applied semantics exactly: NULL
    collapses to "not true", i.e. removed.
    """
    return f"NOT COALESCE({clause}, FALSE)"


# ---------------------------------------------------------------------------
# 3  THE UNIVERSE REGISTRY
# ---------------------------------------------------------------------------
UNIVERSES: tuple[str, ...] = ("owner_sfh",)

#: The universe's label, read by rule_set().
UNIVERSE_LABELS: dict[str, str] = {
    "owner_sfh": "owner-occupied single-family homes",
}

#: Filters the universe does NOT apply, with the reason (none for owner_sfh).
FILTERS_NOT_APPLIED: dict[str, dict[str, str]] = {
    "owner_sfh": {},
}

#: Filters the universe applies with the opposite sense.
FILTERS_INVERTED: dict[str, dict[str, str]] = {
    "owner_sfh": {},
}


def rule_set(universe: str) -> dict[str, Any]:
    """The universe's rule set as data. No production reader: kept by author
    ruling U4 (CL-4.1) and read by tests/test_universe_filters.py.

    *universe* is one of UNIVERSES (ValueError otherwise). Returns {universe,
    label, occupancy_predicate, explore_filters_13_26,
    building_description_codes_admitted, filters_not_applied, filters_inverted,
    is_primary_universe, decision}.
    """
    if universe not in UNIVERSES:
        raise ValueError(f"unknown universe {universe!r}")
    return {
        "universe": universe,
        "label": UNIVERSE_LABELS[universe],
        "occupancy_predicate": occupancy_predicate(universe),
        "explore_filters_13_26": explore_filter_sql(universe),
        "building_description_codes_admitted":
            list(_building_description_codes(universe)) + ["NULL"],
        "filters_not_applied": FILTERS_NOT_APPLIED[universe],
        "filters_inverted": FILTERS_INVERTED[universe],
        "is_primary_universe": universe == PRIMARY_UNIVERSE,
        "decision": "docs/decisions_sq1.md, D-K",
    }
