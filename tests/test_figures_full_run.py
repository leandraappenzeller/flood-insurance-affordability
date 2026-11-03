"""Tests for a full 13_figures run with every draw stubbed.

The tests run src/figures/13_figures.py end to end with each registered draw
replaced by a stub and check what the run writes, what the manifest
records and the exit code.

Notes
-----
Synthetic data only; the `fig` fixture monkeypatches FIGURES.
"""

import dataclasses
import hashlib
import importlib.util
import json
import os
import sys

import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
sys.path[:0] = [SRC, ROOT]


@pytest.fixture()
def fig(monkeypatch):
    """Load 13_figures.py with every registered draw stubbed.

    Parameters
    ----------
    monkeypatch : pytest.MonkeyPatch
        Clears FIA_PAIR and FIA_UNIVERSE and replaces FIGURES.

    Returns
    -------
    module
        The loaded module; each stub draw writes its output file name.
    """
    # Cleared before the import, because 13_figures resolves RUN_ROOT and
    # YEARS from the run context at import time.
    monkeypatch.delenv("FIA_PAIR", raising=False)
    monkeypatch.delenv("FIA_UNIVERSE", raising=False)
    spec = importlib.util.spec_from_file_location(
        "figures_full_run_probe", os.path.join(SRC, "figures", "13_figures.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    def stub(inputs, out_path):
        with open(out_path, "wb") as fh:
            fh.write(os.path.basename(out_path).encode())

    monkeypatch.setattr(module, "FIGURES", tuple(
        dataclasses.replace(f, draw=stub) for f in module.FIGURES))
    return module


def _materialise_inputs(fig, base):
    """Write every declared input under a base directory.

    Each file holds only its declared columns as a header, with no rows.
    """
    columns: dict[str, set] = {}
    for f in fig.FIGURES:
        for inp in f.inputs.values():
            columns.setdefault(inp.path, set()).update(inp.columns)
    for rel, cols in columns.items():
        path = os.path.join(base, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        frame = pd.DataFrame({c: [] for c in sorted(cols)})
        if rel.endswith(".parquet"):
            frame.to_parquet(path)
        elif rel.endswith(".csv"):
            frame.to_csv(path, index=False)
        else:
            open(path, "wb").close()


def _manifest(fig, base):
    """Read the run manifest that 13_figures wrote."""
    with open(os.path.join(base, *fig.MANIFEST_PATH.split("/")), encoding="utf-8") as fh:
        return json.load(fh)


def test_every_registered_figure_is_written(fig, tmp_path):
    _materialise_inputs(fig, str(tmp_path))
    assert fig.run(str(tmp_path), allow_dirty=True) == 0
    drawn = _manifest(fig, str(tmp_path))["figures_drawn"]
    assert set(drawn) == {f.output for f in fig.FIGURES}
    for rel, sha in drawn.items():
        with open(os.path.join(tmp_path, *rel.split("/")), "rb") as fh:
            assert hashlib.sha256(fh.read()).hexdigest() == sha


def test_existing_png_without_force_is_left_and_exits_0(fig, tmp_path):
    base = str(tmp_path)
    _materialise_inputs(fig, base)
    assert fig.run(base, allow_dirty=True) == 0
    paths = {f.stem: os.path.join(base, *f.output.split("/")) for f in fig.FIGURES}
    # Back-date every PNG, so that a redraw would move its mtime.
    old_ns = 1_000_000_000
    for path in paths.values():
        os.utime(path, ns=(old_ns, old_ns))
    # One PNG is removed, so the second run draws it and writes a manifest.
    redrawn, kept = fig.FIGURES[0], fig.FIGURES[1:]
    os.remove(paths[redrawn.stem])

    assert fig.run(base, allow_dirty=True) == 0
    manifest = _manifest(fig, base)
    assert list(manifest["figures_drawn"]) == [redrawn.output]
    for f in kept:
        assert manifest["figures_not_drawn"][f.stem] == fig.EXISTS_NO_FORCE
        assert os.stat(paths[f.stem]).st_mtime_ns == old_ns, f.stem

    assert fig.run(base, allow_dirty=True, force=True) == 0
    for f in kept:
        assert os.stat(paths[f.stem]).st_mtime_ns != old_ns, f.stem


def test_missing_input_and_failed_draw_are_recorded_and_exit_1(fig, tmp_path, monkeypatch):
    _materialise_inputs(fig, str(tmp_path))
    first, second = fig.FIGURES[0], fig.FIGURES[-1]
    missing = next(iter(first.inputs.values())).path
    os.remove(os.path.join(tmp_path, *missing.split("/")))

    def boom(inputs, out_path):
        raise ValueError("stub failure")

    monkeypatch.setattr(fig, "FIGURES", fig.FIGURES[:-1] + (
        dataclasses.replace(second, draw=boom),))
    assert fig.run(str(tmp_path), allow_dirty=True) == 1
    not_drawn = _manifest(fig, str(tmp_path))["figures_not_drawn"]
    assert not_drawn[first.stem].startswith("input absent: " + missing)
    assert not_drawn[second.stem] == "draw failed: ValueError: stub failure"
