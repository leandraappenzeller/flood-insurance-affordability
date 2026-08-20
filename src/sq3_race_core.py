"""
SQ3_RACE_CORE.PY — PART V: racial/ethnic distributional equity.

WHY THIS IS ITS OWN PART
------------------------
Racial and ethnic composition is an INDEPENDENT dimension of the Equity
question, not a sub-block of the CRS analysis it used to live inside. Burying it
there made it look like a property of one institutional programme; it is a
property of the distribution of observed NFIP protection itself.

THE ECOLOGICAL RULE, WHICH IS THE WHOLE INTERPRETATION
-------------------------------------------------------
Every variable here is a TRACT-LEVEL POPULATION SHARE. A coefficient says how
observed NFIP protection differs across tracts that differ in composition. It
says nothing about any household, and nothing in this module can support a
sentence of the form "Black households purchase less" or "Hispanic households
reduce coverage". The defensible wording is: *tracts with higher Black
non-Hispanic population shares show lower/higher observed ...*.

White non-Hispanic share is the OMITTED reference wherever a regression needs
one: the four included shares plus the reference sum to one by construction, so
all five cannot enter together.

THREE BLOCKS
------------
  §11.1 RISK CONTEXT — DESCRIPTIVE.
        How modelled expected annual flood loss varies with tract composition.
        No directional hypothesis, no causal reading.

  §11.2 2024 PROTECTION — DESCRIPTIVE / SUPPORTING.
        The four 2024 protection margins described across composition. This is
        NOT a second confirmatory family of four; it is description of the same
        margins along a different axis.

  §11.3 2023 -> 2024 CHANGES — ASSOCIATIONAL EXTENSION, two prespecified
        specifications:

        R1  composition + expected flood-loss context + housing context + State FE
            WITHOUT poverty.
            Reads as: the observed racial/ethnic socio-spatial distribution of
            change. R1 is NOT an inadequately controlled model — it answers a
            distributional question, and adding poverty would answer a
            different one.

        R2  R1 + tract poverty.
            Reads as: composition associations CONDITIONAL ON tract poverty.
            R2 is NOT "the true race effect", and R1 -> R2 is NOT a mediation
            analysis. No indirect effect is computed and none is claimed.

        NO poverty x composition interaction is fitted anywhere.

        TEMPORAL ALIGNMENT (2026-08-19). Composition, poverty and housing
        context are all measured at the 2023 BASELINE, the start of the change
        interval, under the project's frozen X(Y0) -> Delta Y rule. Modelled
        expected annual flood loss is a fixed context and is not re-vintaged.
        The 2024 LEVEL blocks above deliberately keep 2024 composition: they
        describe 2024 protection, and describing it with 2023 population shares
        would be the mirror-image error.

INFERENCE
---------
County-clustered, with a joint compositional Wald test read out of the same fit
whose coefficients are reported. This block declares NO new multiplicity family:
it is SUPPORTING_ASSOCIATIONAL throughout, and no verdict is issued. Promoting
it would be an author decision, not an agent one.
"""

from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import sq3_equity_core as C
import sq3_changes_core as CH
import sq3_levels_core as L

RACE_COLS: tuple[str, ...] = tuple(c for c, _ in C.RACE_SHARES)
RACE_LABELS: dict[str, str] = dict(C.RACE_SHARES)
REFERENCE_COL, REFERENCE_LABEL = C.RACE_REFERENCE

# ---------------------------------------------------------------------------
# Composition vintage — two blocks, two answers, and the difference is the point
# ---------------------------------------------------------------------------
#: §11.1 and §11.2 describe 2024 protection LEVELS, so they use 2024
#: composition. §11.3 models the 2023->2024 CHANGE, so under
#: `CHANGE_ANALYSIS_CONTROL_TIMING` it conditions on the 2023 BASELINE
#: composition. Re-vintaging the whole module would have been the easy mistake:
#: it would have described 2024 protection levels using 2023 population shares.
LEVEL_COMPOSITION_VINTAGE: str = "2024"
CHANGE_COMPOSITION_VINTAGE: str = "2023"

CHANGE_VINTAGE_NOTE: str = (
    "tract racial/ethnic composition and every time-varying contextual "
    "covariate are measured at the BEGINNING of the 2023->2024 change "
    "interval. Modelled expected annual flood loss is a fixed context and is "
    "not re-vintaged.")

