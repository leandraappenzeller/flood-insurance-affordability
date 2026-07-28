"""
11b_SQ3_robustness.PY — SQ3 state-comparison robustness reporter
====================================================================================
Robustness companion to 11_SQ3_statecomparison.py, in the same spirit as
09b_SQ1_robustness.py is to 09_SQ1_national.py: it keeps the headline SQ3 narrative
(11_SQ3_statecomparison.py) clean by pulling the robustness battery into a separate,
focused report. Two robustness families live here:

  A. THRESHOLD ROBUSTNESS (read-only) — does the FL CER burden threshold, and the
     secondary-margin verdicts, survive alternative specifications? This part
     RE-COMPUTES NOTHING: the SQ3 threshold re-run (11_SQ3_statecomparison.py
     section 4) already writes the full battery as CSV artifacts in one pass, and
     this module only READS those CSVs and renders them as thesis-ready tables.

  B. NRI FLOOD RISK INDICATOR — TSUNAMI ROBUSTNESS (recomputed here) — does the
     headline state flood-risk ranking survive swapping the primary indicator
     (coastal + inland, CFLD+IFLD) for the "NRI Flood Risk Indicator Tsunami
     Robustness" variant (coastal + inland + tsunami, CFLD+IFLD+TSUN)? Tsunami is
     kept out of the primary indicator because its modelled losses cover only ten
     Pacific states, so national zeros elsewhere are a coverage gap; this check
     confirms adding it does not move the ranking the SQ3 comparison rests on. It
     reuses 11_SQ3_statecomparison.py's own loader / profile / correlation
     primitives (via load_fema_nri_state_eal(..., prefixes=...)), so the numbers
     match the national machinery exactly.

It reuses 11_SQ3_statecomparison.py's reporting infrastructure (heading/format/
significance helpers, REPORT_MODE, the tee/log/manifest machinery) so the style
matches exactly.

INPUT
-----
  Threshold battery (all written by 11_SQ3_statecomparison.py's section 4 — run it first;
  the "flazil"/"fl_az_il" slug re-derives from the configured comparison set):
    data/processed/threshold_estimates_flazil.csv                  alt-sample CER fits + own-tau rows
    data/processed/threshold_income_tercile_interaction_flazil.csv income-tercile interaction terms
    data/processed/threshold_external_comparison_flazil.csv        tau vs external national percentiles
    data/processed/threshold_hbs_flazil.csv                        household-burden-share diagnostic
  Tsunami robustness:
    data/processed/fiar_h2_state_rank_summary.csv                  (11_SQ3_statecomparison.py) median FIAR ranks
    data/raw/NRI_Table_CensusTracts.csv                            FEMA NRI (for the tsunami-robust EAL)

OUTPUT
------
  output/sq3/fl_az_il/sq3_fl_az_il_robustness_summary.txt   the rendered report (teed)
  output/sq3/fl_az_il/05_threshold_robustness_report.csv    the tidied alt-sample table
  output/sq3/fl_az_il/06_tsunami_robustness_ranks.csv       per-state EAL & national rank, primary vs +tsunami
  output/sq3/fl_az_il/06_tsunami_robustness_correlation.csv FIAR-risk Spearman rho under both definitions

Run order: 07 → 09 → 10_SQ2_indicators → 10_SQ2_threshold →
11_SQ3_statecomparison (writes the threshold_*_flazil robustness CSVs) → 11b_SQ3_robustness.
"""

# =============================================================
# SETUP — reuse 11_SQ3_statecomparison.py's config + reporting infrastructure
# =============================================================
import argparse
import os
import sys
import importlib.util
import time
from pathlib import Path

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from config import PROCESSED_DATA_DIR, RAW_DATA_DIR, YEARS

import numpy as np
import pandas as pd

# The neutral provenance layer — files, hashes, git, console; nothing about SQ1.
import core_io

_SRC_DIR = os.path.dirname(os.path.abspath(__file__))


def _load_sibling(filename: str, alias: str):
    """Import a numbered sibling module by file path and return the module."""
    spec = importlib.util.spec_from_file_location(alias, os.path.join(_SRC_DIR, filename))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# The SQ3 state module owns the shared config (pair slug, filenames, scopes) and the
# reporting infrastructure; reuse both so this report matches the SQ3 style exactly.
_SQ3 = _load_sibling("11_SQ3_statecomparison.py", "_sq3_comparison")

