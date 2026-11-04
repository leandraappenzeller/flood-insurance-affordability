"""Tests that every definition of the B19001 income classes agrees.

core_stats.B19001_BOUNDS defines the dollar bounds of the sixteen ACS
B19001 household-income classes once (place A, with the derived midpoints,
column order and open-top closure). 07_acs_nfip_match.py derives its
B19001_COLS (B) and the edges of interpolate_median_from_b19001 (C) from
it, while 05_acs_quality_check.py's BIN_COLS (D), 04_acs_data_load.py's
B19001 labels (E) and 11_SQ3_equity.py's BRACKETS (F, without the hh_
prefix) name the classes on their own. Every place is asserted against
EXPECTED_BOUNDS, an independent statement of the published edges and the
closure, so a change to the one definition fails here.

Notes
-----
Synthetic data only. A is read by import, B, D and F by loading the stage
by file path, E from the loaded TABLE_DEFINITIONS, and C by behaviour: the
interpolator runs on synthetic distributions that pin both edges of every
class. B and D are also checked to be assigned exactly once in their
source text. The open top (hh_200k_plus) is asserted as it stands: A
closes it at B19001_OPEN_TOP_CLOSE and C follows that closure.
"""

from __future__ import annotations

import ast
import importlib.util
import math
import os
import sys

import pytest

