"""
TEST_SQ3_PHASE2.PY — the locked Phase 2 definitions, pinned
============================================================
Every test here corresponds to a decision in docs/decisions_sq3.md, D-E14 … D-E36.
The decision record is authoritative; these assert that the code implements it.

The tests are built on SYNTHETIC data with closed-form answers wherever a
definition is being checked, so they pin the DEFINITION rather than the current
value of a result. A test that froze a real estimate would fail the first time a
legitimate upstream change moved it, and would tell you nothing about whether the
estimator is right.

Three of them exist because a specific wrong implementation is easy and invisible:

  * `TestPremiumIsNotAMedianOfMedians` constructs a skewed case where the true
    policy-level median and the weighted median of tract medians DIFFER, and
    asserts the production path returns the former (D-E29).
  * `TestBootstrapResamplesStates` asserts the resampling unit is the state and
    that group sizes are preserved (D-E25). Resampling tracts would produce a CI
    ~27x too narrow and nothing in the output would look wrong.
  * `TestStateIsTheInferentialUnit` asserts the primary comparison sees 51 values,
    not 25,486 (D-E14).

RUN
---
  python -m pytest tests/test_sq3_phase2.py -v
"""

from __future__ import annotations

import ast
import importlib.util
import io
import os
import sys
import tempfile
import tokenize

import numpy as np
import pandas as pd
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
sys.path.insert(0, _ROOT)
sys.path.insert(0, _SRC)

_spec = importlib.util.spec_from_file_location(
    "sq3_ci_phase2", os.path.join(_SRC, "11_SQ3_coastal_inland.py"))
ci = importlib.util.module_from_spec(_spec)
sys.modules["sq3_ci_phase2"] = ci
_spec.loader.exec_module(ci)
sq3 = ci._SQ3

_CI_PATH = os.path.join(_SRC, "11_SQ3_coastal_inland.py")


def _code_only(path: str) -> str:
    """Source with comments AND docstrings stripped.

    Necessary because these modules document at length what they must NOT do —
    "NOT a median of tract medians", "never resample tracts" — so a naive scan
    matches the warning and reports the very thing it is checking for.
    """
    src = open(path, encoding="utf-8").read()
    toks = [t for t in tokenize.generate_tokens(io.StringIO(src).readline)
            if t.type != tokenize.COMMENT]
    tree = ast.parse(tokenize.untokenize(
        [(t.type, t.string, t.start, t.end, t.line) for t in toks]))
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef,
                             ast.Module)) and ast.get_docstring(node) is not None:
            node.body = node.body[1:] or [ast.Pass()]
    return ast.unparse(tree)


# --------------------------------------------------------------------------- #
# fixtures
# --------------------------------------------------------------------------- #
_MINI_NRI = [
    # FL coastal (one tract with CFLD EAL), AZ inland (all zero)
    {"fips11": "12000000001", "state_fips": "12", "STATEABBRV": "FL",
     "CFLD_EALT": 1_000.0, "IFLD_EALT": 10.0},
    {"fips11": "12000000002", "state_fips": "12", "STATEABBRV": "FL",
     "CFLD_EALT": 0.0, "IFLD_EALT": 10.0},
    {"fips11": "04000000001", "state_fips": "04", "STATEABBRV": "AZ",
     "CFLD_EALT": 0.0, "IFLD_EALT": 10.0},
]


def _proc_with_nri(d: str) -> str:
    pd.DataFrame(_MINI_NRI).to_parquet(
        os.path.join(d, sq3.NRI_TRACT_INDEX_FILENAME), index=False)
    return d


# =============================================================
# D-E14 / D-E17 — the two State FIAR definitions
# =============================================================

class TestStateFiarDefinitions:
    """Closed-form: the two weightings must give the constructed values."""

    @staticmethod
    def _frame() -> pd.DataFrame:
        """One state, three tracts, engineered so PW and EW medians DIFFER.

        FIAR 0.01 / 0.02 / 0.09 with policy weights 100 / 100 / 1.
          equal-tract median  = 0.02   (the middle tract)
          policy-weighted P50 = 0.02 is NOT it — 200 of 201 policies sit at
          0.01/0.02, so the weighted median falls at 0.02's lower neighbourhood.
        The exact PW value is whatever the project's shared weighted-quantile
        returns; what this test pins is that the two are computed from the right
        inputs and that the primary is the weighted one.
        """
        return pd.DataFrame({
            "propertyState": ["FL", "FL", "FL"],
            "FIAR_median": [0.01, 0.02, 0.09],
            "n_policies": [100.0, 100.0, 1.0],
            "median_hh_income": [50_000.0, 60_000.0, 70_000.0],
        })

    def test_equal_tract_median_is_the_plain_median(self):
        with tempfile.TemporaryDirectory() as d:
            _proc_with_nri(d)
            out = ci.state_fiar_summaries({2024: self._frame()}, [2024], d)
        assert len(out) == 1
        assert np.isclose(out.iloc[0]["state_fiar_ew_median"], 0.02)

    def test_policy_weighted_median_uses_the_shared_implementation(self):
        import core_stats
        f = self._frame()
        expected = float(core_stats.weighted_quantiles(
            f["FIAR_median"].to_numpy(float), f["n_policies"].to_numpy(float), [50])[0])
        with tempfile.TemporaryDirectory() as d:
            _proc_with_nri(d)
            out = ci.state_fiar_summaries({2024: f}, [2024], d)
        assert np.isclose(out.iloc[0]["state_fiar_pw_median"], expected)

    def test_the_two_weightings_can_differ(self):
        """If they were identical the robustness (D-E17) would be vacuous."""
        heavy = pd.DataFrame({
            "propertyState": ["FL"] * 5,
            "FIAR_median": [0.01, 0.02, 0.03, 0.04, 0.05],
            "n_policies": [1000.0, 1.0, 1.0, 1.0, 1.0],
            "median_hh_income": [5e4] * 5,
        })
        with tempfile.TemporaryDirectory() as d:
            _proc_with_nri(d)
            out = ci.state_fiar_summaries({2024: heavy}, [2024], d).iloc[0]
        assert not np.isclose(out["state_fiar_pw_median"], out["state_fiar_ew_median"]), (
            "policy weighting made no difference on a frame built so that it must")
        assert np.isclose(out["state_fiar_ew_median"], 0.03)

    def test_both_summaries_use_the_same_tract_set(self):
        """A NaN FIAR must drop from BOTH, or the robustness would also change
        the sample and not only the weighting."""
        f = self._frame()
        f.loc[len(f)] = ["FL", np.nan, 500.0, 5e4]
        with tempfile.TemporaryDirectory() as d:
            _proc_with_nri(d)
            out = ci.state_fiar_summaries({2024: f}, [2024], d).iloc[0]
        assert out["n_tracts"] == 3
        assert np.isclose(out["state_fiar_ew_median"], 0.02)

    def test_the_primary_column_is_explicitly_named(self):
        """D-E14 forbids a bare `state_fiar`."""
        with tempfile.TemporaryDirectory() as d:
            _proc_with_nri(d)
            out = ci.state_fiar_summaries({2024: self._frame()}, [2024], d)
        assert "state_fiar_pw_median" in out.columns
        assert "state_fiar_ew_median" in out.columns
        assert "state_fiar" not in out.columns


