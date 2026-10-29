"""Tests that 09's policy-level record keeps Connecticut policies.

07 renames Connecticut's legacy tract GEOIDs to planning-region GEOIDs,
but the policies carry the legacy codes. 09's policy-level record
(`policy_level_premium_and_coverage`) therefore renames them with
core_geo.harmonize_ct_tracts and 07's two Census files before the join.
The tests pin that a legacy CT policy reaches its planning-region key, a
non-CT policy is counted as without the rename, an empty CT path turns
the rename off (07's convention), and a missing CT file raises.

Notes
-----
Synthetic data only: an in-force parquet in tmp_path, with
core_geo.ct_tract_map monkeypatched.
"""
from __future__ import annotations

import os

import duckdb
import pandas as pd
import pytest

import helpers

LEGACY, RENAMED, OTHER, NOT_RETAINED = ("09001010100", "09120010100",
                                        "06037000100", "06037000200")


@pytest.fixture(scope="module")
def m09():
    """Load 09_SQ1_national.py once for the module.

    Returns
    -------
    module
        The loaded stage module.
    """
    return helpers.load_stage("09_SQ1_national.py", "_sq1_national_f137")


@pytest.fixture()
def world(tmp_path, monkeypatch, m09):
    """Build four policies in force on 2024-12-31 and two retained tracts.

    Two policies carry the legacy code of a Connecticut tract whose
    retained key is the planning-region GEOID, one carries a retained
    non-CT tract, and one a tract outside the sample.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Directory for the policy parquet and the two empty Census files.
    monkeypatch : pytest.MonkeyPatch
        Replaces core_geo.ct_tract_map with a fixed legacy-to-renamed map.
    m09 : module
        The loaded 09 stage.

    Returns
    -------
    dict
        Paths under the keys nfip, crosswalk and ct, and the tract sample
        frame under sample.
    """
    monkeypatch.setattr(m09.core_geo, "ct_tract_map",
                        lambda crosswalk, ct: {LEGACY: RENAMED})
    n = 4
    pd.DataFrame({
        "censusTract": [LEGACY, LEGACY, OTHER, NOT_RETAINED],
        "policyCost": [100.0, 300.0, 500.0, 9_999.0],
        "totalBuildingInsuranceCoverage": [250_000.0, 100_000.0, 250_000.0, 50_000.0],
        "totalContentsInsuranceCoverage": [0.0, 20_000.0, 0.0, 0.0],
        "policyEffectiveDate": pd.to_datetime(["2024-06-01"] * n),
        "policyTerminationDate": pd.to_datetime(["2025-06-01"] * n),
        "cancellationDateOfFloodPolicy": pd.Series([pd.NaT] * n, dtype="datetime64[ns]"),
    }).to_parquet(tmp_path / "nfip.parquet", index=False)
    crosswalk, ct = tmp_path / "crosswalk.txt", tmp_path / "ct.txt"
    crosswalk.write_text("", encoding="utf-8")
    ct.write_text("", encoding="utf-8")
    sample = pd.DataFrame({"fips11": [RENAMED, OTHER], "n_policies": [2, 1]})
    return {"nfip": str(tmp_path / "nfip.parquet").replace("\\", "/"),
            "crosswalk": str(crosswalk), "ct": str(ct), "sample": sample}


def _record(m09, world, ct_path):
    """Run 09's policy-level record for 2024 on the synthetic world.

    Parameters
    ----------
    m09 : module
        The loaded 09 stage.
    world : dict
        The `world` fixture.
    ct_path : str
        Connecticut relationship file; empty turns the rename off.

    Returns
    -------
    dict
        The record returned by `policy_level_premium_and_coverage`.
    """
    return m09.policy_level_premium_and_coverage(
        duckdb.connect(), world["nfip"], world["sample"]["fips11"], 2024,
        crosswalk_path=world["crosswalk"], ct_relationship_path=ct_path)


def test_a_legacy_ct_policy_reaches_its_planning_region_key(m09, world):
    rec = _record(m09, world, world["ct"])
    assert rec["n_policies"] == 3
    assert rec["policy_level_mean_premium"] == pytest.approx(300.0)
    assert rec["policy_level_median_premium"] == pytest.approx(300.0)


def test_the_policy_count_equals_the_tract_sample(m09, world):
    rec = _record(m09, world, world["ct"])
    assert int(rec["n_policies"]) == int(world["sample"]["n_policies"].sum())


def test_a_non_ct_policy_is_counted_as_before(m09, world):
    """Check that without the rename only the non-CT policy joins.

    An empty CT path turns the rename off, as in 07, and the non-CT
    policy's statistics do not depend on the rename.
    """
    rec = _record(m09, world, "")
    assert rec["n_policies"] == 1
    assert rec["policy_level_mean_premium"] == pytest.approx(500.0)
    assert rec["share_policies_at_building_limit"] == pytest.approx(1.0)


def test_a_missing_ct_file_raises(m09, world, tmp_path):
    with pytest.raises(FileNotFoundError, match="Connecticut relationship file"):
        _record(m09, world, str(tmp_path / "absent.txt"))


def test_09_declares_the_two_census_files(m09, tmp_path):
    """Check that the files the rename reads are declared at 07's paths."""
    crosswalk, ct = m09.ct_geography_paths(str(tmp_path))
    declared = {os.path.normpath(i.path)
                for i in m09.stage_inputs(str(tmp_path / "data" / "processed"),
                                          str(tmp_path))}
    assert {os.path.normpath(crosswalk), os.path.normpath(ct)} <= declared
    assert os.path.basename(crosswalk) == m09.core_io.CROSSWALK_FILENAME
    assert os.path.basename(ct) == m09.core_geo.CT_RELATIONSHIP_FILENAME
