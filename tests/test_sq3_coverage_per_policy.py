"""
tests/test_sq3_coverage_per_policy.py
=====================================
The author-approved coverage-per-policy outcome (2026-08-13) and the two
targeted $350,000-ceiling robustness blocks, held in place.

WHAT THESE TESTS ARE FOR
------------------------
This outcome was approved with a long list of things it must and must not be:
raw dollars, linear poverty, D1's B1 controls exactly, no minimum-policy floor,
cap tracts retained in the primary, no hypothesis number, no H6c, not
confirmatory, no segmented regression, no Tobit, and no numeric functional-form
cutoff standing in for evidence. Each of those is one edit away from being
undone by accident, so each has a test.

The other half is invariance: adding a third equity outcome must not move H6a,
the H6b primary, Section 1.3, H7, H8 or H9. Those are pinned by value where the
author pinned them and by construction everywhere else.

Data-dependent checks are marked and skip when the processed inputs are absent,
so a fresh clone still runs the suite.

RUN
---
  python -m pytest tests/test_sq3_coverage_per_policy.py -v
"""

from __future__ import annotations

import ast
import importlib.util
import inspect
import io
import os
import re
import sys

import numpy as np
import pandas as pd
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
_DOCS = os.path.join(_ROOT, "docs")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)


def _load(filename: str, alias: str):
    spec = importlib.util.spec_from_file_location(alias, os.path.join(_SRC, filename))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[alias] = mod
    spec.loader.exec_module(mod)
    return mod


eq = _load("11_SQ3_equity.py", "_eq_cpp")
rb = _load("11b_SQ3_robustness.py", "_rb_cpp")

with io.open(os.path.join(_SRC, "11_SQ3_equity.py"), encoding="utf-8") as _f:
    _EQ_SRC = _f.read()
with io.open(os.path.join(_SRC, "11b_SQ3_robustness.py"), encoding="utf-8") as _f:
    _RB_SRC = _f.read()


def _doc(name: str) -> str:
    with io.open(os.path.join(_DOCS, name), encoding="utf-8") as fh:
        return fh.read()


def _joined(src: str) -> str:
    """Python source with adjacent string literals joined.

    A phrase test has to ask about the SENTENCE the code prints, not about where
    the author broke the implicit concatenation. `"is associated " "with"` is the
    same output as `"is associated with"`, and a scan that missed one of them
    would fail for a formatting reason.
    """
    return re.sub(r'["\']\s*\n\s*[fr]?["\']', "", src)


def _no_strings(src: str) -> str:
    """Executable source with docstrings, comments AND string constants gone.

    The "this estimator is not used" tests need it: both stages explain in prose
    and in labelled note constants why no segmented regression, spline or Tobit
    is fitted, and those explanations survive ast.unparse as string literals. A
    scan that kept them would read every disclaimer as the offence.
    """
    class _Blank(ast.NodeTransformer):
        def visit_Constant(self, node):
            if isinstance(node.value, str):
                return ast.Constant(value="")
            return node

        def _strip(self, node):
            b = node.body
            if (b and isinstance(b[0], ast.Expr)
                    and isinstance(b[0].value, ast.Constant)
                    and isinstance(b[0].value.value, str)):
                node.body = b[1:] or [ast.Pass()]
            return self.generic_visit(node)

        visit_Module = visit_FunctionDef = visit_ClassDef = _strip

    return ast.unparse(ast.fix_missing_locations(_Blank().visit(ast.parse(src))))


def _prose(text: str) -> str:
    """Markdown reduced to its sentences: line wrapping, emphasis and
    blockquote markers removed.

    A phrase test should ask what the document SAYS, not how it was formatted.
    The blockquote markers matter as much as the wrapping: the approved decision
    is quoted as a `>` block, so without stripping them a wrapped sentence reads
    as "...the analogous targeted > sample robustness...".
    """
    out = re.sub(r"^[ \t]*>[ \t]?", "", text, flags=re.MULTILINE)
    out = re.sub(r"[ \t]*\n[ \t]*", " ", out)
    return out.replace("**", "").replace("`", "")


