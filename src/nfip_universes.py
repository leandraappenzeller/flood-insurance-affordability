"""
NFIP_UNIVERSES.PY — the one definition of the owner-occupied SFH sample
============================================================================
The analysis runs on one universe, `owner_sfh`: owner-occupied single-family
homes. It is defined in two places of the pipeline and nowhere else: the
stage-00 occupancy selector and filters 13-26 of stage 03. The mobile_home and
rental_sfh universes of D-K were removed in CL-4.1 (docs/decisions_sq1.md).

WHY THIS FILE EXISTS
--------------------
Stage 00's selector and stage 03's filter 18 are opposite statements about the
SAME field (`numberOfFloorsInInsuredBuilding = 5`, the legacy mobile-home
proxy), so an edit to one that forgets the other produces a silently wrong
sample. Here they are written next to each other and cannot drift.

WHAT owner_sfh IS
-----------------
Every predicate below is transcribed from load_and_filter() in
00_nfip_data_load.py and apply_explore_filters() in 03_nfip_filters_applied.py
as of the frozen anchor, and `tests/test_universe_filters.py` checks that
transcription against the stages themselves.

TWO CONVENTIONS THE ATTRITION TABLE DEPENDS ON
----------------------------------------------
Both are properties of `explore_filter_clauses()`, which is the primitive the
WHERE of the join AND stage 03's per-filter breakdown are built from. They were
written separately once, and both ways they could disagree bit.

**Absent, not zero.** A filter a universe does not apply is OMITTED from the
clause list rather than present with a vacuously true predicate. A filter that
appears in an attrition table with `removed = 0` says "applied, removed
nothing"; a filter that never ran must not make that claim.

**NULL is a removal.** `failure_flag_sql()` marks a row removed with
`NOT COALESCE(<clause>, FALSE)`, not with `NOT <clause>`. In SQL a row survives
`WHERE a AND b` only when every clause is TRUE, so a clause evaluating to NULL
keeps the row out exactly as a FALSE one does. A breakdown flagging removal with
plain `NOT clause` misses every NULL and under-reports; the per-filter numbers
then fail to add up to the total, and the gap reads as a counting bug rather
than as the three-valued logic it is. This is issue EQ22-004, and stage 03 now
asserts that the breakdown and the applied conjunction end at the same row count.

THE UNDOCUMENTED ZERO
---------------------
owner_sfh admits `buildingDescriptionCode = 0`, which the production filter
accepts and the OpenFEMA dictionary does not list (its values run 01..20). It is
kept because removing it would move `owner_sfh`, and `owner_sfh` must not move.
Parked for measurement before the results chapter
(docs/sq2_parked_items.md).
"""

from __future__ import annotations

from typing import Any

#: The floor code FEMA used as the pre-RR2.0 mobile-home proxy. Verbatim from
#: the dictionary: "Manufactured (mobile) home or travel trailer on foundation".
MOBILE_HOME_FLOOR_CODE: int = 5

#: `buildingDescriptionCode` values filter 23 admits.
#: 1 = Main House, 20 = Townhouse/Rowhouse, 0 = undocumented (see the docstring).
BASE_BUILDING_DESCRIPTION_CODES: tuple[int, ...] = (1, 20, 0)

PRIMARY_UNIVERSE: str = "owner_sfh"


def _occupancy_sql(universe: str) -> str:
    """The stage-00 occupancy selector, as a SQL boolean expression.

    Unaliased, no leading WHERE, no trailing semicolon — the same contract as
    `07_acs_nfip_match.in_force_predicate()`, so the two compose.
    """
    proxy = (f"(occupancyType = 1 AND numberOfFloorsInInsuredBuilding = "
             f"{MOBILE_HOME_FLOOR_CODE})")
    if universe == "owner_sfh":
        return f"occupancyType IN (1, 11)\n      AND NOT {proxy}"
    raise ValueError(f"unknown universe {universe!r}")


def _building_description_codes(universe: str) -> tuple[int, ...]:
    return BASE_BUILDING_DESCRIPTION_CODES


def occupancy_predicate(universe: str) -> str:
    """Stage 00's occupancy pre-filter for *universe*."""
    return _occupancy_sql(universe)


def explore_filter_clauses(universe: str,
                           alias: str = "r") -> list[tuple[str, str]]:
    """Filters 13-26 for *universe*, as `(filter_id, sql_clause)` in order.

    The clause list is the primitive, and both consumers are built from it: the
    WHERE of the join (`explore_filter_sql`) and stage 03's per-filter attrition
    breakdown. That is deliberate. When the two were written separately — the
    EQ22-004 finding — the breakdown treated a NULL flag as "not removed" while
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
    """Filters 13-26 for *universe*, as the SQL stage 03 joins on."""
    return "\n          AND ".join(
        clause for _, clause in explore_filter_clauses(universe, alias))


def failure_flag_sql(clause: str) -> str:
    """`True` exactly for a row the applied conjunction REMOVES.

    EQ22-004. In SQL a row survives `WHERE a AND b` only when every clause is
    TRUE; a clause that is NULL keeps the row out just as a FALSE one does.
    A breakdown that flags removal with plain `NOT clause` therefore misses
    every NULL and reports fewer removals than the filter performed — the
    per-filter numbers then do not reconcile with the total, and the gap looks
    like a counting bug rather than the three-valued logic it is.

    `NOT COALESCE(<clause>, FALSE)` is the applied semantics exactly: NULL
    collapses to "not true", i.e. removed.
    """
    return f"NOT COALESCE({clause}, FALSE)"


def rule_set(universe: str) -> dict[str, Any]:
    """The universe's rule set as data (D-K K5); no stage writes it into a
    run manifest yet.

    Returned as data rather than prose so the manifest records what the run
    actually used.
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


UNIVERSES: tuple[str, ...] = ("owner_sfh",)

#: What the universe is called wherever it appears.
UNIVERSE_LABELS: dict[str, str] = {
    "owner_sfh": "owner-occupied single-family homes",
}

#: Filters the universe does NOT apply, with the reason, for the manifest.
FILTERS_NOT_APPLIED: dict[str, dict[str, str]] = {
    "owner_sfh": {},
}

#: Filters the universe applies with the opposite sense.
FILTERS_INVERTED: dict[str, dict[str, str]] = {
    "owner_sfh": {},
}
