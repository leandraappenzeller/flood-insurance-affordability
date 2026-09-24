"""
test_regression_compare.py - the behaviours of the shared comparison primitives
==============================================================================
Four properties of tests/regression_compare.py that the two change ledgers rely
on without asserting them literally: the boundary of a subtree licence, the
float tolerance, NaN as a value equal to itself, and the two empty containers
as distinct leaves. Each test names one property and fails on its opposite.
"""

from __future__ import annotations

import json
import math
import os

from regression_compare import _leaves_equal, diff_json, is_licensed


def test_a_subtree_licence_stops_at_the_key_boundary() -> None:
    """'/k/*' licenses the key, its children and its list elements, and nothing
    whose name merely begins with the same letters."""
    assert is_licensed("/k", {"/k/*"})
    assert is_licensed("/k/a", {"/k/*"})
    assert is_licensed("/k[0]/x", {"/k/*"})
    assert not is_licensed("/kx", {"/k/*"})
    assert not is_licensed("/kx/a", {"/k/*"})


def test_floats_within_rtol_are_equal_and_beyond_it_are_not() -> None:
    """A float that differs from another by less than RTOL is the same leaf; a
    real difference is not."""
    assert _leaves_equal(1.0, 1.0 + 1e-15)
    assert not _leaves_equal(1.0, 1.1)
    assert not _leaves_equal(1.0, 1.0 + 1e-9)


def test_nan_equals_nan_in_leaves_and_in_diff_json(tmp_path) -> None:
    """NaN is a legitimate stored value, so two NaN leaves are equal and a
    manifest that carries one is unchanged against itself."""
    assert _leaves_equal(float("nan"), float("nan"))
    assert not _leaves_equal(float("nan"), 1.0)
    paths = []
    for name in ("a.json", "b.json"):
        path = os.path.join(str(tmp_path), name)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"v": float("nan"), "w": 1.0}, fh)
        paths.append(path)
    assert diff_json(paths[0], paths[1]) == set()
    with open(paths[0], encoding="utf-8") as fh:
        assert math.isnan(json.load(fh)["v"])


def test_an_empty_list_and_an_empty_dict_are_different_leaves() -> None:
    """Both empty containers are leaves, each equal to itself and to nothing else."""
    assert _leaves_equal([], [])
    assert _leaves_equal({}, {})
    assert not _leaves_equal([], {})
    assert not _leaves_equal({}, [])
