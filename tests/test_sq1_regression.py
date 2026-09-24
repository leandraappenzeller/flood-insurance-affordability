"""
TEST_SQ1_REGRESSION.PY — the SQ1 change ledger
============================================================================
PURPOSE
-------
Prove, artefact by artefact, that a change to the SQ1 script family moved
EXACTLY what it was supposed to move and nothing else.

The mechanism is a declared CHANGE LEDGER. Every artefact and column that a
commit is ALLOWED to change is listed in `LEDGER` below, with the task that
changes it and the reason. The test then asserts two things:

  1. every artefact NOT on the ledger is identical to the frozen baseline —
     byte-identical for parquet, numerically identical to within `RTOL` for CSV
     numeric columns and exactly equal for CSV string columns, and identical
     modulo the volatile keys for a run manifest;

  2. every artefact ON the ledger changed ONLY in the declared columns — a
     ledger entry is a licence to change the named columns, never a blanket
     exemption for the whole file.

An undeclared change fails the test. A declared change that did not happen also
fails it (`test_ledger_entries_are_live`), so the ledger cannot accumulate stale
entries that quietly excuse future drift.

RETIREMENT
----------
A ledger entry describes a TRANSITION from one frozen baseline to the next. Once
the chain has been run and the baseline re-frozen from that run, the transition
has happened: the declared columns no longer differ from the baseline, and the
entry is spent. It is then RETIRED — stamped with the date and the reason by
`_retire` and moved, verbatim, into
docs/sq1_regression_ledger_retired_2026-09-17.md — rather than deleted, so the
record of what changed and why survives. That record lives in the archive file
rather than in this one; the author decision
that moved it is docs/decisions_sq1.md, entry "CL-2 B4", section 4. `LEDGER`
holds only entries that are still live; retired entries license nothing and are
not checked for liveness.

THE BASELINE
------------
`tests/baseline/sq1_current/`, written by `tests/capture_sq1_baseline.py` at the
commit recorded in that directory's README. It is frozen: it is NOT re-captured
as the work proceeds, because a baseline that moves with the code proves
nothing. It is deliberately separate from `tests/baseline/tables/`, which is the
older annual-window fixture owned by `test_regression_counting_unit.py`.

WHAT THIS FILE MAY NEVER DO
---------------------------
  * run an analysis script (it compares artefacts already on disk);
  * re-capture or modify the baseline;
  * skip an artefact silently — a missing current artefact is a failure.

RUN
---
  python -m pytest tests/test_sq1_regression.py -v

If the SQ1 chain has not been run since the last edit, the comparison is against
stale artefacts. Run the chain first: 07, then 09 and 09b for each basis, then 09c
and 09d (B19013 only) and 09e. The command list is in README.md.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field, replace

import numpy as np
import pandas as pd
import pytest

# The comparison primitives are shared with the SQ2 ledger (tests/regression_compare.py).
# VOLATILE_MANIFEST_KEYS is bound here as well: tests/test_environment_agreement.py reads it
# under this module's name.
from regression_compare import (
    VOLATILE_MANIFEST_KEYS,
    _flatten,
    _leaves_equal,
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
    """One declared, intentional change.

    artefact  project-relative path, exactly as it appears in MANIFEST.sha256.
    columns   the columns this change is allowed to touch. ("*",) licenses the
              whole file and must carry a reason saying why a column-level
              declaration was not possible (a changed row COUNT, for example,
              cannot be expressed as a column list).
    change    added | modified | removed | restructured | new_file | moved

              "moved" is a PATH change with identical bytes — the artefact
              left one location for another and nothing about its contents
              differs. It is distinct from "removed" because nothing was
              deleted, and from "modified" because no number changed; the
              only thing that moved is the key.
    task      the brief's task number, so a reviewer can find the intent.
    reason    why the artefact moves. Read by a human, not by the test.

    retired_on      ISO date the entry was retired, empty while it is live.
    retired_reason  why it was retired. Both are set by `_retire` when the
                    declared change has been realised and frozen into the
                    baseline; a retired entry stays readable in the record
                    file under docs/ but licenses nothing, because it is not
                    in `LEDGER`.
    """

    artefact: str
    columns: tuple[str, ...]
    change: str
    task: str
    reason: str
    retired_on: str = ""
    retired_reason: str = ""


# ---------------------------------------------------------------
# RETIRED ENTRIES — they live in the archive file named below
# ---------------------------------------------------------------
# Every declaration this ledger has carried so far is spent, and its complete
# text — declarations, comments, and the record of the re-freeze — lives,
# verbatim, in docs/sq1_regression_ledger_retired_2026-09-17.md (author
# decision: docs/decisions_sq1.md, entry "CL-2 B4", section 4). No test reads a
# retired entry, so none stays in this file.
#
# The mechanism stays. An entry that is spent is stamped with `_retire` and its
# declaration is appended to that record file; it never stays in `LEDGER`.


def _retire(entries: tuple[LedgerEntry, ...], on: str,
            reason: str) -> tuple[LedgerEntry, ...]:
    """Stamp a retirement date and reason onto spent entries."""
    return tuple(replace(e, retired_on=on, retired_reason=reason) for e in entries)


# ---------------------------------------------------------------
# THE LIVE LEDGER
# ---------------------------------------------------------------
# Each commit appends its own entries. An entry is a licence to change the named
# columns of the named artefact — never a blanket exemption for the file. Empty
# means what it says: the working tree currently matches the frozen baseline in
# every artefact, and nothing is licensed to differ.
LEDGER: tuple[LedgerEntry, ...] = ()


def ledger_for(artefact: str) -> list[LedgerEntry]:
    """Every ledger entry covering *artefact*."""
    return [e for e in LEDGER if e.artefact == artefact]


def licensed_columns(artefact: str) -> set[str]:
    """The union of columns any ledger entry licenses for *artefact*."""
    cols: set[str] = set()
    for e in ledger_for(artefact):
        cols.update(e.columns)
    return cols


# =============================================================
# BASELINE ACCESS
# =============================================================

def read_baseline_manifest() -> dict[str, str]:
    """{project-relative path: sha256} for every frozen artefact."""
    if not os.path.exists(BASELINE_MANIFEST):
        pytest.skip(
            f"No SQ1 baseline at {BASELINE_MANIFEST}; "
            "run `python tests/capture_sq1_baseline.py` after running the chain.")
    out: dict[str, str] = {}
    with open(BASELINE_MANIFEST, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            digest, path = line.split("  ", 1)
            out[path] = digest
    return out


BASELINE = read_baseline_manifest() if os.path.exists(BASELINE_MANIFEST) else {}
ARTEFACTS = sorted(BASELINE)


def _pair(artefact: str) -> tuple[str, str]:
    """(frozen path, current path) for one artefact."""
    return (os.path.join(BASELINE_ARTEFACTS, artefact),
            os.path.join(REPO_ROOT, artefact))


# =============================================================
# COMPARISON PRIMITIVES
# =============================================================


def diff_artefact(artefact: str) -> set[str]:
    """Every changed column (CSV/parquet) or JSON key path, for one artefact."""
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
    """Every frozen artefact still exists. A regression baseline cannot be
    satisfied by deleting the artefact it describes."""
    if any(e.change == "moved" for e in ledger_for(artefact)):
        # Declared path move: the artefact still exists, at its new address,
        # and this baseline still holds the old key until the author
        # re-freezes. Absence HERE is the declared change, not a deletion.
        pytest.skip("declared in the ledger as a path move (D-RULE)")
    _, current = _pair(artefact)
    assert os.path.exists(current), (
        f"{artefact} is in the baseline but absent from the working tree. "
        "Run the SQ1 chain, or declare its removal in the ledger.")


@pytest.mark.parametrize("artefact", ARTEFACTS)
def test_only_declared_changes(artefact: str) -> None:
    """The core assertion: nothing changed that the ledger did not license."""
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
    """Every ledger entry describes a change that actually happened.

    Without this, a stale entry would sit in the ledger licensing a column that
    no longer moves — and would silently excuse a future, unrelated change to
    that same column.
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
        # A declared column is live if it changed, or — for a subtree entry —
        # if anything inside that subtree changed.
        never = [c for c in entry.columns
                 if not any(is_licensed(ch, {c}) for ch in changed)]
        if never:
            dead.append(f"{entry.artefact}: declared column(s) {never} did not change")
    assert not dead, (
        "Stale ledger entries — declared changes that did not happen:\n"
        + "\n".join(f"    {d}" for d in dead))


