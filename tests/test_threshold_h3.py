"""
tests/test_threshold_h3.py — Unit tests for the H3 analytical core of
src/10_SQ2_threshold.py
=======================================================================
Covers the pieces added for the H3 refactor (see the "H3 ANALYTICAL CORE"
section of the production module): the two-sided bootstrap slope-change test
that re-searches tau per draw, the shape classifier, the six-category verdict,
the weak-identification diagnostics, the readable-unit conversions, and the
plus-one bootstrap p-value. Several of the Section-17 required validation tests
live here (unit conversion, +/- slope change, no change, reversal, cluster
resampling, plus-one p never zero, narrative consistency).

Imports the real module by file path, exactly like tests/test_threshold.py.

This file was called test_threshold_h4.py until 2026-07-28. Its CONTENT already
tested H3 — the hypothesis was renumbered H4 -> H3 in the production module and
the tests followed — so only the filename was still saying H4. Pytest collects by
the `test_*.py` pattern, so the rename changes which name appears in the report
and nothing about which tests run.
"""

from __future__ import annotations

import importlib.util
import os

import numpy as np
import pytest

_MODULE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "10_SQ2_threshold.py"
)
_spec = importlib.util.spec_from_file_location("threshold_reg_h3", _MODULE_PATH)
assert _spec is not None and _spec.loader is not None
tr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tr)


def _synth_threshold(n=3000, gamma_true=0.012, beta1=0.3, beta2=4.0,
                     alpha1=0.0, alpha2=0.0, noise_sd=0.0015, n_clusters=50, seed=7):
    """(y, q, X, w, cluster_ids) with a KNOWN threshold and known slopes.
    Cluster ids are county-like blocks so bootstrap resampling has structure."""
    rng = np.random.default_rng(seed)
    q = rng.uniform(0.001, 0.03, n)
    d = (q <= gamma_true).astype(float)
    y = d * (alpha1 + beta1 * q) + (1 - d) * (alpha2 + beta2 * q) + rng.normal(0, noise_sd, n)
    X = np.empty((n, 0))
    w = np.ones(n)
    cluster_ids = np.array([f"c{i % n_clusters:03d}" for i in range(n)])
    return y, q, X, w, cluster_ids


# =============================================================
# Unit conversion (Section 17.10)
# =============================================================
class TestUnitConversion:
    def test_fiar_ratio_to_percent(self):
        assert tr.fiar_ratio_to_pct(0.0100) == pytest.approx(1.00)
        assert tr.fiar_ratio_to_pct(0.0125) == pytest.approx(1.25)

    def test_outcome_ratio_to_pp(self):
        assert tr.outcome_ratio_to_pp(0.01) == pytest.approx(1.00)
        assert tr.outcome_ratio_to_pp(-0.023) == pytest.approx(-2.30)

    def test_slope_per_tenth_pp_algebra(self):
        # A 0.1pp rise in FIAR = 0.001 in ratio units; outcome moves beta*0.001 in
        # ratio units = beta*0.1 in outcome pp. So slope_per_tenth_pp(beta) == 0.1*beta.
        for beta in (-5.0, 0.0, 0.3, 4.0, 123.4):
            assert tr.slope_per_tenth_pp(beta) == pytest.approx(0.1 * beta)

    def test_slope_conversion_matches_manual_prediction(self):
        # Independent check: a below-threshold slope of 2.0 (ratio/ratio) predicts a
        # 0.2 percentage-point change in the outcome for a 0.1pp FIAR increase.
        beta = 2.0
        d_fiar_ratio = tr.FIAR_TENTH_PP_IN_RATIO           # 0.001
        d_outcome_pp = beta * d_fiar_ratio * tr.OUTCOME_RATIO_TO_PP
        assert tr.slope_per_tenth_pp(beta) == pytest.approx(d_outcome_pp)
        assert d_outcome_pp == pytest.approx(0.2)


# =============================================================
# LR critical value derivation (Task 0.6 / T7)
# =============================================================
class TestLRCriticalValue:
    def test_derived_from_conf_level(self):
        # thr_est.R L211: c1 <- -2*log(1-sqrt(conf1)); at conf1=0.95 the formula
        # yields 7.3522767 (Hansen's Table I value rounds to 7.35). The constant
        # must be the DERIVED value, not a hard-coded literal.
        import math
        assert tr.LR_CONF_LEVEL == 0.95
        expected = -2.0 * math.log(1.0 - math.sqrt(0.95))
        assert tr.LR_CRITICAL_VALUE == pytest.approx(expected, rel=0, abs=0)
        assert tr.LR_CRITICAL_VALUE == pytest.approx(7.35228, abs=5e-6)
        assert round(tr.LR_CRITICAL_VALUE, 2) == 7.35  # Hansen (2000) Table I


# =============================================================
# Shape classification (Section 17.3, 17.4, 17.5, 17.6)
# =============================================================
class TestClassifySlopeShape:
    # Signature since the one-sided switch:
    #   (beta_below, beta_above, adjusted_p_increase, adjusted_p_decrease, alpha)
    # The UPWARD labels are gated on the CONFIRMATORY p, the DOWNWARD labels on
    # the EXPLORATORY mirror. Neither direction can be licensed by the other.
    def test_no_change_when_not_significant(self):
        # Point estimate looks steeper but the adjusted test does not reject:
        # must NOT be called steeper/flatter.
        label = tr.classify_slope_shape(beta_below=0.3, beta_above=4.0,
                                        adjusted_p_increase=0.40)
        assert label == "No statistically clear slope change"

    def test_no_change_when_p_nan(self):
        assert tr.classify_slope_shape(0.3, 4.0, float("nan")) == "No statistically clear slope change"

    def test_upward_both_positive_steeper(self):
        label = tr.classify_slope_shape(0.3, 4.0, adjusted_p_increase=0.001)
        assert label.startswith("Upward slope shift")
        assert "steeper" in label

    def test_upward_negative_flattens(self):
        label = tr.classify_slope_shape(-4.0, -0.3, adjusted_p_increase=0.001)
        assert label.startswith("Upward slope shift")
        assert "flattens" in label

    def test_upward_reversal_negative_to_positive(self):
        label = tr.classify_slope_shape(-2.0, 3.0, adjusted_p_increase=0.001)
        assert "reverses from negative to positive" in label

    def test_downward_both_positive_flatter(self):
        label = tr.classify_slope_shape(4.0, 0.3, float("nan"), adjusted_p_decrease=0.001)
        assert label.startswith("Downward slope shift")
        assert "flatter" in label

    def test_downward_both_negative_steeper_down(self):
        label = tr.classify_slope_shape(-0.3, -4.0, float("nan"), adjusted_p_decrease=0.001)
        assert label.startswith("Downward slope shift")
        assert "steeper downward" in label

    def test_downward_reversal_positive_to_negative(self):
        # Distinguish a reversal from simple flattening (Section 17.6).
        label = tr.classify_slope_shape(3.0, -2.0, float("nan"), adjusted_p_decrease=0.001)
        assert "reverses from positive to negative" in label

    def test_flattening_is_about_magnitude_not_sign(self):
        # Negative diff with both slopes positive is FLATTENING, not "steeper".
        label = tr.classify_slope_shape(4.0, 0.3, float("nan"), adjusted_p_decrease=0.001)
        assert "flatter" in label and "steeper" not in label

    # --- the directional gate itself ---------------------------------------
    def test_confirmatory_p_never_licenses_a_downward_label(self):
        # A rejecting CONFIRMATORY p on a downward point estimate is the one
        # combination the one-sided design must never produce a label for: the
        # upper-tail test cannot reject when the draws sit below zero, and if a
        # caller passes that pair anyway the classifier must stay silent.
        assert tr.classify_slope_shape(4.0, 0.3, adjusted_p_increase=0.001) == \
            "No statistically clear slope change"

    def test_exploratory_p_never_licenses_an_upward_label(self):
        assert tr.classify_slope_shape(0.3, 4.0, float("nan"), adjusted_p_decrease=0.001) == \
            "No statistically clear slope change"

    def test_downward_needs_the_exploratory_p_not_the_confirmatory_one(self):
        # Before the switch a two-sided rejection plus a negative diff was enough
        # for a "Downward" label. It is not enough any more.
        assert tr.classify_slope_shape(4.0, 0.3, adjusted_p_increase=0.001,
                                       adjusted_p_decrease=0.40) == \
            "No statistically clear slope change"


# =============================================================
# Verdict logic (Section 4)
# =============================================================
class TestAssignVerdict:
    # Signature since the one-sided switch:
    #   (estimation_ok, existence_supported, slope_supported, level_jump_supported,
    #    slope_contradicted, weak_identification_hard)
    # The 5th argument used to be beta_diff, whose SIGN decided supported vs
    # contradicted. It no longer does: the confirmatory test is directional, so
    # slope_supported already carries the direction, and the opposite reading
    # arrives as its own boolean from the EXPLORATORY family.
    def test_supported_requires_existence_and_the_confirmatory_slope_result(self):
        v = tr.assign_h3_verdict(estimation_ok=True, existence_supported=True,
                                 slope_supported=True, level_jump_supported=False,
                                 slope_contradicted=False, weak_identification_hard=False)
        assert v == tr.H3_VERDICT_SUPPORTED

    def test_contradicted_comes_from_the_exploratory_flag(self):
        v = tr.assign_h3_verdict(True, True, False, False, slope_contradicted=True,
                                 weak_identification_hard=False)
        assert v == tr.H3_VERDICT_CONTRADICTED

    def test_negative_point_estimate_alone_is_not_a_contradiction(self):
        # THE behavioural change. Under the two-sided design a rejecting slope
        # test with beta_diff < 0 produced CONTRADICTED. Now a downward shift has
        # to be established by its own test; without it the verdict is the
        # honest "decomposition inconclusive", not a claim about direction.
        v = tr.assign_h3_verdict(True, True, slope_supported=False,
                                 level_jump_supported=False, slope_contradicted=False,
                                 weak_identification_hard=False)
        assert v == tr.H3_VERDICT_NO_SLOPE_CHANGE

    def test_confirmatory_support_outranks_the_exploratory_mirror(self):
        # Both cannot fire at alpha < 0.5, but precedence is fixed regardless so
        # that no ordering accident can turn support into a contradiction.
        v = tr.assign_h3_verdict(True, True, slope_supported=True, level_jump_supported=False,
                                 slope_contradicted=True, weak_identification_hard=False)
        assert v == tr.H3_VERDICT_SUPPORTED

    def test_no_slope_change_when_neither_supported(self):
        v = tr.assign_h3_verdict(True, True, slope_supported=False, level_jump_supported=False,
                                 slope_contradicted=False, weak_identification_hard=False)
        assert v == tr.H3_VERDICT_NO_SLOPE_CHANGE

    def test_no_threshold_when_existence_fails(self):
        v = tr.assign_h3_verdict(True, existence_supported=False, slope_supported=True,
                                 level_jump_supported=True, slope_contradicted=False,
                                 weak_identification_hard=False)
        assert v == tr.H3_VERDICT_NO_THRESHOLD

    def test_weak_overrides_slope_but_not_existence(self):
        v = tr.assign_h3_verdict(True, True, True, True, slope_contradicted=False,
                                 weak_identification_hard=True)
        assert v == tr.H3_VERDICT_WEAK

    def test_insufficient_when_estimation_failed(self):
        v = tr.assign_h3_verdict(estimation_ok=False, existence_supported=True,
                                 slope_supported=True, level_jump_supported=True,
                                 slope_contradicted=False, weak_identification_hard=True)
        assert v == tr.H3_VERDICT_INSUFFICIENT

    def test_direction_never_triggers_weak_downgrade(self):
        # A contradicted direction is category 2, NOT weak-id (Section 11).
        v = tr.assign_h3_verdict(True, True, False, False, slope_contradicted=True,
                                 weak_identification_hard=False)
        assert v == tr.H3_VERDICT_CONTRADICTED

    # --- T5: level-only branch, and all six precedence branches ---
    def test_level_only_when_slope_not_supported_but_jump_is(self):
        v = tr.assign_h3_verdict(True, True, slope_supported=False, level_jump_supported=True,
                                 slope_contradicted=False, weak_identification_hard=False)
        assert v == tr.H3_VERDICT_LEVEL_ONLY

    def test_slope_supported_beats_level_jump(self):
        # When both slope and level are supported, the slope verdict wins (precedence).
        v = tr.assign_h3_verdict(True, True, slope_supported=True, level_jump_supported=True,
                                 slope_contradicted=False, weak_identification_hard=False)
        assert v == tr.H3_VERDICT_SUPPORTED

    def test_contradicted_beats_level_jump(self):
        v = tr.assign_h3_verdict(True, True, slope_supported=False, level_jump_supported=True,
                                 slope_contradicted=True, weak_identification_hard=False)
        assert v == tr.H3_VERDICT_CONTRADICTED

    def test_level_only_requires_existence(self):
        # A level jump alone with existence NOT supported -> NO_THRESHOLD, never LEVEL_ONLY.
        v = tr.assign_h3_verdict(True, existence_supported=False, slope_supported=False,
                                 level_jump_supported=True, slope_contradicted=False,
                                 weak_identification_hard=False)
        assert v == tr.H3_VERDICT_NO_THRESHOLD

    def test_level_only_requires_not_weak_hard(self):
        # Hard weak-id outranks a supported level jump.
        v = tr.assign_h3_verdict(True, True, slope_supported=False, level_jump_supported=True,
                                 slope_contradicted=False, weak_identification_hard=True)
        assert v == tr.H3_VERDICT_WEAK

    def test_all_six_precedence_branches(self):
        # 1 insufficient, 2 no-threshold, 3 weak, 4 slope(up/down), 5 level-only, 6 neither.
        assert tr.assign_h3_verdict(False, True, True, True, False, True) == tr.H3_VERDICT_INSUFFICIENT
        assert tr.assign_h3_verdict(True, False, True, True, False, True) == tr.H3_VERDICT_NO_THRESHOLD
        assert tr.assign_h3_verdict(True, True, True, True, False, True) == tr.H3_VERDICT_WEAK
        assert tr.assign_h3_verdict(True, True, True, False, False, False) == tr.H3_VERDICT_SUPPORTED
        assert tr.assign_h3_verdict(True, True, False, False, True, False) == tr.H3_VERDICT_CONTRADICTED
        assert tr.assign_h3_verdict(True, True, False, True, False, False) == tr.H3_VERDICT_LEVEL_ONLY
        assert tr.assign_h3_verdict(True, True, False, False, False, False) == tr.H3_VERDICT_NO_SLOPE_CHANGE


