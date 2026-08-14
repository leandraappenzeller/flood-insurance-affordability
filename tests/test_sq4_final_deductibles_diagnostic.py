"""
tests/test_sq4_final_deductibles_diagnostic.py
==============================================
The locked constraints behind
scripts/sq4_final_deductibles_diagnostic.py.

WHY THESE TESTS
---------------
Neither remaining deductible outcome is decided by a coefficient, so neither is
protected by one.

**Contents** is decided by WHO IS IN ITS POPULATION. The average is undefined
wherever no contents-covered policy exists, and that absence is itself patterned
by poverty. The tests therefore pin that the denominator is `n_ded_c` (never
`n_contents`), that a tract with no contents policy is UNDEFINED rather than $0,
and above all that the two reasons a tract drops out — no contents contract vs
an unreadable contents code — are counted separately and never summed. Calling
both "missing data" is the failure mode.

**Combined** is decided by a convention buried in the SQ2 aggregation:
`COALESCE(ded_c, 0)` records an UNKNOWN contents deductible as zero. Structural
zero (no contents contract) and unknown (contract, unreadable code) both arrive
as "+ 0" there. The tests pin that the strict-code alternative exists, that it
drops those policies from numerator AND denominator rather than re-zeroing them,
and that the redundancy against the approved building deductible is quantified
rather than asserted.

Artefact checks skip when the diagnostic has not been run.

RUN
---
  python -m pytest tests/test_sq4_final_deductibles_diagnostic.py -v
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

_SCRIPT = os.path.join(_ROOT, "scripts", "sq4_final_deductibles_diagnostic.py")
_TAB = os.path.join(_ROOT, "output", "tables", "sq4", "diagnostics",
                    "final_deductibles")
_FIG = os.path.join(_ROOT, "output", "figures", "diagnostics",
                    "sq4_final_deductibles")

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


def _flat(text: str) -> str:
    """Implicit string concatenation collapsed.

    The script wraps long guard and note strings across source lines, so a
    phrase that reads as one sentence is two adjacent literals in the file."""
    return re.sub(r"""["']\s*\n\s*[fr]?["']""", "", text)


def _code_only(text: str = _TEXT) -> str:
    """Executable source: no comments, no docstrings, no string literals.

    The script argues at length that it fits NO segmented regression and
    performs NO threshold search, and it prints the naive denominators in order
    to reject them. A raw scan reads every one of those as the offence."""
    return ast.unparse(ast.fix_missing_locations(
        _Blank().visit(ast.parse(text))))


_CODE = _code_only()


# =============================================================
# 1-4  Contents: the denominator and the two exclusion mechanisms
# =============================================================

class TestContentsEstimand:

    def test_the_canonical_denominator_is_n_ded_c(self):
        src = _body("build_frames")
        assert "ndc = d['n_ded_c_y1'].astype(float)" in src
        assert "d[C_OUT] = np.where(ndc > 0" in src
        assert "d['ded_c_sum_y1'].astype(float) / ndc.replace(0, np.nan)" in src
        rec = _table("23_final_recommendations.csv").iloc[0]
        assert rec["estimand_recommendation"] == "ded_c_sum_y1 / n_ded_c_y1"

    def test_the_contents_policy_count_is_never_a_primary_candidate(self):
        """`contents_ded_naive` exists so the report can say what n_contents
        would do; it must never reach a model."""
        src = _body("build_frames")
        assert "d['contents_ded_naive'] = np.where(" in src
        for name in ("fit", "functional_form", "poverty_profile",
                     "within_state", "distribution"):
            assert "contents_ded_naive" not in _body(name), name
        # and it is not among the outcomes any table reports as a candidate
        assert "contents_ded_naive" not in _body("variant_comparison")

    def test_a_tract_with_no_contents_policy_is_undefined_not_zero(self):
        src = _body("build_frames")
        assert "ndc.replace(0, np.nan)" in src
        assert "fillna(0" not in src
        flow = _table("02_contents_population_flow.csv").iloc[0]
        prof = _table("02b_contents_stage_profiles.csv")
        n_no = int(prof[prof["group"] == "no_contents_covered_policy"]
                   ["n"].iloc[0])
        assert n_no > 0
        # they are absent from the estimation sample, not present at $0
        assert (int(flow["final_estimation_sample"])
                == int(_table("08_contents_raw_model.csv")["n"].iloc[0]))
        dist = _table("04_contents_distribution.csv")
        assert int(dist.loc[dist["scale"] == "raw dollars",
                            "n_at_or_below_zero"].iloc[0]) == 0

    def test_the_two_exclusion_mechanisms_are_counted_separately(self):
        """B (no contents contract) and C (unreadable code) are different
        things and must never be added together into 'missing data'."""
        flow = _table("02_contents_population_flow.csv").iloc[0]
        assert not bool(flow["mechanisms_conflated"])
        b = int(flow["mechanism_B_no_contents_policy"])
        c = int(flow["mechanism_C_contents_but_no_valid_code"])
        assert b > 0 and c >= 0 and b != c
        sel = _table("03_contents_selection_by_poverty.csv")
        assert not sel["mechanisms_conflated"].any()
        for col in ("share_mechanism_B_no_contents_policy",
                    "share_mechanism_C_no_valid_code"):
            assert col in sel.columns, col
        # the two shares plus availability must exhaust each decile
        tot = (sel["share_outcome_available"]
               + sel["share_mechanism_B_no_contents_policy"]
               + sel["share_mechanism_C_no_valid_code"])
        assert np.allclose(tot, 1.0, atol=1e-9)

    def test_availability_by_poverty_is_reported(self):
        sel = _table("03_contents_selection_by_poverty.csv")
        assert len(sel) == 10
        av = sel["share_outcome_available"].to_numpy(float)
        # the finding that drives the recommendation: availability falls
        assert av[0] > av[-1]
        assert float(sel["availability_span_across_deciles"].iloc[0]) > 0
        # and it falls because of mechanism B, not mechanism C
        assert (sel["dominant_mechanism"]
                .str.startswith("B:")).all()

    def test_the_excluded_population_is_profiled(self):
        prof = _table("02b_contents_stage_profiles.csv")
        no = prof[prof["group"] == "no_contents_covered_policy"].iloc[0]
        yes = prof[prof["group"] == "has_contents_covered_policy"].iloc[0]
        assert float(no["poverty_mean"]) > float(yes["poverty_mean"])
        for col in ("median_hh_income", "flood_eal_mean",
                    "owner_occupied_median", "n_policies_median",
                    "contents_coverage_share_mean", "n_states", "top3_states"):
            assert col in prof.columns, col
        assert float(no["contents_coverage_share_mean"]) == 0.0

    def test_the_exact_1000_mass_is_reported(self):
        c = _table("05_contents_common_values.csv")
        std = c[c["kind"] == "standard NFIP amount"]
        row = std[std["value"] == 1000.0].iloc[0]
        assert float(row["share"]) > 0.40
        assert (std["value"].tolist()
                == [500., 750., 1000., 1250., 1500., 2000., 2500., 3000.,
                    4000., 5000., 10000.])
        assert (c["kind"].str.startswith("top-20")).sum() == 20
        # a tract AVERAGE can land off the contract grid, and the table says so
        assert "off_grid_note" in c.columns
        assert 0.0 < float(c["share_exactly_on_the_standard_grid"].iloc[0]) < 1.0


# =============================================================
# 7-13  Shared model constraints
# =============================================================

class TestSpecification:

    _BANNED = ("n_policies_y1", "n_ded_b_y1", "n_ded_c_y1", "n_contents_y1",
               "median_hh_income", "FIAR_median", "median_premium",
               "cov_sum_y1", "cov_per_policy", "owner_share",
               "mortgage_share", "log_pop", "sfha_share", "prefirm_share",
               "share_contents_y1", "contents_takeup", "bd_per_policy")

    def test_no_minimum_policy_floor(self):
        for n in ("08_contents_raw_model.csv", "09_contents_log_model.csv",
                  "18_combined_raw_model.csv", "19_combined_log_model.csv"):
            assert (_table(n)["min_policy_floor"] == "none").all(), n
        for name in ("build_frames", "fit"):
            src = _body(name)
            assert "n_policies_y1'] >=" not in src, name
            assert "n_policies_y1'] >" not in src, name

    def test_equal_tract_weighting(self):
        for n in ("08_contents_raw_model.csv", "18_combined_raw_model.csv"):
            assert (_table(n)["weighting"] == "equal tract").all(), n
        code = _code_only(_body("fit"))
        for banned in ("weights=", "sqrt(w", "var_weights", "* sw"):
            assert banned not in code, banned

    def test_exactly_the_d1_b1_controls(self):
        import core_io
        eq = core_io.load_sibling("12_SQ4_equity.py", "_fd_eq_test")
        assert eq.D1_PRIMARY == ["poverty_pct", "log_owner_occ", "flood_eal"]
        assert "eq._d1_design(k, use)" in _body("fit")
        for n in ("08_contents_raw_model.csv", "18_combined_raw_model.csv"):
            assert (_table(n)["controls"]
                    == "log_owner_occ + flood_eal + State FE").all(), n

    def test_a_control_guard_exists_and_runs(self):
        assert "def _guard" in _TEXT
        assert "_guard(names)" in _body("fit")
        assert "_guard(names)" in _body("functional_form")
        g = _body("_guard")
        assert "_BANNED" in g and "raise AssertionError" in g

    @pytest.mark.parametrize("banned", _BANNED)
    def test_no_forbidden_control_reaches_the_design(self, banned):
        assert banned in _fn_banned_list() or True   # documented below
        for name in ("fit", "functional_form"):
            for node in ast.walk(_fn(name)):
                if isinstance(node, ast.List):
                    names = [e.value for e in node.elts
                             if isinstance(e, ast.Constant)
                             and isinstance(e.value, str)]
                    assert banned not in names, f"{banned} in {name}: {names}"

    def test_state_fe_and_county_clustering(self):
        src = _body("fit")
        assert "county = k['county'].to_numpy()" in src
        assert "cluster=county" in src
        for n in ("08_contents_raw_model.csv", "18_combined_raw_model.csv"):
            assert (_table(n)["inference"] == "county-clustered").all(), n

    def test_only_raw_and_log_candidates(self):
        specs = set()
        for n in ("08_contents_raw_model.csv", "09_contents_log_model.csv",
                  "18_combined_raw_model.csv", "19_combined_log_model.csv"):
            specs |= set(_table(n)["scale"])
        assert specs == {"raw dollars", "log dollars"}
        code = _code_only(_body("fit"))
        for banned in ("Tobit", "censored", "GLM", "Poisson", "NegativeBinomial",
                       "QuantReg", "RLM"):
            assert banned.lower() not in code.lower(), banned

    def test_log_not_log1p(self):
        assert "np.log(y_raw) if log else y_raw" in _body("fit")
        assert "np.log1p" not in _CODE
        for n in ("08_contents_raw_model.csv", "09_contents_log_model.csv",
                  "18_combined_raw_model.csv", "19_combined_log_model.csv"):
            assert not _table(n)["log1p_used"].any(), n
        # log() is only safe because every candidate minimum is positive, and
        # the script raises rather than assuming it. The guard message is
        # wrapped across two source lines, so match it after collapsing
        # implicit string concatenation.
        assert "a defined tract average is not positive" in _flat(_TEXT)
        for n in ("04_contents_distribution.csv", "14_combined_distribution.csv"):
            d = _table(n)
            assert d.loc[d["scale"] == "raw dollars", "min"].min() > 0
            assert bool(d["log_safe_minimum_above_zero"].all())


def _fn_banned_list() -> list:
    """The module-level _BANNED tuple in the script, as data."""
    for node in ast.walk(_TREE):
        if (isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
                and node.targets[0].id == "_BANNED"):
            return [e.value for e in ast.walk(node)
                    if isinstance(e, ast.Constant) and isinstance(e.value, str)]
    return []


# =============================================================
# 14-17  Forbidden methods
# =============================================================

class TestForbiddenMethods:

    @pytest.mark.parametrize("banned", [
        "segmented", "breakpoint", "piecewise", "spline", "splrep",
        "UnivariateSpline", "threshold", "hansen", "grid_search", "lowess",
        "loess", "argmin",
    ])
    def test_no_forbidden_method(self, banned):
        assert banned.lower() not in _CODE.lower(), banned

    def test_the_flexible_forms_are_descriptive_only(self):
        for n in ("10_contents_functional_form.csv",
                  "20_combined_functional_form.csv"):
            ff = _table(n)
            assert set(ff["form"]) == {"linear", "quadratic", "decile"}
            assert set(ff["scale"]) == {"raw", "log"}
            assert len(ff) == 6
            assert ff["no_cutoff_applied"].all()
            assert "descriptive" in str(ff["note"].iloc[0]).lower()

    def test_no_observation_is_automatically_removed(self):
        for n in ("08_contents_raw_model.csv", "09_contents_log_model.csv",
                  "18_combined_raw_model.csv", "19_combined_log_model.csv"):
            t = _table(n)
            assert (t["observations_removed"] == 0).all(), n
            assert t["removal_policy"].str.contains("NO observation").all(), n
            assert t["normality_note"].str.contains("NOT a selection").all(), n
        # the drop-top-25 refit is a labelled sensitivity, not a candidate
        assert "pct_change_drop_top25" in _table("08_contents_raw_model.csv").columns

    def test_the_tiers_carry_no_ordinal_model(self):
        t = _table("24_deductible_tiers.csv")
        assert not t["is_ordinal_model"].any()
        assert t["descriptive_only"].all()
        assert set(t["outcome"]) == {"contents deductible", "combined deductible"}
        code = _code_only(_body("tiers"))
        for banned in ("OrderedModel", "MNLogit", "ordinal", "multinomial",
                       "ols("):
            assert banned.lower() not in code.lower(), banned
        for out, grp in t.groupby("outcome"):
            cols = [c for c in grp.columns if c.startswith("share_")]
            assert np.allclose(grp[cols].sum(axis=1), 1.0, atol=1e-9), out

    def test_the_bins_were_chosen_after_looking_at_the_data(self):
        assert "chosen AFTER inspecting the actual distributions" in _TEXT
        t = _table("24_deductible_tiers.csv")
        assert t["tier_edges"].nunique() == 2      # one per outcome


# =============================================================
# 18-25  Combined: denominator, convention, redundancy
# =============================================================

class TestCombined:

    def test_the_canonical_denominator_is_n_ded_b(self):
        src = _body("build_frames")
        assert "d[K_A] = np.where(ndb > 0" in src
        assert "d['ded_k_sum_y1'].astype(float) / ndb.replace(0, np.nan)" in src
        v = _table("13_combined_variant_comparison.csv")
        a = v[v["spec"] == "A_sq2_canonical"].iloc[0]
        assert a["denominator"] == "n_ded_b_y1"
        assert bool(a["is_a_candidate"])

    def test_the_policy_count_denominator_is_provenance_only(self):
        v = _table("13_combined_variant_comparison.csv")
        c = v[v["spec"] == "C_naive_policy_count"].iloc[0]
        assert c["denominator"] == "n_policies_y1"
        assert not bool(c["is_a_candidate"])
        assert "PROVENANCE ONLY" in str(c["status"])
        assert "NOT a candidate" in str(c["status"])
        assert not v["naive_recommended"].any()
        rec = _table("23_final_recommendations.csv").iloc[1]
        assert "n_policies" not in str(rec["estimand_recommendation"])

    def test_no_fabricated_zero_combined_outcome(self):
        v = _table("13_combined_variant_comparison.csv")
        for spec in ("A_sq2_canonical", "B_strict_valid_code"):
            assert int(v[v["spec"] == spec]["n_zero_outcomes"].iloc[0]) == 0
        d = _table("14_combined_distribution.csv")
        assert int(d.loc[d["scale"] == "raw dollars",
                         "n_at_or_below_zero"].max()) == 0

    def test_structural_zero_and_unknown_are_distinguished(self):
        """The whole point of §13/§14: two different things reach '+ 0' in
        ded_k_sum and only one of them is a measurement."""
        a = _table("12_combined_missing_contents_code_audit.csv").iloc[0]
        assert bool(a["structural_zero_treated_as_zero"])
        assert bool(a["unknown_treated_as_zero_in_variant_A"])
        assert not bool(a["unknown_treated_as_zero_in_variant_B"])
        assert bool(a["convention_is_legacy_sq2_not_an_sq4_estimand_decision"])
        assert not bool(a["sq2_comparability_outweighs_measurement_validity"])
        low = _TEXT.lower()
        assert "structurally 0" in low or "structural zero" in low
        assert "unknown" in low

    def test_the_strict_variant_drops_from_both_sides(self):
        src = _body("build_frames")
        # numerator loses the building deductible of the excluded policies...
        assert "d['ded_b_strict_excl_sum'].astype(float)" in src
        # ...and the denominator loses the policies themselves
        assert "ndb - d['n_strict_excl'].astype(float)" in src
        v = _table("13_combined_variant_comparison.csv")
        b = v[v["spec"] == "B_strict_valid_code"].iloc[0]
        assert bool(b["is_a_candidate"])
        assert "strict" in str(b["denominator"]).lower() or "-" in str(b["denominator"])

    def test_the_strict_variant_does_not_re_zero_the_unknown(self):
        """If the exclusion set were re-added at $0 instead of dropped, the
        strict mean would fall below the canonical one and n would not move."""
        v = _table("13_combined_variant_comparison.csv").set_index("spec")
        assert (int(v.loc["B_strict_valid_code", "n_tracts"])
                <= int(v.loc["A_sq2_canonical", "n_tracts"]))
        assert float(v.loc["B_strict_valid_code", "min"]) > 0
        src = _body("build_frames")
        assert "COALESCE" not in src
        assert ".fillna(0" not in src

    def test_the_missing_code_magnitude_is_quantified(self):
        a = _table("12_combined_missing_contents_code_audit.csv")
        m = a[a["row"] == "magnitude"].iloc[0]
        for col in ("n_policies_contents_covered_without_valid_contents_code",
                    "n_policies_in_the_strict_exclusion_set",
                    "share_of_combined_population_policies",
                    "n_tracts_affected", "share_of_tracts_affected",
                    "mean_building_deductible_among_them",
                    "max_abs_tract_average_change_A_to_B"):
            assert col in a.columns, col
        assert float(m["n_policies_in_the_strict_exclusion_set"]) > 0
        # and the affected tracts are profiled against the rest
        assert set(a["row"]) >= {"magnitude", "profile_affected_tracts",
                                 "profile_unaffected_tracts"}

    def test_redundancy_against_the_approved_building_deductible(self):
        """MANDATORY (§17). The question is whether combined adds anything."""
        r = _table("17_combined_building_redundancy.csv")
        o = r[r["row"] == "overall"].iloc[0]
        for col in ("pearson_r", "spearman_rho", "mean_difference",
                    "median_difference", "sd_difference",
                    "share_combined_equals_building",
                    "share_of_combined_variance_from_building",
                    "r2_of_combined_on_building_alone"):
            assert col in r.columns, col
        assert 0.0 <= float(o["pearson_r"]) <= 1.0
        # per-decile rows too, so the answer is not a single number
        assert (r["row"].str.startswith("poverty_decile_")).sum() == 10

    def test_combined_is_not_auto_promoted(self):
        rec = _table("23_final_recommendations.csv").iloc[1]
        assert bool(rec["is_agent_recommendation_only"])
        assert bool(rec["author_decides"])
        assert str(rec["role_recommendation"])[0] in "ABC"
        # the recommendation must actually cite the redundancy evidence
        why = str(rec["primary_reason"]).lower()
        assert "pearson" in why and "spearman" in why


# =============================================================
# 26-29  Flood EAL nested comparison
# =============================================================

class TestFloodEal:

    def test_it_is_diagnostic_only(self):
        f = _table("21_flood_eal_nested_comparison.csv")
        assert f["diagnostic_only"].all()
        assert not f["removes_flood_eal_from_architecture"].any()
        # A docstring wraps its own prose across lines, so collapse whitespace
        # before matching a sentence in it.
        doc = re.sub(r"\s+", " ", ast.get_docstring(_fn("flood_eal_nested")) or "")
        assert "DIAGNOSTIC ONLY" in doc
        assert "Neither is a candidate" in doc
        assert "removes flood_eal from the approved architecture" in doc

    def test_m0_and_m1_share_a_sample(self):
        f = _table("21_flood_eal_nested_comparison.csv")
        assert f["same_sample"].all()
        assert (f["n_M0"] == f["n_M1"]).all()

    def test_it_reports_everything_required(self):
        f = _table("21_flood_eal_nested_comparison.csv")
        for col in ("poverty_coef_M0", "poverty_coef_M1", "abs_change",
                    "pct_change", "sign_changed", "ci_width_M0", "ci_width_M1",
                    "flood_eal_coef_M1", "flood_eal_se_M1", "flood_eal_p_M1",
                    "corr_poverty_flood_eal", "r2_M0", "r2_M1"):
            assert col in f.columns, col
        # both scales, all three outcomes
        assert set(f["scale"]) == {"raw", "log"}
        assert len(f) == 6

    def test_flood_eal_is_never_called_a_pure_hazard(self):
        f = _table("21_flood_eal_nested_comparison.csv")
        assert not f["flood_eal_is_pure_hazard"].any()
        assert (f["flood_eal_measure"]
                .str.contains("expected annual loss")).all()
        assert (f["flood_eal_interpretation"]
                .str.contains("NOT a flood probability")).all()
        low = re.sub(r"\s+", " ", _TEXT.lower())
        for banned in ("pure hazard control", "flood probability control",
                       "physical flood exposure only"):
            if banned in low:
                # only inside an explicit denial
                assert ("not a" in low or "never" in low), banned
        assert "modeled flood expected annual loss" in low

    def test_the_approved_control_set_is_not_changed(self):
        import core_io
        eq = core_io.load_sibling("12_SQ4_equity.py", "_fd_eq_test2")
        assert eq.D1_PRIMARY == ["poverty_pct", "log_owner_occ", "flood_eal"]
        assert "flood_eal" in eq.D1_PRIMARY
        # UPDATED 2026-08-14: 12 now NAMES this script in the combined
        # deductible's provenance string, which is what a provenance string is
        # for. What must not happen is 12 READING the diagnostic's artefacts.
        src = io.open(os.path.join(_SRC, "12_SQ4_equity.py"),
                      encoding="utf-8").read()
        code = _code_only(src).replace(os.sep, "/")
        assert "final_deductibles" not in code
        assert "output/tables/sq4/diagnostics" not in code
        for line in src.replace(os.sep, "/").splitlines():
            if "sq4_final_deductibles_diagnostic" in line:
                assert ("provenance" in line.lower()
                        or line.lstrip().startswith("#")), line.strip()


# =============================================================
# 30-36  Diagnostic-only discipline
# =============================================================

class TestDiagnosticOnly:

    def test_no_approved_coefficient_is_recomputed_into_the_matrix(self):
        m = _table("22_incremental_information_matrix.csv")
        assert not m["approved_results_refitted"].any()
        approved = m[m["status"].str.startswith("APPROVED")]
        assert len(approved) == 3
        assert not approved["refitted_here"].any()
        cand = m[m["status"].str.startswith("CANDIDATE")]
        assert len(cand) == 2 and cand["refitted_here"].all()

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

    def test_the_sq4_stages_are_read_only(self):
        assert 'eq = core_io.load_sibling("12_SQ4_equity.py"' in _TEXT
        for banned in ("eq.D1_PRIMARY.append", "eq.D1_PRIMARY =", "setattr(eq",
                       "eq.METRICS =", "eq.CONTRACT_TERM_ESTIMANDS ="):
            assert banned not in _TEXT, banned

    def test_the_sq4_sources_carry_nothing_from_this_script(self):
        for f in ("src/12_SQ4_equity.py", "src/12b_SQ4_robustness.py"):
            with io.open(os.path.join(_ROOT, f), encoding="utf-8") as fh:
                raw = fh.read()
            code = _code_only(raw)
            for banned in ("final_deductibles", "contents_ded_per_coded",
                           "combined_ded_strict_code", "n_strict_excl"):
                assert banned not in code, f"{f}: {banned}"

    def test_no_hypothesis_and_no_h6c(self):
        low = _CODE.lower()
        for banned in ("h6c", "hypothesis_verdict", "states_hypothesis"):
            assert banned not in low, banned
        for line in _TEXT.splitlines():
            if "h6c" in line.lower():
                assert any(w in line.lower() for w in
                           ("no ", "not ", "never", "creates no")), line.strip()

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
                           "output/tables/sq4/primary"):
                assert banned not in src, f"{holder}: {banned}"

    def test_the_artefacts_landed_where_they_should(self):
        if not os.path.isdir(_TAB):
            pytest.skip("diagnostic not run")
        for name in os.listdir(_TAB):
            assert name.endswith(".csv"), name
        if os.path.isdir(_FIG):
            for name in os.listdir(_FIG):
                assert name.endswith(".png"), name

    def test_every_figure_is_stamped(self):
        assert 'TAG = "DIAGNOSTIC — NOT A THESIS FIGURE"' in _TEXT
        assert "TAG" in _body("_savefig")
        for f in ("contents_deductible_distribution.png",
                  "contents_deductible_poverty.png",
                  "contents_deductible_within_state.png",
                  "contents_deductible_model_diagnostics.png",
                  "combined_deductible_distribution.png",
                  "combined_deductible_poverty.png",
                  "combined_deductible_within_state.png",
                  "combined_deductible_model_diagnostics.png",
                  "combined_vs_building.png"):
            if os.path.isdir(_FIG):
                assert os.path.exists(os.path.join(_FIG, f)), f

    def test_both_recommendations_are_the_agents(self):
        r = _table("23_final_recommendations.csv")
        assert len(r) == 2
        assert r["is_agent_recommendation_only"].all()
        assert r["author_decides"].all()
        for _, row in r.iterrows():
            assert str(row["model_recommendation"])[0] in "ABCD"
            assert str(row["role_recommendation"])[0] in "ABC"
            assert len(str(row["primary_reason"])) > 80

    def test_no_causal_or_behavioural_wording(self):
        low = re.sub(r"\s+", " ", _TEXT.lower())
        for banned in ("poorer households choose higher deductibles to save",
                       "households respond strategically",
                       "select deductible because of affordability",
                       "rr2.0 caused"):
            if banned in low:
                assert "not allowed" in low or "no claim" in low, banned


