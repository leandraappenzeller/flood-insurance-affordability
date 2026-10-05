"""test_universe_filters.py - owner_sfh is the stages' one universe definition

COVERS    nfip_universes.{_building_description_codes, explore_filter_clauses,
          explore_filter_sql, failure_flag_sql, occupancy_predicate, rule_set}
PINS      -
FIXTURES  -
DATA      synthetic only
REGISTER  CL-4.1; D-K; D3.5 (A-3)

D3.5 (2026-10-05, A-3): the clause-for-clause comparison of owner_sfh with
stages 00 and 03 as of commit 47a7d27 was deleted with its git-history reader
(an export without .git cannot run it). The stages read nfip_universes since,
so that comparison is a historical result; the text below is kept as written.

PURPOSE
-------
`src/nfip_universes.py` is the single definition of the owner-occupied SFH
sample (the mobile_home and rental_sfh universes were removed in CL-4.1). It has
one obligation that outranks every other:

    under `owner_sfh` it must produce EXACTLY the predicates the pipeline
    already applies — not equivalent ones, not tidier ones.

`owner_sfh` is the primary universe; its artefacts are frozen, compared against
baselines and about to be re-frozen. A predicate that is merely *equivalent*
would be fine in principle and a disaster in practice, because the way anyone
would notice is a regression test going red weeks later with no obvious cause.

So the owner_sfh clauses are compared **against the stage sources themselves**,
parsed out of `03_nfip_filters_applied.py` and `00_nfip_data_load.py`, rather
than against a copy pasted into this file. A copy would drift with the thing it
is supposed to be pinning.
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

import nfip_universes as U                                        # noqa: E402


def _norm(sql: str) -> str:
    """Whitespace-insensitive form; nothing else is normalised."""
    return " ".join(sql.split())


def _clauses(sql: str) -> list[str]:
    """The AND-separated clauses of a predicate, normalised."""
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
        """24 is about the PROPERTY, 25 about the POLICYHOLDER — not redundant."""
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
# 4. THE MANIFEST RECORD  (D-K K5)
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
# 4b. THE CLAUSE LIST AND THE FAILURE FLAG  (EQ22-004)
# =============================================================

class TestClauseList:
    """The WHERE and the per-filter breakdown are built from one list.

    Written separately, the two can disagree: a NULL flag counted as "not
    removed" while the conjunction removes it. That is a property of this
    list.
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
        """EQ22-004: `WHERE a` keeps a row only when `a` is TRUE, so NULL is a
        removal. `NOT clause` alone would miss every NULL."""
        flag = U.failure_flag_sql("r.agricultureStructureIndicator = false")
        assert flag == ("NOT COALESCE(r.agricultureStructureIndicator = false, "
                        "FALSE)")

    def test_the_flag_is_the_negation_of_the_clause_under_duckdb(self):
        """Checked against a real engine, not reasoned about: for TRUE, FALSE
        and NULL the flag must be the exact complement of what WHERE keeps."""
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
