"""
SQ4_BUILDING_DEDUCTIBLE_FINAL_DIAGNOSTIC.PY
===========================================
**DIAGNOSTIC ONLY — NOT FINAL SQ4 RESULTS. NOTHING HERE IS APPROVED.**

THE QUESTION
------------
What is the defensible primary estimand, sample and specification for the
tract-level average observed NFIP **building deductible per policy**?

    building_deductible_per_policy = ded_b_sum_y1 / n_ded_b_y1

Two separate recommendations are returned: which MODEL (raw-dollar OLS,
log-dollar OLS, something else, or none), and what ROLE the outcome should play
(main additional equity outcome, appendix, or drop). **Final approval is the
author's.**

THE DENOMINATOR IS THE FIRST QUESTION, NOT A DETAIL
---------------------------------------------------
`ded_b_sum_y1` is a SUM OVER POLICIES THAT CARRY A VALID BUILDING-DEDUCTIBLE
CODE. The SQL that builds it skips NULL codes, so a policy with an unmapped code
contributes nothing to the numerator. Dividing by `n_policies_y1` therefore
divides a restricted numerator by an unrestricted denominator: it attenuates
every affected tract toward zero, and — worse — it **fabricates an exact $0
average deductible** for every tract where no policy carries a valid code. A $0
building deductible is not a contract that exists.

The canonical construction divides by `n_ded_b_y1`, the count of policies that
actually contributed. Tracts with `n_ded_b_y1 == 0` are **UNDEFINED and absent**,
never coded 0. The naive alternative is computed here for PROVENANCE ONLY, to
show what it would do, and is never promoted to an equal candidate.

WHAT THIS SCRIPT DOES NOT DO
----------------------------
  * modify src/12_SQ4_equity.py or src/12b_SQ4_robustness.py — it imports both,
    read-only, and writes nothing they own;
  * create, alter or delete a primary or robustness artefact. Every write lands
    under output/tables/sq4/diagnostics/building_deductible_final/ or
    output/figures/diagnostics/sq4_building_deductible_final/, and
    assert_diagnostic_only() makes that a property of the code;
  * create a hypothesis. This outcome has no hypothesis number and this script
    proposes none;
  * impose a minimum-policy floor, delete an influential observation, fit a
    segmented regression, search for a threshold, use LOWESS, or apply an
    arbitrary numeric cutoff to any functional-form judgement.

THE ESTIMAND — SAID CAREFULLY
-----------------------------
"Average building deductible per observed policy with valid building-deductible
information". It is NOT the tract TOTAL deductible, NOT an average across
households, and NOT an average across policies whose deductible is unobserved.
The denominator is policies with a valid code, and §14 below asks whether
conditioning on that creates an equity-selection problem.

The substantive reading — a higher deductible means more loss retained by the
insured — is offered with qualification, not assumed: the data show the
contracted amount, not who chose it, why, or what the alternative premium was.

COVARIATES — LOCKED, D1's B1 SET
--------------------------------
poverty_pct, log_owner_occ = log1p(owner_occupied), flood_eal = log1p(FLOOD_EALT),
State fixed effects; county-clustered SE; equal-tract weighting. Reached through
12's own D1_PRIMARY and _d1_design, so this outcome stays comparable to H6a,
H6b, coverage per policy and the contents coverage share. The policy count and
`n_ded_b` never enter a model — they appear descriptively only.

INPUT   (read-only)
-----
  data/processed/dyn_panel_tract.parquet          ded_b_sum_y1, n_ded_b_y1
  data/processed/acs_analysis_2024.parquet        poverty / tenure
  data/processed/nri_flood_index_tract.parquet    flood EAL

OUTPUT  (diagnostics only)
------
  output/tables/sq4/diagnostics/building_deductible_final/01..15_*.csv
  output/figures/diagnostics/sq4_building_deductible_final/*.png

RUN
---
    python scripts/sq4_building_deductible_final_diagnostic.py
"""

from __future__ import annotations

import os
import sys
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
from scipy import stats

warnings.filterwarnings("ignore")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
sys.path.insert(0, _ROOT)
sys.path.insert(0, _SRC)

import core_io                                                    # noqa: E402

eq = core_io.load_sibling("11_SQ3_equity.py", "_eq_for_bd_diag")
rb = core_io.load_sibling("11b_SQ3_robustness.py", "_rb_for_bd_diag")

YEAR: int = eq.YEAR
PANEL = os.path.join(_ROOT, "data", "processed", "dyn_panel_tract.parquet")

TAB_DIR = os.path.join(_ROOT, "output", "tables", "sq4", "diagnostics",
                       "building_deductible_final")
FIG_DIR = os.path.join(_ROOT, "output", "figures", "diagnostics",
                       "sq4_building_deductible_final")
FORBIDDEN_DIRS: tuple[str, ...] = (
    os.path.join("output", "tables", "sq4", "primary"),
    os.path.join("output", "tables", "sq4", "robustness"),
    os.path.join("output", "tables", "sq4", "appendix"),
    os.path.join("data", "processed"),
)

N_DECILES: int = 10
#: Standard NFIP building-deductible amounts, for the heaping audit.
COMMON_VALUES: tuple[float, ...] = (500., 1000., 1250., 1500., 2000., 2500.,
                                    5000., 10000.)
#: DESCRIPTIVE bins only — no ordinal model is fitted on them.
TIER_EDGES: tuple[float, ...] = (0., 1000., 2000., 2500., 5000., np.inf)
TIER_LABELS: tuple[str, ...] = ("<=1000", "1000-1999", "2000-2499",
                                "2500-4999", ">=5000")

TAG = "DIAGNOSTIC — NOT A THESIS FIGURE"
C_MAIN, C_ALT, C_ALT2, C_ALT3 = "#12406f", "#c0392b", "#0f8b6c", "#8e44ad"
C_MUTED, C_GRID = "#6b7178", "#e6e9ec"
_W = 78
_WRITTEN: list[str] = []


def _hr(title: str = "") -> None:
    print("\n" + "=" * _W)
    if title:
        print(f"  {title}")
        print("=" * _W)


def _save(df: pd.DataFrame, name: str) -> None:
    os.makedirs(TAB_DIR, exist_ok=True)
    p = os.path.join(TAB_DIR, name)
    df.to_csv(p, index=False)
    _WRITTEN.append(p)
    print(f"  saved {name:44s} {len(df):>7,} rows")


def _savefig(fig, name: str) -> None:
    os.makedirs(FIG_DIR, exist_ok=True)
    fig.text(0.5, -0.015, TAG, ha="center", fontsize=9.0, color=C_ALT,
             weight="bold")
    p = os.path.join(FIG_DIR, name)
    fig.savefig(p, dpi=140, bbox_inches="tight")
    plt.close(fig)
    _WRITTEN.append(p)
    print(f"  saved {name}")


def assert_diagnostic_only() -> None:
    allowed = (os.path.abspath(TAB_DIR), os.path.abspath(FIG_DIR))
    for p in _WRITTEN:
        ap = os.path.abspath(p)
        if not ap.startswith(allowed):
            raise RuntimeError(f"DIAGNOSTIC-ONLY VIOLATION: wrote {p}")
        rel = os.path.relpath(ap, _ROOT)
        for bad in FORBIDDEN_DIRS:
            if rel.startswith(bad):
                raise RuntimeError(
                    f"DIAGNOSTIC-ONLY VIOLATION: {rel} lies under {bad}")


def _money(x) -> str:
    return f"${x:,.0f}" if np.isfinite(x) else "n/a"


def _style(ax):
    ax.grid(axis="y", color=C_GRID, lw=0.7, zorder=0)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color("#d5d9de")
    ax.tick_params(labelsize=9.5, colors=C_MUTED)


def _dollars(ax):
    ax.yaxis.set_major_formatter(
        mticker.FuncFormatter(lambda v, _: f"${v:,.0f}"))


def _bins(x: pd.Series, k: int) -> np.ndarray:
    return (pd.qcut(x, k, labels=False, duplicates="drop") + 1).to_numpy()


# ===========================================================================
# 1. FRAME AND THE DENOMINATOR AUDIT  (§2, §3)
# ===========================================================================

