"""
SQ3_H9_CORE.PY — H9 CRS policy-rating equity: construction and estimation
================================================================================
H9 asks ONE question:

    Are CRS-related policy-rating classifications within the observed NFIP
    portfolio socioeconomically and racially/ethnically patterned across
    U.S. census tracts?

    H9a  incidence  higher tract poverty is associated with a LOWER share of
                    observed policies carrying a recorded discount-bearing
                    CRS classification.
    H9b  strength   among policies that DO carry one, higher tract poverty is
                    associated with WEAKER CRS classifications.

Both are ASSOCIATIONAL and ECOLOGICAL. Poverty and race are tract
characteristics; nothing here observes a household.

THE ONE DATA RULE
-----------------------------------------------------------------------------
The CRS information comes from `crsClassCode` in the canonical NFIP policy
microdata and from nowhere else. No FEMA CRS Eligible Communities file, no
Internet Archive copy, no Community Status Book, no community polygon layer, no
community-to-tract population bridge. `assert_no_external_crs_source()` holds
that rule mechanically; a reconstruction branch was developed during research
design and was retired by author decision.

WHAT THE FIELD IS — verbatim from the OpenFEMA data dictionary
-----------------------------------------------------------------------------
    "The Community Rating System (CRS) Classification Credit Percentage used
     to rate the policy."
    (openfema-74, FimaNfipPolicies v2, field crsClassCode, lastRefresh
     2024-08-27; retrieved 2026-08-18 from
     https://www.fema.gov/api/open/v1/DataSetFields)

So the analytical object is the classification/credit information USED TO RATE
THE OBSERVED POLICY. It is NOT the published FEMA community CRS class: a prior
diagnostic found the two disagree badly even among communities whose published
class never changed. Nothing in this module may be described as community CRS
participation, community CRS classification, or a realized household discount.

CLASS ORDERING
-----------------------------------------------------------------------------
Class 1 is the strongest classification and class 10 carries no premium
reduction (2025 CRS Coordinator's Manual, Table 110-1). Because "lower is
better" reads backwards against every other measure in this stage, H9b stores
STRENGTH = 10 - class, so that higher is stronger and the expected poverty
coefficient is NEGATIVE for both hypotheses. `crs_strength()` and the tests
pin that orientation.

WHY NO CLASS-TO-PERCENTAGE TRANSLATION
-----------------------------------------------------------------------------
The OpenFEMA dictionary text itself carries the pre-RR2.0 SFHA/non-SFHA
schedule (SFHA 45%/40%/... against non-SFHA 10%/5%) and closes with "These
percentages are subject to change. Always refer to the Flood Insurance Manual."
That zone-specific schedule does not describe the RR2.0 architecture under
which 2024 policies are rated, so it is NOT applied here and no policy-level
discount percentage is constructed. The measures stay in CLASS UNITS.
"""

import os
import re
from typing import Any

import duckdb
import numpy as np
import pandas as pd
from scipy import stats

import core_io

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR or
# FIA_UNIVERSE is set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass or universe tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()
PROC_DIR = os.path.join(RUN_ROOT, "data", "processed")

# The estimation primitives, the canonical tract universe and the in-force rule
# all belong to stages that already own them. Reaching them keeps ONE copy.
# The Equity stage's shared helpers. Reached through sq3_equity_compat rather
# than by loading the 11_SQ3_equity STAGE: the CRS block needs the sample
# assembly, the design helper and the estimators, not the stage's Parts I-VII,
# and importing the stage would also make the dependency circular (Part I of the
# Equity stage reads this module for the CRS landscape). The compat layer holds
# the same objects — `ols` and the fractional logit are the identical functions,
# not copies — so no CRS estimate moves with the reconstruction.
import sq3_equity_compat as _EQ
import sq2_core                                              # noqa: E402

YEAR: int = _EQ.YEAR

# =============================================================
# CRS SEMANTICS
# =============================================================
H9_FIELD: str = "crsClassCode"
H9_FIELD_DEFINITION: str = (
    "The Community Rating System (CRS) Classification Credit Percentage used "
    "to rate the policy.")
H9_FIELD_SOURCE: str = (
    "OpenFEMA DataSetFields, dataset openfema-74 (FimaNfipPolicies v2), field "
    "crsClassCode, lastRefresh 2024-08-27T19:21:04.454Z; retrieved 2026-08-18 "
    "from https://www.fema.gov/api/open/v1/DataSetFields")

# Discount-bearing classes. Class 10 is a VALID class that carries no premium
# reduction, so it belongs in the denominator and never in the numerator.
H9_DISCOUNT_CLASS_MIN: int = 1
H9_DISCOUNT_CLASS_MAX: int = 9
H9_NO_REDUCTION_CLASS: int = 10
H9_VALID_CLASS_MIN: int = 1
H9_VALID_CLASS_MAX: int = 10

H9_STRENGTH_ORIENTATION: str = (
    "STRENGTH = 10 - class, so HIGHER IS STRONGER: class 2 -> strength 8, "
    "class 9 -> strength 1. Both H9a and H9b therefore predict a NEGATIVE "
    "poverty coefficient. The retired H9 reported mean CLASS, where the sign "
    "read backwards.")

