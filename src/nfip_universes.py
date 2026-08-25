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


def explore_filter_sql(universe: str, alias: str = "r") -> str:
    """Filters 13-26 for *universe*, as the SQL stage 03 joins on.

    Built here rather than spelled out in stage 03 so that the per-universe
    differences live beside the stage-00 selector they have to agree with.
    """
    if universe not in UNIVERSES:
        raise ValueError(f"unknown universe {universe!r}")
    p = f"{alias}." if alias else ""
    codes = ", ".join(str(c) for c in _building_description_codes(universe))

    parts = [
        f"{p}agricultureStructureIndicator = false",
        f"{p}condominiumCoverageTypeCode = 'N'",
        f"{p}construction = false",
        f"{p}houseOfWorshipIndicator = false",
        f"{p}nonProfitIndicator = false",
    ]
    # 18 — the negation of half of mobile_home's own selector
    if universe != "mobile_home":
        parts.append(
            f"({p}numberOfFloorsInInsuredBuilding != {MOBILE_HOME_FLOOR_CODE}"
            f" OR {p}numberOfFloorsInInsuredBuilding IS NULL)")
    parts.append(f"{p}policyTermIndicator = 1")
    # 20 — "primary residence OF THE INSURED"; a let property is not one
    if universe != "rental_sfh":
        parts.append(f"{p}primaryResidenceIndicator = true")
    parts += [
        f"{p}regularEmergencyProgramIndicator = 'R'",
        f"{p}smallBusinessIndicatorBuilding = false",
        f"({p}buildingDescriptionCode IN ({codes})"
        f" OR {p}buildingDescriptionCode IS NULL)",
    ]
    # 24 — what defines rental_sfh
    parts.append(f"{p}rentalPropertyIndicator = "
                 f"{'true' if universe == 'rental_sfh' else 'false'}")
    parts += [
        f"{p}tenantIndicator = false",
        f"{p}stateOwnedIndicator = false",
    ]
    return "\n          AND ".join(parts)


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
