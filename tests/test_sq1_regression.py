"""Tests that SQ1 artefacts change only where the change ledger allows.

`LEDGER` lists every artefact and column that the current code may change
against the frozen baseline, with a task and a reason. An artefact off the
ledger must equal the baseline: within `RTOL` for numeric parquet and CSV
columns, exactly equal for the other columns and equal up to the volatile
keys for a run manifest. An artefact on the ledger may change
only in its declared columns, and a declared change that did not happen
also fails, so stale entries cannot excuse later drift.

Notes
-----
Reads the frozen baseline tests/baseline/sq1_current/, written by
tests/capture_sq1_baseline.py. It is re-captured only deliberately, after a
run that realises the ledger entries, because a baseline that moves with
the code proves nothing; the entries that run realised then leave
`LEDGER`, so it holds only live entries. The older fixture
tests/baseline/tables/ belongs to test_regression_counting_unit.py.

The tests run no analysis script and never modify the baseline; a
baseline artefact missing from the working tree fails, except that the
data/processed/ intermediates skip while data/processed/ is empty. Run the SQ1 chain
first (07, then 09 and 09b for each basis, then 09d for B19013 only and
09e; commands in README.md), or the comparison uses stale artefacts.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

import pytest

import helpers

# The SQ2 ledger shares these comparison primitives. tests/test_environment_agreement.py
# reads VOLATILE_MANIFEST_KEYS under this module's name.
from regression_compare import (
    VOLATILE_MANIFEST_KEYS,  # noqa: F401 - re-exported; tests/test_environment_agreement.py imports it from here
    diff_csv,
    diff_json,
    diff_parquet,
    is_licensed,
)

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASELINE_ARTEFACTS = os.path.join(REPO_ROOT, "tests", "baseline", "sq1_current", "artefacts")
BASELINE_MANIFEST = os.path.join(REPO_ROOT, "tests", "baseline", "sq1_current", "MANIFEST.sha256")


# =============================================================
# THE CHANGE LEDGER
# =============================================================

@dataclass(frozen=True)
class LedgerEntry:
    """One declared, intentional change to an SQ1 artefact.

    Attributes
    ----------
    artefact : str
        Project-relative path, exactly as in MANIFEST.sha256.
    columns : tuple of str
        Columns or JSON key paths the change may touch. ("*",) licenses the
        whole file and needs a reason why a column list was not possible,
        such as a changed row count.
    change : str
        One of added, modified, removed, restructured, new_file or moved.
        "moved" is a path change with identical bytes.
    task : str
        Task identifier, so a reviewer can find the intent.
    reason : str
        Why the artefact changes; read by a human, not by the tests.
    """

    artefact: str
    columns: tuple[str, ...]
    change: str
    task: str
    reason: str


# ---------------------------------------------------------------
# THE LIVE LEDGER
# ---------------------------------------------------------------
# An entry licenses a change to the named columns of the named artefact, never
# to the whole file. An empty LEDGER means every artefact must match the frozen
# baseline. LEDGER is bound below the entry groups it holds.

# The baseline was re-frozen from the GIT-STATE full run (2026-11-03), which
# spent the RESTRUCTURE entries; earlier entries are in the git history of
# this file.

# COLUMN-NAMES (2026-11-04, docs/decisions_sq1.md): Batch A renames the result
# columns whose names said something their values are not. No value moves.
_COLUMN_NAMES_TASK: str = "COLUMN-NAMES (Batch A, 2026-11-04)"
_COLUMN_NAMES: tuple[LedgerEntry, ...] = (
    LedgerEntry(
        artefact="output/tables/sq1/appendix/a04_choi_robustness_summary.csv",
        columns=
            ("primary_above_1pct", "primary_estimate", "primary_estimate_percent",
             "reference_above_1pct", "reference_estimate", "reference_estimate_percent"),
        change="restructured",
        task=_COLUMN_NAMES_TASK,
        reason=(
            "09d table a04: primary_estimate, primary_estimate_percent and primary_above_1pct "
            "are renamed reference_*, because they hold the value each check is compared with")),
    LedgerEntry(
        artefact="output/tables/sq1/appendix/a05_choi_appendix_summary.csv",
        columns=
            ("choi_analog_estimate", "choi_analog_estimate_percent", "primary_estimate",
             "primary_estimate_percent"),
        change="restructured",
        task=_COLUMN_NAMES_TASK,
        reason=(
            "09d table a05: primary_estimate(_percent) is renamed "
            "choi_analog_estimate(_percent), because the value is the mean-premium Choi "
            "analog, not the H1 estimate")),
    LedgerEntry(
        artefact="output/tables/sq1/owner_income_B25119/primary/06_fiar_percentiles_by_year.csv",
        columns=
            ("P10", "P10_policy_weighted", "P25", "P25_policy_weighted", "P50",
             "P50_policy_weighted", "P75", "P75_policy_weighted", "P90", "P90_policy_weighted",
             "P95", "P95_policy_weighted", "P99", "P99_policy_weighted"),
        change="restructured",
        task=_COLUMN_NAMES_TASK,
        reason=(
            "09 table 06: P10 to P99 are renamed P*_policy_weighted, because these "
            "percentiles are policy-weighted while the H1 median is equal-weighted")),
    LedgerEntry(
        artefact="output/tables/sq1/owner_income_B25119/robustness/r06_robustness_summary.csv",
        columns=
            ("benchmark_reading_primary", "benchmark_reading_reference", "primary_estimate",
             "primary_sample_policies", "primary_sample_tracts", "reference_estimate",
             "reference_sample_policies", "reference_sample_tracts"),
        change="restructured",
        task=_COLUMN_NAMES_TASK,
        reason=(
            "09b: primary_estimate, primary_sample_tracts, primary_sample_policies and "
            "benchmark_reading_primary are renamed reference_*, because under "
            "COMPARE_INTERNAL they hold the check's own reference")),
    LedgerEntry(
        artefact="output/tables/sq1/owner_income_B25119/robustness/r07_burden_band_robustness.csv",
        columns=
            ("primary_estimate", "reference_estimate"),
        change="restructured",
        task=_COLUMN_NAMES_TASK,
        reason=(
            "09b: primary_estimate is renamed reference_estimate, as in r06")),
    LedgerEntry(
        artefact=("output/tables/sq1/owner_income_B25119/robustness/"
                  "r08_income_denominator_precision.csv"),
        columns=
            ("primary_estimate", "reference_estimate"),
        change="restructured",
        task=_COLUMN_NAMES_TASK,
        reason=(
            "09b: primary_estimate is renamed reference_estimate, as in r06")),
    LedgerEntry(
        artefact="output/tables/sq1/owner_income_B25119/robustness/sq1_robustness_manifest.json",
        columns=
            ("/checks[*]/benchmark_reading_primary", "/checks[*]/benchmark_reading_reference",
             "/checks[*]/primary_estimate", "/checks[*]/reference_estimate",
             "/depends_on_primary/sha256/06_fiar_percentiles_by_year.csv"),
        change="modified",
        task=_COLUMN_NAMES_TASK,
        reason=(
            "the manifest's check records carry the keys renamed in r06; depends_on_primary "
            "records the new bytes of table 06")),
    LedgerEntry(
        artefact="output/tables/sq1/primary/06_fiar_percentiles_by_year.csv",
        columns=
            ("P10", "P10_policy_weighted", "P25", "P25_policy_weighted", "P50",
             "P50_policy_weighted", "P75", "P75_policy_weighted", "P90", "P90_policy_weighted",
             "P95", "P95_policy_weighted", "P99", "P99_policy_weighted"),
        change="restructured",
        task=_COLUMN_NAMES_TASK,
        reason=(
            "09 table 06: P10 to P99 are renamed P*_policy_weighted, because these "
            "percentiles are policy-weighted while the H1 median is equal-weighted")),
    LedgerEntry(
        artefact="output/tables/sq1/robustness/r06_robustness_summary.csv",
        columns=
            ("benchmark_reading_primary", "benchmark_reading_reference", "primary_estimate",
             "primary_sample_policies", "primary_sample_tracts", "reference_estimate",
             "reference_sample_policies", "reference_sample_tracts"),
        change="restructured",
        task=_COLUMN_NAMES_TASK,
        reason=(
            "09b: primary_estimate, primary_sample_tracts, primary_sample_policies and "
            "benchmark_reading_primary are renamed reference_*, because under "
            "COMPARE_INTERNAL they hold the check's own reference")),
    LedgerEntry(
        artefact="output/tables/sq1/robustness/r07_burden_band_robustness.csv",
        columns=
            ("primary_estimate", "reference_estimate"),
        change="restructured",
        task=_COLUMN_NAMES_TASK,
        reason=(
            "09b: primary_estimate is renamed reference_estimate, as in r06")),
    LedgerEntry(
        artefact="output/tables/sq1/robustness/r08_income_denominator_precision.csv",
        columns=
            ("primary_estimate", "reference_estimate"),
        change="restructured",
        task=_COLUMN_NAMES_TASK,
        reason=(
            "09b: primary_estimate is renamed reference_estimate, as in r06")),
    LedgerEntry(
        artefact="output/tables/sq1/robustness/sq1_robustness_manifest.json",
        columns=
            ("/checks[*]/benchmark_reading_primary", "/checks[*]/benchmark_reading_reference",
             "/checks[*]/primary_estimate", "/checks[*]/reference_estimate",
             "/depends_on_primary/sha256/06_fiar_percentiles_by_year.csv"),
        change="modified",
        task=_COLUMN_NAMES_TASK,
        reason=(
            "the manifest's check records carry the keys renamed in r06; depends_on_primary "
            "records the new bytes of table 06")),
)
LEDGER: tuple[LedgerEntry, ...] = _COLUMN_NAMES


def ledger_for(artefact: str) -> list[LedgerEntry]:
    """Return every ledger entry that covers one artefact.

    Parameters
    ----------
    artefact : str
        Project-relative path of the artefact.

    Returns
    -------
    list of LedgerEntry
        The entries of `LEDGER` for that artefact.
    """
    return helpers.ledger_for(LEDGER, artefact)


def licensed_columns(artefact: str) -> set[str]:
    """Return the columns that any ledger entry licenses for an artefact.

    Parameters
    ----------
    artefact : str
        Project-relative path of the artefact.

    Returns
    -------
    set of str
        Union of the licensed columns or key paths.
    """
    return helpers.licensed_columns(LEDGER, artefact)


# =============================================================
# BASELINE ACCESS
# =============================================================

def read_baseline_manifest() -> dict[str, str]:
    """Read the frozen baseline manifest.

    Skips the calling test when the manifest is absent.

    Returns
    -------
    dict
        Project-relative path to sha256 digest, for every frozen artefact.
    """
    if not os.path.exists(BASELINE_MANIFEST):
        pytest.skip(
            f"No SQ1 baseline at {BASELINE_MANIFEST}; "
            "run `python tests/capture_sq1_baseline.py` after running the chain.")
    out: dict[str, str] = {}
    with open(BASELINE_MANIFEST, encoding="utf-8") as fh:
        for raw_line in fh:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            digest, path = line.split("  ", 1)
            out[path] = digest
    return out


BASELINE = read_baseline_manifest() if os.path.exists(BASELINE_MANIFEST) else {}
ARTEFACTS = sorted(BASELINE)


def _pair(artefact: str) -> tuple[str, str]:
    """Return the frozen and the current path of one artefact."""
    return (os.path.join(BASELINE_ARTEFACTS, artefact),
            os.path.join(REPO_ROOT, artefact))


# =============================================================
# COMPARISON PRIMITIVES
# =============================================================


def diff_artefact(artefact: str) -> set[str]:
    """Return what changed in one artefact against the baseline.

    Parameters
    ----------
    artefact : str
        Project-relative path of the artefact.

    Returns
    -------
    set of str
        Changed columns for CSV and parquet, changed key paths for JSON.
    """
    old_path, new_path = _pair(artefact)
    if artefact.endswith(".json"):
        return diff_json(old_path, new_path)
    if artefact.endswith(".parquet"):
        return diff_parquet(old_path, new_path)
    return diff_csv(old_path, new_path)


# =============================================================
# TESTS
# =============================================================

@pytest.mark.parametrize("artefact", ARTEFACTS)
def test_artefact_present(artefact: str) -> None:
    """Check that every frozen artefact still exists.

    Deleting an artefact must not satisfy the baseline. In a checkout
    without data/processed/ the intermediates skip.
    """
    processed = os.path.join(REPO_ROOT, "data", "processed")
    if artefact.startswith("data/processed/") and not (
            os.path.isdir(processed) and os.listdir(processed)):
        pytest.skip("data/processed/ is empty: it is not tracked; run the chain")
    if any(e.change == "moved" for e in ledger_for(artefact)):
        # A declared path move: the baseline keeps the old key until it is
        # re-frozen, so absence at the old path is the declared change.
        pytest.skip("declared in the ledger as a path move")
    _, current = _pair(artefact)
    assert os.path.exists(current), (
        f"{artefact} is in the baseline but absent from the working tree. "
        "Run the SQ1 chain, or declare its removal in the ledger.")


@pytest.mark.parametrize("artefact", ARTEFACTS)
def test_only_declared_changes(artefact: str) -> None:
    """Check that nothing changed that the ledger does not license."""
    _, current = _pair(artefact)
    if not os.path.exists(current):
        pytest.skip("covered by test_artefact_present")

    changed = diff_artefact(artefact)
    licensed = licensed_columns(artefact)
    undeclared = (set() if "*" in licensed
                  else {c for c in changed if not is_licensed(c, licensed)})

    assert not undeclared, (
        f"\n{artefact} changed in {len(undeclared)} undeclared column(s)/key(s):\n"
        + "\n".join(f"    {c}" for c in sorted(undeclared))
        + "\n\nEither the change is unintended, or it belongs in LEDGER in "
          "tests/test_sq1_regression.py with the task and the reason.")


def test_ledger_entries_are_live() -> None:
    """Check that every ledger entry describes a change that happened.

    A stale entry would excuse a later, unrelated change to its column.
    """
    dead: list[str] = []
    for entry in LEDGER:
        _, current = _pair(entry.artefact)
        if entry.artefact not in BASELINE:
            if entry.change != "new_file":
                dead.append(f"{entry.artefact}: not in the baseline and not declared 'new_file'")
            continue
        if not os.path.exists(current):
            continue
        changed = diff_artefact(entry.artefact)
        if "*" in entry.columns:
            if not changed:
                dead.append(f"{entry.artefact}: declared changed, but is identical")
            continue
        # A declared column is live if it changed; a subtree entry is live if
        # anything inside the subtree changed.
        never = [c for c in entry.columns
                 if not any(is_licensed(ch, {c}) for ch in changed)]
        if never:
            dead.append(f"{entry.artefact}: declared column(s) {never} did not change")
    assert not dead, (
        "Stale ledger entries — declared changes that did not happen:\n"
        + "\n".join(f"    {d}" for d in dead))


def test_ledger_is_well_formed() -> None:
    """Check that every entry names a task, a reason and a known change kind."""
    for entry in LEDGER:
        assert entry.task, f"{entry.artefact}: ledger entry has no task"
        assert len(entry.reason) > 20, (
            f"{entry.artefact}: ledger reason is too short to be a reason: {entry.reason!r}")
        assert entry.columns, f"{entry.artefact}: ledger entry licenses no columns"
        assert entry.change in {"added", "modified", "removed", "restructured",
                                "new_file", "moved"}, (
            f"{entry.artefact}: unknown change kind {entry.change!r}")


# =============================================================
# THE COMPARISON ITSELF - what diff_json can and cannot see
# =============================================================

# One class for both regression modules, built over this module's manifests.
TestEmptyContainersAreLeaves = helpers.empty_container_footprint_class(
    [a for a in ARTEFACTS if a.endswith(".json")])
