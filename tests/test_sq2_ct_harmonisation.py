"""test_sq2_ct_harmonisation.py - the SQ2 threshold path joins Connecticut

COVERS    10_SQ2_threshold; core_geo.{ct_tract_map, harmonize_ct_tracts};
          sq2_core.{aggregate_outcome_year,
          aggregate_outcome_year_ct_harmonised}
PINS      monkeypatched: ct_tract_map
FIXTURES  make_policy (conftest), make_df (conftest)
DATA      needs the Census relationship files in data/raw; 13 of 16 ids skip
          without it
REGISTER  C20; CL-4.7

WHAT BROKE, AND WHAT THESE TESTS PIN

Raw NFIP `censusTract` carries Connecticut's LEGACY county-based tract GEOIDs
(09001-09015). `07_acs_nfip_match.py` renames its tract key through
`core_geo.harmonize_ct_tracts`, so `fiar_tract_B19013_{year}.parquet` carries the
2022 PLANNING-REGION GEOIDs (09110-09190).

`sq2_core.aggregate_outcome_year` re-aggregates raw NFIP and did NOT rename, so
every Connecticut join in the SQ2 threshold path missed completely. Measured on
the 2026-08-10 tree: 282 of 25,505 baseline tracts divergent, ALL Connecticut,
ALL NaN on the fresh side, ZERO elsewhere.
`10_SQ2_threshold._assert_cer_denominator_agrees` raised on exactly that, so the
stage could not run at all.

The fix is `sq2_core.aggregate_outcome_year_ct_harmonised`, a RENAME of the key
column and nothing else, which `assemble_outcomes` opts into.

WHY THESE TESTS AND NOT A REGRESSION BASELINE
---------------------------------------------
A frozen-artefact comparison would prove the numbers moved; it would not prove
WHY, and it could not distinguish "Connecticut now joins" from "something else
also changed". Each test below isolates one property of the repair:

  A  key convergence      the two sides resolve to the SAME final GEOID
  B  quantity conservation the rename moves identifiers, never quantities
  C  non-CT pass-through   nothing outside Connecticut changes, bit for bit
  D  denominator agreement the guard passes, and for the right reason
  E  no silent bad mapping a colliding mapping raises instead of merging tracts
  F  both-year consistency 2023 and 2024 get the same treatment

RUN
---
  python -m pytest tests/test_sq2_ct_harmonisation.py -v
"""

from __future__ import annotations

import importlib.util
import os
import sys

import duckdb
import numpy as np
import pandas as pd
import pytest

from conftest import make_df, make_policy

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
_RAW = os.path.join(_ROOT, "data", "raw")
sys.path.insert(0, _ROOT)
sys.path.insert(0, _SRC)

import core_geo          # noqa: E402
import sq2_core          # noqa: E402

XWALK = os.path.join(_RAW, "tab20_tract20_tract10_natl.txt")
CTREL = os.path.join(_RAW, core_geo.CT_RELATIONSHIP_FILENAME)

needs_census = pytest.mark.skipif(
    not (os.path.exists(XWALK) and os.path.exists(CTREL)),
    reason="Census relationship files not present")


