"""Shared fixtures and the session-wide artefact-tree guard.

pytest loads this file before any test module. It defines the synthetic
policy factories make_policy and make_df, the SQ2 summary fixture, the
session fixtures nfip_sample and acs_sample, and the session hooks that
fingerprint data/ and output/ with the helpers of
test_no_writes_to_data_or_output.

Notes
-----
nfip_sample and acs_sample read tests/fixtures/*.parquet, built by
create_test_sample.py, and skip when a file is absent.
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
# The fingerprint is taken at session start, before any test module is
# collected, so the comparison covers the whole run.
# test_no_writes_to_data_or_output.py compares against it, and
# pytest_sessionfinish re-checks at the very end.

_TREE_AT_SESSION_START: dict[str, tuple[int, int, str]] = {}

# core_io caches content digests beside the file they describe, under
# data/processed/. A test that builds a manifest over real inputs, or starts
# a stage that does, would write that cache; the variable switches the cache
# write off for this process and its children.
os.environ["FIA_CONTENT_DIGEST_CACHE"] = "off"
# Without that cache every manifest recomputes the digest of each large
# intermediate. The session cache is one JSON file in a temp directory
# outside the project tree, inherited by child processes, so each file
# version is digested once per session. It is seeded read-only from the
# primary tree's sidecar and removed at session finish.
_DIGEST_SESSION_DIR = tempfile.mkdtemp(prefix="fia_content_digest_")
os.environ["FIA_CONTENT_DIGEST_SESSION_CACHE"] = os.path.join(
    _DIGEST_SESSION_DIR, "session_content_digest.json")


def _seed_digest_session() -> None:
    """Seed the session digest cache from the primary tree's sidecar.

    core_io is loaded under a private name, so sys.path and sys.modules
    stay as the test modules expect them.
    """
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
    """Fingerprint data/ and output/ and seed the digest cache.

    Parameters
    ----------
    session : pytest.Session
        The pytest session; not used.
    """
    from test_no_writes_to_data_or_output import _fingerprint_tree
    _TREE_AT_SESSION_START.update(_fingerprint_tree())
    _seed_digest_session()


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    """Re-check data/ and output/ after every test module has run.

    The in-suite test cannot see writes by tests that run after it. The
    hook reports through the exit status because no test is left to fail.

    Parameters
    ----------
    session : pytest.Session
        The pytest session; its exit status is set to 1 on a change.
    exitstatus : int
        The exit status pytest passes in; not used.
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

def make_policy(**kwargs: Any) -> dict[str, Any]:
    """Return one valid owner-occupied SFH policy in force during 2023.

    Parameters
    ----------
    **kwargs : Any
        Fields that override the defaults.

    Returns
    -------
    dict
        One policy record, keyed by NFIP column name.

    Notes
    -----
    The term runs from 2023-01-01 to 2024-01-01, one annual term. "In force
    on date d" means policyTerminationDate > d, so a term ending on
    2023-12-31 would not count at the 2023-12-31 snapshot
    (config.IN_FORCE_MODE). The policy is also in force under the annual
    window, so window-mode tests are unaffected.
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
    base.update(kwargs)
    return base


def make_df(*policies: dict[str, Any]) -> pd.DataFrame:
    """Build a DataFrame from one or more policy dicts.

    Parameters
    ----------
    *policies : dict
        Policy records, e.g. from `make_policy`.

    Returns
    -------
    pandas.DataFrame
        One row per policy.
    """
    return pd.DataFrame(list(policies))


# =============================================================
# SQ2 OUTPUT FIXTURES (module scope)
# =============================================================

@pytest.fixture(scope="module")  # type: ignore[misc]
def sq2_threshold_summary() -> pd.DataFrame:
    """Read the tracked H3 threshold summary, or skip when it is absent.

    test_sq2_controls and test_sq2_iut share this fixture.

    Returns
    -------
    pandas.DataFrame
        The file output/tables/sq2/primary/threshold_h3_summary.csv.
    """
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "output", "tables", "sq2", "primary", "threshold_h3_summary.csv")
    if not os.path.exists(path):
        pytest.skip("threshold_h3_summary.csv absent; run 10 first")
    return pd.read_csv(path)


# =============================================================
# SAMPLE-BASED FIXTURES (session scope)
# =============================================================

def _fixture_path(filename: str) -> str:
    """Return the path of a file in tests/fixtures/.

    Parameters
    ----------
    filename : str
        File name inside the fixture directory.

    Returns
    -------
    str
        The joined path.
    """
    return os.path.join(FIXTURE_DIR, filename)


def _skip_if_missing(path: str) -> None:
    """Skip the test when a fixture file is absent.

    Parameters
    ----------
    path : str
        Fixture file to check.
    """
    if not os.path.exists(path):
        pytest.skip(
            f"Test fixture not found: {path}\n"
            "Run 'python tests/create_test_sample.py' to generate it."
        )


@pytest.fixture(scope="session")  # type: ignore[misc]
def nfip_sample() -> pd.DataFrame:
    """Load the sampled NFIP analysis dataset once per session.

    Returns
    -------
    pandas.DataFrame
        The sample, with the policy dates parsed as datetimes.
    """
    path = _fixture_path("nfip_test_sample.parquet")
    _skip_if_missing(path)
    df = pd.read_parquet(path)
    df["policyEffectiveDate"]   = pd.to_datetime(df["policyEffectiveDate"])
    df["policyTerminationDate"] = pd.to_datetime(df["policyTerminationDate"])
    return df


@pytest.fixture(scope="session")  # type: ignore[misc]
def acs_sample() -> dict[str, dict[int, pd.DataFrame]]:
    """Load the ACS test samples for five tables and both years.

    Returns
    -------
    dict
        Nested as acs_sample[table_id][year] -> pandas.DataFrame.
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
