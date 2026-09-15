"""
11E_SQ3_APPENDIX_MANDATORY_PURCHASE.PY — APPENDIX: recorded mandatory-purchase
status and the 2023 -> 2024 protection changes.

STATUS: APPENDIX_EXPLORATORY. NO VERDICT. NOT A HYPOTHESIS.
------------------------------------------------------------
The former H8 left the main SQ3 hypothesis architecture in the Equity
reconstruction. What survives is this exploratory appendix, and it is bounded
tightly enough that it cannot be read as anything else: there is no H8, no
"H8 supported", no confirmatory family, and no membership in either Equity
multiplicity family.

THE EXPOSURE, AND WHY IT IS FIXED AT 2023
------------------------------------------
    mandatory_share_2023 = (2023 in-force policies with mandatoryPurchaseFlag
                            recorded true) / (2023 in-force policies)

A FIXED BASELINE COMPOSITION, never a change and never a policy-status grouping.
The data gate that authorised this framing measured four things, and each one
constrains what may be said:

  1. ADMINISTRATIVE RECORDING IS UNSTABLE. The recorded-mandatory share falls
     13.684% -> 12.684% in one year (-1.00 pp, -7.3% relative). A shift-share
     decomposition attributes -1.327 pp — 132.7% of the total — to WITHIN-stratum
     recording change, and +0.363 pp to composition in the OPPOSITE direction.
     52 of 55 jurisdictions fall. The movement is a recording change, not a
     change in who is required to insure.

  2. THE CHANGE IN FLAG PREVALENCE IS PATTERNED. The drift is about 3.4x larger
     in the highest-poverty quintile (-1.41 pp) than in the lowest (-0.42 pp).
     An exposure defined on the CHANGE would therefore be correlated with the
     focal variable through the recording process itself.

  3. THERE IS NO POLICY-LEVEL 2023 -> 2024 LINKAGE. The two snapshots share ZERO
     `id` values, so no status-transition matrix can be built and a fall in a
     tract's recorded-mandatory count cannot be separated into exit versus
     re-recording at renewal.

  4. FALSE IS NOT "VOLUNTARY". FEMA documents only Yes/No with no unknown value,
     so a policy whose lender requirement was never affirmatively recorded is
     indistinguishable from one recorded as not required. The categories are
     RECORDED MANDATORY-PURCHASE STATUS throughout — never "mandatory
     households" versus "voluntary households".

Together these make any mandatory-versus-voluntary CAUSAL reading unavailable.
What the appendix can say is descriptive and conditional: among tracts whose
2023 policy book recorded a higher share of lender-required policies, did
observed protection change differently?

OUTCOMES
--------
The four canonical SQ2 change metrics, on their own canonical panels, exactly as
PART III defines them: CER, CDI, CTU, DII_building. Positive is adverse for all
four.

TEMPORAL ALIGNMENT (2026-08-19)
--------------------------------
Every time-varying contextual control is measured at the 2023 BASELINE, under
the project's frozen rule for change models. The exposure was already fixed at
2023, so the design reads

    MandatoryShare(2023), X(2023)  ->  Delta Protection (2023 -> 2024)

which replaces the earlier mixed timing where a fixed 2023 exposure was read
against 2024 controls.

MODEL
-----
The same specification PART III uses — raw-outcome OLS, linear exposure,
State fixed effects, county-clustered standard errors, equal-tract weighting —
with the mandatory-purchase share as an ADDITIONAL regressor beside the tract
poverty rate rather than in place of it. Two specifications:

    A   exposure + the PART III construct-role controls (no poverty)
    B   A + BASELINE 2023 tract poverty

Neither is primary, neither is preferred, and the pair exists so that a reader
can see whether the exposure association survives conditioning on the
socioeconomic axis the main analysis is about. A -> B is NOT a mediation
decomposition.

INPUT   data/processed/nfip_sfh_analysis.parquet   03_nfip_filters_applied.py
        (the Equity frame and change metrics come from the Equity cores)
OUTPUT  output/tables/sq3/appendix/mandatory_purchase/
"""

