"""
tests/test_sq4_building_deductible_diagnostic.py
================================================
The locked constraints behind
scripts/sq4_building_deductible_final_diagnostic.py.

WHY THESE TESTS
---------------
The whole diagnostic turns on one decision that is easy to get wrong in a way
nobody notices: the DENOMINATOR. `ded_b_sum_y1` sums only over policies that
carry a valid building-deductible code, so dividing by `n_policies_y1` both
attenuates the affected tracts and invents an exact $0 average deductible where
nothing contributed. A $0 building deductible is not a contract that exists.

So the tests pin, in order: the canonical formula, that the naive denominator is
never a candidate, that the 59 no-valid-code tracts are absent rather than coded
zero, and that no fabricated zero reaches any model. The rest pin the
conditioning set, the two scale candidates, and the boundaries the brief drew —
no floor, no threshold, no segmented regression, no spline primary, no automatic
outlier deletion, no arbitrary cutoff.

Artefact checks skip when the diagnostic has not been run.

RUN
---
  python -m pytest tests/test_sq4_building_deductible_diagnostic.py -v
"""

from __future__ import annotations

import ast
import io
import os
import re
import sys

import numpy as np
import pandas as pd
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

_SCRIPT = os.path.join(_ROOT, "scripts",
                       "sq4_building_deductible_final_diagnostic.py")
_TAB = os.path.join(_ROOT, "output", "tables", "sq4", "diagnostics",
                    "building_deductible_final")
_FIG = os.path.join(_ROOT, "output", "figures", "diagnostics",
                    "sq4_building_deductible_final")

with io.open(_SCRIPT, encoding="utf-8") as _fh:
    _SRC_TEXT = _fh.read()
_TREE = ast.parse(_SRC_TEXT)


def _table(name: str) -> pd.DataFrame:
    p = os.path.join(_TAB, name)
    if not os.path.exists(p):
        pytest.skip(f"{name} absent — run the diagnostic first")
    return pd.read_csv(p)


def _fn(name: str) -> ast.FunctionDef:
    return next(n for n in ast.walk(_TREE)
                if isinstance(n, ast.FunctionDef) and n.name == name)


def _body(name: str) -> str:
    return ast.unparse(_fn(name))


def _q(text: str) -> str:
    """Quote-insensitive — ast.unparse normalises to single quotes."""
    return text.replace('"', "'")


def _flat(text: str) -> str:
    """Wrapping and implicit string concatenation collapsed."""
    out = re.sub(r'["\']\s*\n\s*[fr]?["\']', "", text)
    return re.sub(r"\s+", " ", out)


class _Blank(ast.NodeTransformer):
    def visit_Constant(self, node):
        return ast.Constant(value="") if isinstance(node.value, str) else node

    def _strip(self, node):
        b = node.body
        if (b and isinstance(b[0], ast.Expr)
                and isinstance(b[0].value, ast.Constant)
                and isinstance(b[0].value.value, str)):
            node.body = b[1:] or [ast.Pass()]
        return self.generic_visit(node)

    visit_Module = visit_FunctionDef = visit_ClassDef = _strip


def _code_only(text: str = _SRC_TEXT) -> str:
    """Executable source: no comments, no docstrings, no string literals.

    The script explains at length why it fits no segmented regression, uses no
    LOWESS and never promotes the naive denominator; a raw scan would read each
    disclaimer as the offence."""
    return ast.unparse(ast.fix_missing_locations(_Blank().visit(ast.parse(text))))


_CODE = _code_only()


# =============================================================
# 1-4  The denominator — the decision everything rests on
# =============================================================

