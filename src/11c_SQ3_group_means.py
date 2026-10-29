"""Tabulate unadjusted SQ3 group means by poverty tercile, majority and bin.

The stage describes the H4a-d and H5a-d outcomes on 11's estimation
samples: means by poverty tercile, by majority group and by raw
poverty-share bin, and a LOWESS curve. It uses no controls, no State fixed
effects and no model, so every number describes the sample and none is an
effect; the models are in 11_SQ3_equity.py. The thesis cites the bin and
tercile means in Appendix F. The stage also draws two national tract
maps, Figures 5 and 6: the majority group and the CRS discount share.

Notes
-----
Run::

    python src/11c_SQ3_group_means.py [--allow-dirty] [--force]

Run once 11's inputs exist, on the primary run only. The stage refuses a
dirty working tree unless --allow-dirty and a stale input unless --force.

The stage loads 11 through core_io.load_sibling and rebuilds its samples
with 11's own functions in the order of 11's main(). The complete-case
rule of 11.fit_model is not callable on its own, so `estimation_sample`
restates it from 11's constants. 11 in turn loads this module lazily for
`cluster_mean`, the CI of its bin means, so that signature is an
interface. Importing the module reads no file, prints nothing and writes
nothing.

Tables keep the computed scale (shares as fractions, USD). Labels, units,
CI wording, period and sign convention come from labels.py; titles and
footnote sentence frames are written here, as in 11. The figure column of
the tables holds the FIG_* labels; the stage draws no group-mean figure.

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
data/processed/unit_panel_<year>_<year>.parquet
    From 07b.
data/raw/acs22_cousub22_tract22_st09.txt
    Raw download.
data/raw/geo/us_tracts/cb_<year>_us_tract_500k.shp
    Raw download.
data/raw/tab20_tract20_tract10_natl.txt
    Raw download.
data/raw/us-states.geojson
    Raw download.

These are 11's declared inputs (11.stage_inputs), read through 11's
builders, and the map geometry as 11b reads it.

Outputs:

output/figures/sq3/sq3_map_crs_discount_<year>.png
output/figures/sq3/sq3_map_majority_<year>.png
output/tables/sq3/primary/sq3_group_means_majority.csv
output/tables/sq3/primary/sq3_group_means_manifest.json
output/tables/sq3/primary/sq3_group_means_terciles.csv
output/tables/sq3/primary/sq3_raw_bins.csv
output/tables/sq3/primary/sq3_raw_lowess.csv

Log output/logs/11c_SQ3_group_means.log.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from collections.abc import Sequence

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core_io  # noqa: E402
import labels as GL  # noqa: E402

SCRIPT = "11c_SQ3_group_means.py"
ANALYSIS_NAME = "SQ3 descriptive group means: poverty terciles, majority group, raw bins"
BASE_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Root for tables and the log (core_io.run_root); figures stay under BASE_DIR,
# as in 11.
RUN_ROOT: str = core_io.run_root()

# 11's sample code, so both stages describe the same tracts.
E11 = core_io.load_sibling("11_SQ3_equity.py", "_sq3_equity_for_group_means")

Y0, Y1 = 2023, 2024

# --- outputs ----------------------------------------------------------------
OUT_TABLES = os.path.join("output", "tables", "sq3", "primary")
OUT_FIGURES = os.path.join("output", "figures", "sq3")
OUT_LOG = os.path.join("output", "logs", "11c_SQ3_group_means.log")
OUT_TERCILES = "sq3_group_means_terciles.csv"
OUT_MAJORITY = "sq3_group_means_majority.csv"
OUT_BINS = "sq3_raw_bins.csv"
OUT_LOWESS = "sq3_raw_lowess.csv"
OUT_MANIFEST = "sq3_group_means_manifest.json"
FIG_H4_TERCILES = "sq3_H4_terciles"
FIG_H5_TERCILES = "sq3_H5_terciles"
FIG_H4_BINS = "sq3_H4_raw_bins"
FIG_H5_BINS = "sq3_H5_raw_bins"
FIG_H4_LOWESS = "sq3_H4_raw_lowess"
FIG_H5_LOWESS = "sq3_H5_raw_lowess"
FIG_MAP_MAJORITY = f"sq3_map_majority_{Y1}"
FIG_MAP_CRS = f"sq3_map_crs_discount_{Y1}"

# The panels and 11's samples (11.MODELS):
#   H4a                ACS tracts with owner-occupied units, rescue successors
#                      excluded ('owner_units_excl')
#   H4b-USD, H4c, H4d  at least 10 in-force policies in 2023 or 2024
#                      ('observed'); H4b-USD is the mean coverage per policy
#                      in USD, H4d the building deductible
#   H5a                in_cer_sample of dyn_panel_unit ('cer')
#   H5b-d              in_cdidii_sample of dyn_panel_unit ('cdidii'); H5d is
#                      the building deductible
# H5 runs on 11's unit table (one row per unit), not on the FIAR-2024 tracts,
# so the CER sample keeps exits.
H4: tuple[str, ...] = ("H4a", "H4b-USD", "H4c", "H4d")
H5: tuple[str, ...] = ("H5a", "H5b", "H5c", "H5d")
MODEL: dict[str, tuple] = {m[0]: m for m in E11.MODELS}
# 11's H4b, the max-coverage share (sample 'observed'), beside the dollar
# coverage panel. Its rows are appended to the tercile and majority tables so
# every earlier row keeps its place; the raw-bin and LOWESS tables omit it.
SHARE_PANEL: tuple[str, ...] = ("H4b",)
#: model code -> panel name in the tables, where the two differ.
PANEL_NAME: dict[str, str] = {"H4b": "H4b-share"}
#: H7's tercile descriptives, the CRS discount share and depth (samples
#: 'observed' and 'observed_crs'). Rows are appended to the tercile table only.
CRS_PANELS: tuple[str, ...] = ("H7a", "H7b")
CRS_TABLE_ONLY: str = "table only (H7, D-SPEC tercile descriptives)"


def panel_name(hyp: str) -> str:
    """Return the panel name a model's rows carry in the tables.

    Parameters
    ----------
    hyp : str
        Model id.

    Returns
    -------
    str
        The PANEL_NAME entry, or the model id when there is none.
    """
    return PANEL_NAME.get(hyp, hyp)


# outcome column -> (glossary key, multiplier to the glossary unit)
OUTCOME: dict[str, tuple[str, float]] = {
    "has_policy": ("presence", 100.0),
    "mean_cov_y1": ("coverage", 1.0),
    "max_share_y1": ("coverage_max_share", 100.0),
    "share_contents_y1": ("contents", 100.0),
    "mean_dedb_y1": ("deductible_building", 1.0),
    "CER": ("CER", 100.0),
    "CDI": ("CDI", 100.0),
    "CTU": ("CTU", 100.0),
    "DII_building": ("DII_building", 100.0),
    "crs_discount_share": ("crs_discount_share", 100.0),
    "crs_depth": ("crs_class_depth", 1.0),
}

TERCILES: tuple[str, ...] = ("low", "middle", "high")

MAJORITY_KEYS: tuple[str, ...] = ("white_nh", "black_nh", "hispanic", "asian_nh")
NONE_GROUP: str = "none"
MAJORITY_ORDER: tuple[str, ...] = (*MAJORITY_KEYS, NONE_GROUP)
MAJORITY_SHARE: float = 0.5
POP_COL: str = "race_total"
#: Opacity of group j's colour, matplotlib's C<j>, on white; the map draws it
#: opaque (group_color), because tract rings overlap.
GROUP_ALPHA: float = 0.75

#: CRS map classes of crs_discount_share: exactly 0, below one half, below one,
#: exactly 1 (CRS ratings are per community, so most tracts sit at 0 or 1).
#: 0 % includes a NULL class and class 10.
CRS_LABELS: tuple[str, ...] = ("0 %", "> 0 to < 50 %", "50 to < 100 %", "100 %")
CRS_COLORS: tuple[str, ...] = ("#d9d9d9", "#bae4b3", "#74c476", "#238b45")

BIN_WIDTH: float = 0.02
BIN_TOP: float = 0.40
MIN_BIN_N: int = 100

LOWESS_FRAC: float = 0.3
LOWESS_IT: int = 0
LOWESS_GRID: int = 200

Z95: float = 1.96
CI_KEY: str = "mean_county_cluster"


# =============================================================
# PURE FUNCTIONS - no file I/O, testable on small frames
# =============================================================

def estimation_sample(t: pd.DataFrame, hyp: str) -> pd.DataFrame:
    """Return the rows that 11 fits a model on.

    Parameters
    ----------
    t : pandas.DataFrame
        Tract or unit table built by 11's functions.
    hyp : str
        Model id, a key of MODEL.

    Returns
    -------
    pandas.DataFrame
        The rows of `t` that pass 11's select_sample and then the
        complete-case rule of 11.fit_model (no missing or infinite value in
        county, the outcome, the focal regressors, the controls and the
        fixed-effect column); all columns are kept.
    """
    _h, _lab, ycol, xcols, _fam, samp, ctl = MODEL[hyp]
    frame = E11.select_sample(t, samp)
    controls = E11.model_controls(hyp, ctl)
    fe = [E11.FE_COL] if ctl else []
    cols = ["county", ycol, *xcols, *controls, *fe]
    ok = frame[cols].replace([np.inf, -np.inf], np.nan).notna().all(axis=1)
    return frame[ok]


def cluster_mean(y, groups) -> tuple[int, float, float]:
    """Return the mean and its cluster-robust standard error.

    The estimate is statsmodels OLS of `y` on a constant with
    cov_type='cluster'. 11 calls this function for the CI of its bin means.

    Parameters
    ----------
    y : array_like
        Values.
    groups : array_like
        Cluster of each value.

    Returns
    -------
    n : int
        Number of values.
    mean : float
        The mean; NaN when there is no value.
    se : float
        The standard error; NaN for fewer than two values or one cluster.
    """
    import statsmodels.api as sm
    y = np.asarray(y, dtype=float)
    n = len(y)
    if n == 0:
        return 0, np.nan, np.nan
    if n == 1 or pd.Series(groups).nunique() < 2:
        return n, float(y.mean()), np.nan
    g = pd.factorize(pd.Series(groups))[0]
    res = sm.OLS(y, np.ones((n, 1))).fit(cov_type="cluster", cov_kwds={"groups": g})
    return n, float(res.params[0]), float(res.bse[0])


def mean_row(d: pd.DataFrame, ycol: str) -> dict:
    """Return n, mean, SE and the 95 % CI of an outcome, clustered on county.

    The CI is mean +/- 1.96 * SE (labels.ci('mean_county_cluster')).

    Parameters
    ----------
    d : pandas.DataFrame
        The sample, with a county column (five-digit FIPS).
    ycol : str
        Outcome column.

    Returns
    -------
    dict
        The keys n, mean, se, ci_lo and ci_hi.
    """
    n, m, se = cluster_mean(d[ycol], d["county"])
    return {"n": n, "mean": m, "se": se, "ci_lo": m - Z95 * se, "ci_hi": m + Z95 * se}


def tercile_cuts(poverty) -> tuple[float, float]:
    """Return the 1/3 and 2/3 quantiles of the poverty share.

    main cuts once, on the H4a estimation sample, and every panel uses
    these cut points.

    Parameters
    ----------
    poverty : array_like
        Poverty shares (11's column `poverty`).

    Returns
    -------
    lo : float
        Lower cut point.
    hi : float
        Upper cut point.
    """
    lo, hi = np.quantile(np.asarray(poverty, dtype=float), [1 / 3, 2 / 3])
    return float(lo), float(hi)


def assign_tercile(poverty, lo: float, hi: float) -> pd.Series:
    """Assign each poverty share to the low, middle or high tercile.

    A tract at a cut point belongs to the lower tercile.

    Parameters
    ----------
    poverty : array_like
        Poverty shares.
    lo : float
        Lower cut point.
    hi : float
        Upper cut point.

    Returns
    -------
    pandas.Series
        The tercile labels as strings.
    """
    return pd.cut(pd.Series(poverty, dtype=float), [-np.inf, lo, hi, np.inf],
                  right=True, labels=list(TERCILES)).astype(str)


def majority_group(shares: pd.DataFrame) -> pd.Series:
    """Return the group with more than half of each tract's population.

    Parameters
    ----------
    shares : pandas.DataFrame
        Tract table with the race share columns of GL.RACE_COLUMN for
        MAJORITY_KEYS (shares of race_total, ACS B03002).

    Returns
    -------
    pandas.Series
        The group key per tract; NONE_GROUP for an other-majority tract, a
        tract without majority and a tract with missing shares.
    """
    out = pd.Series(NONE_GROUP, index=shares.index, dtype=object)
    for k in MAJORITY_KEYS:
        s = pd.to_numeric(shares[GL.RACE_COLUMN[k]], errors="coerce")
        out[(s > MAJORITY_SHARE).fillna(False).to_numpy()] = k
    return out


def initial_edges() -> list[float]:
    """Return the initial bin edges: steps of BIN_WIDTH to BIN_TOP, open top.

    Returns
    -------
    list of float
        0, 0.02, ..., 0.40 and infinity.
    """
    n = int(round(BIN_TOP / BIN_WIDTH))
    return [round(i * BIN_WIDTH, 10) for i in range(n + 1)] + [np.inf]


def bin_counts(x, edges: Sequence[float]) -> np.ndarray:
    """Count the values in each left-closed bin.

    Parameters
    ----------
    x : array_like
        Values.
    edges : sequence of float
        Bin edges; bin i is [edges[i], edges[i+1]).

    Returns
    -------
    numpy.ndarray
        Count per bin.
    """
    x = np.asarray(x, dtype=float)
    return np.array([int(((x >= lo) & (x < hi)).sum())
                     for lo, hi in zip(edges[:-1], edges[1:], strict=True)])


def merge_bins(x, edges: Sequence[float] | None = None,
               min_n: int = MIN_BIN_N) -> tuple[list[float], list[tuple[float, float]]]:
    """Merge small bins until every bin holds at least `min_n` tracts.

    A small bin merges into its left neighbour, the first bin into its
    right one. The merge runs per panel, since the samples differ.

    Parameters
    ----------
    x : array_like
        Poverty shares.
    edges : sequence of float or None, optional
        Initial edges; `initial_edges` when None.
    min_n : int, default MIN_BIN_N
        Minimum tracts per bin.

    Returns
    -------
    edges : list of float
        The resulting edges.
    merged : list of tuple of float
        The (lo, hi) bins wider than one step.
    """
    edges = list(initial_edges() if edges is None else edges)
    i = 0
    while len(edges) > 2 and i < len(edges) - 1:
        c = bin_counts(x, edges)
        if c[i] >= min_n:
            i += 1
            continue
        if i == 0:
            del edges[1]          # first bin into its right neighbour
        else:
            del edges[i]          # bin i into its left neighbour
            i -= 1
    merged = [(lo, hi) for lo, hi in zip(edges[:-1], edges[1:], strict=True)
              if np.isfinite(hi) and hi - lo > BIN_WIDTH + 1e-9
              or not np.isfinite(hi) and lo < BIN_TOP - 1e-9]
    return edges, merged


def lowess_curve(x, y, grid) -> np.ndarray:
    """Evaluate the statsmodels LOWESS curve on a grid.

    The fit uses LOWESS_FRAC and LOWESS_IT and draws no confidence band.

    Parameters
    ----------
    x : array_like
        Poverty shares.
    y : array_like
        Outcome values aligned with `x`.
    grid : array_like
        Evaluation points.

    Returns
    -------
    numpy.ndarray
        The curve at each grid point.
    """
    from statsmodels.nonparametric.smoothers_lowess import lowess
    return np.asarray(lowess(np.asarray(y, dtype=float), np.asarray(x, dtype=float),
                             frac=LOWESS_FRAC, it=LOWESS_IT, xvals=np.asarray(grid)),
                      dtype=float)


# =============================================================
# TABLE BUILDERS
# =============================================================

def universe_name(samp: str) -> str:
    """Return a sample's name as the tables write it (11's SAMPLE_NAME).

    Parameters
    ----------
    samp : str
        Sample key.

    Returns
    -------
    str
        The name.
    """
    return E11.SAMPLE_NAME[samp]


def tercile_rows(samples: dict, hyps: Sequence[str], figure: str,
                 lo: float, hi: float) -> list[dict]:
    """Return the tercile means of each panel.

    Parameters
    ----------
    samples : dict
        Estimation sample by model id.
    hyps : sequence of str
        Model ids.
    figure : str
        Label written in the figure column.
    lo : float
        Lower tercile cut.
    hi : float
        Upper tercile cut.

    Returns
    -------
    list of dict
        One row per model and tercile with the cuts and the `mean_row`
        fields.
    """
    rows = []
    for hyp in hyps:
        ycol = MODEL[hyp][2]
        d = samples[hyp].assign(_terc=assign_tercile(samples[hyp]["poverty"], lo, hi).to_numpy())
        for terc in TERCILES:
            rows.append({"figure": figure, "panel": panel_name(hyp), "tercile": terc,
                         "cut_lo": lo, "cut_hi": hi,
                         **mean_row(d[d["_terc"] == terc], ycol)})
    return rows


def majority_rows(samples: dict, hyps: Sequence[str],
                  head_from: str | None = None) -> list[dict]:
    """Return the majority-group means of each panel.

    Parameters
    ----------
    samples : dict
        Estimation sample by model id, each with the _major column.
    hyps : sequence of str
        Model ids.
    head_from : str or None, optional
        Model whose sample gives every row's tract and population counts;
        the first of `hyps` when None.

    Returns
    -------
    list of dict
        One row per model and group with the counts and the `mean_row`
        fields.
    """
    base = samples[head_from or hyps[0]]
    head = {g: (int((base["_major"] == g).sum()),
                float(pd.to_numeric(base.loc[base["_major"] == g, POP_COL],
                                    errors="coerce").sum()))
            for g in MAJORITY_ORDER}
    rows = []
    for hyp in hyps:
        d, ycol = samples[hyp], MODEL[hyp][2]
        for g in MAJORITY_ORDER:
            rows.append({"group": g, "n_tracts": head[g][0], "population": head[g][1],
                         "panel": panel_name(hyp), **mean_row(d[d["_major"] == g], ycol)})
    return rows


def bin_rows(samples: dict, hyps: Sequence[str], figure: str) -> tuple[list[dict], dict]:
    """Return the poverty-bin means of each panel.

    The bins come from `merge_bins` per model.

    Parameters
    ----------
    samples : dict
        Estimation sample by model id.
    hyps : sequence of str
        Model ids.
    figure : str
        Label written in the figure column.

    Returns
    -------
    rows : list of dict
        One row per model and bin with the bin edges, the `mean_row`
        fields and the bin's mean poverty share (_x).
    merges : dict
        The merged bins of `merge_bins` by model id.
    """
    rows, merges = [], {}
    for hyp in hyps:
        d, ycol = samples[hyp], MODEL[hyp][2]
        edges, merged = merge_bins(d["poverty"])
        merges[hyp] = merged
        for lo, hi in zip(edges[:-1], edges[1:], strict=True):
            sub = d[(d["poverty"] >= lo) & (d["poverty"] < hi)]
            rows.append({"figure": figure, "panel": hyp, "bin_lo": lo, "bin_hi": hi,
                         **mean_row(sub, ycol), "_x": float(sub["poverty"].mean())})
    return rows, merges


def lowess_rows(samples: dict, hyps: Sequence[str], figure: str) -> list[dict]:
    """Return the LOWESS curve of each panel.

    Each curve is evaluated on LOWESS_GRID points from 0 to the sample's
    highest poverty share.

    Parameters
    ----------
    samples : dict
        Estimation sample by model id.
    hyps : sequence of str
        Model ids.
    figure : str
        Label written in the figure column.

    Returns
    -------
    list of dict
        One row per model and grid point.
    """
    rows = []
    for hyp in hyps:
        d, ycol = samples[hyp], MODEL[hyp][2]
        grid = np.linspace(0.0, float(d["poverty"].max()), LOWESS_GRID)
        curve = lowess_curve(d["poverty"], d[ycol], grid)
        rows.extend({"figure": figure, "panel": hyp, "poverty_share": float(p),
                     "lowess": float(v), "n": len(d), "frac": LOWESS_FRAC}
                    for p, v in zip(grid, curve, strict=True))
    return rows


# =============================================================
# MAPS
# =============================================================

def group_name(g: str) -> str:
    """Return the display name of a majority group.

    Parameters
    ----------
    g : str
        Group key.

    Returns
    -------
    str
        "none of these" for NONE_GROUP, the glossary label otherwise.
    """
    return "none of these" if g == NONE_GROUP else GL.label(g, False)


def crs_class(share) -> np.ndarray:
    """Return the CRS map class of each discount share.

    Parameters
    ----------
    share : array_like
        Values of crs_discount_share.

    Returns
    -------
    numpy.ndarray
        Indices into CRS_LABELS: 0 for exactly 0, 1 below one half, 2 below
        one, 3 for exactly 1.

    Raises
    ------
    ValueError
        If a share is missing; the H7a sample has none.
    """
    s = np.asarray(share, dtype=float)
    if np.isnan(s).any():
        raise ValueError(f"{int(np.isnan(s).sum())} missing crs_discount_share values")
    return np.select([s <= 0.0, s < 0.5, s < 1.0], [0, 1, 2], default=3)


def class_counts(classes: dict[str, int], labels: Sequence[str]) -> dict[str, int]:
    """Count the tracts per class label.

    Parameters
    ----------
    classes : dict
        Class index into `labels` by fips11.
    labels : sequence of str
        Class labels.

    Returns
    -------
    dict
        Tract count by label.
    """
    n = pd.Series(list(classes.values())).value_counts()
    return {lab: int(n.get(i, 0)) for i, lab in enumerate(labels)}


def group_color(j: int) -> tuple[float, float, float]:
    """Return the opaque colour of matplotlib's C<j> at GROUP_ALPHA on white.

    Overlapping tract rings would darken a translucent fill.

    Parameters
    ----------
    j : int
        Index of the matplotlib colour cycle.

    Returns
    -------
    tuple of float
        RGB values.
    """
    import matplotlib.colors as mcolors
    r, g, b = mcolors.to_rgb(f"C{j}")
    return tuple(1.0 - GROUP_ALPHA * (1.0 - c) for c in (r, g, b))


def draw_maps(samples: dict, base_dir: str,
              figures_dir: str) -> tuple[dict[str, dict], list[str]]:
    """Draw the majority-group map and the CRS discount map.

    Both maps show the census tracts of the contiguous US as 11b draws its
    overview maps (overview_geometry, draw_class_map), without title or
    footnote; the thesis caption carries them. The majority map colours
    the H4a sample and hatches other tracts white. The CRS map shows H7a's
    outcome, the share of in-force policies rated with a CRS discount class
    (1-9), in the four CRS_LABELS classes on the H7a sample; other tracts
    stay plain white. A map shows area, not population, so large rural
    tracts dominate the picture.

    Parameters
    ----------
    samples : dict
        Estimation sample by model id; H4a with the _major column.
    base_dir : str
        Repository root.
    figures_dir : str
        Directory of the PNG files.

    Returns
    -------
    classes : dict
        Tracts per legend class by figure stem.
    shapes : list of str
        The two geometry files read, for the manifest.
    """
    m11b = core_io.load_sibling("11b_SQ3_coverage_gaps.py", "_coverage_gaps_for_maps")
    shapes = [os.path.join(base_dir, m11b.US_TRACT_SHP),
              os.path.join(base_dir, m11b.US_STATES_GEOJSON)]
    geometry = m11b.overview_geometry(*shapes, os.path.join(base_dir, E11.IN_CROSSWALK),
                                      os.path.join(base_dir, E11.IN_CT_REL))
    png = lambda stem: os.path.join(figures_dir, f"{stem}.png")  # noqa: E731

    h4a = samples["H4a"]
    order = {g: j for j, g in enumerate(MAJORITY_ORDER)}
    majority = dict(zip(h4a["fips11"].astype(str), h4a["_major"].map(order).astype(int),
                        strict=True))
    names = tuple(group_name(g) for g in MAJORITY_ORDER)
    m11b.draw_class_map(
        geometry, majority,
        tuple(group_color(j) for j in range(len(MAJORITY_ORDER))),
        names, f"Majority group of the tract (more than "
               f"{100 * MAJORITY_SHARE:.0f} {GL.PCT} of its population)",
        png(FIG_MAP_MAJORITY), no_policy=False, outside="outside the analysis sample")

    h7a = samples["H7a"]
    crs = dict(zip(h7a["fips11"].astype(str), crs_class(h7a["crs_discount_share"]).tolist(),
                   strict=True))
    m11b.draw_class_map(
        geometry, crs, CRS_COLORS, CRS_LABELS, GL.cap(GL.label("crs_discount_share")),
        png(FIG_MAP_CRS), no_policy=False, outside="outside the analysis sample",
        outside_hatched=False)
    return ({FIG_MAP_MAJORITY: class_counts(majority, names),
             FIG_MAP_CRS: class_counts(crs, CRS_LABELS)}, shapes)


# =============================================================
# THE STAGE
# =============================================================

def main(allow_dirty: bool = False, force: bool = False,
         base_dir: str = BASE_DIR, run_root: str = RUN_ROOT) -> None:
    """Rebuild 11's samples and write the group-mean tables and the maps.

    Parameters
    ----------
    allow_dirty : bool, default False
        Run on a dirty git working tree.
    force : bool, default False
        Run although a declared input is stale.
    base_dir : str, default BASE_DIR
        Repository root.
    run_root : str, default RUN_ROOT
        Root the tables and the manifest are written under.

    Raises
    ------
    SystemExit
        If the race file lacks the population or share columns.
    """
    # The stage is outside the 2024->2025 pass.
    core_io.utf8_console()      # UTF-8 console, whatever the caller set
    core_io.require_primary_run("11c_SQ3_group_means")
    started = time.time()
    label = SCRIPT
    tables_dir = os.path.join(run_root, OUT_TABLES)
    figures_dir = os.path.join(base_dir, OUT_FIGURES)

    git = core_io.require_clean_working_tree(base_dir, allow_dirty, label)
    inputs = E11.stage_inputs(base_dir)
    declared = core_io.validate_inputs(inputs, base_dir)
    stale = core_io.assert_inputs_not_stale(inputs, base_dir, force, label)

    print(f"[{label}] {ANALYSIS_NAME}")
    print(f"  commit {git.get('commit')}  {git.get('reproducibility_status')}")

    # 11's sample path, in the order of 11's main().
    acs = pd.read_parquet(os.path.join(base_dir, E11.IN_ACS))
    race = pd.read_parquet(os.path.join(base_dir, E11.IN_RACE))
    dyn = pd.read_parquet(os.path.join(base_dir, E11.IN_DYN))
    fiar24 = pd.read_parquet(os.path.join(base_dir, E11.IN_FIAR24))
    fiar24["fips11"] = fiar24["fips11"].astype(str)
    counts24, _ct_counts = E11.policy_counts_2024(base_dir, label)
    t = E11.add_outcomes(E11.build_tract_table(acs, race, dyn, fiar24["fips11"],
                                               counts24))
    nri = pd.read_parquet(os.path.join(base_dir, E11.IN_NRI),
                          columns=["fips11", "FLOOD_EALT"])
    t, _ct = E11.add_controls(t, acs, nri, os.path.join(base_dir, E11.IN_CROSSWALK),
                              os.path.join(base_dir, E11.IN_CT_REL))
    t = E11.add_poverty_forms(t)
    t = E11.flag_rescue_successors(t, E11.rescue_successor_set(counts24, base_dir))

    missing = [c for c in (POP_COL, GL.RACE_COLUMN["white_nh"]) if c not in race.columns
               and c not in t.columns]
    if missing:
        raise SystemExit(f"[{label}] {E11.IN_RACE} lacks {missing}")
    pop = race[["fips11", POP_COL]].copy()
    pop["fips11"] = pop["fips11"].astype(str)
    t = t.merge(pop, on="fips11", how="left", validate="many_to_one")
    t["_major"] = majority_group(t).to_numpy()

    samples = {h: estimation_sample(t, h) for h in (*H4, *SHARE_PANEL, *CRS_PANELS)}
    # The change panels use 11's unit table, as 11 fits H5a-d on it.
    t_units = E11.load_unit_table(base_dir)
    samples.update({h: estimation_sample(t_units, h) for h in H5})
    warnings: list[str] = []
    for h, d in samples.items():
        print(f"  {h}  {universe_name(MODEL[h][5]):<44} n={len(d):>7}")
        if len(d) < 100:
            warnings.append(f"{h}: only {len(d)} rows; 11 does not estimate it")

    lo, hi = tercile_cuts(samples["H4a"]["poverty"])
    n_cut = len(samples["H4a"])
    print(f"  common tercile cut on H4a (n={n_cut}): {lo:.4f}, {hi:.4f}")

    terc = (tercile_rows(samples, H4, FIG_H4_TERCILES, lo, hi)
            + tercile_rows(samples, H5, FIG_H5_TERCILES, lo, hi)
            + tercile_rows(samples, SHARE_PANEL, FIG_H4_TERCILES, lo, hi)
            + tercile_rows(samples, CRS_PANELS, CRS_TABLE_ONLY, lo, hi))
    major = (majority_rows(samples, H4)
             + majority_rows(samples, SHARE_PANEL, head_from="H4a"))
    b4, m4 = bin_rows(samples, H4, FIG_H4_BINS)
    b5, m5 = bin_rows(samples, H5, FIG_H5_BINS)
    lw4 = lowess_rows(samples, H4, FIG_H4_LOWESS)
    lw5 = lowess_rows(samples, H5, FIG_H5_LOWESS)

    written: list[str] = []
    core_io.write_table(pd.DataFrame(terc), tables_dir, OUT_TERCILES, written, base_dir)
    core_io.write_table(pd.DataFrame(major), tables_dir, OUT_MAJORITY, written, base_dir)
    core_io.write_table(pd.DataFrame(b4 + b5).drop(columns="_x"), tables_dir, OUT_BINS,
                        written, base_dir)
    core_io.write_table(pd.DataFrame(lw4 + lw5), tables_dir, OUT_LOWESS, written, base_dir)

    # Figures 5 and 6 of the thesis, the maps.
    fig = lambda stem: os.path.join(figures_dir, f"{stem}.png")  # noqa: E731
    map_classes, map_shapes = draw_maps(samples, base_dir, figures_dir)
    for stem, counts in map_classes.items():
        print(f"  {stem}: " + ", ".join(f"{k} {v:,}" for k, v in counts.items()))
    produced = [os.path.join(tables_dir, f) for f in
                (OUT_TERCILES, OUT_MAJORITY, OUT_BINS, OUT_LOWESS)]
    for stem in (FIG_MAP_MAJORITY, FIG_MAP_CRS):
        written.append(core_io.project_relative(fig(stem), base_dir))
        produced.append(fig(stem))

    sha = {core_io.project_relative(p, base_dir): core_io.sha256_file(p)
           for p in produced}
    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME, script=SCRIPT, base_dir=base_dir,
        input_paths=[*(i.path for i in inputs), *map_shapes],
        outputs=written, runtime_seconds=time.time() - started,
        git=git, seed=None, warnings=warnings, stale_inputs=stale,
        extra={
            "declared_inputs": declared,
            "output_sha256": sha,
            "sample_source": "11_SQ3_equity: build_tract_table, add_outcomes, "
                             "add_controls, add_poverty_forms, select_sample; the "
                             "complete-case rule of fit_model (11:385-386) restated "
                             "in estimation_sample",
            "samples": {h: {"sample": MODEL[h][5], "outcome": MODEL[h][2],
                            "n": len(samples[h])} for h in samples},
            "tercile_cut": {"on": "H4a estimation sample", "n": n_cut,
                            "cut_lo": lo, "cut_hi": hi},
            "majority_rule": f"share of {POP_COL} > {MAJORITY_SHARE} in one of "
                             f"{list(MAJORITY_KEYS)}, else {NONE_GROUP}",
            "bins": {"width": BIN_WIDTH, "top": BIN_TOP, "min_n": MIN_BIN_N,
                     "merged": {h: [[a, b if np.isfinite(b) else None] for a, b in m]
                                for h, m in {**m4, **m5}.items()}},
            "lowess": {"frac": LOWESS_FRAC, "it": LOWESS_IT, "grid": LOWESS_GRID},
            "ci": GL.ci(CI_KEY),
            "adjustment": "none: unadjusted means, no controls, no State FE",
            "maps": {"tracts_per_class": map_classes,
                     "drawn": "contiguous US; Alaska, Hawaii and the territories "
                              "are in the samples but not drawn"},
        })
    rel = core_io.write_manifest(os.path.join(tables_dir, OUT_MANIFEST), manifest, base_dir)
    print(f"  {'provenance manifest':<40} {rel}")
    print(f"[{label}] done in {time.time() - started:.1f} s")


if __name__ == "__main__":
    _parser = argparse.ArgumentParser(description=ANALYSIS_NAME)
    _parser.add_argument("--allow-dirty", action="store_true",
                         help="run even though the git working tree is dirty. "
                              "Outputs from such a run correspond to no commit "
                              "and must not be cited as reproducible from one.")
    _parser.add_argument("--force", action="store_true",
                         help="run even though a declared input is older than "
                              "something it was derived from. The manifest "
                              "records which.")
    _args = _parser.parse_args()
    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, OUT_LOG))
    sys.stdout = _tee
    try:
        main(allow_dirty=_args.allow_dirty, force=_args.force)
    finally:
        sys.stdout = _tee._stream
        _tee.close()
