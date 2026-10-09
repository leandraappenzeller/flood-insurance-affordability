"""test_sq2_trim_diagnostic.py - the trim diagnostic measures the right object

COVERS    core_io.load_sibling; sq2_trim_diagnostic.{_diag_min_regime_frac,
          build_profile, deepest_local_minima, load_panel,
          load_primary_summary, load_threshold_stage} +3 more
PINS      -
FIXTURES  diag, stage, summary
DATA      reads tracked output/ tables
REGISTER  -

PURPOSE
-------
src/sq2_trim_diagnostic.py answers one question: is the primary tau_hat the
argmin of SSE(gamma), or the argmin of SSE(gamma) TRUNCATED by the retired
15 % quantile trim (LEGACY_TRIM)?
An answer of that kind is worthless unless the machinery producing it is known
to reproduce the production estimate exactly, so the tests here are about
fidelity, not about the finding:

  1. at trim 0.15 the diagnostic's tau_hat IS the frozen summary's tau_hat,
     bit for bit — abs diff 0, not "close";
  2. the 1 % grid is a SUPERSET of the 15 % grid, which is what makes it legal
     to read the ladder's SSE off the wide profile instead of recomputing it;
  3. local_minimum_indices() finds the minima it claims to;
  4. nothing is written outside the two diagnostic folders.

WHY (1) IS AN EXACT-EQUALITY TEST
---------------------------------
tau_hat is an argmin over a grid of OBSERVED values, so it is one of finitely
many exactly-representable floats — never an interpolated one. There is no
tolerance to concede: if the diagnostic and the production run disagree by
anything at all, they are minimising different objectives and the whole
comparison is void. That is also the brief's own stop condition.

WHY (2) IS LOAD-BEARING
-----------------------
trim_ladder_row() does not call estimate_threshold(); it restricts the 1 %
profile to the ladder grid and takes the argmin. That is valid ONLY because
SSE(gamma) is a property of the candidate and the data, not of the grid the
candidate was searched in, AND because every ladder grid is contained in the
1 % grid. The second half is what this test pins. (The script asserts it at run
time too; this makes it a standing check rather than a run-time hope.)

RUN
---
  python -m pytest tests/test_sq2_trim_diagnostic.py -v
"""

from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd
import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(REPO_ROOT, "src")

OUTCOMES = ("CER", "CDI", "DII")
ALLOWED_WRITE_PREFIXES = ("output/tables/sq2/diagnostics/trim/", "output/figures/diagnostics/")
GUARDED_TREES = ("output", "data")


def _guarded_tree() -> set[str]:
    """Every file under output/ and data/, repo-relative and slash-joined."""
    files: set[str] = set()
    for tree in GUARDED_TREES:
        for dirpath, _dirnames, filenames in os.walk(os.path.join(REPO_ROOT, tree)):
            for name in filenames:
                path = os.path.join(dirpath, name)
                files.add(os.path.relpath(path, REPO_ROOT).replace(os.sep, "/"))
    return files


@pytest.fixture(scope="module")
def diag():
    """The diagnostic module, imported by path via the project's one loader."""
    if SRC_DIR not in sys.path:
        sys.path.insert(0, SRC_DIR)
    import core_io
    return core_io.load_sibling("sq2_trim_diagnostic.py", "_sq2_trim_diagnostic_under_test")


@pytest.fixture(scope="module")
def stage(diag):
    """10_SQ2_threshold.py as the trim diagnostic loads it."""
    return diag.load_threshold_stage()


@pytest.fixture(scope="module")
def summary(diag) -> pd.DataFrame:
    """The trim diagnostic's primary summary."""
    return diag.load_primary_summary()


# ---------------------------------------------------------------------------
# 1. tau_hat at trim 0.15 reproduces the frozen summary EXACTLY
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("outcome", OUTCOMES)
def test_tau_hat_at_production_trim_reproduces_the_summary(diag, stage, summary, outcome) -> None:
    y, q, X = diag.load_panel(outcome)
    grid = stage.build_threshold_grid_hansen_trim(q, diag.LEGACY_TRIM, stage.GRID_MAX_POINTS,
                                      stage.MIN_REGIME_FRAC)
    tau_hat, _sse, _fit = stage.estimate_threshold(y, q, X, grid)
    reference = float(summary.loc[outcome, "tau_hat"])
    assert abs(tau_hat - reference) == 0.0, (
        f"{outcome}: diagnostic tau_hat {tau_hat!r} != frozen summary {reference!r}; "
        "the diagnostic is not minimising the production objective")


@pytest.mark.parametrize("outcome", OUTCOMES)
def test_ladder_row_at_trim_015_reproduces_the_summary(diag, stage, summary, outcome) -> None:
    """The value the diagnostic actually REPORTS — read off the 1 % profile by
    restriction rather than recomputed — must be the production tau_hat too."""
    _y, q, _X = diag.load_panel(outcome)
    profile = diag.build_profile(stage, outcome)
    eta = float(summary.loc[outcome, "eta_hat_sq"])
    row = diag.trim_ladder_row(stage, outcome, diag.LEGACY_TRIM, profile, q, eta)
    reference = float(summary.loc[outcome, "tau_hat"])
    assert abs(row["tau_hat"] - reference) == 0.0, (
        f"{outcome}: restricted-profile tau_hat {row['tau_hat']!r} != {reference!r}")


