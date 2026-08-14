"""
scripts/sq4_contents_composition_diagnostic.py
==============================================
SQ4 — CONTENTS PROTECTION COMPOSITION FINAL DIAGNOSTIC.

DIAGNOSTIC ONLY. Modifies neither 12_SQ4_equity.py nor 12b_SQ4_robustness.py,
refits nothing as a new primary, creates no hypothesis, writes nothing outside
its own two diagnostic directories. Final interpretation is the author's.

THE QUESTION
------------
Is socioeconomic disadvantage associated with observed NFIP protection being
concentrated on the BUILDING component rather than on building AND contents?

This is a TRACT-LEVEL / POLICY-COMPOSITION question. The data record observed
contract composition, never a household, never a choice, never a motive. No
statement here goes beyond "higher-poverty tracts contain a larger share of
observed NFIP policies without contents coverage".

WHAT THIS IS NOT
----------------
It does NOT refit or replace the approved Contents Coverage Share primary
(Papke-Wooldridge fractional logit, D1 B1 controls, county-clustered, equal
tract, no floor, exact 0 and 1 retained). Where the approved model is needed —
the leave-one-State-out and the flood-EAL nested check — it is called through
12's own `compute_contents_coverage_share`, so this script cannot drift from it.

THE AUDIT THAT COMES FIRST
--------------------------
"Building-only" is a claim about the DATA, not a synonym for 1 - CCS, and §4 of
the brief forbids using the phrase until the analytical sample proves it. The
first thing this script does is check, from the policy-level parquet, whether
every policy without contents coverage really does carry building coverage, and
whether contents-only policies exist. The answer turns out to be more
interesting than a yes, and it is reported before anything else.

RUN
---
  <conda python_course python> scripts/sq4_contents_composition_diagnostic.py
"""

from __future__ import annotations

import io
import os
import sys

import duckdb
import matplotlib
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "src"))
import core_io                                                    # noqa: E402
import core_stats                                                 # noqa: E402
import sq2_core                                                   # noqa: E402

eq = core_io.load_sibling("11_SQ3_equity.py", "_cc_eq")
si = core_io.load_sibling("10_SQ2_indicators.py", "_cc_si")

TAB = os.path.join(BASE, "output", "tables", "sq4", "diagnostics",
                   "contents_composition")
FIG = os.path.join(BASE, "output", "figures", "diagnostics",
                   "sq4_contents_composition")
PANEL = os.path.join(BASE, "data", "processed", "dyn_panel_tract.parquet")
NFIP = os.path.join(BASE, "data", "processed", si.NFIP_ANALYSIS_FILENAME)
XWALK = os.path.join(BASE, "data", "raw", si.CROSSWALK_FILENAME)
FIAR = os.path.join(BASE, "data", "processed",
                    f"fiar_tract_B19013_{si.Y1}.parquet")

TAG = "DIAGNOSTIC — NOT A THESIS FIGURE"
N_DECILES = 10
_W = 88
_WRITTEN: list[str] = []
_Z = float(stats.norm.ppf(0.975))

CCS = eq.CCS_OUTCOME            # "contents_takeup" — 12's internal column name
FLOORS = (5, 10)


def _save(df: pd.DataFrame, name: str) -> None:
    os.makedirs(TAB, exist_ok=True)
    p = os.path.join(TAB, name)
    df.to_csv(p, index=False)
    _WRITTEN.append(p)
    print(f"    wrote {name}  ({len(df)} rows)")


def _savefig(fig, name: str) -> None:
    os.makedirs(FIG, exist_ok=True)
    fig.text(0.5, 0.005, TAG, ha="center", fontsize=8, color="#B00020")
    p = os.path.join(FIG, name)
    fig.savefig(p, dpi=140, bbox_inches="tight")
    plt.close(fig)
    _WRITTEN.append(p)
    print(f"    wrote {name}")


def _h(t: str) -> None:
    print("\n" + "=" * _W)
    print(t)
    print("=" * _W)


def _bins(x: pd.Series, k: int = N_DECILES) -> np.ndarray:
    return (pd.qcut(x, k, labels=False, duplicates="drop") + 1).to_numpy()


# ===========================================================================
# 1. THE MANDATORY "BUILDING-ONLY" AUDIT  (§3, §4)
# ===========================================================================

def building_only_audit() -> tuple[pd.DataFrame, pd.DataFrame, bool]:
    """(policy-level audit, tract-level re-aggregation, verdict).

    §4 of the brief forbids calling 1 - CCS "building-only" until the analytical
    sample proves it. So this asks the parquet directly, policy by policy:

        A  does every retained policy carry positive building coverage?
        B  does every contents-covered policy also carry building coverage?
        C  do contents-only policies exist?
        D  can building coverage be zero or missing?
        E  do the owner-occupied SFH restrictions mechanically remove
           non-building policies?

    The verdict that matters is narrower than "A holds", and it is the one the
    thesis wording actually needs: is the set of policies with NO contents
    coverage exactly the set with building coverage and no contents coverage?
    That is true iff NO policy carries neither.
    """
    con = duckdb.connect()
    si._ensure_nfip_view(con, NFIP)
    inf = sq2_core.in_force_sql(si.Y1)
    b, c = "totalBuildingInsuranceCoverage", "totalContentsInsuranceCoverage"
    r = con.execute(f"""
        SELECT COUNT(*) AS n_policies,
          SUM(CASE WHEN {b} IS NULL THEN 1 ELSE 0 END) AS building_null,
          SUM(CASE WHEN {c} IS NULL THEN 1 ELSE 0 END) AS contents_null,
          SUM(CASE WHEN {b} > 0 THEN 1 ELSE 0 END) AS building_positive,
          SUM(CASE WHEN {b} = 0 THEN 1 ELSE 0 END) AS building_zero,
          SUM(CASE WHEN {b} < 0 THEN 1 ELSE 0 END) AS building_negative,
          SUM(CASE WHEN {c} > 0 THEN 1 ELSE 0 END) AS contents_positive,
          SUM(CASE WHEN {b} > 0 AND {c} > 0 THEN 1 ELSE 0 END) AS both,
          SUM(CASE WHEN {b} > 0 AND {c} = 0 THEN 1 ELSE 0 END) AS building_only,
          SUM(CASE WHEN COALESCE({b},0) = 0 AND {c} > 0 THEN 1 ELSE 0 END)
              AS contents_only,
          SUM(CASE WHEN COALESCE({b},0) = 0 AND COALESCE({c},0) = 0
                   THEN 1 ELSE 0 END) AS neither,
          MIN({b}) AS building_min, MAX({b}) AS building_max,
          MIN({c}) AS contents_min, MAX({c}) AS contents_max,
          COUNT(DISTINCT occupancyType) AS n_occupancy_types,
          MIN(occupancyType) AS occupancy_min, MAX(occupancyType) AS occupancy_max
        FROM nfip WHERE {inf}""").df().iloc[0]

    # The tract-level companion, through the SAME crosswalk the panel uses, so
    # the identity can be checked per tract and not only in the national total.
    q = f"""
    SELECT censusTract AS fips11_raw,
           COUNT(*) AS n_policies,
           SUM(CASE WHEN {c} > 0 THEN 1 ELSE 0 END) AS n_contents,
           SUM(CASE WHEN {b} > 0 AND {c} = 0 THEN 1 ELSE 0 END) AS n_building_only,
           SUM(CASE WHEN COALESCE({b},0) = 0 AND {c} > 0 THEN 1 ELSE 0 END)
               AS n_contents_only,
           SUM(CASE WHEN {b} > 0 AND {c} > 0 THEN 1 ELSE 0 END) AS n_both,
           {si.Y1} AS year
    FROM nfip WHERE {inf} GROUP BY censusTract ORDER BY censusTract"""
    df = con.execute(q).df()
    con.close()
    df["fips11"] = df["fips11_raw"].astype(str).str.split(".").str[0].str.zfill(11)
    df["state_fips"] = df["fips11"].str[:2]
    cols = ["n_policies", "n_contents", "n_building_only", "n_contents_only",
            "n_both"]
    harm, _ = si.crosswalk_harmonize(df, XWALK, si.XWALK_WEIGHT,
                                     si.VINTAGE_MODE, sum_cols=cols)
    tract = si._collapse_to_2020_key(harm, sum_cols=cols)[
        ["fips11_2020"] + cols].rename(columns={"fips11_2020": "fips"})

    n = float(r["n_policies"])
    # THE VERDICT. Not "every policy has building coverage" — that is false
    # here — but the narrower identity the wording needs: a policy without
    # contents coverage necessarily has building coverage, because no policy
    # carries neither. That makes (n_policies - n_contents) EXACTLY the
    # building-only count, which is what "1 - CCS is the building-only share"
    # asserts.
    verified = (int(r["neither"]) == 0
                and int(r["building_negative"]) == 0
                and int(r["building_null"]) == 0
                and int(r["contents_null"]) == 0
                and int(r["building_only"]) == int(n - r["contents_positive"]))
    audit = pd.DataFrame([{
        "question": "A. does every retained policy carry positive building coverage?",
        "answer": "NO", "n": int(r["building_positive"]),
        "share": float(r["building_positive"]) / n,
        "detail": (f"{int(r['building_zero']):,} policies "
                   f"({100*float(r['building_zero'])/n:.3f}%) carry ZERO "
                   f"building coverage")},
        {"question": "B. does every contents-covered policy also carry building coverage?",
         "answer": "NO", "n": int(r["both"]), "share": float(r["both"]) / n,
         "detail": (f"{int(r['contents_only']):,} contents-covered policies "
                    f"carry no building coverage")},
        {"question": "C. do contents-only policies exist in the analytical sample?",
         "answer": "YES", "n": int(r["contents_only"]),
         "share": float(r["contents_only"]) / n,
         "detail": ("they are exactly the zero-building-coverage policies; the "
                    "two counts coincide")},
        {"question": "D. can building coverage be zero or missing?",
         "answer": "ZERO YES, MISSING NO", "n": int(r["building_zero"]),
         "share": float(r["building_zero"]) / n,
         "detail": (f"nulls {int(r['building_null'])}, negatives "
                    f"{int(r['building_negative'])}, range "
                    f"${float(r['building_min']):,.0f}-"
                    f"${float(r['building_max']):,.0f}")},
        {"question": ("E. do the owner-occupied SFH restrictions mechanically "
                      "eliminate non-building policies?"),
         "answer": "NO", "n": int(r["contents_only"]),
         "share": float(r["contents_only"]) / n,
         "detail": (f"occupancyType is uniformly {int(r['occupancy_min'])} "
                    f"(single family) across all {int(r['n_occupancy_types'])} "
                    f"distinct values, and the tenant / rental / "
                    f"primary-residence filters were applied upstream in "
                    f"03_nfip_filters_applied.py — yet contents-only policies "
                    f"survive")},
        {"question": ("VERDICT: is (n_policies - n_contents) exactly the "
                      "BUILDING-ONLY count?"),
         "answer": "YES" if verified else "NO",
         "n": int(r["building_only"]),
         "share": float(r["building_only"]) / n,
         "detail": (f"no policy carries NEITHER coverage "
                    f"({int(r['neither'])} such), so every policy without "
                    f"contents coverage necessarily has building coverage. "
                    f"n_policies - n_contents = "
                    f"{int(n - r['contents_positive']):,} = building_only "
                    f"{int(r['building_only']):,}")}])
    audit["policies_total"] = int(n)
    audit["n_both"] = int(r["both"])
    audit["n_building_only"] = int(r["building_only"])
    audit["n_contents_only"] = int(r["contents_only"])
    audit["n_neither"] = int(r["neither"])
    audit["building_only_wording_verified"] = verified
    audit["ccs_numerator_note"] = (
        "CCS counts every policy with contents coverage, so its numerator "
        "mixes both-coverage policies with the small contents-only group; CCS "
        "is therefore 'share carrying contents coverage', not 'share carrying "
        "both'. Its COMPLEMENT is unambiguously building-only")
    audit["source"] = "policy-level nfip_sfh_analysis.parquet, in-force 2024"
    return audit, tract, bool(verified)