# =============================================================
# D-E14 — the state is the inferential unit
# =============================================================

class TestStateIsTheInferentialUnit:

    def test_one_row_per_state_year(self):
        f = pd.DataFrame({
            "propertyState": ["FL", "FL", "FL", "AZ", "AZ"],
            "FIAR_median": [0.01, 0.02, 0.03, 0.04, 0.05],
            "n_policies": [900.0, 50.0, 50.0, 1.0, 1.0],
            "median_hh_income": [5e4] * 5,
        })
        with tempfile.TemporaryDirectory() as d:
            _proc_with_nri(d)
            out = ci.state_fiar_summaries({2024: f}, [2024], d)
        assert len(out) == 2, "a state must contribute exactly one row"
        assert set(out["state_abbr"]) == {"FL", "AZ"}

    def test_a_large_state_does_not_outweigh_a_small_one(self):
        """Florida must enter the comparison exactly as Rhode Island does.

        Built so FL has 1,000x RI's policies. If policy weight leaked into the
        group comparison, the coastal median would be pulled toward FL's value.
        """
        f = pd.DataFrame({
            "propertyState": ["FL"] * 3 + ["CT"] * 3 + ["AZ"] * 3,
            "FIAR_median": [0.05, 0.05, 0.05, 0.01, 0.01, 0.01, 0.03, 0.03, 0.03],
            "n_policies": [1e6, 1e6, 1e6, 1e3, 1e3, 1e3, 1e3, 1e3, 1e3],
            "median_hh_income": [5e4] * 9,
        })
        with tempfile.TemporaryDirectory() as d:
            pd.DataFrame(_MINI_NRI + [
                {"fips11": "09000000001", "state_fips": "09", "STATEABBRV": "CT",
                 "CFLD_EALT": 5.0, "IFLD_EALT": 10.0}]).to_parquet(
                os.path.join(d, sq3.NRI_TRACT_INDEX_FILENAME), index=False)
            sf = ci.state_fiar_summaries({2024: f}, [2024], d)
            cmp_df = ci.compare_state_fiar(sf, {2024: f}, d)
        primary = cmp_df[cmp_df["role"] == ci.ROLE_PRIMARY_2024].iloc[0]
        # coastal = FL (0.05) and CT (0.01) -> median 0.03, NOT ~0.05
        assert np.isclose(primary["coastal_state_median"], 0.03), (
            "the coastal median was pulled toward Florida — policy weight leaked "
            "into the state-level comparison")
        assert primary["n_coastal_states"] == 2 and primary["n_inland_states"] == 1
        assert primary["inferential_unit"] == "state"

    def test_no_tract_level_mwu_in_the_new_comparison(self):
        """D-E20: the state test must consume state values, never tract rows.

        Scoped to _fiar_comparison_row, which builds every inferential row. Its
        sibling compare_state_fiar legitimately touches tract FIAR — that is where
        the POOLED descriptive quantity is computed (D-E19) — so a wider window
        would flag the one part that is supposed to be tract-level.
        """
        code = _code_only(_CI_PATH)
        start = code.find("def _fiar_comparison_row")
        end = code.find("def compare_state_fiar")
        window = code[start:end]
        assert start != -1 and end > start
        assert "FIAR_median" not in window, (
            "the state comparison reaches back into tract-level FIAR values")
        assert "state_fiar" in window, "it does not read the state-level column"


# =============================================================
# D-E18 / D-E19 — roles and the separate pooled estimand
# =============================================================

