"""Tests for the SQ3 verdict rule of methods section 3.4.

The tests cover the verdict functions, DIRECTION and MODELS of
11_SQ3_equity.py and the verdict words it takes from 10b_SQ2_robustness.
The rule: alpha 5 %, the two-sided county-cluster p, no correction. A
directed hypothesis is supported when the coefficient has the stated sign
and p < 0.05, contradicted when it has the opposite sign and p < 0.05, and
not supported otherwise; an undirected one is supported when p < 0.05
whatever the sign. H6 is decided on the joint Wald test over the four
shares.

Notes
-----
Synthetic data, except test_the_written_table_follows_its_coefficients,
which reads output/tables/sq3/primary/ and is skipped until 11 has written
sq3_verdicts.csv.
"""

from __future__ import annotations

import io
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

SQ3 = core_io.load_sibling("11_SQ3_equity.py", "_sq3_for_verdicts")
ROB = core_io.load_sibling("10b_SQ2_robustness.py", "_rob_for_sq3_verdict_test")
SUP, CON, NOT = (ROB.H2_VERDICT_SUPPORTED, ROB.H2_VERDICT_CONTRADICTED,
                 ROB.H2_VERDICT_NOT_SUPPORTED)


# =============================================================
# the rule on mini cases
# =============================================================

class TestTheRule:

    def test_the_words_are_10bs(self):
        w = SQ3.verdict_words()
        assert (w["supported"], w["contradicted"], w["not supported"]) == (SUP, CON, NOT)
        assert w["descriptive"] == ROB.H2_VERDICT_DESCRIPTIVE

    def test_directed_three_words(self):
        assert SQ3.assign_verdict(-0.3, 0.01, SQ3.NEGATIVE) == SUP
        assert SQ3.assign_verdict(+0.3, 0.01, SQ3.NEGATIVE) == CON
        assert SQ3.assign_verdict(-0.3, 0.20, SQ3.NEGATIVE) == NOT
        assert SQ3.assign_verdict(+0.3, 0.01, SQ3.POSITIVE) == SUP
        assert SQ3.assign_verdict(-0.3, 0.01, SQ3.POSITIVE) == CON

    def test_p_equal_to_alpha_is_not_significant(self):
        assert SQ3.VERDICT_ALPHA == 0.05
        assert SQ3.assign_verdict(-0.3, 0.05, SQ3.NEGATIVE) == NOT
        assert SQ3.assign_verdict(+0.3, 0.05, SQ3.UNDIRECTED) == NOT
        assert SQ3.assign_verdict(-0.3, 0.0499999, SQ3.NEGATIVE) == SUP

    def test_undirected_with_a_negative_sign_is_supported(self):
        assert SQ3.assign_verdict(-0.3, 0.01, SQ3.UNDIRECTED) == SUP
        assert SQ3.assign_verdict(np.nan, 0.01, SQ3.UNDIRECTED) == SUP   # a joint test

    def test_non_finite_or_zero_is_not_supported(self):
        assert SQ3.assign_verdict(-0.3, np.nan, SQ3.NEGATIVE) == NOT
        assert SQ3.assign_verdict(np.nan, 0.01, SQ3.NEGATIVE) == NOT
        assert SQ3.assign_verdict(0.0, 0.01, SQ3.POSITIVE) == NOT

    def test_an_unknown_direction_stops(self):
        with pytest.raises(ValueError):
            SQ3.assign_verdict(-0.3, 0.01, "down")


# =============================================================
# DIRECTION
# =============================================================

class TestDirection:

    def test_every_model_has_a_direction(self):
        hyps = [m[0] for m in SQ3.MODELS]
        assert set(SQ3.DIRECTION) == set(hyps)
        assert set(SQ3.DIRECTION.values()) <= {SQ3.NEGATIVE, SQ3.POSITIVE, SQ3.UNDIRECTED}

    def test_the_primary_directions_are_the_registers(self):
        want = {"H4a": "negative", "H4b": "negative", "H4c": "negative",
                "H4d": "undirected", "H5a": "positive", "H5b": "positive",
                "H5c": "positive", "H5d": "undirected", "H6a": "undirected",
                "H6b": "undirected", "H6c": "undirected", "H6d": "undirected",
                "H7a": "negative", "H7b": "positive"}
        primary = {m[0] for m in SQ3.MODELS if SQ3.role(m[0]) == "primary"}
        assert primary == set(want)
        assert {h: SQ3.DIRECTION[h] for h in primary} == want

    def test_sensitivities_take_their_parents_direction(self):
        d = SQ3.DIRECTION
        assert d["H4b-USD"] == d["H4b"] and d["H5b-MAX"] == d["H5b"]
        assert d["H7b-5"] == d["H7b"] and d["H6b-USD"] == d["H6b"]
        assert d["EXIT"] == d["EXIT-nosize"] == d["EXIT-2"] == d["H5a"]
        assert all(d[f"H6{x}-P"] == "undirected" for x in "abcd")


# =============================================================
# the table, on synthetic coefficient rows
# =============================================================

