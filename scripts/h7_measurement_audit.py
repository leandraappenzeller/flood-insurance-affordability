"""
SUMMARY: DIAGNOSTIC-ONLY measurement audit of H7a/H7b (11_SQ3_equity.py).
Was: Reproduces the current H7 quantities from the production helpers, proves
     the tract-median rule algebraically, decomposes the national gap into
     under- and over-classification, runs synthetic unit tests against the
     production interpolator, rebuilds the whole thing on a burden grid
     b in {0.5, 1, 2, 3, 4, 5}% under two ACS income universes (B19001 all
     households, B25118 owner-occupied), and bounds the within-bracket
     interpolation assumption.
Warum: The H7 research question is being reconsidered. Before any redesign the
     author needs to know (a) whether the current implementation is correct and
     (b) why the household-weighted and tract-median national shares came out
     nearly equal - genuine agreement, or cancellation.
Ausnahme: DIAGNOSTIC ONLY. Reads production code and canonical outputs; writes
     ONLY under output/diagnostics/h7_measurement_audit/. No production file is
     imported for mutation, no canonical output is overwritten, no confirmatory
     test is run, no hypothesis is reformulated, no verdict of
     SUPPORTED/NOT SUPPORTED is produced.
Buchhaltung: Agent run; provisional. Re-run by the author before citing.

INEQUALITY CONVENTION, fixed once and used everywhere below:
    household implied to exceed level b   <=>  Premium_t / Income_h  >  b
                                          <=>  Income_h  <  Y*_t(b) = Premium_t/b
    tract called burdened by the median rule
                                          <=>  Premium_t / Median_t  >  b
                                          <=>  Median_t  <  Y*_t(b)
Both are STRICT, so a household (or a median) exactly at Y* is NOT counted.
The two are equivalent because Premium_t > 0, Income > 0 and b > 0.
"""

from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE_DIR, "src"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import core_io                                             # noqa: E402
import core_stats                                          # noqa: E402
import core_geo                                            # noqa: E402

# Production module, imported READ-ONLY for its helpers and constants.
_EQ = core_io.load_sibling("11_SQ3_equity.py", "_sq3_equity_h7audit")

OUT_DIR = os.path.join(BASE_DIR, "output", "diagnostics", "h7_measurement_audit")
FIG_DIR = os.path.join(OUT_DIR, "figures")
INPUT_DIR = os.path.join(BASE_DIR, "output", "diagnostics", "h7_measurement")
B25118_CACHE = os.path.join(INPUT_DIR, "input_b25118_2024.parquet")

YEAR = 2024
BURDEN_GRID = (0.005, 0.01, 0.02, 0.03, 0.04, 0.05)

# B19001 edges: EXACTLY the production constants (11_SQ3_equity.B19001_EDGE_*).
B19001_LO = np.array(_EQ.B19001_EDGE_LO, dtype=float)
B19001_HI = np.array(_EQ.B19001_EDGE_HI, dtype=float)
B19001_COLS = list(core_stats.B19001_COLS)

# B25118 owner-occupied categories. The top category is open ($150,000 or more);
# TOP_EDGE is an ASSUMPTION, set to the same $300,000 production assumes for
# B19001's open top so the two universes share one open-bracket convention. Its
# influence is quantified in 06_interpolation_bounds.csv, not assumed away.
B25118_TOP_EDGE = 300_000.0
B25118_COLS = ["own_lt5k", "own_5k_10k", "own_10k_15k", "own_15k_20k",
               "own_20k_25k", "own_25k_35k", "own_35k_50k", "own_50k_75k",
               "own_75k_100k", "own_100k_150k", "own_150k_plus"]
B25118_LO = np.array([0, 5_000, 10_000, 15_000, 20_000, 25_000, 35_000,
                      50_000, 75_000, 100_000, 150_000], dtype=float)
B25118_HI = np.array([5_000, 10_000, 15_000, 20_000, 25_000, 35_000, 50_000,
                      75_000, 100_000, 150_000, B25118_TOP_EDGE], dtype=float)

TOL = 1e-12
STAMP = "DIAGNOSTIC - NOT FOR THESIS REPORTING"

_checks: list[dict] = []


def check(section: str, name: str, passed: bool, detail: str = "") -> bool:
    _checks.append({"section": section, "check": name,
                    "result": "PASS" if passed else "FAIL", "detail": detail})
    print(f"    [{'PASS' if passed else 'FAIL'}] {name}"
          + (f" - {detail}" if detail else ""))
    return passed


# ---------------------------------------------------------------------------
# Core measurement primitives (audit re-implementation, deliberately separate
# from production so agreement with production is evidence and not tautology)
# ---------------------------------------------------------------------------

def mass_below(counts: np.ndarray, lo: np.ndarray, hi: np.ndarray,
               y: np.ndarray) -> np.ndarray:
    """Mass strictly below *y* under linear (uniform) within-bracket spread."""
    frac = np.clip((y[:, None] - lo[None, :]) / (hi - lo)[None, :], 0.0, 1.0)
    return (counts * frac).sum(axis=1)


