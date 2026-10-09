"""audit_reproducibility.py - stage provenance and stale artefacts

PURPOSE   A tool, not a stage: scans every src/ script for provenance features
          (text heuristic, part A) and compares artefact and input modification
          times (part B).
INPUTS    src/*.py; the artefacts under data/processed/ and output/tables/ and
          the inputs they were computed from
OUTPUTS   output/tables/pipeline/reproducibility_audit/ (one CSV per part)
RUN       python scripts/audit_reproducibility.py - before a hand-in audit;
          read-only towards every analysis artefact
REGISTER  -

AUDIT_REPRODUCIBILITY.PY — which pipeline stages carry a provenance record,
                           and which artefacts are stale

It lives in scripts/, not src/. src/ is the numbered pipeline, where a file's
position in the ordering is part of what it means; this is a TOOL that reads
that pipeline and belongs beside the other tools. While it sat in src/ it turned
up as a row in its own audit, scoring 0/5 for provenance features it has no
business having.
============================================================================
PURPOSE
-------
Answer two questions mechanically, for EVERY script in src/, instead of one
script at a time by hand:

  A  Which reproducibility features does each stage have? Manifest, run log,
     input hashes, git state, environment record, declared seed, dirty-tree
     refusal, and where it writes its results.

  B  Which artefacts are older than the inputs they were computed from? An
     artefact older than its input was computed from data that no longer
     exists in that form.

WHAT PART A IS, AND IS NOT
--------------------------
Part A is a TEXT HEURISTIC. It searches each source file for the names of the
helpers this project uses for provenance. It can therefore be wrong in both
directions:

  false negative  a stage records provenance through a helper this scan does
                  not know the name of
  false positive  the name appears in a comment or a docstring, not in code

It flags candidates for manual reading. It proves nothing on its own. Every
row it marks must be confirmed by opening the file before any claim is made
about it.

Part B is not a heuristic: modification times are facts. But a newer input
does not always mean the artefact is wrong — an input may have been rewritten
with identical content. Part B says "re-run to be sure", not "this is wrong".

READ-ONLY. Writes one CSV per part into output/tables/pipeline/reproducibility_audit/ and nothing
else. Touches no analysis artefact.

RUN
---
  python scripts/audit_reproducibility.py
"""

from __future__ import annotations

import os
import re
import sys
from datetime import UTC, datetime

import pandas as pd

# =============================================================
# CONSTANTS
# =============================================================
SRC_DIR = "src"
OUT_DIR = os.path.join("output", "tables", "pipeline", "reproducibility_audit")
OUT_FEATURES = "audit_A_stage_features.csv"
OUT_STALENESS = "audit_B_artefact_staleness.csv"

# The provenance helpers this project actually uses. Each entry is
# (feature name, regex). The regexes deliberately look for CALLS and
# ASSIGNMENTS rather than bare words, to cut down on docstring matches.
FEATURE_PATTERNS: dict[str, str] = {
    "writes_manifest":     r"\bwrite_manifest\s*\(|json\.dump\s*\(\s*manifest",
    "has_run_log":         r"\bclass\s+_Tee\b|\bLOG_PATH\b",
    "hashes_inputs":       r"\bsha256_file\s*\(",
    "records_git_state":   r"\bgit_state\s*\(",
    "records_environment": r"\benvironment_info\s*\(",
    "declares_seed":       r"^\s*RANDOM_SEED\s*[:=]|\bseed\s*=\s*RANDOM_SEED\b",
    "refuses_dirty_tree":  r"require_clean_working_tree\s*\(",
    "has_argparse":        r"\badd_argument\s*\(",
    "validates_inputs":    r"\bvalidate_\w+\s*\(|\braise\s+FileNotFoundError",
}

# Where a stage writes. Both are counted: a stage that writes results into the
# intermediate data directory is not wrong by itself (07 legitimately does), but
# a stage that writes RESULTS there is worth a second look.
WRITE_PATTERNS: dict[str, str] = {
    "writes_to_output_tables": r"output[\"'/\\\s,)]+.*tables|OUTPUT_DIR|PRIMARY_DIR|TABLE_ROOT",
    "writes_to_data_processed": r"PROCESSED_DATA_DIR|data[/\\]processed",
    "calls_to_csv":  r"\.to_csv\s*\(",
    "calls_to_parquet": r"\.to_parquet\s*\(",
}

