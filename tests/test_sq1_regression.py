"""test_sq1_regression.py - the SQ1 change ledger

COVERS    capture_sq1_baseline, regression_compare
PINS      frozen baseline tests/baseline/sq1_current; frozen baseline
          tests/baseline/tables
FIXTURES  -
DATA      needs the SQ1 artefacts on disk (duplicates skip); 12 of 159 ids skip
          without it
REGISTER  CL-2; D-RULE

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
from dataclasses import dataclass

import pytest

import helpers

# The comparison primitives are shared with the SQ2 ledger (tests/regression_compare.py).
# VOLATILE_MANIFEST_KEYS is bound here as well: tests/test_environment_agreement.py reads it
# under this module's name.
from regression_compare import (
    VOLATILE_MANIFEST_KEYS,  # noqa: F401 - re-exported; tests/test_environment_agreement.py imports it from here
    _flatten,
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
# THE LIVE LEDGER
# ---------------------------------------------------------------
# Each commit appends its own entries. An entry is a licence to change the named
# columns of the named artefact — never a blanket exemption for the file. Empty
# means what it says: the working tree currently matches the frozen baseline in
# every artefact, and nothing is licensed to differ.
LEDGER: tuple[LedgerEntry, ...] = ()

# ===============================================================
# D4.2 (2026-10-06) - STAGED, SWITCHED OFF: the content digests realised
# ===============================================================
# D4.1 (f537a7b, F-134/F-135) records a content digest beside the byte digest
# of every untracked intermediate a stage reads (core_io.content_digest_eligible:
# data/processed/*.parquet|csv). No stage has run since, so the frozen manifests
# below carry no content_sha256 yet; the author's next chain run adds the key to
# each eligible input record, in both input lists, and that is the ONLY change
# these entries license. Every manifest named here holds at least one eligible
# record in /inputs and in /provenance/inputs (counted on the frozen copies).
#
# The switch, not a PENDING tuple: an entry in LEDGER that did not happen fails
# test_ledger_entries_are_live, so the entries wait until the run has made them
# true. The author's procedure (CH-1):
#   1. run the chain;
#   2. set D42_CONTENT_DIGEST_LIVE = True and run this module: it proves the run
#      added the key and changed nothing else (cannot be done after step 3);
#   3. re-capture the baseline;
#   4. retire: move the tuple into RETIRED with _retire(), dated, naming the
#      capture, and set the switch back to False.
D42_CONTENT_DIGEST_LIVE: bool = False
_D42_CONTENT_DIGEST: tuple[LedgerEntry, ...] = tuple(
    LedgerEntry(
        artefact=path,
        columns=("/inputs[*]/content_sha256", "/provenance/inputs[*]/content_sha256"),
        change="added",
        task="D4.2, content digests of D4.1 (F-134/F-135) realised by a chain run",
        reason=("D4.1 records the content-v1 digest of every untracked intermediate "
                "a stage reads beside its byte digest; the first run after it adds "
                "the key to each eligible input record. Nothing else in the "
                "manifest is licensed."),
    )
    for path in (
        "output/tables/sq1/appendix/sq1_choi_appendix_manifest.json",
        "output/tables/sq1/diagnostics/sq1_income_basis_manifest.json",
        "output/tables/sq1/owner_income_B25119/primary/sq1_primary_manifest.json",
        "output/tables/sq1/owner_income_B25119/robustness/sq1_robustness_manifest.json",
        "output/tables/sq1/primary/response/sq1_response_link_manifest.json",
        "output/tables/sq1/primary/sq1_primary_manifest.json",
        "output/tables/sq1/robustness/sq1_robustness_manifest.json",
    )
)
LEDGER = LEDGER + (_D42_CONTENT_DIGEST if D42_CONTENT_DIGEST_LIVE else ())


def ledger_for(artefact: str) -> list[LedgerEntry]:
    """Every ledger entry covering *artefact*."""
    return helpers.ledger_for(LEDGER, artefact)


def licensed_columns(artefact: str) -> set[str]:
    """The union of columns any ledger entry licenses for *artefact*."""
    return helpers.licensed_columns(LEDGER, artefact)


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

def _scalar_leaves(obj: object, prefix: str = "") -> dict[str, object]:
    """The scalar leaves only, without the empty-container rule: the reference the
    footprint test measures _flatten against."""
    return helpers.scalar_leaves(obj, prefix)


def _empty_container_paths(obj: object, prefix: str = "") -> list[str]:
    return helpers.empty_container_paths(obj, prefix)


class TestEmptyContainersAreLeaves:
    """The footprint of the empty-container rule on this module's pinned
    manifests: every scalar leaf of a pinned manifest is still there with its
    value, and the only other leaves are the empty containers themselves. The
    rule's behaviour on synthetic manifests is held in
    tests/test_regression_compare.py."""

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
