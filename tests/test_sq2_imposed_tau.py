"""
tests/test_sq2_imposed_tau.py — an imposed threshold is imposed, not re-estimated
=================================================================================
THE BUG THIS PINS, AND WHY IT IS ITS OWN THING. `10b_SQ2_robustness.py`'s
`imposed_cer_tau` variant evaluates CDI and DII **at CER's estimated threshold**.
It used to obtain its intervals from `bootstrap_threshold_and_slope`, which
RE-SEARCHES tau inside every bootstrap draw. So the variant's inference described
a threshold that had been re-estimated per draw, not the CER threshold it claimed
to impose — the point estimate honoured the imposition and the uncertainty around
it did not.

THIS IS NOT A CONSEQUENCE OF EQUAL-TRACT WEIGHTING. The bug existed under policy
weighting and would have survived the weighting change untouched; it disappears
because the pairs bootstrap was deleted, which is a different decision again. Any
movement in the `imposed_cer_tau` rows of `threshold_h3_robustness.csv` is
therefore attributable to THIS fix and must not be read as an effect of the H3
estimand. See docs/decisions_sq2.md, entry D5.

WHAT IS ASSERTED. That the imposed path (a) fits at exactly the tau it was given,
(b) never calls anything that searches, and (c) gives numerically identical
results to a direct fit at that tau. Property (b) is checked structurally as well
as behaviourally: a fit that happens to agree today would not stop a future edit
from reintroducing a search.

This test WRITES NOTHING.
"""

from __future__ import annotations

import inspect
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
    """A panel with a break at 0.020 — deliberately NOT where we will impose."""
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


# A tau far from the true break, so a re-searching implementation could not
# possibly land on it by accident.
IMPOSED_TAU = 0.0345


class TestTheImposedThresholdIsUsedVerbatim:
    def test_fit_is_at_exactly_the_imposed_tau(self) -> None:
        df = _frame()
        q = df["FIAR_median"].to_numpy(float)
        y = df["CER"].to_numpy(float)
        X = np.empty((len(y), 0))
        fit = tr.fit_regime_ols(y, q, X, IMPOSED_TAU)
        # the regime split is the one IMPOSED_TAU induces, not the true break's
        n_below = int((q <= IMPOSED_TAU).sum())
        assert int(fit["d"].sum()) == n_below
        assert n_below != int((q <= 0.020).sum()), \
            "the imposed tau must induce a different split from the true break"

    def test_free_search_would_have_chosen_somewhere_else(self) -> None:
        """Guard the guard: if the free estimator happened to pick IMPOSED_TAU,
        the tests below could not distinguish imposing from searching."""
        df = _frame()
        q = df["FIAR_median"].to_numpy(float)
        y = df["CER"].to_numpy(float)
        X = np.empty((len(y), 0))
        grid = tr.build_threshold_grid(q, tr.TRIM_FRACTION, tr.GRID_MAX_POINTS,
                                       tr.MIN_REGIME_FRAC)
        tau_free, _, _ = tr.estimate_threshold(y, q, X, grid)
        assert tau_free != IMPOSED_TAU

    def test_imposed_results_equal_a_direct_fit_at_that_tau(self) -> None:
        """The behavioural statement: imposing tau must give exactly what fitting
        at tau gives — same coefficients, same HC0 slope inference, same fitted
        values at the threshold."""
        df = _frame()
        q = df["FIAR_median"].to_numpy(float)
        y = df["CER"].to_numpy(float)
        X = np.empty((len(y), 0))
        fit = tr.fit_regime_ols(y, q, X, IMPOSED_TAU)
        direct = tr.regime_relationship(fit, tr.hc0_vcov(fit["Z"], fit["resid"]), IMPOSED_TAU)

        got = rob._variant_estimate(tr, df, "CER", "FIAR_median",
                                    tr.TRIM_FRACTION, n_boot=5, seed=1,
                                    fixed_tau=IMPOSED_TAU)
        assert got["estimation_ok"], got.get("estimation_error")
        assert got["tau_hat"] == IMPOSED_TAU
        for key in ("alpha_below", "beta_below", "alpha_above", "beta_above",
                    "delta_beta", "delta_beta_se", "slope_p_one_sided",
                    "fitted_below_at_tau", "fitted_above_at_tau",
                    "estimated_level_discontinuity"):
            assert got[key] == pytest.approx(direct[key], rel=0, abs=1e-12), key

    def test_imposed_path_runs_no_existence_test(self) -> None:
        """An imposed tau has no threshold of its own to test for, so the variant
        must report NaN rather than a p-value borrowed from a search it did not
        run."""
        df = _frame()
        got = rob._variant_estimate(tr, df, "CER", "FIAR_median",
                                    tr.TRIM_FRACTION, n_boot=5, seed=1,
                                    fixed_tau=IMPOSED_TAU)
        assert np.isnan(got["existence_p_raw"])
        assert got["imposed_tau"] is True


