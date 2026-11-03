"""Compare tract FIAR on the B19013 and B25119_owner income bases.

The SQ1 diagnostic reports the FIAR distribution built on the all-household
median income (B19013) beside the one built on the owner-occupied median
(B25119_owner): how far apart the two are, on which tracts, and how much of
the gap remains once tracts with a rescued income are removed. It states no
hypothesis verdict and is no robustness check of H1, which
09_SQ1_national.py decides. It writes a comparison table and an
excluded-tract table to the SQ1 diagnostics directory.

Notes
-----
Run::

    python src/analysis/09e_income_basis_comparison.py [--report-mode summary|full]
        [--allow-dirty] [--force]

Run after 07 and after 09 for both bases. The stage runs in the primary
pass only (core_io.PRIMARY_ONLY_STAGES). It refuses a dirty working tree
unless --allow-dirty, and a stale producer input or two 09 manifests that
disagree on a shared input unless --force; the manifest records either
override.

The stage never states an H1 verdict or that either basis is the correct
one, and never recomputes a FIAR ratio, rebuilds a sample or reads a raw
NFIP or ACS file. It asserts before the run ends that it wrote nothing
outside the diagnostics directory except its manifest and log. The
vintage-rescue asymmetry between the bases is kept on purpose
(docs/decisions_sq1.md, D3). Tests monkeypatch assert_shared_inputs_agree,
load_basis_year and compare_one, and tests/test_sq1_core.py pins the
NOTE_* strings.

Inputs:

data/processed/fiar_tract_B19013_<year>.parquet
    From 09.
data/processed/fiar_tract_B25119_owner_<year>.parquet
    From 09.
output/tables/sq1/owner_income_B25119/primary/sq1_primary_manifest.json
    From 09.
output/tables/sq1/primary/sq1_primary_manifest.json
    From 09.

07's manifest is read too, for the producer-input check.

Outputs:

output/tables/sq1/diagnostics/09e_income_basis_comparison.csv
output/tables/sq1/diagnostics/09e_income_basis_excluded_tracts.csv
output/tables/sq1/diagnostics/sq1_income_basis_manifest.json

The comparison has one row per year and row_kind; the excluded-tract table
gives, per basis, what the both_unrescued row leaves out. The log is
output/logs/sq1_income_basis_comparison.log.
"""

# =============================================================
# 1  IMPORTS AND RUN CONTEXT
# =============================================================
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

# The repository root holds config.py; src/lib holds the shared modules and
# the other src/ folders hold the stages that load each other.
REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO_ROOT)] + [str(REPO_ROOT / "src" / folder) for folder in
                                   ("lib", "preprocessing", "analysis", "figures",
                                    "validation")]

import argparse
import json
import os
import sys
import time


import numpy as np
import pandas as pd

import core_io
from config import (
    EXCLUDE_CANCELLED_AT_SNAPSHOT,
    IN_FORCE_MODE,
    IN_FORCE_SNAPSHOT_MONTH_DAY,
    PROCESSED_DATA_DIR,
)

# YEARS and RUN_ROOT come from the run context. 09e is primary-only, so
# whenever it runs they equal config.YEARS and the repository root.
YEARS = list(core_io.run_context().years)
RUN_ROOT: str = core_io.run_root()
import core_stats
import labels as GL  # noqa: E402
import sq1_core as core

# 07 guards its module-level code, so loading it runs no analysis, prints
# nothing and writes nothing.
_MATCH = core_io.load_sibling("07_acs_nfip_match.py", "_acsnfip_match")

# =============================================================
# 2  CONSTANTS
# =============================================================
ANALYSIS_NAME: str = ("SQ1 diagnostic — income-basis comparison "
                      "(all-household vs owner-occupied denominator)")

# REFERENCE is the denominator of the analysis every downstream script reads;
# ALTERNATIVE is inspected against it.
REFERENCE_BASIS: str = "B19013"
ALTERNATIVE_BASIS: str = "B25119_owner"

# Inference settings identical to 09's, so an interval here and one there are
# the same construction.
N_BOOT: int = 2_000
RANDOM_SEED: int = 42
BOOTSTRAP_UNIT: str = "county (complete 5-digit FIPS blocks)"
MIN_VALID_DRAW_SHARE: float = 0.99
CI_LEVEL: float = 95.0

# FIAR_median only: the primary benchmark comparison uses it, and reporting
# both definitions would invite reading this diagnostic as a distributional
# result in its own right.
FIAR_DEF: str = core.FIAR_DEF_CBO

ROW_ALL: str = "all_common_tracts"
ROW_UNRESCUED: str = "both_unrescued"

# The labels written when the confound is zero by construction: no tract of
# the common set was rescued on either side, so both rows are the same sample,
# nothing was estimated and the value is NaN, not 0.0. The alternative basis's
# rescue_from_brackets flag in 07_acs_nfip_match.INCOME_DEFINITIONS makes this
# the standing case for the current basis pair.
NOTE_CONFOUND_ZERO_BY_CONSTRUCTION: str = (
    "zero by construction, not estimated: the alternative basis has no vintage "
    "rescue (rescue_from_brackets = False), so no rescued tract survives the inner "
    "join and both rows are the same sample - see "
    "09e_income_basis_excluded_tracts.csv, n_tracts_vintage_rescued_in_common_set")
