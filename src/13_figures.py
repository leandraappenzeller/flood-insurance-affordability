"""13_figures.py - the thesis figures for methods and data, SQ1 and SQ2

PURPOSE   Draws every registered figure from declared inputs, one function per
          figure family, everything else decided by one registry. Geography:
          every GEOID is padded, cut and joined through core_geo. C20: the
          CHANGE figures (09c's gradient, the SQ2 threshold figures) draw
          07b_tract_units.py's UNITS (a retired 2010 tract code carrying
          policies merged with its 2020 successors) and state their counts in
          units (of which k merged). The LEVEL figures (FIAR, ACS) are
          untouched. The sq2I_ change-indicator figures and the premium maps
          were removed on 2026-10-18 (they rested on 10_SQ2_indicators'
          24,520-unit aggregate, not the H2 samples of Section 3.4.2, and on
          the whole policy file without a snapshot date).
INPUTS    data/processed/fiar_tract_B19013_<year>.parquet  <- 09
          data/processed/fiar_unmatched_tracts_B19013.csv  <- 07
          data/processed/nfip_sfh_analysis.parquet  <- 03
          data/processed/nfip_sfh_primary.parquet  <- 00
          data/processed/sq1_benchmark_fiar_tract_<year>.parquet  <- 09f
          data/processed/threshold_h3_lr_profile_CDI_FIAR_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_lr_profile_CDI_FIAR_censoring_controls.parquet
              <- 10_SQ2_threshold
          data/processed/threshold_h3_lr_profile_CDI_poverty_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_lr_profile_CDI_poverty_censoring_controls.parquet
              <- 10_SQ2_threshold
          data/processed/threshold_h3_lr_profile_CER_FIAR_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_lr_profile_CER_FIAR_censoring_controls.parquet
              <- 10_SQ2_threshold
          data/processed/threshold_h3_lr_profile_CER_poverty_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_lr_profile_CER_poverty_censoring_controls.parquet
              <- 10_SQ2_threshold
          data/processed/threshold_h3_lr_profile_DII_FIAR_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_lr_profile_DII_FIAR_censoring_controls.parquet
              <- 10_SQ2_threshold
          data/processed/threshold_h3_lr_profile_DII_poverty_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_lr_profile_DII_poverty_censoring_controls.parquet
              <- 10_SQ2_threshold
          data/processed/threshold_h3_panel_CDI_FIAR_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_panel_CDI_FIAR_censoring_controls.parquet
              <- 10_SQ2_threshold
          data/processed/threshold_h3_panel_CDI_poverty_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_panel_CER_FIAR_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_panel_CER_poverty_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_panel_DII_FIAR_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/threshold_h3_panel_DII_FIAR_censoring_controls.parquet
              <- 10_SQ2_threshold
          data/processed/threshold_h3_panel_DII_poverty_bivariate.parquet  <- 10_SQ2_threshold
          data/processed/tract_units_<year>_<year>.parquet  <- 07b
          data/raw/FimaNfipPoliciesV2.parquet  <- manual download
          data/raw/acs_B17001_<year>.parquet  <- 04
          data/raw/acs_B19001_<year>.parquet  <- 04
          data/raw/acs_B19013_<year>.parquet  <- 04
          data/raw/acs_B25003_<year>.parquet  <- 04
          data/raw/acs_B25091_<year>.parquet  <- 04
          data/reference/cpi_u_reference.csv  <- reference
          output/tables/sq1/benchmark_<year>/sq1_benchmark_03_benchmark_comparison_<year>.csv
              <- 09f
          output/tables/sq1/benchmark_<year>/sq1_benchmark_04_attrition_<year>.csv  <- 09f
          output/tables/sq1/benchmark_<year>/sq1_benchmark_05_comparison_<year>_<year>.csv  <- 09f
          output/tables/sq1/primary/01_sample_and_rr2_audit.csv  <- 09
          output/tables/sq1/primary/03_benchmark_comparison_<year>.csv  <- 09
          output/tables/sq1/primary/05_context_change_<year>_<year>.csv  <- 09
          output/tables/sq1/primary/06_fiar_percentiles_by_year.csv  <- 09
          output/tables/sq1/primary/response/fiar_response_gradient.csv  <- 09c
          output/tables/sq1/robustness/r05_upper_tail_concentration.csv  <- 09b
          output/tables/sq2/diagnostics/hls_mandatory_points/sq2_hls_mandatory_points.csv
              <- sq2_hls
          output/tables/sq2/primary/threshold_h3_hbs.csv  <- 10_SQ2_threshold
          output/tables/sq2/primary/threshold_h3_hls_grid.csv  <- 10_SQ2_threshold
          output/tables/sq2/primary/threshold_h3_hls_set.csv  <- 10_SQ2_threshold
          output/tables/sq2/primary/threshold_h3_summary.csv  <- 10_SQ2_threshold
          output/tables/sq2/robustness/threshold_h3_hls_set_b999.csv  <- 10b
          output/tables/sq2/robustness/threshold_h3_robustness.csv  <- 10b
          pairs/2024_2025/data/processed/nfip_sfh_analysis.parquet  <- 03
            declared per figure in FIGURES (section 12)
OUTPUTS   output/figures/data/acs_mismatch_by_state_<year>.png
          output/figures/data/attrition_waterfall.png
          output/figures/data/free_and_clear_share_by_state_B25091.png
          output/figures/data/income_distribution_national.png
          output/figures/data/nfip_policies_per_tract_distribution.png
          output/figures/data/nfip_sample_flow.png
          output/figures/data/owner_occupied_share_by_state_B25003.png
          output/figures/data/poverty_share_by_state_B17001.png
          output/figures/data/tract_corr_owner_occupied_vs_free_and_clear.png
          output/figures/data/unmatched_tracts_by_cause_and_state.png
          output/figures/sq1/fiar_benchmark_<year>_<year>_<year>.png
          output/figures/sq1/fiar_benchmark_<year>_vs_<year>.png
          output/figures/sq1/fiar_benchmark_comparison.png
          output/figures/sq1/fiar_distribution_shift_<year>_<year>.png
          output/figures/sq1/fiar_response_CDI_CBO.png
          output/figures/sq1/fiar_response_CER_CBO.png
          output/figures/sq1/fiar_response_DII_CBO.png
          output/figures/sq1/fiar_upper_tail_concentration.png
          output/figures/sq1/h1_fiar_burden_lorenz.png
          output/figures/sq1/h1_fiar_distribution_vs_benchmarks.png
          output/figures/sq1/h1_fiar_policies_by_band.png
          output/figures/sq1/nfip_coverage_by_income_tercile.png
          output/figures/sq1/nfip_coverage_by_income_tercile_<year>.png
          output/figures/sq1/premium_and_income_<year>_<year>.png
          output/figures/sq1/premium_vs_income_linear.png
          output/figures/sq1/premium_vs_income_log.png
          output/figures/sq1/tract_corr_income_vs_fiar_choi.png
          output/figures/sq1/tract_corr_income_vs_fiar_choi_by_contents.png
          output/figures/sq1/tract_corr_income_vs_fiar_median.png
          output/figures/sq1/tract_corr_income_vs_fiar_median_by_contents.png
          output/figures/sq2/h2_per_policy_coverage_deductible_<year>_<year>.png
          output/figures/sq2/h2_policies_and_coverage_<year>_<year>.png
          output/figures/sq2/sq2_raw_by_fiar.png
          output/figures/sq2/sq2_raw_by_poverty.png
          output/figures/sq2/sq2_raw_zoom_by_fiar.png
          output/figures/sq2/sq2_raw_zoom_by_poverty.png
          output/figures/sq2/sq2t_fig1_hansen_lr_profile.png
          output/figures/sq2/sq2t_fig2_cer_regime_level_shift.png
          output/figures/sq2/sq2t_fig3_h3_sign_specification_artifact.png
          output/figures/sq2/sq2t_fig4_margin_consistency_at_cer_break.png
          output/figures/sq2/sq2t_fig5_household_burden_share_distribution.png
          output/figures/sq2/sq2t_fig6_hls_set_cdi_fiar_bivariate.png
          output/figures/sq2/sq2t_fig6_hls_set_cdi_fiar_censoring_controls.png
          output/figures/sq2/sq2t_fig6_hls_set_cdi_poverty_bivariate.png
          output/figures/sq2/sq2t_fig6_hls_set_cdi_poverty_censoring_controls.png
          output/figures/sq2/sq2t_fig6_hls_set_cer_fiar_bivariate.png
          output/figures/sq2/sq2t_fig6_hls_set_cer_fiar_censoring_controls.png
          output/figures/sq2/sq2t_fig6_hls_set_cer_poverty_bivariate.png
          output/figures/sq2/sq2t_fig6_hls_set_cer_poverty_censoring_controls.png
          output/figures/sq2/sq2t_fig6_hls_set_dii_fiar_bivariate.png
          output/figures/sq2/sq2t_fig6_hls_set_dii_fiar_censoring_controls.png
          output/figures/sq2/sq2t_fig6_hls_set_dii_poverty_bivariate.png
          output/figures/sq2/sq2t_fig6_hls_set_dii_poverty_censoring_controls.png
          output/figures/sq2/sq2t_fig6b_hls_set_cdi_fiar_censoring_controls_b999.png
          output/figures/sq2/sq2t_hls_sets_primary.png
          output/figures/sq2/sq2t_regime_fits_primary.png
          output/tables/provenance/figures_manifest.json
            output/figures/<group>/<stem>.png, group in GROUPS; the manifest records the sha256 of
            every PNG drawn and every registered figure not drawn, with the reason
RUN       python src/13_figures.py [--force] [--allow-stale] [--allow-dirty]
            --force        overwrite PNGs that already exist; without it an
                           existing PNG is left in place and recorded as not
                           drawn
            --allow-stale  run although a declared input is older than
                           something it derives from
                           (core_io.assert_inputs_not_stale)
            --allow-dirty  run on a dirty working tree; such figures
                           correspond to no commit
          A figure is drawn when every declared input exists and carries its
          declared columns. Every run that draws at least one figure writes the
          manifest. The exit code is 1 when any registered figure was not drawn
          for a reason other than "PNG exists and no --force".
CONTENTS  1 IMPORTS AND RUN CONTEXT                  SCRIPT
          2 STYLE                                    YEAR_COLORS
          3 REGISTRY TYPES                           Input
          4 LOADED DEFINITIONS                       sq2_threshold_module
          5 SHARED VOCABULARY                        B19001_BINS
          6 GEOMETRY HELPERS                         _CONUS_LON
          7 DATA FIGURES (group data)                draw_income_distribution_national
          8 SQ1 FIGURES (group sq1)                  draw_income_vs_fiar
          9 SQ2 HELPER: TRACT UNITS                  _units_merged
          10 SQ2 FIGURES: THE H3 THRESHOLD (sq2t_)   _sq2t_stem
          11 SQ2 FIGURES: RAW RELATIONSHIPS (sq2_raw_) RAW_VARIABLES
          12 THE REGISTRY                            _P03 .. FIGURES
          13 THE STAGE                               _abs .. main
          The draw functions follow registry order, except that section 11
          (sq2_raw_) sits after the HLS figures although the registry lists it
          before sq2t_fig5: raw_bins takes RAW_N_BINS as a default, so the move
          would move constants (ruled 2026-10-05: left).
CONTRACT  THE REGISTRY IS THE CONTRACT. FIGURES (section 12) holds one
          Figure(stem, group, inputs, draw) per figure: stem = the file name
          without extension; group = the output folder; inputs = {key:
          Input(repo path, declared columns, producing script)}; draw =
          draw_<family>(inputs, out_path), bound to its parameters. It alone
          decides where a figure is written and what it reads; stage_inputs(),
          the input checks, the manifest (sha256 per registered stem) and the
          tests (test_figures_registry, test_figures_full_run) all derive from
          it, and no draw function names a path. Appendix placement is a
          manuscript decision and is not a folder.
          PASS SELECTION: in a pass only stems starting with
          PASS_FIGURE_PREFIXES = ("fiar_response_", "sq2I_", "sq2t_",
          "sq2_raw_") are drawn; every other figure is recorded as
          PASS_SKIPPED.
          Text pins: '_SQ2T_FIG_CANDIDATE = "FIAR"' and
          '_SQ2T_FIG_SPEC = "bivariate"' (test_sq2_intermediates);
          "require_clean_working_tree(BASE_DIR, allow_dirty, SCRIPT)"
          (test_pass_safety); exactly three call sites of the in-force wrapper
          (test_in_force_single_definition); no path literal inside a function
          and no GEOID padding, slicing or joining outside core_geo
          (test_figures_registry, which scans this file's text, docstrings
          included); B19001_BINS assigned once.
          Importing this module reads no file, prints nothing and writes nothing.
REGISTER  CL-3.5; C20; PASS-1; CL-4.8; CL-4.10; F-69

COUNTS
------
Computed from FIGURES when the module is imported:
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
from matplotlib.gridspec import GridSpec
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
# The data and output root. Equal to BASE_DIR on the primary pass; under the
# 2024->2025 pass (PASS-1, R3) pairs/2024_2025, where the pass's figures and
# figures manifest are written.
RUN_ROOT: str = core_io.run_root()
YEARS: list[int] = list(core_io.run_context().years)

FIGURE_ROOT = "output/figures"
MANIFEST_PATH = "output/tables/provenance/figures_manifest.json"
GROUPS: tuple[str, ...] = ("sq1", "sq2", "casestudies", "data")
DPI = 150

#: The reason recorded for a PNG left in place. The only not-drawn reason that
#: does not make the exit code 1.
EXISTS_NO_FORCE = "PNG exists and --force not given"

#: PASS-1 (R3/R4): what a pass draws - the change-outcome figures only. Every
#: other figure is a level or SQ1 figure of the primary run; a pass records it
#: as not drawn with PASS_SKIPPED, which does not make the exit code 1.
PASS_FIGURE_PREFIXES: tuple[str, ...] = ("fiar_response_", "sq2I_", "sq2t_", "sq2_raw_")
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
# The text sizes by role are labels.STYLE_* (D4.2).

# Okabe-Ito blue and orange: distinguishable under the common colour-vision
# deficiencies and in greyscale. 2025 (the PASS-1 pass's later year) takes the
# Okabe-Ito bluish green, so 2024 keeps its orange in both runs. 2020 (the
# SQ1-2020 benchmark, 09f) takes the Okabe-Ito reddish purple, which none of
# the others uses and which sits apart from 2024's orange.
YEAR_COLORS: dict[int, str] = {2020: "#CC79A7", 2023: "#0072B2", 2024: "#E69F00",
                               2025: "#009E73"}

# Red -> amber -> green, low to high. The tercile is always also written out in
# words, so hue is never the only channel.
TERCILE_COLORS: dict[str, str] = {"low": "#C62828", "medium": "#EF9A4D",
                                  "high": "#2E7D32"}

# One colour per change-indicator margin, keyed by the short margin name.
MARGIN_COLORS: dict[str, str] = {"CER": "#1f4e79", "CDI": "#c0392b",
                                 "DII": "#2E7D32"}


def _apply_style() -> None:
    """The rcParams defaults every figure inherits. Called once, from run()."""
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
    """YEAR_COLORS[year], failing loudly on a year nobody has given a colour.

    *year* is the year. Returns the colour; raises KeyError on an unknown year."""
    try:
        return YEAR_COLORS[int(year)]
    except KeyError:
        raise KeyError(f"No colour is assigned to analysis year {year}; add it "
                       f"to YEAR_COLORS.") from None


def _save(fig, out_path: str, tight: bool = True) -> None:
    """The one save: PNG at DPI, then close."""
    fig.savefig(out_path, dpi=DPI, bbox_inches="tight" if tight else None)
    plt.close(fig)
    print(f"Saved: {core_io.project_relative(out_path, BASE_DIR)}")


def _footnote(fig, text: str, y: float = 0.005, fontsize: float = 8.0,
              va: str = "bottom", **kw) -> float:
    """A footnote or subtitle wrapped to the figure width, centred at *y*.
    Returns its height as a figure fraction, for a tight_layout rect."""
    wrapped = GL.wrap(text, fig.get_figwidth(), fontsize)
    fig.text(0.5, y, wrapped, ha="center", va=va, fontsize=fontsize, **kw)
    return GL.text_height(wrapped, fig.get_figheight(), fontsize)


def _caption_note(note: str) -> None:
    """Thesis figures carry no figure title and no in-figure note: the thesis
    caption does, in the text's own type (author ruling 2026-10-20; drawn
    titles scaled to different sizes with the figures' widths). The note is
    printed instead, so the caption can be written from the numbers the figure
    was drawn with. Panel titles of multi-panel figures stay."""
    print("  caption note: " + " ".join(note.split()))


def _assert_drawn(figure: str, label: str, drawn: float, artefact: float,
                  tol: float = 1e-9) -> None:
    """Refuse to save a figure whose printed number disagrees with its source.

    *tol* is absolute and matches the decimals the label shows.
    """
    if not (np.isfinite(drawn) and np.isfinite(artefact)):
        raise AssertionError(f"{figure}: {label} is not finite (drawn={drawn!r}, "
                             f"artefact={artefact!r}).")
    if abs(float(drawn) - float(artefact)) > tol:
        raise AssertionError(f"{figure}: the image would show {label} = {drawn!r}, "
                             f"but its artefact says {artefact!r} "
                             f"(tolerance {tol!r}).")


def _format_p(p: float) -> str:
    """p to three decimals, or 'p < 0.001'."""
    return "p < 0.001" if p < 0.001 else f"p = {p:.3f}"


def _finite_max(values) -> float:
    """np.nanmax, or NaN without a RuntimeWarning when nothing is finite."""
    a = np.asarray(values, dtype=float)
    return float(np.nanmax(a)) if np.isfinite(a).any() else float("nan")


def _finite_percentile(values, q: float) -> float:
    """np.nanpercentile, or NaN without a RuntimeWarning when nothing is finite."""
    a = np.asarray(values, dtype=float)
    return float(np.nanpercentile(a, q)) if np.isfinite(a).any() else float("nan")


# #####################################################################
# 3  REGISTRY TYPES
# #####################################################################

@dataclass(frozen=True)
class Input:
    """One file a figure reads: repo-relative path, the columns it reads (empty
    when the file is not tabular or is read whole), and the script that
    produces it."""
    path: str
    columns: tuple[str, ...] = ()
    produced_by: str = ""


@dataclass(frozen=True)
class Figure:
    stem: str
    group: str
    inputs: Mapping[str, Input]
    draw: Callable[[dict, str], None]

    @property
    def output(self) -> str:
        """The figure's PNG, project-relative: FIGURE_ROOT/<group>/<stem>.png."""
        return "/".join((FIGURE_ROOT, self.group, self.stem + ".png"))


def _cols(inp: Input, *columns: str) -> Input:
    """*inp* declaring *columns*."""
    return replace(inp, columns=tuple(columns))


def _per_year(key: str, inp: Input, years=None) -> dict[str, Input]:
    """{key_<year>: inp with {year} filled} for every year in *years*."""
    return {f"{key}_{y}": replace(inp, path=inp.path.format(year=y))
            for y in (YEARS if years is None else years)}


# #####################################################################
# 4  LOADED DEFINITIONS (code, not data; loaded on first use)
# #####################################################################

@functools.cache
def _match_module():
    """07_acs_nfip_match.py, for its in-force predicate."""
    return core_io.load_sibling("07_acs_nfip_match.py", "_acsnfip_match_for_figures")


@functools.cache
def sq2_threshold_module():
    """10_SQ2_threshold.py, for its verdict string, alpha and cell stems.

    Through core_io.load_sibling. No argument; returns the module."""
    return core_io.load_sibling("10_SQ2_threshold.py", "_sq2_threshold_for_figures")


