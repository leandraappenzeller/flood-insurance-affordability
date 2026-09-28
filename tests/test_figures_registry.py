"""The figure registry of src/13_figures.py, and the core_geo key helpers it
joins through."""

import ast
import importlib.util
import os
import re
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
FIG_PATH = os.path.join(SRC, "13_figures.py")
sys.path[:0] = [SRC, ROOT]

import core_geo  # noqa: E402


@pytest.fixture(scope="module")
def fig():
    spec = importlib.util.spec_from_file_location("figures_registry_probe", FIG_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_stems_unique_and_groups_allowed(fig):
    stems = [f.stem for f in fig.FIGURES]
    assert len(stems) == len(set(stems))
    assert fig.GROUPS == ("sq1", "sq2", "casestudies", "diagnostics")
    for f in fig.FIGURES:
        assert f.group in fig.GROUPS, f.stem
        assert f.output == f"output/figures/{f.group}/{f.stem}.png"


def test_every_input_is_tracked_or_has_a_producer(fig):
    try:
        tracked = set(subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True,
                                     text=True, check=True).stdout.splitlines())
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("git unavailable")
    scripts = set(os.listdir(SRC))
    for f in fig.FIGURES:
        assert f.inputs, f.stem
        for inp in f.inputs.values():
            producer = inp.produced_by.split(" ")[0]
            assert (inp.path in tracked or producer in scripts
                    or inp.produced_by.startswith("manual download")), (f.stem, inp)


def _code_literals(tree):
    """String constants inside function bodies, docstrings excluded."""
    docs = {id(n.body[0].value) for n in ast.walk(tree)
            if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body
            and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
    for func in (n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)):
        for node in ast.walk(func):
            if (isinstance(node, ast.Constant) and isinstance(node.value, str)
                    and id(node) not in docs):
                yield node.lineno, node.value


def test_no_function_names_a_path():
    with open(FIG_PATH, encoding="utf-8") as fh:
        tree = ast.parse(fh.read())
    bad = [(n, s) for n, s in _code_literals(tree) if s.startswith(("data/", "output/"))]
    assert not bad


def test_geography_only_through_core_geo():
    with open(FIG_PATH, encoding="utf-8") as fh:
        code = [ln.split("#", 1)[0] for ln in fh]
    bad = [(i + 1, ln.strip()) for i, ln in enumerate(code)
           if re.search(r"\.zfill\(|lpad\(|\.merge\(|\.str\[:", ln)]
    assert not bad


def test_geoid_padding():
    assert core_geo.geoid(1001, "county") == "01001"
    assert core_geo.geoid("6", "state") == "06"
    s = core_geo.geoids(pd.Series([1001020100, 6037101110]), "tract")
    assert s.tolist() == ["01001020100", "06037101110"]
    t = core_geo.geoids(pd.Series(["1001020100", None], dtype=object), "tract")
    assert t.iloc[0] == "01001020100" and pd.isna(t.iloc[1])


def test_parent_geoid():
    assert core_geo.parent_geoid("12086000100", "state") == "12"
    s = core_geo.parent_geoid(pd.Series(["12086000100", "06037101110"]), "county")
    assert s.tolist() == ["12086", "06037"]


def test_join_tracts():
    a = pd.DataFrame({"fips11": ["1", "2"], "x": [1, 2]})
    b = pd.DataFrame({"fips11": ["2", "3"], "y": [5, 6]})
    assert core_geo.join_tracts(a, b, on="fips11")["fips11"].tolist() == ["2"]
    left = core_geo.join_tracts(a, b, on="fips11", how="left")
    assert left["fips11"].tolist() == ["1", "2"] and np.isnan(left["y"].iloc[0])


def test_successor_rescue_keeps_the_highest_rank():
    rel = pd.DataFrame({"GEOID_TRACT_10": ["A", "B", "C"],
                        "GEOID_TRACT_20": ["X", "X", "Y"]})
    frame = pd.DataFrame({"GEOID_TRACT_10": ["A", "B"], "n": [3, 9], "med": [100.0, 200.0]})
    out = core_geo.successor_rescue(rel, frame, rank="n")
    assert dict(zip(out["GEOID_TRACT_20"], out["med"])) == {"X": 200.0}
