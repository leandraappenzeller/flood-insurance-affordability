"""Check that the result tables carry the column names of Batch A (2026-11-04).

Each renamed column said something its values are not. tau_ci_* held
Hansen's comparison set, not the thesis set; slope_p_one_sided tested H3c
alone; *_per_0p1pp_fiar was per 0.1 pp of the poverty share in the poverty
cells; mean_change_pp was a percent for three of four outcomes; P50 in table
06 was policy-weighted; primary_estimate held what a check is compared with.
The tests read the tracked tables and skip when one is absent.
"""

from __future__ import annotations

import ast
import csv
import os

import numpy as np
import pandas as pd
import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TABLES = os.path.join(REPO_ROOT, "output", "tables")

SUMMARY = "sq2/primary/threshold_h3_summary.csv"
ROBUSTNESS = "sq2/robustness/threshold_h3_robustness.csv"
H2 = "sq2/robustness/threshold_h2_year_change.csv"
HLS_SET = "sq2/primary/threshold_h3_hls_set.csv"
SQ1_BASES = ("", "owner_income_B25119/")

#: Names that must not come back. A name ending in "_" retires a prefix, a
#: name starting with "_" a suffix; any other name is matched exactly.
RETIRED: dict[str, tuple[str, ...]] = {
    SUMMARY: ("tau_ci_", "slope_p_one_sided", "slope_increase_supported",
              "_per_0p1pp_fiar", "fitted_below_at_tau_pp", "fitted_above_at_tau_pp"),
    ROBUSTNESS: ("tau_ci_", "slope_p_one_sided", "slope_increase_supported"),
    H2: ("mean_change_pp", "ci_low_pp", "ci_high_pp"),
    "sq1/appendix/a04_choi_robustness_summary.csv": (
        "primary_estimate", "primary_estimate_percent", "primary_above_1pct"),
    "sq1/appendix/a05_choi_appendix_summary.csv": (
        "primary_estimate", "primary_estimate_percent"),
    **{f"sq1/{b}primary/06_fiar_percentiles_by_year.csv": (
        "P10", "P25", "P50", "P75", "P90", "P95", "P99") for b in SQ1_BASES},
    **{f"sq1/{b}robustness/r06_robustness_summary.csv": (
        "primary_estimate", "primary_sample_tracts", "primary_sample_policies",
        "benchmark_reading_primary") for b in SQ1_BASES},
    **{f"sq1/{b}robustness/{t}": ("primary_estimate",) for b in SQ1_BASES
       for t in ("r07_burden_band_robustness.csv", "r08_income_denominator_precision.csv")},
}

#: Names each table must carry.
REQUIRED: dict[str, tuple[str, ...]] = {
    SUMMARY: ("hansen_lr_set_low_pct", "hansen_lr_set_high_pct", "hls_set_low_pct",
              "hls_set_high_pct", "delta_beta_p_one_sided", "delta_beta_supported",
              "iut_p_one_sided", "beta_above_per_0p1pp_q", "fitted_below_at_tau_pct"),
    ROBUSTNESS: ("hansen_lr_set_low_pct", "delta_beta_p_one_sided", "iut_p_one_sided"),
    H2: ("mean_change_x100", "ci_low_x100", "ci_high_x100", "unit"),
    "sq1/appendix/a04_choi_robustness_summary.csv": ("reference_estimate",),
    "sq1/appendix/a05_choi_appendix_summary.csv": ("choi_analog_estimate",),
    **{f"sq1/{b}primary/06_fiar_percentiles_by_year.csv": ("P50_policy_weighted",)
       for b in SQ1_BASES},
    **{f"sq1/{b}robustness/r06_robustness_summary.csv": ("reference_estimate",)
       for b in SQ1_BASES},
}


def _path(rel: str) -> str:
    path = os.path.join(TABLES, *rel.split("/"))
    if not os.path.exists(path):
        pytest.skip(f"{rel} has not been produced")
    return path


def _n_comment_lines(path: str) -> int:
    with open(path, encoding="utf-8") as fh:
        n = 0
        for line in fh:
            if not line.startswith("#"):
                return n
            n += 1
    return n


def _columns(rel: str) -> list[str]:
    path = _path(rel)
    with open(path, encoding="utf-8", newline="") as fh:
        for line in fh:
            if not line.startswith("#"):
                return next(csv.reader([line]))
    return []


def _read(rel: str) -> pd.DataFrame:
    path = _path(rel)
    return pd.read_csv(path, skiprows=_n_comment_lines(path))


def _is_retired(column: str, names: tuple[str, ...]) -> bool:
    return any(column == n or (n.endswith("_") and column.startswith(n))
               or (n.startswith("_") and column.endswith(n)) for n in names)


@pytest.mark.parametrize("rel", sorted(RETIRED))
def test_no_retired_name_comes_back(rel: str) -> None:
    back = [c for c in _columns(rel) if _is_retired(c, RETIRED[rel])]
    assert not back, f"{rel} carries retired column(s): {back}"


@pytest.mark.parametrize("rel", sorted(REQUIRED))
def test_the_new_names_are_there(rel: str) -> None:
    missing = sorted(set(REQUIRED[rel]) - set(_columns(rel)))
    assert not missing, f"{rel} lacks: {missing}"


def test_the_h2_table_names_its_unit() -> None:
    h2 = _read(H2)
    assert set(h2.loc[h2["outcome"] == "CTU", "unit"]) == {"pp"}
    assert set(h2.loc[h2["outcome"] != "CTU", "unit"]) == {"%"}


@pytest.mark.parametrize("rel", [SUMMARY, ROBUSTNESS])
def test_the_iut_p_value_is_the_larger_of_its_two_components(rel: str) -> None:
    t = _read(rel)
    both = t[["beta_above_p_one_sided", "delta_beta_p_one_sided"]].max(axis=1, skipna=False)
    assert np.allclose(t["iut_p_one_sided"], both, rtol=0, atol=0, equal_nan=True)


def test_the_summary_carries_the_thesis_set_of_table_10() -> None:
    keys = ["threshold_variable", "outcome", "specification"]
    s = _read(SUMMARY).merge(_read(HLS_SET)[keys + ["hls_set_low", "hls_set_high"]],
                             on=keys, how="left", validate="one_to_one")
    assert np.allclose(s["hls_set_low_pct"], 100 * s["hls_set_low"], equal_nan=True)
    assert np.allclose(s["hls_set_high_pct"], 100 * s["hls_set_high"], equal_nan=True)


def test_every_logit_regressor_of_11b_has_an_ame_unit() -> None:
    """Check that 11b's AME_UNIT names a scale for exactly the regressors of LOGIT_X.

    A regressor without an entry would stop 11b with a KeyError; an entry
    without a regressor would describe a row that is never written. The
    test reads the source, so it needs no data.
    """
    path = os.path.join(REPO_ROOT, "src", "analysis", "11b_SQ3_coverage_gaps.py")
    with open(path, encoding="utf-8") as fh:
        tree = ast.parse(fh.read())
    found = {node.target.id: node.value for node in tree.body
             if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name)}
    logit_x = set(ast.literal_eval(found["LOGIT_X"]))
    ame_unit = found["AME_UNIT"]
    assert isinstance(ame_unit, ast.Dict)
    assert {ast.literal_eval(k) for k in ame_unit.keys} == logit_x
