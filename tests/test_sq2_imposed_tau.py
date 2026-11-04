"""Tests that 10b's imposed-threshold variant fits at the given tau.

The `imposed_cer_tau` variant of 10b_SQ2_robustness evaluates CDI and DII
at CER's estimated threshold, so neither its estimate nor its inference
may re-search tau (see docs/decisions_sq2.md). The tests check that the
imposed path fits at exactly that tau, matches a direct fit there, does
not depend on the seed and reports no existence test and no location
interval. They also check that a free variant reproduces the primary
Stage 2b confidence set of 10_SQ2_threshold.

Notes
-----
Synthetic data only; the tests write nothing.
"""

from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd
import pytest

_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

import core_io  # noqa: E402

tr = core_io.load_sibling("10_SQ2_threshold.py", "_threshold_for_imposed_tau_test")
rob = core_io.load_sibling("10b_SQ2_robustness.py", "_robustness_for_imposed_tau_test")


def _frame(n: int = 600, seed: int = 5) -> pd.DataFrame:
    """Build a synthetic CER panel with a break at FIAR 0.020.

    The break lies away from the imposed tau on purpose.
    """
    rng = np.random.default_rng(seed)
    q = np.linspace(0.002, 0.05, n)
    y = np.where(q <= 0.020, 0.05 + 1.0 * q, -0.30 + 18.0 * q) + rng.normal(0, 0.01, n)
    return pd.DataFrame({
        "fips11": [f"{i:011d}" for i in range(n)],
        "FIAR_median": q,
        "CER": y,
        "n_policies": np.full(n, 50.0),
        "n_policies_y1": np.full(n, 50.0),
        "weight": np.full(n, 50.0),
        "cluster": [f"c{i % 30:03d}" for i in range(n)],
        "intensive_margin_sample": np.ones(n, dtype=bool),
    })


# A tau far from the true break, so a re-searching implementation cannot
# land on it by accident.
IMPOSED_TAU = 0.0345


class TestTheImposedThresholdIsUsedVerbatim:
    def test_fit_is_at_exactly_the_imposed_tau(self) -> None:
        df = _frame()
        q = df["FIAR_median"].to_numpy(float)
        y = df["CER"].to_numpy(float)
        X = np.empty((len(y), 0))
        fit = tr.fit_regime_ols(y, q, X, IMPOSED_TAU)
        # The regime split is the one IMPOSED_TAU induces, not the true break's.
        n_below = int((q <= IMPOSED_TAU).sum())
        assert int(fit["d"].sum()) == n_below
        assert n_below != int((q <= 0.020).sum()), \
            "the imposed tau must induce a different split from the true break"

    def test_free_search_would_have_chosen_somewhere_else(self) -> None:
        """Check that a free search does not pick the imposed tau.

        Otherwise the other tests could not tell imposing from searching.
        """
        df = _frame()
        q = df["FIAR_median"].to_numpy(float)
        y = df["CER"].to_numpy(float)
        X = np.empty((len(y), 0))
        grid = tr.build_threshold_grid(q, tr.GRID_MAX_POINTS,
                                       tr.MIN_REGIME_FRAC)
        tau_free, _, _ = tr.estimate_threshold(y, q, X, grid)
        assert tau_free != IMPOSED_TAU

    def test_imposed_results_equal_a_direct_fit_at_that_tau(self) -> None:
        """Check that imposing tau gives exactly a direct fit at tau.

        Coefficients, HC0 slope inference and fitted values at the threshold
        must agree.
        """
        df = _frame()
        q = df["FIAR_median"].to_numpy(float)
        y = df["CER"].to_numpy(float)
        X = np.empty((len(y), 0))
        fit = tr.fit_regime_ols(y, q, X, IMPOSED_TAU)
        direct = tr.regime_relationship(fit, tr.hc0_vcov(fit["Z"], fit["resid"]), IMPOSED_TAU)

        got = rob._variant_estimate(tr, df, "CER", "FIAR_median",
                                    tr.MIN_REGIME_FRAC, n_boot=5, seed=1,
                                    fixed_tau=IMPOSED_TAU)
        assert got["estimation_ok"], got.get("estimation_error")
        assert got["tau_hat"] == IMPOSED_TAU
        for key in ("alpha_below", "beta_below", "alpha_above", "beta_above",
                    "delta_beta", "delta_beta_se", "delta_beta_p_one_sided",
                    "fitted_below_at_tau", "fitted_above_at_tau",
                    "estimated_level_discontinuity"):
            assert got[key] == pytest.approx(direct[key], rel=0, abs=1e-12), key

    def test_imposed_path_runs_no_existence_test(self) -> None:
        """Check that the imposed path reports a NaN existence p-value.

        An imposed tau has no threshold of its own to test for.
        """
        df = _frame()
        got = rob._variant_estimate(tr, df, "CER", "FIAR_median",
                                    tr.MIN_REGIME_FRAC, n_boot=5, seed=1,
                                    fixed_tau=IMPOSED_TAU)
        assert np.isnan(got["existence_p_raw"])
        assert got["imposed_tau"] is True


