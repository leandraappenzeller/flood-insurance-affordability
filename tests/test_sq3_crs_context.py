"""
Targeted tests for H9 — CRS policy-rating equity (S58 of the implementation brief).

These pin the things that would silently corrupt H9 if they drifted: the CRS
class semantics, the strength orientation, the numerator/denominator rule, the
ACS race variable assignment, the equal-tract weighting, and above all the rule
that H9 reads NO external CRS classification source.

The toy-example tests deliberately hand-compute the expected numbers rather than
calling the production helper twice.
"""
import os
import sys

import numpy as np
import pandas as pd
import pytest

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import sq3_h9_core as H9                                        # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ---------------------------------------------------------------- A, L ------
class TestNoExternalCrsSource:
    """A / L: only the NFIP policy field may define H9."""

    @pytest.mark.parametrize("bad", [
        "data/diagnostic/crs_2024/oct2024.xlsx",
        "data/diagnostic/crs_mapping/layer_meta.csv",
        "https://web.archive.org/web/20241114111117/https://www.fema.gov/x.xlsx",
        "output/tables/diagnostics/crs_2024_vintage/crs_current_status_clean.csv",
        "NfipCommunityLayerNoOverlapsSplit.geojson",
        "some/path/CRS_Eligible_Communities_April2024.pdf",
    ])
    def test_forbidden_sources_are_rejected(self, bad):
        with pytest.raises(AssertionError, match="forbidden external"):
            H9.assert_no_external_crs_source([bad])

    def test_the_nfip_policy_file_is_allowed(self):
        H9.assert_no_external_crs_source(
            ["data/processed/nfip_sfh_analysis.parquet",
             "data/processed/acs_analysis_2024.parquet",
             "data/processed/acs_race_2024.parquet"])

    def test_h9_source_files_contain_no_external_crs_read(self):
        """The two H9 modules must not name an external CRS artefact at all."""
        for fn in ("sq3_h9_core.py", "11d_SQ3_crs_context.py"):
            text = open(os.path.join(SRC, fn), encoding="utf-8").read()
            body = "\n".join(
                ln for ln in text.splitlines()
                if "_FORBIDDEN_SOURCE_TOKENS" not in ln)
            for token in ("read_parquet('data/diagnostic",
                          "web.archive.org", "NfipCommunityStatusBook",
                          "NfipCommunityLayer"):
                assert token not in body, f"{fn} references {token}"

    def test_field_definition_is_the_official_one(self):
        assert H9.H9_FIELD == "crsClassCode"
        assert H9.H9_FIELD_DEFINITION == (
            "The Community Rating System (CRS) Classification Credit Percentage "
            "used to rate the policy.")
        assert "openfema-74" in H9.H9_FIELD_SOURCE


# ------------------------------------------------------------- C, D, E, G, H
class TestClassSemantics:
    def test_discount_bearing_band_is_1_to_9(self):
        assert (H9.H9_DISCOUNT_CLASS_MIN, H9.H9_DISCOUNT_CLASS_MAX) == (1, 9)
        assert H9.H9_NO_REDUCTION_CLASS == 10

    @pytest.mark.parametrize("cls,expected", [(1, 9), (2, 8), (5, 5), (8, 2), (9, 1)])
    def test_strength_recoding(self, cls, expected):
        assert H9.crs_strength(cls) == expected

    def test_class_2_is_stronger_than_class_8(self):
        """G: the orientation the retired H9 got backwards."""
        assert H9.crs_strength(2) > H9.crs_strength(8)

    def test_class_10_has_no_strength(self):
        """D / H: class 10 is neither in the numerator nor in the strength mean."""
        assert np.isnan(H9.crs_strength(10))

    def test_null_has_no_strength(self):
        assert np.isnan(H9.crs_strength(None))
        assert np.isnan(H9.crs_strength(np.nan))

    def test_out_of_range_has_no_strength(self):
        assert np.isnan(H9.crs_strength(0))
        assert np.isnan(H9.crs_strength(11))

    def test_orientation_is_documented(self):
        assert "HIGHER IS STRONGER" in H9.H9_STRENGTH_ORIENTATION


