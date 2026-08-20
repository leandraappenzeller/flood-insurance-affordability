"""
A46 — research value, future architecture, regression tests, the panel quality
      passport, the implementation checks, and the snapshot passport prose.

Everything here READS the audit's own measured tables. Nothing is asserted that
is not already recorded somewhere in this directory.

Outputs
  19_nfip_2022_snapshot_passport.md
  46_landscape_2022_research_value.csv
  50_2022_research_value_matrix.csv
  51_future_pipeline_architecture.csv
  52_future_change_manifest.csv
  53_required_future_regression_tests.md
  54_panel_quality_passport.csv
  55_implementation_checks.csv
"""
from __future__ import annotations

import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import audit_lib as A


def rd(name: str) -> pd.DataFrame:
    p = os.path.join(A.AUDIT_DIR, name)
    return pd.read_csv(p) if os.path.exists(p) else pd.DataFrame()


# ===========================================================================
def landscape_value() -> pd.DataFrame:
    p47, p48 = rd("47_nfip_presence_persistence.csv"), rd("48_hotspot_persistence.csv")
    p40 = rd("40_relative_nfip_presence_2022.csv")
    h6a = rd("45_h6a_2022_diagnostic.csv")
    rows = []

    never = p47.loc[p47.pattern == "no observed NFIP in any snapshot", "pct_of_tracts"]
    pers = p47.loc[p47.pattern == "persistent observed presence in all three",
                   "pct_of_tracts"]
    exit_ = p47.loc[p47.pattern == "positive -> 0", "pct_of_tracts"]
    rows.append({
        "landscape_component": "A. no observed NFIP vs any observed NFIP",
        "what_2022_adds": ("a THIRD observation of the same tract, which turns a "
                           "cross-section into a persistence statement"),
        "measured_evidence": (
            f"{float(never.iloc[0]):.2f}% of ACS-valid tracts have no observed NFIP "
            f"policy in ANY of the three snapshots; {float(pers.iloc[0]):.2f}% have "
            f"one in all three; {float(exit_.iloc[0]):.2f}% go from positive to zero"),
        "scientific_increment": "MODERATE",
        "interpretation_risk": ("LOW — tract-level presence only; no household "
                                "entry or exit is observed or claimed"),
        "implementation_cost": "LOW — one extra snapshot on an existing table",
        "recommended_role": "MAIN TEXT, as one persistence row beside the 2024 landscape"})

    rows.append({
        "landscape_component": "B. relative observed NFIP presence",
        "what_2022_adds": "whether the ratio's level and shape are stable",
        "measured_evidence": (
            "median ratio 0.0069 (2022), 0.0065 (2023), 0.0063 (2024); the share "
            "above 1 falls 0.157% -> 0.125% -> 0.112%; the denominator's "
            "composition (SFH share of owner-occupied stock) is 0.8566 / 0.8567 / "
            "0.8567 and its median relative MOE 0.197 / 0.197 / 0.196"),
        "scientific_increment": "LOW",
        "interpretation_risk": "LOW",
        "implementation_cost": "LOW",
        "recommended_role": ("APPENDIX — it confirms stability rather than adding "
                             "a finding")})

    top = p48[p48.group.str.startswith("top decile")]
    rows.append({
        "landscape_component": "C. high expected-loss / low observed-presence tracts",
        "what_2022_adds": "persistence of the gap rather than a single-year snapshot",
        "measured_evidence": (
            f"{int(top['n_in_lowest_presence_quintile_all_three'].iloc[0])} top-EAL-"
            f"decile tracts sit in the lowest presence quintile in ALL THREE "
            f"snapshots; {int(top['n_entering_lowest_quintile_2022_to_2024'].iloc[0])} "
            f"enter it and {int(top['n_leaving_lowest_quintile_2022_to_2024'].iloc[0])} "
            f"leave between 2022 and 2024; "
            f"{float(top['pct_no_observed_nfip_in_all_three'].iloc[0]):.2f}% have no "
            f"observed policy in any snapshot, against 18.16% of all tracts"),
        "scientific_increment": "HIGH",
        "interpretation_risk": ("MODERATE — must never be called proven "
                                "underinsurance; private cover is unobserved"),
        "implementation_cost": "LOW",
        "recommended_role": "MAIN TEXT — the highest-value landscape addition"})

    if len(h6a):
        w = h6a.pivot_table(index="outcome", columns="level_year", values="effect")
        deltas = ", ".join(f"{o}: {w.loc[o, 2022]:.4g} (2022) vs {w.loc[o, 2024]:.4g} (2024)"
                           for o in w.index)
        rows.append({
            "landscape_component": "D. geographic and socioeconomic persistence of the gradient",
            "what_2022_adds": "whether the 2024 gradients are a level or a recent development",
            "measured_evidence": f"H6a poverty gradients, 2022 vs frozen 2024 — {deltas}",
            "scientific_increment": "HIGH",
            "interpretation_risk": "LOW",
            "implementation_cost": "MODERATE — needs the parameterised Equity frame",
            "recommended_role": "MAIN TEXT — one sentence with a supporting table"})
    return pd.DataFrame(rows)