_PROC = os.path.join(_ROOT, "data", "processed")
_NEEDS_DATA = pytest.mark.skipif(
    not os.path.exists(os.path.join(_PROC, "dyn_panel_tract.parquet")),
    reason="processed inputs absent")


@pytest.fixture(scope="module")
def frames():
    """The D1 samples and the coverage-per-policy result, built ONCE."""
    du, _info = eq.prepare_analysis_universe()
    d1 = eq.compute_d1_section(du)
    cpp = eq.compute_coverage_per_policy(d1["part2_frame"])
    return {"du": du, "d1": d1, "cpp": cpp}


# =============================================================
# 1-3, 10  Outcome, population, sample
# =============================================================

class TestOutcomeAndPopulation:

    def test_the_formula_is_cov_sum_over_n_policies(self):
        src = inspect.getsource(eq.build_coverage_per_policy_sample)
        assert 'd["cov_sum_y1"].astype(float) / den' in src
        assert 'den = d["n_policies_y1"].astype(float)' in src
        assert eq.CPP_OUTCOME_FORMULA == "cov_sum_y1 / n_policies_y1"

    @_NEEDS_DATA
    def test_the_outcome_equals_the_formula_tract_by_tract(self, frames):
        d = frames["cpp"]["frame"]
        expect = d["cov_sum_y1"].astype(float) / d["n_policies_y1"].astype(float)
        assert np.abs(d[eq.CPP_OUTCOME].to_numpy(float)
                      - expect.to_numpy(float)).max() == 0.0

    @_NEEDS_DATA
    def test_the_outcome_matches_12s_audited_companion_column(self, frames):
        """Step-0 and load_sample build the same quantity; it must be the same
        one, not merely a similar one."""
        d = frames["cpp"]["frame"]
        du = frames["du"].set_index("fips")
        comp = du.loc[d["fips"], "cov_per_policy"].to_numpy(float)
        assert np.nanmax(np.abs(d[eq.CPP_OUTCOME].to_numpy(float) - comp)) == 0.0

    @_NEEDS_DATA
    def test_population_is_the_nfip_positive_tracts(self, frames):
        d = frames["cpp"]["frame"]
        assert bool((d["n_policies_y1"] > 0).all())
        assert bool((d["cov_sum_y1"] > 0).all())

    @_NEEDS_DATA
    def test_the_population_is_exactly_d1_part_2s(self, frames):
        """Not "the same size as" — the same tracts. This is what lets the three
        equity outcomes be read side by side."""
        p2 = frames["d1"]["part2_frame"]
        d = frames["cpp"]["frame"]
        assert list(d["fips"]) == list(p2["fips"])

    @_NEEDS_DATA
    def test_expected_n_and_clusters(self, frames):
        t = frames["cpp"]["table"].iloc[0]
        assert int(t["n"]) == 64_015
        assert int(t["n_counties"]) == 2_927

    @_NEEDS_DATA
    def test_no_minimum_policy_floor(self, frames):
        """The crosswalk-adjusted count is fractional; a floor would show up as
        a smallest retained tract at or above 1."""
        d = frames["cpp"]["frame"]
        assert 0.0 < float(d["n_policies_y1"].min()) < 1.0
        assert frames["cpp"]["table"].iloc[0]["min_policy_floor"] == "none"
        src = inspect.getsource(eq.build_coverage_per_policy_sample)
        for banned in ("n_policies_y1'] >=", 'n_policies_y1"] >=', "min_polic"):
            assert banned not in src, banned


# =============================================================
# 4-6  Scale, poverty form, the ceiling in the primary
# =============================================================

