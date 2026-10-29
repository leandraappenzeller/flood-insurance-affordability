"""Tests that the SQ2 candidate threshold grid follows Hansen's rule on tracts.

The tests check that 10_SQ2_threshold's grid builders reproduce the
candidate rule of Hansen's supplied code, with the sample counted in
tracts. thr_test.R L83-91 and thr_het.R L105-113 are byte-identical:

    qs  <- unique(q)
    for (r in 1:qn) qq[r] <- colSums(q==qs[r])
    cqq <- cumsum(qq)
    sq  <- (cqq >= floor(n*trim_per)) * (cqq <= floor(n*(1-trim_per)))
    qs  <- qs[sq>0]

thr_est.R L113/L136 searches the same unique(q) under a parameter-count
guard (ci > k+1)*(ci < (n-k-1)) instead of a percentage trim. In all three
the candidates are observed values, admissibility is a count under
q <= gamma, and ties are inseparable.

Notes
-----
Synthetic data, plus hansen/dur_john.dat where present. `_hansen_rule` is
an independent transcription of the R, written from the source rather than
from the Python. The one deviation is GRID_MAX_POINTS: Hansen does not cap
the search. The cap must keep every retained value one of his and be
deterministic; it need not leave tau_hat unchanged, and each test says
which of the two it asserts.
"""

from __future__ import annotations

import math
import os
import sys

import numpy as np
import pytest

_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

import core_io  # noqa: E402

tr = core_io.load_sibling("10_SQ2_threshold.py", "_threshold_for_grid_test")

_HANSEN_DAT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           "hansen", "dur_john.dat")


# --------------------------------------------------------------------------
# An independent transcription of Hansen's R, used as the oracle
# --------------------------------------------------------------------------
def _hansen_rule(q: np.ndarray, trim_per: float) -> np.ndarray:
    """Return Hansen's candidate thresholds, transcribed line by line.

    The source is thr_test.R L83-91 / thr_het.R L105-113.

    Parameters
    ----------
    q : numpy.ndarray
        The threshold variable.
    trim_per : float
        Hansen's trim share.

    Returns
    -------
    numpy.ndarray
        The admissible unique values of `q`, ascending.
    """
    n = len(q)
    qs = np.unique(q)                                     # qs <- unique(q)
    qq = np.array([np.sum(q == v) for v in qs])           # colSums(q==qs[r])
    cqq = np.cumsum(qq)                                   # cqq <- cumsum(qq)
    sq = (cqq >= math.floor(n * trim_per)) & (cqq <= math.floor(n * (1 - trim_per)))
    return qs[sq]


def _sample(n: int = 400, seed: int = 3, ties: bool = False) -> np.ndarray:
    """Draw a synthetic FIAR-like sample from a gamma distribution.

    Parameters
    ----------
    n : int, default 400
        Sample size.
    seed : int, default 3
        Seed of the generator.
    ties : bool, default False
        Round to three decimals to force heavy ties.

    Returns
    -------
    numpy.ndarray
        The sample.
    """
    rng = np.random.default_rng(seed)
    q = rng.gamma(2.0, 0.006, n)
    if ties:
        q = np.round(q, 3)
    return q


def _grid(q, cap=None, floor=None):
    """Build the pipeline grid: a regime floor and no trim.

    Parameters
    ----------
    q : numpy.ndarray
        The threshold variable.
    cap : int or None, optional
        Grid cap; tr.GRID_MAX_POINTS when None.
    floor : float or None, optional
        Regime floor; tr.MIN_REGIME_FRAC when None.

    Returns
    -------
    numpy.ndarray
        The candidate grid.
    """
    return tr.build_threshold_grid(
        q,
        tr.GRID_MAX_POINTS if cap is None else cap,
        tr.MIN_REGIME_FRAC if floor is None else floor,
    )


def _grid_trim(q, trim, cap=None, floor=0.0):
    """Build the grid under Hansen's quantile trim.

    Used by the tests whose subject is his trim: the agreement with the
    published R and the bounds check.

    Parameters
    ----------
    q : numpy.ndarray
        The threshold variable.
    trim : float
        Hansen's trim share.
    cap : int or None, optional
        Grid cap; tr.GRID_MAX_POINTS when None.
    floor : float, default 0.0
        Regime floor.

    Returns
    -------
    numpy.ndarray
        The candidate grid.
    """
    return tr.build_threshold_grid_hansen_trim(
        q, trim,
        tr.GRID_MAX_POINTS if cap is None else cap,
        floor,
    )