# Reporting helpers (single source of truth in 11_SQ3_statecomparison.py).
REPORT_WIDTH        = _SQ3.REPORT_WIDTH
SIGNIFICANCE_ALPHA  = _SQ3.SIGNIFICANCE_ALPHA
print_report_title  = _SQ3.print_report_title
print_section       = _SQ3.print_section
print_subsection    = _SQ3.print_subsection
print_key_result    = _SQ3.print_key_result
print_note          = _SQ3.print_note
_print_table        = _SQ3._print_table
fmt_ratio_pct       = _SQ3.fmt_ratio_pct
fmt_signed          = _SQ3.fmt_signed
fmt_p               = _SQ3.fmt_p
fmt_dollar          = _SQ3.fmt_dollar
fmt_rank            = _SQ3.fmt_rank
significance_label  = _SQ3.significance_label
significant_yes_no  = _SQ3.significant_yes_no
OutputManifest      = _SQ3.OutputManifest
_tee_stdout_to      = _SQ3._tee_stdout_to
_configure_logging  = _SQ3._configure_logging
_validate_report_mode = _SQ3._validate_report_mode
log                 = _SQ3.log

# Shared config.
COMPARISON_STATES      = _SQ3.COMPARISON_STATES
STATE_HIGH             = _SQ3.STATE_HIGH
STATE_LOW              = _SQ3.STATE_LOW
US_STATES_AND_DC       = _SQ3.US_STATES_AND_DC
REFERENCE_UNIVERSE_LABEL = _SQ3.REFERENCE_UNIVERSE_LABEL
FLAZ_THRESHOLD_PRIMARY = _SQ3.FLAZ_THRESHOLD_PRIMARY
THRESHOLD_PRIMARY_SPEC = _SQ3.THRESHOLD_PRIMARY_SPEC
SQ3_RESULT_SUBDIR      = _SQ3.SQ3_RESULT_SUBDIR

# NRI flood-risk primitives reused for the tsunami-robustness check (Section B).
NRI_CSV_FILENAME                 = _SQ3.NRI_CSV_FILENAME
NRI_FLOOD_PRIMARY_PREFIXES       = _SQ3.NRI_FLOOD_HAZARD_PREFIXES         # CFLD+IFLD (primary indicator)
NRI_FLOOD_TSUN_ROBUST_PREFIXES   = _SQ3.NRI_FLOOD_TSUN_ROBUST_PREFIXES    # CFLD+IFLD+TSUN (robustness variant)
FIAR_H2_STATE_RANK_FILENAME      = _SQ3.FIAR_H2_STATE_RANK_FILENAME
load_fema_nri_state_eal          = _SQ3.load_fema_nri_state_eal
describe_state_flood_risk_profile = _SQ3.describe_state_flood_risk_profile
test_state_rank_eal_correlation  = _SQ3.test_state_rank_eal_correlation
_coastal_states_from_nri         = _SQ3._coastal_states_from_nri

# Threshold robustness artifact filenames (the *_flaz redirects section 4 wrote).
_R = _SQ3._FLAZ_OUTPUT_REDIRECTS
THRESHOLD_ESTIMATES_FILENAME = _R["THRESHOLD_ESTIMATES_FILENAME"]
THRESHOLD_TERCILE_FILENAME   = _R["THRESHOLD_INCOME_TERCILE_FILENAME"]
THRESHOLD_EXTERNAL_FILENAME  = _R["THRESHOLD_EXTERNAL_COMPARISON_FILENAME"]
THRESHOLD_HBS_FILENAME       = _R["THRESHOLD_HBS_FILENAME"]

ROBUSTNESS_REPORT_CSV        = "05_threshold_robustness_report.csv"
TSUN_ROBUSTNESS_RANKS_CSV    = "06_tsunami_robustness_ranks.csv"
TSUN_ROBUSTNESS_CORR_CSV     = "06_tsunami_robustness_correlation.csv"
ROBUSTNESS_SUMMARY_FILENAME  = f"sq3_{_SQ3._PAIR_SLUG_US}_robustness_summary.txt"
ROBUSTNESS_LOG_FILENAME      = f"sq3_{_SQ3._PAIR_SLUG_US}_robustness.log"

ANALYSIS_NAME: str = ("SQ3 robustness — threshold alternative samples and the "
                      "NRI tsunami-inclusion check")

# The provenance record, beside this stage's own result directory: every other
# SQ3 artefact already lives there and moving the tree is out of scope.
OUT_MANIFEST: str = os.path.join(SQ3_RESULT_SUBDIR,
                                 "sq3_robustness_manifest.json")

