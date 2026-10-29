"""Tests for the H3 analytical core of 10_SQ2_threshold.py and the H2 rule.

The tests cover the readable-unit conversions, the LR critical value, the
H3 verdict, the plus-one bootstrap p-value, the weak-identification flags,
the level jump, the summary schema and narrative, the CDI/DII sample
floor, and the residual diagnostics. They also check the H2 verdict rule,
family and output table of 10b_SQ2_robustness.py.

Notes
-----
Mostly synthetic data. TestH2OutputSchema reads the tracked table
output/tables/sq2/robustness/threshold_h2_year_change.csv and skips when
it is absent. Both stage modules are loaded by file path.
"""

from __future__ import annotations

import importlib.util
import os

import numpy as np
import pytest

import helpers

_MODULE_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "10_SQ2_threshold.py"
)
_spec = importlib.util.spec_from_file_location("threshold_reg_h3", _MODULE_PATH)
assert _spec is not None and _spec.loader is not None
tr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(tr)


def _synth_threshold(n=3000, gamma_true=0.012, beta1=0.3, beta2=4.0,
                     alpha1=0.0, alpha2=0.0, noise_sd=0.0015, n_clusters=50, seed=7):
    """Build synthetic data with a known threshold and known slopes.

    Parameters
    ----------
    n : int, default 3000
        Number of observations.
    gamma_true : float, default 0.012
        True threshold.
    beta1 : float, default 0.3
        Slope below the threshold.
    beta2 : float, default 4.0
        Slope above the threshold.
    alpha1 : float, default 0.0
        Intercept below the threshold.
    alpha2 : float, default 0.0
        Intercept above the threshold.
    noise_sd : float, default 0.0015
        Standard deviation of the noise.
    n_clusters : int, default 50
        Number of county-like clusters, so that bootstrap resampling has
        structure.
    seed : int, default 7
        Seed of the random generator.

    Returns
    -------
    tuple
        (y, q, X, w, cluster_ids) from helpers.make_synthetic_threshold_data.
    """
    return helpers.make_synthetic_threshold_data(
        n=n, gamma_true=gamma_true, beta1=beta1, beta2=beta2, alpha1=alpha1,
        alpha2=alpha2, noise_sd=noise_sd, n_clusters=n_clusters, seed=seed)


# =============================================================
# Unit conversion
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
# LR critical value derivation
# =============================================================
class TestLRCriticalValue:
    def test_derived_from_conf_level(self):
        # thr_est.R L211: c1 <- -2*log(1-sqrt(conf1)); at conf1=0.95 the formula
        # yields 7.3522767 (Hansen's Table I value rounds to 7.35). The constant
        # must be the derived value, not a hard-coded literal.
        import math
        assert tr.LR_CONF_LEVEL == 0.95
        expected = -2.0 * math.log(1.0 - math.sqrt(0.95))
        assert tr.LR_CRITICAL_VALUE == pytest.approx(expected, rel=0, abs=0)
        assert tr.LR_CRITICAL_VALUE == pytest.approx(7.35228, abs=5e-6)
        assert round(tr.LR_CRITICAL_VALUE, 2) == 7.35  # Hansen (2000) Table I


# =============================================================
# Verdict logic
# =============================================================
class TestAssignVerdict:
    # Signature: (estimation_ok, identification_ok, existence_supported,
    #             beta_above_supported, slope_increase_supported).
    # Stage 4A is an intersection-union test, so the slope evidence is two
    # booleans: the slope must steepen and the above-threshold slope must
    # itself be adverse. tests/test_sq2_iut.py enumerates all 2^5 inputs;
    # these cases pin specific readings.
    def test_supported_requires_existence_and_BOTH_slope_components(self):
        v = tr.assign_h3_verdict(estimation_ok=True, identification_ok=True,
                                 existence_supported=True,
                                 beta_above_supported=True,
                                 slope_increase_supported=True)
        assert v == tr.H3_VERDICT_SUPPORTED
        # Neither component alone is enough; that is the IUT.
        assert tr.assign_h3_verdict(
            estimation_ok=True, identification_ok=True, existence_supported=True,
            beta_above_supported=False, slope_increase_supported=True,
        ) == tr.H3_VERDICT_SLOPE_UP_BUT_NOT_ADVERSE
        assert tr.assign_h3_verdict(
            estimation_ok=True, identification_ok=True, existence_supported=True,
            beta_above_supported=True, slope_increase_supported=False,
        ) == tr.H3_VERDICT_NO_SLOPE_INCREASE

    def test_negative_point_estimate_alone_is_not_a_contradiction(self):
        # A downward shift has to be established by its own test; without it
        # the verdict is "no slope increase", not a claim about direction.
        v = tr.assign_h3_verdict(True, True, existence_supported=True,
                                 beta_above_supported=True,
                                 slope_increase_supported=False)
        assert v == tr.H3_VERDICT_NO_SLOPE_INCREASE

    def test_no_threshold_when_existence_fails(self):
        v = tr.assign_h3_verdict(True, True, existence_supported=False,
                                 beta_above_supported=True,
                                 slope_increase_supported=True)
        assert v == tr.H3_VERDICT_NO_THRESHOLD

    def test_insufficient_when_estimation_failed(self):
        v = tr.assign_h3_verdict(estimation_ok=False, identification_ok=True,
                                 existence_supported=True,
                                 beta_above_supported=True,
                                 slope_increase_supported=True)
        assert v == tr.H3_VERDICT_INSUFFICIENT

    def test_level_only_requires_existence(self):
        # Without existence support the verdict is NO_THRESHOLD.
        v = tr.assign_h3_verdict(True, True, existence_supported=False,
                                 beta_above_supported=False,
                                 slope_increase_supported=False)
        assert v == tr.H3_VERDICT_NO_THRESHOLD

