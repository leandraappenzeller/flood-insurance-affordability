"""Test how far the main results depend on which counties and States are sampled.

The stage re-estimates the thesis main results on parts of their own
estimation samples. Design B splits the county clusters at random into
two complementary halves and estimates both, 100 times. Design C leaves
out one State at a time. A result counts as stable when at least 90 % of
the half-sample estimates keep the full-sample sign and no State flips
it. The stage writes the estimates, one summary row per result and one
forest figure (docs/decisions_sq1.md, STAB, 2026-11-02).

Notes
-----
Run::

    python src/analysis/12_stability.py [--mode smoke|final] [--n-draws N]
        [--max-hours H] [--allow-dirty] [--force]

Run after 11, on the primary run only. The stage refuses a stale input
unless --force. --mode smoke runs 2 draws and 3 States and writes under
data/processed/smoke/; it is a wiring check, never a result. On a dirty
working tree it warns, and the manifest records the commit and the
changed files.

The stage has no estimator of its own. It loads 09, 10_SQ2_threshold, 10b
and 11 through core_io.load_sibling and calls their functions: 09's
equal-weighted median (H1), sq2_core's policy-weighted mean on 10's outcome
sample (H2), 10's grid search and regime fit on 10b's sample rule (H3,
point estimates only: no existence test, no HLS set), and 11's
select_sample and fit_model (H4 to H7). Every part is a subset by county
of the full-sample estimation sample, so the tract definitions are those
of the published run. Before any part is estimated, each full-sample
estimate must equal the published value (rtol 1e-9); otherwise the stage
stops.

The figure scales each estimate by its full-sample standard error: the
SE of the published table, or (upper - lower) / (2 x 1.96) where the
table gives only a 95 % interval. tau_hat is shown as its percentile in
the full-sample FIAR distribution of the outcome's sample.

Inputs:

data/processed/acs_analysis_<year>.parquet
    From 06.
data/processed/acs_race_<year>.parquet
    From 04b.
data/processed/dyn_panel_tract.parquet
    From 10_SQ2_indicators.
data/processed/dyn_panel_unit.parquet
    From 10_SQ2_indicators.
data/processed/fiar_tract_B19013_<year>.parquet
    From 09.
data/processed/nfip_sfh_analysis.parquet
    From 03.
data/processed/nri_flood_index_tract.parquet
    From 08.
data/processed/tract_units_<year>_<year>.parquet
    From 07b.
data/processed/unit_panel_<year>_<year>.parquet
    From 07b.
data/raw/acs22_cousub22_tract22_st09.txt
    Raw download.
data/raw/tab20_tract20_tract10_natl.txt
    Raw download.
output/tables/sq1/primary/03_benchmark_comparison_<year>.csv
    From 09.
output/tables/sq1/primary/04_h1_summary_<year>.csv
    From 09.
output/tables/sq2/diagnostics/hls_mandatory_points/sq2_hls_mandatory_points.csv
    From sq2_hls.
output/tables/sq2/primary/h2_year_change.csv
    From 10_SQ2_indicators.
output/tables/sq2/primary/threshold_h3_summary.csv
    From 10_SQ2_threshold.
output/tables/sq3/primary/sq3_coefficients.csv
    From 11.
output/tables/sq3/primary/sq3_verdicts.csv
    From 11.

These are 10's and 11's declared inputs, read through their builders,
and the published tables the guard compares with. The mandatory points
are declared with 10's inputs but not read.

Outputs:

output/figures/stability/stability_forest.png
output/tables/stability/stability_estimates.csv
output/tables/stability/stability_manifest.json
output/tables/stability/stability_summary.csv

The figure is not tracked; its sha256 is in the manifest. Log
output/logs/12_stability.log.
"""

from __future__ import annotations

import sys  # noqa: E402
from pathlib import Path  # noqa: E402

# The repository root holds config.py; src/lib holds the shared modules and
# the other src/ folders hold the stages that load each other.
REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO_ROOT)] + [str(REPO_ROOT / "src" / folder) for folder in
                                   ("lib", "preprocessing", "analysis", "figures",
                                    "validation")]

import argparse
import os
import sys
import textwrap
import time
import warnings
from collections.abc import Callable, Sequence
from typing import NamedTuple

import numpy as np
import pandas as pd

BASE_DIR: str = os.fspath(REPO_ROOT)
import core_io  # noqa: E402
import labels as GL  # noqa: E402
import sq2_core  # noqa: E402

SCRIPT = "12_stability.py"
ANALYSIS_NAME = ("Stability of the main results: random county half-samples and "
                 "leave-one-state-out")
# Root for tables and the log (core_io.run_root); the stage runs on the
# primary run only, where it equals BASE_DIR.
RUN_ROOT: str = core_io.run_root()

# The stages whose estimators are re-used, never copied.
E09 = core_io.load_sibling("09_SQ1_national.py", "_sq1_national_for_stability")
TR = core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_for_stability")
E10B = core_io.load_sibling("10b_SQ2_robustness.py", "_sq2_robustness_for_stability")
E11 = core_io.load_sibling("11_SQ3_equity.py", "_sq3_equity_for_stability")

# --- the design (docs/decisions_sq1.md, STAB) --------------------------------
SEED: int = 42                    # the pipeline-wide seed (10_SQ2_threshold.RANDOM_SEED)
N_DRAWS: int = 100                # complementary pairs, 2 * N_DRAWS half-sample estimates
SMOKE_N_DRAWS: int = 2
SMOKE_N_STATES: int = 3
STABLE_SHARE: float = 0.90        # share of B estimates with the full-sample sign
RANGE_PCT: tuple[float, float] = (5.0, 95.0)
Z95: float = 1.96
GUARD_RTOL: float = 1e-9
MAX_HOURS_DEFAULT: float = 2.0

# --- published tables the guard compares with ---------------------------------
PUB_H1_BENCH = os.path.join("output", "tables", "sq1", "primary",
                            "03_benchmark_comparison_2024.csv")
PUB_H1_SUMMARY = os.path.join("output", "tables", "sq1", "primary", "04_h1_summary_2024.csv")
PUB_H2 = os.path.join("output", "tables", "sq2", "primary", sq2_core.H2_FILENAME)
PUB_H3 = os.path.join("output", "tables", "sq2", "primary", "threshold_h3_summary.csv")
PUB_SQ3_COEF = os.path.join(E11.OUT_TABLES, E11.OUT_COEF)
PUB_SQ3_VERDICTS = os.path.join(E11.OUT_TABLES, E11.OUT_VERDICTS)

# --- outputs ------------------------------------------------------------------
OUT_TABLES = os.path.join("output", "tables", "stability")
OUT_FIGURES = os.path.join("output", "figures", "stability")
OUT_LOG = os.path.join("output", "logs", "12_stability.log")
OUT_ESTIMATES = "stability_estimates.csv"
OUT_SUMMARY = "stability_summary.csv"
OUT_MANIFEST = "stability_manifest.json"
FIG_FOREST = "stability_forest"
LABEL_WIDTH: int = 40             # characters per line of a figure row label

