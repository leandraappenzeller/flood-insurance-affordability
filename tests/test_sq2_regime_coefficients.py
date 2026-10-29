"""Tests that 10d's regime decomposition describes the fit 10 reported.

10d_SQ2_regime_coefficients.py refits each cell at its tau_hat to recover
the HC0 covariance, which 10_SQ2_threshold.py does not persist. A refit
could describe a different sample, control set or column order, so the
tests require 10d's beta row to reproduce 10's summary exactly (absolute
difference 0) on all twelve cells. They also pin the post-selection
caveat on every output row, the coefficient set from controls_for, the
Wald algebra, the control means, and that 10d reaches no verdict.

Notes
-----
Reads the tracked tables and manifest under output/tables/sq2/primary/,
skipped when absent, and parses 10d's source.
"""

from __future__ import annotations

import ast
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(REPO_ROOT, "src")
sys.path.insert(0, SRC_DIR)
sys.path.insert(0, REPO_ROOT)

import core_io  # noqa: E402

SQ2_TABLE_DIR = os.path.join(REPO_ROOT, "output", "tables", "sq2", "primary")
SUMMARY_PATH = os.path.join(SQ2_TABLE_DIR, "threshold_h3_summary.csv")
COEF_PATH = os.path.join(SQ2_TABLE_DIR, "threshold_h3_regime_coefficients.csv")
MEANS_PATH = os.path.join(SQ2_TABLE_DIR, "threshold_h3_control_means.csv")
MANIFEST_PATH = os.path.join(SQ2_TABLE_DIR, "sq2_regime_coefficients_manifest.json")
STAGE_PATH = os.path.join(SRC_DIR, "10d_SQ2_regime_coefficients.py")

KEY = ["threshold_variable", "outcome", "specification"]


def _read(path: str, label: str) -> pd.DataFrame:
    """Read a 10d output table, or skip the test when it is absent.

    Parameters
    ----------
    path : str
        Path of the CSV.
    label : str
        File name used in the skip message.

    Returns
    -------
    pandas.DataFrame
        The table, read with round-trip float precision.
    """
    if not os.path.exists(path):
        pytest.skip(f"{label} absent; run 10d_SQ2_regime_coefficients.py first")
    return pd.read_csv(path, float_precision="round_trip")


@pytest.fixture(scope="module")
def tr():
    """Load 10_SQ2_threshold.py once for the module.

    Returns
    -------
    module
        The loaded stage module.
    """
    return core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_regime_coef_test")


@pytest.fixture(scope="module")
def mod():
    """Load 10d_SQ2_regime_coefficients.py once for the module.

    Returns
    -------
    module
        The loaded stage module.
    """
    return core_io.load_sibling("10d_SQ2_regime_coefficients.py", "_sq2_regime_coef_test")


@pytest.fixture(scope="module")
def summary() -> pd.DataFrame:
    """Read threshold_h3_summary.csv, the summary 10 reports.

    Returns
    -------
    pandas.DataFrame
        The summary table.
    """
    return _read(SUMMARY_PATH, "threshold_h3_summary.csv")


@pytest.fixture(scope="module")
def coefs() -> pd.DataFrame:
    """Read threshold_h3_regime_coefficients.csv, written by 10d.

    Returns
    -------
    pandas.DataFrame
        The coefficient and joint-Wald table.
    """
    return _read(COEF_PATH, "threshold_h3_regime_coefficients.csv")


@pytest.fixture(scope="module")
def means() -> pd.DataFrame:
    """Read threshold_h3_control_means.csv, written by 10d.

    Returns
    -------
    pandas.DataFrame
        The control means per regime.
    """
    return _read(MEANS_PATH, "threshold_h3_control_means.csv")


# =============================================================
# THE TIE-DOWN: the refit IS the reported fit
# =============================================================

