"""
13B_SQ3_FIGURES.PY — the figures of the reconstructed SQ3 Equity stage.

WHY A SEPARATE STAGE
--------------------
`13_figures.py` is the project's general figure pipeline and remains so. The
Equity reconstruction deleted nineteen of its figure stems — every one drew an
artefact or a concept the reconstruction retired — and the replacements are
here, beside the analysis that produces their inputs, rather than grafted onto a
12,000-line file whose other 73 figures are unaffected.

WHAT IS DRAWN, AND WHAT IS DELIBERATELY NOT
--------------------------------------------
  LANDSCAPE   observed-presence map · the continuous relative-presence
              distribution · expected flood-loss risk · the protection-gap
              hotspot map · the CRS landscape
  H6a         the four 2024 margins, ONE PANEL EACH
  H6b         the four 2023->2024 change margins, one panel each, on the
              FROZEN 2023-baseline control specification. The contemporaneous-
              control sensitivity is deliberately NOT drawn beside it as a
              second coefficient: two coefficients on one axis read as two
              co-primary results.
  RACE        the compact R1 / R2 distributional association figure
  H7          the burden-level misclassification curves

THE FOUR MARGINS ARE NEVER PUT ON ONE AXIS. Their units are percentage points of
a probability, dollars, percentage points of a share and dollars again — four
different quantities. A single axis would need a standardisation nobody has
approved for presentation, and a standardised coefficient is comparable across
metrics precisely because it is interpretable in none of their units. Each
margin therefore gets its own panel with its own scale and its own unit printed
on it.

NOTHING HERE RECOMPUTES AN ESTIMATE. Every value drawn is read from an artefact
the analysis stages wrote. Where a number is derived it is arithmetic on
published columns.

TERMINOLOGY. Modelled expected annual flood loss, never flood exposure.
Relative observed NFIP presence, never take-up or penetration. Contents coverage
share, never contents take-up. Potential protection-gap hotspots, never
underinsured tracts.

INPUT   output/tables/sq3/{landscape,h6a_levels,h6b_changes,race,h7_measurement}/
OUTPUT  output/figures/sq3_equity/
"""

from __future__ import annotations

import argparse
import os
import sys
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.collections import PolyCollection

# Repo root first, as every other stage does: sq3_equity_core resolves the run's
# years at import, which imports config from the root (X-018).
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import core_io
import sq3_equity_core as C

BASE_DIR = C.BASE_DIR
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR or
# FIA_UNIVERSE is set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass or universe tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()
YEAR = C.YEAR
FIG_DIR = os.path.join(BASE_DIR, "output", "figures", "sq3_equity")

ANALYSIS_NAME = "SQ3 Equity — reconstructed figure set"
LOG_PATH = os.path.join("output", "logs", "sq3_equity_figures.log")
OUT_MANIFEST = os.path.join("output", "tables", "sq3", "sq3_figures_manifest.json")

# Non-contiguous states, outside every CONUS window drawn here.
NONCONTIG = ("02", "15", "60", "66", "69", "72", "78")

# One colour per presence class, used identically on every landscape figure so a
# reader learns the encoding once.
CLASS_COLOURS = {0: "#b2182b", 1: "#f4a582", 2: "#2166ac", C.PRESENCE_UNDEFINED: "#999999"}
CLASS_SHORT = {0: "none observed", 1: "lower positive", 2: "higher positive",
               C.PRESENCE_UNDEFINED: "ratio undefined"}

_WRITTEN: list[str] = []


def _save(fig, stem: str, note: str) -> None:
    os.makedirs(FIG_DIR, exist_ok=True)
    p = os.path.join(FIG_DIR, f"{stem}.png")
    fig.savefig(p, dpi=150, bbox_inches="tight")
    plt.close(fig)
    _WRITTEN.append(core_io.project_relative(p, BASE_DIR))
    print(f"  saved {stem}.png — {note}")


def _read(*parts: str) -> "pd.DataFrame | None":
    p = os.path.join(C.SQ3_DIR, *parts)
    if not os.path.exists(p):
        print(f"  SKIPPED: missing {os.path.relpath(p, BASE_DIR)} — run the "
              f"analysis stage first. A missing artefact must never look like "
              f"an empty result.")
        return None
    return pd.read_csv(p)


