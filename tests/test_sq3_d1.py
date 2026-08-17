"""
tests/test_sq3_d1.py — Section D1 of src/11_SQ3_equity.py (author-locked
2026-08-12: two separate margins, no retransformation).

Protects, in the order of the implementation brief:
  - variable construction   log_owner_occ = log1p(B25003_002E);
                            flood_eal = log1p(CFLD_EALT + IFLD_EALT)
  - sample architecture     Part 1 = all eligible tracts, Part 2 = positive
                            observed coverage, and Part 2 does NOT depend on
                            sfha_share availability
  - model design            linear poverty only, log_owner_occ + flood_eal +
                            State FE, none of the excluded controls, full rank
  - NO RETRANSFORMATION     canonical D1 must not gain a Duan/smearing path, a
                            dollar conditional mean, a P x M recombination or a
                            two-part decomposition
  - numerical reproduction  n, clusters, Part-1 APE/Brier, Part-2 beta/SE/
                            exact semi-elasticity/R2

Structural tests are synthetic or source-level and always run.  The numerical
tie-outs need data/processed/*, and skip when it is absent.
"""

from __future__ import annotations

import importlib.util
import io
import os
import sys

import numpy as np
import pandas as pd
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)
_spec = importlib.util.spec_from_file_location(
    "sq4_equity_d1", os.path.join(_SRC, "11_SQ3_equity.py"))
assert _spec is not None and _spec.loader is not None
eq = importlib.util.module_from_spec(_spec)
sys.modules["sq4_equity_d1"] = eq
_spec.loader.exec_module(eq)

_SRC_12B = os.path.join(_SRC, "11b_SQ3_robustness.py")
with open(os.path.join(_SRC, "11_SQ3_equity.py"), encoding="utf-8") as _f:
    _SOURCE = _f.read()

_PROC = os.path.join(_ROOT, "data", "processed")
_NEEDS_DATA = pytest.mark.skipif(
    not os.path.exists(os.path.join(_PROC, "dyn_panel_tract.parquet")),
    reason="data/processed/* not present; D1 numerical tie-outs need the panel")


# =============================================================
# Synthetic universe
# =============================================================