# ---------------------------------------------------------------------------
# THE NULL ASSUMPTION — the single most consequential choice in H9.
# Stated here, carried onto every H9a table, and written into the manifest.
# It is NOT confined to a limitations section.
# ---------------------------------------------------------------------------
H9_NULL_ASSUMPTION: str = (
    "Policies with crsClassCode = NULL are analytically treated as having no "
    "recorded CRS-related rating benefit applied. FEMA does not explicitly "
    "define the substantive meaning of the NULL state.")

H9_NULL_LIMITATION: str = (
    "A NULL crsClassCode is NOT assigned a substantive community-programme "
    "status. NFIP documentation does not establish that NULL means 'the "
    "community does not participate in CRS', and this analysis does not "
    "invent that semantics. NULL therefore contributes no recorded "
    "discount-bearing classification to the H9a numerator while remaining in "
    "the denominator, which is why the measure is named for what is RECORDED "
    "rather than for what is received.")

# Measured in the final measurement audit (docs/11_h9_final_measurement_audit.md)
# and restated on the H9a outputs, because it is the reason H9a's support claim
# is confined to RECORDED incidence.
H9_NULL_DEPENDENCE: str = (
    "H9a is NOT robust to an alternative treatment of NULL, and no robustness "
    "to one is claimed. Class 1-9 is 99.5595% of all non-NULL valid codes, so "
    "H9a is empirically a recorded-1-9-versus-NULL contrast rather than a "
    "1-9-versus-10 contrast. The same specification fitted to the NULL SHARE "
    "returns +2.898 pp per +10 pp poverty (95% CI [+1.599, +4.197], "
    "p = 1.2e-05) - the mirror image of the canonical H9a estimate. The "
    "coded-only sensitivity (class 1-9 / [class 1-9 + class 10]) has almost no "
    "identifying variation because 98.80% of its tracts sit at exactly 1, so "
    "its null result reflects absent variation rather than a refuted "
    "association.")

# S1: the one sentence H9a may be interpreted with.
H9A_INTERPRETATION: str = (
    "Higher tract poverty is associated with a lower incidence of recorded "
    "positive CRS classifications among observed NFIP policies.")
H9A_OUTCOME_DESCRIPTION: str = (
    "share of observed NFIP policies with a recorded CRS Class 1-9")
H9_OVERARCHING: str = (
    "CRS-related policy-rating information is socioeconomically patterned "
    "across U.S. census tracts within the observed NFIP portfolio.")

H9_MEASUREMENT_LIMITATION: str = (
    "The CRS information is the classification/credit used to rate the "
    "OBSERVED policy. It is not an independently observed published community "
    "CRS class and it is not a guaranteed realized household discount: the "
    "2025 CRS Coordinator's Manual notes that some minus-rated policies may "
    "not be eligible for premium discounts.")

H9_NO_DISCOUNT_PCT_NOTE: str = (
    "No class-implied discount percentage is constructed. The percentage "
    "schedule carried in the OpenFEMA field description is the pre-RR2.0 "
    "SFHA/non-SFHA schedule and its applicability to RR2.0-rated 2024 "
    "policies is not verified, so the measures stay in CRS CLASS UNITS.")

# S9: the retired label and its replacement, kept together so a search for the
# old name lands on the reason it went away.
H9_RETIRED_LABELS: dict[str, str] = {
    "crs_participation_share": "crs_discount_class_share",
    "crs_depth_mean_class": "crs_strength_mean",
}

# Files that must never be read by H9. Checked by path substring.
_FORBIDDEN_SOURCE_TOKENS: tuple[str, ...] = (
    "crs_eligible", "crseligible", "web.archive", "wayback",
    "communitystatusbook", "community_status_book", "nfipcommunitylayer",
    "crs_2024_vintage", "crs_mapping", "crs_2024", "oct2024", "apr2024",
)


def crs_strength(class_code: Any) -> Any:
    """STRENGTH = 10 - class for discount-bearing classes; NaN otherwise.

    Class 10 returns NaN, not 0: it is a valid classification carrying no
    premium reduction, and letting it score 0 inside the conditional strength
    measure would let 'rated, no discount' masquerade as 'weakest discount'.
    """
    c = pd.to_numeric(pd.Series(np.atleast_1d(class_code)), errors="coerce")
    s = pd.Series(np.where(c.between(H9_DISCOUNT_CLASS_MIN, H9_DISCOUNT_CLASS_MAX),
                           10.0 - c, np.nan))
    return float(s.iloc[0]) if np.ndim(class_code) == 0 else s.to_numpy()


def assert_no_external_crs_source(paths: "list[str] | tuple[str, ...]") -> None:
    """S48: refuse any path that looks like an external CRS classification source."""
    for p in paths:
        low = str(p).replace("\\", "/").lower()
        for tok in _FORBIDDEN_SOURCE_TOKENS:
            if tok in low:
                raise AssertionError(
                    f"H9 may not read {p!r}: it matches the forbidden external "
                    f"CRS source token {tok!r}. H9 is constructed from the NFIP "
                    "policy field crsClassCode only.")


# =============================================================
# POLICY-LEVEL ACCOUNTING
# =============================================================
def _nfip_path() -> str:
    p = os.path.join(PROC_DIR, "nfip_sfh_analysis.parquet")
    assert_no_external_crs_source([p])
    return p.replace("\\", "/")