class TestDenominator:

    def test_the_canonical_outcome_divides_by_n_ded_b(self):
        src = _q(_body("build_frame"))
        assert _q('d["bd_per_policy"] = np.where(ded > 0, num / ded') in src
        assert _q('ded = d["n_ded_b_y1"].astype(float)') in src
        assert _q('num = d["ded_b_sum_y1"].astype(float)') in src

    def test_the_naive_denominator_is_never_a_candidate(self):
        naive = _table("12_naive_denominator_comparison.csv")
        assert not naive["naive_is_a_candidate"].any()
        for spec in ("naive_all_tracts", "naive_valid_code_tracts_only"):
            row = naive[naive["spec"] == spec].iloc[0]
            assert "PROVENANCE ONLY" in str(row["status"])
            assert "NOT a candidate" in str(row["status"])
        canon = naive[naive["spec"] == "canonical"].iloc[0]
        assert canon["status"] == "APPROVED CANDIDATE"
        assert "n_ded_b_y1" in str(canon["denominator"])

    def test_the_two_scale_candidates_use_the_canonical_denominator(self):
        """The naive column exists in the frame but must never reach `_fit`
        except through the explicitly-labelled provenance function."""
        for fn in ("_fit", "functional_form"):
            assert "bd_naive" not in _body(fn), fn
        assert "bd_naive" in _body("naive_comparison")

    def test_zero_valid_code_tracts_are_absent_not_coded_zero(self):
        src = _q(_body("build_frame"))
        assert _q('np.where(ded > 0, num / ded.replace(0, np.nan), np.nan)') in src
        assert "fillna(0" not in src
        a = _table("01_denominator_audit.csv").iloc[0]
        s = _table("02_sample_audit.csv").iloc[0]
        assert int(a["n_tracts_n_ded_b_zero"]) > 0
        assert int(s["excluded_coded_as_zero"]) == 0
        assert (int(s["population_A_nfip_positive"])
                - int(s["population_B_building_deductible_observed"])
                == int(a["n_tracts_n_ded_b_zero"]))

    def test_no_fabricated_zero_reaches_a_candidate_model(self):
        naive = _table("12_naive_denominator_comparison.csv")
        canon = naive[naive["spec"] == "canonical"].iloc[0]
        assert int(canon["n_zero_outcomes_in_sample"]) == 0
        # the naive rows are where the zeros live, and they are labelled
        assert int(naive[naive["spec"] == "naive_all_tracts"]
                   ["n_zero_outcomes_in_sample"].iloc[0]) > 0
        d = _table("03_distribution.csv")
        assert int(d.loc[d["scale"] == "raw dollars",
                         "n_at_or_below_zero"].iloc[0]) == 0

    def test_the_audit_reports_every_required_quantity(self):
        a = _table("01_denominator_audit.csv")
        for col in ("total_policies", "total_n_ded_b",
                    "policies_without_valid_building_code",
                    "share_policies_without_valid_code",
                    "n_tracts_n_ded_b_ne_n_policies", "n_tracts_n_ded_b_zero",
                    "n_fabricated_zeros_under_naive_denominator",
                    "max_abs_diff_canonical_minus_naive",
                    "median_abs_diff_canonical_minus_naive"):
            assert col in a.columns, col

    def test_the_excluded_tracts_are_profiled(self):
        # written into the denominator audit's companion profile
        s = _table("02_sample_audit.csv")
        assert int(s["excluded_n_ded_b_zero"].iloc[0]) > 0
        src = _body("build_frame")
        for col in ("poverty_mean", "median_hh_income", "flood_eal_mean",
                    "owner_occupied_median", "n_policies_median", "top3_states"):
            assert col in src, col


# =============================================================
# 5-9  Sample, controls, inference, weighting
# =============================================================

class TestSpecification:

    _BANNED = ("owner_share", "mortgage_share", "log_pop", "sfha_share",
               "prefirm_share", "FIAR_median", "median_hh_income",
               "cov_sum_y1", "cov_per_policy", "n_ded_b_y1",
               "valid_code_share")

    def test_no_minimum_policy_floor(self):
        s = _table("02_sample_audit.csv").iloc[0]
        assert s["min_policy_floor"] == "none"
        for fn in ("build_frame", "sample_and_distribution", "_fit"):
            src = _body(fn)
            assert "n_policies_y1\"] >=" not in src
            assert "n_policies_y1'] >=" not in src

    def test_it_uses_d1s_control_set(self):
        assert "eq._d1_design(k, list(cols or eq.D1_PRIMARY))" in _SRC_TEXT
        import core_io
        eq = core_io.load_sibling("11_SQ3_equity.py", "_eq_bd_test")
        assert eq.D1_PRIMARY == ["poverty_pct", "log_owner_occ", "flood_eal"]

    def test_a_control_guard_exists_and_is_called(self):
        assert "def _guard" in _SRC_TEXT
        assert "_guard(names)" in _body("_fit")
        g = _body("_guard")
        assert "D1_EXCLUDED_FROM_PRIMARY" in g
        assert "raise AssertionError" in g

    @pytest.mark.parametrize("banned", _BANNED)
    def test_no_forbidden_control_is_a_regressor(self, banned):
        for fn in ("_fit", "functional_form"):
            for node in ast.walk(_fn(fn)):
                if isinstance(node, ast.List):
                    names = [e.value for e in node.elts
                             if isinstance(e, ast.Constant)
                             and isinstance(e.value, str)]
                    assert banned not in names, f"{banned} in {fn}: {names}"

    def test_state_fe_and_county_clustering(self):
        src = _q(_body("_fit"))
        assert _q('county = k["county"].to_numpy()') in src
        assert "cluster=county" in src
        s = _table("02_sample_audit.csv").iloc[0]
        assert s["inference"] == "county-clustered"

    def test_equal_tract_weighting(self):
        s = _table("02_sample_audit.csv").iloc[0]
        assert s["weighting"] == "equal tract"
        code = _code_only(_body("_fit"))
        for banned in ("sqrt(w", "weights=", "* sw", "var_weights"):
            assert banned not in code, banned


