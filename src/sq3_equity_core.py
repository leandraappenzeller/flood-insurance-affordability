"""
SQ3_EQUITY_CORE.PY — the shared spine of the reconstructed SQ3 Equity stage.

WHAT LIVES HERE, AND WHY IT IS ONE MODULE
-----------------------------------------
The reconstructed Equity analysis is spread over five stages by design
(11 landscape/levels/changes/race/H7, 11b robustness, 11c FIAR appendix,
11d CRS context, 11e mandatory-purchase appendix). Every one of them needs the
same tract frame, the same population flags, the same estimators, the same
multiple-testing rule and the same vocabulary. Holding those here means a change
to any of them reaches every consumer instead of silently diverging — the defect
the reconstruction exists to remove.

  1. ONE canonical tract frame          build_equity_frame()
  2. Explicit POPULATION FLAGS          pop_* columns + attrition_table()
  3. Estimation primitives              ols / frac_logit / design / holm
  4. The three registries               analysis / multiplicity / sample
  5. The vocabulary guard               assert_terminology()

NOTHING HERE FITS A MODEL OR WRITES AN OUTPUT. It is imported, not run.

PROVENANCE OF THE ESTIMATORS
----------------------------
`ols`, `_fit_ols`, `_cov_sandwich`, `pct_from_log` and `frac_logit` are moved
here UNCHANGED from `11_SQ3_equity.py`, where they were the estimation
primitives of the frozen Equity stage (and were already imported by
`11b_SQ3_robustness.py` by file path). Moving them is a relocation, not a
rewrite: the four author-approved 2024 protection-margin models must return
exactly what they returned before the reconstruction, and the only way to
guarantee that is for them to run through the same code.

THE UNIT OF ANALYSIS, AND WHAT MAY BE SAID ABOUT IT
---------------------------------------------------
Every socioeconomic and racial/ethnic variable in this frame is a TRACT-LEVEL
CONTEXTUAL CHARACTERISTIC. Nothing here observes a household, a policyholder or
a purchase decision. Sentences of the form "poor households choose", "Black
households purchase" or "Hispanic households reduce" are not supported by any
quantity this module builds, and `assert_terminology()` is one half of stopping
them reaching an artefact; the other half is the author's prose.

THE FLOOD-RISK VARIABLE
-----------------------
`flood_eal_raw` is FEMA National Risk Index **FLOOD_EALT = CFLD_EALT +
IFLD_EALT**, read from 08_NRI.py's artefact, never re-derived here. It is
MODELLED EXPECTED ANNUAL FLOOD LOSS in dollars — 96.4% of it is modelled
building loss — and it is an unnormalised dollar total, so its ranking partly
tracks tract scale. It is never called flood exposure, pure hazard, physical
exposure or a flood probability. No NRI Risk or Social-Vulnerability score is
read anywhere in the Equity stage; `assert_no_nri_risk_or_sovi()` enforces that.

THE HOUSING-STOCK CONSTRUCT
---------------------------
`owner_occ_sfh` = B25032_003E + B25032_004E (owner-occupied 1-unit detached +
1-unit attached), the audited D2 construct, added to production ACS on
2026-08-19. It plays two roles and they are kept apart:

  * the DENOMINATOR of the descriptive relative-observed-NFIP-presence ratio;
  * the potential-housing-market-SIZE control, `log_owner_occ_sfh`.

`log_owner_occ` (log1p of B25003_002E, all owner-occupied units) is retained as
the LEGACY control the frozen models used, so the migration can be measured
rather than asserted. `log_pop` is built but is DIAGNOSTIC ONLY: it is excluded
from every primary specification, and `assert_no_log_pop_in_primary()` refuses a
design that carries it.

INPUTS
------
data/processed/acs_analysis_2024.parquet     06_acs_filters_applied.py
data/processed/acs_analysis_2023.parquet     06_acs_filters_applied.py
data/processed/acs_race_2024.parquet         04b_acs_race_load.py
data/processed/acs_race_2023.parquet         04b_acs_race_load.py
data/processed/dyn_panel_tract.parquet       10_SQ2_indicators.py
data/processed/nri_flood_index_tract.parquet 08_NRI.py
"""

from __future__ import annotations

import os
import re
import sys
from dataclasses import dataclass, field

import duckdb
import numpy as np
import pandas as pd
from scipy import stats
import core_io

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# ---------------------------------------------------------------------------
# Paths and analysis years
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR or
# FIA_UNIVERSE is set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass or universe tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()
PROC_DIR = os.path.join(RUN_ROOT, "data", "processed")
RAW_DIR = os.path.join(BASE_DIR, "data", "raw")
TAB_DIR = os.path.join(RUN_ROOT, "output", "tables")
SQ3_DIR = os.path.join(TAB_DIR, "sq3")

# The reconstructed output tree (brief §17). Legacy primary/descriptive/
# robustness directories are NOT reused: a reader who finds a file under
# `primary/` is entitled to assume it is a current primary result, and half of
# what is there is not.
DIR_LANDSCAPE = os.path.join(SQ3_DIR, "landscape")
DIR_H6A = os.path.join(SQ3_DIR, "h6a_levels")
DIR_H6A_SUPPORT = os.path.join(DIR_H6A, "supporting")
DIR_H6A_ROBUST = os.path.join(DIR_H6A, "robustness")
DIR_H6B = os.path.join(SQ3_DIR, "h6b_changes")
DIR_CRS = os.path.join(SQ3_DIR, "crs")
DIR_RACE = os.path.join(SQ3_DIR, "race")
DIR_H7 = os.path.join(SQ3_DIR, "h7_measurement")
DIR_SYNTH = os.path.join(SQ3_DIR, "synthesis")
DIR_APPENDIX = os.path.join(SQ3_DIR, "appendix")

# Candidate tree: everything is written here first and promoted only after the
# implementation checks pass (brief §17).
DIR_CANDIDATE = os.path.join(TAB_DIR, "diagnostics", "equity_reconstruction",
                             "candidate")
DIR_RECON = os.path.join(TAB_DIR, "diagnostics", "equity_reconstruction")

# The analysis pair, from the RUN CONTEXT rather than written down. Under the
# primary pass this is exactly (2024, 2023) — the literals these two constants
# held until 2026-08-25 — and under a pass it is that pass's own pair, which is
# the point: H6a/H6b are the SAME design on a different interval, not a second
# design that happens to look similar. Left as literals, the [2022, 2023]
# extension would have been estimated on 2023/2024 and labelled 2022.
_CTX_YEARS: tuple[int, ...] = tuple(core_io.run_context().years)
YEAR: int = max(_CTX_YEARS)       # the level year — "y1" in the SQ2 panel
YEAR_BASE: int = min(_CTX_YEARS)  # the change baseline — "y0" in the SQ2 panel

# Territories are outside the 51 analysis units everywhere in this project.
TERRITORY_FIPS: frozenset[str] = frozenset({"60", "66", "69", "72", "78"})

NRI_ARTEFACT: str = os.path.join(PROC_DIR, "nri_flood_index_tract.parquet")
SQ2_PANEL: str = os.path.join(PROC_DIR, "dyn_panel_tract.parquet")

# FEMA National Risk Index release actually used. The raw file uses the IFLD
# naming introduced by v1.20.0 (released 25 June 2025). The label "November
# 2024" that `13_figures.py` carried until this reconstruction names no FEMA
# release at all; the DATA are unchanged, only the label was wrong.
NRI_VERSION: str = "NRI v1.20.0"
NRI_DEFINITION: str = "FLOOD_EALT = CFLD_EALT + IFLD_EALT (tsunami excluded)"
NRI_LABEL: str = "modelled expected annual flood loss"
NRI_SHORT_LABEL: str = "expected flood-loss risk"
NRI_BUILDING_SHARE_NOTE: str = (
    "modelled building loss is 96.4% of FLOOD_EALT, so conditioning on it holds "
    "constant a predominantly building-value quantity; it is an unnormalised "
    "dollar total, so its ranking partly tracks tract scale")

