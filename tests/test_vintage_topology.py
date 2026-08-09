"""
tests/test_vintage_topology.py — the vintage rescue reconstructs only what the
official Census relationship makes exact
=========================================================================
WHAT THIS PROVES.

Stage 07 reconstructs a retired 2010 tract's ACS income by summing its 2020
successors' B19001 bracket counts. That is EXACT when the successors partition
the legacy tract and nothing else, and it is WRONG when a successor also
contains another legacy tract — the sum then describes a larger geography than
the tract it is attributed to. Before the 2026-08-08 repair the rescue made no
such distinction; on the live relationship file that over-attributed geography
to about 62 % of retired tracts, by a median factor of roughly 1.5 and up to
147x.

The repair is a GATE, not a new estimator: one_to_one and pure_split are
reconstructed exactly as before, merge and many_to_many are refused. The tests
below pin the gate, both halves of it, and the things that must NOT have moved.

  1. THE CLASSIFIER IS CORRECT on hand-built relationship fixtures, for all five
     topologies, so its verdict does not depend on the live file.
  2. STRICT MEANS STRICT. A zero-land relationship row still counts toward a
     successor's predecessor count. That choice is what keeps "pure" honest, and
     a future reader might reasonably assume the opposite.
  3. THE GATE ADMITS one_to_one and pure_split.
  4. THE GATE REFUSES merge and many_to_many, and — the part that matters — no
     bracket count from a shared successor is ever summed into a legacy tract.
  5. A REFUSED TRACT IS LABELLED, not dropped: vintage_requires_allocation is a
     deliberate methodological exclusion and must never read as a failed rescue.
  6. NOTHING ELSE MOVED. Direct matches, non-CT rows, the Connecticut ordering
     and the NFIP quantities are all unchanged.

These tests WRITE NOTHING.
"""

from __future__ import annotations

import importlib.util
import inspect
import os
import sys

import numpy as np
import pandas as pd
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

import core_geo  # noqa: E402

_RAW = os.path.join(_ROOT, "data", "raw")
_PROC = os.path.join(_ROOT, "data", "processed")
XWALK = os.path.join(_RAW, "tab20_tract20_tract10_natl.txt")
CTREL = os.path.join(_RAW, core_geo.CT_RELATIONSHIP_FILENAME)

needs_census = pytest.mark.skipif(
    not (os.path.exists(XWALK) and os.path.exists(CTREL)),
    reason="needs the two official Census files in data/raw; data/ is gitignored")


def _load_stage(filename: str, alias: str):
    spec = importlib.util.spec_from_file_location(alias, os.path.join(_SRC, filename))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ===========================================================================
# FIXTURE: a relationship file with one example of every topology
# ===========================================================================
# Columns are the ones core_geo reads. AREALAND_TRACT_10 is the legacy tract's
# whole land area; AREALAND_PART is this row's intersection.
_HEADER = "GEOID_TRACT_20|GEOID_TRACT_10|AREALAND_TRACT_10|AREALAND_PART"

_ROWS = [
    # one_to_one: one successor, and that successor has only this predecessor.
    ("22222000100", "11111000100", 1000, 1000),
    # pure_split: two successors, neither shared, parts exhaust the legacy tract.
    ("22222000201", "11111000200", 1000, 400),
    ("22222000202", "11111000200", 1000, 600),
    # merge: one successor, which also belongs to another legacy tract.
    ("22222000300", "11111000300", 1000, 1000),
    ("22222000300", "11111000400", 2000, 2000),
    # many_to_many: two successors, one of them shared with another legacy tract.
    ("22222000501", "11111000500", 1000, 500),
    ("22222000502", "11111000500", 1000, 500),
    ("22222000502", "11111000600", 3000, 3000),
    # pure_split with a ZERO-LAND second predecessor on one successor. Under the
    # STRICT rule this is many_to_many; under a land-only reading it would be a
    # pure split. Test 2 pins which one this project implements.
    ("22222000701", "11111000700", 1000, 400),
    ("22222000702", "11111000700", 1000, 600),
    ("22222000702", "11111000800", 5000, 0),
]