from __future__ import annotations

import argparse
import os
import sys
import textwrap
import time

import duckdb
import numpy as np
import pandas as pd

# Repo root first, as every other stage does: sq3_equity_core resolves the run's
# years at import, which imports config from the root (X-018).
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import core_geo
import core_io
import sq2_core
import sq3_equity_core as C
import sq3_changes_core as CH

BASE_DIR = C.BASE_DIR
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR or
# FIA_UNIVERSE is set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass or universe tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()
YEAR_BASE = C.YEAR_BASE

ANALYSIS_NAME: str = ("SQ3 appendix — recorded mandatory-purchase status and the "
                      "2023-2024 protection changes (exploratory)")
LOG_PATH: str = os.path.join("output", "logs", "sq3_appendix_mandatory_purchase.log")
OUT_DIR: str = os.path.join(C.DIR_APPENDIX, "mandatory_purchase")
OUT_MANIFEST: str = os.path.join(OUT_DIR, "sq3_mandatory_purchase_manifest.json")

STATUS: str = C.APPENDIX_EXPL
VERDICT: str = ("NOT ISSUED — exploratory appendix. There is no H8, no "
                "confirmatory test, and this block is outside both Equity "
                "multiplicity families.")

EXPOSURE: str = "mandatory_share_2023"
EXPOSURE_LABEL: str = ("share of the tract's 2023 in-force policies with "
                       "mandatoryPurchaseFlag recorded true")
EXPOSURE_FIELD_DEFINITION: str = (
    "mandatoryPurchaseFlag — OpenFEMA DataSetFields, verbatim: 'Indicates if the "
    "policy is required by the mortgage lender.' A RECORDED POLICY ATTRIBUTE, "
    "not a determination of statutory applicability.")

CAVEATS: tuple[tuple[str, str], ...] = (
    ("administrative recording is unstable",
     "the recorded-mandatory share falls 13.684% -> 12.684% in one year; a "
     "shift-share decomposition attributes 132.7% of that to within-stratum "
     "recording change and puts composition in the opposite direction, and 52 "
     "of 55 jurisdictions fall"),
    ("the change in flag prevalence is patterned",
     "the drift is about 3.4x larger in the highest-poverty quintile (-1.41 pp) "
     "than in the lowest (-0.42 pp), so an exposure defined on the CHANGE would "
     "be correlated with the focal variable through the recording process"),
    ("no policy-level 2023 -> 2024 linkage",
     "the two snapshots share zero policy id values, so no status-transition "
     "matrix exists and a fall in a tract's recorded-mandatory count cannot be "
     "separated into exit versus re-recording at renewal"),
    ("false is not voluntary",
     "FEMA documents only Yes/No with no unknown value, so 'not recorded' is "
     "not separable from 'recorded as not required'; no mandatory-versus-"
     "voluntary interpretation is available"),
)

SPEC_A: str = "A_exposure_only"
SPEC_B: str = "B_conditional_on_poverty"
SPEC_MEANING: dict[str, str] = {
    SPEC_A: ("recorded mandatory-purchase share, expected flood-loss context, "
             "owner-occupied single-family housing stock and State fixed "
             "effects, WITHOUT tract poverty"),
    SPEC_B: ("specification A plus the tract poverty rate. A -> B is NOT a "
             "mediation decomposition and no indirect effect is computed"),
}

