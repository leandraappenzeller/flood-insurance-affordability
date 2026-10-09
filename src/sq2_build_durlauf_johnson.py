"""sq2_build_durlauf_johnson.py - rebuild Hansen's Section-5 reference dataset

PURPOSE   Reads hansen/dur_john.dat (the Durlauf-Johnson file distributed with
          Hansen's own replication code) and writes the 96-country sample and
          the transformed variables Hansen (2000) Section 5 uses.
INPUTS    hansen/dur_john.dat (column meanings from hansen/dj_readme.R)
OUTPUTS   data/reference/dur_john_python.csv           96 rows, named columns
            -> sq2_validate_hansen.py
          data/reference/dur_john_python.manifest.json input SHA-256, git
            state, environment, and the row count after EVERY individual filter
            step - so a future reader can see where rows went
RUN       python src/sq2_build_durlauf_johnson.py
CONTENTS  load_raw, apply_hansen_filters, hansen_transforms, build, main
CONTRACT  NO PIPELINE DIGIT in the filename, deliberately: it reads hansen/ and
          writes data/reference/, touching no analysis stage, and a digit
          prefix would force an importlib shim on every consumer. The
          preparation and the external anchor follow.
REGISTER  Hansen (2000) Section 5; hansen/growth.R

THE PREPARATION IS NOT INVENTED HERE. Every filter, every column index and every
transform below is transcribed from Hansen's own `hansen/growth.R`, which is the
script that produced the published Section-5 results, with the column meanings
from `hansen/dj_readme.R`. Where this file states a rule it also names the line
of `growth.R` it came from, so the transcription is auditable rather than
asserted.

    growth.R L25-40   five filters, in this order:
                        col 5  (GDP60)  != -999
                        col 6  (GDP85)  != -999
                        col 10 (SCHOOL) != -999
                        col 11 (LIT60)  != -999
                        col 2  (NONOIL) == 1
    growth.R L44-51   transforms:
                        diff  = log(GDP85) - log(GDP60)      <- the dependent variable
                        q     = GDP60                        <- threshold variable, LEVEL
                        gdp60 = log(GDP60)
                        iony  = log(IONY / 100)
                        pgro  = log(POPGRO / 100 + 0.05)     <- log(n + g + delta), g+delta = 0.05
                        sch   = log(SCHOOL / 100)
                        lit   = LIT60                        <- threshold variable, LEVEL

    Note that the dependent variable is the LOG DIFFERENCE of GDP85 and GDP60,
    NOT column 7 (GDPGRO). Hansen does not read column 7 at all.

THE EXTERNAL ANCHOR, and the reason this file can be trusted. The output must
have EXACTLY 96 rows — Hansen's published n. That count is not a parameter of
this script and is not adjustable: if the transcription above is wrong the count
will not be 96, and the script raises rather than writing a file. Nothing here
may be tuned until the count comes out right and then called validated.

The downstream published counts (18 / 78 at gamma-hat = 863; 40 and 19 inside the
confidence intervals) are ESTIMATION results, not build-time checks. They belong
to the replication runner's comparison blocks, where they bind exactly. Checking
them here would make the build circular.
"""

from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import core_io  # noqa: E402

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_PATH = os.path.join("hansen", "dur_john.dat")
OUT_DIR = os.path.join("data", "reference")
OUT_CSV = core_io.DUR_JOHN_CSV_FILENAME
OUT_MANIFEST = core_io.DUR_JOHN_MANIFEST_FILENAME

# Column names in dur_john.dat order (hansen/dj_readme.R). 1-indexed there,
# 0-indexed here; the comments carry the R index so the mapping is checkable.
RAW_COLUMNS: list[str] = [
    "NUMBER",   # 1  country number in the Summers-Heston dataset
    "NONOIL",   # 2  1 for non-oil-producing countries
    "INTER",    # 3  1 for countries with better quality data
    "OECD",     # 4  1 for OECD countries
    "GDP60",    # 5  per-capita GDP in 1960
    "GDP85",    # 6  per-capita GDP in 1985
    "GDPGRO",   # 7  average growth rate 1960-1985  (NOT used by Hansen's model)
    "POPGRO",   # 8  average growth rate of working-age population 1960-1985
    "IONY",     # 9  average investment/GDP 1960-1985
    "SCHOOL",   # 10 average secondary-school enrolment share 1960-1985
    "LIT60",    # 11 adult literacy fraction, 1960
]
MISSING_CODE = -999.0

# growth.R L44: g + delta, Hansen's (and Mankiw-Romer-Weil's) fixed 0.05.
G_PLUS_DELTA: float = 0.05

# The published sample size. An anchor, not a setting.
HANSEN_N: int = 96


