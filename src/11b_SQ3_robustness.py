"""
11B_SQ3_ROBUSTNESS.PY — robustness for the reconstructed SQ3 Equity primaries.

WHAT IS HERE, AND WHAT IS NOT
------------------------------
Everything in this file is a sensitivity or a specification robustness OF A
CURRENT PRIMARY MODEL. The primary stage does not execute it; run it separately:

    python src/11b_SQ3_robustness.py

The legacy R1-R11 battery is GONE. It iterated the retired Section-1.4 METRICS
list, whose outcomes are either superseded by an author-approved per-policy
estimand or were never contract-term estimands at all. Robustness of a retired
specification is not robustness of anything the reconstruction reports, and
leaving it beside the new primaries would invite a reader to weigh a retired
model against them. The historical numbers remain in git history and in the
pre-approval diagnostic scripts.

THE BLOCKS
----------
  R1  INFERENCE           HC1 vs county-clustered standard errors, all eight
                          primary margins. The point estimate is identical by
                          construction; only the interval moves.
  R2  CLUSTER LEVEL       State-clustered and two-way alternatives beside the
                          county-clustered primary.
  R3  FIXED EFFECTS       county fixed effects (within-county demeaning) instead
                          of State fixed effects.
  R4  ESTIMATOR FORM      linear probability model for the presence margin;
                          log-dollar OLS for the two dollar margins.
  R5  TARGETED SAMPLE     the $350,000 statutory-ceiling exclusion for coverage
                          per policy, and the >= 5 observed-policy floor for the
                          contents coverage share.
  R6  LEAVE-ONE-STATE-OUT for the contents coverage share: 51 refits, the range
                          of the average partial effect, and any sign reversal.
  R7  CHANGE MARGINS      the H6b working specification under alternative
                          inference and fixed effects.
  R8  RESIDUAL DEPENDENCE county-block Moran's I of the residuals, all eight
                          margins — the empirical claim county clustering rests
                          on. R1/R2 show what the choice does to the intervals;
                          this shows what motivates it.

NONE OF THIS IS A MULTIPLICITY FAMILY. Robustness fits carry raw p-values only;
the two Holm families live in the primary stage and hold exactly four tests
each. A robustness fit can never join one.

NO ESTIMATOR IS SELECTED HERE. Every block reports the primary beside the
alternative and states whether the substantive reading survives; nothing is
promoted because an interval narrowed.

OUTPUT  output/tables/sq3/h6a_levels/robustness/
        output/tables/sq3/h6b_changes/robustness/
"""

from __future__ import annotations

import argparse
import os
import sys
import time

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

# Repo root first, as every other stage does: sq3_equity_core resolves the run's
# years at import, which imports config from the root (X-018).
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import core_io
import core_stats
import sq3_equity_core as C
import sq3_levels_core as L
import sq3_changes_core as CH

BASE_DIR = C.BASE_DIR
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR or
# FIA_UNIVERSE is set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass or universe tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()
YEAR = C.YEAR

ANALYSIS_NAME: str = "SQ3 Equity — robustness of the reconstructed primaries"
LOG_PATH: str = os.path.join("output", "logs", "sq3_robustness.log")
OUT_MANIFEST: str = os.path.join("output", "tables", "sq3",
                                 "sq3_robustness_manifest.json")
DIR_LEV_ROB: str = C.DIR_H6A_ROBUST
DIR_CHG_ROB: str = os.path.join(C.DIR_H6B, "robustness")

ROBUSTNESS_RULE: str = (
    "a robustness fit reports the primary beside the alternative and states "
    "whether the substantive reading survives. It carries a RAW p-value only: "
    "the two Holm families live in the primary stage, hold exactly four tests "
    "each, and a robustness fit can never join one. No estimator is selected "
    "here, and nothing is promoted because an interval narrowed.")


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
    ]


# ---------------------------------------------------------------------------
# Shared refit helpers
# ---------------------------------------------------------------------------
def _county_demeaned(d: pd.DataFrame, cols: "list[str]", outcome: str):
    """Within-county demeaning: county fixed effects without 3,142 dummies.

    Algebraically identical to including a full county dummy block, and it is
    used because that block would be larger than several of the samples. The
    degrees-of-freedom correction below subtracts the absorbed effects, so the
    interval is the one a dummy specification would give.
    """
    sub = d.dropna(subset=cols + [outcome]).reset_index(drop=True)
    g = sub.groupby("county")
    y = sub[outcome].to_numpy(float) - g[outcome].transform("mean").to_numpy(float)
    X = np.column_stack([
        sub[c].to_numpy(float) - g[c].transform("mean").to_numpy(float)
        for c in cols])
    return sub, y, X


