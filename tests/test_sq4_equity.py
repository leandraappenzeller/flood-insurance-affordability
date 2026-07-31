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


# =============================================================
# RUN MODE — smoke vs final (M-0; author decisions D1c / D2a / D3b)
# =============================================================

class TestResolveRunPaths:
    """Path resolution is a pure function, so the layout can be asserted without
    running the pipeline — which is the point: a wiring proof that had to execute
    the analysis to check where it writes would be checking after the fact."""

    _KEYS = ("prim_dir", "rob_dir", "tab_dir", "log_dir", "proc_out_dir",
             "equity_manifest", "robustness_manifest")

    def test_final_resolves_to_todays_paths(self) -> None:
        p = eq.resolve_run_paths("final", "/repo")
        assert p["prim_dir"] == os.path.join("/repo", "output", "tables", "sq4", "primary")
        assert p["rob_dir"] == os.path.join("/repo", "output", "tables", "sq4", "robustness")
        assert p["tab_dir"] == os.path.join("/repo", "output", "tables")
        assert p["log_dir"] == os.path.join("/repo", "output", "logs")
        assert p["proc_out_dir"] == os.path.join("/repo", "data", "processed")
        assert p["equity_manifest"] == os.path.join(
            "/repo", "output", "tables", "sq4", "sq4_equity_manifest.json")

    def test_final_matches_the_module_constants_it_replaces(self) -> None:
        """Final mode must be byte-path-identical to what the module used before."""
        p = eq.resolve_run_paths("final", eq.BASE_DIR)
        assert p["prim_dir"] == eq.PRIM_DIR
        assert p["tab_dir"] == eq.TAB_DIR
        assert p["log_dir"] == eq.LOG_DIR
        assert p["equity_manifest"] == os.path.join(eq.BASE_DIR, eq.OUT_MANIFEST)

    def test_every_smoke_path_lies_under_the_smoke_root(self) -> None:
        root = os.path.join("/repo", eq.SMOKE_SUBDIR)
        p = eq.resolve_run_paths("smoke", "/repo")
        for key in self._KEYS:
            assert p[key].startswith(root), f"{key} escaped the smoke root: {p[key]}"

    def test_smoke_root_is_under_data_so_it_is_gitignored(self) -> None:
        """data/* is gitignored; that is what makes 'no tracked file can move'
        a mechanical property rather than a promise."""
        assert eq.SMOKE_SUBDIR.replace(os.sep, "/").startswith("data/")

    def test_smoke_mirrors_the_project_relative_path(self) -> None:
        p_final = eq.resolve_run_paths("final", "/repo")
        p_smoke = eq.resolve_run_paths("smoke", "/repo")
        root = os.path.join("/repo", eq.SMOKE_SUBDIR)
        for key in self._KEYS:
            rel = os.path.relpath(p_final[key], "/repo")
            assert p_smoke[key] == os.path.join(root, rel)

    def test_smoke_and_final_share_no_path(self) -> None:
        f = eq.resolve_run_paths("final", "/repo")
        s = eq.resolve_run_paths("smoke", "/repo")
        assert set(f.values()).isdisjoint(set(s.values()))

    def test_unknown_run_mode_raises(self) -> None:
        with pytest.raises(ValueError, match="run_mode must be one of"):
            eq.resolve_run_paths("dry-run", "/repo")


class TestApplySmokeMask:
    """The masking hook (D1c). Wired at M-0, first used by H7a at M-2."""

    def _frame(self) -> pd.DataFrame:
        return pd.DataFrame({"hbs": [0.21], "implied": [0.13], "delta": [0.08],
                             "p_one_sided": [0.004], "label": ["H7a"]})

    def test_final_is_the_identity_on_values(self) -> None:
        out = eq.apply_smoke_mask(self._frame(), ["hbs", "delta", "p_one_sided"], "final")
        assert out["hbs"].iloc[0] == pytest.approx(0.21)
        assert out["delta"].iloc[0] == pytest.approx(0.08)
        assert out["p_one_sided"].iloc[0] == pytest.approx(0.004)
        assert bool(out[eq.SMOKE_MASK_FLAG].iloc[0]) is False

    def test_smoke_masks_every_named_column(self) -> None:
        out = eq.apply_smoke_mask(self._frame(), ["hbs", "delta", "p_one_sided"], "smoke")
        for col in ("hbs", "delta", "p_one_sided"):
            assert np.isnan(out[col].iloc[0]), f"{col} was not masked"
        assert bool(out[eq.SMOKE_MASK_FLAG].iloc[0]) is True

    def test_smoke_leaves_unnamed_columns_alone(self) -> None:
        out = eq.apply_smoke_mask(self._frame(), ["hbs"], "smoke")
        assert out["implied"].iloc[0] == pytest.approx(0.13)   # not designated
        assert out["label"].iloc[0] == "H7a"

    def test_flag_is_stamped_on_the_artefact_not_only_the_console(self) -> None:
        """A masked artefact must be self-describing: a reader holding only the
        CSV can tell the confirmatory values were withheld."""
        out = eq.apply_smoke_mask(self._frame(), ["hbs"], "smoke")
        assert eq.SMOKE_MASK_FLAG in out.columns

    def test_dict_payloads_are_masked_too(self) -> None:
        smoke = eq.apply_smoke_mask({"delta": 0.08, "n": 26280}, ["delta"], "smoke")
        assert np.isnan(smoke["delta"]) and smoke["n"] == 26280
        assert smoke[eq.SMOKE_MASK_FLAG] is True
        final = eq.apply_smoke_mask({"delta": 0.08, "n": 26280}, ["delta"], "final")
        assert final["delta"] == pytest.approx(0.08)
        assert final[eq.SMOKE_MASK_FLAG] is False

    def test_missing_column_is_not_an_error(self) -> None:
        out = eq.apply_smoke_mask(self._frame(), ["not_present"], "smoke")
        assert bool(out[eq.SMOKE_MASK_FLAG].iloc[0]) is True

    def test_unknown_run_mode_raises(self) -> None:
        with pytest.raises(ValueError, match="run_mode must be one of"):
            eq.apply_smoke_mask(self._frame(), ["hbs"], "dry-run")


class TestRunModeCli:
    """argparse contract: --mode exists, final is the default, smoke is accepted,
    and it does not collide with the REPORT_MODE concept."""

    def _parser(self):
        import argparse
        p = argparse.ArgumentParser()
        p.add_argument("--mode", choices=list(eq._VALID_RUN_MODES), default="final")
        return p

    def test_default_is_final(self) -> None:
        assert self._parser().parse_args([]).mode == "final"

    def test_smoke_is_accepted(self) -> None:
        assert self._parser().parse_args(["--mode", "smoke"]).mode == "smoke"

    def test_report_mode_values_are_not_run_modes(self) -> None:
        """The two 'mode' concepts stay disjoint: a verbosity value must not be a
        legal run mode, so a mixed-up flag fails loudly instead of silently
        selecting the wrong one."""
        assert set(eq._VALID_MODES).isdisjoint(set(eq._VALID_RUN_MODES))
        with pytest.raises(SystemExit):
            self._parser().parse_args(["--mode", "debug"])

    def test_main_accepts_run_mode_without_disturbing_report_mode(self) -> None:
        import inspect
        sig = inspect.signature(eq.main)
        assert sig.parameters["run_mode"].default == "final"
        assert sig.parameters["mode"].default == eq.REPORT_MODE
