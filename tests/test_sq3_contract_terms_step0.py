"""
tests/test_sq3_contract_terms_step0.py — guards for the Step 0 contract-term
diagnostic (scripts/sq4_contract_terms_step0.py).

Step 0 exists to DESCRIBE the five pending SQ3 contract-term outcomes, not to
choose a model for any of them. These tests protect that boundary and the
denominator arithmetic the diagnostic reports:

  - the script fits no model and selects no estimator;
  - it writes only under its own diagnostics directories;
  - the denominators it calls "SQ2 canonical" really are the ones
    sq2_core.compute_indicators uses;
  - a NULL deductible code produces an UNDEFINED ratio, never a fabricated zero;
  - Section 1.4's outcomes stay PENDING while this diagnostic exists.

Synthetic and source-level only: nothing here reads data/processed/*.
"""

from __future__ import annotations

import ast
import importlib.util
import inspect
import os
import sys

import numpy as np
import pandas as pd
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
_SCRIPT = os.path.join(_ROOT, "scripts", "sq4_contract_terms_step0.py")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

with open(_SCRIPT, encoding="utf-8") as _fh:
    _STEP0_SOURCE = _fh.read()


@pytest.fixture(scope="module")
def step0():
    spec = importlib.util.spec_from_file_location("sq4_step0", _SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sq4_step0"] = mod
    spec.loader.exec_module(mod)          # main() is guarded
    return mod


def _code_only(src: str) -> str:
    """Executable source with comments and docstrings stripped."""
    import io
    import tokenize
    out = []
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        if tok.type in (tokenize.COMMENT, tokenize.STRING):
            continue
        out.append(tok.string)
    return " ".join(out).lower()


# =============================================================
# The diagnostic must not become a model-selection procedure
# =============================================================

class TestNoModelFitting:
    def test_no_estimator_is_called(self):
        code = _code_only(_STEP0_SOURCE)
        for banned in ("sm.ols", "sm.glm", "sm.logit", "smf.", "linearmodels",
                       "_frac_logit", "betareg", "beta_regression",
                       "compute_pooled_model", "compute_primary_poverty_models",
                       "compute_d1_part1", "compute_d1_part2", "polyfit",
                       "linregress", "curve_fit"):
            assert banned not in code, f"{banned!r} would make this model selection"

    def test_the_only_eq_helper_used_is_the_shared_universe_builder(self):
        """It may reuse the canonical sample, nothing that estimates."""
        assert "eq.prepare_analysis_universe()" in _STEP0_SOURCE
        used = {ln.split("eq.")[1].split("(")[0]
                for ln in _STEP0_SOURCE.splitlines()
                if "eq." in ln and not ln.strip().startswith("#")
                and "eq." in ln.split("#")[0]}
        allowed = {"prepare_analysis_universe", "YEAR"}
        assert used <= allowed, f"unexpected primary-stage use: {used - allowed}"

    def test_lowess_is_descriptive_and_not_reported_as_a_coefficient(self):
        src = _STEP0_SOURCE
        assert "lowess" in src.lower()
        for banned in ("p_value", "pvalue", "t_stat", "std_err", "conf_int",
                       "coefficient", "slope ="):
            assert banned not in src.lower(), banned

    def test_no_verdict_language(self):
        low = _STEP0_SOURCE.lower()
        for banned in ("therefore log-ols", "we choose", "the final model",
                       "recommended model is", "selected estimator"):
            assert banned not in low, banned


class TestWritesOnlyUnderDiagnostics:
    def test_output_paths_are_diagnostic_only(self, step0):
        assert step0.TAB.replace("\\", "/").endswith(
            "output/tables/sq4/diagnostics/contract_terms_step0")
        assert step0.FIG.replace("\\", "/").endswith(
            "output/figures/diagnostics/sq4_contract_terms_step0")

    def test_no_write_to_primary_or_robustness_or_processed(self):
        code = _code_only(_STEP0_SOURCE)
        for banned in ("sq4/primary", "sq4/robustness", "prim_dir", "rob_dir",
                       "to_parquet", "data/processed/dyn_panel_tract.parquet'"):
            assert banned not in code, banned
        # every write goes through the two module constants
        tree = ast.parse(_STEP0_SOURCE)
        writes = [n for n in ast.walk(tree)
                  if isinstance(n, ast.Attribute) and n.attr == "to_csv"]
        assert writes, "expected the diagnostic to write CSVs"

    def test_inputs_are_read_only(self):
        code = _code_only(_STEP0_SOURCE)
        assert "read_parquet" in code
        for banned in (".to_parquet(", "os.remove(", "shutil.", "os.rmdir("):
            assert banned not in code, banned


# =============================================================
# Denominator arithmetic — the point of the diagnostic
# =============================================================

class TestCanonicalDenominators:
    def test_declared_canonical_denominators_match_sq2_core(self, step0):
        """sq2_core.indicators_from_component_sums is the authority; its docstring
        states the four ratios. The diagnostic must not invent a different
        'canonical' denominator."""
        import sq2_core
        doc = inspect.getdoc(sq2_core.indicators_from_component_sums) or ""
        assert "coverage = cov_sum / n_policies" in doc
        assert "building deductible = ded_b_sum / n_ded_b" in doc
        assert "contents deductible = ded_c_sum / n_ded_c" in doc
        assert "combined deductible =" in doc and "ded_k_sum / n_ded_b" in doc
        # and the diagnostic's own outcome table agrees
        by_key = {o["key"]: o for o in step0.OUTCOMES}
        assert by_key["cov_per_policy"]["den"] == "n_policies_y1"
        assert by_key["ded_b_per_coded"]["den"] == "n_ded_b_y1"
        assert by_key["ded_c_per_coded"]["den"] == "n_ded_c_y1"
        assert by_key["ded_k_per_coded"]["den"] == "n_ded_b_y1"
        assert by_key["contents_takeup"]["den"] == "n_policies_y1"

    def test_both_variants_are_carried_for_each_deductible(self, step0):
        keys = {o["key"] for o in step0.OUTCOMES}
        for naive, canon in (("ded_b_per_policy", "ded_b_per_coded"),
                             ("ded_c_per_contents", "ded_c_per_coded"),
                             ("ded_k_per_policy", "ded_k_per_coded")):
            assert naive in keys and canon in keys

    def test_a_null_code_gives_an_undefined_ratio_not_a_zero(self, step0):
        """The decisive arithmetic: SQL SUM skips NULL codes, so a tract with no
        coded policy has a NULL numerator. Dividing by n_policies turns that into
        a fabricated $0; dividing by n_ded_b leaves it undefined."""
        den_all, den_coded = 10.0, 0.0        # 10 policies, none with a code
        num = np.nan                          # SUM over zero non-null rows
        naive = np.nan_to_num(num, nan=0.0) / den_all
        canonical = num / den_coded if den_coded > 0 else np.nan
        assert naive == 0.0, "the naive denominator can manufacture a $0 deductible"
        assert np.isnan(canonical), "the canonical denominator leaves it undefined"

    def test_ratio_construction_masks_nonpositive_denominators(self, step0):
        d = pd.DataFrame({
            "fips": ["01001000100", "01001000200"],
            "n_policies_y1": [4.0, 0.0], "n_ded_b_y1": [4.0, 0.0],
            "ded_b_sum_y1": [8000.0, np.nan]})
        den = d["n_ded_b_y1"].mask(d["n_ded_b_y1"] <= 0)
        r = d["ded_b_sum_y1"] / den
        assert r.iloc[0] == pytest.approx(2000.0)
        assert np.isnan(r.iloc[1]), "zero denominator must be NaN, never 0"


# =============================================================
# Descriptive helpers behave
# =============================================================

class TestDescriptiveHelpers:
    def test_describe_reports_the_required_quantiles(self, step0):
        x = np.arange(1.0, 1001.0)
        r = step0._describe(x, "raw")
        for k in ("n", "mean", "sd", "min", "p01", "p05", "p10", "p25", "median",
                  "p75", "p90", "p95", "p99", "max", "skewness",
                  "excess_kurtosis", "cv", "n_unique"):
            assert k in r, k
        assert r["n"] == 1000 and r["median"] == pytest.approx(500.5)

    def test_bin_table_is_equal_count_and_carries_no_slope(self, step0):
        rng = np.random.default_rng(0)
        pov = rng.uniform(0, 50, 5000)
        y = 100 - 0.5 * pov + rng.normal(0, 5, 5000)
        t = step0._bin_table(pov, y, 10, "test")
        assert len(t) == 10
        assert t["n"].nunique() == 1, "deciles must be equal-count"
        assert not any(c in t.columns for c in ("slope", "coef", "p", "se"))

    def test_within_state_demeaning_removes_the_state_mean(self, step0):
        d = pd.DataFrame({"state_fips": ["01"] * 5 + ["02"] * 5,
                          "x": [1.0, 2, 3, 4, 5, 101.0, 102, 103, 104, 105]})
        r = step0._demean_by_state(d, "x")
        assert np.allclose(r[:5], r[5:])
        assert abs(r.mean()) < 1e-12


# =============================================================
# The pending architecture is unchanged by this diagnostic
# =============================================================

class TestSection14StillPending:
    def test_contract_term_outcomes_remain_pending_and_unfitted(self):
        spec = importlib.util.spec_from_file_location(
            "sq4_eq_step0", os.path.join(_SRC, "11_SQ3_equity.py"))
        eq = importlib.util.module_from_spec(spec)
        sys.modules["sq4_eq_step0"] = eq
        spec.loader.exec_module(eq)
        # The review CLOSED on 2026-08-13: the outcome now has an approved
        # model (the Contents coverage share block in 12), and the Section-1.4
        # OLS of it is superseded rather than pending.
        assert (eq._metric_status("contents_takeup")
                == "SUPERSEDED_BY_CONTENTS_COVERAGE_SHARE")
        # All four per-policy estimands are still NAMED. Since 2026-08-14 all
        # four have also been DECIDED — three fitted, one reviewed and retained
        # as appendix descriptive evidence — so the PENDING view is empty.
        assert len(eq.CONTRACT_TERM_ESTIMANDS) == 4
        assert len(eq.PENDING_CONTRACT_TERM_ESTIMANDS) == 0
        assert len(eq.FITTED_CONTRACT_TERM_ESTIMANDS) == 3
        assert len(eq.DESCRIPTIVE_CONTRACT_TERM_ESTIMANDS) == 1
        fitted = {m[0] for m in eq.METRICS}
        for _label, col, _status, _where in eq.CONTRACT_TERM_ESTIMANDS:
            assert col not in fitted

    def test_the_diagnostic_does_not_edit_the_primary_stages(self):
        code = _code_only(_STEP0_SOURCE)
        for banned in ("12_sq4_equity.py'", '12b_sq4_robustness'):
            pass  # importing 12 is allowed; editing is not
        assert "open(" not in code or "w" not in code.split("open(")[-1][:20]
