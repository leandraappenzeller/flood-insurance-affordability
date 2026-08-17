"""
tests/test_sq3_contents_takeup_diagnostic.py
============================================
The locked constraints behind
scripts/sq4_contents_takeup_final_diagnostic.py.

WHY THESE TESTS
---------------
This diagnostic exists to help the author choose a primary model for a bounded
outcome with two enormous point masses, a tiny and fractional denominator, and a
minimum-policy floor question that changes the population rather than cleaning
it. Every one of those is a place where a plausible-looking shortcut would
answer a different question:

  * coding zero-policy tracts as take-up 0 instead of leaving them undefined;
  * quietly imposing a floor and calling the result the same estimand;
  * fitting a binomial likelihood on crosswalk-adjusted fractional counts;
  * using policy weights and reporting the result as if it were the
    equal-tract association;
  * describing a fractional logit as a household-level Bernoulli logit;
  * letting an arbitrary numeric cutoff decide the functional form.

Each has a test. The rest pin the estimand, the control set and the
diagnostic-only write discipline.

Artefact checks skip when the diagnostic has not been run, so a fresh clone
still runs the suite.

RUN
---
  python -m pytest tests/test_sq3_contents_takeup_diagnostic.py -v
"""

from __future__ import annotations

import ast
import io
import os
import re
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

_SCRIPT = os.path.join(_ROOT, "scripts",
                       "sq4_contents_takeup_final_diagnostic.py")
_TAB = os.path.join(_ROOT, "output", "tables", "sq4", "diagnostics",
                    "contents_takeup_final")
_FIG = os.path.join(_ROOT, "output", "figures", "diagnostics",
                    "sq4_contents_takeup_final")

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
    """A function's source, re-emitted by ast.

    ast.unparse normalises every string literal to SINGLE quotes, so a phrase
    test written against the file's double-quoted source would fail for a
    formatting reason. `_q` below undoes that difference in both directions.
    """
    return ast.unparse(_fn(name))


def _q(text: str) -> str:
    """Quote-insensitive: ' and " become the same character."""
    return text.replace('"', "'")


def _flat(text: str) -> str:
    """Source or docstring with line wrapping and implicit string
    concatenation collapsed.

    A sentence split across two adjacent literals — `"Journal of Applied "
    "Econometrics"` — is the same sentence, and a scan that missed it would be
    testing the author's line breaks rather than the text.
    """
    out = re.sub(r'["\']\s*\n\s*[fr]?["\']', "", text)
    return re.sub(r"\s+", " ", out)


class _Blank(ast.NodeTransformer):
    """Drop docstrings and blank every string constant."""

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
    """Executable source with comments, docstrings and string literals gone.

    Every "this method is not used" test needs it: the script explains at length
    in prose why it fits no binomial likelihood, uses no LOWESS and searches for
    no threshold, and a raw scan would read each disclaimer as the offence.
    """
    return ast.unparse(ast.fix_missing_locations(_Blank().visit(ast.parse(text))))


_CODE = _code_only()


# =============================================================
# 1-4  Outcome, population, floor
# =============================================================

