"""test_nfip_sfh_median_premium.py - 15's owner-SFH median premium (CL-4.11)

COVERS    15_nfip_long_run_policy_count.{assert_sfh_matches_analysis,
          load_sfh_cpi, sfh_premium_table, sfh_safety_and_premium,
          sfh_safety_check, CBO_2016_MEDIAN_PREMIUM,
          CBO_2016_MEDIAN_PREMIUM_YEAR}; core_stats.deflate_to
PINS      -
FIXTURES  mod, extract
DATA      synthetic only
REGISTER  CL-4.11; D4.2c

CL-4.11: stage 15's median annual premium of owner-occupied single-family
policies, on a synthetic extract.

What is pinned is behaviour, not numbers from the real file:
  * the median is taken over the owner_sfh rows of the 50 states + DC only
    (a condo, a rental, a mobile-home proxy and a Puerto Rico policy, all
    expensive, are planted and must not move it);
  * the safety table the same queries feed is unchanged by the addition;
  * the real column is core_stats.deflate_to of the nominal one;
  * the 2023/2024 consistency check stops on a planted mismatch;
  * a missing CPI-U year stops the stage instead of a nominal-only series;
  * 15's CBO cross-check note carries sq1_core's CBO year and premium.
"""
from __future__ import annotations

import importlib.util
import os
import sys

import pandas as pd
import pytest

_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_REPO, "src")
sys.path[:0] = [_SRC, _REPO]

import core_stats  # noqa: E402

OWNER_SFH = dict(occupancyType=11, agricultureStructureIndicator=False,
                 condominiumCoverageTypeCode="N", construction=False,
                 houseOfWorshipIndicator=False, nonProfitIndicator=False,
                 numberOfFloorsInInsuredBuilding=1, policyTermIndicator=1,
                 primaryResidenceIndicator=True, regularEmergencyProgramIndicator="R",
                 smallBusinessIndicatorBuilding=False, buildingDescriptionCode=1,
                 rentalPropertyIndicator=False, tenantIndicator=False,
                 stateOwnedIndicator=False, propertyState="FL", policyCount=1,
                 cancellationDateOfFloodPolicy=None,
                 # CL-4.12: the portfolio clauses ride in the same query.
                 totalBuildingInsuranceCoverage=200_000,
                 totalContentsInsuranceCoverage=50_000,
                 buildingDeductibleCode="1", contentsDeductibleCode="1")


@pytest.fixture(scope="module")
def mod():
    """15_nfip_long_run_policy_count.py, loaded once for the module."""
    spec = importlib.util.spec_from_file_location(
        "_longrun_sfh_premium", os.path.join(_SRC, "15_nfip_long_run_policy_count.py"))
    m = importlib.util.module_from_spec(spec)
    sys.modules["_longrun_sfh_premium"] = m
    spec.loader.exec_module(m)
    return m


def _row(cost, **over):
    r = dict(OWNER_SFH, policyCost=float(cost),
             policyEffectiveDate="2020-06-01", policyTerminationDate="2021-06-01")
    r.update(over)
    return r


@pytest.fixture
def extract(tmp_path) -> str:
    """A small synthetic extract: four kept SFH rows and four excluded ones."""
    rows = [_row(c) for c in (100, 200, 300)]                    # median 200
    rows += [_row(150, buildingDescriptionCode=None)]            # kept (NULL)
    rows += [_row(9000, condominiumCoverageTypeCode="U"),        # condo
             _row(9000, rentalPropertyIndicator=True),           # rental
             _row(9000, occupancyType=1, numberOfFloorsInInsuredBuilding=5),
             _row(9000, propertyState="PR")]                     # territory
    df = pd.DataFrame(rows)
    for c in ("policyEffectiveDate", "policyTerminationDate",
              "cancellationDateOfFloodPolicy"):
        df[c] = pd.to_datetime(df[c])
    path = tmp_path / "extract.parquet"
    df.to_parquet(path, index=False)
    return str(path).replace("\\", "/")


def test_median_is_over_owner_sfh_50_states_only(mod, extract):
    import duckdb
    safety, prem = mod.sfh_safety_and_premium(duckdb.connect(), extract, [2020])
    r = prem.iloc[0]
    assert r.n_policies_sfh == 4                                 # 100, 150, 200, 300
    assert r.median_premium_nominal == 175.0                     # never 9000
    assert r.n_building_description_null == 1


def test_the_safety_table_is_unchanged(mod, extract):
    import duckdb
    con = duckdb.connect()
    with_prem, _ = mod.sfh_safety_and_premium(con, extract, [2020])
    assert with_prem.equals(mod.sfh_safety_check(con, extract, [2020]))


def test_real_column_is_deflate_to(mod):
    prem = pd.DataFrame([{"year": 2023, "n_policies_sfh": 10,
                          "median_premium_nominal": 800.0,
                          "n_building_description_null": 2, "predicate": "TRUE"}])
    cpi = {2023: 300.0, 2024: 330.0}
    tbl = mod.sfh_premium_table(prem, cpi)
    row = tbl[tbl.year == 2023].iloc[0]
    assert row.median_premium_real_2024 == core_stats.deflate_to(800.0, 2023, 2024, cpi)
    assert row.cpi_u == 300.0
    assert "FIAR-sample tracts" in row.notes                     # the table-05 note


def test_consistency_check_stops_on_a_mismatch(mod):
    prem = pd.DataFrame([{"year": 2023, "median_premium_nominal": 795.0},
                         {"year": 2024, "median_premium_nominal": 906.0}])
    mod.assert_sfh_matches_analysis(prem, {2023: 795.0, 2024: 906.0})
    with pytest.raises(RuntimeError, match="2024: extract 906.0 vs 03 907.0"):
        mod.assert_sfh_matches_analysis(prem, {2023: 795.0, 2024: 907.0})


def test_a_missing_cpi_year_stops_the_stage(mod, tmp_path):
    ref = os.path.join(tmp_path, "data", "reference")
    os.makedirs(ref)
    src = os.path.join(_REPO, mod.CPI_RELPATH)
    keep = pd.read_csv(src)
    keep[keep.year.isin([2016, 2024])].to_csv(
        os.path.join(ref, "cpi_u_reference.csv"), index=False)
    with pytest.raises(SystemExit, match="cpi_u_fetch.py"):
        mod.load_sfh_cpi(str(tmp_path), [2016, 2017, 2024])


def test_the_cbo_note_matches_sq1_core(mod):
    """D4.2c. 15 may not import sq1_core (core_io's LAYERING RULE), so it
    restates the CBO (2017) figure its 2016 note cites. The two copies cannot
    drift: the year is sq1_core's data year, the premium sq1_core's primary
    single-family non-condo median."""
    import sq1_core
    assert mod.CBO_2016_MEDIAN_PREMIUM_YEAR == sq1_core.CBO_BENCHMARK_YEAR
    assert mod.CBO_2016_MEDIAN_PREMIUM == sq1_core.CBO_PREMIUM_PRIMARY_SF_NONCONDO