# =============================================================
# Plus-one bootstrap p-value (Section 17.9)
# =============================================================
class TestPlusOneP:
    def test_never_exactly_zero(self):
        diffs = np.full(2000, 5.0)  # every draw strictly positive
        p = tr._plus_one_bootstrap_p(diffs, null_value=0.0)
        assert p > 0.0
        assert p == pytest.approx(2.0 / (1 + 2000))

    def test_symmetric_distribution_near_one(self):
        rng = np.random.default_rng(0)
        diffs = rng.normal(0.0, 1.0, 4000)
        p = tr._plus_one_bootstrap_p(diffs, 0.0)
        assert p > 0.5  # centered on the null -> large p

    def test_capped_at_one(self):
        diffs = np.array([-1.0, 1.0, -1.0, 1.0])  # perfectly balanced
        assert tr._plus_one_bootstrap_p(diffs, 0.0) <= 1.0

    def test_empty_is_nan(self):
        assert np.isnan(tr._plus_one_bootstrap_p(np.array([]), 0.0))

    def test_two_sided_default_is_unchanged(self):
        # The level-jump family still calls this with no side argument, so the
        # default must remain the old two-sided estimator exactly.
        rng = np.random.default_rng(11)
        diffs = rng.normal(0.4, 1.0, 1500)
        n = len(diffs)
        n_le, n_ge = int(np.sum(diffs <= 0)), int(np.sum(diffs >= 0))
        expected = min(2.0 * min((1 + n_le) / (1 + n), (1 + n_ge) / (1 + n)), 1.0)
        assert tr._plus_one_bootstrap_p(diffs, 0.0) == pytest.approx(expected)


class TestPlusOneOneSided:
    """H0: Delta-beta <= 0 vs H1: Delta-beta > 0 -- the confirmatory slope test."""

    def test_greater_is_the_lower_tail_mass(self):
        rng = np.random.default_rng(5)
        diffs = rng.normal(1.0, 1.0, 3000)
        n = len(diffs)
        expected = (1 + int(np.sum(diffs <= 0.0))) / (1 + n)
        assert tr._plus_one_bootstrap_p(diffs, 0.0, side="greater") == pytest.approx(expected)

    def test_all_positive_draws_reject_upward(self):
        diffs = np.full(999, 5.0)
        assert tr._plus_one_bootstrap_p(diffs, 0.0, side="greater") == pytest.approx(1.0 / 1000)

    def test_all_negative_draws_can_never_reject_upward(self):
        diffs = np.full(999, -5.0)
        assert tr._plus_one_bootstrap_p(diffs, 0.0, side="greater") == pytest.approx(1.0)

    def test_mirror_is_the_opposite_tail(self):
        diffs = np.full(999, -5.0)
        assert tr._plus_one_bootstrap_p(diffs, 0.0, side="less") == pytest.approx(1.0 / 1000)

    def test_two_sided_is_recoverable_from_the_two_one_sided_values(self):
        # The claim the docstring and the CSV note both make: nothing is lost by
        # storing the two one-sided p-values instead of a two-sided one.
        rng = np.random.default_rng(7)
        for diffs in (rng.normal(0.7, 1.0, 800), rng.normal(-0.7, 1.0, 800),
                      rng.normal(0.0, 1.0, 800)):
            up = tr._plus_one_bootstrap_p(diffs, 0.0, side="greater")
            dn = tr._plus_one_bootstrap_p(diffs, 0.0, side="less")
            two = tr._plus_one_bootstrap_p(diffs, 0.0)
            assert two == pytest.approx(min(1.0, 2.0 * min(up, dn)))

    def test_unknown_side_raises(self):
        with pytest.raises(ValueError, match="side must be one of"):
            tr._plus_one_bootstrap_p(np.array([1.0, 2.0]), 0.0, side="upper")

    def test_empty_is_nan_on_every_side(self):
        for side in tr.PLUS_ONE_SIDES:
            assert np.isnan(tr._plus_one_bootstrap_p(np.array([]), 0.0, side=side))


# =============================================================
# Weak-identification flags (Section 11)
# =============================================================
class TestWeakIdFlags:
    def _clean(self):
        grid = np.linspace(0.005, 0.02, 50)
        sse_seq = np.linspace(2.0, 1.0, 50)  # clear improvement (min well below null)
        return dict(tau_hat=0.012, grid=grid, sse_seq=sse_seq, sse_null=2.0,
                    tau_ci_lo=0.011, tau_ci_hi=0.013, n_low=800, n_high=1200,
                    counties_below=40, counties_above=45, boot_valid=1950, boot_requested=2000)

    def test_clean_case_no_flags(self):
        f = tr.compute_weak_id_flags(**self._clean())
        assert f["weak_identification_flag"] is False
        assert f["weak_identification_reason"] == ""
        assert f["weak_identification_hard"] is False

    def test_grid_boundary_flag_is_hard(self):
        kw = self._clean(); kw["tau_hat"] = kw["grid"][-1]
        f = tr.compute_weak_id_flags(**kw)
        assert f["threshold_at_grid_boundary"] is True
        assert f["weak_identification_hard"] is True
        assert "grid boundary" in f["weak_identification_reason"]

    def test_flat_profile_flag_is_hard(self):
        kw = self._clean(); kw["sse_seq"] = np.full(50, 2.0)  # no improvement
        f = tr.compute_weak_id_flags(**kw)
        assert f["objective_profile_flat"] is True
        assert f["weak_identification_hard"] is True

    def test_wide_ci_is_soft(self):
        kw = self._clean(); kw["tau_ci_lo"] = 0.005; kw["tau_ci_hi"] = 0.02
        f = tr.compute_weak_id_flags(**kw)
        assert f["confidence_interval_wide"] is True
        assert f["weak_identification_flag"] is True
        assert f["weak_identification_hard"] is False  # imprecision alone is not "hard"

    def test_few_counties_is_soft(self):
        kw = self._clean(); kw["counties_above"] = 3
        f = tr.compute_weak_id_flags(**kw)
        assert f["too_few_counties_above"] is True
        assert f["weak_identification_hard"] is False

    def test_excessive_bootstrap_failures(self):
        kw = self._clean(); kw["boot_valid"] = 100
        f = tr.compute_weak_id_flags(**kw)
        assert f["excessive_bootstrap_failures"] is True

    def test_multimodal_flag_requires_wide_ci_and_is_soft(self):
        # T (Task 2.4): fires only when modal share > 0.5 AND the CI is already wide;
        # it is a SOFT flag (never drives weak_identification_hard).
        kw = self._clean(); kw["tau_ci_lo"] = 0.005; kw["tau_ci_hi"] = 0.02  # wide
        kw["tau_boot_modal_share"] = 0.7
        f = tr.compute_weak_id_flags(**kw)
        assert f["bootstrap_threshold_multimodal"] is True
        assert f["weak_identification_flag"] is True
        assert f["weak_identification_hard"] is False

    def test_multimodal_not_fired_when_ci_narrow(self):
        kw = self._clean(); kw["tau_boot_modal_share"] = 0.9  # narrow CI in _clean()
        f = tr.compute_weak_id_flags(**kw)
        assert f["bootstrap_threshold_multimodal"] is False

    def test_multimodal_default_share_zero_no_flag(self):
        # Existing callers omit tau_boot_modal_share -> default 0.0 -> never fires.
        f = tr.compute_weak_id_flags(**self._clean())
        assert f["bootstrap_threshold_multimodal"] is False


