"""
The Equity RESULT-FREEZE numerical diff receipt.

Compares every canonical SQ3 quantity BEFORE the 2026-08-19 author freeze
against the same quantity after it, and says for each one whether it was
expected to move and why.

    output/tables/diagnostics/equity_reconstruction/
        equity_result_freeze_numerical_diff.csv

WHAT MAY MOVE
-------------
Only the canonical H6b values, because the freeze promoted the 2023-baseline
control specification over the 2024 contemporaneous one that had been displayed
as primary while the decision was open, and only robustness rows that follow
H6b.

WHAT MAY NOT MOVE
-----------------
PART I landscape · H6a · CRS primary · race · the H7 numerical grid ·
the appendices. A movement in any of those is a freeze failure, not a finding.

The pre-freeze side is read from a snapshot directory captured before the first
frozen run. Run:

    python scripts/equity_result_freeze_diff.py --pre <snapshot_dir>

where <snapshot_dir> is a copy of output/tables/sq3 taken before the freeze.
"""

from __future__ import annotations

import argparse
import glob
import os

import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LIVE = os.path.join(BASE_DIR, "output", "tables", "sq3")
OUT_DIR = os.path.join(BASE_DIR, "output", "tables", "diagnostics",
                       "equity_reconstruction")

#: (directory prefix, section label, may it change, why)
SECTIONS: tuple[tuple[str, str, bool, str], ...] = (
    ("landscape", "PART I landscape", False,
     "descriptive; untouched by all three author decisions"),
    ("h6a_levels/supporting", "PART II supporting levels", False,
     "2024 level outcomes; untouched by the H6b or H7 decisions"),
    ("h6a_levels/robustness", "PART II robustness", True,
     "the change half of R7/R8 follows the frozen H6b primary, and its sample "
     "was aligned to the primary's common frame"),
    ("h6a_levels", "PART II H6a primary", False,
     "the four 2024 margins; the freeze changed nothing they depend on"),
    ("h6b_changes/supporting", "PART III sensitivity", True,
     "the 2024 contemporaneous fit moved here from the primary directory when "
     "the 2023 baseline was promoted"),
    ("h6b_changes/robustness", "PART III robustness", True,
     "follows the frozen H6b primary"),
    ("h6b_changes", "PART III H6b primary", True,
     "PROMOTION OF 2023 BASELINE CONTROLS — the canonical H6b result was the "
     "2024 contemporaneous fit while the vintage decision was open"),
    ("crs", "PART IV CRS", False,
     "supporting institutional context; the freeze touched only its status "
     "vocabulary, not its estimands"),
    ("race", "PART V race", False,
     "pinned explicitly to its existing control vintage so the H6b freeze "
     "could not silently refit it"),
    ("h7_measurement", "PART VI H7", False,
     "H7's numbers are unchanged by design; only its STATUS metadata changed"),
    ("synthesis", "PART VII synthesis", True,
     "reports the frozen H6b values and the new interpretation categories"),
    ("appendix", "appendices", False,
     "FIAR decomposition and mandatory purchase; both untouched"),
)

#: FILE-level overrides, applied before the directory rules. One entry, and it
#: is here because the alternative was to let a demonstrated pre-existing defect
#: read as an unexplained movement caused by the freeze.
FILE_OVERRIDES: dict[str, tuple[str, bool, str]] = {
    "crs/16_crs_cluster_inference_comparison_2024.csv": (
        "PART IV CRS — dominant-community robustness", True,
        "PRE-EXISTING NON-DETERMINISM, DEMONSTRATED AND FIXED. The dominant "
        "rated community per tract was picked by sorting on (fips, n_policies) "
        "alone, so a tie between two equally dominant communities was broken by "
        "whichever row DuckDB's parallel GROUP BY emitted first. Two consecutive "
        "identical runs of the CRS stage, with no code change between them, "
        "produced 12,800 and 12,807 dominant-community clusters. The pre-freeze "
        "value is therefore one draw from a non-deterministic process, not a "
        "stable reference. The tie is now broken by the community number, the "
        "stage reproduces exactly across runs, and NO ESTIMAND CHANGED: the "
        "point estimates are identical to 1e-15 and the county-clustered "
        "PRIMARY rows are bit-identical."),
}

#: Columns that are metadata rather than results.
_META = ("status", "note", "reason", "role", "verdict", "label", "wording",
         "caveat", "rule", "definition", "interpretation", "source", "unit",
         "vintage", "date", "family", "spec", "outcome", "measure", "term")


def _is_result_column(name: str) -> bool:
    low = str(name).lower()
    return not any(m in low for m in _META)


