"""
NFIP_UNIVERSES.PY — the one definition of what each universe is
============================================================================
Three universes are analysed (docs/decisions_sq1.md, D-K). They differ in two
places and nowhere else: the stage-00 occupancy selector, and a handful of the
26 stage-03 filters. Everything else — the in-force rule, the quality filters,
the ACS match, the FIAR construction — is identical, and that is what makes the
three comparable at all.

WHY THIS FILE EXISTS
--------------------
The alternative is an `if universe == ...` in stage 00 and another in stage 03,
which is two places that must agree about what `mobile_home` means. They would
not stay in agreement: stage 00's selector and stage 03's filter 18 are opposite
statements about the SAME field (`numberOfFloorsInInsuredBuilding = 5`), so an
edit to one that forgets the other produces an empty universe or a silently
wrong one. Here they are written next to each other and cannot drift.

D-K K5 requires the rule set to be recorded in the run manifest. `rule_set()`
returns it, so what the manifest records is the object the run used, not a
description of it.

WHAT THE UNIVERSES ARE
----------------------
  owner_sfh     the primary universe. IDENTICAL to what the pipeline did before
                this file existed — every predicate below is transcribed from
                `00_nfip_data_load.py:146-152` and
                `03_nfip_filters_applied.py:319-339`, and
                `tests/test_universe_filters.py` checks that transcription
                against the stages themselves.
  mobile_home   occupancyType 14, plus the legacy proxy (occupancyType 1 with
                the mobile-home floor code). FEMA's own wording for that floor
                code is "manufactured (mobile) home or travel trailer on
                foundation", so the universe INCLUDES travel trailers on a
                foundation and is labelled that way wherever it appears
                (author decision O4(b), 2026-08-25).
  rental_sfh    the same structures as owner_sfh, let to a tenant: the OWNER's
                policy on a rented single-family home.

THE THREE FILTERS THAT MOVE, AND WHY EACH ONE MOVES
---------------------------------------------------
filter 18 (`numberOfFloorsInInsuredBuilding != 5`)
    NOT APPLIED under mobile_home. It is the exact negation of half the
    universe's own selector: applying it would delete every legacy-coded mobile
    home and leave only the RR2.0 ones, still called `mobile_home`. The brief's
    draft said "retained (defines the universe)", which is true of the FIELD and
    false of the FILTER (author decision O1, 2026-08-25).

filter 20 (`primaryResidenceIndicator = true`)
    NOT APPLIED under rental_sfh. The dictionary is explicit that this is the
    primary residence OF THE INSURED; a let property is not the owner-insured's
    primary residence, so the filter would empty the universe rather than clean
    it (author decision O3).

filter 24 (`rentalPropertyIndicator = false`)
    INVERTED under rental_sfh: it is what defines that universe.

filter 25 (`tenantIndicator = false`) stays applied everywhere, including
    rental_sfh, and that is not redundant beside 24: 24 is about the PROPERTY
    (is it let), 25 is about the POLICYHOLDER (is the insured the tenant rather
    than the owner). A tenant's own contents policy is D-K K4's national
    descriptive line and belongs to no universe (author decision O5).

filter 23 (`buildingDescriptionCode`)
    admits 18 and 19 additionally under mobile_home, so that the filter agrees
    with the stage-00 selector instead of cutting a second, narrower universe
    out of it.

    MEASURED, and worth citing: inside the mobile_home structural universe in
    force at 2024-12-31 on the 2026-08-25 extract (n = 55,192), the code is
    **NULL for 50.27 % (27,747) and 1 = "Main House" for 49.33 % (27,227)**;
    exactly **2** records carry 18 (Manufactured Home) and **0** carry 19
    (Travel Trailer). So `buildingDescriptionCode` neither confirms nor
    contradicts the mobile-home identification: the dictionary defines it as
    "the description of the USE of the insured building", and a lived-in
    manufactured home is coded by its use as the main house. **The universe
    rests on `occupancyType` and the floor code alone.** Admitting 18 and 19
    therefore changes nothing today (both option (a) and option (b) of the
    2026-08-25 gate admit the same 54,976 records); it is there so that an
    extract in which FEMA does populate the field is not silently cut. What
    filter 23 does remove from this universe is 216 records (0.39 %) carrying
    codes 8, 2, 13, 12, 5, 11 and 6.

TWO CONVENTIONS THE ATTRITION TABLE DEPENDS ON
----------------------------------------------
Both are properties of `explore_filter_clauses()`, which is the primitive the
WHERE of the join AND stage 03's per-filter breakdown are built from. They were
written separately once, and both ways they could disagree bit.

**Absent, not zero.** A filter a universe does not apply is OMITTED from the
clause list rather than present with a vacuously true predicate. A filter that
appears in an attrition table with `removed = 0` says "applied, removed
nothing"; a filter that never ran must not make that claim. So `mobile_home`
reports thirteen filters and no row for 18, and `rental_sfh` reports thirteen
and no row for 20.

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
Every universe admits `buildingDescriptionCode = 0`, which the production filter
accepts and the OpenFEMA dictionary does not list (its values run 01..20). It is
kept because removing it would move `owner_sfh`, and `owner_sfh` must not move.
Parked for measurement before the results chapter
(docs/sq2_parked_items.md, 2026-08-25).
"""