@pytest.fixture()
def fixture_crosswalk(tmp_path):
    lines = [_HEADER] + ["|".join(str(v) for v in r) for r in _ROWS]
    p = tmp_path / "tab20_fixture.txt"
    p.write_text("\n".join(lines), encoding="utf-8")
    return str(p)


class TestTheClassifier:
    """Requirement 1. Every topology, on geography built by hand."""

    @staticmethod
    def _topo(path):
        return core_geo.classify_vintage_topology(path).set_index("legacy_fips11")

    @pytest.mark.parametrize("legacy,expected", [
        ("11111000100", core_geo.TOPOLOGY_ONE_TO_ONE),
        ("11111000200", core_geo.TOPOLOGY_PURE_SPLIT),
        ("11111000300", core_geo.TOPOLOGY_MERGE),
        ("11111000400", core_geo.TOPOLOGY_MERGE),
        ("11111000500", core_geo.TOPOLOGY_MANY_TO_MANY),
    ])
    def test_each_topology(self, fixture_crosswalk, legacy, expected):
        assert self._topo(fixture_crosswalk).loc[legacy, "vintage_topology"] == expected

    def test_unmapped_geoid(self, fixture_crosswalk):
        got = core_geo.vintage_topology_of(
            ["99999999999"], fixture_crosswalk)
        assert got.iloc[0] == core_geo.TOPOLOGY_UNMAPPED

    def test_only_one_to_one_and_pure_split_are_exact(self, fixture_crosswalk):
        t = self._topo(fixture_crosswalk)
        exact = set(t.loc[t["is_exact_partition"]].index)
        assert exact == {"11111000100", "11111000200"}

    def test_a_non_exhausting_split_is_not_pure(self, tmp_path):
        """Exhaustion is a separate condition from the predecessor count: two
        unshared successors that leave a gap are still not a partition."""
        p = tmp_path / "gap.txt"
        p.write_text("\n".join([
            _HEADER,
            "|".join(["33333000101", "11111000900", "1000", "400"]),
            "|".join(["33333000102", "11111000900", "1000", "500"]),
        ]), encoding="utf-8")
        t = self._topo(str(p))
        assert t.loc["11111000900", "vintage_topology"] == core_geo.TOPOLOGY_MANY_TO_MANY
        assert not bool(t.loc["11111000900", "exhausts_legacy_land"])

    def test_duplicated_relationship_rows_hard_fail(self, tmp_path):
        p = tmp_path / "dup.txt"
        p.write_text("\n".join([
            _HEADER,
            "|".join(["44444000100", "11111001000", "1000", "1000"]),
            "|".join(["44444000100", "11111001000", "1000", "1000"]),
        ]), encoding="utf-8")
        with pytest.raises(ValueError, match="duplicated"):
            core_geo.classify_vintage_topology(str(p))

    def test_conflicting_legacy_area_hard_fails(self, tmp_path):
        p = tmp_path / "bad_area.txt"
        p.write_text("\n".join([
            _HEADER,
            "|".join(["44444000200", "11111001100", "1000", "500"]),
            "|".join(["44444000300", "11111001100", "2000", "500"]),
        ]), encoding="utf-8")
        with pytest.raises(ValueError, match="more than one AREALAND_TRACT_10"):
            core_geo.classify_vintage_topology(str(p))


