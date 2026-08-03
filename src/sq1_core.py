"""
SQ1_CORE.PY — pure, side-effect-free helpers shared by the SQ1 scripts
============================================================================
This module is the SINGLE canonical definition of

  * the FIAR formulas                          (compute_fiar_ratios)
  * the distribution summary                   (distribution_stats)
  * the county-block bootstrap                 (county_block_bootstrap)
  * the benchmark effect sizes and verdicts    (benchmark_effect_sizes, ...)
  * the central-mass / band comparison         (central_interval,
                                                weighted_share_within,
                                                band_comparison_metrics)
  * the literature benchmark constants         (CBO_BENCHMARK, CBO_BENCHMARK_BAND,
                                                CHOI_BENCHMARK)

  * the income-basis spec and output tree  (basis_spec, basis_paths,
                                             assert_frame_basis)
  * the CPI-U deflator ARITHMETIC            (deflate_to; the VALUES are in
                                              data/reference/cpi_u_reference.csv
                                              and are read by core_io.load_cpi_u)

The provenance and dirty-tree machinery used to be here too. It is now in
core_io.py — see the note at the foot of this file.

The weighted-quantile ALGORITHM used to be here too and is now in core_stats.py.
It carries no SQ1 concept and SQ3 needs it, so keeping it here forced an SQ3
stage to import this module. This file imports core_stats and does NOT
re-export weighted_quantiles: a caller that wants it writes
`import core_stats`, so there is exactly one address for it. What stays here is
the SQ1 vocabulary built ON that algorithm — equal_weights, the exceedance and
central-mass shares, and distribution_stats.

used by

  09_SQ1_national.py         primary SQ1 analysis
  09b_SQ1_robustness.py      SQ1 robustness battery
  09c_FIAR_response_link.py  FIAR x coverage-response link
  09d_benchmark_appendix.py   supplementary appendix comparison (mean premium)
  09e_income_basis_comparison.py  income-basis diagnostic
  tests/test_regression_counting_unit.py  (for the literature constants only)

WHY THIS FILE CARRIES NO PIPELINE NUMBER
----------------------------------------
It was called 09_SQ1_core.py until 2026-07-28. The number was wrong twice over.

A number in this project means a POSITION IN THE DATA-DEPENDENCY ORDER: 07 runs
after 06 and before 09 because it consumes what 06 wrote. A shared library has no
such position. It is not a stage, it produces no artefact, and it runs after
nothing — so "09" claimed an ordering fact that does not exist and put a library
in the same namespace as the stages that call it.

The number also had a mechanical cost. "09_SQ1_core" is not a valid Python
identifier, so every consumer had to reach this module through an importlib
spec_from_file_location shim instead of an import statement. Across a 1,500-line
module that defeats static analysis, type checking and editor navigation: nothing
can follow a call back to its definition through a file-path load, so no checker
ever verified that a caller and this file agreed about a signature. Five copies
of that shim also existed, one per consumer.

Consumers now write `import sq1_core as core`. 07_acs_nfip_match.py keeps both its
number and the shim, and that is correct: it IS a numbered stage with a position
in the ordering, and it is loaded by path precisely because of that number.

IMPORT CONTRACT
---------------
Importing this module MUST NOT print anything, read or write any file, run any
analysis, or mutate global state. Since the provenance helpers moved to
core_io.py, EVERY function here is pure with respect to the filesystem and the
console — there is no longer an exception to name.

WHY A SEPARATE MODULE
---------------------
Before this module existed, 09b re-implemented the ACS join and the FIAR ratio
inline, tests/test_fiar.py re-implemented BOTH the FIAR formula and the weighted
quantile locally, and 09/09b each carried their own copy of the benchmark
constants. Those copies could (and did) drift apart. Everything a robustness
check compares against the primary analysis must be computed by the SAME code,
or the comparison measures the code difference rather than the assumption
difference.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Sequence

import numpy as np
import pandas as pd

# The neutral numerical layer. Imported, never re-exported: a caller that wants
# weighted_quantiles imports core_stats itself, so this module cannot become a
# second address for a function that is not its own.
import core_stats

# hashlib, json, platform, subprocess, sys, datetime and timezone left this file
# with the provenance helpers. They are imported by core_io.py, which is where
# the code that needs them now lives.

# =============================================================
# LITERATURE BENCHMARK CONSTANTS
# =============================================================
# These are comparison targets, never inputs to any computation.
#
# CBO (2017): "The National Flood Insurance Program: Financial Soundness and
#   Affordability". Published 2017; the burden figures describe the policies IN
#   EFFECT ON 31 AUGUST 2016, which is the date the comparison carries
#   (CBO_BENCHMARK_DATA_DATE).
#
#   PAGE REFERENCES ARE PER FACT, NOT PER REPORT. Until 2026-07-28 every CBO
#   constant here cited "pp. 19-21" because which printed page carried which
#   figure had not been checked. The author has since read the source and
#   recorded the printed page for each fact, so a reader can now go to one page
#   rather than three. The per-fact source strings below (CBO_SOURCE_*) are the
#   only form in which a page may be quoted; do not reintroduce a range, and do
#   not attach a page to a fact that has none recorded here.
#
#   As recorded in this project, the construction is the tract median premium of
#   primary single-family policies divided by the tract median household income,
#   with tracts equally weighted.
#   PROJECT ANALOG: FIAR_median = median_premium / median_hh_income, aggregated
#   as the equally-weighted median across retained tracts.
#   COMPARABILITY: "close analog". The source IS held and HAS been read, so the
#   universe, the floor and the denominator definition are documented facts (see
#   the Box 3 constants below). The residual gaps that keep this short of a
#   replication are the DENOMINATOR POPULATION (CBO's is households in
#   single-family residences, derived rather than published), the COUNTING UNIT,
#   and the FLOOR. The analysis uses the project's own min-10 sample and never
#   claims to replicate CBO's sample construction.
#
# Choi et al. (2024): "The effect of flood exposure on insurance adoption among
#   US households." Reports a national median homeowner cost burden of 1% and
#   uses that value as a study-specific high/low burden split. The exact national
#   aggregation (equal- vs policy-weighted; mean vs median premium in the
#   numerator) is documented neither in the paper nor in the Zenodo replication
#   package. Correspondence with the authors further established that their
#   design differs structurally from this project's: they focus on non-SFHA
#   policies and use totalInsurancePremium rather than policyCost.
#   PROJECT ANALOG: FIAR_mean = mean_premium / median_hh_income, aggregated as
#   the equally-weighted median across retained tracts.
#   ROLE: APPENDIX-ONLY, consumed exclusively by 09d_benchmark_appendix.py. It is
#   NOT a benchmark of the primary SQ1 analysis, does not appear in any primary
#   table, and cannot influence the H1 verdict (see h1_overall_verdict, which
#   takes only the CBO comparison). Nothing in this project may describe it as
#   an exact replication of Choi, or claim to use "the same aggregation as Choi",
#   or present the 1% value as a universal or normative affordability threshold.
# --- the report, and the per-fact page references -------------------------
CBO_REPORT: str = "CBO (2017), NFIP: Financial Soundness and Affordability"

CBO_SOURCE_MEDIAN: str = f"{CBO_REPORT}, p. 18 (median of the tract ratios)"
CBO_SOURCE_BAND: str = (
    f"{CBO_REPORT}, p. 18 (range holding the central two thirds OF THE RATIOS, "
    f"i.e. of tracts; policies in effect 2016-08-31)")
CBO_SOURCE_RANGE: str = f"{CBO_REPORT}, p. 21 (full range of the tract ratios)"
CBO_SOURCE_BOX3: str = (
    f"{CBO_REPORT}, p. 20, Box 3 (sample construction, universe, data snapshot, "
    f"denominator definition, minimum-policy floor)")
CBO_SOURCE_PREMIUMS: str = (
    f"{CBO_REPORT}, p. 19 (median premiums and coverage by property type; "
    f"geography of the ratio analysis)")
CBO_SOURCE_SUMMARY: str = f"{CBO_REPORT}, p. 2 (report summary)"

CBO_BENCHMARK: float = 0.008      # [*] only change with a new source; p. 18
CHOI_BENCHMARK: float = 0.010     # [*] appendix-only; only change with a new source

# CBO (2017) also reports where the BULK of the distribution sits, not only its
# centre: the central two thirds OF THE RATIOS lie between 0.5% and 1.5% of
# household income (p. 18).
#
# THE UNIT IS TRACTS, NOT HOUSEHOLDS. Until 2026-07-28 this project described the
# reference share as "about 67% of households". The source says two thirds of the
# RATIOS, and a ratio in this analysis is a tract-level quantity — one median
# premium over one median income, per tract — so the reference share is a share
# of TRACTS. The two are not interchangeable: a share of tracts and a share of
# households differ whenever tract size correlates with the ratio, which is
# exactly the correlation an affordability analysis is looking for. Nothing in
# this project may describe this share as a share of households.
#
# That range is a second, DISTRIBUTIONAL point of comparison and is deliberately
# kept apart from CBO_BENCHMARK: the 0.8% median is the only quantity that
# decides H1 (see h1_overall_verdict), while the band supports a descriptive
# statement about SPREAD. A statement about spread is not a test of a hypothesis
# about a central tendency, and nothing computed from this band may be reported
# as one.
CBO_BENCHMARK_BAND: tuple[float, float] = (0.005, 0.015)
# Two thirds OF THE RATIOS = of tracts (p. 18). The unit is asserted in the
# constant's name-adjacent comment rather than only in prose because the wrong
# unit reached six generated strings before it was caught.
CBO_BENCHMARK_BAND_SHARE: float = 2.0 / 3.0
CBO_BENCHMARK_BAND_SHARE_UNIT: str = "tracts"
CBO_BENCHMARK_BAND_SOURCE: str = CBO_SOURCE_BAND

# The FULL range of the tract ratios (p. 21). Reported as context for the band:
# a distribution whose central two thirds span 0.5%-1.5% and whose full support
# runs to 8.4% has a tail the band alone does not show.
CBO_BENCHMARK_RANGE_FULL: tuple[float, float] = (0.001, 0.084)
CBO_BENCHMARK_RANGE_FULL_SOURCE: str = CBO_SOURCE_RANGE

# The share of the distribution described by the project's "central mass"
# interval, set to CBO's two thirds so the two constructions answer the same
# question from opposite ends: the CBO band FIXES THE RANGE and reports the
# share inside it; the central interval FIXES THE SHARE and reports the range
# that holds it. Reporting both is what makes the comparison readable in either
# direction — a share difference alone hides where the distribution moved, and
# an interval alone hides how much mass the reference range still covers.
CENTRAL_MASS_SHARE: float = CBO_BENCHMARK_BAND_SHARE

CBO_BENCHMARK_SOURCE: str = CBO_SOURCE_MEDIAN
CHOI_BENCHMARK_SOURCE: str = "Choi et al. (2024), flood exposure and insurance adoption"

# =============================================================
# CBO SAMPLE, PREMIUMS AND COVERAGE — the Box 3 and p. 19 facts
# =============================================================
# Documented here once so that no downstream file restates a source fact, and so
# that every one of them carries the page that actually holds it. All read off
# the source by the author on 2026-07-28.

# --- geography of the ratio analysis (p. 19) ---
CBO_BENCHMARK_GEOGRAPHY: str = "50 states and DC"

# --- median annual premiums by property type (p. 19) ---
# The PRIMARY single-family non-condominium figure is the one comparable to this
# project's sample; the others are recorded so a reader can see what it is
# distinguished from, and are not compared against anything.
CBO_PREMIUM_PRIMARY_SF_NONCONDO: float = 450.0     # 56% of all residential policies
CBO_PREMIUM_NONPRIMARY_SF_NONCONDO: float = 740.0  # 19% of all residential policies
CBO_PREMIUM_ALL_RESIDENTIAL: float = 520.0
CBO_PREMIUM_SF_NONCONDO: float = 520.0             # primary and nonprimary together
CBO_PREMIUM_CONDOMINIUM: float = 440.0             # ~25% of policies
# Of the $290 primary/nonprimary difference, $225 is attributable to lower fees
# (p. 19). The HFIAA surcharge is $25 for a primary residence and $250 otherwise
# (p. 19, and p. 2).
CBO_PREMIUM_PRIMARY_NONPRIMARY_GAP: float = 290.0
CBO_PREMIUM_GAP_FROM_FEES: float = 225.0
CBO_SURCHARGE_PRIMARY: float = 25.0
CBO_SURCHARGE_NONPRIMARY: float = 250.0

# --- median coverage (p. 19) ---
# Structure plus contents. CBO's single-family non-condominium figure covers
# PRIMARY AND NONPRIMARY residences together, which is a stated limitation of any
# comparison against this project's primary-only sample.
CBO_COVERAGE_SF_NONCONDO_TOTAL: float = 280_000.0
CBO_COVERAGE_CONDOMINIUM_TOTAL: float = 175_000.0   # per unit

# --- Box 3: the sample (p. 20) ---
CBO_FLOOR_MIN_POLICIES: int = 25
CBO_N_TRACTS: int = 13_800              # tracts retained after the floor
CBO_N_TRACTS_ANY_POLICY: int = 58_435   # tracts with at least one policy
CBO_N_POLICIES: int = 2_500_000         # policies in the universe
CBO_DATA_SNAPSHOT: str = "2016-08-31"
# The source says "about 10 percent"; the constant is exact and the qualifier is
# carried in the string below, so no output can present ~10% as a measured 10.0%.
CBO_FLOOR_POLICY_LOSS_SHARE: float = 0.10
CBO_FLOOR_POLICY_LOSS_PHRASE: str = (
    f"about {100 * CBO_FLOOR_POLICY_LOSS_SHARE:.0f}% of policies (the source says "
    f"\"about\"; it is not a measured decimal)")

# Universe shares. The two are close but distinct and come from different pages:
# Box 3 (p. 20) states that the ratio analysis covers primary single-family
# residences, 57% of residential policies; p. 19 gives 56% for the primary
# single-family non-condominium group whose $450 median premium is quoted.
CBO_UNIVERSE_SHARE_BOX3: float = 0.57
CBO_UNIVERSE_SHARE_PRIMARY_SF_NONCONDO: float = 0.56
CBO_UNIVERSE_SHARE_NONPRIMARY_EXCLUDED: float = 0.19

CBO_UNIVERSE_DESCRIPTION: str = (
    f"primary single-family residences, {100 * CBO_UNIVERSE_SHARE_BOX3:.0f}% of "
    f"residential policies. Nonprimary residences "
    f"({100 * CBO_UNIVERSE_SHARE_NONPRIMARY_EXCLUDED:.0f}% of residential "
    f"policies) are excluded, and multifamily buildings are excluded because the "
    f"data carry no primary-residence information per unit. "
    f"{CBO_N_POLICIES:,} policies, snapshot {CBO_DATA_SNAPSHOT}")

CBO_SAMPLE_CONSTRUCTION: str = (
    f"tracts with at least {CBO_FLOOR_MIN_POLICIES} policies in the universe are "
    f"retained: {CBO_N_TRACTS_ANY_POLICY:,} tracts have at least one policy and "
    f"{CBO_N_TRACTS:,} survive the floor, which removes "
    f"{CBO_FLOOR_POLICY_LOSS_PHRASE}")

# --- Box 3: the income concept (p. 20) ---
# This is the material correction to the comparability discussion. CBO's income
# CONCEPT is the same one that underlies ACS B19013 and B25119; what differs is
# the POPULATION the median is taken over. A limitation string that says the
# income variable differs overstates the gap.
CBO_INCOME_CONCEPT: str = (
    "CBO defines household income as before-tax income consisting of earnings "
    "and cash transfers, excluding in-kind benefits, citing Census Bureau, "
    "American Community Survey and Puerto Rico Community Survey: 2015 Subject "
    "Definitions, pp. 80-81. This is the same income concept that underlies ACS "
    "tables B19013 and B25119, so the comparability gap is in the POPULATION, "
    "not in the definition of income")

# The denominator population, which IS a real gap and is not reproducible.
CBO_INCOME_DENOMINATOR_POPULATION: str = (
    "median income for households in single-family residences (p. 21, defined in "
    "Box 3 on p. 20). The source describes this quantity as DERIVED rather than "
    "taken from a published ACS table, from the 2010-2014 ACS vintage converted "
    "to 2016 dollars, so it cannot be reproduced from a published table and this "
    "project cannot construct the same denominator")

# --- why the benchmark-aligned aggregation is EQUAL-weighted (Box 3, p. 20) ---
# The earlier justification — "the benchmark is a tract-level construction with
# no policy weighting recorded" — was imprecise. Box 3 DOES record a policy
# weighting, but for a different quantity. It describes two distinct uses of
# tract-level median income:
#
#   FIRST USE, income comparison. To compare the income of NFIP households with
#   that of all US households in single-family homes, CBO used weighted averages
#   — policy-share weights for the NFIP figure, single-family-residence-share
#   weights for the population figure.
#
#   SECOND USE, the burden ratio. To compare income with premiums, CBO computed,
#   FOR EACH TRACT, the ratio of the median premium to the median income. No
#   weighting is stated for this computation.
#
# The 0.8% headline comes from the second use. Equal weighting therefore remains
# the benchmark-aligned choice, but for the stated reason rather than for the
# absence of any documented weighting.
CBO_AGGREGATION_JUSTIFICATION: str = (
    "Policy weighting is documented in CBO Box 3 (p. 20) for the income "
    "comparison, but not for the premium-to-income ratio, which is described as "
    "computed per tract. The equal-weighted median across retained tracts is "
    "therefore the benchmark-aligned aggregation")

# --- p. 2: three statements from the report summary ---
# Used by the H1 conclusion (Task 9) and the income-weighting replication
# diagnostic (Task 8). Quoted as characterisations, never as computed values.
CBO_QUALITATIVE_SUMMARY: str = (
    "premiums for primary single-family homes generally amount to less than "
    "1 percent of household income")
# The numeric value inside that sentence, so a report can state WHERE each
# quantity falls relative to it instead of asserting that both do.
#
# IT IS A CHARACTERISATION OF CBO'S OWN RESULT, NOT A THRESHOLD. It says how CBO
# summarised what it measured. It is not an affordability standard, nothing in
# this project may test against it, and no verdict reads it — h1_overall_verdict
# takes CBO_BENCHMARK and nothing else. It exists so that a reader who knows the
# source is told, rather than left to work out, how this project's estimate sits
# against CBO's own summary of its result.
CBO_QUALITATIVE_SUMMARY_VALUE: float = 0.01
CBO_QUALITATIVE_SUMMARY_IS_NORMATIVE: bool = False


def qualitative_summary_position(value: float,
                                 reference: float = CBO_QUALITATIVE_SUMMARY_VALUE) -> str:
    """Where *value* falls relative to CBO's "less than 1 percent" summary.

    Returns "inside", "above" or "at". MEASURED, never asserted: the first
    version of this comparison was a fixed sentence claiming that both the
    project estimate and the benchmark fell inside the characterisation, written
    when the project estimate was assumed to be below 1%. It was not — the
    measured 2024 equal-weighted median is above one percent — so the sentence
    would have shipped a false statement into a thesis-facing table. A generated
    string may state a relation only if it computed it.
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