def _row(block: str, outcome: str, spec: str, effect: float, se: float,
         lo: float, hi: float, p: float, n: int, ncl: int, unit: str,
         note: str = "") -> dict:
    return {
        "block": block, "outcome": outcome, "spec": spec,
        "effect": effect, "effect_unit": unit, "se": se,
        "ci_low": lo, "ci_high": hi, "p_raw": p,
        "n_tracts": n, "n_clusters": ncl,
        "holm_family": C.NO_FAMILY, "p_holm": np.nan,
        "confirmatory": False, "role": "ROBUSTNESS — not a primary result",
        "robustness_rule": ROBUSTNESS_RULE, "note": note,
    }


# ---------------------------------------------------------------------------
# R1 / R2 — inference
# ---------------------------------------------------------------------------
def r1_r2_inference(frame: pd.DataFrame, primary: pd.DataFrame) -> pd.DataFrame:
    """HC1, State-clustered and county-clustered intervals for the level margins.

    The POINT ESTIMATE is identical across all three by construction — only the
    covariance changes — so a difference in the table is a difference in the
    interval and nothing else. County clustering stays primary: the within-county
    residual dependence this project measured is the reason it was adopted, and
    it is not revisited because another choice gives a shorter interval.
    """
    rows = []
    for test_id, outcome in C.H6A_MARGINS:
        if outcome == "any_nfip_2024":
            # The logit's cluster variance is statsmodels'; the HC1 counterpart
            # is its heteroskedasticity-robust form on the same fit.
            d = L._attach_outcomes(L.margin_sample(frame, outcome))
            X, names = C.design(d, list(C.PRIMARY_DESIGN))
            y = d[outcome].to_numpy(float)
            i = names.index(C.FOCAL)
            for spec, kw in (("county-clustered (PRIMARY)",
                              {"cov_type": "cluster",
                               "cov_kwds": {"groups": pd.factorize(d["county"])[0]}}),
                             ("State-clustered",
                              {"cov_type": "cluster",
                               "cov_kwds": {"groups": pd.factorize(d["state_fips"])[0]}}),
                             ("HC1 (no clustering)", {"cov_type": "HC1"})):
                res = sm.GLM(y, X, family=sm.families.Binomial()).fit(**kw)
                me = res.get_margeff(at="overall", method="dydx")
                j = i - res.model.k_constant
                ape = float(np.asarray(me.margeff, float)[j])
                se = float(np.asarray(me.margeff_se, float)[j])
                e, s = 1000.0 * ape, 1000.0 * se
                z = ape / se if se > 0 else np.nan
                ncl = (d["county"].nunique() if "county" in spec
                       else d["state_fips"].nunique() if "State" in spec else len(d))
                rows.append(_row("R1/R2 inference", outcome, spec, e, s,
                                 e - C.ZCRIT * s, e + C.ZCRIT * s,
                                 float(2 * stats.norm.sf(abs(z))),
                                 len(d), int(ncl),
                                 "percentage points of observed-presence probability"))
            continue

        d = L._attach_outcomes(L.margin_sample(frame, outcome))
        if outcome == L.CCS_OUTCOME:
            X, names = C.design(d, list(C.PRIMARY_DESIGN))
            y = d[outcome].to_numpy(float)
            i = names.index(C.FOCAL)
            for spec, key in (("county-clustered (PRIMARY)", "county"),
                              ("State-clustered", "state_fips")):
                beta, cov, mu = C.frac_logit(y, X, d[key].to_numpy())
                se = float(np.sqrt(np.clip(np.diag(cov), 0, None))[i])
                b = float(beta[i])
                f = float(np.mean(mu * (1 - mu)))
                e, s = 100.0 * 10.0 * b * f, 100.0 * 10.0 * se * f
                z = b / se if se > 0 else np.nan
                rows.append(_row("R1/R2 inference", outcome, spec, e, s,
                                 e - C.ZCRIT * s, e + C.ZCRIT * s,
                                 float(2 * stats.norm.sf(abs(z))),
                                 len(d), int(d[key].nunique()),
                                 "percentage points of the share"))
            continue

        y = d[outcome].to_numpy(float)
        X, names = C.design(d, list(C.PRIMARY_DESIGN))
        i = names.index(C.FOCAL)
        for spec, cl in (("county-clustered (PRIMARY)", d["county"].to_numpy()),
                         ("State-clustered", d["state_fips"].to_numpy()),
                         ("HC1 (no clustering)", None)):
            tidy = C.ols(y, X, names, cluster=cl)
            r = tidy.iloc[i]
            tc = C.tcrit(int(tidy.attrs["df_t"]))
            b, se = float(r["coef"]), float(r["se"])
            ncl = len(np.unique(cl)) if cl is not None else len(d)
            rows.append(_row("R1/R2 inference", outcome, spec, 10.0 * b, 10.0 * se,
                             10.0 * (b - tc * se), 10.0 * (b + tc * se),
                             float(r["p"]), len(d), int(ncl), "dollars"))
    out = pd.DataFrame(rows)
    out["point_estimate_note"] = (
        "the point estimate is identical across the rows of a margin by "
        "construction; only the covariance and therefore the interval changes")
    return out