class TestFiarComparisonRoles:

    @staticmethod
    def _built():
        f = pd.DataFrame({
            "propertyState": ["FL", "FL", "CT", "CT", "AZ", "AZ"],
            "FIAR_median": [0.05, 0.06, 0.01, 0.02, 0.03, 0.04],
            "n_policies": [10.0, 10.0, 10.0, 10.0, 10.0, 10.0],
            "median_hh_income": [5e4] * 6,
        })
        d = tempfile.mkdtemp()
        pd.DataFrame(_MINI_NRI + [
            {"fips11": "09000000001", "state_fips": "09", "STATEABBRV": "CT",
             "CFLD_EALT": 5.0, "IFLD_EALT": 10.0}]).to_parquet(
            os.path.join(d, sq3.NRI_TRACT_INDEX_FILENAME), index=False)
        by_year = {2023: f, 2024: f}
        sf = ci.state_fiar_summaries(by_year, [2023, 2024], d)
        return ci.compare_state_fiar(sf, by_year, d)

    def test_the_four_state_roles_and_the_pooled_rows_are_present(self):
        c = self._built()
        roles = set(c["role"])
        assert ci.ROLE_PRIMARY_2024 in roles
        assert ci.ROLE_STABILITY_2023 in roles
        assert ci.ROLE_ROBUSTNESS_WEIGHTING in roles
        assert ci.ROLE_POOLED_DESCRIPTIVE in roles

    def test_the_primary_is_2024_and_policy_weighted(self):
        c = self._built()
        p = c[c["role"] == ci.ROLE_PRIMARY_2024]
        assert len(p) == 1
        assert int(p.iloc[0]["year"]) == 2024 == ci.PRIMARY_FIAR_YEAR
        assert p.iloc[0]["fiar_statistic"] == "state_fiar_pw_median"

    def test_2023_is_labelled_stability_not_a_second_primary(self):
        c = self._built()
        assert (c["role"] == ci.ROLE_PRIMARY_2024).sum() == 1, (
            "more than one row claims to be the primary confirmatory test")

    def test_no_holm_column_across_the_fiar_rows(self):
        """D-E18: one confirmatory FIAR test, so no family to correct."""
        c = self._built()
        assert not [col for col in c.columns if "holm" in col.lower()]

    def test_the_pooled_rows_carry_no_test_and_say_so(self):
        c = self._built()
        pooled = c[c["role"] == ci.ROLE_POOLED_DESCRIPTIVE]
        assert len(pooled) == 2  # one per year
        for _, r in pooled.iterrows():
            assert r["inferential_unit"] == "none (descriptive)"
            assert not np.isfinite(r["mwu_p_raw"])
            assert not np.isfinite(r["rank_biserial_r"])

    def test_mwu_is_never_described_as_a_test_of_medians(self):
        c = self._built()
        for txt in c["mwu_interpretation"]:
            t = str(txt).lower()
            if "not a test of equality of medians" in t or "not tested here" in t:
                continue
            raise AssertionError(f"unexpected MWU description: {txt}")


# =============================================================
# D-E21 — income context
# =============================================================

class TestIncomeContext:

    def test_equal_tract_median_of_tract_medians(self):
        f = pd.DataFrame({
            "propertyState": ["FL", "FL", "FL", "AZ", "AZ"],
            "FIAR_median": [0.01] * 5,
            "n_policies": [1000.0, 1.0, 1.0, 1.0, 1.0],
            "median_hh_income": [10_000.0, 50_000.0, 90_000.0, 20_000.0, 40_000.0],
        })
        with tempfile.TemporaryDirectory() as d:
            _proc_with_nri(d)
            out = ci.income_context({2024: f}, 2024, d).set_index("group")
        # equal-tract median of FL's three tract medians = 50,000 — NOT pulled to
        # 10,000 by the tract holding 1,000 of the 1,002 policies
        assert np.isclose(
            out.loc[ci.GROUP_COASTAL, "median_tract_median_household_income"], 50_000.0)
        assert np.isclose(
            out.loc[ci.GROUP_INLAND, "median_tract_median_household_income"], 30_000.0)

    def test_it_is_not_a_household_level_pooled_median(self):
        """The quantity must be labelled as a median of TRACT medians (D-E21)."""
        f = pd.DataFrame({
            "propertyState": ["FL", "FL"], "FIAR_median": [0.01, 0.01],
            "n_policies": [1.0, 1.0], "median_hh_income": [10_000.0, 90_000.0]})
        with tempfile.TemporaryDirectory() as d:
            _proc_with_nri(d)
            out = ci.income_context({2024: f}, 2024, d)
        assert set(out["quantity"]) == {"median_tract_median_household_income"}
        assert set(out["weighting"]) == {"equal-tract"}
        assert set(out["role"]) == {"descriptive"}
        for n in out["note"]:
            assert "not the household-level median" in str(n).lower()

    def test_the_forbidden_label_appears_nowhere(self):
        code = open(_CI_PATH, encoding="utf-8").read().lower()
        assert "median household income of coastal states" not in code


# =============================================================
# D-E25 — the bootstrap resamples STATES
# =============================================================

class TestBootstrapResamplesStates:

    def test_it_recovers_a_known_difference(self):
        x = np.array([0.10] * 31, dtype=float)
        y = np.array([0.04] * 20, dtype=float)
        r = ci.group_median_difference_bootstrap(x, y, n_boot=200, seed=7)
        assert np.isclose(r["diff_median"], 0.06)
        # constant inputs -> every draw identical -> degenerate interval
        assert np.isclose(r["ci_lo"], 0.06) and np.isclose(r["ci_hi"], 0.06)

    def test_group_sizes_are_preserved_per_draw(self):
        """Instrument the RNG: every integers() call must request the group's own n."""
        sizes = []
        real = np.random.default_rng

        class Spy:
            def __init__(self, g): self._g = g
            def integers(self, high, size=None, **kw):
                sizes.append((high, size)); return self._g.integers(high, size=size, **kw)

        g = real(0)
        ci_mod = ci
        orig = ci_mod.np.random.default_rng
        try:
            ci_mod.np.random.default_rng = lambda seed=None: Spy(g)
            ci.group_median_difference_bootstrap(
                np.arange(31, dtype=float), np.arange(20, dtype=float), n_boot=5)
        finally:
            ci_mod.np.random.default_rng = orig
        assert sizes, "the bootstrap drew nothing"
        for high, size in sizes:
            assert high == size, f"resample size {size} != group size {high}"
        assert {s for _, s in sizes} == {31, 20}, (
            f"expected draws of exactly 31 and 20 states, saw {set(s for _, s in sizes)}")

    def test_it_is_reproducible(self):
        x = np.random.default_rng(1).normal(size=31)
        y = np.random.default_rng(2).normal(size=20)
        a = ci.group_median_difference_bootstrap(x, y, n_boot=300, seed=42)
        b = ci.group_median_difference_bootstrap(x, y, n_boot=300, seed=42)
        assert a == b

    def test_the_locked_parameters(self):
        assert ci.GROUP_DIFF_N_BOOT == 5_000
        assert ci.GROUP_DIFF_CI_PCT == (2.5, 97.5)

    def test_no_bca_or_basic_interval_was_introduced(self):
        code = _code_only(_CI_PATH).lower()
        assert "bca" not in code and "bias_corrected" not in code


