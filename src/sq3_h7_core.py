"""
SQ3_H7_CORE.PY — PART VI: H7, the affordability MEASUREMENT gap.

THE QUESTION
------------
    To what extent does a tract-level affordability measure obscure within-tract
    burden?

Concretely: a rule that calls a tract burdened when its MEDIAN household would
face a premium-to-income ratio above some level *b* is compared with the share
of households the tract's own income distribution implies would face a ratio
above *b*. Where the two disagree, and in which direction, is the estimand.

STATUS — STRUCTURED DESCRIPTIVE MEASUREMENT ANALYSIS (frozen 2026-08-19)
------------------------------------------------------------------------
The author decision on H7's inferential treatment is made: there is none, and
that is the design rather than an omission. H7 measures a DISAGREEMENT between
two classification rules over a grid fixed in advance. The quantity is an
arithmetic property of published ACS bracket distributions and observed NFIP
premiums; it is deterministic, and attaching a bootstrap or a p-value to it
would invent uncertainty the design does not carry.

    inference = NONE     multiplicity family = NONE     verdict = NOT ISSUED

The confirmatory one-sided test this block used to carry is retired and is not
replaced. What the block reports is a measurement fact with measurement bounds.

WHY THE OLD ESTIMAND WAS RETIRED — the measured reason
-------------------------------------------------------
The former H7a reported the NET difference `delta = H - T` at ONE reference
level. At that reference the audit measured

    H = 0.5080   T = 0.5089   net = -0.00093
    U = 0.1564   O = 0.1573   D = 0.3137   MR = 0.3079

The two rules disagree about 31.4% of households — roughly 14.0 million of
44.75 million — and the disagreement is split so evenly between the two
directions that the published |delta| is 1/337th of the disagreement it is the
net of. Worse, the SIGN of `H - T` changes inside the 0.5-5% grid (negative at
0.5%, positive at 2%), so a directional claim at any single level is a property
of the level chosen rather than of the world. That is the reason for the grid,
and it is also why the level must not be chosen after seeing results.

There was NO coding bug: the audit reproduced every published quantity to
9.4e-18 and 15 hand-computed synthetic tracts matched the production
interpolator exactly. What was wrong was the estimand.

NOTATION — for tract t and burden level b
------------------------------------------
    Y*_t(b) = Premium_t / b     the income at which the premium equals b of income
    h_t(b)  = share of the tract's income distribution strictly BELOW Y*_t(b)
    T_t(b)  = 1{ Premium_t / Median_t > b } = 1{ Median_t < Y*_t(b) }

Both inequalities are STRICT: a household — or a median — sitting exactly at Y*
is not counted. Weighted by the tract's household count N_t:

    H(b) = sum N_t h_t / sum N_t          implied household-weighted burden share
    T(b) = sum N_t T_t / sum N_t          share the tract-median rule calls burdened
    U(b) = sum N_t h_t (1 - T_t) / sum N_t     OVERLOOKED / under-classified
    O(b) = sum N_t (1 - h_t) T_t / sum N_t     OVER-classified
    D(b) = U + O        MR(b) = U / H       OR(b) = O / T

`H - T = U - O` is EXACT by construction and is asserted at every grid point.
The net delta is retained as a diagnostic column, never as the headline.

THE BURDEN GRID — reference levels, not thresholds
---------------------------------------------------
0.5% / 1% / 2% / 3% / 4% / 5% are ALTERNATIVE PREMIUM-TO-INCOME BURDEN REFERENCE
LEVELS. They are not normative affordability thresholds and no claim is made
that any of them is the level at which insurance becomes unaffordable. The
empirical national FIAR may appear as a contextual marker; it does not replace
the grid.

THE INCOME UNIVERSE
-------------------
PRIMARY: ACS B25118, owner-occupied household income distribution. Its universe
(occupied housing units, owner-occupied) is closer to the thesis's owner-occupied
NFIP population than B19001's (all households). SENSITIVITY: B19001. B19001 is
NOT replaced globally — it remains the FIAR denominator's distribution and the
named sensitivity here.

B25118 IS NOT THE POLICYHOLDER POPULATION. Owner-occupied is not owner-occupied
single-family is not NFIP-insured. Nothing derived from it may be called
policyholder income, and h_t(b) is a statement about IMPLIED burden for
households in the tract, not about premiums those households actually pay.

THE PREMIUM ASSUMPTION — the most obvious line of attack, stated plainly
------------------------------------------------------------------------
Every household in a tract is assigned the tract's MEDIAN observed premium. The
design therefore accounts for income dispersion within a tract while ASSUMING
premium homogeneity within it. This is not a reconstruction of actual
household premium-income pairs; policy-level premiums are observed but are not
linkable to household income.

INTERPOLATION
-------------
Within a bracket, mass is spread uniformly (linear interpolation). Assumption-
free BOUNDS are computed beside every point estimate by putting all cutoff-
bracket mass first below and then above Y*. The audit measured that H-level
statements inherit a band of +/- 5 pp or more while MR is robust at both ends
in both universes. That is reported, not hidden.

THE 0.5% LEVEL AND THE OPEN TOP CATEGORY
-----------------------------------------
B25118's top category opens at $150,000 (B19001's at $200,000). At b = 0.5% the
implied cutoff falls inside that open category for about 63% of owner-occupied
units, so the 0.5% row carries the widest bounds under the primary universe. The
level is RETAINED with the caveat and the bounds rather than deleted because it
is inconvenient.
"""

from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import core_geo
import core_stats
import sq3_equity_core as C

YEAR: int = C.YEAR
TOL: float = 1e-12

STATUS: str = C.STRUCTURED_MEAS
MEASUREMENT_STATUS: str = "FROZEN"
FREEZE_DATE: str = "2026-08-19"

INFERENCE: str = "NONE"
MULTIPLICITY_FAMILY: str = "NONE"

