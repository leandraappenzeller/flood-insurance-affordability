"""
tests/test_sq4_equity.py — Unit tests for src/12_SQ4_equity.py (Section 1.3
log-linear OLS simplification, 2026-07-23).

Covers (simplification brief §17):
  - fractional policy counts are NOT rounded in the primary outcome
  - zero-policy tracts remain in the model sample
  - log1p is applied exactly once (validator catches a double transform)
  - low income is the reference category; interactions constructed correctly
  - county-clustered covariance is used (cluster SE != HC1 SE on clustered data)
  - p25/p75 are COMMON across groups; % transformation uses exp(delta) - 1
  - no Poisson/NB estimation or model-family selection in the primary script
  - the primary console report uses no 'count model' / 'Poisson vs NB2'
    wording; no truncated metric labels

The income-specific FIAR threshold analysis (former Section 2) and its
provenance validator were removed on 2026-07-24, so the threshold tests were
deleted with them.

Data-dependent checks (validate_policy_count_sample's panel-total query, the
full-report regression comparisons) are exercised by the pipeline runs, not
here — these tests are synthetic-only and never read data/processed/*.
"""

from __future__ import annotations

import contextlib
import importlib.util
import io
import os

import numpy as np
import pandas as pd
import pytest

_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
_spec = importlib.util.spec_from_file_location(
    "sq4_equity", os.path.join(_SRC, "12_SQ4_equity.py"))
assert _spec is not None and _spec.loader is not None
eq = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(eq)

with open(os.path.join(_SRC, "12_SQ4_equity.py"), encoding="utf-8") as _f:
    _SOURCE = _f.read()


# =============================================================
# Synthetic fixtures
# =============================================================