# --- the results ----------------------------------------------------------------
H2_OUTCOMES: tuple[str, ...] = tuple(sq2_core.H2_FAMILY)      # CER, CDI, DII
#: The thesis names the three H2 margins: policies, coverage, deductible.
H2_PART: dict[str, str] = {"CER": "H2a", "CDI": "H2b", "DII": "H2c"}
H3_OUTCOMES: tuple[str, ...] = ("CER", "CDI", "DII")
SQ3_HYPS: tuple[str, ...] = ("H4a", "H4b", "H4c", "H4d", "H5a", "H5b", "H5c", "H5d",
                             "H6a", "H6b", "H6c", "H6d", "H7a", "H7b")
MODEL: dict[str, tuple] = {m[0]: m for m in E11.MODELS}
RACE_KEY_OF: dict[str, str] = {col: key for key, col in GL.RACE_COLUMN.items()}

DESIGN_FULL = "full"
DESIGN_HALF = "half_sample"
DESIGN_STATE = "leave_one_state_out"
KIND_SIGNED = "signed"
KIND_DESCRIPTIVE = "descriptive"

# Colour-blind-safe (Okabe-Ito): full sample, half-samples, leave-one-State-out.
COLOR_FULL = "#000000"
COLOR_HALF = "#0072B2"
COLOR_STATE = "#E69F00"


class PartFailed(RuntimeError):
    """Signal that one part could not be estimated; the reason is recorded."""


class Sample:
    """One estimation sample and the estimator run on it.

    A plain class, not a dataclass: core_io.load_sibling does not register
    the module in sys.modules, which dataclasses need under postponed
    annotations.

    Parameters
    ----------
    sample_id : str
        Name of the sample, e.g. "H3-CDI".
    frame : pandas.DataFrame
        The full-sample estimation sample, only the columns the estimator uses.
    county : numpy.ndarray
        The 5-digit county key of each row, the resampling unit.
    estimate : callable
        Takes a subset of `frame` and returns a dict of named estimates.

    Attributes
    ----------
    codes : numpy.ndarray
        Position of each row's county in the common key list, set in main().
    """

    def __init__(self, sample_id: str, frame: pd.DataFrame, county: np.ndarray,
                 estimate: Callable[[pd.DataFrame], dict[str, float]]) -> None:
        """Store the sample; the county codes are set later.

        Parameters
        ----------
        sample_id : str
            Name of the sample.
        frame : pandas.DataFrame
            Estimation sample.
        county : numpy.ndarray
            County key of each row.
        estimate : callable
            Estimator on a subset of `frame`.
        """
        self.sample_id = sample_id
        self.frame = frame
        self.county = county
        self.estimate = estimate
        self.codes = np.empty(0, dtype=int)


class Result(NamedTuple):
    """One reported result: which estimate of which sample it is.

    Attributes
    ----------
    result_id : str
        Row key of the tables.
    sq : str
        Sub-question, "SQ1" to "SQ3".
    hypothesis : str
        Hypothesis in the thesis numbering.
    sample_id : str
        The Sample that produces it.
    key : str
        Key in the dict the sample's estimator returns.
    row_label : str
        Label of the figure row.
    unit : str
        Unit of the estimate.
    kind : str
        KIND_SIGNED (the sign is the claim) or KIND_DESCRIPTIVE (tau_hat).
    """

    result_id: str
    sq: str
    hypothesis: str
    sample_id: str
    key: str
    row_label: str
    unit: str
    kind: str = KIND_SIGNED


class Part(NamedTuple):
    """One subset of the county keys.

    Attributes
    ----------
    design : str
        DESIGN_HALF or DESIGN_STATE.
    draw : int
        Draw number for DESIGN_HALF, -1 otherwise.
    half : str
        "A" or "B" for DESIGN_HALF, "" otherwise.
    state : str
        The State left out for DESIGN_STATE, "" otherwise.
    keep : numpy.ndarray
        Boolean over the common key list: True for a county in the part.
    """

    design: str
    draw: int
    half: str
    state: str
    keep: np.ndarray


# =============================================================
# PURE FUNCTIONS - no file I/O, testable on small arrays
# =============================================================

def state_of(keys: Sequence[str] | np.ndarray) -> np.ndarray:
    """Return the State FIPS of each county key.

    Parameters
    ----------
    keys : sequence of str
        5-digit county keys.

    Returns
    -------
    numpy.ndarray
        The first two characters of each key.
    """
    return np.array([str(k)[:2] for k in keys], dtype=object)


def is_retired_ct_county(key: str) -> bool:
    """Return whether a county key is a retired Connecticut county (09001-09015).

    Parameters
    ----------
    key : str
        5-digit county key.

    Returns
    -------
    bool
        True for 09001 to 09099; the planning regions are 09110 and up.
    """
    k = str(key)
    return k.startswith("09") and int(k) < 9100


def check_county_keys(keys_by_sample: dict[str, np.ndarray]) -> tuple[np.ndarray, dict[str, int]]:
    """Check that every sample codes its counties the same way.

    A few Connecticut tracts keep a retired county code where the tract
    could not be renamed to a planning region (a water tract or a 2010
    code); 09 clusters them under that code, so they stay their own
    clusters here too. A sample that codes Connecticut only by the retired
    counties while another uses the planning regions would not share the
    key, and stops the stage.

    Parameters
    ----------
    keys_by_sample : dict of str to numpy.ndarray
        County key of each row, per sample.

    Returns
    -------
    keys : numpy.ndarray
        The sorted union of the keys.
    retired_rows : dict of str to int
        Per sample, the rows under a retired Connecticut county code (only
        samples with any).

    Raises
    ------
    SystemExit
        If a key is not five digits, or if one sample codes Connecticut only
        by its retired counties and another by its planning regions.
    """
    bad = {sid: sorted({str(k) for k in ks if not (len(str(k)) == 5 and str(k).isdigit())})[:5]
           for sid, ks in keys_by_sample.items()}
    bad = {sid: v for sid, v in bad.items() if v}
    if bad:
        raise SystemExit(f"[{SCRIPT}] county keys that are not 5 digits: {bad}")
    retired_rows: dict[str, int] = {}
    old_only, new_any = set(), set()
    for sid, ks in keys_by_sample.items():
        ct = [str(k) for k in ks if str(k).startswith("09")]
        n_old = sum(is_retired_ct_county(k) for k in ct)
        if n_old:
            retired_rows[sid] = int(n_old)
        if ct and n_old == len(ct):
            old_only.add(sid)
        if n_old < len(ct):
            new_any.add(sid)
    if old_only and new_any:
        raise SystemExit(f"[{SCRIPT}] Connecticut is coded only as retired counties in "
                         f"{sorted(old_only)} but as planning regions in {sorted(new_any)}; "
                         f"the samples do not share one county key")
    union = sorted({str(k) for ks in keys_by_sample.values() for k in ks})
    return np.array(union, dtype=object), retired_rows