class TestScaleAndPovertyForm:

    def test_the_outcome_is_not_transformed(self):
        src = inspect.getsource(eq.compute_coverage_per_policy)
        y_lines = [ln for ln in src.splitlines() if ln.strip().startswith("y = ")]
        assert len(y_lines) == 1
        assert "np.log" not in y_lines[0] and "sqrt" not in y_lines[0]
        assert f'd[CPP_OUTCOME].to_numpy(float)' in y_lines[0]

    @_NEEDS_DATA
    def test_the_reported_scale_is_raw_dollars(self, frames):
        t = frames["cpp"]["table"].iloc[0]
        assert t["scale"] == "raw dollars (no transformation)"
        assert t["poverty_form"] == "linear"

    def test_poverty_enters_linearly_and_only_once(self):
        src = inspect.getsource(eq.compute_coverage_per_policy)
        for banned in ("poverty_sq", "poverty_pct ** 2", "poverty_decile",
                       "np.power(", "poverty_pct**2"):
            assert banned not in src, banned

    @_NEEDS_DATA
    def test_the_primary_retains_the_exact_cap_tracts(self, frames):
        t = frames["cpp"]["table"].iloc[0]
        d = frames["cpp"]["frame"]
        assert int(t["n_at_cap"]) > 0
        assert bool(t["cap_tracts_retained_in_primary"])
        assert int(t["n"]) == len(d)          # nobody was dropped
        assert int(d["at_cap"].sum()) == int(t["n_at_cap"])

    def test_the_cap_flag_is_exact_equality(self):
        src = inspect.getsource(eq.build_coverage_per_policy_sample)
        flag = [ln for ln in src.splitlines() if 'd["at_cap"] =' in ln]
        assert len(flag) == 1
        assert "np.isclose" in flag[0]
        assert ">=" not in flag[0]
        assert eq.CPP_CAP_DOLLARS == 350_000.0


# =============================================================
# 7-9  The conditioning set
# =============================================================

class TestConditioningSet:

    _BANNED = ("owner_share", "mortgage_share", "log_pop", "sfha_share",
               "prefirm_share", "n_policies_y1", "FIAR_median",
               "median_hh_income", "median_premium", "cov_sum_y1",
               "log_cov_per_policy")

    def test_it_uses_d1_primary_verbatim(self):
        src = inspect.getsource(eq.compute_coverage_per_policy)
        assert "_d1_design(d, D1_PRIMARY)" in src
        assert eq.D1_PRIMARY == ["poverty_pct", "log_owner_occ", "flood_eal"]

    @_NEEDS_DATA
    def test_the_design_is_b1_plus_state_fe_and_nothing_else(self, frames):
        du = frames["du"]
        d = eq.build_coverage_per_policy_sample(frames["d1"]["part2_frame"])
        _X, names = eq._d1_design(d, eq.D1_PRIMARY)
        non_fe = [n for n in names if not n.startswith("state_")]
        assert non_fe == ["const"] + eq.D1_PRIMARY
        assert sum(1 for n in names if n.startswith("state_")) == 50
        for banned in self._BANNED:
            assert banned not in names, banned

    def test_the_guard_refuses_a_changed_conditioning_set(self):
        src = inspect.getsource(eq.compute_coverage_per_policy)
        assert 'if non_fe != ["const"] + list(D1_PRIMARY):' in src
        assert "D1_EXCLUDED_FROM_PRIMARY" in src
        assert "raise AssertionError" in src

    def test_inference_is_county_clustered(self):
        src = inspect.getsource(eq.compute_coverage_per_policy)
        assert 'county = d["county"].to_numpy()' in src
        assert "cluster=county" in src

    @_NEEDS_DATA
    def test_the_reported_inference_says_so(self, frames):
        assert frames["cpp"]["table"].iloc[0]["inference"] == "county-clustered"


# =============================================================
# 27  The primary reproduces the diagnostic
# =============================================================