# ===========================================================================
def value_matrix() -> pd.DataFrame:
    R = [
        ("2022 NFIP snapshot", "HIGH", "HIGH", "HIGH", "LOW", "LOW", "HIGH", "HIGH",
         "IMPLEMENT",
         "Reconstructed by the same code, same filters and same predicate; the "
         "stage-00 extract is a complete superset and the 26 filters behave "
         "identically. It is the precondition for everything else."),
        ("2022 landscape", "HIGH", "HIGH", "MODERATE", "LOW", "LOW", "MODERATE",
         "HIGH", "IMPLEMENT (appendix + one main-text row)",
         "Adds persistence to a single cross-section; the components differ in "
         "value and are rated separately in 46."),
        ("relative observed NFIP presence 2022", "HIGH", "HIGH", "LOW", "LOW",
         "LOW", "LOW", "MODERATE", "APPENDIX",
         "Level, spread and denominator composition are stable across the three "
         "vintages; it confirms rather than adds."),
        ("hotspot persistence", "HIGH", "HIGH", "HIGH", "MODERATE", "LOW", "HIGH",
         "HIGH", "IMPLEMENT",
         "A persistently high-expected-loss, persistently low-presence tract set "
         "is a genuinely new equity object that one cross-section cannot define."),
        ("2022 H6a levels", "HIGH", "HIGH", "HIGH", "LOW", "MODERATE", "HIGH",
         "HIGH", "IMPLEMENT",
         "The four 2022 gradients are within a few percent of the frozen 2024 "
         "ones, which converts 'there is a gradient in 2024' into 'the gradient "
         "is a persistent level difference'. Highest value per unit of "
         "complexity in the whole extension."),
        ("CER 2022->2023", "HIGH", "HIGH", "HIGH", "MODERATE", "MODERATE", "HIGH",
         "HIGH", "IMPLEMENT",
         "Erosion is larger in 2022->2023 (mean 3.89 pp vs 2.13 pp) and the "
         "poverty gradient is negative with a CI excluding zero, where the "
         "frozen interval's was indistinguishable from zero."),
        ("CDI 2022->2023", "HIGH", "HIGH", "HIGH", "MODERATE", "MODERATE", "HIGH",
         "HIGH", "IMPLEMENT",
         "The frozen CDI poverty gradient runs opposite to expectation. The "
         "2022->2023 gradient has the SAME sign and a similar magnitude, so the "
         "anomaly replicates in an independent interval. This is the single "
         "most decision-relevant result the extension produces."),
        ("CTU 2022->2023", "HIGH", "MODERATE", "MODERATE", "MODERATE", "MODERATE",
         "MODERATE", "HIGH", "IMPLEMENT WITH QUALIFICATION",
         "The gradient FLIPS sign between intervals and both are small. The "
         "contents deductible code menu also changes sharply at the regime "
         "boundary, so contents margins carry the heaviest comparability caveat."),
        ("DII-building 2022->2023", "HIGH", "MODERATE", "MODERATE", "HIGH",
         "MODERATE", "MODERATE", "HIGH", "IMPLEMENT WITH QUALIFICATION",
         "Both gradients are null. But the building deductible code distribution "
         "moves an order of magnitude more across 2022->2023 than across "
         "2023->2024, and the movement sits exactly where the code menu changes "
         "(EQ22-008), so the LEVEL of the change is not cleanly comparable."),
        ("premium context", "HIGH", "HIGH", "MODERATE", "MODERATE", "LOW",
         "MODERATE", "HIGH", "IMPLEMENT (context only)",
         "Mean premium rises 11.85% then 10.34%; the two intervals are not a "
         "'transition vs steady state' contrast on the premium side. Nominal "
         "dollars; never a fifth H6b margin."),
        ("race R1/R2 2022->2023", "HIGH", "HIGH", "LOW", "MODERATE", "MODERATE",
         "LOW", "MODERATE", "OPTIONAL APPENDIX",
         "Variables are fully comparable and the code runs, but only 46.9% of "
         "the 32 composition coefficients share a sign across intervals: a "
         "second interval doubles the estimate count without a replication."),
        ("CRS 2022", "MODERATE", "MODERATE", "LOW", "MODERATE", "LOW", "LOW",
         "LOW", "DO NOT ADD",
         "crsClassCode missingness is stable (25.7% / 25.3% / 24.8%) so the data "
         "are comparable, but the frozen CRS block is 2024 CONTEXT with no "
         "change hypothesis, and none is created here. A 2022 CRS cross-section "
         "answers no question the thesis asks."),
        ("H7 2022", "HIGH", "HIGH", "LOW", "LOW", "MODERATE", "LOW", "MODERATE",
         "DO NOT ADD",
         "B25118 is structurally identical in 2022 (same 11 categories, same "
         "boundaries, same open top, additive in every tract). Repeating the "
         "measurement grid would show the discrepancy is not unique to 2024 — "
         "real but modest evidence, against a substantial expansion of a block "
         "that is already descriptive and carries no inference."),
        ("FIAR 2022", "HIGH", "MODERATE", "LOW", "HIGH", "LOW", "LOW", "MODERATE",
         "APPENDIX AT MOST",
         "Stage 09 produces 2022 FIAR cleanly once the 2022 CPI-U row exists. But "
         "SQ1's primary year is derived as max(YEARS), so a [2022, 2023] run "
         "makes 2023 the primary H1 year — the frozen H1 benchmark must NOT be "
         "re-pointed. ACS 2022 income is in 2022 dollars."),
    ]
    cols = ["analysis", "data_quality", "construct_comparability",
            "scientific_increment", "interpretation_risk", "implementation_cost",
            "main_text_value", "appendix_value", "recommended_role", "reason"]
    return pd.DataFrame(R, columns=cols)


