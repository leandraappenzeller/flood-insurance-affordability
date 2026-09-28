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
# =============================================================
# Verdict logic (Section 4)
# =============================================================
class TestAssignVerdict:
    # Signature since D-C (2026-08-20):
    #   (estimation_ok, identification_ok, existence_supported,
    #    beta_above_supported, slope_increase_supported)
    # Stage 4A became an INTERSECTION-UNION test, so the slope evidence is TWO
    # booleans, not one: the slope must steepen AND the above-threshold slope
    # must itself be adverse. Every call below carries both.
    # tests/test_sq2_iut.py enumerates all 2^5 inputs; these cases pin the
    # specific readings this file has always pinned.
    def test_supported_requires_existence_and_BOTH_slope_components(self):
        v = tr.assign_h3_verdict(estimation_ok=True, identification_ok=True,
                                 existence_supported=True,
                                 beta_above_supported=True,
                                 slope_increase_supported=True)
        assert v == tr.H3_VERDICT_SUPPORTED
        # neither component alone is enough -- that IS the IUT
        assert tr.assign_h3_verdict(
            estimation_ok=True, identification_ok=True, existence_supported=True,
            beta_above_supported=False, slope_increase_supported=True,
        ) == tr.H3_VERDICT_SLOPE_UP_BUT_NOT_ADVERSE
        assert tr.assign_h3_verdict(
            estimation_ok=True, identification_ok=True, existence_supported=True,
            beta_above_supported=True, slope_increase_supported=False,
        ) == tr.H3_VERDICT_NO_SLOPE_INCREASE

    def test_negative_point_estimate_alone_is_not_a_contradiction(self):
        # THE behavioural change. Under the two-sided design a rejecting slope
        # test with beta_diff < 0 produced CONTRADICTED. Now a downward shift has
        # to be established by its own test; without it the verdict is the
        # honest "decomposition inconclusive", not a claim about direction.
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

    # --- T5: level-only branch, and all six precedence branches ---
    def test_level_only_requires_existence(self):
        # A level jump alone with existence NOT supported -> NO_THRESHOLD, never LEVEL_ONLY.
        v = tr.assign_h3_verdict(True, True, existence_supported=False,
                                 beta_above_supported=False,
                                 slope_increase_supported=False)
        assert v == tr.H3_VERDICT_NO_THRESHOLD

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
                    n_low=800, n_high=1200)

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
        assert "candidate-support boundary" in f["weak_identification_reason"]

    def test_flat_profile_flag_is_hard(self):
        kw = self._clean(); kw["sse_seq"] = np.full(50, 2.0)  # no improvement
        f = tr.compute_weak_id_flags(**kw)
        assert f["objective_profile_flat"] is True
        assert f["weak_identification_hard"] is True

# =============================================================
# Bootstrap slope-change: cluster resampling + power/calibration
# =============================================================
# =============================================================
# Level jump at the threshold (Task 1 / T1, T2)
# =============================================================
def _delta_via_slope_inference(fit, tau):
    """J(tau) from the real regime_relationship() path. The covariance is
    irrelevant to this POINT estimate -- a zero vcov only zeroes the slope SE --
    so a zero matrix isolates the arithmetic under test."""
    k = len(fit["coef"])
    vcov = np.zeros((k, k))
    return tr.regime_relationship(fit, vcov, tau)


class TestLevelJump:
    def test_delta_location_invariant(self):
        # T1 (central correctness): delta = (a2-a1) + (b2-b1)*tau must be invariant
        # to the ORIGIN of the threshold variable; alpha2-alpha1 must NOT be.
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
        # alpha_above - alpha_below is NOT the jump: it moves with the origin shift
        adiff1 = cond1["alpha_above"] - cond1["alpha_below"]
        adiff2 = cond2["alpha_above"] - cond2["alpha_below"]
        assert abs(adiff2 - adiff1) > 1e-6

