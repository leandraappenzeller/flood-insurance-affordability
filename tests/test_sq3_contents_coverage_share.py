"""
tests/test_sq3_contents_coverage_share.py
=========================================
The author-approved Contents coverage share (CCS) outcome, 2026-08-13.

WHY THESE TESTS
---------------
This outcome was approved with an unusually long list of things it must and must
not be, because almost every plausible shortcut here answers a different
question:

  * clipping, squeezing or epsilon-shifting the boundary values away — 48% of
    the sample sits at exactly 0 or exactly 1, so that would delete the data;
  * fitting a binomial likelihood on crosswalk-adjusted fractional counts;
  * weighting by the policy count and reporting it as the tract-level result;
  * imposing a floor and calling the smaller population the same estimand;
  * quoting the raw logit coefficient as the substantive effect;
  * describing the share as household take-up;
  * leaving the old R6 row labelled PENDING once the family was approved, or —
    the opposite error — promoting R6 itself as the approved model.

Each has a test. The rest pin invariance: a fourth equity outcome must not move
H6a, the H6b primary, coverage per policy, Section 1.3, H7, H8 or H9.

RUN
---
  python -m pytest tests/test_sq3_contents_coverage_share.py -v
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


eq = _load("11_SQ3_equity.py", "_eq_ccs")
rb = _load("11b_SQ3_robustness.py", "_rb_ccs")

with io.open(os.path.join(_SRC, "11_SQ3_equity.py"), encoding="utf-8") as _f:
    _EQ_SRC = _f.read()
with io.open(os.path.join(_SRC, "11b_SQ3_robustness.py"), encoding="utf-8") as _f:
    _RB_SRC = _f.read()


def _doc(name: str) -> str:
    with io.open(os.path.join(_DOCS, name), encoding="utf-8") as fh:
        return fh.read()


def _prose(text: str) -> str:
    """Markdown reduced to sentences: wrapping, emphasis and blockquote markers
    removed, so a phrase test asks what the document says rather than how it was
    formatted."""
    out = re.sub(r"^[ \t]*>[ \t]?", "", text, flags=re.MULTILINE)
    return re.sub(r"[ \t]*\n[ \t]*", " ", out).replace("**", "").replace("`", "")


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
    """Source or docstring with wrapping and implicit concatenation collapsed.

    A sentence split across two adjacent literals is the same sentence; a scan
    that missed it would be testing the author's line breaks."""
    out = re.sub(r'["\']\s*\n\s*[fr]?["\']', "", text)
    return re.sub(r"\s+", " ", out)


def _code_only(text: str) -> str:
    """Executable source with comments, docstrings and string literals gone.

    Both stages explain at length in prose why no binomial likelihood, no
    clipping and no policy weighting is used; a raw scan would read every
    disclaimer as the offence."""
    return ast.unparse(ast.fix_missing_locations(_Blank().visit(ast.parse(text))))


_EQ_CODE = _code_only(_EQ_SRC)
_RB_CODE = _code_only(_RB_SRC)

_PROC = os.path.join(_ROOT, "data", "processed")
_NEEDS_DATA = pytest.mark.skipif(
    not os.path.exists(os.path.join(_PROC, "dyn_panel_tract.parquet")),
    reason="processed inputs absent")


@pytest.fixture(scope="module")
def frames():
    du, _i = eq.prepare_analysis_universe()
    d1 = eq.compute_d1_section(du)
    return {"du": du, "d1": d1,
            "ccs": eq.compute_contents_coverage_share(d1["part2_frame"]),
            "cpp": eq.compute_coverage_per_policy(d1["part2_frame"])}


# =============================================================
# 1-4  Outcome, population, floor
# =============================================================

