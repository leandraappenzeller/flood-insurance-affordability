"""
SQ3 Equity — the baseline-vintage consistency patch: inventory, pre-patch
freeze, and the numerical diff receipt.

WHAT THE PATCH IS
-----------------
The frozen temporal rule for tract-level change analyses is

    X(Y0)  ->  Delta Y (Y0 -> Y1)

so for the 2023->2024 analyses every TIME-VARYING contextual covariate is
measured at the 2023 baseline. H6b already followed it. Two SUPPORTING blocks
did not, because the 2026-08-19 result freeze explicitly forbade them from
moving while it froze H6b:

  * the racial/ethnic R1 / R2 2023->2024 change models
  * the mandatory-purchase appendix 2023->2024 change models

This script does the bookkeeping around aligning them: it inventories the
affected models FROM PRODUCTION CODE rather than from an assumed list, records
their pre-patch values, hashes everything that must not move, and afterwards
produces the numerical diff receipt.

    python scripts/equity_baseline_vintage_patch.py --stage pre
        ... apply the patch, rerun the stages ...
    python scripts/equity_baseline_vintage_patch.py --stage post

Outputs, in output/tables/diagnostics/equity_baseline_vintage_patch/:

    01_affected_model_inventory.csv
    02_pre_patch_result_freeze.csv
    03_must_not_move_hashes.csv
    04_numerical_diff_receipt.csv
    05_changed_supporting_results_summary.csv
"""

from __future__ import annotations

import argparse
import glob
import hashlib
import os
import sys

import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE_DIR, "src"))

import sq3_equity_core as _C     # noqa: E402

#: The baseline suffix, read from the analysis core so this receipt cannot
#: disagree with the code it audits.
BASELINE_SUFFIX = _C.BASELINE_SUFFIX

SQ3 = os.path.join(BASE_DIR, "output", "tables", "sq3")
OUT_DIR = os.path.join(BASE_DIR, "output", "tables", "diagnostics",
                       "equity_baseline_vintage_patch")

RACE_FILE = os.path.join(SQ3, "race", "03_change_extension_r1_r2.csv")
RACE_JOINT = os.path.join(SQ3, "race", "04_joint_composition_tests.csv")
MP_FILE = os.path.join(SQ3, "appendix", "mandatory_purchase",
                       "a02_mandatory_purchase_change_associations.csv")

#: Everything the patch must leave numerically alone. Directory prefixes under
#: output/tables/sq3/, plus the two race files that are NOT change models.
MUST_NOT_MOVE_DIRS: tuple[str, ...] = (
    "landscape", "h6a_levels", "h6b_changes", "crs", "h7_measurement",
    "synthesis",
)
#: Race files that describe 2024 LEVELS, not 2023->2024 changes. They may
#: legitimately use 2024 tract characteristics and must not be re-vintaged.
RACE_LEVEL_FILES: tuple[str, ...] = (
    "race/01_risk_context_by_composition_2024.csv",
    "race/02_levels_by_composition_2024.csv",
)
#: The FIAR decomposition appendix is untouched by this patch.
APPENDIX_UNTOUCHED_GLOB = "appendix/a0*_fiar_decomposition_*.csv"


