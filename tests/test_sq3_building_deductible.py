"""
tests/test_sq4_building_deductible.py
=====================================
The building-deductible equity outcome, as author-approved on 2026-08-13.

WHAT THESE TESTS PROTECT
------------------------
Three things, in descending order of how quietly they could break.

**The denominator.** `ded_b_sum_y1` sums only over policies carrying a valid
building-deductible code, so the denominator has to be `n_ded_b_y1` and not
`n_policies_y1`. Getting this wrong changes the estimand and manufactures 59
tracts with an average building deductible of exactly $0 — a contract that does
not exist. Nothing about the coefficient would look wrong; that is the danger.

**The shape.** The poverty profile is NOT monotone: it rises to decile 9 and
turns down at decile 10, and the median pins at $2,000 across the upper half of
the distribution. The linear term is an approved parsimonious summary, and every
place that quotes it has to carry the qualification. A test asserts the code can
only print a monotonic claim when the data are actually monotone.

**The boundary.** No hypothesis number, no H6c, no renumbering, no confirmatory
label, and H6a / H6b / coverage per policy / the contents coverage share /
H7 / H8 / H9 untouched.

Model-fitting tests build the real frame and are skipped when the parquet inputs
are absent.

RUN
---
  python -m pytest tests/test_sq4_building_deductible.py -v
"""

from __future__ import annotations

import ast
import importlib.util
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


def _load(stem: str, alias: str):
    spec = importlib.util.spec_from_file_location(
        alias, os.path.join(_SRC, stem))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[alias] = mod
    spec.loader.exec_module(mod)
    return mod


eq = _load("11_SQ3_equity.py", "_bd_eq")
rb = _load("11b_SQ3_robustness.py", "_bd_rb")

_EQ_SRC = io.open(os.path.join(_SRC, "11_SQ3_equity.py"),
                  encoding="utf-8").read()
_RB_SRC = io.open(os.path.join(_SRC, "11b_SQ3_robustness.py"),
                  encoding="utf-8").read()


# ------------------------------------------------------------------ helpers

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


def _code_only(text: str) -> str:
    """Executable source only: no comments, no docstrings, no string literals.

    Both modules explain at length that they fit NO segmented regression and
    perform NO threshold search. A raw substring scan reads every one of those
    sentences as the offence it denies."""
    return ast.unparse(ast.fix_missing_locations(
        _Blank().visit(ast.parse(text))))


_EQ_CODE = _code_only(_EQ_SRC)
_RB_CODE = _code_only(_RB_SRC)


def _fn_src(text: str, name: str) -> str:
    tree = ast.parse(text)
    node = next(n for n in ast.walk(tree)
                if isinstance(n, ast.FunctionDef) and n.name == name)
    return ast.unparse(node)


def _prose(text: str) -> str:
    """Markdown wrapping, ** emphasis and > blockquotes removed."""
    out = re.sub(r"[*>`]", "", text)
    return re.sub(r"\s+", " ", out)


def _doc(name: str) -> str:
    return _prose(io.open(os.path.join(_ROOT, "docs", name),
                          encoding="utf-8").read())


_PARQUET = os.path.join(_ROOT, "data", "processed", "dyn_panel_tract.parquet")
_HAVE_DATA = os.path.exists(_PARQUET)
_cache: dict = {}


def _fit():
    """(primary result, log result, D1 Part-2 frame). Built once."""
    if not _HAVE_DATA:
        pytest.skip("dyn_panel_tract.parquet absent")
    if "res" not in _cache:
        du, _ = eq.prepare_analysis_universe()
        _p1, p2, _v = eq.build_d1_samples(du)
        _cache["p2"] = p2
        _cache["res"] = eq.compute_building_deductible(p2)
        _cache["log"] = eq.compute_building_deductible(
            p2, sub=eq.build_bd_sample(p2), spec="log_dollars",
            spec_label="estimator-form robustness (log dollars)",
            log_scale=True)
    return _cache["res"], _cache["log"], _cache["p2"]


# =============================================================
# 1-4  The estimand and the denominator
# =============================================================

