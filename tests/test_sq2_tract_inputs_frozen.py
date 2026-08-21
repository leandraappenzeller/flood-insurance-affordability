"""
tests/test_sq2_tract_inputs_frozen.py — the H3 estimation INPUT is frozen
=========================================================================
WHAT THIS PROVES. That the tract-level data entering the H3 threshold analysis —
which tracts, their FIAR, and their CER/CDI/DII values — is exactly what it was
before the equal-tract refactor of 2026-08-07 (docs/decisions_sq2.md, entry D4).

WHY IT EXISTS, AND WHY IT EXISTS *FIRST*. The refactor removes policy weighting
from the H3 estimator. The one failure mode that would invalidate every result
and be hardest to notice is the sample or the indicators moving with it: a
weighting change has no business touching which tracts are estimated on, or what
their outcome values are, but the weight column is built beside the sample
filters and read by the same functions. So the input is pinned BEFORE the
estimator is touched, and this file is deliberately blind to every estimated
quantity — no tau_hat, no p-value, no coefficient. Those are SUPPOSED to move.

WHAT IS PINNED. Per outcome: the tract count, a SHA-256 over the sorted
(fips11, fiar, outcome_value) triples, and the sum/min/max of FIAR and of the
outcome. The digest is the real check; the moments exist so that a failure says
WHICH direction the data moved instead of only "the hash differs".

WHAT IS NOT PINNED, deliberately. The `weight` column. It is on its way out of
this artefact, and pinning it would make this file fail for the very change it
exists to protect.

SOURCE OF THE FROZEN VALUES. A `--mode smoke` run of `src/10_SQ2_threshold.py` at
commit a8f9b9f, i.e. BEFORE any part of the D4 refactor. Smoke and final differ
only in bootstrap draw count, never in the panel, so a smoke-built panel pins the
input for both — and the tract counts below match the author's final-mode
baseline artefact exactly (26,309 / 23,690 / 23,690), which is the evidence that
this freeze describes the citable sample and not a smoke artefact of its own.

This test WRITES NOTHING and skips loudly when the panel has not been built.
"""

from __future__ import annotations

import hashlib
import os
import sys
from dataclasses import dataclass

import pandas as pd
import pytest

_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

import core_io  # noqa: E402

_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# The three columns that define the estimation input. `weight` is excluded on
# purpose — see the module docstring.
_PINNED_COLUMNS = ["fips11", "fiar", "outcome_value"]


@dataclass(frozen=True)
class _Frozen:
    n_tracts: int
    sha256: str
    fiar_sum: float
    outcome_sum: float
    fiar_min: float
    fiar_max: float
    outcome_min: float
    outcome_max: float


FROZEN: dict[str, _Frozen] = {
    "CER": _Frozen(
        n_tracts=26309,
        sha256="a2f6cc9254d31c1e8ccd5a092c3b83fb308609cb807336cf77475b038f20ea44",
        fiar_sum=292.0900105816005, outcome_sum=666.7313364071101,
        fiar_min=0.001365994536021856, fiar_max=0.08954628362973097,
        outcome_min=-41.0, outcome_max=1.0),
    "CDI": _Frozen(
        n_tracts=23690,
        sha256="9f7f51b305b4ac2db951d10dba0b9045eb9626e3a30a6ce3318f7b354b8edf2d",
        fiar_sum=264.28905604236354, outcome_sum=-243.67749614236962,
        fiar_min=0.001365994536021856, fiar_max=0.08954628362973097,
        outcome_min=-0.6682667358588479, outcome_max=0.3619639799688461),
    "DII": _Frozen(
        n_tracts=23690,
        sha256="93081259a7ccdb2cd017f1eaa66290aae97103ab94e05d0607417e8f529f21f9",
        fiar_sum=264.28905604236354, outcome_sum=259.1040587935578,
        fiar_min=0.001365994536021856, fiar_max=0.08954628362973097,
        outcome_min=-0.4827586206896552, outcome_max=1.0612397311426438),
}


def _threshold_module():
    return core_io.load_sibling("10_SQ2_threshold.py", "_threshold_for_input_freeze")


def _panel_path(outcome: str) -> str:
    """The path the SCRIPT writes, asked of the script. Never re-spelled here —
    a hardcoded path is how the smoke regression guard in test_threshold_h3.py
    came to compare against an artefact nothing had written for five days."""
    tr = _threshold_module()
    proc = tr.resolve_out_dirs("smoke", _REPO)["proc_dir"]
    # The stem is built by the script's own intermediates_stem(), for the same
    # reason the path is: re-spelling either here is how a guard comes to compare
    # against an artefact nothing wrote. These frozen moments are the FIAR
    # BIVARIATE cell, which is the cell 10 wrote before 2026-08-21.
    stem = tr.intermediates_stem(outcome, "FIAR", tr.SPEC_BIVARIATE)
    return os.path.join(proc, tr.THRESHOLD_H3_PANEL_TMPL.format(stem=stem))