def policy_class_distribution() -> pd.DataFrame:
    """S28: policy-level distribution of crsClassCode in the 2024 analytical sample.

    One row per observed value plus NULL, with the tract and state reach of each.
    Class 1 is NOT assumed to be present — whether it occurs is a finding.
    """
    where = sq2_core.in_force_sql(YEAR)
    con = duckdb.connect()
    q = f"""
    SELECT CAST({H9_FIELD} AS INTEGER)            AS crs_class,
           COUNT(*)                                AS n_policies_h9,
           COUNT(DISTINCT censusTract)             AS n_tracts_with_any,
           COUNT(DISTINCT propertyState)           AS n_states
    FROM read_parquet('{_nfip_path()}')
    WHERE {where}
    GROUP BY 1 ORDER BY 1 NULLS LAST
    """
    df = con.execute(q).df()
    con.close()
    tot = int(df.n_policies_h9.sum())
    df["policy_share_pct"] = 100.0 * df.n_policies_h9 / tot
    # DuckDB returns a nullable integer here; comparisons on pd.NA are ambiguous
    # inside np.where, so the class is carried as float with NaN for NULL.
    cls = pd.to_numeric(df.crs_class, errors="coerce").astype(float)
    df["crs_class"] = cls
    df["bucket"] = np.select(
        [cls.isna(),
         cls.between(H9_DISCOUNT_CLASS_MIN, H9_DISCOUNT_CLASS_MAX),
         cls.eq(H9_NO_REDUCTION_CLASS)],
        ["NULL", "class_1_9_discount_bearing", "class_10_no_reduction"],
        default="INVALID")
    df["crs_strength"] = crs_strength(cls.to_numpy())
    df["total_policies_in_sample"] = tot
    df["field_definition"] = H9_FIELD_DEFINITION
    df["field_source"] = H9_FIELD_SOURCE
    return df


def national_class_accounting(dist: pd.DataFrame) -> pd.DataFrame:
    """S12: national class / class-10 / NULL / invalid shares, asserted to sum to 1."""
    tot = int(dist.total_policies_in_sample.iloc[0])
    rows = []
    for bucket in ("class_1_9_discount_bearing", "class_10_no_reduction",
                   "NULL", "INVALID"):
        n = int(dist.loc[dist.bucket == bucket, "n_policies_h9"].sum())
        rows.append({"bucket": bucket, "n_policies_h9": n,
                     "share": n / tot, "share_pct": 100.0 * n / tot})
    out = pd.DataFrame(rows)
    if int(out.n_policies_h9.sum()) != tot:
        raise AssertionError(
            f"class buckets sum to {int(out.n_policies_h9.sum()):,}, sample is {tot:,}.")
    if abs(out.share.sum() - 1.0) > 1e-12:
        raise AssertionError(f"class shares sum to {out.share.sum()!r}, not 1.")
    n_invalid = int(out.loc[out.bucket == "INVALID", "n_policies_h9"].iloc[0])
    if n_invalid:
        raise AssertionError(
            f"{n_invalid:,} policies carry a crsClassCode outside "
            f"[{H9_VALID_CLASS_MIN}, {H9_VALID_CLASS_MAX}]. H9 STOPS: the class "
            "interpretation cannot be forced onto values that are not classes.")
    out["total_policies_in_sample"] = tot
    out["null_limitation"] = H9_NULL_LIMITATION
    return out


