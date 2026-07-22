"""
Equity regressions: tract poverty rate vs. NFIP insurance metrics (2024).

Question
--------
Do higher-poverty tracts differ systematically in the LEVEL of flood-insurance
they carry? Six tract-level metrics are examined as OUTCOMES of the poverty rate
(equity framing: metric ~ poverty + controls), all for the 2024 analysis year:

    n_policies        policies in force (count)                 -> log1p
    total_coverage    total insured $ (building+contents)       -> log1p
    building_ded      total building-deductible $               -> log1p
    contents_ded      total contents-deductible $               -> log1p
    combined_ded      total deductible $ (building+contents)    -> log1p
    contents_takeup   contents take-up share (n_contents/n_pol) -> percentage points

These are the CUMULATED tract totals (not per-policy means / rates), matching the
Step I3b definitions in 08_CER_CDI_DII_Indicators.py. The dollar/count metrics are
right-skewed over orders of magnitude, so they enter as log1p (a ~proportional
reading of the poverty slope); the take-up share enters in percentage points.

Specifications
--------------
Individual (6x)   transform(metric) ~ poverty_rate + controls        (HC1 robust SE)
Combined (1x)     z(metric) ~ poverty_z : C(metric) + C(metric) + controls
                  pooled over the six standardised metrics, one poverty slope per
                  metric via a poverty x metric interaction, SE clustered by county.
                  A reduced single-slope pooled model reports the AVERAGE poverty
                  effect across the standardised metrics.

The poverty rate is expressed in percentage points (0-100); for the combined model
poverty and each metric are z-standardised so the interaction slopes are comparable
across metrics (metric-SD per poverty-SD).

Controls (tract level, 2024)
----------------------------
State fixed effects        C(state_fips) dummies (reference dropped)
Flood risk (FEMA NRI)      log1p(CFLD_EALT + IFLD_EALT) = NRI Flood Risk Indicator
                           (coastal + inland flood EAL; see 08_NRI.py)
Homeownership              owner_occupied / tenure_total
Mortgage share             with_mortgage / owner_units_total
Tract size / exposure      log1p(POPULATION)  (physical exposure, NOT one of the
                           insurance metrics; n_policies is deliberately NOT used as
                           a control so the totals the user asked for are preserved)

Median household income is intentionally excluded: it is mechanically collinear with
the poverty rate (both derived from the tract income distribution).

INPUT
-----
data/processed/dyn_panel_tract.parquet     per-tract metrics, _y1 = 2024 (from 08_)
data/processed/acs_analysis_2024.parquet   poverty universe + tenure/mortgage (ACS)
data/raw/NRI_Table_CensusTracts.csv        FEMA NRI: POPULATION, CFLD/IFLD flood EAL
data/processed/nfip_sfh_analysis.parquet   NFIP in-force rows (poverty-share illustration take-up)

OUTPUT
------
output/tables/equity_individual_2024.csv        per-metric poverty slope + fit stats
output/tables/equity_individual_coeffs_2024.csv  full coefficients (controls incl.)
output/tables/equity_combined_2024.csv           pooled slopes + std_slope_individual col
output/tables/equity_diagnostic_tests_2024.csv   relevance + assumption tests (below)
output/tables/equity_vif_2024.csv                variance inflation factors
output/tables/equity_robustness_2024.csv         robustness battery (below)
(also prints a descriptive poverty-share illustration to the console — Block 4, no file)

Diagnostic tests (run_assumption_tests, numpy/scipy — statsmodels has no py3.14 wheels)
--------------------------------------------------------------------------------------
Relevance      overall F-test (H0: all slopes 0); the poverty t-test under HC1 and
               county-cluster SE side by side.
Multicollin.   VIF per continuous predictor (= SST/SSR of x_j on all other regressors).
Spatial autoc. within-county (block) Moran's I of the residuals -- a geometry-free proxy
               (no tract polygons in the pipeline; same county-block fallback as 08_).
               If present, county-cluster SE is the remedy; a full spatial-lag/error model
               would need tract geometry.
(HC3, the joint Wald test, Breusch-Pagan and residual skew/kurtosis were dropped as
 redundant on tract data — heteroskedasticity is a given, so robust SE are just used.)

Robustness (run_robustness, all with county-cluster SE)
-------------------------------------------------------
Consistency    pooled interaction slopes carry a std_slope_individual column (= individual
               coef * sd_pov/sd_metric); close values => shared controls harmless.
Extensive marg. any_policy (0/1) LPM on the full universe (load_sample(include_zeros=True));
               plus zero_inclusive intensive-margin runs (uninsured tracts enter at 0) for
               the $/count metrics — take-up is excluded there (undefined without policies).
Selection      those two together show whether conditioning on insured tracts understates
               the poverty gradient.
Spatial        county_fe spec (within-county demeaning instead of state FE).
Measurement    pop_weighted WLS guards against ACS small-tract attenuation.
Functional form frac_logit (Papke-Wooldridge QMLE) for the take-up share — sign/significance
               only; the linear pp model stays the headline.
"""

from __future__ import annotations

import os
import numpy as np
import pandas as pd
import duckdb
from scipy import stats

# ---------------------------------------------------------------------------
# Paths / settings
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROC_DIR = os.path.join(BASE_DIR, "data", "processed")
RAW_DIR  = os.path.join(BASE_DIR, "data", "raw")
TAB_DIR  = os.path.join(BASE_DIR, "output", "tables")
os.makedirs(TAB_DIR, exist_ok=True)

YEAR = 2024

# US territory state FIPS — outside the ACS/NFIP analysis universe.
_TERRITORY_FIPS = {"60", "66", "69", "72", "78"}

# (name, panel column, transform, human label)
METRICS = [
    ("n_policies",      "n_policies_y1",      "log1p", "Policies in force (count)"),
    ("total_coverage",  "cov_sum_y1",         "log1p", "Total coverage ($)"),
    ("building_ded",    "ded_b_sum_y1",       "log1p", "Building deductible ($, total)"),
    ("contents_ded",    "ded_c_sum_y1",       "log1p", "Contents deductible ($, total)"),
    ("combined_ded",    "ded_k_sum_y1",       "log1p", "Combined deductible ($, total)"),
    ("contents_takeup", "share_contents_y1",  "pp",    "Contents take-up (share, pp)"),
]

# Control columns shared by every specification (state FE appended separately).
_CONTROL_COLS = ["owner_share", "mortgage_share", "flood_eal", "log_pop"]

# Shared notation for the regression equations printed at the top of each output block.
# The log1p(.) wrappers are written out explicitly so it is unambiguous which variables are
# transformed: the $/count outcome, flood_EAL and population are logged; poverty (pp),
# owner/mortgage share and take-up (pp) enter in levels.  poverty_i is in percentage points
# (z(.) = the z-standardised version used only by the combined pooled model).
_EQ_CONTROLS = "controls_i = g1*owner_share_i + g2*mortgage_share_i + g3*log1p(flood_EAL_i) + g4*log1p(pop_i)"
_EQ_STATEFE  = "stateFE_i  = sum_s d_s*1[state_i = s]   (reference state dropped)"


