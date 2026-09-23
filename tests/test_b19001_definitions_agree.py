"""
tests/test_b19001_definitions_agree.py - the B19001 bracket definitions must agree
===================================================================================
The sixteen ACS B19001 household-income classes have ONE definition of their dollar
bounds, core_stats.B19001_BOUNDS, from which core_stats derives the midpoints and the
column order, and from which three consumers derive what they use:

  A  core_stats.B19001_BOUNDS / B19001_MIDPOINTS / B19001_COLS / B19001_OPEN_TOP_CLOSE
  B  07_acs_nfip_match.B19001_COLS                   the matched files' bracket columns
  C  07_acs_nfip_match._interpolate_median_from_b19001  the vintage rescue's edges
  D  10_SQ2_threshold.B19001_BOUNDS                  the HBS_interp variant, open top open
  E  sq3_h7_core.B19001_LO / B19001_HI / B19001_COLS  the H7 sensitivity grid

and four places name the classes on their own:

  F  tests/test_fiar._MIDPOINTS                      the FIAR_k oracle, a mirror of A
  G  05_acs_quality_check BIN_COLS                   names, inside the bin-order check
  H  04_acs_data_load's B19001 labels                names, where the columns originate
  I  13_figures.B19001_BINS                          names, with display labels

One definition is not a proof of its values. The published edges and the closure are
therefore stated here once more, independently, as EXPECTED_BOUNDS, and every place is
asserted against that table: a change to the one definition is a change against this
module, not a tautology. The open top (hh_200k_plus) is asserted AS IT STANDS: A closes
it at B19001_OPEN_TOP_CLOSE, C and E follow that closure, A's top midpoint is the centre
of the closed class, and D leaves it open at infinity and never interpolates inside it -
two conventions, both pinned, so a silent "fix" of either side fails.

HOW EACH PLACE IS READ. A and E by import: core modules whose import runs no analysis.
B and D by loading their stage by file path, the way tests/test_threshold.py loads 10:
their values are derived at import and exist only at run time. C by BEHAVIOUR: 07's
interpolator is called on synthetic distributions that place the median at the centre
and at the third point of each class, which pins both edges of every class the rescue
actually uses. F, G, H and I by AST from the source text: F is a test's oracle and is
kept independent of the module it mirrors; G is local to a function; H and I are
stages whose import binds paths and runs module-level code. Each AST reader asserts
the name is assigned exactly once in its file.
"""

from __future__ import annotations

import ast
import importlib.util
import math
import os
import sys