# --- Table 5: the published income AGGREGATES (p. 21) ---
# The per-tract income series behind these numbers is the
# unreproducible denominator described above; the WEIGHTED AGGREGATES
# themselves are published in Table 5 and are therefore quotable
# constants. GEOGRAPHY DIFFERS from the ratio analysis: Table 5
# covers the 48 contiguous states + DC (AK/HI excluded for lack of
# damage estimates, Table 5 notes), not the 50 + DC of
# CBO_BENCHMARK_GEOGRAPHY. Read off the source by the author on
# 2026-08-03.
CBO_INCOME_NFIP_WEIGHTED: float = 77_300.0
#   each tract's median income (households in single-family homes)
#   weighted by its share of NFIP policies for primary single-family
#   residences (Table 5, p. 21)
CBO_INCOME_ALL_SF_WEIGHTED: float = 69_800.0
#   same medians, weighted by each tract's share of single-family
#   homes (Table 5, note b, p. 21) — context only
CBO_INCOME_NFIP_TO_ALL_RATIO: float = 1.11    # Table 5, p. 21
CBO_INCOME_GEOGRAPHY: str = "48 contiguous states and DC"
CBO_SOURCE_INCOME_TABLE5: str = (
    f"{CBO_REPORT}, p. 21, Table 5 (weighted median household income for "
    f"households in single-family residences; {CBO_INCOME_GEOGRAPHY})")