# Directories scanned in part B. Order matters only for reporting.
ARTEFACT_DIRS = [
    os.path.join("data", "processed"),
    os.path.join("output", "tables"),
]

# Files whose modification time defines "the inputs changed". Anything older
# than the newest of these was computed before the current data existed.
# Resolved by glob at runtime; missing patterns are reported, not assumed.
INPUT_GLOBS = [
    os.path.join("data", "processed", "nfip_sfh_analysis.parquet"),
    os.path.join("data", "processed", "fiar_tract_*.parquet"),
    os.path.join("data", "processed", "acs_analysis_*.parquet"),
    os.path.join("data", "processed", "matched_tract_*.parquet"),
]

DIRTY_SUFFIXES = (".csv", ".json", ".parquet", ".png", ".pdf", ".svg", ".xlsx")


# =============================================================
# PART A — stage features
# =============================================================

def strip_docstrings_and_comments(text: str) -> str:
    """Remove triple-quoted blocks and trailing comments.

    Crude but effective at the one thing that matters here: stopping a feature
    name mentioned in a docstring from counting as an implementation. It can
    over-remove when a string literal contains a triple quote, so a stage whose
    result looks surprising must be read by hand.
    """
    text = re.sub(r'""".*?"""', "", text, flags=re.S)
    text = re.sub(r"'''.*?'''", "", text, flags=re.S)
    text = re.sub(r"(?m)#.*$", "", text)
    return text


def audit_stage_features(base_dir: str) -> pd.DataFrame:
    """Part A: one row per src/ script with its provenance features."""
    src = os.path.join(base_dir, SRC_DIR)
    if not os.path.isdir(src):
        raise FileNotFoundError(f"No {SRC_DIR}/ directory under {base_dir}")

    rows: list[dict[str, object]] = []
    for name in sorted(os.listdir(src)):
        if not name.endswith(".py"):
            continue
        path = os.path.join(src, name)
        with open(path, encoding="utf-8", errors="replace") as fh:
            raw = fh.read()
        code = strip_docstrings_and_comments(raw)

        rec: dict[str, object] = {
            "script": name,
            "total_lines": raw.count("\n") + 1,
            "code_lines_scanned": code.count("\n") + 1,
        }
        for feature, pattern in FEATURE_PATTERNS.items():
            rec[feature] = bool(re.search(pattern, code, flags=re.M))
        for feature, pattern in WRITE_PATTERNS.items():
            rec[feature] = bool(re.search(pattern, code, flags=re.M))

        provenance = [
            "writes_manifest", "hashes_inputs", "records_git_state",
            "records_environment", "has_run_log",
        ]
        present = sum(bool(rec[f]) for f in provenance)
        rec["provenance_score"] = f"{present}/{len(provenance)}"
        rec["writes_anything"] = bool(rec["calls_to_csv"] or rec["calls_to_parquet"])
        # A stage that produces artefacts but records no provenance is the
        # pattern worth reading by hand. Stated as a FLAG, not a verdict.
        rec["flag_writes_without_provenance"] = bool(
            rec["writes_anything"] and present < len(provenance))
        rec["note"] = ("heuristic text scan; confirm by reading the file before "
                       "making any claim about this row")
        rows.append(rec)

    return pd.DataFrame(rows)


# =============================================================
# PART B — artefact staleness
# =============================================================

def newest_input_mtime(base_dir: str) -> tuple[float, str, list[str]]:
    """(mtime, path, missing_patterns) for the most recently modified input."""
    import glob

    newest_t, newest_p = 0.0, ""
    missing: list[str] = []
    for pattern in INPUT_GLOBS:
        hits = glob.glob(os.path.join(base_dir, pattern))
        if not hits:
            missing.append(pattern)
            continue
        for h in hits:
            t = os.path.getmtime(h)
            if t > newest_t:
                newest_t, newest_p = t, os.path.relpath(h, base_dir)
    return newest_t, newest_p, missing


