"""test_sq1_policy_level_ct_join.py - 09's policy-level record joins Connecticut

COVERS    09_SQ1_national.{policy_level_premium_and_coverage, ct_geography_paths,
          stage_inputs}
PINS      monkeypatched: core_geo.ct_tract_map
FIXTURES  a synthetic in-force parquet in tmp_path
DATA      synthetic only
REGISTER  F-137

WHAT BROKE. 07 renames Connecticut's legacy tract GEOIDs to the planning-region
GEOIDs, so the retained tracts of fiar_tract carry the new keys; the policies in
nfip_sfh_analysis.parquet carry the raw (legacy) codes. 09's policy-level record
joined the raw codes to the renamed keys, and every Connecticut policy fell out
of the premium and coverage columns of tables 03 and 05 (about 13,700 a year).

THE FIX renames the policies' codes with 07's own function,
core_geo.harmonize_ct_tracts, and 07's two Census files before the join. These
tests pin, on a mini frame: a legacy CT policy reaches its planning-region key;
a non-CT policy is counted exactly as before; the policy count equals the tract
sample's; an empty CT path keeps the rename off deliberately (07's convention);
and a missing CT file raises instead of dropping Connecticut quietly.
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
    """09_SQ1_national.py, loaded once for the module."""
    return helpers.load_stage("09_SQ1_national.py", "_sq1_national_f137")


@pytest.fixture()
def world(tmp_path, monkeypatch, m09):
    """Four policies in force on 2024-12-31 and two retained tracts.

    Two policies carry the LEGACY code of a Connecticut tract whose retained
    key is the planning-region GEOID, one carries a retained non-CT tract, one
    a tract outside the sample."""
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
    """Without the rename (empty path, 07's deliberate-off convention) only the
    non-CT policy joins: exactly the pre-fix result, and the non-CT policy's
    own statistics do not depend on the rename."""
    rec = _record(m09, world, "")
    assert rec["n_policies"] == 1
    assert rec["policy_level_mean_premium"] == pytest.approx(500.0)
    assert rec["share_policies_at_building_limit"] == pytest.approx(1.0)


def test_a_missing_ct_file_raises(m09, world, tmp_path):
    with pytest.raises(FileNotFoundError, match="Connecticut relationship file"):
        _record(m09, world, str(tmp_path / "absent.txt"))


def test_09_declares_the_two_census_files(m09, tmp_path):
    """The files the rename reads are declared inputs, at 07's paths."""
    crosswalk, ct = m09.ct_geography_paths(str(tmp_path))
    declared = {os.path.normpath(i.path)
                for i in m09.stage_inputs(str(tmp_path / "data" / "processed"),
                                          str(tmp_path))}
    assert {os.path.normpath(crosswalk), os.path.normpath(ct)} <= declared
    assert os.path.basename(crosswalk) == m09.core_io.CROSSWALK_FILENAME
    assert os.path.basename(ct) == m09.core_geo.CT_RELATIONSHIP_FILENAME