# =============================================================
# Bootstrap slope-change: cluster resampling + power/calibration
# =============================================================
class TestBootstrapThresholdAndSlope:
    def test_detects_positive_slope_change(self):
        # Known upward change (beta1=0.3 -> beta2=4.0): the CONFIRMATORY one-sided
        # test should reject and the diff CI should sit above zero.
        y, q, X, w, cid = _synth_threshold(beta1=0.3, beta2=4.0, seed=11)
        res = tr.bootstrap_threshold_and_slope(
            y, q, X, w, cid,
            tr.TRIM_FRACTION, tr.MIN_REGIME_FRAC, tr.GRID_MAX_POINTS,
            n_boot=200, seed=3)
        assert res["n_valid"] > 150
        assert res["beta_diff_p_increase"] < 0.05
        assert res["beta_diff_p_decrease"] > 0.05   # the mirror must NOT fire
        assert res["beta_diff_ci_lo"] > 0  # whole CI above zero -> upward

    def test_detects_negative_slope_change(self):
        # Reverse the change: beta1 large, beta2 small -> downward. The
        # CONFIRMATORY test must NOT reject (a flattening is not evidence for
        # H3); only the EXPLORATORY mirror may.
        y, q, X, w, cid = _synth_threshold(beta1=4.0, beta2=0.3, seed=13)
        res = tr.bootstrap_threshold_and_slope(
            y, q, X, w, cid,
            tr.TRIM_FRACTION, tr.MIN_REGIME_FRAC, tr.GRID_MAX_POINTS,
            n_boot=200, seed=3)
        assert res["beta_diff_p_increase"] > 0.05
        assert res["beta_diff_p_decrease"] < 0.05
        assert res["beta_diff_ci_hi"] < 0  # whole CI below zero -> downward

    def test_one_sided_p_never_zero(self):
        y, q, X, w, cid = _synth_threshold(seed=21)
        res = tr.bootstrap_threshold_and_slope(
            y, q, X, w, cid,
            tr.TRIM_FRACTION, tr.MIN_REGIME_FRAC, tr.GRID_MAX_POINTS,
            n_boot=200, seed=1)
        assert res["beta_diff_p_increase"] > 0.0
        assert res["beta_diff_p_decrease"] > 0.0

    def test_reproducible_same_seed(self):
        y, q, X, w, cid = _synth_threshold(seed=31)
        common = dict(trim_fraction=tr.TRIM_FRACTION,
                      min_regime_frac=tr.MIN_REGIME_FRAC, grid_max_points=tr.GRID_MAX_POINTS,
                      n_boot=100, seed=99)
        r1 = tr.bootstrap_threshold_and_slope(y, q, X, w, cid, **common)
        r2 = tr.bootstrap_threshold_and_slope(y, q, X, w, cid, **common)
        assert r1["beta_diff_ci_lo"] == r2["beta_diff_ci_lo"]
        assert r1["beta_diff_p_increase"] == r2["beta_diff_p_increase"]
        assert r1["beta_diff_p_decrease"] == r2["beta_diff_p_decrease"]

    def test_cluster_rows_stay_together(self):
        # White-box: whatever counties a draw selects, every row of a selected
        # county must appear together. We can't see inside the function, so verify
        # the invariant on the resampling primitive it uses (same construction).
        cid = np.array([f"c{i % 10:02d}" for i in range(500)])
        idx_by_cluster = {c: np.flatnonzero(cid == c) for c in np.unique(cid)}
        rng = np.random.default_rng(7)
        clusters = np.unique(cid)
        drawn = rng.choice(clusters, size=len(clusters), replace=True)
        rows = np.concatenate([idx_by_cluster[c] for c in drawn])
        # Every appearance of a drawn county contributes its FULL membership.
        from collections import Counter
        cnt = Counter(cid[rows])
        for c in np.unique(drawn):
            times = int(np.sum(drawn == c))
            assert cnt[c] == times * len(idx_by_cluster[c])


# =============================================================
# Level jump at the threshold (Task 1 / T1, T2)
# =============================================================
def _delta_via_slope_inference(fit, tau):
    """delta = discontinuity from the real slope_inference() path (vcov irrelevant
    to the point estimate; a zero vcov only zeroes the SE)."""
    k = len(fit["coef"])
    vcov = np.zeros((k, k))
    return tr.slope_inference(fit, vcov, tau)


class TestLevelJump:
    def test_delta_location_invariant(self):
        # T1 (central correctness): delta = (a2-a1) + (b2-b1)*tau must be invariant
        # to the ORIGIN of the threshold variable; alpha2-alpha1 must NOT be.
        y, q, X, w, cid = _synth_threshold(alpha1=0.1, alpha2=0.5, beta1=0.3,
                                           beta2=4.0, noise_sd=0.0, seed=5)
        gamma = 0.012  # == gamma_true, so the partition matches the DGP exactly
        fit1 = tr.fit_regime_wls(y, q, X, w, gamma)
        cond1 = _delta_via_slope_inference(fit1, gamma)
        c = 0.05
        fit2 = tr.fit_regime_wls(y, q + c, X, w, gamma + c)
        cond2 = _delta_via_slope_inference(fit2, gamma + c)
        # delta invariant to within 1e-8 relative
        assert cond2["discontinuity"] == pytest.approx(cond1["discontinuity"], rel=1e-8)
        # alpha2-alpha1 is NOT the jump: it moves with the origin shift
        adiff1 = cond1["alpha2"] - cond1["alpha1"]
        adiff2 = cond2["alpha2"] - cond2["alpha1"]
        assert abs(adiff2 - adiff1) > 1e-6

    def test_bootstrap_returns_level_jump_fields(self):
        y, q, X, w, cid = _synth_threshold(seed=17)
        res = tr.bootstrap_threshold_and_slope(
            y, q, X, w, cid,
            tr.TRIM_FRACTION, tr.MIN_REGIME_FRAC, tr.GRID_MAX_POINTS,
            n_boot=100, seed=2)
        for k in ("level_jump_ci_lo", "level_jump_ci_hi", "level_jump_p_two_sided",
                  "level_jump_boot_mean"):
            assert k in res
        assert res["deltas"].shape[0] == res["n_valid"]
        assert 0.0 < res["level_jump_p_two_sided"] <= 1.0


# =============================================================
# Family 3 membership (Task 1 / T3)
# =============================================================
class TestLevelJumpFamily:
    def _results(self):
        # CER/DII pass Family 1 (threshold_supported); CDI does not. Co-primary:
        # both plus-one and centered p are provided.
        return {
            "CER": dict(threshold_supported=True, level_jump_p_raw_two_sided=0.001,
                        level_jump_p_centered_two_sided=0.002),
            "CDI": dict(threshold_supported=False, level_jump_p_raw_two_sided=0.30,
                        level_jump_p_centered_two_sided=0.30),
            "DII": dict(threshold_supported=True, level_jump_p_raw_two_sided=0.20,
                        level_jump_p_centered_two_sided=0.20),
        }

    def test_family3_contains_exactly_supported_outcomes(self):
        results = self._results()
        tr._assign_level_jump_family(results)
        # Failing-Family-1 outcome carries NaN for the Holm p, others are finite.
        assert np.isnan(results["CDI"]["level_jump_p_holm_two_sided"])
        assert np.isfinite(results["CER"]["level_jump_p_holm_two_sided"])
        assert np.isfinite(results["DII"]["level_jump_p_holm_two_sided"])
        # Holm over exactly the two supported outcomes: 0.001*2=0.002, 0.20*1=0.20.
        assert results["CER"]["level_jump_p_holm_two_sided"] == pytest.approx(0.002)
        assert results["DII"]["level_jump_p_holm_two_sided"] == pytest.approx(0.20)
        # Co-primary: CER rejects on BOTH -> supported & agree; DII rejects on
        # neither -> not supported but methods still agree.
        assert results["CER"]["level_jump_supported"] is True
        assert results["CER"]["level_jump_methods_agree"] is True
        assert results["DII"]["level_jump_supported"] is False
        assert results["DII"]["level_jump_methods_agree"] is True
        assert results["CDI"]["level_jump_supported"] is False

    def test_disagreement_blocks_support_and_is_flagged(self):
        # Only CER in the family; plus-one rejects but centered does not -> the two
        # methods DISAGREE, so support is withheld and the disagreement is flagged.
        results = {
            "CER": dict(threshold_supported=True, level_jump_p_raw_two_sided=0.001,
                        level_jump_p_centered_two_sided=0.20),
            "CDI": dict(threshold_supported=False, level_jump_p_raw_two_sided=0.5,
                        level_jump_p_centered_two_sided=0.5),
            "DII": dict(threshold_supported=False, level_jump_p_raw_two_sided=0.5,
                        level_jump_p_centered_two_sided=0.5),
        }
        tr._assign_level_jump_family(results)
        assert results["CER"]["level_jump_supported"] is False
        assert results["CER"]["level_jump_methods_agree"] is False

    def test_empty_family_all_nan(self):
        results = {o: dict(threshold_supported=False, level_jump_p_raw_two_sided=0.01,
                           level_jump_p_centered_two_sided=0.01)
                   for o in ("CER", "CDI", "DII")}
        tr._assign_level_jump_family(results)
        for o in results:
            assert np.isnan(results[o]["level_jump_p_holm_two_sided"])
            assert results[o]["level_jump_supported"] is False


# =============================================================
# Plus-one p across sign regimes (Task 1 / T4)
# =============================================================
class TestPlusOnePSignRegimes:
    def test_all_positive_negative_symmetric_in_unit_interval(self):
        rng = np.random.default_rng(3)
        for diffs in (np.full(1000, 5.0), np.full(1000, -5.0), rng.normal(0, 1, 4000)):
            for side in tr.PLUS_ONE_SIDES:
                p = tr._plus_one_bootstrap_p(diffs, 0.0, side=side)
                assert 0.0 < p <= 1.0


# =============================================================
# Summary schema (Section 9) + narrative consistency (Section 17.12)
# =============================================================
REQUIRED_H3_SUMMARY_COLUMNS = [
    "outcome", "outcome_label", "sample_definition", "n_tracts", "n_counties",
    "tau_hat", "tau_ci_low_cluster", "tau_ci_high_cluster",
    "existence_p_raw", "existence_p_holm", "threshold_supported",
    "beta_below", "beta_above", "beta_difference",
    "beta_difference_ci_low", "beta_difference_ci_high",
    "slope_hypothesis",
    "slope_change_p_raw_one_sided", "slope_change_p_holm_one_sided", "slope_change_supported",
    "slope_decrease_p_raw_one_sided", "slope_decrease_p_holm_one_sided",
    "slope_change_contradicted",
    "shape_label", "outcome_h3_verdict", "n_below", "n_above",
    "counties_below", "counties_above", "weak_identification_flag", "weak_identification_reason",
    "bootstrap_draws_requested", "bootstrap_draws_valid", "seed",
    "model_specification", "weighting", "fiar_definition",
]


def _fake_result(outcome, verdict, **over):
    base = dict(
        outcome=outcome, outcome_label=f"{outcome} label", sample_definition="sample",
        n_tracts=1000, n_counties=100, estimation_ok=True, model_specification="fully_switching",
        weighting="policy", fiar_definition="CBO", tau_hat=0.012,
        tau_ci_low_cluster=0.010, tau_ci_high_cluster=0.014, existence_p_raw=0.01,
        existence_p_holm=0.02, threshold_supported=True, beta_below=0.3, beta_above=4.0,
        beta_difference=3.7, beta_difference_ci_low=1.0, beta_difference_ci_high=6.0,
        slope_change_p_raw_one_sided=0.001, slope_change_p_holm_one_sided=0.002,
        slope_decrease_p_raw_one_sided=0.999, slope_decrease_p_holm_one_sided=0.999,
        slope_change_contradicted=False,
        slope_change_supported=True, shape_label="Upward slope shift: positive relationship becomes steeper",
        outcome_h3_verdict=verdict, n_below=400, n_above=600, counties_below=50, counties_above=60,
        weak_identification_flag=False, weak_identification_reason="", bootstrap_draws_valid=2000,
    )
    base.update(over)
    return base


class TestSummarySchema:
    def test_all_required_columns_present(self):
        results = {
            "CER": _fake_result("CER", tr.H3_VERDICT_SUPPORTED),
            "CDI": _fake_result("CDI", tr.H3_VERDICT_NO_THRESHOLD, threshold_supported=False),
            "DII": _fake_result("DII", tr.H3_VERDICT_NO_SLOPE_CHANGE, slope_change_supported=False),
        }
        df = tr.build_h3_summary(results, mode="final", n_boot=2000, seed=42)
        for col in REQUIRED_H3_SUMMARY_COLUMNS:
            assert col in df.columns, f"missing required column {col}"
        assert len(df) == 3
        assert set(df["outcome"]) == {"CER", "CDI", "DII"}
        # readable-unit companions present and correct
        assert df.loc[df.outcome == "CER", "tau_hat_pct"].iloc[0] == pytest.approx(1.2)

    def test_bootstrap_draws_recorded(self):
        results = {o: _fake_result(o, tr.H3_VERDICT_SUPPORTED) for o in ("CER", "CDI", "DII")}
        df = tr.build_h3_summary(results, mode="final", n_boot=2000, seed=7)
        assert (df["bootstrap_draws_requested"] == 2000).all()
        assert (df["seed"] == 7).all()
        assert (df["valid_for_inference"]).all()

    def test_smoke_mode_flagged_invalid(self):
        results = {o: _fake_result(o, tr.H3_VERDICT_SUPPORTED) for o in ("CER", "CDI", "DII")}
        df = tr.build_h3_summary(results, mode="smoke", n_boot=100, seed=7)
        assert (~df["valid_for_inference"]).all()
        assert (df["run_mode"] == "smoke").all()