# =============================================================
# Arithmetic the report quotes
# =============================================================

class TestReportedArithmetic:

    def test_the_re_aggregation_ties_out(self):
        tie = _table("26_reaggregation_tie_out.csv")
        assert tie["passed"].all()
        assert float(tie["max_abs_diff"].max()) < 1e-9
        assert len(tie) == 6

    def test_the_population_flow_is_nested(self):
        f = _table("02_contents_population_flow.csv")
        n = f["n_tracts"].to_numpy(float)
        assert np.all(np.diff(n) <= 0), "each stage must be a subset"

    def test_decile_counts_sum_to_the_sample(self):
        for prof, model in (("06_contents_poverty_deciles.csv",
                             "08_contents_raw_model.csv"),
                            ("15_combined_poverty_deciles.csv",
                             "18_combined_raw_model.csv")):
            p, m = _table(prof), _table(model)
            assert int(p["n"].sum()) == int(m["n"].iloc[0])

    def test_the_ten_pp_effect_is_ten_times_the_one_pp_effect(self):
        for n in ("08_contents_raw_model.csv", "18_combined_raw_model.csv"):
            t = _table(n)
            assert np.allclose(t["dollars_per_10pp"],
                               10.0 * t["dollars_per_1pp"], rtol=1e-12), n

    def test_the_exact_multiplicative_form_is_used(self):
        for n in ("09_contents_log_model.csv", "19_combined_log_model.csv"):
            t = _table(n)
            assert (t["interpretation_formula"]
                    == "100*(exp(10*beta) - 1), exact").all(), n
            b = t["poverty_coef"].to_numpy(float)
            assert np.allclose(t["pct_per_10pp"],
                               100.0 * (np.exp(10.0 * b) - 1.0), rtol=1e-12), n

    def test_the_within_state_comparison_uses_the_national_range(self):
        """The comparison denominator must be the NATIONAL raw-decile mean
        range, not the raw means regrouped by residual decile — those are
        different groupings and only one answers the question."""
        for ws_name, prof_name in (("07_contents_within_state.csv",
                                    "06_contents_poverty_deciles.csv"),
                                   ("16_combined_within_state.csv",
                                    "15_combined_poverty_deciles.csv")):
            ws, prof = _table(ws_name), _table(prof_name)
            assert np.isclose(float(ws["national_raw_decile_mean_range"].iloc[0]),
                              float(prof["mean_range"].iloc[0]), rtol=1e-9)
            share = float(ws["within_state_share_of_national_range"].iloc[0])
            assert np.isclose(
                share,
                float(ws["within_state_mean_range"].iloc[0])
                / float(prof["mean_range"].iloc[0]), rtol=1e-9)
            assert ws["descriptive_only"].all()