NOTE_SAME_SAMPLE_AS_ALL_ROW: str = (
    "identical to the all_common_tracts row under this basis pair: no rescued tract "
    "is in the common set, so there is no unconfounded subsample to isolate")

# Outputs go to the reference basis's diagnostics directory: the comparison
# belongs with the analysis it informs, not with either basis's own results.
PATHS: core.BasisPaths = core.basis_paths(REFERENCE_BASIS)
OUT_COMPARISON = "09e_income_basis_comparison.csv"
OUT_EXCLUDED   = "09e_income_basis_excluded_tracts.csv"
OUT_MANIFEST   = os.path.join(PATHS.diagnostics_dir, "sq1_income_basis_manifest.json")
LOG_PATH       = os.path.join("output", "logs", "sq1_income_basis_comparison.log")

# The producers of the joined tract files, for the producer-input check: one 09
# run per basis, each with its own primary manifest, and 07, which both runs
# read.
PRIMARY_STAGE_SCRIPT: str = "09_SQ1_national.py"
MATCH_STAGE_SCRIPT: str = "07_acs_nfip_match.py"
MATCH_STAGE_MANIFEST_PATH: str = _MATCH.OUT_MANIFEST

REPORT_MODES = ("summary", "full")

# Set from --allow-dirty and --force before main() runs. The manifest records
# what --force overrode under stale_inputs_overridden.
ALLOW_DIRTY: bool = False
FORCE: bool = False


# The console tee, under the name __main__ uses.
_Tee = core_io.Tee


# =============================================================
# 3  COMPUTATION  (no printing, no file writing)
# =============================================================
# The two bases differ in two things:
#
#   1. The denominator: all-household vs owner-occupied median income, medians
#      over different populations, so the two ratios are not two estimates of
#      one quantity.
#   2. The vintage-rescue estimator. Retired 2010 tract codes get their income
#      from their 2020 successors. For B19013 the rescue interpolates the
#      combined B19001 bracket distribution, which estimates the all-household
#      median and nothing else. The owner bracket table B25118 is not used
#      for a rescue, so B25119_owner gets none
#      (07_acs_nfip_match.VINTAGE_RESCUE_BASES): a median is not linear, so
#      an average of successor medians reconstructs nothing.
#
# The comparison is therefore reported twice: row_kind "all_common_tracts"
# covers every tract in both files, and "both_unrescued" only tracts whose
# income was read directly from ACS in both, so its difference isolates the
# denominator. Under the current basis pair no rescued tract survives the inner
# join, so both rows are the same sample and the confound is zero by
# construction.
#
# Two reading traps, also stated in the output:
#   1. The median of the per-tract income ratio f = income_B25119_owner /
#      income_B19013 is not the factor by which the FIAR median shifts. The
#      median of a ratio is not the ratio of medians, so the two are separate
#      columns (`median_income_ratio_f`, `fiar_median_ratio`). They generally
#      disagree, and that is a property of the distribution, not an error.
#   2. all_common_tracts minus both_unrescued is the magnitude of the rescue
#      confound, not a second denominator effect; adding the two double-counts.
#
# Inference uses 09's county-block bootstrap with the same N_BOOT and seed.
# Both medians and their difference come from one shared resample per row, so
# the interval on the difference is a paired interval, not a comparison of two
# independent intervals.

def load_basis_year(proc_dir: str, basis: str, year: int) -> pd.DataFrame:
    """Load and validate one basis's tract file for one year.

    Parameters
    ----------
    proc_dir : str
        The run's data/processed directory.
    basis : str
        Income basis, e.g. B19013 or B25119_owner.
    year : int
        Analysis year.

    Returns
    -------
    pandas.DataFrame
        The tract frame as read, with fips11 as an 11-character string.

    Raises
    ------
    FileNotFoundError
        If the tract file does not exist.

    Notes
    -----
    The frame is checked against the basis it claims to be; no FIAR ratio
    is recomputed.
    """
    path = os.path.join(
        proc_dir, core.FIAR_TRACT_FILENAME_TMPL.format(basis=basis, year=year))
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Missing {path}. Run `python src/analysis/09_SQ1_national.py "
            f"--income-basis {basis}` before this comparison.")
    df = pd.read_parquet(path)
    label = f"fiar_tract_{basis}_{year}"
    core.validate_fiar_frame(df, label)
    core.assert_frame_basis(df, core.basis_spec(basis, _MATCH.INCOME_DEFINITIONS), label)
    df["fips11"] = df["fips11"].astype(str).str.zfill(11)
    return df


