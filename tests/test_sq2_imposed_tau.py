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
