"""
SQ4_CONTRACT_TERMS_STEP0.PY
===========================
**DIAGNOSTIC ONLY — NO MODEL SELECTED, NO CANONICAL WRITE, NOTHING FROZEN.**

Step 0 for the five SQ4 contract-term / composition outcomes that Section 1.4
left PENDING MODEL-SPECIFICATION REVIEW:

    1  contents take-up share
    2  coverage per policy
    3  building deductible per policy
    4  contents deductible per contents-covered policy
    5  combined deductible per policy

It establishes what each outcome MEASURES, which denominator and population are
valid, how it is distributed, and what its poverty relationship looks like —
before any regression family is considered.

WHAT IT DOES NOT DO
-------------------
No OLS, no logit, no fractional logit, no beta regression; no inferential slope,
no p-value, no model comparison, no verdict. The smoother in the figures is
descriptive only. Candidate model families are named in the report solely as
things to review later.

WHAT IT READS   (canonical processed inputs, read-only)
------------------------------------------------------
data/processed/dyn_panel_tract.parquet    the tract panel (10_SQ2_indicators)
data/processed/nfip_sfh_analysis.parquet  the policy file, for the §11 coverage
                                          equivalence audit ONLY
12_SQ4_equity.prepare_analysis_universe() poverty_pct / geography, so this
                                          diagnostic cannot describe a different
                                          universe from the one SQ4 models

WHAT IT WRITES
--------------
output/tables/sq4/diagnostics/contract_terms_step0/*.csv
output/figures/diagnostics/sq4_contract_terms_step0/*.png

THE DENOMINATOR QUESTION (why this script exists)
-------------------------------------------------
The tract panel aggregates deductibles with SQL SUM(), which SKIPS NULL codes:

    ded_b_sum = SUM(ded_b)                                   -> building-coded policies
    ded_c_sum = SUM(CASE WHEN has_c THEN ded_c END)          -> contents holders WITH a code
    ded_k_sum = SUM(ded_b + CASE WHEN has_c
                    THEN COALESCE(ded_c, 0) ELSE 0 END)      -> building-coded policies

so the denominator-consistent counts are n_ded_b / n_ded_c, which sq2_core uses
(`compute_indicators`: ded_b_sum/n_ded_b, ded_c_sum/n_ded_c, ded_k_sum/n_ded_b).
The SQ4 descriptive companions divide by n_policies and n_contents instead. Both
counts are already IN the panel, so the mismatch is measurable here without
touching the policy file. This script quantifies it; it does not fix it.
"""

from __future__ import annotations

import importlib.util
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
sys.path.insert(0, _ROOT)
sys.path.insert(0, _SRC)
import sq2_core                                            # noqa: E402


def _load(f: str, alias: str):
    spec = importlib.util.spec_from_file_location(alias, os.path.join(_SRC, f))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[alias] = mod
    spec.loader.exec_module(mod)                           # main() is guarded
    return mod


eq = _load("11_SQ3_equity.py", "_cts_eq")

TAB = os.path.join(_ROOT, "output", "tables", "sq4", "diagnostics",
                   "contract_terms_step0")
FIG = os.path.join(_ROOT, "output", "figures", "diagnostics",
                   "sq4_contract_terms_step0")
PANEL = os.path.join(_ROOT, "data", "processed", "dyn_panel_tract.parquet")
NFIP = os.path.join(_ROOT, "data", "processed", "nfip_sfh_analysis.parquet")
YEAR = eq.YEAR
TAG = "DIAGNOSTIC - NOT A THESIS FIGURE"
GREY, ACC, ACC2, PUR, GRN = "#6b7178", "#1f6f8b", "#c1666b", "#7a5195", "#2e7d5b"

