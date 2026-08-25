"""
11D_SQ3_CRS_CONTEXT.PY — PART IV: CRS as SUPPORTING INSTITUTIONAL CONTEXT.

WHAT THIS BLOCK ASKS, AND WHAT IT NO LONGER CLAIMS
---------------------------------------------------
Two SUPPORTING ASSOCIATIONAL questions, neither of them a hypothesis:

  CRS INCIDENCE   Among tracts with an observed NFIP policy, is socioeconomic
                  disadvantage associated with the share of the observed policy
                  book carrying a RECORDED CRS class 1-9?

  CRS STRENGTH    Conditional on a positive recorded classification, is
                  socioeconomic disadvantage associated with stronger recorded
                  CRS rating classes?

The labels H9a and H9b are RETIRED, and so is the SUPPORTED / NOT SUPPORTED
machinery that went with them. Nothing in this stage issues a hypothesis
verdict. CRS sits outside both Equity multiplicity families (H6a levels, H6b
changes) and contributes no test to either; the within-block Holm adjustments
that remain are reported for completeness and decide nothing.

WHAT DID NOT CHANGE. Not one estimand, sample rule, estimator, control, cluster
or NULL-semantics decision. The strength convention is still 10 - class, so
higher is stronger; a tract with no class 1-9 policy has NO strength value and
is not scored zero. The measurement limitations travel with the tables exactly
as before.

CONDITIONAL ON OBSERVING POLICIES AT ALL
-----------------------------------------
`crsClassCode` is a field on an NFIP POLICY, so a tract's CRS classification is
read from its observed policy book and exists only where policies are observed.
A tract whose book carries no positive classification is described as having

    no recorded positive CRS classification in the observed NFIP policy book

and NEVER as a "non-CRS tract": community-level CRS participation has not been
established here, and a tract can sit in a participating community while its
observed policies carry no positive class.

SCOPE. H9c (CRS -> observed NFIP participation) was developed during research
design and retired by author decision. Nothing here models policy presence. No
external CRS classification source is read — see
sq3_h9_core.assert_no_external_crs_source.

INPUT:  data/processed/nfip_sfh_analysis.parquet   crsClassCode + the canonical
                                                   2024 in-force policy universe
        data/processed/acs_analysis_2024.parquet   via sq3_equity_compat
        data/processed/acs_race_2024.parquet       via 04b_acs_race_load.py
OUTPUT: output/tables/sq3/crs/
"""

import os
import sys
import time
import argparse
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import core_io
import sq3_h9_core as H9

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR or
# FIA_UNIVERSE is set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass or universe tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()
YEAR = H9.YEAR

ANALYSIS_NAME = ("SQ3 Part IV — CRS institutional context "
                 "(recorded classification incidence and rating strength)")
LOG_PATH = os.path.join("output", "logs", "sq3_crs_context.log")
OUT_MANIFEST = os.path.join("output", "tables", "sq3", "crs",
                            "sq3_crs_context_manifest.json")
# ONE directory. The reconstruction does not put CRS tables under `primary/`:
# a reader who finds a file there is entitled to read it as a current primary
# result, and CRS is supporting institutional context.
DIR_CRS = os.path.join("output", "tables", "sq3", "crs")
DIR_PRIMARY = DIR_CRS
DIR_DESC = DIR_CRS
DIR_ROBUST = DIR_CRS

# S47: the thesis reports two-sided inference at the conventional level and does
# not invent a threshold for H9.
ALPHA = 0.05
READING_RULE = (
    "SUPPORTING ASSOCIATIONAL. The reported quantity is a direction, a "
    "magnitude and a county-clustered 95% interval, read together. NO "
    "hypothesis verdict is issued: this block asks two supporting questions "
    "about institutional context, it is outside both Equity multiplicity "
    "families, and 'supported' is not a status it may assign.")

STATUS = "SUPPORTING_ASSOCIATIONAL"
VERDICT = ("NOT ISSUED — CRS is supporting institutional context, outside the "
           "H6a and H6b multiplicity families")

# The two questions, named. The retired labels are recorded once, here, so a
# reader of an old table can find where its rows went.
QUESTION_LABEL = {"incidence": "CRS incidence", "strength": "CRS strength"}
RETIRED_LABELS = ("the labels H9a (incidence) and H9b (strength) are retired "
                  "together with their SUPPORTED / NOT SUPPORTED machinery")

INCIDENCE_SCOPE = ("the association describes the incidence of RECORDED "
                   "positive CRS classifications in the observed policy book "
                   "ONLY. It does not describe CRS benefit receipt, realized "
                   "discounts, or community CRS participation, none of which is "
                   "observed here.")


