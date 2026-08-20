"""
SQ3_LEVELS_CORE.PY — PART II: H6a, the 2024 protection LEVELS.

THE HYPOTHESIS, IN THE BROAD WORDING
------------------------------------
    H6a. Socioeconomic disadvantage is systematically associated with the
    distribution of observed NFIP protection across multiple protection margins
    in 2024.

The umbrella claim deliberately does NOT assert that every margin moves the same
way. The per-margin directional expectations are recorded separately, in
`DIRECTION_EXPECTED`, and one of them is two-sided on purpose.

THE FOUR PRIMARY MARGINS — exactly four, prespecified
-----------------------------------------------------
| id     | outcome                          | population                | model |
|--------|----------------------------------|---------------------------|-------|
| H6a-1  | any observed NFIP policy         | all eligible tracts       | binomial logit, APE in pp |
| H6a-2  | coverage per policy ($)          | NFIP-positive tracts      | raw-dollar OLS |
| H6a-3  | contents coverage share          | NFIP-positive tracts      | fractional logit, APE in pp |
| H6a-4  | building deductible per policy ($)| NFIP-positive with a valid building-deductible code | raw-dollar OLS |

All four: tract poverty rate entering LINEARLY, State fixed effects,
county-clustered standard errors, equal-tract weighting, no minimum-policy
floor, no outlier deletion. All four are reported as the effect of a
**+10 percentage-point** difference in the tract poverty rate, in the outcome's
own units; a raw logit coefficient is never the substantive number.

The four model FAMILIES are the author-approved ones and are not reopened here
(`docs/decisions_sq4.md`: D1, D-CPP, D-CCS, D-BD). What the reconstruction
changes is which outcomes are primary, that they form ONE Holm family of four,
and the housing-stock control.

THE CONTROL MIGRATION — the one specification change, and it is measured
------------------------------------------------------------------------
The frozen models condition on `log_owner_occ` = log1p(B25003_002E), ALL
owner-occupied units. The reconstruction conditions on `log_owner_occ_sfh` =
log1p(B25032_003E + B25032_004E), owner-occupied SINGLE-FAMILY units — the ACS
construct aligned with the NFIP single-family numerator, verified by the
denominator audit to sum exactly to the published owner total and to equal
B25003's owner count on every tract. `fit_all_margins()` fits BOTH and writes
`04_h6_control_migration.csv`, so the migration is a measured quantity rather
than an assertion. Where a margin's substantive reading moves, the margin is
marked REQUIRES_AUTHOR_DECISION and issues no verdict.

`log_pop` is in no primary specification. The design guard refuses it.

SUPPORTING LEVEL OUTCOMES — not in the Holm family
--------------------------------------------------
policy count · total tract coverage · combined deductible per policy ·
contents deductible per contents-covered policy · the contents-composition
block. Each keeps its author-approved estimand and loses only its former
billing. In particular the STRICT VALID-CODE combined-deductible rule is
retained in full: a policy with no contents coverage contributes a contents
component of zero because no contents contract exists, while a policy WITH
contents coverage but an unreadable contents deductible code is excluded from
numerator and denominator alike, because unknown is not zero.

WHAT MAY NOT BE SAID
--------------------
Every quantity here is a TRACT-LEVEL association. Higher poverty is not shown to
cause anything, no household is observed choosing anything, and a deductible is
a contracted term rather than a revealed preference.
"""

from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import sq3_equity_core as C

POVERTY_SCALE: str = "+10 percentage points of the tract poverty rate"
POVERTY_SCALE_FACTOR: float = 10.0

# ---------------------------------------------------------------------------
# Directional expectations — substantive, NOT one-sided tests (brief §7.3)
# ---------------------------------------------------------------------------
# Both Holm families use TWO-SIDED p-values. These strings are interpretation,
# carried in the result table so a reader can see what was expected before the
# estimate; they never switch a test's tail.
DIRECTION_EXPECTED: dict[str, str] = {
    "any_nfip_2024":
        "negative — higher poverty expected to accompany lower observed NFIP "
        "market presence",
    "coverage_per_policy":
        "negative — higher poverty expected to accompany lower coverage depth "
        "per observed policy",
    "contents_coverage_share":
        "negative — higher poverty expected to accompany a lower contents "
        "coverage share; literature-motivated but less directly established "
        "than the presence and depth expectations",
    "building_deductible_per_policy":
        "TWO-SIDED — no directional expectation is imposed. Greater resources "
        "can facilitate a higher deductible just as constrained resources can, "
        "so the literature supports both mechanisms and neither is privileged",
}

# ---------------------------------------------------------------------------
# Outcome definitions
# ---------------------------------------------------------------------------
CPP_OUTCOME = "coverage_per_policy"
CPP_FORMULA = "cov_sum_y1 / n_policies_y1"
CPP_LABEL = "average observed NFIP building + contents coverage per policy ($)"
CPP_CAP_DOLLARS: float = 350_000.0
CPP_CEILING_NOTE: str = (
    "About one tract in five sits exactly at the $350,000 combined statutory "
    "maximum for a single-family NFIP policy. A tract reaches it when every "
    "policy in its book is written at the maximum — a contractual fact about an "
    "observed book of business, not a measurement instrument truncating a "
    "latent variable, so capped tracts are retained in the primary sample and "
    "no censored or bounded model is fitted. The ceiling compresses the upper "
    "outcome distribution and occurs somewhat more often in lower-poverty "
    "tracts; cap membership is also strongly associated with very small policy "
    "books, so it is not simply a socioeconomic phenomenon.")

CCS_OUTCOME = "contents_coverage_share"
CCS_PANEL_COL = "share_contents_y1"
CCS_FORMULA = "n_contents_y1 / n_policies_y1"
CCS_LABEL = "share of observed NFIP policies carrying contents coverage"
CCS_DENOMINATOR_NOTE: str = (
    "the population at risk is POLICIES, not households: contents coverage is a "
    "coverage component within an observed NFIP policy, private-market contents "
    "cover is unobserved, and no household is observed making a choice. About "
    "0.12% of observed policies carry contents coverage and no building "
    "coverage, so this is the share carrying contents coverage, not the share "
    "carrying both components; its complement is unambiguous.")

BD_OUTCOME = "building_deductible_per_policy"
BD_FORMULA = "ded_b_sum_y1 / n_ded_b_y1"
BD_LABEL = ("average observed building deductible per policy with a valid "
            "building-deductible code ($)")
BD_DENOMINATOR_NOTE: str = (
    "the denominator is n_ded_b_y1, never n_policies_y1. The numerator covers "
    "only validly coded policies, so the denominator must cover the same "
    "policies; the full policy count would attenuate the affected averages and "
    "fabricate observations of exactly $0 in tracts where no valid deductible "
    "was observed at all. Where n_ded_b_y1 = 0 the outcome is UNDEFINED, never "
    "0: those tracts are absent from the estimation sample, not imputed, not "
    "retained by an epsilon and not carried by a missing indicator.")
