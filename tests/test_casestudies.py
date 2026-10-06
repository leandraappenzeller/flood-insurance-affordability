"""test_casestudies.py - 14's pure helpers

COVERS    14_casestudies.{policy_weighted_rank,
          describe_state_flood_risk_profile, compute_state_fiar_levels,
          threshold_existence_conclusion} and its report-format helpers
PINS      -
FIXTURES  -
DATA      synthetic only
REGISTER  -

Unit tests for the pure helpers in src/14_casestudies.py (appendix case studies:
state comparison) that no other suite covers:

  * policy_weighted_rank   — the per-tract percentile-rank inverse of
    policy_weighted_quantiles, including its invalid-input and empty-input guards.
  * describe_state_flood_risk_profile — the PART 1A flood-risk profile, in
    particular that ranks are taken against the full analysis-state universe and
    that an absent state degrades to a NaN row instead of aborting the run.

The heavier arms (bootstrap gap test, threshold/dose-response re-runs) are
integration-scale and depend on processed data files, so they are exercised by
running the script, not here.

Run standalone (no pytest required):
    python tests/test_casestudies.py
or, if pytest is installed:
    pytest tests/test_sq3_statecomparison.py
"""
import importlib.util
import os

import numpy as np
import pandas as pd

_MOD_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         "src", "14_casestudies.py")
_spec = importlib.util.spec_from_file_location("sq3_statecomparison", _MOD_PATH)
sq3 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sq3)


# --------------------------------------------------------------------------- #
# policy_weighted_rank
# --------------------------------------------------------------------------- #
def test_policy_weighted_rank_equal_weights_midpoint_convention():
    # Equal weights: rank of the i-th smallest value is (i + 0.5) / n * 100.
    fiar = np.array([1.0, 2.0, 3.0, 4.0])
    w = np.ones(4)
    out = sq3.policy_weighted_rank(fiar, w)
    assert np.allclose(out, [12.5, 37.5, 62.5, 87.5])


def test_policy_weighted_rank_monotone_and_bounded():
    rng = np.random.default_rng(0)
    fiar = rng.normal(size=200)
    w = rng.integers(1, 50, size=200).astype(float)
    out = sq3.policy_weighted_rank(fiar, w)
    assert np.all((out > 0.0) & (out < 100.0))
    # ranks must be monotone non-decreasing in the underlying value
    order = np.argsort(fiar)
    assert np.all(np.diff(out[order]) >= -1e-9)


def test_policy_weighted_rank_matches_quantile_inverse():
    # A tract sitting exactly at the policy-weighted P75 should rank ~75.
    rng = np.random.default_rng(1)
    fiar = rng.uniform(0, 10, size=500)
    w = rng.integers(1, 20, size=500).astype(float)
    p75_value = sq3.policy_weighted_quantiles(fiar, w, [75])[0]
    fiar_ext = np.append(fiar, p75_value)
    w_ext = np.append(w, w.mean())
    rank_of_p75 = sq3.policy_weighted_rank(fiar_ext, w_ext)[-1]
    assert abs(rank_of_p75 - 75.0) < 1.0


def test_policy_weighted_rank_invalid_entries_are_nan_and_excluded():
    fiar = np.array([1.0, np.nan, 3.0, 4.0])
    w = np.array([1.0, 1.0, 0.0, 1.0])   # non-positive weight also invalid
    out = sq3.policy_weighted_rank(fiar, w)
    assert np.isnan(out[1]) and np.isnan(out[2])          # NaN FIAR / zero weight dropped
    assert np.isfinite(out[0]) and np.isfinite(out[3])
    # only two equally weighted tracts remain -> they occupy the 25 / 75 midpoints
    assert np.allclose(out[[0, 3]], [25.0, 75.0])


def test_policy_weighted_rank_all_invalid_returns_all_nan_without_error():
    fiar = np.array([np.nan, 1.0, 2.0])
    w = np.array([1.0, 0.0, -3.0])       # nothing valid -> no distribution to rank in
    out = sq3.policy_weighted_rank(fiar, w)
    assert out.shape == fiar.shape and np.all(np.isnan(out))


# --------------------------------------------------------------------------- #
# describe_state_flood_risk_profile
# --------------------------------------------------------------------------- #
def _toy_nri() -> pd.DataFrame:
    return pd.DataFrame({
        "state_abbr":           ["FL", "AZ", "TX"],
        "FLOOD_EALT":           [600.0, 100.0, 300.0],
        "n_tracts_nri":         [60, 10, 100],
        "FLOOD_EALT_per_tract": [10.0, 10.0, 3.0],
    })


def test_flood_risk_profile_ranks_against_full_universe():
    df = sq3.describe_state_flood_risk_profile(_toy_nri(), ["FL", "AZ"], {"FL"})
    fl = df[df["state_abbr"] == "FL"].iloc[0]
    az = df[df["state_abbr"] == "AZ"].iloc[0]
    # ranks are among all three reference states, not just the two profiled
    assert fl["n_states_ref"] == 3
    assert fl["eal_rank"] == 1 and az["eal_rank"] == 3        # 600 highest, 100 lowest
    assert np.isclose(fl["eal_share_pct"], 60.0)             # 600 / 1000
    assert bool(fl["coastal"]) is True and bool(az["coastal"]) is False
    # FL and AZ tie on per-tract EAL (10.0) -> method="min" gives both rank 1
    assert fl["eal_per_tract_rank"] == 1 and az["eal_per_tract_rank"] == 1


