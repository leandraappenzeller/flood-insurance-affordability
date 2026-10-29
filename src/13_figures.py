"""Draw the thesis figures for methods and data, SQ1 and SQ2.

The stage draws the figures of Sections 4.1 and 4.2 and Appendices A, C,
D, E and G, plus the two Choi et al. (2024) figures kept for Appendix G.
Each figure family has one draw function, and one registry, FIGURES,
decides everything else. The SQ2 threshold figures draw the tract units of
07b_tract_units.py (a retired 2010 tract code that carries policies,
merged with its 2020 successors) and state their counts in units, of which
k merged; the FIAR level figures count tracts.

Notes
-----
Run::

    python src/13_figures.py [--force] [--allow-stale] [--allow-dirty]

--force overwrites existing PNGs; without it an existing PNG stays and is
recorded as not drawn. A figure is drawn when every declared input exists
and carries its declared columns. A run that draws at least one figure
writes the manifest. The exit code is 1 when a registered figure was not
drawn for a reason other than an existing PNG or a pass.

The registry is the contract. FIGURES holds one Figure(stem, group,
inputs, draw) per figure: stem is the file name without extension, group
the output folder, inputs maps keys to Input(repo path, declared columns,
producing script), and draw is draw_<family>(inputs, out_path) bound to
its parameters. stage_inputs(), the input checks, the manifest and the
figure tests all derive from it, and no draw function names a path.
Appendix placement is a manuscript decision, not a folder. In a pass only
stems starting with PASS_FIGURE_PREFIXES are drawn; the rest are recorded
as PASS_SKIPPED.

Every GEOID is padded, cut and joined through core_geo. Tests read this
file's text, docstrings included: they pin the _SQ2T_FIG_* assignments,
the require_clean_working_tree call, one call site of the in-force
wrapper, and no path literal in a function or GEOID handling outside
core_geo. Importing the module reads no file, prints nothing and writes
nothing.

Inputs:

data/processed/fiar_tract_B19013_<year>.parquet
    From 09.
data/processed/fiar_unmatched_tracts_B19013.csv
    From 07.
data/processed/nfip_sfh_analysis.parquet
    From 03.
data/processed/nfip_sfh_primary.parquet
    From 00.
data/processed/sq1_benchmark_fiar_tract_<year>.parquet
    From 09f.
data/processed/threshold_h3_lr_profile_CDI_FIAR_censoring_controls.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_lr_profile_CER_FIAR_bivariate.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_lr_profile_DII_FIAR_censoring_controls.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_panel_CDI_FIAR_bivariate.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_panel_CDI_FIAR_censoring_controls.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_panel_CDI_poverty_bivariate.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_panel_CER_FIAR_bivariate.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_panel_CER_poverty_bivariate.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_panel_DII_FIAR_bivariate.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_panel_DII_FIAR_censoring_controls.parquet
    From 10_SQ2_threshold.
data/processed/threshold_h3_panel_DII_poverty_bivariate.parquet
    From 10_SQ2_threshold.
data/processed/tract_units_<year>_<year>.parquet
    From 07b.
data/raw/FimaNfipPoliciesV2.parquet
    Raw download.
output/tables/sq1/benchmark_<year>/sq1_benchmark_03_benchmark_comparison_<year>.csv
    From 09f.
output/tables/sq1/benchmark_<year>/sq1_benchmark_04_attrition_<year>.csv
    From 09f.
output/tables/sq1/benchmark_<year>/sq1_benchmark_05_comparison_<year>_<year>.csv
    From 09f.
output/tables/sq1/primary/01_sample_and_rr2_audit.csv
    From 09.
output/tables/sq1/primary/03_benchmark_comparison_<year>.csv
    From 09.
output/tables/sq2/diagnostics/hls_mandatory_points/sq2_hls_mandatory_points.csv
    From sq2_hls.
output/tables/sq2/primary/threshold_h3_hls_grid.csv
    From 10_SQ2_threshold.
output/tables/sq2/primary/threshold_h3_hls_set.csv
    From 10_SQ2_threshold.
output/tables/sq2/primary/threshold_h3_summary.csv
    From 10_SQ2_threshold.
pairs/2024_2025/data/processed/nfip_sfh_analysis.parquet
    Unknown source.

Declared per figure in FIGURES (section 12).

Outputs:

output/figures/data/attrition_waterfall.png
output/figures/data/nfip_sample_flow.png
output/figures/sq1/fiar_benchmark_<year>_<year>_<year>.png
output/figures/sq1/fiar_benchmark_<year>_vs_<year>.png
output/figures/sq1/h1_fiar_policies_by_band.png
output/figures/sq1/tract_corr_income_vs_fiar_choi.png
output/figures/sq1/tract_corr_income_vs_fiar_choi_by_contents.png
output/figures/sq2/h2_per_policy_coverage_deductible_<year>_<year>.png
output/figures/sq2/h2_policies_and_coverage_<year>_<year>.png
output/figures/sq2/sq2_raw_by_fiar.png
output/figures/sq2/sq2_raw_by_poverty.png
output/figures/sq2/sq2_raw_zoom_by_fiar.png
output/figures/sq2/sq2t_fig2_cer_regime_level_shift.png
output/figures/sq2/sq2t_hls_sets_primary.png
output/figures/sq2/sq2t_regime_fits_primary.png
output/tables/provenance/figures_manifest.json

Each PNG goes to output/figures/<group>/<stem>.png. The manifest records
the sha256 of every PNG drawn and each figure not drawn, with the reason.
Figure counts, computed from FIGURES at import:
"""

# #####################################################################
# 1  IMPORTS AND RUN CONTEXT
# #####################################################################

import argparse
import functools
import os
import sys
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import json

import duckdb
import matplotlib
import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
from matplotlib.legend_handler import HandlerTuple
from matplotlib.lines import Line2D
from scipy import stats

import core_geo
import core_io
import labels as GL
import nfip_universes
from config import MIN_POLICIES_PER_TRACT

SCRIPT = "13_figures.py"
ANALYSIS_NAME = "Figures - methods and data, SQ1 and SQ2"
BASE_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The data and output root: BASE_DIR on the primary run; pairs/2024_2025 in
# the 2024->2025 pass, where the pass's figures and manifest are written.
RUN_ROOT: str = core_io.run_root()
YEARS: list[int] = list(core_io.run_context().years)

FIGURE_ROOT = "output/figures"
MANIFEST_PATH = "output/tables/provenance/figures_manifest.json"
GROUPS: tuple[str, ...] = ("sq1", "sq2", "data")
DPI = 150

#: The reason recorded for a PNG left in place. The only not-drawn reason that
#: does not make the exit code 1.
EXISTS_NO_FORCE = "PNG exists and --force not given"

#: What a pass draws: the change-outcome figures only. Every other figure is a
#: level or SQ1 figure of the primary run; a pass records it as not drawn with
#: PASS_SKIPPED, which does not make the exit code 1.
PASS_FIGURE_PREFIXES: tuple[str, ...] = ("sq2t_", "sq2_raw_")
PASS_SKIPPED = "PASS-1: a primary-run figure, not drawn in a pass"
#: Inputs a pass reads from the primary tree, never from its own root: the raw
#: and reference downloads, the source files, and fiar_tract (09 is primary-only).
SHARED_INPUT_PREFIXES: tuple[str, ...] = ("data/raw/", "data/reference/", "src/",
                                          "data/processed/fiar_tract_")
#: The not-drawn reasons that leave the exit code 0.
BENIGN_NOT_DRAWN: tuple[str, ...] = (EXISTS_NO_FORCE, PASS_SKIPPED)


# #####################################################################
# 2  STYLE
# #####################################################################
# The text sizes by role are labels.STYLE_*.

# Okabe-Ito blue and orange: distinguishable under the common colour-vision
# deficiencies and in greyscale. 2025 (the pass's later year) takes the
# Okabe-Ito bluish green, so 2024 keeps its orange in both runs. 2020 (the
# 2020 benchmark, 09f) takes the Okabe-Ito reddish purple, which none of the
# others uses and which sits apart from 2024's orange.
YEAR_COLORS: dict[int, str] = {2020: "#CC79A7", 2023: "#0072B2", 2024: "#E69F00",
                               2025: "#009E73"}


# One colour per change-indicator margin, keyed by the short margin name.
MARGIN_COLORS: dict[str, str] = {"CER": "#1f4e79", "CDI": "#c0392b",
                                 "DII": "#2E7D32"}


def _apply_style() -> None:
    """Set the rcParams text sizes that every figure inherits."""
    plt.rcParams.update({
        "figure.titlesize":      GL.STYLE_TITLE,
        "axes.titlesize":        GL.STYLE_TITLE,
        "axes.labelsize":        GL.STYLE_AXIS_LABEL,
        "xtick.labelsize":       GL.STYLE_TICK,
        "ytick.labelsize":       GL.STYLE_TICK,
        "legend.fontsize":       GL.STYLE_LEGEND,
        "legend.title_fontsize": GL.STYLE_LEGEND,
    })


def year_color(year: int) -> str:
    """Return the colour of a year from YEAR_COLORS.

    Parameters
    ----------
    year : int
        Analysis year.

    Returns
    -------
    str
        Hex colour.

    Raises
    ------
    KeyError
        If no colour is assigned to the year.
    """
    try:
        return YEAR_COLORS[int(year)]
    except KeyError:
        raise KeyError(f"No colour is assigned to analysis year {year}; add it "
                       f"to YEAR_COLORS.") from None


def _save(fig, out_path: str, tight: bool = True) -> None:
    """Save a figure as PNG at DPI and close it.

    Parameters
    ----------
    fig : matplotlib.figure.Figure
        Figure to save.
    out_path : str
        PNG to write.
    tight : bool, default True
        Use bbox_inches="tight".
    """
    fig.savefig(out_path, dpi=DPI, bbox_inches="tight" if tight else None)
    plt.close(fig)
    print(f"Saved: {core_io.project_relative(out_path, BASE_DIR)}")


def _caption_note(note: str) -> None:
    """Print a caption note instead of drawing it.

    Parameters
    ----------
    note : str
        Note text; runs of whitespace are collapsed.

    Notes
    -----
    Thesis figures carry no figure title and no in-figure note; the thesis
    caption carries them in the text's own type, because drawn titles
    scaled with the figures' widths. Printing the note lets the caption be
    written from the numbers the figure was drawn with. Panel titles of
    multi-panel figures stay.
    """
    print("  caption note: " + " ".join(note.split()))


def _assert_drawn(figure: str, label: str, drawn: float, artefact: float,
                  tol: float = 1e-9) -> None:
    """Stop a figure whose printed number disagrees with its source.

    Parameters
    ----------
    figure : str
        Figure stem, for the message.
    label : str
        What the number is, for the message.
    drawn : float
        Value the figure would show.
    artefact : float
        Value in the source artefact.
    tol : float, default 1e-9
        Absolute tolerance, matching the decimals the label shows.

    Raises
    ------
    AssertionError
        If either value is not finite or they differ by more than `tol`.
    """
    if not (np.isfinite(drawn) and np.isfinite(artefact)):
        raise AssertionError(f"{figure}: {label} is not finite (drawn={drawn!r}, "
                             f"artefact={artefact!r}).")
    if abs(float(drawn) - float(artefact)) > tol:
        raise AssertionError(f"{figure}: the image would show {label} = {drawn!r}, "
                             f"but its artefact says {artefact!r} "
                             f"(tolerance {tol!r}).")


def _format_p(p: float) -> str:
    """Format a p-value to three decimals, or as 'p < 0.001'.

    Parameters
    ----------
    p : float
        The p-value.

    Returns
    -------
    str
        "p < 0.001" or "p = 0.xxx".
    """
    return "p < 0.001" if p < 0.001 else f"p = {p:.3f}"


# #####################################################################
# 3  REGISTRY TYPES
# #####################################################################

@dataclass(frozen=True)
class Input:
    """One file a figure reads.

    Attributes
    ----------
    path : str
        Repository-relative path.
    columns : tuple of str
        Columns the figure reads; empty when the file is not tabular or is
        read whole.
    produced_by : str
        Script that produces the file.
    """
    path: str
    columns: tuple[str, ...] = ()
    produced_by: str = ""


@dataclass(frozen=True)
class Figure:
    """One registered figure.

    Attributes
    ----------
    stem : str
        File name without extension.
    group : str
        Output folder, one of GROUPS.
    inputs : Mapping of str to Input
        Declared inputs, keyed as the draw function reads them.
    draw : callable
        Draw function taking (inputs, out_path), with `inputs` mapped to
        absolute paths.
    """
    stem: str
    group: str
    inputs: Mapping[str, Input]
    draw: Callable[[dict, str], None]

    @property
    def output(self) -> str:
        """Return the project-relative PNG path, FIGURE_ROOT/<group>/<stem>.png.

        Returns
        -------
        str
            Path with forward slashes.
        """
        return "/".join((FIGURE_ROOT, self.group, self.stem + ".png"))


def _cols(inp: Input, *columns: str) -> Input:
    """Return a copy of an input that declares the given columns.

    Parameters
    ----------
    inp : Input
        Input to copy.
    *columns : str
        Columns to declare.

    Returns
    -------
    Input
        The copy.
    """
    return replace(inp, columns=tuple(columns))


def _per_year(key: str, inp: Input, years=None) -> dict[str, Input]:
    """Return one input per year, with {year} filled in its path.

    Parameters
    ----------
    key : str
        Key prefix; each entry is keyed <key>_<year>.
    inp : Input
        Input whose path contains {year}.
    years : iterable of int or None, optional
        Years; YEARS when None.

    Returns
    -------
    dict of str to Input
        One input per year.
    """
    return {f"{key}_{y}": replace(inp, path=inp.path.format(year=y))
            for y in (YEARS if years is None else years)}


# #####################################################################
# 4  LOADED DEFINITIONS (code, not data; loaded on first use)
# #####################################################################

@functools.cache
def _match_module():
    """Load 07_acs_nfip_match.py once, for its checked in-force wrapper.

    Returns
    -------
    module
        The loaded stage module.
    """
    return core_io.load_sibling("07_acs_nfip_match.py", "_acsnfip_match_for_figures")


@functools.cache
def sq2_threshold_module():
    """Load 10_SQ2_threshold.py once, for its verdict string, alpha and stems.

    Returns
    -------
    module
        The loaded stage module.
    """
    return core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_for_figures")


@functools.cache
def _hls_module():
    """Load sq2_hls.py once, for the accepted-set component rule.

    Returns
    -------
    module
        The loaded module.
    """
    return core_io.load_sibling("sq2_hls.py", "_sq2_hls_for_figures")


def _n_draws(frame: pd.DataFrame) -> int:
    """Return the bootstrap draw count a producer recorded in its table.

    Parameters
    ----------
    frame : pandas.DataFrame
        Table with a bootstrap_draws column (the county block bootstrap of
        09 or 09b).

    Returns
    -------
    int
        Largest recorded draw count.
    """
    return int(pd.to_numeric(frame["bootstrap_draws"], errors="coerce").max())


def _cell_display(cell: tuple[str, str, str]) -> tuple[str, str, str]:
    """Return a threshold cell in glossary words, for titles and axes.

    Parameters
    ----------
    cell : tuple of str
        (outcome, threshold variable, specification); the tuple itself
        stays the selection key.

    Returns
    -------
    tuple of str
        The three parts as labels, or unchanged where labels has none.
    """
    outcome, variable, spec = cell
    return (GL.label(outcome, False) if outcome in GL.LABEL else outcome,
            GL.label(RAW_VARIABLES[variable], False) if variable in RAW_VARIABLES else variable,
            GL.label(f"spec_{spec}") if f"spec_{spec}" in GL.LABEL else spec)


def h3_verdict_insufficient() -> str:
    """Return the INSUFFICIENT verdict string of 10_SQ2_threshold.

    Returns
    -------
    str
        The producer's own string.
    """
    return sq2_threshold_module().H3_VERDICT_INSUFFICIENT


# #####################################################################
# 5  SHARED VOCABULARY
# #####################################################################

#: Every label a vintage tract can carry.
UNMATCHED_VINTAGE_FAMILY: tuple[str, ...] = (
    "vintage", "vintage_rescued", "vintage_requires_allocation",
    "vintage_unrescued")


_SQ2T_OUTCOMES: tuple[str, ...] = ("CER", "CDI", "DII")

# The regime-fit panels draw the FIAR bivariate cell: in a controlled fit the
# fitted values carry the control contribution and would not lie on the drawn
# line. For CDI and DII that is not the thesis primary (the controlled cell in
# the tables); it stays so until the controlled regime fit at control means
# (threshold_h3_control_means.csv) is implemented.
_SQ2T_FIG_CANDIDATE = "FIAR"
_SQ2T_FIG_SPEC = "bivariate"


SQ2T_FIG2_SUMMARY_COLUMNS: tuple[str, ...] = (
    "outcome", "intermediates_stem", "tau_hat", "outcome_h3_verdict",
    "threshold_supported",
    "beta_below_per_0p1pp_fiar", "beta_above_per_0p1pp_fiar",
    "delta_beta_per_0p1pp_fiar",
    "fitted_below_at_tau_pp", "fitted_above_at_tau_pp",
    "estimated_level_discontinuity_pp",
    "beta_above_p_one_sided", "beta_above_supported",
    "slope_p_one_sided", "slope_increase_supported",
    "level_jump_p_one_sided_jumpspec",
    "model_specification", "fiar_definition", "n_tracts",
)


# #####################################################################
# 6  GEOMETRY HELPERS (pure; the caller passes the declared file)
# #####################################################################
_CONUS_LON, _CONUS_LAT = (-125.0, -66.5), (24.0, 49.5)
# AK, HI and the territories: outside every CONUS window.
_NONCONTIG_FIPS: tuple[str, ...] = ("02", "15", "60", "66", "69", "72", "78")


