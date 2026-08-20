"""
tests/test_sq2_threshold_grid.py — the candidate grid is Hansen's, on tracts
============================================================================
WHAT THIS PROVES. That `build_threshold_grid` reproduces the candidate-threshold
rule of Hansen's supplied code, with the sample counted in TRACTS.

HIS RULE, quoted rather than paraphrased. thr_test.R L83-91 and thr_het.R
L105-113 are byte-identical:

    qs  <- unique(q)
    for (r in 1:qn) qq[r] <- colSums(q==qs[r])
    cqq <- cumsum(qq)
    sq  <- (cqq >= floor(n*trim_per)) * (cqq <= floor(n*(1-trim_per)))
    qs  <- qs[sq>0]

thr_est.R L113/L136 searches the same `unique(q)` under a parameter-count guard
`(ci > k+1)*(ci < (n-k-1))` instead of a percentage trim. In all three: the
candidates are OBSERVED values, admissibility is a COUNT under `q <= gamma`, and
ties are inseparable because the candidate set is the unique values.

_hansen_rule() below is an INDEPENDENT transcription of that R, written from the
source rather than from the Python. Testing the implementation against a
paraphrase of itself would prove nothing; testing it against a second reading of
the published code is the point.

THE ONE DEVIATION, tested as such. GRID_MAX_POINTS caps the search. Hansen does
not cap. The cap is required to keep the subset property (every retained value
is one of his) and to be deterministic; it is NOT required to leave tau_hat
unchanged, and the tests below say exactly which of those two they assert.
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
    """thr_test.R L83-91 / thr_het.R L105-113, transcribed line by line."""
    n = len(q)
    qs = np.unique(q)                                     # qs <- unique(q)
    qq = np.array([np.sum(q == v) for v in qs])           # colSums(q==qs[r])
    cqq = np.cumsum(qq)                                   # cqq <- cumsum(qq)
    sq = (cqq >= math.floor(n * trim_per)) & (cqq <= math.floor(n * (1 - trim_per)))
    return qs[sq]


def _sample(n: int = 400, seed: int = 3, ties: bool = False) -> np.ndarray:
    rng = np.random.default_rng(seed)
    q = rng.gamma(2.0, 0.006, n)
    if ties:                       # force heavy ties: round to 3 decimals
        q = np.round(q, 3)
    return q


def _grid(q, cap=None, floor=None):
    """THE PIPELINE RULE (D-B, 2026-08-20): regime floor only, no trim."""
    return tr.build_threshold_grid(
        q,
        tr.GRID_MAX_POINTS if cap is None else cap,
        tr.MIN_REGIME_FRAC if floor is None else floor,
    )


def _grid_trim(q, trim, cap=None, floor=0.0):
    """HANSEN'S RULE, named explicitly. Used by the tests whose subject IS his
    quantile trim -- the agreement-with-published-R block below, and the bounds
    check. The pipeline no longer has a trim, so these tests would otherwise be
    testing a rule nothing implements."""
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
        """Guard the guard: a quantile-VALUE grid really does leave the observed
        set, so the assertion above has teeth."""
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
                sides = np.unique((q[members] <= g))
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
        """The property asked for: where the uncapped search is feasible, the cap
        must not move tau_hat. Run on a sample with a clean break so the argmin
        is well separated rather than a coin flip between neighbouring splits."""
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
        """GRID_MAX_POINTS is None since the benchmark: the point estimator
        searches every admissible observed value. None must mean exactly that,
        and must equal an unreachably large cap."""
        q = _sample(4000)
        assert tr.GRID_MAX_POINTS is None
        full = _grid(q, cap=None)
        assert np.array_equal(full, _grid(q, cap=10**9))
        assert len(full) > 300, "the sample must be big enough for this to mean something"
        assert set(full.tolist()) <= set(q.tolist())

    def test_confirmatory_existence_test_uses_the_full_grid(self) -> None:
        """The existence statistic is a SUPREMUM over the candidate set, so
        reducing the set changes the statistic. The confirmatory CER/CDI/DII test
        therefore searches the same full admissible support as the point
        estimator -- the two grids must be identical, not merely nested."""
        q = _sample(4000)
        assert tr.EXISTENCE_GRID_MAX_POINTS is None, (
            "the confirmatory existence test must not run on a reduced grid")
        assert np.array_equal(_grid(q, cap=tr.GRID_MAX_POINTS),
                              _grid(q, cap=tr.EXISTENCE_GRID_MAX_POINTS))

    def test_no_dormant_reduced_grid_option_exists(self) -> None:
        """There is no approved use case for a reduced existence grid, so there
        is no constant offering one. The cap MECHANISM stays (build_threshold_grid
        still honours max_points, and the tests above cover it) -- what must not
        exist is a pre-baked reduced setting sitting ready to be switched on."""
        assert not hasattr(tr, "EXISTENCE_GRID_MAX_POINTS_REDUCED")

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
        """With min_regime_frac disabled and the cap inert, the Python grid must
        equal Hansen's rule EXACTLY -- his trim is then the only restriction."""
        q = _sample(400, ties=ties)
        ours = _grid_trim(q, trim, cap=10**9, floor=0.0)
        assert np.array_equal(ours, _hansen_rule(q, trim))

    def test_matches_on_hansens_own_durlauf_johnson_data(self) -> None:
        """The published dataset, on the variable Hansen thresholds on (GDP60,
        column 1 of dur_john.dat after his own exclusions). Structurally
        equivalent: the grid rule depends on q alone, so the design difference
        documented in sq2_validate_hansen.py does not reach it."""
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
        """The regime floor must be a RESTRICTION of the observed-value candidate
        set, never an extension of it.

        Since D-B the comparison set is Hansen's UNTRIMMED set (trim = 0), not
        his 15% one: the floor is now the whole admissibility rule, so what it
        has to be a subset of is every observed value, which is exactly
        _hansen_rule(q, 0.0)."""
        q = _sample(400)
        unrestricted = set(_hansen_rule(q, 0.0).tolist())
        ours = set(_grid(q, cap=10**9).tolist())
        assert ours <= unrestricted

    def test_the_regime_floor_now_binds(self) -> None:
        """The inverse of what this test used to assert, and deliberately so.

        Before D-B the floor was inert: TRIM_FRACTION = 0.15 already implied the
        0.10 floor, so removing the floor changed nothing. D-B deleted the trim,
        which makes the floor the ONLY admissibility rule -- so it must now bind,
        or the grid would run to the ends of the support and a candidate could
        leave one regime with a handful of tracts. If this ever fails, the floor
        has stopped restricting anything and the pipeline has no admissibility
        rule at all."""
        q = _sample(1000)
        floored = _grid(q, cap=10**9, floor=tr.MIN_REGIME_FRAC)
        unfloored = _grid(q, cap=10**9, floor=0.0)
        assert len(floored) < len(unfloored)
        assert set(floored.tolist()) <= set(unfloored.tolist())
        n = len(q)
        for g in floored:
            c = int((q <= g).sum())
            assert tr.MIN_REGIME_FRAC * n <= c <= (1.0 - tr.MIN_REGIME_FRAC) * n