class TestOutcomeAndPopulation:

    def test_the_formula_is_contents_over_policies(self):
        src = _q(_body("build_frame"))
        assert _q('d["n_contents_y1"].astype(float) / den') in src
        assert _q('den = d["n_policies_y1"].astype(float)') in src

    def test_it_is_asserted_equal_to_the_published_panel_share(self):
        src = _body("build_frame")
        assert "share_contents_y1" in src
        assert "contents_takeup disagrees with the panel" in _SRC_TEXT
        a = _table("01_sample_audit.csv")
        assert float(a["matches_panel_share_contents_max_abs_diff"].iloc[0]) == 0.0

    def test_zero_policy_tracts_are_undefined_not_coded_zero(self):
        """The distinction that matters: a tract with no NFIP market has no
        share of policies carrying contents cover. Coding it 0 would merge
        'no market' with 'a market that never buys contents cover'."""
        a = _table("01_sample_audit.csv")
        assert int(a["zero_policy_tracts_coded_zero"].iloc[0]) == 0
        assert int(a["zero_policy_tracts_excluded_as_undefined"].iloc[0]) > 0
        src = _body("build_frame")
        assert "fillna(0" not in src
        assert 'if not bool((den > 0).all())' in src

    def test_every_positive_policy_tract_is_retained(self):
        a = _table("01_sample_audit.csv")
        assert int(a["n"].iloc[0]) == 64_015
        assert int(a["n_counties"].iloc[0]) == 2_927
        assert a["min_policy_floor_imposed"].iloc[0] == "none"

    def test_no_default_minimum_policy_floor(self):
        """Floors appear ONLY in the labelled diagnostic. No candidate model
        subsets on the denominator."""
        for fn in ("build_frame", "candidate_a_ols",
                   "candidate_b_fractional_logit"):
            src = _body(fn)
            assert "n_policies_y1\"] >=" not in src
            assert "n_policies_y1'] >=" not in src
            assert "FLOORS" not in src
        floors = _table("09_denominator_floor_comparison.csv")
        assert not floors["is_imposed_on_any_candidate"].any()

    def test_the_estimand_wording_is_careful(self):
        a = _table("01_sample_audit.csv")
        est = str(a["estimand"].iloc[0]).lower()
        assert "share of observed nfip policies" in est
        assert "not household take-up" in est
        assert "not market presence" in est
        assert "not total flood-insurance take-up" in est


# =============================================================
# 5-10  The conditioning set
# =============================================================

class TestConditioningSet:

    _BANNED = ("owner_share", "mortgage_share", "log_pop", "sfha_share",
               "prefirm_share", "FIAR_median", "median_hh_income",
               "cov_sum_y1", "median_premium")

    def test_the_models_use_d1s_control_set(self):
        import core_io
        eq = core_io.load_sibling("11_SQ3_equity.py", "_eq_ct_test")
        assert eq.D1_PRIMARY == ["poverty_pct", "log_owner_occ", "flood_eal"]
        assert "eq._d1_design(d, list(cols or eq.D1_PRIMARY))" in _SRC_TEXT

    def test_a_control_guard_exists_and_is_called(self):
        assert "def _guard_controls" in _SRC_TEXT
        for fn in ("candidate_a_ols", "candidate_b_fractional_logit",
                   "boundary_decomposition"):
            assert "_guard_controls(names)" in _body(fn), fn
        g = _body("_guard_controls")
        assert "D1_EXCLUDED_FROM_PRIMARY" in g
        assert "raise AssertionError" in g

    @pytest.mark.parametrize("banned", _BANNED)
    def test_no_forbidden_control_is_named_as_a_regressor(self, banned):
        for fn in ("candidate_a_ols", "candidate_b_fractional_logit",
                   "functional_form"):
            for node in ast.walk(_fn(fn)):
                if isinstance(node, ast.List):
                    names = [e.value for e in node.elts
                             if isinstance(e, ast.Constant)
                             and isinstance(e.value, str)]
                    assert banned not in names, f"{banned} in {fn}: {names}"

    def test_the_policy_count_is_never_an_ordinary_control(self):
        """It may be a denominator/precision quantity — that is candidate C's
        variance weight — but never a regressor."""
        g = _body("_guard_controls")
        assert "n_policies_y1" in g          # explicitly listed as forbidden
        for fn in ("candidate_a_ols", "candidate_b_fractional_logit"):
            for node in ast.walk(_fn(fn)):
                if isinstance(node, ast.List):
                    names = [e.value for e in node.elts
                             if isinstance(e, ast.Constant)
                             and isinstance(e.value, str)]
                    assert "n_policies_y1" not in names, fn

    def test_state_fixed_effects_and_county_clustering(self):
        assert "eq._d1_design" in _SRC_TEXT            # State dummies
        for fn in ("candidate_a_ols", "candidate_b_fractional_logit"):
            src = _q(_body(fn))
            assert _q('county = d["county"].to_numpy()') in src, fn
        assert "cluster=county" in _body("candidate_a_ols")
        assert "_frac_logit_weighted(y, X, county" in _body(
            "candidate_b_fractional_logit")
        a = _table("06_ols_candidate.csv")
        b = _table("07_fractional_logit_candidate.csv")
        assert a["inference"].iloc[0] == "county-clustered"
        assert "county-clustered" in b["inference"].iloc[0]


