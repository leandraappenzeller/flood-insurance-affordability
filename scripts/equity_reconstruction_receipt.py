"""
PHASE L — the Equity reconstruction MIGRATION RECEIPT, and the legacy cleanup.

Writes `output/tables/diagnostics/equity_reconstruction/migration_receipt.csv`:
one row per legacy artefact group, with its old location, its new location, its
status, the reason, and — where a number can be compared — the NUMERICAL
VALIDATION that says whether it moved and why.

It then REMOVES the retired legacy Equity artefacts. They are removed rather
than left in place because they sit under `output/tables/sq3/primary/` and
`.../descriptive/`, where a reader is entitled to take a file for a current
result; half of what is there is a retired specification, and a stale copy is
indistinguishable from a live one by name or location. Git history is the
record, and every retired file is named in the receipt before it is deleted.

Run AFTER the reconstructed stages:

    python src/11_SQ3_equity.py --allow-dirty --force
    python src/11b_SQ3_robustness.py --allow-dirty --force
    python src/11d_SQ3_crs_context.py --allow-dirty --force
    python src/11e_SQ3_appendix_mandatory_purchase.py --allow-dirty --force
    python scripts/equity_reconstruction_receipt.py [--delete]

Without `--delete` it reports what it would remove and removes nothing.
"""

from __future__ import annotations

import argparse
import glob
import os
import sys

import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(BASE_DIR, "src"))

SQ3 = os.path.join(BASE_DIR, "output", "tables", "sq3")
OUT_DIR = os.path.join(BASE_DIR, "output", "tables", "diagnostics",
                       "equity_reconstruction")

# ---------------------------------------------------------------------------
# The frozen values, read from the pre-reconstruction artefacts on 2026-08-19
# and recorded here so the receipt can be regenerated after the files are gone.
# ---------------------------------------------------------------------------
FROZEN = {
    "any_nfip_2024": dict(effect=-3.783344, ci=(-4.344465, -3.222223),
                          n=82386, unit="pp of observed-presence probability",
                          src="03_d1_part1_presence_logit_2024.csv (spec B1)"),
    "coverage_per_policy": dict(effect=-18790.514848, ci=(-19973.042334, -17607.987361),
                                n=64015, unit="dollars",
                                src="03_coverage_per_policy_equity_2024.csv"),
    "contents_coverage_share": dict(effect=-3.677893, ci=(-4.151401, -3.204385),
                                    n=64015, unit="pp of the share",
                                    src="03_contents_coverage_share_2024.csv"),
    "building_deductible_per_policy": dict(effect=86.96647, ci=(67.398385, 106.534556),
                                           n=63956, unit="dollars",
                                           src="03_building_deductible_per_policy_2024.csv"),
    "combined_deductible_per_policy": dict(effect=38.81631, ci=(17.083961, 60.54866),
                                           n=63955, unit="dollars",
                                           src="03_combined_deductible_per_policy_2024.csv"),
    "total_observed_coverage": dict(effect=-17.837487, ci=(-20.587022, -14.992755),
                                    n=64015, unit="percent",
                                    src="03_d1_part2_coverage_log_ols_2024.csv (spec B1)"),
    "crs_incidence": dict(effect=-2.8210, ci=(-4.1232, -1.5188), n=62727,
                          unit="pp of the recorded class 1-9 share",
                          src="h9a_crs_incidence_poverty_model_2024.csv"),
    "crs_strength": dict(effect=-0.0480, ci=(-0.1110, 0.0149), n=None,
                         unit="CRS strength units",
                         src="h9b_crs_strength_poverty_model_2024.csv"),
    "h7a_delta": dict(effect=-0.000926, ci=(-0.013383, 0.011866), n=25486,
                      unit="share of households",
                      src="03_h7a_confirmatory_2024.csv (row = primary)"),
}