class TestReproducesTheReportedFit:
    """Exact, not approximate: a tolerance would hide a different model."""

    @pytest.mark.parametrize("summary_col,coef_col", [
        ("beta_below", "estimate_below"),
        ("beta_above", "estimate_above"),
        ("delta_beta", "difference"),
        ("delta_beta_se", "difference_se_hc0"),
    ])
    def test_beta_row_matches_summary_exactly(self, summary, coefs,
                                              summary_col, coef_col):
        beta = coefs[(coefs["row_kind"] == "coefficient")
                     & (coefs["coefficient"] == "beta")]
        merged = summary.merge(beta, on=KEY, suffixes=("_s", "_c"))
        assert len(merged) == len(summary), (
            f"{len(merged)} of {len(summary)} summary cells found a beta row; "
            f"the decomposition does not cover the reported cells")
        diff = (merged[summary_col] - merged[coef_col]).abs().max()
        assert diff == 0.0, (
            f"{summary_col} vs {coef_col} differs by {diff:.3e}. 10d's refit is "
            f"NOT the fit 10 reported, so its decomposition describes another model.")

    def test_regime_sizes_match_the_reported_split(self, summary, coefs):
        """Check that the refit lands on 10's split, not only its total size."""
        beta = coefs[(coefs["row_kind"] == "coefficient")
                     & (coefs["coefficient"] == "beta")]
        merged = summary.merge(beta, on=KEY, suffixes=("_s", "_c"))
        assert (merged["n_below_s"] == merged["n_below_c"]).all(), (
            "the refit puts a different number of tracts below tau_hat than 10 "
            "reported: it is not describing the reported fit")
        assert (merged["n_above_s"] == merged["n_above_c"]).all()
        total = merged["n_below_c"] + merged["n_above_c"]
        assert (total == merged["n_tracts"]).all(), (
            "regime sizes do not sum to the summary's n_tracts: the refit ran on "
            "a different estimation sample")

    def test_tau_hat_is_read_not_reestimated(self, summary, coefs):
        """Check that every tau 10d reports is the summary's, not a new search."""
        merged = summary.merge(coefs, on=KEY, suffixes=("_s", "_c"))
        assert (merged["tau_hat_s"] - merged["tau_hat_c"]).abs().max() == 0.0


# =============================================================
# THE CAVEAT TRAVELS WITH THE NUMBERS
# =============================================================

class TestCaveat:


    @pytest.mark.parametrize("which", ["coefs", "means"])
    def test_every_row_of_both_outputs_carries_it(self, mod, coefs, means, which):
        df = coefs if which == "coefs" else means
        assert "caveat" in df.columns, f"{which} has no caveat column"
        assert (df["caveat"] == mod.POST_SELECTION_CAVEAT).all(), (
            f"{int((df['caveat'] != mod.POST_SELECTION_CAVEAT).sum())} row(s) of "
            f"{which} carry no caveat or a different one")

    def test_no_row_is_empty_of_it(self, coefs, means):
        for df in (coefs, means):
            assert df["caveat"].notna().all()


# =============================================================
# THE COEFFICIENT SET IS THE SPECIFICATION'S, NOT AN ARBITRARY ONE
# =============================================================

class TestCoefficientSet:

    def test_matches_controls_for(self, tr, coefs):
        rows = coefs[coefs["row_kind"] == "coefficient"]
        for (var, out, spec), g in rows.groupby(KEY):
            expected = ["alpha", "beta"] + list(tr.controls_for(out, spec))
            got = list(g["coefficient"])
            assert got == expected, (
                f"{var}/{out}/{spec}: coefficients {got} != controls_for -> {expected}")

    def test_wald_dfs_match_the_blocks(self, tr, coefs):
        walds = coefs[coefs["row_kind"] == "joint_wald"]
        assert len(walds) == 12, f"expected 12 joint-Wald rows, got {len(walds)}"
        for _, r in walds.iterrows():
            n_ctl = len(tr.controls_for(r["outcome"], r["specification"]))
            assert int(r["wald_fiar_pair_df"]) == 2, (
                "the threshold-variable pair is always (alpha, beta): df must be 2")
            assert int(r["wald_controls_df"]) == n_ctl, (
                f"{r['outcome']}/{r['specification']}: control Wald df "
                f"{int(r['wald_controls_df'])} != {n_ctl} controls")
            assert int(r["n_controls"]) == n_ctl

    def test_bivariate_cells_have_no_control_wald(self, coefs):
        biv = coefs[(coefs["row_kind"] == "joint_wald")
                    & (coefs["specification"] == "bivariate")]
        assert len(biv) == 6
        assert biv["wald_controls_stat"].isna().all(), (
            "a bivariate cell reported a control Wald: there are no controls to test")
        assert (biv["wald_controls_df"] == 0).all()


# =============================================================
# THE ALGEBRA
# =============================================================

class TestWaldAlgebra:

    def test_single_restriction_wald_equals_z_squared(self, tr, coefs):
        """Check W = z^2 for one control.

        The identity breaks first if R, the contrast or the covariance block
        is assembled wrongly.
        """
        walds = coefs[(coefs["row_kind"] == "joint_wald")
                      & (coefs["wald_controls_df"] == 1)]
        assert len(walds) > 0, "no single-control cell to check the identity on"
        rows = coefs[coefs["row_kind"] == "coefficient"]
        for _, r in walds.iterrows():
            ctl = tr.controls_for(r["outcome"], r["specification"])[0]
            m = rows[(rows["threshold_variable"] == r["threshold_variable"])
                     & (rows["outcome"] == r["outcome"])
                     & (rows["specification"] == r["specification"])
                     & (rows["coefficient"] == ctl)]
            assert len(m) == 1
            z = float(m["difference_z"].iloc[0])
            assert float(r["wald_controls_stat"]) == pytest.approx(z ** 2, rel=1e-10)

    def test_p_values_are_two_sided_and_consistent(self, coefs):
        from scipy import stats
        rows = coefs[coefs["row_kind"] == "coefficient"].dropna(
            subset=["difference_z", "difference_p_two_sided"])
        expected = 2.0 * stats.norm.sf(rows["difference_z"].abs())
        assert np.allclose(rows["difference_p_two_sided"], expected, rtol=1e-10)

    def test_difference_is_above_minus_below(self, coefs):
        rows = coefs[coefs["row_kind"] == "coefficient"]
        d = rows["estimate_above"] - rows["estimate_below"] - rows["difference"]
        assert d.abs().max() < 1e-12

    def test_standard_errors_are_positive(self, coefs):
        rows = coefs[coefs["row_kind"] == "coefficient"]
        assert (rows["difference_se_hc0"] > 0).all()

    def test_wald_statistics_are_nonnegative(self, coefs):
        walds = coefs[coefs["row_kind"] == "joint_wald"]
        for col in ("wald_fiar_pair_stat", "wald_controls_stat"):
            v = walds[col].dropna()
            assert (v >= 0).all(), f"{col} has a negative value: not a quadratic form"