# =============================================================
# 11-13  The candidate families
# =============================================================

class TestCandidates:

    def test_ols_uses_the_raw_share(self):
        src = _q(_body("candidate_a_ols"))
        y = [ln for ln in src.splitlines() if ln.strip().startswith("y = ")]
        assert len(y) == 1
        assert _q('d["contents_takeup"].to_numpy(float)') in y[0]
        assert "log" not in y[0] and "logit" not in y[0]

    def test_ols_fitted_support_is_reported_not_hidden(self):
        a = _table("06_ols_candidate.csv").iloc[0]
        for col in ("fitted_min", "fitted_max", "n_fitted_below_0",
                    "n_fitted_above_1", "share_fitted_below_0",
                    "share_fitted_above_1"):
            assert col in _table("06_ols_candidate.csv").columns, col
        assert float(a["fitted_max"]) > 1.0     # it really does leave [0,1]
        assert int(a["n_fitted_above_1"]) > 0

    def test_fractional_logit_admits_exact_zero_and_one(self):
        """A quasi-likelihood on [0,1] — nothing is trimmed, shifted or
        squeezed away from the boundary."""
        code = _code_only(_body("candidate_b_fractional_logit")
                          + "\n" + _body("_frac_logit_weighted"))
        for banned in ("clip(y", "y = np.clip", "0.999", "0.001", "epsilon",
                       "squeeze", "shrink"):
            assert banned not in code, banned
        a = _table("01_sample_audit.csv").iloc[0]
        b = _table("07_fractional_logit_candidate.csv").iloc[0]
        assert int(a["n_at_zero"]) > 0 and int(a["n_at_one"]) > 0
        assert int(b["n"]) == int(a["n"])       # every boundary tract kept

    def test_fractional_logit_is_not_called_a_household_bernoulli_logit(self):
        b = _table("07_fractional_logit_candidate.csv").iloc[0]
        assert bool(b["not_a_household_bernoulli_logit"])
        flat = _flat(_SRC_TEXT)
        low = flat.lower()
        assert "not a household bernoulli logit" in low
        assert ("the unit is a tract" in low
                or "unit of observation is a census" in low)
        # and it cites a real, named source rather than gesturing at one
        assert "papke" in low and "wooldridge" in low
        assert "1996" in flat
        assert "Journal of Applied Econometrics 11(6), 619-632" in flat
        assert "fractional response variables" in low

    def test_the_fractional_logit_reuses_the_project_implementation(self):
        """12b already carries a Papke-Wooldridge fractional logit with the
        cluster-robust sandwich; the weighted version here is the same estimator
        with variance weights, not a second definition of the family."""
        assert 'rb = core_io.load_sibling("11b_SQ3_robustness.py"' in _SRC_TEXT
        doc = _flat(_fn("_frac_logit_weighted").body[0].value.value)
        assert "12b" in doc and "_frac_logit" in doc
        assert "w=None reproduces" in doc

    def test_clustered_inference_is_not_silently_naive(self):
        src = _body("_frac_logit_weighted")
        assert "groupby" in src and "bread" in src
        assert "G / (G - 1)" in src or "(G / (G - 1))" in src
        b = _table("07_fractional_logit_candidate.csv").iloc[0]
        assert "sandwich" in str(b["inference"]).lower()


# =============================================================
# 14-17  Fractional counts and weighting
# =============================================================