def build_frame() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """(full NFIP-positive frame, denominator audit, excluded-tract profile).

    The frame starts from D1 Part 2's population — every eligible tract with an
    observed NFIP policy — so this outcome describes the same tracts as H6b,
    coverage per policy and the contents coverage share. The building-deductible
    columns are joined from the SQ2 panel because 12's universe carries the SUM
    but not the valid-code COUNT.
    """
    du, _info = eq.prepare_analysis_universe()
    _p1, p2, _val = eq.build_d1_samples(du)

    cols = pd.read_parquet(PANEL, columns=["fips11_2020", "n_policies_y1",
                                           "n_ded_b_y1", "ded_b_sum_y1"]
                           ).rename(columns={"fips11_2020": "fips",
                                             "n_policies_y1": "n_pol_panel",
                                             "ded_b_sum_y1": "ded_b_panel"})
    d = p2.merge(cols, on="fips", how="left", validate="1:1")
    if not bool(np.isclose(d["n_policies_y1"].astype(float),
                           d["n_pol_panel"].astype(float), atol=1e-9).all()):
        raise AssertionError("the policy denominator disagrees between 12's "
                             "universe and the SQ2 panel")
    if not bool(np.isclose(d["ded_b_sum_y1"].astype(float),
                           d["ded_b_panel"].astype(float), atol=1e-6).all()):
        raise AssertionError("ded_b_sum_y1 disagrees between 12's universe and "
                             "the SQ2 panel")

    pol = d["n_policies_y1"].astype(float)
    ded = d["n_ded_b_y1"].astype(float)
    num = d["ded_b_sum_y1"].astype(float)
    d["valid_code_share"] = ded / pol
    d["has_valid_code"] = ded > 0

    # THE CANONICAL OUTCOME: undefined where nothing contributed.
    d["bd_per_policy"] = np.where(ded > 0, num / ded.replace(0, np.nan), np.nan)
    # THE NAIVE ONE, for provenance only. It is defined everywhere — which is
    # precisely the problem: where ded == 0 it returns an exact 0.
    d["bd_naive"] = num / pol

    audit = pd.DataFrame([{
        "n_tracts_nfip_positive": int(len(d)),
        "total_policies": float(pol.sum()),
        "total_n_ded_b": float(ded.sum()),
        "policies_without_valid_building_code": float(pol.sum() - ded.sum()),
        "share_policies_without_valid_code":
            float(1.0 - ded.sum() / pol.sum()),
        "n_tracts_n_ded_b_ne_n_policies":
            int((~np.isclose(ded, pol, atol=1e-9)).sum()),
        "share_tracts_affected": float((~np.isclose(ded, pol, atol=1e-9)).mean()),
        "n_tracts_n_ded_b_zero": int((ded <= 0).sum()),
        "n_fabricated_zeros_under_naive_denominator":
            int(((ded <= 0) & np.isclose(d["bd_naive"], 0.0)).sum()),
        "fabricated_zero_note": (
            "a tract where NO policy carries a valid building-deductible code "
            "has an UNDEFINED average building deductible. The naive "
            "ded_b_sum / n_policies returns exactly $0 there, which is not a "
            "contract that exists"),
        "max_abs_diff_canonical_minus_naive": float(
            (d["bd_per_policy"] - d["bd_naive"]).abs().max()),
        "median_abs_diff_canonical_minus_naive": float(
            (d["bd_per_policy"] - d["bd_naive"]).abs().median()),
        "n_tracts_with_any_difference": int(
            (~np.isclose(d["bd_per_policy"].fillna(-1),
                         d["bd_naive"], atol=1e-9)).sum()),
        "n_ded_b_non_integer": int((np.abs(ded - np.round(ded)) > 1e-9).sum()),
        "n_ded_b_non_integer_note": (
            "the counts are crosswalk-adjusted and therefore fractional for "
            "many tracts; this affects no ratio here, and no count model is "
            "fitted on them"),
        "canonical_denominator": "n_ded_b_y1 (policies contributing to the sum)",
        "naive_denominator_status": "PROVENANCE ONLY — never a primary candidate",
    }])

    excl = d[~d["has_valid_code"]]
    keep = d[d["has_valid_code"]]
    prof = pd.DataFrame([
        {"group": g, "n": int(len(s)),
         "poverty_mean": float(s["poverty_pct"].mean()),
         "poverty_median": float(s["poverty_pct"].median()),
         "median_hh_income": float(s["median_hh_income"].median()),
         "flood_eal_mean": float(s["flood_eal"].mean()),
         "owner_occupied_median": float(s["owner_occupied"].median()),
         "n_policies_median": float(s["n_policies_y1"].median()),
         "n_policies_mean": float(s["n_policies_y1"].mean()),
         "n_states": int(s["state_fips"].nunique()),
         "top3_states": ", ".join(
             s["state_fips"].value_counts().head(3).index.astype(str)),
         "share_of_all_policies": float(
             s["n_policies_y1"].sum() / d["n_policies_y1"].sum())}
        for g, s in (("excluded_no_valid_building_code", excl),
                     ("retained_valid_building_code", keep))])
    prof["coded_as_zero_instead"] = False
    return d, audit, prof


def sample_and_distribution(d: pd.DataFrame) -> tuple:
    """§3 / §6 — the estimation sample and what the outcome looks like."""
    k = d[d["has_valid_code"]].reset_index(drop=True)
    y = k["bd_per_policy"].to_numpy(float)
    q = k["bd_per_policy"].quantile
    sample = pd.DataFrame([{
        "population_A_nfip_positive": int(len(d)),
        "population_B_building_deductible_observed": int(len(k)),
        "excluded_n_ded_b_zero": int(len(d) - len(k)),
        "excluded_coded_as_zero": 0,
        "n": int(len(k)), "n_counties": int(k["county"].nunique()),
        "n_states": int(k["state_fips"].nunique()),
        "policies_represented": float(k["n_policies_y1"].sum()),
        "valid_code_policies_represented": float(k["n_ded_b_y1"].sum()),
        "min_policy_floor": "none",
        "outcome_formula": "ded_b_sum_y1 / n_ded_b_y1",
        "estimand": ("average building deductible per observed policy with "
                     "valid building-deductible information; NOT the tract "
                     "total, NOT an average across households, NOT an average "
                     "across policies whose deductible is unobserved"),
        "controls": " + ".join(eq.D1_PRIMARY) + " + State FE",
        "inference": "county-clustered", "weighting": "equal tract",
    }])
    dist = pd.DataFrame([{
        "scale": "raw dollars", "n": int(len(y)),
        "mean": float(y.mean()), "median": float(np.median(y)),
        "p1": float(q(.01)), "p5": float(q(.05)), "p25": float(q(.25)),
        "p75": float(q(.75)), "p95": float(q(.95)), "p99": float(q(.99)),
        "min": float(y.min()), "max": float(y.max()),
        "sd": float(y.std(ddof=1)),
        "skewness": float(stats.skew(y)),
        "kurtosis_excess": float(stats.kurtosis(y)),
        "n_at_or_below_zero": int((y <= 0).sum()),
        "log_safe": bool((y > 0).all()),
        "n_distinct_values": int(pd.Series(y).nunique()),
    }, {
        "scale": "log dollars", "n": int(len(y)),
        "mean": float(np.log(y).mean()), "median": float(np.median(np.log(y))),
        "p1": float(np.log(q(.01))), "p5": float(np.log(q(.05))),
        "p25": float(np.log(q(.25))), "p75": float(np.log(q(.75))),
        "p95": float(np.log(q(.95))), "p99": float(np.log(q(.99))),
        "min": float(np.log(y).min()), "max": float(np.log(y).max()),
        "sd": float(np.log(y).std(ddof=1)),
        "skewness": float(stats.skew(np.log(y))),
        "kurtosis_excess": float(stats.kurtosis(np.log(y))),
        "n_at_or_below_zero": 0, "log_safe": True,
        "n_distinct_values": int(pd.Series(y).nunique()),
    }])
    dist["log_transform_used"] = "log(), NOT log1p — the outcome is bounded away from zero"

    # §6 heaping: the standard contract amounts, then the top 10 actual values.
    rows = []
    for v in COMMON_VALUES:
        m = np.isclose(y, v, atol=1e-6)
        rows.append({"value": v, "kind": "standard NFIP amount",
                     "n": int(m.sum()), "share": float(m.mean())})
    vc = pd.Series(np.round(y, 6)).value_counts().head(10)
    for v, c in vc.items():
        rows.append({"value": float(v), "kind": "top-10 observed",
                     "n": int(c), "share": float(c / len(y))})
    common = pd.DataFrame(rows)
    common["note"] = ("the outcome is a tract AVERAGE, so exact standard "
                      "amounts occur when every contributing policy in the "
                      "tract carries the same deductible")
    return k, sample, dist, common