@functools.cache
def _hls_module():
    """sq2_hls.py, for the accepted-set component rule."""
    return core_io.load_sibling("sq2_hls.py", "_sq2_hls_for_figures")


def _n_draws(frame: pd.DataFrame) -> int:
    """The bootstrap draw count a producer recorded in its own table (the
    county block bootstrap of 09 / 09b), for labels.ci("county_block_bootstrap")."""
    return int(pd.to_numeric(frame["bootstrap_draws"], errors="coerce").max())


def _cell_display(cell: tuple[str, str, str]) -> tuple[str, str, str]:
    """A threshold cell (outcome, threshold variable, specification) in glossary
    words, for titles and axes only: the tuple itself stays the selection key."""
    outcome, variable, spec = cell
    return (GL.label(outcome, False) if outcome in GL.LABEL else outcome,
            GL.label(RAW_VARIABLES[variable], False) if variable in RAW_VARIABLES else variable,
            GL.label(f"spec_{spec}") if f"spec_{spec}" in GL.LABEL else spec)


def h3_verdict_insufficient() -> str:
    """The producer's own INSUFFICIENT verdict string.

    No argument. Returns the string."""
    return sq2_threshold_module().H3_VERDICT_INSUFFICIENT


# #####################################################################
# 5  SHARED VOCABULARY
# #####################################################################

# B19001 income bins, in order, with display labels.
B19001_BINS = {
    "hh_lt10k":     "<10k",
    "hh_10k_15k":   "10-15k",
    "hh_15k_20k":   "15-20k",
    "hh_20k_25k":   "20-25k",
    "hh_25k_30k":   "25-30k",
    "hh_30k_35k":   "30-35k",
    "hh_35k_40k":   "35-40k",
    "hh_40k_45k":   "40-45k",
    "hh_45k_50k":   "45-50k",
    "hh_50k_60k":   "50-60k",
    "hh_60k_75k":   "60-75k",
    "hh_75k_100k":  "75-100k",
    "hh_100k_125k": "100-125k",
    "hh_125k_150k": "125-150k",
    "hh_150k_200k": "150-200k",
    "hh_200k_plus": "200k+",
}

# Unmatched-tract categories written by 07_acs_nfip_match: legend label and
# colour. The three vintage outcomes are not interchangeable: reconstructed,
# excluded because a successor is shared (a refusal to allocate), and excluded
# because successor ACS data are missing. "vintage" is the pre-rescue label a
# legacy CSV carries.
UNMATCHED_CATEGORY_STYLE: dict[str, tuple[str, str]] = {
    "vintage_rescued":             ("Vintage mismatch — reconstructed "
                                    "(exact partition)",            "#6aaed6"),
    "vintage_requires_allocation": ("Vintage mismatch — excluded "
                                    "(successor shared; allocation "
                                    "required)",                    "#9e9ac8"),
    "vintage_unrescued":           ("Vintage mismatch — successor ACS "
                                    "unavailable",                  "#c6dbef"),
    "suppressed":                  ("ACS income suppressed",        "#31a354"),
    "ct_reorg":                    ("CT county reorganisation",     "#e6550d"),
    "territory":                   ("US territory — no ACS tract income",
                                                                    "#969696"),
    "other":                       ("Other / unexplained",          "#d1d1d1"),
    "vintage":                     ("Vintage mismatch — legacy pre-rescue "
                                    "category",                     "#1a4878"),
}

#: Display order; vintage outcomes adjacent, recovery first.
UNMATCHED_CATEGORY_ORDER: tuple[str, ...] = (
    "vintage_rescued", "vintage_requires_allocation", "vintage_unrescued",
    "vintage", "suppressed", "ct_reorg", "territory", "other")

#: Every label a vintage tract can carry.
UNMATCHED_VINTAGE_FAMILY: tuple[str, ...] = (
    "vintage", "vintage_rescued", "vintage_requires_allocation",
    "vintage_unrescued")


def assert_unmatched_categories_supported(observed, source_path: str) -> None:
    """Refuse a category this file does not style, instead of dropping it.

    *observed* are the categories in the input, *source_path* names the input in the
    error. Raises ValueError on a category missing from UNMATCHED_CATEGORY_STYLE;
    returns nothing."""
    unknown = sorted(set(observed) - set(UNMATCHED_CATEGORY_STYLE))
    if unknown:
        raise ValueError(
            "unmatched-tract category not supported by this figure: "
            + ", ".join(repr(u) for u in unknown)
            + " (input " + source_path + "). Add it to UNMATCHED_CATEGORY_STYLE "
              "and UNMATCHED_CATEGORY_ORDER.")


# sq2t Figure 3: one row per robustness variant, in 10b_SQ2_robustness's own
# order. The list is the producer's: the figure refuses a variant set that
# differs from the artefact's.
_SQ2T_VARIANT_ORDER: tuple[str, ...] = (
    "primary", "choi_fiar", "regime_floor_0.025", "regime_floor_0.10",
    "trim_0.15_legacy", "imposed_cer_tau", "building_only", "combined_deductible")
# A variant that varies some outcomes only (SQ2-DED): its other panels carry no row.
_SQ2T_VARIANT_OUTCOMES: dict[str, tuple[str, ...]] = {"combined_deductible": ("DII",)}
# Rows that equal the primary by construction: drawn grey, not counted.
_SQ2T_EQUALS_PRIMARY: frozenset[tuple[str, str]] = frozenset(
    {("imposed_cer_tau", "CER"), ("building_only", "DII")})

_SQ2T_VARIANT_LABEL: dict[str, str] = {
    "primary":            "primary  ★\n(bivariate, equal-tract, CBO)",
    "choi_fiar":          f"Choi {GL.abbr('FIAR')}\n({GL.label('premium_mean', False)} / "
                          f"income)",
    "regime_floor_0.025": "floor 2.5%\n(looser grid)",
    "regime_floor_0.10":  "floor 10%\n(tighter grid)",
    "trim_0.15_legacy":   "trim 15% (retired)\n(pre-D-B rule)",
    "imposed_cer_tau":    f"{GL.abbr('CER')}'s {GL.TAU_HAT} imposed\n(no own break)",
    "building_only":      f"building only\n({GL.abbr('CDI')} on building cover)",
    "combined_deductible": f"combined deductible\n({GL.abbr('DII')}: building + "
                           f"contents)",
}

_SQ2T_OUTCOMES: tuple[str, ...] = ("CER", "CDI", "DII")

# The regime-fit panels draw the FIAR BIVARIATE cell: in a controlled fit the
# fitted values carry the control contribution and would not lie on the drawn
# line. For CDI and DII that is not the thesis primary (the controlled cell in
# the tables); it stays so until the controlled regime fit at control means
# (threshold_h3_control_means.csv) is implemented.
_SQ2T_FIG_CANDIDATE = "FIAR"
_SQ2T_FIG_SPEC = "bivariate"

#: outcome -> its glossary name (the abbreviation in parentheses: first mention).
_SQ2T_MARGIN: dict[str, str] = {o: GL.label(o, False) for o in ("CER", "CDI", "DII")}
_SQ2T_TERCILE_LABEL: dict[str, str] = {"low": GL.label("tercile_low"),
                                       "medium": GL.label("tercile_middle"),
                                       "high": GL.label("tercile_high")}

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
SQ2T_FIG3_SUBTITLE: str = (
    f"β₂ − β₁ under every variant of the 10b robustness battery (threshold variable: "
    f"the {GL.label('FIAR', False)}); whiskers: "
    f"{GL.ci('hc0')}, on the same contrast the one-sided test uses. ★ = the "
    f"pre-registered primary, fixed before estimation; every other row is "
    f"disclosure, not a candidate headline. Hypothesis tested: H3.")
SQ2T_FIG4_SUMMARY_COLUMNS: tuple[str, ...] = (
    "outcome", "intermediates_stem", "tau_hat", "outcome_h3_verdict",
    "threshold_supported", "pattern_label",
    "beta_below_per_0p1pp_fiar", "beta_above_per_0p1pp_fiar",
)
SQ2T_FIG4_STRIP_XLABEL: str = (
    f"Estimated threshold {GL.TAU_HAT} — point estimate, no interval drawn  —  "
    f"{GL.label('FIAR')}")
SQ2T_FIG4_STRIP_TITLE: str = (
    f"Three point estimates read against {GL.abbr('CER')}'s {GL.TAU_HAT} (dash-dot); "
    f"proximity is descriptive, not a test of a common break")


# #####################################################################
# 6  GEOMETRY HELPERS (pure; the caller passes the declared file)
# #####################################################################
_CONUS_LON, _CONUS_LAT = (-125.0, -66.5), (24.0, 49.5)
# AK, HI and the territories: outside every CONUS window.
_NONCONTIG_FIPS: tuple[str, ...] = ("02", "15", "60", "66", "69", "72", "78")


def _albers(lon, lat):
    """Albers equal-area conic for the contiguous US."""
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
    """Exterior rings of a GeoJSON Polygon/MultiPolygon as coordinate lists."""
    t, cs = geom["type"], geom["coordinates"]
    if t == "Polygon":
        return [cs[0]]
    if t == "MultiPolygon":
        return [poly[0] for poly in cs]
    return []