# =============================================================
# Plus-one bootstrap p-value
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
        # The level-jump family calls this with no side argument, so the
        # default must be the two-sided estimator.
        rng = np.random.default_rng(11)
        diffs = rng.normal(0.4, 1.0, 1500)
        n = len(diffs)
        n_le, n_ge = int(np.sum(diffs <= 0)), int(np.sum(diffs >= 0))
        expected = min(2.0 * min((1 + n_le) / (1 + n), (1 + n_ge) / (1 + n)), 1.0)
        assert tr._plus_one_bootstrap_p(diffs, 0.0) == pytest.approx(expected)


class TestPlusOneOneSided:
    """Check the confirmatory slope test, H0: Delta-beta <= 0 vs H1: > 0."""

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

    def test_unknown_side_raises(self):
        with pytest.raises(ValueError, match="side must be one of"):
            tr._plus_one_bootstrap_p(np.array([1.0, 2.0]), 0.0, side="upper")

    def test_empty_is_nan_on_every_side(self):
        for side in tr.PLUS_ONE_SIDES:
            assert np.isnan(tr._plus_one_bootstrap_p(np.array([]), 0.0, side=side))


# =============================================================
# Weak-identification flags
# =============================================================
class TestWeakIdFlags:
    def _clean(self):
        grid = np.linspace(0.005, 0.02, 50)
        sse_seq = np.linspace(2.0, 1.0, 50)  # clear improvement (min well below null)
        return dict(tau_hat=0.012, grid=grid, sse_seq=sse_seq, sse_null=2.0,
                    n_low=800, n_high=1200)

    def test_clean_case_no_flags(self):
        f = tr.compute_weak_id_flags(**self._clean())
        assert f["weak_identification_flag"] is False
        assert f["weak_identification_reason"] == ""
        assert f["weak_identification_hard"] is False

    def test_grid_boundary_flag_is_hard(self):
        kw = self._clean()
        kw["tau_hat"] = kw["grid"][-1]
        f = tr.compute_weak_id_flags(**kw)
        assert f["threshold_at_grid_boundary"] is True
        assert f["weak_identification_hard"] is True
        assert "candidate-support boundary" in f["weak_identification_reason"]

    def test_flat_profile_flag_is_hard(self):
        kw = self._clean()
        kw["sse_seq"] = np.full(50, 2.0)  # no improvement
        f = tr.compute_weak_id_flags(**kw)
        assert f["objective_profile_flat"] is True
        assert f["weak_identification_hard"] is True

# =============================================================
# Level jump at the threshold
# =============================================================
def _delta_via_slope_inference(fit, tau):
    """Compute the level jump J(tau) through regime_relationship.

    The covariance does not enter this point estimate (a zero vcov only
    zeroes the slope SE), so a zero matrix isolates the arithmetic.

    Parameters
    ----------
    fit : dict
        Fit from fit_regime_ols.
    tau : float
        Threshold.

    Returns
    -------
    dict
        Output of regime_relationship.
    """
    k = len(fit["coef"])
    vcov = np.zeros((k, k))
    return tr.regime_relationship(fit, vcov, tau)


