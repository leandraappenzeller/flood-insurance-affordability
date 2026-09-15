"""
TEST_SQ2_CT_HARMONISATION.PY — the SQ2 threshold path joins Connecticut correctly
=================================================================================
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
from typing import Any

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
    capable of raising."""

    def _base(self, keys: list[str], counts: list[int]) -> pd.DataFrame:
        return pd.DataFrame({
            "fips11": keys,
            "n_policies": [float(c) for c in counts],
            "county5": [k[:5] for k in keys],
        })

    def test_connecticut_now_agrees(self, tmp_path):
        legacy, planning = _one_real_ct_pair()
        path = _nfip_parquet(tmp_path, [legacy, "12086010200"], per_tract=2)
        con = duckdb.connect()
        try:
            agg, _ = sq2_core.aggregate_outcome_year_ct_harmonised(
                con, path, 2023, True, XWALK, CTREL)
        finally:
            con.close()
        # df_base carries the PLANNING-REGION key, exactly as 07 writes it.
        df_base = self._base([planning, "12086010200"], [2, 2])
        merged = df_base.merge(agg, on="fips11", how="left",
                               suffixes=("", "_basecheck"))
        assert merged["n_policies_basecheck"].notna().all(), (
            "the CT row must find its aggregate after harmonisation")
        tr._assert_cer_denominator_agrees(merged, 2023, "test")   # must not raise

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
        df_base = self._base([planning, "12086010200"], [2, 2])
        merged = df_base.merge(agg_raw, on="fips11", how="left",
                               suffixes=("", "_basecheck"))
        with pytest.raises(RuntimeError, match="CER denominator divergence"):
            tr._assert_cer_denominator_agrees(merged, 2023, "test")

    def test_the_guard_still_catches_a_genuine_count_mismatch(self, tmp_path):
        """The repair must not have blunted the guard: a real disagreement
        between the panel count and the fresh aggregate must still raise."""
        legacy, planning = _one_real_ct_pair()
        path = _nfip_parquet(tmp_path, [legacy, "12086010200"], per_tract=2)
        con = duckdb.connect()
        try:
            agg, _ = sq2_core.aggregate_outcome_year_ct_harmonised(
                con, path, 2023, True, XWALK, CTREL)
        finally:
            con.close()
        df_base = self._base([planning, "12086010200"], [99, 2])   # 99 != 2
        merged = df_base.merge(agg, on="fips11", how="left",
                               suffixes=("", "_basecheck"))
        with pytest.raises(RuntimeError, match="CER denominator divergence"):
            tr._assert_cer_denominator_agrees(merged, 2023, "test")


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

    def test_assemble_outcomes_harmonises_both_years(self):
        """Source-level: both aggregate calls in assemble_outcomes must go
        through the harmonised entry point. A single un-harmonised call would
        desync one year's denominator from the other's."""
        import inspect
        src = inspect.getsource(tr.assemble_outcomes)
        assert src.count("aggregate_outcome_year_ct_harmonised(") == 2, (
            "both outcome years must use the harmonised aggregate")
        assert "aggregate_outcome_year(" not in src.replace(
            "aggregate_outcome_year_ct_harmonised(", ""), (
            "assemble_outcomes must not reach the un-harmonised aggregate")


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