# ---------------------------------------------------------------------------
# The relative-presence measure — name, definition and what it is NOT
# ---------------------------------------------------------------------------
RATIO_COL: str = "relative_nfip_presence"
RATIO_LABEL: str = "observed NFIP policy-to-owner-occupied-SFH-stock ratio"
RATIO_SHORT_LABEL: str = "relative observed NFIP presence"
RATIO_FORMULA: str = "n_policies_2024 / owner_occ_sfh_2024"
RATIO_DENOMINATOR: str = (
    "ACS 2024 5-year B25032_003E + B25032_004E — owner-occupied 1-unit "
    "detached plus 1-unit attached housing units")
RATIO_NOT_A_RATE: str = (
    "NOT a take-up, penetration, insurance, coverage or insured-share rate. "
    "The denominator is BROADER than the population that can appear in the "
    "numerator: it includes owner-occupied seasonal and second homes, units in "
    "non-participating and emergency-program communities, and condominium "
    "units, none of which ACS can separate out. Private flood insurance is "
    "unobserved, the counting units differ (crosswalk-allocated policies over "
    "housing units), and the time bases differ (one instant against a five-year "
    "average). The ratio therefore sits below a true policy-per-eligible-unit "
    "rate by an unknown amount, and it can and does exceed 1.")

# ---------------------------------------------------------------------------
# Analysis-status vocabulary (brief §20)
# ---------------------------------------------------------------------------
DESCRIPTIVE = "DESCRIPTIVE"
PRIMARY_ASSOC = "PRIMARY_ASSOCIATIONAL"
SUPPORTING_ASSOC = "SUPPORTING_ASSOCIATIONAL"
# FROZEN 2026-08-19. The status was PROVISIONAL_MEASUREMENT while H7's
# inferential treatment was an open author decision. That decision is made: H7
# is a STRUCTURED DESCRIPTIVE MEASUREMENT analysis over a prespecified burden-
# reference grid, and no inferential procedure is imposed on it. The constant
# keeps its NAME so every consumer and every registry row moves together; only
# what it says changed.
STRUCTURED_MEAS = "STRUCTURED_MEASUREMENT"
PROVISIONAL_MEAS = STRUCTURED_MEAS          # retained alias; same object
APPENDIX_EXPL = "APPENDIX_EXPLORATORY"

ANALYSIS_STATUSES: frozenset[str] = frozenset({
    DESCRIPTIVE, PRIMARY_ASSOC, SUPPORTING_ASSOC, STRUCTURED_MEAS,
    APPENDIX_EXPL})

# Only these two statuses may ever carry a hypothesis verdict, and even then
# only inside a declared Holm family.
VERDICT_ALLOWED_STATUSES: frozenset[str] = frozenset({PRIMARY_ASSOC})

REQUIRES_AUTHOR_DECISION: str = "REQUIRES_AUTHOR_DECISION"
# RETIRED 2026-08-19. This named ONE open decision — the H6b model family —
# and that decision is made. It is kept as a constant, not deleted, because
# the three-way status vocabulary (decided / decided-not-to / awaiting a
# decision) must stay expressible for any FUTURE block that legitimately
# awaits an author freeze. Nothing currently carries it.
REQUIRES_AUTHOR_FREEZE: str = "WORKING SPECIFICATION — REQUIRES_AUTHOR_FREEZE"

# ---------------------------------------------------------------------------
# Multiplicity families (brief §7.4, §9.6, §19)
# ---------------------------------------------------------------------------
H6A_FAMILY: str = "H6a_levels_2024"
H6B_FAMILY: str = "H6b_changes_2023_2024"
H6A_FAMILY_SIZE: int = 4
H6B_FAMILY_SIZE: int = 4
NO_FAMILY: str = "none (outside every multiplicity family)"

# The four primary level margins, in reporting order.
H6A_MARGINS: tuple[tuple[str, str], ...] = (
    ("H6a-1", "any_nfip_2024"),
    ("H6a-2", "coverage_per_policy"),
    ("H6a-3", "contents_coverage_share"),
    ("H6a-4", "building_deductible_per_policy"),
)

# The four primary change margins, in reporting order.
H6B_MARGINS: tuple[tuple[str, str], ...] = (
    ("H6b-1", "CER"),
    ("H6b-2", "CDI"),
    ("H6b-3", "CTU"),
    ("H6b-4", "DII_building"),
)

# ---------------------------------------------------------------------------
# Controls — the construct-role architecture (brief §8)
# ---------------------------------------------------------------------------
FOCAL: str = "poverty_pct"

# The primary conditioning set. It is the author-approved D1 "B1" set with ONE
# substitution: the housing-market-size control moves from B25003 owner-occupied
# units to the audited B25032 owner-occupied single-family construct, which is
# the ACS quantity aligned with the NFIP single-family numerator. Nothing else
# moves, and log_pop is absent by decision, not by oversight.
PRIMARY_CONTROLS: tuple[str, ...] = ("log_owner_occ_sfh", "flood_eal")
PRIMARY_DESIGN: tuple[str, ...] = (FOCAL,) + PRIMARY_CONTROLS

# The frozen legacy conditioning set, refitted as a DIAGNOSTIC for every primary
# margin so the control migration can be measured (04_h6_control_migration.csv).
LEGACY_CONTROLS: tuple[str, ...] = ("log_owner_occ", "flood_eal")
LEGACY_DESIGN: tuple[str, ...] = (FOCAL,) + LEGACY_CONTROLS

# Names that may never appear in a primary design. log_pop leads the list: the
# NRI audit measured its overlap to be with log_owner_occ (rho 0.58-0.69), not
# with flood EAL (0.38-0.41), and owner-occupied single-family stock is the
# construct that counts insurable units.
EXCLUDED_FROM_PRIMARY: tuple[str, ...] = (
    "log_pop", "population", "owner_share", "mortgage_share", "sfha_share",
    "prefirm_share", "n_policies_y1", "FIAR_median", "median_hh_income",
    "median_premium", "BUILDVALUE", "crs_discount_class_share",
)

CONSTRUCT_ROLES: tuple[tuple[str, str], ...] = (
    (FOCAL, "focal socioeconomic variable — tract poverty rate, percentage points"),
    ("log_owner_occ_sfh", "potential relevant housing-market size (owner-occupied SFH stock)"),
    ("flood_eal", f"{NRI_LABEL} context (log1p of FLOOD_EALT)"),
    ("state_fe", "broad State institutional and geographic context"),
    ("mortgage_share", "housing-finance context — DESCRIPTIVE, not a primary control"),
    ("owner_share", "broader tenure context — DESCRIPTIVE, not a primary control"),
    ("log_pop", "tract population size — DIAGNOSTIC ONLY, excluded from every primary model"),
)