def _albers(lon, lat):
    """Project longitude and latitude with an Albers equal-area conic.

    The projection uses the standard parallels 29.5 and 45.5 degrees, origin
    latitude 23 and central meridian -96, on a unit sphere.

    Parameters
    ----------
    lon : array_like
        Longitudes in degrees.
    lat : array_like
        Latitudes in degrees.

    Returns
    -------
    x : numpy.ndarray
        Projected easting.
    y : numpy.ndarray
        Projected northing.
    """
    lon = np.asarray(lon, float)
    lat = np.asarray(lat, float)
    _p1, _p2, _p0, _l0 = np.radians([29.5, 45.5, 23.0, -96.0])
    _phi = np.radians(lat)
    _lam = np.radians(lon)
    _n = (np.sin(_p1) + np.sin(_p2)) / 2.0
    _C = np.cos(_p1) ** 2 + 2 * _n * np.sin(_p1)
    _rho0 = np.sqrt(_C - 2 * _n * np.sin(_p0)) / _n
    _rho = np.sqrt(np.clip(_C - 2 * _n * np.sin(_phi), 0, None)) / _n
    _theta = _n * (_lam - _l0)
    return _rho * np.sin(_theta), _rho0 - _rho * np.cos(_theta)


def _exterior_rings(geom: dict) -> list:
    """Return the exterior rings of a GeoJSON Polygon or MultiPolygon.

    Parameters
    ----------
    geom : dict
        GeoJSON geometry.

    Returns
    -------
    list
        One coordinate list per exterior ring; empty for other types.
    """
    t, cs = geom["type"], geom["coordinates"]
    if t == "Polygon":
        return [cs[0]]
    if t == "MultiPolygon":
        return [poly[0] for poly in cs]
    return []


def _load_json(path: str) -> dict:
    """Read a JSON file.

    Parameters
    ----------
    path : str
        File to read, UTF-8.

    Returns
    -------
    dict
        The parsed content.
    """
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _read_tract_shapes(shp_path: str):
    """Read the tract rings from a Census tract shapefile.

    Parameters
    ----------
    shp_path : str
        Shapefile path.

    Returns
    -------
    bbox : list of float
        Bounding box of the shapefile.
    shapes : list of tuple
        One (tract GEOID, rings) per record; a ring is a list of (lon, lat)
        points, and only rings of three or more points are kept.
    """
    import shapefile
    sf = shapefile.Reader(shp_path)
    gi = [f[0] for f in sf.fields[1:]].index("GEOID")
    out = []
    for shp, rec in zip(sf.iterShapes(), sf.iterRecords(), strict=True):
        if shp is None or rec is None:
            continue
        pts = shp.points
        parts = list(shp.parts) + [len(pts)]
        rings = [pts[parts[i]:parts[i + 1]] for i in range(len(parts) - 1)]
        out.append((core_geo.geoid(rec[gi], "tract"),
                    [r for r in rings if len(r) >= 3]))
    return sf.bbox, out


# #####################################################################
# 7  DATA FIGURES (group data): method and data figures
# #####################################################################


def draw_attrition_waterfall(inputs: dict, out_path: str) -> None:
    """Draw the tract attrition from policies in force to the analysis sample.

    Twin bars per year show each step, and an inset shows the policies on
    retired 2010 codes (Appendix C).

    Parameters
    ----------
    inputs : dict
        Absolute path of each declared input ("audit", "unmatched").
    out_path : str
        PNG to write.

    Notes
    -----
    A step that removes nothing in any year (the Connecticut renaming, by
    construction) is computed and asserted but not drawn.
    """
    df_aud = pd.read_csv(inputs["audit"])
    df_unm = pd.read_csv(inputs["unmatched"], dtype={"fips11": str})
    df_unm["fips11"] = core_geo.geoids(df_unm["fips11"], "tract")

    att: dict = {}
    for yr in YEARS:
        pr = df_aud[df_aud["year"] == yr].iloc[0]
        u = df_unm[df_unm["year"] == yr]
        n_raw = int(pr["n_tracts_in_force_raw"])
        n_final = int(pr["n_tracts"])
        n_terr = int((u["category"] == "territory").sum())
        n_ct = int((u["category"] == "ct_reorg").sum())
        n_supp = int((u["category"] == "suppressed").sum())
        n_vint = int(u["category"].isin(UNMATCHED_VINTAGE_FAMILY).sum())
        n_resc = int((u["category"] == "vintage_rescued").sum())
        # post-C count, worked backwards: final + everything lost in D and not rescued
        n_post_c = n_final + n_terr + n_ct + n_supp + (n_vint - n_resc)
        att[yr] = dict(n_raw=n_raw, n_post_c=n_post_c, n_c_rem=n_raw - n_post_c,
                       n_terr=n_terr, n_ct=n_ct, n_supp=n_supp, n_vint=n_vint,
                       n_resc=n_resc, n_final=n_final)

    # Inset: policies in the tracts that are vintage orphans in every year.
    vdf = df_unm[df_unm["category"].isin(UNMATCHED_VINTAGE_FAMILY)].copy()
    stable_fips = set.intersection(*(set(vdf[vdf["year"] == y]["fips11"]) for y in YEARS))
    inset_pol = {y: int(vdf[(vdf["year"] == y) & vdf["fips11"].isin(stable_fips)]
                        ["n_policies"].sum()) for y in YEARS}

    steps: list[tuple] = []
    run = {y: att[y]["n_raw"] for y in YEARS}
    steps.append(("Census tracts with\npolicies in force", dict(run), "start"))
    for y in YEARS:
        run[y] -= att[y]["n_c_rem"]
    steps.append((f"< {MIN_POLICIES_PER_TRACT} policies\nin all years", dict(run), "remove"))
    for y in YEARS:
        run[y] -= att[y]["n_terr"]
    steps.append(("Territory\n(no ACS data)", dict(run), "remove"))
    for y in YEARS:
        run[y] -= att[y]["n_ct"]
    if any(att[y]["n_ct"] for y in YEARS):
        steps.append(("Connecticut code\nnot renamed", dict(run), "remove"))
    for y in YEARS:
        run[y] -= att[y]["n_supp"]
    steps.append(("Income\nsuppressed", dict(run), "remove"))
    for y in YEARS:
        run[y] -= att[y]["n_vint"]
    steps.append(("Retired 2010\ncensus-tract code", dict(run), "remove"))
    for y in YEARS:
        run[y] += att[y]["n_resc"]
    steps.append(("+ Income\nreconstructed", dict(run), "add"))
    steps.append(("Analysis\nsample", {y: att[y]["n_final"] for y in YEARS}, "end"))

    # The drawn steps must land on the audit table's final sample exactly.
    for yr in YEARS:
        a = att[yr]
        walk = (a["n_raw"] - a["n_c_rem"] - a["n_terr"] - a["n_ct"] - a["n_supp"]
                - a["n_vint"] + a["n_resc"])
        _assert_drawn("attrition_waterfall", f"{yr} final sample after the drawn steps",
                      walk, a["n_final"], tol=0.0)

    bef = [dict(steps[max(0, i - 1)][1]) for i in range(len(steps))]
    bef[0] = dict(steps[0][1])

    ns = len(steps)
    yspac, bh = 2.0, 0.34
    c_rem, c_add = "#c0392b", "#27ae60"
    c_yr = {y: year_color(y) for y in YEARS}

    fig = plt.figure(figsize=(13, 8))
    ax_wf = fig.add_axes([0.19, 0.06, 0.60, 0.88])
    ax_in = fig.add_axes([0.83, 0.08, 0.14, 0.26])

    ytick_pos, ytick_lab = [], []
    for i, (lbl, aft_d, stype) in enumerate(steps):
        yc = (ns - 1 - i) * yspac
        ytick_pos.append(yc)
        ytick_lab.append(lbl)
        bef_d = bef[i]
        for ji, yr in enumerate(YEARS):
            ybar = yc + (0.5 - ji) * (bh + 0.06)
            b, a, col = bef_d[yr], aft_d[yr], c_yr[yr]
            if stype in ("start", "end"):
                ax_wf.barh(ybar, a, height=bh, color=col, alpha=0.88, zorder=3)
            elif stype == "remove":
                ax_wf.barh(ybar, a, height=bh, color=col, alpha=0.30, zorder=3)
                ax_wf.barh(ybar, b - a, height=bh, color=c_rem, alpha=0.85, left=a, zorder=3)
            elif stype == "add":
                ax_wf.barh(ybar, b, height=bh, color=col, alpha=0.30, zorder=3)
                ax_wf.barh(ybar, a - b, height=bh, color=c_add, alpha=0.85, left=b, zorder=3)

        a0, b0 = aft_d[YEARS[0]], bef[i][YEARS[0]]
        a1, b1 = aft_d[YEARS[1]], bef[i][YEARS[1]]
        if stype == "remove":
            x_right = max(b0, b1) + 900
            ax_wf.text(x_right, yc + 0.19, f"−{b0-a0:,}", ha="left", va="center",
                       fontsize=7, color=c_yr[YEARS[0]])
            ax_wf.text(x_right, yc - 0.19, f"−{b1-a1:,}", ha="left", va="center",
                       fontsize=7, color=c_yr[YEARS[1]])
        elif stype == "add":
            x_right = max(a0, a1) + 900
            ax_wf.text(x_right, yc + 0.19, f"+{a0-b0:,}", ha="left", va="center",
                       fontsize=7, color=c_yr[YEARS[0]])
            ax_wf.text(x_right, yc - 0.19, f"+{a1-b1:,}", ha="left", va="center",
                       fontsize=7, color=c_yr[YEARS[1]])
        elif stype in ("start", "end"):
            ax_wf.text(a0 + 900, yc + 0.19, f"{a0:,}", ha="left", va="center",
                       fontsize=GL.STYLE_ANNOT, color=c_yr[YEARS[0]], fontweight="bold")
            ax_wf.text(a1 + 900, yc - 0.19, f"{a1:,}", ha="left", va="center",
                       fontsize=GL.STYLE_ANNOT, color=c_yr[YEARS[1]], fontweight="bold")

    ax_wf.set_yticks(ytick_pos)
    ax_wf.set_yticklabels(ytick_lab, fontsize=GL.STYLE_TICK)
    ax_wf.set_xlim(0, 84_000)
    ax_wf.set_xlabel("Number of census tracts", fontsize=GL.STYLE_AXIS_LABEL)
    ax_wf.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{int(v/1000)}k"))
    ax_wf.spines[["top", "right"]].set_visible(False)
    ax_wf.tick_params(axis="y", length=0)
    ax_wf.axvline(0, color="black", lw=0.7)
    ax_wf.grid(axis="x", lw=0.4, alpha=0.35, color="gray")
    ax_wf.legend(handles=[
        mpatches.Patch(color=c_yr[YEARS[0]], alpha=0.88, label=str(YEARS[0])),
        mpatches.Patch(color=c_yr[YEARS[1]], alpha=0.88, label=str(YEARS[1])),
        mpatches.Patch(color=c_rem, alpha=0.85, label="Removed at this step"),
        mpatches.Patch(color=c_add, alpha=0.85, label="Income reconstructed"),
    ], loc="lower right", fontsize=8.5, frameon=True, framealpha=0.9, edgecolor="lightgray")

    iy = [0, 1]
    ib = [inset_pol[y] / 1_000 for y in YEARS]
    ic = [c_yr[y] for y in YEARS]
    ax_in.bar(iy, ib, color=ic, alpha=0.85, width=0.55, zorder=3)
    ax_in.set_xticks(iy)
    ax_in.set_xticklabels([str(y) for y in YEARS], fontsize=7.5)
    ax_in.set_ylabel("Policies (thousands)", fontsize=7)
    ax_in.set_title("Policies in force on\nretired 2010 codes\n"
                    f"({len(stable_fips):,} census tracts\nin both years)",
                    fontsize=7, loc="left")
    ax_in.spines[["top", "right"]].set_visible(False)
    ax_in.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.0f}k"))
    ax_in.tick_params(labelsize=7)
    ax_in.grid(axis="y", lw=0.4, alpha=0.35)
    for bi, (yv, col) in enumerate(zip(ib, ic, strict=False)):
        ax_in.text(bi, yv + max(ib) * 0.03, f"{yv:.0f}k", ha="center", va="bottom",
                   fontsize=7.5, color=col, fontweight="bold")
    ax_in.set_ylim(0, max(ib) * 1.20)
    _caption_note("Census tracts with policies in force: "
                  + "; ".join(f"{y}: {att[y]['n_raw']:,} -> {att[y]['n_final']:,}" for y in YEARS)
                  + f". Inset: policies in force on the {len(stable_fips):,} retired codes "
                  + "present in both years, "
                  + " -> ".join(f"{inset_pol[y]:,}" for y in YEARS) + ".")
    _save(fig, out_path)


def draw_nfip_sample_flow(inputs: dict, out_path: str) -> None:
    """Draw the NFIP sample construction as a flow diagram (Appendix A).

    The diagram runs from the raw extract through stage 00's two
    pre-filters and stage 03's 26 quality filters to the analysis file and
    stage 07's year-end snapshots, with the records each step removes.

    Parameters
    ----------
    inputs : dict
        Absolute path of each declared input ("raw", "prefiltered",
        "analysis", "audit").
    out_path : str
        PNG to write.

    Raises
    ------
    AssertionError
        If the row counts do not shrink from step to step.

    Notes
    -----
    Every count is read from its artefact (row counts from the parquet
    footers, the snapshots from 09's audit table); the figure states no
    number of its own.
    """
    import pyarrow.parquet as pq

    def shape(path: str) -> tuple[int, int]:
        meta = pq.ParquetFile(path).metadata
        return meta.num_rows, meta.num_columns

    n_raw, k_raw = shape(inputs["raw"])
    n_pre, k_pre = shape(inputs["prefiltered"])
    n_ana, _ = shape(inputs["analysis"])
    if not n_raw > n_pre > n_ana > 0:
        raise AssertionError(f"nfip_sample_flow: counts do not shrink step by step "
                             f"({n_raw:,} -> {n_pre:,} -> {n_ana:,}).")
    audit = pd.read_csv(inputs["audit"]).set_index("year")
    y0, y1 = min(YEARS), max(YEARS)
    navy, grey, red = "#1f4e79", "#6b6b6b", "#c0392b"

    fig, ax = plt.subplots(figsize=(6.3, 8.6))
    ax.set_xlim(0, 100)
    ax.set_ylim(8, 140)
    ax.axis("off")

    def box(x, y, w, h, head, body, edge=navy, face="white", dashed=False, align="center"):
        ax.add_patch(mpatches.FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0,rounding_size=1.6", lw=1.3, ec=edge,
            fc=face, ls=(0, (4, 2)) if dashed else "-"))
        tx = x + w / 2 if align == "center" else x + 2.5
        if head:
            ax.text(tx, y + h - 2.6, head, ha=align, va="top", fontsize=9.3,
                    fontweight="bold", color=edge)
        ax.text(tx, y + h - (7.4 if head else 2.6), body, ha=align, va="top",
                fontsize=8.5, color="#1a1a1a", linespacing=1.4)

    def arrow(p0, p1, color=navy, dashed=False):
        ax.add_patch(mpatches.FancyArrowPatch(
            p0, p1, arrowstyle="-|>", mutation_scale=11, lw=1.3, color=color,
            ls=(0, (4, 2)) if dashed else "-", shrinkA=0, shrinkB=0))

    def step(x, y, text):
        ax.text(x, y, text, ha="left", va="center", fontsize=8.4, color=navy,
                style="italic", linespacing=1.3)

    cx = 29
    box(4, 121, 50, 16, "Raw extract",
        f"OpenFEMA NFIP Redacted Policies v2\n{n_raw:,} policy terms, {k_raw} fields")
    arrow((cx, 121), (cx, 101))
    step(cx + 2, 115.5, "Stage 00:\npre-filters")
    arrow((cx, 107), (60, 107), color=red)
    box(60, 98, 38, 20, None,
        f"\u2212 {n_raw - n_pre:,} terms:\nother occupancy types,\nlegacy mobile homes,\n"
        f"terms outside {y0}\u2013{y1}", edge=red, face="#fbeeec", align="left")
    box(4, 81, 50, 20, "Pre-filtered file",
        f"{n_pre:,} policy terms, {k_pre} fields;\noccupancy types 1 and 11,\n"
        f"in force at some time in {y0} or {y1}")
    box(60, 76, 38, 18, "Stages 01 and 02",
        "quality checks of all fields;\nno record removed", edge=grey, dashed=True)
    arrow((64, 76), (51.5, 72.5), color=grey, dashed=True)
    arrow((cx, 81), (cx, 59))
    step(cx + 2, 75, "Stage 03:\n26 quality filters")
    arrow((cx, 65), (60, 65), color=red)
    box(60, 59, 38, 12, None, f"\u2212 {n_pre - n_ana:,} terms:\nquality filters 1\u201326",
        edge=red, face="#fbeeec", align="left")
    box(4, 45, 50, 14, "Analysis file", f"{n_ana:,} policy terms")
    step(54, 41, "Stage 07: policies in force\non 31 December")
    for x, yr in zip((2, 48), (y0, y1), strict=True):
        arrow((cx, 45), (x + 19, 28))
        row = audit.loc[yr]
        box(x, 11, 38, 17, f"31 December {yr}",
            f"{int(row['n_policies_in_force_raw']):,} policies\n"
            f"{int(row['n_tracts_in_force_raw']):,} census tracts", edge=year_color(yr))

    _caption_note(f"Raw extract {n_raw:,} terms ({k_raw} fields); pre-filtered {n_pre:,} "
                  f"({k_pre} fields); analysis file {n_ana:,}; policies in force on 31 "
                  f"December {y0}: {int(audit.loc[y0, 'n_policies_in_force_raw']):,} in "
                  f"{int(audit.loc[y0, 'n_tracts_in_force_raw']):,} tracts; {y1}: "
                  f"{int(audit.loc[y1, 'n_policies_in_force_raw']):,} in "
                  f"{int(audit.loc[y1, 'n_tracts_in_force_raw']):,} tracts. Tracts are "
                  f"distinct codes before the ACS match.")
    _save(fig, out_path)


