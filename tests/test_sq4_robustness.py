"""
tests/test_sq4_robustness.py — unit tests for 12b_SQ4_robustness.py
====================================================================
Covers the W6 diagnostic battery (family A: the 12/12b Phase-4 models).

Every expected value is derivable independently of the code under test: the
RESET and Breusch-Pagan fixtures are generated from a KNOWN data-generating
process with a fixed seed, so "rejects here, does not reject there" is a
property of the statistic and not of this implementation.

The module under test has a numeric filename, so it is loaded by path via
importlib — the convention tests/test_dynamic_indicators.py established.
"""

from __future__ import annotations

import importlib.util
import os
import sys

import numpy as np
import pandas as pd
import pytest

_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)
_spec = importlib.util.spec_from_file_location(
    "sq4_robustness", os.path.join(_SRC, "12b_SQ4_robustness.py"))
assert _spec is not None and _spec.loader is not None
rb = importlib.util.module_from_spec(_spec)
sys.modules["sq4_robustness"] = rb
_spec.loader.exec_module(rb)


# =============================================================
# RESET (Ramsey 1969)
# =============================================================

class TestResetTest:
    """RESET must see an omitted nonlinearity and must not invent one."""

    def _design(self, n: int, seed: int):
        rng = np.random.default_rng(seed)
        x = rng.normal(size=n)
        X = np.column_stack([np.ones(n), x])
        return rng, x, X

    def test_rejects_when_a_quadratic_is_omitted(self) -> None:
        """y is genuinely quadratic in x but fitted linearly -> RESET must reject."""
        rng, x, X = self._design(4_000, seed=11)
        y = 1.0 + 2.0 * x + 1.5 * x ** 2 + rng.normal(scale=0.5, size=len(x))
        fitted = X @ np.linalg.lstsq(X, y, rcond=None)[0]
        out = rb.reset_test(y, X, fitted)
        assert out["reset_p"] < 1e-6
        assert out["reset_df1"] == len(rb.RESET_POWERS)

    def test_does_not_reject_a_correctly_specified_linear_model(self) -> None:
        rng, x, X = self._design(4_000, seed=12)
        y = 1.0 + 2.0 * x + rng.normal(scale=0.5, size=len(x))
        fitted = X @ np.linalg.lstsq(X, y, rcond=None)[0]
        assert rb.reset_test(y, X, fitted)["reset_p"] > 0.05

    def test_does_not_reject_when_the_quadratic_is_in_the_design(self) -> None:
        """Same DGP as the rejecting case, but the model is now correct."""
        rng, x, _ = self._design(4_000, seed=11)
        y = 1.0 + 2.0 * x + 1.5 * x ** 2 + rng.normal(scale=0.5, size=len(x))
        X2 = np.column_stack([np.ones(len(x)), x, x ** 2])
        fitted = X2 @ np.linalg.lstsq(X2, y, rcond=None)[0]
        assert rb.reset_test(y, X2, fitted)["reset_p"] > 0.05

    def test_is_invariant_to_rescaling_the_fitted_values(self) -> None:
        """The internal SD-rescaling is numerical only: powers of c*yhat span the
        same column space, so the F statistic must not move."""
        rng, x, X = self._design(2_000, seed=13)
        y = 1.0 + 2.0 * x + 0.4 * x ** 2 + rng.normal(scale=0.5, size=len(x))
        fitted = X @ np.linalg.lstsq(X, y, rcond=None)[0]
        a = rb.reset_test(y, X, fitted)["reset_F"]
        b = rb.reset_test(y, X, fitted * 1000.0)["reset_F"]
        assert a == pytest.approx(b, rel=1e-6)

    def test_reports_the_variance_estimator_it_used(self) -> None:
        assert "classical F" in rb.RESET_LABEL
        assert "cluster" in rb.RESET_LABEL


# =============================================================
# Breusch-Pagan (1979), Koenker-studentised
# =============================================================

class TestBreuschPagan:

    def _xy(self, n: int, seed: int, hetero: bool):
        rng = np.random.default_rng(seed)
        x = rng.normal(size=n)
        X = np.column_stack([np.ones(n), x])
        scale = np.exp(0.8 * x) if hetero else np.ones(n)
        y = 1.0 + 2.0 * x + rng.normal(scale=scale, size=n)
        resid = y - X @ np.linalg.lstsq(X, y, rcond=None)[0]
        return resid, X

    def test_rejects_under_heteroskedasticity(self) -> None:
        resid, X = self._xy(5_000, seed=21, hetero=True)
        assert rb.breusch_pagan(resid, X)["bp_p"] < 1e-6

    def test_does_not_reject_under_homoskedasticity(self) -> None:
        resid, X = self._xy(5_000, seed=22, hetero=False)
        assert rb.breusch_pagan(resid, X)["bp_p"] > 0.05

    def test_degrees_of_freedom_are_k_minus_one(self) -> None:
        resid, X = self._xy(1_000, seed=23, hetero=True)
        assert rb.breusch_pagan(resid, X)["bp_df"] == X.shape[1] - 1

    def test_is_labelled_informational_because_inference_is_robust(self) -> None:
        assert "informational" in rb.BP_LABEL
        assert "cluster-robust" in rb.BP_LABEL
        assert "no normality assumption" in rb.BP_LABEL


# =============================================================
# Influence arrays
# =============================================================