# The three comparability caveats a 2016-vs-2024 growth comparison against
# CBO_INCOME_NFIP_WEIGHTED must state. Held here, beside the constants they
# qualify, so a figure quotes them rather than retyping them: a caveat typed at
# the point of use is a caveat that can drift from the constant it belongs to.
CBO_2016_GROWTH_COMPARABILITY: tuple[str, ...] = (
    "income population: CBO weights tract medians for households in "
    "single-family residences; this project's series is ACS B19013 median "
    "household income over all households",
    f"geography: CBO Table 5 covers the {CBO_INCOME_GEOGRAPHY}, this project's "
    f"series covers the {CBO_BENCHMARK_GEOGRAPHY}",
    "premium: CBO reports the median across policies; this project's series is "
    "the policy-weighted mean of tract median premiums",
)

CBO_NO_HOUSEHOLD_LEVEL_DATA: str = (
    "CBO lacked the data to compare premiums with income for each individual "
    "NFIP household, so its ratios are tract-level throughout")
# Central two thirds of premium PAYMENTS, all residential policies (p. 2). A
# range of dollar payments, NOT of ratios — kept apart from CBO_BENCHMARK_BAND
# for that reason.
CBO_PREMIUM_PAYMENT_BAND: tuple[float, float] = (420.0, 1330.0)