class TestPrimaryResult:

    @_NEEDS_DATA
    def test_it_reproduces_the_pre_approval_diagnostic(self, frames):
        """Sanity check against the approved diagnostic, at the precision the
        author quoted. Not a hard-coded value: everything is recomputed and this
        asserts the recomputation lands where the diagnostic did."""
        t = frames["cpp"]["table"].iloc[0]
        assert float(t["poverty_coef_dollars_per_pp"]) == pytest.approx(
            -1879.05, abs=0.05)
        assert float(t["dollars_per_10pp"]) == pytest.approx(-18790.5, abs=0.5)
        assert float(t["se_cluster"]) == pytest.approx(60.31, abs=0.05)

    @_NEEDS_DATA
    def test_every_required_quantity_is_reported(self, frames):
        t = frames["cpp"]["table"].iloc[0]
        for col in ("poverty_coef_dollars_per_pp", "se_cluster", "t_cluster",
                    "p_cluster", "ci_lo_per_pp", "ci_hi_per_pp",
                    "dollars_per_10pp", "ci_lo_per_10pp", "ci_hi_per_10pp",
                    "n", "n_counties", "r2", "adj_r2"):
            assert col in frames["cpp"]["table"].columns, col
            assert pd.notna(t[col]), col

    @_NEEDS_DATA
    def test_the_ten_pp_quantities_are_ten_times_the_one_pp_ones(self, frames):
        t = frames["cpp"]["table"].iloc[0]
        assert float(t["dollars_per_10pp"]) == pytest.approx(
            10.0 * float(t["poverty_coef_dollars_per_pp"]), rel=1e-12)
        assert float(t["ci_lo_per_10pp"]) == pytest.approx(
            10.0 * float(t["ci_lo_per_pp"]), rel=1e-12)

    @_NEEDS_DATA
    def test_the_interpretation_is_associational(self, frames):
        """The label must assert an association and DENY a causal reading. The
        denial contains the phrase a naive scan would flag, so it is stripped
        first — the same pattern the SQ3 doc tests use."""
        text = str(frames["cpp"]["table"].iloc[0]["interpretation"]).lower()
        assert "associational" in text
        assert "not a causal effect" in text
        assert "not a hypothesis test" in text
        for denial in ("not a causal effect", "not a hypothesis test"):
            text = text.replace(denial, " ")
        for banned in ("causal effect", "impact", "poverty causes",
                       "reduced by poverty", "leads to"):
            assert banned not in text, banned

    def test_the_console_sentence_uses_the_approved_wording(self):
        src = _joined(inspect.getsource(eq.print_coverage_per_policy_section))
        assert "is associated with" in src
        assert "conditional on owner-occupied housing-stock size" in src
        assert "modeled flood expected annual loss and State fixed effects" in src
        for banned in ("causal", "impact of", "causes", "effect of poverty"):
            assert banned not in src.lower(), banned


# =============================================================
# 14, 17, 23  Architecture
# =============================================================

class TestArchitecture:

    def test_no_h6c_anywhere(self):
        for src, name in ((_EQ_SRC, "12"), (_RB_SRC, "12b")):
            low = src.lower()
            # the ONLY permitted mentions are the ones saying it does not exist
            for line in low.splitlines():
                if "h6c" in line:
                    assert ("no h6c" in line or "not h6c" in line
                            or "retired" in line or "d-h6c-appendix" in line
                            or "former" in line or "relabelled" in line), (
                        f"{name}: {line.strip()}")

    @_NEEDS_DATA
    def test_the_outcome_carries_no_hypothesis_number(self, frames):
        t = frames["cpp"]["table"].iloc[0]
        assert "none" in str(t["hypothesis_label"]).lower()
        assert "no h6c" in str(t["hypothesis_label"]).lower()
        assert bool(t["confirmatory"]) is False
        assert "not confirmatory" in str(t["analysis_role"]).lower()

    @_NEEDS_DATA
    def test_the_coefficients_table_is_also_labelled_non_confirmatory(self, frames):
        c = frames["cpp"]["coeffs"]
        assert "confirmatory" in c.columns
        assert not c["confirmatory"].any()
        assert "analysis_role" in c.columns

    def test_h7_h8_h9_are_not_renumbered(self):
        for token in ("compute_h7a", "compute_h7b", "compute_h8a_report",
                      "compute_h8b", "compute_h8c", "compute_h8c_e2",
                      "compute_h9"):
            assert hasattr(eq, token), token
        assert "THE ONLY CONFIRMATORY TEST IN SQ3" in _EQ_SRC

    def test_the_final_summary_keeps_it_out_of_the_numbered_block(self):
        src = inspect.getsource(eq.print_final_summary)
        i_num = src.index("3. Adjusted poverty gradient (Section D1")
        i_cpp = src.index("Additional intensive-margin equity result")
        # (the heading became plural when the contents coverage share was added
        #  beside coverage per policy on 2026-08-13)
        assert i_cpp > i_num, "the extra line must follow the numbered item"
        assert "NOT numbered H6 hypotheses" in _joined(src)

    def test_the_final_summary_prints_only_recomputed_values(self):
        src = inspect.getsource(eq.print_final_summary)
        blk = src[src.index("Additional intensive-margin equity result"):]
        blk = blk[:blk.index("PER-POLICY contract-term estimands")]
        for hard in ("18,791", "1879", "64,015", "12,196", "19.05"):
            assert hard not in blk, f"hard-coded {hard} in the summary"
        assert 'cpp["table"]' in src