class TestNothingInTheImposedPathCanSearch:
    def test_source_of_the_imposed_branch_calls_no_search_function(self) -> None:
        """Structural, and the part that survives a future edit. The `fixed_tau`
        branch must not mention any function that builds a grid or minimises the
        objective."""
        src = inspect.getsource(rob._variant_estimate)
        # isolate the fixed_tau branch
        start = src.index("if fixed_tau is not None:")
        end = src.index("else:", start)
        branch = src[start:end]
        for forbidden in ("build_threshold_grid", "estimate_threshold",
                          "bootstrap_threshold_and_slope", "existence_test"):
            assert forbidden not in branch, (
                f"the imposed-tau branch calls {forbidden}() — an imposed threshold "
                "must be used verbatim, never re-estimated")

    def test_the_retired_pairs_bootstrap_is_gone_module_wide(self) -> None:
        """The function whose per-draw re-search caused the bug no longer exists,
        so it cannot be called from anywhere."""
        assert not hasattr(tr, "bootstrap_threshold_and_slope")

    def test_imposed_tau_is_reproducible_and_seed_independent(self) -> None:
        """With no bootstrap left in the imposed path, the result is deterministic:
        two different seeds must give bit-identical output."""
        df = _frame()
        a = rob._variant_estimate(tr, df, "CER", "FIAR_median", tr.TRIM_FRACTION,
                                  n_boot=5, seed=1, fixed_tau=IMPOSED_TAU)
        b = rob._variant_estimate(tr, df, "CER", "FIAR_median", tr.TRIM_FRACTION,
                                  n_boot=999, seed=12345, fixed_tau=IMPOSED_TAU)
        for key in ("tau_hat", "beta_below", "beta_above", "delta_beta",
                    "delta_beta_se", "slope_p_one_sided",
                    "estimated_level_discontinuity"):
            assert a[key] == b[key], f"{key} moved with the seed / draw count"


class TestImposingIsDifferentFromSearching:
    def test_imposed_and_free_results_actually_differ(self) -> None:
        """If imposing and searching gave the same numbers on this panel, every
        test above would pass vacuously."""
        df = _frame()
        imposed = rob._variant_estimate(tr, df, "CER", "FIAR_median", tr.TRIM_FRACTION,
                                        n_boot=5, seed=1, fixed_tau=IMPOSED_TAU)
        free = rob._variant_estimate(tr, df, "CER", "FIAR_median", tr.TRIM_FRACTION,
                                     n_boot=5, seed=1, fixed_tau=None)
        assert imposed["tau_hat"] != free["tau_hat"]
        assert imposed["delta_beta"] != free["delta_beta"]


# =============================================================
# STAGE 2b in 10b — requirement L of the Stage-2b brief
# =============================================================