class TestNarrativeConsistency:
    def test_verdict_and_shape_never_contradict(self):
        # For every combination of slopes and the TWO adjusted p-values, the
        # (verdict, shape) pair the pipeline would produce must not contradict
        # each other -- the Section-17.12 regression guard against "both tests
        # reject" when a displayed p does not reject. Since the switch to the
        # one-sided confirmatory test each direction has its own p, so the guard
        # walks the product of the two.
        import itertools
        slopes = [-3.0, -0.5, 0.5, 3.0]     # exclude 0 (measure-zero corner)
        ps = [0.001, 0.20, float("nan")]
        for bb, ba in itertools.product(slopes, repeat=2):
            if bb == ba:
                continue
            for p_up, p_dn in itertools.product(ps, repeat=2):
                if p_up < 0.5 and p_dn < 0.5 and np.isfinite(p_up) and np.isfinite(p_dn):
                    continue   # unreachable: the two plus-one p-values sum to > 1
                shape = tr.classify_slope_shape(bb, ba, p_up, p_dn)
                up_ok = bool(np.isfinite(p_up) and p_up < tr.H3_ALPHA and (ba - bb) > 0)
                dn_ok = bool(np.isfinite(p_dn) and p_dn < tr.H3_ALPHA and (ba - bb) < 0
                             and not up_ok)
                verdict = tr.assign_h3_verdict(True, True, up_ok, False, dn_ok, False)
                if verdict == tr.H3_VERDICT_SUPPORTED:
                    assert (ba - bb) > 0 and shape.startswith("Upward")
                elif verdict == tr.H3_VERDICT_CONTRADICTED:
                    assert (ba - bb) < 0 and shape.startswith("Downward")
                elif verdict == tr.H3_VERDICT_NO_SLOPE_CHANGE:
                    assert shape == "No statistically clear slope change"

    def test_a_flattening_is_never_reported_as_supported(self):
        # The point of the directional null: no combination of a DOWNWARD point
        # estimate and a rejecting exploratory p can produce H3 support.
        for p_dn in (0.001, 0.02, 0.049):
            shape = tr.classify_slope_shape(4.0, 0.3, float("nan"), p_dn)
            v = tr.assign_h3_verdict(True, True, False, False, True, False)
            assert v == tr.H3_VERDICT_CONTRADICTED
            assert shape.startswith("Downward")

    def test_unsupported_threshold_never_shows_supported_verdict(self):
        # If existence is not supported the verdict is NO_THRESHOLD regardless of
        # how large the slope difference looks (Section 11: separate issues).
        v = tr.assign_h3_verdict(True, existence_supported=False, slope_supported=True,
                                 level_jump_supported=True, slope_contradicted=False,
                                 weak_identification_hard=False)
        assert v == tr.H3_VERDICT_NO_THRESHOLD


# =============================================================
# Control-exclusion decomposition (Item 1): join miss vs suppression
# =============================================================
class TestControlExclusionDecomposition:
    def _df(self):
        import pandas as pd
        # 3 clean, 2 ACS join misses (all ACS raw NaN), 1 present-but-suppressed
        # (row present -> tenure_total=0 so homeownership_rate = NaN via 0/0).
        rows = []
        for i in range(3):  # clean
            rows.append(dict(homeownership_rate=0.6, poverty_rate=0.1, sfha_share=0.5,
                             prefirm_share=0.2, tenure_total=100.0, owner_occupied=60.0,
                             poverty_total=100.0, below_poverty=10.0))
        for i in range(2):  # join miss: no ACS row -> all raw NaN, rates NaN
            rows.append(dict(homeownership_rate=np.nan, poverty_rate=np.nan, sfha_share=0.5,
                             prefirm_share=0.2, tenure_total=np.nan, owner_occupied=np.nan,
                             poverty_total=np.nan, below_poverty=np.nan))
        # present-but-suppressed: ACS row present (denominator 0) -> rate NaN
        rows.append(dict(homeownership_rate=np.nan, poverty_rate=np.nan, sfha_share=0.5,
                         prefirm_share=0.2, tenure_total=0.0, owner_occupied=0.0,
                         poverty_total=100.0, below_poverty=10.0))
        return pd.DataFrame(rows)

    def test_classifies_join_miss_vs_suppression(self):
        out = tr._report_control_exclusions(self._df())
        assert out["n_tracts"] == 6
        assert out["n_missing_any_control"] == 3
        assert out["acs_control_missing"] == 3
        assert out["acs_join_miss"] == 2
        assert out["acs_present_but_missing"] == 1  # NOT labelled a join miss
        assert out["per_variable_missing"]["homeownership_rate"] == 3
        assert out["per_variable_missing"]["sfha_share"] == 0

    def test_no_missing_returns_zero(self):
        import pandas as pd
        df = pd.DataFrame([dict(homeownership_rate=0.6, poverty_rate=0.1, sfha_share=0.5,
                                prefirm_share=0.2, tenure_total=100.0, owner_occupied=60.0,
                                poverty_total=100.0, below_poverty=10.0)])
        out = tr._report_control_exclusions(df)
        assert out["n_missing_any_control"] == 0
        assert out["acs_join_miss"] == 0


# =============================================================
# Realised estimand labelling (Item 2)
# =============================================================
class TestRealisedEstimand:
    def test_cer_zero_exits_is_not_extensive_margin(self):
        est = tr._realised_estimand("CER", 0)
        assert "proportional policy-count decline" in est.lower()
        assert "no complete tract-level exits" in est.lower()
        lbl = tr._realised_outcome_label("CER", 0)
        assert "extensive margin" not in lbl.lower()

    def test_cer_with_exits_keeps_extensive_label(self):
        est = tr._realised_estimand("CER", 5)
        assert "5" in est and "exit" in est.lower()
        assert tr._realised_outcome_label("CER", 5) == tr.H3_OUTCOME_LABEL["CER"]

    def test_intensive_outcomes(self):
        assert "coverage" in tr._realised_estimand("CDI", 0).lower()
        assert "deductible" in tr._realised_estimand("DII", 0).lower()
        assert tr._realised_outcome_label("CDI", 0) == tr.H3_OUTCOME_LABEL["CDI"]


# =============================================================
# Estimated pattern vs statistical evidence (Item 4)
# =============================================================
class TestSlopePattern:
    def test_cer_pattern_positive_to_near_zero_negative(self):
        p = tr.describe_slope_pattern(2.57, -0.35)
        assert "below-threshold slope positive" in p
        assert "near-zero" in p and "negative" in p

    def test_pattern_shown_even_when_shape_says_no_change(self):
        # The descriptive pattern is NOT gated on significance; shape_label is.
        shape = tr.classify_slope_shape(2.57, -0.35, adjusted_p_increase=0.53,
                                        adjusted_p_decrease=0.47)
        pattern = tr.describe_slope_pattern(2.57, -0.35)
        assert shape == "No statistically clear slope change"
        assert pattern != shape and pattern.startswith("below-threshold slope")

    def test_nan_pattern(self):
        assert tr.describe_slope_pattern(float("nan"), 1.0) == "n/a"


# =============================================================
# Joint-break verdict + singular/plural narrative (Items 5, 6)
# =============================================================
class TestJointBreakVerdict:
    def test_neither_component_is_joint_inconclusive(self):
        v = tr.assign_h3_verdict(True, True, slope_supported=False, level_jump_supported=False,
                                 slope_contradicted=False, weak_identification_hard=False)
        assert v == tr.H3_VERDICT_NO_SLOPE_CHANGE
        assert "Joint structural break supported" in v
        assert "decomposition inconclusive" in v


class TestSingularPlural:
    @staticmethod
    def _res(verdicts, supported):
        return {o: dict(outcome_h3_verdict=verdicts[o], threshold_supported=supported[o])
                for o in ("CER", "CDI", "DII")}

    def test_one_threshold_is_singular(self):
        r = self._res({"CER": tr.H3_VERDICT_NO_SLOPE_CHANGE,
                       "CDI": tr.H3_VERDICT_NO_THRESHOLD, "DII": tr.H3_VERDICT_NO_THRESHOLD},
                      {"CER": True, "CDI": False, "DII": False})
        s = tr._overall_h3_conclusion(r)
        assert "A threshold exists (CER)" in s
        assert "Thresholds exist" not in s

    def test_two_thresholds_is_plural(self):
        r = self._res({"CER": tr.H3_VERDICT_NO_SLOPE_CHANGE, "CDI": tr.H3_VERDICT_NO_SLOPE_CHANGE,
                       "DII": tr.H3_VERDICT_NO_THRESHOLD},
                      {"CER": True, "CDI": True, "DII": False})
        s = tr._overall_h3_conclusion(r)
        assert "Thresholds exist (CER, CDI)" in s

    def test_single_contradiction_is_singular(self):
        r = self._res({"CER": tr.H3_VERDICT_CONTRADICTED,
                       "CDI": tr.H3_VERDICT_NO_THRESHOLD, "DII": tr.H3_VERDICT_NO_THRESHOLD},
                      {"CER": True, "CDI": False, "DII": False})
        s = tr._overall_h3_conclusion(r)
        assert "A threshold exists (CER)" in s and "contradicts H3" in s
        assert "Thresholds exist" not in s


# =============================================================
# Unsupported splits retained in CSV; family sizes (Items 7, 8)
# =============================================================
class TestUnsupportedRetentionAndFamilySize:
    def test_unsupported_outcome_keeps_technical_estimates_in_csv(self):
        # Item 7: an unsupported outcome shows only "candidate split" in the console
        # but its tau/CI must still be written to the machine-readable summary.
        results = {
            "CER": _fake_result("CER", tr.H3_VERDICT_SUPPORTED),
            "CDI": _fake_result("CDI", tr.H3_VERDICT_NO_THRESHOLD, threshold_supported=False,
                                tau_hat=0.009, tau_ci_low_cluster=0.006, tau_ci_high_cluster=0.013),
            "DII": _fake_result("DII", tr.H3_VERDICT_NO_THRESHOLD, threshold_supported=False),
        }
        df = tr.build_h3_summary(results, mode="final", n_boot=2000, seed=1).set_index("outcome")
        assert not df.loc["CDI", "threshold_supported"]
        assert df.loc["CDI", "tau_hat"] == pytest.approx(0.009)      # retained
        assert df.loc["CDI", "tau_ci_low_cluster"] == pytest.approx(0.006)

    def test_family_sizes_surface_in_csv(self):
        # Item 8: the actual Holm family sizes are saved.
        results = {o: _fake_result(o, tr.H3_VERDICT_SUPPORTED,
                                   existence_family_size=3, slope_family_size=2,
                                   level_jump_family_size=2) for o in ("CER", "CDI", "DII")}
        df = tr.build_h3_summary(results, mode="final", n_boot=2000, seed=1).set_index("outcome")
        assert (df["existence_family_size"] == 3).all()
        assert (df["slope_family_size"] == 2).all()
        assert (df["level_jump_family_size"] == 2).all()


# =============================================================
# Realised sample descriptions (Task 3)
# =============================================================
class TestSampleDefinition:
    def test_cer_zero_full_exit_reports_partial_only(self):
        s = tr._sample_definition_string("CER", n_tracts=36500,
                                         n_before_completeness_filter=40052, n_full_exit_retained=0)
        assert "36,500" in s and "40,052" in s
        assert "NO full-market-exit" in s and "partial exit only" in s
        assert "retained" not in s.split("NO full-market-exit")[0]  # no false retention claim

    def test_cer_positive_full_exit_reports_retained(self):
        s = tr._sample_definition_string("CER", n_tracts=40052,
                                         n_before_completeness_filter=40052, n_full_exit_retained=3552)
        assert "3,552 full-market-exit tracts (CER=1) retained" in s

    def test_intensive_margin_has_no_exit_clause(self):
        s = tr._sample_definition_string("CDI", n_tracts=36500,
                                         n_before_completeness_filter=40049, n_full_exit_retained=0)
        assert "intensive margin" in s and "full-market-exit" not in s

    def test_intensive_margin_states_the_floor(self):
        # Task 3: the realised sample description must state the CDI/DII floor,
        # not just "survivor tracts".
        s = tr._sample_definition_string("CDI", n_tracts=100,
                                         n_before_completeness_filter=120, n_full_exit_retained=0)
        assert f">= {tr.MIN_POLICIES_BOTH_YEARS} in-force policies" in s
        # Preregistration entry 2: the description must say BOTH years, not just
        # the later one, or it understates the sample rule it is describing.
        assert "BOTH" in s