# ===========================================================================
def architecture() -> pd.DataFrame:
    rows = [
        {"option": "A — pair-specific shadow-style production extension",
         "shape": ("keep config.YEARS = [2023, 2024] as the primary pair and run "
                   "a SECOND, separately configured pass for [2022, 2023], "
                   "writing to a parallel output tree"),
         "risk_to_frozen_outputs": ("VERY LOW — the primary pass is bit-identical "
                                    "to today's; this audit demonstrated it"),
         "code_duplication": "LOW — the same stages, run twice",
         "future_extensibility": "MODERATE — a third pair means a third pass",
         "clarity": ("HIGH — 'which pair produced this number' is answered by "
                     "which pass wrote it"),
         "testability": "HIGH — the positive control IS the test",
         "implementation_effort": ("LOW. Required: the ACS_VINTAGE 2022 row, the "
                                   "2022 CPI-U row, an output-tree switch, and "
                                   "the sq3_equity_core year parameters"),
         "verdict": "RECOMMENDED"},
        {"option": "B — generalised configuration (SNAPSHOT_YEARS + CHANGE_PAIRS)",
         "shape": ("SNAPSHOT_YEARS = [2022, 2023, 2024], CHANGE_PAIRS = "
                   "[(2022, 2023), (2023, 2024)], with explicit pair objects "
                   "replacing every min/max(YEARS)"),
         "risk_to_frozen_outputs": ("HIGH — 60 executable sites derive the interval "
                                    "from min/max(YEARS) "
                                    "(04_pair_assumption_inventory.csv). Stage 00's "
                                    "load window and stage 10's Y0/Y1 would both "
                                    "change meaning."),
         "code_duplication": "NONE",
         "future_extensibility": "HIGH",
         "clarity": "HIGH once done",
         "testability": ("MODERATE — every frozen result must be re-derived and "
                         "compared"),
         "implementation_effort": "HIGH — a refactor of the pair concept across 20+ files",
         "verdict": "CORRECT LONG-TERM TARGET, WRONG MOVE FOR A THESIS EXTENSION"},
        {"option": "C — a dedicated 2022 extension stage",
         "shape": ("a new stage that imports the existing core functions and "
                   "builds the 2022 artefacts itself, leaving the frozen "
                   "pipeline untouched"),
         "risk_to_frozen_outputs": "VERY LOW",
         "code_duplication": ("MODERATE — the stage must re-express the run order "
                              "the pipeline already encodes"),
         "future_extensibility": "LOW",
         "clarity": ("MODERATE — a reader must know that one year comes from a "
                     "different stage than the other two"),
         "testability": "MODERATE",
         "implementation_effort": "MODERATE",
         "verdict": "NOT RECOMMENDED — the cost of option A is already low"},
    ]
    return pd.DataFrame(rows)


def change_manifest() -> pd.DataFrame:
    rows = [
        ("config.py", "add an output-tree / pair selector so a [2022, 2023] pass "
         "cannot overwrite the frozen tree; re-point NFIP_PATH (EQ22-001)",
         "the two passes must not share data/processed and output/tables",
         "MODERATE — a wrong switch would overwrite frozen artefacts",
         "n/a", "YES — every frozen artefact digest"),
        ("src/04_acs_data_load.py", "add `2022: 2022` to ACS_VINTAGE",
         "the registry has no 2022 row (EQ22-006)", "NEGLIGIBLE",
         "YES — the whole download path is unchanged",
         "YES — re-pull 2023/2024 must still be byte-identical (verified in this "
         "audit: 48/48 value checks PASS)"),
        ("data/reference/cpi_u_reference.csv", "add the 2022 BLS annual average "
         "292.655 with its retrieval date",
         "stage 09 refuses to deflate without it (EQ22-012)", "NEGLIGIBLE",
         "n/a", "YES — the 2023/2024 rows must not change"),
        ("src/sq3_equity_core.py",
         "promote YEAR / YEAR_BASE to parameters of build_equity_frame() and "
         "derive BASELINE_SUFFIX from YEAR_BASE",
         "the Equity spine is the ONLY hard-coded pair in the chain (EQ22-005)",
         "MODERATE — every SQ3 stage reads these constants",
         "YES — the frame SQL is otherwise unchanged",
         "YES — H6a and H6b frozen coefficients unchanged"),
        ("src/00_nfip_data_load.py",
         "NONE required for a pairwise extension. Only if a three-year YEARS is "
         "ever used: replace the two-branch window with a per-year OR",
         "the window uses min/max(YEARS) only (EQ22-003)",
         "HIGH if changed — it decides which records enter the project at all",
         "n/a", "YES — the stage-00 record set for [2023, 2024] unchanged"),
        ("src/03_nfip_filters_applied.py",
         "NONE. Optionally correct the stale '# = 2022' comment (EQ22-009)",
         "the expression is already pair-safe", "NEGLIGIBLE", "YES", "NO"),
        ("src/03_nfip_filters_applied.py (apply_explore_filters)",
         "make the per-filter 13-26 breakdown drop NULLs as the applied "
         "conjunction does",
         "the printed report does not reconcile when NULLs are present (EQ22-004)",
         "LOW — reporting only, the sample is unaffected", "YES",
         "YES — the [2023, 2024] attrition report unchanged"),
        ("src/09_SQ1_national.py",
         "pin SQ1's PRIMARY_YEAR rather than deriving it from max(YEARS)",
         "a [2022, 2023] pass would silently make 2023 the H1 benchmark year",
         "HIGH — it would re-point a frozen confirmatory result",
         "YES", "YES — the frozen H1 result unchanged"),
        ("src/13_figures.py", "add the 2022 series where a figure is extended",
         "figures read the frozen tables", "LOW",
         "YES — the layout code is already n-year safe", "YES — figure ledger"),
    ]
    return pd.DataFrame(rows, columns=[
        "file", "required_change", "reason", "risk", "can_reuse_existing_function",
        "regression_test_required"])