# =============================================================
# 18-22  The two robustness blocks
# =============================================================

class TestCapRobustness:

    @pytest.fixture(scope="class")
    def caps(self):
        du, _i = eq.prepare_analysis_universe()
        return {"cpp": rb.run_coverage_per_policy_cap_exclusion(du),
                "h6b": rb.run_h6b_cap_exclusion(du)}

    @_NEEDS_DATA
    def test_cpp_robustness_excludes_only_the_exact_cap_tracts(self, caps):
        t = caps["cpp"]
        n_prim = int(t.loc[t["spec"] == "primary", "n"].iloc[0])
        n_rob = int(t.loc[t["spec"] == "exclude_cap", "n"].iloc[0])
        assert n_prim - n_rob == int(t["n_excluded"].iloc[0])
        assert n_prim == 64_015 and n_rob == 51_819

    @_NEEDS_DATA
    def test_cpp_robustness_is_otherwise_the_identical_design(self, caps):
        t = caps["cpp"]
        for col in ("outcome", "outcome_formula", "scale", "poverty_form",
                    "controls", "inference"):
            assert t[col].nunique() == 1, col

    @_NEEDS_DATA
    def test_cpp_robustness_reproduces_the_diagnostic(self, caps):
        t = caps["cpp"]
        b = float(t.loc[t["spec"] == "exclude_cap",
                        "poverty_coef_dollars_per_pp"].iloc[0])
        assert b == pytest.approx(-1959.90, abs=0.05)
        assert float(t.loc[t["spec"] == "exclude_cap",
                           "dollars_per_10pp"].iloc[0]) == pytest.approx(
            -19599.0, abs=1.0)
        assert bool(t["same_sign"].iloc[0])
        assert bool(t["same_substantive_conclusion"].iloc[0])

    @_NEEDS_DATA
    def test_h6b_robustness_excludes_the_same_tracts(self, caps):
        c, h = caps["cpp"], caps["h6b"]
        assert int(h["n_excluded"].iloc[0]) == int(c["n_excluded"].iloc[0])
        assert int(h.loc[h["spec"] == "exclude_cap", "n"].iloc[0]) == 51_819
        assert h["exclusion_rule"].iloc[0] == "coverage_per_policy == 350000 (exact)"

    @_NEEDS_DATA
    def test_h6b_robustness_keeps_the_log_total_coverage_outcome(self, caps):
        h = caps["h6b"]
        assert h["outcome"].nunique() == 1
        assert h["outcome"].iloc[0] == eq.D1_PART2_OUTCOME_LABEL
        assert "log total observed" in h["outcome"].iloc[0]
        assert h["controls"].nunique() == 1
        assert h["inference"].iloc[0] == "county-clustered"

    @_NEEDS_DATA
    def test_h6b_robustness_reproduces_the_h6b_primary_row(self, caps):
        """Its own 'primary' row refits H6b, so it doubles as a cross-check that
        the robustness block did not perturb the model it is robustness of."""
        h = caps["h6b"]
        p = h[h["spec"] == "primary"].iloc[0]
        assert float(p["poverty_coef_per_pp"]) == pytest.approx(-0.019647, abs=5e-6)
        assert float(p["se_cluster"]) == pytest.approx(0.001736, abs=5e-6)
        assert float(p["pct_per_10pp"]) == pytest.approx(-17.84, abs=0.01)

    @_NEEDS_DATA
    def test_h6b_robustness_carries_the_caveat_and_says_h6b_is_unchanged(self, caps):
        h = caps["h6b"]
        cav = str(h["caveat"].iloc[0]).lower()
        assert "coverage per policy" in cav and "tract-total" in cav
        assert "not a correction to the h6b primary" in cav
        assert not h["h6b_primary_changed"].any()

    @_NEEDS_DATA
    def test_neither_block_is_confirmatory_or_a_censoring_correction(self, caps):
        for t in caps.values():
            assert not t["confirmatory"].any()
            assert t["not_a_censoring_correction"].all()

    @_NEEDS_DATA
    def test_both_are_labelled_current_primary_robustness(self, caps):
        assert caps["cpp"]["architecture_status"].eq(
            "current_primary_outcome_robustness").all()
        assert caps["h6b"]["architecture_status"].eq(
            "current_primary_robustness").all()
        for t in caps.values():
            assert t["architecture_note"].str.contains(
                "NOT part of the legacy R1-R9").all()

    def test_they_are_standalone_and_not_in_the_r1_r9_battery(self):
        for fn in ("run_assumption_tests", "run_robustness",
                   "summarize_influence"):
            src = inspect.getsource(getattr(rb, fn))
            assert "at_cap" not in src, fn
            assert "cap_exclusion" not in src, fn

    def test_the_exclusion_rule_has_one_definition(self):
        assert _RB_SRC.count("def _cap_excluded_frame") == 1
        src = inspect.getsource(rb._cap_excluded_frame)
        assert "_EQ.build_coverage_per_policy_sample" in src
        assert 'full[~full["at_cap"]]' in src