def compare(pre_root: str) -> pd.DataFrame:
    rows = []
    seen: set[str] = set()
    # longest prefix first, so h6a_levels/robustness is claimed before h6a_levels
    ordered = sorted(SECTIONS, key=lambda t: -len(t[0]))
    for old in sorted(glob.glob(os.path.join(pre_root, "**", "*.csv"),
                                recursive=True)):
        rel = os.path.relpath(old, pre_root).replace("\\", "/")
        section = may_change = why = None
        if rel in FILE_OVERRIDES:
            section, may_change, why = FILE_OVERRIDES[rel]
        else:
            for prefix, label, mc, reason in ordered:
                if rel.startswith(prefix + "/"):
                    section, may_change, why = label, mc, reason
                    break
        if section is None:
            continue
        seen.add(rel)
        new = os.path.join(LIVE, rel)
        if not os.path.exists(new):
            rows.append({
                "section": section, "file": rel, "outcome": "(whole file)",
                "quantity": "(file present)", "pre_freeze_value": "present",
                "post_freeze_value": "ABSENT", "expected_to_change": may_change,
                "reason": why, "absolute_diff": np.nan,
                "validation": "MOVED (file relocated or removed)"
                if may_change else "FAIL — file lost"})
            continue
        a, b = pd.read_csv(old), pd.read_csv(new)
        if len(a) != len(b):
            rows.append({
                "section": section, "file": rel, "outcome": "(whole file)",
                "quantity": "row count", "pre_freeze_value": len(a),
                "post_freeze_value": len(b), "expected_to_change": may_change,
                "reason": why, "absolute_diff": abs(len(a) - len(b)),
                "validation": "CHANGED (expected)" if may_change
                else "FAIL — row count moved"})
            continue
        key = ("outcome" if "outcome" in a.columns else
               ("measure" if "measure" in a.columns else None))
        for c in a.columns:
            if c not in b.columns or not pd.api.types.is_numeric_dtype(a[c]):
                continue
            if not _is_result_column(c):
                continue
            x, y = a[c].to_numpy(float), b[c].to_numpy(float)
            if np.array_equal(x, y, equal_nan=True):
                continue
            with np.errstate(invalid="ignore"):
                d = float(np.nanmax(np.abs(x - y)))
            where = np.nanargmax(np.abs(x - y)) if len(x) else 0
            rows.append({
                "section": section, "file": rel,
                "outcome": (str(a[key].iloc[where]) if key else "(row %d)" % where),
                "quantity": c,
                "pre_freeze_value": float(x[where]),
                "post_freeze_value": float(y[where]),
                "expected_to_change": may_change,
                "reason": why, "absolute_diff": d,
                "validation": "CHANGED (expected)" if may_change
                else "FAIL — unrelated result moved"})
    # files that appeared only after the freeze
    for new in sorted(glob.glob(os.path.join(LIVE, "**", "*.csv"), recursive=True)):
        rel = os.path.relpath(new, LIVE).replace("\\", "/")
        if rel in seen or os.path.exists(os.path.join(pre_root, rel)):
            continue
        section = may_change = why = None
        for prefix, label, mc, reason in ordered:
            if rel.startswith(prefix + "/"):
                section, may_change, why = label, mc, reason
                break
        rows.append({
            "section": section or "(new)", "file": rel,
            "outcome": "(whole file)", "quantity": "(new artefact)",
            "pre_freeze_value": "absent", "post_freeze_value": "present",
            "expected_to_change": True,
            "reason": "written by the freeze (decision record, validation "
                      "receipt or relocated sensitivity)",
            "absolute_diff": np.nan, "validation": "NEW (expected)"})
    out = pd.DataFrame(rows)
    if out.empty:
        out = pd.DataFrame(columns=["section", "file", "outcome", "quantity",
                                    "pre_freeze_value", "post_freeze_value",
                                    "expected_to_change", "reason",
                                    "absolute_diff", "validation"])
    out["freeze_date"] = "2026-08-19"
    return out.sort_values(["section", "file", "quantity"]).reset_index(drop=True)


def main(pre_root: str) -> None:
    if not os.path.isdir(pre_root):
        raise SystemExit(f"pre-freeze snapshot not found: {pre_root}")
    os.makedirs(OUT_DIR, exist_ok=True)
    diff = compare(pre_root)
    path = os.path.join(OUT_DIR, "equity_result_freeze_numerical_diff.csv")
    diff.to_csv(path, index=False)

    fails = diff[diff["validation"].str.startswith("FAIL")]
    pd.set_option("display.width", 220)
    print(f"{len(diff)} row(s) in the diff receipt")
    print(diff["validation"].value_counts().to_string())
    print("\nchanged quantities, by section:")
    ch = diff[diff["validation"].str.startswith(("CHANGED", "MOVED"))]
    if ch.empty:
        print("  (none)")
    else:
        print(ch.groupby(["section", "quantity"]).size()
              .rename("n").reset_index().to_string(index=False))
    if len(fails):
        print(f"\nFAILURES ({len(fails)}) — an unrelated result moved:")
        print(fails[["section", "file", "outcome", "quantity",
                     "pre_freeze_value", "post_freeze_value",
                     "absolute_diff"]].to_string(index=False))
    else:
        print("\nNo unrelated result moved.")
    print(f"\nwrote {os.path.relpath(path, BASE_DIR)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pre", required=True,
                    help="snapshot of output/tables/sq3 taken before the freeze")
    main(ap.parse_args().pre)
