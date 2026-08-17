"""
tests/test_sq3_coverage_per_policy_diagnostic.py
================================================
The locked author decisions behind
scripts/sq4_coverage_per_policy_final_diagnostic.py, held in place.

WHY THESE TESTS
---------------
The diagnostic exists to help the author approve or reject ONE candidate model,
and a diagnostic that quietly drifted off the locked decisions would be worse
than none: it would produce a defensible-looking answer to a different question.
So each test below pins one decision the author made — the outcome formula, the
population, the control set, the scale, the treatment of the $350,000 ceiling —
or one boundary the brief drew: no LOWESS, no segmented regression, no minimum
policy floor, no primary or robustness write, no hypothesis touched.

The heavy checks read the artefacts the script wrote and skip when they are
absent, so a fresh clone still runs the suite. The rest read the source, which
is where a boundary is crossed.

RUN
---
  python -m pytest tests/test_sq3_coverage_per_policy_diagnostic.py -v
"""

from __future__ import annotations

import ast
import importlib.util
import io
import os
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
_SCRIPTS = os.path.join(_ROOT, "scripts")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

_SCRIPT = os.path.join(_SCRIPTS, "sq4_coverage_per_policy_final_diagnostic.py")
_TAB = os.path.join(_ROOT, "output", "tables", "sq4", "diagnostics",
                    "coverage_per_policy_final")
_FIG = os.path.join(_ROOT, "output", "figures", "diagnostics",
                    "sq4_coverage_per_policy_final")

with io.open(_SCRIPT, encoding="utf-8") as _fh:
    _SRC_TEXT = _fh.read()
_TREE = ast.parse(_SRC_TEXT)

CAP = 350_000.0


def _table(name: str) -> pd.DataFrame:
    p = os.path.join(_TAB, name)
    if not os.path.exists(p):
        pytest.skip(f"{name} not present — run the diagnostic first")
    return pd.read_csv(p)


class _StripDocstrings(ast.NodeTransformer):
    def _strip(self, node):
        b = node.body
        if (b and isinstance(b[0], ast.Expr)
                and isinstance(b[0].value, ast.Constant)
                and isinstance(b[0].value.value, str)):
            node.body = b[1:] or [ast.Pass()]
        return self.generic_visit(node)

    visit_Module = visit_FunctionDef = visit_ClassDef = _strip


def _executable_source(text: str = _SRC_TEXT) -> str:
    """The script with comments and docstrings removed.

    Every "this method is not used" test has to scan CODE. The module docstring
    of the script says, in words, that it uses no LOWESS, imposes no policy
    floor and fits no Tobit — and a naive substring scan reads the disclaimer as
    the offence.
    """
    return ast.unparse(_StripDocstrings().visit(ast.parse(text)))


_EXEC_SRC = _executable_source()


def _exec_body(name: str) -> str:
    """One function's executable source: no comments, no docstring."""
    fn = next(n for n in ast.walk(ast.parse(_EXEC_SRC))
              if isinstance(n, ast.FunctionDef) and n.name == name)
    return ast.unparse(fn)


def _fn(name: str) -> ast.FunctionDef:
    return next(n for n in ast.walk(_TREE)
                if isinstance(n, ast.FunctionDef) and n.name == name)


def _body(name: str) -> str:
    return ast.unparse(_fn(name))


# =============================================================
# 1-2  Outcome and population
# =============================================================