class TestLevelJump:
    def test_delta_location_invariant(self):
        # delta = (a2-a1) + (b2-b1)*tau must be invariant to the origin of the
        # threshold variable; alpha2-alpha1 is not.
        y, q, X, w, cid = _synth_threshold(alpha1=0.1, alpha2=0.5, beta1=0.3,
                                           beta2=4.0, noise_sd=0.0, seed=5)
        gamma = 0.012  # == gamma_true, so the partition matches the DGP exactly
        fit1 = tr.fit_regime_ols(y, q, X, gamma)
        cond1 = _delta_via_slope_inference(fit1, gamma)
        c = 0.05
        fit2 = tr.fit_regime_ols(y, q + c, X, gamma + c)
        cond2 = _delta_via_slope_inference(fit2, gamma + c)
        # delta invariant to within 1e-8 relative
        assert cond2["estimated_level_discontinuity"] == pytest.approx(
            cond1["estimated_level_discontinuity"], rel=1e-8)
        # alpha_above - alpha_below is not the jump: it moves with the origin.
        adiff1 = cond1["alpha_above"] - cond1["alpha_below"]
        adiff2 = cond2["alpha_above"] - cond2["alpha_below"]
        assert abs(adiff2 - adiff1) > 1e-6

# =============================================================
# Plus-one p across sign regimes
# =============================================================
class TestPlusOnePSignRegimes:
    def test_all_positive_negative_symmetric_in_unit_interval(self):
        rng = np.random.default_rng(3)
        for diffs in (np.full(1000, 5.0), np.full(1000, -5.0), rng.normal(0, 1, 4000)):
            for side in tr.PLUS_ONE_SIDES:
                p = tr._plus_one_bootstrap_p(diffs, 0.0, side=side)
                assert 0.0 < p <= 1.0


# =============================================================
# Summary schema and narrative consistency
# =============================================================
# The Stage-5 thesis-ready row, in stage order. A column named here is one the
# thesis may read; level_jump* and shape_label are deliberately absent. The
# Stage-2b block is the Hansen heteroskedastic LR confidence set, whose bounds
# travel with their qualifying flags (test_sq2_stage2_is_quarantined.py).
REQUIRED_H3_SUMMARY_COLUMNS = [
    "outcome", "outcome_label", "sample_definition", "n_tracts", "n_counties",
    "analysis_unit", "regression_weighting", "dependence_assumption", "heteroskedasticity",
    # Stage 1. multiplicity_correction states what the artefact applied.
    "existence_p_raw", "threshold_supported", "multiplicity_correction",
    # Stage 2: tau_hat, then the Hansen heteroskedastic LR confidence set.
    # The bounds appear with n_components, the disconnected flag and the
    # full-support flag; bounds alone would read as an interval the
    # criterion did not grant.
    "tau_hat", "tau_hat_pct",
    "tau_ci_method", "tau_ci_confidence_level", "tau_ci_ok",
    "tau_ci_failure_reason", "tau_ci_low", "tau_ci_high",
    "tau_ci_low_pct", "tau_ci_high_pct",
    "tau_ci_n_accepted", "tau_ci_n_candidates", "tau_ci_n_components",
    "tau_ci_disconnected", "tau_ci_covers_full_support",
    # Stage 2b, continued: the primary HLS set's status and the nonpar=2
    # bandwidth. tau_ci_* describes the Hansen comparison layer, so without
    # hls_ok the summary could show LR bounds while the primary set failed.
    "hls_ok", "hls_failure_reason",
    "eta_diagnostic_nonpar2_bandwidth",
    # Stage 3
    "alpha_below", "beta_below", "alpha_above", "beta_above",
    # Stage 4A
    "slope_hypothesis", "delta_beta", "delta_beta_se", "slope_p_one_sided",
    "slope_increase_supported",
    # Stage 4B (descriptive)
    "fitted_below_at_tau", "fitted_above_at_tau",
    "estimated_level_discontinuity", "level_discontinuity_inference",
    # Stage 5 + diagnostics + provenance
    "outcome_h3_verdict", "pattern_label", "n_below", "n_above",
    "weak_identification_flag", "weak_identification_reason",
    "existence_bootstrap_draws", "seed",
    "model_specification", "fiar_definition",
]