# --- what is NOT documented in the source, and may never be claimed ---
# Only the HFIAA surcharge is demonstrably inside CBO's premium measure, on the
# evidence of p. 2 and the $225-of-$290 fee attribution on p. 19. Whether the
# federal policy fee and the reserve fund assessment are included is not stated
# anywhere in the report. This project's policyCost includes all three, so the
# alignment is PARTIAL and must be reported as partial.
CBO_PREMIUM_COMPONENT_ALIGNMENT: str = (
    "PARTIAL. The HFIAA surcharge is demonstrably included in CBO's premium "
    "measure (p. 2; p. 19 attributes $225 of the $290 primary/nonprimary "
    "difference to lower fees). Whether the federal policy fee and the reserve "
    "fund assessment are included is NOT documented in the source. This "
    "project's policyCost includes all three, so the components are partially, "
    "not fully, aligned")

# PUBLICATION YEAR vs DATA YEAR — two different things that a single
# "benchmark_year" column used to conflate.
#
# CBO published the report in 2017, but the burden figures describe the policies
# IN EFFECT ON 31 AUGUST 2016. Dating the comparison 2017 overstates by a year how
# recent the reference is, and — because this project's own cross-section is
# 2024 — it understates the gap the comparison spans by the same year. The
# bibliographic citation stays "CBO (2017)", because that is how the report is
# cited; the COMPARISON is dated 2016, because that is when the compared policies
# were in force.
CBO_BENCHMARK_YEAR: int = 2016                  # data year — what is compared
CBO_BENCHMARK_DATA_DATE: str = "2016-08-31"     # policies in effect on this date
CBO_BENCHMARK_PUBLICATION_YEAR: int = 2017      # bibliographic year — how it is cited
CHOI_BENCHMARK_YEAR: int = 2024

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
# 0.8% and 1.0% are the two benchmark values, so "share above" is directly
# readable against them.
BURDEN_THRESHOLDS: tuple[float, ...] = (0.008, 0.010)

# The distribution percentiles reported for the primary SQ1 table.
DISTRIBUTION_PERCENTILES: tuple[int, ...] = (10, 25, 50, 75, 90, 95, 99)

# Weighting identifiers. Used as literal column values so a reader (and a test)
# can always tell which estimand a row belongs to.
WEIGHT_EQUAL: str = "equal_tract"
WEIGHT_POLICY: str = "policy_count"

WEIGHTING_INTERPRETATION: dict[str, str] = {
    WEIGHT_EQUAL: ("each retained tract counts once; describes the burden of "
                   "the typical retained insured census tract"),
    WEIGHT_POLICY: ("each tract counts in proportion to its in-force policy "
                    "count; describes the burden of the tract in which a "
                    "typical retained policy is located"),
}

# FIAR definition identifiers. Named after the CONSTRUCTION, not after a paper,
# so the primary pipeline can refer to the mean-premium ratio without importing
# any literature framing: FIAR_DEF_MEAN is an alias for exactly the same column,
# provided for 09d_benchmark_appendix.py, where the literature framing is the
# whole point. 09 and 09b use FIAR_DEF_MEAN.
FIAR_DEF_CBO: str = "FIAR_median"
FIAR_DEF_MEAN: str = "FIAR_mean"
FIAR_DEF_CHOI: str = FIAR_DEF_MEAN        # appendix-facing alias (09d only)

# The premium statistic in each definition's NUMERATOR. The denominator phrase
# comes from the income basis, so the full formula string is basis-dependent and
# is built by fiar_formula() / fiar_formulas() below.
FIAR_NUMERATOR_PHRASE: dict[str, str] = {
    FIAR_DEF_CBO:  "tract median premium",
    FIAR_DEF_MEAN: "tract mean premium",
}


def fiar_formula(definition: str, spec: "BasisSpec") -> str:
    """The formula string for one FIAR definition under one income basis.

    This is a FUNCTION rather than a constant because the denominator is not
    fixed: under --income-basis B25119_owner the denominator is the owner-
    occupied median, and a hardcoded "tract median household income" would be
    written — falsely — into the fiar_formula and project_fiar_formula columns
    of every output table and into the run manifest. A formula string that does
    not name the denominator it actually used is worse than no string at all,
    because it reads as documentation.

    Under B19013 the produced string is byte-identical to the one this project
    has always written.
    """
    if definition not in FIAR_NUMERATOR_PHRASE:
        raise ValueError(
            f"fiar_formula: unknown FIAR definition {definition!r}; "
            f"known definitions are {sorted(FIAR_NUMERATOR_PHRASE)}")
    return (f"{definition} = {FIAR_NUMERATOR_PHRASE[definition]} / "
            f"{spec.fiar_denominator_phrase}")


def fiar_formulas(spec: "BasisSpec") -> dict[str, str]:
    """Every FIAR definition's formula string under one basis. The manifest's
    `fiar_definitions` block, in the shape the old FIAR_FORMULA constant had."""
    return {d: fiar_formula(d, spec) for d in FIAR_NUMERATOR_PHRASE}

# Which FIAR definition each comparison maps to. This mapping is enforced by
# assert_benchmark_definition(): the CBO benchmark may only ever be compared
# against FIAR_median, and the appendix's Choi reference only against FIAR_mean.
# "CBO" is the primary benchmark (09); "Choi" is appendix-only (09d).
BENCHMARK_DEFINITION: dict[str, str] = {
    "CBO":  FIAR_DEF_CBO,
    "Choi": FIAR_DEF_MEAN,
}


# =============================================================
# INCOME BASIS — SPEC, FILENAMES AND OUTPUT TREE
# =============================================================
# Which ACS median is the FIAR denominator. ONE run resolves exactly ONE basis
# (there is no multi-basis loop), and every input path, output path and log path
# of that run is derived from the two mappings below. They are the only place
# any of those paths is written down.
#
# The BASIS DEFINITION itself — the ACS column, variable, table, universe and
# whether the vintage rescue may interpolate B19001 brackets — is NOT defined
# here. It is owned by 07_acs_nfip_match.INCOME_DEFINITIONS, which is what
# actually produces the matched files, and is read from there by basis_spec().
# Restating it in a second file is how the two would drift apart.

INCOME_BASIS_DEFAULT: str = "B19013"

# Shared filename templates. 09 writes the tract file, 09b/09c/09d/09e read it.
MATCHED_TRACT_FILENAME_TMPL: str      = "matched_tract_{basis}_{year}.parquet"
FIAR_TRACT_FILENAME_TMPL: str         = "fiar_tract_{basis}_{year}.parquet"
FIAR_SAMPLE_COUNTS_FILENAME_TMPL: str = "fiar_sample_counts_{basis}.csv"
UNMATCHED_TRACTS_FILENAME_TMPL: str   = "fiar_unmatched_tracts_{basis}.csv"