# =============================================================
# Family 3 membership (Task 1 / T3)
# =============================================================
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
# The Stage-5 thesis-ready row, in stage order. A column named here is one the
# thesis is entitled to read; a column NOT here (level_jump*, shape_label) was
# removed by an explicit D4 decision. The Stage-2b block below is the Hansen
# heteroskedastic LR confidence set, and every bound in it is required to travel
# with the flags that qualify it -- test_sq2_stage2_is_quarantined.py pins that
# contract, and pins that the set still decides nothing.
REQUIRED_H3_SUMMARY_COLUMNS = [
    "outcome", "outcome_label", "sample_definition", "n_tracts", "n_counties",
    "analysis_unit", "regression_weighting", "dependence_assumption", "heteroskedasticity",
    # Stage 1
    # D-A (2026-08-20): existence_p_holm / existence_family_size removed;
    # multiplicity_correction added, so the artefact states what it applied.
    "existence_p_raw", "threshold_supported", "multiplicity_correction",
    # Stage 2 -- tau_hat, then the Hansen heteroskedastic LR confidence set.
    # The bounds are REQUIRED to appear together with n_components, the
    # disconnected flag and the full-support flag: bounds alone would read as an
    # interval the criterion did not grant.
    "tau_hat", "tau_hat_pct",
    "tau_ci_method", "tau_ci_confidence_level", "tau_ci_ok",
    "tau_ci_failure_reason", "tau_ci_low", "tau_ci_high",
    "tau_ci_low_pct", "tau_ci_high_pct",
    "tau_ci_n_accepted", "tau_ci_n_candidates", "tau_ci_n_components",
    "tau_ci_disconnected", "tau_ci_covers_full_support",
    # Stage 2b, continued: the PRIMARY set's status (T-012) and the nonpar=2
    # bandwidth (T-013; the structurally null eta_bandwidth column left the
    # summary in CL-1 B5, X-020). hls_ok is required here because
    # tau_ci_* describes the Hansen COMPARISON layer: without it the summary
    # can show LR bounds while the primary HLS set silently failed.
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
    base = dict(
        outcome=outcome, outcome_label=f"{outcome} label", sample_definition="sample",
        n_tracts=1000, n_counties=100, estimation_ok=True, model_specification="fully_switching",
        weighting="policy", fiar_definition="CBO", tau_hat=0.012,
        tau_ci_low_cluster=0.010, tau_ci_high_cluster=0.014, existence_p_raw=0.01,
        threshold_supported=True, beta_below=0.3, beta_above=4.0,
        # C2.3/C2.4: which cell this row is. build_h3_summary reads these
        # first, and a fake row without them would exercise only the
        # .get() defaults rather than the real path.
        threshold_variable="FIAR", threshold_variable_column="FIAR_median",
        specification="bivariate", control_cols="(none)", n_controls=0,
        primary_specification=True, is_thesis_primary_cell=True,
        # D-C's second component and D-D's jump test.
        beta_above_se=0.5, beta_above_z=8.0, beta_above_p_one_sided=0.001,
        beta_above_supported=True,
        level_jump_se_jumpspec=0.01, level_jump_z_jumpspec=1.5,
        level_jump_p_one_sided_jumpspec=0.07,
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
            "DII": _fake_result("DII", tr.H3_VERDICT_NO_SLOPE_INCREASE, slope_change_supported=False),
        }
        df = tr.build_h3_summary(list(results.values()), mode="final", n_boot=2000, seed=42)
        for col in REQUIRED_H3_SUMMARY_COLUMNS:
            assert col in df.columns, f"missing required column {col}"
        assert len(df) == 3
        assert set(df["outcome"]) == {"CER", "CDI", "DII"}
        # readable-unit companions present and correct
        assert df.loc[df.outcome == "CER", "tau_hat_pct"].iloc[0] == pytest.approx(1.2)

    def test_the_structurally_null_bandwidth_column_is_gone(self):
        """X-020 (CL-1 B5): the primary nonpar=1 path has no bandwidth, so the
        eta_bandwidth column was null in every cell; it left the summary
        (103 -> 102). Its nonpar=2 companion stays."""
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

    def test_nan_pattern(self):
        assert tr.describe_slope_pattern(float("nan"), 1.0) == "n/a"


# =============================================================
# Joint-break verdict + singular/plural narrative (Items 5, 6)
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
        # Singular subject-verb agreement for ONE outcome.
        assert "CER has a supported threshold" in s
        assert "have a supported threshold" not in s

    def test_two_thresholds_is_plural(self):
        r = self._res({"CER": tr.H3_VERDICT_NO_SLOPE_INCREASE, "CDI": tr.H3_VERDICT_NO_SLOPE_INCREASE,
                       "DII": tr.H3_VERDICT_NO_THRESHOLD},
                      {"CER": True, "CDI": True, "DII": False})
        s = tr._overall_h3_conclusion(r)
        # Plural agreement for TWO outcomes.
        assert "CER, CDI have a supported threshold" in s
        assert "has a supported threshold" not in s

# =============================================================
# Unsupported splits retained in CSV; family sizes (Items 7, 8)
# =============================================================
class TestUnsupportedRetentionAndFamilySize:
    def test_unsupported_outcome_keeps_technical_estimates_in_csv(self):
        # Item 7: an unsupported outcome shows only "candidate split" in the console
        # but its tau and its Stage-2b set must still reach the machine-readable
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
        df = tr.build_h3_summary(list(results.values()), mode="final", n_boot=2000, seed=1).set_index("outcome")
        assert not df.loc["CDI", "threshold_supported"]
        assert df.loc["CDI", "tau_hat"] == pytest.approx(0.009)      # retained
        # The Stage-2b set is retained too, WITH the qualifiers: the bounds say
        # 0.7%-1.3%, and the component/disconnected columns say that span is not
        # a single interval.
        assert df.loc["CDI", "tau_ci_low"] == pytest.approx(0.007)
        assert df.loc["CDI", "tau_ci_high"] == pytest.approx(0.013)
        assert df.loc["CDI", "tau_ci_n_accepted"] == 412
        assert df.loc["CDI", "tau_ci_n_components"] == 3
        assert bool(df.loc["CDI", "tau_ci_disconnected"]) is True
        assert df.loc["CDI", "tau_ci_method"] == tr.TAU_CI_METHOD

    def test_no_family_size_column_survives(self):
        """D-A (2026-08-20): there is no test family, so no family size.

        The columns are REMOVED rather than emitted as a constant, because a
        family_size column describes a correction the analysis no longer applies
        and a reader would take it as evidence one was made."""
        results = {o: _fake_result(o, tr.H3_VERDICT_SUPPORTED)
                   for o in ("CER", "CDI", "DII")}
        df = tr.build_h3_summary(list(results.values()), mode="final", n_boot=2000, seed=1)
        for dead in ("existence_family_size", "slope_family_size",
                     "level_jump_family_size", "existence_p_holm",
                     "slope_p_one_sided_holm"):
            assert dead not in df.columns, f"{dead} survived D-A"
        # and the artefact SAYS what it did instead
        assert (df["multiplicity_correction"].str.lower().str.startswith("none")).all()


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
# TestCollinearityDiagnostic was DELETED on 2026-08-10, with the by-regime
# collinearity diagnostic it tested. That diagnostic reported FIAR-vs-control
# correlation and control VIFs inside each regime; it existed to defend the
# with_controls / risk_controls_only variants, and those were removed by author
# decision (controls change the estimand rather than checking the bivariate
# result's robustness). The behaviour is intentionally gone, so its tests go
# with it rather than being kept green against dead code — the same treatment
# docs/10_test_coverage_migration.md § 1 records for earlier removals.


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


def _smoke_artefact_is_post_d4(df) -> bool:
    """Is this smoke summary from the CURRENT (equal-tract) estimator?

    `regression_weighting` is written by build_h3_summary only since D4, so its
    absence identifies a PRE-refactor artefact. The values frozen below describe
    the retired policy-weighted estimator -- tau_hat 0.0100366 is the WEIGHTED
    argmin -- so comparing them against a stale file would pass vacuously while
    asserting numbers the current code cannot produce. That is exactly how this
    guard rotted once before, against an abandoned path; it is not going to rot
    the same way twice, so the comparison now refuses rather than trusts.

    Cleared by the author's canonical run, which is also the only run that may
    supply the replacement values (docs/decisions_sq2.md D4).
    """
    return "regression_weighting" in df.columns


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
            os.path.join("smoke", "output", "tables", "sq2", "primary", "threshold_h3_summary.csv"))

    def test_frozen_smoke_estimates_unchanged(self):
        """RETIRED 2026-09-15 (author decision 5.1/a of 2026-09-14, executed in
        C4-R), and kept as a record rather than deleted.

        It pinned four smoke-tree estimates per outcome from _FROZEN_SMOKE. It was
        failing for a reason that is a test defect (T-005), and would still be
        unable to hold with that defect fixed:

          * THE LOOKUP (T-005). `df.set_index("outcome")` assumed one row per
            outcome. Since C2 (2026-08-20) the summary holds twelve cells — two
            threshold candidates x three outcomes x two specifications — so
            `df.loc[o, col]` returns four rows, not a scalar, and the approx
            comparison cannot evaluate. The guard was red on the index, never on
            a number.
          * THE SCHEMA. Two of the four pinned keys,
            slope_change_p_raw_one_sided and slope_decrease_p_raw_one_sided, no
            longer exist in the summary (the slope test is slope_p_one_sided).
          * THE ARTEFACT. The smoke summary is gitignored, unreproducible from a
            clean clone, and pre-re-pull: its values describe an extract the
            2026-08-25 OpenFEMA re-pull replaced.

        Re-freezing it would need a smoke re-run to pin numbers nothing cites.
        The canonical SQ2 estimates are frozen in tests/baseline/sq2_current and
        guarded by tests/test_sq2_regression.py.
        """
        pytest.skip("retired 2026-09-15 (decision 5.1/a): 12-cell summary broke the "
                    "per-outcome lookup (T-005), two pinned columns no longer exist, "
                    "and the smoke artefact is pre-re-pull; see the docstring")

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
        """RETIRED 2026-09-15 (author decision 5.1/a of 2026-09-14, executed in
        C4-R), and kept as a record rather than deleted.

        The D3 ledger's central claim, asserted rather than annotated: changing
        the SIDE of the slope hypothesis moves no estimate. The three tau_hat
        values in _TAU_HAT_UNCHANGED_BY_THE_ONE_SIDED_SWITCH were read off the
        committed PRE-change baseline, so this failed if a change that claimed to
        touch only the hypothesis touched the estimator. It replaced
        test_cer_unchanged_across_preregistration_entries_2_and_3, whose numbers
        described the pre-2026-08-02 panel.

        Why it is retired and not repaired:

          * THE LOOKUP (T-005), as in test_frozen_smoke_estimates_unchanged:
            `set_index("outcome")` on the twelve-cell summary makes
            `df.loc[o, "tau_hat"]` four rows, so the comparison never reached a
            number.
          * THE CLAIM IS SPENT, for the reason
            test_tau_hat_matches_the_committed_pre_change_baseline below gave on
            2026-08-10: D4 (equal-tract weighting), the Stage-07 repair, D-B's
            grid and the 2026-08-25 re-pull have all legitimately moved tau_hat
            (run B CER 0.0098055509390061) since D3 was verified. Re-pointing the
            pin at the current values would assert that the smoke tree equals
            itself.
        """
        pytest.skip("retired 2026-09-15 (decision 5.1/a): the D3 no-estimate-moved "
                    "claim is spent, and the per-outcome lookup broke on the "
                    "12-cell summary (T-005); see the docstring")

    def test_tau_hat_matches_the_committed_pre_change_baseline(self):
        """RETIRED 2026-08-10, and kept as a record rather than deleted.

        This asserted the SQ2 baseline's tau_hat still equalled the values frozen
        BEFORE the one-sided slope switch -- the evidence that D3 changed which
        tail is read and moved no estimate. It was true when written and it was
        the right check for D3.

        It cannot hold now, and not because anything went wrong: D4 replaced
        policy weighting with equal-tract weighting, so tau_hat is the argmin of
        a different objective, and the Stage-07 geography repair moved the sample
        underneath it. The baseline was re-frozen from the final run at commit
        f5c4161 and now carries the post-D4 values (CER 0.0100297, CDI 0.0100838,
        DII 0.0082659) against the pre-D4 ones this test pins.

        Re-pointing it at the new values would assert nothing: it would say the
        baseline equals the baseline. The D3-moved-no-estimate claim belongs to
        a transition that is over, so the test is retired with its evidence
        intact. tests/test_sq2_regression.py is what guards the frozen values now.
        """
        pytest.skip("retired: D4 and the Stage-07 repair legitimately moved "
                    "tau_hat after this D3-specific claim was verified")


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

    def test_the_confirmatory_set_is_exactly_three_outcomes(self) -> None:
        """H2_FAMILY survives D-A as a MEMBERSHIP list -- which outcomes get a
        verdict -- not as a correction family. Nothing is corrected across it."""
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
        """D-A: the confirmatory/descriptive split is now visible in the VERDICT,
        not in a p_holm that is finite for one group and NaN for the other. The
        raw two-sided p is present for every row, including CTU -- what CTU
        lacks is a verdict, which is about what that margin means rather than
        about multiplicity."""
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
# W6 — residual diagnostics for the fitted two-regime model
# =============================================================
# Deliberately NO RESET test here: the threshold IS the modelled nonlinearity, so
# a pooled-linear RESET would reject where the model is right. The class below
# asserts that the code says so, rather than leaving the absence to be read as an
# oversight.

