"""
tests/conftest.py — Shared fixtures for the NFIP/ACS pipeline test suite
=========================================================================
pytest loads this file automatically before any test module.
"""

from __future__ import annotations

import os
from typing import Any, Callable, Generator

import pandas as pd
import pytest
import duckdb

FIXTURE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")


# =============================================================
# SYNTHETIC POLICY FACTORY
# =============================================================

#Testing of the filters on synthetic policies

def make_policy(**kwargs: Any) -> dict[str, Any]:
    """
    Return a dict representing one valid owner-occupied SFH policy
    in force during 2023. Override any field via keyword arguments.
    """
    base: dict[str, Any] = {
        "id":                                       "policy_001",
        "occupancyType":                            11,
        "policyEffectiveDate":                      pd.Timestamp("2023-01-01"),
        "policyTerminationDate":                    pd.Timestamp("2023-12-31"),
        "censusTract":                              "12086010200",
        "nfipRatedCommunityNumber":                 "120176",
        "policyCost":                               1_500.0,
        "totalBuildingInsuranceCoverage":           200_000.0,
        "totalContentsInsuranceCoverage":           50_000.0,
        "buildingReplacementCost":                  250_000.0,
        "buildingDeductibleCode":                   "1",
        "contentsDeductibleCode":                   "1",
        "ratedFloodZone":                           "AE",
        "floodZoneCurrent":                         "AE",
        "subsidizedRateType":                       "F",
        "rateMethod":                               "RatingEngine",
        "disasterAssistanceCoverageRequiredCode":   0,
        "cancellationDateOfFloodPolicy":            pd.NaT,
        "cancellationVoidanceReasonCode":           None,
        "crsClassCode":                             5.0,
        "propertyState":                            "FL",
        "countyCode":                               "12086",
        "reportedZipCode":                          "33101",
        "analysis_year":                            2023,
    }
    base.update(kwargs) #To make changes on the synthetic policy easier
    return base


def make_df(*policies: dict[str, Any]) -> pd.DataFrame:
    """Construct a DataFrame from one or more policy dicts."""
    return pd.DataFrame(list(policies)) #Each dict turns into a row in a Dataframe


# =============================================================
# SYNTHETIC FIXTURES (function scope)
# =============================================================

@pytest.fixture  # type: ignore[misc]
def clean_policy() -> dict[str, Any]:
    """A single valid SFH policy that passes all quality filters."""
    return make_policy()

# Some tests need a dataframe:
@pytest.fixture  # type: ignore[misc]
def clean_df() -> pd.DataFrame:
    """A one-row DataFrame containing one valid SFH policy."""
    return make_df(make_policy())


@pytest.fixture  # type: ignore[misc]
def duckdb_con() -> Generator[Any, None, None]:
    """
    Lightweight in-memory DuckDB connection.
    Closed automatically after each test.
    """
    con = duckdb.connect()
    yield con
    con.close()


@pytest.fixture  # type: ignore[misc]
def policies_in_duckdb(duckdb_con: Any) -> Callable[[list[dict[str, Any]]], None]:
    """
    Factory fixture: registers a list of policy dicts as a DuckDB view
    named 'test_policies'.
    """
    def _register(policies: list[dict[str, Any]]) -> None:
        df = pd.DataFrame(policies)
        df["policyEffectiveDate"]   = pd.to_datetime(df["policyEffectiveDate"])
        df["policyTerminationDate"] = pd.to_datetime(df["policyTerminationDate"])
        duckdb_con.register("test_policies", df)
    return _register


# =============================================================
# SAMPLE-BASED FIXTURES (session scope)
# =============================================================

def _fixture_path(filename: str) -> str:
    return os.path.join(FIXTURE_DIR, filename)


def _skip_if_missing(path: str) -> None:
    if not os.path.exists(path):
        pytest.skip(
            f"Test fixture not found: {path}\n"
            "Run 'python tests/create_test_sample.py' to generate it."
        )


@pytest.fixture(scope="session")  # type: ignore[misc]
def nfip_sample() -> pd.DataFrame:
    """
    Session-scoped fixture: the sampled NFIP analysis dataset.
    Loaded once and shared across all tests in the session.
    Skipped automatically if the fixture file does not exist.
    """
    path = _fixture_path("nfip_test_sample.parquet")
    _skip_if_missing(path)
    df = pd.read_parquet(path)
    df["policyEffectiveDate"]   = pd.to_datetime(df["policyEffectiveDate"])
    df["policyTerminationDate"] = pd.to_datetime(df["policyTerminationDate"])
    return df


@pytest.fixture(scope="session")  # type: ignore[misc]
def acs_sample() -> dict[str, dict[int, pd.DataFrame]]:
    """
    Session-scoped fixture: ACS test samples for all tables and both years.
    Returns a nested dict: acs_sample[table_id][year] -> pd.DataFrame.
    Skipped automatically if any fixture file is missing.
    """
    tables = ["B19013", "B19001", "B25003", "B17001", "B25091"]
    years  = [2023, 2024]
    result: dict[str, dict[int, pd.DataFrame]] = {}
    for table in tables:
        result[table] = {}
        for year in years:
            path = _fixture_path(f"acs_{table}_{year}_test_sample.parquet")
            _skip_if_missing(path)
            result[table][year] = pd.read_parquet(path)
    return result