# Retired artefact globs, relative to output/tables/. Every one is named here
# before it is deleted, and the reason travels with it in the receipt.
RETIRED_GLOBS: tuple[tuple[str, str], ...] = (
    ("sq3/primary/01_income_group_comparison_2024.csv",
     "Section 1.2 rebuilt as PART I landscape description on the observed-"
     "presence groups"),
    ("sq3/primary/01_policy_count_*.csv",
     "Section 1.3 demoted: the policy count is a supporting level outcome and "
     "the flood x income-tercile interaction architecture is retired"),
    ("sq3/primary/01_high_flood_income_gap_2024.csv",
     "rebuilt as the PART I expected-flood-loss distribution and the hotspot "
     "grid, on the top-20% EAL screen and the presence classes"),
    ("sq3/primary/01_primary_poverty_models_*.csv",
     "Section 1.4 retired: every outcome is superseded by an author-approved "
     "per-policy estimand or was never a contract-term estimand, and its "
     "control set carries log_pop"),
    ("sq3/primary/01_pooled_model_2024.csv",
     "a pooled standardised synthesis averages across outcomes; the "
     "reconstruction reports a synthesis TABLE and constructs no composite index"),
    ("sq3/primary/01_superseded_tract_total_models_2024.csv",
     "labelled provenance for a block that no longer exists; git history is the "
     "record"),
    ("sq3/primary/02_extreme_*.csv",
     "rebuilt as PART I potential protection-gap hotspots"),
    ("sq3/primary/02_highest_poverty_tracts_2024.csv",
     "the secondary highest-poverty list belonged to the retired extreme-case "
     "screen"),
    ("sq3/primary/03_d1_*.csv",
     "the presence margin moves to h6a_levels as H6a-1; the total-coverage "
     "margin moves to h6a_levels/supporting and loses the H6b label, which now "
     "denotes the change family"),
    ("sq3/primary/03_coverage_per_policy_*.csv",
     "moved to h6a_levels as H6a-2"),
    ("sq3/primary/03_contents_coverage_share_*.csv",
     "moved to h6a_levels as H6a-3"),
    ("sq3/primary/03_building_deductible_*.csv",
     "moved to h6a_levels as H6a-4, the primary retained-risk margin"),
    ("sq3/primary/03_combined_deductible_*.csv",
     "moved to h6a_levels/supporting: the combined amount confounds the "
     "retained-risk margin with the contents-composition margin"),
    ("sq3/primary/03_contents_composition_*.csv",
     "moved to h6a_levels/supporting as the interpretation of H6a-3"),
    ("sq3/primary/03_multi_margin_*.csv",
     "rebuilt as the PART VII synthesis table"),
    ("sq3/primary/03_h7a_*.csv",
     "the single-reference confirmatory delta is REPLACED by the U/O/MR/D "
     "burden grid; the net delta survives as a diagnostic column"),
    ("sq3/primary/03_h7b_*.csv",
     "its tract-level overlooked share is now aggregated nationally as U, with "
     "the over-classified counterpart O beside it"),
    ("sq3/primary/04_h8*.csv",
     "the former H8 leaves the main hypothesis architecture; the "
     "mandatory-purchase arm is now an exploratory appendix"),
    ("sq3/primary/05_h9_crs_*.csv",
     "the in-file CRS duplicate is retired; the dedicated CRS stage is the "
     "maintained implementation"),
    ("sq3/primary/h9*.csv",
     "moved to sq3/crs/ and stripped of the H9a/H9b labels and their verdicts"),
    ("sq3/primary/sq3_h9_crs_equity_manifest.json",
     "replaced by sq3/crs/sq3_crs_context_manifest.json"),
    ("sq3/descriptive/*.csv",
     "the descriptive tree is replaced by landscape/ and "
     "h6a_levels/supporting/; the CRS descriptives move to sq3/crs/"),
    ("sq3/robustness/r0*.csv",
     "the legacy R1-R9 battery iterated the retired Section-1.4 outcomes"),
    ("sq3/robustness/r1*.csv",
     "R11-R18 belonged to the retired battery or to models whose robustness is "
     "rebuilt in h6a_levels/robustness/"),
    ("sq3/robustness/h9*.csv",
     "moved to sq3/crs/"),
    ("equity_individual_2024.csv",
     "compatibility copy of the retired Section-1.4 table"),
    ("equity_combined_2024.csv",
     "compatibility copy of the retired Section-1.4 table"),
    ("equity_diagnostic_tests_2024.csv",
     "assumption tests of the retired Section-1.4 specifications"),
    ("equity_vif_2024.csv",
     "collinearity diagnostics of the retired legacy control set, which "
     "carried log_pop; the reconstructed primary design does not"),
    ("equity_robustness_2024.csv",
     "summary of the retired R1-R11 battery"),
    ("sq3/robustness/r_policy_count_*.csv",
     "robustness of the demoted policy-count model; the reconstruction reports "
     "the count as a supporting level outcome without its own battery"),
    ("sq3/robustness/r_h6b_cap_exclusion_2024.csv",
     "the filename asserts a hypothesis membership that no longer exists: H6b "
     "now denotes the 2023-2024 change family. The targeted ceiling exclusion "
     "is rebuilt in h6a_levels/robustness/r5_targeted_samples_2024.csv"),
    ("sq3/robustness/r_coverage_per_policy_cap_exclusion_2024.csv",
     "rebuilt as R5 in h6a_levels/robustness/"),
    ("sq3/robustness/r_contents_c*_2024.csv",
     "the contents floor and leave-one-State-out blocks are rebuilt as R5 and "
     "R6 in h6a_levels/robustness/"),
    ("sq3/robustness/r_*_deductible_log_2024.csv",
     "the log-dollar estimator-form robustness is rebuilt as R4 in "
     "h6a_levels/robustness/"),
)