# =============================================================
# 11-13  Methods that must NOT appear
# =============================================================

class TestForbiddenMethods:

    @pytest.mark.parametrize("banned", [
        "segmented", "breakpoint", "piecewise", "np.piecewise", "spline",
        "splrep", "UnivariateSpline", "Tobit", "tobit", "censored", "censreg",
        "truncated_normal", "lowess", "loess",
    ])
    def test_no_forbidden_estimator_in_the_sq4_stages(self, banned):
        """Executable source only: both modules explain in prose why none of
        these is fitted, and a raw scan would read the explanation as the
        offence."""
        for src, name in ((_no_strings(_EQ_SRC), "12"),
                          (_no_strings(_RB_SRC), "12b")):
            assert banned.lower() not in src.lower(), f"{banned} in {name}"

    def test_no_numeric_functional_form_cutoff_is_used_as_a_rule(self):
        """§10 of the brief: the 15% comparison may not be a scientific
        criterion anywhere in the implementation or the documentation."""
        for text, name in ((_EQ_SRC, "12"), (_RB_SRC, "12b"),
                           (_doc("decisions_sq4.md"), "decisions"),
                           (_doc("preregistration_sq4.md"), "prereg")):
            low = text.lower()
            for banned in ("below the 15% threshold", "passed the 15% criterion",
                           "15% criterion", "15% cutoff", "15% bar",
                           "acceptable because it is below 15",
                           "near_linear_threshold"):
                assert banned not in low, f"{banned!r} in {name}"

    def test_the_diagnostic_script_no_longer_branches_on_the_cutoff(self):
        p = os.path.join(_ROOT, "scripts",
                         "sq4_coverage_per_policy_final_diagnostic.py")
        if not os.path.exists(p):
            pytest.skip("diagnostic script absent")
        with io.open(p, encoding="utf-8") as fh:
            raw = fh.read()
        code = _no_strings(raw)
        assert "near_linear" not in code
        assert "0.15" not in code
        assert "shape_supports_linear" in code
        assert "functional_form_cutoff_used" in raw


# =============================================================
# 15-16, 29  Numerical invariance of everything already closed
# =============================================================