def _print_eq_where(controls: bool = True) -> None:
    """Print the shared 'where ...' legend under a printed regression equation, spelling
    out the control block, the state-FE term, and — the point of the whole exercise —
    exactly which variables carry a log1p transform vs. enter in levels."""
    print("  where")
    if controls:
        print(f"    {_EQ_CONTROLS}")
    print(f"    {_EQ_STATEFE}")
    print("  transformed (log1p): the $/count outcome, flood_EAL, population")
    print("  levels (no transform): poverty (pp), owner_share, mortgage_share, take-up (pp)")


# ---------------------------------------------------------------------------
# OLS with sandwich standard errors (numpy/scipy only)
# ---------------------------------------------------------------------------
def ols(y: np.ndarray, X: np.ndarray, names: list[str],
        cluster: np.ndarray | None = None) -> pd.DataFrame:
    """
    OLS of y on X (X must already contain an intercept column if wanted).

    cluster=None  -> HC1 heteroskedasticity-robust covariance.
    cluster given -> cluster-robust covariance (clusters = unique values), with the
                     standard finite-sample factor G/(G-1) * (n-1)/(n-k).

    Returns a tidy DataFrame: term, coef, se, t, p  (plus n, k, r2 as attrs).
    """
    y = np.asarray(y, float)
    X = np.asarray(X, float)
    n, k = X.shape

    XtX = X.T @ X
    try:
        XtX_inv = np.linalg.inv(XtX)
    except np.linalg.LinAlgError:
        XtX_inv = np.linalg.pinv(XtX)
    beta = XtX_inv @ (X.T @ y)
    resid = y - X @ beta

    if cluster is None:
        # HC1
        meat = (X * (resid ** 2)[:, None]).T @ X
        cov = XtX_inv @ meat @ XtX_inv * (n / (n - k))
        df_t = n - k
    else:
        cluster = np.asarray(cluster)
        score = X * resid[:, None]                       # n x k score contributions
        sdf = pd.DataFrame(score)
        sdf["_g"] = cluster
        S = sdf.groupby("_g", sort=False).sum().to_numpy()   # G x k cluster sums
        G = S.shape[0]
        meat = S.T @ S
        adj = (G / (G - 1)) * ((n - 1) / (n - k))
        cov = XtX_inv @ meat @ XtX_inv * adj
        df_t = G - 1

    se = np.sqrt(np.clip(np.diag(cov), 0, None))
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(se > 0, beta / se, np.nan)
    p = 2 * stats.t.sf(np.abs(t), df_t)

    ss_res = float(resid @ resid)
    ss_tot = float(((y - y.mean()) ** 2).sum())
    r2 = 1 - ss_res / ss_tot if ss_tot > 0 else np.nan

    out = pd.DataFrame({"term": names, "coef": beta, "se": se, "t": t, "p": p})
    out.attrs.update(n=n, k=k, r2=r2)
    return out


def _stars(p: float) -> str:
    return "***" if p < 0.01 else "**" if p < 0.05 else "*" if p < 0.10 else ""


# ---------------------------------------------------------------------------
# Load + assemble the tract sample
# ---------------------------------------------------------------------------
def load_sample(include_zeros: bool = False) -> pd.DataFrame:
    """Assemble the tract sample for 2024.

    include_zeros=False (default) -> only INSURED tracts (n_policies_y1 > 0): the main,
    conditional sample used by every headline model.
    include_zeros=True -> the FULL tract universe (all ACS-valid tracts), NFIP metrics
    LEFT-joined and COALESCEd to 0 for uninsured tracts, plus an `any_policy` (0/1) flag.
    Used for the extensive-margin (any-policy) and zero-inclusive intensive-margin
    robustness runs.  contents_takeup is undefined without policies, so it is set to 0
    here and must stay a conditional-only outcome (see run_robustness)."""
    con = duckdb.connect()
    panel = os.path.join(PROC_DIR, "dyn_panel_tract.parquet")
    acs   = os.path.join(PROC_DIR, f"acs_analysis_{YEAR}.parquet")
    nri   = os.path.join(RAW_DIR,  "NRI_Table_CensusTracts.csv")

    # Base on ACS (all tracts) LEFT-joined to the NFIP panel, so uninsured tracts survive
    # with zero metrics; the insured-only sample is just this filtered to any_policy.
    where = "" if include_zeros else "AND COALESCE(p.n_policies_y1, 0) > 0"
    q = f"""
    WITH n AS (
        SELECT lpad(CAST(TRACTFIPS AS VARCHAR), 11, '0') AS fips,
               POPULATION,
               COALESCE(CFLD_EALT, 0) + COALESCE(IFLD_EALT, 0) AS flood_eal_raw
        FROM read_csv_auto('{nri}', SAMPLE_SIZE=-1)
    )
    SELECT
        a.fips11                                        AS fips,
        COALESCE(p.n_policies_y1,     0)                AS n_policies_y1,
        COALESCE(p.cov_sum_y1,        0)                AS cov_sum_y1,
        COALESCE(p.ded_b_sum_y1,      0)                AS ded_b_sum_y1,
        COALESCE(p.ded_c_sum_y1,      0)                AS ded_c_sum_y1,
        COALESCE(p.ded_k_sum_y1,      0)                AS ded_k_sum_y1,
        COALESCE(p.share_contents_y1, 0)                AS share_contents_y1,
        CASE WHEN COALESCE(p.n_policies_y1, 0) > 0 THEN 1 ELSE 0 END AS any_policy,
        a.below_poverty, a.poverty_total,
        a.owner_occupied, a.tenure_total,
        a.with_mortgage, a.owner_units_total,
        n.POPULATION            AS population,
        n.flood_eal_raw         AS flood_eal_raw
    FROM read_parquet('{acs}')       a
    LEFT JOIN read_parquet('{panel}') p ON p.fips11_2020 = a.fips11
    LEFT JOIN n                         ON n.fips        = a.fips11
    WHERE a.poverty_total > 0 AND a.tenure_total > 0 AND a.owner_units_total > 0
      {where}
    """
    df = con.execute(q).df()
    con.close()

    df["state_fips"] = df["fips"].str[:2]
    df = df[~df["state_fips"].isin(_TERRITORY_FIPS)].copy()

    # NRI coverage: count tracts absent from NRI (flood/population would be imputed to 0).
    # In practice every ACS-valid tract is present in NRI, so this is 0.  (The per-column
    # COALESCE(CFLD/IFLD, 0) above is legitimate — a NULL coastal/inland EAL means the
    # tract has no such exposure, an observation, not a missing value.)
    df["nri_missing"] = df["flood_eal_raw"].isna().astype(float)
    _nm = int(df["nri_missing"].sum())
    print(f"  Sample ({'all tracts' if include_zeros else 'insured'}): {len(df):,} tracts; "
          f"NRI missing (flood/pop imputed to 0): {_nm}.")

    # --- outcome transforms ---
    for name, col, kind, _lbl in METRICS:
        if kind == "log1p":
            df[name] = np.log1p(df[col].fillna(0.0).clip(lower=0))
        else:  # share -> percentage points
            df[name] = df[col].astype(float) * 100.0

    # --- key regressor: poverty rate in percentage points ---
    df["poverty_pct"] = 100.0 * df["below_poverty"] / df["poverty_total"]

    # --- controls ---
    df["owner_share"]    = df["owner_occupied"] / df["tenure_total"]
    df["mortgage_share"] = df["with_mortgage"]  / df["owner_units_total"]
    df["flood_eal"]      = np.log1p(df["flood_eal_raw"].fillna(0.0).clip(lower=0))
    df["log_pop"]        = np.log1p(df["population"].fillna(0.0).clip(lower=0))

    df = df.dropna(subset=["poverty_pct"] + _CONTROL_COLS).reset_index(drop=True)
    return df