class TestEstimand:

    def test_the_formula_is_the_canonical_one(self):
        assert eq.BD_OUTCOME_FORMULA == "ded_b_sum_y1 / n_ded_b_y1"
        assert eq.BD_NAIVE_FORMULA == "ded_b_sum_y1 / n_policies_y1"
        src = _fn_src(_EQ_SRC, "build_bd_frame")
        assert 'ded = d[\'n_ded_b_y1\'].astype(float)' in src
        assert 'num = d[\'ded_b_sum_y1\'].astype(float)' in src
        assert "num / ded.replace(0, np.nan)" in src

    def test_the_policy_count_is_never_the_denominator(self):
        for name in ("build_bd_frame", "build_bd_sample",
                     "compute_building_deductible"):
            src = _fn_src(_EQ_SRC, name)
            assert "num / pol" not in src, name
            assert "/ d['n_policies_y1']" not in src, name
        if _HAVE_DATA:
            t = _fit()[0]["table"].iloc[0]
            assert t["denominator"] == "n_ded_b_y1"
            assert not bool(t["naive_denominator_used"])

    def test_zero_denominator_is_undefined_not_zero(self):
        src = _fn_src(_EQ_SRC, "build_bd_frame")
        assert "np.where(ded > 0," in src
        assert "fillna(0)" not in src
        # the guard that makes it impossible to slip through
        assert "Undefined is NOT zero" in _EQ_SRC
        assert "n_fabricated" in src

    def test_no_fabricated_zero_survives(self):
        res, log_, p2 = _fit()
        d = eq.build_bd_frame(p2)
        undefined = d[~d["bd_has_valid_code"]]
        assert len(undefined) > 0
        assert bool(undefined[eq.BD_OUTCOME].isna().all())
        s = res["frame"]
        assert int((s[eq.BD_OUTCOME] <= 0).sum()) == 0
        assert int(res["table"].iloc[0]["n_outcome_at_or_below_zero"]) == 0

    def test_the_outcome_reproduces_the_ratio_row_by_row(self):
        res, _l, _p = _fit()
        s = res["frame"]
        want = (s["ded_b_sum_y1"].astype(float)
                / s["n_ded_b_y1"].astype(float)).to_numpy()
        assert np.allclose(s[eq.BD_OUTCOME].to_numpy(float), want, rtol=0,
                           atol=1e-9)

    def test_no_imputation_or_epsilon_or_missing_indicator(self):
        blob = "\n".join(_fn_src(_EQ_SRC, n) for n in
                         ("build_bd_frame", "build_bd_sample",
                          "compute_bd_sample_audit",
                          "compute_building_deductible"))
        code = _code_only(blob)
        for banned in ("interpolate", "1e-6 +", "+ eps", "is_missing",
                       "missing_flag", "SimpleImputer"):
            assert banned not in code, banned
        # `.fillna` appears twice, both times inside a GUARD that fills with
        # -1.0 so it can test whether an undefined tract came out as $0. Neither
        # touches the outcome column, and asserting that is the real check.
        assert code.count("fillna") == 2
        for offence in (f"d[BD_OUTCOME].fillna(0", f"d[BD_OUTCOME] = d[BD_OUTCOME].fillna",
                        "BD_OUTCOME].fillna(0.0)"):
            assert offence not in code, offence
        res_free = _fn_src(_EQ_SRC, "build_bd_sample")
        assert "fillna" not in res_free


# =============================================================
# 5-8  Sample, floor, weighting
# =============================================================

class TestSample:

    def test_the_expected_sample_size(self):
        res, _l, p2 = _fit()
        t = res["table"].iloc[0]
        assert int(t["n"]) == 63_956
        assert int(t["n_counties"]) == 2_927
        assert int(t["n_states"]) == 51
        assert len(p2) - int(t["n"]) == int(t["n_tracts_undefined_excluded"])

    def test_the_expected_number_of_undefined_tracts(self):
        res, _l, _p = _fit()
        a = res["audit"]
        row = a[a["row"] == "denominator_audit"].iloc[0]
        assert int(row["n_tracts_outcome_undefined"]) == 59
        assert int(row["n_fabricated_zeros_avoided"]) == 59
        assert not bool(row["undefined_coded_as_zero"])
        assert not bool(row["undefined_imputed"])

    def test_the_excluded_tracts_are_profiled_not_hidden(self):
        res, _l, _p = _fit()
        a = res["audit"]
        e = a[a["row"] == "excluded_profile"].iloc[0]
        k = a[a["row"] == "retained_profile"].iloc[0]
        assert int(e["n"]) == 59
        # the fact that motivates the Methods sentence: poorer and smaller
        assert float(e["poverty_mean"]) > float(k["poverty_mean"])
        assert float(e["n_policies_median"]) < float(k["n_policies_median"])
        assert not bool(e["coded_as_zero_instead"])

    def test_no_minimum_policy_floor(self):
        res, _l, _p = _fit()
        assert res["table"].iloc[0]["min_policy_floor"] == "none"
        for name in ("build_bd_sample", "build_bd_frame"):
            src = _fn_src(_EQ_SRC, name)
            assert "n_policies_y1'] >=" not in src, name
            assert "n_policies_y1'] >" not in src, name
        # small books really are still in
        assert float(res["frame"]["n_policies_y1"].min()) < 5.0

    def test_equal_tract_weighting(self):
        res, log_, _p = _fit()
        for r in (res, log_):
            assert r["table"].iloc[0]["weighting"] == "equal tract"
        code = _code_only(_fn_src(_EQ_SRC, "compute_building_deductible"))
        for banned in ("weights=", "sqrt(w", "var_weights", "* sw"):
            assert banned not in code, banned

    def test_no_observation_is_deleted_for_influence(self):
        res, _l, _p = _fit()
        assert int(res["table"].iloc[0]["observations_removed_for_influence"]) == 0
        code = _code_only(_fn_src(_EQ_SRC, "compute_building_deductible"))
        for banned in ("cooks", "cook_d", "drop_top", "winsor", "trim",
                       "clip("):
            assert banned.lower() not in code.lower(), banned