R2_CONDITIONING_NOTE: str = (
    "conditional on BASELINE 2023 tract poverty — not on 'current' poverty, "
    "which would be ambiguous about which end of the interval it means.")


def race_cols(vintage: str = LEVEL_COMPOSITION_VINTAGE) -> tuple[str, ...]:
    """The four INCLUDED composition shares at *vintage*, reference omitted."""
    return tuple(c for c in C.RACE_SHARE_COLUMNS[vintage]
                 if not c.startswith("white_nh_share"))


def reference_col(vintage: str = LEVEL_COMPOSITION_VINTAGE) -> str:
    """The omitted White non-Hispanic reference column at *vintage*."""
    return next(c for c in C.RACE_SHARE_COLUMNS[vintage]
                if c.startswith("white_nh_share"))


def _label_of(col: str) -> str:
    """The published label of a composition column, whatever its vintage."""
    base = col[:-len(C.BASELINE_SUFFIX)] if col.endswith(C.BASELINE_SUFFIX) else col
    return RACE_LABELS.get(base, REFERENCE_LABEL)


def _validity_flag(vintage: str) -> str:
    return ("pop_race_valid" if vintage == LEVEL_COMPOSITION_VINTAGE
            else f"pop_race_valid_{vintage}")

SPEC_R1: str = "R1_distributional"
SPEC_R2: str = "R2_conditional_on_poverty"

SPEC_MEANING: dict[str, str] = {
    SPEC_R1: (
        "DISTRIBUTIONAL ASSOCIATION. Composition shares, expected flood-loss "
        "context, owner-occupied single-family housing stock and State fixed "
        "effects, WITHOUT tract poverty. It describes the observed "
        "racial/ethnic socio-spatial distribution of change. It is not an "
        "inadequately controlled version of R2: it answers a different "
        "question."),
    SPEC_R2: (
        "CONDITIONAL SOCIOECONOMIC COMPARISON. R1 plus the BASELINE 2023 tract "
        "poverty rate. It describes composition associations CONDITIONAL ON "
        "BASELINE 2023 poverty — not on 'current' poverty, which would be "
        "ambiguous about which end of the change interval it means. It is not "
        "'the true race effect', and the movement from R1 to R2 is not a "
        "mediation decomposition — no indirect effect is estimated and none is "
        "claimed."),
}

CONTRAST: str = "+10 percentage points of the tract population share"
NO_INTERACTION_NOTE: str = (
    "no poverty x composition interaction is fitted. The two specifications "
    "answer a distributional and a conditional question respectively; an "
    "interaction would answer a third one that nothing in the design motivates.")


def _race_frame(d: pd.DataFrame,
                vintage: str = LEVEL_COMPOSITION_VINTAGE) -> pd.DataFrame:
    """Rows with a usable composition vector AT THE GIVEN VINTAGE.

    A tract with no population in that year has no composition for it, so it is
    absent rather than carried as a row of zeros. The identity check below runs
    at whichever vintage is asked for, so a mis-specified vintage fails loudly
    instead of silently mixing years.
    """
    need = list(race_cols(vintage)) + [reference_col(vintage)]
    sub = d[d[_validity_flag(vintage)]].dropna(subset=need).copy()
    tot = sub[need].sum(axis=1)
    off = float((tot - 1.0).abs().max())
    if off > 1e-6:
        raise AssertionError(
            f"the four included {vintage} composition shares plus the White "
            f"non-Hispanic reference do not sum to 1 (max |sum - 1| = "
            f"{off:.3e}). The omitted reference must be exactly the complement "
            f"of what is included.")
    return sub.reset_index(drop=True)