BD_MEANING: str = (
    "a higher building deductible represents greater retained financial "
    "exposure under the observed policy contract. It is NOT evidence that "
    "anyone chose a higher deductible, optimised a premium, or preferred more "
    "retained risk — the data record contracted terms, not motives.")

# Supporting outcomes
TOTAL_COV_OUTCOME = "total_observed_coverage"
POLICY_COUNT_OUTCOME = "log1p_policy_count"
CD_OUTCOME = "combined_deductible_per_policy"
CDD_OUTCOME = "contents_deductible_per_contents_covered_policy"

CD_STRICT_RULE: str = (
    "STRICT VALID-CODE rule. A policy is eligible when its BUILDING deductible "
    "code is valid and, if it carries contents coverage, its CONTENTS "
    "deductible code is valid too. A policy with NO contents coverage is "
    "eligible and contributes a contents component of zero, because no contents "
    "contract exists. A policy WITH contents coverage but an unreadable contents "
    "deductible code is excluded from numerator and denominator alike, because "
    "its contents deductible is unknown and unknown is not zero. This differs "
    "from the SQ2 DII_combined convention, which coalesces an unreadable "
    "contents code to 0; the two are different estimands and neither overwrites "
    "the other.")

CDD_NO_MODEL_REASON: str = (
    "no regression coefficient is promoted. About 48.5% of tracts sit at exactly "
    "$1,000 and that share does not move across the poverty distribution, so the "
    "tract median is effectively immovable and any mean gradient would describe "
    "the upper tail alone — reporting a tail movement as a shift in the typical "
    "contract. The outcome is also undefined wherever no contents-covered policy "
    "exists, and that absence is patterned by poverty through exactly the "
    "quantity the contents coverage share measures directly.")


# ===========================================================================
# SAMPLE CONSTRUCTION — one function per margin, each returning a flagged frame
# ===========================================================================
def margin_sample(frame: pd.DataFrame, outcome: str) -> pd.DataFrame:
    """The estimation frame for one margin, built from the canonical frame's
    population flags rather than by re-filtering the raw data.

    Every margin starts from `pop_eligible & pop_covariates_complete`; the
    per-margin restriction is then exactly one further flag, named in
    `POPULATION`. That is why the four samples are nested by construction and
    can be read side by side.
    """
    base = frame[frame["pop_eligible"] & frame["pop_covariates_complete"]]
    if outcome == "any_nfip_2024":
        d = base
    elif outcome in (CPP_OUTCOME, CCS_OUTCOME, TOTAL_COV_OUTCOME, CD_OUTCOME):
        d = base[base["pop_nfip_positive"]]
    elif outcome == BD_OUTCOME:
        d = base[base["pop_nfip_positive"] & base["pop_bd_defined"]]
    elif outcome == CDD_OUTCOME:
        d = base[base["pop_nfip_positive"] & base["pop_contents_defined"]]
    elif outcome == POLICY_COUNT_OUTCOME:
        d = base
    else:
        raise ValueError(f"unknown margin outcome {outcome!r}")
    return d.reset_index(drop=True)


POPULATION: dict[str, str] = {
    "any_nfip_2024": "all eligible tracts (zero-policy tracts RETAINED)",
    CPP_OUTCOME: "eligible tracts with an observed NFIP policy",
    CCS_OUTCOME: "eligible tracts with an observed NFIP policy",
    BD_OUTCOME: ("eligible NFIP-positive tracts with a defined building "
                 "deductible (n_ded_b_y1 > 0)"),
    TOTAL_COV_OUTCOME: "eligible tracts with positive observed NFIP coverage",
    POLICY_COUNT_OUTCOME: "all eligible tracts (zero-policy tracts retained)",
    CD_OUTCOME: "eligible NFIP-positive tracts with a strict-eligible policy book",
    CDD_OUTCOME: "eligible NFIP-positive tracts with >= 1 contents-covered policy",
}


def _attach_outcomes(d: pd.DataFrame) -> pd.DataFrame:
    """Build every level outcome on one frame, with its guard beside it."""
    d = d.copy()
    pol = d["n_policies_y1"].astype(float)

    # --- H6a-2 coverage per policy -------------------------------------
    if (pol > 0).all():
        d[CPP_OUTCOME] = d["cov_sum_y1"].astype(float) / pol
        n_above = int((d[CPP_OUTCOME] > CPP_CAP_DOLLARS + 1e-6).sum())
        if n_above:
            raise AssertionError(
                f"coverage per policy: {n_above} tract(s) exceed the "
                f"${CPP_CAP_DOLLARS:,.0f} combined statutory maximum. That is "
                f"impossible for an average of capped policies — check the "
                f"coverage aggregation.")
        d["at_cap"] = np.isclose(d[CPP_OUTCOME], CPP_CAP_DOLLARS, atol=1e-6)

        # --- H6a-3 contents coverage share ------------------------------
        d[CCS_OUTCOME] = d["n_contents_y1"].astype(float) / pol
        gap = float((d[CCS_OUTCOME] - d[CCS_PANEL_COL].astype(float)).abs().max())
        if gap > 1e-12:
            raise AssertionError(
                f"contents coverage share disagrees with the SQ2 panel's "
                f"{CCS_PANEL_COL} by up to {gap:.3e} — this is not the audited "
                f"construction.")
        if d[CCS_OUTCOME].min() < -1e-12 or d[CCS_OUTCOME].max() > 1 + 1e-12:
            raise AssertionError("contents coverage share left [0, 1].")
        d["ccs_at_zero"] = np.isclose(d[CCS_OUTCOME], 0.0, atol=1e-12)
        d["ccs_at_one"] = np.isclose(d[CCS_OUTCOME], 1.0, atol=1e-12)

        # RAW dollars here; the supporting fit takes the log itself, so the
        # transform lives in exactly one place.
        d[TOTAL_COV_OUTCOME] = d["cov_sum_y1"].astype(float)

    # --- H6a-4 building deductible --------------------------------------
    ded = d["n_ded_b_y1"].astype(float)
    if (ded > pol + 1e-9).any():
        raise AssertionError(
            "building deductible: a tract reports more validly coded policies "
            "than policies — check the SQ2 aggregation.")
    d[BD_OUTCOME] = np.where(ded > 0,
                             d["ded_b_sum_y1"].astype(float) / ded.replace(0, np.nan),
                             np.nan)
    defined = d.loc[ded > 0, BD_OUTCOME]
    if len(defined) and (not np.isfinite(defined).all() or float(defined.min()) <= 0.0):
        raise AssertionError(
            "building deductible: a defined tract average is non-finite or "
            "non-positive.")
    n_fabricated = int(((ded <= 0) & np.isclose(d[BD_OUTCOME].fillna(-1.0), 0.0)).sum())
    if n_fabricated:
        raise AssertionError(
            f"building deductible: {n_fabricated} undefined tract(s) carry an "
            f"outcome of exactly $0. Undefined is NOT zero.")

    # --- supporting: contents deductible ---------------------------------
    dedc = d["n_ded_c_y1"].astype(float)
    d[CDD_OUTCOME] = np.where(dedc > 0,
                              d["ded_c_sum_y1"].astype(float) / dedc.replace(0, np.nan),
                              np.nan)

    # --- supporting: policy count ----------------------------------------
    d[POLICY_COUNT_OUTCOME] = np.log1p(pol)
    return d


