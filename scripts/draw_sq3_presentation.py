"""Draw ONLY the two SQ3 presentation dot plots, without running all ~90 figures.

    python scripts/draw_sq3_presentation.py

WHY THIS EXISTS
---------------
`python src/13_figures.py` runs main(), which draws the whole inventory: it opens
the NFIP parquet, downloads Census cartographic-boundary shapefiles on a cold
cache, and writes ~90 PNGs. Re-rendering two presentation figures does not need
any of that.

HOW IT AVOIDS RE-IMPLEMENTING THEM
----------------------------------
It does not copy the figure code — it EXECUTES the cells from 13_figures.py
itself, so there is exactly one definition of each figure and this driver cannot
drift from it. Importing 13_figures is side-effect free (see
tests/test_figures_import_is_side_effect_free.py), which is what makes that
possible: the module-level names the two cells read — paths, fig_path(),
_assert_drawn(), the staleness guards — all exist after a plain import, and only
the case-state constants live inside main(), so those four assignment lines are
replayed first.

Both cells keep their own staleness guards, so a stale upstream stage prints its
SKIP here exactly as it would in a full run.
"""
from __future__ import annotations

import importlib.util
import io
import os
import re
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

# The two cells, named by the banner comment each one opens with.
CELLS = (
    "# FIGURE: SQ3 — coastal vs inland FIAR, against the national reference",
    "# FIGURE: SQ3 — FL / AZ / IL FIAR levels, against the national reference",
)
# Constants defined inside main() that the FL/AZ/IL cell reads. Replayed rather
# than restated: the values stay defined once, beside the figure that introduced
# them.
CONSTS = re.compile(r"^\s{4}(_FLAZ_(?:CASE|CMP|STATES|COLORS))\s*=")


def _load_figures_module():
    for p in (SRC_DIR, REPO_ROOT):
        if p not in sys.path:
            sys.path.insert(0, p)
    spec = importlib.util.spec_from_file_location("figures_sq3_driver", FIGURES_PATH)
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

    consts = [textwrap.dedent(l) for l in lines if CONSTS.match(l)]
    if len(consts) != 4:
        raise SystemExit(f"expected 4 _FLAZ_* constant lines, found {len(consts)}")
    exec(compile("\n".join(consts), "<flaz-consts>", "exec"), g)

    for banner in CELLS:
        exec(compile(_cell_source(lines, banner), f"<{banner}>", "exec"), g)


if __name__ == "__main__":
    main()