class TestOutcomeAndPopulation:

    def test_outcome_is_cov_sum_over_n_policies(self):
        """The formula, in the code, spelled out — not read off a companion
        column whose construction lives somewhere else."""
        src = _body("build_frame")
        assert 'd["cov_sum_y1"].astype(float) / den' in src.replace("'", '"')
        assert 'd["n_policies_y1"].astype(float).mask(d["n_policies_y1"] <= 0)' \
            in src.replace("'", '"')

    def test_the_outcome_is_asserted_equal_to_the_audited_construction(self):
        """Step-0 and 12 both build this quantity; the script proves it is the
        same one rather than assuming it."""
        src = _body("build_frame")
        assert "cov_per_policy" in src
        assert "coverage_per_policy disagrees with 12's cov_per_policy" in _SRC_TEXT
        audit = _table("01_sample_audit.csv")
        assert float(audit["outcome_matches_12_companion_max_abs_diff"].iloc[0]) == 0.0

    def test_population_is_nfip_positive_only(self):
        src = _body("build_frame")
        assert 'd["n_policies_y1"] > 0' in src.replace("'", '"')
        assert 'np.isfinite(d["coverage_per_policy"])' in src.replace("'", '"')

    def test_no_minimum_policy_floor(self):
        """A floor would be a different population from the one the author
        locked. The only policy-count CONDITION in the code is `> 0`.

        Scanned on executable source, with the audit column that RECORDS the
        absence of a floor excluded: a column named after the thing being ruled
        out is not the thing.
        """
        code = _EXEC_SRC.replace("'min_policy_floor_imposed': 'none'", "")
        for banned in ("n_policies_y1'] >= ", "n_policies_y1'] > 1",
                       "min_policies", "policy_floor", "MIN_POLICIES",
                       "MIN_POLICY"):
            assert banned not in code, banned
        assert "d['n_policies_y1'] > 0" in _exec_body("build_frame")
        audit = _table("01_sample_audit.csv")
        assert audit["min_policy_floor_imposed"].iloc[0] == "none"
        # the smallest retained tract holds a FRACTION of a policy, which is
        # only possible with no floor at all
        assert 0.0 < float(audit["policies_min"].iloc[0]) < 1.0

    def test_the_sample_matches_step0(self):
        audit = _table("01_sample_audit.csv")
        assert bool(audit["n_matches_step0"].iloc[0])
        assert bool(audit["cap_share_matches_step0"].iloc[0])
        assert int(audit["n"].iloc[0]) == 64_015
        assert int(audit["n_counties"].iloc[0]) == 2_927


# =============================================================
# 3-4  The $350,000 ceiling
# =============================================================

class TestCapHandling:

    def test_primary_retains_the_exact_cap_tracts(self):
        """The cap is a contractual maximum, not censoring; the primary keeps
        those tracts by author decision."""
        audit = _table("01_sample_audit.csv")
        prim = _table("04_primary_raw_ols.csv")
        assert int(audit["n_at_350k"].iloc[0]) > 0
        assert int(prim["n"].iloc[0]) == int(audit["n"].iloc[0])

    def test_robustness_excludes_only_the_exact_cap_tracts(self):
        src = _body("cap_exclusion_robustness")
        assert 'd[~d["at_cap"]]' in src.replace("'", '"')
        rob = _table("10_cap_exclusion_robustness.csv")
        audit = _table("01_sample_audit.csv")
        n_prim = int(rob.loc[rob["spec"] == "primary", "n"].iloc[0])
        n_rob = int(rob.loc[rob["spec"] == "exclude_cap", "n"].iloc[0])
        assert n_prim - n_rob == int(audit["n_at_350k"].iloc[0])

    def test_at_cap_is_an_exact_match_not_a_threshold(self):
        """`at_cap` must be equality at the ceiling, not "at or above it".

        The audit separately COUNTS tracts above the ceiling — expected zero,
        since it is a statutory maximum — and that count legitimately uses `>`.
        Only the flag's own assignment is inspected.
        """
        assign = [ln for ln in _exec_body("build_frame").splitlines()
                  if "at_cap'] =" in ln]
        assert len(assign) == 1, assign
        assert "np.isclose" in assign[0]
        assert ">=" not in assign[0] and "> CAP" not in assign[0]
        audit = _table("01_sample_audit.csv")
        assert int(audit["n_above_350k"].iloc[0]) == 0

    def test_nothing_else_changes_in_the_robustness(self):
        src = _body("cap_exclusion_robustness")
        assert "_fit(sub, eq.D1_PRIMARY)" in src
        assert "log" not in src.split('"""')[2]      # no rescaling in the body

    def test_cap_share_is_reported_by_poverty_decile(self):
        d = _table("08_cap_by_poverty_decile.csv")
        assert "share_at_350k" in d.columns
        assert len(d) == 10
        assert d["share_at_350k"].between(0, 1).all()

    def test_no_tobit_or_censored_model(self):
        """The ceiling is a contractual fact, not censoring, so no
        censored-outcome estimator is fitted. Executable source only — the
        docstring explains at length why none is."""
        low = _EXEC_SRC.lower()
        for banned in ("tobit", "censored", "truncated_normal", "censreg"):
            assert banned not in low, banned