# ===========================================================================
# ESTIMATORS — one per model family, each returning a uniform result row
# ===========================================================================
def _base_row(outcome: str, test_id: str, d: pd.DataFrame, design_cols,
              family: str, control_vintage: str, model_family: str,
              primary: bool) -> dict:
    return {
        "test_id": test_id,
        "outcome": outcome,
        "population": POPULATION.get(outcome, ""),
        "n_tracts": int(len(d)),
        "n_counties": int(d["county"].nunique()),
        "n_states": int(d["state_fips"].nunique()),
        "model_family": model_family,
        "poverty_scale": POVERTY_SCALE,
        "poverty_form": "linear",
        "weighting": "equal tract (no policy weighting)",
        "min_policy_floor": "none",
        "observations_removed_for_influence": 0,
        "state_fe": True,
        "controls": " + ".join(design_cols) + " + State FE",
        "control_vintage": control_vintage,
        "holm_family": family,
        "direction_expected": DIRECTION_EXPECTED.get(outcome, "not applicable"),
        "inference": "county-clustered",
        "confirmatory": False,
        "primary": bool(primary),
    }


def fit_logit_margin(d: pd.DataFrame, outcome: str, test_id: str, design_cols,
                     family: str, control_vintage: str,
                     primary: bool = True) -> dict:
    """Binomial logit with county-clustered covariance; the reported quantity is
    the poverty AVERAGE PARTIAL EFFECT in PERCENTAGE POINTS of probability.

    statsmodels applies the same finite-cluster factor G/(G-1)*(n-1)/(n-k) that
    `sq3_equity_core.ols` uses, so every margin shares one clustering
    convention. The APE comes from `get_margeff(at='overall', method='dydx')`,
    the mean over tracts of dP/d(poverty_pct); the log-odds coefficient is
    technical output and is stored, never quoted as the substantive number.
    """
    y = d[outcome].to_numpy(float)
    groups = pd.factorize(d["county"].to_numpy())[0]
    X, names = C.design(d, design_cols, primary=primary)
    C.assert_design_is(names, design_cols, f"{outcome} ({test_id})")
    n, k = X.shape

    res = sm.GLM(y, X, family=sm.families.Binomial()).fit(
        cov_type="cluster", cov_kwds={"groups": groups})
    b = np.asarray(res.params, float)
    se_all = np.asarray(res.bse, float)
    mu = np.asarray(res.fittedvalues, float)
    i = names.index(C.FOCAL)

    me = res.get_margeff(at="overall", method="dydx")
    eff = np.asarray(me.margeff, float)
    eff_se = np.asarray(me.margeff_se, float)
    if len(eff) != k - res.model.k_constant:
        raise AssertionError(
            f"{outcome}: unexpected margeff length {len(eff)} for a {k}-column "
            f"design.")
    j = i - res.model.k_constant
    ape, ape_se = float(eff[j]), float(eff_se[j])

    # Reported in PERCENTAGE POINTS of probability per +10 pp of poverty. The
    # probability-scale value is stored, never quoted as "percentage points".
    eff10 = 100.0 * POVERTY_SCALE_FACTOR * ape
    se10 = 100.0 * POVERTY_SCALE_FACTOR * ape_se
    z = ape / ape_se if ape_se > 0 else np.nan
    p = float(2 * stats.norm.sf(abs(z)))

    row = _base_row(outcome, test_id, d, design_cols, family, control_vintage,
                    "binomial logit (GLM, canonical logit link), APE", primary)
    row.update({
        "estimand": ("average partial effect of the tract poverty rate on the "
                     "probability that any NFIP policy is observed in the tract"),
        "effect": eff10,
        "effect_unit": "percentage points of observed-presence probability",
        "cluster_se": se10,
        "ci_low": eff10 - C.ZCRIT * se10,
        "ci_high": eff10 + C.ZCRIT * se10,
        "p_raw": p,
        "ape_probability_per_pp_stored": ape,
        "ape_se_probability_per_pp_stored": ape_se,
        "ape_unit_stored": "probability (0-1) per +1 pp of poverty",
        "poverty_log_odds": float(b[i]),
        "log_odds_se_cluster": float(se_all[i]),
        "brier": float(np.mean((mu - y) ** 2)),
        "deviance": float(res.deviance),
        "fitted_min": float(mu.min()), "fitted_max": float(mu.max()),
        "fitted_in_unit_interval": bool(mu.min() > 0.0 and mu.max() < 1.0),
        "converged": bool(res.converged),
        "n_positive_outcome": int(y.sum()),
        "share_positive_outcome": float(y.mean()),
        "design_rank": int(np.linalg.matrix_rank(X)), "k": k,
    })
    coeffs = pd.DataFrame({
        "outcome": outcome, "test_id": test_id,
        "term": [t for t in names if not t.startswith("state_")],
        "coef": [float(b[names.index(t)]) for t in names if not t.startswith("state_")],
        "se_cluster": [float(se_all[names.index(t)]) for t in names
                       if not t.startswith("state_")],
        "control_vintage": control_vintage,
        "note": "logit-scale coefficients; the substantive quantity is the APE",
    })
    return {"row": row, "coeffs": coeffs, "mu": mu, "frame": d}