# =============================================================
# ONE CDI/DII sample rule for the primary and the battery (Task 3)
# =============================================================
class TestOutcomeBaseFilters:
    """apply_outcome_base_filters() is the single definition both
    prepare_outcome_sample() (primary) and 10b's _variant_estimate() use."""

    @staticmethod
    def _panel():
        import pandas as pd
        y1 = [0, 1, 9, 10, 11, 250]          # later-year in-force policy counts
        return pd.DataFrame({
            "fips11": [f"{i:011d}" for i in range(len(y1))],
            "n_policies": [200.0] * len(y1),         # baseline count = the weight
            "n_policies_y1": [float(v) for v in y1],
            "intensive_margin_sample": [v > 0 for v in y1],
        })

    @staticmethod
    def _panel_thin_baseline():
        """Same later-year counts, but two tracts sit BELOW the floor in the
        BASELINE year -- the rows only the S3 leg of preregistration entry 2 can
        remove. One of them (y1 = 250) clears the later-year floor comfortably,
        so it can leave for no other reason."""
        import pandas as pd
        y1 = [0, 1, 9, 10, 11, 250]
        y0 = [200.0, 200.0, 200.0, 200.0, 3.0, 9.0]   # rows 4 and 5 below the floor
        return pd.DataFrame({
            "fips11": [f"{i:011d}" for i in range(len(y1))],
            "n_policies": y0,
            "n_policies_y1": [float(v) for v in y1],
            "intensive_margin_sample": [v > 0 for v in y1],
        })

    def test_cer_keeps_every_row_including_full_exits(self):
        df = self._panel()
        log = []
        out = tr.apply_outcome_base_filters(df, "CER", log)
        assert len(out) == len(df)
        assert (out["n_policies_y1"] == 0).sum() == 1      # the full exit survives
        assert log == []                                   # no filter applied, none logged

    def test_cer_is_exempt_from_the_baseline_leg_too(self):
        # Preregistration entry 2 exempts CER from BOTH legs: its extensive
        # margin is the tracts that lost policies, and a baseline floor would
        # remove thin tracts that are exactly the ones the margin is about.
        df = self._panel_thin_baseline()
        log = []
        out = tr.apply_outcome_base_filters(df, "CER", log)
        assert len(out) == len(df)
        assert (out["n_policies"] < tr.MIN_POLICIES_BOTH_YEARS).sum() == 2
        assert log == []

    def test_intensive_outcomes_drop_below_the_floor(self):
        for outcome in ("CDI", "DII", "CDI_building", "DII_building"):
            df = self._panel()
            log = []
            out = tr.apply_outcome_base_filters(df, outcome, log)
            assert list(out["n_policies_y1"]) == [10.0, 11.0, 250.0], outcome
            # each step lands in the attrition log under its own id
            assert [row[0] for row in log] == [
                f"H3-{outcome}-S1", f"H3-{outcome}-S2", f"H3-{outcome}-S3"]
            assert log[0][2] == 1        # the full exit
            assert log[1][2] == 2        # y1 = 1 and y1 = 9
            assert log[2][2] == 0        # every baseline count is 200 here

    def test_baseline_leg_removes_tracts_thin_in_the_earlier_year(self):
        # The leg preregistration entry 2 adds, isolated: these rows clear the
        # later-year floor and leave only because of the baseline year.
        for outcome in ("CDI", "DII"):
            df = self._panel_thin_baseline()
            log = []
            out = tr.apply_outcome_base_filters(df, outcome, log)
            assert list(out["n_policies_y1"]) == [10.0], outcome
            assert log[2][0] == f"H3-{outcome}-S3"
            assert log[2][2] == 2        # n_policies = 3 and 9
            # The removed rows were NOT removable by the later-year leg.
            assert log[1][2] == 2        # still only y1 = 1 and y1 = 9

    def test_baseline_leg_uses_the_regression_weight_column(self):
        # Entry 2 requires the floor and the weight to read the same column, so
        # they cannot come to disagree about the baseline count. Moving
        # n_policies alone must move the sample.
        df = self._panel_thin_baseline()
        before = tr.apply_outcome_base_filters(df, "CDI", [])
        lifted = df.copy()
        lifted["n_policies"] = 200.0          # only the weight column changes
        after = tr.apply_outcome_base_filters(lifted, "CDI", [])
        assert len(before) == 1 and len(after) == 3

    def test_cer_denominator_divergence_raises(self):
        # Task 9: the CER denominator cross-check must STOP the run, not print.
        import pandas as pd
        df = pd.DataFrame({
            "fips11": ["01001000100", "01001000200", "01001000300"],
            "n_policies": [10.0, 20.0, 30.0],
            "n_policies_basecheck": [10.0, 21.0, 30.0],     # one tract disagrees
        })
        with pytest.raises(RuntimeError, match="CER denominator divergence"):
            tr._assert_cer_denominator_agrees(df, 2023)

    def test_cer_denominator_missing_aggregate_raises(self):
        # A tract absent from the fresh aggregate joins to NaN, which no
        # magnitude comparison catches -- but the denominator is then missing.
        import pandas as pd
        df = pd.DataFrame({
            "fips11": ["01001000100", "01001000200"],
            "n_policies": [10.0, 20.0],
            "n_policies_basecheck": [10.0, float("nan")],
        })
        with pytest.raises(RuntimeError, match="CER denominator divergence"):
            tr._assert_cer_denominator_agrees(df, 2023)

    def test_cer_denominator_agreement_passes(self):
        import pandas as pd
        df = pd.DataFrame({
            "fips11": ["01001000100", "01001000200"],
            "n_policies": [10.0, 20.0],
            "n_policies_basecheck": [10.0, 20.0],
        })
        assert tr._assert_cer_denominator_agrees(df, 2023) is None
        assert tr.CER_DENOMINATOR_TOLERANCE == 0

    def test_control_variant_tau_comparison(self):
        # 10b's conditioning check: the two containment questions are asymmetric
        # and neither implies the other, and the columns exist ONLY on the
        # with-controls rows so they cannot be read as a general
        # variant-vs-primary table.
        import importlib.util
        import os as _os
        _p = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))),
                           "src", "10b_SQ2_robustness.py")
        _s = importlib.util.spec_from_file_location("_rob_for_test", _p)
        rob = importlib.util.module_from_spec(_s)
        _s.loader.exec_module(rob)

        rows = [
            # primary: tau 0.010, a NARROW CI that excludes the variant's tau
            dict(variant="primary", reported_outcome="CER", tau_hat=0.010,
                 tau_ci_low_cluster=0.0099, tau_ci_high_cluster=0.0101),
            # with_controls: tau 0.012, a WIDE CI that swallows the primary's tau
            dict(variant=rob.CONTROL_VARIANTS[0], reported_outcome="CER", tau_hat=0.012,
                 tau_ci_low_cluster=0.008, tau_ci_high_cluster=0.020),
            dict(variant="unweighted", reported_outcome="CER", tau_hat=0.030,
                 tau_ci_low_cluster=0.02, tau_ci_high_cluster=0.04),
        ]
        rob._add_control_variant_tau_comparison(rows)
        nc = rows[1]
        assert nc["tau_hat_diff_vs_primary"] == pytest.approx(0.002)
        assert nc["tau_hat_reldiff_vs_primary"] == pytest.approx(0.2)
        assert nc["primary_tau_in_variant_ci"] == "yes"   # wide interval swallows it
        assert nc["variant_tau_in_primary_ci"] == "no"    # narrow interval rejects it
        for other in (rows[0], rows[2]):
            assert np.isnan(other["tau_hat_diff_vs_primary"])
            assert other["primary_tau_in_variant_ci"] == ""
            assert other["variant_tau_in_primary_ci"] == ""

    def test_primary_and_battery_see_the_same_rows(self):
        # The battery calls the same function with the same frame, so the two
        # samples are equal by construction rather than by two matching literals.
        df = self._panel()
        primary = tr.apply_outcome_base_filters(df, "CDI", [])
        battery = tr.apply_outcome_base_filters(df, "CDI", [])
        assert list(primary["fips11"]) == list(battery["fips11"])


