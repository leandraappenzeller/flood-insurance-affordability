"""
SQ3_CHANGES_CORE.PY — PART III: H6b, the 2023 -> 2024 protection DYNAMICS.

THE HYPOTHESIS
--------------
    H6b. Socioeconomic disadvantage is systematically associated with CHANGES in
    observed NFIP protection between 2023 and 2024 across multiple protection
    margins.

Associational. As with H6a the umbrella wording does not assert that every
margin moves the same way, and one of the four expectations is two-sided.

WHAT 2023 -> 2024 IS, AND WHAT IT IS NOT
-----------------------------------------
Risk Rating 2.0 was FULLY IMPLEMENTED from 1 April 2023. The window this block
describes therefore sits INSIDE the fully implemented RR2.0 period; it is not
"the transition to Risk Rating 2.0", and nothing here identifies an RR2.0
effect. The only defensible reading is: how observed protection CHANGED across
socioeconomic contexts within the fully implemented period. Wording that implies
otherwise is a claim the design cannot support.

THE FOUR CHANGE METRICS ARE CANONICAL — they are not redefined here
--------------------------------------------------------------------
Every formula comes from `sq2_core.indicators_from_component_sums`, the single
source of truth the SQ2 stage owns, applied at tract level through
`sq2_core.ratio_of_sums_indicators`. The eligible panels come from the SQ2
panel's own `in_cer_sample` / `in_cdidii_sample` flags, which
`10_SQ2_indicators.py` writes from `sample_mask` at MIN_POLICIES = 10. Nothing
here invents a denominator rule, and the two panels are deliberately DIFFERENT:

  CER   baseline floor  — n_policies_2023 >= 10; 2024 may be 0, so exits are
                          retained and the extensive margin is complete.
  CDI / CTU / DII_building
        balanced floor  — n_policies >= 10 in BOTH years, so the intensive
                          means are stable.

The four outcomes are NOT forced onto one intersection sample. Doing so would
throw away exactly the tracts whose policy book vanished — the observations the
erosion margin exists to measure.

SIGN CONVENTION (locked upstream, DII_SIGN = +1): POSITIVE IS ADVERSE for all
four.

  CER          = (P_2023 - P_2024) / P_2023               positive = policy erosion
  CDI          = (C_2023 - C_2024) / C_2023               positive = coverage declined
  CTU          = share_contents_2023 - share_contents_2024 positive = contents
                                                           coverage-share decline
  DII_building = (Db_2024 - Db_2023) / Db_2023            positive = building
                                                           deductible increased

CTU is a contents COVERAGE-SHARE change. It is not household take-up, and it is
never called that.

STATUS — AUTHOR APPROVED (frozen 2026-08-19)
--------------------------------------------
The linear associational specification below is the **author-approved primary
H6b model family**: raw-outcome OLS with a linear poverty term, State fixed
effects, county-clustered standard errors and equal-tract weighting — the family
already approved for the 2024 dollar margins.

It was frozen as it stood. The specification was NOT chosen after seeing which
outcomes came out significant, and it is not revised because one of them runs
against its directional expectation: CDI's association is negative, opposite to
what the literature suggested, and that result is preserved untouched. Changing
a model because a coefficient disagreed with an expectation is the failure mode
the freeze exists to prevent.

CONTROL VINTAGE — 2023 BASELINE (frozen 2026-08-19)
---------------------------------------------------
Every time-varying contextual control is taken at the **2023 baseline**, the
start of the change interval:

    X_2023  ->  Delta Protection_(2023 -> 2024)

The reading is therefore: socioeconomic and housing conditions observed at the
BEGINNING of the interval are associated with the tract-level protection change
that follows. The decision is conceptual — baseline conditions temporally
precede the change they are read against, and the rule generalises to any future
(Y0, Y1) pair — not significance-driven.

`flood_eal` is NOT re-vintaged. FEMA's National Risk Index expected annual loss
is the project's fixed modelled expected-loss context, not an annual series, and
manufacturing a 2023 EAL would invent a quantity that does not exist.

The 2024 CONTEMPORANEOUS fit is retained on the same sample as a
**contemporaneous-control sensitivity**. It is not a second primary and not an
alternative primary model: it does not enter the Holm family, the synthesis, the
main figure or any hypothesis reading.

INTERPRETATION — per margin, never an omnibus verdict
------------------------------------------------------
No prespecified omnibus rule for "H6b supported" exists, so none is invented.
Each margin is classified transparently against its own prespecified
expectation by `classify_margin()`, and DII_building — which was two-sided by
design — is never compared against a direction.
"""