# ---------------------------------------------------------------------------
# The temporal rule for CHANGE analyses (frozen 2026-08-19)
# ---------------------------------------------------------------------------
#: Every tract-level protection-CHANGE model measures its time-varying
#: contextual covariates at the BEGINNING of the change interval:
#:
#:      X(Y0)  ->  Delta Y (Y0 -> Y1)
#:
#: For the frozen 2023->2024 analyses that means 2023 controls. The rule is
#: conceptual — baseline conditions temporally precede the change they are read
#: against — and it generalises: a future (2022, 2023) pair would take 2022
#: controls by the same rule, without re-deciding it.
#:
#: It applies to the PRIMARY change family (H6b) and to every SUPPORTING change
#: block. It does NOT apply to the 2024 LEVEL analyses, which describe 2024
#: protection and legitimately use 2024 characteristics.
CHANGE_ANALYSIS_CONTROL_TIMING: str = "BASELINE_YEAR"
CHANGE_TIMING_RULE: str = (
    "BASELINE_YEAR: for a change pair (Y0, Y1), time-varying contextual "
    "covariates are measured at Y0. For 2023->2024 that is the 2023 baseline. "
    "Fixed contextual measures with no annual series — FEMA National Risk Index "
    "expected annual loss above all — are NOT re-vintaged.")

#: Suffix convention for a baseline-vintage column in the canonical frame.
#: DERIVED from YEAR_BASE, not written down: a literal "_2023" would have every
#: block of a [2022, 2023] pass look for `poverty_rate_2023` columns in a frame
#: whose baseline is 2022 — a KeyError at best, and at worst a silent join on a
#: column that happens to exist.
BASELINE_SUFFIX: str = f"_{YEAR_BASE}"


def baseline_name(column: str, timing: str = CHANGE_ANALYSIS_CONTROL_TIMING) -> str:
    """The baseline-vintage name of a time-varying column.

    One place decides how a 2023 column is spelled, so a block cannot re-vintage
    by typing "_2023" and quietly disagree with another block that typed
    something else. A column already carrying the suffix is returned unchanged,
    and a FIXED context column is returned unchanged because it has no vintage
    to take — that is what `FIXED_CONTEXT_COLUMNS` records.
    """
    if timing != "BASELINE_YEAR":
        raise ValueError(f"unknown change-analysis control timing {timing!r}")
    if column in FIXED_CONTEXT_COLUMNS:
        return column
    if column.endswith(BASELINE_SUFFIX):
        return column
    return column + BASELINE_SUFFIX


#: Columns that have no vintage to take. `flood_eal` is the whole list and the
#: reason is substantive: NRI expected annual loss is a modelled expected-loss
#: context, not an annual observation, and manufacturing a "2023 EAL" would
#: invent a quantity FEMA does not publish.
FIXED_CONTEXT_COLUMNS: frozenset[str] = frozenset({"flood_eal", "flood_eal_raw"})
FIXED_CONTEXT_NOTE: str = (
    f"FEMA National Risk Index {NRI_VERSION}, {NRI_DEFINITION}. A fixed "
    f"modelled expected-loss context, not an annual series: it is NOT "
    f"re-vintaged, and no flood_eal_2023 / flood_eal_2024 variant exists.")


# ---------------------------------------------------------------------------
# Racial/ethnic composition (brief §11)
# ---------------------------------------------------------------------------
RACE_SHARES: tuple[tuple[str, str], ...] = (
    ("black_nh_share", "Black non-Hispanic population share"),
    ("hispanic_share", "Hispanic or Latino population share"),
    ("asian_nh_share", "Asian non-Hispanic population share"),
    ("other_share", "other race/ethnicity population share"),
)
RACE_REFERENCE: tuple[str, str] = (
    "white_nh_share", "White non-Hispanic population share (omitted reference)")
#: The composition columns at each vintage. The 2024 columns describe 2024
#: protection LEVELS; the 2023 columns are what a 2023->2024 CHANGE model
#: conditions on under the baseline-year rule.
#: Keyed by the pair's OWN years, not by the literals "2024"/"2023": a caller
#: asking for `RACE_SHARE_COLUMNS[str(YEAR)]` must get an answer in every pass.
RACE_SHARE_COLUMNS: dict[str, tuple[str, ...]] = {
    str(YEAR): tuple(c for c, _ in RACE_SHARES) + (RACE_REFERENCE[0],),
    str(YEAR_BASE): tuple(c + BASELINE_SUFFIX for c, _ in RACE_SHARES)
                    + (RACE_REFERENCE[0] + BASELINE_SUFFIX,),
}

RACE_ECOLOGICAL_NOTE: str = (
    "tract-level population composition, not individual race. A coefficient on "
    "a composition share describes how observed NFIP protection differs across "
    "tracts that differ in composition; it is not an estimate of any "
    "individual's or household's behaviour, and no individual-level inference "
    "is available from it.")

# ---------------------------------------------------------------------------
# Prohibited vocabulary (brief §21, §23)
# ---------------------------------------------------------------------------
# Each entry is (forbidden phrase, what to write instead). The check is
# case-insensitive and runs over thesis-facing primary outputs. A row may carry
# a forbidden phrase only when it is explaining why the term is NOT used, which
# is what CAVEAT_MARKERS allows.
PROHIBITED_TERMS: tuple[tuple[str, str], ...] = (
    ("flood exposure", f"{NRI_LABEL} / {NRI_SHORT_LABEL}"),
    ("physical exposure", NRI_LABEL),
    ("pure hazard", NRI_LABEL),
    ("pure flood exposure", NRI_LABEL),
    ("contents take-up", "contents coverage share"),
    ("contents takeup", "contents coverage share"),
    ("household take-up", "share of observed NFIP policies carrying contents coverage"),
    ("nfip penetration", RATIO_SHORT_LABEL),
    ("nfip take-up", RATIO_SHORT_LABEL),
    ("penetration rate", RATIO_SHORT_LABEL),
    ("take-up rate", RATIO_SHORT_LABEL),
    ("insured share", RATIO_SHORT_LABEL),
    ("insurance rate", RATIO_SHORT_LABEL),
    ("coverage rate", RATIO_SHORT_LABEL),
    ("participation decline", "decline in NFIP policies in force"),
    ("underinsured tract", "potential protection-gap hotspot"),
    ("uninsured tract", "tract with no observed NFIP policy"),
    ("non-crs tract", "no recorded positive CRS classification"),
)

# A cell that CONTAINS one of these is explaining the vocabulary rather than
# using it, so the forbidden phrase inside it is allowed.
CAVEAT_MARKERS: tuple[str, ...] = (
    "not a take-up", "never a take-up", "not called", "never called",
    "is not ", "not a rate", "must not be", "may not be", "rather than",
    "instead of", "not penetration", "not an insurance rate", "not describe",
    "do not describe",
)


# A negation EARLIER IN THE SAME SENTENCE makes a retired phrase a DISOWNED
# mention rather than a use: "these are NOT underinsured or uninsured tracts"
# is one sentence with one negation governing both nouns. The window stops at
# the previous sentence boundary on purpose — a negation two sentences back
# does not turn a later use into a caveat.
_NEGATED = re.compile(r"\b(not|never|no|neither|nor|rather|instead)\b[^.;]*$")