# ---------------------------------------------------------------------------
# 01 — the affected-model inventory, read from production code
# ---------------------------------------------------------------------------
def affected_model_inventory() -> pd.DataFrame:
    """Enumerate the affected models by INTERROGATING the modules, not a list.

    The count is derived: the race block fits one model per (change outcome x
    specification) and the appendix does the same, so the inventory follows
    whatever those modules currently declare. If a specification is added or
    removed the inventory follows it without being edited.
    """
    import sq3_changes_core as CH
    import sq3_equity_core as C
    import sq3_race_core as R
    import core_io
    MP = core_io.load_sibling("11e_SQ3_appendix_mandatory_purchase.py",
                              "_mp_for_inventory")

    def _controls(vintage: str, focal_included: bool, extra: list) -> list:
        focal = CH.FOCAL_BY_VINTAGE[vintage]
        base = [c for c in CH.VINTAGES[vintage] if c != focal]
        return list(extra) + base + ([focal] if focal_included else [])

    rows = []
    race_v = getattr(R, "RACE_CONTROL_VINTAGE", CH.PRIMARY_VINTAGE)
    for _tid, outcome in C.H6B_MARGINS:
        for spec in (R.SPEC_R1, R.SPEC_R2):
            cols = _controls(race_v, spec == R.SPEC_R2, list(R.RACE_COLS))
            rows.append({
                "block": "RACE_CHANGE",
                "model_id": f"race::{outcome}::{spec}",
                "outcome": outcome,
                "R1_or_R2": "R1" if spec == R.SPEC_R1 else "R2",
                "exposure": "tract racial/ethnic composition shares",
                "current_time_varying_controls": ", ".join(
                    c for c in cols if c != "flood_eal"),
                "current_control_vintage": race_v,
                "target_control_vintage": "2023_baseline",
                "fixed_context": "flood_eal (NRI FLOOD_EALT, not re-vintaged)",
            })
    mp_v = getattr(MP, "CONTROL_VINTAGE", CH.PRIMARY_VINTAGE)
    for _tid, outcome in C.H6B_MARGINS:
        for spec in (MP.SPEC_A, MP.SPEC_B):
            cols = _controls(mp_v, spec == MP.SPEC_B, [MP.EXPOSURE])
            rows.append({
                "block": "MANDATORY_APPENDIX",
                "model_id": f"mandatory::{outcome}::{spec}",
                "outcome": outcome,
                "R1_or_R2": "A" if spec == MP.SPEC_A else "B",
                "exposure": MP.EXPOSURE + " (fixed 2023, unchanged)",
                "current_time_varying_controls": ", ".join(
                    c for c in cols if c not in ("flood_eal", MP.EXPOSURE)),
                "current_control_vintage": mp_v,
                "target_control_vintage": "2023_baseline",
                "fixed_context": "flood_eal (NRI FLOOD_EALT, not re-vintaged)",
            })

    inv = pd.DataFrame(rows)

    # sample counts, read from the artefacts the blocks actually wrote
    n_by_model: dict[tuple[str, str], tuple] = {}
    if os.path.exists(RACE_FILE):
        r = pd.read_csv(RACE_FILE)
        for (o, sp), g in r.groupby(["outcome", "spec"]):
            n_by_model[("RACE_CHANGE", f"race::{o}::{sp}")] = (
                int(g["n_tracts"].iloc[0]), int(g["n_counties"].iloc[0]))
    if os.path.exists(MP_FILE):
        m = pd.read_csv(MP_FILE)
        for (o, sp), g in m.groupby(["outcome", "spec"]):
            n_by_model[("MANDATORY_APPENDIX", f"mandatory::{o}::{sp}")] = (
                int(g["n_tracts"].iloc[0]), int(g["n_counties"].iloc[0]))
    inv["sample_n"] = [n_by_model.get((b, m), (np.nan, np.nan))[0]
                       for b, m in zip(inv["block"], inv["model_id"])]
    inv["county_n"] = [n_by_model.get((b, m), (np.nan, np.nan))[1]
                       for b, m in zip(inv["block"], inv["model_id"])]
    inv["status"] = np.where(
        inv["current_control_vintage"] == inv["target_control_vintage"],
        "ALREADY ALIGNED", "TO RE-VINTAGE")
    inv["timing_rule"] = "BASELINE_YEAR"
    inv["change_interval"] = "2023->2024"
    inv["note"] = (
        "the change models only. The race block's 2024 LEVEL descriptives are "
        "about 2024 protection levels and legitimately keep 2024 tract "
        "characteristics; they are not in this inventory.")
    return inv