# ---------------------------------------------------------------------------
# R3 — county fixed effects
# ---------------------------------------------------------------------------
def r3_county_fe(frame: pd.DataFrame) -> pd.DataFrame:
    """County fixed effects instead of State fixed effects, dollar margins.

    A much finer conditioning set: it asks whether the poverty gradient survives
    comparison WITHIN a county rather than within a State. It is a robustness,
    not a better model — a county-demeaned comparison discards the
    between-county variation that a national equity question is partly about.
    """
    rows = []
    for outcome, unit in ((L.CPP_OUTCOME, "dollars"),
                          (L.BD_OUTCOME, "dollars")):
        d = L._attach_outcomes(L.margin_sample(frame, outcome))
        cols = list(C.PRIMARY_DESIGN)
        sub, y, X = _county_demeaned(d, cols, outcome)
        names = list(cols)
        tidy = C.ols(y, X, names, cluster=sub["county"].to_numpy())
        i = names.index(C.FOCAL)
        r = tidy.iloc[i]
        tc = C.tcrit(int(tidy.attrs["df_t"]))
        b, se = float(r["coef"]), float(r["se"])
        rows.append(_row("R3 county fixed effects", outcome,
                         "within-county demeaning, county-clustered",
                         10.0 * b, 10.0 * se, 10.0 * (b - tc * se),
                         10.0 * (b + tc * se), float(r["p"]),
                         len(sub), int(sub["county"].nunique()), unit,
                         note=("algebraically identical to a full county dummy "
                               "block; discards between-county variation, which "
                               "is part of what a national equity question asks "
                               "about, so it is a robustness and not a better "
                               "model")))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# R4 — estimator form
# ---------------------------------------------------------------------------
def r4_estimator_form(frame: pd.DataFrame) -> pd.DataFrame:
    """LPM for the presence margin; log-dollar OLS for the two dollar margins.

    Each is a NAMED estimator-form robustness and none is an equally preferred
    model. The sample is built once and handed to both fits, so the robustness
    cannot drift away from the primary specification.
    """
    rows = []
    d = L._attach_outcomes(L.margin_sample(frame, "any_nfip_2024"))
    y = d["any_nfip_2024"].to_numpy(float)
    X, names = C.design(d, list(C.PRIMARY_DESIGN))
    tidy = C.ols(y, X, names, cluster=d["county"].to_numpy())
    i = names.index(C.FOCAL)
    r = tidy.iloc[i]
    tc = C.tcrit(int(tidy.attrs["df_t"]))
    b, se = float(r["coef"]), float(r["se"])
    fitted = X @ np.asarray(tidy.attrs["beta"], float)
    rows.append({**_row("R4 estimator form", "any_nfip_2024",
                        "linear probability model", 1000.0 * b, 1000.0 * se,
                        1000.0 * (b - tc * se), 1000.0 * (b + tc * se),
                        float(r["p"]), len(d), int(d["county"].nunique()),
                        "percentage points of observed-presence probability",
                        note="the primary is a binomial logit reported as an APE"),
                 "n_fitted_outside_unit_interval": int(((fitted < 0) | (fitted > 1)).sum()),
                 "share_fitted_outside_unit_interval": float(((fitted < 0) | (fitted > 1)).mean())})

    for outcome in (L.CPP_OUTCOME, L.BD_OUTCOME):
        d = L._attach_outcomes(L.margin_sample(frame, outcome))
        res = L.fit_ols_margin(d, outcome, "robustness", list(C.PRIMARY_DESIGN),
                               C.NO_FAMILY, L.CONTROL_VINTAGE_PRIMARY,
                               estimand="log-dollar robustness", primary=False,
                               log_scale=True)
        rr = res["row"]
        rows.append(_row("R4 estimator form", outcome,
                         "log-dollar OLS (log(), not log1p())",
                         rr["effect"], np.nan, rr["ci_low"], rr["ci_high"],
                         rr["p_raw"], rr["n_tracts"], rr["n_counties"], "percent",
                         note=("exact 100*(exp(10*beta) - 1); the primary is raw "
                               "dollars because the estimand is a contracted "
                               "dollar amount")))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# R5 — targeted sample robustness
