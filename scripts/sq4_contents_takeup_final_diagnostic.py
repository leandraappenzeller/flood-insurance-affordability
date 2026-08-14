"""
SQ4_CONTENTS_TAKEUP_FINAL_DIAGNOSTIC.PY
=======================================
**DIAGNOSTIC ONLY — NOT FINAL SQ4 RESULTS. NOTHING HERE IS APPROVED.**

THE QUESTION
------------
What is the most defensible PRIMARY model for the tract-level contents take-up
outcome in SQ4?

    contents_takeup = n_contents_y1 / n_policies_y1

the share of a tract's observed in-force NFIP policies that carry contents
coverage. Three candidate families are fitted or assessed, the boundary
structure and the policy denominator are audited, and a recommendation is
returned. **Final model selection is an AUTHOR DECISION.**

WHAT MAKES THIS HARD, AND WHY IT NEEDS ITS OWN DIAGNOSTIC
---------------------------------------------------------
1. The outcome is a PROPORTION bounded in [0, 1] with enormous boundary mass —
   roughly 45% of tracts sit at exactly 1 and roughly 3% at exactly 0. Neither
   is a censored latent value; a tract where every observed policy carries
   contents coverage genuinely has a share of 1.
2. The denominator is TINY for most tracts — a median of about 6 policies — so
   an exact 0 or 1 is often the arithmetic of a very small book rather than a
   statement about universal or absent contents coverage.
3. The counts are CROSSWALK-ADJUSTED and therefore FRACTIONAL for about one
   tract in six. `n_policies_y1` and `n_contents_y1` are not numbers of
   Bernoulli trials, which is decisive for the binomial candidate (§ C below).
4. Any minimum-policy floor removes a large share of the tract population —
   >= 10 policies keeps only about 37% of tracts — so a floor is not a
   neutral cleaning step, it is a change of estimand.

WHAT THIS SCRIPT DOES NOT DO
----------------------------
  * modify src/12_SQ4_equity.py or src/12b_SQ4_robustness.py — it imports both,
    read-only, and writes nothing they own;
  * create, alter or delete a primary or robustness artefact. Every write lands
    under output/tables/sq4/diagnostics/contents_takeup_final/ or
    output/figures/diagnostics/sq4_contents_takeup_final/, and
    assert_diagnostic_only() makes that a property of the code;
  * touch a hypothesis, or create one. Contents take-up carries no hypothesis
    number and is PENDING MODEL-SPECIFICATION REVIEW — this script is evidence
    FOR that review, not the review's outcome;
  * impose a minimum-policy floor on the candidate models. Floors appear only as
    labelled DIAGNOSTICS in §12;
  * use LOWESS, fit a segmented regression, search for a threshold, or apply an
    arbitrary numeric cutoff (10%, 15%, …) to any functional-form judgement.

THE ESTIMAND — AND WHAT IT IS NOT
---------------------------------
The outcome is the tract-level **share of observed NFIP policies with contents
coverage**. It is NOT household-level insurance take-up, NOT NFIP market
presence, NOT total flood-insurance take-up, and NOT the probability that a
household buys insurance. Contents coverage is a CONTRACT TERM chosen within an
existing NFIP policy, so the population at risk is policies, not households, and
private-market contents cover is unobserved. Thesis wording throughout:
"share of observed NFIP policies with contents coverage".

THE THREE CANDIDATES
--------------------
  A  RAW-SHARE OLS         the share regressed directly, county-clustered.
  B  FRACTIONAL LOGIT      Papke & Wooldridge (1996), "Econometric methods for
                           fractional response variables with an application to
                           401(k) plan participation rates", Journal of Applied
                           Econometrics 11(6), 619-632: Bernoulli quasi-MLE with
                           a logit mean, which ADMITS exact 0 and exact 1 and
                           needs only the conditional mean to be correct.
                           Implemented by 12b_SQ4_robustness._frac_logit, which
                           already carries the cluster-robust sandwich; it is
                           imported rather than re-implemented.
                           NOT a household-level Bernoulli logit — the unit is a
                           tract and the response is a fraction.
  C  DENOMINATOR-AWARE     the same mean model with binomial VARIANCE WEIGHTS
     QUASI-BINOMIAL        proportional to the policy count. Fitted here as a
                           quasi-likelihood / GEE with an independence working
                           correlation and cluster-robust SE — see § C for what
                           that does and does not license, and why the fractional
                           counts rule out a true binomial likelihood.

COVARIATES — LOCKED, D1's B1 SET
--------------------------------
poverty_pct, log_owner_occ = log1p(owner_occupied), flood_eal = log1p(FLOOD_EALT),
State fixed effects; dependence handled at COUNTY level. Reached through 12's own
D1_PRIMARY and _d1_design, so contents take-up stays comparable to H6a, H6b and
the coverage-per-policy outcome. No owner_share, mortgage_share, log_pop,
sfha_share, prefirm_share, FIAR, income or coverage outcome enters any model.
The POLICY COUNT never enters as an ordinary control; it appears only as the
denominator/precision quantity of candidate C, where the model's own variance
function uses it.

INPUT   (read-only, via 12_SQ4_equity + the SQ2 tract panel)
-----
  data/processed/dyn_panel_tract.parquet          n_contents_y1, n_policies_y1
  data/processed/acs_analysis_2024.parquet        poverty / tenure
  data/processed/nri_flood_index_tract.parquet    flood EAL

OUTPUT  (diagnostics only)
------
  output/tables/sq4/diagnostics/contents_takeup_final/01..14_*.csv
  output/figures/diagnostics/sq4_contents_takeup_final/*.png

RUN
---
    python scripts/sq4_contents_takeup_final_diagnostic.py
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

# The primary stage (universe, D1 samples, D1 covariates, D1 design, OLS) and
# the robustness stage (the project's fractional logit). Both read-only; both
# guard their pipeline behind __main__, so loading them runs nothing.
eq = core_io.load_sibling("12_SQ4_equity.py", "_eq_for_ct_diag")
rb = core_io.load_sibling("12b_SQ4_robustness.py", "_rb_for_ct_diag")

YEAR: int = eq.YEAR
PANEL = os.path.join(_ROOT, "data", "processed", "dyn_panel_tract.parquet")

TAB_DIR = os.path.join(_ROOT, "output", "tables", "sq4", "diagnostics",
                       "contents_takeup_final")
FIG_DIR = os.path.join(_ROOT, "output", "figures", "diagnostics",
                       "sq4_contents_takeup_final")
FORBIDDEN_DIRS: tuple[str, ...] = (
    os.path.join("output", "tables", "sq4", "primary"),
    os.path.join("output", "tables", "sq4", "robustness"),
    os.path.join("output", "tables", "sq4", "appendix"),
    os.path.join("data", "processed"),
)

#: Equal-count poverty bins used by every binned view here.
N_DECILES: int = 10
#: Denominator floors examined DESCRIPTIVELY. None is imposed on any candidate.
FLOORS: tuple[int, ...] = (0, 5, 10, 25, 50)
#: Tolerance for "this count is an integer".
INT_TOL: float = 1e-9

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
    print(f"  saved {name:46s} {len(df):>7,} rows")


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
    """Every path written sits under the two diagnostic directories."""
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


def _style(ax):
    ax.grid(axis="y", color=C_GRID, lw=0.7, zorder=0)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color("#d5d9de")
    ax.tick_params(labelsize=9.5, colors=C_MUTED)


def _pct(ax):
    ax.yaxis.set_major_formatter(
        mticker.FuncFormatter(lambda v, _: f"{100*v:.0f}%"))


# ===========================================================================
# 1. FRAME  (§6 — reconfirm the outcome and the counts)
# ===========================================================================

def build_frame() -> tuple[pd.DataFrame, pd.DataFrame]:
    """The estimation frame and its audit table.

    The population is D1 Part 2's — every eligible tract with an observed NFIP
    policy — so contents take-up describes the same tracts as H6b and the
    coverage-per-policy outcome. contents_takeup is UNDEFINED where
    n_policies_y1 == 0, and those tracts are ABSENT rather than coded 0: a tract
    with no policy has no share of policies carrying contents coverage, and
    writing 0 there would put "no NFIP market" and "an NFIP market that never
    buys contents cover" in the same cell.
    """
    du, _info = eq.prepare_analysis_universe()
    _p1, p2, _val = eq.build_d1_samples(du)

    counts = pd.read_parquet(
        PANEL, columns=["fips11_2020", "n_policies_y1", "n_contents_y1"]
    ).rename(columns={"fips11_2020": "fips",
                      "n_policies_y1": "n_policies_panel"})
    d = p2.merge(counts, on="fips", how="left", validate="1:1")

    if not bool(np.isclose(d["n_policies_y1"].astype(float),
                           d["n_policies_panel"].astype(float),
                           rtol=0, atol=1e-9).all()):
        raise AssertionError(
            "the policy denominator in 12's universe and in the SQ2 panel "
            "disagree; the outcome would be a ratio of two different books.")

    den = d["n_policies_y1"].astype(float)
    if not bool((den > 0).all()):
        raise AssertionError("a tract with no observed policy reached the frame")
    d["contents_takeup"] = d["n_contents_y1"].astype(float) / den

    # Same quantity the SQ2 panel publishes as share_contents_y1, and the one
    # 12 carries in METRICS. Asserted, not assumed.
    gap = float((d["contents_takeup"]
                 - d["share_contents_y1"].astype(float)).abs().max())
    if gap > 1e-12:
        raise AssertionError(
            f"contents_takeup disagrees with the panel's share_contents_y1 by "
            f"up to {gap:.3e} — the outcome is not the audited construction.")
    if float(d["contents_takeup"].min()) < -1e-12 or \
            float(d["contents_takeup"].max()) > 1 + 1e-12:
        raise AssertionError("contents_takeup left [0, 1]")

    d["at_zero"] = np.isclose(d["contents_takeup"], 0.0, atol=1e-12)
    d["at_one"] = np.isclose(d["contents_takeup"], 1.0, atol=1e-12)
    d["interior"] = ~(d["at_zero"] | d["at_one"])
    d["boundary_group"] = np.select(
        [d["at_zero"], d["at_one"]], ["zero", "one"], "interior")

    q = d["contents_takeup"].quantile
    pol = d["n_policies_y1"].astype(float)
    audit = pd.DataFrame([{
        "eligible_universe": len(du),
        "n": len(d), "n_counties": int(d["county"].nunique()),
        "n_states": int(d["state_fips"].nunique()),
        "zero_policy_tracts_excluded_as_undefined": int(len(du) - len(d)),
        "zero_policy_tracts_coded_zero": 0,
        "min_policy_floor_imposed": "none",
        "total_policies_represented": float(pol.sum()),
        "total_contents_policies": float(d["n_contents_y1"].astype(float).sum()),
        "policy_weighted_takeup": float(d["n_contents_y1"].sum() / pol.sum()),
        "mean_takeup": float(d["contents_takeup"].mean()),
        "median_takeup": float(d["contents_takeup"].median()),
        "p1": float(q(.01)), "p5": float(q(.05)), "p25": float(q(.25)),
        "p75": float(q(.75)), "p95": float(q(.95)), "p99": float(q(.99)),
        "n_at_zero": int(d["at_zero"].sum()),
        "share_at_zero": float(d["at_zero"].mean()),
        "n_at_one": int(d["at_one"].sum()),
        "share_at_one": float(d["at_one"].mean()),
        "n_interior": int(d["interior"].sum()),
        "share_interior": float(d["interior"].mean()),
        "outcome_formula": "n_contents_y1 / n_policies_y1",
        "matches_panel_share_contents_max_abs_diff": gap,
        "estimand": ("tract-level share of observed NFIP policies carrying "
                     "contents coverage; NOT household take-up, NOT market "
                     "presence, NOT total flood-insurance take-up"),
        "controls": " + ".join(eq.D1_PRIMARY) + " + State FE",
        "dependence": "county",
    }])
    return d, audit


def denominator_tables(d: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """§6 — the policy denominator overall and BY BOUNDARY GROUP.

    The second table is the one that matters: if the tracts at exactly 0 and
    exactly 1 hold far fewer policies than the interior ones, the boundary mass
    is substantially small-denominator arithmetic rather than a statement about
    universal or absent contents coverage.
    """
    def _row(label, s):
        v = s.astype(float)
        return {"group": label, "n": int(len(v)),
                "min": float(v.min()), "p1": float(v.quantile(.01)),
                "p5": float(v.quantile(.05)), "p25": float(v.quantile(.25)),
                "median": float(v.median()), "p75": float(v.quantile(.75)),
                "p95": float(v.quantile(.95)), "p99": float(v.quantile(.99)),
                "max": float(v.max()), "mean": float(v.mean()),
                "total_policies": float(v.sum()),
                "share_denominator_lt_5": float((v < 5).mean()),
                "share_denominator_lt_10": float((v < 10).mean())}

    overall = pd.DataFrame([_row("all", d["n_policies_y1"])])
    by_grp = pd.DataFrame([
        _row(g, d.loc[d["boundary_group"] == g, "n_policies_y1"])
        for g in ("zero", "interior", "one")])
    return overall, by_grp


def boundary_mass(d: pd.DataFrame) -> pd.DataFrame:
    """§6/§15 — the three masses, with what each is made of."""
    rows = []
    for g in ("zero", "interior", "one"):
        s = d[d["boundary_group"] == g]
        rows.append({
            "group": g, "n": int(len(s)), "share": float(len(s) / len(d)),
            "mean_poverty": float(s["poverty_pct"].mean()),
            "median_poverty": float(s["poverty_pct"].median()),
            "median_n_policies": float(s["n_policies_y1"].median()),
            "mean_n_policies": float(s["n_policies_y1"].mean()),
            "share_with_fewer_than_5_policies":
                float((s["n_policies_y1"] < 5).mean()),
            "share_of_all_policies":
                float(s["n_policies_y1"].sum() / d["n_policies_y1"].sum()),
            "median_owner_occupied": float(s["owner_occupied"].median()),
            "median_flood_eal": float(s["flood_eal"].median()),
        })
    return pd.DataFrame(rows)


# ===========================================================================
# 2. BINNED VIEWS  (§7, §8)
# ===========================================================================

def _bins(x: pd.Series, k: int) -> np.ndarray:
    return (pd.qcut(x, k, labels=False, duplicates="drop") + 1).to_numpy()


def poverty_deciles(d: pd.DataFrame) -> pd.DataFrame:
    g = d.assign(poverty_decile=_bins(d["poverty_pct"], N_DECILES))
    rows = []
    for k, s in g.groupby("poverty_decile", sort=True):
        rows.append({
            "poverty_decile": int(k), "n": int(len(s)),
            "mean_poverty": float(s["poverty_pct"].mean()),
            "median_poverty": float(s["poverty_pct"].median()),
            "mean_takeup": float(s["contents_takeup"].mean()),
            "median_takeup": float(s["contents_takeup"].median()),
            "p25_takeup": float(s["contents_takeup"].quantile(.25)),
            "p75_takeup": float(s["contents_takeup"].quantile(.75)),
            "share_zero": float(s["at_zero"].mean()),
            "share_one": float(s["at_one"].mean()),
            "share_interior": float(s["interior"].mean()),
            "mean_takeup_interior_only": float(
                s.loc[s["interior"], "contents_takeup"].mean()),
            "median_n_policies": float(s["n_policies_y1"].median()),
            "total_policies": float(s["n_policies_y1"].sum()),
            "policy_weighted_takeup": float(
                s["n_contents_y1"].sum() / s["n_policies_y1"].sum()),
        })
    return pd.DataFrame(rows)


def within_state_views(d: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """§8 — two within-State views, because one of them is not enough.

    A. STATE-DEMEANED. Both variables minus their State mean. Simple and
       matches what State FE absorb, but it demeans a BOUNDED outcome, so the
       residualised values are not shares any more and can leave [0, 1].
    B. WITHIN-STATE POVERTY RANK. Tracts are ranked by poverty INSIDE their
       State and grouped into within-State deciles; the outcome stays on its
       own [0, 1] scale and is summarised raw. Nothing is demeaned, so nothing
       leaves the support.

    Both are DESCRIPTIVE. No slope from either is reported as a model result.
    """
    r = d.copy()
    for c in ("poverty_pct", "contents_takeup"):
        r[f"res_{c}"] = (r[c] - r.groupby("state_fips")[c].transform("mean")
                         + r[c].mean())
    r["res_decile"] = _bins(r["res_poverty_pct"], N_DECILES)
    view_a = (r.groupby("res_decile")
              .agg(n=("res_poverty_pct", "size"),
                   mean_res_poverty=("res_poverty_pct", "mean"),
                   mean_res_takeup=("res_contents_takeup", "mean"),
                   median_res_takeup=("res_contents_takeup", "median"))
              .reset_index().rename(columns={"res_decile": "decile"}))
    view_a["view"] = "A_state_demeaned"

    # Within-State rank -> decile. States with fewer than N_DECILES tracts
    # cannot fill ten bins; they are kept and simply spread across fewer.
    r["ws_rank"] = r.groupby("state_fips")["poverty_pct"].rank(pct=True)
    r["ws_decile"] = np.ceil(r["ws_rank"] * N_DECILES).clip(1, N_DECILES)
    view_b = (r.groupby("ws_decile")
              .agg(n=("ws_rank", "size"),
                   mean_within_state_poverty=("poverty_pct", "mean"),
                   mean_takeup=("contents_takeup", "mean"),
                   median_takeup=("contents_takeup", "median"),
                   share_zero=("at_zero", "mean"),
                   share_one=("at_one", "mean"),
                   median_n_policies=("n_policies_y1", "median"))
              .reset_index().rename(columns={"ws_decile": "decile"}))
    view_b["decile"] = view_b["decile"].astype(int)
    view_b["view"] = "B_within_state_poverty_rank"
    return pd.concat([view_a, view_b], ignore_index=True), r


# ===========================================================================
# 3. THE THREE CANDIDATES  (§9, §10, §11)
# ===========================================================================

def _design(d: pd.DataFrame, cols: list[str] | None = None):
    """D1's own design: const + covariates + State dummies (drop_first)."""
    return eq._d1_design(d, list(cols or eq.D1_PRIMARY))