# ---------------------------------------------------------------------------
# 02 / 03 — the pre-patch freeze
# ---------------------------------------------------------------------------
_RESULT_COLS = ("effect", "ci_low", "ci_high", "p_raw", "cluster_se",
                "coef_per_unit_share", "se_per_unit_share", "n_tracts",
                "n_counties", "joint_composition_wald_chi2",
                "joint_composition_wald_p", "wald_chi2", "wald_p")


def pre_patch_freeze() -> pd.DataFrame:
    """Every coefficient, interval, p-value and count the patch may move."""
    rows = []

    def _harvest(path: str, block: str, keys: list[str]) -> None:
        if not os.path.exists(path):
            return
        d = pd.read_csv(path)
        for _i, r in d.iterrows():
            model = "::".join(str(r[k]) for k in keys if k in d.columns)
            for c in _RESULT_COLS:
                if c in d.columns and pd.notna(r[c]):
                    rows.append({"block": block, "file": os.path.basename(path),
                                 "model": model, "quantity": c,
                                 "value": float(r[c])})

    _harvest(RACE_FILE, "RACE_CHANGE", ["outcome", "spec", "composition_variable"])
    _harvest(RACE_JOINT, "RACE_CHANGE", ["outcome", "spec"])
    _harvest(MP_FILE, "MANDATORY_APPENDIX", ["outcome", "spec"])
    out = pd.DataFrame(rows)
    out["captured"] = "pre-patch"
    return out


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def must_not_move_hashes() -> pd.DataFrame:
    """SHA-256 of every artefact the patch must leave alone.

    A whole-file hash is the strict form of the claim. Where a file legitimately
    changes because a metadata column moves with it, the numerical comparison in
    the diff receipt is the operative check and the hash is informational — the
    receipt says which is which.
    """
    rows = []
    for d in MUST_NOT_MOVE_DIRS:
        for p in sorted(glob.glob(os.path.join(SQ3, d, "**", "*.csv"),
                                  recursive=True)):
            rows.append({"group": d,
                         "file": os.path.relpath(p, SQ3).replace("\\", "/"),
                         "sha256": _sha256(p)})
    for rel in RACE_LEVEL_FILES:
        p = os.path.join(SQ3, *rel.split("/"))
        if os.path.exists(p):
            rows.append({"group": "race 2024 LEVELS (must not be re-vintaged)",
                         "file": rel, "sha256": _sha256(p)})
    for p in sorted(glob.glob(os.path.join(SQ3, *APPENDIX_UNTOUCHED_GLOB.split("/")))):
        rows.append({"group": "FIAR decomposition appendix",
                     "file": os.path.relpath(p, SQ3).replace("\\", "/"),
                     "sha256": _sha256(p)})
    out = pd.DataFrame(rows)
    out["captured"] = "pre-patch"
    out["rule"] = ("must remain numerically unchanged; a whole-file hash may "
                   "still move if a metadata column is added, which the diff "
                   "receipt distinguishes from a numerical change")
    return out


# ---------------------------------------------------------------------------
# 04 / 05 — the post-patch receipts
# ---------------------------------------------------------------------------
#: Where the pre-freeze copy of the frozen tree lives, when one is available.
#: The 2026-08-19 result freeze verified that it moved no race number, so for
#: the race blocks it is a VALID pre-patch baseline: identical through the
#: freeze means the snapshot still holds the pre-patch values.
PREFREEZE_SNAPSHOT = os.environ.get("SQ3_PREFREEZE_SNAPSHOT", "")

#: Registries describe the analysis; they hold no estimate. A hash movement
#: here is a note or a column, never a result — but that is asserted below
#: rather than assumed, by checking no estimate-shaped column is present.
_ESTIMATE_COLS = ("coef", "estimate", "se", "std_err", "p_value", "p_holm",
                  "t_stat", "ci_low", "ci_high", "ape", "mean", "median")