# =============================================================
# TRACT MEASURES
# =============================================================
def compute_h9_tract_measures() -> pd.DataFrame:
    """S10-S14: the two H9 tract outcomes, plus the full class accounting per tract.

    crs_discount_class_share  numerator   policies with class 1-9
                              denominator ALL observed policies in the tract
    crs_strength_mean         mean of (10 - class) over class 1-9 policies ONLY;
                              NaN — never 0 — where the tract has none.

    Policy weighting happens HERE, inside the tract outcome. The regressions
    that consume these columns are equal-tract weighted (S21).
    """
    where = sq2_core.in_force_sql(YEAR)
    lo, hi = H9_DISCOUNT_CLASS_MIN, H9_DISCOUNT_CLASS_MAX
    con = duckdb.connect()
    q = f"""
    SELECT censusTract                                                AS fips,
           COUNT(*)                                                   AS n_policies_h9,
           SUM(CASE WHEN {H9_FIELD} BETWEEN {lo} AND {hi} THEN 1 ELSE 0 END)
                                                                      AS n_class_1_9,
           SUM(CASE WHEN {H9_FIELD} = {H9_NO_REDUCTION_CLASS} THEN 1 ELSE 0 END)
                                                                      AS n_class_10,
           SUM(CASE WHEN {H9_FIELD} IS NULL THEN 1 ELSE 0 END)        AS n_crs_null,
           AVG(CASE WHEN {H9_FIELD} BETWEEN {lo} AND {hi}
                    THEN 10.0 - CAST({H9_FIELD} AS DOUBLE) END)       AS crs_strength_mean,
           COALESCE(SUM(CASE WHEN {H9_FIELD} BETWEEN {lo} AND {hi}
                    THEN 10.0 - CAST({H9_FIELD} AS DOUBLE) END), 0.0) AS strength_sum_1_9,
           AVG(CASE WHEN {H9_FIELD} BETWEEN {lo} AND {hi}
                    THEN CAST({H9_FIELD} AS DOUBLE) END)              AS crs_class_mean_retired,
           COUNT(DISTINCT nfipRatedCommunityNumber)                   AS n_communities,
           MIN(CASE WHEN {H9_FIELD} BETWEEN {lo} AND {hi} THEN {H9_FIELD} END)
                                                                      AS best_class,
           MAX(CASE WHEN {H9_FIELD} BETWEEN {lo} AND {hi} THEN {H9_FIELD} END)
                                                                      AS worst_class
    FROM read_parquet('{_nfip_path()}')
    WHERE {where}
    GROUP BY censusTract
    ORDER BY censusTract
    """
    df = con.execute(q).df()
    con.close()

    df["fips"] = df["fips"].astype(str).str.split(".").str[0].str.zfill(11)
    df["crs_discount_class_share"] = df.n_class_1_9 / df.n_policies_h9
    df["share_class_10"] = df.n_class_10 / df.n_policies_h9
    df["share_crs_null"] = df.n_crs_null / df.n_policies_h9
    df["n_positive_crs_policies"] = df.n_class_1_9

    # THE SUPPORT COUNT FOR H9b. The H9b tract value is a mean over class 1-9
    # policies, so its statistical support is the number of THOSE policies -
    # not n_policies_h9. A total-book floor admits tracts whose strength mean
    # still rests on fewer than five relevant policies (1,290 of them at a
    # floor of five), which is why the sensitivity in 11b uses this column.
    df["n_crs_strength_policies"] = df.n_class_1_9

    # SUPPORTING DECOMPOSITION (not a hypothesis, not H9c). Unconditional CRS
    # rating strength over ALL observed policies, with class 10 and NULL scored
    # 0 under H9_NULL_ASSUMPTION. Identically equal to
    #     crs_discount_class_share * crs_strength_mean
    # where the conditional strength exists, and exactly 0 where it does not -
    # verified below rather than asserted.
    df["crs_strength_overall"] = df.strength_sum_1_9 / df.n_policies_h9

    # The three buckets must exhaust the tract's policies — this is the S12
    # accounting identity at tract level, not a heuristic check.
    tot = df.n_class_1_9 + df.n_class_10 + df.n_crs_null
    if not (tot == df.n_policies_h9).all():
        bad = int((tot != df.n_policies_h9).sum())
        raise AssertionError(
            f"{bad} tracts where class_1_9 + class_10 + NULL != n_policies_h9. "
            "An out-of-range crsClassCode is the only way this can happen.")

    s = df.crs_discount_class_share
    if not ((s >= 0) & (s <= 1)).all():
        raise AssertionError("crs_discount_class_share outside [0, 1].")
    # S14: no positive-class policies -> NA, never 0.
    none_pos = df.n_class_1_9 == 0
    if df.loc[none_pos, "crs_strength_mean"].notna().any():
        raise AssertionError(
            "a tract with no class 1-9 policy has a non-missing strength mean.")
    if df.fips.duplicated().any():
        raise AssertionError("duplicate tract in the H9 measures.")

    # The decomposition the supporting measure exists to show:
    #     overall = incidence x conditional strength   (0 where incidence is 0)
    # Checked numerically so the identity cannot quietly stop holding.
    prod = df.crs_discount_class_share * df.crs_strength_mean.fillna(0.0)
    gap = float((df.crs_strength_overall - prod).abs().max())
    if gap > 1e-9:
        raise AssertionError(
            f"crs_strength_overall != incidence x conditional strength "
            f"(max |diff| {gap:.3e}).")
    if not (df.loc[df.n_class_1_9 == 0, "crs_strength_overall"] == 0).all():
        raise AssertionError(
            "a tract with no class 1-9 policy has a non-zero overall strength.")
    return df


# =============================================================
# MODELLING FRAME
# =============================================================
def build_h9_frame() -> tuple[pd.DataFrame, pd.DataFrame]:
    """Join the H9 measures to the canonical SQ3 NFIP-positive universe and race.

    Returns (frame, reconciliation). The universe is NOT rebuilt from raw ACS:
    it is `11_SQ3_equity.load_sample(include_zeros=False)`, the same
    NFIP-positive tract population the rest of SQ3 uses. The reconciliation
    frame records every tract on which the two sides disagree, with a reason.
    """
    du = _EQ.load_sample(include_zeros=False)
    crs = compute_h9_tract_measures()

    # log_owner_occ is the B1 housing-scale control. load_sample carries
    # owner_occupied but builds the log only inside the D1 cross-section, so it
    # is derived here from the same ACS column rather than re-read.
    du = du.copy()
    du["log_owner_occ"] = np.log1p(du["owner_occupied"].astype(float).clip(lower=0))

    # ---- S17 reconciliation ------------------------------------------------
    left, right = set(du.fips), set(crs.fips)
    rec = pd.DataFrame({"fips": sorted(left | right)})
    rec["in_canonical_sq3_nfip_positive"] = rec.fips.isin(left)
    rec["in_h9_policy_measures"] = rec.fips.isin(right)
    terr = rec.fips.str[:2].isin(_EQ._TERRITORY_FIPS)
    rec["reason_difference"] = np.select(
        [rec.in_canonical_sq3_nfip_positive & rec.in_h9_policy_measures,
         (~rec.in_canonical_sq3_nfip_positive) & terr,
         ~rec.in_canonical_sq3_nfip_positive,
         ~rec.in_h9_policy_measures],
        ["in both — no difference",
         "territory: excluded from the SQ3 analysis states",
         "policies observed but tract fails ACS validity / control completeness",
         "canonical NFIP-positive by panel count but no policy row at the "
         "2024-12-31 snapshot"],
        default="unclassified")

    df = crs.merge(du, on="fips", how="inner")

    # ---- race panel (additive; H9 supporting extension) --------------------
    race_path = os.path.join(PROC_DIR, f"acs_race_{YEAR}.parquet")
    if os.path.exists(race_path):
        race = pd.read_parquet(race_path)
        race["fips"] = race["fips11"].astype(str).str.zfill(11)
        keep = ["fips", "race_total", "zero_population", "white_nh_share",
                "black_nh_share", "hispanic_share", "asian_nh_share",
                "other_share", "aian_nh_share"]
        # The canonical Equity frame now carries the composition shares itself,
        # so only what is MISSING is joined. Merging a column that is already
        # there would produce _x/_y suffixes and silently break every reference
        # to the bare name; taking the frame's own column keeps one definition.
        keep = [c for c in keep if c == "fips" or c not in df.columns]
        if len(keep) > 1:
            df = df.merge(race[keep], on="fips", how="left")
    df["county"] = df.fips.str[:5]
    return df, rec


