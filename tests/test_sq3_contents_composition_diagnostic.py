"""
tests/test_sq3_contents_composition_diagnostic.py
=================================================
The locked constraints behind
scripts/sq4_contents_composition_diagnostic.py.

WHY THESE TESTS
---------------
Three things could go wrong here in ways a reader would never catch.

**The word "building-only".** It is a claim about the policy-level data, not a
synonym for 1 - CCS, and the brief forbids using it until the analytical sample
proves it. It turns out that 3,110 contents-only policies DO exist — so "every
policy has building coverage" is false — while the narrower identity the wording
actually needs (no policy carries neither coverage, hence n_policies - n_contents
is exactly the building-only count) is true. The tests pin both halves, because
an audit that concluded "yes" for the wrong reason would be worse than none.

**Equal-tract versus policy-weighted.** These answer different questions — "the
average tract" and "the average observed policy" — and the composition story is
told in both. The tests pin that they live in separately named columns and that
the policy-weighted share is built from COUNTS, never from a mean of tract
shares.

**The approved CCS model.** This script decomposes it; it must never refit it as
something else. Every use goes through 12's own function, and the tests check
that the boundary models are labelled supporting, that leave-one-State-out
cannot overwrite the primary, and that 12 and 12b are untouched.

Artefact checks skip when the diagnostic has not been run.

RUN
---
  python -m pytest tests/test_sq3_contents_composition_diagnostic.py -v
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
                       "sq4_contents_composition_diagnostic.py")
_TAB = os.path.join(_ROOT, "output", "tables", "sq4", "diagnostics",
                    "contents_composition")
_FIG = os.path.join(_ROOT, "output", "figures", "diagnostics",
                    "sq4_contents_composition")

with io.open(_SCRIPT, encoding="utf-8") as _fh:
    _TEXT = _fh.read()
_TREE = ast.parse(_TEXT)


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


def _doc(name: str) -> str:
    return re.sub(r"\s+", " ", ast.get_docstring(_fn(name)) or "")


def _flat(text: str) -> str:
    """Implicit string concatenation collapsed, then whitespace normalised."""
    return re.sub(r"\s+", " ",
                  re.sub(r"""["']\s*\n\s*[fr]?["']""", "", text))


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


def _code_only(text: str = _TEXT) -> str:
    """Executable source: no comments, no docstrings, no string literals.

    The script states at length what it does NOT claim — no mediation, no
    causal mechanism, no household-level reading, no novelty. A raw substring
    scan reads every disclaimer as the offence it denies."""
    return ast.unparse(ast.fix_missing_locations(
        _Blank().visit(ast.parse(text))))


_CODE = _code_only()


# =============================================================
# 1-2, 15, 41-42  The approved CCS model is untouched
# =============================================================

class TestApprovedModelUntouched:

    def test_the_ccs_definition_is_unchanged(self):
        import core_io
        eq = core_io.load_sibling("11_SQ3_equity.py", "_cc_eq_t1")
        assert eq.CCS_OUTCOME_FORMULA == "n_contents_y1 / n_policies_y1"
        assert eq.CCS_MODEL_LABEL.startswith("fractional logit")
        assert "Papke-Wooldridge" in eq.CCS_MODEL_LABEL

    def test_every_approved_model_use_goes_through_12(self):
        """The script may refit the approved specification on a subsample; it
        may never write a second copy of it."""
        for name in ("boundary_models", "leave_one_state_out"):
            assert "eq.compute_contents_coverage_share(" in _body(name), name
        # the flood-EAL check uses 12's estimator function, not its own IRLS
        assert "eq._frac_logit(" in _body("flood_eal_nested")
        code = _code_only(_body("flood_eal_nested"))
        for banned in ("IRLS", "while", "newton"):
            assert banned.lower() not in code.lower(), banned

    def test_no_policy_weighting_enters_the_approved_model(self):
        for name in ("boundary_models", "leave_one_state_out",
                     "flood_eal_nested"):
            code = _code_only(_body(name))
            for banned in ("weights=", "var_weights", "freq_weights",
                           "sqrt(w"):
                assert banned not in code, f"{name}: {banned}"

    def test_the_sq4_sources_never_read_this_script_or_its_artefacts(self):
        """The diagnostic must not become an input to the primary stages.

        UPDATED after the 2026-08-14 implementation. The original form asserted
        that 12 and 12b mention no composition symbol at all — true while the
        diagnostic stood alone, wrong once the composition block was
        implemented: 12 now owns `compute_contents_composition`,
        `building_only_share` and `n_building_only` as its own code.

        What must still hold is the thing that assertion stood in for: neither
        stage imports this script, reads its diagnostic tables, or takes a
        number from it. They recompute."""
        diag_dir = "output/tables/sq4/diagnostics"
        for f in ("src/11_SQ3_equity.py", "src/11b_SQ3_robustness.py"):
            with io.open(os.path.join(_ROOT, f), encoding="utf-8") as fh:
                raw = fh.read()
            code = _code_only(raw).replace(os.sep, "/")
            text = raw.replace(os.sep, "/")
            assert "sq4_contents_composition_diagnostic" not in code, f
            assert diag_dir not in code, f
            for line in text.splitlines():
                if "sq4_contents_composition_diagnostic" in line:
                    assert ("provenance" in line.lower()
                            or line.lstrip().startswith("#")), line.strip()

    def test_the_write_guard_exists_and_runs(self):
        assert "def assert_diagnostic_only" in _TEXT
        assert "assert_diagnostic_only()" in _body("main")
        assert "DIAGNOSTIC-ONLY VIOLATION" in _body("assert_diagnostic_only")

    def test_every_write_goes_through_the_guarded_helpers(self):
        for node in ast.walk(_TREE):
            if (isinstance(node, ast.Call)
                    and isinstance(node.func, ast.Attribute)
                    and node.func.attr in ("to_csv", "savefig", "to_parquet")):
                holders = [f.name for f in ast.walk(_TREE)
                           if isinstance(f, ast.FunctionDef)
                           and node in list(ast.walk(f))]
                assert {"_save", "_savefig"} & set(holders), ast.unparse(node)


# =============================================================
# 7-9  The "building-only" audit
# =============================================================

class TestBuildingOnlyAudit:

    def test_the_audit_answers_all_five_questions(self):
        a = _table("01_building_only_definition_audit.csv")
        qs = " ".join(a["question"]).lower()
        for token in ("positive building coverage", "contents-covered policy",
                      "contents-only policies exist", "zero or missing",
                      "mechanically eliminate", "verdict"):
            assert token in qs, token
        assert len(a) == 6                          # A-E plus the verdict

    def test_contents_only_policies_are_audited_and_found(self):
        """The honest answer to A and B here is NO, and the audit must say so
        rather than waving the SFH restrictions at the question."""
        a = _table("01_building_only_definition_audit.csv")
        c = a[a["question"].str.startswith("C.")].iloc[0]
        assert c["answer"] == "YES"
        assert int(c["n"]) > 0
        assert int(a["n_contents_only"].iloc[0]) == int(c["n"])
        for letter in ("A.", "B.", "E."):
            assert a[a["question"].str.startswith(letter)]["answer"].iloc[0] \
                == "NO", letter

    def test_zero_and_missing_building_coverage_are_audited(self):
        a = _table("01_building_only_definition_audit.csv")
        d = a[a["question"].str.startswith("D.")].iloc[0]
        assert "nulls 0" in str(d["detail"])
        assert "negatives 0" in str(d["detail"])
        assert int(d["n"]) > 0                      # zeros DO occur

    def test_the_wording_is_verified_on_the_right_identity(self):
        """Not "every policy has building coverage" — that is false — but "no
        policy has neither", which is what makes 1 - CCS building-only."""
        a = _table("01_building_only_definition_audit.csv")
        assert int(a["n_neither"].iloc[0]) == 0
        assert bool(a["building_only_wording_verified"].iloc[0])
        v = a[a["question"].str.startswith("VERDICT")].iloc[0]
        assert v["answer"] == "YES"
        assert (int(a["policies_total"].iloc[0])
                - int(a["n_both"].iloc[0]) - int(a["n_contents_only"].iloc[0])
                == int(a["n_building_only"].iloc[0]))
        src = _body("building_only_audit")
        assert "int(r['neither']) == 0" in src

    def test_the_identity_is_checked_per_tract_not_only_nationally(self):
        src = _body("build_frame")
        assert "n_policies - n_contents == n_building_only, per tract" in src
        assert "may NOT be called a building-only share" in _flat(src)
        tie = _table("22_tie_out.csv")
        assert tie["passed"].all()
        assert tie["check"].str.contains("per tract").any()

    def test_the_ccs_numerator_caveat_is_recorded(self):
        a = _table("01_building_only_definition_audit.csv")
        note = str(a["ccs_numerator_note"].iloc[0])
        assert "mixes" in note
        assert "not 'share carrying both'" in note or "not \"share carrying both\"" in note


# =============================================================
# 11-15  Partition, weighting, estimands
# =============================================================

class TestComposition:

    def test_the_three_states_are_an_exact_partition(self):
        s = _table("02_ccs_state_counts.csv")
        assert set(s["ccs_state"]) == {"A_no_contents", "B_mixed",
                                       "C_full_contents"}
        assert bool(s["partition_is_exact"].iloc[0])
        assert int(s["n_tracts"].sum()) == int(s["nfip_positive_tracts"].iloc[0])
        assert np.isclose(s["share_of_tracts"].sum(), 1.0, atol=1e-9)
        assert np.isclose(s["share_of_policies"].sum(), 1.0, atol=1e-9)

    def test_the_partition_covers_the_nfip_positive_sample(self):
        s = _table("02_ccs_state_counts.csv")
        assert int(s["nfip_positive_tracts"].iloc[0]) == 64_015

    def test_policy_weighted_shares_are_built_from_counts(self):
        src = _body("_composition_rows")
        assert 'pol = float(k[\'n_policies_y1\'].sum())' in src
        assert 'cnt = float(k[\'n_contents_y1\'].sum())' in src
        assert "'policy_weighted_contents_share': cnt / pol" in src
        # never a mean of tract shares
        assert "k[CCS].mean()" in src        # that one IS the equal-tract column
        for t in ("04_poverty_decile_composition.csv",
                  "06_income_tercile_composition.csv"):
            d = _table(t)
            assert d["policy_weighted_from_counts_not_tract_means"].all(), t
            got = (d["total_policies_with_contents"] / d["total_policies"])
            assert np.allclose(got, d["policy_weighted_contents_share"],
                               rtol=1e-12), t

    def test_equal_tract_and_policy_weighted_stay_distinct(self):
        for t in ("04_poverty_decile_composition.csv",
                  "06_income_tercile_composition.csv"):
            d = _table(t)
            assert d["equal_tract_and_policy_weighted_kept_distinct"].all(), t
            assert "mean_ccs_equal_tract" in d.columns
            assert "policy_weighted_contents_share" in d.columns
            # and they really do differ, so the distinction is not cosmetic
            assert not np.allclose(d["mean_ccs_equal_tract"],
                                   d["policy_weighted_contents_share"],
                                   atol=1e-6), t

    def test_the_two_shares_are_complements(self):
        for t in ("04_poverty_decile_composition.csv",
                  "05_policy_weighted_composition_by_poverty.csv",
                  "06_income_tercile_composition.csv"):
            d = _table(t)
            assert np.allclose(d["policy_weighted_contents_share"]
                               + d["policy_weighted_no_contents_share"],
                               1.0, atol=1e-12), t

    def test_the_poverty_decile_table_answers_the_five_questions(self):
        d = _table("04_poverty_decile_composition.csv")
        assert len(d) == 10
        for col in ("ccs_zero_rises_with_poverty", "ccs_one_falls_with_poverty",
                    "mixed_ccs_falls_with_poverty",
                    "policy_weighted_no_contents_rises_with_poverty",
                    "share_tracts_ccs_zero_monotone",
                    "top_decile_differs_from_trend"):
            assert col in d.columns, col
        # the three tract-state shares partition every decile
        assert np.allclose(d["share_tracts_ccs_zero"] + d["share_tracts_mixed"]
                           + d["share_tracts_ccs_one"], 1.0, atol=1e-9)


# =============================================================
# 17-18  Income terciles
# =============================================================

class TestIncomeTerciles:

    def test_the_project_definition_is_reused(self):
        src = _body("income_composition")
        assert "eq._income_cuts()" in src
        assert "eq.INCOME_GROUPS" in src
        d = _table("06_income_tercile_composition.csv")
        assert not d["new_tercile_method_invented"].any()
        assert (d["tercile_source"].str.contains(
            "national_income_tercile_cuts")).all()
        assert (d["tercile_weighting"] == "policy-weighted national terciles").all()
        assert not d["tercile_is_year_specific"].any()

    def test_no_new_tercile_method_is_constructed(self):
        code = _code_only(_body("income_composition"))
        for banned in ("qcut", "quantile", "tercile_cuts(", "weighted_quantiles"):
            assert banned not in code, banned

    def test_the_three_groups_are_the_projects(self):
        import core_io
        eq = core_io.load_sibling("11_SQ3_equity.py", "_cc_eq_t2")
        d = _table("06_income_tercile_composition.csv")
        assert list(d["income_group"]) == list(eq.INCOME_GROUPS)
        assert float(d["tercile_low_cut_usd"].iloc[0]) \
            < float(d["tercile_high_cut_usd"].iloc[0])
        assert "n_tracts_unclassified" in d.columns


# =============================================================
# 19-20  Boundary models
# =============================================================

class TestBoundaryModels:

    def test_they_are_labelled_supporting(self):
        b = _table("07_boundary_model_apes.csv")
        assert len(b) == 3
        assert not b["replaces_approved_ccs"].any()
        assert not b["is_a_hypothesis"].any()
        assert not b["new_inference_family_declared"].any()
        assert (b["role"].str.contains("SUPPORTING DECOMPOSITION")).all()
        assert (b["role"].str.contains("does NOT replace")).all()

    def test_the_headline_is_the_ape_not_the_logit_coefficient(self):
        b = _table("07_boundary_model_apes.csv")
        assert (b["headline_quantity"].str.contains("average partial effect")).all()
        assert "poverty_log_odds_technical_only" in b.columns
        for col in ("poverty_ape_pp_per_pp", "poverty_ape_pp_per_10pp",
                    "ape_ci_lo_pp_per_10pp", "ape_ci_hi_pp_per_10pp"):
            assert col in b.columns, col

    def test_the_three_views_cover_the_partition(self):
        b = _table("07_boundary_model_apes.csv")
        joined = " ".join(b["outcome"]).lower()
        assert "ccs == 0" in joined and "ccs == 1" in joined
        assert "0 < ccs < 1" in joined
        # the interior model IS the approved estimator, refitted on a subsample
        interior = b[b["outcome"].str.contains("interior")].iloc[0]
        assert "fractional logit" in str(interior["model"]).lower()

    def test_the_controls_and_inference_are_the_approved_ones(self):
        b = _table("07_boundary_model_apes.csv")
        assert (b["controls"] == "log_owner_occ + flood_eal + State FE").all()
        assert (b["inference"] == "county-clustered").all()
        assert (b["weighting"] == "equal tract").all()


# =============================================================
# 21-25  Small books, within-State, State concentration
# =============================================================

class TestRobustnessViews:

    def test_the_small_book_audit_is_descriptive(self):
        s = _table("08_small_book_boundary_audit.csv")
        assert s["descriptive_only"].all()
        assert not s["replaces_approved_primary"].any()
        for col in ("median_n_policies", "p25_n_policies", "p75_n_policies",
                    "share_lt_5_policies", "share_lt_10_policies",
                    "share_exactly_1_policy", "share_of_national_policies"):
            assert col in s.columns, col
        assert (s["row"].str.startswith("poverty_decile")).sum() == 10

    def test_the_floors_are_a_different_population_not_a_cleaning_step(self):
        for f, n in ((5, "09_floor5_composition.csv"),
                     (10, "10_floor10_composition.csv")):
            d = _table(n)
            assert (d["floor"] == f).all()
            assert not d["is_a_cleaning_step"].any()
            assert not d["replaces_approved_primary"].any()
            assert d["descriptive_only"].all()
            assert (d["note"].str.contains("DIFFERENT POPULATION")).all()
            assert 0.0 < float(d["share_tracts_retained"].iloc[0]) < 1.0
            assert len(d) == 10
        code = _code_only(_body("small_book_audit"))
        assert "clean" not in code.lower()

    def test_the_within_state_view_exists_and_is_descriptive(self):
        w = _table("11_within_state_composition.csv")
        assert len(w) == 10
        assert w["descriptive_only"].all()
        for col in ("mean_res_ccs", "mean_res_share_ccs_zero",
                    "mean_res_share_ccs_one", "mean_res_building_only",
                    "within_state_ccs_range",
                    "within_state_sign_matches_national"):
            assert col in w.columns, col
        src = _body("within_state")
        assert "groupby('state_fips')" in src

    def test_state_concentration_is_assessed(self):
        c = _table("21_state_concentration.csv")
        assert len(c) == 51
        assert np.isclose(c["share_of_national_policies"].sum(), 1.0, atol=1e-9)
        assert np.isclose(c["share_of_national_no_contents_policies"].sum(),
                          1.0, atol=1e-9)
        assert c["cumulative_policy_share"].is_monotonic_increasing
        assert c["descriptive_only"].all()

    def test_leave_one_state_out_cannot_overwrite_the_primary(self):
        l = _table("12_leave_one_state_out_ccs.csv")
        assert not l["can_overwrite_primary"].any()
        assert l["diagnostic_only"].all()
        ref = l[l["omitted_state"] == "(none)"]
        assert len(ref) == 1
        assert ref["spec"].iloc[0] == "full_sample_reference"
        # every omission really removed a State
        loo = l[l["omitted_state"] != "(none)"]
        assert len(loo) >= 45
        assert (loo["n"] < int(ref["n"].iloc[0])).all()
        for col in ("loo_min_ape", "loo_max_ape", "loo_median_ape",
                    "n_sign_reversals", "pct_change_vs_full"):
            assert col in l.columns, col
        assert float(l["loo_min_ape"].iloc[0]) <= float(l["loo_max_ape"].iloc[0])


# =============================================================
# 26-29  Flood EAL and affordability
# =============================================================

class TestFloodEalAndAffordability:

    def test_the_nested_model_is_diagnostic_only(self):
        f = _table("13_flood_eal_nested_ccs.csv")
        assert len(f) == 2
        assert f["diagnostic_only"].all()
        assert not f["removes_flood_eal_from_architecture"].any()
        assert not f["replaces_approved_ccs"].any()
        assert set(f["spec"]) == {"M0_no_flood_eal", "M1_with_flood_eal"}
        assert f["n"].nunique() == 1                   # same sample
        assert (f["model"].str.contains("fractional logit")).all()

    def test_flood_eal_is_never_called_a_pure_hazard(self):
        f = _table("13_flood_eal_nested_ccs.csv")
        assert not f["flood_eal_is_pure_hazard"].any()
        assert (f["flood_eal_measure"]
                .str.contains("expected annual loss")).all()
        low = _flat(_TEXT).lower()
        assert "modeled flood expected annual loss" in low
        for banned in ("pure hazard measure", "flood probability",
                       "physical exposure"):
            if banned in low:
                assert ("not a " + banned in low or "not " + banned in low
                        or "never" in low), banned

    def test_the_affordability_view_is_descriptive_only(self):
        a = _table("14_affordability_contents_descriptive.csv")
        assert a["descriptive_only"].all()
        assert not a["causal_affordability_mechanism_claimed"].any()
        for col in ("pearson_ccs_vs_FIAR", "pearson_ccs_vs_premium",
                    "pearson_poverty_vs_FIAR", "pearson_poverty_vs_ccs",
                    "spearman_ccs_vs_FIAR"):
            assert col in a.columns, col
        assert (a["row"].str.startswith("poverty_decile")).sum() == 10
        assert (a["row"].str.startswith("ccs_state")).sum() == 3
        code = _code_only(_body("affordability"))
        for banned in ("ols(", "GLM", "_frac_logit", "regress"):
            assert banned.lower() not in code.lower(), banned

    def test_no_causal_affordability_claim_anywhere(self):
        low = _flat(_TEXT).lower()
        for banned in ("premiums caused", "caused households to drop",
                       "because of affordability",
                       "respond strategically"):
            if banned in low:
                assert ("no claim" in low or "nothing here supports" in low
                        or "not allowed" in low), banned


# =============================================================
# 30-33  CTU and the deductible bridge
# =============================================================

class TestCtuAndBridge:

    def test_ctu_is_a_diagnostic_not_a_primary(self):
        c = _table("15_ctu_dynamic_diagnostic.csv")
        assert c["diagnostic_only"].all()
        assert not c["is_primary"].any()
        assert not c["new_inference_family"].any()
        assert not c["model_fitted"].any()
        assert (c["ctu_definition"]
                .str.contains("share_contents_y0 - share_contents_y1")).all()
        assert (c["ctu_definition"].str.contains("positive = fell")).all()
        code = _code_only(_body("ctu_diagnostic"))
        for banned in ("ols(", "GLM", "_frac_logit", "cluster"):
            assert banned.lower() not in code.lower(), banned

    def test_ctu_reports_availability_before_anything_else(self):
        c = _table("15_ctu_dynamic_diagnostic.csv")
        assert c["row"].iloc[0] == "availability"
        a = c.iloc[0]
        assert int(a["n_with_policies_in_both_years"]) > 0
        assert 0.0 < float(a["share_defined_both_years"]) <= 1.0
        assert (c["row"].str.startswith("poverty_decile")).sum() == 10
        assert (c["row"].str.startswith("income_")).sum() == 3

    def test_the_deductible_bridge_is_arithmetic_not_mediation(self):
        b = _table("16_deductible_composition_bridge.csv")
        assert (b["explanation_type"] == "arithmetic / compositional").all()
        assert not b["is_mediation_analysis"].any()
        assert not b["is_causal"].any()
        for col in ("mean_building_deductible", "mean_combined_deductible",
                    "mean_contents_component", "mean_ccs_equal_tract",
                    "policy_weighted_contents_share",
                    "corr_contents_component_vs_contents_share"):
            assert col in b.columns, col
        assert len(b) == 10
        # the component really is combined minus building
        assert np.allclose(b["mean_contents_component"],
                           b["mean_combined_deductible"]
                           - b["mean_building_deductible"], rtol=1e-9)

    def test_no_mediation_language(self):
        low = _flat(_TEXT).lower()
        for banned in ("mediation analysis", "mediator", "indirect effect",
                       "mediates"):
            if banned in low:
                assert ("not mediation" in low or "no mediation" in low
                        or "is_mediation_analysis" in low), banned
        code = _code_only()
        for banned in ("mediat", "indirect_effect"):
            assert banned not in code.lower(), banned

    def test_the_multi_margin_table_builds_no_index(self):
        m = _table("17_multi_margin_equity_summary.csv")
        assert not m["composite_index_constructed"].any()
        assert m["descriptive_only"].all()
        for col in ("coverage_per_policy",
                    "contents_coverage_share_equal_tract",
                    "policy_share_without_contents", "building_deductible",
                    "combined_deductible_candidate"):
            assert col in m.columns, col
        assert len(m) == 10


# =============================================================
# 34-36  Race
# =============================================================

class TestRace:

    def test_race_is_optional_and_was_skipped(self):
        r = _table("18_optional_race_composition.csv").iloc[0]
        assert not bool(r["validated_variables_present_in_pipeline"])
        assert "SKIPPED" in str(r["action"])
        assert int(r["n_acs_columns_scanned"]) > 0

    def test_no_race_regression_and_no_combined_minority_measure(self):
        r = _table("18_optional_race_composition.csv").iloc[0]
        assert not bool(r["race_regression_fitted"])
        assert not bool(r["combined_minority_measure_used"])
        assert not bool(r["race_control_added"])
        code = _code_only()
        for banned in ("minority_share", "pct_minority", "nonwhite",
                       "non_white"):
            assert banned not in code.lower(), banned
        # Black and Hispanic would be reported separately if they existed
        doc = _doc("race_composition")
        assert "SEPARATELY" in doc
        assert "never combined into a generic 'minority share'" in doc


# =============================================================
# 37-40  Wording guards
# =============================================================

class TestWording:

    @pytest.mark.parametrize("banned", [
        "low-income households choose", "poorer people do not insure",
        "households drop contents", "choose building-only",
        "because they cannot afford",
    ])
    def test_no_household_level_behavioural_claim(self, banned):
        low = _flat(_TEXT).lower()
        if banned in low:
            assert ("do not write" in low or "not allowed" in low
                    or "never" in low), banned

    @pytest.mark.parametrize("banned", [
        "has never been studied", "first national analysis", "first study",
        "nobody has examined", "novel contribution", "for the first time",
    ])
    def test_no_novelty_claim(self, banned):
        low = _flat(_TEXT).lower()
        assert banned not in low, banned

    def test_the_recommendation_disclaims_novelty_explicitly(self):
        r = _table("20_final_recommendation.csv").iloc[0]
        assert not bool(r["novelty_claim_made"])
        note = str(r["novelty_note"]).lower()
        assert "literature question" in note
        assert "outside a code" in note

    def test_the_preferred_tract_level_wording_is_present(self):
        low = _flat(_TEXT).lower()
        assert "higher-poverty tracts contain a larger share of observed nfip policies without contents coverage" in low
        story = _table("19_storyline_evaluation.csv")
        assert not story["household_level_claim"].any()
        assert not story["is_causal_claim"].any()
        assert not story["novelty_claim"].any()

    def test_no_h6c_and_no_hypothesis(self):
        low = _CODE.lower()
        for banned in ("h6c", "hypothesis_verdict", "states_hypothesis"):
            assert banned not in low, banned
        for line in _TEXT.splitlines():
            if "h6c" in line.lower():
                assert any(w in line.lower()
                           for w in ("no ", "not ", "never")), line.strip()


# =============================================================
# 5-6  No canonical output, no commit
# =============================================================

class TestDiagnosticOnly:

    def test_this_script_writes_no_canonical_output(self):
        """UPDATED at the 2026-08-14 freeze.

        This used to assert that NO canonical file carrying the outcome's name
        existed anywhere — a proxy for "this diagnostic does not write into the
        citable tree" that was only valid while the outcome was unapproved.
        The author has since approved it and the canonical run produces those
        files legitimately, so the proxy would now fail on a correct repository.

        The rule is unchanged and is asserted directly instead: every write in
        this script goes through the guarded helpers, and those helpers target
        the diagnostic trees and nothing else."""
        guard = _body("assert_diagnostic_only")
        assert "DIAGNOSTIC-ONLY VIOLATION" in guard
        assert "os.path.abspath(TAB)" in guard and "os.path.abspath(FIG)" in guard
        assert "assert_diagnostic_only()" in _body("main")
        # the two write helpers, and only they, name a destination
        assert "os.path.join(TAB, name)" in _body("_save")
        assert "os.path.join(FIG, name)" in _body("_savefig")
        for holder in ("_save", "_savefig"):
            src = _body(holder)
            for banned in ("PRIM_DIR", "ROB_DIR", "DESC_DIR",
                           "output/tables/sq3/primary"):
                assert banned not in src, f"{holder}: {banned}"

    def test_the_artefacts_landed_where_they_should(self):
        if not os.path.isdir(_TAB):
            pytest.skip("diagnostic not run")
        for name in os.listdir(_TAB):
            assert name.endswith(".csv"), name
        if os.path.isdir(_FIG):
            for name in os.listdir(_FIG):
                assert name.endswith(".png"), name

    def test_every_figure_is_stamped_and_present(self):
        assert 'TAG = "DIAGNOSTIC — NOT A THESIS FIGURE"' in _TEXT
        assert "TAG" in _body("_savefig")
        for f in ("contents_composition_by_poverty.png",
                  "policy_share_without_contents_by_poverty.png",
                  "ccs_boundary_states_by_poverty.png",
                  "contents_composition_within_state.png",
                  "contents_composition_income_terciles.png",
                  "contents_vs_coverage_and_deductible.png"):
            assert f'_savefig(fig, "{f}")' in _TEXT, f
            if os.path.isdir(_FIG):
                assert os.path.exists(os.path.join(_FIG, f)), f

    def test_no_test_writes_anything(self):
        own = io.open(os.path.abspath(__file__), encoding="utf-8").read()
        code = _code_only(own)
        for banned in ("to_csv", "to_parquet", "savefig", "write_manifest"):
            assert banned not in code, banned

    def test_the_recommendation_is_the_agents(self):
        r = _table("20_final_recommendation.csv")
        assert len(r) == 1
        assert bool(r["is_agent_recommendation_only"].iloc[0])
        assert bool(r["author_decides"].iloc[0])
        assert not bool(r["based_on_p_value_alone"].iloc[0])
        assert str(r["role_recommendation"].iloc[0])[0] in "ABCD"
        assert "does not replace" in str(r["relationship_to_approved_ccs"].iloc[0])


# =============================================================
# Arithmetic the report quotes
# =============================================================

class TestReportedArithmetic:

    def test_the_storyline_verdicts_are_derived_not_asserted(self):
        s = _table("19_storyline_evaluation.csv")
        assert len(s) == 2
        for _, r in s.iterrows():
            checks = [c for c in s.columns if c.startswith("check_")]
            passed = sum(bool(r[c]) for c in checks if pd.notna(r[c]))
            assert int(r["checks_passed"]) == passed
            assert int(r["checks_total"]) <= len(checks)
        assert str(s["verdict"].iloc[0]) in (
            "SUPPORTED", "PARTIALLY SUPPORTED", "NOT SUPPORTED")
        assert str(s["verdict"].iloc[1]) in (
            "SUPPORTED AS ARITHMETIC / DESCRIPTIVE INTERPRETATION",
            "PARTIALLY SUPPORTED", "NOT SUPPORTED")

    def test_the_decile_counts_sum_to_the_sample(self):
        d = _table("04_poverty_decile_composition.csv")
        s = _table("02_ccs_state_counts.csv")
        assert int(d["n_tracts"].sum()) == int(s["nfip_positive_tracts"].iloc[0])
        assert np.isclose(d["total_policies"].sum(),
                          s["policies"].sum(), rtol=1e-9)

    def test_policy_counts_reconcile_with_the_state_table(self):
        d = _table("04_poverty_decile_composition.csv")
        c = _table("21_state_concentration.csv")
        assert np.isclose(d["total_policies"].sum(), c["policies"].sum(),
                          rtol=1e-9)
        assert np.isclose(d["total_policies_without_contents"].sum(),
                          c["policies_without_contents"].sum(), rtol=1e-9)

    def test_the_boundary_apes_point_in_consistent_directions(self):
        b = _table("07_boundary_model_apes.csv").set_index("outcome")
        zero = [i for i in b.index if i.startswith("Pr(CCS == 0)")][0]
        one = [i for i in b.index if i.startswith("Pr(CCS == 1)")][0]
        # more poverty -> more all-building tracts, fewer all-contents tracts
        assert float(b.loc[zero, "poverty_ape_pp_per_10pp"]) > 0
        assert float(b.loc[one, "poverty_ape_pp_per_10pp"]) < 0

    def test_the_leave_one_state_out_reference_matches_the_flood_m1_row(self):
        """Both are the approved specification on the full sample, so their
        poverty APEs must agree to numerical precision."""
        l = _table("12_leave_one_state_out_ccs.csv")
        f = _table("13_flood_eal_nested_ccs.csv")
        base = float(l["full_sample_ape"].iloc[0])
        m1 = float(f.loc[f["spec"] == "M1_with_flood_eal",
                         "poverty_ape_pp_per_10pp"].iloc[0])
        assert np.isclose(base, m1, rtol=1e-6), (base, m1)