from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import sq2_core
import sq3_equity_core as C

# FROZEN 2026-08-19. Both strings used to name an open author decision; both
# decisions are now made, and the strings say what was decided rather than that
# something remains to be.
PRIMARY_SPEC_STATUS: str = "AUTHOR APPROVED — PRIMARY H6b SPECIFICATION"
VINTAGE_STATUS: str = "AUTHOR APPROVED — 2023 BASELINE CONTROLS"
FREEZE_DATE: str = "2026-08-19"

# No omnibus rule was prespecified, so none is manufactured at the freeze. The
# four margins are classified individually; see classify_margin().
UMBRELLA_VERDICT: str = (
    "NOT ISSUED — no omnibus H6b decision rule was prespecified, so the four "
    "margins are reported and classified individually rather than collapsed "
    "into one support statement")

PERIOD_NOTE: str = (
    "2023 -> 2024 sits INSIDE the fully implemented Risk Rating 2.0 period "
    "(RR2.0 was fully implemented from 1 April 2023). This is a change within "
    "that period, NOT a transition to it, and no causal RR2.0 effect is "
    "identified or claimed.")

ECOLOGICAL_NOTE: str = (
    "tract-level association. A coefficient describes how observed protection "
    "changed across tracts that differ in poverty rate; no household is "
    "observed cancelling, reducing or renegotiating anything.")

# ---------------------------------------------------------------------------
# The four change margins
# ---------------------------------------------------------------------------
CHANGE_SPECS: dict[str, dict] = {
    "CER": {
        "test_id": "H6b-1",
        "sample_flag": "pop_cer",
        "sample_rule": ("baseline floor: n_policies_2023 >= 10 (cell-level); "
                        "2024 may be zero, so exits are retained"),
        "formula": "(P_2023 - P_2024) / P_2023",
        "label": "coverage erosion rate — the observed policy base",
        "positive_means": "policy erosion (fewer observed policies in 2024)",
        "unit": "percentage points of the 2023 observed policy base",
        "direction_expected": (
            "positive — higher poverty expected to accompany greater erosion of "
            "the observed policy base"),
    },
    "CDI": {
        "test_id": "H6b-2",
        "sample_flag": "pop_cdidii",
        "sample_rule": ("balanced floor: n_policies >= 10 in BOTH 2023 and 2024 "
                        "(cell-level), so the intensive means are stable"),
        "formula": "(Cbar_2023 - Cbar_2024) / Cbar_2023",
        "label": "coverage decline — mean observed coverage per policy",
        "positive_means": "mean observed coverage per policy declined",
        "unit": "percentage points of 2023 mean coverage per policy",
        "direction_expected": (
            "positive — higher poverty expected to accompany greater "
            "deterioration in coverage depth, but the direct literature support "
            "is weaker than for the policy base"),
    },
    "CTU": {
        "test_id": "H6b-3",
        "sample_flag": "pop_cdidii",
        "sample_rule": ("balanced floor: n_policies >= 10 in BOTH 2023 and 2024 "
                        "(cell-level)"),
        "formula": "share_contents_2023 - share_contents_2024",
        "label": "contents coverage-share change",
        "positive_means": ("the share of observed policies carrying contents "
                           "coverage declined"),
        "unit": "percentage points of the contents coverage share",
        "direction_expected": (
            "positive — higher poverty expected to accompany a greater decline "
            "in contents coverage share; literature-motivated but comparatively "
            "exploratory"),
    },
    "DII_building": {
        "test_id": "H6b-4",
        "sample_flag": "pop_cdidii",
        "sample_rule": ("balanced floor: n_policies >= 10 in BOTH 2023 and 2024 "
                        "(cell-level)"),
        "formula": "(Db_2024 - Db_2023) / Db_2023",
        "label": "building deductible increase — retained risk",
        "positive_means": "the mean observed building deductible increased",
        "unit": "percentage points of the 2023 mean building deductible",
        "direction_expected": (
            "TWO-SIDED — no directional expectation is imposed. Greater "
            "resources can facilitate a higher deductible just as constrained "
            "resources can."),
    },
}