from __future__ import annotations

from typing import Any

#: The floor code FEMA used as the pre-RR2.0 mobile-home proxy. Verbatim from
#: the dictionary: "Manufactured (mobile) home or travel trailer on foundation".
MOBILE_HOME_FLOOR_CODE: int = 5

#: `buildingDescriptionCode` values filter 23 admits in every universe.
#: 1 = Main House, 20 = Townhouse/Rowhouse, 0 = undocumented (see the docstring).
BASE_BUILDING_DESCRIPTION_CODES: tuple[int, ...] = (1, 20, 0)
#: Additionally admitted under mobile_home. 18 = Manufactured (Mobile) Home,
#: 19 = Travel Trailer — the two halves of what the floor code names.
MOBILE_HOME_BUILDING_DESCRIPTION_CODES: tuple[int, ...] = (18, 19)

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
    if universe == "mobile_home":
        return f"occupancyType = 14 OR {proxy}"
    if universe == "rental_sfh":
        # same structures as owner_sfh; the tenure difference is filter 24
        return f"occupancyType IN (1, 11)\n      AND NOT {proxy}"
    raise ValueError(f"unknown universe {universe!r}")


def _building_description_codes(universe: str) -> tuple[int, ...]:
    if universe == "mobile_home":
        return BASE_BUILDING_DESCRIPTION_CODES + MOBILE_HOME_BUILDING_DESCRIPTION_CODES
    return BASE_BUILDING_DESCRIPTION_CODES


def occupancy_predicate(universe: str) -> str:
    """Stage 00's occupancy pre-filter for *universe*."""
    return _occupancy_sql(universe)


def explore_filter_clauses(universe: str,
                           alias: str = "r") -> list[tuple[str, str]]:
    """Filters 13-26 for *universe*, as `(filter_id, sql_clause)` in order.

    The clause list is the primitive, and both consumers are built from it: the
    WHERE of the join (`explore_filter_sql`) and stage 03's per-filter attrition
    breakdown. That is deliberate. When the two were written separately, the
    breakdown enumerated `owner_sfh`'s filters whatever universe was running,
    and — the EQ22-004 finding — it treated a NULL flag as "not removed" while
    the applied conjunction removes it, so the per-filter numbers did not add up
    to the number of rows the filter actually kept.

    A filter that a universe does not apply is ABSENT from the list rather than
    present-and-true, so a caller cannot accidentally report attrition for a
    filter that never ran.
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
    # 18 — the negation of half of mobile_home's own selector
    if universe != "mobile_home":
        out.append(("18",
                    f"({p}numberOfFloorsInInsuredBuilding != "
                    f"{MOBILE_HOME_FLOOR_CODE}"
                    f" OR {p}numberOfFloorsInInsuredBuilding IS NULL)"))
    out.append(("19", f"{p}policyTermIndicator = 1"))
    # 20 — "primary residence OF THE INSURED"; a let property is not one
    if universe != "rental_sfh":
        out.append(("20", f"{p}primaryResidenceIndicator = true"))
    out += [
        ("21", f"{p}regularEmergencyProgramIndicator = 'R'"),
        ("22", f"{p}smallBusinessIndicatorBuilding = false"),
        ("23", f"({p}buildingDescriptionCode IN ({codes})"
               f" OR {p}buildingDescriptionCode IS NULL)"),
        # 24 — what defines rental_sfh
        ("24", f"{p}rentalPropertyIndicator = "
               f"{'true' if universe == 'rental_sfh' else 'false'}"),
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
    """The universe's rule set, for the run manifest (D-K K5).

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


UNIVERSES: tuple[str, ...] = ("owner_sfh", "mobile_home", "rental_sfh")

#: What each universe is called wherever it appears. `mobile_home` names the
#: travel-trailer inclusion because the stage-00 selector admits them and a
#: reader must not have to find that out from the code (author decision O4(b)).
UNIVERSE_LABELS: dict[str, str] = {
    "owner_sfh": "owner-occupied single-family homes",
    "mobile_home": ("manufactured homes, including travel trailers on a "
                    "foundation"),
    "rental_sfh": "rented single-family homes (the owner's policy)",
}

#: Filters the universe does NOT apply, with the reason, for the manifest.
FILTERS_NOT_APPLIED: dict[str, dict[str, str]] = {
    "owner_sfh": {},
    "mobile_home": {
        "18": ("numberOfFloorsInInsuredBuilding != 5 is the negation of half of "
               "this universe's own selector; applying it would delete every "
               "legacy-coded mobile home"),
    },
    "rental_sfh": {
        "20": ("primaryResidenceIndicator is the primary residence OF THE "
               "INSURED; a let property is not the owner-insured's primary "
               "residence, so the filter would empty the universe"),
    },
}

#: Filters the universe applies with the opposite sense.
FILTERS_INVERTED: dict[str, dict[str, str]] = {
    "owner_sfh": {},
    "mobile_home": {},
    "rental_sfh": {
        "24": "rentalPropertyIndicator = true is what defines this universe",
    },
}