class TestImposedPathIsDeterministic:
    """Check that the imposed path does not depend on the seed or draw count."""

    def test_imposed_tau_is_reproducible_and_seed_independent(self) -> None:
        """Check that two seeds give bit-identical imposed results.

        The imposed path runs no bootstrap, so it is deterministic.
        """
        df = _frame()
        a = rob._variant_estimate(tr, df, "CER", "FIAR_median", tr.MIN_REGIME_FRAC,
                                  n_boot=5, seed=1, fixed_tau=IMPOSED_TAU)
        b = rob._variant_estimate(tr, df, "CER", "FIAR_median", tr.MIN_REGIME_FRAC,
                                  n_boot=999, seed=12345, fixed_tau=IMPOSED_TAU)
        for key in ("tau_hat", "beta_below", "beta_above", "delta_beta",
                    "delta_beta_se", "delta_beta_p_one_sided",
                    "estimated_level_discontinuity"):
            assert a[key] == b[key], f"{key} moved with the seed / draw count"


class TestImposingIsDifferentFromSearching:
    def test_imposed_and_free_results_actually_differ(self) -> None:
        """Check that imposed and free results differ on this panel.

        Otherwise every test above would pass vacuously.
        """
        df = _frame()
        imposed = rob._variant_estimate(tr, df, "CER", "FIAR_median", tr.MIN_REGIME_FRAC,
                                        n_boot=5, seed=1, fixed_tau=IMPOSED_TAU)
        free = rob._variant_estimate(tr, df, "CER", "FIAR_median", tr.MIN_REGIME_FRAC,
                                     n_boot=5, seed=1, fixed_tau=None)
        assert imposed["tau_hat"] != free["tau_hat"]
        assert imposed["delta_beta"] != free["delta_beta"]


# =============================================================
# STAGE 2b in 10b
# =============================================================