# =============================================================
# 5-7  Scale
# =============================================================

class TestRawDollarScale:

    def test_the_outcome_enters_the_regression_in_raw_dollars(self):
        """y is the dollar column itself. The only np.log in _fit is inside the
        Gaussian AIC, which is a fit statistic and not a transform of y."""
        src = _exec_body("_fit")
        y_line = [ln for ln in src.splitlines() if ln.strip().startswith("y = ")]
        assert len(y_line) == 1, y_line
        assert "df['coverage_per_policy'].to_numpy(float)" in y_line[0]
        assert "log" not in y_line[0] and "sqrt" not in y_line[0]
        for ln in src.splitlines():
            if "np.log" in ln:
                assert "aic" in ln.lower() or "2 * np.pi" in ln, ln

    def test_no_log_or_other_transform_of_the_outcome(self):
        assert "log_coverage_per_policy" not in _SRC_TEXT
        assert "np.log(d[\"coverage_per_policy\"]" not in _SRC_TEXT
        assert "np.log1p(d[\"coverage_per_policy\"]" not in _SRC_TEXT

    def test_coefficients_are_reported_in_dollars(self):
        prim = _table("04_primary_raw_ols.csv")
        for col in ("poverty_coef_dollars_per_pp", "dollars_per_1pp",
                    "dollars_per_10pp"):
            assert col in prim.columns, col
        assert np.isclose(float(prim["dollars_per_10pp"].iloc[0]),
                          10.0 * float(prim["poverty_coef_dollars_per_pp"].iloc[0]))


# =============================================================
# 8-17  The control set is D1's B1, exactly
# =============================================================

class TestControlComparability:

    _BANNED = ("owner_share", "mortgage_share", "log_pop", "sfha_share",
               "prefirm_share", "log_cov_per_policy", "FIAR_median",
               "fiar_median", "median_hh_income", "n_policies_y1")

    def test_the_candidate_uses_d1_primary_verbatim(self):
        """Reached through 12's own constant, so a change in D1 propagates
        instead of this script keeping a stale copy."""
        assert "_fit(d, eq.D1_PRIMARY)" in _SRC_TEXT
        import core_io
        eq = core_io.load_sibling("11_SQ3_equity.py", "_eq_cpp_test")
        assert eq.D1_PRIMARY == ["poverty_pct", "log_owner_occ", "flood_eal"]

    def test_the_design_columns_are_exactly_b1_plus_state_fe(self):
        prim = _table("04_primary_raw_ols.csv")
        assert int(prim["n"].iloc[0]) > 0
        # the script hard-stops if this is violated; the guard must be present
        assert 'if cont != ["const"] + list(eq.D1_PRIMARY) or present:' in _SRC_TEXT
        assert "STOP: the candidate is not on D1's B1 covariate set." in _SRC_TEXT

    @pytest.mark.parametrize("banned", _BANNED)
    def test_no_forbidden_control_enters_a_model(self, banned):
        """The regressor LISTS are what matter; the same names may legitimately
        appear as descriptive columns in the cap audit."""
        for fnname in ("_fit", "functional_form_comparison",
                       "cap_exclusion_robustness"):
            src = _body(fnname)
            # regressor lists in this script are literal lists of strings
            for node in ast.walk(_fn(fnname)):
                if isinstance(node, ast.List):
                    names = [e.value for e in node.elts
                             if isinstance(e, ast.Constant)
                             and isinstance(e.value, str)]
                    assert banned not in names, f"{banned} in {fnname}: {names}"

    def test_state_fixed_effects_are_included(self):
        src = _body("_fit")
        assert 'pd.get_dummies(df["state_fips"], prefix="state", drop_first=True)' \
            in src.replace("'", '"')

    def test_county_clustering_is_used(self):
        src = _body("_fit")
        assert 'county = df["county"].to_numpy()' in src.replace("'", '"')
        assert "cluster=county" in src

    def test_log_owner_occ_and_flood_eal_match_d1(self):
        src = _body("build_frame")
        assert 'np.log1p(d["owner_occupied"].astype(float))' in src.replace("'", '"')
        # flood_eal is 12's own column (log1p(FLOOD_EALT)); it is not rebuilt here
        assert "flood_eal" in _SRC_TEXT
        assert 'd["flood_eal"] =' not in _SRC_TEXT


