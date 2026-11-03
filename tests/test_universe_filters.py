"""Tests for the owner_sfh universe definition in nfip_universes.

src/lib/nfip_universes.py defines the owner-occupied SFH sample that the
stages filter on. The tests pin that owner_sfh is the primary universe and
moves no filter, that the defining filters and building description codes
are present, that the rule-set record names its decision, and that the
WHERE clause and the per-filter failure flags come from one clause list.

Notes
-----
Synthetic data only; one test runs SQL under duckdb and is skipped
without it.
"""

from __future__ import annotations

import os
import re
import sys

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO_ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import nfip_universes as U  # noqa: E402


def _norm(sql: str) -> str:
    """Collapse whitespace in an SQL string; nothing else is normalised."""
    return " ".join(sql.split())


def _clauses(sql: str) -> list[str]:
    """Split a predicate into its top-level AND clauses."""
    return [_norm(c) for c in re.split(r"\bAND\b(?![^()]*\))", sql) if c.strip()]


# =============================================================
# 1. owner_sfh IS THE PRIMARY UNIVERSE AND MOVES NO FILTER
# =============================================================

class TestOwnerSfhIsPrimary:

    def test_owner_sfh_moves_no_filter_at_all(self):
        assert U.FILTERS_NOT_APPLIED["owner_sfh"] == {}
        assert U.FILTERS_INVERTED["owner_sfh"] == {}

    def test_owner_sfh_is_declared_the_primary_universe(self):
        assert U.PRIMARY_UNIVERSE == "owner_sfh"
        assert U.rule_set("owner_sfh")["is_primary_universe"] is True


# =============================================================
# 2. THE FILTERS THAT MUST BE PRESENT
# =============================================================

class TestOwnerSfhFilters:

    def test_filter_25_is_applied(self):
        """Filter 25 applies: 24 concerns the property, 25 the policyholder."""
        assert "tenantIndicator = false" in U.explore_filter_sql("owner_sfh")

    def test_the_defining_filters_are_present(self):
        universe = "owner_sfh"
        sql = U.explore_filter_sql(universe)
        for clause in ("agricultureStructureIndicator = false",
                       "condominiumCoverageTypeCode = 'N'",
                       "construction = false",
                       "houseOfWorshipIndicator = false",
                       "nonProfitIndicator = false",
                       "policyTermIndicator = 1",
                       "regularEmergencyProgramIndicator = 'R'",
                       "smallBusinessIndicatorBuilding = false",
                       "stateOwnedIndicator = false"):
            assert clause in sql, f"{universe} lost `{clause}`"


# =============================================================
# 3. buildingDescriptionCode
# =============================================================

class TestBuildingDescriptionCodes:

    def test_the_production_base_codes_are_admitted(self):
        """Including the undocumented 0: removing it would move owner_sfh."""
        codes = U._building_description_codes()
        for code in (1, 20, 0):
            assert code in codes

    def test_null_is_admitted(self):
        assert "buildingDescriptionCode IS NULL" in U.explore_filter_sql("owner_sfh")


# =============================================================
# 4. THE RULE-SET RECORD
# =============================================================

class TestRuleSet:

    def test_the_rule_set_names_its_decision(self):
        assert U.rule_set("owner_sfh")["decision"] == "docs/decisions_sq1.md, D-K"

    def test_owner_sfh_has_a_label(self):
        assert U.UNIVERSE_LABELS["owner_sfh"].strip()

    def test_an_unknown_universe_raises_in_each_function(self):
        for fn in (U.occupancy_predicate, U.explore_filter_sql, U.rule_set):
            with pytest.raises(ValueError, match="unknown universe"):
                fn("condo")

# =============================================================
# 4b. THE CLAUSE LIST AND THE FAILURE FLAG
# =============================================================

class TestClauseList:
    """Tests that the WHERE and the per-filter breakdown share one list.

    Written separately, the two can disagree: a NULL flag counted as "not
    removed" while the conjunction removes it.
    """

    def test_the_sql_is_exactly_the_clauses_joined(self):
        for universe in U.UNIVERSES:
            clauses = [c for _, c in U.explore_filter_clauses(universe)]
            assert _clauses(U.explore_filter_sql(universe)) == \
                [_norm(c) for c in clauses]

    def test_owner_sfh_lists_all_fourteen(self):
        ids = [f for f, _ in U.explore_filter_clauses("owner_sfh")]
        assert ids == [str(n) for n in range(13, 27)]

    def test_the_alias_reaches_every_clause(self):
        for _, clause in U.explore_filter_clauses("owner_sfh", alias="x"):
            assert "x." in clause
        for _, clause in U.explore_filter_clauses("owner_sfh", alias=""):
            assert "r." not in clause

    def test_an_unknown_universe_raises(self):
        with pytest.raises(ValueError, match="unknown universe"):
            U.explore_filter_clauses("condo")


class TestFailureFlag:

    def test_the_flag_treats_null_as_removed(self):
        """Check that the flag counts NULL as removed.

        `WHERE a` keeps a row only when `a` is TRUE, so NULL is a removal;
        `NOT clause` alone would miss every NULL.
        """
        flag = U.failure_flag_sql("r.agricultureStructureIndicator = false")
        assert flag == ("NOT COALESCE(r.agricultureStructureIndicator = false, "
                        "FALSE)")

    def test_the_flag_is_the_negation_of_the_clause_under_duckdb(self):
        """Check under duckdb that the flag complements what WHERE keeps.

        The test covers TRUE, FALSE and NULL.
        """
        duckdb = pytest.importorskip("duckdb")
        con = duckdb.connect()
        con.execute("CREATE TABLE t(id INTEGER, a BOOLEAN)")
        con.execute("INSERT INTO t VALUES (1, true), (2, false), (3, NULL)")
        kept = {r[0] for r in con.execute(
            "SELECT id FROM t WHERE a = false").fetchall()}
        flagged = {r[0] for r in con.execute(
            f"SELECT id FROM t WHERE {U.failure_flag_sql('a = false')}"
        ).fetchall()}
        assert kept == {2}
        assert flagged == {1, 3}          # NULL is removed, and is flagged
        assert kept & flagged == set()
        assert kept | flagged == {1, 2, 3}
        con.close()