def _tract_rings(shp_path: str):
    """(polygon rings, matching GEOIDs) from a Census tract shapefile.

    One ring per entry with its GEOID repeated alongside, which is the shape a
    PolyCollection wants: a multi-part tract contributes several polygons that
    must all carry the same value.
    """
    import shapefile as pyshp
    sf = pyshp.Reader(shp_path)
    gi = [f[0] for f in sf.fields[1:]].index("GEOID")
    polys, geoids = [], []
    for shp, rec in zip(sf.iterShapes(), sf.iterRecords()):
        if shp is None or rec is None:
            continue
        g = str(rec[gi]).zfill(11)
        if g[:2] in NONCONTIG:
            continue
        pts = shp.points
        parts = list(shp.parts) + [len(pts)]
        for i in range(len(parts) - 1):
            ring = pts[parts[i]:parts[i + 1]]
            if len(ring) >= 3:
                polys.append(np.asarray(ring, dtype=float))
                geoids.append(g)
    return polys, geoids


def _shp_path() -> "str | None":
    p = os.path.join(BASE_DIR, "data", "raw", "geo", "us_tracts",
                     "cb_2020_us_tract_500k.shp")
    return p if os.path.exists(p) else None


def _conus_map(ax, polys, geoids, value_by_geoid, colour_of, title: str):
    """Draw a CONUS tract choropleth. Tracts with no value are left uncoloured.

    An uncoloured tract means NO VALUE, not zero: the two must not be drawn the
    same way, which is why the missing set gets the background rather than the
    bottom of the colour scale.
    """
    faces, drawn = [], 0
    for ring, g in zip(polys, geoids):
        v = value_by_geoid.get(g)
        if v is None:
            faces.append((ring, "#eeeeee"))
            continue
        faces.append((ring, colour_of(v)))
        drawn += 1
    pc = PolyCollection([f[0] for f in faces], facecolors=[f[1] for f in faces],
                        edgecolors="none", linewidths=0.0)
    ax.add_collection(pc)
    ax.set_xlim(-125, -66)
    ax.set_ylim(24, 50)
    ax.set_aspect(1.3)
    ax.axis("off")
    ax.set_title(title, fontsize=11, loc="left")
    return drawn


# ---------------------------------------------------------------------------
# LANDSCAPE
# ---------------------------------------------------------------------------
def fig_presence_map(tracts: pd.DataFrame) -> None:
    """Where observed NFIP presence is, and where it is not."""
    shp = _shp_path()
    if shp is None:
        print("  SKIPPED presence map: the Census tract shapefile is not on "
              "this tree (data/raw/geo/us_tracts/).")
        return
    polys, geoids = _tract_rings(shp)
    vals = dict(zip(tracts["fips"].astype(str).str.zfill(11),
                    tracts["presence_class"]))
    fig, ax = plt.subplots(figsize=(13, 8))
    n = _conus_map(ax, polys, geoids, vals,
                   lambda v: CLASS_COLOURS.get(int(v), "#999999"),
                   f"Observed NFIP presence by census tract, {YEAR} (CONUS)")
    handles = [plt.Rectangle((0, 0), 1, 1, fc=CLASS_COLOURS[k])
               for k in (0, 1, 2, C.PRESENCE_UNDEFINED)]
    ax.legend(handles, [CLASS_SHORT[k] for k in (0, 1, 2, C.PRESENCE_UNDEFINED)],
              loc="lower left", frameon=False, fontsize=9, ncol=2)
    ax.text(0, -0.04,
            "Lower / higher split at the national median of the continuous "
            f"{C.RATIO_SHORT_LABEL}\namong tracts with at least one observed "
            "policy and a positive owner-occupied single-family denominator.\n"
            "The ratio is a policy-to-stock ratio — not a take-up, penetration "
            "or coverage rate.",
            transform=ax.transAxes, fontsize=8, color="#444444", va="top")
    _save(fig, "landscape_presence_map", f"{n:,} tract polygons classified")