# Basis -> output tree. The B19013 entry reproduces the paths every downstream
# script (09c, 09d, and the out-of-scope 10-13) already reads BY PATH, so it may
# not be renamed without changing them too.
_BASIS_TREE: dict[str, dict[str, str]] = {
    "B19013": {
        "table_subdir":   "sq1",
        "primary_log":    "sq1_national.log",
        "robustness_log": "sq1_robustness.log",
    },
    "B25119_owner": {
        "table_subdir":   "sq1_B25119",
        "primary_log":    "sq1_B25119.log",
        "robustness_log": "sq1_robustness_B25119.log",
    },
}

INCOME_BASIS_CHOICES: tuple[str, ...] = tuple(_BASIS_TREE)


class BasisSpec:
    """What one income basis IS, read from 07_acs_nfip_match.INCOME_DEFINITIONS.

    Attributes are exactly the facts 09/09b/09e need in order to name the
    denominator honestly in a table, a manifest or a console line:

      basis                 the identifier, e.g. "B25119_owner"
      acs_column            column in acs_analysis_{year}.parquet
      moe_column            the ACS 90% margin of error for acs_column
      acs_variable          the ACS variable id, e.g. "B25119_002E"
      acs_table             the ACS table id, e.g. "B25119"
      universe              whose income the median describes
      description           one-line denominator description, for printing
      fiar_denominator_phrase
                            how the denominator is NAMED inside a FIAR formula
                            string, e.g. "tract median household income"
      rescue_from_brackets  whether the vintage rescue may re-derive this median
                            by interpolating the B19001 bracket distribution.
                            FALSE means the rescue falls back to an area-weighted
                            average of successor medians, which is BIASED because
                            the median is not linear — the asymmetry that makes a
                            cross-basis comparison confounded (see 09e).
      raw_filename_tmpl     the raw pre-06 ACS parquet for this basis
      income_basis_value    the exact string 07 writes into the income_basis
                            column, so a consumer can assert against it
    """

    __slots__ = ("basis", "acs_column", "moe_column", "acs_variable", "acs_table",
                 "universe", "description", "rescue_from_brackets",
                 "raw_filename_tmpl", "income_basis_value",
                 "fiar_denominator_phrase")

    def __init__(self, basis: str, spec: dict) -> None:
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
        return f"BasisSpec({self.basis!r}, {self.acs_variable!r})"


def basis_spec(basis: str, income_definitions: dict) -> BasisSpec:
    """The BasisSpec for *basis*, read from 07's INCOME_DEFINITIONS.

    *income_definitions* is passed in rather than imported so this module keeps
    its import contract: sq1_core imports nothing from the pipeline and reads no
    file. Call it as

        core.basis_spec(args.income_basis, _MATCH.INCOME_DEFINITIONS)

    Raises on an unknown basis, and on a spec missing any required field, so a
    basis half-added to 07 fails loudly instead of producing a table whose
    denominator column is silently wrong.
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
    """The BasisSpec a completed run RECORDED, read back from the `income_basis`
    block of its manifest.

    For consumers that must not import 07. 09d in particular is forbidden by
    tests/test_sq1_appendix.py from referencing 07's matcher at all — that ban is
    what stops a "synthesis" from quietly becoming a second pipeline — so it
    cannot call basis_spec(). Reading the block back is not a second source of
    truth: 09 wrote it FROM 07's INCOME_DEFINITIONS, so this is the same
    definition, serialised, and it has the additional property of describing the
    run that actually produced the tables being read rather than whatever 07 says
    today.
    """
    if not isinstance(block, dict):
        raise ValueError(
            f"[{label}] income_basis is not a block; the manifest was written by a "
            "pre-refactor 09. Re-run 09 so the denominator is recorded.")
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


class BasisPaths:
    """Every output path of one run, derived from the basis alone.

    Both 09 and 09b build their whole output tree from this, so a basis's paths
    are written down once and cannot disagree between the primary run and its
    robustness battery.
    """

    __slots__ = ("basis", "table_root", "primary_dir", "robustness_dir",
                 "illustrative_dir", "diagnostics_dir", "appendix_dir",
                 "primary_manifest", "robustness_manifest",
                 "primary_log", "robustness_log")

    def __init__(self, basis: str) -> None:
        if basis not in _BASIS_TREE:
            raise ValueError(
                f"basis_paths: no output tree defined for {basis!r}; "
                f"known bases are {sorted(_BASIS_TREE)}")
        tree = _BASIS_TREE[basis]
        root = os.path.join("output", "tables", tree["table_subdir"])
        self.basis = basis
        self.table_root = root
        self.primary_dir = os.path.join(root, "primary")
        self.robustness_dir = os.path.join(root, "robustness")
        self.illustrative_dir = os.path.join(root, "illustrative")
        self.diagnostics_dir = os.path.join(root, "diagnostics")
        self.appendix_dir = os.path.join(root, "appendix")
        self.primary_manifest = os.path.join(root, "sq1_primary_manifest.json")
        self.robustness_manifest = os.path.join(root, "sq1_robustness_manifest.json")
        self.primary_log = os.path.join("output", "logs", tree["primary_log"])
        self.robustness_log = os.path.join("output", "logs", tree["robustness_log"])

    def __repr__(self) -> str:                       # pragma: no cover - debugging aid
        return f"BasisPaths({self.basis!r} -> {self.table_root!r})"


def basis_paths(basis: str) -> BasisPaths:
    """The output tree for *basis*. See BasisPaths."""
    return BasisPaths(basis)


def assert_frame_basis(df: pd.DataFrame, expected: BasisSpec, label: str) -> None:
    """Fail loudly unless every row of *df* carries the expected income basis.

    A prose assumption in a docstring is not a guard: every consumer that reads
    a fiar_tract file by path is one renamed file away from computing its whole
    analysis on the wrong denominator, and nothing in the numbers would look
    wrong. This turns that into an immediate, named failure.
    """
    if "income_basis" not in df.columns:
        raise ValueError(
            f"[{label}] frame carries no income_basis column; it was produced by a "
            "pre-refactor 07_acs_nfip_match.py. Re-run 07 so the denominator of the "
            "analysis sample is recorded rather than assumed.")
    found = set(df["income_basis"].dropna().unique())
    if found != {expected.income_basis_value}:
        raise ValueError(
            f"INCOME-BASIS MISMATCH in [{label}]: the frame was built on "
            f"{sorted(found)}, but this run is configured for "
            f"{expected.income_basis_value!r} ({expected.description}). Refusing to "
            "compute an analysis on a denominator it was not invoked with.")


# =============================================================
# FIAR FORMULAS
# =============================================================

def compute_fiar_ratios(
    df_matched: pd.DataFrame,
    bracket_midpoints: dict[str, float] | None = None,
) -> pd.DataFrame:
    """
    THE canonical FIAR calculation. Takes a matched tract frame (NFIP premium
    statistics + ACS median household income, from 07_acs_nfip_match.py) and adds

        FIAR_median = median_premium / median_hh_income      (CBO analog)
        FIAR_mean   = mean_premium   / median_hh_income      (Choi analog)
        FIAR_<k>    = mean_premium   / midpoint_k            (B19001 brackets)

    The two headline ratios share a denominator (ACS 5-year B19013 tract median
    household income) and differ only in the premium statistic in the numerator.
    The bracket ratios are used by SQ4, not by SQ1.

    Parameters
    ----------
    df_matched : pd.DataFrame
        Must carry median_premium, mean_premium, median_hh_income.
    bracket_midpoints : dict[str, float] | None
        B19001 bracket column -> dollar midpoint. If None, no FIAR_k columns
        are produced.

    Returns
    -------
    pd.DataFrame
        A copy of *df_matched* with the FIAR columns appended.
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
# WEIGHTED ESTIMANDS  (one algorithm, used for BOTH weightings)
# =============================================================

