"""
10c_SQ2_status_report.PY — read-only status report for SQ2 (10_SQ2_threshold + 10b)
===================================================================================
PURPOSE. One command that tells author and reviewer, from the artefacts on disk and
nothing else, what SQ2 currently says and where the code and its own
documentation disagree. It reads; it never writes into data/ or output/tables/.
The only file it produces is the report itself under output/reports/.

It is deliberately COLUMN-TOLERANT: every table is built from the columns that
exist, and a missing column is reported as missing rather than raising. The
point is to see the state, including incomplete states.

SECTIONS
  0  Inventory        every SQ2 artefact: path, exists, mtime, SHA-256 (short), rows
  1  Constants        the analysis constants as imported from 10_SQ2_threshold
  2  H3 per outcome   Stages 1–5 from threshold_h3_summary.csv, one block per outcome
  3  LR profile       per outcome: candidates, accepted, components, full-support flag
                      (primary nonpar=1 AND kernel diagnostic, if both are present)
  4  Robustness       verdict matrix variant × outcome, and which cells changed
  5  H2               year-change table
  6  Doc-vs-code      phrases in the two scripts that no longer match the code
  7  Open items       the running list from the author/Claude discussion (static)

USAGE
  python src/10c_SQ2_status_report.py                # report to stdout + file
  python src/10c_SQ2_status_report.py --no-file      # stdout only

No CLI knob changes an analysis. There is nothing here a test could flip.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import sys
import datetime as dt
from typing import Any, Optional

import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_DIR = os.path.join(BASE_DIR, "src")
sys.path.append(SRC_DIR)
sys.path.append(BASE_DIR)

import core_io  # noqa: E402  (load_sibling for the digit-prefixed stage)
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR or
# FIA_UNIVERSE is set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass or universe tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()

REPORT_PATH = os.path.join(BASE_DIR, "output", "reports", "sq2_status_report.md")
OUTCOMES = ("CER", "CDI", "DII")

# core_io.load_sibling(filename, alias) takes the FILE NAME (with .py) and an
# alias; it is called that way by every other stage in src/. The alias is
# private to this reporter so it cannot collide with 10b's own load.
THRESHOLD_MODULE = "10_SQ2_threshold.py"
THRESHOLD_ALIAS = "_sq2_threshold_for_status_report"

# ----------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------
_lines: list[str] = []


def emit(s: str = "") -> None:
    _lines.append(s)


def h(title: str, level: int = 2) -> None:
    emit()
    emit("#" * level + " " + title)
    emit()


def sha_short(path: str, n: int = 12) -> str:
    hsh = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            hsh.update(chunk)
    return hsh.hexdigest()[:n]


def mtime(path: str) -> str:
    return dt.datetime.fromtimestamp(os.path.getmtime(path)).strftime("%Y-%m-%d %H:%M")


def read_any(path: str) -> Optional[pd.DataFrame]:
    if not os.path.exists(path):
        return None
    if path.endswith(".parquet"):
        return pd.read_parquet(path)
    if path.endswith(".csv"):
        return pd.read_csv(path, float_precision="round_trip", dtype={"fips11": str})
    return None


def fmt(v: Any, nd: int = 4) -> str:
    if v is None:
        return "—"
    if isinstance(v, (float, np.floating)):
        if not np.isfinite(v):
            return "NaN"
        return f"{v:.{nd}g}" if abs(v) < 1e-3 or abs(v) >= 1e5 else f"{v:.{nd}f}"
    return str(v)


def col(row: pd.Series, name: str, nd: int = 4) -> str:
    return fmt(row[name], nd) if name in row.index else "MISSING"


def md_table(df: pd.DataFrame, max_rows: int = 60) -> None:
    if df is None or df.empty:
        emit("_(empty)_")
        return
    d = df.head(max_rows)
    emit("| " + " | ".join(str(c) for c in d.columns) + " |")
    emit("|" + "---|" * len(d.columns))
    for _, r in d.iterrows():
        emit("| " + " | ".join(fmt(v) for v in r.values) + " |")
    if len(df) > max_rows:
        emit(f"_({len(df) - max_rows} more rows)_")


# WHICH CELL THE PER-OUTCOME SECTIONS REPORT ON (2026-08-21).
# Sections 3+ print one row per outcome and need one cell each. They report the
# FIAR BIVARIATE cell -- the same one 13_figures draws -- so that the status
# report and the figures describe the same fit. It is named here instead of being
# inherited from whichever cell 10 was willing to write.
STATUS_CELL: tuple[str, str] = ("FIAR", "bivariate")


def _cells_for(outcome: str) -> list[tuple[str, str]]:
    """The (candidate, specification) pairs 10 estimates for one outcome.

    Kept as a plain literal rather than read from the summary: this function
    builds the EXPECTED inventory, and an inventory derived from the artefact it
    is checking cannot report that artefact as incomplete.
    """
    return [(c, sp) for c in ("FIAR", "poverty")
            for sp in ("bivariate", "censoring_controls")]


# ----------------------------------------------------------------------------
# 0  inventory
# ----------------------------------------------------------------------------
def artefact_list(tr) -> list[tuple[str, str]]:
    # tr.PROCESSED_DATA_DIR is RELATIVE ("data/processed/"), so it is anchored on
    # BASE_DIR here; os.path.join leaves an absolute value untouched, so this is
    # correct either way and makes the report independent of the caller's cwd.
    proc = os.path.join(BASE_DIR,
                        getattr(tr, "PROCESSED_DATA_DIR", os.path.join("data", "processed")))
    sq2 = os.path.join(RUN_ROOT, "output", "tables", "sq2", "primary")
    rob = os.path.join(RUN_ROOT, "output", "tables", "sq2", "robustness")
    diag = os.path.join(RUN_ROOT, "output", "tables", "sq2", "diagnostics", "eta_bandwidth")
    items = [
        ("H3 summary", os.path.join(sq2, "threshold_h3_summary.csv")),
        ("H3 HBS", os.path.join(sq2, "threshold_h3_hbs.csv")),
        ("robustness", os.path.join(rob, "threshold_h3_robustness.csv")),
        ("H2 year change", os.path.join(rob, "threshold_h2_year_change.csv")),
        # name reconciled 2026-08-20: 10 writes THRESHOLD_H3_MANIFEST_FILENAME =
        # "threshold_h3_manifest.json"; there is no sq2_threshold_manifest.json.
        ("10 manifest", os.path.join(sq2, "threshold_h3_manifest.json")),
        ("10b manifest", os.path.join(rob, "sq2_robustness_manifest.json")),
    ]
    # INTERMEDIATES ARE PER CELL, NOT PER OUTCOME (2026-08-21). 10 writes one set
    # for each of its twelve cells, stemmed {outcome}_{candidate}_{specification}.
    # A status report that listed three sets would report "present" while nine
    # were missing, so it enumerates every stem the summary declares. Sections
    # below key on the FIGURE cell -- FIAR/bivariate -- which is named in
    # STATUS_CELL rather than assumed; this file only reports, so the choice
    # changes no artefact.
    for o in OUTCOMES:
        for cand, spec in _cells_for(o):
            st = f"{o}_{cand}_{spec}"
            tag = f"{o}" if (cand, spec) == STATUS_CELL else st
            items += [
                (f"panel {tag}", os.path.join(proc, f"threshold_h3_panel_{st}.parquet")),
                (f"LR profile {tag}", os.path.join(proc, f"threshold_h3_lr_profile_{st}.parquet")),
                (f"resid diag {tag}", os.path.join(proc, f"threshold_h3_residual_diagnostics_{st}.parquet")),
                (f"regime VIF {tag}", os.path.join(proc, f"threshold_h3_regime_vif_{st}.csv")),
            ]
        items += [
            (f"eta bandwidth {o}", os.path.join(diag, f"sq2_eta_bandwidth_{o}.csv")),
            (f"eta support {o}", os.path.join(diag, f"sq2_eta_bandwidth_support_{o}.csv")),
            (f"eta leave-top-k {o}", os.path.join(diag, f"sq2_eta_leave_topk_{o}.csv")),
        ]
    items += [
        ("M1 r1 exactness", os.path.join(diag, "sq2_eta_r1_exactness.csv")),
        ("CER regeocode check", os.path.join(diag, "cer_top10_regeocode_check.csv")),
    ]
    return items


def section_inventory(tr) -> dict[str, str]:
    h("0. Artefact inventory")
    found: dict[str, str] = {}
    rows = []
    for label, path in artefact_list(tr):
        rel = os.path.relpath(path, BASE_DIR)
        if os.path.exists(path):
            n = ""
            try:
                d = read_any(path)
                n = str(len(d)) if d is not None else ""
            except Exception as e:  # report, never raise
                n = f"unreadable: {type(e).__name__}"
            rows.append((label, rel, "yes", mtime(path), sha_short(path), n))
            found[label] = path
        else:
            rows.append((label, rel, "NO", "", "", ""))
    md_table(pd.DataFrame(rows, columns=["artefact", "path", "exists", "mtime", "sha256", "rows"]),
             max_rows=200)
    return found


# ----------------------------------------------------------------------------
# 1  constants
# ----------------------------------------------------------------------------
CONSTANT_NAMES = [
    "BASELINE_YEAR", "OUTCOME_YEARS", "MIN_REGIME_FRAC", "ADMISSIBILITY_RULE", "GRID_MAX_POINTS",
    "EXISTENCE_GRID_MAX_POINTS", "H3_ALPHA", "LR_CONF_LEVEL", "LR_CRITICAL_VALUE",
    "ETA_NONPAR_PRIMARY", "ETA_NONPAR_DIAGNOSTIC", "ETA_KERNEL_MIN_IN_BANDWIDTH",
    "MIN_POLICIES_BOTH_YEARS", "REGEOCODE_CER_THRESHOLD", "REGEOCODE_OFFSET_RATIO",
    "WEAK_ID_MIN_REGIME_TRACTS", "WEAK_ID_FLAT_SSE_FRAC", "MODEL_SPECIFICATION",
    "DEPENDENCE_ASSUMPTION", "SLOPE_HYPOTHESIS", "CONTROL_COLS", "FIAR_DEFINITION_COLS",
    "FINAL_N_BOOT", "SMOKE_N_BOOT", "RANDOM_SEED",
]


def section_constants(tr) -> None:
    h("1. Analysis constants (as imported)")
    rows = [(n, repr(getattr(tr, n)) if hasattr(tr, n) else "MISSING") for n in CONSTANT_NAMES]
    md_table(pd.DataFrame(rows, columns=["constant", "value"]), max_rows=100)
    crit = -2.0 * np.log(1.0 - np.sqrt(getattr(tr, "LR_CONF_LEVEL", 0.95)))
    emit(f"- check: −2·ln(1−√LR_CONF_LEVEL) = {crit:.6f}; LR_CRITICAL_VALUE = "
         f"{getattr(tr, 'LR_CRITICAL_VALUE', float('nan')):.6f} "
         f"({'agree' if abs(crit - getattr(tr, 'LR_CRITICAL_VALUE', np.nan)) < 1e-9 else 'DISAGREE'})")


# ----------------------------------------------------------------------------
# 2  H3 per outcome
# ----------------------------------------------------------------------------
# NOTE ON NAMES (2026-08-20). The lookups below are reconciled against the
# columns build_h3_summary() actually writes. Where this reporter's first draft
# used a different name for a quantity that IS exported, the LOOKUP was renamed
# here — never the artefact:
#     verdict                    -> outcome_h3_verdict
#     bootstrap_draws_requested  -> existence_bootstrap_draws
#     mode                       -> run_mode
# Five quantities are computed inside 10_SQ2_threshold but are NOT written to
# threshold_h3_summary.csv, so they stay in the list and print as MISSING:
# existence_supLM (results dict, l.3146), and the four weak-ID sub-flags
# weak_identification_hard / threshold_at_grid_boundary / objective_profile_flat
# / insufficient_common_support (l.2597-2618). All five ARE exported by 10b into
# threshold_h3_robustness.csv, which is why section 4 can show them and this one
# cannot. MISSING here is a true statement about the primary artefact.
STAGE_COLS = {
    "Stage 1 existence": ["existence_supLM", "existence_p_raw", "existence_p_holm",
                          "threshold_supported"],
    "Stage 2a location": ["tau_hat", "n_tracts", "n_counties", "n_full_exit_retained"],
    "Stage 2b LR set (primary)": ["tau_ci_method", "eta_hat_sq", "tau_ci_ok",
                                  "tau_ci_failure_reason", "tau_ci_low", "tau_ci_high",
                                  "tau_ci_n_candidates", "tau_ci_n_accepted",
                                  "tau_ci_n_components", "tau_ci_disconnected",
                                  "tau_ci_covers_full_support"],
    "Stage 3 regimes": ["alpha_below", "beta_below", "alpha_above", "beta_above"],
    "Stage 4A slope test": ["delta_beta", "delta_beta_se", "delta_beta_z",
                            "slope_p_one_sided", "slope_p_one_sided_holm",
                            "slope_increase_supported"],
    "Stage 4B descriptive": ["fitted_below_at_tau", "fitted_above_at_tau",
                             "estimated_level_discontinuity"],
    "Weak-ID": ["weak_identification_flag", "weak_identification_hard",
                "threshold_at_grid_boundary", "objective_profile_flat",
                "insufficient_common_support", "weak_identification_reason"],
    "Stage 5 verdict": ["outcome_h3_verdict", "sample_definition", "realised_estimand",
                        "existence_bootstrap_draws", "seed", "run_mode"],
}


def section_h3(found: dict[str, str]) -> Optional[pd.DataFrame]:
    h("2. H3 primary — per outcome, by stage")
    path = found.get("H3 summary")
    if not path:
        emit("_threshold_h3_summary.csv not found_")
        return None
    df = read_any(path)
    missing_all = sorted({c for cols in STAGE_COLS.values() for c in cols} - set(df.columns))
    if missing_all:
        emit(f"- columns absent from the summary (reported as MISSING below): {missing_all}")
    key = "outcome" if "outcome" in df.columns else df.columns[0]
    for _, row in df.iterrows():
        h(f"{row[key]}", 3)
        for stage, cols in STAGE_COLS.items():
            emit(f"**{stage}**")
            emit("")
            for c in cols:
                emit(f"- {c}: {col(row, c)}")
            emit("")
        # plain-language reading of the two confirmatory inputs
        try:
            ex = float(row.get("existence_p_raw", np.nan))
            sl = float(row.get("slope_p_one_sided", np.nan))
            bb = float(row.get("beta_below", np.nan))
            ba = float(row.get("beta_above", np.nan))
            emit(f"> reading: existence p(raw)={fmt(ex)}, slope p(raw, one-sided)={fmt(sl)}, "
                 f"β_below={fmt(bb)}, β_above={fmt(ba)}, Δβ={fmt(ba - bb)}; "
                 f"β_above>0: {ba > 0 if np.isfinite(ba) else 'n/a'}")
        except Exception:
            pass
    return df


# ----------------------------------------------------------------------------
# 3  LR profiles
# ----------------------------------------------------------------------------
# NOTE ON NAMES (2026-08-20). run_h3_analysis() writes exactly six columns into
# threshold_h3_lr_profile_{outcome}.parquet (l.3259-3268): gamma, sse,
# lr_homosk, lr_robust, accepted_robust, accepted_homosk. The kernel-diagnostic
# acceptance flags this reporter's first draft looked for (accepted_kernel,
# accepted_robust_kernel) are NOT exported per candidate: only the SCALAR count
# tau_ci_n_accepted_diagnostic_nonpar2 (l.3190) leaves the nonpar=2 pass. The
# lookups are kept so the table announces their absence rather than hiding it,
# and the `extra` sweep below catches any accepted_* column added later.
def components(mask: np.ndarray) -> int:
    m = np.asarray(mask, dtype=bool)
    if m.size == 0:
        return 0
    return int(np.sum(m[1:] & ~m[:-1]) + (1 if m[0] else 0))


def section_lr(found: dict[str, str]) -> None:
    h("3. LR profiles — acceptance structure")
    rows = []
    for o in OUTCOMES:
        p = found.get(f"LR profile {o}")   # STATUS_CELL, keyed bare
        if not p:
            rows.append((o, "no profile", "", "", "", "", ""))
            continue
        d = read_any(p)
        n = len(d)
        for label, c in (("primary", "accepted_robust"), ("homosk", "accepted_homosk"),
                         ("kernel", "accepted_kernel"), ("kernel", "accepted_robust_kernel")):
            if c in d.columns:
                a = d[c].to_numpy(dtype=bool)
                rows.append((o, label, n, int(a.sum()), f"{a.mean():.3f}", components(a),
                             "FULL SUPPORT" if a.all() else ""))
            else:
                rows.append((o, f"{label} ({c})", n, "MISSING", "", "", "not exported"))
        extra = [c for c in d.columns if c.startswith("accepted") and c not in
                 ("accepted_robust", "accepted_homosk", "accepted_kernel", "accepted_robust_kernel")]
        if extra:
            rows.append((o, f"other accepted_* columns: {extra}", "", "", "", "", ""))
    md_table(pd.DataFrame(rows, columns=["outcome", "set", "candidates", "accepted",
                                         "accepted_frac", "components", "flag"]))
    emit("- Reading rule: the authoritative object is the per-candidate flag; outer bounds "
         "are not an interval when components > 1; FULL SUPPORT means the criterion did not "
         "localise the threshold.")


# ----------------------------------------------------------------------------
# 4  robustness
# ----------------------------------------------------------------------------
def section_robustness(found: dict[str, str], primary: Optional[pd.DataFrame]) -> None:
    h("4. Robustness battery — verdict matrix")
    p = found.get("robustness")
    if not p:
        emit("_threshold_h3_robustness.csv not found_")
        return
    d = read_any(p)
    vcol = "variant" if "variant" in d.columns else None
    ocol = "reported_outcome" if "reported_outcome" in d.columns else ("outcome" if "outcome" in d.columns else None)
    if not (vcol and ocol and "verdict" in d.columns):
        emit(f"- cannot build matrix; columns present: {list(d.columns)[:40]} ...")
        return
    mat = d.pivot_table(index=vcol, columns=ocol, values="verdict", aggfunc="first")
    md_table(mat.reset_index())
    if "verdict_changed_vs_primary" in d.columns:
        ch = d[d["verdict_changed_vs_primary"].astype(str).str.lower().isin(("true", "1"))]
        emit("")
        emit(f"- cells whose verdict differs from primary: {len(ch)}")
        if len(ch):
            md_table(ch[[vcol, ocol, "verdict"]])
    # tau_hat by variant
    if "tau_hat" in d.columns:
        emit("")
        emit("**τ̂ by variant**")
        emit("")
        md_table(d.pivot_table(index=vcol, columns=ocol, values="tau_hat", aggfunc="first").reset_index())
    if "delta_beta" in d.columns:
        emit("")
        emit("**Δβ by variant**")
        emit("")
        md_table(d.pivot_table(index=vcol, columns=ocol, values="delta_beta", aggfunc="first").reset_index())
    variants_present = sorted(d[vcol].unique())
    emit("")
    emit(f"- variants present: {variants_present}")
    emit("- variants discussed but NOT present (as of 2026-08-24): penetration floor, "
         "CER leave-top-k with free τ̂, controlled estimand (open).")
    emit("- the HLS bootstrap set IS present since Part C (2026-08-23): "
         "output/tables/sq2/primary/threshold_h3_hls_set.csv and threshold_h3_hls_grid.csv.")


# ----------------------------------------------------------------------------
# 5  H2
# ----------------------------------------------------------------------------
def section_h2(found: dict[str, str]) -> None:
    h("5. H2 — policy-weighted 2023→2024 change")
    p = found.get("H2 year change")
    if not p:
        emit("_threshold_h2_year_change.csv not found_")
        return
    d = read_any(p)
    keep = [c for c in ("outcome", "role", "n_tracts", "n_counties", "mean_change_pp",
                        "ci_low_pp", "ci_high_pp", "p_two_raw", "p_one_adverse", "p_holm",
                        "verdict", "weighting", "bootstrap_draws", "run_mode") if c in d.columns]
    md_table(d[keep])


# ----------------------------------------------------------------------------
# 6  doc-vs-code drift
# ----------------------------------------------------------------------------
# (pattern, file, why it is stale). Patterns are regexes searched line by line.
DRIFT_CHECKS: list[tuple[str, str, str]] = [
    (r"re-searches tau in every county bootstrap draw", "10b_SQ2_robustness.py",
     "the pairs/county bootstrap for the slope test was retired; Stage 4A is HC0 at tau_hat"),
    (r"exploratory mirror", "10b_SQ2_robustness.py",
     "no downward mirror test exists any more (10 header: 'no downward mirror')"),
    (r"income-tercile interaction|external-percentile", "10_SQ2_threshold.py",
     "listed as living in 10b, but 10b's variant list has neither"),
    (r"statement about THIS data at THIS q scale", "10_SQ2_threshold.py",
     "M1 (2026-08-20): the nonpar=2 degeneracy is algebraic in the bivariate model "
     "(r1 is an exact quadratic in q), not a property of the data"),
    (r"excluded\s*\"?\s*$|safeguarded' sample", "10_SQ2_threshold.py",
     "regeocode_flag is computed and printed but filters nothing in this script "
     "(regeocode check 2026-08-20)"),
    (r"Holm", "10_SQ2_threshold.py",
     "author decision 2026-08-20 (D-A): three individual tests, no Holm family. EXECUTED -- "
     "the *_holm columns are gone and both stages conclude on raw p. holm_correction() "
     "itself was DELETED 2026-09-16 (CL-1 B1, decision 6b), so a surviving mention is "
     "prose to revisit, not a pending code change"),
    (r"Holm", "10b_SQ2_robustness.py",
     "same decision applies to H2"),
    (r"Section 9 guardrail", "10_SQ2_threshold.py",
     "verify the referenced section still exists in docs/ (CER floor rationale)"),
]


def section_drift() -> None:
    h("6. Documentation vs code — phrases to revisit")
    rows = []
    for pattern, fname, why in DRIFT_CHECKS:
        path = os.path.join(SRC_DIR, fname)
        if not os.path.exists(path):
            rows.append((fname, pattern, "file missing", why))
            continue
        hits = []
        with open(path, encoding="utf-8") as f:
            for i, line in enumerate(f, 1):
                if re.search(pattern, line):
                    hits.append(i)
        rows.append((fname, pattern, ", ".join(map(str, hits[:12])) + (" …" if len(hits) > 12 else "")
                     if hits else "none", why))
    md_table(pd.DataFrame(rows, columns=["file", "pattern", "lines", "why"]), max_rows=100)
    emit("- A hit is a place to READ, not an error by itself.")


# ----------------------------------------------------------------------------
# 7  open items (static list, maintained by hand)
# ----------------------------------------------------------------------------
OPEN_ITEMS = [
    ("Stage 4A", "RESOLVED by D-C (2026-08-20): Stage 4A is an INTERSECTION-UNION test and the code "
                 "tests BOTH conditions -- β_above > 0 and Δβ > 0. assign_h3_verdict() takes "
                 "beta_above_supported and slope_increase_supported; both must hold for H3 supported."),
    ("Multiplicity", "DECIDED 2026-08-20 (D-A) and EXECUTED: no Holm; three individual tests with "
                     "individual conclusions. The existence_p_holm / slope_p_one_sided_holm / "
                     "*_family_size columns were removed in 10 and 10b; nothing is pending. "
                     "holm_correction() was deleted 2026-09-16 (CL-1 B1, decision 6b)."),
    ("Stage 2b", "DECIDED AND DELIVERED: the Hidalgo–Lee–Seo (2019) grid bootstrap replaces the "
                 "Hansen LR set as primary; CLSE γ̃ as kink diagnostic. The CV bandwidth "
                 "(Härdle & Linton 1994, eq. 40) was WITHDRAWN 2026-08-21 for the rule of thumb "
                 "a = 2.344 s_q n^(-1/5), c = 1 (cv_bandwidth is retained-superseded). Briefs A–E "
                 "complete at 714112f. tau_ci_* remain as the Hansen comparison layer (2026-08-24)."),
    ("Second threshold", "DELIVERED 2026-08-24 as a LABELLED EXTENSION that enters no verdict: "
                         "production Stage-1 test on q > τ̂ for the three thesis primaries, in "
                         "output/tables/sq2/primary/threshold_h3_second_threshold.csv. None rejects at 5 %."),
    ("Δβ over accepted set", "DELIVERED 2026-08-24: the production model refitted at every γ the HLS "
                         "set accepts (158,357 rows), in threshold_h3_slopes_over_set.parquet with the "
                         "per-cell envelope in threshold_h3_slopes_summary.csv. The two shares there are "
                         "DESCRIPTIVE SENSITIVITY, not inference, and no verdict is recomputed."),
    ("CER", "DECIDED: no policy floor, definition unchanged; re-geocoding excluded for the top-10; "
            "GFIP (deductible code H) check pending; report leave-top-k sensitivity; "
            "10b variant with free τ̂ excluding top-k proposed."),
    ("DII", "LR set covers full support at every bandwidth (M2): no confidence set to report. "
            "SUPERSEDED IN PART BY D-B (2026-08-20): on the wider regime-floor grid DII no "
            "longer covers full support -- Stage 2b now FAILS outright with "
            "quadratic nuisance-scale estimate invalid (g2 <= 0), the M1 degeneracy, so "
            "tau_ci_* are NaN/False. Still no confidence set to report, now for a "
            "different and REPORTED reason; it changes no verdict because Stage 2b "
            "decides nothing. Open: whether the HLS bootstrap (Stage 2b item above) "
            "resolves it."),
    ("Selection into q", "DECIDED: 10b penetration-floor variant (policies 2023 / B25003 ≥ 10 %, 25 %)."),
    ("Controls", "Open: controlled variant as separate estimand in appendix (homeownership_rate, sfha_share)."),
    ("Spatial dependence", "DECIDED: limitation; keep Moran diagnostic reported."),
    ("Endogeneity", "q is the 2023 FIAR, predetermined relative to 2023→2024 outcomes; mean reversion "
                    "named as alternative explanation."),
    ("Parked", "poverty share as threshold variable for CER/CDI/DII (author idea, belongs to SQ3 equity line)."),
]


def section_open() -> None:
    h("7. Open items and decisions (hand-maintained, last reconciled 2026-08-24)")
    md_table(pd.DataFrame(OPEN_ITEMS, columns=["topic", "status"]), max_rows=100)


# ----------------------------------------------------------------------------
def _stdout_utf8() -> None:
    """The report is full of τ̂, Δβ, −, √ and —; a Windows console defaults to
    cp1252 and raises UnicodeEncodeError on print(). Reconfiguring stdout is a
    presentation fix only: the report file was always written as UTF-8. Guarded
    because a redirected stream may not support reconfigure()."""
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


def main(write_file: bool = True) -> int:
    _lines.clear()
    _stdout_utf8()
    tr = core_io.load_sibling(THRESHOLD_MODULE, THRESHOLD_ALIAS)
    emit(f"# SQ2 status report — {dt.datetime.now():%Y-%m-%d %H:%M}")
    emit()
    try:
        git = core_io.git_state(BASE_DIR) if hasattr(core_io, "git_state") else {}
        emit(f"- git: {git}")
    except Exception as e:
        emit(f"- git: unavailable ({type(e).__name__})")
    found = section_inventory(tr)
    section_constants(tr)
    primary = section_h3(found)
    section_lr(found)
    section_robustness(found, primary)
    section_h2(found)
    section_drift()
    section_open()
    text = "\n".join(_lines)
    print(text)
    if write_file:
        os.makedirs(os.path.dirname(REPORT_PATH), exist_ok=True)
        with open(REPORT_PATH, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"\n[written] {os.path.relpath(REPORT_PATH, BASE_DIR)}")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-file", action="store_true", help="print only, write no report file")
    a = ap.parse_args()
    sys.exit(main(write_file=not a.no_file))