def _fake_result(outcome, verdict, **over):
    """Build a fake per-cell result row for build_h3_summary.

    Parameters
    ----------
    outcome : str
        Outcome code, e.g. "CER".
    verdict : str
        H3 verdict of the row.
    **over
        Fields that replace the defaults.

    Returns
    -------
    dict
        Result row with every field build_h3_summary reads.
    """
    base = dict(
        outcome=outcome, outcome_label=f"{outcome} label", sample_definition="sample",
        n_tracts=1000, n_counties=100, estimation_ok=True, model_specification="fully_switching",
        weighting="policy", fiar_definition="CBO", tau_hat=0.012,
        tau_ci_low_cluster=0.010, tau_ci_high_cluster=0.014, existence_p_raw=0.01,
        threshold_supported=True, beta_below=0.3, beta_above=4.0,
        # Which cell this row is. build_h3_summary reads these first; without
        # them a fake row would exercise only the .get() defaults.
        threshold_variable="FIAR", threshold_variable_column="FIAR_median",
        specification="bivariate", control_cols="(none)", n_controls=0,
        primary_specification=True, is_thesis_primary_cell=True,
        # The second slope component and the jump test.
        beta_above_se=0.5, beta_above_z=8.0, beta_above_p_one_sided=0.001,
        beta_above_supported=True,
        level_jump_se_jumpspec=0.01, level_jump_z_jumpspec=1.5,
        level_jump_p_one_sided_jumpspec=0.07,
        beta_difference=3.7, beta_difference_ci_low=1.0, beta_difference_ci_high=6.0,
        slope_change_p_raw_one_sided=0.001, slope_change_p_holm_one_sided=0.002,
        slope_decrease_p_raw_one_sided=0.999, slope_decrease_p_holm_one_sided=0.999,
        slope_change_contradicted=False,
        slope_change_supported=True, shape_label="Upward slope shift: positive relationship "
                                                 "becomes steeper",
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
            "DII": _fake_result("DII", tr.H3_VERDICT_NO_SLOPE_INCREASE,
                                slope_change_supported=False),
        }
        df = tr.build_h3_summary(list(results.values()), mode="final", n_boot=2000, seed=42)
        for col in REQUIRED_H3_SUMMARY_COLUMNS:
            assert col in df.columns, f"missing required column {col}"
        assert len(df) == 3
        assert set(df["outcome"]) == {"CER", "CDI", "DII"}
        # Readable-unit companions are present and correct.
        assert df.loc[df.outcome == "CER", "tau_hat_pct"].iloc[0] == pytest.approx(1.2)

    def test_the_structurally_null_bandwidth_column_is_gone(self):
        """Check that the summary has no eta_bandwidth column.

        The primary nonpar=1 path has no bandwidth, so the column would be
        null in every cell; its nonpar=2 companion stays.
        """
        results = {o: _fake_result(o, tr.H3_VERDICT_SUPPORTED) for o in ("CER", "CDI", "DII")}
        df = tr.build_h3_summary(list(results.values()), mode="final", n_boot=2000, seed=42)
        assert "eta_bandwidth" not in df.columns
        assert "eta_diagnostic_nonpar2_bandwidth" in df.columns
        assert len(df.columns) == 102

    def test_bootstrap_draws_recorded(self):
        results = {o: _fake_result(o, tr.H3_VERDICT_SUPPORTED) for o in ("CER", "CDI", "DII")}
        df = tr.build_h3_summary(list(results.values()), mode="final", n_boot=2000, seed=7)
        assert (df["existence_bootstrap_draws"] == 2000).all()
        assert (df["seed"] == 7).all()
        assert (df["valid_for_inference"]).all()

    def test_smoke_mode_flagged_invalid(self):
        results = {o: _fake_result(o, tr.H3_VERDICT_SUPPORTED) for o in ("CER", "CDI", "DII")}
        df = tr.build_h3_summary(list(results.values()), mode="smoke", n_boot=100, seed=7)
        assert (~df["valid_for_inference"]).all()
        assert (df["run_mode"] == "smoke").all()


# =============================================================
# Control-exclusion decomposition: join miss vs suppression
# =============================================================
class TestControlExclusionDecomposition:
    def _df(self):
        import pandas as pd
        # 3 clean, 2 ACS join misses (all ACS raw NaN), 1 present-but-suppressed
        # (row present -> tenure_total=0 so homeownership_rate = NaN via 0/0).
        rows = []
        for _ in range(3):  # clean
            rows.append(dict(homeownership_rate=0.6, poverty_rate=0.1, sfha_share=0.5,
                             prefirm_share=0.2, tenure_total=100.0, owner_occupied=60.0,
                             poverty_total=100.0, below_poverty=10.0))
        for _ in range(2):  # join miss: no ACS row -> all raw NaN, rates NaN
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
# Realised estimand labelling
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
# Estimated pattern vs statistical evidence
# =============================================================
class TestSlopePattern:
    def test_cer_pattern_positive_to_near_zero_negative(self):
        p = tr.describe_slope_pattern(2.57, -0.35)
        assert p == tr.GL.label("slope_pattern").format(
            below="positive", above="near-zero/slightly negative")
        assert "near-zero" in p and "negative" in p

    def test_nan_pattern(self):
        assert tr.describe_slope_pattern(float("nan"), 1.0) == "n/a"


