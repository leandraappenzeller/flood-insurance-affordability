"""
SQ3 Equity — what the baseline-vintage patch costs each supporting sample.

WHY THIS EXISTS
---------------
Re-vintaging a change model's controls from the 2024 endpoint to the 2023
baseline can move the estimation sample: a tract may have a 2024 covariate and
no 2023 counterpart. The patch brief forbids accepting that silently. So every
affected model is refitted here on BOTH vintages and the two tract sets are
compared by FIPS, not by count — two samples of equal size need not be the same
sample.

The receipt answers three questions per model:

  1. how many tracts the baseline vintage costs, and how many it gains;
  2. WHY they are lost, attributed to the specific 2023 covariate that is
     missing where its 2024 counterpart exists;
  3. whether the resulting sample is the SAME tract set the frozen H6b primary
     already uses — which is the substantive point, because a supporting block
     that is now aligned with the primary is comparable to it.

Nothing here re-estimates or re-reports a coefficient. It is a sample audit.

    python scripts/equity_baseline_vintage_sample_drift.py

Outputs, in output/tables/diagnostics/equity_baseline_vintage_patch/:

    06_sample_drift_receipt.csv     one row per affected model
    07_sample_drift_causes.csv      why the dropped tracts drop, frame-wide
"""

from __future__ import annotations

import importlib
import os
import sys

import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE_DIR, "src"))

OUT_DIR = os.path.join(BASE_DIR, "output", "tables", "diagnostics",
                       "equity_baseline_vintage_patch")

import sq3_equity_core as C            # noqa: E402
import sq3_changes_core as CH          # noqa: E402
import sq3_race_core as RC             # noqa: E402

MP = importlib.import_module("11e_SQ3_appendix_mandatory_purchase")

#: The vintage each block used BEFORE the patch, and the one it uses after.
BEFORE = CH.SENSITIVITY_VINTAGE      # 2024 contemporaneous
AFTER = CH.PRIMARY_VINTAGE           # 2023 baseline


def _race_sample(d: pd.DataFrame, outcome: str, spec: str,
                 vintage: str) -> "tuple[set, list]":
    """The race R1/R2 estimation sample, built by PART V's own rule."""
    cspec = CH.CHANGE_SPECS[outcome]
    focal = CH.FOCAL_BY_VINTAGE[vintage]
    comp = (RC.CHANGE_COMPOSITION_VINTAGE if vintage == CH.PRIMARY_VINTAGE
            else RC.LEVEL_COMPOSITION_VINTAGE)
    cols = list(RC.race_cols(comp)) + [c for c in CH.VINTAGES[vintage]
                                       if c != focal]
    if spec == RC.SPEC_R2:
        cols = cols + [focal]
    sub = RC._race_frame(d[d[cspec["sample_flag"]]], comp)
    sub = sub.dropna(subset=cols + [outcome])
    return set(sub["fips"]), cols


def _mp_sample(d: pd.DataFrame, outcome: str, spec: str,
               vintage: str) -> "tuple[set, list]":
    """The mandatory-purchase appendix sample, built by 11e's own rule."""
    cspec = CH.CHANGE_SPECS[outcome]
    focal = CH.FOCAL_BY_VINTAGE[vintage]
    cols = [MP.EXPOSURE] + [c for c in CH.VINTAGES[vintage] if c != focal]
    if spec == MP.SPEC_B:
        cols = cols + [focal]
    sub = d[d[cspec["sample_flag"]]]
    sub = sub.dropna(subset=cols + [outcome])
    return set(sub["fips"]), cols


def _cause(d: pd.DataFrame, lost: set) -> dict:
    """Attribute a dropped tract to the 2023 covariate it is missing."""
    sub = d[d["fips"].isin(lost)]
    if not len(sub):
        return {"missing_poverty_2023": 0, "missing_housing_2023": 0,
                "missing_race_2023": 0, "missing_none_of_these": 0}
    pov = sub["poverty_pct_2023"].isna()
    hou = sub["log_owner_occ_sfh_2023"].isna()
    rac = ~sub["pop_race_valid_2023"].fillna(False)
    return {
        "missing_poverty_2023": int(pov.sum()),
        "missing_housing_2023": int(hou.sum()),
        "missing_race_2023": int(rac.sum()),
        "missing_none_of_these": int((~pov & ~hou & ~rac).sum()),
    }


