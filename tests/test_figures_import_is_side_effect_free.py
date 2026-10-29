"""Tests that importing 13_figures.py draws, prints and writes nothing.

`core_io.load_sibling` executes the module it loads, so every stage must
guard its pipeline behind `if __name__ == "__main__":`. Other stages are
loaded by siblings in ordinary runs, where a missing guard fails at once;
13_figures is loaded by nothing, so this explicit check keeps its guard.

Notes
-----
Imports 13_figures and compares the file tree under output/figures/ before
and after; reads tracked output/ tables only.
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
    """Return every file under a directory, relative and slash-joined.

    Parameters
    ----------
    root : str
        The directory.

    Returns
    -------
    set of str
        The relative paths; empty when `root` does not exist.
    """
    out: set[str] = set()
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            out.add(os.path.relpath(os.path.join(dirpath, name), root).replace(os.sep, "/"))
    return out


def _import_figures() -> tuple[object, str, set[str], set[str]]:
    """Import 13_figures by path and capture stdout and the figure tree.

    Returns
    -------
    module : object
        The imported module.
    output : str
        Everything printed during the import.
    before : set of str
        Files under output/figures/ before the import.
    after : set of str
        Files under output/figures/ after the import.
    """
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
    """No file appears under or disappears from output/figures/.

    A whole-tree diff rather than a count, so a run that both created and
    deleted a file cannot pass, and the message names what appeared.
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
    """The import prints nothing.

    A stage that prints on import corrupts the console log of whatever
    loaded it.
    """
    _module, captured, _before, _after = _import_figures()
    assert captured == "", (
        f"Importing src/{FIGURES_MODULE} printed {len(captured)} character(s):\n"
        + "\n".join(f"    {ln}" for ln in captured.splitlines()[:10])
        + "\n\n  Move the printing into main().")


def test_the_module_exposes_a_main_and_guards_it() -> None:
    """main() exists, and the source has a guard that calls it.

    A main() nobody calls makes the script a no-op, and a guard without
    main() raises NameError when it runs.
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
