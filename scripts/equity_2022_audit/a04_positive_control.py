"""
A04 — THE POSITIVE-CONTROL GATE.

Shadow run A is the SAME code as production with the SAME YEARS = [2023, 2024].
If it does not reproduce the frozen artefacts, nothing shadow run B produces
about 2022 can be attributed to the data rather than to the harness, and the
2022 audit is blocked.

Every comparison is on VALUES, never on a file digest — see a03_compare.py for
why. Run repeatedly as shadow stages complete; each run rewrites
03_positive_control_2023_2024.csv from whatever exists.
"""
from __future__ import annotations

import os
import sys

import duckdb
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit_lib as A
import a03_compare as C

SHADOW_A = r"C:\Users\LeandraAppenzeller\AppData\Local\Temp\eq22\A"

# (label, project-relative path, key column)
TARGETS: list[tuple[str, str, str]] = [
    ("stage 00 — nfip_sfh_primary",
     "data/processed/nfip_sfh_primary.parquet", "id"),
    ("stage 03 — nfip_sfh_analysis",
     "data/processed/nfip_sfh_analysis.parquet", "id"),
    ("stage 06 — acs_analysis_2023",
     "data/processed/acs_analysis_2023.parquet", "fips11"),
    ("stage 06 — acs_analysis_2024",
     "data/processed/acs_analysis_2024.parquet", "fips11"),
    ("stage 04b — acs_race_2023",
     "data/processed/acs_race_2023.parquet", "fips11"),
    ("stage 04b — acs_race_2024",
     "data/processed/acs_race_2024.parquet", "fips11"),
    ("stage 07 — fiar_tract_B19013_2023",
     "data/processed/fiar_tract_B19013_2023.parquet", "fips11"),
    ("stage 07 — fiar_tract_B19013_2024",
     "data/processed/fiar_tract_B19013_2024.parquet", "fips11"),
    ("stage 07 — matched_tract_B19013_2023",
     "data/processed/matched_tract_B19013_2023.parquet", "fips11"),
    ("stage 07 — matched_tract_B19013_2024",
     "data/processed/matched_tract_B19013_2024.parquet", "fips11"),
    ("stage 10 — dyn_panel_tract",
     "data/processed/dyn_panel_tract.parquet", "fips11_2020"),
]


def main() -> None:
    A.ensure_dirs()
    con = duckdb.connect()
    con.execute("SET memory_limit='6GB'")
    con.execute("SET threads=4")

    frames: list[pd.DataFrame] = []
    for label, rel, key in TARGETS:
        prod = os.path.join(A.REPO_ROOT, *rel.split("/"))
        shad = os.path.join(SHADOW_A, *rel.split("/"))
        if not os.path.exists(shad):
            frames.append(pd.DataFrame([{
                "comparison": label, "check": "shadow artefact present",
                "expected_production": "present", "observed_shadow": "not yet produced",
                "verdict": "NOT RUN",
                "note": "the shadow stage that writes it has not been run yet"}]))
            continue
        print(f"\n{label}")
        frames.append(C.compare_parquet(prod, shad, key, label, con=con))

    out = pd.concat(frames, ignore_index=True)
    A.write_table(out, "03_positive_control_2023_2024.csv")

    tally = out["verdict"].value_counts().to_dict()
    print("\n  verdicts:", tally)
    ran = out[out["verdict"] != "NOT RUN"]
    if len(ran) and (ran["verdict"] == "FAIL").any():
        print("\n  >>> POSITIVE CONTROL FAILED so far — see the FAIL rows.")
    con.close()


if __name__ == "__main__":
    main()