def _load_json(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _read_tract_shapes(shp_path: str):
    """(bbox, [(tract GEOID, [ring, ...]), ...]) from a Census tract shapefile.

    One entry per record; a ring is its list of (lon, lat) points and only
    rings of three or more points are kept.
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

def draw_income_distribution_national(inputs: dict, out_path: str) -> None:
    """B19001 national household income distribution, one bar set per year.

    *inputs* maps each of the figure's declared inputs to its absolute path,
    *out_path* is the PNG written. Reads b19001_<year> per year. Returns nothing."""
    bin_cols = list(B19001_BINS.keys())
    bar_width = 0.8 / len(YEARS)
    x = range(len(bin_cols))

    fig, ax = plt.subplots(figsize=(10, 6))
    for i, year in enumerate(YEARS):
        b19001 = pd.read_parquet(inputs[f"b19001_{year}"], columns=bin_cols)
        bin_totals = b19001[bin_cols].sum()
        offset = (i - (len(YEARS) - 1) / 2) * bar_width
        # Millions of households: the unscaled axis read "10000000".
        ax.bar([xi + offset for xi in x], bin_totals.to_numpy(dtype=float) / 1e6,
               width=bar_width, label=str(year), color=year_color(year))

    ax.set_xticks(list(x))
    ax.set_xticklabels(list(B19001_BINS.values()), rotation=45, ha="right")
    ax.set_xlabel("Household income bracket (USD)")
    ax.set_ylabel("Number of households (millions)")
    ax.set_title("B19001: National household income distribution")
    ax.legend(title="Analysis year")
    fig.tight_layout()
    _save(fig, out_path, tight=False)


def draw_state_share_bars(inputs: dict, out_path: str, *, table: str,
                          total: str, part: str, xlabel: str, title: str) -> None:
    """part / total summed per state, one bar per year, sorted on the last year.

    *inputs* maps each of the figure's declared inputs to its absolute path,
    *out_path* is the PNG written. *table* names the inputs (<table>_<year>),
    *total* and *part* the two summed columns, *xlabel* and *title* the figure's
    text. Returns nothing."""
    state_ratios = {}
    for year in YEARS:
        df = pd.read_parquet(inputs[f"{table}_{year}"],
                             columns=["state_abbr", total, part])
        state_totals = df.groupby("state_abbr")[[total, part]].sum()
        state_ratios[year] = state_totals[part] / state_totals[total]

    ratio_df = pd.DataFrame(state_ratios)
    ratio_df = ratio_df.sort_values(by=[ratio_df.columns[-1]])

    bar_height = 0.8 / len(YEARS)
    y = range(len(ratio_df))
    fig, ax = plt.subplots(figsize=(8, 14))
    for i, year in enumerate(YEARS):
        offset = (i - (len(YEARS) - 1) / 2) * bar_height
        ax.barh([yi + offset for yi in y], ratio_df[year].to_numpy(dtype=float),
                height=bar_height, label=str(year), color=year_color(year))

    ax.set_yticks(list(y))
    ax.set_yticklabels(ratio_df.index.tolist())
    ax.set_xlim(0, 1)
    # the ratio is a share; its ticks read in percent, as the labels say
    ax.xaxis.set_major_formatter(mticker.PercentFormatter(xmax=1.0, decimals=0))
    ax.set_xlabel(xlabel)
    ax.set_ylabel("State")
    ax.set_title(title)
    ax.legend(title="Analysis year")
    fig.tight_layout()
    _save(fig, out_path, tight=False)


def draw_owner_vs_free_and_clear(inputs: dict, out_path: str) -> None:
    """Tract share of households owning their home against the share of
    owner-occupied units without a mortgage, one panel per year."""
    fig, axes = plt.subplots(1, len(YEARS), figsize=(6 * len(YEARS), 6), sharey=True)
    if len(YEARS) == 1:
        axes = [axes]

    for ax, year in zip(axes, YEARS, strict=False):
        b25003 = pd.read_parquet(inputs[f"b25003_{year}"],
                                 columns=["fips11", "tenure_total", "owner_occupied"])
        b25091 = pd.read_parquet(inputs[f"b25091_{year}"],
                                 columns=["fips11", "owner_units_total", "without_mortgage"])
        df = core_geo.join_tracts(b25003, b25091, on="fips11")
        df = df.dropna(subset=["tenure_total", "owner_occupied", "owner_units_total",
                               "without_mortgage"])
        df = df[(df["tenure_total"] > 0) & (df["owner_units_total"] > 0)]
        df["owner_rate"] = df["owner_occupied"] / df["tenure_total"]
        df["fnc_rate"] = df["without_mortgage"] / df["owner_units_total"]
        df = df[df["owner_rate"].between(0, 1) & df["fnc_rate"].between(0, 1)]

        corr = df[["owner_rate", "fnc_rate"]].corr().iloc[0, 1]
        ax.scatter(df["owner_rate"], df["fnc_rate"], alpha=0.08, s=3, rasterized=True,
                   color="steelblue")
        m, b = np.polyfit(df["owner_rate"], df["fnc_rate"], 1)
        x_range = np.array([0.0, 1.0])
        ax.plot(x_range, m * x_range + b, color="red", linewidth=1.5,
                label=f"OLS  r = {corr:.2f}")
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.set_xlabel(GL.label("owner_occupancy"))
        ax.set_title(f"ACS {year}")
        ax.legend(loc="upper left")

    axes[0].set_ylabel(GL.cap(GL.label("free_and_clear", False)))
    fig.suptitle(f"Tract-level correlation: {GL.label('owner_occupancy', False)} vs. "
                 f"{GL.label('free_and_clear', False)}\n"
                 "(B25003 × B25091, one dot = one Census tract)", y=1.02)
    fig.tight_layout()
    _save(fig, out_path)


def draw_policies_per_tract(inputs: dict, out_path: str) -> None:
    """In-force policies per tract before the policy floor, with the floor and
    two alternative thresholds marked; one panel per year."""
    thresholds = [3, 5, 10]
    thresh_colors = ["#d62728", "#2ca02c", "#9467bd"]
    individual_max = 20        # bars 1-20, then 21-50 and 51+ grouped
    path_sql = inputs["nfip"].replace("\\", "/")

    counts_by_year: dict[int, np.ndarray] = {}
    for year in YEARS:
        con = duckdb.connect()
        df = con.execute(f"""
        SELECT COUNT(*) AS n_policies
        FROM read_parquet('{path_sql}')
        WHERE {_match_module().in_force_sql_checked(year)}
        GROUP BY censusTract
        ORDER BY censusTract
    """).df()
        con.close()
        counts_by_year[year] = df["n_policies"].to_numpy(dtype=int)

    fig, axes = plt.subplots(1, len(YEARS), figsize=(8 * len(YEARS), 5), sharey=True)
    if len(YEARS) == 1:
        axes = [axes]

    for ax, year in zip(axes, YEARS, strict=False):
        n = counts_by_year[year]
        bar_counts = [int((n == v).sum()) for v in range(1, individual_max + 1)]
        bar_counts += [int(((n > individual_max) & (n <= 50)).sum())]
        bar_counts += [int((n > 50).sum())]
        ax.bar(list(range(len(bar_counts))), bar_counts, color=year_color(year),
               alpha=0.75, width=0.8)
        y_top = max(bar_counts)

        for thresh, lc in zip(thresholds, thresh_colors, strict=False):
            # The line sits at the left edge of the bar for `thresh` policies.
            x_cut = thresh - 1.5
            pct_tracts = 100.0 * float((n >= thresh).sum()) / float(len(n))
            pct_policies = 100.0 * float(n[n >= thresh].sum()) / float(n.sum())
            is_current = (thresh == MIN_POLICIES_PER_TRACT)
            ax.axvline(x=x_cut, color=lc, linestyle="-" if is_current else "--",
                       linewidth=2.0 if is_current else 1.4)
            label = (f"≥{thresh}{'*' if is_current else ''}\n"
                     f"{pct_tracts:.0f}% tracts\n"
                     f"{pct_policies:.0f}% policies")
            ax.text(x_cut + 0.15, y_top * 0.99, label, color=lc, fontsize=7.5,
                    va="top", linespacing=1.35)

        ax.set_xticks([0, 4, 9, 14, 19, 20, 21])
        ax.set_xticklabels(["1", "5", "10", "15", "20", "21–50", "51+"],
                           rotation=30, ha="right")
        ax.set_xlabel(f"NFIP {GL.label('policies_in_force')} per tract")
        ax.set_title(f"{year} — {len(n):,} tracts, {int(n.sum()):,} policies")

    axes[0].set_ylabel("Number of tracts")
    fig.suptitle("Distribution of in-force NFIP policies per census tract (pre-filter)\n"
                 f"* = current {GL.label('policy_floor', False)} "
                 f"({MIN_POLICIES_PER_TRACT})  |  dashed = alternative thresholds",
                 y=1.02)
    fig.tight_layout()
    _save(fig, out_path)


def draw_acs_mismatch_by_state(inputs: dict, out_path: str, *, year: int) -> None:
    """Step D ACS-unmatched tracts per state in *year*, stacked by cause.

    *inputs* maps each of the figure's declared inputs to its absolute path,
    *out_path* is the PNG written. Reads the unmatched input; an unknown category
    raises (assert_unmatched_categories_supported). Returns nothing."""
    df_unmatched = pd.read_csv(inputs["unmatched"])
    # Before the reindex below, which would silently drop an unknown category.
    assert_unmatched_categories_supported(df_unmatched["category"], inputs["unmatched"])
    order = list(UNMATCHED_CATEGORY_ORDER)

    df_year = df_unmatched[df_unmatched["year"] == year]
    pivot = (df_year.groupby(["propertyState", "category"])["fips11"].count()
             .unstack(fill_value=0).reindex(columns=order, fill_value=0))
    pivot["total"] = pivot.sum(axis=1)
    pivot = pivot.sort_values("total")

    fig, ax = plt.subplots(figsize=(8, 14))
    y = list(range(len(pivot)))
    left = np.zeros(len(pivot))
    for cat in order:
        values = pivot[cat].to_numpy(dtype=float)
        if values.sum() == 0:
            continue
        label, color = UNMATCHED_CATEGORY_STYLE[cat]
        ax.barh(y, values, left=left, height=0.8, label=label, color=color)
        left += values

    ax.set_yticks(y)
    ax.set_yticklabels(pivot.index.tolist())
    ax.set_xlabel("Number of tracts with no ACS match (Step D, 07_acs_nfip_match.py)")
    ax.set_ylabel("State")
    ax.set_title(f"ACS mismatch by state, {year} — {int(pivot['total'].sum()):,} tracts total")
    ax.legend(title="Cause", loc="lower right")
    fig.tight_layout()
    _save(fig, out_path)


def draw_attrition_waterfall(inputs: dict, out_path: str) -> None:
    """Tract counts from the census tracts with policies in force to the analysis
    sample, twin bars per year, with the policies on retired 2010 codes as an
    inset (Appendix C). A step that removes nothing in any year (the Connecticut
    renaming, by construction) is computed and asserted but not drawn."""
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
    ax_in.set_title(f"Policies in force on\nretired 2010 codes\n({len(stable_fips):,} census tracts\nin both years)",
                    fontsize=7, loc="left")
    ax_in.spines[["top", "right"]].set_visible(False)
    ax_in.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.0f}k"))
    ax_in.tick_params(labelsize=7)
    ax_in.grid(axis="y", lw=0.4, alpha=0.35)
    for bi, (yv, col) in enumerate(zip(ib, ic, strict=False)):
        ax_in.text(bi, yv + max(ib) * 0.03, f"{yv:.0f}k", ha="center", va="bottom",
                   fontsize=7.5, color=col, fontweight="bold")
    ax_in.set_ylim(0, max(ib) * 1.20)
    _caption_note(f"Census tracts with policies in force: "
                  + "; ".join(f"{y}: {att[y]['n_raw']:,} -> {att[y]['n_final']:,}" for y in YEARS)
                  + f". Inset: policies in force on the {len(stable_fips):,} retired codes "
                  + "present in both years, "
                  + " -> ".join(f"{inset_pol[y]:,}" for y in YEARS) + ".")
    _save(fig, out_path)


def draw_nfip_sample_flow(inputs: dict, out_path: str) -> None:
    """The NFIP sample construction as a flow diagram (Appendix A): the raw
    extract, stage 00's two pre-filters, stage 03's 26 quality filters, the
    analysis file and stage 07's year-end snapshots, with the records each
    step removes. Every count is read from its artefact (row counts from the
    parquet footers, the snapshots from 09's audit table); the figure states
    no number of its own."""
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
    for x, yr in zip((2, 48), (y0, y1)):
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


def draw_unmatched_by_cause_and_state(inputs: dict, out_path: str) -> None:
    """Step D unmatched tracts per state and cause, both years summed: absolute
    counts and composition. Fully rescued states fold into one row."""
    df_unmatched = pd.read_csv(inputs["unmatched"])
    assert_unmatched_categories_supported(df_unmatched["category"], inputs["unmatched"])
    order = list(UNMATCHED_CATEGORY_ORDER)

    cats_present = [c for c in order if c in df_unmatched["category"].unique()]
    piv = (df_unmatched.groupby(["propertyState", "category"])["fips11"].count()
           .unstack(fill_value=0).reindex(columns=cats_present, fill_value=0))
    piv = piv[piv.sum(axis=1) > 0].copy()

    # A state whose unmatched tracts are all vintage_rescued lost nothing net.
    share_fm = piv.div(piv.sum(axis=1), axis=0) * 100
    fully_matched = share_fm.get("vintage_rescued", pd.Series(0.0, index=piv.index)) >= 99.999
    fm_states = list(piv.index[fully_matched])
    agg_label = None
    if fm_states:
        agg_row = piv.loc[fm_states].sum(axis=0)
        piv = piv.loc[~fully_matched].copy()
        agg_label = f"{len(fm_states)} states, fully rescued (100%)"
        piv.loc[agg_label] = agg_row

    # Territories at the bottom; within each block, most-affected states on top;
    # the aggregate row just above the territory divider.
    piv["_vt"] = piv.get("vintage", pd.Series(0, index=piv.index)) \
        + piv.get("vintage_rescued", pd.Series(0, index=piv.index))
    piv["_ter"] = (piv.get("territory", pd.Series(0, index=piv.index)) > 0).astype(int)
    if agg_label is not None:
        piv.loc[agg_label, "_vt"] = -1.0
    piv = piv.sort_values(["_ter", "_vt"], ascending=[False, True])
    piv = piv.drop(columns=["_vt", "_ter"])

    piv_pct = piv.div(piv.sum(axis=1), axis=0) * 100
    row_tot = piv.sum(axis=1).to_numpy(dtype=float)
    states = list(piv.index)
    n_rows = len(piv)
    bh = 0.65
    max_abs = float(row_tot.max())

    fig, (ax_abs, ax_pct) = plt.subplots(1, 2, figsize=(15, max(7, n_rows * 0.36)),
                                         sharey=True, gridspec_kw={"width_ratios": [3, 2]})
    fig.subplots_adjust(wspace=0.04)
    for ax, dat in [(ax_abs, piv), (ax_pct, piv_pct)]:
        lft = np.zeros(n_rows)
        for c in cats_present:
            v = dat[c].to_numpy(dtype=float)
            if v.sum() == 0:
                continue
            label, color = UNMATCHED_CATEGORY_STYLE[c]
            ax.barh(range(n_rows), v, left=lft, height=bh, color=color, label=label)
            lft = lft + v
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(axis="y", length=0)
        ax.grid(axis="x", lw=0.4, alpha=0.30, color="gray")

    ax_abs.set_xlim(0, max_abs * 1.24)
    ax_abs.set_xlabel("Census tracts removed at Step D (2023 + 2024 combined)", fontsize=9)
    ax_abs.set_title("Absolute tract count by cause", fontsize=GL.STYLE_PANEL, pad=4)
    ax_abs.set_yticks(range(n_rows))
    ax_abs.set_yticklabels(states, fontsize=7.5)
    for i, t in enumerate(row_tot):
        ax_abs.text(t + max_abs * 0.013, i, f"{int(t):,}", va="center", ha="left",
                    fontsize=6.5, color="#555555")

    ax_pct.set_xlim(0, 115)
    ax_pct.set_xlabel("Share of state's Step D removals (%)", fontsize=9)
    ax_pct.set_title("Composition within state (%)", fontsize=GL.STYLE_PANEL, pad=4)
    ax_pct.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.0f}%"))

    # CT marks the state whose identifiers the planning-region rename resolved;
    # AZ and FL share a colour as the singled-out pair.
    for hl_state, hl_col in {"CT": "#e6550d", "AZ": "#7d3ac1", "FL": "#7d3ac1"}.items():
        if hl_state not in states:
            continue
        hl_yi = states.index(hl_state)
        for ax in [ax_abs, ax_pct]:
            ax.axhspan(hl_yi - bh / 2 - 0.08, hl_yi + bh / 2 + 0.08, color=hl_col,
                       alpha=0.11, zorder=0)
        ax_pct.text(112, hl_yi, hl_state, va="center", ha="left", fontsize=GL.STYLE_ANNOT,
                    color=hl_col, fontweight="bold")

    n_terr_states = sum(1 for s in states
                        if piv.loc[s, "territory"] > 0 if "territory" in piv.columns)
    if n_terr_states > 0:
        div_y = n_terr_states - 0.5
        for ax in [ax_abs, ax_pct]:
            ax.axhline(div_y, color="gray", lw=0.8, ls=":", alpha=0.7)
        ax_abs.text(max_abs * 1.01, div_y + 0.1, "← US territories", fontsize=7,
                    color="gray", va="bottom", style="italic")

    ax_abs.legend(handles=[
        mpatches.Patch(color=UNMATCHED_CATEGORY_STYLE[c][1], label=UNMATCHED_CATEGORY_STYLE[c][0])
        for c in cats_present if piv[c].sum() > 0
    ], loc="lower right", fontsize=7.5, frameon=True, framealpha=0.92, edgecolor="lightgray")

    fig.suptitle(
        "Unmatched-tract composition by cause and state  "
        "(ACS 5-yr 2020 boundaries · 2023 + 2024 combined)\n"
        "Reconstructed tracts were recovered via the Census 2020↔2010 relationship "
        "file; tracts whose successor is shared with another 2010 tract are "
        "excluded rather than allocated",
        fontsize=GL.STYLE_TITLE, y=1.01)
    fig.tight_layout()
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
    """Tract median household income against a FIAR column, OLS line with
    Pearson r and p, one panel per year.

    *inputs* maps each of the figure's declared inputs to its absolute path,
    *out_path* is the PNG written. *fiar_col* is the FIAR column, read from
    fiar_<year> per year; *color* the scatter colour, *pin_origin* starts both axes
    at 0, *panel_title_size* the panel title size (None: default), *legend_size* the
    legend size, *ylabel* and *title* the text. Returns nothing."""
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
    """As draw_income_vs_fiar, split into building-only tracts and tracts with
    any contents coverage, each with its own OLS line.

    *inputs* maps each of the figure's declared inputs to its absolute path,
    *out_path* is the PNG written. *fiar_col* is the FIAR column, *ylabel* and
    *title* the text. Returns nothing."""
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


def _policy_median_income(path: str) -> float:
    """The median household income ACROSS POLICIES: every policy carries its
    tract's median household income (ACS B19013), and this is the median of
    that over policies - the policy-weighted median of the tract medians
    (core_stats.weighted_quantiles, weights n_policies). The rows are the
    tracts with a positive policy count, a premium and a positive income."""
    import core_stats

    df = pd.read_parquet(path, columns=["n_policies", "median_premium", "median_hh_income"])
    df = df[df["n_policies"].gt(0) & df["median_premium"].notna()
            & df["median_hh_income"].notna() & df["median_hh_income"].gt(0)]
    return float(core_stats.weighted_quantiles(
        df["median_hh_income"].to_numpy(dtype=float),
        df["n_policies"].to_numpy(dtype=float), [50])[0])


def draw_premium_and_income(inputs: dict, out_path: str) -> None:
    """The median annual premium across policies (2016, 2023, 2024) and the
    median household income across policies (2023, 2024), both REAL, in the last
    year's USD; one panel each.

    Premium: 2016 is CBO's median across policies (sq1_core, p. 19) deflated
    with CPI-U, and must equal the benchmark table's
    cbo_premium_benchmark_real_usd; 2023 and 2024 are 09's table 05
    policy_level_median_premium_real, the same statistic on this project's
    policies. Income: this project's median across policies per year
    (_policy_median_income), deflated with core_stats.deflate_to. CBO's 2016
    income is drawn as a hollow grey point at 2016, NOT joined to the 2023-2024
    line: it is for households in single-family residences in the 48 contiguous
    states and DC, another universe, and is labelled not comparable.
    """
    import core_stats
    import sq1_core

    yrs = list(YEARS)
    y16, yr1 = sq1_core.CBO_BENCHMARK_YEAR, yrs[-1]
    xs = [y16, *yrs]
    cpi = core_io.load_cpi_u(BASE_DIR, required_years=xs)

    bench = pd.read_csv(inputs["benchmark"], float_precision="round_trip").iloc[0]
    nominal = {y16: float(sq1_core.CBO_PREMIUM_PRIMARY_SF_NONCONDO)}
    if float(bench["cbo_premium_benchmark_usd"]) != nominal[y16]:
        raise ValueError("the benchmark table's CBO 2016 premium differs from sq1_core's")
    prem = {y16: core_stats.deflate_to(nominal[y16], y16, yr1, cpi)}
    if not np.isclose(prem[y16], float(bench["cbo_premium_benchmark_real_usd"]),
                      rtol=1e-9):
        raise ValueError("the real 2016 premium differs from the benchmark table's "
                         "cbo_premium_benchmark_real_usd")
    series_id = str(bench["premium_deflator_series_id"])

    ctx = pd.read_csv(inputs["context"], float_precision="round_trip").set_index("year")
    if {int(v) for v in ctx["real_terms_reference_year"]} != {yr1}:
        raise ValueError(f"table 05 is not in {yr1} USD")
    for y in yrs:
        nominal[y] = float(ctx.loc[y, "policy_level_median_premium_nominal"])
        prem[y] = float(ctx.loc[y, "policy_level_median_premium_real"])
        if not np.isclose(prem[y], core_stats.deflate_to(nominal[y], y, yr1, cpi),
                          rtol=1e-9):
            raise ValueError(f"table 05's real {y} premium is not its nominal one "
                             f"deflated with CPI-U")
    inc_nominal = {y: _policy_median_income(inputs[f"fiar_{y}"]) for y in yrs}
    inc = {y: core_stats.deflate_to(inc_nominal[y], y, yr1, cpi) for y in yrs}
    cbo_income_real = core_stats.deflate_to(
        float(sq1_core.CBO_INCOME_NFIP_WEIGHTED), y16, yr1, cpi)

    usd = f"{yr1} {GL.USD}"
    fig, axes = plt.subplots(1, 2, figsize=(12.0, 4.8))
    panels = (("premium_policy_median", prem, xs, "#c0392b"),
              ("income_policy_median", inc, yrs, "#2166ac"))
    for ax, (key, vals, px, col) in zip(axes, panels, strict=False):
        ax.plot(px, [vals[x] for x in px], "-", color=col, lw=2.0, zorder=2)
        if y16 in px:
            ax.plot([y16], [vals[y16]], "o", ms=8, mfc="white", mec=col, mew=1.8,
                    zorder=3, label=f"CBO {y16}")
        own = [x for x in px if x != y16]
        ax.plot(own, [vals[x] for x in own], "o", ms=7, color=col, zorder=3,
                label="this project")
        for x in px:
            ax.annotate(f"{vals[x]:,.0f}", (x, vals[x]), textcoords="offset points",
                        xytext=(0, 9), ha="center", fontsize=GL.STYLE_ANNOT, color=col,
                        fontweight="bold")
        top = max(vals[x] for x in px)
        if key == "income_policy_median":
            # CBO's 2016 income, for reference only: its own call with no line, so
            # nothing joins it to this project's 2023-2024 points.
            ax.plot([y16], [cbo_income_real], linestyle="none", marker="o", ms=8,
                    mfc="white", mec="#888888", mew=1.6, zorder=3,
                    label=f"CBO {y16} (not comparable)")
            ax.annotate(f"{cbo_income_real:,.0f}\nCBO {y16}: single-family households,"
                        f"\n48 states + DC - not comparable",
                        (y16, cbo_income_real), textcoords="offset points",
                        xytext=(8, 10), ha="left", fontsize=GL.STYLE_ANNOT,
                        color="#666666")
            top = max(top, cbo_income_real)
        ax.set_ylim(0, 1.25 * top)
        ax.set_xlim(y16 - 0.8, yr1 + 0.8)
        ax.set_xticks(xs)
        ax.set_xticklabels([str(x) for x in xs], fontsize=GL.STYLE_TICK)
        ax.set_ylabel(usd, fontsize=GL.STYLE_AXIS_LABEL)      # the panel title names it
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
        ax.set_title(GL.cap(GL.label(key, False)), fontsize=GL.STYLE_PANEL)
        ax.spines[["top", "right"]].set_visible(False)
        ax.legend(fontsize=GL.STYLE_LEGEND - 1.0, loc="lower right", framealpha=0.92)
    fig.suptitle(f"NFIP {GL.label('premium', False)} and {GL.label('income', False)}, "
                 f"real ({usd})", fontsize=GL.STYLE_TITLE)

    years_txt = ", ".join(str(y) for y in yrs)
    note = (f"Statistic: the median across policies on both panels (the premium of "
            f"the median policy; the tract median income of the median policy). "
            f"Sources: {y16} premium {sq1_core.CBO_SOURCE_PREMIUMS.rsplit(' (', 1)[0]}; "
            f"{years_txt} this project (NFIP policies in force at 31 December, ACS "
            f"5-year B19013). Real: deflated to {usd} with CPI-U ({series_id}, annual "
            f"average). Nominal premium: "
            + " / ".join(f"{GL.USD} {nominal[x]:,.0f} ({x})" for x in xs)
            + "; nominal income: "
            + " / ".join(f"{GL.USD} {inc_nominal[y]:,.0f} ({y})" for y in yrs)
            + f". CBO's {y16} income ({GL.USD} "
            f"{sq1_core.CBO_INCOME_NFIP_WEIGHTED:,.0f}, {GL.USD} {cbo_income_real:,.0f} "
            f"in {usd}) is drawn for reference only, in grey and not joined to this "
            f"project's points: it is for households in single-family residences in "
            f"the {sq1_core.CBO_INCOME_GEOGRAPHY}, another universe, and is not "
            f"comparable. The three points are "
            f"not one series: "
            + "; ".join(sq1_core.CBO_2016_GROWTH_COMPARABILITY) + ".")
    h = _footnote(fig, note, y=0.01, fontsize=7.0, va="bottom", color="#555555")
    fig.tight_layout(rect=(0, h + 0.02, 1, 0.95))
    _save(fig, out_path)
    for x in xs:
        line = f"  {x}: premium {usd} {prem[x]:,.0f} (nominal {nominal[x]:,.0f})"
        if x in inc:
            line += f"  income {usd} {inc[x]:,.0f} (nominal {inc_nominal[x]:,.0f})"
        print(line)


#: Section 4.1, Figure 4: the burden lines (shares of income), the bins and the
#: ACS top code of B19013 (Section 3.3.1).
PREMIUM_INCOME_FIAR_LINES: tuple[float, ...] = (0.01, 0.02, 0.05)
PREMIUM_INCOME_LINE_STYLES: tuple[str, ...] = ("-", "--", ":")
PREMIUM_INCOME_N_BINS: int = 20
ACS_TOP_CODE_USD: float = 250_001.0
ACS_SPAN_YEARS: int = 5
_LOG_TICKS_X: tuple[float, ...] = (10, 25, 50, 100, 250)                  # USD thousand
_LOG_TICKS_Y: tuple[float, ...] = (300, 500, 1_000, 2_000, 4_000)         # USD


def draw_premium_vs_income(inputs: dict, out_path: str, *, log_axes: bool) -> None:
    """Tract median annual premium against tract median household income: the
    SQ1 sample of the last year, every tract once, as H1 weights them.

    The black line is the median premium in PREMIUM_INCOME_N_BINS income bins
    holding equal numbers of tracts, at each bin's median income; the red lines
    are the premiums equal to 1, 2 and 5 % of income (a FIAR of that size). No
    regression line: FIAR is premium over income, so a line fitted to it would
    describe the definition. *log_axes* draws both axes logarithmic (the FIAR
    lines are then parallel), else both linear from zero. *inputs* maps fiar to
    its path, *out_path* is the PNG written. Returns nothing."""
    year = max(YEARS)
    d = pd.read_parquet(inputs["fiar"], columns=["median_premium", "median_hh_income"])
    d = d[(d["median_premium"] > 0) & (d["median_hh_income"] > 0)]
    x = d["median_hh_income"].to_numpy(dtype=float) / 1_000
    y = d["median_premium"].to_numpy(dtype=float)
    bins = pd.qcut(x, PREMIUM_INCOME_N_BINS, labels=False, duplicates="drop")
    binned = pd.DataFrame({"x": x, "y": y, "bin": bins}).groupby("bin").median()
    n_top = int((d["median_hh_income"] >= ACS_TOP_CODE_USD).sum())

    fig, ax = plt.subplots(figsize=(10, 7.4))
    ax.scatter(x, y, s=4, alpha=0.12, color="#0072B2", linewidths=0, rasterized=True,
               label=f"census tract (n = {len(d):,})")
    ax.plot(binned["x"], binned["y"], color="#1a1a1a", lw=2, marker="o", ms=4, zorder=4,
            label=f"median premium in {len(binned)} income bins (equal numbers of tracts)")
    if log_axes:
        ax.set_xscale("log")
        ax.set_yscale("log")
        x_lo, x_hi, y_lo, y_hi = 0.9 * x.min(), 1.1 * x.max(), 0.9 * y.min(), 1.1 * y.max()
        xs = np.geomspace(x_lo, x_hi, 400)
    else:
        x_lo, x_hi, y_lo, y_hi = 0.0, 1.05 * x.max(), 0.0, 1.05 * y.max()
        xs = np.linspace(x_lo, x_hi, 400)
    # a line's label sits where it leaves the plot, kept below the legend in the
    # upper-left corner
    label_top = y_hi / 1.8 if log_axes else 0.80 * y_hi
    for share, style in zip(PREMIUM_INCOME_FIAR_LINES, PREMIUM_INCOME_LINE_STYLES, strict=True):
        ys = share * 1_000 * xs
        ax.plot(xs, ys, color="#c0392b", lw=1.1, ls=style, zorder=3)
        shown = (ys >= y_lo) & (ys <= label_top)
        if shown.any():
            xi = float(xs[shown][-1])
            ax.annotate(f"FIAR = {100 * share:.0f} %", (xi, share * 1_000 * xi),
                        xytext=(-4, 4), textcoords="offset points", ha="right",
                        va="bottom", fontsize=GL.STYLE_ANNOT, color="#c0392b")
    ax.set_xlim(x_lo, x_hi)
    ax.set_ylim(y_lo, y_hi)
    if log_axes:
        ax.set_xticks([t for t in _LOG_TICKS_X if x_lo <= t <= x_hi])
        ax.set_yticks([t for t in _LOG_TICKS_Y if y_lo <= t <= y_hi])
        ax.xaxis.set_minor_formatter(mticker.NullFormatter())
        ax.yaxis.set_minor_formatter(mticker.NullFormatter())
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.set_xlabel(f"{GL.cap(GL.label('income', False))} ({GL.USD_THOUSAND})")
    ax.set_ylabel(GL.cap(GL.label("premium")))
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    legend = ax.legend(loc="upper left", frameon=True, framealpha=0.95, edgecolor="none",
                       fontsize=GL.STYLE_LEGEND, markerscale=3)
    legend.set_zorder(5)
    for handle in legend.legend_handles:
        handle.set_alpha(1.0)
    ax.set_title(f"Median annual premium and median household income, census tracts, {year}",
                 fontsize=GL.STYLE_TITLE)
    foot = (f"Points: the {len(d):,} tracts of the SQ1 sample (NFIP policies in force at "
            f"31 December {year}; ACS {year - ACS_SPAN_YEARS + 1}\u2013{year} B19013), each "
            f"tract once, as in H1. Black line: the median premium within {len(binned)} "
            f"income bins holding equal numbers of tracts, at each bin's median income. Red "
            f"lines: a premium equal to 1, 2 or 5 % of the tract's median household income "
            f"(FIAR). {n_top:,} tracts carry the ACS top code (USD 250,001) and stand in a "
            f"column at the right edge. "
            + ("Both axes logarithmic." if log_axes else "Both axes linear from zero.")
            + " Descriptive.")
    h = _footnote(fig, foot, fontsize=GL.STYLE_ANNOT)
    fig.tight_layout(rect=(0, h + 0.01, 1, 1))
    _save(fig, out_path)


def draw_h1_distribution(inputs: dict, out_path: str) -> None:
    """Policy-weighted KDE of FIAR_median in the headline year against the CBO
    benchmark and the published P50/P90/P95."""
    yr = max(YEARS)
    df = pd.read_parquet(inputs["fiar_max"], columns=["FIAR_median", "n_policies"])
    mask = df["FIAR_median"].notna() & df["n_policies"].gt(0)
    fiar = df.loc[mask, "FIAR_median"].to_numpy(dtype=float) * 100
    wts = df.loc[mask, "n_policies"].to_numpy(dtype=float)
    wts = wts / wts.sum()

    pct = pd.read_csv(inputs["percentiles"])
    row = pct[pct["year"] == yr].iloc[0]
    p50, p90, p95 = (float(row[k]) * 100 for k in ("P50", "P90", "P95"))
    # CBO (2017) p. 18, 0.8% of household income: the published benchmark, not
    # a project quantity. Checked against the benchmark table 09 writes.
    cbo = 0.80
    _assert_drawn("h1_fiar_distribution_vs_benchmarks", "CBO 2017 benchmark (%)", cbo,
                  100 * float(pd.read_csv(inputs["benchmark"]).set_index("benchmark_id")
                              .loc["CBO", "benchmark_value"]), tol=0.005)

    kde = stats.gaussian_kde(fiar, weights=wts, bw_method="scott")
    xg = np.linspace(0.0, 6.0, 3000)
    yg = np.clip(kde(xg), 0, None)
    ym = float(yg.max())

    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    ax.fill_between(xg, yg, where=(xg >= p90), color="#c0392b", alpha=0.20, zorder=1)
    ax.plot(xg, yg, color="#1d4e89", lw=2.0, zorder=3)
    ax.axvline(cbo, color="#d35400", lw=2.0, ls="-", zorder=4)
    ax.axvline(p50, color="#2166ac", lw=1.5, ls="--", zorder=4)
    ax.axvline(p90, color="#c0392b", lw=1.7, ls="--", zorder=4)
    ax.axvline(p95, color="#7f0000", lw=1.4, ls=":", zorder=4)

    tip, txt = ym * 1.02, ym * 1.16
    for xline, xtext, col, lbl, ha in [
        (cbo, cbo - 0.30, "#d35400", f"CBO 2017\n{cbo:.2f}%", "right"),
        (p50, p50 + 0.30, "#2166ac", f"P50 = {p50:.2f}%", "left"),
    ]:
        ax.annotate(lbl, xy=(xline, tip), xytext=(xtext, txt), ha=ha, va="bottom",
                    fontsize=7.5, color=col, fontweight="bold",
                    arrowprops=dict(arrowstyle="-", color=col, lw=0.9, shrinkA=0, shrinkB=2))
    ax.text(p90 + 0.10, ym * 0.58, f"P90 = {p90:.2f}%", ha="left", va="center",
            fontsize=7.5, color="#c0392b", fontweight="bold")
    ax.text(p95 + 0.10, ym * 0.40, f"P95 = {p95:.2f}%", ha="left", va="center",
            fontsize=7.5, color="#7f0000", fontweight="bold")

    x_tail = p90 + 1.6
    y_tail_curve = float(kde(np.array([x_tail]))[0])
    ax.annotate(f"upper tail  (> P90 = {p90:.2f}%)",
                xy=(x_tail, y_tail_curve * 0.55), xytext=(x_tail, ym * 0.30),
                ha="center", va="bottom", fontsize=7.5, color="#c0392b",
                style="italic", alpha=0.88,
                arrowprops=dict(arrowstyle="-", color="#c0392b", lw=0.7, alpha=0.6,
                                shrinkA=2, shrinkB=0))

    ax.set_ylim(0, ym * 1.30)
    ax.set_xlim(0.0, 6.0)
    ax.set_xlabel(GL.label("FIAR_axis"), fontsize=GL.STYLE_AXIS_LABEL)
    # Density units are not a quantity a reader uses; the shape is the message.
    ax.set_ylabel("Density", fontsize=GL.STYLE_AXIS_LABEL)
    ax.set_title(f"Policy-weighted {GL.label('FIAR', False)} distribution vs the CBO "
                 f"benchmark ({yr})",
                 fontsize=GL.STYLE_TITLE, pad=6)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.xaxis.set_major_locator(mticker.MultipleLocator(1.0))
    ax.xaxis.set_minor_locator(mticker.MultipleLocator(0.5))
    ax.tick_params(axis="x", labelsize=GL.STYLE_TICK, which="both")
    ax.set_yticks([])
    ax.spines[["top", "right", "left"]].set_visible(False)
    fig.tight_layout()
    _save(fig, out_path)
    print(f"  KDE bw factor (Scott × data-std, in %-units): "
          f"{kde.factor * float(np.sqrt(np.cov(fiar, aweights=wts))):.4f}%")


#: The FIAR bands of h1_fiar_policies_by_band, in % of household income: bands
#: H1_BAND_WIDTH_PCT wide from 0 up to H1_BAND_TOP_PCT, everything above in one
#: open band. Each band includes its lower edge.
H1_BAND_WIDTH_PCT: float = 0.5
H1_BAND_TOP_PCT: float = 5.0


def h1_policy_bands(fiar_pct: np.ndarray, n_policies: np.ndarray) -> pd.DataFrame:
    """In-force policies and tracts per FIAR band; every policy carries its
    tract's ratio. *fiar_pct* is each tract's FIAR_median in % of income,
    *n_policies* its in-force policy count. Returns one row per band, lowest
    first: label, policies, tracts, share (of all policies, in %)."""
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
    """Bar chart of the headline-year SQ1 sample: in-force policies per FIAR_median
    band (each policy at its tract's ratio), the share of all policies on each
    bar. Totals checked against the sample audit 09 writes. Reads fiar_max and
    audit; returns nothing."""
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


def draw_benchmark_comparison(inputs: dict, out_path: str) -> None:
    """The CBO benchmark's project analog with its county-block CI against the
    published value. Reads only the primary table; rows follow its order."""
    bc = pd.read_csv(inputs["benchmark"])

    fig, ax = plt.subplots(figsize=(7.6, 1.5 + 0.85 * len(bc)))
    ypos = {str(b): float(len(bc) - 1 - i) for i, b in enumerate(bc["benchmark_id"])}
    est_col, bench_col = "#1d4e89", "#d35400"

    for _, r in bc.iterrows():
        y = ypos[str(r["benchmark_id"])]
        e = 100 * float(r["estimate"])
        lo = 100 * float(r["ci_low"])
        hi = 100 * float(r["ci_high"])
        bm = 100 * float(r["benchmark_value"])
        # The printed gap comes from the table's own difference column, the
        # markers from estimate and benchmark_value: they must agree.
        _assert_drawn("fiar_benchmark_comparison", "difference (pp)", e - bm,
                      float(r["difference_percentage_points"]), tol=0.005)
        ax.plot([lo, hi], [y, y], color=est_col, lw=2.6, solid_capstyle="butt", zorder=3)
        ax.plot([e], [y], marker="o", ms=8, color=est_col, zorder=4)
        ax.plot([bm], [y], marker="D", ms=8, color=bench_col, zorder=4)
        ax.annotate(f"{e:.2f}%", (e, y), textcoords="offset points", xytext=(0, 11),
                    ha="center", fontsize=GL.STYLE_ANNOT, color=est_col, fontweight="bold")
        ax.annotate(f"{bm:.2f}%", (bm, y), textcoords="offset points", xytext=(0, -17),
                    ha="center", fontsize=GL.STYLE_ANNOT, color=bench_col, fontweight="bold")
        ax.annotate(f"{float(r['difference_percentage_points']):+.2f} pp "
                    f"({float(r['relative_difference_percent']):+.1f}%)",
                    (hi, y), textcoords="offset points", xytext=(12, -3),
                    ha="left", va="center", fontsize=7.6, color="#333333")

    labels = {"CBO": "CBO 2017\nmedian premium / median income"}
    ax.set_yticks([ypos[b] for b in bc["benchmark_id"]])
    ax.set_yticklabels([labels.get(str(b), str(b)) for b in bc["benchmark_id"]], fontsize=8)
    ax.set_ylim(-0.55, len(bc) - 1 + 0.95)
    ax.set_xlabel(GL.label("FIAR"), fontsize=9)
    ax.grid(axis="x", color="#e8e8e8", lw=0.6, zorder=0)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.legend(handles=[
        Line2D([0], [0], marker="o", color="w", markerfacecolor=est_col, ms=8,
               label=f"{max(YEARS)} project analog; "
                     f"{GL.ci('county_block_bootstrap', n_draws=_n_draws(bc))}"),
        Line2D([0], [0], marker="D", color="w", markerfacecolor=bench_col, ms=8,
               label="published benchmark (fixed; no reported uncertainty)"),
    ], fontsize=7.5, loc="upper left", framealpha=0.9, edgecolor="none")
    # "equally weighted" because 09 aggregates the analog as the equal-tract
    # median; the title follows the artefact, not the other way round.
    fig.suptitle(f"{max(YEARS)} tract-median {GL.label('FIAR', False)} vs the pre-reform "
                 f"CBO benchmark (equally weighted)", fontsize=GL.STYLE_TITLE, y=1.05)
    _save(fig, out_path)
    for _, r in bc.iterrows():
        print(f"  {r['benchmark_id']:<5} est={100 * float(r['estimate']):.3f}% "
              f"CI=[{100 * float(r['ci_low']):.3f}%, {100 * float(r['ci_high']):.3f}%] "
              f"benchmark={100 * float(r['benchmark_value']):.2f}% "
              f"-> {r['h1_verdict_this_benchmark']}")


def draw_benchmark_timeline(inputs: dict, out_path: str) -> None:
    """The H1 benchmark comparison with the 2020 snapshot added, in the layout of
    15's long-run figures (boxed axes, one grid direction, a left-aligned grey
    note, author ruling 2026-10-18): CBO's published 2016 value as a fixed point
    and this thesis's equal-tract median FIAR for 2020 (09f) and 2024 (09), each
    with its county-block CI, on one axis, the benchmark as a dashed line.
    Reads the two benchmark tables (one CBO row each); returns nothing."""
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


def draw_upper_tail(inputs: dict, out_path: str) -> None:
    """ROB5: P90/P50 and P95/P50 levels per year (cross-section vs balanced
    panel) and the paired balanced-panel change with its CI and Holm p."""
    r05 = pd.read_csv(inputs["r05"])
    ratios = ["P90/P50", "P95/P50"]
    kinds = [("level", "#2166ac", "o"), ("level_balanced_panel", "#c0392b", "s")]

    fig, (ax_l, ax_r) = plt.subplots(1, 2, figsize=(9.6, 4.1),
                                     gridspec_kw={"width_ratios": [2.4, 1.3], "wspace": 0.08},
                                     sharey=True)
    pos, lab = [], []
    slot = 0.0
    for ratio in ratios:
        for yr in YEARS:
            pos.append(slot)
            lab.append(f"{ratio}  {yr}")
            for kind, kcol, kmark in kinds:
                sel = r05[(r05["kind"] == kind) & (r05["ratio"] == ratio) & (r05["year"] == yr)]
                if sel.empty:
                    continue
                s = sel.iloc[0]
                off = -0.15 if kind == "level" else 0.15
                ax_l.plot([float(s["ci_low"]), float(s["ci_high"])], [slot + off] * 2,
                          color=kcol, lw=2.2, solid_capstyle="butt", zorder=3)
                ax_l.plot([float(s["estimate"])], [slot + off], marker=kmark, ms=6.5,
                          color=kcol, zorder=4)
            slot += 1.0
        slot += 0.7

    for i, ratio in enumerate(ratios):
        sel = r05[(r05["kind"] == "paired_change") & (r05["ratio"] == ratio)]
        if sel.empty:
            continue
        s = sel.iloc[0]
        base = pos[i * len(YEARS)] + (len(YEARS) - 1) / 2.0
        sig = np.isfinite(s["p_value_holm"]) and float(s["p_value_holm"]) < 0.05
        col = "#c0392b" if sig else "#555555"
        ax_r.plot([float(s["ci_low"]), float(s["ci_high"])], [base] * 2, color=col, lw=2.2,
                  solid_capstyle="butt", zorder=3)
        ax_r.plot([float(s["estimate"])], [base], marker="D", ms=6.5, color=col, zorder=4)
        ax_r.annotate(f"Holm p = {float(s['p_value_holm']):.3f}", (float(s["ci_high"]), base),
                      textcoords="offset points", xytext=(8, -3), fontsize=7.4,
                      color="#333333")

    ax_r.axvline(0.0, color="#999999", lw=1.0, ls="--", zorder=2)
    ax_l.set_yticks(pos)
    ax_l.set_yticklabels(lab, fontsize=8)
    ax_l.set_xlabel("Concentration ratio (level, policy-weighted)", fontsize=9)
    ax_r.set_xlabel(f"Paired change {GL.period(YEARS[0], YEARS[-1])}", fontsize=9)
    ax_r.tick_params(axis="y", labelleft=False, length=0)
    for ax in (ax_l, ax_r):
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.grid(axis="x", color="#e8e8e8", lw=0.6, zorder=0)
    ax_l.legend(handles=[
        Line2D([0], [0], marker="o", color="w", markerfacecolor="#2166ac", ms=7,
               label="Full cross-section (composition varies)"),
        Line2D([0], [0], marker="s", color="w", markerfacecolor="#c0392b", ms=7,
               label="Balanced panel (composition fixed)"),
    ], fontsize=7.5, loc="lower right", framealpha=0.9, edgecolor="none")
    fig.suptitle(f"Upper-tail concentration of the {GL.label('FIAR', False)} "
                 f"distribution (appendix, robustness)", fontsize=GL.STYLE_TITLE, y=1.04)
    _footnote(fig, f"P90/P50 and P95/P50 reported separately; intervals: "
                   f"{GL.ci('county_block_bootstrap', n_draws=_n_draws(r05))}. "
                   f"Robustness check ROB5; "
                   f"not part of H1.", y=-0.04, fontsize=7.5, va="top", color="#555555")
    _save(fig, out_path)
    for _, s in r05[r05["kind"] == "paired_change"].iterrows():
        print(f"  paired {s['ratio']}: {float(s['estimate']):+.4f} "
              f"[{float(s['ci_low']):+.4f}, {float(s['ci_high']):+.4f}] "
              f"Holm p={float(s['p_value_holm']):.4f}")


def draw_distribution_shift(inputs: dict, out_path: str) -> None:
    """Policy-weighted ECDFs of FIAR_median for the two years, with the P50,
    P90 and P95 shifts read from 09's percentile table."""
    ecdf: dict[int, tuple[np.ndarray, np.ndarray]] = {}
    for yr in YEARS:
        df = pd.read_parquet(inputs[f"fiar_{yr}"], columns=["FIAR_median", "n_policies"])
        mask = df["FIAR_median"].notna() & df["n_policies"].gt(0)
        v = df.loc[mask, "FIAR_median"].to_numpy(dtype=float) * 100
        w = df.loc[mask, "n_policies"].to_numpy(dtype=float)
        order = np.argsort(v)
        ecdf[yr] = (v[order], np.cumsum(w[order]) / w.sum() * 100)

    pct = pd.read_csv(inputs["percentiles"])
    pctiles: dict[int, dict[str, float]] = {}
    for yr in YEARS:
        row = pct[pct["year"] == yr].iloc[0]
        pctiles[yr] = {k: float(row[k]) * 100 for k in ("P50", "P90", "P95")}

    yr0, yr1 = YEARS[0], YEARS[1]
    dp = {k: pctiles[yr1][k] - pctiles[yr0][k] for k in ("P50", "P90", "P95")}
    col0, col1 = year_color(yr0), year_color(yr1)

    fig, ax = plt.subplots(figsize=(8.5, 5.2))
    x0, c0 = ecdf[yr0]
    x1, c1 = ecdf[yr1]
    xg = np.linspace(0.0, 5.5, 6000)
    e0 = np.interp(xg, x0, c0, left=0.0, right=100.0)
    e1 = np.interp(xg, x1, c1, left=0.0, right=100.0)
    ax.fill_between(xg, e0, e1, where=(e0 >= e1), color="#f4a460", alpha=0.30, zorder=1)
    ax.plot(x0, c0, color=col0, lw=2.0, zorder=3, label=f"{yr0}")
    ax.plot(x1, c1, color=col1, lw=2.0, zorder=3, label=f"{yr1}")
    for lvl, ls in [(50, "--"), (90, ":"), (95, ":")]:
        ax.axhline(lvl, color="gray", ls=ls, lw=0.75, alpha=0.55, zorder=2)

    for lvl, key, dx, dy in [(50, "P50", 0.07, 0.0), (90, "P90", 0.07, 0.0),
                             (95, "P95", 0.07, -3.5)]:
        x_lo, x_hi = pctiles[yr0][key], pctiles[yr1][key]
        for xv, col in [(x_lo, col0), (x_hi, col1)]:
            ax.plot([xv, xv], [lvl - 1.2, lvl + 1.2], color=col, lw=1.3,
                    solid_capstyle="butt", zorder=5)
        ax.annotate("", xy=(x_hi, lvl), xytext=(x_lo, lvl),
                    arrowprops=dict(arrowstyle="<->", color="#444444", lw=0.9,
                                    mutation_scale=8), zorder=5)
        ax.text(x_hi + dx, lvl + dy, f"{key}: +{dp[key]:.2f} pp", ha="left", va="center",
                fontsize=7.5, color="#222222",
                bbox=dict(boxstyle="round,pad=0.22", facecolor="white", edgecolor="none",
                          alpha=0.88), zorder=6)

    ax_r = ax.twinx()
    ax_r.set_ylim(ax.get_ylim())
    ax_r.set_yticks([50, 90, 95])
    ax_r.set_yticklabels(["50th", "90th", "95th"], fontsize=8, color="gray")
    ax_r.tick_params(axis="y", length=0, pad=3)
    ax_r.spines[["top", "right", "bottom", "left"]].set_visible(False)

    ax.set_xlim(0.0, 5.5)
    ax.set_ylim(0, 100)
    ax.set_xlabel(GL.label("FIAR_axis"), fontsize=GL.STYLE_AXIS_LABEL)
    ax.set_ylabel(f"Share of policies below the {GL.abbr('FIAR')} value ({GL.PCT})",
                  fontsize=GL.STYLE_AXIS_LABEL)
    ax.set_title(f"Policy-weighted {GL.label('FIAR', False)} distribution, "
                 f"{yr0} and {yr1}",
                 fontsize=GL.STYLE_TITLE, pad=6)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.xaxis.set_major_locator(mticker.MultipleLocator(1.0))
    ax.xaxis.set_minor_locator(mticker.MultipleLocator(0.5))
    ax.tick_params(axis="x", labelsize=GL.STYLE_TICK, which="both")
    ax.tick_params(axis="y", labelsize=GL.STYLE_TICK)
    ax.legend(fontsize=GL.STYLE_LEGEND, framealpha=0.88, edgecolor="none", loc="lower right")
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    _save(fig, out_path)
    print(f"  P50 shift: {dp['P50']:+.4f} pp  P90 shift: {dp['P90']:+.4f} pp  "
          f"P95 shift: {dp['P95']:+.4f} pp")


def draw_benchmark_2020_vs_2024(inputs: dict, out_path: str) -> None:
    """SQ1-2020: equal-tract ECDFs of FIAR_median at year-end 2020 (09f, pre-
    reform) and 2024 (09), the pre-registered statistic. The P50 of each year
    and its 95 % interval are read from 09f's table 05, never recomputed here;
    the drawn ECDF must cross 50 % within 0.005 pp of them. A level benchmark:
    no difference is drawn or printed."""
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

    fig, ax = plt.subplots(figsize=(8.5, 5.2))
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
    ax.set_title(f"Equal-tract {GL.label('FIAR', False)} distribution,\n"
                 f"year-end {yr0} (pre-reform) and {yr1}", fontsize=GL.STYLE_TITLE, pad=6)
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
    h = _footnote(fig, foot, y=0.005, fontsize=7.5, color="#444444")
    fig.tight_layout(rect=(0, h + 0.01, 1, 1))
    _save(fig, out_path)
    print(f"  P50 {yr0} {p50[yr0][0]:.4f} %  P50 {yr1} {p50[yr1][0]:.4f} %  "
          f"(table 05; ECDF medians within 0.005 pp)")


def draw_lorenz(inputs: dict, out_path: str) -> None:
    """Policy-weighted Lorenz curve of FIAR_median in the headline year, with
    its Gini and the burden shares of the top 10% and 5% of policies."""
    yr = max(YEARS)
    df = pd.read_parquet(inputs["fiar_max"], columns=["FIAR_median", "n_policies"])
    mask = df["FIAR_median"].notna() & df["n_policies"].gt(0)
    fiar = df.loc[mask, "FIAR_median"].to_numpy(dtype=float)
    wts = df.loc[mask, "n_policies"].to_numpy(dtype=float)

    # Sorted least- to most-burdened: x = cumulative share of policies,
    # y = cumulative share of total FIAR burden (scale-free).
    order = np.argsort(fiar)
    f_srt, w_srt = fiar[order], wts[order]
    x = np.concatenate([[0.0], np.cumsum(w_srt) / w_srt.sum()])
    y = np.concatenate([[0.0], np.cumsum(w_srt * f_srt) / (w_srt * f_srt).sum()])
    gini = 1.0 - 2.0 * np.trapezoid(y, x)

    def burden_top(p: float) -> float:
        return 1.0 - float(np.interp(1.0 - p, x, y))
    top10, top5 = burden_top(0.10), burden_top(0.05)
    bot50 = float(np.interp(0.50, x, y))

    pct = pd.read_csv(inputs["percentiles"])
    row = pct[pct["year"] == yr].iloc[0]
    r90 = float(row["P90"]) / float(row["P50"])
    r95 = float(row["P95"]) / float(row["P50"])

    fig, ax = plt.subplots(figsize=(6.6, 6.4))
    ax.set_aspect("equal")
    ax.plot([0, 1], [0, 1], color="#8a8a8a", lw=1.3, ls="--", zorder=2)
    ax.text(0.50, 0.535, f"line of equal burden  (every policy identical {GL.abbr('FIAR')})",
            rotation=45, rotation_mode="anchor", ha="center", va="center",
            fontsize=7.5, color="#8a8a8a", style="italic")
    ax.fill_between(x, y, x, color="#1d4e89", alpha=0.13, zorder=1)
    ax.plot(x, y, color="#1d4e89", lw=2.3, zorder=3)
    ax.annotate(f"concentration gap\nGini = {gini:.2f}", xy=(0.30, 0.19), xytext=(0.10, 0.40),
                ha="left", va="center", fontsize=8.5, color="#1d4e89", fontweight="bold",
                arrowprops=dict(arrowstyle="-", color="#1d4e89", lw=0.9, shrinkA=2, shrinkB=2))

    for p, col, lbl in [(0.10, "#c0392b", f"most-burdened 10%\nbear {top10*100:.0f}% of burden"),
                        (0.05, "#7f0000", f"top 5% bear {top5*100:.0f}%")]:
        xv = 1.0 - p
        yv = float(np.interp(xv, x, y))
        ax.plot([xv, xv], [0, yv], color=col, lw=1.1, ls=":", zorder=4)
        ax.scatter([xv], [yv], color=col, s=26, zorder=5)
        ax.annotate(lbl, xy=(xv, yv), xytext=(xv - 0.05, yv + 0.11), ha="right", va="bottom",
                    fontsize=7.5, color=col, fontweight="bold",
                    arrowprops=dict(arrowstyle="-", color=col, lw=0.8, shrinkA=0, shrinkB=3))

    ax.text(0.62, 0.075,
            f"Least-burdened 50% of policies\ncarry only {bot50*100:.0f}% of total burden.\n"
            f"Dispersion:  P90/P50 = {r90:.2f}\n"
            f"                     P95/P50 = {r95:.2f}",
            ha="left", va="bottom", fontsize=7.5, color="#333333",
            bbox=dict(boxstyle="round,pad=0.5", fc="#f4f6f9", ec="#c9d3df", lw=0.8))

    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_xlabel(f"Cumulative share of NFIP policies ({GL.PCT})\n(least- to most-burdened)",
                  fontsize=9.5)
    ax.set_ylabel(f"Cumulative share of total {GL.abbr('FIAR')} burden ({GL.PCT})",
                  fontsize=9.5)
    ax.set_title(f"Policy-weighted Lorenz curve of the tract-median "
                 f"{GL.label('FIAR', False)}", fontsize=GL.STYLE_TITLE, pad=6)
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v*100:.0f}%"))
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v*100:.0f}%"))
    ax.xaxis.set_major_locator(mticker.MultipleLocator(0.25))
    ax.yaxis.set_major_locator(mticker.MultipleLocator(0.25))
    ax.tick_params(labelsize=9)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    _save(fig, out_path)
    print(f"  Gini={gini:.4f}  top10%={top10*100:.1f}%  top5%={top5*100:.1f}%  "
          f"bottom50%={bot50*100:.1f}%  (P90/P50={r90:.2f}, P95/P50={r95:.2f})")


