"""Tests for the figure registry of 13_figures.py and the core_geo key helpers.

The tests check that every registered figure has unique stems and
declared inputs, that no function of 13_figures spells a path or joins
geography outside core_geo, and that the core_geo helpers pad, join and
rescue keys correctly.

Notes
-----
Runs git ls-files (skipped without git) and reads tracked output/ tables;
the raw-relationship figure test uses synthetic panels.
"""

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
    """Load 13_figures.py once for the module.

    Returns
    -------
    module
        The loaded 13_figures module.
    """
    spec = importlib.util.spec_from_file_location("figures_registry_probe", FIG_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_stems_unique_and_groups_allowed(fig):
    stems = [f.stem for f in fig.FIGURES]
    assert len(stems) == len(set(stems))
    assert fig.GROUPS == ("sq1", "sq2", "data")
    for f in fig.FIGURES:
        assert f.group in fig.GROUPS, f.stem
        assert f.output == f"output/figures/{f.group}/{f.stem}.png"


def test_the_2020_benchmark_figure_is_registered(fig):
    """The 2020 benchmark figure has group sq1, its PNG and its six inputs.

    The inputs are the two tract files (equal-tract FIAR_median) and 09f's
    tables 03, 04 and 05 beside 09's table 03.
    """
    f = next(x for x in fig.FIGURES if x.stem == "fiar_benchmark_2020_vs_2024")
    assert f.group == "sq1"
    assert f.output == "output/figures/sq1/fiar_benchmark_2020_vs_2024.png"
    assert {k: i.path for k, i in f.inputs.items()} == {
        "fiar_2020": "data/processed/sq1_benchmark_fiar_tract_2020.parquet",
        "fiar_2024": "data/processed/fiar_tract_B19013_2024.parquet",
        "comparison": "output/tables/sq1/benchmark_2020/sq1_benchmark_05_comparison_2020_2024.csv",
        "bench_2020": "output/tables/sq1/benchmark_2020/"
                      "sq1_benchmark_03_benchmark_comparison_2020.csv",
        "bench_2024": "output/tables/sq1/primary/03_benchmark_comparison_2024.csv",
        "attrition": "output/tables/sq1/benchmark_2020/sq1_benchmark_04_attrition_2020.csv"}
    assert f.inputs["fiar_2020"].produced_by == "09f_SQ1_benchmark_2020.py"
    assert f.inputs["fiar_2020"].columns == ("FIAR_median",)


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
    """Yield the string constants inside function bodies, except docstrings.

    Parameters
    ----------
    tree : ast.Module
        The parsed source.

    Yields
    ------
    tuple of (int, str)
        Line number and value of each constant.
    """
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
    assert dict(zip(out["GEOID_TRACT_20"], out["med"], strict=True)) == {"X": 200.0}



def test_raw_relationship_draws_bins_clipping_and_tau(fig, tmp_path):
    """The raw-relationship figure draws bins, clipping counts and tau_hat.

    On synthetic per-cell panels, sq2_raw_by_fiar draws 20 bins, counts the
    points outside the 1st-99th percentile of y, draws the tau_hat line at
    the summary's value and shades the HLS hull only where the HLS set does
    not cover the full support.
    """
    rng = np.random.default_rng(7)
    n = 800
    uid = [f"u{i:04d}" for i in range(n)]
    x = rng.uniform(0.002, 0.05, n)
    inputs = {}
    ys = {}
    for o in fig._SQ2T_OUTCOMES:
        y = 0.5 * x + rng.normal(0.0, 0.02, n)
        y[:5] = 3.0                                   # far outliers
        ys[o] = y
        path = tmp_path / f"threshold_h3_panel_{o}_FIAR_bivariate.parquet"
        pd.DataFrame({"unit_id": uid, "fiar": x, "outcome_value": y,
                      "threshold_variable": "FIAR"}).to_parquet(path, index=False)
        inputs[f"panel_{o}"] = str(path)
    summary = pd.DataFrame([
        {"outcome": o, "threshold_variable": "FIAR", "specification": "bivariate",
         "sample_definition": f"{o} sample rule; more text", "tau_hat": 0.02,
         "tau_ci_low": 0.01, "tau_ci_high": 0.03,
         "tau_ci_covers_full_support": o == "CER",
         "tau_ci_n_components": 1 if o == "CER" else 4}
        for o in fig._SQ2T_OUTCOMES])
    inputs["summary"] = str(tmp_path / "summary.csv")
    summary.to_csv(inputs["summary"], index=False)
    hls = pd.DataFrame([
        {"threshold_variable": "FIAR", "outcome": o, "specification": "bivariate",
         "hls_set_low": 0.01, "hls_set_high": 0.03,
         "hls_n_components": 1 if o == "CER" else 4, "hls_full_support": o == "CER"}
        for o in fig._SQ2T_OUTCOMES])
    inputs["hls_set"] = str(tmp_path / "hls_set.csv")
    hls.to_csv(inputs["hls_set"], index=False)
    inputs["units"] = str(tmp_path / "units.parquet")
    pd.DataFrame({"unit_id": uid, "county": [f"c{i % 40:02d}" for i in range(n)],
                  "is_merged": [i % 10 == 0 for i in range(n)]}).to_parquet(
        inputs["units"], index=False)

    out = tmp_path / "sq2_raw_by_fiar.png"
    drawn = fig.draw_raw_relationship(inputs, str(out), variable="FIAR")
    assert out.exists()
    for o in fig._SQ2T_OUTCOMES:
        d = drawn[o]
        assert len(d["bins"]) == fig.RAW_N_BINS
        assert d["bins"]["se"].notna().all()
        y = 100.0 * ys[o]
        lo, hi = np.percentile(y, [1, 99])
        assert d["n_outside"] == int(((y < lo) | (y > hi)).sum()) >= 5
        assert d["tau_line_x"] == pytest.approx(2.0)
        assert (d["band"] is None) == (o == "CER")
        if o != "CER":
            assert d["band"] == pytest.approx((1.0, 3.0))
            assert d["n_components"] == 4
        assert d["n_merged"] == 80
        assert d["sample"] == f"{o} sample rule"


def test_cluster_mean_ci_is_cr1_and_needs_two_counties(fig):
    mean, se, g = fig.cluster_mean_ci([1.0, 2.0, 3.0], ["a", "a", "a"])
    assert (mean, g) == (2.0, 1) and np.isnan(se)
    y, c = np.array([1.0, 2.0, 4.0, 5.0]), ["a", "a", "b", "b"]
    mean, se, g = fig.cluster_mean_ci(y, c)
    sums = np.array([(1 - 3) + (2 - 3), (4 - 3) + (5 - 3)])
    assert se == pytest.approx(np.sqrt(2 / 1) * np.sqrt((sums ** 2).sum()) / 4)