RACE_GROUPS: tuple[tuple[str, str], ...] = (
    ("white_nh_share", "NH White"),
    ("black_nh_share", "NH Black"),
    ("hispanic_share", "Hispanic or Latino"),
    ("asian_nh_share", "NH Asian"),
)

B1_CONTROLS: tuple[str, ...] = ("log_owner_occ", "flood_eal")


# =============================================================
# ESTIMATION
# =============================================================
_ZCRIT = float(stats.norm.ppf(0.975))


def _state_dummies(d: pd.DataFrame) -> pd.DataFrame:
    return pd.get_dummies(d["state_fips"], prefix="state", drop_first=True)


def _ols_cluster_cov(X: np.ndarray, y: np.ndarray,
                     groups: np.ndarray) -> tuple[np.ndarray, np.ndarray, float]:
    """OLS beta, cluster-robust covariance and R^2.

    _EQ.ols returns SEs but not the covariance MATRIX, and the interaction
    marginals need the off-diagonal Cov(beta_poverty, beta_interaction). The
    finite-sample factor is the same one _EQ.ols applies, so a one-way
    covariance from here reproduces its standard errors.
    """
    n, k = X.shape
    XtX_inv = np.linalg.pinv(X.T @ X)
    beta = XtX_inv @ (X.T @ y)
    resid = y - X @ beta
    G = int(pd.unique(groups).size)
    meat = _cluster_meat(X * resid[:, None], groups)
    cov = XtX_inv @ meat @ XtX_inv * (G / (G - 1)) * ((n - 1) / (n - k))
    ss_res = float(resid @ resid)
    ss_tot = float(((y - y.mean()) ** 2).sum())
    return beta, cov, 1.0 - ss_res / ss_tot if ss_tot > 0 else float("nan")


def contrast_units(focal: str) -> float:
    """Size of a '+10 percentage point' contrast IN THE FOCAL VARIABLE'S OWN UNITS.

    poverty_pct is stored 0-100, so +10 pp is +10 units. The ACS race shares are
    stored 0-1, so +10 pp is +0.10 units. Getting this wrong inflates a share
    contrast by a factor of 100, which is why it is computed from the variable
    rather than hard-coded at each call site.

    The vintage suffix is stripped first, matching `sq3_equity_core`. Every
    column this block currently passes is unsuffixed, so this changes no CRS
    number; it is here because the two functions are meant to be the same rule,
    and a rule that only one of them follows is the kind that fails later.
    """
    base = re.sub(r"_(?:19|20)\d{2}$", "", str(focal))
    return 0.10 if base.endswith("_share") else 10.0


def fit_fractional_logit(d: pd.DataFrame, outcome: str, focal: str,
                         extra: "tuple[str, ...]" = (),
                         cluster_col: str = "county") -> dict[str, Any]:
    """Papke-Wooldridge fractional logit; APE of *focal* by the delta method.

    Exact 0 and exact 1 are ordinary observations and are neither clipped nor
    epsilon-shifted; the boundary mass IS the data.

    `estimate` is the APE expressed as PERCENTAGE POINTS OF THE OUTCOME SHARE
    per +10 percentage points of *focal*.
    """
    cols = [focal] + list(extra) + list(B1_CONTROLS)
    d = d.dropna(subset=[outcome] + cols + ["state_fips", cluster_col]).reset_index(drop=True)
    X, names = _EQ._design(d, cols, _state_dummies(d))
    y = d[outcome].to_numpy(float)
    cl = d[cluster_col].to_numpy()
    beta, cov, mu = _EQ._frac_logit(y, X, cl)
    se_all = np.sqrt(np.clip(np.diag(cov), 0.0, None))
    i = names.index(focal)
    b, se = float(beta[i]), float(se_all[i])
    z = b / se if se > 0 else np.nan
    factor = float(np.mean(mu * (1.0 - mu)))
    ape, ape_se = b * factor, se * factor
    _cu = contrast_units(focal)
    return {
        "model_family": "fractional logit (Papke-Wooldridge 1996 quasi-MLE, logit mean)",
        "n": int(len(d)), "n_counties": int(pd.unique(cl).size),
        "n_states": int(d.state_fips.nunique()),
        "n_policies_h9": float(d.n_policies_h9.sum()),
        "coef": b, "se": se, "z": z,
        "p_raw": float(2 * stats.norm.sf(abs(z))),
        # headline: percentage points of the OUTCOME share per +10 pp of the focal
        "contrast_units": _cu,
        "estimate": 100.0 * _cu * ape,
        "ci_low": 100.0 * _cu * (ape - _ZCRIT * ape_se),
        "ci_high": 100.0 * _cu * (ape + _ZCRIT * ape_se),
        "ape_per_pp_share": ape, "ape_se": ape_se,
        "ape_mean_variance_factor": factor,
        "ape_se_method": "delta method with mean(mu(1-mu)) held fixed",
        "n_at_zero": int((y == 0).sum()), "n_at_one": int((y == 1).sum()),
        "boundary_values_retained": True,
        "fitted_min": float(mu.min()), "fitted_max": float(mu.max()),
        "weighting": "equal tract (no policy weighting)",
        "cluster": cluster_col,
        "_beta": beta, "_cov": cov, "_names": names, "_mu": mu, "_d": d, "_X": X,
        "_focal": focal, "_outcome": outcome,
    }


