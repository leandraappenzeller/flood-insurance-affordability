"""
A00 — the stop-the-line issue log.

One row per inconsistency found anywhere in the audit. Rewritten in full on
every run so the file always reflects the complete, current set; nothing is
silently dropped, and a resolved issue keeps its row with status RESOLVED.

SEVERITY
  BLOCKER   the audit cannot proceed, or a frozen result is at risk
  MATERIAL  a real difference that changes what may be concluded or built
  MINOR     a defect with no effect on any number
  INFO      recorded state, not a defect
"""
from __future__ import annotations

import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit_lib as A

ISSUES: list[dict[str, str]] = [
    # ------------------------------------------------------------ INFO
    dict(issue_id="EQ22-001", severity="MATERIAL", phase="2 immutable reference state",
         file_or_dataset="config.py (NFIP_PATH)",
         expected="an absolute path to the raw OpenFEMA extract that exists on this machine",
         observed=r"C:\Users\User\OneDrive - Appenzellers.ch\...\FimaNfipPoliciesV2.parquet "
                  "— a user profile that does not exist here. The file itself IS present at "
                  "data/raw/FimaNfipPoliciesV2.parquet.",
         evidence="01_frozen_reference_manifest.csv rows config.NFIP_PATH / "
                  "config.NFIP_PATH_exists = False",
         possible_explanation="the path was set on a different machine and never re-pointed; "
                              "stages 00 and 03 have not been re-run on this machine since",
         impact_on_2022="stages 00 and 03 CANNOT run in production as configured. The audit "
                        "worked around it in the shadow only.",
         impact_on_2023_2024="the frozen 2023/2024 artefacts are unaffected — they already "
                             "exist — but they cannot be regenerated without fixing this",
         automatic_fix_applied="NO (production untouched). The shadow config points at "
                               "data/raw/FimaNfipPoliciesV2.parquet.",
         recommended_next_step="re-point config.NFIP_PATH at the repository's own "
                               "data/raw/FimaNfipPoliciesV2.parquet, or make it relative",
         status="OPEN — AUTHOR REVIEW REQUIRED"),

    dict(issue_id="EQ22-002", severity="INFO", phase="2 immutable reference state",
         file_or_dataset="git working tree",
         expected="a clean tree, so the frozen artefacts correspond to a commit",
         observed="16 modified files (including src/04, 05, 06, 11_SQ3_equity, 11b, 11c, "
                  "13_figures and six test files), 106 deletions and 67 untracked paths "
                  "relative to HEAD 40736af",
         evidence="01_frozen_reference_manifest.csv, git_working_tree_clean = False",
         possible_explanation="the Equity reconstruction is committed only in part",
         impact_on_2022="the audit's reference is the WORKING TREE, not HEAD. Every "
                        "statement about 'the current code' in this audit means the "
                        "working tree.",
         impact_on_2023_2024="the frozen SQ3 tables were produced by working-tree code, so "
                             "they cannot presently be tied to a commit",
         automatic_fix_applied="NO",
         recommended_next_step="commit the reconstruction before any 2022 work begins, so "
                               "the extension has a stable baseline to be measured against",
         status="OPEN — AUTHOR REVIEW REQUIRED"),

    # ------------------------------------------------------- pair logic
    dict(issue_id="EQ22-003", severity="MATERIAL", phase="8 pair-assumption inventory",
         file_or_dataset="src/00_nfip_data_load.py (PRE-FILTER 2)",
         expected="a load-time window covering every configured analysis year",
         observed="the window is built from min(YEARS) and max(YEARS) ONLY, as a two-branch "
                  "OR. Correct for a pair; for YEARS = [2022, 2023, 2024] it would silently "
                  "drop a record overlapping only 2023.",
         evidence="04_pair_assumption_inventory.csv, src/00_nfip_data_load.py:153-161; "
                  "06_snapshot_completeness_raw_vs_stage00.csv shows the pair case is complete",
         possible_explanation="written for a two-year design and never generalised",
         impact_on_2022="NONE under the pairwise design this audit uses. It is the reason a "
                        "three-year production configuration is forbidden.",
         impact_on_2023_2024="none",
         automatic_fix_applied="NO",
         recommended_next_step="if a three-year configuration is ever wanted, replace the "
                               "two-branch OR with a per-year OR over all of YEARS",
         status="OPEN — DESIGN CONSTRAINT, DOCUMENTED"),

    dict(issue_id="EQ22-004", severity="MATERIAL", phase="13/14 filter lineage",
         file_or_dataset="src/03_nfip_filters_applied.py (apply_explore_filters)",
         expected="the per-filter 13-26 breakdown to account for every record the combined "
                  "13-26 filter removes",
         observed="in shadow run B (YEARS = [2022, 2023]) the combined row ends at 8,021,860 "
                  "while the per-filter chain ends at 8,022,027 — 167 removed records that "
                  "no filter row claims. Run A shows no gap.",
         evidence="shadow B stage-03 console; 10b_stage03_explore_filter_null_divergence.csv; "
                  "10d_explore_filter_nulls_by_column_and_year.csv",
         possible_explanation="the APPLIED filter is a SQL conjunction, in which NULL = false "
                              "is NULL and the record is dropped; the printed breakdown uses "
                              "pandas `~flag.fillna(False)`, which KEEPS the same records. The "
                              "only column involved is condominiumCoverageTypeCode, whose NULLs "
                              "sit almost entirely in 2021-effective records (5,335 of 5,444 "
                              "for effective years 2019+).",
         impact_on_2022="NONE on the sample — the SQL decides it, and the SQL is right. The "
                        "2022 and 2023 SNAPSHOT populations contain no such record at all, "
                        "because every snapshot policy is effective in its own year. The "
                        "effect is confined to the printed attrition report for the pair "
                        "population.",
         impact_on_2023_2024="none observed; the gap is zero for that pair",
         automatic_fix_applied="NO — production defect, reported not repaired",
         recommended_next_step="make the breakdown drop NULLs exactly as the conjunction does "
                               "(or add an explicit 'NULL in a required field' row), so the "
                               "report reconciles in every pair",
         status="OPEN — AUTHOR REVIEW REQUIRED"),

    dict(issue_id="EQ22-005", severity="MATERIAL", phase="8 / 51 model reuse",
         file_or_dataset="src/sq3_equity_core.py:120-121 (YEAR, YEAR_BASE)",
         expected="the Equity spine to follow config.YEARS like the rest of the pipeline",
         observed="YEAR = 2024 and YEAR_BASE = 2023 are module constants, and "
                  "build_equity_frame() aliases the baseline columns with a literal '_2023' "
                  "suffix (BASELINE_SUFFIX).",
         evidence="04_pair_assumption_inventory.csv; src/sq3_equity_core.py:120, 121, 282",
         possible_explanation="the reconstruction froze one pair deliberately; "
                              "sq3_changes_core.FUTURE_PAIR_RULE anticipates the extension "
                              "but does not implement it",
         impact_on_2022="the four H6b models CANNOT be produced for 2022->2023 by "
                        "configuration alone. The audit rebinds the two constants and the "
                        "PROC_DIR at import time and calls the frozen fitters unchanged; the "
                        "adapter is validated by reproducing the frozen 23->24 estimates.",
         impact_on_2023_2024="none — production is untouched",
         automatic_fix_applied="NO in production. A diagnostic adapter is used in the shadow.",
         recommended_next_step="promote YEAR/YEAR_BASE to parameters of build_equity_frame() "
                               "and derive BASELINE_SUFFIX from YEAR_BASE",
         status="OPEN — IMPLEMENTATION-ARCHITECTURE LIMITATION"),

    dict(issue_id="EQ22-006", severity="MATERIAL", phase="24 ACS pipeline",
         file_or_dataset="src/04_acs_data_load.py (ACS_VINTAGE)",
         expected="a vintage entry for every analysis year the project might use",
         observed="ACS_VINTAGE = {2023: 2023, 2024: 2024}. Analysis year 2022 raises KeyError.",
         evidence="20_current_acs_dependency_registry.csv, acs_vintage_registry column",
         possible_explanation="the registry lists the two years the project has needed",
         impact_on_2022="the ONLY code change the entire audit required. The shadow adds "
                        "`2022: 2022  # ACS 2018-2022`. It changes no filter, construct or "
                        "formula.",
         impact_on_2023_2024="none",
         automatic_fix_applied="YES, in the shadow download environment only "
                               "(02_shadow_environment_manifest.csv records it)",
         recommended_next_step="add the 2022 row to the production registry if the extension "
                               "is approved",
         status="OPEN — TRIVIAL, ONE LINE"),

    # ------------------------------------------------ substantive 2022
    dict(issue_id="EQ22-007", severity="MATERIAL", phase="16/17 rating-regime composition",
         file_or_dataset="raw NFIP extract, 2022-12-31 snapshot",
         expected="a policy book coded the same way as the 2023 and 2024 snapshots",
         observed="15.55% of the filtered 2022 snapshot carries the LEGACY single-family "
                  "occupancy code (occupancyType = 1) and a legacy rateMethod; the 2023 and "
                  "2024 snapshots carry NONE. rateMethod = 'RatingEngine' is 84.45% in 2022 "
                  "against 99.9994% and 99.9996%. subsidizedRateType is populated for 15.55% "
                  "of 2022 records and is 100% NULL in both later years.",
         evidence="12_nfip_codebook_stability.csv; 13_occupancy_type_transition.csv; "
                  "14_rating_regime_composition.csv",
         possible_explanation="the Risk Rating 2.0 transition. OFFICIAL TIMELINE NOT VERIFIED "
                              "IN THIS AUDIT — no FEMA rollout date is asserted anywhere, and "
                              "no record is described as having switched rating method.",
         impact_on_2022="the 2022 snapshot is a MIXED legacy/RR2.0 book. Levels remain "
                        "measurable; a 2022->2023 CHANGE is measured across a regime "
                        "recomposition and cannot be read as a behavioural adjustment alone.",
         impact_on_2023_2024="none — both are effectively pure RR2.0",
         automatic_fix_applied="NO — nothing is excluded on this basis",
         recommended_next_step="report every 2022->2023 change beside the regime-composition "
                               "table, and never attribute it to household behaviour",
         status="OPEN — SUBSTANTIVE FINDING, AUTHOR DECISION"),

    dict(issue_id="EQ22-008", severity="MATERIAL", phase="19/20 deductible and contents",
         file_or_dataset="buildingDeductibleCode / contentsDeductibleCode, 2022 snapshot",
         expected="one deductible code menu across the three snapshots",
         observed="building codes '3' ($3,000, 0.25%) and '4' ($4,000, 0.08%) appear in 2022 "
                  "and in neither later year; contents codes '3', '4' and 'G' likewise. "
                  "Contents code 'F' ($1,250) is 10.24% of 2022 policies, 0.0002% of 2023 and "
                  "absent in 2024. Building 'F' falls 56.04% -> 52.63% -> 52.52% while "
                  "building '2' ($2,000) rises 27.03% -> 30.66% -> 30.59%.",
         evidence="16_deductible_2022_comparability.csv; 12_nfip_codebook_stability.csv",
         possible_explanation="the same regime recomposition as EQ22-007 — the legacy and "
                              "RR2.0 books offer different deductible menus",
         impact_on_2022="EVERY code observed in 2022 IS in the canonical DEDUCTIBLE_MAP, so "
                        "nothing is silently unmapped and the dollar construct is well "
                        "defined. But the 2022->2023 movement in the building deductible "
                        "distribution is an order of magnitude larger than the 2023->2024 "
                        "movement and is concentrated exactly where the menu changed.",
         impact_on_2023_2024="none",
         automatic_fix_applied="NO",
         recommended_next_step="treat DII_building 2022->2023 as COMPARABLE WITH QUALIFICATION "
                               "and report the code-share table beside it",
         status="OPEN — SUBSTANTIVE FINDING, AUTHOR DECISION"),

    dict(issue_id="EQ22-009", severity="MINOR", phase="12 effective-date lower bound",
         file_or_dataset="src/03_nfip_filters_applied.py:96",
         expected="a comment that matches the expression beside it",
         observed="`POLICY_EFFECTIVE_DATE_MIN_YEAR: int = ANALYSIS_YEAR_MIN - 1  # = 2022`. "
                  "The expression is pair-safe and resolves to 2021 for [2022, 2023]; the "
                  "trailing comment states the 2023/24 pair's value as if it were fixed.",
         evidence="04_pair_assumption_inventory.csv; shadow B stage 03 printed "
                  "'policyEffectiveDate < 2021'",
         possible_explanation="a value annotation that aged with the configuration",
         impact_on_2022="none on any number", impact_on_2023_2024="none",
         automatic_fix_applied="NO",
         recommended_next_step="drop the '# = 2022' annotation or make it '# = min(YEARS) - 1'",
         status="OPEN — COSMETIC"),

    dict(issue_id="EQ22-010", severity="MINOR", phase="21 policy-variable comparability",
         file_or_dataset="buildingReplacementCost",
         expected="stable missingness across snapshots",
         observed="missing for 11.24% of the 2022 snapshot, 19.61% of 2023 and 26.98% of 2024 "
                  "— a monotone drift of more than a factor of two",
         evidence="15_policy_variable_comparability.csv",
         possible_explanation="progressive change in what the redacted extract reports; "
                              "NOT ESTABLISHED from any FEMA source in this audit",
         impact_on_2022="affects the CDI_ratio ROBUSTNESS variant only. No primary Equity "
                        "margin and no headline CDI uses this field, and sq2_core already "
                        "documents the 2023/2024 rates.",
         impact_on_2023_2024="already present and already documented upstream",
         automatic_fix_applied="NO",
         recommended_next_step="if the coverage/replacement-cost ratio is ever extended to "
                               "2022, state the three missingness rates beside it",
         status="OPEN — DOCUMENTED, LOW IMPACT"),

    dict(issue_id="EQ22-011", severity="MINOR", phase="17 rating-regime composition",
         file_or_dataset="postFIRMConstructionIndicator / grandfatheringTypeCode",
         expected="stable composition for fields used as controls or context",
         observed="postFIRMConstructionIndicator true: 54.50% (2022), 49.08% (2023), 44.51% "
                  "(2024). grandfatheringTypeCode NULL: 11.24%, 19.61%, 26.98% — the same "
                  "series as buildingReplacementCost missingness.",
         evidence="14_rating_regime_composition.csv",
         possible_explanation="these are legacy-rating-derived fields being progressively "
                              "left unpopulated under RR2.0. NOT ESTABLISHED from a FEMA source.",
         impact_on_2022="neither field is in any primary H6a or H6b design, so no frozen or "
                        "diagnostic estimate depends on them. They must not be used as "
                        "cross-year controls.",
         impact_on_2023_2024="same drift already present between the two frozen years",
         automatic_fix_applied="NO",
         recommended_next_step="do not introduce either field as a cross-year control",
         status="OPEN — DOCUMENTED, LOW IMPACT"),

    dict(issue_id="EQ22-012", severity="MATERIAL", phase="6 running the existing code",
         file_or_dataset="data/reference/cpi_u_reference.csv",
         expected="a CPI-U annual average for every analysis year the pipeline deflates with",
         observed="the file holds 1994, 2016, 2023 and 2024 only. Shadow run B stopped at "
                  "09_SQ1_national.py with: \"has no CPI-U value for year(s) [2022]\".",
         evidence="shadow B 09_SQ1_national_console.txt; core_io.load_cpi_u raises rather "
                  "than falling back, which is why this surfaced as a sentence and not as a "
                  "silently wrong deflator",
         possible_explanation="the reference table was populated for the years the frozen "
                              "analysis needed",
         impact_on_2022="stage 09 CANNOT run for 2022 until the row is added. It is a "
                        "REFERENCE-DATA gap, not a code defect, and the guard behaved exactly "
                        "as designed.",
         impact_on_2023_2024="none",
         automatic_fix_applied="YES, in the SHADOW ONLY. The BLS-published annual average for "
                               "CUUR0000SA0 2022 = 292.655 was retrieved from the BLS public "
                               "API v2 (annualaverage=true, period M13) on 2026-08-20 and "
                               "added to the shadow copy. The SAME request returned 304.702 "
                               "for 2023 and 313.689 for 2024, reproducing the frozen rows "
                               "exactly — which is what makes the 2022 value trustworthy "
                               "rather than assumed. The production file is unchanged.",
         recommended_next_step="add the 2022 row to data/reference/cpi_u_reference.csv with "
                               "its retrieval date if the extension is approved",
         status="OPEN — REFERENCE DATA REQUIRED"),

    # ------------------------------------------- diagnostic defects
    dict(issue_id="EQ22-D01", severity="MINOR", phase="5 shadow environment",
         file_or_dataset="scripts/equity_2022_audit/a02_shadow_setup.py",
         expected="the shadow config to be written with the real NFIP path",
         observed="re.sub read the Windows path's backslashes as escape templates "
                  "(`re.error: bad escape \\U`)",
         evidence="first run of a02 aborted before writing any shadow",
         possible_explanation="a string replacement where a callable was needed",
         impact_on_2022="none — the defect prevented the shadow from being built at all",
         impact_on_2023_2024="none",
         automatic_fix_applied="YES — DIAGNOSTIC DEFECT FOUND AND FIXED: the replacement is "
                               "now a lambda. Before: no shadow. After: both shadows built "
                               "with the correct NFIP_PATH (verified by grep).",
         recommended_next_step="none", status="RESOLVED"),

    dict(issue_id="EQ22-D02", severity="MATERIAL", phase="25 ACS metadata",
         file_or_dataset="scripts/equity_2022_audit/a20_acs_metadata.py",
         expected="a correct availability verdict per ACS variable",
         observed="the first pass reported 16 variables 'BLOCKED — absent in 2022'. They were "
                  "the MOE (`...M`) and annotation (`...EA`, `...MA`) columns, and the same "
                  "pass reported them absent in 2023 and 2024 too — i.e. absent from the "
                  "vintages the FROZEN analysis was built from, which cannot be true.",
         evidence="first-pass verdict tally: COMPARABLE 57, BLOCKED 16, REVIEW 4",
         possible_explanation="variables.json for acs5 enumerates ESTIMATE variables; the "
                              "derived companions are served without being listed. A second "
                              "defect compounded it: the DATA endpoint requires an API key "
                              "and answers an unkeyed request with an HTML 'Missing Key' page, "
                              "which the first probe read as unavailability.",
         impact_on_2022="had it not been caught, the audit would have reported a fabricated "
                        "ACS blocker",
         impact_on_2023_2024="none",
         automatic_fix_applied="YES — DIAGNOSTIC DEFECT FOUND AND FIXED (twice). The script "
                               "now PROBES the live API with the project's key. Before: 16 "
                               "BLOCKED. After: 0 BLOCKED, 77 of 77 COMPARABLE (61 exactly, "
                               "16 differing only by the stated price year).",
         recommended_next_step="none", status="RESOLVED"),

    dict(issue_id="EQ22-D03", severity="MINOR", phase="7 positive control",
         file_or_dataset="the shadow harness (stdout redirection)",
         expected="stage 07 to run to completion",
         observed="UnicodeEncodeError: 'charmap' codec can't encode '\\u2713' — the stage "
                  "prints a tick character and the redirected stream defaulted to cp1252",
         evidence="first shadow A stage-07 run, exit 1 at 07_acs_nfip_match.py:1062",
         possible_explanation="a property of redirecting output to a file on Windows, not of "
                              "the production code, which runs in a UTF-8 console",
         impact_on_2022="none once fixed",
         impact_on_2023_2024="none",
         automatic_fix_applied="YES — DIAGNOSTIC DEFECT FOUND AND FIXED: PYTHONIOENCODING=utf-8 "
                               "is exported for every shadow run. Before: stage 07 aborted. "
                               "After: stages 07, 09 and 10 complete and reproduce production.",
         recommended_next_step="none", status="RESOLVED"),
]


def main() -> None:
    A.ensure_dirs()
    df = pd.DataFrame(ISSUES)
    for c in A.ISSUE_COLUMNS:
        if c not in df.columns:
            df[c] = ""
    df = df[A.ISSUE_COLUMNS].sort_values("issue_id")
    df.to_csv(A.ISSUE_LOG, index=False)
    print(f"  wrote {os.path.relpath(A.ISSUE_LOG, A.REPO_ROOT)} ({len(df)} rows)")
    print(df["severity"].value_counts().to_string())


if __name__ == "__main__":
    main()