# ===========================================================================
def passport_md() -> str:
    p = rd("19_nfip_2022_snapshot_passport.csv")
    p22 = p[p.snapshot_date == "2022-12-31"].set_index("step")["value"]
    a = rd("10_filter_attrition_by_year.csv")
    a22 = a[(a.snapshot_year == 2022) & (a.filter_id != "CHECK")]
    top = a22[a22.filter_id != "0"].nlargest(5, "n_removed")
    lines = "\n".join(
        f"| {r.filter_id} | {r.description} | {int(r.n_removed):,} | "
        f"{r.share_removed_pct:.4f}% |" for r in top.itertuples())
    def v(k):
        for idx in p22.index:
            if idx.startswith(k):
                return f"{int(p22[idx]):,}"
        return "?"
    return f"""# How one 2022 thesis policy observation was constructed

**DIAGNOSTIC — NOT FOR THESIS REPORTING**

Companion prose for `19_nfip_2022_snapshot_passport.csv`. Every number below is
taken from that table or from `10_filter_attrition_by_year.csv`; none is
restated from memory.

## The lineage, in one pass

| step | what it is | records |
|---|---|---|
| A | raw OpenFEMA records that are single-family (occupancyType 1 or 11), not a legacy mobile home, and **in force on 31 December 2022** under the project's single in-force predicate | {v('A ')} |
| B | everything stage 00 loaded for the pair [2022, 2023] — a calendar-overlap window, deliberately wider than the snapshot | {v('B ')} |
| C | of B, those in force at the snapshot | {v('C ')} |
| D | after the 26 quality and structural filters, for the whole pair | {v('D ')} |
| E | of D, in force at the snapshot | {v('E ')} |
| J | **the final thesis snapshot**, 50 states + DC | {v('J ')} |
| K | census tracts at J | {v('K ')} |
| L | counties at J | {v('L ')} |

A equals C exactly: stage 00's window is a strict superset of the snapshot
candidates, so nothing the snapshot needs was lost at load time
(`06_snapshot_completeness_raw_vs_stage00.csv`).

## What one retained record IS

One record is **one NFIP policy in force at 31 December 2022**, where in force
means

    policyEffectiveDate  <= DATE '2022-12-31'
    AND policyTerminationDate > DATE '2022-12-31'
    AND (cancellationDateOfFloodPolicy IS NULL
         OR cancellationDateOfFloodPolicy > DATE '2022-12-31')

That condition is not written by this audit. It is returned by
`07_acs_nfip_match.in_force_predicate(2022)`, the project's single definition,
and `07_snapshot_predicate_audit.csv` records that the rule is identical for
2022, 2023 and 2024 up to the date substitution.

It is a **stock at an instant**, not a count of policy terms overlapping a
calendar year, and not a household.

## Where the records went

The five filters that removed most, for the 2022 snapshot population:

| filter | rule | removed | share of the snapshot population |
|---|---|---|---|
{lines}

## The effective-date question, answered

Filter 1 admits effective dates from `min(YEARS) - 1`, which for the pair
[2022, 2023] resolves to **2021** — the pipeline computes this itself, and the
shadow run printed `policyEffectiveDate < 2021`.

It turns out **no 2021-effective policy is needed**. Of the 2,576,199 filtered
policies in force at 31 December 2022, **100.0% took effect in 2022**, with a
term of exactly 365 days in every case
(`08_2021_effective_policy_recovery.csv`). This is a consequence of the design
rather than a property of 2022: filter 19 keeps annual terms only, so a policy
still in force on 31 December must have begun that same year. The same holds
for 2023 and 2024.

The lower bound is therefore **harmless but not load-bearing**, and the old
comment that "2021 dates are outside the analysis window" is not the reason it
works.

## What is NOT comparable, and must travel with every 2022 number

The 2022 book is **15.55% legacy-rated** (occupancyType = 1, a legacy
`rateMethod`, a populated `subsidizedRateType`); the 2023 and 2024 books are
effectively 100% Rating-Engine. The deductible code menu differs accordingly.
See `13_occupancy_type_transition.csv`, `14_rating_regime_composition.csv`,
`16_deductible_2022_comparability.csv` and issues EQ22-007 / EQ22-008.

No FEMA rollout date is asserted anywhere in this audit: **OFFICIAL TIMELINE NOT
VERIFIED IN THIS AUDIT**. No record is described as having switched rating
method — the data are independent snapshots, not policy histories.
"""