class TestStrictMeansStrict:
    """Requirement 2. A zero-land relationship row still counts."""

    def test_a_zero_land_second_predecessor_blocks_purity(self, fixture_crosswalk):
        t = core_geo.classify_vintage_topology(fixture_crosswalk).set_index("legacy_fips11")
        row = t.loc["11111000700"]
        assert row["vintage_topology"] == core_geo.TOPOLOGY_MANY_TO_MANY, (
            "a successor with a zero-land second predecessor was treated as "
            "unshared; the strict rule counts every official relationship row, "
            "and a land-only reading is a different definition that must not be "
            "applied silently")
        assert row["max_predecessors_per_successor"] == 2

    def test_the_source_says_the_rule_is_strict_and_why(self):
        src = inspect.getsource(core_geo.classify_vintage_topology)
        head = core_geo.__doc__ or ""
        body = src + open(os.path.join(_SRC, "core_geo.py"), encoding="utf-8").read()
        assert "STRICT" in body
        assert "AREALAND_PART > 0" not in inspect.getsource(
            core_geo.classify_vintage_topology), (
            "the classifier consults land area to decide a predecessor count; "
            "the strict rule must not depend on it")


@needs_census
class TestTheGate:
    """Requirements 3-5, against the live relationship file."""

    @staticmethod
    def _eq():
        return _load_stage("07_acs_nfip_match.py", "_vt_eq")

    @staticmethod
    def _acs():
        p = os.path.join(_PROC, "acs_analysis_2024.parquet")
        if not os.path.exists(p):
            pytest.skip("acs_analysis_2024.parquet not present")
        eq = TestTheGate._eq()
        cols = ["fips11", "median_hh_income"] + list(eq.B19001_COLS) + ["hh_total"]
        d = pd.read_parquet(p, columns=cols)
        d["fips11"] = d["fips11"].astype(str)
        return d

    @staticmethod
    def _examples(topology, n=3):
        t = core_geo.classify_vintage_topology(XWALK, CTREL)
        ids = t.loc[t["vintage_topology"] == topology, "legacy_fips11"]
        return sorted(ids)[:n]

    def _run(self, fips):
        eq = self._eq()
        df = pd.DataFrame({"fips11": list(fips),
                           "n_policies": [10.0] * len(fips)})
        topo = core_geo.classify_vintage_topology(XWALK, CTREL)
        return eq.rescue_vintage_tracts(df, self._acs(), XWALK, True,
                                        ct_relationship_path=CTREL, topology=topo)

    @pytest.mark.parametrize("topology", [core_geo.TOPOLOGY_ONE_TO_ONE,
                                          core_geo.TOPOLOGY_PURE_SPLIT])
    def test_exact_partitions_are_rescuable(self, topology):
        ids = self._examples(topology)
        rescued, rest = self._run(ids)
        assert len(rescued) == len(ids), (
            f"{topology} tracts were not reconstructed: {sorted(set(ids) - set(rescued['fips11']))}")
        assert rescued["median_hh_income"].notna().all()
        assert (rescued["income_rescue_method"]
                == eq_method()).all()

    @pytest.mark.parametrize("topology", [core_geo.TOPOLOGY_MERGE,
                                          core_geo.TOPOLOGY_MANY_TO_MANY])
    def test_shared_successors_are_refused(self, topology):
        ids = self._examples(topology)
        rescued, rest = self._run(ids)
        assert len(rescued) == 0, (
            f"{topology} tracts were reconstructed; a successor of theirs also "
            "contains another 2010 tract, so the sum describes a larger geography")
        assert set(rest["fips11"]) == set(ids)
        assert (rest["vintage_outcome"]
                == self._eq().VINTAGE_REQUIRES_ALLOCATION).all()

    def test_no_shared_successor_bracket_is_ever_summed(self):
        """Requirement 4, stated as the thing that must not happen. A refused
        tract must come back with NO income at all - not a partial one, not a
        zero, not a NaN-filled bracket row."""
        eq = self._eq()
        ids = self._examples(core_geo.TOPOLOGY_MANY_TO_MANY, n=5)
        rescued, rest = self._run(ids)
        assert rescued.empty
        for col in ["median_hh_income", "hh_total"] + list(eq.B19001_COLS):
            assert col not in rest.columns or rest[col].isna().all(), (
                f"a refused tract carries {col}; no bracket count from a shared "
                "successor may reach it")

    def test_a_refused_tract_is_labelled_not_dropped(self):
        """Requirement 5. Excluded on purpose is not the same as failed."""
        eq = self._eq()
        ids = (self._examples(core_geo.TOPOLOGY_MERGE, n=2)
               + self._examples(core_geo.TOPOLOGY_PURE_SPLIT, n=2))
        rescued, rest = self._run(ids)
        assert len(rescued) + len(rest) == len(ids), "a tract vanished"
        assert eq.VINTAGE_REQUIRES_ALLOCATION in set(rest["vintage_outcome"])
        assert "fail" not in eq.VINTAGE_REQUIRES_ALLOCATION.lower()

    def test_the_gate_refuses_to_run_without_a_topology(self):
        eq = self._eq()
        df = pd.DataFrame({"fips11": ["01001020100"], "n_policies": [1.0]})
        with pytest.raises(ValueError, match="requires the topology table"):
            eq.rescue_vintage_tracts(df, self._acs(), XWALK, True,
                                     ct_relationship_path=CTREL)

    def test_the_withdrawn_median_average_estimator_raises(self):
        eq = self._eq()
        df = pd.DataFrame({"fips11": ["01001020100"], "n_policies": [1.0]})
        topo = core_geo.classify_vintage_topology(XWALK, CTREL)
        with pytest.raises(ValueError, match="area-weighted average"):
            eq.rescue_vintage_tracts(df, self._acs(), XWALK, False,
                                     ct_relationship_path=CTREL, topology=topo)