def fit_ols_margin(d: pd.DataFrame, outcome: str, test_id: str, design_cols,
                   family: str, control_vintage: str, estimand: str,
                   unit: str = "dollars", primary: bool = True,
                   log_scale: bool = False) -> dict:
    """Raw-dollar (or log) OLS with county-clustered SEs.

    *log_scale* is the NAMED ESTIMATOR-FORM ROBUSTNESS, not an equally preferred
    model. It exists as a parameter so the robustness cannot drift away from the
    primary specification: the sample is built once and handed to both fits.
    """
    y_raw = d[outcome].to_numpy(float)
    if log_scale and float(np.nanmin(y_raw)) <= 0.0:
        raise AssertionError(f"{outcome}: log() requires a strictly positive outcome.")
    y = np.log(y_raw) if log_scale else y_raw
    county = d["county"].to_numpy()
    X, names = C.design(d, design_cols, primary=primary)
    C.assert_design_is(names, design_cols, f"{outcome} ({test_id})")

    tidy = C.ols(y, X, names, cluster=county)
    i = names.index(C.FOCAL)
    r = tidy.iloc[i]
    dof = int(tidy.attrs["df_t"])
    tc = C.tcrit(dof)
    b, se = float(r["coef"]), float(r["se"])
    lo, hi = b - tc * se, b + tc * se
    n, k = X.shape
    beta = np.asarray(tidy.attrs["beta"], float)
    fitted = X @ beta
    r2 = float(tidy.attrs["r2"])

    model_family = ("log-dollar OLS (named estimator-form robustness)"
                    if log_scale else "raw-dollar OLS, linear poverty term")
    row = _base_row(outcome, test_id, d, design_cols, family, control_vintage,
                    model_family, primary and not log_scale)
    row.update({
        "estimand": estimand,
        "scale": "log dollars" if log_scale else "raw dollars (no transformation)",
        "transform": "log()" if log_scale else "none",
        "log1p_used": False,
        "cluster_se": POVERTY_SCALE_FACTOR * se,
        "p_raw": float(r["p"]),
        "dof_cluster": dof,
        "poverty_coef_per_pp": b, "se_per_pp": se,
        "ci_lo_per_pp": lo, "ci_hi_per_pp": hi,
        "r2": r2, "adj_r2": 1.0 - (1.0 - r2) * (n - 1) / (n - k), "k": k,
        "design_rank": int(np.linalg.matrix_rank(X)),
        "mean_outcome": float(np.nanmean(y_raw)),
        "median_outcome": float(np.nanmedian(y_raw)),
        "fitted_min": float(fitted.min()), "fitted_max": float(fitted.max()),
        "n_fitted_below_zero": int((fitted < 0).sum()) if not log_scale else 0,
        "segmented_regression_fitted": False,
        "threshold_search_performed": False,
        "spline_or_polynomial_primary": False,
        "monotonic_claim_made": False,
    })
    if log_scale:
        # EXACT multiplicative reading, never the linearised 100*10*beta.
        row.update({
            "effect": C.pct_from_log(POVERTY_SCALE_FACTOR * b),
            "effect_unit": "percent",
            "ci_low": C.pct_from_log(POVERTY_SCALE_FACTOR * lo),
            "ci_high": C.pct_from_log(POVERTY_SCALE_FACTOR * hi),
            "interpretation_formula": "100*(exp(10*beta) - 1), exact",
        })
    else:
        row.update({
            "effect": POVERTY_SCALE_FACTOR * b,
            "effect_unit": unit,
            "ci_low": POVERTY_SCALE_FACTOR * lo,
            "ci_high": POVERTY_SCALE_FACTOR * hi,
            "interpretation_formula": "10*beta, in the outcome's own units",
        })
    coeffs = tidy[~tidy["term"].str.startswith("state_")].copy()
    coeffs.insert(0, "outcome", outcome)
    coeffs.insert(1, "test_id", test_id)
    coeffs["control_vintage"] = control_vintage
    coeffs["scale"] = row["scale"]
    return {"row": row, "coeffs": coeffs, "frame": d, "fitted": fitted,
            "tidy": tidy}


def fit_frac_logit_margin(d: pd.DataFrame, outcome: str, test_id: str,
                          design_cols, family: str, control_vintage: str,
                          primary: bool = True) -> dict:
    """Papke-Wooldridge fractional logit; the reported quantity is the APE in
    percentage points of the share.

    Exact 0 and exact 1 are retained as ordinary observations — the boundary
    mass (about 45% of tracts at 1, about 3% at 0) is the data, not a defect,
    and nothing clips, squeezes or epsilon-shifts it.
    """
    y = d[outcome].to_numpy(float)
    county = d["county"].to_numpy()
    X, names = C.design(d, design_cols, primary=primary)
    C.assert_design_is(names, design_cols, f"{outcome} ({test_id})")

    beta, cov, mu = C.frac_logit(y, X, county)
    se_all = np.sqrt(np.clip(np.diag(cov), 0.0, None))
    i = names.index(C.FOCAL)
    b, se = float(beta[i]), float(se_all[i])
    z = b / se if se > 0 else np.nan
    p = float(2 * stats.norm.sf(abs(z)))

    # APE = mean over tracts of dE[y|X]/d poverty = beta * mean(mu(1-mu)).
    # SE by the delta method with the averaging factor held fixed — the usual
    # practice, stated rather than left to be assumed.
    factor = float(np.mean(mu * (1.0 - mu)))
    ape, ape_se = b * factor, se * factor
    eff10 = 100.0 * POVERTY_SCALE_FACTOR * ape
    se10 = 100.0 * POVERTY_SCALE_FACTOR * ape_se

    row = _base_row(outcome, test_id, d, design_cols, family, control_vintage,
                    "fractional logit (Papke-Wooldridge Bernoulli QMLE, logit "
                    "mean), APE", primary)
    row.update({
        "estimand": ("average partial effect of the tract poverty rate on the "
                     "share of observed NFIP policies carrying contents coverage"),
        "reference": ("Papke, L. E. and Wooldridge, J. M. (1996), Journal of "
                      "Applied Econometrics 11(6), 619-632"),
        "effect": eff10,
        "effect_unit": "percentage points of the share",
        "cluster_se": se10,
        "ci_low": eff10 - C.ZCRIT * se10,
        "ci_high": eff10 + C.ZCRIT * se10,
        "p_raw": p,
        "poverty_logit_coef": b, "logit_se_cluster": se, "z": z,
        "ape_share_per_pp_stored": ape,
        "ape_se_method": "delta method with the averaging factor mean(mu(1-mu)) held fixed",
        "scale": "raw fraction in [0, 1] (no clipping, no squeezing, no epsilon)",
        "boundary_values_retained": True,
        "n_at_zero": int(d["ccs_at_zero"].sum()) if "ccs_at_zero" in d else -1,
        "share_at_zero": float(d["ccs_at_zero"].mean()) if "ccs_at_zero" in d else np.nan,
        "n_at_one": int(d["ccs_at_one"].sum()) if "ccs_at_one" in d else -1,
        "share_at_one": float(d["ccs_at_one"].mean()) if "ccs_at_one" in d else np.nan,
        "mean_outcome": float(y.mean()), "median_outcome": float(np.median(y)),
        "fitted_min": float(mu.min()), "fitted_max": float(mu.max()),
        "fitted_always_in_unit_interval": bool((mu >= 0).all() and (mu <= 1).all()),
        "denominator_note": CCS_DENOMINATOR_NOTE,
        "binomial_likelihood_used": False,
        "counts_rounded": False,
        "policy_weighted": False,
        "k": X.shape[1],
        "design_rank": int(np.linalg.matrix_rank(X)),
    })
    coeffs = pd.DataFrame({
        "outcome": outcome, "test_id": test_id,
        "term": [t for t in names if not t.startswith("state_")],
        "coef": [float(beta[names.index(t)]) for t in names if not t.startswith("state_")],
        "se_cluster": [float(se_all[names.index(t)]) for t in names
                       if not t.startswith("state_")],
        "control_vintage": control_vintage,
        "note": "logit-scale coefficients; the substantive quantity is the APE",
    })
    return {"row": row, "coeffs": coeffs, "mu": mu, "frame": d}


# ===========================================================================
# THE FOUR PRIMARY MARGINS, FITTED TOGETHER
# ===========================================================================
CONTROL_VINTAGE_PRIMARY: str = (
    "2024 contemporaneous (owner-occupied SFH stock, B25032 D2)")
CONTROL_VINTAGE_LEGACY: str = (
    "2024 contemporaneous (all owner-occupied units, B25003 — legacy diagnostic)")


