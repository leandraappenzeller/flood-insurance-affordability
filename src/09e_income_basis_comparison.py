"""09e_income_basis_comparison.py - SQ1 diagnostic: B19013 vs B25119_owner denominator

PURPOSE   Reports the FIAR distribution built on the all-household median
          income (B19013) beside the one built on the owner-occupied median
          (B25119_owner): how far apart the two bases are, on which tracts,
          and how much of the gap survives once rescue-confounded tracts are
          removed. A DIAGNOSTIC: it states no hypothesis verdict and is no
          robustness check of H1, which 09_SQ1_national.py decides.
INPUTS    data/processed/fiar_tract_B19013_<year>.parquet  <- 09
          data/processed/fiar_tract_B25119_owner_<year>.parquet  <- 09
            both 09 primary manifests and 07's are read for the producer-input check
OUTPUTS   output/tables/sq1/diagnostics/09e_income_basis_comparison.csv
          output/tables/sq1/diagnostics/09e_income_basis_excluded_tracts.csv
          output/tables/sq1/diagnostics/sq1_income_basis_manifest.json
            comparison: one row per year and row_kind; excluded_tracts: what the both_unrescued row
            leaves out, per basis. Reported only
            log output/logs/sq1_income_basis_comparison.log
RUN       python src/09e_income_basis_comparison.py [--report-mode summary|full]
            [--allow-dirty] [--force]; after 09 has run for both bases (07 once
            for both, then 09 per basis). Primary-only
            (core_io.PRIMARY_ONLY_STAGES; refuses a pass).
CONTENTS  1 IMPORTS AND RUN CONTEXT     (imports)
          2 CONSTANTS                   (constants)
          3 COMPUTATION                 load_basis_year
          4 REPORTING                   report
          5 OUTPUT                      assert_diagnostics_only
          6 MAIN                        main
CONTRACT  This file may never: state or imply an H1 verdict or that either
          basis is the correct one; write outside <tree>/diagnostics/ except its
          manifest and run log (asserted before the run ends); recompute a FIAR
          ratio, rebuild a sample or read a raw NFIP/ACS file; report the median
          income ratio as the FIAR shift factor; present the rescue confound as
          a second denominator effect. Tests monkeypatch
          assert_shared_inputs_agree, load_basis_year and compare_one; the NOTE_*
          strings are pinned (tests/test_sq1_core.py).
REGISTER  D3 (vintage-rescue asymmetry); SQ1 five rules s.2 (rescue estimator
          withdrawn); PASS-1
"""

# =============================================================
# 1  IMPORTS AND RUN CONTEXT
# =============================================================
import argparse
import json
import os
import sys
import time

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import pandas as pd

import core_io
from config import (
    EXCLUDE_CANCELLED_AT_SNAPSHOT,
    IN_FORCE_MODE,
    IN_FORCE_SNAPSHOT_MONTH_DAY,
    PROCESSED_DATA_DIR,
)

# YEARS and RUN_ROOT come from the run context (core_io). 09e is primary-only
# (core_io.PRIMARY_ONLY_STAGES), so whenever it runs they equal config.YEARS and
# the repository root (core_io.repo_root()).
YEARS = list(core_io.run_context().years)
RUN_ROOT: str = core_io.run_root()
import core_stats
import labels as GL  # noqa: E402

# The shared SQ1 library is a NORMAL import: it carries no pipeline number,
# because a library has no position in the stage ordering.
import sq1_core as core

# 07 IS a numbered pipeline stage and guards its module-level code, so this
# runs no analysis, prints nothing and writes nothing.
_MATCH = core_io.load_sibling("07_acs_nfip_match.py", "_acsnfip_match")

# =============================================================
# 2  CONSTANTS
# =============================================================
ANALYSIS_NAME: str = ("SQ1 diagnostic — income-basis comparison "
                      "(all-household vs owner-occupied denominator)")

# The two bases compared. REFERENCE is the denominator of the analysis every
# downstream script reads; ALTERNATIVE is the one being inspected against it.
REFERENCE_BASIS: str = "B19013"
ALTERNATIVE_BASIS: str = "B25119_owner"

# Inference settings — deliberately identical to 09's, so an interval here and an
# interval there are the same construction.
N_BOOT: int = 2_000
RANDOM_SEED: int = 42
BOOTSTRAP_UNIT: str = "county (complete 5-digit FIPS blocks)"
MIN_VALID_DRAW_SHARE: float = 0.99
CI_LEVEL: float = 95.0