def _coef() -> pd.DataFrame:
    """Build synthetic coefficient rows for every model of 11.

    Returns
    -------
    pandas.DataFrame
        Rows in the layout of sq3_coefficients.csv: the race shares, the
        poverty term and a JOINT row for multi-term models (H6c with a
        non-significant joint p), one linear and one log row otherwise.
    """
    rows = []

    def add(h, term, coef, p, spec="linear", outcome="y"):
        rows.append({"hypothesis": h, "spec": spec, "outcome": outcome, "term": term,
                     "coef": coef, "se": 0.1, "z": 1.0, "p_two_sided": p, "n": 100})
    for h, _lab, y, xcols, *_ in SQ3.MODELS:
        if len(xcols) > 1:
            for i, share in enumerate(SQ3.RACE_SHARES):
                add(h, share, -0.1 * (i + 1), 0.02 * (i + 1), outcome=y)
            if "poverty" in xcols:
                add(h, "poverty", -1.0, 1e-6, outcome=y)
            add(h, "JOINT", np.nan, 0.003 if h != "H6c" else 0.2, outcome=y)
        else:
            add(h, xcols[0], -0.5, 0.01, outcome=y)
            add(h, xcols[0], +9.9, 0.99, spec="log", outcome=y)    # never read
    return pd.DataFrame(rows)


class TestTheTable:

    def test_one_row_per_model_plus_share_info_rows(self):
        c = _coef()
        v = SQ3.verdict_rows(c, SQ3.h6_side_by_side(c))
        assert list(v.columns) == list(SQ3.VERDICT_COLUMNS)
        main = v[v["verdict"] != ROB.H2_VERDICT_DESCRIPTIVE]
        assert list(main["hypothesis"]) == [m[0] for m in SQ3.MODELS]
        info = v[v["verdict"] == ROB.H2_VERDICT_DESCRIPTIVE]
        assert sorted(set(info["hypothesis"])) == ["H6a", "H6b", "H6c", "H6d"]
        assert len(info) == 16 and set(info["term"]) == set(SQ3.RACE_SHARES)

    def test_the_focal_row_is_the_linear_poverty_slope(self):
        c = _coef()
        v = SQ3.verdict_rows(c, SQ3.h6_side_by_side(c)).set_index("hypothesis")
        r = v.loc["H4a"]
        assert (r["term"], r["coef"], r["p"]) == ("poverty", -0.5, 0.01)
        assert r["verdict"] == SUP                              # negative, stated
        assert v.loc["H5a", "verdict"] == CON                   # negative, stated positive
        assert v.loc["H4d", "verdict"] == SUP                   # undirected

    def test_h6_reads_the_joint_test_and_the_roles_follow_the_register(self):
        c = _coef()
        v = SQ3.verdict_rows(c, SQ3.h6_side_by_side(c))
        j = v[v["term"] == "JOINT"].set_index("hypothesis")
        assert j.loc["H6a", "verdict"] == SUP and j.loc["H6c", "verdict"] == NOT
        assert j.loc["H6a-P", "role"] == "sensitivity"          # "poverty control"
        assert j.loc["H6b-USD", "role"] == "sensitivity"
        main = v[v["term"] != "JOINT"].drop_duplicates("hypothesis").set_index("hypothesis")
        assert main.loc["EXIT", "role"] == "robustness"
        assert main.loc["H7a", "registration"].startswith("preregistered as SQ4 H9")
        assert set(v["rule"]) == {SQ3.VERDICT_RULE}

    def test_a_joint_p_that_disagrees_with_the_h6_table_stops(self):
        c = _coef()
        h6 = SQ3.h6_side_by_side(c)
        h6.loc[(h6["hypothesis"] == "H6a") & (h6["term"] == "JOINT"),
               "p_two_sided_without_poverty"] = 0.5
        with pytest.raises(AssertionError):
            SQ3.verdict_rows(c, h6)

    def test_a_pass_writes_its_change_rows_only(self):
        c = _coef()
        c = c[c["hypothesis"].isin({m[0] for m in SQ3.PASS_MODELS})]
        v = SQ3.verdict_rows(c, None)
        assert set(v["hypothesis"]) == {m[0] for m in SQ3.PASS_MODELS}
        assert {"H5a", "H5b", "H5c", "H5d", "EXIT"} <= set(v["hypothesis"])

    def test_the_table_is_deterministic(self):
        c = _coef()
        a, b = (SQ3.verdict_rows(c, SQ3.h6_side_by_side(c)) for _ in range(2))
        ba, bb = io.StringIO(), io.StringIO()
        core_io.write_csv(a, ba)
        core_io.write_csv(b, bb)
        assert ba.getvalue() == bb.getvalue()


# =============================================================
# the written table, once 11 has run
# =============================================================

def test_the_written_table_follows_its_coefficients():
    d = os.path.join(_ROOT, "output", "tables", "sq3", "primary")
    vp, cp = os.path.join(d, "sq3_verdicts.csv"), os.path.join(d, "sq3_coefficients.csv")
    if not os.path.exists(vp):
        pytest.skip("sq3_verdicts.csv not written yet (run 11)")
    v, c = pd.read_csv(vp), pd.read_csv(cp)
    v["registration"] = v["registration"].fillna("")      # empty text reads back as NaN
    h6 = pd.read_csv(os.path.join(d, "sq3_h6_poverty.csv"))
    pd.testing.assert_frame_equal(v, SQ3.verdict_rows(c, h6), check_dtype=False)