def fig_relative_presence_distribution(tracts: pd.DataFrame,
                                       dist: pd.DataFrame) -> None:
    """The continuous ratio among positive tracts, on a log axis.

    A LOG axis because the quantity spans four orders of magnitude: the positive
    median is under 1% and the 90th percentile is over 10%, so a linear axis
    would render the whole distribution as a spike at zero and say nothing.
    """
    pos = tracts[(tracts["presence_class"] > 0)
                 & tracts[C.RATIO_COL].notna()
                 & (tracts[C.RATIO_COL] > 0)]
    v = pos[C.RATIO_COL].to_numpy(float)
    cut = float(tracts["presence_cut_value"].iloc[0])
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.hist(np.log10(v), bins=80, color="#4575b4", edgecolor="none")
    ax.axvline(np.log10(cut), color="#b2182b", lw=1.6,
               label=f"national median of the positive ratio = {cut:.4f}")
    ax.axvline(0.0, color="#333333", lw=1.0, ls=":",
               label=f"ratio = 1 ({int(tracts['ratio_gt_1'].fillna(False).sum())} "
                     f"tracts above it, never clipped)")
    ticks = [-4, -3, -2, -1, 0]
    ax.set_xticks(ticks)
    ax.set_xticklabels([f"{10.0 ** t:g}" for t in ticks])
    ax.set_xlabel(f"{C.RATIO_SHORT_LABEL}  ({C.RATIO_FORMULA})  — log scale")
    ax.set_ylabel("census tracts")
    ax.set_title(f"Relative observed NFIP presence among tracts with at least "
                 f"one observed policy, {YEAR}", fontsize=11, loc="left")
    ax.legend(frameon=False, fontsize=9)
    zero = int((tracts["presence_class"] == 0).sum())
    ax.text(0, -0.20,
            f"{zero:,} tracts have NO observed NFIP policy and are absent from "
            f"this axis, not plotted at zero.\n"
            f"Denominator: {C.RATIO_DENOMINATOR}.\n"
            f"NOT a take-up, penetration, insurance or coverage rate — the "
            f"denominator is broader than the population that can appear in the "
            f"numerator.",
            transform=ax.transAxes, fontsize=8, color="#444444", va="top")
    _save(fig, "landscape_relative_presence_distribution",
          f"{len(v):,} positive tracts")


def fig_flood_risk(risk: pd.DataFrame) -> None:
    """Modelled expected annual flood loss across the poverty and income axes."""
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.6))
    for ax, axis, lab in ((axes[0], "poverty_pct", "tract poverty rate decile"),
                          (axes[1], "median_hh_income",
                           "median household income decile")):
        d = risk[risk["axis"] == axis].sort_values("decile")
        if d.empty:
            continue
        ax.plot(d["decile"], d["median_flood_eal_dollars"], "o-",
                color="#2166ac", label="median")
        ax.plot(d["decile"], d["p90_flood_eal_dollars"], "s--",
                color="#92c5de", label="90th percentile")
        ax.set_xlabel(lab)
        ax.set_ylabel("modelled expected annual flood loss ($/yr)")
        ax.set_yscale("log")
        ax.legend(frameon=False, fontsize=9)
        ax.grid(alpha=0.25)
    fig.suptitle(f"Modelled expected annual flood loss across socioeconomic "
                 f"context, {YEAR}", fontsize=11, x=0.02, ha="left")
    fig.text(0.02, -0.06,
             f"FEMA National Risk Index {C.NRI_VERSION}. {C.NRI_DEFINITION}. "
             f"{C.NRI_BUILDING_SHARE_NOTE}.\n"
             "Descriptive: no directional hypothesis is attached and no causal "
             "reading is available.",
             fontsize=8, color="#444444", va="top")
    fig.tight_layout()
    _save(fig, "landscape_flood_risk_by_context", "poverty and income deciles")