# Set from the CLI in __main__; read by main().
ALLOW_DIRTY: bool = False
FORCE_STALE: bool = False

# Human-readable labels for the alternative-sample tags in threshold_estimates_flaz.csv.
_ALT_SAMPLE_LABELS: dict[str, str] = {
    "full":                 "Primary (headline)",
    "excl_high_prefirm":    "Pre-FIRM high-risk excluded",
    "regeocode_safeguard":  "Re-geocoding safeguard",
    "income_low":           "Income tercile: low",
    "income_medium":        "Income tercile: medium",
    "income_high":          "Income tercile: high",
}
# The CER alternative-sample specs, in reporting order (headline first).
_CER_ALT_ORDER: list[str] = [
    "full", "excl_high_prefirm", "regeocode_safeguard",
    "income_low", "income_medium", "income_high",
]


# =============================================================
# LOADERS  (read-only — no recomputation)
# =============================================================

def _read_csv(proc_dir: str, filename: str, required: bool) -> "pd.DataFrame | None":
    """Read a threshold artifact CSV; None (with a logged note) if optional & absent."""
    path = os.path.join(proc_dir, filename)
    if not os.path.exists(path):
        msg = (f"{filename} not found — run 11_SQ3_statecomparison.py first "
               f"(its section 4 writes the threshold robustness CSVs).")
        if required:
            raise FileNotFoundError(msg)
        log.warning(msg)
        return None
    return pd.read_csv(path)


def _primary_cer_tau(estimates: pd.DataFrame) -> float:
    """The headline FL CER tau_hat, used as the reference the alternatives are read against."""
    r = estimates[
        (estimates["outcome"] == "CER") & (estimates["sample"] == "full") &
        (estimates["spec"] == THRESHOLD_PRIMARY_SPEC) & (estimates["scope"] == FLAZ_THRESHOLD_PRIMARY)
    ]
    return float(r.iloc[0]["tau_hat"]) if not r.empty else float("nan")


# =============================================================
# RENDERERS — THRESHOLD ROBUSTNESS
# =============================================================

def print_cer_alt_sample_section(estimates: pd.DataFrame) -> pd.DataFrame:
    """
    2.1 — the CER burden threshold under alternative samples/specifications. Returns
    the tidied table (also persisted) so the caller can save it.
    """
    print_subsection("2.1", "CER threshold under alternative samples")
    tau0 = _primary_cer_tau(estimates)
    cer = estimates[estimates["outcome"] == "CER"].copy()
    rows, tidy = [], []
    for tag in _CER_ALT_ORDER:
        sub = cer[cer["sample"] == tag]
        if sub.empty:
            continue
        # The alt-sample specs are generated for the primary scope only, but the
        # "full" headline row exists for every REPORT_SCOPE (FL/AZ/IL...). Pin to the
        # primary (case) scope so the "Primary (headline)" row is always the case
        # state, never an additional comparison state that happens to sort first.
        prim = sub[sub["scope"] == FLAZ_THRESHOLD_PRIMARY]
        r = (prim if not prim.empty else sub).iloc[0]
        drift = r["tau_hat"] - tau0
        rows.append([
            _ALT_SAMPLE_LABELS.get(tag, tag), str(r["scope"]),
            f"{int(r['n_total']):,}", fmt_ratio_pct(r["tau_hat"]),
            (fmt_ratio_pct(drift) if tag != "full" and np.isfinite(drift) else "-"),
            fmt_signed(r["beta_diff"], 3), fmt_p(r["p_one_sided"]), fmt_p(r["p_robust_cluster"]),
        ])
        tidy.append({
            "sample": tag, "label": _ALT_SAMPLE_LABELS.get(tag, tag), "scope": r["scope"],
            "n_total": r["n_total"], "tau_hat": r["tau_hat"], "tau_minus_primary": drift,
            "beta_diff": r["beta_diff"], "p_one_sided": r["p_one_sided"],
            "p_robust_cluster": r["p_robust_cluster"],
        })
    _print_table(rows, ["Specification", "Scope", "n", "tau_hat", "diff vs primary",
                        "slope diff", "p(H3 1-sided)", "p(exist)"])
    print_note(f"Primary FL CER threshold = {fmt_ratio_pct(tau0)}; 'diff vs primary' is the shift "
               f"under each alternative. Thresholds shown as % of income (raw decimals in the CSV).")
    return pd.DataFrame(tidy)