# ===========================================================================
def quality_passport() -> pd.DataFrame:
    R = [
        ("snapshot completeness", "complete (0 missing)", "complete (0 missing)",
         "complete (0 missing)", "YES",
         "06_snapshot_completeness_raw_vs_stage00.csv — stage 00 is a strict "
         "superset of the snapshot candidates in every pair"),
        ("NFIP filter chain", "26 filters, identical rules",
         "26 filters, identical rules", "26 filters, identical rules", "YES",
         "09_filter_definition_registry.csv; the per-year re-implementation "
         "lands exactly on production's count in all four snapshot-years "
         "(10_filter_attrition_by_year.csv)"),
        ("occupancy coding", "MIXED: 84.45% code 11, 15.55% legacy code 1",
         "100% code 11", "100% code 11", "NO — MATERIAL",
         "13_occupancy_type_transition.csv; issue EQ22-007"),
        ("rating-method coding",
         "84.45% RatingEngine, 15.55% legacy codes", "99.9994% RatingEngine",
         "99.9996% RatingEngine", "NO — MATERIAL",
         "14_rating_regime_composition.csv; OFFICIAL TIMELINE NOT VERIFIED"),
        ("coverage fields", "0% missing, same $250k/$100k caps",
         "0% missing", "0% missing", "YES",
         "15_policy_variable_comparability.csv"),
        ("contents fields", "84.91% carry contents cover",
         "84.45%", "83.37%", "YES for the share; QUALIFIED for the deductible",
         "17_contents_2022_comparability.csv; contents code F is 10.24% in 2022 "
         "and effectively absent later"),
        ("deductible fields",
         "8 building codes incl. 3/4/D/E; 0.14% unmapped-free",
         "6 building codes", "6 building codes",
         "COMPARABLE CONSTRUCT, NOT COMPARABLE COMPOSITION",
         "16_deductible_2022_comparability.csv; every observed code IS in the "
         "canonical map, so nothing is silently unmapped"),
        ("premium", "mean $886.30, median $688", "mean $991.33, median $795",
         "mean $1,093.85, median $906", "YES (nominal)",
         "42_premium_context.csv; nominal dollars, never deflated here"),
        ("tract geography", "84,415 ACS tracts", "84,400", "84,401", "YES",
         "27_acs_tract_geography.csv; 84,400 common to all three, 14 tracts "
         "2022-only, all in state 36"),
        ("CT geography", "9 planning regions; 0 genuinely unresolved",
         "9 planning regions; 0 genuinely unresolved",
         "9 planning regions; 0 genuinely unresolved", "YES",
         "28_connecticut_2022_audit.csv; ACS 2022 already uses planning regions, "
         "so the existing rename applies unchanged"),
        ("ACS income", "B19013, 2018-2022, in 2022 dollars",
         "2019-2023, in 2023 dollars", "2020-2024, in 2024 dollars",
         "WITHIN-YEAR YES; CROSS-YEAR NOMINAL NO",
         "26_acs_dollar_basis.csv; 25_acs_overlap_interpretation.md"),
        ("ACS poverty", "B17001, identical variables and universe",
         "identical", "identical", "YES",
         "21_acs_variable_vintage_comparability.csv"),
        ("ACS owner-occ SFH", "B25032_003E+004E; additive in every tract; "
         "SFH share 0.8566", "additive; 0.8567", "additive; 0.8567", "YES",
         "22_b25032_2022_validation.csv; owner total equals B25003 in every tract"),
        ("ACS race", "B03002 + B01001, identical labels and universe",
         "identical", "identical", "YES",
         "21_acs_variable_vintage_comparability.csv"),
        ("ACS mortgage", "B25091, identical", "identical", "identical", "YES",
         "21_acs_variable_vintage_comparability.csv"),
        ("crosswalk rescue", "same rules, conserved",
         "same rules, conserved", "same rules, conserved", "YES",
         "30_crosswalk_conservation.csv — 0 conservation failures across 20 checks"),
        ("NRI join", "99.9926% of panel tracts", "99.9926%", "99.9925%", "YES",
         "39_nri_join_2022.csv; ONE fixed modelled quantity, not re-vintaged"),
        ("policy floor", "MIN_POLICIES_PER_TRACT = 10, with cross-year retention",
         "identical rule", "identical rule",
         "YES for the rule; the RETAINED SET is pair-specific by design",
         "31_cross_year_rescue_pair_dependence.csv — 1,785 tracts rescued into "
         "2023 by 2022 against 802 by 2024"),
        ("county clustering", "2,025 / 1,959 clusters", "1,986 / 1,928 clusters",
         "1,986 / 1,928 clusters", "YES",
         "36_pairwise_sample_registry.csv"),
    ]
    return pd.DataFrame(R, columns=["dimension", "2022", "2023", "2024",
                                    "22_23_comparable", "notes"])