#: REGISTRIES describe the analysis; they do not report it. They are compared by
#: the estimate-column rule rather than against the pre-freeze snapshot, and the
#: reason is specific rather than a convenience: the 2026-08-19 RESULT FREEZE
#: rewrote this prose itself (H7 status PROVISIONAL -> STRUCTURED, the H6b
#: per-margin verdict_allowed flag, the control-vintage rows). A snapshot taken
#: BEFORE that freeze therefore cannot serve as a PRE-PATCH baseline for them:
#: it would attribute the freeze's edits to this patch. The freeze's own
#: numerical receipt cannot arbitrate either, because it tracked estimates and a
#: registry holds none. So the claim actually checked here is the one that
#: matters — that the file carries no estimate for a patch to have moved.
_REGISTRY_FILES = ("analysis_registry.csv", "multiplicity_registry.csv",
                   "sample_registry.csv", "control_registry.csv",
                   "change_model_timing_registry.csv",
                   "change_model_control_registry.csv")


def _numeric_recheck(rel: str) -> tuple[str, str]:
    """Why a must-not-move file's hash moved: metadata, or an actual number.

    A hash is a blunt instrument — adding one provenance column moves it exactly
    as a changed coefficient would. So when a hash moves, the file is compared
    CELL BY CELL on the columns it shares with its pre-patch copy. Only if every
    shared numeric cell is identical is the movement classified as metadata.
    Columns present now and absent before are reported, never ignored.
    """
    live = os.path.join(SQ3, *rel.split("/"))
    base = (os.path.join(PREFREEZE_SNAPSHOT, *rel.split("/"))
            if PREFREEZE_SNAPSHOT else "")
    if not rel.endswith(".csv"):
        return "UNVERIFIED", "not a table; no cell-level comparison possible"
    now = pd.read_csv(live)

    if os.path.basename(rel) in _REGISTRY_FILES:
        base = ""  # see _REGISTRY_FILES: the snapshot pre-dates the freeze
    if not (base and os.path.exists(base)):
        # No pre-patch copy. The claim can still be settled for a registry,
        # which by construction carries no estimate: if no estimate-shaped
        # column exists, no estimate can have moved.
        est = [c for c in now.columns
               if any(k == c or c.endswith("_" + k) for k in _ESTIMATE_COLS)]
        if est:
            return ("UNVERIFIED",
                    f"no pre-patch copy and estimate-shaped columns present: {est}")
        return ("METADATA ONLY (no estimate column)",
                "registry table: describes the analysis, carries no estimate, "
                "so the movement is the added note/column")

    was = pd.read_csv(base)
    if len(was) != len(now):
        return "FAIL — row count moved", f"{len(was)} -> {len(now)} rows"
    added = [c for c in now.columns if c not in was.columns]
    removed = [c for c in was.columns if c not in now.columns]
    moved = []
    for c in was.columns:
        if c not in now.columns:
            continue
        a, b = was[c], now[c]
        if pd.api.types.is_numeric_dtype(a) and pd.api.types.is_numeric_dtype(b):
            x, y = a.to_numpy(float), b.to_numpy(float)
            if not np.array_equal(x, y, equal_nan=True):
                moved.append(f"{c} (max |d| {float(np.nanmax(np.abs(x - y))):.3g})")
        elif not a.astype(str).equals(b.astype(str)):
            moved.append(f"{c} (text)")
    if moved:
        return "FAIL — numbers moved", "; ".join(moved)
    note = f"added {added}" if added else "no column added"
    if removed:
        note += f"; REMOVED {removed}"
    return "METADATA ONLY (all shared cells identical)", note


