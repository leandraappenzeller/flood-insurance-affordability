"""Shared SQ1 code: benchmarks, income basis, FIAR and the H1 rules.

The module defines once what SQ1 compares and how: the CBO (2017) and Choi
(2024) source facts, the income basis and its file names, the FIAR
calculation, the weighted estimands, the county-block bootstrap and the
directional H1 verdict. A robustness check and the primary analysis use
this same code, so a comparison measures the assumption difference and not
a code difference. Stages 07b, 09, 09b, 09d and 09e and several test
modules use it.

Notes
-----
The module is a family core (see the layering rule in core_io). Importing
it prints nothing, reads or writes no file and changes no global state;
every function is pure with respect to the filesystem and the console
(tests/test_sq1_core.py, TestModuleHygiene). It imports core_stats, labels
and core_io, whose artefact names give the four file name templates, and
does not re-export weighted_quantiles. The file name has no pipeline
number, so consumers write `import sq1_core as core`. Some source-fact
constants have no code reader and are kept as the record of the source.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Sequence

import numpy as np
import pandas as pd

# core_stats is imported, never re-exported: a caller that wants
# weighted_quantiles imports core_stats itself, so it has one address.
import core_io
import core_stats
import labels as GL

# =============================================================
# 1  LITERATURE BENCHMARKS (CBO 2017, Choi 2024)
# =============================================================
# These are reference values from the sources; no estimate is computed from them.
#
# CBO (2017): "The National Flood Insurance Program: Financial Soundness and
#   Affordability". Published 2017; the burden figures describe the policies in
#   effect on 31 August 2016, which is the date the comparison carries
#   (CBO_BENCHMARK_DATA_DATE).
#
#   As recorded in this project, the construction is the tract median premium of
#   primary single-family policies divided by the tract median household income,
#   with tracts equally weighted.
#   PROJECT ANALOG: FIAR_median = median_premium / median_hh_income, aggregated
#   as the equally-weighted median across retained tracts.
#   COMPARABILITY: "close analog". The universe, the floor and the denominator
#   definition are documented facts (see the Box 3 constants below). The
#   residual gaps that keep this short of a replication are the denominator
#   population (CBO's is households in single-family residences, derived rather
#   than published), the counting unit and the floor. The analysis uses the
#   project's own min-10 sample and never claims to replicate CBO's sample
#   construction.
#
# Choi et al. (2024): "The effect of flood exposure on insurance adoption among
#   US households." Reports a national median homeowner cost burden of 1% (p. 6;
#   the Figure 4 caption, p. 8, calls it the "national average") and uses it as a
#   study-specific high/low burden split. Construction, from p. 6 and from the
#   first author (J. Choi, personal communication, 16 July 2026): the tract mean
#   insurance premium (not the total policy cost) over the study period, divided
#   by tract median household income; the national value is the unweighted median
#   across tracts with at least one NFIP policy. The take-up analysis is
#   restricted to non-SFHA policies (p. 3); whether the cost burden is, is not
#   stated. Differences from this project: policyCost (with fees), one year, and
#   a floor of ten policies per tract.
#   PROJECT ANALOG: FIAR_mean = mean_premium / median_hh_income, aggregated as
#   the equally-weighted median across retained tracts.
#   ROLE: appendix only, used by 09d_benchmark_appendix.py alone. It is not a
#   benchmark of the primary SQ1 analysis, appears in no primary table and
#   cannot influence the H1 verdict (h1_overall_verdict takes only the CBO
#   comparison). Nothing in this project may describe it as an exact
#   replication of Choi, claim "the same aggregation as Choi", or present the
#   1% value as a universal or normative affordability threshold.
# --- the report, and the per-fact page references -------------------------
CBO_REPORT: str = "CBO (2017), NFIP: Financial Soundness and Affordability"

CBO_SOURCE_MEDIAN: str = f"{CBO_REPORT}, p. 18 (median of the tract ratios)"
CBO_SOURCE_BAND: str = (
    f"{CBO_REPORT}, p. 18 (range holding the central two thirds of the ratios, "
    f"i.e. of tracts; policies in effect 2016-08-31)")
CBO_SOURCE_BOX3: str = (
    f"{CBO_REPORT}, p. 20, Box 3 (sample construction, universe, data snapshot, "
    f"denominator definition, minimum-policy floor)")
CBO_SOURCE_PREMIUMS: str = (
    f"{CBO_REPORT}, p. 19 (median premiums and coverage by property type; "
    f"geography of the ratio analysis)")
CBO_SOURCE_SUMMARY: str = f"{CBO_REPORT}, p. 2 (report summary)"

CBO_BENCHMARK: float = 0.008      # only change with a new source; p. 18
CHOI_BENCHMARK: float = 0.010     # appendix-only; only change with a new source

# CBO (2017) also reports where the bulk of the distribution sits, not only its
# centre: the central two thirds of the ratios lie between 0.5% and 1.5% of
# household income (p. 18).
#
# The unit is tracts, not households. A ratio here is one median premium over
# one median income per tract, so the reference share is a share of tracts.
# A share of tracts and a share of households differ whenever tract size
# correlates with the ratio, exactly the correlation an affordability analysis
# looks for; nothing in this project may call this share a share of
# households.
#
# The range is a second, distributional point of comparison, kept apart from
# CBO_BENCHMARK: the 0.8% median alone decides H1 (h1_overall_verdict), while
# the band supports a descriptive statement about spread, which is not a test
# of a hypothesis about a central tendency.
CBO_BENCHMARK_BAND: tuple[float, float] = (0.005, 0.015)
# Two thirds of the ratios = of tracts (p. 18). CBO_BENCHMARK_BAND_SHARE_UNIT
# carries the unit into every generated string.
CBO_BENCHMARK_BAND_SHARE: float = 2.0 / 3.0
CBO_BENCHMARK_BAND_SHARE_UNIT: str = "tracts"
CBO_BENCHMARK_BAND_SOURCE: str = CBO_SOURCE_BAND


# The share held by the project's "central mass" interval, set to CBO's two
# thirds so the two constructions answer one question from opposite ends: the
# CBO band fixes the range and reports the share inside it; the central
# interval fixes the share and reports its range. A share difference alone
# hides where the distribution moved, and an interval alone hides how much
# mass the reference range still covers.
CENTRAL_MASS_SHARE: float = CBO_BENCHMARK_BAND_SHARE

CBO_BENCHMARK_SOURCE: str = CBO_SOURCE_MEDIAN
CHOI_BENCHMARK_SOURCE: str = "Choi et al. (2024), flood exposure and insurance adoption"

# --- CBO SAMPLE, PREMIUMS AND COVERAGE — the Box 3 and p. 19 facts --------
# Documented here once so that no downstream file restates a source fact, and so
# that every one of them carries the page that actually holds it. All read off
# the source by the author.

# --- median annual premium, primary single-family non-condominium (p. 19) ---
# The figure comparable to this project's sample.
CBO_PREMIUM_PRIMARY_SF_NONCONDO: float = 450.0     # 56% of all residential policies

# --- median coverage (p. 19) ---
# Structure plus contents. CBO's single-family non-condominium figure covers
# primary and nonprimary residences together, a stated limitation of any
# comparison with this project's primary-only sample.
CBO_COVERAGE_SF_NONCONDO_TOTAL: float = 280_000.0

# --- Box 3: the data snapshot (p. 20) and the universe share (p. 19) ---
CBO_DATA_SNAPSHOT: str = "2016-08-31"     # CBO_BENCHMARK_DATA_DATE aliases this date
CBO_UNIVERSE_SHARE_PRIMARY_SF_NONCONDO: float = 0.56
CBO_MIN_POLICIES_PER_TRACT: int = 25      # CBO's tract floor; 09b's ROB3 floor

# A robustness estimate is "stable" (09b) or not "sensitive" (09d) when it
# stays within this relative distance of its reference. Fixed in advance, so
# no check can be declared stable after seeing its result.
STABILITY_TOLERANCE_REL: float = 0.10


# --- why the benchmark-aligned aggregation is equal-weighted (Box 3, p. 20) ---
# Box 3 records a policy weighting, but for a different quantity. It describes
# two distinct uses of tract-level median income:
#
#   First use, income comparison. To compare the income of NFIP households with
#   that of all US households in single-family homes, CBO used weighted averages
#   — policy-share weights for the NFIP figure, single-family-residence-share
#   weights for the population figure.
#
#   Second use, the burden ratio. To compare income with premiums, CBO computed,
#   for each tract, the ratio of the median premium to the median income. No
#   weighting is stated for this computation.
#
# The 0.8% headline comes from the second use. Equal weighting therefore remains
# the benchmark-aligned choice.
CBO_AGGREGATION_JUSTIFICATION: str = (
    "Policy weighting is documented in CBO Box 3 (p. 20) for the income "
    "comparison, but not for the premium-to-income ratio, which is described as "
    "computed per tract. The equal-weighted median across retained tracts is "
    "therefore the benchmark-aligned aggregation")

# --- p. 2: statements from the report summary ---
# Used by 09's H1 conclusion and its income-weighting replication table. Quoted
# as characterisations, never as computed values.
CBO_QUALITATIVE_SUMMARY: str = (
    "premiums for primary single-family homes generally amount to less than "
    "1 percent of household income")
# The numeric value inside that sentence, so a report can state where each
# quantity falls relative to it. It characterises CBO's own result and is not
# a threshold or affordability standard: nothing tests against it and no
# verdict reads it (h1_overall_verdict takes CBO_BENCHMARK alone). It tells a
# reader how this project's estimate sits against CBO's summary of its result.
CBO_QUALITATIVE_SUMMARY_VALUE: float = 0.01
CBO_QUALITATIVE_SUMMARY_IS_NORMATIVE: bool = False


def qualitative_summary_position(value: float,
                                 reference: float = CBO_QUALITATIVE_SUMMARY_VALUE) -> str:
    """Return where a value falls relative to CBO's "less than 1 percent".

    Parameters
    ----------
    value : float
        Estimate to place.
    reference : float, default CBO_QUALITATIVE_SUMMARY_VALUE
        Value of CBO's summary sentence.

    Returns
    -------
    str
        "inside", "above" or "at"; "not measurable" for a non-finite value.
    """
    if not np.isfinite(value):
        return "not measurable"
    if value < reference:
        return "inside"
    if value > reference:
        return "above"
    return "at"


CBO_INCOME_WEIGHTING_FINDING: str = (
    "on average, NFIP policyholders live in census tracts whose median income is "
    "somewhat higher than median income averaged across all tracts")


# --- premium components ---
# CBO counts the federal policy fee, the reserve fund assessment and the HFIAA
# surcharge as part of premiums: p. 24 names them as "the fees and surcharges
# that currently are included in premiums", and p. 8 defines rate-based receipts
# as policyholders' payments excluding them. The premium distribution on
# pp. 18-19 does not restate the definition. policyCost includes all three.
CBO_PREMIUM_COMPONENT_ALIGNMENT: str = (
    "CBO counts the federal policy fee, the reserve fund assessment and the "
    "HFIAA surcharge as part of premiums (p. 24; p. 8 defines rate-based "
    "receipts as payments excluding them), and p. 19 attributes $225 of the $290 "
    "primary/nonprimary difference to lower fees. The premium distribution on "
    "pp. 18-19 does not restate the definition. This project's policyCost "
    "includes all three")

# Publication year and data year are two constants. CBO published the report
# in 2017, but the burden figures describe the policies in effect on
# 31 August 2016. Dating the comparison 2017 would overstate how recent the
# reference is and understate the gap to this project's 2024 cross-section.
# The citation stays "CBO (2017)"; the comparison is dated 2016.
CBO_BENCHMARK_YEAR: int = 2016                  # data year — what is compared
CBO_BENCHMARK_DATA_DATE: str = CBO_DATA_SNAPSHOT  # policies in effect on this date
CBO_BENCHMARK_PUBLICATION_YEAR: int = 2017      # bibliographic year — how it is cited

# =============================================================
# 2  ANALYSIS VOCABULARY
# =============================================================
# Comparability vocabulary. Only these strings may appear in a
# comparability_status column; "exact replication" is deliberately not a value.
COMPARABILITY_EXACT: str = "exact analog"
COMPARABILITY_CLOSE: str = "close analog"
COMPARABILITY_APPROX: str = "approximate analog"
# The appendix's own status string. Weaker than COMPARABILITY_APPROX: it states
# that the construction is an operational reconstruction of a published number
# whose aggregation could not be verified from any available documentation.
COMPARABILITY_APPROX_OPERATIONAL: str = "approximate operational analog"

# Burden thresholds whose exceedance share is reported in the distribution table.
# 0.8% is the CBO benchmark and 1.0% the value of CBO's "less than 1 percent"
# summary (and of the appendix's Choi reference), so "share above" is directly
# readable against both.
BURDEN_THRESHOLDS: tuple[float, ...] = (0.008, 0.010)

# The distribution percentiles reported for the primary SQ1 table.
DISTRIBUTION_PERCENTILES: tuple[int, ...] = (10, 25, 50, 75, 90, 95, 99)

# Weighting identifiers, used as literal column values so a reader can tell
# which estimand a row belongs to.
WEIGHT_EQUAL: str = "equal_tract"
WEIGHT_POLICY: str = "policy_count"

WEIGHTING_INTERPRETATION: dict[str, str] = {
    WEIGHT_EQUAL: ("each retained tract counts once; describes the burden of "
                   "the typical retained insured census tract"),
    WEIGHT_POLICY: ("each tract counts in proportion to its in-force policy "
                    "count; describes the burden of the tract in which a "
                    "typical retained policy is located"),
}

# FIAR definition identifiers, named after the construction, not a paper, so
# the primary pipeline (09, 09b) uses FIAR_DEF_MEAN without literature
# framing; FIAR_DEF_CHOI is an alias for the same column, used by 09d.
FIAR_DEF_CBO: str = "FIAR_median"
FIAR_DEF_MEAN: str = "FIAR_mean"
FIAR_DEF_CHOI: str = FIAR_DEF_MEAN        # appendix-facing alias (09d only)

# The premium statistic in each definition's numerator. The denominator phrase
# comes from the income basis, so fiar_formula() builds the full string.
FIAR_NUMERATOR_PHRASE: dict[str, str] = {
    FIAR_DEF_CBO:  f"tract {GL.label('premium', False)}",
    FIAR_DEF_MEAN: f"tract {GL.label('premium_mean', False)}",
}


def fiar_formula(definition: str, spec: BasisSpec) -> str:
    """Return the formula string of one FIAR definition under one basis.

    Parameters
    ----------
    definition : str
        FIAR definition, a key of FIAR_NUMERATOR_PHRASE.
    spec : BasisSpec
        Income basis, which supplies the denominator phrase.

    Returns
    -------
    str
        "<definition> = <numerator phrase> / <denominator phrase>".

    Raises
    ------
    ValueError
        If `definition` is unknown.

    Notes
    -----
    The string is built per basis because the denominator varies: under
    --income-basis B25119_owner it is the owner-occupied median, and a fixed
    "tract median household income" would be written falsely into the
    formula columns of every table and into the manifest. The numerator
    phrase is the glossary's premium name (labels.py keys "premium" and
    "premium_mean").
    """
    if definition not in FIAR_NUMERATOR_PHRASE:
        raise ValueError(
            f"fiar_formula: unknown FIAR definition {definition!r}; "
            f"known definitions are {sorted(FIAR_NUMERATOR_PHRASE)}")
    return (f"{definition} = {FIAR_NUMERATOR_PHRASE[definition]} / "
            f"{spec.fiar_denominator_phrase}")


def fiar_formulas(spec: BasisSpec) -> dict[str, str]:
    """Return every FIAR definition's formula string under one basis.

    Parameters
    ----------
    spec : BasisSpec
        Income basis.

    Returns
    -------
    dict
        {definition: formula} for every key of FIAR_NUMERATOR_PHRASE, the
        manifest's fiar_definitions block.
    """
    return {d: fiar_formula(d, spec) for d in FIAR_NUMERATOR_PHRASE}

# The FIAR definition each comparison maps to, enforced by
# assert_benchmark_definition(): the CBO benchmark (primary, 09) only against
# FIAR_median, the Choi reference (appendix, 09d) only against FIAR_mean.
BENCHMARK_DEFINITION: dict[str, str] = {
    "CBO":  FIAR_DEF_CBO,
    "Choi": FIAR_DEF_MEAN,
}


# =============================================================
# 3  INCOME BASIS — SPEC, FILENAMES AND OUTPUT TREE
# =============================================================
# Which ACS median is the FIAR denominator. One run resolves exactly one basis,
# and every input, output and log path of the run derives from the two
# mappings below. Every stage, 07 included, takes the filename templates from
# core_io; 10_SQ2_threshold fills the tract template with the basis fixed to
# B19013.
#
# The basis definition itself (ACS column, variable, table, universe and
# whether the vintage rescue may interpolate B19001 brackets) belongs to
# 07_acs_nfip_match.INCOME_DEFINITIONS, which produces the matched files;
# basis_spec() reads it from there, so the two cannot drift apart.

INCOME_BASIS_DEFAULT: str = "B19013"

# Shared filename templates. 09 writes the tract file, 09b/09d/09e read it.
MATCHED_TRACT_FILENAME_TMPL: str      = core_io.MATCHED_TRACT_FILENAME_TMPL
FIAR_TRACT_FILENAME_TMPL: str         = core_io.FIAR_TRACT_FILENAME_TMPL
FIAR_SAMPLE_COUNTS_FILENAME_TMPL: str = core_io.FIAR_SAMPLE_COUNTS_FILENAME_TMPL
UNMATCHED_TRACTS_FILENAME_TMPL: str   = core_io.UNMATCHED_TRACTS_FILENAME_TMPL


def fiar_tract_filename_tmpl(basis: str) -> str:
    """Return the tract-file template with the basis filled in.

    Stages that read one fixed basis (09d) format the result with the
    year alone.

    Parameters
    ----------
    basis : str
        Income basis, substituted as given; the caller's basis assertion on
        the file it opens guards the value.

    Returns
    -------
    str
        The template with `{year}` left open.
    """
    return FIAR_TRACT_FILENAME_TMPL.replace("{basis}", basis)

# Basis -> output tree. 09d and 13_figures read the B19013 paths by path, so
# the entry cannot be renamed without changing them too.
_BASIS_TREE: dict[str, dict[str, str]] = {
    "B19013": {
        "table_subdir":   ("sq1",),
        "primary_log":    "sq1_national.log",
        "robustness_log": "sq1_robustness.log",
    },
    "B25119_owner": {
        "table_subdir":   ("sq1", "owner_income_B25119"),
        "primary_log":    "sq1_B25119.log",
        "robustness_log": "sq1_robustness_B25119.log",
    },
}

INCOME_BASIS_CHOICES: tuple[str, ...] = tuple(_BASIS_TREE)


class BasisSpec:
    """Describe one income basis, as 07_acs_nfip_match.INCOME_DEFINITIONS does.

    The attributes are the facts 09, 09b, 09d and 09e need to name the
    denominator correctly in a table, a manifest or a console line.

    Parameters
    ----------
    basis : str
        Basis identifier, e.g. "B25119_owner".
    spec : dict
        The basis entry of INCOME_DEFINITIONS, or the equivalent rebuilt
        from a manifest.

    Attributes
    ----------
    basis : str
        Basis identifier.
    acs_column : str
        Column in acs_analysis_{year}.parquet.
    moe_column : str
        ACS 90% margin of error for `acs_column`; "" when absent.
    acs_variable : str
        ACS variable id, e.g. "B25119_002E".
    acs_table : str
        ACS table id, e.g. "B25119".
    universe : str
        Whose income the median describes.
    description : str
        One-line denominator description, for printing.
    fiar_denominator_phrase : str
        Name of the denominator inside a FIAR formula string, e.g. "tract
        median household income".
    rescue_from_brackets : bool
        Whether the vintage rescue may re-derive this median by
        interpolating the B19001 brackets. False means no vintage rescue at
        all: the only other estimator, the area-weighted average of
        successor medians, is withdrawn because the median is not linear,
        the asymmetry that confounds a cross-basis comparison (see 09e).
        rescue_vintage_tracts raises for such a basis.
    raw_filename_tmpl : str
        Raw pre-06 ACS parquet of the basis.
    income_basis_value : str
        Exact string 07 writes into the income_basis column, so a consumer
        can assert against it.
    """

    __slots__ = ("basis", "acs_column", "moe_column", "acs_variable", "acs_table",
                 "universe", "description", "rescue_from_brackets",
                 "raw_filename_tmpl", "income_basis_value",
                 "fiar_denominator_phrase")

    def __init__(self, basis: str, spec: dict) -> None:
        """Read the attributes from a basis specification.

        Parameters
        ----------
        basis : str
            Basis identifier.
        spec : dict
            Basis entry with acs_column, acs_variable, acs_table, universe,
            description, rescue_from_brackets, raw_filename and
            fiar_denominator_phrase, and optionally moe_column.
        """
        self.basis = basis
        self.acs_column = str(spec["acs_column"])
        self.moe_column = str(spec.get("moe_column", ""))
        self.acs_variable = str(spec["acs_variable"])
        self.acs_table = str(spec["acs_table"])
        self.universe = str(spec["universe"])
        self.description = str(spec["description"])
        self.rescue_from_brackets = bool(spec["rescue_from_brackets"])
        self.raw_filename_tmpl = str(spec["raw_filename"])
        self.fiar_denominator_phrase = str(spec["fiar_denominator_phrase"])
        self.income_basis_value = f"{basis} ({self.acs_variable})"

    def __repr__(self) -> str:                       # pragma: no cover - debugging aid
        """Return a short representation for debugging.

        Returns
        -------
        str
            Basis and ACS variable.
        """
        return f"BasisSpec({self.basis!r}, {self.acs_variable!r})"


def basis_spec(basis: str, income_definitions: dict) -> BasisSpec:
    """Return the BasisSpec of a basis from 07's INCOME_DEFINITIONS.

    Parameters
    ----------
    basis : str
        Income basis key.
    income_definitions : dict
        07_acs_nfip_match.INCOME_DEFINITIONS, passed in rather than
        imported, because this module imports nothing from the pipeline.
        Call as core.basis_spec(args.income_basis,
        _MATCH.INCOME_DEFINITIONS).

    Returns
    -------
    BasisSpec
        The basis description.

    Raises
    ------
    ValueError
        If `basis` is unknown or its entry lacks a required field, so a
        basis half-added to 07 fails instead of producing a wrong
        denominator column.
    """
    if basis not in income_definitions:
        raise ValueError(
            f"basis_spec: unknown income basis {basis!r}; "
            f"07_acs_nfip_match.INCOME_DEFINITIONS defines "
            f"{sorted(income_definitions)}")
    spec = income_definitions[basis]
    required = ("acs_column", "acs_variable", "acs_table", "universe",
                "description", "rescue_from_brackets", "raw_filename",
                "fiar_denominator_phrase")
    missing = [k for k in required if k not in spec]
    if missing:
        raise ValueError(
            f"basis_spec: 07_acs_nfip_match.INCOME_DEFINITIONS[{basis!r}] is missing "
            f"field(s) {missing}; 09/09b read the basis definition from there and "
            "must not restate it.")
    return BasisSpec(basis, spec)


def basis_spec_from_manifest(block: dict, label: str) -> BasisSpec:
    """Return the BasisSpec a completed run recorded in its manifest.

    Consumers that must not import 07, such as 09d by its own rule, cannot
    call `basis_spec`. The block is not a second source of truth: 09 wrote
    it from 07's INCOME_DEFINITIONS, and it describes the run that produced
    the tables being read.

    Parameters
    ----------
    block : dict
        The manifest's income_basis block.
    label : str
        Name of the reader, used in error messages.

    Returns
    -------
    BasisSpec
        The recorded basis description.

    Raises
    ------
    ValueError
        If `block` is not a dict or lacks a required field.
    """
    if not isinstance(block, dict):
        raise ValueError(
            f"[{label}] income_basis is not a block; the manifest was written by a "
            "version of 09 that did not record the basis. Re-run 09 so the "
            "denominator is recorded.")
    field_map = {
        "acs_column": "acs_column", "acs_variable": "acs_variable",
        "acs_table": "acs_table", "universe": "universe",
        "description": "description",
        "rescue_from_brackets": "vintage_rescue_from_brackets",
        "fiar_denominator_phrase": "fiar_denominator_phrase",
    }
    missing = [k for k in ("basis", *field_map.values()) if k not in block]
    if missing:
        raise ValueError(
            f"[{label}] manifest income_basis block is missing {missing}; re-run 09.")
    spec = {target: block[source] for target, source in field_map.items()}
    spec["raw_filename"] = block.get("raw_filename", "")
    return BasisSpec(str(block["basis"]), spec)


def sample_definition(spec: BasisSpec, *, min_policies: int, in_force_mode: str,
                      snapshot_month_day: str, exclude_cancelled: bool,
                      rescue_clause: str = ("(cross-year retention: a tract is kept if it "
                                            "clears the floor in any analysis year)")) -> str:
    """Return the SQ1 sample definition, the one text 09 and 09d both write.

    The text names the counting unit, because the same floor means
    different things under the two in-force modes: policies in force, or
    that many policy terms (roughly half as many continuously insured
    households).

    Parameters
    ----------
    spec : BasisSpec
        Income basis.
    min_policies : int
        Policy floor, from the caller's config.
    in_force_mode : str
        "snapshot" or "window". In window mode (retired,
        docs/decisions_sq1.md, D-CU; never used for thesis outputs) the text
        has no counting-unit sentence.
    snapshot_month_day : str
        Snapshot date text.
    exclude_cancelled : bool
        Whether records cancelled on or before the snapshot are excluded.
    rescue_clause : str, optional
        Parenthesis saying how a tract below the floor may still be
        retained; the default is the cross-year retention of 09 and 09d,
        and a single-year caller (09f) passes its own.

    Returns
    -------
    str
        The definition as one string.
    """
    base = (
        f"US census tracts with >= {min_policies} in-force NFIP single-family "
        f"policies {rescue_clause}, "
        f"matched to ACS 5-year {spec.acs_table} {spec.fiar_denominator_phrase}, "
        + ("with retired 2010-vintage tracts reconstructed only where the Census "
           "2020<->2010 relationship file defines a complete exact partition into "
           "available 2020 successors; tracts requiring geographic allocation, or "
           "lacking complete successor data, are excluded"
           if spec.rescue_from_brackets else
           "with retired 2010-vintage tracts excluded rather than reconstructed: "
           "this basis is not reconstructed from its bracket table (B25118), and "
           "the one other estimator, an area-weighted average of successor "
           "medians, is withdrawn"))
    if in_force_mode == "window":
        return base
    cancelled = ("excluding records cancelled on or before that date"
                 if exclude_cancelled
                 else "including records already cancelled on that date")
    return (f"{base}. Counting unit: policies in force at "
            f"{snapshot_month_day} of the analysis year "
            f"(point-in-time snapshot, {cancelled}), so the policy floor is a "
            f"floor on policies in force, not on policy terms")


class BasisPaths:
    """Derive every output path of one run from the basis alone.

    09 and 09b build their output tree from this class, so the primary run
    and its robustness battery cannot disagree about a basis's paths.

    Parameters
    ----------
    basis : str
        Income basis key with an entry in the output-tree table.
    """

    __slots__ = ("basis", "table_root", "primary_dir", "robustness_dir",
                 "diagnostics_dir", "primary_manifest", "robustness_manifest",
                 "primary_log", "robustness_log")

    def __init__(self, basis: str) -> None:
        """Build the paths of a basis's output tree.

        Parameters
        ----------
        basis : str
            Income basis key.

        Raises
        ------
        ValueError
            If the basis has no output tree.
        """
        if basis not in _BASIS_TREE:
            raise ValueError(
                f"basis_paths: no output tree defined for {basis!r}; "
                f"known bases are {sorted(_BASIS_TREE)}")
        tree = _BASIS_TREE[basis]
        root = os.path.join("output", "tables", *tree["table_subdir"])
        self.basis = basis
        self.table_root = root
        self.primary_dir = os.path.join(root, "primary")
        self.robustness_dir = os.path.join(root, "robustness")
        self.diagnostics_dir = os.path.join(root, "diagnostics")
        # Each manifest sits with the tables it describes.
        self.primary_manifest = os.path.join(self.primary_dir, core_io.SQ1_PRIMARY_MANIFEST)
        self.robustness_manifest = os.path.join(self.robustness_dir,
                                                core_io.SQ1_ROBUSTNESS_MANIFEST)
        self.primary_log = os.path.join("output", "logs", tree["primary_log"])
        self.robustness_log = os.path.join("output", "logs", tree["robustness_log"])

    def __repr__(self) -> str:                       # pragma: no cover - debugging aid
        """Return a short representation for debugging.

        Returns
        -------
        str
            Basis and table root.
        """
        return f"BasisPaths({self.basis!r} -> {self.table_root!r})"


def basis_paths(basis: str) -> BasisPaths:
    """Return the output tree of a basis.

    Parameters
    ----------
    basis : str
        Income basis key.

    Returns
    -------
    BasisPaths
        Paths under output/tables/sq1/ for B19013 and under
        output/tables/sq1/owner_income_B25119/ for the owner basis: the
        primary, robustness and diagnostics directories, manifests and logs.
    """
    return BasisPaths(basis)


def assert_frame_basis(df: pd.DataFrame, expected: BasisSpec, label: str) -> None:
    """Check that every row of a frame carries the expected income basis.

    A consumer that reads a fiar_tract file by path is one renamed file away
    from computing its analysis on the wrong denominator, and nothing in the
    numbers would look wrong; the check makes that a named failure.

    Parameters
    ----------
    df : pandas.DataFrame
        Frame with an income_basis column.
    expected : BasisSpec
        Basis the run was invoked with.
    label : str
        Name of the frame, used in error messages.

    Raises
    ------
    ValueError
        If the column is missing or holds any other basis.
    """
    if "income_basis" not in df.columns:
        raise ValueError(
            f"[{label}] frame carries no income_basis column; it was produced by a "
            "version of 07_acs_nfip_match.py that did not record the basis. Re-run 07 "
            "so the denominator of the analysis sample is recorded rather than assumed.")
    found = set(df["income_basis"].dropna().unique())
    if found != {expected.income_basis_value}:
        raise ValueError(
            f"INCOME-BASIS MISMATCH in [{label}]: the frame was built on "
            f"{sorted(found)}, but this run is configured for "
            f"{expected.income_basis_value!r} ({expected.description}). Refusing to "
            "compute an analysis on a denominator it was not invoked with.")


# =============================================================
# 4  FIAR CALCULATION
# =============================================================

def compute_fiar_ratios(
    df_matched: pd.DataFrame,
    bracket_midpoints: dict[str, float] | None = None,
) -> pd.DataFrame:
    """Add the FIAR ratios to a matched tract frame.

    This is the canonical FIAR calculation::

        FIAR_median = median_premium / median_hh_income      (CBO analog)
        FIAR_mean   = mean_premium   / median_hh_income      (Choi analog)
        FIAR_<k>    = mean_premium   / midpoint_k            (B19001 brackets)

    The two headline ratios share the denominator, the ACS median the run's
    income basis selects, and differ only in the premium statistic. No
    stage reads the bracket ratios; they remain in the fiar_tract schema.

    Parameters
    ----------
    df_matched : pandas.DataFrame
        Matched tract frame from 07_acs_nfip_match.py with median_premium,
        mean_premium and median_hh_income.
    bracket_midpoints : dict or None, optional
        B19001 bracket column -> dollar midpoint; no FIAR_k columns when
        None.

    Returns
    -------
    pandas.DataFrame
        A copy of `df_matched` with the FIAR columns appended.

    Raises
    ------
    ValueError
        If a required column is missing.
    """
    required = {"median_premium", "mean_premium", "median_hh_income"}
    missing = required - set(df_matched.columns)
    if missing:
        raise ValueError(f"compute_fiar_ratios: missing required column(s) {sorted(missing)}")

    df = df_matched.copy()
    df[FIAR_DEF_CBO]  = df["median_premium"] / df["median_hh_income"]
    df[FIAR_DEF_MEAN] = df["mean_premium"]   / df["median_hh_income"]
    for col, midpoint in (bracket_midpoints or {}).items():
        df[f"FIAR_{col}"] = df["mean_premium"] / midpoint
    return df


# =============================================================
# 5  WEIGHTED ESTIMANDS  (one algorithm, used for both weightings)
# =============================================================

# The algorithm is core_stats.weighted_quantiles, which SQ2 also uses; this
# section holds the SQ1 vocabulary built on it.


def equal_weights(n: int) -> np.ndarray:
    """Return unit weights for the equal-tract-weighting estimand.

    Call sites read core_stats.weighted_quantiles(v, equal_weights(len(v)),
    qs), so the estimand is visible.

    Parameters
    ----------
    n : int
        Number of observations.

    Returns
    -------
    numpy.ndarray
        Array of n ones.
    """
    return np.ones(int(n), dtype=float)


def equal_weighted_median(values: np.ndarray) -> float:
    """Return the median across tracts, every tract weighted equally.

    It is the aggregate of H1 and of every SQ1 comparison with CBO (2017).
    Box 3 (p. 20) of CBO (2017) records a policy weighting, but for a
    different quantity, the comparison of NFIP household income with all
    single-family households. The premium-to-income ratio, the source of
    the 0.8% figure, is described as computed per tract with no weighting
    stated. See CBO_AGGREGATION_JUSTIFICATION.

    Parameters
    ----------
    values : numpy.ndarray
        One value per tract.

    Returns
    -------
    float
        The median, interpolated as core_stats.weighted_quantiles does.
    """
    return core_stats.weighted_quantiles(values, equal_weights(len(values)), [50])[0]


def weighted_share_above(
    values: np.ndarray,
    weights: np.ndarray,
    threshold: float,
) -> float:
    """Return the weighted share of observations strictly above a threshold.

    The valid-observation rule is that of weighted_quantiles(); with unit
    weights the result is the plain share of tracts.

    Parameters
    ----------
    values : numpy.ndarray
        Values; non-finite ones are dropped.
    weights : numpy.ndarray
        Weights aligned with `values`; non-positive ones are dropped.
    threshold : float
        Threshold as a ratio.

    Returns
    -------
    float
        Share in [0, 1]; NaN when no positive weight is left.
    """
    values  = np.asarray(values,  dtype=float)
    weights = np.asarray(weights, dtype=float)
    valid = np.isfinite(values) & np.isfinite(weights) & (weights > 0)
    v, w = values[valid], weights[valid]
    if w.sum() <= 0:
        return float("nan")
    return float(w[v > threshold].sum() / w.sum())


def weighted_share_within(
    values: np.ndarray,
    weights: np.ndarray,
    low: float,
    high: float,
) -> float:
    """Return the weighted share of observations in a closed interval.

    The valid-observation rule is that of weighted_quantiles(); with unit
    weights the result is the plain share of tracts. The interval is closed
    at both ends, unlike the strict `weighted_share_above`; on a continuous
    ratio the difference is immaterial, but a reader comparing the two
    shares should know the conventions differ.

    Parameters
    ----------
    values : numpy.ndarray
        Values; non-finite ones are dropped.
    weights : numpy.ndarray
        Weights aligned with `values`; non-positive ones are dropped.
    low : float
        Lower bound.
    high : float
        Upper bound.

    Returns
    -------
    float
        Share in [0, 1]; NaN when no positive weight is left.

    Raises
    ------
    ValueError
        If `high` < `low`.
    """
    if not (high >= low):
        raise ValueError(
            f"weighted_share_within: high ({high}) must be >= low ({low})")
    values  = np.asarray(values,  dtype=float)
    weights = np.asarray(weights, dtype=float)
    valid = np.isfinite(values) & np.isfinite(weights) & (weights > 0)
    v, w = values[valid], weights[valid]
    if w.sum() <= 0:
        return float("nan")
    return float(w[(v >= low) & (v <= high)].sum() / w.sum())


def central_mass_percentiles(share: float = CENTRAL_MASS_SHARE) -> tuple[float, float]:
    """Return the percentile levels that bracket a central share.

    Equal tails are a choice: the interval splits the excluded mass evenly,
    which on a skewed distribution is not the shortest interval holding
    the share.

    Parameters
    ----------
    share : float, default CENTRAL_MASS_SHARE
        Central mass, in (0, 1).

    Returns
    -------
    tuple of float
        Lower and upper percentile in percent, the unit weighted_quantiles
        expects; share = 2/3 gives (16.667, 83.333).

    Raises
    ------
    ValueError
        If `share` is not in (0, 1).
    """
    if not 0.0 < share < 1.0:
        raise ValueError(f"central_mass_percentiles: share must be in (0, 1), got {share}")
    tail = (1.0 - share) / 2.0
    return (100.0 * tail, 100.0 * (1.0 - tail))


def central_interval(
    values: np.ndarray,
    weights: np.ndarray,
    share: float = CENTRAL_MASS_SHARE,
) -> tuple[float, float]:
    """Return the interval holding the central share of the distribution.

    This is the inverse view of `weighted_share_within`, which fixes the
    range and returns the share.

    Parameters
    ----------
    values : numpy.ndarray
        Values.
    weights : numpy.ndarray
        Weights aligned with `values`.
    share : float, default CENTRAL_MASS_SHARE
        Central mass, in (0, 1).

    Returns
    -------
    tuple of float
        Lower and upper bound, equal-tailed.
    """
    lo_q, hi_q = central_mass_percentiles(share)
    lo, hi = core_stats.weighted_quantiles(values, weights, [lo_q, hi_q])
    return (float(lo), float(hi))


# =============================================================
# 6  DISTRIBUTION SUMMARY
# =============================================================

def share_above_key(threshold: float) -> str:
    """Return the key of the exceedance share for a threshold.

    The producer and every consumer build the key with this function, so
    changing BURDEN_THRESHOLDS cannot leave a reporter indexing a missing
    key.

    Parameters
    ----------
    threshold : float
        FIAR threshold as a ratio.

    Returns
    -------
    str
        Key under which distribution_stats() stores the share.
    """
    return f"share_above_{threshold:g}"


def share_above_keys(thresholds: Sequence[float] = BURDEN_THRESHOLDS) -> list[str]:
    """Return every exceedance-share key in threshold order.

    Parameters
    ----------
    thresholds : sequence of float, default BURDEN_THRESHOLDS
        FIAR thresholds as ratios.

    Returns
    -------
    list of str
        The keys distribution_stats() writes.
    """
    return [share_above_key(t) for t in thresholds]


def distribution_stats(
    values: np.ndarray,
    weights: np.ndarray,
    percentiles: Sequence[int] = DISTRIBUTION_PERCENTILES,
    thresholds: Sequence[float] = BURDEN_THRESHOLDS,
) -> dict[str, float]:
    """Summarise the distribution for one definition and weighting.

    Values are decimal ratios (0.0095 = 0.95% of household income), never
    percentages; only the print layer converts, so a percent value cannot
    be mistaken for a ratio in a machine-readable output.

    Parameters
    ----------
    values : numpy.ndarray
        FIAR values.
    weights : numpy.ndarray
        Weights aligned with `values`.
    percentiles : sequence of int, default DISTRIBUTION_PERCENTILES
        Percentile levels in percent.
    thresholds : sequence of float, default BURDEN_THRESHOLDS
        Thresholds of the exceedance shares.

    Returns
    -------
    dict
        P{q} for each percentile, iqr, p90_p50, p95_p50, the share_above
        keys, n_obs and sum_weights.
    """
    values  = np.asarray(values,  dtype=float)
    weights = np.asarray(weights, dtype=float)

    qs   = list(percentiles)
    vals = core_stats.weighted_quantiles(values, weights, qs)
    out: dict[str, float] = {f"P{q}": v for q, v in zip(qs, vals, strict=True)}

    p25 = out.get("P25", float("nan"))
    p50 = out.get("P50", float("nan"))
    p75 = out.get("P75", float("nan"))
    p90 = out.get("P90", float("nan"))
    p95 = out.get("P95", float("nan"))

    out["iqr"]     = p75 - p25
    out["p90_p50"] = p90 / p50 if p50 else float("nan")
    out["p95_p50"] = p95 / p50 if p50 else float("nan")

    for t in thresholds:
        out[share_above_key(t)] = weighted_share_above(values, weights, t)

    valid = np.isfinite(values) & np.isfinite(weights) & (weights > 0)
    out["n_obs"]       = float(valid.sum())
    out["sum_weights"] = float(weights[valid].sum())
    return out


# =============================================================
# 7  COUNTY-BLOCK BOOTSTRAP
# =============================================================

def county_codes(fips11: pd.Series | np.ndarray) -> np.ndarray:
    """Return the 5-digit county FIPS of each 11-digit tract FIPS.

    The county is the bootstrap clustering unit: NFIP premiums are set by
    flood zone, rate class and WYO carrier, all strongly correlated within a
    county, so tracts are not independent draws.

    Parameters
    ----------
    fips11 : pandas.Series or numpy.ndarray
        Tract FIPS codes; zero-padded to 11 digits.

    Returns
    -------
    numpy.ndarray
        County codes.

    Raises
    ------
    ValueError
        If a code is not 11 digits after padding.
    """
    s = pd.Series(fips11).astype(str).str.zfill(11)
    bad = s[~s.str.fullmatch(r"\d{11}")]
    if len(bad):
        raise ValueError(
            f"county_codes: {len(bad)} FIPS code(s) are not 11 digits, "
            f"e.g. {bad.iloc[0]!r}")
    return s.str[:5].to_numpy()


def county_block_bootstrap(
    counties: np.ndarray,
    statistic: Callable[[np.ndarray], float | tuple[float, ...]],
    n_boot: int,
    seed: int,
) -> np.ndarray:
    """Resample whole counties with replacement and recompute a statistic.

    Every tract of a drawn county enters the replicate together, so the
    within-county correlation of premiums is kept and the interval reflects
    the number of counties, not of tracts. An i.i.d. tract bootstrap gives
    an interval that is too narrow on this data.

    Parameters
    ----------
    counties : numpy.ndarray
        County code per observation, aligned with the data the statistic
        indexes into.
    statistic : callable
        Takes an integer index array (positions into the original arrays)
        and returns a float or a tuple of floats.
    n_boot : int
        Number of replicates.
    seed : int
        Seed of np.random.default_rng.

    Returns
    -------
    numpy.ndarray
        Shape (n_boot,) for a scalar statistic, else (n_boot, k). Non-finite
        replicates are kept; valid_draws() and percentile_ci() ignore them.

    Raises
    ------
    ValueError
        If `n_boot` < 1 or there are fewer than two counties.
    """
    if n_boot < 1:
        raise ValueError("county_block_bootstrap: n_boot must be >= 1")

    codes, uniq = pd.factorize(pd.Series(counties))
    n_clusters = len(uniq)
    if n_clusters < 2:
        raise ValueError(
            f"county_block_bootstrap: need >= 2 counties to resample, got {n_clusters}")
    index_of_cluster = [np.flatnonzero(codes == c) for c in range(n_clusters)]

    rng = np.random.default_rng(seed)
    out: list = []
    for _ in range(n_boot):
        drawn = rng.integers(0, n_clusters, size=n_clusters)
        idx = np.concatenate([index_of_cluster[c] for c in drawn])
        out.append(statistic(idx))
    return np.asarray(out, dtype=float)


# CPI-U: the values are in data/reference/cpi_u_reference.csv (series ID, basis,
# geography, seasonal adjustment, source, source URL and retrieval date), read
# and validated by core_io.load_cpi_u(); every manifest that deflates records the
# file's SHA-256. The arithmetic is core_stats.deflate_to().


def spearman_rho(x: np.ndarray, y: np.ndarray) -> float:
    """Return the Spearman rank correlation with average ties.

    This is the canonical implementation (used by 09e), so no two rank
    correlations with different tie handling get compared as one statistic.

    Parameters
    ----------
    x : numpy.ndarray
        First variable.
    y : numpy.ndarray
        Second variable, aligned with `x`.

    Returns
    -------
    float
        Pearson correlation of the pandas ranks over pairs where both are
        finite; NaN with fewer than three pairs or constant ranks.
    """
    valid = np.isfinite(x) & np.isfinite(y)
    if valid.sum() < 3:
        return float("nan")
    rx = pd.Series(x[valid]).rank().to_numpy()
    ry = pd.Series(y[valid]).rank().to_numpy()
    if rx.std() == 0 or ry.std() == 0:
        return float("nan")
    return float(np.corrcoef(rx, ry)[0, 1])


def valid_draws(boot: np.ndarray) -> int:
    """Count the bootstrap replicates with a finite value.

    Every inferential output of 09, 09b, 09d and 09e reports the count, so
    a degenerate bootstrap is visible.

    Parameters
    ----------
    boot : numpy.ndarray
        Replicates, shape (n_boot,) or (n_boot, k).

    Returns
    -------
    int
        Number of replicates whose values are all finite.
    """
    b = np.asarray(boot, dtype=float)
    if b.ndim == 1:
        return int(np.isfinite(b).sum())
    return int(np.isfinite(b).all(axis=1).sum())


def percentile_ci(boot: np.ndarray, level: float = 95.0) -> tuple[float, float]:
    """Return a percentile bootstrap interval, ignoring non-finite draws.

    Parameters
    ----------
    boot : numpy.ndarray
        Bootstrap draws of one statistic.
    level : float, default 95.0
        Confidence level in percent.

    Returns
    -------
    tuple of float
        The (100 - level) / 2 and 100 - (100 - level) / 2 percentiles of
        the finite draws; (NaN, NaN) when none is left.
    """
    b = np.asarray(boot, dtype=float)
    b = b[np.isfinite(b)]
    if b.size == 0:
        return (float("nan"), float("nan"))
    alpha = (100.0 - level) / 2.0
    lo, hi = np.percentile(b, [alpha, 100.0 - alpha])
    return (float(lo), float(hi))


# =============================================================
# 8  BENCHMARK COMPARISON AND THE H1 VERDICT
# =============================================================

def assert_benchmark_definition(benchmark_id: str, fiar_definition: str) -> None:
    """Check that a benchmark is compared with its own FIAR definition.

    The CBO benchmark is a median-premium construction and the Choi
    benchmark a mean-premium one; comparing either with the other's ratio
    would change the estimand.

    Parameters
    ----------
    benchmark_id : str
        "CBO" or "Choi".
    fiar_definition : str
        FIAR definition about to be compared.

    Raises
    ------
    ValueError
        If the benchmark is unknown or maps to another definition.
    """
    expected = BENCHMARK_DEFINITION.get(benchmark_id)
    if expected is None:
        raise ValueError(f"assert_benchmark_definition: unknown benchmark {benchmark_id!r}")
    if fiar_definition != expected:
        raise ValueError(
            f"Benchmark {benchmark_id!r} maps to {expected!r}, "
            f"but was given {fiar_definition!r}. Refusing to compare a benchmark "
            "against the wrong FIAR definition.")


def benchmark_effect_sizes(estimate: float, benchmark: float) -> dict[str, float]:
    """Return the three difference measures between estimate and benchmark.

    Confusing them is the most common way a burden comparison is
    misreported: "1.00% of income, which is 0.20 percentage points, or 25%,
    above the 0.80% benchmark."

    Parameters
    ----------
    estimate : float
        FIAR estimate as a ratio.
    benchmark : float
        Benchmark as a ratio.

    Returns
    -------
    dict
        Keys absolute_difference (estimate - benchmark in ratio units, e.g.
        0.010 - 0.008 = 0.002), difference_percentage_points (the same in
        percentage points, 0.2 pp) and relative_difference_percent (as a
        percentage of the benchmark, 0.002 / 0.008 = 25%; NaN for a zero
        benchmark).
    """
    abs_diff = float(estimate) - float(benchmark)
    return {
        "absolute_difference": abs_diff,
        "difference_percentage_points": abs_diff * 100.0,
        "relative_difference_percent": (
            100.0 * abs_diff / benchmark if benchmark else float("nan")),
    }


def band_comparison_metrics(
    low: float,
    high: float,
    ref_low: float,
    ref_high: float,
) -> dict[str, float]:
    """Compare a project interval with a reference band.

    None of the measures is a test statistic: the reference band is a
    fixed published range without sampling uncertainty, so a difference is
    described, never a rejected null.

    Parameters
    ----------
    low : float
        Lower bound of the project interval, as a ratio.
    high : float
        Upper bound of the project interval.
    ref_low : float
        Lower bound of the reference band.
    ref_high : float
        Upper bound of the reference band.

    Returns
    -------
    dict
        Keys band_low_shift_pp and band_high_shift_pp (how far each edge moved,
        since a band can stretch at one edge only); band_width_ratio (1.0 =
        same spread); band_midpoint_shift_pp (level, independent of
        spread); band_overlap_coefficient (intersection over union, 1.0 for
        identical and 0.0 for disjoint bands, the one summary a shift and a
        stretch cannot cancel); and the widths and midpoints. "_pp" values
        are percentage points of household income.

    Raises
    ------
    ValueError
        If the reference band is empty.
    """
    width     = float(high) - float(low)
    ref_width = float(ref_high) - float(ref_low)
    if ref_width <= 0:
        raise ValueError(
            f"band_comparison_metrics: reference band [{ref_low}, {ref_high}] is empty")

    mid     = 0.5 * (float(low) + float(high))
    ref_mid = 0.5 * (float(ref_low) + float(ref_high))

    intersection = max(0.0, min(float(high), float(ref_high)) - max(float(low), float(ref_low)))
    union        = max(float(high), float(ref_high)) - min(float(low), float(ref_low))

    return {
        "band_low_shift_pp":  100.0 * (float(low) - float(ref_low)),
        "band_high_shift_pp": 100.0 * (float(high) - float(ref_high)),
        "band_width": width,
        "reference_band_width": ref_width,
        "band_width_ratio": width / ref_width,
        "band_midpoint": mid,
        "reference_band_midpoint": ref_mid,
        "band_midpoint_shift_pp": 100.0 * (mid - ref_mid),
        "band_overlap_coefficient": (intersection / union if union > 0 else float("nan")),
    }


def benchmark_inside_ci(ci_lo: float, ci_hi: float, benchmark: float) -> bool:
    """Check whether the fixed benchmark lies inside the estimate's interval.

    Parameters
    ----------
    ci_lo : float
        Lower bound of the interval, as a ratio.
    ci_hi : float
        Upper bound of the interval.
    benchmark : float
        Published value, without uncertainty of its own.

    Returns
    -------
    bool
        True when ci_lo <= benchmark <= ci_hi.
    """
    return bool(ci_lo <= benchmark <= ci_hi)


def benchmark_direction(estimate: float, benchmark: float) -> str:
    """Return the direction of the point estimate relative to the benchmark.

    Parameters
    ----------
    estimate : float
        FIAR estimate as a ratio.
    benchmark : float
        Benchmark as a ratio.

    Returns
    -------
    str
        "above", "below" or "equal"; it says nothing about whether the
        difference exceeds sampling variation.
    """
    if estimate > benchmark:
        return "above"
    if estimate < benchmark:
        return "below"
    return "equal"


def benchmark_inferential_status(ci_lo: float, ci_hi: float, benchmark: float) -> str:
    """Return the reading of the interval against the fixed benchmark.

    The benchmark is a fixed constant because CBO publishes no sampling
    uncertainty for it, so the interval covers only this study's sampling
    uncertainty; an uncertain benchmark would widen the comparison further.
    Every output carrying one of these strings states this limitation.

    Parameters
    ----------
    ci_lo : float
        Lower bound of the estimate's 95 % interval, as a ratio.
    ci_hi : float
        Upper bound of the interval.
    benchmark : float
        Fixed published value.

    Returns
    -------
    str
        One of three sentences, the one every SQ1 table writes, or a fourth
        that says no valid interval exists when either bound is not finite.
    """
    if not np.isfinite(ci_lo) or not np.isfinite(ci_hi):
        return "no valid 95 % CI; the benchmark cannot be placed against it"
    if benchmark < ci_lo:
        return "estimate above benchmark; benchmark outside the 95 % CI"
    if benchmark > ci_hi:
        return "estimate below benchmark; benchmark outside the 95 % CI"
    return ("benchmark inside the 95 % CI; departure not distinguishable from sampling "
            "variation")


def benchmark_verdict_directional(
    ci_lo: float,
    ci_hi: float,
    benchmark: float,
) -> str:
    """Return the per-benchmark verdict under the directional H1.

    H1: fully implemented risk-based pricing is associated with a FIAR
    above the pre-reform CBO benchmark.

    Parameters
    ----------
    ci_lo : float
        Lower bound of the 95% interval.
    ci_hi : float
        Upper bound of the 95% interval.
    benchmark : float
        Benchmark as a ratio.

    Returns
    -------
    str
        The verdict by the interval rule (no p-value)::

            benchmark below the CI lower bound -> "supported"
                (a one-sided test at the 2.5% level in the hypothesised
                direction)
            benchmark above the CI upper bound -> "contradicted"
                (the estimate is significantly below the benchmark, the
                opposite of H1; never reported as "not supported")
            benchmark inside the interval      -> "not supported"
            no finite interval                 -> "inconclusive (no valid
                                                  interval)"
    """
    if not np.isfinite(ci_lo) or not np.isfinite(ci_hi):
        return "inconclusive (no valid interval)"
    if benchmark < ci_lo:
        return "supported"
    if benchmark > ci_hi:
        return "contradicted"
    return "not supported"


def h1_overall_verdict(
    cbo_verdict: str,
    cbo_comparability: str,
) -> str:
    """Return the single overall H1 verdict.

    CBO (2017) is the only benchmark that decides it.

    Parameters
    ----------
    cbo_verdict : str
        Verdict of `benchmark_verdict_directional` for CBO.
    cbo_comparability : str
        Comparability status of the CBO comparison.

    Returns
    -------
    str
        "H1 supported", one of two "H1 not supported" forms, or a note that
        no formal conclusion is available, either because comparability is
        only approximate (`COMPARABILITY_APPROX` or
        `COMPARABILITY_APPROX_OPERATIONAL`) or because the CBO verdict has no
        valid interval.
    """
    if cbo_comparability in (COMPARABILITY_APPROX, COMPARABILITY_APPROX_OPERATIONAL):
        return ("formal conclusion unavailable: benchmark comparability "
                "insufficient for the primary benchmark")
    if cbo_verdict.startswith("inconclusive"):
        return ("formal conclusion unavailable: no valid interval for the "
                "primary benchmark")
    if cbo_verdict == "supported":
        return "H1 supported"
    if cbo_verdict == "contradicted":
        return "H1 not supported: the estimate is significantly below the primary benchmark"
    return "H1 not supported"


def format_pct(x: float, dp: int = 2) -> str:
    """Format a ratio as a percent string for the console.

    The string is for display only; no artefact column is built from it.

    Parameters
    ----------
    x : float
        A fraction, not an already-scaled percentage; the function
        multiplies by 100.
    dp : int, default 2
        Decimal places.

    Returns
    -------
    str
        E.g. "0.95%"; "n/a" for a non-finite value, so the display does not
        claim a quantity the computation lacks.
    """
    return "n/a" if not np.isfinite(x) else f"{100 * x:.{dp}f}%"


# =============================================================
# 9  NARRATIVE WORDING GUARDS
# =============================================================
# The thesis-facing strings 09 and 09d generate (conclusions, interpretations,
# summary rows) are screened against these lists before they are written, so
# the wording rule is enforced on every generated string.

# Never permitted, in any form. Two families:
#   - causal claims: nothing in this design identifies a counterfactual, so the
#     outputs may say the post-reform measure is higher than a historical
#     reference, never that RR 2.0 raised it.
#   - normative threshold claims: the 1% value is a number a single study
#     reported and used as its own high/low split. It is not a validated welfare
#     threshold and may never be presented as one.
PROHIBITED_ALWAYS: tuple[str, ...] = (
    "universal affordability threshold",
    "verified 1% affordability threshold",
    "verified affordability threshold",
    "objectively unaffordable",
    "proves that 1% is unaffordable",
    "proves 1% is unaffordable",
    "rr 2.0 caused",
    "rr2.0 caused",
    "rr 2.0 raised",
    "rr 2.0 increased",
    "rr2.0 increased",
    "caused the difference",
    "caused an increase",
    "raised fiar",
    "h1 supported by choi",
    "unable to afford insurance",
    "cannot afford insurance",
)

# Permitted when any negation appears within _NEGATION_WINDOW characters before
# the phrase ("not an exact replication"), because the appendix has to be able
# to say that it is not a replication. The screen does not check that the
# negation qualifies the phrase itself.
PROHIBITED_UNLESS_NEGATED: tuple[str, ...] = (
    "exact replication",
    "exact choi replication",
    "replication of choi",
    "replicates choi",
    "same aggregation as choi",
)

_NEGATIONS: tuple[str, ...] = (
    "not ", "never", "no ", "nothing", "cannot", "rather than", "instead of",
    "without claiming", "does not", "is not", "are not",
)

# How far back a negation may sit and still be read as qualifying the phrase.
_NEGATION_WINDOW: int = 200


def find_prohibited_wording(text: str) -> list[str]:
    """Return every prohibited phrase found in a text.

    The match is case-insensitive. A PROHIBITED_UNLESS_NEGATED phrase counts
    only when no negation appears in the _NEGATION_WINDOW characters before
    it. The function returns rather than raises, so a caller can collect
    violations across many strings.

    Parameters
    ----------
    text : str
        Text to screen.

    Returns
    -------
    list of str
        The phrases found; empty when the text is clean.
    """
    low = str(text).lower()
    hits: list[str] = []

    for phrase in PROHIBITED_ALWAYS:
        if phrase in low:
            hits.append(phrase)

    for phrase in PROHIBITED_UNLESS_NEGATED:
        start = low.find(phrase)
        while start != -1:
            window = low[max(0, start - _NEGATION_WINDOW):start]
            if not any(neg in window for neg in _NEGATIONS):
                hits.append(f"{phrase} (unqualified)")
            start = low.find(phrase, start + 1)

    return hits


def assert_no_prohibited_wording(text: str, label: str) -> None:
    """Check that a generated narrative string has no prohibited wording.

    The appendix and the primary analysis call it on every thesis-facing
    string, so a violation stops the run instead of reaching the thesis.

    Parameters
    ----------
    text : str
        Generated string.
    label : str
        Name of the string, used in the error message.

    Raises
    ------
    ValueError
        If `find_prohibited_wording` finds a phrase.
    """
    hits = find_prohibited_wording(text)
    if hits:
        raise ValueError(
            f"[{label}] generated wording contains prohibited phrase(s) {hits}. "
            f"Offending text: {str(text)[:300]!r}")


# =============================================================
# 10  VALIDATION  (fail loudly)
# =============================================================

def validate_fiar_frame(df: pd.DataFrame, label: str) -> None:
    """Check the structural invariants of a FIAR tract frame.

    Parameters
    ----------
    df : pandas.DataFrame
        A fiar_tract frame.
    label : str
        Name of the frame, used in error messages.

    Raises
    ------
    ValueError
        On the first violated invariant, with a specific message.

    Notes
    -----
    The shared schema every fiar_tract_{basis}_{year}.parquet carries::

        fips11                  11-digit tract FIPS, unique, zero-padded
        n_policies              the policy weight, positive (counting_unit
                                says what one record is)
        median_hh_income        the FIAR denominator, positive, the ACS
                                median the run's income basis selected
        FIAR_median, FIAR_mean  the two ratios, non-negative where finite
        income_basis            the denominator's ACS median, as
                                "<basis> (<acs_variable>)"
        income_vintage_rescued  whether the income was imputed by the
                                vintage rescue; the imputation is
                                basis-dependent and biased for a basis
                                not reconstructed from brackets, so a cross-basis
                                analysis must be able to exclude these
                                tracts (09e)
        counting_unit           what one n_policies record counts (checked
                                by 09 at build time, not here)

    A frame without income_basis or income_vintage_rescued is rejected,
    because that provenance cannot be reconstructed downstream without
    redoing 07's join.
    """
    required = ["fips11", "n_policies", "median_hh_income",
                FIAR_DEF_CBO, FIAR_DEF_MEAN,
                "income_basis", "income_vintage_rescued"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(
            f"[{label}] missing required column(s): {missing}. A frame without "
            "income_basis / income_vintage_rescued was produced by a version of "
            "07_acs_nfip_match.py that did not record them; re-run 07 and 09 rather "
            "than reconstructing the provenance downstream.")

    fips = df["fips11"].astype(str)
    if (fips.str.len() != 11).any():
        n_bad = int((fips.str.len() != 11).sum())
        raise ValueError(f"[{label}] {n_bad} tract FIPS code(s) are not 11 digits")
    if fips.duplicated().any():
        n_dup = int(fips.duplicated().sum())
        raise ValueError(f"[{label}] {n_dup} duplicated tract FIPS code(s)")

    if (df["median_hh_income"] <= 0).any():
        n_bad = int((df["median_hh_income"] <= 0).sum())
        raise ValueError(f"[{label}] {n_bad} tract(s) with non-positive median household income")
    if (df["n_policies"] <= 0).any():
        n_bad = int((df["n_policies"] <= 0).sum())
        raise ValueError(f"[{label}] {n_bad} tract(s) with non-positive policy weight")

    for col in ("median_premium", "mean_premium"):
        if col in df.columns:
            bad = ~np.isfinite(df[col].to_numpy(dtype=float)) | (df[col] < 0)
            if bad.any():
                raise ValueError(f"[{label}] {int(bad.sum())} tract(s) with negative or non-finite "
                                 f"{col}")

    for col in (FIAR_DEF_CBO, FIAR_DEF_MEAN):
        v = df[col].to_numpy(dtype=float)
        if (v[np.isfinite(v)] < 0).any():
            raise ValueError(f"[{label}] negative {col} value(s)")


def reconcile_counts(
    n_tracts: int,
    n_policies: int,
    df: pd.DataFrame,
    label: str,
) -> None:
    """Check that a reported tract and policy count match their frame.

    This catches a table whose n_policies comes from a different sample
    than its n_tracts.

    Parameters
    ----------
    n_tracts : int
        Reported number of tracts.
    n_policies : int
        Reported number of policies.
    df : pandas.DataFrame
        Frame the counts describe.
    label : str
        Name of the table, used in error messages.

    Raises
    ------
    ValueError
        If either count differs from the frame.
    """
    if len(df) != n_tracts:
        raise ValueError(
            f"[{label}] reported n_tracts={n_tracts:,} but frame has {len(df):,} rows")
    actual = int(df["n_policies"].sum())
    if actual != n_policies:
        raise ValueError(
            f"[{label}] reported n_policies={n_policies:,} but frame sums to {actual:,}")


# =============================================================
# 11  RR 2.0 IMPLEMENTATION AUDIT
# =============================================================

def rr2_audit(df: pd.DataFrame, year: int, sample_label: str) -> dict[str, object]:
    """Measure how completely RR 2.0 is implemented in a retained sample.

    Parameters
    ----------
    df : pandas.DataFrame
        Tract frame with share_RR2, the per-tract share of in-force
        policies rated under RR 2.0 (rateMethod == 'RatingEngine'; see
        07_acs_nfip_match.py), and n_policies.
    year : int
        Analysis year, recorded.
    sample_label : str
        Name of the sample, recorded.

    Returns
    -------
    dict
        Flat record for an audit table: policy counts and shares rated
        and not rated under RR 2.0, tracts with missing or partial RR 2.0
        information, and the min, quartiles and max of the tract shares.
        The count of tracts with missing information is a constant check: it
        is always 0, because a missing share raises.

    Raises
    ------
    ValueError
        If the frame has no share_RR2 column, or if any share_RR2 is not
        finite.

    Notes
    -----
    The policy-weighted share is the headline, because "fully implemented"
    has to mean the share of the sample's policies. A low share never
    raises: whether a year may be called fully implemented is a reporting
    judgement, not a data-integrity check. A missing share does raise,
    because the policy counts are sums over every tract and one missing
    value would leave them undefined. 07 builds share_RR2 as the RR 2.0
    count divided by the count of all policies of the tract, so it is never
    missing in a valid frame.
    """
    if "share_RR2" not in df.columns:
        raise ValueError("rr2_audit: frame has no share_RR2 column")

    share = df["share_RR2"].to_numpy(dtype=float)
    if not np.isfinite(share).all():
        raise ValueError(
            f"rr2_audit: {int((~np.isfinite(share)).sum())} tract(s) have a "
            "non-finite share_RR2; the policy counts would be undefined")
    w     = df["n_policies"].to_numpy(dtype=float)
    n_pol = float(w.sum())

    pol_rr2     = float((share * w).sum())
    pol_non_rr2 = n_pol - pol_rr2
    missing     = int((~np.isfinite(share)).sum())

    return {
        "year": year,
        "sample": sample_label,
        "n_tracts": int(len(df)),
        "n_policies": int(round(n_pol)),
        "n_policies_rr2": int(round(pol_rr2)),
        "n_policies_not_rr2": int(round(pol_non_rr2)),
        "share_policies_rr2": pol_rr2 / n_pol if n_pol else float("nan"),
        "share_policies_not_rr2": pol_non_rr2 / n_pol if n_pol else float("nan"),
        "n_tracts_missing_rr2_info": missing,
        "n_tracts_with_any_non_rr2": int((share < 1.0).sum()),
        "tract_share_rr2_min":  float(np.nanmin(share)) if len(share) else float("nan"),
        "tract_share_rr2_p25":  float(np.nanpercentile(share, 25)) if len(share) else float("nan"),
        "tract_share_rr2_p50":  float(np.nanpercentile(share, 50)) if len(share) else float("nan"),
        "tract_share_rr2_p75":  float(np.nanpercentile(share, 75)) if len(share) else float("nan"),
        "tract_share_rr2_max":  float(np.nanmax(share)) if len(share) else float("nan"),
    }


def rr2_year_description(audit: dict[str, object], threshold: float = 0.999) -> str:
    """Return the phrase that describes a year, from its measured RR 2.0 share.

    Parameters
    ----------
    audit : dict
        Record from `rr2_audit`.
    threshold : float, default 0.999
        Policy-weighted RR 2.0 share a year needs to be called fully
        implemented.

    Returns
    -------
    str
        "post-RR 2.0 (fully implemented: ...)" when the share reaches the
        threshold, else "RR 2.0 transition year (...)"; the measured share
        is embedded, so the label cannot drift from the data.
    """
    share = float(audit["share_policies_rr2"])  # type: ignore[arg-type]
    if share >= threshold:
        return f"post-RR 2.0 (fully implemented: {100 * share:.4f}% of policies RR 2.0-rated)"
    return f"RR 2.0 transition year ({100 * share:.2f}% of policies RR 2.0-rated)"