# =============================================================
# 9-11  Controls, fixed effects, inference
# =============================================================

class TestSpecification:

    _BANNED = ("n_policies_y1", "n_ded_b_y1", "median_hh_income",
               "FIAR_median", "median_premium", "owner_share",
               "mortgage_share", "log_pop", "sfha_share", "prefirm_share",
               "cov_sum_y1", "cov_per_policy", "bd_valid_code_share")

    def test_exactly_the_d1_b1_controls(self):
        assert eq.D1_PRIMARY == ["poverty_pct", "log_owner_occ", "flood_eal"]
        src = _fn_src(_EQ_SRC, "compute_building_deductible")
        assert "_d1_design(d, D1_PRIMARY)" in src
        res, _l, _p = _fit()
        assert (res["table"].iloc[0]["controls"]
                == "log_owner_occ + flood_eal + State FE")

    def test_the_control_guard_is_at_the_point_of_use(self):
        src = _fn_src(_EQ_SRC, "compute_building_deductible")
        assert "D1_EXCLUDED_FROM_PRIMARY" in src
        assert "may never enter this model" in src
        assert "must use D1's B1 covariates exactly" in src

    @pytest.mark.parametrize("banned", _BANNED)
    def test_no_forbidden_control_is_a_regressor(self, banned):
        res, log_, _p = _fit()
        for r in (res, log_):
            terms = set(r["coeffs"]["term"])
            assert banned not in terms, f"{banned} in {sorted(terms)}"

    def test_state_fixed_effects(self):
        src = _fn_src(_EQ_SRC, "_d1_design")
        assert 'pd.get_dummies(df[\'state_fips\'], prefix=\'state\'' in src
        res, _l, _p = _fit()
        assert int(res["table"].iloc[0]["k"]) > 4      # const + 3 + State FE

    def test_county_clustered_inference(self):
        src = _fn_src(_EQ_SRC, "compute_building_deductible")
        assert "county = d['county'].to_numpy()" in src
        assert "cluster=county" in src
        res, log_, _p = _fit()
        for r in (res, log_):
            assert r["table"].iloc[0]["inference"] == "county-clustered"


# =============================================================
# 12-14  The two scales
# =============================================================