#: ALIGNED 2026-08-19 to the project's frozen temporal rule for change models.
#:
#: The result freeze moved the H6b PRIMARY control vintage to the 2023 baseline
#: but forbade this appendix from moving with it, leaving a recorded
#: inconsistency: a fixed 2023 exposure read against 2024 controls. That is now
#: resolved — the whole design is at the baseline:
#:
#:     MandatoryShare(2023), X(2023)  ->  Delta Protection (2023 -> 2024)
CONTROL_VINTAGE: str = CH.PRIMARY_VINTAGE
CONTROL_VINTAGE_NOTE: str = (
    "2023 BASELINE controls, in line with the frozen X(Y0) -> Delta Y rule for "
    "tract-level change models. The exposure was already fixed at 2023, so the "
    "design is now coherent end to end: baseline exposure and baseline context "
    "against the subsequent change. Modelled expected annual flood loss is a "
    "fixed context and is not re-vintaged.")

CONTRAST_UNITS: float = 0.10        # +10 percentage points of the share
CONTRAST: str = "+10 percentage points of the recorded mandatory-purchase share"


def stage_inputs(base_dir: str) -> list:
    proc = os.path.join(base_dir, "data", "processed")
    return [
        core_io.StageInput(path=os.path.join(proc, "nfip_sfh_analysis.parquet"),
                           produced_by="03_nfip_filters_applied.py"),
        core_io.StageInput(path=os.path.join(proc, "dyn_panel_tract.parquet"),
                           produced_by="10_SQ2_indicators.py"),
        core_io.StageInput(path=os.path.join(proc, f"acs_analysis_{C.YEAR}.parquet"),
                           produced_by="06_acs_filters_applied.py"),
    ]


def tract_exposure(year: int = YEAR_BASE) -> pd.DataFrame:
    """The fixed baseline exposure, from the canonical in-force snapshot.

    The in-force predicate is `sq2_core.in_force_sql(year)` — the project's
    single point-in-time definition, a snapshot at 31 December — so the
    denominator here is the same policy universe every other SQ3 quantity
    counts. It is NOT a calendar-year overlap window.

    CONNECTICUT. Raw NFIP `censusTract` carries CT's legacy county GEOIDs while
    the ACS side carries the 2022 planning-region GEOIDs, so the key is
    harmonised through `core_geo`, which is a RENAME over a mapping asserted to
    be a bijection on the 879 non-water CT tracts. It creates no row, drops no
    row and reads no numeric column.
    """
    con = duckdb.connect()
    path = os.path.join(C.PROC_DIR, "nfip_sfh_analysis.parquet").replace("\\", "/")
    q = f"""
    SELECT censusTract AS fips,
           COUNT(*) AS n_policies_base,
           SUM(CASE WHEN mandatoryPurchaseFlag THEN 1 ELSE 0 END) AS n_mandatory
    FROM read_parquet('{path}')
    WHERE {sq2_core.in_force_sql(year)}
    GROUP BY censusTract
    """
    d = con.execute(q).df()
    con.close()
    d["fips"] = d["fips"].astype(str).str.split(".").str[0].str.zfill(11)
    d["fips"], ct_report = core_geo.harmonize_ct_tracts(
        d["fips"],
        os.path.join(C.RAW_DIR, "tab20_tract20_tract10_natl.txt"),
        os.path.join(C.RAW_DIR, core_geo.CT_RELATIONSHIP_FILENAME))
    print(core_geo.format_ct_report(ct_report, f"mandatory-purchase exposure {year}"))
    d = d.groupby("fips", as_index=False)[["n_policies_base", "n_mandatory"]].sum()
    d[EXPOSURE] = d["n_mandatory"] / d["n_policies_base"]
    if not bool(((d[EXPOSURE] >= 0) & (d[EXPOSURE] <= 1)).all()):
        raise AssertionError("the recorded mandatory-purchase share left [0, 1].")
    d["exposure_year"] = year
    return d