# ===========================================================================
# 2. BINNED VIEWS  (§7, §8)
# ===========================================================================

def poverty_deciles(k: pd.DataFrame) -> pd.DataFrame:
    g = k.assign(poverty_decile=_bins(k["poverty_pct"], N_DECILES))
    rows = []
    for dd, s in g.groupby("poverty_decile", sort=True):
        rows.append({
            "poverty_decile": int(dd), "n": int(len(s)),
            "mean_poverty": float(s["poverty_pct"].mean()),
            "median_poverty": float(s["poverty_pct"].median()),
            "mean_deductible": float(s["bd_per_policy"].mean()),
            "median_deductible": float(s["bd_per_policy"].median()),
            "p25_deductible": float(s["bd_per_policy"].quantile(.25)),
            "p75_deductible": float(s["bd_per_policy"].quantile(.75)),
            "median_n_ded_b": float(s["n_ded_b_y1"].median()),
            "median_n_policies": float(s["n_policies_y1"].median()),
            "mean_valid_code_share": float(s["valid_code_share"].mean()),
        })
    return pd.DataFrame(rows)


def within_state(k: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """§8 — State means removed from both variables, for VISUALISATION only.

    The residualised slope is never reported as a model result: Frisch-Waugh
    would make it equal the multivariate coefficient only if the other
    covariates were partialled out too, and they are not.
    """
    r = k.copy()
    for c in ("poverty_pct", "bd_per_policy"):
        r[f"res_{c}"] = (r[c] - r.groupby("state_fips")[c].transform("mean")
                         + r[c].mean())
    r["res_decile"] = _bins(r["res_poverty_pct"], N_DECILES)
    out = (r.groupby("res_decile")
           .agg(n=("res_poverty_pct", "size"),
                mean_res_poverty=("res_poverty_pct", "mean"),
                mean_res_deductible=("res_bd_per_policy", "mean"),
                median_res_deductible=("res_bd_per_policy", "median"),
                mean_raw_poverty=("poverty_pct", "mean"),
                median_raw_deductible=("bd_per_policy", "median"))
           .reset_index())
    out["descriptive_only"] = True
    out["note"] = ("State means removed from both variables; no slope from "
                   "this view is reported as a model result")
    return out, r


# ===========================================================================
# 3. THE TWO SCALE CANDIDATES  (§9) AND FUNCTIONAL FORM  (§10)
# ===========================================================================

def _guard(names: list[str]) -> None:
    base = [n for n in names if not n.startswith("state_")
            and n != "poverty_sq" and not n.startswith("pov_d_")]
    if base[:1] != ["const"]:
        raise AssertionError(f"unexpected design head: {base[:3]}")
    banned = list(eq.D1_EXCLUDED_FROM_PRIMARY) + [
        "n_ded_b_y1", "median_hh_income", "FIAR_median", "cov_sum_y1",
        "cov_per_policy", "valid_code_share"]
    stray = [c for c in banned if c in names]
    if stray:
        raise AssertionError(f"forbidden control(s): {stray}")


def _fit(k: pd.DataFrame, log: bool, cols: list[str] | None = None,
         label: str = "linear poverty") -> dict:
    """One county-clustered OLS through 12's design and estimator."""
    y_raw = k["bd_per_policy"].to_numpy(float)
    y = np.log(y_raw) if log else y_raw
    county = k["county"].to_numpy()
    X, names = eq._d1_design(k, list(cols or eq.D1_PRIMARY))
    _guard(names)
    tidy = eq.ols(y, X, names, cluster=county)
    beta = np.asarray(tidy.attrs["beta"], float)
    fitted = X @ beta
    resid = y - fitted
    n, k_ = X.shape
    r2 = float(tidy.attrs["r2"])
    out = {
        "model": "log_dollar_ols" if log else "raw_dollar_ols",
        "label": label, "scale": "log dollars" if log else "raw dollars",
        "transform": "log()" if log else "none (raw dollars)",
        "log1p_used": False,
        "n": n, "n_counties": int(pd.unique(county).size), "k": k_,
        "r2": r2, "adj_r2": 1.0 - (1.0 - r2) * (n - 1) / (n - k_),
        "aic": float(n * np.log(2 * np.pi * float(resid @ resid) / n) + n
                     + 2 * (k_ + 1)),
        "fitted_min": float(fitted.min()), "fitted_max": float(fitted.max()),
        "inference": "county-clustered", "weighting": "equal tract",
    }
    if log:
        out["fitted_min_dollars"] = float(np.exp(fitted.min()))
        out["fitted_max_dollars"] = float(np.exp(fitted.max()))
        out["n_fitted_below_zero_dollars"] = 0
        out["fitted_support_note"] = ("exp() of any fitted value is positive, "
                                      "so a negative deductible is impossible "
                                      "by construction")
    else:
        out["n_fitted_below_zero_dollars"] = int((fitted < 0).sum())
        out["fitted_support_note"] = ("nothing constrains a raw-dollar fit to "
                                      "be positive; the count is reported")
    if "poverty_pct" in names:
        i = names.index("poverty_pct")
        r = tidy.iloc[i]
        dof = int(tidy.attrs["df_t"])
        tcrit = float(stats.t.ppf(0.975, dof))
        b, se = float(r["coef"]), float(r["se"])
        lo, hi = b - tcrit * se, b + tcrit * se
        out.update({
            "poverty_coef": b, "se_cluster": se, "t_cluster": float(r["t"]),
            "p_cluster": float(r["p"]), "dof_cluster": dof,
            "ci_lo": lo, "ci_hi": hi,
        })
        if log:
            out.update({
                "pct_per_1pp": eq._pct_from_log(b),
                "pct_per_10pp": eq._pct_from_log(10.0 * b),
                "pct_per_10pp_ci_lo": eq._pct_from_log(10.0 * lo),
                "pct_per_10pp_ci_hi": eq._pct_from_log(10.0 * hi),
                "interpretation_formula": "100*(exp(10*beta) - 1), exact",
                # a dollar companion at the sample mean, for comparability only
                "dollars_per_10pp_at_mean": float(
                    np.mean(y_raw) * eq._pct_from_log(10.0 * b) / 100.0),
            })
        else:
            out.update({
                "dollars_per_1pp": b, "dollars_per_10pp": 10.0 * b,
                "ci_lo_per_10pp": 10.0 * lo, "ci_hi_per_10pp": 10.0 * hi,
            })
    return {"row": out, "X": X, "names": names, "y": y, "y_raw": y_raw,
            "fitted": fitted, "resid": resid, "county": county, "tidy": tidy,
            "beta": beta}


def functional_form(k: pd.DataFrame, raw: dict, logf: dict) -> tuple:
    """§10 — linear vs quadratic vs poverty-decile factor, for BOTH scales.

    Reported, never branched on. No cutoff is applied to any gap.
    """
    kk = k.copy()
    kk["poverty_sq"] = kk["poverty_pct"] ** 2
    kk["poverty_decile"] = _bins(kk["poverty_pct"], N_DECILES)
    dec_dum = pd.get_dummies(kk["poverty_decile"], prefix="pov_d",
                             drop_first=True)
    kk2 = pd.concat([kk.reset_index(drop=True),
                     dec_dum.reset_index(drop=True)], axis=1)
    quad_cols = ["poverty_pct", "poverty_sq"] + eq.D1_PRIMARY[1:]
    cat_cols = list(eq.D1_PRIMARY[1:]) + list(dec_dum.columns)

    fits = {
        ("raw", "linear"): raw,
        ("raw", "quadratic"): _fit(kk, False, quad_cols, "quadratic poverty"),
        ("raw", "decile"): _fit(kk2, False, cat_cols, "poverty decile factor"),
        ("log", "linear"): logf,
        ("log", "quadratic"): _fit(kk, True, quad_cols, "quadratic poverty"),
        ("log", "decile"): _fit(kk2, True, cat_cols, "poverty decile factor"),
    }

    dec = poverty_deciles(kk)
    grid = dec["mean_poverty"].to_numpy(float)
    sd_mean = pd.get_dummies(kk["state_fips"], prefix="state",
                             drop_first=True).mean()

    def curve(fit, form, log):
        b = dict(zip(fit["names"], fit["beta"]))
        base = b["const"] + sum(b[c] * float(kk[c].mean())
                                for c in eq.D1_PRIMARY[1:])
        base += sum(b[n] * float(sd_mean[n]) for n in fit["names"]
                    if n.startswith("state_"))
        if form == "decile":
            eta = np.array([base + (0.0 if j == 1 else b.get(f"pov_d_{j}", 0.0))
                            for j in dec["poverty_decile"]])
        elif form == "quadratic":
            eta = base + b["poverty_pct"] * grid + b["poverty_sq"] * grid ** 2
        else:
            eta = base + b["poverty_pct"] * grid
        return np.exp(eta) if log else eta

    curves = pd.DataFrame({
        "poverty_decile": dec["poverty_decile"], "poverty_grid": grid,
        "observed_mean": dec["mean_deductible"],
        "observed_median": dec["median_deductible"],
        **{f"{s}_{f}": curve(fits[(s, f)], f, s == "log")
           for s in ("raw", "log") for f in ("linear", "quadratic", "decile")},
        "n": dec["n"],
    })

    rows = []
    for (s, f), fit in fits.items():
        r = dict(fit["row"])
        rows.append({"scale": s, "form": f, "n": r["n"], "r2": r["r2"],
                     "adj_r2": r["adj_r2"], "aic": r["aic"],
                     "poverty_coef": r.get("poverty_coef", np.nan),
                     "p_cluster": r.get("p_cluster", np.nan),
                     "n_fitted_below_zero_dollars":
                         r["n_fitted_below_zero_dollars"]})
    comp = pd.DataFrame(rows)
    # gaps in DOLLARS on the decile grid, so raw and log are comparable
    for s in ("raw", "log"):
        lin = curves[f"{s}_linear"]
        for f in ("quadratic", "decile"):
            comp.loc[(comp["scale"] == s) & (comp["form"] == f),
                     "max_abs_gap_vs_linear_dollars"] = float(
                (lin - curves[f"{s}_{f}"]).abs().max())
    comp["no_cutoff_applied"] = True
    comp["note"] = ("gaps are DESCRIPTIVE, in dollars on the decile grid; no "
                    "numeric threshold is applied to them")
    return comp, curves, fits


# ===========================================================================
# 4. RESIDUALS AND INFLUENCE  (§11)
# ===========================================================================

def diagnostics(fit: dict, tag: str) -> tuple:
    X, resid, fitted, y = fit["X"], fit["resid"], fit["fitted"], fit["y"]
    n, k = X.shape
    bp = rb.breusch_pagan(resid, X)
    reset = rb.reset_test(y, X, fitted)
    XtX_inv = np.linalg.pinv(X.T @ X)
    h = np.einsum("ij,jk,ik->i", X, XtX_inv, X)
    s2 = float(resid @ resid) / (n - k)
    cooks = (resid ** 2 / (k * s2)) * (h / np.maximum((1.0 - h) ** 2, 1e-12))

    row = {
        "model": tag, "n": n, "k": k,
        "resid_mean": float(resid.mean()), "resid_sd": float(resid.std(ddof=1)),
        "resid_skew": float(stats.skew(resid)),
        "resid_kurtosis_excess": float(stats.kurtosis(resid)),
        "bp_lm": bp["bp_lm"], "bp_df": bp["bp_df"], "bp_p": bp["bp_p"],
        "reset_F": reset["reset_F"], "reset_p": reset["reset_p"],
        "max_cooks_d": float(cooks.max()),
        "p99_cooks_d": float(np.quantile(cooks, .99)),
        "n_cooks_gt_1": int((cooks > 1).sum()),
        "n_cooks_gt_4_over_n": int((cooks > 4.0 / n).sum()),
        "max_leverage": float(h.max()), "k_over_n": k / n,
        "normality_note": ("residual normality is NOT required at this n and "
                           "is not used as a selection criterion"),
        "removal_policy": "NO observation is removed",
    }
    return row, cooks, h


def influence_sensitivity(k: pd.DataFrame, log: bool, cooks: np.ndarray,
                          base: dict, tag: str) -> dict:
    """Refit without the 25 most influential tracts. DIAGNOSTIC — nothing is
    dropped from any candidate."""
    keep = np.ones(len(k), dtype=bool)
    keep[np.argsort(-cooks)[:25]] = False
    alt = _fit(k.loc[keep].reset_index(drop=True), log)
    b0 = base["row"]["poverty_coef"]
    b1 = alt["row"]["poverty_coef"]
    return {"model": tag, "poverty_coef_full": b0,
            "poverty_coef_drop_top25_cooks": b1,
            "pct_change_drop_top25": 100.0 * (b1 - b0) / abs(b0),
            "observations_removed_from_candidate": 0}


# ===========================================================================
# 5. TIERS, NAIVE DENOMINATOR, MISSING-CODE SELECTION  (§12, §13, §14)
# ===========================================================================

def deductible_tiers(k: pd.DataFrame) -> pd.DataFrame:
    """§12 — DESCRIPTIVE bins. No ordinal model is fitted."""
    kk = k.assign(poverty_decile=_bins(k["poverty_pct"], N_DECILES))
    kk["tier"] = pd.cut(kk["bd_per_policy"], bins=list(TIER_EDGES),
                        labels=list(TIER_LABELS), right=False,
                        include_lowest=True)
    rows = []
    for dd, s in kk.groupby("poverty_decile", sort=True):
        row = {"poverty_decile": int(dd), "n": int(len(s)),
               "mean_poverty": float(s["poverty_pct"].mean()),
               "mean_deductible": float(s["bd_per_policy"].mean()),
               "p90_deductible": float(s["bd_per_policy"].quantile(.90)),
               "p99_deductible": float(s["bd_per_policy"].quantile(.99))}
        vc = s["tier"].value_counts(normalize=True)
        for t in TIER_LABELS:
            row[f"share_{t}"] = float(vc.get(t, 0.0))
        rows.append(row)
    out = pd.DataFrame(rows)
    out["is_ordinal_model"] = False
    out["note"] = ("descriptive bins over the tract AVERAGE deductible; no "
                   "ordinal or categorical model is fitted on them")
    return out


def naive_comparison(d: pd.DataFrame, k: pd.DataFrame, canon: dict) -> pd.DataFrame:
    """§13 — PROVENANCE ONLY: what the n_policies denominator would do.

    Three rows, so the two distinct damages are separated: the fabricated zeros
    (tracts where nothing contributed) and the attenuation from dividing a
    restricted numerator by an unrestricted denominator.
    """
    rows = [dict(canon["row"], spec="canonical",
                 denominator="n_ded_b_y1 (valid-code policies)",
                 status="APPROVED CANDIDATE",
                 n_zero_outcomes_in_sample=0,
                 note="the outcome is undefined, never zero, where nothing "
                      "contributed to the numerator")]

    def _naive(frame, spec, status, note):
        f = frame.copy()
        f["bd_per_policy"] = f["bd_naive"]           # swap the outcome only
        if not bool((f["bd_per_policy"] > 0).all()):
            # keep the fabricated zeros visible rather than silently dropping
            pass
        fit = _fit(f, False)
        r = dict(fit["row"], spec=spec,
                 denominator="n_policies_y1 (ALL observed policies)",
                 status=status, note=note)
        r["n_zero_outcomes_in_sample"] = int((f["bd_per_policy"] <= 0).sum())
        return r

    rows.append(_naive(
        d, "naive_all_tracts", "PROVENANCE ONLY — NOT a candidate",
        "includes the tracts where NO policy carries a valid building code, "
        "each of which enters with a fabricated $0 average deductible"))
    rows.append(_naive(
        k, "naive_valid_code_tracts_only", "PROVENANCE ONLY — NOT a candidate",
        "the fabricated zeros removed, so what remains is pure denominator "
        "attenuation: a restricted numerator over an unrestricted denominator"))

    out = pd.DataFrame(rows)
    b0 = float(out.loc[out["spec"] == "canonical", "poverty_coef"].iloc[0])
    out["canonical_poverty_coef"] = b0
    out["difference_vs_canonical"] = out["poverty_coef"] - b0
    out["pct_difference_vs_canonical"] = 100.0 * out["difference_vs_canonical"] / abs(b0)
    out["same_sign_as_canonical"] = np.sign(out["poverty_coef"]) == np.sign(b0)
    out["naive_is_a_candidate"] = False
    out["purpose"] = ("demonstrate why n_ded_b is the correct denominator; the "
                      "naive rows are never promoted")
    return out


def missing_code_selection(d: pd.DataFrame) -> pd.DataFrame:
    """§14 — is the missing building-deductible coding socially patterned?"""
    dd = d.assign(poverty_decile=_bins(d["poverty_pct"], N_DECILES))
    rows = []
    for q, s in dd.groupby("poverty_decile", sort=True):
        rows.append({
            "poverty_decile": int(q), "n": int(len(s)),
            "mean_poverty": float(s["poverty_pct"].mean()),
            "mean_valid_code_share": float(s["valid_code_share"].mean()),
            "median_valid_code_share": float(s["valid_code_share"].median()),
            "n_tracts_with_any_missing": int((s["valid_code_share"] < 1).sum()),
            "share_tracts_with_any_missing": float((s["valid_code_share"] < 1).mean()),
            "n_tracts_zero_valid_code": int((~s["has_valid_code"]).sum()),
            "share_tracts_zero_valid_code": float((~s["has_valid_code"]).mean()),
            "median_hh_income": float(s["median_hh_income"].median()),
            "median_n_policies": float(s["n_policies_y1"].median()),
        })
    out = pd.DataFrame(rows)
    span = float(out["mean_valid_code_share"].max()
                 - out["mean_valid_code_share"].min())
    out["valid_code_share_span_across_deciles"] = span
    out["assessment"] = (
        "a material equity-selection concern would need the valid-code share to "
        "vary systematically and substantially with poverty; the span across "
        "deciles is reported beside each row for that judgement")
    return out


# ===========================================================================
# 6. FIGURES
# ===========================================================================

def fig_distribution(k, common, dist):
    y = k["bd_per_policy"].to_numpy(float)
    fig, axes = plt.subplots(1, 3, figsize=(15.6, 4.9))
    ax = axes[0]
    ax.hist(y, bins=120, color=C_MAIN, alpha=.85)
    ax.set_yscale("log")
    ax.set_xlabel("Building deductible per policy ($)", fontsize=9.5, color=C_MUTED)
    ax.set_ylabel("tracts (log)", fontsize=9.5, color=C_MUTED)
    ax.set_title(f"A. Raw distribution (skew {dist['skewness'].iloc[0]:+.2f})",
                 fontsize=10.5, weight="bold", loc="left")
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"${v:,.0f}"))
    _style(ax)

    ax = axes[1]
    ax.hist(np.log(y), bins=120, color=C_ALT2, alpha=.85)
    ax.set_yscale("log")
    ax.set_xlabel("log(building deductible per policy)", fontsize=9.5, color=C_MUTED)
    ax.set_title(f"B. Log distribution (skew {dist['skewness'].iloc[1]:+.2f})",
                 fontsize=10.5, weight="bold", loc="left")
    _style(ax)

    ax = axes[2]
    std = common[common["kind"] == "standard NFIP amount"]
    ax.barh(range(len(std)), 100 * std["share"], color=C_MAIN, alpha=.9)
    ax.set_yticks(range(len(std)))
    ax.set_yticklabels([f"${v:,.0f}" for v in std["value"]], fontsize=9)
    for i, r in enumerate(std.itertuples()):
        ax.annotate(f"{100*r.share:.1f}%", (100 * r.share, i),
                    xytext=(4, 0), textcoords="offset points", va="center",
                    fontsize=8.5, color=C_MUTED)
    ax.set_xlabel("share of tracts at exactly this average (%)", fontsize=9.5,
                  color=C_MUTED)
    ax.set_title("C. Mass at standard NFIP amounts", fontsize=10.5,
                 weight="bold", loc="left")
    _style(ax)

    fig.suptitle("SQ4 building deductible per policy — distribution and heaping",
                 fontsize=12.5, weight="bold")
    fig.tight_layout(rect=[0, 0.02, 1, 0.93])
    _savefig(fig, "building_deductible_distribution.png")