# #####################################################################
# 8  SQ1 FIGURES (group sq1): the static affordability burden
# #####################################################################

# The FEMA National Risk Index release named in two subtitles. A dataset
# vintage, not a result: no number in those figures is computed from NRI.
_NRI_VINTAGE = "v1.20.0"


def draw_income_vs_fiar(inputs: dict, out_path: str, *, fiar_col: str, color: str,
                        pin_origin: bool, panel_title_size: "float | None",
                        legend_size: float, ylabel: str, title: str) -> None:
    """Draw tract median income against FIAR, one panel per year.

    Each panel shows an OLS line with Pearson r and p.

    Parameters
    ----------
    inputs : dict
        Absolute path of each declared input ("fiar_<year>" per year).
    out_path : str
        PNG to write.
    fiar_col : str
        FIAR column to plot.
    color : str
        Scatter colour.
    pin_origin : bool
        Start both axes at 0.
    panel_title_size : float or None
        Panel title size; the rcParams default when None.
    legend_size : float
        Legend font size.
    ylabel : str
        Y-axis label.
    title : str
        Figure title.
    """
    fig, axes = plt.subplots(1, len(YEARS), figsize=(6 * len(YEARS), 6), sharey=True)
    if len(YEARS) == 1:
        axes = [axes]

    for ax, year in zip(axes, YEARS, strict=False):
        fiar = pd.read_parquet(inputs[f"fiar_{year}"],
                               columns=["fips11", "median_hh_income", fiar_col])
        fiar = fiar.dropna(subset=["median_hh_income", fiar_col])
        fiar = fiar[(fiar["median_hh_income"] > 0) & (fiar[fiar_col] > 0)]
        x = fiar["median_hh_income"].to_numpy(dtype=float) / 1_000
        y = fiar[fiar_col].to_numpy(dtype=float) * 100

        r, p = stats.pearsonr(x, y)
        ax.scatter(x, y, alpha=0.06, s=3, rasterized=True, color=color)
        m, b = np.polyfit(x, y, 1)
        x_range = np.linspace(x.min(), x.max(), 200)
        p_label = "p<0.001" if p < 0.001 else f"p={p:.3f}"
        ax.plot(x_range, m * x_range + b, color="red", linewidth=1.5,
                label=f"OLS  r = {r:.2f}, {p_label}")

        ax.set_xlabel(f"{GL.label('income', False)} ({GL.USD_THOUSAND})")
        title_kw = {} if panel_title_size is None else {"fontsize": panel_title_size}
        ax.set_title(f"ACS {year}  —  n = {len(fiar):,} tracts", **title_kw)
        ax.legend(loc="upper right", fontsize=legend_size)
        ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.0f}"))
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.1f}%"))
        if pin_origin:
            # Both data sets start just above zero, so without this neither
            # origin gets a tick on a figure about burden falling with income.
            ax.set_xlim(left=0.0)
            ax.set_ylim(bottom=0.0)

    axes[0].set_ylabel(ylabel)
    fig.suptitle(title, y=1.02)
    fig.tight_layout()
    _save(fig, out_path)


def draw_income_vs_fiar_by_contents(inputs: dict, out_path: str, *, fiar_col: str,
                                    ylabel: str, title: str) -> None:
    """Draw income against FIAR, split by contents coverage.

    As `draw_income_vs_fiar`, with building-only tracts and tracts with any
    contents coverage drawn apart, each with its own OLS line.

    Parameters
    ----------
    inputs : dict
        Absolute path of each declared input ("fiar_<year>" per year).
    out_path : str
        PNG to write.
    fiar_col : str
        FIAR column to plot.
    ylabel : str
        Y-axis label.
    title : str
        Figure title.
    """
    palette = {
        "has_contents": (f"{GL.label('contents', False)} > 0", "#e07b39", 0.05),
        "no_contents":  (f"{GL.label('contents', False)} = 0", "steelblue", 0.45),
    }
    fig, axes = plt.subplots(1, len(YEARS), figsize=(7 * len(YEARS), 6), sharey=True)
    if len(YEARS) == 1:
        axes = [axes]

    for ax, year in zip(axes, YEARS, strict=False):
        fiar = pd.read_parquet(inputs[f"fiar_{year}"],
                               columns=["fips11", "median_hh_income", fiar_col,
                                        "share_with_contents"])
        fiar = fiar.dropna(subset=["median_hh_income", fiar_col, "share_with_contents"])
        fiar = fiar[(fiar["median_hh_income"] > 0) & (fiar[fiar_col] > 0)]
        subsets = {"has_contents": fiar[fiar["share_with_contents"] > 0],
                   "no_contents":  fiar[fiar["share_with_contents"] == 0]}

        for key, (label, color, alpha) in palette.items():
            sub = subsets[key]
            if len(sub) < 2:
                continue
            x = sub["median_hh_income"].to_numpy(dtype=float) / 1_000
            y = sub[fiar_col].to_numpy(dtype=float) * 100
            r, p = stats.pearsonr(x, y)
            p_label = "p<0.001" if p < 0.001 else f"p={p:.3f}"
            ax.scatter(x, y, alpha=alpha, s=3, rasterized=True, color=color)
            m, b = np.polyfit(x, y, 1)
            x_range = np.linspace(x.min(), x.max(), 200)
            ax.plot(x_range, m * x_range + b, color=color, linewidth=1.8,
                    label=f"{label}  (n={len(sub):,}, r={r:.2f}, {p_label})")

        ax.set_xlabel(f"{GL.label('income', False)} ({GL.USD_THOUSAND})")
        ax.set_title(f"NFIP/ACS {year}  —  n = {len(fiar):,} tracts")
        ax.legend(loc="upper right", fontsize=8.5, framealpha=0.85)
        ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.0f}"))
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.1f}%"))

    axes[0].set_ylabel(ylabel)
    fig.suptitle(title + "\n(B19013 × NFIP, one dot = one Census tract  |  "
                 f"FEMA NRI: {_NRI_VINTAGE})", y=1.02)
    fig.tight_layout()
    _save(fig, out_path)


ACS_SPAN_YEARS: int = 5


#: The FIAR bands of h1_fiar_policies_by_band, in % of household income: bands
#: H1_BAND_WIDTH_PCT wide from 0 up to H1_BAND_TOP_PCT, everything above in one
#: open band. Each band includes its lower edge.
H1_BAND_WIDTH_PCT: float = 0.5
H1_BAND_TOP_PCT: float = 5.0


def h1_policy_bands(fiar_pct: np.ndarray, n_policies: np.ndarray) -> pd.DataFrame:
    """Count in-force policies and tracts per FIAR band.

    Every policy carries its tract's ratio.

    Parameters
    ----------
    fiar_pct : numpy.ndarray
        Each tract's FIAR_median in % of income.
    n_policies : numpy.ndarray
        Each tract's in-force policy count.

    Returns
    -------
    pandas.DataFrame
        One row per band, lowest first: label, policies, tracts and share
        (of all policies, in %).

    Raises
    ------
    ValueError
        If a tract FIAR lies below 0 %.
    """
    inner = np.arange(0.0, H1_BAND_TOP_PCT + H1_BAND_WIDTH_PCT / 2, H1_BAND_WIDTH_PCT)
    edges = np.append(inner, np.inf)
    band = pd.cut(fiar_pct, edges, right=False, labels=False)
    if np.isnan(band).any():
        raise ValueError("a tract FIAR lies below 0 % and falls into no band")
    labels = [f"{lo:.1f}–{hi:.1f}" for lo, hi in zip(inner[:-1], inner[1:], strict=True)]
    labels.append(f"≥ {inner[-1]:.1f}")
    out = pd.DataFrame({"band": band.astype(int), "policies": n_policies, "tracts": 1})
    out = (out.groupby("band")[["policies", "tracts"]].sum()
              .reindex(range(len(labels)), fill_value=0))
    out.insert(0, "label", labels)
    out["share"] = 100 * out["policies"] / out["policies"].sum()
    return out.reset_index(drop=True)


def draw_h1_policies_by_band(inputs: dict, out_path: str) -> None:
    """Draw the in-force policies of the headline year per FIAR_median band.

    Each policy sits at its tract's ratio, and each bar shows its share of
    all policies. The totals are checked against 09's sample audit.

    Parameters
    ----------
    inputs : dict
        Absolute path of each declared input ("fiar_max", "audit").
    out_path : str
        PNG to write.
    """
    yr = max(YEARS)
    df = pd.read_parquet(inputs["fiar_max"], columns=["FIAR_median", "n_policies"])
    mask = df["FIAR_median"].notna() & df["n_policies"].gt(0)
    bands = h1_policy_bands(df.loc[mask, "FIAR_median"].to_numpy(dtype=float) * 100,
                            df.loc[mask, "n_policies"].to_numpy(dtype=float))
    audit = pd.read_csv(inputs["audit"]).set_index("year").loc[yr]
    for label, drawn, audit_col in (
            ("policies in the sample", bands["policies"].sum(), "n_policies"),
            ("tracts in the sample", bands["tracts"].sum(), "n_tracts")):
        _assert_drawn("h1_fiar_policies_by_band", label, float(drawn),
                      float(audit[audit_col]), tol=0.5)

    bar_col = "#1f4e79"
    fiar_name = f"Flood Insurance Affordability Ratio ({GL.abbr('FIAR')}"
    fig, ax = plt.subplots(figsize=(10, 4.6))
    x = np.arange(len(bands))
    heights = bands["policies"].to_numpy() / 1e3
    ax.bar(x, heights, width=0.8, color=bar_col, zorder=3)
    for xi, height, share in zip(x, heights, bands["share"], strict=True):
        ax.annotate(f"{share:.1f}%", (xi, height), textcoords="offset points",
                    xytext=(0, 4), ha="center", fontsize=GL.STYLE_ANNOT, color=bar_col,
                    fontweight="bold")
    ax.set_xticks(x, bands["label"])
    ax.set_xlabel(f"{fiar_name}, {GL.UNIT['FIAR']})", fontsize=GL.STYLE_AXIS_LABEL)
    ax.set_ylabel("NFIP policies in force (thousands)", fontsize=GL.STYLE_AXIS_LABEL)
    ax.set_ylim(0, heights.max() * 1.12)
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.tick_params(labelsize=GL.STYLE_TICK)
    ax.grid(axis="y", alpha=0.3, zorder=0)
    ax.grid(axis="x", visible=False)
    _caption_note(f"NFIP policies by census-tract median {fiar_name}), {yr}")
    note = (f"Bars: this thesis, NFIP single-family policies in force at 31 December {yr}, "
            f"each placed at the census-tract median {GL.abbr('FIAR')} of its tract (tract "
            f"median premium / tract median household income); "
            f"{int(audit['n_tracts']):,} tracts, {int(audit['n_policies']):,} policies. "
            f"Bands include their lower edge; the last band is open. Labels: share of all "
            f"policies.")
    _caption_note(note)
    fig.tight_layout()
    _save(fig, out_path, tight=False)
    print("  " + "  ".join(f"{r.label}: {int(r.policies):,} ({r.share:.1f}%)"
                           for r in bands.itertuples()))


def draw_benchmark_timeline(inputs: dict, out_path: str) -> None:
    """Draw the H1 benchmark comparison with the 2020 snapshot added.

    CBO's published 2016 value is a fixed point and a dashed line; this
    thesis's equal-tract median FIAR for 2020 (09f) and 2024 (09) is drawn
    with its county-block CI on the same axis. The layout follows 15's
    long-run figures.

    Parameters
    ----------
    inputs : dict
        Absolute path of each declared input ("bench_2020", "bench_2024",
        one CBO row each).
    out_path : str
        PNG to write.
    """
    line_col, bench_col = "#1f4e79", "#d35400"
    rows = []
    for key in ("bench_2020", "bench_2024"):
        bc = pd.read_csv(inputs[key])
        rows.append(bc[bc["benchmark_id"] == "CBO"].iloc[0])
    bm = 100 * float(rows[0]["benchmark_value"])
    _assert_drawn("fiar_benchmark_2016_2020_2024", "benchmark (%)",
                  100 * float(rows[1]["benchmark_value"]), bm, tol=1e-12)
    years = [int(r["year"]) for r in rows]
    labels = ["2016\nCBO (2017)", f"{years[0]}\nthis thesis", f"{years[1]}\nthis thesis"]
    y = [2.0, 1.0, 0.0]
    fiar_name = f"Flood Insurance Affordability Ratio ({GL.abbr('FIAR')}"

    fig, ax = plt.subplots(figsize=(10, 4.6))
    ax.axvline(bm, color="#666666", lw=1.0, ls="--", zorder=1)
    ax.plot([bm], [y[0]], marker="D", ms=8, color=bench_col, zorder=4)
    ax.annotate(f"{bm:.2f}%", (bm, y[0]), textcoords="offset points", xytext=(0, 10),
                ha="center", fontsize=GL.STYLE_ANNOT, color=bench_col, fontweight="bold")
    for yi, r in zip(y[1:], rows, strict=True):
        e, lo, hi = (100 * float(r[c]) for c in ("estimate", "ci_low", "ci_high"))
        _assert_drawn("fiar_benchmark_2016_2020_2024", "difference (pp)", e - bm,
                      float(r["difference_percentage_points"]), tol=0.005)
        ax.plot([lo, hi], [yi, yi], color=line_col, lw=2.4, solid_capstyle="butt", zorder=3)
        ax.plot([e], [yi], marker="o", ms=7, color=line_col, zorder=4)
        ax.annotate(f"{e:.2f}%", (e, yi), textcoords="offset points", xytext=(0, 10),
                    ha="center", fontsize=GL.STYLE_ANNOT, color=line_col, fontweight="bold")
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=GL.STYLE_TICK)
    ax.set_ylim(-0.6, 2.6)
    x_hi = max(100 * float(r["ci_high"]) for r in rows)
    ax.set_xlim(bm - 0.08, x_hi + 0.08)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.2f}"))
    ax.set_xlabel(f"{fiar_name}, {GL.UNIT['FIAR']})", fontsize=GL.STYLE_AXIS_LABEL)
    ax.tick_params(labelsize=GL.STYLE_TICK)
    ax.grid(axis="x", alpha=0.3)
    ax.grid(axis="y", visible=False)
    _caption_note(f"Census-tract median {fiar_name}), 2016, {years[0]} and {years[1]}")
    note = (f"Points: this thesis, equal-weighted census-tract median with 95 % county block "
            f"bootstrap interval ({_n_draws(rows[1].to_frame().T):,} draws); {years[0]}: "
            f"{int(rows[0]['n_tracts']):,} tracts, last year-end before Risk Rating 2.0; "
            f"{years[1]}: {int(rows[1]['n_tracts']):,} tracts, every policy rated under Risk "
            f"Rating 2.0. Diamond and dashed line: CBO (2017), published value for 2016, "
            f"built with a different denominator, snapshot date and policy floor; no "
            f"reported uncertainty.")
    _caption_note(note)
    fig.tight_layout()
    _save(fig, out_path, tight=False)


