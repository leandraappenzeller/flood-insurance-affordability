"""Tests of stage 12_stability: the resampling parts, the summary rule, the record.

The pure-function tests pin the design of docs/decisions_sq1.md, STAB: the
complementary halves cover every county exactly once, one seed gives one
set of draws, leave-one-state-out removes exactly one State, and a result
is stable only with at least 90 % same-sign half-sample estimates and no
State flipping the sign. The record tests read the committed stability
tables and manifest: every guard row matched its published value, and
the summary has one row per result.

Notes
-----
Loading the stage loads 09, 10_SQ2_threshold, 10b and 11, which read no
data at import. No file under data/ is opened. The record tests skip with
their reason until the stage has been run and its tables committed.
"""

from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd
import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO_ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

import core_io  # noqa: E402

ST = core_io.load_sibling("12_stability.py", "_stability_for_tests")

TABLES = os.path.join(REPO_ROOT, ST.OUT_TABLES)
SUMMARY = os.path.join(TABLES, ST.OUT_SUMMARY)
MANIFEST = os.path.join(TABLES, ST.OUT_MANIFEST)


def _keys() -> np.ndarray:
    """Return 21 county keys in three States, Connecticut among them."""
    return np.array([f"{s}{c:03d}" for s in ("01", "09", "12") for c in range(110, 117)],
                    dtype=object)


# =============================================================
# 1  THE PARTS
# =============================================================

def test_each_draw_splits_every_county_into_exactly_one_half():
    keys = _keys()
    parts = ST.half_sample_parts(len(keys), 5, ST.SEED)
    assert len(parts) == 10
    for d in range(5):
        a, b = parts[2 * d], parts[2 * d + 1]
        assert (a.draw, a.half, b.draw, b.half) == (d, "A", d, "B")
        assert (a.keep ^ b.keep).all()
        assert a.keep.sum() == len(keys) // 2


def test_one_seed_gives_one_set_of_draws_and_draws_differ():
    keys = _keys()
    first = ST.half_sample_parts(len(keys), 3, ST.SEED)
    again = ST.half_sample_parts(len(keys), 3, ST.SEED)
    assert all((p.keep == q.keep).all() for p, q in zip(first, again, strict=True))
    assert not (first[0].keep == first[2].keep).all()


def test_leave_one_state_out_removes_exactly_one_state():
    keys = _keys()
    parts = ST.state_parts(keys)
    assert [p.state for p in parts] == ["01", "09", "12"]
    for p in parts:
        assert set(ST.state_of(keys[~p.keep])) == {p.state}
        assert p.state not in set(ST.state_of(keys[p.keep]))


def test_county_keys_must_be_five_digits_and_connecticut_coded_once():
    keys = _keys()
    union, retired = ST.check_county_keys({"a": keys, "b": keys[:3]})
    assert list(union) == sorted(keys) and retired == {}
    with pytest.raises(SystemExit, match="not 5 digits"):
        ST.check_county_keys({"a": np.array(["1201"], dtype=object)})
    with pytest.raises(SystemExit, match="Connecticut"):
        ST.check_county_keys({"a": np.array(["09001"], dtype=object),
                              "b": np.array(["09110"], dtype=object)})


def test_a_few_retired_connecticut_codes_beside_the_regions_are_kept_and_counted():
    mixed = np.array(["09110", "09110", "09001", "12086"], dtype=object)
    union, retired = ST.check_county_keys({"H1": mixed, "H4a": np.array(["09110"], dtype=object)})
    assert retired == {"H1": 1}
    assert "09001" in set(union)


# =============================================================
# 2  THE SUMMARY RULE
# =============================================================

def test_stable_needs_ninety_percent_same_sign_and_no_flipping_state():
    half = np.r_[np.ones(90), -np.ones(10)]
    s = ST.summarise_result(1.0, half, {"01": 0.8, "12": 1.4}, ST.KIND_SIGNED)
    assert s["stability_label"] == "stable"
    assert s["share_same_sign_half"] == pytest.approx(0.90)
    assert s["most_influential_state"] == "12"
    flipped = ST.summarise_result(1.0, half, {"01": -0.1}, ST.KIND_SIGNED)
    assert (flipped["stability_label"], flipped["states_flipping_sign"]) == ("not stable", "01")
    thin = ST.summarise_result(1.0, np.r_[np.ones(89), -np.ones(11)], {}, ST.KIND_SIGNED)
    assert thin["stability_label"] == "not stable"


def test_tau_hat_is_descriptive_and_failed_estimates_do_not_count():
    s = ST.summarise_result(30.0, np.r_[20.0, np.nan, 40.0], {"01": 31.0},
                            ST.KIND_DESCRIPTIVE)
    assert s["stability_label"] == "descriptive"
    assert np.isnan(s["share_same_sign_half"])
    assert (s["half_p05"], s["half_p95"]) == (pytest.approx(21.0), pytest.approx(39.0))


def test_percentile_rank_and_se_from_ci():
    assert ST.percentile_rank(np.arange(1.0, 101.0), 50.0) == 50.0
    assert np.isnan(ST.percentile_rank(np.arange(3.0), np.nan))
    assert ST.se_from_ci(-ST.Z95, ST.Z95) == pytest.approx(1.0)


# =============================================================
# 3  THE COMMITTED RECORD
# =============================================================

@pytest.mark.skipif(not os.path.exists(MANIFEST),
                    reason="stage 12 has not been run (no stability manifest)")
def test_every_guard_row_reproduced_its_published_value():
    with open(MANIFEST, encoding="utf-8") as fh:
        m = json.load(fh)
    assert m["guard"], "the manifest records no guard rows"
    assert [g["source"] for g in m["guard"] if not g["match"]] == []


@pytest.mark.skipif(not os.path.exists(SUMMARY),
                    reason="stage 12 has not been run (no stability summary)")
def test_summary_has_one_row_per_result_and_a_valid_label():
    s = pd.read_csv(SUMMARY, keep_default_na=False, na_values=[""])
    assert s["result_id"].is_unique
    assert set(s["stability_label"]) <= {"stable", "not stable", "descriptive"}
    assert set(s.loc[s["kind"] == ST.KIND_DESCRIPTIVE, "stability_label"]) <= {"descriptive"}
    n_parts = s["n_half_ok"] + s["n_half_failed"]
    assert n_parts.nunique() == 1