def fig_hotspot_map(tracts: pd.DataFrame) -> None:
    """Where high modelled expected loss meets low observed NFIP presence."""
    shp = _shp_path()
    if shp is None:
        print("  SKIPPED hotspot map: the Census tract shapefile is not on this "
              "tree.")
        return
    polys, geoids = _tract_rings(shp)
    hot = tracts[tracts["high_flood_eal_top20"]]
    vals = dict(zip(hot["fips"].astype(str).str.zfill(11), hot["presence_class"]))
    fig, ax = plt.subplots(figsize=(13, 8))
    n = _conus_map(ax, polys, geoids, vals,
                   lambda v: CLASS_COLOURS.get(int(v), "#999999"),
                   "Potential protection-gap hotspots: the top 20% of national "
                   f"modelled expected annual flood loss, by observed NFIP "
                   f"presence, {YEAR} (CONUS)")
    handles = [plt.Rectangle((0, 0), 1, 1, fc=CLASS_COLOURS[k]) for k in (0, 1, 2)]
    ax.legend(handles, [CLASS_SHORT[k] for k in (0, 1, 2)], loc="lower left",
              frameon=False, fontsize=9, ncol=3)
    ax.text(0, -0.04,
            "Grey tracts are outside the top 20% of modelled expected annual "
            "flood loss.\n"
            "These are NOT underinsured or uninsured tracts: private flood "
            "insurance is unobserved. What is measured is that modelled "
            "expected loss is high and observed NFIP presence is low.",
            transform=ax.transAxes, fontsize=8, color="#444444", va="top")
    _save(fig, "landscape_protection_gap_hotspot_map",
          f"{n:,} high-expected-loss tract polygons")


def fig_crs_landscape(crs: pd.DataFrame) -> None:
    """The CRS landscape, conditional on observing policies at all."""
    if crs is None or "crs_incidence_group" not in crs.columns:
        print("  SKIPPED CRS landscape: no CRS table on this tree.")
        return
    d = crs.sort_values("n_tracts", ascending=False)
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.4))
    axes[0].barh(d["crs_incidence_group"], d["n_tracts"], color="#4575b4")
    axes[0].set_xlabel("NFIP-positive census tracts")
    axes[0].set_title("Recorded positive CRS classification in the observed "
                      "policy book", fontsize=10, loc="left")
    axes[1].barh(d["crs_incidence_group"], d["median_poverty_pct"],
                 color="#d6604d")
    axes[1].set_xlabel("median tract poverty rate (%)")
    axes[1].set_title("Socioeconomic context of each group", fontsize=10,
                      loc="left")
    for ax in axes:
        ax.grid(alpha=0.25, axis="x")
    fig.text(0.02, -0.10,
             "CRS classification is read from crsClassCode on the tract's "
             "OBSERVED NFIP policies, so it exists only where policies are "
             "observed and it describes the policy book, not the community.\n"
             "A tract in the 0% group has NO RECORDED POSITIVE CRS "
             "CLASSIFICATION IN ITS OBSERVED POLICY BOOK. It is not established "
             "to be outside the Community Rating System.",
             fontsize=8, color="#444444", va="top")
    fig.tight_layout()
    _save(fig, "landscape_crs", f"{len(d)} incidence groups")


# ---------------------------------------------------------------------------
# H6a / H6b — four panels, four units, never one axis
# ---------------------------------------------------------------------------
def _margin_panel(ax, row, colour: str) -> None:
    e = float(row["effect"])
    lo, hi = float(row["ci_low"]), float(row["ci_high"])
    ax.axvline(0.0, color="#666666", lw=1.0)
    ax.plot([lo, hi], [0, 0], color=colour, lw=3.0, solid_capstyle="butt")
    ax.plot([e], [0], "o", color=colour, ms=9, zorder=3)
    span = max(abs(lo), abs(hi)) * 1.35 or 1.0
    ax.set_xlim(-span, span)
    ax.set_ylim(-1, 1)
    ax.set_yticks([])
    ax.set_title(f"{row['test_id']}  {row['outcome']}", fontsize=10, loc="left")
    ax.set_xlabel(row["effect_unit"], fontsize=9)
    ax.grid(alpha=0.25, axis="x")
    ph = row.get("p_holm", float("nan"))
    ax.text(0.02, 0.86,
            f"{e:,.3f}   95% CI [{lo:,.3f}, {hi:,.3f}]\n"
            f"n = {int(row['n_tracts']):,} tracts, "
            f"{int(row['n_counties']):,} counties\n"
            f"p (raw) {float(row['p_raw']):.2e}"
            + (f"   p (Holm) {float(ph):.2e}" if np.isfinite(float(ph)) else ""),
            transform=ax.transAxes, fontsize=8, va="top", color="#333333")