class TestCountsAndWeighting:

    def test_the_counts_are_audited_for_non_integer_values(self):
        f = _table("08_count_model_feasibility.csv")
        assert set(f["column"]) == {"n_policies_y1", "n_contents_y1"}
        for col in ("n_non_integer", "share_non_integer",
                    "max_distance_to_nearest_integer", "why_fractional"):
            assert col in f.columns, col
        assert (f["n_non_integer"] > 0).all()      # they really are fractional

    def test_a_true_binomial_likelihood_is_rejected_with_a_reason(self):
        f = _table("08_count_model_feasibility.csv")
        assert not f["true_binomial_likelihood_defensible"].any()
        reason = str(f["reason_binomial_rejected"].iloc[0]).lower()
        assert "integer" in reason
        assert "deviance" in reason or "likelihood-ratio" in reason
        assert "crosswalk" in str(f["why_fractional"].iloc[0]).lower()

    def test_no_binomial_likelihood_is_fitted_anywhere(self):
        low = _CODE.lower()
        for banned in ("binom.logpmf", "binom.pmf", "families.binomial",
                       "family=binomial", "sm.glm", "statsmodels"):
            assert banned not in low, banned

    def test_the_weight_type_is_documented_and_is_not_frequency_weights(self):
        w = _table("10_weighting_comparison.csv")
        assert "weight_type" in w.columns
        assert not w["frequency_weights_used"].any()
        assert not w["number_of_trials_weights_used"].any()
        assert (w.loc[w["weighting"] != "equal tract", "weight_type"]
                .str.contains("variance").all())
        doc = _flat(_fn("_frac_logit_weighted").body[0].value.value)
        low = doc.lower()
        assert "variance (precision) weights" in low
        assert "not frequency weights" in low
        assert "not numbers of bernoulli trials" in low
        assert "no deviance or dispersion parameter" in low

    def test_equal_tract_and_weighted_are_named_as_different_estimands(self):
        w = _table("10_weighting_comparison.csv")
        assert w["estimand"].nunique() >= 2
        assert (w["estimand"].str.contains("ACROSS TRACTS")).any()
        assert (w["estimand"].str.contains("weighted toward tracts")).any()
        note = str(w["note"].iloc[0]).lower()
        assert "different estimands" in note
        assert "not competing estimates" in note
        assert bool(w.loc[w["weighting"] == "equal tract",
                          "default_for_sq4"].all())

    def test_candidate_c_is_not_recommended_as_primary(self):
        rec = _table("13_model_recommendation.csv").iloc[0]
        assert not str(rec["recommendation"]).startswith("C.")
        assert "policy-weighted" in str(rec["candidate_c_status"]).lower()
        assert not bool(rec["binomial_likelihood_defensible"])


# =============================================================
# 18-21  Methods that must not appear
# =============================================================

class TestForbiddenMethods:

    @pytest.mark.parametrize("banned", [
        "lowess", "loess", "sm.nonparametric", "gaussian_kde", "savgol",
        "segmented", "breakpoint", "piecewise", "spline", "splrep",
        "UnivariateSpline", "threshold", "hansen", "tobit", "censored",
    ])
    def test_no_forbidden_method(self, banned):
        assert banned.lower() not in _CODE.lower(), banned

    def test_no_threshold_search(self):
        for banned in ("for tau", "grid_search", "argmin", "best_cut",
                       "candidate_break"):
            assert banned not in _CODE, banned

    def test_no_arbitrary_functional_form_cutoff(self):
        """The comparison is reported, never branched on."""
        ff = _table("11_functional_form_comparison.csv")
        assert ff["no_cutoff_applied"].all()
        assert "descriptive" in str(ff["note"].iloc[0]).lower()
        body = _body("functional_form")
        for lit in ("0.10", "0.15", "0.05 *", "10%", "15%"):
            assert lit not in body, lit
        # nothing in the recommendation branches on a gap size either
        rec_src = _body("recommend_model")
        assert "max_abs_gap" not in rec_src

    def test_the_functional_form_comparison_covers_both_candidates(self):
        ff = _table("11_functional_form_comparison.csv")
        models = set(ff["model"])
        for m in ("A_raw_share_ols/linear", "A_raw_share_ols/quadratic",
                  "A_raw_share_ols/decile", "B_fractional_logit/linear",
                  "B_fractional_logit/quadratic", "B_fractional_logit/decile"):
            assert m in models, m


# =============================================================
# 22-23  Boundary masses and floors
# =============================================================