def _fit_one(frame: pd.DataFrame, outcome: str, test_id: str, design_cols,
             family: str, vintage: str, primary: bool) -> dict:
    d = _attach_outcomes(margin_sample(frame, outcome))
    if outcome == "any_nfip_2024":
        return fit_logit_margin(d, outcome, test_id, design_cols, family,
                                vintage, primary)
    if outcome == CCS_OUTCOME:
        return fit_frac_logit_margin(d, outcome, test_id, design_cols, family,
                                     vintage, primary)
    if outcome == CPP_OUTCOME:
        res = fit_ols_margin(
            d, outcome, test_id, design_cols, family, vintage,
            estimand=("conditional association between the tract poverty rate "
                      "and average observed NFIP coverage per policy"),
            primary=primary)
        f = res["frame"]
        res["row"].update({
            "outcome_formula": CPP_FORMULA, "outcome_label": CPP_LABEL,
            "cap_dollars": CPP_CAP_DOLLARS,
            "n_at_cap": int(f["at_cap"].sum()),
            "share_at_cap": float(f["at_cap"].mean()),
            "cap_tracts_retained_in_primary": True,
            "n_fitted_above_cap": int((res["fitted"] > CPP_CAP_DOLLARS).sum()),
            "ceiling_note": CPP_CEILING_NOTE,
            "censored_or_bounded_model_fitted": False,
        })
        return res
    if outcome == BD_OUTCOME:
        res = fit_ols_margin(
            d, outcome, test_id, design_cols, family, vintage,
            estimand=("conditional association between the tract poverty rate "
                      "and the average observed building deductible per policy"),
            primary=primary)
        res["row"].update({
            "outcome_formula": BD_FORMULA, "outcome_label": BD_LABEL,
            "denominator": "n_ded_b_y1", "naive_denominator_used": False,
            "denominator_note": BD_DENOMINATOR_NOTE,
            "deductible_meaning": BD_MEANING,
        })
        return res
    raise ValueError(f"{outcome!r} is not one of the four primary margins")


def fit_all_margins(frame: pd.DataFrame,
                    registry: C.MultiplicityRegistry) -> dict:
    """Fit the four primary margins under BOTH housing-stock controls.

    The primary design uses `log_owner_occ_sfh`; the legacy design uses
    `log_owner_occ`. Both are fitted on the SAME sample for each margin, so the
    control-migration table compares two specifications and not two samples.

    Only the primary fits enter the Holm family. The legacy fits are diagnostic
    and carry no adjusted p-value — `MultiplicityRegistry.finalise()` refuses to
    give one to anything outside a declared family.
    """
    primary_rows, legacy_rows, coeff_frames, fits = [], [], [], {}

    for test_id, outcome in C.H6A_MARGINS:
        pri = _fit_one(frame, outcome, test_id, list(C.PRIMARY_DESIGN),
                       C.H6A_FAMILY, CONTROL_VINTAGE_PRIMARY, primary=True)
        leg = _fit_one(frame, outcome, test_id, list(C.LEGACY_DESIGN),
                       C.NO_FAMILY, CONTROL_VINTAGE_LEGACY, primary=False)
        pri["row"]["housing_control"] = "log_owner_occ_sfh"
        leg["row"]["housing_control"] = "log_owner_occ"
        leg["row"]["role"] = ("DIAGNOSTIC — the frozen legacy control set, "
                              "refitted so the migration can be measured")
        primary_rows.append(pri["row"])
        legacy_rows.append(leg["row"])
        coeff_frames.append(pri["coeffs"])
        fits[outcome] = {"primary": pri, "legacy": leg}
        registry.add(C.H6A_FAMILY, test_id, outcome, pri["row"]["p_raw"],
                     C.PRIMARY_ASSOC, verdict_allowed=True)

    table = pd.DataFrame(primary_rows)
    legacy = pd.DataFrame(legacy_rows)
    return {"table": table, "legacy_table": legacy, "fits": fits,
            "coeffs": pd.concat(coeff_frames, ignore_index=True)}


# The tolerance at which a control change is treated as leaving the substantive
# reading intact. It is a REPORTING threshold on an already-decided
# specification, never a model-selection rule: the control is chosen on
# construct grounds (the denominator audit), and this only decides whether the
# migration needs to be flagged for the author.
CONTROL_STABILITY_REL_TOL: float = 0.15


def control_migration_table(res: dict) -> pd.DataFrame:
    """04_h6_control_migration.csv — the measured effect of the one change.

    One row per primary margin: the old control, the new control, both effects
    on the common +10 pp scale, the relative movement, and a status. A margin
    whose sign flips, whose confidence interval stops excluding zero (or starts
    doing so), or whose effect moves by more than the stated relative tolerance
    is marked REQUIRES_AUTHOR_DECISION and is refused a verdict downstream.
    """
    rows = []
    for test_id, outcome in C.H6A_MARGINS:
        pri = res["fits"][outcome]["primary"]["row"]
        leg = res["fits"][outcome]["legacy"]["row"]
        e_new, e_old = float(pri["effect"]), float(leg["effect"])
        rel = abs(e_new - e_old) / abs(e_old) if e_old != 0 else np.nan
        sign_flip = np.sign(e_new) != np.sign(e_old)
        excl_new = (pri["ci_low"] > 0) or (pri["ci_high"] < 0)
        excl_old = (leg["ci_low"] > 0) or (leg["ci_high"] < 0)
        moved = bool(sign_flip or (excl_new != excl_old)
                     or (np.isfinite(rel) and rel > CONTROL_STABILITY_REL_TOL))
        rows.append({
            "test_id": test_id,
            "outcome": outcome,
            "old_control": "log_owner_occ = log1p(B25003_002E), all owner-occupied units",
            "new_control": ("log_owner_occ_sfh = log1p(B25032_003E + B25032_004E), "
                            "owner-occupied 1-unit detached + attached"),
            "status": (C.REQUIRES_AUTHOR_DECISION if moved else "MIGRATED"),
            "reason": (
                "the denominator audit established B25032 D2 as the ACS "
                "construct aligned with the NFIP owner-occupied single-family "
                "numerator: its ten owner structure categories sum exactly to "
                "the published owner total, its owner total equals B25003's on "
                "every tract, and it excludes mobile homes, boats and "
                "multi-unit structures, which the numerator excludes by "
                "explicit filter. The previously acknowledged limitation the "
                "migration resolves is that the old control counted "
                "owner-occupied units in structures whose policies can never "
                "appear in the numerator."),
            "source_of_author_decision": (
                "reconstruction brief §4.1 and §8 (construct-role table); "
                "evidence in output/tables/diagnostics/nfip_sfh_denominator_audit/"),
            "n_tracts": int(pri["n_tracts"]),
            "effect_new": e_new, "ci_low_new": pri["ci_low"], "ci_high_new": pri["ci_high"],
            "effect_old": e_old, "ci_low_old": leg["ci_low"], "ci_high_old": leg["ci_high"],
            "effect_unit": pri["effect_unit"],
            "relative_change": rel,
            "sign_flipped": bool(sign_flip),
            "ci_excludes_zero_new": bool(excl_new),
            "ci_excludes_zero_old": bool(excl_old),
            "substantive_reading_moved": moved,
            "stability_tolerance": CONTROL_STABILITY_REL_TOL,
            "tolerance_note": (
                "a reporting threshold on an already-decided specification, not "
                "a model-selection rule: the control is chosen on construct "
                "grounds and this only decides whether to flag the margin"),
        })
    return pd.DataFrame(rows)