# =============================================================
# 10-11  The two scales
# =============================================================

class TestScales:

    def test_the_raw_candidate_uses_raw_dollars(self):
        r = _table("07_raw_ols_candidate.csv").iloc[0]
        assert r["scale"] == "raw dollars"
        assert r["transform"] == "none (raw dollars)"
        assert not bool(r["log1p_used"])
        for col in ("dollars_per_1pp", "dollars_per_10pp", "ci_lo_per_10pp",
                    "ci_hi_per_10pp", "r2", "adj_r2", "fitted_min",
                    "fitted_max", "n_fitted_below_zero_dollars"):
            assert col in _table("07_raw_ols_candidate.csv").columns, col

    def test_the_log_candidate_uses_log_not_log1p(self):
        src = _body("_fit")
        assert "np.log(y_raw) if log else y_raw" in src
        # the CALL, not the word: the row carries a `log1p_used: False` flag
        # whose whole job is to say log1p was not used.
        assert "np.log1p(" not in src
        assert "log1p_used" in src
        lg = _table("08_log_ols_candidate.csv").iloc[0]
        assert lg["transform"] == "log()"
        assert not bool(lg["log1p_used"])
        d = _table("03_distribution.csv")
        assert bool(d.loc[d["scale"] == "raw dollars", "log_safe"].iloc[0])
        assert float(d.loc[d["scale"] == "raw dollars", "min"].iloc[0]) > 0

    def test_the_log_candidate_reports_the_exact_multiplicative_form(self):
        lg = _table("08_log_ols_candidate.csv").iloc[0]
        assert lg["interpretation_formula"] == "100*(exp(10*beta) - 1), exact"
        for col in ("pct_per_1pp", "pct_per_10pp", "pct_per_10pp_ci_lo",
                    "pct_per_10pp_ci_hi"):
            assert col in _table("08_log_ols_candidate.csv").columns, col

    def test_scale_is_not_chosen_on_skewness_or_r2(self):
        rec = _table("14_model_recommendation.csv").iloc[0]
        assert bool(rec["scale_not_chosen_on_skewness_or_r2"])
        assert bool(rec["scale_not_chosen_on_a_count_threshold"])
        # the branch must not read a fit statistic
        body = _body("recommend_model")
        decision = body[body.index("if not same_sign"):body.index("return pd.DataFrame")]
        for banned in ("r2", "aic", "skew", "raw_neg"):
            assert banned not in decision, banned


# =============================================================
# 12-16  Boundaries the brief drew
# =============================================================

class TestForbiddenMethods:

    @pytest.mark.parametrize("banned", [
        "lowess", "loess", "segmented", "breakpoint", "piecewise", "spline",
        "splrep", "UnivariateSpline", "threshold", "hansen", "tobit",
        "censored", "grid_search", "argmin",
    ])
    def test_no_forbidden_method(self, banned):
        assert banned.lower() not in _CODE.lower(), banned

    def test_no_arbitrary_cutoff_decides_the_functional_form(self):
        ff = _table("09_functional_form_comparison.csv")
        assert ff["no_cutoff_applied"].all()
        assert "descriptive" in str(ff["note"].iloc[0]).lower()
        body = _body("recommend_model")
        decision = body[body.index("if not same_sign"):body.index("return pd.DataFrame")]
        for lit in ("0.10", "0.15", "10%", "15%", "gap"):
            assert lit not in decision, lit

    def test_no_observation_is_automatically_removed(self):
        d = _table("10_residual_influence.csv")
        assert (d["observations_removed_from_candidate"] == 0).all()
        assert (d["removal_policy"] == "NO observation is removed").all()
        # the influence refit is a labelled sensitivity, not a candidate
        src = _body("influence_sensitivity")
        assert "DIAGNOSTIC" in src
        assert "nothing is\n    dropped" in src or "nothing is" in src

    def test_residual_normality_is_not_a_criterion(self):
        d = _table("10_residual_influence.csv")
        assert d["normality_note"].str.contains("NOT required").all()

    def test_both_scales_get_the_full_functional_form_comparison(self):
        ff = _table("09_functional_form_comparison.csv")
        assert set(ff["scale"]) == {"raw", "log"}
        assert set(ff["form"]) == {"linear", "quadratic", "decile"}
        assert len(ff) == 6