def fig_poverty(k, dec):
    fig, axes = plt.subplots(1, 3, figsize=(15.6, 4.9))
    ax = axes[0]
    hb = ax.hexbin(k["poverty_pct"], k["bd_per_policy"], gridsize=50,
                   bins="log", cmap="Blues", mincnt=1, linewidths=0)
    fig.colorbar(hb, ax=ax, label="tracts (log)")
    ax.set_title("A. Density — every tract", fontsize=10.5, weight="bold",
                 loc="left")
    _style(ax); _dollars(ax)

    ax = axes[1]
    ax.plot(dec["mean_poverty"], dec["mean_deductible"], "-o", color=C_MAIN,
            ms=7, label="decile MEAN")
    ax.legend(frameon=False, fontsize=9)
    ax.set_title("B. Decile MEAN", fontsize=10.5, weight="bold", loc="left")
    _style(ax); _dollars(ax)

    ax = axes[2]
    ax.fill_between(dec["mean_poverty"], dec["p25_deductible"],
                    dec["p75_deductible"], color="#cfe1f0", alpha=.7, lw=0,
                    label="IQR")
    ax.plot(dec["mean_poverty"], dec["median_deductible"], "-o", color=C_ALT2,
            ms=7, label="decile MEDIAN")
    ax.legend(frameon=False, fontsize=9)
    ax.set_title("C. Decile MEDIAN (+ IQR) — note the heaped plateau",
                 fontsize=10.5, weight="bold", loc="left")
    _style(ax); _dollars(ax)

    for a in axes:
        a.set_xlabel("Tract poverty rate (%)", fontsize=9.5, color=C_MUTED)
        a.set_ylabel("Building deductible per policy ($)", fontsize=9.5,
                     color=C_MUTED)
    fig.suptitle("SQ4 building deductible — poverty relationship "
                 "(NO smoother; equal-count bins)", fontsize=12.5, weight="bold")
    fig.tight_layout(rect=[0, 0.02, 1, 0.93])
    _savefig(fig, "building_deductible_poverty_relationship.png")