def eq_method():
    eq = _load_stage("07_acs_nfip_match.py", "_vt_eq_m")
    return eq.INCOME_RESCUE_METHOD_EXACT


@needs_census
class TestConnecticutInteraction:
    """Requirements 9 and 10. The CT ordering survives, and the four CT
    retired-2010 tracts get the treatment their topology earns."""

    # Established in the CT diagnostics: three are pure splits, one is not.
    CT_CASES = {
        "09001050300": core_geo.TOPOLOGY_PURE_SPLIT,
        "09007680100": core_geo.TOPOLOGY_PURE_SPLIT,
        "09009180100": core_geo.TOPOLOGY_MANY_TO_MANY,
        "09009194100": core_geo.TOPOLOGY_PURE_SPLIT,
    }

    @pytest.mark.parametrize("legacy,expected", sorted(CT_CASES.items()))
    def test_topology_of_the_four_ct_tracts(self, legacy, expected):
        t = core_geo.classify_vintage_topology(XWALK, CTREL).set_index("legacy_fips11")
        assert t.loc[legacy, "vintage_topology"] == expected

    def test_the_successors_are_planning_region_coded(self):
        """The CT rename runs on the SUCCESSORS, after the vintage relationship —
        the order the identifiers force. If it ran first it would be a no-op and
        the successors would stay legacy-coded."""
        t = core_geo.classify_vintage_topology(XWALK, CTREL).set_index("legacy_fips11")
        for legacy in self.CT_CASES:
            succ = t.loc[legacy, "successors"].split(", ")
            assert all(s[:5] in core_geo.CT_PLANNING_REGION_FIPS for s in succ), (
                f"{legacy}: successors {succ} are not planning-region coded")

    def test_the_three_pure_ct_tracts_are_rescued_and_the_fourth_is_not(self):
        gate = TestTheGate()
        ids = sorted(self.CT_CASES)
        rescued, rest = gate._run(ids)
        pure = {k for k, v in self.CT_CASES.items() if v == core_geo.TOPOLOGY_PURE_SPLIT}
        assert set(rescued["fips11"]) == pure
        assert set(rest["fips11"]) == set(ids) - pure