def stage_inputs(base_dir: str) -> list[core_io.StageInput]:
    proc = os.path.join(base_dir, "data", "processed")
    return [
        core_io.StageInput(path=os.path.join(proc, "nfip_sfh_analysis.parquet"),
                           produced_by="03_nfip_filters_applied.py"),
        core_io.StageInput(path=os.path.join(proc, f"acs_analysis_{YEAR}.parquet"),
                           produced_by="06_acs_filters_applied.py"),
        core_io.StageInput(path=os.path.join(proc, f"acs_race_{YEAR}.parquet"),
                           produced_by="04b_acs_race_load.py"),
    ]


def _reading(estimate: float, p: float, ci_low: float, ci_high: float,
             expected: str = "negative") -> str:
    """A DIRECTIONAL READING, not a verdict.

    The block reports which way the association runs, whether the interval
    excludes zero, and how that compares with the direction the literature would
    have suggested. It does NOT say "supported": CRS is supporting institutional
    context, sits outside both Equity multiplicity families, and the vocabulary
    of hypothesis support is reserved for those families.
    """
    obs = "negative" if estimate < 0 else ("positive" if estimate > 0 else "zero")
    excludes = (ci_low > 0) or (ci_high < 0)
    agree = "in the direction suggested by the literature" if obs == expected \
        else "in the OPPOSITE direction to the one suggested by the literature"
    interval = ("95% CI excludes zero" if excludes
                else "95% CI includes zero")
    return f"{obs}, {agree}; {interval}"


def _dist_row(s: pd.Series, label: str) -> dict[str, Any]:
    s = s.dropna()
    return {"measure": label, "n": int(len(s)), "mean": float(s.mean()),
            "sd": float(s.std()), "min": float(s.min()), "max": float(s.max()),
            "p10": float(s.quantile(.10)), "p25": float(s.quantile(.25)),
            "median": float(s.median()), "p75": float(s.quantile(.75)),
            "p90": float(s.quantile(.90)),
            "share_exact_0": float((s == 0).mean()),
            "share_exact_1": float((s == 1).mean()),
            "share_interior": float(((s > 0) & (s < 1)).mean()),
            "share_integer_valued": float((s == s.round()).mean())}


