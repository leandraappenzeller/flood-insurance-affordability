"""test_sq2_tract_inputs_frozen.py - the H3 estimation input is frozen

COVERS    10_SQ2_threshold; core_io.load_sibling
PINS      -
FIXTURES  -
DATA      needs 10's threshold_h3 panels; 14 of 14 ids skip without it
REGISTER  C20; C4-R; CL-4.7; D4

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
(unit_id, fiar, outcome_value) triples (fips11 before C20), and the sum/min/max of FIAR and of the
outcome. The digest is the real check; the moments exist so that a failure says
WHICH direction the data moved instead of only "the hash differs".

WHAT IS NOT PINNED, deliberately. The `weight` column. It is on its way out of
this artefact, and pinning it would make this file fail for the very change it
exists to protect.

SOURCE OF THE FROZEN VALUES — RE-PINNED AT THE ONE RE-FREEZE (C4-R, 2026-09-15)
====================================================================
MEASURED by the author on 2026-09-15 12:29 with the C4-R measurement script
(d3_measure_tract_inputs.py, which reproduces _panel_path, _load and _digest of
this file line for line), repo HEAD 1d99e59, against the FINAL-mode panels of run
B: threshold_h3_manifest executed_utc 2026-09-14T19:13:42Z, git 1657ca7, on the
2026-08-25 OpenFEMA v2 re-pull. Panel file SHA-256 (provenance only):
  CER threshold_h3_panel_CER_FIAR_bivariate.parquet  3205090b...aa0ced5
  CDI threshold_h3_panel_CDI_FIAR_bivariate.parquet  2d6861e3...6dcf81d
  DII threshold_h3_panel_DII_FIAR_bivariate.parquet  5ed2d016...49b739
All three hit the run-B protocol (25,501 / 23,463 / 23,463) with one row per
fips11. The block below is pasted verbatim from that output.

Superseded pins (2026-08-07, pre-re-pull): 26,309 / 23,690 / 23,690 tracts, CER
sha256 a2f6cc92..., CDI 9f7f51b3..., DII 93081259.... The guard was re-pointed
from the smoke tree to the final one on 2026-09-14 (author decision 3a): the old
claim that "smoke and final differ only in bootstrap draw count, never in the
panel" proved false in practice (the two panels differed by 4 and 1 tracts), so
the freeze watches `--mode final` and nothing else.

C20 - TREATMENT A (95b925a; CL-4.7, 2026-09-30)
===============================================
The H3 observation is a TRACT UNIT since C20 (07b_tract_units.py: a retired 2010
code carrying policies merged with its 2020 successors; every other tract its own
unit). What C20 made false here, and only that, is changed: the key is unit_id
(not fips11), the counts are 21,013 / 19,607 / 19,607 units, and the digest and
moments describe the unit panel. What the file proves is unchanged: the
estimation input is frozen, one row per key, CDI and DII share one sample, CER's
sample contains the survivors. The FROZEN block below was RE-PINNED (C20) from
the author's run of scripts/c20_measure_pins.py (2026-09-30, HEAD ff291c3), which
reproduces _panel_path, _load and _digest of this file by importing them; it is
pasted verbatim.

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
_PINNED_COLUMNS = ["unit_id", "fiar", "outcome_value"]     # C20: unit_id, not fips11


@dataclass(frozen=True)
class _Frozen:
    n_units: int
    sha256: str
    fiar_sum: float
    outcome_sum: float
    fiar_min: float
    fiar_max: float
    outcome_min: float
    outcome_max: float


# ===================================================================
# AUTHOR-MEASURED 2026-09-30T11:20:29Z (scripts/c20_measure_pins.py, HEAD
# ff291c3; duckdb 1.5.4, python 3.12.13; final-mode unit panels of the C20
# chain). Pasted verbatim. Panel file SHA-256 (provenance only):
# CDI threshold_h3_panel_CDI_FIAR_bivariate.parquet
# 439ac2744f62cccd2887e7dc3ce9146907921aa5428c00723f136d8997f702b6
# CER threshold_h3_panel_CER_FIAR_bivariate.parquet
# 6be695bf6fd76673d00213b5f134317583e63221ce4aea58e7b14b46113c4bec
# DII threshold_h3_panel_DII_FIAR_bivariate.parquet
# b226f8d9a593eec0612fe5c3a9b1d2845c415d8ba11b246b8020aa806b2baf31
# Superseded (pre-C20 tract pins, d3_measure_tract_inputs.py, HEAD 1d99e59,
# 2026-09-15): 25,501 / 23,463 / 23,463 tracts, CER sha256 c68fe73f...,
# CDI 646c6537..., DII 3180b9b0....
# ===================================================================
FROZEN: dict[str, _Frozen] = {
    "CDI": _Frozen(
        n_units=19607,
        sha256="e0619a476891046e4b3361b5e58bd6d8172c6825ea5025d2ec0b4f222940142e",
        fiar_sum=221.5713087429766, outcome_sum=-232.72541789494352,
        fiar_min=0.001365994536021856, fiar_max=0.08954628362973097,
        outcome_min=-0.6682667358588479, outcome_max=0.3621716751470881),
    "CER": _Frozen(
        n_units=21013,
        sha256="0f7e6f3704b6a4ad8c1d86b4293d2f7cca9dbe168391bb53989ccf60308f3318",
        fiar_sum=236.00765080433303, outcome_sum=271.5814501382311,
        fiar_min=0.001365994536021856, fiar_max=0.08954628362973097,
        outcome_min=-20.666666666666668, outcome_max=1.0),
    "DII": _Frozen(
        n_units=19607,
        sha256="b3e66ce55c7db512fbbe5efd0fd2877952139ed14006246122958a99180db9b6",
        fiar_sum=221.5713087429766, outcome_sum=218.47551443071845,
        fiar_min=0.001365994536021856, fiar_max=0.08954628362973097,
        outcome_min=-0.4827586206896552, outcome_max=1.0037593984962407),
}

# STAGED, NOT LIVE: SQ2-DED (run_sq2ded). From SQ2-DED the DII panel carries the
# BUILDING deductible change, so the DII pin moves; same units, same FIAR, CER
# and CDI unchanged. Measured with scripts/c20_measure_pins.py on the worktree
# dry run (HEAD 51a1c66, duckdb 1.5.4, 2026-10-17T15:46:20Z), panel
# threshold_h3_panel_DII_FIAR_bivariate.parquet 24cccf8d...93c146. After
# run_sq2ded the author sets SQ2DED_REPIN = True (or pastes her own
# c20_measure_pins.py output over the DII entry) and drops the old pin.
_SQ2DED_FROZEN_DII = _Frozen(
    n_units=19607,
    sha256="357009897725683ace7f6ae884ac1538c6ad26f8c91602f9ee2474d653b626c4",
    fiar_sum=221.5713087429766, outcome_sum=269.8266212230788,
    fiar_min=0.001365994536021856, fiar_max=0.08954628362973097,
    outcome_min=-0.44175422567382366, outcome_max=0.997835497835498)
SQ2DED_REPIN: bool = False
if SQ2DED_REPIN:
    FROZEN["DII"] = _SQ2DED_FROZEN_DII


def _threshold_module():
    return core_io.load_sibling("10_SQ2_threshold.py", "_threshold_for_input_freeze")


def _panel_path(outcome: str) -> str:
    """The path the SCRIPT writes, asked of the script. Never re-spelled here —
    a hardcoded path is how the smoke regression guard in test_threshold_h3.py
    came to compare against an artefact nothing had written for five days.

    FINAL MODE since 2026-09-14 (T-003, author decision 3a). This resolved the
    SMOKE tree until then, so the guard watched an artefact the thesis does not
    cite, while the final-mode panel — the one every reported number comes from —
    was unwatched. The two had drifted apart by the time it was noticed
    (25,505 vs 25,501 tracts on CER, 23,462 vs 23,463 on CDI/DII): exactly the
    divergence a frozen-input guard exists to catch, and this one could not see
    it. Asking the script for the FINAL path keeps the property the first
    paragraph is about while watching the artefact that is cited.
    """
    tr = _threshold_module()
    proc = tr.resolve_out_dirs("final", _REPO)["proc_dir"]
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
                    "(run: python src/10_SQ2_threshold.py --mode final)")
    df = pd.read_parquet(path)
    missing = [c for c in _PINNED_COLUMNS if c not in df.columns]
    assert not missing, (
        f"{os.path.basename(path)} lost the pinned column(s) {missing}. The panel "
        "may gain and lose columns freely, but these three ARE the estimation "
        "input and a consumer that drops one has changed what was estimated.")
    return df[_PINNED_COLUMNS].sort_values("unit_id").reset_index(drop=True)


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
        """n_rows == n_unique(unit_id) (C20), asserted INDEPENDENTLY for CER, CDI and
        DII. CDI and DII currently share one estimation sample, so a single
        check would cover both by accident; guarding each outcome on its own
        means the day that stops being true, the guard still holds."""
        df = _load(outcome)
        assert len(df) == df["unit_id"].nunique(), (
            f"{outcome}: {len(df) - df['unit_id'].nunique():,} duplicated unit "
            "key(s) - the H3 sample must carry exactly one row per unit")

    def test_tract_count_unchanged(self, outcome: str) -> None:
        frozen = FROZEN[outcome]
        assert len(_load(outcome)) == frozen.n_units, (
            f"{outcome}: the estimation sample changed size. Removing the "
            "regression weight must not move the sample — see docs/decisions_sq2.md "
            "entry D4, which states the samples are preserved.")

    def test_tract_level_values_unchanged(self, outcome: str) -> None:
        frozen = FROZEN[outcome]
        assert _digest(_load(outcome)) == frozen.sha256, (
            f"{outcome}: the unit-level (unit_id, fiar, outcome_value) input moved. "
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
    assert cdi["unit_id"].tolist() == dii["unit_id"].tolist()
    assert cdi["fiar"].tolist() == dii["fiar"].tolist()


def test_cer_sample_is_a_superset_of_the_survivor_sample() -> None:
    """CER additionally carries complete exits, so its tract set must CONTAIN the
    CDI/DII one. A refactor that quietly swapped one sample rule for the other
    would break this before it broke any estimate."""
    cer = set(_load("CER")["unit_id"])
    survivors = set(_load("CDI")["unit_id"])
    assert survivors <= cer, (
        f"{len(survivors - cer):,} survivor unit(s) are absent from the CER sample")