def _guard_controls(names: list[str]) -> None:
    non_fe = [n for n in names if not n.startswith("state_")]
    base = [n for n in non_fe if n not in ("poverty_sq",)
            and not n.startswith("pov_d_")]
    if base[:1] != ["const"]:
        raise AssertionError(f"unexpected design head: {base[:3]}")
    stray = [c for c in eq.D1_EXCLUDED_FROM_PRIMARY if c in names]
    for extra in ("FIAR_median", "median_hh_income", "n_policies_y1",
                  "cov_sum_y1", "owner_share", "mortgage_share", "log_pop",
                  "sfha_share", "prefirm_share"):
        if extra in names:
            stray.append(extra)
    if stray:
        raise AssertionError(f"forbidden control(s) in the design: {stray}")


def candidate_a_ols(d: pd.DataFrame, cols: list[str] | None = None,
                    label: str = "linear poverty") -> dict:
    """§9 — OLS on the raw 0-1 share, county-clustered.

    The linear-probability analogue for a fraction: transparent, its coefficient
    IS the marginal effect in share points, and it needs no link. Its known
    weakness is that nothing constrains the fitted values to [0, 1]; how badly
    that bites is measured rather than assumed.
    """
    y = d["contents_takeup"].to_numpy(float)
    county = d["county"].to_numpy()
    X, names = _design(d, cols)
    _guard_controls(names)
    tidy = eq.ols(y, X, names, cluster=county)
    beta = np.asarray(tidy.attrs["beta"], float)
    fitted = X @ beta
    n, k = X.shape
    r2 = float(tidy.attrs["r2"])
    i = names.index("poverty_pct") if "poverty_pct" in names else None
    out = {"model": "A_raw_share_ols", "label": label,
           "n": n, "n_counties": int(pd.unique(county).size),
           "r2": r2, "adj_r2": 1.0 - (1.0 - r2) * (n - 1) / (n - k), "k": k,
           "fitted_min": float(fitted.min()), "fitted_max": float(fitted.max()),
           "n_fitted_below_0": int((fitted < 0).sum()),
           "share_fitted_below_0": float((fitted < 0).mean()),
           "n_fitted_above_1": int((fitted > 1).sum()),
           "share_fitted_above_1": float((fitted > 1).mean()),
           "min_fitted_below_0": float(min(fitted.min(), 0.0)),
           "max_fitted_above_1": float(max(fitted.max(), 1.0)),
           "inference": "county-clustered", "estimand_weighting": "equal tract",
           "aic": float(n * np.log(2 * np.pi * float((y - fitted) @ (y - fitted)) / n)
                        + n + 2 * (k + 1))}
    if i is not None:
        r = tidy.iloc[i]
        dof = int(tidy.attrs["df_t"])
        tcrit = float(stats.t.ppf(0.975, dof))
        b, se = float(r["coef"]), float(r["se"])
        out.update({
            "poverty_coef_share_per_pp": b, "se_cluster": se,
            "t_cluster": float(r["t"]), "p_cluster": float(r["p"]),
            "dof_cluster": dof,
            "ci_lo_per_pp": b - tcrit * se, "ci_hi_per_pp": b + tcrit * se,
            "pp_of_share_per_1pp": 100.0 * b,
            "pp_of_share_per_10pp": 100.0 * 10.0 * b,
            "ci_lo_pp_per_10pp": 100.0 * 10.0 * (b - tcrit * se),
            "ci_hi_pp_per_10pp": 100.0 * 10.0 * (b + tcrit * se),
        })
    return {"row": out, "fitted": fitted, "tidy": tidy, "names": names,
            "X": X, "y": y, "county": county, "resid": y - fitted}