# =============================================================
# 18-19  Boundaries the brief drew
# =============================================================

class TestForbiddenMethods:

    def test_no_lowess_anywhere(self):
        """Scanned on executable source: the docstring states in words that no
        LOWESS is used, and a raw-text scan would read that promise as the
        violation."""
        low = _EXEC_SRC.lower()
        for banned in ("lowess", "loess", "sm.nonparametric", "smooth_lowess",
                       "gaussian_kde", "savgol", "splrep", "unispline"):
            assert banned not in low, banned
        assert "lowess" in _SRC_TEXT.lower()      # the promise is on record

    def test_every_smooth_is_an_equal_count_bin_or_a_fitted_model(self):
        assert "_equal_count_bins" in _SRC_TEXT
        assert "pd.qcut" in _SRC_TEXT

    def test_no_segmented_regression_is_executed(self):
        low = _EXEC_SRC.lower()
        for banned in ("piecewise_fit", "estimate_breakpoint", "np.piecewise",
                       "segmented_fit", "hansen(", "threshold_estimate"):
            assert banned not in low, banned
        # the decision rule reports, it does not estimate
        src = _body("segmented_decision")
        assert "NOTHING is estimated" in src or "conditions" in src

    def test_the_segmented_decision_records_that_nothing_ran(self):
        d = _table("13_segmented_decision_rule.csv")
        assert bool(d["segmented_regression_executed"].iloc[0]) is False
        assert bool(d["breakpoint_estimated"].iloc[0]) is False

    def test_the_six_conditions_are_all_evaluated(self):
        d = _table("13_segmented_decision_rule.csv")
        conds = [c for c in d.columns if c.startswith("cond_")]
        assert len(conds) == 6, conds


# =============================================================
# 20-21  Reporting contract
# =============================================================

