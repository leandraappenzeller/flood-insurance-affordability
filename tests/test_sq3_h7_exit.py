"""test_sq3_h7_exit.py - H7 (the CRS class used to rate the policy) and EXIT (presence exit)

COVERS    sq2_core.aggregate_outcome_year (include_crs); 11_SQ3_equity.{add_crs,
          add_exit, build_tract_table, select_sample, model_controls, deviance,
          coefficient_rows, MODELS, REGISTRATION}; 11c_SQ3_group_means.
          {estimation_sample, CRS_PANELS}; labels (the three D4.9 keys)
PINS      -
FIXTURES  make_policy, make_df (conftest); tmp_path
DATA      synthetic only
REGISTER  D4.9

D4.9 (author decision 2026-10-09) estimates H7 (labelled H4e, and EXIT H5e, until
SQ3-DIR 2026-10-17) - SQ4's preregistered H9
(D-SPEC, D-M1, A2) - and EXIT, which is not preregistered. These tests pin the
parts that are this project's own: the CRS counts come from the same query and
in-force predicate as n_policies; NULL and class 10 form the no-discount group;
the depth is the mean class among class 1-9 policies, lower = deeper; exit is
>= 1 policy at the first year end and none at the second, on units; EXIT carries
the book-size control and its two sensitivities; every H7 / EXIT row says how
it is registered.
"""

from __future__ import annotations

import os
import sys

import duckdb
import numpy as np
import pandas as pd
import pytest
from conftest import make_df, make_policy

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
for _p in (_SRC, _ROOT):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import core_io  # noqa: E402
import labels as GL  # noqa: E402
import sq2_core  # noqa: E402

SQ3 = core_io.load_sibling("11_SQ3_equity.py", "_sq3_for_d49")
GM = core_io.load_sibling("11c_SQ3_group_means.py", "_sq3_group_means_for_d49")
BY = {m[0]: m for m in SQ3.MODELS}


# =============================================================
# THE COUNT: one query, one in-force predicate (D-CU)
# =============================================================

def _crs_policies(tmp_path) -> str:
    """Five 2023 policies in one tract with classes 5, 9, 10, NULL, 3 and one in
    a second tract with class 7."""
    tract, other = "12086010200", "12086010300"
    rows = [make_policy(id=f"p{i}", censusTract=tract, crsClassCode=c)
            for i, c in enumerate([5.0, 9.0, 10.0, np.nan, 3.0])]
    rows.append(make_policy(id="p9", censusTract=other, crsClassCode=7.0))
    path = tmp_path / "nfip.parquet"
    make_df(*rows).to_parquet(path)
    return str(path)


def test_include_crs_counts_the_classes_on_the_rows_of_n_policies(tmp_path):
    path = _crs_policies(tmp_path)
    con = duckdb.connect()
    out = sq2_core.aggregate_outcome_year(con, path, 2023, False, include_crs=True)
    con.close()
    row = out.set_index("fips11").loc["12086010200"]
    assert row["n_policies"] == 5
    assert (row["n_crs_discount"], row["n_crs_class10"], row["n_crs_null"]) == (3, 1, 1)
    assert row["crs_class_mean_discount"] == pytest.approx((5 + 9 + 3) / 3)


def test_include_crs_is_off_by_default_and_changes_no_other_column(tmp_path):
    path = _crs_policies(tmp_path)
    con = duckdb.connect()
    base = sq2_core.aggregate_outcome_year(con, path, 2023, False)
    crs = sq2_core.aggregate_outcome_year(con, path, 2023, False, include_crs=True)
    con.close()
    assert not set(SQ3.CRS_COUNTS) & set(base.columns)
    pd.testing.assert_frame_equal(base, crs[base.columns.tolist()])


# =============================================================
# H7: the two tract measures (D-M1, A2)
# =============================================================

