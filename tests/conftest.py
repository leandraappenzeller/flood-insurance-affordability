"""conftest.py - shared fixtures and the session-wide artefact-tree guard

COVERS    test_no_writes_to_data_or_output._fingerprint_tree, _describe (the
          session-start/-finish guard hooks)
PINS      -
FIXTURES  make_policy, make_df (plain factories); nfip_sample, acs_sample
          (session scope, tests/fixtures/)
DATA      tests/fixtures/*.parquet (built by create_test_sample.py)
REGISTER  -

pytest loads this file automatically before any test module.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from typing import Any

import pandas as pd
import pytest

FIXTURE_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")


# =============================================================
# ARTEFACT-TREE GUARD  (see tests/test_no_writes_to_data_or_output.py)
# =============================================================
# Taken at TRUE session start, before any test module is collected, so the
# comparison covers the whole run rather than only the part after the guard file
# happens to be reached. test_no_writes_to_data_or_output.py reads this and
# compares; pytest_sessionfinish re-checks at the very end and fails the session
# if anything moved after that test ran.

_TREE_AT_SESSION_START: dict[str, tuple[int, int, str]] = {}

# D4.1: core_io caches content digests beside the file they describe, under
# data/processed/. A test that builds a manifest over real inputs, or starts a
# stage that does (test_sq1_appendix starts 09d), would write that cache; the
# variable switches the cache WRITE off for this process and its children.
os.environ["FIA_CONTENT_DIGEST_CACHE"] = "off"
# D4.2: with that write off, every manifest over a large intermediate recomputed
# its content digest (63 s for nfip_sfh_analysis.parquet), once per stage
# subprocess. The session cache is one JSON file in a temp directory OUTSIDE the
# project tree, inherited by every child process, so a file version is digested
# once per session. It is seeded from the primary tree's sidecar, which is only
# READ, so the digests the real runs left are reused. Removed at session finish.
_DIGEST_SESSION_DIR = tempfile.mkdtemp(prefix="fia_content_digest_")
os.environ["FIA_CONTENT_DIGEST_SESSION_CACHE"] = os.path.join(
    _DIGEST_SESSION_DIR, "session_content_digest.json")


def _seed_digest_session() -> None:
    """core_io.seed_content_digest_session over the primary tree's sidecar.
    core_io is loaded under a private name, so sys.path and sys.modules stay
    as the test modules expect them."""
    import importlib.util
    src = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
    spec = importlib.util.spec_from_file_location("_conftest_core_io",
                                                  os.path.join(src, "core_io.py"))
    core_io = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = core_io        # its dataclasses look themselves up there
    try:
        spec.loader.exec_module(core_io)                        # type: ignore[union-attr]
        core_io.seed_content_digest_session(
            os.environ[core_io.CONTENT_DIGEST_SESSION_CACHE_ENV],
            [os.path.join(core_io.repo_root(), "data", "processed",
                          core_io.CONTENT_DIGEST_CACHE)])
    finally:
        sys.modules.pop(spec.name, None)


def pytest_sessionstart(session: pytest.Session) -> None:
    """Fingerprint data/ and output/ and seed the digest cache at session start."""
    from test_no_writes_to_data_or_output import _fingerprint_tree
    _TREE_AT_SESSION_START.update(_fingerprint_tree())
    _seed_digest_session()


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    """Re-check at the very end, after every test module has run.

    The in-suite test cannot see writes made by tests that run after it, and
    pytest orders files alphabetically, so several do. This hook closes that
    window. It reports through the session exit status because there is no test
    left to fail at this point.
    """
    shutil.rmtree(_DIGEST_SESSION_DIR, ignore_errors=True)
    if not _TREE_AT_SESSION_START:
        return
    from test_no_writes_to_data_or_output import _describe, _fingerprint_tree
    problems = _describe(_TREE_AT_SESSION_START, _fingerprint_tree())
    if problems:
        reporter = session.config.pluginmanager.get_plugin("terminalreporter")
        if reporter is not None:
            reporter.write_line("")
            reporter.write_line(
                "ARTEFACT GUARD FAILED — the suite modified files it must only read:",
                red=True)
            for p in problems:
                reporter.write_line(f"    {p}", red=True)
            reporter.write_line(
                "  Tests compare artefacts against a frozen baseline; a test that "
                "can write into output/ or data/ can make its own comparison pass.",
                red=True)
        session.exitstatus = 1


# =============================================================
# SYNTHETIC POLICY FACTORY
# =============================================================

#Testing of the filters on synthetic policies

def make_policy(**kwargs: Any) -> dict[str, Any]:
    """
    Return a dict representing one valid owner-occupied SFH policy
    in force during 2023. Override any field via keyword arguments.

    The term runs 2023-01-01 -> 2024-01-01: one annual term, the way a real
    record with policyTermIndicator = 1 sits in the data. A term ending on
    2023-12-31 would be in force under the SUPERSEDED annual window but NOT at
    the 2023-12-31 snapshot, because "in force on date d" is
    policyTerminationDate > d — a policy whose term closes on d has ended. The
    counting unit is a point-in-time snapshot (config.IN_FORCE_MODE), so a
    fixture policy that is meant to be counted has to survive past the date it
    is counted on. It remains in force under the window too, so tests that run
    in window mode are unaffected.
    """
    base: dict[str, Any] = {
        "id":                                       "policy_001",
        "occupancyType":                            11,
        "policyEffectiveDate":                      pd.Timestamp("2023-01-01"),
        "policyTerminationDate":                    pd.Timestamp("2024-01-01"),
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
# SQ2 OUTPUT FIXTURES (module scope)
# =============================================================

@pytest.fixture(scope="module")  # type: ignore[misc]
def sq2_threshold_summary() -> pd.DataFrame:
    """output/tables/sq2/primary/threshold_h3_summary.csv, the tracked H3 summary:
    the one copy of the `summary` fixture of test_sq2_controls and test_sq2_iut
    (CL-4.12, F-123). Skips when 10 has not written it."""
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "output", "tables", "sq2", "primary", "threshold_h3_summary.csv")
    if not os.path.exists(path):
        pytest.skip("threshold_h3_summary.csv absent; run 10 first")
    return pd.read_csv(path)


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