class TestStage2bIsTheSameProcedureInBothFiles:
    """Check that 10b uses 10_SQ2_threshold's Stage 2b procedure.

    Every variant that estimates its threshold takes the LR confidence set
    from 10_SQ2_threshold's own functions, so a change to the method changes
    both files or neither.
    """

    @staticmethod
    def _stage2_frame(n: int = 1500, seed: int = 2) -> pd.DataFrame:
        """Build a panel on which Stage 2b yields a non-degenerate set.

        Evenly spaced q with homoskedastic noise, as in _frame, sends the r2
        quadratic negative at tau_hat. Random q with noise that scales with q
        keeps the nuisance-scale fit well posed, and this seed gives a set
        with many accepted candidates and one component.
        """
        rng = np.random.default_rng(seed)
        q = rng.uniform(0.001, 0.03, n)
        below = q <= 0.012
        y = np.where(below, 0.3 * q, -0.0444 + 4.0 * q) +             rng.normal(0.0,
                                                                                 0.002 * (1.0 + 8.0
                                                                                          * q), n)
        return pd.DataFrame({
            "fips11": [f"{i:011d}" for i in range(n)],
            "FIAR_median": q,
            "CER": y,
            "n_policies": np.full(n, 50.0),
            "n_policies_y1": np.full(n, 50.0),
            "weight": np.full(n, 50.0),
            "cluster": [f"c{i % 30:03d}" for i in range(n)],
            "intensive_margin_sample": np.ones(n, dtype=bool),
        })

    def test_a_free_variant_reproduces_the_primary_stage_2_set(self) -> None:
        """Check that 10b's free variant reproduces the primary Stage 2b set.

        On the same data and settings, the free bivariate variant without
        controls must return bit-identical eta, bounds, component count and
        flags, because it runs the same code on the same inputs.
        """
        df = self._stage2_frame()

        # --- the primary path of 10_SQ2_threshold's Stage 2, spelled out
        sub = tr.drop_incomplete(
            tr.apply_outcome_base_filters(df, "CER", []).copy(),
            ["CER", "FIAR_median"], "REF", [])
        y = sub["CER"].to_numpy(float)
        q = sub["FIAR_median"].to_numpy(float)
        X = np.empty((len(y), 0))
        grid = tr.build_threshold_grid(q, tr.GRID_MAX_POINTS,
                                       tr.MIN_REGIME_FRAC)
        tau_hat, sse_seq, fit = tr.estimate_threshold(y, q, X, grid)
        eta = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau_hat)
        # The test checks that both files run the same Stage 2b procedure, not
        # that it succeeds. With nonpar=2 as primary it can fail (degenerate
        # plug-in bandwidth); the test then skips.
        if not eta["ok"]:
            assert eta["nonpar"] == tr.ETA_NONPAR_PRIMARY
            pytest.skip(f"Stage 2b primary unavailable on this sample: "
                        f"{eta['failure_reason'][:80]}")
        lr = tr.lr_sequence_and_ci(sse_seq, grid, fit["sse"], len(y),
                                   eta["eta_hat_sq"])
        # A set that accepted one candidate, or every candidate, would let a
        # broken 10b agree with the primary by accident.
        assert 1 < lr["n_accepted_robust"] < lr["n_candidates"]

        # --- 10b's free variant
        got = rob._variant_estimate(tr, df, "CER", "FIAR_median",
                                    tr.MIN_REGIME_FRAC, n_boot=5, seed=1,
                                    fixed_tau=None)
        assert got["estimation_ok"], got.get("estimation_error")
        assert got["tau_hat"] == pytest.approx(tau_hat, rel=0, abs=0)
        assert got["hansen_lr_set_ok"] is True, got.get("hansen_lr_set_failure_reason")
        assert got["hansen_lr_set_method"] == tr.HANSEN_LR_SET_METHOD
        assert got["eta_hat_sq"] == pytest.approx(eta["eta_hat_sq"], rel=0, abs=0)
        assert got["hansen_lr_set_low"] == pytest.approx(lr["hansen_lr_set_low"], rel=0, abs=0)
        assert got["hansen_lr_set_high"] == pytest.approx(lr["hansen_lr_set_high"], rel=0, abs=0)
        assert got["hansen_lr_set_n_accepted"] == lr["n_accepted_robust"]
        assert got["hansen_lr_set_n_components"] == lr["n_components_robust"]
        assert got["hansen_lr_set_disconnected"] == lr["disconnected_robust"]
        assert got["hansen_lr_set_covers_full_support"] == lr["covers_full_support_robust"]


    def test_an_imposed_variant_gets_no_location_interval(self) -> None:
        """Check that an imposed variant reports no tau confidence set.

        An imposed threshold has no sampling distribution of its own to
        invert; CER's interval beside CDI's or DII's imposed tau would
        attribute CER's uncertainty to them.
        """
        df = _frame()
        got = rob._variant_estimate(tr, df, "CER", "FIAR_median",
                                    tr.MIN_REGIME_FRAC, n_boot=5, seed=1,
                                    fixed_tau=IMPOSED_TAU)
        assert got["hansen_lr_set_ok"] is False
        assert got["hansen_lr_set_method"] == tr.HANSEN_LR_SET_METHOD_NOT_APPLICABLE_IMPOSED
        assert "imposed" in got["hansen_lr_set_failure_reason"]
        assert not np.isfinite(got["hansen_lr_set_low"])
        assert not np.isfinite(got["hansen_lr_set_high"])
        assert got["hansen_lr_set_n_components"] == 0
        assert got["hansen_lr_set_covers_full_support"] is False

    def test_a_stage_2b_failure_does_not_fail_the_variant(self, monkeypatch) -> None:
        """Check that a free variant whose Stage 2b fails still returns a full row.

        estimate_eta_hat_sq is forced to fail, so the variant takes the
        failure branch of 10b rather than the imposed one.
        """
        def _failing_eta(*_args, **_kwargs) -> dict:
            return {"eta_hat_sq": float("nan"), "g1": float("nan"),
                    "g2": float("nan"), "ok": False,
                    "failure_reason": "forced failure", "nonpar": tr.ETA_NONPAR_PRIMARY}

        monkeypatch.setattr(tr, "estimate_eta_hat_sq", _failing_eta)
        df = _frame()
        got = rob._variant_estimate(tr, df, "CER", "FIAR_median",
                                    tr.MIN_REGIME_FRAC, n_boot=5, seed=1,
                                    fixed_tau=None)
        assert got["hansen_lr_set_ok"] is False
        assert got["hansen_lr_set_method"] == tr.HANSEN_LR_SET_METHOD
        assert got["hansen_lr_set_failure_reason"] == "forced failure"
        assert got["estimation_ok"] is True
        for key in ("tau_hat", "beta_below", "beta_above", "delta_beta",
                    "delta_beta_se", "delta_beta_p_one_sided",
                    "fitted_below_at_tau", "fitted_above_at_tau",
                    "estimated_level_discontinuity"):
            assert np.isfinite(got[key]), key