def draw_coverage_by_income_tercile(inputs: dict, out_path: str, *, year: int) -> None:
    """One pie per equal-count income tercile (ACS B19013 of *year*): share of
    tracts with no, 1-10 and >10 in-force single-family NFIP policies.

    The NFIP tract key is legacy-coded for Connecticut and the ACS key is
    planning-region-coded; the join below does not harmonise them (register
    C22, a content batch of its own).
    """
    none = GL.label("presence_none")
    order = [none, "1-10 policies", ">10 policies"]
    colors = {none: "#bdbdbd", "1-10 policies": "#9ecae1", ">10 policies": "#08519c"}
    tercile_key = {"Low": "tercile_low", "Medium": "tercile_middle", "High": "tercile_high"}

    inc = pd.read_parquet(inputs["b19013"], columns=["fips11", "median_hh_income"])
    inc = inc.dropna(subset=["fips11", "median_hh_income"])
    inc = inc[inc["median_hh_income"] > 0].copy()
    inc["fips11"] = core_geo.geoids(inc["fips11"], "tract")

    nfip_sql = inputs["nfip"].replace("\\", "/")
    con = duckdb.connect()
    pc = con.execute(f"""
        SELECT censusTract, COUNT(*) AS n_policies
        FROM read_parquet('{nfip_sql}')
        WHERE {_match_module().in_force_sql_checked(year)}
        GROUP BY censusTract
        ORDER BY censusTract
    """).df()
    con.close()
    pc["fips11"] = core_geo.geoids(pc["censusTract"], "tract")
    pc = pc[["fips11", "n_policies"]]

    pie = core_geo.join_tracts(inc, pc, on="fips11", how="left")
    pie["n_policies"] = pie["n_policies"].fillna(0).astype(int)
    # Equal tract counts; rank first so tied incomes never collapse a bin.
    pie["income_tercile"] = pd.qcut(pie["median_hh_income"].rank(method="first"), 3,
                                    labels=["Low", "Medium", "High"])
    pie["coverage"] = np.where(pie["n_policies"] == 0, none,
                               np.where(pie["n_policies"] <= 10, "1-10 policies",
                                        ">10 policies"))

    fig, axes = plt.subplots(1, 3, figsize=(15, 6))
    for ax, terc in zip(axes, ["Low", "Medium", "High"], strict=False):
        sub = pie[pie["income_tercile"] == terc]
        counts = sub["coverage"].value_counts().reindex(order, fill_value=0)
        total = int(counts.sum())
        ax.pie(counts.to_numpy(dtype=float), colors=[colors[c] for c in order],
               startangle=90, counterclock=False,
               autopct=lambda p: f"{p:.0f}%" if p >= 3 else "", pctdistance=0.7,
               wedgeprops=dict(edgecolor="white", linewidth=1.2),
               textprops=dict(fontsize=10, color="#111111", weight="bold"))
        # The wedges encode coverage, so the tercile is carried by the title word.
        ax.set_title(f"{GL.title(tercile_key[terc])}\n{total:,} tracts", fontsize=GL.STYLE_PANEL,
                     color=TERCILE_COLORS[terc.lower()], fontweight="bold")
        ax.set_aspect("equal")

    tot = pie["coverage"].value_counts().reindex(order, fill_value=0)
    fig.legend(handles=[mpatches.Patch(
                   color=colors[c],
                   label=f"{c}  ({int(tot[c]):,} tracts, {100 * tot[c] / len(pie):.0f}%)")
                        for c in order],
               loc="lower center", ncol=3, frameon=False, fontsize=GL.STYLE_LEGEND,
               bbox_to_anchor=(0.5, -0.02))
    fig.suptitle(f"Census tracts by NFIP {GL.label('policies_in_force')}, per income "
                 f"tercile, {year}",
                 fontsize=GL.STYLE_TITLE, y=1.02)
    fig.tight_layout(rect=[0, 0.03, 1, 0.97])
    _save(fig, out_path)