class TestOutcomeAndPopulation:

    def test_the_formula_is_contents_over_policies(self):
        src = inspect.getsource(eq.build_ccs_sample)
        assert 'd["n_contents_y1"].astype(float) / den' in src
        assert 'den = d["n_policies_y1"].astype(float)' in src
        assert eq.CCS_OUTCOME_FORMULA == "n_contents_y1 / n_policies_y1"

    @_NEEDS_DATA
    def test_the_outcome_equals_the_formula_tract_by_tract(self, frames):
        d = frames["ccs"]["frame"]
        expect = (d["n_contents_y1"].astype(float)
                  / d["n_policies_y1"].astype(float))
        assert np.abs(d[eq.CCS_OUTCOME].to_numpy(float)
                      - expect.to_numpy(float)).max() == 0.0

    def test_zero_policy_tracts_are_undefined_not_coded_zero(self):
        src = inspect.getsource(eq.build_ccs_sample)
        assert "fillna(0" not in src
        assert 'if not bool((den > 0).all())' in src
        assert "UNDEFINED, NOT ZERO" in src

    @_NEEDS_DATA
    def test_the_population_is_every_nfip_positive_tract(self, frames):
        d, t = frames["ccs"]["frame"], frames["ccs"]["table"].iloc[0]
        assert bool((d["n_policies_y1"] > 0).all())
        assert int(t["n"]) == 64_015
        assert int(t["n_counties"]) == 2_927
        assert int(t["n_states"]) == 51
        assert list(d["fips"]) == list(frames["d1"]["part2_frame"]["fips"])

    @_NEEDS_DATA
    def test_no_minimum_policy_floor_in_the_primary(self, frames):
        t = frames["ccs"]["table"].iloc[0]
        assert t["min_policy_floor"] == "none"
        d = frames["ccs"]["frame"]
        assert 0.0 < float(d["n_policies_y1"].min()) < 1.0
        for fn in (eq.build_ccs_sample, eq.compute_contents_coverage_share):
            src = inspect.getsource(fn)
            assert "n_policies_y1\"] >=" not in src
            assert "n_policies_y1'] >=" not in src


# =============================================================
# 5-7  The boundary values
# =============================================================

class TestBoundaryValues:

    @_NEEDS_DATA
    def test_exact_zero_and_exact_one_are_retained(self, frames):
        d, t = frames["ccs"]["frame"], frames["ccs"]["table"].iloc[0]
        assert int(t["n_at_zero"]) > 0 and int(t["n_at_one"]) > 0
        assert int(t["n"]) == len(d)                 # nobody dropped
        assert bool(t["boundary_values_retained"])
        y = d[eq.CCS_OUTCOME].to_numpy(float)
        assert float(y.min()) == 0.0 and float(y.max()) == 1.0

    def test_nothing_clips_squeezes_or_epsilon_shifts_the_response(self):
        for fn in (eq.build_ccs_sample, eq.compute_contents_coverage_share,
                   eq._frac_logit):
            code = _code_only(inspect.getsource(fn))
            for banned in ("np.clip(y", "clip(y,", "0.999", "0.001", "eps",
                           "1e-6 +", "squeeze", "shrink"):
                assert banned not in code, f"{banned} in {fn.__name__}"

    def test_the_estimator_documents_that_the_boundary_is_the_data(self):
        doc = _flat(inspect.getdoc(eq._frac_logit))
        assert "EXACT 0 and EXACT 1 are ordinary observations" in doc
        assert "the boundary mass is the data, not a defect" in doc


# =============================================================
# 8-9  The model family
# =============================================================

class TestModelFamily:

    def test_the_primary_is_a_fractional_logit(self):
        src = inspect.getsource(eq.compute_contents_coverage_share)
        assert "_frac_logit(y, X, county)" in src
        assert "fractional logit" in eq.CCS_MODEL_LABEL.lower()

    def test_the_mean_specification_is_papke_wooldridge(self):
        doc = _flat(inspect.getdoc(eq._frac_logit))
        assert "Lambda(X'beta)" in doc
        assert "Papke" in doc and "Wooldridge" in doc and "1996" in doc
        assert "Journal of Applied Econometrics" in doc
        assert "quasi" in doc.lower()
        assert "Papke" in eq.CCS_REFERENCE and "1996" in eq.CCS_REFERENCE

    def test_there_is_exactly_one_fractional_logit_in_the_project(self):
        assert _EQ_SRC.count("def _frac_logit(") == 1
        assert _RB_SRC.count("def _frac_logit(") == 0
        assert "_frac_logit       = _EQ._frac_logit" in _RB_SRC
        assert inspect.getsource(rb._frac_logit) == inspect.getsource(eq._frac_logit)

    @_NEEDS_DATA
    def test_fitted_values_stay_inside_the_unit_interval(self, frames):
        t = frames["ccs"]["table"].iloc[0]
        mu = frames["ccs"]["mu"]
        assert bool(t["fitted_always_in_unit_interval"])
        assert float(mu.min()) >= 0.0 and float(mu.max()) <= 1.0