def audit_staleness(base_dir: str) -> tuple[pd.DataFrame, dict[str, object]]:
    """Part B: every artefact against the newest input; (rows, meta)."""
    newest_t, newest_p, missing = newest_input_mtime(base_dir)

    rows: list[dict[str, object]] = []
    for rel_dir in ARTEFACT_DIRS:
        root = os.path.join(base_dir, rel_dir)
        if not os.path.isdir(root):
            continue
        for dirpath, _dirnames, filenames in os.walk(root):
            for fn in sorted(filenames):
                if not fn.lower().endswith(DIRTY_SUFFIXES):
                    continue
                full = os.path.join(dirpath, fn)
                t = os.path.getmtime(full)
                rows.append({
                    "artefact": os.path.relpath(full, base_dir).replace(os.sep, "/"),
                    "size_bytes": os.path.getsize(full),
                    "modified_utc": datetime.fromtimestamp(
                        t, tz=UTC).isoformat(timespec="seconds"),
                    "age_vs_newest_input_hours": (newest_t - t) / 3600.0,
                    "older_than_newest_input": t < newest_t,
                    "newest_input": newest_p,
                })

    df = pd.DataFrame(rows).sort_values("modified_utc").reset_index(drop=True)
    meta = {
        "newest_input": newest_p,
        "newest_input_modified_utc": (
            datetime.fromtimestamp(newest_t, tz=UTC).isoformat(timespec="seconds")
            if newest_t else "none found"),
        "missing_input_patterns": missing,
        "n_artefacts": int(len(df)),
        "n_older_than_newest_input": int(df["older_than_newest_input"].sum()) if len(df) else 0,
    }
    return df, meta


# =============================================================
# REPORTING
# =============================================================

def report(df_a: pd.DataFrame, df_b: pd.DataFrame, meta: dict[str, object]) -> None:
    """Print both parts of the audit and the staleness summary."""
    print("=" * 78)
    print("REPRODUCIBILITY AUDIT (read-only)")
    print("=" * 78)

    print("\nA. Provenance features per stage")
    print("   Part A is a TEXT HEURISTIC. Confirm every row by reading the file.")
    print(f"\n   {'Script':<34}{'Prov.':>7}{'Manif':>7}{'Log':>5}{'Hash':>6}"
          f"{'Git':>5}{'Env':>5}{'Dirty':>7}{'Writes':>8}")
    for _, r in df_a.iterrows():
        if not r["writes_anything"]:
            continue
        def m(x: object) -> str:
            return "yes" if bool(x) else "-"
        print(f"   {str(r['script'])[:33]:<34}{str(r['provenance_score']):>7}"
              f"{m(r['writes_manifest']):>7}{m(r['has_run_log']):>5}"
              f"{m(r['hashes_inputs']):>6}{m(r['records_git_state']):>5}"
              f"{m(r['records_environment']):>5}{m(r['refuses_dirty_tree']):>7}"
              f"{'output' if r['writes_to_output_tables'] else 'data/'  :>8}")

    flagged = df_a[df_a["flag_writes_without_provenance"]]
    print(f"\n   {len(flagged)} stage(s) produce artefacts with an incomplete provenance")
    print("   record. That is a candidate list for reading, not a defect list.")

    print("\nB. Artefact staleness")
    print(f"   Newest input : {meta['newest_input']} ({meta['newest_input_modified_utc']})")
    if meta["missing_input_patterns"]:
        print(f"   NOT FOUND    : {meta['missing_input_patterns']}")
    print(f"   Artefacts    : {meta['n_artefacts']}, of which "
          f"{meta['n_older_than_newest_input']} are older than that input.")
    if len(df_b):
        stale = df_b[df_b["older_than_newest_input"]]
        if len(stale):
            print("\n   Oldest 15 artefacts older than the newest input:")
            for _, r in stale.head(15).iterrows():
                print(f"     {str(r['modified_utc'])[:16]}  "
                      f"{float(r['age_vs_newest_input_hours']):7.1f}h  {r['artefact']}")
    print("\n   An artefact older than its input was computed from data that no")
    print("   longer exists in that form. Re-run the stage that owns it.")
    print("\nThis script states no verdict about any analysis result.")


# =============================================================
# MAIN
# =============================================================

def main() -> None:
    """Run both parts, write their CSVs and print the report."""
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out_dir = os.path.join(base_dir, OUT_DIR)
    os.makedirs(out_dir, exist_ok=True)

    df_a = audit_stage_features(base_dir)
    df_b, meta = audit_staleness(base_dir)

    df_a.to_csv(os.path.join(out_dir, OUT_FEATURES), index=False, lineterminator="\n")
    df_b.to_csv(os.path.join(out_dir, OUT_STALENESS), index=False, lineterminator="\n")

    report(df_a, df_b, meta)
    print("\nWritten:")
    for n in (OUT_FEATURES, OUT_STALENESS):
        print(f"  {OUT_DIR.replace(os.sep, '/')}/{n}")


if __name__ == "__main__":
    sys.exit(main())
