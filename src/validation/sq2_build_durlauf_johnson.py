"""Rebuild the Durlauf-Johnson reference sample of Hansen (2000) Section 5.

The script reads hansen/dur_john.dat, the Durlauf-Johnson file distributed
with Hansen's replication code, and writes the 96-country sample with the
transformed variables Hansen (2000) Section 5 uses. It writes
data/reference/dur_john_python.csv, read by sq2_validate_hansen.py, and a
manifest with the input SHA-256, git state, environment and the row count
after each filter step.

Notes
-----
Run::

    python src/validation/sq2_build_durlauf_johnson.py

The file name has no pipeline digit because the script is a one-off
converter outside the stage chain: no stage imports it, and its consumers
read only the CSV it writes.

Every filter, column index and transform is transcribed from Hansen's
hansen/growth.R, the script behind the published Section 5 results, with
the column meanings from hansen/dj_readme.R; each rule names its growth.R
line::

    growth.R L25-40   five filters, in this order:
                        col 5  (GDP60)  != -999
                        col 6  (GDP85)  != -999
                        col 10 (SCHOOL) != -999
                        col 11 (LIT60)  != -999
                        col 2  (NONOIL) == 1
    growth.R L44-51   transforms:
                        diff  = log(GDP85) - log(GDP60)   <- dependent variable
                        q     = GDP60                     <- threshold, level
                        gdp60 = log(GDP60)
                        iony  = log(IONY / 100)
                        pgro  = log(POPGRO / 100 + 0.05)  <- log(n + g + delta)
                        sch   = log(SCHOOL / 100)
                        lit   = LIT60                     <- threshold, level

The dependent variable is the log difference of GDP85 and GDP60, not
column 7 (GDPGRO), which Hansen does not read.

The output must have exactly 96 rows, Hansen's published n. The count is
an external anchor, not a parameter: if the transcription is wrong, the
script raises instead of writing a file. The published estimation counts
(18 / 78 at gamma-hat = 863; 40 and 19 inside the confidence intervals)
are checked by the replication runner, not here, which would make the
build circular.
"""

from __future__ import annotations

import sys  # noqa: E402
from pathlib import Path  # noqa: E402

# The repository root holds config.py; src/lib holds the shared modules and
# the other src/ folders hold the stages that load each other.
REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO_ROOT)] + [str(REPO_ROOT / "src" / folder) for folder in
                                   ("lib", "preprocessing", "analysis", "figures",
                                    "validation")]

import json
import os
import sys

import numpy as np
import pandas as pd


import core_io  # noqa: E402

BASE_DIR = os.fspath(REPO_ROOT)
RAW_PATH = os.path.join("hansen", "dur_john.dat")
OUT_DIR = os.path.join("data", "reference")
OUT_CSV = core_io.DUR_JOHN_CSV_FILENAME
OUT_MANIFEST = core_io.DUR_JOHN_MANIFEST_FILENAME

# Column names in dur_john.dat order (hansen/dj_readme.R). The comments carry
# the 1-based R index so the mapping can be checked.
RAW_COLUMNS: list[str] = [
    "NUMBER",   # 1  country number in the Summers-Heston dataset
    "NONOIL",   # 2  1 for non-oil-producing countries
    "INTER",    # 3  1 for countries with better quality data
    "OECD",     # 4  1 for OECD countries
    "GDP60",    # 5  per-capita GDP in 1960
    "GDP85",    # 6  per-capita GDP in 1985
    "GDPGRO",   # 7  average growth rate 1960-1985  (not used by Hansen's model)
    "POPGRO",   # 8  average growth rate of working-age population 1960-1985
    "IONY",     # 9  average investment/GDP 1960-1985
    "SCHOOL",   # 10 average secondary-school enrolment share 1960-1985
    "LIT60",    # 11 adult literacy fraction, 1960
]
MISSING_CODE = -999.0

# growth.R L48: g + delta, Hansen's (and Mankiw-Romer-Weil's) fixed 0.05.
G_PLUS_DELTA: float = 0.05

# Hansen's published sample size: an anchor, not a setting.
HANSEN_N: int = 96