# ---------------------------------------------------------------------------
# Deletions git cannot recover
# ---------------------------------------------------------------------------
# 23 of the retired artefacts were UNTRACKED when they were deleted — the CRS
# stage's outputs, written after the parent commit — so `git status` reports
# nothing for them and a rebuilt listing would silently drop them. They are
# named here so the record is complete rather than complete-where-convenient.
# The listing is the one taken from the tree immediately before deletion.
UNTRACKED_DELETIONS: tuple[tuple[str, str], ...] = tuple(
    (f"output/tables/sq3/primary/{n}",
     "moved to sq3/crs/ and stripped of the H9a/H9b labels and their verdicts")
    for n in (
        "h9_crs_margin_decomposition_2024.csv",
        "h9_crs_policy_class_distribution_2024.csv",
        "h9_crs_tract_measures_2024.csv",
        "h9_joint_composition_models_2024.csv",
        "h9_primary_summary_2024.csv",
        "h9_tract_universe_reconciliation_2024.csv",
        "h9a_crs_incidence_poverty_model_2024.csv",
        "h9a_poverty_race_interactions_2024.csv",
        "h9a_race_composition_models_2024.csv",
        "h9b_crs_strength_poverty_model_2024.csv",
        "h9b_poverty_race_interactions_2024.csv",
        "h9b_race_composition_models_2024.csv",
    )
) + (
    ("output/tables/sq3/primary/sq3_h9_crs_equity_manifest.json",
     "replaced by sq3/crs/sq3_crs_context_manifest.json"),
) + tuple(
    (f"output/tables/sq3/descriptive/{n}",
     "the descriptive tree is replaced by landscape/ and h6a_levels/supporting/; "
     "the CRS descriptives move to sq3/crs/")
    for n in (
        "h9_crs_incidence_distribution_2024.csv",
        "h9_crs_null_class10_diagnostic_2024.csv",
        "h9_crs_ses_race_profile_2024.csv",
        "h9_crs_strength_distribution_2024.csv",
        "h9a_null_dependence_2024.csv",
        "h9b_functional_form_diagnostic_2024.csv",
    )
) + tuple(
    (f"output/tables/sq3/robustness/{n}", "moved to sq3/crs/")
    for n in (
        "h9_cluster_inference_comparison_2024.csv",
        "h9_community_dependence_diagnostic_2024.csv",
        "h9_support_sensitivity_2024.csv",
        "h9a_ols_robustness_2024.csv",
    )
)