# =============================================================
# Bootstrap p-value calibration (Item 3)
# =============================================================
def _load_robustness_module(alias: str):
    """10b_SQ2_robustness by file path: digit-prefixed, like the module under
    test. Its pipeline is guarded behind __main__, so loading runs nothing."""
    import importlib.util
    import os as _os
    path = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))),
                         "src", "10b_SQ2_robustness.py")
    spec = importlib.util.spec_from_file_location(alias, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# =============================================================
# Collinearity diagnostic (supplement Task 2)
# -------------------------------------------------------------
# The pieces are checked against closed forms and against numpy, not against
# themselves: a diagnostic that quantifies a precision cost is only worth
# reporting if its numbers are right.
# =============================================================
class TestCollinearityDiagnostic:
    rob = None

    @classmethod
    def setup_class(cls):
        cls.rob = _load_robustness_module("_rob_collin")

    def test_weighted_corr_matches_numpy_under_unit_weights(self):
        rng = np.random.default_rng(4)
        x = rng.normal(size=300)
        y = 0.6 * x + rng.normal(size=300)
        w = np.ones(300)
        assert self.rob._weighted_corr(x, y, w) == pytest.approx(
            float(np.corrcoef(x, y)[0, 1]), rel=1e-12)

    def test_weighted_corr_bounds_and_exact_cases(self):
        x = np.array([1.0, 2.0, 3.0, 4.0])
        w = np.array([1.0, 2.0, 3.0, 4.0])
        assert self.rob._weighted_corr(x, x, w) == pytest.approx(1.0)
        assert self.rob._weighted_corr(x, -x, w) == pytest.approx(-1.0)
        # A constant has no variance to correlate with.
        assert not np.isfinite(self.rob._weighted_corr(x, np.ones(4), w))

    def test_weights_actually_change_the_correlation(self):
        # Guard against the weights being ignored: one heavily weighted point
        # must move the answer.
        x = np.array([0.0, 1.0, 2.0, 3.0])
        y = np.array([0.0, 1.0, 2.0, -9.0])
        flat = self.rob._weighted_corr(x, y, np.ones(4))
        tilted = self.rob._weighted_corr(x, y, np.array([1.0, 1.0, 1.0, 50.0]))
        assert abs(flat - tilted) > 0.1

    def test_vif_is_one_for_orthogonal_controls(self):
        rng = np.random.default_rng(5)
        n = 2000
        q = rng.normal(size=n)
        X = rng.normal(size=(n, 3))          # independent of q
        vif = self.rob._weighted_vif(q, X, np.ones(n))
        assert vif == pytest.approx(1.0, abs=0.02)

    def test_vif_matches_closed_form_for_one_control(self):
        # With a single control, R2 is the squared correlation, so VIF = 1/(1-r^2).
        rng = np.random.default_rng(6)
        n = 4000
        z = rng.normal(size=n)
        q = 0.8 * z + rng.normal(scale=0.6, size=n)
        w = np.ones(n)
        r = float(np.corrcoef(q, z)[0, 1])
        assert self.rob._weighted_vif(q, z[:, None], w) == pytest.approx(
            1.0 / (1.0 - r ** 2), rel=1e-9)

    def test_vif_is_infinite_when_a_control_reproduces_fiar(self):
        rng = np.random.default_rng(7)
        q = rng.normal(size=200)
        X = np.column_stack([q, rng.normal(size=200)])   # exact copy of q
        assert self.rob._weighted_vif(q, X, np.ones(200)) == float("inf")

    def test_vif_without_controls_is_one(self):
        q = np.linspace(0, 1, 50)
        assert self.rob._weighted_vif(q, np.empty((50, 0)), np.ones(50)) == 1.0

    def test_regime_slope_recovers_a_known_coefficient(self):
        rng = np.random.default_rng(8)
        n = 3000
        q = rng.normal(size=n)
        X = rng.normal(size=(n, 2))
        y = 1.5 + 2.5 * q + X @ np.array([0.4, -0.7]) + rng.normal(scale=0.1, size=n)
        cids = np.array([f"c{i % 40:02d}" for i in range(n)])
        slope, se = self.rob._regime_slope_se(tr, y, q, X, np.ones(n), cids)
        assert slope == pytest.approx(2.5, abs=0.02)
        assert np.isfinite(se) and se > 0

    def test_se_ratio_exceeds_one_when_controls_are_collinear_with_fiar(self):
        # A control strongly correlated with FIAR must cost precision: the SE of
        # the FIAR slope with it in must exceed the SE without it.
        rng = np.random.default_rng(9)
        n = 2000
        q = rng.normal(size=n)
        X = (q + rng.normal(scale=0.25, size=n))[:, None]     # highly collinear
        y = 2.0 * q + 0.5 * X[:, 0] + rng.normal(scale=1.0, size=n)
        cids = np.array([f"c{i % 40:02d}" for i in range(n)])
        _b1, se_with = self.rob._regime_slope_se(tr, y, q, X, np.ones(n), cids)
        _b0, se_without = self.rob._regime_slope_se(
            tr, y, q, np.empty((n, 0)), np.ones(n), cids)
        assert se_with / se_without > 1.5

    def test_table_is_regime_specific_and_states_its_weighting(self):
        import pandas as pd
        rng = np.random.default_rng(10)
        n = 900
        q = rng.uniform(0.001, 0.03, n)
        panel = pd.DataFrame({
            "fips11": [f"{i:011d}" for i in range(n)],
            "FIAR_median": q,
            "CER": 0.5 * q + rng.normal(scale=0.01, size=n),
            "n_policies": np.full(n, 50.0),
            "n_policies_y1": np.full(n, 50.0),
            "intensive_margin_sample": np.ones(n, dtype=bool),
            "weight": np.full(n, 50.0),
            "cluster": np.array([f"c{i % 30:02d}" for i in range(n)]),
        })
        for col in tr.CONTROL_COLS:
            panel[col] = rng.uniform(0.1, 0.9, n)
        out = self.rob.collinearity_by_regime(
            tr, panel, {"CER": 0.015}, "FIAR_median", mode="smoke")
        assert list(out["regime"]) == ["below", "above"]           # per regime, both sides
        assert (out["tau_hat"] == 0.015).all()
        assert out["n_tracts"].sum() == n                          # the split partitions
        assert (out["weighting"].str.contains("policy")).all()     # weighting stated in the table
        assert (out["run_mode"] == "smoke").all()
        assert (~out["valid_for_inference"]).all()
        for col in tr.CONTROL_COLS:
            assert f"corr_fiar_{col}" in out.columns
        for col in ("vif_fiar_in_control_design", "se_beta_fiar_with_controls",
                    "se_beta_fiar_no_controls", "se_ratio_with_over_without",
                    "n_counties"):
            assert col in out.columns

    def test_diagnostic_selects_no_model(self):
        # It must not be able to change the control set: the only place a control
        # list is built for an estimate is _variant_estimate's `controls`, and the
        # diagnostic never returns one.
        import inspect
        src = inspect.getsource(self.rob.collinearity_by_regime)
        assert "CONTROL_COLS" in src            # it reads the fixed set
        assert "control_cols=" not in src       # and never passes a different one


class TestCenteredBootstrapP:
    def test_formula_no_spread_is_significant(self):
        # All draws equal the estimate (no resampling spread): the estimate is very
        # unlikely under the recentred null -> smallest possible p.
        draws = np.full(200, 2.0)
        p = tr._centered_bootstrap_p(draws, estimate_hat=2.0)
        assert p == pytest.approx(1.0 / (1 + 200))

    def test_formula_estimate_zero_is_p_one(self):
        # est_hat == 0: |draw - 0| >= 0 is always true -> p == 1 (cannot reject a
        # null-valued estimate).
        rng = np.random.default_rng(0)
        draws = rng.normal(0.0, 1.0, 500)
        assert tr._centered_bootstrap_p(draws, 0.0) == pytest.approx(1.0)

    def test_formula_valid_probability(self):
        rng = np.random.default_rng(1)
        for est in (-3.0, 0.5, 4.0):
            draws = rng.normal(est, 1.0, 400)     # bootstrap centred on est
            p = tr._centered_bootstrap_p(draws, est)
            assert 0.0 < p <= 1.0

    def test_empty_or_nan_estimate_is_nan(self):
        assert np.isnan(tr._centered_bootstrap_p(np.array([]), 1.0))
        assert np.isnan(tr._centered_bootstrap_p(np.array([1.0, 2.0]), float("nan")))

    # --- one-sided forms (the confirmatory slope test and its mirror) -------
    def test_one_sided_formulae(self):
        rng = np.random.default_rng(2)
        est = 1.5
        draws = rng.normal(est, 1.0, 600)
        centered = draws - est
        n = len(draws)
        assert tr._centered_bootstrap_p(draws, est, side="greater") == pytest.approx(
            (1 + int(np.sum(centered >= est))) / (1 + n))
        assert tr._centered_bootstrap_p(draws, est, side="less") == pytest.approx(
            (1 + int(np.sum(centered <= est))) / (1 + n))

    def test_wrong_sign_estimate_can_never_reject_upward(self):
        # A DOWNWARD Delta-beta must not be able to reject H0: Delta-beta <= 0,
        # however tight the bootstrap spread. p >= 0.5 by construction.
        rng = np.random.default_rng(3)
        for est in (-0.2, -2.0, -20.0):
            draws = rng.normal(est, 0.05, 400)
            assert tr._centered_bootstrap_p(draws, est, side="greater") >= 0.5

    def test_wrong_sign_estimate_can_never_reject_downward(self):
        rng = np.random.default_rng(4)
        for est in (0.2, 2.0, 20.0):
            draws = rng.normal(est, 0.05, 400)
            assert tr._centered_bootstrap_p(draws, est, side="less") >= 0.5

    def test_unknown_side_raises(self):
        with pytest.raises(ValueError, match="side must be one of"):
            tr._centered_bootstrap_p(np.array([1.0, 2.0]), 1.0, side="upper")

    def test_null_calibration_neither_method_over_rejects(self):
        # Small, deterministic null (no-threshold DGP with county-correlated errors).
        # A well-calibrated test rejects ~0.05; the full study
        # (docs/10_bootstrap_p_calibration.md) finds BOTH methods conservative in
        # their two-sided form. Since the confirmatory slope test became ONE-sided
        # this guard runs on the one-sided p-values that now reach the verdict --
        # it only guards against gross OVER-rejection (a broken null test), which
        # is the property the switch could plausibly have broken.
        rng = np.random.default_rng(4242)
        N, N_CL, N_BOOT, SIMS = 400, 20, 40, 15
        rej_plusone = rej_centered = 0
        valid = 0
        for _ in range(SIMS):
            q = rng.uniform(0.001, 0.03, N)
            cl = np.array([f"c{i % N_CL:02d}" for i in range(N)])
            _, inv = np.unique(cl, return_inverse=True)
            u = rng.normal(0, 0.7, inv.max() + 1)[inv]
            y = 0.5 * q + u + rng.normal(0, 1.0, N)   # NO threshold
            X = np.empty((N, 0)); w = np.ones(N)
            grid = tr.build_threshold_grid(q, w, tr.TRIM_FRACTION, tr.GRID_MAX_POINTS, tr.MIN_REGIME_FRAC)
            if len(grid) == 0:
                continue
            tau, _, fit = tr.estimate_threshold(y, q, X, w, grid)
            vcov, _ = tr.cluster_robust_vcov(fit["Z"], fit["resid"], w, cl)
            cond = tr.slope_inference(fit, vcov, tau)
            boot = tr.bootstrap_threshold_and_slope(
                y, q, X, w, cl, tr.TRIM_FRACTION,
                tr.MIN_REGIME_FRAC, tr.GRID_MAX_POINTS, N_BOOT,
                seed=int(rng.integers(1, 2**31 - 1)))
            if boot["n_valid"] == 0:
                continue
            valid += 1
            p_plus = boot["beta_diff_p_increase"]
            p_cent = tr._centered_bootstrap_p(boot["diffs"], cond["beta_diff"], side="greater")
            assert 0.0 < p_plus <= 1.0 and 0.0 < p_cent <= 1.0
            rej_plusone += int(p_plus < 0.05)
            rej_centered += int(p_cent < 0.05)
        assert valid >= 10
        # Guard: neither method grossly over-rejects under the null (nominal 0.05).
        assert rej_plusone / valid <= 0.25
        assert rej_centered / valid <= 0.25


# =============================================================
# Regression guard (Task 1 / T6)
# -------------------------------------------------------------
# Freezes the smoke-mode tau_hat, existence_p_raw and BOTH one-sided slope
# p-values (confirmatory + exploratory mirror) for all three outcomes. These MUST
# NOT change unless a commit deliberately changes an estimate or a sample, and
# every re-freeze has to say which.
# Reads the smoke summary artifact if present; skipped when it has not been built.
#
# RE-FROZEN 2026-07-29 (values below are from a --mode smoke run, n_boot=100, on
# Python 3.14.6 -- provisional, like every smoke artefact). The previous values
# were measured BEFORE package A corrected the CER counting unit, so they
# described a panel that no longer exists. Two separate causes, both verified by
# re-running the pre-package-B commit (1179908) on the same data:
#
#   package A (already merged, not this branch) moved CER: tau_hat
#   0.0089067103 -> 0.0098365363 and slope p 0.5346534653 -> 0.7128712871. The
#   CER row of the summary is BIT-IDENTICAL between 1179908 and this branch, in
#   every column -- which is the evidence that the estimator, the existence
#   test, the bootstraps, the seeds and the draw counts are untouched here.
#
#   package B (this branch) moved CDI and DII, and ONLY through the sample:
#   the CDI/DII floor of Task 3 takes n_tracts 24,577 -> 23,670. No estimator
#   input other than the row set changed.
#
# ---------------------------------------------------------------------------
# RE-FROZEN 2026-07-29 (second time today) — preregistration entries 2 and 3
# ---------------------------------------------------------------------------
# CHANGE LEDGER. Four commits landed between the values above and the values
# below. Each was measured on its own --mode smoke run (n_boot=100, seed 42,
# Python 3.14.6, provisional) so that every movement is attributable to ONE of
# them rather than to the batch.
#
#   1  feat: CDI/DII floor applies to both years (preregistration entry 2)
#      MOVED: every frozen CDI and DII value. The baseline-year leg removes 778
#      tracts (24,468 -> 23,690 pre-control-filter; estimation sample 23,670 ->
#      22,892), which is the count entry 2 preregistered, with no reconciliation
#      gap. Sample weight 2,224,834 -> 2,218,385.
#        CDI tau_hat  0.0152659142638794 -> 0.0152660702460307
#        CDI exist p  0.8811881188118812 -> 0.9405940594059404
#        CDI slope p  0.4950495049504950 -> 0.6534653465346535
#        DII tau_hat  0.0116545534308141 -> 0.0056802413069776
#        DII exist p  0.0594059405940594 -> 0.1683168316831683
#        DII slope p  0.6534653465346535 -> 0.5346534653465347
#      UNCHANGED: CER's entire summary row, bit-identical in every column
#      (n_tracts, tau_hat, both existence p, both slope p, both slopes, both
#      cluster CI bounds). CER is exempt from both legs of the floor, so this is
#      the evidence that nothing but the CDI/DII row set changed.
#
#   2  refactor: build_threshold_grid uses core_stats.weighted_quantiles
#      (preregistration entry 3)
#      MOVED: NOTHING. Every numeric column of all three rows is identical
#      across this commit -- including the bootstrap-derived quantities (cluster
#      CI bounds, existence and slope-change p-values) that were expected to be
#      able to move in late digits, because bootstrap draws build their own grids
#      from resamples. On this panel, in this mode, none did. Measured, not
#      assumed: the smoke summary is unchanged column by column.
#
#   3  chore: remove implementation-comparison diagnostic
#   4  refactor: retire policy_weighted_quantiles
#      MOVED: NOTHING. threshold_h3_summary.csv is byte-identical (cmp) across
#      both. The diagnostic was read-only and ran after the summary was written;
#      the retirement changed the tercile fallback's engine, which no primary
#      estimate goes through.
#
# So: the frozen CDI/DII values below moved for exactly ONE reason, the sample
# change of entry 2, and the frozen CER values below are unchanged from the
# freeze above. Entry 3 is invisible at this precision on this panel -- which is
# what entry 3 predicted and is NOT what justified it; the ground was
# reproducibility, and it was decided before the tie-count diagnostic was read.
#
# NOT asserted here, and deliberately: no claim is made about final mode
# (n_boot=2,000). Every value below is a smoke value and none is citable.
#
# ---------------------------------------------------------------------------
# RE-FROZEN 2026-08-07 — the confirmatory slope test became ONE-SIDED
# (docs/decisions_sq2.md, entry D3), AND the guard's path was repaired
# ---------------------------------------------------------------------------
# TWO things happened in this re-freeze and they must not be confused.
#
#   A  THE GUARD HAD STOPPED READING THE SCRIPT'S OUTPUT. It looked for
#      data/processed/smoke/threshold_h3_summary.csv, a FLAT path the script no
#      longer writes -- smoke artefacts now land under the mirrored tree that
#      resolve_out_dirs("smoke", ...) returns. The flat file was last written on
#      2026-08-02 and every run since went somewhere else, so the guard was
#      comparing against a frozen artefact of a panel that no longer existed and
#      passing vacuously. It now asks resolve_out_dirs() for the path, so the two
#      cannot drift apart again. THIS is why tau_hat and the existence p-values
#      below differ from the previous freeze: those moved with the commits
#      between 2026-08-02 and today (the bivariate/fully-switching primary of
#      entry D2 among them), and the guard simply never saw it. NONE of that
#      movement is attributable to the one-sided switch.
#
#   B  THE SLOPE COLUMN CHANGED NAME AND SIDE. slope_change_p_raw_two_sided ->
#      slope_change_p_raw_one_sided (H0: delta_beta <= 0), with the exploratory
#      mirror slope_decrease_p_raw_one_sided added beside it.
#
# EVIDENCE that B moved no estimate, only which tail is read:
#
#   * tau_hat is BIT-IDENTICAL, for all three outcomes, to the committed
#     pre-change baseline at tests/baseline/sq2_current/artefacts/output/tables/
#     sq2/threshold_h3_summary.csv (a final-mode run of the code as it stood
#     BEFORE this change): CER 0.0100366311969309, CDI 0.0152448402215341,
#     DII 0.0094244229490352. Same for n_tracts (26,309 / 23,690 / 23,690). The
#     estimator, the grid, the sample and the seeds are untouched.
#
#   * the two one-sided p-values below reproduce the two-sided p the previous
#     code would have written FROM THE SAME DRAWS, via the identity
#     min(1, 2*min(up, down)) -- verified against the per-draw parquet:
#         CER  up 0.8218 / down 0.1881  ->  two-sided 0.3762
#         CDI  up 0.1089 / down 0.9010  ->  two-sided 0.2178
#         DII  up 0.6139 / down 0.3960  ->  two-sided 0.7921
#     So no information was lost in the switch; a different tail is being read.
#
# Measured on --mode smoke --allow-dirty, n_boot=100, seed 42, Python 3.14.6.
# Provisional, like every smoke artefact.
_FROZEN_SMOKE = {
    "CER": dict(tau_hat=0.0100366311969309, existence_p_raw=0.0099009900990099,
                slope_change_p_raw_one_sided=0.8217821782178217,
                slope_decrease_p_raw_one_sided=0.1881188118811881),
    "CDI": dict(tau_hat=0.0152448402215341, existence_p_raw=0.0099009900990099,
                slope_change_p_raw_one_sided=0.1089108910891089,
                slope_decrease_p_raw_one_sided=0.900990099009901),
    "DII": dict(tau_hat=0.0094244229490352, existence_p_raw=0.2079207920792079,
                slope_change_p_raw_one_sided=0.6138613861386139,
                slope_decrease_p_raw_one_sided=0.396039603960396),
}

# tau_hat asserted EQUAL to the committed pre-change baseline, not merely
# re-frozen: this is the claim that the one-sided switch moved no estimate. A
# future change that touches the estimator while claiming to touch only the
# hypothesis fails here.
_TAU_HAT_UNCHANGED_BY_THE_ONE_SIDED_SWITCH = {
    "CER": 0.0100366311969309,
    "CDI": 0.0152448402215341,
    "DII": 0.0094244229490352,
}


def _smoke_summary_path() -> str:
    """The path the SCRIPT writes, asked of the script -- never re-spelled here.
    The previous hardcoded flat path silently stopped matching the writer and the
    guard passed against a stale artefact for five days (see the ledger above)."""
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(tr.resolve_out_dirs("smoke", repo)["results_dir"],
                        tr.THRESHOLD_H3_SUMMARY_FILENAME)


class TestSmokeRegression:
    def test_guard_reads_the_path_the_script_writes(self):
        # Regression test for the guard itself: resolve_out_dirs is the single
        # definition of where a smoke run lands, so the frozen comparison cannot
        # drift onto an abandoned path again.
        assert _smoke_summary_path().endswith(
            os.path.join("smoke", "output", "tables", "sq2", "threshold_h3_summary.csv"))

    def test_frozen_smoke_estimates_unchanged(self):
        import pandas as pd
        smoke_csv = _smoke_summary_path()
        if not os.path.exists(smoke_csv):
            pytest.skip("smoke summary not built (run: python src/10_SQ2_threshold.py --mode smoke)")
        df = pd.read_csv(smoke_csv).set_index("outcome")
        for o, frozen in _FROZEN_SMOKE.items():
            for col, expected in frozen.items():
                assert df.loc[o, col] == pytest.approx(expected, rel=0, abs=1e-9), \
                    f"{o}.{col} changed from frozen smoke value {expected}"

    def test_two_sided_p_is_recoverable_from_the_frozen_one_sided_pair(self):
        # The switch's "nothing is lost" claim, asserted on the frozen numbers
        # themselves rather than only in a docstring.
        expected_two_sided = {"CER": 0.3762376237623762,
                              "CDI": 0.2178217821782178,
                              "DII": 0.7920792079207920}
        for o, frozen in _FROZEN_SMOKE.items():
            up = frozen["slope_change_p_raw_one_sided"]
            dn = frozen["slope_decrease_p_raw_one_sided"]
            assert min(1.0, 2.0 * min(up, dn)) == pytest.approx(expected_two_sided[o], abs=1e-9)

    def test_tau_hat_unchanged_by_the_one_sided_switch(self):
        # The D3 ledger's central claim, asserted rather than annotated: changing
        # the SIDE of the slope hypothesis moves no estimate. These three values
        # are read off the committed PRE-change baseline
        # (tests/baseline/sq2_current/.../threshold_h3_summary.csv, a final-mode
        # run of the old code), so this fails if a change that claims to touch
        # only the hypothesis touches the estimator.
        #
        # It replaces test_cer_unchanged_across_preregistration_entries_2_and_3,
        # whose three numbers described the pre-2026-08-02 panel and could only
        # keep passing because the guard was reading an abandoned path.
        import pandas as pd
        smoke_csv = _smoke_summary_path()
        if not os.path.exists(smoke_csv):
            pytest.skip("smoke summary not built (run: python src/10_SQ2_threshold.py --mode smoke)")
        df = pd.read_csv(smoke_csv).set_index("outcome")
        for o, expected in _TAU_HAT_UNCHANGED_BY_THE_ONE_SIDED_SWITCH.items():
            assert df.loc[o, "tau_hat"] == pytest.approx(expected, rel=0, abs=1e-12), \
                f"{o}.tau_hat moved; the one-sided switch must not touch the estimator"

    def test_tau_hat_matches_the_committed_pre_change_baseline(self):
        # Same claim, read from the baseline artefact itself rather than from a
        # transcribed constant -- so the constants above cannot quietly drift
        # away from the file they were taken from.
        import pandas as pd
        repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        base_csv = os.path.join(repo, "tests", "baseline", "sq2_current", "artefacts",
                                "output", "tables", "sq2", "threshold_h3_summary.csv")
        if not os.path.exists(base_csv):
            pytest.skip("SQ2 baseline artefact not present")
        base = pd.read_csv(base_csv).set_index("outcome")
        for o, expected in _TAU_HAT_UNCHANGED_BY_THE_ONE_SIDED_SWITCH.items():
            assert base.loc[o, "tau_hat"] == pytest.approx(expected, rel=0, abs=1e-12)


# =============================================================
# H2 — the preregistered decision rule (preregistration entry 5)
# -------------------------------------------------------------
# The verdict branches are unit-tested rather than read off a run, because at the
# smoke draw count the plus-one p cannot fall below 2/(1+n_boot) and the Holm
# floor across three outcomes therefore sits above alpha — so no smoke run can
# ever exercise the "supported" branch. See _print_h2's RESOLUTION FLOOR note.
# =============================================================

class TestH2VerdictRule:
    """assign_h2_verdict implements entry 5's three branches and nothing else."""

    @staticmethod
    def _rob():
        return _load_robustness_module("_rob_for_h2_verdict")

    def test_significant_and_adverse_is_supported(self) -> None:
        rob = self._rob()
        assert rob.assign_h2_verdict(0.01, 0.5, 0.05) == rob.H2_VERDICT_SUPPORTED

    def test_significant_but_favourable_is_contradicted_not_merely_unsupported(self) -> None:
        # The branch entry 5 singles out: the data speak AGAINST the hypothesis,
        # which is not the same as failing to speak.
        rob = self._rob()
        got = rob.assign_h2_verdict(0.01, -0.5, 0.05)
        assert got == rob.H2_VERDICT_CONTRADICTED
        assert got != rob.H2_VERDICT_NOT_SUPPORTED

    def test_not_significant_is_not_supported_in_either_direction(self) -> None:
        rob = self._rob()
        assert rob.assign_h2_verdict(0.20, 0.5, 0.05) == rob.H2_VERDICT_NOT_SUPPORTED
        assert rob.assign_h2_verdict(0.20, -0.5, 0.05) == rob.H2_VERDICT_NOT_SUPPORTED

    def test_alpha_boundary_is_strict_less_than(self) -> None:
        # p_Holm < alpha, per entry 5; exactly alpha does not clear it.
        rob = self._rob()
        assert rob.assign_h2_verdict(0.05, 0.5, 0.05) == rob.H2_VERDICT_NOT_SUPPORTED
        assert rob.assign_h2_verdict(0.04999, 0.5, 0.05) == rob.H2_VERDICT_SUPPORTED

    def test_zero_or_nonfinite_estimate_is_not_supported(self) -> None:
        rob = self._rob()
        assert rob.assign_h2_verdict(0.01, 0.0, 0.05) == rob.H2_VERDICT_NOT_SUPPORTED
        assert rob.assign_h2_verdict(0.01, float("nan"), 0.05) == rob.H2_VERDICT_NOT_SUPPORTED
        assert rob.assign_h2_verdict(float("nan"), 0.5, 0.05) == rob.H2_VERDICT_NOT_SUPPORTED

    def test_caveat_sentence_matches_the_preregistration_verbatim(self) -> None:
        # The sentence is fixed by the author. If 10b and the preregistration ever
        # disagree, this fails rather than a wrong sentence reaching the thesis.
        import re
        rob = self._rob()
        pre_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                "docs", "preregistration_sq2.md")
        with open(pre_path, encoding="utf-8") as fh:
            pre = fh.read()
        norm = lambda s: re.sub(r"\s+", " ", s).strip()          # noqa: E731
        quoted = norm(" ".join(l[2:] for l in pre.split("\n") if l.startswith("> ")))
        assert norm(rob.H2_CAVEAT) in quoted
        # And it says the thing it exists to say.
        assert "effect-size column, not the verdict" in rob.H2_CAVEAT
        assert "Lin, Lucas & Shmueli 2013" in rob.H2_CAVEAT