# Both control vintages, fitted on the SAME sample. The 2023 baseline is the
# author-approved primary; the 2024 contemporaneous fit is retained beside it as
# a sensitivity so the comparison the reconstruction built is not lost.
VINTAGES: dict[str, tuple[str, ...]] = {
    "2024_contemporaneous": (C.FOCAL, "log_owner_occ_sfh", "flood_eal"),
    "2023_baseline": ("poverty_pct_2023", "log_owner_occ_sfh_2023", "flood_eal"),
}

#: The author-approved primary control vintage. Everything canonical about H6b
#: — the result table, the Holm family, the synthesis, the main figure — is this
#: one and only this one.
PRIMARY_VINTAGE: str = "2023_baseline"

#: Retained as a supporting comparison. It enters no family, no synthesis and no
#: primary figure.
SENSITIVITY_VINTAGE: str = "2024_contemporaneous"

SENSITIVITY_LABEL: str = "contemporaneous-control sensitivity"
SENSITIVITY_ROLE: str = (
    "SUPPORTING CONTROL-VINTAGE SENSITIVITY. Same outcomes, same sample, same "
    "estimator, controls taken at the 2024 endpoint instead of the 2023 "
    "baseline. It is NOT an alternative primary model: it does not enter the "
    "Holm family, the Equity synthesis, the primary result tables or the main "
    "H6b figure, and no hypothesis reading is taken from it.")

PRIMARY_VINTAGE_NOTE: str = (
    "AUTHOR APPROVED 2026-08-19: every time-varying contextual control is taken "
    "at the 2023 BASELINE, the start of the change interval, so the design "
    "reads X_2023 -> Delta Protection (2023->2024). Baseline conditions "
    "temporally precede the change they are read against. FLOOD_EALT is not "
    "re-vintaged: it is the project's fixed modelled expected-loss context, not "
    "an annual series.")

# FORWARD-COMPATIBLE RULE, documentation only — nothing here implements it.
# For any future change pair (Y0, Y1), the contextual socioeconomic and housing
# controls are taken at Y0:
#     2022 controls -> 2022->2023 changes
#     2023 controls -> 2023->2024 changes
# The 2022 extension is NOT implemented here and config.YEARS is not modified.
FUTURE_PAIR_RULE: str = (
    "for a future change pair (Y0, Y1), take the contextual socioeconomic and "
    "housing controls at Y0. This freeze fixes the 2023->2024 pair; a 2022 "
    "extension would take 2022 controls for 2022->2023 changes, by the same "
    "rule and without re-deciding it.")

FOCAL_BY_VINTAGE: dict[str, str] = {
    "2024_contemporaneous": C.FOCAL,
    "2023_baseline": "poverty_pct_2023",
}


# ---------------------------------------------------------------------------
# Per-margin classification (brief §10) — never an omnibus verdict
# ---------------------------------------------------------------------------
#: The category vocabulary the synthesis reuses, so the two cannot drift.
CATEGORY_EXPECTED: str = "expected-direction association"
CATEGORY_OPPOSITE: str = "opposite-direction association"
CATEGORY_NONE: str = "no clear association"
CATEGORY_TWO_SIDED_POS: str = "two-sided positive association"
CATEGORY_TWO_SIDED_NEG: str = "two-sided negative association"


def _expected_sign(outcome: str) -> "int | None":
    """+1 where the literature expected a positive (adverse) association, None
    where the expectation was deliberately TWO-SIDED.

    Read out of the frozen `direction_expected` string rather than restated, so
    a change to the expectation cannot leave the classifier behind.
    """
    d = CHANGE_SPECS[outcome]["direction_expected"]
    if d.strip().upper().startswith("TWO-SIDED"):
        return None
    return +1 if d.strip().lower().startswith("positive") else -1