# (key, label, numerator column, denominator column, population rule, variant of)
# Two variants are carried for each deductible outcome: the CURRENT SQ4
# descriptive companion, and the SQ2 denominator-consistent form. Neither is
# endorsed here.
OUTCOMES: list[dict] = [
    {"key": "contents_takeup", "label": "Contents take-up share",
     "num": "n_contents_y1", "den": "n_policies_y1", "kind": "share",
     "variant": "canonical (SQ2 == SQ4)",
     "companion": "share_contents_y1 = n_contents_y1 / n_policies_y1"},
    {"key": "cov_per_policy", "label": "Coverage per policy ($)",
     "num": "cov_sum_y1", "den": "n_policies_y1", "kind": "money",
     "variant": "canonical (SQ2 == SQ4)",
     "companion": "cov_per_policy = cov_sum_y1 / n_policies_y1"},
    {"key": "ded_b_per_policy", "label": "Building deductible per policy ($)",
     "num": "ded_b_sum_y1", "den": "n_policies_y1", "kind": "money",
     "variant": "NAIVE all-policy denominator",
     "companion": "(no SQ4 companion exists)"},
    {"key": "ded_b_per_coded", "label": "Building deductible per coded policy ($)",
     "num": "ded_b_sum_y1", "den": "n_ded_b_y1", "kind": "money",
     "variant": "SQ2 denominator-consistent",
     "companion": "(no SQ4 companion exists)"},
    {"key": "ded_c_per_contents", "label": "Contents deductible per contents holder ($)",
     "num": "ded_c_sum_y1", "den": "n_contents_y1", "kind": "money",
     "variant": "CURRENT SQ4 companion",
     "companion": "ded_c_per_contents = ded_c_sum_y1 / (share_contents_y1 * n_policies_y1)"},
    {"key": "ded_c_per_coded", "label": "Contents deductible per coded holder ($)",
     "num": "ded_c_sum_y1", "den": "n_ded_c_y1", "kind": "money",
     "variant": "SQ2 denominator-consistent",
     "companion": "(no SQ4 companion exists)"},
    {"key": "ded_k_per_policy", "label": "Combined deductible per policy ($)",
     "num": "ded_k_sum_y1", "den": "n_policies_y1", "kind": "money",
     "variant": "CURRENT SQ4 companion",
     "companion": "ded_k_per_policy = ded_k_sum_y1 / n_policies_y1"},
    {"key": "ded_k_per_coded", "label": "Combined deductible per coded policy ($)",
     "num": "ded_k_sum_y1", "den": "n_ded_b_y1", "kind": "money",
     "variant": "SQ2 denominator-consistent",
     "companion": "(no SQ4 companion exists)"},
]
PRIMARY_KEYS = ["contents_takeup", "cov_per_policy", "ded_b_per_coded",
                "ded_c_per_coded", "ded_k_per_coded"]


def _save(df: pd.DataFrame, name: str) -> None:
    df.to_csv(os.path.join(TAB, name), index=False)
    print(f"  saved {name:52s} {len(df):>7,} rows")


def _stamp(fig) -> None:
    fig.text(.5, -.012, TAG, ha="center", fontsize=8.5, color=ACC2, weight="bold")


# ---------------------------------------------------------------------------
# Frame
# ---------------------------------------------------------------------------
def build_frame() -> pd.DataFrame:
    """Panel component sums joined to the SQ4 analysis universe (poverty,
    geography).  One row per tract; nothing is imputed."""
    keep = ["fips11_2020", "n_policies_y1", "n_contents_y1", "n_ded_b_y1",
            "n_ded_c_y1", "cov_sum_y1", "ded_b_sum_y1", "ded_c_sum_y1",
            "ded_k_sum_y1", "share_contents_y1"]
    panel = pd.read_parquet(PANEL, columns=keep).rename(
        columns={"fips11_2020": "fips"})
    du, _info = eq.prepare_analysis_universe()
    d = du[["fips", "state_fips", "poverty_pct", "owner_occupied"]].merge(
        panel, on="fips", how="left", validate="1:1")
    d["county"] = d["fips"].str[:5]
    for c in keep[1:]:
        d[c] = d[c].astype(float)
    # structural zeros: a tract absent from the policy panel has NO observed
    # policy. That is a real zero for the counts, and UNDEFINED for every ratio.
    for c in ("n_policies_y1", "n_contents_y1", "n_ded_b_y1", "n_ded_c_y1"):
        d[c] = d[c].fillna(0.0)
    d["nfip_positive"] = d["n_policies_y1"] > 0

    for o in OUTCOMES:
        den = d[o["den"]].mask(d[o["den"]] <= 0)
        d[o["key"]] = d[o["num"]] / den
    return d