# The FIAR definition compared. FIAR_median only: it is the construction the
# primary benchmark comparison uses, and reporting both definitions here would
# invite reading this diagnostic as a distributional result in its own right.
FIAR_DEF: str = core.FIAR_DEF_CBO

ROW_ALL: str = "all_common_tracts"
ROW_UNRESCUED: str = "both_unrescued"

# The two labels written when the confound is zero by construction: no tract of
# the common set was rescued on either side, so both rows are the same sample
# and nothing was estimated - the value is NaN, not 0.0. The alternative
# basis's rescue_from_brackets flag in 07_acs_nfip_match.INCOME_DEFINITIONS is
# what makes this the standing case for the current basis pair.
NOTE_CONFOUND_ZERO_BY_CONSTRUCTION: str = (
    "zero by construction, not estimated: the alternative basis has no vintage "
    "rescue (rescue_from_brackets = False), so no rescued tract survives the inner "
    "join and both rows are the same sample - see "
    "09e_income_basis_excluded_tracts.csv, n_tracts_vintage_rescued_in_common_set")
NOTE_SAME_SAMPLE_AS_ALL_ROW: str = (
    "identical to the all_common_tracts row under this basis pair: no rescued tract "
    "is in the common set, so there is no unconfounded subsample to isolate")

# Output tree. The diagnostics directory of the REFERENCE basis: this file
# compares the two bases and belongs with the analysis it informs, not with
# either basis's own results.
PATHS: core.BasisPaths = core.basis_paths(REFERENCE_BASIS)
OUT_COMPARISON = "09e_income_basis_comparison.csv"
OUT_EXCLUDED   = "09e_income_basis_excluded_tracts.csv"
OUT_MANIFEST   = os.path.join(PATHS.diagnostics_dir, "sq1_income_basis_manifest.json")
LOG_PATH       = os.path.join("output", "logs", "sq1_income_basis_comparison.log")

# The producers of the tract files this comparison joins, for a producer-input
# check (core_io.assert_producer_inputs_current): one 09 run per basis, each with
# its own primary manifest (core.basis_paths(basis).primary_manifest), and the
# matched-tract stage both runs read, whose manifest is MATCH_STAGE_MANIFEST_PATH.
PRIMARY_STAGE_SCRIPT: str = "09_SQ1_national.py"
MATCH_STAGE_SCRIPT: str = "07_acs_nfip_match.py"
MATCH_STAGE_MANIFEST_PATH: str = _MATCH.OUT_MANIFEST

REPORT_MODES = ("summary", "full")

# Set from --allow-dirty before main() runs. The run refuses to start on a
# dirty working tree unless this is True; the manifest records both.
ALLOW_DIRTY: bool = False

# Set from --force before main() runs. The producer-input check refuses to start
# when a primary manifest or 07's records an input that has since changed
# unless this is True; the manifest records what was overridden under
# stale_inputs_overridden.
FORCE: bool = False


# The console tee (core_io.Tee), under the name __main__ uses.
_Tee = core_io.Tee


# =============================================================
# 3  COMPUTATION  (no printing, no file writing)
# =============================================================
# THE CONFOUND THIS FILE EXISTS TO SEPARATE. The two editions of the analysis
# differ in TWO things:
#
#   1. THE DENOMINATOR. All-household median income vs owner-occupied median
#      income. These are medians over different populations, so the two ratios
#      are not two estimates of one quantity.
#
#   2. THE VINTAGE-RESCUE ESTIMATOR. Retired 2010-vintage tract codes have their
#      income imputed from their 2020 successors. For B19013 that imputation
#      interpolates the combined B19001 bracket distribution, which estimates
#      the all-household median and nothing else. No owner-occupied bracket
#      table exists, so B25119_owner gets NO rescue
#      (07_acs_nfip_match.VINTAGE_RESCUE_BASES): a median is not linear, so an
#      average of successor medians reconstructs nothing.
#
# The asymmetry is retained deliberately (register D3: the alternative drops
# the rescued tracts from the analysis and costs sample). It is handled by
# reporting the comparison TWICE:
#
#   row_kind = "all_common_tracts"   every tract in both files: the comparison
#                                    as it is actually available.
#   row_kind = "both_unrescued"      only tracts whose income was read directly
#                                    from ACS in BOTH files, so the difference
#                                    isolates the denominator.
#
# Under the current basis pair no rescued tract survives the inner join, so both
# rows are the same sample and the confound is zero by construction
# (NOTE_CONFOUND_ZERO_BY_CONSTRUCTION).
#
# TWO READING TRAPS, stated in the output itself because they are easy to fall
# into:
#   1. The median of the per-tract income ratio f = income_B25119_owner /
#      income_B19013 is NOT the factor by which the FIAR median shifts. The
#      median of a ratio is not the ratio of medians, and the two are reported as
#      separate, separately-labelled quantities (`median_income_ratio_f` and
#      `fiar_median_ratio`). They generally disagree, and the disagreement is a
#      property of the distribution, not an error.
#   2. (all_common_tracts - both_unrescued) is the MAGNITUDE OF THE RESCUE
#      CONFOUND. It is not a second, additional denominator effect, and adding it
#      to the denominator effect double-counts.
#
# INFERENCE. 95% percentile confidence intervals from the same county-block
# bootstrap the primary analysis uses (sq1_core.county_block_bootstrap), the
# same N_BOOT and the same seed. Both bases' medians and their difference come
# from ONE shared resample per row, so the three intervals are mutually
# coherent: a replicate that drew a county into the B19013 median drew it into
# the B25119 median too, which is what makes the interval on the DIFFERENCE
# meaningful rather than a comparison of two independent intervals. The two
# bases are computed on the SAME tract set within a row (an inner join on
# fips11), so a difference is never a difference of sample. Both input files are
# required: this file computes no FIAR and rebuilds no sample, and it fails
# rather than producing a one-sided report.

