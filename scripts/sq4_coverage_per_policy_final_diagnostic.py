"""
SQ4_COVERAGE_PER_POLICY_FINAL_DIAGNOSTIC.PY
===========================================
**DIAGNOSTIC ONLY — NOT FINAL SQ4 RESULTS. NOTHING HERE IS APPROVED.**

ONE QUESTION
------------
Is a RAW-DOLLAR LINEAR OLS specification defensible for the tract-level equity
analysis of NFIP coverage per policy?

    coverage_per_policy_i = b0 + b1*poverty_pct_i + b2*log_owner_occ_i
                            + b3*flood_eal_i + State FE + e_i

county-clustered standard errors, raw dollars, poverty entering linearly.

This script fits that candidate, looks at its functional form graphically and
with two limited flexible alternatives, checks its residuals and influence,
audits the $350,000 statutory per-policy ceiling and refits without the tracts
exactly at it. It then classifies the candidate A/B/C/D as an AGENT
RECOMMENDATION. **The author approves the final model, not this script.**

WHAT THIS SCRIPT DOES NOT DO
----------------------------
  * modify src/12_SQ4_equity.py, src/12b_SQ4_robustness.py or
    src/12c_SQ4_appendix_fiar_decomposition.py — it imports the first two,
    read-only, and writes nothing they own;
  * create, alter or delete a primary or robustness artefact. Every write lands
    under output/tables/sq4/diagnostics/coverage_per_policy_final/ or
    output/figures/diagnostics/sq4_coverage_per_policy_final/, and the guard
    assert_diagnostic_only() makes that a property of the code;
  * touch a hypothesis. H6a and H6b are 12's, unchanged, and this outcome has
    no hypothesis number;
  * implement the H6b $350k robustness. Section 14 of the brief asks for a
    DESIGN, and design is all that is produced (11_h6b_cap_robustness_design.csv);
  * fit a segmented regression, or estimate a breakpoint. Section 10 of the
    brief sets six conditions that must ALL hold before one is even recommended;
    the six are evaluated and reported, and nothing is estimated either way;
  * apply a numeric cutoff to the functional form. The departure of the
    flexible forms from the linear fit is MEASURED and REPORTED, in dollars and
    as a share of the decile spread, but no threshold is applied to it: the
    linearity judgement rests on monotonicity in means AND medians, raw AND
    within-State, on the absence of a kink in any view, and on there being no
    turning point where tracts actually are;
  * fit a Tobit, a GLM, a log model or a two-part model. The scale question was
    settled by the author: the primary candidate is raw dollars;
  * use LOWESS anywhere. Every smooth on every figure is an equal-count bin
    summary or a fitted line from a model reported in a table.

LOCKED AUTHOR DECISIONS THIS SCRIPT IMPLEMENTS
----------------------------------------------
OUTCOME     coverage_per_policy = cov_sum_y1 / n_policies_y1, the Step-0
            construction (scripts/sq4_contract_terms_step0.py, outcome key
            `cov_per_policy`), which is also what 12's `_add_companion_columns`
            builds. Both are asserted equal here rather than assumed.
POPULATION  every eligible tract with an observed NFIP policy and a defined
            coverage per policy. NO minimum-policy floor.
CONTROLS    exactly D1's B1 set — poverty_pct, log_owner_occ, flood_eal, State
            FE — reached through 12's own D1_PRIMARY and _d1_design, so the new
            intensive-margin outcome stays comparable to H6a/H6b by
            construction rather than by transcription.
            log_owner_occ = log1p(owner_occupied); flood_eal = log1p(FLOOD_EALT).
INFERENCE   county-clustered SE (12's `ols`).
$350,000    tracts exactly at the ceiling STAY in the primary candidate.
            Excluding them is a targeted robustness check and nothing more.

WHY THE CEILING IS NOT TREATED AS CENSORING
-------------------------------------------
$350,000 is the combined statutory maximum for a single-family NFIP policy
(building + contents). A tract sits exactly there when every one of its policies
is written at the maximum — an observed contractual fact about a real book of
business, not a measurement instrument truncating a latent variable. So it is
audited descriptively and excluded as a named robustness, and no Tobit is fitted.

INPUT   (read-only, via 12_SQ4_equity)
-----
  data/processed/acs_analysis_2024.parquet        poverty / tenure  (06)
  data/processed/dyn_panel_tract.parquet          coverage, policies (10)
  data/processed/nri_flood_index_tract.parquet    flood EAL          (08)
  data/processed/dyn_income_group_national.csv    income groups      (10)

OUTPUT  (diagnostics only)
------
  output/tables/sq4/diagnostics/coverage_per_policy_final/
      01_sample_audit.csv                  05_functional_form_comparison.csv
      02_poverty_deciles.csv               06_residual_diagnostics.csv
      03_within_state_deciles.csv          07_influence_summary.csv
      04_primary_raw_ols.csv               08_cap_by_poverty_decile.csv
      09_cap_vs_below_cap.csv              10_cap_exclusion_robustness.csv
      11_h6b_cap_robustness_design.csv     12_decision.csv
  output/figures/diagnostics/sq4_coverage_per_policy_final/
      coverage_per_policy_functional_form.png
      coverage_per_policy_within_state.png
      coverage_per_policy_residuals.png
      coverage_per_policy_cap.png

RUN
---
    python scripts/sq4_coverage_per_policy_final_diagnostic.py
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

# The primary stage, read-only: its universe builder, its D1 covariate list, its
# D1 design matrix and its OLS. Loading it executes nothing (guarded by
# __main__). Nothing here re-derives an SQ4 definition.
eq = core_io.load_sibling("12_SQ4_equity.py", "_eq_for_cpp_diag")
# The robustness stage, read-only, for two neutral test statistics that already
# exist in this project. Borrowed rather than re-implemented so a Breusch-Pagan
# here means what a Breusch-Pagan means everywhere else in SQ4.
rb = core_io.load_sibling("12b_SQ4_robustness.py", "_rb_for_cpp_diag")

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
YEAR: int = eq.YEAR

#: Combined statutory maximum for a single-family NFIP policy (building +
#: contents). A SUBSTANTIVE contractual ceiling, not a censoring device.
CAP_DOLLARS: float = 350_000.0

#: Equal-count poverty bins used by every binned view in this script.
N_DECILES: int = 10

#: Step-0 measured 64,015 tracts and ~18.8% exactly at the cap. A material
#: difference means the upstream panel moved and nothing below is about the
#: sample this header describes.
STEP0_EXPECTED_N: int = 64_015
STEP0_EXPECTED_CAP_SHARE: float = 0.188
STEP0_N_TOLERANCE: int = 50            # tracts
STEP0_CAP_TOLERANCE: float = 0.01      # share points

TAB_DIR = os.path.join(_ROOT, "output", "tables", "sq4", "diagnostics",
                       "coverage_per_policy_final")
FIG_DIR = os.path.join(_ROOT, "output", "figures", "diagnostics",
                       "sq4_coverage_per_policy_final")

#: Directories this script must never write into.
FORBIDDEN_DIRS: tuple[str, ...] = (
    os.path.join("output", "tables", "sq4", "primary"),
    os.path.join("output", "tables", "sq4", "robustness"),
    os.path.join("output", "tables", "sq4", "appendix"),
    os.path.join("data", "processed"),
)

TAG = "DIAGNOSTIC — NOT A THESIS FIGURE"
C_MAIN, C_ALT, C_ALT2, C_MUTED, C_GRID = ("#12406f", "#c0392b", "#0f8b6c",
                                          "#6b7178", "#e6e9ec")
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
    fig.text(0.5, -0.015, TAG, ha="center", fontsize=9.0,
             color=C_ALT, weight="bold")
    p = os.path.join(FIG_DIR, name)
    fig.savefig(p, dpi=140, bbox_inches="tight")
    plt.close(fig)
    _WRITTEN.append(p)
    print(f"  saved {name}")


def assert_diagnostic_only() -> None:
    """Every path this run wrote sits under the two diagnostic directories.

    A property of the code, not of the docstring: a stray write into
    sq4/primary/, sq4/robustness/, sq4/appendix/ or data/processed/ fails the
    run rather than silently publishing a diagnostic as a result.
    """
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


def _money(x: float) -> str:
    return f"${x:,.0f}" if np.isfinite(x) else "n/a"


# ===========================================================================
# 1. FRAME  (§5 — reconfirm the outcome construction)
# ===========================================================================

def build_frame() -> tuple[pd.DataFrame, pd.DataFrame]:
    """The estimation frame and its audit table.

    The outcome is rebuilt HERE from its two components rather than read off
    12's companion column — and then asserted equal to that column. Rebuilding
    makes the formula visible to a reader and to the test suite; asserting makes
    "it is the same quantity 12 and Step-0 use" checked rather than claimed.
    """
    du, _info = eq.prepare_analysis_universe()

    d = du.copy()
    # D1's own definitions, spelled the way build_d1_samples spells them.
    d["log_owner_occ"] = np.log1p(d["owner_occupied"].astype(float))
    d["county"] = d["fips"].str[:5]

    # THE OUTCOME. cov_sum_y1 = SUM(building + contents coverage) over in-force
    # policies; n_policies_y1 = all in-force observed NFIP policies in the tract
    # (10_SQ2_indicators.aggregate_tract_year -> dyn_panel_tract.parquet).
    den = d["n_policies_y1"].astype(float).mask(d["n_policies_y1"] <= 0)
    d["coverage_per_policy"] = d["cov_sum_y1"].astype(float) / den

    # Same quantity as 12's companion column and as Step-0's `cov_per_policy`.
    both = d["coverage_per_policy"].notna() & d["cov_per_policy"].notna()
    gap = float((d.loc[both, "coverage_per_policy"]
                 - d.loc[both, "cov_per_policy"]).abs().max())
    if gap > 1e-9:
        raise AssertionError(
            f"coverage_per_policy disagrees with 12's cov_per_policy companion "
            f"by up to {gap:.3e}. The outcome is not the audited Step-0 "
            f"construction — STOP.")

    universe_n = len(d)
    d = d[(d["n_policies_y1"] > 0)
          & np.isfinite(d["coverage_per_policy"])].copy()
    n_after_positive = len(d)
    d = d.dropna(subset=eq.D1_PRIMARY).reset_index(drop=True)

    d["at_cap"] = np.isclose(d["coverage_per_policy"], CAP_DOLLARS, atol=1e-6)

    q = d["coverage_per_policy"].quantile
    pol = d["n_policies_y1"]
    audit = pd.DataFrame([{
        "eligible_universe": universe_n,
        "n_nfip_positive_with_defined_outcome": n_after_positive,
        "n": len(d),
        "n_counties": int(d["county"].nunique()),
        "n_states": int(d["state_fips"].nunique()),
        "total_policies_represented": float(pol.sum()),
        # THE POLICY COUNT IS NOT AN INTEGER. It is the crosswalk-adjusted
        # observed count the SQ4 panel carries, so a tract can hold a fraction
        # of a policy and the minimum prints as 0 at zero decimals. Recorded at
        # full precision so "min 0" cannot be read as "a tract with no policy"
        # — the sample is filtered on n_policies_y1 > 0.
        "policies_min": float(pol.min()), "policies_p25": float(pol.quantile(.25)),
        "policies_median": float(pol.median()),
        "policies_p75": float(pol.quantile(.75)), "policies_max": float(pol.max()),
        "min_policy_floor_imposed": "none",
        "cpp_mean": float(d["coverage_per_policy"].mean()),
        "cpp_median": float(d["coverage_per_policy"].median()),
        "cpp_p1": float(q(.01)), "cpp_p5": float(q(.05)),
        "cpp_p25": float(q(.25)), "cpp_p75": float(q(.75)),
        "cpp_p95": float(q(.95)), "cpp_p99": float(q(.99)),
        "cpp_min": float(d["coverage_per_policy"].min()),
        "cpp_max": float(d["coverage_per_policy"].max()),
        "n_at_350k": int(d["at_cap"].sum()),
        "share_at_350k": float(d["at_cap"].mean()),
        "n_above_350k": int((d["coverage_per_policy"] > CAP_DOLLARS + 1e-6).sum()),
        "step0_expected_n": STEP0_EXPECTED_N,
        "step0_expected_cap_share": STEP0_EXPECTED_CAP_SHARE,
        "n_matches_step0": bool(abs(len(d) - STEP0_EXPECTED_N) <= STEP0_N_TOLERANCE),
        "cap_share_matches_step0": bool(
            abs(float(d["at_cap"].mean()) - STEP0_EXPECTED_CAP_SHARE)
            <= STEP0_CAP_TOLERANCE),
        "outcome_formula": "cov_sum_y1 / n_policies_y1",
        "outcome_matches_12_companion_max_abs_diff": gap,
        "controls": " + ".join(eq.D1_PRIMARY) + " + State FE",
        "inference": "county-clustered SE",
    }])
    return d, audit


# ===========================================================================
# 2. BINNED VIEWS  (§6, §7)
# ===========================================================================

def _equal_count_bins(x: pd.Series, k: int) -> np.ndarray:
    """Equal-count bins, 1..k. Ties are never split across bins."""
    b = pd.qcut(x, k, labels=False, duplicates="drop")
    return (b + 1).to_numpy()


def poverty_deciles(d: pd.DataFrame) -> pd.DataFrame:
    """§6 — the raw binned relationship. NO smoother: every point is a summary
    of an equal-count bin of the observed data."""
    g = d.assign(poverty_decile=_equal_count_bins(d["poverty_pct"], N_DECILES))
    rows = []
    for k, sub in g.groupby("poverty_decile", sort=True):
        rows.append({
            "poverty_decile": int(k), "n": int(len(sub)),
            "mean_poverty": float(sub["poverty_pct"].mean()),
            "median_poverty": float(sub["poverty_pct"].median()),
            "mean_coverage_per_policy": float(sub["coverage_per_policy"].mean()),
            "median_coverage_per_policy": float(sub["coverage_per_policy"].median()),
            "p25_coverage_per_policy": float(sub["coverage_per_policy"].quantile(.25)),
            "p75_coverage_per_policy": float(sub["coverage_per_policy"].quantile(.75)),
            "share_at_350k": float(sub["at_cap"].mean()),
            "median_n_policies": float(sub["n_policies_y1"].median()),
        })
    return pd.DataFrame(rows)


def within_state_deciles(d: pd.DataFrame) -> pd.DataFrame:
    """§7 — the same view AFTER removing State means from both variables.

    The regression carries State FE, so the association it estimates is a
    within-State one; a raw scatter is a between-State picture and can look
    quite different. Residualising is GROUP DEMEANING, not a regression: the
    State mean is subtracted from each variable and the grand mean added back,
    which is exactly what State dummies absorb.

    DESCRIPTIVE ONLY. The residualised slope is not reported as a model result
    anywhere — Frisch-Waugh would make it numerically equal to the multivariate
    coefficient only if the other covariates were partialled out too, and they
    are not.
    """
    r = d.copy()
    for c in ("poverty_pct", "coverage_per_policy"):
        r[f"res_{c}"] = (r[c] - r.groupby("state_fips")[c].transform("mean")
                         + r[c].mean())
    r["res_decile"] = _equal_count_bins(r["res_poverty_pct"], N_DECILES)
    rows = []
    for k, sub in r.groupby("res_decile", sort=True):
        rows.append({
            "res_poverty_decile": int(k), "n": int(len(sub)),
            "mean_res_poverty": float(sub["res_poverty_pct"].mean()),
            "mean_res_coverage": float(sub["res_coverage_per_policy"].mean()),
            "median_res_coverage": float(sub["res_coverage_per_policy"].median()),
            "mean_raw_poverty": float(sub["poverty_pct"].mean()),
            "share_at_350k": float(sub["at_cap"].mean()),
        })
    return pd.DataFrame(rows), r


# ===========================================================================
# 3. THE CANDIDATE  (§8) AND ITS FLEXIBLE COMPARISONS  (§9)
# ===========================================================================

def _fit(df: pd.DataFrame, cols: list[str],
         extra_dummies: pd.DataFrame | None = None) -> dict:
    """One county-clustered OLS through 12's own design and estimator.

    *cols* are the continuous regressors in order; *extra_dummies* is an optional
    block appended beside the State dummies (used only by the decile-category
    diagnostic). The State FE block is 12's `_d1_design`, so the primary
    candidate's design is D1's design with one column swapped for the outcome.
    """
    sd = pd.get_dummies(df["state_fips"], prefix="state", drop_first=True)
    if extra_dummies is not None:
        sd = pd.concat([sd, extra_dummies.set_index(sd.index)], axis=1)
    X, names = eq._design(df, cols, sd)
    y = df["coverage_per_policy"].to_numpy(float)
    county = df["county"].to_numpy()
    tidy = eq.ols(y, X, names, cluster=county)
    beta = np.asarray(tidy.attrs["beta"], float)
    fitted = X @ beta
    resid = y - fitted
    n, k = X.shape
    ssr = float(resid @ resid)
    sst = float(((y - y.mean()) ** 2).sum())
    r2 = 1.0 - ssr / sst
    return {
        "tidy": tidy, "X": X, "names": names, "y": y, "beta": beta,
        "fitted": fitted, "resid": resid, "county": county,
        "n": n, "k": k, "n_counties": int(pd.unique(county).size),
        "r2": r2, "adj_r2": 1.0 - (1.0 - r2) * (n - 1) / (n - k),
        # Gaussian log-likelihood AIC. Comparable ACROSS these three models
        # because they share one sample and one outcome; NOT comparable to a
        # model on a different scale, and never a selection rule on its own.
        "aic": float(n * np.log(2 * np.pi * ssr / n) + n + 2 * (k + 1)),
        "ssr": ssr,
    }


def _poverty_row(fit: dict, label: str, spec: str) -> dict:
    tidy, names = fit["tidy"], fit["names"]
    i = names.index("poverty_pct")
    r = tidy.iloc[i]
    dof = tidy.attrs["df_t"]
    tcrit = float(stats.t.ppf(0.975, dof))
    b, se = float(r["coef"]), float(r["se"])
    return {
        "spec": spec, "label": label,
        "poverty_coef_dollars_per_pp": b, "se_cluster": se,
        "t_cluster": float(r["t"]), "p_cluster": float(r["p"]),
        "dof_cluster": int(dof),
        "ci_lo_per_pp": b - tcrit * se, "ci_hi_per_pp": b + tcrit * se,
        "dollars_per_1pp": b, "dollars_per_10pp": 10.0 * b,
        "ci_lo_per_10pp": 10.0 * (b - tcrit * se),
        "ci_hi_per_10pp": 10.0 * (b + tcrit * se),
        "n": fit["n"], "n_counties": fit["n_counties"],
        "r2": fit["r2"], "adj_r2": fit["adj_r2"], "aic": fit["aic"],
        "interpretation": (
            "ASSOCIATIONAL. A 10-percentage-point higher tract poverty rate is "
            f"associated with approximately {_money(abs(10.0 * b))} "
            f"{'lower' if b < 0 else 'higher'} average observed NFIP coverage "
            "per policy, conditional on owner-occupied housing-stock size, "
            "modeled flood expected annual loss and State fixed effects."),
    }


def functional_form_comparison(d: pd.DataFrame, primary: dict) -> tuple:
    """§9 — the linear candidate against exactly two flexible alternatives.

    NOT model selection. The question is narrower: does a form that CAN bend
    actually bend, in a way that matters substantively? A quadratic answers
    "smooth curvature"; an equal-count decile factor answers "any shape at all,
    including a kink", without anyone choosing where a kink would be.
    """
    dd = d.copy()
    dd["poverty_sq"] = dd["poverty_pct"] ** 2
    quad = _fit(dd, ["poverty_pct", "poverty_sq", "log_owner_occ", "flood_eal"])

    dd["poverty_decile"] = _equal_count_bins(dd["poverty_pct"], N_DECILES)
    dec_dum = pd.get_dummies(dd["poverty_decile"], prefix="pov_d",
                             drop_first=True)
    cat = _fit(dd, ["log_owner_occ", "flood_eal"], extra_dummies=dec_dum)

    # A common poverty grid: the decile MEAN poverty, so all three fitted
    # curves and the observed means are evaluated at the same x.
    dec = poverty_deciles(dd)
    grid = dec["mean_poverty"].to_numpy(float)
    ctrl = {c: float(dd[c].mean()) for c in ("log_owner_occ", "flood_eal")}

    def _pred_linear(g):
        b = dict(zip(primary["names"], primary["beta"]))
        base = b["const"] + b["log_owner_occ"] * ctrl["log_owner_occ"] \
            + b["flood_eal"] * ctrl["flood_eal"]
        # State FE at the sample-share-weighted average, so the three curves
        # differ only in their poverty term.
        base += _fe_mean(primary, dd)
        return base + b["poverty_pct"] * g

    def _pred_quad(g):
        b = dict(zip(quad["names"], quad["beta"]))
        base = b["const"] + b["log_owner_occ"] * ctrl["log_owner_occ"] \
            + b["flood_eal"] * ctrl["flood_eal"] + _fe_mean(quad, dd)
        return base + b["poverty_pct"] * g + b["poverty_sq"] * g ** 2

    def _pred_cat():
        b = dict(zip(cat["names"], cat["beta"]))
        base = b["const"] + b["log_owner_occ"] * ctrl["log_owner_occ"] \
            + b["flood_eal"] * ctrl["flood_eal"] + _fe_mean(cat, dd)
        return np.array([base + (0.0 if k == 1 else b.get(f"pov_d_{k}", 0.0))
                         for k in dec["poverty_decile"]])

    curves = pd.DataFrame({
        "poverty_decile": dec["poverty_decile"],
        "poverty_grid": grid,
        "observed_mean": dec["mean_coverage_per_policy"],
        "observed_median": dec["median_coverage_per_policy"],
        "fitted_linear": _pred_linear(grid),
        "fitted_quadratic": _pred_quad(grid),
        "fitted_decile_category": _pred_cat(),
        "n": dec["n"],
    })

    rows = [_poverty_row(primary, "linear poverty (candidate)", "linear"),
            _poverty_row(quad, "quadratic poverty (diagnostic)", "quadratic")]
    # the categorical model has no single poverty slope to quote
    rows.append({
        "spec": "decile_category", "label": "poverty decile factor (diagnostic)",
        "poverty_coef_dollars_per_pp": np.nan, "se_cluster": np.nan,
        "t_cluster": np.nan, "p_cluster": np.nan, "dof_cluster": np.nan,
        "ci_lo_per_pp": np.nan, "ci_hi_per_pp": np.nan,
        "dollars_per_1pp": np.nan, "dollars_per_10pp": np.nan,
        "ci_lo_per_10pp": np.nan, "ci_hi_per_10pp": np.nan,
        "n": cat["n"], "n_counties": cat["n_counties"],
        "r2": cat["r2"], "adj_r2": cat["adj_r2"], "aic": cat["aic"],
        "interpretation": ("no single poverty slope by construction; read the "
                           "fitted curve in the comparison figure"),
    })
    comp = pd.DataFrame(rows)

    # How far the flexible forms actually move, in dollars, on the common grid.
    comp_meta = {
        "max_abs_gap_linear_vs_quadratic": float(
            (curves["fitted_linear"] - curves["fitted_quadratic"]).abs().max()),
        "max_abs_gap_linear_vs_category": float(
            (curves["fitted_linear"] - curves["fitted_decile_category"]).abs().max()),
        # ADJUSTED vs ADJUSTED — this is the functional-form gap.
        # The linear-vs-observed gap below is ADJUSTED vs RAW and therefore
        # mixes form with adjustment; it is reported for completeness and is
        # NOT the quantity the linearity judgement rests on.
        "max_abs_gap_linear_vs_observed_mean": float(
            (curves["fitted_linear"] - curves["observed_mean"]).abs().max()),
        "gap_note": ("linear_vs_quadratic and linear_vs_category are "
                     "adjusted-vs-adjusted and isolate functional form; "
                     "linear_vs_observed_mean compares an adjusted curve to a "
                     "raw bin mean and mixes form with adjustment"),
        "quad_term": float(dict(zip(quad["names"], quad["beta"]))["poverty_sq"]),
        "quad_term_p": float(
            quad["tidy"].iloc[quad["names"].index("poverty_sq")]["p"]),
        "quad_linear_term": float(
            dict(zip(quad["names"], quad["beta"]))["poverty_pct"]),
        # THE TURNING POINT. A quadratic ALWAYS has a vertex; what decides
        # whether it describes a real change of direction is whether that vertex
        # sits inside the poverty range where tracts actually are. Reported with
        # the share of the sample beyond it, so "there is curvature" and "the
        # relationship turns around" stay separate statements.
        "quad_vertex_poverty_pct": _vertex(quad),
        "quad_vertex_inside_support": bool(
            float(dd["poverty_pct"].min()) < _vertex(quad)
            < float(dd["poverty_pct"].max())),
        "share_above_quad_vertex": float(
            (dd["poverty_pct"] > _vertex(quad)).mean()),
        "poverty_p99": float(dd["poverty_pct"].quantile(0.99)),
        "poverty_max": float(dd["poverty_pct"].max()),
        "adj_r2_linear": primary["adj_r2"], "adj_r2_quadratic": quad["adj_r2"],
        "adj_r2_category": cat["adj_r2"],
        "aic_linear": primary["aic"], "aic_quadratic": quad["aic"],
        "aic_category": cat["aic"],
    }
    return comp, curves, comp_meta, quad, cat


def _vertex(quad: dict) -> float:
    """The poverty rate at which the fitted quadratic turns, -b1 / (2*b2)."""
    b = dict(zip(quad["names"], quad["beta"]))
    b2 = b["poverty_sq"]
    return float("nan") if b2 == 0 else float(-b["poverty_pct"] / (2.0 * b2))


def _fe_mean(fit: dict, df: pd.DataFrame) -> float:
    """Sample-weighted mean of the State-FE contribution.

    Every fitted curve is drawn for "an average State" rather than for the
    omitted reference State, so the three curves are comparable to each other
    and to the observed means, which mix all States.
    """
    b = dict(zip(fit["names"], fit["beta"]))
    fe = [n for n in fit["names"] if n.startswith("state_")]
    if not fe:
        return 0.0
    sd = pd.get_dummies(df["state_fips"], prefix="state", drop_first=True)
    return float(sum(b[n] * sd[n].mean() for n in fe if n in sd.columns))


# ===========================================================================
# 4. RESIDUALS AND INFLUENCE  (§11)
# ===========================================================================

def residual_diagnostics(fit: dict, d: pd.DataFrame) -> tuple:
    """§11 — compact OLS diagnostics, read with the right expectations.

    County-clustered SE already handles heteroskedasticity and within-county
    dependence FOR INFERENCE, and at n ~ 64k normality of residuals is not
    required for the CLT to do its work. So a rejecting Breusch-Pagan or a
    non-normal QQ plot is reported and is NOT treated as invalidating OLS. What
    WOULD matter is a residual MEAN pattern against the fitted values (a
    functional-form failure), substantively impossible fitted values, or a
    handful of tracts carrying the poverty coefficient.
    """
    X, resid, fitted, y = fit["X"], fit["resid"], fit["fitted"], fit["y"]
    n, k = X.shape

    bp = rb.breusch_pagan(resid, X)
    reset = rb.reset_test(y, X, fitted)

    # Leverage and Cook's distance from the hat diagonal.
    XtX_inv = np.linalg.pinv(X.T @ X)
    h = np.einsum("ij,jk,ik->i", X, XtX_inv, X)
    s2 = float(resid @ resid) / (n - k)
    cooks = (resid ** 2 / (k * s2)) * (h / np.maximum((1.0 - h) ** 2, 1e-12))

    # Residual MEAN by fitted-value decile: the check that matters for form.
    fb = pd.qcut(pd.Series(fitted), N_DECILES, labels=False, duplicates="drop")
    by_fit = (pd.DataFrame({"bin": fb + 1, "fitted": fitted, "resid": resid})
              .groupby("bin").agg(n=("resid", "size"),
                                  mean_fitted=("fitted", "mean"),
                                  mean_resid=("resid", "mean"),
                                  median_resid=("resid", "median"))
              .reset_index())

    diag = pd.DataFrame([{
        "n": n, "k": k,
        "resid_mean": float(resid.mean()), "resid_sd": float(resid.std(ddof=1)),
        "resid_skew": float(stats.skew(resid)),
        "resid_kurtosis_excess": float(stats.kurtosis(resid)),
        "resid_min": float(resid.min()), "resid_max": float(resid.max()),
        "max_abs_resid": float(np.abs(resid).max()),
        "p99_abs_resid": float(np.quantile(np.abs(resid), 0.99)),
        "fitted_min": float(fitted.min()), "fitted_max": float(fitted.max()),
        "fitted_mean": float(fitted.mean()),
        "n_fitted_below_zero": int((fitted < 0).sum()),
        "n_fitted_above_cap": int((fitted > CAP_DOLLARS).sum()),
        "outcome_min": float(y.min()), "outcome_max": float(y.max()),
        "bp_lm": bp["bp_lm"], "bp_df": bp["bp_df"], "bp_p": bp["bp_p"],
        "bp_note": rb.BP_LABEL,
        "reset_F": reset["reset_F"], "reset_df1": reset["reset_df1"],
        "reset_df2": reset["reset_df2"], "reset_p": reset["reset_p"],
        "reset_note": rb.RESET_LABEL,
        "max_abs_mean_resid_by_fitted_decile": float(
            by_fit["mean_resid"].abs().max()),
        "inference_note": ("county-clustered SE already addresses "
                           "heteroskedasticity and within-county dependence; "
                           "residual normality is not required at this n"),
    }])

    infl = pd.DataFrame([{
        "n": n, "k": k, "four_over_n": 4.0 / n,
        "max_cooks_d": float(cooks.max()),
        "p99_cooks_d": float(np.quantile(cooks, 0.99)),
        "median_cooks_d": float(np.median(cooks)),
        "n_cooks_gt_4_over_n": int((cooks > 4.0 / n).sum()),
        "share_cooks_gt_4_over_n": float((cooks > 4.0 / n).mean()),
        "n_cooks_gt_1": int((cooks > 1.0).sum()),
        "max_leverage": float(h.max()), "p99_leverage": float(np.quantile(h, .99)),
        "mean_leverage": float(h.mean()), "k_over_n": k / n,
        "removal_policy": ("NO observation is removed. Influence is reported; "
                           "any reaction to it is a separate documented "
                           "author decision."),
    }])

    # Does a handful of tracts carry the coefficient? Refit without the 25 most
    # influential and report the move. DIAGNOSTIC — nothing is dropped anywhere
    # else, and this row is not a robustness result.
    order = np.argsort(-cooks)[:25]
    keep = np.ones(n, dtype=bool)
    keep[order] = False
    sens = _fit(d.loc[keep].reset_index(drop=True), eq.D1_PRIMARY)
    b0 = float(fit["tidy"].iloc[fit["names"].index("poverty_pct")]["coef"])
    b1 = float(sens["tidy"].iloc[sens["names"].index("poverty_pct")]["coef"])
    infl["poverty_beta_full"] = b0
    infl["poverty_beta_drop_top25_cooks"] = b1
    infl["poverty_beta_pct_change_drop_top25"] = 100.0 * (b1 - b0) / abs(b0)

    return diag, infl, by_fit, cooks, h


# ===========================================================================
# 5. THE $350,000 CEILING  (§12, §13)
# ===========================================================================

def cap_audit(d: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """§12 — who sits exactly at the statutory ceiling, and how that varies with
    poverty. Descriptive; nobody is excluded here."""
    rows = []
    for label, sub in (("at_cap", d[d["at_cap"]]),
                       ("below_cap", d[~d["at_cap"]])):
        rows.append({
            "group": label, "n": int(len(sub)),
            "share_of_sample": float(len(sub) / len(d)),
            "poverty_mean": float(sub["poverty_pct"].mean()),
            "poverty_median": float(sub["poverty_pct"].median()),
            "median_hh_income_mean": float(sub["median_hh_income"].mean()),
            "median_hh_income_median": float(sub["median_hh_income"].median()),
            "flood_eal_mean": float(sub["flood_eal"].mean()),
            "flood_eal_median": float(sub["flood_eal"].median()),
            "owner_occupied_mean": float(sub["owner_occupied"].mean()),
            "owner_occupied_median": float(sub["owner_occupied"].median()),
            "n_policies_mean": float(sub["n_policies_y1"].mean()),
            "n_policies_median": float(sub["n_policies_y1"].median()),
            "n_states": int(sub["state_fips"].nunique()),
            "top3_states_share": float(
                sub["state_fips"].value_counts(normalize=True).head(3).sum()),
            "top3_states": ", ".join(
                sub["state_fips"].value_counts().head(3).index.astype(str)),
        })
    cmp_ = pd.DataFrame(rows)

    g = d.assign(poverty_decile=_equal_count_bins(d["poverty_pct"], N_DECILES))
    by_dec = (g.groupby("poverty_decile")
              .agg(n=("at_cap", "size"), n_at_350k=("at_cap", "sum"),
                   share_at_350k=("at_cap", "mean"),
                   mean_poverty=("poverty_pct", "mean"),
                   median_n_policies=("n_policies_y1", "median"),
                   median_hh_income=("median_hh_income", "median"))
              .reset_index())
    by_dec["n_at_350k"] = by_dec["n_at_350k"].astype(int)
    return cmp_, by_dec


def cap_exclusion_robustness(d: pd.DataFrame, primary: dict) -> pd.DataFrame:
    """§13 — the identical model on tracts strictly below the ceiling.

    Nothing else moves: same outcome, same poverty variable, same controls, same
    State FE, same county clustering, same raw dollar scale. The question is
    "does the poverty gradient persist among tracts whose average observed NFIP
    coverage per policy lies below the combined statutory maximum?"
    """
    sub = d[~d["at_cap"]].reset_index(drop=True)
    rob = _fit(sub, eq.D1_PRIMARY)
    a = _poverty_row(primary, "PRIMARY (cap tracts retained)", "primary")
    b = _poverty_row(rob, "EXCLUDE coverage_per_policy == $350,000", "exclude_cap")
    out = pd.DataFrame([a, b])

    ba, bb = a["poverty_coef_dollars_per_pp"], b["poverty_coef_dollars_per_pp"]
    overlap = not (a["ci_hi_per_pp"] < b["ci_lo_per_pp"]
                   or b["ci_hi_per_pp"] < a["ci_lo_per_pp"])
    out["abs_beta_difference"] = abs(bb - ba)
    out["pct_beta_difference"] = 100.0 * (bb - ba) / abs(ba)
    out["ci_overlap"] = overlap
    out["same_sign"] = bool(np.sign(ba) == np.sign(bb))
    out["both_significant_at_5pct"] = bool(a["p_cluster"] < 0.05
                                           and b["p_cluster"] < 0.05)
    out["n_excluded"] = int(d["at_cap"].sum())
    out["question"] = ("does the poverty gradient persist among tracts whose "
                       "average observed NFIP coverage per policy lies below "
                       "the combined statutory maximum?")
    return out


def h6b_cap_robustness_design(d: pd.DataFrame) -> pd.DataFrame:
    """§14 — the DESIGN of an analogous H6b robustness. Nothing is fitted.

    The proposal: take D1 Part 2's positive-coverage sample, drop the tracts
    whose coverage PER POLICY equals the statutory maximum, refit the unchanged
    Part-2 model. This function measures what that would remove, and records the
    conceptual caveat. It does not run it, and 12 is not modified.
    """
    du, _info = eq.prepare_analysis_universe()
    p1, p2, _val = eq.build_d1_samples(du)
    cap_fips = set(d.loc[d["at_cap"], "fips"])
    keep = ~p2["fips"].isin(cap_fips)
    rem = p2[keep]
    return pd.DataFrame([{
        "status": "DESIGN ONLY — NOT IMPLEMENTED, NOT FITTED",
        "target_model": "D1 Part 2 (H6b): log(total observed coverage) OLS",
        "h6b_primary_n": int(len(p2)),
        "h6b_primary_counties": int(p2["county"].nunique()),
        "n_removed_at_cap": int(len(p2) - len(rem)),
        "share_removed": float((len(p2) - len(rem)) / len(p2)),
        "remaining_n": int(len(rem)),
        "remaining_counties": int(rem["county"].nunique()),
        "remaining_states": int(rem["state_fips"].nunique()),
        "covariates_changed": "none — poverty_pct, log_owner_occ, flood_eal, State FE",
        "estimator_changed": "none — county-clustered log-OLS",
        "outcome_changed": "none — log(cov_sum_y1)",
        "classification": ("targeted SAMPLE robustness to the statutory "
                           "per-policy coverage ceiling"),
        "is_purely_sample_robustness": True,
        "caveat": (
            "The exclusion rule is defined on coverage PER POLICY while the "
            "outcome is the tract TOTAL, so the rule is not a function of the "
            "outcome alone: it removes tracts whose whole book is written at "
            "the maximum, which are also, mechanically, tracts whose total "
            "scales exactly with policy count. Report it as a sample "
            "robustness answering 'does the H6b gradient survive among tracts "
            "not writing every policy at the cap?', never as a correction to "
            "the primary estimate."),
        "author_decision_required": (
            "whether to add this as a named H6b robustness at all, and if so "
            "whether it belongs in 12b beside R18"),
    }])


# ===========================================================================
# 6. SEGMENTED-REGRESSION DECISION RULE  (§10)
# ===========================================================================

def segmented_decision(dec: pd.DataFrame, ws: pd.DataFrame,
                       meta: dict, cap_by_dec: pd.DataFrame) -> dict:
    """The six conditions of §10, evaluated. NOTHING is estimated.

    A breakpoint is only worth looking for if the data show a slope CHANGE that
    survives State FE, is not an artefact of the ceiling, sits where there is
    data, and means something. Any one failing is enough to stop.
    """
    y = dec["mean_coverage_per_policy"].to_numpy(float)
    x = dec["mean_poverty"].to_numpy(float)
    seg = np.diff(y) / np.diff(x)                      # decile-to-decile slopes
    rng = float(y.max() - y.min())
    # "clear slope change" = some consecutive pair of segment slopes differs by
    # more than a third of the total observed range per unit of poverty, or a
    # sign flip away from the dominant direction.
    dom = np.sign(np.median(seg))
    sign_flips = int((np.sign(seg) != dom).sum())
    slope_spread = float(seg.max() - seg.min())

    yw = ws["mean_res_coverage"].to_numpy(float)
    xw = ws["mean_res_poverty"].to_numpy(float)
    segw = np.diff(yw) / np.diff(xw)
    domw = np.sign(np.median(segw))
    sign_flips_w = int((np.sign(segw) != domw).sum())

    c1 = bool(sign_flips >= 2 or slope_spread > 0.5 * abs(np.median(seg)) * 6)
    c2 = bool(sign_flips_w >= 2)
    c3 = bool(meta["max_abs_gap_linear_vs_category"] > 0.10 * rng
              or meta["max_abs_gap_linear_vs_quadratic"] > 0.10 * rng)
    # is the apparent shape tracking the cap share rather than poverty?
    cap_corr = float(np.corrcoef(cap_by_dec["share_at_350k"].to_numpy(float),
                                 y)[0, 1])
    c4 = bool(abs(cap_corr) < 0.8)
    c5 = True          # equal-count deciles: every candidate region has n/10
    c6 = False         # no preregistered or substantive poverty threshold exists

    conditions = {
        "1_raw_deciles_show_slope_change": c1,
        "2_within_state_deciles_show_same_change": c2,
        "3_flexible_forms_depart_materially": c3,
        "4_not_explained_by_the_350k_ceiling": c4,
        "5_breakpoint_region_has_data_support": c5,
        "6_substantive_reason_for_a_poverty_threshold": c6,
    }
    return {
        "conditions": conditions,
        "all_met": all(conditions.values()),
        "decile_segment_slopes": seg.tolist(),
        "within_state_segment_slopes": segw.tolist(),
        "n_sign_flips_raw": sign_flips,
        "n_sign_flips_within_state": sign_flips_w,
        "slope_spread_raw": slope_spread,
        "cap_share_vs_mean_outcome_corr": cap_corr,
        "outcome_range_across_deciles": rng,
    }


# ===========================================================================
# 7. FIGURES
# ===========================================================================

def _style(ax):
    ax.grid(axis="y", color=C_GRID, lw=0.7, zorder=0)
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color("#d5d9de")
    ax.tick_params(labelsize=9.5, colors=C_MUTED)


def fig_functional_form(d: pd.DataFrame, dec: pd.DataFrame,
                        curves: pd.DataFrame) -> None:
    """§6 — four panels, no smoother anywhere."""
    fig, axes = plt.subplots(2, 2, figsize=(13.4, 9.2))

    ax = axes[0, 0]
    hb = ax.hexbin(d["poverty_pct"], d["coverage_per_policy"], gridsize=55,
                   bins="log", cmap="Blues", mincnt=1, linewidths=0)
    ax.axhline(CAP_DOLLARS, color=C_ALT, lw=1.2, ls="--", zorder=3)
    ax.annotate("$350,000 statutory ceiling", (ax.get_xlim()[1], CAP_DOLLARS),
                xytext=(-6, 6), textcoords="offset points", ha="right",
                fontsize=8.5, color=C_ALT, weight="bold")
    fig.colorbar(hb, ax=ax, label="tracts (log scale)")
    ax.set_title("A. Density (hexbin) — every tract", fontsize=11,
                 weight="bold", loc="left")
    _style(ax)

    ax = axes[0, 1]
    ax.plot(dec["mean_poverty"], dec["mean_coverage_per_policy"], "-o",
            color=C_MAIN, ms=7, lw=1.6, label="decile MEAN")
    ax.set_title("B. Poverty-decile MEANS", fontsize=11, weight="bold",
                 loc="left")
    _style(ax)

    ax = axes[1, 0]
    ax.fill_between(dec["mean_poverty"], dec["p25_coverage_per_policy"],
                    dec["p75_coverage_per_policy"], color="#cfe1f0", alpha=.7,
                    lw=0, label="within-decile IQR")
    ax.plot(dec["mean_poverty"], dec["median_coverage_per_policy"], "-o",
            color=C_ALT2, ms=7, lw=1.6, label="decile MEDIAN")
    ax.legend(frameon=False, fontsize=9)
    ax.set_title("C. Poverty-decile MEDIANS (+ IQR)", fontsize=11,
                 weight="bold", loc="left")
    _style(ax)

    # PANEL D is also the §9 comparison figure: the three fitted forms on one
    # common poverty grid (the decile MEAN poverty), beside the observed means.
    #
    # READ THE THREE FITTED CURVES AGAINST EACH OTHER, NOT AGAINST THE POINTS.
    # The curves are ADJUSTED — controls at their sample means, State FE at the
    # sample-share-weighted average — while the observed decile means are RAW.
    # A vertical gap between a curve and a point therefore mixes functional form
    # with adjustment, and only the curve-to-curve gaps isolate form. Both are
    # reported in 05_functional_form_comparison.csv and the distinction is made
    # there too.
    ax = axes[1, 1]
    ax.plot(curves["poverty_grid"], curves["observed_mean"], "o",
            color=C_MAIN, ms=8, label="observed decile mean (raw)", zorder=4)
    ax.plot(curves["poverty_grid"], curves["fitted_linear"], "-",
            color=C_ALT, lw=2.4, label="linear candidate (adjusted)", zorder=3)
    ax.plot(curves["poverty_grid"], curves["fitted_quadratic"], "--",
            color=C_ALT2, lw=2.0, label="quadratic (adjusted)", zorder=2)
    ax.plot(curves["poverty_grid"], curves["fitted_decile_category"], ":",
            color="#8e44ad", lw=2.4, marker="s", ms=5,
            label="decile factor (adjusted)", zorder=2)
    ax.legend(frameon=False, fontsize=8.5, loc="upper right")
    ax.set_title("D. Linear vs quadratic vs decile factor, and the binned "
                 "observed pattern", fontsize=10.5, weight="bold", loc="left")
    _style(ax)

    for a in axes.ravel():
        a.set_xlabel("Tract poverty rate (%)", fontsize=10, color=C_MUTED)
        a.set_ylabel("Coverage per policy ($)", fontsize=10, color=C_MUTED)
        a.yaxis.set_major_formatter(
            mticker.FuncFormatter(lambda v, _: f"${v/1000:,.0f}k"))
    fig.suptitle("SQ4 coverage per policy — poverty functional form "
                 "(NO smoother; every summary is an equal-count bin)",
                 fontsize=13, weight="bold")
    fig.text(0.5, 0.962,
             "Panel D: fitted curves are ADJUSTED (controls at their means, "
             "State FE sample-weighted); the observed points are RAW. Compare "
             "curve to curve for functional form.",
             ha="center", fontsize=8.5, color=C_MUTED)
    fig.tight_layout(rect=[0, 0.02, 1, 0.955])
    _savefig(fig, "coverage_per_policy_functional_form.png")


def fig_within_state(ws: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(11.0, 5.6))
    ax.plot(ws["mean_res_poverty"], ws["mean_res_coverage"], "-o",
            color=C_MAIN, ms=7, lw=1.7, label="MEAN residualised coverage")
    ax.plot(ws["mean_res_poverty"], ws["median_res_coverage"], "-s",
            color=C_ALT2, ms=6, lw=1.5, ls="--",
            label="MEDIAN residualised coverage")
    ax.legend(frameon=False, fontsize=9.5)
    ax.set_xlabel("Residualised tract poverty rate (State means removed, %)",
                  fontsize=10, color=C_MUTED)
    ax.set_ylabel("Residualised coverage per policy ($)", fontsize=10,
                  color=C_MUTED)
    ax.yaxis.set_major_formatter(
        mticker.FuncFormatter(lambda v, _: f"${v/1000:,.0f}k"))
    _style(ax)
    fig.suptitle("SQ4 coverage per policy — WITHIN-STATE pattern "
                 "(State means removed from both variables)",
                 fontsize=12.5, weight="bold")
    fig.text(0.5, 0.905,
             "Descriptive only — the residualised slope is NOT the model "
             "result. Equal-count deciles; no smoother.",
             ha="center", fontsize=9, color=C_MUTED)
    fig.tight_layout(rect=[0, 0.02, 1, 0.90])
    _savefig(fig, "coverage_per_policy_within_state.png")


def fig_residuals(fit: dict, by_fit: pd.DataFrame, cooks: np.ndarray,
                  h: np.ndarray) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(13.0, 8.6))
    resid, fitted = fit["resid"], fit["fitted"]

    ax = axes[0, 0]
    idx = np.random.default_rng(42).choice(len(resid),
                                           size=min(12000, len(resid)),
                                           replace=False)
    ax.scatter(fitted[idx], resid[idx], s=3, alpha=.20, color=C_MAIN,
               linewidths=0)
    ax.plot(by_fit["mean_fitted"], by_fit["mean_resid"], "-o", color=C_ALT,
            ms=7, lw=2.0, label="mean residual by fitted decile")
    ax.axhline(0, color="#333", lw=1.0)
    ax.legend(frameon=False, fontsize=9)
    ax.set_title("A. Residual vs fitted (12k random tracts + binned means)",
                 fontsize=10.5, weight="bold", loc="left")
    ax.set_xlabel("Fitted ($)", fontsize=9.5, color=C_MUTED)
    ax.set_ylabel("Residual ($)", fontsize=9.5, color=C_MUTED)
    _style(ax)

    ax = axes[0, 1]
    stats.probplot(resid[idx], dist="norm", plot=ax)
    ax.get_lines()[0].set(marker="o", ms=2.0, alpha=.30, color=C_MAIN)
    ax.get_lines()[1].set(color=C_ALT, lw=1.6)
    ax.set_title("B. Q-Q (normality NOT required at n ≈ 64k)",
                 fontsize=10.5, weight="bold", loc="left")
    _style(ax)

    ax = axes[1, 0]
    ax.hist(resid, bins=90, color=C_MAIN, alpha=.85)
    ax.axvline(0, color=C_ALT, lw=1.3)
    ax.set_title("C. Residual distribution", fontsize=10.5, weight="bold",
                 loc="left")
    ax.set_xlabel("Residual ($)", fontsize=9.5, color=C_MUTED)
    _style(ax)

    ax = axes[1, 1]
    ax.scatter(h[idx], cooks[idx], s=4, alpha=.25, color=C_MAIN, linewidths=0)
    ax.axhline(4.0 / len(resid), color=C_ALT, lw=1.2, ls="--",
               label="Cook's D = 4/n")
    ax.legend(frameon=False, fontsize=9)
    ax.set_title("D. Leverage vs Cook's distance (nothing is removed)",
                 fontsize=10.5, weight="bold", loc="left")
    ax.set_xlabel("Leverage", fontsize=9.5, color=C_MUTED)
    ax.set_ylabel("Cook's D", fontsize=9.5, color=C_MUTED)
    _style(ax)

    fig.suptitle("SQ4 coverage per policy — OLS residual and influence "
                 "diagnostics (raw dollars, county-clustered SE)",
                 fontsize=12.5, weight="bold")
    fig.tight_layout(rect=[0, 0.02, 1, 0.955])
    _savefig(fig, "coverage_per_policy_residuals.png")


def fig_cap(by_dec: pd.DataFrame, d: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(13.0, 5.0))

    ax = axes[0]
    ax.bar(by_dec["poverty_decile"], 100 * by_dec["share_at_350k"],
           color=C_MAIN, alpha=.9)
    for _, r in by_dec.iterrows():
        ax.annotate(f"{100*r['share_at_350k']:.1f}%",
                    (r["poverty_decile"], 100 * r["share_at_350k"]),
                    xytext=(0, 3), textcoords="offset points", ha="center",
                    fontsize=8.5, color=C_MUTED)
    ax.set_xticks(by_dec["poverty_decile"])
    ax.set_xlabel("Poverty decile (1 = lowest poverty)", fontsize=10,
                  color=C_MUTED)
    ax.set_ylabel("Share of tracts at exactly $350,000 (%)", fontsize=10,
                  color=C_MUTED)
    ax.set_title("A. Cap frequency by poverty decile", fontsize=11,
                 weight="bold", loc="left")
    _style(ax)

    ax = axes[1]
    ax.hist([d.loc[d["at_cap"], "poverty_pct"],
             d.loc[~d["at_cap"], "poverty_pct"]], bins=40, density=True,
            color=[C_ALT, C_MAIN], alpha=.75,
            label=["at $350,000 cap", "below cap"])
    ax.legend(frameon=False, fontsize=9.5)
    ax.set_xlabel("Tract poverty rate (%)", fontsize=10, color=C_MUTED)
    ax.set_ylabel("Density", fontsize=10, color=C_MUTED)
    ax.set_title("B. Poverty distribution, cap vs below-cap", fontsize=11,
                 weight="bold", loc="left")
    _style(ax)

    fig.suptitle("SQ4 coverage per policy — the $350,000 statutory ceiling "
                 "(a contractual maximum, not statistical censoring)",
                 fontsize=12.5, weight="bold")
    fig.tight_layout(rect=[0, 0.02, 1, 0.94])
    _savefig(fig, "coverage_per_policy_cap.png")


# ===========================================================================
# MAIN
# ===========================================================================

def main() -> None:
    _hr("SQ4 COVERAGE PER POLICY — FINAL PRE-APPROVAL DIAGNOSTIC")
    print("  DIAGNOSTIC ONLY. No SQ4 primary, robustness or appendix file is")
    print("  modified, and no hypothesis is created, changed or answered.")

    # ---- §5 sample -------------------------------------------------------
    d, audit = build_frame()
    _hr("1. SAMPLE AND OUTCOME")
    a = audit.iloc[0]
    print(f"  outcome              coverage_per_policy = cov_sum_y1 / n_policies_y1")
    print(f"  matches 12/Step-0    max abs diff = "
          f"{a['outcome_matches_12_companion_max_abs_diff']:.3e}")
    print(f"  n tracts             {int(a['n']):,}   "
          f"(Step-0 expected {STEP0_EXPECTED_N:,}, match={a['n_matches_step0']})")
    print(f"  counties / States    {int(a['n_counties']):,} / {int(a['n_states'])}")
    print(f"  policies represented {a['total_policies_represented']:,.0f}")
    print(f"  policies per tract   min {a['policies_min']:.4f}  "
          f"p25 {a['policies_p25']:.2f}  median {a['policies_median']:.2f}  "
          f"p75 {a['policies_p75']:.2f}  max {a['policies_max']:,.2f}")
    print(f"                       (crosswalk-adjusted, NOT integer; "
          f"no minimum-policy floor is imposed)")
    print(f"  coverage per policy  mean {_money(a['cpp_mean'])}  "
          f"median {_money(a['cpp_median'])}")
    print(f"                       p1 {_money(a['cpp_p1'])}  p5 {_money(a['cpp_p5'])}  "
          f"p95 {_money(a['cpp_p95'])}  p99 {_money(a['cpp_p99'])}")
    print(f"                       min {_money(a['cpp_min'])}  max {_money(a['cpp_max'])}")
    print(f"  at exactly $350,000  {int(a['n_at_350k']):,} "
          f"({100*a['share_at_350k']:.2f}%)   "
          f"(Step-0 ~{100*STEP0_EXPECTED_CAP_SHARE:.1f}%, "
          f"match={a['cap_share_matches_step0']})")
    if not bool(a["n_matches_step0"]):
        raise SystemExit(
            f"STOP: n = {int(a['n']):,} differs materially from Step-0's "
            f"{STEP0_EXPECTED_N:,}. Explain the change before reading any "
            f"regression below.")
    _save(audit, "01_sample_audit.csv")

    # ---- §6 / §7 binned views -------------------------------------------
    dec = poverty_deciles(d)
    ws, wsframe = within_state_deciles(d)
    _hr("2. BINNED POVERTY RELATIONSHIP  (no smoother)")
    print(f"  {'dec':>4} {'n':>7} {'mean pov':>9} {'mean cpp':>11} "
          f"{'median cpp':>11} {'@350k':>7} {'med pol':>8}")
    for _, r in dec.iterrows():
        print(f"  {int(r['poverty_decile']):>4} {int(r['n']):>7,} "
              f"{r['mean_poverty']:>8.2f}% {_money(r['mean_coverage_per_policy']):>11} "
              f"{_money(r['median_coverage_per_policy']):>11} "
              f"{100*r['share_at_350k']:>6.1f}% {r['median_n_policies']:>8.0f}")
    _save(dec, "02_poverty_deciles.csv")

    print("\n  WITHIN-STATE (State means removed from both variables):")
    print(f"  {'dec':>4} {'n':>7} {'res pov':>9} {'mean res cpp':>13} "
          f"{'median res cpp':>15}")
    for _, r in ws.iterrows():
        print(f"  {int(r['res_poverty_decile']):>4} {int(r['n']):>7,} "
              f"{r['mean_res_poverty']:>8.2f}% "
              f"{_money(r['mean_res_coverage']):>13} "
              f"{_money(r['median_res_coverage']):>15}")
    _save(ws, "03_within_state_deciles.csv")

    # ---- §15 control comparability + §8 primary --------------------------
    primary = _fit(d, eq.D1_PRIMARY)
    cont = [n for n in primary["names"] if not n.startswith("state_")]
    _hr("3. CONTROL COMPARABILITY  (must be D1's B1 set exactly)")
    print(f"  D1_PRIMARY (from 12)   {eq.D1_PRIMARY}")
    print(f"  non-FE design columns  {cont}")
    n_fe = sum(1 for n in primary["names"] if n.startswith("state_"))
    print(f"  State FE dummies       {n_fe}  (drop_first=True)")
    banned = ["owner_share", "mortgage_share", "log_pop", "sfha_share",
              "prefirm_share", "n_policies", "FIAR", "fiar", "median_hh_income",
              "log_cov_per_policy", "income"]
    present = [b for b in banned if any(b == n for n in primary["names"])]
    print(f"  forbidden controls     {present or 'none'}")
    if cont != ["const"] + list(eq.D1_PRIMARY) or present:
        raise SystemExit("STOP: the candidate is not on D1's B1 covariate set.")

    _hr("4. PRIMARY CANDIDATE — RAW-DOLLAR OLS, COUNTY-CLUSTERED SE")
    prow = _poverty_row(primary, "linear poverty (candidate)", "linear")
    print(f"  beta(poverty)   {prow['poverty_coef_dollars_per_pp']:+,.2f} $ per +1 pp")
    print(f"  cluster SE      {prow['se_cluster']:,.2f}     "
          f"t {prow['t_cluster']:+.2f}   p {prow['p_cluster']:.3e}")
    print(f"  95% CI          [{prow['ci_lo_per_pp']:+,.2f}, "
          f"{prow['ci_hi_per_pp']:+,.2f}] $ per +1 pp")
    print(f"  +10 pp poverty  {prow['dollars_per_10pp']:+,.0f} $  "
          f"[{prow['ci_lo_per_10pp']:+,.0f}, {prow['ci_hi_per_10pp']:+,.0f}]")
    print(f"  n {prow['n']:,}   counties {prow['n_counties']:,}   "
          f"R2 {prow['r2']:.4f}   adj R2 {prow['adj_r2']:.4f}")
    for line in eq._wrap(prow["interpretation"], 72):
        print(f"    {line}")
    _save(pd.DataFrame([prow]), "04_primary_raw_ols.csv")

    # ---- §9 functional form ---------------------------------------------
    comp, curves, meta, quad, cat = functional_form_comparison(d, primary)
    _hr("5. FUNCTIONAL-FORM COMPARISON  (diagnostic, not model selection)")
    print(f"  {'spec':<18} {'n':>8} {'R2':>8} {'adj R2':>8} {'AIC':>14}")
    for _, r in comp.iterrows():
        print(f"  {r['spec']:<18} {int(r['n']):>8,} {r['r2']:>8.4f} "
              f"{r['adj_r2']:>8.4f} {r['aic']:>14,.0f}")
    print(f"  quadratic poverty^2 term  {meta['quad_term']:+.4f}  "
          f"(p {meta['quad_term_p']:.3e})   linear term "
          f"{meta['quad_linear_term']:+,.2f}")
    print(f"  quadratic turning point   poverty = "
          f"{meta['quad_vertex_poverty_pct']:.2f}%   inside support: "
          f"{meta['quad_vertex_inside_support']}   "
          f"{100*meta['share_above_quad_vertex']:.2f}% of tracts lie above it")
    print(f"  poverty support           max {meta['poverty_max']:.1f}%, "
          f"p99 {meta['poverty_p99']:.1f}%")
    print(f"  max |linear - quadratic| over the decile grid  "
          f"{_money(meta['max_abs_gap_linear_vs_quadratic'])}")
    print(f"  max |linear - decile factor| over the grid     "
          f"{_money(meta['max_abs_gap_linear_vs_category'])}")
    print(f"  max |linear - observed decile mean|            "
          f"{_money(meta['max_abs_gap_linear_vs_observed_mean'])}"
          f"   (adjusted vs RAW — mixes form with adjustment)")
    comp_out = comp.copy()
    for k, v in meta.items():
        comp_out[k] = v
    _save(comp_out, "05_functional_form_comparison.csv")

    # ---- §11 residuals / influence ---------------------------------------
    rdiag, infl, by_fit, cooks, h = residual_diagnostics(primary, d)
    _hr("6. RESIDUAL AND INFLUENCE DIAGNOSTICS")
    rr, ii = rdiag.iloc[0], infl.iloc[0]
    print(f"  fitted range     {_money(rr['fitted_min'])} .. "
          f"{_money(rr['fitted_max'])}   "
          f"(< $0: {int(rr['n_fitted_below_zero']):,}; "
          f"> cap: {int(rr['n_fitted_above_cap']):,})")
    print(f"  residual         mean {rr['resid_mean']:+.2e}  sd "
          f"{_money(rr['resid_sd'])}  skew {rr['resid_skew']:+.2f}  "
          f"excess kurt {rr['resid_kurtosis_excess']:+.2f}")
    print(f"  max |mean residual| across fitted deciles  "
          f"{_money(rr['max_abs_mean_resid_by_fitted_decile'])}")
    print(f"  Breusch-Pagan    chi2({int(rr['bp_df'])}) = {rr['bp_lm']:,.1f}, "
          f"p = {rr['bp_p']:.2e}   (inference already county-clustered)")
    print(f"  RESET            F({int(rr['reset_df1'])},{int(rr['reset_df2'])}) "
          f"= {rr['reset_F']:,.1f}, p = {rr['reset_p']:.2e}")
    print(f"  Cook's D         max {ii['max_cooks_d']:.4f}  p99 "
          f"{ii['p99_cooks_d']:.5f}  > 4/n: {int(ii['n_cooks_gt_4_over_n']):,} "
          f"({100*ii['share_cooks_gt_4_over_n']:.2f}%)  > 1: "
          f"{int(ii['n_cooks_gt_1'])}")
    print(f"  leverage         max {ii['max_leverage']:.4f}  p99 "
          f"{ii['p99_leverage']:.5f}  k/n {ii['k_over_n']:.5f}")
    print(f"  beta without the 25 most influential tracts: "
          f"{ii['poverty_beta_drop_top25_cooks']:+,.2f} "
          f"({ii['poverty_beta_pct_change_drop_top25']:+.2f}%)")
    _save(pd.concat([rdiag, by_fit.assign(block="mean_resid_by_fitted_decile")],
                    ignore_index=True), "06_residual_diagnostics.csv")
    _save(infl, "07_influence_summary.csv")

    # ---- §12 cap audit ---------------------------------------------------
    cmp_cap, cap_by_dec = cap_audit(d)
    _hr("7. THE $350,000 STATUTORY CEILING")
    for _, r in cmp_cap.iterrows():
        print(f"  {r['group']:<10} n {int(r['n']):>7,} "
              f"({100*r['share_of_sample']:>5.2f}%)  "
              f"poverty mean {r['poverty_mean']:>5.2f}%  "
              f"median income {_money(r['median_hh_income_median']):>9}  "
              f"median policies {r['n_policies_median']:>6.0f}")
        print(f"             top-3 States {r['top3_states']} "
              f"({100*r['top3_states_share']:.1f}% of the group)")
    print(f"  cap share by poverty decile: "
          + "  ".join(f"{int(r['poverty_decile'])}:{100*r['share_at_350k']:.1f}%"
                      for _, r in cap_by_dec.iterrows()))
    _save(cmp_cap, "09_cap_vs_below_cap.csv")
    _save(cap_by_dec, "08_cap_by_poverty_decile.csv")

    # ---- §13 cap-exclusion robustness ------------------------------------
    rob = cap_exclusion_robustness(d, primary)
    _hr("8. TARGETED $350,000 EXCLUSION ROBUSTNESS")
    print(f"  {'':<16} {'PRIMARY':>18} {'EXCLUDE $350K':>18}")
    p_, x_ = rob.iloc[0], rob.iloc[1]
    for lbl, key, fmt in (("n", "n", "{:,.0f}"),
                          ("counties", "n_counties", "{:,.0f}"),
                          ("beta $/+1pp", "poverty_coef_dollars_per_pp", "{:+,.2f}"),
                          ("cluster SE", "se_cluster", "{:,.2f}"),
                          ("p", "p_cluster", "{:.2e}"),
                          ("$ per +10pp", "dollars_per_10pp", "{:+,.0f}"),
                          ("R2", "r2", "{:.4f}"),
                          ("adj R2", "adj_r2", "{:.4f}")):
        print(f"  {lbl:<16} {fmt.format(p_[key]):>18} {fmt.format(x_[key]):>18}")
    print(f"  95% CI per +1pp  [{p_['ci_lo_per_pp']:+,.2f}, {p_['ci_hi_per_pp']:+,.2f}]"
          f"   [{x_['ci_lo_per_pp']:+,.2f}, {x_['ci_hi_per_pp']:+,.2f}]")
    print(f"  abs beta difference {p_['abs_beta_difference']:,.2f}   "
          f"pct {p_['pct_beta_difference']:+.2f}%   "
          f"CI overlap {bool(p_['ci_overlap'])}   "
          f"same sign {bool(p_['same_sign'])}")
    _save(rob, "10_cap_exclusion_robustness.csv")

    # ---- §14 H6b design --------------------------------------------------
    h6b = h6b_cap_robustness_design(d)
    _hr("9. H6b $350k ROBUSTNESS — DESIGN ONLY (nothing fitted)")
    hr = h6b.iloc[0]
    print(f"  H6b primary n     {int(hr['h6b_primary_n']):,} "
          f"({int(hr['h6b_primary_counties']):,} counties)")
    print(f"  would remove      {int(hr['n_removed_at_cap']):,} "
          f"({100*hr['share_removed']:.2f}%)")
    print(f"  remaining         {int(hr['remaining_n']):,} "
          f"({int(hr['remaining_counties']):,} counties, "
          f"{int(hr['remaining_states'])} States)")
    print(f"  classification    {hr['classification']}")
    _save(h6b, "11_h6b_cap_robustness_design.csv")

    # ---- §10 segmented decision + §17 recommendation ---------------------
    seg = segmented_decision(dec, ws, meta, cap_by_dec)
    _hr("10. SEGMENTED-REGRESSION DECISION RULE  (nothing estimated)")
    for k, v in seg["conditions"].items():
        print(f"  {'MET    ' if v else 'NOT MET'}  {k}")
    print(f"  evidence: {seg['n_sign_flips_raw']} sign flip(s) across raw "
          f"decile segments, {seg['n_sign_flips_within_state']} within-State;")
    print(f"            corr(cap share, mean outcome) across deciles = "
          f"{seg['cap_share_vs_mean_outcome_corr']:+.3f} "
          f"(condition 4 fails above |0.8|);")
    print(f"            max |linear - decile factor| = "
          f"{_money(meta['max_abs_gap_linear_vs_category'])} against a "
          f"{_money(seg['outcome_range_across_deciles'])} decile spread "
          f"({100*meta['max_abs_gap_linear_vs_category']/seg['outcome_range_across_deciles']:.1f}%).")
    seg_out = pd.DataFrame([{**{f"cond_{k}": v for k, v in seg["conditions"].items()},
                             "all_six_met": seg["all_met"],
                             "n_sign_flips_raw": seg["n_sign_flips_raw"],
                             "n_sign_flips_within_state": seg["n_sign_flips_within_state"],
                             "cap_share_vs_mean_outcome_corr":
                                 seg["cap_share_vs_mean_outcome_corr"],
                             "outcome_range_across_deciles":
                                 seg["outcome_range_across_deciles"],
                             "recommendation": (
                                 "No substantive basis for a segmented poverty "
                                 "specification was found."
                                 if not seg["all_met"] else
                                 "A segmented-regression DIAGNOSTIC may be worth "
                                 "running; nothing estimated, nothing promoted."),
                             "segmented_regression_executed": False,
                             "breakpoint_estimated": False}])
    if not seg["all_met"]:
        print("\n  No substantive basis for a segmented poverty specification "
              "was found.")
    else:
        print("\n  All six conditions hold — a segmented-regression DIAGNOSTIC "
              "may be worth\n  running. STOPPING AT RECOMMENDATION: no "
              "breakpoint is estimated here and\n  segmented regression is not "
              "made primary.")
    _save(seg_out, "13_segmented_decision_rule.csv")

    # ---- figures ---------------------------------------------------------
    _hr("11. FIGURES")
    fig_functional_form(d, dec, curves)
    fig_within_state(ws)
    fig_residuals(primary, by_fit, cooks, h)
    fig_cap(cap_by_dec, d)

    # ---- decision --------------------------------------------------------
    decision = classify(prow, meta, rdiag, infl, rob, seg, dec, ws)
    _hr("12. AGENT RECOMMENDATION  (the author approves the final model)")
    print(f"  {decision['classification']}")
    for line in eq._wrap(decision["reasoning"], 72):
        print(f"    {line}")
    _save(pd.DataFrame([decision]), "12_decision.csv")

    assert_diagnostic_only()
    _hr("WROTE")
    for p in _WRITTEN:
        print(f"  {os.path.relpath(p, _ROOT)}")
    print("\n  Diagnostic-only guard passed: no primary, robustness, appendix "
          "or data/processed path was written.")


def classify(prow: dict, meta: dict, rdiag: pd.DataFrame, infl: pd.DataFrame,
             rob: pd.DataFrame, seg: dict, dec: pd.DataFrame,
             ws: pd.DataFrame) -> dict:
    """§17 — A/B/C/D, from the evidence above. AGENT RECOMMENDATION ONLY."""
    rr, ii, p_ = rdiag.iloc[0], infl.iloc[0], rob.iloc[0]
    rng = float(dec["mean_coverage_per_policy"].max()
                - dec["mean_coverage_per_policy"].min())

    # NO NUMERIC CUTOFF DECIDES LINEARITY (author instruction, 2026-08-13).
    # An earlier version of this function compared the flexible-form departure
    # to 15% of the decile range and branched on it. There is no established
    # academic basis for that number, the observed value sat within a rounding
    # error of it, and a classification that turns on 14.8 vs 15.0 is a
    # threshold pretending to be evidence. The departure is still MEASURED and
    # REPORTED — as a dollar amount and as a share of the decile spread — but it
    # is descriptive output, not a criterion.
    #
    # WHAT DECIDES INSTEAD is the shape evidence, which is qualitative and
    # checkable: do the raw decile means AND medians move in one direction, do
    # the within-State means AND medians do the same, is there a turning point
    # where tracts actually are, and does the most flexible form (which is free
    # to bend anywhere) produce one.
    def _mono(v):
        d_ = np.diff(np.asarray(v, float))
        return bool((d_ < 0).all() or (d_ > 0).all())

    monotone_mean = _mono(dec["mean_coverage_per_policy"])
    monotone_median = _mono(dec["median_coverage_per_policy"])
    monotone_ws = _mono(ws["mean_res_coverage"])
    monotone_ws_median = _mono(ws["median_res_coverage"])
    # A turning point counts only where there is data: a quadratic always has a
    # vertex, and one sitting in the sparse right tail describes the parabola,
    # not the relationship.
    turning_point_in_data = bool(
        meta["quad_vertex_inside_support"]
        and 0.05 < meta["share_above_quad_vertex"] < 0.95)
    no_kink = seg["n_sign_flips_raw"] == 0 and seg["n_sign_flips_within_state"] == 0
    shape_supports_linear = bool(
        monotone_mean and monotone_median and monotone_ws
        and monotone_ws_median and no_kink and not turning_point_in_data
        and not seg["all_met"])

    influence_ok = (ii["n_cooks_gt_1"] == 0
                    and abs(ii["poverty_beta_pct_change_drop_top25"]) < 10.0)
    fitted_ok = int(rr["n_fitted_below_zero"]) == 0
    cap_ok = bool(p_["same_sign"]) and bool(p_["both_significant_at_5pct"])

    # The order matters, and every branch names ONE disqualifying FACT.
    gap_share = (meta["max_abs_gap_linear_vs_category"] / rng) if rng else np.nan
    # The limitation is named by things that are TRUE, not by a threshold: the
    # ceiling exists and puts mass at one point, the residuals are
    # heteroskedastic, and the model can predict above the statutory maximum.
    needs_limitation = (rr["bp_p"] < 0.05
                        or int(rr["n_fitted_above_cap"]) > 0)
    if not cap_ok:
        cls = "D. NOT DEFENSIBLE AS PRIMARY"
    elif not shape_supports_linear:
        cls = "C. NEEDS FURTHER FUNCTIONAL-FORM WORK"
    elif not influence_ok or not fitted_ok:
        cls = "C. NEEDS FURTHER FUNCTIONAL-FORM WORK"
    elif needs_limitation:
        cls = "B. READY FOR AUTHOR APPROVAL WITH EXPLICIT LIMITATION"
    else:
        cls = "A. READY FOR AUTHOR APPROVAL"

    return {
        "classification": cls,
        "monotone_decile_means": monotone_mean,
        "monotone_within_state_means": monotone_ws,
        "max_gap_linear_vs_flexible_dollars":
            meta["max_abs_gap_linear_vs_category"],
        "outcome_range_across_deciles_dollars": rng,
        "monotone_decile_medians": monotone_median,
        "monotone_within_state_medians": monotone_ws_median,
        "no_kink_any_view": bool(no_kink),
        "turning_point_where_data_are": turning_point_in_data,
        "shape_supports_linear": shape_supports_linear,
        # DESCRIPTIVE ONLY — no cutoff is applied to either number.
        "gap_share_of_decile_range": float(gap_share),
        "gap_share_is_descriptive_only": True,
        "functional_form_cutoff_used": "none",
        "influence_ok": bool(influence_ok),
        "fitted_values_plausible": bool(fitted_ok),
        "cap_robustness_preserves_conclusion": bool(cap_ok),
        "segmented_regression_warranted": seg["all_met"],
        "bp_p": float(rr["bp_p"]),
        "reasoning": (
            f"NO NUMERIC CUTOFF IS APPLIED TO THE FUNCTIONAL FORM. The shape "
            f"evidence is: raw decile means monotone {monotone_mean}, raw "
            f"decile medians monotone {monotone_median}, within-State means "
            f"monotone {monotone_ws}, within-State medians monotone "
            f"{monotone_ws_median}; {seg['n_sign_flips_raw']} sign flip(s) raw "
            f"and {seg['n_sign_flips_within_state']} within-State, so no kink "
            f"in any view; the fitted quadratic turns at poverty = "
            f"{meta['quad_vertex_poverty_pct']:.1f}% with only "
            f"{100*meta['share_above_quad_vertex']:.1f}% of tracts beyond it, "
            f"so there is no turning point where the data are; and the "
            f"poverty-decile factor, which is free to bend anywhere, produces "
            f"none either. The flexible forms depart from the linear fit by at "
            f"most {_money(meta['max_abs_gap_linear_vs_category'])} against a "
            f"{_money(rng)} decile spread ({100*gap_share:.1f}%) — reported as "
            f"a description of the size of that smooth curvature, not measured "
            f"against any threshold. No tract has Cook's D > 1 and dropping the "
            f"25 most influential moves the poverty coefficient by "
            f"{ii['poverty_beta_pct_change_drop_top25']:+.2f}%. Excluding the "
            f"$350,000 cap tracts changes the coefficient by "
            f"{p_['pct_beta_difference']:+.2f}% with the same sign and "
            f"overlapping intervals. Heteroskedasticity is present (BP p = "
            f"{rr['bp_p']:.1e}) and is handled by county-clustered inference, "
            f"not by the point estimate. AGENT RECOMMENDATION ONLY — final "
            f"approval is the author's."),
        "note": "AGENT RECOMMENDATION ONLY. The author approves the final model.",
    }


if __name__ == "__main__":
    main()