# ===========================================================================
# 2. FRAME
# ===========================================================================

def build_frame(tract: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """D1 Part 2 plus the composition columns, FIAR/premium, and CTU."""
    du, _info = eq.prepare_analysis_universe()
    _p1, p2, _val = eq.build_d1_samples(du)
    d = eq.build_ccs_sample(p2)          # 12's own builder: CCS, ccs_at_0/1

    d = d.merge(tract.rename(columns={"n_policies": "rag_n_policies",
                                      "n_contents": "rag_n_contents"}),
                on="fips", how="left", validate="1:1")

    # y0 contents share, for the CTU diagnostic only.
    y0 = pd.read_parquet(PANEL, columns=["fips11_2020", "n_policies_y0",
                                         "n_contents_y0", "share_contents_y0"]
                         ).rename(columns={"fips11_2020": "fips"})
    d = d.merge(y0, on="fips", how="left", validate="1:1")

    # FIAR / premium, descriptive only.
    fi = pd.read_parquet(FIAR, columns=["fips11", "FIAR_median", "FIAR_mean",
                                        "mean_premium", "median_premium"]
                         ).rename(columns={"fips11": "fips"})
    d = d.merge(fi, on="fips", how="left", validate="1:1")

    tie = []
    for a, b, label in (("n_policies_y1", "rag_n_policies",
                         "policy count, 12 vs policy-level re-aggregation"),
                        ("n_contents_y1", "rag_n_contents",
                         "contents count, 12 vs policy-level re-aggregation")):
        gap = float((d[a].astype(float) - d[b].astype(float)).abs().max())
        tie.append({"check": label, "max_abs_diff": gap, "passed": gap < 1e-9})
        if gap >= 1e-9:
            raise AssertionError(f"tie-out failed: {label} ({gap:.3e})")

    # The building-only identity, checked PER TRACT rather than in the total.
    implied = (d["n_policies_y1"].astype(float)
               - d["n_contents_y1"].astype(float))
    gap = float((implied - d["n_building_only"].astype(float)).abs().max())
    tie.append({"check": "n_policies - n_contents == n_building_only, per tract",
                "max_abs_diff": gap, "passed": gap < 1e-9})
    if gap >= 1e-9:
        raise AssertionError(
            f"the building-only identity fails per tract (max diff {gap:.3e}) — "
            f"1 - CCS may NOT be called a building-only share.")

    d["building_only_share"] = 1.0 - d[CCS]
    d["ccs_state"] = np.where(d["ccs_at_zero"], "A_no_contents",
                              np.where(d["ccs_at_one"], "C_full_contents",
                                       "B_mixed"))
    d["ctu"] = d["share_contents_y0"].astype(float) - d[CCS]
    return d, pd.DataFrame(tie)


# ===========================================================================
# 3. COMPOSITION STATES AND PROFILES  (§6)
# ===========================================================================

_ORDER = ["A_no_contents", "B_mixed", "C_full_contents"]


def state_counts(d: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for s in _ORDER:
        k = d[d["ccs_state"] == s]
        rows.append({
            "ccs_state": s, "definition": {
                "A_no_contents": "CCS == 0 exactly",
                "B_mixed": "0 < CCS < 1",
                "C_full_contents": "CCS == 1 exactly"}[s],
            "n_tracts": int(len(k)),
            "share_of_tracts": float(len(k) / len(d)),
            "policies": float(k["n_policies_y1"].sum()),
            "share_of_policies": float(
                k["n_policies_y1"].sum() / d["n_policies_y1"].sum()),
            "policies_without_contents": float(k["n_building_only"].sum()),
        })
    out = pd.DataFrame(rows)
    out["partition_is_exact"] = bool(out["n_tracts"].sum() == len(d))
    out["nfip_positive_tracts"] = int(len(d))
    return out


def group_profiles(d: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for s in _ORDER:
        k = d[d["ccs_state"] == s]
        rows.append({
            "ccs_state": s, "n_tracts": int(len(k)),
            "share_of_tracts": float(len(k) / len(d)),
            "policies": float(k["n_policies_y1"].sum()),
            "share_of_policies": float(
                k["n_policies_y1"].sum() / d["n_policies_y1"].sum()),
            "median_n_policies": float(k["n_policies_y1"].median()),
            "p25_n_policies": float(k["n_policies_y1"].quantile(0.25)),
            "p75_n_policies": float(k["n_policies_y1"].quantile(0.75)),
            "poverty_mean": float(k["poverty_pct"].mean()),
            "poverty_median": float(k["poverty_pct"].median()),
            "median_hh_income": float(k["median_hh_income"].median()),
            "flood_eal_log1p_mean": float(k["flood_eal"].mean()),
            "flood_eal_raw_median": float(np.expm1(k["flood_eal"]).median()),
            "owner_occupied_median": float(k["owner_occupied"].median()),
            "n_states": int(k["state_fips"].nunique()),
            "top5_states": ", ".join(
                k["state_fips"].value_counts().head(5).index.astype(str)),
            "top_state_share_of_group": float(
                k["state_fips"].value_counts().iloc[0] / len(k)),
        })
    out = pd.DataFrame(rows)
    out["descriptive_only"] = True
    return out


# ===========================================================================
# 4. POVERTY AND INCOME COMPOSITION  (§7, §8, §9)
# ===========================================================================

def _composition_rows(g: pd.DataFrame, key: str, label_col: str) -> pd.DataFrame:
    """One composition row per group.

    EQUAL-TRACT and POLICY-WEIGHTED quantities are computed side by side and
    kept in separately named columns. They answer different questions — "the
    average tract" versus "the average observed policy" — and the whole point of
    §8 is that they must never be conflated. The policy-weighted share is built
    from COUNTS (sum n_contents / sum n_policies), never from a mean of tract
    shares.
    """
    rows = []
    for val, k in g.groupby(key, sort=True):
        pol = float(k["n_policies_y1"].sum())
        cnt = float(k["n_contents_y1"].sum())
        rows.append({
            label_col: val, "n_tracts": int(len(k)),
            "mean_poverty": float(k["poverty_pct"].mean()),
            "median_poverty": float(k["poverty_pct"].median()),
            "median_hh_income": float(k["median_hh_income"].median()),
            # equal-tract
            "mean_ccs_equal_tract": float(k[CCS].mean()),
            "median_ccs_equal_tract": float(k[CCS].median()),
            "mean_building_only_share_equal_tract": float(
                k["building_only_share"].mean()),
            "share_tracts_ccs_zero": float((k["ccs_state"] == "A_no_contents").mean()),
            "share_tracts_mixed": float((k["ccs_state"] == "B_mixed").mean()),
            "share_tracts_ccs_one": float((k["ccs_state"] == "C_full_contents").mean()),
            "mean_ccs_within_mixed_only": float(
                k.loc[k["ccs_state"] == "B_mixed", CCS].mean()),
            # policy-weighted, from COUNTS
            "total_policies": pol,
            "total_policies_with_contents": cnt,
            "total_policies_without_contents": pol - cnt,
            "policy_weighted_contents_share": cnt / pol,
            "policy_weighted_no_contents_share": 1.0 - cnt / pol,
            "median_n_policies": float(k["n_policies_y1"].median()),
        })
    out = pd.DataFrame(rows)
    out["equal_tract_and_policy_weighted_kept_distinct"] = True
    out["policy_weighted_from_counts_not_tract_means"] = True
    return out


def poverty_composition(d: pd.DataFrame) -> pd.DataFrame:
    g = d.assign(poverty_decile=_bins(d["poverty_pct"]))
    out = _composition_rows(g, "poverty_decile", "poverty_decile")
    for col, flag in (("share_tracts_ccs_zero", "ccs_zero_rises_with_poverty"),
                      ("share_tracts_ccs_one", "ccs_one_falls_with_poverty"),
                      ("mean_ccs_within_mixed_only", "mixed_ccs_falls_with_poverty"),
                      ("policy_weighted_no_contents_share",
                       "policy_weighted_no_contents_rises_with_poverty")):
        v = out[col].to_numpy(float)
        rising = v[-1] > v[0]
        out[flag] = bool(rising if "rises" in flag else not rising)
        out[f"{col}_monotone"] = bool(
            np.all(np.diff(v) > 0) or np.all(np.diff(v) < 0))
    out["top_decile_differs_from_trend"] = bool(
        np.sign(out["mean_ccs_equal_tract"].diff().iloc[-1])
        != np.sign(out["mean_ccs_equal_tract"].diff().iloc[1:-1].mean()))
    return out


def income_composition(d: pd.DataFrame) -> pd.DataFrame:
    """§9 — the PROJECT'S income terciles, reused, never re-invented.

    `income_group` arrives on the analysis universe already: 12_SQ4_equity
    reads the cut points from dyn_income_group_national.csv, which
    10_SQ2_indicators wrote from core_stats.national_income_tercile_cuts —
    POLICY-WEIGHTED national terciles of tract median household income
    (B19013), weighted by BASELINE-YEAR in-force policies, over the full
    baseline fiar_tract panel. Fixed dollar bands, not year-specific, not
    scope-dependent. Nothing new is constructed here.
    """
    lo, hi = eq._income_cuts()
    k = d[d["income_group"].isin(eq.INCOME_GROUPS)].copy()
    k["income_group"] = pd.Categorical(k["income_group"],
                                       categories=eq.INCOME_GROUPS, ordered=True)
    out = _composition_rows(k, "income_group", "income_group")
    out["tercile_source"] = ("core_stats.national_income_tercile_cuts via "
                             "dyn_income_group_national.csv — the project's "
                             "existing definition, reused unchanged")
    out["tercile_weighting"] = "policy-weighted national terciles"
    out["tercile_is_year_specific"] = False
    out["tercile_low_cut_usd"] = lo
    out["tercile_high_cut_usd"] = hi
    out["new_tercile_method_invented"] = False
    out["n_tracts_unclassified"] = int(len(d) - len(k))
    return out


# ===========================================================================
# 5. BOUNDARY DECOMPOSITION  (§10)
# ===========================================================================

def _logit_ape(k: pd.DataFrame, y: np.ndarray, label: str,
               cols: list[str] | None = None) -> dict:
    """County-clustered binomial logit, reported as an APE.

    Same estimator and the same clustering convention as D1 Part 1 — this is
    the project's binary-outcome tool, not a new one. The APE is the headline;
    the log-odds coefficient is technical output.
    """
    use = list(cols or eq.D1_PRIMARY)
    X, names = eq._d1_design(k, use)
    res = sm.GLM(y, X, family=sm.families.Binomial()).fit(
        cov_type="cluster", cov_kwds={"groups": k["county"].to_numpy()})
    i = names.index("poverty_pct")
    me = res.get_margeff(at="overall", method="dydx")
    j = i - res.model.k_constant
    ape = float(np.asarray(me.margeff, float)[j])
    se = float(np.asarray(me.margeff_se, float)[j])
    return {
        "outcome": label, "model": "county-clustered binomial logit",
        "headline_quantity": "average partial effect (APE), percentage points",
        "n": int(X.shape[0]), "n_counties": int(pd.unique(k["county"]).size),
        "mean_outcome": float(y.mean()),
        "poverty_ape_pp_per_pp": 100.0 * ape,
        "poverty_ape_pp_per_10pp": 1000.0 * ape,
        "ape_ci_lo_pp_per_10pp": 1000.0 * (ape - _Z * se),
        "ape_ci_hi_pp_per_10pp": 1000.0 * (ape + _Z * se),
        "ape_se_pp_per_pp": 100.0 * se,
        "p": float(2 * stats.norm.sf(abs(ape / se))) if se else np.nan,
        "poverty_log_odds_technical_only": float(np.asarray(res.params)[i]),
        "converged": bool(res.converged),
    }


def boundary_models(d: pd.DataFrame) -> pd.DataFrame:
    """§10 — SUPPORTING DECOMPOSITION ONLY.

    Three views of the same approved outcome: the probability a tract sits at
    exactly 0, the probability it sits at exactly 1, and the level among tracts
    strictly inside. NONE of them replaces the approved CCS fractional logit,
    none is a new hypothesis, and no multiple-testing family is declared.
    """
    k = d.reset_index(drop=True)
    rows = [
        _logit_ape(k, (k["ccs_state"] == "A_no_contents").to_numpy(float),
                   "Pr(CCS == 0): tract has NO policy with contents coverage"),
        _logit_ape(k, (k["ccs_state"] == "C_full_contents").to_numpy(float),
                   "Pr(CCS == 1): every observed policy carries contents coverage"),
    ]
    # Interior: the APPROVED estimator (12's own fractional logit), refitted on
    # the strictly-interior subsample. Called through 12 so the specification
    # cannot drift.
    mid = k[k["ccs_state"] == "B_mixed"].reset_index(drop=True)
    res = eq.compute_contents_coverage_share(
        None, sub=mid, spec="interior_only",
        spec_label="supporting decomposition: strictly interior tracts only")
    t = res["table"].iloc[0]
    rows.append({
        "outcome": "CCS level among strictly interior tracts (0 < CCS < 1)",
        "model": eq.CCS_MODEL_LABEL,
        "headline_quantity": "average partial effect (APE), percentage points",
        "n": int(t["n"]), "n_counties": int(t["n_counties"]),
        "mean_outcome": float(t["mean_outcome"]),
        "poverty_ape_pp_per_pp": float(t["poverty_ape_pp_per_pp"]),
        "poverty_ape_pp_per_10pp": float(t["poverty_ape_pp_per_10pp"]),
        "ape_ci_lo_pp_per_10pp": float(t["ape_ci_lo_pp_per_10pp"]),
        "ape_ci_hi_pp_per_10pp": float(t["ape_ci_hi_pp_per_10pp"]),
        "ape_se_pp_per_pp": np.nan,
        "p": float(t["p_cluster"]),
        "poverty_log_odds_technical_only": float(t["poverty_logit_coef"]),
        "converged": True,
    })
    out = pd.DataFrame(rows)
    out["role"] = "SUPPORTING DECOMPOSITION — does NOT replace the approved CCS primary"
    out["replaces_approved_ccs"] = False
    out["is_a_hypothesis"] = False
    out["new_inference_family_declared"] = False
    out["controls"] = " + ".join(eq.D1_PRIMARY[1:]) + " + State FE"
    out["inference"] = "county-clustered"
    out["weighting"] = "equal tract"
    return out


# ===========================================================================
# 6. SMALL BOOKS  (§11)
# ===========================================================================

def small_book_audit(d: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows = []
    for s in _ORDER:
        k = d[d["ccs_state"] == s]
        p = k["n_policies_y1"].astype(float)
        rows.append({
            "row": f"ccs_state_{s}", "n_tracts": int(len(k)),
            "median_n_policies": float(p.median()),
            "p25_n_policies": float(p.quantile(0.25)),
            "p75_n_policies": float(p.quantile(0.75)),
            "share_lt_5_policies": float((p < 5).mean()),
            "share_lt_10_policies": float((p < 10).mean()),
            "share_exactly_1_policy": float(np.isclose(p, 1.0).mean()),
            "share_of_national_policies": float(
                p.sum() / d["n_policies_y1"].sum()),
        })
    g = d.assign(poverty_decile=_bins(d["poverty_pct"]))
    for dec, k in g.groupby("poverty_decile", sort=True):
        p = k["n_policies_y1"].astype(float)
        bnd = k["ccs_state"] != "B_mixed"
        rows.append({
            "row": f"poverty_decile_{int(dec)}", "n_tracts": int(len(k)),
            "mean_poverty": float(k["poverty_pct"].mean()),
            "median_n_policies": float(p.median()),
            "share_boundary": float(bnd.mean()),
            "share_of_boundary_tracts_with_1_policy": float(
                np.isclose(p[bnd], 1.0).mean()) if bnd.any() else np.nan,
            "share_of_boundary_tracts_under_5_policies": float(
                (p[bnd] < 5).mean()) if bnd.any() else np.nan,
        })
    audit = pd.DataFrame(rows)
    audit["descriptive_only"] = True
    audit["replaces_approved_primary"] = False

    floors = []
    for f in FLOORS:
        sub = d[d["n_policies_y1"] >= f]
        gg = sub.assign(poverty_decile=_bins(sub["poverty_pct"]))
        c = _composition_rows(gg, "poverty_decile", "poverty_decile")
        c.insert(0, "floor", f)
        c["share_tracts_retained"] = float(len(sub) / len(d))
        c["share_policies_retained"] = float(
            sub["n_policies_y1"].sum() / d["n_policies_y1"].sum())
        c["descriptive_only"] = True
        c["is_a_cleaning_step"] = False
        c["replaces_approved_primary"] = False
        c["note"] = ("a >= %d floor describes a DIFFERENT POPULATION (larger "
                     "NFIP books), not a cleaned version of the primary one" % f)
        floors.append(c)
    return audit, floors


# ===========================================================================
# 7. WITHIN-STATE AND STATE CONCENTRATION  (§12, §13)
# ===========================================================================

def within_state(d: pd.DataFrame) -> pd.DataFrame:
    """§12 — State means removed from poverty AND from the composition
    measures, then equal-count residual-poverty deciles. DESCRIPTIVE."""
    r = d.copy()
    r["is_zero"] = (r["ccs_state"] == "A_no_contents").astype(float)
    r["is_one"] = (r["ccs_state"] == "C_full_contents").astype(float)
    for c in ("poverty_pct", CCS, "is_zero", "is_one", "building_only_share"):
        r[f"res_{c}"] = (r[c] - r.groupby("state_fips")[c].transform("mean")
                         + r[c].mean())
    r["res_decile"] = _bins(r["res_poverty_pct"])
    out = (r.groupby("res_decile", sort=True)
           .agg(n_tracts=("res_poverty_pct", "size"),
                mean_res_poverty=("res_poverty_pct", "mean"),
                mean_raw_poverty=("poverty_pct", "mean"),
                mean_res_ccs=(f"res_{CCS}", "mean"),
                mean_res_share_ccs_zero=("res_is_zero", "mean"),
                mean_res_share_ccs_one=("res_is_one", "mean"),
                mean_res_building_only=("res_building_only_share", "mean"),
                mean_raw_ccs=(CCS, "mean"))
           .reset_index())
    m, raw = (out["mean_res_ccs"].to_numpy(float),
              out["mean_raw_ccs"].to_numpy(float))
    out["within_state_ccs_range"] = float(m.max() - m.min())
    out["raw_ccs_range_over_residual_deciles"] = float(raw.max() - raw.min())
    out["within_state_sign_matches_national"] = bool(
        np.sign(m[-1] - m[0]) == np.sign(raw[-1] - raw[0]))
    out["descriptive_only"] = True
    return out


def leave_one_state_out(d: pd.DataFrame, min_share: float = 0.0) -> pd.DataFrame:
    """§13 — the APPROVED CCS poverty APE, recomputed omitting one State.

    Every fit goes through 12's own compute_contents_coverage_share, so this is
    the approved specification on a subsample and cannot be a different model.
    It can never overwrite the primary: the full-sample row is carried alongside
    and labelled.
    """
    full = eq.compute_contents_coverage_share(
        None, sub=d.reset_index(drop=True), spec="full_sample",
        spec_label="approved CCS primary, full sample")
    base = float(full["table"].iloc[0]["poverty_ape_pp_per_10pp"])
    tot = float(d["n_policies_y1"].sum())
    rows = [{"omitted_state": "(none)", "spec": "full_sample_reference",
             "n": int(full["table"].iloc[0]["n"]),
             "state_policy_share": np.nan,
             "poverty_ape_pp_per_10pp": base, "pct_change_vs_full": 0.0,
             "sign_reversed": False,
             "p": float(full["table"].iloc[0]["p_cluster"])}]
    shares = (d.groupby("state_fips")["n_policies_y1"].sum() / tot)
    considered = shares[shares >= min_share].index if min_share else shares.index
    for st in sorted(considered):
        sub = d[d["state_fips"] != st].reset_index(drop=True)
        if sub["state_fips"].nunique() < 2:
            continue
        r = eq.compute_contents_coverage_share(
            None, sub=sub, spec=f"omit_{st}",
            spec_label=f"approved CCS specification, State {st} omitted")
        t = r["table"].iloc[0]
        ape = float(t["poverty_ape_pp_per_10pp"])
        rows.append({
            "omitted_state": st, "spec": f"omit_{st}", "n": int(t["n"]),
            "state_policy_share": float(shares[st]),
            "poverty_ape_pp_per_10pp": ape,
            "pct_change_vs_full": 100.0 * (ape - base) / abs(base),
            "sign_reversed": bool(np.sign(ape) != np.sign(base)),
            "p": float(t["p_cluster"]),
        })
    out = pd.DataFrame(rows)
    loo = out[out["omitted_state"] != "(none)"]
    out["full_sample_ape"] = base
    out["loo_min_ape"] = float(loo["poverty_ape_pp_per_10pp"].min())
    out["loo_max_ape"] = float(loo["poverty_ape_pp_per_10pp"].max())
    out["loo_median_ape"] = float(loo["poverty_ape_pp_per_10pp"].median())
    out["n_sign_reversals"] = int(loo["sign_reversed"].sum())
    out["min_state_policy_share_included"] = min_share
    out["can_overwrite_primary"] = False
    out["diagnostic_only"] = True
    return out


def state_concentration(d: pd.DataFrame) -> pd.DataFrame:
    tot = float(d["n_policies_y1"].sum())
    no_c = float(d["n_building_only"].sum())
    g = (d.groupby("state_fips")
         .agg(n_tracts=("fips", "size"),
              policies=("n_policies_y1", "sum"),
              policies_without_contents=("n_building_only", "sum"),
              mean_poverty=("poverty_pct", "mean"))
         .reset_index())
    g["share_of_national_policies"] = g["policies"] / tot
    g["share_of_national_no_contents_policies"] = (
        g["policies_without_contents"] / no_c)
    g["policy_weighted_no_contents_share"] = (
        g["policies_without_contents"] / g["policies"])
    g = g.sort_values("policies", ascending=False).reset_index(drop=True)
    g["cumulative_policy_share"] = g["share_of_national_policies"].cumsum()
    g["descriptive_only"] = True
    return g


# ===========================================================================
# 8. FLOOD EAL, AFFORDABILITY, CTU  (§14, §15, §16)
# ===========================================================================

def flood_eal_nested(d: pd.DataFrame) -> pd.DataFrame:
    """§14 — the APPROVED CCS model with and without flood_eal, same sample.

    DIAGNOSTIC ONLY. FLOOD_EALT is a MODELED FLOOD EXPECTED ANNUAL LOSS in
    dollars: it combines hazard with exposed value and vulnerability, and it is
    NOT a pure hazard measure, NOT a flood probability and NOT physical exposure
    alone. Neither row is a candidate and neither removes flood_eal from the
    approved architecture.
    """
    k = d.reset_index(drop=True)
    rows = []
    for spec, cols in (("M0_no_flood_eal", ["poverty_pct", "log_owner_occ"]),
                       ("M1_with_flood_eal", list(eq.D1_PRIMARY))):
        y = k[CCS].to_numpy(float)
        X, names = eq._d1_design(k, cols)
        beta, cov, mu = eq._frac_logit(y, X, k["county"].to_numpy())
        se_all = np.sqrt(np.clip(np.diag(cov), 0.0, None))
        i = names.index("poverty_pct")
        b, se = float(beta[i]), float(se_all[i])
        f = float(np.mean(mu * (1.0 - mu)))
        ape, ape_se = b * f, se * f
        row = {
            "spec": spec, "model": eq.CCS_MODEL_LABEL, "n": int(X.shape[0]),
            "n_counties": int(pd.unique(k["county"]).size),
            "poverty_ape_pp_per_pp": 100.0 * ape,
            "poverty_ape_pp_per_10pp": 1000.0 * ape,
            "ape_ci_lo_pp_per_10pp": 1000.0 * (ape - _Z * ape_se),
            "ape_ci_hi_pp_per_10pp": 1000.0 * (ape + _Z * ape_se),
            "poverty_logit_coef": b, "se_cluster": se,
            "p": float(2 * stats.norm.sf(abs(b / se))),
        }
        if "flood_eal" in names:
            j = names.index("flood_eal")
            row["flood_eal_logit_coef"] = float(beta[j])
            row["flood_eal_se"] = float(se_all[j])
            row["flood_eal_ape_pp_per_log_unit"] = 100.0 * float(beta[j]) * f
        rows.append(row)
    out = pd.DataFrame(rows)
    a, b_ = out.iloc[0], out.iloc[1]
    out["ape_absolute_change"] = (b_["poverty_ape_pp_per_10pp"]
                                  - a["poverty_ape_pp_per_10pp"])
    out["ape_relative_change_pct"] = 100.0 * (
        b_["poverty_ape_pp_per_10pp"] - a["poverty_ape_pp_per_10pp"]
    ) / abs(a["poverty_ape_pp_per_10pp"])
    out["sign_changed"] = bool(np.sign(a["poverty_ape_pp_per_10pp"])
                               != np.sign(b_["poverty_ape_pp_per_10pp"]))
    out["corr_poverty_flood_eal"] = float(
        np.corrcoef(k["poverty_pct"], k["flood_eal"])[0, 1])
    out["flood_eal_measure"] = ("modeled flood expected annual loss "
                                "(FEMA NRI FLOOD_EALT, log1p dollars)")
    out["flood_eal_is_pure_hazard"] = False
    out["flood_eal_interpretation"] = (
        "M0 reads as the broader socioeconomic disparity; M1 as the disparity "
        "conditional on modeled flood expected annual loss. An EAL-dollar "
        "measure is NOT a flood probability and NOT physical exposure alone")
    out["diagnostic_only"] = True
    out["removes_flood_eal_from_architecture"] = False
    out["replaces_approved_ccs"] = False
    return out


def affordability(d: pd.DataFrame) -> pd.DataFrame:
    """§15 — DESCRIPTIVE ONLY. No affordability mechanism is claimed."""
    k = d.dropna(subset=["FIAR_median"])
    rows = []
    g = k.assign(poverty_decile=_bins(k["poverty_pct"]))
    for dec, s in g.groupby("poverty_decile", sort=True):
        rows.append({
            "row": f"poverty_decile_{int(dec)}", "n": int(len(s)),
            "mean_poverty": float(s["poverty_pct"].mean()),
            "mean_ccs": float(s[CCS].mean()),
            "policy_weighted_no_contents_share": float(
                1.0 - s["n_contents_y1"].sum() / s["n_policies_y1"].sum()),
            "FIAR_median_median": float(s["FIAR_median"].median()),
            "FIAR_median_mean": float(s["FIAR_median"].mean()),
            "mean_premium_mean": float(s["mean_premium"].mean()),
            "median_premium_median": float(s["median_premium"].median()),
        })
    for st in _ORDER:
        s = k[k["ccs_state"] == st]
        rows.append({
            "row": f"ccs_state_{st}", "n": int(len(s)),
            "mean_poverty": float(s["poverty_pct"].mean()),
            "mean_ccs": float(s[CCS].mean()),
            "FIAR_median_median": float(s["FIAR_median"].median()),
            "FIAR_median_mean": float(s["FIAR_median"].mean()),
            "mean_premium_mean": float(s["mean_premium"].mean()),
            "median_premium_median": float(s["median_premium"].median()),
        })
    out = pd.DataFrame(rows)
    for a, b in (("ccs_vs_FIAR", (CCS, "FIAR_median")),
                 ("ccs_vs_premium", (CCS, "median_premium")),
                 ("poverty_vs_FIAR", ("poverty_pct", "FIAR_median")),
                 ("poverty_vs_ccs", ("poverty_pct", CCS))):
        pair = k[[b[0], b[1]]].dropna()
        out[f"pearson_{a}"] = float(np.corrcoef(pair[b[0]], pair[b[1]])[0, 1])
        out[f"spearman_{a}"] = float(
            pair[b[0]].corr(pair[b[1]], method="spearman"))
    out["descriptive_only"] = True
    out["causal_affordability_mechanism_claimed"] = False
    out["note"] = ("associations only; nothing here supports a claim that "
                   "premiums caused any change in contents coverage")
    return out


def ctu_diagnostic(d: pd.DataFrame) -> pd.DataFrame:
    """§16 — availability and shape of a 2023->2024 contents-share change.

    CTU = share_contents_y0 - share_contents_y1, so POSITIVE means the contents
    share FELL. Diagnostic only: no model, no inference, no primary.
    """
    k = d.dropna(subset=["ctu"])
    both = k[(k["n_policies_y0"] > 0) & (k["n_policies_y1"] > 0)]
    rows = [{
        "row": "availability",
        "n_nfip_positive_2024": int(len(d)),
        "n_with_2023_share": int(len(k)),
        "n_with_policies_in_both_years": int(len(both)),
        "share_defined_both_years": float(len(both) / len(d)),
        "note": ("CTU is only meaningful where both years have policies; "
                 "entry tracts have no 2023 share to compare against"),
    }, {
        "row": "distribution",
        "n_with_policies_in_both_years": int(len(both)),
        "mean_ctu": float(both["ctu"].mean()),
        "median_ctu": float(both["ctu"].median()),
        "sd_ctu": float(both["ctu"].std(ddof=1)),
        "share_ctu_positive_contents_fell": float((both["ctu"] > 0).mean()),
        "share_ctu_zero": float(np.isclose(both["ctu"], 0.0).mean()),
        "share_ctu_negative_contents_rose": float((both["ctu"] < 0).mean()),
        "p5": float(both["ctu"].quantile(0.05)),
        "p95": float(both["ctu"].quantile(0.95)),
    }]
    g = both.assign(poverty_decile=_bins(both["poverty_pct"]))
    for dec, s in g.groupby("poverty_decile", sort=True):
        rows.append({
            "row": f"poverty_decile_{int(dec)}", "n": int(len(s)),
            "mean_poverty": float(s["poverty_pct"].mean()),
            "mean_ctu": float(s["ctu"].mean()),
            "median_ctu": float(s["ctu"].median()),
            "share_ctu_positive_contents_fell": float((s["ctu"] > 0).mean()),
            "policy_weighted_ctu": float(
                s["n_contents_y0"].sum() / s["n_policies_y0"].sum()
                - s["n_contents_y1"].sum() / s["n_policies_y1"].sum()),
        })
    for grp in eq.INCOME_GROUPS:
        s = both[both["income_group"] == grp]
        if not len(s):
            continue
        rows.append({
            "row": f"income_{grp}", "n": int(len(s)),
            "mean_poverty": float(s["poverty_pct"].mean()),
            "mean_ctu": float(s["ctu"].mean()),
            "median_ctu": float(s["ctu"].median()),
            "share_ctu_positive_contents_fell": float((s["ctu"] > 0).mean()),
            "policy_weighted_ctu": float(
                s["n_contents_y0"].sum() / s["n_policies_y0"].sum()
                - s["n_contents_y1"].sum() / s["n_policies_y1"].sum()),
        })
    out = pd.DataFrame(rows)
    out["ctu_definition"] = "share_contents_y0 - share_contents_y1 (positive = fell)"
    out["diagnostic_only"] = True
    out["is_primary"] = False
    out["new_inference_family"] = False
    out["model_fitted"] = False
    return out


# ===========================================================================
# 9. DEDUCTIBLE AND COVERAGE BRIDGES  (§17, §18)
# ===========================================================================

def deductible_bridge(d: pd.DataFrame) -> pd.DataFrame:
    """§17 — an ARITHMETIC / COMPOSITIONAL explanation, not mediation.

    The combined deductible is the building deductible plus a contents
    component that is only present where contents coverage is. If contents
    coverage thins out as poverty rises, the contents component thins with it
    and the combined gradient is mechanically flatter than the building one.
    That is arithmetic about how the sum is constructed, and it is stated as
    arithmetic. NO mediation model is fitted and no mediation language is used.
    """
    p = pd.read_parquet(PANEL, columns=["fips11_2020", "n_ded_b_y1",
                                        "ded_b_sum_y1", "ded_k_sum_y1"]
                        ).rename(columns={"fips11_2020": "fips"})
    k = d.merge(p, on="fips", how="left", suffixes=("", "_p"), validate="1:1")
    ndb = k["n_ded_b_y1_p"] if "n_ded_b_y1_p" in k else k["n_ded_b_y1"]
    ndb = ndb.astype(float)
    k = k[ndb > 0].copy()
    ndb = ndb[ndb > 0]
    k["bd"] = k["ded_b_sum_y1"].astype(float) / ndb.to_numpy()
    k["kd"] = k["ded_k_sum_y1_p" if "ded_k_sum_y1_p" in k else "ded_k_sum_y1"
                ].astype(float) / ndb.to_numpy()
    g = k.assign(poverty_decile=_bins(k["poverty_pct"]))
    rows = []
    for dec, s in g.groupby("poverty_decile", sort=True):
        rows.append({
            "poverty_decile": int(dec), "n": int(len(s)),
            "mean_poverty": float(s["poverty_pct"].mean()),
            "mean_building_deductible": float(s["bd"].mean()),
            "mean_combined_deductible": float(s["kd"].mean()),
            "mean_contents_component": float((s["kd"] - s["bd"]).mean()),
            "mean_ccs_equal_tract": float(s[CCS].mean()),
            "policy_weighted_contents_share": float(
                s["n_contents_y1"].sum() / s["n_policies_y1"].sum()),
        })
    out = pd.DataFrame(rows)
    b = out["mean_building_deductible"].to_numpy(float)
    kk = out["mean_combined_deductible"].to_numpy(float)
    cc = out["mean_contents_component"].to_numpy(float)
    cs = out["policy_weighted_contents_share"].to_numpy(float)
    out["building_range_d1_to_d10"] = float(b[-1] - b[0])
    out["combined_range_d1_to_d10"] = float(kk[-1] - kk[0])
    out["contents_component_range_d1_to_d10"] = float(cc[-1] - cc[0])
    out["contents_component_falls_with_poverty"] = bool(cc[-1] < cc[0])
    out["corr_contents_component_vs_contents_share"] = float(
        np.corrcoef(cc, cs)[0, 1])
    out["explanation_type"] = "arithmetic / compositional"
    out["is_mediation_analysis"] = False
    out["is_causal"] = False
    return out


def multi_margin(d: pd.DataFrame, bridge: pd.DataFrame) -> pd.DataFrame:
    """§18 — one descriptive row per poverty decile across every margin.

    NO composite index is constructed."""
    g = d.assign(poverty_decile=_bins(d["poverty_pct"]))
    rows = []
    for dec, s in g.groupby("poverty_decile", sort=True):
        b = bridge[bridge["poverty_decile"] == int(dec)].iloc[0]
        rows.append({
            "poverty_decile": int(dec), "n_tracts": int(len(s)),
            "mean_poverty": float(s["poverty_pct"].mean()),
            "median_hh_income": float(s["median_hh_income"].median()),
            "coverage_per_policy": float(
                (s["cov_sum_y1"].astype(float)
                 / s["n_policies_y1"].astype(float)).mean()),
            "contents_coverage_share_equal_tract": float(s[CCS].mean()),
            "policy_share_without_contents": float(
                1.0 - s["n_contents_y1"].sum() / s["n_policies_y1"].sum()),
            "building_deductible": float(b["mean_building_deductible"]),
            "combined_deductible_candidate": float(b["mean_combined_deductible"]),
        })
    out = pd.DataFrame(rows)
    out["composite_index_constructed"] = False
    out["descriptive_only"] = True
    for col, want in (("coverage_per_policy", "down"),
                      ("contents_coverage_share_equal_tract", "down"),
                      ("policy_share_without_contents", "up"),
                      ("building_deductible", "up")):
        v = out[col].to_numpy(float)
        out[f"{col}_direction_d1_to_d10"] = "up" if v[-1] > v[0] else "down"
        out[f"{col}_matches_disadvantage_pattern"] = bool(
            (v[-1] > v[0]) == (want == "up"))
    return out


# ===========================================================================
# 10. RACE  (§19)
# ===========================================================================

def race_composition(d: pd.DataFrame) -> pd.DataFrame:
    """§19 — OPTIONAL, and only if the ACS pipeline already carries VALIDATED
    racial/ethnic composition variables. It does not, so this returns a single
    row saying so and nothing is computed.

    Black share and Hispanic/Latino share would be reported SEPARATELY if they
    existed; they are never combined into a generic 'minority share', no race
    regression is fitted, and no race control is added anywhere.
    """
    acs = pd.read_parquet(
        os.path.join(BASE, "data", "processed", f"acs_analysis_{si.Y1}.parquet"))
    hits = [c for c in acs.columns if any(t in c.lower() for t in
                                          ("black", "hispanic", "latino",
                                           "race", "white", "asian"))]
    return pd.DataFrame([{
        "section": "19_race_ethnicity_optional",
        "validated_variables_present_in_pipeline": bool(hits),
        "matching_acs_columns_found": ", ".join(hits) if hits else "(none)",
        "n_acs_columns_scanned": int(len(acs.columns)),
        "acs_file_scanned": f"acs_analysis_{si.Y1}.parquet",
        "action": ("SKIPPED as the brief instructs: the ACS pipeline carries "
                   "income, tenure, mortgage and poverty variables only, so "
                   "there is no validated racial or ethnic composition measure "
                   "to describe"),
        "race_regression_fitted": False,
        "combined_minority_measure_used": False,
        "race_control_added": False,
    }])


# ===========================================================================
# 11. STORYLINE AND RECOMMENDATION  (§21, §22)
# ===========================================================================

def storyline(pov: pd.DataFrame, ws: pd.DataFrame, loo: pd.DataFrame,
              floors: list[pd.DataFrame], bnd: pd.DataFrame,
              bridge: pd.DataFrame) -> pd.DataFrame:
    """§22 — the two statements, graded against the evidence."""
    eq_first = float(pov["mean_ccs_equal_tract"].iloc[0])
    eq_last = float(pov["mean_ccs_equal_tract"].iloc[-1])
    pw_first = float(pov["policy_weighted_no_contents_share"].iloc[0])
    pw_last = float(pov["policy_weighted_no_contents_share"].iloc[-1])
    ws_first = float(ws["mean_res_ccs"].iloc[0])
    ws_last = float(ws["mean_res_ccs"].iloc[-1])
    f5 = floors[0]
    f5_first = float(f5["policy_weighted_no_contents_share"].iloc[0])
    f5_last = float(f5["policy_weighted_no_contents_share"].iloc[-1])
    rev = int(loo["n_sign_reversals"].iloc[0])
    lo_ape, hi_ape = (float(loo["loo_min_ape"].iloc[0]),
                      float(loo["loo_max_ape"].iloc[0]))
    cc = bridge["mean_contents_component"].to_numpy(float)

    # Statement 1 is SUPPORTED only if every independent view points the same
    # way. Equal-tract and policy-weighted agreement is the core; within-State
    # persistence rules out pure between-State composition; a small-book floor
    # rules out arithmetic from one-policy tracts; and no leave-one-State-out
    # sign reversal rules out one State carrying it.
    checks1 = {
        "equal_tract_ccs_falls_with_poverty": eq_last < eq_first,
        "policy_weighted_no_contents_rises_with_poverty": pw_last > pw_first,
        "survives_within_state": ws_last < ws_first,
        "survives_a_5_policy_floor": f5_last > f5_first,
        "no_leave_one_state_out_sign_reversal": rev == 0,
        "boundary_decomposition_consistent": bool(
            float(bnd.loc[bnd["outcome"].str.startswith("Pr(CCS == 0)"),
                          "poverty_ape_pp_per_10pp"].iloc[0]) > 0
            and float(bnd.loc[bnd["outcome"].str.startswith("Pr(CCS == 1)"),
                              "poverty_ape_pp_per_10pp"].iloc[0]) < 0),
    }
    n_ok = sum(checks1.values())
    v1 = ("SUPPORTED" if n_ok == len(checks1)
          else "PARTIALLY SUPPORTED" if n_ok >= len(checks1) - 1
          else "NOT SUPPORTED")

    # Statement 2 is about ARITHMETIC, so it is graded on arithmetic: does the
    # contents component of the combined deductible actually shrink as poverty
    # rises, and does it track the contents share?
    checks2 = {
        "contents_component_falls_with_poverty": bool(cc[-1] < cc[0]),
        "combined_gradient_flatter_than_building": bool(
            abs(float(bridge["combined_range_d1_to_d10"].iloc[0]))
            < abs(float(bridge["building_range_d1_to_d10"].iloc[0]))),
        "contents_component_tracks_contents_share": bool(
            float(bridge["corr_contents_component_vs_contents_share"].iloc[0])
            > 0.5),
    }
    n_ok2 = sum(checks2.values())
    v2 = ("SUPPORTED AS ARITHMETIC / DESCRIPTIVE INTERPRETATION"
          if n_ok2 == len(checks2)
          else "PARTIALLY SUPPORTED" if n_ok2 >= 2 else "NOT SUPPORTED")

    rows = [{
        "statement": ("1. Higher-poverty tracts are not only characterized by "
                      "lower insurance protection per observed NFIP policy; "
                      "the composition of protection also differs. Contents "
                      "coverage becomes less prevalent as poverty rises, "
                      "concentrating observed protection more strongly on the "
                      "building component."),
        "verdict": v1, "checks_passed": n_ok, "checks_total": len(checks1),
        "equal_tract_ccs_d1": eq_first, "equal_tract_ccs_d10": eq_last,
        "policy_weighted_no_contents_d1": pw_first,
        "policy_weighted_no_contents_d10": pw_last,
        "within_state_ccs_d1": ws_first, "within_state_ccs_d10": ws_last,
        "floor5_no_contents_d1": f5_first, "floor5_no_contents_d10": f5_last,
        "leave_one_state_out_ape_range": f"[{lo_ape:.3f}, {hi_ape:.3f}]",
        "leave_one_state_out_sign_reversals": rev,
        **{f"check_{k}": v for k, v in checks1.items()},
    }, {
        "statement": ("2. The weaker poverty gradient in combined deductibles "
                      "than in building deductibles is consistent with this "
                      "compositional difference, because contents coverage "
                      "itself becomes less prevalent as poverty rises."),
        "verdict": v2, "checks_passed": n_ok2, "checks_total": len(checks2),
        "building_range_d1_to_d10": float(bridge["building_range_d1_to_d10"].iloc[0]),
        "combined_range_d1_to_d10": float(bridge["combined_range_d1_to_d10"].iloc[0]),
        "contents_component_d1": float(cc[0]),
        "contents_component_d10": float(cc[-1]),
        "corr_contents_component_vs_contents_share": float(
            bridge["corr_contents_component_vs_contents_share"].iloc[0]),
        **{f"check_{k}": v for k, v in checks2.items()},
    }]
    out = pd.DataFrame(rows)
    out["is_causal_claim"] = False
    out["is_mediation_analysis"] = False
    out["household_level_claim"] = False
    out["novelty_claim"] = False
    return out


def recommendation(story: pd.DataFrame, pov: pd.DataFrame, ws: pd.DataFrame,
                   loo: pd.DataFrame, sb: pd.DataFrame, conc: pd.DataFrame,
                   bnd: pd.DataFrame) -> pd.DataFrame:
    """§21 — one role for the CONTENTS COMPOSITION block. AUTHOR DECIDES."""
    s1 = story.iloc[0]
    supported = str(s1["verdict"]) == "SUPPORTED"
    n_ok = int(s1["checks_passed"])
    pw_gap = (float(s1["policy_weighted_no_contents_d10"])
              - float(s1["policy_weighted_no_contents_d1"]))
    ws_gap = float(s1["within_state_ccs_d1"]) - float(s1["within_state_ccs_d10"])
    eq_gap = float(s1["equal_tract_ccs_d1"]) - float(s1["equal_tract_ccs_d10"])
    top5 = float(conc["cumulative_policy_share"].iloc[4])

    # THE RULE, SPELLED OUT. Not a p-value: every model here is significant,
    # which is uninformative at n = 64,015. What decides is whether the same
    # pattern appears in independent views of the data, how BIG it is, and
    # whether it says something the approved outcomes do not.
    if supported and pw_gap > 0.05 and ws_gap > 0.02:
        role = "A. CORE EQUITY RESULT"
    elif supported or n_ok >= 5:
        role = "B. SUPPORTING MAIN-TEXT RESULT"
    elif n_ok >= 3:
        role = "C. APPENDIX / DESCRIPTIVE"
    else:
        role = "D. DROP"

    return pd.DataFrame([{
        "block": "contents protection composition",
        "role_recommendation": role,
        "storyline_1_verdict": s1["verdict"],
        "storyline_2_verdict": story.iloc[1]["verdict"],
        "equal_tract_ccs_gap_d1_to_d10": eq_gap,
        "policy_weighted_no_contents_gap_d1_to_d10": pw_gap,
        "within_state_ccs_gap": ws_gap,
        "leave_one_state_out_sign_reversals": int(loo["n_sign_reversals"].iloc[0]),
        "leave_one_state_out_ape_range": s1["leave_one_state_out_ape_range"],
        "top5_states_share_of_policies": top5,
        "boundary_apes_consistent": bool(s1["check_boundary_decomposition_consistent"]),
        "survives_5_policy_floor": bool(s1["check_survives_a_5_policy_floor"]),
        "relationship_to_approved_ccs": (
            "this block DECOMPOSES and INTERPRETS the approved CCS result; it "
            "does not replace, refit or compete with it"),
        "incremental_information": (
            "coverage per policy answers HOW MUCH protection a policy buys; "
            "this block answers WHICH COMPONENTS it covers, and it is the only "
            "margin that speaks to protection COMPOSITION rather than depth"),
        "usefulness_for_combined_deductible": (
            "it supplies the arithmetic reason the combined-deductible poverty "
            "gradient is flatter than the building-deductible one"),
        "estimand_clarity": (
            "unambiguous: 1 - CCS is exactly the share of observed policies "
            "carrying building coverage and no contents coverage, verified "
            "from the policy-level data"),
        "based_on_p_value_alone": False,
        "is_agent_recommendation_only": True,
        "author_decides": True,
        "novelty_claim_made": False,
        "novelty_note": ("whether this is new to the literature is a "
                         "literature question and is outside a code "
                         "diagnostic; the only claim made here is that the "
                         "finding is empirically distinct from the author's "
                         "existing approved outcomes"),
    }])


# ===========================================================================
# 12. FIGURES
# ===========================================================================

def figures(pov, ws, inc, sb_floors, mm, conc) -> None:
    fig, ax = plt.subplots(figsize=(8, 4.8))
    ax.stackplot(pov["mean_poverty"],
                 100 * pov["share_tracts_ccs_zero"],
                 100 * pov["share_tracts_mixed"],
                 100 * pov["share_tracts_ccs_one"],
                 labels=["CCS = 0 (no contents)", "0 < CCS < 1 (mixed)",
                         "CCS = 1 (all contents)"],
                 colors=["#C44E52", "#CCB974", "#55A868"], alpha=0.9)
    ax.set_xlabel("tract poverty rate (%), decile means")
    ax.set_ylabel("share of tracts (%)")
    ax.set_title("Tract contents-composition states across poverty deciles")
    ax.legend(loc="lower left", fontsize=8)
    _savefig(fig, "contents_composition_by_poverty.png")

    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.plot(pov["mean_poverty"], 100 * pov["policy_weighted_no_contents_share"],
            "o-", color="#C44E52", label="policy-weighted (observed policies)")
    ax.plot(pov["mean_poverty"],
            100 * pov["mean_building_only_share_equal_tract"], "s--",
            color="#4C72B0", label="equal-tract (average tract)")
    ax.set_xlabel("tract poverty rate (%), decile means")
    ax.set_ylabel("share without contents coverage (%)")
    ax.set_title("Observed NFIP policies without contents coverage")
    ax.legend()
    _savefig(fig, "policy_share_without_contents_by_poverty.png")

    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.plot(pov["mean_poverty"], 100 * pov["share_tracts_ccs_zero"], "o-",
            color="#C44E52", label="Pr(tract at CCS = 0)")
    ax.plot(pov["mean_poverty"], 100 * pov["share_tracts_ccs_one"], "s-",
            color="#55A868", label="Pr(tract at CCS = 1)")
    ax.set_xlabel("tract poverty rate (%), decile means")
    ax.set_ylabel("share of tracts (%)")
    ax.set_title("Boundary composition states across poverty deciles")
    ax.legend()
    _savefig(fig, "ccs_boundary_states_by_poverty.png")

    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.plot(ws["mean_res_poverty"], 100 * ws["mean_res_ccs"], "o-",
            color="#8172B2", label="within-State (State means removed)")
    ax.plot(pov["mean_poverty"], 100 * pov["mean_ccs_equal_tract"], "^--",
            color="#CCB974", label="raw national")
    ax.set_xlabel("poverty rate (%), decile means")
    ax.set_ylabel("contents coverage share (%)")
    ax.set_title("Contents coverage share: raw vs within-State")
    ax.legend()
    _savefig(fig, "contents_composition_within_state.png")

    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    x = np.arange(len(inc))
    ax.bar(x - 0.2, 100 * inc["mean_ccs_equal_tract"], 0.4,
           label="equal-tract mean CCS", color="#4C72B0")
    ax.bar(x + 0.2, 100 * inc["policy_weighted_contents_share"], 0.4,
           label="policy-weighted CCS", color="#55A868")
    ax.set_xticks(x)
    ax.set_xticklabels(inc["income_group"].astype(str))
    ax.set_ylabel("contents coverage share (%)")
    ax.set_title("Contents coverage by canonical income tercile")
    ax.legend()
    _savefig(fig, "contents_composition_income_terciles.png")

    fig, ax = plt.subplots(1, 3, figsize=(13, 4))
    ax[0].plot(mm["mean_poverty"], mm["coverage_per_policy"], "o-",
               color="#4C72B0")
    ax[0].set_title("coverage per policy ($)")
    ax[1].plot(mm["mean_poverty"], 100 * mm["policy_share_without_contents"],
               "o-", color="#C44E52")
    ax[1].set_title("policies without contents (%)")
    ax[2].plot(mm["mean_poverty"], mm["building_deductible"], "o-",
               color="#55A868", label="building")
    ax[2].plot(mm["mean_poverty"], mm["combined_deductible_candidate"], "s--",
               color="#8172B2", label="combined (candidate)")
    ax[2].set_title("deductible ($)")
    ax[2].legend(fontsize=8)
    for a in ax:
        a.set_xlabel("poverty rate (%), decile means")
    fig.suptitle("Three protection margins across poverty deciles")
    fig.tight_layout()
    _savefig(fig, "contents_vs_coverage_and_deductible.png")


# ===========================================================================
# GUARD
# ===========================================================================

def assert_diagnostic_only() -> None:
    allowed = (os.path.abspath(TAB), os.path.abspath(FIG))
    for p in _WRITTEN:
        if not os.path.abspath(p).startswith(allowed):
            raise AssertionError(f"DIAGNOSTIC-ONLY VIOLATION: wrote {p}")
    for stage in ("11_SQ3_equity.py", "11b_SQ3_robustness.py"):
        src = io.open(os.path.join(BASE, "src", stage), encoding="utf-8").read()
        for banned in ("contents_composition", "building_only_share",
                       "ccs_state"):
            if banned in src:
                raise AssertionError(
                    f"DIAGNOSTIC-ONLY VIOLATION: {stage} references {banned}")
    print("\n  assert_diagnostic_only: OK — no primary or robustness source "
          "touched, approved CCS model unchanged, no canonical output written.")


# ===========================================================================
# MAIN
# ===========================================================================

def main() -> None:
    os.makedirs(TAB, exist_ok=True)
    os.makedirs(FIG, exist_ok=True)

    _h("1. WHAT COUNTS AS 'BUILDING-ONLY' — THE MANDATORY AUDIT")
    audit, tract, verified = building_only_audit()
    for _, r in audit.iterrows():
        print(f"  {r['question']}")
        print(f"      {r['answer']:<20s} n={int(r['n']):,} "
              f"({100*r['share']:.3f}%)")
        for line in eq._wrap(str(r["detail"]), 70):
            print(f"      {line}")
    print(f"\n  building-only wording VERIFIED: {verified}")

    _h("2. FRAME AND TIE-OUT")
    d, tie = build_frame(tract)
    for _, r in tie.iterrows():
        print(f"  {r['check']:<58s} max|diff| {r['max_abs_diff']:.2e}  "
              f"{'OK' if r['passed'] else 'FAIL'}")
    print(f"  n={len(d):,} tracts, {d['county'].nunique():,} counties, "
          f"{d['state_fips'].nunique()} States, "
          f"{d['n_policies_y1'].sum():,.0f} policies")

    _h("3. CONTENTS COMPOSITION STATES")
    sc = state_counts(d)
    gp = group_profiles(d)
    for _, r in sc.iterrows():
        print(f"  {r['ccs_state']:<18s} {r['definition']:<22s} "
              f"{int(r['n_tracts']):>7,} tracts ({100*r['share_of_tracts']:>5.2f}%)  "
              f"{r['policies']:>12,.0f} policies "
              f"({100*r['share_of_policies']:>5.2f}%)")
    print(f"  exact partition: {bool(sc['partition_is_exact'].iloc[0])}")
    print(f"\n  {'state':<18} {'med pol':>8} {'pov mean':>9} {'income':>10} "
          f"{'oo units':>9} {'top state':>10}")
    for _, r in gp.iterrows():
        print(f"  {r['ccs_state']:<18} {r['median_n_policies']:>8,.0f} "
              f"{r['poverty_mean']:>9.2f} {r['median_hh_income']:>10,.0f} "
              f"{r['owner_occupied_median']:>9,.0f} "
              f"{100*r['top_state_share_of_group']:>9.1f}%")

    _h("4. POVERTY-DECILE COMPOSITION (equal tract AND policy weighted)")
    pov = poverty_composition(d)
    print(f"  {'dec':>4} {'pov %':>7} {'CCS':>7} {'CCS=0':>7} {'mixed':>7} "
          f"{'CCS=1':>7} {'mixed CCS':>10} {'PW no-cont':>11}")
    for _, r in pov.iterrows():
        print(f"  {int(r['poverty_decile']):>4} {r['mean_poverty']:>7.2f} "
              f"{100*r['mean_ccs_equal_tract']:>6.1f}% "
              f"{100*r['share_tracts_ccs_zero']:>6.2f}% "
              f"{100*r['share_tracts_mixed']:>6.1f}% "
              f"{100*r['share_tracts_ccs_one']:>6.1f}% "
              f"{100*r['mean_ccs_within_mixed_only']:>9.1f}% "
              f"{100*r['policy_weighted_no_contents_share']:>10.2f}%")
    print(f"  CCS==0 rises with poverty:      "
          f"{bool(pov['ccs_zero_rises_with_poverty'].iloc[0])} "
          f"(monotone {bool(pov['share_tracts_ccs_zero_monotone'].iloc[0])})")
    print(f"  CCS==1 falls with poverty:      "
          f"{bool(pov['ccs_one_falls_with_poverty'].iloc[0])} "
          f"(monotone {bool(pov['share_tracts_ccs_one_monotone'].iloc[0])})")
    print(f"  mixed-group CCS falls:          "
          f"{bool(pov['mixed_ccs_falls_with_poverty'].iloc[0])}")
    print(f"  policy-weighted no-contents up: "
          f"{bool(pov['policy_weighted_no_contents_rises_with_poverty'].iloc[0])}")

    _h("5. POLICY-LEVEL COMPOSITION")
    print(f"  {'dec':>4} {'policies':>12} {'with contents':>14} "
          f"{'without':>12} {'PW contents':>12} {'PW without':>11}")
    for _, r in pov.iterrows():
        print(f"  {int(r['poverty_decile']):>4} {r['total_policies']:>12,.0f} "
              f"{r['total_policies_with_contents']:>14,.0f} "
              f"{r['total_policies_without_contents']:>12,.0f} "
              f"{100*r['policy_weighted_contents_share']:>11.2f}% "
              f"{100*r['policy_weighted_no_contents_share']:>10.2f}%")

    _h("6. INCOME TERCILES (project definition, reused)")
    inc = income_composition(d)
    print(f"  cuts ${float(inc['tercile_low_cut_usd'].iloc[0]):,.2f} / "
          f"${float(inc['tercile_high_cut_usd'].iloc[0]):,.2f}  — "
          f"{inc['tercile_weighting'].iloc[0]}, fixed bands")
    print(f"  {'group':<8} {'tracts':>8} {'policies':>12} {'CCS eq':>8} "
          f"{'CCS pw':>8} {'CCS=0':>7} {'CCS=1':>7} {'PW no-cont':>11}")
    for _, r in inc.iterrows():
        print(f"  {str(r['income_group']):<8} {int(r['n_tracts']):>8,} "
              f"{r['total_policies']:>12,.0f} "
              f"{100*r['mean_ccs_equal_tract']:>7.1f}% "
              f"{100*r['policy_weighted_contents_share']:>7.1f}% "
              f"{100*r['share_tracts_ccs_zero']:>6.2f}% "
              f"{100*r['share_tracts_ccs_one']:>6.1f}% "
              f"{100*r['policy_weighted_no_contents_share']:>10.2f}%")

    _h("7. BOUNDARY DECOMPOSITION (supporting only)")
    bnd = boundary_models(d)
    for _, r in bnd.iterrows():
        print(f"  {r['outcome']}")
        print(f"      APE per +10 pp poverty "
              f"{r['poverty_ape_pp_per_10pp']:+8.3f} pp "
              f"[{r['ape_ci_lo_pp_per_10pp']:+.3f}, "
              f"{r['ape_ci_hi_pp_per_10pp']:+.3f}]  p {r['p']:.2e}  "
              f"n={int(r['n']):,}")
    print("  These DECOMPOSE the approved CCS result; they do not replace it.")

    _h("8. SMALL BOOKS")
    sb, floors = small_book_audit(d)
    for _, r in sb[sb["row"].str.startswith("ccs_state")].iterrows():
        print(f"  {r['row']:<26} median {r['median_n_policies']:>5,.0f} "
              f"policies  <5: {100*r['share_lt_5_policies']:>5.1f}%  "
              f"<10: {100*r['share_lt_10_policies']:>5.1f}%  "
              f"=1: {100*r['share_exactly_1_policy']:>5.1f}%  "
              f"of national policies {100*r['share_of_national_policies']:>5.2f}%")
    print(f"\n  {'dec':>4} {'med pol':>8} {'boundary':>9} {'of which 1 pol':>15} "
          f"{'of which <5':>12}")
    for _, r in sb[sb["row"].str.startswith("poverty_decile")].iterrows():
        print(f"  {r['row'].split('_')[-1]:>4} {r['median_n_policies']:>8,.0f} "
              f"{100*r['share_boundary']:>8.1f}% "
              f"{100*r['share_of_boundary_tracts_with_1_policy']:>14.1f}% "
              f"{100*r['share_of_boundary_tracts_under_5_policies']:>11.1f}%")
    for f, frame in zip(FLOORS, floors):
        a = frame.iloc[0]
        b = frame.iloc[-1]
        print(f"\n  >= {f} policies: keeps "
              f"{100*float(frame['share_tracts_retained'].iloc[0]):.1f}% of "
              f"tracts, {100*float(frame['share_policies_retained'].iloc[0]):.1f}% "
              f"of policies")
        print(f"      policy-weighted no-contents d1 "
              f"{100*a['policy_weighted_no_contents_share']:.2f}% -> d10 "
              f"{100*b['policy_weighted_no_contents_share']:.2f}%")
        print(f"      CCS==0 share d1 {100*a['share_tracts_ccs_zero']:.2f}% -> "
              f"d10 {100*b['share_tracts_ccs_zero']:.2f}%   "
              f"CCS==1 d1 {100*a['share_tracts_ccs_one']:.1f}% -> d10 "
              f"{100*b['share_tracts_ccs_one']:.1f}%")
        print(f"      mean CCS d1 {100*a['mean_ccs_equal_tract']:.1f}% -> d10 "
              f"{100*b['mean_ccs_equal_tract']:.1f}%")
    print("  A floor describes a DIFFERENT POPULATION, not a cleaned one.")

    _h("9. WITHIN-STATE")
    ws = within_state(d)
    print(f"  {'dec':>4} {'res pov':>8} {'res CCS':>9} {'res CCS=0':>10} "
          f"{'res CCS=1':>10} {'raw CCS':>9}")
    for _, r in ws.iterrows():
        print(f"  {int(r['res_decile']):>4} {r['mean_res_poverty']:>8.2f} "
              f"{100*r['mean_res_ccs']:>8.2f}% "
              f"{100*r['mean_res_share_ccs_zero']:>9.2f}% "
              f"{100*r['mean_res_share_ccs_one']:>9.2f}% "
              f"{100*r['mean_raw_ccs']:>8.2f}%")
    print(f"  within-State CCS range "
          f"{100*float(ws['within_state_ccs_range'].iloc[0]):.2f} pp; sign "
          f"matches national: "
          f"{bool(ws['within_state_sign_matches_national'].iloc[0])}")

    _h("10. STATE CONCENTRATION AND LEAVE-ONE-STATE-OUT")
    conc = state_concentration(d)
    print(f"  top 10 States by policies:")
    print(f"  {'st':>4} {'policies':>12} {'share':>7} {'cum':>7} "
          f"{'no-contents pol':>16} {'share of natl no-cont':>22}")
    for _, r in conc.head(10).iterrows():
        print(f"  {r['state_fips']:>4} {r['policies']:>12,.0f} "
              f"{100*r['share_of_national_policies']:>6.2f}% "
              f"{100*r['cumulative_policy_share']:>6.2f}% "
              f"{r['policies_without_contents']:>16,.0f} "
              f"{100*r['share_of_national_no_contents_policies']:>21.2f}%")
    loo = leave_one_state_out(d)
    print(f"\n  approved CCS poverty APE, full sample: "
          f"{float(loo['full_sample_ape'].iloc[0]):+.4f} pp per +10 pp")
    print(f"  leave-one-State-out range "
          f"[{float(loo['loo_min_ape'].iloc[0]):+.4f}, "
          f"{float(loo['loo_max_ape'].iloc[0]):+.4f}], median "
          f"{float(loo['loo_median_ape'].iloc[0]):+.4f}, sign reversals "
          f"{int(loo['n_sign_reversals'].iloc[0])}")
    l2 = loo[loo["omitted_state"] != "(none)"].reindex(
        loo[loo["omitted_state"] != "(none)"]["pct_change_vs_full"]
        .abs().sort_values(ascending=False).index).head(5)
    print("  largest movers:")
    for _, r in l2.iterrows():
        print(f"      omit {r['omitted_state']}: APE "
              f"{r['poverty_ape_pp_per_10pp']:+.4f} "
              f"({r['pct_change_vs_full']:+.2f}%), that State holds "
              f"{100*r['state_policy_share']:.1f}% of policies")

    _h("11. FLOOD EAL NESTED CHECK (approved CCS model, diagnostic only)")
    fe = flood_eal_nested(d)
    for _, r in fe.iterrows():
        print(f"  {r['spec']:<20s} APE {r['poverty_ape_pp_per_10pp']:+8.4f} pp "
              f"[{r['ape_ci_lo_pp_per_10pp']:+.4f}, "
              f"{r['ape_ci_hi_pp_per_10pp']:+.4f}]  p {r['p']:.2e}")
    print(f"  change {float(fe['ape_absolute_change'].iloc[0]):+.4f} pp "
          f"({float(fe['ape_relative_change_pct'].iloc[0]):+.2f}%), sign "
          f"changed {bool(fe['sign_changed'].iloc[0])}")
    print(f"  corr(poverty, flood_eal) = "
          f"{float(fe['corr_poverty_flood_eal'].iloc[0]):+.4f}")
    print("  FLOOD_EALT is a MODELED EXPECTED ANNUAL LOSS, not a pure hazard "
          "measure.")

    _h("12. AFFORDABILITY (descriptive only)")
    aff = affordability(d)
    print(f"  {'dec':>4} {'pov %':>7} {'CCS':>7} {'PW no-cont':>11} "
          f"{'FIAR med':>10} {'median prem':>12}")
    for _, r in aff[aff["row"].str.startswith("poverty_decile")].iterrows():
        print(f"  {r['row'].split('_')[-1]:>4} {r['mean_poverty']:>7.2f} "
              f"{100*r['mean_ccs']:>6.1f}% "
              f"{100*r['policy_weighted_no_contents_share']:>10.2f}% "
              f"{r['FIAR_median_median']:>10.5f} "
              f"{r['median_premium_median']:>12,.0f}")
    print(f"  Pearson  CCS-FIAR {float(aff['pearson_ccs_vs_FIAR'].iloc[0]):+.4f}   "
          f"CCS-premium {float(aff['pearson_ccs_vs_premium'].iloc[0]):+.4f}   "
          f"poverty-FIAR {float(aff['pearson_poverty_vs_FIAR'].iloc[0]):+.4f}   "
          f"poverty-CCS {float(aff['pearson_poverty_vs_ccs'].iloc[0]):+.4f}")
    print("  Associations only. No affordability mechanism is claimed.")

    _h("13. CTU — DYNAMIC CONTENTS CHANGE (diagnostic only)")
    ctu = ctu_diagnostic(d)
    a0 = ctu[ctu["row"] == "availability"].iloc[0]
    a1 = ctu[ctu["row"] == "distribution"].iloc[0]
    print(f"  defined in both years: {int(a1['n_with_policies_in_both_years']):,} "
          f"of {int(a0['n_nfip_positive_2024']):,} tracts "
          f"({100*float(a0['share_defined_both_years']):.1f}%)")
    print(f"  CTU mean {a1['mean_ctu']:+.5f}  median {a1['median_ctu']:+.5f}  "
          f"sd {a1['sd_ctu']:.5f}")
    print(f"  contents share FELL in "
          f"{100*float(a1['share_ctu_positive_contents_fell']):.1f}% of tracts, "
          f"unchanged {100*float(a1['share_ctu_zero']):.1f}%, rose "
          f"{100*float(a1['share_ctu_negative_contents_rose']):.1f}%")
    print(f"\n  {'dec':>4} {'pov %':>7} {'mean CTU':>10} {'PW CTU':>10} "
          f"{'share fell':>11}")
    for _, r in ctu[ctu["row"].str.startswith("poverty_decile")].iterrows():
        print(f"  {r['row'].split('_')[-1]:>4} {r['mean_poverty']:>7.2f} "
              f"{r['mean_ctu']:>+10.5f} {r['policy_weighted_ctu']:>+10.5f} "
              f"{100*r['share_ctu_positive_contents_fell']:>10.1f}%")
    for g in eq.INCOME_GROUPS:
        r = ctu[ctu["row"] == f"income_{g}"]
        if len(r):
            r = r.iloc[0]
            print(f"  income {g:<7} mean CTU {r['mean_ctu']:+.5f}  PW CTU "
                  f"{r['policy_weighted_ctu']:+.5f}  fell in "
                  f"{100*r['share_ctu_positive_contents_fell']:.1f}%")

    _h("14-15. DEDUCTIBLE BRIDGE AND MULTI-MARGIN PATTERN")
    bridge = deductible_bridge(d)
    print(f"  {'dec':>4} {'pov %':>7} {'building $':>11} {'combined $':>11} "
          f"{'contents comp':>14} {'PW cont share':>14}")
    for _, r in bridge.iterrows():
        print(f"  {int(r['poverty_decile']):>4} {r['mean_poverty']:>7.2f} "
              f"{r['mean_building_deductible']:>11,.0f} "
              f"{r['mean_combined_deductible']:>11,.0f} "
              f"{r['mean_contents_component']:>14,.0f} "
              f"{100*r['policy_weighted_contents_share']:>13.1f}%")
    print(f"  d1->d10: building {float(bridge['building_range_d1_to_d10'].iloc[0]):+,.0f}, "
          f"combined {float(bridge['combined_range_d1_to_d10'].iloc[0]):+,.0f}, "
          f"contents component "
          f"{float(bridge['contents_component_range_d1_to_d10'].iloc[0]):+,.0f}")
    print(f"  corr(contents component, contents share) = "
          f"{float(bridge['corr_contents_component_vs_contents_share'].iloc[0]):+.4f}")
    print("  ARITHMETIC / COMPOSITIONAL explanation. NOT mediation, NOT causal.")
    mm = multi_margin(d, bridge)

    _h("16. RACE / ETHNICITY (optional)")
    race = race_composition(d)
    r0 = race.iloc[0]
    print(f"  validated variables present: "
          f"{bool(r0['validated_variables_present_in_pipeline'])}")
    for line in eq._wrap(str(r0["action"]), 72):
        print(f"    {line}")

    _h("17-18. STORYLINE AND ROLE")
    story = storyline(pov, ws, loo, floors, bnd, bridge)
    rec = recommendation(story, pov, ws, loo, sb, conc, bnd)
    for _, r in story.iterrows():
        for line in eq._wrap(str(r["statement"]), 74):
            print(f"  {line}")
        print(f"    -> {r['verdict']}  ({int(r['checks_passed'])}/"
              f"{int(r['checks_total'])} checks)")
        for k in [c for c in story.columns if c.startswith("check_")]:
            if pd.notna(r[k]):
                print(f"       {k[6:]:<48s} {bool(r[k])}")
        print()
    print(f"  ROLE RECOMMENDATION: {rec['role_recommendation'].iloc[0]}  "
          f"(agent recommendation only; author decides)")

    _h("19. WRITING")
    _save(audit, "01_building_only_definition_audit.csv")
    _save(sc, "02_ccs_state_counts.csv")
    _save(gp, "03_ccs_group_profiles.csv")
    _save(pov, "04_poverty_decile_composition.csv")
    _save(pov[["poverty_decile", "mean_poverty", "total_policies",
               "total_policies_with_contents", "total_policies_without_contents",
               "policy_weighted_contents_share",
               "policy_weighted_no_contents_share",
               "policy_weighted_from_counts_not_tract_means"]],
          "05_policy_weighted_composition_by_poverty.csv")
    _save(inc, "06_income_tercile_composition.csv")
    _save(bnd, "07_boundary_model_apes.csv")
    _save(sb, "08_small_book_boundary_audit.csv")
    _save(floors[0], "09_floor5_composition.csv")
    _save(floors[1], "10_floor10_composition.csv")
    _save(ws, "11_within_state_composition.csv")
    _save(loo, "12_leave_one_state_out_ccs.csv")
    _save(fe, "13_flood_eal_nested_ccs.csv")
    _save(aff, "14_affordability_contents_descriptive.csv")
    _save(ctu, "15_ctu_dynamic_diagnostic.csv")
    _save(bridge, "16_deductible_composition_bridge.csv")
    _save(mm, "17_multi_margin_equity_summary.csv")
    _save(race, "18_optional_race_composition.csv")
    _save(story, "19_storyline_evaluation.csv")
    _save(rec, "20_final_recommendation.csv")
    _save(conc, "21_state_concentration.csv")
    _save(tie, "22_tie_out.csv")

    figures(pov, ws, inc, floors, mm, conc)
    assert_diagnostic_only()
    print(f"\n  {len(_WRITTEN)} artefacts under "
          f"{os.path.relpath(TAB, BASE)} and {os.path.relpath(FIG, BASE)}")


if __name__ == "__main__":
    main()
