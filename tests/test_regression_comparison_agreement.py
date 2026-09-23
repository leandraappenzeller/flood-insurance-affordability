"""
tests/test_regression_comparison_agreement.py - the two regression suites must see alike
=========================================================================================
tests/test_sq1_regression.py and tests/test_sq2_regression.py each carry their own copy
of the JSON comparison: _flatten, _leaves_equal, diff_json, is_licensed and the list of
volatile keys. A rule that lands in one copy and not in the other would let the two
suites disagree about what a change is, and neither suite would notice. This module
feeds the same synthetic manifests through both copies and requires identical answers,
so a one-sided change fails here before it can pass anywhere.

Agreement, not correctness, is asserted here: what each copy must see is pinned inside
its own module (TestEmptyContainersAreLeaves in each).
"""

from __future__ import annotations

import json
import math
import os

import pytest

import test_sq1_regression as sq1
import test_sq2_regression as sq2

# (name, old manifest, new manifest): the cases where an implementation could differ.
CASES: tuple[tuple[str, dict, dict], ...] = (
    ("scalar change", {"a": 1, "b": "x"}, {"a": 2, "b": "x"}),
    ("present and empty list vs absent", {"k": [], "s": 1}, {"s": 1}),
    ("present and empty dict vs absent", {"k": {}}, {}),
    ("filling from empty", {"k": []}, {"k": [{"x": 1}]}),
    ("emptying", {"k": {"a": 1}, "m": [3]}, {"k": {}, "m": []}),
    ("equal nested empties", {"n": {"v": [], "w": {}}}, {"n": {"v": [], "w": {}}}),
    ("empty under a volatile key", {"git": {"dirty_entries": []}, "s": 1},
     {"git": {"dirty_entries": [" M x"]}, "s": 1}),
    ("nan leaves", {"v": float("nan"), "w": 1.0}, {"v": float("nan"), "w": 1.0}),
    ("list growing", {"o": ["a", "b"]}, {"o": ["a", "b", "c"]}),
    ("list shrinking to nothing", {"o": ["a"]}, {"o": []}),
)
NAMES = [name for name, _, _ in CASES]


def _pair(tmp_path, old: dict, new: dict) -> tuple[str, str]:
    paths = []
    for name, obj in (("old.json", old), ("new.json", new)):
        path = os.path.join(str(tmp_path), name)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(obj, fh)
        paths.append(path)
    return paths[0], paths[1]


@pytest.mark.parametrize("name,old,new", CASES, ids=NAMES)
def test_diff_json_agrees(tmp_path, name, old, new) -> None:
    old_path, new_path = _pair(tmp_path, old, new)
    assert sq1.diff_json(old_path, new_path) == sq2.diff_json(old_path, new_path), name
    assert sq1.diff_json(new_path, old_path) == sq2.diff_json(new_path, old_path), name


@pytest.mark.parametrize("name,old,new", CASES, ids=NAMES)
def test_flatten_agrees(name, old, new) -> None:
    for obj in (old, new):
        a, b = sq1._flatten(obj), sq2._flatten(obj)
        assert set(a) == set(b), name
        for key in a:
            x, y = a[key], b[key]
            same_nan = (isinstance(x, float) and isinstance(y, float)
                        and math.isnan(x) and math.isnan(y))
            assert same_nan or x == y, (name, key)


def test_the_volatile_key_lists_agree() -> None:
    assert sq1.VOLATILE_MANIFEST_KEYS == sq2.VOLATILE_MANIFEST_KEYS


@pytest.mark.parametrize("name,licensed", [
    ("/k", {"/k/*"}), ("/k[0]/x", {"/k/*"}), ("/k/a", {"/k/*"}),
    ("/k[0]/x", {"/k"}), ("/kx", {"/k/*"}), ("/k", {"/k"}), ("/other", {"/k", "/m/*"}),
])
def test_is_licensed_agrees(name, licensed) -> None:
    assert sq1.is_licensed(name, licensed) == sq2.is_licensed(name, licensed)


@pytest.mark.parametrize("a,b", [
    ([], []), ({}, {}), ([], "<absent>"), ({}, "<absent>"), ([], {}),
    (float("nan"), float("nan")), (1.0, 1.0 + 1e-15), (1.0, 1.1), ("a", "a"), ("a", "b"),
], ids=repr)
def test_leaves_equal_agrees(a, b) -> None:
    assert sq1._leaves_equal(a, b) == sq2._leaves_equal(a, b)
