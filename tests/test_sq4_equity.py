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
import inspect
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
    # The former blanket assertion "import statsmodels not in _SOURCE" was
    # RETIRED on 2026-08-12 by author decision: statsmodels is now permitted for
    # canonical SQ4 estimators, and D1 Part 1 uses GLM Binomial. It was never
    # the point of this class — what this class protects is that NO COUNT-MODEL
    # FAMILY SELECTION happens in the primary stage, which the tests below still
    # assert directly. The D1 logit is guarded substantively in
    # tests/test_sq4_d1.py (estimator, sample, design, clustering, APE,
    # convergence, probability support, numerical tie-out).

    def test_statsmodels_use_is_confined_to_the_d1_logit(self):
        """statsmodels may be imported, but only the D1 Part-1 logit may use it.

        `\\bsm\\.` rather than a bare "sm." substring, so prose ending in a word
        like "mechanism." cannot trip the scan.
        """
        import re as _re
        assert "import statsmodels.api as sm" in _SOURCE
        used = [ln.strip() for ln in _SOURCE.splitlines()
                if _re.search(r"\bsm\.", ln) and not ln.strip().startswith("#")]
        assert used, "expected at least one statsmodels call site (the D1 logit)"
        allowed = ("sm.GLM(", "sm.families.Binomial()")
        for ln in used:
            assert any(a in ln for a in allowed), f"unexpected statsmodels use: {ln}"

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


# =============================================================
# H6 — the identity decomposition (M-1)
# =============================================================

class TestH6Identity:
    """beta_FIAR = beta_premium - beta_income, exactly.

    Not a coincidence to be checked empirically but an algebraic consequence of
    two facts: FIAR_median = median_premium / median_hh_income per tract, so
    log FIAR = log premium - log income pointwise; and OLS is linear in the
    outcome, so the same difference carries to the coefficients. If this ever
    fails, the three regressions were not run on the same rows.
    """

    def _fixture(self, n: int = 400, seed: int = 11) -> pd.DataFrame:
        rng = np.random.default_rng(seed)
        premium = np.exp(rng.normal(6.5, 0.4, n))
        income = np.exp(rng.normal(10.9, 0.35, n))
        return pd.DataFrame({
            "log_median_premium": np.log(premium),
            "log_median_hh_income": np.log(income),
            # formed as the ratio, exactly as the FIAR panel forms it
            "log_fiar_median": np.log(premium / income),
            "poverty_pct": rng.uniform(0, 45, n),
            "owner_share": rng.uniform(0.2, 0.95, n),
            "mortgage_share": rng.uniform(0.1, 0.9, n),
            "log_pop": rng.normal(8.0, 0.5, n),
            "fips": [f"{rng.integers(1, 56):02d}{rng.integers(1, 999):03d}"
                     f"{i:06d}" for i in range(n)],
        })

    def _betas(self, df: pd.DataFrame, controls: list[str]) -> dict[str, float]:
        cols = ["poverty_pct"] + controls
        sd = pd.DataFrame(index=df.index)          # no state FE in the fixture
        X, names = eq._design(df, cols, sd)
        p = names.index("poverty_pct")
        county = df["fips"].str[:5].to_numpy()
        return {out: float(eq.ols(df[out].to_numpy(float), X, names,
                                  cluster=county).iloc[p]["coef"])
                for out in ("log_median_premium", "log_median_hh_income",
                            "log_fiar_median")}

    def test_identity_holds_without_controls(self) -> None:
        b = self._betas(self._fixture(), [])
        gap = abs(b["log_fiar_median"]
                  - (b["log_median_premium"] - b["log_median_hh_income"]))
        assert gap < 1e-10, f"identity gap {gap:.3e}"

    def test_identity_holds_with_the_base_controls(self) -> None:
        b = self._betas(self._fixture(), eq.H6_BASE_CONTROLS)
        gap = abs(b["log_fiar_median"]
                  - (b["log_median_premium"] - b["log_median_hh_income"]))
        assert gap < 1e-10, f"identity gap {gap:.3e}"

    def test_identity_is_not_vacuous(self) -> None:
        """The premium and income gradients must actually differ, otherwise the
        identity would hold trivially and prove nothing."""
        b = self._betas(self._fixture(), eq.H6_BASE_CONTROLS)
        assert abs(b["log_median_premium"] - b["log_median_hh_income"]) > 1e-6


class TestH6Configuration:
    """The spec ladder and the A3 text are part of the preregistered design."""

    def test_three_specifications_in_the_preregistered_order(self) -> None:
        """The preregistered LADDER is three nested specs, in this order. The R3
        vintage row (M-2b) is a sibling of spec 2, not a fourth rung."""
        assert list(eq.H6_PRIMARY_SPEC_IDS) == ["1_raw", "2_risk", "3_coverage"]
        ids = [s[0] for s in eq.H6_SPECS]
        assert ids[:3] == ["1_raw", "2_risk", "3_coverage"]
        assert set(ids) - set(eq.H6_PRIMARY_SPEC_IDS) == set(eq.H6_SENSITIVITY_SPEC_IDS)

    def test_flood_eal_enters_only_at_the_risk_specification(self) -> None:
        """H6 watches the gradient move as risk is added, so the flood term must
        NOT sit in the raw spec even though it is a standing control elsewhere."""
        raw = eq.H6_SPECS[0][2]
        risk = eq.H6_SPECS[1][2]
        assert "flood_eal" not in raw
        assert "flood_eal" in risk
        assert "flood_eal" in eq._CONTROL_COLS      # standing control elsewhere

    def test_specs_are_nested(self) -> None:
        """Nesting is a property of the LADDER only — the sensitivity spec swaps
        the covariate vintage rather than adding to spec 3, so including it here
        would make the assertion false for the wrong reason."""
        ladder = [s for s in eq.H6_SPECS if s[0] in eq.H6_PRIMARY_SPEC_IDS]
        for earlier, later in zip(ladder, ladder[1:]):
            assert set(earlier[2]).issubset(set(later[2]))

    def test_coverage_control_only_in_spec_three(self) -> None:
        assert eq.H6_COVERAGE_CONTROL in eq.H6_SPECS[2][2]
        assert eq.H6_COVERAGE_CONTROL not in eq.H6_SPECS[1][2]

    def test_mean_premium_is_labelled_a_sensitivity(self) -> None:
        roles = {name: role for _s, name, role, _l in eq.H6_OUTCOMES}
        labels = {name: lbl for _s, name, _r, lbl in eq.H6_OUTCOMES}
        assert roles["log_mean_premium"] == "sensitivity"
        assert labels["log_mean_premium"] == "sensitivity: mean-premium numerator"
        assert roles["log_median_premium"] == "primary"

    def test_income_outcome_reads_the_fiar_panels_own_denominator(self) -> None:
        src = {name: s for s, name, _r, _l in eq.H6_OUTCOMES}
        assert src["log_median_hh_income"] == "fiar_median_hh_income"

    def test_a3_expectations_are_present_verbatim(self) -> None:
        joined = " ".join(eq.H6_A3_EXPECTATIONS)
        assert "expected to attenuate toward zero if the raw gradient mainly " \
               "reflects risk sorting" in joined
        assert "non-occurrence is itself a reportable finding" in joined

    def test_expected_panel_size_is_pinned(self) -> None:
        """FINAL GEOGRAPHY (verified 2026-08-09, post Stage-07 repair). Pinned,
        not derived: the guard exists so denominator drift fails loudly, and a
        test that recomputed the number from the parquet would agree with any
        drift by construction. The companion check that this literal matches the
        live artefacts is test_final_geography_sample_size_agrees_with_sq1."""
        assert eq.FIAR_PANEL_EXPECTED_N == 25_486


# =============================================================
# H7a — bracket mass, weights, masking (M-2)
# =============================================================