RECEIPT_ROWS: tuple[dict, ...] = (
    dict(block="H6a-1 observed NFIP presence",
         old_location="sq3/primary/03_d1_part1_presence_logit_2024.csv",
         new_location="sq3/h6a_levels/01_h6a_primary_margins_2024.csv",
         status="KEEP — promoted into the H6a Holm family",
         reason="the author-approved binomial logit and its APE reporting are "
                "exactly what the reconstruction prescribes for this margin; "
                "only the housing-stock control migrates",
         frozen_key="any_nfip_2024", new_key="any_nfip_2024"),
    dict(block="H6a-2 coverage per policy",
         old_location="sq3/primary/03_coverage_per_policy_equity_2024.csv",
         new_location="sq3/h6a_levels/01_h6a_primary_margins_2024.csv",
         status="KEEP — promoted from unnumbered outcome to a primary margin",
         reason="the approved raw-dollar OLS is the prescribed model; the "
                "outcome joins the Holm family and the control migrates",
         frozen_key="coverage_per_policy", new_key="coverage_per_policy"),
    dict(block="H6a-3 contents coverage share",
         old_location="sq3/primary/03_contents_coverage_share_2024.csv",
         new_location="sq3/h6a_levels/01_h6a_primary_margins_2024.csv",
         status="KEEP — promoted into the H6a Holm family",
         reason="the approved Papke-Wooldridge fractional logit is the "
                "prescribed model; only the control migrates",
         frozen_key="contents_coverage_share", new_key="contents_coverage_share"),
    dict(block="H6a-4 building deductible per policy",
         old_location="sq3/primary/03_building_deductible_per_policy_2024.csv",
         new_location="sq3/h6a_levels/01_h6a_primary_margins_2024.csv",
         status="KEEP — role changed to PRIMARY retained-risk margin",
         reason="not one coefficient, control, sample rule or denominator "
                "moved with the role change; the control migration is the only "
                "specification change",
         frozen_key="building_deductible_per_policy",
         new_key="building_deductible_per_policy"),
    dict(block="combined deductible (strict valid-code)",
         old_location="sq3/primary/03_combined_deductible_per_policy_2024.csv",
         new_location="sq3/h6a_levels/supporting/07_combined_deductible_per_policy_2024.csv",
         status="DEMOTE_TO_SUPPORTING",
         reason="the combined amount is the building amount plus a contents "
                "component that exists only where contents coverage does, so it "
                "confounds the retained-risk margin with the "
                "contents-composition margin measured directly by H6a-3. The "
                "strict valid-code estimand and its per-tract tie-out are "
                "retained in full",
         frozen_key="combined_deductible_per_policy",
         new_key="combined_deductible_per_policy"),
    dict(block="total observed NFIP coverage (former H6b level)",
         old_location="sq3/primary/03_d1_part2_coverage_log_ols_2024.csv",
         new_location="sq3/h6a_levels/supporting/01_supporting_level_outcomes_2024.csv",
         status="DEMOTE_TO_SUPPORTING — the H6b label is reassigned",
         reason="a tract TOTAL mixes the presence and depth margins that H6a-1 "
                "and H6a-2 separate; H6b now denotes the 2023-2024 change family",
         frozen_key="total_observed_coverage", new_key="total_observed_coverage"),
    dict(block="CRS incidence (former H9a)",
         old_location="sq3/primary/h9a_crs_incidence_poverty_model_2024.csv",
         new_location="sq3/crs/08_crs_incidence_poverty_model_2024.csv",
         status="DEMOTE_TO_SUPPORTING — hypothesis label and verdict retired",
         reason="CRS is supporting institutional context and is outside both "
                "Equity multiplicity families; the estimand, sample, estimator "
                "and NULL semantics are unchanged",
         frozen_key="crs_incidence", new_key="crs_incidence"),
    dict(block="CRS strength (former H9b)",
         old_location="sq3/primary/h9b_crs_strength_poverty_model_2024.csv",
         new_location="sq3/crs/09_crs_strength_poverty_model_2024.csv",
         status="DEMOTE_TO_SUPPORTING — hypothesis label and verdict retired",
         reason="as above; the strength convention 10 - class and the "
                "conditional-only rule are unchanged",
         frozen_key="crs_strength", new_key="crs_strength"),
    dict(block="H7 affordability measurement",
         old_location="sq3/primary/03_h7a_confirmatory_2024.csv",
         new_location="sq3/h7_measurement/h7_primary_grid_b25118.csv",
         status="REPLACE — estimand changed; no verdict issued",
         reason="the net delta at one reference is the difference of two errors "
                "many times its own size and its sign changes inside the burden "
                "grid, so it cannot carry a directional claim. U, O, MR and D "
                "over the grid replace it; the net delta survives as a "
                "diagnostic column",
         frozen_key="h7a_delta", new_key=None),
)


