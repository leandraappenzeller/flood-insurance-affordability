"""Tests for the SQ2/H3 method choices of 10_SQ2_threshold.py.

The tests pin five properties that an edit could break silently. Hansen
nonpar=1 is the primary Stage-2b nuisance scale, and nonpar=2 cannot reach
a primary result. H3 reports the slope (inferential) and the level shift
(descriptive) component-wise, with no composite rule. A disconnected LR
confidence set stays a set and is never collapsed into an interval.
Primary inference treats tracts as independent and allows
heteroskedasticity.

Notes
-----
Synthetic data only. Where a property is a prohibition, the tests also
inspect function signatures, because a behavioural test sees only the
branches that run.
"""

from __future__ import annotations

import importlib.util
import inspect
import os
import sys

import numpy as np

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
sys.path.insert(0, _ROOT)
sys.path.insert(0, _SRC)

_spec = importlib.util.spec_from_file_location(
    "_sq2_method_lock", os.path.join(_SRC, "analysis", "10_SQ2_threshold.py"))
tr = importlib.util.module_from_spec(_spec)
sys.modules["_sq2_method_lock"] = tr
_spec.loader.exec_module(tr)


def _case(seed: int = 7, n: int = 500):
    """Fit a threshold model to synthetic data with a break at q = 0.012."""
    rng = np.random.default_rng(seed)
    q = rng.uniform(0.002, 0.030, n)
    y = np.where(q <= 0.012, 0.1 + 2.0 * q, 0.25 + 0.5 * q) + rng.normal(0, 0.02, n)
    X = np.empty((n, 0))
    grid = tr.build_threshold_grid(q, None, tr.MIN_REGIME_FRAC)
    tau, sse_seq, fit = tr.estimate_threshold(y, q, X, grid)
    return q, X, fit, tau, sse_seq, grid


# ===========================================================================
class TestNonpar1IsPrimary:
    def test_the_constants_say_so(self):
        assert tr.ETA_NONPAR_PRIMARY == tr.ETA_NONPAR_QUADRATIC == 1
        assert tr.ETA_NONPAR_DIAGNOSTIC == tr.ETA_NONPAR_KERNEL == 2

    def test_the_default_argument_is_the_quadratic(self):
        """Give a caller that omits `nonpar` the primary method."""
        sig = inspect.signature(tr.estimate_eta_hat_sq)
        assert sig.parameters["nonpar"].default == tr.ETA_NONPAR_PRIMARY == 1

    def test_a_default_call_returns_a_nonpar_1_result(self):
        q, X, fit, tau, *_ = _case()
        out = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau)
        assert out["nonpar"] == 1


class TestNonpar2CannotReachPrimary:


    def test_each_call_reports_its_own_method(self):
        q, X, fit, tau, *_ = _case()
        prim = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau,
                                      nonpar=tr.ETA_NONPAR_PRIMARY)
        diag = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau,
                                      nonpar=tr.ETA_NONPAR_DIAGNOSTIC)
        assert prim["nonpar"] == 1 and diag["nonpar"] == 2

    def test_a_failed_primary_does_not_borrow_the_diagnostic_value(self):
        """Return NaN from a failed primary, never a nonpar=2 value.

        Equal regime coefficients make the regime gap zero, so g1 is zero at
        the threshold and the quadratic method fails.
        """
        q, X, fit, tau, *_ = _case()
        same = np.zeros_like(fit["coef"])
        prim = tr.estimate_eta_hat_sq(q, X, same, fit["resid"], tau,
                                      nonpar=tr.ETA_NONPAR_PRIMARY)
        assert not prim["ok"]
        assert prim["nonpar"] == 1
        assert np.isnan(prim["eta_hat_sq"])
        assert prim["failure_reason"]


class TestComponentWiseH3:
    """Level and slope are reported separately; nothing combines them into a test."""

    def test_all_four_categories_map_as_specified(self):
        f = tr.describe_threshold_pattern
        assert f(+0.01, True) == tr.H3_PATTERN_LEVEL_AND_SLOPE
        assert f(+1e-9, True) == tr.H3_PATTERN_SLOPE_ONLY
        assert f(+0.01, False) == tr.H3_PATTERN_LEVEL_ONLY
        assert f(-0.01, False) == tr.H3_PATTERN_NEITHER

    def test_a_negative_level_shift_is_not_adverse(self):
        """Treat only a positive shift as adverse; positive means erosion."""
        assert tr.describe_threshold_pattern(-0.5, True) == tr.H3_PATTERN_SLOPE_ONLY
        assert tr.describe_threshold_pattern(-0.5, False) == tr.H3_PATTERN_NEITHER


    def test_the_level_shift_carries_inference_only_under_its_own_caveat(self):
        """Fence the Stage 4B jump test instead of forbidding it.

        Three things must hold. The test is named for what it is conditional
        on (`_jumpspec`), so a column cannot be read as an unconditional test
        for a discontinuity. The caveat travels with the number. The test
        reaches no verdict (also pinned by a mutation test in
        tests/test_sq2_iut.py). The descriptive discontinuity itself carries
        no significance label.
        """
        q, X, fit, tau, *_ = _case()
        rel = tr.regime_relationship(fit, tr.hc0_vcov(fit["Z"], fit["resid"]), tau)
        assert "estimated_level_discontinuity" in rel
        # (1) the test is present and conditionally named
        for key in ("level_jump_se_jumpspec", "level_jump_z_jumpspec",
                    "level_jump_p_one_sided_jumpspec"):
            assert key in rel, f"D-D's jump test lost {key!r}"
        # no jump-test key without the suffix, which marks it as conditional
        unmarked = [k for k in rel
                    if k.startswith("level_jump_") and not k.endswith("_jumpspec")]
        assert not unmarked, f"{unmarked} drop the _jumpspec suffix"
        # the descriptive quantity keeps no significance label of its own
        assert not any(k.startswith("estimated_level_discontinuity_")
                       and k.endswith(("_p", "_se", "_ci_low", "_ci_high"))
                       for k in rel)
        # (2) the caveat exists and names both limitations
        note = tr.LEVEL_JUMP_NOTE.lower()
        assert "not a test for the presence of a discontinuity" in note
        assert "kink" in note
        # (3) the verdict cannot see it
        assert not [p for p in inspect.signature(tr.assign_h3_verdict).parameters
                    if "jump" in p or "level" in p]