# =============================================================
# 17-19  Heaping, tiers, provenance labelling
# =============================================================

class TestHeapingAndTiers:

    def test_the_common_deductible_masses_are_reported(self):
        c = _table("04_common_values.csv")
        std = c[c["kind"] == "standard NFIP amount"]
        assert set(std["value"]) == {500., 1000., 1250., 1500., 2000., 2500.,
                                     5000., 10000.}
        assert (c["kind"] == "top-10 observed").sum() == 10
        assert (std["share"] >= 0).all()

    def test_the_tiers_are_descriptive_only(self):
        t = _table("11_deductible_tiers_by_poverty.csv")
        assert not t["is_ordinal_model"].any()
        assert "no ordinal" in str(t["note"].iloc[0]).lower()
        assert len(t) == 10
        shares = t[[c for c in t.columns if c.startswith("share_")]].sum(axis=1)
        assert np.allclose(shares, 1.0, atol=1e-9)

    def test_the_naive_comparison_is_labelled_provenance_only(self):
        n = _table("12_naive_denominator_comparison.csv")
        assert "demonstrate why n_ded_b is the correct denominator" in \
            str(n["purpose"].iloc[0])
        assert not n["naive_is_a_candidate"].any()

    def test_the_distribution_reports_skew_and_kurtosis_on_both_scales(self):
        d = _table("03_distribution.csv")
        assert set(d["scale"]) == {"raw dollars", "log dollars"}
        for col in ("mean", "median", "p1", "p5", "p25", "p75", "p95", "p99",
                    "min", "max", "skewness", "kurtosis_excess"):
            assert col in d.columns, col


# =============================================================
# 20  Missing-code selection
# =============================================================

class TestMissingCodeSelection:

    def test_it_is_assessed_by_poverty_decile(self):
        m = _table("13_missing_code_selection.csv")
        assert len(m) == 10
        for col in ("mean_valid_code_share", "share_tracts_with_any_missing",
                    "n_tracts_zero_valid_code", "median_hh_income",
                    "valid_code_share_span_across_deciles", "assessment"):
            assert col in m.columns, col

    def test_the_span_is_quantified_rather_than_asserted(self):
        m = _table("13_missing_code_selection.csv").iloc[0]
        span = float(m["valid_code_share_span_across_deciles"])
        assert 0.0 <= span <= 1.0
        assert "span across" in str(m["assessment"])


# =============================================================
# 21-25  Diagnostic-only discipline
# =============================================================

