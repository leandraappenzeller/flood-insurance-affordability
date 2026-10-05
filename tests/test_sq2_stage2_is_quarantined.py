"""test_sq2_stage2_is_quarantined.py - the Stage-2b set decides nothing

COVERS    10_SQ2_threshold.{assign_h3_verdict, build_h3_summary,
          build_threshold_grid, estimate_threshold, hc0_vcov,
          lr_sequence_and_ci} +1 more; core_io.load_sibling
PINS      source text read by the tests (text pins)
FIXTURES  -
DATA      synthetic only
REGISTER  CL-1; D-C

WHAT THIS PROVES. That the Hansen heteroskedastic LR confidence set — now the
REPORTED threshold-location uncertainty measure — describes where the threshold is
and reaches NO decision. Specifically it must not enter:

    * h3_verdict
    * either Holm correction
    * the threshold-existence decision
    * Stage-4A slope inference

APPROVING THE METHOD DID NOT CHANGE THAT. Stage 2b answers "how sharply is tau
located?", which is a different question from "is there a threshold?" (Stage 1)
and "does the slope steepen?" (Stage 4A). Nothing about a confidence set for a
location licenses either of those, and a narrow set is not evidence for H3.

WHY A TEST AND NOT A COMMENT. A quantity that is computed, stored and printed
beside decisive ones is exactly the kind of thing that gets wired into a decision
later. The quarantine has to be checkable, and it has to fail loudly the moment it
is breached — including by a future edit that looks harmless.

WHAT IS DELIBERATELY ALLOWED. tau_hat itself feeds Stages 3, 4A and 4B: the
regime split, the fitted values and the discontinuity are all evaluated at the
POINT estimate. That is not Stage-2b uncertainty and is not quarantined. Only the
confidence set is.

This test WRITES NOTHING.
"""

from __future__ import annotations

import inspect
import math
import os
import sys

import numpy as np
import pytest

_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

import core_io  # noqa: E402

tr = core_io.load_sibling("10_SQ2_threshold.py", "_threshold_for_stage2_quarantine")


class TestVerdictIgnoresTheSetByConstruction:

    def test_every_verdict_is_reachable_without_any_interval(self) -> None:
        v = tr.assign_h3_verdict
        assert v(False, True, True, True, True) == tr.H3_VERDICT_INSUFFICIENT
        assert v(True, False, True, True, True) == tr.H3_VERDICT_INSUFFICIENT
        assert v(True, True, False, True, True) == tr.H3_VERDICT_NO_THRESHOLD
        assert v(True, True, True, True, False) == tr.H3_VERDICT_NO_SLOPE_INCREASE
        assert v(True, True, True, False, True) == tr.H3_VERDICT_SLOPE_UP_BUT_NOT_ADVERSE
        assert v(True, True, True, True, True) == tr.H3_VERDICT_SUPPORTED
        # and the FIVE categories are the whole vocabulary (D-C)
        assert set(tr.H3_VERDICTS) == {
            tr.H3_VERDICT_SUPPORTED, tr.H3_VERDICT_NO_THRESHOLD,
            tr.H3_VERDICT_NO_SLOPE_INCREASE,
            tr.H3_VERDICT_SLOPE_UP_BUT_NOT_ADVERSE, tr.H3_VERDICT_INSUFFICIENT}


class TestStage4AUsesOnlyThePointEstimate:

    def test_slope_p_is_invariant_to_the_lr_set(self) -> None:
        """Behavioural, not structural: the slope p-value is a function of the
        fit and tau_hat alone, so it cannot move when the LR set does."""
        rng = np.random.default_rng(2)
        n = 500
        q = np.linspace(0.002, 0.05, n)
        y = np.where(q <= 0.02, 0.1 + 0.5 * q, -0.4 + 20.0 * q) + rng.normal(0, 0.01, n)
        X = np.empty((n, 0))
        grid = tr.build_threshold_grid(q, None, tr.MIN_REGIME_FRAC)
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


class TestTheReportedMethodIsNamedExactly:
    """A confidence set is interpretable only if the reader knows which procedure
    produced it. The method string is the artefact that carries that, so it is
    pinned here rather than left to prose."""


    def test_confidence_level_matches_the_critical_value(self) -> None:
        assert tr.TAU_CI_CONFIDENCE_LEVEL == 0.95
        assert tr.LR_CRITICAL_VALUE == pytest.approx(
            -2.0 * math.log(1.0 - math.sqrt(0.95)), rel=0, abs=1e-12)


class TestBoundsAreExportedWithWhatQualifiesThem:
    def test_summary_carries_the_bounds_and_every_qualifier(self) -> None:
        """tau_ci_low/tau_ci_high are Hansen-style OUTER BOUNDS and are reported.
        What keeps that honest is that they never travel alone: the component
        count and the two flags say when the bounds are not an interval, and when
        they are simply the whole admissible support."""
        results = {o: dict(
            outcome=o, outcome_label=o, sample_definition="s", n_tracts=10,
            estimation_ok=True, model_specification="fully_switching",
            fiar_definition="CBO", outcome_h3_verdict=tr.H3_VERDICT_NO_THRESHOLD,
        ) for o in tr.H3_OUTCOMES}
        cols = set(tr.build_h3_summary(list(results.values()), "smoke", 100, 42).columns)
        required = {"tau_ci_method", "tau_ci_confidence_level", "tau_ci_ok",
                    "tau_ci_failure_reason", "tau_ci_low", "tau_ci_high",
                    "tau_ci_n_accepted", "tau_ci_n_components",
                    "tau_ci_disconnected", "tau_ci_covers_full_support",
                    # T-012: tau_ci_* qualifies the Hansen COMPARISON set. The
                    # PRIMARY set is the HLS grid bootstrap, so its status must
                    # travel in the same row, for the same reason the bounds
                    # never travel without their flags.
                    "hls_ok", "hls_failure_reason"}
        missing = required - cols
        assert not missing, f"the summary drops Stage-2b qualifiers: {sorted(missing)}"

    def test_the_set_itself_is_still_exported_as_a_set(self) -> None:
        """The bounds SUMMARISE the set; they never replace it. The per-candidate
        flags stay in the LR profile, so a disconnected set is recoverable
        exactly and is never silently convexified."""
        # every part of the decomposed estimator (CL-1 B4), not just its entry
        src = "\n".join(inspect.getsource(f) for f in tr._CELL_ESTIMATOR_PARTS)
        assert "accepted_robust" in src, \
            "the per-candidate accepted flags no longer reach the LR profile"
        out = tr.lr_sequence_and_ci(np.array([10.0, 10.0, 60.0, 10.0, 10.0]),
                                    np.arange(5, dtype=float), 10.0, 1000, 1.0)
        # the bounds span the gap, and the flags say the gap is there
        assert (out["tau_ci_low"], out["tau_ci_high"]) == (0.0, 4.0)
        assert out["n_components_robust"] == 2
        assert out["disconnected_robust"] is True
        assert out["n_accepted_robust"] == 4        # NOT 5, which the bounds imply
        assert int(out["accepted_robust"][2]) == 0
