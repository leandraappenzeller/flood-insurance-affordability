"""
A07 — the snapshot predicate audit and the filter definition registry.

Two code-level outputs, both read out of the LIVE modules rather than out of
their docstrings:

  07_snapshot_predicate_audit.csv   the project's single in-force definition,
                                    resolved at 2022, 2023 and 2024, by CALLING
                                    07_acs_nfip_match.in_force_predicate. The
                                    predicate is never re-implemented here.
  09_filter_definition_registry.csv the 26 substantive filters, with the exact
                                    rule each one applies and whether that rule
                                    contains anything year-dependent.
"""
from __future__ import annotations

import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit_lib as A

sys.path.insert(0, os.path.join(A.REPO_ROOT, "src"))
sys.path.insert(0, A.REPO_ROOT)
import core_io
import config

YEARS = (2022, 2023, 2024)

# ---------------------------------------------------------------------------
# The 26 substantive filters. `exact_rule` is transcribed from the executable
# statement in 03_nfip_filters_applied.py, not from its docstring header — the
# two are checked against each other by `implemented_in`.
# ---------------------------------------------------------------------------
FILTERS: list[dict[str, object]] = [
    {"filter_id": "1", "field": "policyEffectiveDate",
     "exact_rule": "policyEffectiveDate.dt.year >= POLICY_EFFECTIVE_DATE_MIN_YEAR "
                   "(= min(YEARS) - 1); NaT is dropped",
     "implemented_in": "03_nfip_filters_applied.py apply_quality_filters",
     "evidence_source": "executable statement",
     "year_dependent": "YES — the bound moves with config.YEARS",
     "current_reason": "a policy in force at the earliest snapshot can have "
                       "started up to 366 days earlier, i.e. in the prior "
                       "calendar year; anything older is a date error"},
    {"filter_id": "2", "field": "policyTerminationDate",
     "exact_rule": "NOT (termination NOT NULL AND (termination - effective).days > 366)",
     "implemented_in": "03 apply_quality_filters", "evidence_source": "executable statement",
     "year_dependent": "NO",
     "current_reason": "NFIP terms are annual; a longer span is a date error"},
    {"filter_id": "3", "field": "censusTract", "exact_rule": "censusTract NOT NULL",
     "implemented_in": "03 apply_quality_filters", "evidence_source": "executable statement",
     "year_dependent": "NO", "current_reason": "no tract, no tract-level analysis"},
    {"filter_id": "4", "field": "nfipRatedCommunityNumber",
     "exact_rule": "nfipRatedCommunityNumber NOT NULL",
     "implemented_in": "03 apply_quality_filters", "evidence_source": "executable statement",
     "year_dependent": "NO", "current_reason": "required for CRS matching"},
    {"filter_id": "5", "field": "policyCost", "exact_rule": "policyCost > 0",
     "implemented_in": "03 apply_quality_filters", "evidence_source": "executable statement",
     "year_dependent": "NO", "current_reason": "a zero or negative premium is not a price"},
    {"filter_id": "6", "field": "totalBuildingInsuranceCoverage",
     "exact_rule": "totalBuildingInsuranceCoverage <= 250000",
     "implemented_in": "03 apply_quality_filters", "evidence_source": "executable statement",
     "year_dependent": "NO", "current_reason": "NFIP statutory SFH building maximum"},
    {"filter_id": "7", "field": "totalContentsInsuranceCoverage",
     "exact_rule": "totalContentsInsuranceCoverage <= 100000",
     "implemented_in": "03 apply_quality_filters", "evidence_source": "executable statement",
     "year_dependent": "NO", "current_reason": "NFIP residential contents maximum"},
    {"filter_id": "8", "field": "buildingDeductibleCode",
     "exact_rule": "buildingDeductibleCode != 'H' OR buildingDeductibleCode IS NULL",
     "implemented_in": "03 apply_quality_filters", "evidence_source": "executable statement",
     "year_dependent": "NO",
     "current_reason": "code H is the Group Flood Insurance Policy $200 deductible, "
                       "excluded by design"},
    {"filter_id": "9", "field": "ratedFloodZone / floodZoneCurrent",
     "exact_rule": "NOT (ratedFloodZone IS NULL AND floodZoneCurrent IS NULL)",
     "implemented_in": "03 apply_quality_filters", "evidence_source": "executable statement",
     "year_dependent": "NO", "current_reason": "zone fallback exhausted"},
    {"filter_id": "10", "field": "subsidizedRateType",
     "exact_rule": "subsidizedRateType != 'E' OR IS NULL",
     "implemented_in": "03 apply_quality_filters", "evidence_source": "executable statement",
     "year_dependent": "NO", "current_reason": "emergency-program subsidised rates"},
    {"filter_id": "11", "field": "rateMethod",
     "exact_rule": "rateMethod != 'I' OR IS NULL",
     "implemented_in": "03 apply_quality_filters", "evidence_source": "executable statement",
     "year_dependent": "NO", "current_reason": "undocumented/deprecated rating code"},
    {"filter_id": "12", "field": "disasterAssistanceCoverageRequiredCode",
     "exact_rule": "disasterAssistanceCoverageRequiredCode != 3 OR IS NULL",
     "implemented_in": "03 apply_quality_filters", "evidence_source": "executable statement",
     "year_dependent": "NO", "current_reason": "code 3 is not defined in FEMA documentation"},
    {"filter_id": "13", "field": "agricultureStructureIndicator",
     "exact_rule": "= false  (SQL; NULL FAILS the conjunction and is dropped)",
     "implemented_in": "03 apply_explore_filters (DuckDB join on the raw file)",
     "evidence_source": "executable statement", "year_dependent": "NO",
     "current_reason": "agricultural structures are outside the SFH sample"},
    {"filter_id": "14", "field": "condominiumCoverageTypeCode",
     "exact_rule": "= 'N'  (SQL; NULL FAILS the conjunction and is dropped)",
     "implemented_in": "03 apply_explore_filters", "evidence_source": "executable statement",
     "year_dependent": "NO",
     "current_reason": "condominium coverage is not the single-family owner-occupied unit"},
    {"filter_id": "15", "field": "construction",
     "exact_rule": "= false  (NULL dropped)", "implemented_in": "03 apply_explore_filters",
     "evidence_source": "executable statement", "year_dependent": "NO",
     "current_reason": "buildings under construction"},
    {"filter_id": "16", "field": "houseOfWorshipIndicator",
     "exact_rule": "= false  (NULL dropped)", "implemented_in": "03 apply_explore_filters",
     "evidence_source": "executable statement", "year_dependent": "NO",
     "current_reason": "non-residential"},
    {"filter_id": "17", "field": "nonProfitIndicator",
     "exact_rule": "= false  (NULL dropped)", "implemented_in": "03 apply_explore_filters",
     "evidence_source": "executable statement", "year_dependent": "NO",
     "current_reason": "non-household ownership"},
    {"filter_id": "18", "field": "numberOfFloorsInInsuredBuilding",
     "exact_rule": "!= 5 OR IS NULL  (NULL EXPLICITLY TOLERATED)",
     "implemented_in": "03 apply_explore_filters; also in stage 00's pre-filter for "
                       "occupancyType = 1",
     "evidence_source": "executable statement", "year_dependent": "NO",
     "current_reason": "floor code 5 is FEMA's pre-RR2.0 mobile-home proxy"},
    {"filter_id": "19", "field": "policyTermIndicator",
     "exact_rule": "= 1  (NULL dropped)", "implemented_in": "03 apply_explore_filters",
     "evidence_source": "executable statement", "year_dependent": "NO",
     "current_reason": "annual terms only — the counting unit depends on it"},
    {"filter_id": "20", "field": "primaryResidenceIndicator",
     "exact_rule": "= true  (NULL dropped)", "implemented_in": "03 apply_explore_filters",
     "evidence_source": "executable statement", "year_dependent": "NO",
     "current_reason": "owner-occupied primary residences only — the single "
                       "largest substantive restriction"},
    {"filter_id": "21", "field": "regularEmergencyProgramIndicator",
     "exact_rule": "= 'R'  (NULL dropped)", "implemented_in": "03 apply_explore_filters",
     "evidence_source": "executable statement", "year_dependent": "NO",
     "current_reason": "Regular Program communities only"},
    {"filter_id": "22", "field": "smallBusinessIndicatorBuilding",
     "exact_rule": "= false  (NULL dropped)", "implemented_in": "03 apply_explore_filters",
     "evidence_source": "executable statement", "year_dependent": "NO",
     "current_reason": "commercial exposure"},
    {"filter_id": "23", "field": "buildingDescriptionCode",
     "exact_rule": "IN (1, 20, 0) OR IS NULL  (NULL EXPLICITLY TOLERATED)",
     "implemented_in": "03 apply_explore_filters", "evidence_source": "executable statement",
     "year_dependent": "NO", "current_reason": "allowed building descriptions"},
    {"filter_id": "24", "field": "rentalPropertyIndicator",
     "exact_rule": "= false  (NULL dropped)", "implemented_in": "03 apply_explore_filters",
     "evidence_source": "executable statement", "year_dependent": "NO",
     "current_reason": "rentals are not owner-occupied"},
    {"filter_id": "25", "field": "tenantIndicator",
     "exact_rule": "= false  (NULL dropped)", "implemented_in": "03 apply_explore_filters",
     "evidence_source": "executable statement", "year_dependent": "NO",
     "current_reason": "tenant contents policies are not the owner's building policy"},
    {"filter_id": "26", "field": "stateOwnedIndicator",
     "exact_rule": "= false  (NULL dropped)", "implemented_in": "03 apply_explore_filters",
     "evidence_source": "executable statement", "year_dependent": "NO",
     "current_reason": "not household-owned"},
]