# =============================================================
# Singular/plural narrative
# =============================================================
class TestSingularPlural:
    @staticmethod
    def _res(verdicts, supported):
        return {o: dict(outcome_h3_verdict=verdicts[o], threshold_supported=supported[o])
                for o in ("CER", "CDI", "DII")}

    def test_one_threshold_is_singular(self):
        r = self._res({"CER": tr.H3_VERDICT_NO_SLOPE_INCREASE,
                       "CDI": tr.H3_VERDICT_NO_THRESHOLD, "DII": tr.H3_VERDICT_NO_THRESHOLD},
                      {"CER": True, "CDI": False, "DII": False})
        s = tr._overall_h3_conclusion(r)
        # Singular subject-verb agreement for one outcome.
        assert "CER has a supported threshold" in s
        assert "have a supported threshold" not in s

    def test_two_thresholds_is_plural(self):
        r = self._res({"CER": tr.H3_VERDICT_NO_SLOPE_INCREASE,
                       "CDI": tr.H3_VERDICT_NO_SLOPE_INCREASE,
                       "DII": tr.H3_VERDICT_NO_THRESHOLD},
                      {"CER": True, "CDI": True, "DII": False})
        s = tr._overall_h3_conclusion(r)
        # Plural agreement for two outcomes.
        assert "CER, CDI have a supported threshold" in s
        assert "has a supported threshold" not in s

# =============================================================
# Unsupported splits retained in CSV; family sizes
# =============================================================
class TestUnsupportedRetentionAndFamilySize:
    def test_unsupported_outcome_keeps_technical_estimates_in_csv(self):
        # An unsupported outcome shows only "candidate split" in the console,
        # but its tau and its Stage-2b set still reach the machine-readable
        # summary. A verdict is not a reason to withhold an estimate.
        results = {
            "CER": _fake_result("CER", tr.H3_VERDICT_SUPPORTED),
            "CDI": _fake_result("CDI", tr.H3_VERDICT_NO_THRESHOLD, threshold_supported=False,
                                tau_hat=0.009, tau_ci_ok=True,
                                tau_ci_low=0.007, tau_ci_high=0.013,
                                tau_ci_n_accepted=412, tau_ci_n_components=3,
                                tau_ci_disconnected=True),
            "DII": _fake_result("DII", tr.H3_VERDICT_NO_THRESHOLD, threshold_supported=False),
        }
        df = tr.build_h3_summary(list(results.values()), mode="final", n_boot=2000,
                                 seed=1).set_index("outcome")
        assert not df.loc["CDI", "threshold_supported"]
        assert df.loc["CDI", "tau_hat"] == pytest.approx(0.009)      # retained
        # The Stage-2b set is retained with its qualifiers: the bounds say
        # 0.7%-1.3%, and the component/disconnected columns say that span is not
        # a single interval.
        assert df.loc["CDI", "tau_ci_low"] == pytest.approx(0.007)
        assert df.loc["CDI", "tau_ci_high"] == pytest.approx(0.013)
        assert df.loc["CDI", "tau_ci_n_accepted"] == 412
        assert df.loc["CDI", "tau_ci_n_components"] == 3
        assert bool(df.loc["CDI", "tau_ci_disconnected"]) is True
        assert df.loc["CDI", "tau_ci_method"] == tr.TAU_CI_METHOD

    def test_no_family_size_column_survives(self):
        """Check that no family-size or Holm column is emitted.

        There is no test family, so no family size. A constant family_size
        column would describe a correction the analysis does not apply,
        and a reader would take it as evidence that one was made.
        """
        results = {o: _fake_result(o, tr.H3_VERDICT_SUPPORTED)
                   for o in ("CER", "CDI", "DII")}
        df = tr.build_h3_summary(list(results.values()), mode="final", n_boot=2000, seed=1)
        for dead in ("existence_family_size", "slope_family_size",
                     "level_jump_family_size", "existence_p_holm",
                     "slope_p_one_sided_holm"):
            assert dead not in df.columns, f"{dead} survived D-A"
        # The artefact states what it did instead.
        assert (df["multiplicity_correction"].str.lower().str.startswith("none")).all()


# =============================================================
# Realised sample descriptions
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
                                         n_before_completeness_filter=40052,
                                         n_full_exit_retained=3552)
        assert "3,552 full-market-exit tracts (CER=1) retained" in s

    def test_intensive_margin_has_no_exit_clause(self):
        s = tr._sample_definition_string("CDI", n_tracts=36500,
                                         n_before_completeness_filter=40049, n_full_exit_retained=0)
        assert "intensive margin" in s and "full-market-exit" not in s

    def test_intensive_margin_states_the_floor(self):
        # The realised sample description states the CDI/DII floor, not just
        # "survivor tracts".
        s = tr._sample_definition_string("CDI", n_tracts=100,
                                         n_before_completeness_filter=120, n_full_exit_retained=0)
        assert f">= {tr.MIN_POLICIES_BOTH_YEARS} in-force policies" in s
        # The floor applies to both years (docs/preregistration_sq2.md,
        # entry 2), so the description must say so.
        assert "BOTH" in s