_FIAR_RESPONSE_COLORS = {"NATIONAL": "#1f3b6f", "FL": "#c1440e", "AZ": "#2e7d32"}


def draw_fiar_response(inputs: dict, out_path: str, *, outcome: str,
                       definition: str) -> None:
    """Policy-weighted mean response per FIAR decile bin against the bin's
    policy-weighted median FIAR, with county-cluster bootstrap CI whiskers; one
    series per scope. Reads 09c's gradient table.

    *inputs* maps each of the figure's declared inputs to its absolute path,
    *out_path* is the PNG written. *outcome* and *definition* select the gradient
    rows (outcome and FIAR definition). Returns nothing."""
    grad = pd.read_csv(inputs["gradient"])
    g_all = grad[(grad["fiar_definition"] == definition) & (grad["outcome"] == outcome)]
    if g_all.empty:
        raise ValueError(f"the gradient table has no rows for {definition} x {outcome}")

    fig, ax = plt.subplots(figsize=(8.5, 5.5))
    for scope, grp in g_all.groupby("scope"):
        g = grp.sort_values("fiar_pw_median")
        x = g["fiar_pw_median"].to_numpy() * 100.0
        y = g["y_pw_mean"].to_numpy() * 100.0
        lo = (g["y_pw_mean"] - g["y_pw_ci_lo"]).abs().to_numpy() * 100.0
        hi = (g["y_pw_ci_hi"] - g["y_pw_mean"]).abs().to_numpy() * 100.0
        ax.errorbar(x, y, yerr=[lo, hi], fmt="o-", capsize=3,
                    color=_FIAR_RESPONSE_COLORS.get(scope),
                    label=GL.label("scope_national") if scope == "NATIONAL" else scope,
                    markersize=5, linewidth=1.6, alpha=0.9)
    ax.axhline(0.0, color="grey", linewidth=0.8, linestyle="--", alpha=0.7)
    # 09c's DII is the building deductible (its adverse text: building deductible rose).
    key = {"CER": "CER", "CDI": "CDI", "DII": "DII_building"}[outcome]
    ax.set_xlabel(GL.label("FIAR_axis"))
    ax.set_ylabel(f"change {GL.period(min(YEARS), max(YEARS))} ({GL.UNIT[key]}), "
                  f"policy-weighted bin mean")
    ax.set_title(f"{GL.title(key)} against the "
                 f"{GL.label('FIAR', False)}, {GL.period(min(YEARS), max(YEARS))}")
    ax.legend(title="Scope", frameon=False)
    ax.grid(True, alpha=0.25)
    h = _footnote(fig, f"Whiskers: {GL.ci('county_bootstrap')}. {GL.sign_note([key])}",
                  fontsize=GL.STYLE_ANNOT, color="#555555")
    fig.tight_layout(rect=(0, 0.01 + h, 1, 1))
    _save(fig, out_path)


# #####################################################################
# 9  SQ2 HELPER: TRACT UNITS (C20)
# #####################################################################

def _units_merged(units_path: str, geo_keys) -> int:
    """How many of *geo_keys* (07b unit ids) are merged tract units (C20)."""
    u = (pd.read_parquet(units_path, columns=["unit_id", "is_merged"])
         .drop_duplicates("unit_id").set_index("unit_id")["is_merged"])
    return int(pd.Series(list(geo_keys), dtype=str).map(u).fillna(False).astype(bool).sum())


# #####################################################################
# 10a  SQ2 FIGURES: H2 CONTEXT (h2_)
# #####################################################################

#: Section 4.3, H2 context (author rulings 2026-10-18): the snapshot years shown.
#: All three are read from the 2024->2025 pass tree's analysis file, the one file
#: that holds the 2025 snapshot; its 2023 and 2024 counts equal the primary file's.
H2_CONTEXT_YEARS: tuple[int, ...] = (2023, 2024, 2025)

#: One colour per quantity, the same in figures A and B (author ruling
#: 2026-10-18: not one colour per year). Each quantity takes the colour of the
#: H2 margin it underlies: policies -> CER, coverage -> CDI, deductible -> DII.
H2_QUANTITY_COLORS: dict[str, str] = {"policies": MARGIN_COLORS["CER"],
                                      "coverage": MARGIN_COLORS["CDI"],
                                      "deductible": MARGIN_COLORS["DII"]}


def _h2_universe_totals(nfip_path: str, years: tuple[int, ...]) -> pd.DataFrame:
    """Per 31 December of *years*, over every policy of the analysis universe in
    *nfip_path*: the policies in force, their total and mean coverage (building
    plus contents, the CDI coverage of Section 3.3.2) and their mean building
    deductible (the DII deductible; codes through nfip_universes.DEDUCTIBLE_USD,
    an unmapped code drops out of the mean as in sq2_core). One row per year."""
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
    """One bar panel per (column, scale, y label, value format, colour) of
    *panels*: the years of *tot* as bars from zero, all in the panel's colour
    (one colour per quantity, not per year), each value on its
    bar; *title* and *note* go to the thesis caption (printed, not drawn).
    Saves *out_path*."""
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
    """H2 context figure A: policies in force and total coverage at the three
    year-ends (all universe policies, not the H2 samples). Reads nfip."""
    _draw_h2_bars(_h2_universe_totals(inputs["nfip"], H2_CONTEXT_YEARS),
                  (("policies", 1e6, "Policies in force (millions)", "{:.2f}",
                    H2_QUANTITY_COLORS["policies"]),
                   ("coverage", 1e9, f"Total coverage ({GL.USD_BILLION})", "{:,.0f}",
                    H2_QUANTITY_COLORS["coverage"])),
                  f"NFIP policies in force and total coverage, {_H2_PERIOD}",
                  _H2_UNIVERSE_NOTE, out_path)


def draw_h2_per_policy(inputs: dict, out_path: str) -> None:
    """H2 context figure B: mean coverage and mean building deductible per policy
    at the three year-ends (all universe policies, not the H2 samples; the means
    behind CDI and DII, Section 3.3.2). Reads nfip."""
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
# FIAR on the x-axis in PERCENT of household income, outcomes in PERCENTAGE
# POINTS; a slope printed per 0.1 pp of FIAR comes from the summary's
# *_per_0p1pp_fiar columns.

def _sq2t_stem(outcome: str) -> str:
    """The stem of the cell the regime-fit figures draw, asked of the
    producer's own intermediates_stem()."""
    return sq2_threshold_module().intermediates_stem(outcome, _SQ2T_FIG_CANDIDATE,
                                                     _SQ2T_FIG_SPEC)


def _check_cell_file(path: str, expected_name: str) -> None:
    """Refuse a declared intermediates file that is not the drawn cell's."""
    if os.path.basename(path) != expected_name:
        raise ValueError(f"declared input {os.path.basename(path)} is not the drawn "
                         f"cell's file {expected_name}")


def h3_estimate_is_drawable(row, required: "tuple[str, ...]" = ()) -> bool:
    """A threshold row is drawable unless its verdict is the producer's
    INSUFFICIENT string or a quantity the figure places is not finite. An
    unsupported hypothesis is a result and stays drawable."""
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
    """The one summary row of the drawn cell for *outcome*, selected by the
    same stem the panel is read from, or None when it did not estimate."""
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
    """The inferential text of sq2t Figure 2: the D-C intersection-union rule,
    its two one-sided components with the summary's own supported flags, the
    verdict, and the D-D level-jump p set apart as entering no verdict."""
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
    """Each unit's fitted value minus its own regime's FIAR line: the part the
    controls contribute (zero in a bivariate cell)."""
    fiar = panel["fiar"].to_numpy(dtype=float)
    fitted = panel["fitted"].to_numpy(dtype=float)
    a1, a2 = float(panel["alpha_below"].iloc[0]), float(panel["alpha_above"].iloc[0])
    b1, b2 = float(panel["beta_below"].iloc[0]), float(panel["beta_above"].iloc[0])
    below = panel["regime_below"].to_numpy(dtype=bool)
    return np.where(below, fitted - (a1 + b1 * fiar), fitted - (a2 + b2 * fiar))