# ---------------------------------------------------------------------------
def r5_targeted_samples(frame: pd.DataFrame) -> pd.DataFrame:
    """The statutory-ceiling exclusion and the >= 5 observed-policy floor.

    NEITHER IS A CENSORING CORRECTION AND NEITHER IS A CLEANED SAMPLE. Each
    describes a DIFFERENT POPULATION, and the primary population is unchanged:

      the ceiling  $350,000 is the combined statutory maximum for a
                   single-family NFIP policy. A tract sits exactly there when
                   every policy in its book is written at the maximum — a
                   contractual fact about an observed book, not a latent
                   variable being truncated.
      the floor    a small policy book makes a tract SHARE noisy. Excluding
                   small books answers "what does a well-supported tract look
                   like", which is a different question from "what does the
                   average tract look like".
    """
    rows = []

    d = L._attach_outcomes(L.margin_sample(frame, L.CPP_OUTCOME))
    keep = d[~d["at_cap"]].reset_index(drop=True)
    res = L.fit_ols_margin(keep, L.CPP_OUTCOME, "robustness",
                           list(C.PRIMARY_DESIGN), C.NO_FAMILY,
                           L.CONTROL_VINTAGE_PRIMARY,
                           estimand="cap-exclusion robustness", primary=False)
    rr = res["row"]
    rows.append(_row("R5 targeted sample", L.CPP_OUTCOME,
                     "excluding tracts exactly at the $350,000 statutory maximum",
                     rr["effect"], rr["cluster_se"], rr["ci_low"], rr["ci_high"],
                     rr["p_raw"], rr["n_tracts"], rr["n_counties"], "dollars",
                     note=(f"{int(d['at_cap'].sum()):,} of {len(d):,} tracts "
                           f"excluded ({d['at_cap'].mean():.1%}). NOT a censoring "
                           f"correction: capped tracts are retained in the "
                           f"primary and describe a real book of business.")))

    d = L._attach_outcomes(L.margin_sample(frame, L.CCS_OUTCOME))
    sub = d[d["n_policies_y1"] >= 5].reset_index(drop=True)
    res = L.fit_frac_logit_margin(sub, L.CCS_OUTCOME, "robustness",
                                  list(C.PRIMARY_DESIGN), C.NO_FAMILY,
                                  L.CONTROL_VINTAGE_PRIMARY, primary=False)
    rr = res["row"]
    share_pol = float(sub["n_policies_y1"].sum() / d["n_policies_y1"].sum())
    rows.append(_row("R5 targeted sample", L.CCS_OUTCOME,
                     ">= 5 observed policies", rr["effect"], rr["cluster_se"],
                     rr["ci_low"], rr["ci_high"], rr["p_raw"], rr["n_tracts"],
                     rr["n_counties"], "percentage points of the share",
                     note=(f"retains {share_pol:.1%} of observed policies. A "
                           f"targeted SMALL-DENOMINATOR sensitivity describing a "
                           f"different population — not cleaning, not a corrected "
                           f"sample and not a preferred population.")))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# R6 — leave-one-State-out