# =============================================================
# 1. Every candidate is an OBSERVED value
# =============================================================
class TestCandidatesAreObserved:
    @pytest.mark.parametrize("ties", [False, True])
    @pytest.mark.parametrize("n", [120, 400, 2000])
    def test_every_candidate_is_an_observed_q(self, n: int, ties: bool) -> None:
        q = _sample(n, ties=ties)
        grid = _grid(q)
        observed = set(q.tolist())
        assert grid.size > 0
        assert all(g in observed for g in grid.tolist()), (
            "a candidate threshold is not an observed FIAR value — the grid is "
            "interpolating, which Hansen never does and which reports a "
            "threshold no tract sits at")

    def test_capped_grid_is_still_all_observed(self) -> None:
        # The cap is where interpolation would creep back in.
        q = _sample(3000)
        grid = _grid(q, cap=300)
        assert len(grid) <= 300
        assert set(grid.tolist()) <= set(q.tolist())

    def test_an_interpolating_rule_would_fail_this(self) -> None:
        """A quantile-value grid leaves the observed set, so the check bites."""
        q = _sample(400)
        interpolated = np.quantile(q, np.linspace(0.15, 0.85, 50), method="linear")
        assert not set(interpolated.tolist()) <= set(q.tolist())


# =============================================================
# 2. The split partitions every tract
# =============================================================
class TestSplitPartitions:
    @pytest.mark.parametrize("ties", [False, True])
    def test_below_and_above_partition_the_sample(self, ties: bool) -> None:
        q = _sample(400, ties=ties)
        for g in _grid(q):
            below, above = q <= g, q > g
            assert int(below.sum()) + int(above.sum()) == len(q)
            assert not np.any(below & above)
            assert np.all(below | above)


# =============================================================
# 3. Trim and regime floor hold on ACTUAL counts
# =============================================================
class TestTrimAndRegimeFloor:
    @pytest.mark.parametrize("trim", [0.10, 0.15, 0.20])
    def test_counts_satisfy_hansens_bounds(self, trim: float) -> None:
        q = _sample(500)
        n = len(q)
        lo, hi = math.floor(n * trim), math.floor(n * (1 - trim))
        for g in _grid_trim(q, trim):
            c = int((q <= g).sum())
            assert lo <= c <= hi, f"gamma={g} leaves {c} tracts below; bounds [{lo}, {hi}]"

    def test_min_regime_frac_holds_on_tract_shares(self) -> None:
        q = _sample(500)
        n = len(q)
        for g in _grid(q):
            share = int((q <= g).sum()) / n
            assert tr.MIN_REGIME_FRAC <= share <= 1.0 - tr.MIN_REGIME_FRAC

    def test_low_regime_counts_matches_hansens_cumsum(self) -> None:
        q = _sample(300, ties=True)
        qs = np.unique(q)
        cumsum_rule = np.cumsum([np.sum(q == v) for v in qs])
        assert np.array_equal(tr.low_regime_counts(q, qs), cumsum_rule)


# =============================================================
# 4. Ties are never split across regimes
# =============================================================
class TestTiesAreNeverSplit:
    def test_tied_values_land_on_one_side(self) -> None:
        q = _sample(600, ties=True)
        # the sample must actually contain ties, or this proves nothing
        assert len(np.unique(q)) < len(q)
        for g in _grid(q):
            for v in np.unique(q):
                members = q == v
                sides = np.unique(q[members] <= g)
                assert len(sides) == 1, f"value {v} straddles gamma={g}"

    def test_a_candidate_equal_to_a_tied_value_takes_all_of_it(self) -> None:
        q = np.array([1.0] * 5 + [2.0] * 40 + [3.0] * 40 + [4.0] * 5)
        grid = _grid(q, floor=0.10)
        assert 2.0 in grid.tolist()
        assert int((q <= 2.0).sum()) == 45      # all five 1.0s and all forty 2.0s