def fit_ols(d: pd.DataFrame, outcome: str, focal: str,
            extra: "tuple[str, ...]" = (), cluster_col: str = "county",
            scale: "float | None" = None) -> dict[str, Any]:
    """OLS with State FE and cluster-robust SEs.

    *scale* defaults to a +10 percentage-point contrast in the focal variable's
    own units, so callers do not re-derive it. Pass it explicitly only when the
    OUTCOME also needs rescaling (e.g. the H9a share reported in pp).
    """
    if scale is None:
        scale = contrast_units(focal)
    cols = [focal] + list(extra) + list(B1_CONTROLS)
    d = d.dropna(subset=[outcome] + cols + ["state_fips", cluster_col]).reset_index(drop=True)
    X, names = _EQ._design(d, cols, _state_dummies(d))
    y = d[outcome].to_numpy(float)
    cl = d[cluster_col].to_numpy()
    fit = _EQ.ols(y, X, names, cluster=cl)
    r = fit.iloc[names.index(focal)]
    b, se = float(r["coef"]), float(r["se"])
    beta, cov, _r2 = _ols_cluster_cov(X, y, cl)
    return {
        "model_family": "OLS + State FE",
        "n": int(fit.attrs["n"]), "n_counties": int(pd.unique(cl).size),
        "n_states": int(d.state_fips.nunique()),
        "n_policies_h9": float(d.n_policies_h9.sum()),
        "coef": b, "se": se, "t": float(r["t"]), "p_raw": float(r["p"]),
        "estimate": scale * b,
        "ci_low": scale * (b - _ZCRIT * se), "ci_high": scale * (b + _ZCRIT * se),
        "r2": float(fit.attrs["r2"]),
        "weighting": "equal tract (no policy weighting)",
        "cluster": cluster_col,
        "_fit": fit, "_names": names, "_d": d, "_X": X, "_beta": beta,
        "_cov": cov, "_focal": focal, "_outcome": outcome,
        "ape_mean_variance_factor": 1.0,
    }


def holm(pvals: "list[float]") -> list[float]:
    """Holm-Bonferroni step-down adjusted p-values, order preserved."""
    p = np.asarray(pvals, float)
    m = len(p)
    order = np.argsort(p)
    adj = np.empty(m)
    running = 0.0
    for rank, idx in enumerate(order):
        val = (m - rank) * p[idx]
        running = max(running, val)
        adj[idx] = min(1.0, running)
    return adj.tolist()


# =============================================================
# INTERACTIONS
# =============================================================
def interaction_points(s: pd.Series) -> tuple[dict[str, float], str]:
    """S39 evaluation points for a group share, chosen BEFORE any p-value is seen.

    Default p25 / median / p75. Racial composition shares are strongly skewed —
    for several groups p25 and the median are both ~0, which would evaluate the
    poverty association twice at the same place and report it as two numbers.
    The documented fallback is p10 / median / p90, and if THOSE still collapse,
    the quantiles of the strictly positive part of the distribution. The rule is
    fixed here; which branch a group takes is recorded in the output.
    """
    s = s.dropna()
    q = {"p25": float(s.quantile(.25)), "median": float(s.quantile(.50)),
         "p75": float(s.quantile(.75))}
    if len({round(v, 6) for v in q.values()}) == 3:
        return q, "p25/median/p75 (default)"
    q = {"p10": float(s.quantile(.10)), "median": float(s.quantile(.50)),
         "p90": float(s.quantile(.90))}
    if len({round(v, 6) for v in q.values()}) == 3:
        return q, "p10/median/p90 (default points collapsed under skew)"
    pos = s[s > 0]
    q = {"p25_positive": float(pos.quantile(.25)),
         "median_positive": float(pos.quantile(.50)),
         "p75_positive": float(pos.quantile(.75))}
    return q, "quantiles of the strictly positive distribution (both defaults collapsed)"


