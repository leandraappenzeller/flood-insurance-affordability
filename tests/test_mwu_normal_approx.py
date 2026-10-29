"""Tests for the tie-aware Mann-Whitney U of sq2_core.

Ranking tied values ordinally would bias both the U statistic and its
normal-approximation p-value. CER == 1.0 for every full-exit unit, so ties
are guaranteed in the FL/AZ, coastal/inland and income-group comparisons.
The tests pin sq2_core.average_ranks and mwu_normal_approx to average
(mid-) ranks and cross-check them against scipy when it is available.

Notes
-----
Synthetic data only. The file also runs without pytest::

    python tests/test_mwu_normal_approx.py
"""
import os
import sys

import numpy as np

# sq2_core has no stage number, so a normal import works; importing it has
# no side effects.
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))

import sq2_core as sq2

try:
    from scipy.stats import mannwhitneyu, rankdata
    HAVE_SCIPY = True
except ImportError:
    HAVE_SCIPY = False


def test_average_ranks_breaks_ties_by_mean():
    # two values tied for positions 1-2 -> both rank 1.5; the third -> 3
    assert np.allclose(sq2.average_ranks(np.array([1.0, 1.0, 2.0])), [1.5, 1.5, 3.0])
    # no ties -> ordinal ranks
    assert np.allclose(sq2.average_ranks(np.array([3.0, 1.0, 2.0])), [3.0, 1.0, 2.0])
    # all tied -> every element gets the mean rank (n+1)/2
    assert np.allclose(sq2.average_ranks(np.full(4, 5.0)), [2.5, 2.5, 2.5, 2.5])


def test_average_ranks_matches_scipy():
    if not HAVE_SCIPY:
        return
    rng = np.random.default_rng(1)
    a = rng.integers(0, 5, size=50).astype(float)   # many ties
    assert np.allclose(sq2.average_ranks(a), rankdata(a, method="average"))


def test_mwu_u_with_ties_matches_hand_computed():
    # x=[1,1,2], y=[1,3]: combined mid-ranks -> R1 = 2+2+4 = 8, U1 = 8 - 3*4/2 = 2
    u, p = sq2.mwu_normal_approx(np.array([1.0, 1.0, 2.0]), np.array([1.0, 3.0]))
    assert np.isclose(u, 2.0), u
    assert 0.0 <= p <= 1.0


def test_mwu_no_ties_x_below_y_gives_u_zero():
    u, _ = sq2.mwu_normal_approx(np.array([1.0, 2.0, 3.0]), np.array([4.0, 5.0, 6.0]))
    assert np.isclose(u, 0.0), u


def test_mwu_all_tied_is_p_one():
    # no separation at all -> U = nx*ny/2, z = 0, p = 1
    u, p = sq2.mwu_normal_approx(np.full(4, 7.0), np.full(6, 7.0))
    assert np.isclose(u, 4 * 6 / 2) and np.isclose(p, 1.0), (u, p)


def test_mwu_empty_group_returns_nan():
    u, p = sq2.mwu_normal_approx(np.array([]), np.array([1.0, 2.0]))
    assert np.isnan(u) and np.isnan(p)


def test_mwu_cer_style_ties_match_scipy():
    # CER == 1.0 for full-exit units: heavy exact ties across both groups.
    rng = np.random.default_rng(0)
    x = np.concatenate([np.ones(20), rng.uniform(0.0, 0.5, 10)])
    y = np.concatenate([np.ones(5), rng.uniform(0.0, 0.5, 25)])
    u, p = sq2.mwu_normal_approx(x, y)
    assert np.isfinite(u) and 0.0 <= p <= 1.0
    if HAVE_SCIPY:
        su, sp = mannwhitneyu(x, y, alternative="two-sided",
                              use_continuity=False, method="asymptotic")
        assert np.isclose(u, su), (u, su)
        assert np.isclose(p, sp, atol=1e-6), (p, sp)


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
    tail = "" if HAVE_SCIPY else "   (scipy absent -> cross-checks skipped)"
    print(f"\n{len(tests) - failed}/{len(tests)} passed{tail}")
    raise SystemExit(1 if failed else 0)
