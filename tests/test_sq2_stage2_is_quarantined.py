"""
tests/test_sq2_stage2_is_quarantined.py — the provisional Stage-2 set decides nothing
=====================================================================================
WHAT THIS PROVES. That the Hansen LR confidence set — computed and exported while
the Stage-2 threshold-uncertainty method is still awaiting approval — cannot reach
any decision. Specifically it must not enter:

    * h3_verdict
    * either Holm correction
    * the threshold-existence decision
    * Stage-4A slope inference

WHY A TEST AND NOT A COMMENT. A provisional quantity that is computed, stored and
printed beside decisive ones is exactly the kind of thing that gets wired into a
decision later by someone who no longer remembers it was provisional. The
quarantine has to be checkable, and it has to fail loudly the moment it is
breached — including by a future edit that looks harmless.

WHAT IS DELIBERATELY ALLOWED. tau_hat itself feeds Stages 3, 4A and 4B: the
regime split, the fitted values and the discontinuity are all evaluated at the
POINT estimate. That is not Stage-2 uncertainty and is not quarantined. Only the
interval/set is.

This test WRITES NOTHING.
"""

from __future__ import annotations

import inspect
import os
import sys

import numpy as np
import pytest

_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

import core_io  # noqa: E402

tr = core_io.load_sibling("10_SQ2_threshold.py", "_threshold_for_stage2_quarantine")

# Every name by which the provisional Stage-2 set is known.
_STAGE2_SET_NAMES = (
    "tau_lr_n_accepted_robust", "tau_lr_n_components_robust",
    "tau_lr_components_robust", "tau_lr_covers_full_support",
    "components_robust", "components_homosk",
    "accepted_robust", "accepted_homosk",
)

# The functions that reach a decision. None of them may mention the set.
_DECIDING_FUNCTIONS = (
    "assign_h3_verdict",
    "holm_correction",
    "regime_relationship",
    "existence_test",
    "compute_weak_id_flags",
)


class TestDecidingFunctionsCannotSeeTheSet:
    @pytest.mark.parametrize("fname", _DECIDING_FUNCTIONS)
    def test_source_never_mentions_the_stage2_set(self, fname: str) -> None:
        src = inspect.getsource(getattr(tr, fname))
        found = [nm for nm in _STAGE2_SET_NAMES if nm in src]
        assert not found, (
            f"{fname}() references the PROVISIONAL Stage-2 confidence set {found}. "
            "That set is awaiting methodological approval and must reach no "
            "decision — not the verdict, not a Holm family, not existence, not "
            "the slope test.")

    @pytest.mark.parametrize("fname", _DECIDING_FUNCTIONS)
    def test_signature_takes_no_interval_argument(self, fname: str) -> None:
        params = list(inspect.signature(getattr(tr, fname)).parameters)
        suspicious = [p for p in params
                      if ("ci" in p.lower().split("_") or "interval" in p.lower()
                          or "lr_set" in p.lower())]
        assert not suspicious, f"{fname}() takes an interval-shaped argument: {suspicious}"


class TestVerdictIgnoresTheSetByConstruction:
    def test_verdict_depends_on_exactly_four_booleans(self) -> None:
        """The verdict cannot read an interval because it receives only the four
        decision inputs. Asserted on the signature so that widening it is a
        deliberate act that fails here first."""
        params = list(inspect.signature(tr.assign_h3_verdict).parameters)
        assert params == ["estimation_ok", "identification_ok",
                          "existence_supported", "slope_increase_supported"]

    def test_every_verdict_is_reachable_without_any_interval(self) -> None:
        v = tr.assign_h3_verdict
        assert v(False, True, True, True) == tr.H3_VERDICT_INSUFFICIENT
        assert v(True, False, True, True) == tr.H3_VERDICT_INSUFFICIENT
        assert v(True, True, False, True) == tr.H3_VERDICT_NO_THRESHOLD
        assert v(True, True, True, False) == tr.H3_VERDICT_NO_SLOPE_INCREASE
        assert v(True, True, True, True) == tr.H3_VERDICT_SUPPORTED
        # and the four categories are the whole vocabulary
        assert set(tr.H3_VERDICTS) == {
            tr.H3_VERDICT_SUPPORTED, tr.H3_VERDICT_NO_THRESHOLD,
            tr.H3_VERDICT_NO_SLOPE_INCREASE, tr.H3_VERDICT_INSUFFICIENT}