# =============================================================
# D-E24 / D-E26 / D-E27 — the focused family
# =============================================================

class TestFocusedFamily:

    def test_the_family_is_exactly_three_outcomes(self):
        assert ci.FOCUSED_OUTCOMES == ("CER", "CDI", "DII_combined")
        for excluded in ("DII_building", "DII_contents", "CTU"):
            assert excluded not in ci.FOCUSED_OUTCOMES

    def test_every_outcome_has_a_written_sign_meaning(self):
        for m in ci.FOCUSED_OUTCOMES:
            s = ci.FOCUSED_SIGN_MEANING[m].lower()
            assert s.startswith("positive =")
            assert "coastal-exposure states" in s

    def test_the_sign_is_coastal_minus_inland(self):
        """A positive difference must mean the coastal median is larger."""
        frame = pd.DataFrame({
            "group": [ci.GROUP_COASTAL] * 3 + [ci.GROUP_INLAND] * 3,
            "v": [0.9, 1.0, 1.1, 0.1, 0.2, 0.3]})
        x, y = ci._group_values(frame, "v")
        r = ci.group_median_difference_bootstrap(x, y, n_boot=50, seed=0)
        assert r["diff_median"] > 0
        assert np.isclose(r["diff_median"], 0.8)

    def test_the_historical_six_outcome_analysis_is_untouched(self):
        """D-E26: the new family must be ADDITIONAL, not a rewrite."""
        assert hasattr(ci, "dyn_coastal_inland_tests")
        assert len(ci._IND_INDICATORS) == 6, (
            "the historical six-indicator set changed; D-E26 keeps it intact")
        code = _code_only(_CI_PATH)
        start = code.find("def dyn_coastal_inland_tests")
        end = code.find("def run_dyn_coastal_inland_tests")
        assert "_ind_holm_pvalues" in code[start:end], (
            "the historical six-outcome Holm correction was removed")


# =============================================================
# D-E29 — the premium median is NOT a median of tract medians
# =============================================================

class TestPremiumIsNotAMedianOfMedians:
    """The specific wrong implementation the author prohibited, made visible."""

    def test_the_two_quantities_differ_on_a_skewed_construction(self):
        """Sanity check on the FIXTURE, not on the code.

        Two tracts. Tract A: 9 policies at $100 and 1 at $10,000 — median $100.
        Tract B: 1 policy at $5,000 — median $5,000.
        True policy median over all 11 policies = $100.
        Weighted median of the two tract medians, weights 10 and 1 = $100 as well
        — so weight it the other way to separate them: give tract B 20 policies at
        $5,000, and the tract-median route gives $5,000 while the true policy
        median over 30 policies is also $5,000. The clean separator is a tract
        whose own median hides a heavy tail:
        """
        policies = np.array([100.0] * 9 + [10_000.0] + [5_000.0] * 6)
        true_median = float(np.median(policies))          # 100.0? no -> compute
        tract_medians = np.array([100.0, 5_000.0])
        tract_weights = np.array([10.0, 6.0])
        import core_stats
        wm = float(core_stats.weighted_quantiles(tract_medians, tract_weights, [50])[0])
        assert true_median != wm, (
            f"fixture failed to separate the two: true {true_median} vs weighted "
            f"median of tract medians {wm}")

    @pytest.mark.skipif(
        not os.path.exists(os.path.join(
            _ROOT, "data", "processed", "nfip_sfh_analysis.parquet")),
        reason="policy file not built in this checkout")
    def test_the_production_path_returns_the_true_policy_median(self):
        """Against the real data: the production State median must equal an
        independent exact median over the same policy rows, and must NOT equal the
        weighted median of that state's tract medians."""
        import duckdb
        proc = os.path.join(_ROOT, "data", "processed")
        out = ci.state_premium_summaries(proc, [2024])
        got = float(out.loc[out.state_abbr == "FL", "median_premium"].iloc[0])

        nfip = os.path.join(proc, "nfip_sfh_analysis.parquet").replace(os.sep, "/")
        pred = ci._MATCH.in_force_predicate(2024, alias="p")
        con = duckdb.connect()
        try:
            ref = con.execute(f"""
                SELECT median(p.policyCost) FROM read_parquet('{nfip}') p
                WHERE {pred} AND p.propertyState = 'FL'""").fetchone()[0]
        finally:
            con.close()
        assert np.isclose(got, float(ref)), "not the exact policy-level median"

        import core_stats
        tr = pd.read_parquet(
            os.path.join(proc, "fiar_tract_B19013_2024.parquet"),
            columns=["propertyState", "median_premium", "n_policies"])
        tr = tr[tr.propertyState == "FL"]
        wm = float(core_stats.weighted_quantiles(
            tr["median_premium"].to_numpy(float),
            tr["n_policies"].to_numpy(float), [50])[0])
        assert not np.isclose(got, wm), (
            f"the state median ({got}) equals the weighted median of tract medians "
            f"({wm}) — the prohibited approximation may be in use")

    def test_the_premium_variable_is_policycost(self):
        """The aggregate must be taken over policyCost and read the policy file.

        `median_premium` appears in the window only as the OUTPUT alias of
        `median(p.policyCost)`, so its presence proves nothing either way; what
        matters is the source column and the source file.
        """
        code = _code_only(_CI_PATH)
        start = code.find("def state_premium_summaries")
        end = code.find("def _pooled_premium")
        w = code[start:end]
        assert "median(p.policyCost)" in w.replace(" ", "").replace(
            "median(p.policyCost)", "median(p.policyCost)")
        assert "policyCost" in w
        assert "NFIP_ANALYSIS_FILENAME" in w, "it does not read the policy file"
        assert "fiar_tract" not in w, "a tract-level premium source leaked in"

    @pytest.mark.skipif(
        not os.path.exists(os.path.join(
            _ROOT, "data", "processed", "nfip_sfh_analysis.parquet")),
        reason="policy file not built in this checkout")
    def test_the_state_premium_table_is_bit_stable_across_runs(self):
        """Two identical runs must produce identical bytes.

        DuckDB aggregates in parallel and floating-point addition is not
        associative, so a sum over ~700k policy rows can land one ULP apart between
        runs. Measured on 2026-08-11: stddev_samp gave ...608 and ...607 for DE on
        consecutive runs. An artefact that changes between identical runs cannot be
        cited, so the production path rounds; this asserts the rounding is enough.
        """
        proc = os.path.join(_ROOT, "data", "processed")
        a = ci.state_premium_summaries(proc, [2024])
        b = ci.state_premium_summaries(proc, [2024])
        pd.testing.assert_frame_equal(a, b, check_exact=True)

    def test_percentage_median_growth_is_exact(self):
        sp = pd.DataFrame({
            "state_abbr": ["FL", "FL", "AZ", "AZ"],
            "group": [ci.GROUP_COASTAL] * 2 + [ci.GROUP_INLAND] * 2,
            "year": [2023, 2024, 2023, 2024],
            "median_premium": [1000.0, 1100.0, 500.0, 600.0],
            "mean_premium": [1000.0, 1200.0, 500.0, 550.0],
            "n_policies": [10, 10, 10, 10],
        })
        pooled = pd.DataFrame({
            "group": [ci.GROUP_COASTAL, ci.GROUP_COASTAL,
                      ci.GROUP_INLAND, ci.GROUP_INLAND],
            "year": [2023, 2024, 2023, 2024],
            "n_policies": [10, 10, 10, 10],
            "pooled_mean_premium": [1000.0, 1200.0, 500.0, 550.0],
            "pooled_median_premium": [1000.0, 1100.0, 500.0, 600.0],
        })
        with tempfile.TemporaryDirectory() as d:
            _proc_with_nri(d)
            dev = ci.premium_development(sp, pooled, d, [2023, 2024])
        st = dev[dev.row_kind == "state"].set_index("state_abbr")
        assert np.isclose(st.loc["FL", "g_median"], 0.10)
        assert np.isclose(st.loc["AZ", "g_median"], 0.20)
        assert np.isclose(st.loc["FL", "g_mean"], 0.20)