def main(allow_dirty: bool = False, force: bool = False) -> None:
    started = time.time()
    git = core_io.require_clean_working_tree(BASE_DIR, allow_dirty,
                                             "11d_SQ3_crs_context.py")
    inputs = stage_inputs(BASE_DIR)
    declared = core_io.validate_inputs(inputs, BASE_DIR)
    stale = core_io.assert_inputs_not_stale(inputs, BASE_DIR, force,
                                            "11d_SQ3_crs_context.py")
    H9.assert_no_external_crs_source([i.path for i in inputs])
    written: list[str] = []

    def save(df: pd.DataFrame, directory: str, name: str) -> None:
        core_io.write_table(df, os.path.join(BASE_DIR, directory), name, written,
                            BASE_DIR)

    print("=" * 78)
    print(f"  PART IV — CRS INSTITUTIONAL CONTEXT  ({YEAR})   [supporting]")
    print("=" * 78)
    print(f"  field      : {H9.H9_FIELD} — {H9.H9_FIELD_DEFINITION}")
    print(f"  source     : {H9.H9_FIELD_SOURCE}")
    print(f"  orientation: {H9.H9_STRENGTH_ORIENTATION}")

    # ---------------------------------------------------------- S28 / S12 ---
    dist = H9.policy_class_distribution()
    acc = H9.national_class_accounting(dist)
    save(dist, DIR_PRIMARY, f"01_crs_policy_class_distribution_{YEAR}.csv")
    save(acc, DIR_DESC, f"02_crs_null_class10_diagnostic_{YEAR}.csv")
    print("\n  policy-level CRS class accounting:")
    for r in acc.itertuples():
        print(f"    {r.bucket:<30} {r.n_policies_h9:>10,}  {r.share_pct:6.3f}%")
    obs = sorted(dist.crs_class.dropna().astype(int))
    print(f"    observed class support: {obs}  (class 1 present: {1 in obs})")

    # --------------------------------------------------------------- frame --
    df, rec = H9.build_h9_frame()
    save(rec, DIR_PRIMARY, f"03_crs_tract_universe_reconciliation_{YEAR}.csv")
    h9b = df[df.n_positive_crs_policies > 0].copy()
    if not set(h9b.fips) <= set(df.fips):
        raise AssertionError("the CRS strength sample is not a subset of the incidence sample.")
    if df.fips.duplicated().any():
        raise AssertionError("duplicate tract in the CRS frame.")
    print(f"\n  H9a sample: {len(df):,} tracts | {df.county.nunique():,} counties "
          f"| {df.state_fips.nunique()} states | "
          f"{int(df.n_policies_h9.sum()):,} policies")
    print(f"  CRS strength sample: {len(h9b):,} tracts (>=1 class 1-9 policy)")
    print("  universe reconciliation:")
    for k, v in rec.reason_difference.value_counts().items():
        print(f"    {k:<72} {v:>7,}")

    meas = df[["fips", "county", "state_fips", "n_policies_h9", "n_class_1_9",
               "n_class_10", "n_crs_null", "crs_discount_class_share",
               "share_class_10", "share_crs_null", "crs_strength_mean",
               "n_positive_crs_policies", "best_class", "worst_class",
               "n_communities", "poverty_pct", "log_owner_occ", "flood_eal"]].copy()
    meas["crs_vintage"] = "not applicable — policy-rating field, no external vintage"
    save(meas, DIR_PRIMARY, f"04_crs_tract_measures_{YEAR}.csv")

    # ------------------------------------------------------ S29 descriptives -
    dd = pd.DataFrame([
        _dist_row(df.crs_discount_class_share, "crs_discount_class_share (H9a)"),
        _dist_row(h9b.crs_strength_mean, "crs_strength_mean (H9b)")])
    dd["median_policies_per_tract"] = [float(df.n_policies_h9.median()),
                                       float(h9b.n_policies_h9.median())]
    dd["median_positive_crs_policies"] = [float(df.n_positive_crs_policies.median()),
                                          float(h9b.n_positive_crs_policies.median())]
    save(dd[dd.measure.str.contains("H9a")], DIR_DESC,
         f"05_crs_incidence_distribution_{YEAR}.csv")
    save(dd[dd.measure.str.contains("H9b")], DIR_DESC,
         f"06_crs_strength_distribution_{YEAR}.csv")

    # S41 socioeconomic / racial profile by incidence group
    df["incidence_group"] = np.select(
        [df.crs_discount_class_share == 0,
         df.crs_discount_class_share == 1],
        ["none recorded (share = 0)", "all recorded (share = 1)"],
        default="partial (0 < share < 1)")
    prof_cols = ["poverty_pct", "median_hh_income", "log_owner_occ",
                 "owner_occupied", "flood_eal", "white_nh_share", "black_nh_share",
                 "hispanic_share", "asian_nh_share", "other_share", "n_policies_h9"]
    prof = (df.groupby("incidence_group")[[c for c in prof_cols if c in df.columns]]
              .mean().reset_index())
    prof.insert(1, "n_tracts", df.groupby("incidence_group").size().values)
    prof["weighting"] = "equal tract (descriptive)"
    prof["caution"] = "descriptive only — no causal interpretation"
    save(prof, DIR_DESC, f"07_crs_ses_race_profile_{YEAR}.csv")

    # ------------------------------------------------------- S22-S25 primary -
    print("\n  " + "-" * 74)
    print("  THE TWO SUPPORTING ASSOCIATIONAL QUESTIONS")
    print("  " + "-" * 74)
    a = H9.fit_fractional_logit(df, "crs_discount_class_share", "poverty_pct")
    b = H9.fit_ols(h9b, "crs_strength_mean", "poverty_pct")
    a["reading"] = _reading(a["estimate"], a["p_raw"], a["ci_low"], a["ci_high"])
    b["reading"] = _reading(b["estimate"], b["p_raw"], b["ci_low"], b["ci_high"])

    def _clean(res: dict) -> dict:
        return {k: v for k, v in res.items() if not k.startswith("_")}

    ta = pd.DataFrame([{**_clean(a), "crs_question": QUESTION_LABEL["incidence"],
                        "status": STATUS, "verdict": VERDICT,
                        "reading_rule": READING_RULE,
                        "outcome": "crs_discount_class_share",
                        "outcome_description": H9.H9A_OUTCOME_DESCRIPTION,
                        "interpretation": H9.H9A_INTERPRETATION,
                        "scope": INCIDENCE_SCOPE,
                        "contrast": "+10 pp poverty -> pp change in the share",
                        "controls": "poverty_pct + log_owner_occ + flood_eal + State FE",
                        "expected_direction": "negative",
                        "null_assumption": H9.H9_NULL_ASSUMPTION,
                        "null_dependence": H9.H9_NULL_DEPENDENCE,
                        "null_limitation": H9.H9_NULL_LIMITATION,
                        "measurement_limitation": H9.H9_MEASUREMENT_LIMITATION}])
    tb = pd.DataFrame([{**_clean(b), "crs_question": QUESTION_LABEL["strength"],
                        "status": STATUS, "verdict": VERDICT,
                        "reading_rule": READING_RULE,
                        "outcome": "crs_strength_mean",
                        "contrast": "+10 pp poverty -> CRS strength units",
                        "controls": "poverty_pct + log_owner_occ + flood_eal + State FE",
                        "expected_direction": "negative",
                        "orientation": H9.H9_STRENGTH_ORIENTATION,
                        "measurement_limitation": H9.H9_MEASUREMENT_LIMITATION}])
    save(ta, DIR_PRIMARY, f"08_crs_incidence_poverty_model_{YEAR}.csv")
    save(tb, DIR_PRIMARY, f"09_crs_strength_poverty_model_{YEAR}.csv")
    print(f"    CRS incidence  APE +10pp = {a['estimate']:+.4f} pp  "
          f"CI [{a['ci_low']:+.4f}, {a['ci_high']:+.4f}]  p={a['p_raw']:.4g}")
    print(f"      {a['reading']}")
    print(f"    CRS strength   +10pp     = {b['estimate']:+.4f} units  "
          f"CI [{b['ci_low']:+.4f}, {b['ci_high']:+.4f}]  p={b['p_raw']:.4g}")
    print(f"      {b['reading']}")
    print(f"    {VERDICT}")

    # S26 H9b functional-form diagnostic
    fitted = b["_fit"]
    yb = h9b.crs_strength_mean.dropna()
    diag = pd.DataFrame([{
        "outcome": "crs_strength_mean", "n": int(len(yb)),
        "support_min": float(yb.min()), "support_max": float(yb.max()),
        "share_integer_valued": float((yb == yb.round()).mean()),
        "skew": float(stats.skew(yb)), "kurtosis": float(stats.kurtosis(yb)),
        "share_at_support_min": float((yb == yb.min()).mean()),
        "share_at_support_max": float((yb == yb.max()).mean()),
        "r2": b["r2"],
        "note": ("the outcome is a POLICY-WEIGHTED MEAN of class-derived "
                 "strength values, not an ordinal single-policy class, so an "
                 "ordered model is not the natural alternative"),
    }])
    save(diag, DIR_DESC, f"10_crs_strength_functional_form_diagnostic_{YEAR}.csv")

    # ------------------------------------------------------ S24/S27 robustness
    ao = H9.fit_ols(df, "crs_discount_class_share", "poverty_pct", scale=10.0 * 100.0)
    ao["reading"] = _reading(ao["estimate"], ao["p_raw"], ao["ci_low"], ao["ci_high"])
    save(pd.DataFrame([{**_clean(ao), "crs_question": QUESTION_LABEL["incidence"],
                        "role": "targeted robustness — not the main estimator",
                        "contrast": "+10 pp poverty -> pp change in the share"}]),
         DIR_ROBUST, f"11_crs_incidence_ols_robustness_{YEAR}.csv")

    # MEASUREMENT-SUPPORT SENSITIVITY (not a competing primary).
    #
    # H9a's denominator is every observed policy, so its support IS n_policies.
    # H9b's value is a mean over class 1-9 policies, so its support is
    # n_crs_strength_policies. The old total-book floor was retired for H9b as
    # the scientifically relevant check: it admitted 1,290 tracts whose strength
    # mean still rested on fewer than five relevant policies. The old rule is
    # kept in the table as the SUPERSEDED row so the change is auditable.
    rows = []
    ra0 = H9.fit_fractional_logit(df, "crs_discount_class_share", "poverty_pct")
    rb0 = H9.fit_ols(h9b, "crs_strength_mean", "poverty_pct")
    rows += [{"spec": "MAIN: all NFIP-positive tracts", "crs_question": QUESTION_LABEL["incidence"],
              "support_variable": "n_policies_h9 (all observed policies)",
              "role": "main", **_clean(ra0),
              "reading": _reading(ra0["estimate"], ra0["p_raw"], ra0["ci_low"], ra0["ci_high"])},
             {"spec": "MAIN: all CRS-strength tracts", "crs_question": QUESTION_LABEL["strength"],
              "support_variable": "n_crs_strength_policies >= 1",
              "role": "main", **_clean(rb0),
              "reading": _reading(rb0["estimate"], rb0["p_raw"], rb0["ci_low"], rb0["ci_high"])}]
    ra5 = H9.fit_fractional_logit(df[df.n_policies_h9 >= 5],
                                  "crs_discount_class_share", "poverty_pct")
    rows.append({"spec": "incidence support: n_policies >= 5", "crs_question": QUESTION_LABEL["incidence"],
                 "support_variable": "n_policies_h9",
                 "role": "measurement-support sensitivity", **_clean(ra5),
                 "reading": _reading(ra5["estimate"], ra5["p_raw"], ra5["ci_low"], ra5["ci_high"])})
    rb_old = H9.fit_ols(h9b[h9b.n_policies_h9 >= 5], "crs_strength_mean",
                        "poverty_pct")
    rows.append({"spec": "SUPERSEDED: total n_policies >= 5", "crs_question": QUESTION_LABEL["strength"],
                 "support_variable": "n_policies_h9 (WRONG support count)",
                 "role": ("superseded - counts policies that do not enter the "
                          "strength mean; admits 1,290 tracts with <5 "
                          "CRS-classed policies"),
                 **_clean(rb_old),
                 "reading": _reading(rb_old["estimate"], rb_old["p_raw"], rb_old["ci_low"], rb_old["ci_high"])})
    rb_new = H9.fit_ols(h9b[h9b.n_crs_strength_policies >= 5],
                        "crs_strength_mean", "poverty_pct")
    rows.append({"spec": "strength support: n_crs_strength_policies >= 5",
                 "crs_question": QUESTION_LABEL["strength"],
                 "support_variable": "n_crs_strength_policies (CORRECT count)",
                 "role": ("measurement-support sensitivity ONLY - not the main model. "
                          "It improves support for the tract-level mean but "
                          "changes the analytical population, and no universal "
                          "threshold of five defines the estimand."),
                 **_clean(rb_new),
                 "reading": _reading(rb_new["estimate"], rb_new["p_raw"], rb_new["ci_low"], rb_new["ci_high"])})
    sens = pd.DataFrame(rows)
    save(sens, DIR_ROBUST, f"12_crs_support_sensitivity_{YEAR}.csv")
    print(f"\n    CRS strength support sensitivity (n_crs_strength_policies >= 5): "
          f"n {rb_new['n']:,}  est {rb_new['estimate']:+.4f}  "
          f"CI [{rb_new['ci_low']:+.4f}, {rb_new['ci_high']:+.4f}]  "
          f"p {rb_new['p_raw']:.4g}  — SENSITIVITY ONLY, not primary")

    # ------------------------- NULL dependence, stated on the record --------
    nullm = H9.fit_fractional_logit(df, "share_crs_null", "poverty_pct")
    n19 = int(df.n_class_1_9.sum())
    n10c = int(df.n_class_10.sum())
    nulldiag = pd.DataFrame([{
        "quantity": "poverty +10pp -> NULL share (same specification as the incidence model)",
        "estimate_pp": nullm["estimate"], "ci_low": nullm["ci_low"],
        "ci_high": nullm["ci_high"], "p_raw": nullm["p_raw"], "n": nullm["n"],
        "incidence_estimate_pp": a["estimate"],
        "mirror_image": "the incidence gradient is the mirror image of the NULL gradient",
        "class_1_9_share_among_non_null": n19 / (n19 + n10c),
        "class_10_share_among_non_null": n10c / (n19 + n10c),
        "null_assumption": H9.H9_NULL_ASSUMPTION,
        "null_dependence": H9.H9_NULL_DEPENDENCE,
        "role": "measurement diagnostic - not a hypothesis, not a verdict"}])
    save(nulldiag, DIR_DESC, f"13_crs_null_dependence_{YEAR}.csv")
    print(f"    NULL-share gradient: {nullm['estimate']:+.4f} pp "
          f"(incidence: {a['estimate']:+.4f} pp) — mirror image, stated on the record")

    # --------------- overall CRS strength: SUPPORTING DECOMPOSITION ---------
    ovm = H9.fit_ols(df, "crs_strength_overall", "poverty_pct")
    sh, stg = float(df.crs_discount_class_share.mean()), float(b["_d"]["crs_strength_mean"].mean())
    inc_ch = stg * (a["estimate"] / 100.0)
    str_ch = sh * b["estimate"]
    dec = pd.DataFrame([
        {"measure": "CRS classification incidence", "margin": "extensive",
         "n": a["n"], "estimate_10pp": a["estimate"],
         "units": "pp of the recorded CRS Class 1-9 share",
         "ci_low": a["ci_low"], "ci_high": a["ci_high"], "p_raw": a["p_raw"],
         "role": "SUPPORTING"},
        {"measure": "conditional CRS rating strength", "margin":
         "intensive, conditional on Class 1-9", "n": b["n"],
         "estimate_10pp": b["estimate"], "units": "CRS strength units",
         "ci_low": b["ci_low"], "ci_high": b["ci_high"], "p_raw": b["p_raw"],
         "role": "SUPPORTING"},
        {"measure": "overall CRS rating strength", "margin":
         "combined extensive x intensive", "n": ovm["n"],
         "estimate_10pp": ovm["estimate"], "units": "CRS strength units",
         "ci_low": ovm["ci_low"], "ci_high": ovm["ci_high"],
         "p_raw": ovm["p_raw"],
         "role": "SUPPORTING DECOMPOSITION ONLY - not a hypothesis, not a verdict"}])
    dec["mean_outcome"] = [float(df.crs_discount_class_share.mean()),
                           float(b["_d"]["crs_strength_mean"].mean()),
                           float(df.crs_strength_overall.mean())]
    dec["share_exact_zero"] = [float((df.crs_discount_class_share == 0).mean()),
                               float("nan"),
                               float((df.crs_strength_overall == 0).mean())]
    dec["incidence_channel_at_means"] = [float("nan"), float("nan"), inc_ch]
    dec["strength_channel_at_means"] = [float("nan"), float("nan"), str_ch]
    dec["incidence_share_of_overall_gradient"] = [
        float("nan"), float("nan"), abs(inc_ch) / (abs(inc_ch) + abs(str_ch))]
    dec["identity"] = "overall == incidence x conditional strength (asserted in core)"
    dec["caveat"] = ("NOT independent confirmation of the incidence result: the overall measure "
                     "uses the same NULL = 0 analytical assumption")
    dec["null_assumption"] = H9.H9_NULL_ASSUMPTION
    save(dec, DIR_PRIMARY, f"14_crs_margin_decomposition_{YEAR}.csv")
    print(f"    overall CRS strength: {ovm['estimate']:+.4f} units "
          f"[{ovm['ci_low']:+.4f}, {ovm['ci_high']:+.4f}] p {ovm['p_raw']:.4g}; "
          f"{100 * abs(inc_ch) / (abs(inc_ch) + abs(str_ch)):.0f}% via incidence")

    # ------------------------------------------------ S43-S46 dependence -----
    dep, dom = H9.community_dependence_diagnostic()
    save(dep, DIR_ROBUST, f"15_crs_community_dependence_diagnostic_{YEAR}.csv")
    print("\n  community dependence (NFIP policy data only): "
          f"{dep.pct_tracts_single_community.iloc[0]:.1f}% of tracts sit in one "
          f"rated community; {dep.pct_communities_crossing_counties.iloc[0]:.1f}% "
          "of communities cross county lines")

    df2 = df.merge(dom, on="fips", how="left")
    h9b2 = h9b.merge(dom, on="fips", how="left")
    crows = []
    for hyp, frame, outcome, fam in (("incidence", df2, "crs_discount_class_share",
                                      "fractional_logit"),
                                     ("strength", h9b2, "crs_strength_mean", "ols")):
        f = frame.dropna(subset=["dominant_cid"]).copy()
        base = (H9.fit_fractional_logit(f, outcome, "poverty_pct")
                if fam == "fractional_logit" else H9.fit_ols(f, outcome, "poverty_pct"))
        for cl in ("county", "dominant_cid", ("county", "dominant_cid")):
            try:
                r = H9.refit_covariance(base, fam, f, cl)
            except Exception as exc:                       # noqa: BLE001
                crows.append({"crs_question": QUESTION_LABEL[hyp], "cluster": str(cl),
                              "feasible": False, "note": str(exc)})
                continue
            crows.append({"crs_question": QUESTION_LABEL[hyp], "feasible": True, **r,
                          "point_estimate_identical_to_primary":
                              bool(abs(r["coef"] - base["coef"]) < 1e-12)})
    cmp_ = pd.DataFrame(crows)
    cmp_["decision_rule"] = ("primary remains COUNTY clustering for consistency "
                             "with the rest of the Equity analyses; community "
                             "structures are robustness. Never selected on p.")
    save(cmp_, DIR_ROBUST, f"16_crs_cluster_inference_comparison_{YEAR}.csv")
    print("  cluster comparison:")
    for r in cmp_[cmp_.feasible == True].itertuples():      # noqa: E712
        print(f"    {r.crs_question:<14} {r.cluster:<40} est {r.estimate:+.4f}  "
              f"p {r.p_raw:.4g}")

    # ---------------------------------------------------- S35-S40 race -------
    print("\n  " + "-" * 74)
    print("  RACE / ETHNICITY SUPPORTING EXTENSIONS")
    print("  " + "-" * 74)
    comp_tables: dict[str, pd.DataFrame] = {}
    for hyp, frame, outcome, fam in (("incidence", df, "crs_discount_class_share",
                                      "fractional_logit"),
                                     ("strength", h9b, "crs_strength_mean", "ols")):
        rows = []
        for col, label in H9.RACE_GROUPS:
            f = frame.dropna(subset=[col])
            # Contrast scaling is derived from the variable inside the core
            # (group shares are 0-1, so +10 pp is +0.10 units).
            res = (H9.fit_fractional_logit(f, outcome, col)
                   if fam == "fractional_logit"
                   else H9.fit_ols(f, outcome, col))
            rows.append({"crs_question": QUESTION_LABEL[hyp], "group": label, "variable": col,
                         "contrast": "+10 pp group share", **_clean(res)})
        t = pd.DataFrame(rows)
        t["p_holm"] = H9.holm(t.p_raw.tolist())
        t["within_block_adjustment"] = (
            f"Holm over the four composition shares in the {QUESTION_LABEL[hyp]} "
            "block. A WITHIN-BLOCK adjustment reported for completeness: CRS "
            "is outside the H6a and H6b families and decides nothing.")
        t["role"] = "supporting equity extension; not a hypothesis and not confirmatory"
        t["status"] = STATUS
        t["verdict"] = VERDICT
        # S7: what these associations are WITH. H9a race results describe
        # RECORDED classification incidence, never benefits or discounts.
        t["association_with"] = (
            H9.H9A_OUTCOME_DESCRIPTION if hyp == "incidence"
            else "conditional CRS rating strength among Class 1-9 policies")
        t["ecological"] = ("tract-level composition; not a statement about "
                           "households of any group")
        if hyp == "incidence":
            t["null_assumption"] = H9.H9_NULL_ASSUMPTION
        comp_tables[QUESTION_LABEL[hyp]] = t
        save(t, DIR_PRIMARY, f"17_crs_{hyp}_race_composition_models_{YEAR}.csv")
        print(f"    {QUESTION_LABEL[hyp]} composition (+10 pp group share):")
        for r in t.itertuples():
            print(f"      {r.group:<20} {r.estimate:+.4f}  "
                  f"[{r.ci_low:+.4f}, {r.ci_high:+.4f}]  "
                  f"p {r.p_raw:.4g}  Holm {r.p_holm:.4g}")

    # S37 joint composition: White omitted
    jrows = []
    for hyp, frame, outcome, fam in (("incidence", df, "crs_discount_class_share",
                                      "fractional_logit"),
                                     ("strength", h9b, "crs_strength_mean", "ols")):
        extra = ("hispanic_share", "asian_nh_share", "other_share")
        f = frame.dropna(subset=["black_nh_share", *extra])
        res = (H9.fit_fractional_logit(f, outcome, "black_nh_share", extra)
               if fam == "fractional_logit"
               else H9.fit_ols(f, outcome, "black_nh_share", extra, scale=10.0 / 100.0))
        jrows.append({"crs_question": QUESTION_LABEL[hyp], "focal": "black_nh_share",
                      "omitted_reference": "white_nh_share",
                      "included": "black + hispanic + asian + other (residual)",
                      "interpretation": ("composition shift toward the focal share "
                                         "RELATIVE to the omitted White share, "
                                         "holding the other modelled shares fixed"),
                      "other_is_nuisance": True, **_clean(res)})
    save(pd.DataFrame(jrows), DIR_PRIMARY, f"18_crs_joint_composition_models_{YEAR}.csv")

    # S38-S40 poverty x race
    for hyp, frame, outcome, fam in (("incidence", df, "crs_discount_class_share",
                                      "fractional_logit"),
                                     ("strength", h9b, "crs_strength_mean", "ols")):
        rows = []
        for col, label in H9.RACE_GROUPS:
            r = H9.fit_interaction(frame.dropna(subset=[col]), outcome, col, fam)
            for m in r["marginals"]:
                rows.append({"crs_question": QUESTION_LABEL[hyp], "group": label, "variable": col,
                             "n": r["n"], "n_counties": r["n_counties"],
                             "interaction_coef": r["interaction_coef"],
                             "interaction_se": r["interaction_se"],
                             "interaction_p_raw": r["interaction_p_raw"],
                             "evaluation_rule": r["evaluation_rule"],
                             "model_family": r["model_family"],
                             "cluster": r["cluster"], **m,
                             "contrast": "+10 pp poverty at the stated group share"})
        t = pd.DataFrame(rows)
        one = t.drop_duplicates("variable")
        adj = dict(zip(one.variable, H9.holm(one.interaction_p_raw.tolist())))
        t["interaction_p_holm"] = t.variable.map(adj)
        t["within_block_adjustment"] = (
            f"Holm over the four interaction terms in the {QUESTION_LABEL[hyp]} "
            "block. A WITHIN-BLOCK adjustment reported for completeness: CRS "
            "is outside the H6a and H6b families and decides nothing.")
        save(t, DIR_PRIMARY, f"19_crs_{hyp}_poverty_race_interactions_{YEAR}.csv")

    # ------------------------------------------------------- S54 summary -----
    summ = pd.DataFrame([
        {"crs_question": QUESTION_LABEL["incidence"],
         "outcome": "crs_discount_class_share",
         "outcome_description": H9.H9A_OUTCOME_DESCRIPTION,
         "interpretation": H9.H9A_INTERPRETATION,
         "scope": INCIDENCE_SCOPE,
         "null_assumption": H9.H9_NULL_ASSUMPTION,
         "null_dependence": H9.H9_NULL_DEPENDENCE,
         "exact_estimand": ("share of a tract's observed NFIP policies carrying a "
                            "RECORDED discount-bearing CRS classification (class 1-9)"),
         "sample": "census tracts with >=1 observed policy in the 2024 analytical population",
         "n_tracts": a["n"], "n_policies": a["n_policies_h9"],
         "main_predictor": "poverty_pct",
         "contrast": "+10 pp poverty -> pp change in the share",
         "estimate": a["estimate"], "ci_low": a["ci_low"], "ci_high": a["ci_high"],
         "p_raw": a["p_raw"], "model_family": a["model_family"], "state_FE": True,
         "cluster": "county", "expected_direction": "negative",
         "observed_direction": "negative" if a["estimate"] < 0 else "positive",
         "reading": a["reading"], "verdict": VERDICT,
         "limitation": H9.H9_NULL_LIMITATION},
        {"crs_question": QUESTION_LABEL["strength"],
         "outcome": "crs_strength_mean",
         "exact_estimand": ("mean CRS rating STRENGTH (10 - class) among the tract's "
                            "class 1-9 policies; higher = stronger"),
         "sample": "H9a tracts with >=1 class 1-9 policy",
         "n_tracts": b["n"], "n_policies": b["n_policies_h9"],
         "main_predictor": "poverty_pct",
         "contrast": "+10 pp poverty -> CRS strength units",
         "estimate": b["estimate"], "ci_low": b["ci_low"], "ci_high": b["ci_high"],
         "p_raw": b["p_raw"], "model_family": b["model_family"], "state_FE": True,
         "cluster": "county", "expected_direction": "negative",
         "observed_direction": "negative" if b["estimate"] < 0 else "positive",
         "reading": b["reading"], "verdict": VERDICT,
         "limitation": H9.H9_MEASUREMENT_LIMITATION}])
    summ["reading_rule"] = READING_RULE
    summ["status"] = STATUS
    summ["retired_labels"] = RETIRED_LABELS
    summ["overarching_h9"] = H9.H9_OVERARCHING
    summ["h9c"] = "RETIRED by author decision"
    summ["weighting"] = "equal tract"
    summ["crs_source"] = "NFIP policy crsClassCode only — no external CRS data"
    summ["policy_snapshot"] = f"{YEAR}-12-31 (canonical sq2_core.in_force_sql)"
    summ["acs_vintage"] = f"ACS 5-year {YEAR}"
    summ["git_head"] = git.get("commit", "unknown")
    save(summ, DIR_PRIMARY, f"20_crs_summary_{YEAR}.csv")

    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME, script="11d_SQ3_crs_context.py",
        base_dir=BASE_DIR,
        input_paths=[i.path for i in inputs if os.path.exists(i.path)],
        outputs=written, runtime_seconds=time.time() - started, git=git,
        seed=None, stale_inputs=stale,
        extra={"role": "PART IV — CRS supporting institutional context",
               "declared_inputs": declared,
               "config": {"crs_field": H9.H9_FIELD,
                          "crs_field_definition": H9.H9_FIELD_DEFINITION,
                          "crs_field_source": H9.H9_FIELD_SOURCE,
                          "external_crs_source_used": False,
                          "h9c": "retired by author decision",
                          "retired_hypothesis_labels": RETIRED_LABELS,
                          "controls": "poverty_pct + log_owner_occ + flood_eal + State FE",
                          "weighting": "equal tract",
                          "cluster_primary": "county",
                          "alpha": ALPHA, "reading_rule": READING_RULE,
                          "status": STATUS, "verdict": VERDICT,
                          "retired_labels": RETIRED_LABELS,
                          "class_implied_discount_constructed": False,
                          "no_discount_pct_note": H9.H9_NO_DISCOUNT_PCT_NOTE}})
    rel = core_io.write_manifest(os.path.join(RUN_ROOT, OUT_MANIFEST), manifest,
                                 BASE_DIR)
    print(f"\n  provenance manifest: {rel}")
    print(f"  {len(written)} tables written.")
    print("\nScript finished.")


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