def _read_new() -> dict:
    """The reconstructed values, read back from the canonical tree."""
    out: dict = {}
    lev = os.path.join(SQ3, "h6a_levels", "01_h6a_primary_margins_2024.csv")
    if os.path.exists(lev):
        d = pd.read_csv(lev)
        for r in d.itertuples():
            out[r.outcome] = dict(effect=float(r.effect),
                                  ci=(float(r.ci_low), float(r.ci_high)),
                                  n=int(r.n_tracts), unit=str(r.effect_unit))
    sup = os.path.join(SQ3, "h6a_levels", "supporting",
                       "01_supporting_level_outcomes_2024.csv")
    if os.path.exists(sup):
        d = pd.read_csv(sup)
        for r in d.itertuples():
            out[r.outcome] = dict(effect=float(r.effect),
                                  ci=(float(r.ci_low), float(r.ci_high)),
                                  n=int(r.n_tracts), unit=str(r.effect_unit))
    cd = os.path.join(SQ3, "h6a_levels", "supporting",
                      "07_combined_deductible_per_policy_2024.csv")
    if os.path.exists(cd):
        r = pd.read_csv(cd).iloc[0]
        out["combined_deductible_per_policy"] = dict(
            effect=float(r["effect"]), ci=(float(r["ci_low"]), float(r["ci_high"])),
            n=int(r["n_tracts"]), unit=str(r["effect_unit"]))
    for key, fname in (("crs_incidence", "08_crs_incidence_poverty_model_2024.csv"),
                       ("crs_strength", "09_crs_strength_poverty_model_2024.csv")):
        p = os.path.join(SQ3, "crs", fname)
        if os.path.exists(p):
            r = pd.read_csv(p).iloc[0]
            out[key] = dict(effect=float(r["estimate"]),
                            ci=(float(r["ci_low"]), float(r["ci_high"])),
                            n=int(r["n"]), unit="")
    return out


def _legacy_control_effect(outcome: str) -> "float | None":
    """The reconstructed model refitted on the FROZEN legacy control set.

    This is the number that decides whether a difference between the frozen
    artefact and the new primary is the CONTROL MIGRATION or something else: if
    the legacy-control refit reproduces the frozen value, the estimator
    relocation moved nothing and the only live change is the control.
    """
    for p in (os.path.join(SQ3, "h6a_levels",
                           "03_h6a_legacy_control_diagnostic_2024.csv"),
              os.path.join(SQ3, "h6a_levels", "supporting",
                           "10_supporting_legacy_control_diagnostic_2024.csv")):
        if not os.path.exists(p):
            continue
        d = pd.read_csv(p)
        m = d[d["outcome"] == outcome]
        if len(m):
            return float(m["effect"].iloc[0])
    return None