# =============================================================
# 10-15  Conditioning set, inference, weighting
# =============================================================

class TestSpecification:

    _BANNED = ("owner_share", "mortgage_share", "log_pop", "sfha_share",
               "prefirm_share", "FIAR_median", "median_hh_income",
               "median_premium", "cov_sum_y1", "cov_per_policy",
               "n_policies_y1")

    def test_it_uses_d1s_b1_control_set(self):
        src = inspect.getsource(eq.compute_contents_coverage_share)
        assert "_d1_design(d, D1_PRIMARY)" in src
        assert eq.D1_PRIMARY == ["poverty_pct", "log_owner_occ", "flood_eal"]

    @_NEEDS_DATA
    def test_the_design_is_b1_plus_state_fe_and_nothing_else(self, frames):
        names = frames["ccs"]["names"]
        non_fe = [n for n in names if not n.startswith("state_")]
        assert non_fe == ["const"] + eq.D1_PRIMARY
        assert sum(1 for n in names if n.startswith("state_")) == 50
        for banned in self._BANNED:
            assert banned not in names, banned

    def test_a_guard_refuses_a_changed_conditioning_set(self):
        src = inspect.getsource(eq.compute_contents_coverage_share)
        assert 'if non_fe != ["const"] + list(D1_PRIMARY):' in src
        assert "D1_EXCLUDED_FROM_PRIMARY" in src
        assert "raise AssertionError" in src

    def test_the_policy_count_is_never_a_covariate_or_a_weight(self):
        code = _code_only(inspect.getsource(eq.compute_contents_coverage_share))
        assert "n_policies_y1" not in code
        # _frac_logit takes no weight argument at all
        assert list(inspect.signature(eq._frac_logit).parameters) == \
            ["y", "X", "cluster"]

    def test_inference_is_county_clustered(self):
        src = inspect.getsource(eq.compute_contents_coverage_share)
        assert 'county = d["county"].to_numpy()' in src
        assert "_frac_logit(y, X, county)" in src
        doc = _flat(inspect.getdoc(eq._frac_logit))
        assert "CLUSTER-SUMMED scores" in doc
        assert "G/(G-1)" in doc

    @_NEEDS_DATA
    def test_the_weighting_is_equal_tract(self, frames):
        t = frames["ccs"]["table"].iloc[0]
        assert "equal tract" in t["weighting"]
        assert not bool(t["policy_weighted"])
        code = _code_only(inspect.getsource(eq.compute_contents_coverage_share))
        for banned in ("sqrt(w", "weights=", "var_weights", "freq_weights"):
            assert banned not in code, banned

    def test_poverty_enters_linearly_and_only_once(self):
        code = _code_only(inspect.getsource(eq.compute_contents_coverage_share))
        for banned in ("poverty_sq", "poverty_pct ** 2", "poverty_decile",
                       "np.power"):
            assert banned not in code, banned


# =============================================================
# 16-17  No binomial likelihood, no rounding
# =============================================================