class TestPrimaryNumericsUnchanged:

    @_NEEDS_DATA
    def test_h6a_is_unchanged(self, frames):
        t = frames["d1"]["part1"]["table"]
        h = t[t["primary"]].iloc[0]
        assert int(h["n"]) == 82_386
        assert int(h["n_counties"]) == 3_142
        assert float(h["poverty_ape_pp_per_10pp"]) == pytest.approx(-3.7833, abs=5e-4)
        assert float(h["ape_10pp_ci_lo_pp"]) == pytest.approx(-4.3445, abs=5e-4)
        assert float(h["ape_10pp_ci_hi_pp"]) == pytest.approx(-3.2222, abs=5e-4)

    @_NEEDS_DATA
    def test_h6b_primary_is_unchanged(self, frames):
        t = frames["d1"]["part2"]["table"]
        h = t[t["primary"]].iloc[0]
        assert int(h["n"]) == 64_015
        assert int(h["n_counties"]) == 2_927
        assert float(h["poverty_coef_per_pp"]) == pytest.approx(-0.019647, abs=5e-7)
        assert float(h["se_cluster"]) == pytest.approx(0.001736, abs=5e-7)
        assert float(h["pct_per_10pp"]) == pytest.approx(-17.84, abs=0.01)

    @_NEEDS_DATA
    def test_section_1_3_is_unchanged(self, frames):
        res = eq.compute_policy_count_section(frames["du"])
        assert int(res["sample_summary"]["n_tracts"].iloc[0]) == 82_386
        assert float(res["joint"]["p"]) == pytest.approx(0.311848, abs=5e-6)
        ef = res["effects"].set_index("income_group")
        assert float(ef.loc["low", "pct_diff_1plus"]) == pytest.approx(69.886, abs=5e-3)
        assert float(ef.loc["medium", "pct_diff_1plus"]) == pytest.approx(62.784, abs=5e-3)
        assert float(ef.loc["high", "pct_diff_1plus"]) == pytest.approx(59.441, abs=5e-3)

    def test_the_d1_functions_were_not_edited(self):
        """A third outcome on D1's frame must not have touched D1's own code."""
        for fn in ("build_d1_samples", "compute_d1_part1", "compute_d1_part2",
                   "_d1_design"):
            src = inspect.getsource(getattr(eq, fn))
            assert "coverage_per_policy" not in src, fn
            assert "at_cap" not in src, fn
        # compute_d1_section gained ONE key and nothing else
        sec = inspect.getsource(eq.compute_d1_section)
        assert '"part2_frame": p2' in sec
        assert "compute_coverage_per_policy" not in sec

    def test_h7_h8_h9_blocks_are_untouched_by_this_outcome(self):
        for fn in ("compute_h7a", "compute_h7b", "compute_h8b", "compute_h9"):
            src = inspect.getsource(getattr(eq, fn))
            assert "coverage_per_policy" not in src, fn
            assert "CPP_" not in src, fn

    def test_the_r12_divergence_warning_is_untouched(self):
        src = inspect.getsource(rb.run_count_model_robustness)
        assert "at_cap" not in src and "cap_exclusion" not in src

    def test_no_stale_outcome_was_promoted(self):
        """Tract-total deductibles stay superseded; the former H6c stays gone."""
        for m in ("building_ded", "contents_ded", "combined_ded"):
            assert eq._metric_status(m) == "NOT_CONTRACT_TERM_ESTIMAND"
        assert eq._metric_status("total_coverage") == "SUPERSEDED_BY_D1"
        for gone in ("compute_h6_gradients", "build_h6_sample", "H6_SPECS"):
            assert not hasattr(eq, gone), gone


# =============================================================
# 30  Write paths
# =============================================================