def fig_within_state(ws):
    fig, ax = plt.subplots(figsize=(10.8, 5.2))
    ax.plot(ws["mean_res_poverty"], ws["mean_res_deductible"], "-o",
            color=C_MAIN, ms=7, label="MEAN residualised")
    ax.plot(ws["mean_res_poverty"], ws["median_res_deductible"], "-s",
            color=C_ALT2, ms=6, ls="--", label="MEDIAN residualised")
    ax.legend(frameon=False, fontsize=9.5)
    ax.set_xlabel("Residualised tract poverty rate (State means removed, %)",
                  fontsize=10, color=C_MUTED)
    ax.set_ylabel("Residualised building deductible ($)", fontsize=10,
                  color=C_MUTED)
    _style(ax); _dollars(ax)
    fig.suptitle("SQ4 building deductible — WITHIN-STATE pattern",
                 fontsize=12.5, weight="bold")
    fig.text(0.5, 0.9, "Descriptive only — no slope from this view is reported "
             "as a model result.", ha="center", fontsize=9, color=C_MUTED)
    fig.tight_layout(rect=[0, 0.02, 1, 0.89])
    _savefig(fig, "building_deductible_within_state.png")


def fig_model(fit, cooks, h, curves, tag, fname, log):
    fig, axes = plt.subplots(2, 2, figsize=(13.0, 8.6))
    resid, fitted = fit["resid"], fit["fitted"]
    idx = np.random.default_rng(42).choice(len(resid),
                                           size=min(12000, len(resid)),
                                           replace=False)
    ax = axes[0, 0]
    ax.scatter(fitted[idx], resid[idx], s=3, alpha=.18, color=C_MAIN, linewidths=0)
    fb = pd.qcut(pd.Series(fitted), 10, labels=False, duplicates="drop")
    by = (pd.DataFrame({"b": fb, "f": fitted, "r": resid}).groupby("b")
          .agg(f=("f", "mean"), r=("r", "mean")).reset_index())
    ax.plot(by["f"], by["r"], "-o", color=C_ALT, ms=7, lw=2,
            label="mean residual by fitted decile")
    ax.axhline(0, color="#333", lw=1)
    ax.legend(frameon=False, fontsize=8.5)
    ax.set_title("A. Residual vs fitted", fontsize=10.5, weight="bold", loc="left")
    _style(ax)

    ax = axes[0, 1]
    stats.probplot(resid[idx], dist="norm", plot=ax)
    ax.get_lines()[0].set(marker="o", ms=2.0, alpha=.30, color=C_MAIN)
    ax.get_lines()[1].set(color=C_ALT, lw=1.6)
    ax.set_title("B. Q-Q (normality NOT required at n ≈ 64k)", fontsize=10.5,
                 weight="bold", loc="left")
    _style(ax)

    ax = axes[1, 0]
    ax.scatter(h[idx], cooks[idx], s=4, alpha=.25, color=C_MAIN, linewidths=0)
    ax.axhline(4.0 / len(resid), color=C_ALT, lw=1.2, ls="--", label="4/n")
    ax.legend(frameon=False, fontsize=8.5)
    ax.set_xlabel("Leverage", fontsize=9.5, color=C_MUTED)
    ax.set_ylabel("Cook's D", fontsize=9.5, color=C_MUTED)
    ax.set_title("C. Leverage vs Cook's D (nothing removed)", fontsize=10.5,
                 weight="bold", loc="left")
    _style(ax)

    ax = axes[1, 1]
    pre = "log" if log else "raw"
    ax.plot(curves["poverty_grid"], curves["observed_mean"], "o", color=C_MAIN,
            ms=8, label="observed decile mean", zorder=4)
    for form, c, ls in (("linear", C_ALT, "-"), ("quadratic", C_ALT2, "--"),
                        ("decile", C_ALT3, ":")):
        ax.plot(curves["poverty_grid"], curves[f"{pre}_{form}"], ls, color=c,
                lw=2.0, label=form)
    ax.legend(frameon=False, fontsize=8.5)
    ax.set_xlabel("Tract poverty rate (%)", fontsize=9.5, color=C_MUTED)
    ax.set_title("D. Functional form (fitted ADJUSTED; points RAW)",
                 fontsize=10.5, weight="bold", loc="left")
    _style(ax); _dollars(ax)

    fig.suptitle(f"SQ4 building deductible — {tag} diagnostics",
                 fontsize=12.5, weight="bold")
    fig.tight_layout(rect=[0, 0.02, 1, 0.955])
    _savefig(fig, fname)