class TestNoBinomial:

    def test_no_binomial_likelihood_on_the_contents_share(self):
        """Scoped to the CCS code path, deliberately.

        D1 Part 1 legitimately fits a statsmodels GLM with a Binomial family:
        that is a BERNOULLI logit on a 0/1 presence indicator, one observation
        per tract, and it has nothing to do with counts of trials. What must not
        exist is a binomial-COUNTS likelihood on the contents numerator and
        denominator, because those counts are fractional.
        """
        ccs_fns = (eq.build_ccs_sample, eq.compute_contents_coverage_share,
                   eq._frac_logit, rb.run_contents_coverage_share_robustness)
        for fn in ccs_fns:
            low = _code_only(inspect.getsource(fn)).lower()
            for banned in ("binom.logpmf", "binom.pmf", "families.binomial",
                           "family=binomial", "n_trials", "successes",
                           "glm("):
                assert banned not in low, f"{banned} in {fn.__name__}"

    def test_d1_part_1s_bernoulli_logit_is_untouched(self):
        """The one legitimate Binomial family in SQ3 — and it is D1's, not
        this outcome's."""
        src = inspect.getsource(eq.compute_d1_part1)
        assert "families.Binomial" in src
        assert "contents" not in src.lower()

    def test_the_counts_never_reach_a_likelihood_as_trials(self):
        code = _code_only(inspect.getsource(eq.compute_contents_coverage_share))
        assert "n_contents_y1" not in code      # only the ratio is modelled
        assert "n_policies_y1" not in code

    def test_counts_are_never_rounded(self):
        for fn in (eq.build_ccs_sample, eq.compute_contents_coverage_share):
            code = _code_only(inspect.getsource(fn))
            for banned in ("np.round", ".round(", "astype(int)", "np.rint"):
                assert banned not in code, f"{banned} in {fn.__name__}"

    @_NEEDS_DATA
    def test_the_artefact_records_that_no_binomial_was_used(self, frames):
        t = frames["ccs"]["table"].iloc[0]
        assert not bool(t["binomial_likelihood_used"])
        assert not bool(t["counts_rounded"])
        note = str(t["denominator_note"]).lower()
        assert "crosswalk-adjusted" in note
        assert "not integer bernoulli trials" in note
        assert "no binomial likelihood" in note

    @_NEEDS_DATA
    def test_the_counts_really_are_fractional(self, frames):
        """The fact the whole decision rests on, checked against the data."""
        d = frames["ccs"]["frame"]
        for col in ("n_policies_y1", "n_contents_y1"):
            v = d[col].astype(float).to_numpy()
            assert (np.abs(v - np.round(v)) > 1e-9).any(), col


# =============================================================
# 18-19  The headline quantity
# =============================================================

class TestReporting:

    @_NEEDS_DATA
    def test_the_headline_is_the_ape(self, frames):
        t = frames["ccs"]["table"].iloc[0]
        assert "average partial effect" in str(t["headline_quantity"]).lower()
        assert "technical output only" in str(t["headline_quantity"])
        for col in ("poverty_ape_pp_per_pp", "poverty_ape_pp_per_10pp",
                    "ape_ci_lo_pp_per_10pp", "ape_ci_hi_pp_per_10pp",
                    "ape_mean_variance_factor", "ape_se_method"):
            assert col in frames["ccs"]["table"].columns, col

    @_NEEDS_DATA
    def test_the_ape_is_beta_times_the_mean_variance_factor(self, frames):
        t = frames["ccs"]["table"].iloc[0]
        assert float(t["poverty_ape_share_per_pp"]) == pytest.approx(
            float(t["poverty_logit_coef"]) * float(t["ape_mean_variance_factor"]),
            rel=1e-12)
        assert float(t["poverty_ape_pp_per_10pp"]) == pytest.approx(
            10.0 * float(t["poverty_ape_pp_per_pp"]), rel=1e-12)

    @_NEEDS_DATA
    def test_it_reproduces_the_pre_approval_diagnostic(self, frames):
        t = frames["ccs"]["table"].iloc[0]
        assert float(t["poverty_logit_coef"]) == pytest.approx(-0.02435, abs=5e-5)
        assert float(t["poverty_ape_pp_per_pp"]) == pytest.approx(-0.368, abs=5e-3)
        assert float(t["poverty_ape_pp_per_10pp"]) == pytest.approx(-3.678, abs=5e-3)
        assert float(t["mean_outcome"]) == pytest.approx(0.798, abs=5e-3)
        assert float(t["share_at_zero"]) == pytest.approx(0.034, abs=2e-3)
        assert float(t["share_at_one"]) == pytest.approx(0.448, abs=2e-3)

    def test_the_console_leads_with_the_ape_not_the_logit_coefficient(self):
        src = inspect.getsource(eq.print_ccs_section)
        i_ape = src.index("APE (headline)")
        i_coef = src.index("logit coef (technical)")
        assert i_ape < i_coef
        assert "technical" in src[i_coef:i_coef + 60]

    def test_the_wording_is_not_household_take_up(self):
        src = inspect.getsource(eq.print_ccs_section)
        joined = re.sub(r'["\']\s*\n\s*[fr]?["\']', "", src)
        assert "share of policies with contents coverage" in joined \
            or "contents coverage share among observed NFIP policies" in joined
        assert "NOT household take-up" in joined
        low = joined.lower()
        for banned in ("household take-up", "probability a household",
                       "household insurance adoption", "chosen by policyholders"):
            # the phrase may appear ONLY inside an explicit denial
            for m in re.finditer(re.escape(banned), low):
                ctx = low[max(0, m.start() - 30):m.start()]
                assert "not " in ctx, f"{banned!r} asserted, not denied"

    @_NEEDS_DATA
    def test_the_interpretation_is_associational(self, frames):
        text = str(frames["ccs"]["table"].iloc[0]["interpretation"]).lower()
        assert "associational" in text
        assert "not a causal effect" in text
        for denial in ("not a causal effect", "not a hypothesis test"):
            text = text.replace(denial, " ")
        for banned in ("causal effect", "impact", "poverty causes",
                       "poverty reduces"):
            assert banned not in text, banned