def _sq2t_regime_lines(panel: pd.DataFrame):
    """The two fitted regime lines as functions of FIAR-in-percent returning
    percentage points, both anchored at the same unweighted mean control
    contribution (D4: one tract, one observation)."""
    a1, a2 = float(panel["alpha_below"].iloc[0]), float(panel["alpha_above"].iloc[0])
    b1, b2 = float(panel["beta_below"].iloc[0]), float(panel["beta_above"].iloc[0])
    offset = float(np.mean(_control_contribution(panel)))
    return (lambda x_pct: (a1 + offset + b1 * (x_pct / 100.0)) * 100.0,
            lambda x_pct: (a2 + offset + b2 * (x_pct / 100.0)) * 100.0,
            (a1, a2, b1, b2))


def _sq2t_binned(panel: pd.DataFrame, n_bins: int = 30, trim=(1.0, 99.0)):
    """Equal-tract mean outcome (pp) per equal-count FIAR bin (%), trimmed to
    *trim* percentiles for display. Returns (x, y, tracts per bin, lo, hi)."""
    fiar = panel["fiar"].to_numpy(dtype=float) * 100.0
    val = panel["outcome_value"].to_numpy(dtype=float) * 100.0
    lo, hi = np.percentile(fiar, list(trim))
    disp = (fiar >= lo) & (fiar <= hi)
    edges = np.unique(np.quantile(fiar[disp], np.linspace(0.0, 1.0, n_bins + 1)))
    idx = np.clip(np.digitize(fiar, edges) - 1, 0, max(len(edges) - 2, 0))
    bx, by, bw = [], [], []
    for b in range(len(edges) - 1):
        mask = disp & (idx == b)
        if int(mask.sum()) < 5:
            continue
        bx.append(float(np.mean(fiar[mask])))
        by.append(float(np.mean(val[mask])))
        bw.append(float(int(mask.sum())))
    return np.array(bx), np.array(by), np.array(bw), float(lo), float(hi)


def _weighted_ecdf(values: np.ndarray, weights: np.ndarray):
    """(sorted values, cumulative weight share) over finite positive weights."""
    ok = np.isfinite(values) & np.isfinite(weights) & (weights > 0)
    v, w = values[ok], weights[ok]
    if v.size == 0:
        return np.array([]), np.array([])
    order = np.argsort(v)
    v, w = v[order], w[order]
    return v, np.cumsum(w) / w.sum()


def draw_hansen_lr_profile(inputs: dict, out_path: str) -> None:
    """Hansen (2000)'s robust LR profile over the trimmed grid for CER, CDI and
    DII (FIAR x bivariate), against the critical line. No band is shaded: the
    sets these data produce are full-support or disconnected, and the primary
    set is the HLS grid bootstrap (sq2t Figure 6)."""
    lr = {}
    for o in _SQ2T_OUTCOMES:
        _check_cell_file(inputs[f"lr_profile_{o}"],
                         core_io.THRESHOLD_H3_LR_PROFILE_FILENAME_TMPL.format(
                             stem=_sq2t_stem(o)))
        d = pd.read_parquet(inputs[f"lr_profile_{o}"])
        if len(d):
            lr[o] = d
    if not lr:
        raise ValueError("every LR profile is empty")

    fig, ax = plt.subplots(figsize=(10.2, 6.0))
    crit = float(next(iter(lr.values()))["lr_critical_value"].iloc[0])
    ymax_target = 0.0
    for o in _SQ2T_OUTCOMES:
        if o not in lr:
            continue
        d = lr[o].sort_values("gamma")
        g = d["gamma"].to_numpy(dtype=float) * 100.0
        lrv = d["lr_robust"].to_numpy(dtype=float)
        primary = o == "CER"
        ax.plot(g, lrv, color=MARGIN_COLORS[o], lw=(2.8 if primary else 1.5),
                alpha=(1.0 if primary else 0.55), zorder=(5 if primary else 3),
                label=_SQ2T_MARGIN[o])
        tau = float(d["tau_hat"].iloc[0]) * 100.0
        ax.axvline(tau, color=MARGIN_COLORS[o], ls="--", lw=(1.5 if primary else 0.9),
                   alpha=(0.9 if primary else 0.45), zorder=2)
        # LR*(tau_hat) = 0 by construction: the marker is a read-the-curve key.
        ax.plot([tau], [0.0], marker="v", ms=8, color=MARGIN_COLORS[o],
                markeredgecolor="white", markeredgewidth=1.0, zorder=8, clip_on=False)
        ax.annotate(f"{GL.TAU_HAT} {GL.abbr(o)} = {tau:.2f}%", xy=(tau, 0.055),
                    xycoords=("data", "axes fraction"), xytext=(4, 0),
                    textcoords="offset points", rotation=90, ha="left", va="bottom",
                    fontsize=7.8, color=MARGIN_COLORS[o],
                    fontweight=("bold" if primary else "normal"), zorder=9,
                    bbox=dict(boxstyle="round,pad=0.16", fc="white", ec="none", alpha=0.8))
        # y-window on the informative trough, not the far-field walls.
        near = lrv[np.abs(g - tau) <= max(2.0, 0.35 * (np.nanmax(g) - np.nanmin(g)))]
        if near.size:
            ymax_target = max(ymax_target, _finite_percentile(near, 95))

    ymax = max(ymax_target, 3.0 * crit)
    lr_peak = max(_finite_max(d["lr_robust"].to_numpy()) for d in lr.values())
    lr_clipped = lr_peak > ymax
    ax.set_ylim(0.0, ymax)
    ax.axhline(crit, color="0.35", ls=":", lw=1.4, zorder=1)
    ax.annotate(f"Hansen (2000) Table I  c = {crit:.2f}   "
                f"(95 % inversion threshold: LR*(γ) at or below this line is accepted)",
                xy=(0.995, crit), xycoords=("axes fraction", "data"), xytext=(0, 4),
                textcoords="offset points", ha="right", va="bottom", fontsize=GL.STYLE_ANNOT,
                color="0.35", zorder=6)
    ax.set_xlabel(f"{GL.label('gamma').capitalize()}  —  {GL.label('FIAR')}")
    ax.set_ylabel(f"LR*ₙ(γ)  —  heteroskedasticity-robust likelihood ratio\n"
                  f"(0 at {GL.TAU_HAT}; higher = the data prefer {GL.TAU_HAT} over γ)")
    ax.grid(True, alpha=0.22, zorder=0)
    ax.legend(loc="upper right", fontsize=8.0, framealpha=0.93)
    fig.suptitle(f"Hansen profile across the three {GL.label('change_indicators', False)}",
                 fontsize=GL.STYLE_TITLE, fontweight="bold", y=0.98)
    ax.set_title("Concentrated objective over the trimmed grid, bivariate fully-switching model, "
                 f"equal-tract, CBO {GL.label('FIAR', False)}"
                 + (f" · y-axis windowed on the trough (peak LR*ₙ = {lr_peak:.0f})"
                    if lr_clipped else ""),
                 fontsize=GL.STYLE_SUBTITLE, color="0.35")
    fig.tight_layout()
    _save(fig, out_path)


def draw_cer_regime_fit(inputs: dict, out_path: str) -> None:
    """The level jump at tau_hat for CER without controls (Appendix E.3): the
    binned outcome with county-clustered CIs and both regime lines in the style
    of sq2t_regime_fits_primary, the two fitted values at tau_hat and the
    descriptive jump between them. No title, no in-figure test box (author
    rulings 2026-10-20, 2026-10-26): the test results go to the caption note."""
    _check_cell_file(inputs["panel_CER"],
                     core_io.THRESHOLD_H3_PANEL_FILENAME_TMPL.format(stem=_sq2t_stem("CER")))
    summary = pd.read_csv(inputs["summary"])
    panel = pd.read_parquet(inputs["panel_CER"])
    r2 = _sq2t_summary_row(summary, "CER")
    n_merged = _units_merged(inputs["units"], panel["unit_id"])      # C20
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

    # Descriptive: the two fitted values and their difference (D9).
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


#: H3 illustration (2026-10-19): the thesis-primary cell of each outcome (D-E).
#: Checked against the summary's is_thesis_primary_cell when drawn, so a change
#: of the primary in 10 fails here instead of drawing the wrong cell.
SQ2T_PRIMARY_SPEC: dict[str, str] = {"CER": "bivariate", "CDI": "censoring_controls",
                                     "DII": "censoring_controls"}
#: Both regime lines take the margin's colour (MARGIN_COLORS, as the LOWESS of
#: sq2_raw_zoom_by_fiar; author ruling 2026-10-20); tau_hat and the gap between
#: the two lines mark the regimes.
SQ2T_FIT_LABEL: str = f"fitted regimes, below and above {GL.TAU_HAT}"


def _sq2t_primary_stem(outcome: str) -> str:
    """The intermediates stem of *outcome*'s thesis-primary cell."""
    return f"{outcome}_{_SQ2T_FIG_CANDIDATE}_{SQ2T_PRIMARY_SPEC[outcome]}"


def adjusted_outcome_pp(panel: pd.DataFrame) -> np.ndarray:
    """Each unit's outcome in pp with its own control contribution replaced by
    the common mean one at which _sq2t_regime_lines draws both lines, so bins of
    it lie on the lines. In a bivariate cell the contribution is zero and the
    outcome is returned unchanged."""
    contribution = _control_contribution(panel)
    value = panel["outcome_value"].to_numpy(dtype=float)
    return 100.0 * (value - (contribution - contribution.mean()))


def draw_regime_fits_primary(inputs: dict, out_path: str) -> None:
    """H3 illustration: per outcome its thesis-primary cell as binned outcome
    against FIAR, both fitted regime lines and tau_hat. A controlled cell shows
    the outcome at the mean control contribution, the level the lines are drawn
    at. Descriptive; draws no verdict. Reads summary, the three panels, units."""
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


def draw_sign_specification(inputs: dict, out_path: str) -> None:
    """delta_beta under every 10b robustness variant, one panel per outcome, each
    with a +-1.96 x HC0 interval; the primary starred. One row per variant in
    every panel, because shared axes share their tick labels."""
    rob = pd.read_csv(inputs["robustness"])
    if rob.empty:
        raise ValueError("no robustness rows")
    produced, requested = set(rob["variant"]), set(_SQ2T_VARIANT_ORDER)
    if produced != requested:
        raise ValueError(f"the artefact's variants differ from the figure's: "
                         f"missing {sorted(requested - produced)}, "
                         f"unrequested {sorted(produced - requested)}")
    pairs = set(zip(rob["variant"], rob["outcome"], strict=True))
    absent = sorted(f"{v}/{o}" for v in _SQ2T_VARIANT_ORDER for o in _SQ2T_OUTCOMES
                    if (v, o) not in pairs
                    and o in _SQ2T_VARIANT_OUTCOMES.get(v, _SQ2T_OUTCOMES))
    if absent:
        raise ValueError(f"no row for {', '.join(absent)}: the panels share a row grid")

    fig, axes = plt.subplots(1, 3, figsize=(16.4, 5.4), sharex=True, sharey=True)
    n_pos_neg = {}
    ys = np.arange(len(_SQ2T_VARIANT_ORDER))[::-1]
    for ax, o in zip(axes, _SQ2T_OUTCOMES, strict=False):
        sub = rob[rob["outcome"] == o]
        drawn, counted = 0, []
        for y, v in zip(ys, _SQ2T_VARIANT_ORDER, strict=False):
            hit = sub[sub["variant"] == v]
            if hit.empty:
                continue
            h = hit.iloc[0]
            if not h3_estimate_is_drawable(h, ("delta_beta",)):
                continue
            bd = float(h["delta_beta"])
            se = float(h.get("delta_beta_se", float("nan")))
            cl, ch = (bd - 1.96 * se, bd + 1.96 * se)
            drawn += 1
            # imposed_cer_tau leaves CER's own fit untouched, and building_only's
            # DII is the headline since SQ2-DED: those rows are the primary row,
            # greyed and not counted.
            if (v, o) in _SQ2T_EQUALS_PRIMARY:
                ax.plot([bd], [y], marker="o", ms=6, mfc="none", mec="0.65", mew=1.2, zorder=3)
                ax.annotate("= primary by construction", xy=(bd, y), xytext=(9, 0),
                            textcoords="offset points", va="center", fontsize=6.3,
                            color="0.55")
                continue
            counted.append(bd)
            primary = v == "primary"
            col = "#c0392b" if bd > 0 else "#1f4e79"
            xerr = ([[max(bd - cl, 0.0)], [max(ch - bd, 0.0)]]
                    if np.isfinite(cl) and np.isfinite(ch) else None)
            ax.errorbar(bd, y, xerr=xerr, fmt=("D" if primary else "o"), color=col,
                        ms=(9 if primary else 6.5), capsize=3.5, lw=(2.1 if primary else 1.4),
                        zorder=(4 if primary else 3),
                        markeredgecolor=("black" if primary else "none"),
                        markeredgewidth=(1.1 if primary else 0))
        if not drawn:
            ax.set_title(f"{GL.cap(_SQ2T_MARGIN[o])} — no estimated variants",
                         fontsize=GL.STYLE_PANEL)
            continue
        ax.axvline(0.0, color="black", lw=1.1, ls="--", zorder=2)
        ax.grid(True, axis="x", alpha=0.24, zorder=0)
        pos = sum(1 for bd in counted if bd > 0)
        n_pos_neg[o] = (pos, len(counted) - pos, len(counted))
        ax.set_title(f"{GL.cap(_SQ2T_MARGIN[o])}\n"
                     f"slope steeper above {GL.TAU_HAT} in {pos} of {len(counted)} "
                     f"specifications",
                     fontsize=GL.STYLE_PANEL, color=MARGIN_COLORS[o])
        ax.set_xlabel(f"β₂ − β₁   (> 0 ⇒ steeper above {GL.TAU_HAT})")
    axes[0].set_yticks(ys)
    axes[0].set_yticklabels([_SQ2T_VARIANT_LABEL.get(v, v) for v in _SQ2T_VARIANT_ORDER],
                            fontsize=7.4)
    axes[0].set_ylim(-0.7, len(_SQ2T_VARIANT_ORDER) - 0.3)
    for ax in axes:
        x0, x1 = ax.get_xlim()
        if x1 > 0:
            ax.axvspan(0, x1, color="#c0392b", alpha=0.045, zorder=0)
    fig.suptitle(f"A steeper slope above {GL.TAU_HAT} is a specification artefact, "
                 f"not a result",
                 fontsize=GL.STYLE_TITLE, fontweight="bold", y=0.99)
    _footnote(fig, SQ2T_FIG3_SUBTITLE, y=0.925, va="top", fontsize=8.4, color="#4a545d")
    fig.tight_layout(rect=(0, 0, 1, 0.90))
    _save(fig, out_path)
    for o, (p, n, t) in n_pos_neg.items():
        print(f"  {o}: beta_above-beta_below > 0 in {p}/{t} specs, < 0 in {n}/{t}")


def draw_margin_consistency(inputs: dict, out_path: str) -> None:
    """CER, CDI and DII each with its own threshold, CER's tau_hat repeated as
    the reference line, and the three point estimates on one strip. An
    unsupported existence test gets a single linear fit and a faint split."""
    summary = pd.read_csv(inputs["summary"])
    panels = {}
    for o in _SQ2T_OUTCOMES:
        _check_cell_file(inputs[f"panel_{o}"],
                         core_io.THRESHOLD_H3_PANEL_FILENAME_TMPL.format(stem=_sq2t_stem(o)))
        panels[o] = pd.read_parquet(inputs[f"panel_{o}"])
    cer_row = _sq2t_summary_row(summary, "CER")
    cer_tau = float(cer_row["tau_hat"]) * 100.0 if cer_row is not None else float("nan")

    fig = plt.figure(figsize=(15.6, 6.6))
    gs = GridSpec(2, 3, figure=fig, height_ratios=[3.1, 1.0], hspace=0.42, wspace=0.24)
    axes = [fig.add_subplot(gs[0, i]) for i in range(3)]
    ax_strip = fig.add_subplot(gs[1, :])

    tau_rows = []
    for ax, o in zip(axes, _SQ2T_OUTCOMES, strict=False):
        r = _sq2t_summary_row(summary, o)
        if r is None:
            ax.set_title(f"{GL.cap(_SQ2T_MARGIN[o])} — estimation failed",
                         fontsize=GL.STYLE_PANEL)
            ax.axis("off")
            continue
        p = panels[o]
        bx, by, _bw, xlo, xhi = _sq2t_binned(p, n_bins=25)
        ax.scatter(bx, by, s=17, color="#bfc7d1", zorder=1, label="equal-tract binned mean")
        supported = bool(r["threshold_supported"])
        tau = float(r["tau_hat"]) * 100.0 if np.isfinite(r["tau_hat"]) else float("nan")
        if supported:
            lo_f, hi_f = _sq2t_regime_lines(p)[:2]
            xs_lo = np.linspace(xlo, tau, 120)
            xs_hi = np.linspace(tau, xhi, 120)
            sl = float(r.get("beta_below_per_0p1pp_fiar", float("nan")))
            sh = float(r.get("beta_above_per_0p1pp_fiar", float("nan")))
            ax.plot(xs_lo, lo_f(xs_lo), color="#2166ac", lw=2.4, zorder=4,
                    label=f"below {GL.TAU_HAT} ({sl:+.3f} pp / 0.1 pp)")
            ax.plot(xs_hi, hi_f(xs_hi), color="#c0392b", lw=2.4, zorder=4,
                    label=f"above {GL.TAU_HAT} ({sh:+.3f} pp / 0.1 pp)")
            tau_rows.append((o, tau, True))
            ax.axvline(tau, color="#111111", lw=1.4, ls="--", zorder=3,
                       label=f"{GL.TAU_HAT} = {tau:.2f}% (point estimate)")
            status = str(r.get("pattern_label", ""))
        else:
            fiar = p["fiar"].to_numpy(dtype=float) * 100.0
            val = p["outcome_value"].to_numpy(dtype=float) * 100.0
            coef = np.polyfit(fiar, val, 1)
            xs = np.linspace(xlo, xhi, 120)
            ax.plot(xs, np.polyval(coef, xs), color="#555555", lw=2.0, zorder=4,
                    label="single linear fit")
            if np.isfinite(tau):
                ax.axvline(tau, color="#9aa0a6", lw=1.0, ls=":", zorder=2,
                           label="candidate split (existence not supported)")
                tau_rows.append((o, tau, False))
            status = ""
        if np.isfinite(cer_tau) and o != "CER":
            ax.axvline(cer_tau, color="#8a6d3b", lw=1.3, ls="-.", alpha=0.85, zorder=3,
                       label=f"{GL.abbr('CER')}'s {GL.TAU_HAT} = {cer_tau:.2f}% (reference)")
        ax.set_title(f"{GL.cap(_SQ2T_MARGIN[o])} — {r['outcome_h3_verdict']}"
                     + (f"\n{status}" if status else ""),
                     fontsize=GL.STYLE_PANEL)
        ax.set_xlabel(GL.label("FIAR_axis"))
        ax.set_ylabel(f"change {GL.period(min(YEARS), max(YEARS))} ({GL.UNIT[o]})")
        ax.grid(True, alpha=0.2, zorder=0)
        ax.legend(fontsize=6.3, loc="best", framealpha=0.9)

    if tau_rows:
        ys = np.arange(len(tau_rows))[::-1]
        for y, (o, t, supp) in zip(ys, tau_rows, strict=False):
            ax_strip.plot([t], [y], marker="o", ls="none", color=MARGIN_COLORS[o], ms=9,
                          alpha=(1.0 if supp else 0.4), zorder=3)
            ax_strip.annotate(f"{t:.2f}%", xy=(t, y), xytext=(0, 9), textcoords="offset points",
                              ha="center", fontsize=GL.STYLE_ANNOT, color=MARGIN_COLORS[o],
                              fontweight="bold")
        if np.isfinite(cer_tau):
            ax_strip.axvline(cer_tau, color="#8a6d3b", lw=1.3, ls="-.", alpha=0.85, zorder=1)
        ax_strip.set_yticks(ys)
        ax_strip.set_yticklabels([f"{o}{'' if supp else '  (existence not supported)'}"
                                  for o, _, supp in tau_rows], fontsize=8.4)
        ax_strip.set_ylim(-0.7, len(tau_rows) - 0.3)
        ax_strip.grid(True, axis="x", alpha=0.25, zorder=0)
        ax_strip.set_xlabel(SQ2T_FIG4_STRIP_XLABEL)
        ax_strip.set_title(SQ2T_FIG4_STRIP_TITLE, fontsize=GL.STYLE_SUBTITLE, color="0.35")
    fig.suptitle(f"Estimated thresholds {GL.TAU_HAT} of the three change indicators on "
                 f"one affordability-ratio axis",
                 fontsize=GL.STYLE_TITLE, fontweight="bold", y=0.985)
    _footnote(fig, GL.sign_note(list(_SQ2T_OUTCOMES)), y=-0.01, va="top", fontsize=GL.STYLE_ANNOT,
              color="#555555")
    _save(fig, out_path)


