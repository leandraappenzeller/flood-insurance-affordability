"""11c_SQ3_group_means.py - SQ3 descriptive group means: terciles, majority, bins

PURPOSE   Unadjusted group and bin means of the H4a-d and H5a-d outcomes, for
          the talk of 7 October: poverty terciles, majority group, raw
          poverty-share bins and LOWESS. No controls, no State fixed effects,
          no model: every number describes the sample and none is an effect.
          The models are in 11_SQ3_equity.py, which this stage does not change.
          Two national tract maps of the same samples: the majority group
          (H4a sample) and the share of policies rated with a CRS discount
          class (H7a sample).
INPUTS    data/processed/acs_analysis_<year>.parquet  <- 06
          data/processed/acs_race_<year>.parquet  <- 04b
          data/processed/dyn_panel_tract.parquet  <- 10_SQ2_indicators
          data/processed/dyn_panel_unit.parquet  <- 10_SQ2_indicators
          data/processed/fiar_tract_B19013_<year>.parquet  <- 09
          data/processed/nfip_sfh_analysis.parquet  <- 03
          data/processed/nri_flood_index_tract.parquet  <- 08
          data/processed/unit_panel_<year>_<year>.parquet  <- 07b
          data/raw/acs22_cousub22_tract22_st09.txt  <- raw download
          data/raw/geo/us_tracts/cb_<year>_us_tract_500k.shp  <- raw download
          data/raw/tab20_tract20_tract10_natl.txt  <- raw download
          data/raw/us-states.geojson  <- raw download
            11_SQ3_equity's own inputs (11.stage_inputs), through 11's builders;
            the map geometry as 11b reads it
OUTPUTS   output/figures/sq3/sq3_H4_raw_bins.png
          output/figures/sq3/sq3_H4_raw_lowess.png
          output/figures/sq3/sq3_H4_terciles.png
          output/figures/sq3/sq3_H5_raw_bins.png
          output/figures/sq3/sq3_H5_raw_lowess.png
          output/figures/sq3/sq3_H5_terciles.png
          output/figures/sq3/sq3_H6_majority.png
          output/figures/sq3/sq3_map_crs_discount_<year>.png
          output/figures/sq3/sq3_map_majority_<year>.png
          output/tables/sq3/primary/sq3_group_means_majority.csv
          output/tables/sq3/primary/sq3_group_means_manifest.json
          output/tables/sq3/primary/sq3_group_means_terciles.csv
          output/tables/sq3/primary/sq3_raw_bins.csv
          output/tables/sq3/primary/sq3_raw_lowess.csv
            unadjusted group means, no model
            log output/logs/11c_SQ3_group_means.log
RUN       python src/11c_SQ3_group_means.py [--allow-dirty] [--force]; after 11's
            inputs exist.
CONTENTS  PURE FUNCTIONS    panel_name .. lowess_curve
          TABLE BUILDERS    universe_name
          FIGURES           _fmt
          FOOTNOTES         group_name
          MAPS              crs_class .. draw_maps
          THE STAGE         main
CONTRACT  Reads 11 through core_io.load_sibling (MODELS, SAMPLE_NAME,
          select_sample, CONTROLS, FE_COL, the IN_* paths and the builders), and
          11 loads THIS module lazily for cluster_mean (the county-clustered
          mean of SQ3, the CI of 11's bin means): cluster_mean's signature is an
          interface. Labels, units, CI wording, period and sign convention come
          from labels.py (author ruling C4). The maps use 11b's geometry
          reader and draw_class_map, loaded in main(). IMPORT CONTRACT:
          importing this module reads no file, prints nothing and writes
          nothing (loading 11 is side-effect free); the pipeline runs from
          main().
REGISTER  CL-4.4 (ruling S1); CL-4.9; CL-4.10; C20; D4.9 (H7 terciles); SQ3-DIR

SAMPLES
-------
The estimation samples of 11_SQ3_equity, reached through core_io.load_sibling
and built by 11's own functions in 11's main() order:
build_tract_table -> add_outcomes -> add_controls -> add_poverty_forms, then
select_sample(t, sample) per model of 11.MODELS. The complete-case rule of
11.fit_model (its dropna over county, the outcome, the focal
regressors, 11.model_controls and 11.FE_COL) is not callable on its own and is the
ONE line stated again here, in estimation_sample(), with the column list built
from 11's constants (author ruling S1, CL-4.4). Samples per panel:
    H4a        ACS tracts with owner-occupied units, rescue successors
               excluded                                 ('owner_units_excl')
    H4b-USD, H4c, H4d  at least 10 in-force policies in 2023 or 2024 ('observed')
    H5a        in_cer_sample of dyn_panel_unit          ('cer')
    H5b-d      in_cdidii_sample of dyn_panel_unit       ('cdidii')
    (C20: H5 runs on 11's unit table, E11.load_unit_table; one row per unit)
    H4b-share  11's H4b, the max-coverage share, sample 'observed' (CL-4.10):
               tercile and majority tables and figures only, rows appended
    H7a, H7b  11's H7 (D4.9, H4e until SQ3-DIR; the CRS class used to rate the
               policy; samples 'observed' and 'observed_crs'): the tercile table
               only, rows appended after every earlier row (D-SPEC H9's tercile
               descriptives)
The H5 samples are 11's, not the FIAR-2024 tracts: the CER sample keeps exits.
The coverage panel is 11's H4b-USD (mean coverage per policy in USD; since
CL-4.9 11's H4b is the max-coverage share). The rescue successors are flagged
with 11's flag_rescue_successors and rescue_successor_set, as 11's main() does.
H4d and H5d are the building deductible, as 11 fits them. Poverty share is
11's column `poverty` (below_poverty / poverty_total); the cluster is 11's
`county` (five-digit FIPS).

COMMON CUT. Terciles of `poverty` cut once, at the 1/3 and 2/3 quantiles of the
H4a estimation sample; n and the two cut points are printed and go into the
manifest. Every panel uses them, the FIAR-2024 and change panels included.
A tract at a cut point belongs to the lower tercile.

MAJORITY GROUP. The group with more than 50 % of the tract population
(race_total, B03002) in acs_race_2024: white_nh_share, black_nh_share,
hispanic_share, asian_nh_share. Every other tract - other-majority, no
majority, or no population - is "none of these". The counts and population
of the text panel are on the H4a estimation sample.

BINS. Poverty-share bins of 2 pp from 0 to 40 %, one open bin at 40 % and
above, left-closed. A bin with fewer than 100 tracts merges into its left
neighbour (the first bin into its right), repeated until none is left; per
panel, since the samples differ. The dot sits at the mean poverty share of its
bin. Resulting edges are in sq3_raw_bins.csv.

CI. Every whisker: mean +/- 1.96 * SE, SE from statsmodels OLS of the outcome
on a constant with cov_type='cluster' on county (labels.ci('mean_county_cluster')).

LOWESS. statsmodels.nonparametric.smoothers_lowess.lowess, frac=0.3, it=0,
evaluated on 200 poverty-share values from 0 to the sample maximum (the table);
the figure draws that stored curve only up to the 99th percentile of the
panel's poverty share (a LOWESS value at x does not depend on the other grid
points, so the drawn curve is what an evaluation to the 99th percentile would
give). No confidence band. H4a (binary) draws the curve without the points.
The H4 dollar panels and every H5 panel clip the y-axis to the 1st-99th
percentile of the outcome; the curve is fitted on every point.

MAPS (2026-10-22). Census tracts of the contiguous US, drawn as 11b draws its
overview maps (11b.overview_geometry, 11b.draw_class_map; no title, no
footnote - the thesis caption carries them):
    sq3_map_majority     the majority group of every tract of the H4a
                         estimation sample, in the colours of the majority
                         figure; tracts outside it hatched white
    sq3_map_crs_discount H7a's outcome, the share of in-force policies rated
                         with a CRS discount class (1-9), in four classes
                         (CRS_LABELS) on the H7a estimation sample; tracts
                         outside it plain white. 0 % includes NULL and class
                         10 (D-M1); the counts per class are printed and go
                         into the manifest.
A map shows area, not population: large rural tracts dominate the picture.

Tables keep the computed scale (shares as fractions, USD); figures scale to the
glossary unit. Labels, units, CI wording, period and sign convention come from
labels.py; titles and footnote sentence frames are written here, as in 11
(author ruling C4).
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
# The DATA/OUTPUT root for tables and the log (core_io.run_root); figures stay
# under BASE_DIR, as in 11.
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
FIG_H6_MAJORITY = "sq3_H6_majority"
FIG_H4_BINS = "sq3_H4_raw_bins"
FIG_H5_BINS = "sq3_H5_raw_bins"
FIG_H4_LOWESS = "sq3_H4_raw_lowess"
FIG_H5_LOWESS = "sq3_H5_raw_lowess"
FIG_MAP_MAJORITY = f"sq3_map_majority_{Y1}"
FIG_MAP_CRS = f"sq3_map_crs_discount_{Y1}"

H4: tuple[str, ...] = ("H4a", "H4b-USD", "H4c", "H4d")
H5: tuple[str, ...] = ("H5a", "H5b", "H5c", "H5d")
MODEL: dict[str, tuple] = {m[0]: m for m in E11.MODELS}
# CL-4.10: 11's H4b, the max-coverage share (11.max_coverage_share through
# 11.add_outcomes, sample 'observed'), drawn beside the dollar coverage panel in
# the tercile and majority figures. Its rows are APPENDED to both tables so every
# earlier row keeps its place; the raw-bin and LOWESS outputs do not carry it.
SHARE_PANEL: tuple[str, ...] = ("H4b",)
H4_GROUPS: tuple[str, ...] = ("H4a", "H4b-USD", "H4b", "H4c", "H4d")
#: model code -> panel name in the tables, where the two differ.
PANEL_NAME: dict[str, str] = {"H4b": "H4b-share"}
#: D4.9: H7's tercile descriptives (D-SPEC H9: "gradient regression + tercile
#: descriptives"), the share and the depth. Rows APPENDED to the tercile table,
#: after every earlier row; no figure (the model panels are 11's panel e).
CRS_PANELS: tuple[str, ...] = ("H7a", "H7b")
CRS_TABLE_ONLY: str = "table only (H7, D-SPEC tercile descriptives)"


def panel_name(hyp: str) -> str:
    """The panel name a model's rows carry: its PANEL_NAME entry, the model id
    when it has none.

    *hyp* is the model id. Returns the name."""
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
DOLLAR_UNITS: tuple[str, ...] = (GL.USD,)

TERCILE_KEYS: tuple[str, ...] = ("poverty_tercile_low", "poverty_tercile_middle",
                                 "poverty_tercile_high")
TERCILES: tuple[str, ...] = ("low", "middle", "high")

MAJORITY_KEYS: tuple[str, ...] = ("white_nh", "black_nh", "hispanic", "asian_nh")
NONE_GROUP: str = "none"
MAJORITY_ORDER: tuple[str, ...] = (*MAJORITY_KEYS, NONE_GROUP)
MAJORITY_SHARE: float = 0.5
POP_COL: str = "race_total"
#: Bar colour of group j: matplotlib's C<j> at this opacity on white; the map
#: draws the same colour opaque (group_color), because tract rings overlap.
GROUP_ALPHA: float = 0.75

#: CRS map classes of crs_discount_share: exactly 0, below one half, below one,
#: exactly 1 (CRS ratings are per community, so most tracts sit at 0 or 1).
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
    """The rows of *t* that 11 fits model *hyp* on: select_sample, then the
    complete-case rule of 11.fit_model (11:385-386) over the same columns.
    All columns of *t* are kept."""
    _h, _lab, ycol, xcols, _fam, samp, ctl = MODEL[hyp]
    frame = E11.select_sample(t, samp)
    controls = E11.model_controls(hyp, ctl)
    fe = [E11.FE_COL] if ctl else []
    cols = ["county", ycol, *xcols, *controls, *fe]
    ok = frame[cols].replace([np.inf, -np.inf], np.nan).notna().all(axis=1)
    return frame[ok]


def cluster_mean(y, groups) -> tuple[int, float, float]:
    """(n, mean, SE): OLS of *y* on a constant, cluster-robust on *groups*.

    *y* holds the values, *groups* the cluster per value. Returns (0, NaN,
    NaN) for no values, and a NaN SE for one value or a single cluster."""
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
    """n, mean, se and the 95 % CI of *ycol* in *d*, clustered on county.

    *d* is the sample (with a county column), *ycol* the outcome. Returns
    {n, mean, se, ci_lo, ci_hi}."""
    n, m, se = cluster_mean(d[ycol], d["county"])
    return {"n": n, "mean": m, "se": se, "ci_lo": m - Z95 * se, "ci_hi": m + Z95 * se}


def tercile_cuts(poverty) -> tuple[float, float]:
    """The 1/3 and 2/3 quantiles of *poverty*.

    *poverty* holds the poverty shares. Returns (lo, hi)."""
    lo, hi = np.quantile(np.asarray(poverty, dtype=float), [1 / 3, 2 / 3])
    return float(lo), float(hi)


def assign_tercile(poverty, lo: float, hi: float) -> pd.Series:
    """'low' / 'middle' / 'high' by the cut points; a tract at a cut point
    belongs to the lower tercile.

    *poverty* holds the poverty shares, *lo* and *hi* the cut points. Returns
    the labels as strings."""
    return pd.cut(pd.Series(poverty, dtype=float), [-np.inf, lo, hi, np.inf],
                  right=True, labels=list(TERCILES)).astype(str)


def majority_group(shares: pd.DataFrame) -> pd.Series:
    """The group with a share above one half of the tract population, else
    NONE_GROUP (other-majority, no majority, missing shares)."""
    out = pd.Series(NONE_GROUP, index=shares.index, dtype=object)
    for k in MAJORITY_KEYS:
        s = pd.to_numeric(shares[GL.RACE_COLUMN[k]], errors="coerce")
        out[(s > MAJORITY_SHARE).fillna(False).to_numpy()] = k
    return out


def initial_edges() -> list[float]:
    """0, 2, ..., 40 % and an open top.

    Steps of BIN_WIDTH up to BIN_TOP. No argument; returns the edges."""
    n = int(round(BIN_TOP / BIN_WIDTH))
    return [round(i * BIN_WIDTH, 10) for i in range(n + 1)] + [np.inf]


def bin_counts(x, edges: Sequence[float]) -> np.ndarray:
    """Tracts per left-closed bin [edges[i], edges[i+1]).

    *x* holds the values, *edges* the bin edges. Returns the counts per bin."""
    x = np.asarray(x, dtype=float)
    return np.array([int(((x >= lo) & (x < hi)).sum())
                     for lo, hi in zip(edges[:-1], edges[1:], strict=True)])


def merge_bins(x, edges: Sequence[float] | None = None,
               min_n: int = MIN_BIN_N) -> tuple[list[float], list[tuple[float, float]]]:
    """Merge every bin with fewer than *min_n* tracts into its left neighbour
    (the first bin into its right) until none is left. Returns the resulting
    edges and the merged bins (lo, hi) that are wider than one step."""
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
    """statsmodels LOWESS (frac, it as the module constants) evaluated on *grid*.

    *x* and *y* are the aligned values, *grid* the evaluation points. Returns
    the curve on *grid*."""
    from statsmodels.nonparametric.smoothers_lowess import lowess
    return np.asarray(lowess(np.asarray(y, dtype=float), np.asarray(x, dtype=float),
                             frac=LOWESS_FRAC, it=LOWESS_IT, xvals=np.asarray(grid)),
                      dtype=float)


# =============================================================
# TABLE BUILDERS
# =============================================================

def universe_name(samp: str) -> str:
    """The sample's name as the tables write it (11's SAMPLE_NAME).

    *samp* is the sample key. Returns the name."""
    return E11.SAMPLE_NAME[samp]


def tercile_rows(samples: dict, hyps: Sequence[str], figure: str,
                 lo: float, hi: float) -> list[dict]:
    """The tercile means of each panel: per model and poverty tercile, n, mean,
    se and 95 % CI of the outcome (mean_row).

    *samples* maps each model to its estimation sample, *hyps* are the models,
    *figure* labels the rows, *lo* and *hi* are the tercile cuts. Returns the
    rows as dicts."""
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
    """Group means per panel; the tract and population counts of every row come
    from the sample of *head_from* (default the first panel: H4a).

    *samples* maps each model to its sample (with the _major column), *hyps*
    are the models. Returns one row per model and group."""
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
    """The poverty-bin means of each panel: per model, bins of BIN_WIDTH merged
    until each holds MIN_BIN_N tracts (merge_bins), with the mean row and the
    bin's mean poverty (_x, for the plot).

    *samples* maps each model to its sample, *hyps* are the models, *figure*
    labels the rows. Returns (rows, {model: the merged bins})."""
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
    """The LOWESS curve of each panel on LOWESS_GRID points from 0 to the
    sample's highest poverty share.

    *samples* maps each model to its sample, *hyps* are the models, *figure*
    labels the rows. Returns one row per model and grid point."""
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
# FIGURES
# =============================================================

def _fmt(v: float, unit: str) -> str:
    if not np.isfinite(v):
        return "n/a"
    if unit in DOLLAR_UNITS:
        return f"{v:,.0f} {unit}"
    return f"{v:.2f} {unit}" if unit == GL.PP else f"{v:.1f} {unit}"


def _panel(ycol: str) -> tuple[str, float, str]:
    key, k = OUTCOME[ycol]
    return GL.cap(GL.label(key, False)), k, GL.UNIT[key]


def _foot(fig, text: str) -> float:
    foot = GL.wrap(text, fig.get_figwidth(), 8)
    fig.text(0.5, 0.01, foot, ha="center", va="bottom", fontsize=GL.STYLE_ANNOT)
    return 0.02 + GL.text_height(foot, fig.get_figheight(), 8)


def _save(fig, path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=150)


def _universes(samples: dict, hyps: Sequence[str]) -> str:
    def n_of(h):
        d = samples[h]
        if "is_merged" in d:        # C20: a unit sample says how many are merged
            return f"n = {len(d):,}, of which {int(d['is_merged'].sum()):,} merged"
        return f"n = {len(d):,}"
    return "; ".join(f"{h} {universe_name(MODEL[h][5])} ({n_of(h)})" for h in hyps)


def _bars(ax, rows: list[dict], ticks: Sequence[str], ycol: str,
          zero_line: bool) -> None:
    """Bars with 95 % CI whiskers, the mean and n written on each bar."""
    name, k, unit = _panel(ycol)
    pos = np.arange(len(rows))
    m = np.array([r["mean"] for r in rows]) * k
    lo = np.array([r["ci_lo"] for r in rows]) * k
    hi = np.array([r["ci_hi"] for r in rows]) * k
    err = np.vstack([np.nan_to_num(m - lo), np.nan_to_num(hi - m)])
    ax.bar(pos, m, color=[f"C{j}" for j in range(len(rows))], alpha=GROUP_ALPHA, width=0.7)
    ax.errorbar(pos, m, yerr=err, fmt="none", ecolor="0.2", lw=1.0, capsize=3)
    span = np.nanmax(np.abs(np.r_[lo, hi, m])) if len(rows) else 1.0
    for x, r, mv, l_, h_ in zip(pos, rows, m, lo, hi, strict=True):
        up = not (mv < 0)
        yv = (h_ if np.isfinite(h_) else mv) if up else (l_ if np.isfinite(l_) else mv)
        ax.text(x, yv + (0.03 if up else -0.03) * span,
                f"{_fmt(mv, unit)}\nn = {r['n']:,}", ha="center",
                va="bottom" if up else "top", fontsize=7)
    bot = np.nanmin(np.r_[lo, m, 0.0])
    top = np.nanmax(np.r_[hi, m, 0.0])
    ax.set_ylim(bot - 0.25 * span if bot < 0 else 0.0,
                top + 0.25 * span if top > 0 else 0.0)
    if zero_line:
        ax.axhline(0.0, color="0.6", lw=0.8)
    ax.set_xticks(pos, ticks, fontsize=7)
    _axis_label(ax, ycol, zero_line)
    ax.set_title(name, fontsize=GL.STYLE_PANEL)


def _axis_label(ax, ycol: str, change: bool) -> None:
    """One quantity and its unit on the y axis: the glossary label for a level
    (H4), "change 2023->2024 (unit)" for a change indicator (H5), the wording
    of 11's sq3_H5_poverty; thousands separators on a dollar axis."""
    key = OUTCOME[ycol][0]
    unit = GL.UNIT[key]
    ax.set_ylabel(f"change {GL.period(Y0, Y1)} ({unit})" if change else GL.label(key))
    if unit in DOLLAR_UNITS:
        from matplotlib.ticker import FuncFormatter
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _p: f"{v:,.0f}"))