# The algorithm itself is in core_stats.weighted_quantiles. It carries no SQ1
# concept — a weighted quantile is the same computation whichever question asks
# for it — and SQ3 needs it too, so it lives in the neutral layer and is NOT
# re-exported here: a caller that wants it imports core_stats, exactly as SQ3
# does. What remains in this section is the SQ1-facing vocabulary built on it.


def equal_weights(n: int) -> np.ndarray:
    """Unit weights, for the equal-tract-weighting estimand. Exists so that call
    sites read `core_stats.weighted_quantiles(v, equal_weights(len(v)), qs)` and
    it is visually obvious which estimand is being computed."""
    return np.ones(int(n), dtype=float)


def weighted_share_above(
    values: np.ndarray,
    weights: np.ndarray,
    threshold: float,
) -> float:
    """Weighted share of observations STRICTLY above *threshold*, on the same
    valid-observation rule as weighted_quantiles(). With unit weights this is
    the plain share of tracts."""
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
    """
    Weighted share of observations inside the CLOSED interval [low, high], on the
    same valid-observation rule as weighted_quantiles(). With unit weights this is
    the plain share of tracts.

    The interval is closed at BOTH ends, unlike weighted_share_above(), which is
    strict. On a continuous ratio the difference is immaterial; it is stated
    because a reader comparing a "share inside 0.5%-1.5%" with a "share above
    1.0%" is entitled to know that the two conventions differ.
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
    """
    The two percentile levels (IN PERCENT, the unit weighted_quantiles expects)
    that bracket the central *share* of a distribution with equal tail mass on
    each side. share = 2/3 -> (16.667, 83.333).

    Equal tails are a choice, not a fact about the data: the interval reported is
    the one whose EXCLUDED mass is split evenly, which is not the shortest
    interval holding that share on a skewed distribution. Stated here so the
    construction is readable from the number alone.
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
    """The interval holding the central *share* of the weighted distribution —
    the inverse view of weighted_share_within(): that function fixes the range
    and returns the share, this one fixes the share and returns the range."""
    lo_q, hi_q = central_mass_percentiles(share)
    lo, hi = core_stats.weighted_quantiles(values, weights, [lo_q, hi_q])
    return (float(lo), float(hi))


# =============================================================
# DISTRIBUTION SUMMARY
# =============================================================

def share_above_key(threshold: float) -> str:
    """THE key under which distribution_stats() stores the exceedance share for
    *threshold*.

    A function rather than a formatting convention repeated at each call site.
    The producer and every consumer build the key the same way, so changing
    BURDEN_THRESHOLDS can no longer leave a reporter indexing a key that is not
    there — which previously raised a KeyError at print time, after the whole
    analysis had run.
    """
    return f"share_above_{threshold:g}"


def share_above_keys(thresholds: Sequence[float] = BURDEN_THRESHOLDS) -> list[str]:
    """Every exceedance-share key, in the order the thresholds are declared."""
    return [share_above_key(t) for t in thresholds]


def distribution_stats(
    values: np.ndarray,
    weights: np.ndarray,
    percentiles: Sequence[int] = DISTRIBUTION_PERCENTILES,
    thresholds: Sequence[float] = BURDEN_THRESHOLDS,
) -> dict[str, float]:
    """
    The full SQ1 distribution summary for ONE (definition, weighting) pair.

    All values are returned as DECIMAL RATIOS (0.0095 = 0.95% of household
    income), never as percentages. Conversion to percent is a reporting
    concern and happens only at the print/format layer, so that a percent
    value can never be mistaken for a ratio in a machine-readable output.

    Returns
    -------
    dict
        P{q} for each requested percentile, plus iqr, p90_p50, p95_p50,
        share_above_{t}, n_obs and sum_weights.
    """
    values  = np.asarray(values,  dtype=float)
    weights = np.asarray(weights, dtype=float)

    qs   = list(percentiles)
    vals = core_stats.weighted_quantiles(values, weights, qs)
    out: dict[str, float] = {f"P{q}": v for q, v in zip(qs, vals)}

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
# COUNTY-BLOCK BOOTSTRAP
# =============================================================

def county_codes(fips11: pd.Series | np.ndarray) -> np.ndarray:
    """The 5-digit county FIPS of each 11-digit tract FIPS. The bootstrap
    clustering unit: NFIP premiums are set by flood zone, rate class and WYO
    carrier, all of which are strongly correlated within a county, so tracts
    are not independent draws."""
    s = pd.Series(fips11).astype(str).str.zfill(11)
    bad = s[s.str.len() != 11]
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
    """
    Resample COMPLETE COUNTIES with replacement and recompute *statistic* on
    each draw.

    Every tract of a drawn county enters the replicate together, so the
    within-county correlation of premiums is preserved and the resulting
    interval reflects the number of independent geographic clusters (~2,445)
    rather than the number of tracts (~40,000). An i.i.d. tract bootstrap
    treats each tract as independent and produces an interval roughly five
    times too narrow on this data.

    Parameters
    ----------
    counties : np.ndarray
        Per-observation county code, aligned with the data the statistic
        indexes into.
    statistic : callable
        Takes an integer index array (positions into the original arrays) and
        returns a float or a tuple of floats.
    n_boot : int
        Number of replicates.
    seed : int
        np.random.default_rng seed.

    Returns
    -------
    np.ndarray
        Shape (n_boot,) if *statistic* returns a scalar, else (n_boot, k).
        Replicates that produced a non-finite value are NOT removed here;
        use valid_draws()/percentile_ci() which ignore them.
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


# THE CPI-U VALUES ARE NOT HERE ANY MORE.
#
# They used to be a hardcoded dict, {2023: 304.702, 2024: 313.689}, with a source
# comment pointing at https://www.bls.gov/cpi/data.htm — which is the BLS landing
# page, not the page the values came from, and named no series, no geography and
# no seasonal-adjustment status. A deflator whose provenance a reader cannot check
# is not a citable input.
#
# They now live in data/reference/cpi_u_reference.csv, version-controlled beside
# the ACS reference incomes and with the same fields: series ID, basis, geography,
# seasonal adjustment, source, source URL and retrieval date. core_io.load_cpi_u()
# reads and validates that file, and every manifest that deflates records its
# SHA-256, so a run states which deflator it used and a reader can verify it.
#
# deflate_to() stays here and stays PURE: it takes the table rather than reaching
# for a global, so this module still reads no file when imported.


def deflate_to(
    value: float,
    from_year: int,
    to_year: int,
    cpi_u: "dict[int, float]",
) -> float:
    """*value*, expressed in *from_year* dollars, restated in *to_year* dollars.

    Needed because ACS 5-year estimates are published in the dollars of their
    FINAL survey year: the 2019-2023 vintage is in 2023 dollars and the
    2020-2024 vintage in 2024 dollars. Comparing a premium-to-income ratio
    across vintages without restating the denominator would attribute pure price
    inflation to the change of vintage.

    *cpi_u* is {year: index value}, as returned by core_io.load_cpi_u(). It is a
    PARAMETER rather than a module global so that this function reads no file and
    so that a caller cannot deflate with a table it never validated.
    """
    if from_year not in cpi_u or to_year not in cpi_u:
        return float("nan")
    return float(value) * cpi_u[to_year] / cpi_u[from_year]


def spearman_rho(x: np.ndarray, y: np.ndarray) -> float:
    """
    Spearman rank correlation = Pearson correlation of the ranks. Implemented via
    pandas rank() (average ties) to avoid a scipy dependency, consistent with the
    rest of this repo (see 11_SQ3_statecomparison.py::test_state_rank_eal_correlation).

    THE canonical implementation. It lived in 09c and is here so that 09c and 09e
    cannot drift into two rank correlations that differ in their tie handling and
    then be compared as though they were the same statistic.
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
    """Number of bootstrap replicates that produced a finite value. Reported in
    every inferential output so a silently-degenerate bootstrap is visible."""
    b = np.asarray(boot, dtype=float)
    if b.ndim == 1:
        return int(np.isfinite(b).sum())
    return int(np.isfinite(b).all(axis=1).sum())