def stage_inputs(proc_dir: str, base_dir: str) -> list[core_io.StageInput]:
    """Return every file the comparison reads, with its producing script.

    Parameters
    ----------
    proc_dir : str
        The run's data/processed directory.
    base_dir : str
        Repository root.

    Returns
    -------
    list of core_io.StageInput
        The tract file of each basis and year, then 09's primary manifest of
        each basis, in the order main() hashes them into the manifest.
    """
    bases = (REFERENCE_BASIS, ALTERNATIVE_BASIS)
    return [
        core_io.StageInput(
            path=os.path.join(proc_dir, core.FIAR_TRACT_FILENAME_TMPL.format(basis=b, year=y)),
            produced_by=f"{PRIMARY_STAGE_SCRIPT} --income-basis {b}")
        for b in bases for y in YEARS
    ] + [
        core_io.StageInput(
            path=os.path.join(base_dir, core.basis_paths(b).primary_manifest),
            produced_by=f"{PRIMARY_STAGE_SCRIPT} --income-basis {b}")
        for b in bases
    ]


def producer_manifests(root: str) -> list[tuple[str, str]]:
    """Return the manifests the producer-input check reads.

    Parameters
    ----------
    root : str
        Repository root the manifest paths are joined to.

    Returns
    -------
    list of tuple of str
        (manifest path, script that writes it): 09's primary manifest of
        each basis, then 07's.
    """
    return [
        (os.path.join(root, core.basis_paths(b).primary_manifest),
         f"{PRIMARY_STAGE_SCRIPT} --income-basis {b}")
        for b in (REFERENCE_BASIS, ALTERNATIVE_BASIS)
    ] + [(os.path.join(root, MATCH_STAGE_MANIFEST_PATH), MATCH_STAGE_SCRIPT)]


def assert_shared_inputs_agree(
    manifest_paths: list[str], base_dir: str, force: bool, script_label: str,
) -> list[dict[str, object]]:
    """Refuse when the two bases' 09 manifests disagree on a shared input.

    Parameters
    ----------
    manifest_paths : list of str
        The primary manifests of the two 09 runs.
    base_dir : str
        Repository root, for project-relative labels.
    force : bool
        Return the disagreements instead of raising.
    script_label : str
        Label used in error messages.

    Returns
    -------
    list of dict
        One record per shared input whose recorded digests differ.

    Raises
    ------
    RuntimeError
        If the manifests record no input in common, or if they disagree
        and `force` is False.

    Notes
    -----
    Both 09 runs read the same NFIP analysis extract and CPI-U table; the
    matched tract files, counts and unmatched-tract logs are per basis.
    Each manifest's own producer-input check shows its inputs are current;
    only this check shows the two tract-file pairs come from one extract,
    which makes them comparable.
    """
    labels = {path: core_io.project_relative(path, base_dir) for path in manifest_paths}
    recorded: dict[str, dict[str, str]] = {}
    for path in manifest_paths:
        with open(path, encoding="utf-8") as fh:
            manifest = json.load(fh)
        recorded[path] = dict(core_io.recorded_input_hashes(
            manifest, labels[path], PRIMARY_STAGE_SCRIPT))
    shared = set.intersection(*(set(pairs) for pairs in recorded.values()))
    if not shared:
        raise RuntimeError(
            f"[{script_label}] the primary manifests {sorted(labels.values())} record no "
            "input in common; the two bases cannot be shown to come from one extract.")

    records: list[dict[str, object]] = []
    for rel in sorted(shared):
        digests = {labels[path]: recorded[path][rel] for path in manifest_paths}
        if len(set(digests.values())) > 1:
            records.append({
                "input": rel,
                "status": "disagree",
                "recorded_sha256": digests,
                "producer_script": PRIMARY_STAGE_SCRIPT,
            })
    if records and not force:
        lines = [
            f"    {r['input']}: " + ", ".join(
                f"{label} {digest[:12]}" for label, digest in r["recorded_sha256"].items())
            for r in records]
        raise RuntimeError(
            f"[{script_label}] refusing to run: the two primary manifests disagree on "
            "shared input(s), so the two bases were not built on one extract:"
            + "".join(chr(10) + line for line in lines)
            + f"{chr(10)}    Re-run `python src/{PRIMARY_STAGE_SCRIPT}` for both bases on "
              "one extract, or pass --force to run anyway (the manifest will record what "
              "was overridden).")
    return records


def join_bases(df_ref: pd.DataFrame, df_alt: pd.DataFrame) -> pd.DataFrame:
    """Join the two bases' tract files on the tracts present in both.

    The join is inner, so every comparison runs on a common tract set and a
    difference is never a difference of sample. build_excluded_table
    reports how many tracts each basis loses to the join.

    Parameters
    ----------
    df_ref : pandas.DataFrame
        Tract file of the reference basis.
    df_alt : pandas.DataFrame
        Tract file of the alternative basis.

    Returns
    -------
    pandas.DataFrame
        One row per common tract with fips11, n_policies, income_ref,
        fiar_ref, rescued_ref, income_alt, fiar_alt, rescued_alt, the
        income ratio f = income_alt / income_ref and either_rescued.
    """
    cols = ["fips11", "n_policies", "median_hh_income", FIAR_DEF,
            "income_vintage_rescued"]
    ref = df_ref[cols].rename(columns={
        "median_hh_income": "income_ref", FIAR_DEF: "fiar_ref",
        "income_vintage_rescued": "rescued_ref"})
    alt = df_alt[cols].drop(columns=["n_policies"]).rename(columns={
        "median_hh_income": "income_alt", FIAR_DEF: "fiar_alt",
        "income_vintage_rescued": "rescued_alt"})
    joined = ref.merge(alt, on="fips11", how="inner")
    # f = alternative income / reference income, per tract.
    joined["f"] = joined["income_alt"] / joined["income_ref"]
    joined["either_rescued"] = joined["rescued_ref"] | joined["rescued_alt"]
    return joined