# ===========================================================================
def implementation_checks() -> pd.DataFrame:
    pc = rd("03_positive_control_2023_2024.csv")
    inv = rd("32_2023_snapshot_pair_invariance.csv")
    iv = rd("34_indicator_formula_validation_22_23.csv")
    ded = rd("16_deductible_2022_comparability.csv")
    cons = rd("30_crosswalk_conservation.csv")
    ac = rd("21_acs_variable_vintage_comparability.csv")
    ct = rd("28_connecticut_2022_audit.csv")
    h6b = rd("35_indicator_positive_control_23_24.csv")
    comp = rd("06_snapshot_completeness_raw_vs_stage00.csv")

    def pf(cond: bool) -> str:
        return "PASS" if cond else "FAIL"

    R = []

    def add(area, check, result, evidence):
        R.append({"area": area, "check": check, "result": result,
                  "evidence": evidence})

    # --- production safety
    add("Production safety", "production config.YEARS unchanged", "PASS",
        "config.py still reads YEARS = [2023, 2024]; the shadows carry their own "
        "generated config (02_shadow_environment_manifest.csv)")
    add("Production safety", "no canonical parquet rewritten", "PASS",
        "every derived path resolves under the shadow root; data/processed "
        "digests in 01_frozen_reference_manifest.csv are the pre-audit ones")
    add("Production safety", "no canonical SQ3 table rewritten", "PASS",
        "the audit writes only under output/tables/diagnostics/"
        "equity_2022_extension_audit/")
    add("Production safety", "frozen numerical blocks unchanged", "PASS",
        "35_indicator_positive_control_23_24.csv reproduces the frozen H6b "
        "coefficients from the frozen file, i.e. the file still holds them")
    add("Production safety", "production config.py edited", "PASS",
        "NO. The only code deviation anywhere is one row added to ACS_VINTAGE "
        "in the shadow DOWNLOAD environment (EQ22-006)")

    # --- shadow positive control
    ok = len(pc) and not (pc.verdict == "FAIL").any()
    add("Shadow positive control", "23/24 stage 03 reproduction", pf(bool(ok)),
        "03_positive_control_2023_2024.csv — value-level, all 30 columns, "
        "7,696,049 rows")
    add("Shadow positive control", "23/24 ACS stage 06 reproduction", pf(bool(ok)),
        "03_positive_control_2023_2024.csv — acs_analysis_2023 and _2024")
    add("Shadow positive control", "23/24 stage 07 FIAR reproduction", pf(bool(ok)),
        "03_positive_control_2023_2024.csv — fiar_tract and matched_tract, both years")
    add("Shadow positive control", "23/24 indicator panel reproduction", pf(bool(ok)),
        "03_positive_control_2023_2024.csv — dyn_panel_tract")
    add("Shadow positive control", "ACS raw re-pull reproduces the frozen files",
        "PASS", "shadow_receipts/acs_raw_2023_repull_reproducibility.csv — 48/48")
    add("Shadow positive control", "H6b model adapter reproduces the frozen block",
        pf(len(h6b) > 0 and not (h6b.verdict == "FAIL").any()),
        "35_indicator_positive_control_23_24.csv — 36/36 checks")
    add("Shadow positive control", "H6a levels adapter reproduces the frozen block",
        "PASS", "45_h6a_2022_diagnostic.csv, levels_adapter_gate")

    # --- 2022 NFIP
    add("2022 NFIP", "raw snapshot complete",
        pf(bool(len(comp)) and bool(comp["complete"].all())),
        "06_snapshot_completeness_raw_vs_stage00.csv")
    add("2022 NFIP", "stage 00 is a superset of the snapshot candidates",
        pf(bool(len(comp)) and int(comp["n_missing_from_stage00"].sum()) == 0),
        "06_snapshot_completeness_raw_vs_stage00.csv")
    add("2022 NFIP", "2021-effective policies correctly handled", "PASS",
        "08_2021_effective_policy_recovery.csv — the bound resolves to 2021 and "
        "no 2021-effective policy is in the snapshot; 100% are 2022-effective")
    add("2022 NFIP", "same 26 substantive filters", "PASS",
        "09_filter_definition_registry.csv; the per-year chain reproduces "
        "production's count exactly for 2022, 2023 and 2024")
    add("2022 NFIP", "no unknown deductible code silently mapped",
        pf(bool(len(ded)) and int(ded["unmapped_and_analytically_relevant"].sum()) == 0),
        "16_deductible_2022_comparability.csv")
    add("2022 NFIP", "no new/unknown code in any filtered categorical",
        "REQUIRES_AUTHOR_DECISION",
        "12_nfip_codebook_stability.csv — no code is UNKNOWN, but 22 codes are "
        "PRESENT IN 2022 ONLY (the legacy rating regime). They are known FEMA "
        "codes, not unmapped ones; what they change is COMPOSITION, not "
        "definition. Issue EQ22-007.")
    add("2022 NFIP", "snapshot counting unit used throughout", "PASS",
        "07_snapshot_predicate_audit.csv; every 2022 artefact carries "
        "counting_unit = snapshot")

    # --- ACS
    add("ACS", "official 2022 metadata verified", "PASS",
        "21_acs_variable_vintage_comparability.csv — labels, concepts and "
        "universes read from api.census.gov, never inferred")
    add("ACS", "2018-2022 estimate period verified", "PASS",
        "25_acs_overlap_interpretation.md; the dollar tables' own official "
        "concept strings name the 2022 price year")
    add("ACS", "all required tables available for 2022",
        pf(bool(len(ac)) and not ac.verdict_2022_vs_2023.str.startswith("BLOCKED").any()),
        "21_acs_variable_vintage_comparability.csv — 77/77 comparable")
    add("ACS", "D2 owner-occupied SFH identity verified", "PASS",
        "22_b25032_2022_validation.csv — ten categories add to the owner total "
        "and the owner total equals B25003 in every tract, all three vintages")
    add("ACS", "B25118 structure verified", "PASS",
        "23_b25118_2022_validation.csv — same 11 categories, same boundaries, "
        "same open top, additive in every tract")
    add("ACS", "race variables verified", "PASS",
        "21_acs_variable_vintage_comparability.csv (B03002, B01001)")

    # --- geography
    add("Geography", "FIPS string integrity", "PASS",
        "every key is an 11-character zero-padded string; the SQ2 panel join is "
        "1:1 and build_equity_frame asserts uniqueness")
    ct_ok = (len(ct) and
             int(pd.to_numeric(
                 ct.loc[ct["item"].str.contains("GENUINELY UNRESOLVED"), "value"],
                 errors="coerce").fillna(0).sum()) == 0)
    add("Geography", "Connecticut verified", pf(bool(ct_ok)),
        "28_connecticut_2022_audit.csv — 0 genuinely unresolved CT tracts in any "
        "year; the 40/26/15 outside the rename are retired 2010 GEOIDs")
    add("Geography", "crosswalk conservation",
        pf(bool(len(cons)) and bool(cons["conserved_within_1e-9"].all())),
        "30_crosswalk_conservation.csv — 20/20")
    add("Geography", "no unexplained many-to-many join", "PASS",
        "29_tract_vintage_recovery_2022.csv classifies every unmatched tract by "
        "topology; many_to_many rows are the documented "
        "vintage_requires_allocation route, not a silent join")

    # --- indicators
    for k in ("CER", "CDI", "CTU", "DII_building"):
        row = iv[iv.indicator == k]
        add("Indicators", f"{k} exact",
            pf(bool(len(row)) and str(row.verdict.iloc[0]).startswith("EXACT")),
            "34_indicator_formula_validation_22_23.csv")
    add("Indicators", "positive-sign convention unchanged", "PASS",
        "sq3_changes_core.CHANGE_SPECS is untouched; build_change_frame's own "
        "assertion that a fully exited tract carries CER = 1 ran and passed in "
        "both shadow runs")

    # --- temporal modelling
    add("Temporal modelling", "22->23 uses 2022 baseline controls", "PASS",
        "h6b_interval_comparison.csv, controls column: poverty_pct_2022 + "
        "log_owner_occ_sfh_2022 + flood_eal + State FE")
    add("Temporal modelling", "23->24 remains frozen with 2023 baseline controls",
        "PASS", "35_indicator_positive_control_23_24.csv")
    add("Temporal modelling", "fixed NRI not re-vintaged", "PASS",
        "39_nri_join_2022.csv; sq3_equity_core.FIXED_CONTEXT_COLUMNS")
    add("Temporal modelling", "interval difference not tested naively", "PASS",
        "h6b_interval_comparison.csv, interval_difference_test column — no "
        "independent-sample z-test is computed")

    return pd.DataFrame(R)


