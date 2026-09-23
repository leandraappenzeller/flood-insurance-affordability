"""
TEST_SQ1_CORE.PY — regression tests for the SQ1 primary/robustness refactor
============================================================================
These tests guard the properties that the 2026-07-27 refactor was carried out
to establish. They deliberately import the SHIPPED code (sq1_core, 09, 09b)
rather than re-implementing any formula: the previous test file re-implemented
both the FIAR ratio and the weighted quantile locally, so it could pass while
the shipped code drifted.

Grouped by what they protect:
  1  FIAR formulas
  2  weighting estimands and weighted quantiles
  3  benchmark-to-definition mapping
  4  H1 direction and verdict logic
  5  bootstrap: county blocks, valid draws
  6  effect sizes
  7  RR 2.0 audit
  8  labelling guards (mean-vs-median, "building premium", "exact replication")
  9  multiplicity: no min-of-two-p-values
 10  module import purity and primary/robustness separation
 11  downstream schema stability
"""

import ast
import io
import json
import os
import re
import sys

import numpy as np
import pandas as pd
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
sys.path.insert(0, _ROOT)
sys.path.insert(0, _SRC)

# --- the shared SQ1 library is a NORMAL import now that it carries no pipeline
#     number. It is side-effect-free, so this runs nothing. ---
_SRC_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")

import core_io
import core_stats
import sq1_core as core

PRIMARY_DIR = os.path.join(_ROOT, "output", "tables", "sq1", "primary")
ROBUSTNESS_DIR = os.path.join(_ROOT, "output", "tables", "sq1", "robustness")
PROC_DIR = os.path.join(_ROOT, "data", "processed")


def _load(filename: str, alias: str):
    """Import a numbered sibling module by path (their names start with a digit)."""
    import importlib.util
    spec = importlib.util.spec_from_file_location(alias, os.path.join(_SRC, filename))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _source(filename: str) -> str:
    return io.open(os.path.join(_SRC, filename), encoding="utf-8").read()


def _has_primary_outputs() -> bool:
    return os.path.exists(os.path.join(PRIMARY_DIR, "04_h1_summary_2024.csv"))


needs_outputs = pytest.mark.skipif(
    not _has_primary_outputs(),
    reason="requires a completed `python src/09_SQ1_national.py` run")


# =============================================================
# 1 — FIAR FORMULAS
# =============================================================

class TestFiarFormulas:
    def test_fiar_median_is_median_premium_over_median_income(self):
        df = pd.DataFrame({"median_premium": [800.0, 1500.0],
                           "mean_premium": [1000.0, 1800.0],
                           "median_hh_income": [80_000.0, 50_000.0]})
        out = core.compute_fiar_ratios(df)
        assert out[core.FIAR_DEF_CBO].tolist() == pytest.approx([0.01, 0.03])

    def test_fiar_mean_is_mean_premium_over_median_income(self):
        df = pd.DataFrame({"median_premium": [800.0], "mean_premium": [1000.0],
                           "median_hh_income": [50_000.0]})
        out = core.compute_fiar_ratios(df)
        assert out[core.FIAR_DEF_CHOI].iloc[0] == pytest.approx(0.02)

    def test_the_two_definitions_differ_when_the_premium_is_skewed(self):
        """A right-skewed premium distribution makes mean > median, so the Choi
        analog must exceed the CBO analog. If the two ever coincide the two
        benchmarks would be being compared against the same number."""
        df = pd.DataFrame({"median_premium": [800.0], "mean_premium": [1200.0],
                           "median_hh_income": [60_000.0]})
        out = core.compute_fiar_ratios(df)
        assert out[core.FIAR_DEF_CHOI].iloc[0] > out[core.FIAR_DEF_CBO].iloc[0]

    def test_missing_column_fails_loudly(self):
        with pytest.raises(ValueError, match="missing required column"):
            core.compute_fiar_ratios(pd.DataFrame({"median_premium": [1.0]}))

    def test_bracket_ratios_use_the_mean_premium(self):
        df = pd.DataFrame({"median_premium": [800.0], "mean_premium": [1000.0],
                           "median_hh_income": [50_000.0]})
        out = core.compute_fiar_ratios(df, {"hh_lt10k": 5_000.0})
        assert out["FIAR_hh_lt10k"].iloc[0] == pytest.approx(0.2)


# =============================================================
# 2 — WEIGHTING ESTIMANDS AND WEIGHTED QUANTILES
# =============================================================

class TestWeightedQuantiles:
    def test_hand_calculated_synthetic_example(self):
        """Four observations, weights 1/1/1/97. The midpoint-CDF rule puts the
        cumulative midpoints at 0.005, 0.015, 0.025 and 0.515, so the median
        interpolates between the 3rd and 4th values:
            0.50 lies between 0.025 and 0.515
            fraction = (0.50 - 0.025) / (0.515 - 0.025) = 0.9693877551...
            value    = 3 + 0.9693877551 * (4 - 3) = 3.9693877551
        """
        v = np.array([1.0, 2.0, 3.0, 4.0])
        w = np.array([1.0, 1.0, 1.0, 97.0])
        got = core_stats.weighted_quantiles(v, w, [50])[0]
        assert got == pytest.approx(3.0 + (0.50 - 0.025) / (0.515 - 0.025), rel=1e-12)

    def test_equal_weighting_odd_n_returns_the_middle_order_statistic(self):
        v = np.array([5.0, 1.0, 3.0])
        assert core_stats.weighted_quantiles(v, core.equal_weights(3), [50])[0] == pytest.approx(3.0)

    def test_equal_and_policy_weighting_give_different_answers(self):
        """The whole point of reporting both: they are different estimands."""
        v = np.array([0.005, 0.010, 0.030])
        w = np.array([1.0, 1.0, 500.0])
        eq = core_stats.weighted_quantiles(v, core.equal_weights(3), [50])[0]
        pw = core_stats.weighted_quantiles(v, w, [50])[0]
        assert eq == pytest.approx(0.010)
        assert pw > eq

    def test_non_positive_and_non_finite_weights_are_dropped(self):
        v = np.array([1.0, 2.0, 3.0, np.nan])
        w = np.array([1.0, 0.0, 1.0, 5.0])
        assert core_stats.weighted_quantiles(v, w, [50])[0] == pytest.approx(2.0)

    def test_empty_input_returns_nan_not_an_index_error(self):
        out = core_stats.weighted_quantiles(np.array([]), np.array([]), [50, 90])
        assert len(out) == 2 and all(np.isnan(x) for x in out)

    def test_shape_mismatch_fails_loudly(self):
        with pytest.raises(ValueError, match="same shape"):
            core_stats.weighted_quantiles(np.array([1.0, 2.0]), np.array([1.0]), [50])

    def test_weighted_share_above_matches_the_plain_share_with_unit_weights(self):
        v = np.array([0.005, 0.009, 0.011, 0.020])
        assert core.weighted_share_above(v, core.equal_weights(4), 0.010) == pytest.approx(0.5)


class TestDistributionStats:
    def test_ratio_statistics_are_ratios_not_shares_of_income(self):
        v = np.array([0.004, 0.008, 0.010, 0.020, 0.040])
        s = core.distribution_stats(v, core.equal_weights(5))
        assert s["p90_p50"] == pytest.approx(s["P90"] / s["P50"])
        assert s["iqr"] == pytest.approx(s["P75"] - s["P25"])

    def test_counts_reconcile_with_the_weights(self):
        v = np.array([0.01, 0.02, 0.03])
        w = np.array([10.0, 20.0, 30.0])
        s = core.distribution_stats(v, w)
        assert s["n_obs"] == 3 and s["sum_weights"] == pytest.approx(60.0)

    def test_every_threshold_key_the_reporter_asks_for_is_produced(self):
        """A5. The console reporter used to index share_above_0.008 and
        share_above_0.01 as string literals, against keys the producer generated
        from BURDEN_THRESHOLDS. Adding, removing or renumbering a threshold
        raised a KeyError at print time — after the whole analysis had run.

        Producer and reporter now both build the key with share_above_key(), so
        this test only has to prove the two agree for EVERY declared threshold.
        """
        v = np.array([0.004, 0.008, 0.010, 0.020, 0.040])
        s = core.distribution_stats(v, core.equal_weights(len(v)))
        for t in core.BURDEN_THRESHOLDS:
            key = core.share_above_key(t)
            assert key in s, (
                f"distribution_stats produced no {key!r} for threshold {t}; the "
                "reporter would raise a KeyError on it")
            assert s[key] == pytest.approx(
                core.weighted_share_above(v, core.equal_weights(len(v)), t))
        assert core.share_above_keys() == [core.share_above_key(t)
                                           for t in core.BURDEN_THRESHOLDS]

    def test_threshold_keys_survive_a_changed_threshold_set(self):
        """The same agreement must hold for a threshold set that is NOT the
        declared one, or the test above would only prove today's two constants
        happen to line up."""
        v = np.array([0.001, 0.005, 0.009, 0.05])
        alt = (0.0025, 0.02, 0.1)
        s = core.distribution_stats(v, core.equal_weights(len(v)), thresholds=alt)
        for t in alt:
            assert core.share_above_key(t) in s


# =============================================================
# 3 — BENCHMARK-TO-DEFINITION MAPPING
# =============================================================

class TestBenchmarkDefinitionMapping:
    def test_cbo_maps_only_to_fiar_median(self):
        core.assert_benchmark_definition("CBO", core.FIAR_DEF_CBO)
        with pytest.raises(ValueError, match="Refusing to compare"):
            core.assert_benchmark_definition("CBO", core.FIAR_DEF_CHOI)

    def test_choi_maps_only_to_fiar_mean(self):
        core.assert_benchmark_definition("Choi", core.FIAR_DEF_CHOI)
        with pytest.raises(ValueError, match="Refusing to compare"):
            core.assert_benchmark_definition("Choi", core.FIAR_DEF_CBO)

    def test_fiar_def_choi_is_an_alias_for_the_neutral_mean_identifier(self):
        """The primary pipeline refers to the mean-premium column by construction
        (FIAR_DEF_MEAN); the appendix refers to the same column by its literature
        framing. They must name ONE column, or 09 and 09d would silently describe
        two different quantities."""
        assert core.FIAR_DEF_CHOI == core.FIAR_DEF_MEAN == "FIAR_mean"

    def test_unknown_benchmark_fails(self):
        with pytest.raises(ValueError, match="unknown benchmark"):
            core.assert_benchmark_definition("IMF", core.FIAR_DEF_CBO)


# =============================================================
# 4 — H1 DIRECTION AND VERDICT LOGIC
# =============================================================

class TestH1Direction:
    """H1 was rewritten on 2026-07-27 as DIRECTIONAL: 'a FIAR ABOVE the
    pre-reform benchmarks'. The verdict logic must agree with that wording and
    must still be able to report a below-benchmark result honestly."""

    def test_above_benchmark_outside_ci_is_supported(self):
        assert core.benchmark_verdict_directional(0.0095, 0.0093, 0.0098, 0.008) == "supported"

    def test_below_benchmark_outside_ci_is_contradicted_not_merely_unsupported(self):
        v = core.benchmark_verdict_directional(0.0060, 0.0055, 0.0065, 0.008)
        assert v == "contradicted"

    def test_benchmark_inside_ci_is_not_supported(self):
        assert core.benchmark_verdict_directional(0.0082, 0.0075, 0.0090, 0.008) == "not supported"

    def test_a_departure_in_either_direction_is_detected(self):
        """Direction-aware, not direction-blind: both an above- and a
        below-benchmark departure produce a distinct, non-'not supported'
        verdict, so a result opposite to H1 can never be silently absorbed."""
        above = core.benchmark_verdict_directional(0.02, 0.018, 0.022, 0.008)
        below = core.benchmark_verdict_directional(0.002, 0.0015, 0.0025, 0.008)
        assert above == "supported" and below == "contradicted"
        assert above != below

    def test_invalid_interval_is_inconclusive(self):
        assert "inconclusive" in core.benchmark_verdict_directional(
            0.0095, float("nan"), float("nan"), 0.008)