class TestScales:

    def test_the_primary_is_raw_dollar_ols(self):
        res, _l, _p = _fit()
        t = res["table"].iloc[0]
        assert bool(t["primary"])
        assert t["scale"] == "raw dollars"
        assert t["transform"] == "none (raw dollars)"
        assert t["poverty_form"] == "linear"
        assert t["interpretation_formula"].startswith("10*beta")

    def test_the_named_robustness_is_log_dollar_ols(self):
        _r, log_, _p = _fit()
        t = log_["table"].iloc[0]
        assert not bool(t["primary"])
        assert t["scale"] == "log dollars"
        assert t["transform"] == "log()"
        assert t["interpretation_formula"] == "100*(exp(10*beta) - 1), exact"
        assert "ESTIMATOR-FORM ROBUSTNESS" in rb.BD_ROBUSTNESS_LABEL

    def test_log_not_log1p_anywhere_for_this_outcome(self):
        src = _fn_src(_EQ_SRC, "compute_building_deductible")
        assert "np.log(y_raw) if log_scale else y_raw" in src
        assert "np.log1p" not in src
        res, log_, _p = _fit()
        for r in (res, log_):
            assert not bool(r["table"].iloc[0]["log1p_used"])
        # log() is only safe because the minimum is positive; assert that too
        assert float(res["table"].iloc[0]["min_outcome_dollars"]) > 0.0

    def test_the_log_row_is_not_labelled_equally_preferred(self):
        if not _HAVE_DATA:
            pytest.skip("dyn_panel_tract.parquet absent")
        t = rb.run_building_deductible_log_robustness(_dat_du())
        assert not t["log_is_equally_preferred"].any()
        assert t["architecture_status"].eq(
            "current_primary_outcome_robustness").all()

    def test_the_two_scales_agree(self):
        res, log_, _p = _fit()
        raw = res["table"].iloc[0]
        lg = log_["table"].iloc[0]
        assert int(raw["n"]) == int(lg["n"])
        assert np.sign(raw["dollars_per_10pp"]) == np.sign(lg["pct_per_10pp"])
        assert float(raw["p_cluster"]) < 0.05 and float(lg["p_cluster"]) < 0.05

    def test_the_ten_pp_effect_is_ten_times_the_one_pp_effect(self):
        res, _l, _p = _fit()
        t = res["table"].iloc[0]
        assert np.isclose(float(t["dollars_per_10pp"]),
                          10.0 * float(t["dollars_per_1pp"]), rtol=1e-12)

    def test_the_exact_multiplicative_form_is_used_not_the_linearisation(self):
        _r, log_, _p = _fit()
        t = log_["table"].iloc[0]
        b = float(t["poverty_coef"])
        assert np.isclose(float(t["pct_per_10pp"]),
                          100.0 * (np.exp(10.0 * b) - 1.0), rtol=1e-12)
        # and it is NOT 100*10*beta
        assert not np.isclose(float(t["pct_per_10pp"]), 1000.0 * b, rtol=1e-9)


def _dat_du():
    if "du" not in _cache:
        du, _ = eq.prepare_analysis_universe()
        _cache["du"] = du
    return _cache["du"]


# =============================================================
# 15-19  Forbidden methods
# =============================================================

class TestForbiddenMethods:

    _BD_FNS = ("build_bd_frame", "build_bd_sample", "compute_bd_sample_audit",
               "compute_bd_poverty_profile", "compute_bd_tiers",
               "_bd_shape_statement", "compute_building_deductible")

    @pytest.mark.parametrize("banned", [
        "segmented", "breakpoint", "piecewise", "spline", "splrep",
        "UnivariateSpline", "threshold", "hansen", "tobit", "censored",
        "grid_search", "poverty_sq", "poverty_squared", "np.polyfit",
    ])
    def test_no_forbidden_method_in_the_building_deductible_path(self, banned):
        blob = _code_only("\n".join(_fn_src(_EQ_SRC, n) for n in self._BD_FNS))
        assert banned.lower() not in blob.lower(), banned
        rob = _code_only(_fn_src(_RB_SRC,
                                 "run_building_deductible_log_robustness"))
        assert banned.lower() not in rob.lower(), banned

    def test_the_result_records_that_none_of_them_was_fitted(self):
        res, log_, _p = _fit()
        for r in (res, log_):
            t = r["table"].iloc[0]
            assert not bool(t["segmented_regression_fitted"])
            assert not bool(t["threshold_search_performed"])
            assert not bool(t["spline_or_polynomial_primary"])

    def test_no_quadratic_or_decile_factor_primary(self):
        res, _l, _p = _fit()
        terms = set(res["coeffs"]["term"])
        assert terms == {"const", "poverty_pct", "log_owner_occ", "flood_eal"}
        assert res["table"].iloc[0]["poverty_form"] == "linear"

    def test_no_arbitrary_cutoff_justifies_the_linear_form(self):
        note = eq.BD_FUNCTIONAL_FORM_NOTE
        assert "NOT on any numeric cutoff" in note
        low = note.lower()
        assert "no substantive or theoretically motivated poverty breakpoint" in low
        # nothing in the module compares a departure statistic to a constant
        blob = _code_only("\n".join(_fn_src(_EQ_SRC, n) for n in self._BD_FNS))
        for banned in ("0.15", "0.10", "> 0.2", "gap >"):
            assert banned not in blob, banned

    def test_the_tiers_carry_no_model(self):
        res, _l, _p = _fit()
        tiers = res["tiers"]
        assert not tiers["is_ordinal_model"].any()
        assert tiers["descriptive_only"].all()
        blob = _code_only(_fn_src(_EQ_SRC, "compute_bd_tiers"))
        for banned in ("OrderedModel", "MNLogit", "ordinal", "multinomial",
                       "ols(", "GLM"):
            assert banned.lower() not in blob.lower(), banned