def load_basis_year(proc_dir: str, basis: str, year: int) -> pd.DataFrame:
    """One basis's tract file for one year, validated and checked against the
    basis it claims to be. Never recomputes a FIAR ratio.

    *proc_dir* is the run's data/processed, *basis* the income basis, *year*
    the analysis year. Returns the tract frame as read."""
    path = os.path.join(
        proc_dir, core.FIAR_TRACT_FILENAME_TMPL.format(basis=basis, year=year))
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Missing {path}. Run `python src/09_SQ1_national.py "
            f"--income-basis {basis}` before this comparison.")
    df = pd.read_parquet(path)
    label = f"fiar_tract_{basis}_{year}"
    core.validate_fiar_frame(df, label)
    core.assert_frame_basis(df, core.basis_spec(basis, _MATCH.INCOME_DEFINITIONS), label)
    df["fips11"] = df["fips11"].astype(str).str.zfill(11)
    return df


def stage_inputs(proc_dir: str) -> list[core_io.StageInput]:
    """Every file this comparison reads, with the script that produces it: the
    tract file of each basis and year, in the order main() hashes them into the
    manifest. This is the list a producer-input check and validate_inputs work
    from; what the manifest hashes is unchanged."""
    return [
        core_io.StageInput(
            path=os.path.join(proc_dir, core.FIAR_TRACT_FILENAME_TMPL.format(basis=b, year=y)),
            produced_by=f"{PRIMARY_STAGE_SCRIPT} --income-basis {b}")
        for b in (REFERENCE_BASIS, ALTERNATIVE_BASIS) for y in YEARS
    ]


def producer_manifests(root: str) -> list[tuple[str, str]]:
    """The manifests a producer-input check reads for this comparison, each with
    the script that writes it: 09's primary manifest of each basis, then 07's."""
    return [
        (os.path.join(root, core.basis_paths(b).primary_manifest),
         f"{PRIMARY_STAGE_SCRIPT} --income-basis {b}")
        for b in (REFERENCE_BASIS, ALTERNATIVE_BASIS)
    ] + [(os.path.join(root, MATCH_STAGE_MANIFEST_PATH), MATCH_STAGE_SCRIPT)]


def assert_shared_inputs_agree(
    manifest_paths: list[str], base_dir: str, force: bool, script_label: str,
) -> list[dict[str, object]]:
    """Refuse when the primary manifests of the two bases disagree on an input
    they share, unless *force*.

    Both 09 runs read the same NFIP analysis extract and the same CPI-U table;
    the matched tract files, counts and unmatched-tract logs are per basis. Each
    manifest's own producer-input check proves its inputs current; only this
    comparison proves the two tract-file pairs come from one extract, which is
    what makes them comparable. Returns one record per disagreement, and raises
    RuntimeError when the manifests record no input in common at all.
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
    """The tracts present in BOTH files, one row per tract, carrying each basis's
    income and FIAR side by side.

    An INNER join, so every comparison below is on a common tract set and a
    difference can never be a difference of sample. How many tracts each basis
    loses to the join is reported separately (build_excluded_table).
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
    """The same aggregate the benchmark comparison uses: the equally-weighted
    median across tracts, via the one canonical weighted-quantile function."""
    return core_stats.weighted_quantiles(values, core.equal_weights(len(values)), [50])[0]