def _load(outcome: str) -> pd.DataFrame:
    path = _panel_path(outcome)
    if not os.path.exists(path):
        pytest.skip(f"{os.path.basename(path)} not built "
                    "(run: python src/10_SQ2_threshold.py --mode smoke)")
    df = pd.read_parquet(path)
    missing = [c for c in _PINNED_COLUMNS if c not in df.columns]
    assert not missing, (
        f"{os.path.basename(path)} lost the pinned column(s) {missing}. The panel "
        "may gain and lose columns freely, but these three ARE the estimation "
        "input and a consumer that drops one has changed what was estimated.")
    return df[_PINNED_COLUMNS].sort_values("fips11").reset_index(drop=True)


def _digest(df: pd.DataFrame) -> str:
    """SHA-256 over the sorted triples at 12 significant digits.

    12g rather than full repr: parquet round-trips float64 exactly, but the digest
    should survive a harmless change of write path (e.g. a different pyarrow
    version's float handling) while still failing on any change a reader could
    see. 12 significant digits is far below the precision at which FIAR or the
    indicators are interpreted and far above the precision at which a genuine
    sample change would hide."""
    return hashlib.sha256(df.to_csv(index=False, float_format="%.12g").encode()).hexdigest()


@pytest.mark.parametrize("outcome", sorted(FROZEN))
class TestTractLevelInputFrozen:
    def test_one_row_per_unique_tract(self, outcome: str) -> None:
        """n_rows == n_unique(fips11), asserted INDEPENDENTLY for CER, CDI and
        DII. CDI and DII currently share one estimation sample, so a single
        check would cover both by accident; guarding each outcome on its own
        means the day that stops being true, the guard still holds."""
        df = _load(outcome)
        assert len(df) == df["fips11"].nunique(), (
            f"{outcome}: {len(df) - df['fips11'].nunique():,} duplicated tract "
            "key(s) — the H3 sample must carry exactly one row per tract")

    def test_tract_count_unchanged(self, outcome: str) -> None:
        frozen = FROZEN[outcome]
        assert len(_load(outcome)) == frozen.n_tracts, (
            f"{outcome}: the estimation sample changed size. Removing the "
            "regression weight must not move the sample — see docs/decisions_sq2.md "
            "entry D4, which states the samples are preserved.")

    def test_tract_level_values_unchanged(self, outcome: str) -> None:
        frozen = FROZEN[outcome]
        assert _digest(_load(outcome)) == frozen.sha256, (
            f"{outcome}: the tract-level (fips11, fiar, outcome_value) input moved. "
            "Either the indicator construction changed — which the D4 refactor "
            "forbids — or the sample did. Check the per-outcome moments in the "
            "other tests in this class to see which way it moved.")

    def test_moments_unchanged(self, outcome: str) -> None:
        # Reported separately from the digest so a failure names the direction.
        frozen = FROZEN[outcome]
        df = _load(outcome)
        for col, got, want in (
            ("fiar sum", float(df["fiar"].sum()), frozen.fiar_sum),
            ("fiar min", float(df["fiar"].min()), frozen.fiar_min),
            ("fiar max", float(df["fiar"].max()), frozen.fiar_max),
            ("outcome sum", float(df["outcome_value"].sum()), frozen.outcome_sum),
            ("outcome min", float(df["outcome_value"].min()), frozen.outcome_min),
            ("outcome max", float(df["outcome_value"].max()), frozen.outcome_max),
        ):
            assert got == pytest.approx(want, rel=1e-12), f"{outcome}: {col} moved"


def test_cdi_and_dii_share_one_sample() -> None:
    """CDI and DII run on the same survivor sample by construction (both need two
    years of in-force policies). If they ever diverge, one of the two filters
    moved and the D4 refactor is not the innocent party it claims to be."""
    cdi, dii = _load("CDI"), _load("DII")
    assert len(cdi) == len(dii)
    assert cdi["fips11"].tolist() == dii["fips11"].tolist()
    assert cdi["fiar"].tolist() == dii["fiar"].tolist()


def test_cer_sample_is_a_superset_of_the_survivor_sample() -> None:
    """CER additionally carries complete exits, so its tract set must CONTAIN the
    CDI/DII one. A refactor that quietly swapped one sample rule for the other
    would break this before it broke any estimate."""
    cer = set(_load("CER")["fips11"])
    survivors = set(_load("CDI")["fips11"])
    assert survivors <= cer, (
        f"{len(survivors - cer):,} survivor tract(s) are absent from the CER sample")