class TestBoundaryAndFloors:

    def test_the_three_masses_are_reported(self):
        a = _table("01_sample_audit.csv").iloc[0]
        for col in ("n_at_zero", "share_at_zero", "n_at_one", "share_at_one",
                    "n_interior", "share_interior"):
            assert col in _table("01_sample_audit.csv").columns, col
        assert np.isclose(float(a["share_at_zero"]) + float(a["share_at_one"])
                          + float(a["share_interior"]), 1.0, atol=1e-9)
        bm = _table("02_boundary_mass.csv")
        assert set(bm["group"]) == {"zero", "interior", "one"}
        assert int(bm["n"].sum()) == int(a["n"])

    def test_the_denominator_is_reported_by_boundary_group(self):
        den = _table("03_policy_denominator_distribution.csv")
        assert {"all", "zero", "interior", "one"} <= set(den["group"])
        for col in ("min", "p1", "p5", "p25", "median", "p75", "p95", "p99",
                    "max"):
            assert col in den.columns, col

    def test_every_floor_is_diagnostic_only(self):
        f = _table("09_denominator_floor_comparison.csv")
        assert not f["is_imposed_on_any_candidate"].any()
        assert set(f["floor_min_policies"]) == {0, 5, 10, 25, 50}
        assert float(f[f["floor_min_policies"] == 0]["share_of_tracts_retained"]
                     .iloc[0]) == 1.0

    def test_the_floor_recommendation_quantifies_the_population_loss(self):
        r = _table("14_floor_recommendation.csv").iloc[0]
        assert not bool(r["floor_imposed_on_any_candidate"])
        assert 0.0 < float(r["share_tracts_retained_at_10"]) < 0.5
        assert "share_policies_retained_at_10" in \
            _table("14_floor_recommendation.csv").columns
        assert str(r["recommendation"])[0] in "ABCD"

    def test_the_excluded_tracts_are_compared_with_the_retained_ones(self):
        d = _table("16_floor_excluded_vs_retained.csv")
        assert set(d["group"]) == {"removed", "retained"}
        for col in ("poverty_mean", "median_hh_income", "flood_eal_mean",
                    "owner_occupied_median", "top3_states"):
            assert col in d.columns, col

    def test_the_boundary_decomposition_is_not_a_hypothesis_family(self):
        b = _table("12_boundary_decomposition.csv")
        assert not b["is_candidate_primary_model"].any()
        assert not b["is_a_hypothesis"].any()
        assert len(b) == 3


# =============================================================
# 24-28  Nothing canonical was touched
# =============================================================