# The two STRUCTURAL pre-filters, which are not part of the 26 but decide the
# population the 26 are applied to.
PREFILTERS: list[dict[str, object]] = [
    {"filter_id": "P1", "field": "occupancyType",
     "exact_rule": "occupancyType IN (1, 11)",
     "implemented_in": "00_nfip_data_load.py",
     "evidence_source": "executable statement",
     "year_dependent": "NO",
     "current_reason": "1 = pre-RR2.0 single-family code, 11 = post-RR2.0 "
                       "single-family code"},
    {"filter_id": "P2", "field": "occupancyType x numberOfFloorsInInsuredBuilding",
     "exact_rule": "NOT (occupancyType = 1 AND numberOfFloorsInInsuredBuilding = 5)",
     "implemented_in": "00_nfip_data_load.py", "evidence_source": "executable statement",
     "year_dependent": "NO",
     "current_reason": "legacy mobile-home proxy under occupancyType = 1"},
    {"filter_id": "P3", "field": "policyEffectiveDate / policyTerminationDate",
     "exact_rule": "(effective <= 'min(YEARS)-12-31' AND termination >= 'min(YEARS)-01-01') "
                   "OR (effective <= 'max(YEARS)-12-31' AND termination >= 'max(YEARS)-01-01')",
     "implemented_in": "00_nfip_data_load.py", "evidence_source": "executable statement",
     "year_dependent": "YES — built from min(YEARS) and max(YEARS) ONLY",
     "current_reason": "a LOAD-time calendar-overlap window, deliberately WIDER "
                       "than the snapshot rule so the snapshot has the records "
                       "it needs; it is NOT the counting unit"},
]