def mass_below_bounds(counts: np.ndarray, lo: np.ndarray, hi: np.ndarray,
                      y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(lower, upper) bound on the mass below *y*, no distributional assumption.

    lower: only brackets that end at or below y contribute (every household in
           the cutoff bracket sits ABOVE y).
    upper: every bracket that starts below y contributes in full (every
           household in the cutoff bracket sits BELOW y).
    """
    lower = (counts * (hi[None, :] <= y[:, None])).sum(axis=1)
    upper = (counts * (lo[None, :] < y[:, None])).sum(axis=1)
    return lower, upper


def grouped_median(counts: np.ndarray, lo: np.ndarray,
                   hi: np.ndarray) -> np.ndarray:
    """Grouped-data median of each row - the same formula 07 uses for rescues."""
    tot = counts.sum(axis=1)
    target = tot / 2.0
    cum = np.cumsum(counts, axis=1)
    out = np.full(len(counts), np.nan)
    for i in range(len(counts)):
        if tot[i] <= 0:
            continue
        k = int(np.searchsorted(cum[i], target[i], side="left"))
        k = min(k, counts.shape[1] - 1)
        f = counts[i, k]
        if f <= 0:
            continue
        prev = cum[i, k - 1] if k > 0 else 0.0
        out[i] = lo[k] + ((target[i] - prev) / f) * (hi[k] - lo[k])
    return out


def decompose(h: np.ndarray, T: np.ndarray, N: np.ndarray) -> dict:
    """H, T, U, O and the derived rates, all weighted by N."""
    W = float(N.sum())
    H = float((N * h).sum() / W)
    Tb = float((N * T).sum() / W)
    U = float((N * h * (1.0 - T)).sum() / W)
    O = float((N * (1.0 - h) * T).sum() / W)
    return {"H": H, "T": Tb, "U": U, "O": O,
            "H_minus_T": H - Tb, "U_minus_O": U - O,
            "identity_abs_error": abs((H - Tb) - (U - O)),
            "D": U + O,
            "MR": U / H if H > 0 else float("nan"),
            "OR": O / Tb if Tb > 0 else float("nan"),
            "weight_total": W}


# ---------------------------------------------------------------------------
# STAGE 1 - reproduce the current H7 exactly
# ---------------------------------------------------------------------------

def stage1_reproduce(panel: pd.DataFrame) -> pd.DataFrame:
    print("\nSTAGE 1 - reproduction of the published H7 quantities")
    ref = _EQ.read_h7_reference()
    b = ref["reference_fiar"]
    counts = panel[B19001_COLS].to_numpy(float)
    hh = panel["hh_total"].to_numpy(float)
    pol = panel["n_policies"].to_numpy(float)

    rows = []
    published = pd.read_csv(os.path.join(
        BASE_DIR, "output", "tables", "sq3", "primary",
        f"03_h7a_confirmatory_{YEAR}.csv"))

    # (a) production helpers, called directly
    hbs_prod, cls_prod = _EQ._h7a_shares(panel, b, hh, "median_premium")
    # (b) independent audit arithmetic
    y = panel["median_premium"].to_numpy(float) / b
    h_t = mass_below(counts, B19001_LO, B19001_HI, y) / hh
    T_t = (panel["median_hh_income"].to_numpy(float) < y).astype(float)
    d = decompose(h_t, T_t, hh)

    pub = published.loc[published["row"] == "primary"].iloc[0]
    for label, audit, prod, pubval in (
            ("hbs / H(b_ref)", d["H"], hbs_prod, float(pub["hbs"])),
            ("tract_classification_share / T(b_ref)", d["T"], cls_prod,
             float(pub["tract_classification_share"])),
            ("delta", d["H"] - d["T"], hbs_prod - cls_prod, float(pub["delta"]))):
        rows.append({"quantity": label, "audit_recomputation": audit,
                     "production_helper": prod, "published_csv": pubval,
                     "abs_diff_audit_vs_published": abs(audit - pubval),
                     "abs_diff_helper_vs_published": abs(prod - pubval)})
        check("1 reproduction", f"published {label} reproduced",
              abs(audit - pubval) < 1e-9, f"|diff| = {abs(audit - pubval):.3e}")

    # Step-E row: mean premium x policy weights, same fixed reference
    hbs_e, cls_e = _EQ._h7a_shares(panel, b, pol, "mean_premium")
    pubE = published.loc[published["row"] == "Step-E mean-based"].iloc[0]
    rows.append({"quantity": "Step-E hbs", "audit_recomputation": np.nan,
                 "production_helper": hbs_e, "published_csv": float(pubE["hbs"]),
                 "abs_diff_audit_vs_published": np.nan,
                 "abs_diff_helper_vs_published": abs(hbs_e - float(pubE["hbs"]))})
    check("1 reproduction", "Step-E hbs reproduced",
          abs(hbs_e - float(pubE["hbs"])) < 1e-9)

    # H7b overlooked share, one cell, to pin the H7b machinery too
    h7b = pd.read_csv(os.path.join(
        BASE_DIR, "output", "tables", "sq3", "primary",
        f"03_h7b_overlooked_by_bin_cv_{YEAR}.csv"))
    overlooked = mass_below(counts, B19001_LO, B19001_HI, y) / hh
    at_or_below = panel["FIAR_median"].to_numpy(float) <= b
    check("1 reproduction", "H7b sample = tracts with FIAR_median <= b",
          int(at_or_below.sum()) > 0,
          f"n = {int(at_or_below.sum()):,} of {len(panel):,}")
    rows.append({"quantity": "H7b n_at_or_below_reference",
                 "audit_recomputation": float(at_or_below.sum()),
                 "production_helper": np.nan,
                 "published_csv": float(h7b["n_tracts"].sum()),
                 "abs_diff_audit_vs_published":
                     abs(float(at_or_below.sum()) - float(h7b["n_tracts"].sum())),
                 "abs_diff_helper_vs_published": np.nan})
    rows.append({"quantity": "H7b hh-weighted overlooked share, all cells",
                 "audit_recomputation":
                     float((overlooked[at_or_below] * hh[at_or_below]).sum()
                           / hh[at_or_below].sum()),
                 "production_helper": np.nan,
                 "published_csv":
                     float((h7b["overlooked_share_hh_weighted"]
                            * h7b["households"]).sum() / h7b["households"].sum()),
                 "abs_diff_audit_vs_published": np.nan,
                 "abs_diff_helper_vs_published": np.nan})
    return pd.DataFrame(rows), ref, d


# ---------------------------------------------------------------------------
# STAGE 2 - synthetic unit tests against the PRODUCTION interpolator
# ---------------------------------------------------------------------------

def stage2_synthetic() -> pd.DataFrame:
    print("\nSTAGE 2 - synthetic unit tests (production bracket_mass_below)")
    K = len(B19001_COLS)

    def tract(**kw) -> np.ndarray:
        v = np.zeros(K)
        for col, n in kw.items():
            v[B19001_COLS.index(col)] = n
        return v

    cases = []

    def add(case, desc, counts, y_star, exp_mass, exp_T, median_income,
            note=""):
        counts = np.asarray(counts, float)[None, :]
        got = float(_EQ.bracket_mass_below(counts, np.array([y_star])) [0])
        tot = counts.sum()
        h = got / tot if tot else np.nan
        T = float(median_income < y_star)
        U = h * (1 - T)
        O = (1 - h) * T
        ok_mass = abs(got - exp_mass) < 1e-9
        ok_T = (T == exp_T)
        cases.append({"case": case, "description": desc, "y_star": y_star,
                      "median_income": median_income,
                      "households": tot, "expected_mass_below": exp_mass,
                      "production_mass_below": got, "h_t": h,
                      "expected_T": exp_T, "T_t": T, "U_t": U, "O_t": O,
                      "mass_matches_hand_calculation": ok_mass,
                      "T_matches_expectation": ok_T,
                      "result": "PASS" if (ok_mass and ok_T) else "FAIL",
                      "note": note})
        check("2 synthetic", f"case {case}", ok_mass and ok_T, desc)

    # A - homogeneous tract: every household in one bracket, cutoff above it
    add("A", "homogeneous: 100 hh all in $50-60k, Y* = $70,000",
        tract(hh_50k_60k=100), 70_000.0, 100.0, 1.0, 55_000.0,
        "median inside the single bracket; both rules call the tract burdened, U=O=0")
    add("A2", "homogeneous: 100 hh all in $50-60k, Y* = $30,000",
        tract(hh_50k_60k=100), 30_000.0, 0.0, 0.0, 55_000.0,
        "neither rule calls it burdened, U=O=0")

    # B - median NOT burdened but a low-income tail is
    add("B", "80 hh at $100-125k + 20 hh under $10k, Y* = $10,000",
        tract(hh_100k_125k=80, hh_lt10k=20), 10_000.0, 20.0, 0.0, 112_500.0,
        "tract not called burdened, U = 0.20, O = 0")

    # C - median burdened but a high-income tail is not
    add("C", "70 hh under $10k + 30 hh at $150-200k, Y* = $10,000",
        tract(hh_lt10k=70, hh_150k_200k=30), 10_000.0, 70.0, 1.0, 5_000.0,
        "tract called burdened, O = 0.30, U = 0")

    # D - exact threshold equality
    add("D", "100 hh in $50-60k, Y* = $50,000 exactly (lower edge)",
        tract(hh_50k_60k=100), 50_000.0, 0.0, 0.0, 50_000.0,
        "strict inequality: income exactly at Y* is NOT below it; median == Y* "
        "is NOT called burdened")
    add("D2", "100 hh in $50-60k, Y* = $60,000 exactly (upper edge)",
        tract(hh_50k_60k=100), 60_000.0, 100.0, 1.0, 55_000.0,
        "whole bracket lies strictly below the upper edge")

    # E - threshold below the first bracket
    add("E", "100 hh in $10-15k, Y* = $0",
        tract(hh_10k_15k=100), 0.0, 0.0, 0.0, 12_500.0, "no mass below zero")
    add("E2", "50 hh under $10k, Y* = $2,500 (inside the FIRST bracket)",
        tract(hh_lt10k=50), 2_500.0, 12.5, 0.0, 5_000.0,
        "first bracket [0,10k): 2500/10000 = 25% of 50 = 12.5; the tract median ($5,000) sits ABOVE Y*, so the tract is not called burdened while 25% of it is implied burdened")

    # F - threshold inside a closed bracket, hand-interpolated
    add("F", "40 hh in $60-75k, Y* = $67,500 (bracket midpoint)",
        tract(hh_60k_75k=40), 67_500.0, 20.0, 0.0, 67_500.0,
        "(67500-60000)/(75000-60000) = 0.5 -> 20 of 40. Doubles as an EQUALITY test: median == Y* exactly, and the strict rule does NOT call the tract burdened")
    add("F2", "40 hh in $60-75k + 10 hh under $10k, Y* = $63,000",
        tract(hh_60k_75k=40, hh_lt10k=10), 63_000.0, 10 + 40 * 0.2, 0.0, 63_600.0,
        "(63000-60000)/15000 = 0.2 -> 8, plus the 10 fully-below households = 18; median $63,600 > Y*, so T = 0")

    # G - threshold inside the open top category
    add("G", "100 hh at $200k+, Y* = $250,000 (open top, assumed edge $300k)",
        tract(hh_200k_plus=100), 250_000.0, 50.0, 0.0, 250_000.0,
        "(250000-200000)/(300000-200000) = 0.5; depends entirely on the "
        "assumed $300,000 upper edge. Median == Y*, so T = 0 by the strict rule")
    add("G2", "100 hh at $200k+, Y* = $400,000 (above the assumed top edge)",
        tract(hh_200k_plus=100), 400_000.0, 100.0, 1.0, 250_000.0,
        "clipped at 1: every household counted")

    # H - zero-count brackets
    add("H", "0 hh in the cutoff bracket, 30 hh below it, Y* = $47,000",
        tract(hh_lt10k=30, hh_100k_125k=20), 47_000.0, 30.0, 0.0, 100_000.0,
        "empty cutoff bracket contributes nothing; no division by zero")

    # I - same median, very different dispersion (the research premise)
    add("I-homog", "100 hh in $50-60k (median ~$55k), Y* = $40,000",
        tract(hh_50k_60k=100), 40_000.0, 0.0, 0.0, 55_000.0,
        "homogeneous tract: nobody below Y*, tract not called burdened, U=0")
    add("I-unequal", "50 hh under $10k + 50 hh at $125-150k (median ~$55k by "
        "interpolation), Y* = $40,000",
        tract(hh_lt10k=50, hh_125k_150k=50), 40_000.0, 50.0, 0.0, 55_000.0,
        "SAME nominal median, U = 0.50: this is the premise of the redesigned "
        "H7 in one tract")
    return pd.DataFrame(cases)


# ---------------------------------------------------------------------------
# STAGE 3 - B19001 implementation checks
# ---------------------------------------------------------------------------

def stage3_b19001_checks(panel: pd.DataFrame, ref: dict) -> None:
    print("\nSTAGE 3 - B19001 implementation checks")
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "_acs_load_h7audit", os.path.join(BASE_DIR, "src", "04_acs_data_load.py"))
    acs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(acs)                       # constants only
    labels = list(acs.TABLE_DEFINITIONS["B19001"]["labels"])
    variables = list(acs.TABLE_DEFINITIONS["B19001"]["variables"])

    bracket_labels = labels[3:]                        # after name, total, moe
    bracket_vars = variables[3:]
    check("3 B19001", "16 bracket variables pulled", len(bracket_vars) == 16,
          f"{len(bracket_vars)} variables")
    expected_vars = [f"B19001_{i:03d}E" for i in range(2, 18)]
    check("3 B19001", "bracket variables are B19001_002E..B19001_017E in order",
          bracket_vars == expected_vars)
    check("3 B19001", "label order matches core_stats.B19001_COLS",
          bracket_labels == B19001_COLS,
          "no off-by-one between ACS variable order and the audit/production "
          "column order")
    check("3 B19001", "hh_total is B19001_001E", variables[1] == "B19001_001E")

    # edges
    check("3 B19001", "edges are contiguous and increasing",
          bool(np.all(B19001_LO[1:] == B19001_HI[:-1]) and np.all(B19001_HI > B19001_LO)))
    check("3 B19001", "edge vectors align with the 16 columns",
          len(B19001_LO) == len(B19001_COLS) == len(B19001_HI))
    mids = np.array([core_stats.B19001_MIDPOINTS[c] for c in B19001_COLS])
    check("3 B19001", "core_stats midpoints equal the edge midpoints",
          bool(np.allclose(mids, (B19001_LO + B19001_HI) / 2)),
          "including the open top bracket ($200k-$300k -> $250k)")

    counts = panel[B19001_COLS].to_numpy(float)
    hh = panel["hh_total"].to_numpy(float)
    check("3 B19001", "bracket counts sum to the published B19001 total",
          bool(np.abs(counts.sum(1) - hh).max() < 1e-9),
          f"max |diff| = {np.abs(counts.sum(1) - hh).max():.3e} over "
          f"{len(panel):,} tracts")
    check("3 B19001", "no tract has hh_total <= 0", bool((hh > 0).all()))

    # monotonicity of the interpolator
    grid = np.linspace(0, 320_000, 400)
    sample = counts[:200]
    m = np.array([_EQ.bracket_mass_below(sample, np.full(len(sample), g))
                  for g in grid])
    check("3 B19001", "interpolated mass is monotone non-decreasing in Y*",
          bool((np.diff(m, axis=0) >= -1e-9).all()))
    check("3 B19001", "mass at Y*=0 is 0 and at Y*>top edge is the total",
          bool(np.allclose(m[0], 0) and np.allclose(m[-1], sample.sum(1))))

    # units / scale
    b = ref["reference_fiar"]
    check("3 B19001", "reference is on the RATIO scale, not percent",
          0 < b < 1, f"b = {b:.8f} (= {b*100:.4f}%)")
    check("3 B19001", "grid levels are ratios (0.005..0.05), never 0.5..5",
          all(0 < g < 1 for g in BURDEN_GRID))
    y = panel["median_premium"].to_numpy(float) / b
    check("3 B19001", "Y* = premium/b is in plausible annual USD",
          bool(np.isfinite(y).all() and y.min() > 1_000),
          f"Y* range ${y.min():,.0f} - ${y.max():,.0f}; premium and income are "
          f"both annual dollars, so no 100x or /12 error")
    check("3 B19001", "FIAR_median == median_premium / median_hh_income",
          bool(np.allclose(panel["FIAR_median"].to_numpy(float),
                           panel["median_premium"].to_numpy(float)
                           / panel["median_hh_income"].to_numpy(float),
                           rtol=1e-10)),
          "so 1{FIAR>b} is exactly 1{median income < Y*}")
    T_ratio = panel["FIAR_median"].to_numpy(float) > b
    T_income = panel["median_hh_income"].to_numpy(float) < y
    check("3 B19001", "the two tract-rule forms agree on every tract",
          bool((T_ratio == T_income).all()),
          f"{int((T_ratio != T_income).sum())} disagreements")

    # premium basis actually used by the confirmatory row
    src = open(os.path.join(BASE_DIR, "src", "11_SQ3_equity.py"),
               encoding="utf-8").read()
    check("3 B19001", "confirmatory row uses median_premium (not mean)",
          '_row("primary", "confirmatory", hh_w,\n                     '
          '"median_premium"' in src.replace("\r\n", "\n"))
    # The H7 block still MENTIONS tau* in prose (it records that the reference
    # changed away from it). What matters is that no tau* VALUE is read or used,
    # so the check looks for identifiers, not for the word.
    h7_src = src[src.index("SECTION H7a"):src.index("SECTION H8")]
    code_lines = [ln for ln in h7_src.splitlines()
                  if ln.strip() and not ln.lstrip().startswith("#")]
    tau_code = [ln for ln in code_lines
                if "tau" in ln.lower() and '"""' not in ln
                and "threshold tau*" not in ln]
    check("3 B19001", "no SQ2 threshold tau* is READ or USED in the H7 block",
          not tau_code,
          "tau* appears only in prose that records the 2026-08-09 change of "
          "reference" if not tau_code else f"{len(tau_code)} code lines")
    check("3 B19001", "no income-tercile weight enters the national H7a weights",
          'hh_w = panel["hh_total"].to_numpy(float)' in src,
          "terciles appear only in the illustrative decomposition")
    check("3 B19001", "reference is read from the canonical SQ1 table at run time",
          ref["source"] == f"02_fiar_distribution_{YEAR}.csv",
          f"row year={ref['year']} weighting={ref['weighting']} "
          f"statistic={ref['statistic']}")