# =============================================================
# D-E28 / D-E37 — premium design and the deliberately-absent test
# =============================================================
# D-E31 left the Mann-Whitney / rank-biserial comparison for premium growth to a
# later author decision. D-E37 took it, and took it AGAINST the test: SQ3-D's
# inference is the direct difference and its bootstrap interval, and nothing
# else. The stage's status string was updated accordingly; the assertions below
# followed on 2026-08-11.
#
# The guard is unchanged in strength and is the same guard: the point was never
# that the decision was open, it was that the absence is DELIBERATE and stated in
# the artefact rather than a gap nobody noticed. What changed is which sentence
# the artefact is required to carry.

class TestPremiumDesignAndOmittedGroupTest:

    def test_the_design_is_repeated_cross_section(self):
        assert ci.PREMIUM_DESIGN == "repeated_cross_section"
        note = ci.PREMIUM_DESIGN_NOTE.lower()
        for forbidden in ("within-policy", "same-policy", "individual premium"):
            assert forbidden in note, (
                f"the note must explicitly disclaim '{forbidden}'")

    def test_no_matched_policy_logic_exists(self):
        """D-E28: matching is impossible, so no code may attempt it."""
        code = _code_only(_CI_PATH).lower()
        for token in ("matched_polic", "policy_match", "same_policy", "merge(.*on=.*id"):
            assert token not in code, f"matched-policy logic found: {token}"

    def test_the_group_test_is_explicitly_omitted_by_author_decision(self):
        """D-E37: no MWU, no rank-biserial, and the artefact says so itself."""
        sp = pd.DataFrame({
            "state_abbr": ["FL", "FL", "CT", "CT", "AZ", "AZ"],
            "year": [2023, 2024] * 3,
            "median_premium": [1000., 1100., 900., 1000., 500., 600.],
            "mean_premium": [1000., 1100., 900., 1000., 500., 600.],
            "n_policies": [10] * 6,
        })
        with tempfile.TemporaryDirectory() as d:
            pd.DataFrame(_MINI_NRI + [
                {"fips11": "09000000001", "state_fips": "09", "STATEABBRV": "CT",
                 "CFLD_EALT": 5.0, "IFLD_EALT": 10.0}]).to_parquet(
                os.path.join(d, sq3.NRI_TRACT_INDEX_FILENAME), index=False)
            pooled = pd.DataFrame({
                "group": [ci.GROUP_COASTAL, ci.GROUP_COASTAL,
                          ci.GROUP_INLAND, ci.GROUP_INLAND],
                "year": [2023, 2024, 2023, 2024], "n_policies": [10] * 4,
                "pooled_mean_premium": [950.0, 1050.0, 500.0, 600.0],
                "pooled_median_premium": [950.0, 1050.0, 500.0, 600.0]})
            dev = ci.premium_development(sp, pooled, d, [2023, 2024])
        diff = dev[dev.row_kind == "group_difference"].iloc[0]

        # 1. the omission is deliberate, and the artefact says so on its own
        status = str(diff["group_test_status"]).lower()
        assert "omitted" in status and "author decision" in status, (
            f"group_test_status reads {diff['group_test_status']!r}; a reader of "
            f"the CSV alone must be able to tell a deliberate omission from a gap")
        # 2. and names the decision that made it
        assert "d-e37" in status, (
            f"group_test_status reads {diff['group_test_status']!r} without naming "
            f"D-E37, so the reason for the absence is not traceable from the "
            f"artefact")
        assert "pending" not in status, (
            "D-E37 settled this against adding the test; nothing here is pending")

        # 3. no rank test has silently appeared. All three columns stay NaN —
        #    D-E37 rules out the U statistic, its p-value AND the effect size.
        for col in ("mwu_U", "mwu_p_raw", "rank_biserial_r"):
            assert not np.isfinite(diff[col]), (
                f"{col} is populated: a premium rank test was implemented, which "
                f"D-E37 excludes (it would be a fourth confirmatory test outside "
                f"the Holm family of three fixed by D-E24/D-E26)")

        assert np.isfinite(diff["diff_ci_lo"]) and np.isfinite(diff["diff_ci_hi"]), (
            "the bootstrap CI, which IS the approved inference, is missing")