class TestDiagnosticOnly:

    def test_the_write_guard_exists_and_runs(self):
        assert "def assert_diagnostic_only" in _SRC_TEXT
        assert "assert_diagnostic_only()" in _body("main")
        assert "DIAGNOSTIC-ONLY VIOLATION" in _body("assert_diagnostic_only")

    def test_every_write_goes_through_the_guarded_helpers(self):
        for node in ast.walk(_TREE):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr in ("to_csv", "savefig", "to_parquet")):
                holders = [f.name for f in ast.walk(_TREE)
                           if isinstance(f, ast.FunctionDef)
                           and node in list(ast.walk(f))]
                assert {"_save", "_savefig"} & set(holders), ast.unparse(node)

    def test_the_sq4_stages_are_imported_read_only(self):
        assert 'eq = core_io.load_sibling("11_SQ3_equity.py"' in _SRC_TEXT
        assert 'rb = core_io.load_sibling("11b_SQ3_robustness.py"' in _SRC_TEXT
        for banned in ("eq.D1_PRIMARY.append", "eq.D1_PRIMARY +=", "setattr(eq",
                       "setattr(rb", "eq.METRICS ="):
            assert banned not in _SRC_TEXT, banned

    def test_the_sq4_sources_never_read_this_script_or_its_artefacts(self):
        """The diagnostic must not become an input to the primary stages.

        UPDATED after the 2026-08-13 implementation. The original form asserted
        that 12 and 12b mention nothing from here at all — true while the
        diagnostic stood alone, wrong once the outcome was implemented: 12 now
        carries `bd_per_policy` as its own column and NAMES this script in its
        provenance string, which is exactly what a provenance string is for.

        What must still hold is the thing that assertion was standing in for:
        neither stage imports this script, reads its tables, or takes a number
        from it. They recompute."""
        diag_dir = "output/tables/sq4/diagnostics"
        for f in ("src/11_SQ3_equity.py", "src/11b_SQ3_robustness.py"):
            with io.open(os.path.join(_ROOT, f), encoding="utf-8") as fh:
                raw = fh.read()
            # Parse the ORIGINAL text. Normalising os.sep first turns Windows
            # backslash line-continuations into "/" and the source stops
            # parsing; the separator swap is only for the path comparisons.
            code = _code_only(raw).replace(os.sep, "/")
            text = raw.replace(os.sep, "/")
            assert "building_deductible_final" not in code, f
            assert diag_dir not in code, f
            assert "sq4_building_deductible_final_diagnostic" not in code, f
            assert "bd_naive" not in text, f
            # the only permitted mention is the provenance string
            for line in text.splitlines():
                if "sq4_building_deductible_final_diagnostic" in line:
                    assert ("provenance" in line.lower()
                            or line.lstrip().startswith("#")), line.strip()

    def test_no_hypothesis_is_created(self):
        low = _CODE.lower()
        for banned in ("h6c", "hypothesis_verdict", "states_hypothesis"):
            assert banned not in low, banned
        assert "no hypothesis" in _SRC_TEXT.lower()

    def test_the_artefacts_landed_where_they_should(self):
        if not os.path.isdir(_TAB):
            pytest.skip("diagnostic not run")
        for name in os.listdir(_TAB):
            assert name.endswith(".csv"), name
        if os.path.isdir(_FIG):
            for name in os.listdir(_FIG):
                assert name.endswith(".png"), name

    def test_every_figure_is_stamped(self):
        assert 'TAG = "DIAGNOSTIC — NOT A THESIS FIGURE"' in _SRC_TEXT
        assert "TAG" in _body("_savefig")
        for f in ("building_deductible_distribution.png",
                  "building_deductible_poverty_relationship.png",
                  "building_deductible_within_state.png",
                  "building_deductible_tiers.png"):
            assert f'_savefig(fig, "{f}")' in _SRC_TEXT, f
        assert "building_deductible_model_diagnostics_" in _SRC_TEXT

    def test_both_recommendations_are_the_agents(self):
        for name, letters in (("14_model_recommendation.csv", "ABCD"),
                              ("15_outcome_role_recommendation.csv", "ABC")):
            r = _table(name).iloc[0]
            assert bool(r["is_agent_recommendation_only"])
            assert bool(r["author_decides"])
            assert str(r["recommendation"])[0] in letters


# =============================================================
# Arithmetic the report quotes
# =============================================================

class TestReportedArithmetic:

    def test_decile_counts_sum_to_the_sample(self):
        dec = _table("05_poverty_deciles.csv")
        s = _table("02_sample_audit.csv")
        assert int(dec["n"].sum()) == int(s["n"].iloc[0])

    def test_the_ten_pp_effect_is_ten_times_the_one_pp_effect(self):
        r = _table("07_raw_ols_candidate.csv").iloc[0]
        assert np.isclose(float(r["dollars_per_10pp"]),
                          10.0 * float(r["dollars_per_1pp"]), rtol=1e-12)

    def test_the_two_scales_agree_in_sign(self):
        raw = _table("07_raw_ols_candidate.csv").iloc[0]
        lg = _table("08_log_ols_candidate.csv").iloc[0]
        assert np.sign(raw["dollars_per_10pp"]) == np.sign(lg["pct_per_10pp"])
        assert int(raw["n"]) == int(lg["n"])

    def test_the_recommendation_records_the_counter_argument(self):
        rec = _table("14_model_recommendation.csv").iloc[0]
        assert str(rec["named_robustness"]).strip() != ""
        assert "counter_argument_to_the_recommendation" in \
            _table("14_model_recommendation.csv").columns
        assert len(str(rec["counter_argument_to_the_recommendation"])) > 40