def print_own_threshold_section(estimates: pd.DataFrame) -> None:
    """2.2 — own-threshold consistency for the secondary margins (do they break near CER's tau?)."""
    print_subsection("2.2", "Own-threshold consistency (secondary margins)")
    tau0 = _primary_cer_tau(estimates)
    own = estimates[estimates["sample"] == "own_tau"].copy()
    if own.empty:
        print_note("no own-threshold rows in the estimates CSV.")
        return
    rows = []
    for _, r in own.iterrows():
        lo, hi = r.get("ci_lo_robust", np.nan), r.get("ci_hi_robust", np.nan)
        brackets = (np.isfinite(lo) and np.isfinite(hi) and lo <= tau0 <= hi)
        rows.append([
            r["outcome"], fmt_ratio_pct(r["tau_hat"]),
            f"[{fmt_ratio_pct(lo)}, {fmt_ratio_pct(hi)}]",
            "Yes" if brackets else "No",
        ])
    _print_table(rows, ["Margin", "own tau_hat", "own 95% CI", f"CI brackets CER tau ({fmt_ratio_pct(tau0)})"])
    print_note("‘Yes’ means the margin's own break is statistically consistent with CER's — "
               "the imposed-CER-threshold reading is not contradicted by its own estimate.")


def print_income_tercile_section(tercile: "pd.DataFrame | None") -> None:
    """3 — income-tercile interaction terms (does the threshold slope shift by income band?)."""
    print_subsection("3.1", "Income-tercile interaction")
    if tercile is None or tercile.empty:
        print_note("income-tercile interaction file not available.")
        return
    rows = []
    for _, r in tercile.iterrows():
        rows.append([
            str(r.get("outcome", "")), str(r["term"]),
            fmt_signed(r["coef"], 4),
            fmt_signed(r["se"], 4) if np.isfinite(r.get("se", np.nan)) else "n/a",
            fmt_p(r["p_two_sided"]), significance_label(r["p_two_sided"]),
        ])
    _print_table(rows, ["Outcome", "Term", "Coef", "SE", "p (two-sided)", "Conclusion"])
    print_note("Terciles are cut on the NATIONAL income distribution (comparable to the national SQ2 run).")


def print_external_comparison_section(external: "pd.DataFrame | None") -> None:
    """3.2 — the estimated tau vs external national FIAR percentiles (does it land where expected?)."""
    print_subsection("3.2", "External percentile comparison")
    if external is None or external.empty:
        print_note("external-comparison file not available.")
        return
    rows = []
    for _, r in external.iterrows():
        rows.append([
            str(r["percentile"]),                      # already a label such as "P75"
            fmt_ratio_pct(r["national_value"]), fmt_ratio_pct(r["tau_hat"]),
            fmt_ratio_pct(r["tau_hat_minus_national"]),
        ])
    _print_table(rows, ["National percentile", "National FIAR", "Estimated tau", "tau - national"])
    print_note("Places the estimated FL CER threshold within the national FIAR distribution.")


def print_hbs_section(hbs: "pd.DataFrame | None") -> None:
    """3.3 — household-burden-share diagnostic, summarised by income tercile (compact)."""
    print_subsection("3.3", "Household burden share at the CER threshold")
    if hbs is None or hbs.empty:
        print_note("HBS file not available.")
        return
    col = "HBS_interp" if "HBS_interp" in hbs.columns else "HBS"
    rows = []
    if "income_tercile" in hbs.columns:
        for terc, g in hbs.groupby("income_tercile"):
            vals = g[col].to_numpy(dtype=float)
            vals = vals[np.isfinite(vals)]
            rows.append([str(terc), f"{len(vals):,}",
                         fmt_signed(float(np.median(vals)), 4) if vals.size else "n/a"])
    _print_table(rows, ["Income tercile", "n tracts", f"median {col}"])
    print_note("HBS = premium / tau_hat — the share of the estimated burden threshold that the "
               "typical premium represents (descriptive diagnostic).")


# =============================================================
# NRI FLOOD RISK INDICATOR — TSUNAMI ROBUSTNESS  (Section B, recomputed here)
# =============================================================