def load_raw(base_dir: str) -> pd.DataFrame:
    """Read the whitespace-delimited raw file into a named frame.

    Parameters
    ----------
    base_dir : str
        Repository root.

    Returns
    -------
    pandas.DataFrame
        The raw rows with the columns of RAW_COLUMNS.

    Raises
    ------
    FileNotFoundError
        If hansen/dur_john.dat is missing.
    ValueError
        If the column count differs from RAW_COLUMNS.
    """
    path = os.path.join(base_dir, RAW_PATH)
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Missing {RAW_PATH}. It is tracked in this repository; restore it from git "
            f"rather than re-downloading, so the SHA-256 in the manifest stays meaningful.")
    # Read without names: with names, read_csv returns exactly len(names)
    # columns whatever the field count, and the check below could not fire.
    raw = pd.read_csv(path, sep=r"\s+", header=None)
    if raw.shape[1] != len(RAW_COLUMNS):
        raise ValueError(f"{RAW_PATH}: expected {len(RAW_COLUMNS)} columns, got {raw.shape[1]}")
    raw.columns = RAW_COLUMNS
    return raw


def apply_hansen_filters(raw: pd.DataFrame) -> tuple[pd.DataFrame, list[dict[str, object]]]:
    """Apply the five filters of growth.R L25-40 in Hansen's order.

    The filters commute, but the order is kept because the per-step counts
    are the audit trail a reader follows against growth.R line by line.

    Parameters
    ----------
    raw : pandas.DataFrame
        Frame returned by `load_raw`.

    Returns
    -------
    df : pandas.DataFrame
        Filtered frame with a fresh index.
    steps : list of dict
        One audit record per step with step, rule, removed and remaining.
    """
    steps: list[dict[str, object]] = []
    df = raw
    steps.append({"step": "raw", "rule": "as read from hansen/dur_john.dat",
                  "removed": 0, "remaining": int(len(df))})
    for col, rule in (("GDP60",  "col 5  GDP60  != -999   (growth.R L26-28)"),
                      ("GDP85",  "col 6  GDP85  != -999   (growth.R L29-31)"),
                      ("SCHOOL", "col 10 SCHOOL != -999   (growth.R L32-34)"),
                      ("LIT60",  "col 11 LIT60  != -999   (growth.R L35-37)")):
        before = len(df)
        df = df[df[col] != MISSING_CODE]
        steps.append({"step": f"drop {col} == -999", "rule": rule,
                      "removed": int(before - len(df)), "remaining": int(len(df))})
    before = len(df)
    df = df[df["NONOIL"] == 1]
    steps.append({"step": "keep NONOIL == 1", "rule": "col 2 NONOIL == 1 (growth.R L38-40)",
                  "removed": int(before - len(df)), "remaining": int(len(df))})
    return df.reset_index(drop=True), steps


def hansen_transforms(df: pd.DataFrame) -> pd.DataFrame:
    """Compute the transforms of growth.R L44-51 under Hansen's names.

    Parameters
    ----------
    df : pandas.DataFrame
        Filtered frame from `apply_hansen_filters`.

    Returns
    -------
    pandas.DataFrame
        Columns country_number, the model columns diff, gdp60, iony,
        pgro, sch, q and lit, and the raw columns carried through.

    Notes
    -----
    GDPGRO is carried through only so the output stays a superset of the
    raw file.
    """
    out = pd.DataFrame(index=df.index)
    out["country_number"] = df["NUMBER"].astype(int)
    # --- Hansen's dat, column by column -------------------------------------
    out["diff"] = np.log(df["GDP85"].to_numpy(float)) - np.log(df["GDP60"].to_numpy(float))
    out["gdp60"] = np.log(df["GDP60"].to_numpy(float))
    out["iony"] = np.log(df["IONY"].to_numpy(float) / 100.0)
    out["pgro"] = np.log(df["POPGRO"].to_numpy(float) / 100.0 + G_PLUS_DELTA)
    out["sch"] = np.log(df["SCHOOL"].to_numpy(float) / 100.0)
    out["q"] = df["GDP60"].to_numpy(float)          # threshold variable 1, level
    out["lit"] = df["LIT60"].to_numpy(float)        # threshold variable 2, level
    # --- carried through, unused by the model -------------------------------
    for col in ("NONOIL", "INTER", "OECD", "GDP60", "GDP85", "GDPGRO", "POPGRO", "IONY",
                "SCHOOL", "LIT60"):
        out[col] = df[col].to_numpy(float)
    return out