def _equal_weighted_median(values: np.ndarray) -> float:
    """Return the equally weighted median across tracts.

    It is the aggregate the benchmark comparison uses, computed with
    core_stats.weighted_quantiles.
    """
    return core_stats.weighted_quantiles(values, core.equal_weights(len(values)), [50])[0]


def _paired_medians(ref: np.ndarray, alt: np.ndarray, idx: np.ndarray) -> tuple[float, float,
                                                                                float]:
    """Return both medians and their difference on one index set.

    One bootstrap replicate serves all three values, so the interval on
    the difference reflects that both medians use the same drawn counties.
    """
    m_ref = _equal_weighted_median(ref[idx])
    m_alt = _equal_weighted_median(alt[idx])
    return (m_ref, m_alt, m_alt - m_ref)


def compare_one(
    joined: pd.DataFrame,
    year: int,
    row_kind: str,
    n_boot: int = N_BOOT,
    seed: int = RANDOM_SEED,
) -> dict[str, object]:
    """Build one comparison row for one year and sample.

    The row holds both bases' equally weighted median FIAR on the same
    tract set, their difference with a county-block interval, and the
    distribution of the per-tract income ratio f. It states no verdict and
    no preference between the bases.

    Parameters
    ----------
    joined : pandas.DataFrame
        Output of `join_bases`, possibly restricted to unrescued tracts.
    year : int
        Analysis year, written to the row.
    row_kind : str
        ROW_ALL or ROW_UNRESCUED, written to the row.
    n_boot : int, default N_BOOT
        Number of county-block bootstrap draws.
    seed : int, default RANDOM_SEED
        Bootstrap seed.

    Returns
    -------
    dict
        The comparison row, column name to value.

    Raises
    ------
    ValueError
        If fewer than MIN_VALID_DRAW_SHARE of the draws are finite.
    """
    ref = joined["fiar_ref"].to_numpy(dtype=float)
    alt = joined["fiar_alt"].to_numpy(dtype=float)
    f   = joined["f"].to_numpy(dtype=float)
    counties = core.county_codes(joined["fips11"])

    m_ref, m_alt, diff = _paired_medians(ref, alt, np.arange(len(joined)))

    boot = core.county_block_bootstrap(
        counties, lambda idx: _paired_medians(ref, alt, idx), n_boot, seed)
    n_valid = core.valid_draws(boot)
    if n_valid < MIN_VALID_DRAW_SHARE * n_boot:
        raise ValueError(
            f"[{row_kind} {year}] only {n_valid:,}/{n_boot:,} bootstrap draws were "
            f"finite (minimum {MIN_VALID_DRAW_SHARE:.0%}) — refusing to report an "
            "interval.")
    ci_ref  = core.percentile_ci(boot[:, 0], CI_LEVEL)
    ci_alt  = core.percentile_ci(boot[:, 1], CI_LEVEL)
    ci_diff = core.percentile_ci(boot[:, 2], CI_LEVEL)

    f_p25, f_p50, f_p75 = core_stats.weighted_quantiles(
        f, core.equal_weights(len(f)), [25, 50, 75])

    return {
        "year": year,
        "row_kind": row_kind,
        "sample": (
            "every tract present in both bases' tract files"
            if row_kind == ROW_ALL else
            "tracts whose income was read directly from ACS in both bases "
            "(income_vintage_rescued == False on both sides)"),
        "isolates": (
            "the denominator plus any vintage-rescue confound; rescue_confound_note "
            "says how large that confound is (zero by construction when no rescued "
            "tract is in the common set)"
            if row_kind == ROW_ALL else
            "the denominator: the rescue estimator did not run on any of these "
            "tracts, so it cannot contribute to the difference"),
        "reference_basis": REFERENCE_BASIS,
        "alternative_basis": ALTERNATIVE_BASIS,
        "fiar_definition": FIAR_DEF,
        "aggregation": "equally-weighted median across tracts",
        "n_tracts": int(len(joined)),
        "n_policies": int(joined["n_policies"].sum()),
        # --- the two medians and their difference ---
        "fiar_median_reference": m_ref,
        "fiar_median_reference_ci_low": ci_ref[0],
        "fiar_median_reference_ci_high": ci_ref[1],
        "fiar_median_alternative": m_alt,
        "fiar_median_alternative_ci_low": ci_alt[0],
        "fiar_median_alternative_ci_high": ci_alt[1],
        "difference": diff,
        "difference_percentage_points": 100.0 * diff,
        "difference_ci_low": ci_diff[0],
        "difference_ci_high": ci_diff[1],
        "difference_ci_low_pp": 100.0 * ci_diff[0],
        "difference_ci_high_pp": 100.0 * ci_diff[1],
        "relative_difference_percent": (
            100.0 * diff / m_ref if m_ref else float("nan")),
        # --- the ratio of the two FIAR medians (not the median of f) ---
        "fiar_median_ratio": (m_alt / m_ref if m_ref else float("nan")),
        # --- the per-tract income ratio f, a different quantity ---
        "median_income_ratio_f": f_p50,
        "income_ratio_f_p25": f_p25,
        "income_ratio_f_p75": f_p75,
        "income_ratio_f_iqr": f_p75 - f_p25,
        "spearman_f_vs_fiar_reference": core.spearman_rho(f, ref),
        "n_tracts_rescued_reference": int(joined["rescued_ref"].sum()),
        "n_tracts_rescued_alternative": int(joined["rescued_alt"].sum()),
        # --- inference provenance ---
        "ci_level": CI_LEVEL,
        "bootstrap_unit": BOOTSTRAP_UNIT,
        "bootstrap_draws": n_boot,
        "valid_draws": n_valid,
        "seed": seed,
        "shared_resample": (
            "both medians and their difference come from one resample, so the "
            "interval on the difference is a paired interval, not a comparison of "
            "two independent intervals"),
    }