def fit_exposure(d: pd.DataFrame, outcome: str, spec: str) -> dict:
    """One exposure specification for one change outcome.

    Runs through PART III's own design and clustering so an appendix estimate
    cannot come from a quietly different model than the poverty gradient in the
    main text.
    """
    cspec = CH.CHANGE_SPECS[outcome]
    focal_pov = CH.FOCAL_BY_VINTAGE[CONTROL_VINTAGE]
    base_controls = [c for c in CH.VINTAGES[CONTROL_VINTAGE] if c != focal_pov]
    cols = [EXPOSURE] + base_controls
    if spec == SPEC_B:
        cols = cols + [focal_pov]

    sub = d[d[cspec["sample_flag"]]]
    sub = sub.dropna(subset=cols + [outcome]).reset_index(drop=True)
    y = 100.0 * sub[outcome].to_numpy(float)
    county = sub["county"].to_numpy()
    X, names = C.design(sub, cols, primary=True)
    tidy = C.ols(y, X, names, cluster=county)
    dof = int(tidy.attrs["df_t"])
    tc = C.tcrit(dof)
    i = names.index(EXPOSURE)
    r = tidy.iloc[i]
    b, se = float(r["coef"]), float(r["se"])

    return {
        "outcome": outcome,
        "outcome_label": cspec["label"],
        "positive_means": cspec["positive_means"],
        "spec": spec, "spec_meaning": SPEC_MEANING[spec],
        "exposure": EXPOSURE, "exposure_label": EXPOSURE_LABEL,
        "exposure_field_definition": EXPOSURE_FIELD_DEFINITION,
        "exposure_is_fixed_baseline": True,
        "contrast": CONTRAST,
        "effect": CONTRAST_UNITS * b,
        "effect_unit": cspec["unit"],
        "cluster_se": CONTRAST_UNITS * se,
        "ci_low": CONTRAST_UNITS * (b - tc * se),
        "ci_high": CONTRAST_UNITS * (b + tc * se),
        "p_raw": float(r["p"]),
        "coef_per_unit_share": b, "se_per_unit_share": se,
        "n_tracts": int(len(sub)), "n_counties": int(pd.unique(county).size),
        "n_states": int(sub["state_fips"].nunique()),
        "population": cspec["sample_rule"],
        "model_family": "raw-outcome OLS, linear exposure",
        "controls": " + ".join(cols) + " + State FE",
        "state_fe": True, "inference": "county-clustered",
        "status": STATUS, "verdict": VERDICT,
        "holm_family": C.NO_FAMILY,
        "confirmatory": False,
        "hypothesis_label": "none — there is no H8",
        "causal_reading": ("NOT AVAILABLE. No mandatory-versus-voluntary causal "
                           "interpretation is supported: the flag is a recorded "
                           "policy attribute, 'false' is not separable from 'not "
                           "recorded', and there is no policy-level linkage "
                           "between the two snapshots."),
        "control_vintage": CONTROL_VINTAGE,
        "control_vintage_note": CONTROL_VINTAGE_NOTE,
        "control_timing": C.CHANGE_ANALYSIS_CONTROL_TIMING,
        "change_interval": "2023->2024",
        "fixed_context_note": C.FIXED_CONTEXT_NOTE,
        "temporal_alignment_note": (
            "the exploratory association relates fixed 2023 recorded "
            "mandatory-purchase prevalence and other 2023 baseline tract "
            "characteristics to the subsequent 2023->2024 protection change."),
        "period_note": CH.PERIOD_NOTE,
        "ecological_note": CH.ECOLOGICAL_NOTE,
    }


