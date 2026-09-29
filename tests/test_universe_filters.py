"""
TEST_UNIVERSE_FILTERS.PY — owner_sfh reproduces the pipeline's own predicates
============================================================================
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


#: THE COMMIT WHOSE ARTEFACTS ARE FROZEN.
#:
#: `47a7d27` is the state the SQ1 and SQ2 baselines, the ledger and the tracked
#: SQ3 tables were produced from, and the last commit at which stages 00 and 03
#: still spelled their predicates out as literals. `owner_sfh` must reproduce
#: THOSE predicates — reproducing the current working tree would only prove that
#: `nfip_universes` agrees with itself, since the stages now read from it.
#:
#: Named here rather than inlined so that the next re-freeze changes one line
#: and so that a reader can see what the hash is without reading the function.
ANCHOR: str = "47a7d2744679837bfd211a8ecf01f4bfba99a2c1"


class AnchorUnavailable(Exception):
    """The anchor commit's blob could not be read (shallow clone, gc'd object,
    git not installed). A reason to SKIP, never to error: the property under
    test is about this repository's history, and a checkout that does not carry
    that history cannot answer the question either way."""


def _read_anchor_blob(name: str) -> str:
    """`git show <ANCHOR>:src/<name>`, or raise AnchorUnavailable.

    Separated from the skipping wrapper so the failure path can be tested
    without a second checkout.
    """
    import subprocess
    try:
        out = subprocess.run(["git", "show", f"{ANCHOR}:src/{name}"],
                             cwd=REPO_ROOT, capture_output=True, text=True,
                             encoding="utf-8")
    except (OSError, ValueError) as exc:            # git absent, bad encoding
        raise AnchorUnavailable(f"could not run git: {exc}") from exc
    if out.returncode != 0:
        raise AnchorUnavailable(
            f"git show {ANCHOR[:7]}:src/{name} failed "
            f"(rc={out.returncode}): {(out.stderr or '').strip() or 'no stderr'}")
    if not out.stdout.strip():
        raise AnchorUnavailable(
            f"git show {ANCHOR[:7]}:src/{name} returned nothing")
    return out.stdout


def _anchor_source(name: str) -> str:
    """A stage's source as of the anchor; skips when the history is not here."""
    try:
        return _read_anchor_blob(name)
    except AnchorUnavailable as exc:
        pytest.skip(f"anchor {ANCHOR[:7]} not available: {exc}")


# =============================================================
# 1. owner_sfh REPRODUCES THE STAGES, CLAUSE FOR CLAUSE
# =============================================================

class TestOwnerSfhIsUnchanged:

    def test_the_explore_filter_clauses_match_stage_03(self):
        """Parsed out of 03's join AS OF THE ANCHOR, not copied here."""
        src = _anchor_source("03_nfip_filters_applied.py")
        block = src.split("JOIN read_parquet('{nfip_path}') r ON k.id = r.id", 1)[1]
        block = block.split('""")', 1)[0]
        block = block.split("WHERE", 1)[1]
        stage = set(_clauses(block.replace(
            "{MOBILE_HOME_FLOOR_CODE}", str(U.MOBILE_HOME_FLOOR_CODE))))
        generated = set(_clauses(U.explore_filter_sql("owner_sfh", alias="r")))
        assert generated == stage, (
            "owner_sfh no longer reproduces stage 03's filters.\n"
            f"  only in nfip_universes: {sorted(generated - stage)}\n"
            f"  only in stage 03      : {sorted(stage - generated)}")

    @staticmethod
    def _stage_00_occupancy() -> str:
        """Stage 00's occupancy pre-filter, parsed out of its own SQL.

        Comments are stripped BEFORE the whitespace is normalised. The other
        order collapses the newlines first, after which a single `--` swallows
        the rest of the (now one-line) predicate — which made an earlier version
        of this test compare against an empty string and pass for the wrong
        reason.
        """
        src = _anchor_source("00_nfip_data_load.py")
        block = src.split("WHERE occupancyType IN", 1)[1]
        block = block.split("-- PRE-FILTER 2", 1)[0]
        block = re.sub(r"--[^\n]*", "", "occupancyType IN " + block)
        return _norm(block.replace("{OCCUPANCY_TYPE_SQL}", "1, 11")
                          .replace("{MOBILE_HOME_FLOOR_CODE}",
                                   str(U.MOBILE_HOME_FLOOR_CODE)))

    def test_that_parse_found_something(self):
        """A parsing test that silently matches nothing proves nothing."""
        stage = self._stage_00_occupancy()
        assert "numberOfFloorsInInsuredBuilding" in stage
        assert len(_clauses(stage)) == 2

    def test_the_occupancy_predicate_matches_stage_00(self):
        stage = self._stage_00_occupancy()
        generated = _norm(U.occupancy_predicate("owner_sfh"))
        assert set(_clauses(generated)) == set(_clauses(stage)), (
            f"owner_sfh occupancy predicate drifted from stage 00.\n"
            f"  generated: {generated}\n  stage 00 : {stage}")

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


# =============================================================
# 5. THE ANCHOR LOOKUP FAILS BY SKIPPING, NEVER BY ERRORING
# =============================================================

class TestAnchorAvailability:
    """A checkout without this repository's history — a shallow clone, a
    gc'd object, a machine without git — cannot answer whether owner_sfh
    reproduces the anchor. That is a SKIP with the reason attached, not a red
    test: a red test there would report the checkout, not the code."""


    def test_an_unreachable_object_raises_anchor_unavailable(self, monkeypatch):
        monkeypatch.setattr(sys.modules[__name__], "ANCHOR", "0" * 40)
        with pytest.raises(AnchorUnavailable, match="failed"):
            _read_anchor_blob("00_nfip_data_load.py")

    def test_a_missing_path_at_the_anchor_raises_anchor_unavailable(self):
        with pytest.raises(AnchorUnavailable):
            _read_anchor_blob("no_such_stage_at_the_anchor.py")

    def test_git_being_absent_raises_anchor_unavailable(self, monkeypatch):
        import subprocess

        def _no_git(*a, **k):
            raise OSError("git not found")

        monkeypatch.setattr(subprocess, "run", _no_git)
        with pytest.raises(AnchorUnavailable, match="could not run git"):
            _read_anchor_blob("00_nfip_data_load.py")

    def test_the_wrapper_skips_rather_than_propagating(self, monkeypatch):
        monkeypatch.setattr(sys.modules[__name__], "ANCHOR", "0" * 40)
        with pytest.raises(pytest.skip.Exception) as exc:
            _anchor_source("00_nfip_data_load.py")
        assert "not available" in str(exc.value)
