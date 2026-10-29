"""Tests for the coverage-gap tables of 11b_SQ3_coverage_gaps.py.

The tests check the zero-policy tract counts with their rescue
successors, the state uptake and risk ratios, and the columns of the
written tables.

Notes
-----
Synthetic data only.
"""
from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd
import pytest

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
sys.path.insert(0, SRC)
import core_io  # noqa: E402

G = core_io.load_sibling("11b_SQ3_coverage_gaps.py", "_coverage_gaps_under_test")


def _synthetic(n: int = 400, seed: int = 0):
    """Build random ACS, race, NRI and policy-count frames for Florida tracts.

    Parameters
    ----------
    n : int, default 400
        Number of tracts.
    seed : int, default 0
        Seed of the random generator.

    Returns
    -------
    acs : pandas.DataFrame
        Tenure, poverty and income columns per tract.
    race : pandas.DataFrame
        Race and ethnicity shares per tract.
    nri : pandas.DataFrame
        FLOOD_EALT per tract, zero for about a fifth of the tracts.
    counts : pandas.DataFrame
        Poisson policy counts per tract.
    """
    rng = np.random.default_rng(seed)
    fips = [f"12{c:03d}{i:06d}" for i, c in zip(range(n), rng.integers(1, 30, n), strict=True)]
    acs = pd.DataFrame({
        "fips11": fips, "state_fips": "12", "county_fips": [f[2:5] for f in fips],
        "state_abbr": "FL", "owner_occupied": rng.integers(0, 900, n),
        "tenure_total": rng.integers(900, 1500, n),
        "below_poverty": rng.integers(0, 400, n), "poverty_total": 2000,
        "median_hh_income": rng.uniform(20_000, 150_000, n)})
    race = pd.DataFrame({"fips11": fips, "white_nh_share": rng.uniform(0, 0.6, n),
                         "black_nh_share": rng.uniform(0, 0.6, n),
                         "hispanic_share": rng.uniform(0, 0.6, n),
                         "asian_nh_share": rng.uniform(0, 0.2, n),
                         "other_share": rng.uniform(0, 0.1, n)})
    nri = pd.DataFrame({"fips11": fips,
                        "FLOOD_EALT": np.where(rng.uniform(size=n) < 0.2, 0.0,
                                               rng.uniform(1e3, 1e6, n))})
    counts = pd.DataFrame({"fips11": fips, "n_policies": rng.poisson(1.2, n)})
    return acs, race, nri, counts


def test_zero_tracts_are_counted_and_successors_excluded():
    acs, race, nri, counts = _synthetic()
    zero = counts.loc[counts["n_policies"] == 0, "fips11"].tolist()
    # One retired 2010 code, carrying policies, whose 2020 successor is a
    # zero tract.
    rel = pd.DataFrame({"GEOID_TRACT_10": ["12999000001", zero[0]],
                        "GEOID_TRACT_20": [zero[0], zero[0]]})
    counts = pd.concat([counts, pd.DataFrame({"fips11": ["12999000001"],
                                              "n_policies": [5]})])
    succ = G.rescue_successors(rel, set(counts.loc[counts["n_policies"] > 0, "fips11"]))
    assert succ == {zero[0]}
    t = G.build_tract_frame(acs, race, nri, counts, succ)
    universe = acs[acs["owner_occupied"] > 0]
    us = G.counts_table(t).iloc[0]
    n_zero = int(universe["fips11"].isin(zero).sum())
    assert us["n_universe"] == len(universe)
    assert us["n_zero"] == n_zero
    assert us["n_rescue_successor"] == int(zero[0] in set(universe["fips11"]))
    prof = G.profile_table(t)
    n_zero_profile = prof[(prof["group"] == "zero") & (prof["variable"] == "occupied_units")]
    assert int(n_zero_profile["n"].iloc[0]) == us["n_zero_excl_successor"]


def test_state_ratios_are_computed():
    counts = pd.DataFrame({"fips11": ["01000000001", "01000000002", "02000000001"],
                           "n_policies": [30, 10, 5]})
    acs = pd.DataFrame({"state_fips": ["01", "01", "02"], "owner_occupied": [600, 400, 500]})
    nri_state = pd.DataFrame({"STATEABBRV": ["AL", "AK"], "state_fips": ["01", "02"],
                              "FLOOD_EALT": [2_000_000.0, 100_000.0]})
    s = G.state_table(counts, acs, nri_state).set_index("state_abbr")
    assert s.loc["AL", "policies"] == 40 and s.loc["AL", "owner_units"] == 1000
    assert s.loc["AL", "uptake_per_1000_units"] == pytest.approx(40.0)
    assert s.loc["AK", "uptake_per_1000_units"] == pytest.approx(10.0)
    assert s.loc["AL", "risk_eal_per_owner_unit"] == pytest.approx(2000.0)
    assert s.loc["AK", "risk_eal_per_owner_unit"] == pytest.approx(200.0)
    assert s.loc["AL", "rank_uptake"] == 1 and s.loc["AL", "rank_risk"] == 1


def test_the_tables_carry_their_declared_columns():
    acs, race, nri, counts = _synthetic(n=600, seed=1)
    t = G.build_tract_frame(acs, race, nri, counts, set())
    assert list(G.counts_table(t).columns) == list(G.COUNTS_COLUMNS)
    prof = G.profile_table(t)
    assert list(prof.columns) == list(G.PROFILE_COLUMNS)
    assert list(dict.fromkeys(prof["variable"])) == [v for v, _ in G.PROFILE_VARS]
    assert {"white_nh_share", "black_nh_share", "hispanic_share",
            "asian_nh_share"} <= set(prof["variable"])
    logit, why = G.logit_table(t)
    assert why is None
    assert list(logit.columns) == list(G.LOGIT_COLUMNS)
    assert set(logit["row_kind"]) == {"term", "model"}
    assert int(logit.loc[logit["row_kind"] == "model", "n_eal_zero"].iloc[0]) > 0
