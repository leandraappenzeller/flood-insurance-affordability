"""create_test_sample.py - builds the NFIP/ACS fixture parquets

COVERS    -
PINS      -
FIXTURES  writes tests/fixtures/nfip_test_sample.parquet and
          acs_{TABLE}_{YEAR}_test_sample.parquet
DATA      reads data/raw (author-run script, not collected)
REGISTER  -

Run once before the test suite:
    python tests/create_test_sample.py

OUTPUT: tests/fixtures/nfip_test_sample.parquet
        tests/fixtures/acs_{TABLE}_{YEAR}_test_sample.parquet

Design rationale
----------------
Stratified random sample of nfip_sfh_analysis.parquet. Preserves real-world
data structure while reducing to a size suitable for iterative development.
FL and AZ tracts are oversampled to ensure both case states are present.
RANDOM_SEED = 42 guarantees reproducibility across machines.
"""

from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from config import PROCESSED_DATA_DIR, RAW_DATA_DIR

# =============================================================
# CONFIGURATION
# =============================================================
RANDOM_SEED: int = 42
N_TRACTS:    int = 50
N_FL_MIN:    int = 10
N_AZ_MIN:    int = 5
ACS_TABLES       = ["B19013", "B19001", "B25003", "B17001", "B25091"]
YEARS            = [2023, 2024]
FIXTURE_DIR      = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")


def sample_nfip(base_dir: str) -> tuple[pd.DataFrame, set[str]]:
    """
    Load nfip_sfh_analysis.parquet, sample N_TRACTS tracts with FL/AZ
    oversampling, and return the filtered DataFrame plus sampled FIPS codes.
    """
    nfip_path = os.path.join(base_dir, PROCESSED_DATA_DIR, "nfip_sfh_analysis.parquet")
    print(f"Loading NFIP analysis dataset from: {nfip_path}")
    df = pd.read_parquet(nfip_path)
    print(f"  Full dataset: {len(df):,} records, {df['censusTract'].nunique():,} tracts")

    rng = np.random.default_rng(RANDOM_SEED)

    all_tracts:   list[str] = df["censusTract"].dropna().unique().tolist()
    fl_tracts:    list[str] = df[df["propertyState"]
                                 == "FL"]["censusTract"].dropna().unique().tolist()
    az_tracts:    list[str] = df[df["propertyState"]
                                 == "AZ"]["censusTract"].dropna().unique().tolist()
    other_tracts: list[str] = list(set(all_tracts) - set(fl_tracts) - set(az_tracts))

    sampled_fl:    list[str] = rng.choice(fl_tracts,    size=min(N_FL_MIN, len(fl_tracts)),
                                          replace=False).tolist()
    sampled_az:    list[str] = rng.choice(az_tracts,    size=min(N_AZ_MIN, len(az_tracts)),
                                          replace=False).tolist()
    n_remaining:   int       = N_TRACTS - len(sampled_fl) - len(sampled_az)
    sampled_other: list[str] = rng.choice(other_tracts, size=min(n_remaining, len(other_tracts)),
                                          replace=False).tolist()

    sampled_tracts: set[str] = set(sampled_fl) | set(sampled_az) | set(sampled_other)
    df_sample = df[df["censusTract"].isin(sampled_tracts)].copy()

    print(f"  Sampled {len(sampled_tracts)} tracts -> {len(df_sample):,} records")
    print(f"    FL: {len(sampled_fl)}, AZ: {len(sampled_az)}, Other: {len(sampled_other)}")
    return df_sample, sampled_tracts


def sample_acs(base_dir: str, sampled_tracts: set[str]) -> None:
    """Filter each ACS parquet to the sampled tract FIPS codes and save."""
    raw_dir = os.path.join(base_dir, RAW_DATA_DIR)
    for table in ACS_TABLES:
        for year in YEARS:
            src = os.path.join(raw_dir, f"acs_{table}_{year}.parquet")
            if not os.path.exists(src):
                print(f"  WARNING: {src} not found — skipping.")
                continue
            df = pd.read_parquet(src)
            df_sample = df[df["fips11"].isin(sampled_tracts)].copy()
            dst = os.path.join(FIXTURE_DIR, f"acs_{table}_{year}_test_sample.parquet")
            df_sample.to_parquet(dst, index=False)
            print(f"  ACS {table} {year}: {len(df_sample):,} tracts saved")


def main() -> None:
    """Sample the NFIP and ACS fixtures and write them with their manifest."""
    os.makedirs(FIXTURE_DIR, exist_ok=True)
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    df_nfip, sampled_tracts = sample_nfip(base_dir)
    nfip_dst = os.path.join(FIXTURE_DIR, "nfip_test_sample.parquet")
    df_nfip.to_parquet(nfip_dst, index=False)
    print(f"\nNFIP test sample saved: {nfip_dst}")
    print(f"  Size: {os.path.getsize(nfip_dst) / 1e6:.1f} MB")

    print("\nSampling ACS fixtures...")
    sample_acs(base_dir, sampled_tracts)

    # Manifest — documents exactly which tracts were sampled
    manifest_path = os.path.join(FIXTURE_DIR, "sample_manifest.txt")
    with open(manifest_path, "w") as f:
        f.write(f"RANDOM_SEED={RANDOM_SEED}\n")
        f.write(f"N_TRACTS={len(sampled_tracts)}\n")
        f.write(f"NFIP_RECORDS={len(df_nfip)}\n")
        f.write("SAMPLED_TRACTS=\n")
        for t in sorted(sampled_tracts):
            f.write(f"  {t}\n")
    print(f"\nManifest saved: {manifest_path}")
    print("\nDone. Commit tests/fixtures/ to your repository.")


if __name__ == "__main__":
    main()