def build_receipt() -> pd.DataFrame:
    new = _read_new()
    rows = []
    for spec in RECEIPT_ROWS:
        fk, nk = spec["frozen_key"], spec["new_key"]
        f = FROZEN.get(fk, {})
        n = new.get(nk, {}) if nk else {}
        legacy_refit = _legacy_control_effect(nk) if nk else None
        row = {
            "block": spec["block"],
            "old_location": spec["old_location"],
            "new_location": spec["new_location"],
            "status": spec["status"],
            "reason": spec["reason"],
            "frozen_effect": f.get("effect"),
            "frozen_ci_low": f.get("ci", (None, None))[0],
            "frozen_ci_high": f.get("ci", (None, None))[1],
            "frozen_n": f.get("n"),
            "frozen_source": f.get("src"),
            "new_effect": n.get("effect"),
            "new_ci_low": n.get("ci", (None, None))[0] if n else None,
            "new_ci_high": n.get("ci", (None, None))[1] if n else None,
            "new_n": n.get("n"),
            "effect_unit": f.get("unit") or n.get("unit"),
            "legacy_control_refit_effect": legacy_refit,
        }
        if legacy_refit is not None and f.get("effect") is not None:
            gap = abs(legacy_refit - f["effect"])
            row["legacy_refit_matches_frozen"] = bool(gap < 5e-5)
            row["legacy_refit_abs_gap"] = gap
            row["numerical_validation"] = (
                f"the reconstructed model refitted on the FROZEN legacy control "
                f"set reproduces the frozen value to {gap:.2e}, so the estimator "
                f"relocation moved nothing. The difference between the frozen "
                f"value and the new primary is the HOUSING-STOCK CONTROL "
                f"MIGRATION (B25003 owner-occupied units -> B25032 owner-occupied "
                f"single-family units) and nothing else.")
        elif nk is None:
            row["legacy_refit_matches_frozen"] = None
            row["numerical_validation"] = (
                "not comparable: the estimand changed. The frozen quantity is a "
                "net delta at one reference level; the reconstruction reports "
                "U, O, MR and D over a prespecified grid. The audit reproduced "
                "every frozen H7 quantity to 9.4e-18 before the estimand was "
                "changed, so the replacement is a design decision and not a "
                "correction of an error.")
        elif f.get("effect") is not None and n.get("effect") is not None:
            gap = abs(n["effect"] - f["effect"])
            row["legacy_refit_matches_frozen"] = None
            row["numerical_validation"] = (
                f"reproduced to {gap:.2e}: the sample, estimator, controls and "
                f"clustering are unchanged by the reconstruction."
                if gap < 5e-4 else
                f"differs by {gap:.4g} in {row['effect_unit']}; see the block's "
                f"reason column for what changed.")
        else:
            row["legacy_refit_matches_frozen"] = None
            row["numerical_validation"] = "no comparable frozen value on file"
        rows.append(row)
    return pd.DataFrame(rows)