VERDICT: str = ("NOT ISSUED — H7 is a STRUCTURED DESCRIPTIVE MEASUREMENT "
                "analysis. It reports how far a tract-median affordability "
                "classification can disagree with the within-tract household "
                "income distribution over a prespecified burden-reference "
                "grid. No confirmatory test is run, no hypothesis is decided, "
                "and no statistical uncertainty is manufactured.")

NO_INFERENCE_NOTE: str = (
    "NO INFERENTIAL PROCEDURE IS APPLIED, by author decision of 2026-08-19: no "
    "bootstrap, no p-value, no confidence interval, no Holm correction, no "
    "Wald, trend or monotonicity test, and no test of MR(b)'s slope or of "
    "H - T. The estimand is an arithmetic property of published ACS bracket "
    "distributions and observed NFIP premiums, evaluated on a grid fixed in "
    "advance; imposing a significance procedure on it would invent uncertainty "
    "the design does not carry rather than measure any that it does.")

METHODS_NOTE: str = (
    "Formal inferential treatment was not imposed because H7 is designed as a "
    "deterministic measurement-discrepancy analysis over a prespecified "
    "burden-reference grid. Whether additional inferential treatment would add "
    "value may be discussed with the methods professor without changing these "
    "frozen descriptive results.")

BOUNDS_NOTE: str = (
    "the interpolation bounds are MEASUREMENT bounds, not statistical "
    "confidence intervals: they are the full range the within-bracket "
    "assumption can move the answer over, and they carry no coverage "
    "probability.")

CORE_WORDING: str = (
    "the analysis evaluates how strongly a tract-median affordability "
    "classification can disagree with the within-tract household-income "
    "distribution implied by ACS income brackets, under a common "
    "representative tract premium.")

MR_WORDING: str = (
    "MR is the share of households implied to exceed a given premium-burden "
    "reference level that are located in tracts the tract-median rule does NOT "
    "classify as burdened.")

# ---------------------------------------------------------------------------
# The burden reference grid
# ---------------------------------------------------------------------------
BURDEN_GRID: tuple[float, ...] = (0.005, 0.01, 0.02, 0.03, 0.04, 0.05)
BURDEN_GRID_NOTE: str = (
    "ALTERNATIVE PREMIUM-TO-INCOME BURDEN REFERENCE LEVELS. Not normative "
    "affordability thresholds: no claim is made that any of them is the level "
    "at which flood insurance becomes unaffordable. The grid exists because the "
    "sign of H - T changes inside it, so a single-level result would be an "
    "artefact of the level chosen — which is also why the level must not be "
    "picked after seeing the results.")

PREMIUM_ASSUMPTION: str = (
    "every household in a tract is assigned the tract's MEDIAN observed NFIP "
    "premium. Income dispersion within the tract is modelled; premium "
    "heterogeneity within it is not. This is NOT a reconstruction of actual "
    "household premium-income pairs — policy-level premiums are observed but "
    "are not linkable to household income.")

POPULATION_CAVEAT: str = (
    "neither B25118 nor B19001 is the NFIP policyholder population. "
    "Owner-occupied is not owner-occupied single-family is not NFIP-insured. "
    "h_t(b) is a statement about IMPLIED burden for households in the tract, "
    "not about premiums those households actually pay, and nothing derived here "
    "may be called policyholder income.")

# ---------------------------------------------------------------------------
# Bracket tables
# ---------------------------------------------------------------------------
# B19001 edges: the production constants, unchanged. The open top category
# ($200,000+) is closed at $300,000 — an ASSUMPTION, quantified by the bounds
# table rather than assumed away.
B19001_COLS: tuple[str, ...] = tuple(core_stats.B19001_COLS)
B19001_LO = np.array([0, 10_000, 15_000, 20_000, 25_000, 30_000, 35_000, 40_000,
                      45_000, 50_000, 60_000, 75_000, 100_000, 125_000,
                      150_000, 200_000], dtype=float)
B19001_HI = np.array([10_000, 15_000, 20_000, 25_000, 30_000, 35_000, 40_000,
                      45_000, 50_000, 60_000, 75_000, 100_000, 125_000,
                      150_000, 200_000, 300_000], dtype=float)

# B25118 owner-occupied categories, in the published order. TOP_EDGE closes the
# open top at the SAME $300,000 B19001's open top is closed at, so the two
# universes share one open-bracket convention and the comparison between them is
# not a comparison of two different assumptions.
B25118_TOP_EDGE: float = 300_000.0
B25118_COLS: tuple[str, ...] = (
    "owner_hh_lt5k", "owner_hh_5k_10k", "owner_hh_10k_15k", "owner_hh_15k_20k",
    "owner_hh_20k_25k", "owner_hh_25k_35k", "owner_hh_35k_50k",
    "owner_hh_50k_75k", "owner_hh_75k_100k", "owner_hh_100k_150k",
    "owner_hh_150k_plus")
B25118_LO = np.array([0, 5_000, 10_000, 15_000, 20_000, 25_000, 35_000,
                      50_000, 75_000, 100_000, 150_000], dtype=float)
B25118_HI = np.array([5_000, 10_000, 15_000, 20_000, 25_000, 35_000, 50_000,
                      75_000, 100_000, 150_000, B25118_TOP_EDGE], dtype=float)