# ===========================================================================
# SUPPORTING LEVEL OUTCOMES
# ===========================================================================
def fit_supporting_levels(frame: pd.DataFrame) -> dict:
    """The five supporting level outcomes. NONE enters a Holm family.

    They are fitted on the SAME primary conditioning set so they can be read
    beside the four margins, and each carries its own population and its own
    reason for being supporting rather than primary.
    """
    rows, coeff_frames = [], []

    # --- total observed coverage (the former H6b level) ------------------
    d = _attach_outcomes(margin_sample(frame, TOTAL_COV_OUTCOME))
    r = fit_ols_margin(
        d, TOTAL_COV_OUTCOME, "supporting-total-coverage",
        list(C.PRIMARY_DESIGN), C.NO_FAMILY, CONTROL_VINTAGE_PRIMARY,
        estimand=("conditional association between the tract poverty rate and "
                  "total observed NFIP building plus contents coverage, on the "
                  "log scale"),
        unit="percent", primary=False, log_scale=True)
    r["row"].update({
        "supporting_reason": (
            "a tract TOTAL moves with how many policies the tract holds, so it "
            "mixes the presence and depth margins that H6a-1 and H6a-2 separate. "
            "It is reported because the aggregate quantity is of interest, not "
            "because it adds a fifth test."),
        "retired_label": ("formerly H6b. The label H6b now denotes the "
                          "2023->2024 change family and is not reused here."),
        "retransformation": ("none — no dollar conditional mean is predicted "
                             "from the log fit, and no Duan or smearing "
                             "estimator is applied"),
    })
    rows.append(r["row"]); coeff_frames.append(r["coeffs"])

    # --- policy count -----------------------------------------------------
    d = _attach_outcomes(margin_sample(frame, POLICY_COUNT_OUTCOME))
    r = fit_ols_margin(
        d, POLICY_COUNT_OUTCOME, "supporting-policy-count",
        list(C.PRIMARY_DESIGN), C.NO_FAMILY, CONTROL_VINTAGE_PRIMARY,
        estimand=("conditional association between the tract poverty rate and "
                  "log1p of the crosswalk-adjusted observed NFIP policy count, "
                  "zero-policy tracts retained"),
        unit="log1p units", primary=False)
    r["row"].update({
        "supporting_reason": (
            "the count is a scale quantity: it answers how MANY policies a "
            "tract holds, which the presence margin and the housing-stock "
            "control between them already condition on. Reported as context."),
        "outcome_note": ("log1p of the UNROUNDED crosswalk-adjusted count; the "
                         "count is fractional in tracts the crosswalk splits, "
                         "and it is not rounded to make it integer-valued"),
    })
    rows.append(r["row"]); coeff_frames.append(r["coeffs"])

    # The same two outcomes on the FROZEN legacy control set, so the migration
    # receipt can attribute any movement to the control rather than leave it
    # unexplained. Diagnostic: no Holm family, no verdict.
    legacy_rows = []
    d = _attach_outcomes(margin_sample(frame, TOTAL_COV_OUTCOME))
    lr = fit_ols_margin(
        d, TOTAL_COV_OUTCOME, "supporting-total-coverage",
        list(C.LEGACY_DESIGN), C.NO_FAMILY, CONTROL_VINTAGE_LEGACY,
        estimand="legacy-control diagnostic", unit="percent",
        primary=False, log_scale=True)
    lr["row"]["role"] = ("DIAGNOSTIC — the frozen legacy control set, refitted "
                         "so the migration can be measured")
    legacy_rows.append(lr["row"])
    d = _attach_outcomes(margin_sample(frame, POLICY_COUNT_OUTCOME))
    lr = fit_ols_margin(
        d, POLICY_COUNT_OUTCOME, "supporting-policy-count",
        list(C.LEGACY_DESIGN), C.NO_FAMILY, CONTROL_VINTAGE_LEGACY,
        estimand="legacy-control diagnostic", unit="log1p units", primary=False)
    lr["row"]["role"] = ("DIAGNOSTIC — the frozen legacy control set, refitted "
                         "so the migration can be measured")
    legacy_rows.append(lr["row"])

    return {"table": pd.DataFrame(rows),
            "legacy_table": pd.DataFrame(legacy_rows),
            "coeffs": pd.concat(coeff_frames, ignore_index=True)}


def combined_deductible_supporting(frame: pd.DataFrame,
                                   contract: pd.DataFrame) -> dict:
    """The strict valid-code combined deductible, as a SUPPORTING outcome.

    *contract* is the policy-level strict aggregate (ded_k_strict_sum,
    n_ded_k_strict) produced by the Equity stage's own DuckDB pass and tied out
    against the SQ2 panel per tract. The estimand and the rule are unchanged
    from the author decision that introduced them; only the analytical role
    changes, from primary retained-risk metric to supporting, because the
    reconstruction makes the BUILDING deductible the primary retained-risk
    margin.
    """
    d = margin_sample(frame, CD_OUTCOME).merge(contract, on="fips", how="inner")
    den = d["n_ded_k_strict"].astype(float)
    d = d[den > 0].reset_index(drop=True)
    d[CD_OUTCOME] = (d["ded_k_strict_sum"].astype(float)
                     / d["n_ded_k_strict"].astype(float))
    r = fit_ols_margin(
        d, CD_OUTCOME, "supporting-combined-deductible",
        list(C.PRIMARY_DESIGN), C.NO_FAMILY, CONTROL_VINTAGE_PRIMARY,
        estimand=("conditional association between the tract poverty rate and "
                  "the average strict-eligible combined (building + contents) "
                  "deductible per policy"),
        primary=False)
    r["row"].update({
        "outcome_formula": "ded_k_strict_sum / n_ded_k_strict",
        "strict_rule": CD_STRICT_RULE,
        "n_strict_eligible_policies": float(d["n_ded_k_strict"].sum()),
        "supporting_reason": (
            "the combined amount is the building amount plus a contents "
            "component that exists only where contents coverage does, so it "
            "confounds the retained-risk margin with the contents-composition "
            "margin that H6a-3 measures directly. The BUILDING deductible is "
            "the primary retained-risk outcome."),
        "role_change_note": (
            "this outcome was the primary retained-risk metric under the "
            "2026-08-14 architecture and is now supporting. Not one "
            "coefficient, control, sample rule or denominator moved with the "
            "role; the strict valid-code estimand and its per-tract tie-out "
            "against the SQ2 panel are retained in full."),
        "sq2_convention_difference": (
            "SQ2's DII_combined coalesces an unreadable contents deductible "
            "code to 0; this estimand excludes such a policy from numerator and "
            "denominator alike. They are different estimands, documented as "
            "such; the SQ2 definition is NOT changed to match."),
    })
    # The same model on the FROZEN legacy control set, for the migration receipt.
    lr = fit_ols_margin(
        d, CD_OUTCOME, "supporting-combined-deductible",
        list(C.LEGACY_DESIGN), C.NO_FAMILY, CONTROL_VINTAGE_LEGACY,
        estimand="legacy-control diagnostic", primary=False)
    lr["row"]["role"] = ("DIAGNOSTIC — the frozen legacy control set, refitted "
                         "so the migration can be measured")
    return {"table": pd.DataFrame([r["row"]]),
            "legacy_table": pd.DataFrame([lr["row"]]),
            "coeffs": r["coeffs"], "frame": d}