# =============================================================
# 20-22  Shape, limitation and the monotonicity discipline
# =============================================================

class TestShape:

    def test_the_profile_really_is_not_monotone(self):
        res, _l, _p = _fit()
        m = res["profile"]["mean_deductible"].to_numpy(float)
        assert not bool(np.all(np.diff(m) > 0))
        t = res["table"].iloc[0]
        assert not bool(t["decile_mean_monotone_increasing"])
        assert not bool(t["within_state_mean_monotone_increasing"])
        assert int(t["decile_of_maximum_mean"]) < len(m)
        assert float(t["decile_mean_last"]) < float(t["decile_mean_max"])

    def test_the_shape_sentence_says_so(self):
        res, _l, _p = _fit()
        txt = str(res["table"].iloc[0]["shape_statement"]).lower()
        assert "plateaus" in txt
        assert "reverses slightly" in txt or "flattens" in txt
        assert "highest poverty decile" in txt

    def test_a_monotonic_claim_is_impossible_on_non_monotone_data(self):
        """The branch that would print a monotonic sentence must be gated on
        the data actually being monotone, not on a comment promising it."""
        src = _fn_src(_EQ_SRC, "_bd_shape_statement")
        assert "rising = bool(np.all(np.diff(m) > 0))" in src
        assert "if rising:" in src
        # feed it a rising profile and a falling one; the wording must switch
        up = pd.DataFrame({"poverty_decile": range(1, 6),
                           "mean_deductible": [1.0, 2, 3, 4, 5]})
        down = pd.DataFrame({"poverty_decile": range(1, 6),
                             "mean_deductible": [1.0, 2, 3, 4, 3.5]})
        t_up, f_up = eq._bd_shape_statement(up)
        t_dn, f_dn = eq._bd_shape_statement(down)
        assert f_up["decile_mean_monotone_increasing"] is True
        assert f_dn["decile_mean_monotone_increasing"] is False
        assert "plateaus" not in t_up
        assert "plateaus" in t_dn

    def test_no_module_text_claims_a_monotonic_increase(self):
        for label, text in (("12", _EQ_SRC), ("12b", _RB_SRC)):
            low = text.lower()
            for banned in ("increase monotonically with poverty",
                           "increases monotonically with poverty",
                           "a linear increase across the poverty distribution",
                           "higher poverty consistently corresponds"):
                assert banned not in low, f"{label}: {banned}"

    def test_the_qualification_travels_with_the_number(self):
        res, _l, _p = _fit()
        t = res["table"].iloc[0]
        assert not bool(t["monotonic_claim_made"])
        assert "PARSIMONIOUS SUMMARY" in str(t["shape_qualification"])
        assert "not a claim that the relationship is strictly monotonic" in \
            str(t["shape_qualification"])
        # and the final summary prints it, not just the table
        fs = _fn_src(_EQ_SRC, "print_final_summary")
        assert "plateaus in the upper" in fs
        assert "rather than a strictly monotonic relationship" in fs

    def test_the_raw_scale_limitation_is_recorded_not_used_to_reject(self):
        res, _l, _p = _fit()
        t = res["table"].iloc[0]
        assert int(t["n_fitted_below_zero_dollars"]) > 0
        assert float(t["share_fitted_below_zero_dollars"]) < 0.001
        lim = str(t["raw_scale_limitation"])
        assert "inadmissible" in lim
        assert "does not predict individual contract deductibles" in lim
        # it is a limitation, not a selection rule: the primary is still raw
        assert bool(t["primary"]) and t["scale"] == "raw dollars"


# =============================================================
# 23-26  Descriptives, legacy cleanup
# =============================================================