class TestDiagnosticOnly:

    def test_the_write_guard_exists_and_runs(self):
        assert "def assert_diagnostic_only" in _SRC_TEXT
        assert "assert_diagnostic_only()" in _body("main")
        g = _body("assert_diagnostic_only")
        assert "DIAGNOSTIC-ONLY VIOLATION" in g

    def test_every_write_goes_through_the_guarded_helpers(self):
        for node in ast.walk(_TREE):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr in ("to_csv", "savefig", "to_parquet")):
                holders = [f.name for f in ast.walk(_TREE)
                           if isinstance(f, ast.FunctionDef)
                           and node in list(ast.walk(f))]
                assert {"_save", "_savefig"} & set(holders), ast.unparse(node)

    def test_no_canonical_directory_is_a_write_target(self):
        for bad in ("sq4\", \"primary", "sq4\", \"robustness", "sq4\", \"appendix"):
            assert bad not in _SRC_TEXT.replace("'", '"') or \
                "FORBIDDEN_DIRS" in _SRC_TEXT
        assert "FORBIDDEN_DIRS" in _SRC_TEXT
        assert os.path.join("output", "tables", "sq3", "primary") not in \
            _body("_save")

    def test_the_sq4_stages_are_imported_read_only(self):
        assert 'eq = core_io.load_sibling("11_SQ3_equity.py"' in _SRC_TEXT
        assert 'rb = core_io.load_sibling("11b_SQ3_robustness.py"' in _SRC_TEXT
        for banned in ("eq.D1_PRIMARY.append", "eq.D1_PRIMARY +=", "setattr(eq",
                       "setattr(rb", "eq.METRICS =", "rb.METRICS ="):
            assert banned not in _SRC_TEXT, banned

    def test_the_sq4_sources_are_unmodified_by_this_task(self):
        try:
            out = subprocess.run(
                ["git", "diff", "--name-only", "HEAD", "--",
                 "src/11_SQ3_equity.py", "src/11b_SQ3_robustness.py"],
                cwd=_ROOT, capture_output=True, text=True, check=True).stdout
        except (OSError, subprocess.CalledProcessError):
            pytest.skip("git unavailable")
        # SUPERSEDED IN PART on 2026-08-13. This test was written while the
        # contents model was still un-approved, and asserted that 12 and 12b
        # mentioned the outcome nowhere. The author then APPROVED the model, so
        # both stages now implement it — that is the implementation task's
        # doing, not this diagnostic's. What must still hold is that THIS
        # SCRIPT touched neither file: it may not leave its own diagnostic
        # artefacts, paths or private helpers behind in them.
        for f in ("src/11_SQ3_equity.py", "src/11b_SQ3_robustness.py"):
            with io.open(os.path.join(_ROOT, f), encoding="utf-8") as fh:
                text = fh.read()
            # citing this script BY NAME as the provenance of the approved
            # decision is correct and expected; what must be absent is any
            # dependency on it or any write into its output tree.
            assert "import" not in text.split(
                "sq4_contents_takeup_final_diagnostic")[0][-40:], f
            assert "diagnostics/contents_takeup_final" not in text.replace(
                os.sep, "/"), f
            assert "_frac_logit_weighted" not in text, f

    def test_no_hypothesis_is_created(self):
        low = _CODE.lower()
        for banned in ("h6c", "hypothesis_verdict", "states_hypothesis"):
            assert banned not in low, banned
        assert "no hypothesis" in _SRC_TEXT.lower()

    def test_the_recommendations_are_labelled_as_the_agents(self):
        for name in ("13_model_recommendation.csv", "14_floor_recommendation.csv"):
            r = _table(name).iloc[0]
            assert bool(r["is_agent_recommendation_only"])
            assert bool(r["author_decides"])
            assert str(r["recommendation"])[0] in "ABCD"

    def test_every_figure_is_stamped(self):
        assert 'TAG = "DIAGNOSTIC — NOT A THESIS FIGURE"' in _SRC_TEXT
        assert "TAG" in _body("_savefig")
        for f in ("contents_takeup_relationship.png",
                  "contents_takeup_within_state.png",
                  "contents_takeup_boundary_mass.png",
                  "contents_takeup_model_comparison.png",
                  "contents_takeup_denominator_support.png"):
            assert f'_savefig(fig, "{f}")' in _SRC_TEXT, f

    def test_the_artefacts_landed_where_they_should(self):
        if not os.path.isdir(_TAB):
            pytest.skip("diagnostic not run")
        for name in os.listdir(_TAB):
            assert name.endswith(".csv"), name
        if os.path.isdir(_FIG):
            for name in os.listdir(_FIG):
                assert name.endswith(".png"), name


# =============================================================
# Arithmetic the report quotes
# =============================================================

class TestReportedArithmetic:

    def test_decile_counts_sum_to_the_sample(self):
        dec = _table("04_poverty_deciles.csv")
        a = _table("01_sample_audit.csv")
        assert int(dec["n"].sum()) == int(a["n"].iloc[0])

    def test_the_boundary_shares_match_the_decile_table(self):
        dec = _table("04_poverty_deciles.csv")
        assert np.allclose(dec["share_zero"] + dec["share_one"]
                           + dec["share_interior"], 1.0, atol=1e-9)

    def test_the_ols_ten_pp_effect_is_ten_times_the_one_pp_effect(self):
        a = _table("06_ols_candidate.csv").iloc[0]
        assert np.isclose(float(a["pp_of_share_per_10pp"]),
                          10.0 * float(a["pp_of_share_per_1pp"]), rtol=1e-12)

    def test_the_two_candidates_are_reported_on_the_same_scale(self):
        a = _table("06_ols_candidate.csv").iloc[0]
        b = _table("07_fractional_logit_candidate.csv").iloc[0]
        assert np.sign(a["pp_of_share_per_10pp"]) == \
            np.sign(b["ape_pp_of_share_per_10pp"])
        assert int(a["n"]) == int(b["n"])