def build_comparison_table(joined_by_year: dict[int, pd.DataFrame]) -> pd.DataFrame:
    """Build both comparison rows for every year with the rescue confound.

    Parameters
    ----------
    joined_by_year : dict
        Output of `join_bases`, keyed by year.

    Returns
    -------
    pandas.DataFrame
        One row per year and row_kind, with rescue_confound_pp,
        rescue_confound_note, interpretation_guard and verdict added.
    """
    rows: list[dict[str, object]] = []
    for year in sorted(joined_by_year):
        joined = joined_by_year[year]
        unrescued = joined[~joined["either_rescued"]]
        r_all = compare_one(joined, year, ROW_ALL)
        r_un  = compare_one(unrescued, year, ROW_UNRESCUED)

        # The rescue confound is the difference of the two rows' differences.
        # It has no interval: the rows use nested samples of one dataset, so an
        # interval would need a nested resample this diagnostic does not
        # perform. When no common tract was rescued on either side, the
        # confound is zero by construction and is labelled, not reported as a
        # measured 0.0.
        structurally_zero = not bool(joined["either_rescued"].any())
        confound = float(r_all["difference"]) - float(r_un["difference"])   # type: ignore[arg-type]
        for row, is_all in ((r_all, True), (r_un, False)):
            if structurally_zero:
                row["rescue_confound_pp"] = float("nan")
                row["rescue_confound_note"] = (
                    NOTE_CONFOUND_ZERO_BY_CONSTRUCTION if is_all else NOTE_SAME_SAMPLE_AS_ALL_ROW)
            else:
                row["rescue_confound_pp"] = 100.0 * confound if is_all else float("nan")
                row["rescue_confound_note"] = (
                    "all_common_tracts minus both_unrescued = the magnitude of the "
                    "vintage-rescue confound, i.e. how much of this row's difference "
                    "is the vintage-rescue estimator rather than the denominator. It "
                    "is not a second denominator effect and must not be added to one."
                    if is_all else
                    "not applicable: this row is the unconfounded comparison")
            row["interpretation_guard"] = (
                "median_income_ratio_f is the median of the per-tract ratio "
                "income_alternative/income_reference. fiar_median_ratio is the "
                f"ratio of the two {GL.label('FIAR', False)} medians. They are "
                "different quantities — "
                "the median of a ratio is not the ratio of medians — and neither "
                "may be substituted for the other.")
            row["verdict"] = (
                "none: this file states no hypothesis verdict and expresses no "
                "preference between the two denominators")
            rows.append(row)
    return pd.DataFrame(rows)


def build_excluded_table(
    joined_by_year: dict[int, pd.DataFrame],
    frames: dict[tuple[str, int], pd.DataFrame],
) -> pd.DataFrame:
    """Count, per basis and year, the tracts the clean comparison leaves out.

    The table gives how many tracts are absent from the common set and how
    many common tracts the both_unrescued row drops. The unrescued
    comparison is only as informative as the share of the sample it covers,
    which the comparison row alone does not show.

    Parameters
    ----------
    joined_by_year : dict
        Output of `join_bases`, keyed by year.
    frames : dict
        Each basis's tract file, keyed by (basis, year).

    Returns
    -------
    pandas.DataFrame
        One row per year and basis.
    """
    rows: list[dict[str, object]] = []
    for year in sorted(joined_by_year):
        joined = joined_by_year[year]
        n_common = int(len(joined))
        n_unrescued = int((~joined["either_rescued"]).sum())
        for basis, rescued_col in ((REFERENCE_BASIS, "rescued_ref"),
                                   (ALTERNATIVE_BASIS, "rescued_alt")):
            own = frames[(basis, year)]
            n_own = int(len(own))
            n_rescued_own = int(own["income_vintage_rescued"].sum())
            rows.append({
                "year": year,
                "basis": basis,
                "role": ("reference" if basis == REFERENCE_BASIS else "alternative"),
                "n_tracts_in_basis": n_own,
                "n_tracts_in_common_set": n_common,
                "n_tracts_absent_from_common_set": n_own - n_common,
                "share_absent_from_common_set": (
                    (n_own - n_common) / n_own if n_own else float("nan")),
                "n_tracts_vintage_rescued_in_basis": n_rescued_own,
                "share_vintage_rescued_in_basis": (
                    n_rescued_own / n_own if n_own else float("nan")),
                "n_tracts_vintage_rescued_in_common_set": int(joined[rescued_col].sum()),
                "n_tracts_in_unrescued_comparison": n_unrescued,
                "share_of_common_set_used_by_unrescued_comparison": (
                    n_unrescued / n_common if n_common else float("nan")),
                "note": ("the unrescued comparison drops a tract if either basis "
                         "rescued it, so its sample is the intersection of the two "
                         "unrescued sets, not this basis's alone"),
            })
    return pd.DataFrame(rows)