# =============================================================
# CONTROL MEANS
# =============================================================

class TestControlMeans:

    def test_one_row_per_control_per_controlled_cell(self, tr, means, summary):
        expected = sum(len(tr.controls_for(r["outcome"], r["specification"]))
                       for _, r in summary.iterrows())
        assert len(means) == expected

    def test_shares_are_in_the_unit_interval(self, means):
        for col in ("x_bar_below", "x_bar_above", "x_bar_pooled"):
            v = means[col]
            assert ((v >= 0) & (v <= 1)).all(), (
                f"{col} leaves [0, 1]; these are population shares")

    def test_pooled_mean_is_the_regime_weighted_average(self, means):
        n = means["n_below"] + means["n_above"]
        pooled = (means["n_below"] * means["x_bar_below"]
                  + means["n_above"] * means["x_bar_above"]) / n
        assert np.allclose(pooled, means["x_bar_pooled"], rtol=1e-12)

    def test_control_means_agree_with_the_coefficient_table(self, means, coefs):
        """Check that the means equal those on the coefficient table's rows."""
        rows = coefs[(coefs["row_kind"] == "coefficient")
                     & (~coefs["coefficient"].isin(["alpha", "beta"]))]
        m = means.merge(rows, left_on=KEY + ["control"],
                        right_on=KEY + ["coefficient"], suffixes=("_m", "_c"))
        assert len(m) == len(means)
        assert (m["x_bar_below"] - m["mean_below"]).abs().max() == 0.0
        assert (m["x_bar_above"] - m["mean_above"]).abs().max() == 0.0


# =============================================================
# THE STAGE REACHES NO VERDICT AND RE-IMPLEMENTS NOTHING
# =============================================================

@pytest.fixture(scope="module")
def identifiers() -> set:
    """Collect every name 10d references, from its AST.

    Returns
    -------
    set
        The ast.Name ids and ast.Attribute attrs of the stage source.

    Notes
    -----
    A text search would not work: 10d's docstring names the functions it
    must not call, to say that it does not call them.
    """
    tree = ast.parse(Path(STAGE_PATH).read_text(encoding="utf-8"))
    out: set = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Name):
            out.add(node.id)
        elif isinstance(node, ast.Attribute):
            out.add(node.attr)
    return out


class TestScopeOfTheStage:

    def test_never_touches_the_verdict(self, identifiers, coefs):
        assert "assign_h3_verdict" not in identifiers, (
            "10d names assign_h3_verdict: a descriptive decomposition must not "
            "feed the H3 verdict, which D-C fixed as an intersection-union test")
        forbidden = [c for c in coefs.columns if "verdict" in c.lower()
                     or "supported" in c.lower()]
        assert not forbidden, f"verdict-like columns in the output: {forbidden}"


    def test_manifest_declares_exactly_the_two_tables(self):
        if not os.path.exists(MANIFEST_PATH):
            pytest.skip("manifest absent; run 10d first")
        man = json.loads(Path(MANIFEST_PATH).read_text(encoding="utf-8"))
        outs = [os.path.basename(str(p)) for p in man["outputs"]]
        assert sorted(outs) == ["threshold_h3_control_means.csv",
                                "threshold_h3_regime_coefficients.csv"]
        assert "environment" in man and "git" in man
        assert man["seed"] is None, "10d draws no randomness; the seed must be null"

    def test_manifest_carries_the_caveat(self, mod):
        if not os.path.exists(MANIFEST_PATH):
            pytest.skip("manifest absent; run 10d first")
        man = json.loads(Path(MANIFEST_PATH).read_text(encoding="utf-8"))
        assert man.get("caveat") == mod.POST_SELECTION_CAVEAT

    def test_importable_without_running(self, mod):
        """Check that the imported stage exposes main and the caveat."""
        assert hasattr(mod, "main") and callable(mod.main)
        assert hasattr(mod, "POST_SELECTION_CAVEAT")