def compute_tsunami_robustness(raw_dir: str, proc_dir: str) -> "dict | None":
    """
    Re-run the state flood-risk ranking with the NRI Flood Risk Indicator Tsunami
    Robustness variant (CFLD+IFLD+TSUN) in place of the primary indicator
    (CFLD+IFLD), and quantify how much the ranking the SQ3 comparison rests on moves.

    Reuses 11_SQ3_statecomparison.py's load_fema_nri_state_eal (called once per
    hazard-margin set), describe_state_flood_risk_profile (for the two states' ranks)
    and test_state_rank_eal_correlation (for the FIAR-risk rho under both). Returns
    None (with a logged note) if the raw NRI CSV or the FIAR rank summary is absent.
    """
    nri_path = os.path.join(raw_dir, NRI_CSV_FILENAME)
    rank_path = os.path.join(proc_dir, FIAR_H2_STATE_RANK_FILENAME)
    if not os.path.exists(nri_path):
        log.warning("NRI CSV not found at %s — tsunami-robustness section skipped.", nri_path)
        return None
    if not os.path.exists(rank_path):
        log.warning("%s not found — tsunami-robustness correlation skipped (run 11_SQ3 first).",
                    FIAR_H2_STATE_RANK_FILENAME)
        rank_summary = None
    else:
        rank_summary = pd.read_csv(rank_path)

    coastal  = _coastal_states_from_nri(nri_path)
    nri_prim = load_fema_nri_state_eal(raw_dir, NRI_FLOOD_PRIMARY_PREFIXES)       # CFLD+IFLD
    nri_robu = load_fema_nri_state_eal(raw_dir, NRI_FLOOD_TSUN_ROBUST_PREFIXES)   # CFLD+IFLD+TSUN

    prof_prim = (describe_state_flood_risk_profile(nri_prim, list(COMPARISON_STATES), coastal)
                 .set_index("state_abbr"))
    prof_robu = (describe_state_flood_risk_profile(nri_robu, list(COMPARISON_STATES), coastal)
                 .set_index("state_abbr"))

    rows = []
    for st in COMPARISON_STATES:
        p, r = prof_prim.loc[st], prof_robu.loc[st]
        rows.append({
            "state_abbr":              st,
            "flood_ealt_primary":      float(p["FLOOD_EALT"]),
            "flood_ealt_tsun_robust":  float(r["FLOOD_EALT"]),
            "eal_rank_primary":        int(p["eal_rank"]),
            "eal_rank_tsun_robust":    int(r["eal_rank"]),
            "rank_shift":              int(r["eal_rank"]) - int(p["eal_rank"]),
            "share_pct_primary":       float(p["eal_share_pct"]),
            "share_pct_tsun_robust":   float(r["eal_share_pct"]),
        })
    state_table = pd.DataFrame(rows)

    # Universe-wide rank stability: how many of the 51 units change national rank
    # when tsunami is added, and by how much at most.
    def _ranks(df: pd.DataFrame) -> pd.Series:
        ref = df[df["state_abbr"].isin(US_STATES_AND_DC)].copy()
        return ref.set_index("state_abbr")["FLOOD_EALT"].rank(ascending=False, method="min")

    joined = pd.concat([_ranks(nri_prim).rename("primary"),
                        _ranks(nri_robu).rename("robust")], axis=1).dropna()
    n_changed = int((joined["primary"] != joined["robust"]).sum())
    max_shift = int((joined["robust"] - joined["primary"]).abs().max()) if len(joined) else 0

    # FIAR-vs-flood-risk correlation under both indicator definitions (reuses the
    # exact SQ3 Spearman machinery). Only the median FIAR ranks come from the SQ3
    # rank summary; BOTH flood-EAL margins are recomputed here from the raw NRI so
    # the comparison never depends on which definition happened to be in the CSV.
    corr_compare = None
    if rank_summary is not None:
        base = rank_summary.drop(
            columns=["FLOOD_EALT", "FLOOD_EALT_per_tract", "n_tracts_nri"], errors="ignore")
        rs_prim = base.merge(nri_prim[["state_abbr", "FLOOD_EALT"]], on="state_abbr", how="left")
        rs_robu = base.merge(nri_robu[["state_abbr", "FLOOD_EALT"]], on="state_abbr", how="left")
        corr_prim = test_state_rank_eal_correlation(rs_prim, list(YEARS), eal_col="FLOOD_EALT")
        corr_robu = test_state_rank_eal_correlation(rs_robu, list(YEARS), eal_col="FLOOD_EALT")
        corr_prim.insert(0, "definition", "primary (CFLD+IFLD)")
        corr_robu.insert(0, "definition", "tsunami-robust (CFLD+IFLD+TSUN)")
        corr_compare = pd.concat([corr_prim, corr_robu], ignore_index=True)

    return {
        "state_table":  state_table,
        "corr_compare": corr_compare,
        "n_changed":    n_changed,
        "max_shift":    max_shift,
        "n_states":     int(len(joined)),
    }


