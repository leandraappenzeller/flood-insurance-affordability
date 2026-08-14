"""
tests/test_sq4_protection_margins.py
====================================
The final SQ3 protection-margin architecture, author-approved 2026-08-14.

WHAT THESE TESTS PROTECT
------------------------
**The strict estimand.** The combined deductible is the one genuinely new
quantity, and the thing that makes it new is a rule about which policies count:
a contents contract with an unreadable deductible is UNKNOWN, not zero. SQ2
records it as zero on purpose and must keep doing so. The tests pin the rule in
both directions — no-contents policies stay in with a zero contents component,
unknown-contents policies leave numerator AND denominator — and pin that SQ2's
own sources are untouched.

**The building deductible's model, against its own reclassification.** Its role
changed; its numbers must not. A test asserts the coefficient, denominator,
sample and controls are byte-for-byte the approved ones while the role string is
the new one.

**The two contents estimands.** Equal-tract and policy-weighted answer different
questions, the policy-weighted one is built from counts, and "building-only" is
a verified identity rather than a synonym for 1 - CCS.

**The absences.** No H6c, no hypothesis, no composite index, no mediation, no
household-level claim, no promoted contents-deductible coefficient, no CTU
model, and nothing pending that has actually been decided.

Model-fitting tests build the real frames and skip when the inputs are absent.

RUN
---
  python -m pytest tests/test_sq4_protection_margins.py -v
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
    spec = importlib.util.spec_from_file_location(alias,
                                                  os.path.join(_SRC, stem))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[alias] = mod
    spec.loader.exec_module(mod)
    return mod


eq = _load("11_SQ3_equity.py", "_pm_eq")
rb = _load("11b_SQ3_robustness.py", "_pm_rb")

_EQ_SRC = io.open(os.path.join(_SRC, "11_SQ3_equity.py"), encoding="utf-8").read()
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
    """Executable source: no comments, no docstrings, no string literals.

    Both modules state at length what they do NOT do — no mediation, no causal
    choice claim, no household reading. A raw scan reads each denial as the
    offence."""
    return ast.unparse(ast.fix_missing_locations(
        _Blank().visit(ast.parse(text))))


_EQ_CODE = _code_only(_EQ_SRC)
_RB_CODE = _code_only(_RB_SRC)


def _fn(text: str, name: str) -> str:
    tree = ast.parse(text)
    return ast.unparse(next(n for n in ast.walk(tree)
                            if isinstance(n, ast.FunctionDef)
                            and n.name == name))


def _flat(text: str) -> str:
    return re.sub(r"\s+", " ",
                  re.sub(r"""["']\s*\n\s*[fr]?["']""", "", text))


def _prose(name: str) -> str:
    return re.sub(r"[*>`|]", " ", re.sub(
        r"\s+", " ", io.open(os.path.join(_ROOT, "docs", name),
                             encoding="utf-8").read()))


_PARQUET = os.path.join(_ROOT, "data", "processed", "dyn_panel_tract.parquet")
_HAVE = os.path.exists(_PARQUET)
_c: dict = {}


def _fit():
    """(p2 frame, combined, building, composition, contents-descriptive)."""
    if not _HAVE:
        pytest.skip("dyn_panel_tract.parquet absent")
    if "cd" not in _c:
        du, _ = eq.prepare_analysis_universe()
        _p1, p2, _v = eq.build_d1_samples(du)
        _c["du"], _c["p2"] = du, p2
        _c["cd"] = eq.compute_combined_deductible(p2)
        _c["bd"] = eq.compute_building_deductible(p2)
        _c["ccp"] = eq.compute_contents_composition(p2)
        _c["cdd"] = eq.compute_contents_deductible_descriptive(p2)
    return _c["p2"], _c["cd"], _c["bd"], _c["ccp"], _c["cdd"]


# =============================================================
# 1-7  Architecture: nothing approved moved
# =============================================================

class TestArchitecture:

    def test_no_h6c_is_created(self):
        for label, code in (("12", _EQ_CODE), ("12b", _RB_CODE)):
            assert "h6c" not in code.lower(), label
        for label, text in (("12", _EQ_SRC), ("12b", _RB_SRC)):
            for line in text.splitlines():
                if "h6c" in line.lower():
                    assert any(w in line.lower() for w in
                               ("no ", "not ", "never", "former", "retired",
                                "no longer", "relabelled", "d-h6c-appendix")), \
                        f"{label}: {line.strip()}"

    def test_no_new_hypothesis_and_nothing_confirmatory(self):
        _p2, cd, bd, ccp, cdd = _fit()
        for name, t in (("combined", cd["table"]), ("building", bd["table"]),
                        ("composition", ccp["boundary"]),
                        ("contents descriptive", cdd["summary"])):
            assert not t["confirmatory"].any(), name
        for t in (cd["table"], bd["table"], cdd["summary"]):
            assert t["hypothesis_label"].str.startswith("none").all()
            assert t["hypothesis_label"].str.contains("no H6c").all()
            assert t["hypothesis_label"].str.contains("not renumbered").all()
        assert "only confirmatory test" in _EQ_SRC

    def test_h6a_and_h6b_are_untouched(self):
        if not _HAVE:
            pytest.skip("data absent")
        _fit()
        d1 = eq.compute_d1_section(_c["du"])
        p1 = d1["part1"]["table"].pipe(lambda t: t[t["primary"]].iloc[0])
        p2 = d1["part2"]["table"].pipe(lambda t: t[t["primary"]].iloc[0])
        assert int(p1["n"]) == 82_386 and int(p1["n_counties"]) == 3_142
        assert np.isclose(float(p1["poverty_ape_pp_per_10pp"]), -3.783344,
                          atol=5e-6)
        assert int(p2["n"]) == 64_015 and int(p2["n_counties"]) == 2_927
        assert np.isclose(float(p2["poverty_coef_per_pp"]), -0.019647, atol=5e-6)
        assert np.isclose(float(p2["pct_per_10pp"]), -17.84, atol=5e-3)

    def test_coverage_per_policy_is_untouched(self):
        p2, *_ = _fit()
        t = eq.compute_coverage_per_policy(p2)["table"].iloc[0]
        assert int(t["n"]) == 64_015
        assert np.isclose(float(t["dollars_per_10pp"]), -18790.5, atol=0.1)

    def test_the_approved_ccs_model_is_untouched(self):
        p2, *_ = _fit()
        t = eq.compute_contents_coverage_share(p2)["table"].iloc[0]
        assert eq.CCS_OUTCOME_FORMULA == "n_contents_y1 / n_policies_y1"
        assert int(t["n"]) == 64_015
        assert t["model"] == eq.CCS_MODEL_LABEL
        assert "Papke-Wooldridge" in eq.CCS_MODEL_LABEL
        assert np.isclose(float(t["poverty_ape_pp_per_10pp"]), -3.678, atol=5e-3)
        assert not bool(t["binomial_likelihood_used"])
        assert not bool(t["policy_weighted"])

    def test_h7_h8_h9_and_section_1_3_still_exist_unrenamed(self):
        for name in ("compute_h7a", "compute_h7b", "compute_h8a_report",
                     "compute_h8b", "compute_h8c", "compute_h9",
                     "compute_policy_count_section"):
            assert hasattr(eq, name), name

    def test_the_five_margins_are_declared_in_order(self):
        q = eq.PROTECTION_MARGIN_QUESTIONS
        assert len(q) == 5
        assert q[0][0] == "HOW MUCH PROTECTION?"
        assert q[1][0] == "WHAT IS PROTECTED?"
        assert q[2][0] == "HOW MUCH RISK REMAINS?"
        assert q[3][0] == "WHAT DRIVES RETAINED RISK?"
        assert q[4][0].startswith("APPENDIX")
        assert "NO COMPOSITE INDEX" in eq.MULTI_MARGIN_NOTE


# =============================================================
# 8-16  The strict combined estimand
# =============================================================

class TestStrictEstimand:

    def test_strict_eligibility_requires_a_valid_building_code(self):
        src = _fn(_EQ_SRC, "sq4_contract_term_aggregate")
        assert "strict = f'({ded_b}) IS NOT NULL AND (NOT {has_c} OR ({ded_c}) IS NOT NULL)'" \
            in _flat(src) or "IS NOT NULL AND" in src
        assert "({ded_b}) IS NOT NULL AND" in _flat(src)

    def test_contents_covered_with_invalid_code_is_excluded(self):
        flat = _flat(_fn(_EQ_SRC, "sq4_contract_term_aggregate"))
        # the eligibility predicate demands a contents code WHEN contents exist
        assert "NOT {has_c} OR ({ded_c}) IS NOT NULL" in flat
        # and the excluded set is counted, not silently dropped
        assert "n_strict_excluded" in flat
        assert "ded_b_strict_excluded_sum" in flat
        _p2, cd, *_ = _fit()
        a = cd["audit"]
        m = a[a["row"] == "strict_rule_audit"].iloc[0]
        assert float(m["n_policies_excluded_by_strict_rule"]) > 0
        assert not bool(m["unknown_contents_deductible_treated_as_zero"])

    def test_a_no_contents_policy_is_retained_with_a_zero_component(self):
        flat = _flat(_fn(_EQ_SRC, "sq4_contract_term_aggregate"))
        assert "CASE WHEN {has_c} THEN ({ded_c}) ELSE 0 END" in flat
        _p2, cd, *_ = _fit()
        a = cd["audit"]
        m = a[a["row"] == "strict_rule_audit"].iloc[0]
        assert bool(m["structural_zero_contents_component_retained"])
        # strict-eligible policies must outnumber both-coverage policies
        assert (float(m["total_strict_eligible_policies"])
                > float(m["total_valid_building_code_policies"]) * 0.99)

    def test_unknown_is_never_converted_to_an_observed_zero(self):
        """COALESCE is the mechanism that would do it, and it must not appear
        anywhere in the SQ3 strict path."""
        flat = _flat(_fn(_EQ_SRC, "sq4_contract_term_aggregate"))
        assert "COALESCE" not in flat
        for name in ("build_cd_frame", "build_cd_sample",
                     "compute_combined_deductible"):
            assert "COALESCE" not in _fn(_EQ_SRC, name), name
            assert "fillna(0)" not in _fn(_EQ_SRC, name), name

    def test_the_denominator_is_the_strict_eligible_count(self):
        assert eq.CD_OUTCOME_FORMULA == "ded_k_strict_sum / n_ded_k_strict"
        src = _fn(_EQ_SRC, "build_cd_frame")
        assert "n = d['n_ded_k_strict'].astype(float)" in src
        assert "num = d['ded_k_strict_sum'].astype(float)" in src
        assert "num / n.replace(0, np.nan)" in src
        _p2, cd, *_ = _fit()
        t = cd["table"].iloc[0]
        assert t["denominator"] == "n_ded_k_strict"

    def test_n_policies_is_never_the_denominator(self):
        for name in ("build_cd_frame", "build_cd_sample",
                     "compute_combined_deductible"):
            src = _fn(_EQ_SRC, name)
            assert "/ d['n_policies_y1']" not in src, name
            assert "n_policies_y1'])" not in src.replace(
                "float(d['n_policies_y1'].sum())", ""), name
        _p2, cd, *_ = _fit()
        assert not bool(cd["table"].iloc[0]["n_policies_denominator_used"])

    def test_the_legacy_ded_k_sum_is_not_reused_as_the_primary(self):
        for name in ("build_cd_frame", "build_cd_sample"):
            assert "ded_k_sum_y1" not in _fn(_EQ_SRC, name), name
        # In compute_combined_deductible the name appears exactly once, inside
        # the forbidden-control guard — a BAN on it, not a use of it. Assert
        # that is the only occurrence rather than that it is absent.
        body = _fn(_EQ_SRC, "compute_combined_deductible")
        assert body.count("ded_k_sum_y1") == 1
        i = body.index("ded_k_sum_y1")
        assert "stray" in body[i:i + 400] and "may never enter" in body
        # it appears ONLY in the audit, as the comparison it exists to be
        assert "ded_k_sum_y1" in _fn(_EQ_SRC, "compute_cd_sample_audit")
        _p2, cd, *_ = _fit()
        assert not bool(cd["table"].iloc[0]["legacy_sq2_convention_used"])

    def test_the_affected_policies_are_audited_not_just_dropped(self):
        _p2, cd, *_ = _fit()
        a = cd["audit"]
        m = a[a["row"] == "strict_rule_audit"].iloc[0]
        for col in ("n_policies_excluded_by_strict_rule",
                    "share_policies_excluded_by_strict_rule",
                    "n_tracts_affected_by_strict_rule",
                    "max_abs_difference_vs_legacy_convention",
                    "excluded_policy_definition", "adoption_reason"):
            assert col in a.columns, col
        assert float(m["share_policies_excluded_by_strict_rule"]) < 1e-3
        assert "MEASUREMENT" in str(m["adoption_reason"])
        assert "not material coefficient bias" in str(m["adoption_reason"])
        assert set(a["row"]) >= {"strict_rule_audit", "profile_affected_tracts",
                                 "profile_unaffected_tracts"}

    def test_the_denominator_is_not_rounded(self):
        _p2, cd, *_ = _fit()
        a = cd["audit"]
        m = a[a["row"] == "strict_rule_audit"].iloc[0]
        assert not bool(m["denominator_rounded"])
        assert int(m["denominator_non_integer_tracts"]) > 0
        for name in ("build_cd_frame", "sq4_contract_term_aggregate"):
            src = _code_only(_fn(_EQ_SRC, name))
            assert ".round(" not in src, name
            assert "astype(int)" not in src, name

    def test_the_sq2_sources_are_untouched(self):
        """The whole point of building this inside SQ3."""
        for f in ("src/10_SQ2_indicators.py", "src/sq2_core.py"):
            src = io.open(os.path.join(_ROOT, f), encoding="utf-8").read()
            for banned in ("ded_k_strict", "n_ded_k_strict", "strict_eligible",
                           "combined_ded_per_policy", "CD_STRICT_RULE"):
                assert banned not in src, f"{f}: {banned}"
        _p2, cd, *_ = _fit()
        assert not bool(cd["table"].iloc[0]["sq2_source_modified"])
        assert "SQ2" in eq.CD_VS_SQ2_NOTE
        assert "preserved upstream" in eq.CD_VS_SQ2_NOTE

    def test_the_aggregate_ties_out_against_the_sq2_panel(self):
        _p2, cd, *_ = _fit()
        tie = cd["tie_out"]
        assert len(tie) == 3
        assert tie["passed"].all()
        assert float(tie["max_abs_diff"].max()) < 1e-9
        assert "raise AssertionError" in _fn(
            _EQ_SRC, "assert_contract_aggregate_ties_out")

    def test_no_fabricated_zero_combined_outcome(self):
        p2, cd, *_ = _fit()
        f = eq.build_cd_frame(p2)
        undef = f[~f["cd_has_strict_policy"]]
        assert bool(undef[eq.CD_OUTCOME].isna().all())
        s = cd["frame"]
        assert int((s[eq.CD_OUTCOME] <= 0).sum()) == 0
        assert "Undefined is NOT zero" in _flat(_fn(_EQ_SRC, "build_cd_frame"))


# =============================================================
# 17-28  The combined-deductible model
# =============================================================

class TestCombinedModel:

    def test_raw_dollar_ols_primary(self):
        _p2, cd, *_ = _fit()
        t = cd["table"].iloc[0]
        assert bool(t["primary"])
        assert t["scale"] == "raw dollars"
        assert t["transform"] == "none (raw dollars)"
        assert t["poverty_form"] == "linear"
        assert np.isclose(float(t["dollars_per_10pp"]),
                          10.0 * float(t["dollars_per_1pp"]), rtol=1e-12)

    def test_log_robustness_uses_log_not_log1p(self):
        p2, cd, *_ = _fit()
        lg = eq.compute_combined_deductible(
            p2, sub=eq.build_cd_sample(p2), spec="log_dollars",
            spec_label="robustness", log_scale=True)["table"].iloc[0]
        assert lg["transform"] == "log()"
        assert not bool(lg["log1p_used"])
        assert not bool(lg["primary"])
        assert lg["interpretation_formula"] == "100*(exp(10*beta) - 1), exact"
        b = float(lg["poverty_coef"])
        assert np.isclose(float(lg["pct_per_10pp"]),
                          100.0 * (np.exp(10.0 * b) - 1.0), rtol=1e-12)
        assert "np.log(y_raw) if log_scale else y_raw" in _fn(
            _EQ_SRC, "compute_combined_deductible")
        assert "np.log1p" not in _fn(_EQ_SRC, "compute_combined_deductible")
        assert not rb.run_combined_deductible_log_robustness.__doc__ is None

    def test_the_log_fit_is_not_equally_preferred(self):
        doc = re.sub(r"\s+", " ",
                     rb.run_combined_deductible_log_robustness.__doc__)
        assert "NOT an equally preferred model" in doc
        assert "log(), NOT log1p()" in doc

    def test_exact_d1_controls_state_fe_and_county_clustering(self):
        assert eq.D1_PRIMARY == ["poverty_pct", "log_owner_occ", "flood_eal"]
        src = _fn(_EQ_SRC, "compute_combined_deductible")
        assert "_d1_design(d, D1_PRIMARY)" in src
        assert "county = d['county'].to_numpy()" in src
        assert "cluster=county" in src
        assert "may never enter this model" in src
        _p2, cd, *_ = _fit()
        t = cd["table"].iloc[0]
        assert t["controls"] == "log_owner_occ + flood_eal + State FE"
        assert t["inference"] == "county-clustered"
        assert int(t["k"]) > 4

    @pytest.mark.parametrize("banned", [
        "n_policies_y1", "n_ded_b_y1", "n_ded_k_strict", "ded_k_sum_y1",
        "median_hh_income", "FIAR_median", "median_premium", "cov_sum_y1",
        "cov_per_policy", "owner_share", "mortgage_share", "log_pop",
        "sfha_share", "prefirm_share", "bd_per_policy", "contents_takeup",
    ])
    def test_no_forbidden_control(self, banned):
        _p2, cd, *_ = _fit()
        assert banned not in set(cd["coeffs"]["term"])

    def test_equal_tract_no_floor_no_outlier_deletion(self):
        _p2, cd, *_ = _fit()
        t = cd["table"].iloc[0]
        assert t["weighting"] == "equal tract"
        assert t["min_policy_floor"] == "none"
        assert int(t["observations_removed_for_influence"]) == 0
        code = _code_only(_fn(_EQ_SRC, "compute_combined_deductible"))
        for b in ("weights=", "var_weights", "cooks", "winsor", "trim",
                  "drop_top"):
            assert b.lower() not in code.lower(), b
        assert float(cd["frame"]["n_policies_y1"].min()) < 5.0

    def test_the_non_monotonic_qualification_is_present(self):
        _p2, cd, *_ = _fit()
        t = cd["table"].iloc[0]
        assert not bool(t["monotonic_claim_made"])
        assert not bool(t["decile_mean_monotone_increasing"])
        txt = str(t["shape_statement"]).lower()
        assert "plateaus" in txt
        assert "reverses slightly" in txt or "flattens" in txt
        assert "Combined deductibles" in str(t["shape_statement"])
        assert "PARSIMONIOUS SUMMARY" in str(t["shape_qualification"])
        assert "not a claim" in str(t["shape_qualification"])
        # and the final summary prints it, not just the table
        fs = _fn(_EQ_SRC, "print_final_summary")
        assert "plateaus in the upper" in fs

    def test_no_threshold_and_no_segmented_model(self):
        _p2, cd, *_ = _fit()
        t = cd["table"].iloc[0]
        assert not bool(t["segmented_regression_fitted"])
        assert not bool(t["threshold_search_performed"])
        assert not bool(t["spline_or_polynomial_primary"])
        blob = _code_only("\n".join(
            _fn(_EQ_SRC, n) for n in
            ("build_cd_frame", "build_cd_sample", "compute_combined_deductible",
             "compute_cd_poverty_profile", "sq4_contract_term_aggregate")))
        for b in ("segmented", "breakpoint", "piecewise", "spline",
                  "threshold", "hansen", "poverty_sq", "polyfit"):
            assert b.lower() not in blob.lower(), b

    def test_the_sample_matches_the_diagnostic(self):
        _p2, cd, *_ = _fit()
        t = cd["table"].iloc[0]
        assert int(t["n"]) == 63_955
        assert int(t["n_counties"]) == 2_927
        assert int(t["n_states"]) == 51


# =============================================================
# 29-32  Building deductible: role changed, model not
# =============================================================

class TestBuildingDecomposition:

    def test_the_model_is_unchanged_in_every_numeric_respect(self):
        _p2, _cd, bd, *_ = _fit()
        t = bd["table"].iloc[0]
        assert eq.BD_OUTCOME_FORMULA == "ded_b_sum_y1 / n_ded_b_y1"
        assert t["denominator"] == "n_ded_b_y1"
        assert int(t["n"]) == 63_956 and int(t["n_counties"]) == 2_927
        assert np.isclose(float(t["poverty_coef"]), 8.696647, atol=1e-6)
        assert np.isclose(float(t["dollars_per_10pp"]), 86.96647, atol=1e-5)
        assert t["scale"] == "raw dollars" and t["poverty_form"] == "linear"
        assert t["controls"] == "log_owner_occ + flood_eal + State FE"
        assert t["inference"] == "county-clustered"
        assert t["weighting"] == "equal tract"
        assert t["min_policy_floor"] == "none"
        assert bool(t["primary"])

    def test_only_the_role_string_changed(self):
        assert "DECOMPOSITION" in eq.BD_ANALYSIS_ROLE
        assert "which insured component" in eq.BD_ANALYSIS_ROLE
        assert hasattr(eq, "BD_ROLE_CHANGE_NOTE")
        note = eq.BD_ROLE_CHANGE_NOTE
        assert "model is" in note and "UNCHANGED" in note
        for token in ("same formula", "same n_ded_b_y1 denominator",
                      "same sample", "same county clustering",
                      "same raw-dollar primary", "same log robustness"):
            assert token in note, token

    def test_it_is_not_refit_with_different_controls(self):
        p2, _cd, bd, *_ = _fit()
        assert set(bd["coeffs"]["term"]) == {"const", "poverty_pct",
                                             "log_owner_occ", "flood_eal"}
        # the log robustness in 12b still calls 12's own function
        assert "_EQ.compute_building_deductible(" in _fn(
            _RB_SRC, "run_building_deductible_log_robustness")

    def test_the_decomposition_is_arithmetic_not_mediation(self):
        _p2, cd, bd, ccp, _cdd = _fit()
        dec = eq.compute_deductible_decomposition(cd, bd, ccp)
        assert (dec["explanation_type"] == "arithmetic / compositional").all()
        assert not dec["is_mediation_analysis"].any()
        assert not dec["is_causal"].any()
        assert len(dec) == 10
        assert np.allclose(dec["mean_contents_component"],
                           dec["mean_combined_deductible"]
                           - dec["mean_building_deductible"], rtol=1e-9)
        # the finding: building carries the gradient
        assert bool(dec["combined_gradient_flatter_than_building"].iloc[0])
        assert bool(dec["contents_component_falls_with_poverty"].iloc[0])
        for col in ("policy_weighted_contents_share",
                    "policy_weighted_building_only_share"):
            assert col in dec.columns, col


# =============================================================
# 33-46  Contents composition
# =============================================================

class TestContentsComposition:

    def test_the_building_only_identity_is_verified_per_tract(self):
        _p2, _cd, _bd, ccp, _cdd = _fit()
        idn = ccp["identity"]
        assert bool(idn["building_only_identity_verified"].iloc[0])
        nei = float(idn.loc[idn["quantity"] == "neither coverage",
                            "n_policies"].iloc[0])
        assert nei == 0.0
        assert float(idn["max_per_tract_identity_gap"].iloc[0]) < 1e-6
        assert "raise AssertionError" in _fn(
            _EQ_SRC, "compute_building_only_identity")
        assert "may NOT be called a building-only share" in _flat(
            _fn(_EQ_SRC, "compute_building_only_identity"))

    def test_the_contents_only_caveat_is_recorded(self):
        _p2, _cd, _bd, ccp, _cdd = _fit()
        idn = ccp["identity"]
        co = float(idn.loc[idn["quantity"].str.startswith("contents only"),
                           "n_policies"].iloc[0])
        assert co > 0
        assert (idn["ccs_means"]
                == "share of observed policies CARRYING CONTENTS COVERAGE").all()
        assert (idn["ccs_does_not_mean"]
                .str.contains("BOTH building and contents")).all()
        assert "0.12" in eq.CCP_CONTENTS_ONLY_CAVEAT or \
            "small number" in eq.CCP_CONTENTS_ONLY_CAVEAT

    def test_the_composition_split_partitions_the_policies(self):
        _p2, _cd, _bd, ccp, _cdd = _fit()
        idn = ccp["identity"]
        assert np.isclose(idn["n_policies"].sum(),
                          float(idn["total_policies"].iloc[0]), rtol=1e-9)
        assert np.isclose(idn["share"].sum(), 1.0, atol=1e-9)

    def test_policy_weighted_shares_come_from_counts(self):
        src = _fn(_EQ_SRC, "_ccp_rows")
        assert "pol = float(k['n_policies_y1'].sum())" in src
        assert "cnt = float(k['n_contents_y1'].sum())" in src
        assert "'policy_weighted_contents_share': cnt / pol" in src
        _p2, _cd, _bd, ccp, _cdd = _fit()
        for t in (ccp["poverty"], ccp["income"]):
            assert t["policy_weighted_from_counts_not_tract_means"].all()
            assert np.allclose(t["total_policies_with_contents"]
                               / t["total_policies"],
                               t["policy_weighted_contents_share"], rtol=1e-12)
            assert np.allclose(t["policy_weighted_contents_share"]
                               + t["policy_weighted_building_only_share"],
                               1.0, atol=1e-12)

    def test_the_two_estimands_stay_distinct(self):
        _p2, _cd, _bd, ccp, _cdd = _fit()
        for t in (ccp["poverty"], ccp["income"]):
            assert t["equal_tract_and_policy_weighted_kept_distinct"].all()
            assert "mean_ccs_equal_tract" in t.columns
            assert "policy_weighted_contents_share" in t.columns
            assert not np.allclose(t["mean_ccs_equal_tract"],
                                   t["policy_weighted_contents_share"],
                                   atol=1e-6)
        assert "never conflated" in eq.CCP_WEIGHTING_NOTE.lower() or \
            "different questions" in eq.CCP_WEIGHTING_NOTE

    def test_the_poverty_decile_table_exists_and_shows_the_gradient(self):
        _p2, _cd, _bd, ccp, _cdd = _fit()
        p = ccp["poverty"]
        assert len(p) == 10
        assert bool(p["building_only_rises_with_poverty"].iloc[0])
        assert float(p["building_only_gap_d1_to_d10"].iloc[0]) > 0.05
        assert (float(p["policy_weighted_building_only_share"].iloc[-1])
                > 2 * float(p["policy_weighted_building_only_share"].iloc[0]) * 0.9)

    def test_the_income_tercile_table_reuses_the_project_cuts(self):
        _p2, _cd, _bd, ccp, _cdd = _fit()
        i = ccp["income"]
        assert list(i["income_group"]) == list(eq.INCOME_GROUPS)
        assert not i["new_tercile_method_invented"].any()
        assert (i["tercile_source"]
                .str.contains("national_income_tercile_cuts")).all()
        assert (i["tercile_weighting"]
                == "policy-weighted national terciles").all()
        assert not i["tercile_is_year_specific"].any()
        lo, hi = eq._income_cuts()
        assert np.isclose(float(i["tercile_low_cut_usd"].iloc[0]), lo)
        assert np.isclose(float(i["tercile_high_cut_usd"].iloc[0]), hi)
        # low-income tracts carry the highest building-only share
        assert (float(i["policy_weighted_building_only_share"].iloc[0])
                > float(i["policy_weighted_building_only_share"].iloc[-1]))

    def test_no_new_tercile_method_is_constructed(self):
        code = _code_only(_fn(_EQ_SRC, "compute_contents_composition"))
        for b in ("weighted_quantiles", "tercile_cuts("):
            assert b not in code, b
        assert "_income_cuts()" in _fn(_EQ_SRC, "compute_contents_composition")

    def test_the_boundary_decomposition_is_supporting_only(self):
        _p2, _cd, _bd, ccp, _cdd = _fit()
        b = ccp["boundary"]
        assert len(b) == 3
        assert not b["replaces_approved_ccs"].any()
        assert not b["is_a_hypothesis"].any()
        assert not b["confirmatory"].any()
        assert not b["new_inference_family_declared"].any()
        assert (b["role"].str.contains("SUPPORTING / APPENDIX DECOMPOSITION")).all()
        # MOVED 2026-08-14 out of the primary tree
        assert not b["is_a_primary_outcome"].any()
        assert (b["written_to"] == "output/tables/sq3/descriptive/").all()
        assert (b["headline_quantity"]
                .str.contains("average partial effect")).all()
        assert "poverty_log_odds_technical_only" in b.columns
        # directions
        z = b[b["view"].str.startswith("Pr(CCS == 0)")].iloc[0]
        o = b[b["view"].str.startswith("Pr(CCS == 1)")].iloc[0]
        assert float(z["poverty_ape_pp_per_10pp"]) > 0
        assert float(o["poverty_ape_pp_per_10pp"]) < 0

    def test_the_within_state_support_is_retained(self):
        _p2, _cd, _bd, ccp, _cdd = _fit()
        w = ccp["within_state"]
        assert len(w) == 10
        assert w["descriptive_only"].all()
        assert bool(w["sign_matches_national"].iloc[0])
        assert float(w["within_state_share_of_national_range"].iloc[0]) > 0.5

    def test_the_floor_sensitivity_is_a_different_population(self):
        if not _HAVE:
            pytest.skip("data absent")
        _fit()
        f = rb.run_contents_composition_floors(_c["du"])
        # RETIRED 2026-08-14: >= 5 is the single targeted small-denominator
        # sensitivity; the >= 10 view left the architecture entirely.
        assert set(f["floor"]) == {0, 5}
        assert rb.CCP_FLOORS == (5,)
        assert f["is_the_only_small_denominator_sensitivity"].all()
        assert "r_contents_composition_floor10" in \
            rb.RETIRED_ROBUSTNESS_OUTPUTS
        assert not f["is_a_cleaning_step"].any()
        assert not f["is_a_corrected_sample"].any()
        assert not f["is_the_preferred_population"].any()
        assert not f["replaces_approved_primary"].any()
        assert (f["note"].str.contains("DIFFERENT POPULATION")).all()
        f5 = f[f["floor"] == 5]
        assert float(f5["share_policies_retained"].iloc[0]) > 0.9
        assert float(f5["building_only_gap_d1_to_d10"].iloc[0]) > 0.05
        assert "cleaning" not in _code_only(
            _fn(_RB_SRC, "run_contents_composition_floors")).lower()

    def test_leave_one_state_out_is_retained_and_cannot_overwrite(self):
        if not _HAVE:
            pytest.skip("data absent")
        _fit()
        l = rb.run_contents_composition_leave_one_state_out(_c["du"])
        assert not l["can_overwrite_primary"].any()
        assert not l["replaces_approved_ccs"].any()
        ref = l[l["omitted_state"] == "(none)"]
        assert len(ref) == 1 and ref["spec"].iloc[0] == "full_sample_reference"
        assert int(l["n_states_omitted"].iloc[0]) >= 45
        assert int(l["n_sign_reversals"].iloc[0]) == 0
        assert bool(l["all_significant_at_5pct"].iloc[0])
        assert "_EQ.compute_contents_coverage_share(" in _fn(
            _RB_SRC, "run_contents_composition_leave_one_state_out")

    @pytest.mark.parametrize("banned", [
        "low-income households choose", "poorer people do not insure",
        "households drop contents", "choose building-only",
        "because they cannot afford",
    ])
    def test_no_household_level_wording(self, banned):
        for label, text in (("12", _EQ_SRC), ("12b", _RB_SRC)):
            low = _flat(text).lower()
            if banned in low:
                assert ("not a household" in low or "no claim" in low
                        or "nothing here says" in low), f"{label}: {banned}"
        assert "NOT a household-level claim" in eq.CCP_WORDING
        assert "nothing here says that anyone chose" in eq.CCP_WORDING

    @pytest.mark.parametrize("banned", [
        "has never been studied", "first national analysis", "first study",
        "nobody has examined", "for the first time",
    ])
    def test_no_novelty_claim(self, banned):
        for label, text in (("12", _EQ_SRC), ("12b", _RB_SRC)):
            assert banned not in _flat(text).lower(), label


# =============================================================
# 47-51  Contents deductible
# =============================================================

class TestContentsDeductible:

    def test_the_status_is_appendix_descriptive_only(self):
        assert eq.CDD_STATUS == "AUTHOR-REVIEWED — APPENDIX DESCRIPTIVE ONLY"
        assert eq.DESCRIPTIVE_LABEL == eq.CDD_STATUS
        _p2, _cd, _bd, _ccp, cdd = _fit()
        s = cdd["summary"].iloc[0]
        assert s["status"] == eq.CDD_STATUS
        assert "appendix descriptive" in str(s["analysis_role"]).lower()
        # not pending, not dropped
        low = eq.CDD_STATUS.lower()
        assert "pending" not in low and "dropped" not in low

    def test_no_regression_coefficient_is_promoted(self):
        _p2, _cd, _bd, _ccp, cdd = _fit()
        s = cdd["summary"].iloc[0]
        assert not bool(s["model_fitted"])
        assert not bool(s["coefficient_promoted"])
        for banned in ("poverty_coef", "se_cluster", "p_cluster", "ci_lo_per_pp",
                       "dollars_per_10pp"):
            assert banned not in cdd["summary"].columns, banned
            assert banned not in cdd["profile"].columns, banned
        code = _code_only(_fn(
            _EQ_SRC, "compute_contents_deductible_descriptive"))
        for banned in ("ols(", "_frac_logit", "GLM", "_d1_design"):
            assert banned.lower() not in code.lower(), banned
        assert "coeffs" not in cdd
        assert "table" not in cdd

    def test_the_exact_n_ded_c_denominator(self):
        assert eq.CDD_OUTCOME_FORMULA == "ded_c_sum_y1 / n_ded_c_y1"
        src = _fn(_EQ_SRC, "compute_contents_deductible_descriptive")
        assert "ndc = d['n_ded_c_y1'].astype(float)" in src
        assert "ndc.replace(0, np.nan)" in src
        _p2, _cd, _bd, _ccp, cdd = _fit()
        assert cdd["summary"].iloc[0]["denominator"] == "n_ded_c_y1"

    def test_no_contents_cases_are_undefined_not_zero(self):
        _p2, _cd, _bd, _ccp, cdd = _fit()
        s = cdd["summary"].iloc[0]
        assert not bool(s["undefined_coded_as_zero"])
        assert int(s["n_tracts_no_contents_policy"]) > 0
        assert (int(s["n_tracts_outcome_defined"])
                < int(s["n_tracts_nfip_positive"]))
        assert float(cdd["frame"][eq.CDD_OUTCOME].min()) > 0

    def test_the_selection_caveat_is_present_and_specific(self):
        cav = eq.CDD_SELECTION_CAVEAT
        assert "UNDEFINED" in cav
        assert "patterned by poverty" in cav
        assert "never coded $0" in cav
        _p2, _cd, _bd, _ccp, cdd = _fit()
        assert (cdd["profile"]["selection_caveat"] == cav).all()
        # availability is reported in the same table the levels are read from
        assert "share_outcome_available" in cdd["profile"].columns
        av = cdd["profile"]["share_outcome_available"].to_numpy(float)
        assert av[0] > av[-1]

    def test_the_tiers_carry_no_ordinal_model(self):
        _p2, _cd, _bd, _ccp, cdd = _fit()
        t = cdd["tiers"]
        assert not t["is_ordinal_model"].any()
        assert t["descriptive_only"].all()
        assert len(t) == 10
        cols = [c for c in t.columns if c.startswith("share_")]
        assert np.allclose(t[cols].sum(axis=1), 1.0, atol=1e-9)


# =============================================================
# 52-54  CTU
# =============================================================

class TestCtu:

    def test_ctu_is_not_a_primary_and_no_model_was_added(self):
        """A bare "ctu" substring also matches "structure" and "architecture",
        so match the identifier, not the letters."""
        for label, code in (("12", _EQ_CODE), ("12b", _RB_CODE)):
            assert not re.search(r"\bctu\b", code, re.I), label
        # and no 2023-side column is read, which is what a CTU model would need
        for label, src in (("12", _EQ_SRC), ("12b", _RB_SRC)):
            for name in ("share_contents_y0", "n_contents_y0", "n_policies_y0"):
                assert name not in _code_only(src), f"{label}: {name}"

    def test_no_ctu_output_is_written_by_the_primary_stage(self):
        save = _fn(_EQ_SRC, "save_primary_outputs")
        assert not re.search(r"\bctu\b", save, re.I)
        assert "dynamic_contents" not in save.lower()


# =============================================================
# 55-59  Global guards
# =============================================================

class TestGlobalGuards:

    def test_no_mediation_language_anywhere(self):
        for label, code in (("12", _EQ_CODE), ("12b", _RB_CODE)):
            for banned in ("mediat", "indirect_effect", "causal_pathway"):
                assert banned not in code.lower(), f"{label}: {banned}"
        for label, text in (("12", _EQ_SRC), ("12b", _RB_SRC)):
            low = _flat(text).lower()
            for banned in ("mediation analysis", "indirect effect",
                           "causal pathway", "mediates"):
                if banned in low:
                    assert ("not mediation" in low or "never described as"
                            in low or "is_mediation_analysis" in low), \
                        f"{label}: {banned}"

    @pytest.mark.parametrize("banned", [
        "poorer households choose higher deductibles",
        "poverty causes deductible",
        "optimise premiums through deductible choice",
        "optimize premiums through deductible choice",
    ])
    def test_no_causal_deductible_choice_wording(self, banned):
        low = _flat(_EQ_SRC).lower()
        if banned in low:
            assert ("no claim is made" in low or "not claimed" in low
                    or "no such claim" in low), banned
        assert "No claim is made that poverty causes deductible increases" in \
            _flat(eq.CD_MEANING_LIMITATION)

    def test_flood_eal_is_never_called_a_pure_hazard(self):
        assert eq.D1_PRIMARY == ["poverty_pct", "log_owner_occ", "flood_eal"]
        low = _flat(_EQ_SRC).lower()
        assert "modeled flood expected annual loss" in low
        for banned in ("pure flood hazard", "flood probability",
                       "physical exposure"):
            if banned in low:
                assert "not" in low or "never" in low, banned

    def test_no_composite_index_is_constructed(self):
        _p2, cd, bd, ccp, cdd = _fit()
        mm = eq.compute_multi_margin_summary(
            eq.compute_coverage_per_policy(_c["p2"]),
            eq.compute_contents_coverage_share(_c["p2"]), ccp, cd, bd, cdd)
        assert not mm["composite_index_constructed"].any()
        assert not mm["approved_models_refitted_for_this_table"].any()
        assert not mm["confirmatory"].any()
        assert len(mm) == 6
        assert set(mm["question"]) == {q[0] for q in
                                       eq.PROTECTION_MARGIN_QUESTIONS}
        for col in ("outcome", "concept", "estimand", "population",
                    "model_or_statistic", "poverty_result_per_10pp",
                    "main_limitation", "analysis_role"):
            assert col in mm.columns, col

    def test_no_test_writes_a_canonical_output(self):
        own = io.open(os.path.abspath(__file__), encoding="utf-8").read()
        code = _code_only(own)
        for banned in ("to_csv", "to_parquet", "savefig", "write_manifest"):
            assert banned not in code, banned
        # UPDATED at the 2026-08-14 freeze — see the note in
        # test_sq4_building_deductible.py. The source scan above IS the rule.
        # What the canonical tree contains is the STAGES' business, and since
        # the freeze it correctly contains these files.


# =============================================================
# Status map and documentation
# =============================================================

class TestStatusAndDocs:

    def test_nothing_contract_term_remains_pending(self):
        assert len(eq.CONTRACT_TERM_ESTIMANDS) == 4
        assert len(eq.PENDING_CONTRACT_TERM_ESTIMANDS) == 0
        assert len(eq.FITTED_CONTRACT_TERM_ESTIMANDS) == 3
        assert len(eq.DESCRIPTIVE_CONTRACT_TERM_ESTIMANDS) == 1
        joined = " ".join(l for l, *_ in eq.CONTRACT_TERM_ESTIMANDS).lower()
        for token in ("coverage per policy", "combined deductible per policy",
                      "building deductible per policy",
                      "contents deductible per contents policy"):
            assert token in joined, token
        for _l, _c, status, _w in eq.CONTRACT_TERM_ESTIMANDS:
            assert status in (eq.APPROVED_LABEL, eq.DESCRIPTIVE_LABEL)

    def test_the_console_says_nothing_is_pending(self):
        src = _fn(_EQ_SRC, "_print_primary_models")if False else _EQ_SRC
        assert "No contract-term estimand is awaiting model selection." in src
        assert "NONE remains pending a model-specification decision" in src

    def test_the_legacy_tract_totals_stay_superseded(self):
        for m in ("building_ded", "contents_ded", "combined_ded"):
            assert eq._metric_status(m) == "NOT_CONTRACT_TERM_ESTIMAND"
            assert (rb.metric_architecture_status(m)["architecture_status"]
                    == rb.ARCH_SUPERSEDED)
        note = rb.metric_architecture_status("combined_ded")["architecture_note"]
        assert "STRICT" in note and "not promoted" in note
        note_c = rb.metric_architecture_status("contents_ded")["architecture_note"]
        assert "APPENDIX DESCRIPTIVE" in note_c
        assert "neither pending nor" in note_c

    def test_the_outputs_are_declared_in_save(self):
        src = _fn(_EQ_SRC, "save_primary_outputs")
        for stem in ("03_combined_deductible_per_policy_",
                     "03_combined_deductible_coefficients_",
                     "03_combined_deductible_strict_rule_",
                     "03_contents_composition_by_poverty_",
                     "03_contents_composition_income_terciles_",
                     "contents_composition_boundary_",
                     "03_multi_margin_equity_summary_",
                     "03_multi_margin_by_poverty_",
                     "building_deductible_decomposition_",
                     "contents_deductible_descriptive_",
                     "contents_deductible_tiers_"):
            assert stem in src, stem
        for stem in ("r_combined_deductible_log_",
                     "r_contents_composition_floor5_",
                     "r_contents_composition_leave_one_state_out_"):
            assert stem in _RB_SRC, stem
        # the retired writer is gone and its artefact is actively deleted
        assert 'f"r_contents_composition_floor10_{YEAR}.csv"' not in _RB_SRC
        assert "r_contents_composition_floor10" in rb.RETIRED_ROBUSTNESS_OUTPUTS
        # no invented R numbers
        for n in ("r19_", "r20_", "r21_", "r22_"):
            assert f'"{n}combined' not in _RB_SRC
            assert f'"{n}contents' not in _RB_SRC

    def test_the_policy_file_is_a_declared_stage_input(self):
        paths = [os.path.normpath(i.path) for i in eq.stage_inputs(eq.BASE_DIR)]
        want = os.path.normpath(os.path.join(
            eq.BASE_DIR, "data", "processed", "nfip_sfh_analysis.parquet"))
        assert want in paths

    def test_the_decision_record_carries_the_entry(self):
        d = _prose("decisions_sq4.md")
        assert "D-PROTECTION-MARGINS" in d
        e = d[d.index("D-PROTECTION-MARGINS"):][:14000]
        for token in ("strict valid-code", "ded_k_strict_sum / n_ded_k_strict",
                      "PRIMARY RETAINED-RISK METRIC", "DECOMPOSITION",
                      "APPENDIX DESCRIPTIVE ONLY", "MEASUREMENT",
                      "SQ2 is protected", "not mediation", "no H6c",
                      "not preregistered", "CTU", "modelled flood expected",
                      "plateaus"):
            assert token.lower() in e.lower(), token

    def test_the_preregistration_states_it_was_not_preregistered(self):
        p = _prose("preregistration_sq4.md")
        assert "A10" in p
        e = p[p.index("A10 "):][:9000]
        assert "not preregistered" in e.lower()
        assert "no hypothesis number is created" in e.lower()
        assert "ded_k_strict_sum / n_ded_k_strict" in e

    def test_the_docs_stayed_append_only(self):
        d = _prose("decisions_sq4.md")
        for earlier in ("D-CPP", "D-CCS", "D-BD", "D-H6C-APPENDIX",
                        "D-H6-SPLIT"):
            assert earlier in d, earlier
        assert d.index("D-BD") < d.index("D-PROTECTION-MARGINS")
        p = _prose("preregistration_sq4.md")
        for earlier in ("A6", "A7", "A8", "A9"):
            assert earlier in p, earlier
        assert p.index("A9 ") < p.index("A10 ")