class TestInfluenceArrays:

    def _fit(self, n=500, k=4, seed=31):
        rng = np.random.default_rng(seed)
        X = np.column_stack([np.ones(n), rng.normal(size=(n, k - 1))])
        y = X @ np.arange(1.0, k + 1.0) + rng.normal(size=n)
        return y, X

    def test_leverage_sums_to_the_number_of_parameters(self) -> None:
        """sum_i h_i = trace(H) = k — an identity, independent of the data."""
        y, X = self._fit()
        inf = rb._influence_arrays(y, X)
        assert inf["leverage"].sum() == pytest.approx(X.shape[1], rel=1e-9)

    def test_leverage_is_between_zero_and_one(self) -> None:
        y, X = self._fit()
        lev = rb._influence_arrays(y, X)["leverage"]
        assert lev.min() >= 0.0 and lev.max() <= 1.0

    def test_studentised_residuals_have_mean_about_zero(self) -> None:
        y, X = self._fit(n=4_000, seed=32)
        sr = rb._influence_arrays(y, X)["std_resid"]
        assert abs(float(sr.mean())) < 0.01

    def test_residuals_are_orthogonal_to_the_design(self) -> None:
        y, X = self._fit()
        resid = rb._influence_arrays(y, X)["resid"]
        assert np.abs(X.T @ resid).max() < 1e-8

    def test_a_planted_outlier_dominates_cooks_distance(self) -> None:
        y, X = self._fit(n=300, seed=33)
        y[7] += 50.0
        cooks = rb._influence_arrays(y, X)["cooks_d"]
        assert int(np.argmax(cooks)) == 7


# =============================================================
# Battery assembly
# =============================================================

def _synthetic_designs(sizes=(120, 80), seed=41) -> list[dict]:
    rng = np.random.default_rng(seed)
    out = []
    for i, n in enumerate(sizes):
        pov = rng.normal(size=n)
        z = rng.normal(size=n)
        X = np.column_stack([np.ones(n), pov, z])
        y = X @ np.array([1.0, 2.0, -1.0]) + rng.normal(size=n)
        fips = np.array([f"{i:02d}{j:09d}" for j in range(n)])
        out.append({
            "model_id": f"M{i}", "family": "test", "label": f"synthetic {i}",
            "y": y, "X": X, "names": ["const", "poverty_pct", "z"],
            "county": fips.astype(str), "fips": fips,
            "vif_targets": ["poverty_pct", "z"],
        })
    return out


class TestBatteryAssembly:

    def test_every_model_id_is_exported_with_row_count_equal_to_n(self) -> None:
        designs = _synthetic_designs()
        res = rb.assemble_battery(designs)
        counts = res["per_obs"].groupby("model_id").size()
        for _, r in res["battery"].iterrows():
            assert int(counts[r["model_id"]]) == int(r["n"]), r["model_id"]

    def test_every_design_produces_exactly_one_summary_row(self) -> None:
        designs = _synthetic_designs(sizes=(50, 60, 70))
        res = rb.assemble_battery(designs)
        assert len(res["battery"]) == 3
        assert list(res["battery"]["model_id"]) == ["M0", "M1", "M2"]

    def test_studentised_residuals_average_about_zero_per_model(self) -> None:
        res = rb.assemble_battery(_synthetic_designs(sizes=(2_000, 2_000)))
        for mid, part in res["per_obs"].groupby("model_id"):
            assert abs(float(part["std_resid"].mean())) < 0.05, mid

    def test_the_export_carries_every_column_the_figures_need(self) -> None:
        res = rb.assemble_battery(_synthetic_designs())
        for col in ("model_id", "fitted", "resid", "std_resid", "leverage",
                    "cooks_d", "poverty_partial_resid"):
            assert col in res["per_obs"].columns, col

    def test_partial_residual_is_nan_when_poverty_is_not_in_the_design(self) -> None:
        d = _synthetic_designs(sizes=(60,))
        d[0]["names"] = ["const", "other", "z"]
        d[0]["vif_targets"] = ["other", "z"]
        res = rb.assemble_battery(d)
        assert res["per_obs"]["poverty_partial_resid"].isna().all()

    def test_vif_is_reported_per_predictor_and_per_model(self) -> None:
        res = rb.assemble_battery(_synthetic_designs())
        assert set(res["vif"]["predictor"]) == {"poverty_pct", "z"}
        assert set(res["vif"]["model_id"]) == {"M0", "M1"}
        # orthogonal-ish synthetic regressors -> VIF near 1
        assert res["vif"]["vif"].max() < 1.5

    def test_float32_guard_is_off_below_the_row_limit(self) -> None:
        res = rb.assemble_battery(_synthetic_designs())
        assert res["float32"] is False
        assert res["per_obs"]["resid"].dtype == np.float64

    def test_float32_guard_trips_above_the_row_limit(self, monkeypatch) -> None:
        monkeypatch.setattr(rb, "DIAG_EXPORT_FLOAT32_ROW_LIMIT", 10)
        res = rb.assemble_battery(_synthetic_designs(sizes=(120,)))
        assert res["float32"] is True
        assert res["per_obs"]["resid"].dtype == np.float32

    def test_the_summary_row_states_that_normality_is_not_tested(self) -> None:
        res = rb.assemble_battery(_synthetic_designs(sizes=(60,)))
        note = res["battery"]["normality_note"].iloc[0]
        assert "not tested" in note and "outlier screen" in note


class TestNoFiguresInThisStage:
    """W6 figures prohibition, asserted in code rather than trusted."""

    def test_the_robustness_stage_imports_no_plotting_library(self) -> None:
        src = os.path.join(_SRC, "12b_SQ4_robustness.py")
        with open(src, encoding="utf-8") as fh:
            text = fh.read()
        for token in ("import matplotlib", "from matplotlib", "plt.", "savefig"):
            assert token not in text, f"{token} found in 12b — figures belong in 13"