class TestOverallVerdict:
    """As of 2026-07-27 the verdict is a function of the CBO comparison ALONE.
    The mean-premium comparison moved to the appendix and, by construction,
    cannot reach this function — the signature no longer accepts it."""

    def test_cbo_drives_the_verdict(self):
        assert core.h1_overall_verdict(
            "supported", core.COMPARABILITY_CLOSE) == "H1 supported"

    def test_the_verdict_takes_only_the_cbo_comparison(self):
        import inspect
        params = list(inspect.signature(core.h1_overall_verdict).parameters)
        assert params == ["cbo_verdict", "cbo_comparability"]
        assert not any("choi" in p.lower() for p in params)

    def test_no_supplementary_result_can_produce_a_partial_verdict(self):
        """There is no longer any input that can downgrade a supported CBO
        verdict, so "partially supported" is unreachable."""
        for verdict in ("supported", "not supported", "contradicted"):
            out = core.h1_overall_verdict(verdict, core.COMPARABILITY_CLOSE)
            assert "partially supported" not in out

    def test_below_benchmark_primary_is_reported_as_such(self):
        v = core.h1_overall_verdict("contradicted", core.COMPARABILITY_CLOSE)
        assert "BELOW" in v

    def test_insufficient_primary_comparability_blocks_a_formal_conclusion(self):
        v = core.h1_overall_verdict("supported", core.COMPARABILITY_APPROX)
        assert "formal conclusion unavailable" in v


# =============================================================
# 5 — BOOTSTRAP
# =============================================================

class TestCountyBlockBootstrap:
    def test_resamples_complete_counties(self):
        """Every replicate must contain each drawn county's tracts in full: a
        replicate's county composition is a multiset of whole counties, so each
        county appears 0, n, 2n, ... times where n is its tract count."""
        counties = np.array(["01001"] * 3 + ["01003"] * 2 + ["02013"] * 5)
        seen: list[dict[str, int]] = []

        def stat(idx):
            vals, cnt = np.unique(counties[idx], return_counts=True)
            seen.append(dict(zip(vals.tolist(), cnt.tolist())))
            return float(len(idx))

        core.county_block_bootstrap(counties, stat, n_boot=40, seed=1)
        size = {"01001": 3, "01003": 2, "02013": 5}
        for rep in seen:
            for county, n in rep.items():
                assert n % size[county] == 0, f"{county} appeared {n} times, not a whole multiple"

    def test_replicate_size_is_not_necessarily_the_original_n(self):
        """Unequal county sizes mean a county-block replicate has a random total
        size. A test that demanded a fixed n would in fact be testing an i.i.d.
        tract bootstrap."""
        counties = np.array(["A"] * 1 + ["B"] * 9)
        sizes = core.county_block_bootstrap(counties, lambda idx: float(len(idx)), 200, 7)
        assert len(set(sizes.tolist())) > 1

    def test_county_blocks_give_a_wider_interval_than_iid_tracts(self):
        """The reason the bootstrap unit changed. Values are correlated within
        county, so ignoring the clustering understates the interval."""
        rng = np.random.default_rng(0)
        county_effect = rng.normal(0, 1.0, size=60)
        values = np.repeat(county_effect, 20) + rng.normal(0, 0.05, size=1200)
        counties = np.repeat([f"C{i:03d}" for i in range(60)], 20)

        clustered = core.county_block_bootstrap(
            counties, lambda idx: float(np.median(values[idx])), 400, 3)
        rng2 = np.random.default_rng(3)
        iid = np.array([float(np.median(values[rng2.integers(0, 1200, 1200)]))
                        for _ in range(400)])
        lo_c, hi_c = core.percentile_ci(clustered)
        lo_i, hi_i = core.percentile_ci(iid)
        assert (hi_c - lo_c) > (hi_i - lo_i)

    def test_too_few_clusters_fails_loudly(self):
        with pytest.raises(ValueError, match="need >= 2 counties"):
            core.county_block_bootstrap(np.array(["A", "A"]), lambda i: 1.0, 10, 0)

    def test_valid_draws_counts_finite_replicates(self):
        assert core.valid_draws(np.array([1.0, np.nan, 3.0])) == 2
        assert core.valid_draws(np.array([[1.0, 2.0], [np.nan, 2.0]])) == 1

    def test_percentile_ci_ignores_non_finite_draws(self):
        lo, hi = core.percentile_ci(np.array([1.0, 2.0, 3.0, np.nan]))
        assert np.isfinite(lo) and np.isfinite(hi) and lo < hi


# =============================================================
# 6 — EFFECT SIZES
# =============================================================

class TestEffectSizes:
    def test_the_three_differences_are_distinct_quantities(self):
        e = core.benchmark_effect_sizes(0.009544, 0.008)
        assert e["absolute_difference"] == pytest.approx(0.001544)
        assert e["difference_percentage_points"] == pytest.approx(0.1544)
        assert e["relative_difference_percent"] == pytest.approx(19.3, abs=0.05)

    def test_percentage_points_and_relative_percent_are_not_interchangeable(self):
        e = core.benchmark_effect_sizes(0.009544, 0.008)
        assert e["difference_percentage_points"] != pytest.approx(
            e["relative_difference_percent"], rel=0.01)

    def test_a_below_benchmark_estimate_gives_negative_differences(self):
        e = core.benchmark_effect_sizes(0.006, 0.008)
        assert e["absolute_difference"] < 0 and e["relative_difference_percent"] < 0

    def test_direction_and_membership(self):
        assert core.benchmark_direction(0.01, 0.008) == "above"
        assert core.benchmark_direction(0.006, 0.008) == "below"
        assert core.benchmark_inside_ci(0.007, 0.009, 0.008) is True
        assert core.benchmark_inside_ci(0.009, 0.011, 0.008) is False


# =============================================================
# 6b — CENTRAL MASS AND THE CBO BAND COMPARISON
# =============================================================

class TestCentralMassAndBand:
    """The distributional comparison added on 2026-07-27: where the bulk of the
    distribution sits, against CBO's 0.5%-1.5% range."""

    def test_the_central_two_thirds_leaves_equal_tails(self):
        lo_q, hi_q = core.central_mass_percentiles(2.0 / 3.0)
        assert lo_q == pytest.approx(100.0 / 6.0)
        assert hi_q == pytest.approx(500.0 / 6.0)
        assert (100.0 - hi_q) == pytest.approx(lo_q), "the two tails must be equal"

    @pytest.mark.parametrize("share", [0.0, 1.0, -0.5, 1.5])
    def test_an_impossible_share_fails_loudly(self, share):
        with pytest.raises(ValueError, match="share must be in"):
            core.central_mass_percentiles(share)

    def test_the_central_interval_is_the_weighted_quantile_pair(self):
        """central_interval must be the SAME algorithm as the rest of the file,
        not a second quantile rule: a band built by a different interpolation
        cannot be compared with the percentiles in table 02."""
        rng = np.random.default_rng(7)
        v = rng.lognormal(mean=-4.8, sigma=0.6, size=5_000)
        w = rng.integers(10, 400, size=5_000).astype(float)
        lo_q, hi_q = core.central_mass_percentiles()
        expected = core_stats.weighted_quantiles(v, w, [lo_q, hi_q])
        assert list(core.central_interval(v, w)) == pytest.approx(expected)

    def test_share_within_counts_both_endpoints(self):
        v = np.array([0.004, 0.005, 0.010, 0.015, 0.020])
        w = core.equal_weights(5)
        assert core.weighted_share_within(v, w, 0.005, 0.015) == pytest.approx(0.6)

    def test_share_within_honours_the_weights(self):
        v = np.array([0.004, 0.010])
        assert core.weighted_share_within(v, np.array([1.0, 9.0]), 0.005, 0.015) == \
            pytest.approx(0.9)

    def test_share_within_and_share_above_partition_the_distribution(self):
        """Below + inside + above must exhaust the distribution. On a continuous
        variable no observation sits exactly on an edge, so the closed/strict
        conventions of the two functions do not double-count."""
        rng = np.random.default_rng(11)
        v = rng.lognormal(mean=-4.8, sigma=0.6, size=2_000)
        w = core.equal_weights(len(v))
        below  = core.weighted_share_within(v, w, 0.0, 0.005)
        inside = core.weighted_share_within(v, w, 0.005, 0.015)
        above  = core.weighted_share_above(v, w, 0.015)
        assert below + inside + above == pytest.approx(1.0, abs=1e-9)

    def test_an_inverted_band_fails_loudly(self):
        with pytest.raises(ValueError, match="must be >="):
            core.weighted_share_within(np.array([0.01]), np.array([1.0]), 0.015, 0.005)

    def test_band_metrics_on_a_hand_calculated_example(self):
        """Project band 0.6%-1.8% against the CBO range 0.5%-1.5%:
             edges     +0.1 pp and +0.3 pp
             width     1.2% / 1.0% = 1.2x
             midpoint  1.2% vs 1.0% -> +0.2 pp
             overlap   (1.5 - 0.6) / (1.8 - 0.5) = 0.9 / 1.3 = 0.6923..."""
        m = core.band_comparison_metrics(0.006, 0.018, 0.005, 0.015)
        assert m["band_low_shift_pp"] == pytest.approx(0.1)
        assert m["band_high_shift_pp"] == pytest.approx(0.3)
        assert m["band_width_ratio"] == pytest.approx(1.2)
        assert m["band_midpoint_shift_pp"] == pytest.approx(0.2)
        assert m["band_overlap_coefficient"] == pytest.approx(0.9 / 1.3)

    def test_identical_bands_score_a_perfect_overlap(self):
        m = core.band_comparison_metrics(*core.CBO_BENCHMARK_BAND, *core.CBO_BENCHMARK_BAND)
        assert m["band_overlap_coefficient"] == pytest.approx(1.0)
        assert m["band_width_ratio"] == pytest.approx(1.0)
        assert m["band_low_shift_pp"] == pytest.approx(0.0)
        assert m["band_midpoint_shift_pp"] == pytest.approx(0.0)

    def test_disjoint_bands_score_zero_overlap(self):
        m = core.band_comparison_metrics(0.020, 0.030, 0.005, 0.015)
        assert m["band_overlap_coefficient"] == pytest.approx(0.0)

    def test_the_overlap_survives_a_shift_and_stretch_that_cancel(self):
        """A shifted, stretched band can keep the CBO midpoint; the overlap
        coefficient is the one metric that still records the difference."""
        m = core.band_comparison_metrics(0.000, 0.020, 0.005, 0.015)
        assert m["band_midpoint_shift_pp"] == pytest.approx(0.0)
        assert m["band_overlap_coefficient"] == pytest.approx(0.5)

    def test_an_empty_reference_band_fails_loudly(self):
        with pytest.raises(ValueError, match="is empty"):
            core.band_comparison_metrics(0.006, 0.018, 0.010, 0.010)

    def test_the_band_constants_are_the_published_range_not_the_median(self):
        assert core.CBO_BENCHMARK_BAND == (0.005, 0.015)
        assert core.CBO_BENCHMARK_BAND[0] < core.CBO_BENCHMARK < core.CBO_BENCHMARK_BAND[1]
        assert core.CENTRAL_MASS_SHARE == pytest.approx(core.CBO_BENCHMARK_BAND_SHARE)

    def test_the_band_cannot_reach_the_h1_verdict(self):
        """H1 is a hypothesis about a central tendency. The verdict function takes
        the CBO median comparison and nothing else; a spread comparison must not be
        able to enter it, structurally rather than by discipline."""
        import inspect
        sq1 = _load("09_SQ1_national.py", "_sq1_band")
        params = inspect.signature(sq1.build_h1_summary).parameters
        assert "df_band" not in params and len(params) == 2
        # ALL parts, not the entry point alone: build_h1_summary was
        # decomposed, and a lock that read only the sequencer would have stopped
        # seeing the text it guards the moment that text moved into a part.
        h1_source = "\n".join(inspect.getsource(f) for f in sq1._H1_SUMMARY_PARTS)
        assert "band" not in h1_source.lower()
        assert "band" not in inspect.getsource(core.h1_overall_verdict).lower()


class TestH1SummaryPartsAreComplete:
    """The lock above reads sq1._H1_SUMMARY_PARTS. It is only as strong as that
    list: a helper split out of the H1 summary and left off it would carry its
    text out of the lock's sight (same form as CL-1 B4's estimator parts)."""

    @staticmethod
    def _sq1():
        return _load("09_SQ1_national.py", "_sq1_h1_parts")

    def test_every_function_defined_in_the_h1_block_is_a_part(self):
        import inspect
        sq1 = self._sq1()
        parts = sq1._H1_SUMMARY_PARTS
        assert sq1.build_h1_summary in parts
        lines = [inspect.getsourcelines(p)[1] for p in parts]
        first, last = min(lines), max(lines)
        in_block = {f.__name__ for _, f in inspect.getmembers(sq1, inspect.isfunction)
                    if f.__module__ == sq1.__name__
                    and first <= inspect.getsourcelines(f)[1] <= last}
        assert in_block == {p.__name__ for p in parts}, (
            "functions defined among the H1 summary's parts but not listed in "
            f"_H1_SUMMARY_PARTS: {sorted(in_block - {p.__name__ for p in parts})}")

    def test_every_part_is_reached_from_the_entry_point(self):
        """No padding: each listed part is called, directly or through another
        part, from build_h1_summary."""
        import ast
        import inspect
        import textwrap
        sq1 = self._sq1()
        by_name = {p.__name__: p for p in sq1._H1_SUMMARY_PARTS}
        reached, todo = {"build_h1_summary"}, ["build_h1_summary"]
        while todo:
            tree = ast.parse(textwrap.dedent(inspect.getsource(by_name[todo.pop()])))
            for node in ast.walk(tree):
                if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                        and node.func.id in by_name and node.func.id not in reached):
                    reached.add(node.func.id)
                    todo.append(node.func.id)
        assert reached == set(by_name), sorted(set(by_name) - reached)


