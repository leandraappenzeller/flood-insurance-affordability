"""Define the analysed NFIP sample: occupancy selector and filters 13-26.

The module holds the one SQL definition of the analysed NFIP universe,
owner_sfh (owner-occupied single-family homes): stage 00's occupancy
pre-filter and stage 03's filters 13-26. It also holds the project's
deductible-code table and the NFIP coverage limits. Stages 00 and 03
build the sample from it, and several later stages read its tables.

Notes
-----
Stage 00's selector and stage 03's filter 18 are opposite statements
about the same field (numberOfFloorsInInsuredBuilding = 5, the legacy
mobile-home proxy), so an edit to one that forgets the other would give a
wrong sample; here they sit next to each other. Only one universe is
defined, but the universe parameter and the registry are kept.
tests/test_universe_filters.py pins the clauses. Importing the module has
no side effects.
"""

from __future__ import annotations

from typing import Any

# ---------------------------------------------------------------------------
# 1  FIELD CODES AND THE PRIMARY UNIVERSE
# ---------------------------------------------------------------------------

#: The floor code FEMA used as the pre-RR2.0 mobile-home proxy. Verbatim from
#: the dictionary: "Manufactured (mobile) home or travel trailer on foundation".
MOBILE_HOME_FLOOR_CODE: int = 5

#: `buildingDescriptionCode` values filter 23 admits.
#: 1 = Main House, 20 = Townhouse/Rowhouse, 0 = undocumented (below).
#
# The OpenFEMA dictionary does not list code 0 (its values run 01..20), but
# the filter admits it so that owner_sfh stays unchanged. On the raw
# extract, 0 of 2,503,867 (2023) and 0 of 2,462,392 (2024) owner-SFH
# policies in force carry code 0, so admitting it changes no count.
BASE_BUILDING_DESCRIPTION_CODES: tuple[int, ...] = (1, 20, 0)

PRIMARY_UNIVERSE: str = "owner_sfh"

#: The NFIP Regular Program coverage limits for a 1-4 family residential
#: building (44 CFR 61.6; 42 U.S.C. 4013): USD 250,000 building, set in 1994
#: and never indexed, and USD 100,000 contents. 03's filters 6 and 7 drop
#: policies above them; 02 checks against them; 03b, 09, 10_SQ2_threshold and
#: 11 measure the share at them. A reader that needs a float converts at its
#: own site.
NFIP_MAX_BUILDING_COVERAGE_USD: int = 250_000
NFIP_MAX_CONTENTS_COVERAGE_USD: int = 100_000

# Deductible-code -> USD schedule, for building and contents codes alike;
# the project's one copy. Code 'H' (Group Flood only, $200) is excluded by
# 03_nfip_filters_applied.py's Filter 8 and is absent from
# nfip_sfh_analysis.parquet (9 distinct codes present); it is kept for parity
# with the FEMA code list.
DEDUCTIBLE_USD: dict[str, float] = {
    "0": 500, "1": 1_000, "2": 2_000, "3": 3_000, "4": 4_000,
    "5": 5_000, "9": 750, "A": 10_000, "B": 15_000, "C": 20_000,
    "D": 25_000, "E": 50_000, "F": 1_250, "G": 1_500, "H": 200,
}


# ---------------------------------------------------------------------------
# 2  SQL PREDICATES AND FILTERS
# ---------------------------------------------------------------------------
# Stages 00 (load_and_filter) and 03 (apply_explore_filters) read these
# predicates; tests/test_universe_filters.py pins them to those stages'
# literals.


def _occupancy_sql(universe: str) -> str:
    """Return the stage-00 occupancy selector as a SQL boolean expression.

    Parameters
    ----------
    universe : str
        Universe name; only "owner_sfh" is defined.

    Returns
    -------
    str
        Unaliased expression with no leading WHERE and no trailing
        semicolon, like 07_acs_nfip_match.in_force_predicate, so the two
        compose.

    Raises
    ------
    ValueError
        If `universe` is unknown.
    """
    proxy = (f"(occupancyType = 1 AND numberOfFloorsInInsuredBuilding = "
             f"{MOBILE_HOME_FLOOR_CODE})")
    if universe == "owner_sfh":
        return f"occupancyType IN (1, 11)\n      AND NOT {proxy}"
    raise ValueError(f"unknown universe {universe!r}")


def _building_description_codes(universe: str) -> tuple[int, ...]:
    """Return the buildingDescriptionCode values filter 23 admits.

    Parameters
    ----------
    universe : str
        Universe name; not used, since one code set serves the one
        universe.

    Returns
    -------
    tuple of int
        BASE_BUILDING_DESCRIPTION_CODES.
    """
    return BASE_BUILDING_DESCRIPTION_CODES


def occupancy_predicate(universe: str) -> str:
    """Return stage 00's occupancy pre-filter as a SQL boolean expression.

    Parameters
    ----------
    universe : str
        One of UNIVERSES; an unknown universe raises in _occupancy_sql.

    Returns
    -------
    str
        The WHERE-clause fragment 00 applies before writing
        nfip_sfh_primary.parquet.
    """
    return _occupancy_sql(universe)


def explore_filter_clauses(universe: str,
                           alias: str = "r") -> list[tuple[str, str]]:
    """Return filters 13-26 as (filter_id, sql_clause) pairs in order.

    Parameters
    ----------
    universe : str
        One of UNIVERSES.
    alias : str, default "r"
        Table alias the clauses are written against; no prefix when empty.

    Returns
    -------
    list of tuple of str
        One (filter_id, sql_clause) pair per applied filter.

    Raises
    ------
    ValueError
        If `universe` is unknown.

    Notes
    -----
    Both the WHERE of stage 03's join (`explore_filter_sql`) and its
    per-filter attrition breakdown are built from this list, so their
    counts reconcile. A filter a universe does not apply is omitted rather
    than given a vacuously true clause: in an attrition table, removed = 0
    means "applied, removed nothing", which a filter that never ran must
    not claim.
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
    """Return filters 13-26 as the SQL condition stage 03 joins on.

    Parameters
    ----------
    universe : str
        One of UNIVERSES.
    alias : str, default "r"
        Table alias of the clauses ("r" is the raw extract in 03's join).

    Returns
    -------
    str
        The clauses of `explore_filter_clauses` joined with AND, one per
        line.
    """
    return "\n          AND ".join(
        clause for _, clause in explore_filter_clauses(universe, alias))


def failure_flag_sql(clause: str) -> str:
    """Return a SQL flag that is true exactly for rows a clause removes.

    Parameters
    ----------
    clause : str
        One SQL clause, as from `explore_filter_clauses`.

    Returns
    -------
    str
        NOT COALESCE(<clause>, FALSE).

    Notes
    -----
    In SQL a row survives WHERE a AND b only when every clause is TRUE, so
    a NULL clause removes the row just as FALSE does. A flag written as
    plain NOT clause would miss every NULL, and the per-filter counts
    would not add up to the total. Stage 03 asserts that the breakdown and
    the applied conjunction end at the same row count.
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
    """Return a universe's rule set as data.

    No pipeline stage reads it; tests/test_universe_filters.py does.

    Parameters
    ----------
    universe : str
        One of UNIVERSES.

    Returns
    -------
    dict
        The keys universe, label, occupancy_predicate,
        explore_filters_13_26, building_description_codes_admitted,
        filters_not_applied, filters_inverted, is_primary_universe and
        decision.

    Raises
    ------
    ValueError
        If `universe` is unknown.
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
