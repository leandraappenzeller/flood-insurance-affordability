"""Tests that SQ1 artefacts change only where the change ledger allows.

`LEDGER` lists every artefact and column that the current code may change
against the frozen baseline, with a task and a reason. An artefact off the
ledger must equal the baseline: byte-identical for parquet, within `RTOL`
for numeric CSV columns, exactly equal for CSV strings and equal up to the
volatile keys for a run manifest. An artefact on the ledger may change
only in its declared columns, and a declared change that did not happen
also fails, so stale entries cannot excuse later drift.

Notes
-----
Reads the frozen baseline tests/baseline/sq1_current/, written by
tests/capture_sq1_baseline.py and never re-captured as the work proceeds,
because a baseline that moves with the code proves nothing. The older
fixture tests/baseline/tables/ belongs to test_regression_counting_unit.py.
Once the baseline is re-frozen from a run, the entries that run realised
leave `LEDGER`; it holds only live entries.

The tests run no analysis script and never modify the baseline; a
baseline artefact missing from the working tree fails. Run the SQ1 chain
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
    retired_on : str, default ""
        ISO date the entry was retired; empty while it is live.
    retired_reason : str, default ""
        Why the entry was retired.
    """

    artefact: str
    columns: tuple[str, ...]
    change: str
    task: str
    reason: str
    retired_on: str = ""
    retired_reason: str = ""


# ---------------------------------------------------------------
# THE LIVE LEDGER
# ---------------------------------------------------------------
# An entry licenses a change to the named columns of the named artefact, never
# to the whole file. An empty LEDGER means every artefact must match the frozen
# baseline. LEDGER is bound below the entry groups it holds.

# ---------------------------------------------------------------
# LIVE: Connecticut tract rename in 09's policy-level record
# ---------------------------------------------------------------
# The columns and keys in which the artefacts of 09 (both bases), 09b and 09d
# differ from this baseline after the rename. A re-freeze of the baseline
# from that run spends them.
_F137_COLUMNS_03: tuple[str, ...] = (
    "coverage_context", "premium_difference_nominal_percent_cbo_aligned",
    "premium_difference_real_percent_cbo_aligned", "project_median_premium_cbo_aligned_usd",
    "sample_mean_building_coverage", "share_policies_at_building_limit",
    "share_policies_with_contents")
_F137_COLUMNS_05: tuple[str, ...] = (
    "policy_level_mean_building_coverage", "policy_level_mean_premium_nominal",
    "share_policies_at_building_limit", "share_policies_with_contents")
_F137_PRIMARY_MANIFEST_KEYS: tuple[str, ...] = (
    "/inputs[6]/path", "/inputs[6]/sha256", "/inputs[7]/path", "/inputs[7]/sha256",
    "/provenance/inputs[6]/path", "/provenance/inputs[6]/sha256",
    "/provenance/inputs[6]/size_bytes", "/provenance/inputs[6]/status",
    "/provenance/inputs[7]/path", "/provenance/inputs[7]/sha256",
    "/provenance/inputs[7]/size_bytes", "/provenance/inputs[7]/status",
    "/sample_coverage/primary_year/mean_building_coverage",
    "/sample_coverage/primary_year/share_policies_at_building_limit",
    "/sample_coverage/primary_year/share_policies_with_contents")
_F137_REASON = (
    "F-137: 09's policy-level record renames the policies' Connecticut tract codes "
    "with core_geo.harmonize_ct_tracts before joining them to 07's renamed tract keys; "
    "about 13,700 policies a year re-enter the policy-level premium and coverage "
    "columns (the policy count now equals the tract sample's)")
_F137_MANIFEST_REASON = (
    "F-137: 09 declares and hashes the two Census files of the CT rename "
    "(inputs 6 and 7) and records the corrected policy-level coverage")
_F137_DEPENDS_REASON = (
    "F-137: 09b records the sha256 of the primary tables 03 and 05 it read, which "
    "the corrected policy-level record changed")