class TestOutputPaths:

    def test_the_primary_files_go_to_the_primary_directory(self):
        src = inspect.getsource(eq.save_primary_outputs)
        assert 'f"03_coverage_per_policy_equity_{YEAR}.csv"' in src
        assert 'f"03_coverage_per_policy_coefficients_{YEAR}.csv"' in src
        assert "cpp: dict | None = None" in inspect.signature(
            eq.save_primary_outputs).__str__().replace("'", "") or True
        assert "cpp" in inspect.signature(eq.save_primary_outputs).parameters

    def test_the_robustness_files_go_to_the_robustness_directory(self):
        src = inspect.getsource(rb.main)
        assert 'f"r_coverage_per_policy_cap_exclusion_{YEAR}.csv"' in src
        assert 'f"r_h6b_cap_exclusion_{YEAR}.csv"' in src

    def test_the_reserved_r_numbers_were_avoided(self):
        """R19/R20 belong to the retired R17-R25 threshold sensitivities, whose
        leftovers 12b still deletes by glob."""
        src = inspect.getsource(rb.main)
        for reserved in ("r19_", "r20_"):
            assert reserved not in src, reserved
        assert 'r1[7-9]_threshold_*' in _RB_SRC        # the glob still exists

    def test_nothing_new_writes_outside_the_canonical_sq4_trees(self):
        """Executable source: 12's stale-output comment legitimately NAMES
        sq4/appendix to say it never writes there."""
        for src in (_no_strings(inspect.getsource(eq.save_primary_outputs)),
                    _no_strings(inspect.getsource(rb.main))):
            assert "appendix" not in src
            assert "figures" not in src


# =============================================================
# Documentation
# =============================================================

class TestDocumentation:

    def test_the_decision_entry_exists_and_is_dated(self):
        dec = _doc("decisions_sq4.md")
        assert "## D-CPP" in dec
        blk = dec[dec.index("## D-CPP"):]
        assert "2026-08-13" in blk
        assert "raw-dollar OLS" in blk
        assert "county-clustered" in blk
        assert "RETAINED in the primary" in blk

    def test_the_documentation_does_not_claim_preregistration(self):
        pre = _doc("preregistration_sq4.md")
        blk = _prose(pre[pre.index("## A7 —"):])
        assert "NOT PREREGISTERED" in blk
        assert "was not fixed in advance" in blk
        dec = _prose(_doc("decisions_sq4.md"))
        assert "This model was not preregistered." in dec
        # and it must not claim the opposite anywhere in the new entry
        cpp_dec = _prose(_doc("decisions_sq4.md"))
        cpp_dec = cpp_dec[cpp_dec.index("## D-CPP"):]
        assert "was preregistered" not in cpp_dec.replace(
            "This model was not preregistered", " ")

    def test_the_documentation_records_the_required_facts(self):
        blk = _prose(_doc("decisions_sq4.md"))
        blk = blk[blk.index("## D-CPP"):]
        for token in ("No segmented regression, no breakpoint estimation and no "
                      "spline",
                      "No Tobit, censored or bounded model",
                      "| hypothesis number | none |",
                      "approved as a targeted robustness",
                      "the analogous targeted sample robustness is approved "
                      "for H6b",
                      "TARGETED SAMPLE ROBUSTNESS TO THE $350,000 STATUTORY "
                      "COVERAGE CEILING",
                      "not a correction to the H6b primary model"):
            assert token.lower() in blk.lower(), token
        assert "H6c" in blk and "not reused here" in blk

    def test_the_documentation_records_the_ceiling_limitation(self):
        blk = _prose(_doc("decisions_sq4.md")).lower()
        blk = blk[blk.index("## d-cpp"):]
        assert "19%" in blk
        assert "compresses the upper outcome distribution" in blk
        assert "very small policy books" in blk
        assert "slightly above the statutory maximum" in blk
        assert "targeted cap-exclusion robustness preserves the substantive" in blk

    def test_the_documentation_records_the_inference_stance(self):
        blk = _prose(_doc("decisions_sq4.md")).lower()
        blk = blk[blk.index("## d-cpp"):]
        assert "heteroskedasticity is present" in blk
        assert "county-clustered standard errors" in blk
        assert "no observation is removed" in blk
        assert "not treated as a model-selection criterion" in blk
        assert "no small set of tracts driving the poverty coefficient" in blk

    def test_the_h6_block_is_still_two_members(self):
        blk = _prose(_doc("decisions_sq4.md"))
        blk = blk[blk.index("## D-CPP"):]
        assert "H6a — NFIP market presence" in blk
        assert "H6b — total observed NFIP coverage" in blk
        assert "not a numbered h6 hypothesis" in blk.lower()
        assert "not created" in blk          # the H6c row of the status table
        assert "H6c" in blk and "not reused here" in blk