# =============================================================
# 20-24  The robustness blocks
# =============================================================

class TestRobustness:

    @pytest.fixture(scope="class")
    def rob(self):
        du, _i = eq.prepare_analysis_universe()
        return rb.run_contents_coverage_share_robustness(du)

    @_NEEDS_DATA
    def test_the_three_surviving_rows_are_present(self, rob):
        """UPDATED 2026-08-14. The battery held four rows — primary, OLS, >= 5
        and >= 10 — until the freeze retired the >= 10 floor. Three remain."""
        assert set(rob["spec"]) == {"primary", "ols", "floor5"}
        assert len(rob) == 3
        assert rb.CCS_FLOORS == (5,)

    @_NEEDS_DATA
    def test_ols_robustness_shares_the_sample_and_the_controls(self, rob):
        p = rob[rob["spec"] == "primary"].iloc[0]
        o = rob[rob["spec"] == "ols"].iloc[0]
        assert int(o["n"]) == int(p["n"])
        assert o["controls"] == p["controls"]
        assert o["inference"] == "county-clustered"
        assert o["weighting"] == p["weighting"]
        assert o["poverty_form"] == "linear"

    @_NEEDS_DATA
    def test_ols_is_not_described_as_equally_preferred(self, rob):
        o = rob[rob["spec"] == "ols"].iloc[0]
        note = str(o["architecture_note"])
        assert "estimator-form robustness" in note
        assert "NOT an equally preferred model" in note
        assert int(o["n_fitted_outside_unit"]) > 0

    @_NEEDS_DATA
    def test_floor5_uses_the_same_fractional_logit(self, rob):
        p = rob[rob["spec"] == "primary"].iloc[0]
        f = rob[rob["spec"] == "floor5"].iloc[0]
        assert f["estimator_form"] == "fractional logit" == p["estimator_form"]
        assert f["model"] == p["model"]
        assert f["controls"] == p["controls"]
        assert f["weighting"] == p["weighting"]
        assert int(f["n_fitted_outside_unit"]) == 0

    @_NEEDS_DATA
    def test_floor5_excludes_only_tracts_below_five_policies(self, rob):
        du, _i = eq.prepare_analysis_universe()
        _p1, p2, _v = eq.build_d1_samples(du)
        full = eq.build_ccs_sample(p2)
        expect = int((full["n_policies_y1"] >= 5).sum())
        assert int(rob[rob["spec"] == "floor5"]["n"].iloc[0]) == expect

    @_NEEDS_DATA
    def test_floor5_is_labelled_a_targeted_sample_robustness(self, rob):
        f = rob[rob["spec"] == "floor5"].iloc[0]
        assert f["spec_label"] == rb.CCS_ROBUSTNESS_LABEL
        assert "TARGETED SMALL-DENOMINATOR SAMPLE ROBUSTNESS" in f["spec_label"]
        note = str(f["architecture_note"])
        assert "DIFFERENT POPULATION" in note
        assert "NOT cleaning" in note and "NOT a correction" in note
        assert "NOT a preferred sample" in note

    @_NEEDS_DATA
    def test_the_ten_policy_floor_is_retired_from_the_architecture(self, rob):
        """RETIRED 2026-08-14 by author decision.

        It was always a secondary sensitivity and never a headline; the freeze
        removed it because it restated what >= 5 says on a smaller share of the
        book. The test now pins its ABSENCE from the architecture and its
        ACTIVE REMOVAL from any canonical tree an earlier run wrote it into —
        an artefact that is no longer produced must not linger where a reader
        looks for current robustness.
        """
        assert "floor10" not in set(rob["spec"])
        assert rb.CCS_FLOORS == (5,)
        assert not hasattr(rb, "CCS_SENSITIVITY_LABEL")
        assert rob[rob["spec"] == "floor5"].iloc[0]["architecture_status"] == \
            "current_primary_outcome_robustness"
        assert "r_contents_coverage_share_floor10" in \
            rb.RETIRED_ROBUSTNESS_OUTPUTS
        # Every surviving mention must be either a retirement note or an entry
        # in RETIRED_ROBUSTNESS_OUTPUTS itself — never a writer.
        for line in _RB_SRC.splitlines():
            if "floor10" not in line:
                continue
            t = line.strip()
            ok = (any(w in line for w in ("RETIRED", "retired", "historical"))
                  or t.startswith('"r_contents'))
            assert ok, t
            assert "_rsave(" not in line, t

    @_NEEDS_DATA
    def test_no_floor_row_is_binomial_weighted_or_rounded(self, rob):
        assert not rob["binomial_likelihood_used"].any()
        assert not rob["counts_rounded"].any()
        assert not rob["policy_weighted"].any()
        assert not rob["confirmatory"].any()

    def test_the_block_is_standalone_not_in_the_r1_r9_battery(self):
        for fn in ("run_assumption_tests", "run_robustness",
                   "summarize_influence"):
            src = inspect.getsource(getattr(rb, fn))
            assert "contents_coverage_share" not in src, fn
            assert "CCS_" not in src, fn

    def test_no_reserved_r_number_was_used(self):
        src = inspect.getsource(rb.main)
        assert "r_contents_coverage_share_ols_" in src
        assert "r_contents_coverage_share_floor5_" in src
        # the retired >= 10 writer is GONE from main(), not merely renamed
        assert "r_contents_coverage_share_floor10_" not in src
        for reserved in ("r19_", "r20_", "r21_"):
            assert reserved not in src, reserved