# ---------------------------------------------------------------------------
def r6_leave_one_state_out(frame: pd.DataFrame) -> pd.DataFrame:
    """51 refits of the contents-coverage-share primary, one State removed each.

    The question is whether the national association is carried by one State.
    Reported as a distribution — range, median, sign reversals — never as 51
    separate results, and no State is excluded on the strength of it.
    """
    d = L._attach_outcomes(L.margin_sample(frame, L.CCS_OUTCOME))
    rows = []
    for st in sorted(d["state_fips"].unique()):
        sub = d[d["state_fips"] != st].reset_index(drop=True)
        res = L.fit_frac_logit_margin(sub, L.CCS_OUTCOME, "robustness",
                                      list(C.PRIMARY_DESIGN), C.NO_FAMILY,
                                      L.CONTROL_VINTAGE_PRIMARY, primary=False)
        rr = res["row"]
        rows.append({"state_fips_excluded": st, "n_tracts": rr["n_tracts"],
                     "effect": rr["effect"], "ci_low": rr["ci_low"],
                     "ci_high": rr["ci_high"], "p_raw": rr["p_raw"]})
    t = pd.DataFrame(rows)
    t["effect_unit"] = "percentage points of the share"
    t["block"] = "R6 leave-one-State-out"
    t["outcome"] = L.CCS_OUTCOME
    t["ape_range_min"] = t["effect"].min()
    t["ape_range_max"] = t["effect"].max()
    t["ape_median"] = t["effect"].median()
    t["n_sign_reversals"] = int((np.sign(t["effect"]) != np.sign(t["effect"].median())).sum())
    t["n_intervals_excluding_zero"] = int(((t["ci_low"] > 0) | (t["ci_high"] < 0)).sum())
    t["role"] = "ROBUSTNESS — not a primary result"
    t["robustness_rule"] = ROBUSTNESS_RULE
    t["note"] = ("reported as a distribution, never as 51 separate results. No "
                 "State is excluded from the primary on the strength of it.")
    return t


# ---------------------------------------------------------------------------
# R7 — the change margins
# ---------------------------------------------------------------------------
def r7_change_inference(chframe: pd.DataFrame) -> pd.DataFrame:
    """The H6b working specification under alternative inference and FE.

    Robustness of a WORKING SPECIFICATION. It cannot promote that specification
    to approved status: what it can show is whether the reading depends on the
    covariance or the fixed-effect level, which is worth knowing before an
    author freezes anything.
    """
    rows = []
    for _test_id, outcome in C.H6B_MARGINS:
        spec = CH.CHANGE_SPECS[outcome]
        cols = list(CH.VINTAGES[CH.PRIMARY_VINTAGE])
        # THE PRIMARY'S SAMPLE, not this block's own. `fit_all_changes` builds
        # one frame from the union of BOTH vintages' covariates so the vintage
        # comparison is of specifications rather than populations; a robustness
        # block that dropped on its own vintage's columns alone would describe
        # 33 more tracts than the model it is the robustness of.
        allcols = sorted({c for v in CH.VINTAGES.values() for c in v})
        sub = chframe[chframe[spec["sample_flag"]]]
        sub = sub[sub[outcome].notna()].dropna(subset=allcols).reset_index(drop=True)
        y = 100.0 * sub[outcome].to_numpy(float)
        X, names = C.design(sub, cols)
        # The frozen H6b primary conditions on 2023 BASELINE controls, so the
        # focal column is poverty_pct_2023. Read from the vintage map rather
        # than written out, so the robustness cannot drift from the primary.
        i = names.index(CH.FOCAL_BY_VINTAGE[CH.PRIMARY_VINTAGE])
        for label, cl in (("county-clustered (PRIMARY)",
                           sub["county"].to_numpy()),
                          ("State-clustered", sub["state_fips"].to_numpy()),
                          ("HC1 (no clustering)", None)):
            tidy = C.ols(y, X, names, cluster=cl)
            r = tidy.iloc[i]
            tc = C.tcrit(int(tidy.attrs["df_t"]))
            b, se = float(r["coef"]), float(r["se"])
            ncl = len(np.unique(cl)) if cl is not None else len(sub)
            rows.append(_row("R7 change inference", outcome, label,
                             10.0 * b, 10.0 * se, 10.0 * (b - tc * se),
                             10.0 * (b + tc * se), float(r["p"]),
                             len(sub), int(ncl), spec["unit"],
                             note=CH.PRIMARY_SPEC_STATUS))
        # county fixed effects
        s2, yc, Xc = _county_demeaned(
            sub.assign(**{outcome: 100.0 * sub[outcome]}), cols, outcome)
        tidy = C.ols(yc, Xc, list(cols), cluster=s2["county"].to_numpy())
        r = tidy.iloc[list(cols).index(CH.FOCAL_BY_VINTAGE[CH.PRIMARY_VINTAGE])]
        tc = C.tcrit(int(tidy.attrs["df_t"]))
        b, se = float(r["coef"]), float(r["se"])
        rows.append(_row("R7 change inference", outcome,
                         "county fixed effects (within-county demeaning)",
                         10.0 * b, 10.0 * se, 10.0 * (b - tc * se),
                         10.0 * (b + tc * se), float(r["p"]),
                         len(s2), int(s2["county"].nunique()), spec["unit"],
                         note=CH.PRIMARY_SPEC_STATUS))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# R8 — the residual dependence that justifies the clustering convention