def numerical_diff(pre: pd.DataFrame, hashes: pd.DataFrame) -> pd.DataFrame:
    """Every quantity, before and after, with whether it was allowed to move."""
    rows = []

    post = pre_patch_freeze()
    key = ["block", "file", "model", "quantity"]
    merged = pre.merge(post, on=key, how="outer", suffixes=("_before", "_after"))
    for _i, r in merged.iterrows():
        before, after = r["value_before"], r["value_after"]
        d = (abs(float(after) - float(before))
             if pd.notna(before) and pd.notna(after) else np.nan)
        rel = (d / abs(float(before))
               if pd.notna(d) and float(before) != 0 else np.nan)
        rows.append({
            "block": r["block"], "model": r["model"], "outcome": r["model"],
            "quantity": r["quantity"],
            "before": before, "after": after,
            "absolute_diff": d, "relative_diff": rel,
            "expected_to_change": True,
            "reason": ("control vintage re-aligned from 2024 contemporaneous to "
                       "2023 baseline, per the frozen X(Y0) -> Delta Y rule"),
            "validation": ("CHANGED (expected)" if pd.notna(d) and d > 0
                           else "unchanged"),
        })

    # everything else: numerical invariance, column by column
    for _i, h in hashes.iterrows():
        p = os.path.join(SQ3, *h["file"].split("/"))
        if not os.path.exists(p):
            rows.append({
                "block": h["group"], "model": h["file"], "outcome": "(file)",
                "quantity": "(present)", "before": "present", "after": "ABSENT",
                "absolute_diff": np.nan, "relative_diff": np.nan,
                "expected_to_change": False,
                "reason": "must not move", "validation": "FAIL — file lost"})
            continue
        now = _sha256(p)
        if now == h["sha256"]:
            verdict, why = "unchanged", "must not move"
        else:
            # A moved hash is a question, not a verdict. Settle it on the cells.
            verdict, why = _numeric_recheck(h["file"])
            verdict = f"HASH MOVED, {verdict}"
        rows.append({
            "block": h["group"], "model": h["file"], "outcome": "(file)",
            "quantity": "sha256", "before": h["sha256"][:16],
            "after": now[:16], "absolute_diff": np.nan, "relative_diff": np.nan,
            "expected_to_change": False,
            "reason": why,
            "validation": verdict})
    out = pd.DataFrame(rows)
    return out


def changed_supporting_summary(pre: pd.DataFrame) -> pd.DataFrame:
    """05 — the substantive movement, reported without judging it.

    Direction and whether the interval excludes zero, before and after. No
    column says "improved" or "deteriorated": the movement is the consequence
    of correcting the temporal alignment, not evidence about the models.
    """
    def _norm(key: str) -> str:
        """A model identity that survives the vintage rename.

        The race model key contains the composition variable, and the patch
        renames it — black_nh_share becomes black_nh_share_2023. Matching on
        the raw key therefore finds nothing and the whole race block would
        vanish from this receipt WITHOUT any error being raised: the very
        failure mode the receipt exists to prevent. So the vintage suffix is
        stripped for MATCHING only; both names are reported in the row.
        """
        return key.replace(BASELINE_SUFFIX, "")

    def _read(path: str, keys: list[str]) -> pd.DataFrame:
        if not os.path.exists(path):
            return pd.DataFrame()
        d = pd.read_csv(path)
        d["_model"] = d[keys].astype(str).agg("::".join, axis=1)
        d["_key"] = d["_model"].map(_norm)
        return d

    rows = []
    for path, block, keys in ((RACE_FILE, "RACE_CHANGE",
                               ["outcome", "spec", "composition_variable"]),
                              (MP_FILE, "MANDATORY_APPENDIX",
                               ["outcome", "spec"])):
        now = _read(path, keys)
        if now.empty:
            continue
        pb = pre[(pre["block"] == block)].copy()
        pb["_key"] = pb["model"].astype(str).map(_norm)
        b = pb.pivot_table(index="_key", columns="quantity", values="value",
                           aggfunc="first")
        matched = 0
        for _i, r in now.iterrows():
            m, k = r["_model"], r["_key"]
            if k not in b.index:
                continue
            matched += 1
            ob = b.loc[k]
            old_e, new_e = float(ob.get("effect", np.nan)), float(r["effect"])
            old_lo, old_hi = float(ob.get("ci_low", np.nan)), float(ob.get("ci_high", np.nan))
            new_lo, new_hi = float(r["ci_low"]), float(r["ci_high"])
            rows.append({
                "block": block,
                "model": m,
                "model_before_patch": k,
                "outcome": r["outcome"],
                "old_effect": old_e, "new_effect": new_e,
                "old_ci": f"[{old_lo:.6g}, {old_hi:.6g}]",
                "new_ci": f"[{new_lo:.6g}, {new_hi:.6g}]",
                "old_direction": ("positive" if old_e > 0 else
                                  "negative" if old_e < 0 else "zero"),
                "new_direction": ("positive" if new_e > 0 else
                                  "negative" if new_e < 0 else "zero"),
                "old_inference_reading": ("interval excludes zero"
                                          if (old_lo > 0 or old_hi < 0)
                                          else "interval covers zero"),
                "new_inference_reading": ("interval excludes zero"
                                          if (new_lo > 0 or new_hi < 0)
                                          else "interval covers zero"),
                "direction_changed": (np.sign(old_e) != np.sign(new_e)),
                "reading_changed": ((old_lo > 0 or old_hi < 0)
                                    != (new_lo > 0 or new_hi < 0)),
            })
        if not matched:
            raise AssertionError(
                f"the {block} block matched no pre-patch model, so it would "
                f"have been dropped from this receipt in silence. The model "
                f"key must be comparable across the patch.")
    out = pd.DataFrame(rows)
    out["framing"] = (
        "movement is the consequence of correcting the temporal alignment of "
        "the controls. It is NOT an improvement or a deterioration of the "
        "model, and the vintage was not chosen by looking at these numbers.")
    return out


