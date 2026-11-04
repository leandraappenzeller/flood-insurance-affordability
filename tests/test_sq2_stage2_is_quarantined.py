"""Tests that the threshold confidence sets decide nothing.

10_SQ2_threshold.py computes two sets for the threshold location: the HLS
grid-bootstrap set (the primary set) and the Hansen heteroskedastic LR set
(the comparison set). They describe where the threshold lies. Neither may
enter h3_verdict, the threshold-existence decision or the Stage-4A slope
inference, because a narrow set for a location is not evidence for H3.
The tests make that quarantine checkable, since a quantity printed beside
decisive ones tends to be wired into a decision later.

Notes
-----
Synthetic data only; one test reads the estimator's source text. The
signature test covers both sets; the behavioural slope test and the
qualifier tests cover the Hansen LR set. The point estimate tau_hat may
feed Stages 3, 4A and 4B; only the sets are quarantined. The tests write
nothing.
"""

from __future__ import annotations

import inspect
import os
import sys

import numpy as np

_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

import core_io  # noqa: E402

tr = core_io.load_sibling("10_SQ2_threshold.py", "_threshold_for_stage2_quarantine")


class TestVerdictIgnoresTheSetByConstruction:

    def test_the_verdict_takes_five_booleans_and_no_set(self) -> None:
        """Check that assign_h3_verdict has no parameter for either set.

        Neither the Hansen LR comparison set nor the HLS primary set can
        reach h3_verdict, because the rule takes only these five decisions.
        tests/test_sq2_iut.py checks its branches.
        """
        params = inspect.signature(tr.assign_h3_verdict).parameters
        assert list(params) == [
            "estimation_ok", "identification_ok", "existence_supported",
            "beta_above_supported", "delta_beta_supported"]


class TestStage4AUsesOnlyThePointEstimate:

    def test_slope_p_is_invariant_to_the_lr_set(self, monkeypatch) -> None:
        """Check that the cell's slope p-value does not move when the LR set does.

        The check is behavioural: the real cell path runs twice with the LR
        set forced to two different sizes, and the Stage-4A results must
        agree exactly.
        """
        rng = np.random.default_rng(2)
        n = 500
        q = np.linspace(0.002, 0.05, n)
        y = (0.1 + 0.5 * q + np.where(q > 0.02, q - 0.02, 0.0)
             + rng.normal(0, 0.01, n))
        X = np.empty((n, 0))
        real_lr = tr.lr_sequence_and_ci

        def run(divisor: float) -> dict:
            """Run the cell stages with eta^2 set to the SSE spread / divisor.

            Notes
            -----
            LR* = (SSE(g) - SSE(tau)) / eta^2, so an eta^2 far above the
            spread would make the set the whole grid and the comparison
            vacuous.
            """
            def forced(sse_seq, grid, sse_tau, n_obs, eta_hat_sq):
                spread = float(np.max(sse_seq) - np.min(sse_seq))
                return real_lr(sse_seq, grid, sse_tau, n_obs, spread / divisor)
            monkeypatch.setattr(tr, "lr_sequence_and_ci", forced)
            return tr._estimate_cell_stages("CER", y, q, X, None, n, 19, 1, "FIAR",
                                            tr.SPEC_BIVARIATE)

        a, b = run(1e4), run(1e1)
        assert a["lr"]["n_accepted_robust"] != b["lr"]["n_accepted_robust"], \
            "the LR set did not move; the test cannot demonstrate independence"
        assert a["rel"]["delta_beta_p_one_sided"] == b["rel"]["delta_beta_p_one_sided"]
        assert a["rel"]["delta_beta"] == b["rel"]["delta_beta"]


