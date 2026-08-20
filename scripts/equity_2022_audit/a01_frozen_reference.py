"""
A01 — the immutable reference state.

Records the environment, the production configuration and a digest of every
frozen input and canonical SQ3 output, BEFORE any shadow work happens. The
audit is invalid if any of these digests change; a02..a99 re-check them.
"""
from __future__ import annotations

import os
import platform
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit_lib as A

sys.path.insert(0, A.REPO_ROOT)
import config  # the PRODUCTION config, read only


KEY_PROCESSED = [
    ("nfip stage-00 pre-filter output", "data/processed/nfip_sfh_primary.parquet"),
    ("nfip stage-03 analysis file", "data/processed/nfip_sfh_analysis.parquet"),
    ("acs analysis 2023", "data/processed/acs_analysis_2023.parquet"),
    ("acs analysis 2024", "data/processed/acs_analysis_2024.parquet"),
    ("acs race 2023", "data/processed/acs_race_2023.parquet"),
    ("acs race 2024", "data/processed/acs_race_2024.parquet"),
    ("sq2 dynamic tract panel", "data/processed/dyn_panel_tract.parquet"),
    ("fiar tract 2023 (B19013)", "data/processed/fiar_tract_B19013_2023.parquet"),
    ("fiar tract 2024 (B19013)", "data/processed/fiar_tract_B19013_2024.parquet"),
    ("nri flood index tract", "data/processed/nri_flood_index_tract.parquet"),
    ("raw nfip extract", "data/raw/FimaNfipPoliciesV2.parquet"),
]

CANONICAL_SQ3_DIRS = [
    "output/tables/sq3/landscape",
    "output/tables/sq3/h6a_levels",
    "output/tables/sq3/h6b_changes",
    "output/tables/sq3/crs",
    "output/tables/sq3/race",
    "output/tables/sq3/h7_measurement",
    "output/tables/sq3/synthesis",
    "output/tables/sq3/appendix",
]


def main() -> None:
    A.ensure_dirs()
    rows: list[dict[str, object]] = []

    # --- environment / config, as SCALAR facts, in the same table ---
    env = {
        "git_head": A.git("rev-parse", "HEAD"),
        "git_branch": A.git("rev-parse", "--abbrev-ref", "HEAD"),
        "git_head_subject": A.git("log", "-1", "--format=%s"),
        "git_head_date": A.git("log", "-1", "--format=%aI"),
        "git_n_modified": str(len([l for l in A.git("status", "--porcelain").splitlines()
                                   if l[:2].strip() in ("M", "MM", "AM")])),
        "git_n_deleted": str(len([l for l in A.git("status", "--porcelain").splitlines()
                                  if l[:2].strip() == "D"])),
        "git_n_untracked": str(len([l for l in A.git("status", "--porcelain").splitlines()
                                    if l.startswith("??")])),
        "git_working_tree_clean": str(A.git("status", "--porcelain") == ""),
        "python_version": sys.version.split()[0],
        "python_executable": sys.executable,
        "platform": platform.platform(),
        "conda_env": os.environ.get("CONDA_DEFAULT_ENV", "(not set in shell)"),
        "config.STATE_CODE": str(config.STATE_CODE),
        "config.YEARS": str(list(config.YEARS)),
        "config.TEST_MODE": str(config.TEST_MODE),
        "config.OCCUPANCY_TYPE": str(list(config.OCCUPANCY_TYPE)),
        "config.IN_FORCE_MODE": str(config.IN_FORCE_MODE),
        "config.IN_FORCE_SNAPSHOT_MONTH_DAY": str(config.IN_FORCE_SNAPSHOT_MONTH_DAY),
        "config.EXCLUDE_CANCELLED_AT_SNAPSHOT": str(config.EXCLUDE_CANCELLED_AT_SNAPSHOT),
        "config.MIN_POLICIES_PER_TRACT": str(config.MIN_POLICIES_PER_TRACT),
        "config.NFIP_PATH": str(config.NFIP_PATH),
        "config.NFIP_PATH_exists": str(os.path.exists(config.NFIP_PATH)),
        "config.NFIP_PROCESSED_PATH": str(config.NFIP_PROCESSED_PATH),
        "config.ACS_TABLES": str(sorted(config.ACS_TABLES)),
    }
    for k, v in env.items():
        rows.append({"kind": "environment", "role": k, "path": v, "exists": "",
                     "size_bytes": "", "mtime_utc": "", "sha256": ""})

    for role, rel in KEY_PROCESSED:
        rec = A.file_record(os.path.join(A.REPO_ROOT, rel), role)
        rec["kind"] = "key_input"
        rows.append(rec)

    for d in CANONICAL_SQ3_DIRS:
        full = os.path.join(A.REPO_ROOT, d)
        if not os.path.isdir(full):
            rows.append({"kind": "canonical_sq3", "role": d, "path": d,
                         "exists": False, "size_bytes": "", "mtime_utc": "",
                         "sha256": ""})
            continue
        for dirpath, _dirs, files in os.walk(full):
            for f in sorted(files):
                rec = A.file_record(os.path.join(dirpath, f), d.split("/")[-1])
                rec["kind"] = "canonical_sq3"
                rows.append(rec)

    out = pd.DataFrame(rows)[
        ["kind", "role", "path", "exists", "size_bytes", "mtime_utc", "sha256"]]
    A.write_table(out, "01_frozen_reference_manifest.csv")

    n_files = int((out["kind"] != "environment").sum())
    n_missing = int(((out["kind"] != "environment") & (out["exists"] == False)).sum())
    print(f"\n  {n_files} files fingerprinted, {n_missing} missing")


if __name__ == "__main__":
    main()