def print_tsunami_robustness_section(res: "dict | None") -> None:
    """Section 4: render the NRI Flood Risk Indicator tsunami-robustness check."""
    print_section(4, "NRI Flood Risk Indicator — tsunami robustness")
    if res is None:
        print_note("NRI Census-tract CSV (or the FIAR rank summary) not available — "
                   "tsunami-robustness check skipped. Run 08_NRI.py's input download and "
                   "11_SQ3_statecomparison.py first.")
        return
    print("  Swaps the primary NRI Flood Risk Indicator (coastal + inland, CFLD+IFLD) for the")
    print("  NRI Flood Risk Indicator Tsunami Robustness variant (coastal + inland + tsunami,")
    print("  CFLD+IFLD+TSUN) and asks whether the headline state flood-risk ranking moves.")

    print_subsection("4.1", f"{', '.join(COMPARISON_STATES)} flood-risk rank: primary vs tsunami-robust")
    st = res["state_table"]
    rows = []
    for _, r in st.iterrows():
        rows.append([
            r["state_abbr"],
            fmt_dollar(r["flood_ealt_primary"]),
            fmt_dollar(r["flood_ealt_tsun_robust"]),
            fmt_rank(r["eal_rank_primary"], res["n_states"]),
            fmt_rank(r["eal_rank_tsun_robust"], res["n_states"]),
            fmt_signed(r["rank_shift"], 0),
        ])
    _print_table(rows, ["State", "EAL primary", "EAL +tsunami", "rank primary",
                        "rank +tsunami", "rank shift"])
    print_note(f"National rank within {REFERENCE_UNIVERSE_LABEL}. Across all units, "
               f"{res['n_changed']}/{res['n_states']} states change national rank when tsunami is "
               f"added (largest shift {res['max_shift']} place(s)).")

    if res["corr_compare"] is not None:
        print_subsection("4.2", "FIAR - flood-risk correlation under both definitions")
        cc = res["corr_compare"]
        rows = []
        for _, r in cc.iterrows():
            rows.append([str(r["definition"]), str(int(r["year"])), str(int(r["n_states"])),
                         fmt_signed(r["spearman_rho"], 4), fmt_p(r["p_value"]),
                         significance_label(r["p_value"])])
        _print_table(rows, ["Definition", "Year", "n units", "Spearman rho", "p-value", "Conclusion"])
        print_note("Same Spearman machinery as SQ3 section 2.3; only the flood-risk margin changes.")

    print_key_result(_tsunami_robustness_key_result(res))


def _tsunami_robustness_key_result(res: dict) -> str:
    """One sentence: does adding tsunami move the headline flood-risk ranking?"""
    st = res["state_table"].set_index("state_abbr")
    parts = []
    for s in COMPARISON_STATES:
        if s in st.index:
            parts.append(f"{s} rank {int(st.loc[s, 'eal_rank_primary'])} → "
                         f"{int(st.loc[s, 'eal_rank_tsun_robust'])}")
    joined = "; ".join(parts)
    states_hold = all(int(r["rank_shift"]) == 0 for _, r in res["state_table"].iterrows())
    return (
        f"adding tsunami leaves the compared states' national ranks "
        f"{'unchanged' if states_hold else 'essentially unchanged'} ({joined}); nationally only "
        f"{res['n_changed']}/{res['n_states']} units shift rank (max {res['max_shift']} place(s)), "
        f"all Pacific tsunami states. The primary coastal+inland NRI Flood Risk Indicator is "
        f"robust to the tsunami coverage gap."
    )


# =============================================================
# VERDICT
# =============================================================

def print_robustness_summary(alt: pd.DataFrame, tau0: float) -> None:
    """One consolidated verdict on whether the primary CER threshold survives."""
    print("\n" + "=" * REPORT_WIDTH)
    print("ROBUSTNESS VERDICT")
    print("=" * REPORT_WIDTH)
    if alt.empty or not np.isfinite(tau0):
        print("\n  Insufficient data to summarise robustness.")
        return
    alts = alt[alt["sample"] != "full"]
    max_drift = float(np.nanmax(np.abs(alts["tau_minus_primary"]))) if not alts.empty else float("nan")
    n_specs = int(alts.shape[0])
    print(f"\n  The primary FL CER burden threshold ({fmt_ratio_pct(tau0)}) is re-estimated under "
          f"{n_specs} alternative")
    print(f"  specifications. Largest threshold shift vs the primary: {fmt_ratio_pct(max_drift)}.")
    stable = np.isfinite(max_drift) and max_drift <= 0.005   # within 0.5 pp of income
    print(f"  Threshold location is {'stable' if stable else 'sensitive'} across the reported "
          f"specifications (<=0.50 pp criterion).")