def draw_benchmark_2020_vs_2024(inputs: dict, out_path: str) -> None:
    """Draw the equal-tract ECDFs of FIAR_median for 2020 and 2024.

    Year-end 2020 (09f, before the reform) and 2024 (09) are compared on
    the preregistered statistic. The figure is a level benchmark, so no
    difference is drawn or printed.

    Parameters
    ----------
    inputs : dict
        Absolute path of each declared input ("fiar_2020", "fiar_2024",
        "comparison", "bench_2020", "bench_2024", "attrition").
    out_path : str
        PNG to write.

    Notes
    -----
    The P50 of each year and its 95 % interval come from 09f's table 05
    and are not recomputed; the drawn ECDF must cross 50 % within 0.005 pp
    of them.
    """
    figure = "fiar_benchmark_2020_vs_2024"
    yr0, yr1 = 2020, max(YEARS)
    comp = pd.read_csv(inputs["comparison"])
    row = comp[(comp["fiar_definition"] == "FIAR_median")
               & (comp["weighting"] == "equal_tract") & (comp["statistic"] == "P50")].iloc[0]
    p50 = {y: tuple(100 * float(row[f"{k}_{y}"]) for k in ("estimate", "ci_low", "ci_high"))
           for y in (yr0, yr1)}
    n_tracts = {y: int(row[f"n_tracts_{y}"]) for y in (yr0, yr1)}

    def benchmark(key: str) -> float:
        b = pd.read_csv(inputs[key]).set_index("benchmark_id")
        return 100 * float(b.loc["CBO", "benchmark_value"])

    cbo = benchmark("bench_2020")
    _assert_drawn(figure, "CBO 2017 benchmark (%)", cbo, benchmark("bench_2024"), tol=1e-9)
    att = pd.read_csv(inputs["attrition"])
    n_alloc = int(att.loc[(att["section"] == "match outcome")
                          & (att["description"] == "vintage_requires_allocation"),
                          "tracts"].iloc[0])

    ecdf: dict[int, tuple[np.ndarray, np.ndarray]] = {}
    for y, key in ((yr0, "fiar_2020"), (yr1, "fiar_2024")):
        v = pd.read_parquet(inputs[key], columns=["FIAR_median"])["FIAR_median"]
        v = np.sort(v[np.isfinite(v)].to_numpy(dtype=float)) * 100
        n = len(v)
        ecdf[y] = (v, np.arange(1, n + 1) / n * 100)
        _assert_drawn(figure, f"{y} ECDF median (%)", float(v[int(np.ceil(0.5 * n)) - 1]),
                      p50[y][0], tol=0.005)

    # Height as the figure appears in Appendix D (title and note in the caption).
    fig, ax = plt.subplots(figsize=(8.5, 4.1))
    ax.axhline(50, color="gray", ls="--", lw=0.75, alpha=0.55, zorder=1)
    ax.axvline(cbo, color="#555555", lw=1.4, ls="-", zorder=2,
               label=f"CBO 2017 benchmark ({cbo:.2f} %)")
    # The median and its interval are named in the legend, not in labels on the
    # plot: the two points lie 0.13 pp apart between the curves, where no label
    # with a leader fits without crossing the other year's curve.
    for y in (yr0, yr1):
        x, c = ecdf[y]
        est, lo, hi = p50[y]
        col = year_color(y)
        ax.step(x, c, where="post", color=col, lw=2.0, zorder=3,
                label=f"{y} ({n_tracts[y]:,} tracts): median {est:.2f} % [{lo:.2f}, {hi:.2f}]")
        # The interval crosses its own curve, in the same colour: a white
        # interval drawn first, wider, is the halo that keeps it visible as a bar.
        # The marker is smaller than the interval, whose bar ends in short caps.
        for ecol, lw, cap, z in (("white", 5.0, 6.5, 5.5), (col, 2.2, 5.5, 6)):
            ax.errorbar([est], [50], xerr=[[est - lo], [hi - est]], fmt="none", ecolor=ecol,
                        elinewidth=lw, capsize=cap, capthick=lw - 0.4, zorder=z)
        ax.plot([est], [50], "o", ms=3.2, color=col, mec="white", mew=0.5, zorder=6.5)

    ax.set_xlim(0.0, 5.5)
    ax.set_ylim(0, 100)
    ax.set_xlabel(GL.label("FIAR_axis"), fontsize=GL.STYLE_AXIS_LABEL)
    ax.set_ylabel(f"Share of tracts below the {GL.abbr('FIAR')} value ({GL.PCT})",
                  fontsize=GL.STYLE_AXIS_LABEL)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.xaxis.set_major_locator(mticker.MultipleLocator(1.0))
    ax.xaxis.set_minor_locator(mticker.MultipleLocator(0.5))
    ax.tick_params(axis="x", labelsize=GL.STYLE_TICK, which="both")
    ax.tick_params(axis="y", labelsize=GL.STYLE_TICK)
    ax.legend(fontsize=GL.STYLE_LEGEND, framealpha=0.88, edgecolor="none", loc="lower right")
    ax.spines[["top", "right"]].set_visible(False)
    foot = (f"Census tracts with at least 10 owner single-family policies in force on "
            f"31 December, each counted once; {GL.abbr('FIAR')} = tract median premium / ACS "
            f"5-year median household income of the same vintage. Points and bars: median "
            f"with 95 % county-block bootstrap interval. {yr0}: {n_alloc:,} tracts needing a "
            f"2010-to-{yr0} allocation excluded (table 04).")
    _caption_note(foot)
    _caption_note(f"Equal-tract {GL.label('FIAR', False)} distribution, "
                  f"year-end {yr0} (pre-reform) and {yr1}")
    fig.tight_layout()
    _save(fig, out_path)
    print(f"  P50 {yr0} {p50[yr0][0]:.4f} %  P50 {yr1} {p50[yr1][0]:.4f} %  "
          f"(table 05; ECDF medians within 0.005 pp)")


# #####################################################################
# 9  SQ2 HELPER: TRACT UNITS
# #####################################################################

def _units_merged(units_path: str, geo_keys) -> int:
    """Count the merged tract units among the given unit ids.

    Parameters
    ----------
    units_path : str
        Unit map of 07b, with unit_id and is_merged.
    geo_keys : iterable of str
        07b unit ids.

    Returns
    -------
    int
        Number of merged units; an id missing from the map counts as not
        merged.
    """
    u = (pd.read_parquet(units_path, columns=["unit_id", "is_merged"])
         .drop_duplicates("unit_id").set_index("unit_id")["is_merged"])
    return int(pd.Series(list(geo_keys), dtype=str).map(u).fillna(False).astype(bool).sum())


# #####################################################################
# 10a  SQ2 FIGURES: H2 CONTEXT (h2_)
# #####################################################################

#: Section 4.3, H2 context: the snapshot years shown. All three are read from
#: the 2024->2025 pass tree's analysis file, the one file that holds the 2025
#: snapshot; its 2023 and 2024 counts equal the primary file's.
H2_CONTEXT_YEARS: tuple[int, ...] = (2023, 2024, 2025)

#: One colour per quantity, not per year, the same in figures A and B. Each
#: quantity takes the colour of the H2 margin it underlies: policies -> CER,
#: coverage -> CDI, deductible -> DII.
H2_QUANTITY_COLORS: dict[str, str] = {"policies": MARGIN_COLORS["CER"],
                                      "coverage": MARGIN_COLORS["CDI"],
                                      "deductible": MARGIN_COLORS["DII"]}


def _h2_universe_totals(nfip_path: str, years: tuple[int, ...]) -> pd.DataFrame:
    """Total the policies, coverage and deductible in force at each year-end.

    Parameters
    ----------
    nfip_path : str
        Analysis file whose every policy enters the totals.
    years : tuple of int
        Years whose 31 December snapshot is counted.

    Returns
    -------
    pandas.DataFrame
        One row per year with policies, coverage (total),
        coverage_per_policy and building_deductible_per_policy.

    Raises
    ------
    ValueError
        If no policy is in force at a year-end.

    Notes
    -----
    Coverage is building plus contents, the CDI coverage of Section 3.3.2.
    The building deductible is the DII deductible, mapped through
    nfip_universes.DEDUCTIBLE_USD; an unmapped code drops out of the mean,
    as in sq2_core.
    """
    nfip_sql = nfip_path.replace("\\", "/")
    coverage = "totalBuildingInsuranceCoverage + COALESCE(totalContentsInsuranceCoverage, 0)"
    deductible = ("CASE " + " ".join(f"WHEN buildingDeductibleCode = '{code}' THEN {usd}"
                                     for code, usd in nfip_universes.DEDUCTIBLE_USD.items())
                  + " ELSE NULL END")
    con = duckdb.connect()
    rows = []
    for year in years:
        n, total, mean_cov, mean_ded = con.execute(f"""
            SELECT COUNT(*), SUM({coverage}), AVG({coverage}), AVG({deductible})
            FROM read_parquet('{nfip_sql}')
            WHERE {_match_module().in_force_sql_checked(year)}
        """).fetchone()
        if not n:
            raise ValueError(f"no policy in force at 31 December {year} in {nfip_path}")
        rows.append({"year": year, "policies": int(n), "coverage": float(total),
                     "coverage_per_policy": float(mean_cov),
                     "building_deductible_per_policy": float(mean_ded)})
    con.close()
    return pd.DataFrame(rows)


def _draw_h2_bars(tot: pd.DataFrame, panels: tuple, title: str, note: str,
                  out_path: str) -> None:
    """Draw one bar panel per quantity, with the years as bars.

    Parameters
    ----------
    tot : pandas.DataFrame
        Year totals from `_h2_universe_totals`.
    panels : tuple
        One (column, scale, y label, value format, colour) per panel.
    title : str
        Caption title, printed, not drawn.
    note : str
        Caption note, printed, not drawn.
    out_path : str
        PNG to write.
    """
    fig, axes = plt.subplots(1, len(panels), figsize=(10, 4.6))
    x = np.arange(len(tot))
    for ax, (col, scale, ylabel, fmt, colour) in zip(np.atleast_1d(axes), panels,
                                                     strict=True):
        v = (tot[col] / scale).to_numpy()
        ax.bar(x, v, width=0.6, color=colour, zorder=3)
        for xi, vi in zip(x, v, strict=True):
            ax.annotate(fmt.format(vi), (xi, vi), textcoords="offset points", xytext=(0, 3),
                        ha="center", va="bottom", fontsize=GL.STYLE_ANNOT, fontweight="bold")
        ax.set_xticks(x)
        ax.set_xticklabels([str(y) for y in tot["year"]], fontsize=GL.STYLE_TICK)
        ax.set_ylim(0, 1.12 * v.max())
        ax.set_ylabel(ylabel, fontsize=GL.STYLE_AXIS_LABEL)
        ax.tick_params(labelsize=GL.STYLE_TICK)
        ax.grid(axis="y", alpha=0.3, zorder=0)
        ax.grid(axis="x", visible=False)
    _caption_note(title)
    _caption_note(note)
    fig.tight_layout()
    _save(fig, out_path, tight=False)


_H2_PERIOD = f"{H2_CONTEXT_YEARS[0]}\u2013{H2_CONTEXT_YEARS[-1]}"
_H2_UNIVERSE_NOTE = ("Owner-occupied single-family primary residences (Section 3.2.1) in "
                     "force at 31 December of each year (Section 3.2.2); coverage is building "
                     "plus contents coverage. All policies of the analysis universe, not the "
                     "H2 samples.")


def draw_h2_universe_totals(inputs: dict, out_path: str) -> None:
    """Draw H2 context figure A: policies in force and total coverage.

    The bars cover every policy of the analysis universe at the three
    year-ends, not the H2 samples.

    Parameters
    ----------
    inputs : dict
        Absolute path of each declared input ("nfip").
    out_path : str
        PNG to write.
    """
    _draw_h2_bars(_h2_universe_totals(inputs["nfip"], H2_CONTEXT_YEARS),
                  (("policies", 1e6, "Policies in force (millions)", "{:.2f}",
                    H2_QUANTITY_COLORS["policies"]),
                   ("coverage", 1e9, f"Total coverage ({GL.USD_BILLION})", "{:,.0f}",
                    H2_QUANTITY_COLORS["coverage"])),
                  f"NFIP policies in force and total coverage, {_H2_PERIOD}",
                  _H2_UNIVERSE_NOTE, out_path)


def draw_h2_per_policy(inputs: dict, out_path: str) -> None:
    """Draw H2 context figure B: mean coverage and deductible per policy.

    The bars cover every policy of the analysis universe at the three
    year-ends, not the H2 samples; they are the means behind CDI and DII
    (Section 3.3.2).

    Parameters
    ----------
    inputs : dict
        Absolute path of each declared input ("nfip").
    out_path : str
        PNG to write.
    """
    _draw_h2_bars(_h2_universe_totals(inputs["nfip"], H2_CONTEXT_YEARS),
                  (("coverage_per_policy", 1e3,
                    f"Mean coverage per policy ({GL.USD_THOUSAND})", "{:,.1f}",
                    H2_QUANTITY_COLORS["coverage"]),
                   ("building_deductible_per_policy", 1.0,
                    f"Mean building deductible per policy ({GL.USD})", "{:,.0f}",
                    H2_QUANTITY_COLORS["deductible"])),
                  f"Coverage and building deductible per NFIP policy, {_H2_PERIOD}",
                  _H2_UNIVERSE_NOTE + " The building deductible is mapped from FEMA's "
                  "deductible codes (Section 3.3.2).", out_path)


# #####################################################################
# 10  SQ2 FIGURES: THE H3 THRESHOLD (sq2t_)
# #####################################################################
# FIAR on the x-axis in percent of household income, outcomes in percentage
# points; a slope printed per 0.1 pp of FIAR comes from the summary's
# *_per_0p1pp_fiar columns.

def _sq2t_stem(outcome: str) -> str:
    """Return the stem of the drawn cell, from the producer's own naming.

    Parameters
    ----------
    outcome : str
        "CER", "CDI" or "DII".

    Returns
    -------
    str
        The intermediates_stem of the FIAR bivariate cell, asked of 10.
    """
    return sq2_threshold_module().intermediates_stem(outcome, _SQ2T_FIG_CANDIDATE,
                                                     _SQ2T_FIG_SPEC)


def _check_cell_file(path: str, expected_name: str) -> None:
    """Stop when a declared intermediates file is not the drawn cell's.

    Parameters
    ----------
    path : str
        Declared file.
    expected_name : str
        File name of the drawn cell.

    Raises
    ------
    ValueError
        If the base name of `path` differs from `expected_name`.
    """
    if os.path.basename(path) != expected_name:
        raise ValueError(f"declared input {os.path.basename(path)} is not the drawn "
                         f"cell's file {expected_name}")


def h3_estimate_is_drawable(row, required: "tuple[str, ...]" = ()) -> bool:
    """Check whether a threshold row can be drawn.

    Parameters
    ----------
    row : pandas.Series or dict
        Summary row.
    required : tuple of str, default ()
        Columns the figure places, which must be finite.

    Returns
    -------
    bool
        False when the verdict is the producer's INSUFFICIENT string or a
        required value is missing or not finite. An unsupported hypothesis
        is a result and stays drawable.
    """
    insufficient = h3_verdict_insufficient()
    for column in ("outcome_h3_verdict", "verdict"):
        verdict = row.get(column) if hasattr(row, "get") else None
        if verdict is not None and str(verdict) == insufficient:
            return False
    for column in required:
        try:
            value = float(row.get(column, float("nan")))
        except (TypeError, ValueError):
            return False
        if not np.isfinite(value):
            return False
    return True


def _sq2t_summary_row(summary: pd.DataFrame, outcome: str):
    """Return the summary row of the drawn cell for one outcome.

    Parameters
    ----------
    summary : pandas.DataFrame
        The H3 summary table.
    outcome : str
        "CER", "CDI" or "DII".

    Returns
    -------
    pandas.Series or None
        The row selected by the same stem the panel is read from, or None
        when the cell did not estimate a drawable tau_hat.

    Raises
    ------
    ValueError
        If more than one row carries the stem.
    """
    sel = summary[summary["outcome"] == outcome]
    if "intermediates_stem" in sel.columns:
        want = _sq2t_stem(outcome)
        owner = sel[sel["intermediates_stem"].astype(str) == want]
        if len(owner) > 1:
            raise ValueError(f"{outcome}: {len(owner)} summary rows carry the stem "
                             f"{want!r}; a stem identifies exactly one cell")
        sel = owner if len(owner) == 1 else sel
    if sel.empty:
        return None
    row = sel.iloc[0]
    if not h3_estimate_is_drawable(row, ("tau_hat",)):
        return None
    return row


def sq2t_fig2_text_box(row, alpha: float) -> str:
    """Build the inferential text of the CER level-shift figure.

    Parameters
    ----------
    row : pandas.Series
        Summary row of the drawn cell.
    alpha : float
        One-sided level of each component.

    Returns
    -------
    str
        The intersection-union rule, its two one-sided components with the
        summary's own supported flags, the verdict, and the level-jump p,
        set apart as entering no verdict (docs/decisions_sq2.md, D-C and
        D-D).
    """
    def component(label: str, p_col: str, flag_col: str) -> str:
        p = float(row.get(p_col, float("nan")))
        if not np.isfinite(p):
            return f"  {label}: not tested"
        supported = str(row.get(flag_col, "")).strip().lower() == "true"
        return f"  {label}: {_format_p(p)}  ({'supported' if supported else 'not supported'})"

    dbeta = float(row.get("delta_beta_per_0p1pp_fiar", float("nan")))
    jump_p = float(row.get("level_jump_p_one_sided_jumpspec", float("nan")))
    return "\n".join([
        f"H3 test: intersection–union, each one-sided at α = {alpha:g}, no adjustment",
        component("deterioration rises above τ̂, H₀ β_above ≤ 0",
                  "beta_above_p_one_sided", "beta_above_supported"),
        component("slope steepens, H₀ Δβ ≤ 0", "slope_p_one_sided",
                  "slope_increase_supported"),
        (f"  Δβ = {dbeta:+.3f} {GL.PP} per 0.1 {GL.PP} {GL.abbr('FIAR')}"
         if np.isfinite(dbeta) else "  Δβ = n/a"),
        f"verdict: {row.get('outcome_h3_verdict', 'n/a')}",
        "level jump at τ̂, H₀ J ≤ 0: "
        + (_format_p(jump_p) if np.isfinite(jump_p) else "not computed"),
        "  (conditional on the jump specification; not a test for",
        "   the presence of a discontinuity; enters no verdict)",
    ])


def _control_contribution(panel: pd.DataFrame) -> np.ndarray:
    """Return each unit's control contribution to its fitted value.

    Parameters
    ----------
    panel : pandas.DataFrame
        Regime panel of one cell.

    Returns
    -------
    numpy.ndarray
        Fitted value minus the unit's own regime FIAR line; zero in a
        bivariate cell.
    """
    fiar = panel["fiar"].to_numpy(dtype=float)
    fitted = panel["fitted"].to_numpy(dtype=float)
    a1, a2 = float(panel["alpha_below"].iloc[0]), float(panel["alpha_above"].iloc[0])
    b1, b2 = float(panel["beta_below"].iloc[0]), float(panel["beta_above"].iloc[0])
    below = panel["regime_below"].to_numpy(dtype=bool)
    return np.where(below, fitted - (a1 + b1 * fiar), fitted - (a2 + b2 * fiar))


def _sq2t_regime_lines(panel: pd.DataFrame):
    """Return the two fitted regime lines and their coefficients.

    Both lines sit at the same unweighted mean control contribution, since
    one tract counts as one observation.

    Parameters
    ----------
    panel : pandas.DataFrame
        Regime panel of one cell.

    Returns
    -------
    line_below : callable
        FIAR in percent to the fitted outcome in pp, below tau_hat.
    line_above : callable
        The same above tau_hat.
    coefficients : tuple of float
        (alpha_below, alpha_above, beta_below, beta_above).
    """
    a1, a2 = float(panel["alpha_below"].iloc[0]), float(panel["alpha_above"].iloc[0])
    b1, b2 = float(panel["beta_below"].iloc[0]), float(panel["beta_above"].iloc[0])
    offset = float(np.mean(_control_contribution(panel)))
    return (lambda x_pct: (a1 + offset + b1 * (x_pct / 100.0)) * 100.0,
            lambda x_pct: (a2 + offset + b2 * (x_pct / 100.0)) * 100.0,
            (a1, a2, b1, b2))


