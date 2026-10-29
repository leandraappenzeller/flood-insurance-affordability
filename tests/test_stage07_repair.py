"""Tests that 07_acs_nfip_match.py reconstructs a whole partition or nothing.

The exact-partition rescue of retired 2010 tracts is exact only if every
official successor is present. The tests pin the completeness guard (a
successor absent from ACS, a successor missing a field, a summed
distribution with no usable median), the absence of a fallback estimator,
the exact-method stamp, that every candidate comes back in exactly one
outcome, and that the income bases are independent of their order.

Notes
-----
Mostly synthetic data written under tmp_path; nothing is written
elsewhere. TestIncomeBasisOrderInvariance needs the two Census files in
data/raw and is skipped without them.
"""

from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd
import pytest

import helpers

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
    """Import a src/ module by file name.

    Parameters
    ----------
    filename : str
        File name of the module in src/.
    alias : str
        Module name to import it under.

    Returns
    -------
    module
        The imported module.
    """
    return helpers.load_stage(filename, alias)


EQ = _load_stage("07_acs_nfip_match.py", "_repair_eq")


# ===========================================================================
# FIXTURE: one legacy tract per routing outcome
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
    """Write the synthetic crosswalk under tmp_path.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Temporary directory from pytest.

    Returns
    -------
    str
        Path of the crosswalk file.
    """
    return helpers.write_crosswalk(tmp_path, _HEADER, _ROWS)


def _acs_row(fips, hh=10.0):
    """Build one ACS row with a simple, usable bracket distribution.

    Parameters
    ----------
    fips : str
        Tract GEOID.
    hh : float, default 10.0
        Households, all in the lowest bracket.

    Returns
    -------
    dict
        B19001 bracket counts, fips11, median_hh_income and hh_total.
    """
    row = {c: 0.0 for c in EQ.B19001_COLS}
    row["hh_lt10k"] = hh
    row["fips11"] = fips
    row["median_hh_income"] = 5_000.0
    row["hh_total"] = hh
    return row