def fit_interaction(d: pd.DataFrame, outcome: str, group: str, family: str,
                    cluster_col: str = "county") -> dict[str, Any]:
    """poverty x group_share, with the poverty association at fixed group shares.

    The interaction coefficient is reported but is NOT the headline: for a
    fractional logit it is not even on the scale of the outcome. The reported
    quantity is the marginal poverty association evaluated at each point.
    """
    ix = f"pov_x_{group}"
    d = d.copy()
    d[ix] = d["poverty_pct"] * d[group]
    cols = ["poverty_pct", group, ix] + list(B1_CONTROLS)
    d = d.dropna(subset=[outcome] + cols + ["state_fips", cluster_col]).reset_index(drop=True)
    X, names = _EQ._design(d, cols, _state_dummies(d))
    y = d[outcome].to_numpy(float)
    cl = d[cluster_col].to_numpy()

    if family == "fractional_logit":
        beta, cov, mu = _EQ._frac_logit(y, X, cl)
        scale_factor = float(np.mean(mu * (1.0 - mu)))
        r2 = np.nan
    else:
        beta, cov, r2 = _ols_cluster_cov(X, y, cl)
        scale_factor = 1.0

    ip, ip_rule = interaction_points(d[group])
    i_p, i_x = names.index("poverty_pct"), names.index(ix)
    b_i, se_i = float(beta[i_x]), float(np.sqrt(max(cov[i_x, i_x], 0.0)))
    z_i = b_i / se_i if se_i > 0 else np.nan

    marg = []
    for lab, val in ip.items():
        # d/d poverty = beta_pov + beta_ix * group_share, then scaled to the
        # outcome metric (APE factor for the fractional logit, 1 for OLS).
        g = float(beta[i_p] + b_i * val)
        v = cov[i_p, i_p] + val ** 2 * cov[i_x, i_x] + 2 * val * cov[i_p, i_x]
        se = float(np.sqrt(max(v, 0.0)))
        est, est_se = g * scale_factor, se * scale_factor
        # poverty is the marginal variable here, so the contrast is +10 pp of
        # POVERTY (10 units); only the outcome scale differs by family.
        mult = 100.0 * 10.0 if family == "fractional_logit" else 10.0
        marg.append({"point": lab, "group_share_value": val,
                     "poverty_assoc": mult * est,
                     "ci_low": mult * (est - _ZCRIT * est_se),
                     "ci_high": mult * (est + _ZCRIT * est_se),
                     "p_raw": float(2 * stats.norm.sf(abs(g / se))) if se > 0 else np.nan})
    return {"group": group, "n": int(len(d)),
            "n_counties": int(pd.unique(cl).size),
            "interaction_coef": b_i, "interaction_se": se_i,
            "interaction_p_raw": float(2 * stats.norm.sf(abs(z_i))),
            "evaluation_rule": ip_rule, "marginals": marg,
            "model_family": family, "r2": r2, "cluster": cluster_col}


# =============================================================
# DEPENDENCE STRUCTURE AND ALTERNATIVE COVARIANCE
# =============================================================
def community_dependence_diagnostic() -> tuple[pd.DataFrame, pd.DataFrame]:
    """S44: how CRS rating is grouped, using NFIP policy data ONLY.

    `nfipRatedCommunityNumber` is already in the policy microdata, so the
    community dependence structure is observable without any external file.
    Returns (summary, tract_dominant_community).
    """
    where = sq2_core.in_force_sql(YEAR)
    lo, hi = H9_DISCOUNT_CLASS_MIN, H9_DISCOUNT_CLASS_MAX
    con = duckdb.connect()
    tc = con.execute(f"""
        SELECT censusTract AS fips, nfipRatedCommunityNumber AS cid,
               COUNT(*) AS n,
               COUNT(DISTINCT CASE WHEN {H9_FIELD} BETWEEN {lo} AND {hi}
                                   THEN {H9_FIELD} END) AS n_distinct_class
        FROM read_parquet('{_nfip_path()}')
        WHERE {where} AND nfipRatedCommunityNumber IS NOT NULL
        GROUP BY 1, 2""").df()
    cc = con.execute(f"""
        SELECT nfipRatedCommunityNumber AS cid,
               COUNT(DISTINCT censusTract) AS n_tracts,
               COUNT(DISTINCT SUBSTR(censusTract, 1, 5)) AS n_counties,
               COUNT(DISTINCT {H9_FIELD}) AS n_distinct_class_any
        FROM read_parquet('{_nfip_path()}')
        WHERE {where} AND nfipRatedCommunityNumber IS NOT NULL
        GROUP BY 1""").df()
    con.close()

    tc["fips"] = tc.fips.astype(str).str.split(".").str[0].str.zfill(11)
    tot = tc.groupby("fips")["n"].transform("sum")
    tc["share"] = tc.n / tot
    # DETERMINISTIC TIE-BREAK (fixed 2026-08-19 during the result freeze).
    #
    # The sort key was ["fips", "n"] alone. Where two rated communities in a
    # tract hold the SAME number of policies the order between them was then
    # decided by whichever row DuckDB's parallel GROUP BY happened to emit
    # first, which is not stable across runs. Measured: two consecutive
    # identical runs of this stage produced dominant-community cluster counts
    # of 12,800 and 12,807, moving the `dominant_cid` robustness p-values in
    # the fourth decimal.
    #
    # NO ESTIMAND CHANGES. The dominant community is still the one with the
    # most policies; `cid` only decides which of two EQUALLY dominant
    # communities is named, and the point estimates were identical to 1e-15
    # across runs either way — it is the CLUSTER PARTITION, and therefore the
    # robustness standard error, that moved. A frozen result set has to be
    # reproducible, so the tie is now broken by the community number.
    dom = (tc.sort_values(["fips", "n", "cid"], ascending=[True, False, True],
                          kind="mergesort")
             .groupby("fips", as_index=False).first()
             .rename(columns={"cid": "dominant_cid", "share": "dominant_share"}))
    per_tract = tc.groupby("fips").size()

    # S44 re-verification: is crsClassCode constant within a rated community?
    const = cc.n_distinct_class_any <= 1
    s = pd.DataFrame([{
        "n_tracts_with_community": int(per_tract.size),
        "n_communities": int(cc.cid.nunique()),
        "communities_per_tract_mean": float(per_tract.mean()),
        "communities_per_tract_median": float(per_tract.median()),
        "communities_per_tract_max": int(per_tract.max()),
        "pct_tracts_single_community": float(100.0 * (per_tract == 1).mean()),
        "tracts_per_community_mean": float(cc.n_tracts.mean()),
        "tracts_per_community_median": float(cc.n_tracts.median()),
        "tracts_per_community_max": int(cc.n_tracts.max()),
        "n_communities_crossing_counties": int((cc.n_counties > 1).sum()),
        "pct_communities_crossing_counties": float(100.0 * (cc.n_counties > 1).mean()),
        "dominant_share_mean": float(dom.dominant_share.mean()),
        "pct_dominant_share_gt_50": float(100.0 * (dom.dominant_share > .50).mean()),
        "pct_dominant_share_gt_75": float(100.0 * (dom.dominant_share > .75).mean()),
        "pct_dominant_share_gt_90": float(100.0 * (dom.dominant_share > .90).mean()),
        "pct_dominant_share_gt_99": float(100.0 * (dom.dominant_share > .99).mean()),
        "pct_communities_single_crs_value": float(100.0 * const.mean()),
        "note": ("crsClassCode constancy within rated community is RE-VERIFIED "
                 "here rather than inherited from an earlier diagnostic"),
    }])
    return s, dom[["fips", "dominant_cid", "dominant_share"]]