def draw_cer_regime_fit(inputs: dict, out_path: str) -> None:
    """Draw the level jump at tau_hat for CER without controls (Appendix E.3).

    The figure shows the binned outcome with county-clustered CIs, both
    regime lines in the style of sq2t_regime_fits_primary, the two fitted
    values at tau_hat and the descriptive jump between them. The test
    results go to the caption note, not into the figure.

    Parameters
    ----------
    inputs : dict
        Absolute path of each declared input ("summary", "panel_CER",
        "units").
    out_path : str
        PNG to write.

    Raises
    ------
    ValueError
        If CER has no estimated threshold or a unit has no county.
    """
    _check_cell_file(inputs["panel_CER"],
                     core_io.THRESHOLD_H3_PANEL_FILENAME_TMPL.format(stem=_sq2t_stem("CER")))
    summary = pd.read_csv(inputs["summary"])
    panel = pd.read_parquet(inputs["panel_CER"])
    r2 = _sq2t_summary_row(summary, "CER")
    n_merged = _units_merged(inputs["units"], panel["unit_id"])
    if r2 is None:
        raise ValueError("CER has no estimated threshold to draw")
    units = _raw_units(inputs)
    county = panel["unit_id"].astype(str).map(units["county"])
    if county.isna().any():
        raise ValueError(f"CER: {int(county.isna().sum())} units have no county")

    tau = float(panel["tau_hat"].iloc[0]) * 100.0
    line_lo, line_hi, (_a1, _a2, b1, b2) = _sq2t_regime_lines(panel)
    x = 100.0 * panel["fiar"].to_numpy(dtype=float)
    y = adjusted_outcome_pp(panel)                 # unchanged: no controls
    bins = raw_bins(x, y, county.to_numpy())
    x_lo, x_hi = np.percentile(x, [1, 99])
    col = MARGIN_COLORS["CER"]

    fig, ax = plt.subplots(figsize=(9.0, 5.4))
    ax.axhline(0.0, color="0.45", lw=0.9, zorder=2)
    ax.errorbar(bins["x_mean"], bins["y_mean"], yerr=RAW_Z95 * bins["se"].fillna(0.0),
                fmt="o", ms=5, lw=1.2, capsize=2.5, color=RAW_BIN_COLOR, zorder=4,
                label=f"mean of {RAW_N_BINS} quantile bins, {GL.ci('mean_county_cluster')}")
    g_lo, g_hi = np.linspace(x_lo, tau, 100), np.linspace(tau, x_hi, 100)
    ax.plot(g_lo, line_lo(g_lo), color=col, lw=2.4, zorder=5, label=SQ2T_FIT_LABEL)
    ax.plot(g_hi, line_hi(g_hi), color=col, lw=2.4, zorder=5, label="_nolegend_")
    ax.axvline(tau, color="black", ls="--", lw=1.3, zorder=3,
               label=f"{GL.TAU_HAT} = {tau:.2f} {GL.PCT} (point estimate)")

    # Descriptive: the two fitted values and their difference.
    y_lo = float(r2.get("fitted_below_at_tau_pp", line_lo(tau)))
    y_hi = float(r2.get("fitted_above_at_tau_pp", line_hi(tau)))
    _assert_drawn("sq2t_fig2_cer_regime_level_shift", "fitted below tau_hat (pp)",
                  float(line_lo(tau)), y_lo, tol=1e-6)
    _assert_drawn("sq2t_fig2_cer_regime_level_shift", "fitted above tau_hat (pp)",
                  float(line_hi(tau)), y_hi, tol=1e-6)
    gap = float(r2.get("estimated_level_discontinuity_pp", y_hi - y_lo))
    ax.scatter([tau, tau], [y_lo, y_hi], s=60, zorder=7, facecolor="white",
               edgecolor="black", linewidth=1.5,
               label=f"fitted value on each side of {GL.TAU_HAT}")
    ax.annotate("", xy=(tau, y_hi), xytext=(tau, y_lo),
                arrowprops=dict(arrowstyle="<->", color="black", lw=1.5), zorder=6)
    # The label sits in the empty lower right, so it covers no bin or whisker;
    # the arrow at tau_hat is the jump it names.
    ax.text(0.58, 0.16, f"jump J({GL.TAU_HAT}) at the arrow = {gap:+.2f} pp\n"
                        f"fitted above {GL.TAU_HAT}: {y_hi:+.2f} {GL.PCT}\n"
                        f"fitted below {GL.TAU_HAT}: {y_lo:+.2f} {GL.PCT}",
            transform=ax.transAxes, ha="left", va="center", fontsize=9, zorder=7)

    half = RAW_Z95 * bins["se"].fillna(0.0)
    ends = [line_lo(x_lo), line_lo(tau), line_hi(tau), line_hi(x_hi), y_lo, y_hi]
    lo = min(0.0, float((bins["y_mean"] - half).min()), *ends)
    hi = max(0.0, float((bins["y_mean"] + half).max()), *ends)
    pad = RAW_ZOOM_PAD * (hi - lo)
    ax.set_ylim(lo - pad, hi + pad)
    ax.set_xlim(0.0, 1.03 * x_hi)
    ax.set_xlabel(GL.label("FIAR"))
    ax.set_ylabel(f"change {GL.period(min(YEARS), max(YEARS))} ({GL.UNIT['CER']})")
    ax.grid(True, alpha=0.24, zorder=0)
    handles, labels = ax.get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 0.0),
               ncol=2, fontsize=8.5, frameon=False)
    fig.tight_layout(rect=(0, 0.12, 1, 1))
    _caption_note(f"Level jump at the threshold: {GL.label('CER', False)}, without "
                  f"controls, {GL.period(min(YEARS), max(YEARS))}; "
                  f"{int(r2.get('n_tracts', 0)):,} {GL.label('tract_unit_plural', False)} "
                  f"(of which {n_merged:,} merged). Lines over the 1st-99th percentile of "
                  f"{GL.abbr('FIAR')}. {GL.sign_note(['CER'])}")
    _caption_note(sq2t_fig2_text_box(r2, float(sq2_threshold_module().H3_ALPHA)))
    _save(fig, out_path, tight=False)
    print(f"  tau_hat={tau:.2f}%  beta_below={b1:+.3f}  beta_above={b2:+.3f}  "
          f"fitted_gap={gap:+.2f}pp [descriptive]")


#: H3 illustration: the thesis-primary cell of each outcome. Checked against
#: the summary's is_thesis_primary_cell when drawn, so a change of the primary
#: in 10 fails here instead of drawing the wrong cell.
SQ2T_PRIMARY_SPEC: dict[str, str] = {"CER": "bivariate", "CDI": "censoring_controls",
                                     "DII": "censoring_controls"}
#: Both regime lines take the margin's colour (MARGIN_COLORS, as the LOWESS of
#: sq2_raw_zoom_by_fiar); tau_hat and the gap between the lines mark the regimes.
SQ2T_FIT_LABEL: str = f"fitted regimes, below and above {GL.TAU_HAT}"


def _sq2t_primary_stem(outcome: str) -> str:
    """Return the intermediates stem of an outcome's thesis-primary cell.

    Parameters
    ----------
    outcome : str
        "CER", "CDI" or "DII".

    Returns
    -------
    str
        <outcome>_FIAR_<specification from SQ2T_PRIMARY_SPEC>.
    """
    return f"{outcome}_{_SQ2T_FIG_CANDIDATE}_{SQ2T_PRIMARY_SPEC[outcome]}"


def adjusted_outcome_pp(panel: pd.DataFrame) -> np.ndarray:
    """Return each unit's outcome in pp at the mean control contribution.

    Each unit's own control contribution is replaced by the mean one at
    which `_sq2t_regime_lines` draws both lines, so bins of the result lie
    on the lines.

    Parameters
    ----------
    panel : pandas.DataFrame
        Regime panel of one cell.

    Returns
    -------
    numpy.ndarray
        Adjusted outcome in pp; unchanged in a bivariate cell.
    """
    contribution = _control_contribution(panel)
    value = panel["outcome_value"].to_numpy(dtype=float)
    return 100.0 * (value - (contribution - contribution.mean()))


def draw_regime_fits_primary(inputs: dict, out_path: str) -> None:
    """Draw each outcome's thesis-primary cell with its fitted regimes.

    Each panel shows the binned outcome against FIAR, both fitted regime
    lines and tau_hat. A controlled cell shows the outcome at the mean
    control contribution, the level at which the lines are drawn. The
    figure is descriptive and draws no verdict.

    Parameters
    ----------
    inputs : dict
        Absolute path of each declared input ("summary", "panel_<outcome>"
        per outcome, "units").
    out_path : str
        PNG to write.

    Raises
    ------
    ValueError
        If a stem is not the one thesis-primary cell of its outcome, or a
        unit has no county.
    """
    summary = pd.read_csv(inputs["summary"])
    units = _raw_units(inputs)
    per = GL.period(min(YEARS), max(YEARS))
    fig, axes = plt.subplots(1, len(_SQ2T_OUTCOMES), figsize=(15.0, 4.9))
    for ax, o in zip(axes, _SQ2T_OUTCOMES, strict=True):
        stem = _sq2t_primary_stem(o)
        _check_cell_file(inputs[f"panel_{o}"],
                         core_io.THRESHOLD_H3_PANEL_FILENAME_TMPL.format(stem=stem))
        rows = summary[summary["intermediates_stem"].astype(str) == stem]
        if len(rows) != 1 or not bool(rows["is_thesis_primary_cell"].iloc[0]):
            raise ValueError(f"{stem} is not the one thesis-primary cell of {o}")
        row = rows.iloc[0]
        panel = pd.read_parquet(inputs[f"panel_{o}"])
        county = panel["unit_id"].astype(str).map(units["county"])
        if county.isna().any():
            raise ValueError(f"{o}: {int(county.isna().sum())} units have no county")
        x = 100.0 * panel["fiar"].to_numpy(dtype=float)
        y = adjusted_outcome_pp(panel)
        tau = 100.0 * float(panel["tau_hat"].iloc[0])
        _assert_drawn("sq2t_regime_fits_primary", f"{o} tau_hat (%)", tau,
                      float(row["tau_hat_pct"]), tol=1e-9)
        line_lo, line_hi, _coef = _sq2t_regime_lines(panel)

        bins = raw_bins(x, y, county.to_numpy())
        ax.errorbar(bins["x_mean"], bins["y_mean"], yerr=RAW_Z95 * bins["se"].fillna(0.0),
                    fmt="o", ms=5, lw=1.2, capsize=2.5, color=RAW_BIN_COLOR, zorder=4,
                    label=f"mean of {RAW_N_BINS} quantile bins, "
                          f"{GL.ci('mean_county_cluster')}")
        x_lo, x_hi = np.percentile(x, [1, 99])
        grid_lo, grid_hi = np.linspace(x_lo, tau, 100), np.linspace(tau, x_hi, 100)
        ax.plot(grid_lo, line_lo(grid_lo), color=MARGIN_COLORS[o], lw=2.4, zorder=5,
                label=SQ2T_FIT_LABEL)
        ax.plot(grid_hi, line_hi(grid_hi), color=MARGIN_COLORS[o], lw=2.4, zorder=5,
                label="_nolegend_")
        ax.axvline(tau, color="black", ls="--", lw=1.3, zorder=3,
                   label=f"{GL.TAU_HAT} (point estimate)")
        ax.axhline(0.0, color="0.45", lw=0.9, zorder=2)
        ax.text(0.97, 0.03,
                f"{GL.TAU_HAT} = {tau:.2f} %\n"
                f"slope below: {float(row['beta_below_per_0p1pp_fiar']):+.2f} pp\n"
                f"slope above: {float(row['beta_above_per_0p1pp_fiar']):+.2f} pp\n"
                f"per 0.1 pp {GL.abbr('FIAR')}",
                transform=ax.transAxes, ha="right", va="bottom", fontsize=GL.STYLE_ANNOT,
                bbox=dict(boxstyle="round", fc="white", ec="0.75", alpha=0.93), zorder=6)

        half = RAW_Z95 * bins["se"].fillna(0.0)
        ends = [line_lo(x_lo), line_lo(tau), line_hi(tau), line_hi(x_hi)]
        lo = min(0.0, float((bins["y_mean"] - half).min()), *ends)
        hi = max(0.0, float((bins["y_mean"] + half).max()), *ends)
        pad = RAW_ZOOM_PAD * (hi - lo)
        ax.set_ylim(lo - pad, hi + pad)
        ax.set_xlim(0.0, 1.03 * x_hi)
        ax.set_xlabel(GL.label("FIAR"))
        ax.set_ylabel(f"change {per} ({GL.PCT})")
        ax.set_title(f"{GL.cap(GL.label(o, False))}, {per}\n"
                     f"({GL.label('spec_' + SQ2T_PRIMARY_SPEC[o])})",
                     fontsize=GL.STYLE_PANEL)
        ax.grid(True, alpha=0.24, zorder=0)

    handles, labels = axes[0].get_legend_handles_labels()
    note = " ".join([
        f"Thesis-primary cell of each margin (Section 3.4.2): {GL.abbr('CER')} without "
        f"controls; {GL.abbr('CDI')} and {GL.abbr('DII')} with their censoring controls.",
        f"Lines: the two fitted regimes of the threshold model over the 1st-99th percentile "
        f"of {GL.abbr('FIAR')}, in the colour of each margin; {GL.TAU_HAT} is a point "
        f"estimate (its 95 % set: Table 10).",
        f"Dots: means of {RAW_N_BINS} {GL.abbr('FIAR')}-quantile bins of every tract unit; "
        f"in the controlled cells, each unit's outcome is set to the mean control "
        f"contribution, the level at which the lines are drawn, so dots and lines show the "
        f"relationship with the censoring shares held constant.",
        GL.sign_note(list(_SQ2T_OUTCOMES)),
    ])
    _caption_note(note)
    _caption_note(f"Fitted threshold model by margin, {per}")
    fit_handle, handler_map = _raw_lowess_legend()      # the three margin colours
    handles = [fit_handle if lab == SQ2T_FIT_LABEL else hd
               for hd, lab in zip(handles, labels, strict=True)]
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 0.01),
               ncol=len(handles), fontsize=8.5, frameon=False, handler_map=handler_map)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    _save(fig, out_path, tight=False)


def _read_exact(path: str) -> pd.DataFrame:
    """Read a CSV with round-trip floats, skipping '#' header comments.

    Parameters
    ----------
    path : str
        CSV file.

    Returns
    -------
    pandas.DataFrame
        The table.

    Notes
    -----
    The confidence-set checks compare these values with ==, and pandas'
    default parser can land 1 ulp off the written value.
    """
    return pd.read_csv(path, comment="#", float_precision="round_trip")


def _hls_curve(row, lr_profile_path: str, summary: pd.DataFrame):
    """Derive the scaled QLR curve of one cell from its SSE profile.

    The curve is n x (sse - sse(tau_hat)) / sse(tau_hat) / xi_hat, with n
    from the summary and xi_hat from the set table. This route works in all
    twelve cells, including those where Hansen's eta estimate failed and
    lr_homosk is NaN.

    Parameters
    ----------
    row : pandas.Series
        Set-table row of the cell, with tau_hat and xi_hat.
    lr_profile_path : str
        Parquet SSE profile of the cell (gamma, sse).
    summary : pandas.DataFrame
        The H3 summary table, for n_tracts.

    Returns
    -------
    gamma : numpy.ndarray
        Candidate thresholds.
    qlr : numpy.ndarray
        QLR_n / xi_hat at each candidate.
    n : int
        Number of tracts.
    sse_tau : float
        SSE at the candidate nearest tau_hat.
    """
    prof = pd.read_parquet(lr_profile_path, columns=["gamma", "sse"])
    m = ((summary["threshold_variable"] == row.threshold_variable)
         & (summary["outcome"] == row.outcome)
         & (summary["specification"] == row.specification))
    n = int(summary.loc[m, "n_tracts"].iloc[0])
    g = prof["gamma"].to_numpy(dtype=float)
    sse = prof["sse"].to_numpy(dtype=float)
    sse_tau = float(sse[int(np.argmin(np.abs(g - float(row.tau_hat))))])
    qlr = n * (sse - sse_tau) / sse_tau / float(row.xi_hat)
    return g, qlr, n, sse_tau


def _cell_rows(frame: pd.DataFrame, cell: tuple[str, str, str]) -> pd.DataFrame:
    """Return the rows of one threshold cell.

    Parameters
    ----------
    frame : pandas.DataFrame
        Table with outcome, threshold_variable and specification columns.
    cell : tuple of str
        (outcome, threshold variable, specification).

    Returns
    -------
    pandas.DataFrame
        The matching rows.
    """
    outcome, variable, spec = cell
    return frame[(frame["threshold_variable"] == variable) & (frame["outcome"] == outcome)
                 & (frame["specification"] == spec)]


_HLS_TOL = 1e-8


#: Legend labels of the confidence-set figures, in words rather than notation;
#: the caption explains.
HLS_LBL_STAT: str = "test statistic at the candidate threshold"
HLS_LBL_CRIT: str = "bootstrap critical value (95th percentile), interpolated"
HLS_LBL_SET: str = "95 % confidence set"
HLS_LBL_TILDE: str = "estimate with an imposed kink"
HLS_LBL_MIN: str = "local minima added to the grid"
HLS_LBL_HANSEN: str = "95 % set of Hansen (2000)"
HLS_SPEC_WORDS: dict[str, str] = {"bivariate": "without controls",
                                  "censoring_controls": "with censoring controls"}