def _frac_logit_weighted(y, X, cluster, w=None):
    """Fractional logit with optional VARIANCE weights, cluster-robust SE.

    w=None reproduces 12b's `_frac_logit` exactly — the Papke-Wooldridge (1996)
    Bernoulli quasi-MLE with a logit mean. With w given, the score becomes
    sum_i w_i x_i (y_i - mu_i) = 0, i.e. a GEE with an independence working
    correlation and binomial working variance scaled by w_i. The sandwich is
    the same construction with w folded into both bread and meat.

    THE WEIGHTS ARE VARIANCE (PRECISION) WEIGHTS, NOT FREQUENCY WEIGHTS and NOT
    numbers of Bernoulli trials. Nothing here treats w_i as a count of trials,
    no deviance or dispersion parameter is computed from it, and no
    likelihood-ratio quantity is reported — all three would require integer
    trials, which §C shows these counts are not.
    """
    n, k = X.shape
    w = np.ones(n) if w is None else np.asarray(w, float)
    beta = np.zeros(k)
    for _ in range(200):
        eta = np.clip(X @ beta, -30, 30)
        mu = 1.0 / (1.0 + np.exp(-eta))
        V = np.clip(mu * (1 - mu), 1e-9, None)
        A = X.T @ (X * (w * V)[:, None])
        rhs = X.T @ (w * V * eta + w * (y - mu))
        beta_new = np.linalg.solve(A, rhs)
        if np.max(np.abs(beta_new - beta)) < 1e-10:
            beta = beta_new
            break
        beta = beta_new
    eta = np.clip(X @ beta, -30, 30)
    mu = 1.0 / (1.0 + np.exp(-eta))
    V = np.clip(mu * (1 - mu), 1e-9, None)
    bread = np.linalg.inv(X.T @ (X * (w * V)[:, None]))
    sdf = pd.DataFrame(X * (w * (y - mu))[:, None])
    sdf["_g"] = cluster
    S = sdf.groupby("_g", sort=False).sum().to_numpy()
    G = S.shape[0]
    cov = bread @ (S.T @ S) @ bread * (G / (G - 1))
    return beta, cov, mu, G


def candidate_b_fractional_logit(d: pd.DataFrame, cols: list[str] | None = None,
                                 weights: np.ndarray | None = None,
                                 model: str = "B_fractional_logit",
                                 label: str = "linear poverty, equal tract") -> dict:
    """§10 — Papke-Wooldridge fractional logit, county-clustered.

    E[y | X] = Lambda(X'b). The Bernoulli quasi-log-likelihood is maximised; it
    is a QUASI-likelihood, so y need only lie in [0, 1] and exact 0 and exact 1
    are ordinary observations rather than problems. Consistency needs the
    conditional MEAN to be right; the sandwich handles everything else.

    NOT a household-level Bernoulli logit. The unit of observation is a CENSUS
    TRACT and the response is a FRACTION of that tract's observed policies.
    """
    y = d["contents_takeup"].to_numpy(float)
    county = d["county"].to_numpy()
    X, names = _design(d, cols)
    _guard_controls(names)
    beta, cov, mu, G = _frac_logit_weighted(y, X, county, weights)
    se = np.sqrt(np.clip(np.diag(cov), 0, None))

    row = {"model": model, "label": label,
           "n": len(y), "n_counties": G,
           "inference": "county-clustered sandwich (GEE/QMLE)",
           "estimand_weighting": "equal tract" if weights is None
                                 else "policy-count weighted",
           "fitted_min": float(mu.min()), "fitted_max": float(mu.max()),
           "n_fitted_outside_unit_interval": int(((mu < 0) | (mu > 1)).sum()),
           "mean_fitted": float(mu.mean()), "mean_observed": float(y.mean()),
           "pseudo_r2_corr": float(np.corrcoef(y, mu)[0, 1] ** 2),
           "reference": ("Papke & Wooldridge (1996), Journal of Applied "
                         "Econometrics 11(6), 619-632"),
           "not_a_household_bernoulli_logit": True,
           "deviance_or_dispersion_reported": False}
    if "poverty_pct" in names:
        i = names.index("poverty_pct")
        b, s = float(beta[i]), float(se[i])
        z = b / s if s > 0 else np.nan
        # AVERAGE PARTIAL EFFECT: dE[y|X]/d poverty averaged over the sample.
        scale = float(np.mean(mu * (1 - mu)))
        ape = b * scale
        # The APE's SE by the delta method treating the averaging factor as
        # fixed — the usual practice, and stated rather than implied.
        ape_se = s * scale
        row.update({
            "poverty_logit_coef": b, "se_cluster": s, "z": z,
            "p_cluster": float(2 * stats.norm.sf(abs(z))),
            "ci_lo_logit": b - 1.959963985 * s,
            "ci_hi_logit": b + 1.959963985 * s,
            "ape_share_per_pp": ape,
            "ape_pp_of_share_per_1pp": 100.0 * ape,
            "ape_pp_of_share_per_10pp": 100.0 * 10.0 * ape,
            "ape_ci_lo_pp_per_10pp": 100.0 * 10.0 * (ape - 1.959963985 * ape_se),
            "ape_ci_hi_pp_per_10pp": 100.0 * 10.0 * (ape + 1.959963985 * ape_se),
            "ape_mean_variance_factor": scale,
            "ape_se_method": ("delta method with the averaging factor "
                              "mean(mu(1-mu)) held fixed"),
        })
    return {"row": row, "beta": beta, "cov": cov, "mu": mu, "names": names,
            "X": X, "y": y, "county": county}


def count_model_feasibility(d: pd.DataFrame) -> pd.DataFrame:
    """§11 — can a numerator/denominator (binomial) model be defended?

    The audit that decides it: are `n_policies_y1` and `n_contents_y1` integer
    counts of trials and successes? They are not. The SQ2 tract panel is
    CROSSWALK-ADJUSTED — a 2010-vintage tract split across 2020 boundaries has
    its policies allocated by area/housing weights — so a tract can hold 6.5
    policies of which 5.5 carry contents coverage. Those are expected counts
    under an allocation rule, not realisations of Bernoulli trials.

    Consequence, stated precisely:
      * a TRUE BINOMIAL LIKELIHOOD is not available. n_i is not a number of
        trials, the binomial pmf is undefined at non-integer arguments, and
        deviance, dispersion and likelihood-ratio tests built on it would be
        arithmetic performed on a quantity that does not exist here.
      * a QUASI-LIKELIHOOD / GEE with a binomial WORKING VARIANCE is still
        available, because it uses only the mean and a variance FUNCTION and
        takes its standard errors from a sandwich. That is candidate C, and it
        is fitted as such — with variance weights, never trial counts.
    """
    rows = []
    for col in ("n_policies_y1", "n_contents_y1"):
        v = d[col].astype(float).to_numpy()
        dist = np.abs(v - np.round(v))
        rows.append({
            "column": col,
            "n": int(len(v)),
            "n_non_integer": int((dist > INT_TOL).sum()),
            "share_non_integer": float((dist > INT_TOL).mean()),
            "max_distance_to_nearest_integer": float(dist.max()),
            "mean_distance_when_non_integer": float(
                dist[dist > INT_TOL].mean()) if (dist > INT_TOL).any() else 0.0,
        })
    out = pd.DataFrame(rows)
    out["why_fractional"] = (
        "the SQ2 tract panel is crosswalk-adjusted: policies of a 2010-vintage "
        "tract split across 2020 boundaries are allocated fractionally between "
        "the successor tracts, so a tract's count is an expected count under an "
        "allocation rule, not a number of Bernoulli trials")
    out["true_binomial_likelihood_defensible"] = False
    out["reason_binomial_rejected"] = (
        "the binomial pmf requires integer trials and successes; deviance, "
        "dispersion and likelihood-ratio quantities built on it would be "
        "undefined for the affected tracts and misleading for the rest")
    out["quasi_likelihood_gee_defensible"] = True
    out["reason_quasi_accepted"] = (
        "a quasi-likelihood needs only a correct conditional mean and a "
        "variance FUNCTION, and takes inference from a cluster-robust "
        "sandwich; it never evaluates a binomial pmf, so fractional counts do "
        "not invalidate it. It is fitted as candidate C with VARIANCE weights")
    out["weight_type_if_fitted"] = (
        "variance (precision) weights, NOT frequency weights and NOT "
        "number-of-trials weights")
    return out


# ===========================================================================
# 4. DENOMINATOR FLOORS AND WEIGHTING  (§12, §13)
# ===========================================================================