# ===========================================================================
# SECTION H6 — the SQ3 H6 / H8b risk-control path joins Connecticut correctly
# ===========================================================================
# D-SQ3-CT (author-approved 2026-08-11). The same defect, in a second caller.
#
# sq3_equity_compat._h6_risk_controls() left-merges sfha_share/prefirm_share onto the
# FIAR panel. Against the UNHARMONISED aggregate the Connecticut side of that
# merge missed completely: raw NFIP carries legacy CT GEOIDs, the panel carries
# planning-region GEOIDs, so 282 tracts arrived as NaN and the per-specification
# dropna() then removed them. Every H6 specification carrying a risk control
# (2_risk, 3_coverage, 2s_risk_2023) therefore excluded the WHOLE of Connecticut,
# and so did H8b — measured 2026-08-11: 282 unmatched, ALL Connecticut
# planning-region, ZERO elsewhere.
#
# Unlike the SQ2 case there was no guard to raise, which is why it survived: a
# left merge that finds nothing produces NaN, and NaN is indistinguishable from
# "this tract genuinely has no risk data" unless something asks. These tests ask.
#
# WHAT IS PINNED HERE, and why each one is needed:
#   H1  source     the caller opts in, and cannot silently opt back out
#   H2  geography  CT planning-region panel keys actually join the aggregate
#   H3  scientific adding risk controls removes NO tract for a GEOID reason
#   H4  ladder     the three primary specifications share ONE tract set
#   H5  vintage    the 2023 sensitivity path is verified separately, not assumed
#
# H3 is the one that matters. It states the SCIENTIFIC requirement rather than
# the implementation: a test that only checked the function name would pass
# against any future re-implementation that reintroduced the loss by another
# route. The source checks (H1) are kept as a cheap second line, never the only
# line.

# MOVED 2026-08-19 (Equity reconstruction). `_h6_risk_controls` and the
# Equity sample assembly now live in sq3_equity_compat.py, the layer the
# unchanged SQ3 companions read them through. The RULE this file pins is
# unchanged: whichever module owns the risk aggregate must reach it through
# the CT-harmonised wrapper and must not hand-roll a CT mapping of its own.
_EQ_PATH = os.path.join(_SRC, "sq3_equity_compat.py")
# The FIAR-decomposition estimation frame moved out of 12 on 2026-08-13, when the
# premium/income/FIAR analysis stopped being a primary SQ3 hypothesis and became
# a supplementary appendix (docs/decisions_sq4.md, D-H6C-APPENDIX). The FRAME is
# what these tests need — it is where the risk-control merge lands — so they
# follow it to 12c. The RISK CONTROLS themselves did not move: `_h6_risk_controls`
# is still 12's, because H8b calls it there, and the H1 source checks below still
# read it out of 12. Nothing about the Connecticut defect or its repair changed.
_AP_PATH = os.path.join(_SRC, "11c_SQ3_appendix_fiar_decomposition.py")
_NFIP_REAL = os.path.join(_ROOT, "data", "processed", "nfip_sfh_analysis.parquet")