def classify_margin(outcome: str, effect: float, ci_low: float,
                    ci_high: float) -> dict:
    """Classify ONE margin against its own prespecified expectation.

    The interval decides, not the point estimate: a coefficient pointing the
    expected way with an interval covering zero is "no clear association", not
    a weak confirmation. DII_building carried a TWO-SIDED substantive
    expectation, so it is never compared against a direction — only the sign of
    a detected association is reported.

    Returns the category, a sentence, and the observed direction. It issues no
    verdict: "consistent with the directional expectation" is a description of
    where the interval sits, not a hypothesis decision.
    """
    excludes_zero = (ci_low > 0) or (ci_high < 0)
    observed = "positive" if effect > 0 else ("negative" if effect < 0 else "zero")
    exp = _expected_sign(outcome)
    label = CHANGE_SPECS[outcome]["label"]
    means = CHANGE_SPECS[outcome]["positive_means"]

    if exp is None:
        if not excludes_zero:
            cat, sentence = CATEGORY_NONE, (
                f"no clear association between tract poverty and {label} was "
                f"detected; the 95% interval covers zero. The substantive "
                f"expectation for this margin was TWO-SIDED, so no direction "
                f"was predicted and none is missing.")
        else:
            cat = (CATEGORY_TWO_SIDED_POS if effect > 0
                   else CATEGORY_TWO_SIDED_NEG)
            cat_word = "positive" if effect > 0 else "negative"
            sentence = (
                f"higher tract poverty is associated with a {cat_word} change "
                f"in {label} ({means} where the value is positive). The "
                f"substantive expectation for this margin was TWO-SIDED, so "
                f"this direction is reported rather than compared against a "
                f"prediction.")
        return {"interpretation_category": cat,
                "observed_direction": observed,
                "expectation_was_two_sided": True,
                "interval_excludes_zero": bool(excludes_zero),
                "interpretation": sentence}

    if not excludes_zero:
        cat = CATEGORY_NONE
        sentence = (f"no clear poverty gradient in {label} was detected; the "
                    f"95% interval covers zero. This is not evidence of no "
                    f"association.")
    elif (effect > 0) == (exp > 0):
        cat = CATEGORY_EXPECTED
        sentence = (f"the association between tract poverty and {label} is "
                    f"consistent with the directional expectation.")
    else:
        cat = CATEGORY_OPPOSITE
        sentence = (f"the association between tract poverty and {label} runs "
                    f"OPPOSITE to the directional expectation. The estimate is "
                    f"preserved as it came out; it is not evidence of better "
                    f"protection, improved coverage, resilience or catch-up, "
                    f"none of which this design can establish.")
    return {"interpretation_category": cat,
            "observed_direction": observed,
            "expectation_was_two_sided": False,
            "interval_excludes_zero": bool(excludes_zero),
            "interpretation": sentence}