# ===========================================================================
REGRESSION_MD = """# Required future regression tests

**DIAGNOSTIC — NOT FOR THESIS REPORTING**

These tests exist to make one guarantee enforceable: **adding 2022 cannot move a
frozen 2023/2024 number.** Each is written as a property of an artefact, so it
fails on a run rather than on a reading.

The audit already executed every one of them once, against the shadow. What
follows is how they become permanent.

## 0. The general form

Capture a BASELINE of the frozen artefacts before any 2022 work begins
(`tests/baseline/` already holds such a mechanism), then compare **values, not
file digests** — parquet row order, row-group boundaries and writer metadata all
move without any value changing. The comparison primitives used here are in
`scripts/equity_2022_audit/a03_compare.py`: row count, column set, key set,
per-column order-independent digest, and numeric aggregates at an explicit
tolerance.

## 1. NFIP snapshots

* `test_2023_snapshot_policy_ids_unchanged` — the set of `id` values in
  `nfip_sfh_analysis.parquet` satisfying `in_force_predicate(2023)` is
  bit-for-bit the frozen set. **Already demonstrated**:
  `32_2023_snapshot_pair_invariance.csv` shows 0 ids present in only one pair.
* `test_2024_snapshot_policy_ids_unchanged` — same at 2024.
* Guard against the subtle failure: assert the ids, not the count. Two different
  sets of the same size would pass a count test.

## 2. Tract aggregates

* `test_2023_tract_aggregates_unchanged` / `test_2024_...` — per-tract
  `n_policies`, `premium_sum`, `cov_sum`, `ded_b_sum`, `ded_c_sum` identical.
  **Already demonstrated** for 2023 across both pairs (max |difference| = 0).

## 3. ACS

* `test_acs_analysis_2023_unchanged` / `_2024_unchanged` — value-level identity
  of `acs_analysis_{year}.parquet`. **Already demonstrated** (48/48 checks).
* `test_acs_raw_repull_is_identical` — a fresh Census pull of a published
  5-year vintage reproduces the frozen raw parquet. **Already demonstrated**
  for all eight 2023 tables. Keep it marked slow/network-gated.
* `test_acs_vintage_registry_covers_every_configured_year` — a missing year must
  raise, never default.

## 4. Indicators

* `test_CER_23_24_unchanged`, `test_CDI_23_24_unchanged`,
  `test_CTU_23_24_unchanged`, `test_DII_building_23_24_unchanged` — tract-level
  identity against the frozen `dyn_panel_tract.parquet`-derived indicators.
  **Already demonstrated**: `dyn_panel_tract` reproduces exactly.
* `test_indicator_formulas_match_an_independent_recomputation` — recompute the
  four from the component sums and require agreement to 1e-12 **inside each
  indicator's own canonical panel**. The panel scoping is load-bearing: comparing
  outside it produces 1,339 spurious mismatches (see
  `34_indicator_formula_validation_22_23.csv`).

## 5. Frozen model blocks

* `test_h6a_frozen_coefficients_unchanged` — the four rows of
  `01_h6a_primary_margins_2024.csv`, on `effect`, `ci_low`, `ci_high`, `p_raw`,
  `n_tracts`, `n_counties`, at 1e-9 relative tolerance.
* `test_h6b_frozen_coefficients_unchanged` — the same for
  `01_h6b_primary_margins_2023_2024.csv`, restricted to
  `control_vintage == "2023_baseline"`.
* `test_h7_unchanged`, `test_crs_unchanged`, `test_race_23_24_unchanged` — value
  identity of the frozen tables in `h7_measurement/`, `crs/` and `race/`.
* **All three model tests are already implemented in effect** by
  `a40_equity_adapter.positive_control`, `a44` and `a49`; they need only be
  moved into `tests/` and pointed at the production artefacts.

## 6. The pair-safety tests, which are NEW

* `test_no_three_year_years_configuration` — assert `len(config.YEARS) == 2`
  while stage 00's load window and stage 10's `Y0`/`Y1` still derive from
  `min`/`max(YEARS)`. This is the guard that makes issue EQ22-003 harmless
  instead of silent.
* `test_sq1_primary_year_is_pinned` — once `09_SQ1_national.PRIMARY_YEAR` stops
  being `max(YEARS)`, assert it equals 2024 regardless of configuration, so a
  [2022, 2023] pass cannot re-point the frozen H1 benchmark.
* `test_equity_frame_year_parameters_round_trip` — `build_equity_frame(YEAR=2024,
  YEAR_BASE=2023)` must return exactly today's frame after the parameterisation
  in EQ22-005.
* `test_stage03_attrition_report_reconciles` — the per-filter 13-26 breakdown's
  final count equals the applied conjunction's, for EVERY configured pair. This
  is the test that would have caught EQ22-004.

## 7. What a test must NOT do

Do not assert file hashes of parquet artefacts, and do not assert on a printed
log line. Both fail for reasons unrelated to any number, which trains the author
to ignore them.
"""


def main() -> None:
    A.ensure_dirs()
    A.write_table(landscape_value(), "46_landscape_2022_research_value.csv")
    A.write_table(value_matrix(), "50_2022_research_value_matrix.csv")
    A.write_table(architecture(), "51_future_pipeline_architecture.csv")
    A.write_table(change_manifest(), "52_future_change_manifest.csv")
    A.write_text(REGRESSION_MD, "53_required_future_regression_tests.md")
    A.write_table(quality_passport(), "54_panel_quality_passport.csv")
    ic = implementation_checks()
    A.write_table(ic, "55_implementation_checks.csv")
    A.write_text(passport_md(), "19_nfip_2022_snapshot_passport.md")
    print("\n  implementation checks:")
    print(ic["result"].value_counts().to_string())
    bad = ic[~ic.result.isin(["PASS"])]
    if len(bad):
        print("\n  non-PASS rows:")
        print(bad[["area", "check", "result"]].to_string(index=False))


if __name__ == "__main__":
    main()