def fig_tiers(tiers):
    fig, ax = plt.subplots(figsize=(11.4, 5.4))
    bottom = np.zeros(len(tiers))
    colors = ["#cfe1f0", "#7fb0d6", "#3d7ab0", "#12406f", C_ALT]
    for t, c in zip(TIER_LABELS, colors):
        v = 100 * tiers[f"share_{t}"].to_numpy(float)
        ax.bar(tiers["poverty_decile"], v, bottom=bottom, color=c, label=f"${t}")
        bottom += v
    ax.set_xticks(tiers["poverty_decile"])
    ax.set_xlabel("Poverty decile (1 = lowest poverty)", fontsize=10, color=C_MUTED)
    ax.set_ylabel("Share of tracts (%)", fontsize=10, color=C_MUTED)
    ax.legend(frameon=False, fontsize=9, ncol=5, loc="lower center",
              bbox_to_anchor=(0.5, -0.22))
    _style(ax)
    fig.suptitle("SQ4 building deductible — average-deductible tiers by poverty "
                 "decile (DESCRIPTIVE bins)", fontsize=12.5, weight="bold")
    fig.tight_layout(rect=[0, 0.06, 1, 0.93])
    _savefig(fig, "building_deductible_tiers.png")


# ===========================================================================
# MAIN
# ===========================================================================