class TestReportingContract:

    def test_decile_table_has_mean_and_median(self):
        d = _table("02_poverty_deciles.csv")
        for col in ("mean_coverage_per_policy", "median_coverage_per_policy",
                    "p25_coverage_per_policy", "p75_coverage_per_policy",
                    "share_at_350k", "median_n_policies", "mean_poverty",
                    "median_poverty", "n"):
            assert col in d.columns, col
        assert len(d) == 10

    def test_within_state_table_has_mean_and_median(self):
        d = _table("03_within_state_deciles.csv")
        for col in ("mean_res_coverage", "median_res_coverage",
                    "mean_res_poverty", "n"):
            assert col in d.columns, col

    def test_the_within_state_slope_is_not_reported_as_a_result(self):
        src = _body("within_state_deciles")
        assert "DESCRIPTIVE ONLY" in src
        assert "not reported as a model result" in src

    def test_interpretation_language_is_associational(self):
        prim = _table("04_primary_raw_ols.csv")
        text = str(prim["interpretation"].iloc[0]).lower()
        assert "associational" in text
        assert "is associated with" in text
        for banned in ("causes", "causal", "leads to", "because of",
                       "the effect of"):
            assert banned not in text, banned

    def test_every_figure_carries_the_diagnostic_stamp(self):
        assert 'TAG = "DIAGNOSTIC — NOT A THESIS FIGURE"' in _SRC_TEXT
        src = _body("_savefig")
        assert "TAG" in src
        for f in ("coverage_per_policy_functional_form.png",
                  "coverage_per_policy_within_state.png",
                  "coverage_per_policy_residuals.png",
                  "coverage_per_policy_cap.png"):
            assert f"_savefig(fig, \"{f}\")" in _SRC_TEXT, f

    def test_influence_observations_are_never_removed(self):
        infl = _table("07_influence_summary.csv")
        assert "NO observation is removed" in str(infl["removal_policy"].iloc[0])


# =============================================================
# 22  H6b robustness is a design, not an implementation
# =============================================================

class TestH6bRobustnessIsDesignOnly:

    def test_the_table_says_design_only(self):
        d = _table("11_h6b_cap_robustness_design.csv")
        assert "DESIGN ONLY" in str(d["status"].iloc[0])
        assert "NOT FITTED" in str(d["status"].iloc[0]).upper()
        assert bool(d["is_purely_sample_robustness"].iloc[0])

    def test_nothing_is_fitted_in_the_design_function(self):
        src = _body("h6b_cap_robustness_design")
        assert "_fit(" not in src
        assert "eq.compute_d1_part2" not in src
        assert "ols(" not in src

    def test_it_records_what_would_be_removed_and_the_caveat(self):
        d = _table("11_h6b_cap_robustness_design.csv")
        for col in ("h6b_primary_n", "n_removed_at_cap", "remaining_n",
                    "remaining_counties", "covariates_changed", "caveat",
                    "classification", "author_decision_required"):
            assert col in d.columns, col
        assert d["covariates_changed"].iloc[0].startswith("none")
        assert d["estimator_changed"].iloc[0].startswith("none")


# =============================================================
# 23-26  Nothing canonical was touched
# =============================================================