def assert_terminology(df: pd.DataFrame, label: str,
                       columns: "list[str] | None" = None) -> None:
    """Refuse a thesis-facing frame that USES retired vocabulary.

    The check is on string cells and on column NAMES. A cell that explains why a
    term is not used is allowed — that is what the caveat markers are for, and
    it is why the rule is "uses" rather than "mentions": the reconstruction
    wants the caveats written down, not suppressed.

    Raises AssertionError naming the column, the phrase and the replacement, so
    the fix is the replacement rather than a hunt.
    """
    cols = list(df.columns) if columns is None else columns
    problems: list[str] = []

    for c in cols:
        low = str(c).lower().replace("_", " ")
        for bad, better in PROHIBITED_TERMS:
            if bad in low:
                problems.append(f"column name {c!r} contains {bad!r} — use {better!r}")

    for c in cols:
        if c not in df.columns:
            continue
        s = df[c]
        # DTYPE IS NOT THE TEST. pandas 3 gives a text column dtype "str"
        # rather than "object", so a `dtype != object` guard silently skips
        # every string column and the check becomes a no-op that passes
        # everything. The values themselves decide.
        if not (pd.api.types.is_object_dtype(s)
                or pd.api.types.is_string_dtype(s)):
            continue
        for val in s.dropna().unique():
            if not isinstance(val, str):
                continue
            low = val.lower()
            if any(m in low for m in CAVEAT_MARKERS):
                continue
            for bad, better in PROHIBITED_TERMS:
                pos = low.find(bad)
                if pos < 0:
                    continue
                # A NEGATED occurrence is the term being disowned, not used:
                # "these are NOT underinsured tracts" explains the vocabulary,
                # which is exactly what the reconstruction wants written down.
                # The window is short on purpose — a negation two clauses back
                # does not make a later use a caveat.
                sentence = re.split(r"[.;]", low[:pos])[-1]
                if _NEGATED.search(sentence):
                    continue
                problems.append(
                    f"{label}.{c}: {bad!r} in {val[:90]!r} — use {better!r}")
                break

    if problems:
        raise AssertionError(
            f"retired vocabulary in {label} ({len(problems)} occurrence(s)):\n  "
            + "\n  ".join(sorted(set(problems))[:20]))


def assert_no_nri_risk_or_sovi(columns) -> None:
    """No NRI Risk score and no Social Vulnerability column may enter Equity.

    Poverty is an INPUT to NRI Social Vulnerability, which multiplies Expected
    Annual Loss to form the NRI Risk score. Conditioning a poverty gradient on
    either would condition on a transformation of the focal variable. Expected
    Annual Loss itself is free of that: poverty is nowhere in its construction,
    and the measured association is weak and negative.
    """
    bad = [c for c in columns
           if str(c).upper().startswith(("RISK_", "SOVI", "RESL"))
           or "SOCIAL_VULNERABILITY" in str(c).upper()
           or str(c).upper() in {"RISK_SCORE", "RISK_RATNG", "RISK_SPCTL"}]
    if bad:
        raise AssertionError(
            f"NRI Risk / Social-Vulnerability columns reached an Equity design: "
            f"{bad}. Poverty is an input to Social Vulnerability, so these "
            f"cannot condition a poverty gradient.")


def assert_no_log_pop_in_primary(design_names) -> None:
    """Refuse a primary design that carries a forbidden covariate."""
    stray = [n for n in design_names if n in EXCLUDED_FROM_PRIMARY]
    if stray:
        raise AssertionError(
            f"{stray} may never enter a primary Equity design. log_pop in "
            f"particular is excluded by decision: its redundancy is with "
            f"log_owner_occ_sfh, and owner-occupied single-family stock is the "
            f"construct that counts insurable units.")


# ===========================================================================
# ESTIMATION PRIMITIVES
# ---------------------------------------------------------------------------
# Moved UNCHANGED from 11_SQ3_equity.py. The four author-approved 2024
# protection-margin models must reproduce their frozen coefficients exactly, and
# the only way to guarantee that is for them to run through the same code.
# ===========================================================================

# expm1 overflows above ~709.78 in float64. The bound is that representability
# limit, NOT a judgement about which effects are plausible: every value the
# transform could previously represent is returned unchanged.
EXPM1_LOG_LIMIT: float = 709.0


def pct_from_log(value: float) -> float:
    """100 * (exp(value) - 1), or NaN where that is not representable."""
    v = float(value)
    if not np.isfinite(v) or v > EXPM1_LOG_LIMIT:
        return float("nan")
    return 100.0 * float(np.expm1(v))