def _cluster_meat(scores: np.ndarray, groups: np.ndarray) -> np.ndarray:
    sdf = pd.DataFrame(scores)
    sdf["_g"] = groups
    S = sdf.groupby("_g", sort=False).sum().to_numpy()
    return S.T @ S


def refit_covariance(res: dict[str, Any], family: str, d: pd.DataFrame,
                     cluster_col: str) -> dict[str, Any]:
    """Re-estimate ONLY the covariance of a fitted model under another clustering.

    The point estimate is untouched by construction — clustering changes the
    standard error, never the coefficient — and the caller asserts that.
    Supports one-way clustering and Cameron-Gelbach-Miller two-way
    (V_a + V_b - V_ab) when *cluster_col* is a (col_a, col_b) pair.
    """
    X, names = res["_X"], res["_names"]
    dd = res["_d"]
    y = dd[res["_outcome"]].to_numpy(float)
    beta = res["_beta"]

    if family == "fractional_logit":
        eta = np.clip(X @ beta, -30, 30)
        mu = 1.0 / (1.0 + np.exp(-eta))
        W = np.clip(mu * (1 - mu), 1e-9, None)
        bread = np.linalg.inv(X.T @ (X * W[:, None]))
        scores = X * (y - mu)[:, None]
    else:
        resid = y - X @ beta
        bread = np.linalg.inv(X.T @ X)
        scores = X * resid[:, None]

    def one(gcol: str) -> tuple[np.ndarray, int]:
        g = dd[gcol].to_numpy()
        G = int(pd.unique(g).size)
        return bread @ _cluster_meat(scores, g) @ bread * (G / (G - 1)), G

    if isinstance(cluster_col, (tuple, list)):
        a, b = cluster_col
        Va, Ga = one(a)
        Vb, Gb = one(b)
        inter = dd[a].astype(str) + "|" + dd[b].astype(str)
        Gi = int(pd.unique(inter.to_numpy()).size)
        Vi = bread @ _cluster_meat(scores, inter.to_numpy()) @ bread * (Gi / (Gi - 1))
        cov = Va + Vb - Vi
        label = f"two-way {a} x {b} (Cameron-Gelbach-Miller)"
        G = min(Ga, Gb)
        # A two-way sandwich is not guaranteed positive semi-definite in finite
        # samples. Report rather than silently patch.
        psd = bool(np.all(np.linalg.eigvalsh((cov + cov.T) / 2) > -1e-10))
    else:
        cov, G = one(cluster_col)
        label = f"{cluster_col}-clustered"
        psd = True

    i = names.index(res["_focal"])
    se = float(np.sqrt(max(cov[i, i], 0.0)))
    b_ = float(beta[i])
    z = b_ / se if se > 0 else np.nan
    mult = (100.0 * 10.0 * res["ape_mean_variance_factor"]
            if family == "fractional_logit" else 10.0)
    return {"cluster": label, "n_clusters": G, "coef": b_, "se": se,
            "estimate": mult * b_, "ci_low": mult * (b_ - _ZCRIT * se),
            "ci_high": mult * (b_ + _ZCRIT * se),
            "p_raw": float(2 * stats.norm.sf(abs(z))),
            "covariance_psd": psd}