def _design(df: pd.DataFrame, cols: list[str],
            state_dummies: pd.DataFrame) -> tuple[np.ndarray, list[str]]:
    """Stack an intercept, the named columns, and the state-FE dummy block."""
    base = df[cols].to_numpy(float)
    X = np.column_stack([np.ones(len(df)), base, state_dummies.to_numpy(float)])
    names = ["const"] + cols + list(state_dummies.columns)
    return X, names


# ---------------------------------------------------------------------------
# Individual regressions: metric ~ poverty + controls   (HC1 robust)
# ---------------------------------------------------------------------------
def run_individual(df: pd.DataFrame, state_dummies: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    reg_cols = ["poverty_pct"] + _CONTROL_COLS
    summary_rows, coeff_rows = [], []

    print("\n" + "=" * 78)
    print(f"INDIVIDUAL REGRESSIONS  (metric ~ poverty_rate + controls, {YEAR})")
    print("-" * 78)
    print("Equation  (one OLS per metric; poverty in pp; HC1 robust SE)")
    print("    log1p(metric_i) = b0 + b_pov*poverty_i + controls_i + stateFE_i + e_i   [ $/count metrics ]")
    print("    takeup_i        = b0 + b_pov*poverty_i + controls_i + stateFE_i + e_i   [ contents take-up, pp ]")
    _print_eq_where()
    print("-" * 78)
    print("HC1 robust SE.  Poverty in percentage points.  Effect per +10pp poverty =")
    print("100*(exp(10*coef) - 1) % for log1p outcomes (exact transform), else 10*coef pp.")
    print("=" * 78)

    X, names = _design(df, reg_cols, state_dummies)
    p_idx = names.index("poverty_pct")

    for name, _col, kind, label in METRICS:
        res = ols(df[name].to_numpy(), X, names)          # HC1
        row = res.iloc[p_idx]
        per10 = row["coef"] * 10.0
        eff10 = (np.expm1(per10) * 100.0) if kind == "log1p" else per10  # % or pp
        unit = "% " if kind == "log1p" else "pp"
        print(f"\n{label}")
        print(f"  poverty slope (per +1pp): {row['coef']:+.4f}  "
              f"(SE {row['se']:.4f}, p={row['p']:.3g}){_stars(row['p'])}")
        print(f"  ~ effect per +10pp poverty: {eff10:+.2f} {unit}"
              f"    n={res.attrs['n']:,}  R2={res.attrs['r2']:.3f}")

        summary_rows.append({
            "metric": name, "label": label, "transform": kind,
            "poverty_coef_per_pp": row["coef"], "se": row["se"],
            "t": row["t"], "p": row["p"], "stars": _stars(row["p"]),
            "poverty_coef_per_10pp": per10,
            "effect_per_10pp": eff10, "effect_unit": ("percent" if kind == "log1p" else "pp"),
            "n": res.attrs["n"], "r2": res.attrs["r2"],
        })
        # full coefficients (skip the state-FE dummy block to keep the table readable)
        keep = ~res["term"].str.startswith("state_")
        cr = res[keep].copy()
        cr.insert(0, "metric", name)
        coeff_rows.append(cr)

    summary = pd.DataFrame(summary_rows)
    coeffs  = pd.concat(coeff_rows, ignore_index=True)
    return summary, coeffs


# ---------------------------------------------------------------------------
# Combined pooled model: z(metric) ~ poverty_z x C(metric) + shared controls
# clustered by county
# ---------------------------------------------------------------------------
def _combined_design(df: pd.DataFrame, state_dummies: pd.DataFrame) -> dict:
    """Build the pooled interaction design shared by run_combined (coefficients) and
    collect_combined_diagnostics (per-row fitted/residuals): the six z-standardised
    metrics stacked (n x 6 rows), metric fixed effects, a poverty_z x metric interaction,
    and ONE shared control + state-FE block, clustered by county.  Returning the pieces
    from a single builder keeps the coefficient model and its residual diagnostics from
    ever drifting apart."""
    n = len(df)
    m = len(METRICS)
    metric_names = [nm for nm, *_ in METRICS]

    pov = df["poverty_pct"].to_numpy(float)
    pov_z = (pov - pov.mean()) / pov.std(ddof=0)
    sd_pov = float(pov.std())

    z_by_metric, metric_sd = {}, {}
    for name, *_ in METRICS:
        v = df[name].to_numpy(float)
        metric_sd[name] = float(v.std(ddof=0))
        z_by_metric[name] = (v - v.mean()) / metric_sd[name]

    y = np.concatenate([z_by_metric[nm] for nm in metric_names])
    controls = df[_CONTROL_COLS].to_numpy(float)
    st = state_dummies.to_numpy(float)
    # Cluster by COUNTY: nests the six-rows-per-tract structure AND absorbs the residual
    # spatial autocorrelation the county-block Moran's I flags.
    cluster = np.tile(df["fips"].str[:5].to_numpy(), m)
    metric_row = np.repeat(np.asarray(metric_names), n)   # metric label per stacked row

    md = np.zeros((n * m, m))                 # metric dummies (own intercept per metric)
    pv = np.zeros((n * m, m))                 # poverty_z x metric interaction
    for j in range(m):
        md[j * n:(j + 1) * n, j] = 1.0
        pv[j * n:(j + 1) * n, j] = pov_z
    ctrl_stack = np.tile(controls, (m, 1))
    st_stack   = np.tile(st, (m, 1))
    X = np.column_stack([md, pv, ctrl_stack, st_stack])
    names = ([f"FE[{nm}]" for nm in metric_names]
             + [f"poverty_z:{nm}" for nm in metric_names]
             + _CONTROL_COLS + list(state_dummies.columns))
    return {"y": y, "X": X, "names": names, "md": md, "pv": pv, "pov_z": pov_z,
            "ctrl_stack": ctrl_stack, "st_stack": st_stack, "cluster": cluster,
            "metric_row": metric_row, "metric_names": metric_names,
            "sd_pov": sd_pov, "metric_sd": metric_sd, "n": n, "m": m}


def run_combined(df: pd.DataFrame, state_dummies: pd.DataFrame,
                 summary: pd.DataFrame) -> pd.DataFrame:
    """Pooled model over the six z-standardised metrics: metric FE + a per-metric poverty
    interaction, but ONE shared control/state-FE vector (parsimony + a single joint
    county-cluster covariance across metrics, plus the average slope).  Because the
    controls are shared rather than metric-specific, the interaction slopes can differ
    from the individually-fit models; to document that, each interaction row also carries
    `std_slope_individual` = individual coef_per_pp * sd(poverty)/sd(metric).  If the two
    columns are close, the shared-control simplification is harmless; if not, it signals
    the controls would need to be interacted with the metric too."""
    D = _combined_design(df, state_dummies)
    y, X, names = D["y"], D["X"], D["names"]
    metric_names = D["metric_names"]
    sd_pov, metric_sd = D["sd_pov"], D["metric_sd"]
    res = ols(y, X, names, cluster=D["cluster"])

    smry = summary.set_index("metric")
    print("\n" + "=" * 78)
    print(f"COMBINED POOLED MODEL  (z-metric ~ poverty_z x C(metric) + shared controls, {YEAR})")
    print("-" * 78)
    print("Equation  (pooled over the six z-standardised metrics m; SE clustered by county)")
    print("    z(y_im) = sum_m a_m*1[m] + sum_m b_m*( z(poverty_i)*1[m] ) + controls_i + stateFE_i + e_im")
    print("      y_im = the per-metric outcome above (log1p for $/count, pp for take-up)")
    print("      z(.) = standardised (mean 0, sd 1);  b_m = per-metric poverty slope")
    print("      reduced 'average' model: sum_m b_m*( z(poverty)*1[m] )  ->  a single b*z(poverty)")
    _print_eq_where()
    print("-" * 78)
    print("Slopes in metric-SD per +1 SD poverty; SE clustered by county.  'indiv' =")
    print("individually-fit standardised slope (consistency check).")
    print("=" * 78)
    comb_rows = []
    for nm in metric_names:
        r = res[res["term"] == f"poverty_z:{nm}"].iloc[0]
        std_ind = float(smry.loc[nm, "poverty_coef_per_pp"]) * sd_pov / metric_sd[nm]
        print(f"  {nm:16s} pooled {r['coef']:+.4f} (SE {r['se']:.4f}, p={r['p']:.2g})"
              f"{_stars(r['p'])}  | indiv {std_ind:+.4f}  (diff {r['coef'] - std_ind:+.4f})")
        comb_rows.append({"model": "interaction", "metric": nm,
                          "poverty_slope_sd": float(r["coef"]), "se": float(r["se"]),
                          "t": float(r["t"]), "p": float(r["p"]), "stars": _stars(r["p"]),
                          "std_slope_individual": std_ind})

    # Reduced single-slope model -> average standardised poverty effect.
    X2 = np.column_stack([D["md"], np.tile(D["pov_z"], D["m"])[:, None],
                          D["ctrl_stack"], D["st_stack"]])
    names2 = ([f"FE[{nm}]" for nm in metric_names] + ["poverty_z"]
              + _CONTROL_COLS + list(state_dummies.columns))
    ra = ols(y, X2, names2, cluster=D["cluster"])
    ra = ra[ra["term"] == "poverty_z"].iloc[0]
    print("-" * 78)
    print(f"  AVERAGE effect   {ra['coef']:+.4f}  (SE {ra['se']:.4f}, p={ra['p']:.2g}){_stars(ra['p'])}")
    comb_rows.append({"model": "average", "metric": "ALL", "poverty_slope_sd": float(ra["coef"]),
                      "se": float(ra["se"]), "t": float(ra["t"]), "p": float(ra["p"]),
                      "stars": _stars(ra["p"]), "std_slope_individual": np.nan})
    return pd.DataFrame(comb_rows)


def collect_combined_diagnostics(df: pd.DataFrame, state_dummies: pd.DataFrame) -> pd.DataFrame:
    """Per-row fitted values and residuals of the pooled interaction model, for the
    combined Tukey-Anscombe (residual-vs-fitted) figure in 15_figures.py.  The model
    stacks the six z-standardised metrics (n x 6 rows), so both fitted and residuals are
    on the standardised (SD) scale and are directly comparable across metrics.  std_resid
    divides by the pooled residual SD (a cheap standardisation; a TA plot needs the raw
    residual scale, the leverage-based studentisation is unnecessary here)."""
    D = _combined_design(df, state_dummies)
    beta, resid, _ = _fit_ols(D["y"], D["X"])
    fitted = D["X"] @ beta
    n_rows, k = D["X"].shape
    s = float(np.sqrt((resid @ resid) / (n_rows - k)))
    return pd.DataFrame({
        "metric": D["metric_row"],
        "poverty_z": np.tile(D["pov_z"], D["m"]),
        "z_outcome": D["y"],
        "fitted": fitted,
        "resid": resid,
        "std_resid": resid / s if s > 0 else resid,
    })


# ---------------------------------------------------------------------------
# Per-observation regression diagnostics (for the figure suite in 15_figures.py)
# ---------------------------------------------------------------------------
def collect_diagnostics(df: pd.DataFrame, state_dummies: pd.DataFrame) -> pd.DataFrame:
    """
    For each individual model (metric ~ poverty + controls, same design matrix X),
    return one long table with the per-tract quantities the diagnostic plots need:
    fitted, residual, internally-studentised residual, leverage (hat diagonal),
    Cook's distance, and the poverty partial residual (resid + b_pov * poverty) for
    a component-plus-residual / added-variable view.

    The design X is identical across the six metrics (only y changes), so the hat
    matrix and its leverage diagonal are computed once.
    """
    reg_cols = ["poverty_pct"] + _CONTROL_COLS
    X, names = _design(df, reg_cols, state_dummies)
    n, k = X.shape
    try:
        XtX_inv = np.linalg.inv(X.T @ X)
    except np.linalg.LinAlgError:
        XtX_inv = np.linalg.pinv(X.T @ X)

    # leverage h_i = diag(X (X'X)^-1 X'); 1 - h bounded away from 0 for safety.
    lev = np.einsum("ij,ij->i", X @ XtX_inv, X)
    one_minus_h = np.clip(1.0 - lev, 1e-12, None)

    p_idx = names.index("poverty_pct")
    pov = df["poverty_pct"].to_numpy(float)
    fips = df["fips"].to_numpy()

    frames = []
    for name, _col, kind, label in METRICS:
        y = df[name].to_numpy(float)             # regression outcome (log1p $/count, or pp)
        y_raw = df[_col].to_numpy(float)         # untransformed metric (raw $/count/share)
        beta = XtX_inv @ (X.T @ y)
        fitted = X @ beta
        resid = y - fitted
        s = np.sqrt((resid @ resid) / (n - k))
        std_resid = resid / (s * np.sqrt(one_minus_h))
        cooks = (std_resid ** 2 / k) * (lev / one_minus_h)
        partial = resid + beta[p_idx] * pov
        frames.append(pd.DataFrame({
            "metric": name, "label": label, "transform": kind,
            "fips": fips, "poverty_pct": pov,
            "y_outcome": y, "y_raw": y_raw,
            "fitted": fitted, "resid": resid, "std_resid": std_resid,
            "leverage": lev, "cooks_d": cooks, "partial_resid": partial,
            "poverty_beta": beta[p_idx], "n_obs": n, "k_params": k,
        }))
    return pd.concat(frames, ignore_index=True)


# ---------------------------------------------------------------------------
# Assumption & relevance tests (numpy/scipy — statsmodels has no py3.14 wheels)
# ---------------------------------------------------------------------------
def _fit_ols(y: np.ndarray, X: np.ndarray):
    XtX = X.T @ X
    try:
        XtX_inv = np.linalg.inv(XtX)
    except np.linalg.LinAlgError:
        XtX_inv = np.linalg.pinv(XtX)
    beta = XtX_inv @ (X.T @ y)
    resid = y - X @ beta
    return beta, resid, XtX_inv


def _cov_sandwich(X, resid, XtX_inv, kind, lev=None, cluster=None):
    """Return (covariance matrix, t-distribution dof) for one of:
    'classical' (homoskedastic), 'HC1', 'HC3', or cluster-robust (cluster given)."""
    n, k = X.shape
    if cluster is not None:
        sdf = pd.DataFrame(X * resid[:, None]); sdf["_g"] = cluster
        S = sdf.groupby("_g", sort=False).sum().to_numpy()
        G = S.shape[0]
        adj = (G / (G - 1)) * ((n - 1) / (n - k))
        return XtX_inv @ (S.T @ S) @ XtX_inv * adj, G - 1
    if kind == "classical":
        return XtX_inv * ((resid @ resid) / (n - k)), n - k
    if kind == "HC1":
        meat = (X * (resid ** 2)[:, None]).T @ X * (n / (n - k))
    elif kind == "HC3":
        w = (resid / np.clip(1.0 - lev, 1e-12, None)) ** 2
        meat = (X * w[:, None]).T @ X
    else:
        raise ValueError(kind)
    return XtX_inv @ meat @ XtX_inv, n - k


def _vif(X, names, targets):
    """Variance inflation factor VIF_j = 1/(1-R^2_j) for each continuous predictor,
    regressed on the intercept + every OTHER column of the design (state FE included)."""
    out = {}
    for t in targets:
        j = names.index(t)
        xj = X[:, j]
        _, r, _ = _fit_ols(xj, np.delete(X, j, axis=1))
        sst = float(((xj - xj.mean()) ** 2).sum())
        ssr = float(r @ r)
        # VIF = 1/(1 - R^2) = SST/SSR (the aux regression keeps the intercept, so the
        # centred SST is the right total sum of squares).
        out[t] = sst / ssr if ssr > 0 else np.nan
    return out


def _morans_i_block(resid: np.ndarray, county: np.ndarray):
    """Within-county (block) Moran's I of the residuals — a geometry-free proxy for
    spatial autocorrelation (the pipeline carries no tract polygons).  Weights are
    row-standardised co-membership: w_ij = 1/(m_c - 1) for tracts i != j in county c.
    Returns (I, E[I], z, p) under the normality assumption.  z'Wz uses the closed form
    (sum_c z_c)^2 - sum_c z_c^2 per county so it stays O(n).

    Note: single-tract counties ("islands") have no neighbours; they still enter the
    denominator z'z but contribute nothing to z'Wz, which mildly deflates I toward 0
    (i.e. this proxy is conservative).  The strict convention would drop islands; here
    they are kept so the statistic uses the full residual vector."""
    z = resid - resid.mean()
    g = pd.DataFrame({"c": county, "z": z, "z2": z ** 2}).groupby("c").agg(
        zsum=("z", "sum"), z2sum=("z2", "sum"), m=("z", "size"))
    mult = g["m"] >= 2
    mc = g.loc[mult, "m"].to_numpy(float)
    cross = float(((g.loc[mult, "zsum"] ** 2 - g.loc[mult, "z2sum"]) / (mc - 1)).sum())
    z2_tot = float((z ** 2).sum())
    n = len(z)
    S0 = float(mc.sum())
    if S0 == 0 or z2_tot == 0:
        return np.nan, np.nan, np.nan, np.nan
    I = (n / S0) * (cross / z2_tot)
    E = -1.0 / (n - 1)
    S1 = 2.0 * float((mc / (mc - 1)).sum())          # symmetric block weights
    S2 = 4.0 * S0
    var = (n ** 2 * S1 - n * S2 + 3 * S0 ** 2) / ((n ** 2 - 1) * S0 ** 2) - E ** 2
    zsc = (I - E) / np.sqrt(var) if var > 0 else np.nan
    p = 2 * stats.norm.sf(abs(zsc)) if np.isfinite(zsc) else np.nan
    return I, E, zsc, p


def run_assumption_tests(df: pd.DataFrame, state_dummies: pd.DataFrame):
    """Per individual model: overall F-test (relevance), the poverty slope under HC1 and
    county-cluster SE, and block Moran's I on the residuals.  VIF is computed once (the
    design X is shared).  Returns (tests_df, vif_df).

    Trimmed on purpose: HC3, the joint Wald test, Breusch-Pagan and residual skew/kurtosis
    were dropped — on tract data heteroskedasticity is a given (so we just use robust SE),
    HC3 barely moves from HC1 at this n, and the paper reports HC1 + county-cluster only."""
    reg_cols = ["poverty_pct"] + _CONTROL_COLS
    X, names = _design(df, reg_cols, state_dummies)
    n, k = X.shape
    XtX_inv = np.linalg.pinv(X.T @ X)
    p_idx = names.index("poverty_pct")
    county = df["fips"].str[:5].to_numpy()

    vif = _vif(X, names, reg_cols)
    vif_df = pd.DataFrame({"predictor": list(vif), "vif": list(vif.values())})

    print("\n" + "=" * 78)
    print(f"ASSUMPTION & RELEVANCE TESTS  ({YEAR})   n={n:,}  k={k}  "
          f"clusters(county)={pd.unique(county).size:,}")
    print("-" * 78)
    print("Tested model (same as the individual regressions, per metric):")
    print("    log1p(metric_i) = b0 + b_pov*poverty_i + controls_i + stateFE_i + e_i   [ $/count ]")
    print("    takeup_i        = b0 + b_pov*poverty_i + controls_i + stateFE_i + e_i   [ take-up, pp ]")
    _print_eq_where()
    print("=" * 78)

    rows = []
    for name, _col, _kind, label in METRICS:
        y = df[name].to_numpy(float)
        beta, resid, _ = _fit_ols(y, X)

        # --- overall relevance ---
        sst = float(((y - y.mean()) ** 2).sum())
        ssr = float(resid @ resid)
        r2 = 1 - ssr / sst
        adj = 1 - (1 - r2) * (n - 1) / (n - k)
        F = (r2 / (k - 1)) / ((1 - r2) / (n - k))
        pF = float(stats.f.sf(F, k - 1, n - k))

        # --- poverty slope under HC1 and county-cluster SE (the two the paper reports) ---
        b = beta[p_idx]
        se = {}
        for kk, cl in [("HC1", None), ("cluster", county)]:
            cov, dof = _cov_sandwich(X, resid, XtX_inv, kk if cl is None else "cluster",
                                     cluster=cl)
            s = np.sqrt(max(cov[p_idx, p_idx], 0.0))
            se[kk] = (s, b / s if s > 0 else np.nan, 2 * stats.t.sf(abs(b / s), dof))

        # --- spatial autocorrelation of residuals ---
        mI, mE, mz, mp = _morans_i_block(resid, county)

        print(f"\n{label}")
        print(f"  Overall F({k-1},{n-k}) = {F:,.1f}, p={pF:.1e}   R2={r2:.3f}  adjR2={adj:.3f}")
        print(f"  Poverty slope {b:+.4f}:  t/p  HC1 {se['HC1'][1]:6.2f}/{se['HC1'][2]:.1e}"
              f" | county-cluster {se['cluster'][1]:6.2f}/{se['cluster'][2]:.1e}")
        print(f"  Moran's I(resid, county-block) = {mI:+.4f}, z={mz:,.1f}, p={mp:.1e}"
              f" {'[spatial dep. -> county-cluster SE]' if np.isfinite(mp) and mp < 0.05 else ''}")

        rows.append({
            "metric": name, "label": label, "n": n, "k": k, "r2": r2, "adj_r2": adj,
            "F_overall": F, "F_df1": k - 1, "F_df2": n - k, "F_p": pF,
            "poverty_coef": b,
            "se_hc1": se["HC1"][0], "t_hc1": se["HC1"][1], "p_hc1": se["HC1"][2],
            "se_cluster_county": se["cluster"][0], "t_cluster": se["cluster"][1], "p_cluster": se["cluster"][2],
            "moran_I": mI, "moran_E": mE, "moran_z": mz, "moran_p": mp,
        })

    print("\nVariance inflation factors (continuous predictors):")
    for _, r in vif_df.iterrows():
        print(f"  {r['predictor']:16s} VIF = {r['vif']:.2f}")
    print("  (VIF < 5 uncritical, > 10 problematic.)")

    return pd.DataFrame(rows), vif_df


# ---------------------------------------------------------------------------
# Robustness: extensive margin, zero-inclusive, county FE, weighting, frac. logit
# ---------------------------------------------------------------------------
def _cluster_slope(y, X, p_idx, cluster):
    """OLS poverty slope with county-cluster-robust SE.  Returns (coef, se, t, p, n)."""
    beta, resid, XtX_inv = _fit_ols(y, X)
    cov, dof = _cov_sandwich(X, resid, XtX_inv, "cluster", cluster=cluster)
    b = float(beta[p_idx]); se = float(np.sqrt(max(cov[p_idx, p_idx], 0.0)))
    t = b / se if se > 0 else np.nan
    return b, se, t, float(2 * stats.t.sf(abs(t), dof)), len(y)


def _demean_by_group(mat: np.ndarray, group: np.ndarray) -> np.ndarray:
    """Subtract the group mean from every column (within transformation for FE)."""
    d = pd.DataFrame(mat)
    return (d - d.groupby(group).transform("mean")).to_numpy(float)


def _frac_logit(y, X, cluster):
    """Papke-Wooldridge fractional logit (Bernoulli QMLE, logit mean) via IRLS.
    Returns (beta, cluster-robust cov, fitted mu)."""
    k = X.shape[1]
    beta = np.zeros(k)
    for _ in range(100):
        eta = np.clip(X @ beta, -30, 30)
        mu = 1.0 / (1.0 + np.exp(-eta))
        W = np.clip(mu * (1 - mu), 1e-9, None)
        A = X.T @ (X * W[:, None])
        rhs = X.T @ (W * eta + (y - mu))          # X'W z, with z = eta + (y-mu)/W
        beta_new = np.linalg.solve(A, rhs)
        if np.max(np.abs(beta_new - beta)) < 1e-9:
            beta = beta_new
            break
        beta = beta_new
    eta = np.clip(X @ beta, -30, 30); mu = 1.0 / (1.0 + np.exp(-eta))
    W = np.clip(mu * (1 - mu), 1e-9, None)
    bread = np.linalg.inv(X.T @ (X * W[:, None]))
    sdf = pd.DataFrame(X * (y - mu)[:, None]); sdf["_g"] = cluster
    S = sdf.groupby("_g", sort=False).sum().to_numpy()
    G = S.shape[0]
    cov = bread @ (S.T @ S) @ bread * (G / (G - 1))
    return beta, cov, mu


def run_robustness(df: pd.DataFrame, state_dummies: pd.DataFrame) -> pd.DataFrame:
    """Robustness battery, all with county-cluster SE:
      baseline        state FE, insured tracts (= main spec, cluster SE)
      county_fe       county FE (within) instead of state FE — absorbs spatial structure
      pop_weighted    population-weighted WLS — guards against ACS small-tract attenuation
      zero_inclusive  full tract universe with zeros for uninsured tracts (extensive+
                      intensive combined) — the $/count metrics only
      extensive_lpm   any-policy (0/1) LPM on the universe — pure extensive margin
      frac_logit      Papke-Wooldridge fractional logit for the take-up share
    """
    cols = ["poverty_pct"] + _CONTROL_COLS
    county = df["fips"].str[:5].to_numpy()

    def _row(spec, metric, kind, res, note=""):
        b, se, t, p, nn = res
        return {"spec": spec, "metric": metric, "transform": kind, "poverty_coef": b,
                "se": se, "t": t, "p": p, "n": nn, "note": note}

    rows = []
    print("\n" + "=" * 78)
    print(f"ROBUSTNESS ({YEAR}) - poverty slope across specifications, county-cluster SE")
    print("-" * 78)
    print("Equations by specification (all with county-cluster SE):")
    print("    baseline       log1p(metric_i) = b0 + b_pov*poverty_i + controls_i + stateFE_i + e_i   (insured)")
    print("    zero_inclusive same equation on ALL ACS tracts (uninsured enter at metric = 0; $/count only)")
    print("    county_fe      log1p(metric_i) = b_pov*poverty_i + controls_i + countyFE_i + e_i   (within-county demeaned)")
    print("    pop_weighted   baseline equation, WLS with weights = sqrt(population_i)")
    print("    extensive_lpm  1[any_policy_i] = b0 + b_pov*poverty_i + controls_i + stateFE_i + e_i   (universe)")
    print("    frac_logit     take-up_i = Lambda( b0 + b_pov*poverty_i + controls_i + stateFE_i )   (Lambda = logistic CDF)")
    print("      (take-up specs use take-up in pp as the outcome, not log1p; take-up has no zero_inclusive run)")
    _print_eq_where()
    print("=" * 78)

    # --- conditional-sample specifications (insured tracts) ---
    X_s, names_s = _design(df, cols, state_dummies)
    p_s = names_s.index("poverty_pct")
    Md = _demean_by_group(df[cols].to_numpy(float), county)          # within-county design
    sw = np.sqrt(df["population"].clip(lower=1.0).to_numpy(float))   # WLS weights
    for name, _c, kind, _label in METRICS:
        y = df[name].to_numpy(float)
        rows.append(_row("baseline",     name, kind, _cluster_slope(y, X_s, p_s, county)))
        yd = _demean_by_group(y.reshape(-1, 1), county).ravel()
        rows.append(_row("county_fe",    name, kind, _cluster_slope(yd, Md, 0, county)))
        rows.append(_row("pop_weighted", name, kind, _cluster_slope(y * sw, X_s * sw[:, None], p_s, county)))

    # --- universe specifications (all ACS-valid tracts, zeros for uninsured) ---
    du = load_sample(include_zeros=True)
    cu = du["fips"].str[:5].to_numpy()
    sd_u = pd.get_dummies(du["state_fips"], prefix="state", drop_first=True)
    Xu, names_u = _design(du, cols, sd_u)
    pu = names_u.index("poverty_pct")
    n_ins = int(du["any_policy"].sum())
    print(f"  Universe: {len(du):,} tracts, {n_ins:,} insured "
          f"({100*n_ins/len(du):.1f}%), {len(du)-n_ins:,} uninsured.")
    for name, _c, kind, _label in METRICS:
        if name == "contents_takeup":
            continue                                                 # a share needs policies
        rows.append(_row("zero_inclusive", name, kind, _cluster_slope(du[name].to_numpy(float), Xu, pu, cu)))
    rows.append(_row("extensive_lpm", "any_policy", "pp",
                     _cluster_slope(du["any_policy"].to_numpy(float) * 100.0, Xu, pu, cu),
                     "prob(any policy), pp per +1pp poverty"))

    # --- fractional logit for contents take-up (insured sample) ---
    yf = df["share_contents_y1"].astype(float).to_numpy()
    beta_f, cov_f, mu_f = _frac_logit(yf, X_s, county)
    ape = float(beta_f[p_s] * np.mean(mu_f * (1 - mu_f)) * 100.0)     # pp of share per +1pp
    se_b = float(np.sqrt(max(cov_f[p_s, p_s], 0.0)))
    t_b = beta_f[p_s] / se_b if se_b > 0 else np.nan
    p_b = float(2 * stats.norm.sf(abs(t_b)))
    rows.append({"spec": "frac_logit", "metric": "contents_takeup", "transform": "logit",
                 "poverty_coef": float(beta_f[p_s]), "se": se_b, "t": t_b, "p": p_b,
                 "n": len(yf), "note": f"APE {ape:+.3f} pp/pp"})

    out = pd.DataFrame(rows)
    _sh = {"n_policies": "npol", "total_coverage": "cover", "building_ded": "bded",
           "contents_ded": "cded", "combined_ded": "kded", "contents_takeup": "take"}
    for spec in ["baseline", "county_fe", "pop_weighted", "zero_inclusive"]:
        sub = out[out["spec"] == spec]
        vals = "  ".join(f"{_sh.get(mm, mm)}:{cc:+.4f}"
                         for mm, cc in zip(sub["metric"], sub["poverty_coef"]))
        print(f"  {spec:15s} {vals}")
    _lpm = out[out["spec"] == "extensive_lpm"].iloc[0]
    _fl = out[out["spec"] == "frac_logit"].iloc[0]
    print(f"  extensive_lpm   prob(any policy): {float(_lpm['poverty_coef']):+.4f} pp/pp "
          f"(p={float(_lpm['p']):.1e}){_stars(float(_lpm['p']))}")
    print(f"  frac_logit      take-up: logit beta {float(_fl['poverty_coef']):+.4f} "
          f"(p={float(_fl['p']):.1e}){_stars(float(_fl['p']))}, {_fl['note']}")
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# Poverty-share illustration (descriptive companion; migrated from
# 16_illustration.py Block 4). Console tables only — nothing here feeds the
# regressions above; it turns the equity framing into concrete numbers.
# ---------------------------------------------------------------------------
TOP_N_POV = 20
MIN_POV_UNIVERSE = 500  # floor on poverty_total for the robust extremes / top list


def load_poverty_universe() -> pd.DataFrame:
    """One row per ACS-valid census tract (poverty_total > 0, territories dropped):
    poverty share, NFIP policy count (pooled analysis file, 0 if none observed), and
    NRI flood EAL (present for every tract, so never imputed). Adds a national flood
    percentile for context."""
    acs_path  = os.path.join(PROC_DIR, f"acs_analysis_{YEAR}.parquet").replace("\\", "/")
    nri_path  = os.path.join(RAW_DIR, "NRI_Table_CensusTracts.csv").replace("\\", "/")
    nfip_path = os.path.join(PROC_DIR, "nfip_sfh_analysis.parquet").replace("\\", "/")
    territories = tuple(sorted(_TERRITORY_FIPS))   # SQL IN-list needs a tuple, not a set
    con = duckdb.connect()
    try:
        df = con.execute(f"""
            WITH nri AS (
                SELECT lpad(CAST(TRACTFIPS AS VARCHAR), 11, '0') AS fips,
                       COALESCE(CFLD_EALT, 0) + COALESCE(IFLD_EALT, 0) AS flood_eal
                FROM read_csv_auto('{nri_path}', SAMPLE_SIZE=-1)
            ),
            nfip AS (
                SELECT lpad(CAST(censusTract AS VARCHAR), 11, '0') AS fips,
                       COUNT(*) AS n_policies
                FROM read_parquet('{nfip_path}')
                WHERE censusTract IS NOT NULL
                GROUP BY 1
            )
            SELECT a.fips11                                   AS censusTract,
                   substr(a.fips11, 1, 2)                     AS state_fips,
                   a.below_poverty, a.poverty_total,
                   100.0 * a.below_poverty / a.poverty_total  AS poverty_pct,
                   COALESCE(f.n_policies, 0)                  AS n_policies,
                   r.flood_eal
            FROM read_parquet('{acs_path}') a
            LEFT JOIN nfip f ON f.fips = a.fips11
            LEFT JOIN nri  r ON r.fips = a.fips11
            WHERE a.poverty_total > 0
              AND substr(a.fips11, 1, 2) NOT IN {territories}
        """).df()
    finally:
        con.close()
    df["flood_pctl"] = df["flood_eal"].rank(pct=True) * 100.0
    return df


def _fmt_pov_table(df: pd.DataFrame) -> str:
    """Format the poverty top-list table (percent / dollar / percentile columns)."""
    show = df.copy()
    show["poverty_pct"]   = show["poverty_pct"].map(lambda v: f"{v:.1f}%")
    show["poverty_total"] = show["poverty_total"].map(lambda v: f"{v:,.0f}")
    show["n_policies"]    = show["n_policies"].map(lambda v: f"{v:,.0f}")
    show["flood_eal"]     = show["flood_eal"].map(lambda v: f"${v:,.0f}")
    show["flood_pctl"]    = show["flood_pctl"].map(lambda v: f"p{v:.0f}")
    return show[["censusTract", "state_fips", "poverty_pct", "poverty_total",
                 "n_policies", "flood_eal", "flood_pctl"]].to_string(index=False)


def report_poverty_illustration() -> None:
    """Descriptive poverty-share illustration (console tables): the tract poverty-share
    distribution, the 20 poorest tracts (poverty_total floored), what they share (NFIP
    take-up, NRI flood risk), and how many tracts are jointly high-poverty +
    high-flood-risk + uninsured. Migrated from 16_illustration.py (Block 4)."""
    pov = load_poverty_universe()
    robust = pov[pov["poverty_total"] >= MIN_POV_UNIVERSE]

    # --- distribution of the poverty share ---
    print(f"\n{'=' * 70}\nPOVERTY-SHARE ILLUSTRATION — across census tracts ({YEAR})\n{'=' * 70}")
    print(f"Universe: {len(pov):,} tracts (poverty_total > 0, territories excluded). "
          f"Flood risk present for all (NRI missing: {int(pov['flood_eal'].isna().sum())}).")
    q = pov["poverty_pct"].quantile([0.01, 0.25, 0.50, 0.75, 0.99])
    print(f"  poverty share: min {pov['poverty_pct'].min():.1f}%  "
          f"p1 {q[0.01]:.1f}%  p25 {q[0.25]:.1f}%  median {q[0.50]:.1f}%  "
          f"p75 {q[0.75]:.1f}%  p99 {q[0.99]:.1f}%  max {pov['poverty_pct'].max():.1f}%")
    print(f"  tracts at 0% poverty: {int((pov['poverty_pct'] == 0).sum()):,}; "
          f"tracts at >=95% poverty: {int((pov['poverty_pct'] >= 95).sum()):,} "
          f"(all on tiny poverty_total — see floor below).")
    hi = robust.nlargest(1, "poverty_pct").iloc[0]
    lo = robust.nsmallest(1, "poverty_pct").iloc[0]
    print(f"  With a poverty_total >= {MIN_POV_UNIVERSE} floor ({len(robust):,} tracts): "
          f"highest {hi['poverty_pct']:.1f}% ({hi['censusTract']}), "
          f"lowest {lo['poverty_pct']:.1f}% ({lo['censusTract']}).")

    # --- the 20 poorest tracts ---
    top = robust.nlargest(TOP_N_POV, "poverty_pct")
    print(f"\n{'=' * 70}\nThe {TOP_N_POV} census tracts with the HIGHEST poverty share "
          f"(poverty_total >= {MIN_POV_UNIVERSE})\n{'=' * 70}")
    print("flood_pctl = tract's percentile in the national flood-EAL distribution.")
    print(_fmt_pov_table(top))

    # --- what do the 20 poorest tracts have in common? ---
    n_with_pol = int((top["n_policies"] > 0).sum())
    fld_hi_cut = pov["flood_eal"].quantile(2.0 / 3.0)
    n_fld_hi = int((top["flood_eal"] >= fld_hi_cut).sum())
    states = top["state_fips"].value_counts()
    print(f"\n{'-' * 70}\nWhat the {TOP_N_POV} poorest tracts have in common\n{'-' * 70}")
    print(f"  NFIP take-up: {n_with_pol}/{TOP_N_POV} have ANY policy observed "
          f"(median policies {top['n_policies'].median():.0f}); "
          f"{TOP_N_POV - n_with_pol}/{TOP_N_POV} carry NONE.")
    print(f"  Flood risk: median flood EAL ${top['flood_eal'].median():,.0f} "
          f"(national median ${pov['flood_eal'].median():,.0f}); "
          f"median national flood percentile p{top['flood_pctl'].median():.0f}; "
          f"{n_fld_hi}/{TOP_N_POV} in the top flood-risk tercile.")
    print(f"  Geography: spread over {top['state_fips'].nunique()} states; "
          f"most-represented state FIPS "
          f"{', '.join(f'{s}({n})' for s, n in states.head(3).items())}.")
    print("  Read: the poorest tracts face real flood exposure yet are almost entirely "
          "UNINSURED — a coverage gap concentrated exactly where affordability bites.")

    # --- jointly high-poverty, high-flood-risk, and uninsured ---
    pov_hi_cut = pov["poverty_pct"].quantile(2.0 / 3.0)
    hi_pov = pov["poverty_pct"] >= pov_hi_cut
    hi_fld = pov["flood_eal"] >= fld_hi_cut
    no_pol = pov["n_policies"] == 0
    gap = int((hi_pov & hi_fld & no_pol).sum())
    both = int((hi_pov & hi_fld).sum())
    print(f"\n{'-' * 70}\nHigh poverty x high flood risk x NO NFIP policy (top terciles)\n{'-' * 70}")
    print(f"  Tercile cutoffs: poverty share >= {pov_hi_cut:.1f}%, "
          f"flood EAL >= ${fld_hi_cut:,.0f}.")
    print(f"  High-poverty AND high-flood-risk tracts: {both:,}.")
    print(f"  ...of which NO NFIP policy is observed: {gap:,} "
          f"({100 * gap / both:.1f}% of that set, "
          f"{100 * gap / len(pov):.1f}% of all {len(pov):,} tracts).")
    print(f"  Yes — {gap:,} tracts are simultaneously among the poorest third, the "
          "highest flood-risk third, and entirely uninsured.")


def main():
    df = load_sample()
    print(f"Analysis sample: {len(df):,} tracts (year {YEAR}, >=1 policy, "
          f"valid poverty + controls, territories excluded).")
    print(f"Poverty rate: mean {df['poverty_pct'].mean():.1f}pp, "
          f"median {df['poverty_pct'].median():.1f}pp, "
          f"sd {df['poverty_pct'].std():.1f}pp.")

    # State FE dummies (drop first as reference), shared by all models.
    state_dummies = pd.get_dummies(df["state_fips"], prefix="state", drop_first=True)

    summary, coeffs = run_individual(df, state_dummies)
    combined = run_combined(df, state_dummies, summary)   # carries the consistency column
    diagnostics = collect_diagnostics(df, state_dummies)
    combined_diag = collect_combined_diagnostics(df, state_dummies)
    tests, vif = run_assumption_tests(df, state_dummies)
    robustness = run_robustness(df, state_dummies)

    # Influence summary (reported as text, not a figure): leverage is uniformly ~k/n
    # because the design is dominated by state FE, and no single tract is influential
    # (max Cook's D << 0.5 everywhere).  See 15_figures.py — the leverage/Cook's panel was
    # dropped in favour of this printed number.
    _kn = float(diagnostics["k_params"].iloc[0]) / float(diagnostics["n_obs"].iloc[0])
    print("\n" + "=" * 78)
    print(f"INFLUENCE  (leverage ~ k/n = {_kn:.5f}; max Cook's D per metric)")
    print("=" * 78)
    for nm, g in diagnostics.groupby("metric", sort=False):
        print(f"  {nm:16s} max Cook's D = {g['cooks_d'].max():.4f}   "
              f"(mean leverage {g['leverage'].mean():.5f}, tracts > 4/n: "
              f"{int((g['cooks_d'] > 4.0 / g['n_obs'].iloc[0]).sum()):,})")

    p_ind    = os.path.join(TAB_DIR, f"equity_individual_{YEAR}.csv")
    p_coef   = os.path.join(TAB_DIR, f"equity_individual_coeffs_{YEAR}.csv")
    p_comb   = os.path.join(TAB_DIR, f"equity_combined_{YEAR}.csv")
    p_tests  = os.path.join(TAB_DIR, f"equity_diagnostic_tests_{YEAR}.csv")
    p_vif    = os.path.join(TAB_DIR, f"equity_vif_{YEAR}.csv")
    p_robust = os.path.join(TAB_DIR, f"equity_robustness_{YEAR}.csv")
    p_diag   = os.path.join(PROC_DIR, f"equity_diagnostics_{YEAR}.parquet")
    p_cdiag  = os.path.join(PROC_DIR, f"equity_combined_diagnostics_{YEAR}.parquet")
    summary.to_csv(p_ind, index=False)
    coeffs.to_csv(p_coef, index=False)
    combined.to_csv(p_comb, index=False)
    tests.to_csv(p_tests, index=False)
    vif.to_csv(p_vif, index=False)
    robustness.to_csv(p_robust, index=False)
    diagnostics.to_parquet(p_diag, index=False)
    combined_diag.to_parquet(p_cdiag, index=False)

    print("\nSaved:")
    for p in (p_ind, p_coef, p_comb, p_tests, p_vif, p_robust, p_diag, p_cdiag):
        print(f"  {os.path.relpath(p, BASE_DIR)}")

    # Descriptive poverty-share illustration (console tables; migrated from
    # 16_illustration.py Block 4). Does not feed the regressions above.
    report_poverty_illustration()


if __name__ == "__main__":
    main()