# ---------------------------------------------------------------------------
# §11.1 — risk context, descriptive
# ---------------------------------------------------------------------------
def risk_context_by_composition(d: pd.DataFrame, n_bins: int = 5) -> pd.DataFrame:
    """Modelled expected annual flood loss across composition quintiles.

    DESCRIPTIVE. No model, no test, no direction. The percentile rank is
    reported beside the dollar level because the level is an unnormalised dollar
    total whose ranking partly tracks tract scale.
    """
    # 2024 composition, explicitly: this block describes 2024 flood-loss
    # context across 2024 population shares.
    sub = _race_frame(d, LEVEL_COMPOSITION_VINTAGE)
    rows = []
    for col in list(RACE_COLS) + [REFERENCE_COL]:
        q = pd.qcut(sub[col], n_bins, labels=False, duplicates="drop") + 1
        g = sub.assign(_q=q).groupby("_q")
        for qi, grp in g:
            rows.append({
                "composition_variable": col,
                "composition_label": RACE_LABELS.get(col, REFERENCE_LABEL),
                "quintile": int(qi),
                "n_tracts": int(len(grp)),
                "mean_share": float(grp[col].mean()),
                "median_flood_eal_dollars": float(grp["flood_eal_raw"].median()),
                "mean_flood_eal_dollars": float(grp["flood_eal_raw"].mean()),
                "p90_flood_eal_dollars": float(grp["flood_eal_raw"].quantile(0.90)),
                "median_flood_eal_national_pctile": float(grp["flood_eal_pctile"].median()),
                "share_high_flood_eal_top20": float(grp["high_flood_eal_top20"].mean()),
                "median_poverty_pct": float(grp[C.FOCAL].median()),
                "risk_measure": C.NRI_LABEL,
                "risk_definition": C.NRI_DEFINITION,
                "risk_caveat": C.NRI_BUILDING_SHARE_NOTE,
                "status": C.DESCRIPTIVE,
                "composition_vintage": LEVEL_COMPOSITION_VINTAGE,
                "ecological_note": C.RACE_ECOLOGICAL_NOTE,
            })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# §11.2 — 2024 protection margins, descriptive across composition
# ---------------------------------------------------------------------------
def levels_by_composition(frame: pd.DataFrame, n_bins: int = 5) -> pd.DataFrame:
    """The four 2024 margins described across composition quintiles.

    SUPPORTING / DESCRIPTIVE — deliberately not a second family of four tests.
    Each margin is summarised on its OWN population, which is why the n column
    differs down the table.
    """
    rows = []
    margins = (
        ("any_nfip_2024", "any_nfip_2024", "share of tracts with an observed NFIP policy"),
        (L.CPP_OUTCOME, L.CPP_OUTCOME, "average observed coverage per policy ($)"),
        (L.CCS_OUTCOME, L.CCS_OUTCOME, "contents coverage share"),
        (L.BD_OUTCOME, L.BD_OUTCOME, "average observed building deductible per policy ($)"),
    )
    for outcome, col, label in margins:
        d = L._attach_outcomes(L.margin_sample(frame, outcome))
        # 2024 composition, explicitly: these are 2024 protection LEVELS.
        sub = _race_frame(d, LEVEL_COMPOSITION_VINTAGE)
        for rcol in list(RACE_COLS) + [REFERENCE_COL]:
            q = pd.qcut(sub[rcol], n_bins, labels=False, duplicates="drop") + 1
            for qi, grp in sub.assign(_q=q).groupby("_q"):
                v = grp[col].astype(float).dropna()
                rows.append({
                    "outcome": outcome, "outcome_label": label,
                    "population": L.POPULATION.get(outcome, ""),
                    "composition_variable": rcol,
                    "composition_label": RACE_LABELS.get(rcol, REFERENCE_LABEL),
                    "quintile": int(qi), "n_tracts": int(len(grp)),
                    "mean_share": float(grp[rcol].mean()),
                    "mean_outcome": float(v.mean()) if len(v) else np.nan,
                    "median_outcome": float(v.median()) if len(v) else np.nan,
                    "p25_outcome": float(v.quantile(0.25)) if len(v) else np.nan,
                    "p75_outcome": float(v.quantile(0.75)) if len(v) else np.nan,
                    "median_poverty_pct": float(grp[C.FOCAL].median()),
                    "status": C.DESCRIPTIVE,
                    "composition_vintage": LEVEL_COMPOSITION_VINTAGE,
                    "role": ("description of a primary margin along a second "
                             "axis; NOT an additional confirmatory family"),
                    "ecological_note": C.RACE_ECOLOGICAL_NOTE,
                })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# §11.3 — the R1 / R2 change extension