# =============================================================
# 7 — RR 2.0 AUDIT
# =============================================================

class TestRR2Audit:
    def _frame(self, shares, policies):
        return pd.DataFrame({"share_RR2": shares, "n_policies": policies})

    def test_policy_weighted_share_is_policy_weighted_not_tract_weighted(self):
        a = core.rr2_audit(self._frame([1.0, 0.0], [999.0, 1.0]), 2024, "t")
        assert a["share_policies_rr2"] == pytest.approx(0.999)

    def test_counts_non_rr2_policies_and_affected_tracts(self):
        a = core.rr2_audit(self._frame([1.0, 0.5, 1.0], [100.0, 100.0, 100.0]), 2024, "t")
        assert a["n_policies_not_rr2"] == 50
        assert a["n_tracts_with_any_non_rr2"] == 1

    def test_fully_implemented_label_requires_the_measured_share(self):
        full = core.rr2_audit(self._frame([1.0], [1000.0]), 2024, "t")
        part = core.rr2_audit(self._frame([0.90], [1000.0]), 2023, "t")
        assert "fully implemented" in core.rr2_year_description(full)
        assert "transition year" in core.rr2_year_description(part)
        assert "fully implemented" not in core.rr2_year_description(part)

    def test_the_description_embeds_the_actual_share(self):
        part = core.rr2_audit(self._frame([0.9163], [1000.0]), 2023, "t")
        assert "91.63" in core.rr2_year_description(part)

    def test_missing_share_column_fails_loudly(self):
        with pytest.raises(ValueError, match="no share_RR2"):
            core.rr2_audit(pd.DataFrame({"n_policies": [1.0]}), 2024, "t")

    @needs_outputs
    def test_the_2024_audit_table_supports_the_fully_implemented_label(self):
        a = pd.read_csv(os.path.join(PRIMARY_DIR, "01_sample_and_rr2_audit.csv"))
        row = a[a["year"] == 2024].iloc[0]
        assert row["share_policies_rr2"] > 0.999
        assert "fully implemented" in row["year_description"]

    @needs_outputs
    def test_every_year_description_follows_from_its_measured_share(self):
        """Each year's label must be a FUNCTION of that year's measured RR 2.0
        share, and must carry the share it was derived from.

        This used to assert that 2023 reads as a transition year. That was true
        only under the annual-window counting unit, which retained legacy-rated
        terms written January-March 2022 and expiring January-March 2023; a
        point-in-time snapshot does not hold them, so the same calendar year
        measures differently. Pinning the label to a calendar year would make the
        test a statement about the counting unit rather than about the code."""
        a = pd.read_csv(os.path.join(PRIMARY_DIR, "01_sample_and_rr2_audit.csv"))
        for _, row in a.iterrows():
            share = float(row["share_policies_rr2"])
            description = str(row["year_description"])
            assert description == core.rr2_year_description(
                {"share_policies_rr2": share}), (
                f"{int(row['year'])}: label {description!r} is not what "
                "rr2_year_description derives from the measured share")
            expected_label = "fully implemented" if share >= 0.999 else "transition year"
            assert expected_label in description


# =============================================================
# 8 — LABELLING GUARDS
# =============================================================

class TestValidation:
    def _good(self):
        return pd.DataFrame({
            "fips11": ["12086000101", "12086000102"],
            "n_policies": [10, 20],
            "median_hh_income": [50_000.0, 60_000.0],
            "median_premium": [500.0, 600.0],
            "mean_premium": [550.0, 650.0],
            core.FIAR_DEF_CBO: [0.01, 0.01],
            core.FIAR_DEF_CHOI: [0.011, 0.011],
            # Provenance of the denominator, part of the shared schema: which ACS
            # median it is, and whether it was imputed by the vintage rescue.
            "income_basis": ["B19013 (B19013_001E)"] * 2,
            "income_vintage_rescued": [False, False],
        })

    def test_a_clean_frame_passes(self):
        core.validate_fiar_frame(self._good(), "t")

    @pytest.mark.parametrize("mutate,pattern", [
        (lambda d: d.assign(fips11=["1208600010", "12086000102"]), "not 11 digits"),
        (lambda d: d.assign(fips11=["12086000101", "12086000101"]), "duplicated"),
        (lambda d: d.assign(median_hh_income=[0.0, 60_000.0]), "non-positive median household income"),
        (lambda d: d.assign(n_policies=[0, 20]), "non-positive policy weight"),
        (lambda d: d.assign(median_premium=[-1.0, 600.0]), "negative or non-finite"),
        (lambda d: d.drop(columns=[core.FIAR_DEF_CBO]), "missing required column"),
        # The two provenance columns are REQUIRED: a frame without them was
        # produced by a pre-refactor 07 and its denominator cannot be checked.
        (lambda d: d.drop(columns=["income_basis"]), "missing required column"),
        (lambda d: d.drop(columns=["income_vintage_rescued"]), "missing required column"),
    ])
    def test_each_invariant_fails_loudly(self, mutate, pattern):
        with pytest.raises(ValueError, match=pattern):
            core.validate_fiar_frame(mutate(self._good()), "t")

    def test_count_reconciliation_catches_a_mismatched_total(self):
        d = self._good()
        core.reconcile_counts(2, 30, d, "t")
        with pytest.raises(ValueError, match="sums to"):
            core.reconcile_counts(2, 31, d, "t")
        with pytest.raises(ValueError, match="frame has"):
            core.reconcile_counts(3, 30, d, "t")


class TestLabelling:
    """Guards against the three specific mislabellings this refactor removed."""

    def test_a_weighted_mean_of_tract_medians_is_never_called_a_median(self):
        """The pre-refactor code printed sum(tract median x policies)/sum(policies)
        as the 'policy-weighted median premium'. The quantity may stay, but only
        under a name containing 'mean' and never one containing 'median premium'."""
        src = _source("09_SQ1_national.py")
        assert "policy_weighted_mean_of_tract_median_premiums" in src
        tree = ast.parse(src)
        found = 0
        for node in ast.walk(tree):
            if not isinstance(node, ast.Assign):
                continue
            expr = ast.unparse(node.value)
            if "median_premium" in expr and "n_policies" in expr and "sum()" in expr:
                found += 1
                for target in node.targets:
                    name = ast.unparse(target)
                    assert "mean" in name.lower(), \
                        f"weighted mean of tract medians assigned to {name!r}"
        assert found >= 1, "the weighted-mean-of-tract-medians computation disappeared"
        assert "policy_weighted_median_premium" not in src

    @needs_outputs
    def test_the_context_table_separates_the_true_median_from_the_weighted_mean(self):
        ctx = pd.read_csv(os.path.join(PRIMARY_DIR, "05_context_change_2023_2024.csv"))
        assert "policy_level_median_premium_nominal" in ctx.columns
        assert "policy_weighted_mean_of_tract_median_premiums" in ctx.columns
        # They are genuinely different numbers, so one cannot stand in for the other.
        row = ctx[ctx["year"] == 2024].iloc[0]
        assert row["policy_level_median_premium_nominal"] != pytest.approx(
            row["policy_weighted_mean_of_tract_median_premiums"], rel=0.01)

    def test_the_no_contents_check_is_not_called_a_building_premium(self):
        src = _source("09b_SQ1_robustness.py")
        assert "no_contents_coverage_subsample" in src
        # "building premium" may only appear inside an explicit denial.
        for m in re.finditer(r"building[- ]only premium|building premium", src, re.I):
            window = src[max(0, m.start() - 400):m.end() + 200].lower()
            assert ("previously" in window or "wrongly" in window or "not" in window), \
                f"unqualified 'building premium' near offset {m.start()}"

    def test_choi_is_never_described_as_an_exact_replication(self):
        for filename in ("sq1_core.py", "09_SQ1_national.py", "09b_SQ1_robustness.py"):
            src = _source(filename).lower()
            for phrase in ("exact replication", "same aggregation as choi",
                           "replicates choi", "replication of choi"):
                for m in re.finditer(re.escape(phrase), src):
                    # The phrase may only appear inside an explicit prohibition,
                    # which may be worded before OR after it.
                    window = src[max(0, m.start() - 300):m.end() + 160]
                    assert any(neg in window for neg in
                               ("not", "never", "no ", "nothing", "cannot")), \
                        f"{filename}: unqualified '{phrase}'"

    @needs_outputs
    def test_no_stale_choi_row_survives_in_the_primary_benchmark_table(self):
        """The mean-premium comparison is appendix-only as of 2026-07-27. A Choi
        row in the PRIMARY table would present it as a co-equal test of H1."""
        b = pd.read_csv(os.path.join(PRIMARY_DIR, "03_benchmark_comparison_2024.csv"))
        assert set(b["benchmark_id"]) == {"CBO"}
        assert core.COMPARABILITY_EXACT not in set(b["comparability_status"])

    @needs_outputs
    def test_no_primary_output_carries_a_choi_column(self):
        for name in ("03_benchmark_comparison_2024.csv", "04_h1_summary_2024.csv",
                     "02_fiar_distribution_2024.csv", "05_context_change_2023_2024.csv",
                     "06_fiar_percentiles_by_year.csv", "01_sample_and_rr2_audit.csv"):
            d = pd.read_csv(os.path.join(PRIMARY_DIR, name))
            assert not [c for c in d.columns if "choi" in c.lower()], \
                f"{name} still carries a Choi column"

    @needs_outputs
    def test_the_primary_distribution_reports_one_fiar_definition_only(self):
        d = pd.read_csv(os.path.join(PRIMARY_DIR, "02_fiar_distribution_2024.csv"))
        assert set(d["fiar_definition"]) == {core.FIAR_DEF_CBO}

    def test_the_comparability_vocabulary_has_no_replication_value(self):
        allowed = {core.COMPARABILITY_EXACT, core.COMPARABILITY_CLOSE, core.COMPARABILITY_APPROX}
        assert not any("replicat" in v for v in allowed)


# =============================================================
# 9 — MULTIPLICITY
# =============================================================

class TestHolmAndMultiplicity:
    def test_holm_is_monotone_and_capped(self):
        rob = _load("09b_SQ1_robustness.py", "_rob_holm")
        out = rob.holm_adjust([0.01, 0.04])
        assert out[0] == pytest.approx(0.02) and out[1] == pytest.approx(0.04)
        assert all(0.0 <= p <= 1.0 for p in out)
        assert rob.holm_adjust([0.9, 0.95]) == pytest.approx([1.0, 1.0])

    def test_holm_preserves_the_input_order(self):
        rob = _load("09b_SQ1_robustness.py", "_rob_holm2")
        out = rob.holm_adjust([0.04, 0.01])
        assert out[1] == pytest.approx(0.02) and out[0] == pytest.approx(0.04)

    def test_no_minimum_of_two_p_values_is_stored_as_one_p_value(self):
        """The pre-refactor ROB5 wrote min(p_P90, p_P95) into a single
        p_value column. Guard against its return."""
        src = _source("09b_SQ1_robustness.py")
        assert not re.search(r"p_value[^\n]*min\(\s*p", src)
        assert not re.search(r"round\(min\(p1_d90,\s*p1_d95\)", src)

    @needs_outputs
    @pytest.mark.skipif(not os.path.exists(
        os.path.join(ROBUSTNESS_DIR, "r05_upper_tail_concentration.csv")),
        reason="requires a completed 09b run")
    def test_each_ratio_carries_its_own_interval(self):
        r5 = pd.read_csv(os.path.join(ROBUSTNESS_DIR, "r05_upper_tail_concentration.csv"))
        assert set(r5["ratio"]) == {"P90/P50", "P95/P50"}
        lvl = r5[r5["kind"] == "level"]
        assert lvl["ci_low"].notna().all() and lvl["ci_high"].notna().all()
        # One row per (kind, ratio, year) — never a combined row.
        assert not lvl.duplicated(subset=["ratio", "year"]).any()

    @pytest.mark.skipif(not os.path.exists(
        os.path.join(ROBUSTNESS_DIR, "r05_upper_tail_concentration.csv")),
        reason="requires a completed 09b run")
    def test_the_full_cross_section_change_is_descriptive_and_untested(self):
        r5 = pd.read_csv(os.path.join(ROBUSTNESS_DIR, "r05_upper_tail_concentration.csv"))
        unpaired = r5[r5["kind"] == "unpaired_change"]
        assert len(unpaired) > 0
        assert unpaired["p_value_raw"].isna().all()
        assert unpaired["p_value_holm"].isna().all()
        assert unpaired["inference_note"].str.contains("DESCRIPTIVE ONLY").all()

    @pytest.mark.skipif(not os.path.exists(
        os.path.join(ROBUSTNESS_DIR, "r05_upper_tail_concentration.csv")),
        reason="requires a completed 09b run")
    def test_reported_p_values_are_never_zero(self):
        r5 = pd.read_csv(os.path.join(ROBUSTNESS_DIR, "r05_upper_tail_concentration.csv"))
        for col in ("p_value_raw", "p_value_holm"):
            finite = r5[col].dropna()
            assert (finite > 0).all(), f"{col} contains an exactly-zero p-value"