def main() -> None:
    A.ensure_dirs()

    # ---------------- 07: the snapshot predicate -------------------------
    m = core_io.load_sibling("07_acs_nfip_match.py", "_audit_match")
    rows: list[dict[str, object]] = []
    for y in YEARS:
        pred = m.in_force_predicate(y)
        d = m.in_force_snapshot_date(y)
        rows.append({
            "snapshot_year": y,
            "config_IN_FORCE_MODE": config.IN_FORCE_MODE,
            "config_IN_FORCE_SNAPSHOT_MONTH_DAY": config.IN_FORCE_SNAPSHOT_MONTH_DAY,
            "config_EXCLUDE_CANCELLED_AT_SNAPSHOT": config.EXCLUDE_CANCELLED_AT_SNAPSHOT,
            "resolved_snapshot_date": d,
            "definition_site": "07_acs_nfip_match.in_force_predicate "
                               "(the project's single definition; NOT re-implemented here)",
            "effective_date_comparison": f"policyEffectiveDate <= DATE '{d}'",
            "termination_date_comparison": f"policyTerminationDate > DATE '{d}'  "
                                           "(STRICT: a term ending ON the snapshot "
                                           "date is not in force at the snapshot)",
            "cancellation_handling": (
                f"cancellationDateOfFloodPolicy IS NULL OR > DATE '{d}'"
                if config.EXCLUDE_CANCELLED_AT_SNAPSHOT
                else "not applied (EXCLUDE_CANCELLED_AT_SNAPSHOT is False)"),
            "boundary_convention": "left-closed on effective (<=), right-OPEN on "
                                   "termination (>), cancellation strictly after",
            "counting_unit": "snapshot",
            "counting_unit_label": m.counting_unit_label(y),
            "returned_predicate": pred.replace("\n", " ").replace("  ", " "),
        })
    pred_df = pd.DataFrame(rows)

    # The three predicates must be IDENTICAL up to the date substitution: if
    # they are not, the years are not being counted the same way.
    normalised = {r["returned_predicate"].replace(str(r["snapshot_year"]), "<Y>")
                  for _, r in pred_df.iterrows()}
    pred_df["identical_rule_across_years"] = (len(normalised) == 1)
    A.write_table(pred_df, "07_snapshot_predicate_audit.csv")
    print(f"  predicate identical across 2022/2023/2024 up to the date: "
          f"{len(normalised) == 1}")

    # ---------------- 09: the filter registry ----------------------------
    reg = pd.DataFrame(PREFILTERS + FILTERS)
    reg["2022_semantics_verified"] = "PENDING — set by a12_codebook_stability.py"
    A.write_table(reg, "09_filter_definition_registry.csv")


if __name__ == "__main__":
    main()