# =============================================================
# One CDI/DII sample rule for the primary and the battery
# =============================================================
class TestOutcomeBaseFilters:
    """Check apply_outcome_base_filters, the one sample rule.

    prepare_outcome_sample (primary) and 10b's _variant_estimate both use
    it.
    """

    @staticmethod
    def _panel():
        """Build six tracts with a baseline count of 200 each."""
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
        """Build the same tracts with two below the floor in the baseline year.

        Only the S3 (baseline-year) leg can remove these rows. One of them
        (y1 = 250) clears the later-year floor, so it can leave for no other
        reason.
        """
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
        # CER is exempt from both legs (docs/preregistration_sq2.md, entry 2):
        # its extensive margin is the tracts that lost policies, and a
        # baseline floor would remove exactly the thin tracts it is about.
        df = self._panel_thin_baseline()
        log = []
        out = tr.apply_outcome_base_filters(df, "CER", log)
        assert len(out) == len(df)
        assert (out["n_policies"] < tr.MIN_POLICIES_BOTH_YEARS).sum() == 2
        assert log == []

    def test_intensive_outcomes_drop_below_the_floor(self):
        for outcome in ("CDI", "DII", "CDI_building", "DII_combined"):
            df = self._panel()
            log = []
            out = tr.apply_outcome_base_filters(df, outcome, log)
            assert list(out["n_policies_y1"]) == [10.0, 11.0, 250.0], outcome
            # Each step lands in the attrition log under its own id.
            assert [row[0] for row in log] == [
                f"H3-{outcome}-S1", f"H3-{outcome}-S2", f"H3-{outcome}-S3"]
            assert log[0][2] == 1        # the full exit
            assert log[1][2] == 2        # y1 = 1 and y1 = 9
            assert log[2][2] == 0        # every baseline count is 200 here

    def test_baseline_leg_removes_tracts_thin_in_the_earlier_year(self):
        # The baseline-year leg in isolation: these rows clear the later-year
        # floor and leave only because of the baseline year.
        for outcome in ("CDI", "DII"):
            df = self._panel_thin_baseline()
            log = []
            out = tr.apply_outcome_base_filters(df, outcome, log)
            assert list(out["n_policies_y1"]) == [10.0], outcome
            assert log[2][0] == f"H3-{outcome}-S3"
            assert log[2][2] == 2        # n_policies = 3 and 9
            # The later-year leg could not remove them.
            assert log[1][2] == 2        # still only y1 = 1 and y1 = 9

    def test_baseline_leg_uses_the_regression_weight_column(self):
        # The floor and the weight read the same column, so they cannot
        # disagree about the baseline count. Moving n_policies alone must
        # move the sample.
        df = self._panel_thin_baseline()
        before = tr.apply_outcome_base_filters(df, "CDI", [])
        lifted = df.copy()
        lifted["n_policies"] = 200.0          # only the weight column changes
        after = tr.apply_outcome_base_filters(lifted, "CDI", [])
        assert len(before) == 1 and len(after) == 3

    def test_cer_denominator_divergence_raises(self):
        # The CER denominator cross-check must stop the run, not just print.
        import pandas as pd
        df = pd.DataFrame({
            "unit_id": ["01001000100", "01001000200", "01001000300"],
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
            "unit_id": ["01001000100", "01001000200"],
            "n_policies": [10.0, 20.0],
            "n_policies_basecheck": [10.0, float("nan")],
        })
        with pytest.raises(RuntimeError, match="CER denominator divergence"):
            tr._assert_cer_denominator_agrees(df, 2023)

    def test_cer_denominator_agreement_passes(self):
        import pandas as pd
        df = pd.DataFrame({
            "unit_id": ["01001000100", "01001000200"],
            "n_policies": [10.0, 20.0],
            "n_policies_basecheck": [10.0, 20.0],
        })
        assert tr._assert_cer_denominator_agrees(df, 2023) is None
        assert tr.CER_DENOMINATOR_TOLERANCE == 0


    def test_primary_and_battery_see_the_same_rows(self):
        # The battery calls the same function with the same frame, so the two
        # samples are equal by construction rather than by two matching literals.
        df = self._panel()
        primary = tr.apply_outcome_base_filters(df, "CDI", [])
        battery = tr.apply_outcome_base_filters(df, "CDI", [])
        assert list(primary["fips11"]) == list(battery["fips11"])