# ---------------------------------------------------------------------------
#: The control vintage the CHANGE models condition on. ALIGNED 2026-08-19 to
#: the project's frozen temporal rule for change analyses.
#:
#: The 2026-08-19 result freeze moved H6b's primary controls to the 2023
#: baseline but explicitly forbade this supporting block from moving with it, so
#: it was pinned at 2024 and the resulting inconsistency was recorded as an open
#: alignment question. That question is now answered: the baseline-year rule
#: applies to EVERY tract-level change model, primary and supporting alike, so
#: this block reads `CH.PRIMARY_VINTAGE` again.
#:
#: The 2024 LEVEL blocks are unaffected — see LEVEL_COMPOSITION_VINTAGE.
RACE_CONTROL_VINTAGE: str = CH.PRIMARY_VINTAGE
RACE_VINTAGE_NOTE: str = (
    "conditioned on 2023 BASELINE controls, in line with the frozen "
    "X(Y0) -> Delta Y rule for tract-level change models. Composition, poverty "
    "and housing context are all measured at the start of the 2023->2024 "
    "interval; modelled expected annual flood loss is a fixed context and is "
    "not re-vintaged.")


def fit_race_change(d: pd.DataFrame, outcome: str, spec: str,
                    vintage: str = RACE_CONTROL_VINTAGE) -> dict:
    """One composition specification for one change margin.

    Uses `sq3_changes_core.fit_change_margin`'s design and clustering, so an R1
    or R2 estimate cannot come from a quietly different model than the poverty
    gradient reported beside it. The reported quantity per composition share is
    the coefficient rescaled to +10 percentage points of that share.
    """
    if spec not in (SPEC_R1, SPEC_R2):
        raise ValueError(f"unknown race specification {spec!r}")
    cspec = CH.CHANGE_SPECS[outcome]
    focal = CH.FOCAL_BY_VINTAGE[vintage]
    comp_vintage = (CHANGE_COMPOSITION_VINTAGE
                    if vintage == CH.PRIMARY_VINTAGE
                    else LEVEL_COMPOSITION_VINTAGE)

    base_controls = [c for c in CH.VINTAGES[vintage] if c != focal]
    cols = list(race_cols(comp_vintage)) + base_controls
    if spec == SPEC_R2:
        cols = cols + [focal]

    sub = _race_frame(d[d[cspec["sample_flag"]]], comp_vintage)
    sub = sub.dropna(subset=cols + [outcome]).reset_index(drop=True)

    y = 100.0 * sub[outcome].to_numpy(float)
    county = sub["county"].to_numpy()
    X, names = C.design(sub, cols, primary=True)
    tidy = C.ols(y, X, names, cluster=county)
    dof = int(tidy.attrs["df_t"])
    tc = C.tcrit(dof)
    joint = C.wald_joint(tidy, names, list(race_cols(comp_vintage)))

    rows = []
    for rcol in race_cols(comp_vintage):
        i = names.index(rcol)
        r = tidy.iloc[i]
        b, se = float(r["coef"]), float(r["se"])
        u = C.contrast_units(rcol)
        rows.append({
            "outcome": outcome,
            "outcome_label": cspec["label"],
            "positive_means": cspec["positive_means"],
            "spec": spec, "spec_meaning": SPEC_MEANING[spec],
            "control_vintage": vintage,
            "composition_variable": rcol,
            "composition_label": _label_of(rcol),
            "composition_vintage": comp_vintage,
            "reference_category": REFERENCE_LABEL,
            "reference_variable": reference_col(comp_vintage),
            "change_interval": "2023->2024",
            "control_timing": C.CHANGE_ANALYSIS_CONTROL_TIMING,
            "contrast": CONTRAST,
            "contrast_units": u,
            "effect": u * b,
            "effect_unit": cspec["unit"],
            "cluster_se": u * se,
            "ci_low": u * (b - tc * se),
            "ci_high": u * (b + tc * se),
            "p_raw": float(r["p"]),
            "coef_per_unit_share": b, "se_per_unit_share": se,
            "n_tracts": int(len(sub)),
            "n_counties": int(pd.unique(county).size),
            "n_states": int(sub["state_fips"].nunique()),
            "model_family": "raw-outcome OLS, linear composition shares",
            "controls": " + ".join(cols) + " + State FE",
            "state_fe": True,
            "inference": "county-clustered",
            "status": C.SUPPORTING_ASSOC,
            "holm_family": C.NO_FAMILY,
            "verdict": "NOT ISSUED — supporting associational block",
            "confirmatory": False,
            "joint_composition_wald_chi2": joint["wald_chi2"],
            "joint_composition_wald_df": joint["wald_df"],
            "joint_composition_wald_p": joint["wald_p"],
            "no_interaction_note": NO_INTERACTION_NOTE,
            "control_vintage_note": RACE_VINTAGE_NOTE,
            "temporal_alignment_note": CHANGE_VINTAGE_NOTE,
            "r2_conditioning_note": (R2_CONDITIONING_NOTE
                                     if spec == SPEC_R2 else "not applicable"),
            "fixed_context_note": C.FIXED_CONTEXT_NOTE,
            "period_note": CH.PERIOD_NOTE,
            "ecological_note": C.RACE_ECOLOGICAL_NOTE,
            "mediation_note": (
                "R1 -> R2 is not a mediation analysis and no indirect effect is "
                "computed; R2 is not 'the true race effect'"),
        })
    coeffs = tidy[~tidy["term"].str.startswith("state_")].copy()
    coeffs.insert(0, "outcome", outcome)
    coeffs.insert(1, "spec", spec)
    return {"table": pd.DataFrame(rows), "coeffs": coeffs, "joint": joint,
            "frame": sub, "tidy": tidy, "names": names}