def load_raw(base_dir: str) -> pd.DataFrame:
    """The raw file as a named frame. Whitespace-delimited, no header.

    *base_dir* is the repository root. Raises FileNotFoundError when the file
    is missing, ValueError on a column count other than RAW_COLUMNS'."""
    path = os.path.join(base_dir, RAW_PATH)
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Missing {RAW_PATH}. It is tracked in this repository; restore it from git "
            f"rather than re-downloading, so the SHA-256 in the manifest stays meaningful.")
    raw = pd.read_csv(path, sep=r"\s+", header=None, names=RAW_COLUMNS)
    if raw.shape[1] != len(RAW_COLUMNS):
        raise ValueError(f"{RAW_PATH}: expected {len(RAW_COLUMNS)} columns, got {raw.shape[1]}")
    return raw


def apply_hansen_filters(raw: pd.DataFrame) -> tuple[pd.DataFrame, list[dict[str, object]]]:
    """
    growth.R L25-40's five filters, in HIS order, each logged separately.

    The order is preserved even though these filters commute, because the
    per-step counts are the audit trail: a reader comparing against growth.R
    should be able to follow it line by line.

    *raw* is load_raw's frame. Returns (the filtered frame, one audit record
    per step).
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
    """
    growth.R L44-51's transforms, same names as his `dat` columns.

    `diff` is the LOG DIFFERENCE log(GDP85) - log(GDP60), which is what Hansen
    regresses; column 7 (GDPGRO) is never read by his script and is carried here
    only so the output stays a faithful superset of the raw file.
    """
    out = pd.DataFrame(index=df.index)
    out["country_number"] = df["NUMBER"].astype(int)
    # --- Hansen's dat, column by column -------------------------------------
    out["diff"] = np.log(df["GDP85"].to_numpy(float)) - np.log(df["GDP60"].to_numpy(float))
    out["gdp60"] = np.log(df["GDP60"].to_numpy(float))
    out["iony"] = np.log(df["IONY"].to_numpy(float) / 100.0)
    out["pgro"] = np.log(df["POPGRO"].to_numpy(float) / 100.0 + G_PLUS_DELTA)
    out["sch"] = np.log(df["SCHOOL"].to_numpy(float) / 100.0)
    out["q"] = df["GDP60"].to_numpy(float)          # threshold variable 1, LEVEL
    out["lit"] = df["LIT60"].to_numpy(float)        # threshold variable 2, LEVEL
    # --- carried through, unused by the model -------------------------------
    for col in ("NONOIL", "INTER", "OECD", "GDP60", "GDP85", "GDPGRO", "POPGRO", "IONY",
                "SCHOOL", "LIT60"):
        out[col] = df[col].to_numpy(float)
    return out


def build(base_dir: str) -> tuple[pd.DataFrame, dict[str, object]]:
    """Raw file -> the 96-row analysis frame, with the per-step audit trail.

    *base_dir* is the repository root. Raises ValueError when the sample is not
    Hansen's 96 rows or a model column is not finite. Returns (frame, audit)."""
    raw = load_raw(base_dir)
    n_raw = len(raw)
    print(f"Read {RAW_PATH}: {n_raw} rows x {raw.shape[1]} columns")

    filtered, steps = apply_hansen_filters(raw)
    for s in steps:
        print(f"  {s['step']:<28} removed {s['removed']:>4}  remaining {s['remaining']:>4}"
              f"   [{s['rule']}]")

    out = hansen_transforms(filtered)

    # THE ANCHOR. Not adjustable, and checked before anything is written.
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
    """Entry point: build the Durlauf-Johnson reference sample and write it to
    data/reference/ with its manifest (the raw file's sha256, the audit trail,
    git state and environment). Returns nothing."""
    core_io.utf8_console()      # F-48: UTF-8 console, whatever the caller set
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
        # WAS A STATIC STRING asserting "Agent-produced". That is a claim about
        # WHO ran the script, hardcoded into the output of the run — so it kept
        # saying "agent" after the author ran it herself, which is exactly
        # backwards for a provenance record. It is now derived from the
        # environment the manifest already reports, so the note and the
        # environment block can never disagree.
        "note": (f"Produced under python {core_io.environment_info()['python_version']}; "
                 f"citability is governed by docs/decisions_sq1.md D9 — an artefact is "
                 f"provisional unless it was produced in the author's own environment, "
                 f"and the environment block in this manifest is what decides that. "
                 f"The 96-row count is an EXTERNAL anchor (Hansen's published n), not "
                 f"a tuned parameter."),
    }
    man_path = os.path.join(out_dir, OUT_MANIFEST)
    with open(man_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(manifest, fh, indent=2)
    print(f"Saved {OUT_MANIFEST} to {os.path.relpath(man_path, BASE_DIR)}")


if __name__ == "__main__":
    main()