def main(stage: str) -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    if stage == "pre":
        inv = affected_model_inventory()
        inv.to_csv(os.path.join(OUT_DIR, "01_affected_model_inventory.csv"),
                   index=False)
        pre = pre_patch_freeze()
        pre.to_csv(os.path.join(OUT_DIR, "02_pre_patch_result_freeze.csv"),
                   index=False)
        h = must_not_move_hashes()
        h.to_csv(os.path.join(OUT_DIR, "03_must_not_move_hashes.csv"),
                 index=False)
        print(f"affected models: {len(inv)} "
              f"({inv['block'].value_counts().to_dict()})")
        print(f"  to re-vintage : {int((inv['status'] == 'TO RE-VINTAGE').sum())}")
        print(f"pre-patch quantities frozen : {len(pre)}")
        print(f"must-not-move files hashed  : {len(h)}")
        return

    pre = pd.read_csv(os.path.join(OUT_DIR, "02_pre_patch_result_freeze.csv"))
    h = pd.read_csv(os.path.join(OUT_DIR, "03_must_not_move_hashes.csv"))
    diff = numerical_diff(pre, h)
    diff.to_csv(os.path.join(OUT_DIR, "04_numerical_diff_receipt.csv"), index=False)
    summ = changed_supporting_summary(pre)
    summ.to_csv(os.path.join(OUT_DIR,
                             "05_changed_supporting_results_summary.csv"),
                index=False)
    pd.set_option("display.width", 220)
    print(diff["validation"].value_counts().to_string())
    moved = diff[(~diff["expected_to_change"])
                 & (diff["validation"] != "unchanged")]
    if len(moved):
        print(f"\nfiles whose HASH moved ({len(moved)}), settled cell by cell:")
        print(moved[["block", "model", "validation", "reason"]]
              .to_string(index=False))
    bad = diff[diff["validation"].str.contains("FAIL|UNVERIFIED", regex=True)]
    print(f"\nmust-not-move failures / unverified: {len(bad)}")
    ch = diff[diff["expected_to_change"] & (diff["validation"].str.startswith("CHANGED"))]
    print(f"\nsupporting quantities that moved: {len(ch)}")
    print(f"summary rows: {len(summ)}; direction changed on "
          f"{int(summ['direction_changed'].sum())}, reading changed on "
          f"{int(summ['reading_changed'].sum())}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stage", choices=["pre", "post"], required=True)
    main(ap.parse_args().stage)