_F137_2026_10: tuple[LedgerEntry, ...] = tuple(
    entry
    for tree in ("output/tables/sq1", "output/tables/sq1/owner_income_B25119")
    for entry in (
        LedgerEntry(f"{tree}/primary/03_benchmark_comparison_2024.csv", _F137_COLUMNS_03,
                    "modified", "F-137", _F137_REASON),
        LedgerEntry(f"{tree}/primary/05_context_change_2023_2024.csv", _F137_COLUMNS_05,
                    "modified", "F-137", _F137_REASON),
        LedgerEntry(f"{tree}/primary/sq1_primary_manifest.json",
                    _F137_PRIMARY_MANIFEST_KEYS, "modified", "F-137", _F137_MANIFEST_REASON),
        LedgerEntry(f"{tree}/robustness/sq1_robustness_manifest.json",
                    ("/depends_on_primary/sha256/03_benchmark_comparison_2024.csv",
                     "/depends_on_primary/sha256/05_context_change_2023_2024.csv"),
                    "modified", "F-137", _F137_DEPENDS_REASON),
    )
) + (
    LedgerEntry("output/tables/sq1/appendix/sq1_choi_appendix_manifest.json",
                ("/input_hashes/output/tables/sq1/primary/03_benchmark_comparison_2024.csv",),
                "modified", "F-137",
                "F-137: 09d records the sha256 of primary table 03 it read, which the "
                "corrected policy-level record changed"),
)

# ---------------------------------------------------------------
# LIVE: three tract rankings no longer written by 09
# ---------------------------------------------------------------
# 09 does not write the top-10 tract rankings or the no-floor UNSTABLE ranking
# (the thesis cites none of them), and their frozen copies are not in
# MANIFEST.sha256. The primary manifest's list of written files is three
# entries shorter.
_CL59_2026_10: tuple[LedgerEntry, ...] = tuple(
    LedgerEntry(f"{tree}/primary/sq1_primary_manifest.json", ("/outputs/*",),
                "modified", "CL-5.9",
                "CL-5.9: 09 stops writing top_fiar_tracts, top_premium_tracts and the "
                "no-policy-floor UNSTABLE ranking, so /outputs lists three files fewer")
    for tree in ("output/tables/sq1", "output/tables/sq1/owner_income_B25119"))

# ---------------------------------------------------------------
# LIVE: source-check text changes
# ---------------------------------------------------------------
# Text only: table 03 says that CBO counts the policy fee, the reserve fund
# assessment and the HFIAA surcharge as premium (pp. 8, 24), and 09d describes
# the Choi et al. (2024) 1% value as the paper (p. 6) and the first author
# (16.07.2026) do. No number moves.
_CL513_2026_10: tuple[LedgerEntry, ...] = tuple(
    LedgerEntry(f"{tree}/primary/03_benchmark_comparison_2024.csv",
                ("premium_comparison_limitations",), "modified", "CL-5.13",
                "CL-5.13: the premium-component sentence follows CBO pp. 8 and 24")
    for tree in ("output/tables/sq1", "output/tables/sq1/owner_income_B25119")
) + (
    LedgerEntry("output/tables/sq1/appendix/a05_choi_appendix_summary.csv",
                ("main_limitation", "thesis_ready_conclusion"), "modified", "CL-5.13",
                "CL-5.13: the Choi construction as stated on p. 6 and by the first author"),
    LedgerEntry("output/tables/sq1/appendix/sq1_choi_appendix_manifest.json",
                ("/comparability/known_source_differences/*",
                 "/result/thesis_ready_conclusion"), "modified", "CL-5.13",
                "CL-5.13: the Choi construction as stated on p. 6 and by the first author"),
)

LEDGER: tuple[LedgerEntry, ...] = _F137_2026_10 + _CL59_2026_10 + _CL513_2026_10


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
    """Return the frozen and the current path of one artefact.

    Parameters
    ----------
    artefact : str
        Project-relative path of the artefact.

    Returns
    -------
    tuple of str
        (frozen path, current path).
    """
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

    Deleting an artefact must not satisfy the baseline.
    """
    if any(e.change == "moved" for e in ledger_for(artefact)):
        # A declared path move: the baseline keeps the old key until it is
        # re-frozen, so absence at the old path is the declared change.
        pytest.skip("declared in the ledger as a path move (D-RULE)")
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