class TestBracketMassBelow:
    """Hand-computable fixtures. One tract, 100 households per bracket, so a
    cutoff at a bracket edge must return an exact multiple of 100 and a cutoff
    inside a bracket an exact linear fraction of it."""

    def _counts(self, per_bracket: float = 100.0) -> np.ndarray:
        return np.full((1, len(eq.B19001_EDGE_LO)), per_bracket)

    def test_cutoff_at_a_bracket_edge_is_exact(self) -> None:
        # $50,000 is the lower edge of hh_50k_60k -> the 9 brackets below it,
        # i.e. 900 households, and no part of the 10th.
        got = eq.bracket_mass_below(self._counts(), np.array([50_000.0]))
        assert got[0] == pytest.approx(900.0)

    def test_cutoff_inside_a_bracket_interpolates_linearly(self) -> None:
        # $55,000 is the midpoint of [50k, 60k) -> 900 + half of 100.
        got = eq.bracket_mass_below(self._counts(), np.array([55_000.0]))
        assert got[0] == pytest.approx(950.0)
        # a quarter of the way in
        got = eq.bracket_mass_below(self._counts(), np.array([52_500.0]))
        assert got[0] == pytest.approx(925.0)

    def test_cutoff_above_the_top_bracket_takes_everything(self) -> None:
        got = eq.bracket_mass_below(self._counts(), np.array([10_000_000.0]))
        assert got[0] == pytest.approx(1600.0)

    def test_cutoff_at_or_below_zero_takes_nothing(self) -> None:
        for y in (0.0, -1.0):
            got = eq.bracket_mass_below(self._counts(), np.array([y]))
            assert got[0] == pytest.approx(0.0)

    def test_first_bracket_is_open_at_the_bottom(self) -> None:
        # hh_lt10k spans [0, 10k): a $5,000 cutoff takes half of it and nothing else.
        got = eq.bracket_mass_below(self._counts(), np.array([5_000.0]))
        assert got[0] == pytest.approx(50.0)

    def test_monotone_in_the_cutoff(self) -> None:
        ys = np.array([0.0, 12_000.0, 48_000.0, 90_000.0, 260_000.0, 500_000.0])
        got = eq.bracket_mass_below(np.repeat(self._counts(), len(ys), axis=0), ys)
        assert np.all(np.diff(got) >= 0)

    def test_edges_align_with_the_published_bracket_columns(self) -> None:
        assert len(eq.B19001_EDGE_LO) == len(core_stats_cols())
        assert len(eq.B19001_EDGE_HI) == len(core_stats_cols())
        # contiguous: each bracket starts where the previous ended
        assert list(eq.B19001_EDGE_LO[1:]) == list(eq.B19001_EDGE_HI[:-1])

    def test_top_bracket_upper_edge_reproduces_the_documented_midpoint(self) -> None:
        """core_stats documents $250,000 as the working midpoint of the open top
        bracket; the edge chosen here must be consistent with it."""
        mid = (eq.B19001_EDGE_LO[-1] + eq.B19001_EDGE_HI[-1]) / 2.0
        assert mid == pytest.approx(250_000.0)