# =============================================================
# 25-30  Architecture
# =============================================================

class TestArchitecture:

    @_NEEDS_DATA
    def test_no_hypothesis_number_and_not_confirmatory(self, frames):
        t = frames["ccs"]["table"].iloc[0]
        assert "none" in str(t["hypothesis_label"]).lower()
        assert "no h6c" in str(t["hypothesis_label"]).lower()
        assert bool(t["confirmatory"]) is False
        assert "not confirmatory" in str(t["analysis_role"]).lower()
        assert not frames["ccs"]["coeffs"]["confirmatory"].any()

    def test_no_h6c_is_created(self):
        for src, name in ((_EQ_SRC, "12"), (_RB_SRC, "12b")):
            for line in src.lower().splitlines():
                if "h6c" in line:
                    assert ("no h6c" in line or "not h6c" in line
                            or "retired" in line or "d-h6c-appendix" in line
                            or "former" in line or "relabelled" in line), (
                        f"{name}: {line.strip()}")

    def test_h7_h8_h9_are_not_renumbered(self):
        for fn in ("compute_h7a", "compute_h7b", "compute_h8a_report",
                   "compute_h8b", "compute_h8c", "compute_h8c_e2", "compute_h9"):
            assert hasattr(eq, fn), fn
        assert "THE ONLY CONFIRMATORY TEST IN SQ3" in _EQ_SRC

    def test_no_segmented_regression_or_threshold_search(self):
        for code, name in ((_EQ_CODE, "12"), (_RB_CODE, "12b")):
            low = code.lower()
            for banned in ("segmented", "breakpoint", "piecewise", "spline",
                           "threshold_search", "grid_search"):
                assert banned not in low, f"{banned} in {name}"

    def test_the_final_summary_keeps_it_out_of_the_numbered_block(self):
        src = inspect.getsource(eq.print_final_summary)
        i_num = src.index("3. Adjusted poverty gradient (Section D1")
        i_ccs = src.index("contents")
        assert i_ccs > i_num
        assert "NOT numbered H6 hypotheses" in re.sub(
            r'["\']\s*\n\s*[fr]?["\']', "", src)

    def test_the_final_summary_prints_only_recomputed_values(self):
        src = inspect.getsource(eq.print_final_summary)
        blk = src[src.index("if ccs is not None:"):]
        for hard in ("3.678", "0.024348", "64,015", "44.81", "28,684"):
            assert hard not in blk, f"hard-coded {hard}"