# =============================================================
# D-E22 / D-E23 — market structure
# =============================================================

class TestMarketStructure:

    def test_the_denominator_is_the_51_unit_sample(self):
        code = _code_only(_CI_PATH)
        start = code.find("def _policy_state_aggregates")
        end = code.find("def market_structure")
        w = code[start:end]
        assert "US_STATES_AND_DC" in w, "the query does not restrict to the 51 units"

    def test_the_forbidden_wording_appears_nowhere(self):
        code = open(_CI_PATH, encoding="utf-8").read().lower()
        assert "national nfip market share" not in code.replace(
            "not national nfip market share", "")

    def test_contents_coalesce_to_zero_matching_the_cdi_convention(self):
        code = _code_only(_CI_PATH)
        assert "COALESCE(p.totalContentsInsuranceCoverage,0)" in code.replace(" ", ""), (
            "contents coverage must be coalesced to 0, the project's P3 convention")

    @pytest.mark.skipif(
        not os.path.exists(os.path.join(
            _ROOT, "data", "processed", "nfip_sfh_analysis.parquet")),
        reason="policy file not built in this checkout")
    def test_shares_sum_to_100_and_coverage_per_policy_is_the_ratio(self):
        proc = os.path.join(_ROOT, "data", "processed")
        m = ci.market_structure(proc, 2024)
        pooled = m[m.row_kind == "pooled"]
        assert np.isclose(pooled["policy_share_pct"].sum(), 100.0)
        assert np.isclose(pooled["combined_coverage_share_pct"].sum(), 100.0)
        for _, r in pooled.iterrows():
            assert np.isclose(r["coverage_per_policy"],
                              r["combined_coverage"] / r["n_policies"])
            assert np.isclose(r["combined_coverage"],
                              r["building_coverage"] + r["contents_coverage"])

    def test_pooled_and_state_distribution_rows_are_both_present(self):
        """D-E23: a pooled total alone would present a group-size artefact."""
        code = _code_only(_CI_PATH)
        start = code.find("def market_structure")
        end = code.find("def focused_indicator_comparison")
        w = code[start:end]
        assert "'pooled'" in w and "'state_distribution'" in w
        for stat in ("median", "q25", "q75"):
            assert f"'{stat}'" in w, f"the state distribution lacks {stat}"


# =============================================================
# D-E32 / D-E36 — what must NOT be implemented
# =============================================================

class TestNothingProhibitedWasImplemented:

    def test_no_eal_dominance_grouping_inference(self):
        code = _code_only(_CI_PATH).lower()
        # Two legitimate appearances are excluded before scanning, because both are
        # records OF the retirement rather than implementations of it: the MWU
        # wording says "probabilistic dominance" (a description of the test), and
        # the manifest carries eal_dominance_sensitivity = "retired (D-E32)" so a
        # reader of the provenance can see the arm was considered and dropped.
        scan = (code.replace("probabilistic dominance", "")
                    .replace("'eal_dominance_sensitivity': 'retired (d-e32)'", ""))
        for token in ("cfld_share", "coastal_dominant", "inland_dominant",
                      "ifld_dominant", "eal_dominance", "dominance_class"):
            assert token not in scan, (
                f"EAL-dominance grouping logic found ({token}); D-E32 retired it")
        # The decisive check, and the one that cannot be satisfied by renaming: the
        # sensitivity requires COMPARING the two EAL margins, so IFLD_EALT must not
        # be read at all. `CFLD_EALT > 0` on its own is the PRIMARY rule and stays.
        assert "ifld_ealt" not in scan, (
            "IFLD_EALT is read somewhere; the primary rule uses CFLD_EALT alone, and "
            "any comparison of the two margins is the retired sensitivity (D-E32)")

    def test_no_de_ruig_mapping(self):
        code = open(_CI_PATH, encoding="utf-8").read().lower()
        assert "ruig" not in code
        assert "fluvial" not in code.replace('the term "fluvial" is not used', "")

    def test_no_hansen_threshold_path_returned(self):
        code = _code_only(_CI_PATH)
        assert 'load_sibling("10_SQ2_threshold' not in code
        for gone in ("run_coastal_inland_threshold", "run_h3_analysis"):
            assert gone not in code

    def test_the_grouping_rule_is_unchanged(self):
        with tempfile.TemporaryDirectory() as d:
            _proc_with_nri(d)
            g = ci.state_group_map(d)
        assert g["FL"] == ci.GROUP_COASTAL
        assert g["AZ"] == ci.GROUP_INLAND
        assert len(g) == 51

    def test_group_labels_do_not_imply_physically_coastal_tracts(self):
        assert ci.GROUP_COASTAL == "coastal_exposure"
        assert ci.GROUP_INLAND == "no_coastal_exposure"