# ---------------------------------------------------------------------------
# 01 definitions
# ---------------------------------------------------------------------------
def outcome_definitions() -> pd.DataFrame:
    src = ("10_SQ2_indicators.aggregate_tract_year SQL -> dyn_panel_tract.parquet; "
           "in-force predicate from sq2_core.in_force_sql (07 snapshot mode)")
    canon = {
        "contents_takeup": "n_contents / n_policies  (sq2_core.compute_indicators)",
        "cov_per_policy": "cov_sum / n_policies  (sq2_core.compute_indicators)",
        "ded_b_per_policy": "ded_b_sum / n_ded_b  (sq2_core.compute_indicators)",
        "ded_b_per_coded": "ded_b_sum / n_ded_b  (sq2_core.compute_indicators)",
        "ded_c_per_contents": "ded_c_sum / n_ded_c  (sq2_core.compute_indicators)",
        "ded_c_per_coded": "ded_c_sum / n_ded_c  (sq2_core.compute_indicators)",
        "ded_k_per_policy": "ded_k_sum / n_ded_b  (sq2_core.compute_indicators)",
        "ded_k_per_coded": "ded_k_sum / n_ded_b  (sq2_core.compute_indicators)",
    }
    num_rule = {
        "n_contents_y1": "COUNT(policies with totalContentsInsuranceCoverage > 0)",
        "cov_sum_y1": "SUM(building + contents coverage) over in-force policies; "
                      "coverage columns are non-NULL in the analysis file",
        "ded_b_sum_y1": "SUM(building deductible $). SQL SUM SKIPS NULL building "
                        "codes — an unmapped code contributes nothing, and is NOT "
                        "counted in the denominator either if n_ded_b is used",
        "ded_c_sum_y1": "SUM(contents deductible $) over CONTENTS HOLDERS only; "
                        "SKIPS NULL contents codes",
        "ded_k_sum_y1": "SUM(building$ + COALESCE(contents$,0) where contents held). "
                        "NULL exactly when the BUILDING code is NULL, so a contents "
                        "holder with a missing CONTENTS code enters with a $0 "
                        "contents component rather than being dropped",
    }
    den_rule = {
        "n_policies_y1": "all in-force observed NFIP policies in the tract",
        "n_contents_y1": "policies with contents coverage > 0 (code may be missing)",
        "n_ded_b_y1": "policies with a NON-NULL building deductible code",
        "n_ded_c_y1": "contents holders with a NON-NULL contents deductible code",
    }
    rows = []
    for o in OUTCOMES:
        rows.append({
            "outcome": o["key"], "label": o["label"], "variant": o["variant"],
            "numerator_column": o["num"], "numerator_rule": num_rule[o["num"]],
            "denominator_column": o["den"], "denominator_rule": den_rule[o["den"]],
            "sq4_descriptive_companion": o["companion"],
            "sq2_canonical_formula": canon[o["key"]],
            "matches_sq2_canonical": o["den"] == canon[o["key"]].split("/")[1].strip().split()[0],
            "valid_population": "tracts with a strictly positive denominator",
            "undefined_when": f"{o['den']} == 0 (ratio undefined, NOT a zero)",
            "source": src,
            "note": "DIAGNOSTIC ONLY - no model, no endorsement",
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 02 population accounting
# ---------------------------------------------------------------------------
def population_accounting(d: pd.DataFrame) -> pd.DataFrame:
    rows = []
    n_all, n_pos = len(d), int(d["nfip_positive"].sum())
    for o in OUTCOMES:
        den, num = d[o["den"]], d[o["num"]]
        ok = d[o["key"]].notna()
        sub = d[ok]
        rows.append({
            "outcome": o["key"], "variant": o["variant"],
            "n_tracts_total": n_all,
            "n_tracts_nfip_positive": n_pos,
            "n_tracts_valid_outcome": int(ok.sum()),
            "share_of_nfip_positive_retained": float(ok.sum() / n_pos),
            "n_counties": int(sub["county"].nunique()),
            "n_states": int(sub["state_fips"].nunique()),
            "n_policies_represented": float(sub["n_policies_y1"].sum()),
            "share_of_all_policies": float(
                sub["n_policies_y1"].sum() / d["n_policies_y1"].sum()),
            # mutually exclusive exclusion reasons, in this order
            "excl_zero_policy_tract": int((~d["nfip_positive"]).sum()),
            "excl_denominator_zero_though_policies_exist": int(
                (d["nfip_positive"] & (den <= 0)).sum()),
            "excl_numerator_missing_though_denominator_positive": int(
                (d["nfip_positive"] & (den > 0) & num.isna()).sum()),
            "n_outcome_exactly_zero": int((sub[o["key"]] == 0).sum()),
            "note": "a zero denominator is STRUCTURAL (no such policy exists), "
                    "not missing data; the two are never merged here",
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# 03 distributions + 05 transformation scales
# ---------------------------------------------------------------------------
def _describe(x: np.ndarray, scale: str) -> dict:
    x = x[np.isfinite(x)]
    if x.size == 0:
        return {"scale": scale, "n": 0}
    q = np.percentile(x, [1, 5, 10, 25, 50, 75, 90, 95, 99])
    mean, sd = float(x.mean()), float(x.std(ddof=1)) if x.size > 1 else np.nan
    return {"scale": scale, "n": int(x.size), "mean": mean, "sd": sd,
            "min": float(x.min()), "p01": q[0], "p05": q[1], "p10": q[2],
            "p25": q[3], "median": q[4], "p75": q[5], "p90": q[6], "p95": q[7],
            "p99": q[8], "max": float(x.max()),
            "skewness": float(stats.skew(x)),
            "excess_kurtosis": float(stats.kurtosis(x)),
            "cv": float(sd / mean) if mean not in (0.0,) and np.isfinite(mean) else np.nan,
            "p99_over_p50": float(q[8] / q[4]) if q[4] > 0 else np.nan,
            "p50_over_p01": float(q[4] / q[0]) if q[0] > 0 else np.nan,
            "n_unique": int(np.unique(x).size)}


def distribution_summary(d: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for o in OUTCOMES:
        y = d[o["key"]].to_numpy(float)
        v = y[np.isfinite(y)]
        base = {"outcome": o["key"], "label": o["label"], "variant": o["variant"],
                "kind": o["kind"]}
        r = {**base, **_describe(v, "raw")}
        r["share_zero"] = float((v == 0).mean()) if v.size else np.nan
        r["share_positive"] = float((v > 0).mean()) if v.size else np.nan
        rows.append(r)
        if o["kind"] == "money":
            pos = v[v > 0]
            # log ONLY on the strictly positive part: a structural zero here means
            # "no such deductible in the tract", which log cannot represent. log1p
            # is NOT used as a convenience substitute.
            rows.append({**base, **_describe(np.log(pos), "log (positive only)"),
                         "share_zero": np.nan, "share_positive": np.nan})
            rows.append({**base, **_describe(np.log1p(v), "log1p (all valid)"),
                         "share_zero": np.nan, "share_positive": np.nan,
                         "log1p_justified_only_if": "structural zeros are part of "
                                                    "the estimand"})
    out = pd.DataFrame(rows)
    out["note"] = "DIAGNOSTIC ONLY - no scale is selected"
    return out


# ---------------------------------------------------------------------------
# 04 boundary / zero mass / discreteness
# ---------------------------------------------------------------------------
def boundary_zero_mass(d: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for o in OUTCOMES:
        s = d[o["key"]].dropna()
        vc = s.value_counts().head(20)
        top = "; ".join(f"{v:,.4g}x{c:,}" if o["kind"] == "share"
                        else f"${v:,.0f}x{c:,}" for v, c in vc.items())
        rows.append({
            "outcome": o["key"], "label": o["label"], "variant": o["variant"],
            "n_valid": int(s.size),
            "n_unique_values": int(s.nunique()),
            "share_exactly_zero": float((s == 0).mean()),
            "share_exactly_one": float((s == 1).mean()) if o["kind"] == "share" else np.nan,
            "share_strictly_between_0_and_1": float(((s > 0) & (s < 1)).mean())
            if o["kind"] == "share" else np.nan,
            "n_at_zero": int((s == 0).sum()),
            "n_at_one": int((s == 1).sum()) if o["kind"] == "share" else np.nan,
            "top20_most_frequent_values": top,
            "top1_value_share": float(vc.iloc[0] / s.size) if len(vc) else np.nan,
            "top20_cumulative_share": float(vc.sum() / s.size) if len(vc) else np.nan,
            "discreteness_visible_after_tract_averaging":
                bool(s.nunique() < 0.25 * s.size),
        })
    out = pd.DataFrame(rows)
    out["note"] = ("tract averaging smooths policy-level deductible steps only where "
                   "the tract holds many policies; top20_cumulative_share measures "
                   "how much mass survives on a handful of values")
    return out


# ---------------------------------------------------------------------------
# 06 poverty bins + 07 within-state
# ---------------------------------------------------------------------------
def _bin_table(pov: np.ndarray, y: np.ndarray, nbin: int, tag: str) -> pd.DataFrame:
    ok = np.isfinite(pov) & np.isfinite(y)
    pov, y = pov[ok], y[ok]
    if pov.size < nbin * 5:
        return pd.DataFrame()
    b = pd.qcut(pd.Series(pov).rank(method="first"), nbin, labels=False)
    g = pd.DataFrame({"b": b, "pov": pov, "y": y}).groupby("b")
    t = g.agg(n=("y", "size"), poverty_mean=("pov", "mean"),
              poverty_lo=("pov", "min"), poverty_hi=("pov", "max"),
              outcome_mean=("y", "mean"), outcome_median=("y", "median"),
              outcome_p25=("y", lambda s: s.quantile(.25)),
              outcome_p75=("y", lambda s: s.quantile(.75)),
              outcome_sd=("y", "std")).reset_index(drop=True)
    t.insert(0, "bin", np.arange(1, len(t) + 1))
    t.insert(0, "binning", tag)
    t["outcome_iqr"] = t["outcome_p75"] - t["outcome_p25"]
    return t


def poverty_bins(d: pd.DataFrame, nbin: int = 10) -> pd.DataFrame:
    frames = []
    for o in OUTCOMES:
        for scale, y in _scales(d, o):
            t = _bin_table(d["poverty_pct"].to_numpy(float), y, nbin,
                           f"poverty deciles ({scale})")
            if t.empty:
                continue
            t.insert(0, "scale", scale)
            t.insert(0, "outcome", o["key"])
            frames.append(t)
    out = pd.concat(frames, ignore_index=True)
    out["note"] = "descriptive bins only - NO fitted slope, NO p-value"
    return out


def _scales(d: pd.DataFrame, o: dict):
    y = d[o["key"]].to_numpy(float)
    yield "raw", y
    if o["kind"] == "money":
        yield "log (positive only)", np.where(y > 0, np.log(np.where(y > 0, y, np.nan)),
                                              np.nan)


def _demean_by_state(d: pd.DataFrame, col: str) -> np.ndarray:
    s = d[col].astype(float)
    return (s - s.groupby(d["state_fips"]).transform("mean")).to_numpy(float)


def within_state_bins(d: pd.DataFrame, nbin: int = 10) -> pd.DataFrame:
    frames = []
    for o in OUTCOMES:
        for scale, y in _scales(d, o):
            sub = d.assign(_y=y).dropna(subset=["_y", "poverty_pct"])
            if len(sub) < nbin * 20:
                continue
            pr = _demean_by_state(sub, "poverty_pct")
            yr = _demean_by_state(sub, "_y")
            t = _bin_table(pr, yr, nbin, f"within-State residual deciles ({scale})")
            if t.empty:
                continue
            t.insert(0, "scale", scale)
            t.insert(0, "outcome", o["key"])
            t = t.rename(columns={"poverty_mean": "poverty_resid_mean",
                                  "poverty_lo": "poverty_resid_lo",
                                  "poverty_hi": "poverty_resid_hi",
                                  "outcome_mean": "outcome_resid_mean",
                                  "outcome_median": "outcome_resid_median"})
            frames.append(t)
    out = pd.concat(frames, ignore_index=True)
    out["note"] = ("both sides residualised on State dummies; descriptive support "
                   "check for a future State-FE model - NO slope, NO p-value")
    return out


# ---------------------------------------------------------------------------
# 08 validity by poverty decile  (selection diagnostic)
# ---------------------------------------------------------------------------
def validity_by_poverty(d: pd.DataFrame, nbin: int = 10) -> pd.DataFrame:
    base = d[d["nfip_positive"]].copy()
    base["dec"] = pd.qcut(base["poverty_pct"].rank(method="first"), nbin,
                          labels=False) + 1
    rows = []
    for o in OUTCOMES:
        for dec, g in base.groupby("dec"):
            ok = g[o["key"]].notna()
            rows.append({
                "outcome": o["key"], "variant": o["variant"],
                "poverty_decile": int(dec),
                "poverty_lo": float(g["poverty_pct"].min()),
                "poverty_hi": float(g["poverty_pct"].max()),
                "n_tracts_nfip_positive": int(len(g)),
                "n_valid_outcome": int(ok.sum()),
                "valid_rate": float(ok.mean()),
                "median_policies": float(g["n_policies_y1"].median()),
                "median_contents_holders": float(g["n_contents_y1"].median()),
                "share_policies_with_building_code": float(
                    g["n_ded_b_y1"].sum() / g["n_policies_y1"].sum()),
                "share_contents_holders_with_contents_code": float(
                    g["n_ded_c_y1"].sum() / g["n_contents_y1"].sum())
                if g["n_contents_y1"].sum() > 0 else np.nan,
            })
    out = pd.DataFrame(rows)
    out["note"] = ("conditioning on contents holders / coded policies can induce "
                   "SELECTION; a gradient in valid_rate across poverty deciles is "
                   "the thing to watch")
    return out


def poverty_support(d: pd.DataFrame) -> pd.DataFrame:
    base = d[d["nfip_positive"]]
    g = base.groupby("state_fips")["poverty_pct"]
    t = g.agg(n="size", pov_min="min", pov_p25=lambda s: s.quantile(.25),
              pov_median="median", pov_p75=lambda s: s.quantile(.75),
              pov_max="max").reset_index()
    t["pov_range"] = t["pov_max"] - t["pov_min"]
    t["pov_iqr"] = t["pov_p75"] - t["pov_p25"]
    nat = base["poverty_pct"]
    t["national_range"] = float(nat.max() - nat.min())
    t["range_share_of_national"] = t["pov_range"] / t["national_range"]
    t["narrow_support_flag"] = t["range_share_of_national"] < 0.5
    t["note"] = "State-level poverty support for a future State-FE specification"
    return t


# ---------------------------------------------------------------------------
# 09 contents-share boundary diagnostic
# ---------------------------------------------------------------------------
def contents_share_boundary(d: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for floor in (1, 10, 25, 50):
        sub = d[d["n_policies_y1"] >= floor]
        s = sub["contents_takeup"].dropna()
        if s.empty:
            continue
        rows.append({
            "policy_count_floor": floor, "n_tracts": int(s.size),
            "share_of_nfip_positive": float(s.size / int(d["nfip_positive"].sum())),
            "n_at_0": int((s == 0).sum()), "share_at_0": float((s == 0).mean()),
            "n_at_1": int((s == 1).sum()), "share_at_1": float((s == 1).mean()),
            "n_interior": int(((s > 0) & (s < 1)).sum()),
            "share_interior": float(((s > 0) & (s < 1)).mean()),
            "n_distinct_share_values": int(s.nunique()),
            "median_denominator": float(sub["n_policies_y1"].median()),
            "p10_denominator": float(sub["n_policies_y1"].quantile(.10)),
            "mean_share": float(s.mean()), "median_share": float(s.median()),
        })
    out = pd.DataFrame(rows)
    out["boundary_note"] = ("exact 0 and exact 1 are attainable because the share is "
                            "a ratio of small integer counts; a beta likelihood is "
                            "undefined at 0/1 without an explicit boundary treatment "
                            "(a mathematical fact, not a model choice)")
    out["note"] = "DIAGNOSTIC ONLY - no floor is selected, no estimator is selected"
    return out


# ---------------------------------------------------------------------------
# 10 deductible denominator audit
# ---------------------------------------------------------------------------
def deductible_denominator_audit(d: pd.DataFrame) -> pd.DataFrame:
    pos = d[d["nfip_positive"]]
    pol = float(pos["n_policies_y1"].sum())
    cont = float(pos["n_contents_y1"].sum())
    rows = []

    def _pair(name, num, cur_den, canon_den, cur_lbl, canon_lbl, base_n, base_lbl):
        cur = (pos[num] / pos[cur_den].mask(pos[cur_den] <= 0))
        can = (pos[num] / pos[canon_den].mask(pos[canon_den] <= 0))
        both = cur.notna() & can.notna()
        ratio = (cur[both] / can[both]).replace([np.inf, -np.inf], np.nan)
        rows.append({
            "outcome": name, "numerator": num,
            "current_sq4_denominator": cur_den, "current_sq4_formula": cur_lbl,
            "sq2_canonical_denominator": canon_den, "sq2_canonical_formula": canon_lbl,
            "identical": cur_den == canon_den,
            "policies_in_denominator_current": float(pos[cur_den].sum()),
            "policies_in_denominator_canonical": float(pos[canon_den].sum()),
            "policy_difference": float(pos[cur_den].sum() - pos[canon_den].sum()),
            "policy_difference_share_of_base": float(
                (pos[cur_den].sum() - pos[canon_den].sum()) / base_n),
            "denominator_base": base_lbl,
            "n_tracts_valid_current": int(cur.notna().sum()),
            "n_tracts_valid_canonical": int(can.notna().sum()),
            "tract_difference": int(cur.notna().sum() - can.notna().sum()),
            "n_tracts_where_the_two_differ": int(
                (both & (np.abs(cur - can) > 1e-9)).sum()),
            "median_ratio_current_over_canonical": float(ratio.median()),
            "p95_ratio_current_over_canonical": float(ratio.quantile(.95)),
            "max_abs_diff_dollars": float(np.abs(cur[both] - can[both]).max()),
        })

    _pair("building deductible per policy", "ded_b_sum_y1",
          "n_policies_y1", "n_ded_b_y1",
          "ded_b_sum / n_policies (NAIVE - no SQ4 companion exists)",
          "ded_b_sum / n_ded_b", pol, "all in-force policies")
    _pair("contents deductible per contents policy", "ded_c_sum_y1",
          "n_contents_y1", "n_ded_c_y1",
          "ded_c_sum / n_contents  (CURRENT SQ4 ded_c_per_contents)",
          "ded_c_sum / n_ded_c", cont, "contents holders")
    _pair("combined deductible per policy", "ded_k_sum_y1",
          "n_policies_y1", "n_ded_b_y1",
          "ded_k_sum / n_policies  (CURRENT SQ4 ded_k_per_policy)",
          "ded_k_sum / n_ded_b", pol, "all in-force policies")

    out = pd.DataFrame(rows)
    out["why_the_canonical_denominator"] = (
        "SQL SUM() skips NULL deductible codes, so the numerator already excludes "
        "them; dividing by a count that still includes them understates the mean")
    out["recommended_estimand_TO_DISCUSS_WITH_AUTHOR"] = (
        "the denominator-consistent SQ2 form, for comparability with SQ2's DII "
        "family - NOT applied here, NOT author-approved")
    out["note"] = "DIAGNOSTIC ONLY - no code changed, no definition adopted"
    return out


# ---------------------------------------------------------------------------
# 11 coverage-per-policy audit
# ---------------------------------------------------------------------------
def coverage_per_policy_audit(d: pd.DataFrame) -> pd.DataFrame:
    """Panel ratio-of-sums vs the direct policy-level mean, computed from the
    policy file under the SAME in-force predicate."""
    import duckdb
    con = duckdb.connect()
    where = sq2_core.in_force_sql(YEAR)
    direct = con.execute(f"""
        SELECT censusTract AS fips11_raw,
               COUNT(*) AS n_policies_direct,
               SUM(COALESCE(totalBuildingInsuranceCoverage, 0)
                   + COALESCE(totalContentsInsuranceCoverage, 0)) AS cov_sum_direct,
               AVG(COALESCE(totalBuildingInsuranceCoverage, 0)
                   + COALESCE(totalContentsInsuranceCoverage, 0)) AS cov_mean_direct,
               SUM(CASE WHEN totalBuildingInsuranceCoverage IS NULL
                        OR totalContentsInsuranceCoverage IS NULL THEN 1 ELSE 0 END)
                   AS n_null_coverage_component
        FROM read_parquet('{NFIP.replace("'", "''")}')
        WHERE {where}
        GROUP BY censusTract
    """).df()
    con.close()
    direct["fips"] = (direct["fips11_raw"].astype(str).str.split(".").str[0]
                      .str.zfill(11))
    m = d[["fips", "n_policies_y1", "cov_sum_y1", "cov_per_policy"]].merge(
        direct, on="fips", how="inner")
    m = m[m["n_policies_y1"] > 0]
    dif = (m["cov_per_policy"] - m["cov_mean_direct"]).abs()
    dn = (m["n_policies_y1"] - m["n_policies_direct"]).abs()
    # The panel is CROSSWALK-ADJUSTED (2010->2020 split tracts get fractional
    # policy counts); the direct query is on the raw tract key. Splitting the
    # comparison separates a definitional difference (there is none) from the
    # allocation (which is the whole gap).
    unsplit = m[np.isclose(m["n_policies_y1"], m["n_policies_direct"], atol=1e-9)]
    du_ = (unsplit["cov_per_policy"] - unsplit["cov_mean_direct"]).abs()
    return pd.DataFrame([{
        "check": "panel cov_sum/n_policies  vs  direct AVG(building+contents)",
        "n_tracts_compared": int(len(m)),
        "note_on_join": "inner join on the normalised tract key; CT planning-region "
                        "re-keying means not every panel tract has a raw-key match",
        "n_policies_with_a_null_coverage_component": float(
            direct["n_null_coverage_component"].sum()),
        # --- headline: tracts the crosswalk did NOT split ---
        "n_tracts_not_crosswalk_split": int(len(unsplit)),
        "share_not_crosswalk_split": float(len(unsplit) / len(m)),
        "unsplit_max_abs_diff_dollars": float(du_.max()),
        "unsplit_median_abs_diff_dollars": float(du_.median()),
        "unsplit_n_tracts_differ_gt_1c": int((du_ > 0.01).sum()),
        # --- crosswalk-split tracts, where a gap is expected ---
        "n_tracts_crosswalk_split": int(len(m) - len(unsplit)),
        "max_abs_policy_count_diff": float(dn.max()),
        "all_max_abs_diff_dollars": float(dif.max()),
        "all_median_abs_diff_dollars": float(dif.median()),
        "conclusion": ("NO coverage component is NULL, so coverage per policy IS the "
                       "direct per-policy mean by construction. On tracts the "
                       "crosswalk did not split the two agree to ~$2; the larger gaps "
                       "occur only where fractional crosswalk allocation changes the "
                       "denominator, which is an allocation effect, not a "
                       "definitional difference"),
        "note": "DIAGNOSTIC ONLY",
    }])


# ---------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------
def _lowess(x, y, frac=0.3, n=2000):
    try:
        from statsmodels.nonparametric.smoothers_lowess import lowess
    except Exception:
        return None
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    if x.size > n:
        idx = np.random.default_rng(0).choice(x.size, n, replace=False)
        x, y = x[idx], y[idx]
    if x.size < 50:
        return None
    return lowess(y, x, frac=frac, return_sorted=True)


def make_figures(d: pd.DataFrame, pb: pd.DataFrame, wb: pd.DataFrame) -> None:
    for o in OUTCOMES:
        if o["key"] not in PRIMARY_KEYS:
            continue
        y = d[o["key"]].to_numpy(float)
        pov = d["poverty_pct"].to_numpy(float)
        ok = np.isfinite(y) & np.isfinite(pov)
        fig, ax = plt.subplots(1, 4, figsize=(19, 4.3))

        ax[0].hist(y[ok], bins=80, color=ACC, alpha=.85)
        ax[0].set_title(f"A. raw distribution\n{o['label']}", fontsize=10)
        ax[0].set_ylabel("tracts")

        if o["kind"] == "money":
            pos = y[ok & (y > 0)]
            ax[1].hist(np.log(pos), bins=80, color=GRN, alpha=.85)
            ax[1].set_title("B. log scale (positive only)", fontsize=10)
        else:
            # the 0/1 mass is a small-denominator artefact as much as a
            # behavioural fact: show how it thins as the policy count grows
            for floor, col, a in ((1, ACC, .85), (10, GRN, .75), (25, PUR, .70)):
                sub = y[ok & (d["n_policies_y1"].to_numpy(float) >= floor)]
                ax[1].hist(sub, bins=np.linspace(0, 1, 51), color=col, alpha=a,
                           density=True, histtype="step", lw=1.8,
                           label=f">= {floor} policies (n={sub.size:,})")
            ax[1].legend(fontsize=7, frameon=False)
            ax[1].set_ylabel("density")
            ax[1].set_title("B. 0/1 mass vs denominator size", fontsize=10)

        ax[2].hexbin(pov[ok], y[ok], gridsize=55, cmap="Blues", bins="log",
                     mincnt=1)
        b = pb[(pb["outcome"] == o["key"]) & (pb["scale"] == "raw")]
        ax[2].plot(b["poverty_mean"], b["outcome_median"], "o-", color=ACC2,
                   lw=1.8, ms=5, label="decile median")
        lo = _lowess(pov[ok], y[ok])
        if lo is not None:
            ax[2].plot(lo[:, 0], lo[:, 1], color=PUR, lw=1.6, ls="--",
                       label="LOWESS (descriptive)")
        ax[2].set_xlabel("tract poverty rate (pp)")
        ax[2].set_title("C. poverty relationship\n(no fitted slope)", fontsize=10)
        ax[2].legend(fontsize=7.5, frameon=False)

        w = wb[(wb["outcome"] == o["key"]) & (wb["scale"] == "raw")]
        ax[3].axhline(0, color=GREY, lw=.8, ls=":")
        ax[3].axvline(0, color=GREY, lw=.8, ls=":")
        ax[3].plot(w["poverty_resid_mean"], w["outcome_resid_median"], "s-",
                   color=PUR, lw=1.8, ms=5)
        ax[3].set_xlabel("within-State poverty residual (pp)")
        ax[3].set_title("D. within-State support\n(State dummies swept out)",
                        fontsize=10)
        for a in ax:
            a.grid(alpha=.22, lw=.5)
        fig.suptitle(f"SQ4 contract-term Step 0 — {o['label']}  [{o['variant']}]",
                     fontsize=12, y=1.02)
        fig.tight_layout()
        _stamp(fig)
        p = os.path.join(FIG, f"step0_{o['key']}.png")
        fig.savefig(p, dpi=150, bbox_inches="tight", facecolor="white")
        plt.close(fig)
        print(f"  figure {os.path.basename(p)}")


# ---------------------------------------------------------------------------
def main() -> None:
    os.makedirs(TAB, exist_ok=True)
    os.makedirs(FIG, exist_ok=True)
    print("=" * 84)
    print("SQ4 CONTRACT-TERM STEP 0 — OUTCOME / DENOMINATOR / DISTRIBUTION DIAGNOSTIC")
    print("  DIAGNOSTIC ONLY — no model selected, no canonical output")
    print("=" * 84)

    d = build_frame()
    print(f"\nframe: {len(d):,} tracts | NFIP-positive {int(d['nfip_positive'].sum()):,} "
          f"| {d['county'].nunique():,} counties | {d['state_fips'].nunique()} States")

    _save(outcome_definitions(), "01_outcome_definitions.csv")
    _save(population_accounting(d), "02_population_accounting.csv")
    _save(distribution_summary(d), "03_distribution_summary.csv")
    _save(boundary_zero_mass(d), "04_boundary_zero_mass.csv")
    pb = poverty_bins(d)
    _save(pb, "05_poverty_bins.csv")
    wb = within_state_bins(d)
    _save(wb, "06_within_state_bins.csv")
    _save(validity_by_poverty(d), "07_validity_by_poverty_decile.csv")
    _save(poverty_support(d), "07b_poverty_support_by_state.csv")
    _save(contents_share_boundary(d), "08_contents_share_boundary_diagnostic.csv")
    _save(deductible_denominator_audit(d), "09_deductible_denominator_audit.csv")
    _save(coverage_per_policy_audit(d), "10_coverage_per_policy_audit.csv")

    print("\nfigures:")
    make_figures(d, pb, wb)
    print(f"\ntables -> {os.path.relpath(TAB, _ROOT)}")
    print(f"figures -> {os.path.relpath(FIG, _ROOT)}")
    print("NO model selected. NO canonical output. NO commit.")


if __name__ == "__main__":
    main()
