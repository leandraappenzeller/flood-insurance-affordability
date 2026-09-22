"""
tests/test_sq1_response_diagnostics.py — W6 family-B slope diagnostics (09c)
============================================================================
09c reports weighted BIVARIATE slopes, so the battery that applies to them is
smaller than 12b's and different in form: closed-form weighted leverage and
Cook's distance instead of a hat matrix, a one-term RESET instead of two, and
no VIF at all (one regressor cannot be inflated).

Every expected value below is hand-computed or follows from an identity that
holds for any weighted bivariate fit — never from running the code and
recording what it said.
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


def _load(fn: str, alias: str):
    spec = importlib.util.spec_from_file_location(alias, os.path.join(_SRC, fn))
    assert spec is not None and spec.loader is not None
    m = importlib.util.module_from_spec(spec)
    sys.modules[alias] = m
    spec.loader.exec_module(m)
    return m


rl = _load("09c_FIAR_response_link.py", "sq1_response_link")
import core_stats  # noqa: E402 — path set above


# =============================================================
# The weighted bivariate fit
# =============================================================

class TestWeightedBivariateFit:
    """A hand-computable weighted fit: four points, weights 1/1/2/2."""

    def _fixture(self):
        x = np.array([0.0, 1.0, 2.0, 3.0])
        y = np.array([1.0, 3.0, 5.0, 7.0])          # exactly y = 1 + 2x
        w = np.array([1.0, 1.0, 2.0, 2.0])
        return x, y, w

    def test_recovers_an_exact_line_regardless_of_weights(self) -> None:
        x, y, w = self._fixture()
        fit = rl.weighted_bivariate_fit(x, y, w)
        assert fit["b"] == pytest.approx(2.0)
        assert fit["a"] == pytest.approx(1.0)
        assert np.allclose(fit["resid"], 0.0)

    def test_slope_agrees_with_the_function_09c_reports(self) -> None:
        """The fit must not be a second estimator: same b as weighted_ols_slope."""
        rng = np.random.default_rng(5)
        x = rng.normal(size=400)
        y = 0.3 + 1.7 * x + rng.normal(scale=0.4, size=400)
        w = rng.uniform(1, 50, size=400)
        assert rl.weighted_bivariate_fit(x, y, w)["b"] == pytest.approx(
            rl.weighted_ols_slope(x, y, w), rel=1e-12)

    def test_undefined_fits_return_empty_rather_than_nan_soup(self) -> None:
        assert rl.weighted_bivariate_fit(np.array([1.0, 2.0]), np.array([1.0, 2.0]),
                                         np.array([1.0, 1.0])) == {}      # n < 3
        assert rl.weighted_bivariate_fit(np.ones(5), np.arange(5.0),
                                         np.ones(5)) == {}                # no var(x)

    def test_zero_and_negative_weights_are_dropped(self) -> None:
        x = np.array([0.0, 1.0, 2.0, 3.0, 99.0])
        y = np.array([1.0, 3.0, 5.0, 7.0, 0.0])
        w = np.array([1.0, 1.0, 2.0, 2.0, 0.0])
        fit = rl.weighted_bivariate_fit(x, y, w)
        assert len(fit["x"]) == 4
        assert fit["b"] == pytest.approx(2.0)


# =============================================================
# Closed-form influence
# =============================================================

class TestWeightedInfluence:

    def _fit(self, n=200, seed=7):
        rng = np.random.default_rng(seed)
        x = rng.normal(size=n)
        w = rng.uniform(1.0, 30.0, size=n)
        y = 1.0 + 2.0 * x + rng.normal(scale=0.5, size=n)
        return rl.weighted_bivariate_fit(x, y, w)

    def test_leverages_sum_to_two_the_number_of_parameters(self) -> None:
        """sum_i h_i = trace(H) = k = 2 for [1, x]; an identity, not a fitted value."""
        inf = rl.weighted_bivariate_influence(self._fit())
        assert inf["leverage"].sum() == pytest.approx(2.0, rel=1e-10)

    def test_leverage_matches_an_explicit_hat_matrix(self) -> None:
        """The closed form must equal the matrix it replaces."""
        fit = self._fit(n=60, seed=8)
        x, w = fit["x"], fit["w"]
        Z = np.column_stack([np.ones(len(x)), x])
        sw = np.sqrt(w)
        Zw = Z * sw[:, None]
        H = Zw @ np.linalg.inv(Zw.T @ Zw) @ Zw.T
        assert np.allclose(rl.weighted_bivariate_influence(fit)["leverage"],
                           np.diag(H), rtol=1e-10)

    def test_leverage_is_between_zero_and_one(self) -> None:
        lev = rl.weighted_bivariate_influence(self._fit())["leverage"]
        assert lev.min() >= 0.0 and lev.max() <= 1.0

    def test_an_extreme_x_carries_the_highest_leverage(self) -> None:
        x = np.array([0.0, 1.0, 2.0, 3.0, 40.0])
        y = np.array([1.0, 3.0, 5.0, 7.0, 9.0])
        w = np.ones(5)
        fit = rl.weighted_bivariate_fit(x, y, w)
        lev = rl.weighted_bivariate_influence(fit)["leverage"]
        assert int(np.argmax(lev)) == 4

    def test_a_planted_outlier_dominates_cooks_distance(self) -> None:
        fit = self._fit(n=120, seed=9)
        fit["resid"][3] += 40.0
        cooks = rl.weighted_bivariate_influence(fit)["cooks_d"]
        assert int(np.argmax(cooks)) == 3

    def test_cooks_d_uses_the_same_definition_as_the_family_a_battery(self) -> None:
        """D = (r*^2 / k) * h/(1-h) with k = 2 — recomputed here from the parts."""
        fit = self._fit(n=80, seed=10)
        inf = rl.weighted_bivariate_influence(fit)
        expected = (inf["std_resid"] ** 2 / 2.0) * (
            inf["leverage"] / (1.0 - inf["leverage"]))
        assert np.allclose(inf["cooks_d"], expected, rtol=1e-10)


# =============================================================
# Bivariate RESET
# =============================================================

class TestWeightedReset:

    def _fit_from(self, y, x, w):
        return rl.weighted_bivariate_fit(x, y, w)

    def test_rejects_an_omitted_quadratic(self) -> None:
        rng = np.random.default_rng(15)
        x = rng.normal(size=3_000)
        w = rng.uniform(1.0, 20.0, size=3_000)
        y = 1.0 + 2.0 * x + 1.2 * x ** 2 + rng.normal(scale=0.5, size=3_000)
        assert rl.weighted_reset(self._fit_from(y, x, w))["reset_p"] < 1e-6

    def test_does_not_reject_a_genuinely_linear_relation(self) -> None:
        rng = np.random.default_rng(16)
        x = rng.normal(size=3_000)
        w = rng.uniform(1.0, 20.0, size=3_000)
        y = 1.0 + 2.0 * x + rng.normal(scale=0.5, size=3_000)
        assert rl.weighted_reset(self._fit_from(y, x, w))["reset_p"] > 0.05

    def test_it_adds_exactly_one_term(self) -> None:
        """Bivariate form: yhat^2 only, so df1 = 1 (family A uses 2 and 3)."""
        rng = np.random.default_rng(17)
        x = rng.normal(size=500)
        y = x + rng.normal(size=500)
        out = rl.weighted_reset(self._fit_from(y, x, np.ones(500)))
        assert out["reset_df1"] == 1
        assert out["reset_df2"] == 500 - 3


# =============================================================
# The assembled per-slope row
# =============================================================

class TestSlopeDiagnosticsRow:

    def _df(self, n=300, seed=19):
        rng = np.random.default_rng(seed)
        x = rng.normal(size=n)
        y = 1.0 + 2.0 * x + rng.normal(scale=0.5, size=n)
        w = rng.uniform(1.0, 20.0, size=n)
        county = np.array([f"{i % 25:05d}" for i in range(n)])
        df = pd.DataFrame({"fips11": [f"{i:011d}" for i in range(n)],
                           "county5": county})
        return df, x, y, w, county

    def test_row_and_export_agree_on_n(self) -> None:
        df, x, y, w, county = self._df()
        row, obs = rl.slope_diagnostics(df, x, y, w, county, outcome="CER",
                                        slope_variant="level")
        assert row["n"] == len(obs)

    def test_vif_is_declared_undefined_not_silently_omitted(self) -> None:
        df, x, y, w, county = self._df()
        row, _ = rl.slope_diagnostics(df, x, y, w, county, outcome="CER")
        assert "undefined" in row["vif_note"]
        assert "one regressor" in row["vif_note"]

    def test_normality_is_declared_untested_with_its_reason(self) -> None:
        df, x, y, w, county = self._df()
        row, _ = rl.slope_diagnostics(df, x, y, w, county, outcome="CER")
        assert "not tested" in row["normality_note"]
        assert "bootstrap" in row["normality_note"]

    def test_weighted_r2_is_one_for_an_exact_line(self) -> None:
        n = 50
        x = np.arange(float(n))
        df = pd.DataFrame({"fips11": [f"{i:011d}" for i in range(n)],
                           "county5": ["00001"] * n})
        row, _ = rl.slope_diagnostics(df, x, 1.0 + 2.0 * x, np.ones(n),
                                      np.array(["00001"] * n), outcome="X")
        assert row["r2_weighted"] == pytest.approx(1.0)

    def test_labels_are_carried_into_both_outputs(self) -> None:
        df, x, y, w, county = self._df()
        row, obs = rl.slope_diagnostics(df, x, y, w, county,
                                        outcome="CDI", sample="survivors",
                                        slope_variant="log")
        assert row["outcome"] == "CDI" and row["slope_variant"] == "log"
        assert set(obs["outcome"]) == {"CDI"}
        assert set(obs["slope_variant"]) == {"log"}

    def test_an_unestimable_slope_reports_itself_rather_than_raising(self) -> None:
        df = pd.DataFrame({"fips11": ["00000000001", "00000000002"],
                           "county5": ["00001", "00001"]})
        row, obs = rl.slope_diagnostics(df, np.ones(2), np.ones(2), np.ones(2),
                                        np.array(["00001", "00001"]), outcome="X")
        assert row["estimable"] is False and row["n"] == 0
        assert obs.empty


class TestBothSlopesPerAssociation:
    """The driver path: each association yields a LEVEL and a LOG slope row.

    09c has no smoke mode, so this is how the integration is exercised without a
    final run — the same function the driver calls, on a synthetic panel.
    """

    def _panel(self, n=400, seed=27, all_positive=True):
        rng = np.random.default_rng(seed)
        fiar = rng.uniform(0.001, 0.05, size=n)
        if not all_positive:
            fiar[:20] = 0.0
        return pd.DataFrame({
            "fips11": [f"{i:011d}" for i in range(n)],
            "county5": [f"{i % 30:05d}" for i in range(n)],
            "FIAR_median": fiar,
            "CER": 0.1 + 2.0 * fiar + rng.normal(scale=0.02, size=n),
            "n_policies": rng.uniform(10, 500, size=n),
        })

    def test_two_rows_one_per_slope_variant(self) -> None:
        rows, obs = rl._slope_diagnostics_for_association(
            self._panel(), "FIAR_median", "CER", "NATIONAL", "CBO", "full")
        assert [r["slope_variant"] for r in rows] == ["level", "log"]
        assert len(obs) == 2

    def test_the_log_variant_drops_non_positive_fiar(self) -> None:
        """ln(FIAR) is undefined at 0, so its n is smaller — and says so itself."""
        rows, _ = rl._slope_diagnostics_for_association(
            self._panel(all_positive=False), "FIAR_median", "CER",
            "NATIONAL", "CBO", "full")
        by = {r["slope_variant"]: r for r in rows}
        assert by["log"]["n"] == by["level"]["n"] - 20

    def test_the_level_slope_matches_what_compute_association_reports(self) -> None:
        """Same number, or the diagnostics describe a different line."""
        df = self._panel()
        rows, _ = rl._slope_diagnostics_for_association(
            df, "FIAR_median", "CER", "NATIONAL", "CBO", "full")
        expected = rl.weighted_ols_slope(
            df["FIAR_median"].to_numpy(float) * 100.0,
            df["CER"].to_numpy(float), df["n_policies"].to_numpy(float))
        assert rows[0]["slope"] == pytest.approx(expected, rel=1e-12)

    def test_the_x_definition_is_recorded_on_every_row(self) -> None:
        rows, _ = rl._slope_diagnostics_for_association(
            self._panel(), "FIAR_median", "CER", "NATIONAL", "CBO", "full")
        assert "percentage points" in rows[0]["x_definition"]
        assert "ln(FIAR)" in rows[1]["x_definition"]


# =============================================================
# The Moran helper move (12b -> core_stats)
# =============================================================

def _morans_i_block_premove(resid, county):
    """The implementation as it stood in 11b_SQ3_robustness.py before the W6 move.

    Kept here verbatim so "moved without changing 12b's numbers" is a tested
    claim rather than an assurance. If the core_stats version is ever edited, this
    comparison fails.
    """
    from scipy import stats as _st
    z = resid - resid.mean()
    g = pd.DataFrame({"c": county, "z": z, "z2": z ** 2}).groupby("c").agg(
        zsum=("z", "sum"), z2sum=("z2", "sum"), m=("z", "size"))
    mult = g["m"] >= 2
    mc = g.loc[mult, "m"].to_numpy(float)
    cross = float(((g.loc[mult, "zsum"] ** 2 - g.loc[mult, "z2sum"]) / (mc - 1)).sum())
    z2_tot = float((z ** 2).sum())
    n = len(z)
    S0 = float(mc.sum())
    if S0 == 0 or z2_tot == 0:
        return np.nan, np.nan, np.nan, np.nan
    I = (n / S0) * (cross / z2_tot)
    E = -1.0 / (n - 1)
    S1 = 2.0 * float((mc / (mc - 1)).sum())
    S2 = 4.0 * S0
    var = (n ** 2 * S1 - n * S2 + 3 * S0 ** 2) / ((n ** 2 - 1) * S0 ** 2) - E ** 2
    zsc = (I - E) / np.sqrt(var) if var > 0 else np.nan
    p = 2 * _st.norm.sf(abs(zsc)) if np.isfinite(zsc) else np.nan
    return I, E, zsc, p


class TestMoranHelperMove:

    def _fixture(self, seed=23, n=800, n_counties=40):
        rng = np.random.default_rng(seed)
        county = np.array([f"{i % n_counties:05d}" for i in range(n)])
        shock = {c: rng.normal(scale=2.0) for c in np.unique(county)}
        resid = np.array([shock[c] for c in county]) + rng.normal(size=n)
        return resid, county

    def test_moved_implementation_is_bit_identical_to_the_pre_move_one(self) -> None:
        resid, county = self._fixture()
        a = core_stats.morans_i_block_residuals(resid, county)
        b = _morans_i_block_premove(resid, county)
        assert a == b            # `==`, not approx: the move changed no arithmetic

    def test_identical_on_a_no_island_and_an_all_island_fixture(self) -> None:
        for n_counties in (1, 800):
            resid, county = self._fixture(seed=24, n=800, n_counties=n_counties)
            a = core_stats.morans_i_block_residuals(resid, county)
            b = _morans_i_block_premove(resid, county)
            assert (a == b) or (np.isnan(a[0]) and np.isnan(b[0]))

    def test_12b_calls_it_at_its_own_address_and_keeps_no_private_alias(self) -> None:
        """12b calls the neutral layer directly.

        It reached the function through a module-level `_morans_i_block` alias
        until 2026-08-02 — W6 left that behind so the call sites could keep their
        old spelling. The alias is retired: a private-looking local name for a
        core_stats function tells a reader the opposite of where it comes from.
        """
        rb = _load("11b_SQ3_robustness.py", "sq3_rob_for_move_test")
        assert not hasattr(rb, "_morans_i_block"), (
            "11b_SQ3_robustness still binds _morans_i_block. The alias was "
            "retired; the call sites name core_stats.morans_i_block_residuals.")
        with open(os.path.join(_SRC, "11b_SQ3_robustness.py"),
                  encoding="utf-8") as fh:
            src = fh.read()
        n_calls = src.count("core_stats.morans_i_block_residuals(")
        assert n_calls == 2, (
            f"12b calls core_stats.morans_i_block_residuals at {n_calls} site(s); "
            f"2 expected (the two residual diagnostics). Either a diagnostic was "
            f"added or removed, or one reached for a second implementation.")

    def test_block_structure_is_detected_and_noise_is_not(self) -> None:
        """Sanity on the statistic itself, independent of either implementation."""
        resid, county = self._fixture(seed=25)
        I_structured, _, _, p_structured = core_stats.morans_i_block_residuals(
            resid, county)
        rng = np.random.default_rng(26)
        I_noise, _, _, p_noise = core_stats.morans_i_block_residuals(
            rng.normal(size=len(resid)), county)
        assert I_structured > 0.2 and p_structured < 1e-6
        assert abs(I_noise) < 0.1 and p_noise > 0.01


class TestNoFiguresInThisStage:
    def test_09c_imports_no_plotting_library(self) -> None:
        with open(os.path.join(_SRC, "09c_FIAR_response_link.py"),
                  encoding="utf-8") as fh:
            text = fh.read()
        for token in ("import matplotlib", "from matplotlib", "plt.", "savefig"):
            assert token not in text, f"{token} found in 09c — figures belong in 13"


# =============================================================
# The gradient verdict: sign and significance, three words
# =============================================================

class TestGradientVerdict:
    @staticmethod
    def _row(rho, p, lo, hi):
        return {"spearman_rho": rho, "rho_perm_p": p, "slope_ci_lo": lo, "slope_ci_hi": hi}

    def test_a_significant_positive_gradient_is_supported(self) -> None:
        assert rl._gradient_verdict(self._row(0.07, 0.001, 0.004, 0.026)) == "supported"

    def test_a_significant_negative_gradient_is_not_supported_and_says_so(self) -> None:
        assert rl._gradient_verdict(self._row(-0.11, 0.001, -0.0052, -0.0025)) == (
            "not supported, significant in the opposite direction")

    def test_everything_else_is_not_clearly_supported(self) -> None:
        assert rl._gradient_verdict(self._row(0.04, 0.001, -0.0003, 0.0039)) == "not clearly supported"
        assert rl._gradient_verdict(self._row(0.07, 0.20, 0.004, 0.026)) == "not clearly supported"
        assert rl._gradient_verdict(self._row(0.07, float("nan"), 0.004, 0.026)) == "not clearly supported"
