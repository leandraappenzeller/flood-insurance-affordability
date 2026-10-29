"""Tests for the SQ3 outcomes, sample selection and MIS household count.

11_SQ3_equity.py estimates H4-H7 with standard statsmodels models. The
tests pin the parts of that stage that are this project's own: the
outcomes, the samples, the MIS household count, the model table, the
marginal effects and the diagnostics. The estimators themselves are
statsmodels' and are not re-tested.

Notes
-----
Synthetic data only; no file is read.
"""

from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
for _p in (_SRC, _ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import core_io  # noqa: E402

SQ3 = core_io.load_sibling("11_SQ3_equity.py", "_sq3_under_test")


# =============================================================
# OUTCOME CONSTRUCTION
# =============================================================

def _panel_row(p0, p1, cov0, cov1, dedb0, dedb1, ndb0, ndb1, sc0, sc1):
    """Return one tract's panel row for add_outcomes.

    Parameters
    ----------
    p0, p1 : float
        Policy counts in the base and the later year.
    cov0, cov1 : float
        Summed coverage in the two years.
    dedb0, dedb1 : float
        Summed building deductibles in the two years.
    ndb0, ndb1 : float
        Policies with a building deductible in the two years.
    sc0, sc1 : float
        Contents shares in the two years; NaN gives a contents count of 0.

    Returns
    -------
    dict
        Column name -> value, with the contents counts as share times
        policies.
    """
    return {"n_policies_y0": p0, "n_policies_y1": p1,
            "n_contents_y0": sc0 * p0 if not np.isnan(sc0) else 0.0,
            "n_contents_y1": sc1 * p1 if not np.isnan(sc1) else 0.0,
            "cov_sum_y0": cov0, "cov_sum_y1": cov1,
            "ded_b_sum_y0": dedb0, "ded_b_sum_y1": dedb1,
            "n_ded_b_y0": ndb0, "n_ded_b_y1": ndb1,
            "share_contents_y0": sc0, "share_contents_y1": sc1}


class TestChangeMarginsAreOrientedAdverse:

    def test_a_tract_that_loses_a_quarter_of_its_policies_has_cer_a_quarter(self):
        t = SQ3.add_outcomes(pd.DataFrame([_panel_row(100, 75, 1e6, 7.5e5,
                                                       2e5, 1.5e5, 100, 75, .4, .4)]))
        assert t.loc[0, "CER"] == pytest.approx(0.25)

    def test_a_tract_that_gains_policies_has_negative_cer(self):
        t = SQ3.add_outcomes(pd.DataFrame([_panel_row(100, 120, 1e6, 1.2e6,
                                                       2e5, 2.4e5, 100, 120, .4, .4)]))
        assert t.loc[0, "CER"] < 0

    def test_cdi_is_the_relative_decline_in_mean_coverage(self):
        # mean coverage 10,000 -> 9,000 is a 10 % decline
        t = SQ3.add_outcomes(pd.DataFrame([_panel_row(100, 100, 1e6, 9e5,
                                                       2e5, 2e5, 100, 100, .4, .4)]))
        assert t.loc[0, "CDI"] == pytest.approx(0.10)

    def test_ctu_is_share_before_minus_share_after(self):
        t = SQ3.add_outcomes(pd.DataFrame([_panel_row(100, 100, 1e6, 1e6,
                                                       2e5, 2e5, 100, 100, .40, .35)]))
        assert t.loc[0, "CTU"] == pytest.approx(0.05)

    def test_dii_is_the_relative_rise_in_the_mean_building_deductible(self):
        # mean deductible 2,000 -> 2,200 is +10 %
        t = SQ3.add_outcomes(pd.DataFrame([_panel_row(100, 100, 1e6, 1e6,
                                                       2e5, 2.2e5, 100, 100, .4, .4)]))
        assert t.loc[0, "DII_building"] == pytest.approx(0.10)

    def test_a_zero_base_gives_nan_not_infinity(self):
        t = SQ3.add_outcomes(pd.DataFrame([_panel_row(0, 5, 0, 5e4,
                                                       0, 1e4, 0, 5, np.nan, .4)]))
        assert np.isnan(t.loc[0, "CER"])
        assert np.isnan(t.loc[0, "CDI"])
        assert not np.isinf(t[["CER", "CDI", "DII_building"]].to_numpy()).any()


# =============================================================
# SAMPLE SELECTION
# =============================================================

def _tract_table():
    """Return a four-tract SQ3 table with outcomes and owner counts.

    Returns
    -------
    pandas.DataFrame
        The output of build_tract_table and add_outcomes for two tracts
        in state 12 and two in state 48, with owner_occupied set by hand.
    """
    acs = pd.DataFrame({
        "fips11": ["12086000100", "12086000200", "48201000100", "48201000200"],
        "state_fips": ["12", "12", "48", "48"],
        "county_fips": ["086", "086", "201", "201"],
        "poverty_total": [1000.0, 1000.0, 1000.0, 0.0],
        "below_poverty": [100.0, 300.0, 50.0, 0.0],
    })
    race = pd.DataFrame({
        "fips11": acs["fips11"],
        "black_nh_share": [.1, .5, .2, .3], "hispanic_share": [.2, .2, .5, .1],
        "asian_nh_share": [.05, .05, .05, .05], "other_share": [.05, .05, .05, .05],
    })
    dyn = pd.DataFrame({
        "fips11_2020": ["12086000100", "48201000100", "48201000200"],
        "n_policies_y0": [100.0, 50.0, 3.0], "n_policies_y1": [90.0, 0.0, 6.0],
        "n_contents_y0": [40.0, 15.0, 0.6], "n_contents_y1": [36.0, 0.0, 1.8],
        "cov_sum_y0": [1e6, 5e5, 3e4], "cov_sum_y1": [9e5, 0.0, 6e4],
        "ded_b_sum_y0": [2e5, 1e5, 6e3], "ded_b_sum_y1": [1.8e5, 0.0, 1.2e4],
        "n_ded_b_y0": [100.0, 50.0, 3.0], "n_ded_b_y1": [90.0, 0.0, 6.0],
        "share_contents_y0": [.4, .3, .2], "share_contents_y1": [.4, np.nan, .3],
        "in_cer_sample": [True, True, False], "in_cdidii_sample": [True, False, False],
    })
    analysis = ["12086000100", "48201000100", "48201000200"]
    # 2024 in-force counts per code (policy_counts_2024): 12086000200 holds 3
    # policies and is outside the FIAR set; 48201000100 holds none.
    counts = pd.DataFrame({"fips11": ["12086000100", "12086000200", "48201000200"],
                           "n_policies": [90, 3, 6]})
    t = SQ3.add_outcomes(SQ3.build_tract_table(acs, race, dyn, analysis, counts))
    t["owner_occupied"] = [400.0, 250.0, 300.0, 0.0]
    return t


class TestSampleSelection:

    def test_every_acs_tract_is_kept_and_poverty_is_a_rate(self):
        t = _tract_table()
        assert len(t) == 4
        assert t.set_index("fips11").loc["12086000200", "poverty"] == pytest.approx(0.3)
        assert np.isnan(t.set_index("fips11").loc["48201000200", "poverty"])

    def test_county_is_the_five_digit_fips_not_the_three_digit_code(self):
        t = _tract_table()
        assert set(t["county"]) == {"12086", "48201"}

    def test_has_policy_is_any_2024_policy_and_the_fiar_sample_keeps_its_rule(self):
        t = _tract_table().set_index("fips11")
        assert t.loc["12086000100", "has_policy"] == 1      # 90 policies
        assert t.loc["48201000100", "has_policy"] == 0      # no 2024 policy
        assert t.loc["12086000200", "has_policy"] == 1      # 3 policies, not in the set
        # in_fiar_sample: in the FIAR set AND a 2024 policy in dyn_panel_tract
        assert bool(t.loc["12086000100", "in_fiar_sample"])
        assert not bool(t.loc["48201000100", "in_fiar_sample"])
        assert not bool(t.loc["12086000200", "in_fiar_sample"])
        assert bool(t.loc["48201000200", "in_fiar_sample"])

    def test_a_tract_with_three_policies_is_insured_but_outside_the_fiar_sample(self):
        t = _tract_table()
        h4a = SQ3.select_sample(t, "owner_units").set_index("fips11")
        observed = set(SQ3.select_sample(t, "observed")["fips11"])
        assert h4a.loc["12086000200", "has_policy"] == 1
        assert "12086000200" not in observed
        # owner_occupied = 0 puts a tract outside H4a / H6a, though it is observed
        assert "48201000200" not in h4a.index and "48201000200" in observed
        assert observed == {"12086000100", "48201000200"}

    def test_the_change_samples_follow_the_pipeline_flags(self):
        t = _tract_table()
        assert set(SQ3.select_sample(t, "cer")["fips11"]) == {"12086000100", "48201000100"}
        assert set(SQ3.select_sample(t, "cdidii")["fips11"]) == {"12086000100"}
        assert len(SQ3.select_sample(t, "owner_units")) == 3

    def test_an_unknown_sample_name_raises(self):
        with pytest.raises(ValueError):
            SQ3.select_sample(_tract_table(), "everything")


# =============================================================
# MIS: THE HOUSEHOLD COUNT
# =============================================================

def _fiar24_two_tracts():
    """Return two tracts on which the tract and household rules disagree.

    Returns
    -------
    pandas.DataFrame
        Tracts A and B with FIAR_median, median_premium and one hh_ column
        per bracket.

    Notes
    -----
    At the threshold 0.02: tract A has a median FIAR of 0.015 and all 100
    households in a bracket whose own FIAR is 0.030, so the household rule
    flags 100 households the tract rule misses. Tract B has a median FIAR
    of 0.030 and all 50 households at 0.010, so the tract rule wrongly
    flags 50. The household FIAR is median_premium over the bracket
    midpoint: 1,650 / 55,000 = 0.030 and 1,750 / 175,000 = 0.010.
    """
    rows = []
    for fips, fm, hh_b, mp, n in (("A", 0.015, "50k_60k", 1650.0, 100.0),
                                  ("B", 0.030, "150k_200k", 1750.0, 50.0)):
        r = {"fips11": fips, "FIAR_median": fm, "median_premium": mp}
        for b in SQ3.BRACKETS:
            r[f"hh_{b}"] = n if b == hh_b else 0.0
        rows.append(r)
    return pd.DataFrame(rows)


class TestMisCountsHouseholdsInBothDirections:

    def test_missed_and_wrongly_flagged_are_counted_separately(self):
        mis = SQ3.misclassification(_fiar24_two_tracts(), grid=(0.02,))
        row = mis.iloc[0]
        assert row["households_total"] == 150.0
        assert row["hh_burdened_tract_rule"] == 50.0
        assert row["hh_burdened_household_rule"] == 100.0
        assert row["hh_missed"] == 100.0
        assert row["hh_wrongly_flagged"] == 50.0
        assert row["hh_net_difference"] == -50.0

    def test_the_net_hides_the_disagreement(self):
        row = SQ3.misclassification(_fiar24_two_tracts(), grid=(0.02,)).iloc[0]
        disagreement = row["hh_missed"] + row["hh_wrongly_flagged"]
        assert abs(row["hh_net_difference"]) < disagreement

    def test_shares_sum_to_the_counts(self):
        row = SQ3.misclassification(_fiar24_two_tracts(), grid=(0.02,)).iloc[0]
        assert row["share_missed"] == pytest.approx(100 / 150)
        assert row["share_wrongly_flagged"] == pytest.approx(50 / 150)

    def test_one_row_per_threshold_in_the_grid(self):
        mis = SQ3.misclassification(_fiar24_two_tracts())
        assert list(mis["threshold"]) == list(SQ3.BURDEN_GRID)


# =============================================================
# THE MODEL TABLE
# =============================================================

class TestTheModelTable:

    def test_fourteen_primary_models(self):
        """H4a-d, H5a-d, H6a-d and H7a/H7b; EXIT is a robustness check of H5a."""
        hyps = [m[0] for m in SQ3.MODELS if SQ3.role(m[0]) == "primary"]
        assert len(hyps) == 14
        assert sorted(h[:2] for h in hyps) == (["H4"] * 4 + ["H5"] * 4 + ["H6"] * 4
                                               + ["H7"] * 2)
        assert {m[0] for m in SQ3.MODELS if SQ3.role(m[0]) == "robustness"} == {
            "EXIT", "EXIT-nosize", "EXIT-2"}
        assert len({m[0] for m in SQ3.MODELS}) == len(SQ3.MODELS)

    def test_the_change_margins_are_ols_and_the_shares_fractional(self):
        by = {m[0]: m for m in SQ3.MODELS}
        assert all(by[h][4] == "ols" for h in ("H5a", "H5b", "H5c", "H5d"))
        assert by["H4c"][4] == "fractional" and by["H6c"][4] == "fractional"
        assert by["H4a"][4] == "binomial" and by["H6a"][4] == "binomial"

    def test_h6_uses_four_shares_with_white_nh_omitted(self):
        for h in ("H6a", "H6b", "H6c", "H6d"):
            xs = dict((m[0], m[3]) for m in SQ3.MODELS)[h]
            assert len(xs) == 4 and "white_nh_share" not in xs

    def test_fit_model_refuses_a_share_outside_the_unit_interval(self):
        d = pd.DataFrame({"county": ["a"] * 200, "y": np.linspace(-0.1, 1.0, 200),
                          "x": np.linspace(0, 1, 200)})
        res, why = SQ3.fit_model(d, "y", ("x",), "fractional")
        assert res is None and "outside" in why

    def test_state_fixed_effects_are_one_joint_row(self):
        rng = np.random.default_rng(1)
        n = 900
        d = pd.DataFrame({"county": [f"{i % 60:05d}" for i in range(n)],
                          "state": [f"{i % 6:02d}" for i in range(n)],
                          "x": rng.normal(size=n), "c": rng.normal(size=n)})
        d["y"] = 1.0 + 0.3 * d["x"] + 0.2 * d["c"] + d["state"].astype(int) \
            + rng.normal(size=n)
        (res, frame, g), why = SQ3.fit_model(d, "y", ("x",), "ols", ("c",), "state")
        assert why is None
        rows = SQ3.coefficient_rows("H", "l", "y", ("x",), "ols", res, len(frame),
                                    len(set(g)), ("c",))
        assert [r["term"] for r in rows] == ["const", "x", "c", "STATE_FE"]
        assert rows[-1]["p_two_sided"] < 0.05
        assert {r["spec"] for r in rows} == {"linear"}
        quad = SQ3.coefficient_rows("H", "l", "y", ("x",), "ols", res, len(frame),
                                    len(set(g)), ("c",), "quadratic")
        assert {r["spec"] for r in quad} == {"quadratic"}
        # the 95 % CI is the fit's own conf_int, normal as its p; none on Wald rows
        ci = np.asarray(res.conf_int(alpha=0.05))
        for j, r in enumerate(rows[:3]):
            assert (r["ci95_low"], r["ci95_high"]) == pytest.approx(tuple(ci[j]))
            assert r["ci95_low"] == pytest.approx(r["coef"] - 1.959964 * r["se"])
            assert (r["ci95_low"] > 0 or r["ci95_high"] < 0) == (r["p_two_sided"] < 0.05)
        assert np.isnan(rows[-1]["ci95_low"]) and np.isnan(rows[-1]["ci95_high"])

    def test_fit_model_returns_cluster_robust_results(self):
        rng = np.random.default_rng(0)
        d = pd.DataFrame({"county": [f"{i % 30:05d}" for i in range(600)],
                          "x": rng.normal(size=600)})
        d["y"] = 0.5 + 0.2 * d["x"] + rng.normal(size=600)
        (res, frame, groups), why = SQ3.fit_model(d, "y", ("x",), "ols")
        assert why is None
        assert res.cov_type == "cluster"
        assert len(frame) == 600 and len(set(groups)) == 30


# =============================================================
# MAX-COVERAGE SHARE, RESCUE EXCLUSION, MIS HOUSEHOLD FIAR
# =============================================================

class TestMaxCoverageShare:

    def test_the_share_is_coverage_over_the_regular_program_maximum(self):
        # two policies, one with contents: 250,000 * 2 + 100,000 * 1 = 600,000
        got = SQ3.max_coverage_share([300_000.0], [2.0], [1.0])
        assert got[0] == pytest.approx(0.5)
        assert SQ3.BLDG_MAX_USD == 250_000.0 and SQ3.CONT_MAX_USD == 100_000.0

    def test_a_share_above_one_stops_and_a_float_excess_is_clipped(self):
        with pytest.raises(ValueError, match="above 1"):
            SQ3.max_coverage_share([250_000.0 * (1 + 1e-9)], [1.0], [0.0])
        ulp = np.nextafter(250_000.0, np.inf)
        got = SQ3.max_coverage_share([ulp], [1.0], [0.0])
        assert got[0] == 1.0
        assert SQ3.n_share_above_one(pd.DataFrame(
            {"cov_sum_y1": [ulp], "n_policies_y1": [1.0], "n_contents_y1": [0.0]}),
            "y1") == 1

    def test_the_change_is_positive_when_the_share_falls(self):
        t = SQ3.add_outcomes(pd.DataFrame([_panel_row(100, 100, 1e6, 5e5,
                                                       2e5, 2e5, 100, 100, .4, .4)]))
        assert t.loc[0, "max_share_y0"] > t.loc[0, "max_share_y1"]
        assert t.loc[0, "max_share_decline"] == pytest.approx(
            t.loc[0, "max_share_y0"] - t.loc[0, "max_share_y1"])
        assert t.loc[0, "max_share_decline"] > 0


class TestRescueSuccessorsLeaveH4a:

    def test_only_zero_policy_successors_are_dropped(self):
        t = SQ3.flag_rescue_successors(_tract_table(), {"48201000100", "12086000100"})
        h4a = set(SQ3.select_sample(t, "owner_units_excl")["fips11"])
        # 48201000100 has no policy and succeeds a carrying code: excluded;
        # 12086000100 holds 90 policies: kept although it is a successor
        assert h4a == {"12086000100", "12086000200"}
        assert len(SQ3.select_sample(t, "owner_units")) == 3


class TestMisHouseholdFiarIsMedianConsistent:

    def test_household_fiar_is_median_premium_over_the_bracket_midpoint(self):
        f = _fiar24_two_tracts().assign(mean_premium=99_999.0)
        for b in SQ3.BRACKETS:
            f[f"FIAR_hh_{b}"] = 9.9        # 09's mean-based column is not read
        fh = SQ3.household_fiar(f)
        j = list(SQ3.BRACKETS).index("50k_60k")
        assert fh.shape == (2, len(SQ3.BRACKETS))
        assert fh[0, j] == pytest.approx(1650.0 / 55_000.0)
        assert fh[1, list(SQ3.BRACKETS).index("150k_200k")] == pytest.approx(0.010)
        row = SQ3.misclassification(f, grid=(0.02,)).iloc[0]
        assert row["hh_missed"] == 100.0


# =============================================================
# AVERAGE MARGINAL EFFECTS OF THE LOGITS
# =============================================================

def _presence_frame(n=3000, seed=4):
    """Return synthetic tracts whose policy presence follows a logit.

    Parameters
    ----------
    n : int, default 3000
        Number of tracts, spread over 80 counties.
    seed : int, default 4
        Seed of the random generator.

    Returns
    -------
    pandas.DataFrame
        Columns county, poverty, log_owner_occ, flood_eal, has_policy and
        poverty_sq.
    """
    rng = np.random.default_rng(seed)
    d = pd.DataFrame({"county": [f"{i % 80:05d}" for i in range(n)],
                      "poverty": rng.uniform(0.0, 0.5, n),
                      "log_owner_occ": rng.normal(6.0, 1.0, n),
                      "flood_eal": rng.normal(8.0, 2.0, n)})
    eta = 0.5 - 3.0 * d["poverty"] + 0.4 * (d["log_owner_occ"] - 6) \
        + 0.2 * (d["flood_eal"] - 8)
    d["has_policy"] = (rng.random(n) < 1 / (1 + np.exp(-eta))).astype(float)
    d["poverty_sq"] = d["poverty"] ** 2
    return d


class TestMarginalEffects:

    def test_signs_follow_the_coefficients_and_poverty_is_a_pp_per_pp_effect(self):
        d = _presence_frame()
        (res, frame, g), why = SQ3.fit_model(d, "has_policy", ("poverty",), "binomial",
                                             SQ3.CONTROLS)
        assert why is None
        X = SQ3.design(frame, ("poverty",), SQ3.CONTROLS)[0]
        rows = SQ3.marginal_effect_rows("H4a", "linear", "has_policy", ("poverty",),
                                        res, X, len(frame), SQ3.CONTROLS)
        assert [r["term"] for r in rows] == ["poverty", *SQ3.CONTROLS]
        for j, r in enumerate(rows):
            assert np.sign(r["ame"]) == np.sign(res.params[j + 1])
        pov = rows[0]
        assert -1.0 < pov["ame"] < 0.0
        assert pov["scale"] == "pp of presence per pp of poverty share"
        # a log control is per log point: x 100 on the 0-1 dydx
        m = res.get_margeff(at="overall", method="dydx")
        assert rows[1]["ame"] == pytest.approx(100.0 * m.margeff[1])
        # the AME CI is get_margeff's conf_int, on the row's scale
        mci = np.asarray(m.conf_int(alpha=0.05))
        assert (pov["ci95_low"], pov["ci95_high"]) == pytest.approx(tuple(mci[0]))
        assert (rows[1]["ci95_low"], rows[1]["ci95_high"]) == pytest.approx(
            tuple(100.0 * mci[1]))
        assert pov["ci95_low"] == pytest.approx(pov["ame"] - 1.959964 * pov["se"])
        assert list(rows[0]) == [c for c in SQ3.AME_COLUMNS]

    def test_the_quadratic_total_effect_is_the_derivative_of_the_mean(self):
        d = _presence_frame()
        xs = ("poverty", "poverty_sq")
        (res, frame, g), why = SQ3.fit_model(d, "has_policy", xs, "binomial")
        X = SQ3.design(frame, xs)[0]
        ame, se = SQ3.quadratic_total_ame(res, X)
        h = 1e-5
        up, dn = X.copy(), X.copy()
        up[:, 1] += h
        up[:, 2] = up[:, 1] ** 2
        dn[:, 1] -= h
        dn[:, 2] = dn[:, 1] ** 2
        brute = float(np.mean(res.predict(up) - res.predict(dn)) / (2 * h))
        assert ame == pytest.approx(brute, rel=1e-4)
        assert se > 0
        rows = SQ3.marginal_effect_rows("H4a", "quadratic", "has_policy", xs, res, X,
                                        len(frame))
        assert [r["term"] for r in rows] == ["poverty"]
        assert rows[0]["scale"].endswith("total effect, linear + quadratic")
        assert rows[0]["ci95_low"] == pytest.approx(rows[0]["ame"] - 1.959964 * rows[0]["se"])
        assert rows[0]["ci95_high"] == pytest.approx(rows[0]["ame"] + 1.959964 * rows[0]["se"])


# =============================================================
# A DIAGNOSTIC THAT FAILS IS NAMED, A BUG RAISES
# =============================================================

class TestDiagnosticsNameTheirFailures:
    """A failing diagnostic is named and a programming error raises.

    A numerical failure (diagnostic_errors) leaves the check's numbers NaN
    and is named in diag_failures; any other exception raises.
    """

    @staticmethod
    def _fit():
        rng = np.random.default_rng(1)
        d = pd.DataFrame({"county": [f"{i % 20:05d}" for i in range(400)],
                          "x": rng.normal(size=400), "c": rng.normal(size=400)})
        d["y"] = 1.0 + 0.3 * d["x"] + rng.normal(size=400)
        (res, frame, g), why = SQ3.fit_model(d, "y", ("x",), "ols", ("c",))
        assert why is None
        return res, frame, g

    def test_a_clean_fit_records_no_failure(self):
        res, frame, g = self._fit()
        out = SQ3.diagnostics(res, frame, "y", ("x",), "ols", g, ("c",))
        assert out["diag_failures"] == ""
        assert np.isfinite(out["vif_max"]) and np.isfinite(out["cooks_max"])

    def test_a_numerical_failure_is_named_and_its_numbers_are_nan(self, monkeypatch):
        import statsmodels.stats.outliers_influence as oi

        def singular(*args, **kwargs):
            raise np.linalg.LinAlgError("Singular matrix")
        monkeypatch.setattr(oi, "variance_inflation_factor", singular)
        res, frame, g = self._fit()
        out = SQ3.diagnostics(res, frame, "y", ("x",), "ols", g, ("c",))
        assert out["diag_failures"] == "vif: LinAlgError: Singular matrix"
        assert np.isnan(out["vif_max"])
        assert np.isfinite(out["cooks_max"])          # the other checks still ran

    def test_a_programming_error_raises(self, monkeypatch):
        import statsmodels.stats.outliers_influence as oi

        def bug(*args, **kwargs):
            raise TypeError("not a numerical failure")
        monkeypatch.setattr(oi, "variance_inflation_factor", bug)
        res, frame, g = self._fit()
        with pytest.raises(TypeError, match="not a numerical failure"):
            SQ3.diagnostics(res, frame, "y", ("x",), "ols", g, ("c",))