import pandas as pd
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
for _p in (_SRC, _ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import core_stats  # noqa: E402
import sq3_h7_core  # noqa: E402

OPEN_CLASS = "hh_200k_plus"

# The published class edges in USD, and the closure this project puts on the open top,
# stated here independently of core_stats. The top pair is (opens at, closure).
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
    with open(os.path.join(_ROOT, rel), encoding="utf-8") as fh:
        return ast.parse(fh.read())


def _assigned(tree: ast.Module, name: str) -> list[ast.expr]:
    """Every value assigned to the bare name *name*, at module level or inside a function."""
    out: list[ast.expr] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(isinstance(t, ast.Name) and t.id == name for t in targets):
                out.append(node.value)
    return out


def _load_stage(filename: str, alias: str):
    spec = importlib.util.spec_from_file_location(alias, os.path.join(_SRC, filename))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _place_a():
    return (list(core_stats.B19001_COLS), dict(core_stats.B19001_MIDPOINTS),
            {c: (float(lo), float(hi)) for c, (lo, hi) in core_stats.B19001_BOUNDS.items()},
            float(core_stats.B19001_OPEN_TOP_CLOSE))


def _place_b_and_c():
    match = _load_stage("07_acs_nfip_match.py", "_b19001_guard_match")
    values = _assigned(_tree("src/07_acs_nfip_match.py"), "B19001_COLS")
    assert len(values) == 1, "07 must define B19001_COLS exactly once"
    return list(match.B19001_COLS), match._interpolate_median_from_b19001


def _place_d():
    threshold = _load_stage("10_SQ2_threshold.py", "_b19001_guard_threshold")
    values = _assigned(_tree("src/10_SQ2_threshold.py"), "B19001_BOUNDS")
    assert len(values) == 1, "10 must define B19001_BOUNDS exactly once"
    return ({c: (float(lo), float(hi)) for c, (lo, hi) in threshold.B19001_BOUNDS.items()},
            threshold)


def _place_e():
    cols = list(sq3_h7_core.B19001_COLS)
    bounds = {c: (float(lo), float(hi))
              for c, lo, hi in zip(cols, sq3_h7_core.B19001_LO, sq3_h7_core.B19001_HI)}
    return cols, bounds, float(sq3_h7_core.UNIVERSES["B19001"]["open_top_opens_at"])


def _place_f() -> dict[str, float]:
    values = _assigned(_tree("tests/test_fiar.py"), "_MIDPOINTS")
    assert len(values) == 1, "test_fiar must define _MIDPOINTS exactly once"
    return dict(ast.literal_eval(values[0]))


def _place_g() -> list[str]:
    values = _assigned(_tree("src/05_acs_quality_check.py"), "BIN_COLS")
    assert len(values) == 1, "05 must define BIN_COLS exactly once"
    return list(ast.literal_eval(values[0]))


def _place_h() -> list[str]:
    for node in ast.walk(_tree("src/04_acs_data_load.py")):
        if not isinstance(node, ast.Dict):
            continue
        keys = [k.value for k in node.keys if isinstance(k, ast.Constant)]
        if "variables" not in keys or "labels" not in keys:
            continue
        variables = node.values[keys.index("variables")]
        if any(isinstance(e, ast.Constant) and e.value == "B19001_002E" for e in variables.elts):
            labels = ast.literal_eval(node.values[keys.index("labels")])
            return [c for c in labels if c.startswith("hh_") and c not in ("hh_total", "hh_total_moe")]
    raise AssertionError("04 declares no table whose variables include B19001_002E")


def _place_i() -> list[str]:
    values = _assigned(_tree("src/13_figures.py"), "B19001_BINS")
    assert len(values) == 1, "13 must define B19001_BINS exactly once"
    return list(ast.literal_eval(values[0]).keys())


A_COLS, A_MID, A_BOUNDS, A_CLOSURE = _place_a()
B_COLS, C_INTERPOLATE = _place_b_and_c()
D_BOUNDS, TR = _place_d()
E_COLS, E_BOUNDS, E_OPENS_AT = _place_e()
F_MID = _place_f()
G_COLS = _place_g()
H_COLS = _place_h()
I_COLS = _place_i()

NAMED_PLACES = [
    ("core_stats", A_COLS),
    ("07 B19001_COLS", B_COLS),
    ("10 B19001_BOUNDS", list(D_BOUNDS)),
    ("sq3_h7_core", E_COLS),
    ("tests/test_fiar", list(F_MID)),
    ("05 BIN_COLS", G_COLS),
    ("04 labels", H_COLS),
    ("13 B19001_BINS", I_COLS),
]
BOUND_SOURCES = [("core_stats", A_BOUNDS), ("10", D_BOUNDS), ("sq3_h7_core", E_BOUNDS)]


def _rescue_median(counts_by_class: dict[str, float]) -> float:
    counts = {c: 0.0 for c in EXPECTED_COLS}
    counts.update(counts_by_class)
    return float(C_INTERPOLATE(counts))


# =============================================================
# THE SIXTEEN NAMES
# =============================================================

class TestTheSixteenNames:

    def test_the_table_here_names_sixteen_distinct_classes_ending_in_the_open_one(self):
        assert len(EXPECTED_COLS) == 16
        assert len(set(EXPECTED_COLS)) == 16
        assert EXPECTED_COLS[-1] == OPEN_CLASS

    @pytest.mark.parametrize("place,names", NAMED_PLACES, ids=[p for p, _ in NAMED_PLACES])
    def test_names_and_order_match_the_table(self, place, names):
        assert names == EXPECTED_COLS, f"{place} names or orders the classes differently"


# =============================================================
# THE FIFTEEN CLOSED CLASSES
# =============================================================

class TestTheClosedClasses:

    @pytest.mark.parametrize("cls", CLOSED_CLASSES)
    def test_bounds_match_the_table_in_core_stats_10_and_sq3_h7_core(self, cls):
        expected = EXPECTED_BOUNDS[cls]
        assert A_BOUNDS[cls] == expected, f"{cls}: core_stats {A_BOUNDS[cls]}"
        assert D_BOUNDS[cls] == expected, f"{cls}: 10 {D_BOUNDS[cls]}"
        assert E_BOUNDS[cls] == expected, f"{cls}: sq3_h7_core {E_BOUNDS[cls]}"

    @pytest.mark.parametrize("source,bounds", BOUND_SOURCES, ids=[s for s, _ in BOUND_SOURCES])
    def test_classes_are_contiguous_with_no_gap_and_no_overlap(self, source, bounds):
        for cls in EXPECTED_COLS:
            lo, hi = bounds[cls]
            assert lo < hi, f"{source} {cls}: lower {lo} is not below upper {hi}"
        for earlier, later in zip(EXPECTED_COLS, EXPECTED_COLS[1:]):
            assert bounds[earlier][1] == bounds[later][0], (
                f"{source}: {earlier} ends at {bounds[earlier][1]} but {later} starts at {bounds[later][0]}")
        assert bounds[EXPECTED_COLS[0]][0] == 0.0, f"{source}: the first class does not start at zero"

    @pytest.mark.parametrize("cls", EXPECTED_COLS)
    def test_core_stats_midpoint_is_the_centre_of_the_class(self, cls):
        assert A_MID[cls] == EXPECTED_MID[cls], (
            f"{cls}: core_stats midpoint {A_MID[cls]} is not the centre {EXPECTED_MID[cls]}")

    @pytest.mark.parametrize("cls", EXPECTED_COLS)
    def test_the_test_fiar_mirror_equals_core_stats(self, cls):
        assert F_MID[cls] == A_MID[cls], (
            f"{cls}: tests/test_fiar mirrors {F_MID[cls]} where core_stats has {A_MID[cls]}")

    @pytest.mark.parametrize("cls", EXPECTED_COLS)
    def test_07s_rescue_interpolates_on_the_tables_edges(self, cls):
        """Two synthetic distributions per class pin both of its edges as 07's
        grouped-data median actually uses them: all households in the class puts the
        median at its centre; one household in the class before and two in the class
        puts it a quarter of the way in (for the first class, one household in it and
        one in the next puts it exactly at its upper edge). Halves and quarters of these
        widths are exact in floating point, so the comparisons are exact."""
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
        assert A_BOUNDS[OPEN_CLASS][0] == D_BOUNDS[OPEN_CLASS][0] == E_BOUNDS[OPEN_CLASS][0] == OPEN_CLASS_OPENS_AT
        assert E_OPENS_AT == OPEN_CLASS_OPENS_AT
        assert core_stats.B19001_OPEN_TOP_OPENS_AT == OPEN_CLASS_OPENS_AT
        assert core_stats.B19001_OPEN_CLASS == OPEN_CLASS
        assert A_BOUNDS[CLOSED_CLASSES[-1]][1] == OPEN_CLASS_OPENS_AT

    def test_core_stats_closes_it_at_the_tables_value_and_sq3_h7_core_follows(self):
        assert A_CLOSURE == EXPECTED_CLOSURE
        assert A_BOUNDS[OPEN_CLASS][1] == EXPECTED_CLOSURE
        assert E_BOUNDS[OPEN_CLASS][1] == EXPECTED_CLOSURE, (
            f"sq3_h7_core closes the open top at {E_BOUNDS[OPEN_CLASS][1]}, not {EXPECTED_CLOSURE}")
        assert math.isfinite(EXPECTED_CLOSURE) and EXPECTED_CLOSURE > OPEN_CLASS_OPENS_AT

    def test_core_stats_top_midpoint_is_the_centre_of_that_closed_class(self):
        assert A_MID[OPEN_CLASS] == (OPEN_CLASS_OPENS_AT + EXPECTED_CLOSURE) / 2

    def test_07s_rescue_closes_it_at_the_same_value(self):
        assert _rescue_median({OPEN_CLASS: 40.0}) == (OPEN_CLASS_OPENS_AT + EXPECTED_CLOSURE) / 2

    def test_10_leaves_it_open(self):
        assert math.isinf(D_BOUNDS[OPEN_CLASS][1])

    def test_10s_interpolation_never_splits_the_open_class(self):
        """One tract whose households all sit in the open class and whose implied
        income cutoff falls inside it: the step rule counts the whole class, and the
        interpolation variant must count exactly the same, because an open class has
        no upper edge to interpolate towards. Were the class closed, the variant would
        count a fraction and differ from the step rule."""
        row = {col: 0.0 for col in TR.B19001_COLS}
        row.update({OPEN_CLASS: 40.0, "hh_total": 40.0, "fips11": "12086010200",
                    "propertyState": "FL", "median_premium": 1_000.0})
        y_star = OPEN_CLASS_OPENS_AT + 60_000.0            # inside the open class under either convention
        out = TR.compute_hbs(pd.DataFrame([row]), 1_000.0 / y_star)
        assert out.loc[0, "HBS"] == pytest.approx(1.0)
        assert out.loc[0, "HBS_interp"] == pytest.approx(out.loc[0, "HBS"])
