"""Tests that the Connecticut tract rename is an identifier substitution.

core_geo renames Connecticut's legacy county-based tract GEOIDs to the
2022 planning-region GEOIDs so that NFIP records join the ACS and NRI
universes. A rename that quietly allocated, aggregated or dropped
anything would look like a working fix from outside, so the tests check
the claim, together with how 07_acs_nfip_match.py routes the four CT
tracts that also carry a retired 2010 code.

Notes
-----
The rename must be forced (identical, unique tract-code sets in both
Census universes, else build_ct_tract_map raises), a bijection of 879
pairs, exact in additive NFIP totals (a rename does no arithmetic, so no
tolerance applies) and bit-identical outside Connecticut. The water
tracts stay out of the map and must carry nothing in the live panel.
07 and 10_SQ2_indicators.py must resolve the same successor geography.
A retired 2010 CT code is not in the bijection, so the vintage rescue
must run before the rename, and a tract with both problems must reach
the rescue rather than the ct_reorg category.

Tests that need the Census files in data/raw or
data/processed/dyn_panel_tract.parquet skip when they are absent
(data/ is gitignored); what a fixture can show never skips. The tests
write nothing.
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
    """Load a stage module from src/ by file path.

    Parameters
    ----------
    filename : str
        File name of the stage under src/.
    alias : str
        Module name to load it under.

    Returns
    -------
    module
        The loaded module, from helpers.load_stage.
    """
    return helpers.load_stage(filename, alias)


# ===========================================================================
# FIXTURE: two synthetic universes shaped like the official ones
# ===========================================================================
def _write_fixture(tmp_path, *, legacy_codes, new_codes, water_legacy=("990000",),
                   water_new=("990000", "990100"), dup_new_code=None):
    """Write a crosswalk-shaped and a CT-relationship-shaped file.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Directory to write into.
    legacy_codes : list of str
        Six-digit tract codes of the legacy (2020) universe, placed in
        alternating legacy counties.
    new_codes : list of str
        Six-digit tract codes of the 2022 universe, placed in alternating
        planning regions.
    water_legacy : tuple of str, default ("990000",)
        Water-tract codes appended to the legacy universe.
    water_new : tuple of str, default ("990000", "990100")
        Water-tract codes appended to the 2022 universe.
    dup_new_code : str or None, optional
        Code of a second 2022 tract under another planning region, the
        shape a real duplicate takes. Appending the code to `new_codes`
        cannot produce one, because the region is picked by row index and
        the two rows would collapse to one GEOID.

    Returns
    -------
    crosswalk : str
        Path of the crosswalk-shaped file, with one non-CT row.
    ct_relationship : str
        Path of the CT-relationship-shaped file.
    """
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
    """Check that the builder refuses anything it would have to guess."""

    def test_identical_unique_code_sets_build_a_map(self, tmp_path):
        xw, ct = _write_fixture(tmp_path, legacy_codes=_CODES, new_codes=_CODES)
        # CT_EXPECTED_TRACT_PAIRS pins the real universe, so a valid
        # five-pair fixture fails the pair count; the fixture tests therefore
        # assert through the builder's raises.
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
        """Check that the error names the codes, so it can be acted on."""
        xw, ct = _write_fixture(tmp_path, legacy_codes=_CODES,
                                new_codes=_CODES[:-1] + ["999999"])
        with pytest.raises(ValueError) as e:
            core_geo.build_ct_tract_map(xw, ct)
        assert "200200" in str(e.value) or "999999" in str(e.value)


@needs_census
class TestTheRealMapping:
    """Check the forced bijection against the two official Census files."""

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
        """Check that the six-digit code survives every pair.

        This is a consequence of the forced bijection, recorded so that the
        two facts can be seen to agree; it does not license replacing the
        mapping with a string operation.
        """
        m = core_geo.ct_tract_map(XWALK, CTREL)
        assert all(k[5:] == v[5:] for k, v in m.items())


class TestNonConnecticutIsUntouched:
    """Check that non-CT keys are untouched, so a national frame is safe."""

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
        """Check idempotence, so a stage re-run keeps harmonised keys intact."""
        m = core_geo.ct_tract_map(XWALK, CTREL)
        once = pd.Series(sorted(m.values())[:50])
        twice, rep = core_geo.harmonize_ct_tracts(once, XWALK, CTREL)
        pd.testing.assert_series_equal(twice, once, check_names=False)
        assert rep["n_ct_legacy"] == 0

    @needs_census
    def test_an_unmappable_ct_geoid_is_kept_not_dropped(self):
        """Check that unmappable CT GEOIDs come back unchanged, never NaN.

        A 2010-vintage CT code and a water tract have no planning-region
        identity.
        """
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
    """Check that additive totals are exactly equal after the rename."""

    @staticmethod
    def _frame(n=400, seed=7):
        """Build a frame of half CT legacy and half New York tracts."""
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
        """Check that harmonised keys stay unique, so no groupby can merge two."""
        df = self._frame()
        assert df["fips11"].is_unique
        out, _ = core_geo.harmonize_ct_tracts(df["fips11"], XWALK, CTREL)
        assert out.is_unique


@needs_census
@needs_panel
class TestAgainstTheLivePanel:
    """Check the water tracts and the end-to-end join on the live panel."""

    @staticmethod
    def _ct_panel():
        """Read the Connecticut rows of the live panel."""
        df = pd.read_parquet(PANEL)
        df["fips11_2020"] = df["fips11_2020"].astype(str)
        return df[df["fips11_2020"].str[:2] == "09"].copy()

    def test_the_water_tracts_carry_nothing(self):
        """Check on the data that the excluded water tracts carry nothing.

        Excluding them is harmless only while this holds.
        """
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
        """Check that every CT panel key is a target of the bijection.

        Apart from the excluded water tracts, no legacy county key survives
        into the panel, and harmonising the panel again renames nothing.
        The panel's CT keys are already planning-region GEOIDs, so
        requiring each to be renamed would fail on a correct panel.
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
        """Check on live data that harmonised CT keys join ACS and NRI."""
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
        """Check that the legacy keys join no ACS row, so the fix is real.

        The legacy keys are each panel key's pre-image under the bijection,
        the key the tract would carry without the rename. The panel's own
        keys are already planning-region keys and would match in full.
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
# Four Connecticut tracts, each a retired 2010 code that split into two 2020
# successors with legacy county codes until core_geo renames them.
# test_the_successors_are_the_official_ones checks the pairs against the
# Census 2010-2020 relationship file.
CT_RESIDUAL_VINTAGE_TRACTS: dict[str, tuple[str, str]] = {
    "09001050300": ("09001050301", "09001050302"),
    "09007680100": ("09007680101", "09007680102"),
    "09009180100": ("09009180101", "09009180102"),
    "09009194100": ("09009194101", "09009194102"),
}


def _unmatched_frame(fips: list[str], policies: list[float] | None = None):
    """Build a frame of unmatched tracts.

    Parameters
    ----------
    fips : list of str
        Tract GEOIDs.
    policies : list of float or None, optional
        Policy count per tract; 1.0 each when None.

    Returns
    -------
    pandas.DataFrame
        Columns fips11 and n_policies.
    """
    return pd.DataFrame({
        "fips11": fips,
        "n_policies": policies if policies is not None else [1.0] * len(fips),
    })


class TestTheTwoPropertiesAreIndependent:
    """Check that a CT label does not erase a 2010-vintage problem.

    A tract can have a CT identifier problem and a 2010-2020 vintage
    problem at once.
    """

    @staticmethod
    def _classify(fips, *, raw_acs_fips=frozenset(), crosswalk_2010=None):
        """Classify unmatched tracts with 07's diagnose_unmatched_tracts."""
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
        """Check that ct_reorg means unresolved by the rename and the rescue."""
        out = self._classify(["09001990000"], crosswalk_2010={"09001050300"})
        assert out["category"].iloc[0] == "ct_reorg"

    def test_without_the_crosswalk_the_classification_is_the_old_one(self):
        """Check that the default None keeps the classification without it.

        Otherwise every caller that does not pass the crosswalk would change
        silently.
        """
        out = self._classify(["09001050300"])
        assert out["category"].iloc[0] == "ct_reorg"

    def test_a_non_ct_tract_is_unaffected_by_the_crosswalk_argument(self):
        """Check that the crosswalk cannot move a non-CT tract.

        The CT route is gated on the CT prefix.
        """
        non_ct = ["36061000100", "01001020100"]
        a = self._classify(non_ct, crosswalk_2010=set(non_ct))
        b = self._classify(non_ct)
        pd.testing.assert_series_equal(a["category"], b["category"])

    def test_every_row_gets_exactly_one_category_and_none_is_discarded(self):
        """Check that no row vanishes between input and output."""
        fips = (list(CT_RESIDUAL_VINTAGE_TRACTS) + ["09001990000", "72001000100",
                                                    "36061000100", "01001020100"])
        out = self._classify(fips, raw_acs_fips={"36061000100"},
                             crosswalk_2010=set(CT_RESIDUAL_VINTAGE_TRACTS))
        assert len(out) == len(fips)
        assert list(out["fips11"]) == fips
        assert out["category"].notna().all()
        assert set(out["category"]) <= {"territory", "ct_reorg", "suppressed",
                                        "vintage", "other"}


