"""Tests for the segmented-regression robustness check of SQ2.

The tests run sq2_segmented.fit_cell and sq2_segmented.build_table. They
check that a known kink is recovered inside its confidence interval, that
the table carries the declared columns for every cell, and that a straight
line gives no Davies evidence of a breakpoint.

Notes
-----
Synthetic data only; skipped when piecewise_regression is not installed.
"""
from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("piecewise_regression")

SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
sys.path.insert(0, SRC)
import sq2_segmented as S  # noqa: E402

SEED = 7


def _kink(n: int, psi: float, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Draw a noisy continuous kink with slope 0.5 below and 2.5 above.

    Parameters
    ----------
    n : int
        Number of points.
    psi : float
        Breakpoint on the x scale.
    rng : numpy.random.Generator
        Random number generator for x and the noise.

    Returns
    -------
    x : numpy.ndarray
        Uniform draws on [0, 1].
    y : numpy.ndarray
        Kinked line plus normal noise with standard deviation 0.05.
    """
    x =rng.uniform(0.0, 1.0, n)
    y = 1.0 + 0.5 * x + 2.0 * np.maximum(x - psi, 0.0) + rng.normal(0.0, 0.05, n)
    return x, y


def test_a_known_breakpoint_is_recovered_within_its_interval():
    rng = np.random.default_rng(0)
    x, y = _kink(2000, 0.4, rng)
    r = S.fit_cell(x, y, start=0.5, seed=SEED)
    assert r["converged"]
    assert r["breakpoint_ci_low"] <= 0.4 <= r["breakpoint_ci_high"]
    assert abs(r["slope_change"] - (r["slope_above"] - r["slope_below"])) < 1e-12


def test_the_table_has_the_declared_columns_for_every_cell(tmp_path):
    rng = np.random.default_rng(1)
    stem_of = lambda o, v, s: f"{o}_{v}_{s}"  # noqa: E731
    rows = []
    for outcome in S.OUTCOMES:
        stem = stem_of(outcome, S.CANDIDATE, S.SPECIFICATION)
        x, y = _kink(500, 0.4, rng)
        pd.DataFrame({"fiar": x, "outcome_value": y}).to_parquet(
            tmp_path / f"threshold_h3_panel_{stem}.parquet")
        gamma = np.sort(x)[25:475]
        pd.DataFrame({"gamma": gamma,
                      "accepted_robust": (gamma > 0.35) & (gamma < 0.45)}).to_parquet(
            tmp_path / f"threshold_h3_lr_profile_{stem}.parquet")
        rows.append({"outcome": outcome, "outcome_label": f"{outcome} label",
                     "threshold_variable": S.CANDIDATE, "specification": S.SPECIFICATION,
                     "intermediates_stem": stem, "is_thesis_primary_cell": outcome == "CER",
                     "tau_hat": 0.41, "tau_ci_ok": True, "tau_ci_low": 0.35,
                     "tau_ci_high": 0.45, "tau_ci_n_components": 1})
    frame, _, inputs = S.build_table(str(tmp_path), pd.DataFrame(rows), SEED, stem_of)
    assert list(frame.columns) == list(S.COLUMNS)
    assert list(frame["outcome"]) == list(S.OUTCOMES)
    assert len(inputs) == 2 * len(S.OUTCOMES)
    assert (frame["seed"] == SEED).all()


def test_a_straight_line_gives_no_davies_evidence():
    rng = np.random.default_rng(2)
    x = rng.uniform(0.0, 1.0, 2000)
    y = 1.0 + 0.5 * x + rng.normal(0.0, 0.05, 2000)
    r = S.fit_cell(x, y, start=0.5, seed=SEED)
    assert r["davies_p"] > 0.05