import helpers  # noqa: E402

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
for _p in (_SRC, _ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import core_stats  # noqa: E402

OPEN_CLASS = "hh_200k_plus"

# The published class edges in USD and this project's closure of the open
# top, stated independently of core_stats. The top pair is (opens at, closure).
EXPECTED_BOUNDS: dict[str, tuple[float, float]] = {
    "hh_lt10k":     (0.0,        10_000.0),
    "hh_10k_15k":   (10_000.0,   15_000.0),
    "hh_15k_20k":   (15_000.0,   20_000.0),
    "hh_20k_25k":   (20_000.0,   25_000.0),
    "hh_25k_30k":   (25_000.0,   30_000.0),
    "hh_30k_35k":   (30_000.0,   35_000.0),
    "hh_35k_40k":   (35_000.0,   40_000.0),
    "hh_40k_45k":   (40_000.0,   45_000.0),
    "hh_45k_50k":   (45_000.0,   50_000.0),
    "hh_50k_60k":   (50_000.0,   60_000.0),
    "hh_60k_75k":   (60_000.0,   75_000.0),
    "hh_75k_100k":  (75_000.0,  100_000.0),
    "hh_100k_125k": (100_000.0, 125_000.0),
    "hh_125k_150k": (125_000.0, 150_000.0),
    "hh_150k_200k": (150_000.0, 200_000.0),
    OPEN_CLASS:     (200_000.0, 300_000.0),
}
EXPECTED_COLS = list(EXPECTED_BOUNDS)
EXPECTED_MID = {c: (lo + hi) / 2 for c, (lo, hi) in EXPECTED_BOUNDS.items()}
OPEN_CLASS_OPENS_AT, EXPECTED_CLOSURE = EXPECTED_BOUNDS[OPEN_CLASS]
CLOSED_CLASSES = EXPECTED_COLS[:-1]


# =============================================================
# READING THE PLACES
# =============================================================

def _tree(rel: str) -> ast.Module:
    """Parse a repository file."""
    with open(os.path.join(_ROOT, rel), encoding="utf-8") as fh:
        return ast.parse(fh.read())


def _assigned(tree: ast.Module, name: str) -> list[ast.expr]:
    """Return every value assigned to a bare name anywhere in a tree."""
    out: list[ast.expr] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(isinstance(t, ast.Name) and t.id == name for t in targets):
                out.append(node.value)
    return out


def _load_stage(filename: str, alias: str):
    """Load a stage module from src/ by file path."""
    spec = importlib.util.spec_from_file_location(alias, helpers.src_file(filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _place_a():
    """Read place A, the class definition in core_stats."""
    return (list(core_stats.B19001_COLS), dict(core_stats.B19001_MIDPOINTS),
            {c: (float(lo), float(hi)) for c, (lo, hi) in core_stats.B19001_BOUNDS.items()},
            float(core_stats.B19001_OPEN_TOP_CLOSE))


def _place_b_and_c():
    """Read places B and C from 07_acs_nfip_match.py."""
    match = _load_stage("07_acs_nfip_match.py", "_b19001_guard_match")
    values = _assigned(_tree("src/preprocessing/07_acs_nfip_match.py"), "B19001_COLS")
    assert len(values) == 1, "07 must define B19001_COLS exactly once"
    return list(match.B19001_COLS), match.interpolate_median_from_b19001


def _place_d() -> list[str]:
    """Read place D, the BIN_COLS constant of 05_acs_quality_check.py."""
    values = _assigned(_tree("src/preprocessing/05_acs_quality_check.py"), "BIN_COLS")
    assert len(values) == 1, "05 must define BIN_COLS exactly once"
    return list(_load_stage("05_acs_quality_check.py", "_b19001_guard_quality").BIN_COLS)


def _place_f() -> list[str]:
    """Read place F, the BRACKETS of 11_SQ3_equity.py, with the hh_ prefix.

    Notes
    -----
    11 indexes B19001_MIDPOINTS by f"hh_{b}", so the prefixed names are the
    ones it uses.
    """
    sq3 = _load_stage("11_SQ3_equity.py", "_b19001_guard_sq3")
    return [f"hh_{b}" for b in sq3.BRACKETS]


def _place_e() -> list[str]:
    """Read place E, the B19001 class labels of 04_acs_data_load.py.

    The labels come from TABLE_DEFINITIONS as loaded, not from the source
    text.

    Raises
    ------
    AssertionError
        If no table declares B19001_002E.
    """
    acs = _load_stage("04_acs_data_load.py", "_b19001_guard_acs_load")
    for table in acs.TABLE_DEFINITIONS.values():
        if "B19001_002E" in table["variables"]:
            return [c for c in table["labels"] if c.startswith("hh_")
                    and c not in ("hh_total", "hh_total_moe")]
    raise AssertionError("04 declares no table whose variables include B19001_002E")


A_COLS, A_MID, A_BOUNDS, A_CLOSURE = _place_a()
B_COLS, C_INTERPOLATE = _place_b_and_c()
D_COLS = _place_d()
E_COLS = _place_e()
F_COLS = _place_f()

NAMED_PLACES = [
    ("core_stats", A_COLS),
    ("07 B19001_COLS", B_COLS),
    ("05 BIN_COLS", D_COLS),
    ("04 labels", E_COLS),
    ("11 BRACKETS", F_COLS),
]


def _rescue_median(counts_by_class: dict[str, float]) -> float:
    """Run 07's interpolator on a sparse class distribution."""
    counts = {c: 0.0 for c in EXPECTED_COLS}
    counts.update(counts_by_class)
    return float(C_INTERPOLATE(counts))


# =============================================================
# THE SIXTEEN NAMES
# =============================================================

class TestTheSixteenNames:


    @pytest.mark.parametrize("place,names", NAMED_PLACES, ids=[p for p, _ in NAMED_PLACES])
    def test_names_and_order_match_the_table(self, place, names):
        assert names == EXPECTED_COLS, f"{place} names or orders the classes differently"


# =============================================================
# THE FIFTEEN CLOSED CLASSES
# =============================================================

class TestTheClosedClasses:

    @pytest.mark.parametrize("cls", CLOSED_CLASSES)
    def test_bounds_match_the_table_in_core_stats(self, cls):
        expected = EXPECTED_BOUNDS[cls]
        assert A_BOUNDS[cls] == expected, f"{cls}: core_stats {A_BOUNDS[cls]}"

    def test_classes_are_contiguous_with_no_gap_and_no_overlap(self):
        for cls in EXPECTED_COLS:
            lo, hi = A_BOUNDS[cls]
            assert lo < hi, f"core_stats {cls}: lower {lo} is not below upper {hi}"
        for earlier, later in zip(EXPECTED_COLS, EXPECTED_COLS[1:], strict=False):
            assert A_BOUNDS[earlier][1] == A_BOUNDS[later][0], (
                f"core_stats: {earlier} ends at {A_BOUNDS[earlier][1]} but {later} starts "
                f"at {A_BOUNDS[later][0]}")
        assert A_BOUNDS[EXPECTED_COLS[0]][0] == 0.0, (
            "core_stats: the first class does not start at zero")

    @pytest.mark.parametrize("cls", CLOSED_CLASSES)
    def test_core_stats_midpoint_is_the_centre_of_the_class(self, cls):
        assert A_MID[cls] == EXPECTED_MID[cls], (
            f"{cls}: core_stats midpoint {A_MID[cls]} is not the centre {EXPECTED_MID[cls]}")

    @pytest.mark.parametrize("cls", CLOSED_CLASSES)
    def test_07s_rescue_interpolates_on_the_tables_edges(self, cls):
        """Check both edges of a class as 07's grouped-data median uses them.

        All households in the class put the median at its centre. One
        household in the previous class and two in this one put it a
        quarter of the way in; for the first class, one household in it and
        one in the next put it at its upper edge. Halves and quarters of
        these widths are exact in floating point.
        """
        lo, hi = EXPECTED_BOUNDS[cls]
        assert _rescue_median({cls: 40.0}) == (lo + hi) / 2
        k = EXPECTED_COLS.index(cls)
        if k == 0:
            assert _rescue_median({cls: 1.0, EXPECTED_COLS[1]: 1.0}) == hi
        else:
            assert _rescue_median({EXPECTED_COLS[k - 1]: 1.0, cls: 2.0}) == lo + (hi - lo) / 4


# =============================================================
# THE OPEN TOP, AS IT STANDS
# =============================================================

class TestTheOpenTop:

    def test_it_opens_at_the_published_edge_everywhere(self):
        assert A_BOUNDS[OPEN_CLASS][0] == OPEN_CLASS_OPENS_AT
        assert core_stats.B19001_OPEN_TOP_OPENS_AT == OPEN_CLASS_OPENS_AT
        assert core_stats.B19001_OPEN_CLASS == OPEN_CLASS
        assert A_BOUNDS[CLOSED_CLASSES[-1]][1] == OPEN_CLASS_OPENS_AT

    def test_core_stats_closes_it_at_the_tables_value(self):
        assert A_CLOSURE == EXPECTED_CLOSURE
        assert A_BOUNDS[OPEN_CLASS][1] == EXPECTED_CLOSURE
        assert math.isfinite(EXPECTED_CLOSURE) and EXPECTED_CLOSURE > OPEN_CLASS_OPENS_AT

    def test_core_stats_top_midpoint_is_the_centre_of_that_closed_class(self):
        assert A_MID[OPEN_CLASS] == (OPEN_CLASS_OPENS_AT + EXPECTED_CLOSURE) / 2

    def test_07s_rescue_closes_it_at_the_same_value(self):
        """Check the centre and the quarter point of the closed top class."""
        assert _rescue_median({OPEN_CLASS: 40.0}) == (OPEN_CLASS_OPENS_AT + EXPECTED_CLOSURE) / 2
        assert _rescue_median({CLOSED_CLASSES[-1]: 1.0, OPEN_CLASS: 2.0}) == (
            OPEN_CLASS_OPENS_AT + (EXPECTED_CLOSURE - OPEN_CLASS_OPENS_AT) / 4)
