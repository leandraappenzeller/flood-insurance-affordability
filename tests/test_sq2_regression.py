"""Tests that a change to SQ2 moves exactly what the change ledger declares.

The tests compare the SQ2 artefacts on disk with the frozen baseline in
tests/baseline/sq2_current. Every artefact and column a change may move
is listed in `LEDGER` with its task and reason. An artefact outside the
ledger must be unchanged, a ledger artefact may change only in its
declared columns, and every declared change must have happened
(`test_ledger_entries_are_live`), so stale entries cannot excuse later
drift.

Notes
-----
Reads the artefacts already on disk and the baseline that
tests/capture_sq2_baseline.py writes; runs no analysis and never changes
the baseline. Run the SQ2 chain first, or the comparison is against stale
artefacts. A missing current artefact fails; the data/processed/
intermediates skip while data/processed/ is empty. Without the baseline every
test skips with `PENDING_REASON`, because a suite that passed on a
missing baseline would report no regressions while checking nothing.

CSV numeric columns are compared within `RTOL`, string columns exactly
and manifests modulo their volatile keys (tests/regression_compare.py).
A byte-copied artefact is compared column by column, so an entry may name
columns. An artefact frozen as SHA-256 plus shape cannot be attributed to
a column, so `test_ledger_is_well_formed` allows only the whole-file
licence ("*",) for it.

An entry describes the transition between two frozen baselines. Add it
to `LEDGER`, run the chain and this module, and only then re-capture the
baseline, because a re-capture overwrites the evidence. The re-capture
spends the entries, and they leave `LEDGER`, so it holds only live
entries; the register (docs/decisions_sq1.md) and the git history of this
file keep the record.
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass

import pytest

import helpers

# The artefact list, the strategies and the two file primitives come from the
# capture script: a list that disagreed with the script that wrote the baseline
# would give the ledger a blind spot that nothing reports.
_TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _TESTS_DIR not in sys.path:
    sys.path.insert(0, _TESTS_DIR)

from capture_sq2_baseline import (  # noqa: E402 — path set immediately above
    ARTEFACT_DIR,
    ARTEFACTS,
    COPY_ARTEFACTS,
    HASH_SHAPE,
    HASH_SHAPE_ARTEFACTS,
    MANIFEST_PATH,
    REPO_ROOT,
    STRATEGY,
    parquet_shape,
    sha256_file,
)

# The comparison primitives are shared with the SQ1 ledger (tests/regression_compare.py).
from regression_compare import (  # noqa: E402 - the path is set above
    diff_csv,
    diff_json,
    is_licensed,
)

# The skip reason while no baseline is captured. The baseline exists, so the
# skip is dormant; it stays because the baseline is re-captured after every
# accepted numeric change.
PENDING_REASON = ("SQ2 baseline not captured "
                  "(tests/baseline/sq2_current/MANIFEST.json missing)")

BASELINE_PRESENT = os.path.exists(MANIFEST_PATH)

pytestmark = pytest.mark.skipif(not BASELINE_PRESENT, reason=PENDING_REASON)


# =============================================================
# THE CHANGE LEDGER
# =============================================================

@dataclass(frozen=True)
class LedgerEntry:
    """One declared, intentional change to an SQ2 artefact.

    Attributes
    ----------
    artefact : str
        Project-relative path, exactly as in MANIFEST.json.
    columns : tuple of str
        Columns or JSON key paths the change may touch. ("*",) licenses the
        whole file; its reason must say why no column-level declaration
        was possible, e.g. a changed row count or a hash_shape artefact.
    change : str
        One of added, modified, removed, restructured, new_file, moved.
        "moved" is a path change with identical bytes. It needs its own kind
        because the checks key on the path, so a move would otherwise read
        as a stale entry or an undeclared deletion.
    task : str
        Task identifier, so a reviewer can find the intent.
    reason : str
        Why the artefact moves; read by a human, not by the test.
    """

    artefact: str
    columns: tuple[str, ...]
    change: str
    task: str
    reason: str


# ---------------------------------------------------------------
# THE LIVE LEDGER
# ---------------------------------------------------------------
# An entry licenses a change to the named columns of the named artefact.
# An empty LEDGER means every artefact must match the frozen baseline.

# The baseline was re-frozen from the Batch C run (2026-11-04), which spent
# the last entries; earlier entries are in the git history of this file.
_BATCH_F = "BATCH-F (2026-11-06), H2 moved"
LEDGER: tuple[LedgerEntry, ...] = (
    LedgerEntry(
        artefact="output/tables/sq2/primary/h2_year_change.csv",
        columns=("*",), change="moved", task=_BATCH_F,
        reason=("The H2 year-change test moved from 10b_SQ2_robustness to "
                "10_SQ2_indicators, and its table from "
                "sq2/robustness/threshold_h2_year_change.csv to "
                "sq2/primary/h2_year_change.csv. The estimator, the sample, the "
                "seed and the draws are unchanged, so the bytes must be identical "
                "to the frozen copy under the old path; the whole-file licence "
                "is needed only because the frozen copy sits under that path.")),
    LedgerEntry(
        artefact="output/tables/sq2/primary/sq2_indicators_manifest.json",
        columns=("*",), change="modified", task=_BATCH_F,
        reason=("10_SQ2_indicators now runs H2: its manifest gains the H2 table "
                "in its outputs, the verdict flags and the config key "
                "h2_bootstrap_draws, and its role changes. Whole file, because "
                "the outputs list changes length and every later list index "
                "moves.")),
    LedgerEntry(
        artefact="output/tables/sq2/robustness/sq2_robustness_manifest.json",
        columns=("*",), change="modified", task=_BATCH_F,
        reason=("10b no longer runs H2: its manifest loses the H2 table from "
                "its outputs and the H2 config keys, and its role and verdict "
                "flags change. Whole file, because the outputs list changes "
                "length and every later list index moves.")),
)


def ledger_for(artefact: str) -> list[LedgerEntry]:
    """Return every live ledger entry covering an artefact.

    Parameters
    ----------
    artefact : str
        Project-relative artefact path.

    Returns
    -------
    list of LedgerEntry
        The entries of `LEDGER` for `artefact`.
    """
    return helpers.ledger_for(LEDGER, artefact)


def licensed_columns(artefact: str) -> set[str]:
    """Return the union of columns the live ledger licenses for an artefact.

    Parameters
    ----------
    artefact : str
        Project-relative artefact path.

    Returns
    -------
    set of str
        Licensed columns or key paths; contains "*" for a whole-file licence.
    """
    return helpers.licensed_columns(LEDGER, artefact)


# =============================================================
# BASELINE ACCESS
# =============================================================

def read_baseline() -> dict[str, dict]:
    """Read the frozen record of every artefact from MANIFEST.json.

    Returns
    -------
    dict
        Project-relative path to its frozen record.
    """
    with open(MANIFEST_PATH, encoding="utf-8") as fh:
        return json.load(fh)["artefacts"]


BASELINE: dict[str, dict] = read_baseline() if BASELINE_PRESENT else {}

# Parametrisation comes from the capture script's static list, not from the
# baseline, so the pending state still names every artefact it is waiting for.
ALL_ARTEFACTS: tuple[str, ...] = tuple(path for path, _ in ARTEFACTS)


def _pair(artefact: str) -> tuple[str, str]:
    """Return the frozen and the current path of a byte-copied artefact."""
    return (os.path.join(ARTEFACT_DIR, artefact),
            os.path.join(REPO_ROOT, artefact))


# =============================================================
# COMPARISON PRIMITIVES
# =============================================================


def diff_artefact(artefact: str) -> set[str]:
    """Return every changed CSV column or JSON key path of an artefact.

    Parameters
    ----------
    artefact : str
        Project-relative path of a byte-copied artefact.

    Returns
    -------
    set of str
        Changed columns (CSV) or key paths (JSON).

    Raises
    ------
    AssertionError
        If the artefact is neither CSV nor JSON.
    """
    old_path, new_path = _pair(artefact)
    if artefact.endswith(".json"):
        return diff_json(old_path, new_path)
    if artefact.endswith(".csv"):
        return diff_csv(old_path, new_path, comment="#")
    raise AssertionError(
        f"{artefact} is frozen by byte copy but is neither .csv nor .json; "
        "add a comparison primitive for its format rather than skipping it.")


# =============================================================
# TESTS
# =============================================================

@pytest.mark.parametrize("artefact", ALL_ARTEFACTS)
def test_artefact_present(artefact: str) -> None:
    """Check that every frozen artefact still exists.

    Deleting an artefact must not satisfy its regression baseline. In a
    checkout without data/processed/ the intermediates skip.
    """
    processed = os.path.join(REPO_ROOT, "data", "processed")
    if artefact.startswith("data/processed/") and not (
            os.path.isdir(processed) and os.listdir(processed)):
        pytest.skip("data/processed/ is empty: it is not tracked; run the chain")
    current = os.path.join(REPO_ROOT, artefact)
    assert os.path.exists(current), (
        f"{artefact} is in the baseline but absent from the working tree. "
        "Run the SQ2 chain, or declare its removal in the ledger.")


@pytest.mark.parametrize("artefact", COPY_ARTEFACTS)
def test_only_declared_changes(artefact: str) -> None:
    """Check that a byte-copied artefact changed only where licensed."""
    current = os.path.join(REPO_ROOT, artefact)
    if not os.path.exists(current):
        pytest.skip("covered by test_artefact_present")

    licensed = licensed_columns(artefact)
    if "*" in licensed:
        # With the whole file licensed the column diff cannot change the
        # outcome, and for a moved artefact it cannot be computed, because the
        # frozen copy sits under the old path.
        pytest.skip("declared in the ledger as a whole-file change")
    changed = diff_artefact(artefact)
    undeclared = {c for c in changed if not is_licensed(c, licensed)}

    assert not undeclared, (
        f"\n{artefact} changed in {len(undeclared)} undeclared column(s)/key(s):\n"
        + "\n".join(f"    {c}" for c in sorted(undeclared))
        + "\n\nEither the change is unintended, or it belongs in LEDGER in "
          "tests/test_sq2_regression.py with the task and the reason.")


@pytest.mark.parametrize("artefact", HASH_SHAPE_ARTEFACTS)
def test_hash_and_shape_unchanged(artefact: str) -> None:
    """Check an artefact frozen as SHA-256 plus shape.

    The digest decides; the shape is reported beside it, so a failure says
    whether rows, columns or values within an unchanged shape moved.
    """
    current = os.path.join(REPO_ROOT, artefact)
    if not os.path.exists(current):
        pytest.skip("covered by test_artefact_present")
    if "*" in licensed_columns(artefact):
        pytest.skip("declared in the ledger as a whole-file change")

    frozen = BASELINE[artefact]
    rows, columns = parquet_shape(current)
    digest = sha256_file(current)

    if digest == frozen["sha256"]:
        return

    detail = [f"    sha256 {frozen['sha256'][:16]}… -> {digest[:16]}…"]
    if rows != frozen["n_rows"]:
        detail.append(f"    rows   {frozen['n_rows']} -> {rows}")
    gained = [c for c in columns if c not in frozen["columns"]]
    lost = [c for c in frozen["columns"] if c not in columns]
    if gained:
        detail.append(f"    columns gained: {gained}")
    if lost:
        detail.append(f"    columns lost:   {lost}")
    if rows == frozen["n_rows"] and not gained and not lost:
        detail.append("    shape is unchanged, so VALUES moved inside it")

    raise AssertionError(
        f"\n{artefact} differs from the frozen baseline:\n"
        + "\n".join(detail)
        + "\n\nThis artefact is frozen as SHA-256 + shape, so the change cannot "
          "be attributed to a column. Declare it in LEDGER with the whole-file "
          "licence (\"*\",) and a reason, or find out why it moved.")


def test_ledger_entries_are_live() -> None:
    """Check that every live ledger entry describes a change that happened.

    A stale entry would license a column that no longer moves and excuse a
    later, unrelated change to it.
    """
    dead: list[str] = []
    for entry in LEDGER:
        current = os.path.join(REPO_ROOT, entry.artefact)
        if entry.artefact not in BASELINE:
            # A new_file has no baseline entry yet; a moved one has it under
            # the old path. Neither is a stale declaration.
            if entry.change not in ("new_file", "moved"):
                dead.append(f"{entry.artefact}: not in the baseline and not "
                            f"declared 'new_file' or 'moved'")
            continue
        if not os.path.exists(current):
            continue
        if STRATEGY[entry.artefact] == HASH_SHAPE:
            if sha256_file(current) == BASELINE[entry.artefact]["sha256"]:
                dead.append(f"{entry.artefact}: declared changed, but is byte-identical")
            continue
        changed = diff_artefact(entry.artefact)
        if "*" in entry.columns:
            if not changed:
                dead.append(f"{entry.artefact}: declared changed, but is identical")
            continue
        never = [c for c in entry.columns
                 if not any(is_licensed(ch, {c}) for ch in changed)]
        if never:
            dead.append(f"{entry.artefact}: declared column(s) {never} did not change")
    assert not dead, (
        "Stale ledger entries — declared changes that did not happen:\n"
        + "\n".join(f"    {d}" for d in dead))


def test_ledger_is_well_formed() -> None:
    """Check that every entry has a task, a reason and a covered artefact.

    A ledger without reasons is a list of exemptions.
    """
    for entry in LEDGER:
        assert entry.task, f"{entry.artefact}: ledger entry has no task"
        assert len(entry.reason) > 20, (
            f"{entry.artefact}: ledger reason is too short to be a reason: {entry.reason!r}")
        assert entry.columns, f"{entry.artefact}: ledger entry licenses no columns"
        assert entry.change in {"added", "modified", "removed", "restructured",
                                "new_file", "moved"}, (
            f"{entry.artefact}: unknown change kind {entry.change!r}")
        assert entry.artefact in STRATEGY or entry.change == "new_file", (
            f"{entry.artefact}: not part of the SQ2 baseline artefact set. Add it to "
            "ARTEFACTS in tests/capture_sq2_baseline.py, or correct the path.")
        # A hash_shape artefact is compared by digest, so a column-level licence
        # would name columns this suite never inspects and license nothing.
        if STRATEGY.get(entry.artefact) == HASH_SHAPE:
            assert entry.columns == ("*",), (
                f"{entry.artefact} is frozen as SHA-256 + shape, which cannot be "
                f"compared column by column, so it can only be declared with the "
                f"whole-file licence (\"*\",) — not {entry.columns!r}.")


def test_baseline_covers_every_listed_artefact() -> None:
    """Check that the frozen manifest covers exactly the listed artefacts.

    A baseline captured against an older artefact list would leave the
    difference unchecked; the capture script's `verify_present` guards the
    other side.
    """
    frozen = set(BASELINE)
    listed = set(ALL_ARTEFACTS)
    assert frozen == listed, (
        "The frozen baseline and the artefact list disagree:\n"
        f"    frozen but not listed: {sorted(frozen - listed)}\n"
        f"    listed but not frozen: {sorted(listed - frozen)}\n"
        "Re-capture the baseline, or reconcile ARTEFACTS in "
        "tests/capture_sq2_baseline.py.")


# =============================================================
# THE COMPARISON ITSELF - what diff_json can and cannot see
# =============================================================

# One class for both regression modules, run on this module's JSON artefacts.
TestEmptyContainersAreLeaves = helpers.empty_container_footprint_class(
    [a for a in COPY_ARTEFACTS if a.endswith(".json")])