# ---------------------------------------------------------------------------
def r8_residual_dependence(frame: pd.DataFrame,
                           chframe: pd.DataFrame) -> pd.DataFrame:
    """County-block Moran's I of the residuals, level margins and change margins.

    WHY THIS IS HERE RATHER THAN IN A METHODS FOOTNOTE. County clustering is the
    primary inference convention across the whole Equity stage, and the reason
    is an empirical claim: residuals are dependent WITHIN counties. R1/R2 above
    show what the choice DOES to the intervals; this block shows what motivates
    it. Reporting the first without the second leaves the convention resting on
    an assertion.

    The statistic is `core_stats.morans_i_block_residuals`, the project's one
    implementation — a geometry-free proxy that treats two tracts as neighbours
    iff they sit in the same county, which is exactly the block structure the
    clustering assumes. It is NOT tract contiguity and is not presented as it.

    Diagnostic only: nothing is selected on it, and a large I is not a reason to
    change an estimator here.
    """
    rows = []

    for _test_id, outcome in C.H6A_MARGINS:
        d = L._attach_outcomes(L.margin_sample(frame, outcome))
        y = d[outcome].to_numpy(float)
        X, names = C.design(d, list(C.PRIMARY_DESIGN))
        tidy = C.ols(y, X, names, cluster=d["county"].to_numpy())
        resid = y - X @ np.asarray(tidy.attrs["beta"], float)
        mI, mE, mz, mp = core_stats.morans_i_block_residuals(
            resid, d["county"].to_numpy())
        rows.append({
            "block": "R8 residual dependence", "family": "H6a levels",
            "outcome": outcome, "n_tracts": int(len(d)),
            "n_counties": int(d["county"].nunique()),
            "county_block_morans_I": mI, "expected_I": mE,
            "z": mz, "p": mp,
            "weights": "county co-membership (NOT tract contiguity)",
            "residual_source": ("OLS residuals on the primary conditioning set; "
                                "for the presence and share margins this is the "
                                "linear residual, used as a dependence probe "
                                "rather than as the primary estimator"),
        })

    for _test_id, outcome in C.H6B_MARGINS:
        spec = CH.CHANGE_SPECS[outcome]
        cols = list(CH.VINTAGES[CH.PRIMARY_VINTAGE])
        # As in R7: the residuals must be the PRIMARY's residuals, so the
        # sample is the primary's common frame.
        allcols = sorted({c for v in CH.VINTAGES.values() for c in v})
        sub = chframe[chframe[spec["sample_flag"]]]
        sub = sub[sub[outcome].notna()].dropna(subset=allcols).reset_index(drop=True)
        y = 100.0 * sub[outcome].to_numpy(float)
        X, names = C.design(sub, cols)
        tidy = C.ols(y, X, names, cluster=sub["county"].to_numpy())
        resid = y - X @ np.asarray(tidy.attrs["beta"], float)
        mI, mE, mz, mp = core_stats.morans_i_block_residuals(
            resid, sub["county"].to_numpy())
        rows.append({
            "block": "R8 residual dependence", "family": "H6b changes",
            "outcome": outcome, "n_tracts": int(len(sub)),
            "n_counties": int(sub["county"].nunique()),
            "county_block_morans_I": mI, "expected_I": mE,
            "z": mz, "p": mp,
            "weights": "county co-membership (NOT tract contiguity)",
            "residual_source": "OLS residuals on the working specification",
        })

    out = pd.DataFrame(rows)
    out["role"] = "ROBUSTNESS — not a primary result"
    out["reading"] = (
        "positive block Moran's I means residuals are more alike within a "
        "county than across counties, which is what county-clustered standard "
        "errors are for. Diagnostic only: nothing is selected on it.")
    out["robustness_rule"] = ROBUSTNESS_RULE
    return out