def fig_h6a(levels: pd.DataFrame) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(12, 6.4))
    for ax, (_i, r) in zip(axes.ravel(), levels.iterrows()):
        _margin_panel(ax, r, "#2166ac")
    fig.suptitle(f"H6a — the {YEAR} socioeconomic gradient in observed NFIP "
                 f"protection, per +10 percentage points of tract poverty",
                 fontsize=11, x=0.02, ha="left")
    fig.text(0.02, -0.05,
             "ONE PANEL PER MARGIN, each on its own scale in its own unit. The "
             "four are never placed on a common axis: their units are "
             "percentage points of a probability, dollars, percentage points of "
             "a share and dollars, and a shared axis would need a "
             "standardisation that is interpretable in none of them.\n"
             "Holm-adjusted within the H6a family of four, separately from the "
             "change family. Tract-level associations: no household is observed.",
             fontsize=8, color="#444444", va="top")
    fig.tight_layout()
    _save(fig, "h6a_margin_gradients", f"{len(levels)} primary margins")


def fig_h6b(changes: pd.DataFrame) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(12, 6.4))
    for ax, (_i, r) in zip(axes.ravel(), changes.iterrows()):
        _margin_panel(ax, r, "#b2182b")
    fig.suptitle("H6b — the 2023 to 2024 socioeconomic gradient in observed "
                 "NFIP protection, per +10 percentage points of tract poverty",
                 fontsize=11, x=0.02, ha="left")
    fig.text(0.02, -0.07,
             "WORKING SPECIFICATION — NO VERDICT IS ISSUED. No author-approved "
             "poverty-gradient model exists for these four outcomes, and the "
             "control vintage (2023 baseline vs 2024 contemporaneous) is "
             "undecided; both are fitted and compared in the analysis tables.\n"
             "Positive is ADVERSE for all four. The window sits INSIDE the "
             "fully implemented Risk Rating 2.0 period — it is not a transition "
             "to it, and no causal RR2.0 effect is identified.",
             fontsize=8, color="#444444", va="top")
    fig.tight_layout()
    _save(fig, "h6b_margin_gradients", f"{len(changes)} change margins")


# ---------------------------------------------------------------------------
# RACE
# ---------------------------------------------------------------------------
def fig_race(race: pd.DataFrame) -> None:
    """R1 and R2 side by side, one panel per change outcome."""
    outcomes = [o for _t, o in C.H6B_MARGINS]
    fig, axes = plt.subplots(1, len(outcomes), figsize=(15, 4.4), sharey=True)
    groups = list(race["composition_label"].unique())
    ypos = np.arange(len(groups))
    for ax, outcome in zip(np.atleast_1d(axes), outcomes):
        d = race[race["outcome"] == outcome]
        for off, spec, colour in ((-0.16, "R1_distributional", "#2166ac"),
                                  (0.16, "R2_conditional_on_poverty", "#d6604d")):
            sub = d[d["spec"] == spec].set_index("composition_label")
            if sub.empty:
                continue
            e = sub.loc[groups, "effect"].to_numpy(float)
            lo = sub.loc[groups, "ci_low"].to_numpy(float)
            hi = sub.loc[groups, "ci_high"].to_numpy(float)
            ax.hlines(ypos + off, lo, hi, color=colour, lw=2.2)
            ax.plot(e, ypos + off, "o", color=colour, ms=5,
                    label=spec.split("_")[0])
        ax.axvline(0.0, color="#666666", lw=1.0)
        ax.set_yticks(ypos)
        ax.set_yticklabels(groups, fontsize=8)
        ax.set_title(outcome, fontsize=10, loc="left")
        ax.set_xlabel("per +10 pp of the tract population share", fontsize=8)
        ax.grid(alpha=0.25, axis="x")
    handles, labels = np.atleast_1d(axes)[0].get_legend_handles_labels()
    seen, h2, l2 = set(), [], []
    for h, l in zip(handles, labels):
        if l not in seen:
            seen.add(l); h2.append(h); l2.append(l)
    fig.legend(h2, l2, loc="upper right", frameon=False, fontsize=9)
    fig.suptitle("Racial/ethnic distributional equity — composition "
                 "associations with the 2023 to 2024 protection changes",
                 fontsize=11, x=0.02, ha="left")
    # Read the vintage off the table rather than typing it into the caption: a
    # figure that states its own timing from a constant can go on stating it
    # after the table beneath it has moved.
    vint = str(race["control_vintage"].iat[0])
    comp = str(race["composition_vintage"].iat[0])
    fig.text(0.02, -0.10,
             "R1 = composition + expected flood-loss context + housing stock + "
             "State FE, WITHOUT poverty: the observed socio-spatial "
             "distribution of change. R2 = R1 + tract poverty: composition "
             "associations CONDITIONAL ON poverty.\n"
             "R1 is not an inadequately controlled R2 — the two answer "
             "different questions. R1 -> R2 is NOT a mediation analysis and R2 "
             "is not 'the true race effect'. White non-Hispanic share is the "
             "omitted reference.\n"
             f"Control vintage: {vint} — composition ({comp}), poverty and "
             "housing stock are all measured at the START of the change "
             "interval, so the design reads X(2023) -> change (2023 to 2024). "
             "The modelled expected annual flood loss is a fixed context and "
             "is not re-vintaged.\n"
             "Tract-level population composition, not individual race. "
             "SUPPORTING ASSOCIATIONAL: no verdict, and no multiplicity family "
             "is declared for this block.",
             fontsize=8, color="#444444", va="top")
    fig.tight_layout()
    _save(fig, "race_change_extension_r1_r2",
          f"{len(outcomes)} outcomes; controls {vint}; composition {comp}")