def test_ledger_is_well_formed() -> None:
    """Every entry names a task and a reason, and a whole-file licence explains
    itself. A ledger without reasons is a list of exemptions."""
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

def _write_json(directory, name: str, obj) -> str:
    path = os.path.join(str(directory), name)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh)
    return path


def _scalar_leaves(obj: object, prefix: str = "") -> dict[str, object]:
    """The scalar leaves only, without the empty-container rule: the reference the
    footprint test measures _flatten against."""
    out: dict[str, object] = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.update(_scalar_leaves(v, f"{prefix}/{k}"))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out.update(_scalar_leaves(v, f"{prefix}[{i}]"))
    else:
        out[prefix] = obj
    return out


def _empty_container_paths(obj: object, prefix: str = "") -> list[str]:
    out: list[str] = []
    if isinstance(obj, dict):
        if not obj:
            out.append(prefix)
        for k, v in obj.items():
            out += _empty_container_paths(v, f"{prefix}/{k}")
    elif isinstance(obj, list):
        if not obj:
            out.append(prefix)
        for i, v in enumerate(obj):
            out += _empty_container_paths(v, f"{prefix}[{i}]")
    return out


class TestEmptyContainersAreLeaves:
    """An empty dict or list is a leaf of its own, so a key that is present and
    empty, absent, filling from empty or emptying is reported under the
    container's own path and can be licensed there. The subtree licence "/k/*"
    covers the container and its elements; a bare "/k" covers the container only."""

    def test_an_empty_container_is_a_leaf_and_a_filled_one_is_not(self):
        flat = _flatten({"a": [], "b": {}, "c": [1], "d": {"x": {}}, "e": 0})
        assert flat == {"/a": [], "/b": {}, "/c[0]": 1, "/d/x": {}, "/e": 0}
        assert _leaves_equal([], []) and _leaves_equal({}, {})
        assert not _leaves_equal([], "<absent>") and not _leaves_equal({}, "<absent>")

    def test_present_and_empty_differs_from_absent(self, tmp_path):
        empty = _write_json(tmp_path, "empty.json", {"k": [], "same": 1})
        absent = _write_json(tmp_path, "absent.json", {"same": 1})
        assert diff_json(empty, absent) == {"/k"}
        assert diff_json(absent, empty) == {"/k"}

    def test_filling_from_empty_reports_the_container_and_its_elements(self, tmp_path):
        old = _write_json(tmp_path, "old.json", {"k": []})
        new = _write_json(tmp_path, "new.json", {"k": [{"x": 1, "y": 2}]})
        changed = diff_json(old, new)
        assert changed == {"/k", "/k[0]/x", "/k[0]/y"}
        assert all(is_licensed(c, {"/k/*"}) for c in changed)
        assert {c for c in changed if not is_licensed(c, {"/k"})} == {"/k[0]/x", "/k[0]/y"}

    def test_emptying_reports_the_container_and_its_former_elements(self, tmp_path):
        old = _write_json(tmp_path, "old.json", {"k": {"a": 1}, "m": [3]})
        new = _write_json(tmp_path, "new.json", {"k": {}, "m": []})
        changed = diff_json(old, new)
        assert changed == {"/k", "/k/a", "/m", "/m[0]"}
        assert all(is_licensed(c, {"/k/*", "/m/*"}) for c in changed)
        assert {c for c in changed if not is_licensed(c, {"/k", "/m"})} == {"/k/a", "/m[0]"}

    def test_equal_empties_are_not_a_change(self, tmp_path):
        a = _write_json(tmp_path, "a.json", {"k": [], "d": {}, "n": {"v": []}})
        b = _write_json(tmp_path, "b.json", {"k": [], "d": {}, "n": {"v": []}})
        assert diff_json(a, b) == set()

    def test_an_empty_container_under_a_volatile_key_stays_excluded(self, tmp_path):
        old = _write_json(tmp_path, "old.json", {"git": {"dirty_entries": []}, "seed": 42})
        new = _write_json(tmp_path, "new.json", {"git": {"dirty_entries": [" M x"]}, "seed": 43})
        assert diff_json(old, new) == {"/seed"}
        gone = _write_json(tmp_path, "gone.json", {"git": {}, "seed": 42})
        assert diff_json(old, gone) == set()

    @pytest.mark.parametrize("artefact", [a for a in ARTEFACTS if a.endswith(".json")])
    def test_a_pinned_manifest_gains_exactly_its_empty_containers(self, artefact):
        """The footprint of the rule on the real manifests: every scalar leaf is
        still there with its value, and the only other leaves are the empty
        containers themselves."""
        path = os.path.join(REPO_ROOT, artefact)
        if not os.path.exists(path):
            pytest.skip("covered by test_artefact_present")
        with open(path, encoding="utf-8") as fh:
            manifest = json.load(fh)
        flat = _flatten(manifest)
        scalars = _scalar_leaves(manifest)
        empties = _empty_container_paths(manifest)
        assert set(flat) == set(scalars) | set(empties)
        assert all(flat[k] is scalars[k] or flat[k] == scalars[k] for k in scalars)
        assert all(flat[p] in ({}, []) for p in empties)