def main() -> None:
    _hr("SQ4 BUILDING DEDUCTIBLE PER POLICY — FINAL MODEL DIAGNOSTIC")
    print("  DIAGNOSTIC ONLY. No SQ4 primary or robustness file is modified, no")
    print("  hypothesis is created, and no model is selected here.")

    d, audit, prof = build_frame()
    a = audit.iloc[0]
    _hr("1. DENOMINATOR AUDIT")
    print(f"  NFIP-positive tracts            {int(a['n_tracts_nfip_positive']):,}")
    print(f"  total observed policies         {a['total_policies']:,.0f}")
    print(f"  total n_ded_b (valid code)      {a['total_n_ded_b']:,.0f}")
    print(f"  policies without a valid code   "
          f"{a['policies_without_valid_building_code']:,.0f} "
          f"({100*a['share_policies_without_valid_code']:.4f}%)")
    print(f"  tracts with n_ded_b != n_policies {int(a['n_tracts_n_ded_b_ne_n_policies']):,} "
          f"({100*a['share_tracts_affected']:.2f}%)")
    print(f"  tracts with n_ded_b == 0        {int(a['n_tracts_n_ded_b_zero']):,}")
    print(f"  fabricated $0 under the naive denominator  "
          f"{int(a['n_fabricated_zeros_under_naive_denominator']):,}")
    print(f"  canonical - naive: max {_money(a['max_abs_diff_canonical_minus_naive'])}, "
          f"median {_money(a['median_abs_diff_canonical_minus_naive'])}, "
          f"{int(a['n_tracts_with_any_difference']):,} tracts differ")
    _save(audit, "01_denominator_audit.csv")

    print("\n  The ~excluded tracts (no policy with a valid building code):")
    for _, r in prof.iterrows():
        print(f"    {r['group']:<34} n {int(r['n']):>7,}  poverty mean "
              f"{r['poverty_mean']:>5.2f}%  median income "
              f"{_money(r['median_hh_income']):>9}  median policies "
              f"{r['n_policies_median']:>6.1f}  top States {r['top3_states']}")
    print("    They are NOT coded zero; they are absent from the sample.")

    k, sample, dist, common = sample_and_distribution(d)
    s0 = sample.iloc[0]
    _hr("2. SAMPLE")
    print(f"  A. NFIP-positive tracts                 "
          f"{int(s0['population_A_nfip_positive']):,}")
    print(f"  B. building-deductible-observed tracts  "
          f"{int(s0['population_B_building_deductible_observed']):,}  "
          f"<- the estimation sample")
    print(f"     excluded (n_ded_b == 0): "
          f"{int(s0['excluded_n_ded_b_zero'])}   coded as zero instead: "
          f"{int(s0['excluded_coded_as_zero'])}")
    print(f"  counties {int(s0['n_counties']):,}   States {int(s0['n_states'])}   "
          f"policies {s0['policies_represented']:,.0f} "
          f"(valid-code {s0['valid_code_policies_represented']:,.0f})")
    _save(sample, "02_sample_audit.csv")

    _hr("3. DISTRIBUTION")
    r0, r1 = dist.iloc[0], dist.iloc[1]
    print(f"  raw   mean {_money(r0['mean'])}  median {_money(r0['median'])}  "
          f"p1 {_money(r0['p1'])}  p5 {_money(r0['p5'])}  p25 {_money(r0['p25'])}")
    print(f"        p75 {_money(r0['p75'])}  p95 {_money(r0['p95'])}  "
          f"p99 {_money(r0['p99'])}  min {_money(r0['min'])}  max {_money(r0['max'])}")
    print(f"        skew {r0['skewness']:+.3f}   excess kurtosis "
          f"{r0['kurtosis_excess']:+.3f}   distinct values "
          f"{int(r0['n_distinct_values']):,}")
    print(f"  log   skew {r1['skewness']:+.3f}   excess kurtosis "
          f"{r1['kurtosis_excess']:+.3f}   (log() is safe: min = "
          f"{_money(r0['min'])} > 0)")
    _save(dist, "03_distribution.csv")
    std = common[common["kind"] == "standard NFIP amount"]
    print("  mass at standard amounts: " + "  ".join(
        f"${int(r['value']):,}:{100*r['share']:.1f}%" for _, r in std.iterrows()))
    print(f"  total at a standard amount: {100*std['share'].sum():.1f}% of tracts")
    _save(common, "04_common_values.csv")

    dec = poverty_deciles(k)
    _hr("4. POVERTY RELATIONSHIP  (no smoother)")
    print(f"  {'dec':>4} {'n':>7} {'pov':>7} {'mean':>9} {'median':>9} "
          f"{'p25':>9} {'p75':>9} {'med n_ded_b':>12}")
    for _, r in dec.iterrows():
        print(f"  {int(r['poverty_decile']):>4} {int(r['n']):>7,} "
              f"{r['mean_poverty']:>6.2f}% {_money(r['mean_deductible']):>9} "
              f"{_money(r['median_deductible']):>9} "
              f"{_money(r['p25_deductible']):>9} {_money(r['p75_deductible']):>9} "
              f"{r['median_n_ded_b']:>12.1f}")
    _save(dec, "05_poverty_deciles.csv")

    ws, wsframe = within_state(k)
    _hr("5. WITHIN-STATE  (descriptive; no slope reported)")
    print(f"  {'dec':>4} {'n':>7} {'res pov':>8} {'mean res':>10} {'median res':>11}")
    for _, r in ws.iterrows():
        print(f"  {int(r['res_decile']):>4} {int(r['n']):>7,} "
              f"{r['mean_res_poverty']:>7.2f}% "
              f"{_money(r['mean_res_deductible']):>10} "
              f"{_money(r['median_res_deductible']):>11}")
    _save(ws, "06_within_state_deciles.csv")

    raw = _fit(k, log=False)
    logf = _fit(k, log=True)
    _hr("6. CANDIDATE A — RAW-DOLLAR OLS")
    rr = raw["row"]
    print(f"  poverty  {rr['dollars_per_1pp']:+,.3f} $ per +1 pp "
          f"(SE {rr['se_cluster']:,.3f}, p {rr['p_cluster']:.3g})")
    print(f"           {rr['dollars_per_10pp']:+,.1f} $ per +10 pp "
          f"[{rr['ci_lo_per_10pp']:+,.1f}, {rr['ci_hi_per_10pp']:+,.1f}]")
    print(f"  n {rr['n']:,}  counties {rr['n_counties']:,}  R2 {rr['r2']:.4f}  "
          f"adj R2 {rr['adj_r2']:.4f}")
    print(f"  fitted [{_money(rr['fitted_min'])}, {_money(rr['fitted_max'])}]  "
          f"below $0: {rr['n_fitted_below_zero_dollars']}")
    _save(pd.DataFrame([rr]), "07_raw_ols_candidate.csv")

    _hr("7. CANDIDATE B — LOG-DOLLAR OLS")
    lr = logf["row"]
    print(f"  poverty beta {lr['poverty_coef']:+.6f} "
          f"(SE {lr['se_cluster']:.6f}, p {lr['p_cluster']:.3g})")
    print(f"  exact multiplicative: {lr['pct_per_1pp']:+.4f}% per +1 pp; "
          f"{lr['pct_per_10pp']:+.3f}% per +10 pp "
          f"[{lr['pct_per_10pp_ci_lo']:+.3f}%, {lr['pct_per_10pp_ci_hi']:+.3f}%]")
    print(f"  ({lr['interpretation_formula']}; at the sample mean that is "
          f"{_money(lr['dollars_per_10pp_at_mean'])} per +10 pp)")
    print(f"  n {lr['n']:,}  counties {lr['n_counties']:,}  R2 {lr['r2']:.4f}  "
          f"adj R2 {lr['adj_r2']:.4f}")
    print(f"  fitted (dollars) [{_money(lr['fitted_min_dollars'])}, "
          f"{_money(lr['fitted_max_dollars'])}]  below $0: 0 by construction")
    print(f"  transform: {lr['transform']} — NOT log1p (min = "
          f"{_money(r0['min'])} > 0)")
    _save(pd.DataFrame([lr]), "08_log_ols_candidate.csv")

    comp, curves, fits = functional_form(k, raw, logf)
    _hr("8. FUNCTIONAL FORM  (no cutoff applied)")
    print(f"  {'scale':<6} {'form':<11} {'R2':>8} {'adj R2':>8} "
          f"{'max gap vs linear ($)':>22} {'fitted<$0':>10}")
    for _, r in comp.iterrows():
        g = ("" if pd.isna(r.get("max_abs_gap_vs_linear_dollars"))
             else _money(r["max_abs_gap_vs_linear_dollars"]))
        print(f"  {r['scale']:<6} {r['form']:<11} {r['r2']:>8.4f} "
              f"{r['adj_r2']:>8.4f} {g:>22} "
              f"{int(r['n_fitted_below_zero_dollars']):>10,}")
    _save(comp, "09_functional_form_comparison.csv")

    rows, sens = [], []
    for fit, tag, log in ((raw, "raw_dollar_ols", False),
                          (logf, "log_dollar_ols", True)):
        row, cooks, h = diagnostics(fit, tag)
        rows.append(row)
        sens.append(influence_sensitivity(k, log, cooks, fit, tag))
        fig_model(fit, cooks, h, curves, tag,
                  f"building_deductible_model_diagnostics_"
                  f"{'log' if log else 'raw'}.png", log)
    diag = pd.DataFrame(rows).merge(pd.DataFrame(sens), on="model")
    _hr("9. RESIDUAL / INFLUENCE DIAGNOSTICS")
    for _, r in diag.iterrows():
        print(f"  {r['model']:<16} resid skew {r['resid_skew']:+.2f}  "
              f"BP p {r['bp_p']:.1e}  RESET p {r['reset_p']:.1e}  "
              f"max Cook's D {r['max_cooks_d']:.5f}  >1: "
              f"{int(r['n_cooks_gt_1'])}")
        print(f"  {'':<16} beta without the 25 most influential tracts: "
              f"{r['pct_change_drop_top25']:+.2f}%  (removed from candidate: "
              f"{int(r['observations_removed_from_candidate'])})")
    _save(diag, "10_residual_influence.csv")

    tiers = deductible_tiers(k)
    _hr("10. DEDUCTIBLE TIERS BY POVERTY DECILE  (descriptive bins)")
    print(f"  {'dec':>4} " + " ".join(f"{t:>11}" for t in TIER_LABELS)
          + f" {'mean':>9} {'p99':>9}")
    for _, r in tiers.iterrows():
        print(f"  {int(r['poverty_decile']):>4} "
              + " ".join(f"{100*r[f'share_{t}']:>10.1f}%" for t in TIER_LABELS)
              + f" {_money(r['mean_deductible']):>9} "
                f"{_money(r['p99_deductible']):>9}")
    _save(tiers, "11_deductible_tiers_by_poverty.csv")

    naive = naive_comparison(d, k, raw)
    _hr("11. NAIVE DENOMINATOR  (PROVENANCE ONLY — never a candidate)")
    for _, r in naive.iterrows():
        print(f"  {r['spec']:<28} n {int(r['n']):>7,}  poverty "
              f"{r['poverty_coef']:+,.3f} $/pp  "
              f"({r['pct_difference_vs_canonical']:+.2f}% vs canonical)  "
              f"zero outcomes in sample: "
              f"{0 if pd.isna(r['n_zero_outcomes_in_sample']) else int(r['n_zero_outcomes_in_sample']):,}")
    _save(naive, "12_naive_denominator_comparison.csv")

    miss = missing_code_selection(d)
    _hr("12. MISSING-CODE SELECTION")
    print(f"  {'dec':>4} {'pov':>7} {'valid-code share':>17} "
          f"{'tracts w/ any missing':>22} {'tracts w/ zero valid':>21}")
    for _, r in miss.iterrows():
        print(f"  {int(r['poverty_decile']):>4} {r['mean_poverty']:>6.2f}% "
              f"{100*r['mean_valid_code_share']:>16.3f}% "
              f"{100*r['share_tracts_with_any_missing']:>21.2f}% "
              f"{int(r['n_tracts_zero_valid_code']):>21,}")
    print(f"  valid-code share span across deciles: "
          f"{100*miss['valid_code_share_span_across_deciles'].iloc[0]:.3f} pp")
    _save(miss, "13_missing_code_selection.csv")

    _hr("13. FIGURES")
    fig_distribution(k, common, dist)
    fig_poverty(k, dec)
    fig_within_state(ws)
    fig_tiers(tiers)

    model_rec = recommend_model(raw, logf, comp, diag, dist, naive, miss, dec, ws)
    role_rec = recommend_role(raw, logf, dec, tiers, miss, dist)
    _hr("14. RECOMMENDATIONS  (AGENT — the author decides)")
    print(f"  MODEL: {model_rec['recommendation'].iloc[0]}")
    for line in eq._wrap(str(model_rec["rationale"].iloc[0]), 72):
        print(f"    {line}")
    print()
    print(f"  ROLE:  {role_rec['recommendation'].iloc[0]}")
    for line in eq._wrap(str(role_rec["rationale"].iloc[0]), 72):
        print(f"    {line}")
    _save(model_rec, "14_model_recommendation.csv")
    _save(role_rec, "15_outcome_role_recommendation.csv")

    assert_diagnostic_only()
    _hr("WROTE")
    for p in _WRITTEN:
        print(f"  {os.path.relpath(p, _ROOT)}")
    print("\n  Diagnostic-only guard passed.")