# ------------------------------------------------------------------ J, K ----
class TestToyCalculations:
    """The exact worked examples the brief specifies."""

    @staticmethod
    def _share(classes):
        s = pd.Series(classes, dtype="float64")
        num = s.between(H9.H9_DISCOUNT_CLASS_MIN, H9.H9_DISCOUNT_CLASS_MAX).sum()
        return num / len(s)

    @staticmethod
    def _strength_mean(classes):
        st = pd.Series(H9.crs_strength(np.asarray(classes, dtype="float64")))
        return np.nan if st.notna().sum() == 0 else float(st.mean())

    def test_K_incidence_toy(self):
        """classes [5, 10, NULL, 7] -> recorded discount-bearing share = 2/4."""
        assert self._share([5, 10, np.nan, 7]) == pytest.approx(0.5)

    def test_J_strength_toy(self):
        """classes [5, 7] -> strengths [5, 3] -> mean strength 4."""
        assert self._strength_mean([5, 7]) == pytest.approx(4.0)

    def test_F_denominator_keeps_every_observed_policy(self):
        """All four policies count in the denominator, including NULL and 10."""
        classes = [5, 10, np.nan, 7]
        assert len(classes) == 4
        assert self._share(classes) == pytest.approx(2 / 4)

    def test_E_null_is_not_in_the_numerator(self):
        assert self._share([np.nan, np.nan]) == 0.0

    def test_I_no_positive_class_gives_NA_not_zero(self):
        """I: a tract with only class 10 / NULL has NO strength, not zero."""
        assert np.isnan(self._strength_mean([10, np.nan]))
        assert self._strength_mean([10, np.nan]) != 0


# -------------------------------------------------------------------- L, M --
class TestRaceCoding:
    @staticmethod
    def _race_table():
        """Read RACE_TABLE out of the loader's AST.

        Parsed rather than imported so the test does not need the `census`
        package, and read from the real literal rather than matched with a
        regex — an earlier version of this test regex-matched the WRONG dict
        and passed vacuously.
        """
        import ast
        src = open(os.path.join(SRC, "04b_acs_race_load.py"), encoding="utf-8").read()
        for node in ast.walk(ast.parse(src)):
            if (isinstance(node, ast.AnnAssign)
                    and getattr(node.target, "id", None) == "RACE_TABLE"):
                return ast.literal_eval(node.value)
            if (isinstance(node, ast.Assign)
                    and any(getattr(t, "id", None) == "RACE_TABLE"
                            for t in node.targets)):
                return ast.literal_eval(node.value)
        raise AssertionError("RACE_TABLE not found in 04b_acs_race_load.py")

    def test_aian_is_005_and_asian_is_006(self):
        """L: the transposition an earlier brief made, pinned so it cannot return."""
        t = self._race_table()
        pair = dict(zip(t["variables"], t["labels"]))
        assert pair["B03002_005E"] == "aian_nh_count", pair
        assert pair["B03002_006E"] == "asian_nh_count", pair
        assert pair["B03002_003E"] == "white_nh_count"
        assert pair["B03002_004E"] == "black_nh_count"
        assert pair["B03002_012E"] == "hispanic_count"
        assert pair["B03002_001E"] == "race_total"

    def test_variables_and_labels_are_the_same_length(self):
        t = self._race_table()
        assert len(t["variables"]) == len(t["labels"])

    def test_other_is_documented_as_a_residual(self):
        loader = open(os.path.join(SRC, "04b_acs_race_load.py"), encoding="utf-8").read()
        assert "other_count" in loader
        assert "residual" in loader.lower()

    @pytest.mark.skipif(
        not os.path.exists(os.path.join(BASE, "data", "processed",
                                        "acs_race_2024.parquet")),
        reason="race panel not built in this checkout")
    def test_residual_is_never_shipped_under_a_substantive_group_name(self):
        """Checks the EMITTED COLUMNS, not the prose.

        The module docstring deliberately spells out the forbidden words in
        order to forbid them, so a source-text search reports itself. What
        matters is what the panel actually publishes.
        """
        cols = set(pd.read_parquet(
            os.path.join(BASE, "data", "processed", "acs_race_2024.parquet")).columns)
        for bad in ("minority", "minority_share", "minority_count",
                    "other_race", "other_race_share", "aian"):
            assert bad not in cols, f"residual published as {bad!r}"
        assert "other_share" in cols and "other_count" in cols
        # AIAN survives only under an explicit, correctly-named column.
        assert "aian_nh_share" in cols and "aian_nh_count" in cols

    @pytest.mark.skipif(
        not os.path.exists(os.path.join(BASE, "data", "processed",
                                        "acs_race_2024.parquet")),
        reason="race panel not built in this checkout")
    def test_M_shares_sum_to_one(self):
        d = pd.read_parquet(os.path.join(BASE, "data", "processed",
                                         "acs_race_2024.parquet"))
        pos = ~d["zero_population"]
        s = d.loc[pos, ["white_nh_share", "black_nh_share", "hispanic_share",
                        "asian_nh_share", "other_share"]].sum(axis=1)
        assert float((s - 1.0).abs().max()) < 1e-9
        assert not pos.empty

    @pytest.mark.skipif(
        not os.path.exists(os.path.join(BASE, "data", "processed",
                                        "acs_race_2024.parquet")),
        reason="race panel not built in this checkout")
    def test_denominator_matches_total_population(self):
        d = pd.read_parquet(os.path.join(BASE, "data", "processed",
                                         "acs_race_2024.parquet"))
        pos = d["race_total"] > 0
        assert (d.loc[pos, "race_total"] == d.loc[pos, "total_pop_b01001"]).all()

    def test_four_groups_are_modelled_symmetrically(self):
        assert [c for c, _ in H9.RACE_GROUPS] == [
            "white_nh_share", "black_nh_share", "hispanic_share", "asian_nh_share"]