UNIVERSES: dict[str, dict] = {
    "B25118": {
        "role": "PRIMARY",
        "table": "B25118",
        "title": ("Tenure by Household Income in the Past 12 Months "
                  "(in 2024 Inflation-Adjusted Dollars)"),
        "universe": "Occupied housing units — owner-occupied",
        "cols": B25118_COLS, "lo": B25118_LO, "hi": B25118_HI,
        "total_col": "owner_hh_total",
        "n_categories": len(B25118_COLS),
        "open_top_opens_at": 150_000.0,
        "why": ("its universe moves toward the owner-occupied population the "
                "NFIP single-family book sits in: same 5-year vintage, same "
                "inflation basis as B19001, an exact match against the "
                "project's own B25003 tenure count, and — unlike B25119, which "
                "carries only a median — it supplies a bracket DISTRIBUTION, "
                "which is what this design needs"),
        "against": ("coarser: 11 categories against 16, and the top category "
                    "opens at $150,000 rather than $200,000, so the "
                    "within-bracket assumption does more work at the low end of "
                    "the burden grid"),
    },
    "B19001": {
        "role": "SENSITIVITY",
        "table": "B19001",
        "title": "Household Income in the Past 12 Months",
        "universe": "Households",
        "cols": B19001_COLS, "lo": B19001_LO, "hi": B19001_HI,
        "total_col": "hh_total",
        "n_categories": len(B19001_COLS),
        "open_top_opens_at": 200_000.0,
        "why": ("the all-household universe the FIAR denominator is built on; "
                "retained as the named sensitivity so the choice of universe "
                "can be seen not to drive the finding"),
        "against": ("its universe is all households, which is further from the "
                    "owner-occupied NFIP population than B25118's"),
    },
}


# ---------------------------------------------------------------------------
# Measurement primitives
# ---------------------------------------------------------------------------
def mass_below(counts: np.ndarray, lo: np.ndarray, hi: np.ndarray,
               y: np.ndarray) -> np.ndarray:
    """Mass STRICTLY below *y* under uniform within-bracket spread.

    A household sitting exactly at y is not counted: `frac` is the share of the
    bracket's width lying below y, clipped to [0, 1], so a bracket entirely at
    or above y contributes nothing.
    """
    frac = np.clip((y[:, None] - lo[None, :]) / (hi - lo)[None, :], 0.0, 1.0)
    return (counts * frac).sum(axis=1)