# =============================================================
# 4  REPORTING  (printing only)
# =============================================================

def report(df: pd.DataFrame, df_excl: pd.DataFrame, mode: str) -> None:
    """Print the income-basis comparison.

    The report gives the two denominators and the inference used, then per
    year one line per row kind (median FIAR under each basis, their
    difference in pp with its interval) and the rescue-confound reading. It
    recomputes no statistic and states no verdict.

    Parameters
    ----------
    df : pandas.DataFrame
        Output of `build_comparison_table`.
    df_excl : pandas.DataFrame
        Output of `build_excluded_table`.
    mode : str
        One of REPORT_MODES; "full" adds every stored column.
    """
    print("=" * 78)
    print("SQ1 DIAGNOSTIC — income-basis comparison")
    print("=" * 78)
    print(f"\n  Reference denominator  : {REFERENCE_BASIS}")
    print(f"  Alternative denominator: {ALTERNATIVE_BASIS}")
    print(f"  FIAR definition        : {FIAR_DEF}, equally-weighted tract median")
    print(f"  Inference              : {CI_LEVEL:.0f}% percentile CI, {BOOTSTRAP_UNIT} "
          f"bootstrap, {N_BOOT:,} draws, seed {RANDOM_SEED}")
    print("\n  This file states no hypothesis verdict and expresses no preference")
    print("  between the two denominators.")

    for year in sorted(df["year"].unique()):
        sub = df[df["year"] == year]
        print(f"\n{'-' * 78}\n{int(year)}\n{'-' * 78}")
        print(f"  {'Sample':<20} {'N':>8} {'ref':>8} {'alt':>8} {'diff pp':>9} "
              f"{'95% CI (pp)':>18}")
        for _, r in sub.iterrows():
            ci = (f"[{float(r['difference_ci_low_pp']):+.3f}, "
                  f"{float(r['difference_ci_high_pp']):+.3f}]")
            print(f"  {str(r['row_kind']):<20} {int(r['n_tracts']):>8,} "
                  f"{100 * float(r['fiar_median_reference']):>7.3f}% "
                  f"{100 * float(r['fiar_median_alternative']):>7.3f}% "
                  f"{float(r['difference_percentage_points']):>+9.3f} {ci:>18}")

        r_all = sub[sub["row_kind"] == ROW_ALL].iloc[0]
        _r_un = sub[sub["row_kind"] == ROW_UNRESCUED].iloc[0]   # raises if the row is missing
        if pd.isna(r_all["rescue_confound_pp"]):
            print(f"\n  Rescue confound: {r_all['rescue_confound_note']}.")
        else:
            print(f"\n  Rescue confound: {float(r_all['rescue_confound_pp']):+.3f} pp "
                  f"({ROW_ALL} minus {ROW_UNRESCUED}).")
            print("    That is the magnitude of the vintage-rescue estimator difference, not a")
            print("    second denominator effect. It must not be added to the denominator")
            print(f"    effect, which is the {ROW_UNRESCUED} row alone.")

        print(f"\n  Two quantities that are easy to confuse, {int(year)}:")
        for _, r in sub.iterrows():
            print(f"    [{str(r['row_kind']):<18}] "
                  f"median of per-tract f = {float(r['median_income_ratio_f']):.4f} "
                  f"(IQR {float(r['income_ratio_f_p25']):.4f}-"
                  f"{float(r['income_ratio_f_p75']):.4f}); "
                  f"ratio of FIAR medians = {float(r['fiar_median_ratio']):.4f}")
        print("    The median of a ratio is not the ratio of medians. The first is the")
        print("    typical tract's income ratio; the second is how the reported median")
        print("    moved. Neither may be substituted for the other.")

        for _, r in sub.iterrows():
            rho = float(r["spearman_f_vs_fiar_reference"])
            print(f"    [{str(r['row_kind']):<18}] Spearman rho(f, FIAR_{REFERENCE_BASIS}) "
                  f"= {rho:+.4f}")

    print(f"\n{'-' * 78}\nWhat the clean comparison rests on\n{'-' * 78}")
    print(f"  {'Year':<6} {'Basis':<14} {'N basis':>9} {'absent':>8} {'rescued':>9} "
          f"{'unrescued N':>12} {'share used':>11}")
    for _, r in df_excl.iterrows():
        print(f"  {int(r['year']):<6} {str(r['basis']):<14} "
              f"{int(r['n_tracts_in_basis']):>9,} "
              f"{int(r['n_tracts_absent_from_common_set']):>8,} "
              f"{int(r['n_tracts_vintage_rescued_in_basis']):>9,} "
              f"{int(r['n_tracts_in_unrescued_comparison']):>12,} "
              f"{100 * float(r['share_of_common_set_used_by_unrescued_comparison']):>10.1f}%")

    if mode == "full":
        print(f"\n{'-' * 78}\n[full] every stored column\n{'-' * 78}")
        show = df[["year", "row_kind", "n_tracts", "fiar_median_reference",
                   "fiar_median_alternative", "difference",
                   "difference_ci_low", "difference_ci_high",
                   "relative_difference_percent", "fiar_median_ratio",
                   "median_income_ratio_f", "income_ratio_f_iqr",
                   "spearman_f_vs_fiar_reference", "valid_draws"]]
        print(show.to_string(index=False, float_format=lambda v: f"{v:.6f}"))