def _load_threshold():
    path = os.path.join(_SRC, "10_SQ2_threshold.py")
    spec = importlib.util.spec_from_file_location("_sq2_thr_ct_test", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_sq2_thr_ct_test"] = mod
    spec.loader.exec_module(mod)
    return mod


tr = _load_threshold()

# A real Connecticut legacy tract and the planning-region GEOID the official
# relationship files map it to. Resolved from the files at run time rather than
# hardcoded, so the test cannot drift from the canonical mapping.
_CT_LEGACY_SAMPLE = "09001010101"


def _one_real_ct_pair() -> tuple[str, str]:
    """(legacy GEOID, planning-region GEOID) from the canonical mapping."""
    m = core_geo.ct_tract_map(XWALK, CTREL)
    legacy = _CT_LEGACY_SAMPLE if _CT_LEGACY_SAMPLE in m else sorted(m)[0]
    return legacy, m[legacy]


def _nfip_parquet(tmp_path, tracts: list[str], per_tract: int = 2) -> str:
    """A synthetic in-force NFIP file with *per_tract* policies per tract.

    postFIRMConstructionIndicator is passed explicitly because conftest's
    make_policy() does not carry it and aggregate_outcome_year's
    include_controls=True branch reads it — the same reason
    tests/test_threshold.py::TestAggregateOutcomeYear supplies it."""
    policies = []
    for i, t in enumerate(tracts):
        for j in range(per_tract):
            policies.append(make_policy(id=f"p_{i}_{j}", censusTract=t,
                                        postFIRMConstructionIndicator=False))
    path = tmp_path / "nfip.parquet"
    make_df(*policies).to_parquet(path)
    return str(path)


_NUMERIC = ["n_policies", "mean_coverage", "mean_coverage_building",
            "mean_coverage_ratio", "mean_deductible_building",
            "mean_deductible_combined", "share_contents",
            "sfha_share", "prefirm_share"]


# ===========================================================================
# TEST A — CT key convergence
# ===========================================================================
@needs_census
class TestAKeyConvergence:
    """A Connecticut NFIP row on a legacy key and its Stage-07/FIAR counterpart
    must resolve to the SAME final tract GEOID."""

    def test_legacy_nfip_key_becomes_the_planning_region_key(self, tmp_path):
        legacy, planning = _one_real_ct_pair()
        path = _nfip_parquet(tmp_path, [legacy])
        con = duckdb.connect()
        try:
            raw = sq2_core.aggregate_outcome_year(con, path, 2023, True)
            fixed, rep = sq2_core.aggregate_outcome_year_ct_harmonised(
                con, path, 2023, True, XWALK, CTREL)
        finally:
            con.close()

        assert raw["fips11"].tolist() == [legacy], "premise: raw keeps the legacy key"
        assert fixed["fips11"].tolist() == [planning], (
            f"{legacy} must resolve to {planning}, the key 07 puts on the FIAR panel")
        assert rep["n_ct_mapped"] == 1 and rep["n_ct_unmapped"] == 0

    def test_the_target_is_07s_key_not_an_independent_mapping(self, tmp_path):
        """Anti-drift: the target must come from core_geo's bijection, which is
        the same object 07 uses. A second CT mapping is the failure this pins."""
        legacy, planning = _one_real_ct_pair()
        assert core_geo.ct_tract_map(XWALK, CTREL)[legacy] == planning
        harmonised, _ = core_geo.harmonize_ct_tracts(
            pd.Series([legacy]), XWALK, CTREL)
        assert harmonised.iloc[0] == planning


# ===========================================================================
# TEST B — quantity conservation
# ===========================================================================
@needs_census
class TestBQuantityConservation:
    """Identifiers change; policy, coverage and deductible quantities do not."""

    def test_every_additive_and_mean_quantity_is_preserved(self, tmp_path):
        legacy, _ = _one_real_ct_pair()
        path = _nfip_parquet(tmp_path, [legacy, "12086010200"], per_tract=3)
        con = duckdb.connect()
        try:
            before = sq2_core.aggregate_outcome_year(con, path, 2023, True)
            after, _ = sq2_core.aggregate_outcome_year_ct_harmonised(
                con, path, 2023, True, XWALK, CTREL)
        finally:
            con.close()

        assert len(before) == len(after), "a rename creates and drops no row"
        for col in _NUMERIC:
            b = np.nansum(before[col].astype(float).to_numpy())
            a = np.nansum(after[col].astype(float).to_numpy())
            assert a == pytest.approx(b, rel=0, abs=1e-9), f"{col} moved"

    def test_policy_counts_are_preserved_exactly_not_approximately(self, tmp_path):
        """n_policies is a COUNT. Any tolerance at all would be wrong."""
        legacy, _ = _one_real_ct_pair()
        path = _nfip_parquet(tmp_path, [legacy, "12086010200"], per_tract=4)
        con = duckdb.connect()
        try:
            before = sq2_core.aggregate_outcome_year(con, path, 2023, True)
            after, _ = sq2_core.aggregate_outcome_year_ct_harmonised(
                con, path, 2023, True, XWALK, CTREL)
        finally:
            con.close()
        assert int(before["n_policies"].sum()) == int(after["n_policies"].sum())
        assert int(after["n_policies"].sum()) == 8

    def test_the_key_dtype_does_not_change(self, tmp_path):
        """The join key's dtype is part of "nothing but the values changed"."""
        legacy, _ = _one_real_ct_pair()
        path = _nfip_parquet(tmp_path, [legacy, "12086010200"])
        con = duckdb.connect()
        try:
            before = sq2_core.aggregate_outcome_year(con, path, 2023, True)
            after, _ = sq2_core.aggregate_outcome_year_ct_harmonised(
                con, path, 2023, True, XWALK, CTREL)
        finally:
            con.close()
        assert before["fips11"].dtype == after["fips11"].dtype


# ===========================================================================
# TEST C — non-CT pass-through
# ===========================================================================
@needs_census
class TestCNonConnecticutPassThrough:
    """No non-Connecticut row may change, in any column, at all."""

    def test_non_ct_rows_are_bit_identical(self, tmp_path):
        legacy, _ = _one_real_ct_pair()
        non_ct = ["12086010200", "36061000100", "06037101110", "48201010101"]
        path = _nfip_parquet(tmp_path, non_ct + [legacy])
        con = duckdb.connect()
        try:
            before = sq2_core.aggregate_outcome_year(con, path, 2023, True)
            after, _ = sq2_core.aggregate_outcome_year_ct_harmonised(
                con, path, 2023, True, XWALK, CTREL)
        finally:
            con.close()

        b = before[before["fips11"].isin(non_ct)].sort_values("fips11").reset_index(drop=True)
        a = after[after["fips11"].isin(non_ct)].sort_values("fips11").reset_index(drop=True)
        assert set(b["fips11"]) == set(non_ct) and set(a["fips11"]) == set(non_ct)
        for col in _NUMERIC:
            np.testing.assert_array_equal(
                b[col].to_numpy(), a[col].to_numpy(),
                err_msg=f"non-CT column {col} changed")

    def test_a_frame_with_no_connecticut_is_returned_unchanged(self, tmp_path):
        path = _nfip_parquet(tmp_path, ["12086010200", "36061000100"])
        con = duckdb.connect()
        try:
            before = sq2_core.aggregate_outcome_year(con, path, 2023, True)
            after, rep = sq2_core.aggregate_outcome_year_ct_harmonised(
                con, path, 2023, True, XWALK, CTREL)
        finally:
            con.close()
        assert rep["n_ct_legacy"] == 0 and rep["n_ct_mapped"] == 0
        pd.testing.assert_frame_equal(
            before.sort_values("fips11").reset_index(drop=True),
            after.sort_values("fips11").reset_index(drop=True))


# ===========================================================================
# TEST D — denominator agreement
# ===========================================================================
@needs_census
class TestDDenominatorAgreement:
    """The case that used to raise must now pass, and the guard must still be
    capable of raising.

    C20 (95b925a, CL-4.7): the guard compares a UNIT's n_policies (07b's unit
    panel) with this stage's per-code aggregate summed per unit through 07b's
    tract_units map (10_SQ2_threshold._unit_basecheck). What these tests prove is
    unchanged: the Connecticut rename is what makes the two sides meet, and a
    genuine count mismatch still stops the run. Here every code is its own unit,
    keyed by its planning-region (or Florida) code, as 07b writes it."""

    def _base(self, keys: list[str], counts: list[int]) -> pd.DataFrame:
        return pd.DataFrame({
            "unit_id": keys,
            "n_policies": [float(c) for c in counts],
            "county5": [k[:5] for k in keys],
        })

    @staticmethod
    def _units(keys: list[str]) -> pd.DataFrame:
        return pd.DataFrame({"code": keys, "unit_id": keys})

    def test_connecticut_now_agrees(self, tmp_path):
        legacy, planning = _one_real_ct_pair()
        path = _nfip_parquet(tmp_path, [legacy, "12086010200"], per_tract=2)
        con = duckdb.connect()
        try:
            agg, _ = sq2_core.aggregate_outcome_year_ct_harmonised(
                con, path, 2023, True, XWALK, CTREL)
        finally:
            con.close()
        keys = [planning, "12086010200"]
        df = self._base(keys, [2, 2])
        df["n_policies_basecheck"] = tr._unit_basecheck(df, agg, self._units(keys))
        assert df["n_policies_basecheck"].notna().all(), (
            "the CT unit must find its per-code count after harmonisation")
        tr._assert_cer_denominator_agrees(df, 2023, "test")   # must not raise

    def test_without_harmonisation_the_same_case_still_raises(self, tmp_path):
        """Anti-vacuity: proves the test above measures the FIX, not a
        pre-existing match."""
        legacy, planning = _one_real_ct_pair()
        path = _nfip_parquet(tmp_path, [legacy, "12086010200"], per_tract=2)
        con = duckdb.connect()
        try:
            agg_raw = sq2_core.aggregate_outcome_year(con, path, 2023, True)
        finally:
            con.close()
        keys = [planning, "12086010200"]
        df = self._base(keys, [2, 2])
        df["n_policies_basecheck"] = tr._unit_basecheck(df, agg_raw, self._units(keys))
        with pytest.raises(RuntimeError, match="CER denominator divergence"):
            tr._assert_cer_denominator_agrees(df, 2023, "test")

    def test_the_guard_still_catches_a_genuine_count_mismatch(self, tmp_path):
        """The repair must not have blunted the guard: a real disagreement
        between the unit count and the per-code sum must still raise."""
        legacy, planning = _one_real_ct_pair()
        path = _nfip_parquet(tmp_path, [legacy, "12086010200"], per_tract=2)
        con = duckdb.connect()
        try:
            agg, _ = sq2_core.aggregate_outcome_year_ct_harmonised(
                con, path, 2023, True, XWALK, CTREL)
        finally:
            con.close()
        keys = [planning, "12086010200"]
        df = self._base(keys, [99, 2])   # 99 != 2
        df["n_policies_basecheck"] = tr._unit_basecheck(df, agg, self._units(keys))
        with pytest.raises(RuntimeError, match="CER denominator divergence"):
            tr._assert_cer_denominator_agrees(df, 2023, "test")


# ===========================================================================
# TEST E — no silent bad mapping
# ===========================================================================
class TestENoSilentBadMapping:
    """A mapping that would merge two tracts into one key must raise, not sum."""

    def test_a_colliding_mapping_raises(self, tmp_path, monkeypatch):
        path = _nfip_parquet(tmp_path, ["09001010101", "09001010102"])
        # A deliberately NON-injective mapping: both legacy tracts -> one key.
        bad = {"09001010101": "09110010101", "09001010102": "09110010101"}
        monkeypatch.setattr(core_geo, "ct_tract_map", lambda *a, **k: bad)
        con = duckdb.connect()
        try:
            with pytest.raises(AssertionError, match="duplicate tract key"):
                sq2_core.aggregate_outcome_year_ct_harmonised(
                    con, path, 2023, True, "x", "y")
        finally:
            con.close()

    @needs_census
    def test_unmapped_ct_keys_are_reported_as_a_list_never_a_bare_count(self, tmp_path):
        """Water tracts and retired 2010 CT codes legitimately do not map. They
        must be VISIBLE, so a caller can tell "expected" from "went missing"."""
        path = _nfip_parquet(tmp_path, ["09001990000", "12086010200"])
        con = duckdb.connect()
        try:
            _out, rep = sq2_core.aggregate_outcome_year_ct_harmonised(
                con, path, 2023, True, XWALK, CTREL)
        finally:
            con.close()
        assert rep["n_ct_unmapped"] == 1
        assert rep["unmapped_geoids"] == ["09001990000"], (
            "the unmapped set must be enumerated, not summarised")

    @needs_census
    def test_an_unmapped_key_keeps_its_value_and_is_never_dropped_or_nulled(self, tmp_path):
        path = _nfip_parquet(tmp_path, ["09001990000"])
        con = duckdb.connect()
        try:
            out, _ = sq2_core.aggregate_outcome_year_ct_harmonised(
                con, path, 2023, True, XWALK, CTREL)
        finally:
            con.close()
        assert len(out) == 1
        assert out["fips11"].iloc[0] == "09001990000"
        assert int(out["n_policies"].iloc[0]) == 2


# ===========================================================================
# TEST F — both-year consistency
# ===========================================================================
@needs_census
class TestFBothYearConsistency:
    """Both outcome years must receive the same identifier convention, or a
    tract's baseline count and its later-year count describe different tracts."""

    def test_both_years_map_the_same_legacy_key_to_the_same_target(self, tmp_path):
        legacy, planning = _one_real_ct_pair()
        pol = [make_policy(id="a", censusTract=legacy,
                           postFIRMConstructionIndicator=False),
               make_policy(id="b", censusTract=legacy,
                           postFIRMConstructionIndicator=False,
                           policyEffectiveDate=pd.Timestamp("2024-01-01"),
                           policyTerminationDate=pd.Timestamp("2025-01-01"))]
        path = tmp_path / "nfip2.parquet"
        make_df(*pol).to_parquet(path)
        con = duckdb.connect()
        try:
            y0, _ = sq2_core.aggregate_outcome_year_ct_harmonised(
                con, str(path), 2023, True, XWALK, CTREL)
            y1, _ = sq2_core.aggregate_outcome_year_ct_harmonised(
                con, str(path), 2024, False, XWALK, CTREL)
        finally:
            con.close()
        assert y0["fips11"].tolist() == [planning]
        assert y1["fips11"].tolist() == [planning], (
            "the later year must use the SAME harmonised key as the baseline")


# ===========================================================================
# The stage must DECLARE the geography files it now depends on
# ===========================================================================
class TestTheStageDeclaresTheGeographyInputs:
    def test_both_census_files_are_declared_stage_inputs(self):
        names = [os.path.basename(si.path) for si in tr.stage_inputs(_ROOT)]
        assert "tab20_tract20_tract10_natl.txt" in names
        assert core_geo.CT_RELATIONSHIP_FILENAME in names, (
            "without the declaration the staleness guard cannot see the file "
            "the Connecticut sample depends on")

    def test_neither_geography_input_is_optional(self):
        for si in tr.stage_inputs(_ROOT):
            if os.path.basename(si.path) in (
                    "tab20_tract20_tract10_natl.txt",
                    core_geo.CT_RELATIONSHIP_FILENAME):
                assert not si.optional, f"{si.path} must not be optional"