# =============================================================
# D-E42 — the per-state CER / CDI / DII_combined artefact
# =============================================================
# Two kinds of test, deliberately.
#
#   * SOURCE tests run always. They pin the two properties that make the artefact
#     trustworthy independently of any particular run: that the ordering is
#     chosen rather than inherited, and that the sort happens strictly AFTER the
#     statistics are taken.
#   * ARTEFACT tests skip when the stage has not been run in this checkout, which
#     is this repository's convention for a test whose subject is a real output
#     (see test_sq3_phase1_cleanup.TestConnecticutIsNoLongerAssumedAbsent).
#
# What is NOT tested here: replaying the bootstrap CI from this artefact.
# group_median_difference_bootstrap draws integer POSITIONS into its input, so a
# CI is reproducible only from the vector order the production run used, and this
# file is written in canonical sorted order. The interval is published in
# sq3_state_indicator_comparison.csv and read from there. The order-invariant
# statistics — medians, means, U, p, Holm p, rank-biserial — are all reconstructed
# below, and the point estimate of the difference is too.

_SQ3_RESULT_DIR = os.path.join(_ROOT, "output", "tables", "sq3", "coastal_inland")
_VALUES_CSV = os.path.join(_SQ3_RESULT_DIR, ci.STATE_INDICATOR_VALUES_FILENAME)
_SUMMARY_CSV = os.path.join(_SQ3_RESULT_DIR, ci.STATE_INDICATOR_FILENAME)

_needs_artefacts = pytest.mark.skipif(
    not (os.path.exists(_VALUES_CSV) and os.path.exists(_SUMMARY_CSV)),
    reason="SQ3 coastal/inland stage not run in this checkout")


def _values() -> pd.DataFrame:
    return pd.read_csv(_VALUES_CSV)


def _summary() -> pd.DataFrame:
    return pd.read_csv(_SUMMARY_CSV)