def draw_household_burden_share(inputs: dict, out_path: str) -> None:
    """Left: policy-weighted ECDF of tract HBS(tau_hat) by neighbourhood income
    tercile. Right: the additive B19001 split of the same burdened households
    by their own income bracket, stacked to each tercile's mean HBS."""
    hbs = pd.read_csv(inputs["hbs"])
    if hbs.empty:
        raise ValueError("threshold_h3_hbs.csv has no rows")
    tau = float(hbs["tau_hat"].iloc[0]) * 100.0
    fig, (ax_a, ax_b) = plt.subplots(1, 2, figsize=(14.0, 5.6),
                                     gridspec_kw={"width_ratios": [1.25, 1.0]})

    legend = []
    for g in ("low", "medium", "high"):
        sub = hbs[hbs["income_tercile"] == g]
        if sub.empty:
            continue
        v, c = _weighted_ecdf(sub["HBS"].to_numpy(dtype=float),
                              sub["weight"].to_numpy(dtype=float))
        if v.size == 0:
            continue
        ax_a.step(v, c, where="post", color=TERCILE_COLORS[g], lw=2.4, zorder=3)
        med = float(np.interp(0.5, c, v))
        ax_a.plot([med], [0.5], marker="o", ms=7, color=TERCILE_COLORS[g],
                  markeredgecolor="white", markeredgewidth=1.1, zorder=5)
        legend.append(Line2D([], [], color=TERCILE_COLORS[g], lw=2.4,
                             label=f"{_SQ2T_TERCILE_LABEL[g]}  (n={len(sub):,} tracts, "
                                   f"median HBS {med:.2f})"))
    ax_a.axhline(0.5, color="0.8", lw=0.9, ls=":", zorder=1)
    ax_a.set_xlim(0, 1)
    ax_a.set_ylim(0, 1)
    ax_a.xaxis.set_major_formatter(mticker.PercentFormatter(xmax=1.0, decimals=0))
    ax_a.yaxis.set_major_formatter(mticker.PercentFormatter(xmax=1.0, decimals=0))
    ax_a.set_xlabel(f"HBS({GL.TAU_HAT})  —  share of the tract's households whose "
                    f"{GL.label('premium', False)}\nwould reach {GL.TAU_HAT} of their income")
    ax_a.set_ylabel(f"cumulative share of policies ({GL.PCT})")
    ax_a.grid(True, alpha=0.24, zorder=0)
    if legend:
        ax_a.legend(handles=legend, loc="lower right", fontsize=8.2, framealpha=0.93)
    ax_a.set_title("Distribution across tracts, by NEIGHBOURHOOD income tercile\n"
                   "(policy-weighted ECDF; ● = weighted median)", fontsize=GL.STYLE_PANEL)

    # The household-bracket palette is one purple hue, outside TERCILE_COLORS:
    # the two panels cut two different variables.
    brackets = [("HBS_low", f"under {GL.USD} 35 thousand", "#4A1486"),
                ("HBS_mid", f"{GL.USD} 35-100 thousand", "#807DBA"),
                ("HBS_high", f"{GL.USD} 100 thousand or more", "#BCBDDC")]
    groups = [g for g in ("low", "medium", "high")
              if not hbs[hbs["income_tercile"] == g].empty]
    xs = np.arange(len(groups))
    bottom = np.zeros(len(groups))
    totals = np.zeros(len(groups))
    for col, lab, cb in brackets:
        vals = []
        for g in groups:
            sub = hbs[hbs["income_tercile"] == g]
            v = sub[col].to_numpy(dtype=float)
            w = sub["weight"].to_numpy(dtype=float)
            ok = np.isfinite(v) & np.isfinite(w) & (w > 0)
            vals.append(float(np.sum(v[ok] * w[ok]) / np.sum(w[ok])) if ok.any() else 0.0)
        vals = np.array(vals)
        ax_b.bar(xs, vals, bottom=bottom, color=cb, edgecolor="white", linewidth=0.9,
                 zorder=3, label=f"households earning {lab}")
        for x, v, b in zip(xs, vals, bottom, strict=False):
            if v > 0.03:
                ax_b.text(x, b + v / 2, f"{v:.2f}", ha="center", va="center", fontsize=8.4,
                          color="white", fontweight="bold", zorder=4)
        bottom = bottom + vals
        totals = bottom
    for x, t in zip(xs, totals, strict=False):
        ax_b.text(x, t, f"HBS = {t:.2f}", ha="center", va="bottom", fontsize=9,
                  fontweight="bold")
    ax_b.set_xticks(xs)
    ax_b.set_xticklabels([_SQ2T_TERCILE_LABEL[g] for g in groups], fontsize=GL.STYLE_TICK)
    for tick, g in zip(ax_b.get_xticklabels(), groups, strict=False):
        tick.set_color(TERCILE_COLORS[g])
        tick.set_fontweight("bold")
    ax_b.set_ylim(0, max(float(totals.max()) * 1.20, 0.1) if totals.size else 1.0)
    ax_b.set_ylabel(f"policy-weighted mean HBS({GL.TAU_HAT})")
    ax_b.grid(True, axis="y", alpha=0.24, zorder=0)
    ax_b.legend(loc="upper right", fontsize=8.2, framealpha=0.93)
    ax_b.set_title("Which households make up that burden, by their OWN income\n"
                   "(additive B19001 split; segments sum to the bar)", fontsize=GL.STYLE_PANEL)

    fig.suptitle(f"Household burden share above {GL.TAU_HAT} = {tau:.2f}% of income, "
                 f"by neighbourhood and own income",
                 fontsize=GL.STYLE_TITLE, fontweight="bold", y=0.99)
    _footnote(fig, "Left and right use DIFFERENT cuts: left groups whole tracts by "
                   "neighbourhood median income; right partitions the burdened households "
                   "by their own B19001 bracket.", y=0.905, va="top", fontsize=7.8,
              color="#8a8f96")
    fig.tight_layout(rect=(0, 0, 1, 0.885))
    _save(fig, out_path)


def _read_exact(path: str) -> pd.DataFrame:
    """A CSV read with round-trip floats and '#' header comments: the Part E
    asserts compare these values with ==, and pandas' default parser can land
    1 ulp off the written value."""
    return pd.read_csv(path, comment="#", float_precision="round_trip")


def _hls_curve(row, lr_profile_path: str, summary: pd.DataFrame):
    """(gamma, QLR_n/xi_hat, n, sse(tau_hat)) for one cell, from artefacts only:
    n (summary) x (sse - sse(tau_hat)) / sse(tau_hat) / xi_hat (set table). The
    SSE route works in all twelve cells, including those where Hansen's eta
    estimate failed and lr_homosk is NaN."""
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
    """Rows of *frame* for cell = (outcome, threshold variable, specification)."""
    outcome, variable, spec = cell
    return frame[(frame["threshold_variable"] == variable) & (frame["outcome"] == outcome)
                 & (frame["specification"] == spec)]


_HLS_TOL = 1e-8


#: Legend labels of the confidence-set figures, in words (author ruling
#: 2026-10-26: no titles, no notation-only labels; the caption explains).
HLS_LBL_STAT: str = "test statistic at the candidate threshold"
HLS_LBL_CRIT: str = "bootstrap critical value (95th percentile), interpolated"
HLS_LBL_SET: str = "95 % confidence set"
HLS_LBL_TILDE: str = "estimate with an imposed kink"
HLS_LBL_MIN: str = "local minima added to the grid"
HLS_LBL_HANSEN: str = "95 % set of Hansen (2000)"
HLS_SPEC_WORDS: dict[str, str] = {"bivariate": "without controls",
                                  "censoring_controls": "with censoring controls"}


def _hls_panel(ax, inputs: dict, cell: tuple[str, str, str], *, legend: bool) -> dict:
    """Draw the HLS grid-bootstrap 95% set of one cell on *ax*: the SSE-derived
    QLR/xi curve, the interpolated bootstrap critical line, the accepted set,
    tau_hat, gamma_tilde, the mandatory local minima and Hansen's set as a bar.
    The threshold variable is drawn in percent (x 100), as the axis label says.

    The derived curve is asserted against the grid table's own qlr_scaled at
    every bootstrap node, and the recomputed hull, measure and component count
    against the set table exactly, before anything is drawn. Returns what was
    drawn (curve deviation, hull, components, measure, tau_hat in percent)."""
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
        # named in the legend, not beside the bar: a label at the bar's end ran
        # over the frame (set reaching the grid edge) or over the kink line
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
    """The caption numbers of one confidence-set panel."""
    lo, hi = d["hull_pct"]
    return (f"{', '.join(_cell_display(cell))}: {GL.TAU_HAT} = {d['tau_pct']:.2f} %; "
            f"95 % set, outer hull {lo:.2f}-{hi:.2f} %, {d['n_components']} component(s), "
            f"accepted width {d['measure_pct']:.2f} percentage points; "
            f"{HLS_LBL_TILDE}: {d['tilde_pct']:.2f} %"
            + ("; full support" if d["full_support"] else ""))


def draw_hls_set(inputs: dict, out_path: str, *, cell: tuple[str, str, str]) -> None:
    """The HLS grid-bootstrap 95% set of one cell (_hls_panel), without title."""
    fig, ax = plt.subplots(figsize=(11.0, 5.6))
    d = _hls_panel(ax, inputs, cell, legend=True)
    _caption_note(_hls_note(cell, d))
    fig.tight_layout()
    _save(fig, out_path)
    print(f"  asserts passed (max curve deviation {d['d_curve']:.3e})")


def draw_hls_sets_primary(inputs: dict, out_path: str) -> None:
    """Appendix E.2: the HLS 95% sets of the three thesis-primary cells
    (SQ2T_PRIMARY_SPEC), one panel each, checked against the summary's
    is_thesis_primary_cell so a change of the primary in 10 fails here."""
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


def draw_hls_set_b999(inputs: dict, out_path: str, *, cell: tuple[str, str, str]) -> None:
    """The B = 399 curve and set of one cell with the B = 999 sensitivity's set
    bounds. The sensitivity run wrote no grid rows, so no B = 999 critical line
    exists to draw, and the figure says so."""
    b999 = _read_exact(inputs["hls_set_b999"])
    brow = _cell_rows(b999, cell)
    if len(brow) != 1:
        raise ValueError(f"{cell}: {len(brow)} rows in threshold_h3_hls_set_b999.csv, "
                         f"expected 1")
    b999r = brow.iloc[0]
    hls_set = _read_exact(inputs["hls_set"])
    crow = _cell_rows(hls_set, cell).iloc[0]
    gsub = _cell_rows(_read_exact(inputs["hls_grid"]), cell).sort_values("gamma_j")
    summary = pd.read_csv(inputs["summary"])
    gam, qlr, _n, _sse_tau = _hls_curve(crow, inputs["lr_profile"], summary)
    crit = np.interp(gam, gsub["gamma_j"].to_numpy(float), gsub["bootstrap_q95"].to_numpy(float))
    acc = qlr <= crit

    s = 100.0                                  # proportion -> percent, display only
    fig, ax = plt.subplots(figsize=(11.0, 5.4))
    col = MARGIN_COLORS.get(cell[0], "#4c72b0")
    ax.plot(s * gam, qlr, color=col, lw=1.4, zorder=3, label=HLS_LBL_STAT)
    ax.plot(s * gam, crit, color="#c44e52", lw=1.2, ls="--", zorder=4,
            label=f"bootstrap critical value, {int(crow.B)} draws")
    ax.fill_between(s * gam, 0, np.nanmax(qlr), where=acc, color=col, alpha=0.16, zorder=1,
                    label=f"95 % confidence set, {int(crow.B)} draws")
    for x, lab in ((float(b999r.hls_set_low), f"outer bounds of the set, {int(b999r.B)} draws"),
                   (float(b999r.hls_set_high), None)):
        ax.axvline(s * x, color="#8172b2", lw=1.5, ls="-.", zorder=6, label=lab)
    ax.axvline(s * float(crow.tau_hat), color="0.1", lw=1.4, zorder=6,
               label=f"{GL.TAU_HAT} (estimated threshold)")
    ax.set_xlabel(f"candidate threshold γ: {GL.label(RAW_VARIABLES[cell[1]])}")
    ax.set_ylabel(f"test statistic (0 at {GL.TAU_HAT})")
    ax.grid(True, alpha=0.22, zorder=0)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=3, fontsize=8.0,
              frameon=False)
    # No title and no in-figure note (author rulings 2026-10-20, 2026-10-26).
    _caption_note(f"{', '.join(_cell_display(cell))}: {int(crow.B)} draws: outer hull "
                  f"{s * float(crow.hls_set_low):.2f}-{s * float(crow.hls_set_high):.2f} %, "
                  f"{int(crow.hls_n_components)} component(s); {int(b999r.B)} draws: outer "
                  f"hull {s * float(b999r.hls_set_low):.2f}-{s * float(b999r.hls_set_high):.2f} "
                  f"%, {int(b999r.hls_n_components)} component(s). No critical line is drawn "
                  f"for {int(b999r.B)} draws: the sensitivity run wrote the set but no "
                  f"per-grid-point critical values.")
    fig.tight_layout()
    _save(fig, out_path)


# #####################################################################
# 11  SQ2 FIGURES: RAW RELATIONSHIPS (sq2_raw_, CL-4.8)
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
#: Author rulings 2026-10-18: the LOWESS line takes the outcome's margin colour
#: (MARGIN_COLORS, as in the H2 context bars); the bin means are neutral.
RAW_BIN_COLOR: str = "#333333"
#: The band of sq2_raw_by_*: the outer hull of the bivariate cell's HLS set
#: (author ruling 2026-10-26; before: Hansen's LR set).
RAW_SET_LABEL: str = "outer bounds of the 95 % confidence set"


def _raw_lowess_legend() -> "tuple[tuple, dict]":
    """One LOWESS legend handle showing the three margin colours side by side,
    and the handler_map that draws it."""
    handle = tuple(Line2D([], [], color=MARGIN_COLORS[o], lw=2.0) for o in _SQ2T_OUTCOMES)
    return handle, {tuple: HandlerTuple(ndivide=None, pad=0.4)}


def cluster_mean_ci(y, cluster) -> "tuple[float, float, int]":
    """The mean of *y*, its CR1 county-clustered standard error and the number
    of clusters G: SE = sqrt(G/(G-1)) * sqrt(sum_g (sum_{i in g} (y_i - mean))^2) / n.
    Unweighted, as 10 weights (one unit = one observation). SE is NaN when G < 2.

    *y* holds the values, *cluster* the county per value. Returns (mean, SE, G)."""
    y = np.asarray(y, dtype=float)
    g = pd.Series(np.asarray(cluster)).astype(str).to_numpy()
    mean = float(y.mean())
    sums = pd.Series(y - mean).groupby(g).sum().to_numpy()
    n_g = len(sums)
    if n_g < 2:
        return mean, float("nan"), n_g
    return mean, float(np.sqrt(n_g / (n_g - 1)) * np.sqrt(np.sum(sums ** 2)) / len(y)), n_g


def raw_bins(x, y, cluster, n_bins: int = RAW_N_BINS) -> pd.DataFrame:
    """*n_bins* x-quantile bins: bin, x_mean, y_mean, se (CR1), n, n_counties.

    *x*, *y* and *cluster* are aligned; bins come from pd.qcut (duplicate edges
    dropped, so fewer bins are possible). Returns one row per bin."""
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
    """The one bivariate summary row of the (outcome, variable) cell."""
    sel = summary[(summary["outcome"] == outcome)
                  & (summary["threshold_variable"] == variable)
                  & (summary["specification"] == "bivariate")]
    if len(sel) != 1:
        raise ValueError(f"{outcome} x {variable}: {len(sel)} bivariate summary rows, "
                         "expected exactly one")
    return sel.iloc[0]


def _raw_units(inputs: dict) -> pd.DataFrame:
    """The unit map (county, is_merged) indexed by unit_id as text."""
    units = (pd.read_parquet(inputs["units"], columns=["unit_id", "county", "is_merged"])
             .drop_duplicates("unit_id"))
    return units.set_index(units["unit_id"].astype(str))


def _raw_cell(inputs: dict, o: str, variable: str, units: pd.DataFrame) -> dict:
    """The (outcome *o*, *variable*) bivariate cell in percent: x, y and the
    county per finite unit, n_merged among them. Checks the file name, the
    variable, unique unit ids and a county for every unit."""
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
    """Three panels (CER, CDI, DII) against *variable* ("FIAR" or "poverty").

    Returns what each panel drew (bins, points clipped, the tau_hat line), so a
    test can check the figure without reading pixels; run() ignores it."""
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


#: Detail view (author rulings 2026-10-18): no unit points, one y-scale per
#: panel fitted to the bin CIs and the LOWESS curve (zero always inside), x
#: limited to the 1st-99th percentile, no tau_hat and no LR set. The full view
#: above stays (appendix): it alone shows the unit dispersion and tau_hat.
RAW_ZOOM_PAD: float = 0.08


def draw_raw_relationship_zoom(inputs: dict, out_path: str, *, variable: str) -> dict:
    """Detail view of draw_raw_relationship: the same cells, bins and LOWESS,
    on axes zoomed to them. Returns per outcome the bins, n, xlim and ylim."""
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
_P04 = "04_acs_data_load.py"
_P07 = "07_acs_nfip_match.py"
_P07B = "07b_tract_units.py"
_P09 = "09_SQ1_national.py"
_P09B = "09b_SQ1_robustness.py"
_P09C = "09c_FIAR_response_link.py"
_P10T = "10_SQ2_threshold.py"
_P10B = "10b_SQ2_robustness.py"
_CODE = "(source code; not a data input)"
_MAX_YEAR = max(YEARS)

_ACS = {t: Input(f"data/raw/acs_{t}_{{year}}.parquet", (), _P04)
        for t in ("B19001", "B19013", "B25003", "B25091", "B17001")}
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
_PCT = Input(f"output/tables/sq1/primary/{core_io.SQ1_PERCENTILES_TABLE}",
             ("year", "P50", "P90", "P95"), _P09)
_BENCH = Input(f"output/tables/sq1/primary/03_benchmark_comparison_{_MAX_YEAR}.csv", (), _P09)
_CONTEXT = Input("output/tables/sq1/primary/"
                 f"05_context_change_{min(YEARS)}_{_MAX_YEAR}.csv", (), _P09)
# SQ1-2020 (09f): the 2020 benchmark's tract file (untracked, like _FIAR) and tables.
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
_CPI = Input(f"data/reference/{core_io.CPI_U_REFERENCE_FILENAME}", ("year", "index_value"),
             core_io.TRACKED_REFERENCE_ORIGIN)