@needs_census
class TestTheOrderIsForcedByTheIdentifiers:
    """Check on live identifiers that the vintage rescue must run first."""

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
        """Check the successor pairs against the Census relationship file."""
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
    """Check that the vintage rescue renames the CT successors."""


    @needs_census
    def test_the_rescue_produces_one_row_per_retired_tract(self, tmp_path):
        """Check that a split tract comes back as one row on its own key.

        Three of the four CT tracts are pure splits and are reconstructed.
        09009180100 is many_to_many (one successor also contains another
        2010 tract), so it is excluded as vintage_requires_allocation
        rather than having that successor's households summed into it.
        """
        eq = _load_stage("07_acs_nfip_match.py", "_ct_rescue3")
        acs_path = os.path.join(_PROC, "acs_analysis_2024.parquet")
        if not os.path.exists(acs_path):
            pytest.skip("acs_analysis_2024.parquet not present")
        cols = ["fips11", "median_hh_income"] + list(eq.B19001_COLS) + ["hh_total"]
        df_acs = pd.read_parquet(acs_path, columns=cols)
        df_acs["fips11"] = df_acs["fips11"].astype(str)
        topo = core_geo.classify_vintage_topology(XWALK, CTREL)
        pure = set(topo.loc[topo["is_exact_partition"],
                            "legacy_fips11"])             & set(CT_RESIDUAL_VINTAGE_TRACTS)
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
        # The fourth is excluded with its reason.
        assert set(rest["fips11"]) == set(CT_RESIDUAL_VINTAGE_TRACTS) - pure
        assert (rest["vintage_outcome"] == eq.VINTAGE_REQUIRES_ALLOCATION).all()
        # The NFIP quantity is carried, never recomputed.
        assert float(rescued["n_policies"].sum()) == sum(policies[g] for g in pure)
        # Only the ACS side is reconstructed.
        assert rescued["median_hh_income"].notna().all()

    @needs_census
    def test_without_the_ct_rename_the_same_call_rescues_nothing(self):
        """Check that the rescue recovers nothing without the CT rename."""
        eq = _load_stage("07_acs_nfip_match.py", "_ct_rescue4")
        acs_path = os.path.join(_PROC, "acs_analysis_2024.parquet")
        if not os.path.exists(acs_path):
            pytest.skip("acs_analysis_2024.parquet not present")
        cols = ["fips11", "median_hh_income"] + list(eq.B19001_COLS) + ["hh_total"]
        df_acs = pd.read_parquet(acs_path, columns=cols)
        df_acs["fips11"] = df_acs["fips11"].astype(str)
        df_vintage = _unmatched_frame(list(CT_RESIDUAL_VINTAGE_TRACTS))
        # The topology is CT-harmonised (a rename changes no cardinality), but
        # the rescue is not: its successors stay legacy-coded and match no ACS
        # row, so even the exact-partition tracts recover nothing.
        topo = core_geo.classify_vintage_topology(XWALK, CTREL)
        rescued, rest = eq.rescue_vintage_tracts(
            df_vintage, df_acs, XWALK, True, ct_relationship_path="",
            topology=topo)
        assert len(rescued) == 0
        assert len(rest) == len(CT_RESIDUAL_VINTAGE_TRACTS)


@needs_census
class TestStage07AndStage10AgreeOnTheGeography:
    """Check that stages 07 and 10 agree on the successor geography.

    The two stages give a split tract different keys, nationally and not
    only in Connecticut: Stage 10 allocates a retired tract across its
    successors, while Stage 07's rescue keeps one row on the retired GEOID
    and reconstructs its income. They must agree on the successor
    identities.
    """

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
        """Check that Stage 10's allocation conserves the totals."""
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
    """Check that CT output uses the project's counting-unit label.

    Under the canonical IN_FORCE_MODE "snapshot" one record is a policy in
    force, and counting_unit_label must not call it a policy term.
    """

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
