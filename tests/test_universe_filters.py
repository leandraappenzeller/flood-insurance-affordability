"""Tests for the owner_sfh universe definition in nfip_universes.

src/nfip_universes.py defines the owner-occupied SFH sample that the
stages filter on. The tests pin that owner_sfh is the primary universe and
moves no filter, that the defining filters and building description codes
are present, that the manifest rule set records what the run uses, and
that the WHERE clause and the per-filter failure flags come from one
clause list.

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
    """Collapse whitespace in an SQL string; nothing else is normalised.

    Parameters
    ----------
    sql : str
        SQL text.

    Returns
    -------
    str
        The text with each whitespace run replaced by one space.
    """
    return " ".join(sql.split())


def _clauses(sql: str) -> list[str]:
    """Split a predicate into its top-level AND clauses.

    Parameters
    ----------
    sql : str
        SQL predicate; an AND inside parentheses does not split.

    Returns
    -------
    list of str
        The non-empty clauses, whitespace-normalised.
    """
    return [_norm(c) for c in re.split(r"\bAND\b(?![^()]*\))", sql) if c.strip()]


# =============================================================
# 1. owner_sfh IS THE PRIMARY UNIVERSE AND MOVES NO FILTER
# =============================================================

class TestOwnerSfhIsUnchanged:

    def test_owner_sfh_moves_no_filter_at_all(self):
        assert U.FILTERS_NOT_APPLIED["owner_sfh"] == {}
        assert U.FILTERS_INVERTED["owner_sfh"] == {}

    def test_owner_sfh_is_declared_the_primary_universe(self):
        assert U.PRIMARY_UNIVERSE == "owner_sfh"
        assert U.rule_set("owner_sfh")["is_primary_universe"] is True


# =============================================================
# 2. THE FILTERS THAT MUST BE PRESENT
# =============================================================

class TestOnlyTheDefiningFiltersDiffer:

    @pytest.mark.parametrize("universe", U.UNIVERSES)
    def test_filter_25_is_applied_everywhere(self, universe):
        """Filter 25 applies: 24 concerns the property, 25 the policyholder."""
        assert "tenantIndicator = false" in U.explore_filter_sql(universe)

    @pytest.mark.parametrize("universe", U.UNIVERSES)
    def test_the_untouched_filters_are_present_in_every_universe(self, universe):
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

    @pytest.mark.parametrize("universe", ["owner_sfh"])
    def test_the_other_universes_do_not_admit_18_or_19(self, universe):
        codes = U._building_description_codes(universe)
        assert 18 not in codes and 19 not in codes

    @pytest.mark.parametrize("universe", U.UNIVERSES)
    def test_every_universe_admits_the_production_base_codes(self, universe):
        """Including the undocumented 0: removing it would move owner_sfh."""
        codes = U._building_description_codes(universe)
        for code in (1, 20, 0):
            assert code in codes

    @pytest.mark.parametrize("universe", U.UNIVERSES)
    def test_null_is_admitted_everywhere(self, universe):
        assert "buildingDescriptionCode IS NULL" in U.explore_filter_sql(universe)


# =============================================================
# 4. THE MANIFEST RECORD
# =============================================================

class TestRuleSet:

    @pytest.mark.parametrize("universe", U.UNIVERSES)
    def test_the_rule_set_records_what_the_run_uses(self, universe):
        rs = U.rule_set(universe)
        assert rs["occupancy_predicate"] == U.occupancy_predicate(universe)
        assert rs["explore_filters_13_26"] == U.explore_filter_sql(universe)
        assert rs["decision"] == "docs/decisions_sq1.md, D-K"

    @pytest.mark.parametrize("universe", U.UNIVERSES)
    def test_every_universe_has_a_label(self, universe):
        assert U.UNIVERSE_LABELS[universe].strip()

    def test_an_unknown_universe_raises_everywhere(self):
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

    def test_the_ids_are_unique_and_ordered(self):
        for universe in U.UNIVERSES:
            ids = [f for f, _ in U.explore_filter_clauses(universe)]
            assert len(ids) == len(set(ids))
            assert ids == sorted(ids, key=int)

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

    @pytest.mark.parametrize("universe", U.UNIVERSES)
    def test_every_clause_of_every_universe_yields_a_flag(self, universe):
        for _, clause in U.explore_filter_clauses(universe):
            flag = U.failure_flag_sql(clause)
            assert flag.startswith("NOT COALESCE(")
            assert clause in flag