def main() -> None:
    frame = C.build_equity_frame()
    frame, _meta = C.add_presence_classes(frame)
    d = CH.build_change_frame(frame)
    exp = MP.tract_exposure()
    dmp = d.merge(exp[["fips", MP.EXPOSURE]], on="fips", how="left",
                  validate="1:1")

    rows = []
    for _test_id, outcome in C.H6B_MARGINS:
        # The frozen H6b primary sample: the thing alignment is measured against.
        h6b = set(CH.change_sample(d, outcome, AFTER)["fips"])
        for block, fn, frm, specs in (
                ("RACE_CHANGE", _race_sample, d, (RC.SPEC_R1, RC.SPEC_R2)),
                ("MANDATORY_APPENDIX", _mp_sample, dmp,
                 (MP.SPEC_A, MP.SPEC_B))):
            for spec in specs:
                before, _ = fn(frm, outcome, spec, BEFORE)
                after, cols = fn(frm, outcome, spec, AFTER)
                lost, gained = before - after, after - before
                # A block may legitimately sit INSIDE the H6b primary sample:
                # the mandatory-purchase appendix also needs a defined 2023
                # exposure, a restriction it carried before the patch too. So
                # the test is not equality but "the H6b sample minus exactly
                # that pre-existing restriction" — anything else is drift.
                short = h6b - after
                extra = (set(frm.loc[frm[MP.EXPOSURE].isna(), "fips"])
                         if block == "MANDATORY_APPENDIX" else set())
                aligned = after <= h6b and not short - extra and not gained
                row = {
                    "block": block, "outcome": outcome, "spec": spec,
                    "control_vintage_before": BEFORE,
                    "control_vintage_after": AFTER,
                    "n_before": len(before), "n_after": len(after),
                    "n_lost": len(lost), "n_gained": len(gained),
                    "n_h6b_primary": len(h6b),
                    "same_tract_set_as_h6b_primary": after == h6b,
                    "subset_of_h6b_primary": after <= h6b,
                    "n_short_of_h6b_primary": len(short),
                    "shortfall_is_pre_existing_restriction": not short - extra,
                    "pre_existing_restriction": (
                        "2023 mandatory-purchase exposure must be defined"
                        if block == "MANDATORY_APPENDIX" else "none"),
                    "aligned_with_h6b_primary": aligned,
                    "tract_set_identical_before_after": before == after,
                    "covariates_after": " + ".join(cols),
                }
                row.update(_cause(frm, lost))
                row["interpretation"] = (
                    "sample UNCHANGED" if not lost and not gained else
                    "tracts lost to missing 2023 covariates; the surviving set "
                    "is exactly the frozen H6b primary sample"
                    if after == h6b and not gained else
                    "tracts lost to missing 2023 covariates; the surviving set "
                    "is the frozen H6b primary sample minus the tracts with no "
                    "defined 2023 exposure, which this block always excluded"
                    if aligned else
                    "SAMPLE DRIFT NOT EXPLAINED BY ALIGNMENT WITH H6b — STOP")
                rows.append(row)

    out = pd.DataFrame(rows)
    os.makedirs(OUT_DIR, exist_ok=True)
    out.to_csv(os.path.join(OUT_DIR, "06_sample_drift_receipt.csv"), index=False)

    # Frame-wide: how many tracts simply have no 2023 record at all. This is
    # the binding constraint, and it is a DATA fact, not a modelling choice.
    causes = pd.DataFrame([
        {"item": "tracts in the change frame", "n": len(d)},
        {"item": "no 2023 poverty (no ACS 2023 row)",
         "n": int(d["poverty_pct_2023"].isna().sum())},
        {"item": "no 2023 owner-occupied SFH stock",
         "n": int(d["log_owner_occ_sfh_2023"].isna().sum())},
        {"item": "no usable 2023 racial/ethnic composition",
         "n": int((~d["pop_race_valid_2023"].fillna(False)).sum())},
        {"item": "no 2023 poverty BUT a usable 2023 composition",
         "n": int((d["poverty_pct_2023"].isna()
                   & d["pop_race_valid_2023"].fillna(False)).sum())},
        {"item": "no 2024 poverty (the pre-patch counterpart)",
         "n": int(d[C.FOCAL].isna().sum())},
    ])
    causes["note"] = (
        "The binding constraint is the ACS 2023 frame itself, not the 2023 race "
        "table: tracts without a 2023 ACS row cannot carry 2023 poverty or "
        "housing stock, and most of them do have 2023 composition. No tract is "
        "dropped by a modelling choice; each is dropped because the baseline "
        "year it would be conditioned on does not exist for it.")
    causes.to_csv(os.path.join(OUT_DIR, "07_sample_drift_causes.csv"),
                  index=False)

    pd.set_option("display.width", 200)
    print(out[["block", "outcome", "spec", "n_before", "n_after", "n_lost",
               "n_gained", "n_short_of_h6b_primary",
               "aligned_with_h6b_primary"]]
          .to_string(index=False))
    print()
    print(causes[["item", "n"]].to_string(index=False))
    bad = out[~out["aligned_with_h6b_primary"]]
    print()
    print(f"models NOT aligned with the H6b primary tract set: {len(bad)}")
    if len(bad):
        print(bad[["block", "outcome", "spec", "interpretation"]]
              .to_string(index=False))


if __name__ == "__main__":
    main()