# ------------------------------------------------------------------- B, O, P
class TestSpecification:
    def test_B_uses_the_canonical_snapshot(self):
        import sq2_core
        sql = sq2_core.in_force_sql(H9.YEAR)
        assert f"{H9.YEAR}-12-31" in sql
        assert "policyEffectiveDate" in sql and "policyTerminationDate" in sql

    def test_P_legacy_control_block_is_not_used(self):
        """P: H9 must not inherit owner_share / mortgage_share / log_pop."""
        core = open(os.path.join(SRC, "sq3_h9_core.py"), encoding="utf-8").read()
        stage = open(os.path.join(SRC, "11d_SQ3_crs_context.py"),
                     encoding="utf-8").read()
        for legacy in ("_CONTROL_COLS", "owner_share", "mortgage_share", "log_pop"):
            assert legacy not in core, f"sq3_h9_core references {legacy}"
            assert legacy not in stage, f"11d stage references {legacy}"

    def test_B1_controls_are_the_approved_set(self):
        assert H9.B1_CONTROLS == ("log_owner_occ", "flood_eal")

    def test_O_primary_models_are_equal_tract_weighted(self):
        core = open(os.path.join(SRC, "sq3_h9_core.py"), encoding="utf-8").read()
        assert "equal tract (no policy weighting)" in core
        # no weight argument is threaded into either estimator
        assert "weights=" not in core and "sample_weight" not in core

    def test_contrast_units_distinguish_pp_scales(self):
        """A share lives on 0-1, poverty on 0-100; conflating them is a 100x error."""
        assert H9.contrast_units("poverty_pct") == 10.0
        assert H9.contrast_units("black_nh_share") == 0.10

    def test_no_class_implied_discount_percentage_is_built(self):
        """No percentage schedule is constructed anywhere in H9.

        The earlier version of this test tried to police the WORD "realized"
        and tripped on prose that exists precisely to disclaim realized
        discounts. What matters is that no discount-percentage variable is
        built and no class->percent mapping appears in code.
        """
        import ast
        for fn in ("sq3_h9_core.py", "11d_SQ3_crs_context.py"):
            path = os.path.join(SRC, fn)
            t = open(path, encoding="utf-8").read()
            assert "class_implied_scheduled_discount_pct" not in t
            # The pre-RR2.0 schedule 45/40/35/30/25/20/15/10/5 must not be
            # encoded as data. Docstrings may DESCRIBE it; code may not build it.
            tree = ast.parse(t)
            for node in ast.walk(tree):
                if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
                    nums = [e.value for e in node.elts
                            if isinstance(e, ast.Constant)
                            and isinstance(e.value, (int, float))]
                    assert not (len(nums) >= 5 and set(nums) <= {45, 40, 35, 30,
                                                                25, 20, 15, 10, 5, 0}
                                and 45 in nums), \
                        f"{fn} encodes the CRS discount-percentage schedule"
                if isinstance(node, ast.Dict):
                    vals = [v.value for v in node.values
                            if isinstance(v, ast.Constant)
                            and isinstance(v.value, (int, float))]
                    assert 45 not in vals or len(vals) < 5, \
                        f"{fn} maps CRS classes to discount percentages"

    def test_realized_discount_is_explicitly_disclaimed(self):
        core = open(os.path.join(SRC, "sq3_h9_core.py"), encoding="utf-8").read()
        assert "not a guaranteed realized household discount" in core
        assert "H9_NO_DISCOUNT_PCT_NOTE" in core

    def test_null_assumption_is_stated_and_dependence_disclosed(self):
        """The freeze requires the NULL assumption to travel with the results."""
        assert "FEMA does not explicitly define" in H9.H9_NULL_ASSUMPTION
        assert "not robust" in H9.H9_NULL_DEPENDENCE.lower()
        assert "99.5595%" in H9.H9_NULL_DEPENDENCE
        summary = os.path.join(BASE, "output", "tables", "sq3", "primary",
                               f"h9_primary_summary_{H9.YEAR}.csv")
        if os.path.exists(summary):
            s = pd.read_csv(summary)
            row = s[s.hypothesis == "H9a"].iloc[0]
            assert "does not explicitly define" in row.null_assumption
            assert "not robust" in row.null_dependence.lower()

    def test_h9a_interpretation_is_incidence_not_benefit(self):
        assert H9.H9A_INTERPRETATION == (
            "Higher tract poverty is associated with a lower incidence of "
            "recorded positive CRS classifications among observed NFIP policies.")
        assert H9.H9A_OUTCOME_DESCRIPTION == (
            "share of observed NFIP policies with a recorded CRS Class 1-9")
        for banned in ("CRS benefit receipt", "realized CRS discount",
                       "community CRS participation", "fewer CRS benefits"):
            assert banned.lower() not in H9.H9A_INTERPRETATION.lower()

    def test_directional_only_is_not_a_hypothesis_status(self):
        stage = open(os.path.join(SRC, "11d_SQ3_crs_context.py"),
                     encoding="utf-8").read()
        assert "DIRECTIONAL ONLY" not in stage
        summary = os.path.join(BASE, "output", "tables", "sq3", "primary",
                               f"h9_primary_summary_{H9.YEAR}.csv")
        if os.path.exists(summary):
            s = pd.read_csv(summary)
            assert not s.support_status.str.contains("DIRECTIONAL").any()
            assert set(s.support_status.str.split(" ").str[0]) <= {"SUPPORTED", "NOT"}

    def test_holm_is_step_down_and_order_preserving(self):
        p = [0.01, 0.04, 0.03, 0.20]
        adj = H9.holm(p)
        assert len(adj) == 4
        assert adj[0] == pytest.approx(0.04)          # 4 * 0.01
        assert adj[2] == pytest.approx(0.09)          # max(0.04, 3 * 0.03)
        assert adj[1] == pytest.approx(0.09)          # monotone step-down
        assert adj[3] == pytest.approx(0.20)
        assert all(0.0 <= x <= 1.0 for x in adj)

    def test_retired_labels_are_recorded(self):
        assert H9.H9_RETIRED_LABELS["crs_participation_share"] == \
            "crs_discount_class_share"
        assert H9.H9_RETIRED_LABELS["crs_depth_mean_class"] == "crs_strength_mean"