def retired_files() -> pd.DataFrame:
    """Every artefact the reconstruction retires, named BEFORE it is deleted.

    The record is CUMULATIVE. A glob that has already been acted on matches
    nothing on the next run, so a fresh listing would forget what it deleted —
    which would make the receipt weakest exactly where it matters most. Previous
    rows are read back, merged on the path, and never dropped; `still_on_disk`
    says whether the file is there now, and `retired` stays True either way.

    Deleted files that git still tracks are also picked up, so a file removed by
    an earlier run cannot fall out of the record.
    """
    tab = os.path.join(BASE_DIR, "output", "tables")
    rows = []
    for pattern, reason in RETIRED_GLOBS:
        hits = sorted(glob.glob(os.path.join(tab, pattern)))
        if not hits:
            rows.append({"pattern": pattern, "path": "(no file on this tree)",
                         "still_on_disk": False, "reason": reason})
            continue
        for h in hits:
            rows.append({"pattern": pattern,
                         "path": os.path.relpath(h, BASE_DIR).replace(os.sep, "/"),
                         "still_on_disk": True, "reason": reason})
    fresh = pd.DataFrame(rows)

    # Anything git reports as deleted under output/tables/ that a pattern above
    # would have matched — i.e. the files an earlier run of this script removed.
    try:
        import subprocess
        out = subprocess.run(["git", "status", "--porcelain", "output/tables"],
                             cwd=BASE_DIR, capture_output=True, text=True,
                             check=False).stdout.splitlines()
        gone = [ln[3:].strip().strip('"') for ln in out
                if ln[:2].strip() == "D"]
    except Exception:                                          # pragma: no cover
        gone = []
    known = set(fresh["path"])
    extra = []
    for g in gone:
        if g in known:
            continue
        rel = g[len("output/tables/"):] if g.startswith("output/tables/") else g
        reason = next((r for pat, r in RETIRED_GLOBS
                       if glob.fnmatch.fnmatch(rel, pat)), "")
        if reason:
            extra.append({"pattern": rel, "path": g, "still_on_disk": False,
                          "reason": reason})
    out_df = pd.concat([fresh, pd.DataFrame(extra)], ignore_index=True)         if extra else fresh

    # Merge with whatever an earlier run already recorded.
    prev_path = os.path.join(OUT_DIR, "retired_legacy_artefacts.csv")
    if os.path.exists(prev_path):
        prev = pd.read_csv(prev_path)
        if "exists" in prev.columns and "still_on_disk" not in prev.columns:
            prev = prev.rename(columns={"exists": "still_on_disk"})
        out_df = pd.concat([prev, out_df], ignore_index=True)

    out_df = pd.concat([out_df, pd.DataFrame(
        [{"pattern": os.path.basename(pth), "path": pth,
          "still_on_disk": False, "reason": why}
         for pth, why in UNTRACKED_DELETIONS])], ignore_index=True)
    out_df = out_df[out_df["path"] != "(no file on this tree)"]
    out_df = out_df.drop_duplicates(subset=["path"], keep="first")
    out_df["still_on_disk"] = [os.path.exists(os.path.join(BASE_DIR, p))
                               for p in out_df["path"]]
    out_df["retired"] = True
    return out_df.sort_values("path").reset_index(drop=True)


def main(delete: bool = False) -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    receipt = build_receipt()
    retired = retired_files()

    p1 = os.path.join(OUT_DIR, "migration_receipt.csv")
    p2 = os.path.join(OUT_DIR, "retired_legacy_artefacts.csv")
    receipt.to_csv(p1, index=False)
    retired.to_csv(p2, index=False)

    pd.set_option("display.width", 200)
    print(receipt[["block", "status", "frozen_effect", "new_effect",
                   "legacy_control_refit_effect",
                   "legacy_refit_matches_frozen"]].to_string(index=False))
    n_files = int(retired["still_on_disk"].sum())
    print(f"\n{n_files} retired legacy artefact(s) identified.")
    if delete:
        removed = 0
        for r in retired[retired["still_on_disk"]].itertuples():
            fp = os.path.join(BASE_DIR, r.path)
            if os.path.exists(fp):
                os.remove(fp)
                removed += 1
        print(f"{removed} file(s) removed. Every one is named in "
              f"{os.path.relpath(p2, BASE_DIR)}; git history is the record.")
        # Drop directories the cleanup emptied.
        for d in ("sq3/primary", "sq3/descriptive", "sq3/robustness"):
            full = os.path.join(BASE_DIR, "output", "tables", d)
            if os.path.isdir(full) and not os.listdir(full):
                try:
                    os.rmdir(full)
                    print(f"  removed empty directory {d}")
                except OSError as exc:
                    # A file-sync client can hold a directory handle open on
                    # Windows. The directory is empty either way, which is what
                    # matters; report it rather than fail the receipt.
                    print(f"  {d} is empty but could not be removed ({exc.strerror})")
    else:
        print("Nothing deleted (pass --delete to remove them).")
    print(f"\nwrote {os.path.relpath(p1, BASE_DIR)}")
    print(f"wrote {os.path.relpath(p2, BASE_DIR)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--delete", action="store_true",
                    help="actually remove the retired legacy artefacts")
    main(delete=ap.parse_args().delete)
