"""
tests/test_stage07_repair.py — Stage 07 reconstructs a whole partition or
nothing, and every income basis starts from the same place
==========================================================================
WHAT THIS PROVES.

The exact-partition vintage methodology is exact only if the partition is
COMPLETE. Stage 07 previously summed whichever official successors happened to
carry ACS data, so a legacy tract with two successors and one usable one was
reconstructed from a sub-area and still labelled exact — 14 such tracts in 2023
and 16 in 2024 on the canonical data. It also kept an area-weighted average of
successor medians as a fallback for when the grouped-data median failed, which
is the estimator the exact-partition repair had withdrawn everywhere else.

Both are now refusals: a reconstruction that cannot be done exactly is a data
insufficiency, not permission to change estimator. These tests pin

  1. THE COMPLETENESS GUARD, in each way it can fire — a successor absent from
     ACS, a successor present but missing a field the reconstruction reads, and
     a summed distribution that yields no usable median;
  2. THAT NO SECOND ESTIMATOR EXISTS, behaviourally and in the source: the
     function no longer reads the land-area column, so there is nothing left to
     weight by;
  3. THAT THE PROVENANCE IS TRUE — INCOME_RESCUE_METHOD_EXACT appears only on a
     row whose median is exactly what the grouped-data formula returns for its
     own summed brackets;
  4. THAT NOTHING VANISHES: every vintage candidate comes back in exactly one
     outcome, with the reason for each refusal persisted;
  5. THAT THE INCOME BASES ARE INDEPENDENT — match_acs copies its input, so no
     basis inherits another's harmonised keys and the order of the bases cannot
     change any output.

These tests WRITE NOTHING outside tmp_path.

RUN
---
  python -m pytest tests/test_stage07_repair.py -v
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


EQ = _load_stage("07_acs_nfip_match.py", "_repair_eq")


# ===========================================================================
# FIXTURE: one legacy tract for every outcome the routing has to produce
# ===========================================================================
# Columns are the ones core_geo reads. AREALAND_TRACT_10 is the legacy tract's
# whole land area; AREALAND_PART is this row's intersection.
_HEADER = "GEOID_TRACT_20|GEOID_TRACT_10|AREALAND_TRACT_10|AREALAND_PART"
_ROWS = [
    # one_to_one, successor fully present in ACS              -> rescued
    ("30000000100", "10000000100", 1000, 1000),
    # pure_split, both successors fully present in ACS        -> rescued
    ("30000000201", "10000000200", 1000, 400),
    ("30000000202", "10000000200", 1000, 600),
    # pure_split, ONE successor absent from ACS               -> unrescued
    ("30000000301", "10000000300", 1000, 400),
    ("30000000302", "10000000300", 1000, 600),
    # pure_split, one successor present but missing a field   -> unrescued
    ("30000000401", "10000000400", 1000, 400),
    ("30000000402", "10000000400", 1000, 600),
    # one_to_one whose successor has an all-zero B19001       -> unrescued
    ("30000000500", "10000000500", 1000, 1000),
    # merge: one successor shared by two legacy tracts        -> allocation
    ("30000000600", "10000000600", 1000, 1000),
    ("30000000600", "10000000700", 2000, 2000),
]

RESCUED = ["10000000100", "10000000200"]
MISSING_SUCCESSOR = ["10000000300", "10000000400"]
DEGENERATE = ["10000000500"]
ALLOCATION = ["10000000600", "10000000700"]
ALL_CANDIDATES = RESCUED + MISSING_SUCCESSOR + DEGENERATE + ALLOCATION


@pytest.fixture()
def crosswalk(tmp_path):
    lines = [_HEADER] + ["|".join(str(v) for v in r) for r in _ROWS]
    p = tmp_path / "tab20_fixture.txt"
    p.write_text("\n".join(lines), encoding="utf-8")
    return str(p)


def _acs_row(fips, hh=10.0):
    """One ACS row with a usable, deliberately simple bracket distribution."""
    row = {c: 0.0 for c in EQ.B19001_COLS}
    row["hh_lt10k"] = hh
    row["fips11"] = fips
    row["median_hh_income"] = 5_000.0
    row["hh_total"] = hh
    return row


@pytest.fixture()
def acs_frame():
    rows = [
        _acs_row("30000000100"),
        _acs_row("30000000201"), _acs_row("30000000202"),
        # 30000000302 is deliberately ABSENT: the partition cannot be completed.
        _acs_row("30000000301"),
        _acs_row("30000000401"), _acs_row("30000000402"),
        _acs_row("30000000600"),
    ]
    df = pd.DataFrame(rows)
    # A successor that exists in ACS but is missing one field the reconstruction
    # reads. Its median is fine, so only a per-field check can catch it.
    df.loc[df["fips11"] == "30000000402", "hh_30k_35k"] = np.nan
    # A successor whose whole distribution is empty: no median can come out of
    # it, and no other estimator may be substituted.
    zero = _acs_row("30000000500", hh=0.0)
    zero["hh_total"] = 0.0
    return pd.concat([df, pd.DataFrame([zero])], ignore_index=True)


def _run(crosswalk_path, acs, legacy_ids=None):
    ids = list(ALL_CANDIDATES if legacy_ids is None else legacy_ids)
    df_vintage = pd.DataFrame({"fips11": ids, "n_policies": [10.0] * len(ids)})
    topo = core_geo.classify_vintage_topology(crosswalk_path)
    return EQ.rescue_vintage_tracts(df_vintage, acs, crosswalk_path, True,
                                    ct_relationship_path="", topology=topo)


def _outcome_of(rest, fips):
    row = rest.loc[rest["fips11"] == fips]
    assert len(row) == 1, f"{fips} appears {len(row)} times in the refused frame"
    return row["vintage_outcome"].iloc[0], row["vintage_unrescued_reason"].iloc[0]


# ===========================================================================
# 1-4. THE COMPLETENESS GUARD
# ===========================================================================
class TestTheCompletenessGuard:

    def test_a_complete_partition_is_still_reconstructed(self, crosswalk, acs_frame):
        """The approved methodology has not narrowed: an exact partition whose
        successors are all present is reconstructed exactly as before."""
        rescued, _ = _run(crosswalk, acs_frame)
        assert set(rescued["fips11"]) == set(RESCUED)
        assert rescued["median_hh_income"].gt(0).all()

    def test_a_missing_successor_refuses_the_whole_tract(self, crosswalk, acs_frame):
        """The defect this guard exists for: one of two official successors has
        no ACS row, so the sum would describe a sub-area of the legacy tract
        while claiming to describe all of it."""
        rescued, rest = _run(crosswalk, acs_frame)
        assert "10000000300" not in set(rescued["fips11"])
        assert _outcome_of(rest, "10000000300") == (
            EQ.VINTAGE_UNRESCUED, EQ.UNRESCUED_MISSING_SUCCESSOR_ACS)

    def test_a_successor_missing_one_field_is_not_usable(self, crosswalk, acs_frame):
        """The successor exists and even has a median, but one bracket is NaN. A
        median-only check would accept it and sum a distribution with a hole."""
        rescued, rest = _run(crosswalk, acs_frame)
        assert "10000000400" not in set(rescued["fips11"])
        assert _outcome_of(rest, "10000000400") == (
            EQ.VINTAGE_UNRESCUED, EQ.UNRESCUED_MISSING_SUCCESSOR_ACS)

    def test_a_degenerate_distribution_is_refused_not_approximated(
            self, crosswalk, acs_frame):
        """The partition is complete but the summed brackets hold no households,
        so no grouped-data median can be formed. That is a data insufficiency,
        not a licence to reach for another estimator."""
        rescued, rest = _run(crosswalk, acs_frame)
        assert "10000000500" not in set(rescued["fips11"])
        assert _outcome_of(rest, "10000000500") == (
            EQ.VINTAGE_UNRESCUED, EQ.UNRESCUED_DEGENERATE_BRACKETS)

    def test_a_refused_tract_carries_no_income_at_all(self, crosswalk, acs_frame):
        """A partial reconstruction must not leak out through the refused frame:
        no median, no bracket counts, nothing to mistake for a result."""
        _, rest = _run(crosswalk, acs_frame)
        for col in ["median_hh_income", "hh_total"] + list(EQ.B19001_COLS):
            assert col not in rest.columns or rest[col].isna().all()

    def test_successors_are_compared_as_sets_not_as_counts(self, crosswalk, acs_frame):
        """A duplicated usable successor must not stand in for the missing one,
        which is exactly what comparing counts would allow."""
        doubled = pd.concat(
            [acs_frame, acs_frame[acs_frame["fips11"] == "30000000301"]],
            ignore_index=True)
        rescued, rest = _run(crosswalk, doubled, legacy_ids=["10000000300"])
        assert rescued.empty, "a duplicated successor completed a partial partition"
        assert _outcome_of(rest, "10000000300")[1] == EQ.UNRESCUED_MISSING_SUCCESSOR_ACS


# ===========================================================================
# 5-6. NO SECOND ESTIMATOR, AND HONEST PROVENANCE
# ===========================================================================
class TestNoSecondEstimator:

    def test_the_area_weighted_fallback_is_gone_from_the_source(self):
        """A property of the source rather than of one run. The withdrawn
        estimator weighted successor medians by land area; the function no
        longer reads the land-area column, so it cannot reappear by accident."""
        src = inspect.getsource(EQ.rescue_vintage_tracts)
        assert "AREALAND" not in src, (
            "rescue_vintage_tracts reads the land-area column again — the only "
            "thing it was ever used for is the withdrawn area-weighted average "
            "of successor medians")
        assert "np.dot" not in src, "a weighted combination of successor values returned"

    def test_no_executable_line_in_the_stage_touches_land_area(self):
        """The whole file, not just the one function: no other route may
        quietly recombine successor values by area."""
        src = open(os.path.join(_SRC, "07_acs_nfip_match.py"), encoding="utf-8").read()
        code = "\n".join(ln for ln in src.splitlines()
                         if ln.strip() and not ln.lstrip().startswith("#"))
        assert "AREALAND_PART" not in code

    def test_exact_provenance_means_the_grouped_method_actually_ran(
            self, crosswalk, acs_frame):
        """Every rescued row's median IS what the grouped-data formula returns
        for that row's own summed brackets, so the stamp cannot end up
        describing a number some other method produced."""
        rescued, _ = _run(crosswalk, acs_frame)
        assert (rescued["income_rescue_method"] == EQ.INCOME_RESCUE_METHOD_EXACT).all()
        for _, row in rescued.iterrows():
            counts = {c: float(row[c]) for c in EQ.B19001_COLS}
            expected = EQ._interpolate_median_from_b19001(counts)
            assert np.isfinite(expected) and expected > 0
            assert row["median_hh_income"] == pytest.approx(expected)

    def test_a_refused_tract_is_never_stamped_exact(self, crosswalk, acs_frame):
        _, rest = _run(crosswalk, acs_frame)
        assert "income_rescue_method" not in rest.columns or (
            rest["income_rescue_method"] != EQ.INCOME_RESCUE_METHOD_EXACT).all()

    def test_the_withdrawn_estimator_still_raises_if_selected(self, crosswalk, acs_frame):
        topo = core_geo.classify_vintage_topology(crosswalk)
        df = pd.DataFrame({"fips11": ["10000000100"], "n_policies": [10.0]})
        with pytest.raises(ValueError, match="area-weighted average"):
            EQ.rescue_vintage_tracts(df, acs_frame, crosswalk, False,
                                     ct_relationship_path="", topology=topo)


# ===========================================================================
# 13. THE ACCOUNTING
# ===========================================================================
class TestEveryCandidateIsAccountedFor:

    def test_each_candidate_appears_exactly_once(self, crosswalk, acs_frame):
        rescued, rest = _run(crosswalk, acs_frame)
        got = list(rescued["fips11"]) + list(rest["fips11"])
        assert sorted(got) == sorted(ALL_CANDIDATES), "a candidate vanished or doubled"
        assert not (set(rescued["fips11"]) & set(rest["fips11"]))

    def test_the_three_outcomes_partition_the_candidates(self, crosswalk, acs_frame):
        rescued, rest = _run(crosswalk, acs_frame)
        alloc = set(rest.loc[rest["vintage_outcome"]
                             == EQ.VINTAGE_REQUIRES_ALLOCATION, "fips11"])
        unresc = set(rest.loc[rest["vintage_outcome"]
                              == EQ.VINTAGE_UNRESCUED, "fips11"])
        assert set(rescued["fips11"]) == set(RESCUED)
        assert alloc == set(ALLOCATION)
        assert unresc == set(MISSING_SUCCESSOR) | set(DEGENERATE)

    def test_an_allocation_exclusion_carries_no_failure_reason(
            self, crosswalk, acs_frame):
        """A deliberate methodological exclusion is not a data gap and must not
        be labelled with one of the unrescued reasons."""
        _, rest = _run(crosswalk, acs_frame)
        alloc = rest[rest["vintage_outcome"] == EQ.VINTAGE_REQUIRES_ALLOCATION]
        assert alloc["vintage_unrescued_reason"].isna().all()


# ===========================================================================
# 9-11. PERSISTED PROVENANCE
# ===========================================================================
class TestTheUnmatchedFilePersistsItsProvenance:

    PERSISTED = ("vintage_topology", "n_successors",
                 "max_predecessors_per_successor", "vintage_unrescued_reason")

    def test_the_classifier_returns_the_provenance_columns(self):
        df = pd.DataFrame({"fips11": ["01001020100"], "n_policies": [5.0]})
        out = EQ.diagnose_unmatched_tracts(df, set(), 2024)
        for col in self.PERSISTED:
            assert col in out.columns, f"{col} is not on the classified frame"

    def test_an_empty_year_carries_the_same_schema(self):
        """Concatenating an empty year with a populated one must not drop a
        column — that is how a persisted schema changes silently."""
        empty = pd.DataFrame({"fips11": [], "n_policies": []})
        out = EQ.diagnose_unmatched_tracts(empty, set(), 2024)
        for col in self.PERSISTED:
            assert col in out.columns

    @pytest.mark.parametrize("col", PERSISTED)
    def test_main_writes_the_column(self, col):
        """The persisted column list is a local of main(), so this reads the
        source. A column computed but not written is a provenance claim the
        file does not keep."""
        src = inspect.getsource(EQ.main)
        block = src[src.index("unmatched_cols = "):]
        block = block[:block.index("]") + 1]
        assert f'"{col}"' in block, f"{col} is not persisted to the unmatched CSV"


# ===========================================================================
# 12. THE DIAGNOSTIC POPULATION
# ===========================================================================
class TestTheDiagnosticSeesAllOfTheGeography:

    def test_the_category_list_covers_every_vintage_outcome(self):
        for label in (EQ.VINTAGE_RESCUED, EQ.VINTAGE_REQUIRES_ALLOCATION,
                      EQ.VINTAGE_UNRESCUED):
            assert label in EQ.VINTAGE_DIAGNOSTIC_CATEGORIES

    def test_the_pivot_runs_on_outcomes_other_than_rescued(self, capsys):
        """The population is the geography, not the subset that turned out to be
        reconstructible: a table holding only refused tracts must still pivot."""
        rows = []
        for year in (2023, 2024):
            for i, cat in enumerate((EQ.VINTAGE_REQUIRES_ALLOCATION,
                                     EQ.VINTAGE_UNRESCUED)):
                rows.append({"year": year, "fips11": f"1000000010{i}",
                             "n_policies": 40 if year == 2023 else 10,
                             "category": cat})
        EQ.verify_vintage_orphan_hypothesis(pd.DataFrame(rows))
        out = capsys.readouterr().out
        assert "cannot pivot" not in out
        assert EQ.VINTAGE_REQUIRES_ALLOCATION in out and EQ.VINTAGE_UNRESCUED in out
        assert "Retired-2010 tracts 2023" in out

    def test_the_verdict_is_never_stated_as_confirmation(self, capsys):
        rows = [{"year": y, "fips11": "10000000100",
                 "n_policies": 40 if y == 2023 else 10,
                 "category": EQ.VINTAGE_RESCUED} for y in (2023, 2024)]
        EQ.verify_vintage_orphan_hypothesis(pd.DataFrame(rows))
        out = capsys.readouterr().out.lower()
        assert "consistent with" in out
        assert "confirmed" not in out and "proven" not in out


# ===========================================================================
# 7-8. INCOME-BASIS INDEPENDENCE
# ===========================================================================
@needs_census
class TestIncomeBasisOrderInvariance:
    """match_acs harmonises geography on its input frame. Sharing that frame
    across bases made the second basis inherit the first basis's renamed keys —
    visible in the canonical log as '282 of 286 renamed' followed by '0 of 4'."""

    MOE = {"B19013": "median_hh_income_moe",
           "B25119_owner": "median_hh_income_owner_moe"}
    COL = {"B19013": "median_hh_income",
           "B25119_owner": "median_hh_income_owner"}

    @staticmethod
    def _paths(tmp_path):
        """A legacy Connecticut tract that the official rename maps, one plain
        tract that matches ACS, and one that does not."""
        ct_map = core_geo.ct_tract_map(XWALK, CTREL)
        legacy, planning = sorted(ct_map.items())[0]

        df_tract = pd.DataFrame({
            "fips11": [legacy, "01001020100", "06037204500"],
            "state_fips": ["09", "01", "06"],
            "n_policies": [25.0, 40.0, 12.0],
            "mean_premium": [900.0, 800.0, 700.0],
            "median_premium": [850.0, 780.0, 690.0],
            "share_with_contents": [0.5, 0.4, 0.3],
            "share_RR2": [1.0, 1.0, 1.0],
            "analysis_year": [2024, 2024, 2024],
            "counting_unit": [EQ.counting_unit_label(2024)] * 3,
        })

        acs = pd.DataFrame([_acs_row(planning), _acs_row("01001020100")])
        acs["median_hh_income_owner"] = acs["median_hh_income"] * 1.1
        acs["median_hh_income_moe"] = 500.0
        acs["median_hh_income_owner_moe"] = 600.0
        acs_path = str(tmp_path / "acs_analysis_2024.parquet")
        acs.to_parquet(acs_path, index=False)

        raw_path = str(tmp_path / "acs_raw_2024.parquet")
        acs[["fips11"]].to_parquet(raw_path, index=False)
        return df_tract, acs_path, raw_path

    def _match(self, basis, df_tract, acs_path, raw_path):
        log: list = []
        return EQ.match_acs(
            df_tract, acs_path, raw_path, 2024, log, XWALK,
            ct_relationship_path=CTREL,
            income_basis=basis,
            income_col=self.COL[basis],
            moe_col=self.MOE[basis],
            rescue_from_brackets=basis in EQ.VINTAGE_RESCUE_BASES,
        )

    @staticmethod
    def _tidy(df):
        return df.sort_values("fips11").reset_index(drop=True)[sorted(df.columns)]

    def test_the_caller_frame_is_not_modified(self, tmp_path):
        """Each basis must begin from an independent Step C frame. If match_acs
        writes through to its argument, basis two starts where basis one
        stopped."""
        df_tract, acs_path, raw_path = self._paths(tmp_path)
        before = df_tract.copy(deep=True)
        self._match("B19013", df_tract, acs_path, raw_path)
        pd.testing.assert_frame_equal(df_tract, before)

    @pytest.mark.parametrize("basis", ["B19013", "B25119_owner"])
    def test_each_basis_is_identical_in_either_order(self, basis, tmp_path):
        """Run both bases in both orders on the same Step C frame and compare
        each basis with itself: row set, counts, keys, premium statistics, ACS
        income and every provenance column."""
        df_tract, acs_path, raw_path = self._paths(tmp_path)

        forward = {}
        for b in ("B19013", "B25119_owner"):
            forward[b] = self._match(b, df_tract, acs_path, raw_path)
        backward = {}
        for b in ("B25119_owner", "B19013"):
            backward[b] = self._match(b, df_tract, acs_path, raw_path)

        m_fwd, u_fwd = forward[basis]
        m_bwd, u_bwd = backward[basis]
        pd.testing.assert_frame_equal(self._tidy(m_fwd), self._tidy(m_bwd))
        pd.testing.assert_frame_equal(self._tidy(u_fwd), self._tidy(u_bwd))
        assert len(m_fwd) == len(m_bwd)
        assert set(m_fwd["fips11"]) == set(m_bwd["fips11"])

    def test_the_ct_report_describes_this_basis_not_the_previous_one(
            self, tmp_path, capsys):
        """The console diagnostic is what a reader audits the rename with, so it
        has to state what THIS basis renamed."""
        df_tract, acs_path, raw_path = self._paths(tmp_path)
        for b in ("B19013", "B25119_owner"):
            self._match(b, df_tract, acs_path, raw_path)
        lines = [ln for ln in capsys.readouterr().out.splitlines()
                 if "legacy CT tracts renamed" in ln]
        assert len(lines) == 2, f"expected one CT report per basis, got {lines}"
        assert lines[0] == lines[1], (
            f"the second basis reported a different rename: {lines}")
        assert "1 of 1" in lines[0], lines[0]


# ===========================================================================
# 14. STAGE INPUTS
# ===========================================================================
class TestTheStageDeclaresEverythingItReads:

    def test_the_raw_per_basis_income_extracts_are_declared(self):
        declared = {os.path.basename(i.path) for i in EQ.stage_inputs(_ROOT)}
        for year in EQ.YEARS:
            for basis, spec in EQ.INCOME_DEFINITIONS.items():
                name = str(spec["raw_filename"]).format(year=year)
                assert name in declared, (
                    f"{name} is read for basis {basis} but is not a declared "
                    "StageInput, so it is neither validated, hashed nor checked "
                    "for staleness")

    def test_they_name_their_producer(self):
        raw_names = {str(s["raw_filename"]).format(year=y)
                     for s in EQ.INCOME_DEFINITIONS.values() for y in EQ.YEARS}
        for i in EQ.stage_inputs(_ROOT):
            if os.path.basename(i.path) in raw_names:
                assert i.produced_by == "04_acs_data_load.py"

    def test_no_declared_input_is_optional(self):
        assert all(not i.optional for i in EQ.stage_inputs(_ROOT))

    def test_the_other_inputs_are_still_declared(self):
        declared = {os.path.basename(i.path) for i in EQ.stage_inputs(_ROOT)}
        assert EQ.NFIP_ANALYSIS_FILENAME in declared
        assert EQ.CROSSWALK_FILENAME in declared
        assert EQ.CT_RELATIONSHIP_FILENAME in declared
        for year in EQ.YEARS:
            assert EQ.ACS_ANALYSIS_FILENAME_TMPL.format(year=year) in declared


# ===========================================================================
# 17. TERMINOLOGY
# ===========================================================================
class TestSnapshotTerminology:

    def test_the_canonical_label_says_policies_in_force(self):
        label = EQ.counting_unit_label(2024)
        if EQ.IN_FORCE_MODE == "snapshot":
            assert "policies in force" in label and "policy terms" not in label
        else:
            assert "policy terms" in label

    def test_the_new_provenance_vocabulary_invents_no_counting_unit(self):
        for value in (EQ.UNRESCUED_MISSING_SUCCESSOR_ACS,
                      EQ.UNRESCUED_DEGENERATE_BRACKETS,
                      EQ.UNRESCUED_NO_RELATIONSHIP,
                      EQ.UNRESCUED_BASIS_WITHHELD):
            assert "policy" not in value.lower()
