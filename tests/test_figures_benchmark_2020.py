"""Tests for the figure that sets the 2020 FIAR ECDF beside the 2024 one.

13_figures.draw_benchmark_2020_vs_2024 draws the pre-registered
statistic, the equal-tract FIAR_median ECDF of each year. The tests check
that it reads every printed number from a table: the P50 values, their
intervals and the tract counts from 09f's table 05, the CBO line from
09f's table 03 (checked against 09's), and the excluded-tract count from
table 04. They also check that it refuses to draw when the ECDF median and
the table disagree by more than 0.005 pp, and that it prints no difference
between the years.

Notes
-----
Synthetic tract files and tables written to tmp_path; `_save` is
monkeypatched to capture the figure.
"""
import importlib.util
import os
import re
import sys

import matplotlib
import pandas as pd
import pytest

matplotlib.use("Agg")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
sys.path[:0] = [SRC, ROOT]


@pytest.fixture(scope="module")
def fig():
    """Load 13_figures.py once for the module and apply its style.

    Returns
    -------
    module
        The loaded 13_figures module.
    """
    spec = importlib.util.spec_from_file_location(
        "figures_benchmark_2020_probe", os.path.join(SRC, "13_figures.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module._apply_style()
    return module


def _write_inputs(base, est20=0.0123, est24=0.0111, cbo20=0.008, cbo24=0.008):
    """Write five tracts per year whose ECDF median is the table's P50.

    Parameters
    ----------
    base : str
        Directory to write the files into.
    est20 : float, default 0.0123
        Equal-tract P50 for 2020, also the middle tract's FIAR_median.
    est24 : float, default 0.0111
        Equal-tract P50 for 2024, also the middle tract's FIAR_median.
    cbo20 : float, default 0.008
        CBO benchmark value in the 2020 benchmark table.
    cbo24 : float, default 0.008
        CBO benchmark value in the 2024 benchmark table.

    Returns
    -------
    dict
        Path of each written file, keyed by the input name that
        draw_benchmark_2020_vs_2024 expects.
    """
    p = {k: os.path.join(base, f"{k}.{'parquet' if k.startswith('fiar') else 'csv'}")
         for k in ("fiar_2020", "fiar_2024", "comparison", "bench_2020", "bench_2024",
                   "attrition")}
    pd.DataFrame({"FIAR_median": [0.010, 0.012, est20, 0.013, 0.015]}).to_parquet(p["fiar_2020"])
    pd.DataFrame({"FIAR_median": [0.009, 0.0105, est24, 0.0120, 0.020]}).to_parquet(p["fiar_2024"])
    pd.DataFrame({"fiar_definition": ["FIAR_median"] * 2,
                  "weighting": ["equal_tract", "policy_count"], "statistic": ["P50", "P50"],
                  "estimate_2020": [est20, 0.5], "ci_low_2020": [0.0110, 0.4],
                  "ci_high_2020": [0.0140, 0.6], "estimate_2024": [est24, 0.5],
                  "ci_low_2024": [0.0101, 0.4], "ci_high_2024": [0.0119, 0.6],
                  "n_tracts_2020": [5, 5], "n_tracts_2024": [5, 5]}).to_csv(p["comparison"],
                                                                          index=False)
    pd.DataFrame({"benchmark_id": ["CBO"], "benchmark_value": [cbo20]}).to_csv(
        p["bench_2020"], index=False)
    pd.DataFrame({"benchmark_id": ["CBO"], "benchmark_value": [cbo24]}).to_csv(
        p["bench_2024"], index=False)
    pd.DataFrame({"section": ["tracts", "match outcome", "match outcome"],
                  "description": ["final", "vintage_requires_allocation", "suppressed"],
                  "tracts": [5, 1234, 7]}).to_csv(p["attrition"], index=False)
    return p


def _texts(fig, inputs, monkeypatch, tmp_path, legend_only=False):
    """Draw the figure with saving captured and return its texts.

    Parameters
    ----------
    fig : module
        The loaded 13_figures module.
    inputs : dict
        Input paths from `_write_inputs`.
    monkeypatch : pytest.MonkeyPatch
        Fixture used to replace the module's `_save`.
    tmp_path : pathlib.Path
        Directory for the (unwritten) output path.
    legend_only : bool, default False
        Return only the legend texts of the first axes.

    Returns
    -------
    list of str
        Every text object of the figure, or the legend texts.
    """
    captured = []
    monkeypatch.setattr(fig, "_save", lambda f, out, tight=True: captured.append(f))
    fig.draw_benchmark_2020_vs_2024(inputs, str(tmp_path / "x.png"))
    f = captured[0]
    if legend_only:
        out = [t.get_text() for t in f.axes[0].get_legend().get_texts()]
    else:
        out = [t.get_text() for t in f.findobj(matplotlib.text.Text)]
    matplotlib.pyplot.close(f)
    return out


def test_every_printed_number_comes_from_a_table(fig, tmp_path, monkeypatch, capsys):
    inputs = _write_inputs(str(tmp_path))
    legend = _texts(fig, inputs, monkeypatch, tmp_path, legend_only=True)
    assert legend == ["CBO 2017 benchmark (0.80 %)",
                      "2020 (5 tracts): median 1.23 % [1.10, 1.40]",
                      "2024 (5 tracts): median 1.11 % [1.01, 1.19]"]
    capsys.readouterr()
    joined = "\n".join(_texts(fig, inputs, monkeypatch, tmp_path))
    # Thesis convention: no title and no note in the figure; the note is
    # printed for the caption.
    assert "Equal-tract" not in joined and "allocation" not in joined
    printed = " ".join(capsys.readouterr().out.split())
    assert "2020: 1,234 tracts needing a 2010-to-2020 allocation" in printed


def test_no_difference_between_the_years_is_printed(fig, tmp_path, monkeypatch):
    joined = "\n".join(_texts(fig, _write_inputs(str(tmp_path)), monkeypatch, tmp_path))
    assert not re.search(r"\bpp\b|[+−-]\s?\d+\.\d+\s?(%|pp)", joined), joined


def test_an_ecdf_median_off_the_table_refuses_to_draw(fig, tmp_path, monkeypatch):
    inputs = _write_inputs(str(tmp_path))
    pd.DataFrame({"FIAR_median": [0.010, 0.012, 0.0125, 0.013, 0.015]}).to_parquet(
        inputs["fiar_2020"])
    monkeypatch.setattr(fig, "_save", lambda *a, **k: None)
    with pytest.raises(AssertionError, match="2020 ECDF median"):
        fig.draw_benchmark_2020_vs_2024(inputs, str(tmp_path / "x.png"))


def test_a_cbo_value_unlike_09s_refuses_to_draw(fig, tmp_path, monkeypatch):
    inputs = _write_inputs(str(tmp_path), cbo20=0.009)
    monkeypatch.setattr(fig, "_save", lambda *a, **k: None)
    with pytest.raises(AssertionError, match="CBO 2017 benchmark"):
        fig.draw_benchmark_2020_vs_2024(inputs, str(tmp_path / "x.png"))


def test_2020_has_its_own_okabe_ito_colour(fig):
    assert fig.YEAR_COLORS[2020] == "#CC79A7"
    others = {fig.YEAR_COLORS[y] for y in (2023, 2024, 2025)}
    assert fig.YEAR_COLORS[2020] not in others
    assert fig.year_color(2020) == "#CC79A7"


def test_two_renders_are_byte_identical(fig, tmp_path):
    inputs = _write_inputs(str(tmp_path))
    a, b = tmp_path / "a.png", tmp_path / "b.png"
    fig.draw_benchmark_2020_vs_2024(inputs, str(a))
    fig.draw_benchmark_2020_vs_2024(inputs, str(b))
    assert a.read_bytes() == b.read_bytes()
