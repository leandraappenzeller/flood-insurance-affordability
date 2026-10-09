"""test_figures_premium_income.py - 13's premium-and-income figure

COVERS    13_figures.draw_premium_and_income; core_io.load_cpi_u;
          core_stats.deflate_to; sq1_core
PINS      monkeypatched: _save
FIXTURES  fig
DATA      synthetic only
REGISTER  CL-4.11; D3.3

premium_and_income_2016_2024 (13_figures, D3.3 item 3): the REAL-only figure
of the median premium and the median income ACROSS POLICIES, on synthetic
inputs. Checks the behaviour the author ruled on, not the pixels: both y-axes
start at 0, the premium points are table 05's policy-level median (never the
policy-weighted mean of tract medians), the income is the policy-weighted
median of the tract medians, and a 2016 benchmark row that disagrees with
sq1_core stops the figure."""

import importlib.util
import os
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
sys.path[:0] = [SRC, ROOT]

import core_io  # noqa: E402
import core_stats  # noqa: E402
import sq1_core  # noqa: E402


@pytest.fixture(scope="module")
def fig():
    """13_figures.py, loaded once for the module."""
    spec = importlib.util.spec_from_file_location(
        "figures_premium_income_probe", os.path.join(SRC, "13_figures.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _inputs(tmp_path, fig, real_2016=None):
    years = list(fig.YEARS)
    y16, yr1 = sq1_core.CBO_BENCHMARK_YEAR, years[-1]
    cpi = core_io.load_cpi_u(fig.BASE_DIR, required_years=[y16, *years])
    nom16 = float(sq1_core.CBO_PREMIUM_PRIMARY_SF_NONCONDO)
    bench = pd.DataFrame([{
        "cbo_premium_benchmark_usd": nom16,
        "cbo_premium_benchmark_real_usd": (core_stats.deflate_to(nom16, y16, yr1, cpi)
                                           if real_2016 is None else real_2016),
        "premium_deflator_series_id": "CUUR0000SA0"}])
    bench.to_csv(tmp_path / "bench.csv", index=False)
    nominal = {years[0]: 700.0, yr1: 800.0}
    pd.DataFrame([{
        "year": y, "policy_level_median_premium_nominal": nominal[y],
        "policy_level_median_premium_real":
            core_stats.deflate_to(nominal[y], y, yr1, cpi),
        # a DIFFERENT statistic, planted to prove the figure does not read it
        "policy_weighted_mean_of_tract_median_premiums": 5_000.0,
        "real_terms_reference_year": yr1} for y in years]
    ).to_csv(tmp_path / "context.csv", index=False)
    out = {"benchmark": str(tmp_path / "bench.csv"),
           "context": str(tmp_path / "context.csv")}
    for y in years:
        # three tracts; policy weights 1 / 5 / 1 put the median policy in the
        # middle tract, whose income (60,000) differs from every mean
        pd.DataFrame({"n_policies": [1, 5, 1], "median_premium": [600.0, 700.0, 900.0],
                      "median_hh_income": [10_000.0, 60_000.0, 500_000.0]}
                     ).to_parquet(tmp_path / f"fiar_{y}.parquet", index=False)
        out[f"fiar_{y}"] = str(tmp_path / f"fiar_{y}.parquet")
    return out, cpi, nominal


def _draw(fig, monkeypatch, inputs, tmp_path):
    saved = {}

    def keep(figure, out_path, tight=True):
        saved["fig"] = figure

    monkeypatch.setattr(fig, "_save", keep)
    fig.draw_premium_and_income(inputs, str(tmp_path / "out.png"))
    return saved["fig"]


def test_both_axes_start_at_zero(fig, monkeypatch, tmp_path):
    inputs, _, _ = _inputs(tmp_path, fig)
    f = _draw(fig, monkeypatch, inputs, tmp_path)
    assert [ax.get_ylim()[0] for ax in f.axes] == [0.0, 0.0]


def test_the_policy_level_median_is_the_one_drawn(fig, monkeypatch, tmp_path):
    inputs, cpi, nominal = _inputs(tmp_path, fig)
    f = _draw(fig, monkeypatch, inputs, tmp_path)
    years = list(fig.YEARS)
    y16, yr1 = sq1_core.CBO_BENCHMARK_YEAR, years[-1]
    ys = np.concatenate([ln.get_ydata() for ln in f.axes[0].lines])
    expected = {core_stats.deflate_to(nominal[y], y, yr1, cpi) for y in years}
    assert all(np.isclose(ys, e).any() for e in expected)
    assert np.isclose(ys, core_stats.deflate_to(450.0, y16, yr1, cpi)).any()
    assert not np.isclose(ys, 5_000.0).any()


def test_income_is_the_policy_weighted_median(fig, monkeypatch, tmp_path):
    inputs, cpi, _ = _inputs(tmp_path, fig)
    f = _draw(fig, monkeypatch, inputs, tmp_path)
    years = list(fig.YEARS)
    ys = np.concatenate([ln.get_ydata() for ln in f.axes[1].lines])
    for y in years:
        assert np.isclose(ys, core_stats.deflate_to(60_000.0, y, years[-1], cpi)).any()
    assert len(f.axes[1].lines[0].get_xdata()) == len(years)   # no CBO income point


def test_a_mismatched_2016_benchmark_stops_the_figure(fig, monkeypatch, tmp_path):
    inputs, _, _ = _inputs(tmp_path, fig, real_2016=1.0)
    with pytest.raises(ValueError, match="real 2016 premium"):
        _draw(fig, monkeypatch, inputs, tmp_path)


def test_cbo_2016_income_is_drawn_unconnected(fig, monkeypatch, tmp_path):
    """CL-4.11 item 2: CBO's 2016 income, deflated, as its own point at 2016,
    and no line object joins 2016 to this project's 2023 point."""
    inputs, cpi, _ = _inputs(tmp_path, fig)
    f = _draw(fig, monkeypatch, inputs, tmp_path)
    y16 = sq1_core.CBO_BENCHMARK_YEAR
    yr1 = list(fig.YEARS)[-1]
    expected = core_stats.deflate_to(float(sq1_core.CBO_INCOME_NFIP_WEIGHTED),
                                     y16, yr1, cpi)
    lines = f.axes[1].lines
    marker = [ln for ln in lines if list(ln.get_xdata()) == [y16]]
    assert len(marker) == 1 and np.isclose(marker[0].get_ydata()[0], expected)
    assert marker[0].get_linestyle() == "None"
    assert not any(y16 in list(ln.get_xdata()) and min(fig.YEARS) in list(ln.get_xdata())
                   for ln in lines)
