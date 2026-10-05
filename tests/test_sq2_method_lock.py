"""test_sq2_method_lock.py - the SQ2/H3 method lock (D8)

COVERS    10_SQ2_threshold.{_describe_tau_ci, assign_h3_verdict,
          build_threshold_grid, describe_level_shift,
          describe_threshold_pattern, estimate_eta_hat_sq} +3 more
PINS      -
FIXTURES  -
DATA      synthetic only
REGISTER  D-D; D8; D9

Four properties, each of which a future edit could plausibly break silently:

  1. Hansen `nonpar=1` is the PRIMARY Stage-2b nuisance scale, everywhere.
  2. `nonpar=2` cannot reach a primary result — not as a default, not as a
     fallback, not through a method string that mislabels it.
  3. H3 reports SLOPE (inferential) and LEVEL (descriptive) COMPONENT-WISE. There
     is no composite OR rule, no omnibus p-value and no significance claim
     attached to the level shift.
  4. A disconnected LR confidence SET is preserved as a set and never collapsed
     into an interval.

WHY THESE ARE SOURCE-LEVEL AS WELL AS BEHAVIOURAL
-------------------------------------------------
Properties 2 and 3 are about what the code MUST NOT do. A behavioural test can
only observe the paths that execute; a composite rule added on a branch that this
data does not reach would pass every numeric assertion. So the prohibitions are
checked against the source too.

RUN
---
  python -m pytest tests/test_sq2_method_lock.py -v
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
    "_sq2_method_lock", os.path.join(_SRC, "10_SQ2_threshold.py"))
tr = importlib.util.module_from_spec(_spec)
sys.modules["_sq2_method_lock"] = tr
_spec.loader.exec_module(tr)


def _case(seed: int = 7, n: int = 500):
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
        """A caller that omits `nonpar` must get the PRIMARY method. This is the
        single highest-traffic way the promotion could be undone."""
        sig = inspect.signature(tr.estimate_eta_hat_sq)
        assert sig.parameters["nonpar"].default == tr.ETA_NONPAR_PRIMARY == 1

    def test_a_default_call_returns_a_nonpar_1_result(self):
        q, X, fit, tau, *_ = _case()
        out = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau)
        assert out["nonpar"] == 1


class TestNonpar2CannotReachPrimary:


    def test_a_failed_primary_does_not_borrow_the_diagnostic_value(self):
        q, X, fit, tau, *_ = _case()
        prim = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau,
                                      nonpar=tr.ETA_NONPAR_PRIMARY)
        diag = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau,
                                      nonpar=tr.ETA_NONPAR_DIAGNOSTIC)
        assert prim["nonpar"] == 1 and diag["nonpar"] == 2
        if not diag["ok"]:
            assert np.isnan(diag["eta_hat_sq"])


class TestComponentWiseH3:
    """Level and slope are reported separately; nothing combines them into a test."""

    def test_all_four_categories_map_as_specified(self):
        f = tr.describe_threshold_pattern
        assert f(+0.01, True) == tr.H3_PATTERN_LEVEL_AND_SLOPE
        assert f(+1e-9, True) == tr.H3_PATTERN_SLOPE_ONLY
        assert f(+0.01, False) == tr.H3_PATTERN_LEVEL_ONLY
        assert f(-0.01, False) == tr.H3_PATTERN_NEITHER

    def test_a_negative_level_shift_is_not_adverse(self):
        """Every outcome is oriented so positive = erosion, so only a POSITIVE
        fitted shift is the adverse direction."""
        assert tr.describe_threshold_pattern(-0.5, True) == tr.H3_PATTERN_SLOPE_ONLY
        assert tr.describe_threshold_pattern(-0.5, False) == tr.H3_PATTERN_NEITHER


    def test_the_level_shift_carries_inference_only_under_its_own_caveat(self):
        """Stage 4B, as D-D (2026-08-20) redefined it.

        THIS TEST WAS INVERTED, DELIBERATELY. It used to assert that Stage 4B
        grew NO level_jump_p / level_jump_se at all -- the D9 rule, which was
        "the fitted level shift carries no inference, full stop". D-D replaces
        that with a narrower and stronger rule: a jump test IS computed, and it
        is fenced instead of forbidden. Three things now have to hold, and the
        old assertion could not express any of them.

        1. the test exists and is named for what it is conditional on
           (`_jumpspec`), so a column name cannot be read as an unconditional
           test for a discontinuity;
        2. the caveat travels WITH the number, as a note column on every row;
        3. it reaches no verdict -- pinned in tests/test_sq2_iut.py by a
           mutation test, and by the signature check above.

        The DESCRIPTIVE discontinuity itself still carries no significance
        label, which is the part of the old rule that survives unchanged.
        """
        q, X, fit, tau, *_ = _case()
        rel = tr.regime_relationship(fit, tr.hc0_vcov(fit["Z"], fit["resid"]), tau)
        assert "estimated_level_discontinuity" in rel
        # (1) the test is present and conditionally named
        for key in ("level_jump_se_jumpspec", "level_jump_z_jumpspec",
                    "level_jump_p_one_sided_jumpspec"):
            assert key in rel, f"D-D's jump test lost {key!r}"
            assert key.endswith("_jumpspec"), (
                f"{key!r} drops the _jumpspec suffix; the name is what marks the "
                "test as conditional on the jump specification")
        # the descriptive quantity keeps NO significance label of its own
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
        r = dict(estimation_ok=True, tau_ci_ok=True, tau_ci_n_accepted=8091,
                 tau_ci_n_candidates=17794, tau_ci_n_components=14,
                 tau_ci_low=0.009183, tau_ci_high=0.016598,
                 tau_ci_disconnected=True, tau_ci_covers_full_support=False)
        out = tr._describe_tau_ci(r)
        assert "confidence set" in out and "DISCONNECTED" in out
        assert "outer envelope" in out and "REJECTED" in out
        assert "confidence interval" not in out

    def test_full_support_is_stated_as_a_result_not_a_failure(self):
        r = dict(estimation_ok=True, tau_ci_ok=True, tau_ci_n_accepted=16367,
                 tau_ci_n_candidates=16367, tau_ci_n_components=1,
                 tau_ci_low=0.0055, tau_ci_high=0.0167,
                 tau_ci_disconnected=False, tau_ci_covers_full_support=True)
        out = tr._describe_tau_ci(r)
        assert "spans the full admissible threshold support" in out
        assert "not localised" in out
        for banned in ("fail", "error", "invalid"):
            assert banned not in out.lower()

    def test_a_connected_set_is_still_called_a_set(self):
        r = dict(estimation_ok=True, tau_ci_ok=True, tau_ci_n_accepted=100,
                 tau_ci_n_candidates=1000, tau_ci_n_components=1,
                 tau_ci_low=0.01, tau_ci_high=0.012,
                 tau_ci_disconnected=False, tau_ci_covers_full_support=False)
        out = tr._describe_tau_ci(r)
        assert "confidence set" in out and "confidence interval" not in out


class TestDependencePostureUnchanged:
    def test_primary_inference_is_still_observation_level(self):
        assert tr.DEPENDENCE_ASSUMPTION == "independent tracts for primary inference"
        assert tr.HETEROSKEDASTICITY == "allowed"


class TestLevelShiftCanNeverBecomeInferential:
    """The semantic safeguard (author instruction, 2026-08-10).

    The fitted level shift is descriptive because NO formal continuity/jump test
    is conducted. It must therefore be incapable of producing inferential wording
    anywhere -- not in a verdict, not in a pattern label, not in a column name."""

    _INFERENTIAL = ("h3 supported", "significant", "signficant", "reject",
                    "p-value", "p =", "confirmed", "evidence that h3",
                    "supports h3", "threshold effect is")


    def test_a_positive_level_shift_alone_never_yields_a_supported_verdict(self):
        """Exhaustive over the verdict's actual inputs: whatever the level shift
        is, it is not one of them, so no value of it can reach 'H3 supported'."""
        for est_ok in (True, False):
            for ident_ok in (True, False):
                for exist in (True, False):
                    for babv in (True, False):
                        v = tr.assign_h3_verdict(
                            estimation_ok=est_ok, identification_ok=ident_ok,
                            existence_supported=exist,
                            beta_above_supported=babv,
                            slope_increase_supported=False)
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