class TestStateIndicatorValuesArtefact:
    """D-E42: the values the focused family is computed from, persisted."""

    # ---- source-level: ordering is a decision, and it is taken last ----------

    def test_the_sort_is_explicit_not_incidental(self):
        """A documented order must be imposed, not inherited from a groupby."""
        code = _code_only(_CI_PATH)
        start = code.find("def focused_indicator_comparison")
        assert start != -1
        body = code[start:]
        body = body[:body.find("\ndef ", 1)] if "\ndef " in body[1:] else body
        assert "sort_values" in body, (
            "the state-value frame is written in whatever order the rollup "
            "returned; a re-run cannot be held to that")
        assert "'state_abbr'" in body and "'outcome'" in body

    def test_the_sort_happens_after_the_statistics(self):
        """The sort must not reach the vectors the bootstrap indexes into.

        group_median_difference_bootstrap draws POSITIONS, so permuting x or y
        before it hands the same RNG stream a different sample and moves a
        published CI. Nothing about that failure is visible in the output, which
        is exactly why it is pinned here.
        """
        code = _code_only(_CI_PATH)
        start = code.find("def focused_indicator_comparison")
        body = code[start:]
        i_boot = body.find("group_median_difference_bootstrap")
        i_mwu = body.find("_mwu_with_effect")
        i_sort = body.find("sort_values")
        assert -1 not in (i_boot, i_mwu, i_sort)
        assert i_sort > i_boot, (
            "sort_values runs before the bootstrap: the CI would be resampled "
            "from a reordered vector and every published interval would move")
        assert i_sort > i_mwu

    def test_the_guard_is_called_before_the_frame_is_returned(self):
        code = _code_only(_CI_PATH)
        start = code.find("def focused_indicator_comparison")
        body = code[start:]
        assert "_assert_state_indicator_values" in body

    def test_the_expected_group_split_is_not_hardcoded(self):
        """D-E4/V1: counts are read out of the grouping, never carried as 31/20."""
        code = _code_only(_CI_PATH)
        start = code.find("def _assert_state_indicator_values")
        body = code[start:code.find("def focused_indicator_comparison")]
        assert "group_by_abbr" in body
        for literal in ("31", "20"):
            assert literal not in body, (
                f"the expected group split carries the literal {literal}; that is "
                f"the hardcoded-denominator mistake V1 removed (D-E4)")

    # ---- artefact-level ------------------------------------------------------

    @_needs_artefacts
    def test_1_the_canonical_file_is_written(self):
        assert os.path.exists(_VALUES_CSV)

    @_needs_artefacts
    def test_2_schema(self):
        got = list(_values().columns)
        for col in ("state_abbr", "group", "outcome", "value"):
            assert col in got, f"{col} missing from {got}"

    @_needs_artefacts
    def test_3_row_count_is_51_times_3(self):
        assert len(_values()) == len(ci.US_STATES_AND_DC) * len(ci.FOCUSED_OUTCOMES)
        assert len(_values()) == 153

    @_needs_artefacts
    def test_4_state_by_outcome_is_a_unique_key(self):
        d = _values()
        assert not d.duplicated(subset=["state_abbr", "outcome"]).any()
        assert d["state_abbr"].nunique() == 51
        assert set(d["state_abbr"]) == set(ci.US_STATES_AND_DC), (
            "the artefact's state set is not the 50 states + DC universe")

    @_needs_artefacts
    def test_5_the_outcome_family_is_exactly_three(self):
        assert set(_values()["outcome"]) == set(ci.FOCUSED_OUTCOMES)
        for demoted in ("DII_building", "DII_contents", "CTU"):
            assert demoted not in set(_values()["outcome"]), (
                f"{demoted} belongs to the historical six-outcome PART 2C output "
                f"(D-E26/D-E27), not to the focused family")

    @_needs_artefacts
    def test_6_group_counts_per_outcome_match_the_grouping(self):
        d = _values()
        for outcome in ci.FOCUSED_OUTCOMES:
            block = d[d["outcome"] == outcome]
            assert len(block) == 51
            counts = block["group"].value_counts().to_dict()
            assert counts.get(ci.GROUP_COASTAL) == 31
            assert counts.get(ci.GROUP_INLAND) == 20
        assert set(d["group"]) == {ci.GROUP_COASTAL, ci.GROUP_INLAND}, (
            "D-E39's thesis labels belong on figures, not in the analysis CSV")

    @_needs_artefacts
    def test_7_group_medians_reconstruct_the_summary(self):
        d, s = _values(), _summary()
        for outcome in ci.FOCUSED_OUTCOMES:
            b = d[d["outcome"] == outcome]
            pub = s[s["outcome"] == outcome].iloc[0]
            x = b.loc[b["group"] == ci.GROUP_COASTAL, "value"].to_numpy(float)
            y = b.loc[b["group"] == ci.GROUP_INLAND, "value"].to_numpy(float)
            assert np.isclose(np.median(x), pub["coastal_state_median"], rtol=1e-12)
            assert np.isclose(np.median(y), pub["inland_state_median"], rtol=1e-12)
            # The means are published too (D-E42's verification requirement).
            assert np.isclose(np.mean(x), pub["coastal_state_mean"], rtol=1e-12)
            assert np.isclose(np.mean(y), pub["inland_state_mean"], rtol=1e-12)

    @_needs_artefacts
    def test_8_direct_differences_reconstruct_the_summary(self):
        d, s = _values(), _summary()
        for outcome in ci.FOCUSED_OUTCOMES:
            b = d[d["outcome"] == outcome]
            pub = s[s["outcome"] == outcome].iloc[0]
            x = b.loc[b["group"] == ci.GROUP_COASTAL, "value"].to_numpy(float)
            y = b.loc[b["group"] == ci.GROUP_INLAND, "value"].to_numpy(float)
            assert np.isclose(np.median(x) - np.median(y),
                              pub["diff_state_median_coastal_minus_inland"],
                              rtol=1e-12)

    @_needs_artefacts
    def test_9_mwu_rank_biserial_and_holm_reconstruct(self):
        """Uses the production helper, not a second copy of the formulas."""
        d, s = _values(), _summary()
        praw = {}
        for outcome in ci.FOCUSED_OUTCOMES:
            b = d[d["outcome"] == outcome]
            pub = s[s["outcome"] == outcome].iloc[0]
            x = b.loc[b["group"] == ci.GROUP_COASTAL, "value"].to_numpy(float)
            y = b.loc[b["group"] == ci.GROUP_INLAND, "value"].to_numpy(float)
            t = ci._mwu_with_effect(x, y)
            praw[outcome] = t["mwu_p_raw"]
            assert np.isclose(t["mwu_U"], pub["mwu_U"], rtol=1e-12)
            assert np.isclose(t["mwu_p_raw"], pub["mwu_p_raw"], rtol=1e-12)
            assert np.isclose(t["rank_biserial_r"], pub["rank_biserial_r"],
                              rtol=1e-12)
        holm = ci._ind_holm_pvalues(praw)
        assert set(holm) == set(ci.FOCUSED_OUTCOMES), "the Holm family is three"
        for outcome in ci.FOCUSED_OUTCOMES:
            pub = s[s["outcome"] == outcome].iloc[0]
            assert np.isclose(holm[outcome], pub["mwu_p_holm"], rtol=1e-12)

    @_needs_artefacts
    def test_9b_the_rank_biserial_sign_convention_is_unchanged(self):
        """D-E38: positive r means coastal-exposure states tend to be LOWER."""
        d, s = _values(), _summary()
        for outcome in ci.FOCUSED_OUTCOMES:
            b = d[d["outcome"] == outcome]
            pub = s[s["outcome"] == outcome].iloc[0]
            x = b.loc[b["group"] == ci.GROUP_COASTAL, "value"].to_numpy(float)
            y = b.loc[b["group"] == ci.GROUP_INLAND, "value"].to_numpy(float)
            if float(pub["rank_biserial_r"]) > 0:
                assert np.median(x) < np.median(y), (
                    f"{outcome}: r > 0 must read as coastal LOWER (D-E38)")
            elif float(pub["rank_biserial_r"]) < 0:
                assert np.median(x) > np.median(y), (
                    f"{outcome}: r < 0 must read as coastal HIGHER (D-E38)")

    @_needs_artefacts
    def test_10_rows_are_in_the_documented_canonical_order(self):
        """Outcome in FOCUSED_OUTCOMES order, then state_abbr alphabetically."""
        d = _values()
        expected = (d.assign(_o=pd.Categorical(d["outcome"],
                                               categories=list(ci.FOCUSED_OUTCOMES),
                                               ordered=True))
                     .sort_values(["_o", "state_abbr"], kind="mergesort")
                     .drop(columns="_o")
                     .reset_index(drop=True))
        pd.testing.assert_frame_equal(d, expected)
        # and the outcome blocks are contiguous in family order, not interleaved
        assert list(d["outcome"].drop_duplicates()) == list(ci.FOCUSED_OUTCOMES)

    @_needs_artefacts
    def test_the_manifest_claims_the_new_artefact(self):
        """D-E11: a manifest may claim only what its own run wrote."""
        path = os.path.join(_SQ3_RESULT_DIR, "sq3_coastal_inland_manifest.json")
        if not os.path.exists(path):
            pytest.skip("manifest absent")
        import json
        outputs = json.load(open(path, encoding="utf-8"))["outputs"]
        assert any(o.endswith(ci.STATE_INDICATOR_VALUES_FILENAME) for o in outputs), (
            "the stage wrote the state-value artefact but the manifest does not "
            "record it")
