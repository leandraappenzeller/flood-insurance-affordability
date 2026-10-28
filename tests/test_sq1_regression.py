"""test_sq1_regression.py - the SQ1 change ledger

COVERS    capture_sq1_baseline, regression_compare
PINS      frozen baseline tests/baseline/sq1_current; frozen baseline
          tests/baseline/tables
FIXTURES  -
DATA      needs the SQ1 artefacts on disk (duplicates skip); 12 of 138 ids skip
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
`_retire` and moved out of `LEDGER`. Until CL-5.7 (2026-10-28) the retired
entries were kept verbatim in an archive file under docs/; it was deleted with
the analysis final and survives in the history; the author decision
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
stale artefacts. Run the chain first: 07, then 09 and 09b for each basis, then 09d
(B19013 only) and 09e. The command list is in README.md.
"""

from __future__ import annotations

import os
from dataclasses import dataclass

import pytest

import helpers

# The comparison primitives are shared with the SQ2 ledger (tests/regression_compare.py).
# VOLATILE_MANIFEST_KEYS is bound here as well: tests/test_environment_agreement.py reads it
# under this module's name.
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
# every artefact, and nothing is licensed to differ. LEDGER is bound below the
# entries it holds (today: _F137_2026_10, _CL59_2026_10 and _CL513_2026_10).

# ---------------------------------------------------------------
# LIVE: F-137 (run_f137, 809179b..025e891)
# ---------------------------------------------------------------
# The entries of the F-137 run, measured on the worktree dry run of 2026-10-15
# (09 both bases -> 09b both bases -> 09d -> 13) against this baseline, staged
# at 8bd15eb and made live after run_f137 (the run's artefacts differ from the
# baseline in exactly these columns/keys). A re-freeze of the baseline from
# that run spends them. The four CL-4.11 entries (CPI digest) staged with them
# were dropped when the ledger went live: the CPI digest the dry run saw was
# the worktree's CRLF checkout of the file, not a change, and the author's run
# recorded the baseline's digest (test_ledger_entries_are_live would have
# failed on all four).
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
# LIVE: CL-5.9 (2026-10-28)
# ---------------------------------------------------------------
# 09 no longer writes the illustrative top-10 tract rankings and the no-floor
# UNSTABLE ranking (the thesis cites none of the three); their frozen copies left
# MANIFEST.sha256 with them. What remains to license is the primary manifest's
# list of written files, which is three entries shorter.
_CL59_2026_10: tuple[LedgerEntry, ...] = tuple(
    LedgerEntry(f"{tree}/primary/sq1_primary_manifest.json", ("/outputs/*",),
                "modified", "CL-5.9",
                "CL-5.9: 09 stops writing top_fiar_tracts, top_premium_tracts and the "
                "no-policy-floor UNSTABLE ranking, so /outputs lists three files fewer")
    for tree in ("output/tables/sq1", "output/tables/sq1/owner_income_B25119"))

# ---------------------------------------------------------------
# LIVE: CL-5.13 (2026-10-28), source check
# ---------------------------------------------------------------
# Text only: table 03 now says that CBO counts the policy fee, the reserve fund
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

# One class for both regression modules (D4.4); this module's pinned manifests.
TestEmptyContainersAreLeaves = helpers.empty_container_footprint_class(
    [a for a in ARTEFACTS if a.endswith(".json")])