def fit_race_extension(d: pd.DataFrame) -> dict:
    """R1 and R2 over all four change margins.

    Eight fits, thirty-two composition coefficients, ONE status: supporting
    associational. No multiplicity family is declared for them — declaring one
    would imply a confirmatory reading the author has not authorised — and the
    joint compositional test is reported per fit so the block is not read one
    coefficient at a time.
    """
    tables, coeffs, joints = [], [], []
    for _test_id, outcome in C.H6B_MARGINS:
        for spec in (SPEC_R1, SPEC_R2):
            res = fit_race_change(d, outcome, spec)
            tables.append(res["table"])
            coeffs.append(res["coeffs"])
            j = dict(res["joint"])
            j.update({"outcome": outcome, "spec": spec,
                      "spec_meaning": SPEC_MEANING[spec],
                      "n_tracts": int(len(res["frame"])),
                      "n_counties": int(res["frame"]["county"].nunique()),
                      "status": C.SUPPORTING_ASSOC,
                      "interpretation": (
                          "joint test that all four included composition shares "
                          "are zero, against the omitted White non-Hispanic "
                          "reference. Read before any single coefficient.")})
            joints.append(j)
    return {"table": pd.concat(tables, ignore_index=True),
            "coeffs": pd.concat(coeffs, ignore_index=True),
            "joint": pd.DataFrame(joints)}


def r1_r2_movement(res: dict) -> pd.DataFrame:
    """How each composition coefficient moves from R1 to R2 — DESCRIPTIVE ONLY.

    Reported because a reader will compare the two tables anyway, and reporting
    the difference explicitly is the honest way to say what it is NOT: it is not
    a mediated effect, not an indirect effect, and not evidence that poverty
    "explains" a composition association. It is the arithmetic difference
    between two coefficients from two models that answer different questions.
    """
    t = res["table"]
    a = t[t["spec"] == SPEC_R1].set_index(["outcome", "composition_variable"])
    b = t[t["spec"] == SPEC_R2].set_index(["outcome", "composition_variable"])
    idx = a.index.intersection(b.index)
    out = pd.DataFrame({
        "outcome": [i[0] for i in idx],
        "composition_variable": [i[1] for i in idx],
        "composition_label": [_label_of(i[1]) for i in idx],
        "effect_R1": a.loc[idx, "effect"].to_numpy(),
        "effect_R2": b.loc[idx, "effect"].to_numpy(),
        "effect_unit": a.loc[idx, "effect_unit"].to_numpy(),
        "ci_excludes_zero_R1": ((a.loc[idx, "ci_low"] > 0)
                                | (a.loc[idx, "ci_high"] < 0)).to_numpy(),
        "ci_excludes_zero_R2": ((b.loc[idx, "ci_low"] > 0)
                                | (b.loc[idx, "ci_high"] < 0)).to_numpy(),
    })
    out["difference_R2_minus_R1"] = out["effect_R2"] - out["effect_R1"]
    out["status"] = C.DESCRIPTIVE
    out["not_mediation"] = (
        "the arithmetic difference between two coefficients from two models "
        "answering different questions. NOT a mediated or indirect effect, and "
        "not evidence that poverty explains a composition association.")
    return out