class TestStage4AUsesOnlyThePointEstimate:
    def test_regime_relationship_takes_tau_hat_not_a_set(self) -> None:
        params = list(inspect.signature(tr.regime_relationship).parameters)
        assert params == ["fit", "vcov", "tau_hat"]

    def test_slope_p_is_invariant_to_the_lr_set(self) -> None:
        """Behavioural, not structural: the slope p-value is a function of the
        fit and tau_hat alone, so it cannot move when the LR set does."""
        rng = np.random.default_rng(2)
        n = 500
        q = np.linspace(0.002, 0.05, n)
        y = np.where(q <= 0.02, 0.1 + 0.5 * q, -0.4 + 20.0 * q) + rng.normal(0, 0.01, n)
        X = np.empty((n, 0))
        grid = tr.build_threshold_grid(q, tr.TRIM_FRACTION, None, tr.MIN_REGIME_FRAC)
        tau, sse_seq, fit = tr.estimate_threshold(y, q, X, grid)
        vcov = tr.hc0_vcov(fit["Z"], fit["resid"])
        p_a = tr.regime_relationship(fit, vcov, tau)["slope_p_one_sided"]
        # Recompute the LR set under deliberately different eta^2 values; the set
        # moves, the slope inference must not. The two etas are chosen relative to
        # the OBSERVED SSE spread: LR* = (SSE(g) - SSE(tau))/eta^2, so an eta far
        # above the spread makes the set the whole grid and the comparison vacuous.
        spread = float(np.max(sse_seq) - np.min(sse_seq))
        lr_a = tr.lr_sequence_and_ci(sse_seq, grid, fit["sse"], n, spread / 1e4)
        lr_b = tr.lr_sequence_and_ci(sse_seq, grid, fit["sse"], n, spread / 1e1)
        assert lr_a["n_accepted_robust"] != lr_b["n_accepted_robust"], \
            "the LR set did not move; the test cannot demonstrate independence"
        p_b = tr.regime_relationship(fit, vcov, tau)["slope_p_one_sided"]
        assert p_a == p_b


class TestFullSupportAcceptanceIsFlagged:
    """When the criterion accepts EVERY admissible candidate it has failed to
    localise the threshold. That must surface as a flag, never as a hull that
    reads like a confidence interval spanning the whole support."""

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
        """The central property: two accepted islands separated by a rejected
        gap must be reported as two components, and the rejected gap must NOT be
        swallowed by a hull."""
        grid = np.arange(50, dtype=float)
        lr_target = np.zeros(50)
        lr_target[20:30] = 99.0                     # rejected middle
        sse = 10.0 + lr_target                      # with eta2 = 1, LR == sse - 10
        out = tr.lr_sequence_and_ci(sse, grid, 10.0, 1000, 1.0)
        comps = out["components_robust"]
        assert len(comps) == 2
        assert comps[0][1] < 20 <= comps[1][0]
        assert out["n_accepted_robust"] == 40       # NOT 50, which a hull would imply


class TestNoFinalCiLabelInThesisFacingOutput:
    def test_tau_ci_method_announces_provisional_status(self) -> None:
        assert "PROVISIONAL" in tr.TAU_CI_METHOD
        assert "not yet approved" in tr.TAU_CI_METHOD

    def test_no_column_is_named_like_a_settled_confidence_interval(self) -> None:
        """`tau_ci_low` / `tau_ci_high` would read as a final CI. The exported
        names say `lr_set`, and `tau_ci_method` is the one `tau_ci_*` key —
        it carries the disclaimer rather than a number."""
        results = {o: dict(
            outcome=o, outcome_label=o, sample_definition="s", n_tracts=10,
            estimation_ok=True, model_specification="fully_switching",
            fiar_definition="CBO", outcome_h3_verdict=tr.H3_VERDICT_NO_THRESHOLD,
        ) for o in tr.H3_OUTCOMES}
        cols = set(tr.build_h3_summary(results, "smoke", 100, 42).columns)
        assert "tau_ci_low" not in cols and "tau_ci_high" not in cols
        assert "tau_ci_method" in cols
        # The accepted set is exported AS A SET.
        assert {"tau_lr_n_accepted_robust", "tau_lr_n_components_robust",
                "tau_lr_components_robust", "tau_lr_covers_full_support"} <= cols
        # And NO bound-pair column may exist: a (lo, hi) pair IS the convex hull,
        # whatever it is called, and the hull asserts coverage the criterion did
        # not grant when the set is disconnected.
        for c in cols:
            assert not c.endswith("_95ci"), f"{c} claims a 95% interval"
            assert not (c.startswith("tau_lr_set_low") or c.startswith("tau_lr_set_high")), \
                f"{c} is a hull bound; the accepted set must not be convexified"