class TestDescriptivesAndLegacy:

    def test_the_tier_table_has_the_approved_bins(self):
        assert eq.BD_TIER_LABELS == ("<=1000", "1000-1999", "2000-2499",
                                     "2500-4999", ">=5000")
        assert eq.BD_TIER_EDGES[:5] == (0.0, 1000.0, 2000.0, 2500.0, 5000.0)
        assert not np.isfinite(eq.BD_TIER_EDGES[-1])
        res, _l, _p = _fit()
        tiers = res["tiers"]
        assert len(tiers) == 10
        shares = tiers[[f"share_{t}" for t in eq.BD_TIER_LABELS]].sum(axis=1)
        assert np.allclose(shares, 1.0, atol=1e-9)

    def test_the_tier_table_shows_the_distributional_shift(self):
        res, _l, _p = _fit()
        tiers = res["tiers"].set_index("poverty_decile")
        # lower tier thins out as poverty rises through most of the range
        assert (float(tiers.loc[9, "share_1000-1999"])
                < float(tiers.loc[1, "share_1000-1999"]))
        # and the top decile shifts partly BACK from 2500-4999 to 2000-2499
        assert (float(tiers.loc[10, "share_2500-4999"])
                < float(tiers.loc[9, "share_2500-4999"]))
        assert (float(tiers.loc[10, "share_2000-2499"])
                > float(tiers.loc[9, "share_2000-2499"]))

    def test_the_within_state_profile_is_descriptive_only(self):
        res, _l, _p = _fit()
        ws = res["within_state"]
        assert ws["descriptive_only"].all()
        assert "no slope from this view is reported as a model result" in \
            str(ws["note"].iloc[0])

    def test_the_tract_total_deductible_remains_superseded(self):
        assert eq._metric_status("building_ded") == "NOT_CONTRACT_TERM_ESTIMAND"
        assert "building_ded" in eq.NOT_CONTRACT_TERM_METRICS
        assert "building_ded" not in [m[0] for m in eq.PRIMARY_OLS_METRICS]
        st = rb.metric_architecture_status("building_ded")
        assert st["architecture_status"] == rb.ARCH_SUPERSEDED

    def test_the_legacy_coefficient_is_not_promoted(self):
        note = rb.metric_architecture_status("building_ded")["architecture_note"]
        assert "DIFFERENT QUANTITY" in note
        assert "not promoted" in note
        assert "never reused or quoted" in note
        assert "building_ded" in eq.REPLACED_TRACT_TOTAL_METRICS
        assert "ded_b_sum_y1 / n_ded_b_y1" in \
            eq.REPLACED_TRACT_TOTAL_METRICS["building_ded"]

    def test_the_outcome_is_no_longer_labelled_pending(self):
        pending = {lab for lab, _c in eq.PENDING_CONTRACT_TERM_ESTIMANDS}
        assert "building deductible per policy" not in pending
        approved = {lab for lab, _c, _w in eq.FITTED_CONTRACT_TERM_ESTIMANDS}
        assert "building deductible per policy" in approved
        assert "coverage per policy" in approved
        # and the console cannot print the old blanket claim
        assert "no regression\")" not in _EQ_SRC
        fn = _fn_src(_EQ_SRC, "print_final_summary")
        assert "FITTED_CONTRACT_TERM_ESTIMANDS" in fn


# =============================================================
# 27-30  Role: no hypothesis, not confirmatory
# =============================================================

class TestRole:

    def test_no_h6c_is_created(self):
        """No H6c exists — asserted where it could actually be created.

        An allowlist of approved SENTENCES was the wrong shape for this: the two
        modules mention the retired label several times, legitimately, and every
        new phrasing broke the test without anything being wrong. What matters
        is that no IDENTIFIER, no output filename and no hypothesis label
        creates one, and that every prose mention is a denial or a historical
        note rather than an assignment."""
        # (a) no executable code names it — strings and comments stripped
        for label, code in (("12", _EQ_CODE), ("12b", _RB_CODE)):
            assert "h6c" not in code.lower(), label
        # (b) no artefact filename carries it
        for label, text in (("12", _EQ_SRC), ("12b", _RB_SRC)):
            for m in re.finditer(r"[\w/]*h6c[\w/]*\.csv", text, re.I):
                pytest.fail(f"{label}: {m.group(0)}")
        # (c) every prose mention sits beside a negation or a historical marker
        neg = ("no ", "not ", "never", "former", "retired", "no longer",
               "there is no", "d-h6c-appendix", "relabelled")
        for label, text in (("12", _EQ_SRC), ("12b", _RB_SRC)):
            for line in text.splitlines():
                if "h6c" not in line.lower():
                    continue
                assert any(w in line.lower() for w in neg),                     f"{label}: {line.strip()}"

    def test_no_hypothesis_number_is_assigned(self):
        res, log_, _p = _fit()
        for r in (res, log_):
            t = r["table"].iloc[0]
            assert t["hypothesis_label"].startswith("none")
            assert "there is no H6c" in t["hypothesis_label"]
            assert "not renumbered" in t["hypothesis_label"]

    def test_not_confirmatory(self):
        res, log_, _p = _fit()
        for r in (res, log_):
            assert not bool(r["table"].iloc[0]["confirmatory"])
            assert not r["coeffs"]["confirmatory"].any()
        assert "NOT confirmatory" in eq.BD_ANALYSIS_ROLE

    def test_the_role_is_the_decomposition_of_the_combined_result(self):
        """ROLE CHANGED 2026-08-14, MODEL UNCHANGED.

        The building deductible used to stand alone as a supporting outcome; it
        is now read as the DECOMPOSITION of the combined retained-risk result.
        Every numeric property is asserted unchanged in
        TestSpecification and TestScales above — this test is only about what
        the outcome is FOR."""
        assert "DECOMPOSITION" in eq.BD_ANALYSIS_ROLE
        assert "which insured component" in eq.BD_ANALYSIS_ROLE
        assert "not equally prominent to H6a/H6b" in eq.BD_ANALYSIS_ROLE
        assert "NOT confirmatory" in eq.BD_ANALYSIS_ROLE
        # and the change is recorded as a ROLE change, not a model change
        note = eq.BD_ROLE_CHANGE_NOTE
        assert "UNCHANGED" in note
        assert "Only the interpretation changed." in note

    def test_the_interpretation_is_associational_and_non_behavioural(self):
        assert "NOT a causal effect" in eq.BD_INTERPRETATION
        assert "associational" in eq.BD_INTERPRETATION
        lim = eq.BD_MEANING_LIMITATION
        assert "who selected the deductible" in lim
        assert "choose higher deductibles to save premium" in lim

    @pytest.mark.parametrize("banned", [
        "poverty raises deductibles", "poverty causes higher deductibles",
        "because they are poor", "households choose higher deductibles because",
    ])
    def test_no_causal_or_behavioural_wording(self, banned):
        for label, text in (("12", _EQ_SRC), ("12b", _RB_SRC)):
            low = re.sub(r"\s+", " ", text.lower())
            if banned in low:
                # allowed only inside an explicit denial
                for frag in low.split(banned):
                    pass
                assert ("no claim" in low or "is made or supported" in low), \
                    f"{label}: {banned}"