# ---------------------------------------------------------------------------
# 2. the 1 % grid contains every ladder grid
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("outcome", OUTCOMES)
def test_wide_grid_is_a_superset_of_the_production_grid(diag, stage, outcome) -> None:
    _y, q, _X = diag.load_panel(outcome)
    wide = stage.build_threshold_grid_hansen_trim(q, diag.DIAG_TRIM, None,
                                                  diag.DIAG_MIN_REGIME_FRAC)
    production = stage.build_threshold_grid_hansen_trim(q, diag.LEGACY_TRIM, stage.GRID_MAX_POINTS,
                                            stage.MIN_REGIME_FRAC)
    missing = np.setdiff1d(production, wide, assume_unique=False)
    assert missing.size == 0, (
        f"{outcome}: {missing.size} production candidates are absent from the 1 % grid")
    assert wide.size >= production.size


@pytest.mark.parametrize("outcome", OUTCOMES)
def test_every_ladder_grid_is_inside_the_wide_grid(diag, stage, outcome) -> None:
    _y, q, _X = diag.load_panel(outcome)
    wide = stage.build_threshold_grid_hansen_trim(q, diag.DIAG_TRIM, None,
                                                  diag.DIAG_MIN_REGIME_FRAC)
    for trim in diag.TRIM_LADDER:
        g = stage.build_threshold_grid_hansen_trim(q, trim, None, diag._diag_min_regime_frac(stage,
                                                                                             trim))
        missing = np.setdiff1d(g, wide, assume_unique=False)
        assert missing.size == 0, (f"{outcome} trim={trim}: {missing.size} candidates outside the "
                                   f"1 % grid")


# ---------------------------------------------------------------------------
# 3. the local-minimum finder
# ---------------------------------------------------------------------------
def test_local_minimum_indices_on_the_hand_made_sequence(diag) -> None:
    """[5, 3, 4, 2, 6, 1, 7] has interior minima at positions 1, 3 and 5.

    Neither endpoint qualifies: 5 > 3 on the left, 7 > 1 on the right.
    """
    got = diag.local_minimum_indices([5, 3, 4, 2, 6, 1, 7])
    assert list(got) == [1, 3, 5]


@pytest.mark.parametrize("seq, expected", [
    ([], []),                               # nothing to find
    ([4], [0]),                             # a single point is its own minimum
    ([2, 2, 2], [0]),                       # one flat run -> ONE minimum, first index
    ([3, 1, 1, 3], [1]),                    # tied trough -> one minimum, first index
    ([1, 2, 3], [0]),                       # falling off the left edge: edge counts
    ([3, 2, 1], [2]),                       # and off the right edge
])
def test_local_minimum_indices_edge_cases(diag, seq, expected) -> None:
    assert list(diag.local_minimum_indices(seq)) == expected


def test_local_minima_are_a_subset_of_the_profile_and_rank_1_is_the_argmin(diag, stage,
                                                                           summary) -> None:
    """On the real CDI profile: rank 1 must be the global argmin of SSE."""
    profile = diag.build_profile(stage, "CDI")
    tau_primary = float(summary.loc["CDI", "tau_hat"])
    top = diag.deepest_local_minima(profile, "CDI", tau_primary)
    assert list(top["rank"]) == list(range(1, len(top) + 1))
    argmin_gamma = float(profile["gamma"].to_numpy()[int(np.argmin(profile["sse"].to_numpy()))])
    assert float(top.iloc[0]["gamma"]) == argmin_gamma
    assert float(top.iloc[0]["lr_homosk"]) == 0.0     # depth is measured from it
    assert top["lr_homosk"].is_monotonic_increasing   # deepest first


# ---------------------------------------------------------------------------
# 4. writes are confined to the two diagnostic folders
# ---------------------------------------------------------------------------
def test_no_write_mode_writes_nothing(diag) -> None:
    before = _guarded_tree()
    assert diag.main(write=False) == 0
    created = sorted(_guarded_tree() - before)
    assert not created, ("--no-write must produce no file, but created:\n"
                         + "\n".join(f"    {p}" for p in created))


def test_declared_outputs_are_all_inside_the_diagnostic_folders(diag) -> None:
    """Every path the module can write is under one of the two allowed roots.

    This is a static check on the module's own destinations rather than a
    second full run: main(write=True) would create files during a pytest
    session, which tests/test_no_writes_to_data_or_output.py forbids outright —
    it fingerprints all of output/ and data/ with no allow-list.
    """
    roots = [os.path.relpath(diag.TABLES_DIR, REPO_ROOT).replace(os.sep, "/") + "/",
             os.path.relpath(diag.FIGURES_DIR, REPO_ROOT).replace(os.sep, "/") + "/"]
    assert sorted(roots) == sorted(ALLOWED_WRITE_PREFIXES)