def _make_universe(n: int = 600, seed: int = 11) -> pd.DataFrame:
    """Minimal analysis universe carrying what build_d1_samples reads."""
    rng = np.random.default_rng(seed)
    states = np.array(["01", "12", "48"])[np.arange(n) % 3]
    county = np.char.add(states, np.char.zfill(
        ((np.arange(n) // 3) % 8 * 2 + 1).astype(str), 3))
    fips = np.char.add(county, np.char.zfill((np.arange(n) + 1).astype(str), 6))
    pol = rng.gamma(2.0, 15.0, n)
    pol[::4] = 0.0                                    # zero-NFIP tracts
    cov = np.where(pol > 0, rng.gamma(2.0, 4e5, n), 0.0)
    du = pd.DataFrame({
        "fips": fips, "state_fips": states,
        "owner_occupied": rng.uniform(50, 2500, n),
        "n_policies_y1": pol, "cov_sum_y1": cov,
        "poverty_pct": rng.uniform(0.5, 60.0, n),
        "flood_eal_raw": rng.gamma(2.0, 3e5, n),
    })
    du["flood_eal"] = np.log1p(du["flood_eal_raw"])
    return du


@pytest.fixture(scope="module")
def synth():
    return _make_universe()


@pytest.fixture(scope="module")
def real_d1():
    du, _ = eq.prepare_analysis_universe()
    return eq.compute_d1_section(du)


# =============================================================
# §26 — variable construction
# =============================================================

class TestVariableConstruction:
    def test_log_owner_occ_is_log1p_of_owner_occupied(self, synth):
        p1, _p2, _v = eq.build_d1_samples(synth)
        assert np.allclose(p1["log_owner_occ"],
                           np.log1p(p1["owner_occupied"].astype(float)))

    def test_owner_occupied_traces_to_b25003_002e(self):
        """The ACS source of owner_occupied must stay B25003_002E.

        TABLE_DEFINITIONS maps positionally (variables[i] -> labels[i]), so the
        correspondence is read out of the literal rather than pattern-matched.
        """
        import ast
        acs = os.path.join(_SRC, "04_acs_data_load.py")
        with open(acs, encoding="utf-8") as fh:
            tree = ast.parse(fh.read())
        spec = None
        for node in ast.walk(tree):
            if isinstance(node, ast.AnnAssign) and getattr(
                    node.target, "id", None) == "TABLE_DEFINITIONS":
                spec = ast.literal_eval(node.value)
        assert spec is not None, "TABLE_DEFINITIONS not found in 04_acs_data_load.py"
        t = spec["B25003"]
        assert len(t["variables"]) == len(t["labels"])
        mapping = dict(zip(t["variables"], t["labels"]))
        assert mapping["B25003_002E"] == "owner_occupied", mapping

    def test_flood_eal_is_log1p_of_cfld_plus_ifld(self):
        """FLOOD_EALT = CFLD_EALT + IFLD_EALT in 08_NRI.py; log1p applied in 12."""
        with open(os.path.join(_SRC, "08_NRI.py"), encoding="utf-8") as fh:
            nri = fh.read()
        assert "CFLD_EALT" in nri and "IFLD_EALT" in nri
        assert "FLOOD_EALT" in nri
        assert 'np.log1p(df["flood_eal_raw"]' in _SOURCE

    def test_no_silent_missing_fill_in_b1_covariates(self, synth):
        """A missing B1 covariate must DROP the tract, never be imputed."""
        du = synth.copy()
        du.loc[du.index[:7], "owner_occupied"] = np.nan
        du.loc[du.index[7:12], "poverty_pct"] = np.nan
        p1, _p2, _v = eq.build_d1_samples(du)
        assert len(p1) == len(du) - 12
        assert p1[eq.D1_PRIMARY].notna().all().all()

    def test_log1p_not_applied_twice(self, synth):
        p1, _p2, _v = eq.build_d1_samples(synth)
        assert not np.allclose(p1["log_owner_occ"],
                               np.log1p(np.log1p(p1["owner_occupied"].astype(float))))


# =============================================================
# §27 — sample architecture
# =============================================================

class TestSampleArchitecture:
    def test_part1_is_all_eligible_part2_is_positive_coverage(self, synth):
        p1, p2, val = eq.build_d1_samples(synth)
        assert len(p1) == len(synth)
        assert (p2["cov_sum_y1"] > 0).all()
        assert len(p2) == int((synth["cov_sum_y1"] > 0).sum())
        assert len(p2) < len(p1), "fixture must contain zero-coverage tracts"
        assert val.loc[val["part"] == "part1", "n"].iloc[0] == len(p1)
        assert val.loc[val["part"] == "part2", "n"].iloc[0] == len(p2)

    def test_part2_does_not_depend_on_sfha_share(self, synth):
        """The frame carries no sfha_share at all, and Part 2 still builds."""
        assert "sfha_share" not in synth.columns
        _p1, p2, val = eq.build_d1_samples(synth)
        assert len(p2) > 0
        assert not bool(val["conditioned_on_sfha_share"].any())
        # and adding a mostly-missing sfha_share must not change the sample
        du = synth.copy()
        du["sfha_share"] = np.nan
        du.loc[du.index[:5], "sfha_share"] = 0.5
        _p1b, p2b, _vb = eq.build_d1_samples(du)
        assert len(p2b) == len(p2)
        assert set(p2b["fips"]) == set(p2["fips"])

    def test_tract_ids_unique_and_geography_valid(self, synth):
        p1, p2, _v = eq.build_d1_samples(synth)
        for f in (p1, p2):
            assert f["fips"].is_unique
            assert f["fips"].str.len().eq(11).all()
            assert f["county"].str.len().eq(5).all()
            assert f["state_fips"].notna().all()
            assert (f["county"] == f["fips"].str[:5]).all()

    def test_presence_definition_matches_positive_coverage(self, synth):
        """Part 1's positive class is exactly Part 2's population."""
        p1, p2, val = eq.build_d1_samples(synth)
        assert int(val["presence_definition_disagreements"].iloc[0]) == 0
        assert set(p1.loc[p1["any_nfip"] > 0, "fips"]) == set(p2["fips"])

    def test_disagreeing_presence_definitions_raise(self, synth):
        """A policy count without coverage would split the two margins — refuse."""
        du = synth.copy()
        idx = du.index[du["cov_sum_y1"] > 0][0]
        du.loc[idx, "cov_sum_y1"] = 0.0          # policies but no coverage
        with pytest.raises(ValueError, match="NFIP presence"):
            eq.build_d1_samples(du)

    def test_connecticut_planning_regions_survive(self, synth):
        """CT tracts keyed by planning region must not be dropped by D1."""
        du = synth.copy()
        ct = du.iloc[:6].copy()
        ct["state_fips"] = "09"
        ct["fips"] = ["09110" + str(100000 + i) for i in range(6)]
        du = pd.concat([du, ct], ignore_index=True)
        p1, _p2, _v = eq.build_d1_samples(du)
        assert (p1["fips"].str[:5] == "09110").sum() == 6


# =============================================================
# §28 — model design
# =============================================================

class TestModelDesign:
    def test_primary_spec_is_b1(self):
        assert eq.D1_HEADLINE_SPEC == "B1"
        assert eq.D1_PRIMARY == ["poverty_pct", "log_owner_occ", "flood_eal"]
        assert eq.D1_BASE == ["poverty_pct", "log_owner_occ"]

    def test_poverty_enters_linearly_only(self, synth):
        p1, _p2, _v = eq.build_d1_samples(synth)
        _X, names = eq._d1_design(p1, eq.D1_PRIMARY)
        assert names.count("poverty_pct") == 1
        for banned in ("poverty_pct_sq", "poverty_sq", "poverty_spline",
                       "poverty_bin", "poverty_quad", "poverty_tercile"):
            assert not any(banned in nm for nm in names), banned

    def test_state_fe_present_and_controls_included(self, synth):
        p1, _p2, _v = eq.build_d1_samples(synth)
        _X, names = eq._d1_design(p1, eq.D1_PRIMARY)
        assert "const" in names
        assert "log_owner_occ" in names and "flood_eal" in names
        n_states = p1["state_fips"].nunique()
        assert sum(nm.startswith("state_") for nm in names) == n_states - 1

    def test_excluded_controls_absent_from_primary_design(self, synth):
        p1, _p2, _v = eq.build_d1_samples(synth)
        _X, names = eq._d1_design(p1, eq.D1_PRIMARY)
        for banned in eq.D1_EXCLUDED_FROM_PRIMARY:
            assert banned not in names, banned
        assert set(eq.D1_EXCLUDED_FROM_PRIMARY) >= {
            "owner_share", "mortgage_share", "log_pop", "sfha_share",
            "prefirm_share", "n_policies_y1"}

    def test_design_is_full_rank(self, synth):
        p1, p2, _v = eq.build_d1_samples(synth)
        for frame in (p1, p2):
            X, _names = eq._d1_design(frame, eq.D1_PRIMARY)
            assert np.linalg.matrix_rank(X) == X.shape[1]


# =============================================================
# §29 — no smearing / no retransformation, anywhere in canonical D1
# =============================================================

class TestNoRetransformation:
    """Canonical D1 must not EXECUTE a retransformation path.

    Prose that records the rejection is fine; a call is not.  The scan therefore
    strips comments and docstrings and looks at executable source only.
    """

    @staticmethod
    def _code_only(src: str) -> str:
        import ast, io, tokenize
        out = []
        for tok in tokenize.generate_tokens(io.StringIO(src).readline):
            if tok.type in (tokenize.COMMENT, tokenize.STRING):
                continue
            out.append(tok.string)
        return " ".join(out).lower()

    def test_no_retransformation_identifiers_in_canonical_code(self):
        code = self._code_only(_SOURCE)
        for banned in ("duan", "smear", "smearing", "smear_factor",
                       "retransform", "retransmission", "retransformation",
                       "combined_two_part", "extensive_component",
                       "intensive_component", "two_part_decomposition"):
            assert banned not in code, f"{banned!r} appears in executable code"

    def test_d1_creates_no_dollar_scale_prediction(self, synth):
        """No D1 output column may carry a dollar-scale fitted value."""
        du = synth
        res = eq.compute_d1_section(du)
        frames = [res["sample"], res["part1"]["table"], res["part1"]["coeffs"],
                  res["part2"]["table"], res["part2"]["coeffs"],
                  res["part2"]["diagnostics"]]
        for f in frames:
            for col in f.columns:
                low = col.lower()
                for banned in ("dollar", "duan", "smear", "predicted_coverage",
                               "expected_coverage", "combined", "retransform"):
                    assert banned not in low, f"{col!r} looks retransformed"

    def test_part2_reports_only_log_scale_diagnostics(self, synth):
        res = eq.compute_d1_section(synth)
        diag = res["part2"]["diagnostics"]
        assert "log outcome scale only" in diag["scale"].iloc[0]
        for banned in ("dollar_rmse", "dollar_mae", "calib_gap", "duan_factor"):
            assert banned not in diag.columns

    def test_no_combined_expectation_helper_exists(self):
        for banned in ("compute_combined_two_part", "combined_expected_coverage",
                       "d1_combined", "two_part_expectation"):
            assert not hasattr(eq, banned), banned


# =============================================================
# §30 — Part 1
# =============================================================

class TestPart1Structure:
    def test_ape_is_the_reported_estimand(self, synth):
        res = eq.compute_d1_part1(eq.build_d1_samples(synth)[0])
        t = res["table"]
        for c in ("poverty_ape_per_pp", "poverty_ape_per_10pp",
                  "ape_10pp_ci_lo", "ape_10pp_ci_hi",
                  "ape_unit_stored", "ape_unit_reported",
                  "poverty_ape_pp_per_pp", "poverty_ape_pp_per_10pp"):
            assert c in t.columns
        h = t[t["primary"]].iloc[0]
        assert h["spec"] == "B1"
        assert np.isclose(h["poverty_ape_per_10pp"], 10.0 * h["poverty_ape_per_pp"])

    def test_probabilities_in_unit_interval_and_converged(self, synth):
        t = eq.compute_d1_part1(eq.build_d1_samples(synth)[0])["table"]
        assert t["converged"].all()
        assert t["fitted_in_unit_interval"].all()
        assert (t["fitted_min"] > 0).all() and (t["fitted_max"] < 1).all()
        assert t["cov_finite"].all()

    def test_design_rank_and_covariance_dimensions(self, synth):
        p1 = eq.build_d1_samples(synth)[0]
        res = eq.compute_d1_part1(p1)
        fit = res["fits"]["B1"]
        k = len(fit["names"])
        assert np.asarray(fit["res"].cov_params()).shape == (k, k)
        assert np.asarray(fit["res"].params).shape == (k,)
        assert int(res["table"].loc[res["table"]["spec"] == "B1",
                                    "design_rank"].iloc[0]) == k

    def test_estimator_is_binomial_logit_via_statsmodels(self, synth):
        """The estimator itself, not just its numbers."""
        import statsmodels.api as sm
        from statsmodels.genmod.families import Binomial
        from statsmodels.genmod.families.links import Logit as LogitLink
        p1 = eq.build_d1_samples(synth)[0]
        res = eq.compute_d1_part1(p1)
        t = res["table"]
        assert t["estimator"].str.contains("GLM").all()
        fit = res["fits"]["B1"]["res"]
        assert isinstance(fit.model, sm.GLM)
        assert isinstance(fit.model.family, Binomial)
        assert isinstance(fit.model.family.link, LogitLink)

    def test_county_clustering_is_actually_applied(self, synth):
        """Cluster SEs must differ from the default, and use county groups."""
        import statsmodels.api as sm
        p1 = eq.build_d1_samples(synth)[0]
        fit = eq.compute_d1_part1(p1)["fits"]["B1"]["res"]
        assert fit.cov_type == "cluster"
        X, names = eq._d1_design(p1, eq.D1_PRIMARY)
        y = p1["any_nfip"].to_numpy(float)
        plain = sm.GLM(y, X, family=sm.families.Binomial()).fit()
        i = names.index("poverty_pct")
        assert not np.isclose(fit.bse[i], plain.bse[i], rtol=1e-6)
        # the groups really are the county keys
        g = np.asarray(fit.cov_kwds["groups"])
        assert pd.Series(g).nunique() == p1["county"].nunique()

    def test_ape_definition_matches_the_explicit_delta_method(self, synth):
        """get_margeff(at='overall', dydx) IS mean(mu(1-mu))*beta with a
        delta-method SE on the clustered covariance.  Pinned here so a
        statsmodels change of definition cannot pass silently."""
        p1 = eq.build_d1_samples(synth)[0]
        res = eq.compute_d1_part1(p1)
        fit = res["fits"]["B1"]
        r, X, mu = fit["res"], fit["X"], fit["mu"]
        i = fit["names"].index("poverty_pct")
        b = np.asarray(r.params, float)
        V = np.asarray(r.cov_params(), float)
        w = mu * (1.0 - mu)
        wm = float(w.mean())
        ape = wm * b[i]
        g = (X * (w * (1.0 - 2.0 * mu))[:, None]).mean(axis=0) * b[i]
        g[i] += wm
        ape_se = float(np.sqrt(max(g @ V @ g, 0.0)))
        h = res["table"][res["table"]["primary"]].iloc[0]
        assert h["poverty_ape_per_pp"] == pytest.approx(ape, abs=1e-12)
        assert h["ape_se"] == pytest.approx(ape_se, abs=1e-12)

    def test_margeff_index_offset_is_handled(self, synth):
        """statsmodels drops the detected constant from margeff; the poverty
        position must be shifted by k_constant, not assumed."""
        p1 = eq.build_d1_samples(synth)[0]
        fit = eq.compute_d1_part1(p1)["fits"]["B1"]
        r = fit["res"]
        k = len(fit["names"])
        assert r.model.k_constant == 1, "design carries exactly one intercept"
        me = r.get_margeff(at="overall", method="dydx")
        assert len(np.asarray(me.margeff)) == k - r.model.k_constant

    def test_removed_custom_estimator_is_gone(self):
        """The hand-rolled IRLS and its cluster sandwich must not linger."""
        for dead in ("_logit_irls", "_cluster_cov"):
            assert not hasattr(eq, dead), f"{dead} is dead code — remove it"
            assert dead not in _SOURCE, dead


# =============================================================
# §31 — Part 2
# =============================================================

class TestPart2Structure:
    def test_exact_semi_elasticity_not_the_linear_approximation(self, synth):
        t = eq.compute_d1_part2(eq.build_d1_samples(synth)[1])["table"]
        h = t[t["primary"]].iloc[0]
        b = h["poverty_coef_per_pp"]
        assert np.isclose(h["pct_per_10pp"], 100.0 * np.expm1(10.0 * b))
        assert np.isclose(h["pct_per_1pp"], 100.0 * np.expm1(b))
        # the linear approximation is reported separately and is NOT the headline
        assert np.isclose(h["pct_per_10pp_linear_approx"], 1000.0 * b)
        if abs(b) > 1e-6:
            assert not np.isclose(h["pct_per_10pp"],
                                  h["pct_per_10pp_linear_approx"], rtol=1e-6)

    def test_outcome_is_log_of_positive_coverage(self, synth):
        _p1, p2, _v = eq.build_d1_samples(synth)
        assert np.allclose(p2["log_total_coverage"],
                           np.log(p2["cov_sum_y1"].astype(float)))
        assert np.isfinite(p2["log_total_coverage"]).all()

    def test_inference_is_county_clustered(self, synth):
        _p1, p2, _v = eq.build_d1_samples(synth)
        res = eq.compute_d1_part2(p2)
        t = res["table"]
        assert (t["inference"] == "county-clustered").all()
        # cluster SE must differ from HC1 on clustered data
        X, names = eq._d1_design(p2, eq.D1_PRIMARY)
        y = p2["log_total_coverage"].to_numpy(float)
        hc1 = eq.ols(y, X, names)
        i = names.index("poverty_pct")
        assert not np.isclose(hc1.iloc[i]["se"],
                              t[t["primary"]].iloc[0]["se_cluster"], rtol=1e-6)
        assert int(t[t["primary"]].iloc[0]["dof_cluster"]) == \
            int(p2["county"].nunique()) - 1

    def test_moran_is_labelled_as_county_block(self, synth):
        diag = eq.compute_d1_part2(eq.build_d1_samples(synth)[1])["diagnostics"]
        assert "county_block_morans_I" in diag.columns
        assert "county co-membership" in diag["morans_weights"].iloc[0]
        assert "NOT tract contiguity" in diag["morans_weights"].iloc[0]


# =============================================================
# §22/§23 — numerical reproduction against the validated diagnostic
# =============================================================

@_NEEDS_DATA
class TestNumericalReproduction:
    """Validation targets from the final D1 diagnostic
    (scripts/sq4_d1_final_parsimonious.py, B1).  They are asserted here, never
    fed back into the estimator."""

    def test_part1_sample(self, real_d1):
        v = real_d1["sample"]
        r = v[v["part"] == "part1"].iloc[0]
        assert int(r["n"]) == 82386
        assert int(r["n_counties"]) == 3142
        assert bool(r["tract_key_unique"])

    def test_part2_sample(self, real_d1):
        v = real_d1["sample"]
        r = v[v["part"] == "part2"].iloc[0]
        assert int(r["n"]) == 64015
        assert int(r["n_counties"]) == 2927
        assert bool(r["tract_key_unique"])
        assert not bool(r["conditioned_on_sfha_share"])

    def test_part1_ape_and_brier(self, real_d1):
        t = real_d1["part1"]["table"]
        h = t[t["primary"]].iloc[0]
        assert h["poverty_ape_per_10pp"] == pytest.approx(-0.037833, abs=5e-6)
        assert h["ape_10pp_ci_lo"] == pytest.approx(-0.043445, abs=5e-6)
        assert h["ape_10pp_ci_hi"] == pytest.approx(-0.032222, abs=5e-6)
        assert h["brier"] == pytest.approx(0.130300, abs=5e-6)
        assert bool(h["converged"]) and bool(h["fitted_in_unit_interval"])

    def test_part2_coefficient_se_and_semi_elasticity(self, real_d1):
        t = real_d1["part2"]["table"]
        h = t[t["primary"]].iloc[0]
        assert h["poverty_coef_per_pp"] == pytest.approx(-0.019647, abs=5e-6)
        assert h["se_cluster"] == pytest.approx(0.001736, abs=5e-6)
        assert h["pct_per_10pp"] == pytest.approx(-17.837487, abs=1e-3)
        assert h["r2"] == pytest.approx(0.372719, abs=5e-6)

    def test_part2_county_block_moran_reproduces(self, real_d1):
        d = real_d1["part2"]["diagnostics"]
        b1 = d[d["spec"] == "B1"].iloc[0]
        assert b1["county_block_morans_I"] == pytest.approx(0.33569, abs=1e-4)

    def test_the_583_restored_tracts_are_in_part2(self, real_d1):
        """The old sfha-complete frame held 63,432; D1's holds all 64,015."""
        v = real_d1["sample"]
        assert int(v[v["part"] == "part2"]["n"].iloc[0]) - 63432 == 583


# =============================================================
# Section 1.4 alignment with the locked outcome architecture
# =============================================================

class TestSection14Alignment:
    """Section 1.4 must not restate what D1 owns, and must not present a
    tract-total dollar outcome as a contract-term estimand."""

    def test_total_coverage_is_not_a_primary_1_4_outcome(self):
        names = [m[0] for m in eq.PRIMARY_OLS_METRICS]
        assert "total_coverage" not in names, (
            "total coverage is Section D1 Part 2; two competing primary "
            "total-coverage models must not coexist")
        assert eq.SUPERSEDED_BY_D1["total_coverage"].startswith("SECTION D1 Part 2")

    def test_tract_total_deductibles_are_not_primary(self):
        names = [m[0] for m in eq.PRIMARY_OLS_METRICS]
        for m in ("building_ded", "contents_ded", "combined_ded"):
            assert m not in names, f"{m} is a tract total, not a contract-term estimand"
            assert m in eq.NOT_CONTRACT_TERM_METRICS

    def test_policy_count_still_has_its_own_section(self):
        assert "n_policies" not in [m[0] for m in eq.PRIMARY_OLS_METRICS]

    def test_surviving_outcomes_are_neither_superseded_nor_tract_totals(self):
        """Whatever Section 1.4 still fits must at least not be something D1 owns
        or a tract total.  Its PRIMARY-vs-PENDING status is asserted separately
        in TestContentsTakeupIsPending (pending since 2026-08-13)."""
        excluded = set(eq.SUPERSEDED_BY_D1) | set(eq.NOT_CONTRACT_TERM_METRICS)
        assert eq.PRIMARY_OLS_METRICS, "Section 1.4 must retain at least one outcome"
        for name, *_ in eq.PRIMARY_OLS_METRICS:
            assert name not in excluded

    def test_superseded_models_are_kept_as_labelled_provenance(self):
        names = [m[0] for m in eq.LEGACY_TRACT_TOTAL_METRICS]
        assert set(names) == set(eq.SUPERSEDED_BY_D1) | set(eq.NOT_CONTRACT_TERM_METRICS)
        assert eq._metric_status("total_coverage") == "SUPERSEDED_BY_D1"
        assert eq._metric_status("building_ded") == "NOT_CONTRACT_TERM_ESTIMAND"

    def test_all_four_contract_term_estimands_are_named_with_a_status(self):
        """The four per-policy estimands must all be NAMED, each with its own
        current status.

        UPDATED 2026-08-14, when the last of them was decided. Three now carry
        an approved specification and are fitted; the fourth was reviewed and
        deliberately left unfitted, which is a THIRD status and not a synonym
        for either of the others. The list they used to share was called
        PENDING and held all four; keeping a decided outcome in it is how a
        reader ends up being told a result printed forty lines earlier does not
        exist."""
        assert eq.PENDING_LABEL == "PENDING MODEL-SPECIFICATION REVIEW"
        assert eq.APPROVED_LABEL == "AUTHOR-APPROVED AND FITTED"
        assert eq.DESCRIPTIVE_LABEL.startswith("AUTHOR-REVIEWED")
        assert len(eq.CONTRACT_TERM_ESTIMANDS) == 4
        joined = " ".join(lab for lab, *_ in eq.CONTRACT_TERM_ESTIMANDS).lower()
        for token in ("coverage per policy", "building deductible per policy",
                      "contents deductible per contents policy",
                      "combined deductible per policy"):
            assert token in joined, token
        for _lab, _col, status, _where in eq.CONTRACT_TERM_ESTIMANDS:
            assert status in (eq.PENDING_LABEL, eq.APPROVED_LABEL,
                              eq.DESCRIPTIVE_LABEL), status
        # the three derived views must partition the map, never disagree with it
        assert (len(eq.PENDING_CONTRACT_TERM_ESTIMANDS)
                + len(eq.FITTED_CONTRACT_TERM_ESTIMANDS)
                + len(eq.DESCRIPTIVE_CONTRACT_TERM_ESTIMANDS)) == 4

    def test_nothing_remains_pending_a_model_decision(self):
        """Since 2026-08-14 every contract-term estimand has been decided."""
        assert len(eq.PENDING_CONTRACT_TERM_ESTIMANDS) == 0

    def test_the_reviewed_but_unfitted_estimand_is_the_contents_deductible(self):
        d = {lab: where
             for lab, _col, where in eq.DESCRIPTIVE_CONTRACT_TERM_ESTIMANDS}
        assert len(d) == 1
        assert "contents deductible per contents policy" in d
        assert "NO coefficient is promoted" in d[
            "contents deductible per contents policy"]
        # reviewed and unfitted is NOT the same as dropped
        assert "dropped" not in eq.DESCRIPTIVE_LABEL.lower()

    def test_the_approved_three_name_where_each_is_fitted(self):
        approved = {lab: where
                    for lab, _col, where in eq.FITTED_CONTRACT_TERM_ESTIMANDS}
        assert len(approved) == 3
        assert "coverage per policy" in approved
        assert "building deductible per policy" in approved
        assert "combined deductible per policy" in approved
        assert "ded_b_sum_y1 / n_ded_b_y1" in approved[
            "building deductible per policy"]
        assert "STRICT" in approved["combined deductible per policy"]
        # and all three really are fitted in this module
        assert callable(eq.compute_coverage_per_policy)
        assert callable(eq.compute_building_deductible)
        assert callable(eq.compute_combined_deductible)

    def test_final_summary_does_not_quote_the_superseded_coverage_model(self):
        """FINAL SUMMARY item 3 must read D1, not the legacy 1.4 total-coverage row."""
        src = _SOURCE[_SOURCE.index("def print_final_summary"):]
        src = src[:src.index("\ndef ")]
        assert 'ind.loc[\'total_coverage\'' not in src
        assert 'ind.loc["total_coverage"' not in src
        assert 'd1["part1"]' in src and 'd1["part2"]' in src

    def test_pooled_synthesis_is_skipped_for_a_single_outcome(self, synth):
        """A one-outcome 'average across outcomes' would be a synthesis in name only."""
        du = synth.copy()
        du["owner_share"] = 0.6
        du["mortgage_share"] = 0.5
        du["log_pop"] = np.log1p(3000.0)
        du["share_contents_y1"] = np.clip(du["poverty_pct"] / 200.0, 0, 1)
        du["contents_takeup"] = du["share_contents_y1"] * 100.0
        sd = pd.get_dummies(du["state_fips"], prefix="state", drop_first=True)
        one = [m for m in eq.METRICS if m[0] == "contents_takeup"]
        res = eq.compute_primary_poverty_models(du, sd, one)
        assert res["pooled"].empty
        assert len(res["individual"]) == 1


# =============================================================
# Part-1 APE reporting units (probability stored, pp reported)
# =============================================================

class TestApeUnits:
    def test_percentage_point_columns_are_the_probability_scale_times_100(self, synth):
        t = eq.compute_d1_part1(eq.build_d1_samples(synth)[0])["table"]
        h = t[t["primary"]].iloc[0]
        assert h["poverty_ape_pp_per_pp"] == pytest.approx(
            100.0 * h["poverty_ape_per_pp"], rel=1e-12)
        assert h["poverty_ape_pp_per_10pp"] == pytest.approx(
            100.0 * h["poverty_ape_per_10pp"], rel=1e-12)
        for lo, hi in (("ape_ci_lo", "ape_ci_lo_pp"), ("ape_ci_hi", "ape_ci_hi_pp"),
                       ("ape_10pp_ci_lo", "ape_10pp_ci_lo_pp"),
                       ("ape_10pp_ci_hi", "ape_10pp_ci_hi_pp")):
            assert h[hi] == pytest.approx(100.0 * h[lo], rel=1e-12)

    def test_both_units_are_named_unambiguously(self, synth):
        t = eq.compute_d1_part1(eq.build_d1_samples(synth)[0])["table"]
        h = t[t["primary"]].iloc[0]
        assert "probability (0-1)" in h["ape_unit_stored"]
        assert "percentage points" in h["ape_unit_reported"]
        assert "ape_unit" not in t.columns, "the ambiguous single unit label is gone"

    def test_console_reports_percentage_points_not_probability_points(self):
        src = _SOURCE[_SOURCE.index("def print_d1_section"):]
        src = src[:src.index("\n# =")]
        assert "probability points" not in src, "user-facing text must say percentage points"
        assert "poverty_ape_pp_per_pp" in src and "poverty_ape_pp_per_10pp" in src

    @_NEEDS_DATA
    def test_reported_ape_matches_the_expected_percentage_points(self, real_d1):
        t = real_d1["part1"]["table"]
        h = t[t["primary"]].iloc[0]
        assert h["poverty_ape_pp_per_pp"] == pytest.approx(-0.37833, abs=5e-5)
        assert h["poverty_ape_pp_per_10pp"] == pytest.approx(-3.7833, abs=5e-4)
        assert h["ape_10pp_ci_lo_pp"] == pytest.approx(-4.3445, abs=5e-4)
        assert h["ape_10pp_ci_hi_pp"] == pytest.approx(-3.2222, abs=5e-4)


# =============================================================
# Hypothesis / status documentation alignment (2026-08-13)
# =============================================================

_DOCS = os.path.join(_ROOT, "docs")


def _doc(name: str) -> str:
    with open(os.path.join(_DOCS, name), encoding="utf-8") as fh:
        return fh.read()


def _entry(text: str, heading: str) -> str:
    """One documentation entry: from *heading* to the next same-level heading.

    WHY BOUNDED, since 2026-08-13. These blocks used to be sliced open-ended
    (`text[text.index(heading):]`), which meant every later entry appended to the
    file was silently pulled into a test written about ONE entry. That went wrong
    the moment D-H6C-APPENDIX / append A6 were added: those entries have to
    DENY, in words, that the H6 work was result-driven or unpreregistered, and a
    naive substring scan over the concatenation reads a denial as the claim.
    Bounding the slice keeps each test asking about the entry it names.
    """
    start = text.index(heading)
    level = heading.split(" ", 1)[0]            # "##" or "#"
    nxt = text.find("\n" + level + " ", start + len(heading))
    return text[start:] if nxt == -1 else text[start:nxt]


class TestHypothesisDocumentation:
    """The written hypotheses must match the models actually estimated, and the
    preregistered wording must survive verbatim."""

    def test_preregistered_h6_text_is_preserved_verbatim(self):
        pre = _doc("preregistration_sq4.md")
        assert ("H6 (descriptive, directional). Median premiums do not rise with "
                "tract-level") in pre, "the preregistered H6 text must not be rewritten"

    def test_final_formulations_are_recorded_as_final_thesis_wording(self):
        pre = _doc("preregistration_sq4.md")
        assert "A5 — SQ4 D1: final thesis formulations" in pre  # protected doc
        a5 = pre[pre.index("## A5 —"):]
        assert "FINAL THESIS FORMULATION" in a5
        assert "do not appear in §1" in a5, (
            "A5 must state the verifiable fact that H6a/H6b are not in §1")
        # and it must be explicit that it claims nothing about estimate timing
        hdr = pre[pre.index("# Appends — 2026-08-13"):pre.index("## A5 —")]
        assert "no timing claim" in hdr.lower()

    def test_no_false_result_timing_claim_about_h6(self):
        """H6a/H6b were NOT formulated after inspecting their results.

        Scoped to the H6 documentation blocks on purpose: legitimate post-hoc
        labels elsewhere (H8a companions, SQ1 grids, the Duan-rejection entry)
        must survive, so this is not a repository-wide prohibition.
        """
        pre = _doc("preregistration_sq4.md")
        dec = _doc("decisions_sq4.md")
        blocks = {
            "preregistration A5": _entry(pre, "# Appends — 2026-08-13"),
            "decisions D-H6-SPLIT": _entry(dec, "## D-H6-SPLIT"),
        }
        banned = ("after estimates were read", "after seeing results",
                  "after the d1 estimates", "formulated after results",
                  "formulated after", "result-driven hypothesis",
                  "result-informed", "data-driven hypothesis",
                  "not preregistered", "post-diagnostic", "post hoc", "post-hoc")
        for where, blk in blocks.items():
            low = blk.lower()
            for phrase in banned:
                assert phrase not in low, f"{phrase!r} in {where}"

    def test_legitimate_unrelated_post_hoc_labels_survive(self):
        """The correction above must not have scrubbed other analyses' labels."""
        dec = _doc("decisions_sq4.md")
        pre = _doc("preregistration_sq4.md")
        readiness = _doc("FINAL_ANALYSIS_READINESS_DIAGNOSTIC.md")
        assert "post-hoc companion statistics" in dec        # H8a companions
        assert "post-diagnostic author decision" in dec      # Duan-rejection entry
        assert "post-hoc" in pre                             # the general labelling rule
        assert "post-hoc" in readiness                       # H8a-4 / H8a-8 audit rows

    def test_h6_split_into_three_with_explicit_status(self):
        """The HISTORICAL D-H6-SPLIT entry, preserved verbatim.

        It recorded a three-way split, and it must keep recording one: the
        2026-08-13 removal of H6c from the primary structure is a LATER entry
        (D-H6C-APPENDIX), not an edit to this one. `decisions_sq4.md` is
        append-only, and rewriting this entry to look as though H6c never
        existed would destroy the analysis trail. The FINAL thesis-facing
        structure — H6a and H6b only — is asserted in
        tests/test_sq3_appendix_fiar_decomposition.py.
        """
        dec = _doc("decisions_sq4.md")
        blk = _entry(dec, "## D-H6-SPLIT")
        for h in ("H6a", "H6b", "H6c"):
            assert h in blk, h
        assert blk.count("NOT CONFIRMATORY") >= 3
        assert "PRIMARY · ASSOCIATIONAL · NOT CONFIRMATORY" in blk
        assert "DESCRIPTIVE / DIRECTIONAL" in blk

    def test_h7a_remains_the_only_confirmatory_test(self):
        dec = _doc("decisions_sq4.md")
        pre = _doc("preregistration_sq4.md")
        assert "H7a remains the single confirmatory test" in dec
        # the preregistered confirmatory label is untouched
        assert "### H7a — CONFIRMATORY, directional" in pre
        assert "Holm family of size 1" in dec or "Holm family of size 1" in pre

    def test_no_causal_language_in_the_h6_block(self):
        """Causal ASSERTIONS are banned; explicit denials of them are required.

        A naive substring scan would flag the sentence that says the controls
        are NOT mediators, which is exactly the wording we want, so the denials
        are stripped before scanning.
        """
        dec = _doc("decisions_sq4.md")
        blk = _entry(dec, "## D-H6-SPLIT").lower()
        for denial in ("not mediators", "not a mediator", "identifies no mechanism",
                       "not causal effects", "not a decomposition of\na causal effect"):
            blk = blk.replace(denial, " ")
        for banned in ("causes ", "causal effect of poverty", "mediator",
                       "identifies the mechanism", "reduces coverage",
                       "leads to lower", "because of poverty"):
            assert banned not in blk, banned
        full = _entry(dec, "## D-H6-SPLIT").lower()
        assert "associational" in full
        assert "not mediators" in full and "identifies no mechanism" in full

    def test_both_sq4_lead_formulations_are_recorded(self):
        dec = _doc("decisions_sq4.md")
        blk = _entry(dec, "## D-H6-SPLIT")
        assert "PREREGISTERED" in blk and "FINAL THESIS FORMULATION" in blk
        assert "post-RR2.0 premium burden" in blk          # historical
        assert "observed NFIP market presence, insurance protection" in blk  # final

    def test_ape_units_documented_in_percentage_points(self):
        dec = _doc("decisions_sq4.md")
        blk = _entry(dec, "## D-H6-SPLIT")
        assert "−0.378" in blk or "-0.378" in blk
        assert "−3.783" in blk or "-3.783" in blk
        assert "percentage points" in blk
        # the raw probability value must never be called percentage points
        assert "0.03783 percentage points" not in blk

    def test_d1_method_decisions_are_recorded(self):
        dec = _doc("decisions_sq4.md")
        blk = _entry(dec, "## D-H6-SPLIT")
        for token in ("poverty functional form", "linear", "log_owner_occ",
                      "log1p(FLOOD_EALT)", "State FE", "county-clustered",
                      "statsmodels", "binomial logit", "average partial effect",
                      "log-OLS", "exact multiplicative association"):
            assert token in blk, token
        for token in ("Duan", "smearing", "retransformation", "combined P×M"):
            assert token in blk, token

    def test_sample_split_documented_as_closed(self):
        dec = _doc("decisions_sq4.md")
        assert ("it is not an unresolved sample\n> selection decision." in dec
                or "not an unresolved sample selection decision" in dec)


class TestContentsTakeupIsPending:
    """The Section-1.4 contents fit must not read as a finished primary result.

    RENAMED IN SPIRIT ON 2026-08-13, not in name: the specification review
    CLOSED that day and the outcome now has an approved model — the Contents
    coverage share block in 12 (fractional logit, D1 B1 controls). What these
    tests still guard is the thing they always guarded: the Section-1.4 OLS on
    the LEGACY control set must never be presented as that result. Its status
    moved from PENDING to SUPERSEDED, which is a stronger statement, not a
    weaker one. The class name is left alone to keep the history greppable.
    """

    def test_status_is_superseded_not_primary_and_no_longer_pending(self):
        assert eq.PENDING_SPEC_REVIEW_METRICS == (), (
            "nothing is pending a model-family decision since 2026-08-13")
        assert eq._metric_status("contents_takeup") == \
            "SUPERSEDED_BY_CONTENTS_COVERAGE_SHARE"
        assert "contents_takeup" in eq.SUPERSEDED_BY_CCS

    def test_no_section_1_4_outcome_is_primary(self):
        for name, *_ in eq.PRIMARY_OLS_METRICS:
            assert eq._metric_status(name) != "PRIMARY", (
                f"{name} would be presented as a final primary result")

    def test_status_column_says_pending(self, synth):
        du = synth.copy()
        du["owner_share"] = 0.6
        du["mortgage_share"] = 0.5
        du["log_pop"] = np.log1p(3000.0)
        du["contents_takeup"] = np.clip(du["poverty_pct"] / 2.0, 0, 100)
        sd = pd.get_dummies(du["state_fips"], prefix="state", drop_first=True)
        res = eq.compute_primary_poverty_models(du, sd, eq.PRIMARY_OLS_METRICS)
        # PENDING until 2026-08-13, SUPERSEDED since: the outcome gained an
        # approved model (the Contents coverage share block) and this
        # legacy-control OLS of it is not that model.
        assert (res["individual"]["status"]
                == "SUPERSEDED_BY_CONTENTS_COVERAGE_SHARE").all()

    def test_console_marks_section_1_4_pending(self):
        src = _SOURCE[_SOURCE.index("def _print_poverty_gradient"):]
        src = src[:src.index("\ndef ")]
        assert "PENDING_LABEL" in src
        assert "NOT a final primary result" in src

    def test_final_summary_reports_the_contract_term_status_explicitly(self):
        """UPDATED 2026-08-14. The summary used to name PENDING_LABEL because
        contract-term estimands were awaiting a decision. All four have now
        been decided, so it counts the three status buckets instead — the same
        guarantee (the reader is told where each estimand stands) expressed
        against the architecture that actually exists."""
        src = _SOURCE[_SOURCE.index("def print_final_summary"):]
        src = src[:src.index("\ndef ")]
        for name in ("FITTED_CONTRACT_TERM_ESTIMANDS",
                     "DESCRIPTIVE_CONTRACT_TERM_ESTIMANDS",
                     "PENDING_CONTRACT_TERM_ESTIMANDS"):
            assert name in src, name
        assert "Contract-term / composition:" not in src

    def test_only_the_approved_share_estimator_exists(self):
        """SUPERSEDED ASSERTION, kept as a record of what changed.

        Until 2026-08-13 no share-specific estimator was allowed in 12, because
        none was approved. The author then selected the Papke-Wooldridge
        fractional logit for the contents coverage share, and 12 owns it (12b
        imports 12, so the shared definition has to live here). The OTHER
        candidate families were not selected and must still be absent.
        """
        code = TestNoRetransformation._code_only(_SOURCE)
        assert "_frac_logit" in code
        for banned in ("betareg", "beta_regression", "fracreg"):
            assert banned not in code, banned


class TestContractTermStillPending:
    def test_no_contract_term_estimand_is_pending_any_more(self):
        """RENAMED IN SPIRIT, kept in place: the class asserts the state of the
        contract-term map, and since 2026-08-14 that state is 'all decided'.

        The Section-1.4 tract-total METRICS are still not the contract terms —
        that part has not changed and is asserted below."""
        assert len(eq.CONTRACT_TERM_ESTIMANDS) == 4
        assert len(eq.PENDING_CONTRACT_TERM_ESTIMANDS) == 0
        # no contract-term estimand is a Section-1.4 METRICS outcome
        fitted = {m[0] for m in eq.METRICS}
        for _label, col, _status, _where in eq.CONTRACT_TERM_ESTIMANDS:
            assert col not in fitted, f"{col} must not be a Section-1.4 metric"

    def test_documented_as_pending_in_the_decision_record(self):
        dec = _doc("decisions_sq4.md")
        blk = _entry(dec, "## D-H6-SPLIT")
        assert "per-policy" in blk.lower()
        assert "not fitted" in blk.lower()

    def test_superseded_outcomes_remain_non_primary(self):
        assert eq._metric_status("total_coverage") == "SUPERSEDED_BY_D1"
        for m in ("building_ded", "contents_ded", "combined_ded"):
            assert eq._metric_status(m) == "NOT_CONTRACT_TERM_ESTIMAND"
        names = [m[0] for m in eq.PRIMARY_OLS_METRICS]
        assert "total_coverage" not in names
        assert not set(names) & set(eq.NOT_CONTRACT_TERM_METRICS)


# =============================================================
# save_primary_outputs — the path the smoke run actually failed on
# =============================================================
# The 2026-08-13 smoke run finished every calculation and then raised
#   TypeError: string indices must be integers, not 'str'
# at `legacy["individual"]`, because a pre-existing loop over deprecated
# FILENAMES inside save_primary_outputs rebound the `legacy` PARAMETER to a
# string. Nothing exercised the save layer, so every focused test passed. These
# tests exercise it.

def _mini_models(n: int = 240, seed: int = 3):
    """Two compute_primary_poverty_models results (surviving + superseded)."""
    rng = np.random.default_rng(seed)
    states = np.array(["01", "12", "48"])[np.arange(n) % 3]
    county = np.char.add(states, np.char.zfill(
        ((np.arange(n) // 3) % 6 * 2 + 1).astype(str), 3))
    du = pd.DataFrame({
        "fips": np.char.add(county, np.char.zfill((np.arange(n) + 1).astype(str), 6)),
        "state_fips": states,
        "poverty_pct": rng.uniform(1, 55, n),
        "owner_share": rng.uniform(.2, .9, n),
        "mortgage_share": rng.uniform(.3, .9, n),
        "flood_eal": np.log1p(rng.gamma(2.0, 3e5, n)),
        "log_pop": np.log1p(rng.uniform(500, 8000, n)),
        "cov_sum_y1": rng.gamma(2.0, 4e5, n),
        "ded_b_sum_y1": rng.gamma(2.0, 4e3, n),
        "ded_c_sum_y1": rng.gamma(2.0, 2e3, n),
        "ded_k_sum_y1": rng.gamma(2.0, 6e3, n),
        "share_contents_y1": rng.uniform(0, 1, n),
    })
    for name, col, kind, _lbl in eq.METRICS:
        if col not in du.columns:
            continue
        du[name] = (np.log1p(du[col]) if kind == "log1p" else du[col] * 100.0)
    sd = pd.get_dummies(du["state_fips"], prefix="state", drop_first=True)
    return (eq.compute_primary_poverty_models(du, sd, eq.PRIMARY_OLS_METRICS),
            eq.compute_primary_poverty_models(du, sd, eq.LEGACY_TRACT_TOTAL_METRICS))


def _stub_sections():
    """The other blocks save_primary_outputs writes unconditionally."""
    empty = pd.DataFrame({"x": [1]})
    count_res = {"sample_summary": empty, "distribution": empty,
                 "coeffs": empty, "effects": empty, "joint": {"p": 0.1}}
    extreme = {"extreme": empty, "top_poverty": empty, "geo": empty}
    return count_res, extreme


@pytest.fixture
def redirected_outputs(tmp_path, monkeypatch):
    """Point every write target at tmp_path — nothing may touch output/."""
    prim = tmp_path / "primary"
    prim.mkdir(parents=True)
    monkeypatch.setattr(eq, "PRIM_DIR", str(prim))
    monkeypatch.setattr(eq, "TAB_DIR", str(tmp_path))
    return prim


class TestSavePrimaryOutputs:
    def test_superseded_table_is_written_without_typeerror(
            self, redirected_outputs, tmp_path):
        """The exact call shape that failed in the author's smoke run."""
        models, legacy = _mini_models()
        _c, _e = _stub_sections()
        paths = eq.save_primary_outputs(
            income_groups=pd.DataFrame(), high_flood_gap=pd.DataFrame(),
            models=models, count_res=_c, extreme=_e,
            log_path=str(tmp_path / "log.txt"), legacy_models=legacy)
        out = redirected_outputs / f"01_superseded_tract_total_models_{eq.YEAR}.csv"
        assert out.exists(), "the superseded provenance table was not written"
        got = pd.read_csv(out)
        assert set(got["metric"]) == {m[0] for m in eq.LEGACY_TRACT_TOTAL_METRICS}
        assert any("superseded" in k.lower() for k in paths)

    def test_the_deprecated_filename_loop_cannot_rebind_the_argument(self):
        """Regression guard on the actual defect: no loop inside the function
        may bind a name that is also one of its parameters."""
        import ast
        import inspect
        tree = ast.parse(inspect.getsource(eq.save_primary_outputs))
        fn = tree.body[0]
        params = {a.arg for a in fn.args.args} | {a.arg for a in fn.args.kwonlyargs}
        bound = set()
        for node in ast.walk(fn):
            if isinstance(node, ast.For):
                for t in ast.walk(node.target):
                    if isinstance(t, ast.Name):
                        bound.add(t.id)
        clash = params & bound
        assert not clash, (
            f"loop variable(s) {sorted(clash)} shadow a parameter of "
            "save_primary_outputs — this is exactly the 2026-08-13 smoke failure")

    def test_status_columns_survive_the_round_trip(self, redirected_outputs, tmp_path):
        models, legacy = _mini_models()
        _c, _e = _stub_sections()
        eq.save_primary_outputs(
            income_groups=pd.DataFrame(), high_flood_gap=pd.DataFrame(),
            models=models, count_res=_c, extreme=_e,
            log_path=str(tmp_path / "log.txt"), legacy_models=legacy)
        prim = pd.read_csv(redirected_outputs / f"01_primary_poverty_models_{eq.YEAR}.csv")
        sup = pd.read_csv(redirected_outputs
                          / f"01_superseded_tract_total_models_{eq.YEAR}.csv")
        assert (prim["status"] == "SUPERSEDED_BY_CONTENTS_COVERAGE_SHARE").all()
        assert set(sup["status"]) == {"SUPERSEDED_BY_D1", "NOT_CONTRACT_TERM_ESTIMAND"}
        assert (sup.loc[sup["metric"] == "total_coverage", "superseded_by"]
                .str.contains("D1 Part 2").all())

    def test_compat_copy_keeps_the_figure_metric_set(self, redirected_outputs, tmp_path):
        """13_figures indexes equity_individual by a hard-coded 5-metric order."""
        models, legacy = _mini_models()
        _c, _e = _stub_sections()
        eq.save_primary_outputs(
            income_groups=pd.DataFrame(), high_flood_gap=pd.DataFrame(),
            models=models, count_res=_c, extreme=_e,
            log_path=str(tmp_path / "log.txt"), legacy_models=legacy)
        comp = pd.read_csv(tmp_path / f"equity_individual_{eq.YEAR}.csv")
        assert {"total_coverage", "building_ded", "contents_ded", "combined_ded",
                "contents_takeup"} <= set(comp["metric"])
        assert "status" in comp.columns

    def test_a_non_dict_argument_fails_with_a_named_error(
            self, redirected_outputs, tmp_path):
        """The contract check must name the offender instead of raising a bare
        TypeError deep inside the writer."""
        models, _legacy = _mini_models()
        _c, _e = _stub_sections()
        with pytest.raises(TypeError, match="legacy_models"):
            eq.save_primary_outputs(
                income_groups=pd.DataFrame(), high_flood_gap=pd.DataFrame(),
                models=models, count_res=_c, extreme=_e,
                log_path=str(tmp_path / "log.txt"),
                legacy_models="01_some_file.csv")       # the smoke-run symptom

    def test_d1_outputs_are_unaffected(self, redirected_outputs, tmp_path, synth):
        d1 = eq.compute_d1_section(synth)
        models, legacy = _mini_models()
        _c, _e = _stub_sections()
        eq.save_primary_outputs(
            income_groups=pd.DataFrame(), high_flood_gap=pd.DataFrame(),
            models=models, count_res=_c, extreme=_e,
            log_path=str(tmp_path / "log.txt"), legacy_models=legacy, d1=d1)
        for stem in ("03_d1_sample", "03_d1_part1_presence_logit",
                     "03_d1_part2_coverage_log_ols"):
            assert (redirected_outputs / f"{stem}_{eq.YEAR}.csv").exists(), stem
        p1 = pd.read_csv(redirected_outputs
                         / f"03_d1_part1_presence_logit_{eq.YEAR}.csv")
        assert "poverty_ape_pp_per_10pp" in p1.columns
        assert "ape_unit_reported" in p1.columns


# =============================================================
# Post-D1 primary/robustness architecture alignment (2026-08-13)
# =============================================================
# The robustness layer predates D1. These tests hold the two files to the
# committed architecture: Section 1.3 and Section D1 are primary, Section 1.4 is
# a pending diagnostic, and nothing in 12b may present a superseded or pending
# model as robustness of a current primary.

_RB_SRC_PATH = os.path.join(_SRC, "11b_SQ3_robustness.py")
with open(_RB_SRC_PATH, encoding="utf-8") as _fh:
    _RB_SOURCE = _fh.read()


@pytest.fixture(scope="module")
def rb():
    spec = importlib.util.spec_from_file_location(
        "sq4_robustness_arch", _RB_SRC_PATH)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sq4_robustness_arch"] = mod
    spec.loader.exec_module(mod)
    return mod


def _synth_1_4(n: int = 240, seed: int = 7) -> pd.DataFrame:
    """Frame carrying every METRICS outcome plus the legacy control set."""
    rng = np.random.default_rng(seed)
    states = np.array(["01", "12", "48"])[np.arange(n) % 3]
    county = np.char.add(states, np.char.zfill(
        ((np.arange(n) // 3) % 6 * 2 + 1).astype(str), 3))
    du = pd.DataFrame({
        "fips": np.char.add(county, np.char.zfill((np.arange(n) + 1).astype(str), 6)),
        "state_fips": states,
        "poverty_pct": rng.uniform(1, 55, n),
        "owner_share": rng.uniform(.2, .9, n),
        "mortgage_share": rng.uniform(.3, .9, n),
        "flood_eal": np.log1p(rng.gamma(2.0, 3e5, n)),
        "log_pop": np.log1p(rng.uniform(500, 8000, n)),
        "n_policies_y1": rng.gamma(2.0, 15.0, n),
        "cov_sum_y1": rng.gamma(2.0, 4e5, n),
        "ded_b_sum_y1": rng.gamma(2.0, 4e3, n),
        "ded_c_sum_y1": rng.gamma(2.0, 2e3, n),
        "ded_k_sum_y1": rng.gamma(2.0, 6e3, n),
        "share_contents_y1": rng.uniform(0, 1, n),
        "population": rng.uniform(500, 8000, n),
    })
    for name, col, kind, _lbl in eq.METRICS:
        du[name] = np.log1p(du[col]) if kind == "log1p" else du[col] * 100.0
    return du


class TestNoCurrentPrimarySection14:
    def test_no_section_1_4_outcome_is_current_primary(self):
        for name, *_ in eq.PRIMARY_OLS_METRICS:
            assert eq._metric_status(name) != "PRIMARY", name

    def test_module_docstring_does_not_call_section_1_4_primary(self):
        head = _SOURCE[:_SOURCE.index('"""', 3)]
        assert "Section 1.4 is NOT a primary inferential block" in head
        assert "(b) Section D1" in head, "D1 must be named as a primary block"
        for stale in ("five primary outcomes", "five continuous/share outcomes",
                      "the primary pooled model covers the FIVE"):
            assert stale not in _SOURCE, stale

    def test_pooled_docstrings_do_not_claim_a_five_outcome_primary_family(self):
        import inspect
        for fn in (eq.compute_pooled_model, eq._combined_design):
            doc = inspect.getdoc(fn) or ""
            assert "five outcomes" not in doc, fn.__name__
            assert "FIVE continuous" not in doc, fn.__name__


class TestApeUnitsDocumented:
    def test_module_header_reports_percentage_points(self):
        head = _SOURCE[:_SOURCE.index('"""', 3)]
        assert "PERCENTAGE POINTS" in head
        assert "average partial effect in probability points" not in head

    def test_part1_docstring_names_both_scales(self):
        import inspect
        doc = inspect.getdoc(eq.compute_d1_part1) or ""
        assert "probability\n               (0-1) scale" in doc or "(0-1)" in doc
        assert "percentage points" in doc


class TestSection13UniverseDocumented:
    def test_section_1_3_is_documented_as_including_zero_policy_tracts(self):
        assert "including zero-policy tracts" in _SOURCE
        # and main() must not call the observed-policy subset Section 1.3's sample
        assert "exactly the conditional sample of the Section 1.3 models" not in _SOURCE
        assert "Section 1.3 also models THIS" in _SOURCE

    def test_policy_count_sample_really_keeps_zero_policy_tracts(self):
        du = _synth_1_4()
        du.loc[du.index[:20], "n_policies_y1"] = 0.0
        du["income_group"] = np.array(["low", "medium", "high"])[np.arange(len(du)) % 3]
        du["nri_missing"] = 0.0
        du["owner_occupied"] = 500.0
        du["flood_eal_raw"] = np.expm1(du["flood_eal"])
        cs, excl = eq.prepare_policy_count_sample(du)
        assert excl["n_zero"] == 20
        assert (cs["n_policies_y1"] == 0).sum() == 20


class TestPooledPathHandlesEmpty:
    def test_primary_pooled_is_empty_under_the_current_architecture(self):
        du = _synth_1_4()
        sd = pd.get_dummies(du["state_fips"], prefix="state", drop_first=True)
        res = eq.compute_primary_poverty_models(du, sd)
        assert len(eq.PRIMARY_OLS_METRICS) == 1
        assert res["pooled"].empty

    def test_print_pooled_detail_does_not_crash_on_the_empty_frame(self, rb, capsys):
        """The exact 12b call that raised IndexError before this alignment."""
        du = _synth_1_4()
        sd = pd.get_dummies(du["state_fips"], prefix="state", drop_first=True)
        res = eq.compute_primary_poverty_models(du, sd)
        rb.print_pooled_detail(res["pooled"])          # must not raise
        out = capsys.readouterr().out
        assert "NOT APPLICABLE" in out

    def test_no_fake_one_outcome_pooled_synthesis_is_created(self, rb, capsys):
        du = _synth_1_4()
        sd = pd.get_dummies(du["state_fips"], prefix="state", drop_first=True)
        res = eq.compute_primary_poverty_models(du, sd)
        assert "average" not in set(res["pooled"].get("model", pd.Series(dtype=str)))
        rb.print_pooled_detail(res["pooled"])
        out = capsys.readouterr().out
        assert "AVERAGE effect" not in out, "an average across one outcome is not a synthesis"

    def test_r10_artefact_is_not_written_when_no_synthesis_exists(self):
        """12b must guard the r10 save, not write an empty results file."""
        blk = _RB_SOURCE[_RB_SOURCE.index("    paths = ["):]
        assert 'if not models["pooled"].empty:' in blk
        assert 'r10_pooled_consistency' in blk


class TestLegacyBlocksAreLabelled:
    def test_block_classification_exists(self):
        assert "BLOCK CLASSIFICATION" in _RB_SOURCE
        for tag in ("[PRIMARY ROBUSTNESS]", "[PENDING DIAGNOSTIC]",
                    "[LEGACY / SUPERSEDED]"):
            assert tag in _RB_SOURCE, tag

    def test_current_primary_robustness_blocks_are_marked(self):
        for blk in ("R12", "R13", "R15", "R18"):
            i = _RB_SOURCE.index(f"\n{blk}  ")
            assert "[PRIMARY ROBUSTNESS]" in _RB_SOURCE[i:i + 120], blk

    def test_legacy_section_1_4_batteries_are_not_called_primary_robustness(self):
        for blk in ("R1 ", "R2 ", "R3 ", "R4 ", "R8 ", "R9 "):
            i = _RB_SOURCE.index(f"\n{blk[:2]}   ")
            window = _RB_SOURCE[i:i + 140]
            assert "[LEGACY/PENDING]" in window, blk
            assert "[PRIMARY ROBUSTNESS]" not in window, blk

    def test_r5_is_not_presented_as_d1_evidence(self):
        i = _RB_SOURCE.index("\nR5   ")
        window = _RB_SOURCE[i:i + 400]
        assert "[SUPERSEDED]" in window
        assert "R18" in window, "must point at D1's actual robustness block"

    def test_legacy_pooled_model_still_labelled_legacy(self):
        assert "Legacy six-outcome pooled model" in _RB_SOURCE

    def test_d1_is_not_validated_by_the_old_section_1_4_specification(self):
        i = _RB_SOURCE.index("R1-R9 iterate the full METRICS list")
        window = _RB_SOURCE[i:i + 600]
        assert "NOT robustness of D1" in window
        assert "own R18" in window


class TestContentsTakeupFracLogitPending:
    """The fractional logit's status, before and after 2026-08-13.

    It was R6's pending-review diagnostic; it is now the APPROVED estimator for
    the contents coverage share, and it moved from 12b to 12 unchanged so both
    stages call one function. What must still be true is that R6's own row —
    the same estimator on the LEGACY control set — is not mistaken for the
    approved model. The class name is left alone to keep the history greppable.
    """

    def test_frac_logit_is_the_approved_estimator_and_lives_in_12(self, rb):
        import inspect
        doc = inspect.getdoc(eq._frac_logit) or ""
        assert "Papke" in doc and "Wooldridge" in doc
        assert "quasi" in doc.lower()
        # exact 0/1 are admitted, and the docstring says nothing may change that
        assert "EXACT 0 and EXACT 1" in doc
        assert "clips" in doc or "clip" in doc.lower()
        # 12b calls the identical function rather than keeping a second copy.
        # Compared by SOURCE, not by identity: the two test modules load 12
        # separately, so `rb._frac_logit is eq._frac_logit` is False for a
        # reason that has nothing to do with the code under test.
        assert inspect.getsource(rb._frac_logit) == inspect.getsource(eq._frac_logit)
        with io.open(_SRC_12B, encoding="utf-8") as fh:
            rb_text = fh.read()
        assert "_frac_logit       = _EQ._frac_logit" in rb_text
        assert rb_text.count("def _frac_logit(") == 0, (
            "12b must not keep a second fractional logit")

    def test_r6s_row_is_not_the_approved_model(self, rb):
        st = rb.metric_architecture_status("contents_takeup", "frac_logit")
        assert st["architecture_status"] == "superseded_diagnostic"
        assert "NOT the approved model" in st["architecture_note"]

    def test_contents_takeup_status_is_superseded_not_pending(self):
        assert eq._metric_status("contents_takeup") == \
            "SUPERSEDED_BY_CONTENTS_COVERAGE_SHARE"

    def test_the_selected_estimator_is_the_fractional_logit(self):
        """SUPERSEDED ASSERTION, kept as a record of what changed.

        Until 2026-08-13 this test asserted that 12 fit NO share-specific
        estimator, because none was approved. One now is: the author selected
        the Papke-Wooldridge fractional logit for the contents coverage share,
        and 12 owns the estimator (12b imports 12, so the shared definition has
        to live here). Beta regression and the other candidate families were NOT
        selected and must still be absent.
        """
        code = TestNoRetransformation._code_only(_SOURCE)
        assert "_frac_logit" in code, (
            "the approved fractional logit must be implemented in 12")
        for banned in ("betareg", "beta_regression", "fracreg"):
            assert banned not in code, banned


class TestFigureContractPreserved:
    def test_legacy_figure_metric_set_is_named_and_five_outcomes(self):
        names = [m[0] for m in eq.LEGACY_FIGURE_METRICS]
        assert names == ["total_coverage", "building_ded", "contents_ded",
                         "combined_ded", "contents_takeup"]
        assert "n_policies" not in names

    def test_combined_diagnostics_passes_the_metric_set_explicitly(self, rb):
        import inspect
        src = inspect.getsource(rb.collect_combined_diagnostics)
        assert "_EQ.LEGACY_FIGURE_METRICS" in src, (
            "must not inherit the _combined_design default, whose meaning changed")
        assert "LEGACY / FIGURE COMPATIBILITY ONLY" in src

    def test_combined_diagnostics_still_stacks_five_metrics(self, rb):
        du = _synth_1_4()
        sd = pd.get_dummies(du["state_fips"], prefix="state", drop_first=True)
        cd = rb.collect_combined_diagnostics(du, sd)
        assert set(cd["metric"]) == {m[0] for m in eq.LEGACY_FIGURE_METRICS}
        assert len(cd) == 5 * len(du)

    def test_the_figure_metric_order_is_still_satisfiable(self):
        """13_figures indexes equity_individual by this order.

        Pinned against the figure stage's own constant since 2026-08-17, rather
        than against a source string. The stage used to carry ONE five-metric
        list named _EQ_ORDER and read both equity tables through it, which raised
        KeyError on the four-metric pooled family and took all eleven equity
        figures down. It now names the two vocabularies separately, so this
        checks both against the two producer lists they correspond to.
        """
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "figures_for_d1_contract", os.path.join(_SRC, "13_figures.py"))
        figures = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(figures)

        assert tuple(figures.EQUITY_INDIVIDUAL_METRICS) == tuple(
            m[0] for m in eq.LEGACY_FIGURE_METRICS)
        assert set(figures.EQUITY_INDIVIDUAL_METRICS) == {
            "total_coverage", "building_ded", "contents_ded",
            "combined_ded", "contents_takeup"}
        # The pooled synthesis is a DIFFERENT, shorter vocabulary.
        assert tuple(figures.EQUITY_POOLED_METRICS) == tuple(
            m[0] for m in eq.LEGACY_TRACT_TOTAL_METRICS)
        assert "contents_takeup" not in figures.EQUITY_POOLED_METRICS
