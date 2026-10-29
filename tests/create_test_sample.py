"""Build the NFIP and ACS fixture parquets from a sample of real tracts.

The script draws a stratified random sample of tracts from
nfip_sfh_analysis.parquet, so the fixtures keep the structure of the real
data at a size suited to fast tests. It oversamples FL tracts, which
test_fiar's test_fl_tracts_present needs, and AZ tracts, which no test
reads. It writes tests/fixtures/nfip_test_sample.parquet, one
acs_{TABLE}_{YEAR}_test_sample.parquet per ACS table and year, and a
manifest of the sampled tracts.

Notes
-----
Run::

    python tests/create_test_sample.py

Run once before the test suite. The author runs it; pytest does not
collect it. It reads data/processed and data/raw, and RANDOM_SEED makes
the sample reproducible across machines.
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
    """Sample tracts from the NFIP analysis file with FL and AZ oversampled.

    The function draws N_FL_MIN FL tracts, N_AZ_MIN AZ tracts and fills up
    to N_TRACTS with tracts from the other states, each draw without
    replacement and capped at the number of tracts available.

    Parameters
    ----------
    base_dir : str
        Repository root; the NFIP file is read from PROCESSED_DATA_DIR
        below it.

    Returns
    -------
    df_sample : pandas.DataFrame
        The NFIP records of the sampled tracts.
    sampled_tracts : set of str
        The sampled censusTract codes.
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
    # Sorted: the order of a set of str follows PYTHONHASHSEED, and rng.choice
    # draws by position, so an unsorted list would defeat RANDOM_SEED.
    other_tracts: list[str] = sorted(set(all_tracts) - set(fl_tracts) - set(az_tracts))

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
    """Filter each ACS parquet to the sampled tracts and save it.

    A missing ACS file is reported and skipped.

    Parameters
    ----------
    base_dir : str
        Repository root; the ACS files are read from RAW_DATA_DIR below it.
    sampled_tracts : set of str
        Tract codes to keep, matched against fips11.
    """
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

    # The manifest records exactly which tracts were sampled.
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