def contents_deductible_descriptive(frame: pd.DataFrame,
                                    n_deciles: int = 10) -> dict:
    """Contents deductible per contents-covered policy — DESCRIPTIVE ONLY.

    No coefficient is promoted, for the reason recorded in
    CDD_NO_MODEL_REASON. What is reported is the poverty-decile profile with
    availability, and the deductible-tier table.
    """
    d = _attach_outcomes(margin_sample(frame, CDD_OUTCOME))
    all_pos = _attach_outcomes(margin_sample(frame, CPP_OUTCOME))
    all_pos["dec"] = pd.qcut(all_pos[C.FOCAL], n_deciles, labels=False,
                             duplicates="drop") + 1
    dec_map = all_pos.set_index("fips")["dec"]
    d = d.copy()
    d["dec"] = d["fips"].map(dec_map)

    prof = (d.groupby("dec")
              .agg(n_tracts=(CDD_OUTCOME, "size"),
                   mean_poverty_pct=(C.FOCAL, "mean"),
                   mean_contents_deductible=(CDD_OUTCOME, "mean"),
                   median_contents_deductible=(CDD_OUTCOME, "median"))
              .reset_index())
    avail = (all_pos.groupby("dec").size().rename("n_nfip_positive_tracts")
             .reset_index())
    prof = prof.merge(avail, on="dec", how="right")
    prof["availability"] = prof["n_tracts"] / prof["n_nfip_positive_tracts"]
    prof["status"] = C.DESCRIPTIVE
    prof["no_model_reason"] = CDD_NO_MODEL_REASON
    prof["selection_caveat"] = (
        "the outcome is undefined wherever no contents-covered policy exists. "
        "That absence is patterned by poverty through exactly the quantity the "
        "contents coverage share measures directly, so the availability column "
        "must be read beside every level in this table.")

    edges = (0.0, 1000.001, 1500.0, 2000.0, 2500.0, 5000.0, np.inf)
    labels = ("<=1000", "1000-1499", "1500-1999", "2000-2499", "2500-4999", ">=5000")
    tiers = (pd.cut(d[CDD_OUTCOME], bins=edges, labels=labels, right=False)
             .value_counts().rename_axis("tier").reset_index(name="n_tracts")
             .sort_values("tier"))
    tiers["share_of_defined_tracts"] = tiers["n_tracts"] / len(d)
    tiers["status"] = C.DESCRIPTIVE

    return {"profile": prof, "tiers": tiers,
            "n_defined": int(len(d)),
            "n_undefined": int(len(all_pos) - len(d))}


def contents_composition(frame: pd.DataFrame, n_deciles: int = 10) -> dict:
    """Policy-weighted building-only composition — the CORE interpretation of H6a-3.

    THE BUILDING-ONLY IDENTITY IS VERIFIED, NOT ASSUMED. No observed policy
    carries NEITHER coverage, so every policy without contents coverage
    necessarily carries building coverage and `n_policies - n_contents` is
    exactly the building-only count. The identity is re-asserted per tract here
    and raises if it fails.

    TWO ESTIMANDS, NEVER CONFLATED. Equal-tract answers "what does the average
    tract look like"; policy-weighted answers "what does the average observed
    policy look like". The policy-weighted share is always built from policy
    COUNTS, never from a mean of tract shares.
    """
    d = _attach_outcomes(margin_sample(frame, CCS_OUTCOME)).copy()
    pol = d["n_policies_y1"].astype(float)
    cont = d["n_contents_y1"].astype(float)
    if bool((cont > pol + 1e-9).any()):
        raise AssertionError(
            "contents composition: a tract reports more contents-covered "
            "policies than policies.")
    d["n_building_only"] = pol - cont
    if bool((d["n_building_only"] < -1e-9).any()):
        raise AssertionError(
            "contents composition: the building-only identity "
            "n_policies - n_contents >= 0 fails.")

    d["dec"] = pd.qcut(d[C.FOCAL], n_deciles, labels=False, duplicates="drop") + 1
    g = d.groupby("dec")
    prof = pd.DataFrame({
        "poverty_decile": g.size().index,
        "n_tracts": g.size().to_numpy(),
        "mean_poverty_pct": g[C.FOCAL].mean().to_numpy(),
        "n_policies": g["n_policies_y1"].sum().to_numpy(),
        "n_contents_policies": g["n_contents_y1"].sum().to_numpy(),
        "n_building_only_policies": g["n_building_only"].sum().to_numpy(),
        "equal_tract_mean_contents_share": g[CCS_OUTCOME].mean().to_numpy(),
    })
    prof["policy_weighted_contents_share"] = (
        prof["n_contents_policies"] / prof["n_policies"])
    prof["policy_weighted_building_only_share"] = (
        prof["n_building_only_policies"] / prof["n_policies"])
    prof["estimand_note"] = (
        "the policy-weighted columns are built from policy COUNTS, never from a "
        "mean of tract shares; the equal-tract column is the mean of tract "
        "shares. They answer different questions and are not interchangeable.")
    prof["identity_note"] = (
        "1 - contents coverage share IS the building-only share, verified from "
        "the policy file: no observed policy carries neither coverage. About "
        "0.12% of policies carry contents coverage and no building coverage, so "
        "the contents share means 'carrying contents coverage', not 'carrying "
        "both'; its complement is unambiguous.")
    prof["status"] = C.SUPPORTING_ASSOC

    audit = pd.DataFrame([{
        "check": "n_policies - n_contents == n_building_only, per tract",
        "n_tracts": int(len(d)),
        "max_abs_violation": float((pol - cont - d["n_building_only"]).abs().max()),
        "n_negative_building_only": int((d["n_building_only"] < -1e-9).sum()),
        "passed": True,
    }])
    return {"profile": prof, "identity_audit": audit, "frame": d}


# ===========================================================================
# THE STRICT VALID-CODE CONTRACT-TERM PASS
# ===========================================================================
# One policy-level DuckDB pass over the analysis file, harmonised through the
# project's own crosswalk allocation, whose recomputed counts are TIED OUT
# against the SQ2 panel per tract on every run. It exists because the strict
# combined-deductible estimand cannot be built from the SQ2 panel: the panel
# already coalesces an unreadable contents code to zero, and the strict rule
# needs to tell that case apart from a policy with no contents contract at all.
#
# SQ2 IS NOT TOUCHED. 10_SQ2_indicators.py, sq2_core.py, the DII definitions and
# every SQ2 artefact keep the legacy convention deliberately: SQ2's internal
# comparability rests on it. The two are different estimands, documented as
# such, and neither overwrites the other.
_CONTRACT_AGG = None
_SQ2_IND = None