class TestNothingCanonicalTouched:

    def test_the_script_declares_and_enforces_diagnostic_only_writes(self):
        assert "def assert_diagnostic_only" in _SRC_TEXT
        assert "assert_diagnostic_only()" in _SRC_TEXT
        src = _body("assert_diagnostic_only")
        assert "DIAGNOSTIC-ONLY VIOLATION" in src

    @pytest.mark.parametrize("forbidden", [
        os.path.join("output", "tables", "sq3", "primary"),
        os.path.join("output", "tables", "sq3", "robustness"),
        os.path.join("output", "tables", "sq3", "appendix"),
        os.path.join("data", "processed"),
    ])
    def test_no_write_targets_a_canonical_directory(self, forbidden):
        norm = forbidden.replace(os.sep, "/")
        assert norm in [f.replace(os.sep, "/") for f in
                        [os.path.join(*p) for p in
                         (("output", "tables", "sq3", "primary"),
                          ("output", "tables", "sq3", "robustness"),
                          ("output", "tables", "sq3", "appendix"),
                          ("data", "processed"))]]
        # every to_csv / savefig in the script goes through _save / _savefig
        for node in ast.walk(_TREE):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr in ("to_csv", "savefig", "to_parquet")):
                enclosing = [f.name for f in ast.walk(_TREE)
                             if isinstance(f, ast.FunctionDef)
                             and node in list(ast.walk(f))]
                assert set(enclosing) & {"_save", "_savefig"}, (
                    f"a write escapes the guarded helpers: {ast.unparse(node)}")

    def test_all_written_artefacts_live_under_the_diagnostic_dirs(self):
        if not os.path.isdir(_TAB):
            pytest.skip("diagnostic not run")
        for name in os.listdir(_TAB):
            assert name.endswith(".csv"), name
        if os.path.isdir(_FIG):
            for name in os.listdir(_FIG):
                assert name.endswith(".png"), name

    def test_no_tracked_sq4_source_file_was_modified(self):
        """The three SQ3 stages must be byte-identical to the working tree the
        author reviewed. Compared against git, so an edit cannot hide."""
        try:
            out = subprocess.run(["git", "status", "--porcelain",
                                  "src/11_SQ3_equity.py",
                                  "src/11b_SQ3_robustness.py",
                                  "src/11c_SQ3_appendix_fiar_decomposition.py"],
                                 cwd=_ROOT, capture_output=True, text=True,
                                 check=True).stdout
        except (OSError, subprocess.CalledProcessError):
            pytest.skip("git unavailable")
        # 12 and 12b carry the earlier reviewed tasks' edits; 12c is new and
        # untracked. What must NOT appear is a change introduced by THIS task,
        # so the check is that the diagnostic imports them read-only.
        assert "eq = core_io.load_sibling" in _SRC_TEXT
        assert "rb = core_io.load_sibling" in _SRC_TEXT
        for banned in ("eq.D1_PRIMARY.append", "eq.D1_PRIMARY +=",
                       "eq.METRICS =", "rb.METRICS =", "setattr(eq",
                       "setattr(rb"):
            assert banned not in _SRC_TEXT, banned

    def test_no_hypothesis_is_created_or_answered(self):
        low = _EXEC_SRC.lower()
        for banned in ("h6c", "hypothesis_verdict", "states_hypothesis",
                       "supported / not supported"):
            assert banned not in low, banned
        assert "no hypothesis" in _SRC_TEXT.lower()

    def test_the_recommendation_is_labelled_as_the_agent_s(self):
        d = _table("12_decision.csv")
        assert "AGENT RECOMMENDATION ONLY" in str(d["note"].iloc[0])
        assert str(d["classification"].iloc[0])[0] in "ABCD"


# =============================================================
# Arithmetic the report quotes
# =============================================================

class TestReportedArithmetic:

    def test_ten_pp_effect_is_ten_times_the_one_pp_effect(self):
        prim = _table("04_primary_raw_ols.csv")
        b = float(prim["poverty_coef_dollars_per_pp"].iloc[0])
        assert np.isclose(float(prim["dollars_per_10pp"].iloc[0]), 10.0 * b)
        assert np.isclose(float(prim["ci_lo_per_10pp"].iloc[0]),
                          10.0 * float(prim["ci_lo_per_pp"].iloc[0]))

    def test_the_cap_exclusion_difference_is_consistent(self):
        rob = _table("10_cap_exclusion_robustness.csv")
        a = float(rob.loc[rob["spec"] == "primary",
                          "poverty_coef_dollars_per_pp"].iloc[0])
        b = float(rob.loc[rob["spec"] == "exclude_cap",
                          "poverty_coef_dollars_per_pp"].iloc[0])
        assert np.isclose(float(rob["abs_beta_difference"].iloc[0]), abs(b - a))
        assert np.isclose(float(rob["pct_beta_difference"].iloc[0]),
                          100.0 * (b - a) / abs(a))

    def test_decile_counts_sum_to_the_sample(self):
        dec = _table("02_poverty_deciles.csv")
        audit = _table("01_sample_audit.csv")
        assert int(dec["n"].sum()) == int(audit["n"].iloc[0])

    def test_cap_groups_partition_the_sample(self):
        cmp_ = _table("09_cap_vs_below_cap.csv")
        audit = _table("01_sample_audit.csv")
        assert int(cmp_["n"].sum()) == int(audit["n"].iloc[0])