def build(base_dir: str) -> tuple[pd.DataFrame, dict[str, object]]:
    """Build the 96-row analysis frame and its per-step audit trail.

    Parameters
    ----------
    base_dir : str
        Repository root.

    Returns
    -------
    out : pandas.DataFrame
        Frame from `hansen_transforms`.
    audit : dict
        Raw and final row counts, the filter steps and whether the count
        matches Hansen's published n.

    Raises
    ------
    ValueError
        If the sample does not have HANSEN_N rows or a model column is not
        finite.
    """
    raw = load_raw(base_dir)
    n_raw = len(raw)
    print(f"Read {RAW_PATH}: {n_raw} rows x {raw.shape[1]} columns")

    filtered, steps = apply_hansen_filters(raw)
    for s in steps:
        print(f"  {s['step']:<28} removed {s['removed']:>4}  remaining {s['remaining']:>4}"
              f"   [{s['rule']}]")

    out = hansen_transforms(filtered)

    # The anchor, checked before anything is written.
    if len(out) != HANSEN_N:
        raise ValueError(
            f"Rebuilt sample has {len(out)} rows, not Hansen's published {HANSEN_N}. "
            f"The transcription of growth.R above is wrong somewhere. Do NOT adjust the "
            f"filters until this passes and then call the result validated -- find the "
            f"discrepancy against hansen/growth.R first. Per-step counts: "
            f"{[(s['step'], s['remaining']) for s in steps]}")
    if not np.isfinite(out[["diff", "gdp60", "iony", "pgro", "sch", "q",
                            "lit"]].to_numpy(float)).all():
        raise ValueError("Non-finite value in a model column after the transforms.")
    print(f"\nRebuilt sample: {len(out)} rows -- matches Hansen's published n = {HANSEN_N}.")

    audit = {
        "raw_rows": int(n_raw),
        "filter_steps": steps,
        "final_rows": int(len(out)),
        "hansen_published_n": HANSEN_N,
        "matches_published_n": bool(len(out) == HANSEN_N),
    }
    return out, audit


def main() -> None:
    """Build the reference sample and write it with its manifest."""
    core_io.utf8_console()      # UTF-8 console, whatever the caller set
    out_dir = os.path.join(BASE_DIR, OUT_DIR)
    os.makedirs(out_dir, exist_ok=True)
    frame, audit = build(BASE_DIR)

    csv_path = os.path.join(out_dir, OUT_CSV)
    frame.to_csv(csv_path, index=False, lineterminator="\n")
    print(f"Saved {OUT_CSV} ({len(frame)} rows) to {os.path.relpath(csv_path, BASE_DIR)}")

    raw_abs = os.path.join(BASE_DIR, RAW_PATH)
    manifest = {
        "analysis": "Durlauf-Johnson reference dataset for the Hansen (2000) Section 5 replication",
        "script": "sq2_build_durlauf_johnson.py",
        "source": {
            "path": RAW_PATH.replace(os.sep, "/"),
            "sha256": core_io.sha256_file(raw_abs),
            "preparation_transcribed_from": "hansen/growth.R L25-51; column meanings "
                                            "hansen/dj_readme.R",
        },
        "audit": audit,
        "git": core_io.git_state(BASE_DIR),
        "environment": core_io.environment_info(),
        "outputs": [core_io.project_relative(csv_path, BASE_DIR)],
        # The note is derived from the environment the manifest reports, so
        # the note and the environment block cannot disagree about who ran it.
        "note": (f"Produced under python {core_io.environment_info()['python_version']}; "
                 f"citability is governed by docs/decisions_sq1.md D9 — an artefact is "
                 f"provisional unless it was produced in the author's own environment, "
                 f"and the environment block in this manifest is what decides that. "
                 f"The 96-row count is an external anchor (Hansen's published n), not "
                 f"a tuned parameter."),
    }
    man_path = os.path.join(out_dir, OUT_MANIFEST)
    with open(man_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(manifest, fh, indent=2)
    print(f"Saved {OUT_MANIFEST} to {os.path.relpath(man_path, BASE_DIR)}")


if __name__ == "__main__":
    main()