# ---------------------------------------------------------------------------
# The change frame
# ---------------------------------------------------------------------------
def build_change_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Attach the four canonical change metrics to the Equity frame.

    The indicators are computed by `sq2_core.ratio_of_sums_indicators`, which
    delegates every formula to `indicators_from_component_sums` — the one place
    the six SQ2 indicator definitions live. Nothing is recomputed here; this
    function only supplies the component sums the SQ2 function expects and joins
    the result back.

    A tract outside BOTH canonical panels keeps its row and carries NaN
    outcomes: which tracts each margin uses is a population FLAG, not a silent
    row deletion.
    """
    need = [f"{c}_y0" for c in sq2_core.SUM_COLS] + [f"{c}_y1" for c in sq2_core.SUM_COLS]
    missing = [c for c in need if c not in frame.columns]
    if missing:
        raise AssertionError(
            f"build_change_frame needs the 2023 component sums; missing {missing}. "
            f"Call build_equity_frame(include_change_panel=True).")

    g = frame[["fips"] + need].copy()
    g = g.rename(columns={"fips": "geo_key"})
    g["n_tracts"] = 1
    ind = sq2_core.ratio_of_sums_indicators(g)
    ind = ind.rename(columns={"geo_key": "fips"})

    keep = ["fips", "CER", "CDI", "CTU", "DII_building", "DII_contents",
            "DII_combined", "P_y0", "P_y1"]
    d = frame.merge(ind[keep], on="fips", how="left", validate="1:1")

    # Report the sign convention as a property of the data, not a comment: a
    # tract that lost every policy must have CER == 1.
    exited = d["pop_cer"] & (d["P_y1"].fillna(0) == 0) & (d["P_y0"].fillna(0) > 0)
    if exited.any():
        bad = float((d.loc[exited, "CER"] - 1.0).abs().max())
        if bad > 1e-9:
            raise AssertionError(
                f"CER sign convention broken: a tract whose observed policy "
                f"book vanished does not carry CER = 1 (max |CER - 1| = {bad:.3e}).")
    return d


def change_sample(d: pd.DataFrame, outcome: str, vintage: str) -> pd.DataFrame:
    """The estimation frame for one change margin under one control vintage.

    Two restrictions and no others: the canonical SQ2 panel flag for that
    outcome, and complete covariates for that vintage. Both are reported in the
    attrition table.
    """
    spec = CHANGE_SPECS[outcome]
    cols = list(VINTAGES[vintage])
    sub = d[d[spec["sample_flag"]]]
    sub = sub[sub[outcome].notna()]
    sub = sub.dropna(subset=cols)
    return sub.reset_index(drop=True)


def fit_change_margin(d: pd.DataFrame, outcome: str, vintage: str,
                      family: str, focal_extra: "list[str] | None" = None,
                      spec_label: str = "primary",
                      primary: bool = True) -> dict:
    """OLS of one change metric on poverty (+ optional extra focal terms).

    *focal_extra* is what PART V uses to add the racial/ethnic composition
    shares: the same fitter, the same sample rule, the same clustering, so an
    R1/R2 estimate cannot come from a quietly different model than the poverty
    gradient printed beside it.

    Outcomes are expressed in PERCENTAGE POINTS (x100). CER, CDI and
    DII_building are relative changes and CTU is a difference of shares, so
    "percentage points" means different things across the four — which is why
    each row carries its own `effect_unit` and why the four are never placed on
    one axis without an interpretable transformation.
    """
    spec = CHANGE_SPECS[outcome]
    focal = FOCAL_BY_VINTAGE[vintage]
    cols = list(VINTAGES[vintage])
    if focal_extra:
        cols = cols + list(focal_extra)
    sub = d.dropna(subset=cols + [outcome]).reset_index(drop=True)

    y = 100.0 * sub[outcome].to_numpy(float)
    county = sub["county"].to_numpy()
    X, names = C.design(sub, cols, primary=primary)

    tidy = C.ols(y, X, names, cluster=county)
    dof = int(tidy.attrs["df_t"])
    tc = C.tcrit(dof)
    i = names.index(focal)
    r = tidy.iloc[i]
    b, se = float(r["coef"]), float(r["se"])
    lo, hi = b - tc * se, b + tc * se
    n, k = X.shape
    r2 = float(tidy.attrs["r2"])

    row = {
        "test_id": spec["test_id"],
        "outcome": outcome,
        "outcome_label": spec["label"],
        "outcome_formula": spec["formula"],
        "positive_means": spec["positive_means"],
        "estimand": (f"conditional association between the tract poverty rate "
                     f"and {spec['label']}, 2023 to 2024"),
        "population": spec["sample_rule"],
        "spec": spec_label,
        "control_vintage": vintage,
        "n_tracts": n,
        "n_counties": int(pd.unique(county).size),
        "n_states": int(sub["state_fips"].nunique()),
        "model_family": "raw-outcome OLS, linear poverty term",
        "poverty_scale": "+10 percentage points of the tract poverty rate",
        "poverty_form": "linear",
        "weighting": "equal tract",
        "state_fe": True,
        "controls": " + ".join(cols) + " + State FE",
        "inference": "county-clustered",
        "effect": 10.0 * b,
        "effect_unit": spec["unit"],
        "cluster_se": 10.0 * se,
        "ci_low": 10.0 * lo,
        "ci_high": 10.0 * hi,
        "p_raw": float(r["p"]),
        "dof_cluster": dof,
        "coef_per_pp": b, "se_per_pp": se,
        "r2": r2, "adj_r2": 1.0 - (1.0 - r2) * (n - 1) / (n - k), "k": k,
        "mean_outcome_pp": float(y.mean()),
        "median_outcome_pp": float(np.median(y)),
        "holm_family": family,
        "direction_expected": spec["direction_expected"],
        "status": (PRIMARY_SPEC_STATUS if vintage == PRIMARY_VINTAGE
                   else SENSITIVITY_ROLE),
        "control_vintage_status": VINTAGE_STATUS,
        "control_vintage_role": ("PRIMARY" if vintage == PRIMARY_VINTAGE
                                 else "SENSITIVITY"),
        "freeze_date": FREEZE_DATE,
        "umbrella_verdict": UMBRELLA_VERDICT,
        "confirmatory": False,
        "period_note": PERIOD_NOTE,
        "ecological_note": ECOLOGICAL_NOTE,
        "metric_source": ("sq2_core.indicators_from_component_sums via "
                          "ratio_of_sums_indicators — the canonical SQ2 "
                          "definitions, not redefined here"),
        "sample_source": ("dyn_panel_tract.parquet in_cer_sample / "
                          "in_cdidii_sample, written by 10_SQ2_indicators.py "
                          "at MIN_POLICIES = 10"),
    }
    row.update(classify_margin(outcome, row["effect"], row["ci_low"],
                               row["ci_high"]))

    coeffs = tidy[~tidy["term"].str.startswith("state_")].copy()
    coeffs.insert(0, "outcome", outcome)
    coeffs.insert(1, "control_vintage", vintage)
    coeffs["spec"] = spec_label
    coeffs["status"] = (PRIMARY_SPEC_STATUS if vintage == PRIMARY_VINTAGE
                        else SENSITIVITY_ROLE)
    return {"row": row, "coeffs": coeffs, "frame": sub, "tidy": tidy,
            "names": names}


def fit_all_changes(d: pd.DataFrame,
                    registry: C.MultiplicityRegistry) -> dict:
    """The four change margins, under BOTH control vintages.

    Both vintages are fitted on the SAME sample per margin — the sample is built
    once from the canonical panel flag and the union of both vintages'
    covariates — so the vintage comparison is a comparison of specifications and
    not of populations.
    """
    rows, coeff_frames, fits = [], [], {}
    vintage_rows = []

    for _test_id, outcome in C.H6B_MARGINS:
        spec = CHANGE_SPECS[outcome]
        # One sample for both vintages: every covariate either vintage needs.
        allcols = sorted({c for v in VINTAGES.values() for c in v})
        base = d[d[spec["sample_flag"]]]
        base = base[base[outcome].notna()].dropna(subset=allcols).reset_index(drop=True)

        per_vintage = {}
        for vintage in VINTAGES:
            fam = C.H6B_FAMILY if vintage == PRIMARY_VINTAGE else C.NO_FAMILY
            res = fit_change_margin(base, outcome, vintage, fam)
            res["row"]["common_sample_for_vintage_comparison"] = True
            per_vintage[vintage] = res
            if vintage == PRIMARY_VINTAGE:
                rows.append(res["row"])
                coeff_frames.append(res["coeffs"])
                registry.add(C.H6B_FAMILY, spec["test_id"], outcome,
                             res["row"]["p_raw"], C.PRIMARY_ASSOC,
                             verdict_allowed=True)
            else:
                vintage_rows.append(res["row"])

        fits[outcome] = per_vintage

    table = pd.DataFrame(rows)
    table["primary_vintage_note"] = PRIMARY_VINTAGE_NOTE
    table["future_pair_rule"] = FUTURE_PAIR_RULE

    # The vintage diagnostic: both specifications side by side, plus a Holm
    # family recomputed on the 2023-baseline set so the comparison is like for
    # like rather than adjusted against unadjusted.
    alt = pd.DataFrame(vintage_rows)
    if not alt.empty:
        # Adjusted WITHIN the sensitivity block so it can be read like for like
        # against the primary family. It is NOT a second Holm family: the
        # multiplicity registry holds four tests, all of them primary.
        alt["p_holm_within_sensitivity_block"] = C.holm(alt["p_raw"].tolist())
        alt["role"] = SENSITIVITY_ROLE
        alt["label"] = SENSITIVITY_LABEL
        alt["enters_holm_family"] = False
        alt["enters_synthesis"] = False
        alt["enters_primary_figure"] = False
    return {"table": table, "alt_vintage_table": alt, "fits": fits,
            "coeffs": pd.concat(coeff_frames, ignore_index=True)}


def vintage_comparison(res: dict) -> pd.DataFrame:
    """One row per margin: both vintages' effects and how far apart they are.

    Reported so the open decision is visible as a measured quantity. Nothing is
    selected on it.
    """
    rows = []
    for _test_id, outcome in C.H6B_MARGINS:
        a = res["fits"][outcome]["2024_contemporaneous"]["row"]
        b = res["fits"][outcome]["2023_baseline"]["row"]
        ea, eb = float(a["effect"]), float(b["effect"])
        rel = abs(ea - eb) / abs(eb) if eb != 0 else np.nan
        rows.append({
            "test_id": a["test_id"], "outcome": outcome,
            "decision_id": "H6B_CONTROL_VINTAGE",
            "status": VINTAGE_STATUS,
            "frozen_choice": "2023 baseline",
            "freeze_date": FREEZE_DATE,
            "n_tracts": a["n_tracts"], "n_counties": a["n_counties"],
            "effect_2024_contemporaneous": ea,
            "ci_low_2024": a["ci_low"], "ci_high_2024": a["ci_high"],
            "p_raw_2024": a["p_raw"],
            "effect_2023_baseline": eb,
            "ci_low_2023": b["ci_low"], "ci_high_2023": b["ci_high"],
            "p_raw_2023": b["p_raw"],
            "effect_unit": a["effect_unit"],
            "relative_difference": rel,
            "sign_agrees": bool(np.sign(ea) == np.sign(eb)),
            "both_ci_exclude_zero": bool(
                ((a["ci_low"] > 0) or (a["ci_high"] < 0))
                and ((b["ci_low"] > 0) or (b["ci_high"] < 0))),
            "note": ("both vintages fitted on the SAME sample. The 2023 "
                     "baseline is the author-approved primary; the 2024 "
                     "contemporaneous fit is the retained sensitivity. The "
                     "choice was conceptual — baseline conditions precede the "
                     "change they are read against — and NO selection was made "
                     "on the numbers in this table."),
        })
    return pd.DataFrame(rows)


def change_attrition(d: pd.DataFrame, registry: C.SampleRegistry) -> pd.DataFrame:
    """Per-outcome attrition, from the eligible universe to the fitted sample."""
    allcols = sorted({c for v in VINTAGES.values() for c in v})
    for _test_id, outcome in C.H6B_MARGINS:
        spec = CHANGE_SPECS[outcome]
        registry.add(outcome, "1. eligible ACS-valid tract universe", len(d),
                     d["county"].nunique(), d.attrs.get("universe", ""))
        s1 = d[d[spec["sample_flag"]]]
        registry.add(outcome, f"2. canonical SQ2 panel ({spec['sample_flag']})",
                     len(s1), s1["county"].nunique(), spec["sample_rule"])
        s2 = s1[s1[outcome].notna()]
        registry.add(outcome, "3. change metric defined", len(s2),
                     s2["county"].nunique(),
                     "the indicator is undefined where its 2023 denominator is "
                     "zero or missing")
        s3 = s2.dropna(subset=allcols)
        registry.add(outcome, "4. covariates complete (both vintages)", len(s3),
                     s3["county"].nunique(),
                     "the common sample used for the vintage comparison")
    return registry.frame()
