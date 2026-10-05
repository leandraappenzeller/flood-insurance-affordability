"""test_figures_import_is_side_effect_free.py - importing a stage draws nothing

COVERS    13_figures
PINS      -
FIXTURES  -
DATA      reads tracked output/ tables
REGISTER  -

PURPOSE
-------
`core_io.load_sibling` executes the module it loads, top to bottom. Its contract
therefore places a REQUIREMENT on every stage: guard the pipeline behind
`if __name__ == "__main__":`, so that a load reads no data, runs no analysis,
prints nothing and writes nothing.

13_figures.py did not meet it. Until 2026-08-03 its ~5,700 lines of plotting ran
at module level, so importing it read the NFIP parquet, downloaded Census
cartographic-boundary shapefiles over the network and wrote ~80 PNGs into
output/figures/. The docstring in core_io asserted the guard as a property of
"every stage in this repo" while this one stage falsified it, and nothing
noticed — because nothing in the suite imported 13_figures.

Now something does. This file is the check that keeps the assertion true.

WHY 13_figures SPECIFICALLY
---------------------------
Every other stage is already guarded, and their guards are load-bearing in
ordinary use: 09c, 10_SQ2_indicators, 12, 12b and the 11ers all load siblings
through core_io.load_sibling, so an unguarded callee would break a real run
immediately and loudly. 13_figures is loaded by nothing, which is exactly why
its missing guard survived — and why the check has to be explicit rather than
implied by the rest of the suite passing.

RUN
---
  python -m pytest tests/test_figures_import_is_side_effect_free.py -v
"""

from __future__ import annotations

import importlib.util
import io
import os
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(REPO_ROOT, "src")
FIG_DIR = os.path.join(REPO_ROOT, "output", "figures")

FIGURES_MODULE = "13_figures.py"


def _tree(root: str) -> set[str]:
    """Every FILE under *root*, relative and slash-joined. Missing root -> empty."""
    out: set[str] = set()
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            out.add(os.path.relpath(os.path.join(dirpath, name), root).replace(os.sep, "/"))
    return out


def _import_figures() -> tuple[object, str, set[str], set[str]]:
    """Import 13_figures by path, capturing stdout and the figure tree either side."""
    before = _tree(FIG_DIR)
    if SRC_DIR not in sys.path:
        sys.path.insert(0, SRC_DIR)
    if REPO_ROOT not in sys.path:
        sys.path.insert(0, REPO_ROOT)

    spec = importlib.util.spec_from_file_location(
        "figures_import_probe", os.path.join(SRC_DIR, FIGURES_MODULE))
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)

    buf = io.StringIO()
    real_stdout, sys.stdout = sys.stdout, buf
    try:
        spec.loader.exec_module(module)
    finally:
        sys.stdout = real_stdout
    return module, buf.getvalue(), before, _tree(FIG_DIR)


def test_importing_the_figure_stage_writes_no_figure() -> None:
    """The property the guard exists for: no file appears under output/figures/.

    Checked as a whole-tree diff rather than a count, so a run that both created
    and deleted a file cannot pass, and so the message names what appeared.
    """
    _module, _out, before, after = _import_figures()
    created = sorted(after - before)
    assert not created, (
        f"Importing src/{FIGURES_MODULE} created {len(created)} file(s) under "
        f"output/figures/:\n"
        + "\n".join(f"    {c}" for c in created[:20])
        + ("\n    ..." if len(created) > 20 else "")
        + "\n\n  A stage loaded by core_io.load_sibling must guard its pipeline "
          "behind `if __name__ == \"__main__\":`. Move the drawing code into "
          "main().")
    assert not (before - after), (
        f"Importing src/{FIGURES_MODULE} DELETED files under output/figures/: "
        f"{sorted(before - after)[:20]}")


def test_importing_the_figure_stage_prints_nothing() -> None:
    """Silence is part of the same contract.

    A stage that prints on import corrupts the console log of whatever loaded
    it, and "Script started." arriving in the middle of another stage's run is
    how an unguarded module announces itself.
    """
    _module, captured, _before, _after = _import_figures()
    assert captured == "", (
        f"Importing src/{FIGURES_MODULE} printed {len(captured)} character(s):\n"
        + "\n".join(f"    {ln}" for ln in captured.splitlines()[:10])
        + "\n\n  Move the printing into main().")


def test_the_module_exposes_a_main_and_guards_it() -> None:
    """main() exists, and the guard that calls it is present in the source.

    Both halves matter: a main() nobody calls makes the script a no-op, and a
    guard with no main() is a NameError at the one moment it runs.
    """
    module, _out, _before, _after = _import_figures()
    assert callable(getattr(module, "main", None)), (
        f"src/{FIGURES_MODULE} defines no callable main().")
    with open(os.path.join(SRC_DIR, FIGURES_MODULE), encoding="utf-8") as fh:
        text = fh.read()
    assert 'if __name__ == "__main__":' in text, (
        f"src/{FIGURES_MODULE} has no __main__ guard, so running it as a script "
        f"would draw nothing.")
    assert "main()" in text.split('if __name__ == "__main__":', 1)[1], (
        f"src/{FIGURES_MODULE}'s __main__ guard does not call main().")