# =============================================================
# 31-37  Invariance and the R6 cleanup
# =============================================================

class TestInvariance:

    @_NEEDS_DATA
    def test_h6a_is_unchanged(self, frames):
        t = frames["d1"]["part1"]["table"]
        h = t[t["primary"]].iloc[0]
        assert int(h["n"]) == 82_386 and int(h["n_counties"]) == 3_142
        assert float(h["poverty_ape_pp_per_10pp"]) == pytest.approx(-3.7833, abs=5e-4)

    @_NEEDS_DATA
    def test_h6b_primary_is_unchanged(self, frames):
        t = frames["d1"]["part2"]["table"]
        h = t[t["primary"]].iloc[0]
        assert int(h["n"]) == 64_015 and int(h["n_counties"]) == 2_927
        assert float(h["poverty_coef_per_pp"]) == pytest.approx(-0.019647, abs=5e-7)
        assert float(h["se_cluster"]) == pytest.approx(0.001736, abs=5e-7)

    @_NEEDS_DATA
    def test_coverage_per_policy_is_unchanged(self, frames):
        t = frames["cpp"]["table"].iloc[0]
        assert int(t["n"]) == 64_015
        assert float(t["poverty_coef_dollars_per_pp"]) == pytest.approx(
            -1879.05, abs=0.05)

    @_NEEDS_DATA
    def test_section_1_3_is_unchanged(self, frames):
        res = eq.compute_policy_count_section(frames["du"])
        assert int(res["sample_summary"]["n_tracts"].iloc[0]) == 82_386
        assert float(res["joint"]["p"]) == pytest.approx(0.311848, abs=5e-6)

    def test_the_d1_and_cpp_functions_were_not_edited(self):
        for fn in ("build_d1_samples", "compute_d1_part1", "compute_d1_part2",
                   "compute_coverage_per_policy"):
            src = inspect.getsource(getattr(eq, fn))
            assert "contents_takeup" not in src, fn
            assert "CCS_" not in src, fn

    def test_contents_takeup_is_no_longer_pending(self):
        assert eq.PENDING_SPEC_REVIEW_METRICS == ()
        assert eq._metric_status("contents_takeup") == \
            "SUPERSEDED_BY_CONTENTS_COVERAGE_SHARE"
        assert "contents_takeup" in eq.SUPERSEDED_BY_CCS

    def test_r6_is_superseded_but_the_outcome_is_current(self):
        """The distinction the whole cleanup exists to make."""
        st = rb.metric_architecture_status("contents_takeup")
        assert st["architecture_status"] == rb.ARCH_SUPERSEDED_DIAGNOSTIC
        note = st["architecture_note"]
        assert "NO LONGER PENDING" in note
        assert "The OUTCOME is now a current SQ3 result" in note
        assert "LEGACY control set" in note
        r6 = rb.metric_architecture_status("contents_takeup", "frac_logit")
        assert r6["architecture_status"] == rb.ARCH_SUPERSEDED_DIAGNOSTIC
        assert "NOT the approved model" in r6["architecture_note"]

    def test_the_two_kinds_of_superseded_are_distinguished(self):
        assert rb.ARCH_SUPERSEDED != rb.ARCH_SUPERSEDED_DIAGNOSTIC
        assert rb.architecture_tag("total_coverage") == "[SUPERSEDED]"
        assert rb.architecture_tag("contents_takeup") == "[SUPERSEDED DIAG]"
        doc = inspect.getdoc(rb.metric_architecture_status)
        assert "TWO KINDS" in doc

    def test_no_tract_total_deductible_model_was_reactivated(self):
        for m in ("building_ded", "contents_ded", "combined_ded"):
            assert eq._metric_status(m) == "NOT_CONTRACT_TERM_ESTIMAND"
        assert eq._metric_status("total_coverage") == "SUPERSEDED_BY_D1"

    def test_no_console_block_still_calls_the_contents_share_pending(self):
        src = inspect.getsource(eq._print_poverty_gradient) \
            if hasattr(eq, "_print_poverty_gradient") else _EQ_SRC
        joined = re.sub(r'["\']\s*\n\s*[fr]?["\']', "", src)
        assert "no estimator has been selected for it" not in joined
        assert "The contents share is no" in joined or \
            "SUPERSEDED / RETAINED" in joined


