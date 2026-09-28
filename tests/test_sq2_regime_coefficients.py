"""
TEST_SQ2_REGIME_COEFFICIENTS.PY — the decomposition describes the fit 10 reported
================================================================================
PURPOSE
-------
10d_SQ2_regime_coefficients.py refits each cell at its tau_hat to recover the HC0
covariance, because 10_SQ2_threshold.py persists fitted values but not vcov. A
refit is a second estimation, and a second estimation is a chance to describe a
DIFFERENT model from the one the thesis reports — a different sample, a different
control set, a different design-matrix column order.

The tie-down is exact reproduction: 10d's `beta` row is the same contrast that
10's `regime_relationship()` reports as delta_beta, so on every one of the twelve
cells the four shared quantities must agree to ABS DIFF 0 — not to a tolerance.
Anything above zero means the refit is not the reported fit, and the whole file
is then describing something else.

WHAT ELSE IS PINNED
-------------------
* The caveat is on EVERY row of BOTH outputs. A decomposition of a post-selection
  fit read without it is read as an existence test, which is precisely the
  misreading this stage exists to prevent.
* The coefficient set per cell is exactly what `controls_for()` returns, plus
  alpha and beta. A control silently added or dropped would change the Wald df.
* Single-restriction Wald == z^2, the algebraic identity that would break first
  if the R matrix or the contrast were built wrong.
* 10d reaches no verdict: it neither imports nor names `assign_h3_verdict`, and
  writes no column a verdict could be read out of.

RUN
---
  conda run -n python_course python -m pytest tests/test_sq2_regime_coefficients.py -v
"""

from __future__ import annotations

import ast
import io
import json
import os
import sys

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
    if not os.path.exists(path):
        pytest.skip(f"{label} absent; run 10d_SQ2_regime_coefficients.py first")
    return pd.read_csv(path, float_precision="round_trip")


@pytest.fixture(scope="module")
def tr():
    return core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_regime_coef_test")


@pytest.fixture(scope="module")
def mod():
    return core_io.load_sibling("10d_SQ2_regime_coefficients.py", "_sq2_regime_coef_test")


@pytest.fixture(scope="module")
def summary() -> pd.DataFrame:
    return _read(SUMMARY_PATH, "threshold_h3_summary.csv")


@pytest.fixture(scope="module")
def coefs() -> pd.DataFrame:
    return _read(COEF_PATH, "threshold_h3_regime_coefficients.csv")


@pytest.fixture(scope="module")
def means() -> pd.DataFrame:
    return _read(MEANS_PATH, "threshold_h3_control_means.csv")


# =============================================================
# THE TIE-DOWN: the refit IS the reported fit
# =============================================================

class TestReproducesTheReportedFit:
    """Exact, not approximate. A tolerance here would hide a different model."""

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
        """10 reports its own n_below/n_above. The refit must land on the SAME
        split, not merely on a sample of the same total size."""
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
        """10d must not search a grid. Every tau it reports is the summary's."""
        merged = summary.merge(coefs, on=KEY, suffixes=("_s", "_c"))
        assert (merged["tau_hat_s"] - merged["tau_hat_c"]).abs().max() == 0.0


# =============================================================
# THE CAVEAT TRAVELS WITH THE NUMBERS
# =============================================================

class TestCaveat:

    def test_caveat_says_what_it_must(self, mod):
        c = mod.POST_SELECTION_CAVEAT.lower()
        for phrase in ("post-selection", "not an existence test", "tau_hat"):
            assert phrase in c, f"the caveat does not mention {phrase!r}: {c!r}"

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
        """With one control, W = z^2 exactly. This is the identity that breaks
        first if R, the contrast or the covariance block is assembled wrongly."""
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
        """The same means appear on the control rows of the coefficient table;
        two spellings of one number must not drift."""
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
    """Every NAME 10d actually references, from the AST.

    A raw text search cannot be used here: this stage's docstring names the very
    functions it must not call, in order to say that it does not call them. Only
    the parsed identifiers distinguish a call from a disclaimer.
    """
    tree = ast.parse(io.open(STAGE_PATH, encoding="utf-8").read())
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

    def test_estimates_no_threshold(self, identifiers):
        """No grid, no search, no bootstrap: tau_hat is READ."""
        for name in ("estimate_threshold", "build_threshold_grid",
                     "sup_lm_statistic", "bootstrap_existence_p"):
            assert name not in identifiers, (
                f"10d calls {name!r}: it must not re-estimate anything")

    def test_uses_10s_own_estimation_functions(self, identifiers):
        for name in ("fit_regime_ols", "hc0_vcov", "prepare_cell_sample",
                     "controls_for"):
            assert name in identifiers, (
                f"10d does not call tr.{name}: a re-implementation would describe "
                f"a fit that 10 never produced")

    def test_manifest_declares_exactly_the_two_tables(self):
        if not os.path.exists(MANIFEST_PATH):
            pytest.skip("manifest absent; run 10d first")
        man = json.load(io.open(MANIFEST_PATH, encoding="utf-8"))
        outs = [os.path.basename(str(p)) for p in man["outputs"]]
        assert sorted(outs) == ["threshold_h3_control_means.csv",
                                "threshold_h3_regime_coefficients.csv"]
        assert "environment" in man and "git" in man
        assert man["seed"] is None, "10d draws no randomness; the seed must be null"

    def test_manifest_carries_the_caveat(self, mod):
        if not os.path.exists(MANIFEST_PATH):
            pytest.skip("manifest absent; run 10d first")
        man = json.load(io.open(MANIFEST_PATH, encoding="utf-8"))
        assert man.get("caveat") == mod.POST_SELECTION_CAVEAT

    def test_importable_without_running(self, mod):
        """A __main__ guard, so tests and other stages can import it."""
        assert hasattr(mod, "main") and callable(mod.main)
        assert hasattr(mod, "POST_SELECTION_CAVEAT")
