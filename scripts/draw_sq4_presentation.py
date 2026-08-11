"""Draw ONLY the SQ4 presentation figures, without running all ~90 figures.

    python scripts/draw_sq4_presentation.py

WHY THIS EXISTS
---------------
`python src/13_figures.py` runs main(), which draws the whole inventory: it opens
the NFIP parquet, downloads Census cartographic-boundary shapefiles on a cold
cache, and writes ~90 PNGs. Re-rendering the slide figures does not need any of
that.

HOW IT AVOIDS RE-IMPLEMENTING THEM
----------------------------------
It does not copy the figure code — it EXECUTES the cells from 13_figures.py
itself, so there is exactly one definition of each figure and this driver cannot
drift from it. This is the same mechanism as scripts/draw_sq3_presentation.py;
what differs is which cells are named and which main()-local names have to be
replayed first.

Importing 13_figures is side-effect free (tests/test_figures_import_is_side_
effect_free.py), which is what makes that possible: the module-level names the
cells read — paths, fig_path(), _assert_drawn(), _require_sq1_primary(),
TERCILE_COLORS, the STYLE_* sizes — all exist after a plain import. Three things
live inside main() and are therefore replayed here before the figure cells run:
_SQ4_TAB, _SQ4_YEAR and the _sq4_read() helper (the SQ4 CORE preamble), and the
small shared block the presentation cells open with (_SQ4P_* colours and
_sq4p_minus). Both are replayed by EXECUTING their own cells, not by restating
them, so their definitions stay in one place.

Every cell keeps its own missing-artefact guard, so an SQ4 stage that has not
been run prints its SKIP here exactly as it would in a full run.
"""
from __future__ import annotations

import importlib.util
import io
import os
import sys
import textwrap


def _repo_root() -> str:
    """Nearest ancestor holding src/13_figures.py."""
    here = os.path.dirname(os.path.abspath(__file__))
    while True:
        if os.path.exists(os.path.join(here, "src", "13_figures.py")):
            return here
        parent = os.path.dirname(here)
        if parent == here:
            raise SystemExit("could not locate the repository root "
                             "(no ancestor holds src/13_figures.py)")
        here = parent


REPO_ROOT = _repo_root()
SRC_DIR = os.path.join(REPO_ROOT, "src")
FIGURES_PATH = os.path.join(SRC_DIR, "13_figures.py")

# The preamble cells, in the order they must run. The first defines _SQ4_TAB /
# _SQ4_YEAR / _sq4_read for the whole SQ4 family; the second the shared colours
# and the minus-sign helper the presentation cells use.
PREAMBLE = (
    "# SQ4 CORE — the four hypothesis figures (W4/W5 result tables)",
    "# SQ4 PRESENTATION — slide figures off the 2026-08-09 rerun",
)

# The figure cells, named by the banner comment each one opens with. ORDER IS
# THE SLIDE ORDER, and for the three H6 cells it is also an argument: the
# descriptive poverty-to-FIAR relationship establishes the pattern, the gradient
# figure then decomposes it into numerator and denominator and adds the risk and
# coverage controls, and the percent-scale figure restates that same FIAR result
# in a unit a room can hear. Drawing them the other way round would put the
# decomposition of a pattern before the pattern.
CELLS = (
    "# FIGURE: SQ4 — poverty deciles vs FIAR (simple presentation)",
    "# FIGURE: SQ4 — H6 descriptive poverty-to-FIAR relationship (binned)",
    "# FIGURE: SQ4 — H6 poverty gradients on premium, income and FIAR",
    "# FIGURE: SQ4 — H6 FIAR gradient in percent (presentation)",
    "# FIGURE: SQ4 — H7a households above the reference vs tract classification",
    "# FIGURE: SQ4 — H8a adjustment margins by income tercile",
    "# FIGURE: SQ4 — H8c coverage erosion by flood zone and income tercile",
    "# FIGURE: SQ4 — H9 CRS participation and discount depth by income",
)

# What each cell is expected to leave on disk, so the driver can report rather
# than leave the reader to go looking. Stems only; fig_path() decides the folder.
STEMS = (
    "sq4_h6_poverty_fiar_deciles",
    "sq4_h6_poverty_fiar_relationship",
    "sq4_h6_premium_income_fiar_gradient",
    "sq4_h6_fiar_gradient_presentation",
    "sq4_h7a_household_vs_tract_classification",
    "sq4_h8a_adjustment_by_income_tercile",
    "sq4_h8c_sfha_income_cer",
    "sq4_h9_crs_participation_depth",
)


def _load_figures_module():
    for p in (SRC_DIR, REPO_ROOT):
        if p not in sys.path:
            sys.path.insert(0, p)
    spec = importlib.util.spec_from_file_location("figures_sq4_driver",
                                                  FIGURES_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _cell_source(lines: list[str], banner: str) -> str:
    """The body of the `# %%` cell whose banner comment is *banner*, dedented."""
    hits = [i for i, l in enumerate(lines) if l.strip() == banner]
    if len(hits) != 1:
        raise SystemExit(
            f"expected exactly one cell opening with {banner!r} in "
            f"{FIGURES_PATH}, found {len(hits)}. The cell was renamed or "
            f"duplicated; fix this driver's CELLS list rather than guessing.")
    i = hits[0]
    start = i
    while lines[start].strip() != "# %%":
        start -= 1
    end = start + 1
    while end < len(lines) and lines[end].strip() != "# %%":
        end += 1
    return textwrap.dedent("\n".join(lines[start:end]))


def main() -> None:
    fig = _load_figures_module()
    src = io.open(FIGURES_PATH, encoding="utf-8").read().replace("\r\n", "\n")
    lines = src.split("\n")

    g = fig.__dict__
    fig._apply_style()

    for banner in PREAMBLE + CELLS:
        exec(compile(_cell_source(lines, banner), f"<{banner}>", "exec"), g)

    print()
    print("SQ4 presentation figures:")
    for stem in STEMS:
        path = fig.fig_path(f"{stem}.png")
        state = "written" if os.path.exists(path) else "NOT WRITTEN (see skip above)"
        print(f"  {os.path.relpath(path, REPO_ROOT)}  [{state}]")


if __name__ == "__main__":
    main()
