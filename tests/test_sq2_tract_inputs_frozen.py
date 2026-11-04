"""Tests that the unit-level input of the H3 threshold analysis is frozen.

The tests freeze the estimation input of H3: which units are estimated on
and their FIAR and outcome values. They ignore every estimated quantity
(tau_hat, p-values, coefficients), which may move. Per outcome they pin
the unit count, a SHA-256 over the sorted (unit_id, q, outcome_value)
triples, and the sum, minimum and maximum of FIAR and of the outcome; the
moments show which way the data moved when the digest fails.

Notes
-----
Reads the final-mode H3 panels of 10_SQ2_threshold.py, skips when they
are absent and writes nothing. Only unit_id, q and outcome_value are
pinned. The key is the tract unit of
07b_tract_units.py: a retired 2010 code that carries policies is merged
with its 2020 successors, and every other tract is its own unit.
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

# The three columns that define the estimation input.
_PINNED_COLUMNS = ["unit_id", "q", "outcome_value"]


@dataclass(frozen=True)
class _Frozen:
    """Frozen description of one outcome's H3 panel.

    Attributes
    ----------
    n_units : int
        Number of rows, one per tract unit.
    sha256 : str
        Digest from `_digest` over the pinned columns.
    fiar_sum : float
        Sum of fiar.
    outcome_sum : float
        Sum of outcome_value.
    fiar_min : float
        Minimum of fiar.
    fiar_max : float
        Maximum of fiar.
    outcome_min : float
        Minimum of outcome_value.
    outcome_max : float
        Maximum of outcome_value.
    """

    n_units: int
    sha256: str
    fiar_sum: float
    outcome_sum: float
    fiar_min: float
    fiar_max: float
    outcome_min: float
    outcome_max: float


# ===================================================================
# Measured on the final-mode unit panels with a script that imports
# _panel_path, _load and _digest from this file; pasted verbatim. DII is the
# building deductible change. Re-measured 2026-11-04 on the author's panels
# after Batch A renamed the panel column fiar to q (COLUMN-NAMES): the digest
# covers the CSV header and moved, the earlier digests are reproduced exactly
# when the column is named fiar again, and counts and moments are unchanged.
# Panel file SHA-256:
# CDI threshold_h3_panel_CDI_FIAR_bivariate.parquet
# 42a948d98c765b505ecd1f399b7ad87f76485fe38519c94d3513b880e37e5e4f
# CER threshold_h3_panel_CER_FIAR_bivariate.parquet
# be32a70123c96d378f3fc967deeef397bfac496614e781b5a841ab98d2cd0ea8
# DII threshold_h3_panel_DII_FIAR_bivariate.parquet
# 9d19ec423b5ca162efa1c8055c31a13a85e238386f2228c6887cbc9f8a97e961
# ===================================================================
FROZEN: dict[str, _Frozen] = {
    "CDI": _Frozen(
        n_units=19607,
        sha256="79bc051e973ccdd18c21a539e88476f8bd7ce90d866a341034a3260d1f4ff998",
        fiar_sum=221.5713087429766, outcome_sum=-232.72541789494352,
        fiar_min=0.001365994536021856, fiar_max=0.08954628362973097,
        outcome_min=-0.6682667358588479, outcome_max=0.3621716751470881),
    "CER": _Frozen(
        n_units=20522,
        sha256="3106cbb8976f3870302d5cbdc7833a14b1f742c9297dc8504af8519e5528919b",
        fiar_sum=231.1084130622042, outcome_sum=474.983831090612,
        fiar_min=0.001365994536021856, fiar_max=0.08954628362973097,
        outcome_min=-13.404255319148936, outcome_max=1.0),
    "DII": _Frozen(
        n_units=19607,
        sha256="527f34b68824df7d74f9abc3522f73dc5dec809cb5183c73f38f13611e7f3274",
        fiar_sum=221.5713087429766, outcome_sum=269.8266212230788,
        fiar_min=0.001365994536021856, fiar_max=0.08954628362973097,
        outcome_min=-0.44175422567382366, outcome_max=0.997835497835498),
}



def _threshold_module():
    """Load 10_SQ2_threshold.py as a sibling module."""
    return core_io.load_sibling("10_SQ2_threshold.py", "_threshold_for_input_freeze")


def _panel_path(outcome: str) -> str:
    """Return the final-mode panel path that 10_SQ2_threshold.py writes.

    The path and the file stem come from the script itself, so the guard
    cannot compare against a file that nothing writes. The guard watches
    the final-mode panel because every reported number comes from it, and
    the smoke-mode panel can differ from it by a few tracts.
    """
    tr = _threshold_module()
    proc = tr.resolve_out_dirs("final", _REPO)["proc_dir"]
    # The frozen moments describe the FIAR bivariate cell.
    stem = tr.intermediates_stem(outcome, "FIAR", tr.SPEC_BIVARIATE)
    return os.path.join(proc, tr.THRESHOLD_H3_PANEL_TMPL.format(stem=stem))


def _load(outcome: str) -> pd.DataFrame:
    """Load the pinned columns of one outcome's panel, sorted by unit."""
    path = _panel_path(outcome)
    if not os.path.exists(path):
        pytest.skip(f"{os.path.basename(path)} not built "
                    "(run: python src/analysis/10_SQ2_threshold.py --mode final)")
    df = pd.read_parquet(path)
    missing = [c for c in _PINNED_COLUMNS if c not in df.columns]
    assert not missing, (
        f"{os.path.basename(path)} lost the pinned column(s) {missing}. The panel "
        "may gain and lose columns freely, but these three are the estimation "
        "input and a consumer that drops one has changed what was estimated.")
    return df[_PINNED_COLUMNS].sort_values("unit_id").reset_index(drop=True)