# ---------------------------------------------------------------------------
# STAGE 4 - B25118 join and validation
# ---------------------------------------------------------------------------

def stage4_b25118(panel: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    print("\nSTAGE 4 - B25118 validation and join audit")
    raw = pd.read_parquet(B25118_CACHE)
    meta = json.load(open(os.path.join(INPUT_DIR,
                                       "input_b25118_2024_metadata.json"),
                          encoding="utf-8"))
    print(f"    table   : {meta['table']} - {meta['title']}")
    print(f"    universe: {meta['universe']}")

    counts = raw[B25118_COLS].to_numpy(float)
    check("4 B25118", "owner category counts sum to the owner-occupied subtotal",
          bool(np.abs(counts.sum(1) - raw["owner_total"].to_numpy(float)).max() < 1e-9),
          f"max |diff| = "
          f"{np.abs(counts.sum(1) - raw['owner_total'].to_numpy(float)).max():.3e} "
          f"over {len(raw):,} ACS tracts")

    # direct join
    idx = raw.set_index("fips11")
    direct = panel["fips"].isin(idx.index)

    # vintage rescue for legacy tracts, mirroring 07's B19001 successor sum
    topo = core_geo.classify_vintage_topology(
        os.path.join(BASE_DIR, "data", "raw", "tab20_tract20_tract10_natl.txt"),
        os.path.join(BASE_DIR, "data", "raw",
                     core_geo.CT_RELATIONSHIP_FILENAME))
    # successors arrive comma-AND-SPACE separated ("01003011603, 01003011604");
    # strip, or every multi-successor lookup misses on the leading blank.
    succ = {r.legacy_fips11: [s.strip() for s in str(r.successors).split(",")
                              if s.strip()]
            for r in topo.itertuples() if r.is_exact_partition}

    rows, join_rows = [], []
    for fips, is_direct in zip(panel["fips"], direct):
        if is_direct:
            v = idx.loc[fips]
            rows.append([float(v[c]) for c in B25118_COLS]
                        + [float(v["owner_total"]), float(v["acs_total_occupied"])])
            join_rows.append({"fips11": fips, "join_route": "direct",
                              "n_successors": 1, "joined": True})
            continue
        parts = [s for s in succ.get(fips, []) if s in idx.index]
        if parts and len(parts) == len(succ.get(fips, [])):
            v = idx.loc[parts]
            rows.append([float(v[c].sum()) for c in B25118_COLS]
                        + [float(v["owner_total"].sum()),
                           float(v["acs_total_occupied"].sum())])
            join_rows.append({"fips11": fips,
                              "join_route": "vintage rescue: successor sum",
                              "n_successors": len(parts), "joined": True})
        else:
            rows.append([np.nan] * (len(B25118_COLS) + 2))
            join_rows.append({"fips11": fips, "join_route": "UNJOINED",
                              "n_successors": len(succ.get(fips, [])),
                              "joined": False})

    arr = pd.DataFrame(rows, columns=B25118_COLS + ["owner_total",
                                                    "acs_total_occupied"])
    out = pd.concat([panel.reset_index(drop=True), arr], axis=1)
    jdf = pd.DataFrame(join_rows)
    out["join_route"] = jdf["join_route"].to_numpy()

    n_direct = int((jdf["join_route"] == "direct").sum())
    n_resc = int(jdf["join_route"].str.startswith("vintage").sum())
    n_unj = int((~jdf["joined"]).sum())
    check("4 B25118", "every production tract receives a B25118 distribution",
          n_unj == 0, f"direct {n_direct:,}, rescued {n_resc:,}, unjoined {n_unj:,}")

    ct = out[out["fips"].str[:2] == "09"]
    check("4 B25118", "Connecticut joins on the harmonised 2024 geography",
          bool((ct["owner_total"].notna()).all()),
          f"{len(ct):,} CT tracts; "
          f"{int((ct['join_route'] != 'direct').sum())} via vintage rescue "
          f"(planning-region GEOIDs join directly)")

    # independent owner-occupied count from the project's own ACS pipeline
    acs = pd.read_parquet(
        os.path.join(BASE_DIR, "data", "processed", f"acs_analysis_{YEAR}.parquet"),
        columns=["fips11", "owner_occupied", "tenure_total"])
    cmp = out[["fips", "owner_total", "acs_total_occupied", "join_route"]].merge(
        acs, left_on="fips", right_on="fips11", how="left")
    both = cmp.dropna(subset=["owner_total", "owner_occupied"])
    d = both["owner_total"].to_numpy(float) - both["owner_occupied"].to_numpy(float)
    check("4 B25118", "B25118 owner subtotal equals B25003 owner-occupied "
                      "(project's independent count)",
          bool(np.abs(d).max() < 1e-9),
          f"n compared {len(both):,}; max |diff| {np.abs(d).max():.0f}; "
          f"tracts differing {int((np.abs(d) > 0).sum()):,}")

    # Counted on JOINED tracts only, so an unjoined NaN cannot masquerade as a
    # tract with no owner-occupied units.
    joined_mask = out["owner_total"].notna()
    zero_owner = int((joined_mask & (out["owner_total"] <= 0)).sum())
    check("4 B25118", "tracts with zero owner-occupied units are identified",
          True, f"{zero_owner:,} joined tracts have owner_total = 0 and drop "
                f"out of the B25118 grid")

    audit = pd.DataFrame([
        {"item": "production H7a panel tracts", "value": len(panel)},
        {"item": "B25118 ACS tracts retrieved", "value": len(raw)},
        {"item": "joined directly on fips11", "value": n_direct},
        {"item": "joined by vintage successor sum", "value": n_resc},
        {"item": "unjoined", "value": n_unj},
        {"item": "Connecticut tracts in panel", "value": int(len(ct))},
        {"item": "CT tracts joined", "value": int(ct["owner_total"].notna().sum())},
        {"item": "tracts with owner_total = 0 (dropped from B25118 grid)",
         "value": zero_owner},
        {"item": "B25118 grid analysis tracts",
         "value": int((joined_mask & (out["owner_total"] > 0)).sum())},
        {"item": "sample attrition vs production panel (tracts)",
         "value": len(panel) - int((joined_mask & (out["owner_total"] > 0)).sum())},
        {"item": "owner-occupied units represented",
         "value": float(out["owner_total"].fillna(0).sum())},
        {"item": "B19001 households represented",
         "value": float(out["hh_total"].sum())},
        {"item": "max |B25118 owner subtotal - B25003 owner_occupied|",
         "value": float(np.abs(d).max())},
        {"item": "B25118 table title", "value": meta["title"]},
        {"item": "B25118 universe", "value": meta["universe"]},
        {"item": "retrieved (UTC)", "value": meta["retrieved_utc"]},
    ])
    return out, audit


# ---------------------------------------------------------------------------
# STAGE 5-7 - the burden grid, both universes, plus bounds
# ---------------------------------------------------------------------------

def grid_for(df: pd.DataFrame, cols: list[str], lo: np.ndarray, hi: np.ndarray,
             weight_col: str, universe: str,
             median_col: str = "median_hh_income") -> pd.DataFrame:
    counts = df[cols].to_numpy(float)
    N = df[weight_col].to_numpy(float)
    prem = df["median_premium"].to_numpy(float)
    med_pub = df[median_col].to_numpy(float)
    med_int = grouped_median(counts, lo, hi)
    rows = []
    for b in BURDEN_GRID:
        y = prem / b
        h = mass_below(counts, lo, hi, y) / counts.sum(axis=1)
        for rule, med, rule_label in (
                ("published_median", med_pub,
                 f"tract median from {median_col} (production rule)"),
                ("interpolated_median", med_int,
                 "tract median interpolated from the SAME bracket table")):
            T = (med < y).astype(float)
            ok = np.isfinite(h) & np.isfinite(T) & (N > 0)
            d = decompose(h[ok], T[ok], N[ok])
            rows.append({
                "universe": universe, "burden_level": b,
                "burden_level_pct": b * 100, "tract_rule": rule,
                "tract_rule_detail": rule_label,
                "n_tracts": int(ok.sum()),
                "n_tracts_median_above_level": int(T[ok].sum()),
                "n_tracts_at_or_below_level": int((1 - T[ok]).sum()),
                "weight_total": d["weight_total"],
                "H": d["H"], "T": d["T"], "U": d["U"], "O": d["O"],
                "H_minus_T": d["H_minus_T"], "U_minus_O": d["U_minus_O"],
                "identity_abs_error": d["identity_abs_error"],
                "D": d["D"], "MR": d["MR"], "OR": d["OR"],
                "share_Ystar_in_open_top_bracket":
                    float(np.average((y[ok] > lo[-1]) & (y[ok] <= hi[-1]),
                                     weights=N[ok])),
            })
    return pd.DataFrame(rows)


def bounds_for(df: pd.DataFrame, cols: list[str], lo: np.ndarray,
               hi: np.ndarray, weight_col: str, universe: str) -> pd.DataFrame:
    counts = df[cols].to_numpy(float)
    N = df[weight_col].to_numpy(float)
    tot = counts.sum(axis=1)
    prem = df["median_premium"].to_numpy(float)
    med = df["median_hh_income"].to_numpy(float)
    rows = []
    for b in BURDEN_GRID:
        y = prem / b
        T = (med < y).astype(float)
        lower, upper = mass_below_bounds(counts, lo, hi, y)
        for name, mass in (("lower bound: cutoff bracket all ABOVE Y*", lower),
                           ("linear interpolation (production)",
                            mass_below(counts, lo, hi, y)),
                           ("upper bound: cutoff bracket all BELOW Y*", upper)):
            h = mass / tot
            ok = np.isfinite(h) & (N > 0)
            d = decompose(h[ok], T[ok], N[ok])
            rows.append({"universe": universe, "burden_level": b,
                         "burden_level_pct": b * 100, "assumption": name,
                         "H": d["H"], "T": d["T"], "U": d["U"], "O": d["O"],
                         "D": d["D"], "MR": d["MR"], "OR": d["OR"],
                         "identity_abs_error": d["identity_abs_error"]})
    return pd.DataFrame(rows)


def cancellation_table(df: pd.DataFrame, cols: list[str], lo: np.ndarray,
                       hi: np.ndarray, weight_col: str, universe: str,
                       ref_b: float) -> pd.DataFrame:
    """H, T, U, O side by side - overall and by income tercile / poverty."""
    counts = df[cols].to_numpy(float)
    N = df[weight_col].to_numpy(float)
    tot = counts.sum(axis=1)
    prem = df["median_premium"].to_numpy(float)
    med = df["median_hh_income"].to_numpy(float)
    rows = []
    levels = [("H7 reference (national 2024 policy-weighted median FIAR)", ref_b)]
    levels += [(f"grid b = {b*100:g}%", b) for b in BURDEN_GRID]
    for label, b in levels:
        y = prem / b
        h = mass_below(counts, lo, hi, y) / tot
        T = (med < y).astype(float)
        for group_name, mask in [("ALL TRACTS", np.ones(len(df), bool))] + [
                (f"income tercile: {g}", (df["income_group"] == g).to_numpy())
                for g in ("low", "medium", "high", "unknown")]:
            m = mask & np.isfinite(h) & (N > 0)
            if not m.any():
                continue
            d = decompose(h[m], T[m], N[m])
            rows.append({"universe": universe, "level_label": label,
                         "burden_level": b, "group": group_name,
                         "n_tracts": int(m.sum()),
                         "weight_total": d["weight_total"],
                         "implied_burden_share_H": d["H"],
                         "tract_rule_share_T": d["T"],
                         "overlooked_U": d["U"], "overclassified_O": d["O"],
                         "net_H_minus_T": d["H_minus_T"],
                         "U_minus_O": d["U_minus_O"],
                         "identity_abs_error": d["identity_abs_error"],
                         "total_disagreement_D": d["D"],
                         "miss_rate_MR": d["MR"],
                         "overclassification_rate_OR": d["OR"],
                         "cancellation_ratio_min(U,O)/max(U,O)":
                             (min(d["U"], d["O"]) / max(d["U"], d["O"])
                              if max(d["U"], d["O"]) > 0 else np.nan)})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# STAGE 8 - within-tract heterogeneity
# ---------------------------------------------------------------------------

def stage8_heterogeneity(df: pd.DataFrame) -> pd.DataFrame:
    print("\nSTAGE 8 - within-tract heterogeneity")
    b19 = df[B19001_COLS].to_numpy(float)
    b25 = df[B25118_COLS].to_numpy(float)
    cv19 = _EQ.bracket_cv(b19)
    ent19 = _EQ.bracket_entropy(b19)

    # B25118 CV needs its OWN midpoints: the categories are neither the same
    # width nor the same count as B19001, so porting the B19001 convention would
    # be a category error. Top category midpoint follows the assumed edge.
    mids25 = (B25118_LO + B25118_HI) / 2.0
    tot25 = b25.sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        mean25 = (b25 * mids25).sum(axis=1) / tot25
        var25 = (b25 * (mids25 - mean25[:, None]) ** 2).sum(axis=1) / tot25
        cv25 = np.sqrt(np.clip(var25, 0, None)) / mean25
        p25 = b25 / tot25[:, None]
        ent25 = np.where(p25 > 0, -p25 * np.log(p25), 0.0).sum(axis=1)
    cv25 = np.where((tot25 > 0) & (mean25 > 0), cv25, np.nan)
    ent25 = np.where(tot25 > 0, ent25, np.nan)
    check("8 heterogeneity",
          "B25118 CV uses B25118 midpoints, not ported B19001 midpoints",
          len(mids25) == b25.shape[1] == 11,
          "11 categories vs B19001's 16; entropy is not comparable across the "
          "two tables either, because entropy scales with the NUMBER of "
          "categories (max ln 11 = 2.398 vs ln 16 = 2.773)")

    prem = df["median_premium"].to_numpy(float)
    med = df["median_hh_income"].to_numpy(float)
    rows = []
    for b in BURDEN_GRID:
        y = prem / b
        T = (med < y).astype(float)
        for label, counts, cv, ent, wcol in (
                ("B19001", b19, cv19, ent19, "hh_total"),
                ("B25118 owner", b25, cv25, ent25, "owner_total")):
            tot = counts.sum(axis=1)
            h = mass_below(counts, B19001_LO if label == "B19001" else B25118_LO,
                           B19001_HI if label == "B19001" else B25118_HI, y) / tot
            U_t = h * (1 - T)
            dist = 100.0 * (med - y) / y
            ok = np.isfinite(h) & np.isfinite(cv) & (df[wcol].to_numpy(float) > 0)
            sub = pd.DataFrame({"U_t": U_t[ok], "cv": cv[ok], "ent": ent[ok],
                                "dist": dist[ok], "T": T[ok]})
            not_called = sub[sub["T"] == 0]
            rows.append({
                "universe": label, "burden_level": b, "burden_level_pct": b * 100,
                "n_tracts": int(ok.sum()),
                "n_tracts_not_called_burdened": int(len(not_called)),
                "mean_cv": float(sub["cv"].mean()),
                "mean_entropy": float(sub["ent"].mean()),
                "corr_cv_vs_Ut_all": float(sub["cv"].corr(sub["U_t"])),
                "corr_cv_vs_Ut_not_called":
                    float(not_called["cv"].corr(not_called["U_t"]))
                    if len(not_called) > 2 else np.nan,
                "spearman_cv_vs_Ut_not_called":
                    float(not_called["cv"].corr(not_called["U_t"], method="spearman"))
                    if len(not_called) > 2 else np.nan,
                "corr_distance_vs_Ut_not_called":
                    float(not_called["dist"].corr(not_called["U_t"]))
                    if len(not_called) > 2 else np.nan,
                "spearman_distance_vs_Ut_not_called":
                    float(not_called["dist"].corr(not_called["U_t"],
                                                  method="spearman"))
                    if len(not_called) > 2 else np.nan,
                "mean_Ut_not_called": float(not_called["U_t"].mean())
                    if len(not_called) else np.nan,
            })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# STAGE 9 - diagnostic figures
# ---------------------------------------------------------------------------

def stage9_figures(g25: pd.DataFrame, g19: pd.DataFrame, cmpdf: pd.DataFrame,
                   joined: pd.DataFrame) -> list[str]:
    """Five diagnostic figures, every one stamped as diagnostic."""
    print("\nSTAGE 9 - diagnostic figures")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    os.makedirs(FIG_DIR, exist_ok=True)
    written = []

    def stamp(fig):
        fig.text(0.5, 1.0, STAMP, ha="center", va="top", fontsize=9,
                 color="crimson", weight="bold")

    def save(fig, name, foot=""):
        if foot:
            fig.text(0.01, -0.02, foot, fontsize=7.5, color="#444", va="top")
        fig.savefig(os.path.join(FIG_DIR, name), dpi=150, bbox_inches="tight")
        plt.close(fig)
        written.append(name)
        print(f"    wrote figures/{name}")

    x25 = g25[g25["tract_rule"] == "published_median"]
    x19 = g19[g19["tract_rule"] == "published_median"]
    xp = x19["burden_level_pct"].to_numpy()

    # Figure A -------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(7.8, 4.7))
    ax.plot(xp, x25["H"], "o-", color="tab:red", label="H(b) implied burden - B25118 owner")
    ax.plot(xp, x25["T"], "s--", color="tab:red", alpha=.55, label="T(b) tract-median rule - B25118 owner")
    ax.plot(xp, x19["H"], "o-", color="tab:blue", label="H(b) implied burden - B19001 all hh")
    ax.plot(xp, x19["T"], "s--", color="tab:blue", alpha=.55, label="T(b) tract-median rule - B19001 all hh")
    ax.set_xlabel("burden level b (% of income)"); ax.set_ylabel("share")
    ax.set_title("A - implied burden share vs tract-median rule share")
    ax.legend(fontsize=8); ax.grid(alpha=.3); stamp(fig)
    save(fig, "figA_H_vs_T_by_burden_level.png",
         "Weights: owner-occupied units (B25118) / households (B19001). "
         "Premium basis median_premium; linear within-bracket interpolation.")

    # Figure B -------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(7.8, 4.7))
    ax.plot(xp, x25["U"], "o-", color="tab:red", label="U(b) overlooked - B25118 owner")
    ax.plot(xp, x25["O"], "s-", color="tab:blue", label="O(b) over-classified - B25118 owner")
    ax.plot(xp, x19["U"], "o--", color="tab:red", alpha=.5, label="U(b) overlooked - B19001")
    ax.plot(xp, x19["O"], "s--", color="tab:blue", alpha=.5, label="O(b) over-classified - B19001")
    ax.plot(xp, x25["H_minus_T"], "^:", color="black", label="net H-T - B25118 owner")
    ax.axhline(0, color="grey", lw=.8)
    ax.set_xlabel("burden level b (% of income)")
    ax.set_ylabel("share of households / units")
    ax.set_title("B - under- vs over-classification, and the net gap they hide")
    ax.legend(fontsize=8); ax.grid(alpha=.3); stamp(fig)
    save(fig, "figB_under_vs_over_classification.png",
         "U(b) - O(b) = H(b) - T(b) exactly: the net gap is the difference of "
         "two much larger quantities.")

    # Figure C -------------------------------------------------------------
    fig, ax = plt.subplots(figsize=(7.8, 4.7))
    ax.plot(xp, x25["MR"], "o-", color="tab:red", label="MR(b) = U/H - B25118 owner")
    ax.plot(xp, x19["MR"], "o--", color="tab:red", alpha=.5, label="MR(b) = U/H - B19001")
    ax.plot(xp, x25["OR"], "s-", color="tab:blue", label="OR(b) = O/T - B25118 owner")
    ax.plot(xp, x19["OR"], "s--", color="tab:blue", alpha=.5, label="OR(b) = O/T - B19001")
    ax.set_xlabel("burden level b (% of income)"); ax.set_ylabel("rate")
    ax.set_title("C - miss rate among implied-burdened households")
    ax.legend(fontsize=8); ax.grid(alpha=.3); stamp(fig)
    save(fig, "figC_miss_rate.png",
         "MR is the share OF THE IMPLIED-BURDENED households the tract rule "
         "misses; it can rise while the absolute U(b) falls.")

    # Figure D -------------------------------------------------------------
    fig, axes = plt.subplots(1, 3, figsize=(12.6, 4.2))
    for col, ax, ttl in (("H", axes[0], "implied burden share H(b)"),
                         ("U", axes[1], "overlooked share U(b)"),
                         ("MR", axes[2], "miss rate MR(b)")):
        ax.plot(xp, cmpdf[f"{col}_b19001"], "o-", color="tab:blue",
                label="B19001 (all households)")
        ax.plot(xp, cmpdf[f"{col}_b25118"], "s-", color="tab:red",
                label="B25118 (owner-occupied)")
        ax.set_xlabel("burden level b (%)"); ax.set_title(ttl)
        ax.grid(alpha=.3); ax.legend(fontsize=8)
    fig.suptitle("D - income universe comparison: B19001 vs B25118", y=1.06)
    stamp(fig)
    save(fig, "figD_b19001_vs_b25118.png",
         "Same tracts, same premiums, same tract rule; only the ACS income "
         "universe and its weights differ.")

    # Figure E -------------------------------------------------------------
    counts = joined[B19001_COLS].to_numpy(float)
    tot = counts.sum(1)
    prem = joined["median_premium"].to_numpy(float)
    med = joined["median_hh_income"].to_numpy(float)
    sel = (0.005, 0.01, 0.03, 0.05)
    fig, axes = plt.subplots(1, len(sel), figsize=(3.6 * len(sel), 3.9),
                             sharey=True)
    for ax, b in zip(axes, sel):
        y = prem / b
        h = mass_below(counts, B19001_LO, B19001_HI, y) / tot
        T = (med < y).astype(float)
        ax.hist(h[T == 0], bins=40, range=(0, 1), alpha=.75, color="tab:red",
                label="U_t (tract NOT called burdened)")
        ax.hist(1 - h[T == 1], bins=40, range=(0, 1), alpha=.6, color="tab:blue",
                label="O_t (tract called burdened)")
        ax.set_title(f"b = {b*100:g}%")
        ax.set_xlabel("tract-level misclassified share"); ax.grid(alpha=.3)
    axes[0].set_ylabel("tracts"); axes[0].legend(fontsize=7)
    fig.suptitle("E - tract-level under-/over-classification "
                 "(B19001 all households)", y=1.05)
    stamp(fig)
    save(fig, "figE_tract_level_misclassification.png",
         "U_t = h_t for tracts the median rule does not call burdened; "
         "O_t = 1 - h_t for tracts it does.")
    return written


# ---------------------------------------------------------------------------

def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(FIG_DIR, exist_ok=True)
    print("=" * 74)
    print(f"  H7 MEASUREMENT AUDIT - {STAMP}")
    print("=" * 74)

    panel = _EQ._h7a_panel()
    repro, ref, ref_dec = stage1_reproduce(panel)
    repro.to_csv(os.path.join(OUT_DIR, "09_existing_h7_reproduction.csv"), index=False)

    syn = stage2_synthetic()
    syn.to_csv(os.path.join(OUT_DIR, "08_synthetic_unit_tests.csv"), index=False)

    stage3_b19001_checks(panel, ref)

    joined, join_audit = stage4_b25118(panel)
    join_audit.to_csv(os.path.join(OUT_DIR, "07_sample_and_join_audit.csv"), index=False)

    print("\nSTAGE 5 - burden grids")
    ok25 = joined[joined["owner_total"].fillna(0) > 0].reset_index(drop=True)
    g25 = grid_for(ok25, B25118_COLS, B25118_LO, B25118_HI, "owner_total",
                   "B25118 owner-occupied")
    g19 = grid_for(joined, B19001_COLS, B19001_LO, B19001_HI, "hh_total",
                   "B19001 all households")
    g25.to_csv(os.path.join(OUT_DIR, "02_burden_grid_b25118.csv"), index=False)
    g19.to_csv(os.path.join(OUT_DIR, "03_burden_grid_b19001.csv"), index=False)
    for nm, g in (("B25118", g25), ("B19001", g19)):
        check("5 grid", f"{nm}: identity H-T = U-O holds at every level",
              bool((g["identity_abs_error"] < 1e-9).all()),
              f"max |error| = {g['identity_abs_error'].max():.3e}")

    p25 = g25[g25["tract_rule"] == "published_median"].set_index("burden_level")
    p19 = g19[g19["tract_rule"] == "published_median"].set_index("burden_level")
    cmpdf = pd.DataFrame({"burden_level": p19.index,
                          "burden_level_pct": p19["burden_level_pct"].to_numpy()})
    for c in ("H", "T", "U", "O", "D", "MR", "OR", "H_minus_T"):
        cmpdf[f"{c}_b19001"] = p19[c].to_numpy()
        cmpdf[f"{c}_b25118"] = p25[c].to_numpy()
        cmpdf[f"{c}_diff_b25118_minus_b19001"] = p25[c].to_numpy() - p19[c].to_numpy()
    cmpdf["n_tracts_b19001"] = p19["n_tracts"].to_numpy()
    cmpdf["n_tracts_b25118"] = p25["n_tracts"].to_numpy()
    cmpdf["weight_total_b19001"] = p19["weight_total"].to_numpy()
    cmpdf["weight_total_b25118"] = p25["weight_total"].to_numpy()
    cmpdf.to_csv(os.path.join(OUT_DIR, "04_b19001_vs_b25118.csv"), index=False)

    print("\nSTAGE 6 - cancellation decomposition")
    canc = pd.concat([
        cancellation_table(joined, B19001_COLS, B19001_LO, B19001_HI,
                           "hh_total", "B19001 all households",
                           ref["reference_fiar"]),
        cancellation_table(ok25, B25118_COLS, B25118_LO, B25118_HI,
                           "owner_total", "B25118 owner-occupied",
                           ref["reference_fiar"]),
    ], ignore_index=True)
    canc.to_csv(os.path.join(OUT_DIR, "05_cancellation_decomposition.csv"), index=False)
    r = canc[(canc["universe"].str.startswith("B19001"))
             & (canc["group"] == "ALL TRACTS")
             & (canc["level_label"].str.startswith("H7 reference"))].iloc[0]
    print(f"    at the H7 reference: H = {r['implied_burden_share_H']:.4f}, "
          f"T = {r['tract_rule_share_T']:.4f}, net = {r['net_H_minus_T']:+.5f}, "
          f"U = {r['overlooked_U']:.4f}, O = {r['overclassified_O']:.4f}")

    print("\nSTAGE 7 - within-bracket interpolation bounds")
    bounds = pd.concat([
        bounds_for(joined, B19001_COLS, B19001_LO, B19001_HI, "hh_total",
                   "B19001 all households"),
        bounds_for(ok25, B25118_COLS, B25118_LO, B25118_HI, "owner_total",
                   "B25118 owner-occupied"),
    ], ignore_index=True)
    bounds.to_csv(os.path.join(OUT_DIR, "06_interpolation_bounds.csv"), index=False)

    het = stage8_heterogeneity(ok25)
    het.to_csv(os.path.join(OUT_DIR, "11_within_tract_heterogeneity.csv"), index=False)

    figs = stage9_figures(g25, g19, cmpdf, joined)

    pd.DataFrame(_checks).to_csv(
        os.path.join(OUT_DIR, "10_implementation_checks.csv"), index=False)
    n_fail = sum(c["result"] == "FAIL" for c in _checks)
    print("\n" + "=" * 74)
    print(f"  checks: {len(_checks) - n_fail} PASS / {n_fail} FAIL")
    print(f"  figures: {len(figs)}")
    print(f"  outputs in {os.path.relpath(OUT_DIR, BASE_DIR)}")
    print("=" * 74)


if __name__ == "__main__":
    main()