def _hls_panel(ax, inputs: dict, cell: tuple[str, str, str], *, legend: bool) -> dict:
    """Draw the HLS grid-bootstrap 95 % set of one cell.

    The panel shows the SSE-derived QLR/xi curve, the interpolated bootstrap
    critical line, the accepted set, tau_hat, gamma_tilde, the mandatory
    local minima and Hansen's set as a bar. The threshold variable is drawn
    in percent, as the axis label says.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        Axes to draw on.
    inputs : dict
        Absolute paths keyed "hls_set", "hls_grid", "summary", "mandatory"
        and "lr_profile".
    cell : tuple of str
        (outcome, threshold variable, specification).
    legend : bool
        Draw a legend below the axes.

    Returns
    -------
    dict
        What was drawn: curve deviation, hull, component count, measure,
        tau_hat and gamma_tilde in percent, and full support.

    Raises
    ------
    ValueError
        If the set table does not hold exactly one row for the cell.

    Notes
    -----
    Before anything is drawn, the derived curve is asserted against the
    grid table's qlr_scaled at every bootstrap node, and the recomputed
    hull, measure and component count exactly against the set table.
    """
    hls_set = _read_exact(inputs["hls_set"])
    hls_grid = _read_exact(inputs["hls_grid"])
    summary = pd.read_csv(inputs["summary"])
    mand = pd.read_csv(inputs["mandatory"])
    rows = _cell_rows(hls_set, cell)
    if len(rows) != 1:
        raise ValueError(f"{cell}: {len(rows)} rows in threshold_h3_hls_set.csv, expected 1")
    row = rows.iloc[0]
    gsub = _cell_rows(hls_grid, cell).sort_values("gamma_j")
    gam, qlr, n, sse_tau = _hls_curve(row, inputs["lr_profile"], summary)

    at_nodes = np.interp(gsub["gamma_j"].to_numpy(float), gam, qlr)
    d_curve = float(np.max(np.abs(at_nodes - gsub["qlr_scaled"].to_numpy(float))))
    assert d_curve <= _HLS_TOL, (
        f"{cell}: the sse-derived QLR/xi disagrees with threshold_h3_hls_grid.csv by "
        f"{d_curve:.3e} (tolerance {_HLS_TOL:.0e}); n={n}, sse(tau_hat)={sse_tau!r}")

    crit = np.interp(gam, gsub["gamma_j"].to_numpy(float), gsub["bootstrap_q95"].to_numpy(float))
    acc = qlr <= crit
    comps = _hls_module().mask_components(gam, acc)
    hull_lo = float(gam[acc].min()) if acc.any() else float("nan")
    hull_hi = float(gam[acc].max()) if acc.any() else float("nan")
    meas = float(sum(hi - lo for lo, hi, _ in comps))
    assert hull_lo == float(row.hls_set_low), (
        f"{cell}: recomputed hull low {hull_lo!r} != table {row.hls_set_low!r}")
    assert hull_hi == float(row.hls_set_high), (
        f"{cell}: recomputed hull high {hull_hi!r} != table {row.hls_set_high!r}")
    assert len(comps) == int(row.hls_n_components), (
        f"{cell}: recomputed {len(comps)} components != table {int(row.hls_n_components)}")
    assert meas == float(row.hls_set_width_pp), (
        f"{cell}: recomputed measure {meas!r} != table {row.hls_set_width_pp!r}")

    s = 100.0                                  # proportion -> percent, display only
    col = MARGIN_COLORS.get(cell[0], "#4c72b0")
    tau_pct = s * float(row.tau_hat)
    ax.plot(s * gam, qlr, color=col, lw=1.4, zorder=3, label=HLS_LBL_STAT)
    ax.plot(s * gam, crit, color="#c44e52", lw=1.2, ls="--", zorder=4, label=HLS_LBL_CRIT)
    ax.plot(s * gsub["gamma_j"], gsub["bootstrap_q95"], "o", ms=3.6, color="#c44e52",
            zorder=5, label=f"bootstrap grid points ({int(row.G)} points, "
                            f"{int(row.B)} draws each)")
    ax.fill_between(s * gam, 0, np.nanmax(qlr), where=acc, step=None, color=col,
                    alpha=0.16, zorder=1, label=HLS_LBL_SET)
    ax.axvline(tau_pct, color="0.1", lw=1.4, zorder=6,
               label=f"{GL.TAU_HAT} (estimated threshold)")
    if np.isfinite(float(row.gamma_tilde)):
        ax.axvline(s * float(row.gamma_tilde), color="0.45", lw=1.1, ls=":", zorder=6,
                   label=HLS_LBL_TILDE)
    mlocal = _cell_rows(mand, cell)
    mlocal = mlocal[mlocal["kind"] == "local_min"]
    if len(mlocal):
        ax.plot(s * mlocal["gamma"], np.zeros(len(mlocal)), marker="^", ls="none", ms=6.0,
                mfc="none", mec="#55a868", mew=1.3, zorder=7, label=HLS_LBL_MIN)

    hlo, hhi = row.hansen_set_low, row.hansen_set_high
    ylo, yhi = ax.get_ylim()
    bar_y = ylo - 0.06 * (yhi - ylo)
    if pd.notna(hlo) and pd.notna(hhi):
        # named in the legend, not beside the bar: a label at the bar's end
        # runs over the frame (set reaching the grid edge) or the kink line
        ax.plot([s * float(hlo), s * float(hhi)], [bar_y, bar_y], lw=4.0, color="0.35",
                solid_capstyle="butt", clip_on=False, zorder=8, label=HLS_LBL_HANSEN)
    else:
        ax.annotate("95 % set of Hansen (2000): not computable (scale estimate invalid)",
                    xy=(0.005, bar_y), xycoords=("axes fraction", "data"), ha="left",
                    va="center", fontsize=7.6, color="0.35", clip_on=False, zorder=8)
    ax.set_ylim(bar_y - 0.03 * (yhi - ylo), yhi)

    ax.set_xlabel(f"candidate threshold γ: {GL.label(RAW_VARIABLES[cell[1]])}")
    ax.set_ylabel(f"test statistic (0 at {GL.TAU_HAT})")
    ax.grid(True, alpha=0.22, zorder=0)
    if legend:                                  # below the axes: never over the data
        ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=3, fontsize=8.0,
                  frameon=False)
    gt = float(row.gamma_tilde)
    return {"d_curve": d_curve, "hull_pct": (s * hull_lo, s * hull_hi),
            "n_components": len(comps), "measure_pct": s * meas, "tau_pct": tau_pct,
            "tilde_pct": s * gt if np.isfinite(gt) else float("nan"),
            "full_support": bool(row.hls_full_support)}


def _hls_note(cell: tuple[str, str, str], d: dict) -> str:
    """Return the caption numbers of one confidence-set panel.

    Parameters
    ----------
    cell : tuple of str
        (outcome, threshold variable, specification).
    d : dict
        What `_hls_panel` drew.

    Returns
    -------
    str
        One caption sentence.
    """
    lo, hi = d["hull_pct"]
    return (f"{', '.join(_cell_display(cell))}: {GL.TAU_HAT} = {d['tau_pct']:.2f} %; "
            f"95 % set, outer hull {lo:.2f}-{hi:.2f} %, {d['n_components']} component(s), "
            f"accepted width {d['measure_pct']:.2f} percentage points; "
            f"{HLS_LBL_TILDE}: {d['tilde_pct']:.2f} %"
            + ("; full support" if d["full_support"] else ""))


def draw_hls_sets_primary(inputs: dict, out_path: str) -> None:
    """Draw the HLS 95 % sets of the three thesis-primary cells (Appendix E.2).

    Parameters
    ----------
    inputs : dict
        Absolute path of each declared input ("lr_profile_<outcome>" per
        outcome, "hls_set", "hls_grid", "mandatory", "summary").
    out_path : str
        PNG to write.

    Raises
    ------
    ValueError
        If a stem is not the one thesis-primary cell of its outcome, so a
        change of the primary in 10 fails here.
    """
    summary = pd.read_csv(inputs["summary"])
    fig, axes = plt.subplots(len(_SQ2T_OUTCOMES), 1, figsize=(11.0, 4.2 * len(_SQ2T_OUTCOMES)))
    notes, entries = [], {}
    for k, (ax, o) in enumerate(zip(axes, _SQ2T_OUTCOMES, strict=True)):
        stem = _sq2t_primary_stem(o)
        rows = summary[summary["intermediates_stem"].astype(str) == stem]
        if len(rows) != 1 or not bool(rows["is_thesis_primary_cell"].iloc[0]):
            raise ValueError(f"{stem} is not the one thesis-primary cell of {o}")
        cell = (o, _SQ2T_FIG_CANDIDATE, SQ2T_PRIMARY_SPEC[o])
        sub = {"lr_profile": inputs[f"lr_profile_{o}"], "hls_set": inputs["hls_set"],
               "hls_grid": inputs["hls_grid"], "summary": inputs["summary"],
               "mandatory": inputs["mandatory"]}
        d = _hls_panel(ax, sub, cell, legend=False)
        ax.set_title(f"{'abc'[k]}   {GL.cap(GL.label(o, False))}, "
                     f"{HLS_SPEC_WORDS[SQ2T_PRIMARY_SPEC[o]]}",
                     loc="left", fontsize=GL.STYLE_PANEL)
        notes.append(f"({'abc'[k]}) " + _hls_note(cell, d))
        for h, lab in zip(*ax.get_legend_handles_labels(), strict=True):
            # one entry per meaning: the panels differ only in the margin colour
            entries.setdefault(lab, h)
    _caption_note("; ".join(notes))
    # the statistic in all three margin colours, as the LOWESS of sq2_raw_by_*
    entries[HLS_LBL_STAT], handler_map = _raw_lowess_legend()
    # the set, too, in all three margin colours (alpha as in _hls_panel)
    entries[HLS_LBL_SET] = tuple(
        mpatches.Patch(facecolor=MARGIN_COLORS[o], alpha=0.16, lw=0) for o in _SQ2T_OUTCOMES)
    fig.legend(list(entries.values()), list(entries.keys()), loc="lower center",
               bbox_to_anchor=(0.5, 0.0), ncol=3, fontsize=8.5, frameon=False,
               handler_map=handler_map)
    fig.tight_layout(rect=(0, 0.05, 1, 1), h_pad=2.0)
    _save(fig, out_path)


# #####################################################################
# 11  SQ2 FIGURES: RAW RELATIONSHIPS (sq2_raw_)
# #####################################################################
# CER, CDI and DII against the threshold variable of the bivariate H3 cell,
# per tract unit, before any model: every unit, 20 quantile-bin means with a
# county-clustered 95 % CI, a LOWESS curve and the cell's tau_hat; and a detail
# view of the same bins and LOWESS (sq2_raw_zoom_), without points or tau_hat.

#: Threshold variable of the per-cell panel -> the labels key of its axis.
RAW_VARIABLES: dict[str, str] = {"FIAR": "FIAR_axis", "poverty": "poverty"}
RAW_N_BINS: int = 20
RAW_LOWESS_FRAC: float = 0.3
RAW_Z95: float = 1.96
#: The LOWESS line takes the outcome's margin colour (MARGIN_COLORS, as in the
#: H2 context bars); the bin means are neutral.
RAW_BIN_COLOR: str = "#333333"
#: The band of sq2_raw_by_*: the outer hull of the bivariate cell's HLS set.
RAW_SET_LABEL: str = "outer bounds of the 95 % confidence set"


def _raw_lowess_legend() -> "tuple[tuple, dict]":
    """Return a legend handle with the three margin colours side by side.

    Returns
    -------
    handle : tuple of matplotlib.lines.Line2D
        One line per margin colour.
    handler_map : dict
        The handler map that draws the tuple as one entry.
    """
    handle = tuple(Line2D([], [], color=MARGIN_COLORS[o], lw=2.0) for o in _SQ2T_OUTCOMES)
    return handle, {tuple: HandlerTuple(ndivide=None, pad=0.4)}


def cluster_mean_ci(y, cluster) -> "tuple[float, float, int]":
    """Return the mean, its CR1 county-clustered SE and the cluster count.

    SE = sqrt(G/(G-1)) * sqrt(sum_g (sum_{i in g} (y_i - mean))^2) / n. The
    mean is unweighted, as in 10 (one unit, one observation).

    Parameters
    ----------
    y : array_like
        Values.
    cluster : array_like
        County of each value.

    Returns
    -------
    mean : float
        Mean of `y`.
    se : float
        CR1 standard error; NaN when G < 2.
    n_clusters : int
        Number of clusters G.
    """
    y = np.asarray(y, dtype=float)
    g = pd.Series(np.asarray(cluster)).astype(str).to_numpy()
    mean = float(y.mean())
    sums = pd.Series(y - mean).groupby(g).sum().to_numpy()
    n_g = len(sums)
    if n_g < 2:
        return mean, float("nan"), n_g
    return mean, float(np.sqrt(n_g / (n_g - 1)) * np.sqrt(np.sum(sums ** 2)) / len(y)), n_g


def raw_bins(x, y, cluster, n_bins: int = RAW_N_BINS) -> pd.DataFrame:
    """Summarise y in x-quantile bins with county-clustered SEs.

    Parameters
    ----------
    x : array_like
        Binning variable.
    y : array_like
        Values, aligned with `x`.
    cluster : array_like
        County of each value, aligned with `x`.
    n_bins : int, default RAW_N_BINS
        Number of quantile bins; pandas.qcut drops duplicate edges, so
        fewer bins are possible.

    Returns
    -------
    pandas.DataFrame
        One row per bin with bin, x_mean, y_mean, se (CR1), n and
        n_counties.
    """
    d = pd.DataFrame({"x": np.asarray(x, dtype=float), "y": np.asarray(y, dtype=float),
                      "c": np.asarray(cluster)})
    d["bin"] = pd.qcut(d["x"], n_bins, labels=False, duplicates="drop")
    rows = []
    for b, g in d.groupby("bin", sort=True):
        mean, se, n_g = cluster_mean_ci(g["y"], g["c"])
        rows.append({"bin": int(b), "x_mean": float(g["x"].mean()), "y_mean": mean,
                     "se": se, "n": len(g), "n_counties": n_g})
    return pd.DataFrame(rows)


def _raw_summary_row(summary: pd.DataFrame, outcome: str, variable: str):
    """Return the one bivariate summary row of an (outcome, variable) cell.

    Parameters
    ----------
    summary : pandas.DataFrame
        The H3 summary table.
    outcome : str
        "CER", "CDI" or "DII".
    variable : str
        Threshold variable, "FIAR" or "poverty".

    Returns
    -------
    pandas.Series
        The row.

    Raises
    ------
    ValueError
        If the cell does not have exactly one bivariate row.
    """
    sel = summary[(summary["outcome"] == outcome)
                  & (summary["threshold_variable"] == variable)
                  & (summary["specification"] == "bivariate")]
    if len(sel) != 1:
        raise ValueError(f"{outcome} x {variable}: {len(sel)} bivariate summary rows, "
                         "expected exactly one")
    return sel.iloc[0]


def _raw_units(inputs: dict) -> pd.DataFrame:
    """Read the unit map, indexed by unit_id as text.

    Parameters
    ----------
    inputs : dict
        Absolute paths of the figure's inputs; "units" is read.

    Returns
    -------
    pandas.DataFrame
        One row per unit with unit_id, county and is_merged.
    """
    units = (pd.read_parquet(inputs["units"], columns=["unit_id", "county", "is_merged"])
             .drop_duplicates("unit_id"))
    return units.set_index(units["unit_id"].astype(str))


def _raw_cell(inputs: dict, o: str, variable: str, units: pd.DataFrame) -> dict:
    """Read one bivariate cell in percent, with each unit's county.

    Parameters
    ----------
    inputs : dict
        Absolute paths of the figure's inputs; "panel_<o>" is read.
    o : str
        Outcome, "CER", "CDI" or "DII".
    variable : str
        Threshold variable, "FIAR" or "poverty".
    units : pandas.DataFrame
        Unit map from `_raw_units`.

    Returns
    -------
    dict
        The x, y and county of every unit with finite x and y, and n_merged
        among them.

    Raises
    ------
    ValueError
        If the file is not the cell's, holds another threshold variable,
        repeats a unit_id, or has a unit without a county.
    """
    path = inputs[f"panel_{o}"]
    _check_cell_file(path, core_io.THRESHOLD_H3_PANEL_FILENAME_TMPL.format(
        stem=f"{o}_{variable}_bivariate"))
    p = pd.read_parquet(path, columns=["unit_id", "fiar", "outcome_value",
                                       "threshold_variable"])
    # the column is named fiar in every cell; it holds the cell's variable
    found = set(p["threshold_variable"].astype(str))
    if found != {variable}:
        raise ValueError(f"{os.path.basename(path)}: threshold_variable {found}, "
                         f"expected {variable!r}")
    if p["unit_id"].duplicated().any():
        raise ValueError(f"{os.path.basename(path)}: unit_id is not unique")
    uid = p["unit_id"].astype(str)
    p["county"] = uid.map(units["county"])
    p["is_merged"] = uid.map(units["is_merged"])
    if p["county"].isna().any():
        raise ValueError(f"{o}: {int(p['county'].isna().sum())} units have no county "
                         "in the unit map")
    x = 100.0 * p["fiar"].to_numpy(dtype=float)
    y = 100.0 * p["outcome_value"].to_numpy(dtype=float)
    ok = np.isfinite(x) & np.isfinite(y)
    return {"x": x[ok], "y": y[ok], "county": p["county"].to_numpy()[ok],
            "n_merged": int(p.loc[ok, "is_merged"].fillna(False).astype(bool).sum())}