class TestH2Family:
    """The confirmatory family is exactly CER/CDI/DII; CTU is outside it."""

    @staticmethod
    def _rob():
        return _load_robustness_module("_rob_for_h2_family")

    def test_holm_applies_to_exactly_three_outcomes(self) -> None:
        rob = self._rob()
        assert rob.H2_FAMILY == ["CER", "CDI", "DII"]
        assert len(rob.H2_FAMILY) == 3

    def test_ctu_is_descriptive_and_not_in_the_family(self) -> None:
        rob = self._rob()
        assert rob.H2_DESCRIPTIVE == ["CTU"]
        assert "CTU" not in rob.H2_FAMILY
        assert not set(rob.H2_FAMILY) & set(rob.H2_DESCRIPTIVE)


class TestH2OutputSchema:
    """Schema pin of the H2 table. Its NUMBERS are provisional until the author's
    own run and are deliberately NOT frozen here."""

    REQUIRED = {
        "outcome", "role", "n_tracts", "n_counties", "total_weight",
        "mean_change", "mean_change_pp", "ci_low_pp", "ci_high_pp",
        "p_two_raw", "p_one_adverse", "p_holm", "verdict", "caveat",
        "holm_family_size", "alpha", "bootstrap_draws", "seed",
        "weighting", "weight_variable", "run_mode", "valid_for_inference",
    }

    def _frame(self):
        import pandas as pd
        csv = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           "output", "tables", "sq2", "threshold_h2_year_change.csv")
        if not os.path.exists(csv):
            pytest.skip("H2 table not built (run: python src/10b_SQ2_robustness.py --mode smoke)")
        return pd.read_csv(csv)

    def test_columns_present(self) -> None:
        assert self.REQUIRED <= set(self._frame().columns)

    def test_verdicts_are_in_the_allowed_set(self) -> None:
        rob = _load_robustness_module("_rob_for_h2_schema")
        allowed = {rob.H2_VERDICT_SUPPORTED, rob.H2_VERDICT_CONTRADICTED,
                   rob.H2_VERDICT_NOT_SUPPORTED, rob.H2_VERDICT_DESCRIPTIVE}
        assert set(self._frame()["verdict"]) <= allowed

    def test_confirmatory_rows_carry_holm_and_descriptive_rows_do_not(self) -> None:
        import numpy as _np
        df = self._frame()
        conf = df[df["role"] == "confirmatory"]
        desc = df[df["role"] == "descriptive"]
        assert set(conf["outcome"]) == {"CER", "CDI", "DII"}
        assert _np.isfinite(conf["p_holm"].to_numpy(dtype=float)).all()
        if len(desc):
            assert _np.isnan(desc["p_holm"].to_numpy(dtype=float)).all()
            assert (desc["verdict"] == "descriptive -- no verdict").all()

    def test_caveat_present_on_every_row_and_identical(self) -> None:
        rob = _load_robustness_module("_rob_for_h2_caveat")
        df = self._frame()
        assert df["caveat"].nunique() == 1
        assert df["caveat"].iloc[0] == rob.H2_CAVEAT

    def test_smoke_rows_are_flagged_not_valid_for_inference(self) -> None:
        df = self._frame()
        if (df["run_mode"] == "smoke").all():
            assert not df["valid_for_inference"].any()