# =============================================================
# Loading 10b
# =============================================================
def _load_robustness_module(alias: str):
    """Load 10b_SQ2_robustness.py by file path.

    The file name starts with a digit, so it cannot be imported. Its
    pipeline is guarded behind __main__, so loading runs nothing.

    Parameters
    ----------
    alias : str
        Module name to load it under.

    Returns
    -------
    module
        The loaded module.
    """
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
# Smoke summary path
# =============================================================
def _smoke_summary_path() -> str:
    """Return the smoke-run H3 summary path, as the script resolves it.

    The path is asked of resolve_out_dirs rather than spelled here, so a
    guard cannot drift onto a path the writer no longer uses.

    Returns
    -------
    str
        Path of threshold_h3_summary.csv under the smoke results directory.
    """
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(tr.resolve_out_dirs("smoke", repo)["results_dir"],
                        tr.THRESHOLD_H3_SUMMARY_FILENAME)

class TestSmokeRegression:
    def test_guard_reads_the_path_the_script_writes(self):
        # resolve_out_dirs is the one definition of where a smoke run lands.
        assert _smoke_summary_path().endswith(
            os.path.join("smoke", "output", "tables", "sq2", "primary", "threshold_h3_summary.csv"))


# =============================================================
# H2 decision rule (docs/preregistration_sq2.md, entry 5)
# -------------------------------------------------------------
# The verdict branches are unit-tested rather than read off a run: at the
# smoke draw count the plus-one p cannot fall below 2/(1+n_boot), so the Holm
# floor across three outcomes sits above alpha and no smoke run can reach the
# "supported" branch.
# =============================================================

class TestH2VerdictRule:
    """Check that assign_h2_verdict implements entry 5's three branches."""

    @staticmethod
    def _rob():
        return _load_robustness_module("_rob_for_h2_verdict")

    def test_significant_and_adverse_is_supported(self) -> None:
        rob = self._rob()
        assert rob.assign_h2_verdict(0.01, 0.5, 0.05) == rob.H2_VERDICT_SUPPORTED

    def test_significant_but_favourable_is_contradicted_not_merely_unsupported(self) -> None:
        # Entry 5 singles out this branch: data that speak against the
        # hypothesis differ from data that fail to speak.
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


class TestH2Family:
    """Check that the confirmatory set is CER, CDI and DII, without CTU."""

    @staticmethod
    def _rob():
        return _load_robustness_module("_rob_for_h2_family")

    def test_the_confirmatory_set_is_exactly_three_outcomes(self) -> None:
        """Check H2_FAMILY, the list of outcomes that get a verdict.

        It is a membership list, not a correction family; nothing is
        corrected across it.
        """
        rob = self._rob()
        assert rob.H2_FAMILY == ["CER", "CDI", "DII"]
        assert len(rob.H2_FAMILY) == 3

    def test_ctu_is_descriptive_and_not_in_the_family(self) -> None:
        rob = self._rob()
        assert rob.H2_DESCRIPTIVE == ["CTU"]
        assert "CTU" not in rob.H2_FAMILY
        assert not set(rob.H2_FAMILY) & set(rob.H2_DESCRIPTIVE)


class TestH2OutputSchema:
    """Check the schema of the H2 table; its numbers are not frozen here."""

    REQUIRED = {
        "outcome", "role", "n_tracts", "n_counties", "total_weight",
        "mean_change", "mean_change_pp", "ci_low_pp", "ci_high_pp",
        "p_two_raw", "p_one_adverse", "verdict", "caveat",
        "multiplicity_correction", "alpha", "bootstrap_draws", "seed",
        "weighting", "weight_variable", "run_mode", "valid_for_inference",
    }

    def _frame(self):
        import pandas as pd
        csv = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           "output", "tables", "sq2", "robustness", "threshold_h2_year_change.csv")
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

    def test_confirmatory_rows_carry_a_verdict_and_descriptive_rows_do_not(self) -> None:
        """Check that the role split shows in the verdict, not in a p_holm.

        The raw two-sided p is present for every row, including CTU. CTU
        lacks a verdict because of what that margin means, not because of
        multiplicity.
        """
        import numpy as _np
        df = self._frame()
        conf = df[df["role"] == "confirmatory"]
        desc = df[df["role"] == "descriptive"]
        assert set(conf["outcome"]) == {"CER", "CDI", "DII"}
        assert _np.isfinite(conf["p_two_raw"].to_numpy(dtype=float)).all()
        assert (conf["verdict"] != "descriptive -- no verdict").all()
        assert "p_holm" not in df.columns
        if len(desc):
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
# Residual diagnostics for the fitted two-regime model
# =============================================================
# There is no RESET test: the threshold is the modelled nonlinearity, so a
# pooled-linear RESET would reject where the model is right.