# ---------------------------------------------------------------------------
# H7
# ---------------------------------------------------------------------------
def fig_h7(grid: pd.DataFrame, bounds: pd.DataFrame) -> None:
    """Misclassification across the burden grid — MR, U, O and D.

    NOT drawn as one monotone story: MR rises monotonically, O falls
    monotonically, and U and D each peak inside the grid and then fall. Drawing
    them together is the point, because reporting only the rate would suggest
    the problem grows without limit while reporting only the absolute overlooked
    share would suggest it peaks and recedes. Neither alone is honest.
    """
    g = grid.sort_values("burden_level")
    x = g["burden_level_pct"].to_numpy(float)
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 4.8))

    ax = axes[0]
    ax.plot(x, g["U_overlooked_share"], "o-", color="#2166ac",
            label="U — overlooked (implied burdened, tract rule says not)")
    ax.plot(x, g["O_overclassified_share"], "s-", color="#d6604d",
            label="O — over-classified (tract rule says burdened, implied not)")
    ax.plot(x, g["D_total_disagreement"], "^--", color="#333333",
            label="D — total disagreement (U + O)")
    ax.plot(x, g["net_delta_H_minus_T"], "d:", color="#7b3294",
            label="net H − T (diagnostic only)")
    ax.axhline(0.0, color="#888888", lw=0.8)
    ax.set_xlabel("premium-to-income burden reference level (%)")
    ax.set_ylabel("share of owner-occupied households")
    ax.set_title("Absolute misclassification", fontsize=10, loc="left")
    ax.legend(frameon=False, fontsize=7.5)
    ax.grid(alpha=0.25)

    ax = axes[1]
    ax.plot(x, g["MR_miss_rate"], "o-", color="#2166ac",
            label="MR = U / H — share of the implied-burdened the rule misses")
    ax.plot(x, g["OR_overclassification_rate"], "s-", color="#d6604d",
            label="OR = O / T — share of the rule's positives not implied burdened")
    b = bounds[bounds["income_universe"] == "B25118"].sort_values("burden_level")
    ax.fill_between(b["burden_level_pct"], b["MR_lower"], b["MR_upper"],
                    color="#2166ac", alpha=0.18,
                    label="MR under the interpolation bounds "
                          "(measurement bounds, NOT confidence intervals)")
    ax.set_ylim(0, 1.05)
    ax.set_xlabel("premium-to-income burden reference level (%)")
    ax.set_ylabel("rate")
    ax.set_title("Misclassification rates", fontsize=10, loc="left")
    ax.legend(frameon=False, fontsize=7.5, loc="lower right")
    ax.grid(alpha=0.25)

    fig.suptitle("H7 — how far a tract-median affordability rule departs from "
                 "the implied household burden, across the reference grid",
                 fontsize=11, x=0.02, ha="left")
    fig.text(0.02, -0.12,
             "PROVISIONAL MEASUREMENT — no verdict is issued and no bootstrap "
             "is run. Primary universe: ACS B25118, owner-occupied households; "
             "B19001 (all households) is the named sensitivity.\n"
             "The grid levels are ALTERNATIVE BURDEN REFERENCE LEVELS, not "
             "normative affordability thresholds. The sign of H − T changes "
             "inside the grid, which is why no single level characterises the "
             "direction and why the level must not be chosen after seeing "
             "these results.\n"
             "Every household in a tract is assigned the tract's MEDIAN "
             "observed premium: income dispersion within the tract is modelled, "
             "premium heterogeneity within it is not. Owner-occupied households "
             "are not NFIP policyholders.",
             fontsize=8, color="#444444", va="top")
    fig.tight_layout()
    _save(fig, "h7_misclassification_curves", f"{len(g)} burden levels")