class TestW6RegimeResidualDiagnostics:
    """Weighted influence, the regime split, and the per-regime VIF extension.

    The fixture is a genuine two-regime DGP fitted with the module's own
    fit_regime_ols, so the diagnostics are computed on the object they describe.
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
        fit = tr.fit_regime_ols(y, q, X, tau)
        return fit, q, X, w, (q <= tau), tau

    # ---- influence ----

    def test_leverages_sum_to_the_number_of_parameters(self) -> None:
        import numpy as _np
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
        # and the indicator IS the threshold rule, not a re-derivation
        assert _np.array_equal(ind == 1, q <= tau)

    def test_studentised_residuals_average_about_zero_in_each_regime(self) -> None:
        import numpy as _np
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
        """Names are PASSED IN since C2.3, not inferred from the column count.

        The table used to label the control block with CONTROL_COLS whatever its
        width, so this test built a four-column X to match. The censoring control
        sets have one and two columns, so that inference is gone; the caller
        supplies the names and the table must use exactly those.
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
        """It must not read as a replacement for the watched collinearity table."""
        _fit, q, X, w, below, tau = self._fit()
        X4 = np.column_stack([X, X[:, :1] * 0.5, X[:, :1] * -0.25])
        vf = tr.regime_vif_table(q, X4, below, "CER", tau)
        assert "sq2_collinearity_by_regime.csv" in vf["extends"].iloc[0]
        assert "FIAR" in vf["extends"].iloc[0]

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