# =============================================================
# Outputs and documentation
# =============================================================

class TestOutputsAndDocs:

    def test_the_primary_files_are_named_and_go_to_primary(self):
        src = inspect.getsource(eq.save_primary_outputs)
        assert 'f"03_contents_coverage_share_{YEAR}.csv"' in src
        assert 'f"03_contents_coverage_share_coefficients_{YEAR}.csv"' in src
        assert "ccs" in inspect.signature(eq.save_primary_outputs).parameters

    def test_the_decision_entry_records_the_approval(self):
        blk = _prose(_doc("decisions_sq4.md"))
        blk = blk[blk.index("## D-CCS"):]
        assert "2026-08-13" in blk
        assert "Contents coverage share" in blk
        assert "fractional logit" in blk
        assert "no minimum-policy floor" in blk.lower()
        assert "equal-tract weighting" in blk
        assert "no binomial likelihood is implemented" in blk
        assert "do not describe this as household take-up" in blk.lower()
        assert "average partial effect (APE)" in blk
        assert "population at risk is policies, not households" in blk

    def test_the_documentation_does_not_claim_preregistration(self):
        blk = _prose(_doc("decisions_sq4.md"))
        blk = blk[blk.index("## D-CCS"):]
        low = blk.lower()
        assert "| preregistered | no —" in low or "preregistered | no" in low
        assert "specified, diagnosed and approved 2026-08-13" in low
        pre = _prose(_doc("preregistration_sq4.md"))
        a8 = pre[pre.index("## A8 —"):]
        assert "NOT PREREGISTERED" in a8
        assert "not part of the preregistered plan" in a8
        assert "no model family for a bounded share had been approved" in a8

    def test_the_documentation_records_the_fractional_counts(self):
        blk = _prose(_doc("decisions_sq4.md"))
        blk = blk[blk.index("## D-CCS"):]
        assert "crosswalk-adjusted" in blk
        assert "15.95%" in blk and "14.33%" in blk
        assert "not numbers of Bernoulli trials" in blk
        assert "Counts are never rounded" in blk

    def test_the_documentation_records_the_r6_distinction(self):
        blk = _prose(_doc("decisions_sq4.md"))
        blk = blk[blk.index("## D-CCS"):]
        assert "no longer PENDING" in blk
        assert "CURRENT ADDITIONAL ASSOCIATIONAL OUTCOME" in blk
        assert "SUPERSEDED DIAGNOSTIC" in blk