@pytest.fixture()
def acs_frame():
    """Build synthetic ACS rows for the crosswalk successors.

    Returns
    -------
    pandas.DataFrame
        One row per successor present in ACS; one successor is absent, one
        lacks a bracket and one has an all-zero distribution.
    """
    rows = [
        _acs_row("30000000100"),
        _acs_row("30000000201"), _acs_row("30000000202"),
        # 30000000302 is absent, so its partition cannot be completed.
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
    """Run the bracket rescue on a set of legacy tracts.

    Parameters
    ----------
    crosswalk_path : str
        Path of the crosswalk file.
    acs : pandas.DataFrame
        ACS rows of the successors.
    legacy_ids : list of str or None, optional
        Legacy tracts to rescue; all candidates when None.

    Returns
    -------
    tuple of pandas.DataFrame
        Rescued tracts and the other candidates, as returned by
        rescue_vintage_tracts.
    """
    ids = list(ALL_CANDIDATES if legacy_ids is None else legacy_ids)
    df_vintage = pd.DataFrame({"fips11": ids, "n_policies": [10.0] * len(ids)})
    topo = core_geo.classify_vintage_topology(crosswalk_path)
    return EQ.rescue_vintage_tracts(df_vintage, acs, crosswalk_path, True,
                                    ct_relationship_path="", topology=topo)


def _outcome_of(rest, fips):
    """Return the outcome and refusal reason of one refused tract.

    Parameters
    ----------
    rest : pandas.DataFrame
        Refused frame from `_run`.
    fips : str
        Legacy tract GEOID, which must appear exactly once.

    Returns
    -------
    tuple
        The tract's vintage_outcome and vintage_unrescued_reason.
    """
    row = rest.loc[rest["fips11"] == fips]
    assert len(row) == 1, f"{fips} appears {len(row)} times in the refused frame"
    return row["vintage_outcome"].iloc[0], row["vintage_unrescued_reason"].iloc[0]


# ===========================================================================
# THE COMPLETENESS GUARD
# ===========================================================================
class TestTheCompletenessGuard:

    def test_a_complete_partition_is_still_reconstructed(self, crosswalk, acs_frame):
        """Reconstruct an exact partition whose successors are all present."""
        rescued, _ = _run(crosswalk, acs_frame)
        assert set(rescued["fips11"]) == set(RESCUED)
        assert rescued["median_hh_income"].gt(0).all()

    def test_a_missing_successor_refuses_the_whole_tract(self, crosswalk, acs_frame):
        """Refuse a tract when one of two successors has no ACS row.

        The sum would describe a sub-area of the legacy tract while claiming
        to describe all of it.
        """
        rescued, rest = _run(crosswalk, acs_frame)
        assert "10000000300" not in set(rescued["fips11"])
        assert _outcome_of(rest, "10000000300") == (
            EQ.VINTAGE_UNRESCUED, EQ.UNRESCUED_MISSING_SUCCESSOR_ACS)

    def test_a_successor_missing_one_field_is_not_usable(self, crosswalk, acs_frame):
        """Refuse a successor that has a median but one NaN bracket.

        A median-only check would accept it and sum a distribution with a
        hole.
        """
        rescued, rest = _run(crosswalk, acs_frame)
        assert "10000000400" not in set(rescued["fips11"])
        assert _outcome_of(rest, "10000000400") == (
            EQ.VINTAGE_UNRESCUED, EQ.UNRESCUED_MISSING_SUCCESSOR_ACS)

    def test_a_degenerate_distribution_is_refused_not_approximated(
            self, crosswalk, acs_frame):
        """Refuse a complete partition whose summed brackets are empty.

        No grouped-data median can be formed, and no other estimator may
        replace it.
        """
        rescued, rest = _run(crosswalk, acs_frame)
        assert "10000000500" not in set(rescued["fips11"])
        assert _outcome_of(rest, "10000000500") == (
            EQ.VINTAGE_UNRESCUED, EQ.UNRESCUED_DEGENERATE_BRACKETS)

    def test_a_refused_tract_carries_no_income_at_all(self, crosswalk, acs_frame):
        """Leave no median or bracket count on a refused tract."""
        _, rest = _run(crosswalk, acs_frame)
        for col in ["median_hh_income", "hh_total"] + list(EQ.B19001_COLS):
            assert col not in rest.columns or rest[col].isna().all()

    def test_successors_are_compared_as_sets_not_as_counts(self, crosswalk, acs_frame):
        """Keep a duplicated successor from standing in for a missing one."""
        doubled = pd.concat(
            [acs_frame, acs_frame[acs_frame["fips11"] == "30000000301"]],
            ignore_index=True)
        rescued, rest = _run(crosswalk, doubled, legacy_ids=["10000000300"])
        assert rescued.empty, "a duplicated successor completed a partial partition"
        assert _outcome_of(rest, "10000000300")[1] == EQ.UNRESCUED_MISSING_SUCCESSOR_ACS


# ===========================================================================
# NO SECOND ESTIMATOR, AND HONEST PROVENANCE
# ===========================================================================
class TestNoSecondEstimator:


    def test_exact_provenance_means_the_grouped_method_actually_ran(
            self, crosswalk, acs_frame):
        """Stamp a row exact only if its median is the grouped-data median.

        The median of every rescued row must equal what the formula returns
        for the row's own summed brackets.
        """
        rescued, _ = _run(crosswalk, acs_frame)
        assert (rescued["income_rescue_method"] == EQ.INCOME_RESCUE_METHOD_EXACT).all()
        for _, row in rescued.iterrows():
            counts = {c: float(row[c]) for c in EQ.B19001_COLS}
            expected = EQ.interpolate_median_from_b19001(counts)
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
# THE ACCOUNTING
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
        """Give a deliberate allocation exclusion no data-gap reason."""
        _, rest = _run(crosswalk, acs_frame)
        alloc = rest[rest["vintage_outcome"] == EQ.VINTAGE_REQUIRES_ALLOCATION]
        assert alloc["vintage_unrescued_reason"].isna().all()


# ===========================================================================
# PERSISTED PROVENANCE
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
        """Give an empty year the same columns as a populated one.

        Otherwise concatenating the years would change the persisted schema
        silently.
        """
        empty = pd.DataFrame({"fips11": [], "n_policies": []})
        out = EQ.diagnose_unmatched_tracts(empty, set(), 2024)
        for col in self.PERSISTED:
            assert col in out.columns


# ===========================================================================
# THE DIAGNOSTIC POPULATION
# ===========================================================================
class TestTheDiagnosticSeesAllOfTheGeography:

    def test_the_category_list_covers_every_vintage_outcome(self):
        for label in (EQ.VINTAGE_RESCUED, EQ.VINTAGE_REQUIRES_ALLOCATION,
                      EQ.VINTAGE_UNRESCUED):
            assert label in EQ.VINTAGE_DIAGNOSTIC_CATEGORIES

    def test_the_pivot_runs_on_outcomes_other_than_rescued(self, capsys):
        """Pivot a table that holds only refused tracts.

        The population is the whole geography, not the reconstructible
        subset.
        """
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
# INCOME-BASIS INDEPENDENCE
# ===========================================================================
@needs_census
class TestIncomeBasisOrderInvariance:
    """Check that each income basis is independent of the order of the bases.

    match_acs harmonises geography, so a shared input frame would let the
    second basis inherit the first basis's renamed keys.
    """

    MOE = {"B19013": "median_hh_income_moe",
           "B25119_owner": "median_hh_income_owner_moe"}
    COL = {"B19013": "median_hh_income",
           "B25119_owner": "median_hh_income_owner"}

    @staticmethod
    def _paths(tmp_path):
        """Build a Step C frame and the ACS files for the matching tests.

        The frame holds a legacy Connecticut tract that the official rename
        maps, one tract that matches ACS and one that does not.
        """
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
        """Leave the caller's Step C frame unchanged after match_acs.

        Otherwise the second basis would start where the first stopped.
        """
        df_tract, acs_path, raw_path = self._paths(tmp_path)
        before = df_tract.copy(deep=True)
        self._match("B19013", df_tract, acs_path, raw_path)
        pd.testing.assert_frame_equal(df_tract, before)

    @pytest.mark.parametrize("basis", ["B19013", "B25119_owner"])
    def test_each_basis_is_identical_in_either_order(self, basis, tmp_path):
        """Produce identical matched and unmatched frames in either order.

        Both bases run in both orders on the same Step C frame, and each
        basis is compared with itself.
        """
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
        """Report in the CT console line what this basis renamed.

        A reader audits the rename with that line.
        """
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
# STAGE INPUTS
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
# TERMINOLOGY
# ===========================================================================
class TestSnapshotTerminology:

    def test_the_canonical_label_says_policies_in_force(self):
        label = EQ.counting_unit_label(2024)
        if EQ.IN_FORCE_MODE == "snapshot":
            assert "policies in force" in label and "policy terms" not in label
        else:
            assert "policy terms" in label