# --------------------------------------------------------- produced outputs -
_SUMMARY = os.path.join(BASE, "output", "tables", "sq3", "primary",
                        f"h9_primary_summary_{H9.YEAR}.csv")


@pytest.mark.skipif(not os.path.exists(_SUMMARY),
                    reason="H9 stage has not been run in this checkout")
class TestProducedOutputs:
    @pytest.fixture(scope="class")
    def summary(self):
        return pd.read_csv(_SUMMARY)

    def test_both_hypotheses_present(self, summary):
        assert set(summary.hypothesis) == {"H9a", "H9b"}

    def test_expected_direction_is_negative_for_both(self, summary):
        assert (summary.expected_direction == "negative").all()

    def test_no_external_crs_claim_in_metadata(self, summary):
        assert (summary.crs_source.str.contains("no external CRS data")).all()

    def test_h9b_sample_is_a_subset_of_h9a(self, summary):
        a = summary.loc[summary.hypothesis == "H9a", "n_tracts"].iloc[0]
        b = summary.loc[summary.hypothesis == "H9b", "n_tracts"].iloc[0]
        assert b <= a

    def test_measures_respect_the_bounds(self):
        m = pd.read_csv(os.path.join(BASE, "output", "tables", "sq3", "primary",
                                     f"h9_crs_tract_measures_{H9.YEAR}.csv"),
                        dtype={"fips": str})
        assert m.crs_discount_class_share.between(0, 1).all()
        assert not m.fips.duplicated().any()
        # I: zero positive-class tracts carry NO strength value
        none_pos = m.n_positive_crs_policies == 0
        assert m.loc[none_pos, "crs_strength_mean"].isna().all()
        # strength support is class-derived
        st = m.crs_strength_mean.dropna()
        assert st.between(1, 9).all()

    def test_class_accounting_sums_to_the_sample(self):
        a = pd.read_csv(os.path.join(BASE, "output", "tables", "sq3", "descriptive",
                                     f"h9_crs_null_class10_diagnostic_{H9.YEAR}.csv"))
        assert a.share.sum() == pytest.approx(1.0)
        assert int(a.loc[a.bucket == "INVALID", "n_policies_h9"].iloc[0]) == 0

    def test_cluster_comparison_leaves_the_point_estimate_alone(self):
        c = pd.read_csv(os.path.join(BASE, "output", "tables", "sq3", "robustness",
                                     f"h9_cluster_inference_comparison_{H9.YEAR}.csv"))
        ok = c[c.feasible == True]                              # noqa: E712
        assert len(ok) >= 2
        for hyp, g in ok.groupby("hypothesis"):
            assert g.estimate.round(9).nunique() == 1, (
                f"{hyp}: clustering changed the point estimate")