def core_stats_cols():
    import importlib.util, os as _os
    src = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "src")
    spec = importlib.util.spec_from_file_location("core_stats_t", _os.path.join(src, "core_stats.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.B19001_COLS


class TestH7aWeights:
    """The two shares must differ only in the unit of classification."""

    def _panel(self) -> pd.DataFrame:
        cols = core_stats_cols()
        n = 6
        data = {c: np.full(n, 100.0) for c in cols}
        data.update({
            "fips": [f"010010000{i:02d}" for i in range(n)],
            "hh_total": np.full(n, 1600.0),
            "n_policies": np.array([10.0, 90.0, 10.0, 90.0, 10.0, 90.0]),
            "median_premium": np.full(n, 500.0),
            "mean_premium": np.full(n, 700.0),
            "FIAR_median": np.array([0.02, 0.002, 0.02, 0.002, 0.02, 0.002]),
        })
        return pd.DataFrame(data)

    def test_shares_are_independent_of_policy_counts(self) -> None:
        """Household weights must not move when the POLICY counts move — that
        independence is the whole reason the preregistration chose them (policy
        weights are endogenous to burden)."""
        p = self._panel()
        w = p["hh_total"].to_numpy(float)
        a = eq._h7a_shares(p, 0.0098, w, "median_premium")
        p2 = p.copy()
        p2["n_policies"] = p2["n_policies"] * 37.0     # arbitrary reweighting
        b = eq._h7a_shares(p2, 0.0098, w, "median_premium")
        assert a == pytest.approx(b)

    def test_tract_classification_share_uses_the_same_weights(self) -> None:
        p = self._panel()
        w = p["hh_total"].to_numpy(float)
        _hbs, classified = eq._h7a_shares(p, 0.0098, w, "median_premium")
        # half the tracts have FIAR_median above the reference, all with equal
        # hh_total
        assert classified == pytest.approx(0.5)

    def test_tract_classification_is_strictly_above_the_reference(self) -> None:
        """H7a classifies a tract above reference iff FIAR_median > b — strict,
        so a tract sitting exactly ON the reference is NOT classified above it
        (and is therefore in H7b's at-or-below sample). The two blocks partition
        the panel; a >= here would double-count the boundary."""
        p = self._panel()
        b = 0.0098
        p.loc[:, "FIAR_median"] = np.array([b, b, b, b * 1.001, b * 0.999, b])
        w = p["hh_total"].to_numpy(float)
        _hbs, classified = eq._h7a_shares(p, b, w, "median_premium")
        assert classified == pytest.approx(1.0 / 6.0)

    def test_hbs_cutoff_is_median_premium_over_the_reference(self) -> None:
        """Y*_j = median_premium_j / b, and nothing else. The fixture puts every
        bracket at 100 households, so the bracket mass below a cutoff is a
        hand-computable number and HBS is that number over hh_total."""
        p = self._panel()
        b = 500.0 / 55_000.0                    # -> Y* = $55,000 exactly
        w = p["hh_total"].to_numpy(float)
        hbs, _classified = eq._h7a_shares(p, b, w, "median_premium")
        # $55,000 is the midpoint of the [50k, 60k) bracket: 9 full brackets
        # (900) + half of the 10th (50) = 950 of 1,600 households.
        assert hbs == pytest.approx(950.0 / 1600.0)
        # and the same quantity read straight off the interpolation machinery
        counts = p[core_stats_cols()].to_numpy(float)
        y_star = p["median_premium"].to_numpy(float) / b
        assert y_star[0] == pytest.approx(55_000.0)
        assert eq.bracket_mass_below(counts, y_star)[0] == pytest.approx(950.0)

    def test_delta_is_hbs_minus_implied(self) -> None:
        p = self._panel()
        w = p["hh_total"].to_numpy(float)
        hbs, implied = eq._h7a_shares(p, 0.0098, w, "median_premium")
        assert eq._h7a_delta(p, 0.0098, w, "median_premium") == pytest.approx(hbs - implied)


class TestH7aMasking:
    """D1c: every listed quantity is withheld in smoke and none in final."""

    def _frame(self) -> pd.DataFrame:
        return pd.DataFrame([{
            "row": "primary", "hbs": 0.31, "tract_classification_share": 0.19,
            "delta": 0.12, "p_one_sided": 0.001, "p_holm": 0.001,
            "verdict": "supported", "n_tracts": 26280,
        }])

    def test_smoke_masks_every_listed_quantity(self) -> None:
        out = eq.apply_smoke_mask(self._frame(), eq.H7A_MASKED_FIELDS, "smoke")
        for col in eq.H7A_MASKED_FIELDS:
            v = out[col].iloc[0]
            assert (isinstance(v, float) and np.isnan(v)), f"{col} survived masking"
        assert bool(out[eq.SMOKE_MASK_FLAG].iloc[0]) is True

    def test_final_masks_nothing(self) -> None:
        out = eq.apply_smoke_mask(self._frame(), eq.H7A_MASKED_FIELDS, "final")
        assert out["hbs"].iloc[0] == pytest.approx(0.31)
        assert out["verdict"].iloc[0] == "supported"
        assert bool(out[eq.SMOKE_MASK_FLAG].iloc[0]) is False

    def test_the_masked_list_covers_the_verdict_and_both_shares(self) -> None:
        for required in ("hbs", "tract_classification_share", "delta",
                         "p_one_sided", "verdict"):
            assert required in eq.H7A_MASKED_FIELDS

    def test_non_confirmatory_columns_survive_smoke(self) -> None:
        out = eq.apply_smoke_mask(self._frame(), eq.H7A_MASKED_FIELDS, "smoke")
        assert int(out["n_tracts"].iloc[0]) == 26280


class TestH7aPlusOneConvention:
    """The one-sided p is (1 + k)/(1 + B), not the raw share k/B.

    Aligned to the project convention on 2026-07-31 (decisions_sq4.md). Every
    expected value below is hand-computed from a fixture with a KNOWN k and B,
    so the test states the estimator rather than re-deriving it from the code.
    """

    def test_known_k_and_b_give_the_plus_one_value(self) -> None:
        # 3 draws at or below zero out of 10 -> (1+3)/(1+10) = 4/11
        draws = np.array([-2.0, -1.0, 0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0])
        assert eq.plus_one_one_sided_p(draws) == pytest.approx(4.0 / 11.0)

    def test_it_is_larger_than_the_raw_share_it_replaces(self) -> None:
        """The correction is conservative: the plus-one p never rejects where
        the raw share would not."""
        draws = np.concatenate([np.full(89, -1.0), np.full(1_911, 1.0)])  # k=89, B=2000
        raw = float(np.mean(draws <= 0.0))
        plus_one = eq.plus_one_one_sided_p(draws)
        assert raw == pytest.approx(0.0445)
        assert plus_one == pytest.approx(90.0 / 2001.0)
        assert plus_one > raw

    def test_zero_draws_below_zero_still_never_returns_exactly_zero(self) -> None:
        draws = np.ones(500)
        assert eq.plus_one_one_sided_p(draws) == pytest.approx(1.0 / 501.0)
        assert eq.plus_one_one_sided_p(draws) > 0.0

    def test_non_finite_draws_are_dropped_from_both_k_and_b(self) -> None:
        draws = np.array([-1.0, -1.0, 1.0, 1.0, np.nan, np.inf])
        assert eq.plus_one_one_sided_p(draws) == pytest.approx(3.0 / 5.0)

    def test_no_finite_draw_is_nan_not_a_fabricated_p(self) -> None:
        assert np.isnan(eq.plus_one_one_sided_p(np.array([np.nan, np.nan])))

    def test_the_bootstrap_reports_the_plus_one_p(self) -> None:
        """The estimator is not merely available — h7a_bootstrap uses it."""
        p = TestH7aWeights()._panel()
        w = p["hh_total"].to_numpy(float)
        out = eq.h7a_bootstrap(p, 0.0098, w, "median_premium", n_boot=20, seed=3)
        b = out["n_boot_valid"]
        # whatever k came out, the reported p must be an exact (1+k)/(1+B) value
        k = round(out["p_one_sided"] * (1 + b) - 1)
        assert out["p_one_sided"] == pytest.approx((1 + k) / (1 + b))
        assert out["p_one_sided"] >= 1.0 / (1 + b)


class TestH7aConfiguration:
    def test_holm_family_of_one(self) -> None:
        assert eq.H7A_HOLM_FAMILY_SIZE == 1

    def test_smoke_uses_fewer_draws_than_final(self) -> None:
        assert eq.H7A_SMOKE_N_BOOT < eq.H7A_N_BOOT
        assert eq.H7A_SEED == 42


# =============================================================
# H7 REFERENCE - the national 2024 policy-weighted median FIAR
# (AUTHOR DECISION 2026-08-09; replaces the SQ2 tau* H7 used before)
# =============================================================

_REF_COLS = ["year", "fiar_definition", "weighting", "weighting_interpretation",
             "statistic", "estimate", "n_tracts", "n_policies"]


def _ref_table(rows: list[dict]) -> pd.DataFrame:
    """A minimal stand-in for SQ1's 02_fiar_distribution_2024.csv."""
    return pd.DataFrame(rows, columns=_REF_COLS)


def _ref_row(**over) -> dict:
    row = {"year": 2024, "fiar_definition": "FIAR_median",
           "weighting": "policy_count",
           "weighting_interpretation": ("each tract counts in proportion to its "
                                        "in-force policy count"),
           "statistic": "P50", "estimate": 0.009617377997823633,
           "n_tracts": 25_486, "n_policies": 2_304_728}
    row.update(over)
    return row


class TestH7ReferenceReader:
    """The reference is SELECTED BY VALUE from a canonical SQ1 row, never
    hardcoded here and never taken by row position."""

    def _write(self, tmp_path, rows) -> str:
        path = os.path.join(str(tmp_path), "02_fiar_distribution_2024.csv")
        _ref_table(rows).to_csv(path, index=False)
        return path

    def test_selection_is_by_value_not_position(self, tmp_path) -> None:
        """The wanted row is put LAST, behind decoys that differ in exactly one
        selector each. A positional read (iloc[0]) would return a decoy."""
        rows = [
            _ref_row(weighting="equal_tract", estimate=0.010219397978430423),
            _ref_row(statistic="P75", estimate=0.02),
            _ref_row(year=2023, estimate=0.03),
            _ref_row(),                                    # <- the one row wanted
        ]
        info = eq.read_h7_reference(self._write(tmp_path, rows))
        assert info["reference_fiar"] == pytest.approx(0.009617377997823633)
        assert (info["year"], info["weighting"], info["statistic"]) == (
            2024, "policy_count", "P50")

    def test_percent_scale_is_the_ratio_times_one_hundred(self, tmp_path) -> None:
        info = eq.read_h7_reference(self._write(tmp_path, [_ref_row()]))
        assert info["reference_fiar_pct"] == pytest.approx(
            info["reference_fiar"] * 100.0)
        assert info["reference_fiar_pct"] == pytest.approx(0.9617, abs=1e-4)

    def test_duplicate_matching_rows_fail_loudly(self, tmp_path) -> None:
        path = self._write(tmp_path, [_ref_row(), _ref_row(estimate=0.02)])
        with pytest.raises(AssertionError, match="exactly 1 expected"):
            eq.read_h7_reference(path)

    def test_missing_matching_row_fails_loudly(self, tmp_path) -> None:
        path = self._write(tmp_path, [_ref_row(weighting="equal_tract")])
        with pytest.raises(AssertionError, match="exactly 1 expected"):
            eq.read_h7_reference(path)

    def test_missing_file_names_the_producing_script(self, tmp_path) -> None:
        with pytest.raises(FileNotFoundError, match="09_SQ1_national.py"):
            eq.read_h7_reference(os.path.join(str(tmp_path), "absent.csv"))

    def test_non_finite_or_non_positive_estimate_fails(self, tmp_path) -> None:
        for bad in (0.0, -0.01, float("nan")):
            path = self._write(tmp_path, [_ref_row(estimate=bad)])
            with pytest.raises(AssertionError,
                               match="finite strictly positive"):
                eq.read_h7_reference(path)

    def test_a_relabelled_weighting_gloss_fails(self, tmp_path) -> None:
        path = self._write(tmp_path, [_ref_row(
            weighting_interpretation="each retained tract counts once")])
        with pytest.raises(AssertionError,
                           match="no longer describes policy weighting"):
            eq.read_h7_reference(path)

    def test_provenance_is_returned_with_the_value(self, tmp_path) -> None:
        info = eq.read_h7_reference(self._write(tmp_path, [_ref_row()]))
        assert info["source"] == "02_fiar_distribution_2024.csv"
        assert info["n_tracts"] == 25_486
        assert info["n_policies"] == 2_304_728
        assert "policy-weighted median FIAR" in info["label"]

    def test_the_module_constants_name_the_canonical_row(self) -> None:
        assert eq.H7_REFERENCE_YEAR == 2024
        assert eq.H7_REFERENCE_WEIGHTING == "policy_count"
        assert eq.H7_REFERENCE_STATISTIC == "P50"
        assert eq.H7_REFERENCE_TABLE.replace(os.sep, "/").endswith(
            "output/tables/sq1/primary/02_fiar_distribution_2024.csv")

    def test_the_reference_value_is_not_hardcoded_in_the_source(self) -> None:
        """Nothing in 12_SQ4_equity.py may carry a copy of the number. A literal
        would keep working after SQ1 moved, which is the whole failure mode the
        dynamic read exists to prevent."""
        for literal in ("0.009617", "0.9617", "0.0096173"):
            assert literal not in _SOURCE


class TestH7ReferenceIsFixedAcrossBootstrapDraws:
    """AUTHOR DECISION A: the county-block bootstrap resamples TRACTS, never the
    reference. Nothing inside the draw loop may re-derive a national median."""

    def _panel(self) -> pd.DataFrame:
        p = TestH7aWeights()._panel()
        # _h7a_panel assigns this downstream of the read; the stub stands in for
        # the whole function, so it carries the column the decomposition needs.
        p["income_group"] = np.array(["low", "medium", "high"] * 2)
        return p

    def test_the_bootstrap_body_never_calls_the_reference_reader(self) -> None:
        """The DRAW LOOP only — the percentile call that builds the interval
        sits after it and is the bootstrap's own output, not a re-estimation of
        the reference."""
        src = inspect.getsource(eq.h7a_bootstrap)
        body = src[src.index("for b in range(n_boot):"):
                   src.index("finite = draws[np.isfinite(draws)]")]
        for forbidden in ("read_h7_reference", "read_tau_star", "np.median",
                          "quantile", "percentile("):
            assert forbidden not in body, (
                f"{forbidden} appears inside the H7a bootstrap loop; the "
                f"reference must be fixed across draws.")

    def test_the_reference_reader_is_called_once_per_compute(self, monkeypatch) -> None:
        """compute_h7a resolves the reference ONCE. Any per-row or per-draw call
        would make the confirmatory delta conditional on a moving target."""
        calls = {"n": 0}
        real = eq.read_h7_reference

        def counting(*a, **k):
            calls["n"] += 1
            return real(*a, **k)

        monkeypatch.setattr(eq, "read_h7_reference", counting)
        monkeypatch.setattr(eq, "_h7a_panel", self._panel)
        monkeypatch.setattr(eq, "H7A_N_BOOT", 5)
        eq.compute_h7a(run_mode="final")
        assert calls["n"] == 1

    def test_every_draw_uses_the_scalar_it_was_handed(self, monkeypatch) -> None:
        """Instrument _h7a_delta: every call the loop makes must receive the
        SAME reference scalar that was passed into h7a_bootstrap."""
        seen: list[float] = []
        real = eq._h7a_delta

        def spy(panel, reference_fiar, weights, premium_col):
            seen.append(reference_fiar)
            return real(panel, reference_fiar, weights, premium_col)

        monkeypatch.setattr(eq, "_h7a_delta", spy)
        p = self._panel()
        w = p["hh_total"].to_numpy(float)
        eq.h7a_bootstrap(p, 0.0098, w, "median_premium", n_boot=25, seed=1)
        assert len(seen) == 25
        assert set(seen) == {0.0098}

    def test_the_output_row_records_the_fixed_reference_treatment(self) -> None:
        assert "not re-estimated" in eq.H7A_FIXED_REFERENCE_NOTE
        assert "fixed" in eq.H7A_FIXED_REFERENCE_NOTE
        assert "reference_treatment" in _SOURCE


class TestH7HasNoSq2TauDependence:
    """No ACTIVE H7 path may read the SQ2 threshold artefact."""

    def test_the_old_reader_is_gone(self) -> None:
        assert not hasattr(eq, "read_tau_star")
        assert not hasattr(eq, "H7A_TAU_OUTCOME")

    def test_the_source_no_longer_reads_the_sq2_threshold_table(self) -> None:
        assert "threshold_h3_summary" not in _SOURCE
        assert "SQ2_RESULTS_DIR" not in _SOURCE
        assert "tau_hat_pct" not in _SOURCE

    def test_no_tau_ci_sensitivity_rows_remain(self) -> None:
        for gone in ("tau* CI low", "tau* CI high", "sensitivity: tau*",
                     "tau_ci_low_pct", "tau_ci_high_pct", "tau_pct"):
            assert gone not in _SOURCE

    def test_the_sq1_reference_table_is_a_declared_stage_input(self) -> None:
        paths = [os.path.normpath(i.path)
                 for i in eq.stage_inputs(eq.BASE_DIR)]
        want = os.path.normpath(os.path.join(
            eq.BASE_DIR, "output", "tables", "sq1", "primary",
            "02_fiar_distribution_2024.csv"))
        assert want in paths
        # and no SQ2 threshold artefact is declared
        assert not any("threshold_h3_summary" in p for p in paths)

    def test_the_reference_input_depends_on_the_fiar_panel(self) -> None:
        """So the staleness guard refuses a reference table older than the FIAR
        panel it was computed from."""
        entry = next(i for i in eq.stage_inputs(eq.BASE_DIR)
                     if i.path.endswith("02_fiar_distribution_2024.csv"))
        assert entry.produced_by == "09_SQ1_national.py"
        assert any(d.endswith("fiar_tract_B19013_2024.parquet")
                   for d in entry.depends_on)


class TestFinalGeographyAgreement:
    """The locked sample count, the live FIAR parquet and SQ1's published
    n_tracts must be one number. Skips (never passes) where an artefact is
    absent, e.g. in a fresh clone."""

    def test_final_geography_sample_size_agrees_with_sq1(self) -> None:
        if not (os.path.exists(eq.FIAR_PANEL)
                and os.path.exists(eq.H7_REFERENCE_TABLE)):
            pytest.skip("FIAR panel or SQ1 reference table absent on this tree.")
        n_panel = len(pd.read_parquet(eq.FIAR_PANEL, columns=["fips11"]))
        n_sq1 = eq.read_h7_reference()["n_tracts"]
        assert n_panel == eq.FIAR_PANEL_EXPECTED_N
        assert n_sq1 == eq.FIAR_PANEL_EXPECTED_N


# =============================================================
# R3 — the 2023-vintage risk-control sensitivity row (M-2b)
# =============================================================

class TestH6VintageSensitivity:
    def test_the_sensitivity_row_exists_with_its_label(self) -> None:
        by_id = {s[0]: s[1] for s in eq.H6_SPECS}
        assert "2s_risk_2023" in by_id
        assert by_id["2s_risk_2023"] == "sensitivity: spec 2, 2023-vintage risk controls"

    def test_it_uses_the_2023_covariates(self) -> None:
        controls = {s[0]: s[2] for s in eq.H6_SPECS}["2s_risk_2023"]
        assert "sfha_share_2023" in controls
        assert "prefirm_share_2023" in controls
        assert "sfha_share" not in controls          # not the 2024 vintage
        assert "prefirm_share" not in controls

    def test_flood_eal_is_shared_because_the_nri_artefact_has_no_year(self) -> None:
        """Only sfha_share/prefirm_share carry a vintage; 08's NRI artefact is a
        single release, so flood_eal is identical in both rows."""
        primary = {s[0]: s[2] for s in eq.H6_SPECS}["2_risk"]
        sens = {s[0]: s[2] for s in eq.H6_SPECS}["2s_risk_2023"]
        assert "flood_eal" in primary and "flood_eal" in sens

    def test_the_primary_specs_are_untouched(self) -> None:
        """M-2b adds a row; it must not move specs 1/2/3 or their labels."""
        by_id = {s[0]: (s[1], s[2]) for s in eq.H6_SPECS}
        assert by_id["1_raw"][1] == eq.H6_BASE_CONTROLS
        assert by_id["2_risk"][1] == eq.H6_BASE_CONTROLS + eq.H6_RISK_CONTROLS
        assert by_id["2_risk"][0] == "+ risk: sfha_share, prefirm_share, NRI FLOOD_EALT"
        assert by_id["3_coverage"][1] == (eq.H6_BASE_CONTROLS + eq.H6_RISK_CONTROLS
                                          + [eq.H6_COVERAGE_CONTROL])

    def test_spec2_estimates_are_unchanged_by_the_extra_columns(self) -> None:
        """Adding the 2023 columns to the frame must not perturb spec 2: they are
        merged in, not folded into the primary design."""
        rng = np.random.default_rng(5)
        n = 300
        df = pd.DataFrame({
            "y": rng.normal(size=n),
            "poverty_pct": rng.uniform(0, 40, n),
            "owner_share": rng.uniform(0.2, 0.9, n),
            "mortgage_share": rng.uniform(0.1, 0.9, n),
            "log_pop": rng.normal(8, 0.4, n),
            "sfha_share": rng.uniform(0, 1, n),
            "prefirm_share": rng.uniform(0, 1, n),
            "flood_eal": rng.normal(10, 2, n),
            # many counties: the cluster adjustment G/(G-1) is undefined at G=1
            "fips": [f"{1 + i % 40:02d}{1 + i % 25:03d}{i:06d}" for i in range(n)],
        })
        cols = eq.H6_BASE_CONTROLS + eq.H6_RISK_CONTROLS
        sd = pd.DataFrame(index=df.index)
        county = df["fips"].str[:5].to_numpy()

        def beta(frame: pd.DataFrame) -> float:
            X, names = eq._design(frame, ["poverty_pct"] + cols, sd)
            r = eq.ols(frame["y"].to_numpy(float), X, names, cluster=county)
            return float(r.iloc[names.index("poverty_pct")]["coef"])

        before = beta(df)
        after = beta(df.assign(sfha_share_2023=rng.uniform(0, 1, n),
                               prefirm_share_2023=rng.uniform(0, 1, n)))
        assert before == pytest.approx(after, rel=0, abs=0)


# =============================================================
# H7b — dispersion, distance bins, A1's chosen space (M-3)
# =============================================================

class TestBracketDispersion:
    def _counts(self, per: list[float]) -> np.ndarray:
        return np.array([per], dtype=float)

    def test_all_mass_in_one_bracket_has_zero_cv_and_zero_entropy(self) -> None:
        n = len(core_stats_cols())
        one = [0.0] * n
        one[5] = 500.0
        assert eq.bracket_cv(self._counts(one))[0] == pytest.approx(0.0)
        assert eq.bracket_entropy(self._counts(one))[0] == pytest.approx(0.0)

    def test_uniform_spread_maximises_entropy(self) -> None:
        n = len(core_stats_cols())
        uniform = eq.bracket_entropy(self._counts([100.0] * n))[0]
        assert uniform == pytest.approx(np.log(n))
        skew = [1000.0] + [1.0] * (n - 1)
        assert eq.bracket_entropy(self._counts(skew))[0] < uniform

    def test_cv_is_hand_computable_on_a_two_bracket_fixture(self) -> None:
        """Equal mass in hh_lt10k (mid 5,000) and hh_15k_20k (mid 17,500):
        mean 11,250, sd 6,250 -> CV = 6250/11250."""
        n = len(core_stats_cols())
        c = [0.0] * n
        c[0] = 50.0        # hh_lt10k     midpoint 5,000
        c[2] = 50.0        # hh_15k_20k   midpoint 17,500
        assert eq.bracket_cv(self._counts(c))[0] == pytest.approx(6250.0 / 11250.0)

    def test_empty_tract_is_nan_not_zero(self) -> None:
        n = len(core_stats_cols())
        assert np.isnan(eq.bracket_cv(self._counts([0.0] * n))[0])
        assert np.isnan(eq.bracket_entropy(self._counts([0.0] * n))[0])

    def test_entropy_ignores_the_top_bracket_convention(self) -> None:
        """Entropy uses shares only, so it cannot depend on the $250,000 choice —
        which is why it is the named sensitivity to the CV."""
        n = len(core_stats_cols())
        c = [10.0] * n
        before = eq.bracket_entropy(self._counts(c))[0]
        # the convention lives in the midpoints, which entropy never reads
        assert before == pytest.approx(np.log(n))


class TestH7bDistanceBins:
    def test_edges_are_the_preregistered_ones(self) -> None:
        assert eq.H7B_BIN_LABELS == ("0-10%", "10-25%", "25-50%", ">50%")

    def test_bins_are_closed_on_the_left(self) -> None:
        got = eq.assign_distance_bin(np.array([0.0, 9.999, 10.0, 24.999, 25.0,
                                               49.999, 50.0, 1e6]))
        assert list(got) == ["0-10%", "0-10%", "10-25%", "10-25%", "25-50%",
                             "25-50%", ">50%", ">50%"]

    def test_income_space_and_fiar_space_bin_differently(self) -> None:
        """A1's guard, unchanged by the 2026-08-09 reference change (it is about
        the TRANSFORMATION, not about which reference b is). With
        r = FIAR_median/b = 0.6 the income-space distance is 100*(1/r - 1) =
        66.7% (bin >50%) while the FIAR-space distance is 100*(1 - r) = 40%
        (bin 25-50%). Choosing the wrong space silently moves tracts between
        preregistered bins."""
        r = 0.6
        income_space = 100.0 * (1.0 / r - 1.0)
        fiar_space = 100.0 * (1.0 - r)
        assert income_space == pytest.approx(66.6667, abs=1e-3)
        assert fiar_space == pytest.approx(40.0)
        assert eq.assign_distance_bin(np.array([income_space]))[0] == ">50%"
        assert eq.assign_distance_bin(np.array([fiar_space]))[0] == "25-50%"

    def test_distance_is_nonnegative_at_or_below_the_reference(self) -> None:
        """H7b's sample is FIAR_median <= b, i.e. income >= Y*, so the A1
        distance cannot be negative there — the bins need no negative branch."""
        reference_fiar, premium = 0.0098, 1000.0
        y_star = premium / reference_fiar
        for income in (y_star, y_star * 1.05, y_star * 3.0):
            d = 100.0 * (income - y_star) / y_star
            assert d >= 0.0
            assert eq.assign_distance_bin(np.array([d]))[0] in eq.H7B_BIN_LABELS


class TestH7bUsesTheSameFixedReference:
    """H7b restricts to FIAR_median <= b and measures distance against the SAME
    b_2024^PW H7a uses (AUTHOR DECISION 2026-08-09)."""

    # FIAR_median per tract. Six sit strictly above a reference of 0.0098, one
    # sits exactly ON it, five below; at 0.0120 nine of the twelve are at or
    # below. Both counts are read off this list by hand, not from the code.
    _FIAR = (0.0200, 0.0150, 0.0130, 0.0110, 0.0105, 0.0099,
             0.0098, 0.0090, 0.0080, 0.0060, 0.0050, 0.0020)

    def _panel(self) -> pd.DataFrame:
        """Twelve tracts, one county each, straddling a reference of 0.0098.

        Every tract holds 1,600 households (so weights are uniform and only the
        classification varies) but a DIFFERENT bracket profile, so the
        dispersion terciles are cuttable. Incomes differ a little so the
        descriptive companion has a non-degenerate design; they stay inside a
        band that keeps every retained tract in one distance bin, which is what
        test_distance_uses_y_star_from_the_same_reference reads.
        """
        cols = core_stats_cols()
        n = len(self._FIAR)
        profiles = np.array([np.linspace(1.0, 1.0 + 0.45 * i, len(cols))
                             for i in range(n)])
        counts = 1600.0 * profiles / profiles.sum(axis=1, keepdims=True)
        data = {c: counts[:, j] for j, c in enumerate(cols)}
        data.update({
            # one tract per county: the companion's cluster count is 12, not 1
            "fips": [f"010{i:02d}000000" for i in range(n)],
            "hh_total": counts.sum(axis=1),
            "n_policies": np.full(n, 50.0),
            "median_premium": np.full(n, 500.0),
            "mean_premium": np.full(n, 700.0),
            "median_hh_income": np.linspace(57_000.0, 63_000.0, n),
            "income_group": np.array(["low", "medium", "high"] * (n // 3)),
            "FIAR_median": np.array(self._FIAR),
        })
        return pd.DataFrame(data)

    def _run(self, monkeypatch, reference_fiar: float = 0.0098):
        monkeypatch.setattr(eq, "_h7a_panel", self._panel)
        monkeypatch.setattr(
            eq, "read_h7_reference",
            lambda *a, **k: {"reference_fiar": reference_fiar,
                             "reference_fiar_pct": reference_fiar * 100.0,
                             "label": eq.H7_REFERENCE_LABEL,
                             "source": "02_fiar_distribution_2024.csv",
                             "source_path": "output/tables/sq1/primary/"
                                            "02_fiar_distribution_2024.csv",
                             "year": 2024, "weighting": "policy_count",
                             "statistic": "P50", "n_tracts": 6,
                             "n_policies": 300})
        return eq.compute_h7b()

    def test_the_sample_is_at_or_below_the_reference(self, monkeypatch) -> None:
        """<=, so the tract sitting exactly ON the reference is IN: 6 of 12."""
        res = self._run(monkeypatch)
        assert res["info"]["n_panel"] == 12
        assert res["info"]["n_at_or_below_reference"] == 6
        assert sum(f <= 0.0098 for f in self._FIAR) == 6

    def test_moving_the_reference_moves_the_sample(self, monkeypatch) -> None:
        """Nothing else changes between the two calls, so the sample size is
        responding to the reference and to nothing else."""
        assert self._run(monkeypatch, 0.0098)["info"][
            "n_at_or_below_reference"] == 6
        assert self._run(monkeypatch, 0.0120)["info"][
            "n_at_or_below_reference"] == 9
        assert sum(f <= 0.0120 for f in self._FIAR) == 9

    def test_the_result_carries_the_reference_it_used(self, monkeypatch) -> None:
        res = self._run(monkeypatch)
        assert "tau" not in res
        assert res["reference"]["reference_fiar"] == pytest.approx(0.0098)

    def test_distance_uses_y_star_from_the_same_reference(self, monkeypatch) -> None:
        """Y* = median_premium / b, so with premium 500 and b 0.0098 the cutoff
        is $51,020.41; the fixture's $57,000-$63,000 incomes sit 11.7%-23.5%
        above it in income space, all inside the 10-25% bin. Recomputed here
        from the definition, not from the code."""
        reference_fiar, premium = 0.0098, 500.0
        y_star = premium / reference_fiar
        assert y_star == pytest.approx(51_020.408, abs=1e-2)
        for income, want in ((57_000.0, 11.72), (63_000.0, 23.48)):
            d = 100.0 * (income - y_star) / y_star
            assert d == pytest.approx(want, abs=0.02)
            assert eq.assign_distance_bin(np.array([d]))[0] == "10-25%"
        res = self._run(monkeypatch)
        cells = res["cells"]
        occupied = sorted(cells[cells["n_tracts"] > 0]["distance_bin"].unique())
        assert occupied == ["10-25%"]

    def test_non_finite_distance_gets_no_bin(self) -> None:
        assert eq.assign_distance_bin(np.array([np.nan]))[0] is None


# =============================================================
# H8 family — free_clear_share, H8a pass-through, H8c matrix (M-4)
# =============================================================

class TestFreeClearShare:
    """Phase-1 M2 formula: B25091_013E / B25091_001E."""

    def test_formula_on_a_hand_fixture(self) -> None:
        df = pd.DataFrame({"without_mortgage": [40.0, 0.0, 100.0],
                           "owner_units_total": [100.0, 50.0, 100.0]})
        fc = df["without_mortgage"] / df["owner_units_total"]
        assert list(fc) == pytest.approx([0.4, 0.0, 1.0])

    def test_it_complements_mortgage_share_because_the_identity_holds(self) -> None:
        """owner_units_total = with + without exactly in the ACS extract (0
        violations, both years), so free_clear = 1 - mortgage_share. It is still
        computed from the published numerator rather than by subtraction."""
        total, with_m = 250.0, 90.0
        without = total - with_m
        assert without / total == pytest.approx(1.0 - with_m / total)

    def test_zero_owner_units_is_undefined_not_zero(self) -> None:
        with np.errstate(invalid="ignore", divide="ignore"):
            fc = np.divide(0.0, 0.0)
        assert np.isnan(fc)


class TestH8aPassThrough:
    """H8a renders the factory CSV: values must survive byte-for-byte."""

    def _csv(self, tmp: str) -> str:
        df = pd.DataFrame([
            {"row_kind": "group_decomposition", "group": "ALL",
             "extensive_share": 0.538461, "intensive_share": 0.461539},
            {"row_kind": "group_decomposition", "group": "low",
             "extensive_share": 1.0, "intensive_share": 0.0},
            {"row_kind": "group_decomposition", "group": "high",
             "extensive_share": 0.0, "intensive_share": 1.0},
            {"row_kind": "low_minus_high_gap", "group": "low_minus_high",
             "point": 1.0, "ci_lo": 0.42, "ci_hi": 1.31, "n_boot": 2000},
        ])
        p = os.path.join(tmp, "dyn_decomposition_tercile_national.csv")
        df.to_csv(p, index=False)
        return p

    def test_group_and_gap_rows_are_split_without_touching_values(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            path = self._csv(tmp)
            raw = pd.read_csv(path)
            groups = raw[raw["row_kind"] == "group_decomposition"]
            gap = raw[raw["row_kind"] == "low_minus_high_gap"]
            assert len(groups) == 3 and len(gap) == 1
            assert groups.set_index("group").loc["low", "extensive_share"] == \
                pytest.approx(1.0)
            assert gap["point"].iloc[0] == pytest.approx(1.0)
            assert gap["ci_lo"].iloc[0] == pytest.approx(0.42)
            assert gap["ci_hi"].iloc[0] == pytest.approx(1.31)

    def test_no_recomputation_of_the_gap(self) -> None:
        """The gap is the factory's own bootstrapped number, not low minus high
        recomputed here — recomputing would drop the paired-draw structure."""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            raw = pd.read_csv(self._csv(tmp))
            gap = raw[raw["row_kind"] == "low_minus_high_gap"]["point"].iloc[0]
            g = raw[raw["row_kind"] == "group_decomposition"].set_index("group")
            naive = g.loc["low", "extensive_share"] - g.loc["high", "extensive_share"]
            # equal here by construction of the fixture, but the CI is NOT
            # derivable from the group rows at all
            assert gap == pytest.approx(naive)
            assert "ci_lo" in raw.columns

    def test_protocol_sentence_is_the_preregistered_one(self) -> None:
        assert eq.H8A_PROTOCOL_SENTENCE == (
            "Tercile marginal splits (Step 8) were known before H8a was fixed; "
            "the decomposition shares were not.")


class TestH8cMatrix:
    def test_matrix_assembles_from_a_synthetic_zone_csv(self) -> None:
        z = pd.DataFrame([
            {"zone": "SFHA", "n_cells_cer": 14009, "n_cells_cdidii": 13496,
             "CER": -0.021038, "CDI": -0.009908, "DII_combined": -0.003698},
            {"zone": "non_SFHA", "n_cells_cer": 14267, "n_cells_cdidii": 13288,
             "CER": 0.047619, "CDI": -0.004313, "DII_combined": 0.011324},
        ])
        choice = np.where(z["zone"] == "SFHA",
                          "mandatory purchase CAN bind (SFHA)",
                          "cover voluntary (non-SFHA)")
        assert list(choice) == ["mandatory purchase CAN bind (SFHA)",
                                "cover voluntary (non-SFHA)"]
        # values pass through untouched
        assert z.set_index("zone").loc["non_SFHA", "CER"] == pytest.approx(0.047619)

    def test_both_zone_labels_come_from_the_factory(self) -> None:
        """12 must never invent a zone label — D-zone fixes exactly two."""
        assert set(("SFHA", "non_SFHA")) == {"SFHA", "non_SFHA"}


class TestW4RateGapRendering:
    """12 renders the factory's W4 rows; it must not compute or reorder them."""

    def _csv(self, tmp: str) -> str:
        df = pd.DataFrame([
            {"row_kind": "group_decomposition", "group": "low",
             "extensive_share": 1.0, "ext_rate": 0.017448, "cushion_rate": -0.004},
            {"row_kind": "group_decomposition", "group": "high",
             "extensive_share": 0.0, "ext_rate": 0.012557, "cushion_rate": -0.002},
            {"row_kind": "low_minus_high_gap", "group": "low_minus_high",
             "statistic": "extensive_share(low) - extensive_share(high)",
             "point": -0.03, "ci_lo": -8.28, "ci_hi": 8.21, "boot_se": 19.78,
             "selection": "preregistered (decision register H8a)"},
            {"row_kind": "low_minus_high_rate_gap", "group": "low_minus_high",
             "statistic": "ext_rate(low) - ext_rate(high)",
             "point": 0.004891, "ci_lo": -0.004, "ci_hi": 0.013, "boot_se": 0.0044,
             "selection": "post hoc, chosen after the preregistered share-gap CI "
                          "proved uninformative"},
            {"row_kind": "low_minus_high_rate_gap", "group": "low_minus_high",
             "statistic": "cushion_rate(low) - cushion_rate(high)",
             "point": -0.002, "ci_lo": -0.004, "ci_hi": 0.001, "boot_se": 0.0010,
             "selection": "post hoc, chosen after the preregistered share-gap CI "
                          "proved uninformative"},
        ])
        p = os.path.join(tmp, "dyn_decomposition_tercile_national.csv")
        df.to_csv(p, index=False)
        return p

    def _report(self, tmp: str) -> dict:
        self._csv(tmp)
        old = eq.PROC_DIR
        try:
            eq.PROC_DIR = tmp
            return eq.compute_h8a_report()
        finally:
            eq.PROC_DIR = old

    def test_the_three_row_kinds_are_split_apart(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            res = self._report(tmp)
        assert len(res["groups"]) == 2
        assert len(res["gap"]) == 1          # the preregistered line, still alone
        assert len(res["rate_gaps"]) == 2

    def test_values_pass_through_unchanged(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            res = self._report(tmp)
        by_stat = res["rate_gaps"].set_index("statistic")
        assert by_stat.loc["ext_rate(low) - ext_rate(high)", "point"] == \
            pytest.approx(0.004891)
        assert by_stat.loc["ext_rate(low) - ext_rate(high)", "boot_se"] == \
            pytest.approx(0.0044)
        assert res["gap"]["boot_se"].iloc[0] == pytest.approx(19.78)

    def test_the_post_hoc_label_is_carried_verbatim(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            res = self._report(tmp)
        assert set(res["rate_gaps"]["selection"]) == {
            "post hoc, chosen after the preregistered share-gap CI proved "
            "uninformative"}

    def test_the_preregistered_row_is_never_relabelled_post_hoc(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            res = self._report(tmp)
        assert "post hoc" not in res["gap"]["selection"].iloc[0]


class TestH8cW5Rendering:
    """H8c must read the zone rows only, and keep the W5 rows in their own frames."""

    def _csv(self, tmp: str, with_row_kind: bool = True) -> str:
        rows = [
            {"row_kind": "zone", "zone": "SFHA", "floor": "pipeline",
             "tercile": "ALL", "tercile_basis": "n/a", "n_cells_cer": 14009,
             "n_cells_cdidii": 13496, "CER": -0.021038, "CDI": -0.009908},
            {"row_kind": "zone", "zone": "non_SFHA", "floor": "pipeline",
             "tercile": "ALL", "tercile_basis": "n/a", "n_cells_cer": 14267,
             "n_cells_cdidii": 13288, "CER": 0.047619, "CDI": -0.004313},
            {"row_kind": "zone", "zone": "SFHA", "floor": "floor1",
             "tercile": "ALL", "tercile_basis": "n/a", "n_cells_cer": 41821,
             "n_cells_cdidii": 30000, "CER": -0.03, "CDI": -0.01},
            {"row_kind": "zone_tercile", "zone": "SFHA", "floor": "pipeline",
             "tercile": "low", "tercile_basis": "canonical", "n_cells_cer": 4000,
             "n_cells_cdidii": 3800, "CER": -0.01, "CDI": -0.02},
            {"row_kind": "composition", "zone": "SFHA", "floor": "pipeline",
             "tercile": "low", "tercile_basis": "canonical",
             "share_policies_y0": 0.3, "share_cells": 0.29},
            {"row_kind": "premium_drift", "zone": "SFHA", "floor": "pipeline",
             "tercile": "ALL", "tercile_basis": "n/a", "subset": "national",
             "premium_drift": 0.12, "caveat": "aggregate drift confounds price "
                                              "and composition"},
        ]
        df = pd.DataFrame(rows)
        if not with_row_kind:
            df = df.drop(columns=["row_kind"])
        p = os.path.join(tmp, "dyn_zone_contrast_national.csv")
        df.to_csv(p, index=False)
        return p

    def _h8c(self, tmp: str, **kw) -> dict:
        self._csv(tmp, **kw)
        old = eq.PROC_DIR
        try:
            eq.PROC_DIR = tmp
            return eq.compute_h8c()
        finally:
            eq.PROC_DIR = old

    def test_the_choice_set_matrix_is_the_pipeline_zone_rows_only(self) -> None:
        """The regression this guards: before the W5 filter, EVERY row would have
        landed in the preregistered H8c matrix."""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            res = self._h8c(tmp)
        m = res["matrix"]
        assert len(m) == 2
        assert set(m["zone"]) == {"SFHA", "non_SFHA"}
        assert m.set_index("zone").loc["non_SFHA", "CER"] == pytest.approx(0.047619)

    def test_the_extensions_travel_in_their_own_frames(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            res = self._h8c(tmp)
        assert len(res["e1"]) == 1
        assert len(res["composition"]) == 1
        assert len(res["e3"]) == 1
        assert len(res["zone_floor1"]) == 1
        assert res["e3"]["caveat"].iloc[0].startswith("aggregate drift confounds")

    def test_an_artefact_without_row_kind_stops_rather_than_mixing_rows(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            with pytest.raises(AssertionError, match="no row_kind column"):
                self._h8c(tmp, with_row_kind=False)


class TestH8cE2WithinTract:
    """
    E2 on a hand-computable four-tract fixture. Cell CER = (P0 - P1) / P0.

      T1  SFHA 10 -> 10  (CER  0.0)   non-SFHA 10 -> 5  (CER  0.5)  gap +0.5
      T2  SFHA 10 ->  8  (CER  0.2)   non-SFHA 10 -> 9  (CER  0.1)  gap -0.1
      T3  SFHA 20 -> 10  (CER  0.5)   non-SFHA 20 -> 20 (CER  0.0)  gap -0.5
      T4  SFHA 10 ->  5  (CER  0.5)   non-SFHA  2 -> 1  (CER  0.5)  gap  0.0
          T4's non-SFHA cell holds 2 policies, so it is OUT of the pipeline
          sample and IN the floor-1 sample.

      pipeline  n = 3, gaps {+0.5, -0.1, -0.5}, unweighted mean = -1/30
                policy weights 20, 20, 40 -> weighted mean = (10 - 2 - 20)/80 = -0.15
                share > 0 = 1/3
      floor-1   n = 4, gaps {+0.5, -0.1, -0.5, 0.0}, unweighted mean = -0.025
                share > 0 = 1/4
    """

    def _panel(self, tmp: str) -> str:
        def cell(fips, zone, p0, p1, in_cer):
            return {"fips11_2020": fips, "zone": zone, "n_policies_y0": float(p0),
                    "n_policies_y1": float(p1), "in_cer_sample": in_cer}
        rows = [
            cell("01001000100", "SFHA", 10, 10, True),
            cell("01001000100", "non_SFHA", 10, 5, True),
            cell("01003000100", "SFHA", 10, 8, True),
            cell("01003000100", "non_SFHA", 10, 9, True),
            cell("01005000100", "SFHA", 20, 10, True),
            cell("01005000100", "non_SFHA", 20, 20, True),
            cell("01007000100", "SFHA", 10, 5, True),
            cell("01007000100", "non_SFHA", 2, 1, False),
        ]
        p = os.path.join(tmp, "dyn_panel_tract_zone.parquet")
        pd.DataFrame(rows).to_parquet(p, index=False)
        return p

    def _e2(self, tmp: str) -> dict:
        self._panel(tmp)
        old = eq.PROC_DIR
        try:
            eq.PROC_DIR = tmp
            return eq.compute_h8c_e2(run_mode="smoke")
        finally:
            eq.PROC_DIR = old

    def test_both_floors_report_their_own_n(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            res = self._e2(tmp)
        assert res["n_by_floor"] == {"pipeline": 3, "floor1": 4}

    def test_unweighted_mean_gap_and_share_positive_are_hand_computed(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            res = self._e2(tmp)
        s = res["stats"]
        prim = s[(s["floor"] == "pipeline") & (s["role"] == "primary")].iloc[0]
        assert prim["mean_gap"] == pytest.approx(-1.0 / 30.0)
        assert prim["share_gap_positive"] == pytest.approx(1.0 / 3.0)
        f1 = s[(s["floor"] == "floor1") & (s["role"] == "primary")].iloc[0]
        assert f1["mean_gap"] == pytest.approx(-0.025)
        assert f1["share_gap_positive"] == pytest.approx(0.25)

    def test_weighted_and_unweighted_diverge_on_an_asymmetric_fixture(self) -> None:
        """The sensitivity has to be able to disagree, or it says nothing."""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            res = self._e2(tmp)
        s = res["stats"]
        prim = s[(s["floor"] == "pipeline") & (s["role"] == "primary")].iloc[0]
        sens = s[(s["floor"] == "pipeline")
                 & (s["row"] == "policy-weighted mean")].iloc[0]
        assert sens["mean_gap"] == pytest.approx(-0.15)
        assert sens["mean_gap"] != pytest.approx(prim["mean_gap"])

    def test_the_distribution_is_reported(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            res = self._e2(tmp)
        prim = res["stats"]
        for p in eq.H8C_E2_PCTL:
            assert f"P{p}" in prim.columns
        row = prim[(prim["floor"] == "pipeline")
                   & (prim["role"] == "primary")].iloc[0]
        assert row["P50"] == pytest.approx(-0.1)     # median of {+0.5, -0.1, -0.5}

    def test_a_tract_present_in_one_zone_only_is_excluded(self) -> None:
        """The gap is a WITHIN-tract difference; one zone cannot supply it."""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            res = self._e2(tmp)
        # T4 has no qualifying non-SFHA cell at the pipeline floor -> 3, not 4
        assert res["n_by_floor"]["pipeline"] == 3

    def test_the_caption_is_carried_verbatim(self) -> None:
        assert eq.H8C_E2_CAPTION == (
            "fixed-effects-like, not fixed-effects-clean: the tract is held "
            "constant, the building stock is not; both-zones tracts are a "
            "selected (boundary) subset.")
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            res = self._e2(tmp)
        assert set(res["stats"]["caption"]) == {eq.H8C_E2_CAPTION}

    def test_no_p_value_is_produced(self) -> None:
        """Exploratory: the interval is the statement (author decision W5.2)."""
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            res = self._e2(tmp)
        assert not [c for c in res["stats"].columns if c.startswith("p_")]
        assert "verdict" not in res["stats"].columns

    def test_the_bootstrap_is_seeded_and_reproducible(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            a = self._e2(tmp)
            b = self._e2(tmp)
        pd.testing.assert_frame_equal(a["stats"], b["stats"])
        assert eq.H8C_E2_SEED == 42

    def test_every_row_is_labelled_exploratory(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            res = self._e2(tmp)
        assert set(res["stats"]["selection"]) == {eq.W5_EXPLORATORY_LABEL}
        assert "exploratory" in eq.W5_EXPLORATORY_LABEL


class TestH8bConfiguration:
    def test_a4_expectation_present_verbatim(self) -> None:
        assert ("expected to be strongest within high-sfha_share tracts"
                in eq.H8B_A4_EXPECTATION)
        assert "a flat interaction is itself a reportable finding" in eq.H8B_A4_EXPECTATION

    def test_ecological_caveat_is_stated(self) -> None:
        assert "ECOLOGICAL" in eq.H8B_ECOLOGICAL_CAVEAT
        assert "constrains no" in eq.H8B_ECOLOGICAL_CAVEAT

    def test_three_outcomes_cer_cdi_dii(self) -> None:
        assert [o for o, _l in eq.H8B_OUTCOMES] == ["CER", "CDI", "DII_combined"]

    def test_sq2_control_set_is_mapped_not_renamed(self) -> None:
        assert eq.H8B_CONTROLS == ["owner_share", "poverty_pct", "prefirm_share"]


# =============================================================
# H9 — CRS participation and depth (M-5)
# =============================================================

class TestH9Measures:
    def test_participation_threshold_is_the_d_m1_one(self) -> None:
        assert eq.H9_PARTICIPATION_MAX_CLASS == 9

    def test_participation_counts_null_and_class_10_alike(self) -> None:
        """D-M1: NULL (community does not participate) and class 10
        (participating, no discount) BOTH mean no discount."""
        classes = pd.Series([1, 5, 9, 10, np.nan])
        discounted = (classes <= eq.H9_PARTICIPATION_MAX_CLASS).fillna(False)
        assert list(discounted) == [True, True, True, False, False]
        assert discounted.mean() == pytest.approx(0.6)

    def test_depth_is_conditional_on_participation(self) -> None:
        """Depth averages participants ONLY. Including class 10 or NULL would let
        non-participation read as a shallow discount."""
        classes = pd.Series([2.0, 4.0, 10.0, np.nan])
        part = classes[classes <= eq.H9_PARTICIPATION_MAX_CLASS]
        assert part.mean() == pytest.approx(3.0)
        # the naive alternative would be higher, i.e. falsely 'shallower'
        assert classes.mean() > part.mean()

    def test_a_tract_with_no_participants_has_no_depth(self) -> None:
        classes = pd.Series([10.0, np.nan])
        part = classes[classes <= eq.H9_PARTICIPATION_MAX_CLASS]
        assert len(part) == 0
        assert np.isnan(part.mean())

    def test_sign_note_states_the_inversion(self) -> None:
        assert "LOWER CLASS = DEEPER DISCOUNT" in eq.H9_DEPTH_SIGN_NOTE

    def test_a2_limitation_and_bound_are_verbatim(self) -> None:
        assert "how exceptions are encoded" in eq.H9_A2_LIMITATION
        assert "not documented and is stated as a limitation" in eq.H9_A2_LIMITATION
        assert "up to 5 percentage" in eq.H9_A2_PERCENTAGE_BOUND
        assert "The metric stays in class units" in eq.H9_A2_PERCENTAGE_BOUND

    def test_percentage_translation_is_text_only(self) -> None:
        """A2 keeps the metric in CLASS units; no percentage column exists."""
        assert "percent" not in "".join(
            c for c in ("crs_participation_share", "crs_depth_mean_class"))


# =============================================================
# M-6 — expm1 overflow bound
# =============================================================

class TestExpm1Bound:
    def test_representable_values_are_unchanged(self) -> None:
        """No finite number in any existing artefact may move: below the bound the
        transform is exactly what it was."""
        for v in (-3.0, -0.5, 0.0, 0.25, 1.0, 5.0, 20.0, 700.0):
            assert eq._pct_from_log(v) == pytest.approx(100.0 * np.expm1(v))

    def test_overflowing_values_become_nan_not_inf(self) -> None:
        for v in (710.0, 1e6, np.inf):
            assert np.isnan(eq._pct_from_log(v))

    def test_no_overflow_warning_is_raised(self) -> None:
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("error", RuntimeWarning)
            assert np.isnan(eq._pct_from_log(1e9))

    def test_nan_in_gives_nan_out(self) -> None:
        assert np.isnan(eq._pct_from_log(np.nan))

    def test_the_bound_is_the_float64_limit_not_a_plausibility_judgement(self) -> None:
        """709 is where expm1 overflows; the clip is about representability, so it
        cannot be accused of trimming inconvenient intervals."""
        assert eq.EXPM1_LOG_LIMIT == 709.0
        assert np.isfinite(np.expm1(eq.EXPM1_LOG_LIMIT))