def complementary_halves(n_keys: int, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Split the key positions at random into two complementary halves.

    Parameters
    ----------
    n_keys : int
        Number of county keys G.
    rng : numpy.random.Generator
        Seeded generator; one permutation is drawn.

    Returns
    -------
    keep_a : numpy.ndarray
        Boolean mask over the keys: the floor(G / 2) keys of half A.
    keep_b : numpy.ndarray
        Boolean mask over the keys: the other keys, half B.
    """
    perm = rng.permutation(n_keys)
    keep_a = np.zeros(n_keys, dtype=bool)
    keep_a[perm[: n_keys // 2]] = True
    return keep_a, ~keep_a


def half_sample_parts(n_keys: int, n_draws: int, seed: int) -> list[Part]:
    """Return the parts of design B, two per draw.

    Parameters
    ----------
    n_keys : int
        Number of county keys.
    n_draws : int
        Number of draws.
    seed : int
        Seed of the one generator all draws use.

    Returns
    -------
    list of Part
        Draw 0 half A, draw 0 half B, draw 1 half A, ...
    """
    rng = np.random.default_rng(seed)
    parts: list[Part] = []
    for d in range(n_draws):
        a, b = complementary_halves(n_keys, rng)
        parts.append(Part(DESIGN_HALF, d, "A", "", a))
        parts.append(Part(DESIGN_HALF, d, "B", "", b))
    return parts


def state_parts(keys: np.ndarray, states: Sequence[str] | None = None) -> list[Part]:
    """Return the parts of design C, one per State left out.

    Parameters
    ----------
    keys : numpy.ndarray
        The common county key list.
    states : sequence of str or None, optional
        The States to leave out; every State in `keys` when None.

    Returns
    -------
    list of Part
        One part per State, keeping every county outside it.
    """
    st = state_of(keys)
    chosen = sorted(set(st)) if states is None else list(states)
    return [Part(DESIGN_STATE, -1, "", s, st != s) for s in chosen]


def percentile_rank(reference: np.ndarray, value: float) -> float:
    """Return the share of the reference values at or below a value, in percent.

    Parameters
    ----------
    reference : numpy.ndarray
        Reference distribution (the full-sample FIAR of an outcome's sample).
    value : float
        The value to place, e.g. tau_hat.

    Returns
    -------
    float
        100 x share of `reference` <= `value`; NaN for a non-finite value.
    """
    if not np.isfinite(value):
        return float("nan")
    ref = np.asarray(reference, dtype=float)
    ref = ref[np.isfinite(ref)]
    return float(100.0 * np.mean(ref <= value)) if len(ref) else float("nan")


def se_from_ci(low: float, high: float) -> float:
    """Return the standard error implied by a 95 % interval.

    Parameters
    ----------
    low, high : float
        Interval bounds.

    Returns
    -------
    float
        (high - low) / (2 x Z95).
    """
    return float((high - low) / (2.0 * Z95))


def summarise_result(full: float, half: np.ndarray, state: dict[str, float],
                     kind: str) -> dict[str, object]:
    """Summarise the part estimates of one result against its full-sample value.

    Parameters
    ----------
    full : float
        Full-sample estimate.
    half : numpy.ndarray
        Successful design-B estimates.
    state : dict of str to float
        Successful design-C estimates by State left out.
    kind : str
        KIND_SIGNED or KIND_DESCRIPTIVE.

    Returns
    -------
    dict
        Keys share_same_sign_half, half_p05, half_p95, state_min, state_max,
        states_flipping_sign, most_influential_state,
        most_influential_estimate and stability_label ("stable", "not
        stable" or "descriptive"). The sign fields are NaN or empty for a
        descriptive result.
    """
    half = np.asarray(half, dtype=float)
    half = half[np.isfinite(half)]
    st = {s: float(v) for s, v in state.items() if np.isfinite(v)}
    out: dict[str, object] = {
        "half_p05": float(np.percentile(half, RANGE_PCT[0])) if len(half) else np.nan,
        "half_p95": float(np.percentile(half, RANGE_PCT[1])) if len(half) else np.nan,
        "state_min": min(st.values()) if st else np.nan,
        "state_max": max(st.values()) if st else np.nan,
    }
    if st:
        worst = max(st, key=lambda s: abs(st[s] - full))
        out["most_influential_state"] = worst
        out["most_influential_estimate"] = st[worst]
    else:
        out["most_influential_state"] = ""
        out["most_influential_estimate"] = np.nan
    if kind == KIND_DESCRIPTIVE:
        out.update(share_same_sign_half=np.nan, states_flipping_sign="",
                   stability_label="descriptive")
        return out
    sign = np.sign(full)
    share = float(np.mean(np.sign(half) == sign)) if len(half) else np.nan
    flips = sorted(s for s, v in st.items() if np.sign(v) != sign)
    stable = bool(len(half)) and share >= STABLE_SHARE and not flips
    out.update(share_same_sign_half=share, states_flipping_sign=";".join(flips),
               stability_label="stable" if stable else "not stable")
    return out


def projected_seconds(full_seconds: float, n_draws: int, n_states: int) -> float:
    """Project the run time from the time of one full-sample pass.

    Parameters
    ----------
    full_seconds : float
        Time of one pass over every sample on the full data.
    n_draws : int
        Design-B draws; each gives two half-sized parts.
    n_states : int
        Design-C parts, each nearly full-sized.

    Returns
    -------
    float
        The product full_seconds x (n_draws + n_states): two half-sized parts cost
        about one full pass.
    """
    return float(full_seconds) * (n_draws + n_states)


# =============================================================
# ESTIMATORS - each calls the owning stage's functions
# =============================================================

def h1_estimator(col: str, benchmark: float) -> Callable[[pd.DataFrame], dict[str, float]]:
    """Return 09's H1 statistic: the equal-weighted median FIAR and its gap to CBO.

    Parameters
    ----------
    col : str
        The CBO-comparable FIAR column (09's BENCHMARK_DEFINITION["CBO"]).
    benchmark : float
        CBO's value as recorded in table 03.

    Returns
    -------
    callable
        Maps a frame to {"fiar_median", "diff_vs_cbo"}.
    """
    def est(d: pd.DataFrame) -> dict[str, float]:
        m = float(E09.core.equal_weighted_median(d[col].to_numpy(dtype=float)))
        if not np.isfinite(m):
            raise PartFailed("median not finite")
        return {"fiar_median": m, "diff_vs_cbo": m - benchmark}
    return est


def h2_estimator(outcome: str) -> Callable[[pd.DataFrame], dict[str, float]]:
    """Return the H2 statistic: the policy-weighted mean change of an outcome.

    Parameters
    ----------
    outcome : str
        CER, CDI or DII.

    Returns
    -------
    callable
        Maps a frame to {"mean_change"}.
    """
    def est(d: pd.DataFrame) -> dict[str, float]:
        v = sq2_core.h2_weighted_mean(d[outcome].to_numpy(dtype=float),
                                      d["weight"].to_numpy(dtype=float))
        if not np.isfinite(v):
            raise PartFailed("weighted mean not finite")
        return {"mean_change": float(v)}
    return est


def h3_estimator(outcome: str, q_col: str, controls: Sequence[str],
                 q_reference: np.ndarray) -> Callable[[pd.DataFrame], dict[str, float]]:
    """Return 10's H3 point estimates on one outcome's thesis-primary cell.

    The steps are those of 10b's _variant_estimate for the primary variant,
    without the existence test and without Stage 2b: 10's grid rule at
    MIN_REGIME_FRAC, 10's grid search, 10's HC0 regime fit.

    Parameters
    ----------
    outcome : str
        CER, CDI or DII.
    q_col : str
        The FIAR column.
    controls : sequence of str
        The cell's controls (10b._primary_controls).
    q_reference : numpy.ndarray
        The full-sample FIAR values of the cell, the scale of tau_pct_rank.

    Returns
    -------
    callable
        Maps a frame to {"tau_hat", "tau_pct_rank", "delta_beta"}.
    """
    ctl = list(controls)

    def est(d: pd.DataFrame) -> dict[str, float]:
        y = d[outcome].to_numpy(dtype=float)
        q = d[q_col].to_numpy(dtype=float)
        X = d[ctl].to_numpy(dtype=float) if ctl else np.empty((len(d), 0))
        grid = TR.build_threshold_grid(q, TR.GRID_MAX_POINTS, TR.MIN_REGIME_FRAC)
        if len(grid) == 0:
            raise TR.ThresholdSampleTooThin(f"empty grid for {outcome}")
        tau_hat, _sse, fit = TR.estimate_threshold(y, q, X, grid)
        rel = TR.regime_relationship(fit, TR.hc0_vcov(fit["Z"], fit["resid"]), tau_hat)
        return {"tau_hat": float(tau_hat),
                "tau_pct_rank": percentile_rank(q_reference, float(tau_hat)),
                "delta_beta": float(rel["delta_beta"])}
    return est


def sq3_estimator(hyp: str) -> Callable[[pd.DataFrame], dict[str, float]]:
    """Return 11's model fit of one hypothesis: the focal coefficients.

    Parameters
    ----------
    hyp : str
        A key of MODEL.

    Returns
    -------
    callable
        Maps a frame to {focal regressor: coefficient}, from 11.fit_model with the
        hypothesis's controls and State fixed effects.
    """
    _h, _lab, ycol, xcols, family, _samp, ctl = MODEL[hyp]
    controls = E11.model_controls(hyp, ctl)
    fe_col = E11.FE_COL if ctl else None

    def est(d: pd.DataFrame) -> dict[str, float]:
        fitted, why = E11.fit_model(d, ycol, xcols, family, controls, fe_col)
        if fitted is None:
            raise PartFailed(why)
        res = fitted[0]
        if getattr(res, "converged", True) is False:
            raise PartFailed("IRLS did not converge")
        return {x: float(res.params[1 + j]) for j, x in enumerate(xcols)}
    return est


def failure_types() -> tuple[type[BaseException], ...]:
    """Return the exceptions that mark a part as failed rather than stop the run.

    Returns
    -------
    tuple of type
        PartFailed, 10's ThresholdSampleTooThin and 11's numerical
        failures (11.diagnostic_errors).
    """
    return (PartFailed, TR.ThresholdSampleTooThin, *E11.diagnostic_errors())


def run_estimator(sample: Sample, rows: np.ndarray | None) -> tuple[dict | None, str, int]:
    """Run a sample's estimator on a subset of its rows.

    Parameters
    ----------
    sample : Sample
        The sample.
    rows : numpy.ndarray or None
        Row positions to keep; the full sample when None.

    Returns
    -------
    values : dict or None
        The estimates, None when the part failed.
    reason : str
        Why the part failed; empty otherwise.
    n_warnings : int
        Warnings the estimator raised (e.g. statsmodels convergence notes).
    """
    d = sample.frame if rows is None else sample.frame.iloc[rows]
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            values = sample.estimate(d)
        except failure_types() as exc:
            return None, f"{type(exc).__name__}: {exc}", len(caught)
    return values, "", len(caught)


# =============================================================
# SAMPLES AND PUBLISHED VALUES
# =============================================================

def sq1_samples(base_dir: str) -> tuple[list[Sample], list[Result], list[dict], dict]:
    """Build the H1 sample, its result and its guard rows.

    Parameters
    ----------
    base_dir : str
        Repository root.

    Returns
    -------
    samples, results, guard, meta
        One Sample, one Result, the published values it must reproduce and
        the result's SE and verdict.
    """
    col = E09.core.BENCHMARK_DEFINITION["CBO"]
    fiar = pd.read_parquet(os.path.join(base_dir, E11.IN_FIAR24))
    bench = pd.read_csv(os.path.join(base_dir, PUB_H1_BENCH))
    bench = bench[bench["benchmark_id"] == "CBO"].iloc[0]
    if str(bench["project_fiar_definition"]) != col:
        raise SystemExit(f"[{SCRIPT}] table 03 compares {bench['project_fiar_definition']}, "
                         f"09 defines {col}")
    frame = pd.DataFrame({col: fiar[col].to_numpy(dtype=float)})
    county = np.asarray(E09.core.county_codes(fiar["fips11"]), dtype=object)
    s = Sample("H1", frame, county, h1_estimator(col, float(bench["benchmark_value"])))
    se = se_from_ci(float(bench["ci_low"]), float(bench["ci_high"]))
    verdict = str(pd.read_csv(os.path.join(base_dir, PUB_H1_SUMMARY))
                  .iloc[0]["overall_h1_verdict"])
    r = Result("H1", "SQ1", "H1", "H1", "diff_vs_cbo",
               f"H1  {GL.label('FIAR', False)} minus the CBO (2017) value",
               "FIAR ratio, fraction of household income")
    guard = [
        {"sample_id": "H1", "key": "fiar_median", "published": float(bench["estimate"]),
         "source": f"{PUB_H1_BENCH}: estimate", "n_published": int(bench["n_tracts"])},
        {"sample_id": "H1", "key": "diff_vs_cbo",
         "published": float(bench["absolute_difference"]),
         "source": f"{PUB_H1_BENCH}: absolute_difference",
         "n_published": int(bench["n_tracts"])},
    ]
    meta = {"H1": {"se": se, "se_source": f"{PUB_H1_BENCH}: (ci_high - ci_low) / 3.92",
                   "verdict": verdict}}
    return [s], [r], guard, meta


def sq2_samples(base_dir: str, run_root: str) -> tuple[list[Sample], list[Result], list[dict],
                                                      dict]:
    """Build the H2 and H3 samples from 10's analysis frame.

    Parameters
    ----------
    base_dir : str
        Repository root.
    run_root : str
        Data root (equals `base_dir` on the primary run).

    Returns
    -------
    samples, results, guard, meta
        Three H2 and three H3 samples, nine results, the published values
        and per-result SE and verdict.
    """
    proc_dir = os.path.join(run_root, TR.PROCESSED_DATA_DIR)
    nfip_path = os.path.join(proc_dir, TR.NFIP_ANALYSIS_FILENAME)
    q_col = TR.FIAR_DEFINITION_COLS["CBO"]
    print(f"\n  SQ2: 10's analysis frame (baseline {TR.BASELINE_YEAR})")
    df = TR.build_analysis_frame(proc_dir, nfip_path, announce=False)
    h2_pub = pd.read_csv(os.path.join(base_dir, PUB_H2)).set_index("outcome")
    h3_pub = pd.read_csv(os.path.join(base_dir, PUB_H3))
    h3_pub = h3_pub[h3_pub["is_thesis_primary_cell"].astype(bool)
                    & (h3_pub["threshold_variable_column"] == q_col)].set_index("outcome")
    pp = TR.outcome_ratio_to_pp(1.0)
    samples, results, guard, meta = [], [], [], {}
    for outcome in H2_OUTCOMES:
        sub, _ = TR.prepare_outcome_sample(df, outcome, q_col)
        sid = H2_PART[outcome]
        frame = sub[[outcome, "weight"]].reset_index(drop=True)
        samples.append(Sample(sid, frame, sub["cluster"].astype(str).to_numpy(dtype=object),
                              h2_estimator(outcome)))
        row = h2_pub.loc[outcome]
        results.append(Result(sid, "SQ2", "H2", sid, "mean_change",
                              f"{sid}  {GL.label(outcome, False)}: mean change",
                              "fraction (x 100 = %)"))
        guard.append({"sample_id": sid, "key": "mean_change",
                      "published": float(row["mean_change"]),
                      "source": f"{PUB_H2}: mean_change [{outcome}]",
                      "n_published": int(row["n_tracts"])})
        meta[sid] = {"se": se_from_ci(float(row["ci_low_x100"]), float(row["ci_high_x100"])) / pp,
                     "se_source": f"{PUB_H2}: (ci_high_x100 - ci_low_x100) / 3.92 / 100",
                     "verdict": str(row["verdict"])}
    for outcome in H3_OUTCOMES:
        controls = E10B._primary_controls(TR, outcome)
        sub = E10B._variant_sample(TR, df, outcome, q_col, controls)
        sid = f"H3-{outcome}"
        frame = sub[[outcome, q_col, *controls]].reset_index(drop=True)
        q_ref = frame[q_col].to_numpy(dtype=float)
        samples.append(Sample(sid, frame, sub["cluster"].astype(str).to_numpy(dtype=object),
                              h3_estimator(outcome, q_col, controls, q_ref)))
        row = h3_pub.loc[outcome]
        name = GL.label(outcome, False)
        results.append(Result(f"{sid}-delta_beta", "SQ2", "H3", sid, "delta_beta",
                              f"H3  {name}: slope change above {GL.TAU_HAT}",
                              "outcome ratio per unit of FIAR ratio"))
        results.append(Result(f"{sid}-tau", "SQ2", "H3", sid, "tau_pct_rank", name,
                              "percentile of the full-sample FIAR", KIND_DESCRIPTIVE))
        for key, col in (("tau_hat", "tau_hat"), ("delta_beta", "delta_beta")):
            guard.append({"sample_id": sid, "key": key, "published": float(row[col]),
                          "source": f"{PUB_H3}: {col} [{outcome}, thesis-primary cell]",
                          "n_published": int(row["n_tracts"])})
        meta[f"{sid}-delta_beta"] = {"se": float(row["delta_beta_se"]),
                                     "se_source": f"{PUB_H3}: delta_beta_se (HC0)",
                                     "verdict": str(row["outcome_h3_verdict"])}
        meta[f"{sid}-tau"] = {"se": np.nan, "se_source": "",
                              "verdict": str(row["outcome_h3_verdict"])}
    return samples, results, guard, meta


def sq3_tables(base_dir: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Rebuild 11's tract table and unit table with 11's functions, in 11's order.

    Parameters
    ----------
    base_dir : str
        Repository root.

    Returns
    -------
    t : pandas.DataFrame
        The tract table (H4, H6, H7).
    t_units : pandas.DataFrame
        The unit table (H5).
    """
    acs = pd.read_parquet(os.path.join(base_dir, E11.IN_ACS))
    race = pd.read_parquet(os.path.join(base_dir, E11.IN_RACE))
    dyn = pd.read_parquet(os.path.join(base_dir, E11.IN_DYN))
    fiar24 = pd.read_parquet(os.path.join(base_dir, E11.IN_FIAR24))
    fiar24["fips11"] = fiar24["fips11"].astype(str)
    counts24, _ct_counts = E11.policy_counts_2024(base_dir)
    t = E11.add_outcomes(E11.build_tract_table(acs, race, dyn, fiar24["fips11"], counts24))
    nri = pd.read_parquet(os.path.join(base_dir, E11.IN_NRI), columns=["fips11", "FLOOD_EALT"])
    t, _ct = E11.add_controls(t, acs, nri, os.path.join(base_dir, E11.IN_CROSSWALK),
                              os.path.join(base_dir, E11.IN_CT_REL))
    t = E11.add_poverty_forms(t)
    t = E11.flag_rescue_successors(t, E11.rescue_successor_set(counts24, base_dir))
    return t, E11.load_unit_table(base_dir)


def sq3_samples(base_dir: str) -> tuple[list[Sample], list[Result], list[dict], dict]:
    """Build the samples of H4a-d, H5a-d, H6a-d and H7a-b from 11's tables.

    Parameters
    ----------
    base_dir : str
        Repository root.

    Returns
    -------
    samples, results, guard, meta
        Fourteen samples, one result per focal regressor, the published
        coefficients and per-result SE and verdict.
    """
    print("\n  SQ3: 11's tract and unit tables")
    t, t_units = sq3_tables(base_dir)
    coef = pd.read_csv(os.path.join(base_dir, PUB_SQ3_COEF))
    coef = coef[coef["spec"] == "linear"].set_index(["hypothesis", "term"])
    verd = pd.read_csv(os.path.join(base_dir, PUB_SQ3_VERDICTS)).set_index(["hypothesis", "term"])
    samples, results, guard, meta = [], [], [], {}
    for hyp in SQ3_HYPS:
        _h, lab, ycol, xcols, _fam, samp, ctl = MODEL[hyp]
        controls = E11.model_controls(hyp, ctl)
        fe = [E11.FE_COL] if ctl else []
        base = E11.select_sample(t_units if samp in E11.UNIT_SAMPLES else t, samp)
        cols = list(dict.fromkeys(["county", ycol, *xcols, *controls, *fe]))
        frame = base[cols].reset_index(drop=True)
        samples.append(Sample(hyp, frame, frame["county"].astype(str).to_numpy(dtype=object),
                              sq3_estimator(hyp)))
        joint = (str(verd.loc[(hyp, "JOINT"), "verdict"])
                 if (hyp, "JOINT") in verd.index else "")
        for x in xcols:
            rid = hyp if len(xcols) == 1 else f"{hyp}-{x}"
            regressor = (GL.label("poverty", False) if x == "poverty"
                         else GL.label(RACE_KEY_OF[x], False))
            results.append(Result(rid, "SQ3", hyp[:2], hyp, x,
                                  f"{hyp}  {GL.cap(lab)}: {regressor}",
                                  "model coefficient"))
            row = coef.loc[(hyp, x)]
            guard.append({"sample_id": hyp, "key": x, "published": float(row["coef"]),
                          "source": f"{PUB_SQ3_COEF}: coef [{hyp}, {x}, linear]",
                          "n_published": int(row["n"])})
            v = str(verd.loc[(hyp, x), "verdict"]) if (hyp, x) in verd.index else ""
            if joint:
                v = f"{v} (joint test: {joint})"
            meta[rid] = {"se": float(row["se"]),
                         "se_source": f"{PUB_SQ3_COEF}: se (county-clustered)",
                         "verdict": v}
    return samples, results, guard, meta


def check_guard(full: dict[str, dict], n_full: dict[str, int], guard: list[dict]) -> list[dict]:
    """Compare every full-sample estimate with its published value.

    Parameters
    ----------
    full : dict
        Map from sample_id to the estimator's full-sample dict.
    n_full : dict
        Map from sample_id to the rows the estimator used on the full sample.
    guard : list of dict
        Rows with sample_id, key, published, source and n_published.

    Returns
    -------
    list of dict
        The guard rows with the reproduced value and match.

    Raises
    ------
    SystemExit
        If any value differs beyond GUARD_RTOL or a sample size differs.
    """
    rows, bad = [], []
    for g in guard:
        got = full[g["sample_id"]][g["key"]]
        ok = bool(np.isclose(got, g["published"], rtol=GUARD_RTOL, atol=0.0))
        n_ok = n_full[g["sample_id"]] == g["n_published"]
        rows.append({**g, "reproduced": got, "n_reproduced": n_full[g["sample_id"]],
                     "match": ok and n_ok})
        if not (ok and n_ok):
            bad.append(f"{g['source']}: published {g['published']!r} (n {g['n_published']}), "
                       f"reproduced {got!r} (n {n_full[g['sample_id']]})")
    if bad:
        raise SystemExit(f"[{SCRIPT}] full-sample guard failed:\n  " + "\n  ".join(bad))
    return rows


def rows_used(sample: Sample, d_rows: np.ndarray | None) -> int:
    """Return the number of rows a sample's estimator uses.

    Parameters
    ----------
    sample : Sample
        The sample.
    d_rows : numpy.ndarray or None
        Row positions of the part; the full sample when None.

    Returns
    -------
    int
        Rows after the complete-case rule of the owning stage: 11.fit_model
        drops rows with a missing value, so SQ3 counts the complete rows;
        the SQ1 and SQ2 samples are complete by construction.
    """
    d = sample.frame if d_rows is None else sample.frame.iloc[d_rows]
    return int(len(d.replace([np.inf, -np.inf], np.nan).dropna()))


# =============================================================
# FIGURE
# =============================================================

def draw_forest(summary: pd.DataFrame, n_half: int, n_states: int, path: str) -> None:
    """Draw the forest figure: panel A the signed results, panel B tau_hat.

    Parameters
    ----------
    summary : pandas.DataFrame
        The summary table, in result order.
    n_half : int
        Design-B estimates per result, for the legend.
    n_states : int
        Design-C estimates per result, for the legend.
    path : str
        PNG path.
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    signed = summary[summary["kind"] == KIND_SIGNED].reset_index(drop=True)
    taus = summary[summary["kind"] == KIND_DESCRIPTIVE].reset_index(drop=True)
    # Row labels wrap at LABEL_WIDTH characters, so a long outcome name takes
    # two lines instead of running past the left edge.
    row_h = 0.42
    h_a, h_b = row_h * len(signed) + 0.6, row_h * len(taus) + 0.6
    # Fixed margins in inches: the title of panel B and the axis label of
    # panel A between the panels, the axis label and legend below panel B.
    gap, top, bottom = 0.95, 0.35, 1.55
    height = h_a + h_b + gap + top + bottom
    fig, (ax_a, ax_b) = plt.subplots(
        2, 1, figsize=(GL.PRINT_WIDTH_IN, height), gridspec_kw={"height_ratios": [h_a, h_b]})
    fig.subplots_adjust(left=0.43, right=0.97, top=1 - top / height, bottom=bottom / height,
                        hspace=gap / ((h_a + h_b) / 2))

    def rows(ax, frame: pd.DataFrame, scale: np.ndarray, with_ci: bool) -> None:
        y = np.arange(len(frame))[::-1].astype(float)
        full = frame["full_estimate"].to_numpy(dtype=float) / scale
        if with_ci:
            ax.hlines(y, full - Z95, full + Z95, color=COLOR_FULL, lw=0.9)
        ax.hlines(y + 0.22, frame["half_p05"] / scale, frame["half_p95"] / scale,
                  color=COLOR_HALF, lw=3.0, alpha=0.85)
        ax.hlines(y - 0.22, frame["state_min"] / scale, frame["state_max"] / scale,
                  color=COLOR_STATE, lw=1.4)
        ax.plot(frame["state_min"] / scale, y - 0.22, "|", color=COLOR_STATE, ms=5)
        ax.plot(frame["state_max"] / scale, y - 0.22, "|", color=COLOR_STATE, ms=5)
        ax.plot(full, y, "o", color=COLOR_FULL, ms=3.5)
        ax.set_yticks(y, [textwrap.fill(str(t), LABEL_WIDTH, break_on_hyphens=False)
                       for t in frame["row_label"]],
                      fontsize=GL.STYLE_TICK)
        ax.set_ylim(-0.7, len(frame) - 0.3)
        ax.tick_params(axis="x", labelsize=GL.STYLE_TICK)
        sq = frame["sq"].to_numpy()
        for i in range(1, len(frame)):
            if sq[i] != sq[i - 1]:
                ax.axhline(y[i] + 0.5, color="0.8", lw=0.6)

    rows(ax_a, signed, signed["full_se"].to_numpy(dtype=float), with_ci=True)
    ax_a.axvline(0.0, color="0.45", lw=0.8, ls="--")
    ax_a.set_xlabel("estimate in standard errors of the full-sample estimate",
                    fontsize=GL.STYLE_AXIS_LABEL)
    ax_a.set_title("Slopes, differences and mean changes", fontsize=GL.STYLE_PANEL, loc="left")

    rows(ax_b, taus, np.ones(len(taus)), with_ci=False)
    ax_b.set_xlim(0, 100)
    ax_b.set_xlabel(f"{GL.TAU_HAT} as percentile of the full-sample "
                    f"{GL.abbr('FIAR')} distribution", fontsize=GL.STYLE_AXIS_LABEL)
    ax_b.set_title(f"Threshold location {GL.TAU_HAT}", fontsize=GL.STYLE_PANEL, loc="left")

    handles = [
        Line2D([0], [0], color=COLOR_FULL, marker="o", ms=3.5, lw=0.9,
               label="full sample: estimate (panel A with its 95 % CI)"),
        Line2D([0], [0], color=COLOR_HALF, lw=3.0,
               label=f"random county half-samples: 5th-95th percentile ({n_half:,} estimates)"),
        Line2D([0], [0], color=COLOR_STATE, lw=1.4, marker="|", ms=5,
               label=f"one State left out: range ({n_states} estimates)"),
    ]
    fig.legend(handles=handles, loc="lower center", ncol=1, frameon=False,
               fontsize=GL.STYLE_LEGEND, bbox_to_anchor=(0.5, 0.05 / height))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=GL.PRINT_DPI)
    plt.close(fig)


# =============================================================
# STAGE
# =============================================================

def stage_inputs(base_dir: str, run_root: str | None = None) -> list[core_io.StageInput]:
    """Return every file this stage reads.

    Parameters
    ----------
    base_dir : str
        Repository root.
    run_root : str or None, optional
        Accepted for the index; the stage runs on the primary run only.

    Returns
    -------
    list of core_io.StageInput
        10's and 11's declared inputs and the published tables, each once.
    """
    j = lambda p: os.path.join(base_dir, p)  # noqa: E731
    declared = [
        *TR.stage_inputs(base_dir, None),
        *E11.stage_inputs(base_dir),
        core_io.StageInput(j(PUB_H1_BENCH), "09_SQ1_national.py"),
        core_io.StageInput(j(PUB_H1_SUMMARY), "09_SQ1_national.py"),
        core_io.StageInput(j(PUB_H2), "10_SQ2_indicators.py"),
        core_io.StageInput(j(PUB_H3), "10_SQ2_threshold.py"),
        core_io.StageInput(j(PUB_SQ3_COEF), "11_SQ3_equity.py"),
        core_io.StageInput(j(PUB_SQ3_VERDICTS), "11_SQ3_equity.py"),
    ]
    seen: set[str] = set()
    out: list[core_io.StageInput] = []
    for i in declared:
        key = os.path.normcase(os.path.normpath(i.path))
        if key not in seen:
            seen.add(key)
            out.append(i)
    return out


def main(mode: str = "final", n_draws: int | None = None, max_hours: float = MAX_HOURS_DEFAULT,
         allow_dirty: bool = False, force: bool = False,
         base_dir: str = BASE_DIR, run_root: str = RUN_ROOT) -> None:
    """Estimate every result on every part and write the tables, figure and manifest.

    Parameters
    ----------
    mode : str, default "final"
        "final", or "smoke" (SMOKE_N_DRAWS draws, SMOKE_N_STATES States,
        outputs under data/processed/smoke/).
    n_draws : int or None, optional
        Design-B draws; N_DRAWS in final and SMOKE_N_DRAWS in smoke when None.
    max_hours : float, default MAX_HOURS_DEFAULT
        Stop before the loop when the projected run time exceeds this.
    allow_dirty : bool, default False
        Mark the run as deliberately dirty in the manifest; the run is not refused.
    force : bool, default False
        Run although a declared input is stale.
    base_dir : str, default BASE_DIR
        Repository root.
    run_root : str, default RUN_ROOT
        Root the outputs are written under.

    Raises
    ------
    SystemExit
        On a pass, a guard mismatch, inconsistent county keys or a projected
        run time above `max_hours`.
    """
    core_io.utf8_console()
    core_io.require_primary_run("12_stability")
    if mode not in ("final", "smoke"):
        raise SystemExit(f"[{SCRIPT}] mode must be final or smoke, got {mode!r}")
    if SEED != TR.RANDOM_SEED:
        raise SystemExit(f"[{SCRIPT}] SEED {SEED} differs from the pipeline seed "
                         f"{TR.RANDOM_SEED}")
    started = time.time()
    n_draws = n_draws if n_draws is not None else (N_DRAWS if mode == "final"
                                                   else SMOKE_N_DRAWS)
    root = run_root if mode == "final" else os.path.join(run_root, TR.SMOKE_SUBDIR)
    tables_dir = os.path.join(root, OUT_TABLES)
    fig_path = os.path.join(root if mode == "smoke" else base_dir, OUT_FIGURES,
                            f"{FIG_FOREST}.png")

    git = core_io.require_clean_working_tree(base_dir, allow_dirty, SCRIPT)
    inputs = stage_inputs(base_dir, run_root)
    declared = core_io.validate_inputs(inputs, base_dir)
    stale = core_io.assert_inputs_not_stale(inputs, base_dir, force, SCRIPT)

    print(f"[{SCRIPT}] {ANALYSIS_NAME}  (mode={mode}, draws={n_draws})")
    print(f"  commit {git.get('commit')}  {git.get('reproducibility_status')}")

    # --- samples, results and the published values -------------------------
    samples: list[Sample] = []
    results: list[Result] = []
    guard: list[dict] = []
    meta: dict[str, dict] = {}
    for build in (lambda: sq1_samples(base_dir), lambda: sq2_samples(base_dir, run_root),
                  lambda: sq3_samples(base_dir)):
        s, r, g, m = build()
        samples += s
        results += r
        guard += g
        meta.update(m)
    by_id = {s.sample_id: s for s in samples}

    # --- full sample: guard and timing ----------------------------------------
    t0 = time.time()
    full: dict[str, dict] = {}
    n_full: dict[str, int] = {}
    for s in samples:
        values, why, _nw = run_estimator(s, None)
        if values is None:
            raise SystemExit(f"[{SCRIPT}] {s.sample_id}: the full sample fails ({why})")
        full[s.sample_id] = values
        n_full[s.sample_id] = rows_used(s, None)
    full_seconds = time.time() - t0
    guard_rows = check_guard(full, n_full, guard)
    print(f"\n  guard: {len(guard_rows)} published values reproduced (rtol {GUARD_RTOL:g}); "
          f"one full pass {full_seconds:.1f} s")

    # --- county keys and parts ------------------------------------------------
    keys, ct_retired = check_county_keys({s.sample_id: s.county for s in samples})
    if ct_retired:
        print(f"  Connecticut rows under a retired county code, kept as their own "
              f"clusters as in 09: {ct_retired}")
    index = pd.Index(keys)
    for s in samples:
        s.codes = index.get_indexer(s.county)
    states = sorted(set(state_of(keys)))
    if mode == "smoke":
        states = states[:SMOKE_N_STATES]
    parts = half_sample_parts(len(keys), n_draws, SEED) + state_parts(keys, states)
    projected = projected_seconds(full_seconds, n_draws, len(states))
    print(f"  {len(keys):,} county keys in {len(set(state_of(keys)))} States; "
          f"{len(parts)} parts; projected {projected / 3600:.2f} h")
    if projected > max_hours * 3600:
        raise SystemExit(f"[{SCRIPT}] projected run time {projected / 3600:.2f} h exceeds "
                         f"--max-hours {max_hours}; stopped before the loop")

    # --- the loop -------------------------------------------------------------
    est_rows: list[dict] = []
    for r in results:
        s = by_id[r.sample_id]
        est_rows.append({"result_id": r.result_id, "design": DESIGN_FULL, "draw": -1,
                         "half": "", "state_left_out": "", "n_rows": n_full[s.sample_id],
                         "n_counties": int(len(np.unique(s.county))),
                         "estimate": full[s.sample_id][r.key], "status": "ok",
                         "failure_reason": "", "n_warnings": 0})
    results_of: dict[str, list[Result]] = {}
    for r in results:
        results_of.setdefault(r.sample_id, []).append(r)
    t_loop = time.time()
    for i, part in enumerate(parts, start=1):
        for s in samples:
            mask = part.keep[s.codes]
            if mask.all():
                values, why, nw = full[s.sample_id], "", 0     # the State is not in it
                rows = None
            else:
                rows = np.flatnonzero(mask)
                values, why, nw = run_estimator(s, rows)
            n_rows = n_full[s.sample_id] if rows is None else rows_used(s, rows)
            n_cty = int(len(np.unique(s.county[mask])))
            for r in results_of[s.sample_id]:
                est_rows.append({
                    "result_id": r.result_id, "design": part.design, "draw": part.draw,
                    "half": part.half, "state_left_out": part.state, "n_rows": n_rows,
                    "n_counties": n_cty,
                    "estimate": np.nan if values is None else values[r.key],
                    "status": "ok" if values is not None else "failed",
                    "failure_reason": why, "n_warnings": nw})
        if i % 20 == 0 or i == len(parts):
            print(f"  part {i:>4}/{len(parts)}  {time.time() - t_loop:7.0f} s")
    estimates = pd.DataFrame(est_rows)

    # --- summary --------------------------------------------------------------
    sum_rows: list[dict] = []
    for r in results:
        e = estimates[estimates["result_id"] == r.result_id]
        ok = e[e["status"] == "ok"]
        half = ok.loc[ok["design"] == DESIGN_HALF, "estimate"].to_numpy(dtype=float)
        st = dict(zip(ok.loc[ok["design"] == DESIGN_STATE, "state_left_out"],
                      ok.loc[ok["design"] == DESIGN_STATE, "estimate"], strict=True))
        f = float(full[r.sample_id][r.key])
        sum_rows.append({
            "result_id": r.result_id, "sq": r.sq, "hypothesis": r.hypothesis,
            "row_label": r.row_label, "unit": r.unit, "kind": r.kind,
            "full_estimate": f, "full_se": meta[r.result_id]["se"],
            "full_z": f / meta[r.result_id]["se"] if r.kind == KIND_SIGNED else np.nan,
            "se_source": meta[r.result_id]["se_source"],
            "full_verdict": meta[r.result_id]["verdict"],
            "n_half_ok": int(len(half)),
            "n_half_failed": int(((e["design"] == DESIGN_HALF)
                                  & (e["status"] == "failed")).sum()),
            "n_state_ok": int(len(st)),
            "n_state_failed": int(((e["design"] == DESIGN_STATE)
                                   & (e["status"] == "failed")).sum()),
            **summarise_result(f, half, st, r.kind),
        })
    summary = pd.DataFrame(sum_rows)

    written: list[str] = []
    core_io.write_table(estimates, tables_dir, OUT_ESTIMATES, written, base_dir)
    core_io.write_table(summary, tables_dir, OUT_SUMMARY, written, base_dir)
    draw_forest(summary, 2 * n_draws, len(states), fig_path)
    written.append(core_io.project_relative(fig_path, base_dir))
    print(f"\n  {'result':<22} {'label':<12} {'same sign':>9}  flipping States")
    for _, row in summary.iterrows():
        share = row["share_same_sign_half"]
        print(f"  {row['result_id']:<22} {row['stability_label']:<12} "
              f"{'' if pd.isna(share) else f'{share:9.2f}':>9}  {row['states_flipping_sign']}")

    failed = int((estimates["status"] == "failed").sum())
    warn = [f"{failed} part estimates failed; see failure_reason"] if failed else []
    sha = {core_io.project_relative(p, base_dir): core_io.sha256_file(p)
           for p in [os.path.join(tables_dir, OUT_ESTIMATES),
                     os.path.join(tables_dir, OUT_SUMMARY), fig_path]}
    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME, script=SCRIPT, base_dir=base_dir,
        input_paths=[i.path for i in inputs], outputs=written,
        runtime_seconds=time.time() - started, git=git, seed=SEED, warnings=warn,
        stale_inputs=stale,
        extra={
            "declared_inputs": declared,
            "output_sha256": sha,
            "run_mode": mode,
            "valid_for_inference": mode == "final",
            "register_entry": "docs/decisions_sq1.md, STAB (2026-11-02)",
            "registration": "not preregistered (author decision 2026-11-02)",
            "design": {
                "resampling_unit": "5-digit county key, the stages' cluster",
                "half_samples": {"draws": n_draws, "estimates_per_result": 2 * n_draws,
                                 "split": "permute the keys; floor(G/2) to A, rest to B",
                                 "seed": SEED},
                "leave_one_state_out": {"states": states,
                                        "state": "first two digits of the key"},
                "stable_if": f"share with the full-sample sign >= {STABLE_SHARE} in the "
                             f"half-samples and no State flips the sign",
                "range": f"{RANGE_PCT[0]:g}th-{RANGE_PCT[1]:g}th percentile",
                "tau_hat": "descriptive; percentile in the full-sample FIAR of the cell",
            },
            "n_county_keys": int(len(keys)),
            "ct_retired_county_rows": ct_retired,
            "full_pass_seconds": round(full_seconds, 1),
            "guard": guard_rows,
            "samples": {s.sample_id: {"n_rows": n_full[s.sample_id],
                                      "n_counties": int(len(np.unique(s.county)))}
                        for s in samples},
            "figure": core_io.project_relative(fig_path, base_dir),
        })
    rel = core_io.write_manifest(os.path.join(tables_dir, OUT_MANIFEST), manifest, base_dir)
    print(f"  {'provenance manifest':<40} {rel}")
    print(f"[{SCRIPT}] done in {time.time() - started:.1f} s")


if __name__ == "__main__":
    _parser = argparse.ArgumentParser(description=ANALYSIS_NAME)
    _parser.add_argument("--mode", choices=["final", "smoke"], default="final")
    _parser.add_argument("--n-draws", type=int, default=None,
                         help=f"half-sample draws (default {N_DRAWS} final, "
                              f"{SMOKE_N_DRAWS} smoke)")
    _parser.add_argument("--max-hours", type=float, default=MAX_HOURS_DEFAULT,
                         help="stop before the loop when the projected run time is longer")
    _parser.add_argument("--allow-dirty", action="store_true",
                         help="mark the run as deliberately dirty in the manifest; the "
                              "run is not refused. Results from such a run correspond to no "
                              "commit and must not be cited as reproducible from one.")
    _parser.add_argument("--force", action="store_true",
                         help="run even though a declared input is older than something it "
                              "was derived from. The manifest records which.")
    _args = _parser.parse_args()
    core_io.require_primary_run("12_stability")
    _log_root = RUN_ROOT if _args.mode == "final" else os.path.join(RUN_ROOT, TR.SMOKE_SUBDIR)
    _tee = core_io.Tee(sys.stdout, os.path.join(_log_root, OUT_LOG))
    sys.stdout = _tee
    try:
        main(mode=_args.mode, n_draws=_args.n_draws, max_hours=_args.max_hours,
             allow_dirty=_args.allow_dirty, force=_args.force)
    finally:
        sys.stdout = _tee._stream
        _tee.close()
