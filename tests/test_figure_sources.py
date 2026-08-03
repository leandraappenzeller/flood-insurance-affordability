"""
TEST_FIGURE_SOURCES.PY — every figure says where its numbers come from
============================================================================
PURPOSE
-------
`13_figures.FIGURE_GROUPS` decides which chapter folder a figure lands in;
`13_figures.FIGURE_SOURCES` records which artefact(s) its numbers were read out
of. The second table is the one the 2026-08-03 legitimacy audit added, and it is
only worth having if it cannot quietly fall behind the first.

Two ways it could, and one test each:

  1. a figure registered in FIGURE_GROUPS with no FIGURE_SOURCES entry — a
     figure nobody has said where its numbers come from — or the reverse, a
     sources entry for a figure that is no longer drawn;
  2. a declared artefact that is not there. A path that names a file the
     repository does not hold is provenance that reads correct and is not.

WHY THIS IS NOT A CHECK ON THE COLUMNS
--------------------------------------
FIGURE_SOURCES also records the COLUMNS each figure reads. Those are deliberately
not asserted. Whether the listed columns are the ones the block actually uses is
a statement about what the code means, not about what it says, and a test that
opened each artefact and confirmed the columns exist would pass just as happily
for a figure that read entirely different ones. It would be a test of two lists
having been edited together, dressed up as a test of provenance. The columns are
documentation for a reader; the paths are the part a machine can hold to account.

SANDBOX ABSENCE
---------------
An artefact can be legitimately absent: a fresh clone has no output/tables, the
Census cartographic-boundary shapefiles are fetched on first run, and a
contributor may not have run every stage. Those cases SKIP, naming the file and
which figure declared it. A skip says "not checked here"; it must never be
written as a pass.

RUN
---
  python -m pytest tests/test_figure_sources.py -v
"""

from __future__ import annotations

import importlib.util
import os
import sys

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(REPO_ROOT, "src")
FIGURES_PATH = os.path.join(SRC_DIR, "13_figures.py")


def _figures_module():
    if SRC_DIR not in sys.path:
        sys.path.insert(0, SRC_DIR)
    if REPO_ROOT not in sys.path:
        sys.path.insert(0, REPO_ROOT)
    spec = importlib.util.spec_from_file_location("figures_sources_probe", FIGURES_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)          # side-effect-free; see the sibling test
    return module


FIG = _figures_module()
FIGURE_GROUPS: dict[str, str] = FIG.FIGURE_GROUPS
FIGURE_SOURCES: dict = FIG.FIGURE_SOURCES


def test_every_registered_figure_declares_its_sources() -> None:
    """No figure is drawn without a recorded provenance, and none is recorded
    without being drawn.

    The two registries are keyed identically on purpose: one line per figure in
    each, added in the same edit. A stem present in only one of them is the drift
    this test exists to stop.
    """
    undeclared = sorted(set(FIGURE_GROUPS) - set(FIGURE_SOURCES))
    orphaned = sorted(set(FIGURE_SOURCES) - set(FIGURE_GROUPS))
    problems = []
    if undeclared:
        problems.append(
            "Registered figures with NO FIGURE_SOURCES entry (nothing records "
            "where their numbers come from):\n"
            + "\n".join(f"    {s}" for s in undeclared))
    if orphaned:
        problems.append(
            "FIGURE_SOURCES entries for figures that are not in FIGURE_GROUPS "
            "(stale provenance for a figure nothing draws):\n"
            + "\n".join(f"    {s}" for s in orphaned))
    assert not problems, "\n\n".join(problems)


def test_every_declared_source_is_a_non_empty_path_and_column_list() -> None:
    """An entry has to actually say something.

    `(path, ())` or `("", cols)` would satisfy the key check above while
    recording no provenance at all.
    """
    problems: list[str] = []
    for stem, entries in sorted(FIGURE_SOURCES.items()):
        if not entries:
            problems.append(f"{stem}: no sources listed")
            continue
        for path, cols in entries:
            if not isinstance(path, str) or not path.strip():
                problems.append(f"{stem}: empty artefact path")
            if os.path.isabs(path) or path.startswith(("\\", "/")):
                problems.append(f"{stem}: {path!r} is not repo-relative")
            if not cols:
                problems.append(f"{stem}: {path} lists no columns")
    assert not problems, (
        "FIGURE_SOURCES entries that record nothing usable:\n"
        + "\n".join(f"    {p}" for p in problems))


def _declared_artefacts() -> list[tuple[str, str]]:
    """(figure stem, repo-relative artefact path), templates expanded."""
    out: list[tuple[str, str]] = []
    for stem in sorted(FIGURE_SOURCES):
        for path in FIG.figure_source_paths(stem):
            out.append((stem, path))
    return out


@pytest.mark.parametrize(
    ("stem", "rel_path"), _declared_artefacts(),
    ids=[f"{s}::{p}" for s, p in _declared_artefacts()],
)
def test_declared_artefact_exists(stem: str, rel_path: str) -> None:
    """The file a figure says it reads is where the entry says it is.

    Absent is a SKIP, not a failure: a clone that has not run the pipeline, or
    has not yet fetched the Census boundary files, is a legitimate state. What is
    not legitimate is a path that is wrong everywhere — and that shows up as this
    case skipping on a machine where the artefact plainly exists under a
    different name.
    """
    abs_path = os.path.join(REPO_ROOT, *rel_path.split("/"))
    if not os.path.exists(abs_path):
        pytest.skip(
            f"{rel_path} is absent in this checkout, so the source {stem} "
            f"declares cannot be verified here. Run the stage that writes it "
            f"(or, for Census geometry, run src/13_figures.py once online).")
    assert os.path.getsize(abs_path) > 0, (
        f"{rel_path} exists but is empty; {stem} declares it as a source.")


def test_figure_source_paths_rejects_an_unregistered_stem() -> None:
    """The resolver raises rather than returning nothing.

    Silently returning [] for an unknown figure would make the existence test
    above vacuously pass for any figure whose name was mistyped.
    """
    with pytest.raises(KeyError):
        FIG.figure_source_paths("a_figure_that_was_never_registered")
