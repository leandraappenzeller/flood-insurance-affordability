"""
AUDIT_LIB.PY — shared helpers for the 2022 NFIP/ACS extension diagnostic audit.

DIAGNOSTIC ONLY. Nothing here writes to a canonical production location, and
nothing here is imported by any production stage.

Every table this audit writes goes through write_table(), so every artefact
carries the same provenance columns and lands in the same directory.
"""
from __future__ import annotations

import hashlib
import os
import subprocess
import sys
from typing import Any, Iterable

import pandas as pd

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
AUDIT_DIR = os.path.join(REPO_ROOT, "output", "tables", "diagnostics",
                         "equity_2022_extension_audit")
FIG_DIR = os.path.join(AUDIT_DIR, "figures")
LOG_DIR = os.path.join(AUDIT_DIR, "logs")
RECEIPT_DIR = os.path.join(AUDIT_DIR, "shadow_receipts")
ISSUE_LOG = os.path.join(AUDIT_DIR, "00_issue_log.csv")

# TRANSIENT caches (pickled estimation frames, the swapped SQ2 panel). They
# are working state, not audit evidence, and they run to ~250 MB.
# output/tables/ is git-TRACKED, so they live OUTSIDE it, under the system
# temp directory. Deleting them costs a re-run of a40, nothing more.
CACHE_DIR = os.environ.get(
    "EQ22_CACHE_DIR",
    os.path.join(os.environ.get("TEMP", os.path.expanduser("~")),
                 "eq22_cache"))

ISSUE_COLUMNS = [
    "issue_id", "severity", "phase", "file_or_dataset", "expected", "observed",
    "evidence", "possible_explanation", "impact_on_2022", "impact_on_2023_2024",
    "automatic_fix_applied", "recommended_next_step", "status",
]

# The canonical raw NFIP extract. config.NFIP_PATH names a user profile that
# does not exist on this machine (see issue log), so the audit resolves the raw
# file from the repository's own data/raw/ instead. READ-ONLY in every use.
RAW_NFIP = os.path.join(REPO_ROOT, "data", "raw", "FimaNfipPoliciesV2.parquet")


def ensure_dirs() -> None:
    for d in (AUDIT_DIR, FIG_DIR, LOG_DIR, RECEIPT_DIR, CACHE_DIR):
        os.makedirs(d, exist_ok=True)


def write_table(df: pd.DataFrame, name: str) -> str:
    """Write one audit table and return its project-relative path."""
    ensure_dirs()
    path = os.path.join(AUDIT_DIR, name)
    df.to_csv(path, index=False)
    rel = os.path.relpath(path, REPO_ROOT).replace("\\", "/")
    print(f"  wrote {rel}  ({len(df):,} rows x {df.shape[1]} cols)")
    return rel


def write_text(text: str, name: str) -> str:
    ensure_dirs()
    path = os.path.join(AUDIT_DIR, name)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    rel = os.path.relpath(path, REPO_ROOT).replace("\\", "/")
    print(f"  wrote {rel}")
    return rel


def not_applicable(name: str, why: str) -> str:
    """A listed output that does not apply is recorded as a one-row statement,
    never fabricated and never silently omitted."""
    return write_table(pd.DataFrame([{"status": "NOT APPLICABLE", "reason": why}]),
                       name)


# ---------------------------------------------------------------- issue log
def log_issues(rows: Iterable[dict[str, Any]]) -> None:
    """Append rows to 00_issue_log.csv, de-duplicating on issue_id."""
    ensure_dirs()
    new = pd.DataFrame(list(rows))
    if new.empty:
        return
    for col in ISSUE_COLUMNS:
        if col not in new.columns:
            new[col] = ""
    new = new[ISSUE_COLUMNS]
    if os.path.exists(ISSUE_LOG):
        old = pd.read_csv(ISSUE_LOG, dtype=str).fillna("")
        combined = pd.concat([old, new.astype(str)], ignore_index=True)
        combined = combined.drop_duplicates(subset=["issue_id"], keep="last")
    else:
        combined = new.astype(str)
    combined = combined.sort_values("issue_id")
    combined.to_csv(ISSUE_LOG, index=False)
    print(f"  issue log now holds {len(combined)} row(s)")


# ---------------------------------------------------------------- hashing
def sha256_file(path: str, chunk: int = 1 << 22) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            b = fh.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def file_record(path: str, role: str = "") -> dict[str, Any]:
    exists = os.path.exists(path)
    rel = os.path.relpath(path, REPO_ROOT).replace("\\", "/") if exists else path
    return {
        "role": role,
        "path": rel,
        "exists": exists,
        "size_bytes": os.path.getsize(path) if exists else "",
        "mtime_utc": (pd.Timestamp(os.path.getmtime(path), unit="s", tz="UTC")
                      .isoformat() if exists else ""),
        "sha256": sha256_file(path) if exists else "",
    }


# ---------------------------------------------------------------- git
def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=REPO_ROOT, capture_output=True,
                          text=True).stdout.strip()


def frame_digest(df: pd.DataFrame) -> str:
    """A value-level digest that is invariant to row order and column order.

    Parquet metadata and row order can move while every value stays the same,
    so a file hash cannot answer 'are these the same numbers'. This can.
    """
    d = df.copy()
    d = d[sorted(d.columns)]
    d = d.sort_values(list(d.columns), kind="mergesort").reset_index(drop=True)
    return hashlib.sha256(
        d.to_csv(index=False, float_format="%.10g").encode("utf-8")).hexdigest()