_SQ1_CORE = Input("src/sq1_core.py", (), _CODE)
_R05 = Input(f"output/tables/sq1/robustness/{core_io.SQ1_R05_TABLE}",
             ("kind", "ratio", "year", "estimate", "ci_low", "ci_high", "p_value_holm",
              "bootstrap_draws"), _P09B)
_GRADIENT = Input(f"output/tables/sq1/primary/response/{core_io.FIAR_RESPONSE_GRADIENT_TABLE}",
                  ("fiar_definition", "outcome", "scope", "fiar_pw_median", "y_pw_mean",
                   "y_pw_ci_lo", "y_pw_ci_hi"), _P09C)

# C20: the unit map gives each 07b tract UNIT its county and its member 2020 tracts.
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
_HLS_B999 = Input(f"output/tables/sq2/robustness/{core_io.THRESHOLD_H3_HLS_SET_B999_TABLE}",
                  (), _P10B)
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
_B999_CELL = ("CDI", "FIAR", "censoring_controls")


def _hls_stem(cell: tuple[str, str, str], suffix: str = "") -> str:
    """sq2t_fig6[b]_hls_set_<outcome>_<variable>_<spec>[_b999], lower case."""
    outcome, variable, spec = (c.lower() for c in cell)
    return f"sq2t_fig6{'b' if suffix else ''}_hls_set_{outcome}_{variable}_{spec}{suffix}"


def _unmatched(*columns: str) -> dict[str, Input]:
    return {"unmatched": _cols(_UNMATCHED, *columns)}


def _state_share(stem: str, table: str, total: str, part: str, xlabel: str,
                 title: str) -> Figure:
    return Figure(stem, "data",
                  _per_year(table.lower(), _cols(_ACS[table], "state_abbr", total, part)),
                  functools.partial(draw_state_share_bars, table=table.lower(), total=total,
                                    part=part, xlabel=xlabel, title=title))


def _hls_inputs(cell: tuple[str, str, str]) -> dict[str, Input]:
    return {"lr_profile": Input(_LR_PROFILE[cell], ("gamma", "sse"), _P10T),
            "hls_set": _HLS_SET, "hls_grid": _HLS_GRID,
            "summary": _cols(_SUMMARY, "n_tracts"), "mandatory": _MANDATORY}


FIGURES: tuple[Figure, ...] = (
    # ---------------- data: data and method figures -----------------------
    Figure("income_distribution_national", "data",
           _per_year("b19001", _cols(_ACS["B19001"], *B19001_BINS)),
           draw_income_distribution_national),
    _state_share("owner_occupied_share_by_state_B25003", "B25003", "tenure_total",
                 "owner_occupied",
                 GL.label("owner_occupancy").capitalize(),
                 f"{GL.label('owner_occupancy', False).capitalize()} by State (ACS B25003)"),
    _state_share("free_and_clear_share_by_state_B25091", "B25091", "owner_units_total",
                 "without_mortgage",
                 GL.cap(GL.label("free_and_clear")),
                 f"{GL.cap(GL.label('free_and_clear', False))} by State (ACS B25091)"),
    _state_share("poverty_share_by_state_B17001", "B17001", "poverty_total", "below_poverty",
                 GL.label("poverty").capitalize(),
                 f"{GL.label('poverty', False).capitalize()} by State (ACS B17001)"),
    Figure("tract_corr_owner_occupied_vs_free_and_clear", "data",
           {**_per_year("b25003", _cols(_ACS["B25003"], "fips11", "tenure_total",
                                        "owner_occupied")),
            **_per_year("b25091", _cols(_ACS["B25091"], "fips11", "owner_units_total",
                                        "without_mortgage"))},
           draw_owner_vs_free_and_clear),
    Figure("nfip_policies_per_tract_distribution", "data",
           {"nfip": _cols(_NFIP, "censusTract", "policyEffectiveDate",
                          "policyTerminationDate")},
           draw_policies_per_tract),
    *(Figure(f"acs_mismatch_by_state_{y}", "data",
             _unmatched("year", "propertyState", "category", "fips11"),
             functools.partial(draw_acs_mismatch_by_state, year=y)) for y in YEARS),
    Figure("attrition_waterfall", "data",
           {"audit": _AUDIT,
            **_unmatched("fips11", "year", "category", "n_policies")},
           draw_attrition_waterfall),
    Figure("nfip_sample_flow", "data",
           {"raw": _NFIP_RAW, "prefiltered": _NFIP_PRE, "analysis": _NFIP,
            "audit": _cols(_AUDIT, "year", "n_tracts_in_force_raw",
                           "n_policies_in_force_raw")},
           draw_nfip_sample_flow),
    Figure("unmatched_tracts_by_cause_and_state", "data",
           _unmatched("propertyState", "category", "fips11", "state_fips"),
           draw_unmatched_by_cause_and_state),

    # ---------------- sq1 --------------------------------------------------
    Figure("tract_corr_income_vs_fiar_median", "sq1",
           _per_year("fiar", _cols(_FIAR, "fips11", "median_hh_income", "FIAR_median")),
           functools.partial(draw_income_vs_fiar, fiar_col="FIAR_median", color="steelblue",
                             pin_origin=True, panel_title_size=GL.STYLE_PANEL,
                             legend_size=GL.STYLE_LEGEND, ylabel=GL.label("FIAR_axis"),
                             title=f"Tract-level correlation: "
                                   f"{GL.label('income', False)} vs the "
                                   f"{GL.label('FIAR', False)}")),
    Figure("tract_corr_income_vs_fiar_choi", "sq1",
           _per_year("fiar", _cols(_FIAR, "fips11", "median_hh_income", "FIAR_mean")),
           functools.partial(draw_income_vs_fiar, fiar_col="FIAR_mean", color="darkorange",
                             pin_origin=False, panel_title_size=None, legend_size=9,
                             ylabel=f"{GL.label('FIAR_axis')}, {GL.label('premium_mean', False)}",
                             title=f"Tract-level correlation: {GL.label('income', False)} "
                                   f"vs the {GL.label('FIAR', False)}, mean premium\n"
                                   f"(B19013 × NFIP, one dot = one Census tract)")),
    Figure("tract_corr_income_vs_fiar_median_by_contents", "sq1",
           _per_year("fiar", _cols(_FIAR, "fips11", "median_hh_income", "FIAR_median",
                                   "share_with_contents")),
           functools.partial(draw_income_vs_fiar_by_contents, fiar_col="FIAR_median",
                             ylabel=f"{GL.label('FIAR_axis')}, {GL.label('premium', False)}",
                             title=f"Tract-level correlation: {GL.label('income', False)} "
                                   f"vs the {GL.label('FIAR', False)}, by contents cover")),
    Figure("tract_corr_income_vs_fiar_choi_by_contents", "sq1",
           _per_year("fiar", _cols(_FIAR, "fips11", "median_hh_income", "FIAR_mean",
                                   "share_with_contents")),
           functools.partial(draw_income_vs_fiar_by_contents, fiar_col="FIAR_mean",
                             ylabel=f"{GL.label('FIAR_axis')}, {GL.label('premium_mean', False)}",
                             title=f"Tract-level correlation: {GL.label('income', False)} "
                                   f"vs the {GL.label('FIAR', False)} (mean premium), by "
                                   f"contents cover")),
    # CL-4.10: one figure in USD replaces premium_vs_income_growth and
    # premium_vs_income_growth_2016_2024 (both index figures)
    # D3.3 item 3: REAL only; the premium is the median across policies (09's
    # table 05), the income the median across policies (fiar_tract).
    Figure("premium_and_income_2016_2024", "sq1",
           {**_per_year("fiar", _cols(_FIAR, "n_policies", "median_premium",
                                      "median_hh_income")),
            "sq1_core": _SQ1_CORE,
            "benchmark": _cols(_BENCH, "cbo_premium_benchmark_usd",
                               "cbo_premium_benchmark_real_usd",
                               "premium_deflator_series_id"),
            "context": _cols(_CONTEXT, "year", "policy_level_median_premium_nominal",
                             "policy_level_median_premium_real",
                             "real_terms_reference_year"),
            "cpi": _CPI},
           draw_premium_and_income),
    # Section 4.1, Figure 4 (author rulings 2026-10-18): one log and one linear version.
    *(Figure(f"premium_vs_income_{scale}", "sq1",
             {"fiar": _cols(_FIAR_MAX, "median_premium", "median_hh_income")},
             functools.partial(draw_premium_vs_income, log_axes=scale == "log"))
      for scale in ("log", "linear")),
    Figure("h1_fiar_distribution_vs_benchmarks", "sq1",
           {"fiar_max": _cols(_FIAR_MAX, "FIAR_median", "n_policies"),
            "percentiles": _PCT,
            "benchmark": _cols(_BENCH, "benchmark_id", "benchmark_value")},
           draw_h1_distribution),
    # H1 (2026-10-19): the SQ1 sample as in-force policies per 0.5-point FIAR band.
    Figure("h1_fiar_policies_by_band", "sq1",
           {"fiar_max": _cols(_FIAR_MAX, "FIAR_median", "n_policies"),
            "audit": _cols(_AUDIT, "year", "n_tracts", "n_policies")},
           draw_h1_policies_by_band),
    Figure("fiar_benchmark_comparison", "sq1",
           {"benchmark": _cols(_BENCH, "benchmark_id", "estimate", "ci_low", "ci_high",
                               "benchmark_value", "difference_percentage_points",
                               "relative_difference_percent", "h1_verdict_this_benchmark",
                               "bootstrap_draws")},
           draw_benchmark_comparison),
    # Section 4.2 (2026-10-18): the H1 comparison with the 2020 snapshot on one axis.
    Figure("fiar_benchmark_2016_2020_2024", "sq1",
           {key: _cols(inp, "benchmark_id", "benchmark_value", "year", "estimate", "ci_low",
                       "ci_high", "difference_percentage_points", "n_tracts",
                       "bootstrap_draws")
            for key, inp in (("bench_2020", _BENCH_2020), ("bench_2024", _BENCH))},
           draw_benchmark_timeline),
    Figure("fiar_upper_tail_concentration", "sq1", {"r05": _R05}, draw_upper_tail),
    Figure("fiar_distribution_shift_2023_2024", "sq1",
           {**_per_year("fiar", _cols(_FIAR, "FIAR_median", "n_policies")),
            "percentiles": _PCT},
           draw_distribution_shift),
    # SQ1-2020: the pre-registered 2020 benchmark beside 2024, equal-tract (09f)
    Figure("fiar_benchmark_2020_vs_2024", "sq1",
           {"fiar_2020": _FIAR_2020,
            "fiar_2024": _cols(_FIAR_MAX, "FIAR_median"),
            "comparison": _COMP_2020,
            "bench_2020": _BENCH_2020,
            "bench_2024": _cols(_BENCH, "benchmark_id", "benchmark_value"),
            "attrition": _ATTR_2020},
           draw_benchmark_2020_vs_2024),
    Figure("h1_fiar_burden_lorenz", "sq1",
           {"fiar_max": _cols(_FIAR_MAX, "FIAR_median", "n_policies"), "percentiles": _PCT},
           draw_lorenz),
    *(Figure("nfip_coverage_by_income_tercile" if y == _MAX_YEAR
             else f"nfip_coverage_by_income_tercile_{y}", "sq1",
             {"b19013": replace(_ACS["B19013"], path=_ACS["B19013"].path.format(year=y),
                                columns=("fips11", "median_hh_income")),
              "nfip": _cols(_NFIP, "censusTract")},
             functools.partial(draw_coverage_by_income_tercile, year=y)) for y in YEARS),
    *(Figure(f"fiar_response_{o}_CBO", "sq1", {"gradient": _GRADIENT},
             functools.partial(draw_fiar_response, outcome=o, definition="CBO"))
      for o in ("CER", "CDI", "DII")),

    # ---------------- sq2: indicators --------------------------------------

    # ---------------- sq2: the H3 threshold --------------------------------
    # Section 4.3, H2 context (2026-10-18): universe totals at three year-ends.
    Figure("h2_policies_and_coverage_2023_2025", "sq2", {"nfip": _NFIP_PASS},
           draw_h2_universe_totals),
    Figure("h2_per_policy_coverage_deductible_2023_2025", "sq2", {"nfip": _NFIP_PASS},
           draw_h2_per_policy),
    Figure("sq2t_fig1_hansen_lr_profile", "sq2",
           {f"lr_profile_{o}": Input(_LR_PROFILE[(o, "FIAR", "bivariate")],
                                     ("gamma", "lr_robust", "tau_hat", "lr_critical_value",
                                      "accepted_robust", "tau_ci_covers_full_support"), _P10T)
            for o in _SQ2T_OUTCOMES},
           draw_hansen_lr_profile),
    Figure("sq2t_fig2_cer_regime_level_shift", "sq2",
           {"summary": _cols(_SUMMARY, *SQ2T_FIG2_SUMMARY_COLUMNS),
            "panel_CER": _cols(_PANEL["CER"], "unit_id", "fiar", "fitted", "outcome_value",
                               "regime_below", "alpha_below", "alpha_above", "beta_below",
                               "beta_above", "tau_hat"),
            "units": _UNITS},
           draw_cer_regime_fit),
    # H3 illustration (2026-10-19): the three thesis-primary cells, regime lines, tau_hat.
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
    Figure("sq2t_fig3_h3_sign_specification_artifact", "sq2",
           {"robustness": Input(
                f"output/tables/sq2/robustness/{core_io.THRESHOLD_H3_ROBUSTNESS_TABLE}",
                                ("outcome", "variant", "delta_beta", "delta_beta_se",
                                 "verdict", "slope_increase_supported"), _P10B)},
           draw_sign_specification),
    Figure("sq2t_fig4_margin_consistency_at_cer_break", "sq2",
           {"summary": _cols(_SUMMARY, *SQ2T_FIG4_SUMMARY_COLUMNS),
            **{f"panel_{o}": _cols(_PANEL[o], "fiar", "fitted", "outcome_value",
                                   "regime_below") for o in _SQ2T_OUTCOMES}},
           draw_margin_consistency),
    # ---------------- sq2: raw relationships (CL-4.8) ----------------------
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
    *(Figure(f"sq2_raw_zoom_by_{v.lower()}", "sq2",
             {**{f"panel_{o}": Input(
                     _PANEL_PATH_TMPL.format(stem=f"{o}_{v}_bivariate"),
                     ("unit_id", "fiar", "outcome_value", "threshold_variable"), _P10T)
                 for o in _SQ2T_OUTCOMES},
              "units": _cols(_UNITS, "unit_id", "county", "is_merged")},
             functools.partial(draw_raw_relationship_zoom, variable=v))
      for v in RAW_VARIABLES),
    Figure("sq2t_fig5_household_burden_share_distribution", "sq2",
           {"hbs": Input(f"output/tables/sq2/primary/{core_io.THRESHOLD_H3_HBS_TABLE}",
                         ("tau_hat", "income_tercile", "HBS", "HBS_low", "HBS_mid",
                          "HBS_high", "weight", "premium_column"), _P10T)},
           draw_household_burden_share),
    *(Figure(_hls_stem(cell), "sq2", _hls_inputs(cell),
             functools.partial(draw_hls_set, cell=cell)) for cell in _LR_PROFILE),
    # Appendix E.2 (2026-10-26): the three thesis-primary cells in one figure.
    Figure("sq2t_hls_sets_primary", "sq2",
           {**{f"lr_profile_{o}": Input(_LR_PROFILE[(o, _SQ2T_FIG_CANDIDATE,
                                                      SQ2T_PRIMARY_SPEC[o])],
                                        ("gamma", "sse"), _P10T) for o in _SQ2T_OUTCOMES},
            "hls_set": _HLS_SET, "hls_grid": _HLS_GRID, "mandatory": _MANDATORY,
            "summary": _cols(_SUMMARY, "n_tracts", "intermediates_stem",
                             "is_thesis_primary_cell")},
           draw_hls_sets_primary),
    Figure(_hls_stem(_B999_CELL, "_b999"), "sq2",
           {"lr_profile": Input(_LR_PROFILE[_B999_CELL], ("gamma", "sse"), _P10T),
            "hls_set": _cols(_HLS_SET), "hls_grid": _cols(_HLS_GRID, "gamma_j", "bootstrap_q95"),
            "hls_set_b999": _HLS_B999, "summary": _cols(_SUMMARY, "n_tracts")},
           functools.partial(draw_hls_set_b999, cell=_B999_CELL)),
)


# #####################################################################
# 13  THE STAGE
# #####################################################################

def _abs(base_dir: str, rel: str) -> str:
    """*rel* under *base_dir*; in a pass, a shared input (SHARED_INPUT_PREFIXES)
    under the repository root instead (PASS-1)."""
    if rel.startswith(SHARED_INPUT_PREFIXES) and not core_io.run_context().is_primary:
        base_dir = BASE_DIR
    return os.path.join(base_dir, *rel.split("/"))


def in_this_run(fig: "Figure") -> bool:
    """Every figure on the primary pass; PASS_FIGURE_PREFIXES in a pass.

    *fig* is the registered figure. Returns whether it is drawn in this run."""
    return (core_io.run_context().is_primary
            or fig.stem.startswith(PASS_FIGURE_PREFIXES))


def stage_inputs(base_dir: str = RUN_ROOT) -> list[core_io.StageInput]:
    """Every data file FIGURES declares, once. All optional: a missing input
    stops only the figures that declare it, and they are recorded as not drawn.
    Source files (.py) are code, recorded by git, and excluded."""
    seen: dict[str, Input] = {}
    for fig in filter(in_this_run, FIGURES):
        for inp in fig.inputs.values():
            if not inp.path.endswith(".py") and inp.path not in seen:
                seen[inp.path] = inp
    return [core_io.StageInput(path=_abs(base_dir, p), produced_by=i.produced_by,
                               optional=True) for p, i in seen.items()]


def _tabular_columns(path: str) -> set[str]:
    """Column names of a CSV or parquet file without reading its rows."""
    if path.endswith(".parquet"):
        import pyarrow.parquet as pq
        return set(pq.read_schema(path).names)
    return set(pd.read_csv(path, nrows=0, comment="#").columns)


def unmet_inputs(fig: Figure, base_dir: str, schemas: dict) -> "str | None":
    """Why *fig* cannot be drawn from what is on disk, or None.

    *fig* is the registered figure, *base_dir* the root its inputs are under,
    *schemas* a cache of column sets per input path (filled in place). Returns the
    first reason (an absent input, then missing declared columns), or None."""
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
    """Draw every registered figure that can be drawn; return the exit code.

    *base_dir* is the root inputs are read and figures written under; *force*
    redraws existing PNGs, *allow_stale* runs over stale inputs (recorded) and
    *allow_dirty* on a dirty working tree. A draw that raises or writes no PNG is
    recorded as not drawn. Writes the manifest when at least one figure was drawn.
    Returns 1 when a figure was not drawn for a non-benign reason, else 0."""
    started = time.time()
    # git lives at the repository root, not under a pass root (PASS-1).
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
                                               if os.path.exists(i.path)]),   # PASS-1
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
    """Entry point: parse --force, --allow-stale and --allow-dirty and run().

    *argv* are the arguments (None: sys.argv). Returns run()'s exit code."""
    core_io.utf8_console()      # F-48: UTF-8 console, whatever the caller set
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
    families = {getattr(f.draw, "func", f.draw).__name__ for f in FIGURES}
    lines = [f"    {g:<12} {sum(f.group == g for f in FIGURES):>3} figures" for g in GROUPS]
    lines.append(f"    {'total':<12} {len(FIGURES):>3} figures, {len(families)} draw functions")
    return "\n".join(lines) + "\n"


__doc__ = (__doc__ or "") + _counts()


if __name__ == "__main__":
    raise SystemExit(main())