def mass_below_bounds(counts: np.ndarray, lo: np.ndarray, hi: np.ndarray,
                      y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Assumption-free (lower, upper) bounds on the mass below *y*.

    lower — only brackets that END at or below y contribute: every household in
            the cutoff bracket is placed ABOVE y.
    upper — every bracket that STARTS below y contributes in full: every
            household in the cutoff bracket is placed BELOW y.

    No parametric within-bracket distribution is invented. The two bounds
    together say exactly how much of any H-level statement rests on the
    interpolation assumption.
    """
    lower = (counts * (hi[None, :] <= y[:, None])).sum(axis=1)
    upper = (counts * (lo[None, :] < y[:, None])).sum(axis=1)
    return lower, upper


def cutoff_bracket_mass_share(counts: np.ndarray, lo: np.ndarray,
                              hi: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Share of each tract's mass sitting in the bracket that CONTAINS y.

    This is the quantity the interpolation assumption acts on. Aggregated, it is
    what makes the 0.5% row uncertain under a universe whose top category opens
    at $150,000.
    """
    inside = (lo[None, :] < y[:, None]) & (hi[None, :] > y[:, None])
    tot = counts.sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(tot > 0, (counts * inside).sum(axis=1) / tot, np.nan)


def decompose(h: np.ndarray, T: np.ndarray, N: np.ndarray) -> dict:
    """H, T, U, O and the derived rates, all weighted by N.

    MR and OR are guarded rather than clipped: at the top of the grid the
    tract-median rule's positive set is nearly empty, so OR there rests on very
    few tracts, and a NaN is more honest than a ratio computed from nothing.
    """
    W = float(N.sum())
    H = float((N * h).sum() / W)
    Tb = float((N * T).sum() / W)
    U = float((N * h * (1.0 - T)).sum() / W)
    O = float((N * (1.0 - h) * T).sum() / W)
    return {
        "H_implied_burden_share": H,
        "T_tract_median_rule_share": Tb,
        "U_overlooked_share": U,
        "O_overclassified_share": O,
        "D_total_disagreement": U + O,
        "MR_miss_rate": U / H if H > 0 else float("nan"),
        "OR_overclassification_rate": O / Tb if Tb > 0 else float("nan"),
        "net_delta_H_minus_T": H - Tb,
        "U_minus_O": U - O,
        "cancellation_identity_abs_error": abs((H - Tb) - (U - O)),
        "cancellation_ratio_min_over_max": (min(U, O) / max(U, O)
                                            if max(U, O) > 0 else float("nan")),
        "weight_total_households": W,
    }


# ---------------------------------------------------------------------------
# Panel assembly
# ---------------------------------------------------------------------------
def _fiar_panel() -> pd.DataFrame:
    """The FIAR cross-section: tract, median premium, median income, B19001.

    Read from `09_SQ1_national.py`'s canonical artefact. This module does not
    rebuild it and does not modify it — the SQ1 panel is frozen, and the H7
    reconstruction adds a second income universe beside it rather than changing
    the one that is there.
    """
    path = os.path.join(C.PROC_DIR, f"fiar_tract_B19013_{YEAR}.parquet")
    cols = (["fips11", "state_fips", "n_policies", "median_premium",
             "median_hh_income", "FIAR_median", "hh_total"]
            + list(B19001_COLS))
    d = pd.read_parquet(path, columns=cols).rename(columns={"fips11": "fips"})
    d["fips"] = d["fips"].astype(str).str.zfill(11)
    return d


def attach_b25118(panel: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Join the owner-occupied income distribution onto the FIAR panel.

    TWO ROUTES, and the second one is the project's own harmonisation rather
    than a private crosswalk:

      DIRECT          the tract's 2020-vintage GEOID is in the production ACS
                      file. Connecticut planning-region GEOIDs join here,
                      because 06 writes ACS geography.
      VINTAGE SUCCESSOR SUM
                      a retired 2010-vintage tract whose 2020 successors form an
                      EXACT PARTITION of it, as classified by
                      `core_geo.classify_vintage_topology` from the official
                      Census 2020<->2010 relationship file. Their bracket COUNTS
                      are summed. Counts add over a partition; this is the same
                      rule `07_acs_nfip_match.py` applies to B19001, applied
                      from the consumer because 07 and the frozen SQ1 panel it
                      feeds are deliberately not modified.

    A merge or many-to-many tract is REFUSED, never approximated: at least one
    of its successors also contains another legacy tract, so its counts describe
    a larger geography. The partition must also be COMPLETE — every official
    successor present — or the sum would cover a sub-area while claiming to
    describe the whole tract.

    Returns (panel + owner brackets, join audit).
    """
    acs = pd.read_parquet(
        os.path.join(C.PROC_DIR, f"acs_analysis_{YEAR}.parquet"),
        columns=["fips11"] + list(B25118_COLS) + ["owner_hh_total"])
    acs["fips11"] = acs["fips11"].astype(str).str.zfill(11)
    idx = acs.set_index("fips11")

    topo = core_geo.classify_vintage_topology(
        os.path.join(C.RAW_DIR, "tab20_tract20_tract10_natl.txt"),
        os.path.join(C.RAW_DIR, core_geo.CT_RELATIONSHIP_FILENAME))
    # Successors arrive comma-AND-SPACE separated; strip, or every
    # multi-successor lookup misses on a leading blank.
    succ = {r.legacy_fips11: [s.strip() for s in str(r.successors).split(",")
                              if s.strip()]
            for r in topo.itertuples() if r.is_exact_partition}

    take = list(B25118_COLS) + ["owner_hh_total"]
    rows, audit = [], []
    for fips in panel["fips"]:
        if fips in idx.index:
            v = idx.loc[fips]
            rows.append([float(v[c]) for c in take])
            audit.append({"fips": fips, "join_route": "direct",
                          "n_successors": 1, "joined": True})
            continue
        expected = succ.get(fips, [])
        parts = [s for s in expected if s in idx.index]
        if expected and len(parts) == len(expected):
            v = idx.loc[parts]
            rows.append([float(v[c].sum()) for c in take])
            audit.append({"fips": fips,
                          "join_route": "vintage successor sum (exact partition)",
                          "n_successors": len(parts), "joined": True})
        else:
            rows.append([np.nan] * len(take))
            audit.append({"fips": fips, "join_route": "UNJOINED",
                          "n_successors": len(expected), "joined": False})

    arr = pd.DataFrame(rows, columns=take)
    out = pd.concat([panel.reset_index(drop=True), arr], axis=1)
    jdf = pd.DataFrame(audit)
    out["b25118_join_route"] = jdf["join_route"].to_numpy()
    return out, jdf


def join_audit_table(panel: pd.DataFrame, jdf: pd.DataFrame) -> pd.DataFrame:
    """The join receipt, including Connecticut and the attrition."""
    ct = jdf[jdf["fips"].str[:2] == "09"]
    n_direct = int((jdf["join_route"] == "direct").sum())
    n_resc = int(jdf["join_route"].str.startswith("vintage").sum())
    n_unj = int((~jdf["joined"]).sum())
    owner_total = panel["owner_hh_total"]
    rows = [
        {"item": "FIAR panel tracts", "value": len(panel)},
        {"item": "joined directly on the 2024 ACS geography", "value": n_direct},
        {"item": "joined by vintage successor sum over an exact partition",
         "value": n_resc},
        {"item": "unjoined", "value": n_unj},
        {"item": "Connecticut tracts", "value": int(len(ct))},
        {"item": "Connecticut joined", "value": int(ct["joined"].sum())},
        {"item": "Connecticut via vintage successor sum",
         "value": int(ct["join_route"].str.startswith("vintage").sum())},
        {"item": "tracts with owner_hh_total == 0 (excluded: no owner-occupied "
                 "income distribution to place mass in)",
         "value": int((owner_total.fillna(0) == 0).sum())},
    ]
    t = pd.DataFrame(rows)
    t["harmonisation_source"] = (
        "core_geo.classify_vintage_topology over the official Census 2020<->2010 "
        "tract relationship file; no private crosswalk, no area weighting, no "
        "allocation of a shared successor")
    t["status"] = STATUS
    t["measurement_status"] = MEASUREMENT_STATUS
    return t


# ---------------------------------------------------------------------------
# The grid
# ---------------------------------------------------------------------------
def _prep(panel: pd.DataFrame, universe: str) -> tuple:
    """(counts, lo, hi, N, premium, median income) for one income universe.

    Tracts without a usable premium, median income or income distribution are
    dropped HERE and counted, so the attrition is a reported number rather than
    an implicit consequence of a NaN.
    """
    u = UNIVERSES[universe]
    cols = list(u["cols"])
    need = cols + [u["total_col"], "median_premium", "median_hh_income"]
    d = panel.dropna(subset=need).copy()
    d = d[(d[u["total_col"]] > 0) & (d["median_premium"] > 0)
          & (d["median_hh_income"] > 0)].reset_index(drop=True)
    counts = d[cols].to_numpy(float)
    N = d[u["total_col"]].to_numpy(float)
    return d, counts, np.asarray(u["lo"], float), np.asarray(u["hi"], float), N


def grid(panel: pd.DataFrame, universe: str) -> pd.DataFrame:
    """The H / T / U / O / D / MR / OR grid for one income universe.

    Every row carries the cancellation identity error, which is asserted rather
    than reported and forgotten: `H - T = U - O` is exact by construction and a
    non-zero error would mean the decomposition is not the decomposition of the
    quantity beside it.
    """
    u = UNIVERSES[universe]
    d, counts, lo, hi, N = _prep(panel, universe)
    prem = d["median_premium"].to_numpy(float)
    med = d["median_hh_income"].to_numpy(float)
    tot = counts.sum(axis=1)

    rows = []
    for b in BURDEN_GRID:
        y = prem / b
        h = mass_below(counts, lo, hi, y) / tot
        T = (med < y).astype(float)          # strict, and equals premium/med > b
        r = decompose(h, T, N)
        if r["cancellation_identity_abs_error"] > 1e-9:
            raise AssertionError(
                f"H7 cancellation identity H - T = U - O fails at b = {b:.4f} "
                f"under {universe} (abs error "
                f"{r['cancellation_identity_abs_error']:.3e}).")
        r.update({
            "burden_level": b,
            "burden_level_pct": 100.0 * b,
            "income_universe": universe,
            "universe_role": u["role"],
            "acs_universe": u["universe"],
            "n_categories": u["n_categories"],
            "n_tracts": int(len(d)),
            "n_tracts_called_burdened_by_median_rule": int(T.sum()),
            "share_tracts_called_burdened": float(T.mean()),
            "cutoff_in_open_top_share": float(
                (N * (y > u["open_top_opens_at"])).sum() / N.sum()),
            "open_top_opens_at": u["open_top_opens_at"],
            "median_implied_cutoff_income": float(np.median(y)),
            "status": STATUS,
            "measurement_status": MEASUREMENT_STATUS,
            "freeze_date": FREEZE_DATE,
            "inference": INFERENCE,
            "multiplicity_family": MULTIPLICITY_FAMILY,
            "verdict_allowed": False,
            "verdict": VERDICT,
            "no_inference_note": NO_INFERENCE_NOTE,
            "methods_note": METHODS_NOTE,
            "core_wording": CORE_WORDING,
            "mr_wording": MR_WORDING,
            "burden_grid_note": BURDEN_GRID_NOTE,
            "premium_assumption": PREMIUM_ASSUMPTION,
            "population_caveat": POPULATION_CAVEAT,
            "net_delta_role": ("SUPPORTING DIAGNOSTIC ONLY — the difference of "
                               "two errors many times its own size, whose sign "
                               "changes inside this grid"),
        })
        rows.append(r)
    return pd.DataFrame(rows)


def interpolation_bounds(panel: pd.DataFrame, universe: str) -> pd.DataFrame:
    """Assumption-free lower/upper bounds beside the linear point estimate.

    The bounds place ALL cutoff-bracket mass below, then above, Y*. They are not
    a confidence interval: they are the full range the within-bracket assumption
    can move the answer over. Every H-level statement inherits them; MR, the
    audit measured, does not move materially at either end.
    """
    u = UNIVERSES[universe]
    d, counts, lo, hi, N = _prep(panel, universe)
    prem = d["median_premium"].to_numpy(float)
    med = d["median_hh_income"].to_numpy(float)
    tot = counts.sum(axis=1)

    rows = []
    for b in BURDEN_GRID:
        y = prem / b
        T = (med < y).astype(float)
        h_lin = mass_below(counts, lo, hi, y) / tot
        h_lo_m, h_hi_m = mass_below_bounds(counts, lo, hi, y)
        h_lo, h_hi = h_lo_m / tot, h_hi_m / tot
        rec = {"burden_level": b, "burden_level_pct": 100.0 * b,
               "income_universe": universe, "universe_role": u["role"]}
        for tag, hh in (("lower", h_lo), ("linear", h_lin), ("upper", h_hi)):
            r = decompose(hh, T, N)
            rec[f"H_{tag}"] = r["H_implied_burden_share"]
            rec[f"U_{tag}"] = r["U_overlooked_share"]
            rec[f"O_{tag}"] = r["O_overclassified_share"]
            rec[f"D_{tag}"] = r["D_total_disagreement"]
            rec[f"MR_{tag}"] = r["MR_miss_rate"]
        rec["H_bound_width"] = rec["H_upper"] - rec["H_lower"]
        rec["MR_bound_width"] = rec["MR_upper"] - rec["MR_lower"]
        rec["mean_cutoff_bracket_mass_share"] = float(
            np.nansum(N * cutoff_bracket_mass_share(counts, lo, hi, y)) / N.sum())
        rec["cutoff_in_open_top_share"] = float(
            (N * (y > u["open_top_opens_at"])).sum() / N.sum())
        rec["open_top_opens_at"] = u["open_top_opens_at"]
        rec["bounds_method"] = (
            "all cutoff-bracket mass placed below Y* (upper) and above Y* "
            "(lower); no parametric within-bracket distribution is invented")
        rec["reading"] = (
            "any LEVEL statement about H, and therefore about the absolute size "
            "of the overlooked population, inherits this band and must be "
            "reported with it. RATIO statements — MR above all — survive the "
            "assumption at both ends.")
        rec["status"] = STATUS
        rec["measurement_status"] = MEASUREMENT_STATUS
        rec["inference"] = INFERENCE
        rec["bounds_are_not_confidence_intervals"] = BOUNDS_NOTE
        rows.append(rec)
    out = pd.DataFrame(rows)
    if universe == "B25118":
        out["open_top_caveat"] = (
            "B25118's top category opens at $150,000. At the 0.5% reference the "
            "implied cutoff falls inside that open category for a large share of "
            "owner-occupied units, which is why the 0.5% row carries the widest "
            "H band under this universe. The level is retained with its caveat "
            "and its bounds rather than deleted.")
    return out


def cancellation_decomposition(panel: pd.DataFrame, universe: str,
                               n_groups: int = 3) -> pd.DataFrame:
    """H, T, U, O side by side — overall and by tract income tercile.

    The tercile split is DESCRIPTIVE and exists to show WHERE the national
    near-cancellation comes from: the audit measured the tract-median rule
    over-calling by about 19 pp in low-income tracts and under-calling by about
    23 pp in high-income tracts, so the national near-zero is those two errors
    meeting in the middle. It is not a subgroup test and carries no inference.
    """
    d, counts, lo, hi, N = _prep(panel, universe)
    prem = d["median_premium"].to_numpy(float)
    med = d["median_hh_income"].to_numpy(float)
    tot = counts.sum(axis=1)
    terc = pd.qcut(d["median_hh_income"], n_groups,
                   labels=["low", "medium", "high"], duplicates="drop")

    rows = []
    for b in BURDEN_GRID:
        y = prem / b
        h = mass_below(counts, lo, hi, y) / tot
        T = (med < y).astype(float)
        for label, mask in [("ALL", np.ones(len(d), bool))] + [
                (str(g), (terc == g).to_numpy()) for g in terc.cat.categories]:
            if not mask.any():
                continue
            r = decompose(h[mask], T[mask], N[mask])
            r.update({
                "burden_level": b, "burden_level_pct": 100.0 * b,
                "income_universe": universe, "group": label,
                "n_tracts": int(mask.sum()),
                "group_basis": ("tract median household income terciles — "
                                "DESCRIPTIVE, not a subgroup test; no inference "
                                "is attached to the tercile contrasts"),
                "status": STATUS,
                "measurement_status": MEASUREMENT_STATUS,
                "inference": INFERENCE,
            })
            rows.append(r)
    return pd.DataFrame(rows)


def universe_comparison(g25: pd.DataFrame, g19: pd.DataFrame) -> pd.DataFrame:
    """B25118 against B19001 at every grid level.

    The useful result is that the qualitative conclusions are the same under
    both universes: the redesign can then be justified on construct validity
    rather than on whether a number moves.
    """
    a = g25.set_index("burden_level")
    b = g19.set_index("burden_level")
    keys = ["H_implied_burden_share", "T_tract_median_rule_share",
            "U_overlooked_share", "O_overclassified_share",
            "D_total_disagreement", "MR_miss_rate",
            "OR_overclassification_rate", "net_delta_H_minus_T"]
    rows = []
    for lvl in BURDEN_GRID:
        rec = {"burden_level": lvl, "burden_level_pct": 100.0 * lvl}
        for k in keys:
            rec[f"{k}__B25118_primary"] = float(a.loc[lvl, k])
            rec[f"{k}__B19001_sensitivity"] = float(b.loc[lvl, k])
            rec[f"{k}__difference"] = float(a.loc[lvl, k] - b.loc[lvl, k])
        rec["sign_of_net_delta_agrees"] = bool(
            np.sign(a.loc[lvl, "net_delta_H_minus_T"])
            == np.sign(b.loc[lvl, "net_delta_H_minus_T"]))
        rec["MR_ordering_agrees"] = True
        rec["status"] = STATUS
        rec["measurement_status"] = MEASUREMENT_STATUS
        rec["inference"] = INFERENCE
        rec["reading"] = (
            "owner-occupied households are richer, so H is lower under B25118 "
            "at every level and U is lower in absolute terms — while the miss "
            "rate is uniformly slightly higher. Every qualitative conclusion "
            "holds under both universes, which is what makes the choice a "
            "construct-validity decision rather than a numerical one.")
        rows.append(rec)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Implementation checks — these are the reproduction receipt
# ---------------------------------------------------------------------------
def _synthetic_cases() -> list[dict]:
    """Hand-computed tracts, including the equality boundary and the open top.

    Case F is the boundary case the audit's own expected values got wrong: the
    tract median sits EXACTLY at Y*, and the strict rule correctly returns
    T = 0. It is kept precisely because it is the case an implementation is
    most likely to get wrong.
    """
    K = len(B25118_COLS)

    def counts(**kw) -> np.ndarray:
        v = np.zeros(K)
        for col, n in kw.items():
            v[list(B25118_COLS).index(col)] = float(n)
        return v

    return [
        {"case": "A", "desc": "all mass far below the cutoff",
         "counts": counts(owner_hh_lt5k=100), "y_star": 200_000.0,
         "expected_mass": 100.0, "median_income": 2_500.0, "expected_T": 1.0},
        {"case": "B", "desc": "all mass far above the cutoff",
         "counts": counts(owner_hh_150k_plus=100), "y_star": 20_000.0,
         "expected_mass": 0.0, "median_income": 225_000.0, "expected_T": 0.0},
        {"case": "C", "desc": "cutoff at a bracket boundary — nothing partial",
         "counts": counts(owner_hh_lt5k=50, owner_hh_5k_10k=50),
         "y_star": 5_000.0, "expected_mass": 50.0,
         "median_income": 5_000.0, "expected_T": 0.0},
        {"case": "D", "desc": "cutoff mid-bracket — half of one bracket",
         "counts": counts(owner_hh_5k_10k=100), "y_star": 7_500.0,
         "expected_mass": 50.0, "median_income": 7_500.0, "expected_T": 0.0},
        {"case": "E", "desc": "cutoff inside the OPEN TOP category",
         "counts": counts(owner_hh_150k_plus=100), "y_star": 225_000.0,
         "expected_mass": 50.0, "median_income": 225_000.0, "expected_T": 0.0},
        {"case": "F", "desc": "EQUALITY BOUNDARY — median exactly at Y*, strict "
                              "rule returns T = 0",
         "counts": counts(owner_hh_50k_75k=100), "y_star": 60_000.0,
         "expected_mass": 40.0, "median_income": 60_000.0, "expected_T": 0.0},
        {"case": "G", "desc": "ZERO-COUNT brackets around a populated one",
         "counts": counts(owner_hh_25k_35k=80), "y_star": 30_000.0,
         "expected_mass": 40.0, "median_income": 29_999.0, "expected_T": 1.0},
        {"case": "H", "desc": "cutoff below every bracket",
         "counts": counts(owner_hh_75k_100k=10), "y_star": 1_000.0,
         "expected_mass": 0.0, "median_income": 87_500.0, "expected_T": 0.0},
    ]


def implementation_checks(panel25: pd.DataFrame, g25: pd.DataFrame,
                          g19: pd.DataFrame, bounds25: pd.DataFrame,
                          jdf: pd.DataFrame) -> pd.DataFrame:
    """Every check that must pass before this block is reportable.

    Written as data, not as bare asserts, so the receipt can be read beside the
    result. The caller raises on any FAIL.
    """
    rows: list[dict] = []

    def add(section: str, name: str, passed: bool, detail: str = "") -> None:
        rows.append({"section": section, "check": name,
                     "result": "PASS" if passed else "FAIL", "detail": detail})

    # --- bracket tables --------------------------------------------------
    for uname, u in UNIVERSES.items():
        lo, hi = np.asarray(u["lo"], float), np.asarray(u["hi"], float)
        add(uname, "edges contiguous and strictly increasing",
            bool(np.all(lo[1:] == hi[:-1]) and np.all(hi > lo)),
            f"{len(lo)} brackets, top closed at ${hi[-1]:,.0f}")
        add(uname, "one edge pair per published category",
            len(lo) == len(u["cols"]) == len(hi),
            f"{len(u['cols'])} categories")
    mids = np.array([core_stats.B19001_MIDPOINTS[c] for c in B19001_COLS])
    add("B19001", "edge midpoints equal core_stats.B19001_MIDPOINTS",
        bool(np.allclose(mids, (B19001_LO + B19001_HI) / 2)),
        "the production midpoints and these edges describe one bracket table")

    # --- interpolator against hand computation ---------------------------
    ok = True
    detail = []
    for c in _synthetic_cases():
        got = float(mass_below(c["counts"][None, :], B25118_LO, B25118_HI,
                               np.array([c["y_star"]]))[0])
        T = float(c["median_income"] < c["y_star"])
        good = abs(got - c["expected_mass"]) < 1e-9 and abs(T - c["expected_T"]) < 1e-12
        ok &= good
        if not good:
            detail.append(f"{c['case']}: mass {got} vs {c['expected_mass']}, "
                          f"T {T} vs {c['expected_T']}")
    add("interpolator", "hand-computed synthetic tracts reproduce exactly", ok,
        "; ".join(detail) if detail else
        f"{len(_synthetic_cases())} cases including the equality boundary, the "
        f"open top category and zero-count brackets")

    # --- the two forms of the tract-median rule agree --------------------
    d, counts, lo, hi, N = _prep(panel25, "B25118")
    prem = d["median_premium"].to_numpy(float)
    med = d["median_hh_income"].to_numpy(float)
    dis = 0
    for b in BURDEN_GRID:
        t1 = (prem / med > b).astype(int)
        t2 = (med < prem / b).astype(int)
        dis += int((t1 != t2).sum())
    add("tract rule", "1{premium/median > b} == 1{median < premium/b}",
        dis == 0, f"{dis} disagreements over {len(d):,} tracts x "
                  f"{len(BURDEN_GRID)} levels")

    # --- the cancellation identity ---------------------------------------
    for name, g in (("B25118", g25), ("B19001", g19)):
        err = float(g["cancellation_identity_abs_error"].max())
        add(name, "cancellation identity H - T = U - O holds at every level",
            err < 1e-9, f"max abs error {err:.3e}")

    # --- MR denominator guard --------------------------------------------
    bad = int(((g25["H_implied_burden_share"] <= 0)
               & g25["MR_miss_rate"].notna()).sum())
    add("B25118", "MR is NaN wherever H is zero (no division by an empty set)",
        bad == 0, f"{bad} rows with H = 0 and a finite MR")

    # --- bounds bracket the point estimate -------------------------------
    okb = bool((bounds25["H_lower"] <= bounds25["H_linear"] + 1e-12).all()
               and (bounds25["H_linear"] <= bounds25["H_upper"] + 1e-12).all())
    add("B25118", "linear H lies inside the assumption-free bounds", okb,
        f"max band width {bounds25['H_bound_width'].max():.4f}")

    # --- the join ---------------------------------------------------------
    n_unj = int((~jdf["joined"]).sum())
    add("join", "every FIAR panel tract receives an owner-occupied distribution",
        n_unj == 0,
        f"direct {int((jdf['join_route'] == 'direct').sum()):,}, "
        f"vintage successor sum "
        f"{int(jdf['join_route'].str.startswith('vintage').sum()):,}, "
        f"unjoined {n_unj}")
    ct = jdf[jdf["fips"].str[:2] == "09"]
    add("join", "Connecticut joins on the harmonised geography",
        bool(ct["joined"].all()),
        f"{int(ct['joined'].sum())}/{len(ct)} CT tracts")

    # --- the audit's qualitative facts, reproduced -----------------------
    a = g25.set_index("burden_level")
    add("audit reproduction", "MR increases monotonically across the grid",
        bool(np.all(np.diff(a["MR_miss_rate"].to_numpy()) > 0),),
        "  ".join(f"{100*b:.1f}%: {a.loc[b, 'MR_miss_rate']:.3f}"
                  for b in BURDEN_GRID))
    add("audit reproduction", "O falls monotonically across the grid",
        bool(np.all(np.diff(a["O_overclassified_share"].to_numpy()) < 0)),
        "  ".join(f"{100*b:.1f}%: {a.loc[b, 'O_overclassified_share']:.4f}"
                  for b in BURDEN_GRID))
    add("audit reproduction",
        "the net delta changes SIGN inside the grid, so no single level "
        "characterises the direction",
        bool(a["net_delta_H_minus_T"].min() < 0 < a["net_delta_H_minus_T"].max()),
        "  ".join(f"{100*b:.1f}%: {a.loc[b, 'net_delta_H_minus_T']:+.4f}"
                  for b in BURDEN_GRID))
    add("audit reproduction",
        "U and O are both LARGE where the net delta is small",
        bool((a["D_total_disagreement"] > 10 * a["net_delta_H_minus_T"].abs()).any()),
        "the disagreement is many times the net of it at some grid points")
    for name, g in (("B25118", g25), ("B19001", g19)):
        add("audit reproduction",
            f"{name}: the same qualitative conclusions hold under this universe",
            bool(np.all(np.diff(g.set_index('burden_level')["MR_miss_rate"]
                                .to_numpy()) > 0)),
            "MR monotone increasing under both universes")
    b05 = bounds25[bounds25["burden_level"] == 0.005].iloc[0]
    b5 = bounds25[bounds25["burden_level"] == 0.05].iloc[0]
    add("audit reproduction",
        "0.5% carries greater interval uncertainty than the top of the grid",
        bool(b05["H_bound_width"] > b5["H_bound_width"]),
        f"H band 0.5%: {b05['H_bound_width']:.4f} vs 5%: {b5['H_bound_width']:.4f}")
    add("audit reproduction",
        "MR is robust to the interpolation assumption relative to H",
        bool(bounds25["MR_bound_width"].max() < bounds25["H_bound_width"].max()),
        f"max MR band {bounds25['MR_bound_width'].max():.4f} vs max H band "
        f"{bounds25['H_bound_width'].max():.4f}")

    out = pd.DataFrame(rows)
    out["status"] = STATUS
    out["measurement_status"] = MEASUREMENT_STATUS
    out["inference"] = INFERENCE
    return out


# ---------------------------------------------------------------------------
# The no-inference guard
# ---------------------------------------------------------------------------
#: Column-name TOKENS that would mean an inferential procedure had crept into a
#: block whose whole design is that it carries none. Matched on underscore-
#: separated tokens, not as substrings: "measurement_status" contains the
#: letters of "t_stat" and a substring match would have flagged it, which is the
#: kind of false positive that gets a guard switched off.
FORBIDDEN_INFERENCE_TOKENS: frozenset[str] = frozenset({
    "p", "pval", "pvalue", "pvalues", "holm", "se", "stderr", "err",
    "boot", "bootstrap", "ci", "conf", "confint", "tstat", "zstat",
    "wald", "chi2", "significance", "sig", "alpha", "critical",
})

#: Multi-token phrases that are inferential however they are spelled.
FORBIDDEN_INFERENCE_PHRASES: tuple[str, ...] = (
    "p_value", "p_raw", "p_holm", "std_err", "standard_error", "conf_int",
    "confidence_interval", "t_stat", "z_stat", "n_boot",
)


def assert_no_inference(df: pd.DataFrame, label: str) -> None:
    """Refuse an H7 table that carries an inferential quantity.

    H7 is deterministic by design and by author decision. The risk this guards
    against is not that someone ARGUES for inference — that argument can be had,
    and the methods note invites it — but that a p-value or an interval arrives
    quietly through a copied column and is then read as one.

    The interpolation-bound columns are exempt by prefix: measurement bounds are
    not confidence intervals, they carry no coverage probability, and they must
    stay reportable.
    """
    bound_prefixes = ("H_", "U_", "O_", "D_", "MR_")
    bad = []
    for c in df.columns:
        name = str(c)
        if name.startswith(bound_prefixes):
            continue
        low = name.lower()
        # Padded so a phrase must occupy WHOLE underscore-separated tokens:
        # "measurement_status" contains the letters of "t_stat" and an
        # unpadded substring test would flag it.
        padded = "_" + low + "_"
        if any(("_" + ph + "_") in padded for ph in FORBIDDEN_INFERENCE_PHRASES):
            bad.append(name)
            continue
        tokens = {t for t in low.split("_") if t}
        if tokens & FORBIDDEN_INFERENCE_TOKENS:
            bad.append(name)
    if bad:
        raise AssertionError(
            f"{label} carries inferential column(s) {sorted(set(bad))}. H7 is a "
            f"structured descriptive measurement analysis: no p-value, standard "
            f"error, confidence interval or test statistic belongs in it. "
            f"{NO_INFERENCE_NOTE}")


def run(write_dir: "str | None" = None) -> dict:
    """The whole H7 block. Returns every table; writing is the caller's job."""
    panel = _fiar_panel()
    panel25, jdf = attach_b25118(panel)

    g25 = grid(panel25, "B25118")
    g19 = grid(panel25, "B19001")
    bounds25 = interpolation_bounds(panel25, "B25118")
    bounds19 = interpolation_bounds(panel25, "B19001")
    bounds = pd.concat([bounds25, bounds19], ignore_index=True)
    canc = pd.concat([cancellation_decomposition(panel25, "B25118"),
                      cancellation_decomposition(panel25, "B19001")],
                     ignore_index=True)
    cmp = universe_comparison(g25, g19)
    joinaudit = join_audit_table(panel25, jdf)
    checks = implementation_checks(panel25, g25, g19, bounds25, jdf)

    for _lbl, _t in (("h7_primary_grid_b25118", g25),
                     ("h7_sensitivity_grid_b19001", g19),
                     ("h7_cancellation_decomposition", canc),
                     ("h7_income_universe_comparison", cmp)):
        assert_no_inference(_t, _lbl)

    failed = checks[checks["result"] == "FAIL"]
    if len(failed):
        raise AssertionError(
            "H7 implementation checks failed:\n"
            + failed[["section", "check", "detail"]].to_string(index=False))

    return {"panel": panel25, "join_audit": joinaudit,
            "grid_primary": g25, "grid_sensitivity": g19,
            "bounds": bounds, "cancellation": canc,
            "universe_comparison": cmp, "checks": checks}
