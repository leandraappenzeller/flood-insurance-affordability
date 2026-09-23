"""
tests/test_b19001_definitions_agree.py - the B19001 bracket definitions must agree
===================================================================================
The sixteen ACS B19001 household-income classes are named in nine places of the
repository and bounded in dollars in three of them:

  A  core_stats.B19001_MIDPOINTS / B19001_COLS      midpoints and the column order
  B  07_acs_nfip_match.B19001_COLS                   the matched files' bracket columns
  C  07_acs_nfip_match._interpolate_median_from_b19001, its local `brackets` table
                                                     (lower, upper) - the vintage rescue
  D  10_SQ2_threshold.B19001_BOUNDS                  (lower, upper) - the HBS_interp variant
  E  sq3_h7_core.B19001_LO / B19001_HI / B19001_COLS (lower, upper) - the H7 sensitivity grid
  F  tests/test_fiar._MIDPOINTS                      the FIAR_k oracle, a mirror of A
  G  05_acs_quality_check BIN_COLS                   names, inside the bin-order check
  H  04_acs_data_load's B19001 labels                names, where the columns originate
  I  13_figures.B19001_BINS                          names, with display labels

They are meant to be one definition. This module reads every place and asserts the
agreement class by class, so a change that reaches one place and not the others fails
here. The open top (hh_200k_plus) is asserted AS IT STANDS: 07 and sq3_h7_core close
it at one value, core_stats' top midpoint is the centre of that closed class, and 10
leaves it open at infinity and never interpolates inside it - two conventions, both
pinned, so a silent "fix" of either side fails too.

HOW EACH PLACE IS READ. A and E by import: core_stats and sq3_h7_core are core modules
whose import runs no analysis. Everything else by AST from the source text: 07, 10, 05,
04 and 13 are numbered stages whose import runs module-level code and binds paths; C
and G are literals local to a function and cannot be reached by import at all; D
contains float("inf"), which ast.literal_eval refuses; F is a test's oracle and is
kept independent of the module it mirrors. The one behavioural check, that 10's
consumer never splits the open class, loads 10 by file path the way test_threshold.py
does and calls compute_hbs on one synthetic tract.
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
OPEN_CLASS_OPENS_AT = 200_000.0        # the published lower edge of the ACS top class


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


def _num(node: ast.expr) -> float:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "float"
            and node.args and isinstance(node.args[0], ast.Constant) and node.args[0].value == "inf"):
        return math.inf
    raise AssertionError(f"not a numeric bound: {ast.dump(node)}")


def _place_a() -> tuple[list[str], dict[str, float]]:
    return list(core_stats.B19001_COLS), dict(core_stats.B19001_MIDPOINTS)


def _place_b() -> list[str]:
    values = _assigned(_tree("src/07_acs_nfip_match.py"), "B19001_COLS")
    assert len(values) == 1, "07 must define B19001_COLS exactly once"
    return list(ast.literal_eval(values[0]))


def _place_c() -> dict[str, tuple[float, float]]:
    values = _assigned(_tree("src/07_acs_nfip_match.py"), "brackets")
    assert len(values) == 1, "07 must define the interpolator's `brackets` table exactly once"
    out: dict[str, tuple[float, float]] = {}
    for elt in values[0].elts:
        name, lo, hi = elt.elts
        out[name.value] = (_num(lo), _num(hi))
    return out


def _place_d() -> dict[str, tuple[float, float]]:
    values = _assigned(_tree("src/10_SQ2_threshold.py"), "B19001_BOUNDS")
    assert len(values) == 1, "10 must define B19001_BOUNDS exactly once"
    node = values[0]
    return {k.value: (_num(v.elts[0]), _num(v.elts[1])) for k, v in zip(node.keys, node.values)}


def _place_e() -> tuple[list[str], dict[str, tuple[float, float]], float]:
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


A_COLS, A_MID = _place_a()
B_COLS = _place_b()
C_BOUNDS = _place_c()
D_BOUNDS = _place_d()
E_COLS, E_BOUNDS, E_OPENS_AT = _place_e()
F_MID = _place_f()
G_COLS = _place_g()
H_COLS = _place_h()
I_COLS = _place_i()

CLOSED_CLASSES = [c for c in A_COLS if c != OPEN_CLASS]
NAMED_PLACES = [
    ("07 B19001_COLS", B_COLS),
    ("07 brackets table", list(C_BOUNDS)),
    ("10 B19001_BOUNDS", list(D_BOUNDS)),
    ("sq3_h7_core", E_COLS),
    ("tests/test_fiar", list(F_MID)),
    ("05 BIN_COLS", G_COLS),
    ("04 labels", H_COLS),
    ("13 B19001_BINS", I_COLS),
]
BOUND_SOURCES = [("07", C_BOUNDS), ("10", D_BOUNDS), ("sq3_h7_core", E_BOUNDS)]


def _load_threshold_stage():
    path = os.path.join(_SRC, "10_SQ2_threshold.py")
    spec = importlib.util.spec_from_file_location("_b19001_guard_threshold", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# =============================================================
# THE SIXTEEN NAMES
# =============================================================

class TestTheSixteenNames:

    def test_core_stats_names_sixteen_distinct_classes_ending_in_the_open_one(self):
        assert len(A_COLS) == 16
        assert len(set(A_COLS)) == 16
        assert A_COLS[-1] == OPEN_CLASS
        assert list(A_MID) == A_COLS

    @pytest.mark.parametrize("place,names", NAMED_PLACES, ids=[p for p, _ in NAMED_PLACES])
    def test_names_and_order_match_core_stats(self, place, names):
        assert names == A_COLS, f"{place} names or orders the classes differently from core_stats"


# =============================================================
# THE FIFTEEN CLOSED CLASSES
# =============================================================

class TestTheClosedClasses:

    @pytest.mark.parametrize("cls", CLOSED_CLASSES)
    def test_bounds_agree_across_07_10_and_sq3_h7_core(self, cls):
        assert C_BOUNDS[cls] == D_BOUNDS[cls] == E_BOUNDS[cls], (
            f"{cls}: 07 {C_BOUNDS[cls]}, 10 {D_BOUNDS[cls]}, sq3_h7_core {E_BOUNDS[cls]}")

    @pytest.mark.parametrize("source,bounds", BOUND_SOURCES, ids=[s for s, _ in BOUND_SOURCES])
    def test_classes_are_contiguous_with_no_gap_and_no_overlap(self, source, bounds):
        for cls in A_COLS:
            lo, hi = bounds[cls]
            assert lo < hi, f"{source} {cls}: lower {lo} is not below upper {hi}"
        for earlier, later in zip(A_COLS, A_COLS[1:]):
            assert bounds[earlier][1] == bounds[later][0], (
                f"{source}: {earlier} ends at {bounds[earlier][1]} but {later} starts at {bounds[later][0]}")
        assert bounds[A_COLS[0]][0] == 0.0, f"{source}: the first class does not start at zero"

    @pytest.mark.parametrize("cls", A_COLS)
    def test_core_stats_midpoint_is_the_centre_of_07s_class(self, cls):
        lo, hi = C_BOUNDS[cls]
        assert A_MID[cls] == (lo + hi) / 2, (
            f"{cls}: core_stats midpoint {A_MID[cls]} is not the centre of 07's ({lo}, {hi})")

    @pytest.mark.parametrize("cls", A_COLS)
    def test_the_test_fiar_mirror_equals_core_stats(self, cls):
        assert F_MID[cls] == A_MID[cls], (
            f"{cls}: tests/test_fiar mirrors {F_MID[cls]} where core_stats has {A_MID[cls]}")


# =============================================================
# THE OPEN TOP, AS IT STANDS
# =============================================================

class TestTheOpenTop:

    def test_it_opens_at_the_published_edge_everywhere(self):
        assert C_BOUNDS[OPEN_CLASS][0] == D_BOUNDS[OPEN_CLASS][0] == E_BOUNDS[OPEN_CLASS][0] == OPEN_CLASS_OPENS_AT
        assert E_OPENS_AT == OPEN_CLASS_OPENS_AT
        assert C_BOUNDS[CLOSED_CLASSES[-1]][1] == OPEN_CLASS_OPENS_AT

    def test_07_and_sq3_h7_core_close_it_at_the_same_finite_value(self):
        closure = C_BOUNDS[OPEN_CLASS][1]
        assert math.isfinite(closure) and closure > OPEN_CLASS_OPENS_AT
        assert E_BOUNDS[OPEN_CLASS][1] == closure, (
            f"07 closes the open top at {closure}, sq3_h7_core at {E_BOUNDS[OPEN_CLASS][1]}")

    def test_core_stats_top_midpoint_is_the_centre_of_that_closed_class(self):
        closure = C_BOUNDS[OPEN_CLASS][1]
        assert A_MID[OPEN_CLASS] == (OPEN_CLASS_OPENS_AT + closure) / 2

    def test_10_leaves_it_open(self):
        assert math.isinf(D_BOUNDS[OPEN_CLASS][1])

    def test_10s_interpolation_never_splits_the_open_class(self):
        """One tract whose households all sit in the open class and whose implied
        income cutoff falls inside it: the step rule counts the whole class, and the
        interpolation variant must count exactly the same, because an open class has
        no upper edge to interpolate towards. Were the class closed, the variant would
        count a fraction and differ from the step rule."""
        tr = _load_threshold_stage()
        row = {col: 0.0 for col in tr.B19001_COLS}
        row.update({OPEN_CLASS: 40.0, "hh_total": 40.0, "fips11": "12086010200",
                    "propertyState": "FL", "median_premium": 1_000.0})
        y_star = OPEN_CLASS_OPENS_AT + 60_000.0            # inside the open class under either convention
        out = tr.compute_hbs(pd.DataFrame([row]), 1_000.0 / y_star)
        assert out.loc[0, "HBS"] == pytest.approx(1.0)
        assert out.loc[0, "HBS_interp"] == pytest.approx(out.loc[0, "HBS"])