class TestFullSupportAcceptanceIsFlagged:
    """Check that a set accepting every candidate is flagged.

    Such a set has failed to localise the threshold; a flag says so, where
    a hull would read like an interval spanning the whole support.
    """

    def test_flag_is_true_when_everything_is_accepted(self) -> None:
        grid = np.linspace(0.005, 0.02, 50)
        sse = np.full(50, 10.0)          # flat profile -> LR == 0 everywhere
        out = tr.lr_sequence_and_ci(sse, grid, 10.0, 1000, 1.0)
        assert out["covers_full_support_robust"] is True
        assert out["n_accepted_robust"] == 50
        assert out["n_components_robust"] == 1

    def test_flag_is_false_when_something_is_rejected(self) -> None:
        grid = np.linspace(0.005, 0.02, 50)
        sse = np.full(50, 10.0)
        sse[25] = 10.0 + 100.0           # one candidate far above the critical value
        out = tr.lr_sequence_and_ci(sse, grid, 10.0, 1000, 1.0)
        assert out["covers_full_support_robust"] is False
        assert out["n_components_robust"] == 2      # the set is split in two

    def test_a_disconnected_set_is_not_convexified(self) -> None:
        """Check that two accepted islands stay two components, not a hull."""
        grid = np.arange(50, dtype=float)
        lr_target = np.zeros(50)
        lr_target[20:30] = 99.0                     # rejected middle
        sse = 10.0 + lr_target                      # with eta2 = 1, LR == sse - 10
        out = tr.lr_sequence_and_ci(sse, grid, 10.0, 1000, 1.0)
        comps = out["components_robust"]
        assert len(comps) == 2
        assert comps[0][1] < 20 <= comps[1][0]
        assert out["n_accepted_robust"] == 40       # a hull would imply 50


class TestBoundsAreExportedWithWhatQualifiesThem:
    def test_summary_carries_the_bounds_and_every_qualifier(self) -> None:
        """Check that the summary carries the bounds with their qualifiers.

        hansen_lr_set_low and hansen_lr_set_high are Hansen-style outer bounds. The
        component count and the two flags say when the bounds are not an
        interval and when they span the whole admissible support.
        """
        results = {o: dict(
            outcome=o, outcome_label=o, sample_definition="s", n_tracts=10,
            estimation_ok=True, model_specification="fully_switching",
            fiar_definition="CBO", outcome_h3_verdict=tr.H3_VERDICT_NO_THRESHOLD,
        ) for o in tr.H3_OUTCOMES}
        cols = set(tr.build_h3_summary(list(results.values()), "smoke", 100, 42).columns)
        required = {"hansen_lr_set_method", "hansen_lr_set_confidence_level", "hansen_lr_set_ok",
                    "hansen_lr_set_failure_reason", "hansen_lr_set_low", "hansen_lr_set_high",
                    "hansen_lr_set_n_accepted", "hansen_lr_set_n_components",
                    "hansen_lr_set_disconnected", "hansen_lr_set_covers_full_support",
                    # hansen_lr_set_* qualifies the Hansen comparison set. The
                    # primary set is the HLS grid bootstrap, so its status
                    # travels in the same row.
                    "hls_ok", "hls_failure_reason"}
        missing = required - cols
        assert not missing, f"the summary drops qualifiers of the two sets: {sorted(missing)}"

    def test_the_set_itself_is_still_exported_as_a_set(self) -> None:
        """Check that the per-candidate flags still reach the LR profile.

        The bounds summarise the set and do not replace it, so a
        disconnected set stays recoverable exactly.
        """
        # Every part of the decomposed estimator, not just its entry point.
        src = "\n".join(inspect.getsource(f) for f in tr._CELL_ESTIMATOR_PARTS)
        assert "accepted_robust" in src, \
            "the per-candidate accepted flags no longer reach the LR profile"
        out = tr.lr_sequence_and_ci(np.array([10.0, 10.0, 60.0, 10.0, 10.0]),
                                    np.arange(5, dtype=float), 10.0, 1000, 1.0)
        # The bounds span the gap, and the flags say the gap is there.
        assert (out["hansen_lr_set_low"], out["hansen_lr_set_high"]) == (0.0, 4.0)
        assert out["n_components_robust"] == 2
        assert out["disconnected_robust"] is True
        assert out["n_accepted_robust"] == 4        # the bounds imply 5
        assert int(out["accepted_robust"][2]) == 0