def _digest(df: pd.DataFrame) -> str:
    """Return a SHA-256 over the sorted triples at 12 significant digits.

    Notes
    -----
    Twelve significant digits rather than the full repr let the digest
    survive a harmless change of write path, such as another pyarrow
    version's float handling. The precision is far finer than the one at
    which FIAR or the indicators are read, and far coarser than the one at
    which a real sample change would hide.
    """
    # LF line ends: to_csv's default is the platform's, so a CRLF digest
    # would hold on Windows only.
    return hashlib.sha256(df.to_csv(index=False, float_format="%.12g",
                                    lineterminator="\n").encode()).hexdigest()


@pytest.mark.parametrize("outcome", sorted(FROZEN))
class TestTractLevelInputFrozen:
    def test_one_row_per_unit(self, outcome: str) -> None:
        """Check that each outcome's panel has one row per unit_id.

        CDI and DII share one sample today; the check runs for each outcome
        on its own, so it still holds if that stops being true.
        """
        df = _load(outcome)
        assert len(df) == df["unit_id"].nunique(), (
            f"{outcome}: {len(df) - df['unit_id'].nunique():,} duplicated unit "
            "key(s) - the H3 sample must carry exactly one row per unit")

    def test_unit_count_unchanged(self, outcome: str) -> None:
        frozen = FROZEN[outcome]
        assert len(_load(outcome)) == frozen.n_units, (
            f"{outcome}: the estimation sample changed size.")

    def test_tract_level_values_unchanged(self, outcome: str) -> None:
        frozen = FROZEN[outcome]
        assert _digest(_load(outcome)) == frozen.sha256, (
            f"{outcome}: the unit-level (unit_id, fiar, outcome_value) input moved. "
            "Either the indicator construction or the sample changed. Check the "
            "per-outcome moments in the other tests in this class to see which "
            "way it moved.")

    def test_moments_unchanged(self, outcome: str) -> None:
        # Reported separately from the digest so a failure names the direction.
        frozen = FROZEN[outcome]
        df = _load(outcome)
        for col, got, want in (
            ("fiar sum", float(df["q"].sum()), frozen.fiar_sum),
            ("fiar min", float(df["q"].min()), frozen.fiar_min),
            ("fiar max", float(df["q"].max()), frozen.fiar_max),
            ("outcome sum", float(df["outcome_value"].sum()), frozen.outcome_sum),
            ("outcome min", float(df["outcome_value"].min()), frozen.outcome_min),
            ("outcome max", float(df["outcome_value"].max()), frozen.outcome_max),
        ):
            assert got == pytest.approx(want, rel=1e-12), f"{outcome}: {col} moved"


def test_cdi_and_dii_share_one_sample() -> None:
    """Check that CDI and DII use the same survivor sample.

    Both need two years of in-force policies, so a divergence means one of
    the two sample filters moved.
    """
    cdi, dii = _load("CDI"), _load("DII")
    assert len(cdi) == len(dii)
    assert cdi["unit_id"].tolist() == dii["unit_id"].tolist()
    assert cdi["q"].tolist() == dii["q"].tolist()


def test_cer_sample_is_a_superset_of_the_survivor_sample() -> None:
    """Check that the CER sample contains the CDI/DII survivor sample.

    CER also carries complete exits. A change that swapped one sample rule
    for the other would fail here before it moved any estimate.
    """
    cer = set(_load("CER")["unit_id"])
    survivors = set(_load("CDI")["unit_id"])
    assert survivors <= cer, (
        f"{len(survivors - cer):,} survivor unit(s) are absent from the CER sample")