def _tick(text: str) -> str:
    """A category tick on at most three lines, broken only after the first
    ", " and before the first " (", never inside a word."""
    return text.replace(", ", ",\n", 1).replace(" (", "\n(", 1)


def draw_terciles(rows: list[dict], hyps: Sequence[str], title: str,
                  foot: str, path: str, lo: float, hi: float, zero_line: bool) -> None:
    """Draw the tercile figure: one panel per model, the outcome mean with its
    CI per poverty tercile.

    *rows* are tercile_rows' rows, *hyps* the models, *title* and *foot* the
    figure's text, *path* the PNG written, *lo* and *hi* the cuts (in the tick
    labels), *zero_line* draws y = 0. Returns nothing."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, len(hyps), figsize=(4.6 * len(hyps), 4.4))
    ticks = [_tick(GL.tercile(key, lo, hi)) for key in TERCILE_KEYS]
    for ax, hyp in zip(np.atleast_1d(axes), hyps, strict=False):
        _bars(ax, [r for r in rows if r["panel"] == panel_name(hyp)], ticks,
              MODEL[hyp][2], zero_line)
    fig.suptitle(title, fontsize=11)
    bottom = _foot(fig, foot)
    fig.tight_layout(rect=(0, bottom, 1, 1))
    _save(fig, path)
    plt.close(fig)


def draw_majority(rows: list[dict], hyps: Sequence[str], title: str, foot: str,
                  path: str) -> None:
    """Draw the majority-group figure: a table of tracts and population per
    group (from the first model's rows) above one panel per model with the
    outcome mean per group.

    *rows* are majority_rows' rows, *hyps* the models, *title* and *foot* the
    figure's text, *path* the PNG written. Returns nothing."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig = plt.figure(figsize=(4.8 * len(hyps), 6.4))
    gs = fig.add_gridspec(2, len(hyps), height_ratios=(1, 3.2))
    top = fig.add_subplot(gs[0, :])
    top.axis("off")
    names = [group_name(g) for g in MAJORITY_ORDER]
    head = {r["group"]: r for r in rows if r["panel"] == panel_name(hyps[0])}
    cells = [[nm, f"{head[g]['n_tracts']:,}", f"{head[g]['population']:,.0f}"]
             for nm, g in zip(names, MAJORITY_ORDER, strict=True)]
    tab = top.table(cellText=cells, colLabels=["group", "tracts", "population"],
                    cellLoc="right", colLoc="right", edges="horizontal",
                    bbox=(0.0, 0.0, 0.42, 1.0))
    tab.auto_set_font_size(False)
    tab.set_fontsize(9)
    for (r, c), cell in tab.get_celld().items():
        if c == 0:
            cell.get_text().set_horizontalalignment("left")
            cell.PAD = 0.02
        if r == 0:
            cell.get_text().set_fontweight("bold")
    ticks = [_tick(nm) for nm in names]
    for j, hyp in enumerate(hyps):
        ax = fig.add_subplot(gs[1, j])
        _bars(ax, [r for r in rows if r["panel"] == panel_name(hyp)], ticks,
              MODEL[hyp][2], False)
    fig.suptitle(title, fontsize=11)
    bottom = _foot(fig, foot)
    fig.tight_layout(rect=(0, bottom, 1, 1))
    _save(fig, path)
    plt.close(fig)


def draw_bins(rows: list[dict], hyps: Sequence[str], title: str, foot: str,
              path: str, zero_line: bool) -> None:
    """Draw the bin figure: one panel per model, the outcome mean with its CI at
    each bin's mean poverty.

    *rows* are bin_rows' rows, *hyps* the models, *title* and *foot* the
    figure's text, *path* the PNG written, *zero_line* draws y = 0. Returns
    nothing."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, len(hyps), figsize=(3.9 * len(hyps), 3.9))
    for ax, hyp in zip(np.atleast_1d(axes), hyps, strict=False):
        name, k, unit = _panel(MODEL[hyp][2])
        rr = [r for r in rows if r["panel"] == hyp]
        x = 100 * np.array([r["_x"] for r in rr])
        m = k * np.array([r["mean"] for r in rr])
        se = k * np.array([r["se"] for r in rr])
        ax.errorbar(x, m, yerr=Z95 * np.nan_to_num(se), fmt="o", ms=3.5, lw=0.9,
                    capsize=2, color="C0")
        if zero_line:
            ax.axhline(0.0, color="0.6", lw=0.8)
        ax.set_xlabel(GL.label("poverty"))
        _axis_label(ax, MODEL[hyp][2], zero_line)
        ax.set_title(name, fontsize=GL.STYLE_PANEL)
    fig.suptitle(title, fontsize=11)
    bottom = _foot(fig, foot)
    fig.tight_layout(rect=(0, bottom, 1, 1))
    _save(fig, path)
    plt.close(fig)


def clip_limits(y) -> tuple[float, float, int]:
    """The 1st and 99th percentile of *y* and the number of values outside.

    *y* holds the values. Returns (p1, p99, n outside)."""
    y = np.asarray(y, dtype=float)
    lo, hi = np.quantile(y, [0.01, 0.99])
    return float(lo), float(hi), int(((y < lo) | (y > hi)).sum())


def curve_end(poverty) -> float:
    """The 99th percentile of the panel's poverty share: the stored LOWESS
    curve is drawn up to here, not over the thin tail beyond it."""
    return float(np.quantile(np.asarray(poverty, dtype=float), 0.99))


def draw_lowess(rows: list[dict], samples: dict, hyps: Sequence[str], title: str,
                foot: str, path: str, zero_line: bool, clips: dict,
                ends: dict) -> None:
    """Draw the LOWESS figure: one panel per model, every tract as a point (none
    for the binary has_policy) and the stored LOWESS curve up to the panel's
    curve end.

    *rows* are lowess_rows' rows, *samples* maps each model to its sample, *hyps*
    are the models, *title* and *foot* the figure's text, *path* the PNG written,
    *zero_line* draws y = 0, *clips* maps a model to its clip_limits (y-axis
    clipped) and *ends* each model to its curve_end. Returns nothing."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, len(hyps), figsize=(3.9 * len(hyps), 3.9))
    for ax, hyp in zip(np.atleast_1d(axes), hyps, strict=False):
        ycol = MODEL[hyp][2]
        name, k, unit = _panel(ycol)
        d = samples[hyp]
        if ycol != "has_policy":
            ax.scatter(100 * d["poverty"], k * d[ycol], s=2, alpha=0.08,
                       edgecolors="none", color="C0", rasterized=True)
        rr = [r for r in rows if r["panel"] == hyp and r["poverty_share"] <= ends[hyp]]
        ax.plot(100 * np.array([r["poverty_share"] for r in rr]),
                k * np.array([r["lowess"] for r in rr]), color="C3", lw=1.8)
        if hyp in clips:
            ax.set_ylim(k * clips[hyp][0], k * clips[hyp][1])
        if zero_line:
            ax.axhline(0.0, color="0.6", lw=0.8)
        ax.set_xlabel(GL.label("poverty"))
        _axis_label(ax, ycol, zero_line)
        ax.set_title(name, fontsize=GL.STYLE_PANEL)
    fig.suptitle(title, fontsize=11)
    bottom = _foot(fig, foot)
    fig.tight_layout(rect=(0, bottom, 1, 1))
    _save(fig, path)
    plt.close(fig)


def group_name(g: str) -> str:
    """The display name of a majority group: "none of these" for NONE_GROUP,
    the glossary label otherwise.

    *g* is the group key. Returns the name."""
    return "none of these" if g == NONE_GROUP else GL.label(g, False)


# =============================================================
# FOOTNOTES
# =============================================================

UNADJUSTED: str = ("Unadjusted means: no controls, no State fixed effects; they "
                   "describe the sample, not an effect.")


def _pct(v: float) -> str:
    return f"{100 * v:.1f} {GL.PCT}"


def cut_note(lo: float, hi: float, n: int) -> str:
    """The footnote on the tercile cuts: cut once on the H4a estimation sample
    and used in every panel.

    *lo* and *hi* are the cuts, *n* the H4a sample size. Returns the text."""
    return (f"Terciles of the {GL.label('poverty', False)} cut once on the H4a "
            f"estimation sample (n = {n:,}) at {_pct(lo)} and {_pct(hi)}, and used "
            f"in every panel.")


def ci_note() -> str:
    """The footnote on the whiskers (the CI_KEY interval). No argument; returns
    the text."""
    return f"Whiskers: {GL.ci(CI_KEY)}."


def panels_note(hyps: Sequence[str]) -> str:
    """The footnote naming the panels' models, left to right.

    *hyps* are the models. Returns the text."""
    return f"Panels, left to right: models {', '.join(hyps)}."


def period_note(hyps: Sequence[str]) -> str:
    """The footnote on the period: the change period for H5 panels, the
    observation year otherwise.

    *hyps* are the models (the first decides). Returns the text."""
    return (f"Period {GL.period(Y0, Y1)}." if hyps[0].startswith("H5")
            else f"Period {Y1}.")


def sign(hyps: Sequence[str]) -> str:
    """The footnote on the outcomes' sign convention (GL.sign_note).

    *hyps* are the models. Returns the text."""
    return GL.sign_note([MODEL[h][2] for h in hyps])


def bins_note(rows: list[dict], merges: dict, hyps: Sequence[str]) -> str:
    """The footnote on the bins: width, open top bin, the merge rule with the
    bins it merged, and the range of bin n.

    *rows* are bin_rows' rows, *merges* its merged bins per model, *hyps* the
    models. Returns the text."""
    ns = [r["n"] for r in rows]
    merged = "; ".join(
        f"{h}: " + ", ".join(f"{_pct(lo)}-{_pct(hi)}" if np.isfinite(hi)
                             else f"{_pct(lo)} and above" for lo, hi in merges[h])
        for h in hyps if merges[h])
    return (f"Bins of {100 * BIN_WIDTH:.0f} {GL.PP} from 0 to {_pct(BIN_TOP)}, one open "
            f"bin at {_pct(BIN_TOP)} and above; a bin with fewer than {MIN_BIN_N} "
            f"tracts is merged into its left neighbour "
            f"({'merged bins: ' + merged if merged else 'no bin merged'}). "
            f"Dot at the mean {GL.label('poverty', False)} of its bin. Bin n from "
            f"{min(ns):,} to {max(ns):,}.")


def lowess_note(samples: dict, hyps: Sequence[str], clips: dict, ends: dict) -> str:
    """The footnote on the LOWESS figure: the smoother's settings, where each
    curve ends, the clipped y-axes with the points outside, and the n per panel.

    *samples* maps each model to its sample, *hyps* are the models, *clips* and
    *ends* as for draw_lowess. Returns the text."""
    parts = [f"LOWESS (frac = {LOWESS_FRAC}, it = {LOWESS_IT}), no confidence band, "
             f"no model, unadjusted; every tract is one point, no jitter.",
             f"LOWESS drawn from 0 to the 99th percentile of the "
             f"{GL.label('poverty', False)}: "
             + ", ".join(f"{h} {_pct(ends[h])}" for h in hyps) + "."]
    if "H4a" in hyps:
        parts.append("H4a is binary: the curve only, no points.")
    for h, (lo, hi, n_out) in clips.items():
        k = OUTCOME[MODEL[h][2]][1]
        unit = GL.UNIT[OUTCOME[MODEL[h][2]][0]]
        parts.append(f"{h}: y-axis clipped to the 1st-99th percentile "
                     f"({_fmt(k * lo, unit)} to {_fmt(k * hi, unit)}); {n_out:,} "
                     f"points outside.")
    parts.append("n: " + ", ".join(f"{h} {len(samples[h]):,}" for h in hyps) + ".")
    return " ".join(parts)


# =============================================================
# MAPS
# =============================================================

def crs_class(share) -> np.ndarray:
    """The CRS map class of each crs_discount_share in *share*: 0 for exactly
    0, 1 below one half, 2 below one, 3 for exactly 1 (indices into
    CRS_LABELS). A missing share raises ValueError: the H7a sample has none."""
    s = np.asarray(share, dtype=float)
    if np.isnan(s).any():
        raise ValueError(f"{int(np.isnan(s).sum())} missing crs_discount_share values")
    return np.select([s <= 0.0, s < 0.5, s < 1.0], [0, 1, 2], default=3)


def class_counts(classes: dict[str, int], labels: Sequence[str]) -> dict[str, int]:
    """Tracts per class label of *classes* (fips11 -> index into *labels*)."""
    n = pd.Series(list(classes.values())).value_counts()
    return {lab: int(n.get(i, 0)) for i, lab in enumerate(labels)}


def group_color(j: int) -> tuple[float, float, float]:
    """The opaque colour of a C<j> bar at GROUP_ALPHA on white: overlapping
    tract rings would darken a translucent fill."""
    import matplotlib.colors as mcolors
    r, g, b = mcolors.to_rgb(f"C{j}")
    return tuple(1.0 - GROUP_ALPHA * (1.0 - c) for c in (r, g, b))


def draw_maps(samples: dict, base_dir: str,
              figures_dir: str) -> tuple[dict[str, dict], list[str]]:
    """Draw the majority-group map (H4a sample) and the CRS discount map (H7a
    sample) with 11b's geometry and draw_class_map.

    *samples* maps each model to its estimation sample (H4a with _major),
    *base_dir* is the repository root, *figures_dir* where the PNGs go.
    Returns ({figure stem: tracts per legend class}, the two geometry files
    read, for the manifest)."""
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
    """Entry point: SQ3 group means - unadjusted descriptives beside 11's models
    (primary run only).

    Checks a clean working tree (unless *allow_dirty*) and 11's declared inputs
    (stale ones refused unless *force*); *base_dir* is the repository root,
    *run_root* the root the tables are written under. Rebuilds 11's samples,
    writes the tercile, majority-group, raw-bin and LOWESS tables under
    output/tables/sq3/primary/, the seven figures under output/figures/sq3/ and
    the manifest. Returns nothing."""
    # PASS-1 (R3): outside the 2024->2025 pass.
    core_io.utf8_console()      # F-48: UTF-8 console, whatever the caller set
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

    # 11's sample path, in main()'s order (11:801-811).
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
    # C20: the change panels use 11's unit table, as 11 fits H5a-d on it.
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

    pov = GL.label("poverty", False)
    cut = cut_note(lo, hi, n_cut)
    fig = lambda stem: os.path.join(figures_dir, f"{stem}.png")  # noqa: E731

    draw_terciles(terc, H4_GROUPS,
                  f"Observed NFIP protection in {Y1} by {pov} tercile",
                  " ".join([period_note(H4_GROUPS),
                            f"Universe: {_universes(samples, H4_GROUPS)}.",
                            cut, UNADJUSTED, ci_note(), panels_note(H4_GROUPS)]),
                  fig(FIG_H4_TERCILES), lo, hi, False)
    draw_terciles(terc, H5,
                  f"Change {GL.period(Y0, Y1)} by {pov} tercile",
                  " ".join([period_note(H5), f"Universe: {_universes(samples, H5)}.",
                            cut, UNADJUSTED, sign(H5), ci_note(), panels_note(H5)]),
                  fig(FIG_H5_TERCILES), lo, hi, True)
    draw_majority(major, H4_GROUPS,
                  f"Observed NFIP protection in {Y1} by the majority group of the tract",
                  " ".join([period_note(H4),
                            f"Majority group: a group with more than "
                            f"{100 * MAJORITY_SHARE:.0f} {GL.PCT} of the tract "
                            f"population (ACS B03002); 'none of these' covers "
                            f"other-majority and no-majority tracts. Tract counts "
                            f"and population on the H4a sample.",
                            f"Universe: {_universes(samples, H4_GROUPS)}.",
                            UNADJUSTED, ci_note(), panels_note(H4_GROUPS)]),
                  fig(FIG_H6_MAJORITY))
    draw_bins(b4, H4, f"Observed NFIP protection in {Y1} by {pov}, raw bins",
              " ".join([period_note(H4), bins_note(b4, m4, H4), UNADJUSTED,
                        ci_note(), panels_note(H4)]),
              fig(FIG_H4_BINS), False)
    draw_bins(b5, H5, f"Change {GL.period(Y0, Y1)} by {pov}, raw bins",
              " ".join([period_note(H5), bins_note(b5, m5, H5), UNADJUSTED,
                        sign(H5), ci_note(), panels_note(H5)]),
              fig(FIG_H5_BINS), True)
    clips4 = {h: clip_limits(samples[h][MODEL[h][2]]) for h in H4
              if GL.UNIT[OUTCOME[MODEL[h][2]][0]] in DOLLAR_UNITS}
    # every H5 panel is clipped: single tracts reach several hundred per cent
    clips5 = {h: clip_limits(samples[h][MODEL[h][2]]) for h in H5}
    ends = {h: curve_end(samples[h]["poverty"]) for h in (*H4, *H5)}
    draw_lowess(lw4, samples, H4, f"Observed NFIP protection in {Y1} by {pov}, "
                f"every tract", " ".join([period_note(H4),
                                          lowess_note(samples, H4, clips4, ends),
                                          panels_note(H4)]),
                fig(FIG_H4_LOWESS), False, clips4, ends)
    draw_lowess(lw5, samples, H5, f"Change {GL.period(Y0, Y1)} by {pov}, every tract",
                " ".join([period_note(H5), lowess_note(samples, H5, clips5, ends),
                          sign(H5), panels_note(H5)]),
                fig(FIG_H5_LOWESS), True, clips5, ends)
    map_classes, map_shapes = draw_maps(samples, base_dir, figures_dir)
    for stem, counts in map_classes.items():
        print(f"  {stem}: " + ", ".join(f"{k} {v:,}" for k, v in counts.items()))
    produced = [os.path.join(tables_dir, f) for f in
                (OUT_TERCILES, OUT_MAJORITY, OUT_BINS, OUT_LOWESS)]
    for stem in (FIG_H4_TERCILES, FIG_H5_TERCILES, FIG_H6_MAJORITY, FIG_H4_BINS,
                 FIG_H5_BINS, FIG_H4_LOWESS, FIG_H5_LOWESS, FIG_MAP_MAJORITY,
                 FIG_MAP_CRS):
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