def _load_module(path: str, alias: str):
    spec = importlib.util.spec_from_file_location(alias, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[alias] = mod
    spec.loader.exec_module(mod)
    return mod


eq = _load_module(_EQ_PATH, "_sq4_equity_ct_test")
ap = _load_module(_AP_PATH, "_sq4_appendix_ct_test")

_FIAR_REAL = os.path.join(_ROOT, "data", "processed",
                          f"fiar_tract_B19013_{eq.YEAR}.parquet")

needs_real_pipeline = pytest.mark.skipif(
    not (os.path.exists(_NFIP_REAL) and os.path.exists(_FIAR_REAL)
         and os.path.exists(XWALK) and os.path.exists(CTREL)),
    reason="real NFIP / FIAR / Census files not present")


@pytest.fixture(scope="module")
def real_aggregates():
    """(unharmonised, harmonised) real 2024 aggregates, built ONCE.

    Real data rather than a synthetic fixture because the property under test is
    that the LIVE panel's Connecticut keys join the LIVE aggregate. A synthetic
    pair proves the rename works — TEST A already does that — not that the two
    real files agree on a convention."""
    con = duckdb.connect()
    try:
        raw = sq2_core.aggregate_outcome_year(con, _NFIP_REAL, eq.YEAR, True)
        fixed, _rep = sq2_core.aggregate_outcome_year_ct_harmonised(
            con, _NFIP_REAL, eq.YEAR, True, XWALK, CTREL)
    finally:
        con.close()
    return raw, fixed


@pytest.fixture(scope="module")
def fiar_keys():
    s = pd.read_parquet(_FIAR_REAL, columns=["fips11"])["fips11"]
    return set(s.astype(str).str.zfill(11))


@pytest.fixture(scope="module")
def h6_frame():
    """The repaired H6 estimation frame, built ONCE for the whole module.

    prepare_analysis_universe() + build_decomposition_sample() is the expensive
    part of this file; H3 and H4 both need it and neither mutates it."""
    du, _info = eq.prepare_analysis_universe()
    frame, _i = ap.build_decomposition_sample(du)
    return frame


def _spec_tract_set(frame, spec_id):
    """The tract set one specification actually estimates on."""
    controls = {s[0]: s[2] for s in ap.DECOMP_SPECS}[spec_id]
    return set(frame.dropna(subset=["poverty_pct"] + controls)["fips"])


def _ct_split(keys):
    """(planning-region CT keys, legacy CT keys) out of *keys*."""
    ct = {k for k in keys if k.startswith(core_geo.CT_STATE_FIPS)}
    pr = {k for k in ct if k[:5] in core_geo.CT_PLANNING_REGION_FIPS}
    return pr, ct - pr


# ---------------------------------------------------------------------------
# H1 — the caller opts in (source level; a second line, not the only line)
# ---------------------------------------------------------------------------
class TestH1TheH6CallerOptsIn:
    def test_h6_risk_controls_uses_the_harmonised_entry_point(self):
        import inspect
        src = inspect.getsource(eq._h6_risk_controls)
        assert "aggregate_outcome_year_ct_harmonised(" in src, (
            "sq3_equity_compat._h6_risk_controls must reach the CT-harmonised "
            "aggregate; without it every Connecticut join silently returns NaN")

    def test_h6_risk_controls_does_not_reach_the_unharmonised_aggregate(self):
        import inspect
        src = inspect.getsource(eq._h6_risk_controls)
        stripped = src.replace("aggregate_outcome_year_ct_harmonised(", "")
        assert "aggregate_outcome_year(" not in stripped, (
            "a surviving un-harmonised call would reintroduce the 282-tract "
            "Connecticut loss")

    def test_the_stage_declares_both_geography_files(self):
        names = [os.path.basename(si.path) for si in eq.stage_inputs(_ROOT)]
        assert "tab20_tract20_tract10_natl.txt" in names
        assert core_geo.CT_RELATIONSHIP_FILENAME in names, (
            "the H6 sample now depends on the Connecticut relationship file, so "
            "the staleness guard must be able to see it")

    def test_neither_geography_input_is_optional(self):
        for si in eq.stage_inputs(_ROOT):
            if os.path.basename(si.path) in (
                    "tab20_tract20_tract10_natl.txt",
                    core_geo.CT_RELATIONSHIP_FILENAME):
                assert not si.optional, f"{si.path} must not be optional"

    def test_no_second_ct_recoder_was_added_to_the_sq4_stage(self):
        """The repair is an opt-in to the ONE mapping, not a local copy of it.

        core_geo owns the legacy -> planning-region mapping. A second recoder in
        sq3_equity_compat — a dict, a str.replace on county codes, a hardcoded tract
        list — would be a second place for the convention to drift."""
        with open(_EQ_PATH, encoding="utf-8") as fh:
            src = fh.read()
        for banned in ("harmonize_ct_tracts(", "ct_tract_map(", "build_ct_tract_map("):
            assert banned not in src, (
                f"sq3_equity_compat must not call {banned} itself — it opts into "
                f"sq2_core's harmonised aggregate, which owns that call")
        for legacy_prefix in sorted(core_geo.CT_LEGACY_COUNTY_FIPS):
            for quote in ('"', "'"):
                literal = quote + legacy_prefix + "0"
                assert literal not in src, (
                    f"sq3_equity_compat appears to hardcode a legacy CT tract GEOID "
                    f"({legacy_prefix}...); the mapping belongs to core_geo")


# ---------------------------------------------------------------------------
# H2 — the live panel's Connecticut keys join the live aggregate
# ---------------------------------------------------------------------------
@needs_real_pipeline
@pytest.mark.integration
class TestH2TheConnecticutJoinOnRealData:
    def test_without_the_repair_exactly_the_ct_planning_region_tracts_miss(
            self, real_aggregates, fiar_keys):
        """Anti-vacuity: the defect is real, and it is Connecticut-only.

        If this ever stops failing on the raw aggregate, the premise of the
        repair has changed and the tests below are measuring nothing."""
        raw, _fixed = real_aggregates
        missing = fiar_keys - set(raw["fips11"])
        pr, _legacy = _ct_split(missing)
        assert missing, "the un-harmonised aggregate no longer loses any panel tract"
        assert missing == pr, (
            f"the un-harmonised loss is not purely CT planning-region: "
            f"{len(missing - pr)} other tract(s), e.g. {sorted(missing - pr)[:5]}")

    def test_after_the_repair_no_panel_tract_lacks_risk_controls_for_geography(
            self, real_aggregates, fiar_keys):
        _raw, fixed = real_aggregates
        missing = fiar_keys - set(fixed["fips11"])
        assert not missing, (
            f"{len(missing)} FIAR-panel tract(s) still have no row in the "
            f"harmonised risk-control aggregate: {sorted(missing)[:8]}")

    def test_no_non_ct_tract_was_ever_the_problem(self, real_aggregates, fiar_keys):
        raw, _fixed = real_aggregates
        missing = fiar_keys - set(raw["fips11"])
        non_ct = {m for m in missing if not m.startswith(core_geo.CT_STATE_FIPS)}
        assert not non_ct, (
            f"{len(non_ct)} non-Connecticut tract(s) also miss, so the repair "
            f"does not fully explain the loss: {sorted(non_ct)[:5]}")

    def test_the_rename_changes_no_non_ct_key(self, real_aggregates):
        raw, fixed = real_aggregates
        r = raw[~raw["fips11"].str.startswith(core_geo.CT_STATE_FIPS)]
        f = fixed[~fixed["fips11"].str.startswith(core_geo.CT_STATE_FIPS)]
        assert set(r["fips11"]) == set(f["fips11"])
        assert len(r) == len(f)

    def test_the_rename_introduces_no_duplicate_tract_row(self, real_aggregates):
        _raw, fixed = real_aggregates
        dup = fixed["fips11"].duplicated()
        assert not bool(dup.any()), (
            f"{int(dup.sum())} duplicate tract key(s) after the rename: "
            f"{sorted(fixed.loc[dup, 'fips11'].unique())[:8]} — two aggregates "
            f"would be claiming one tract")

    def test_connecticut_state_totals_are_conserved_by_the_rename(self, real_aggregates):
        """A key rename must move identifiers, never quantities.

        Checked on the POLICY-WEIGHTED NUMERATORS of the two share controls, not
        on the shares themselves: a share is a mean, and the informative question
        is whether the underlying policy counts survived."""
        raw, fixed = real_aggregates
        r = raw[raw["fips11"].str.startswith(core_geo.CT_STATE_FIPS)]
        f = fixed[fixed["fips11"].str.startswith(core_geo.CT_STATE_FIPS)]
        assert len(r) == len(f), "the rename created or dropped a Connecticut row"
        assert float(r["n_policies"].sum()) == float(f["n_policies"].sum())
        for share in ("sfha_share", "prefirm_share"):
            num_r = float((r[share] * r["n_policies"]).sum())
            num_f = float((f[share] * f["n_policies"]).sum())
            assert abs(num_r - num_f) < 1e-6, (
                f"Connecticut {share} policy numerator moved under a pure "
                f"rename: {num_r} -> {num_f}")

    def test_the_returned_schema_matches_the_h6_contract(self, real_aggregates):
        _raw, fixed = real_aggregates
        for col in ("fips11", "sfha_share", "prefirm_share"):
            assert col in fixed.columns, f"H6 reads {col} off this frame"


# ---------------------------------------------------------------------------
# H3 — THE SCIENTIFIC GUARD
# ---------------------------------------------------------------------------
@needs_real_pipeline
@pytest.mark.integration
class TestH3RiskControlsRemoveNoTractForAGeographyReason:
    """Adding H6 risk controls must not remove a tract SOLELY because its
    Connecticut GEOID uses the planning-region convention.

    This is the requirement, stated independently of how it is met. It would
    catch the original defect, and it would also catch a future re-implementation
    that reintroduced the loss by a different route — which a function-name check
    would not."""

    def test_connecticut_planning_region_tracts_survive_every_risk_spec(
            self, h6_frame, fiar_keys):
        pr, _legacy = _ct_split(fiar_keys)
        base = _spec_tract_set(h6_frame, "1_raw")
        in_base = pr & base
        assert in_base, "no CT planning-region tract reaches even the base spec"
        for spec_id in ("2_risk", "3_coverage", "2s_risk_2023"):
            lost = in_base - _spec_tract_set(h6_frame, spec_id)
            assert not lost, (
                f"{len(lost)} Connecticut planning-region tract(s) dropped out of "
                f"H6 spec '{spec_id}' relative to the base specification: "
                f"{sorted(lost)[:8]}. Adding risk controls must not remove a "
                f"tract for a GEOID-convention reason.")

    def test_every_risk_control_is_observed_for_connecticut(self, h6_frame, fiar_keys):
        """The complement of the test above: not merely 'not dropped', but
        actually carrying a value rather than a silently imputed one."""
        pr, _legacy = _ct_split(fiar_keys)
        ct = h6_frame[h6_frame["fips"].isin(pr)]
        assert len(ct) > 0
        for col in ap.DECOMP_RISK_CONTROLS + ap.DECOMP_RISK_CONTROLS_2023:
            n_missing = int(ct[col].isna().sum())
            assert n_missing == 0, (
                f"{n_missing} of {len(ct)} Connecticut planning-region tracts "
                f"have no {col}")


# ---------------------------------------------------------------------------
# H4 — the primary ladder shares one tract set
# ---------------------------------------------------------------------------
@needs_real_pipeline
@pytest.mark.integration
class TestH4ThePrimaryLadderIsOneSample:
    """The figure reads the three primary specifications SEQUENTIALLY, as an
    attenuation. That reading is only sound if the samples are the same.

    Nothing forces this: no dropna is taken over the union of all controls. It
    is an OBSERVED consequence of the repair — before it, spec 1 held 24,852
    tracts and specs 2/3 held 24,570, so the first step of the ladder mixed three
    added controls with the removal of an entire state. If a future change makes
    the ladder ragged again, that is a real finding about the attenuation and
    this test should fail rather than be relaxed."""

    def test_the_three_primary_specifications_use_the_same_tracts(self, h6_frame):
        _ladder = ("1_raw", "2_risk", "3_coverage")
        sets = {s: _spec_tract_set(h6_frame, s) for s in _ladder}
        base = sets[_ladder[0]]
        for spec_id in _ladder[1:]:
            only_base = base - sets[spec_id]
            only_spec = sets[spec_id] - base
            assert not only_base and not only_spec, (
                f"the H6 ladder is not a common sample at '{spec_id}': "
                f"{len(only_base)} tract(s) only in the base spec "
                f"(e.g. {sorted(only_base)[:5]}), {len(only_spec)} only here. "
                f"The sequential attenuation would then mix a specification "
                f"change with a sample change.")


# ---------------------------------------------------------------------------
# H5 — the 2023 vintage path, verified separately
# ---------------------------------------------------------------------------
@needs_real_pipeline
@pytest.mark.integration
class TestH5TheVintageSensitivityPathIsAlsoHarmonised:
    """The 2023 risk controls are a SECOND call with its own year argument. That
    the 2024 call is harmonised is not evidence about the 2023 one, so it is
    asked directly rather than inferred."""

    def test_the_2023_aggregate_misses_only_panel_tracts_without_2023_stock(self, fiar_keys):
        """REPAIRED 2026-09-15 (C4-R); was
        test_the_2023_aggregate_also_covers_every_panel_tract.

        THE OLD PREMISE WAS NEVER GUARANTEED BY CONSTRUCTION. The FIAR panel is
        the 2024 cross-section; the 2023 aggregate is a GROUP BY censusTract over
        nfip_sfh_analysis under the 2023 in-force predicate. A tract whose only
        analysis-level policies are 2024 ones is in the panel and, correctly, not
        in the 2023 aggregate. Traced in C4-R (d3b v2, author run 2026-09-15): tract
        35047957601 (San Miguel County, NM) has 4 raw records in force at
        2023-12-31; all 4 reach nfip_sfh_primary and satisfy the predicate there,
        and all 4 are removed by stage-03 filter 20 (primaryResidenceIndicator =
        true; they carry False), so nfip_sfh_analysis holds 0 in force at
        2023-12-31 and 10 at 2024-12-31.

        THE TRUE INVARIANT, derived at runtime, never hardcoded: the panel tracts
        ABSENT from the 2023 aggregate are EXACTLY the panel tracts with zero
        analysis-level in-force policies at the 2023 snapshot. The right-hand side
        is computed independently of the wrapper under test: each panel key is
        mapped BACK to the raw NFIP key (the inverse of core_geo's Connecticut
        bijection; identity elsewhere) and looked up in the distinct censusTract
        values of nfip_sfh_analysis under sq2_core.in_force_sql(2023), the single
        in-force definition. A harmonisation regression — a Connecticut tract
        missing for a key reason rather than a stock reason — appears on the
        left and not on the right, and fails.

        NON-VACUITY: measured on 2026-09-15 (d3b v2, run-B artefacts) both sides
        are exactly {35047957601}. An empty set on both sides would also pass,
        which is why the measured state is recorded here rather than asserted.
        """
        year = ap.DECOMP_RISK_VINTAGE_SENSITIVITY_YEAR
        con = duckdb.connect()
        try:
            fixed, _rep = sq2_core.aggregate_outcome_year_ct_harmonised(
                con, _NFIP_REAL, year, True, XWALK, CTREL)
            stock = con.execute(
                f"SELECT DISTINCT censusTract FROM "
                f"read_parquet('{_NFIP_REAL.replace(chr(92), '/')}') "
                f"WHERE {sq2_core.in_force_sql(year)}").df()["censusTract"]
        finally:
            con.close()
        stock_keys = set(stock.astype(str).str.split(".").str[0].str.zfill(11))
        to_raw = {new: old for old, new in core_geo.ct_tract_map(XWALK, CTREL).items()}
        missing = fiar_keys - set(fixed["fips11"])
        zero_stock = {k for k in fiar_keys if to_raw.get(k, k) not in stock_keys}
        assert missing == zero_stock, (
            f"the {year}-vintage risk-control aggregate misses panel tracts that DO "
            f"have {year} analysis-level stock "
            f"({sorted(missing - zero_stock)[:8]}), or keeps tracts that have none "
            f"({sorted(zero_stock - missing)[:8]}). Absent: {sorted(missing)[:8]}; "
            f"zero {year} stock: {sorted(zero_stock)[:8]}")

    def test_the_vintage_call_passes_its_own_year_through(self):
        """The suffix path must not silently re-read the primary year."""
        import inspect
        src = inspect.getsource(ap.build_decomposition_sample)
        assert "DECOMP_RISK_VINTAGE_SENSITIVITY_YEAR" in src, (
            "the 2023 sensitivity must ask _h6_risk_controls for its own year")