def draw_raw_relationship(inputs: dict, out_path: str, *, variable: str) -> dict:
    """Draw CER, CDI and DII against a threshold variable, one panel each.

    Parameters
    ----------
    inputs : dict
        Absolute path of each declared input ("panel_<outcome>" per
        outcome, "summary", "hls_set", "units").
    out_path : str
        PNG to write.
    variable : str
        Threshold variable, "FIAR" or "poverty".

    Returns
    -------
    dict
        Per outcome what the panel drew (bins, points clipped, the tau_hat
        line, the band), so a test can check the figure without reading
        pixels; run() ignores it.

    Raises
    ------
    ValueError
        If the HLS set table does not hold exactly one bivariate row for
        a cell.
    """
    from statsmodels.nonparametric.smoothers_lowess import lowess

    key = RAW_VARIABLES[variable]
    per = GL.period(min(YEARS), max(YEARS))
    summary = pd.read_csv(inputs["summary"])
    hls_set = _read_exact(inputs["hls_set"])
    units = _raw_units(inputs)

    fig, axes = plt.subplots(1, len(_SQ2T_OUTCOMES), figsize=(15.0, 5.0))
    drawn: dict[str, dict] = {}
    for ax, o in zip(axes, _SQ2T_OUTCOMES, strict=False):
        cell = _raw_cell(inputs, o, variable, units)
        x, y, county = cell["x"], cell["y"], cell["county"]
        row = _raw_summary_row(summary, o, variable)

        y_lo, y_hi = np.percentile(y, [1, 99])
        inside = (y >= y_lo) & (y <= y_hi)
        ax.scatter(x[inside], y[inside], s=3, alpha=0.15, color="0.45", linewidths=0,
                   rasterized=True, zorder=1, label=GL.label("tract_unit_plural", False))
        bins = raw_bins(x, y, county)
        whisk = bins["se"].notna()
        ax.errorbar(bins.loc[whisk, "x_mean"], bins.loc[whisk, "y_mean"],
                    yerr=RAW_Z95 * bins.loc[whisk, "se"], fmt="o", ms=4.5, lw=1.1,
                    capsize=2, color=RAW_BIN_COLOR, zorder=4,
                    label=f"mean of {RAW_N_BINS} quantile bins, "
                          f"{GL.ci('mean_county_cluster')}")
        if (~whisk).any():
            ax.plot(bins.loc[~whisk, "x_mean"], bins.loc[~whisk, "y_mean"], "o", ms=4.5,
                    color=RAW_BIN_COLOR, zorder=4)
        x_lo, x_hi = np.percentile(x, [1, 99])
        core = (x >= x_lo) & (x <= x_hi)
        curve = lowess(y[core], x[core], frac=RAW_LOWESS_FRAC, it=0, return_sorted=True)
        ax.plot(curve[:, 0], curve[:, 1], color=MARGIN_COLORS[o], lw=1.8, zorder=5,
                label="LOWESS")

        tau = 100.0 * float(row["tau_hat"])
        hrows = _cell_rows(hls_set, (o, variable, "bivariate"))
        if len(hrows) != 1:
            raise ValueError(f"{o} x {variable}: {len(hrows)} bivariate rows in the HLS "
                             "set table, expected exactly one")
        hrow = hrows.iloc[0]
        full = bool(hrow["hls_full_support"])
        band = None
        if not full and np.isfinite(float(hrow["hls_set_low"])) \
                and np.isfinite(float(hrow["hls_set_high"])):
            band = (100.0 * float(hrow["hls_set_low"]), 100.0 * float(hrow["hls_set_high"]))
            ax.axvspan(*band, color="0.80", alpha=0.5, lw=0, zorder=0, label=RAW_SET_LABEL)
        tau_line = ax.axvline(tau, color="black", ls="--", lw=1.3, zorder=6,
                              label=f"{GL.TAU_HAT}, specification without controls")
        ax.text(tau, 0.985, f" {GL.TAU_HAT} = {tau:.2f} {GL.PCT}",
                transform=ax.get_xaxis_transform(), ha="left", va="top", fontsize=8.5,
                zorder=7, bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none",
                                    alpha=0.85))
        ax.axhline(0.0, color="0.55", lw=0.8, zorder=2)
        pad = 0.03 * (y_hi - y_lo)
        ax.set_ylim(y_lo - pad, y_hi + pad)
        ax.set_xlabel(GL.label(key))
        ax.set_ylabel(f"change {per} ({GL.PCT})")
        ax.set_title(GL.cap(GL.label(o, False)), fontsize=GL.STYLE_PANEL)
        ax.grid(True, alpha=0.24, zorder=0)
        n_comp = hrow["hls_n_components"]
        drawn[o] = {"bins": bins, "n": len(x), "n_merged": cell["n_merged"],
                    "n_outside": int((~inside).sum()), "tau_hat_pct": tau,
                    "tau_line_x": float(tau_line.get_xdata()[0]), "band": band,
                    "covers_full_support": full,
                    "n_components": int(n_comp) if pd.notna(n_comp) else None,
                    "n_bins_no_whisker": int((~whisk).sum()),
                    "sample": str(row["sample_definition"]).split(";")[0].strip()}
    # One legend for the three panels: a band appears only in some of them.
    entries: dict[str, object] = {}
    for ax in axes:
        for handle, text in zip(*ax.get_legend_handles_labels(), strict=True):
            entries.setdefault(text, handle)

    # --- footnote ----------------------------------------------------------
    by_rule: dict[str, list[str]] = {}
    for o, d in drawn.items():
        by_rule.setdefault(d["sample"], []).append(GL.abbr(o))
    sets = []
    for o, d in drawn.items():
        if d["covers_full_support"]:
            sets.append(f"{GL.abbr(o)}: the 95 % set covers the full support")
        else:
            txt = f"{GL.abbr(o)}: band = outer bounds of the 95 % set"
            if (d["n_components"] or 0) > 1:
                txt += f"; the set is disconnected ({d['n_components']} components)"
            sets.append(txt)
    no_whisk = [f"{GL.abbr(o)} {d['n_bins_no_whisker']}" for o, d in drawn.items()
                if d["n_bins_no_whisker"]]
    xname = GL.label(key, False)
    note = " ".join([
        "Points: every tract unit of the cell's estimation sample ("
        + "; ".join(f"{GL.abbr(o)} n = {d['n']:,}, of which {d['n_merged']:,} merged"
                    for o, d in drawn.items()) + ").",
        "Samples: " + "; ".join(f"{', '.join(os_)}: {rule}" for rule, os_ in by_rule.items())
        + ".",
        f"Dots: means of {RAW_N_BINS} {xname}-quantile bins at the bin's mean {xname}; "
        f"whiskers: {GL.ci('mean_county_cluster')} (CR1)."
        + (" Bins spanning fewer than 2 counties have no whisker ("
           + ", ".join(no_whisk) + ")." if no_whisk else ""),
        f"Line: LOWESS (frac {RAW_LOWESS_FRAC}, no robustness iterations) over the "
        f"1st-99th percentile of {xname}, in the colour of each margin.",
        f"Dashed line: {GL.TAU_HAT} of the specification without controls of each "
        f"outcome against {xname} (threshold_h3_summary); band: outer bounds of its 95 % "
        f"grid-bootstrap set (threshold_h3_hls_set). " + "; ".join(sets) + ".",
        "y clipped to the 1st-99th percentile of each outcome; points outside not shown: "
        + ", ".join(f"{GL.abbr(o)} {d['n_outside']:,}" for o, d in drawn.items())
        + ". Bin means and LOWESS use every unit.",
        GL.sign_note(list(_SQ2T_OUTCOMES)),
    ])
    _caption_note(note)
    entries["LOWESS"], handler_map = _raw_lowess_legend()
    leg = fig.legend(list(entries.values()), list(entries.keys()), loc="lower center",
                     bbox_to_anchor=(0.5, 0.0), ncol=len(entries), fontsize=8.5,
                     frameon=False, handler_map=handler_map)
    for handle in leg.legend_handles:          # the faint unit dots, legible
        if hasattr(handle, "set_sizes"):
            handle.set_sizes([18])
            handle.set_alpha(0.8)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    _save(fig, out_path, tight=False)
    return drawn


#: Detail view: no unit points, one y-scale per panel fitted to the bin CIs
#: and the LOWESS curve (zero always inside), x limited to the 1st-99th
#: percentile, no tau_hat and no set. The full view above (appendix) alone
#: shows the unit dispersion and tau_hat. RAW_ZOOM_PAD pads the y-range.
RAW_ZOOM_PAD: float = 0.08


def draw_raw_relationship_zoom(inputs: dict, out_path: str, *, variable: str) -> dict:
    """Draw the detail view of `draw_raw_relationship`.

    The view shows the same cells, bins and LOWESS on axes zoomed to them.

    Parameters
    ----------
    inputs : dict
        Absolute path of each declared input ("panel_<outcome>" per
        outcome, "units").
    out_path : str
        PNG to write.
    variable : str
        Threshold variable, "FIAR" or "poverty".

    Returns
    -------
    dict
        Per outcome the bins, n, xlim and ylim.
    """
    from statsmodels.nonparametric.smoothers_lowess import lowess

    key = RAW_VARIABLES[variable]
    per = GL.period(min(YEARS), max(YEARS))
    units = _raw_units(inputs)
    xname = GL.label(key, False)

    fig, axes = plt.subplots(1, len(_SQ2T_OUTCOMES), figsize=(15.0, 4.9))
    drawn: dict[str, dict] = {}
    for ax, o in zip(axes, _SQ2T_OUTCOMES, strict=True):
        cell = _raw_cell(inputs, o, variable, units)
        x, y, county = cell["x"], cell["y"], cell["county"]
        bins = raw_bins(x, y, county)
        whisk = bins["se"].notna()
        ax.errorbar(bins.loc[whisk, "x_mean"], bins.loc[whisk, "y_mean"],
                    yerr=RAW_Z95 * bins.loc[whisk, "se"], fmt="o", ms=5, lw=1.2,
                    capsize=2.5, color=RAW_BIN_COLOR, zorder=4,
                    label=f"mean of {RAW_N_BINS} quantile bins, "
                          f"{GL.ci('mean_county_cluster')}")
        if (~whisk).any():
            ax.plot(bins.loc[~whisk, "x_mean"], bins.loc[~whisk, "y_mean"], "o", ms=5,
                    color=RAW_BIN_COLOR, zorder=4)
        x_lo, x_hi = np.percentile(x, [1, 99])
        core = (x >= x_lo) & (x <= x_hi)
        curve = lowess(y[core], x[core], frac=RAW_LOWESS_FRAC, it=0, return_sorted=True)
        ax.plot(curve[:, 0], curve[:, 1], color=MARGIN_COLORS[o], lw=2.0, zorder=5,
                label="LOWESS")
        ax.axhline(0.0, color="0.45", lw=0.9, zorder=2)

        half = RAW_Z95 * bins["se"].fillna(0.0)
        lo = min(0.0, float((bins["y_mean"] - half).min()), float(curve[:, 1].min()))
        hi = max(0.0, float((bins["y_mean"] + half).max()), float(curve[:, 1].max()))
        pad = RAW_ZOOM_PAD * (hi - lo)
        ylim = (lo - pad, hi + pad)
        xlim = (0.0, 1.03 * x_hi)
        ax.set_ylim(*ylim)
        ax.set_xlim(*xlim)
        ax.set_xlabel(GL.label(key))
        ax.set_ylabel(f"change {per} ({GL.PCT})")
        ax.set_title(f"{GL.cap(GL.label(o, False))} against {xname}, {per}",
                     fontsize=GL.STYLE_PANEL)
        ax.grid(True, alpha=0.24, zorder=0)
        drawn[o] = {"bins": bins, "n": len(x), "xlim": xlim, "ylim": ylim}

    handles, labels = axes[0].get_legend_handles_labels()
    lowess_handle, handler_map = _raw_lowess_legend()
    handles = [lowess_handle if lab == "LOWESS" else hd for hd, lab in zip(handles, labels,
                                                                         strict=True)]
    note = " ".join([
        f"Dots: means of {RAW_N_BINS} {xname}-quantile bins of the tract units of each "
        "cell's estimation sample ("
        + "; ".join(f"{GL.abbr(o)} n = {d['n']:,}" for o, d in drawn.items())
        + f"), at the bin's mean {xname}; whiskers: {GL.ci('mean_county_cluster')} (CR1).",
        f"Line: LOWESS (frac {RAW_LOWESS_FRAC}) over the 1st-99th percentile of {xname}, "
        "in the colour of each margin.",
        f"Detail view: x limited to the 1st-99th percentile of {xname}; each panel has "
        "its own y-scale. Unit-level dispersion and the estimated threshold: full-scale "
        "version in the appendix.",
        GL.sign_note(list(_SQ2T_OUTCOMES)),
    ])
    _caption_note(note)
    _caption_note(f"NFIP change indicators against {xname}, {per}")
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 0.01),
               ncol=len(handles), fontsize=8.5, frameon=False, handler_map=handler_map)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    _save(fig, out_path, tight=False)
    return drawn


# #####################################################################
# 12  THE REGISTRY
# #####################################################################
# Every path this stage reads is spelled in this section and nowhere else.
# Columns are the ones the figure reads; an empty tuple means the file is not
# tabular or is read whole.

_P00 = "00_nfip_data_load.py"
_P03 = "03_nfip_filters_applied.py"
_P07 = "07_acs_nfip_match.py"
_P07B = "07b_tract_units.py"
_P09 = "09_SQ1_national.py"
_P10T = "10_SQ2_threshold.py"
_MAX_YEAR = max(YEARS)

_NFIP = Input(f"data/processed/{core_io.NFIP_ANALYSIS_FILENAME}", (), _P03)
_NFIP_PRE = Input(f"data/processed/{core_io.NFIP_PRIMARY_FILENAME}", (), _P00)
_NFIP_RAW = Input("data/raw/FimaNfipPoliciesV2.parquet", (),
                  "manual download (OpenFEMA FimaNfipPoliciesV2)")
_UNMATCHED = Input("data/processed/"
                   + core_io.UNMATCHED_TRACTS_FILENAME_TMPL.format(basis="B19013"), (), _P07)
_FIAR = Input("data/processed/"
              + core_io.FIAR_TRACT_FILENAME_TMPL.format(basis="B19013", year="{year}"),
              (), _P09)
_FIAR_MAX = replace(_FIAR, path=_FIAR.path.format(year=_MAX_YEAR))
_AUDIT = Input(f"output/tables/sq1/primary/{core_io.SQ1_AUDIT_TABLE}",
               ("year", "n_tracts_in_force_raw", "n_tracts"), _P09)
_BENCH = Input(f"output/tables/sq1/primary/03_benchmark_comparison_{_MAX_YEAR}.csv", (), _P09)
# 09f: the 2020 benchmark's tract file (untracked, like _FIAR) and tables.
_P09F = "09f_SQ1_benchmark_2020.py"
_BENCH2020_DIR = "output/tables/sq1/benchmark_2020/"
_FIAR_2020 = Input("data/processed/sq1_benchmark_fiar_tract_2020.parquet", ("FIAR_median",),
                   _P09F)
_COMP_2020 = Input(_BENCH2020_DIR + "sq1_benchmark_05_comparison_2020_2024.csv",
                   ("fiar_definition", "weighting", "statistic", "estimate_2020", "ci_low_2020",
                    "ci_high_2020", "estimate_2024", "ci_low_2024", "ci_high_2024",
                    "n_tracts_2020", "n_tracts_2024"), _P09F)
_BENCH_2020 = Input(_BENCH2020_DIR + "sq1_benchmark_03_benchmark_comparison_2020.csv",
                    ("benchmark_id", "benchmark_value"), _P09F)
_ATTR_2020 = Input(_BENCH2020_DIR + "sq1_benchmark_04_attrition_2020.csv",
                   ("section", "description", "tracts"), _P09F)

# The unit map gives each 07b tract unit its county and its member 2020 tracts.
#: The 2024->2025 pass tree's analysis file: it holds the 2025 snapshot (H2 context).
_REPLICATION_PAIR = "2024_2025"       # the core_io.PAIR_YEARS key of the replication window
_NFIP_PASS = Input(f"pairs/{_REPLICATION_PAIR}/data/processed/"
                   f"{core_io.NFIP_ANALYSIS_FILENAME}", (), _P03)
_UNITS = Input(f"data/processed/tract_units_{min(YEARS)}_{max(YEARS)}.parquet",
               ("unit_id", "code", "nfip_code", "code_side", "is_merged", "county"), _P07B)

_SUMMARY = Input(f"output/tables/sq2/primary/{core_io.THRESHOLD_H3_SUMMARY_TABLE}", (), _P10T)
_HLS_SET = Input(f"output/tables/sq2/primary/{core_io.THRESHOLD_H3_HLS_SET_TABLE}",
                 ("tau_hat", "gamma_tilde", "xi_hat", "G", "B", "hls_set_low",
                  "hls_set_high", "hls_set_width_pp", "hls_n_components",
                  "hls_full_support", "hansen_set_low", "hansen_set_high",
                  "hansen_set_n_components", "hansen_set_failure_reason"), _P10T)
_HLS_GRID = Input(f"output/tables/sq2/primary/{core_io.THRESHOLD_H3_HLS_GRID_TABLE}",
                  ("gamma_j", "bootstrap_q95", "qlr_scaled"), _P10T)
_MANDATORY = Input("output/tables/sq2/diagnostics/hls_mandatory_points/"
                   f"{core_io.SQ2_HLS_MANDATORY_POINTS_TABLE}",
                   ("gamma", "kind"), "sq2_hls.py (Part B mandatory points)")

#: The two per-cell intermediates of 10, as project-relative path templates.
_PANEL_PATH_TMPL = f"data/processed/{core_io.THRESHOLD_H3_PANEL_FILENAME_TMPL}"
_LR_PROFILE_PATH_TMPL = f"data/processed/{core_io.THRESHOLD_H3_LR_PROFILE_FILENAME_TMPL}"

#: The regime panels of the drawn cell (FIAR x bivariate), one per outcome.
_PANEL = {
    "CER": Input(_PANEL_PATH_TMPL.format(stem="CER_FIAR_bivariate"), (), _P10T),
    "CDI": Input(_PANEL_PATH_TMPL.format(stem="CDI_FIAR_bivariate"), (), _P10T),
    "DII": Input(_PANEL_PATH_TMPL.format(stem="DII_FIAR_bivariate"), (), _P10T),
}

