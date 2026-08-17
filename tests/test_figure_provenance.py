"""
tests/test_figure_provenance.py
===============================
The figure stage's execution and provenance safeguards, added 2026-08-17.

WHAT THIS PROTECTS
------------------
`13_figures.py` draws ~92 canonical artefacts and was, until this change, the
only analysis stage in `src/` with no CLI, no clean-working-tree guard and no
manifest. A PNG on a slide carries no provenance of its own: the number a reader
quotes off it is quoted for good, and nothing in the file says which commit,
which interpreter or which input digests produced it.

The safeguards are only worth having if they cannot quietly come apart, so the
properties pinned here are the ones whose failure would be silent:

* **two inventories, one source each.** The expected OUTPUT set is derived from
  `FIGURE_GROUPS` and the expected INPUT set from `FIGURE_SOURCES` — the same
  registries the drawing code uses. A hand-maintained second list of 92 figures
  would fall behind the first time one is added, and the manifest would then
  describe a figure set that no longer exists;
* **the manifest is written LAST.** A record produced before the figures asserts
  the production of artefacts a half-finished run never made;
* **the manifest is version-controllable.** `output/figures/` is gitignored, so
  a manifest written beside the PNGs would leave the provenance chain on one
  machine — which `.gitignore` itself argues against;
* **import stays inert.** Covered by test_figures_import_is_side_effect_free.py;
  re-checked here only where the new module-level constants could break it.

Deliberately NOT tested here: `core_io`'s own guard semantics, which have their
own tests. These check the figure stage's WIRING to them.

RUN
---
  python -m pytest tests/test_figure_provenance.py -v
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys

import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
FIGURES_MODULE = "13_figures.py"


@pytest.fixture(scope="module")
def fig():
    """The figure stage, imported by path (its name is not an identifier)."""
    if _SRC not in sys.path:
        sys.path.insert(0, _SRC)
    spec = importlib.util.spec_from_file_location(
        "figures_for_provenance_tests", os.path.join(_SRC, FIGURES_MODULE))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# =============================================================
# 1  The output inventory is derived, not copied
# =============================================================

def test_registered_outputs_match_fig_path_for_every_figure(fig):
    """The --force guard and the manifest must enumerate exactly what the
    drawing code writes.

    `registered_figure_outputs` deliberately reimplements fig_path()'s routing
    WITHOUT its makedirs, so the guard can look before anything is created.
    That is the one place the two could drift, so it is pinned here for every
    registered stem rather than sampled.
    """
    derived = fig.registered_figure_outputs(_ROOT)
    assert len(derived) == len(fig.FIGURE_GROUPS)
    for rel, stem in zip(derived, sorted(fig.FIGURE_GROUPS)):
        expected = fig.fig_path(stem + ".png")          # creates the group dir
        assert os.path.abspath(os.path.join(_ROOT, *rel.split("/"))) == \
            os.path.abspath(expected), stem


def test_no_duplicate_output_paths(fig):
    """Two figures resolving to one path means the second silently overwrites
    the first, and the manifest would claim both were produced."""
    derived = fig.registered_figure_outputs(_ROOT)
    assert len(derived) == len(set(derived))


def test_every_output_is_a_png_under_the_figures_tree(fig):
    for rel in fig.registered_figure_outputs(_ROOT):
        assert rel.startswith("output/figures/"), rel
        assert rel.endswith(".png"), rel


# =============================================================
# 2  The input inventory is derived from FIGURE_SOURCES
# =============================================================

def test_stage_inputs_come_from_the_figure_source_registry(fig):
    """Every declared input is a path some figure declares it reads.

    Anything else would mean a second, hand-kept list of upstream tables.
    """
    declared = {os.path.relpath(i.path, _ROOT).replace(os.sep, "/")
                for i in fig.stage_inputs(_ROOT)}
    from_registry = set()
    for stem in fig.FIGURE_GROUPS:
        from_registry.update(p for p in fig.figure_source_paths(stem)
                             if not p.endswith(".py"))
    assert declared == from_registry


def test_no_python_module_is_declared_as_a_data_input(fig):
    """A figure may reach a definition in an analysis module; git records the
    code, and hashing it would put the repository inside its own manifest."""
    assert not [i for i in fig.stage_inputs(_ROOT) if i.path.endswith(".py")]


def test_every_required_input_exists_and_names_a_producer(fig):
    """A missing required input must be actionable: the error has to say which
    script to run, not just which path is absent."""
    for i in fig.stage_inputs(_ROOT):
        if not i.optional:
            assert os.path.exists(i.path), i.path
        assert i.produced_by and "unknown" not in i.produced_by, i.path


def test_only_the_fetched_cartographic_resources_are_optional(fig):
    """Optional status is what lets an offline run skip a map cleanly. It must
    not spread to an analytical table, which would turn a missing result into a
    silently thinner figure set."""
    optional = {os.path.relpath(i.path, _ROOT).replace(os.sep, "/")
                for i in fig.stage_inputs(_ROOT) if i.optional}
    for rel in optional:
        assert rel.startswith(fig._EXTERNAL_SOURCE_PREFIXES), rel
    assert not [r for r in optional if r.startswith("output/tables/")]


# =============================================================
# 3  The manifest is trackable, attributable and written last
# =============================================================

def test_the_manifest_is_not_written_into_the_gitignored_figure_tree(fig):
    """output/figures/ is excluded from version control, and .gitignore argues
    that a manifest kept out of it leaves the provenance chain on one machine."""
    assert not fig.FIGURE_MANIFEST_PATH.replace(os.sep, "/").startswith(
        "output/figures/")
    assert fig.FIGURE_MANIFEST_PATH.replace(os.sep, "/").startswith(
        "output/tables/")
    check = subprocess.run(["git", "check-ignore", "-q",
                            fig.FIGURE_MANIFEST_PATH.replace(os.sep, "/")],
                           cwd=_ROOT, capture_output=True)
    assert check.returncode != 0, "the figure manifest path is gitignored"


def test_the_manifest_is_not_attributed_to_a_single_subquestion(fig):
    """This stage draws for every chapter; labelling it SQ3 would file the whole
    figure inventory under one analysis."""
    name = fig.FIGURE_STAGE_ANALYSIS
    assert "figure" in name.lower()
    for label in ("SQ1", "SQ2", "SQ3", "SQ4"):
        assert not name.startswith(label), name


def test_the_manifest_write_is_refused_when_a_figure_is_missing(fig, tmp_path):
    """Written LAST and only on success: a record claiming ~92 artefacts that a
    half-finished run never made is worse than no record at all.

    Since 2026-08-17 the empty set here is the SAVE LEDGER, not an empty
    directory — the refusal is about what this run wrote, not about what happens
    to be on disk.
    """
    with pytest.raises(SystemExit) as exc:
        fig._write_figure_manifest(str(tmp_path), [], [], [], {}, 0.0, set())
    assert "not written by this run" in str(exc.value)
    assert not list(tmp_path.rglob("*manifest*.json"))


# =============================================================
# 4  The overwrite guard
# =============================================================

def test_overwrite_guard_passes_on_an_empty_tree(fig, tmp_path):
    fig._assert_outputs_absent_or_forced(str(tmp_path), force=False)


def test_overwrite_guard_refuses_an_existing_figure_without_force(fig, tmp_path):
    """It must trip on the REGISTERED set, not on the existence of
    output/figures/, which also holds diagnostics and historical evidence this
    stage does not own."""
    rel = fig.registered_figure_outputs(str(tmp_path))[0]
    target = tmp_path.joinpath(*rel.split("/"))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"not really a png")
    with pytest.raises(SystemExit) as exc:
        fig._assert_outputs_absent_or_forced(str(tmp_path), force=False)
    assert "--force" in str(exc.value)
    fig._assert_outputs_absent_or_forced(str(tmp_path), force=True)


def test_an_unrelated_file_under_the_figure_tree_does_not_trip_the_guard(fig, tmp_path):
    """diagnostics/ and the preserved sq4 evidence live under output/figures/
    too; a naive "directory exists" rule would refuse to run over them."""
    stray = tmp_path / "output" / "figures" / "diagnostics" / "sq4_something"
    stray.mkdir(parents=True)
    (stray / "kept.png").write_bytes(b"historical")
    fig._assert_outputs_absent_or_forced(str(tmp_path), force=False)


# =============================================================
# 5  The CLI
# =============================================================

def test_help_exits_zero_and_documents_both_flags():
    r = subprocess.run([sys.executable, os.path.join("src", FIGURES_MODULE), "--help"],
                       cwd=_ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-400:]
    assert "--allow-dirty" in r.stdout
    assert "--force" in r.stdout


def test_main_accepts_explicit_flags_so_tests_need_no_global_state(fig):
    import inspect
    params = inspect.signature(fig.main).parameters
    assert {"allow_dirty", "force"} <= set(params)
    assert all(params[p].default is None for p in ("allow_dirty", "force"))