def percentile_ci(boot: np.ndarray, level: float = 95.0) -> tuple[float, float]:
    """Percentile bootstrap confidence interval, ignoring non-finite draws."""
    b = np.asarray(boot, dtype=float)
    b = b[np.isfinite(b)]
    if b.size == 0:
        return (float("nan"), float("nan"))
    alpha = (100.0 - level) / 2.0
    lo, hi = np.percentile(b, [alpha, 100.0 - alpha])
    return (float(lo), float(hi))


# =============================================================
# BENCHMARK COMPARISON
# =============================================================

def assert_benchmark_definition(benchmark_id: str, fiar_definition: str) -> None:
    """Fail loudly if a benchmark is about to be compared against the wrong FIAR
    definition. The CBO benchmark is a median-premium construction and the Choi
    benchmark a mean-premium construction; comparing either against the other's
    ratio would silently change the estimand."""
    expected = BENCHMARK_DEFINITION.get(benchmark_id)
    if expected is None:
        raise ValueError(f"assert_benchmark_definition: unknown benchmark {benchmark_id!r}")
    if fiar_definition != expected:
        raise ValueError(
            f"Benchmark {benchmark_id!r} maps to {expected!r}, "
            f"but was given {fiar_definition!r}. Refusing to compare a benchmark "
            "against the wrong FIAR definition.")


def benchmark_effect_sizes(estimate: float, benchmark: float) -> dict[str, float]:
    """
    The three distinct "difference" quantities, each named for exactly what it
    is. Confusing them is the most common way a burden comparison is
    misreported.

      absolute_difference        estimate - benchmark, in RATIO units
                                 (0.009544 - 0.008 = 0.001544)
      difference_percentage_points
                                 the same quantity expressed in percentage
                                 points of household income (0.1544 pp)
      relative_difference_percent
                                 the difference as a PERCENTAGE OF THE
                                 BENCHMARK (0.001544 / 0.008 = 19.3%)

    So: "0.95% of income, which is 0.15 percentage points — or 19.3% — above
    the 0.80% benchmark."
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
    """
    Compare a project interval [low, high] with a reference band
    [ref_low, ref_high]. All inputs are RATIOS; every "_pp" output is in
    percentage points of household income.

    Four distinct things a reader could mean by "how different are these bands",
    each named for exactly what it is:

      band_low_shift_pp / band_high_shift_pp
          how far each EDGE moved. Two numbers, because a band can move by
          stretching one edge without moving the other.
      band_width_ratio
          how much WIDER the project interval is (1.0 = same spread). Dispersion,
          independent of level.
      band_midpoint_shift_pp
          how far the CENTRE of the band moved. Level, independent of spread.
      band_overlap_coefficient
          length of the intersection divided by the length of the union — 1.0 for
          identical bands, 0.0 for disjoint ones. The single-number summary, and
          the only one of the four that cannot be gamed by a shift and a stretch
          cancelling out.

    None of these is a test statistic: the reference band is a fixed published
    range with no sampling uncertainty attached, so a difference here is a
    described difference, never a rejected null.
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
    """Whether the fixed benchmark lies inside the estimate's interval."""
    return bool(ci_lo <= benchmark <= ci_hi)


def benchmark_direction(estimate: float, benchmark: float) -> str:
    """Direction of the point estimate relative to the benchmark."""
    if estimate > benchmark:
        return "above"
    if estimate < benchmark:
        return "below"
    return "equal"


def benchmark_inferential_status(ci_lo: float, ci_hi: float, benchmark: float) -> str:
    """
    Reading of the interval against the fixed benchmark.

    The benchmark is treated as a FIXED constant because neither CBO nor Choi
    publishes a sampling uncertainty for it. The interval therefore covers only
    the sampling uncertainty of THIS study's estimate; a benchmark that is
    itself uncertain would widen any honest comparison further. This limitation
    is stated in every output that carries one of these strings.
    """
    if benchmark < ci_lo:
        return "estimate above benchmark; benchmark outside 95% CI"
    if benchmark > ci_hi:
        return "estimate below benchmark; benchmark outside 95% CI"
    return "benchmark inside 95% CI; departure not distinguishable from sampling variation"