def main(allow_dirty: bool = False, force: bool = False) -> None:
    started = time.time()
    git = core_io.require_clean_working_tree(BASE_DIR, allow_dirty,
                                            "11b_SQ3_robustness.py")
    inputs = stage_inputs(BASE_DIR)
    declared = core_io.validate_inputs(inputs, BASE_DIR)
    stale = core_io.assert_inputs_not_stale(inputs, BASE_DIR, force,
                                            "11b_SQ3_robustness.py")
    C.ensure_dirs(DIR_LEV_ROB, DIR_CHG_ROB)
    written: list[str] = []

    def save(df: pd.DataFrame, directory: str, name: str) -> None:
        C.assert_terminology(df, name)
        core_io.write_table(df, directory, name, written, BASE_DIR)

    print("=" * 78)
    print(f"  {ANALYSIS_NAME}")
    print("=" * 78)
    print(f"  {ROBUSTNESS_RULE}\n")

    frame = C.build_equity_frame()
    frame, _meta = C.add_presence_classes(frame)
    frame = C.add_eal_rank(frame)
    mult = C.MultiplicityRegistry()
    primary = L.fit_all_margins(frame, mult)["table"]

    save(r1_r2_inference(frame, primary), DIR_LEV_ROB,
         "r1_r2_inference_comparison_2024.csv")
    save(r3_county_fe(frame), DIR_LEV_ROB, "r3_county_fixed_effects_2024.csv")
    save(r4_estimator_form(frame), DIR_LEV_ROB, "r4_estimator_form_2024.csv")
    save(r5_targeted_samples(frame), DIR_LEV_ROB, "r5_targeted_samples_2024.csv")
    los = r6_leave_one_state_out(frame)
    save(los, DIR_LEV_ROB, "r6_leave_one_state_out_2024.csv")
    print(f"  R6 leave-one-State-out (contents coverage share): APE range "
          f"[{los['effect'].min():.3f}, {los['effect'].max():.3f}] pp, median "
          f"{los['effect'].median():.3f}, sign reversals "
          f"{int(los['n_sign_reversals'].iloc[0])}")

    chframe = CH.build_change_frame(frame)
    save(r7_change_inference(chframe), DIR_CHG_ROB,
         "r7_change_inference_2023_2024.csv")

    dep = r8_residual_dependence(frame, chframe)
    save(dep, DIR_LEV_ROB, "r8_residual_dependence_2024.csv")
    print("\n  R8 county-block Moran's I of the residuals "
          "(the dependence county clustering exists for):")
    for r in dep.itertuples():
        print(f"    {r.family:<12} {r.outcome:<32} I = {r.county_block_morans_I:+.4f}  "
              f"z = {r.z:8.2f}  p = {r.p:.3g}")

    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME, script="11b_SQ3_robustness.py",
        base_dir=BASE_DIR,
        input_paths=[i.path for i in inputs if os.path.exists(i.path)],
        outputs=written, runtime_seconds=time.time() - started, git=git,
        seed=None, stale_inputs=stale,
        extra={"role": "robustness of the reconstructed SQ3 primaries",
               "declared_inputs": declared,
               "config": {"robustness_rule": ROBUSTNESS_RULE,
                          "legacy_battery_retired": (
                              "R1-R11 iterated the retired Section-1.4 METRICS "
                              "list and are removed; git history is the record"),
                          "blocks": ["R1/R2 inference", "R3 county fixed effects",
                                     "R4 estimator form", "R5 targeted sample",
                                     "R6 leave-one-State-out",
                                     "R7 change inference",
                                     "R8 residual dependence"]}})
    rel = core_io.write_manifest(os.path.join(RUN_ROOT, OUT_MANIFEST), manifest,
                                 BASE_DIR)
    print(f"\n  provenance manifest: {rel}")
    print(f"  {len(written)} tables written.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=ANALYSIS_NAME)
    p.add_argument("--allow-dirty", action="store_true")
    p.add_argument("--force", action="store_true")
    args = p.parse_args()
    tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, LOG_PATH))
    orig = sys.stdout
    sys.stdout = tee                                     # type: ignore[assignment]
    try:
        main(allow_dirty=args.allow_dirty, force=args.force)
    finally:
        sys.stdout = orig
        tee.close()
