"""
tests/test_ct_geography.py — the Connecticut tract rename is a rename
=====================================================================
WHAT THIS PROVES, AND WHY EACH PART IS HERE.

`core_geo` renames Connecticut's legacy county-based tract GEOIDs to the 2022
planning-region GEOIDs so the NFIP records can join the ACS and NRI universes.
The whole claim is that this is an IDENTIFIER SUBSTITUTION and nothing else. A
substitution that quietly allocated, aggregated or dropped anything would look
exactly like a working fix from the outside, so the claim is tested rather than
asserted:

  1. THE MAPPING IS FORCED, not chosen. The two official Census tract universes
     have identical, individually-unique tract-code sets, so exactly one pairing
     exists. If that ever stops holding, build_ct_tract_map must raise instead of
     mapping a subset.
  2. IT IS A BIJECTION. 879 sources, 879 distinct targets — so no two legacy
     tracts can ever land on one key, which is what makes "no aggregation"
     structurally true rather than a promise.
  3. CONSERVATION. Additive NFIP quantities are identical before and after, at
     EXACT equality. No tolerance is granted: a rename performs no arithmetic, so
     there is nothing for a tolerance to absorb.
  4. NON-CT INVARIANCE. Every row outside Connecticut is returned bit-identical.
     This is the property that lets the rename be applied to a national frame,
     and the one a careless implementation would break.
  5. THE WATER TRACTS STAY OUT, and stay empty. They are the only tracts whose
     successor is not forced; excluding them is only harmless while they carry
     nothing, so that is checked against the live panel rather than assumed.
  6. BOTH PATHS USE THE SAME MAPPING. 07 and 10_SQ2_indicators are the two
     places a tract key is finalised; two copies of a geography rule is how they
     would come to disagree about which tracts exist.

RESIDUAL-VINTAGE ROUTING (added 2026-08-08). A Connecticut tract can carry TWO
independent problems at once: a legacy county-equivalent identifier, and a
retired 2010 tract code. The classifier used to assign the first matching
category and so erased the second, which kept four such tracts out of the
vintage rescue that already knew how to resolve them. The tests below pin the
properties that fix depends on:

  7. THE TWO PROPERTIES ARE INDEPENDENT, and a tract carrying both reaches the
     vintage rescue rather than being absorbed by the CT category.
  8. THE ORDER IS FORCED. A retired 2010 CT code is not in core_geo's bijection,
     so the vintage relationship must run first and core_geo second. Applying
     them the other way round is a no-op that leaves a GEOID no ACS file holds.
  9. NOTHING OUTSIDE CONNECTICUT MOVES, including the classification of every
     non-CT unmatched tract.
 10. THE COUNTING UNIT IS THE PROJECT'S. Under the canonical
     IN_FORCE_MODE = "snapshot" one record is a POLICY IN FORCE, and new CT
     output says so through counting_unit_label() rather than spelling a
     competing definition.

Tests that need the real Census files are skipped, loudly, when those files are
absent — data/ is gitignored, so a fresh clone has no inputs. Everything that can
be proven on a fixture is proven on a fixture and never skips.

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
PANEL = os.path.join(_PROC, "dyn_panel_tract.parquet")

_have_census = os.path.exists(XWALK) and os.path.exists(CTREL)
needs_census = pytest.mark.skipif(
    not _have_census,
    reason=(f"needs the two official Census files ({os.path.basename(XWALK)}, "
            f"{core_geo.CT_RELATIONSHIP_FILENAME}) in data/raw; data/ is "
            f"gitignored, so a fresh clone has neither"))
needs_panel = pytest.mark.skipif(
    not os.path.exists(PANEL),
    reason="needs data/processed/dyn_panel_tract.parquet (run 10_SQ2_indicators)")


def _load_stage(filename: str, alias: str):
    spec = importlib.util.spec_from_file_location(
        alias, os.path.join(_SRC, filename))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ===========================================================================
# FIXTURE: two synthetic "official universes" with the same structure as the
# real ones. Everything provable without the real files is proven here.
# ===========================================================================
def _write_fixture(tmp_path, *, legacy_codes, new_codes, water_legacy=("990000",),
                   water_new=("990000", "990100"), dup_new_code=None):
    """Write a crosswalk-shaped and a CT-relationship-shaped file.

    *dup_new_code* adds a SECOND new-side tract carrying an existing tract code
    under a different planning region. That is the shape a real duplicate takes;
    appending the code again cannot produce one here, because the fixture picks
    the region by row index and the two rows would collapse to one GEOID."""
    xw = tmp_path / "tab20.txt"
    rows = ["|".join(["GEOID_TRACT_20", "AREALAND_TRACT_20", "AREAWATER_TRACT_20"])]
    for i, code in enumerate(list(legacy_codes) + list(water_legacy)):
        county = "09001" if i % 2 == 0 else "09003"
        rows.append("|".join([f"{county}{code}", str(1000 + i), str(50 + i)]))
    rows.append("|".join(["36061000100", "999", "9"]))        # a non-CT row
    xw.write_text("\n".join(rows), encoding="utf-8")

    ct = tmp_path / "ctrel.txt"
    rows = ["|".join(["GEOID_TRACT_22", "AREALAND_TRACT_22", "AREAWATER_TRACT_22"])]
    for i, code in enumerate(list(new_codes) + list(water_new)):
        region = "09110" if i % 2 == 0 else "09120"
        rows.append("|".join([f"{region}{code}", str(1000 + i), str(50 + i)]))
    if dup_new_code is not None:
        rows.append("|".join([f"09190{dup_new_code}", "77", "7"]))
    ct.write_text("\n".join(rows), encoding="utf-8")
    return str(xw), str(ct)


_CODES = [f"{n:06d}" for n in (100100, 100200, 100300, 200100, 200200)]


class TestTheMappingIsForcedNotChosen:
    """Requirement 1. The builder must refuse anything it would have to guess."""

    def test_identical_unique_code_sets_build_a_map(self, tmp_path):
        xw, ct = _write_fixture(tmp_path, legacy_codes=_CODES, new_codes=_CODES)
        # CT_EXPECTED_TRACT_PAIRS pins the real universe, so the fixture asserts
        # the four structural conditions directly through the builder's raises.
        with pytest.raises(ValueError, match="expected .* tract pairs, built 5"):
            core_geo.build_ct_tract_map(xw, ct)

    def test_duplicate_code_in_the_legacy_universe_raises(self, tmp_path):
        dup = _CODES + [_CODES[0]]
        xw, ct = _write_fixture(tmp_path, legacy_codes=dup, new_codes=dup)
        with pytest.raises(ValueError, match="not unique in the 2020 universe"):
            core_geo.build_ct_tract_map(xw, ct)

    def test_duplicate_code_in_the_new_universe_raises(self, tmp_path):
        xw, ct = _write_fixture(tmp_path, legacy_codes=_CODES, new_codes=_CODES,
                                dup_new_code=_CODES[1])
        with pytest.raises(ValueError, match="not unique in the 2022 universe"):
            core_geo.build_ct_tract_map(xw, ct)

    def test_differing_code_sets_raise_instead_of_mapping_a_subset(self, tmp_path):
        xw, ct = _write_fixture(tmp_path, legacy_codes=_CODES,
                                new_codes=_CODES[:-1] + ["999999"])
        with pytest.raises(ValueError, match="tract-code sets differ"):
            core_geo.build_ct_tract_map(xw, ct)

    def test_the_error_names_the_offending_codes(self, tmp_path):
        """A failure that says only 'sets differ' cannot be acted on."""
        xw, ct = _write_fixture(tmp_path, legacy_codes=_CODES,
                                new_codes=_CODES[:-1] + ["999999"])
        with pytest.raises(ValueError) as e:
            core_geo.build_ct_tract_map(xw, ct)
        assert "200200" in str(e.value) or "999999" in str(e.value)


@needs_census
class TestTheRealMapping:
    """Requirements 1 and 2, against the two official Census files."""

    def test_builds_and_is_a_bijection(self):
        m = core_geo.ct_tract_map(XWALK, CTREL)
        assert len(m) == core_geo.CT_EXPECTED_TRACT_PAIRS == 879
        assert len(set(m.values())) == len(m), "not injective"

    def test_every_source_is_a_legacy_county_and_every_target_a_region(self):
        m = core_geo.ct_tract_map(XWALK, CTREL)
        assert {k[:5] for k in m} <= core_geo.CT_LEGACY_COUNTY_FIPS
        assert {v[:5] for v in m.values()} <= core_geo.CT_PLANNING_REGION_FIPS

    def test_no_tract_maps_to_itself(self):
        m = core_geo.ct_tract_map(XWALK, CTREL)
        assert not [k for k, v in m.items() if k == v]

    def test_the_water_tracts_are_excluded(self):
        m = core_geo.ct_tract_map(XWALK, CTREL)
        for gid in core_geo.ct_water_tract_geoids():
            assert gid not in m, (
                f"{gid} is in the mapping; it is one of the four tracts whose "
                "successor is NOT forced and must stay out")

    def test_the_map_is_deterministic(self):
        a = core_geo.build_ct_tract_map(XWALK, CTREL)
        b = core_geo.build_ct_tract_map(XWALK, CTREL)
        assert a == b

    def test_tract_code_is_preserved_but_was_not_the_algorithm(self):
        """The six-digit code survives every pair. That is a CONSEQUENCE of the
        forced bijection, and it is recorded here so a future reader can see the
        two independent facts agree — not so the mapping can be replaced by a
        string operation."""
        m = core_geo.ct_tract_map(XWALK, CTREL)
        assert all(k[5:] == v[5:] for k, v in m.items())


class TestNonConnecticutIsUntouched:
    """Requirement 4. The property that makes it safe on a national frame."""

    @needs_census
    def test_every_non_ct_value_is_returned_bit_identical(self):
        rng = np.random.default_rng(0)
        states = ["01", "06", "12", "36", "48", "50", "72", "02"]
        vals = [f"{rng.choice(states)}{rng.integers(0, 999):03d}{rng.integers(0, 999999):06d}"
                for _ in range(2000)]
        s = pd.Series(vals)
        out, rep = core_geo.harmonize_ct_tracts(s, XWALK, CTREL)
        pd.testing.assert_series_equal(out, s, check_names=False)
        assert rep["n_ct_legacy"] == 0
        assert rep["n_non_ct"] == len(s)

    @needs_census
    def test_a_planning_region_geoid_is_left_alone(self):
        """Idempotence. Applying the rename twice must equal applying it once,
        or a re-run of a stage would corrupt an already-harmonised key."""
        m = core_geo.ct_tract_map(XWALK, CTREL)
        once = pd.Series(sorted(m.values())[:50])
        twice, rep = core_geo.harmonize_ct_tracts(once, XWALK, CTREL)
        pd.testing.assert_series_equal(twice, once, check_names=False)
        assert rep["n_ct_legacy"] == 0

    @needs_census
    def test_an_unmappable_ct_geoid_is_kept_not_dropped(self):
        """A 2010-vintage CT code and a water tract have no planning-region
        identity. They must come back unchanged — never NaN, never missing."""
        s = pd.Series(["09001990000", "09001020300", "09001010101"])
        out, rep = core_geo.harmonize_ct_tracts(s, XWALK, CTREL)
        assert out.iloc[0] == "09001990000"
        assert out.iloc[1] == "09001020300"
        assert out.iloc[2].startswith("091")
        assert out.notna().all()
        assert rep["n_ct_unmapped"] == 2
        assert set(rep["unmapped_geoids"]) == {"09001990000", "09001020300"}


@needs_census
class TestConservationUnderTheRename:
    """Requirement 3. Exact equality, no tolerance."""

    @staticmethod
    def _frame(n=400, seed=7):
        rng = np.random.default_rng(seed)
        m = core_geo.ct_tract_map(XWALK, CTREL)
        ct_ids = sorted(m)[:n // 2]
        other = [f"36{rng.integers(1, 999):03d}{rng.integers(1, 999999):06d}"
                 for _ in range(n - len(ct_ids))]
        return pd.DataFrame({
            "fips11": ct_ids + other,
            "n_policies": rng.integers(0, 500, n).astype(float),
            "cov_sum": rng.integers(0, 10 ** 8, n).astype(float),
            "ded_k_sum": rng.integers(0, 10 ** 6, n).astype(float),
        })

    @pytest.mark.parametrize("col", ["n_policies", "cov_sum", "ded_k_sum"])
    def test_additive_totals_are_exactly_equal(self, col):
        df = self._frame()
        before = float(df[col].sum())
        df2 = df.copy()
        df2["fips11"], _ = core_geo.harmonize_ct_tracts(df2["fips11"], XWALK, CTREL)
        after = float(df2[col].sum())
        assert after == before, f"{col} moved by {after - before!r}"

    def test_row_count_and_every_value_survive(self):
        df = self._frame()
        df2 = df.copy()
        df2["fips11"], _ = core_geo.harmonize_ct_tracts(df2["fips11"], XWALK, CTREL)
        assert len(df2) == len(df)
        for col in ("n_policies", "cov_sum", "ded_k_sum"):
            np.testing.assert_array_equal(df2[col].to_numpy(), df[col].to_numpy())

    def test_keys_stay_unique_so_nothing_can_be_aggregated(self):
        """The structural version of 'no aggregation': if the harmonised keys are
        still unique, a later groupby cannot merge two tracts into one."""
        df = self._frame()
        assert df["fips11"].is_unique
        out, _ = core_geo.harmonize_ct_tracts(df["fips11"], XWALK, CTREL)
        assert out.is_unique


@needs_census
@needs_panel
class TestAgainstTheLivePanel:
    """Requirement 5, and the end-to-end numbers the diagnostic reported."""

    @staticmethod
    def _ct_panel():
        df = pd.read_parquet(PANEL)
        df["fips11_2020"] = df["fips11_2020"].astype(str)
        return df[df["fips11_2020"].str[:2] == "09"].copy()

    def test_the_water_tracts_carry_nothing(self):
        """Excluding them is only harmless while this holds. Checked against the
        data, because 'they are water tracts' is a reason to expect it, not
        evidence that it is so."""
        df = pd.read_parquet(PANEL)
        df["fips11_2020"] = df["fips11_2020"].astype(str)
        water = df[df["fips11_2020"].isin(core_geo.ct_water_tract_geoids())]
        additive = [c for c in df.columns
                    if c.startswith(("n_policies", "n_contents", "n_ded_",
                                     "cov_sum", "ded_b_sum", "ded_c_sum",
                                     "ded_k_sum"))]
        for col in additive:
            assert float(water[col].fillna(0).sum()) == 0.0, (
                f"water tract carries {col}; the exclusion is no longer harmless "
                "and an allocation decision is required")

    def test_every_ct_panel_tract_is_a_harmonised_identity(self):
        """REWORKED 2026-09-15 (C4-R); was test_every_ct_panel_tract_maps.

        That test fed the panel's CT keys to harmonize_ct_tracts and required all
        of them to be renamed. Its premise was that the panel carries LEGACY keys.
        In run B it does not: the panel's CT keys are already planning-region
        GEOIDs, so the rename found 0 legacy keys among 715 CT rows and failed
        0 != 715 — on a panel that is correct, not on a defect.

        The protective intent is unchanged and is asserted directly: no legacy
        county key survives into the panel (the four water tracts aside, which the
        mapping excludes by design), every other CT key is a target of the forced
        bijection, and harmonising the panel a second time renames nothing.
        """
        ct = self._ct_panel()
        keys = ct["fips11_2020"]
        water = core_geo.ct_water_tract_geoids()
        legacy_left = sorted(set(keys[keys.str[:5].isin(core_geo.CT_LEGACY_COUNTY_FIPS)])
                             - water)
        assert not legacy_left, (
            f"{len(legacy_left)} legacy CT county keys survived into the panel, "
            f"e.g. {legacy_left[:5]}")
        mapping = core_geo.ct_tract_map(XWALK, CTREL)
        not_a_target = sorted(set(keys) - water - set(mapping.values()))
        assert not not_a_target, (
            f"{len(not_a_target)} CT panel keys are not a planning-region identity of "
            f"the bijection, e.g. {not_a_target[:5]}")
        out, rep = core_geo.harmonize_ct_tracts(keys, XWALK, CTREL, mapping=mapping)
        assert rep["n_ct_mapped"] == 0
        assert (out.to_numpy() == keys.to_numpy()).all()

    def test_harmonised_keys_join_the_acs_and_nri_universes(self):
        """The point of the whole exercise, on live data."""
        ct = self._ct_panel()
        out, _ = core_geo.harmonize_ct_tracts(ct["fips11_2020"], XWALK, CTREL)
        for name in ("acs_analysis_2023.parquet", "acs_analysis_2024.parquet",
                     "nri_flood_index_tract.parquet"):
            path = os.path.join(_PROC, name)
            if not os.path.exists(path):
                pytest.skip(f"{name} not present")
            ids = set(pd.read_parquet(path, columns=["fips11"])["fips11"].astype(str))
            missing = sorted(set(out) - ids)
            assert not missing, f"{len(missing)} harmonised CT keys absent from {name}"

    def test_the_legacy_keys_join_nothing(self):
        """Anti-vacuity: without the rename the join fails completely, so the
        test above is measuring the fix and not a pre-existing match.

        REWORKED 2026-09-15 (C4-R). This used to intersect the panel's own keys
        with the ACS universe and expect nothing, which only means "legacy keys
        join nothing" while the panel carries legacy keys. It no longer does (see
        test_every_ct_panel_tract_is_a_harmonised_identity), so the intersection
        was the full CT set and the test failed with the premise message. The
        legacy keys are now DERIVED: each panel key's pre-image under the
        bijection, i.e. exactly the key that tract would carry without the rename.
        """
        ct = self._ct_panel()
        acs = os.path.join(_PROC, "acs_analysis_2024.parquet")
        if not os.path.exists(acs):
            pytest.skip("acs_analysis_2024.parquet not present")
        mapping = core_geo.ct_tract_map(XWALK, CTREL)
        inverse = {new: old for old, new in mapping.items()}
        keys = set(ct["fips11_2020"]) - core_geo.ct_water_tract_geoids()
        legacy = {inverse[k] for k in keys if k in inverse}
        assert legacy and len(legacy) == len(keys), (
            "not every CT panel key has a legacy pre-image; "
            "test_every_ct_panel_tract_is_a_harmonised_identity says which")
        assert all(k[:5] in core_geo.CT_LEGACY_COUNTY_FIPS for k in legacy)
        ids = set(pd.read_parquet(acs, columns=["fips11"])["fips11"].astype(str))
        assert not (legacy & ids), (
            "legacy CT keys already match the ACS universe — the premise of this "
            "whole change no longer holds")


@needs_census
class TestBothPipelinePathsUseTheSameMapping:
    """Requirement 6. Neither stage may carry its own copy of the rule."""

    def test_neither_stage_redefines_the_legacy_county_set(self):
        for filename in ("07_acs_nfip_match.py", "10_SQ2_indicators.py"):
            src = open(os.path.join(_SRC, filename), encoding="utf-8").read()
            body = "\n".join(ln for ln in src.splitlines()
                             if not ln.lstrip().startswith("#"))
            assert '"09001", "09003", "09005"' not in body, (
                f"{filename} hard-codes the CT county list again; it must come "
                "from core_geo so the two paths cannot drift")
            assert "import core_geo" in src, f"{filename} does not import core_geo"

    def test_neither_stage_reimplements_the_mapping(self):
        """Scans EXECUTABLE lines only. A comment explaining the rename is
        documentation; a planning-region literal in code would be a second copy
        of the mapping, which is the thing being prevented."""
        for filename in ("07_acs_nfip_match.py", "10_SQ2_indicators.py"):
            src = open(os.path.join(_SRC, filename), encoding="utf-8").read()
            code = [ln for ln in src.splitlines()
                    if ln.strip() and not ln.lstrip().startswith("#")]
            body = "\n".join(code)
            for banned in ("def build_ct_tract_map", "def harmonize_ct_tracts",
                           '"09110"', '"09190"', "'09110'", "'09190'"):
                assert banned not in body, (
                    f"{filename} contains {banned!r} in executable code — the "
                    "planning-region codes and the mapping belong to core_geo")

    def test_07_applies_the_rename_before_the_acs_match(self):
        import inspect
        eq = _load_stage("07_acs_nfip_match.py", "_ct_test_07")
        src = inspect.getsource(eq.match_acs)
        i_harm = src.index("core_geo.harmonize_ct_tracts")
        i_match = src.index('acs_fips     = set(df_acs["fips11"])')
        assert i_harm < i_match, (
            "the CT rename runs after the match is computed, so it cannot "
            "affect what matches")

    def test_07_renames_the_vintage_rescue_successors_too(self):
        """The rescue path renames its SUCCESSOR column.

        UPDATED 2026-08-08. This branch was unreachable when it was written:
        diagnose_unmatched_tracts classified every legacy-prefixed CT GEOID as
        ct_reorg before is_vintage was tested, so no CT tract reached the rescue.
        The classifier now derives the two properties separately and four CT
        tracts per year do reach it. The assertion that the source documents its
        own reachability moved to
        TestTheRescueRenamesItsSuccessors::test_the_branch_is_no_longer_
        documented_as_unreachable; what stays here is the treatment itself."""
        eq = _load_stage("07_acs_nfip_match.py", "_ct_test_07b")
        src = inspect.getsource(eq.rescue_vintage_tracts)
        assert "core_geo.harmonize_ct_tracts" in src, (
            "the rescue path does not rename its successors, so a CT tract that "
            "reaches it would match no ACS row")
        # Target the assignment precisely: the rename must apply to the SUCCESSOR
        # column and to nothing else. A character window around the call would
        # trip over the unrelated GEOID_TRACT_10 filter further down.
        assigned = [ln.strip() for ln in src.splitlines()
                    if "harmonize_ct_tracts" in ln]
        assert assigned, "no assignment from harmonize_ct_tracts"
        assert all('rel["GEOID_TRACT_20"]' in ln for ln in assigned), (
            f"the rename targets {assigned}, not rel['GEOID_TRACT_20']")
        assert not any('rel["GEOID_TRACT_10"]' in ln for ln in assigned), (
            "the 2010 column must NOT be renamed: a retired CT code has no "
            "planning-region identity, and the rescued row keeps its own key")

    def test_10_renames_at_every_key_assignment(self):
        import inspect
        ind = _load_stage("10_SQ2_indicators.py", "_ct_test_10")
        src = inspect.getsource(ind.crosswalk_harmonize)
        n_assign = src.count('["fips11_2020"] = ')
        n_ct = src.count('["fips11_2020"] = _ct(')
        assert n_assign == n_ct == 3, (
            f"{n_ct} of {n_assign} fips11_2020 assignments pass through the CT "
            "rename; every one of them must, or a branch silently keeps legacy keys")


@needs_census
class TestTheStagesDeclareTheNewInput:
    def test_both_stages_declare_the_ct_relationship_file(self):
        for filename, alias in (("07_acs_nfip_match.py", "_ct_in_07"),
                                ("10_SQ2_indicators.py", "_ct_in_10")):
            mod = _load_stage(filename, alias)
            paths = [os.path.basename(si.path) for si in mod.stage_inputs(_ROOT)]
            assert core_geo.CT_RELATIONSHIP_FILENAME in paths, (
                f"{filename} does not declare {core_geo.CT_RELATIONSHIP_FILENAME}; "
                "the staleness guard would not notice it changing")


# ===========================================================================
# RESIDUAL-VINTAGE ROUTING
# ===========================================================================
# The four Connecticut tracts involved, verified against the official Census
# 2010<->2020 relationship file (ctr01/ctr03 in the diagnostics directory).
# Each is a retired 2010 code that split into exactly two 2020 successors, and
# both successors carry Connecticut LEGACY county codes until core_geo renames
# them.
CT_RESIDUAL_VINTAGE_TRACTS: dict[str, tuple[str, str]] = {
    "09001050300": ("09001050301", "09001050302"),
    "09007680100": ("09007680101", "09007680102"),
    "09009180100": ("09009180101", "09009180102"),
    "09009194100": ("09009194101", "09009194102"),
}


def _unmatched_frame(fips: list[str], policies: list[float] | None = None):
    return pd.DataFrame({
        "fips11": fips,
        "n_policies": policies if policies is not None else [1.0] * len(fips),
    })


class TestTheTwoPropertiesAreIndependent:
    """Requirement 7. A tract can be BOTH a CT identifier problem and a
    2010->2020 vintage problem, and the classifier must not let the first label
    erase the second."""

    @staticmethod
    def _classify(fips, *, raw_acs_fips=frozenset(), crosswalk_2010=None):
        eq = _load_stage("07_acs_nfip_match.py", "_ct_cls")
        return eq.diagnose_unmatched_tracts(
            _unmatched_frame(list(fips)), set(raw_acs_fips), 2024,
            None if crosswalk_2010 is None else set(crosswalk_2010))

    def test_a_ct_tract_that_is_also_a_retired_2010_code_becomes_vintage(self):
        out = self._classify(["09001050300"], crosswalk_2010={"09001050300"})
        assert out["category"].iloc[0] == "vintage", (
            "a CT tract that the crosswalk knows as a retired 2010 code was "
            "absorbed by the ct_reorg label and can never reach the rescue")

    def test_a_ct_tract_the_crosswalk_does_not_know_stays_ct_reorg(self):
        """ct_reorg keeps its meaning: a CT identifier the rename could not
        resolve AND the rescue cannot reach."""
        out = self._classify(["09001990000"], crosswalk_2010={"09001050300"})
        assert out["category"].iloc[0] == "ct_reorg"

    def test_without_the_crosswalk_the_classification_is_the_old_one(self):
        """The parameter defaults to None, and that default must reproduce the
        pre-change behaviour exactly - otherwise every caller that does not pass
        it silently changes."""
        out = self._classify(["09001050300"])
        assert out["category"].iloc[0] == "ct_reorg"

    def test_a_non_ct_tract_is_unaffected_by_the_crosswalk_argument(self):
        """Requirement 9, at the unit level: the CT route is gated on the CT
        prefix, so supplying the crosswalk cannot move a non-CT tract."""
        non_ct = ["36061000100", "01001020100"]
        a = self._classify(non_ct, crosswalk_2010=set(non_ct))
        b = self._classify(non_ct)
        pd.testing.assert_series_equal(a["category"], b["category"])

    def test_every_row_gets_exactly_one_category_and_none_is_discarded(self):
        """Requirements 1 and 2. Nothing may vanish between input and output."""
        fips = (list(CT_RESIDUAL_VINTAGE_TRACTS) + ["09001990000", "72001000100",
                                                    "36061000100", "01001020100"])
        out = self._classify(fips, raw_acs_fips={"36061000100"},
                             crosswalk_2010=set(CT_RESIDUAL_VINTAGE_TRACTS))
        assert len(out) == len(fips)
        assert list(out["fips11"]) == fips
        assert out["category"].notna().all()
        assert set(out["category"]) <= {"territory", "ct_reorg", "suppressed",
                                        "vintage", "other"}

    def test_the_user_facing_categories_are_unchanged(self):
        """Requirement: preserve backward-compatible category names. 13_figures
        renders these five and nothing else."""
        eq = _load_stage("07_acs_nfip_match.py", "_ct_cls_names")
        src = inspect.getsource(eq.diagnose_unmatched_tracts)
        for name in ("territory", "ct_reorg", "suppressed", "vintage", "other"):
            assert f'"{name}"' in src, f"category {name!r} disappeared"


@needs_census
class TestTheOrderIsForcedByTheIdentifiers:
    """Requirement 8, and Phase 3 of the brief: decided from live identifiers."""

    def test_a_retired_2010_ct_code_is_not_in_the_bijection(self):
        m = core_geo.ct_tract_map(XWALK, CTREL)
        for legacy in CT_RESIDUAL_VINTAGE_TRACTS:
            assert legacy not in m, (
                f"{legacy} is in core_geo's bijection; if it were, applying the "
                "rename first would be defensible and the order would not be "
                "forced")

    def test_ct_first_is_a_no_op_and_leaves_an_unusable_geoid(self):
        acs = os.path.join(_PROC, "acs_analysis_2024.parquet")
        if not os.path.exists(acs):
            pytest.skip("acs_analysis_2024.parquet not present")
        ids = set(pd.read_parquet(acs, columns=["fips11"])["fips11"].astype(str))
        s = pd.Series(list(CT_RESIDUAL_VINTAGE_TRACTS))
        out, rep = core_geo.harmonize_ct_tracts(s, XWALK, CTREL)
        pd.testing.assert_series_equal(out, s, check_names=False)
        assert rep["n_ct_mapped"] == 0
        assert not (set(out) & ids), "a retired 2010 CT code matched the ACS file"

    def test_vintage_then_ct_reaches_the_acs_universe(self):
        acs = os.path.join(_PROC, "acs_analysis_2024.parquet")
        if not os.path.exists(acs):
            pytest.skip("acs_analysis_2024.parquet not present")
        ids = set(pd.read_parquet(acs, columns=["fips11"])["fips11"].astype(str))
        m = core_geo.ct_tract_map(XWALK, CTREL)
        for legacy, succ in CT_RESIDUAL_VINTAGE_TRACTS.items():
            renamed = [m[s] for s in succ]
            assert all(r in ids for r in renamed), (
                f"{legacy}: successors {renamed} are not all in the ACS file")

    def test_the_successors_are_the_official_ones(self):
        """The successor pairs are read from the Census relationship file, not
        from the constant above."""
        rel = pd.read_csv(XWALK, sep="|", dtype=str, encoding="utf-8-sig",
                          usecols=["GEOID_TRACT_10", "GEOID_TRACT_20"])
        rel["GEOID_TRACT_10"] = rel["GEOID_TRACT_10"].str.zfill(11)
        rel["GEOID_TRACT_20"] = rel["GEOID_TRACT_20"].str.zfill(11)
        for legacy, succ in CT_RESIDUAL_VINTAGE_TRACTS.items():
            official = tuple(sorted(
                rel.loc[rel["GEOID_TRACT_10"] == legacy, "GEOID_TRACT_20"].unique()))
            assert official == tuple(sorted(succ)), (
                f"{legacy}: the file says {official}, the test constant says {succ}")


class TestTheRescueRenamesItsSuccessors:
    """Requirement 5, on a fixture so it never skips."""

    @staticmethod
    def _fixture(tmp_path):
        xw = tmp_path / "tab20.txt"
        xw.write_text("\n".join([
            "|".join(["GEOID_TRACT_10", "GEOID_TRACT_20", "AREALAND_PART"]),
            "|".join(["09001050300", "09001050301", "600"]),
            "|".join(["09001050300", "09001050302", "400"]),
        ]), encoding="utf-8")
        return str(xw)

    def test_the_2020_column_is_renamed_and_the_2010_column_is_not(self, tmp_path):
        """The rescued row must keep its own retired GEOID as its key - that is
        what every rescued tract in every state does - while its SUCCESSORS are
        renamed so they can find an ACS row."""
        eq = _load_stage("07_acs_nfip_match.py", "_ct_rescue")
        src = inspect.getsource(eq.rescue_vintage_tracts)
        calls = [ln.strip() for ln in src.splitlines()
                 if "harmonize_ct_tracts" in ln]
        assert calls, "the rescue does not rename its successors"
        assert all('rel["GEOID_TRACT_20"]' in ln for ln in calls), calls
        assert not any('rel["GEOID_TRACT_10"]' in ln for ln in calls), calls

    def test_the_branch_is_no_longer_documented_as_unreachable(self):
        """It became reachable when the classifier stopped absorbing CT vintage
        tracts. A stale 'cannot fire' note would now be wrong."""
        eq = _load_stage("07_acs_nfip_match.py", "_ct_rescue2")
        src = inspect.getsource(eq.rescue_vintage_tracts)
        assert "CANNOT CURRENTLY FIRE" not in src
        assert "REACHED BY CONNECTICUT" in src

    @needs_census
    def test_the_rescue_produces_one_row_per_retired_tract(self, tmp_path):
        """Requirement 9: no new duplicate final GEOIDs. A split tract has two
        successors and must still come back as ONE row on its own key.

        UPDATED 2026-08-08 by the exact-partition repair. Three of these four CT
        tracts are pure splits and are reconstructed; 09009180100 is
        many_to_many — one of its successors also contains another 2010 tract —
        so it is now excluded as vintage_requires_allocation rather than having
        that successor's households summed into it. The test still pins the
        one-row-per-tract property, now on the tracts that legitimately get one.
        """
        eq = _load_stage("07_acs_nfip_match.py", "_ct_rescue3")
        acs_path = os.path.join(_PROC, "acs_analysis_2024.parquet")
        if not os.path.exists(acs_path):
            pytest.skip("acs_analysis_2024.parquet not present")
        cols = ["fips11", "median_hh_income"] + list(eq.B19001_COLS) + ["hh_total"]
        df_acs = pd.read_parquet(acs_path, columns=cols)
        df_acs["fips11"] = df_acs["fips11"].astype(str)
        topo = core_geo.classify_vintage_topology(XWALK, CTREL)
        pure = set(topo.loc[topo["is_exact_partition"], "legacy_fips11"])             & set(CT_RESIDUAL_VINTAGE_TRACTS)
        assert len(pure) == 3, f"expected 3 exact-partition CT tracts, got {sorted(pure)}"
        policies = {"09001050300": 10.0, "09007680100": 23.0,
                    "09009180100": 24.0, "09009194100": 31.0}
        df_vintage = _unmatched_frame(list(CT_RESIDUAL_VINTAGE_TRACTS),
                                      [policies[g] for g in CT_RESIDUAL_VINTAGE_TRACTS])
        rescued, rest = eq.rescue_vintage_tracts(
            df_vintage, df_acs, XWALK, True, ct_relationship_path=CTREL,
            topology=topo)
        assert set(rescued["fips11"]) == pure
        assert rescued["fips11"].is_unique
        # the fourth is excluded on purpose, and says so
        assert set(rest["fips11"]) == set(CT_RESIDUAL_VINTAGE_TRACTS) - pure
        assert (rest["vintage_outcome"] == eq.VINTAGE_REQUIRES_ALLOCATION).all()
        # Requirement 7/8: the NFIP quantity is carried, never recomputed.
        assert float(rescued["n_policies"].sum()) == sum(policies[g] for g in pure)
        # Only the ACS side is reconstructed.
        assert rescued["median_hh_income"].notna().all()

    @needs_census
    def test_without_the_ct_rename_the_same_call_rescues_nothing(self):
        """Anti-vacuity for the test above: the rename is what makes it work."""
        eq = _load_stage("07_acs_nfip_match.py", "_ct_rescue4")
        acs_path = os.path.join(_PROC, "acs_analysis_2024.parquet")
        if not os.path.exists(acs_path):
            pytest.skip("acs_analysis_2024.parquet not present")
        cols = ["fips11", "median_hh_income"] + list(eq.B19001_COLS) + ["hh_total"]
        df_acs = pd.read_parquet(acs_path, columns=cols)
        df_acs["fips11"] = df_acs["fips11"].astype(str)
        df_vintage = _unmatched_frame(list(CT_RESIDUAL_VINTAGE_TRACTS))
        # The topology is CT-harmonised (a rename changes no cardinality), but
        # the RESCUE is not: its successors stay legacy-coded and match no ACS
        # row, so even the exact-partition tracts recover nothing.
        topo = core_geo.classify_vintage_topology(XWALK, CTREL)
        rescued, rest = eq.rescue_vintage_tracts(
            df_vintage, df_acs, XWALK, True, ct_relationship_path="",
            topology=topo)
        assert len(rescued) == 0
        assert len(rest) == len(CT_RESIDUAL_VINTAGE_TRACTS)


@needs_census
class TestStage07AndStage10AgreeOnTheGeography:
    """Requirement 6, stated as what the data actually supports.

    The two stages do NOT produce the same key for a SPLIT tract, and that is
    pre-existing national behaviour rather than anything Connecticut-specific:
    Stage 10 ALLOCATES a retired tract across its successors, Stage 07's rescue
    keeps one row on the retired GEOID and reconstructs its income. What they
    must agree on is the underlying GEOGRAPHY - the successor identities."""

    def test_both_stages_resolve_the_same_successor_geoids(self):
        ind = _load_stage("10_SQ2_indicators.py", "_ct_s10")
        m = core_geo.ct_tract_map(XWALK, CTREL)
        df = pd.DataFrame({
            "fips11": list(CT_RESIDUAL_VINTAGE_TRACTS),
            "year": 2024, "state_fips": "09", "share_contents": 0.0,
            **{c: 1.0 for c in ind.SUM_COLS},
        })
        harm, counts = ind.crosswalk_harmonize(df, XWALK, "area", "crosswalk",
                                               ct_relationship_path=CTREL)
        stage10 = set(harm["fips11_2020"])
        stage07 = {m[s] for succ in CT_RESIDUAL_VINTAGE_TRACTS.values() for s in succ}
        assert stage10 == stage07, (
            "the two stages disagree about which modern tracts these are:\n"
            f"  stage 10: {sorted(stage10)}\n  stage 07: {sorted(stage07)}")
        assert counts["split"] == len(CT_RESIDUAL_VINTAGE_TRACTS)

    def test_stage_10_conserves_the_allocated_totals(self):
        """Requirement 8 on the Stage-10 side: allocation moves quantities
        between keys, it does not create or destroy them."""
        ind = _load_stage("10_SQ2_indicators.py", "_ct_s10b")
        df = pd.DataFrame({
            "fips11": list(CT_RESIDUAL_VINTAGE_TRACTS),
            "year": 2024, "state_fips": "09", "share_contents": 0.0,
            **{c: 100.0 for c in ind.SUM_COLS},
        })
        harm, _ = ind.crosswalk_harmonize(df, XWALK, "area", "crosswalk",
                                          ct_relationship_path=CTREL)
        for c in ind.SUM_COLS:
            assert float(harm[c].sum()) == pytest.approx(
                float(df[c].sum()), rel=0, abs=1e-9), c


class TestSnapshotCountingUnit:
    """Requirement 12. The canonical mode is snapshot, so one record is a POLICY
    IN FORCE and no new output may call it a policy term."""

    def test_the_canonical_label_is_the_only_definition(self):
        eq = _load_stage("07_acs_nfip_match.py", "_ct_cu")
        label = eq.counting_unit_label(2024)
        if eq.IN_FORCE_MODE == "snapshot":
            assert "policies in force" in label
            assert "policy terms" not in label
        else:
            assert "policy terms" in label, (
                "window mode must keep saying policy terms; that is the whole "
                "reason the label exists")

    def test_the_ct_routing_code_does_not_spell_a_competing_definition(self):
        """New CT-related source must defer to counting_unit_label(), not
        restate what a record is."""
        eq_src = open(os.path.join(_SRC, "07_acs_nfip_match.py"),
                      encoding="utf-8").read()
        i = eq_src.index("CONNECTICUT, AND WHY THE COUNTY PROXY")
        j = eq_src.index("def rescue_vintage_tracts")
        window = eq_src[i:j]
        assert "policy term" not in window.lower(), (
            "the CT routing documentation describes records as policy terms; "
            "the canonical mode is snapshot")

    def test_the_ct_diagnostics_report_policies_in_force(self):
        """Every CT diagnostic CSV that carries a count must name the unit."""
        d = os.path.join(_ROOT, "output", "tables", "geography_diagnostics",
                         "connecticut")
        if not os.path.isdir(d):
            pytest.skip("CT diagnostics not present")
        offenders = []
        for name in sorted(os.listdir(d)):
            if not name.startswith("ctr") or not name.endswith(".csv"):
                continue
            text = open(os.path.join(d, name), encoding="utf-8").read().lower()
            if "policy term" in text:
                offenders.append(name)
        assert not offenders, (
            f"snapshot-mode diagnostics describing records as policy terms: "
            f"{offenders}")

    @needs_census
    def test_core_geo_does_not_define_a_counting_unit_at_all(self):
        """A geography module has no business knowing what a record is."""
        src = open(os.path.join(_SRC, "core_geo.py"), encoding="utf-8").read()
        for banned in ("policy term", "policies in force", "counting_unit"):
            assert banned not in src.lower(), (
                f"core_geo mentions {banned!r}; the counting unit belongs to 07")