# =============================================================
# W6 — residual diagnostics for the fitted two-regime model
# =============================================================
# Deliberately NO RESET test here: the threshold IS the modelled nonlinearity, so
# a pooled-linear RESET would reject where the model is right. The class below
# asserts that the code says so, rather than leaving the absence to be read as an
# oversight.

class TestW6RegimeResidualDiagnostics:
    """Weighted influence, the regime split, and the per-regime VIF extension.

    The fixture is a genuine two-regime DGP fitted with the module's own
    fit_regime_wls, so the diagnostics are computed on the object they describe.
    """

    def _fit(self, n=600, seed=101, k_controls=2):
        import numpy as _np
        rng = _np.random.default_rng(seed)
        q = rng.uniform(0.0, 0.03, size=n)
        X = rng.normal(size=(n, k_controls))
        w = rng.uniform(1.0, 40.0, size=n)
        tau = 0.015
        y = (0.1 + 2.0 * q + (q > tau) * (0.2 + 8.0 * (q - tau))
             + X @ _np.array([0.3, -0.2][:k_controls])
             + rng.normal(scale=0.05, size=n))
        fit = tr.fit_regime_wls(y, q, X, w, tau)
        return fit, q, X, w, (q <= tau), tau

    # ---- influence ----

    def test_leverages_sum_to_the_number_of_parameters(self) -> None:
        import numpy as _np
        fit, _q, _X, w, below, _tau = self._fit()
        d = tr.regime_residual_diagnostics(fit, w, below)
        assert d["leverage"].sum() == pytest.approx(fit["Z"].shape[1], rel=1e-9)
        assert d["k_params"] == fit["Z"].shape[1]

    def test_leverage_matches_an_explicit_weighted_hat_matrix(self) -> None:
        import numpy as _np
        fit, _q, _X, w, below, _tau = self._fit(n=120, seed=102)
        Z = fit["Z"]
        sw = _np.sqrt(w)
        Zw = Z * sw[:, None]
        H = Zw @ _np.linalg.inv(Zw.T @ Zw) @ Zw.T
        got = tr.regime_residual_diagnostics(fit, w, below)["leverage"]
        assert _np.allclose(got, _np.diag(H), rtol=1e-9)

    def test_leverage_lies_in_the_unit_interval(self) -> None:
        fit, _q, _X, w, below, _tau = self._fit()
        lev = tr.regime_residual_diagnostics(fit, w, below)["leverage"]
        assert lev.min() >= 0.0 and lev.max() <= 1.0

    def test_export_row_count_equals_the_estimation_n(self) -> None:
        fit, q, _X, w, below, _tau = self._fit(n=350, seed=103)
        d = tr.regime_residual_diagnostics(fit, w, below)
        for key in ("leverage", "std_resid", "cooks_d", "regime_below"):
            assert len(d[key]) == len(q), key

    # ---- regime consistency ----

    def test_every_observation_is_in_exactly_one_regime(self) -> None:
        import numpy as _np
        fit, q, _X, w, below, tau = self._fit()
        d = tr.regime_residual_diagnostics(fit, w, below)
        ind = d["regime_below"]
        assert set(_np.unique(ind)) <= {0, 1}
        assert int((ind == 1).sum()) + int((ind == 0).sum()) == len(q)
        # and the indicator IS the threshold rule, not a re-derivation
        assert _np.array_equal(ind == 1, q <= tau)

    def test_studentised_residuals_average_about_zero_in_each_regime(self) -> None:
        import numpy as _np
        fit, _q, _X, w, below, _tau = self._fit(n=4_000, seed=104)
        sr = tr.regime_residual_diagnostics(fit, w, below)["std_resid"]
        assert abs(float(sr[below].mean())) < 0.05
        assert abs(float(sr[~below].mean())) < 0.05

    def test_cooks_d_uses_the_project_wide_definition(self) -> None:
        import numpy as _np
        fit, _q, _X, w, below, _tau = self._fit(n=300, seed=105)
        d = tr.regime_residual_diagnostics(fit, w, below)
        expected = (d["std_resid"] ** 2 / d["k_params"]) * (
            d["leverage"] / (1.0 - d["leverage"]))
        assert _np.allclose(d["cooks_d"], expected, rtol=1e-9)

    # ---- per-regime VIF ----

    def test_regime_vif_covers_fiar_and_every_control(self) -> None:
        _fit, q, X, w, below, tau = self._fit()
        # the table names the module's CONTROL_COLS, so build X at that width
        X4 = np.column_stack([X, X[:, :1] * 0.5, X[:, :1] * -0.25])
        vf = tr.regime_vif_table(q, X4, w, below, "CER", tau)
        assert set(vf["regime"]) == {"below", "above"}
        assert set(vf["predictor"]) == {"fiar", *tr.CONTROL_COLS}
        assert len(vf) == 2 * (1 + len(tr.CONTROL_COLS))

    def test_regime_vif_says_what_it_extends(self) -> None:
        """It must not read as a replacement for the watched collinearity table."""
        _fit, q, X, w, below, tau = self._fit()
        X4 = np.column_stack([X, X[:, :1] * 0.5, X[:, :1] * -0.25])
        vf = tr.regime_vif_table(q, X4, w, below, "CER", tau)
        assert "sq2_collinearity_by_regime.csv" in vf["extends"].iloc[0]
        assert "FIAR" in vf["extends"].iloc[0]

    def test_weighted_vif_is_one_when_there_is_nothing_to_inflate(self) -> None:
        rng = np.random.default_rng(106)
        t = rng.normal(size=200)
        assert tr.weighted_vif(t, np.empty((200, 0)), np.ones(200)) == 1.0

    def test_weighted_vif_rises_with_collinearity(self) -> None:
        rng = np.random.default_rng(107)
        n = 2_000
        a = rng.normal(size=n)
        w = np.ones(n)
        independent = rng.normal(size=n)
        collinear = a + rng.normal(scale=0.05, size=n)
        vif_indep = tr.weighted_vif(a, independent[:, None], w)
        vif_coll = tr.weighted_vif(a, collinear[:, None], w)
        assert vif_indep < 1.1
        assert vif_coll > 50.0

    def test_weighted_vif_matches_the_unweighted_formula_at_unit_weights(self) -> None:
        """With w = 1 it must reduce to 1/(1-R2) of the ordinary regression."""
        rng = np.random.default_rng(108)
        n = 500
        z = rng.normal(size=(n, 2))
        t = z @ np.array([0.7, -0.4]) + rng.normal(scale=0.6, size=n)
        Z = np.column_stack([np.ones(n), z])
        resid = t - Z @ np.linalg.lstsq(Z, t, rcond=None)[0]
        r2 = 1.0 - float(resid @ resid) / float(((t - t.mean()) ** 2).sum())
        assert tr.weighted_vif(t, z, np.ones(n)) == pytest.approx(1.0 / (1.0 - r2),
                                                                  rel=1e-9)

    # ---- the no-RESET decision, asserted ----

    def test_no_reset_function_exists_in_the_threshold_module(self) -> None:
        """RESET belongs to families A and B. Its absence here is a decision."""
        assert not hasattr(tr, "reset_test")
        assert not hasattr(tr, "weighted_reset")

    def test_the_module_states_why_reset_is_absent(self) -> None:
        with open(_MODULE_PATH, encoding="utf-8") as fh:
            text = fh.read()
        assert "WHY THERE IS NO RESET HERE" in text
        assert "sup-LM existence test" in text


class TestW6NoFiguresInTheThresholdStage:
    def test_the_threshold_stage_imports_no_plotting_library(self) -> None:
        with open(_MODULE_PATH, encoding="utf-8") as fh:
            text = fh.read()
        for token in ("import matplotlib", "from matplotlib", "plt.", "savefig"):
            assert token not in text, f"{token} in 10 — figures belong in 13_figures"