def main(allow_dirty: bool = False, force: bool = False) -> None:
    started = time.time()
    git = core_io.require_clean_working_tree(BASE_DIR, allow_dirty,
                                            "13b_SQ3_figures.py")
    os.makedirs(FIG_DIR, exist_ok=True)
    print("=" * 78)
    print(f"  {ANALYSIS_NAME}")
    print("=" * 78)

    tracts = _read("landscape", f"11_landscape_tract_measures_{YEAR}.csv")
    dist = _read("landscape", f"03_relative_presence_distribution_{YEAR}.csv")
    risk = _read("landscape", f"06_flood_risk_distribution_{YEAR}.csv")
    crs = _read("landscape", f"10_crs_landscape_{YEAR}.csv")
    levels = _read("h6a_levels", f"01_h6a_primary_margins_{YEAR}.csv")
    changes = _read("h6b_changes", "01_h6b_primary_margins_2023_2024.csv")
    race = _read("race", "03_change_extension_r1_r2.csv")
    grid = _read("h7_measurement", "h7_primary_grid_b25118.csv")
    bounds = _read("h7_measurement", "h7_interpolation_bounds.csv")

    if tracts is not None:
        fig_presence_map(tracts)
        if dist is not None:
            fig_relative_presence_distribution(tracts, dist)
        fig_hotspot_map(tracts)
    if risk is not None:
        fig_flood_risk(risk)
    if crs is not None:
        fig_crs_landscape(crs)
    if levels is not None:
        fig_h6a(levels)
    if changes is not None:
        fig_h6b(changes)
    if race is not None:
        fig_race(race)
    if grid is not None and bounds is not None:
        fig_h7(grid, bounds)

    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME, script="13b_SQ3_figures.py", base_dir=BASE_DIR,
        input_paths=[], outputs=_WRITTEN,
        runtime_seconds=time.time() - started, git=git, seed=None,
        extra={"role": "figures for the reconstructed SQ3 Equity stage",
               "config": {"figures": [os.path.basename(p) for p in _WRITTEN],
                          "common_axis_rule": (
                              "the four protection margins are never placed on "
                              "one axis: their units differ and a shared axis "
                              "would need an unapproved standardisation")}})
    rel = core_io.write_manifest(os.path.join(RUN_ROOT, OUT_MANIFEST), manifest,
                                 BASE_DIR)
    print(f"\n  {len(_WRITTEN)} figures written to "
          f"{core_io.project_relative(FIG_DIR, BASE_DIR)}")
    print(f"  provenance manifest: {rel}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=ANALYSIS_NAME)
    p.add_argument("--allow-dirty", action="store_true")
    p.add_argument("--force", action="store_true")
    args = p.parse_args()
    tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, LOG_PATH))
    orig = sys.stdout
    sys.stdout = tee                                     # type: ignore[assignment]
    try:
        main(allow_dirty=args.allow_dirty, force=args.force)
    finally:
        sys.stdout = orig
        tee.close()