def benchmark_verdict_directional(
    estimate: float,
    ci_lo: float,
    ci_hi: float,
    benchmark: float,
) -> str:
    """
    Per-benchmark verdict under the APPROVED DIRECTIONAL H1:

        H1: fully implemented risk-based pricing is associated with a FIAR
            ABOVE the pre-reform benchmarks.

    Decision rule (interval-based, no p-value):
      benchmark below the 95% CI lower bound  -> "supported"
          (equivalent to a one-sided test at the 2.5% level in the
           hypothesised direction)
      benchmark above the 95% CI upper bound  -> "contradicted"
          (the estimate is significantly BELOW the benchmark — the opposite of
           what H1 predicts; reported as such, never as "not supported")
      benchmark inside the interval           -> "not supported"

    The function is direction-aware but not direction-blind: it can and does
    return "contradicted", so a below-benchmark result is reported honestly
    rather than collapsing into the same string as an inconclusive one.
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
    """
    The single overall H1 verdict. CBO (2017) is the ONLY benchmark that decides
    it — the verdict is a function of the CBO comparison and of nothing else.

    An earlier design also passed a second, mean-premium comparison in here and
    let a disagreement downgrade "supported" to "partially supported". That
    comparison moved to the appendix (09d_benchmark_appendix.py) on 2026-07-27
    because the study it references is built differently from this project (it
    focuses on non-SFHA policies and uses a different premium field), so it
    cannot bear inferential weight. It is now supplementary and, by construction,
    unable to reach this function.
    """
    if cbo_comparability == COMPARABILITY_APPROX:
        return ("formal conclusion unavailable: benchmark comparability "
                "insufficient for the primary benchmark")
    if cbo_verdict == "supported":
        return "H1 supported"
    if cbo_verdict == "contradicted":
        return "H1 not supported: the estimate is significantly BELOW the primary benchmark"
    return "H1 not supported"


def format_p_value(p: float, n_draws: int) -> str:
    """
    Format a bootstrap p-value so it can never be displayed as 0.0000.

    A bootstrap with B draws cannot resolve a p-value below 1/(B+1); printing
    "0.0000" claims a precision the procedure does not have. Values at or below
    that resolution are shown as "p < 1/(B+1)".

    NOTE: this project's PRIMARY inference is interval-based and reports no
    p-value at all (an ordinary bootstrap is centred on the observed estimate,
    not on the null, so the proportion of draws below the benchmark is not a
    valid p-value). This helper exists so that any p-value added later is
    formatted honestly, and so the "never print 0.0000" rule is testable.
    """
    floor = 1.0 / (n_draws + 1)
    if not np.isfinite(p):
        return "n/a"
    if p <= floor:
        return f"< {floor:.2g}"
    return f"{p:.4f}"


# =============================================================
# NARRATIVE WORDING GUARDS
# =============================================================
# Every thesis-facing string this project GENERATES (conclusions, interpretations,
# summary rows) is screened against these lists before it is written. The point is
# that a wording rule enforced only by a docstring drifts; one enforced by a
# function that runs on every generated string cannot.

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

# Permitted ONLY inside an explicit denial ("not an exact replication",
# "rather than an exact replication"). The appendix has to be able to SAY that it
# is not a replication, so a blanket ban on the phrase would be self-defeating.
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
    """
    Return every prohibited phrase found in *text*, or an empty list if it is
    clean. Case-insensitive. A PROHIBITED_UNLESS_NEGATED phrase counts as a
    violation only when no negation appears in the *_NEGATION_WINDOW* characters
    preceding it.

    Returns rather than raises, so a caller can accumulate violations across many
    strings and report all of them at once.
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
    """Fail loudly if a generated narrative string carries prohibited wording.
    Called on every thesis-facing string the appendix and the primary analysis
    write, so a wording violation stops the run instead of reaching the thesis."""
    hits = find_prohibited_wording(text)
    if hits:
        raise ValueError(
            f"[{label}] generated wording contains prohibited phrase(s) {hits}. "
            f"Offending text: {str(text)[:300]!r}")


# =============================================================
# VALIDATION  (fail loudly — see the brief's data-check requirements)
# =============================================================

def validate_fiar_frame(df: pd.DataFrame, label: str) -> None:
    """
    Assert the structural invariants every FIAR tract frame must satisfy.
    Raises ValueError with a specific message on the first violation; never
    warns and continues.

    SHARED SCHEMA — the columns every fiar_tract_{basis}_{year}.parquet must
    carry, and which every consumer may rely on:

      fips11                  11-digit tract FIPS, unique, zero-padded
      n_policies              the policy weight; POSITIVE (see counting_unit for
                              what one counted record is)
      median_hh_income        the FIAR denominator, POSITIVE, whichever ACS
                              median the run's income basis selected
      FIAR_median, FIAR_mean  the two ratios, non-negative where finite
      income_basis            which ACS median the denominator IS, as
                              "<basis> (<acs_variable>)" — see assert_frame_basis
      income_vintage_rescued  whether that income was IMPUTED by the vintage
                              crosswalk rescue rather than read from ACS. Required
                              because the imputation is basis-dependent and biased
                              for a basis with no bracket table, so any analysis
                              comparing bases has to be able to exclude these
                              tracts (09e) rather than assume they are alike.
      counting_unit           what one n_policies record counts

    A frame missing income_basis or income_vintage_rescued was produced by a
    pre-refactor 07 and is rejected: both are provenance that cannot be
    reconstructed downstream without re-deriving 07's own join.
    """
    required = ["fips11", "n_policies", "median_hh_income",
                FIAR_DEF_CBO, FIAR_DEF_MEAN,
                "income_basis", "income_vintage_rescued"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(
            f"[{label}] missing required column(s): {missing}. A frame without "
            "income_basis / income_vintage_rescued was produced by a pre-refactor "
            "07_acs_nfip_match.py; re-run 07 and 09 rather than reconstructing the "
            "provenance downstream.")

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
                raise ValueError(f"[{label}] {int(bad.sum())} tract(s) with negative or non-finite {col}")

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
    """Assert that a reported (tract, policy) pair actually reconciles with the
    frame it claims to describe. Catches the class of bug where a table's
    n_policies is carried over from a different sample than its n_tracts."""
    if len(df) != n_tracts:
        raise ValueError(
            f"[{label}] reported n_tracts={n_tracts:,} but frame has {len(df):,} rows")
    actual = int(df["n_policies"].sum())
    if actual != n_policies:
        raise ValueError(
            f"[{label}] reported n_policies={n_policies:,} but frame sums to {actual:,}")


# =============================================================
# RR 2.0 IMPLEMENTATION AUDIT
# =============================================================

def rr2_audit(df: pd.DataFrame, year: int, sample_label: str) -> dict[str, object]:
    """
    Measure — rather than assert — how completely Risk Rating 2.0 is
    implemented in a retained sample.

    share_RR2 is a per-tract share of in-force policies rated under RR 2.0
    (rateMethod == 'RatingEngine'; see 07_acs_nfip_match.py). The policy-weighted
    share is the meaningful headline: it is the share of the sample's POLICIES
    rated under RR 2.0, which is what "fully implemented" has to mean.

    Returns a flat record suitable for a machine-readable audit table. The
    caller decides what to do with it; this function never raises on a low
    share, because deciding whether a year may be called "fully implemented"
    is a reporting judgement, not a data-integrity check.
    """
    if "share_RR2" not in df.columns:
        raise ValueError("rr2_audit: frame has no share_RR2 column")

    share = df["share_RR2"].to_numpy(dtype=float)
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
    """
    Derive the phrase that may legitimately describe a year, from the measured
    RR 2.0 share rather than from an assumption.

    "post-RR 2.0 / fully implemented" is returned ONLY when the policy-weighted
    RR 2.0 share reaches *threshold*; otherwise the year is described as a
    transition year and the actual share is embedded in the string so the
    label can never drift away from the data.
    """
    share = float(audit["share_policies_rr2"])  # type: ignore[arg-type]
    if share >= threshold:
        return f"post-RR 2.0 (fully implemented: {100 * share:.4f}% of policies RR 2.0-rated)"
    return f"RR 2.0 transition year ({100 * share:.2f}% of policies RR 2.0-rated)"


# =============================================================
# PROVENANCE HELPERS — MOVED
# =============================================================
# sha256_file, project_relative, git_state, ENVIRONMENT_FILES, PROVENANCE_FILE,
# file_provenance, provenance_block, require_clean_working_tree and
# environment_info now live in core_io.py, unchanged.
#
# None of them mentioned a FIAR, a benchmark or a verdict, so none of them
# belonged in an SQ1 module — and while they lived here, any stage that wanted a
# manifest had to import SQ1 to get one. Consumers import core_io DIRECTLY:
# nothing is re-exported from here, so the dependency is visible at the import
# line rather than hidden behind this module.