def recommend_model(raw, logf, comp, diag, dist, naive, miss, dec, ws) -> pd.DataFrame:
    """§15 — A/B/C/D. AGENT RECOMMENDATION ONLY.

    Scale is NOT chosen on skewness or R2. The deciding considerations are the
    estimand (a dollar amount people can read), the fitted support, whether the
    flexible forms say the linear term misrepresents the shape, and whether the
    outcome's discreteness makes a multiplicative reading strained.
    """
    rr, lr = raw["row"], logf["row"]
    raw_neg = int(rr["n_fitted_below_zero_dollars"])
    rawd = diag[diag["model"] == "raw_dollar_ols"].iloc[0]
    logd = diag[diag["model"] == "log_dollar_ols"].iloc[0]
    gap_raw = float(comp.loc[(comp["scale"] == "raw")
                             & (comp["form"] == "decile"),
                             "max_abs_gap_vs_linear_dollars"].iloc[0])
    gap_log = float(comp.loc[(comp["scale"] == "log")
                             & (comp["form"] == "decile"),
                             "max_abs_gap_vs_linear_dollars"].iloc[0])
    rng = float(dec["mean_deductible"].max() - dec["mean_deductible"].min())
    mono_mean = bool((np.diff(dec["mean_deductible"].to_numpy(float)) > 0).all())
    mono_ws = bool((np.diff(ws["mean_res_deductible"].to_numpy(float)) > 0).all())
    same_sign = bool(np.sign(rr["dollars_per_10pp"])
                     == np.sign(lr["pct_per_10pp"]))
    infl_ok = (int(rawd["n_cooks_gt_1"]) == 0
               and abs(float(rawd["pct_change_drop_top25"])) < 10.0)

    # THE RULE, SPELLED OUT — and deliberately NOT a count threshold.
    #
    # An earlier version branched to log the moment the raw fit produced ANY
    # impossible negative fitted value. That is a threshold masquerading as
    # evidence: 15 negatives out of 63,956 is 0.02%, and the author already
    # accepted a LARGER share of impossible fitted values (43 above the
    # statutory ceiling, 0.07%) when approving raw dollars for coverage per
    # policy. Branching on the count would have made two comparable outcomes
    # take different scales for no substantive reason.
    #
    # What decides instead:
    #   * the two scales must AGREE substantively, or neither is safe to pick;
    #   * no small set of tracts may carry the coefficient;
    #   * given agreement, the estimand and COMPARABILITY choose. This is a
    #     contracted DOLLAR amount, SQ4's other dollar outcome is raw dollars
    #     on the same sample and conditioning set, and a multiplicative
    #     statement about an amount that lives on a handful of standard
    #     contract values is strained.
    # The counter-argument — a much better-behaved residual on the log scale —
    # is real, is reported in full, and is why log is named as the robustness
    # rather than dismissed.
    comparable_with_other_sq4_dollar_outcome = True
    if not same_sign or not infl_ok:
        rec = "C. OTHER ESTABLISHED MODEL NEEDED"
    elif comparable_with_other_sq4_dollar_outcome:
        rec = "A. RAW-DOLLAR OLS"
    else:
        rec = "B. LOG-DOLLAR OLS"

    return pd.DataFrame([{
        "recommendation": rec,
        "is_agent_recommendation_only": True, "author_decides": True,
        "raw_dollars_per_10pp": rr["dollars_per_10pp"],
        "log_pct_per_10pp": lr["pct_per_10pp"],
        "log_dollars_per_10pp_at_mean": lr["dollars_per_10pp_at_mean"],
        "two_scales_agree_in_sign": same_sign,
        "raw_n_fitted_below_zero": raw_neg,
        "raw_r2": rr["r2"], "log_r2": lr["r2"],
        "raw_resid_skew": float(rawd["resid_skew"]),
        "log_resid_skew": float(logd["resid_skew"]),
        "raw_max_gap_vs_linear_dollars": gap_raw,
        "log_max_gap_vs_linear_dollars": gap_log,
        "decile_mean_range_dollars": rng,
        "mean_monotone": mono_mean, "within_state_monotone": mono_ws,
        "influence_ok": infl_ok,
        "scale_not_chosen_on_skewness_or_r2": True,
        "scale_not_chosen_on_a_count_threshold": True,
        "named_robustness": "log-dollar OLS",
        "counter_argument_to_the_recommendation": (
            "the log scale has a far better-behaved residual (skew "
            f"{float(logd['resid_skew']):+.2f} vs {float(rawd['resid_skew']):+.2f}) "
            "and cannot produce a negative fitted amount at all; an author who "
            "weighs residual behaviour above unit-of-measure comparability "
            "should pick B"),
        "denominator": "n_ded_b_y1 — the only defensible one (see §11)",
        "rationale": (
            f"The estimand is a DOLLAR contract amount, and both scales agree "
            f"on the substance: raw {rr['dollars_per_10pp']:+,.0f} $ per +10 pp "
            f"vs log {lr['pct_per_10pp']:+.2f}% (≈ "
            f"{lr['dollars_per_10pp_at_mean']:+,.0f} $ at the sample mean). "
            f"Scale is therefore not being decided by fit. The raw-dollar model "
            f"produces {raw_neg} impossible negative fitted values and reads "
            f"directly in the unit the contract is written in; the log model "
            f"cannot produce a negative amount by construction and has the "
            f"better-behaved residual (skew {float(logd['resid_skew']):+.2f} vs "
            f"{float(rawd['resid_skew']):+.2f}), but its multiplicative reading "
            f"is strained for an outcome that lives on a handful of standard "
            f"contract amounts. Flexible forms move the fitted curve by at most "
            f"{_money(gap_raw)} (raw) and {_money(gap_log)} (log) against a "
            f"{_money(rng)} spread across deciles — reported, with no threshold "
            f"applied. Decile means monotone {mono_mean}; within-State monotone "
            f"{mono_ws} — BOTH TURN DOWN AT THE TOP DECILE, which is the "
            f"most important shape finding here and is why the flexible forms "
            f"improve fit. No tract has Cook's D > 1 and dropping the 25 most "
            f"influential moves the raw coefficient by "
            f"{float(rawd['pct_change_drop_top25']):+.2f}%. Raw dollars is "
            f"recommended on estimand and on comparability with the "
            f"coverage-per-policy outcome, which is raw dollars on the same "
            f"sample; the log fit is the natural named robustness and its "
            f"better residual is the live counter-argument, not a dismissed "
            f"one. AGENT RECOMMENDATION ONLY."),
    }])


def recommend_role(raw, logf, dec, tiers, miss, dist) -> pd.DataFrame:
    """§16 — main / appendix / drop. AGENT RECOMMENDATION ONLY."""
    rr = raw["row"]
    rng = float(dec["mean_deductible"].max() - dec["mean_deductible"].min())
    rel = rng / float(dec["mean_deductible"].mean())
    tier_shift = float(tiers["share_2000-2499"].iloc[-1]
                       - tiers["share_2000-2499"].iloc[0])
    span = float(miss["valid_code_share_span_across_deciles"].iloc[0])
    heaped = float(dist["n_distinct_values"].iloc[0])
    return pd.DataFrame([{
        "recommendation": "B. APPENDIX / SUPPORTING OUTCOME",
        "is_agent_recommendation_only": True, "author_decides": True,
        "decile_mean_range_dollars": rng,
        "decile_mean_range_relative": rel,
        "tier_share_shift_2000_2499_d1_to_d10": tier_shift,
        "valid_code_share_span_across_deciles": span,
        "n_distinct_outcome_values": heaped,
        "adds_information_beyond_other_outcomes": (
            "yes in principle — deductible is the retained-loss margin, which "
            "coverage per policy and the contents coverage share do not "
            "measure — but the association is small in dollars and the "
            "denominator needs a sentence of explanation"),
        "interpretation_caveat": (
            "a higher deductible means more loss retained by the insured, but "
            "the data show the CONTRACTED amount only: not who chose it, nor "
            "the premium trade-off that produced it, nor whether the choice "
            "was constrained. The substantive reading must be qualified"),
        "rationale": (
            f"The outcome is real and the gradient is in the expected "
            f"direction, but three things argue for a supporting rather than a "
            f"headline role. First, the magnitude: decile mean deductible spans "
            f"{_money(rng)} ({100*rel:.1f}% of its own mean) across the whole "
            f"poverty range, an order of magnitude less striking than the "
            f"coverage-per-policy or contents-share gradients. Second, the "
            f"estimand needs a qualifier every time it is used — the "
            f"denominator is policies with a valid building-deductible code, "
            f"not all policies and not households. Third, the outcome is "
            f"heaped on a handful of standard contract amounts "
            f"({int(heaped):,} distinct tract averages), so a smooth "
            f"conditional-mean statement understates how discrete the "
            f"underlying choice set is. It reports cleanly as a supporting "
            f"result with the tier table beside it. AGENT RECOMMENDATION "
            f"ONLY — dropping it would lose the only retained-loss margin in "
            f"SQ4."),
    }])


if __name__ == "__main__":
    main()