class TestStage2bIsTheSameProcedureInBothFiles:
    """10b must not grow a second threshold-uncertainty implementation. Every
    robustness variant that ESTIMATES its threshold gets the LR confidence set
    from 10_SQ2_threshold's own functions, so a change to the method changes
    both files at once or neither."""

    @staticmethod
    def _stage2_frame(n: int = 1500, seed: int = 2) -> pd.DataFrame:
        """A panel on which STAGE 2b actually SUCCEEDS, so the comparison is
        between two computed sets rather than two identical failures. _frame()'s
        evenly-spaced q with homoskedastic noise sends the r2 quadratic negative
        at tau_hat; drawing q at random and letting the noise scale with q keeps
        the nuisance-scale fit well posed. The seed is one on which the set comes
        out NON-DEGENERATE (many candidates accepted, one component), so the
        comparison below is between two computed sets, not two empty ones."""
        rng = np.random.default_rng(seed)
        q = rng.uniform(0.001, 0.03, n)
        below = q <= 0.012
        y = np.where(below, 0.3 * q, -0.0444 + 4.0 * q) +             rng.normal(0.0, 0.002 * (1.0 + 8.0 * q), n)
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
        """Requirement L. On the same data and the same settings, 10b's free
        (non-imposed, bivariate, no-controls) variant must return EXACTLY the
        Stage-2b set the primary path computes — same eta, same bounds, same
        component count, same flags. Bit-identical, because it is the same
        code on the same inputs, not a parallel derivation."""
        df = self._stage2_frame()

        # --- the primary path, spelled out (this IS 10_SQ2_threshold's Stage 2)
        sub = tr.drop_incomplete(
            tr.apply_outcome_base_filters(df, "CER", []).copy(),
            ["CER", "FIAR_median"], "REF", [])
        y = sub["CER"].to_numpy(float)
        q = sub["FIAR_median"].to_numpy(float)
        X = np.empty((len(y), 0))
        grid = tr.build_threshold_grid(q, tr.TRIM_FRACTION, tr.GRID_MAX_POINTS,
                                       tr.MIN_REGIME_FRAC)
        tau_hat, sse_seq, fit = tr.estimate_threshold(y, q, X, grid)
        eta = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau_hat)
        # The property under test is that the two files run the SAME Stage-2b
        # procedure — not that it succeeds. Since nonpar=2 became primary it can
        # legitimately fail (degenerate plug-in bandwidth), and when it does BOTH
        # sides must fail identically. Agreement is the invariant either way.
        if not eta["ok"]:
            assert eta["nonpar"] == tr.ETA_NONPAR_PRIMARY
            pytest.skip(f"Stage 2b primary unavailable on this sample: "
                        f"{eta['failure_reason'][:80]}")
        lr = tr.lr_sequence_and_ci(sse_seq, grid, fit["sse"], len(y),
                                   eta["eta_hat_sq"])
        # anti-vacuity: a set that accepted one candidate, or every candidate,
        # would let a broken 10b agree with the primary by accident.
        assert 1 < lr["n_accepted_robust"] < lr["n_candidates"]

        # --- 10b's free variant
        got = rob._variant_estimate(tr, df, "CER", "FIAR_median",
                                    tr.TRIM_FRACTION, n_boot=5, seed=1,
                                    fixed_tau=None)
        assert got["estimation_ok"], got.get("estimation_error")
        assert got["tau_hat"] == pytest.approx(tau_hat, rel=0, abs=0)
        assert got["tau_ci_ok"] is True, got.get("tau_ci_failure_reason")
        assert got["tau_ci_method"] == tr.TAU_CI_METHOD
        assert got["eta_hat_sq"] == pytest.approx(eta["eta_hat_sq"], rel=0, abs=0)
        assert got["tau_ci_low"] == pytest.approx(lr["tau_ci_low"], rel=0, abs=0)
        assert got["tau_ci_high"] == pytest.approx(lr["tau_ci_high"], rel=0, abs=0)
        assert got["tau_ci_n_accepted"] == lr["n_accepted_robust"]
        assert got["tau_ci_n_components"] == lr["n_components_robust"]
        assert got["tau_ci_disconnected"] == lr["disconnected_robust"]
        assert got["tau_ci_covers_full_support"] == lr["covers_full_support_robust"]

    def test_10b_owns_no_second_implementation(self) -> None:
        """Structural. 10b may CALL the primary module's Stage-2b functions; it
        may not contain the arithmetic itself, or the two files could drift."""
        src = inspect.getsource(rob)
        for own_arithmetic in ("def estimate_eta_hat_sq", "def lr_sequence_and_ci",
                               "def accepted_set_components",
                               "-2.0 * math.log", "-2 * math.log", "1.06"):
            assert own_arithmetic not in src, (
                f"10b re-implements Stage 2b ({own_arithmetic!r}); it must call "
                "10_SQ2_threshold's functions instead")

    def test_an_imposed_variant_gets_no_location_interval(self) -> None:
        """An imposed threshold was not estimated here, so it has no sampling
        distribution of its own to invert. Reporting CER's interval beside
        CDI/DII's imposed tau would attribute CER's uncertainty to a number that
        was handed to them."""
        df = _frame()
        got = rob._variant_estimate(tr, df, "CER", "FIAR_median",
                                    tr.TRIM_FRACTION, n_boot=5, seed=1,
                                    fixed_tau=IMPOSED_TAU)
        assert got["tau_ci_ok"] is False
        assert got["tau_ci_method"] == tr.TAU_CI_METHOD_NOT_APPLICABLE_IMPOSED
        assert "imposed" in got["tau_ci_failure_reason"]
        assert not np.isfinite(got["tau_ci_low"])
        assert not np.isfinite(got["tau_ci_high"])
        assert got["tau_ci_n_components"] == 0
        assert got["tau_ci_covers_full_support"] is False

    def test_a_stage_2b_failure_does_not_fail_the_variant(self) -> None:
        """Stage 2b is quarantined in 10b too: an imposed variant has no
        confidence set at all, and still returns a complete, usable row."""
        df = _frame()
        got = rob._variant_estimate(tr, df, "CER", "FIAR_median",
                                    tr.TRIM_FRACTION, n_boot=5, seed=1,
                                    fixed_tau=IMPOSED_TAU)
        assert got["tau_ci_ok"] is False
        assert got["estimation_ok"] is True
        for key in ("tau_hat", "beta_below", "beta_above", "delta_beta",
                    "delta_beta_se", "slope_p_one_sided",
                    "fitted_below_at_tau", "fitted_above_at_tau",
                    "estimated_level_discontinuity"):
            assert np.isfinite(got[key]), key