# =============================================================
# 5. The cap: subset property, and its effect on tau_hat
# =============================================================
class TestCapBehaviour:
    def test_capped_grid_is_a_subset_of_the_uncapped_one(self) -> None:
        q = _sample(1500)
        big = _grid(q, cap=10**9)
        small = _grid(q, cap=100)
        assert set(small.tolist()) <= set(big.tolist())
        assert len(small) <= 100

    def test_cap_is_inert_when_not_binding(self) -> None:
        q = _sample(200)
        uncapped = _grid(q, cap=10**9)
        assert len(uncapped) <= 300      # so the default cap cannot bind
        assert np.array_equal(uncapped, _grid(q, cap=300))

    def test_same_tau_hat_capped_and_uncapped_on_a_small_sample(self) -> None:
        """Where the uncapped search is feasible, the cap does not move tau_hat.

        The sample has a clean break, so the argmin is well separated from
        neighbouring splits.
        """
        rng = np.random.default_rng(11)
        n = 600
        q = np.linspace(0.002, 0.05, n)
        y = np.where(q <= 0.02, 0.1 + 0.5 * q, -0.4 + 25.0 * q) + rng.normal(0, 0.004, n)
        X = np.empty((n, 0))
        tau_full, _, _ = tr.estimate_threshold(y, q, X, _grid(q, cap=10**9))
        tau_capped, _, _ = tr.estimate_threshold(y, q, X, _grid(q, cap=300))
        assert tau_full == tau_capped, (
            f"the cap moved tau_hat: uncapped {tau_full!r} vs capped {tau_capped!r}")

    def test_none_means_the_full_hansen_search(self) -> None:
        """GRID_MAX_POINTS None means the full search, as an unreachable cap.

        The point estimator searches every admissible observed value.
        """
        q = _sample(4000)
        assert tr.GRID_MAX_POINTS is None
        full = _grid(q, cap=None)
        assert np.array_equal(full, _grid(q, cap=10**9))
        assert len(full) > 300, "the sample must be big enough for this to mean something"
        assert set(full.tolist()) <= set(q.tolist())

    def test_confirmatory_existence_test_uses_the_full_grid(self) -> None:
        """The existence test searches the same full grid as the point estimate.

        The statistic is a supremum over the candidate set, so a reduced set
        would change it; the two grids must be identical, not nested.
        """
        q = _sample(4000)
        assert tr.EXISTENCE_GRID_MAX_POINTS is None, (
            "the confirmatory existence test must not run on a reduced grid")
        assert np.array_equal(_grid(q, cap=tr.GRID_MAX_POINTS),
                              _grid(q, cap=tr.EXISTENCE_GRID_MAX_POINTS))


    def test_cap_is_deterministic(self) -> None:
        q = _sample(5000)
        assert np.array_equal(_grid(q, cap=300), _grid(q, cap=300))


# =============================================================
# 6. Agreement with Hansen's own rule, incl. on his own data
# =============================================================
class TestAgreesWithHansensRule:
    @pytest.mark.parametrize("trim", [0.10, 0.15, 0.20])
    @pytest.mark.parametrize("ties", [False, True])
    def test_matches_the_transcribed_r_when_the_cap_does_not_bind(
            self, trim: float, ties: bool) -> None:
        """Without floor and cap, the grid equals Hansen's trim rule exactly."""
        q = _sample(400, ties=ties)
        ours = _grid_trim(q, trim, cap=10**9, floor=0.0)
        assert np.array_equal(ours, _hansen_rule(q, trim))

    def test_matches_on_hansens_own_durlauf_johnson_data(self) -> None:
        """The grid matches Hansen's rule on his own data.

        The variable is GDP60, column 1 of dur_john.dat after his exclusions.
        The grid rule depends on q alone, so the design difference documented
        in sq2_validate_hansen.py does not reach it.
        """
        if not os.path.exists(_HANSEN_DAT):
            pytest.skip("hansen/dur_john.dat not present")
        raw = np.loadtxt(_HANSEN_DAT)
        # growth.R drops rows carrying -999 in columns 5 and 6 (1-based).
        keep = (raw[:, 4] != -999) & (raw[:, 5] != -999)
        q = raw[keep, 0]
        assert len(q) > 50
        for trim in (0.10, 0.15, 0.20):
            ours = _grid_trim(q, trim, cap=10**9, floor=0.0)
            assert np.array_equal(ours, _hansen_rule(q, trim)), f"trim={trim}"

    def test_project_floor_only_ever_removes_candidates(self) -> None:
        """The regime floor only removes candidates from the observed values.

        The floor is the whole admissibility rule, so the grid must be a
        subset of every observed value, _hansen_rule(q, 0.0).
        """
        q = _sample(400)
        unrestricted = set(_hansen_rule(q, 0.0).tolist())
        ours = set(_grid(q, cap=10**9).tolist())
        assert ours <= unrestricted

    def test_the_regime_floor_now_binds(self) -> None:
        """The regime floor binds.

        With no trim, the floor is the only admissibility rule; without it
        the grid would run to the ends of the support and a candidate could
        leave one regime with a handful of tracts.
        """
        q = _sample(1000)
        floored = _grid(q, cap=10**9, floor=tr.MIN_REGIME_FRAC)
        unfloored = _grid(q, cap=10**9, floor=0.0)
        assert len(floored) < len(unfloored)
        assert set(floored.tolist()) <= set(unfloored.tolist())
        n = len(q)
        for g in floored:
            c = int((q <= g).sum())
            assert tr.MIN_REGIME_FRAC * n <= c <= (1.0 - tr.MIN_REGIME_FRAC) * n