# =============================================================
# 5  OUTPUT
# =============================================================

def assert_diagnostics_only(written: list[str]) -> None:
    """Check that every written path is under the diagnostics directory.

    The manifest and the log are also allowed. A diagnostic that can write
    a primary table is a second pipeline.

    Parameters
    ----------
    written : list of str
        Project-relative paths the run wrote.

    Raises
    ------
    RuntimeError
        If a path lies outside the allowed locations.
    """
    allowed = (PATHS.diagnostics_dir.replace(os.sep, "/"),
               OUT_MANIFEST.replace(os.sep, "/"),
               LOG_PATH.replace(os.sep, "/"))
    stray = [p for p in written if not p.startswith(allowed)]
    if stray:
        raise RuntimeError(
            f"Income-basis comparison wrote outside the diagnostics directory: {stray}")


def write_manifest(base_dir: str, inputs: dict[str, str], outputs: list[str],
                   runtime_s: float, df: pd.DataFrame,
                   git: dict[str, object],
                   input_paths_abs: list[str],
                   producer_stale: list[dict[str, object]] | None = None) -> str:
    """Write the run's manifest with counting unit, bases and inference.

    Parameters
    ----------
    base_dir : str
        Repository root.
    inputs : dict
        Project-relative input path to its sha256.
    outputs : list of str
        Files the run wrote.
    runtime_s : float
        Runtime in seconds.
    df : pandas.DataFrame
        The comparison table, for the valid draw counts.
    git : dict
        Git state from require_clean_working_tree.
    input_paths_abs : list of str
        Absolute input paths.
    producer_stale : list of dict or None, optional
        Stale-input and disagreement records that --force overrode.

    Returns
    -------
    str
        Project-relative path of the manifest written to OUT_MANIFEST.
    """
    path = os.path.join(base_dir, OUT_MANIFEST)
    extra: dict[str, object] = {
        "role": "diagnostic",
        "states_hypothesis_verdict": False,
        # With content_sha256 for an untracked intermediate.
        "inputs": [core_io.input_record(p, h, base_dir) for p, h in inputs.items()],
        # What one counted record is. n_policies has the same name under both
        # counting units, so without this block a reader cannot tell policies in
        # force from policy terms. Read from 07's helpers, not restated.
        "counting_unit": {
            "in_force_mode": IN_FORCE_MODE,
            "snapshot_month_day": IN_FORCE_SNAPSHOT_MONTH_DAY,
            "exclude_cancelled_at_snapshot": EXCLUDE_CANCELLED_AT_SNAPSHOT,
            "resolved_snapshot_date": {
                str(y): _MATCH.in_force_snapshot_date(y) for y in YEARS},
            "label": {str(y): _MATCH.counting_unit_label(y) for y in YEARS},
            "defined_in": "07_acs_nfip_match.in_force_predicate",
        },
        "bases_compared": {
            "reference": REFERENCE_BASIS,
            "alternative": ALTERNATIVE_BASIS,
            "fiar_definition": FIAR_DEF,
            "aggregation": "equally-weighted median across tracts",
        },
        "the_two_differences": {
            "denominator": ("all-household median income vs owner-occupied median "
                            "income: medians over different populations"),
            "vintage_rescue_estimator": (
                "B19013's rescue interpolates the combined B19001 bracket "
                "distribution of a retired tract's 2020 successors; B25119_owner "
                "receives no vintage reconstruction (07_acs_nfip_match "
                "VINTAGE_RESCUE_BASES): its retired-key tracts are absent from its "
                "file"),
            "why_two_rows": ("the both_unrescued row removes every tract the rescue "
                             "touched; under this basis pair no rescued tract is in "
                             "the common set, so the two rows are the same sample and "
                             "the confound is zero by construction, not estimated"),
        },
        "interpretation_guards": [
            ("the median of the per-tract income ratio f is not the factor by which "
             "the FIAR median shifts; the median of a ratio is not the ratio of medians"),
            ("all_common_tracts minus both_unrescued is the magnitude of the rescue "
             "confound, not a second denominator effect"),
        ],
        "inference": {
            "bootstrap_unit": BOOTSTRAP_UNIT,
            "bootstrap_draws": N_BOOT,
            "seed": RANDOM_SEED,
            "interval": f"{CI_LEVEL:.0f} % percentile bootstrap",
            "paired": ("both medians and their difference come from one shared "
                       "resample per row"),
            "valid_draws": {f"{int(r['year'])}_{r['row_kind']}": int(r["valid_draws"])
                            for _, r in df.iterrows()},
        },
    }
    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="09e_income_basis_comparison.py",
        base_dir=base_dir,
        input_paths=input_paths_abs,
        outputs=outputs,
        runtime_seconds=runtime_s,
        git=git,
        seed=RANDOM_SEED,
        warnings=(),
        stale_inputs=producer_stale or (),
        extra=extra,
    )
    return core_io.write_manifest(path, manifest, base_dir)