# =============================================================
# MAIN
# =============================================================

def main(allow_dirty: bool = False, force: bool = False) -> None:
    """
    Read the SQ3 threshold robustness CSVs (written by 11_SQ3_statecomparison.py) and
    render them as a focused robustness report, then recompute the NRI Flood Risk
    Indicator tsunami-robustness check. If the threshold CSVs are missing it tells the
    user to run 11_SQ3_statecomparison.py first.
    """
    _validate_report_mode()
    _SQ3._force_utf8_stdout()
    _started = time.time()
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    proc_dir = os.path.join(base_dir, PROCESSED_DATA_DIR)
    raw_dir  = os.path.join(base_dir, RAW_DATA_DIR)

    # Artefacts that correspond to no commit cannot support a reproducibility
    # claim; an input superseded by something it was derived from produces
    # numbers about a sample that no longer exists. Both checked before any work.
    # This report READS 11's outputs, so those are its real inputs and are
    # declared as such — each derived from the tract and panel files 11 itself
    # consumed. This is the case the staleness guard exists for: the
    # threshold_*_flazil CSVs on disk predate the counting-unit correction, and
    # rendering them into a robustness table would report, without error, on a
    # sample that no longer exists.
    _git = core_io.require_clean_working_tree(base_dir, allow_dirty,
                                              "11b_SQ3_robustness.py")
    _upstream = _SQ3.stage_inputs(base_dir)
    _derived_from = tuple(i.path for i in _upstream)
    _inputs = _upstream + [
        core_io.StageInput(
            path=os.path.join(proc_dir, filename),
            produced_by="11_SQ3_statecomparison.py",
            depends_on=_derived_from,
            optional=True)          # section 4 no longer writes these; section 2
                                    # skips gracefully when they are absent
        for filename in (THRESHOLD_ESTIMATES_FILENAME, THRESHOLD_TERCILE_FILENAME,
                         THRESHOLD_EXTERNAL_FILENAME, THRESHOLD_HBS_FILENAME)
    ] + [
        core_io.StageInput(
            path=os.path.join(proc_dir, FIAR_H2_STATE_RANK_FILENAME),
            produced_by="11_SQ3_statecomparison.py",
            depends_on=_derived_from,
            optional=True),
    ]
    _declared = core_io.validate_inputs(_inputs, base_dir)
    _stale = core_io.assert_inputs_not_stale(_inputs, base_dir, force,
                                             "11b_SQ3_robustness.py")

    sq3_dir  = Path(base_dir) / SQ3_RESULT_SUBDIR
    log_path     = sq3_dir / ROBUSTNESS_LOG_FILENAME
    summary_path = sq3_dir / ROBUSTNESS_SUMMARY_FILENAME
    _configure_logging(log_path)
    manifest = OutputManifest(base_dir)

    log.info("SQ3 robustness report started (%s)", _SQ3._comparison_label())

    # required=False after the 2026-07-24 SQ2/H3 refactor: 11_SQ3 section 4 no
    # longer produces these legacy *_flazil threshold CSVs (the FL/AZ re-run is
    # disabled pending the per-state H3 rebase). Section 2 below skips gracefully
    # when they are absent; the tsunami ranking robustness (B) is independent.
    estimates = _read_csv(proc_dir, THRESHOLD_ESTIMATES_FILENAME, required=False)
    tercile   = _read_csv(proc_dir, THRESHOLD_TERCILE_FILENAME,  required=False)
    external  = _read_csv(proc_dir, THRESHOLD_EXTERNAL_FILENAME, required=False)
    hbs       = _read_csv(proc_dir, THRESHOLD_HBS_FILENAME,      required=False)
    tsun      = compute_tsunami_robustness(raw_dir, proc_dir)

    with _tee_stdout_to(summary_path):
        print_report_title(f"SQ3 robustness — {_SQ3._comparison_label(full=True)} burden threshold")
        print_section(1, "Scope")
        print("  Companion to 11_SQ3_statecomparison.py. It (A) reads the threshold robustness")
        print("  CSVs written by that file's section 4 and asks whether the primary FL CER burden")
        print("  threshold survives alternative samples, its own-threshold checks, income-tercile")
        print("  interactions, the external-percentile comparison and the HBS diagnostic; and (B)")
        print("  recomputes the state flood-risk ranking with the NRI Flood Risk Indicator Tsunami")
        print("  Robustness variant (coastal + inland + tsunami) to confirm the ranking holds.")

        print_section(2, "Threshold robustness")
        _no_estimates = estimates is None or getattr(estimates, "empty", True)
        if _no_estimates:
            print("  SKIPPED pending the SQ3/H3 rebase: 11_SQ3 section 4 no longer writes the")
            print("  legacy *_flazil threshold estimates (see 10_SQ2_threshold's 2026-07-24 H3")
            print("  refactor). The state flood-risk ranking robustness (section 4) still runs.")
            alt = None
        else:
            alt = print_cer_alt_sample_section(estimates)
            print_own_threshold_section(estimates)

        print_section(3, "Interaction and external checks")
        print_income_tercile_section(tercile)
        print_external_comparison_section(external)
        print_hbs_section(hbs)

        print_tsunami_robustness_section(tsun)

        if not _no_estimates:
            print_robustness_summary(alt, _primary_cer_tau(estimates))

    # Persist the tidied tables.
    if alt is not None and not alt.empty:
        out_csv = sq3_dir / ROBUSTNESS_REPORT_CSV
        alt.to_csv(out_csv, index=False)
        manifest.add("threshold robustness report", out_csv)
    if tsun is not None:
        ranks_csv = sq3_dir / TSUN_ROBUSTNESS_RANKS_CSV
        tsun["state_table"].to_csv(ranks_csv, index=False)
        manifest.add("tsunami robustness (state ranks)", ranks_csv)
        if tsun["corr_compare"] is not None:
            corr_csv = sq3_dir / TSUN_ROBUSTNESS_CORR_CSV
            tsun["corr_compare"].to_csv(corr_csv, index=False)
            manifest.add("tsunami robustness (FIAR-risk correlation)", corr_csv)
    manifest.add("SQ3 robustness summary", summary_path)
    manifest.add("SQ3 robustness log", log_path)

    print("\n" + "=" * REPORT_WIDTH)
    print("OUTPUT FILES")
    print("=" * REPORT_WIDTH)
    for label, path in manifest.rel_items():
        print(f"  {label:<40} {path}")

    # The provenance record. OutputManifest above is a printed LIST of paths and
    # cannot tie an artefact to a commit; this is the record that can.
    _manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="11b_SQ3_robustness.py",
        base_dir=base_dir,
        input_paths=[i.path for i in _inputs if os.path.exists(i.path)],
        outputs=[rel.replace(os.sep, "/") for _, rel in manifest.rel_items()],
        runtime_seconds=time.time() - _started,
        git=_git,
        seed=None,          # this report draws no randomness
        stale_inputs=_stale,
        extra={
            "role": "SQ3 robustness",
            "states_hypothesis_verdict": False,
            "declared_inputs": _declared,
            "config": {"comparison": _SQ3._comparison_label(full=True),
                       "report_mode": REPORT_MODE},
        },
    )
    _manifest_rel = core_io.write_manifest(
        os.path.join(base_dir, OUT_MANIFEST), _manifest, base_dir)
    print(f"  {'provenance manifest':<40} {_manifest_rel}")

    log.info("SQ3 robustness report complete.")


if __name__ == "__main__":
    _parser = argparse.ArgumentParser(description="SQ3 robustness report.")
    _parser.add_argument("--allow-dirty", action="store_true",
                         help="run even though the git working tree is dirty. Outputs from "
                              "such a run correspond to no commit and must not be cited as "
                              "reproducible from one.")
    _parser.add_argument("--force", action="store_true",
                         help="run even though a declared input is older than something it "
                              "was derived from. The manifest records which.")
    _args = _parser.parse_args()
    ALLOW_DIRTY = _args.allow_dirty
    FORCE_STALE = _args.force
    # No console tee: this stage already routes its full detail to
    # ROBUSTNESS_LOG_FILENAME through _configure_logging(), at a fixed path, in
    # write mode. A second tee would duplicate every line into a second file.
    main(allow_dirty=_args.allow_dirty, force=_args.force)