class TestConfidenceSetIsNotCollapsed:
    def test_the_readout_calls_a_disconnected_set_a_SET(self):
        r = dict(estimation_ok=True, hansen_lr_set_ok=True, hansen_lr_set_n_accepted=8091,
                 hansen_lr_set_n_candidates=17794, hansen_lr_set_n_components=14,
                 hansen_lr_set_low=0.009183, hansen_lr_set_high=0.016598,
                 hansen_lr_set_disconnected=True, hansen_lr_set_covers_full_support=False)
        out = tr._describe_tau_ci(r)
        assert "confidence set" in out and "disconnected" in out
        assert "outer envelope" in out and "rejected" in out
        assert "confidence interval" not in out

    def test_full_support_is_stated_as_a_result_not_a_failure(self):
        r = dict(estimation_ok=True, hansen_lr_set_ok=True, hansen_lr_set_n_accepted=16367,
                 hansen_lr_set_n_candidates=16367, hansen_lr_set_n_components=1,
                 hansen_lr_set_low=0.0055, hansen_lr_set_high=0.0167,
                 hansen_lr_set_disconnected=False, hansen_lr_set_covers_full_support=True)
        out = tr._describe_tau_ci(r)
        assert "spans the full admissible threshold support" in out
        assert "not localised" in out
        for banned in ("fail", "error", "invalid"):
            assert banned not in out.lower()

    def test_a_connected_set_is_still_called_a_set(self):
        r = dict(estimation_ok=True, hansen_lr_set_ok=True, hansen_lr_set_n_accepted=100,
                 hansen_lr_set_n_candidates=1000, hansen_lr_set_n_components=1,
                 hansen_lr_set_low=0.01, hansen_lr_set_high=0.012,
                 hansen_lr_set_disconnected=False, hansen_lr_set_covers_full_support=False)
        out = tr._describe_tau_ci(r)
        assert "confidence set" in out and "confidence interval" not in out


class TestDependencePosture:
    def test_primary_inference_is_observation_level(self):
        assert tr.DEPENDENCE_ASSUMPTION == "independent tracts for primary inference"
        assert tr.HETEROSKEDASTICITY == "allowed"


class TestLevelShiftCanNeverBecomeInferential:
    """Keep inferential wording away from the descriptive level shift.

    The fitted level shift is descriptive, so it must not produce inferential
    wording in a verdict, a pattern label or a note.
    """

    _INFERENTIAL = ("h3 supported", "significant", "signficant", "reject",
                    "p-value", "p =", "confirmed", "evidence that h3",
                    "supports h3", "threshold effect is")


    def test_a_positive_level_shift_alone_never_yields_a_supported_verdict(self):
        """Withhold 'H3 supported' without slope evidence, over all inputs.

        The level shift is not an input of the verdict, so no value of it can
        reach a supported verdict.
        """
        for est_ok in (True, False):
            for ident_ok in (True, False):
                for exist in (True, False):
                    for babv in (True, False):
                        v = tr.assign_h3_verdict(
                            estimation_ok=est_ok, identification_ok=ident_ok,
                            existence_supported=exist,
                            beta_above_supported=babv,
                            delta_beta_supported=False)
                        assert v != tr.H3_VERDICT_SUPPORTED, (
                            "a supported verdict was reached without slope evidence")

    def test_the_level_shift_note_states_magnitude_units_and_the_caveat(self):
        note = tr.describe_level_shift(0.0332998, False)
        assert "3.33 percentage points" in note
        assert "positive level shift" in note
        assert tr.LEVEL_SHIFT_DESCRIPTIVE_CLAUSE in note
        assert "No formal evidence of post-threshold slope steepening" in note
        for banned in self._INFERENTIAL:
            assert banned not in note.lower(), f"note contains {banned!r}"

    def test_the_note_reports_a_supported_slope_without_crediting_the_level(self):
        note = tr.describe_level_shift(0.02, True)
        assert "Formal evidence of post-threshold slope steepening is detected" in note
        assert tr.LEVEL_SHIFT_DESCRIPTIVE_CLAUSE in note