#: The twelve HLS cells, (outcome, threshold variable, specification), with
#: their Stage-2 SSE profiles.
_LR_PROFILE = {
    ("CER", "FIAR", "bivariate"):
        _LR_PROFILE_PATH_TMPL.format(stem="CER_FIAR_bivariate"),
    ("CER", "FIAR", "censoring_controls"):
        _LR_PROFILE_PATH_TMPL.format(stem="CER_FIAR_censoring_controls"),
    ("CDI", "FIAR", "bivariate"):
        _LR_PROFILE_PATH_TMPL.format(stem="CDI_FIAR_bivariate"),
    ("CDI", "FIAR", "censoring_controls"):
        _LR_PROFILE_PATH_TMPL.format(stem="CDI_FIAR_censoring_controls"),
    ("DII", "FIAR", "bivariate"):
        _LR_PROFILE_PATH_TMPL.format(stem="DII_FIAR_bivariate"),
    ("DII", "FIAR", "censoring_controls"):
        _LR_PROFILE_PATH_TMPL.format(stem="DII_FIAR_censoring_controls"),
    ("CER", "poverty", "bivariate"):
        _LR_PROFILE_PATH_TMPL.format(stem="CER_poverty_bivariate"),
    ("CER", "poverty", "censoring_controls"):
        _LR_PROFILE_PATH_TMPL.format(stem="CER_poverty_censoring_controls"),
    ("CDI", "poverty", "bivariate"):
        _LR_PROFILE_PATH_TMPL.format(stem="CDI_poverty_bivariate"),
    ("CDI", "poverty", "censoring_controls"):
        _LR_PROFILE_PATH_TMPL.format(stem="CDI_poverty_censoring_controls"),
    ("DII", "poverty", "bivariate"):
        _LR_PROFILE_PATH_TMPL.format(stem="DII_poverty_bivariate"),
    ("DII", "poverty", "censoring_controls"):
        _LR_PROFILE_PATH_TMPL.format(stem="DII_poverty_censoring_controls"),
}


def _unmatched(*columns: str) -> dict[str, Input]:
    """Return the unmatched-tracts input keyed "unmatched", with columns.

    Parameters
    ----------
    *columns : str
        Columns to declare.

    Returns
    -------
    dict of str to Input
        {"unmatched": the declared input}.
    """
    return {"unmatched": _cols(_UNMATCHED, *columns)}


FIGURES: tuple[Figure, ...] = (
    # ---------------- data: method figures (Appendices A and C) ------------
    Figure("nfip_sample_flow", "data",
           {"raw": _NFIP_RAW, "prefiltered": _NFIP_PRE, "analysis": _NFIP,
            "audit": _cols(_AUDIT, "year", "n_tracts_in_force_raw",
                           "n_policies_in_force_raw")},
           draw_nfip_sample_flow),
    Figure("attrition_waterfall", "data",
           {"audit": _AUDIT,
            **_unmatched("fips11", "year", "category", "n_policies")},
           draw_attrition_waterfall),

    # ---------------- sq1 --------------------------------------------------
    # Section 4.1 and Appendix D: the H1 benchmark comparison and the sample.
    Figure("fiar_benchmark_2016_2020_2024", "sq1",
           {key: _cols(inp, "benchmark_id", "benchmark_value", "year", "estimate", "ci_low",
                       "ci_high", "difference_percentage_points", "n_tracts",
                       "bootstrap_draws")
            for key, inp in (("bench_2020", _BENCH_2020), ("bench_2024", _BENCH))},
           draw_benchmark_timeline),
    Figure("h1_fiar_policies_by_band", "sq1",
           {"fiar_max": _cols(_FIAR_MAX, "FIAR_median", "n_policies"),
            "audit": _cols(_AUDIT, "year", "n_tracts", "n_policies")},
           draw_h1_policies_by_band),
    Figure("fiar_benchmark_2020_vs_2024", "sq1",
           {"fiar_2020": _FIAR_2020,
            "fiar_2024": _cols(_FIAR_MAX, "FIAR_median"),
            "comparison": _COMP_2020,
            "bench_2020": _BENCH_2020,
            "bench_2024": _cols(_BENCH, "benchmark_id", "benchmark_value"),
            "attrition": _ATTR_2020},
           draw_benchmark_2020_vs_2024),
    # Kept for the Choi et al. (2024) comparison planned for Appendix G.
    Figure("tract_corr_income_vs_fiar_choi", "sq1",
           _per_year("fiar", _cols(_FIAR, "fips11", "median_hh_income", "FIAR_mean")),
           functools.partial(draw_income_vs_fiar, fiar_col="FIAR_mean", color="darkorange",
                             pin_origin=False, panel_title_size=None, legend_size=9,
                             ylabel=f"{GL.label('FIAR_axis')}, {GL.label('premium_mean', False)}",
                             title=f"Tract-level correlation: {GL.label('income', False)} "
                                   f"vs the {GL.label('FIAR', False)}, mean premium\n"
                                   f"(B19013 × NFIP, one dot = one Census tract)")),
    Figure("tract_corr_income_vs_fiar_choi_by_contents", "sq1",
           _per_year("fiar", _cols(_FIAR, "fips11", "median_hh_income", "FIAR_mean",
                                   "share_with_contents")),
           functools.partial(draw_income_vs_fiar_by_contents, fiar_col="FIAR_mean",
                             ylabel=f"{GL.label('FIAR_axis')}, {GL.label('premium_mean', False)}",
                             title=f"Tract-level correlation: {GL.label('income', False)} "
                                   f"vs the {GL.label('FIAR', False)} (mean premium), by "
                                   f"contents cover")),

    # ---------------- sq2 --------------------------------------------------
    # Section 4.2: H2 context, universe totals and per-policy margins at three year-ends.
    Figure("h2_policies_and_coverage_2023_2025", "sq2", {"nfip": _NFIP_PASS},
           draw_h2_universe_totals),
    Figure("h2_per_policy_coverage_deductible_2023_2025", "sq2", {"nfip": _NFIP_PASS},
           draw_h2_per_policy),
    # Section 4.2 and Appendices E and G: the change indicators against FIAR and poverty.
    *(Figure(f"sq2_raw_by_{v.lower()}", "sq2",
             {**{f"panel_{o}": Input(
                     _PANEL_PATH_TMPL.format(stem=f"{o}_{v}_bivariate"),
                     ("unit_id", "fiar", "outcome_value", "threshold_variable"), _P10T)
                 for o in _SQ2T_OUTCOMES},
              "summary": _cols(_SUMMARY, "outcome", "threshold_variable", "specification",
                               "sample_definition", "tau_hat"),
              "hls_set": _cols(_HLS_SET, "hls_set_low", "hls_set_high",
                               "hls_n_components", "hls_full_support"),
              "units": _cols(_UNITS, "unit_id", "county", "is_merged")},
             functools.partial(draw_raw_relationship, variable=v))
      for v in RAW_VARIABLES),
    Figure("sq2_raw_zoom_by_fiar", "sq2",
           {**{f"panel_{o}": Input(
                   _PANEL_PATH_TMPL.format(stem=f"{o}_FIAR_bivariate"),
                   ("unit_id", "fiar", "outcome_value", "threshold_variable"), _P10T)
               for o in _SQ2T_OUTCOMES},
            "units": _cols(_UNITS, "unit_id", "county", "is_merged")},
           functools.partial(draw_raw_relationship_zoom, variable="FIAR")),
    # Section 4.2 and Appendix E: the fitted threshold model and the confidence sets.
    Figure("sq2t_regime_fits_primary", "sq2",
           {"summary": _cols(_SUMMARY, "intermediates_stem", "is_thesis_primary_cell",
                             "tau_hat_pct", "beta_below_per_0p1pp_fiar",
                             "beta_above_per_0p1pp_fiar"),
            **{f"panel_{o}": Input(_PANEL_PATH_TMPL.format(stem=_sq2t_primary_stem(o)),
                                   ("unit_id", "fiar", "fitted", "outcome_value",
                                    "regime_below", "alpha_below", "alpha_above",
                                    "beta_below", "beta_above", "tau_hat"), _P10T)
               for o in _SQ2T_OUTCOMES},
            "units": _cols(_UNITS, "unit_id", "county", "is_merged")},
           draw_regime_fits_primary),
    Figure("sq2t_fig2_cer_regime_level_shift", "sq2",
           {"summary": _cols(_SUMMARY, *SQ2T_FIG2_SUMMARY_COLUMNS),
            "panel_CER": _cols(_PANEL["CER"], "unit_id", "fiar", "fitted", "outcome_value",
                               "regime_below", "alpha_below", "alpha_above", "beta_below",
                               "beta_above", "tau_hat"),
            "units": _UNITS},
           draw_cer_regime_fit),
    Figure("sq2t_hls_sets_primary", "sq2",
           {**{f"lr_profile_{o}": Input(_LR_PROFILE[(o, _SQ2T_FIG_CANDIDATE,
                                                      SQ2T_PRIMARY_SPEC[o])],
                                        ("gamma", "sse"), _P10T) for o in _SQ2T_OUTCOMES},
            "hls_set": _HLS_SET, "hls_grid": _HLS_GRID, "mandatory": _MANDATORY,
            "summary": _cols(_SUMMARY, "n_tracts", "intermediates_stem",
                             "is_thesis_primary_cell")},
           draw_hls_sets_primary),
)


# #####################################################################
# 13  THE STAGE
# #####################################################################

def _abs(base_dir: str, rel: str) -> str:
    """Return the absolute path of a project-relative path.

    Parameters
    ----------
    base_dir : str
        Root to resolve under.
    rel : str
        Project-relative path with forward slashes.

    Returns
    -------
    str
        `rel` under `base_dir`; in a pass, a shared input
        (SHARED_INPUT_PREFIXES) resolves under the repository root instead.
    """
    if rel.startswith(SHARED_INPUT_PREFIXES) and not core_io.run_context().is_primary:
        base_dir = BASE_DIR
    return os.path.join(base_dir, *rel.split("/"))


def in_this_run(fig: "Figure") -> bool:
    """Check whether a figure is drawn in this run.

    Parameters
    ----------
    fig : Figure
        Registered figure.

    Returns
    -------
    bool
        True on the primary run; in a pass, True only for stems starting
        with PASS_FIGURE_PREFIXES.
    """
    return (core_io.run_context().is_primary
            or fig.stem.startswith(PASS_FIGURE_PREFIXES))


def stage_inputs(base_dir: str = RUN_ROOT) -> list[core_io.StageInput]:
    """Return every data file the figures of this run declare, once.

    Parameters
    ----------
    base_dir : str, default RUN_ROOT
        Root the inputs are resolved under.

    Returns
    -------
    list of core_io.StageInput
        All optional: a missing input stops only the figures that declare
        it. Source files (.py) are excluded, because git records code.
    """
    seen: dict[str, Input] = {}
    for fig in filter(in_this_run, FIGURES):
        for inp in fig.inputs.values():
            if not inp.path.endswith(".py") and inp.path not in seen:
                seen[inp.path] = inp
    return [core_io.StageInput(path=_abs(base_dir, p), produced_by=i.produced_by,
                               optional=True) for p, i in seen.items()]


def _tabular_columns(path: str) -> set[str]:
    """Return the column names of a CSV or parquet file without its rows.

    Parameters
    ----------
    path : str
        CSV or parquet file.

    Returns
    -------
    set of str
        Column names.
    """
    if path.endswith(".parquet"):
        import pyarrow.parquet as pq
        return set(pq.read_schema(path).names)
    return set(pd.read_csv(path, nrows=0, comment="#").columns)


def unmet_inputs(fig: Figure, base_dir: str, schemas: dict) -> "str | None":
    """Return why a figure cannot be drawn from what is on disk.

    Parameters
    ----------
    fig : Figure
        Registered figure.
    base_dir : str
        Root its inputs are under.
    schemas : dict
        Cache of column sets per input path, filled in place.

    Returns
    -------
    str or None
        The first reason (an absent input, then missing declared columns),
        or None when the figure can be drawn.
    """
    for inp in fig.inputs.values():
        if not os.path.exists(_abs(base_dir, inp.path)):
            return f"input absent: {inp.path} (produced by {inp.produced_by})"
    for inp in fig.inputs.values():
        if not inp.columns or not inp.path.endswith((".csv", ".parquet")):
            continue
        if inp.path not in schemas:
            schemas[inp.path] = _tabular_columns(_abs(base_dir, inp.path))
        missing = [c for c in inp.columns if c not in schemas[inp.path]]
        if missing:
            return f"{inp.path} lacks declared column(s) {', '.join(missing)}"
    return None


def run(base_dir: str = RUN_ROOT, *, force: bool = False, allow_stale: bool = False,
        allow_dirty: bool = False) -> int:
    """Draw every registered figure that can be drawn.

    Parameters
    ----------
    base_dir : str, default RUN_ROOT
        Root that inputs are read and figures written under.
    force : bool, default False
        Redraw existing PNGs.
    allow_stale : bool, default False
        Run over stale inputs; the manifest records them.
    allow_dirty : bool, default False
        Run on a dirty working tree.

    Returns
    -------
    int
        1 when a figure was not drawn for a reason outside
        BENIGN_NOT_DRAWN, else 0.

    Notes
    -----
    A draw that raises or writes no PNG is recorded as not drawn. The
    manifest is written when at least one figure was drawn.
    """
    started = time.time()
    # git lives at the repository root, not under a pass root.
    git = core_io.require_clean_working_tree(BASE_DIR, allow_dirty, SCRIPT)
    inputs = stage_inputs(base_dir)
    declared = core_io.validate_inputs(inputs, base_dir)
    stale = core_io.assert_inputs_not_stale(inputs, base_dir, allow_stale, SCRIPT)
    matplotlib.use("Agg")
    _apply_style()
    print(f"[{SCRIPT}] {len(FIGURES)} registered figures")

    drawn: dict[str, str] = {}
    not_drawn: dict[str, str] = {}
    schemas: dict = {}
    for fig in FIGURES:
        if not in_this_run(fig):
            not_drawn[fig.stem] = PASS_SKIPPED
            continue
        out = _abs(base_dir, fig.output)
        if os.path.exists(out) and not force:
            not_drawn[fig.stem] = EXISTS_NO_FORCE
            continue
        reason = unmet_inputs(fig, base_dir, schemas)
        if reason:
            not_drawn[fig.stem] = reason
            continue
        os.makedirs(os.path.dirname(out), exist_ok=True)
        before = os.path.getmtime(out) if os.path.exists(out) else None
        try:
            fig.draw({k: _abs(base_dir, i.path) for k, i in fig.inputs.items()}, out)
        except Exception as exc:          # recorded, and the exit code says so
            plt.close("all")
            not_drawn[fig.stem] = f"draw failed: {type(exc).__name__}: {exc}"
            print(f"  NOT DRAWN {fig.stem}: {not_drawn[fig.stem]}")
            continue
        if not os.path.exists(out) or os.path.getmtime(out) == before:
            not_drawn[fig.stem] = "draw returned without writing its PNG"
            continue
        drawn[fig.output] = core_io.sha256_file(out)

    manifest_rel = None
    if drawn:
        manifest = core_io.stage_manifest(
            analysis=ANALYSIS_NAME, script=SCRIPT, base_dir=base_dir,
            input_paths=[i.path for i in inputs], outputs=sorted(drawn),
            runtime_seconds=time.time() - started, git=git, seed=None,
            stale_inputs=stale,
            extra={
                "declared_inputs": declared,
                **core_io.primary_reads_extra([i.path for i in inputs
                                               if os.path.exists(i.path)]),
                "figures_drawn": {p: drawn[p] for p in sorted(drawn)},
                "figures_not_drawn": {s: not_drawn[s] for s in sorted(not_drawn)},
                "n_figures_registered": len(FIGURES),
                "figure_groups": {f.stem: f.group for f in FIGURES},
                "flags": {"force": force, "allow_stale": allow_stale,
                          "allow_dirty": allow_dirty},
            })
        manifest_rel = core_io.write_manifest(_abs(base_dir, MANIFEST_PATH), manifest,
                                              base_dir)

    print(f"  drawn {len(drawn)} of {len(FIGURES)}; not drawn {len(not_drawn)}")
    for stem in sorted(not_drawn):
        print(f"    {stem}: {not_drawn[stem]}")
    print(f"  manifest: {manifest_rel or 'not written (no figure drawn)'}")
    failed = [s for s, r in not_drawn.items() if r not in BENIGN_NOT_DRAWN]
    return 1 if failed else 0


def main(argv: "list[str] | None" = None) -> int:
    """Parse the command line and run the stage.

    Parameters
    ----------
    argv : list of str or None, optional
        Arguments; sys.argv when None.

    Returns
    -------
    int
        The exit code of `run`.
    """
    core_io.utf8_console()      # UTF-8 console, whatever the caller set
    parser = argparse.ArgumentParser(description=ANALYSIS_NAME)
    parser.add_argument("--force", action="store_true",
                        help="overwrite registered PNGs that already exist")
    parser.add_argument("--allow-stale", action="store_true",
                        help="run although a declared input is older than something "
                             "it derives from; the manifest records which")
    parser.add_argument("--allow-dirty", action="store_true",
                        help="run on a dirty working tree; such figures correspond to "
                             "no commit and must not be cited as reproducible from one")
    args = parser.parse_args(argv)
    return run(force=args.force, allow_stale=args.allow_stale, allow_dirty=args.allow_dirty)


def _counts() -> str:
    """Return the figure counts per group, appended to the module docstring.

    Returns
    -------
    str
        One indented line per group and a total line.
    """
    families = {getattr(f.draw, "func", f.draw).__name__ for f in FIGURES}
    lines = [f"    {g:<12} {sum(f.group == g for f in FIGURES):>3} figures" for g in GROUPS]
    lines.append(f"    {'total':<12} {len(FIGURES):>3} figures, {len(families)} draw functions")
    return "\n".join(lines) + "\n"


__doc__ = (__doc__ or "") + _counts()


if __name__ == "__main__":
    raise SystemExit(main())