def _counts(**over) -> pd.DataFrame:
    c = {"fips11": ["a", "b"], "n_policies": [10, 4], "n_crs_discount": [6, 0],
         "n_crs_class10": [1, 1], "n_crs_null": [3, 3],
         "crs_class_mean_discount": [6.5, np.nan]}
    c.update(over)
    return pd.DataFrame(c)


def test_share_counts_null_and_class_10_as_no_discount():
    t = SQ3.add_crs(pd.DataFrame({"fips11": ["a", "b"]}), _counts())
    assert t["crs_discount_share"].tolist() == pytest.approx([0.6, 0.0])


def test_depth_is_the_mean_class_and_missing_without_a_discount_class():
    t = SQ3.add_crs(pd.DataFrame({"fips11": ["a", "b"]}), _counts())
    assert t.loc[0, "crs_depth"] == pytest.approx(6.5)
    assert np.isnan(t.loc[1, "crs_depth"])


def test_a_class_outside_1_to_10_stops_the_run():
    with pytest.raises(ValueError, match="outside 1-10"):
        SQ3.add_crs(pd.DataFrame({"fips11": ["a"]}),
                    _counts(fips11=["a", "b"], n_crs_null=[2, 3]))


def test_the_depth_samples_need_one_and_five_discount_class_policies():
    t = pd.DataFrame({"in_fiar_sample": [True, True, True, False],
                      "n_crs_discount": [0, 1, 5, 9]})
    assert SQ3.select_sample(t, "observed_crs").index.tolist() == [1, 2]
    assert SQ3.select_sample(t, "observed_crs5").index.tolist() == [2]


# =============================================================
# EXIT: presence exit on units
# =============================================================

def test_exit_is_one_policy_or_more_then_none():
    t = SQ3.add_exit(pd.DataFrame({"n_policies_y0": [1.0, 3.0, 0.0, 2.0],
                                   "n_policies_y1": [0.0, 1.0, 4.0, 0.0]}))
    assert t["presence_exit"].iloc[[0, 1, 3]].tolist() == [1.0, 0.0, 1.0]
    assert np.isnan(t["presence_exit"].iloc[2])
    assert t["log_n_policies_y0"].iloc[[0, 1, 3]].tolist() == pytest.approx(
        [0.0, np.log(3.0), np.log(2.0)])


def test_the_exit_samples_are_one_and_two_policies_at_the_first_year_end():
    t = pd.DataFrame({"n_policies_y0": [0, 1, 2, 7]})
    assert SQ3.select_sample(t, "exit").index.tolist() == [1, 2, 3]
    assert SQ3.select_sample(t, "exit2").index.tolist() == [2, 3]


# =============================================================
# THE MODEL TABLE (author rulings 2026-10-09)
# =============================================================

def test_h7_is_a_fractional_share_and_an_ols_depth_with_its_sensitivity():
    assert BY["H7a"][2:6] == ("crs_discount_share", ("poverty",), "fractional",
                                    "observed")
    assert BY["H7b"][4:6] == ("ols", "observed_crs")
    assert BY["H7b-5"][4:6] == ("ols", "observed_crs5")
    assert SQ3.role("H7b-5") == "sensitivity"


def test_exit_is_a_logit_with_book_size_and_two_robustness_variants():
    for h in ("EXIT", "EXIT-nosize", "EXIT-2"):
        assert BY[h][2] == "presence_exit" and BY[h][4] == "binomial"
    assert SQ3.model_controls("EXIT", True) == (*SQ3.CONTROLS, "log_n_policies_y0")
    assert SQ3.model_controls("EXIT-2", True) == (*SQ3.CONTROLS, "log_n_policies_y0")
    assert SQ3.model_controls("EXIT-nosize", True) == SQ3.CONTROLS
    assert BY["EXIT-2"][5] == "exit2"
    # SQ3-DIR: presence exit is the robustness check of H5a, all three rows
    assert {SQ3.role(h) for h in ("EXIT", "EXIT-nosize", "EXIT-2")} == {"robustness"}