def _paired_medians(ref: np.ndarray, alt: np.ndarray, idx: np.ndarray) -> tuple[float, float,
                                                                                float]:
    """(reference median, alternative median, alternative − reference) on one
    index set. Returned together so ONE bootstrap replicate serves all three and
    the interval on the DIFFERENCE reflects the fact that both medians were
    computed on the same drawn counties."""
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
    """
    One comparison row: both bases' equal-weighted median FIAR on the same tract
    set, their difference with a county-block interval, and the distribution of
    the per-tract income ratio f.

    Reports NO verdict and NO preference between the bases.

    *joined* holds both bases' FIAR per tract, *year* and *row_kind* label the
    row, *n_boot* and *seed* the county-block bootstrap. Returns the row dict.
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
            "tracts whose income was read directly from ACS in BOTH bases "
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
        # --- the ratio of the two FIAR medians (NOT the median of f) ---
        "fiar_median_ratio": (m_alt / m_ref if m_ref else float("nan")),
        # --- the per-tract income ratio f, a DIFFERENT quantity ---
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
            "both medians and their difference come from ONE resample, so the "
            "interval on the difference is a paired interval, not a comparison of "
            "two independent intervals"),
    }


def build_comparison_table(joined_by_year: dict[int, pd.DataFrame]) -> pd.DataFrame:
    """Both rows for every year, plus the rescue-confound magnitude.

    THE TRAP THIS FUNCTION IS BUILT AROUND: `fiar_median_ratio` and
    `median_income_ratio_f` are different quantities and are stored in different
    columns with different names. The median of a ratio is not the ratio of
    medians; a reader who takes the median of f as the factor by which the FIAR
    median moves will be wrong, generally by a visible amount.
    """
    rows: list[dict[str, object]] = []
    for year in sorted(joined_by_year):
        joined = joined_by_year[year]
        unrescued = joined[~joined["either_rescued"]]
        r_all = compare_one(joined, year, ROW_ALL)
        r_un  = compare_one(unrescued, year, ROW_UNRESCUED)

        # The rescue confound: how much of row 1's difference is the estimator
        # rather than the denominator. A DIFFERENCE OF DIFFERENCES, and not a
        # second denominator effect — adding it to the denominator effect would
        # double-count. No interval: the two rows are computed on nested samples
        # from one dataset, so a percentile interval on their difference would
        # need a nested resample this diagnostic does not perform, and an
        # interval that does not mean what it appears to mean is worse than none.
        # When no tract of the common set was rescued on either side, the two
        # rows are the same sample and the difference of differences is zero by
        # construction; it is then labelled, not reported as a measured 0.0.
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
                    "VINTAGE-RESCUE CONFOUND, i.e. how much of this row's difference "
                    "is the imputation estimator rather than the denominator. It is "
                    "NOT a second denominator effect and must not be added to one."
                    if is_all else
                    "not applicable: this row is the unconfounded comparison")
            row["interpretation_guard"] = (
                "median_income_ratio_f is the median of the per-tract ratio "
                "income_alternative/income_reference. fiar_median_ratio is the "
                f"ratio of the two {GL.label('FIAR', False)} medians. They are "
                "DIFFERENT quantities — "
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
    """
    How much of the sample the clean comparison rests on: per basis and per year,
    how many tracts are absent from the common set, and how many of the common
    tracts row 2 drops because their income was rescued.

    Reported because the unrescued-subset comparison is only as informative as
    the share of the sample it covers, and a reader cannot judge that from the
    comparison row alone.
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
                "note": ("the unrescued comparison drops a tract if EITHER basis "
                         "rescued it, so its sample is the intersection of the two "
                         "unrescued sets, not this basis's alone"),
            })
    return pd.DataFrame(rows)


# =============================================================
# 4  REPORTING  (printing only — never recomputes a statistic)
# =============================================================