def main(allow_dirty: bool = False, force: bool = False) -> None:
    started = time.time()
    git = core_io.require_clean_working_tree(BASE_DIR, allow_dirty,
                                            "11e_SQ3_appendix_mandatory_purchase.py")
    inputs = stage_inputs(BASE_DIR)
    declared = core_io.validate_inputs(inputs, BASE_DIR)
    stale = core_io.assert_inputs_not_stale(
        inputs, BASE_DIR, force, "11e_SQ3_appendix_mandatory_purchase.py")
    os.makedirs(OUT_DIR, exist_ok=True)
    written: list[str] = []

    print("=" * 78)
    print(f"  {ANALYSIS_NAME}")
    print("=" * 78)
    print(f"  status : {STATUS}")
    print(f"  verdict: {VERDICT}\n")
    for name, detail in CAVEATS:
        print(f"  CAVEAT — {name}:")
        for line in core_io.__dict__.get("_wrap", lambda t, w: [t])(detail, 70) \
                if False else [detail[i:i + 70] for i in range(0, len(detail), 70)]:
            print(f"      {line}")

    frame = C.build_equity_frame()
    frame, _meta = C.add_presence_classes(frame)
    d = CH.build_change_frame(frame)
    exp = tract_exposure()
    d = d.merge(exp[["fips", EXPOSURE, "n_policies_base", "n_mandatory",
                     "exposure_year"]], on="fips", how="left", validate="1:1")

    cov = pd.DataFrame([{
        "item": "eligible tracts", "value": len(d)},
        {"item": "tracts with a 2023 policy book (exposure defined)",
         "value": int(d[EXPOSURE].notna().sum())},
        {"item": "national recorded mandatory-purchase share, 2023",
         "value": float(d["n_mandatory"].sum() / d["n_policies_base"].sum())},
        {"item": "median tract exposure", "value": float(d[EXPOSURE].median())},
        {"item": "tracts with exposure exactly 0",
         "value": int((d[EXPOSURE] == 0).sum())},
        {"item": "tracts with exposure exactly 1",
         "value": int((d[EXPOSURE] == 1).sum())},
    ])
    cov["exposure"] = EXPOSURE
    cov["exposure_label"] = EXPOSURE_LABEL
    cov["status"] = STATUS

    rows = []
    for _test_id, outcome in C.H6B_MARGINS:
        for spec in (SPEC_A, SPEC_B):
            rows.append(fit_exposure(d, outcome, spec))
    res = pd.DataFrame(rows)
    for name, detail in CAVEATS:
        res[f"caveat__{name.replace(' ', '_')}"] = detail

    caveat_table = pd.DataFrame(
        [{"caveat": n, "detail": t, "status": STATUS} for n, t in CAVEATS])

    def save(df: pd.DataFrame, name: str) -> None:
        C.assert_terminology(df, name)
        core_io.write_table(df, OUT_DIR, name, written, BASE_DIR)

    save(cov, "a01_mandatory_purchase_exposure_coverage.csv")
    save(res, "a02_mandatory_purchase_change_associations.csv")
    save(caveat_table, "a03_mandatory_purchase_caveats.csv")

    print("\n  " + "-" * 74)
    print(f"  {'outcome':<14}{'spec':<26}{'effect / +10pp':>16}{'p raw':>12}")
    print("  " + "-" * 74)
    for r in res.itertuples():
        print(f"  {r.outcome:<14}{r.spec:<26}{r.effect:>16.4f}{r.p_raw:>12.3g}")
    print(f"\n  {VERDICT}")

    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME, script="11e_SQ3_appendix_mandatory_purchase.py",
        base_dir=BASE_DIR,
        input_paths=[i.path for i in inputs if os.path.exists(i.path)],
        outputs=written, runtime_seconds=time.time() - started, git=git,
        seed=None, stale_inputs=stale,
        extra={"role": "APPENDIX — exploratory, no verdict, no hypothesis",
               "declared_inputs": declared,
               "config": {"exposure": EXPOSURE,
                          "exposure_year": YEAR_BASE,
                          "exposure_is_fixed_baseline": True,
                          "outcomes": [o for _t, o in C.H6B_MARGINS],
                          "specifications": [SPEC_A, SPEC_B],
                          "status": STATUS, "verdict": VERDICT,
                          "hypothesis_label": "none — there is no H8",
                          "caveats": {n: t for n, t in CAVEATS}}})
    rel = core_io.write_manifest(os.path.join(BASE_DIR, OUT_MANIFEST), manifest,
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