def ols(y: np.ndarray, X: np.ndarray, names: "list[str]",
        cluster: "np.ndarray | None" = None) -> pd.DataFrame:
    """
    OLS of y on X (X must already contain an intercept column if wanted).

    cluster=None  -> HC1 heteroskedasticity-robust covariance.
    cluster given -> cluster-robust covariance (clusters = unique values), with
                     the standard finite-sample factor
                     G/(G-1) * (n-1)/(n-k).

    Returns a tidy DataFrame: term, coef, se, t, p  (plus n, k, r2, df_t, cov,
    beta in .attrs, so a linear-combination or joint Wald test reads the full
    covariance from the SAME fit rather than refitting).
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
        meat = (X * (resid ** 2)[:, None]).T @ X
        cov = XtX_inv @ meat @ XtX_inv * (n / (n - k))
        df_t = n - k
    else:
        cluster = np.asarray(cluster)
        score = X * resid[:, None]
        sdf = pd.DataFrame(score)
        sdf["_g"] = cluster
        S = sdf.groupby("_g", sort=False).sum().to_numpy()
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
    out.attrs.update(n=n, k=k, r2=r2, df_t=df_t, cov=cov, beta=beta)
    return out


def frac_logit(y, X, cluster):
    """Papke-Wooldridge fractional logit: Bernoulli QMLE with a logit mean, IRLS.

        E[y | X] = Lambda(X'beta),      y in [0, 1]

    Papke, L. E. and Wooldridge, J. M. (1996), "Econometric methods for
    fractional response variables with an application to 401(k) plan
    participation rates", Journal of Applied Econometrics 11(6), 619-632.

    A QUASI-likelihood: consistency needs only the conditional MEAN to be
    correctly specified, so EXACT 0 and EXACT 1 are ordinary observations rather
    than problems. Nothing here clips, squeezes or epsilon-shifts y away from
    the boundary, and nothing may be added that does — the boundary mass is the
    data, not a defect.

    NOT a household-level Bernoulli logit. What the unit of observation is
    depends on the caller; for the contents coverage share and for CRS incidence
    it is a CENSUS TRACT and the response is a FRACTION of that tract's observed
    policies.

    Returns (beta, cluster-robust cov, fitted mu).
    """
    k = X.shape[1]
    beta = np.zeros(k)
    for _ in range(100):
        eta = np.clip(X @ beta, -30, 30)
        mu = 1.0 / (1.0 + np.exp(-eta))
        W = np.clip(mu * (1 - mu), 1e-9, None)
        A = X.T @ (X * W[:, None])
        rhs = X.T @ (W * eta + (y - mu))
        beta_new = np.linalg.solve(A, rhs)
        if np.max(np.abs(beta_new - beta)) < 1e-9:
            beta = beta_new
            break
        beta = beta_new
    eta = np.clip(X @ beta, -30, 30)
    mu = 1.0 / (1.0 + np.exp(-eta))
    W = np.clip(mu * (1 - mu), 1e-9, None)
    bread = np.linalg.inv(X.T @ (X * W[:, None]))
    sdf = pd.DataFrame(X * (y - mu)[:, None])
    sdf["_g"] = cluster
    S = sdf.groupby("_g", sort=False).sum().to_numpy()
    G = S.shape[0]
    cov = bread @ (S.T @ S) @ bread * (G / (G - 1))
    return beta, cov, mu


def state_dummies(df: pd.DataFrame) -> pd.DataFrame:
    """State fixed effects, first level dropped."""
    return pd.get_dummies(df["state_fips"], prefix="state", drop_first=True)


def design(df: pd.DataFrame, cols, primary: bool = True):
    """Stack an intercept, the named columns and the State-FE block.

    *primary* runs the forbidden-covariate guard. It is a parameter rather than
    always-on because the control-migration diagnostic deliberately fits the
    legacy design, and a diagnostic that cannot be fitted cannot be compared.
    """
    cols = list(cols)
    if primary:
        assert_no_log_pop_in_primary(cols)
    assert_no_nri_risk_or_sovi(cols)
    sd = state_dummies(df)
    X = np.column_stack([np.ones(len(df)),
                         df[cols].to_numpy(float),
                         sd.to_numpy(float)])
    names = ["const"] + cols + list(sd.columns)
    return X, names


def assert_design_is(names, expected_cols, label: str) -> None:
    """The conditioning set, guarded at the point of use rather than in prose.

    A control added to one margin and not the others would make that margin
    answer a different conditional question from the ones printed beside it.
    """
    non_fe = [n for n in names if not str(n).startswith("state_")]
    want = ["const"] + list(expected_cols)
    if non_fe != want:
        raise AssertionError(
            f"{label}: the design must be exactly {want}; it carries {non_fe}.")


# ---------------------------------------------------------------------------
# Multiplicity — implemented ONCE (brief §19)
# ---------------------------------------------------------------------------
def holm(pvals) -> "list[float]":
    """Holm (1979) step-down adjusted p-values, monotone-enforced, capped at 1.

    Implemented here and nowhere else. Every family in the Equity stage calls
    this function, and `MultiplicityRegistry` is what records which tests were
    in which family, so a family cannot silently gain or lose a member.
    """
    p = np.asarray(list(pvals), dtype=float)
    m = p.size
    if m == 0:
        return []
    order = np.argsort(p)
    adj = np.empty(m, dtype=float)
    running = 0.0
    for rank, idx in enumerate(order):
        val = (m - rank) * p[idx]
        running = max(running, val)
        adj[idx] = min(1.0, running)
    return [float(v) for v in adj]


@dataclass
class MultiplicityRegistry:
    """The record of which tests belong to which family — and of which do not.

    Nothing outside a declared family may carry an adjusted p-value, and the
    two declared families are asserted to hold exactly four tests each before
    any verdict is read.
    """
    rows: list = field(default_factory=list)

    def add(self, family: str, test_id: str, outcome: str, p_raw: float,
            status: str, verdict_allowed: bool) -> None:
        self.rows.append({
            "multiplicity_family": family, "test_id": test_id,
            "outcome": outcome, "p_raw": float(p_raw), "status": status,
            "verdict_allowed": bool(verdict_allowed),
        })

    def add_excluded(self, block: str, reason: str) -> None:
        """Record a block that is deliberately outside every family."""
        self.rows.append({
            "multiplicity_family": NO_FAMILY, "test_id": block,
            "outcome": block, "p_raw": float("nan"), "status": reason,
            "verdict_allowed": False,
        })

    def finalise(self) -> pd.DataFrame:
        df = pd.DataFrame(self.rows)
        if df.empty:
            return df
        df["p_holm"] = np.nan
        df["family_size"] = 0
        for fam, expect in ((H6A_FAMILY, H6A_FAMILY_SIZE),
                            (H6B_FAMILY, H6B_FAMILY_SIZE)):
            m = df["multiplicity_family"] == fam
            n = int(m.sum())
            if n == 0:
                continue
            if n != expect:
                raise AssertionError(
                    f"multiplicity family {fam} holds {n} tests, not {expect}. "
                    f"The family size is prespecified; a test cannot join or "
                    f"leave it because a result came out a particular way.")
            df.loc[m, "p_holm"] = holm(df.loc[m, "p_raw"].tolist())
            df.loc[m, "family_size"] = expect
        # Nothing outside a declared family may carry an adjusted p-value.
        out = df["multiplicity_family"].isin({H6A_FAMILY, H6B_FAMILY})
        if df.loc[~out, "p_holm"].notna().any():
            raise AssertionError(
                "a test outside the two declared families carries a Holm "
                "adjusted p-value.")
        return df


# ---------------------------------------------------------------------------
# The analysis and sample registries (brief §20, §22.1)
# ---------------------------------------------------------------------------
@dataclass
class AnalysisRegistry:
    """One row per analysis block, so no block can print SUPPORTED by accident.

    `verdict_allowed` is derived from the status, never passed in: a caller that
    could set it would eventually set it wrongly.
    """
    rows: list = field(default_factory=list)

    def add(self, section: str, analysis: str, status: str, population: str,
            outcome: str, primary_or_supporting: str, inference: str,
            multiplicity_family: str = NO_FAMILY, note: str = "",
            verdict_blocked_reason: str = "") -> None:
        """Register one block.

        `verdict_allowed` is DERIVED, never passed in: a caller that could set
        it would eventually set it wrongly. A block may additionally be blocked
        from a verdict it would otherwise be entitled to — that is what
        *verdict_blocked_reason* is for, and it is how the change family stays
        unable to print SUPPORTED while its specification awaits an author
        freeze.
        """
        if status not in ANALYSIS_STATUSES:
            raise ValueError(f"unknown analysis status {status!r}; allowed: "
                             f"{sorted(ANALYSIS_STATUSES)}")
        verdict = (status in VERDICT_ALLOWED_STATUSES
                   and multiplicity_family != NO_FAMILY
                   and not verdict_blocked_reason)
        self.rows.append({
            "section": section, "analysis": analysis, "status": status,
            "population": population, "outcome": outcome,
            "primary_or_supporting": primary_or_supporting,
            "inference": inference,
            "multiplicity_family": multiplicity_family,
            "verdict_allowed": bool(verdict),
            "verdict_blocked_reason": verdict_blocked_reason,
            "note": note,
        })

    def frame(self) -> pd.DataFrame:
        return pd.DataFrame(self.rows)


@dataclass
class SampleRegistry:
    """Attrition, one row per (outcome, step). No silent sample drift."""
    rows: list = field(default_factory=list)

    def add(self, outcome: str, step: str, n_tracts: int,
            n_counties: "int | None" = None, note: str = "") -> None:
        self.rows.append({
            "outcome": outcome, "step": step, "n_tracts": int(n_tracts),
            "n_counties": (int(n_counties) if n_counties is not None else np.nan),
            "note": note,
        })

    def frame(self) -> pd.DataFrame:
        return pd.DataFrame(self.rows)


# ===========================================================================
# THE CANONICAL EQUITY FRAME
# ===========================================================================
# Columns the SQ2 tract panel supplies for each year. y1 = 2024, y0 = 2023.
_PANEL_Y1: tuple[str, ...] = (
    "n_policies_y1", "n_contents_y1", "n_ded_b_y1", "n_ded_c_y1",
    "cov_sum_y1", "ded_b_sum_y1", "ded_c_sum_y1", "ded_k_sum_y1",
    "share_contents_y1",
)
_PANEL_Y0: tuple[str, ...] = (
    "n_policies_y0", "n_contents_y0", "n_ded_b_y0", "n_ded_c_y0",
    "cov_sum_y0", "ded_b_sum_y0", "ded_c_sum_y0", "ded_k_sum_y0",
    "share_contents_y0",
)
_PANEL_FLAGS: tuple[str, ...] = ("in_cer_sample", "in_cdidii_sample")


def _acs_path(year: int) -> str:
    return os.path.join(PROC_DIR, f"acs_analysis_{year}.parquet")


def build_equity_frame(include_change_panel: bool = True) -> pd.DataFrame:
    """The ONE tract frame every Equity part reads.

    The universe is every ACS-valid tract in the 51 analysis units:
    `poverty_total > 0 AND tenure_total > 0 AND owner_units_total > 0`,
    territories dropped. That is the frozen H6a Part-1 universe, unchanged.

    ZERO-POLICY TRACTS ARE RETAINED. They are the whole point of a market-
    presence estimand: a tract with no observed NFIP policy is an observation
    about the distribution of protection, not a missing value. Nothing here
    filters on the NFIP side, and no outcome defines the frame — the outcome
    populations are expressed as `pop_*` FLAGS on this one frame, so a reader
    can see which tracts each margin uses instead of inferring it from a row
    count.

    OWNER-OCCUPIED SFH STOCK OF ZERO IS NOT AN EXCLUSION either: it makes the
    relative-presence RATIO undefined, and `pop_ratio_defined` says so, while
    every other quantity in the tract is untouched.

    THE 2024 POLICY COUNTS ARE POINT-IN-TIME. `dyn_panel_tract.parquet` is built
    by 10_SQ2_indicators.py from the project's single in-force predicate
    (`sq2_core.in_force_sql`), a SNAPSHOT at 31 December of the year — never a
    calendar-year overlap window. `assert_point_in_time_counting_unit()` checks
    that the frame agrees with that panel exactly.
    """
    acs = _acs_path(YEAR).replace("\\", "/")
    acs0 = _acs_path(YEAR_BASE).replace("\\", "/")
    panel = SQ2_PANEL.replace("\\", "/")
    nri = NRI_ARTEFACT.replace("\\", "/")
    race = os.path.join(PROC_DIR, f"acs_race_{YEAR}.parquet").replace("\\", "/")
    # The BASELINE composition panel. Joined additively beside the 2024 one, not
    # in place of it: the 2024 LEVEL analyses describe 2024 protection and keep
    # 2024 characteristics, while the 2023->2024 CHANGE models condition on the
    # baseline under CHANGE_ANALYSIS_CONTROL_TIMING.
    race0 = os.path.join(PROC_DIR,
                         f"acs_race_{YEAR_BASE}.parquet").replace("\\", "/")

    y1_sel = ",\n        ".join(f"COALESCE(p.{c}, 0) AS {c}" for c in _PANEL_Y1)
    y0_sel = ",\n        ".join(f"p.{c} AS {c}" for c in _PANEL_Y0)
    flag_sel = ",\n        ".join(f"COALESCE(p.{c}, FALSE) AS {c}" for c in _PANEL_FLAGS)

    con = duckdb.connect()
    q = f"""
    WITH fl AS (
        SELECT fips11 AS fips, FLOOD_EALT AS flood_eal_raw, POPULATION AS population
        FROM read_parquet('{nri}')
    ), rc AS (
        SELECT fips11 AS fips, race_total, zero_population,
               white_nh_share, black_nh_share, hispanic_share,
               asian_nh_share, other_share, aian_nh_share
        FROM read_parquet('{race}')
    ), rc0 AS (
        SELECT fips11 AS fips,
               race_total       AS race_total_2023,
               zero_population  AS zero_population_2023,
               white_nh_share   AS white_nh_share_2023,
               black_nh_share   AS black_nh_share_2023,
               hispanic_share   AS hispanic_share_2023,
               asian_nh_share   AS asian_nh_share_2023,
               other_share      AS other_share_2023,
               aian_nh_share    AS aian_nh_share_2023
        FROM read_parquet('{race0}')
    ), a0 AS (
        SELECT fips11 AS fips,
               below_poverty  AS below_poverty_2023,
               poverty_total  AS poverty_total_2023,
               median_hh_income AS median_hh_income_2023,
               owner_occupied AS owner_occupied_2023,
               tenure_total   AS tenure_total_2023,
               with_mortgage  AS with_mortgage_2023,
               owner_units_total AS owner_units_total_2023,
               owner_occ_sfh_detached + owner_occ_sfh_attached AS owner_occ_sfh_2023
        FROM read_parquet('{acs0}')
        WHERE poverty_total > 0 AND tenure_total > 0 AND owner_units_total > 0
    )
    SELECT
        a.fips11 AS fips,
        a.state_fips,
        a.state_abbr,
        substr(a.fips11, 1, 5) AS county,
        a.below_poverty, a.poverty_total,
        a.median_hh_income,
        a.owner_occupied, a.tenure_total,
        a.with_mortgage, a.without_mortgage, a.owner_units_total,
        a.owner_occ_sfh_detached, a.owner_occ_sfh_attached,
        a.owner_occ_sfh_detached_moe, a.owner_occ_sfh_attached_moe,
        a.owner_occ_sfh_detached + a.owner_occ_sfh_attached AS owner_occ_sfh,
        a.owner_hh_total,
        fl.flood_eal_raw, fl.population,
        rc.race_total, rc.zero_population,
        rc0.race_total_2023, rc0.zero_population_2023,
        rc0.white_nh_share_2023, rc0.black_nh_share_2023,
        rc0.hispanic_share_2023, rc0.asian_nh_share_2023,
        rc0.other_share_2023, rc0.aian_nh_share_2023,
        rc.white_nh_share, rc.black_nh_share, rc.hispanic_share,
        rc.asian_nh_share, rc.other_share, rc.aian_nh_share,
        {y1_sel},
        {y0_sel},
        {flag_sel},
        p.income_group AS income_group_panel,
        a0.below_poverty_2023, a0.poverty_total_2023, a0.median_hh_income_2023,
        a0.owner_occupied_2023, a0.tenure_total_2023, a0.with_mortgage_2023,
        a0.owner_units_total_2023, a0.owner_occ_sfh_2023
    FROM read_parquet('{acs}') a
    LEFT JOIN read_parquet('{panel}') p ON p.fips11_2020 = a.fips11
    LEFT JOIN fl ON fl.fips = a.fips11
    LEFT JOIN rc ON rc.fips = a.fips11
    LEFT JOIN rc0 ON rc0.fips = a.fips11
    LEFT JOIN a0 ON a0.fips = a.fips11
    WHERE a.poverty_total > 0 AND a.tenure_total > 0 AND a.owner_units_total > 0
    ORDER BY a.fips11
    """
    df = con.execute(q).df()
    con.close()

    n_all = len(df)
    df = df[~df["state_fips"].isin(TERRITORY_FIPS)].reset_index(drop=True)
    df.attrs["n_before_territory_drop"] = n_all
    df.attrs["n_territory_dropped"] = n_all - len(df)

    if not df["fips"].is_unique:
        raise AssertionError("build_equity_frame: duplicate tract key. The ACS "
                             "join must be 1:1 on fips11.")

    # ---- focal variable and context ------------------------------------
    df["poverty_pct"] = 100.0 * df["below_poverty"] / df["poverty_total"]
    df["poverty_pct_2023"] = np.where(
        df["poverty_total_2023"].to_numpy(float) > 0,
        100.0 * df["below_poverty_2023"] / df["poverty_total_2023"], np.nan)
    df["owner_share"] = df["owner_occupied"] / df["tenure_total"]
    df["mortgage_share"] = df["with_mortgage"] / df["owner_units_total"]
    df["free_clear_share"] = df["without_mortgage"] / df["owner_units_total"]

    # ---- flood-risk context (08's artefact, never re-derived) -----------
    df["nri_missing"] = df["flood_eal_raw"].isna()
    df["flood_eal"] = np.log1p(df["flood_eal_raw"].fillna(0.0).clip(lower=0))

    # ---- housing-stock size: primary construct and the legacy one -------
    df["log_owner_occ_sfh"] = np.log1p(df["owner_occ_sfh"].astype(float).clip(lower=0))
    df["log_owner_occ"] = np.log1p(df["owner_occupied"].astype(float).clip(lower=0))
    df["log_owner_occ_sfh_2023"] = np.log1p(
        df["owner_occ_sfh_2023"].astype(float).clip(lower=0))
    # DIAGNOSTIC ONLY. Built so the migration away from it can be measured; the
    # forbidden-covariate guard refuses it in any primary design.
    df["log_pop"] = np.log1p(df["population"].fillna(0.0).clip(lower=0))

    # ---- observed NFIP presence ----------------------------------------
    df["any_nfip_2024"] = (df["n_policies_y1"].astype(float) > 0).astype(float)
    df["any_nfip_2023"] = (df["n_policies_y0"].fillna(0.0).astype(float) > 0).astype(float)

    # ---- the descriptive relative-presence ratio ------------------------
    # NEVER clipped, never capped at 1, never filled where the denominator is
    # zero. A ratio above 1 is reported, not repaired: it is evidence about the
    # denominator's construct validity, and 86% of such tracts fall to <= 1 at
    # the denominator's own published 90% upper bound.
    den = df["owner_occ_sfh"].astype(float)
    df[RATIO_COL] = np.where(den > 0, df["n_policies_y1"].astype(float) / den, np.nan)
    df["ratio_gt_1"] = df[RATIO_COL] > 1.0

    # ---- population flags: which tracts each estimand uses --------------
    df["pop_eligible"] = True
    df["pop_nfip_positive"] = df["any_nfip_2024"] > 0
    df["pop_ratio_defined"] = den > 0
    df["pop_covariates_complete"] = df[list(PRIMARY_DESIGN)].notna().all(axis=1)
    df["pop_legacy_covariates_complete"] = df[list(LEGACY_DESIGN)].notna().all(axis=1)
    df["pop_positive_coverage"] = df["cov_sum_y1"].astype(float) > 0
    df["pop_bd_defined"] = df["n_ded_b_y1"].astype(float) > 0
    df["pop_contents_defined"] = df["n_ded_c_y1"].astype(float) > 0
    df["pop_race_valid"] = df["race_total"].notna() & (~df["zero_population"].fillna(True))
    # The BASELINE counterpart. A tract with no 2023 population has no 2023
    # composition, so a 2023->2024 change model cannot condition on one; it is
    # absent rather than carried as a row of zeros, exactly as for 2024.
    df["pop_race_valid_2023"] = (df["race_total_2023"].notna()
                                 & (~df["zero_population_2023"].fillna(True)))
    df["pop_cer"] = df["in_cer_sample"].fillna(False).astype(bool)
    df["pop_cdidii"] = df["in_cdidii_sample"].fillna(False).astype(bool)

    # Presence and positive coverage must agree tract by tract: a policy book
    # with coverage but no policy (or the reverse) would make the level margins
    # describe different tracts while claiming to describe one set.
    n_dis = int((df["pop_nfip_positive"] != df["pop_positive_coverage"]).sum())
    if n_dis:
        raise AssertionError(
            f"{n_dis} tracts disagree between observed policy count and observed "
            f"coverage about NFIP presence. The level margins must describe one "
            f"population.")

    if not include_change_panel:
        df = df.drop(columns=[c for c in _PANEL_Y0 if c in df.columns])

    df.attrs["universe"] = (
        "ACS-valid tracts in the 51 analysis units: poverty_total > 0, "
        "tenure_total > 0, owner_units_total > 0; territories excluded; "
        "zero-policy tracts RETAINED")
    return df


def assert_point_in_time_counting_unit(df: pd.DataFrame) -> dict:
    """Refuse a frame whose 2024 policy counts are not the point-in-time stock.

    Designed to FAIL if a calendar-year-overlap count ever enters the Equity
    stage. It re-reads `dyn_panel_tract.parquet` — which 10_SQ2_indicators.py
    builds through the project's single in-force predicate, a snapshot at 31
    December — and requires the frame's counts to equal it exactly on the
    joined tracts. An overlap-window count is strictly larger than a snapshot
    count for any tract with a mid-year cancellation or replacement, so the
    equality is not a formality: the two definitions differ by about 14% of the
    national book, and the check separates them.
    """
    con = duckdb.connect()
    ref = con.execute(f"""
        SELECT fips11_2020 AS fips, n_policies_y1, n_policies_y0
        FROM read_parquet('{SQ2_PANEL.replace(chr(92), '/')}')
    """).df()
    con.close()
    m = df[["fips", "n_policies_y1"]].merge(ref, on="fips", how="inner",
                                            suffixes=("", "_ref"))
    if m.empty:
        raise AssertionError("counting-unit check joined zero tracts.")
    gap = float((m["n_policies_y1"] - m["n_policies_y1_ref"]).abs().max())
    if gap > 1e-9:
        raise AssertionError(
            f"2024 policy counts differ from the canonical point-in-time panel "
            f"by up to {gap:.6g}. A calendar-year-overlap count must never "
            f"enter the Equity stage.")
    return {"n_joined": int(len(m)), "max_abs_diff": gap,
            "counting_unit": "point-in-time in-force snapshot at 31 December",
            "source": "10_SQ2_indicators.py via sq2_core.in_force_sql"}


def assert_flood_eal_identity(tol: float = 1e-6) -> dict:
    """FLOOD_EALT == CFLD_EALT + IFLD_EALT, checked against the raw NRI table.

    08_NRI.py owns the definition; this asserts that the artefact the Equity
    stage reads still satisfies it, on the tracts where both are defined.
    """
    con = duckdb.connect()
    row = con.execute(f"""
        WITH raw AS (
            SELECT lpad(CAST(TRACTFIPS AS VARCHAR), 11, '0') AS fips,
                   COALESCE(CFLD_EALT, 0) + COALESCE(IFLD_EALT, 0) AS v
            FROM read_csv_auto('{os.path.join(RAW_DIR, "NRI_Table_CensusTracts.csv").replace(chr(92), "/")}',
                               SAMPLE_SIZE=-1)
        ), art AS (
            SELECT fips11 AS fips, FLOOD_EALT AS v
            FROM read_parquet('{NRI_ARTEFACT.replace(chr(92), "/")}')
        )
        SELECT COUNT(*) AS n_joined, MAX(ABS(raw.v - art.v)) AS max_abs_diff
        FROM raw JOIN art ON raw.fips = art.fips
    """).df()
    con.close()
    out = {"n_joined": int(row["n_joined"].iloc[0]),
           "max_abs_diff": float(row["max_abs_diff"].iloc[0]),
           "definition": NRI_DEFINITION, "nri_version": NRI_VERSION}
    if out["max_abs_diff"] > tol:
        raise AssertionError(
            f"FLOOD_EALT != CFLD_EALT + IFLD_EALT on the joined domain "
            f"(max |diff| {out['max_abs_diff']:.6g}).")
    return out


# ---------------------------------------------------------------------------
# Landscape classification (brief §6.2.2, §6.4)
# ---------------------------------------------------------------------------
PRESENCE_CLASSES: tuple[tuple[int, str], ...] = (
    (0, "no observed NFIP policy"),
    (1, "lower positive relative observed NFIP presence"),
    (2, "higher positive relative observed NFIP presence"),
)
PRESENCE_UNDEFINED: int = -1
PRESENCE_UNDEFINED_LABEL: str = (
    "observed NFIP policy present but ratio undefined (no owner-occupied "
    "single-family stock in the tract)")

PRESENCE_CUT_RULE: str = (
    "national MEDIAN of the continuous ratio among tracts that have at least "
    "one observed NFIP policy AND a positive owner-occupied SFH denominator. "
    "DESCRIPTIVE, SAMPLE-RELATIVE and NOT NORMATIVE: it is not a threshold for "
    "adequate insurance and carries no claim about how much protection a tract "
    "ought to hold.")


def add_presence_classes(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Attach the three-way descriptive presence class and return the cutoff.

    The cut is the median of the POSITIVE continuous ratio, computed on the
    tracts where it is defined, and it is returned so it can be written into
    every artefact that uses it rather than recomputed by each consumer.

    50% is deliberately NOT the boundary. The denominator audit measured the
    positive ratio's median at 0.0067 and its 99th percentile at 0.59, so a 50%
    cut sits between the 98th and 99th percentile of the whole distribution,
    selects about 1.5% of tracts, and leaves a "lower" group holding three
    quarters of all tracts spanning two orders of magnitude. It is available as
    a named sensitivity, not as the primary grouping.
    """
    d = df.copy()
    pos = d["pop_nfip_positive"] & d["pop_ratio_defined"]
    vals = d.loc[pos, RATIO_COL].astype(float)
    cut = float(vals.median()) if len(vals) else float("nan")

    cls = np.full(len(d), PRESENCE_UNDEFINED, dtype=int)
    cls[(~d["pop_nfip_positive"]).to_numpy()] = 0
    cls[(pos & (d[RATIO_COL] < cut)).to_numpy()] = 1
    cls[(pos & (d[RATIO_COL] >= cut)).to_numpy()] = 2
    d["presence_class"] = cls
    labels = dict(PRESENCE_CLASSES)
    labels[PRESENCE_UNDEFINED] = PRESENCE_UNDEFINED_LABEL
    d["presence_class_label"] = d["presence_class"].map(labels)

    # Mutually exclusive and exhaustive, checked rather than assumed.
    counts = d["presence_class"].value_counts().to_dict()
    if sum(counts.values()) != len(d):
        raise AssertionError("presence classes do not exhaust the frame.")
    n_zero_with_ratio = int(((d["presence_class"] == 0)
                             & (d[RATIO_COL].fillna(0) > 0)).sum())
    if n_zero_with_ratio:
        raise AssertionError(
            f"{n_zero_with_ratio} tracts classified 'no observed NFIP policy' "
            f"carry a positive ratio.")

    meta = {
        "cut_rule": PRESENCE_CUT_RULE,
        "cut_value": cut,
        "cut_basis_n_tracts": int(len(vals)),
        "ratio_column": RATIO_COL,
        "ratio_label": RATIO_LABEL,
        "ratio_short_label": RATIO_SHORT_LABEL,
        "ratio_formula": RATIO_FORMULA,
        "ratio_denominator": RATIO_DENOMINATOR,
        "not_a_rate": RATIO_NOT_A_RATE,
        "n_class_0_no_observed_nfip": int(counts.get(0, 0)),
        "n_class_1_lower_positive": int(counts.get(1, 0)),
        "n_class_2_higher_positive": int(counts.get(2, 0)),
        "n_ratio_undefined_with_policies": int(counts.get(PRESENCE_UNDEFINED, 0)),
        "n_ratio_gt_1": int(d["ratio_gt_1"].fillna(False).sum()),
        "ratio_clipped": False,
        "zero_policy_tracts_retained": True,
    }
    return d, meta


# High expected flood loss — the hotspot screen (brief §6.4).
HOTSPOT_PRIMARY_PCT: float = 80.0    # top 20% of national tract Flood EAL
HOTSPOT_SENSITIVITY_PCT: float = 90.0  # top 10%
HOTSPOT_LABEL: str = "potential protection-gap hotspot"
HOTSPOT_DEFINITION: str = (
    "high modelled expected annual flood loss (top 20% of the national tract "
    "FLOOD_EALT distribution; top 10% as sensitivity) combined with no or lower "
    "positive relative observed NFIP presence. DESCRIPTIVE: it identifies where "
    "modelled expected loss and observed NFIP protection diverge, and it does "
    "not establish that a tract is underinsured — private flood insurance is "
    "unobserved.")


def add_eal_rank(df: pd.DataFrame) -> pd.DataFrame:
    """National percentile rank of modelled expected annual flood loss.

    Computed over the whole eligible frame, ties averaged. Reported as a rank
    because the level is an unnormalised dollar total whose ranking partly
    tracks tract scale — a caveat that travels with every use of it.
    """
    d = df.copy()
    v = d["flood_eal_raw"].fillna(0.0).astype(float)
    d["flood_eal_pctile"] = 100.0 * v.rank(pct=True, method="average")
    d["high_flood_eal_top20"] = d["flood_eal_pctile"] >= HOTSPOT_PRIMARY_PCT
    d["high_flood_eal_top10"] = d["flood_eal_pctile"] >= HOTSPOT_SENSITIVITY_PCT
    return d


# ---------------------------------------------------------------------------
# Small shared reporting helpers
# ---------------------------------------------------------------------------
ZCRIT: float = float(stats.norm.ppf(0.975))


def tcrit(dof: int) -> float:
    return float(stats.t.ppf(0.975, dof))


def contrast_units(focal: str) -> float:
    """Size of a "+10 percentage point" contrast IN THE FOCAL VARIABLE'S OWN UNITS.

    `poverty_pct` is stored 0-100, so +10 pp is +10 units. The ACS composition
    shares are stored 0-1, so +10 pp is +0.10 units. Getting this wrong inflates
    a share contrast by a factor of 100, which is why it is computed from the
    variable rather than written out at each call site. The convention is
    `sq3_h9_core.contrast_units`'s, kept identical so the CRS block and the
    Equity blocks report the same contrast.

    THE VINTAGE SUFFIX IS STRIPPED FIRST. A units rule that reads the end of a
    column name breaks the moment a column is re-vintaged: `hispanic_share` is
    a share but `hispanic_share_2023` would not have been recognised as one,
    and every baseline-vintage composition contrast would have been reported a
    hundred times too large. The unit belongs to the QUANTITY, not to the year
    it was measured in.
    """
    base = re.sub(r"_(?:19|20)\d{2}$", "", str(focal))
    return 0.10 if base.endswith("_share") else 10.0


def wald_joint(tidy: pd.DataFrame, names, terms) -> dict:
    """Joint Wald test that the named coefficients are all zero.

    Reads beta and the covariance out of `tidy.attrs`, i.e. out of the SAME fit
    whose coefficients are reported — never a refit. Uses the chi-square form,
    which is what a cluster-robust covariance supports.
    """
    idx = [list(names).index(t) for t in terms]
    beta = np.asarray(tidy.attrs["beta"], float)[idx]
    cov = np.asarray(tidy.attrs["cov"], float)[np.ix_(idx, idx)]
    try:
        stat = float(beta @ np.linalg.solve(cov, beta))
    except np.linalg.LinAlgError:
        stat = float(beta @ np.linalg.pinv(cov) @ beta)
    df = len(idx)
    return {"wald_chi2": stat, "wald_df": df,
            "wald_p": float(stats.chi2.sf(stat, df)),
            "wald_terms": ", ".join(terms)}


def dist_row(s: pd.Series, label: str, unit: str = "") -> dict:
    """N / median / IQR / P10 / P90 — the descriptive shape the landscape uses.

    Deliberately not a significance table: PART I describes distributions,
    magnitudes and geography, and a p-value there would invite a verdict the
    block is not entitled to issue.
    """
    v = pd.Series(s).astype(float).dropna()
    if v.empty:
        return {"measure": label, "unit": unit, "n": 0}
    return {
        "measure": label, "unit": unit, "n": int(v.size),
        "mean": float(v.mean()), "sd": float(v.std(ddof=1)) if v.size > 1 else np.nan,
        "p10": float(v.quantile(0.10)), "p25": float(v.quantile(0.25)),
        "median": float(v.median()), "p75": float(v.quantile(0.75)),
        "p90": float(v.quantile(0.90)),
        "iqr": float(v.quantile(0.75) - v.quantile(0.25)),
        "min": float(v.min()), "max": float(v.max()),
    }


def ensure_dirs(*dirs: str) -> None:
    for d in dirs:
        os.makedirs(d, exist_ok=True)