# =============================================================
# 10 — IMPORT PURITY AND PRIMARY/ROBUSTNESS SEPARATION
# =============================================================

class TestModuleHygiene:
    @pytest.mark.parametrize("filename", ["sq1_core.py", "09_SQ1_national.py",
                                          "09b_SQ1_robustness.py", "09c_FIAR_response_link.py"])
    def test_importing_prints_nothing_and_writes_nothing(self, filename, tmp_path, capsys):
        before = set(os.listdir(os.path.join(_ROOT, "data", "processed")))
        _load(filename, f"_purity_{filename.replace('.', '_')}")
        captured = capsys.readouterr()
        assert captured.out == "" and captured.err == ""
        after = set(os.listdir(os.path.join(_ROOT, "data", "processed")))
        assert before == after

    @pytest.mark.parametrize("filename", ["sq1_core.py", "09_SQ1_national.py",
                                          "09b_SQ1_robustness.py", "09c_FIAR_response_link.py"])
    def test_main_is_guarded(self, filename):
        tree = ast.parse(_source(filename))
        calls = [n for n in tree.body
                 if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call)]
        assert not any(getattr(c.value.func, "id", "") == "main" for c in calls)

    @pytest.mark.parametrize("filename", ["09_SQ1_national.py", "09b_SQ1_robustness.py",
                                          "09c_FIAR_response_link.py",
                                          "09d_benchmark_appendix.py",
                                          "09e_income_basis_comparison.py"])
    def test_the_manifest_names_its_script_by_bare_file_name(self, filename):
        """Every SQ1 manifest's /script is the bare file name, never a path."""
        names = re.findall(r'script="([^"]+)"', _source(filename))
        assert names, f"{filename}: no script= literal found"
        for name in names:
            assert "/" not in name and "\\" not in name and name.endswith(".py"), name

    def test_sq1_core_has_no_top_level_io(self):
        """sq1_core's import contract: no read, no write, no print at import."""
        tree = ast.parse(_source("sq1_core.py"))
        for node in tree.body:
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
                assert getattr(node.value.func, "id", "") != "print"
            assert not isinstance(node, (ast.For, ast.While, ast.With, ast.Try))

    def test_the_primary_file_does_not_import_or_run_the_robustness_file(self):
        """09 may POINT AT 09b in prose, but must not import or execute it: the
        H1 conclusion must not depend on the robustness file having been run.

        This used to be enforced by banning the file-path import MECHANISM from
        09 outright ("_load_sibling", "exec_module", "importlib"). The
        counting-unit correction of 2026-07-27 made that proxy wrong rather than
        strict: 09 now loads 07_acs_nfip_match by file path to reach the single
        in_force_predicate(), instead of spelling the in-force condition out a
        second and third time. The property the test protects is unchanged and is
        now checked directly — no robustness import, and the set of siblings
        loaded by path is PINNED, so 09b reaching 09 through that door still
        fails. The shared helper module briefly joined that set while it was
        called 09_SQ1_core.py; renaming it to sq1_core.py made it a normal
        import again, so 07_acs_nfip_match is once more the only file-path entry.
        It is upstream, and runs no robustness analysis.

        On 2026-08-06 the MECHANISM moved again: 09's private _load_sibling shim
        was deleted and the call now reads core_io.load_sibling(...). The pin is
        unchanged in substance and is matched on the AST rather than by a regex
        over the old private name, which would have found nothing and quietly
        pinned the empty set."""
        src = _source("09_SQ1_national.py")
        tree = ast.parse(src)
        # AST, not a regex, and BOTH spellings: 09's private _load_sibling shim
        # was removed on 2026-08-06 in favour of core_io.load_sibling, which is
        # an ast.Attribute call. A name-only regex would have matched nothing
        # here and pinned the empty set — which is not the property.
        loaded = sorted(
            node.args[0].value
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and (getattr(node.func, "id", None) in ("_load_sibling", "load_sibling")
                 or getattr(node.func, "attr", None) in ("_load_sibling", "load_sibling"))
            and node.args and isinstance(node.args[0], ast.Constant)
            and isinstance(node.args[0].value, str))
        assert loaded == ["07_acs_nfip_match.py"], (
            f"09 loads unexpected sibling module(s) by file path: {loaded}")
        names = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        names |= {n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
        assert not any("09b" in n or "robust" in n.lower() for n in names)

    def test_the_primary_file_does_not_run_the_dose_response_analysis(self):
        src = _source("09_SQ1_national.py")
        for symbol in ("run_dose_response", "compute_gradient", "compute_association",
                       "build_link_panel", "CER", "CDI", "DII"):
            assert symbol not in src, f"{symbol} still present in the primary file"

    def test_the_robustness_file_states_no_h1_verdict_of_its_own(self):
        """09b may not produce an H1 verdict. It MAY read the benchmark.

        h1_overall_verdict is the function that produces the overall verdict, and
        09b must never call it: the verdict belongs to 09's 04_h1_summary and a
        second one would be a competing answer to the same question.

        benchmark_verdict_directional is a different thing — a per-benchmark
        READING of one estimate against one interval. 09b's stability rule is
        defined in terms of it ("within tolerance AND the benchmark reading
        unchanged"), and for years only the first half was implemented, so a
        check could move the estimate across the benchmark and still be called
        stable. Banning the function outright is what made that half-rule
        expedient. It is therefore permitted, and the two guards below pin what
        actually matters: no overall verdict function, and no verdict COLUMN in
        the summary this file writes.
        """
        src = _source("09b_SQ1_robustness.py")
        assert "h1_overall_verdict" not in src, (
            "09b must not compute an overall H1 verdict; that is 09's, in "
            "04_h1_summary")
        for forbidden in ("overall_h1_verdict\":", "'overall_h1_verdict':",
                          "h1_verdict_this_benchmark\":"):
            assert forbidden not in src, (
                f"09b must not WRITE a verdict column ({forbidden})")

    @pytest.mark.skipif(not os.path.exists(os.path.join(ROBUSTNESS_DIR,
                                                        "r06_robustness_summary.csv")),
                        reason="requires a completed 09b run")
    def test_the_robustness_summary_carries_no_h1_verdict_column(self):
        """The structural half of the rule above, checked on the artefact."""
        r6 = pd.read_csv(os.path.join(ROBUSTNESS_DIR, "r06_robustness_summary.csv"))
        assert "overall_h1_verdict" not in r6.columns
        assert "h1_verdict_this_benchmark" not in r6.columns
        # A benchmark READING per row is required and must be present.
        assert {"benchmark_reading_primary", "benchmark_reading_robust",
                "reading_unchanged"} <= set(r6.columns)

    def test_the_robustness_file_writes_only_to_the_robustness_directory(self):
        rob = _load("09b_SQ1_robustness.py", "_rob_paths")
        rob.assert_robustness_only([
            "output/tables/sq1/robustness/r01_income_vintage.csv",
            "output/tables/sq1/sq1_robustness_manifest.json",
        ])
        with pytest.raises(RuntimeError, match="outside the robustness directory"):
            rob.assert_robustness_only(["output/tables/sq1/primary/02_fiar_distribution_2024.csv"])
        with pytest.raises(RuntimeError, match="outside the robustness directory"):
            rob.assert_robustness_only(["data/processed/fiar_tract_B19013_2024.parquet"])

    def test_the_robustness_file_never_writes_the_shared_tract_file(self):
        src = _source("09b_SQ1_robustness.py")
        assert "to_parquet" not in src

    def test_min25_changes_only_the_policy_floor(self):
        """ROB3 must rebuild the sample through 07's own Step C/D with the
        rescue flags ON; the no-rescue variant must be a separate id."""
        rob = _load("09b_SQ1_robustness.py", "_rob_min25")
        src = _source("09b_SQ1_robustness.py")
        assert rob.ROB3_MIN_POLICIES == 25
        m = re.search(r'\("ROB3",.*?\n.*?dict\((.*?)\)', src, re.S)
        assert m, "ROB3 variant spec not found"
        spec = m.group(1)
        assert "cross_year_rescue=True" in spec and "vintage_rescue=True" in spec
        m3b = re.search(r'\("ROB3b",.*?\n.*?dict\((.*?)\)', src, re.S)
        assert m3b and "min_policies=MIN_POLICIES_PER_TRACT" in m3b.group(1)

    @pytest.mark.skipif(not os.path.exists(os.path.join(ROBUSTNESS_DIR, "r03_minimum_policy_floor.csv")),
                        reason="requires a completed 09b run")
    def test_min25_output_records_the_rescues_as_held_constant(self):
        r3 = pd.read_csv(os.path.join(ROBUSTNESS_DIR, "r03_minimum_policy_floor.csv"))
        rob3 = r3[r3["robustness_id"] == "ROB3"]
        assert rob3["cross_year_rescue"].all() and rob3["vintage_rescue"].all()
        assert (rob3["min_policies_robust"] == 25).all()
        rob3b = r3[r3["robustness_id"] == "ROB3b"]
        assert (rob3b["min_policies_robust"] == rob3b["min_policies_primary"]).all()


class TestSummaryModeOutput:
    """Summary mode must print the SQ1/H1 answer and nothing else."""

    def test_summary_mode_prints_no_robustness_calculation(self):
        sq1 = _load("09_SQ1_national.py", "_sq1_summary")
        import inspect
        src = inspect.getsource(sq1.report_robustness_pointer)
        assert "09b_SQ1_robustness.py" in src
        # It is a pointer, not a result: no number is printed.
        assert not re.search(r"\{[^}]*(estimate|ci_|p_value)[^}]*\}", src)

    def test_summary_mode_prints_no_dose_response(self):
        sq1 = _load("09_SQ1_national.py", "_sq1_summary2")
        report_fns = [v for k, v in vars(sq1).items() if k.startswith("report_")]
        import inspect
        joined = "\n".join(inspect.getsource(f) for f in report_fns)
        for symbol in ("CER", "CDI", "DII", "dose-response", "gradient", "semi-elasticity"):
            assert symbol not in joined

    def test_context_and_illustrations_are_gated_behind_full_mode(self):
        sq1 = _load("09_SQ1_national.py", "_sq1_summary3")
        import inspect
        for fn in (sq1.report_context, sq1.report_illustrations, sq1.report_debug):
            src = inspect.getsource(fn)
            assert re.search(r'mode\s*(==|!=|not in| in )', src), \
                f"{fn.__name__} is not gated on report_mode"


# =============================================================
# 11 — DOWNSTREAM SCHEMA STABILITY
# =============================================================

class TestTractFilenameTemplate:
    """09c and 09d read ONE fixed basis and format the tract filename with the
    year alone. The template they use comes from one sq1_core function, and it
    must name exactly the file 09 writes for that basis."""

    @pytest.mark.parametrize("basis", list(core.INCOME_BASIS_CHOICES))
    def test_the_fixed_basis_template_names_the_file_09_writes(self, basis):
        tmpl = core.fiar_tract_filename_tmpl(basis)
        assert tmpl == f"fiar_tract_{basis}_{{year}}.parquet"
        assert "{basis}" not in tmpl and "{year}" in tmpl
        assert tmpl.format(year=2024) == core.FIAR_TRACT_FILENAME_TMPL.format(
            basis=basis, year=2024)


@needs_outputs
class TestDownstreamCompatibility:
    """The shared fiar_tract files are the contract with 10/11/13/14. Their
    schema must survive the refactor untouched."""

    REQUIRED = [
        "fips11", "state_fips", "propertyState", "analysis_year", "n_policies",
        "mean_premium", "median_premium", "share_with_contents", "share_RR2",
        "median_hh_income", "FIAR_median", "FIAR_mean",
    ]

    @pytest.mark.parametrize("year", [2023, 2024])
    def test_fiar_tract_keeps_every_downstream_column(self, year):
        path = os.path.join(PROC_DIR, f"fiar_tract_B19013_{year}.parquet")
        if not os.path.exists(path):
            pytest.skip("fiar_tract not built")
        df = pd.read_parquet(path)
        missing = [c for c in self.REQUIRED if c not in df.columns]
        assert not missing, f"fiar_tract_{year} lost column(s) {missing}"
        assert sum(c.startswith("FIAR_hh_") for c in df.columns) == 16
        assert "hh_total" in df.columns

    @pytest.mark.parametrize("year", [2023, 2024])
    def test_fiar_tract_passes_the_shared_validation(self, year):
        path = os.path.join(PROC_DIR, f"fiar_tract_B19013_{year}.parquet")
        if not os.path.exists(path):
            pytest.skip("fiar_tract not built")
        core.validate_fiar_frame(pd.read_parquet(path), f"fiar_tract_{year}")

    def test_the_percentile_interface_keeps_the_columns_10_and_13_read(self):
        pct = pd.read_csv(os.path.join(PRIMARY_DIR, "06_fiar_percentiles_by_year.csv"))
        for col in ("year", "P50", "P75", "P90", "P95", "n_tracts", "n_policies_total"):
            assert col in pct.columns, f"downstream consumers need {col}"
        assert set(pct["year"]) >= {2023, 2024}

    def test_no_retired_output_survives_beside_its_replacement(self):
        for name in ("fiar_national_percentiles.csv", "fiar_h1_benchmark_test.csv",
                     "fiar_cer_gradient.csv", "fiar_cer_association.csv"):
            assert not os.path.exists(os.path.join(PROC_DIR, name)), \
                f"stale {name} still present in data/processed/"

    def test_no_source_file_still_reads_a_retired_path(self):
        for filename in os.listdir(_SRC):
            if not filename.endswith(".py"):
                continue
            src = io.open(os.path.join(_SRC, filename), encoding="utf-8").read()
            for retired in ("fiar_national_percentiles.csv", "fiar_h1_benchmark_test.csv"):
                for m in re.finditer(re.escape(retired), src):
                    line = src[:m.start()].count("\n") + 1
                    context = src.split("\n")[line - 1]
                    # A mention is allowed only where the surrounding prose marks
                    # the file as retired; an actual read is not.
                    block = "\n".join(src.split("\n")[max(0, line - 4):line + 1]).lower()
                    assert (context.lstrip().startswith("#")
                            or any(w in block for w in
                                   ("superseded", "retired", "former", "deletes"))), \
                        f"{filename}:{line} still references retired {retired}"


@needs_outputs
class TestPrimaryOutputContract:
    def test_every_required_primary_table_exists(self):
        for name in ("01_sample_and_rr2_audit.csv", "02_fiar_distribution_2024.csv",
                     "03_benchmark_comparison_2024.csv", "04_h1_summary_2024.csv",
                     "05_context_change_2023_2024.csv", "06_fiar_percentiles_by_year.csv",
                     "07_burden_band_comparison_2024.csv"):
            assert os.path.exists(os.path.join(PRIMARY_DIR, name)), f"missing {name}"

    def test_the_distribution_table_reports_both_weightings_separately(self):
        d = pd.read_csv(os.path.join(PRIMARY_DIR, "02_fiar_distribution_2024.csv"))
        assert set(d["weighting"]) == {core.WEIGHT_EQUAL, core.WEIGHT_POLICY}
        p50 = d[(d["fiar_definition"] == core.FIAR_DEF_CBO) & (d["statistic"] == "P50")]
        assert len(p50) == 2
        eq = float(p50[p50["weighting"] == core.WEIGHT_EQUAL]["estimate"].iloc[0])
        pw = float(p50[p50["weighting"] == core.WEIGHT_POLICY]["estimate"].iloc[0])
        assert eq != pytest.approx(pw), "the two estimands collapsed into one number"

    def test_an_equally_weighted_row_is_not_accidentally_policy_weighted(self):
        """Recompute the equal-weighted P50 straight from the tract file and
        check the table's equal-weighted row matches it, not the policy one."""
        path = os.path.join(PROC_DIR, "fiar_tract_B19013_2024.parquet")
        if not os.path.exists(path):
            pytest.skip("fiar_tract not built")
        tr = pd.read_parquet(path, columns=[core.FIAR_DEF_CBO, "n_policies"])
        v = tr[core.FIAR_DEF_CBO].to_numpy(dtype=float)
        expected = core_stats.weighted_quantiles(v, core.equal_weights(len(v)), [50])[0]
        d = pd.read_csv(os.path.join(PRIMARY_DIR, "02_fiar_distribution_2024.csv"))
        got = float(d[(d["fiar_definition"] == core.FIAR_DEF_CBO)
                      & (d["weighting"] == core.WEIGHT_EQUAL)
                      & (d["statistic"] == "P50")]["estimate"].iloc[0])
        assert got == pytest.approx(expected, rel=1e-9)

    def test_percent_columns_are_exactly_one_hundred_times_the_ratio(self):
        d = pd.read_csv(os.path.join(PRIMARY_DIR, "02_fiar_distribution_2024.csv"))
        income = d[d["unit"] == "share of household income"]
        assert np.allclose(income["estimate_percent"], 100 * income["estimate"])
        ratios = d[d["unit"] == "ratio of percentiles"]
        assert ratios["estimate_percent"].isna().all(), \
            "a ratio of percentiles has no percent-of-income form"

    def test_the_benchmark_table_carries_every_required_field(self):
        b = pd.read_csv(os.path.join(PRIMARY_DIR, "03_benchmark_comparison_2024.csv"))
        for col in ("benchmark_id", "benchmark_label", "benchmark_year", "benchmark_value",
                    "project_fiar_definition", "project_aggregation", "project_sample",
                    "comparability_status", "estimate", "ci_low", "ci_high",
                    "absolute_difference", "difference_percentage_points",
                    "relative_difference_percent", "benchmark_inside_ci", "direction",
                    "inferential_status", "conclusion", "n_tracts", "n_policies",
                    "bootstrap_unit", "bootstrap_draws", "valid_draws", "seed"):
            assert col in b.columns, f"03_benchmark_comparison is missing {col}"

    def test_the_benchmark_table_states_what_the_compared_sample_buys(self):
        """A premium-to-income ratio is unreadable without the amount of cover
        behind it, so table 03 carries the sample's median coverage."""
        b = pd.read_csv(os.path.join(PRIMARY_DIR, "03_benchmark_comparison_2024.csv")).iloc[0]
        for col in ("sample_median_building_coverage", "sample_mean_building_coverage",
                    "sample_median_total_coverage", "statutory_building_coverage_limit",
                    "share_policies_at_building_limit", "share_policies_with_contents",
                    "coverage_context"):
            assert col in b.index, f"03_benchmark_comparison is missing {col}"
        limit = float(b["statutory_building_coverage_limit"])
        assert limit == 250_000.0
        assert 0 < float(b["sample_median_building_coverage"]) <= limit
        assert float(b["sample_median_total_coverage"]) >= \
            float(b["sample_median_building_coverage"])
        for col in ("share_policies_at_building_limit", "share_policies_with_contents"):
            assert 0.0 <= float(b[col]) <= 1.0
        # The text used to have to say CBO's coverage profile "could not be
        # compared", because the source was not held in this repository. It is
        # held and has been read, so the comparison IS reported and the check
        # becomes the opposite one: the context must name CBO's figure and point
        # at the columns that carry the comparison, rather than deny it.
        context = str(b["coverage_context"]).lower()
        assert "could not be compared" not in context, (
            "coverage_context still says CBO's coverage distribution could not be "
            "compared. The source has been read and the comparison is reported in "
            "this table's coverage columns.")
        assert "coverage columns of this table" in context
        for col in ("cbo_coverage_benchmark_usd", "project_median_total_coverage_usd",
                    "coverage_difference_nominal_percent",
                    "coverage_comparison_limitations"):
            assert col in b.index, f"03_benchmark_comparison is missing {col}"
        # NOMINAL ONLY, and the table must say so: the statutory building limit is
        # a nominal cap that has never been indexed.
        assert bool(b["coverage_comparison_deflated"]) is False

    def test_the_coverage_figures_match_the_context_table_for_the_same_year(self):
        """Tables 03 and 05 read the same policy-level query; if they disagree,
        one of them is describing a different sample."""
        b = pd.read_csv(os.path.join(PRIMARY_DIR, "03_benchmark_comparison_2024.csv")).iloc[0]
        ctx = pd.read_csv(os.path.join(PRIMARY_DIR, "05_context_change_2023_2024.csv"))
        row = ctx[ctx["year"] == 2024].iloc[0]
        assert float(b["sample_median_building_coverage"]) == pytest.approx(
            float(row["policy_level_median_building_coverage"]))
        assert float(b["share_policies_at_building_limit"]) == pytest.approx(
            float(row["share_policies_at_building_limit"]))

    def test_the_band_table_reports_both_readings_under_both_weightings(self):
        d = pd.read_csv(os.path.join(PRIMARY_DIR, "07_burden_band_comparison_2024.csv"))
        assert set(d["weighting"]) == {core.WEIGHT_EQUAL, core.WEIGHT_POLICY}
        for col in ("reference_band_low", "reference_band_high", "reference_band_share",
                    "reference_band_source", "share_inside_reference_band",
                    "share_inside_reference_band_ci_low", "share_inside_reference_band_ci_high",
                    "share_difference_percentage_points", "central_mass_share",
                    "central_band_low", "central_band_high", "band_width_ratio",
                    "band_midpoint_shift_pp", "band_overlap_coefficient", "role",
                    "bootstrap_unit", "valid_draws", "seed"):
            assert col in d.columns, f"07_burden_band_comparison is missing {col}"
        assert (d["reference_band_low"] == core.CBO_BENCHMARK_BAND[0]).all()
        assert (d["reference_band_high"] == core.CBO_BENCHMARK_BAND[1]).all()

    def test_the_band_table_states_that_it_does_not_decide_h1(self):
        d = pd.read_csv(os.path.join(PRIMARY_DIR, "07_burden_band_comparison_2024.csv"))
        assert d["role"].str.contains("does not enter the H1 verdict").all()
        assert not [c for c in d.columns if "verdict" in c.lower()]
        assert not [c for c in d.columns if "p_value" in c.lower()]

    def test_the_band_share_is_recomputable_from_the_tract_file(self):
        path = os.path.join(PROC_DIR, "fiar_tract_B19013_2024.parquet")
        if not os.path.exists(path):
            pytest.skip("fiar_tract not built")
        tr = pd.read_parquet(path, columns=[core.FIAR_DEF_CBO, "n_policies"])
        v = tr[core.FIAR_DEF_CBO].to_numpy(dtype=float)
        d = pd.read_csv(os.path.join(PRIMARY_DIR, "07_burden_band_comparison_2024.csv"))
        for weighting, w in ((core.WEIGHT_EQUAL, core.equal_weights(len(v))),
                             (core.WEIGHT_POLICY, tr["n_policies"].to_numpy(dtype=float))):
            r = d[d["weighting"] == weighting].iloc[0]
            assert float(r["share_inside_reference_band"]) == pytest.approx(
                core.weighted_share_within(v, w, *core.CBO_BENCHMARK_BAND), rel=1e-9)
            lo, hi = core.central_interval(v, w)
            assert float(r["central_band_low"]) == pytest.approx(lo, rel=1e-9)
            assert float(r["central_band_high"]) == pytest.approx(hi, rel=1e-9)

    def test_only_the_equal_weighted_row_is_compared_to_the_reference_share(self):
        """CBO's reference share counts TRACTS, so only the equal-weighted row is
        the same estimand. This guards the correction of 2026-07-28, when the
        project described that share as a share of households."""
        d = pd.read_csv(os.path.join(PRIMARY_DIR, "07_burden_band_comparison_2024.csv"))
        assert (d["reference_band_share_unit"] == "tracts").all(), (
            "the reference share's unit must be recorded in the table as tracts")
        comparable = d[d["comparable_to_reference"].astype(bool)]
        assert set(comparable["weighting"]) == {core.WEIGHT_EQUAL}, (
            "exactly the equal-weighted row may be compared to CBO's share of tracts")
        # The central interval is a property of THIS project's distribution and
        # stays meaningful under both weightings; the restriction is on the share
        # comparison alone.
        for col in ("central_band_low", "central_band_high"):
            assert d[col].notna().all(), (
                f"{col} must be reported under both weightings")

    def test_no_output_calls_the_reference_share_a_share_of_households(self):
        """The factual error this correction fixed, asserted against every text
        column of the table rather than against the one string that carried it."""
        d = pd.read_csv(os.path.join(PRIMARY_DIR, "07_burden_band_comparison_2024.csv"))
        for col in d.columns:
            if not core_io.is_text_column(d[col]):
                continue
            for value in d[col].dropna().astype(str):
                low = value.lower()
                if "household" not in low:
                    continue
                # "of household income" is the DENOMINATOR and is correct; what
                # may never appear is a share OF households.
                for phrase in ("of households", "% of households",
                               "share of households", "two thirds of households"):
                    assert phrase not in low, (
                        f"07_burden_band_comparison.{col} describes the reference "
                        f"share as a share of households: {value!r}")

    def test_the_band_metrics_match_the_core_computation(self):
        d = pd.read_csv(os.path.join(PRIMARY_DIR, "07_burden_band_comparison_2024.csv"))
        for _, r in d.iterrows():
            m = core.band_comparison_metrics(
                float(r["central_band_low"]), float(r["central_band_high"]),
                float(r["reference_band_low"]), float(r["reference_band_high"]))
            for key, value in m.items():
                assert float(r[key]) == pytest.approx(value), f"{key} disagrees with core"
            # THE ESTIMAND RESTRICTION. CBO's reference share counts TRACTS
            # (p. 18: the central two thirds of the RATIOS, one ratio per tract),
            # so only the equal-weighted row may be differenced against it. The
            # policy-weighted row measures a share of policies; its difference is
            # withheld as NA rather than computed, and a number reappearing there
            # is the regression this asserts against.
            if bool(r["comparable_to_reference"]):
                assert float(r["share_difference_percentage_points"]) == pytest.approx(
                    100.0 * (float(r["share_inside_reference_band"])
                             - float(r["reference_band_share"])))
                # Empty on a comparable row. An empty CSV cell round-trips as
                # NaN, so both spellings of "nothing to say" are accepted.
                assert pd.isna(r["non_comparability_reason"]) or                     not str(r["non_comparability_reason"]).strip()
            else:
                assert pd.isna(r["share_difference_percentage_points"]), (
                    "a share of policies was differenced against CBO's share of "
                    "tracts; the two are different estimands")
                assert "not comparable" in str(r["non_comparability_reason"]).lower()

    def test_the_band_intervals_bracket_their_point_estimates(self):
        d = pd.read_csv(os.path.join(PRIMARY_DIR, "07_burden_band_comparison_2024.csv"))
        for _, r in d.iterrows():
            for stat in ("share_inside_reference_band", "central_band_low",
                         "central_band_high"):
                lo, hi = float(r[f"{stat}_ci_low"]), float(r[f"{stat}_ci_high"])
                assert lo <= float(r[stat]) <= hi, f"{stat} lies outside its own CI"
            assert float(r["valid_draws"]) >= 0.99 * float(r["bootstrap_draws"])
            assert "county" in str(r["bootstrap_unit"])

    def test_the_benchmark_table_reports_no_p_value(self):
        b = pd.read_csv(os.path.join(PRIMARY_DIR, "03_benchmark_comparison_2024.csv"))
        assert not [c for c in b.columns if "p_value" in c.lower()]

    def test_effect_sizes_in_the_table_match_the_core_computation(self):
        b = pd.read_csv(os.path.join(PRIMARY_DIR, "03_benchmark_comparison_2024.csv"))
        for _, r in b.iterrows():
            e = core.benchmark_effect_sizes(float(r["estimate"]), float(r["benchmark_value"]))
            assert float(r["absolute_difference"]) == pytest.approx(e["absolute_difference"])
            assert float(r["difference_percentage_points"]) == pytest.approx(
                e["difference_percentage_points"])
            assert float(r["relative_difference_percent"]) == pytest.approx(
                e["relative_difference_percent"])

    def test_the_bootstrap_is_county_clustered_with_enough_valid_draws(self):
        b = pd.read_csv(os.path.join(PRIMARY_DIR, "03_benchmark_comparison_2024.csv"))
        assert b["bootstrap_unit"].str.contains("county").all()
        assert (b["valid_draws"] >= 0.99 * b["bootstrap_draws"]).all()

    def test_the_h1_summary_is_a_single_row_permitting_no_causal_claim(self):
        h = pd.read_csv(os.path.join(PRIMARY_DIR, "04_h1_summary_2024.csv"))
        assert len(h) == 1
        assert bool(h.iloc[0]["causal_claim_permitted"]) is False
        for col in ("research_question", "hypothesis", "primary_year", "primary_benchmark",
                    "cbo_verdict", "overall_h1_verdict",
                    "main_limitation", "thesis_ready_conclusion"):
            assert col in h.columns
        assert "choi_verdict" not in h.columns

    def test_the_hypothesis_wording_is_directional_and_matches_the_test(self):
        h = pd.read_csv(os.path.join(PRIMARY_DIR, "04_h1_summary_2024.csv"))
        hyp = str(h.iloc[0]["hypothesis"]).lower()
        assert "above" in hyp
        assert "departs" not in hyp, \
            "non-directional wording must not sit alongside a directional test"

    def test_the_verdict_follows_from_the_cbo_benchmark_row_alone(self):
        b = pd.read_csv(os.path.join(PRIMARY_DIR, "03_benchmark_comparison_2024.csv"))
        h = pd.read_csv(os.path.join(PRIMARY_DIR, "04_h1_summary_2024.csv")).iloc[0]
        cbo = b[b["benchmark_id"] == "CBO"].iloc[0]
        expected = core.h1_overall_verdict(
            str(cbo["h1_verdict_this_benchmark"]), str(cbo["comparability_status"]))
        assert str(h["overall_h1_verdict"]) == expected

    def test_the_conclusion_makes_no_causal_claim(self):
        h = pd.read_csv(os.path.join(PRIMARY_DIR, "04_h1_summary_2024.csv")).iloc[0]
        text = str(h["thesis_ready_conclusion"]).lower()
        for phrase in ("rr 2.0 increased", "rr2.0 increased", "caused an increase",
                       "raised fiar", "rr 2.0 raised"):
            assert phrase not in text

    def test_the_manifest_is_valid_and_free_of_absolute_user_paths(self):
        path = os.path.join(_ROOT, "output", "tables", "sq1", "sq1_primary_manifest.json")
        m = json.load(io.open(path, encoding="utf-8"))
        for key in ("analysis", "research_question", "hypothesis", "executed_utc",
                    "environment", "git", "inputs", "benchmarks", "inference",
                    "outputs", "warnings", "runtime_seconds"):
            assert key in m, f"manifest missing {key}"
        assert m["robustness"]["executed_here"] is False
        blob = json.dumps(m)
        assert "C:\\Users" not in blob and "/Users/" not in blob
        for entry in m["inputs"]:
            assert len(entry["sha256"]) == 64


@pytest.mark.skipif(not os.path.exists(os.path.join(ROBUSTNESS_DIR, "r06_robustness_summary.csv")),
                    reason="requires a completed 09b run")
class TestRobustnessOutputContract:
    def test_the_summary_carries_every_required_column(self):
        s = pd.read_csv(os.path.join(ROBUSTNESS_DIR, "r06_robustness_summary.csv"))
        for col in ("robustness_id", "robustness_label", "assumption_changed",
                    "assumptions_held_constant", "year", "benchmark_or_statistic",
                    "primary_estimate", "robustness_estimate", "absolute_difference",
                    "relative_difference", "primary_sample_tracts",
                    "robustness_sample_tracts", "primary_sample_policies",
                    "robustness_sample_policies", "conclusion_stable",
                    "interpretation", "limitation"):
            assert col in s.columns, f"r06 missing {col}"

    def test_the_summary_states_no_second_h1_verdict(self):
        blob = io.open(os.path.join(ROBUSTNESS_DIR, "r06_robustness_summary.csv"),
                       encoding="utf-8").read().lower()
        for phrase in ("h1 supported", "h1 not supported", "h1 partially supported"):
            assert phrase not in blob

    def test_every_check_names_one_changed_assumption(self):
        s = pd.read_csv(os.path.join(ROBUSTNESS_DIR, "r06_robustness_summary.csv"))
        assert s["assumption_changed"].notna().all()
        assert s["assumptions_held_constant"].notna().all()
        # One row per (check, statistic). ROB5 legitimately contributes two rows,
        # one for P90/P50 and one for P95/P50, because they are never combined.
        assert not s.duplicated(subset=["robustness_id", "benchmark_or_statistic"]).any()

    def test_robustness_outputs_live_only_in_the_robustness_directory(self):
        for name in os.listdir(ROBUSTNESS_DIR):
            assert name.startswith("r0"), f"unexpected file {name} in the robustness directory"
        for name in os.listdir(PRIMARY_DIR):
            assert not name.startswith("r0"), f"robustness file {name} leaked into primary/"

    def test_the_robustness_manifest_records_the_primary_hashes_it_depends_on(self):
        path = os.path.join(_ROOT, "output", "tables", "sq1", "sq1_robustness_manifest.json")
        m = json.load(io.open(path, encoding="utf-8"))
        dep = m["depends_on_primary"]
        assert dep["sha256"] and all(len(h) == 64 for h in dep["sha256"].values())
        assert "primary_h1_verdict" in dep
        for c in m["checks"]:
            assert c["assumption_changed"] and c["assumptions_held_constant"]

    def test_no_stale_flat_robustness_csv_survives(self):
        for name in ("fiar_robustness_oneyear.csv", "fiar_robustness_building_only.csv",
                     "fiar_robustness_min_policies.csv", "fiar_robustness_vintage_crosswalk.csv",
                     "fiar_concentration_full_sample.csv", "fiar_panel_dispersion.csv",
                     "fiar_panel_dispersion_bootstrap.csv"):
            assert not os.path.exists(os.path.join(PROC_DIR, name)), \
                f"stale {name} still in data/processed/"

    def test_rob4_emits_a_tract_level_diagnostic_with_reason_codes(self):
        """UPDATED for the approved ROB4 rebuild (Stage-07 geography repair,
        2026-08-09). ROB4 no longer asks whether a GEOID appears in the 2010 or
        2020 column of the relationship file; it audits the THREE final vintage
        outcomes against the authoritative topology and 07's reason vocabulary.
        The per-tract diagnostic therefore names the outcome and carries the
        evidence that decided it, and the assertions below are the same
        guarantee restated on that contract - plus one the old schema could not
        express: an unrescued tract must carry a reason 07 itself defines."""
        path = os.path.join(ROBUSTNESS_DIR, "r04_vintage_crosswalk_tract_diagnostic.csv")
        if not os.path.exists(path):
            pytest.skip("ROB4 skipped (crosswalk file absent)")
        match = _load("07_acs_nfip_match.py", "_rob4_vocab")
        d = pd.read_csv(path, dtype={"fips11": str})
        for col in ("fips11", "year", "category", "vintage_topology_recorded",
                    "vintage_topology_relationship_file", "n_successors",
                    "max_predecessors_per_successor", "vintage_unrescued_reason",
                    "income_rescue_method", "in_retained_sample", "audit_ok",
                    "violations"):
            assert col in d.columns, f"r04 tract diagnostic missing {col}"
        # Every audited tract carries an outcome and a verdict.
        assert d["category"].notna().all()
        assert d["audit_ok"].notna().all()
        # A tract that FAILED the audit must say what it contradicted - the
        # analogue of the old "every unresolved tract carries a resolution note".
        failed = d[~d["audit_ok"].astype(bool)]
        assert failed["violations"].notna().all()
        assert (failed["violations"].astype(str).str.len() > 0).all()
        # And an unrescued tract must carry one of 07's OWN reasons, never a
        # reason this file invented for it.
        allowed = {match.UNRESCUED_MISSING_SUCCESSOR_ACS,
                   match.UNRESCUED_DEGENERATE_BRACKETS,
                   match.UNRESCUED_NO_RELATIONSHIP,
                   match.UNRESCUED_BASIS_WITHHELD}
        unresc = d[d["category"] == match.VINTAGE_UNRESCUED]
        assert unresc["vintage_unrescued_reason"].notna().all(), (
            "every vintage_unrescued tract must carry Stage-07's explicit "
            "unrescued reason")
        assert set(unresc["vintage_unrescued_reason"]) <= allowed


@needs_outputs
class TestPrimaryUnaffectedByRobustness:
    def test_running_09b_leaves_every_primary_output_byte_identical(self):
        """The strongest form of the separation guarantee: hash before, run the
        battery's own protection check, hash after."""
        rob = _load("09b_SQ1_robustness.py", "_rob_hash")
        primary = rob.load_and_validate_primary(_ROOT)
        rob.assert_primary_unchanged(primary)
        # Tamper detection actually works.
        primary["hashes"]["04_h1_summary_2024.csv"] = "0" * 64
        with pytest.raises(RuntimeError, match="PRIMARY OUTPUT MODIFIED"):
            rob.assert_primary_unchanged(primary)

    def test_09b_validates_its_required_primary_inputs(self, tmp_path):
        rob = _load("09b_SQ1_robustness.py", "_rob_validate")
        with pytest.raises(FileNotFoundError, match="Missing primary SQ1 output"):
            rob.load_and_validate_primary(str(tmp_path))


# =============================================================
# 12 - THE LIMITATION CLAUSE NAMES THE BASIS IT WAS BUILT FOR
# =============================================================

class TestLimitationClausePerBasis:
    """Table 04's main_limitation names the denominator of the basis it was built
    for and claims a bound only where the preregistration establishes one (the
    all-household median against CBO's single-family-residence population)."""

    _FROZEN_04 = os.path.join(_ROOT, "tests", "baseline", "sq1_current", "artefacts",
                              "output", "tables", "sq1", "primary", "04_h1_summary_2024.csv")

    def _limitation(self, basis: str) -> str:
        sq1 = _load("09_SQ1_national.py", f"_sq1_limitation_{basis}")
        sq1.BASIS = sq1.core.basis_spec(basis, sq1._MATCH.INCOME_DEFINITIONS)
        keys = sq1._h1_identity_keys(2024, pd.Series({"h1_verdict_this_benchmark": "x"}), "y")
        return str(keys["main_limitation"])

    def test_the_all_household_basis_keeps_the_frozen_text_byte_for_byte(self):
        frozen = str(pd.read_csv(self._FROZEN_04)["main_limitation"].iloc[0])
        assert self._limitation("B19013") == frozen

    def test_the_owner_occupied_basis_names_its_denominator_and_claims_no_bound(self):
        text = self._limitation("B25119_owner")
        assert "B25119_002E" in text and "owner-occupied" in text
        assert "not established as an upper or a lower bound" in text
        assert "upper bound on the true one" not in text
        assert "all-household" not in text


class TestIncomeBasisConfoundLabel:
    """09e labels a confound that is zero by construction instead of reporting a
    measured 0.0; a common set with a rescued tract keeps the measured value."""

    def _table(self, monkeypatch, either_rescued):
        mod = _load("09e_income_basis_comparison.py", "_sq1_09e_confound")
        monkeypatch.setattr(mod, "compare_one", lambda df, year, kind: {
            "row_kind": kind, "difference": 0.010 if kind == mod.ROW_ALL else 0.004})
        joined = pd.DataFrame({"either_rescued": either_rescued})
        return mod, mod.build_comparison_table({2024: joined})

    def test_zero_by_construction_is_labelled_not_reported_as_measured(self, monkeypatch):
        mod, df = self._table(monkeypatch, [False, False, False])
        assert df["rescue_confound_pp"].isna().all()
        notes = df.set_index("row_kind")["rescue_confound_note"]
        assert notes[mod.ROW_ALL] == mod.NOTE_CONFOUND_ZERO_BY_CONSTRUCTION
        assert notes[mod.ROW_UNRESCUED] == mod.NOTE_SAME_SAMPLE_AS_ALL_ROW

    def test_a_rescued_tract_in_the_common_set_keeps_the_measured_confound(self, monkeypatch):
        mod, df = self._table(monkeypatch, [False, True, False])
        all_row = df[df["row_kind"] == mod.ROW_ALL].iloc[0]
        assert all_row["rescue_confound_pp"] == pytest.approx(0.6)    # 100 * (0.010 - 0.004)
        assert "zero by construction" not in str(all_row["rescue_confound_note"])


# =============================================================
# 13 - THE INPUT DECLARATIONS NAME WHAT THE MANIFESTS HASH
# =============================================================

class TestInputDeclarations:
    """Each stage's stage_inputs() covers the files its manifest hashes and names
    the reads the manifest records elsewhere. The hashed lists are not the
    subject: their order is the manifests' /inputs order and stays as it is."""

    def test_09_declares_exactly_the_six_files_it_hashes(self, tmp_path):
        sq1 = _load("09_SQ1_national.py", "_sq1_declared")
        base = str(tmp_path)
        proc = os.path.join(base, "processed")
        basis = sq1.BASIS.basis
        counts = os.path.join(proc, sq1.FIAR_SAMPLE_COUNTS_FILENAME_TMPL.format(basis=basis))
        unmatched = os.path.join(proc, sq1.UNMATCHED_TRACTS_FILENAME_TMPL.format(basis=basis))
        nfip = os.path.join(proc, sq1.NFIP_ANALYSIS_FILENAME)
        hashed, digests = sq1._hashed_inputs(proc, base, counts, unmatched, nfip)
        assert digests == {}                          # nothing exists under tmp_path
        declared = sq1.stage_inputs(proc, base)
        assert {i.path for i in declared} == set(hashed) and len(declared) == len(hashed)
        assert {i.path for i in declared if i.optional} == {counts, unmatched}
        assert all(i.produced_by for i in declared)

    def test_09_names_07_as_the_producer_of_the_matched_files_and_its_manifest(self, tmp_path):
        sq1 = _load("09_SQ1_national.py", "_sq1_producer")
        base = str(tmp_path)
        declared = sq1.stage_inputs(os.path.join(base, "processed"), base)
        matched = [i for i in declared if os.path.basename(i.path).startswith("matched_tract_")]
        assert len(matched) == len(sq1.YEARS)
        assert {i.produced_by for i in matched} == {sq1.MATCH_STAGE_SCRIPT}
        assert sq1.MATCH_STAGE_MANIFEST_PATH == sq1._MATCH.OUT_MANIFEST
        assert os.path.basename(sq1.MATCH_STAGE_MANIFEST_PATH) == "acs_nfip_match_manifest.json"
        assert sq1.producer_manifest(base) == (
            os.path.join(base, sq1.MATCH_STAGE_MANIFEST_PATH), sq1.MATCH_STAGE_SCRIPT)

    def test_09b_declares_the_hashed_files_plus_the_primary_tables_and_manifest(self, tmp_path):
        rob = _load("09b_SQ1_robustness.py", "_rob_declared")
        base = str(tmp_path)
        proc = os.path.join(base, rob.PROCESSED_DATA_DIR)
        raw = os.path.join(base, rob.RAW_DATA_DIR)
        nfip = os.path.join(proc, rob.NFIP_ANALYSIS_FILENAME)
        hashed, digests = rob._hashed_inputs(base, proc, raw, nfip)
        assert digests == {}
        declared = rob.stage_inputs(base, proc, nfip)
        paths = [i.path for i in declared]
        assert len(paths) == len(set(paths))
        assert set(hashed) <= set(paths)
        primary_dir = os.path.join(base, rob.PATHS.primary_dir)
        # Read but hashed elsewhere: the seven primary tables go under
        # depends_on_primary, and the primary manifest is the reference itself.
        assert set(paths) - set(hashed) == (
            {os.path.join(primary_dir, n) for n in rob.REQUIRED_PRIMARY}
            | {os.path.join(base, rob.PATHS.primary_manifest)})
        assert not any(i.optional for i in declared)

    def test_09b_geography_inputs_are_the_list_require_geography_inputs_validates(self, tmp_path):
        rob = _load("09b_SQ1_robustness.py", "_rob_geography")
        geo = rob.geography_inputs(str(tmp_path))
        expected = [rob.CROSSWALK_FILENAME, rob.CT_RELATIONSHIP_FILENAME]
        for year in rob.YEARS:
            expected += [rob.ACS_ANALYSIS_FILENAME_TMPL.format(year=year),
                         rob.acs_raw_income_filename(year)]
        assert [os.path.basename(i.path) for i in geo] == expected
        assert not any(i.optional for i in geo)
        with pytest.raises(FileNotFoundError, match="Missing required input"):
            rob.require_geography_inputs(str(tmp_path))

    def test_09b_names_09_and_07_as_its_producers_for_the_resolved_basis(self, tmp_path):
        rob = _load("09b_SQ1_robustness.py", "_rob_producers")
        base = str(tmp_path)
        assert rob.MATCH_STAGE_MANIFEST_PATH == rob._MATCH.OUT_MANIFEST
        for basis in core.INCOME_BASIS_CHOICES:
            rob.set_income_basis(basis)
            assert rob.producer_manifests(base) == [
                (os.path.join(base, core.basis_paths(basis).primary_manifest),
                 rob.PRIMARY_STAGE_SCRIPT),
                (os.path.join(base, rob.MATCH_STAGE_MANIFEST_PATH),
                 rob.MATCH_STAGE_SCRIPT)]
            tract = [i for i in rob.stage_inputs(base, os.path.join(base, "p"), "nfip")
                     if os.path.basename(i.path).startswith("fiar_tract_")]
            assert {i.produced_by for i in tract} == {
                f"{rob.PRIMARY_STAGE_SCRIPT} --income-basis {basis}"}

    def test_09e_declares_the_four_tract_files_in_the_order_main_hashes_them(self, tmp_path):
        mod = _load("09e_income_basis_comparison.py", "_sq1_09e_declared")
        proc = str(tmp_path)
        hashed = [os.path.join(proc, core.FIAR_TRACT_FILENAME_TMPL.format(basis=b, year=y))
                  for b in (mod.REFERENCE_BASIS, mod.ALTERNATIVE_BASIS) for y in mod.YEARS]
        declared = mod.stage_inputs(proc)
        assert [i.path for i in declared] == hashed
        assert [i.produced_by for i in declared] == [
            f"{mod.PRIMARY_STAGE_SCRIPT} --income-basis {b}"
            for b in (mod.REFERENCE_BASIS, mod.ALTERNATIVE_BASIS) for _ in mod.YEARS]
        assert not any(i.optional for i in declared)

    def test_09e_names_one_primary_manifest_per_basis_and_the_match_manifest(self, tmp_path):
        mod = _load("09e_income_basis_comparison.py", "_sq1_09e_producers")
        base = str(tmp_path)
        assert mod.MATCH_STAGE_MANIFEST_PATH == mod._MATCH.OUT_MANIFEST
        assert mod.producer_manifests(base) == [
            (os.path.join(base, core.basis_paths(b).primary_manifest),
             f"{mod.PRIMARY_STAGE_SCRIPT} --income-basis {b}")
            for b in (mod.REFERENCE_BASIS, mod.ALTERNATIVE_BASIS)
        ] + [(os.path.join(base, mod.MATCH_STAGE_MANIFEST_PATH), mod.MATCH_STAGE_SCRIPT)]


# =============================================================
# 14 - THE PRODUCER-INPUT CHECK IS WIRED INTO main()
# =============================================================

def _main_source(filename: str) -> str:
    """The source of main() alone, unparsed from the AST."""
    tree = ast.parse(_source(filename))
    main = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main")
    return ast.unparse(main)


def _function_source(filename: str, name: str) -> str:
    tree = ast.parse(_source(filename))
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
    return ast.unparse(fn)


def _write_manifest_json(path: str, script: str, pairs, extra=None) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    body = {"script": script, "inputs": [{"path": p, "sha256": d} for p, d in pairs]}
    body.update(extra or {})
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(body, fh)


def _touch(path: str, payload: bytes = b"x") -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(payload)


class _Sentinel(Exception):
    """Raised by the first real step after the guard: reaching it proves the
    guard let the run proceed."""


class TestProducerGuardWiring:
    """main() validates the declaration and runs the producer-input check before
    any work, passes the records into the manifest, and refuses on a changed
    input naming the producer and the file."""

    # ---- source level: the order and the plumbing ---------------------------

    def test_09_main_checks_07_before_the_first_read(self):
        src = _main_source("09_SQ1_national.py")
        assert "core_io.validate_inputs(stage_inputs(proc_dir, base_dir), base_dir)" in src
        assert "producer_manifest(RUN_ROOT)" in src
        assert src.index("assert_producer_inputs_current(") < src.index("load_cpi_u(")
        assert "producer_stale=producer_stale" in src
        assert "stale_inputs=producer_stale or ()" in _function_source(
            "09_SQ1_national.py", "write_manifest")

    def test_09b_main_checks_09_and_07_before_the_first_read(self):
        src = _main_source("09b_SQ1_robustness.py")
        assert "core_io.validate_inputs(stage_inputs(base_dir, proc_dir, nfip_path), base_dir)" in src
        assert "producer_manifests(base_dir)" in src
        assert src.index("assert_producer_inputs_current(") < src.index("load_and_validate_primary(")
        assert "producer_stale=producer_stale" in src
        assert "stale_inputs=producer_stale or ()" in _function_source(
            "09b_SQ1_robustness.py", "write_manifest")

    def test_09e_main_checks_both_bases_and_07_and_their_agreement_first(self):
        src = _main_source("09e_income_basis_comparison.py")
        assert "core_io.validate_inputs(stage_inputs(proc_dir), base_dir)" in src
        assert "producer_manifests(base_dir)" in src
        assert src.index("assert_producer_inputs_current(") < src.index("load_basis_year(")
        assert src.index("assert_shared_inputs_agree(") < src.index("load_basis_year(")
        assert "producer_stale=producer_stale" in src
        assert "stale_inputs=producer_stale or ()" in _function_source(
            "09e_income_basis_comparison.py", "write_manifest")

    def test_the_four_parsers_offer_force(self):
        for filename in ("09_SQ1_national.py", "09b_SQ1_robustness.py",
                         "09d_benchmark_appendix.py", "09e_income_basis_comparison.py"):
            src = _source(filename)
            assert 'parser.add_argument("--force", action="store_true"' in src, filename
            assert 'globals()["FORCE"] = bool(args.force)' in src, filename

    # ---- 09 on a synthetic root ---------------------------------------------

    def _root_09(self, tmp_path, sq1):
        base = str(tmp_path)
        proc = os.path.join(base, "data", "processed")
        nfip = os.path.join(proc, sq1.NFIP_ANALYSIS_FILENAME)
        for i in sq1.stage_inputs(proc, base):
            _touch(i.path)
        acs = os.path.join(proc, "acs_analysis_2023.parquet")
        _touch(acs)
        manifest_path, produced_by = sq1.producer_manifest(base)
        _write_manifest_json(manifest_path, produced_by, [
            ("data/processed/nfip_sfh_analysis.parquet", core_io.sha256_file(nfip)),
            ("data/processed/acs_analysis_2023.parquet", core_io.sha256_file(acs))])
        return base, proc, nfip

    def _wire_09(self, monkeypatch, sq1, base, proc, nfip):
        monkeypatch.setattr(sq1, "RUN_ROOT", base)
        monkeypatch.setattr(sq1, "_resolve_run_dirs", lambda: (
            base, proc, os.path.join(base, "p"), os.path.join(base, "i"),
            os.path.join(base, "d"), nfip))
        monkeypatch.setattr(core_io, "require_clean_working_tree", lambda *a, **k: {})

        def sentinel(*a, **k):
            raise _Sentinel()
        monkeypatch.setattr(core_io, "load_cpi_u", sentinel)

    def test_09_passes_a_current_root_and_proceeds(self, tmp_path, monkeypatch):
        sq1 = _load("09_SQ1_national.py", "_sq1_guard_pass")
        base, proc, nfip = self._root_09(tmp_path, sq1)
        self._wire_09(monkeypatch, sq1, base, proc, nfip)
        with pytest.raises(_Sentinel):
            sq1.main()

    def test_09_refuses_a_changed_07_input_naming_07_and_the_file(self, tmp_path, monkeypatch):
        sq1 = _load("09_SQ1_national.py", "_sq1_guard_refuse")
        base, proc, nfip = self._root_09(tmp_path, sq1)
        self._wire_09(monkeypatch, sq1, base, proc, nfip)
        _touch(nfip, b"changed")
        with pytest.raises(RuntimeError) as exc:
            sq1.main()
        msg = str(exc.value)
        assert "07_acs_nfip_match.py" in msg and "data/processed/nfip_sfh_analysis.parquet" in msg
        assert "acs_analysis_2023" not in msg

    def test_09_force_proceeds_past_the_changed_input(self, tmp_path, monkeypatch):
        sq1 = _load("09_SQ1_national.py", "_sq1_guard_force")
        base, proc, nfip = self._root_09(tmp_path, sq1)
        self._wire_09(monkeypatch, sq1, base, proc, nfip)
        _touch(nfip, b"changed")
        monkeypatch.setattr(sq1, "FORCE", True)
        with pytest.raises(_Sentinel):
            sq1.main()

    # ---- 09b on a synthetic root --------------------------------------------

    def _root_09b(self, tmp_path, rob):
        base = str(tmp_path)
        proc = os.path.join(base, rob.PROCESSED_DATA_DIR)
        raw = os.path.join(base, rob.RAW_DATA_DIR)
        nfip = os.path.join(proc, rob.NFIP_ANALYSIS_FILENAME)
        for i in rob.stage_inputs(base, proc, nfip):
            _touch(i.path)
        acs = os.path.join(proc, rob.ACS_ANALYSIS_FILENAME_TMPL.format(year=rob.YEARS[0]))
        (primary_manifest, primary_script), (match_manifest, match_script) = rob.producer_manifests(base)
        _write_manifest_json(primary_manifest, primary_script, [
            ("data/processed/nfip_sfh_analysis.parquet", core_io.sha256_file(nfip))])
        _write_manifest_json(match_manifest, match_script, [
            ("data/processed/nfip_sfh_analysis.parquet", core_io.sha256_file(nfip)),
            (core_io.project_relative(acs, base), core_io.sha256_file(acs))])
        return base, proc, raw, nfip, acs

    def _wire_09b(self, monkeypatch, rob, base, proc, raw, nfip):
        monkeypatch.setattr(rob, "_resolve_run_dirs", lambda: (
            base, proc, raw, os.path.join(base, "rob"), nfip))
        monkeypatch.setattr(core_io, "require_clean_working_tree", lambda *a, **k: {})

        def sentinel(*a, **k):
            raise _Sentinel()
        monkeypatch.setattr(rob, "load_and_validate_primary", sentinel)

    def test_09b_passes_a_current_root_and_proceeds(self, tmp_path, monkeypatch):
        rob = _load("09b_SQ1_robustness.py", "_rob_guard_pass")
        base, proc, raw, nfip, _ = self._root_09b(tmp_path, rob)
        self._wire_09b(monkeypatch, rob, base, proc, raw, nfip)
        with pytest.raises(_Sentinel):
            rob.main()

    def test_09b_refuses_a_changed_07_input_naming_07_and_the_file(self, tmp_path, monkeypatch):
        rob = _load("09b_SQ1_robustness.py", "_rob_guard_refuse")
        base, proc, raw, nfip, acs = self._root_09b(tmp_path, rob)
        self._wire_09b(monkeypatch, rob, base, proc, raw, nfip)
        _touch(acs, b"changed")
        with pytest.raises(RuntimeError) as exc:
            rob.main()
        msg = str(exc.value)
        assert "07_acs_nfip_match.py" in msg and core_io.project_relative(acs, base) in msg
        assert "nfip_sfh_analysis" not in msg
        monkeypatch.setattr(rob, "FORCE", True)
        with pytest.raises(_Sentinel):
            rob.main()

    # ---- 09e: the shared-digest rule and the wiring --------------------------

    def _two_manifests(self, tmp_path, nfip_b=None):
        a = str(tmp_path / "a" / "sq1_primary_manifest.json")
        b = str(tmp_path / "b" / "sq1_primary_manifest.json")
        _write_manifest_json(a, "09_SQ1_national.py", [
            ("data/processed/matched_tract_B19013_2023.parquet", "1" * 64),
            ("data/processed/nfip_sfh_analysis.parquet", "a" * 64),
            ("data/reference/cpi_u_reference.csv", "c" * 64)])
        _write_manifest_json(b, "09_SQ1_national.py", [
            ("data/processed/matched_tract_B25119_owner_2023.parquet", "2" * 64),
            ("data/processed/nfip_sfh_analysis.parquet", nfip_b or "a" * 64),
            ("data/reference/cpi_u_reference.csv", "c" * 64)])
        return a, b

    def test_09e_agreeing_primary_manifests_are_silent(self, tmp_path):
        mod = _load("09e_income_basis_comparison.py", "_09e_shared_ok")
        a, b = self._two_manifests(tmp_path)
        assert mod.assert_shared_inputs_agree([a, b], str(tmp_path), False, "t.py") == []

    def test_09e_disagreeing_primary_manifests_are_refused_naming_both_and_the_file(self, tmp_path):
        mod = _load("09e_income_basis_comparison.py", "_09e_shared_refuse")
        a, b = self._two_manifests(tmp_path, nfip_b="b" * 64)
        with pytest.raises(RuntimeError) as exc:
            mod.assert_shared_inputs_agree([a, b], str(tmp_path), False, "t.py")
        msg = str(exc.value)
        assert "data/processed/nfip_sfh_analysis.parquet" in msg
        assert "a/sq1_primary_manifest.json" in msg and "b/sq1_primary_manifest.json" in msg
        assert "a" * 12 in msg and "b" * 12 in msg
        assert "cpi_u_reference" not in msg
        records = mod.assert_shared_inputs_agree([a, b], str(tmp_path), True, "t.py")
        assert [(r["input"], r["status"]) for r in records] == [
            ("data/processed/nfip_sfh_analysis.parquet", "disagree")]
        assert set(records[0]["recorded_sha256"].values()) == {"a" * 64, "b" * 64}

    def test_09e_manifests_with_no_shared_input_are_refused(self, tmp_path):
        mod = _load("09e_income_basis_comparison.py", "_09e_shared_none")
        a = str(tmp_path / "a.json")
        b = str(tmp_path / "b.json")
        _write_manifest_json(a, "09_SQ1_national.py", [("data/x.parquet", "1" * 64)])
        _write_manifest_json(b, "09_SQ1_national.py", [("data/y.parquet", "2" * 64)])
        with pytest.raises(RuntimeError, match="no input in common"):
            mod.assert_shared_inputs_agree([a, b], str(tmp_path), False, "t.py")

    def test_09e_main_checks_three_manifests_then_their_agreement_then_stops(self, tmp_path, monkeypatch):
        mod = _load("09e_income_basis_comparison.py", "_09e_guard_wiring")
        calls: list[tuple] = []
        agreed: list[list[str]] = []
        monkeypatch.setattr(core_io, "require_clean_working_tree", lambda *a, **k: {})
        monkeypatch.setattr(core_io, "validate_inputs", lambda inputs, base: [])
        monkeypatch.setattr(core_io, "assert_producer_inputs_current",
                            lambda *a, **k: calls.append((a, k)) or [])
        monkeypatch.setattr(mod, "assert_shared_inputs_agree",
                            lambda paths, base, force, label: agreed.append(list(paths)) or [])

        def sentinel(*a, **k):
            raise _Sentinel()
        monkeypatch.setattr(mod, "load_basis_year", sentinel)
        with pytest.raises(_Sentinel):
            mod.main()
        base = os.path.dirname(os.path.dirname(os.path.abspath(mod.__file__)))
        expected = mod.producer_manifests(base)
        assert [(a[0], a[1], a[2], a[3], a[4]) for a, _ in calls] == [
            (path, script, base, False, "09e_income_basis_comparison.py")
            for path, script in expected]
        assert agreed == [[path for path, script in expected[:2]]]

    def test_09e_manifest_carries_the_overridden_records(self, tmp_path):
        mod = _load("09e_income_basis_comparison.py", "_09e_manifest_records")
        base = str(tmp_path)
        os.makedirs(os.path.join(base, os.path.dirname(mod.OUT_MANIFEST)), exist_ok=True)
        record = {"input": "data/processed/nfip_sfh_analysis.parquet", "status": "changed",
                  "recorded_sha256": "a" * 64, "current_sha256": "b" * 64,
                  "producer_script": "09_SQ1_national.py",
                  "producer_manifest": "output/tables/sq1/sq1_primary_manifest.json"}
        df = pd.DataFrame({"year": [2024], "row_kind": ["all_common_tracts"], "valid_draws": [3]})
        rel = mod.write_manifest(base, {}, [], 0.0, df, {"commit": "abc"}, [],
                                 producer_stale=[record])
        written_path = os.path.join(base, mod.OUT_MANIFEST)     # rel is project-relative to base
        assert rel == core_io.project_relative(written_path, base)
        with open(written_path, encoding="utf-8") as fh:
            written = json.load(fh)
        assert written["stale_inputs_overridden"] == [record]
        mod.write_manifest(base, {}, [], 0.0, df, {"commit": "abc"}, [])
        with open(written_path, encoding="utf-8") as fh:
            assert json.load(fh)["stale_inputs_overridden"] == []