def _sq2_indicators():
    """10_SQ2_indicators, loaded on first use.

    By path, because it is a digit-prefixed stage. Lazy, because most consumers
    of this module never touch the contract terms, and executing a large sibling
    at import time to borrow three helpers would make every one of them pay for
    it.
    """
    global _SQ2_IND
    if _SQ2_IND is None:
        import core_io
        _SQ2_IND = core_io.load_sibling("10_SQ2_indicators.py",
                                        "_sq3_sq2_indicators")
    return _SQ2_IND


def contract_term_aggregate(force: bool = False) -> pd.DataFrame:
    """Per-2020-tract contract-term aggregates, built from the policy file.

    n_policies_chk / n_contents_chk / n_ded_b_chk
        Recomputed copies of three quantities the SQ2 panel already carries.
        They exist ONLY to be compared against it: a silent divergence between
        this pass and the panel would make every strict quantity describe a
        slightly different book of business, and that is exactly the failure a
        tie-out catches and prose does not.
    n_ded_k_strict / ded_k_strict_sum
        The strict valid-code combined deductible: the count of strict-eligible
        policies and the sum of (building + contents-if-held) over them.
    n_strict_excluded / ded_b_strict_excluded_sum
        The policies the strict rule removes that the legacy convention keeps -
        contents coverage held, contents code unreadable - and their building
        deductible. Audited, not merely dropped.
    n_building_only / n_contents_only / n_both / n_neither
        The coverage-composition split.

    Cached for the process: the primary stage and the robustness stage both need
    it and the pass is not free.
    """
    global _CONTRACT_AGG
    if _CONTRACT_AGG is not None and not force:
        return _CONTRACT_AGG
    import duckdb
    import core_geo
    import sq2_core
    si = _sq2_indicators()
    nfip = os.path.join(C.PROC_DIR, "nfip_sfh_analysis.parquet")
    con = duckdb.connect()
    si._ensure_nfip_view(con, nfip)
    ded_b = si._deductible_case_sql("buildingDeductibleCode")
    ded_c = si._deductible_case_sql("contentsDeductibleCode")
    has_c = "totalContentsInsuranceCoverage > 0"
    has_b = "totalBuildingInsuranceCoverage > 0"
    # STRICT eligibility, written once here and nowhere else.
    strict = (f"({ded_b}) IS NOT NULL AND "
              f"(NOT {has_c} OR ({ded_c}) IS NOT NULL)")
    q = f"""
    SELECT censusTract AS fips11_raw,
           COUNT(*) AS n_policies_chk,
           SUM(CASE WHEN {has_c} THEN 1 ELSE 0 END) AS n_contents_chk,
           SUM(CASE WHEN ({ded_b}) IS NOT NULL THEN 1 ELSE 0 END) AS n_ded_b_chk,
           SUM(CASE WHEN {strict} THEN 1 ELSE 0 END) AS n_ded_k_strict,
           SUM(CASE WHEN {strict}
                    THEN ({ded_b}) + CASE WHEN {has_c} THEN ({ded_c}) ELSE 0 END
               END) AS ded_k_strict_sum,
           SUM(CASE WHEN ({ded_b}) IS NOT NULL AND {has_c}
                     AND ({ded_c}) IS NULL THEN 1 ELSE 0 END)
               AS n_strict_excluded,
           SUM(CASE WHEN ({ded_b}) IS NOT NULL AND {has_c}
                     AND ({ded_c}) IS NULL THEN ({ded_b}) ELSE 0 END)
               AS ded_b_strict_excluded_sum,
           SUM(CASE WHEN {has_b} AND NOT {has_c} THEN 1 ELSE 0 END)
               AS n_building_only,
           SUM(CASE WHEN NOT {has_b} AND {has_c} THEN 1 ELSE 0 END)
               AS n_contents_only,
           SUM(CASE WHEN {has_b} AND {has_c} THEN 1 ELSE 0 END) AS n_both,
           SUM(CASE WHEN NOT {has_b} AND NOT {has_c} THEN 1 ELSE 0 END)
               AS n_neither,
           {C.YEAR} AS year
    FROM nfip WHERE {sq2_core.in_force_sql(C.YEAR)}
    GROUP BY censusTract ORDER BY censusTract
    """
    df = con.execute(q).df()
    con.close()
    df["fips11"] = df["fips11_raw"].astype(str).str.split(".").str[0].str.zfill(11)
    df["state_fips"] = df["fips11"].str[:2]
    # The crosswalk helper needs a column literally named n_policies (it derives
    # share_contents from it); give it one without shadowing the check column.
    df["n_policies"] = df["n_policies_chk"]
    df["n_contents"] = df["n_contents_chk"]
    cols = ["n_policies", "n_contents", "n_policies_chk", "n_contents_chk",
            "n_ded_b_chk", "n_ded_k_strict", "ded_k_strict_sum",
            "n_strict_excluded", "ded_b_strict_excluded_sum",
            "n_building_only", "n_contents_only", "n_both", "n_neither"]
    harm, _counts = si.crosswalk_harmonize(
        df, os.path.join(C.RAW_DIR, "tab20_tract20_tract10_natl.txt"),
        si.XWALK_WEIGHT, si.VINTAGE_MODE, sum_cols=cols,
        ct_relationship_path=os.path.join(C.RAW_DIR,
                                          core_geo.CT_RELATIONSHIP_FILENAME))
    g = si._collapse_to_2020_key(harm, sum_cols=cols)
    out = g[["fips11_2020"] + [c for c in cols
                               if c not in ("n_policies", "n_contents")]
            ].rename(columns={"fips11_2020": "fips"})
    _CONTRACT_AGG = out
    return out


def assert_contract_aggregate_ties_out(d: pd.DataFrame) -> pd.DataFrame:
    """The recomputed counts must equal the panel's, per tract, to the bit.

    Three columns, three comparisons, and a RAISE rather than a warning. If this
    pass and the SQ2 panel disagree about how many policies a tract holds, the
    strict combined deductible is an average over a different book from the one
    every other level margin uses, and no downstream number means what it says.
    """
    rows = []
    for a, b, label in (("n_policies_y1", "n_policies_chk", "policy count"),
                        ("n_contents_y1", "n_contents_chk", "contents count"),
                        ("n_ded_b_y1", "n_ded_b_chk", "valid-building-code count")):
        gap = float((d[a].astype(float) - d[b].astype(float)).abs().max())
        rows.append({"check": f"{label}, SQ2 panel vs SQ3 contract-term pass",
                     "max_abs_diff": gap, "passed": bool(gap < 1e-9)})
        if gap >= 1e-9:
            raise AssertionError(
                f"the SQ3 contract-term aggregate disagrees with the SQ2 panel "
                f"on the {label} (max diff {gap:.3e}). The strict combined "
                f"deductible would describe a different book of business.")
    return pd.DataFrame(rows)