class TestW6RegimeResidualDiagnostics:
    """Check influence, the regime split and the per-regime VIF.

    The fixture is a two-regime DGP fitted with the module's own
    fit_regime_ols, so the diagnostics describe the object they are
    computed on.
    """

    def _fit(self, n=600, seed=101, k_controls=2):
        """Fit a synthetic two-regime model with a threshold at 0.015."""
        import numpy as _np
        rng = _np.random.default_rng(seed)
        q = rng.uniform(0.0, 0.03, size=n)
        X = rng.normal(size=(n, k_controls))
        w = rng.uniform(1.0, 40.0, size=n)
        tau = 0.015
        y = (0.1 + 2.0 * q + (q > tau) * (0.2 + 8.0 * (q - tau))
             + X @ _np.array([0.3, -0.2][:k_controls])
             + rng.normal(scale=0.05, size=n))
        fit = tr.fit_regime_ols(y, q, X, tau)
        return fit, q, X, w, (q <= tau), tau

    # ---- influence ----

    def test_leverages_sum_to_the_number_of_parameters(self) -> None:
        fit, _q, _X, w, below, _tau = self._fit()
        d = tr.regime_residual_diagnostics(fit, below)
        assert d["leverage"].sum() == pytest.approx(fit["Z"].shape[1], rel=1e-9)
        assert d["k_params"] == fit["Z"].shape[1]

    def test_leverage_lies_in_the_unit_interval(self) -> None:
        fit, _q, _X, w, below, _tau = self._fit()
        lev = tr.regime_residual_diagnostics(fit, below)["leverage"]
        assert lev.min() >= 0.0 and lev.max() <= 1.0

    def test_export_row_count_equals_the_estimation_n(self) -> None:
        fit, q, _X, w, below, _tau = self._fit(n=350, seed=103)
        d = tr.regime_residual_diagnostics(fit, below)
        for key in ("leverage", "std_resid", "cooks_d", "regime_below"):
            assert len(d[key]) == len(q), key

    # ---- regime consistency ----

    def test_every_observation_is_in_exactly_one_regime(self) -> None:
        import numpy as _np
        fit, q, _X, w, below, tau = self._fit()
        d = tr.regime_residual_diagnostics(fit, below)
        ind = d["regime_below"]
        assert set(_np.unique(ind)) <= {0, 1}
        assert int((ind == 1).sum()) + int((ind == 0).sum()) == len(q)
        # The indicator is the threshold rule, not a re-derivation.
        assert _np.array_equal(ind == 1, q <= tau)

    def test_studentised_residuals_average_about_zero_in_each_regime(self) -> None:
        fit, _q, _X, w, below, _tau = self._fit(n=4_000, seed=104)
        sr = tr.regime_residual_diagnostics(fit, below)["std_resid"]
        assert abs(float(sr[below].mean())) < 0.05
        assert abs(float(sr[~below].mean())) < 0.05

    def test_cooks_d_uses_the_project_wide_definition(self) -> None:
        import numpy as _np
        fit, _q, _X, w, below, _tau = self._fit(n=300, seed=105)
        d = tr.regime_residual_diagnostics(fit, below)
        expected = (d["std_resid"] ** 2 / d["k_params"]) * (
            d["leverage"] / (1.0 - d["leverage"]))
        assert _np.allclose(d["cooks_d"], expected, rtol=1e-9)

    # ---- per-regime VIF ----

    def test_regime_vif_covers_the_threshold_variable_and_every_control(self) -> None:
        """Check that the table uses the control names the caller passes.

        The names are not inferred from the column count, because the
        censoring control sets have one and two columns.
        """
        _fit, q, X, w, below, tau = self._fit()
        names = [f"ctrl{i}" for i in range(X.shape[1])]
        vf = tr.regime_vif_table(q, X, below, "CER", tau, names)
        assert set(vf["regime"]) == {"below", "above"}
        assert set(vf["predictor"]) == {"fiar", *names}
        assert len(vf) == 2 * (1 + len(names))

    def test_regime_vif_rejects_a_wrong_length_name_list(self) -> None:
        _fit, q, X, w, below, tau = self._fit()
        with pytest.raises(ValueError, match="x_names"):
            tr.regime_vif_table(q, X, below, "CER", tau, ["only_one"])

    def test_regime_vif_says_what_it_extends(self) -> None:
        """Check that the table names the collinearity table it extends."""
        _fit, q, X, w, below, tau = self._fit()
        X4 = np.column_stack([X, X[:, :1] * 0.5, X[:, :1] * -0.25])
        vf = tr.regime_vif_table(q, X4, below, "CER", tau)
        assert "sq2_collinearity_by_regime.csv" in vf["extends"].iloc[0]
        assert "FIAR" in vf["extends"].iloc[0]