def test_exit_runs_in_the_pass_and_h7_does_not():
    passed = {m[0] for m in SQ3.PASS_MODELS}
    assert {"EXIT", "EXIT-nosize", "EXIT-2"} <= passed
    assert not {"H7a", "H7b", "H7b-5"} & passed


def test_every_h7_and_exit_model_states_its_registration():
    for h in BY:
        if h.startswith("H7"):
            assert SQ3.REGISTRATION[h].startswith("preregistered as SQ4 H9")
        elif h.startswith("EXIT"):
            assert SQ3.REGISTRATION[h] == "not preregistered (author decision 2026-10-09)"
        else:
            assert h not in SQ3.REGISTRATION


def test_the_book_size_control_enters_the_design_and_the_coefficient_table():
    rng = np.random.default_rng(3)
    n = 600
    d = pd.DataFrame({"county": rng.integers(0, 40, n).astype(str),
                      "state_fips": rng.integers(0, 3, n).astype(str),
                      "poverty": rng.uniform(0, .4, n),
                      "log_owner_occ": rng.normal(6, 1, n),
                      "flood_eal": rng.normal(10, 2, n),
                      "log_n_policies_y0": np.log(rng.integers(1, 30, n))})
    d["presence_exit"] = (rng.uniform(size=n)
                          < 1 / (1 + np.exp(d["log_n_policies_y0"]))).astype(float)
    controls = SQ3.model_controls("EXIT", True)
    (res, dd, g), why = SQ3.fit_model(d, "presence_exit", ("poverty",), "binomial",
                                      controls, SQ3.FE_COL)
    assert why is None
    rows = SQ3.coefficient_rows("EXIT", "exit", "presence_exit", ("poverty",), "binomial",
                                res, len(dd), 40, controls)
    assert [r["term"] for r in rows][:5] == ["const", "poverty", "log_owner_occ",
                                             "flood_eal", "log_n_policies_y0"]
    assert rows[4]["coef"] < 0          # a bigger book exits less often
    # D4.9b: the AME rows state the registration too, in both lanes
    X = SQ3.design(dd, ("poverty",), controls, SQ3.FE_COL)[0]
    ame = SQ3.marginal_effect_rows("EXIT", "linear", "presence_exit", ("poverty",), res, X,
                                   len(dd), controls)
    assert SQ3.AME_COLUMNS[-1] == "registration"
    assert {r["registration"] for r in ame} == {SQ3.EXIT_REGISTRATION}


def test_the_deviance_of_an_ols_fit_is_its_residual_sum_of_squares():
    import statsmodels.api as sm
    x = np.arange(10.0)
    res = sm.OLS(x ** 1.5, sm.add_constant(x)).fit()
    assert SQ3.deviance(res) == pytest.approx(res.ssr)


# =============================================================
# 11c: H7's tercile descriptives (D-SPEC)
# =============================================================

def test_11c_reports_h7_terciles_on_11s_samples():
    assert GM.CRS_PANELS == ("H7a", "H7b")
    t = pd.DataFrame({"county": ["1", "2", "3"], "state_fips": ["1", "1", "1"],
                      "poverty": [.1, .2, .3], "log_owner_occ": [5.0, 5.0, 5.0],
                      "flood_eal": [9.0, 9.0, 9.0], "in_fiar_sample": [True] * 3,
                      "n_crs_discount": [0, 2, 3], "crs_depth": [np.nan, 6.0, 7.0]})
    assert GM.estimation_sample(t, "H7b").index.tolist() == [1, 2]


def test_the_three_d49_glossary_keys_and_the_exit_sign():
    for key in ("crs_discount_share", "crs_class_depth", "presence_exit"):
        assert GL.LABEL[key] and GL.UNIT[key] and GL.DEFINITION[key]
    assert "community" not in GL.DEFINITION["crs_discount_share"]
    assert GL.sign_note(["presence_exit"]) == "Positive = adverse: every policy lost."