def _make_universe(n: int = 900, seed: int = 5) -> pd.DataFrame:
    """Synthetic analysis universe with the columns prepare_policy_count_sample
    needs: 30 counties across 3 states, fractional counts on every third tract,
    zeros on every fifth."""
    rng = np.random.default_rng(seed)
    states = np.array(["01", "12", "48"])[np.arange(n) % 3]
    county = np.char.add(states, np.char.zfill(
        ((np.arange(n) // 3) % 10 * 2 + 1).astype(str), 3))
    fips = np.char.add(county, np.char.zfill((np.arange(n) + 1).astype(str), 6))
    pol = rng.gamma(2.0, 20.0, n)
    pol[::5] = 0.0                       # genuine zero-policy tracts
    pol[1::3] = np.round(pol[1::3]) + 0.4   # fractional crosswalk-adjusted counts
    du = pd.DataFrame({
        "fips": fips, "state_fips": states,
        "income_group": np.array(["low", "medium", "high"])[np.arange(n) % 3],
        "nri_missing": 0.0,
        "owner_occupied": rng.uniform(50, 2000, n),
        "n_policies_y1": pol,
        "flood_eal_raw": rng.gamma(2.0, 3e5, n),
        "owner_share": rng.uniform(0.2, 0.9, n),
        "mortgage_share": rng.uniform(0.3, 0.9, n),
        "log_pop": np.log1p(rng.uniform(500, 8000, n)),
    })
    du["flood_eal"] = np.log1p(du["flood_eal_raw"])
    return du


def _fit_synthetic():
    du = _make_universe()
    cs, excl = eq.prepare_policy_count_sample(du)
    sd = pd.get_dummies(cs["state_fips"], prefix="state", drop_first=True)
    fit = eq.fit_policy_count_ols(cs, eq.COUNT_HEADLINE_SPEC, sd)
    return du, cs, excl, sd, fit


# =============================================================
# Sample construction — fractional, zeros, log1p-once
# =============================================================

class TestSample:
    def test_fractional_counts_not_rounded(self):
        du = _make_universe()
        cs, excl = eq.prepare_policy_count_sample(du)
        frac = cs[cs["n_noninteger_source"]]
        assert len(frac) > 0 and excl["n_fractional"] == len(frac)
        # primary outcome comes from the UNROUNDED value
        assert np.allclose(cs["log1p_policies"],
                           np.log1p(cs["n_policies_y1"].astype(float)))
        assert not np.allclose(cs["log1p_policies"],
                               np.log1p(cs["n_policies_count"].astype(float)))

    def test_zero_policy_tracts_retained(self):
        du = _make_universe()
        cs, excl = eq.prepare_policy_count_sample(du)
        assert excl["n_zero"] > 0
        assert (cs["n_policies_y1"] == 0).sum() == excl["n_zero"]
        assert len(cs) == len(du)          # no exclusions in this clean fixture

    def test_log1p_applied_exactly_once(self):
        # a double transform must be caught by the outcome check
        du = _make_universe()
        cs, _ = eq.prepare_policy_count_sample(du)
        bad = cs.copy()
        bad["log1p_policies"] = np.log1p(bad["log1p_policies"])
        with pytest.raises(ValueError, match="log1p"):
            # only the outcome checks run before the failure
            eq.validate_policy_count_sample(bad, du)

    def test_attrition_accounted(self):
        du = _make_universe()
        du.loc[du.index[:10], "income_group"] = "unknown"
        du.loc[du.index[10:15], "nri_missing"] = 1.0
        du.loc[du.index[15:18], "owner_occupied"] = np.nan
        cs, excl = eq.prepare_policy_count_sample(du)
        assert excl["excl_income_unknown"] == 10
        assert excl["excl_nri_missing"] == 5
        assert excl["excl_owner_occ_missing"] == 3
        assert excl["final"] == len(du) - 18 == len(cs)


# =============================================================
# Design — reference group, interactions, flood definition
# =============================================================

class TestDesign:
    def test_low_income_is_reference(self):
        _, cs, _, sd, _ = _fit_synthetic()
        _, names = eq.build_policy_count_design(cs, eq.COUNT_HEADLINE_SPEC, sd)
        assert "inc_medium" in names and "inc_high" in names
        assert "inc_low" not in names          # absorbed by the intercept
        assert names[0] == "const"

    def test_interactions_constructed_correctly(self):
        _, cs, _, sd, _ = _fit_synthetic()
        X, names = eq.build_policy_count_design(cs, eq.COUNT_HEADLINE_SPEC, sd)
        fl = cs["flood_eal"].to_numpy(float)
        med = (cs["income_group"] == "medium").to_numpy(float)
        hig = (cs["income_group"] == "high").to_numpy(float)
        assert np.allclose(X[:, names.index("flood_x_medium")], fl * med)
        assert np.allclose(X[:, names.index("flood_x_high")], fl * hig)

    def test_flood_is_cfld_plus_ifld_only(self):
        # the SQL only ever sums CFLD_EALT + IFLD_EALT; guard the source text
        assert "CFLD_EALT, 0) + COALESCE(IFLD_EALT, 0)" in _SOURCE
        assert "TSUN" not in _SOURCE           # no tsunami EAL anywhere


# =============================================================
# Estimation — cluster covariance, effects, joint test
# =============================================================

class TestEstimation:
    def test_cluster_covariance_used(self):
        _, cs, _, sd, fit = _fit_synthetic()
        assert fit["G"] == cs["county_fips"].nunique()
        # HC1 (no cluster) must give different SEs on clustered data
        X, names = eq.build_policy_count_design(cs, eq.COUNT_HEADLINE_SPEC, sd)
        y = cs["log1p_policies"].to_numpy(float)
        hc1 = eq.ols(y, X, names, cluster=None)
        cl = fit["tidy"]
        assert not np.allclose(hc1["se"].to_numpy(), cl["se"].to_numpy())

    def test_common_p25_p75_and_pct_transform(self):
        _, cs, _, _, fit = _fit_synthetic()
        ef = eq.compute_income_effects(fit, cs)
        assert ef["flood_eal_p25"].nunique() == 1     # identical for all groups
        assert ef["flood_eal_p75"].nunique() == 1
        assert np.isclose(float(ef["flood_eal_p25"].iloc[0]),
                          float(cs["flood_eal_raw"].quantile(0.25)))
        # % difference in 1 + policies = 100 * (exp(delta) - 1), CI transformed
        assert np.allclose(ef["pct_diff_1plus"],
                           100.0 * np.expm1(ef["delta_log1p"]))
        assert np.allclose(ef["pct_ci_lo"], 100.0 * np.expm1(ef["ci_lo_log1p"]))

    def test_effects_support_check(self):
        _, cs, _, _, fit = _fit_synthetic()
        # squeeze one group's flood support below the common p25 -> must raise
        bad = cs.copy()
        m = bad["income_group"] == "high"
        bad.loc[m, "flood_eal_raw"] = bad["flood_eal_raw"].quantile(0.99)
        with pytest.raises(ValueError, match="outside the observed range"):
            eq.compute_income_effects(fit, bad)

    def test_joint_test_fields(self):
        _, _, _, _, fit = _fit_synthetic()
        jt = eq.compute_interaction_test(fit)
        assert jt["df"] == 2 and jt["df2"] == fit["G"] - 1
        assert 0.0 <= jt["p"] <= 1.0
        assert jt["model"] == "log_ols"


# =============================================================
# No count-model machinery in the primary script
# =============================================================

class TestNoCountFamilies:
    def test_no_statsmodels_import(self):
        assert "import statsmodels" not in _SOURCE

    def test_no_family_estimation_or_selection(self):
        for banned in ("NegativeBinomial(", "families.Poisson",
                       "select_count_model_family(", "pearson_dispersion",
                       "loglike_method"):
            assert banned not in _SOURCE, banned

    def test_console_wording(self):
        """The printed Section 1.3 must use the approved terminology and never
        the count-model / Poisson-vs-NB2 vocabulary."""
        dist = pd.DataFrame([{"group": "all", "n_tracts": 900, "n_zero": 180,
                              "share_zero": 0.2, "mean": 40.0, "variance": 900.0,
                              "p25": 4, "p50": 12, "p75": 40, "p90": 90,
                              "p95": 140, "p99": 400, "max": 900.0}]
                            ).set_index("group").reset_index()
        effects = pd.DataFrame([
            {"income_group": g, "flood_eal_p25": 3.5e5, "flood_eal_p75": 9.8e5,
             "delta_log1p": d, "se": 0.05, "ci_lo_log1p": d - 0.1,
             "ci_hi_log1p": d + 0.1, "p": 0.001,
             "pct_diff_1plus": 100 * np.expm1(d),
             "pct_ci_lo": 100 * np.expm1(d - 0.1),
             "pct_ci_hi": 100 * np.expm1(d + 0.1),
             "n": 900, "n_counties": 30, "model_spec": "x"}
            for g, d in (("low", 0.7), ("medium", 0.55), ("high", 0.5))])
        res = {"distribution": dist, "effects": effects,
               "fit": {"G": 30, "n": 900, "r2": 0.8},
               "joint": {"wald_chi2": 16.0, "df": 2, "F": 8.0, "df2": 29,
                         "p": 0.001, "model": "log_ols"},
               "checks": {"n_tracts": 900, "n_zero": 180, "share_zero": 0.2,
                          "n_tracts_fractional": 300}}
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            eq.print_policy_count_section(res, "summary")
        text = buf.getvalue()
        assert "log-linear OLS model of tract-level policy counts" in text
        assert "crosswalk-adjusted number of observed NFIP policies" in text
        assert "percentage difference in 1 + the crosswalk-adjusted" in text
        for stale in ("Poisson", "NB2 (negative binomial)", "count model",
                      "IRR", "selected:"):
            assert stale not in text, stale


# =============================================================
# Console labels (§13) — never truncated
# =============================================================

class TestLabels:
    def test_comparison_table_labels_not_truncated(self):
        rows = []
        needed = list(dict.fromkeys(
            eq._COMPARISON_ROWS_SUMMARY + eq._COMPARISON_ROWS_FULL))
        for g in eq.INCOME_GROUPS:
            for m in needed:
                rows.append({"income_group": g, "metric": m, "n_tracts": 100,
                             "share_tracts_with_any_nfip_policy": 0.8,
                             "share_tracts_with_any_nfip_policy_top_flood": 0.9,
                             "unit": "pp" if m == "contents_takeup" else "$",
                             "median": 1000.0})
        groups = pd.DataFrame(rows)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            eq._print_group_comparison_table(groups, "full")
        text = buf.getvalue()
        assert "Median combined deductible ($, tract total)" in text
        assert "Median policies per 1,000 owner-occ. households" in text
        # the old truncated forms must be gone
        assert "($, tract total\n" not in text
        assert "owner-occ. house\n" not in text