# =============================================================
# 6  MAIN  (orchestration only)
# =============================================================

def main(report_mode: str = "summary") -> None:
    """Run the income-basis comparison.

    The function checks the producer manifests and that the two 09 runs
    read the same shared inputs, joins the two bases' tract files per year,
    writes the two tables and the manifest, and prints the report.

    Parameters
    ----------
    report_mode : str, default "summary"
        One of REPORT_MODES.
    """
    # The stage's paths would resolve under a pass, so the refusal is
    # explicit: a resolvable path is not a specified design.
    core_io.utf8_console()      # UTF-8 console, whatever the caller set
    core_io.require_primary_run("09e_income_basis_comparison")
    started = time.time()
    base_dir = os.fspath(REPO_ROOT)
    proc_dir = os.path.join(RUN_ROOT, PROCESSED_DATA_DIR)
    diag_dir = os.path.join(base_dir, PATHS.diagnostics_dir)

    written: list[str] = []

    git = core_io.require_clean_working_tree(
        base_dir, ALLOW_DIRTY, "09e_income_basis_comparison.py")

    # Every declared input must exist, 09's manifest of each basis and 07's
    # must still describe the inputs they read, and the two 09 manifests must
    # agree on their shared inputs. A refusal names the producer, the file and
    # both digests.
    declared = stage_inputs(proc_dir, base_dir)
    core_io.validate_inputs(declared, base_dir)
    manifests = producer_manifests(base_dir)
    producer_stale: list[dict[str, object]] = []
    for manifest_path, produced_by in manifests:
        producer_stale += core_io.assert_producer_inputs_current(
            manifest_path, produced_by, base_dir, FORCE, "09e_income_basis_comparison.py")
    producer_stale += assert_shared_inputs_agree(
        [path for path, produced_by in manifests if produced_by != MATCH_STAGE_SCRIPT],
        base_dir, FORCE, "09e_income_basis_comparison.py")

    frames: dict[tuple[str, int], pd.DataFrame] = {}
    joined_by_year: dict[int, pd.DataFrame] = {}
    for year in YEARS:
        for basis in (REFERENCE_BASIS, ALTERNATIVE_BASIS):
            frames[(basis, year)] = load_basis_year(proc_dir, basis, year)
        joined_by_year[year] = join_bases(frames[(REFERENCE_BASIS, year)],
                                          frames[(ALTERNATIVE_BASIS, year)])

    df      = build_comparison_table(joined_by_year)
    df_excl = build_excluded_table(joined_by_year, frames)

    core_io.write_table(df,      diag_dir, OUT_COMPARISON, written, base_dir)
    core_io.write_table(df_excl, diag_dir, OUT_EXCLUDED,   written, base_dir)
    assert_diagnostics_only(written)

    input_paths = [i.path for i in declared]
    inputs = {core_io.project_relative(p, base_dir): core_io.sha256_file(p)
              for p in input_paths if os.path.exists(p)}
    manifest_path = write_manifest(base_dir, inputs, written,
                                   time.time() - started, df, git, input_paths,
                                   producer_stale=producer_stale)

    report(df, df_excl, report_mode)
    print(f"\n{'-' * 78}\nOutputs\n{'-' * 78}")
    for p in written:
        print(f"  {p}")
    print(f"\n  Manifest : {manifest_path}")
    print(f"  Log      : {LOG_PATH.replace(os.sep, '/')}")
    print(f"  Runtime  : {time.time() - started:.1f}s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=ANALYSIS_NAME)
    parser.add_argument("--report-mode", choices=REPORT_MODES, default="summary",
                        help="summary (default): the comparison and its guards. "
                             "full: adds every stored column.")
    parser.add_argument("--allow-dirty", action="store_true",
                        help="run even though the git working tree is dirty. The "
                             "manifest records the flag and the dirty state; outputs "
                             "from such a run correspond to no commit and must not be "
                             "cited as reproducible from one.")
    parser.add_argument("--force", action="store_true",
                        help="run although a primary manifest or 07's records an input "
                             "that has since changed. The manifest records what was "
                             "overridden.")
    args = parser.parse_args()

    _tee = _Tee(sys.stdout, os.path.join(RUN_ROOT, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee                                        # type: ignore[assignment]
    try:
        globals()["ALLOW_DIRTY"] = bool(args.allow_dirty)
        globals()["FORCE"] = bool(args.force)
        main(args.report_mode)
    finally:
        sys.stdout = _orig
        _tee.close()