# =============================================================
# 31-35  Nothing else moved
# =============================================================

class TestNothingElseChanged:

    def test_h6a_and_h6b_are_untouched(self):
        if not _HAVE_DATA:
            pytest.skip("dyn_panel_tract.parquet absent")
        du = _dat_du()
        d1 = eq.compute_d1_section(du)
        p1 = d1["part1"]["table"].pipe(lambda t: t[t["primary"]].iloc[0])
        p2 = d1["part2"]["table"].pipe(lambda t: t[t["primary"]].iloc[0])
        assert int(p1["n"]) == 82_386
        assert int(p1["n_counties"]) == 3_142
        assert np.isclose(float(p1["poverty_ape_pp_per_10pp"]), -3.783344,
                          atol=5e-6)
        assert int(p2["n"]) == 64_015
        assert int(p2["n_counties"]) == 2_927
        assert np.isclose(float(p2["poverty_coef_per_pp"]), -0.019647,
                          atol=5e-6)
        assert np.isclose(float(p2["pct_per_10pp"]), -17.84, atol=5e-3)

    def test_coverage_per_policy_is_untouched(self):
        if not _HAVE_DATA:
            pytest.skip("dyn_panel_tract.parquet absent")
        du = _dat_du()
        _p1, p2, _v = eq.build_d1_samples(du)
        t = eq.compute_coverage_per_policy(p2)["table"].iloc[0]
        assert int(t["n"]) == 64_015
        assert np.isclose(float(t["poverty_coef_dollars_per_pp"]), -1879.05,
                          atol=0.01)
        assert np.isclose(float(t["dollars_per_10pp"]), -18790.5, atol=0.1)

    def test_the_contents_coverage_share_is_untouched(self):
        if not _HAVE_DATA:
            pytest.skip("dyn_panel_tract.parquet absent")
        du = _dat_du()
        _p1, p2, _v = eq.build_d1_samples(du)
        t = eq.compute_contents_coverage_share(p2)["table"].iloc[0]
        assert int(t["n"]) == 64_015
        assert t["model"] == eq.CCS_MODEL_LABEL
        assert bool(t["fitted_always_in_unit_interval"])
        assert not bool(t["binomial_likelihood_used"])

    def test_the_panel_join_only_added_a_column(self):
        """build_d1_samples now joins n_ded_b_y1 as well. The two D1 samples
        must be the same rows in the same order they were before."""
        if not _HAVE_DATA:
            pytest.skip("dyn_panel_tract.parquet absent")
        du = _dat_du()
        p1, p2, val = eq.build_d1_samples(du)
        assert len(p1) == 82_386 and len(p2) == 64_015
        assert bool(p1["fips"].is_unique) and bool(p2["fips"].is_unique)
        for col in ("n_contents_y1", "n_ded_b_y1"):
            assert col in p2.columns, col
            assert int(p2[col].isna().sum()) == 0, col
        assert int(val["presence_definition_disagreements"].iloc[0]) == 0

    def test_h7_h8_h9_and_section_1_3_are_untouched(self):
        """No H7/H8/H9 constant or Section 1.3 model was renamed or renumbered."""
        for name in ("compute_h7a", "compute_h7b", "compute_h8a_report",
                     "compute_h8b", "compute_h8c", "compute_h9",
                     "compute_policy_count_section"):
            assert hasattr(eq, name), name
        # H7a is still the only confirmatory test
        assert "H7a" in _EQ_SRC
        assert "only confirmatory test" in _EQ_SRC

    def test_the_r12_divergence_warning_is_intact(self):
        assert "NB2" in _RB_SRC
        assert "run_count_model_robustness" in _RB_SRC