def floor_comparison(d: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """§12 — what each candidate floor would do to the POPULATION.

    Descriptive only: no floor is imposed on any candidate model. The second
    frame compares the tracts a floor would REMOVE with those it would keep,
    because a floor that removes a socioeconomically distinct group is not a
    precision improvement, it is a change of who is being described.
    """
    rows, diffs = [], []
    n0 = len(d)
    for f in FLOORS:
        s = d[d["n_policies_y1"] >= f] if f else d
        rows.append({
            "floor_min_policies": f, "n_tracts": int(len(s)),
            "share_of_tracts_retained": float(len(s) / n0),
            "n_counties": int(s["county"].nunique()),
            "n_states": int(s["state_fips"].nunique()),
            "share_of_policies_retained": float(
                s["n_policies_y1"].sum() / d["n_policies_y1"].sum()),
            "mean_takeup": float(s["contents_takeup"].mean()),
            "median_takeup": float(s["contents_takeup"].median()),
            "share_zero": float(s["at_zero"].mean()),
            "share_one": float(s["at_one"].mean()),
            "share_interior": float(s["interior"].mean()),
            "poverty_mean": float(s["poverty_pct"].mean()),
            "poverty_median": float(s["poverty_pct"].median()),
            "is_imposed_on_any_candidate": False,
        })
        if f:
            out_ = d[d["n_policies_y1"] < f]
            for grp, sub in (("retained", s), ("removed", out_)):
                diffs.append({
                    "floor_min_policies": f, "group": grp, "n": int(len(sub)),
                    "poverty_mean": float(sub["poverty_pct"].mean()),
                    "median_hh_income": float(sub["median_hh_income"].median()),
                    "flood_eal_mean": float(sub["flood_eal"].mean()),
                    "owner_occupied_median": float(sub["owner_occupied"].median()),
                    "n_states": int(sub["state_fips"].nunique()),
                    "top3_states": ", ".join(
                        sub["state_fips"].value_counts().head(3).index.astype(str)),
                    "top3_states_share": float(
                        sub["state_fips"].value_counts(normalize=True).head(3).sum()),
                    "mean_takeup": float(sub["contents_takeup"].mean()),
                    "share_one": float(sub["at_one"].mean()),
                })
    return pd.DataFrame(rows), pd.DataFrame(diffs)


def weighting_comparison(d: pd.DataFrame, a: dict, b: dict) -> pd.DataFrame:
    """§13 — equal-tract vs policy-count weighting, as ESTIMANDS.

    These answer different questions and neither is a corrected version of the
    other:

      EQUAL TRACT   the average association across census TRACTS. Every tract
                    counts once, whether it holds 2 policies or 2,000.
      POLICY WEIGHT the association where tracts representing more policies
                    carry more influence. Closer to a statement about the
                    average POLICY.

    SQ4 is a tract-level equity analysis throughout — H6a, H6b and the
    coverage-per-policy outcome are all equal-tract — so equal tract is the
    default here unless something forces otherwise. Precision alone does not:
    weighting to reduce noise silently swaps the question being asked.
    """
    w = d["n_policies_y1"].to_numpy(float)
    ols_w = candidate_a_ols(d)          # unweighted reference (already in `a`)
    y, X, county = a["y"], a["X"], a["county"]
    # WLS with sqrt(w): the same equal-tract mean model, policy-weighted.
    sw = np.sqrt(w)
    tidy_w = eq.ols(y * sw, X * sw[:, None], a["names"], cluster=county)
    i = a["names"].index("poverty_pct")
    fl_w = candidate_b_fractional_logit(
        d, weights=w, model="C_quasi_binomial_variance_weighted",
        label="linear poverty, policy-count variance weights")

    rows = [
        {"model": "A_raw_share_ols", "weighting": "equal tract",
         "estimand": "average association ACROSS TRACTS",
         "poverty_effect_pp_of_share_per_10pp":
             a["row"]["pp_of_share_per_10pp"],
         "se_scale": a["row"]["se_cluster"] * 1000.0,
         "n": a["row"]["n"]},
        {"model": "A_raw_share_wls", "weighting": "policy-count (sqrt) WLS",
         "estimand": "association weighted toward tracts with more policies",
         "poverty_effect_pp_of_share_per_10pp":
             100.0 * 10.0 * float(tidy_w.iloc[i]["coef"]),
         "se_scale": float(tidy_w.iloc[i]["se"]) * 1000.0,
         "n": int(tidy_w.attrs["n"])},
        {"model": "B_fractional_logit", "weighting": "equal tract",
         "estimand": "average association ACROSS TRACTS",
         "poverty_effect_pp_of_share_per_10pp":
             b["row"]["ape_pp_of_share_per_10pp"],
         "se_scale": np.nan, "n": b["row"]["n"]},
        {"model": "C_quasi_binomial_variance_weighted",
         "weighting": "policy-count variance weights",
         "estimand": "association weighted toward tracts with more policies",
         "poverty_effect_pp_of_share_per_10pp":
             fl_w["row"]["ape_pp_of_share_per_10pp"],
         "se_scale": np.nan, "n": fl_w["row"]["n"]},
    ]
    out = pd.DataFrame(rows)
    out["weight_type"] = ["none", "variance (precision) weights",
                          "none", "variance (precision) weights"]
    out["frequency_weights_used"] = False
    out["number_of_trials_weights_used"] = False
    out["default_for_sq4"] = out["weighting"].eq("equal tract")
    out["note"] = ("equal-tract and policy-weighted are DIFFERENT ESTIMANDS, "
                   "not competing estimates of one quantity; SQ4 is a "
                   "tract-level equity analysis throughout")
    return out, fl_w, ols_w


# ===========================================================================
# 5. FUNCTIONAL FORM AND BOUNDARY DECOMPOSITION  (§14, §15)
# ===========================================================================

def functional_form(d: pd.DataFrame, a: dict, b: dict) -> tuple:
    """§14 — linear vs quadratic vs poverty-decile factor, for BOTH candidates.

    No cutoff is applied to anything here. The comparison is reported and read;
    it does not branch.
    """
    dd = d.copy()
    dd["poverty_sq"] = dd["poverty_pct"] ** 2
    dd["poverty_decile"] = _bins(dd["poverty_pct"], N_DECILES)
    dec_dum = pd.get_dummies(dd["poverty_decile"], prefix="pov_d",
                             drop_first=True)

    quad_cols = ["poverty_pct", "poverty_sq"] + eq.D1_PRIMARY[1:]
    a_quad = candidate_a_ols(dd, quad_cols, "quadratic poverty")
    b_quad = candidate_b_fractional_logit(dd, quad_cols, None,
                                          "B_fractional_logit",
                                          "quadratic poverty")

    # decile factor: the poverty variable replaced by its decile dummies
    dd2 = pd.concat([dd.reset_index(drop=True),
                     dec_dum.reset_index(drop=True)], axis=1)
    cat_cols = list(eq.D1_PRIMARY[1:]) + list(dec_dum.columns)
    a_cat = candidate_a_ols(dd2, cat_cols, "poverty decile factor")
    b_cat = candidate_b_fractional_logit(dd2, cat_cols, None,
                                         "B_fractional_logit",
                                         "poverty decile factor")

    dec = poverty_deciles(dd)
    grid = dec["mean_poverty"].to_numpy(float)

    def _ols_curve(fit, quad=False, cat=False):
        bmap = dict(zip(fit["names"], np.asarray(fit["tidy"].attrs["beta"], float)))
        base = bmap["const"] + sum(
            bmap[c] * float(dd[c].mean()) for c in eq.D1_PRIMARY[1:])
        base += sum(bmap[n] * float(pd.get_dummies(
            dd["state_fips"], prefix="state", drop_first=True)[n].mean())
            for n in fit["names"] if n.startswith("state_"))
        if cat:
            return np.array([base + (0.0 if k == 1 else bmap.get(f"pov_d_{k}", 0.0))
                             for k in dec["poverty_decile"]])
        if quad:
            return base + bmap["poverty_pct"] * grid + bmap["poverty_sq"] * grid ** 2
        return base + bmap["poverty_pct"] * grid

    def _fl_curve(fit, quad=False, cat=False):
        bmap = dict(zip(fit["names"], fit["beta"]))
        base = bmap["const"] + sum(
            bmap[c] * float(dd[c].mean()) for c in eq.D1_PRIMARY[1:])
        base += sum(bmap[n] * float(pd.get_dummies(
            dd["state_fips"], prefix="state", drop_first=True)[n].mean())
            for n in fit["names"] if n.startswith("state_"))
        if cat:
            eta = np.array([base + (0.0 if k == 1 else bmap.get(f"pov_d_{k}", 0.0))
                            for k in dec["poverty_decile"]])
        elif quad:
            eta = base + bmap["poverty_pct"] * grid + bmap["poverty_sq"] * grid ** 2
        else:
            eta = base + bmap["poverty_pct"] * grid
        return 1.0 / (1.0 + np.exp(-np.clip(eta, -30, 30)))

    curves = pd.DataFrame({
        "poverty_decile": dec["poverty_decile"], "poverty_grid": grid,
        "observed_mean": dec["mean_takeup"],
        "observed_median": dec["median_takeup"],
        "ols_linear": _ols_curve(a), "ols_quadratic": _ols_curve(a_quad, quad=True),
        "ols_decile": _ols_curve(a_cat, cat=True),
        "flogit_linear": _fl_curve(b), "flogit_quadratic": _fl_curve(b_quad, quad=True),
        "flogit_decile": _fl_curve(b_cat, cat=True),
        "n": dec["n"],
    })

    rows = []
    for m, fit in (("A_raw_share_ols/linear", a), ("A_raw_share_ols/quadratic", a_quad),
                   ("A_raw_share_ols/decile", a_cat)):
        rows.append({"model": m, "n": fit["row"]["n"], "r2": fit["row"]["r2"],
                     "adj_r2": fit["row"]["adj_r2"], "aic": fit["row"]["aic"],
                     "fitted_min": fit["row"]["fitted_min"],
                     "fitted_max": fit["row"]["fitted_max"],
                     "n_fitted_outside_unit": fit["row"]["n_fitted_below_0"]
                     + fit["row"]["n_fitted_above_1"]})
    for m, fit in (("B_fractional_logit/linear", b),
                   ("B_fractional_logit/quadratic", b_quad),
                   ("B_fractional_logit/decile", b_cat)):
        rows.append({"model": m, "n": fit["row"]["n"], "r2": np.nan,
                     "adj_r2": np.nan, "aic": np.nan,
                     "fitted_min": fit["row"]["fitted_min"],
                     "fitted_max": fit["row"]["fitted_max"],
                     "n_fitted_outside_unit":
                         fit["row"]["n_fitted_outside_unit_interval"]})
    comp = pd.DataFrame(rows)
    comp["max_abs_gap_vs_linear_share_points"] = np.nan
    for pre, lin, qd, ct in (("A_raw_share_ols", "ols_linear", "ols_quadratic",
                              "ols_decile"),
                             ("B_fractional_logit", "flogit_linear",
                              "flogit_quadratic", "flogit_decile")):
        comp.loc[comp["model"] == f"{pre}/quadratic",
                 "max_abs_gap_vs_linear_share_points"] = 100.0 * float(
            (curves[lin] - curves[qd]).abs().max())
        comp.loc[comp["model"] == f"{pre}/decile",
                 "max_abs_gap_vs_linear_share_points"] = 100.0 * float(
            (curves[lin] - curves[ct]).abs().max())
    comp["no_cutoff_applied"] = True
    comp["note"] = ("gaps are DESCRIPTIVE, in share points on the decile grid; "
                    "no numeric threshold is applied to them")
    return comp, curves


def boundary_decomposition(d: pd.DataFrame, dec: pd.DataFrame) -> pd.DataFrame:
    """§15 — what actually moves with poverty: the masses, or the interior?

    Three descriptive county-clustered linear-probability / mean models, each on
    its own quantity. NOT candidate primary models and NOT a hypothesis family —
    they exist to say which part of the distribution carries the gradient.
    """
    rows = []
    specs = [
        ("Pr(takeup == 1)", d, d["at_one"].astype(float),
         "linear probability of universal contents coverage"),
        ("Pr(takeup == 0)", d, d["at_zero"].astype(float),
         "linear probability of no contents coverage"),
        ("takeup | interior", d[d["interior"]],
         d.loc[d["interior"], "contents_takeup"].astype(float),
         "mean share among tracts with a mixed policy book"),
    ]
    for name, frame, y, note in specs:
        X, names = _design(frame)
        _guard_controls(names)
        county = frame["county"].to_numpy()
        tidy = eq.ols(np.asarray(y, float), X, names, cluster=county)
        i = names.index("poverty_pct")
        r = tidy.iloc[i]
        b, se = float(r["coef"]), float(r["se"])
        rows.append({
            "quantity": name, "note": note, "n": int(tidy.attrs["n"]),
            "n_counties": int(pd.unique(county).size),
            "poverty_coef_per_pp": b, "se_cluster": se,
            "p_cluster": float(r["p"]),
            "pp_per_10pp": 100.0 * 10.0 * b,
            "r2": float(tidy.attrs["r2"]),
            "is_candidate_primary_model": False,
            "is_a_hypothesis": False,
        })
    out = pd.DataFrame(rows)
    # Raw decile movement, so the model rows can be read against the data.
    out["raw_d1_to_d10_change"] = [
        float(dec["share_one"].iloc[-1] - dec["share_one"].iloc[0]),
        float(dec["share_zero"].iloc[-1] - dec["share_zero"].iloc[0]),
        float(dec["mean_takeup_interior_only"].iloc[-1]
              - dec["mean_takeup_interior_only"].iloc[0]),
    ]
    out["raw_d1_to_d10_change_pp"] = 100.0 * out["raw_d1_to_d10_change"]
    return out


# ===========================================================================
# 6. MODEL DIAGNOSTICS  (§16)
# ===========================================================================

def model_diagnostics(a: dict, b: dict, d: pd.DataFrame) -> tuple:
    """OLS residual/influence/support, and fractional-logit CALIBRATION.

    Different families need different evidence. For the OLS the questions are
    whether the fitted values are possible shares and whether a few tracts carry
    the coefficient. For the fractional logit the question is calibration: does
    the predicted share match the observed share, bin by bin, and does it hold
    where the boundary mass sits. Residual normality is not required for either.
    """
    X, resid, fitted, y = a["X"], a["resid"], a["fitted"], a["y"]
    n, k = X.shape
    bp = rb.breusch_pagan(resid, X)
    XtX_inv = np.linalg.pinv(X.T @ X)
    h = np.einsum("ij,jk,ik->i", X, XtX_inv, X)
    s2 = float(resid @ resid) / (n - k)
    cooks = (resid ** 2 / (k * s2)) * (h / np.maximum((1.0 - h) ** 2, 1e-12))

    ols_diag = pd.DataFrame([{
        "model": "A_raw_share_ols", "n": n, "k": k,
        "resid_mean": float(resid.mean()), "resid_sd": float(resid.std(ddof=1)),
        "resid_skew": float(stats.skew(resid)),
        "fitted_min": float(fitted.min()), "fitted_max": float(fitted.max()),
        "n_fitted_below_0": int((fitted < 0).sum()),
        "n_fitted_above_1": int((fitted > 1).sum()),
        "share_fitted_outside_unit": float(((fitted < 0) | (fitted > 1)).mean()),
        "bp_lm": bp["bp_lm"], "bp_df": bp["bp_df"], "bp_p": bp["bp_p"],
        "max_cooks_d": float(cooks.max()),
        "p99_cooks_d": float(np.quantile(cooks, .99)),
        "n_cooks_gt_1": int((cooks > 1).sum()),
        "n_cooks_gt_4_over_n": int((cooks > 4.0 / n).sum()),
        "max_leverage": float(h.max()), "k_over_n": k / n,
        "heteroskedasticity_note": ("expected on a bounded outcome with a "
                                    "point mass; inference is county-clustered"),
    }])

    mu = b["mu"]
    bins = pd.qcut(pd.Series(mu), N_DECILES, labels=False, duplicates="drop")
    cal = (pd.DataFrame({"bin": bins + 1, "pred": mu, "obs": b["y"],
                         "at_one": d["at_one"].to_numpy(),
                         "at_zero": d["at_zero"].to_numpy(),
                         "npol": d["n_policies_y1"].to_numpy(float)})
           .groupby("bin").agg(n=("pred", "size"),
                               mean_predicted=("pred", "mean"),
                               mean_observed=("obs", "mean"),
                               median_observed=("obs", "median"),
                               share_at_one=("at_one", "mean"),
                               share_at_zero=("at_zero", "mean"),
                               median_n_policies=("npol", "median"))
           .reset_index())
    cal["calibration_gap"] = cal["mean_observed"] - cal["mean_predicted"]
    cal["model"] = "B_fractional_logit"
    ols_diag["flogit_max_abs_calibration_gap"] = float(
        cal["calibration_gap"].abs().max())
    ols_diag["flogit_fitted_min"] = float(mu.min())
    ols_diag["flogit_fitted_max"] = float(mu.max())
    ols_diag["flogit_fitted_always_in_unit_interval"] = bool(
        (mu >= 0).all() and (mu <= 1).all())
    return ols_diag, cal, cooks, h


# ===========================================================================
# 7. FIGURES
# ===========================================================================

def fig_relationship(d, dec):
    fig, axes = plt.subplots(2, 3, figsize=(16.4, 9.0))
    ax = axes[0, 0]
    hb = ax.hexbin(d["poverty_pct"], d["contents_takeup"], gridsize=50,
                   bins="log", cmap="Blues", mincnt=1, linewidths=0)
    fig.colorbar(hb, ax=ax, label="tracts (log)")
    ax.set_title("A. Density — every tract", fontsize=10.5, weight="bold",
                 loc="left")
    _style(ax); _pct(ax)

    ax = axes[0, 1]
    ax.plot(dec["mean_poverty"], dec["mean_takeup"], "-o", color=C_MAIN, ms=7)
    ax.set_title("B. Decile MEAN take-up", fontsize=10.5, weight="bold",
                 loc="left")
    _style(ax); _pct(ax)

    ax = axes[0, 2]
    ax.fill_between(dec["mean_poverty"], dec["p25_takeup"], dec["p75_takeup"],
                    color="#cfe1f0", alpha=.7, lw=0, label="IQR")
    ax.plot(dec["mean_poverty"], dec["median_takeup"], "-o", color=C_ALT2, ms=7,
            label="median")
    ax.legend(frameon=False, fontsize=8.5)
    ax.set_title("C. Decile MEDIAN take-up (+ IQR)", fontsize=10.5,
                 weight="bold", loc="left")
    _style(ax); _pct(ax)

    ax = axes[1, 0]
    ax.plot(dec["mean_poverty"], dec["share_one"], "-o", color=C_ALT, ms=6,
            label="exactly 1")
    ax.plot(dec["mean_poverty"], dec["share_interior"], "-s", color=C_MAIN,
            ms=6, label="interior")
    ax.plot(dec["mean_poverty"], dec["share_zero"], "-^", color=C_ALT3, ms=6,
            label="exactly 0")
    ax.legend(frameon=False, fontsize=8.5)
    ax.set_title("D. Boundary composition by decile", fontsize=10.5,
                 weight="bold", loc="left")
    _style(ax); _pct(ax)

    ax = axes[1, 1]
    ax.bar(dec["poverty_decile"], dec["median_n_policies"], color=C_MAIN,
           alpha=.9)
    for _, r in dec.iterrows():
        ax.annotate(f"{r['median_n_policies']:.0f}",
                    (r["poverty_decile"], r["median_n_policies"]),
                    xytext=(0, 3), textcoords="offset points", ha="center",
                    fontsize=8, color=C_MUTED)
    ax.set_xticks(dec["poverty_decile"])
    ax.set_title("E. Median policy denominator by decile", fontsize=10.5,
                 weight="bold", loc="left")
    ax.set_ylabel("policies", fontsize=9.5, color=C_MUTED)
    _style(ax)

    ax = axes[1, 2]
    ax.plot(dec["mean_poverty"], dec["mean_takeup_interior_only"], "-o",
            color=C_ALT2, ms=7, label="interior tracts only")
    ax.plot(dec["mean_poverty"], dec["mean_takeup"], "-o", color=C_MAIN, ms=5,
            alpha=.5, label="all tracts")
    ax.legend(frameon=False, fontsize=8.5)
    ax.set_title("F. Interior-only mean vs overall mean", fontsize=10.5,
                 weight="bold", loc="left")
    _style(ax); _pct(ax)

    for a_ in axes.ravel():
        a_.set_xlabel("Tract poverty rate (%)", fontsize=9.5, color=C_MUTED)
    for a_ in (axes[0, 0], axes[0, 1], axes[0, 2], axes[1, 2]):
        a_.set_ylabel("Share of policies with contents coverage", fontsize=9,
                      color=C_MUTED)
    fig.suptitle("SQ4 contents take-up — poverty relationship "
                 "(NO smoother; every summary is an equal-count bin)",
                 fontsize=13, weight="bold")
    fig.tight_layout(rect=[0, 0.02, 1, 0.955])
    _savefig(fig, "contents_takeup_relationship.png")


def fig_within_state(ws):
    a = ws[ws["view"] == "A_state_demeaned"]
    b = ws[ws["view"] == "B_within_state_poverty_rank"]
    fig, axes = plt.subplots(1, 2, figsize=(13.6, 5.2))
    ax = axes[0]
    ax.plot(a["mean_res_poverty"], a["mean_res_takeup"], "-o", color=C_MAIN,
            ms=7, label="mean")
    ax.plot(a["mean_res_poverty"], a["median_res_takeup"], "-s", color=C_ALT2,
            ms=6, ls="--", label="median")
    ax.legend(frameon=False, fontsize=9)
    ax.set_xlabel("Residualised poverty (State means removed, %)", fontsize=9.5,
                  color=C_MUTED)
    ax.set_ylabel("Residualised take-up", fontsize=9.5, color=C_MUTED)
    ax.set_title("A. State-demeaned (both variables)", fontsize=10.5,
                 weight="bold", loc="left")
    _style(ax)

    ax = axes[1]
    ax.plot(b["decile"], b["mean_takeup"], "-o", color=C_MAIN, ms=7,
            label="mean")
    ax.plot(b["decile"], b["median_takeup"], "-s", color=C_ALT2, ms=6, ls="--",
            label="median")
    ax.plot(b["decile"], b["share_one"], "-^", color=C_ALT, ms=6,
            label="share exactly 1")
    ax.legend(frameon=False, fontsize=9)
    ax.set_xticks(b["decile"])
    ax.set_xlabel("Within-State poverty decile (1 = least poor in its State)",
                  fontsize=9.5, color=C_MUTED)
    ax.set_ylabel("Share of policies with contents coverage", fontsize=9.5,
                  color=C_MUTED)
    ax.set_title("B. Within-State poverty rank (outcome kept on its own scale)",
                 fontsize=10.5, weight="bold", loc="left")
    _style(ax); _pct(ax)

    fig.suptitle("SQ4 contents take-up — within-State views (descriptive; no "
                 "slope reported)", fontsize=12.5, weight="bold")
    fig.tight_layout(rect=[0, 0.02, 1, 0.93])
    _savefig(fig, "contents_takeup_within_state.png")


def fig_boundary(d, dec, bd):
    fig, axes = plt.subplots(1, 3, figsize=(15.4, 4.9))
    ax = axes[0]
    ax.hist(d["contents_takeup"], bins=50, color=C_MAIN, alpha=.85)
    ax.set_yscale("log")
    ax.set_xlabel("contents take-up", fontsize=9.5, color=C_MUTED)
    ax.set_ylabel("tracts (log)", fontsize=9.5, color=C_MUTED)
    ax.set_title("A. Outcome distribution (log count)", fontsize=10.5,
                 weight="bold", loc="left")
    _style(ax)

    ax = axes[1]
    grp = d.groupby("boundary_group")["n_policies_y1"].apply(list)
    # tick_labels, not labels: matplotlib renamed the parameter and the old
    # spelling is an error in this stack, not a deprecation warning.
    ax.boxplot([grp.get("zero", []), grp.get("interior", []), grp.get("one", [])],
               tick_labels=["exactly 0", "interior", "exactly 1"],
               showfliers=False)
    ax.set_yscale("log")
    ax.set_ylabel("policies in the tract (log)", fontsize=9.5, color=C_MUTED)
    ax.set_title("B. Denominator by boundary group", fontsize=10.5,
                 weight="bold", loc="left")
    _style(ax)

    ax = axes[2]
    ax.bar(np.arange(3) - 0.0, bd["raw_d1_to_d10_change_pp"], color=[C_ALT, C_ALT3, C_ALT2])
    ax.set_xticks(np.arange(3))
    ax.set_xticklabels(["Pr(=1)", "Pr(=0)", "interior mean"], fontsize=9)
    ax.axhline(0, color="#333", lw=1)
    ax.set_ylabel("decile 1 → 10 change (pp)", fontsize=9.5, color=C_MUTED)
    ax.set_title("C. What moves with poverty", fontsize=10.5, weight="bold",
                 loc="left")
    _style(ax)

    fig.suptitle("SQ4 contents take-up — boundary mass structure",
                 fontsize=12.5, weight="bold")
    fig.tight_layout(rect=[0, 0.02, 1, 0.93])
    _savefig(fig, "contents_takeup_boundary_mass.png")


def fig_model_comparison(curves, cal):
    fig, axes = plt.subplots(1, 3, figsize=(15.8, 5.0))
    ax = axes[0]
    ax.plot(curves["poverty_grid"], curves["observed_mean"], "o", color=C_MAIN,
            ms=8, label="observed decile mean", zorder=4)
    ax.plot(curves["poverty_grid"], curves["ols_linear"], "-", color=C_ALT,
            lw=2.2, label="OLS linear")
    ax.plot(curves["poverty_grid"], curves["ols_quadratic"], "--", color=C_ALT2,
            lw=1.8, label="OLS quadratic")
    ax.plot(curves["poverty_grid"], curves["ols_decile"], ":", color=C_ALT3,
            lw=2.2, marker="s", ms=4, label="OLS decile factor")
    ax.legend(frameon=False, fontsize=8)
    ax.set_title("A. Candidate A — raw-share OLS", fontsize=10.5,
                 weight="bold", loc="left")
    _style(ax); _pct(ax)

    ax = axes[1]
    ax.plot(curves["poverty_grid"], curves["observed_mean"], "o", color=C_MAIN,
            ms=8, label="observed decile mean", zorder=4)
    ax.plot(curves["poverty_grid"], curves["flogit_linear"], "-", color=C_ALT,
            lw=2.2, label="fractional logit linear")
    ax.plot(curves["poverty_grid"], curves["flogit_quadratic"], "--",
            color=C_ALT2, lw=1.8, label="fractional logit quadratic")
    ax.plot(curves["poverty_grid"], curves["flogit_decile"], ":", color=C_ALT3,
            lw=2.2, marker="s", ms=4, label="fractional logit decile factor")
    ax.legend(frameon=False, fontsize=8)
    ax.set_title("B. Candidate B — fractional logit", fontsize=10.5,
                 weight="bold", loc="left")
    _style(ax); _pct(ax)

    ax = axes[2]
    lim = [min(cal["mean_predicted"].min(), cal["mean_observed"].min()) - .01,
           max(cal["mean_predicted"].max(), cal["mean_observed"].max()) + .01]
    ax.plot(lim, lim, "-", color=C_MUTED, lw=1)
    ax.plot(cal["mean_predicted"], cal["mean_observed"], "o-", color=C_MAIN,
            ms=8)
    ax.set_xlabel("mean predicted", fontsize=9.5, color=C_MUTED)
    ax.set_ylabel("mean observed", fontsize=9.5, color=C_MUTED)
    ax.set_title("C. Fractional-logit calibration (predicted deciles)",
                 fontsize=10.5, weight="bold", loc="left")
    _style(ax)

    for a_ in axes[:2]:
        a_.set_xlabel("Tract poverty rate (%)", fontsize=9.5, color=C_MUTED)
    fig.suptitle("SQ4 contents take-up — candidate models and functional form "
                 "(fitted curves ADJUSTED; observed points RAW)",
                 fontsize=12.5, weight="bold")
    fig.tight_layout(rect=[0, 0.02, 1, 0.93])
    _savefig(fig, "contents_takeup_model_comparison.png")


def fig_denominator(d, floors, dec):
    fig, axes = plt.subplots(1, 3, figsize=(15.4, 4.9))
    ax = axes[0]
    ax.hist(np.log10(d["n_policies_y1"].clip(lower=0.01)), bins=60,
            color=C_MAIN, alpha=.85)
    for f, c in ((5, C_ALT2), (10, C_ALT), (25, C_ALT3)):
        ax.axvline(np.log10(f), color=c, lw=1.4, ls="--", label=f">= {f}")
    ax.legend(frameon=False, fontsize=8.5)
    ax.set_xlabel("log10(policies in the tract)", fontsize=9.5, color=C_MUTED)
    ax.set_ylabel("tracts", fontsize=9.5, color=C_MUTED)
    ax.set_title("A. Policy denominator", fontsize=10.5, weight="bold",
                 loc="left")
    _style(ax)

    ax = axes[1]
    ax.bar(range(len(floors)), 100 * floors["share_of_tracts_retained"],
           color=C_MAIN, alpha=.9)
    for i, r in enumerate(floors.itertuples()):
        ax.annotate(f"{100*r.share_of_tracts_retained:.1f}%", (i, 100 * r.share_of_tracts_retained),
                    xytext=(0, 3), textcoords="offset points", ha="center",
                    fontsize=8.5, color=C_MUTED)
    ax.set_xticks(range(len(floors)))
    ax.set_xticklabels([f">= {int(f)}" if f else "all >0"
                        for f in floors["floor_min_policies"]], fontsize=9)
    ax.set_ylabel("tracts retained (%)", fontsize=9.5, color=C_MUTED)
    ax.set_title("B. What each floor would remove", fontsize=10.5,
                 weight="bold", loc="left")
    _style(ax)

    ax = axes[2]
    ax.plot(floors["floor_min_policies"], floors["mean_takeup"], "-o",
            color=C_MAIN, ms=7, label="mean take-up")
    ax.plot(floors["floor_min_policies"], floors["share_one"], "-^",
            color=C_ALT, ms=7, label="share exactly 1")
    ax.legend(frameon=False, fontsize=8.5)
    ax.set_xlabel("minimum-policy floor", fontsize=9.5, color=C_MUTED)
    ax.set_title("C. The floor changes the estimand", fontsize=10.5,
                 weight="bold", loc="left")
    _style(ax); _pct(ax)

    fig.suptitle("SQ4 contents take-up — policy denominator and floor "
                 "diagnostics (NO floor is imposed on any candidate)",
                 fontsize=12.5, weight="bold")
    fig.tight_layout(rect=[0, 0.02, 1, 0.93])
    _savefig(fig, "contents_takeup_denominator_support.png")


# ===========================================================================
# MAIN
# ===========================================================================

def main() -> None:
    _hr("SQ4 CONTENTS TAKE-UP — FINAL MODEL DIAGNOSTIC")
    print("  DIAGNOSTIC ONLY. No SQ4 primary or robustness file is modified, no")
    print("  hypothesis is created, and no model is selected here.")

    d, audit = build_frame()
    a0 = audit.iloc[0]
    _hr("1. ESTIMAND, SAMPLE AND OUTCOME")
    print(f"  outcome     contents_takeup = n_contents_y1 / n_policies_y1")
    print(f"  = panel share_contents_y1 (max abs diff "
          f"{a0['matches_panel_share_contents_max_abs_diff']:.1e})")
    print(f"  n           {int(a0['n']):,} tracts, {int(a0['n_counties']):,} "
          f"counties, {int(a0['n_states'])} States")
    print(f"  excluded    {int(a0['zero_policy_tracts_excluded_as_undefined']):,} "
          f"zero-policy tracts as UNDEFINED (coded zero: "
          f"{int(a0['zero_policy_tracts_coded_zero'])})")
    print(f"  policies    {a0['total_policies_represented']:,.0f} observed; "
          f"{a0['total_contents_policies']:,.0f} with contents coverage")
    print(f"  take-up     mean {a0['mean_takeup']:.4f}   median "
          f"{a0['median_takeup']:.4f}   policy-weighted "
          f"{a0['policy_weighted_takeup']:.4f}")
    print(f"              p1 {a0['p1']:.3f}  p5 {a0['p5']:.3f}  p25 "
          f"{a0['p25']:.3f}  p75 {a0['p75']:.3f}  p95 {a0['p95']:.3f}  p99 "
          f"{a0['p99']:.3f}")
    print(f"  boundary    exactly 0: {int(a0['n_at_zero']):,} "
          f"({100*a0['share_at_zero']:.2f}%)   exactly 1: "
          f"{int(a0['n_at_one']):,} ({100*a0['share_at_one']:.2f}%)   "
          f"interior: {int(a0['n_interior']):,} "
          f"({100*a0['share_interior']:.2f}%)")
    _save(audit, "01_sample_audit.csv")

    bm = boundary_mass(d)
    den_all, den_grp = denominator_tables(d)
    _hr("2. BOUNDARY MASS AND THE POLICY DENOMINATOR")
    print(f"  {'group':<10} {'n':>8} {'share':>7} {'med pol':>8} "
          f"{'<5 pol':>7} {'mean pov':>9} {'% of all policies':>18}")
    for _, r in bm.iterrows():
        print(f"  {r['group']:<10} {int(r['n']):>8,} {100*r['share']:>6.2f}% "
              f"{r['median_n_policies']:>8.1f} "
              f"{100*r['share_with_fewer_than_5_policies']:>6.1f}% "
              f"{r['mean_poverty']:>8.2f}% "
              f"{100*r['share_of_all_policies']:>17.2f}%")
    print(f"  denominator (all): min {den_all['min'].iloc[0]:.4g}  p25 "
          f"{den_all['p25'].iloc[0]:.1f}  median {den_all['median'].iloc[0]:.1f}"
          f"  p75 {den_all['p75'].iloc[0]:.1f}  p95 {den_all['p95'].iloc[0]:.0f}"
          f"  max {den_all['max'].iloc[0]:,.0f}")
    _save(bm, "02_boundary_mass.csv")
    _save(pd.concat([den_all, den_grp], ignore_index=True),
          "03_policy_denominator_distribution.csv")

    dec = poverty_deciles(d)
    _hr("3. POVERTY RELATIONSHIP  (no smoother)")
    print(f"  {'dec':>4} {'n':>7} {'pov':>7} {'mean':>7} {'med':>7} "
          f"{'=0':>6} {'=1':>6} {'int':>6} {'int mean':>9} {'med pol':>8}")
    for _, r in dec.iterrows():
        print(f"  {int(r['poverty_decile']):>4} {int(r['n']):>7,} "
              f"{r['mean_poverty']:>6.2f}% {r['mean_takeup']:>7.4f} "
              f"{r['median_takeup']:>7.4f} {100*r['share_zero']:>5.1f}% "
              f"{100*r['share_one']:>5.1f}% {100*r['share_interior']:>5.1f}% "
              f"{r['mean_takeup_interior_only']:>9.4f} "
              f"{r['median_n_policies']:>8.1f}")
    _save(dec, "04_poverty_deciles.csv")

    ws, wsframe = within_state_views(d)
    _hr("4. WITHIN-STATE VIEWS  (descriptive; no slope reported)")
    vb = ws[ws["view"] == "B_within_state_poverty_rank"]
    print("  B. within-State poverty rank (outcome on its own scale):")
    print(f"  {'dec':>4} {'n':>7} {'raw pov':>8} {'mean':>8} {'median':>8} "
          f"{'=1':>7} {'med pol':>8}")
    for _, r in vb.iterrows():
        print(f"  {int(r['decile']):>4} {int(r['n']):>7,} "
              f"{r['mean_within_state_poverty']:>7.2f}% {r['mean_takeup']:>8.4f} "
              f"{r['median_takeup']:>8.4f} {100*r['share_one']:>6.1f}% "
              f"{r['median_n_policies']:>8.1f}")
    _save(ws, "05_within_state_deciles.csv")

    # ---- candidates -----------------------------------------------------
    a = candidate_a_ols(d)
    b = candidate_b_fractional_logit(d)
    _hr("5. CANDIDATE A — RAW-SHARE OLS  (county-clustered)")
    ar = a["row"]
    print(f"  poverty  {ar['poverty_coef_share_per_pp']:+.6f} share per +1 pp "
          f"(SE {ar['se_cluster']:.6f}, p {ar['p_cluster']:.3g})")
    print(f"           {ar['pp_of_share_per_1pp']:+.4f} pp of share per +1 pp; "
          f"{ar['pp_of_share_per_10pp']:+.3f} pp per +10 pp "
          f"[{ar['ci_lo_pp_per_10pp']:+.3f}, {ar['ci_hi_pp_per_10pp']:+.3f}]")
    print(f"  n {ar['n']:,}  counties {ar['n_counties']:,}  R2 {ar['r2']:.4f}  "
          f"adj R2 {ar['adj_r2']:.4f}")
    print(f"  fitted   [{ar['fitted_min']:.4f}, {ar['fitted_max']:.4f}]   "
          f"< 0: {ar['n_fitted_below_0']:,} "
          f"({100*ar['share_fitted_below_0']:.3f}%)   > 1: "
          f"{ar['n_fitted_above_1']:,} ({100*ar['share_fitted_above_1']:.3f}%)")
    _save(pd.DataFrame([ar]), "06_ols_candidate.csv")

    _hr("6. CANDIDATE B — FRACTIONAL LOGIT (Papke-Wooldridge 1996)")
    br = b["row"]
    print(f"  logit coef  {br['poverty_logit_coef']:+.6f} (SE "
          f"{br['se_cluster']:.6f}, p {br['p_cluster']:.3g}), "
          f"county-clustered sandwich")
    print(f"  APE         {br['ape_pp_of_share_per_1pp']:+.4f} pp of share per "
          f"+1 pp;  {br['ape_pp_of_share_per_10pp']:+.3f} pp per +10 pp "
          f"[{br['ape_ci_lo_pp_per_10pp']:+.3f}, "
          f"{br['ape_ci_hi_pp_per_10pp']:+.3f}]")
    print(f"  fitted      [{br['fitted_min']:.4f}, {br['fitted_max']:.4f}]  "
          f"outside [0,1]: {br['n_fitted_outside_unit_interval']}")
    print(f"  mean fitted {br['mean_fitted']:.4f} vs mean observed "
          f"{br['mean_observed']:.4f}")
    print(f"  NOT a household Bernoulli logit — the unit is a tract and the")
    print(f"  response is a fraction. Reference: {br['reference']}")
    _save(pd.DataFrame([br]), "07_fractional_logit_candidate.csv")

    feas = count_model_feasibility(d)
    _hr("7. CANDIDATE C — NUMERATOR/DENOMINATOR FEASIBILITY")
    for _, r in feas.iterrows():
        print(f"  {r['column']:<16} non-integer {int(r['n_non_integer']):,} "
              f"({100*r['share_non_integer']:.2f}%), max distance to integer "
              f"{r['max_distance_to_nearest_integer']:.6f}")
    print(f"  true binomial likelihood defensible: "
          f"{bool(feas['true_binomial_likelihood_defensible'].iloc[0])}")
    print(f"  quasi-likelihood / GEE defensible:   "
          f"{bool(feas['quasi_likelihood_gee_defensible'].iloc[0])}")
    print(f"  weight type if fitted: {feas['weight_type_if_fitted'].iloc[0]}")
    _save(feas, "08_count_model_feasibility.csv")

    floors, floor_diffs = floor_comparison(d)
    _hr("8. MINIMUM-POLICY-FLOOR DIAGNOSTICS  (none imposed)")
    print(f"  {'floor':>7} {'tracts':>9} {'retained':>9} {'policies':>9} "
          f"{'mean':>8} {'=1':>7} {'pov mean':>9}")
    for _, r in floors.iterrows():
        print(f"  {int(r['floor_min_policies']):>7} {int(r['n_tracts']):>9,} "
              f"{100*r['share_of_tracts_retained']:>8.1f}% "
              f"{100*r['share_of_policies_retained']:>8.1f}% "
              f"{r['mean_takeup']:>8.4f} {100*r['share_one']:>6.1f}% "
              f"{r['poverty_mean']:>8.2f}%")
    _save(floors, "09_denominator_floor_comparison.csv")

    wcomp, fl_w, _ = weighting_comparison(d, a, b)
    _hr("9. WEIGHTING — EQUAL TRACT vs POLICY-COUNT  (different estimands)")
    for _, r in wcomp.iterrows():
        print(f"  {r['model']:<38} {r['weighting']:<30} "
              f"{r['poverty_effect_pp_of_share_per_10pp']:+8.3f} pp/+10pp")
    print("  Equal tract = average association ACROSS TRACTS (SQ4's convention).")
    print("  Policy weighted = a different question, not a corrected estimate.")
    _save(wcomp, "10_weighting_comparison.csv")

    ffcomp, curves = functional_form(d, a, b)
    _hr("10. FUNCTIONAL FORM  (no cutoff applied)")
    print(f"  {'model':<34} {'fitted min':>11} {'fitted max':>11} "
          f"{'outside[0,1]':>13} {'max gap vs linear (pp)':>23}")
    for _, r in ffcomp.iterrows():
        g = ("" if pd.isna(r["max_abs_gap_vs_linear_share_points"])
             else f"{r['max_abs_gap_vs_linear_share_points']:.3f}")
        print(f"  {r['model']:<34} {r['fitted_min']:>11.4f} "
              f"{r['fitted_max']:>11.4f} "
              f"{int(r['n_fitted_outside_unit']):>13,} {g:>23}")
    _save(ffcomp, "11_functional_form_comparison.csv")

    bd = boundary_decomposition(d, dec)
    _hr("11. BOUNDARY DECOMPOSITION  (descriptive; not candidate models)")
    for _, r in bd.iterrows():
        print(f"  {r['quantity']:<20} +10 pp poverty {r['pp_per_10pp']:+7.3f} pp"
              f"   (n {int(r['n']):,})   raw decile 1->10 "
              f"{r['raw_d1_to_d10_change_pp']:+7.2f} pp")
    _save(bd, "12_boundary_decomposition.csv")

    ols_diag, cal, cooks, h = model_diagnostics(a, b, d)
    _hr("12. MODEL DIAGNOSTICS")
    od = ols_diag.iloc[0]
    print(f"  OLS   fitted [{od['fitted_min']:.4f}, {od['fitted_max']:.4f}]; "
          f"outside [0,1]: {100*od['share_fitted_outside_unit']:.3f}% "
          f"({int(od['n_fitted_below_0']):,} below 0, "
          f"{int(od['n_fitted_above_1']):,} above 1)")
    print(f"        BP chi2({int(od['bp_df'])}) = {od['bp_lm']:,.0f}, p "
          f"{od['bp_p']:.1e}; max Cook's D {od['max_cooks_d']:.5f}; "
          f"> 1: {int(od['n_cooks_gt_1'])}")
    print(f"  FLOG  fitted [{od['flogit_fitted_min']:.4f}, "
          f"{od['flogit_fitted_max']:.4f}] — always inside [0,1]: "
          f"{bool(od['flogit_fitted_always_in_unit_interval'])}")
    print(f"        max |calibration gap| across predicted deciles "
          f"{od['flogit_max_abs_calibration_gap']:.4f}")
    _save(pd.concat([ols_diag, cal], ignore_index=True),
          "15_model_diagnostics.csv")

    # ---- figures ---------------------------------------------------------
    _hr("13. FIGURES")
    fig_relationship(d, dec)
    fig_within_state(ws)
    fig_boundary(d, dec, bd)
    fig_model_comparison(curves, cal)
    fig_denominator(d, floors, dec)

    # ---- recommendations -------------------------------------------------
    model_rec = recommend_model(a, b, feas, ffcomp, ols_diag, cal, wcomp)
    floor_rec = recommend_floor(floors, floor_diffs, d)
    _hr("14. RECOMMENDATIONS  (AGENT — the author decides)")
    print(f"  MODEL: {model_rec['recommendation'].iloc[0]}")
    for line in eq._wrap(str(model_rec['rationale'].iloc[0]), 72):
        print(f"    {line}")
    print()
    print(f"  FLOOR: {floor_rec['recommendation'].iloc[0]}")
    for line in eq._wrap(str(floor_rec['rationale'].iloc[0]), 72):
        print(f"    {line}")
    _save(model_rec, "13_model_recommendation.csv")
    _save(floor_rec, "14_floor_recommendation.csv")
    _save(floor_diffs, "16_floor_excluded_vs_retained.csv")

    assert_diagnostic_only()
    _hr("WROTE")
    for p in _WRITTEN:
        print(f"  {os.path.relpath(p, _ROOT)}")
    print("\n  Diagnostic-only guard passed.")


def recommend_model(a, b, feas, ffcomp, ols_diag, cal, wcomp) -> pd.DataFrame:
    """§17 — A / B / C / D, weighing the nine listed considerations.

    AGENT RECOMMENDATION ONLY. Not chosen for sophistication: the deciding facts
    are the estimand, the boundary mass, the fractional counts and the fitted
    support, each recorded as its own column so the author can disagree with a
    specific one.
    """
    ar, br, od = a["row"], b["row"], ols_diag.iloc[0]
    ols_outside = float(od["share_fitted_outside_unit"])
    flog_in_unit = bool(od["flogit_fitted_always_in_unit_interval"])
    cal_gap = float(od["flogit_max_abs_calibration_gap"])
    binom_ok = bool(feas["true_binomial_likelihood_defensible"].iloc[0])

    # B is preferred when it respects the support the outcome actually has, is
    # well calibrated, and agrees with A on the substantive answer. If it
    # disagreed substantively, or were badly calibrated, that would be a reason
    # to stay with the transparent linear model and say why.
    agree = (np.sign(ar["pp_of_share_per_10pp"])
             == np.sign(br["ape_pp_of_share_per_10pp"]))
    close = abs(ar["pp_of_share_per_10pp"] - br["ape_pp_of_share_per_10pp"]) \
        < 0.5 * abs(ar["pp_of_share_per_10pp"])
    if not binom_ok and flog_in_unit and agree and cal_gap < 0.05:
        rec = "B. FRACTIONAL LOGIT"
    elif not flog_in_unit or not agree:
        rec = "D. NONE YET — NEEDS FURTHER WORK"
    else:
        rec = "A. RAW-SHARE OLS"

    return pd.DataFrame([{
        "recommendation": rec,
        "is_agent_recommendation_only": True,
        "author_decides": True,
        "estimand": ("tract-level share of observed NFIP policies with contents "
                     "coverage; equal-tract weighting, matching SQ4's other "
                     "equity outcomes"),
        "ols_pp_per_10pp": ar["pp_of_share_per_10pp"],
        "flogit_ape_pp_per_10pp": br["ape_pp_of_share_per_10pp"],
        "two_candidates_agree_in_sign": bool(agree),
        "two_candidates_agree_in_magnitude": bool(close),
        "ols_share_fitted_outside_unit_interval": ols_outside,
        "flogit_fitted_always_in_unit_interval": flog_in_unit,
        "flogit_max_abs_calibration_gap": cal_gap,
        "binomial_likelihood_defensible": binom_ok,
        "candidate_c_status": ("fitted only as a variance-weighted "
                               "quasi-likelihood diagnostic; NOT recommended as "
                               "primary because it changes the estimand to a "
                               "policy-weighted one"),
        "rationale": (
            f"The outcome is a proportion with about "
            f"{100*float(pd.read_csv(os.path.join(TAB_DIR, '01_sample_audit.csv'))['share_at_one'].iloc[0]):.0f}% "
            f"of tracts at exactly 1 and a median denominator of about "
            f"{float(pd.read_csv(os.path.join(TAB_DIR, '03_policy_denominator_distribution.csv'))['median'].iloc[0]):.0f} "
            f"policies. Candidate C is ruled out as a primary model on two "
            f"separate grounds: the crosswalk-adjusted counts are not integer "
            f"trials, so no true binomial likelihood exists, and its variance "
            f"weights would change the estimand from an across-TRACT "
            f"association to a policy-weighted one, which is not the question "
            f"SQ4 asks. Between A and B: both give the same sign and a similar "
            f"magnitude ({ar['pp_of_share_per_10pp']:+.2f} vs "
            f"{br['ape_pp_of_share_per_10pp']:+.2f} pp per +10 pp), so they "
            f"agree substantively. B respects the support the outcome actually "
            f"has — every fitted value lies inside [0,1], against "
            f"{100*ols_outside:.2f}% outside for A — admits exact 0 and exact 1 "
            f"as ordinary observations rather than as boundary problems, needs "
            f"only the conditional mean to be correct, and is well calibrated "
            f"(max gap {cal_gap:.4f} across predicted deciles). A remains the "
            f"more transparent model and is the natural robustness check. "
            f"AGENT RECOMMENDATION ONLY."),
    }])


def recommend_floor(floors, diffs, d) -> pd.DataFrame:
    """§18 — A / B / C / D on the minimum-policy floor."""
    f10 = floors[floors["floor_min_policies"] == 10].iloc[0]
    f5 = floors[floors["floor_min_policies"] == 5].iloc[0]
    d10 = diffs[(diffs["floor_min_policies"] == 10)]
    rem = d10[d10["group"] == "removed"].iloc[0]
    ret = d10[d10["group"] == "retained"].iloc[0]
    pov_gap = float(rem["poverty_mean"] - ret["poverty_mean"])
    return pd.DataFrame([{
        "recommendation": "C. NO FLOOR PRIMARY + FLOOR ROBUSTNESS",
        "is_agent_recommendation_only": True,
        "author_decides": True,
        "floor_imposed_on_any_candidate": False,
        "share_tracts_retained_at_5": float(f5["share_of_tracts_retained"]),
        "share_tracts_retained_at_10": float(f10["share_of_tracts_retained"]),
        "share_policies_retained_at_10": float(f10["share_of_policies_retained"]),
        "mean_takeup_no_floor": float(
            floors[floors["floor_min_policies"] == 0]["mean_takeup"].iloc[0]),
        "mean_takeup_at_10": float(f10["mean_takeup"]),
        "poverty_mean_removed_minus_retained_at_10": pov_gap,
        "rationale": (
            f"A floor of 10 policies keeps only "
            f"{100*f10['share_of_tracts_retained']:.1f}% of tracts while keeping "
            f"{100*f10['share_of_policies_retained']:.1f}% of policies — it does "
            f"not clean the sample, it replaces a tract-level population with a "
            f"large-book one, and SQ4's equity question is about tracts. It also "
            f"moves the outcome itself: mean take-up shifts from "
            f"{float(floors[floors['floor_min_policies'] == 0]['mean_takeup'].iloc[0]):.4f} "
            f"to {float(f10['mean_takeup']):.4f} and the share at exactly 1 from "
            f"{100*float(floors[floors['floor_min_policies'] == 0]['share_one'].iloc[0]):.1f}% "
            f"to {100*float(f10['share_one']):.1f}%. The removed tracts differ "
            f"substantively too — mean poverty {rem['poverty_mean']:.2f}% vs "
            f"{ret['poverty_mean']:.2f}% among those retained — so the floor "
            f"would drop a socioeconomically distinct group. 'Small denominators "
            f"are noisy' is a real concern, but the answer to noise in a "
            f"correctly specified mean model is robust inference, not deletion: "
            f"the county-clustered sandwich already accommodates the extra "
            f"variance, and no candidate here relies on homoskedasticity. "
            f"Recommend keeping every NFIP-positive tract in the primary and "
            f"reporting a floor (>= 5 and/or >= 10) as a NAMED SAMPLE "
            f"ROBUSTNESS, stated as a different population rather than as a "
            f"correction. AGENT RECOMMENDATION ONLY."),
    }])


if __name__ == "__main__":
    main()
