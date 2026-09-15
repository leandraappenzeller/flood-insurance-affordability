"""
11_SQ3_EQUITY.PY — SQ3, the Equity stage.

SQ3
---
    How is observed NFIP protection distributed and changing across
    socioeconomic, racial/ethnic and flood-risk contexts under fully implemented
    Risk Rating 2.0, and to what extent do tract-level affordability measures
    obscure within-tract burden?

SEVEN PARTS, deliberately not one omnibus model
-----------------------------------------------
  I    EQUITY LANDSCAPE            descriptive        this file
  II   H6a — 2024 PROTECTION LEVELS  primary          this file / sq3_levels_core
  III  H6b — 2023->2024 DYNAMICS     primary          this file / sq3_changes_core
  IV   CRS INSTITUTIONAL CONTEXT     supporting       11d_SQ3_crs_context.py
  V    RACIAL/ETHNIC EQUITY          supporting       this file / sq3_race_core
  VI   H7 — AFFORDABILITY MEASUREMENT provisional     this file / sq3_h7_core
  VII  EQUITY SYNTHESIS              reporting        this file

APPENDIX-BOUND, and they do not re-enter the core:
  11c_SQ3_appendix_fiar_decomposition.py   FIAR premium/income decomposition
  11e_SQ3_appendix_mandatory_purchase.py   mandatory-purchase exploration

PRIMARY POPULATIONS
-------------------
  all eligible tracts        82,386  — ACS-valid, 51 units, ZERO-POLICY RETAINED
  NFIP-positive tracts       64,015
  building-deductible defined 63,956
  CER panel (baseline floor)  canonical SQ2 in_cer_sample
  CDI/CTU/DII panel (balanced) canonical SQ2 in_cdidii_sample
  H7 FIAR cross-section       25,486

PRIMARY OUTCOMES AND THE TWO HOLM FAMILIES
-------------------------------------------
  H6a (levels, 2024)      any observed NFIP policy · coverage per policy ·
                          contents coverage share · building deductible per policy
  H6b (changes, 23->24)   CER · CDI · CTU · DII_building

Each family holds EXACTLY FOUR prespecified tests and is Holm-corrected
SEPARATELY. They are never merged into one family of eight. Both use TWO-SIDED
p-values; the directional expectations are substantive interpretation, not
one-sided tests. CRS, race, H7 and the appendices are outside both families and
none of them may print a hypothesis verdict.

H6b IS FROZEN (author decision, 2026-08-19). The linear associational
specification is the author-approved primary family, and its controls are taken
at the **2023 BASELINE** — the start of the change interval, so the design reads
X_2023 -> Delta Protection (2023->2024). The 2024 contemporaneous fit is
retained on the same sample as a **contemporaneous-control sensitivity**: it
enters no family, no synthesis and no primary figure. No omnibus "H6b supported"
statement is issued, because no omnibus rule was prespecified; each margin is
classified individually against its own expectation.

ECOLOGICAL INTERPRETATION
-------------------------
Every socioeconomic and racial/ethnic variable is a TRACT-LEVEL CONTEXTUAL
CHARACTERISTIC. Nothing here observes a household, a policyholder or a purchase
decision. "Tracts with higher poverty rates show lower observed NFIP presence"
is supported; "poor households buy less insurance" is not, and no output may say
it.

FLOOD RISK
----------
FLOOD_EALT = CFLD_EALT + IFLD_EALT (FEMA National Risk Index v1.20.0, tsunami
excluded), read from 08_NRI.py's artefact. It is MODELLED EXPECTED ANNUAL FLOOD
LOSS — 96.4% of it modelled building loss, an unnormalised dollar total whose
ranking partly tracks tract scale. Never "flood exposure", never a hazard or a
probability. No NRI Risk or Social-Vulnerability score enters any model.

THE RELATIVE-PRESENCE MEASURE — the caveat that travels with it
----------------------------------------------------------------
    relative observed NFIP presence = observed 2024 policies / owner-occupied
                                      single-family stock (ACS B25032 D2)

It is NOT a take-up, penetration, insurance, coverage or insured-share rate. The
denominator is broader than the population that can appear in the numerator
(seasonal and second homes, non-participating and emergency-program communities,
condominium units — none separable in ACS), private flood insurance is
unobserved, the counting units differ, and the time bases differ. It exceeds 1
in 74 tracts and is never clipped.

H7 STATUS
---------
STRUCTURED DESCRIPTIVE MEASUREMENT ANALYSIS, frozen 2026-08-19. Inference NONE,
multiplicity family NONE, verdict NOT ISSUED — by decision, not by omission. The
former single-reference confirmatory delta is retired: it was the difference of
two errors many times its own size, and its sign changes inside the burden grid.
H7 reports U / O / MR / D over a prespecified 0.5-5% grid with assumption-free
interpolation bounds (measurement bounds, NOT confidence intervals), on the
B25118 owner-occupied universe with B19001 as the named sensitivity.

INPUT
-----
data/processed/acs_analysis_{2023,2024}.parquet   06_acs_filters_applied.py
data/processed/acs_race_2024.parquet              04b_acs_race_load.py
data/processed/dyn_panel_tract.parquet            10_SQ2_indicators.py
data/processed/nri_flood_index_tract.parquet      08_NRI.py
data/processed/nfip_sfh_analysis.parquet          03_nfip_filters_applied.py
data/processed/fiar_tract_B19013_2024.parquet     09_SQ1_national.py
output/tables/nfip_long_run/nfip_policies_in_force_2009_2025.csv   15_ (context)

OUTPUT  output/tables/sq3/{landscape,h6a_levels,h6b_changes,race,h7_measurement,
                           synthesis}/
Candidates are written under
output/tables/diagnostics/equity_reconstruction/candidate/ first and promoted
only after every implementation check passes.

Historical migration detail is NOT in this docstring. It is in
output/tables/diagnostics/equity_reconstruction/03_migration_plan.md.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
import time

import numpy as np
import pandas as pd

# Repo root first, as every other stage does: sq3_equity_core resolves the run's
# years at import, which imports config from the root (X-018).
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import core_io
import sq3_equity_core as C
import sq3_levels_core as L
import sq3_changes_core as CH
import sq3_race_core as R
import sq3_h7_core as H7

BASE_DIR = C.BASE_DIR
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR or
# FIA_UNIVERSE is set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass or universe tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()
YEAR = C.YEAR

ANALYSIS_NAME: str = (
    "SQ3 Equity — the distribution and dynamics of observed NFIP protection "
    "across socioeconomic, racial/ethnic and flood-risk contexts")
LOG_PATH: str = os.path.join("output", "logs", "sq3_equity.log")
OUT_MANIFEST: str = os.path.join("output", "tables", "sq3",
                                 "sq3_equity_manifest.json")

#: The supporting tree for PART III. The contemporaneous-control sensitivity
#: lives here rather than beside the primary, so a reader who opens the H6b
#: directory cannot mistake it for a second primary result.
DIR_H6B_SUPPORT: str = os.path.join(C.DIR_H6B, "supporting")

LONG_RUN_SERIES: str = os.path.join(
    RUN_ROOT, "output", "tables", "nfip_long_run",
    "nfip_policies_in_force_2009_2025.csv")

_W = 78


def stage_inputs(base_dir: str) -> list:
    proc = os.path.join(base_dir, "data", "processed")
    return [
        core_io.StageInput(path=os.path.join(proc, f"acs_analysis_{YEAR}.parquet"),
                           produced_by="06_acs_filters_applied.py"),
        core_io.StageInput(path=os.path.join(proc, f"acs_analysis_{C.YEAR_BASE}.parquet"),
                           produced_by="06_acs_filters_applied.py"),
        core_io.StageInput(path=os.path.join(proc, f"acs_race_{YEAR}.parquet"),
                           produced_by="04b_acs_race_load.py"),
        core_io.StageInput(path=os.path.join(proc, "dyn_panel_tract.parquet"),
                           produced_by="10_SQ2_indicators.py"),
        core_io.StageInput(path=os.path.join(proc, "nri_flood_index_tract.parquet"),
                           produced_by="08_NRI.py"),
        core_io.StageInput(path=os.path.join(proc, f"fiar_tract_B19013_{YEAR}.parquet"),
                           produced_by="09_SQ1_national.py"),
        core_io.StageInput(path=os.path.join(proc, "nfip_sfh_analysis.parquet"),
                           produced_by="03_nfip_filters_applied.py"),
        # GEOGRAPHY. Both files are declared because this stage genuinely reads
        # both: the contract-term pass allocates policies through the official
        # 2020<->2010 tract relationship, and the H7 owner-occupied income join
        # classifies vintage topology from the same file and harmonises
        # Connecticut through the 2022 planning-region relationship. A stage
        # that reads a geography file without declaring it can have that file
        # change underneath it with nothing to say so.
        core_io.StageInput(
            path=os.path.join(base_dir, "data", "raw",
                              "tab20_tract20_tract10_natl.txt"),
            produced_by="Census GENZ2020 tract relationship file (download)"),
        core_io.StageInput(
            path=os.path.join(base_dir, "data", "raw",
                              __import__("core_geo").CT_RELATIONSHIP_FILENAME),
            produced_by="Census 2022 Connecticut relationship file (download)"),
    ]


# ===========================================================================
# PART I — EQUITY LANDSCAPE  (descriptive; no verdict, no Holm, no p-values)
# ===========================================================================
LANDSCAPE_NOTE: str = (
    "DESCRIPTIVE. This part reports distributions, magnitudes, geography and "
    "transparent denominators. It contains no hypothesis verdict, no "
    "multiplicity correction and no significance table by design: a p-value "
    "here would invite a decision the block is not entitled to make.")


def national_context() -> pd.DataFrame:
    """§6.1 — the national NFIP policy stock, read as context.

    The long-run 2009-2025 series is NOT recreated here: it has a dedicated
    canonical stage and this part reads its output. If that artefact is absent
    the block reports its absence rather than rebuilding a second copy of the
    series from a different definition.

    The percentage change in this series is a DECLINE IN NFIP POLICIES IN FORCE
    — a change in policy stock. It is not a "participation decline": the series
    counts policies, not participants, and a household leaving and another
    arriving is invisible to it.
    """
    if not os.path.exists(LONG_RUN_SERIES):
        return pd.DataFrame([{
            "series": "national NFIP policies in force, 2009-2025",
            "status": "NOT AVAILABLE",
            "note": ("produced by the dedicated long-run stage "
                     "(15_nfip_long_run_policy_count.py). This part reads it as "
                     "context and does not rebuild it."),
        }])
    s = pd.read_csv(LONG_RUN_SERIES)
    keep = [c for c in ("year", "snapshot_date", "policies_in_force",
                        "yoy_pct_change", "index_2009_100", "counting_method",
                        "completeness_status") if c in s.columns]
    out = s[keep].copy()
    out["status"] = C.DESCRIPTIVE
    out["reading"] = (
        "a change here is a change in the NFIP POLICY STOCK — the number of "
        "policies in force at the snapshot date. It is not a participation "
        "rate and not a measure of how many households hold flood insurance.")
    out["source"] = "15_nfip_long_run_policy_count.py (canonical long-run stage)"
    return out


def presence_landscape(d: pd.DataFrame, meta: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """§6.2 — the headline landscape and the continuous ratio behind it.

    The HEADLINE comparison is no observed NFIP presence against any observed
    NFIP presence. The three-way split is a presentational refinement of the
    positive side, cut at the national median of the positive continuous ratio,
    and the continuous ratio itself is preserved in the tract-level output so a
    reader is never confined to the categories.
    """
    head = pd.DataFrame([
        {"group": "no observed NFIP policy",
         "n_tracts": int((d["presence_class"] == 0).sum())},
        {"group": "any observed NFIP policy",
         "n_tracts": int((d["presence_class"] != 0).sum())},
    ])
    head["share_of_tracts"] = head["n_tracts"] / len(d)
    head["level"] = "headline (brief §6.2.1)"
    for k, v in meta.items():
        head[k] = v
    head["landscape_note"] = LANDSCAPE_NOTE

    pos = d[d["pop_nfip_positive"] & d["pop_ratio_defined"]]
    cont = pd.DataFrame([C.dist_row(pos[C.RATIO_COL], C.RATIO_SHORT_LABEL,
                                    "policies per owner-occupied SFH unit")])
    cont["n_tracts_zero_policy"] = int((~d["pop_nfip_positive"]).sum())
    cont["n_tracts_ratio_undefined"] = int((~d["pop_ratio_defined"]).sum())
    cont["n_ratio_gt_1"] = int(d["ratio_gt_1"].fillna(False).sum())
    cont["ratio_clipped"] = False
    cont["national_aggregate_ratio"] = float(
        d["n_policies_y1"].sum() / d.loc[d["pop_ratio_defined"], "owner_occ_sfh"].sum())
    cont["definition"] = C.RATIO_LABEL
    cont["formula"] = C.RATIO_FORMULA
    cont["denominator"] = C.RATIO_DENOMINATOR
    cont["not_a_rate"] = C.RATIO_NOT_A_RATE
    cont["status"] = C.DESCRIPTIVE
    return head, cont


LANDSCAPE_CHARACTERISTICS: tuple[tuple[str, str], ...] = (
    ("poverty_pct", "tract poverty rate (%)"),
    ("median_hh_income", "median household income ($)"),
    ("black_nh_share", "Black non-Hispanic population share"),
    ("hispanic_share", "Hispanic or Latino population share"),
    ("asian_nh_share", "Asian non-Hispanic population share"),
    ("other_share", "other race/ethnicity population share"),
    ("white_nh_share", "White non-Hispanic population share"),
    ("flood_eal_raw", "modelled expected annual flood loss ($/yr)"),
    ("owner_occ_sfh", "owner-occupied single-family housing units"),
    ("mortgage_share", "share of owner-occupied units with a mortgage"),
    ("owner_share", "owner-occupied share of occupied units"),
)


def landscape_characteristics(d: pd.DataFrame) -> pd.DataFrame:
    """§6.2.3 — the three landscape groups compared, transparently.

    N, median, IQR and P10/P90 per characteristic per group. No significance
    table: the point is the shape of the distributions, and a grid of stars
    would say less while implying more.
    """
    rows = []
    labels = dict(C.PRESENCE_CLASSES)
    labels[C.PRESENCE_UNDEFINED] = C.PRESENCE_UNDEFINED_LABEL
    for cls, grp in d.groupby("presence_class"):
        for col, label in LANDSCAPE_CHARACTERISTICS:
            r = C.dist_row(grp[col], label)
            r.update({"presence_class": int(cls),
                      "presence_class_label": labels[int(cls)],
                      "variable": col,
                      "n_tracts_in_group": int(len(grp))})
            rows.append(r)
    out = pd.DataFrame(rows)
    out["status"] = C.DESCRIPTIVE
    out["ecological_note"] = (
        "tract-level contextual characteristics. A difference between groups "
        "describes the tracts, not the households in them.")
    out["landscape_note"] = LANDSCAPE_NOTE
    return out


def landscape_geography(d: pd.DataFrame) -> pd.DataFrame:
    """§6.2.3 — where each landscape group is, by State."""
    g = (d.groupby(["state_abbr", "presence_class"]).size()
         .rename("n_tracts").reset_index())
    tot = d.groupby("state_abbr").size().rename("n_tracts_state").reset_index()
    out = g.merge(tot, on="state_abbr")
    out["share_of_state_tracts"] = out["n_tracts"] / out["n_tracts_state"]
    labels = dict(C.PRESENCE_CLASSES)
    labels[C.PRESENCE_UNDEFINED] = C.PRESENCE_UNDEFINED_LABEL
    out["presence_class_label"] = out["presence_class"].map(labels)
    out["status"] = C.DESCRIPTIVE
    return out


def flood_risk_distribution(d: pd.DataFrame, n_bins: int = 10) -> pd.DataFrame:
    """§6.3 — how modelled expected annual flood loss varies with context.

    Not a directional hypothesis. Percentile ranks are reported beside dollar
    levels because the level is an unnormalised dollar total: two tracts with
    the same modelled loss can differ tenfold in size, so a ranking on the level
    partly ranks tract scale.
    """
    rows = []
    axes = [("poverty_pct", "tract poverty rate"),
            ("median_hh_income", "median household income")] + [
        (c, lab) for c, lab in C.RACE_SHARES] + [C.RACE_REFERENCE]
    for col, label in axes:
        v = d[col].dropna()
        if v.empty:
            continue
        q = pd.qcut(d[col], n_bins, labels=False, duplicates="drop") + 1
        for qi, grp in d.assign(_q=q).dropna(subset=["_q"]).groupby("_q"):
            rows.append({
                "axis": col, "axis_label": label, "decile": int(qi),
                "n_tracts": int(len(grp)),
                "mean_axis_value": float(grp[col].mean()),
                "median_flood_eal_dollars": float(grp["flood_eal_raw"].median()),
                "mean_flood_eal_dollars": float(grp["flood_eal_raw"].mean()),
                "p90_flood_eal_dollars": float(grp["flood_eal_raw"].quantile(0.90)),
                "median_flood_eal_national_pctile": float(
                    grp["flood_eal_pctile"].median()),
                "share_in_national_top20": float(grp["high_flood_eal_top20"].mean()),
            })
    out = pd.DataFrame(rows)
    out["risk_measure"] = C.NRI_LABEL
    out["risk_definition"] = C.NRI_DEFINITION
    out["nri_version"] = C.NRI_VERSION
    out["risk_caveat"] = C.NRI_BUILDING_SHARE_NOTE
    out["status"] = C.DESCRIPTIVE
    out["note"] = ("no directional hypothesis is attached to this table and no "
                   "causal reading is available from it")
    return out


def flood_risk_geography(d: pd.DataFrame) -> pd.DataFrame:
    """§6.3 — the same distribution by State."""
    g = d.groupby("state_abbr")
    out = pd.DataFrame({
        "state_abbr": g.size().index,
        "n_tracts": g.size().to_numpy(),
        "median_flood_eal_dollars": g["flood_eal_raw"].median().to_numpy(),
        "total_flood_eal_dollars": g["flood_eal_raw"].sum().to_numpy(),
        "share_in_national_top20": g["high_flood_eal_top20"].mean().to_numpy(),
        "median_poverty_pct": g["poverty_pct"].median().to_numpy(),
        "share_no_observed_nfip": g["pop_nfip_positive"].apply(
            lambda s: 1.0 - float(s.mean())).to_numpy(),
    })
    out["risk_measure"] = C.NRI_LABEL
    out["status"] = C.DESCRIPTIVE
    return out


def hotspots(d: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """§6.4 — potential protection-gap hotspots, and who lives where they are.

    High modelled expected annual flood loss is the top 20% of the national
    tract distribution (top 10% as sensitivity). Within those tracts the three
    presence classes are distinguished using the SAME positive-ratio median cut
    as the rest of Part I.

    These are NOT "underinsured" or "uninsured" tracts. Private flood insurance
    is unobserved, so a tract with no observed NFIP policy may hold cover this
    project cannot see. The label says what is measured: expected loss is high
    and observed NFIP presence is low.
    """
    labels = dict(C.PRESENCE_CLASSES)
    labels[C.PRESENCE_UNDEFINED] = C.PRESENCE_UNDEFINED_LABEL
    rows = []
    for screen, col in (("top 20% national Flood EAL (primary)", "high_flood_eal_top20"),
                        ("top 10% national Flood EAL (sensitivity)", "high_flood_eal_top10")):
        sub = d[d[col]]
        for cls, grp in sub.groupby("presence_class"):
            rows.append({
                "screen": screen,
                "presence_class": int(cls),
                "presence_class_label": labels[int(cls)],
                "n_tracts": int(len(grp)),
                "share_of_high_eal_tracts": float(len(grp) / len(sub)),
                "median_flood_eal_dollars": float(grp["flood_eal_raw"].median()),
                "median_poverty_pct": float(grp["poverty_pct"].median()),
                "median_hh_income": float(grp["median_hh_income"].median()),
                "median_black_nh_share": float(grp["black_nh_share"].median()),
                "median_hispanic_share": float(grp["hispanic_share"].median()),
                "median_asian_nh_share": float(grp["asian_nh_share"].median()),
                "median_white_nh_share": float(grp["white_nh_share"].median()),
                "median_owner_occ_sfh": float(grp["owner_occ_sfh"].median()),
                "median_mortgage_share": float(grp["mortgage_share"].median()),
                "median_owner_share": float(grp["owner_share"].median()),
                "n_policies_total": float(grp["n_policies_y1"].sum()),
            })
    summary = pd.DataFrame(rows)
    summary["hotspot_definition"] = C.HOTSPOT_DEFINITION
    summary["label"] = C.HOTSPOT_LABEL
    summary["status"] = C.DESCRIPTIVE
    summary["not_underinsured"] = (
        "these are NOT underinsured or uninsured tracts. Private flood "
        "insurance is unobserved; what is measured is that modelled expected "
        "annual flood loss is high and observed NFIP presence is low.")

    hot = d[d["high_flood_eal_top20"] & (d["presence_class"].isin([0, 1]))]
    geo = (hot.groupby("state_abbr")
           .agg(n_hotspot_tracts=("fips", "size"),
                median_poverty_pct=("poverty_pct", "median"),
                median_flood_eal_dollars=("flood_eal_raw", "median"),
                median_black_nh_share=("black_nh_share", "median"),
                median_hispanic_share=("hispanic_share", "median"))
           .reset_index()
           .sort_values("n_hotspot_tracts", ascending=False))
    tot = d.groupby("state_abbr").size().rename("n_tracts_state").reset_index()
    geo = geo.merge(tot, on="state_abbr")
    geo["share_of_state_tracts"] = geo["n_hotspot_tracts"] / geo["n_tracts_state"]
    geo["screen"] = ("top 20% national Flood EAL AND (no observed NFIP policy OR "
                     "lower positive relative observed NFIP presence)")
    geo["status"] = C.DESCRIPTIVE
    geo["label"] = C.HOTSPOT_LABEL
    return summary, geo


def crs_landscape(d: pd.DataFrame) -> pd.DataFrame:
    """§6.5 — the CRS landscape, conditional on observing policies at all.

    A tract's CRS classification is read from `crsClassCode` on its OBSERVED
    NFIP POLICIES, so it exists only where policies are observed and it
    describes the policy book, not the community. A tract whose observed book
    carries no positive classification is therefore reported as

        no recorded positive CRS classification in the observed NFIP policy book

    and NEVER as a "non-CRS tract": community-level CRS participation has not
    been established here, and a tract can sit in a participating community
    while its observed policies carry no positive class.

    CRS rating STRENGTH is separate and conditional on a positive recorded
    class; it is not scored 0 where no positive class exists.
    """
    try:
        import sq3_h9_core as H9
    except Exception as exc:                                    # pragma: no cover
        return pd.DataFrame([{"status": "NOT AVAILABLE", "reason": str(exc)}])

    meas = H9.compute_h9_tract_measures()
    m = d[["fips", "poverty_pct", "median_hh_income", "flood_eal_raw",
           "black_nh_share", "hispanic_share", "white_nh_share",
           "presence_class"]].merge(meas, on="fips", how="inner")
    m["crs_incidence_group"] = np.select(
        [m["crs_discount_class_share"] == 0.0,
         m["crs_discount_class_share"] == 1.0],
        ["0% recorded positive CRS classification",
         "100% recorded positive CRS classification"],
        default="mixed (>0% and <100%)")

    g = m.groupby("crs_incidence_group")
    out = pd.DataFrame({
        "crs_incidence_group": g.size().index,
        "n_tracts": g.size().to_numpy(),
        "median_policies_per_tract": g["n_policies_h9"].median().to_numpy(),
        "median_poverty_pct": g["poverty_pct"].median().to_numpy(),
        "median_hh_income": g["median_hh_income"].median().to_numpy(),
        "median_flood_eal_dollars": g["flood_eal_raw"].median().to_numpy(),
        "median_black_nh_share": g["black_nh_share"].median().to_numpy(),
        "median_hispanic_share": g["hispanic_share"].median().to_numpy(),
        "median_white_nh_share": g["white_nh_share"].median().to_numpy(),
    })
    out["share_of_nfip_positive_tracts"] = out["n_tracts"] / len(m)
    pos = m[m["n_positive_crs_policies"] > 0]
    out["conditional_strength_note"] = (
        "CRS rating strength (10 - class) is computed ONLY over policies "
        f"carrying a recorded class 1-9, on the {len(pos):,} tracts that have "
        "at least one. A tract with none has NO strength value; it is not "
        "scored zero.")
    out["classification_source"] = (
        "crsClassCode on the tract's observed NFIP policies. It describes the "
        "observed policy book, not community participation.")
    out["zero_group_wording"] = (
        "a tract in the 0% group has NO RECORDED POSITIVE CRS CLASSIFICATION IN "
        "THE OBSERVED NFIP POLICY BOOK. It is not established to be outside the "
        "Community Rating System.")
    out["status"] = C.DESCRIPTIVE
    return out


# ===========================================================================
# PART VII — EQUITY SYNTHESIS  (reporting only; no new regression)
# ===========================================================================
SYNTHESIS_ROWS: tuple[tuple[str, str, str, str], ...] = (
    ("Observed NFIP presence", "any_nfip_2024", "CER",
     "whether a tract has an observed NFIP market at all, and whether its "
     "observed policy base eroded"),
    ("Coverage per policy", L.CPP_OUTCOME, "CDI",
     "how much coverage a typical observed policy carries, and whether that "
     "depth thinned"),
    ("Contents coverage share", L.CCS_OUTCOME, "CTU",
     "what share of observed policies protect contents, and whether that share "
     "fell"),
    ("Building deductible", L.BD_OUTCOME, "DII_building",
     "how much risk is retained under the observed contract, and whether more "
     "of it was retained"),
)


def synthesis(levels: dict, changes: dict, race: dict,
              mult: pd.DataFrame) -> pd.DataFrame:
    """§27 — one compact table, derived from estimates already computed.

    NO new regression, NO composite Equity index, NO averaging of p-values and
    NO weighted score. Four rows, one per protection margin, each carrying its
    2024 socioeconomic gradient, its 2023->2024 socioeconomic gradient, whether
    a racial/ethnic extension exists for it, and the one-line interpretation.
    """
    lev = levels["table"].set_index("outcome")
    chg = changes["table"].set_index("outcome")
    hol = mult.set_index("test_id")["p_holm"].to_dict()
    race_outcomes = set(race["table"]["outcome"]) if race else set()

    rows = []
    for label, lvl_outcome, chg_outcome, meaning in SYNTHESIS_ROWS:
        lr = lev.loc[lvl_outcome]
        cr = chg.loc[chg_outcome]
        rows.append({
            "protection_margin": label,
            "what_it_measures": meaning,
            "level_outcome_2024": lvl_outcome,
            "level_test_id": lr["test_id"],
            "level_gradient_per_10pp_poverty": float(lr["effect"]),
            "level_effect_unit": lr["effect_unit"],
            "level_ci_low": float(lr["ci_low"]), "level_ci_high": float(lr["ci_high"]),
            "level_p_holm": float(hol.get(lr["test_id"], np.nan)),
            "level_status": C.PRIMARY_ASSOC,
            "change_outcome_2023_2024": chg_outcome,
            "change_test_id": cr["test_id"],
            "change_gradient_per_10pp_poverty": float(cr["effect"]),
            "change_effect_unit": cr["effect_unit"],
            "change_ci_low": float(cr["ci_low"]), "change_ci_high": float(cr["ci_high"]),
            "change_p_holm": float(hol.get(cr["test_id"], np.nan)),
            "change_status": CH.PRIMARY_SPEC_STATUS,
            "change_control_vintage": cr["control_vintage"],
            "change_interpretation_category": cr["interpretation_category"],
            "change_interpretation": cr["interpretation"],
            "change_observed_direction": cr["observed_direction"],
            "change_interval_excludes_zero": bool(cr["interval_excludes_zero"]),
            "racial_ethnic_extension_available": chg_outcome in race_outcomes,
            "direction_expected_level": lr["direction_expected"],
            "direction_expected_change": cr["direction_expected"],
        })
    out = pd.DataFrame(rows)
    out["synthesis_rule"] = (
        "a REPORTING summary derived from estimates computed elsewhere in this "
        "stage. No new model is fitted, no composite index is constructed, no "
        "p-values are averaged and no weighted score is formed.")
    out["holm_note"] = (
        "level and change p-values are adjusted within SEPARATE Holm families "
        "of four. They are never pooled into one family of eight.")
    out["ecological_note"] = (
        "every gradient is a tract-level association; no household is observed")
    out["umbrella_verdict"] = CH.UMBRELLA_VERDICT
    out["change_vintage_note"] = CH.PRIMARY_VINTAGE_NOTE
    out["non_significance_wording"] = (
        "a margin classified 'no clear association' means the 95% interval "
        "covers zero. It is NOT evidence of no effect, and must not be reported "
        "as one.")
    return out


# ===========================================================================
# THE AUTHOR FREEZE — decisions, validation receipts, invariance
# ===========================================================================
FREEZE_DATE: str = "2026-08-19"

AUTHOR_FREEZE_DECISIONS: tuple[dict, ...] = (
    {"decision": "H6B_MODEL_FAMILY",
     "frozen_choice": "linear associational specification",
     "rationale": (
         "directly interpretable tract-level change model; the model was NOT "
         "selected on the basis of observed significance or observed "
         "direction. It is the family already approved for the 2024 dollar "
         "margins, frozen as it stood.")},
    {"decision": "H6B_CONTROL_VINTAGE",
     "frozen_choice": "2023 baseline",
     "rationale": (
         "baseline socioeconomic and housing conditions temporally precede the "
         "2023->2024 change they are read against, and the rule permits a "
         "symmetric future interval design: for any pair (Y0, Y1), take the "
         "contextual controls at Y0.")},
    {"decision": "H7_INFERENCE",
     "frozen_choice": ("structured descriptive measurement analysis; "
                       "no inferential test"),
     "rationale": (
         "the estimand is measurement disagreement over a prespecified "
         "burden-reference grid; no artificial significance procedure is "
         "imposed on a deterministic quantity.")},
)


def author_freeze_decisions() -> pd.DataFrame:
    """author_freeze_decisions.csv — the three decisions, and only those three.

    Deliberately short. A decision record that accumulates every incidental
    implementation choice stops being readable as a record of what the AUTHOR
    decided, which is the only thing it is for.
    """
    out = pd.DataFrame(list(AUTHOR_FREEZE_DECISIONS))
    out["decision_date"] = FREEZE_DATE
    out["status"] = "FROZEN"
    out["author_decision_open"] = False
    return out


def _stored_vintage_candidates() -> "pd.DataFrame | None":
    """The PRE-FREEZE stored candidate effects, read before they are overwritten.

    `04_h6b_control_vintage_comparison.csv` from the previous run holds both
    vintages' effects, intervals and p-values on one row per outcome. Reading it
    at the start of this run — before anything is written — turns the freeze
    into a genuine reproduction check rather than a comparison of a run against
    itself.
    """
    path = os.path.join(C.DIR_H6B, "04_h6b_control_vintage_comparison.csv")
    if not os.path.exists(path):
        return None
    return pd.read_csv(path)


def freeze_validation(stored: "pd.DataFrame | None", changes: dict,
                      vintage: str) -> pd.DataFrame:
    """Stored candidate vs independent refit, one row per margin.

    §24/§25 of the freeze brief: a stored candidate is promoted to canonical
    ONLY after the specification has been refitted and the two agree. The point
    is to catch a promotion that quietly changed the thing it promoted.

    `match` is exact to 1e-9 on the effect, both interval bounds and the raw
    p-value. Anything looser would let a real change through as a rounding
    story.
    """
    tag = "2023" if vintage == "2023_baseline" else "2024"
    label = ("2023 baseline (promoted to PRIMARY)" if tag == "2023"
             else "2024 contemporaneous (retained as SENSITIVITY)")
    rows = []
    for _test_id, outcome in C.H6B_MARGINS:
        refit = changes["fits"][outcome][vintage]["row"]
        rec = {
            "outcome": outcome,
            "control_vintage": vintage,
            "role_after_freeze": label,
            "refit_effect": float(refit["effect"]),
            "refit_ci": f"[{refit['ci_low']:.10g}, {refit['ci_high']:.10g}]",
            "refit_p": float(refit["p_raw"]),
            "refit_n_tracts": int(refit["n_tracts"]),
            "refit_n_counties": int(refit["n_counties"]),
        }
        if stored is None or f"effect_{tag}_contemporaneous" not in stored.columns \
                and f"effect_{tag}_baseline" not in stored.columns:
            rec.update({
                "stored_effect": np.nan, "stored_ci": "(no stored candidate)",
                "stored_p": np.nan, "absolute_difference": np.nan,
                "match": "NO STORED CANDIDATE — first run on this tree",
            })
            rows.append(rec)
            continue
        col_e = (f"effect_2023_baseline" if tag == "2023"
                 else "effect_2024_contemporaneous")
        col_lo = f"ci_low_{tag}"
        col_hi = f"ci_high_{tag}"
        col_p = f"p_raw_{tag}"
        srow = stored[stored["outcome"] == outcome]
        if srow.empty:
            rec.update({"stored_effect": np.nan, "stored_ci": "(outcome absent)",
                        "stored_p": np.nan, "absolute_difference": np.nan,
                        "match": "OUTCOME ABSENT FROM STORED CANDIDATE"})
            rows.append(rec)
            continue
        srow = srow.iloc[0]
        d_eff = abs(float(srow[col_e]) - float(refit["effect"]))
        d_lo = abs(float(srow[col_lo]) - float(refit["ci_low"]))
        d_hi = abs(float(srow[col_hi]) - float(refit["ci_high"]))
        d_p = abs(float(srow[col_p]) - float(refit["p_raw"]))
        ok = max(d_eff, d_lo, d_hi) < 1e-9 and d_p < 1e-9
        rec.update({
            "stored_effect": float(srow[col_e]),
            "stored_ci": f"[{float(srow[col_lo]):.10g}, {float(srow[col_hi]):.10g}]",
            "stored_p": float(srow[col_p]),
            "absolute_difference": d_eff,
            "abs_diff_ci_low": d_lo, "abs_diff_ci_high": d_hi,
            "abs_diff_p": d_p,
            "match": "PASS" if ok else "FAIL",
        })
        rows.append(rec)
    out = pd.DataFrame(rows)
    out["tolerance"] = 1e-9
    out["stored_source"] = ("output/tables/sq3/h6b_changes/"
                            "04_h6b_control_vintage_comparison.csv, as written by "
                            "the run PRECEDING this freeze")
    out["freeze_date"] = FREEZE_DATE
    return out


def sample_invariance(changes: dict) -> pd.DataFrame:
    """Does changing the control vintage change the analysis SAMPLE?

    It must not. Both vintages are fitted on one frame built from the union of
    every covariate either needs, precisely so that a difference between them is
    a difference in specification and not in population. This asserts that the
    tract SETS are identical, not merely the counts — two samples of the same
    size can still be different samples.
    """
    rows = []
    for _test_id, outcome in C.H6B_MARGINS:
        a = changes["fits"][outcome]["2023_baseline"]
        b = changes["fits"][outcome]["2024_contemporaneous"]
        fa = set(a["frame"]["fips"])
        fb = set(b["frame"]["fips"])
        rows.append({
            "outcome": outcome,
            "n_2023_controls": int(len(a["frame"])),
            "n_2024_controls": int(len(b["frame"])),
            "same_n": len(fa) == len(fb),
            "same_fips": fa == fb,
            "n_only_in_2023": int(len(fa - fb)),
            "n_only_in_2024": int(len(fb - fa)),
            "n_counties_2023": int(a["frame"]["county"].nunique()),
            "n_counties_2024": int(b["frame"]["county"].nunique()),
            "same_counties": (a["frame"]["county"].nunique()
                              == b["frame"]["county"].nunique()),
        })
    out = pd.DataFrame(rows)
    bad = out[~(out["same_fips"] & out["same_counties"])]
    if len(bad):
        raise AssertionError(
            "changing the H6b control vintage altered the analysis sample:\n"
            + bad.to_string(index=False)
            + "\nBoth vintages are fitted on one frame built from the union of "
              "their covariates; a divergence here means that construction "
              "broke, and the vintage comparison would be comparing two "
              "populations rather than two specifications.")
    out["rule"] = (
        "both vintages are fitted on the SAME frame, built from the union of "
        "every covariate either needs, so the comparison is of specifications "
        "and not of populations. Asserted on the tract SETS, not the counts.")
    return out


# ===========================================================================
# REGISTRIES
# ===========================================================================
def build_analysis_registry(reg: C.AnalysisRegistry) -> pd.DataFrame:
    """Every block, its status, and whether it may print a verdict."""
    reg.add("PART I", "national NFIP policy-stock context", C.DESCRIPTIVE,
            "national, 2009-2025", "policies in force", "supporting",
            "none — read from the canonical long-run stage")
    reg.add("PART I", "observed NFIP presence landscape", C.DESCRIPTIVE,
            "all eligible tracts", C.RATIO_SHORT_LABEL, "supporting",
            "none — distributional description")
    reg.add("PART I", "distribution of expected flood-loss risk", C.DESCRIPTIVE,
            "all eligible tracts", "FLOOD_EALT", "supporting", "none")
    reg.add("PART I", "potential protection-gap hotspots", C.DESCRIPTIVE,
            "top 20% national Flood EAL (top 10% sensitivity)",
            "presence class within high-EAL tracts", "supporting", "none")
    reg.add("PART I", "CRS landscape", C.DESCRIPTIVE,
            "NFIP-positive tracts", "recorded positive CRS classification share",
            "supporting", "none")

    for test_id, outcome in C.H6A_MARGINS:
        reg.add("PART II", f"H6a {test_id}", C.PRIMARY_ASSOC,
                L.POPULATION[outcome], outcome, "primary",
                "county-clustered", C.H6A_FAMILY)
    reg.add("PART II", "supporting level outcomes", C.SUPPORTING_ASSOC,
            "NFIP-positive / all eligible tracts",
            "total coverage; policy count; combined deductible; contents "
            "deductible; contents composition",
            "supporting", "county-clustered")

    for test_id, outcome in C.H6B_MARGINS:
        reg.add("PART III", f"H6b {test_id}", C.PRIMARY_ASSOC,
                CH.CHANGE_SPECS[outcome]["sample_rule"], outcome, "primary",
                "county-clustered", C.H6B_FAMILY,
                note=(f"{CH.PRIMARY_SPEC_STATUS}; model family = linear "
                      f"associational; control vintage = 2023 baseline; "
                      f"frozen {CH.FREEZE_DATE}. {CH.UMBRELLA_VERDICT}"))
    reg.add("PART III", "contemporaneous-control sensitivity", C.DESCRIPTIVE,
            "the change panels, same sample as the primary",
            "the four change margins under 2024 endpoint controls",
            "supporting", "county-clustered",
            note=CH.SENSITIVITY_ROLE)

    reg.add("PART IV", "CRS incidence and strength context", C.SUPPORTING_ASSOC,
            "NFIP-positive tracts; positive-class tracts",
            "recorded CRS classification share; recorded rating strength",
            "supporting", "county-clustered",
            note="hypothesis-neutral; the H9a/H9b labels and their verdicts are retired")

    reg.add("PART V", "racial/ethnic risk context", C.DESCRIPTIVE,
            "all eligible tracts", "FLOOD_EALT by composition", "supporting",
            "none",
            note=("control_timing = not applicable — a 2024 cross-sectional "
                  "description, using 2024 composition"))
    reg.add("PART V", "racial/ethnic 2024 protection description", C.DESCRIPTIVE,
            "the four level-margin populations", "the four 2024 margins",
            "supporting", "none",
            note=("control_timing = not applicable — this block describes 2024 "
                  "protection LEVELS and uses 2024 composition. It is "
                  "deliberately NOT re-vintaged with the change models."))
    reg.add("PART V", "racial/ethnic change extension (R1 / R2)",
            C.SUPPORTING_ASSOC, "the change panels",
            "CER; CDI; CTU; DII_building", "supporting", "county-clustered",
            note=(f"control_timing = {C.CHANGE_ANALYSIS_CONTROL_TIMING}; "
                  f"control_vintage = 2023 baseline; composition, poverty and "
                  f"housing context all measured at the start of the "
                  f"2023->2024 interval. No new multiplicity family is "
                  f"declared for this block."))

    reg.add("PART VI", "H7 affordability measurement gap", C.STRUCTURED_MEAS,
            "FIAR cross-section, 25,486 tracts",
            "H; T; U; O; D; MR; OR over the 0.5-5% burden grid",
            "supporting", H7.INFERENCE,
            note=(f"measurement_status = {H7.MEASUREMENT_STATUS}; frozen "
                  f"{H7.FREEZE_DATE}; author_decision_open = False. "
                  f"{H7.VERDICT}"))

    reg.add("PART VII", "equity synthesis", C.DESCRIPTIVE,
            "derived from Parts II, III and V", "reporting summary",
            "supporting", "inherited — no new estimate")

    reg.add("APPENDIX", "FIAR premium/income decomposition", C.APPENDIX_EXPL,
            "FIAR panel", "log premium; log income; log FIAR", "appendix",
            "county-clustered",
            note="11c_SQ3_appendix_fiar_decomposition.py; not a mechanism test")
    reg.add("APPENDIX", "mandatory-purchase exploration", C.APPENDIX_EXPL,
            "the change panels", "CER; CDI; CTU; DII_building", "appendix",
            "county-clustered",
            note=(f"11e_SQ3_appendix_mandatory_purchase.py; control_timing = "
                  f"{C.CHANGE_ANALYSIS_CONTROL_TIMING}; control_vintage = 2023 "
                  f"baseline; fixed 2023 exposure. No verdict, no causal "
                  f"reading."))
    return reg.frame()


def build_control_registry() -> pd.DataFrame:
    """The construct role of every variable that could enter a model."""
    rows = []
    for name, role in C.CONSTRUCT_ROLES:
        rows.append({
            "variable": name, "construct_role": role,
            "in_primary_design": name in C.PRIMARY_DESIGN or name == "state_fe",
            "excluded_from_primary": name in C.EXCLUDED_FROM_PRIMARY,
        })
    out = pd.DataFrame(rows)
    out["primary_design"] = " + ".join(C.PRIMARY_DESIGN) + " + State FE"
    out["legacy_design"] = " + ".join(C.LEGACY_DESIGN) + " + State FE"
    out["log_pop_note"] = (
        "log_pop is excluded from every primary specification. Its measured "
        "overlap is with log_owner_occ_sfh (Spearman 0.58-0.69), not with "
        "modelled expected flood loss (0.38-0.41), and owner-occupied "
        "single-family stock is the construct that counts insurable units. It "
        "is retained as a diagnostic variable only.")
    out["nri_note"] = C.NRI_BUILDING_SHARE_NOTE
    out["h6b_control_vintage"] = "2023 baseline (author approved 2026-08-19)"
    out["h6b_vintage_note"] = CH.PRIMARY_VINTAGE_NOTE
    out["change_model_control_timing"] = C.CHANGE_ANALYSIS_CONTROL_TIMING
    out["change_model_timing_rule"] = C.CHANGE_TIMING_RULE
    return out


def build_change_control_registry() -> pd.DataFrame:
    """Per-model temporal alignment of every CHANGE-model control.

    The existing control registry says what each construct is FOR; this says
    WHEN it is measured, which is the property the 2026-08-19 freeze left
    inconsistent across blocks.
    """
    import core_io
    MP = core_io.load_sibling("11e_SQ3_appendix_mandatory_purchase.py",
                              "_mp_for_controls")
    role = dict(C.CONSTRUCT_ROLES)

    def _rows(block, status, outcome, cols, extra_roles):
        for col in cols:
            fixed = col in C.FIXED_CONTEXT_COLUMNS
            base = col[:-len(C.BASELINE_SUFFIX)] if col.endswith(
                C.BASELINE_SUFFIX) else col
            yield {
                "block": block, "status": status, "outcome": outcome,
                "control": col,
                "construct_role": extra_roles.get(base,
                                                  role.get(base, role.get(col, ""))),
                "time_varying": not fixed,
                "control_vintage": ("FIXED NRI v1.20.0 CONTEXT" if fixed
                                    else "2023"),
                "change_interval": "2023->2024",
                "timing_rule": C.CHANGE_ANALYSIS_CONTROL_TIMING,
            }

    race_roles = {c: f"{lab} — tract-level composition (ecological)"
                  for c, lab in C.RACE_SHARES}
    rows = []
    for _tid, outcome in C.H6B_MARGINS:
        focal = CH.FOCAL_BY_VINTAGE[CH.PRIMARY_VINTAGE]
        h6b_cols = list(CH.VINTAGES[CH.PRIMARY_VINTAGE])
        rows += list(_rows("H6b primary", C.PRIMARY_ASSOC, outcome, h6b_cols, {}))
        base_controls = [c for c in h6b_cols if c != focal]
        race_cols = list(R.race_cols(R.CHANGE_COMPOSITION_VINTAGE))
        rows += list(_rows("Race R1", C.SUPPORTING_ASSOC, outcome,
                           race_cols + base_controls, race_roles))
        rows += list(_rows("Race R2", C.SUPPORTING_ASSOC, outcome,
                           race_cols + base_controls + [focal], race_roles))
        mp_roles = {MP.EXPOSURE: MP.EXPOSURE_LABEL}
        rows += list(_rows("Mandatory purchase A", C.APPENDIX_EXPL, outcome,
                           [MP.EXPOSURE] + base_controls, mp_roles))
        rows += list(_rows("Mandatory purchase B", C.APPENDIX_EXPL, outcome,
                           [MP.EXPOSURE] + base_controls + [focal], mp_roles))
    out = pd.DataFrame(rows)
    # the fixed exposure is a 2023 quantity but is not "re-vintaged" — it was
    # always fixed at 2023, which the registry should say rather than imply.
    out.loc[out["control"] == MP.EXPOSURE, "control_vintage"] = (
        "fixed 2023 (exposure, never re-vintaged)")
    out["timing_rule_statement"] = C.CHANGE_TIMING_RULE
    out["fixed_context_note"] = C.FIXED_CONTEXT_NOTE
    return out


def build_change_model_timing_registry() -> pd.DataFrame:
    """change_model_timing_registry.csv — one row per change-model block.

    The point of this table is to make a temporal-alignment inconsistency
    IMPOSSIBLE TO HOLD SILENTLY. The 2026-08-19 result freeze created one — H6b
    on 2023 controls, two supporting blocks on 2024 — and it was only visible
    because a report said so in prose. A registry states it as data, so a test
    can assert it and the next change pair inherits the rule rather than
    re-arguing it.
    """
    import core_io
    R_ = R
    MP = core_io.load_sibling("11e_SQ3_appendix_mandatory_purchase.py",
                              "_mp_for_timing")
    base = "2023 baseline"
    rows = [
        {"analysis": "H6b primary change margins (CER, CDI, CTU, DII_building)",
         "block": "PART III", "status": C.PRIMARY_ASSOC,
         "change_interval": "2023->2024",
         "exposure_vintage": "not applicable — the focal variable is poverty",
         "SES_vintage": base, "race_vintage": "not in this design",
         "housing_vintage": base},
        {"analysis": "H6b contemporaneous-control sensitivity",
         "block": "PART III supporting", "status": C.DESCRIPTIVE,
         "change_interval": "2023->2024",
         "exposure_vintage": "not applicable",
         "SES_vintage": "2024 endpoint (SENSITIVITY ONLY — not primary)",
         "race_vintage": "not in this design",
         "housing_vintage": "2024 endpoint (SENSITIVITY ONLY)"},
        {"analysis": "Race R1 / R2 change extension",
         "block": "PART V", "status": C.SUPPORTING_ASSOC,
         "change_interval": "2023->2024",
         "exposure_vintage": "not applicable — composition is the focal set",
         "SES_vintage": f"{base} (R2 only; R1 carries no poverty term)",
         "race_vintage": base, "housing_vintage": base},
        {"analysis": "Mandatory-purchase appendix",
         "block": "APPENDIX", "status": C.APPENDIX_EXPL,
         "change_interval": "2023->2024",
         "exposure_vintage": "fixed 2023 recorded mandatory-purchase share",
         "SES_vintage": f"{base} (specification B only)",
         "race_vintage": "not in this design", "housing_vintage": base},
        {"analysis": "Race 2024 LEVEL descriptives (risk context, margins)",
         "block": "PART V", "status": C.DESCRIPTIVE,
         "change_interval": "not applicable — a 2024 cross-section",
         "exposure_vintage": "not applicable",
         "SES_vintage": "2024", "race_vintage": "2024",
         "housing_vintage": "2024"},
        {"analysis": "H6a 2024 protection levels",
         "block": "PART II", "status": C.PRIMARY_ASSOC,
         "change_interval": "not applicable — a 2024 cross-section",
         "exposure_vintage": "not applicable",
         "SES_vintage": "2024", "race_vintage": "not in this design",
         "housing_vintage": "2024"},
    ]
    out = pd.DataFrame(rows)
    out["risk_context"] = C.FIXED_CONTEXT_NOTE
    # `timing_rule` is the STAGE's rule and is the same on every row. What
    # differs per row is what the rule implies for that analysis, so the kind
    # and the resulting timing are recorded separately — otherwise a reader (or
    # a test) sees BASELINE_YEAR beside a 2024 cross-section and reads it as a
    # claim that the cross-section uses baseline controls, which it does not.
    is_change = out["change_interval"] == "2023->2024"
    out["analysis_kind"] = np.where(is_change, "CHANGE", "CROSS_SECTION")
    is_sens = out["SES_vintage"].str.contains("SENSITIVITY")
    out["control_timing"] = np.where(
        is_change & ~is_sens, "BASELINE_YEAR",
        np.where(is_change, "ENDPOINT (sensitivity only)", "CONTEMPORANEOUS"))
    out["timing_rule"] = C.CHANGE_ANALYSIS_CONTROL_TIMING
    out["timing_rule_statement"] = C.CHANGE_TIMING_RULE
    out["future_pair_rule"] = CH.FUTURE_PAIR_RULE
    out["aligned_on"] = FREEZE_DATE
    # A change model must take its time-varying controls at the baseline; a
    # cross-section must not. Both halves are asserted, because over-applying
    # the rule would describe 2024 levels with 2023 characteristics.
    primary_change = is_change & ~is_sens
    bad = out[primary_change & ~(out["housing_vintage"].str.startswith(base))]
    if len(bad):
        raise AssertionError(
            "a 2023->2024 change model does not take its housing context at the "
            "2023 baseline:\n" + bad[["analysis", "housing_vintage"]].to_string(
                index=False))
    cross = out[~is_change]
    if cross["SES_vintage"].str.contains("2023").any():
        raise AssertionError(
            "a 2024 cross-sectional block is using 2023 characteristics. The "
            "baseline-year rule applies to CHANGE models only; applying it to a "
            "level analysis would describe 2024 protection with 2023 context.")
    out["status_check"] = "ALIGNED"
    return out


def build_h6b_control_vintage_registry() -> pd.DataFrame:
    """h6b_control_vintage_freeze.csv — the frozen vintage, control by control.

    One row per (outcome, control), saying whether the variable is TIME-VARYING
    and therefore takes its 2023 baseline value, or is a fixed contextual
    measure that has no annual series to take. `flood_eal` is the second kind:
    FEMA's expected annual loss is a modelled expected-loss context, not a
    yearly observation, so re-vintaging it would invent a 2023 quantity that
    does not exist.
    """
    time_varying = {
        "poverty_pct_2023": ("tract poverty rate, 2023", True, "poverty_pct"),
        "log_owner_occ_sfh_2023": (
            "log1p owner-occupied single-family housing stock, 2023", True,
            "log_owner_occ_sfh"),
        "flood_eal": (
            "log1p FLOOD_EALT — modelled expected annual flood loss", False, None),
    }
    role = dict(C.CONSTRUCT_ROLES)
    rows = []
    for test_id, outcome in C.H6B_MARGINS:
        for col in CH.VINTAGES[CH.PRIMARY_VINTAGE]:
            label, tv, contemporaneous = time_varying[col]
            base = col.replace("_2023", "")
            rows.append({
                "test_id": test_id,
                "outcome": outcome,
                "control": col,
                "control_label": label,
                "construct_role": role.get(base, role.get(col, "")),
                "time_varying": tv,
                "primary_vintage": ("2023 baseline" if tv else
                                    "not applicable — fixed contextual measure"),
                "previous_candidate_vintage": (contemporaneous or
                                               "unchanged (never re-vintaged)"),
                "reason": (
                    "baseline conditions temporally precede the 2023->2024 "
                    "change they are read against; the design is "
                    "X_2023 -> Delta Protection" if tv else
                    "FEMA National Risk Index expected annual loss is a fixed "
                    "modelled expected-loss context, not an annual series. "
                    "Manufacturing a 2023 EAL would invent a quantity that "
                    "does not exist."),
                "decision_id": "H6B_CONTROL_VINTAGE",
                "frozen_choice": "2023 BASELINE",
                "decision_date": CH.FREEZE_DATE,
            })
    out = pd.DataFrame(rows)
    out["focal_variable"] = "poverty_pct_2023 (the 2023 baseline tract poverty rate)"
    out["state_fe"] = True
    out["inference"] = "county-clustered"
    out["future_pair_rule"] = CH.FUTURE_PAIR_RULE
    return out


def attrition_levels(frame: pd.DataFrame, reg: C.SampleRegistry) -> None:
    """§22.1 — no silent sample drift, for the level margins."""
    for _test_id, outcome in C.H6A_MARGINS:
        reg.add(outcome, "1. starting universe (ACS-valid, 51 units)",
                len(frame), frame["county"].nunique(),
                frame.attrs.get("universe", ""))
        s = frame[frame["pop_eligible"]]
        reg.add(outcome, "2. geography valid", len(s), s["county"].nunique(),
                "territories excluded; tract key unique")
        s = s[s["pop_covariates_complete"]]
        reg.add(outcome, "3. covariates complete", len(s), s["county"].nunique(),
                " + ".join(C.PRIMARY_DESIGN))
        d = L.margin_sample(frame, outcome)
        reg.add(outcome, "4. outcome valid (final regression sample)", len(d),
                d["county"].nunique(), L.POPULATION[outcome])


# ===========================================================================
# CONSOLE
# ===========================================================================
def _rule(title: str) -> None:
    print("\n" + "=" * _W)
    print(f"  {title}")
    print("=" * _W)


def print_landscape(head: pd.DataFrame, cont: pd.DataFrame, meta: dict,
                    hs: pd.DataFrame) -> None:
    _rule("PART I — EQUITY LANDSCAPE  (descriptive)")
    print(f"  measure : {C.RATIO_LABEL}")
    print(f"  short   : {C.RATIO_SHORT_LABEL}")
    print(f"  formula : {C.RATIO_FORMULA}")
    print(f"  NOT a take-up, penetration, insurance or coverage rate.\n")
    for r in head.itertuples():
        print(f"    {r.group:<44} {r.n_tracts:>8,}  {r.share_of_tracts:6.2%}")
    print(f"\n  positive-ratio median cut : {meta['cut_value']:.5f}  "
          f"(over {meta['cut_basis_n_tracts']:,} tracts)")
    print(f"    lower positive presence  : {meta['n_class_1_lower_positive']:>8,}")
    print(f"    higher positive presence : {meta['n_class_2_higher_positive']:>8,}")
    print(f"    ratio undefined (no owner-occupied SFH stock): "
          f"{meta['n_ratio_undefined_with_policies']:>4,}")
    print(f"    ratio > 1 (reported, never clipped)          : "
          f"{meta['n_ratio_gt_1']:>4,}")
    c = cont.iloc[0]
    print(f"\n  continuous ratio among positive tracts: median {c['median']:.4f}  "
          f"IQR [{c['p25']:.4f}, {c['p75']:.4f}]  P90 {c['p90']:.4f}")
    print(f"  national aggregate (sum policies / sum stock): "
          f"{c['national_aggregate_ratio']:.4f}")
    prim = hs[hs["screen"].str.startswith("top 20%")]
    print(f"\n  potential protection-gap hotspots (top 20% modelled expected "
          f"annual flood loss):")
    for r in prim.itertuples():
        print(f"    {r.presence_class_label:<58} {r.n_tracts:>7,}  "
              f"{r.share_of_high_eal_tracts:6.2%}")


def print_margin_table(title: str, table: pd.DataFrame, mult: pd.DataFrame,
                       verdict_note: str = "") -> None:
    _rule(title)
    h = mult.set_index("test_id")["p_holm"].to_dict()
    print(f"  {'id':<7}{'outcome':<32}{'effect / +10pp':>16}  "
          f"{'95% CI':>26}  {'p raw':>10}  {'p Holm':>10}")
    print("  " + "-" * (_W - 4))
    for r in table.itertuples():
        ci = f"[{r.ci_low:,.3f}, {r.ci_high:,.3f}]"
        print(f"  {r.test_id:<7}{r.outcome:<32}{r.effect:>16,.3f}  {ci:>26}  "
              f"{r.p_raw:>10.2e}  {h.get(r.test_id, float('nan')):>10.2e}")
        print(f"         unit: {r.effect_unit}")
        print(f"         n = {r.n_tracts:,} tracts, {r.n_counties:,} counties  |  "
              f"{r.model_family}")
    if verdict_note:
        print(f"\n  {verdict_note}")


def print_h7(res: dict) -> None:
    _rule("PART VI — H7 AFFORDABILITY MEASUREMENT GAP  (provisional)")
    print(f"  status : {H7.STATUS}")
    print(f"  verdict: {H7.VERDICT}\n")
    g = res["grid_primary"]
    print(f"  {'b':>6}  {'H':>7}  {'T':>7}  {'U':>7}  {'O':>7}  {'D':>7}  "
          f"{'MR':>7}  {'OR':>7}  {'net H-T':>8}")
    print("  " + "-" * (_W - 4))
    for r in g.itertuples():
        print(f"  {r.burden_level_pct:>5.1f}%  {r.H_implied_burden_share:>7.4f}  "
              f"{r.T_tract_median_rule_share:>7.4f}  {r.U_overlooked_share:>7.4f}  "
              f"{r.O_overclassified_share:>7.4f}  {r.D_total_disagreement:>7.4f}  "
              f"{r.MR_miss_rate:>7.4f}  {r.OR_overclassification_rate:>7.4f}  "
              f"{r.net_delta_H_minus_T:>+8.4f}")
    print("\n  primary universe    : B25118, owner-occupied households")
    print("  named sensitivity   : B19001, all households")
    print("  net delta is a DIAGNOSTIC column: its sign changes inside the grid,")
    print("  so no single level characterises the direction.")
    n_pass = int((res["checks"]["result"] == "PASS").sum())
    print(f"\n  implementation checks: {n_pass}/{len(res['checks'])} PASS")


# ===========================================================================
# MAIN
# ===========================================================================
def main(allow_dirty: bool = False, force: bool = False,
         promote: bool = True) -> None:
    started = time.time()
    git = core_io.require_clean_working_tree(BASE_DIR, allow_dirty,
                                            "11_SQ3_equity.py")
    inputs = stage_inputs(BASE_DIR)
    declared = core_io.validate_inputs(inputs, BASE_DIR)
    stale = core_io.assert_inputs_not_stale(inputs, BASE_DIR, force,
                                            "11_SQ3_equity.py")

    C.ensure_dirs(C.DIR_LANDSCAPE, C.DIR_H6A, C.DIR_H6A_SUPPORT, C.DIR_H6B,
                  DIR_H6B_SUPPORT, C.DIR_RACE, C.DIR_H7, C.DIR_SYNTH,
                  C.DIR_CANDIDATE)

    # Everything is staged, checked, and only then promoted.
    staged: list[tuple[pd.DataFrame, str, str]] = []

    def stage(df: pd.DataFrame, directory: str, name: str,
              check_terms: bool = True) -> None:
        if check_terms:
            C.assert_terminology(df, name)
        staged.append((df, directory, name))

    print("=" * _W)
    print(f"  {ANALYSIS_NAME}")
    print("=" * _W)
    print(f"  flood-risk measure : {C.NRI_LABEL}")
    print(f"  definition         : {C.NRI_DEFINITION}")
    print(f"  NRI release        : {C.NRI_VERSION}")

    # ------------------------------------------------ frame + wiring checks --
    frame = C.build_equity_frame()
    counting = C.assert_point_in_time_counting_unit(frame)
    eal = C.assert_flood_eal_identity()
    frame, presence_meta = C.add_presence_classes(frame)
    frame = C.add_eal_rank(frame)
    print(f"\n  eligible tracts    : {len(frame):,}  "
          f"({frame['county'].nunique():,} counties, "
          f"{frame['state_fips'].nunique()} states)")
    print(f"  counting unit      : {counting['counting_unit']} "
          f"(max |diff| vs canonical panel {counting['max_abs_diff']:.1e})")
    print(f"  FLOOD_EALT identity: max |diff| {eal['max_abs_diff']:.1e} "
          f"over {eal['n_joined']:,} tracts")

    wiring = pd.DataFrame([counting, eal])
    stage(wiring, C.DIR_LANDSCAPE, "00_wiring_checks_2024.csv")

    mult = C.MultiplicityRegistry()
    areg = C.AnalysisRegistry()
    sreg = C.SampleRegistry()

    # ------------------------------------------------------------- PART I ---
    ctx = national_context()
    head, cont = presence_landscape(frame, presence_meta)
    chars = landscape_characteristics(frame)
    geo = landscape_geography(frame)
    risk = flood_risk_distribution(frame)
    riskgeo = flood_risk_geography(frame)
    hs, hsgeo = hotspots(frame)
    crs = crs_landscape(frame)

    tract_out = frame[[
        "fips", "state_abbr", "county", "presence_class", "presence_class_label",
        C.RATIO_COL, "ratio_gt_1", "n_policies_y1", "owner_occ_sfh",
        "owner_occ_sfh_detached", "owner_occ_sfh_attached",
        "owner_occ_sfh_detached_moe", "owner_occ_sfh_attached_moe",
        "poverty_pct", "median_hh_income", "flood_eal_raw", "flood_eal_pctile",
        "high_flood_eal_top20", "high_flood_eal_top10",
        "black_nh_share", "hispanic_share", "asian_nh_share", "other_share",
        "white_nh_share", "mortgage_share", "owner_share",
    ]].copy()
    tract_out["ratio_definition"] = C.RATIO_LABEL
    tract_out["ratio_not_a_rate"] = C.RATIO_NOT_A_RATE
    tract_out["presence_cut_value"] = presence_meta["cut_value"]
    tract_out["presence_cut_rule"] = C.PRESENCE_CUT_RULE

    stage(ctx, C.DIR_LANDSCAPE, "01_national_policy_stock_context.csv")
    stage(head, C.DIR_LANDSCAPE, "02_presence_landscape_headline_2024.csv")
    stage(cont, C.DIR_LANDSCAPE, "03_relative_presence_distribution_2024.csv")
    stage(chars, C.DIR_LANDSCAPE, "04_landscape_characteristics_2024.csv")
    stage(geo, C.DIR_LANDSCAPE, "05_landscape_geography_2024.csv")
    stage(risk, C.DIR_LANDSCAPE, "06_flood_risk_distribution_2024.csv")
    stage(riskgeo, C.DIR_LANDSCAPE, "07_flood_risk_geography_2024.csv")
    stage(hs, C.DIR_LANDSCAPE, "08_protection_gap_hotspots_2024.csv")
    stage(hsgeo, C.DIR_LANDSCAPE, "09_protection_gap_hotspot_geography_2024.csv")
    stage(crs, C.DIR_LANDSCAPE, "10_crs_landscape_2024.csv")
    stage(tract_out, C.DIR_LANDSCAPE, "11_landscape_tract_measures_2024.csv")
    print_landscape(head, cont, presence_meta, hs)

    # ------------------------------------------------------------ PART II ---
    levels = L.fit_all_margins(frame, mult)
    migration = L.control_migration_table(levels)
    supporting = L.fit_supporting_levels(frame)
    ccp = L.contents_composition(frame)
    cdd = L.contents_deductible_descriptive(frame)
    # The strict valid-code combined deductible. It cannot be built from the SQ2
    # panel — that panel already coalesces an unreadable contents code to zero,
    # and the strict rule has to tell that case apart from a policy with no
    # contents contract — so it comes from one policy-level pass whose counts are
    # tied out against the panel per tract before anything is fitted.
    contract = L.contract_term_aggregate()
    tieout = L.assert_contract_aggregate_ties_out(
        L.margin_sample(frame, L.CD_OUTCOME).merge(contract, on="fips",
                                                   how="inner"))
    combined = L.combined_deductible_supporting(frame, contract)
    attrition_levels(frame, sreg)

    # ----------------------------------------------------------- PART III ---
    # Read the PREVIOUS run's stored candidates before anything is written, so
    # the freeze validation compares this run's refit against what was on disk
    # rather than against itself.
    stored_candidates = _stored_vintage_candidates()
    chframe = CH.build_change_frame(frame)
    changes = CH.fit_all_changes(chframe, mult)
    vintage = CH.vintage_comparison(changes)
    CH.change_attrition(chframe, sreg)
    baseline_validation = freeze_validation(stored_candidates, changes,
                                            CH.PRIMARY_VINTAGE)
    sensitivity_validation = freeze_validation(stored_candidates, changes,
                                               CH.SENSITIVITY_VINTAGE)
    invariance = sample_invariance(changes)

    # ------------------------------------------------------------- PART V ---
    race_risk = R.risk_context_by_composition(frame)
    race_levels = R.levels_by_composition(frame)
    race_change = R.fit_race_extension(chframe)
    race_move = R.r1_r2_movement(race_change)

    # ------------------------------------------------------------ PART VI ---
    h7 = H7.run()

    # --------------------------------------------- multiplicity + verdicts ---
    mtable = mult.finalise()
    mtable["holm_note"] = (
        "H6a and H6b are SEPARATE Holm families of exactly four tests each. "
        "They are never pooled. CRS, race, H7 and the appendices are outside "
        "both families and carry no adjusted p-value.")
    hol = mtable.set_index("test_id")["p_holm"].to_dict()
    for t in (levels["table"], changes["table"]):
        t["p_holm"] = t["test_id"].map(hol)
    levels["table"]["verdict_allowed"] = True
    changes["table"]["verdict_allowed"] = False

    # ----------------------------------------------------------- PART VII ---
    synth = synthesis(levels, changes, race_change, mtable)

    # ------------------------------------------------------------ staging ---
    stage(levels["table"], C.DIR_H6A, "01_h6a_primary_margins_2024.csv")
    stage(levels["coeffs"], C.DIR_H6A, "02_h6a_primary_coefficients_2024.csv")
    stage(levels["legacy_table"], C.DIR_H6A,
          "03_h6a_legacy_control_diagnostic_2024.csv")
    stage(migration, C.DIR_RECON, "04_h6_control_migration.csv")
    stage(supporting["table"], C.DIR_H6A_SUPPORT,
          "01_supporting_level_outcomes_2024.csv")
    stage(supporting["coeffs"], C.DIR_H6A_SUPPORT,
          "02_supporting_level_coefficients_2024.csv")
    stage(pd.concat([supporting["legacy_table"], combined["legacy_table"]],
                    ignore_index=True),
          C.DIR_H6A_SUPPORT, "10_supporting_legacy_control_diagnostic_2024.csv")
    stage(ccp["profile"], C.DIR_H6A_SUPPORT,
          "03_contents_composition_by_poverty_2024.csv")
    stage(ccp["identity_audit"], C.DIR_H6A_SUPPORT,
          "04_contents_composition_identity_audit_2024.csv")
    stage(cdd["profile"], C.DIR_H6A_SUPPORT,
          "05_contents_deductible_poverty_profile_2024.csv")
    stage(cdd["tiers"], C.DIR_H6A_SUPPORT, "06_contents_deductible_tiers_2024.csv")
    stage(combined["table"], C.DIR_H6A_SUPPORT,
          "07_combined_deductible_per_policy_2024.csv")
    stage(combined["coeffs"], C.DIR_H6A_SUPPORT,
          "08_combined_deductible_coefficients_2024.csv")
    stage(tieout, C.DIR_H6A_SUPPORT,
          "09_contract_term_tie_out_2024.csv")

    stage(changes["table"], C.DIR_H6B, "01_h6b_primary_margins_2023_2024.csv")
    stage(changes["coeffs"], C.DIR_H6B, "02_h6b_primary_coefficients.csv")
    stage(changes["alt_vintage_table"], DIR_H6B_SUPPORT,
          "01_h6b_contemporaneous_control_sensitivity.csv")
    stage(vintage, C.DIR_H6B, "04_h6b_control_vintage_comparison.csv")
    stage(baseline_validation, C.DIR_H6B, "05_h6b_baseline_freeze_validation.csv")
    stage(sensitivity_validation, DIR_H6B_SUPPORT,
          "02_h6b_contemporaneous_sensitivity_validation.csv")
    stage(invariance, C.DIR_H6B, "06_h6b_sample_invariance.csv")

    stage(race_risk, C.DIR_RACE, "01_risk_context_by_composition_2024.csv")
    stage(race_levels, C.DIR_RACE, "02_levels_by_composition_2024.csv")
    stage(race_change["table"], C.DIR_RACE, "03_change_extension_r1_r2.csv")
    stage(race_change["joint"], C.DIR_RACE, "04_joint_composition_tests.csv")
    stage(race_change["coeffs"], C.DIR_RACE, "05_change_extension_coefficients.csv")
    stage(race_move, C.DIR_RACE, "06_r1_to_r2_movement.csv")

    stage(h7["grid_primary"], C.DIR_H7, "h7_primary_grid_b25118.csv")
    stage(h7["grid_sensitivity"], C.DIR_H7, "h7_sensitivity_grid_b19001.csv")
    stage(h7["bounds"], C.DIR_H7, "h7_interpolation_bounds.csv")
    stage(h7["cancellation"], C.DIR_H7, "h7_cancellation_decomposition.csv")
    stage(h7["universe_comparison"], C.DIR_H7, "h7_income_universe_comparison.csv")
    stage(h7["checks"], C.DIR_H7, "h7_implementation_checks.csv")
    stage(h7["join_audit"], C.DIR_H7, "h7_b25118_join_audit.csv")

    stage(synth, C.DIR_SYNTH, "01_equity_synthesis.csv")

    areg_df = build_analysis_registry(areg)
    stage(areg_df, C.DIR_SYNTH, "analysis_registry.csv")
    stage(mtable, C.DIR_SYNTH, "multiplicity_registry.csv")
    stage(sreg.frame(), C.DIR_SYNTH, "sample_registry.csv")
    stage(build_control_registry(), C.DIR_SYNTH, "control_registry.csv")
    stage(build_h6b_control_vintage_registry(), C.DIR_SYNTH,
          "h6b_control_vintage_freeze.csv")
    stage(build_change_model_timing_registry(), C.DIR_SYNTH,
          "change_model_timing_registry.csv")
    stage(build_change_control_registry(), C.DIR_SYNTH,
          "change_model_control_registry.csv")
    stage(author_freeze_decisions(), C.DIR_SYNTH, "author_freeze_decisions.csv")

    # ------------------------------------------------------------- console --
    print_margin_table("PART II — H6a: 2024 PROTECTION LEVELS  (primary)",
                       levels["table"], mtable)
    print(f"\n  control migration: "
          f"{(migration['status'] == 'MIGRATED').sum()}/{len(migration)} margins "
          f"migrated to log_owner_occ_sfh without moving the substantive reading")
    print_margin_table("PART III — H6b: 2023->2024 PROTECTION DYNAMICS "
                       "(FROZEN, 2023-BASELINE CONTROLS)",
                       changes["table"], mtable,
                       verdict_note=(
                           f"{CH.PRIMARY_SPEC_STATUS} | controls: 2023 BASELINE "
                           f"(frozen {CH.FREEZE_DATE}).\n  "
                           f"{CH.UMBRELLA_VERDICT}"))
    for r in changes["table"].itertuples():
        print(f"    {r.outcome:<14} {r.interpretation_category}")
    print(f"\n  freeze validation (stored candidate vs independent refit): "
          f"{(baseline_validation['match'] == 'PASS').sum()}/"
          f"{len(baseline_validation)} PASS")
    print(f"  sample invariance across control vintages: "
          f"{'identical tract sets' if invariance['same_fips'].all() else 'DIVERGED'}")
    _rule("PART V — RACIAL/ETHNIC DISTRIBUTIONAL EQUITY  (supporting)")
    for r in race_change["joint"].itertuples():
        print(f"  {r.outcome:<14} {r.spec:<28} joint Wald chi2({r.wald_df}) = "
              f"{r.wald_chi2:8.3f}   p = {r.wald_p:.3e}")
    print(f"\n  {C.RACE_ECOLOGICAL_NOTE}")
    print_h7(h7)

    _rule("PART VII — EQUITY SYNTHESIS")
    for r in synth.itertuples():
        print(f"  {r.protection_margin:<26} level {r.level_gradient_per_10pp_poverty:>12,.3f}"
              f"   change {r.change_gradient_per_10pp_poverty:>8,.3f}"
              f"   race ext: {'yes' if r.racial_ethnic_extension_available else 'no'}")

    # ------------------------------------------------------------ promotion --
    written: list[str] = []
    for df, directory, name in staged:
        core_io.write_table(df, C.DIR_CANDIDATE, name, [], BASE_DIR)
    print(f"\n  {len(staged)} candidate tables written to "
          f"{core_io.project_relative(C.DIR_CANDIDATE, BASE_DIR)}")

    if promote:
        for df, directory, name in staged:
            os.makedirs(directory, exist_ok=True)
            core_io.write_table(df, directory, name, written, BASE_DIR)
        print(f"  promoted to the canonical tree ({len(written)} files)")
    else:
        print("  NOT promoted (--no-promote): candidates only")

    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="11_SQ3_equity.py",
        base_dir=BASE_DIR,
        input_paths=[si.path for si in inputs],
        outputs=written,
        runtime_seconds=time.time() - started,
        git=git,
        seed=None,
        stale_inputs=stale,
        extra={
            "declared_inputs": declared,
            "config": {
                "year": YEAR, "baseline_year": C.YEAR_BASE,
                "nri_version": C.NRI_VERSION,
                "nri_definition": C.NRI_DEFINITION,
                "h6a_family_size": C.H6A_FAMILY_SIZE,
                "h6b_family_size": C.H6B_FAMILY_SIZE,
                "h6a_margins": [o for _t, o in C.H6A_MARGINS],
                "h6b_margins": [o for _t, o in C.H6B_MARGINS],
                "primary_design": list(C.PRIMARY_DESIGN),
                "excluded_from_primary": list(C.EXCLUDED_FROM_PRIMARY),
                "presence_cut_value": presence_meta["cut_value"],
                "presence_cut_rule": C.PRESENCE_CUT_RULE,
                "h6b_status": CH.PRIMARY_SPEC_STATUS,
                "h6b_model_family": "linear associational",
                "h6b_control_vintage": CH.PRIMARY_VINTAGE,
                "h6b_control_vintage_status": CH.VINTAGE_STATUS,
                "h6b_sensitivity_vintage": CH.SENSITIVITY_VINTAGE,
                "h6b_umbrella_verdict": CH.UMBRELLA_VERDICT,
                "h7_status": H7.STATUS,
                "h7_measurement_status": H7.MEASUREMENT_STATUS,
                "h7_inference": H7.INFERENCE,
                "h7_multiplicity_family": H7.MULTIPLICITY_FAMILY,
                "author_freeze_date": FREEZE_DATE,
                "author_decisions_open": 0,
                "change_analysis_control_timing": C.CHANGE_ANALYSIS_CONTROL_TIMING,
                "change_model_blocks_aligned": [
                    "H6b primary", "Race R1/R2 change extension",
                    "Mandatory-purchase appendix"],
                "h7_burden_grid": list(H7.BURDEN_GRID),
                "h7_primary_universe": "B25118",
                "h7_sensitivity_universe": "B19001",
            },
        })
    rel = core_io.write_manifest(os.path.join(RUN_ROOT, OUT_MANIFEST),
                                 manifest, BASE_DIR)
    print(f"  provenance manifest: {rel}")
    print(f"  elapsed: {time.time() - started:,.1f}s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="SQ3 Equity — landscape, levels, dynamics, race, H7, synthesis.")
    parser.add_argument("--allow-dirty", action="store_true",
                        help="run even though the git working tree is dirty. "
                             "Outputs from such a run correspond to no commit.")
    parser.add_argument("--force", action="store_true",
                        help="run even though a declared input is older than "
                             "something it was derived from.")
    parser.add_argument("--no-promote", action="store_true",
                        help="write candidates only; do not promote to the "
                             "canonical output tree.")
    args = parser.parse_args()
    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee                                    # type: ignore[assignment]
    try:
        main(allow_dirty=args.allow_dirty, force=args.force,
             promote=not args.no_promote)
    finally:
        sys.stdout = _orig
        _tee.close()
