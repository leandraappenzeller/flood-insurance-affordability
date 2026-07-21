"""
Unit tests for pure helpers in src/10_SQ2_indicators.py that the main suite
(tests/test_dynamic_indicators.py) does NOT already cover: safe division, signed
relative change, the dii_sign parameter of the indicator formulas, trimmed mean,
central-tendency dispatch, Holm adjustment, sample masks, and cluster row-indexing.
Weighted quantiles, build_panel margins, and the indicator values themselves are
covered there and are deliberately not duplicated here.

Run standalone (no pytest required):
    python tests/test_pure_helpers.py
or, if pytest is installed:
    pytest tests/test_pure_helpers.py
"""
import importlib.util
import os

import numpy as np
import pandas as pd

_MOD_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         "src", "10_SQ2_indicators.py")
_spec = importlib.util.spec_from_file_location("sq2_indicators", _MOD_PATH)
sq2 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sq2)


# --------------------------------------------------------------------------- #
# _safe_ratio / _signed_rel_change
# --------------------------------------------------------------------------- #
def test_safe_ratio_guards_zero_and_negative_denominators():
    assert sq2._safe_ratio(6.0, 3.0) == 2.0
    assert np.isnan(sq2._safe_ratio(1.0, 0.0))      # zero denom -> NaN, never fabricated
    assert np.isnan(sq2._safe_ratio(1.0, -1.0))     # negative denom -> NaN
    out = sq2._safe_ratio([4.0, 6.0, 1.0], [2.0, 0.0, -3.0])
    assert np.allclose(out, [2.0, np.nan, np.nan], equal_nan=True)


def test_safe_ratio_scalar_in_scalar_out():
    r = sq2._safe_ratio(4.0, 2.0)
    assert np.ndim(r) == 0 and float(r) == 2.0


def test_signed_rel_change_sign_and_guard():
    # decline reads positive under sign=-1 (CER/CDI convention)
    assert np.isclose(sq2._signed_rel_change(100.0, 90.0, sign=-1.0), 0.10)
    # rise reads positive under sign=+1 (DII convention)
    assert np.isclose(sq2._signed_rel_change(500.0, 600.0, sign=1.0), 0.20)
    assert np.isnan(sq2._signed_rel_change(0.0, 5.0))   # base <= 0 -> NaN


# --------------------------------------------------------------------------- #
# _indicators_from_component_sums — the dii_sign parameter (M4) + NaN guard.
# (The indicator *values* are pinned in test_dynamic_indicators.py via rollup_geo.)
# --------------------------------------------------------------------------- #
_SUMS = {
    "n_policies_y0": 100.0, "n_policies_y1": 90.0,
    "n_contents_y0": 40.0,  "n_contents_y1": 27.0,
    "n_ded_b_y0": 100.0,    "n_ded_b_y1": 90.0,
    "n_ded_c_y0": 40.0,     "n_ded_c_y1": 27.0,
    "cov_sum_y0": 100_000.0, "cov_sum_y1": 81_000.0,
    "ded_b_sum_y0": 50_000.0, "ded_b_sum_y1": 54_000.0,
    "ded_c_sum_y0": 20_000.0, "ded_c_sum_y1": 14_850.0,
    "ded_k_sum_y0": 70_000.0, "ded_k_sum_y1": 69_300.0,
}


def test_indicators_dii_sign_parameter_flips_only_dii():
    pos = sq2._indicators_from_component_sums(100.0, 90.0, _SUMS, dii_sign=+1)
    neg = sq2._indicators_from_component_sums(100.0, 90.0, _SUMS, dii_sign=-1)
    for k in ("DII_building", "DII_contents", "DII_combined"):
        assert np.isclose(neg[k], -pos[k])
    for k in ("CER", "CDI", "CTU"):
        assert np.isclose(neg[k], pos[k])   # non-DII indicators unaffected


def test_indicators_zero_contents_denominator_is_nan():
    sums = dict(_SUMS, n_ded_c_y1=0.0, ded_c_sum_y1=0.0)
    assert np.isnan(sq2._indicators_from_component_sums(100.0, 90.0, sums)["DII_contents"])


# --------------------------------------------------------------------------- #
# _trimmed_mean / _summ_stat
# --------------------------------------------------------------------------- #
def test_trimmed_mean_ignores_tails():
    assert np.isclose(sq2._trimmed_mean(np.arange(1, 11, dtype=float), 0.10), 5.5)
    outliered = np.array([0.0] + [5.0] * 8 + [100.0])
    assert np.isclose(sq2._trimmed_mean(outliered, 0.10), 5.0)


def test_summ_stat_variants_and_errors():
    a = np.array([1.0, 2.0, 3.0, 4.0])
    assert np.isclose(sq2._summ_stat(a, "mean"), 2.5)
    assert np.isclose(sq2._summ_stat(a, "median"), 2.5)
    assert np.isnan(sq2._summ_stat(np.array([]), "mean"))
    try:
        sq2._summ_stat(a, "bogus")
        assert False, "expected ValueError"
    except ValueError:
        pass


# --------------------------------------------------------------------------- #
# _holm_pvalues
# --------------------------------------------------------------------------- #
def test_holm_monotone_capped_and_nan_passthrough():
    adj = sq2._holm_pvalues({"a": 0.01, "b": 0.04, "c": 0.03, "d": float("nan")})
    assert np.isclose(adj["a"], 0.03)   # 3 * 0.01
    assert np.isclose(adj["c"], 0.06)   # max(0.03, 2*0.03)
    assert np.isclose(adj["b"], 0.06)   # max(0.06, 1*0.04) -> stays 0.06 (monotone)
    assert np.isnan(adj["d"])           # non-finite excluded from the family
    assert sq2._holm_pvalues({"x": 0.9, "y": 0.9})["x"] <= 1.0   # capped at 1.0


# --------------------------------------------------------------------------- #
# sample_mask / _rows_by_group
# --------------------------------------------------------------------------- #
def test_sample_mask_rules_nest():
    panel = pd.DataFrame({"n_policies_y0": [10, 10, 3, 0],
                          "n_policies_y1": [10, 3, 10, 10]})
    base = sq2.sample_mask(panel, "baseline", 10).to_numpy()
    both = sq2.sample_mask(panel, "both", 10).to_numpy()
    union = sq2.sample_mask(panel, "union", 10).to_numpy()
    assert base.tolist() == [True, True, False, False]     # y0 >= 10
    assert both.tolist() == [True, False, False, False]     # both years >= 10
    assert union.tolist() == [True, True, True, True]       # either year >= 10
    assert np.all(both <= base) and np.all(base <= union)   # both <= baseline <= union
    try:
        sq2.sample_mask(panel, "bogus", 10)
        assert False, "expected ValueError"
    except ValueError:
        pass


def test_rows_by_group_matches_np_where():
    keys = np.array(["a", "b", "a", "c", "b"])
    uniq, mapping = sq2._rows_by_group(keys)
    assert list(uniq) == ["a", "b", "c"]
    for k in uniq:
        assert mapping[k].tolist() == np.where(keys == k)[0].tolist()


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items())
             if k.startswith("test_") and callable(v)]
    failed = 0
    for fn in tests:
        try:
            fn()
            print(f"PASS  {fn.__name__}")
        except AssertionError as exc:
            failed += 1
            print(f"FAIL  {fn.__name__}: {exc}")
    print(f"\n{len(tests) - failed}/{len(tests)} passed")
    raise SystemExit(1 if failed else 0)