def report(df: pd.DataFrame, df_excl: pd.DataFrame, mode: str) -> None:
    """Print the income-basis comparison: the two denominators and the inference
    used, then per year one line per row kind (median FIAR under each basis,
    their difference in pp with its interval) and the rescue-confound reading.

    *df* is the comparison table, *df_excl* the excluded-tract table, *mode* one
    of REPORT_MODES ("summary", "full"). States no verdict and no preference
    between the bases; writes nothing and returns nothing."""
    print("=" * 78)
    print("SQ1 DIAGNOSTIC — income-basis comparison")
    print("=" * 78)
    print(f"\n  Reference denominator  : {REFERENCE_BASIS}")
    print(f"  Alternative denominator: {ALTERNATIVE_BASIS}")
    print(f"  FIAR definition        : {FIAR_DEF}, equally-weighted tract median")
    print(f"  Inference              : {CI_LEVEL:.0f}% percentile CI, {BOOTSTRAP_UNIT} "
          f"bootstrap, {N_BOOT:,} draws, seed {RANDOM_SEED}")
    print("\n  This file states NO hypothesis verdict and expresses NO preference")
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
            print("    That is the magnitude of the IMPUTATION-ESTIMATOR difference, not a")
            print("    second denominator effect. It must not be added to the denominator")
            print(f"    effect, which is the {ROW_UNRESCUED} row alone.")

        print(f"\n  Two quantities that are easy to confuse, {int(year)}:")
        for _, r in sub.iterrows():
            print(f"    [{str(r['row_kind']):<18}] "
                  f"median of per-tract f = {float(r['median_income_ratio_f']):.4f} "
                  f"(IQR {float(r['income_ratio_f_p25']):.4f}-"
                  f"{float(r['income_ratio_f_p75']):.4f}); "
                  f"ratio of FIAR medians = {float(r['fiar_median_ratio']):.4f}")
        print("    The median of a ratio is NOT the ratio of medians. The first is the")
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
    """Every path this run wrote must sit under the diagnostics directory (plus
    its own manifest and log). A diagnostic that can write a primary table is a
    second pipeline."""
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
    """This run's provenance record, with the counting unit, the two bases
    compared and the inference settings.

    *inputs* maps each input's project-relative path to its sha256 (recorded
    with content_sha256 through core_io.input_record, D4.4); *outputs* are the
    files written; *runtime_s*, *df* (the comparison), *git*, *input_paths_abs*
    and *producer_stale* as recorded. Writes
    output/tables/sq1/diagnostics/sq1_income_basis_manifest.json and returns its
    project-relative path."""
    path = os.path.join(base_dir, OUT_MANIFEST)
    extra: dict[str, object] = {
        "role": "diagnostic",
        "states_hypothesis_verdict": False,
        # D4.4: with content_sha256 for an untracked intermediate (F-135)
        "inputs": [core_io.input_record(p, h, base_dir) for p, h in inputs.items()],
        # What ONE counted record is. Every SQ1 manifest carries this: n_policies
        # keeps its name across the counting-unit correction, so a manifest
        # without this block cannot tell a reader whether its counts are policies
        # in force or policy terms. Read from 07's own helpers, never restated.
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
            ("the median of the per-tract income ratio f is NOT the factor by which "
             "the FIAR median shifts; the median of a ratio is not the ratio of medians"),
            ("all_common_tracts minus both_unrescued is the magnitude of the rescue "
             "confound, not a second denominator effect"),
        ],
        "inference": {
            "bootstrap_unit": BOOTSTRAP_UNIT,
            "bootstrap_draws": N_BOOT,
            "seed": RANDOM_SEED,
            "interval": f"{CI_LEVEL:.0f}% percentile bootstrap",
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
    """Entry point: the income-basis comparison (primary run only).

    Checks 09's manifests of both bases and 07's, and that the two 09 runs read
    the same shared inputs; joins the two bases' tract files per year, writes
    09e_income_basis_comparison.csv and 09e_income_basis_excluded_tracts.csv
    under output/tables/sq1/diagnostics/, prints the report in *report_mode* and
    writes the manifest. Returns nothing."""
    # This stage is defined for the primary pass only. Its paths would
    # resolve under a pass, which is exactly why the
    # refusal is explicit — a resolvable path is not a specified design.
    core_io.utf8_console()      # F-48: UTF-8 console, whatever the caller set
    core_io.require_primary_run("09e_income_basis_comparison")
    started = time.time()
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    proc_dir = os.path.join(RUN_ROOT, PROCESSED_DATA_DIR)
    diag_dir = os.path.join(base_dir, PATHS.diagnostics_dir)

    written: list[str] = []

    git = core_io.require_clean_working_tree(
        base_dir, ALLOW_DIRTY, "09e_income_basis_comparison.py")

    # Every declared input must exist, and the runs whose outputs this comparison
    # joins must still describe the inputs they read: 09's manifest of each basis
    # and 07's; then the two primary manifests must agree on the inputs they
    # share, so the two tract-file pairs come from one extract. Silent when
    # current; a refusal names the producer, the file and both digests.
    core_io.validate_inputs(stage_inputs(proc_dir), base_dir)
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

    input_paths = [
        os.path.join(proc_dir, core.FIAR_TRACT_FILENAME_TMPL.format(basis=b, year=y))
        for b in (REFERENCE_BASIS, ALTERNATIVE_BASIS) for y in YEARS
    ]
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