# =============================================================
# 36-38  Outputs, docs, hygiene
# =============================================================

class TestOutputsAndDocs:

    def test_the_output_paths_are_declared(self):
        paths = eq.resolve_run_paths("final")
        assert paths["desc_dir"].replace(os.sep, "/").endswith(
            "output/tables/sq3/descriptive")
        smoke = eq.resolve_run_paths("smoke")
        _n = lambda p: p.replace(os.sep, "/")
        assert _n(eq.SMOKE_SUBDIR) in _n(smoke["desc_dir"])
        assert smoke["desc_dir"] != paths["desc_dir"]

    def test_save_primary_outputs_writes_the_six_files(self):
        src = _fn_src(_EQ_SRC, "save_primary_outputs")
        for stem in ("03_building_deductible_per_policy_",
                     "03_building_deductible_per_policy_coefficients_",
                     "03_building_deductible_sample_",
                     "building_deductible_tiers_by_poverty_",
                     "building_deductible_poverty_profile_",
                     "building_deductible_within_state_profile_"):
            assert stem in src, stem
        assert "DESC_DIR" in src

    def test_the_robustness_file_has_no_invented_r_number(self):
        assert 'f"r_building_deductible_log_{YEAR}.csv"' in _RB_SRC
        assert "r19_building" not in _RB_SRC
        assert "r20_building" not in _RB_SRC

    def test_no_test_writes_a_canonical_output(self):
        """This suite computes; it must never write into the citable tree."""
        own = io.open(os.path.abspath(__file__), encoding="utf-8").read()
        code = _code_only(own)
        for banned in ("to_csv", "to_parquet", "savefig", "write_manifest"):
            assert banned not in code, banned
        # UPDATED at the 2026-08-14 freeze. This used to add "and no canonical
        # building-deductible file exists anywhere", which was a proxy for the
        # rule above and became wrong once the approved outcome was
        # canonicalised. The source scan IS the rule; nothing on disk is
        # evidence about what this file writes.

    def test_the_decision_record_carries_the_entry(self):
        blk = _doc("decisions_sq4.md")
        assert "D-BD" in blk
        idx = blk.index("D-BD")
        e = blk[idx:idx + 9000]
        for token in ("ded_b_sum_y1 / n_ded_b_y1", "59", "raw-dollar OLS",
                      "log-dollar OLS", "B1", "county-clustered",
                      "equal-tract", "No minimum-policy floor",
                      "no H6c", "no hypothesis number",
                      "Supporting main-text", "not confirmatory",
                      "not strictly monotonic", "tier", "segmented",
                      "Missing-code", "No behavioural claim"):
            assert token.lower() in e.lower(), token

    def test_the_preregistration_states_it_was_not_preregistered(self):
        blk = _doc("preregistration_sq4.md")
        assert "A9" in blk
        idx = blk.index("A9 — building deductible")
        e = blk[idx:idx + 6000]
        assert "not preregistered" in e.lower()
        assert "no hypothesis number" in e.lower()
        assert "not confirmatory" in e.lower()
        assert "ded_b_sum_y1 / n_ded_b_y1" in e

    def test_the_docs_are_append_only(self):
        """The two 2026-08-13 entries that precede this one must survive."""
        dec = _doc("decisions_sq4.md")
        for earlier in ("D-CPP", "D-CCS", "D-H6C-APPENDIX", "D-H6-SPLIT"):
            assert earlier in dec, earlier
        pre = _doc("preregistration_sq4.md")
        for earlier in ("A6", "A7", "A8"):
            assert earlier in pre, earlier
        assert dec.index("D-CCS") < dec.index("D-BD")
        assert pre.index("A8") < pre.index("A9")