def test_flood_risk_profile_absent_state_degrades_to_nan_row():
    # WY is a valid analysis state but absent from the toy NRI frame.
    df = sq3.describe_state_flood_risk_profile(_toy_nri(), ["FL", "WY"], {"FL"})
    assert list(df["state_abbr"]) == ["FL", "WY"]            # run not aborted
    wy = df[df["state_abbr"] == "WY"].iloc[0]
    assert pd.isna(wy["FLOOD_EALT"]) and pd.isna(wy["eal_rank"])
    assert wy["n_states_ref"] == 3


# --------------------------------------------------------------------------- #
# reporting-infrastructure helpers (added with the reporting refactor)
# --------------------------------------------------------------------------- #
def test_report_mode_validation_rejects_unknown():
    good = sq3.REPORT_MODE
    try:
        sq3.REPORT_MODE = "verbose"          # not a supported mode
        raised = False
        try:
            sq3._validate_report_mode()
        except ValueError:
            raised = True
        assert raised
        for mode in ("summary", "full", "debug"):
            sq3.REPORT_MODE = mode
            sq3._validate_report_mode()      # must not raise
    finally:
        sq3.REPORT_MODE = good


def test_report_mode_flags():
    good = sq3.REPORT_MODE
    try:
        sq3.REPORT_MODE = "summary"
        assert not sq3.is_full_report() and not sq3.is_debug_report()
        sq3.REPORT_MODE = "full"
        assert sq3.is_full_report() and not sq3.is_debug_report()
        sq3.REPORT_MODE = "debug"
        assert sq3.is_full_report() and sq3.is_debug_report()
    finally:
        sq3.REPORT_MODE = good


def test_fmt_ratio_pct_rescales_without_touching_raw():
    # Thresholds are stored raw and shown as percentages (0.0089 -> "0.89%").
    assert sq3.fmt_ratio_pct(0.0089) == "0.89%"
    assert sq3.fmt_ratio_pct(0.0115) == "1.15%"
    assert sq3.fmt_ratio_pct(float("nan")) == "n/a"


def test_significance_and_ci_helpers():
    assert sq3.significance_label(0.01) == "significant"
    assert sq3.significance_label(0.20) == "not significant"
    assert sq3.significance_label(float("nan")) == "n/a"
    assert sq3.significant_yes_no(0.049) == "Yes" and sq3.significant_yes_no(0.051) == "No"
    assert sq3.ci_excludes_zero(0.1, 0.3) and sq3.ci_excludes_zero(-0.3, -0.1)
    assert not sq3.ci_excludes_zero(-0.1, 0.2)
    # existence: significant p -> Yes; non-significant -> No (a candidate split only)
    assert sq3.threshold_existence_conclusion(0.016) == "Yes"
    assert sq3.threshold_existence_conclusion(0.231) == "No"
    assert sq3.threshold_existence_conclusion(float("nan")) == "not assessed"


def test_compute_state_fiar_levels_shape_and_weighting():
    # Two years, two states -> four rows; policy-weighting shifts the median toward
    # the high-policy tracts, so it must differ from the equal-tract median here.
    df = pd.DataFrame({
        "propertyState": ["FL", "FL", "FL", "AZ", "AZ"],
        "FIAR_median":   [0.01, 0.02, 0.05, 0.03, 0.04],
        "n_policies":    [100.0, 1.0, 1.0, 5.0, 5.0],
    })
    by_year = {2023: df, 2024: df}
    out = sq3.compute_state_fiar_levels(by_year, [2023, 2024], ["FL", "AZ"])
    assert list(out.columns) == ["year", "state_abbr", "fiar_median_equal_tract",
                                 "fiar_median_policy_weighted", "n_tracts"]
    assert len(out) == 4
    fl = out[(out["state_abbr"] == "FL") & (out["year"] == 2023)].iloc[0]
    assert fl["n_tracts"] == 3
    assert np.isclose(fl["fiar_median_equal_tract"], 0.02)     # median of {0.01,0.02,0.05}
    # policy weight is concentrated on the 0.01 tract -> policy-weighted median below it
    assert fl["fiar_median_policy_weighted"] <= fl["fiar_median_equal_tract"]


def test_14b_rendered_the_rank_summary_that_is_committed():
    """F-133 (D4.1): 14b records the digest of 14's rank summary it rendered
    (depends_on_14). If 14 re-ran and rewrote the summary without a 14b run,
    the committed 14b tables describe a summary that no longer exists - this
    fails. Skipped while 14b's committed manifest predates the record."""
    import hashlib
    import json

    import pytest
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    man = os.path.join(root, "output", "tables", "casestudies", "fl_az_il",
                       "casestudies_robustness_manifest.json")
    if not os.path.exists(man):
        pytest.skip("14b has not written its manifest")
    with open(man, encoding="utf-8") as fh:
        rec = json.load(fh).get("depends_on_14")
    if rec is None:
        pytest.skip("14b's manifest predates D4.1 (no depends_on_14); re-run 14b")
    for rel, recorded in rec.items():
        path = os.path.join(root, *rel.split("/"))
        with open(path, "rb") as fh:
            current = hashlib.sha256(fh.read()).hexdigest()
        assert current == recorded, (
            f"{rel} changed since 14b rendered it: re-run "
            "python src/14b_casestudies_robustness.py after 14")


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
