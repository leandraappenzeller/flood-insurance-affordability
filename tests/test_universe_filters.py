"""
TEST_UNIVERSE_FILTERS.PY — the universes differ only where they are meant to
============================================================================
PURPOSE
-------
`src/nfip_universes.py` is the single definition of what each of the three
universes is (docs/decisions_sq1.md, D-K). It has one obligation that outranks
every other:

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

WHAT THE OTHER TWO ARE HELD TO
------------------------------
Exactly three filters move (18, 20, 24) plus the code list of 23. The tests
below assert that set is exactly right — nothing else differs — because "the
universes differ only in their defining filters" is the property that makes the
three comparable at all, and it is not visible by reading three long SQL strings
side by side.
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


#: The commit this brief started from. `owner_sfh` must reproduce what the
#: pipeline did THERE, which is what the frozen artefacts were built with.
ANCHOR = "47a7d2744679837bfd211a8ecf01f4bfba99a2c1"


def _stage_source(name: str) -> str:
    return open(os.path.join(SRC, name), encoding="utf-8").read()


def _anchor_source(name: str) -> str:
    """A stage's source AS OF THE ANCHOR.

    The stages now READ their predicates from `nfip_universes` instead of
    spelling them out, so comparing against the working tree would compare the
    module with itself. The anchor is the last commit at which the literals were
    still in the stages, and it is the state the frozen artefacts correspond to
    — so it is the only honest thing to pin against.
    """
    import subprocess
    out = subprocess.run(["git", "show", f"{ANCHOR}:src/{name}"],
                         cwd=REPO_ROOT, capture_output=True, text=True,
                         encoding="utf-8")
    if out.returncode != 0:
        pytest.skip(f"anchor {ANCHOR[:7]} not reachable: {out.stderr.strip()}")
    return out.stdout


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
        assert U.rule_set("mobile_home")["is_primary_universe"] is False


# =============================================================
# 2. EXACTLY THE INTENDED FILTERS MOVE
# =============================================================

class TestOnlyTheDefiningFiltersDiffer:

    @pytest.mark.parametrize("universe", ["mobile_home", "rental_sfh"])
    def test_the_difference_is_confined_to_the_declared_filters(self, universe):
        base = set(_clauses(U.explore_filter_sql("owner_sfh")))
        other = set(_clauses(U.explore_filter_sql(universe)))
        moved = (base ^ other)
        fields = {
            "mobile_home": {"numberOfFloorsInInsuredBuilding",
                            "buildingDescriptionCode"},
            "rental_sfh": {"primaryResidenceIndicator",
                           "rentalPropertyIndicator"},
        }[universe]
        for clause in moved:
            assert any(f in clause for f in fields), (
                f"{universe} differs from owner_sfh in a clause that is not one "
                f"of its defining filters: {clause}")

    def test_mobile_home_does_not_apply_filter_18(self):
        """Filter 18 is the negation of half this universe's own selector."""
        sql = U.explore_filter_sql("mobile_home")
        assert "numberOfFloorsInInsuredBuilding" not in sql
        assert "18" in U.FILTERS_NOT_APPLIED["mobile_home"]
        # and the selector is what puts floors = 5 IN
        assert f"numberOfFloorsInInsuredBuilding = {U.MOBILE_HOME_FLOOR_CODE}" \
            in U.occupancy_predicate("mobile_home")

    def test_the_other_two_universes_do_apply_filter_18(self):
        for universe in ("owner_sfh", "rental_sfh"):
            sql = U.explore_filter_sql(universe)
            assert (f"numberOfFloorsInInsuredBuilding != "
                    f"{U.MOBILE_HOME_FLOOR_CODE}") in sql

    def test_rental_sfh_inverts_filter_24_and_drops_filter_20(self):
        sql = U.explore_filter_sql("rental_sfh")
        assert "rentalPropertyIndicator = true" in sql
        assert "primaryResidenceIndicator" not in sql
        assert "20" in U.FILTERS_NOT_APPLIED["rental_sfh"]
        assert "24" in U.FILTERS_INVERTED["rental_sfh"]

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

    def test_mobile_home_admits_18_and_19(self):
        """O4(b): the filter agrees with the stage-00 selector, which names
        'manufactured (mobile) home or travel trailer on foundation'."""
        codes = U._building_description_codes("mobile_home")
        assert 18 in codes and 19 in codes

    @pytest.mark.parametrize("universe", ["owner_sfh", "rental_sfh"])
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

    def test_the_mobile_home_label_names_the_travel_trailer_inclusion(self):
        """A reader must not have to find that out from the code."""
        label = U.UNIVERSE_LABELS["mobile_home"]
        assert "travel trailer" in label
        assert U.rule_set("mobile_home")["label"] == label

    @pytest.mark.parametrize("universe", U.UNIVERSES)
    def test_every_universe_has_a_label(self, universe):
        assert U.UNIVERSE_LABELS[universe].strip()

    def test_an_unknown_universe_raises_everywhere(self):
        for fn in (U.occupancy_predicate, U.explore_filter_sql, U.rule_set):
            with pytest.raises(ValueError, match="unknown universe"):
                fn("condo")

    def test_the_universe_list_matches_the_run_context(self):
        """One list of universes, not two."""
        import core_io
        assert tuple(U.UNIVERSES) == tuple(core_io.UNIVERSES)