@needs_census
class TestNothingElseMoved:
    """Requirements 11-13, at the level this test file can reach without
    re-running the stage. The end-to-end before/after comparison lives in the
    repair report's diagnostics."""

    def test_direct_matches_carry_the_no_rescue_provenance(self):
        eq = _load_stage("07_acs_nfip_match.py", "_vt_prov")
        src = inspect.getsource(eq.match_acs)
        assert 'df["vintage_topology"] = "direct_match"' in src
        assert "INCOME_RESCUE_METHOD_NONE" in src

    def test_only_b19013_may_be_vintage_rescued(self):
        eq = _load_stage("07_acs_nfip_match.py", "_vt_bases")
        assert eq.VINTAGE_RESCUE_BASES == frozenset({"B19013"})
        assert "B25119_owner" not in eq.VINTAGE_RESCUE_BASES, (
            "B25119_owner has no owner-occupied bracket table, so its rescue "
            "averaged successor MEDIANS by area - an estimator with an "
            "allocation assumption, which is what this repair removes")

    def test_the_median_interpolation_formula_is_unchanged(self):
        """The repair is a gate. The grouped-data median is not touched."""
        eq = _load_stage("07_acs_nfip_match.py", "_vt_formula")
        src = inspect.getsource(eq._interpolate_median_from_b19001)
        assert "lower + " in src or "L + " in src or "width" in src
        assert "cumulative" in src.lower() or "cum" in src.lower()

    def test_the_docstring_no_longer_claims_unconditional_validity(self):
        eq = _load_stage("07_acs_nfip_match.py", "_vt_doc")
        doc = inspect.getdoc(eq.rescue_vintage_tracts) or ""
        assert "ONLY EXACT-PARTITION GEOGRAPHY IS ACCEPTED" in doc
        src = inspect.getsource(eq.rescue_vintage_tracts)
        assert "which equals the original 2010 tract's distribution" not in src, (
            "the pre-repair claim that the successor sum always equals the "
            "legacy tract's distribution is still in the source")


class TestSnapshotCountingUnit:
    """Requirement 15. Canonical mode is snapshot: one record is a policy in
    force, and no new vintage output may call it a policy term."""

    def test_the_new_vintage_code_uses_the_canonical_label(self):
        src = open(os.path.join(_SRC, "07_acs_nfip_match.py"), encoding="utf-8").read()
        i = src.index("VINTAGE_RESCUED = ")
        j = src.index("VINTAGE_RESCUE_BASES")
        assert "policy term" not in src[i:j].lower()
        # the console block must defer to counting_unit_label(), not restate it
        k = src.index("Vintage rescue (exact-partition geography only)")
        window = src[k - 500:k + 1500]
        assert "counting_unit_label(year)" in window

    def test_core_geo_still_knows_nothing_about_counting(self):
        src = open(os.path.join(_SRC, "core_geo.py"), encoding="utf-8").read().lower()
        for banned in ("policy term", "policies in force", "counting_unit"):
            assert banned not in src


class TestConsumersOfTheCategoryVocabulary:
    """Requirement 14. A renamed category that a consumer does not know about is
    a silently shrunk figure or a silently narrowed audit."""

    def test_rob4_audits_every_vintage_outcome(self):
        rob = _load_stage("09b_SQ1_robustness.py", "_vt_rob")
        eq = _load_stage("07_acs_nfip_match.py", "_vt_eq_cat")
        for label in (eq.VINTAGE_RESCUED, eq.VINTAGE_REQUIRES_ALLOCATION,
                      eq.VINTAGE_UNRESCUED):
            assert label in rob.VINTAGE_CATEGORIES, (
                f"ROB4 does not audit {label!r}; it validates the "
                "classification, so leaving one out narrows it silently")

    def test_the_figure_category_lists_cover_the_new_labels(self):
        src = open(os.path.join(_SRC, "13_figures.py"), encoding="utf-8").read()
        for label in ("vintage_requires_allocation", "vintage_unrescued"):
            assert src.count(f'"{label}"') >= 2, (
                f"{label} is missing from a 13_figures category list; the "
                "reindex there drops unknown categories and the title sums what "
                "survives, so the figure would understate its own total")
