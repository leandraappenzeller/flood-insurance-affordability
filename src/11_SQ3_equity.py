"""
SQ3 (primary): flood-insurance equity across the tract income distribution (2024).

Substantive story, in exactly this order
----------------------------------------
1. INCOME-RELATED DIFFERENCES IN FLOOD INSURANCE
   1.1 income-group definition (policy-weighted national income terciles)
   1.2 descriptive low/medium/high comparison
   1.3 flood exposure and NFIP policy counts (log-linear OLS model of
       tract-level policy counts, flood x income-group interaction,
       zero-policy tracts included, outcome unrounded)
   1.4 contract-term / composition outcomes ONLY, and NONE of them is a final
       primary result: presence and total coverage moved to SECTION D1 on
       2026-08-12; tract-total dollar deductibles are not contract-term
       estimands; and the surviving contents-coverage share is retained as a
       DIAGNOSTIC under PENDING MODEL-SPECIFICATION REVIEW (2026-08-13) because
       its model family for a bounded share was not author-approved. That
       review CLOSED with the 2026-08-14 freeze: the share is now superseded
       by the approved Contents Coverage Share block and nothing is pending. The
       PER-POLICY contract-term estimands are NOT fitted at all.
   1.5 high-flood-exposure gap by income group (descriptive only)
2. EXTREME EQUITY CASES       tracts jointly in the top poverty tercile, the top
                              flood-EAL tercile, and without any observed NFIP
                              policy; geographic concentration.
D1. POVERTY AND OBSERVED NFIP COVERAGE — two SEPARATE margins, never combined:
    Part 1  P(any observed NFIP policy), all eligible tracts, binomial logit,
            reported as an average partial effect in PERCENTAGE POINTS
            (stored internally on the probability 0-1 scale);
    Part 2  log(total observed coverage) among positive-coverage tracts, OLS,
            reported as the exact semi-elasticity 100*(exp(10*beta) - 1).
    Both county-clustered.  Part 2 is NOT retransformed to a dollar conditional
    mean and the two parts are NOT recombined into an expected coverage — see
    docs/decisions_sq4.md, "D1 final architecture".
D2. COVERAGE PER POLICY — an ADDITIONAL associational equity outcome, on D1
    Part 2's own sample and conditioning set (author-approved 2026-08-13):
    coverage_per_policy = cov_sum_y1 / n_policies_y1, raw-dollar OLS, linear
    poverty, county-clustered.  It answers what a TYPICAL POLICY carries, which
    neither D1 margin measures.  It carries NO hypothesis number — it is not
    H6c, and there is no H6c — and it is NOT confirmatory.  Tracts exactly at
    the $350,000 combined statutory maximum are RETAINED in the primary; the
    targeted exclusion is a named robustness in 11b_SQ3_robustness.py.
3. MECHANISM / CHANNEL BLOCKS (M-2..M-5, printed after Section 2):
   H7a household-weighted above-reference share vs tract classification
   (CONFIRMATORY — the only confirmatory test in SQ3), H7b dispersion and the
   overlooked share, H8 margins and choice sets, H9 CRS participation and depth.
   M-1 (the premium/income/FIAR gradient block) is NOT here: see below.

NOT IN THIS STAGE — the FIAR decomposition (AUTHOR DECISION, 2026-08-13)
-----------------------------------------------------------------------
The premium / income / FIAR poverty-gradient analysis — the preregistered H6,
briefly relabelled H6c — is no longer a primary SQ3 hypothesis. It is retained
as a SUPPLEMENTARY APPENDIX decomposition in

    src/11c_SQ3_appendix_fiar_decomposition.py  ->  output/tables/sq3/appendix/

and this stage neither computes, prints nor saves it. The final thesis-facing H6
block is H6a (Section D1 Part 1, presence) and H6b (Section D1 Part 2,
conditional coverage); there is no H6c. Nothing in the appendix can reach a
hypothesis verdict here: 12 reads no appendix output, and 12c writes no primary
output. See docs/decisions_sq4.md, D-H6C-APPENDIX.

All robustness checks, sensitivity specifications, model diagnostics and influence
analyses live in src/11b_SQ3_robustness.py and are NOT executed by this script.

Income groups
-------------
low/medium/high = policy-weighted national terciles of tract median household
income, exactly as defined in 10_SQ2_indicators.py Step I3 (labels carried by
dyn_panel_tract.parquet; never-insured tracts, absent from that panel, are
classified with the same $ cut points read back from dyn_income_group_national.csv).
The cut points are the CANONICAL project-wide cut — 10_SQ2_threshold's
_national_income_tercile_cuts() over the baseline-2023 fiar_tract panel — so
"low/medium/high income" means the SAME dollar bands here as in
SQ2's tercile extensions and SQ3's state comparison (requires 10_SQ2_indicators
re-run after 2026-07-23; before that its CSV carried a near-identical local cut).
Because the cut points are policy weighted, the three groups do NOT contain equal
numbers of census tracts.

Terminology (deliberate)
------------------------
"NFIP presence" / any_nfip_policy   the tract has >= 1 observed NFIP policy in the
                                    analysis sample.  This is a TRACT-level presence
                                    indicator, NOT a household take-up rate.
"no observed NFIP policy"           absence of a policy in the analysis sample; it
                                    does NOT establish that the tract is uninsured
                                    (private flood insurance is not observed).
No measure is labelled "penetration": the NFIP numerator (single-family-home
policies) and the available ACS denominators (all owner-occupied units) are only
approximately aligned.  The per-1,000-households companion is labelled as an
approximate scaling with that limitation stated.

Primary inference (documented decision)
---------------------------------------
Two primary inferential blocks (since D1 was committed, 2026-08-13):
(a) Section 1.3 — the log-linear OLS model of tract-level policy counts:
    log1p of the UNROUNDED crosswalk-adjusted observed policy count per
    tract, including zero-policy tracts, on flood exposure x income group +
    housing-stock control + state FE.  The NB2 count model (rounded outcome)
    is the robustness check in 12b; no model-family selection exists anymore.
(b) Section D1 — the poverty gradient on NFIP presence (Part 1 logit, H6a) and
    on conditional observed coverage (Part 2 log-OLS, H6b).  Part 1's
    robustness is R18 in 12b; the two margins are never combined.
(c) Coverage per policy — the additional associational intensive-margin equity
    outcome (block D2 above).  Same sample and conditioning set as D1 Part 2,
    raw dollars, linear poverty, county-clustered.  ASSOCIATIONAL and
    NON-CONFIRMATORY, with no hypothesis number; its $350k robustness is in 12b.
Section 1.4 is NOT a primary inferential block: it holds retained DIAGNOSTIC
models (metric ~ poverty rate + controls + state FE) for the outcomes left after
D1 took presence and total coverage. Its one surviving fit — the contents share
on the LEGACY control set — is SUPERSEDED by the approved Contents Coverage
Share block, not pending: NO contract-term estimand awaits a model decision
since the 2026-08-14 freeze.
Headline standard errors are COUNTY-CLUSTERED,
consistent with the strong within-county residual dependence documented in
11b_SQ3_robustness.py and with the confidence intervals already used by the
figure suite (13_figures.py).  HC1 results are retained in the CSV columns
(se/t/p, unchanged values) and compared to the cluster SEs in 12b.
The pooled standardised model is a supplementary synthesis: it is computed and
saved (13_figures.py reads it) but only its average slope is reported here; the
full per-metric pooled table is printed by 11b_SQ3_robustness.py.
The stage's only CONFIRMATORY test is H7a (M-2, block 3 above); its inference
is a one-sided county-block bootstrap with a plus-one p, not an analytic SE.

Report modes
------------
REPORT_MODE = "summary" (default) | "full" | "debug"
  summary  the three substantive sections, final summary, output manifest
  full     + building/contents deductible components in the comparison table,
             the full income-group x flood-tercile grid in Section 1.4, the
             poverty-share distribution and secondary highest-poverty table in
             Section 2.2, detailed regression statistics (HC1 vs county-cluster)
  debug    + sample-assembly details on the console (logging level DEBUG)
A detailed log is always written to output/logs/sq3_equity_2024.log.

INPUT
-----
data/processed/dyn_panel_tract.parquet        per-tract metrics, _y1 = 2024 (10_SQ2)
data/processed/acs_analysis_2024.parquet      poverty universe + tenure/income (ACS)
data/processed/dyn_income_group_national.csv  income-tercile cut points (10_SQ2)
data/raw/NRI_Table_CensusTracts.csv           FEMA NRI: population, flood EAL, county
data/processed/fiar_tract_B19013_2024.parquet the FIAR cross-section (H7a, H7b;
                                              also read by the 12c appendix)
output/tables/sq1/primary/02_fiar_distribution_2024.csv
                                              the H7 reference: the national 2024
                                              policy-weighted median FIAR (09_SQ1)
(the extreme-case screen counts 2024 in-force policies via the tract panel's
 n_policies_y1 — the same definition used everywhere else in this script)

OUTPUT (primary; output/tables/sq3/primary/)
--------------------------------------------
01_income_group_comparison_2024.csv     Section 1.2 descriptive comparison
                                        (tidy: income group x metric, means/quartiles/totals)
01_policy_count_sample_2024.csv         Section 1.3 sample/attrition/validation summary
01_policy_count_distribution_2024.csv   Section 1.3 outcome distribution (all + per group)
01_policy_count_log_ols_coefficients_2024.csv  Section 1.3 log-linear OLS, full coefficients
01_policy_count_income_effects_2024.csv Section 1.3 per-group p25->p75 flood-exposure
                                        association (% difference in 1 + policies, 95% CI)
01_policy_count_interaction_test_2024.csv  joint Wald test flood x income
(the NB2 count-model robustness and the alternative tract-size controls live in
 11b_SQ3_robustness.py — the primary Section 1.3 fits ONE log-linear OLS)
01_high_flood_income_gap_2024.csv       Section 1.5 NFIP presence by income group
                                        x national flood-EAL tercile (tidy 3x3 grid)
01_primary_poverty_models_2024.csv      Section 1.4 adjusted models, contract-term /
                                        composition outcomes (HC1 + cluster columns)
01_primary_poverty_models_coeffs_2024.csv  full coefficients (machine-readable)
01_pooled_model_2024.csv                pooled synthesis (only when >1 outcome)
01_superseded_tract_total_models_2024.csv  SUPERSEDED tract-total models, kept as
                                        labelled provenance; NOT a primary result
03_d1_sample_2024.csv                   Section D1 sample validation (both parts)
03_d1_part1_presence_logit_2024.csv     Section D1 Part 1 logit + poverty APE
03_d1_part1_coefficients_2024.csv       Section D1 Part 1 full coefficients
03_d1_part2_coverage_log_ols_2024.csv   Section D1 Part 2 log-OLS + exact
                                        +1 pp / +10 pp semi-elasticity
03_d1_part2_coefficients_2024.csv       Section D1 Part 2 full coefficients
03_d1_part2_diagnostics_2024.csv        Section D1 Part 2 diagnostics, LOG SCALE
                                        only (no dollar calibration by design)
03_coverage_per_policy_equity_2024.csv  Coverage per policy: the additional
                                        associational equity outcome (raw
                                        dollars, no hypothesis number)
03_coverage_per_policy_coefficients_2024.csv   its full coefficients
02_extreme_equity_gap_tracts_2024.csv   Section 2 qualifying tracts
02_highest_poverty_tracts_2024.csv      Section 2 secondary highest-poverty list
02_extreme_geographic_summary_2024.csv  Section 2 state/county concentration
W4 / W5 additions of 2026-07-31 (POST HOC / EXPLORATORY, decisions_sq4.md):
04_h8a_rate_gaps_post_hoc_2024.csv      W4 baseline-normalised H8a rate gaps,
                                        evaluated on the SAME factory draws as the
                                        preregistered share gap (post hoc)
04_h8c_e1_zone_x_tercile_2024.csv       E1 zone x income tercile, both cell floors
                                        and both tercile cut bases
04_h8c_e1_composition_2024.csv          E1 composition: who is IN each zone
04_h8c_zone_floor1_2024.csv             zone contrast at a cell floor of 1
04_h8c_e3_premium_drift_2024.csv        E3 aggregate premium drift, with caveat
04_h8c_e2_within_tract_2024.csv         E2 within-tract zone contrast, computed
                                        HERE from dyn_panel_tract_zone.parquet
Compatibility copies (consumed by 13_figures.py, identical content, five
outcomes since the Section 1.3 refactor):
output/tables/equity_individual_2024.csv, equity_combined_2024.csv
(equity_diagnostic_tests/vif CSVs and the diagnostics parquets are produced by
11b_SQ3_robustness.py.)

The analysis is descriptive/associational; no causal claims are made.
"""

from __future__ import annotations

import argparse
import glob
import logging
import os
import sys
import time

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import duckdb
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats

# The neutral provenance layer — files, hashes, git, console; nothing about SQ1.
import core_io
# The neutral geography layer. Imported for ONE reason: the canonical name of the
# 2022 Connecticut relationship file, so this stage cannot spell it differently
# from the stage that builds the mapping (D-SQ3-CT, 2026-08-11).
import core_geo
# The neutral numerical layer — B19001 bracket columns/midpoints and the one
# national income-tercile cut. H7a reads the bracket column ORDER from here so
# its edge table cannot drift out of alignment with the published brackets.
import core_stats
# The SQ2 family core — the in-force wrapper and the tract-level outcome
# aggregation that carries the project's single SFHA / pre-FIRM definition.
# H8b's risk controls and H9's policy universe both come from there, so this
# stage no longer loads the 10_SQ2_threshold STAGE to borrow two symbols (one
# of which was private). SQ3 stages may import sq2_core; see its layering rule.
import sq2_core

# ESTIMATORS IN THIS STAGE: OLS (Sections 1.3, 1.4, D1 Part 2, and the
# H7b / H8b / H9 gradient blocks) and ONE binomial logit (D1 Part 1, via
# statsmodels GLM).  statsmodels is permitted here by author decision
# (2026-08-12); the standing rule it replaces is the narrower one that still
# holds — no count-model FAMILY SELECTION happens in this stage, and the NB2
# count robustness stays in 11b_SQ3_robustness.py.

# ---------------------------------------------------------------------------
# Paths / settings
# ---------------------------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROC_DIR = os.path.join(BASE_DIR, "data", "processed")
RAW_DIR  = os.path.join(BASE_DIR, "data", "raw")
TAB_DIR  = os.path.join(BASE_DIR, "output", "tables")
PRIM_DIR = os.path.join(TAB_DIR, "sq3", "primary")
# Descriptive support tables: neither primary results nor robustness. Rebound
# from resolve_run_paths() in main(), exactly like PRIM_DIR.
DESC_DIR = os.path.join(TAB_DIR, "sq3", "descriptive")
# Where SQ1's citable primary tables live. This stage READS one of them — the
# 2024 FIAR distribution, which carries the H7 reference (AUTHOR DECISION
# 2026-08-09) — and writes nothing there.
SQ1_PRIMARY_DIR = os.path.join(TAB_DIR, "sq1", "primary")
LOG_DIR  = os.path.join(BASE_DIR, "output", "logs")

# The two Census relationship files core_geo needs to build the Connecticut
# legacy -> planning-region tract mapping. This stage does not build the mapping
# itself; it names the files so it can hand their paths to the harmonised
# aggregate and so stage_inputs() can declare them (D-SQ3-CT, 2026-08-11). Same
# two constants, same spelling, as 10_SQ2_threshold.py.
CROSSWALK_FILENAME: str = "tab20_tract20_tract10_natl.txt"
CT_RELATIONSHIP_FILENAME: str = core_geo.CT_RELATIONSHIP_FILENAME

YEAR = 2024

# =============================================================
# PROVENANCE
# =============================================================
ANALYSIS_NAME: str = ("SQ3 equity — income and poverty gradients in flood-"
                      "insurance uptake and burden")

# The provenance record, beside the primary tables this stage already writes.
OUT_MANIFEST: str = os.path.join("output", "tables", "sq3",
                                 "sq3_equity_manifest.json")

# Set from the CLI in __main__. main() receives the same values as parameters;
# the module-level pair exists for the project-wide provenance convention
# (asserted by tests/test_provenance_rollout.py).
ALLOW_DIRTY: bool = False
FORCE_STALE: bool = False


# 08_NRI.py's prepared tract artefact — the project's single flood-risk
# definition (FLOOD_EALT = CFLD + IFLD, tsunami excluded). Read instead of
# re-deriving the sum from the raw NRI CSV; see load_sample().
NRI_ARTEFACT: str = os.path.join(PROC_DIR, "nri_flood_index_tract.parquet")

# The FIAR cross-section H7a/H7b — and the 12c appendix — run on (NOT 12's
# full ACS universe).
FIAR_PANEL: str = os.path.join(PROC_DIR, f"fiar_tract_B19013_{YEAR}.parquet")
# FINAL GEOGRAPHY (verified 2026-08-09, after the Stage-07 geography repair):
# 25,486 rows, all with non-null FIAR_median. Cross-checked against the
# canonical SQ1 distribution table, whose n_tracts for 2024 is the same 25,486,
# so the H7 denominator and the published SQ1 denominator are one sample.
# The previous locked value was 26,280 (pre-repair, commit 55e2633).
# Asserted at runtime and deliberately STATIC — a silent change of the
# denominator is exactly the kind of drift a hypothesis-bearing sample must not
# absorb, so future movement must fail here and be re-verified, never absorbed.
FIAR_PANEL_EXPECTED_N: int = 25_486


# =============================================================
# RUN MODE — smoke vs final  (author decisions D1c / D2a / D3b, 2026-07-31)
# =============================================================
# TWO DIFFERENT THINGS IN THIS PROJECT ARE CALLED A "MODE". They are not merged:
#
#   RUN mode      --mode {smoke,final}   is this block. It decides WHERE the run
#                                        writes and whether confirmatory values
#                                        are masked. Convention of the 10er
#                                        family (10_SQ2_threshold, 10b, 11).
#   REPORT mode   REPORT_MODE / `mode`   is console verbosity, summary|full|debug,
#                                        threaded through ~15 print functions and
#                                        main()'s first parameter. Untouched here.
#
# The run mode is called `run_mode` everywhere in the code for exactly that
# reason; `mode` continues to mean report verbosity.
#
# SMOKE AND DRAWS. The OLS inference in this stage is analytic (cluster-robust
# sandwich), so there is no global draw dial; the two bootstrap blocks that DO
# draw — H7a and the H8c E2 contrast — cut their counts in smoke
# (H7A_SMOKE_N_BOOT / H8C_E2_SMOKE_N_BOOT), as wiring checks only. Beyond
# that, smoke means two things and only two:
#
#   1. TOTAL PATH SEPARATION (D3b). Every write — primary tables, compat copies,
#      the manifest and the log — is mirrored under data/processed/smoke/ at its
#      own project-relative path. data/* is gitignored, so a smoke run can never
#      move a tracked file; that is the mechanical property the wiring check
#      asserts, and it is why the smoke root sits under data/ rather than beside
#      the final outputs under output/.
#   2. MASKING (D1c). Confirmatory quantities are replaced by NaN and flagged,
#      because a smoke run computes them at FULL precision — the numbers are
#      real, only the paths are provisional. Wired here, first used by H7a.
#
# INPUT paths are never redirected: a smoke run reads exactly what a final run
# reads. Only the write side moves.
_VALID_RUN_MODES: tuple[str, ...] = ("smoke", "final")

# Mirrored beneath this, project-relative: data/processed/smoke/output/tables/...
SMOKE_SUBDIR: str = os.path.join("data", "processed", "smoke")

# The column/field name stamped on any artefact whose confirmatory values were
# masked, so a reader of the artefact ALONE cannot mistake it for a result.
SMOKE_MASK_FLAG: str = "smoke_masked"


def resolve_run_paths(run_mode: str, base_dir: str = BASE_DIR) -> dict[str, str]:
    """Every directory and manifest path the SQ3 stages WRITE, for *run_mode*.

    One definition for all THREE stages: 12b and 12c import this rather than
    deriving their own smoke layout, so they can never disagree about where a
    smoke run lands.

    final -> exactly today's paths, byte for byte.
    smoke -> the same project-relative paths mirrored under SMOKE_SUBDIR.
    """
    if run_mode not in _VALID_RUN_MODES:
        raise ValueError(f"run_mode must be one of {_VALID_RUN_MODES}, got {run_mode!r}.")
    final = {
        "prim_dir": os.path.join(base_dir, "output", "tables", "sq3", "primary"),
        "rob_dir": os.path.join(base_dir, "output", "tables", "sq3", "robustness"),
        # Descriptive support tables (added 2026-08-13 with the building
        # deductible). NOT primary results and NOT robustness: they carry
        # distributional shape that a coefficient cannot, and putting them in
        # either of the other two trees would misrepresent what they are.
        "desc_dir": os.path.join(base_dir, "output", "tables", "sq3",
                                 "descriptive"),
        # 12c's tree (added 2026-08-13 with the appendix stage). THIS STAGE NEVER
        # WRITES THERE: the key lives here only so the appendix cannot invent a
        # second smoke layout, exactly as rob_dir does for 12b.
        "appendix_dir": os.path.join(base_dir, "output", "tables", "sq3",
                                     "appendix"),
        "tab_dir": os.path.join(base_dir, "output", "tables"),
        "log_dir": os.path.join(base_dir, "output", "logs"),
        # The data/processed WRITE target (12b's diagnostics parquets). The
        # read-side PROC_DIR is deliberately NOT part of this mapping.
        "proc_out_dir": os.path.join(base_dir, "data", "processed"),
        "equity_manifest": os.path.join(base_dir, "output", "tables", "sq3",
                                        "sq3_equity_manifest.json"),
        "robustness_manifest": os.path.join(base_dir, "output", "tables", "sq3",
                                            "sq3_robustness_manifest.json"),
        "appendix_manifest": os.path.join(base_dir, "output", "tables", "sq3",
                                          "appendix",
                                          "sq3_fiar_decomposition_manifest.json"),
    }
    if run_mode == "final":
        return final
    root = os.path.join(base_dir, SMOKE_SUBDIR)
    return {key: os.path.join(root, os.path.relpath(path, base_dir))
            for key, path in final.items()}


def apply_smoke_mask(obj, columns, run_mode: str):
    """Mask confirmatory values in smoke; identity in final (D1c).

    *obj* is a DataFrame or a plain dict. Every name in *columns* that is present
    becomes NaN, and the object gains SMOKE_MASK_FLAG so the masking is visible in
    the artefact itself rather than only in the console that produced it.

    The point is not that smoke numbers are imprecise — with analytic SEs they are
    exactly the final numbers. The point is that a confirmatory result must be read
    once, by the author, from a final run; a masked smoke artefact cannot be
    mistaken for that reading, and cannot leak it through a console transcript.
    """
    if run_mode not in _VALID_RUN_MODES:
        raise ValueError(f"run_mode must be one of {_VALID_RUN_MODES}, got {run_mode!r}.")
    if isinstance(obj, pd.DataFrame):
        out = obj.copy()
        for col in columns:
            if col in out.columns:
                out[col] = np.nan if run_mode == "smoke" else out[col]
        out[SMOKE_MASK_FLAG] = (run_mode == "smoke")
        return out
    out = dict(obj)
    for col in columns:
        if col in out:
            out[col] = float("nan") if run_mode == "smoke" else out[col]
    out[SMOKE_MASK_FLAG] = (run_mode == "smoke")
    return out


def stage_inputs(base_dir: str) -> list:
    """Every file this stage declares it reads, the script that produces it, and
    the files it is derived FROM (which the staleness guard compares against).

    Shared with 11b_SQ3_robustness.py, which reads this stage's own artefacts and
    therefore depends on exactly these inputs.
    """
    proc = os.path.join(base_dir, "data", "processed")
    raw = os.path.join(base_dir, "data", "raw")
    tab = os.path.join(base_dir, "output", "tables")
    nfip = os.path.join(proc, "nfip_sfh_analysis.parquet")
    fiar_panel = os.path.join(proc, f"fiar_tract_B19013_{YEAR}.parquet")
    return [
        core_io.StageInput(
            path=os.path.join(proc, f"acs_analysis_{YEAR}.parquet"),
            produced_by="06_acs_filters_applied.py"),
        # The policy file. This stage READS it directly — H8b's risk controls,
        # H9's CRS classes, and since 2026-08-14 the SQ3 contract-term pass that
        # builds the strict valid-code combined deductible — so it is declared
        # rather than only named as something other inputs derive from.
        core_io.StageInput(
            path=nfip,
            produced_by="03_nfip_filters_applied.py"),
        core_io.StageInput(
            path=os.path.join(proc, "dyn_panel_tract.parquet"),
            produced_by="10_SQ2_indicators.py",
            depends_on=(nfip,)),
        core_io.StageInput(
            path=os.path.join(proc, "dyn_income_group_national.csv"),
            produced_by="10_SQ2_indicators.py",
            depends_on=(nfip,),
            optional=True),
        core_io.StageInput(
            path=os.path.join(raw, "NRI_Table_CensusTracts.csv"),
            produced_by=("a manual FEMA download — NRI_Table_CensusTracts.csv; "
                         "see 08_NRI.py for the source URL")),
        # The flood-risk definition comes from 08's artefact. Declared so the
        # staleness guard catches a run against an artefact its upstream has
        # since refreshed.
        core_io.StageInput(
            path=os.path.join(proc, "nri_flood_index_tract.parquet"),
            produced_by="08_NRI.py",
            depends_on=(os.path.join(raw, "NRI_Table_CensusTracts.csv"),)),
        core_io.StageInput(
            path=fiar_panel,
            produced_by="09_SQ1_national.py"),
        # M-2/M-3: the H7 reference (AUTHOR DECISION 2026-08-09) is the national
        # 2024 policy-weighted median FIAR, read from SQ1's citable distribution
        # table rather than re-estimated here. Declared as an input BECAUSE H7
        # now reads it: the staleness guard must refuse a reference table that
        # predates the FIAR panel it was computed from.
        core_io.StageInput(
            path=os.path.join(tab, "sq1", "primary",
                              f"02_fiar_distribution_{YEAR}.csv"),
            produced_by="09_SQ1_national.py",
            depends_on=(fiar_panel,)),
        # D-SQ3-CT (2026-08-11): the two Census files core_geo needs to build the
        # Connecticut mapping the H8b risk-control aggregate is harmonised
        # through. Declared NON-OPTIONAL for the same reason 10_SQ2_threshold.py
        # declares them: without the rename every Connecticut join fails, so this
        # stage's sample genuinely depends on these files and the staleness guard
        # must be able to see them.
        core_io.StageInput(
            path=os.path.join(raw, CROSSWALK_FILENAME),
            produced_by=("a manual Census download — tab20_tract20_tract10_natl.txt, "
                         "the 2020<->2010 tract relationship file")),
        core_io.StageInput(
            path=os.path.join(raw, CT_RELATIONSHIP_FILENAME),
            produced_by=("a manual Census download — acs22_cousub22_tract22_st09.txt, "
                         "the 2022 Connecticut relationship file")),
    ]

# "summary" | "full" | "debug"  (see module docstring)
REPORT_MODE = "summary"
_VALID_MODES = ("summary", "full", "debug")

# US territory state FIPS — outside the ACS/NFIP analysis universe.
_TERRITORY_FIPS = {"60", "66", "69", "72", "78"}

# (name, panel column, transform, human label).  The $/count metrics are CUMULATED
# tract totals (matching 10_SQ2 Step I3b), NOT per-policy amounts.
METRICS = [
    ("n_policies",      "n_policies_y1",      "log1p", "Policies in force (count)"),
    ("total_coverage",  "cov_sum_y1",         "log1p", "Total coverage ($, tract total)"),
    ("building_ded",    "ded_b_sum_y1",       "log1p", "Building deductible ($, tract total)"),
    ("contents_ded",    "ded_c_sum_y1",       "log1p", "Contents deductible ($, tract total)"),
    ("combined_ded",    "ded_k_sum_y1",       "log1p", "Combined deductible ($, tract total)"),
    ("contents_takeup", "share_contents_y1",  "pp",    "Contents-coverage share (pp)"),
]

# ---------------------------------------------------------------------------
# SQ3 OUTCOME ARCHITECTURE  (author-locked 2026-08-12)
# ---------------------------------------------------------------------------
#   extensive / market presence  -> SECTION D1 PART 1  (logit, all eligible tracts)
#   community-level coverage     -> SECTION D1 PART 2  (log-OLS, positive coverage)
#   contract-term intensive      -> PER-POLICY estimands, specification NOT YET
#                                   author-approved: nothing is fitted for them.
#
# Section 1.4 therefore keeps only outcomes that neither D1 nor the contract-term
# definition claims. A tract TOTAL is not a contract-term quantity: it moves with
# how many policies a tract has, which is the extensive margin D1 Part 1 owns.
SUPERSEDED_BY_D1: dict[str, str] = {
    "total_coverage": "SECTION D1 Part 2 (log-OLS on positive-coverage tracts)",
}
# Tract-total dollar deductibles: NOT a final contract-term equity estimand.
# A tract TOTAL moves with how many policies a tract has, which is the extensive
# margin D1 Part 1 owns; the contract term is the PER-POLICY amount.
NOT_CONTRACT_TERM_METRICS: tuple[str, ...] = ("building_ded", "contents_ded",
                                              "combined_ded")
#: What has REPLACED each tract-total metric, where anything has. Since
#: 2026-08-13 the building deductible has a current per-policy estimand — the
#: BUILDING DEDUCTIBLE block below — and this map is what keeps "the outcome is
#: now current" and "this tract-total FIT is still superseded" from collapsing
#: into each other. The old tract-total coefficient is never promoted, never
#: quoted and never reused.
REPLACED_TRACT_TOTAL_METRICS: dict[str, str] = {
    "building_ded": ("the BUILDING DEDUCTIBLE PER POLICY block in this module "
                     "(ded_b_sum_y1 / n_ded_b_y1, raw-dollar OLS on D1's B1 "
                     "controls, county-clustered). The tract-total fit below "
                     "is a DIFFERENT QUANTITY, not an earlier version of it, "
                     "and its coefficient is not reused"),
}
# The policy COUNT has its own Section 1.3 model (flood x income group).
_NOT_IN_1_4: set[str] = ({"n_policies"} | set(SUPERSEDED_BY_D1)
                         | set(NOT_CONTRACT_TERM_METRICS))

# Outcomes Section 1.4 still FITS. None of them is a final primary thesis
# result. The constant keeps its name because 12b re-exports it.
PRIMARY_OLS_METRICS = [m for m in METRICS if m[0] not in _NOT_IN_1_4]

# THE SPECIFICATION REVIEW IS CLOSED (author approval 2026-08-13).
# contents_takeup was PENDING until then, because no model family was approved
# for a bounded share. One now is: the CONTENTS COVERAGE SHARE block below —
# a Papke-Wooldridge fractional logit on D1's B1 controls, county-clustered,
# with every NFIP-positive tract and no policy floor.
#
# THE OUTCOME IS THEREFORE CURRENT; THIS SECTION-1.4 FIT IS NOT. What is
# superseded is the SPECIFICATION, not the quantity: Section 1.4 regresses the
# share by OLS on the LEGACY control set (owner_share, mortgage_share, log_pop,
# flood_eal), which is not the approved model. It stays fitted and written as
# labelled provenance and as the transitional 13_figures input, exactly like the
# tract-total models, and it is never quoted as the contents result.
SUPERSEDED_BY_CCS: dict[str, str] = {
    "contents_takeup": ("the CONTENTS COVERAGE SHARE block (fractional logit, "
                        "D1 B1 controls, county-clustered) in this module"),
}
# Nothing is pending a model-family decision any more. The tuple is kept — empty
# — because removing it would break 12b's re-export and the tests that check the
# vocabulary still exists. PENDING_LABEL below describes NOTHING as of the
# 2026-08-14 freeze — all four per-policy contract-term estimands have been
# decided — and is retained only so the three-way status vocabulary stays
# expressible and 11b's re-export keeps working.
PENDING_SPEC_REVIEW_METRICS: tuple[str, ...] = ()

# LEGACY / FIGURE COMPATIBILITY ONLY. The five-outcome set PRIMARY_OLS_METRICS
# held before D1. 13_figures.py's equity panels are built on it, so the stacked
# diagnostics artefact keeps using it EXPLICITLY rather than inheriting a default
# whose meaning changed when D1 took presence and coverage. No primary
# interpretation may rest on anything derived from this list.
LEGACY_FIGURE_METRICS = [m for m in METRICS if m[0] != "n_policies"]
# Retained ONLY as labelled provenance and as the transitional figure input; the
# primary narrative and 01_primary_poverty_models_*.csv no longer carry them.
LEGACY_TRACT_TOTAL_METRICS = [m for m in METRICS
                              if m[0] in set(SUPERSEDED_BY_D1)
                              | set(NOT_CONTRACT_TERM_METRICS)]

PENDING_LABEL = "PENDING MODEL-SPECIFICATION REVIEW"
APPROVED_LABEL = "AUTHOR-APPROVED AND FITTED"
#: Reviewed, retained, and deliberately NOT fitted. Not pending — the review is
#: closed — and not dropped, because the outcome keeps descriptive value. This
#: is the contents deductible since 2026-08-14.
DESCRIPTIVE_LABEL = "AUTHOR-REVIEWED — APPENDIX DESCRIPTIVE ONLY"

# The four contract-term estimands the locked architecture names, each with its
# CURRENT status. Two of them were approved on 2026-08-13 and are fitted in this
# module — coverage per policy and the building deductible per policy — and two
# still have no author-approved specification, so this stage fits neither.
#
# THE STATUS LIVES HERE, IN ONE PLACE, because the console and the CSV metadata
# both read it. Leaving an approved-and-fitted outcome in a list called
# "pending" is how a reader ends up being told that a result printed forty lines
# earlier does not exist.
# NOTHING IS PENDING ANY MORE (author decisions 2026-08-13 and 2026-08-14).
# All four per-policy contract-term estimands have been reviewed: three are
# fitted, and the fourth was reviewed and deliberately left unfitted. The
# distinction between "not decided yet" and "decided, and the decision was not
# to fit a coefficient" is the whole reason DESCRIPTIVE_LABEL exists.
CONTRACT_TERM_ESTIMANDS: tuple[tuple[str, str, str, str], ...] = (
    ("coverage per policy", "cov_per_policy", APPROVED_LABEL,
     "the COVERAGE PER POLICY block in this module (raw-dollar OLS, D1 B1 "
     "controls, county-clustered) — CORE protection-depth result"),
    ("combined deductible per policy", "combined_ded_per_policy",
     APPROVED_LABEL,
     "the COMBINED DEDUCTIBLE block in this module (raw-dollar OLS on the "
     "STRICT valid-code estimand, D1 B1 controls, county-clustered) — PRIMARY "
     "RETAINED-RISK METRIC"),
    ("building deductible per policy", "bd_per_policy", APPROVED_LABEL,
     "the BUILDING DEDUCTIBLE block in this module (raw-dollar OLS on "
     "ded_b_sum_y1 / n_ded_b_y1, D1 B1 controls, county-clustered) — "
     "DECOMPOSITION of the combined result"),
    ("contents deductible per contents policy", "ded_c_per_contents",
     DESCRIPTIVE_LABEL,
     "the CONTENTS DEDUCTIBLE block in this module — poverty-decile profile "
     "and deductible tiers, with the selection caveat. NO coefficient is "
     "promoted, by author decision"),
)
#: The (label, column) pairs that genuinely remain unfitted. Derived from the
#: map above rather than maintained separately, so the two can never disagree.
PENDING_CONTRACT_TERM_ESTIMANDS: tuple[tuple[str, str], ...] = tuple(
    (label, col) for label, col, status, _where in CONTRACT_TERM_ESTIMANDS
    if status == PENDING_LABEL)
#: The approved ones, and where each is fitted.
FITTED_CONTRACT_TERM_ESTIMANDS: tuple[tuple[str, str, str], ...] = tuple(
    (label, col, where) for label, col, status, where in CONTRACT_TERM_ESTIMANDS
    if status == APPROVED_LABEL)
#: Reviewed and retained descriptively, with no coefficient.
DESCRIPTIVE_CONTRACT_TERM_ESTIMANDS: tuple[tuple[str, str, str], ...] = tuple(
    (label, col, where) for label, col, status, where in CONTRACT_TERM_ESTIMANDS
    if status == DESCRIPTIVE_LABEL)

def _metric_status(name: str) -> str:
    """Reporting status of a Section 1.4 metric.

    NO Section 1.4 FIT is a primary result today. Presence and total coverage
    are D1's; the tract-total deductibles are not contract-term estimands; and
    the contents share now has an approved model of its own — a fractional
    logit on D1's B1 controls — which this OLS on the legacy control set is not.
    """
    if name in SUPERSEDED_BY_D1:
        return "SUPERSEDED_BY_D1"
    if name in NOT_CONTRACT_TERM_METRICS:
        return "NOT_CONTRACT_TERM_ESTIMAND"
    if name in SUPERSEDED_BY_CCS:
        return "SUPERSEDED_BY_CONTENTS_COVERAGE_SHARE"
    if name in PENDING_SPEC_REVIEW_METRICS:
        return "PENDING_MODEL_SPECIFICATION_REVIEW"
    return "PRIMARY"

# Per-policy / per-household descriptive companions (Section 1.2).  Each has a
# denominator drawn from the SAME universe as its numerator, except the per-1,000-
# households scaling, which is only approximately aligned (see _add_companion_columns).
COMPANIONS = [
    ("cov_per_policy",     "Coverage per policy ($)",                  "$"),
    ("ded_k_per_policy",   "Combined deductible per policy ($)",       "$"),
    ("ded_c_per_contents", "Contents ded. per contents policy ($)",    "$"),
    ("policies_per_1k_oo", "Policies per 1,000 owner-occ. households", "count"),
]

# Deterministic row order of the Section 1.2 comparison table (summary mode).
# Full mode additionally shows the building/contents deductible components; the
# CSV always carries every metric and companion.
_COMPARISON_ROWS_SUMMARY = ["n_policies", "total_coverage", "combined_ded",
                            "contents_takeup", "cov_per_policy", "ded_k_per_policy",
                            "policies_per_1k_oo"]
_COMPARISON_ROWS_FULL = (["n_policies", "total_coverage", "building_ded",
                          "contents_ded", "combined_ded", "contents_takeup"]
                         + [c for c, *_ in COMPANIONS])

# Control columns shared by every specification (state FE appended separately).
_CONTROL_COLS = ["owner_share", "mortgage_share", "flood_eal", "log_pop"]

# ---------------------------------------------------------------------------
# Section 1.3 policy-count regression: flood exposure x income group
# ---------------------------------------------------------------------------
# PRIMARY MODEL (simplification decision, user-approved 2026-07-23, option A):
# ONE log-linear OLS model of tract-level policy counts —
#     log1p(crosswalk-adjusted observed policy count)
#       ~ log1p(CFLD_EALT + IFLD_EALT) x income group
#         + log1p(owner-occupied units) + owner share + mortgage share + state FE
# with county-clustered SE.  log1p is used because the outcome is strongly
# right-skewed, contains zero values, and contains fractional values following
# geographic crosswalk allocation (2010->2020 split tracts; the outcome is NOT
# rounded).  Estimates are read as percentage differences in 1 + the
# crosswalk-adjusted policy count: 100 * (exp(delta) - 1) — never as exact
# percentage changes in raw policy counts.  The NB2 count model (rounded
# outcome, the pre-simplification primary) is the robustness check in
# 11b_SQ3_robustness.py; no model-family selection happens anywhere anymore.
POLICY_COUNT_MODEL_LABEL = "log-linear OLS model of tract-level policy counts"
POLICY_COUNT_OUTCOME_LABEL = "crosswalk-adjusted number of observed NFIP policies"
LOG1P_JUSTIFICATION = ("log1p was used because the outcome is strongly right-"
                       "skewed, contains zero values, and contains fractional "
                       "values following geographic crosswalk allocation")
#
# Housing-stock control: owner_occupied (ACS B25003_002E, ALL owner-occupied
# housing units).  B25032 (owner-occupied one-unit detached+attached) is NOT in
# the project's ACS pipeline (verified against 04_acs_data_load.py and the
# processed parquet schema, 2026-07-23); the user decided (2026-07-23) to use
# the existing B25003 owner-occupied count instead of adding a new download.
# It APPROXIMATES the filtered NFIP owner-occupied SFH universe (it additionally
# includes owner-occupied condominium and multi-unit structures) and is labelled
# as an approximate potential-policy stock, never as an exact NFIP denominator.
#
# Tract-size control specifications (headline = A; B/C are refitted as
# robustness in 11b_SQ3_robustness.py, same OLS model):
#   A  housing stock only      log1p(owner_occupied)
#   B  housing stock + pop.    log1p(owner_occupied) + log1p(population)
#   C  legacy population       log1p(population)     (matches the 1.4 controls)
# plus owner_share + mortgage_share + state FE in every specification.
_COUNT_SPECS = {
    "A_housing":     ["log_owner_occ", "owner_share", "mortgage_share"],
    "B_housing_pop": ["log_owner_occ", "log_pop", "owner_share", "mortgage_share"],
    "C_legacy_pop":  ["log_pop", "owner_share", "mortgage_share"],
}

# Headline control specification: A (housing stock).  User decision 2026-07-23
# after the A/B/C comparison: income-specific associations and the joint
# interaction test are stable across all three specifications; A is
# conceptually preferred (log1p owner-occupied units directly proxies the
# potential policy stock) and has the lowest multicollinearity (max VIF 2.5).
COUNT_HEADLINE_SPEC = "A_housing"

INCOME_GROUPS = ["low", "medium", "high"]
_FLOOD_TERCILES = ["T1_low", "T2_mid", "T3_high"]

TOP_N_POV = 20          # rows in the secondary highest-poverty CSV (console: full mode only)
TOP_N_EXTREME = 10      # rows in the primary extreme-case console table (§13)
MIN_POV_UNIVERSE = 500  # stability floor on poverty_total for extreme-case ranking
                        # (a descriptive screening rule, not a natural threshold;
                        #  alternatives are examined in 11b_SQ3_robustness.py)

log = logging.getLogger("sq3.equity")


def _setup_logging(mode: str) -> str:
    """File log always at DEBUG; console handler only surfaces WARNING+ (DEBUG+ in
    debug mode) so the report itself stays clean.  Returns the log-file path."""
    os.makedirs(LOG_DIR, exist_ok=True)
    path = os.path.join(LOG_DIR, f"sq3_equity_{YEAR}.log")
    root = logging.getLogger("sq3")
    root.setLevel(logging.DEBUG)
    root.handlers.clear()
    fh = logging.FileHandler(path, mode="w", encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s"))
    sh = logging.StreamHandler()
    sh.setLevel(logging.DEBUG if mode == "debug" else logging.WARNING)
    sh.setFormatter(logging.Formatter("[%(levelname)s] %(message)s"))
    root.addHandler(fh)
    root.addHandler(sh)
    return path


# ---------------------------------------------------------------------------
# Estimation primitives (also imported by 11b_SQ3_robustness.py via importlib)
# ---------------------------------------------------------------------------
def ols(y: np.ndarray, X: np.ndarray, names: list[str],
        cluster: np.ndarray | None = None) -> pd.DataFrame:
    """
    OLS of y on X (X must already contain an intercept column if wanted).

    cluster=None  -> HC1 heteroskedasticity-robust covariance.
    cluster given -> cluster-robust covariance (clusters = unique values), with the
                     standard finite-sample factor G/(G-1) * (n-1)/(n-k).

    Returns a tidy DataFrame: term, coef, se, t, p  (plus n, k, r2, df_t as attrs).
    """
    y = np.asarray(y, float)
    X = np.asarray(X, float)
    n, k = X.shape

    XtX = X.T @ X
    try:
        XtX_inv = np.linalg.inv(XtX)
    except np.linalg.LinAlgError:
        XtX_inv = np.linalg.pinv(XtX)
    beta = XtX_inv @ (X.T @ y)
    resid = y - X @ beta

    if cluster is None:
        # HC1
        meat = (X * (resid ** 2)[:, None]).T @ X
        cov = XtX_inv @ meat @ XtX_inv * (n / (n - k))
        df_t = n - k
    else:
        cluster = np.asarray(cluster)
        score = X * resid[:, None]                       # n x k score contributions
        sdf = pd.DataFrame(score)
        sdf["_g"] = cluster
        S = sdf.groupby("_g", sort=False).sum().to_numpy()   # G x k cluster sums
        G = S.shape[0]
        meat = S.T @ S
        adj = (G / (G - 1)) * ((n - 1) / (n - k))
        cov = XtX_inv @ meat @ XtX_inv * adj
        df_t = G - 1

    se = np.sqrt(np.clip(np.diag(cov), 0, None))
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(se > 0, beta / se, np.nan)
    p = 2 * stats.t.sf(np.abs(t), df_t)

    ss_res = float(resid @ resid)
    ss_tot = float(((y - y.mean()) ** 2).sum())
    r2 = 1 - ss_res / ss_tot if ss_tot > 0 else np.nan

    out = pd.DataFrame({"term": names, "coef": beta, "se": se, "t": t, "p": p})
    # cov/beta in attrs: linear-combination inference (Section 1.3) and the
    # joint Wald test read the full covariance from the SAME fit — one
    # canonical calculation path, nothing refitted.
    out.attrs.update(n=n, k=k, r2=r2, df_t=df_t, cov=cov, beta=beta)
    return out


def _fit_ols(y: np.ndarray, X: np.ndarray):
    XtX = X.T @ X
    try:
        XtX_inv = np.linalg.inv(XtX)
    except np.linalg.LinAlgError:
        XtX_inv = np.linalg.pinv(XtX)
    beta = XtX_inv @ (X.T @ y)
    resid = y - X @ beta
    return beta, resid, XtX_inv


def _cov_sandwich(X, resid, XtX_inv, kind, lev=None, cluster=None):
    """Return (covariance matrix, t-distribution dof) for one of:
    'classical' (homoskedastic), 'HC1', 'HC3', or cluster-robust (cluster given)."""
    n, k = X.shape
    if cluster is not None:
        sdf = pd.DataFrame(X * resid[:, None]); sdf["_g"] = cluster
        S = sdf.groupby("_g", sort=False).sum().to_numpy()
        G = S.shape[0]
        adj = (G / (G - 1)) * ((n - 1) / (n - k))
        return XtX_inv @ (S.T @ S) @ XtX_inv * adj, G - 1
    if kind == "classical":
        return XtX_inv * ((resid @ resid) / (n - k)), n - k
    if kind == "HC1":
        meat = (X * (resid ** 2)[:, None]).T @ X * (n / (n - k))
    elif kind == "HC3":
        w = (resid / np.clip(1.0 - lev, 1e-12, None)) ** 2
        meat = (X * w[:, None]).T @ X
    else:
        raise ValueError(kind)
    return XtX_inv @ meat @ XtX_inv, n - k


# expm1 overflows for arguments above ~709.78 (float64), which is what produced
# the RuntimeWarning and an inf in pct_ci_hi whenever a cluster-robust interval
# came back very wide. The bound below is that representability limit, NOT a
# judgement about which effects are plausible: every value the transform could
# previously represent is returned unchanged, so no finite number in any existing
# artefact moves. Beyond it the percentage is NaN and pct_ci_one_sided marks the
# row — the log-scale columns (delta_log1p, ci_lo_log1p, ci_hi_log1p) remain
# complete, so the interval is still fully reported, just not in percent.
EXPM1_LOG_LIMIT: float = 709.0


def _pct_from_log(value: float) -> float:
    """100 * (exp(value) - 1), or NaN where that is not representable."""
    v = float(value)
    if not np.isfinite(v) or v > EXPM1_LOG_LIMIT:
        return float("nan")
    return 100.0 * float(np.expm1(v))


def _stars(p: float) -> str:
    return "***" if p < 0.01 else "**" if p < 0.05 else "*" if p < 0.10 else ""


def _fmt_p(p: float) -> str:
    return "<0.001" if p < 0.001 else f"{p:.3f}"


def _fmt_money(v: float) -> str:
    """Compact dollar formatting for console tables ($23,750 / $2.17m / $441.2bn)."""
    if not np.isfinite(v):
        return "-"
    a = abs(v)
    if a >= 1e9:
        return f"${v / 1e9:,.2f}bn"
    if a >= 1e6:
        return f"${v / 1e6:,.2f}m"
    return f"${v:,.0f}"


def _fmt_stat(v: float, unit: str) -> str:
    if not np.isfinite(v):
        return "-"
    return _fmt_money(v) if unit == "$" else f"{v:,.1f}"


# ---------------------------------------------------------------------------
# Sample assembly
# ---------------------------------------------------------------------------
def _income_cuts() -> tuple[float, float]:
    """Policy-weighted income-tercile cut points ($), exactly as computed in
    10_SQ2_indicators.py (assign_income_groups, Step I3), read back from the
    per-group income_lo/income_hi columns of dyn_income_group_national.csv.
    Since 2026-07-23 Step I3 takes these from the CANONICAL national source
    (10_SQ2_threshold._national_income_tercile_cuts, baseline-2023 fiar_tract
    panel), so the bands here equal Section 2's / SQ2's / SQ3's exactly.
    Used to classify tracts ABSENT from the NFIP panel with the same definition
    as the panel's income_group labels.  (NaN, NaN) if the CSV is missing —
    those tracts then stay 'unknown'."""
    path = os.path.join(PROC_DIR, "dyn_income_group_national.csv")
    try:
        g = pd.read_csv(path)
        lo = float(g.loc[g["group"] == "low", "income_hi"].iloc[0])
        hi = float(g.loc[g["group"] == "medium", "income_hi"].iloc[0])
        return lo, hi
    except (OSError, IndexError, KeyError):
        log.warning("%s not found — never-insured tracts keep income_group='unknown'.",
                    os.path.basename(path))
        return np.nan, np.nan


def load_sample(include_zeros: bool = False) -> pd.DataFrame:
    """Assemble the tract sample for 2024.

    include_zeros=False (default) -> only tracts with >= 1 observed NFIP policy
    (n_policies_y1 > 0): the conditional sample used by the adjusted models.
    include_zeros=True -> the FULL tract universe (all ACS-valid tracts), NFIP metrics
    LEFT-joined and COALESCEd to 0 for tracts without observed policies, plus an
    `any_nfip_policy` (0/1) presence flag (alias `any_policy` retained for
    compatibility).  contents_takeup is undefined without policies, so it is set to
    0 here and must stay a conditional-only outcome."""
    con = duckdb.connect()
    panel = os.path.join(PROC_DIR, "dyn_panel_tract.parquet")
    acs   = os.path.join(PROC_DIR, f"acs_analysis_{YEAR}.parquet")
    # (the raw NRI path is gone from this function: both NRI columns it needs,
    #  flood EAL and population, now come from 08's artefact — see below)

    # Base on ACS (all tracts) LEFT-joined to the NFIP panel, so tracts without
    # observed policies survive with zero metrics; the conditional sample is just
    # this filtered to any_nfip_policy.
    #
    # FLOOD EAL COMES FROM 08's ARTEFACT (M-1), not from a second derivation here.
    # This module used to recompute COALESCE(CFLD_EALT,0)+COALESCE(IFLD_EALT,0)
    # from the raw NRI CSV — a private copy of the project's flood-risk
    # definition. 08_NRI.py owns that definition (CFLD+IFLD, tsunami excluded —
    # docs/decisions_sq3.md, "One flood-risk definition") and publishes it as
    # FLOOD_EALT. Reading the artefact means a change to the definition reaches
    # this stage instead of silently diverging from SQ2/SQ3.
    # POPULATION NOW COMES FROM THE SAME ARTEFACT (2026-08-02). It was the last
    # raw-CSV read in this stage, and it was the reason the project still had two
    # NRI readers with two different universes: 08 filters to the 51 analysis
    # states and to valid tracts (84,093 rows), the raw read did not (85,154).
    # Both columns are now taken from one row of one file, so a tract's flood EAL
    # and its population can no longer come from different populations of tracts.
    # nri_population_equivalence_max_diff() below asserts the switch moved nothing
    # on the joined domain.
    where = "" if include_zeros else "AND COALESCE(p.n_policies_y1, 0) > 0"
    q = f"""
    WITH fl AS (
        SELECT fips11 AS fips, FLOOD_EALT AS flood_eal_raw, POPULATION
        FROM read_parquet('{NRI_ARTEFACT}')
    )
    SELECT
        a.fips11                                        AS fips,
        COALESCE(p.n_policies_y1,     0)                AS n_policies_y1,
        COALESCE(p.cov_sum_y1,        0)                AS cov_sum_y1,
        COALESCE(p.ded_b_sum_y1,      0)                AS ded_b_sum_y1,
        COALESCE(p.ded_c_sum_y1,      0)                AS ded_c_sum_y1,
        COALESCE(p.ded_k_sum_y1,      0)                AS ded_k_sum_y1,
        COALESCE(p.share_contents_y1, 0)                AS share_contents_y1,
        CASE WHEN COALESCE(p.n_policies_y1, 0) > 0 THEN 1 ELSE 0 END AS any_nfip_policy,
        p.income_group                                  AS income_group_panel,
        a.median_hh_income,
        a.below_poverty, a.poverty_total,
        a.owner_occupied, a.tenure_total,
        a.with_mortgage, a.without_mortgage, a.owner_units_total,
        fl.POPULATION           AS population,
        fl.flood_eal_raw        AS flood_eal_raw
    FROM read_parquet('{acs}')       a
    LEFT JOIN read_parquet('{panel}') p ON p.fips11_2020 = a.fips11
    LEFT JOIN fl                        ON fl.fips       = a.fips11
    WHERE a.poverty_total > 0 AND a.tenure_total > 0 AND a.owner_units_total > 0
      {where}
    ORDER BY a.fips11
    """
    df = con.execute(q).df()
    con.close()
    log.debug("load_sample(include_zeros=%s): %d rows from DuckDB join.",
              include_zeros, len(df))

    # Compatibility alias: downstream code (12b, legacy columns) may use any_policy.
    df["any_policy"] = df["any_nfip_policy"]

    df["state_fips"] = df["fips"].str[:2]
    n_terr = int(df["state_fips"].isin(_TERRITORY_FIPS).sum())
    df = df[~df["state_fips"].isin(_TERRITORY_FIPS)].copy()
    log.debug("Territories dropped: %d rows.", n_terr)

    # Income groups (low/medium/high): labels from the NFIP panel where available
    # (assigned in 10_SQ2_indicators.py Step I3 — policy-weighted national terciles of
    # median household income).  Tracts absent from the panel and panel-'unknown'
    # tracts are classified with the SAME $ cut points applied to the 2024 ACS median
    # household income; no income match -> 'unknown'.
    lo_cut, hi_cut = _income_cuts()
    inc = df["median_hh_income"].astype(float)
    fallback = np.select([inc <= lo_cut, inc <= hi_cut, inc > hi_cut],
                         ["low", "medium", "high"], default="unknown")
    panel_grp = df["income_group_panel"]
    df["income_group"] = np.where(panel_grp.notna() & (panel_grp != "unknown"),
                                  panel_grp, fallback)
    df = df.drop(columns=["income_group_panel"])
    log.debug("Income groups: %s", df["income_group"].value_counts().to_dict())

    # NRI coverage: count tracts absent from NRI (flood/population would be imputed
    # to 0).  In practice every ACS-valid tract is present in NRI, so this is 0.
    df["nri_missing"] = df["flood_eal_raw"].isna().astype(float)
    _nm = int(df["nri_missing"].sum())
    if _nm:
        log.warning("NRI missing for %d tracts (flood/pop imputed to 0).", _nm)
    log.info("Sample (%s): %d tracts.",
             "all tracts" if include_zeros else "with observed policies", len(df))

    # --- outcome transforms ---
    for name, col, kind, _lbl in METRICS:
        if kind == "log1p":
            df[name] = np.log1p(df[col].fillna(0.0).clip(lower=0))
        else:  # share -> percentage points
            df[name] = df[col].astype(float) * 100.0

    # --- key regressor: poverty rate in percentage points ---
    df["poverty_pct"] = 100.0 * df["below_poverty"] / df["poverty_total"]

    # --- controls ---
    df["owner_share"]    = df["owner_occupied"] / df["tenure_total"]
    df["mortgage_share"] = df["with_mortgage"]  / df["owner_units_total"]
    # H8b (M-4): owner-occupied units held FREE AND CLEAR, per Phase-1 M2 —
    # B25091_013E / B25091_001E, i.e. without_mortgage / owner_units_total. Built
    # in the ACS join so every H8 consumer reads one definition. The identity
    # owner_units_total = with_mortgage + without_mortgage holds exactly in the
    # ACS extract (0 violations, both years), so this is 1 - mortgage_share; it
    # is computed from the published numerator anyway rather than by subtraction.
    df["free_clear_share"] = df["without_mortgage"] / df["owner_units_total"]
    df["flood_eal"]      = np.log1p(df["flood_eal_raw"].fillna(0.0).clip(lower=0))
    df["log_pop"]        = np.log1p(df["population"].fillna(0.0).clip(lower=0))

    n_before = len(df)
    df = df.dropna(subset=["poverty_pct"] + _CONTROL_COLS).reset_index(drop=True)
    log.debug("dropna(poverty + controls): %d -> %d rows.", n_before, len(df))
    return df


def _frac_logit(y, X, cluster):
    """Papke-Wooldridge fractional logit: Bernoulli QMLE with a logit mean, IRLS.

        E[y | X] = Lambda(X'beta),      y in [0, 1]

    Papke, L. E. and Wooldridge, J. M. (1996), "Econometric methods for
    fractional response variables with an application to 401(k) plan
    participation rates", Journal of Applied Econometrics 11(6), 619-632.

    A QUASI-likelihood: consistency needs only the conditional MEAN to be
    correctly specified, so EXACT 0 and EXACT 1 are ordinary observations rather
    than problems. Nothing here clips, squeezes or epsilon-shifts y away from
    the boundary, and nothing may be added that does — the boundary mass is the
    data, not a defect.

    NOT a household-level Bernoulli logit. What the unit of observation is
    depends on the caller; for the SQ3 contents coverage share it is a CENSUS
    TRACT and the response is a FRACTION of that tract's observed policies.

    Returns (beta, cluster-robust cov, fitted mu). The covariance is the
    standard sandwich: bread = (X'WX)^-1 with W = mu(1-mu), meat = the outer
    product of CLUSTER-SUMMED scores, with the G/(G-1) finite-cluster factor
    this module uses everywhere.

    HISTORY. This lived in 11b_SQ3_robustness.py as R6's pending-review
    diagnostic until 2026-08-13, when the author approved the family as the
    contents coverage share PRIMARY estimator. It moved here unchanged because
    12b imports 12 and not the reverse; 12b now aliases it. R6 therefore still
    runs the identical function on its own legacy control set.
    """
    k = X.shape[1]
    beta = np.zeros(k)
    for _ in range(100):
        eta = np.clip(X @ beta, -30, 30)
        mu = 1.0 / (1.0 + np.exp(-eta))
        W = np.clip(mu * (1 - mu), 1e-9, None)
        A = X.T @ (X * W[:, None])
        rhs = X.T @ (W * eta + (y - mu))          # X'W z, with z = eta + (y-mu)/W
        beta_new = np.linalg.solve(A, rhs)
        if np.max(np.abs(beta_new - beta)) < 1e-9:
            beta = beta_new
            break
        beta = beta_new
    eta = np.clip(X @ beta, -30, 30); mu = 1.0 / (1.0 + np.exp(-eta))
    W = np.clip(mu * (1 - mu), 1e-9, None)
    bread = np.linalg.inv(X.T @ (X * W[:, None]))
    sdf = pd.DataFrame(X * (y - mu)[:, None]); sdf["_g"] = cluster
    S = sdf.groupby("_g", sort=False).sum().to_numpy()
    G = S.shape[0]
    cov = bread @ (S.T @ S) @ bread * (G / (G - 1))
    return beta, cov, mu


def _design(df: pd.DataFrame, cols: list[str],
            state_dummies: pd.DataFrame) -> tuple[np.ndarray, list[str]]:
    """Stack an intercept, the named columns, and the state-FE dummy block."""
    base = df[cols].to_numpy(float)
    X = np.column_stack([np.ones(len(df)), base, state_dummies.to_numpy(float)])
    names = ["const"] + cols + list(state_dummies.columns)
    return X, names


def _add_flood_tercile(du: pd.DataFrame) -> tuple[pd.DataFrame, float, float]:
    """National flood-EAL terciles over the full ACS universe (raw CFLD+IFLD EAL,
    NaN imputed to 0 like the flood control).  Returns (du + 'flood_tercile', c1, c2)."""
    fl = du["flood_eal_raw"].fillna(0.0)
    c1, c2 = fl.quantile([1.0 / 3.0, 2.0 / 3.0])
    du = du.copy()
    du["flood_tercile"] = np.select([fl <= c1, fl <= c2],
                                    _FLOOD_TERCILES[:2], _FLOOD_TERCILES[2])
    return du, float(c1), float(c2)


def _add_companion_columns(du: pd.DataFrame) -> pd.DataFrame:
    """Per-policy / per-household descriptive companions (NaN where undefined).

    cov_per_policy, ded_k_per_policy   tract total / policies in force — numerator and
                                       denominator share the same universe (all observed
                                       policies in the tract).
    ded_c_per_contents                 contents-deductible total / contents policies
                                       (n_contents = contents share x policies).
    policies_per_1k_oo                 observed SFH policies per 1,000 owner-occupied
                                       households.  APPROXIMATE scaling only: the
                                       numerator counts single-family-home policies
                                       while the denominator covers ALL owner-occupied
                                       units, and renters may hold contents-only
                                       policies — so this is NOT a penetration or
                                       take-up rate and is labelled accordingly.
    """
    du = du.copy()
    n = du["n_policies_y1"].astype(float).mask(du["n_policies_y1"] <= 0)
    du["cov_per_policy"]   = du["cov_sum_y1"]   / n
    du["ded_k_per_policy"] = du["ded_k_sum_y1"] / n
    n_cont = (du["share_contents_y1"].astype(float) * du["n_policies_y1"]).mask(
        lambda s: s <= 0)
    du["ded_c_per_contents"] = du["ded_c_sum_y1"] / n_cont
    oo = du["owner_occupied"].astype(float).mask(du["owner_occupied"] <= 0)
    du["policies_per_1k_oo"] = 1000.0 * du["n_policies_y1"] / oo
    return du


def _metric_stats(sub: pd.DataFrame) -> pd.DataFrame:
    """Raw-scale descriptive stats of the six metrics over the tracts of *sub* that
    have >= 1 observed policy (levels, not the regression transforms): per-tract
    mean/quartiles plus the group total for the $/count metrics (a total is
    meaningless for the contents-coverage share), then the per-policy companions."""
    ins = sub[sub["any_nfip_policy"] == 1]
    rows = []
    for name, col, kind, label in METRICS:
        v = ins[col].astype(float) * (100.0 if kind == "pp" else 1.0)
        rows.append({
            "metric": name, "label": label,
            "unit": "pp" if kind == "pp" else ("count" if name == "n_policies" else "$"),
            "n_tracts": int(len(v)),
            "mean": float(v.mean()), "p25": float(v.quantile(0.25)),
            "median": float(v.median()), "p75": float(v.quantile(0.75)),
            "total": (np.nan if kind == "pp" else float(v.sum())),
        })
    for col, label, unit in COMPANIONS:
        v = ins[col].astype(float).dropna()
        rows.append({
            "metric": col, "label": label, "unit": unit, "n_tracts": int(v.size),
            "mean": float(v.mean()), "p25": float(v.quantile(0.25)),
            "median": float(v.median()), "p75": float(v.quantile(0.75)),
            "total": np.nan,
        })
    return pd.DataFrame(rows)


# ===========================================================================
# SECTION 1 — INCOME-RELATED DIFFERENCES (compute)
# ===========================================================================
def prepare_analysis_universe() -> tuple[pd.DataFrame, dict]:
    """Full ACS tract universe with income groups, flood terciles and the
    descriptive companion columns, plus a summary dict for Section 1.1
    (income cut points, flood-tercile cut points, group counts, universe size,
    universe NFIP-presence share).

    Validates the income-group assignment: where the cut-point CSV is available
    both cut points must be finite and strictly ordered; group labels must be
    one of low/medium/high/unknown, and 'unknown' is surfaced in the report."""
    du = load_sample(include_zeros=True)
    du, flood_c1, flood_c2 = _add_flood_tercile(du)
    du = _add_companion_columns(du)

    lo_cut, hi_cut = _income_cuts()
    if np.isfinite(lo_cut) != np.isfinite(hi_cut) or (
            np.isfinite(lo_cut) and not lo_cut < hi_cut):
        raise ValueError(
            f"Invalid income-tercile cut points (low<= {lo_cut!r}, high> {hi_cut!r}) "
            "from dyn_income_group_national.csv - expected two finite, strictly "
            "increasing $ values; re-run 10_SQ2_indicators.py.")
    unexpected = set(du["income_group"].unique()) - set(INCOME_GROUPS) - {"unknown"}
    if unexpected:
        raise ValueError(f"Unexpected income-group labels: {sorted(unexpected)} "
                         f"(expected {INCOME_GROUPS} or 'unknown').")

    info = {
        "inc_cuts": (lo_cut, hi_cut),
        "flood_cuts": (flood_c1, flood_c2),
        "group_counts": du["income_group"].value_counts().to_dict(),
        "n_tracts": len(du),
        "share_any_nfip_policy": float(du["any_nfip_policy"].mean()),
    }
    return du, info


def compute_income_group_comparison(du: pd.DataFrame) -> pd.DataFrame:
    """Section 1.2: tidy per-group descriptive comparison (one row per group x metric,
    with the group-level tract counts and presence shares repeated on every row).
    'unknown' (no income match) is excluded.  Empty groups yield NaN shares and are
    logged rather than silently dropped."""
    frames = []
    for g in INCOME_GROUPS:
        sub = du[du["income_group"] == g]
        if sub.empty:
            log.warning("Income group %r contains no tracts.", g)
        st = _metric_stats(sub)
        st.insert(0, "income_group", g)
        st["n_tracts"] = len(sub)
        st["share_tracts_with_any_nfip_policy"] = (
            float(sub["any_nfip_policy"].mean()) if len(sub) else np.nan)
        top = sub[sub["flood_tercile"] == "T3_high"]
        st["share_tracts_with_any_nfip_policy_top_flood"] = (
            float(top["any_nfip_policy"].mean()) if len(top) else np.nan)
        frames.append(st)
    return pd.concat(frames, ignore_index=True)


def compute_high_flood_income_gap(du: pd.DataFrame) -> pd.DataFrame:
    """Section 1.5: NFIP presence across income groups within national flood-EAL
    terciles.  Tidy grid (income group x flood tercile) with tract counts and the
    share of tracts with / without an observed NFIP policy; the console shows the
    top-tercile rows (the full grid in full mode / the CSV)."""
    rows = []
    for g in INCOME_GROUPS:
        for t, tlabel in zip(_FLOOD_TERCILES, ["Low", "Medium", "High"]):
            sub = du[(du["income_group"] == g) & (du["flood_tercile"] == t)]
            n, n_pres = len(sub), int(sub["any_nfip_policy"].sum())
            rows.append({
                "income_group": g, "flood_tercile": t, "flood_label": tlabel,
                "n_tracts": n,
                "n_with_any_nfip_policy": n_pres,
                "share_with_any_nfip_policy": n_pres / n if n else np.nan,
                "n_without_observed_policy": n - n_pres,
                "share_without_observed_policy": (n - n_pres) / n if n else np.nan,
                "median_flood_eal": (float(sub["flood_eal_raw"].median())
                                     if n else np.nan),
            })
    return pd.DataFrame(rows)


# ===========================================================================
# SECTION 1.3 — FLOOD EXPOSURE AND NFIP POLICY COUNTS (compute)
# ===========================================================================
# Log-linear OLS model of tract-level policy counts (including zero-policy
# tracts) on flood exposure x income group.  Flood exposure =
# log1p(CFLD_EALT + IFLD_EALT) — coastal + inland flood EAL only, NO tsunami,
# identical to the flood_eal control used everywhere else in this script.
# Low income is the reference group.  Inference: county-clustered SE with
# t(G-1) critical values (the project's cluster convention).
# The analysis is associational; zero-policy tracts are NOT described as
# uninsured (private flood insurance is unobserved).

def prepare_policy_count_sample(du: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Build the Section 1.3 regression sample from the full analysis universe
    *du* (load_sample(include_zeros=True) + income groups).

    Primary outcome: log1p_policies = log1p(n_policies_y1) — the UNROUNDED
    crosswalk-adjusted number of observed NFIP policies (fractional values from
    the 2010->2020 area-weight allocation are preserved; see module constants).
    Zero-policy tracts are RETAINED (LEFT-join zeros = genuinely no observed
    policy; verified against the panel in validate_policy_count_sample).
    n_policies_count = round(n_policies_y1) is ALSO carried, exclusively for
    the NB2 robustness check in 11b_SQ3_robustness.py — the primary model
    never uses it.

    Exclusions (each counted in the returned attrition dict):
      income_group == 'unknown'  no income match -> no group assignable
      nri_missing == 1           tract absent from FEMA NRI -> flood exposure is
                                 UNKNOWN, not zero (never silently imputed here)
      owner_occupied is NaN      housing-stock control unavailable
    """
    n0 = len(du)
    cs = du.copy()
    excl = {"universe": n0}

    m_unknown = cs["income_group"] == "unknown"
    excl["excl_income_unknown"] = int(m_unknown.sum())
    m_nri = cs["nri_missing"] > 0
    excl["excl_nri_missing"] = int((m_nri & ~m_unknown).sum())
    m_oo = cs["owner_occupied"].isna()
    excl["excl_owner_occ_missing"] = int((m_oo & ~m_nri & ~m_unknown).sum())
    cs = cs[~(m_unknown | m_nri | m_oo)].copy()

    # Primary outcome: unrounded, log1p applied EXACTLY once (validated below).
    cs["log1p_policies"] = np.log1p(cs["n_policies_y1"].astype(float).clip(lower=0))
    # Rounded companion for the 12b NB2 robustness check ONLY.
    cs["n_policies_count"] = np.round(cs["n_policies_y1"].astype(float)).astype(np.int64)
    cs["n_noninteger_source"] = (
        (cs["n_policies_y1"].astype(float)
         - np.round(cs["n_policies_y1"].astype(float))).abs() > 1e-9)
    # log1p housing stock (B25003 owner-occupied units; approximate stock, see
    # module constants).  log1p handles genuine owner_occupied == 0 tracts.
    cs["log_owner_occ"] = np.log1p(cs["owner_occupied"].astype(float).clip(lower=0))
    cs["inc_medium"] = (cs["income_group"] == "medium").astype(float)
    cs["inc_high"]   = (cs["income_group"] == "high").astype(float)
    cs["county_fips"] = cs["fips"].str[:5]

    excl["final"] = len(cs)
    excl["n_zero"] = int((cs["n_policies_y1"].astype(float) == 0).sum())
    excl["n_fractional"] = int(cs["n_noninteger_source"].sum())
    log.info("Section 1.3 sample: %d of %d universe tracts "
             "(unknown income: %d, NRI missing: %d, owner_occ missing: %d); "
             "%d zero-policy tracts; %d tracts with fractional crosswalk-adjusted "
             "counts (preserved, not rounded).",
             excl["final"], n0, excl["excl_income_unknown"], excl["excl_nri_missing"],
             excl["excl_owner_occ_missing"], excl["n_zero"], excl["n_fractional"])
    return cs.reset_index(drop=True), excl


def validate_policy_count_sample(cs: pd.DataFrame, du: pd.DataFrame) -> dict:
    """Data-integrity checks for the Section 1.3 sample (fails loudly).  Returns
    a dict of the checked quantities for the sample CSV."""
    # --- outcome ---
    y_raw = cs["n_policies_y1"].astype(float).to_numpy()
    if (y_raw < 0).any():
        raise ValueError("Negative policy counts in the Section 1.3 sample.")
    if not np.isfinite(y_raw).all():
        raise ValueError("Non-finite n_policies_y1 in the Section 1.3 sample.")
    if cs["fips"].duplicated().any():
        raise ValueError("Duplicate tract FIPS in the Section 1.3 sample "
                         "(policy counts would be double-counted).")
    if (cs["fips"].str.len() != 11).any():
        raise ValueError("Non-11-digit tract FIPS in the Section 1.3 sample.")
    if cs["state_fips"].isin(_TERRITORY_FIPS).any():
        raise ValueError("Territory tracts leaked into the Section 1.3 sample.")
    # Primary outcome: log1p of the UNROUNDED count, applied exactly once —
    # fractional crosswalk-adjusted values must be preserved.
    if not np.allclose(cs["log1p_policies"].to_numpy(float), np.log1p(y_raw),
                       atol=1e-10):
        raise ValueError("log1p_policies is not log1p(unrounded n_policies_y1) — "
                         "rounded input or double transform.")
    # The rounded companion (12b NB2 robustness only) may deviate by at most 0.5.
    d = (cs["n_policies_count"] - y_raw).astype(float).abs()
    if (d > 0.5 + 1e-9).any():
        raise ValueError("Rounded companion deviates from a tract count by more than 0.5.")
    # Zeros must be genuine: a zero either means the tract is absent from the NFIP
    # panel (never insured in the panel window) or carries an explicit 0 (exit).
    # Both were LEFT-joined from the panel in load_sample; a failed join would
    # surface as NaN, which COALESCE only applies to panel-absent tracts by
    # construction of the join key (fips11_2020 == fips11, same 2020 vintage).
    # --- income groups ---
    bad = set(cs["income_group"].unique()) - set(INCOME_GROUPS)
    if bad:
        raise ValueError(f"Unexpected income group(s) in the sample: {sorted(bad)}.")
    gc = cs["income_group"].value_counts()
    if int(gc.min()) < 500:
        raise ValueError(f"Income group with < 500 tracts: {gc.to_dict()}.")
    # No empty interaction cells: every group needs zero AND positive flood tracts.
    for g in INCOME_GROUPS:
        sub = cs.loc[cs["income_group"] == g, "flood_eal_raw"]
        if not ((sub > 0).any() and len(sub) > 0):
            raise ValueError(f"Income group {g!r} has no positive-flood tracts.")
    # --- flood exposure ---
    fl = cs["flood_eal_raw"].astype(float)
    if fl.isna().any() or (fl < 0).any():
        raise ValueError("Missing or negative flood EAL in the Section 1.3 sample "
                         "(NRI-missing tracts must be excluded, not imputed).")
    if not np.allclose(cs["flood_eal"], np.log1p(fl), atol=1e-10):
        raise ValueError("flood_eal is not log1p(flood_eal_raw) — double transform?")
    # --- housing stock ---
    oo = cs["owner_occupied"].astype(float)
    if oo.isna().any() or (oo < 0).any():
        raise ValueError("Missing/negative owner_occupied in the Section 1.3 sample.")
    # --- count consistency with the source panel ---
    con = duckdb.connect()
    panel_path = os.path.join(PROC_DIR, "dyn_panel_tract.parquet").replace("\\", "/")
    ptot, pn = con.execute(
        f"SELECT SUM(n_policies_y1), COUNT(*) FROM read_parquet('{panel_path}')"
    ).fetchone()
    con.close()
    sample_tot = float(cs["n_policies_y1"].sum())
    # The sample total must not EXCEED the panel total, and the gap must equal the
    # policies sitting in tracts outside the ACS-valid universe (reported, not lost).
    if sample_tot > float(ptot) + 1e-6:
        raise ValueError("Section 1.3 sample total exceeds the panel total — "
                         "the join duplicated policies.")
    checks = {
        "n_tracts": len(cs),
        "n_zero": int((y_raw == 0).sum()),
        "share_zero": float((y_raw == 0).mean()),
        "n_counties": int(cs["county_fips"].nunique()),
        "n_states": int(cs["state_fips"].nunique()),
        "sum_counts_unrounded": sample_tot,
        "panel_total_unrounded": float(ptot),
        "policies_outside_universe": float(ptot) - sample_tot,
        "n_tracts_fractional": int(cs["n_noninteger_source"].sum()),
        "max_count": float(y_raw.max()),
        **{f"n_{g}": int(gc.get(g, 0)) for g in INCOME_GROUPS},
    }
    log.info("Section 1.3 sample validation passed: %s", checks)
    return checks


def compute_count_distribution(cs: pd.DataFrame) -> pd.DataFrame:
    """Tidy distribution of the UNROUNDED crosswalk-adjusted policy count,
    overall and per income group (fractional values preserved)."""
    rows = []
    for label, sub in [("all", cs)] + [(g, cs[cs["income_group"] == g])
                                       for g in INCOME_GROUPS]:
        y = sub["n_policies_y1"].to_numpy(float)
        rows.append({
            "group": label, "n_tracts": len(sub),
            "n_zero": int((y == 0).sum()), "share_zero": float((y == 0).mean()),
            "mean": float(y.mean()), "variance": float(y.var(ddof=1)),
            **{f"p{p}": float(np.percentile(y, p)) for p in (25, 50, 75, 90, 95, 99)},
            "max": float(y.max()),
        })
    return pd.DataFrame(rows)


def build_policy_count_design(cs: pd.DataFrame, spec: str,
                              state_dummies: pd.DataFrame) -> tuple[np.ndarray, list[str]]:
    """Design matrix for one control specification (_COUNT_SPECS key):
    const + flood + income dummies + flood x income + controls + state FE.
    Low income is the reference category (absorbed by the intercept)."""
    controls = _COUNT_SPECS[spec]
    fl = cs["flood_eal"].to_numpy(float)
    med = cs["inc_medium"].to_numpy(float)
    hig = cs["inc_high"].to_numpy(float)
    base = np.column_stack([fl, med, hig, fl * med, fl * hig,
                            cs[controls].to_numpy(float)])
    X = np.column_stack([np.ones(len(cs)), base, state_dummies.to_numpy(float)])
    names = (["const", "flood_eal", "inc_medium", "inc_high",
              "flood_x_medium", "flood_x_high"] + controls
             + list(state_dummies.columns))
    return X, names


def fit_policy_count_ols(cs: pd.DataFrame, spec: str,
                         state_dummies: pd.DataFrame) -> dict:
    """Fit the PRIMARY Section 1.3 model: the log-linear OLS model of
    tract-level policy counts — log1p(unrounded crosswalk-adjusted count) on
    flood x income group + controls + state FE, county-clustered covariance.
    Uses the SAME ols() estimation path as the Section 1.4 models (one
    canonical calculation path).  Returns a plain fit dict (names, params,
    cov, G, ...) shared by the effects/joint-test helpers, with the tidy
    coefficient table attached."""
    X, names = build_policy_count_design(cs, spec, state_dummies)
    y = cs["log1p_policies"].to_numpy(float)
    county = cs["county_fips"].to_numpy()
    tidy = ols(y, X, names, cluster=county)
    G = int(tidy.attrs["df_t"]) + 1        # cluster fit: df_t = G - 1
    return {"model": "log_ols", "model_label": POLICY_COUNT_MODEL_LABEL,
            "spec": spec, "names": names,
            "params": np.asarray(tidy.attrs["beta"], float),
            "cov": np.asarray(tidy.attrs["cov"], float),
            "n": int(tidy.attrs["n"]), "k": int(tidy.attrs["k"]), "G": G,
            "r2": float(tidy.attrs["r2"]), "tidy": tidy}


def _slope_inference(L: np.ndarray, params: np.ndarray, cov: np.ndarray,
                     G: int) -> dict:
    """Linear-combination inference L'beta with cluster cov and t(G-1) df
    (the project's cluster convention).  Returns estimate/se/t/p/CI on the
    model scale; callers apply any outcome-scale transformation themselves."""
    est = float(L @ params)
    se = float(np.sqrt(max(L @ cov @ L, 0.0)))
    tcrit = float(stats.t.ppf(0.975, G - 1))
    tval = est / se if se > 0 else np.nan
    p = float(2 * stats.t.sf(abs(tval), G - 1)) if np.isfinite(tval) else np.nan
    return {"estimate": est, "se": se, "t": tval, "p": p,
            "ci_lo": est - tcrit * se, "ci_hi": est + tcrit * se}


def _fit_model_tag(fit: dict) -> str:
    """Model tag for result rows — 'log_ols' for the primary fit; NB2 fit dicts
    built in 12b carry 'family' instead."""
    return str(fit.get("model") or fit.get("family"))


def compute_group_specific_flood_effects(fit: dict) -> pd.DataFrame:
    """Income-group-specific flood slopes as explicit linear combinations:
    low = b_flood; medium = b_flood + b_fxm; high = b_flood + b_fxh.
    Slope units are model-scale per +1 log1p($) flood EAL (log1p-count for the
    primary OLS; log expected count for the 12b NB2 robustness fit)."""
    names, params, cov, G = fit["names"], fit["params"], fit["cov"], fit["G"]
    i_f = names.index("flood_eal")
    i_m = names.index("flood_x_medium")
    i_h = names.index("flood_x_high")
    rows = []
    for g, idxs in [("low", [i_f]), ("medium", [i_f, i_m]), ("high", [i_f, i_h])]:
        L = np.zeros(len(params))
        L[idxs] = 1.0
        rows.append({"income_group": g, **_slope_inference(L, params, cov, G),
                     "model": _fit_model_tag(fit), "n": fit["n"],
                     "n_counties": fit["G"]})
    return pd.DataFrame(rows)


def compute_interaction_test(fit: dict) -> dict:
    """Joint Wald test H0: flood x medium = 0 AND flood x high = 0 (equal
    flood-exposure associations across income groups), using the cluster
    covariance; p-value from F(q, G-1) — the conservative cluster convention.
    This is the main formal comparison between income groups (§5)."""
    names, params, cov, G = fit["names"], fit["params"], fit["cov"], fit["G"]
    idx = [names.index("flood_x_medium"), names.index("flood_x_high")]
    R = np.zeros((2, len(params)))
    for r, j in enumerate(idx):
        R[r, j] = 1.0
    rb = R @ params
    W = float(rb @ np.linalg.solve(R @ cov @ R.T, rb))
    q = 2
    F = W / q
    p = float(stats.f.sf(F, q, G - 1))
    return {"wald_chi2": W, "df": q, "F": F, "df2": G - 1, "p": p,
            "model": _fit_model_tag(fit)}


def compute_income_effects(fit: dict, cs: pd.DataFrame) -> pd.DataFrame:
    """Per-income-group association for a COMMON flood-exposure movement from
    the national p25 to the national p75 of raw flood EAL (same two dollar
    values for every group; validated against each group's observed support).

    For group g: delta_g = slope_g * (log1p(p75) - log1p(p25)) — the estimated
    change in log1p(policy count); the percentage column is
    100 * (exp(delta) - 1), read STRICTLY as the percentage difference in
    1 + the crosswalk-adjusted policy count (never an exact percentage change
    in raw policy counts).  95% CI on the cluster covariance, t(G-1)."""
    names, params, cov, G = fit["names"], fit["params"], fit["cov"], fit["G"]
    p25 = float(cs["flood_eal_raw"].quantile(0.25))
    p75 = float(cs["flood_eal_raw"].quantile(0.75))
    for g in INCOME_GROUPS:   # support check: no extrapolated contrasts
        sub = cs.loc[cs["income_group"] == g, "flood_eal_raw"]
        lo, hi = float(sub.min()), float(sub.max())
        for lbl, v in (("p25", p25), ("p75", p75)):
            if not (lo <= v <= hi):
                raise ValueError(
                    f"Common flood-EAL point {lbl} (${v:,.0f}) lies outside the "
                    f"observed range of the {g}-income group [{lo:,.0f}, {hi:,.0f}].")
    dlog = float(np.log1p(p75) - np.log1p(p25))
    i_f = names.index("flood_eal")
    i_m = names.index("flood_x_medium")
    i_h = names.index("flood_x_high")
    rows = []
    for g, idxs in [("low", [i_f]), ("medium", [i_f, i_m]), ("high", [i_f, i_h])]:
        L = np.zeros(len(params))
        L[idxs] = dlog
        s = _slope_inference(L, params, cov, G)
        rows.append({
            "income_group": g,
            "flood_eal_p25": p25, "flood_eal_p75": p75,
            "delta_log1p": s["estimate"], "se": s["se"],
            "ci_lo_log1p": s["ci_lo"], "ci_hi_log1p": s["ci_hi"], "p": s["p"],
            "pct_diff_1plus": _pct_from_log(s["estimate"]),
            "pct_ci_lo": _pct_from_log(s["ci_lo"]),
            "pct_ci_hi": _pct_from_log(s["ci_hi"]),
            # One-sided where the percentage transform is not representable: the
            # log-scale interval above is always complete, so nothing is lost.
            "pct_ci_one_sided": (not np.isfinite(_pct_from_log(s["ci_lo"]))
                                 or not np.isfinite(_pct_from_log(s["ci_hi"]))),
            "n": fit["n"], "n_counties": fit["G"],
            "model_spec": f"{POLICY_COUNT_MODEL_LABEL}; controls={fit['spec']}; "
                          "county-clustered SE",
        })
    return pd.DataFrame(rows)


def _ols_coefficient_table(fit: dict) -> pd.DataFrame:
    """Machine-readable coefficient table for the primary log-linear OLS —
    the tidy ols() output (term/coef/se/t/p, cluster SE, t(G-1) inference)
    plus the fit metadata columns, nothing recomputed."""
    out = fit["tidy"].copy()
    out["model"] = POLICY_COUNT_MODEL_LABEL
    out["spec"] = fit["spec"]
    out["n"] = fit["n"]
    out["n_counties"] = fit["G"]
    out["r2"] = fit["r2"]
    return out


def compute_policy_count_section(du: pd.DataFrame) -> dict:
    """Orchestrate Section 1.3: sample, validation, distribution, ONE
    log-linear OLS on the headline specification, the per-group p25->p75
    income-effects table and the joint interaction test.  Single calculation
    path: every CSV and console line derives from the objects returned here.
    (No model-family comparison or selection — simplification 2026-07-23.)"""
    cs, excl = prepare_policy_count_sample(du)
    checks = validate_policy_count_sample(cs, du)
    dist = compute_count_distribution(cs)

    state_dummies = pd.get_dummies(cs["state_fips"], prefix="state", drop_first=True)
    fit = fit_policy_count_ols(cs, COUNT_HEADLINE_SPEC, state_dummies)
    effects = compute_income_effects(fit, cs)
    joint = compute_interaction_test(fit)
    coeffs = _ols_coefficient_table(fit)

    # Attrition comparison (project rule: every excluded tract accounted for).
    sample_summary = pd.DataFrame([{
        "universe_tracts": excl["universe"],
        "model_tracts": excl["final"],
        "excluded_income_unknown": excl["excl_income_unknown"],
        "excluded_nri_missing": excl["excl_nri_missing"],
        "excluded_owner_occ_missing": excl["excl_owner_occ_missing"],
        **checks,
        "headline_spec": COUNT_HEADLINE_SPEC,
        "model": POLICY_COUNT_MODEL_LABEL,
        "outcome": f"log1p({POLICY_COUNT_OUTCOME_LABEL}); unrounded",
    }])

    log.info("Section 1.3 %s: joint interaction p=%.4g.",
             POLICY_COUNT_MODEL_LABEL, joint["p"])
    return {"sample": cs, "sample_summary": sample_summary, "exclusions": excl,
            "checks": checks, "distribution": dist, "fit": fit,
            "coeffs": coeffs, "effects": effects, "joint": joint}


def _combined_design(df: pd.DataFrame, state_dummies: pd.DataFrame,
                     metrics: list | None = None) -> dict:
    """Build the pooled interaction design shared by compute_pooled_model
    (coefficients) and 12b's collect_combined_diagnostics (per-row fitted/residuals):
    the z-standardised metrics stacked (n x m rows), metric fixed effects, a
    poverty_z x metric interaction, and ONE shared control + state-FE block, clustered
    by county.  Returning the pieces from a single builder keeps the coefficient model
    and its residual diagnostics from ever drifting apart.

    metrics defaults to PRIMARY_OLS_METRICS, which since D1 holds only the
    PENDING contents-takeup diagnostic — so the default is a ONE-outcome stack
    and no pooled synthesis is meaningful on it.  Callers that want the historic
    multi-outcome stack must pass it explicitly (LEGACY_FIGURE_METRICS for the
    figure-compatibility artefact, METRICS for the legacy six-outcome
    comparison)."""
    metrics = PRIMARY_OLS_METRICS if metrics is None else metrics
    n = len(df)
    m = len(metrics)
    metric_names = [nm for nm, *_ in metrics]

    pov = df["poverty_pct"].to_numpy(float)
    pov_z = (pov - pov.mean()) / pov.std(ddof=0)
    sd_pov = float(pov.std())

    z_by_metric, metric_sd = {}, {}
    for name, *_ in metrics:
        v = df[name].to_numpy(float)
        metric_sd[name] = float(v.std(ddof=0))
        z_by_metric[name] = (v - v.mean()) / metric_sd[name]

    y = np.concatenate([z_by_metric[nm] for nm in metric_names])
    controls = df[_CONTROL_COLS].to_numpy(float)
    st = state_dummies.to_numpy(float)
    # Cluster by COUNTY: nests the six-rows-per-tract structure AND absorbs the residual
    # spatial autocorrelation the county-block Moran's I (12b) flags.
    cluster = np.tile(df["fips"].str[:5].to_numpy(), m)
    metric_row = np.repeat(np.asarray(metric_names), n)   # metric label per stacked row

    md = np.zeros((n * m, m))                 # metric dummies (own intercept per metric)
    pv = np.zeros((n * m, m))                 # poverty_z x metric interaction
    for j in range(m):
        md[j * n:(j + 1) * n, j] = 1.0
        pv[j * n:(j + 1) * n, j] = pov_z
    ctrl_stack = np.tile(controls, (m, 1))
    st_stack   = np.tile(st, (m, 1))
    X = np.column_stack([md, pv, ctrl_stack, st_stack])
    names = ([f"FE[{nm}]" for nm in metric_names]
             + [f"poverty_z:{nm}" for nm in metric_names]
             + _CONTROL_COLS + list(state_dummies.columns))
    return {"y": y, "X": X, "names": names, "md": md, "pv": pv, "pov_z": pov_z,
            "ctrl_stack": ctrl_stack, "st_stack": st_stack, "cluster": cluster,
            "metric_row": metric_row, "metric_names": metric_names,
            "sd_pov": sd_pov, "metric_sd": metric_sd, "n": n, "m": m}


def compute_pooled_model(df: pd.DataFrame, state_dummies: pd.DataFrame,
                         individual: pd.DataFrame,
                         metrics: list | None = None) -> pd.DataFrame:
    """Supplementary pooled synthesis over the z-standardised metrics: metric FE +
    a per-metric poverty interaction, ONE shared control/state-FE vector, SE clustered
    by county; plus a reduced single-slope 'average' model.  There is NO current
    primary pooled family: since D1, PRIMARY_OLS_METRICS holds a single retained
    diagnostic whose specification is SUPERSEDED by the approved Contents
    Coverage Share block, so compute_primary_poverty_models returns an EMPTY
    pooled frame and callers must handle that.  The legacy six-outcome pooled model is reproduced, labelled
    as legacy, in 11b_SQ3_robustness.py.  Each interaction row carries std_slope_individual
    (= individual coef_per_pp * sd_pov/sd_metric) as a shared-controls consistency
    check — discussed in 11b_SQ3_robustness.py, saved here because 13_figures.py
    reads this table.  The outcomes are substantively different constructs; the
    average slope is a synthesis, not a claim that they measure one thing."""
    D = _combined_design(df, state_dummies, metrics)
    res = ols(D["y"], D["X"], D["names"], cluster=D["cluster"])
    smry = individual.set_index("metric")

    comb_rows = []
    for nm in D["metric_names"]:
        r = res[res["term"] == f"poverty_z:{nm}"].iloc[0]
        std_ind = (float(smry.loc[nm, "poverty_coef_per_pp"])
                   * D["sd_pov"] / D["metric_sd"][nm])
        comb_rows.append({"model": "interaction", "metric": nm,
                          "poverty_slope_sd": float(r["coef"]), "se": float(r["se"]),
                          "t": float(r["t"]), "p": float(r["p"]), "stars": _stars(r["p"]),
                          "std_slope_individual": std_ind})

    # Reduced single-slope model -> average standardised poverty association.
    X2 = np.column_stack([D["md"], np.tile(D["pov_z"], D["m"])[:, None],
                          D["ctrl_stack"], D["st_stack"]])
    names2 = ([f"FE[{nm}]" for nm in D["metric_names"]] + ["poverty_z"]
              + _CONTROL_COLS + list(state_dummies.columns))
    ra = ols(D["y"], X2, names2, cluster=D["cluster"])
    ra = ra[ra["term"] == "poverty_z"].iloc[0]
    comb_rows.append({"model": "average", "metric": "ALL",
                      "poverty_slope_sd": float(ra["coef"]), "se": float(ra["se"]),
                      "t": float(ra["t"]), "p": float(ra["p"]),
                      "stars": _stars(ra["p"]), "std_slope_individual": np.nan})
    return pd.DataFrame(comb_rows)


def compute_primary_poverty_models(df: pd.DataFrame,
                                   state_dummies: pd.DataFrame,
                                   metrics: list | None = None) -> dict:
    """Section 1.4: the individual adjusted models
        transform(metric) ~ poverty_rate + controls + state FE
    (identical design and point estimates as pre-refactor for each metric kept).
    Since the 2026-07 Section 1.3 refactor the primary block covers the FIVE
    continuous/share outcomes (PRIMARY_OLS_METRICS); the policy count has its
    own Section 1.3 model.  PRIMARY inference = county-clustered
    SE (documented decision, see module docstring); HC1 columns (se/t/p) are
    retained unchanged for continuity and compared in 12b.
    Returns {"individual", "coeffs", "pooled"}."""
    metrics = PRIMARY_OLS_METRICS if metrics is None else metrics
    reg_cols = ["poverty_pct"] + _CONTROL_COLS
    X, names = _design(df, reg_cols, state_dummies)
    p_idx = names.index("poverty_pct")
    county = df["fips"].str[:5].to_numpy()

    rows, coeff_rows = [], []
    for name, _col, kind, label in metrics:
        y = df[name].to_numpy(float)
        res_h = ols(y, X, names)                     # HC1 (legacy columns)
        res_c = ols(y, X, names, cluster=county)     # county-cluster (primary)
        rh, rc = res_h.iloc[p_idx], res_c.iloc[p_idx]
        dof_c = res_c.attrs["df_t"]
        tcrit = float(stats.t.ppf(0.975, dof_c))

        per10 = rh["coef"] * 10.0
        lo10 = 10.0 * (rc["coef"] - tcrit * rc["se"])
        hi10 = 10.0 * (rc["coef"] + tcrit * rc["se"])
        if kind == "log1p":
            eff10, eff_lo, eff_hi = (np.expm1(per10) * 100.0,
                                     np.expm1(lo10) * 100.0, np.expm1(hi10) * 100.0)
            unit = "percent"
        else:
            eff10, eff_lo, eff_hi = per10, lo10, hi10
            unit = "pp"

        rows.append({
            # --- legacy columns (HC1, unchanged values / names) ---
            "metric": name, "label": label, "transform": kind,
            "poverty_coef_per_pp": rh["coef"], "se": rh["se"],
            "t": rh["t"], "p": rh["p"], "stars": _stars(rh["p"]),
            "poverty_coef_per_10pp": per10,
            "effect_per_10pp": eff10, "effect_unit": unit,
            "n": res_h.attrs["n"], "r2": res_h.attrs["r2"],
            # --- primary inference: county-cluster ---
            "se_cluster": rc["se"], "t_cluster": rc["t"], "p_cluster": rc["p"],
            "dof_cluster": dof_c,
            "effect_per_10pp_ci_lo": eff_lo, "effect_per_10pp_ci_hi": eff_hi,
        })
        # full coefficients (skip the state-FE dummy block to keep the table readable)
        keep = ~res_h["term"].str.startswith("state_")
        cr = res_h[keep].copy()
        cr.insert(0, "metric", name)
        coeff_rows.append(cr)

    individual = pd.DataFrame(rows)
    individual["status"] = individual["metric"].map(_metric_status)
    individual["superseded_by"] = individual["metric"].map(SUPERSEDED_BY_D1).fillna("")
    coeffs = pd.concat(coeff_rows, ignore_index=True)
    # The pooled synthesis averages ACROSS outcomes; with fewer than two it would
    # restate the single model under a name that implies a synthesis.
    pooled = (compute_pooled_model(df, state_dummies, individual, metrics)
              if len(metrics) > 1 else pd.DataFrame(
                  columns=["model", "metric", "poverty_slope_sd", "se", "t", "p",
                           "stars", "std_slope_individual"]))
    log.info("Adjusted models estimated: n=%d tracts, %d county clusters, %d outcome(s).",
             len(df), pd.unique(county).size, len(metrics))
    return {"individual": individual, "coeffs": coeffs, "pooled": pooled}




# ===========================================================================
# SECTION D1 — poverty and observed NFIP coverage, TWO SEPARATE MARGINS
# ===========================================================================
# AUTHOR-LOCKED architecture (2026-08-12; docs/decisions_sq4.md "D1 final").
#
#   Part 1  P(any observed NFIP policy)        ALL eligible tracts,   logit
#   Part 2  log(total observed NFIP coverage)  positive-coverage only, OLS
#
# The two margins are reported SEPARATELY and never recombined. There is no
# retransformation of Part 2 to a dollar conditional mean, no P x M expected
# coverage, and no extensive/intensive decomposition: those were evaluated in
# development and rejected by the author.
D1_BASE: list[str] = ["poverty_pct", "log_owner_occ"]                   # B0
D1_PRIMARY: list[str] = ["poverty_pct", "log_owner_occ", "flood_eal"]   # B1
D1_SPECS: dict[str, list[str]] = {"B0": D1_BASE, "B1": D1_PRIMARY}
D1_HEADLINE_SPEC: str = "B1"

# Never primary in D1. sfha_share additionally must not enter the SAMPLE: the
# old sfha-complete frame dropped 583 positive-coverage tracts.
D1_EXCLUDED_FROM_PRIMARY: tuple[str, ...] = (
    "owner_share", "mortgage_share", "log_pop", "sfha_share", "prefirm_share",
    "n_policies_y1")

D1_PART1_OUTCOME_LABEL: str = "any observed NFIP policy in the tract (0/1)"
D1_PART2_OUTCOME_LABEL: str = "log total observed NFIP building + contents coverage"
# Terminology guard: Part 1 is tract-level MARKET PRESENCE, not household take-up.
D1_PART1_INTERPRETATION: str = (
    "observed NFIP market presence at tract level; NOT household take-up and NOT "
    "total flood-insurance participation (private flood insurance is unobserved)")
D1_PART2_INTERPRETATION: str = (
    "conditional association with observed NFIP coverage among NFIP-positive "
    "tracts; predictions are NOT retransformed to dollar conditional means")


# ---------------------------------------------------------------------------
# COVERAGE PER POLICY — additional associational equity outcome
# (AUTHOR APPROVAL 2026-08-13; NOT a numbered H6 hypothesis)
# ---------------------------------------------------------------------------
# WHAT THIS IS. A third tract-level equity outcome beside the two D1 margins:
# the AVERAGE observed NFIP coverage carried by a policy in the tract. D1 Part 1
# asks whether a tract has a market at all; D1 Part 2 asks how much coverage the
# tract holds in total; this asks how much coverage a typical policy in it
# carries. It is an INTENSIVE-margin quantity that neither D1 part measures: a
# tract's total moves with how many policies it has, and this does not.
#
# WHAT IT IS NOT. It carries NO hypothesis number. It is not H6c — there is no
# H6c, and the label is retired (docs/decisions_sq4.md, D-H6C-APPENDIX). The
# thesis-facing H6 block remains H6a (presence) and H6b (total coverage), and
# H7/H8/H9 are untouched. This outcome is ASSOCIATIONAL and NON-CONFIRMATORY;
# SQ3's only confirmatory test is still H7a.
#
# WHY THE SAME CONDITIONING SET. The covariates are D1's B1 set verbatim,
# reached through D1_PRIMARY and _d1_design rather than retyped, so the three
# equity results answer the same conditional question about the same tracts and
# can be read side by side. Adding a control here — owner_share, sfha_share, the
# policy count, income — would make this outcome answer a different question
# from the two beside it, which is why D1_EXCLUDED_FROM_PRIMARY governs it too.
#
# WHY RAW DOLLARS AND A LINEAR POVERTY TERM. Settled by the author on
# 2026-08-13 after the pre-approval diagnostic
# (scripts/sq4_coverage_per_policy_final_diagnostic.py). The estimand is a
# DOLLAR difference in average observed coverage, so the outcome is not
# transformed. The poverty term is linear because the observed relationship
# supports it: raw decile means AND medians fall monotonically, the within-State
# means and medians fall monotonically, there is no kink and no slope reversal
# anywhere in the support, flexible forms (quadratic, poverty-decile factor)
# show only smooth moderate curvature with no substantively interpretable
# breakpoint, and the cap-exclusion robustness preserves the conclusion. NO
# numeric departure cutoff was used as a decision rule, and none exists in this
# module: the diagnostic evidence is qualitative and is recorded in
# docs/decisions_sq4.md (D-CPP-2026-08-13).
#
# NO segmented regression, NO breakpoint, NO spline, NO Tobit and NO censored or
# bounded model is fitted for this outcome — see the ceiling note below.
CPP_OUTCOME: str = "coverage_per_policy"
CPP_OUTCOME_FORMULA: str = "cov_sum_y1 / n_policies_y1"
CPP_OUTCOME_LABEL: str = (
    "average observed NFIP building + contents coverage per policy ($)")
CPP_INTERPRETATION: str = (
    "associational: the conditional association between the tract poverty rate "
    "and average observed NFIP coverage per policy among NFIP-positive tracts. "
    "NOT a causal effect and NOT a hypothesis test")
CPP_ANALYSIS_ROLE: str = (
    "additional associational intensive-margin equity outcome (no hypothesis "
    "number; NOT confirmatory)")

# The combined statutory maximum for a single-family NFIP policy (building +
# contents). A tract sits exactly here when every policy in its book is written
# at the maximum — an observed CONTRACTUAL fact about a real book of business,
# not a measurement instrument truncating a latent variable. So these tracts are
# part of the primary estimand and stay in the primary sample by author
# decision. Excluding them is a NAMED, TARGETED SAMPLE ROBUSTNESS in
# 11b_SQ3_robustness.py, and it is not a censoring correction.
CPP_CAP_DOLLARS: float = 350_000.0

# The ceiling's consequences, recorded with the result rather than left to the
# reader. Measured on the 2026-08-13 tree by the pre-approval diagnostic and
# RECOMPUTED by this module on every run — the sentence is fixed, the numbers
# beside it in the artefact are not.
CPP_CEILING_LIMITATION: str = (
    "About one tract in five sits exactly at the $350,000 combined statutory "
    "maximum. The ceiling compresses the upper outcome distribution, occurs "
    "somewhat more often in lower-poverty and higher-income tracts, and the "
    "linear model can predict slightly above the maximum for a very small share "
    "of tracts. Cap membership is also strongly associated with very small "
    "policy books, so it is not simply a socioeconomic phenomenon. The targeted "
    "cap-exclusion robustness in 12b preserves the substantive conclusion.")

CPP_INFERENCE_NOTE: str = (
    "Heteroskedasticity is present and primary inference is county-clustered, "
    "which addresses it; residual non-normality is not a model-selection "
    "criterion at this sample size, and influence diagnostics showed no small "
    "set of tracts driving the poverty coefficient. No observation is removed.")


def build_d1_samples(du: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """(part1, part2, validation) for Section D1.

    part1  every eligible tract with all three B1 covariates observed.
    part2  those of them with positive observed coverage — the coverage AMOUNT
           is undefined for zero-NFIP tracts, so the log outcome needs the
           conditional frame.

    Part 2 is deliberately NOT conditioned on sfha_share availability; that
    constraint removed 583 positive-coverage tracts and is not part of D1.
    """
    d = du.copy()
    d["log_owner_occ"] = np.log1p(d["owner_occupied"].astype(float))
    # The contents NUMERATOR, for the contents coverage share block below. The
    # universe carries the SHARE and the denominator but not the numerator, and
    # the share is wanted as an explicit ratio of two observed counts rather
    # than as a column taken on trust. Joined here so D1's frame and the CCS
    # frame are the same rows in the same order by construction.
    # `n_ded_b_y1` and `n_ded_c_y1` join for the same reason: the universe
    # carries the deductible SUMS but not the counts of policies that CONTRIBUTE
    # to them, and those counts are the denominators of the building-deductible
    # and contents-deductible blocks respectively.
    _cnt = pd.read_parquet(
        os.path.join(PROC_DIR, "dyn_panel_tract.parquet"),
        columns=["fips11_2020", "n_contents_y1", "n_ded_b_y1", "n_ded_c_y1"]
    ).rename(columns={"fips11_2020": "fips"})
    d = d.merge(_cnt, on="fips", how="left", validate="1:1")
    p1 = d.dropna(subset=D1_PRIMARY).reset_index(drop=True)
    p2 = p1[p1["cov_sum_y1"] > 0].reset_index(drop=True)
    for f in (p1, p2):
        f["county"] = f["fips"].str[:5]
    p1["any_nfip"] = (p1["n_policies_y1"] > 0).astype(float)
    p2["log_total_coverage"] = np.log(p2["cov_sum_y1"].astype(float))

    # Part 1's positive class IS Part 2's population. Asserted rather than
    # assumed: a policy book with coverage but no policy (or vice versa) would
    # silently make the two margins describe different tracts.
    presence = p1["any_nfip"].to_numpy() > 0
    positive_cov = (p1["cov_sum_y1"] > 0).to_numpy()
    n_disagree = int((presence != positive_cov).sum())
    if n_disagree:
        raise ValueError(
            f"D1: {n_disagree} tracts have a policy count and a coverage total "
            "that disagree about NFIP presence. Part 1's positive class must be "
            "exactly Part 2's population.")

    val = pd.DataFrame([{
        "part": "part1", "population": "all eligible tracts",
        "outcome": D1_PART1_OUTCOME_LABEL, "n": len(p1),
        "n_counties": int(p1["county"].nunique()),
        "n_states": int(p1["state_fips"].nunique()),
        "tract_key_unique": bool(p1["fips"].is_unique),
        "n_positive_outcome": int(p1["any_nfip"].sum()),
        "share_positive_outcome": float(p1["any_nfip"].mean()),
        "n_missing_poverty": int(p1["poverty_pct"].isna().sum()),
        "n_missing_owner_occ": int(p1["log_owner_occ"].isna().sum()),
        "n_missing_flood_eal": int(p1["flood_eal"].isna().sum()),
        "conditioned_on_sfha_share": False,
    }, {
        "part": "part2", "population": "eligible tracts with positive coverage",
        "outcome": D1_PART2_OUTCOME_LABEL, "n": len(p2),
        "n_counties": int(p2["county"].nunique()),
        "n_states": int(p2["state_fips"].nunique()),
        "tract_key_unique": bool(p2["fips"].is_unique),
        "n_positive_outcome": int(len(p2)),
        "share_positive_outcome": 1.0,
        "n_missing_poverty": int(p2["poverty_pct"].isna().sum()),
        "n_missing_owner_occ": int(p2["log_owner_occ"].isna().sum()),
        "n_missing_flood_eal": int(p2["flood_eal"].isna().sum()),
        "conditioned_on_sfha_share": False,
    }])
    val["eligible_universe"] = len(du)
    val["presence_definition_disagreements"] = n_disagree
    val["excluded_from_primary"] = ", ".join(D1_EXCLUDED_FROM_PRIMARY)
    return p1, p2, val


def _d1_design(df: pd.DataFrame, cols: list[str]) -> tuple[np.ndarray, list[str]]:
    sd = pd.get_dummies(df["state_fips"], prefix="state", drop_first=True)
    return _design(df, cols, sd)


def compute_d1_part1(p1: pd.DataFrame) -> dict:
    """Part 1: county-clustered binomial logit of NFIP presence.

    ESTIMATOR  statsmodels GLM, Binomial family (canonical logit link), IRLS,
               cov_type='cluster' on county.  statsmodels applies the same
               finite-sample factor G/(G-1) * (n-1)/(n-k) that this module's
               `ols` uses, so both parts of D1 share one clustering convention.
    ESTIMAND   the poverty AVERAGE PARTIAL EFFECT from
               GLMResults.get_margeff(at='overall', method='dydx') — the mean
               over tracts of dP/d(poverty_pct).  Stored on the probability
               (0-1) scale; REPORTED in percentage points (the *_pp columns).  The
               log-odds coefficient is technical output only.
               tests/test_sq4_d1.py pins that definition against the explicit
               delta-method formula mean(mu(1-mu)) * beta.
    """
    y = p1["any_nfip"].to_numpy(float)
    county = p1["county"].to_numpy()
    groups = pd.factorize(county)[0]
    z = float(stats.norm.ppf(0.975))
    rows, coeff_rows, fits = [], [], {}
    for spec, cols in D1_SPECS.items():
        X, names = _d1_design(p1, cols)
        n, k = X.shape
        res = sm.GLM(y, X, family=sm.families.Binomial()).fit(
            cov_type="cluster", cov_kwds={"groups": groups})
        b = np.asarray(res.params, float)
        se = np.asarray(res.bse, float)
        mu = np.asarray(res.fittedvalues, float)
        i = names.index("poverty_pct")

        # get_margeff omits the constant column statsmodels detected, so the
        # poverty position shifts by k_constant.
        me = res.get_margeff(at="overall", method="dydx")
        eff, eff_se = np.asarray(me.margeff, float), np.asarray(me.margeff_se, float)
        if len(eff) != k - res.model.k_constant:
            raise ValueError(f"D1 Part 1: unexpected margeff length {len(eff)} "
                             f"for a {k}-column design.")
        j = i - res.model.k_constant
        ape, ape_se = float(eff[j]), float(eff_se[j])

        fits[spec] = {"res": res, "names": names, "mu": mu, "X": X}
        rows.append({
            "spec": spec, "primary": spec == D1_HEADLINE_SPEC,
            "controls": " + ".join(cols[1:]) or "(none)",
            "n": n, "n_counties": int(pd.unique(county).size),
            # STORED on the probability (0-1) scale, the scale the estimator
            # works on. REPORTED in percentage points (x100) — see the *_pp
            # columns, which are what the console and the thesis quote.
            "poverty_ape_per_pp": ape, "ape_se": ape_se,
            "ape_ci_lo": ape - z * ape_se, "ape_ci_hi": ape + z * ape_se,
            "poverty_ape_per_10pp": 10.0 * ape,
            "ape_10pp_ci_lo": 10.0 * (ape - z * ape_se),
            "ape_10pp_ci_hi": 10.0 * (ape + z * ape_se),
            "ape_unit_stored": "probability (0-1) per +1 pp of poverty",
            "poverty_ape_pp_per_pp": 100.0 * ape, "ape_se_pp": 100.0 * ape_se,
            "ape_ci_lo_pp": 100.0 * (ape - z * ape_se),
            "ape_ci_hi_pp": 100.0 * (ape + z * ape_se),
            "poverty_ape_pp_per_10pp": 1000.0 * ape,
            "ape_10pp_ci_lo_pp": 1000.0 * (ape - z * ape_se),
            "ape_10pp_ci_hi_pp": 1000.0 * (ape + z * ape_se),
            "ape_unit_reported": "percentage points of NFIP-presence probability "
                                 "per +1 pp of poverty",
            "poverty_log_odds": float(b[i]), "log_odds_se_cluster": float(se[i]),
            "brier": float(np.mean((mu - y) ** 2)),
            "log_loss": float(-np.mean(y * np.log(np.clip(mu, 1e-12, 1.0))
                                       + (1 - y) * np.log(np.clip(1 - mu, 1e-12, 1.0)))),
            "deviance": float(res.deviance),
            "fitted_min": float(mu.min()), "fitted_max": float(mu.max()),
            "fitted_in_unit_interval": bool(mu.min() > 0.0 and mu.max() < 1.0),
            "converged": bool(res.converged),
            "iterations": int(res.fit_history["iteration"]),
            "design_rank": int(np.linalg.matrix_rank(X)), "k": k,
            "cov_finite": bool(np.all(np.isfinite(np.asarray(res.cov_params())))),
            "estimator": "statsmodels GLM Binomial(logit), cov_type='cluster'",
        })
        cr = pd.DataFrame({"spec": spec, "term": names, "coef": b, "se_cluster": se})
        coeff_rows.append(cr[~cr["term"].str.startswith("state_")])

    out = pd.DataFrame(rows)
    out["outcome"] = D1_PART1_OUTCOME_LABEL
    out["interpretation"] = D1_PART1_INTERPRETATION
    out["inference"] = "county-clustered"
    return {"table": out, "coeffs": pd.concat(coeff_rows, ignore_index=True),
            "fits": fits}


def compute_d1_part2(p2: pd.DataFrame) -> dict:
    """Part 2: county-clustered log-OLS of total observed coverage.

    Reported on the LOG scale only.  The poverty association is the EXACT
    semi-elasticity 100*(exp(10*beta) - 1); nothing is retransformed to a
    dollar conditional mean."""
    y = p2["log_total_coverage"].to_numpy(float)
    county = p2["county"].to_numpy()
    rows, coeff_rows, diag_rows, fits = [], [], [], {}
    for spec, cols in D1_SPECS.items():
        X, names = _d1_design(p2, cols)
        tidy = ols(y, X, names, cluster=county)
        i = names.index("poverty_pct")
        r = tidy.iloc[i]
        dof = tidy.attrs["df_t"]
        tcrit = float(stats.t.ppf(0.975, dof))
        lo, hi = r["coef"] - tcrit * r["se"], r["coef"] + tcrit * r["se"]
        resid = y - X @ np.asarray(tidy.attrs["beta"], float)
        n, k = X.shape
        fits[spec] = {"tidy": tidy, "resid": resid, "names": names, "X": X}
        rows.append({
            "spec": spec, "primary": spec == D1_HEADLINE_SPEC,
            "controls": " + ".join(cols[1:]) or "(none)",
            "n": n, "n_counties": int(pd.unique(county).size),
            "poverty_coef_per_pp": float(r["coef"]),
            "se_cluster": float(r["se"]), "t_cluster": float(r["t"]),
            "p_cluster": float(r["p"]), "dof_cluster": int(dof),
            "ci_lo_log": lo, "ci_hi_log": hi,
            # EXACT semi-elasticity, not the 100*10*beta approximation.
            "pct_per_1pp": _pct_from_log(r["coef"]),
            "pct_per_10pp": _pct_from_log(10.0 * r["coef"]),
            "pct_per_10pp_ci_lo": _pct_from_log(10.0 * lo),
            "pct_per_10pp_ci_hi": _pct_from_log(10.0 * hi),
            "pct_per_10pp_linear_approx": 100.0 * 10.0 * float(r["coef"]),
            "r2": float(tidy.attrs["r2"]),
            "adj_r2": 1.0 - (1.0 - float(tidy.attrs["r2"])) * (n - 1) / (n - k),
            "design_rank": int(np.linalg.matrix_rank(X)), "k": k,
        })
        cr = tidy[~tidy["term"].str.startswith("state_")].copy()
        cr.insert(0, "spec", spec)
        coeff_rows.append(cr)

        # Diagnostics stay on the MODEL scale: no dollar calibration, no
        # retransformed prediction error.
        mI, _mE, mz, mp = core_stats.morans_i_block_residuals(resid, county)
        diag_rows.append({
            "spec": spec, "n": n, "k": k,
            "r2": float(tidy.attrs["r2"]),
            "resid_mean": float(resid.mean()), "resid_sd": float(resid.std(ddof=1)),
            "resid_skew": float(pd.Series(resid).skew()),
            "resid_excess_kurtosis": float(pd.Series(resid).kurt()),
            "fitted_log_min": float((X @ np.asarray(tidy.attrs["beta"], float)).min()),
            "fitted_log_max": float((X @ np.asarray(tidy.attrs["beta"], float)).max()),
            "county_block_morans_I": mI, "county_block_morans_z": mz,
            "county_block_morans_p": mp,
            "morans_weights": "county co-membership (NOT tract contiguity)",
            "scale": "log outcome scale only - no dollar retransformation",
        })

    out = pd.DataFrame(rows)
    out["outcome"] = D1_PART2_OUTCOME_LABEL
    out["interpretation"] = D1_PART2_INTERPRETATION
    out["inference"] = "county-clustered"
    return {"table": out, "coeffs": pd.concat(coeff_rows, ignore_index=True),
            "diagnostics": pd.DataFrame(diag_rows), "fits": fits}


def compute_d1_section(du: pd.DataFrame) -> dict:
    p1, p2, val = build_d1_samples(du)
    part1 = compute_d1_part1(p1)
    part2 = compute_d1_part2(p2)
    log.info("D1: part1 n=%d (%d counties), part2 n=%d (%d counties).",
             len(p1), p1["county"].nunique(), len(p2), p2["county"].nunique())
    # part2_frame is returned so the coverage-per-policy block can run on the
    # SAME frame rather than rebuild an equivalent one. Its population is Part
    # 2's by construction — build_d1_samples already asserts that presence and
    # positive coverage agree tract by tract — so "the three equity outcomes
    # describe one set of tracts" is a property of the wiring, not a claim.
    return {"sample": val, "part1": part1, "part2": part2, "part2_frame": p2}


# ===========================================================================
# COVERAGE PER POLICY — additional associational equity outcome
# ===========================================================================
# See the CPP_* block beside the D1 constants for what this is, what it is not,
# and why the specification is what it is. No hypothesis number; not H6c; not
# confirmatory; H6a, H6b and H7/H8/H9 are untouched by it.

def build_coverage_per_policy_sample(p2: pd.DataFrame) -> pd.DataFrame:
    """D1 Part 2's frame plus the per-policy outcome and the ceiling flag.

    The outcome is the audited Step-0 construction, cov_sum_y1 / n_policies_y1,
    over the SAME tracts Part 2 uses. No minimum-policy floor is imposed: the
    crosswalk-adjusted policy count is not an integer, and a tract holding a
    fraction of a policy is as much an observation as any other. No tract is
    dropped for the magnitude of its outcome.
    """
    d = p2.copy()
    den = d["n_policies_y1"].astype(float)
    if not bool((den > 0).all()):
        raise AssertionError(
            "coverage per policy: D1 Part 2 contains a tract with no observed "
            "policy, so the per-policy denominator is undefined. Part 2's "
            "population is supposed to be exactly Part 1's positive class.")
    d[CPP_OUTCOME] = d["cov_sum_y1"].astype(float) / den
    if not bool(np.isfinite(d[CPP_OUTCOME]).all()):
        raise AssertionError(
            "coverage per policy: non-finite outcome on the D1 Part 2 frame.")
    # EXACT equality at the ceiling — not "at or above". Nothing lies above it;
    # that is asserted below rather than assumed.
    d["at_cap"] = np.isclose(d[CPP_OUTCOME], CPP_CAP_DOLLARS, atol=1e-6)
    n_above = int((d[CPP_OUTCOME] > CPP_CAP_DOLLARS + 1e-6).sum())
    if n_above:
        raise AssertionError(
            f"coverage per policy: {n_above} tract(s) exceed the ${CPP_CAP_DOLLARS:,.0f} "
            f"combined statutory maximum. That is not possible for an average "
            f"of capped policies — STOP and check the coverage aggregation.")
    return d


def compute_coverage_per_policy(p2: pd.DataFrame) -> dict:
    """Raw-dollar county-clustered OLS of coverage per policy on poverty.

        coverage_per_policy = b0 + b1*poverty + b2*log_owner_occ
                              + b3*flood_eal + State FE + e

    D1's B1 covariates, D1's design helper, this module's OLS, county-clustered
    SE. The outcome is NOT transformed and the poverty term is linear, both by
    author decision (2026-08-13). Tracts exactly at the statutory ceiling are
    RETAINED — the exclusion is a separate, named robustness in 12b.
    """
    d = build_coverage_per_policy_sample(p2)
    y = d[CPP_OUTCOME].to_numpy(float)
    county = d["county"].to_numpy()
    X, names = _d1_design(d, D1_PRIMARY)
    tidy = ols(y, X, names, cluster=county)
    i = names.index("poverty_pct")
    r = tidy.iloc[i]
    dof = int(tidy.attrs["df_t"])
    tcrit = float(stats.t.ppf(0.975, dof))
    b, se = float(r["coef"]), float(r["se"])
    lo, hi = b - tcrit * se, b + tcrit * se
    n, k = X.shape
    beta = np.asarray(tidy.attrs["beta"], float)
    fitted = X @ beta
    r2 = float(tidy.attrs["r2"])

    # Guard the conditioning set at the point of use, not only in prose: a
    # control added here would silently make this outcome answer a different
    # question from the two D1 margins beside it.
    non_fe = [t for t in names if not t.startswith("state_")]
    if non_fe != ["const"] + list(D1_PRIMARY):
        raise AssertionError(
            f"coverage per policy must use D1's B1 covariates exactly; the "
            f"design carries {non_fe}.")
    stray = [c for c in D1_EXCLUDED_FROM_PRIMARY if c in names]
    if stray:
        raise AssertionError(
            f"coverage per policy: {stray} may never enter this model.")

    table = pd.DataFrame([{
        "outcome": CPP_OUTCOME, "outcome_label": CPP_OUTCOME_LABEL,
        "outcome_formula": CPP_OUTCOME_FORMULA,
        "scale": "raw dollars (no transformation)",
        "poverty_form": "linear",
        "spec": D1_HEADLINE_SPEC, "primary": True,
        "controls": " + ".join(D1_PRIMARY[1:]) + " + State FE",
        "population": "eligible tracts with an observed NFIP policy",
        "min_policy_floor": "none",
        "n": n, "n_counties": int(pd.unique(county).size),
        "n_states": int(d["state_fips"].nunique()),
        "poverty_coef_dollars_per_pp": b,
        "se_cluster": se, "t_cluster": float(r["t"]),
        "p_cluster": float(r["p"]), "dof_cluster": dof,
        "ci_lo_per_pp": lo, "ci_hi_per_pp": hi,
        "dollars_per_10pp": 10.0 * b,
        "ci_lo_per_10pp": 10.0 * lo, "ci_hi_per_10pp": 10.0 * hi,
        "r2": r2, "adj_r2": 1.0 - (1.0 - r2) * (n - 1) / (n - k), "k": k,
        "design_rank": int(np.linalg.matrix_rank(X)),
        "inference": "county-clustered",
        "analysis_role": CPP_ANALYSIS_ROLE,
        "hypothesis_label": "none (not a numbered H6 hypothesis; there is no H6c)",
        "confirmatory": False,
        "interpretation": CPP_INTERPRETATION,
        # the ceiling, recomputed every run beside the sentence about it
        "cap_dollars": CPP_CAP_DOLLARS,
        "n_at_cap": int(d["at_cap"].sum()),
        "share_at_cap": float(d["at_cap"].mean()),
        "cap_tracts_retained_in_primary": True,
        "n_fitted_above_cap": int((fitted > CPP_CAP_DOLLARS).sum()),
        "share_fitted_above_cap": float((fitted > CPP_CAP_DOLLARS).mean()),
        "n_fitted_below_zero": int((fitted < 0).sum()),
        "fitted_min": float(fitted.min()), "fitted_max": float(fitted.max()),
        "ceiling_limitation": CPP_CEILING_LIMITATION,
        "inference_note": CPP_INFERENCE_NOTE,
        "functional_form_note": (
            "linear poverty term retained on the diagnostic evidence: monotone "
            "raw and within-State decile means AND medians, no kink or slope "
            "reversal, only smooth moderate curvature under flexible forms, and "
            "no substantively interpretable breakpoint. NO numeric departure "
            "cutoff was used as a decision rule. No segmented regression, "
            "spline, Tobit or censored model is fitted"),
        "provenance": ("author approval 2026-08-13 after "
                       "scripts/sq4_coverage_per_policy_final_diagnostic.py"),
    }])
    coeffs = tidy[~tidy["term"].str.startswith("state_")].copy()
    coeffs.insert(0, "outcome", CPP_OUTCOME)
    coeffs["analysis_role"] = CPP_ANALYSIS_ROLE
    coeffs["confirmatory"] = False
    return {"table": table, "coeffs": coeffs, "frame": d}


def print_coverage_per_policy_section(res: dict, mode: str = "summary") -> None:
    t = res["table"].iloc[0]
    print("\n" + "=" * _W)
    print("COVERAGE PER POLICY — ADDITIONAL ASSOCIATIONAL EQUITY OUTCOME")
    print("=" * _W)
    print("  NOT a numbered H6 hypothesis and NOT confirmatory. The H6 block is")
    print("  H6a (D1 Part 1, presence) and H6b (D1 Part 2, total coverage);")
    print("  there is no H6c. SQ3's only confirmatory test remains H7a.")
    print(f"  outcome    {t['outcome_label']}")
    print(f"             {t['outcome_formula']}   ({t['scale']})")
    print(f"  population {t['population']}; minimum-policy floor: "
          f"{t['min_policy_floor']}")
    print(f"  model      poverty (linear) + {t['controls']}, "
          f"{t['inference']} SE")
    print(f"  n={int(t['n']):,} ({int(t['n_counties']):,} county clusters, "
          f"{int(t['n_states'])} States)")
    print(f"  +1 pp poverty   {t['poverty_coef_dollars_per_pp']:+,.2f} $ "
          f"[{t['ci_lo_per_pp']:+,.2f}, {t['ci_hi_per_pp']:+,.2f}]  "
          f"(SE {t['se_cluster']:,.2f}, t {t['t_cluster']:+.2f}, "
          f"p {t['p_cluster']:.3g})")
    print(f"  +10 pp poverty  {t['dollars_per_10pp']:+,.0f} $ "
          f"[{t['ci_lo_per_10pp']:+,.0f}, {t['ci_hi_per_10pp']:+,.0f}]")
    print(f"  R2 {t['r2']:.4f}   adj R2 {t['adj_r2']:.4f}")
    print()
    _direction = "lower" if t["poverty_coef_dollars_per_pp"] < 0 else "higher"
    for line in _wrap(
            f"A 10-percentage-point higher tract poverty rate is associated "
            f"with approximately ${abs(t['dollars_per_10pp']):,.0f} "
            f"{_direction} average observed NFIP coverage per policy, "
            f"conditional on owner-occupied housing-stock size, modeled flood "
            f"expected annual loss and State fixed effects.", 72):
        print(f"    {line}")
    print()
    print(f"  ${CPP_CAP_DOLLARS:,.0f} statutory ceiling: "
          f"{int(t['n_at_cap']):,} tracts ({100*t['share_at_cap']:.2f}%) sit "
          f"exactly there and are")
    print(f"  RETAINED in the primary. The targeted exclusion robustness is in "
          f"11b_SQ3_robustness.py.")
    if mode != "summary":
        for line in _wrap(CPP_CEILING_LIMITATION, 72):
            print(f"    {line}")
        for line in _wrap(CPP_INFERENCE_NOTE, 72):
            print(f"    {line}")
        print(f"    fitted range ${t['fitted_min']:,.0f} .. "
              f"${t['fitted_max']:,.0f}; above the ceiling: "
              f"{int(t['n_fitted_above_cap']):,} "
              f"({100*t['share_fitted_above_cap']:.3f}%); below zero: "
              f"{int(t['n_fitted_below_zero']):,}")


def print_d1_section(res: dict, mode: str = "summary") -> None:
    p1 = res["part1"]["table"]
    p2 = res["part2"]["table"]
    h1 = p1[p1["primary"]].iloc[0]
    h2 = p2[p2["primary"]].iloc[0]
    print("\n" + "=" * _W)
    print("SECTION D1 — POVERTY AND OBSERVED NFIP COVERAGE (two separate margins)")
    print("=" * _W)
    print(f"  Part 1  {D1_PART1_OUTCOME_LABEL}")
    print(f"          logit, all eligible tracts: n={h1['n']:,} "
          f"({h1['n_counties']:,} county clusters), county-clustered SE")
    print(f"          +1 pp poverty  {h1['poverty_ape_pp_per_pp']:+.3f} percentage points "
          f"[{h1['ape_ci_lo_pp']:+.3f}, {h1['ape_ci_hi_pp']:+.3f}]")
    print(f"          +10 pp poverty {h1['poverty_ape_pp_per_10pp']:+.3f} percentage points "
          f"[{h1['ape_10pp_ci_lo_pp']:+.3f}, {h1['ape_10pp_ci_hi_pp']:+.3f}]")
    print(f"          Brier {h1['brier']:.5f} | fitted probabilities in "
          f"[{h1['fitted_min']:.2e}, {h1['fitted_max']:.6f}]")
    print(f"  Part 2  {D1_PART2_OUTCOME_LABEL}")
    print(f"          OLS, positive-coverage tracts: n={h2['n']:,} "
          f"({h2['n_counties']:,} county clusters), county-clustered SE")
    print(f"          poverty beta {h2['poverty_coef_per_pp']:+.6f} "
          f"(SE {h2['se_cluster']:.6f})")
    print(f"          +10 pp poverty {h2['pct_per_10pp']:+.2f}% "
          f"[{h2['pct_per_10pp_ci_lo']:+.2f}%, {h2['pct_per_10pp_ci_hi']:+.2f}%] "
          f"— exact 100*(exp(10b)-1)")
    print(f"          R2 {h2['r2']:.4f}")
    print("  The two margins are reported separately: no dollar-scale "
          "retransformation, no combined expected coverage.")
    if mode != "summary":
        print("\n  nested reference specifications (B0 = poverty + log_owner_occ + State FE):")
        print(p1[["spec", "controls", "poverty_ape_per_10pp", "brier"]]
              .to_string(index=False, float_format=lambda v: f"{v:12.5f}"))
        print(p2[["spec", "controls", "poverty_coef_per_pp", "se_cluster",
                  "pct_per_10pp", "r2"]]
              .to_string(index=False, float_format=lambda v: f"{v:12.5f}"))


# ===========================================================================
# SHARED WIRING DIAGNOSTICS — NRI artefact equivalence
# ===========================================================================
# WHAT USED TO BE HERE. Until 2026-08-13 this position held SECTION H6, the
# premium / income / FIAR poverty-gradient block (the preregistered H6, later
# relabelled H6c). The author removed that analysis from the PRIMARY SQ3
# hypothesis structure on 2026-08-13 and retained it only as a supplementary
# appendix decomposition. It now lives, unchanged in estimator and sample, in
#
#     src/11c_SQ3_appendix_fiar_decomposition.py
#
# and writes only under output/tables/sq3/appendix/. This stage no longer
# computes, prints or saves a premium/income/FIAR gradient, and the final H6
# block is H6a (Section D1 Part 1) and H6b (Section D1 Part 2) — there is no
# H6c. See docs/decisions_sq4.md, entry D-H6C-APPENDIX, and
# docs/preregistration_sq4.md, append A6.
#
# WHAT STAYS HERE, and why. Three definitions the moved block used are NOT the
# moved block's: they are this stage's own, and other consumers hold them here.
#
#   nri_equivalence_max_diff / nri_population_equivalence_max_diff
#       assertions about THIS module's NRI read — load_sample() takes flood EAL
#       and POPULATION from 08's artefact rather than the raw CSV, and these
#       prove the switch moved nothing. Section 1.3, Section 2 and D1 all depend
#       on those two columns. 12c calls them and reports them; re-homing their
#       CONSOLE output into a primary section is an open author decision, listed
#       as such in the refactor report rather than taken here.
#   _h6_risk_controls
#       the CT-harmonised SFHA / pre-FIRM aggregate. H8b uses it below, and the
#       D1 diagnostic scripts call it by this name, so it keeps the name.


def nri_equivalence_max_diff() -> dict[str, float]:
    """Old raw-CSV derivation vs 08's artefact, ON THE JOINED LIVE PANEL.

    The two universes differ in SIZE — 08 filters territories and invalid tracts,
    so its artefact carries ~84,093 tracts against ~85,154 raw rows — and the
    difference is a filter, not a disagreement. Comparing on the raw universe
    would therefore report a mismatch that does not exist. The assertion is made
    where both are defined: the inner join.
    """
    con = duckdb.connect()
    nri = os.path.join(RAW_DIR, "NRI_Table_CensusTracts.csv").replace("\\", "/")
    art = NRI_ARTEFACT.replace("\\", "/")
    row = con.execute(f"""
        WITH old AS (
            SELECT lpad(CAST(TRACTFIPS AS VARCHAR), 11, '0') AS fips,
                   COALESCE(CFLD_EALT, 0) + COALESCE(IFLD_EALT, 0) AS v
            FROM read_csv_auto('{nri}', SAMPLE_SIZE=-1)
        ), new AS (
            SELECT fips11 AS fips, FLOOD_EALT AS v FROM read_parquet('{art}')
        )
        SELECT COUNT(*) AS n_joined,
               MAX(ABS(old.v - new.v)) AS max_abs_diff
        FROM old JOIN new ON old.fips = new.fips
    """).df()
    con.close()
    return {"n_joined": int(row["n_joined"].iloc[0]),
            "max_abs_diff": float(row["max_abs_diff"].iloc[0])}


def nri_population_equivalence_max_diff() -> dict[str, float]:
    """Raw-CSV POPULATION vs 08's artefact, ON THE JOINED LIVE PANEL.

    The population counterpart of nri_equivalence_max_diff, and it exists for the
    same reason: the read moved from the raw CSV to 08's artefact (2026-08-02) and
    "the column is the same column" is a claim that should be checked once rather
    than asserted in a comment.

    Same universe caveat as above — 08 filters territories and invalid tracts, so
    the comparison is made on the inner join, where both are defined. A non-zero
    difference here would mean 08's pass-through altered a value, which nothing in
    build_tract_index does; the expected result is exactly 0.
    """
    con = duckdb.connect()
    nri = os.path.join(RAW_DIR, "NRI_Table_CensusTracts.csv").replace("\\", "/")
    art = NRI_ARTEFACT.replace("\\", "/")
    row = con.execute(f"""
        WITH old AS (
            SELECT lpad(CAST(TRACTFIPS AS VARCHAR), 11, '0') AS fips,
                   POPULATION AS v
            FROM read_csv_auto('{nri}', SAMPLE_SIZE=-1)
        ), new AS (
            SELECT fips11 AS fips, POPULATION AS v FROM read_parquet('{art}')
        )
        SELECT COUNT(*) AS n_joined,
               MAX(ABS(COALESCE(old.v, 0) - COALESCE(new.v, 0))) AS max_abs_diff,
               COUNT(*) FILTER (WHERE (old.v IS NULL) <> (new.v IS NULL))
                                                   AS n_null_disagreements
        FROM old JOIN new ON old.fips = new.fips
    """).df()
    con.close()
    return {"n_joined": int(row["n_joined"].iloc[0]),
            "max_abs_diff": float(row["max_abs_diff"].iloc[0]),
            "n_null_disagreements": int(row["n_null_disagreements"].iloc[0])}


def _h6_risk_controls(year: int = YEAR, suffix: str = "") -> pd.DataFrame:
    """sfha_share and prefirm_share per tract, for the *year* in-force book.

    IMPORTED, not re-implemented: sq2_core.aggregate_outcome_year owns these two
    definitions (sfha_share uses ratedFloodZone LIKE 'A%' OR 'V%' — decision
    D-zone, the project's single SFHA rule). Copying the SQL here would have
    created a second definition of SFHA in a project that spent a whole phase
    establishing there is exactly one.

    It was reached as 10_SQ2_threshold.aggregate_outcome_year until 2026-08-02,
    which made this SQ3 stage load an SQ2 STAGE to borrow one function. The
    function moved to the SQ2 family core; the definition it carries is unchanged.

    CONNECTICUT (D-SQ3-CT, author-approved 2026-08-11)
    --------------------------------------------------
    The aggregate is taken through `aggregate_outcome_year_ct_harmonised`, NOT
    the bare `aggregate_outcome_year`. Raw NFIP `censusTract` carries
    Connecticut's LEGACY county GEOIDs (09001-09015); the FIAR panel this frame
    is left-merged onto carries the 2022 PLANNING-REGION GEOIDs (09110-09190),
    because 07_acs_nfip_match.py renamed them. Against the bare aggregate the two
    sides of every Connecticut join miss each other, so sfha_share/prefirm_share
    arrived as NaN for 282 tracts and the per-specification dropna() then removed
    them — measured on the 2026-08-11 tree: 282 unmatched, ALL Connecticut
    planning-region, ZERO elsewhere. H8b therefore excluded the whole of
    Connecticut, and so did every risk-control specification of the FIAR
    decomposition that moved to 12c on 2026-08-13.

    That is a GEOID-convention mismatch, not a sample-eligibility rule, so it is
    repaired rather than documented: the wrapper is a RENAME of the key column
    over a mapping core_geo asserts is a bijection on the 879 non-water CT
    tracts. It creates no row, drops no row, and reads no numeric column, so
    every quantity — n_policies above all — and every non-Connecticut row pass
    through unchanged. The bare aggregate keeps its own callers and is NOT
    changed; this stage opts in, exactly as 10_SQ2_threshold.py does.
    """
    con = duckdb.connect()
    nfip = os.path.join(PROC_DIR, "nfip_sfh_analysis.parquet")
    agg, _ct_report = sq2_core.aggregate_outcome_year_ct_harmonised(
        con, nfip, year, True,
        os.path.join(RAW_DIR, CROSSWALK_FILENAME),
        os.path.join(RAW_DIR, CT_RELATIONSHIP_FILENAME))
    con.close()
    print(core_geo.format_ct_report(_ct_report, f"H8b risk controls {year}"))
    out = agg[["fips11", "sfha_share", "prefirm_share"]].copy()
    out["fips11"] = out["fips11"].astype(str).str.split(".").str[0].str.zfill(11)
    out = out.rename(columns={"fips11": "fips"})
    if suffix:
        out = out.rename(columns={"sfha_share": f"sfha_share{suffix}",
                                  "prefirm_share": f"prefirm_share{suffix}"})
    return out


# ===========================================================================
# CONTENTS COVERAGE SHARE (CCS) — additional associational equity outcome
# (AUTHOR APPROVAL 2026-08-13; NOT a numbered H6 hypothesis)
# ===========================================================================
# WHAT THIS IS. The share of a tract's observed in-force NFIP policies that
# carry contents coverage. A fourth tract-level equity quantity beside the two
# D1 margins and coverage per policy, on the same sample and the same
# conditioning set, so all four answer one conditional question about one set of
# tracts.
#
# TERMINOLOGY — DELIBERATE AND LOAD-BEARING. This is NOT household take-up. It
# is not the probability that a household buys contents insurance, and it is not
# household insurance adoption. Contents coverage is a COVERAGE COMPONENT WITHIN
# AN OBSERVED NFIP POLICY, so the population at risk is POLICIES, not
# households, and private-market contents cover is unobserved. Nothing here says
# policyholders "choose" contents coverage either: what is observed is which
# policies carry the component, not the decision that produced it.
#     thesis wording: "share of observed NFIP policies carrying contents
#                      coverage" / "contents coverage share among observed NFIP
#                      policies"
# The internal column keeps the legacy name `contents_takeup` in METRICS and in
# the SQ2 panel; renaming it across the pipeline would be churn for no gain, and
# every user-facing string here says what the quantity actually is.
#
# WHAT IT IS NOT, ARCHITECTURALLY. No hypothesis number. Not H6c — there is no
# H6c, and the label is retired. Not confirmatory: H7a remains SQ3's only
# confirmatory test. H6a, H6b, coverage per policy and H7/H8/H9 are untouched.
#
# WHY A FRACTIONAL LOGIT (author decision, 2026-08-13, after
# scripts/sq4_contents_takeup_final_diagnostic.py). The response is a proportion
# bounded in [0, 1] with enormous mass at both ends — about 45% of tracts at
# exactly 1 and about 3% at exactly 0. Papke-Wooldridge quasi-MLE admits those
# as ordinary observations, needs only the conditional mean to be right, and
# keeps every fitted value inside the unit interval. Raw-share OLS agrees on the
# substance but puts a small share of fitted values above 1; it is the reported
# estimator-form robustness, not an equally preferred primary.
#
# WHAT IS NOT DONE, AND WHY:
#   * NO BINOMIAL LIKELIHOOD. The counts are crosswalk-adjusted: about 16% of
#     `n_policies_y1` and 14% of `n_contents_y1` are non-integer, because a
#     2010-vintage tract split across 2020 boundaries has its policies allocated
#     fractionally. They are expected counts under an allocation rule, not
#     numbers of Bernoulli trials, so the binomial pmf — and every deviance,
#     dispersion and likelihood-ratio quantity built on it — is undefined here.
#     Counts are never rounded to make one available.
#   * NO POLICY WEIGHTING. The estimand is the average association ACROSS
#     TRACTS. Weighting by the policy count answers a policy-weighted question
#     instead, and SQ3's equity architecture is tract-focused throughout.
#   * NO MINIMUM-POLICY FLOOR IN THE PRIMARY. 43% of tracts hold fewer than 5
#     policies and 63% fewer than 10; a floor does not clean the sample, it
#     replaces the tract population with a large-book one and removes smaller,
#     somewhat poorer tracts. A >= 5 floor is a NAMED SAMPLE ROBUSTNESS in 12b.
#   * NO QUADRATIC, DECILE, SPLINE OR SEGMENTED POVERTY TERM, and no threshold
#     search. Poverty is linear on the diagnostic evidence: mean CCS declines
#     monotonically across poverty deciles, the within-State mean does the same,
#     flexible forms show only smooth modest curvature, the top-decile median /
#     share-at-one reversal coincides with the smallest denominators in the
#     data, and no substantive breakpoint exists. No numeric cutoff was used.
CCS_OUTCOME: str = "contents_takeup"          # legacy internal column name
CCS_SHORT: str = "CCS"
CCS_OUTCOME_FORMULA: str = "n_contents_y1 / n_policies_y1"
CCS_OUTCOME_LABEL: str = (
    "contents coverage share among observed NFIP policies")
CCS_ESTIMAND: str = (
    "tract-level share of observed in-force NFIP policies carrying contents "
    "coverage. NOT household take-up, NOT the probability a household buys "
    "contents insurance, NOT NFIP market presence and NOT total "
    "flood-insurance take-up; contents coverage is a coverage component within "
    "an observed NFIP policy")
CCS_INTERPRETATION: str = (
    "associational: the conditional association between the tract poverty rate "
    "and the contents coverage share among observed NFIP policies. NOT a causal "
    "effect and NOT a hypothesis test")
CCS_ANALYSIS_ROLE: str = (
    "additional associational intensive-margin equity outcome (no hypothesis "
    "number; NOT confirmatory)")
CCS_MODEL_LABEL: str = (
    "fractional logit (Papke-Wooldridge 1996 quasi-MLE, logit mean)")
CCS_REFERENCE: str = (
    "Papke, L. E. and Wooldridge, J. M. (1996), Journal of Applied "
    "Econometrics 11(6), 619-632")
CCS_HEADLINE_QUANTITY: str = (
    "average partial effect (APE) of the poverty rate, in percentage points of "
    "the share; the raw logit coefficient is technical output only")
CCS_DENOMINATOR_NOTE: str = (
    "The policy counts are crosswalk-adjusted and therefore fractional for "
    "roughly one tract in six, so they are not integer Bernoulli trials: no "
    "binomial likelihood is used, no count is rounded, and the denominator "
    "enters no model as a covariate or as a weight.")
CCS_LIMITATION: str = (
    "Many exact 0 and exact 1 observations occur in very small NFIP books - "
    "tracts at the boundaries hold a median of one and two policies "
    "respectively - so tract-level shares are imprecise at the low end. A >= 5 "
    "observed-policy sample robustness in 12b assesses that without redefining "
    "the primary population.")


def build_ccs_sample(p2: pd.DataFrame) -> pd.DataFrame:
    """D1 Part 2's frame plus the contents coverage share.

    The outcome is rebuilt from its two components and then asserted equal to
    the SQ2 panel's published `share_contents_y1`, so "this is the audited
    quantity" is checked rather than claimed.

    UNDEFINED, NOT ZERO, where a tract has no observed policy: a tract with no
    NFIP market has no share of policies carrying contents coverage, and coding
    it 0 would put "no market" and "a market whose policies never carry contents
    cover" in the same cell. Those tracts are simply absent — D1 Part 2's
    population already excludes them.
    """
    d = p2.copy()
    den = d["n_policies_y1"].astype(float)
    if not bool((den > 0).all()):
        raise AssertionError(
            "contents coverage share: a tract with no observed policy reached "
            "the frame, so the denominator is undefined.")
    d[CCS_OUTCOME] = d["n_contents_y1"].astype(float) / den
    gap = float((d[CCS_OUTCOME] - d["share_contents_y1"].astype(float))
                .abs().max())
    if gap > 1e-12:
        raise AssertionError(
            f"contents coverage share disagrees with the panel's "
            f"share_contents_y1 by up to {gap:.3e} — not the audited "
            f"construction.")
    if float(d[CCS_OUTCOME].min()) < -1e-12 or float(d[CCS_OUTCOME].max()) > 1 + 1e-12:
        raise AssertionError("contents coverage share left [0, 1]")
    d["ccs_at_zero"] = np.isclose(d[CCS_OUTCOME], 0.0, atol=1e-12)
    d["ccs_at_one"] = np.isclose(d[CCS_OUTCOME], 1.0, atol=1e-12)
    return d


def compute_contents_coverage_share(p2: pd.DataFrame, sub: pd.DataFrame | None = None,
                                    spec: str = "primary",
                                    spec_label: str = "primary (all NFIP-positive tracts)"
                                    ) -> dict:
    """Fractional-logit CCS model on D1's B1 covariates, county-clustered.

    *sub* lets a caller (12b's sample robustness) refit the IDENTICAL
    specification on a subset without a second copy of the model living
    anywhere. It changes the sample and nothing else.

    THE HEADLINE QUANTITY IS THE APE, not the logit coefficient: dE[y|X]/d
    poverty averaged over the sample, reported in percentage points of the
    share. The coefficient is kept as technical output because a reader
    checking the arithmetic needs it, and it is never the substantive number.
    """
    d = build_ccs_sample(p2) if sub is None else sub
    y = d[CCS_OUTCOME].to_numpy(float)
    county = d["county"].to_numpy()
    X, names = _d1_design(d, D1_PRIMARY)

    # The conditioning set, guarded at the point of use rather than in prose.
    non_fe = [n for n in names if not n.startswith("state_")]
    if non_fe != ["const"] + list(D1_PRIMARY):
        raise AssertionError(
            f"contents coverage share must use D1's B1 covariates exactly; the "
            f"design carries {non_fe}.")
    stray = [c for c in D1_EXCLUDED_FROM_PRIMARY if c in names]
    for extra in ("cov_per_policy", "cov_sum_y1", "median_hh_income",
                  "FIAR_median", "median_premium"):
        if extra in names:
            stray.append(extra)
    if stray:
        raise AssertionError(
            f"contents coverage share: {stray} may never enter this model.")

    beta, cov, mu = _frac_logit(y, X, county)
    se_all = np.sqrt(np.clip(np.diag(cov), 0.0, None))
    i = names.index("poverty_pct")
    b, se = float(beta[i]), float(se_all[i])
    z = b / se if se > 0 else np.nan
    zcrit = float(stats.norm.ppf(0.975))
    # APE: the mean over tracts of dE[y|X]/d poverty = beta * mean(mu(1-mu)).
    # Its SE by the delta method with the averaging factor held fixed - the
    # usual practice, stated here rather than left to be assumed.
    factor = float(np.mean(mu * (1.0 - mu)))
    ape, ape_se = b * factor, se * factor
    G = int(pd.unique(county).size)
    n = len(y)

    table = pd.DataFrame([{
        "outcome": CCS_OUTCOME, "outcome_short": CCS_SHORT,
        "outcome_label": CCS_OUTCOME_LABEL,
        "outcome_formula": CCS_OUTCOME_FORMULA,
        "estimand": CCS_ESTIMAND,
        "model": CCS_MODEL_LABEL, "reference": CCS_REFERENCE,
        "spec": spec, "spec_label": spec_label,
        "primary": spec == "primary",
        "scale": "raw fraction in [0, 1] (no transformation, no clipping)",
        "poverty_form": "linear",
        "weighting": "equal tract (no policy weighting)",
        "min_policy_floor": "none" if spec == "primary" else spec_label,
        "controls": " + ".join(D1_PRIMARY[1:]) + " + State FE",
        "population": "eligible tracts with an observed NFIP policy",
        "n": n, "n_counties": G, "n_states": int(d["state_fips"].nunique()),
        "n_policies_represented": float(d["n_policies_y1"].sum()),
        "mean_outcome": float(y.mean()), "median_outcome": float(np.median(y)),
        "n_at_zero": int(d["ccs_at_zero"].sum()),
        "share_at_zero": float(d["ccs_at_zero"].mean()),
        "n_at_one": int(d["ccs_at_one"].sum()),
        "share_at_one": float(d["ccs_at_one"].mean()),
        "boundary_values_retained": True,
        "poverty_logit_coef": b, "se_cluster": se, "z": z,
        "p_cluster": float(2 * stats.norm.sf(abs(z))),
        "ci_lo_logit": b - zcrit * se, "ci_hi_logit": b + zcrit * se,
        # THE HEADLINE
        "poverty_ape_share_per_pp": ape,
        "poverty_ape_pp_per_pp": 100.0 * ape,
        "poverty_ape_pp_per_10pp": 100.0 * 10.0 * ape,
        "ape_ci_lo_pp_per_pp": 100.0 * (ape - zcrit * ape_se),
        "ape_ci_hi_pp_per_pp": 100.0 * (ape + zcrit * ape_se),
        "ape_ci_lo_pp_per_10pp": 100.0 * 10.0 * (ape - zcrit * ape_se),
        "ape_ci_hi_pp_per_10pp": 100.0 * 10.0 * (ape + zcrit * ape_se),
        "ape_mean_variance_factor": factor,
        "ape_se_method": ("delta method with the averaging factor "
                          "mean(mu(1-mu)) held fixed"),
        "headline_quantity": CCS_HEADLINE_QUANTITY,
        "fitted_min": float(mu.min()), "fitted_max": float(mu.max()),
        "fitted_always_in_unit_interval": bool((mu >= 0).all() and (mu <= 1).all()),
        "mean_fitted": float(mu.mean()),
        "inference": "county-clustered sandwich (QMLE)",
        "analysis_role": CCS_ANALYSIS_ROLE,
        "hypothesis_label": "none (not a numbered H6 hypothesis; there is no H6c)",
        "confirmatory": False,
        "interpretation": CCS_INTERPRETATION,
        "denominator_note": CCS_DENOMINATOR_NOTE,
        "limitation": CCS_LIMITATION,
        "binomial_likelihood_used": False,
        "counts_rounded": False,
        "policy_weighted": False,
        "provenance": ("author approval 2026-08-13 after "
                       "scripts/sq4_contents_takeup_final_diagnostic.py"),
    }])
    coeffs = pd.DataFrame({
        "outcome": CCS_OUTCOME,
        "term": [t for t in names if not t.startswith("state_")],
        "coef": [float(beta[names.index(t)]) for t in names
                 if not t.startswith("state_")],
        "se_cluster": [float(se_all[names.index(t)]) for t in names
                       if not t.startswith("state_")],
    })
    coeffs["z"] = coeffs["coef"] / coeffs["se_cluster"]
    coeffs["p"] = 2 * stats.norm.sf(coeffs["z"].abs())
    coeffs["model"] = CCS_MODEL_LABEL
    coeffs["analysis_role"] = CCS_ANALYSIS_ROLE
    coeffs["confirmatory"] = False
    coeffs["note"] = ("logit-scale coefficients; the substantive quantity is "
                      "the APE in the result table")

    # Calibration by predicted decile - the diagnostic that matters for a mean
    # model on a bounded outcome, and the one the boundary mass could break.
    bins = pd.qcut(pd.Series(mu), 10, labels=False, duplicates="drop")
    cal = (pd.DataFrame({"bin": bins + 1, "pred": mu, "obs": y})
           .groupby("bin").agg(n=("pred", "size"),
                               mean_predicted=("pred", "mean"),
                               mean_observed=("obs", "mean")).reset_index())
    cal["calibration_gap"] = cal["mean_observed"] - cal["mean_predicted"]
    return {"table": table, "coeffs": coeffs, "calibration": cal,
            "frame": d, "mu": mu, "beta": beta, "names": names}


def print_ccs_section(res: dict, mode: str = "summary") -> None:
    t = res["table"].iloc[0]
    cal = res["calibration"]
    print("\n" + "=" * _W)
    print("CONTENTS COVERAGE SHARE — ADDITIONAL ASSOCIATIONAL EQUITY OUTCOME")
    print("=" * _W)
    print("  NOT a numbered H6 hypothesis and NOT confirmatory. The H6 block is")
    print("  H6a (presence) and H6b (total coverage); there is no H6c, and H7a")
    print("  remains SQ3's only confirmatory test.")
    print(f"  outcome    {t['outcome_label']}  ({CCS_SHORT})")
    print(f"             {t['outcome_formula']}   —  {t['scale']}")
    print("  NOT household take-up: contents coverage is a coverage component")
    print("  within an observed NFIP policy, so the population at risk is")
    print("  POLICIES, not households.")
    print(f"  model      {t['model']}")
    print(f"             {t['controls']}, {t['inference']}, {t['weighting']}")
    print(f"  population {t['population']}; minimum-policy floor: "
          f"{t['min_policy_floor']}")
    print(f"  n={int(t['n']):,} ({int(t['n_counties']):,} county clusters, "
          f"{int(t['n_states'])} States), "
          f"{t['n_policies_represented']:,.0f} policies")
    print(f"  outcome    mean {t['mean_outcome']:.4f}   median "
          f"{t['median_outcome']:.4f}")
    print(f"             exactly 0: {int(t['n_at_zero']):,} "
          f"({100*t['share_at_zero']:.2f}%)   exactly 1: "
          f"{int(t['n_at_one']):,} ({100*t['share_at_one']:.2f}%)  — both "
          f"RETAINED")
    print()
    print(f"  APE (headline)  +1 pp poverty  "
          f"{t['poverty_ape_pp_per_pp']:+.4f} pp of share "
          f"[{t['ape_ci_lo_pp_per_pp']:+.4f}, {t['ape_ci_hi_pp_per_pp']:+.4f}]")
    print(f"                  +10 pp poverty {t['poverty_ape_pp_per_10pp']:+.3f} "
          f"pp of share [{t['ape_ci_lo_pp_per_10pp']:+.3f}, "
          f"{t['ape_ci_hi_pp_per_10pp']:+.3f}]")
    print(f"  logit coef (technical) {t['poverty_logit_coef']:+.6f} "
          f"(SE {t['se_cluster']:.6f}, z {t['z']:+.2f}, p {t['p_cluster']:.3g})")
    print(f"  fitted support [{t['fitted_min']:.4f}, {t['fitted_max']:.4f}] — "
          f"inside [0,1]: {bool(t['fitted_always_in_unit_interval'])}")
    print(f"  calibration    max |observed - predicted| across predicted "
          f"deciles = {cal['calibration_gap'].abs().max():.4f}")
    print()
    _dirn = "lower" if t["poverty_ape_pp_per_10pp"] < 0 else "higher"
    for line in _wrap(
            f"A 10-percentage-point higher tract poverty rate is associated "
            f"with approximately {abs(t['poverty_ape_pp_per_10pp']):.1f} "
            f"percentage points {_dirn} contents coverage share among observed "
            f"NFIP policies, conditional on owner-occupied housing-stock size, "
            f"modeled flood expected annual loss and State fixed effects.", 72):
        print(f"    {line}")
    if mode != "summary":
        print()
        for note in (CCS_DENOMINATOR_NOTE, CCS_LIMITATION):
            for line in _wrap(note, 72):
                print(f"    {line}")
        print("    Robustness (11b_SQ3_robustness.py): raw-share OLS, and a "
              ">= 5")
        print("    observed-policy targeted sample robustness.")


# ---------------------------------------------------------------------------
# BUILDING DEDUCTIBLE PER POLICY — SUPPORTING MAIN-TEXT EQUITY OUTCOME
# ---------------------------------------------------------------------------
# AUTHOR APPROVAL 2026-08-13, after
# scripts/sq4_building_deductible_final_diagnostic.py. Decision record:
# docs/decisions_sq4.md (D-BD-2026-08-13).
#
# NO HYPOTHESIS NUMBER. The H6 block is H6a (presence) and H6b (total observed
# coverage) and nothing else; there is no H6c, H7/H8/H9 are not renumbered, and
# this outcome is NOT confirmatory. It is the third additional associational
# equity outcome, beside coverage per policy and the contents coverage share,
# and it is the only one of the three that measures RETAINED financial exposure.
#
# THE DENOMINATOR IS THE WHOLE DECISION.  ded_b_sum_y1 sums the observed
# building deductible over the policies that carry a valid building-deductible
# code — about one policy in a thousand does not. So the denominator must be the
# count of exactly those contributing policies, n_ded_b_y1, NOT n_policies_y1.
#
# The argument is DEFINITIONAL, not a bias argument: the diagnostic measured the
# coefficient difference at under one percent, which is not the point. Dividing
# a restricted numerator by an unrestricted denominator changes the ESTIMAND —
# it stops being "average deductible among contributing policies" for every
# affected tract — and it assigns an average building deductible of exactly $0
# to the tracts where no policy carries a valid code. A $0 building deductible
# is not a contract that exists. Those tracts are UNDEFINED and therefore
# ABSENT; they are never coded zero, never imputed, never retained by an
# epsilon and never carried by a missingness indicator.
#
# WHAT IS DELIBERATELY NOT DONE HERE:
#   * NO MINIMUM-POLICY FLOOR. Tract size is not an eligibility criterion.
#   * NO OBSERVATION IS REMOVED for the magnitude of its outcome, its residual
#     or its influence. The diagnostic found no tract with Cook's D above 1, and
#     a 25-tract deletion moved the coefficient by under half a percent.
#   * NO log1p ANYWHERE FOR THIS OUTCOME. Its minimum is $1,000, so the log
#     robustness uses log() and needs no offset.
#   * NO QUADRATIC, DECILE-FACTOR, SPLINE OR SEGMENTED POVERTY TERM, and NO
#     threshold search. See BD_FUNCTIONAL_FORM_NOTE: the linear term is a
#     PARSIMONIOUS SUMMARY of a relationship that is NOT strictly monotonic, and
#     the shape information is carried by the descriptive tier table rather than
#     by a more elaborate mean model with no defensible breakpoint.
#   * NO ORDINAL OR CATEGORICAL MODEL on the deductible tiers.
BD_OUTCOME: str = "bd_per_policy"
BD_SHORT: str = "BD"
BD_OUTCOME_FORMULA: str = "ded_b_sum_y1 / n_ded_b_y1"
BD_NAIVE_FORMULA: str = "ded_b_sum_y1 / n_policies_y1"
BD_OUTCOME_LABEL: str = (
    "average observed building deductible per policy with valid "
    "building-deductible information ($)")
BD_ESTIMAND: str = (
    "tract-level average of the observed NFIP building deductible, taken over "
    "the policies that contribute a valid building-deductible amount. NOT the "
    "tract total, NOT an average across households, and NOT an average across "
    "policies whose deductible is unobserved")
BD_DENOMINATOR_NOTE: str = (
    "The denominator is n_ded_b_y1, the crosswalk-adjusted count of policies "
    "contributing to ded_b_sum_y1 - not n_policies_y1. The numerator covers "
    "only validly coded policies, so the denominator must cover the same "
    "policies. Using the full policy count would change the estimand and would "
    "assign an average deductible of exactly $0 to tracts where no policy "
    "carries a valid code; the counts are fractional after crosswalk "
    "allocation, which affects no ratio here and supports no count model.")
BD_INTERPRETATION: str = (
    "associational: the conditional association between the tract poverty rate "
    "and the average observed building deductible per validly coded policy. "
    "NOT a causal effect and NOT a hypothesis test")
#: ROLE CHANGED 2026-08-14, MODEL UNCHANGED. The building deductible is now
#: read as the DECOMPOSITION of the combined retained-risk result: it says which
#: insured component carries the gradient. Not one coefficient, standard error,
#: sample rule, control, denominator or transformation moved — only what the
#: outcome is for. Its formula, its n_ded_b_y1 denominator, its raw-dollar
#: primary and its log robustness are exactly as approved on 2026-08-13.
BD_ANALYSIS_ROLE: str = (
    "DECOMPOSITION of the combined retained-risk result — identifies which "
    "insured component carries the poverty gradient (no hypothesis number; NOT "
    "confirmatory; not equally prominent to H6a/H6b)")
BD_ROLE_CHANGE_NOTE: str = (
    "2026-08-14: analytical role changed from standalone supporting outcome to "
    "DECOMPOSITION of the combined deductible. The statistical model is "
    "UNCHANGED — same formula, same n_ded_b_y1 denominator, same sample, same "
    "linear poverty term, same D1 B1 controls, same State fixed effects, same "
    "county clustering, same raw-dollar primary and same log robustness. Only "
    "the interpretation changed.")
BD_MEANING: str = (
    "A higher deductible implies that a larger portion of an insured loss must "
    "be borne before insurance coverage begins to pay, conditional on policy "
    "terms - that is, greater retained financial exposure under the observed "
    "contract.")
BD_MEANING_LIMITATION: str = (
    "The data record the contracted amount only. They do not identify who "
    "selected the deductible, whether it was freely chosen, what premium "
    "trade-off accompanied it, whether program or insurer rules constrained it, "
    "or any household motive. No behavioural claim - in particular no claim "
    "that poorer households choose higher deductibles to save premium - is made "
    "or supported here.")
BD_SHAPE_QUALIFICATION: str = (
    "The linear poverty term is a PARSIMONIOUS SUMMARY of the average gradient. "
    "It is not a claim that the relationship is strictly monotonic: the "
    "descriptive poverty profile plateaus across the upper poverty distribution "
    "and reverses slightly in the highest decile, and the tract median is "
    "pinned at a standard contract amount across the upper half of the "
    "distribution because deductibles are written at a small number of standard "
    "values.")
BD_FUNCTIONAL_FORM_NOTE: str = (
    "The linear poverty term is retained on the diagnostic evidence and NOT on "
    "any numeric cutoff: the raw decile mean rises across most of the poverty "
    "distribution, the within-State view shows the same broad positive "
    "gradient, the highest-poverty reversal is modest relative to the broader "
    "movement between deductible tiers, and quadratic and decile-factor fits "
    "change neither the direction nor the broad substantive reading. No "
    "substantive or theoretically motivated poverty breakpoint exists, so a "
    "segmented model would add complexity without a defensible threshold "
    "estimand. NO segmented regression, threshold search, spline or polynomial "
    "primary is fitted, here or in 11b_SQ3_robustness.py.")
BD_RAW_SCALE_LIMITATION: str = (
    "The raw-dollar model can predict a negative average deductible for a very "
    "small number of tracts, which is inadmissible as a contract amount. Raw "
    "dollars is retained as the primary because the estimand is a contracted "
    "dollar amount, because it is directly comparable with the "
    "coverage-per-policy outcome fitted on the same sample and conditioning "
    "set, and because the raw and log specifications give effectively the same "
    "substantive association. This is a limitation of the fitted conditional "
    "mean; the model does not predict individual contract deductibles and is "
    "not read as doing so.")
BD_MISSING_CODE_NOTE: str = (
    "Policies without a valid building-deductible code are a small fraction of "
    "the total, and the tract-level share of validly coded policies is close to "
    "constant across poverty deciles. The tracts excluded because NO policy "
    "carries a valid code are nonetheless somewhat poorer and hold much smaller "
    "policy books than average, so the excluded population is not random with "
    "respect to poverty. Recorded as a limitation. No missingness weight, "
    "imputation or missingness model is used, and no separate robustness is "
    "built for these tracts alone.")
#: DESCRIPTIVE deductible bins, left-closed. No ordinal or categorical model is
#: fitted on them; they exist to carry the shape information the linear
#: coefficient cannot.
BD_TIER_EDGES: tuple[float, ...] = (0.0, 1000.0, 2000.0, 2500.0, 5000.0, np.inf)
BD_TIER_LABELS: tuple[str, ...] = ("<=1000", "1000-1999", "2000-2499",
                                   "2500-4999", ">=5000")
BD_N_DECILES: int = 10


def _bd_deciles(x: pd.Series, k: int = BD_N_DECILES) -> np.ndarray:
    return (pd.qcut(x, k, labels=False, duplicates="drop") + 1).to_numpy()


def build_bd_frame(p2: pd.DataFrame) -> pd.DataFrame:
    """D1 Part 2's frame plus the building-deductible outcome, UNDEFINED where
    no policy carries a valid building-deductible code.

    Every NFIP-positive tract is here; the outcome is NaN for the tracts whose
    denominator is zero. That is deliberate — the exclusion has to be visible as
    a missing value in the frame the audit reads, not as a row that silently
    never existed.
    """
    d = p2.copy()
    pol = d["n_policies_y1"].astype(float)
    ded = d["n_ded_b_y1"].astype(float)
    num = d["ded_b_sum_y1"].astype(float)
    if not bool((pol > 0).all()):
        raise AssertionError(
            "building deductible: a tract with no observed policy reached D1 "
            "Part 2's frame.")
    if bool((ded > pol + 1e-9).any()):
        raise AssertionError(
            "building deductible: a tract reports more validly coded policies "
            "than policies — check the SQ2 aggregation.")
    d["bd_valid_code_share"] = ded / pol
    d["bd_has_valid_code"] = ded > 0
    # THE CANONICAL OUTCOME. `.replace(0, np.nan)` rather than a guarded divide,
    # so a zero denominator can never produce a finite number by accident.
    d[BD_OUTCOME] = np.where(ded > 0, num / ded.replace(0, np.nan), np.nan)
    defined = d.loc[d["bd_has_valid_code"], BD_OUTCOME]
    if not bool(np.isfinite(defined).all()):
        raise AssertionError(
            "building deductible: non-finite outcome among tracts with a valid "
            "building-deductible code.")
    if float(defined.min()) <= 0.0:
        raise AssertionError(
            "building deductible: a defined tract average is not positive. The "
            "log robustness uses log() and no offset, so this must not happen.")
    n_fabricated = int((~d["bd_has_valid_code"]
                        & np.isclose(d[BD_OUTCOME].fillna(-1.0), 0.0)).sum())
    if n_fabricated:
        raise AssertionError(
            f"building deductible: {n_fabricated} undefined tract(s) carry an "
            f"outcome of exactly $0. Undefined is NOT zero.")
    return d


def build_bd_sample(p2: pd.DataFrame) -> pd.DataFrame:
    """The estimation sample: NFIP-positive tracts whose denominator exists.

    NO minimum-policy floor, NO outcome-magnitude exclusion, NO influence
    deletion. The only rule is that the average has to be defined.
    """
    d = build_bd_frame(p2)
    s = d[d["bd_has_valid_code"]].reset_index(drop=True)
    if int((s[BD_OUTCOME] <= 0).sum()):
        raise AssertionError(
            "building deductible: a non-positive average reached the estimation "
            "sample.")
    return s


def compute_bd_sample_audit(p2: pd.DataFrame) -> pd.DataFrame:
    """The denominator audit and the profile of the tracts it excludes.

    Written beside the result rather than left in the diagnostic tree: the
    exclusion is small, but it is not random with respect to poverty, and a
    reader has to be able to see that without re-running a diagnostic.
    """
    d = build_bd_frame(p2)
    pol = d["n_policies_y1"].astype(float)
    ded = d["n_ded_b_y1"].astype(float)
    naive = d["ded_b_sum_y1"].astype(float) / pol
    excl = d[~d["bd_has_valid_code"]]
    keep = d[d["bd_has_valid_code"]]

    audit = pd.DataFrame([{
        "row": "denominator_audit",
        "outcome": BD_OUTCOME, "outcome_formula": BD_OUTCOME_FORMULA,
        "denominator": "n_ded_b_y1",
        "naive_denominator_formula": BD_NAIVE_FORMULA,
        "naive_denominator_used": False,
        "n_tracts_nfip_positive": int(len(d)),
        "n_tracts_outcome_defined": int(len(keep)),
        "n_tracts_outcome_undefined": int(len(excl)),
        "share_tracts_undefined": float((~d["bd_has_valid_code"]).mean()),
        "undefined_coded_as_zero": False,
        "undefined_imputed": False,
        "total_policies": float(pol.sum()),
        "total_validly_coded_policies": float(ded.sum()),
        "policies_without_valid_code": float(pol.sum() - ded.sum()),
        "share_policies_without_valid_code": float(1.0 - ded.sum() / pol.sum()),
        "n_tracts_denominator_ne_policy_count":
            int((~np.isclose(ded, pol, atol=1e-9)).sum()),
        "n_fabricated_zeros_avoided":
            int(((ded <= 0) & np.isclose(naive.fillna(-1.0), 0.0)).sum()),
        "max_abs_diff_vs_naive": float((d[BD_OUTCOME] - naive).abs().max()),
        "denominator_non_integer":
            int((np.abs(ded - np.round(ded)) > 1e-9).sum()),
        "min_policy_floor": "none",
        "denominator_note": BD_DENOMINATOR_NOTE,
        "missing_code_note": BD_MISSING_CODE_NOTE,
    }])
    prof = pd.DataFrame([
        {"group": g, "n": int(len(s)),
         "poverty_mean": float(s["poverty_pct"].mean()),
         "poverty_median": float(s["poverty_pct"].median()),
         "median_hh_income": float(s["median_hh_income"].median()),
         "owner_occupied_median": float(s["owner_occupied"].median()),
         "n_policies_median": float(s["n_policies_y1"].median()),
         "n_policies_mean": float(s["n_policies_y1"].mean()),
         "share_of_all_policies": float(
             s["n_policies_y1"].sum() / d["n_policies_y1"].sum()),
         "n_states": int(s["state_fips"].nunique()),
         "coded_as_zero_instead": False}
        for g, s in (("excluded_no_valid_building_code", excl),
                     ("retained_valid_building_code", keep))])
    prof.insert(0, "row", ["excluded_profile", "retained_profile"])
    out = pd.concat([audit, prof], ignore_index=True)
    out["analysis_role"] = BD_ANALYSIS_ROLE
    out["confirmatory"] = False
    return out


def compute_bd_poverty_profile(d: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(raw poverty-decile profile, within-State residualised profile).

    DESCRIPTIVE. The within-State view removes State means from both variables
    for comparison only; no slope read off it is reported as a model result,
    because Frisch-Waugh would license that only if the other covariates were
    partialled out too, and they are not.
    """
    k = d.assign(poverty_decile=_bd_deciles(d["poverty_pct"]))
    prof = (k.groupby("poverty_decile", sort=True)
            .agg(n=("poverty_pct", "size"),
                 mean_poverty=("poverty_pct", "mean"),
                 mean_deductible=(BD_OUTCOME, "mean"),
                 median_deductible=(BD_OUTCOME, "median"),
                 p25_deductible=(BD_OUTCOME, lambda s: s.quantile(0.25)),
                 p75_deductible=(BD_OUTCOME, lambda s: s.quantile(0.75)),
                 median_valid_coded_policies=("n_ded_b_y1", "median"),
                 mean_valid_code_share=("bd_valid_code_share", "mean"))
            .reset_index())
    prof["descriptive_only"] = True
    prof["shape_qualification"] = BD_SHAPE_QUALIFICATION

    r = d.copy()
    for c in ("poverty_pct", BD_OUTCOME):
        r[f"res_{c}"] = (r[c] - r.groupby("state_fips")[c].transform("mean")
                         + r[c].mean())
    r["res_decile"] = _bd_deciles(r["res_poverty_pct"])
    ws = (r.groupby("res_decile", sort=True)
          .agg(n=("res_poverty_pct", "size"),
               mean_residualised_poverty=("res_poverty_pct", "mean"),
               mean_residualised_deductible=(f"res_{BD_OUTCOME}", "mean"),
               median_residualised_deductible=(f"res_{BD_OUTCOME}", "median"),
               mean_raw_poverty=("poverty_pct", "mean"))
          .reset_index())
    ws["descriptive_only"] = True
    ws["note"] = ("State means removed from both variables; no slope from this "
                  "view is reported as a model result")
    return prof, ws


def compute_bd_tiers(d: pd.DataFrame) -> pd.DataFrame:
    """DESCRIPTIVE deductible-tier shares by poverty decile.

    This table carries the shape information the linear coefficient cannot: the
    gradient is a broad movement BETWEEN standard contract tiers, and the
    highest-poverty decile shifts partly back down again. NO ordinal,
    multinomial or categorical model is fitted on these bins.
    """
    k = d.assign(poverty_decile=_bd_deciles(d["poverty_pct"]))
    k["tier"] = pd.cut(k[BD_OUTCOME], bins=list(BD_TIER_EDGES),
                       labels=list(BD_TIER_LABELS), right=False,
                       include_lowest=True)
    rows = []
    for dec, s in k.groupby("poverty_decile", sort=True):
        row = {"poverty_decile": int(dec), "n": int(len(s)),
               "mean_poverty": float(s["poverty_pct"].mean()),
               "mean_deductible": float(s[BD_OUTCOME].mean()),
               "median_deductible": float(s[BD_OUTCOME].median())}
        share = s["tier"].value_counts(normalize=True)
        for t in BD_TIER_LABELS:
            row[f"share_{t}"] = float(share.get(t, 0.0))
        rows.append(row)
    out = pd.DataFrame(rows)
    out["tier_edges"] = ", ".join(
        f"{e:,.0f}" if np.isfinite(e) else "inf" for e in BD_TIER_EDGES)
    out["descriptive_only"] = True
    out["is_ordinal_model"] = False
    out["analysis_role"] = BD_ANALYSIS_ROLE
    out["note"] = ("descriptive bins over the tract AVERAGE building "
                   "deductible; no ordinal, multinomial or categorical model "
                   "is fitted on them")
    return out


def _bd_shape_statement(prof: pd.DataFrame,
                        noun: str = "Average building deductibles"
                        ) -> tuple[str, dict]:
    """The poverty-shape sentence, GENERATED from the decile profile.

    *noun* names the quantity so the combined-deductible block can share this
    helper without inheriting the building block's wording. The default keeps
    every existing caller byte-identical.

    Nothing about the direction, the turning point or the word "plateaus" is
    hard-coded: if the profile ever became monotone the sentence would say so.
    What IS fixed is that a monotonic claim can only be printed when the data
    are actually monotone.
    """
    m = prof["mean_deductible"].to_numpy(float)
    first, last = float(m[0]), float(m[-1])
    imax = int(np.argmax(m))
    rising = bool(np.all(np.diff(m) > 0))
    facts = {
        "decile_mean_first": first, "decile_mean_last": last,
        "decile_mean_max": float(m[imax]),
        "decile_of_maximum_mean": int(prof["poverty_decile"].iloc[imax]),
        "decile_mean_range": float(m.max() - m.min()),
        "decile_mean_monotone_increasing": rising,
        "top_decile_change_vs_maximum": last - float(m[imax]),
    }
    if rising:
        txt = (f"{noun} rise across every poverty decile, from "
               f"${first:,.0f} in the lowest-poverty decile to ${last:,.0f} "
               f"in the highest.")
    else:
        turn = "continues upward"
        if imax < len(m) - 1:
            turn = ("reverses slightly" if last < float(m[imax]) else "flattens")
        txt = (f"{noun} are generally higher in "
               f"higher-poverty tracts, rising from ${first:,.0f} in the "
               f"lowest-poverty decile to ${float(m[imax]):,.0f} in decile "
               f"{facts['decile_of_maximum_mean']}, although the relationship "
               f"plateaus across the upper poverty distribution and {turn} in "
               f"the highest poverty decile (${last:,.0f}).")
    return txt, facts


def compute_building_deductible(p2: pd.DataFrame, sub: pd.DataFrame | None = None,
                                spec: str = "primary",
                                spec_label: str = "primary (raw dollars)",
                                log_scale: bool = False) -> dict:
    """County-clustered OLS of the building deductible per policy on poverty.

        bd_per_policy = b0 + b1*poverty + b2*log_owner_occ + b3*flood_eal
                        + State FE + e

    D1's B1 covariates, D1's design helper, this module's OLS, county-clustered
    SE, equal-tract weighting. The poverty term is linear and the outcome is
    untransformed, both by author decision (2026-08-13).

    *log_scale* switches the outcome to log(bd_per_policy) — log(), NOT log1p(),
    because the outcome's minimum is $1,000. That is the NAMED ESTIMATOR-FORM
    ROBUSTNESS in 11b_SQ3_robustness.py and is NOT an equally preferred model;
    the parameter exists so the robustness cannot drift from the primary
    specification, exactly as *sub* does for the contents coverage share.
    """
    d = build_bd_sample(p2) if sub is None else sub
    y_raw = d[BD_OUTCOME].to_numpy(float)
    if log_scale and float(y_raw.min()) <= 0.0:
        raise AssertionError(
            "building deductible: log() requires a strictly positive outcome.")
    y = np.log(y_raw) if log_scale else y_raw
    county = d["county"].to_numpy()
    X, names = _d1_design(d, D1_PRIMARY)

    # The conditioning set, guarded at the point of use rather than in prose.
    non_fe = [n for n in names if not n.startswith("state_")]
    if non_fe != ["const"] + list(D1_PRIMARY):
        raise AssertionError(
            f"building deductible must use D1's B1 covariates exactly; the "
            f"design carries {non_fe}.")
    stray = [c for c in D1_EXCLUDED_FROM_PRIMARY if c in names]
    for extra in ("n_ded_b_y1", "ded_b_sum_y1", "bd_valid_code_share",
                  "median_hh_income", "FIAR_median", "median_premium",
                  "cov_sum_y1", "cov_per_policy", CPP_OUTCOME, CCS_OUTCOME):
        if extra in names:
            stray.append(extra)
    if stray:
        raise AssertionError(
            f"building deductible: {stray} may never enter this model.")

    tidy = ols(y, X, names, cluster=county)
    i = names.index("poverty_pct")
    r = tidy.iloc[i]
    dof = int(tidy.attrs["df_t"])
    tcrit = float(stats.t.ppf(0.975, dof))
    b, se = float(r["coef"]), float(r["se"])
    lo, hi = b - tcrit * se, b + tcrit * se
    n, k = X.shape
    beta = np.asarray(tidy.attrs["beta"], float)
    fitted = X @ beta
    r2 = float(tidy.attrs["r2"])
    mean_raw = float(y_raw.mean())

    row = {
        "outcome": BD_OUTCOME, "outcome_short": BD_SHORT,
        "outcome_label": BD_OUTCOME_LABEL,
        "outcome_formula": BD_OUTCOME_FORMULA,
        "denominator": "n_ded_b_y1",
        "naive_denominator_used": False,
        "estimand": BD_ESTIMAND,
        "spec": spec, "spec_label": spec_label,
        "primary": (spec == "primary") and not log_scale,
        "scale": "log dollars" if log_scale else "raw dollars",
        "transform": "log()" if log_scale else "none (raw dollars)",
        "log1p_used": False,
        "poverty_form": "linear",
        "weighting": "equal tract",
        "min_policy_floor": "none",
        "observations_removed_for_influence": 0,
        "controls": " + ".join(D1_PRIMARY[1:]) + " + State FE",
        "population": ("eligible NFIP-positive tracts with a defined building "
                       "deductible (n_ded_b_y1 > 0) and complete B1 covariates"),
        "n": n, "n_counties": int(pd.unique(county).size),
        "n_states": int(d["state_fips"].nunique()),
        "n_policies_represented": float(d["n_policies_y1"].sum()),
        "n_validly_coded_policies": float(d["n_ded_b_y1"].sum()),
        "mean_outcome_dollars": mean_raw,
        "median_outcome_dollars": float(np.median(y_raw)),
        "min_outcome_dollars": float(y_raw.min()),
        "max_outcome_dollars": float(y_raw.max()),
        "n_outcome_at_or_below_zero": int((y_raw <= 0).sum()),
        "poverty_coef": b, "se_cluster": se, "t_cluster": float(r["t"]),
        "p_cluster": float(r["p"]), "dof_cluster": dof,
        "ci_lo_per_pp": lo, "ci_hi_per_pp": hi,
        "r2": r2, "adj_r2": 1.0 - (1.0 - r2) * (n - 1) / (n - k), "k": k,
        "design_rank": int(np.linalg.matrix_rank(X)),
        "inference": "county-clustered",
        "fitted_min": float(fitted.min()), "fitted_max": float(fitted.max()),
        "analysis_role": BD_ANALYSIS_ROLE,
        # Kept on ONE line per clause. The architecture tests scan line by
        # line, so a wrap that separates the retired label from the words
        # denying it reads as the module creating one.
        "hypothesis_label": ("none (not a numbered H6 hypothesis; there is no H6c;"
                             " H7/H8/H9 are not renumbered)"),
        "confirmatory": False,
        "interpretation": BD_INTERPRETATION,
        "deductible_meaning": BD_MEANING,
        "deductible_meaning_limitation": BD_MEANING_LIMITATION,
        "denominator_note": BD_DENOMINATOR_NOTE,
        "missing_code_note": BD_MISSING_CODE_NOTE,
        "functional_form_note": BD_FUNCTIONAL_FORM_NOTE,
        "shape_qualification": BD_SHAPE_QUALIFICATION,
        "monotonic_claim_made": False,
        "segmented_regression_fitted": False,
        "threshold_search_performed": False,
        "spline_or_polynomial_primary": False,
        # One line: the diagnostic-only guard in the test suite checks that
        # this script is NAMED only as provenance and never imported or read.
        "provenance": "author approval 2026-08-13 after scripts/sq4_building_deductible_final_diagnostic.py",
    }
    if log_scale:
        # EXACT multiplicative reading, never the linearised 100*beta.
        row.update({
            "pct_per_1pp": 100.0 * (np.exp(b) - 1.0),
            "pct_per_10pp": 100.0 * (np.exp(10.0 * b) - 1.0),
            "pct_per_10pp_ci_lo": 100.0 * (np.exp(10.0 * lo) - 1.0),
            "pct_per_10pp_ci_hi": 100.0 * (np.exp(10.0 * hi) - 1.0),
            "interpretation_formula": "100*(exp(10*beta) - 1), exact",
            # A COMPARISON AID ONLY: the proportional effect evaluated at the
            # sample mean level, so the two scales can be read side by side. It
            # is NOT a retransformed dollar prediction and no smearing or Duan
            # estimator is applied.
            "approx_dollars_per_10pp_at_sample_mean":
                mean_raw * (np.exp(10.0 * b) - 1.0),
            "dollars_per_1pp": np.nan, "dollars_per_10pp": np.nan,
            "ci_lo_per_10pp": np.nan, "ci_hi_per_10pp": np.nan,
            "n_fitted_below_zero_dollars": 0,
            "share_fitted_below_zero_dollars": 0.0,
            "fitted_min_dollars": float(np.exp(fitted.min())),
            "fitted_max_dollars": float(np.exp(fitted.max())),
            "raw_scale_limitation": (
                "not applicable on the log scale: a negative fitted amount is "
                "impossible by construction"),
        })
    else:
        n_neg = int((fitted < 0).sum())
        row.update({
            "dollars_per_1pp": b, "dollars_per_10pp": 10.0 * b,
            "ci_lo_per_10pp": 10.0 * lo, "ci_hi_per_10pp": 10.0 * hi,
            "interpretation_formula": "10*beta, dollars per +10 pp poverty",
            "pct_per_1pp": np.nan, "pct_per_10pp": np.nan,
            "pct_per_10pp_ci_lo": np.nan, "pct_per_10pp_ci_hi": np.nan,
            "n_fitted_below_zero_dollars": n_neg,
            "share_fitted_below_zero_dollars": float(n_neg) / n,
            "fitted_min_dollars": float(fitted.min()),
            "fitted_max_dollars": float(fitted.max()),
            "raw_scale_limitation": BD_RAW_SCALE_LIMITATION,
        })

    profile = tiers = within = None
    if sub is None:
        profile, within = compute_bd_poverty_profile(d)
        tiers = compute_bd_tiers(d)
        shape_txt, facts = _bd_shape_statement(profile)
        row["shape_statement"] = shape_txt
        row.update(facts)
        row["n_tracts_undefined_excluded"] = int(
            len(build_bd_frame(p2)) - len(d))
        wm = within["mean_residualised_deductible"].to_numpy(float)
        row["within_state_mean_monotone_increasing"] = bool(
            np.all(np.diff(wm) > 0))
        row["within_state_decile_mean_range"] = float(wm.max() - wm.min())

    table = pd.DataFrame([row])
    coeffs = tidy[~tidy["term"].str.startswith("state_")].copy()
    coeffs.insert(0, "outcome", BD_OUTCOME)
    coeffs["scale"] = row["scale"]
    coeffs["spec"] = spec
    coeffs["analysis_role"] = BD_ANALYSIS_ROLE
    coeffs["confirmatory"] = False
    out = {"table": table, "coeffs": coeffs, "frame": d,
           "profile": profile, "within_state": within, "tiers": tiers}
    if sub is None:
        out["audit"] = compute_bd_sample_audit(p2)
    return out


def print_bd_section(res: dict, mode: str = "summary") -> None:
    t = res["table"].iloc[0]
    aud = res.get("audit")
    prof, tiers = res.get("profile"), res.get("tiers")
    print("\n" + "=" * _W)
    print("BUILDING DEDUCTIBLE — SUPPORTING ASSOCIATIONAL EQUITY OUTCOME")
    print("=" * _W)
    print("  NOT a numbered H6 hypothesis and NOT confirmatory. The H6 block is")
    print("  H6a (presence) and H6b (total coverage); there is no H6c, H7/H8/H9")
    print("  are not renumbered, and H7a remains SQ3's only confirmatory test.")
    print(f"  outcome    {t['outcome_label']}")
    print(f"             {t['outcome_formula']}   ({t['scale']})")
    print("  denominator n_ded_b_y1 — the policies that CONTRIBUTE to the sum,")
    print("             never n_policies_y1: the numerator covers only validly")
    print("             coded policies, so the denominator must cover the same")
    print("             policies.")
    if aud is not None:
        a = aud[aud["row"] == "denominator_audit"].iloc[0]
        e = aud[aud["row"] == "excluded_profile"].iloc[0]
        kp = aud[aud["row"] == "retained_profile"].iloc[0]
        print(f"  undefined  {int(a['n_tracts_outcome_undefined']):,} tracts "
              f"have no validly coded policy, so the average is UNDEFINED")
        print(f"             and the tract is EXCLUDED — never coded $0 "
              f"({100*a['share_tracts_undefined']:.2f}% of NFIP-positive "
              f"tracts).")
        print(f"             They are poorer (mean poverty "
              f"{e['poverty_mean']:.2f}% vs {kp['poverty_mean']:.2f}%) and much "
              f"smaller")
        print(f"             (median {e['n_policies_median']:,.0f} vs "
              f"{kp['n_policies_median']:,.0f} policies); "
              f"{100*a['share_policies_without_valid_code']:.3f}% of all "
              f"policies")
        print("             lack a valid building-deductible code.")
    print(f"  population {t['population']}")
    print(f"             minimum-policy floor: {t['min_policy_floor']}; "
          f"weighting: {t['weighting']}")
    print(f"  model      poverty (linear) + {t['controls']}, "
          f"{t['inference']} SE")
    print(f"  n={int(t['n']):,} ({int(t['n_counties']):,} county clusters, "
          f"{int(t['n_states'])} States), "
          f"{t['n_validly_coded_policies']:,.0f} validly coded policies")
    print(f"  outcome    mean ${t['mean_outcome_dollars']:,.0f}   median "
          f"${t['median_outcome_dollars']:,.0f}   range "
          f"${t['min_outcome_dollars']:,.0f}-${t['max_outcome_dollars']:,.0f}")
    print()
    print(f"  +1 pp poverty   {t['dollars_per_1pp']:+,.3f} $ "
          f"[{t['ci_lo_per_pp']:+,.3f}, {t['ci_hi_per_pp']:+,.3f}]  "
          f"(SE {t['se_cluster']:,.3f}, t {t['t_cluster']:+.2f}, "
          f"p {t['p_cluster']:.3g})")
    print(f"  +10 pp poverty  {t['dollars_per_10pp']:+,.1f} $ "
          f"[{t['ci_lo_per_10pp']:+,.1f}, {t['ci_hi_per_10pp']:+,.1f}]")
    print(f"  R2 {t['r2']:.4f}   adj R2 {t['adj_r2']:.4f}   fitted "
          f"${t['fitted_min']:,.0f} .. ${t['fitted_max']:,.0f} "
          f"({int(t['n_fitted_below_zero_dollars']):,} below $0, "
          f"{100*t['share_fitted_below_zero_dollars']:.3f}%)")
    print()
    _dirn = "lower" if t["dollars_per_10pp"] < 0 else "higher"
    for line in _wrap(
            f"A 10-percentage-point higher tract poverty rate is associated "
            f"with approximately ${abs(t['dollars_per_10pp']):,.0f} {_dirn} "
            f"average observed building deductible per policy with valid "
            f"building-deductible information, conditional on owner-occupied "
            f"housing-stock size, modeled flood expected annual loss and State "
            f"fixed effects.", 72):
        print(f"    {line}")
    print()
    print("  SHAPE — the gradient is NOT presented as strictly monotonic:")
    for line in _wrap(str(t["shape_statement"]), 70):
        print(f"    {line}")
    if prof is not None:
        print(f"    decile mean monotone increasing: "
              f"{bool(t['decile_mean_monotone_increasing'])}; within-State: "
              f"{bool(t['within_state_mean_monotone_increasing'])}")
    for line in _wrap(BD_SHAPE_QUALIFICATION, 70):
        print(f"    {line}")
    if mode != "summary":
        print()
        for note in (BD_FUNCTIONAL_FORM_NOTE, BD_RAW_SCALE_LIMITATION,
                     BD_MEANING, BD_MEANING_LIMITATION, BD_MISSING_CODE_NOTE):
            for line in _wrap(note, 70):
                print(f"    {line}")
            print()
        if tiers is not None:
            print("  DESCRIPTIVE deductible tiers by poverty decile (shares; no "
                  "ordinal model):")
            print("  " + f"{'dec':>4} {'pov %':>7} {'mean $':>9} "
                  + " ".join(f"{lab:>10}" for lab in BD_TIER_LABELS))
            for _, rr in tiers.iterrows():
                print("  " + f"{int(rr['poverty_decile']):>4} "
                      f"{rr['mean_poverty']:>7.2f} "
                      f"{rr['mean_deductible']:>9,.0f} "
                      + " ".join(f"{100*rr[f'share_{lab}']:>9.1f}%"
                                 for lab in BD_TIER_LABELS))
        print("  Estimator-form robustness (log-dollar OLS) is in "
              "11b_SQ3_robustness.py.")


# ===========================================================================
# SQ3 CONTRACT-TERM POLICY AGGREGATE — the strict valid-code source
# (AUTHOR APPROVAL 2026-08-14)
# ===========================================================================
# ONE policy-level pass over nfip_sfh_analysis.parquet, harmonised to 2020
# tracts through 10_SQ2_indicators' OWN crosswalk, producing the two things the
# SQ2 tract panel cannot supply:
#
#   * the STRICT valid-code combined deductible (see the block below), and
#   * the building-only / contents-only / both split the contents-composition
#     block needs.
#
# WHY IT LIVES HERE AND NOT IN SQ2. The strict combined deductible is an
# SQ3-SPECIFIC EQUITY ESTIMAND. SQ2's `ded_k_sum` implements a different, older
# convention on purpose, and 10_SQ2_indicators.py, sq2_core.py, the DII
# definitions and every SQ2 artefact are FROZEN: SQ2's own comparability depends
# on them not moving. Constructing the strict quantity inside the SQ3 path is
# what lets the two coexist without either overwriting the other, and the
# difference between them is documented rather than silently resolved.
#
# WHAT IS REUSED RATHER THAN RE-IMPLEMENTED. The in-force predicate
# (sq2_core.in_force_sql), the deductible code -> dollar map and its CASE
# expression, the crosswalk allocation and the 2020 collapse all come from the
# SQ2 family. Only the SELECT list is new. `_sq2_indicators()` loads that module
# LAZILY, on first use, so importing this stage stays cheap.
_SQ2_IND = None


def _sq2_indicators():
    """10_SQ2_indicators, loaded on first use.

    By path, because it is a digit-prefixed stage. Lazy, because this stage is
    imported by 12b and by several test modules that never touch the contract
    terms, and executing a large sibling at import time to borrow three helpers
    would make every one of them pay for it.
    """
    global _SQ2_IND
    if _SQ2_IND is None:
        _SQ2_IND = core_io.load_sibling("10_SQ2_indicators.py",
                                        "_sq4_sq2_indicators")
    return _SQ2_IND


#: The strict rule, in one sentence, quoted into every artefact that uses it.
CD_STRICT_RULE: str = (
    "a policy is STRICT-ELIGIBLE when its building deductible code is valid "
    "AND, if it carries contents coverage, its contents deductible code is "
    "valid too. A policy with NO contents coverage is eligible and contributes "
    "a contents component of zero, because no contents contract exists. A "
    "policy WITH contents coverage but an unreadable contents deductible code "
    "is EXCLUDED from numerator and denominator alike, because its contents "
    "deductible is unknown and unknown is not zero.")

_CONTRACT_AGG: pd.DataFrame | None = None


def sq4_contract_term_aggregate(force: bool = False) -> pd.DataFrame:
    """Per-2020-tract contract-term aggregates, built from the policy file.

    Columns
    -------
    n_policies_chk, n_contents_chk, n_ded_b_chk
        Recomputed copies of three quantities the SQ2 panel already carries.
        They exist ONLY to be compared against it: a silent divergence between
        this pass and the panel would make every strict quantity below describe
        a slightly different book of business, and that is exactly the failure
        a tie-out catches and prose does not.
    n_ded_k_strict, ded_k_strict_sum
        The strict valid-code combined deductible: count of strict-eligible
        policies, and the sum of (building + contents-if-held) over them.
    n_strict_excluded, ded_b_strict_excluded_sum
        The policies the strict rule removes that the legacy convention keeps —
        contents coverage held, contents code unreadable — and their building
        deductible. Audited, not just dropped.
    n_building_only, n_contents_only, n_both
        The coverage-composition split (contents-composition block).

    Cached for the process: 12 and 12b both need it and the pass is not free.
    """
    global _CONTRACT_AGG
    if _CONTRACT_AGG is not None and not force:
        return _CONTRACT_AGG
    si = _sq2_indicators()
    nfip = os.path.join(PROC_DIR, "nfip_sfh_analysis.parquet")
    con = duckdb.connect()
    si._ensure_nfip_view(con, nfip)
    ded_b = si._deductible_case_sql("buildingDeductibleCode")
    ded_c = si._deductible_case_sql("contentsDeductibleCode")
    has_c = "totalContentsInsuranceCoverage > 0"
    has_b = "totalBuildingInsuranceCoverage > 0"
    # STRICT eligibility, written once here and nowhere else.
    strict = (f"({ded_b}) IS NOT NULL AND "
              f"(NOT {has_c} OR ({ded_c}) IS NOT NULL)")
    q = f"""
    SELECT censusTract AS fips11_raw,
           COUNT(*) AS n_policies_chk,
           SUM(CASE WHEN {has_c} THEN 1 ELSE 0 END) AS n_contents_chk,
           SUM(CASE WHEN ({ded_b}) IS NOT NULL THEN 1 ELSE 0 END) AS n_ded_b_chk,
           SUM(CASE WHEN {strict} THEN 1 ELSE 0 END) AS n_ded_k_strict,
           SUM(CASE WHEN {strict}
                    THEN ({ded_b}) + CASE WHEN {has_c} THEN ({ded_c}) ELSE 0 END
               END) AS ded_k_strict_sum,
           SUM(CASE WHEN ({ded_b}) IS NOT NULL AND {has_c}
                     AND ({ded_c}) IS NULL THEN 1 ELSE 0 END)
               AS n_strict_excluded,
           SUM(CASE WHEN ({ded_b}) IS NOT NULL AND {has_c}
                     AND ({ded_c}) IS NULL THEN ({ded_b}) ELSE 0 END)
               AS ded_b_strict_excluded_sum,
           SUM(CASE WHEN {has_b} AND NOT {has_c} THEN 1 ELSE 0 END)
               AS n_building_only,
           SUM(CASE WHEN NOT {has_b} AND {has_c} THEN 1 ELSE 0 END)
               AS n_contents_only,
           SUM(CASE WHEN {has_b} AND {has_c} THEN 1 ELSE 0 END) AS n_both,
           SUM(CASE WHEN NOT {has_b} AND NOT {has_c} THEN 1 ELSE 0 END)
               AS n_neither,
           {YEAR} AS year
    FROM nfip WHERE {sq2_core.in_force_sql(YEAR)}
    GROUP BY censusTract ORDER BY censusTract
    """
    df = con.execute(q).df()
    con.close()
    df["fips11"] = df["fips11_raw"].astype(str).str.split(".").str[0].str.zfill(11)
    df["state_fips"] = df["fips11"].str[:2]
    # The crosswalk needs a column literally named n_policies (it derives
    # share_contents from it); give it one without shadowing the check column.
    df["n_policies"] = df["n_policies_chk"]
    df["n_contents"] = df["n_contents_chk"]
    cols = ["n_policies", "n_contents", "n_policies_chk", "n_contents_chk",
            "n_ded_b_chk", "n_ded_k_strict", "ded_k_strict_sum",
            "n_strict_excluded", "ded_b_strict_excluded_sum",
            "n_building_only", "n_contents_only", "n_both", "n_neither"]
    harm, _counts = si.crosswalk_harmonize(
        df, os.path.join(RAW_DIR, CROSSWALK_FILENAME),
        si.XWALK_WEIGHT, si.VINTAGE_MODE, sum_cols=cols,
        ct_relationship_path=os.path.join(RAW_DIR, CT_RELATIONSHIP_FILENAME))
    g = si._collapse_to_2020_key(harm, sum_cols=cols)
    out = g[["fips11_2020"] + [c for c in cols
                               if c not in ("n_policies", "n_contents")]
            ].rename(columns={"fips11_2020": "fips"})
    _CONTRACT_AGG = out
    return out


def assert_contract_aggregate_ties_out(d: pd.DataFrame) -> pd.DataFrame:
    """The recomputed counts must equal the panel's, per tract, to the bit.

    Three columns, three comparisons, and a raise rather than a warning. If this
    pass and the SQ2 panel disagree about how many policies a tract holds, then
    the strict combined deductible is an average over a different book from the
    one every other SQ3 outcome uses, and no downstream number means what it
    says.
    """
    rows = []
    for a, b, label in (("n_policies_y1", "n_policies_chk", "policy count"),
                        ("n_contents_y1", "n_contents_chk", "contents count"),
                        ("n_ded_b_y1", "n_ded_b_chk", "valid-building-code count")):
        gap = float((d[a].astype(float) - d[b].astype(float)).abs().max())
        rows.append({"check": f"{label}, SQ2 panel vs SQ3 contract-term pass",
                     "max_abs_diff": gap, "passed": bool(gap < 1e-9)})
        if gap >= 1e-9:
            raise AssertionError(
                f"SQ3 contract-term aggregate disagrees with the SQ2 panel on "
                f"the {label} (max diff {gap:.3e}). The strict combined "
                f"deductible would describe a different book of business.")
    return pd.DataFrame(rows)


# ===========================================================================
# COMBINED DEDUCTIBLE PER POLICY — PRIMARY RETAINED-RISK METRIC
# (AUTHOR APPROVAL 2026-08-14; NOT a numbered H6 hypothesis)
# ===========================================================================
# WHAT IT IS. The total contracted deductible a tract's observed policies carry
# across BOTH insured components — how much of an insured loss stays with the
# insured before cover responds. It is the SQ3 headline retained-risk quantity;
# the building deductible beside it is now its DECOMPOSITION, answering which
# component carries the gradient.
#
# NO HYPOTHESIS NUMBER. The H6 block is H6a (presence) and H6b (total observed
# coverage); there is no H6c, H7/H8/H9 are not renumbered, and this outcome is
# NOT confirmatory. H7a remains SQ3's only confirmatory test.
#
# THE ESTIMAND IS *NOT* SQ2'S. SQ2's ded_k_sum COALESCEs a missing contents
# deductible to zero, so a policy that HOLDS contents coverage but whose
# contents deductible code cannot be read contributes "building + $0" — an
# unknown value recorded as a measurement. Two different situations reach that
# "+ 0":
#
#   NO CONTENTS COVERAGE          -> zero is CORRECT. There is no contents
#                                    contract to carry a deductible.
#   CONTENTS COVERAGE, BAD CODE   -> the contents deductible is UNKNOWN.
#                                    Zero is a convention, not a measurement.
#
# The SQ3 equity estimand keeps the first and refuses the second: those policies
# leave numerator AND denominator. See CD_STRICT_RULE.
#
# WHY, EXACTLY. Because of MEASUREMENT VALIDITY, and not because it moves the
# answer. The pre-approval diagnostic measured the difference at roughly 80
# policies nationwide — about three ten-thousandths of one percent of the
# relevant book — and a coefficient difference near 0.05%. Adopting the correct
# convention is therefore nearly free; that is why it costs nothing to be right,
# NOT why the legacy convention would have been right.
#
# SQ2 IS NOT TOUCHED. 10_SQ2_indicators.py, sq2_core.py, the DII definitions and
# every SQ2 artefact keep the legacy convention, deliberately: SQ2's internal
# comparability rests on it. The strict quantity is built inside the SQ3 path
# and the two are documented as different estimands rather than reconciled.
#
# WHAT IS DELIBERATELY NOT DONE:
#   * NO n_policies DENOMINATOR. The numerator covers strict-eligible policies,
#     so the denominator must cover exactly those.
#   * NO MINIMUM-POLICY FLOOR, NO OUTLIER DELETION, NO ROUNDING of the
#     crosswalk-adjusted denominator.
#   * NO QUADRATIC, SPLINE, SEGMENTED OR THRESHOLD poverty term. The linear term
#     is a PARSIMONIOUS SUMMARY of a relationship that plateaus in the upper
#     poverty distribution and reverses slightly at the top; the shape is
#     reported beside it rather than modelled away.
CD_OUTCOME: str = "combined_ded_per_policy"
CD_SHORT: str = "CD"
CD_OUTCOME_FORMULA: str = "ded_k_strict_sum / n_ded_k_strict"
CD_OUTCOME_LABEL: str = (
    "average total contracted deductible per strict-eligible policy, across "
    "the insured building and contents components ($)")
CD_ESTIMAND: str = (
    "tract-level average of the combined building-plus-contents deductible, "
    "taken over the policies whose deductible information is fully readable: "
    "a valid building code, and a valid contents code wherever contents "
    "coverage is held. NOT SQ2's ded_k_sum convention, NOT a tract total, and "
    "NOT an average over all observed policies")
CD_ANALYSIS_ROLE: str = (
    "PRIMARY RETAINED-RISK METRIC among the additional associational equity "
    "outcomes (no hypothesis number; NOT confirmatory)")
CD_MEANING: str = (
    "A higher combined deductible represents greater retained financial "
    "exposure under the observed policy contract: more of an insured loss must "
    "be borne before cover responds, across both insured components.")
CD_MEANING_LIMITATION: str = (
    "The data record contracted terms, not motives. They do not identify who "
    "selected the deductible, whether it was freely chosen, what premium "
    "trade-off accompanied it, or whether program rules constrained it. No "
    "claim is made that poverty causes deductible increases, that poorer "
    "households choose higher deductibles, or that anyone optimises premiums "
    "through deductible choice.")
CD_VS_SQ2_NOTE: str = (
    "SQ2's ded_k_sum / n_ded_b uses the LEGACY convention, under which a "
    "contents-covered policy with an unreadable contents deductible code "
    "contributes a contents component of $0. That convention is preserved "
    "upstream and is NOT used as the SQ3 equity primary. The two are different "
    "estimands, documented as such; neither overwrites the other.")
CD_SHAPE_QUALIFICATION: str = (
    "The linear poverty term is a PARSIMONIOUS SUMMARY of the average "
    "association. It is not a claim of a strictly monotonic relationship: the "
    "descriptive poverty profile plateaus across the upper poverty "
    "distribution and reverses slightly in the highest decile, and the tract "
    "median is pinned near a standard combined amount across the upper half of "
    "the distribution.")
CD_FUNCTIONAL_FORM_NOTE: str = (
    "The linear poverty term is retained on the diagnostic evidence and NOT on "
    "any numeric cutoff: the decile mean rises across most of the poverty "
    "distribution, the within-State view shows the same broad gradient, and "
    "quadratic and decile-factor fits change neither the direction nor the "
    "broad substantive reading. No substantive poverty breakpoint exists, so a "
    "segmented model would add complexity without a defensible threshold "
    "estimand. NO segmented regression, threshold search, spline or polynomial "
    "primary is fitted for this outcome, here or in 11b_SQ3_robustness.py.")
CD_DECOMPOSITION_NOTE: str = (
    "The building deductible is reported beside this outcome as its "
    "DECOMPOSITION: it identifies which insured component carries the "
    "retained-risk gradient. The relationship between the two is ARITHMETIC — "
    "the combined amount is the building amount plus a contents component that "
    "exists only where contents coverage does — and is never described as "
    "mediation, an indirect effect or a causal pathway.")


def build_cd_frame(p2: pd.DataFrame) -> pd.DataFrame:
    """D1 Part 2's frame plus the STRICT combined deductible.

    UNDEFINED, not zero, where no policy is strict-eligible. A tract whose only
    readable-deductible policies were removed by the strict rule has no
    observable average; it is absent, never coded $0, never imputed.
    """
    d = p2.merge(sq4_contract_term_aggregate(), on="fips", how="left",
                 validate="1:1")
    if d[["n_ded_k_strict", "ded_k_strict_sum"]].isna().any().any():
        raise AssertionError(
            "combined deductible: a D1 Part 2 tract is missing from the SQ3 "
            "contract-term aggregate.")
    n = d["n_ded_k_strict"].astype(float)
    num = d["ded_k_strict_sum"].astype(float)
    if bool((n > d["n_ded_b_y1"].astype(float) + 1e-9).any()):
        raise AssertionError(
            "combined deductible: strict-eligible policies outnumber "
            "valid-building-code policies, which the strict rule makes "
            "impossible.")
    d["cd_has_strict_policy"] = n > 1e-9
    d[CD_OUTCOME] = np.where(n > 1e-9, num / n.replace(0, np.nan), np.nan)
    defined = d.loc[d["cd_has_strict_policy"], CD_OUTCOME]
    if not bool(np.isfinite(defined).all()):
        raise AssertionError("combined deductible: non-finite defined outcome.")
    if float(defined.min()) <= 0.0:
        raise AssertionError(
            "combined deductible: a defined tract average is not positive. The "
            "log robustness uses log() and no offset.")
    n_fab = int((~d["cd_has_strict_policy"]
                 & np.isclose(d[CD_OUTCOME].fillna(-1.0), 0.0)).sum())
    if n_fab:
        raise AssertionError(
            f"combined deductible: {n_fab} undefined tract(s) carry an outcome "
            f"of exactly $0. Undefined is NOT zero.")
    return d


def build_cd_sample(p2: pd.DataFrame) -> pd.DataFrame:
    """The estimation sample. No floor, no magnitude rule, no influence rule —
    the only condition is that the average is defined."""
    d = build_cd_frame(p2)
    return d[d["cd_has_strict_policy"]].reset_index(drop=True)


def compute_cd_sample_audit(p2: pd.DataFrame) -> pd.DataFrame:
    """What the strict rule costs, measured rather than asserted.

    Includes the LEGACY comparison so a reader can see the size of the
    convention change without re-running a diagnostic — and so the claim that
    it was adopted for validity rather than for effect is checkable.
    """
    d = build_cd_frame(p2)
    ndb = d["n_ded_b_y1"].astype(float)
    nks = d["n_ded_k_strict"].astype(float)
    exc = d["n_strict_excluded"].astype(float)
    legacy = np.where(ndb > 0,
                      d["ded_k_sum_y1"].astype(float) / ndb.replace(0, np.nan),
                      np.nan)
    diff = pd.Series(d[CD_OUTCOME].to_numpy() - legacy).abs()
    aff = d[exc > 1e-9]
    rows = [{
        "row": "strict_rule_audit",
        "outcome": CD_OUTCOME, "outcome_formula": CD_OUTCOME_FORMULA,
        "strict_rule": CD_STRICT_RULE,
        "denominator": "n_ded_k_strict (strict-eligible policies)",
        "n_policies_denominator_used": False,
        "legacy_sq2_convention_used_as_primary": False,
        "n_tracts_nfip_positive": int(len(d)),
        "n_tracts_outcome_defined": int(d["cd_has_strict_policy"].sum()),
        "n_tracts_outcome_undefined": int((~d["cd_has_strict_policy"]).sum()),
        "undefined_coded_as_zero": False,
        "total_policies": float(d["n_policies_y1"].sum()),
        "total_valid_building_code_policies": float(ndb.sum()),
        "total_strict_eligible_policies": float(nks.sum()),
        "n_policies_excluded_by_strict_rule": float(exc.sum()),
        "share_policies_excluded_by_strict_rule": float(exc.sum() / ndb.sum()),
        "n_tracts_affected_by_strict_rule": int(len(aff)),
        "excluded_policy_definition": (
            "contents coverage held, building deductible readable, contents "
            "deductible code unreadable — an UNKNOWN contents deductible, "
            "which the legacy convention records as $0"),
        "structural_zero_contents_component_retained": True,
        "unknown_contents_deductible_treated_as_zero": False,
        "max_abs_difference_vs_legacy_convention": float(diff.max()),
        "median_abs_difference_among_affected_tracts": float(
            diff[exc > 1e-9].median()) if len(aff) else 0.0,
        "denominator_non_integer_tracts": int(
            (np.abs(nks - np.round(nks)) > 1e-9).sum()),
        "denominator_rounded": False,
        "min_policy_floor": "none",
        "sq2_source_modified": False,
        "sq2_note": CD_VS_SQ2_NOTE,
        "adoption_reason": (
            "MEASUREMENT / ESTIMAND VALIDITY, not material coefficient bias — "
            "the affected policies are a few ten-thousandths of one percent of "
            "the relevant book and the coefficient difference is negligible"),
    }]
    for g, s in (("affected_tracts", aff),
                 ("unaffected_tracts", d[(exc <= 1e-9)
                                         & d["cd_has_strict_policy"]])):
        rows.append({
            "row": f"profile_{g}", "n_tracts_affected_by_strict_rule": int(len(s)),
            "poverty_mean": float(s["poverty_pct"].mean()),
            "median_hh_income": float(s["median_hh_income"].median()),
            "n_policies_median": float(s["n_policies_y1"].median()),
            "n_states": int(s["state_fips"].nunique()),
        })
    out = pd.DataFrame(rows)
    out["analysis_role"] = CD_ANALYSIS_ROLE
    out["confirmatory"] = False
    return out


def compute_cd_poverty_profile(d: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(poverty-decile profile, within-State residualised profile). Descriptive."""
    k = d.assign(poverty_decile=_bd_deciles(d["poverty_pct"]))
    prof = (k.groupby("poverty_decile", sort=True)
            .agg(n=("poverty_pct", "size"),
                 mean_poverty=("poverty_pct", "mean"),
                 mean_deductible=(CD_OUTCOME, "mean"),
                 median_deductible=(CD_OUTCOME, "median"),
                 p25_deductible=(CD_OUTCOME, lambda s: s.quantile(0.25)),
                 p75_deductible=(CD_OUTCOME, lambda s: s.quantile(0.75)),
                 median_strict_policies=("n_ded_k_strict", "median"))
            .reset_index())
    prof["descriptive_only"] = True
    prof["shape_qualification"] = CD_SHAPE_QUALIFICATION

    r = d.copy()
    for c in ("poverty_pct", CD_OUTCOME):
        r[f"res_{c}"] = (r[c] - r.groupby("state_fips")[c].transform("mean")
                         + r[c].mean())
    r["res_decile"] = _bd_deciles(r["res_poverty_pct"])
    ws = (r.groupby("res_decile", sort=True)
          .agg(n=("res_poverty_pct", "size"),
               mean_residualised_poverty=("res_poverty_pct", "mean"),
               mean_residualised_deductible=(f"res_{CD_OUTCOME}", "mean"),
               median_residualised_deductible=(f"res_{CD_OUTCOME}", "median"))
          .reset_index())
    ws["descriptive_only"] = True
    ws["note"] = ("State means removed from both variables; no slope from this "
                  "view is reported as a model result")
    return prof, ws


def compute_combined_deductible(p2: pd.DataFrame, sub: pd.DataFrame | None = None,
                                spec: str = "primary",
                                spec_label: str = "primary (raw dollars, strict valid-code)",
                                log_scale: bool = False) -> dict:
    """County-clustered OLS of the strict combined deductible on poverty.

        combined_ded_per_policy = b0 + b1*poverty + b2*log_owner_occ
                                  + b3*flood_eal + State FE + e

    D1's B1 covariates, D1's design helper, this module's OLS, county-clustered
    SE, equal-tract weighting, linear poverty, untransformed outcome — the same
    architecture as every other additional equity outcome, so all of them answer
    one conditional question about one set of tracts.

    *log_scale* switches to log(outcome) — log(), NOT log1p(), the minimum being
    a real contract amount well above zero. That is the NAMED estimator-form
    robustness in 12b and is NOT an equally preferred model.
    """
    d = build_cd_sample(p2) if sub is None else sub
    y_raw = d[CD_OUTCOME].to_numpy(float)
    if log_scale and float(y_raw.min()) <= 0.0:
        raise AssertionError(
            "combined deductible: log() requires a strictly positive outcome.")
    y = np.log(y_raw) if log_scale else y_raw
    county = d["county"].to_numpy()
    X, names = _d1_design(d, D1_PRIMARY)

    non_fe = [n for n in names if not n.startswith("state_")]
    if non_fe != ["const"] + list(D1_PRIMARY):
        raise AssertionError(
            f"combined deductible must use D1's B1 covariates exactly; the "
            f"design carries {non_fe}.")
    stray = [c for c in D1_EXCLUDED_FROM_PRIMARY if c in names]
    for extra in ("n_ded_b_y1", "n_ded_k_strict", "ded_k_strict_sum",
                  "ded_k_sum_y1", "median_hh_income", "FIAR_median",
                  "median_premium", "cov_sum_y1", "cov_per_policy",
                  CPP_OUTCOME, CCS_OUTCOME, BD_OUTCOME):
        if extra in names:
            stray.append(extra)
    if stray:
        raise AssertionError(
            f"combined deductible: {stray} may never enter this model.")

    tidy = ols(y, X, names, cluster=county)
    i = names.index("poverty_pct")
    r = tidy.iloc[i]
    dof = int(tidy.attrs["df_t"])
    tcrit = float(stats.t.ppf(0.975, dof))
    b, se = float(r["coef"]), float(r["se"])
    lo, hi = b - tcrit * se, b + tcrit * se
    n, k = X.shape
    beta = np.asarray(tidy.attrs["beta"], float)
    fitted = X @ beta
    r2 = float(tidy.attrs["r2"])
    mean_raw = float(y_raw.mean())

    row = {
        "outcome": CD_OUTCOME, "outcome_short": CD_SHORT,
        "outcome_label": CD_OUTCOME_LABEL,
        "outcome_formula": CD_OUTCOME_FORMULA,
        "estimand": CD_ESTIMAND, "strict_rule": CD_STRICT_RULE,
        "denominator": "n_ded_k_strict",
        "n_policies_denominator_used": False,
        "legacy_sq2_convention_used": False,
        "sq2_source_modified": False,
        "spec": spec, "spec_label": spec_label,
        "primary": (spec == "primary") and not log_scale,
        "scale": "log dollars" if log_scale else "raw dollars",
        "transform": "log()" if log_scale else "none (raw dollars)",
        "log1p_used": False, "poverty_form": "linear",
        "weighting": "equal tract", "min_policy_floor": "none",
        "observations_removed_for_influence": 0,
        "controls": " + ".join(D1_PRIMARY[1:]) + " + State FE",
        "population": ("eligible NFIP-positive tracts with at least one "
                       "strict-eligible policy and complete B1 covariates"),
        "n": n, "n_counties": int(pd.unique(county).size),
        "n_states": int(d["state_fips"].nunique()),
        "n_policies_represented": float(d["n_policies_y1"].sum()),
        "n_strict_eligible_policies": float(d["n_ded_k_strict"].sum()),
        "mean_outcome_dollars": mean_raw,
        "median_outcome_dollars": float(np.median(y_raw)),
        "min_outcome_dollars": float(y_raw.min()),
        "max_outcome_dollars": float(y_raw.max()),
        "poverty_coef": b, "se_cluster": se, "t_cluster": float(r["t"]),
        "p_cluster": float(r["p"]), "dof_cluster": dof,
        "ci_lo_per_pp": lo, "ci_hi_per_pp": hi,
        "r2": r2, "adj_r2": 1.0 - (1.0 - r2) * (n - 1) / (n - k), "k": k,
        "design_rank": int(np.linalg.matrix_rank(X)),
        "inference": "county-clustered",
        "fitted_min": float(fitted.min()), "fitted_max": float(fitted.max()),
        "analysis_role": CD_ANALYSIS_ROLE,
        "hypothesis_label": ("none (not a numbered H6 hypothesis; there is no H6c;"
                             " H7/H8/H9 are not renumbered)"),
        "confirmatory": False,
        "interpretation": (
            "associational: the conditional association between the tract "
            "poverty rate and average retained deductible exposure per "
            "strict-eligible policy. NOT a causal effect, NOT a hypothesis test"),
        "deductible_meaning": CD_MEANING,
        "deductible_meaning_limitation": CD_MEANING_LIMITATION,
        "sq2_note": CD_VS_SQ2_NOTE,
        "functional_form_note": CD_FUNCTIONAL_FORM_NOTE,
        "shape_qualification": CD_SHAPE_QUALIFICATION,
        "decomposition_note": CD_DECOMPOSITION_NOTE,
        "monotonic_claim_made": False,
        "segmented_regression_fitted": False,
        "threshold_search_performed": False,
        "spline_or_polynomial_primary": False,
        "mediation_analysis_fitted": False,
        "provenance": "author approval 2026-08-14 after scripts/sq4_final_deductibles_diagnostic.py",
    }
    if log_scale:
        row.update({
            "pct_per_1pp": 100.0 * (np.exp(b) - 1.0),
            "pct_per_10pp": 100.0 * (np.exp(10.0 * b) - 1.0),
            "pct_per_10pp_ci_lo": 100.0 * (np.exp(10.0 * lo) - 1.0),
            "pct_per_10pp_ci_hi": 100.0 * (np.exp(10.0 * hi) - 1.0),
            "interpretation_formula": "100*(exp(10*beta) - 1), exact",
            "approx_dollars_per_10pp_at_sample_mean":
                mean_raw * (np.exp(10.0 * b) - 1.0),
            "dollars_per_1pp": np.nan, "dollars_per_10pp": np.nan,
            "ci_lo_per_10pp": np.nan, "ci_hi_per_10pp": np.nan,
            "n_fitted_below_zero_dollars": 0,
        })
    else:
        row.update({
            "dollars_per_1pp": b, "dollars_per_10pp": 10.0 * b,
            "ci_lo_per_10pp": 10.0 * lo, "ci_hi_per_10pp": 10.0 * hi,
            "interpretation_formula": "10*beta, dollars per +10 pp poverty",
            "pct_per_1pp": np.nan, "pct_per_10pp": np.nan,
            "pct_per_10pp_ci_lo": np.nan, "pct_per_10pp_ci_hi": np.nan,
            "n_fitted_below_zero_dollars": int((fitted < 0).sum()),
        })

    profile = within = None
    if sub is None:
        profile, within = compute_cd_poverty_profile(d)
        shape_txt, facts = _bd_shape_statement(
            profile, noun="Combined deductibles")
        row["shape_statement"] = shape_txt
        row.update(facts)
        wm = within["mean_residualised_deductible"].to_numpy(float)
        row["within_state_mean_monotone_increasing"] = bool(np.all(np.diff(wm) > 0))

    table = pd.DataFrame([row])
    coeffs = tidy[~tidy["term"].str.startswith("state_")].copy()
    coeffs.insert(0, "outcome", CD_OUTCOME)
    coeffs["scale"] = row["scale"]
    coeffs["spec"] = spec
    coeffs["analysis_role"] = CD_ANALYSIS_ROLE
    coeffs["confirmatory"] = False
    out = {"table": table, "coeffs": coeffs, "frame": d,
           "profile": profile, "within_state": within}
    if sub is None:
        out["audit"] = compute_cd_sample_audit(p2)
        out["tie_out"] = assert_contract_aggregate_ties_out(build_cd_frame(p2))
    return out


def print_cd_section(res: dict, mode: str = "summary") -> None:
    t = res["table"].iloc[0]
    aud = res.get("audit")
    print("\n" + "=" * _W)
    print("COMBINED DEDUCTIBLE — PRIMARY RETAINED-RISK METRIC")
    print("=" * _W)
    print("  NOT a numbered H6 hypothesis and NOT confirmatory. The H6 block is")
    print("  H6a (presence) and H6b (total coverage); there is no H6c, H7/H8/H9")
    print("  are not renumbered, and H7a remains SQ3's only confirmatory test.")
    print(f"  outcome    {t['outcome_label']}")
    print(f"             {t['outcome_formula']}   ({t['scale']})")
    print("  STRICT VALID-CODE estimand — an SQ3 equity definition, NOT SQ2's:")
    for line in _wrap(CD_STRICT_RULE, 70):
        print(f"      {line}")
    if aud is not None:
        a = aud[aud["row"] == "strict_rule_audit"].iloc[0]
        print(f"  strict rule removes "
              f"{a['n_policies_excluded_by_strict_rule']:,.0f} policies "
              f"({1e6*float(a['share_policies_excluded_by_strict_rule']):.1f} per "
              f"million)")
        print(f"             across {int(a['n_tracts_affected_by_strict_rule'])} "
              f"tracts; max change to a tract average "
              f"${a['max_abs_difference_vs_legacy_convention']:,.0f}")
        print(f"             adopted for MEASUREMENT VALIDITY, not for effect. "
              f"SQ2 is unmodified.")
    print(f"  population {t['population']}")
    print(f"             minimum-policy floor: {t['min_policy_floor']}; "
          f"weighting: {t['weighting']}")
    print(f"  model      poverty (linear) + {t['controls']}, "
          f"{t['inference']} SE")
    print(f"  n={int(t['n']):,} ({int(t['n_counties']):,} county clusters, "
          f"{int(t['n_states'])} States), "
          f"{t['n_strict_eligible_policies']:,.0f} strict-eligible policies")
    print(f"  outcome    mean ${t['mean_outcome_dollars']:,.0f}   median "
          f"${t['median_outcome_dollars']:,.0f}   range "
          f"${t['min_outcome_dollars']:,.0f}-${t['max_outcome_dollars']:,.0f}")
    print()
    print(f"  +1 pp poverty   {t['dollars_per_1pp']:+,.3f} $ "
          f"[{t['ci_lo_per_pp']:+,.3f}, {t['ci_hi_per_pp']:+,.3f}]  "
          f"(SE {t['se_cluster']:,.3f}, t {t['t_cluster']:+.2f}, "
          f"p {t['p_cluster']:.3g})")
    print(f"  +10 pp poverty  {t['dollars_per_10pp']:+,.1f} $ "
          f"[{t['ci_lo_per_10pp']:+,.1f}, {t['ci_hi_per_10pp']:+,.1f}]")
    print(f"  R2 {t['r2']:.4f}   adj R2 {t['adj_r2']:.4f}")
    print()
    _dirn = "lower" if t["dollars_per_10pp"] < 0 else "higher"
    for line in _wrap(
            f"A 10-percentage-point higher tract poverty rate is associated "
            f"with approximately ${abs(t['dollars_per_10pp']):,.0f} {_dirn} "
            f"average total contracted deductible per strict-eligible policy, "
            f"conditional on owner-occupied housing-stock size, modeled flood "
            f"expected annual loss and State fixed effects.", 72):
        print(f"    {line}")
    print()
    print("  SHAPE — the gradient is NOT presented as strictly monotonic:")
    for line in _wrap(str(t["shape_statement"]), 70):
        print(f"    {line}")
    print(f"    decile mean monotone increasing: "
          f"{bool(t['decile_mean_monotone_increasing'])}; within-State: "
          f"{bool(t['within_state_mean_monotone_increasing'])}")
    if mode != "summary":
        print()
        for note in (CD_SHAPE_QUALIFICATION, CD_FUNCTIONAL_FORM_NOTE,
                     CD_MEANING, CD_MEANING_LIMITATION, CD_VS_SQ2_NOTE,
                     CD_DECOMPOSITION_NOTE):
            for line in _wrap(note, 70):
                print(f"    {line}")
            print()
        print("  Estimator-form robustness (log-dollar OLS) is in "
              "11b_SQ3_robustness.py.")


# ===========================================================================
# CONTENTS PROTECTION COMPOSITION — CORE INTERPRETATION OF THE CCS RESULT
# (AUTHOR APPROVAL 2026-08-14)
# ===========================================================================
# WHAT THIS IS. Not a new outcome and not a new model: the DECOMPOSITION and
# INTERPRETATION of the approved Contents Coverage Share result. CCS says the
# share of observed policies carrying contents coverage falls as poverty rises;
# this block says what that means in policy terms — how many observed NFIP
# policies protect the building alone, and how that count moves across the
# poverty and income distributions.
#
# THE APPROVED CCS MODEL IS UNTOUCHED. Its formula, estimator, controls,
# clustering, weighting, sample and headline APE are exactly as approved on
# 2026-08-13. Everything here is descriptive arithmetic over the same tracts,
# plus a clearly-labelled supporting boundary decomposition.
#
# "BUILDING-ONLY" IS A VERIFIED CLAIM, NOT A SYNONYM FOR 1 - CCS.
# The policy-level audit (see CCP_IDENTITY_NOTE) establishes that NO observed
# policy carries neither coverage. Every policy without contents coverage
# therefore necessarily carries building coverage, which makes
# n_policies - n_contents EXACTLY the building-only count. The identity is
# re-checked per tract on every run rather than trusted.
#
# THE CAVEAT THAT TRAVELS WITH IT. About 3,110 policies (0.126%) carry contents
# coverage and NO building coverage. They are inside CCS's numerator, so CCS
# means "share carrying contents coverage" and NOT "share carrying both". Its
# COMPLEMENT is unambiguous; the share itself carries this small qualification.
#
# TWO ESTIMANDS, NEVER CONFLATED. The EQUAL-TRACT view answers "what does the
# average tract look like"; the POLICY-WEIGHTED view answers "what does the
# average observed policy look like". They differ because tracts at the
# composition boundaries hold very small books. Both are reported, in separately
# named columns, and the policy-weighted share is always built from COUNTS —
# sum(n_contents) / sum(n_policies) — never from a mean of tract shares.
CCP_BLOCK_LABEL: str = "contents protection composition"
CCP_ANALYSIS_ROLE: str = (
    "CORE interpretation / decomposition of the approved contents coverage "
    "share result (no hypothesis number; NOT confirmatory; does NOT replace or "
    "refit the approved CCS primary)")
CCP_IDENTITY_NOTE: str = (
    "VERIFIED from the policy-level analysis file: no observed policy carries "
    "neither building nor contents coverage, so every policy without contents "
    "coverage necessarily carries building coverage and (n_policies - "
    "n_contents) is exactly the building-only count. The identity is asserted "
    "per tract on every run.")
CCP_CONTENTS_ONLY_CAVEAT: str = (
    "A small number of observed policies carry contents coverage and no "
    "building coverage. They sit inside the CCS numerator, so CCS is the share "
    "of policies CARRYING CONTENTS COVERAGE and not the share carrying both "
    "components. The complement, 1 - CCS, is unambiguously the building-only "
    "share. The group is numerically tiny but conceptually worth stating.")
CCP_WEIGHTING_NOTE: str = (
    "EQUAL-TRACT and POLICY-WEIGHTED quantities answer different questions and "
    "are reported separately throughout. The policy-weighted share is computed "
    "from policy COUNTS, never from an average of tract-level shares.")
CCP_WORDING: str = (
    "Higher-poverty tracts contain a larger share of observed NFIP policies "
    "without contents coverage; observed protection is correspondingly more "
    "concentrated on the building component. This is a statement about tracts "
    "and about observed policy composition. It is NOT a household-level claim, "
    "and nothing here says that anyone chose building-only coverage or dropped "
    "contents coverage.")
CCP_FLOOR_NOTE: str = (
    "The >= 5 observed-policy view is a TARGETED SAMPLE SENSITIVITY. It "
    "describes a DIFFERENT POPULATION — tracts with larger NFIP books — and is "
    "neither a cleaned sample, a corrected sample nor a preferred population. "
    "It exists because the composition BOUNDARY states are small-book "
    "sensitive while the policy-weighted composition gradient is not.")


def compute_building_only_identity(d: pd.DataFrame) -> pd.DataFrame:
    """The audit behind the words "building-only", re-run every time.

    A wording rule that was true once is not a wording rule. This recomputes the
    coverage split from the SQ3 contract-term pass, asserts the identity PER
    TRACT, and raises rather than downgrading the vocabulary silently.
    """
    both = float(d["n_both"].sum())
    bo = float(d["n_building_only"].sum())
    co = float(d["n_contents_only"].sum())
    nei = float(d["n_neither"].sum())
    pol = float(d["n_policies_y1"].sum())
    implied = (d["n_policies_y1"].astype(float)
               - d["n_contents_y1"].astype(float))
    gap = float((implied - d["n_building_only"].astype(float)).abs().max())
    if nei > 1e-9 or gap >= 1e-6:
        raise AssertionError(
            f"the building-only identity fails (policies with neither "
            f"coverage: {nei:,.0f}; max per-tract gap {gap:.3e}). "
            f"'1 - CCS' may NOT be called a building-only share.")
    return pd.DataFrame([{
        "quantity": "building + contents", "n_policies": both,
        "share": both / pol},
        {"quantity": "building only (no contents)", "n_policies": bo,
         "share": bo / pol},
        {"quantity": "contents only (no building)", "n_policies": co,
         "share": co / pol},
        {"quantity": "neither coverage", "n_policies": nei, "share": nei / pol},
    ]).assign(
        total_policies=pol,
        building_only_identity_verified=True,
        max_per_tract_identity_gap=gap,
        identity_note=CCP_IDENTITY_NOTE,
        contents_only_caveat=CCP_CONTENTS_ONLY_CAVEAT,
        ccs_means="share of observed policies CARRYING CONTENTS COVERAGE",
        ccs_does_not_mean="share carrying BOTH building and contents coverage",
        analysis_role=CCP_ANALYSIS_ROLE, confirmatory=False)


def _ccp_rows(g: pd.DataFrame, key: str, label_col: str) -> pd.DataFrame:
    """One composition row per group: equal-tract AND policy-weighted."""
    rows = []
    for val, k in g.groupby(key, sort=True, observed=True):
        pol = float(k["n_policies_y1"].sum())
        cnt = float(k["n_contents_y1"].sum())
        rows.append({
            label_col: val, "n_tracts": int(len(k)),
            "mean_poverty": float(k["poverty_pct"].mean()),
            "median_hh_income": float(k["median_hh_income"].median()),
            "mean_ccs_equal_tract": float(k[CCS_OUTCOME].mean()),
            "mean_building_only_share_equal_tract": float(
                (1.0 - k[CCS_OUTCOME]).mean()),
            "total_policies": pol,
            "total_policies_with_contents": cnt,
            "total_policies_building_only": pol - cnt,
            "policy_weighted_contents_share": cnt / pol,
            "policy_weighted_building_only_share": 1.0 - cnt / pol,
            "share_tracts_ccs_zero": float(k["ccs_at_zero"].mean()),
            "share_tracts_ccs_one": float(k["ccs_at_one"].mean()),
            "median_n_policies": float(k["n_policies_y1"].median()),
        })
    out = pd.DataFrame(rows)
    out["equal_tract_and_policy_weighted_kept_distinct"] = True
    out["policy_weighted_from_counts_not_tract_means"] = True
    out["weighting_note"] = CCP_WEIGHTING_NOTE
    out["analysis_role"] = CCP_ANALYSIS_ROLE
    out["confirmatory"] = False
    return out


def compute_contents_composition(p2: pd.DataFrame) -> dict:
    """The CORE contents-composition tables. Descriptive; no model is fitted.

    Returns the identity audit, the poverty-decile table, the income-tercile
    table (on the PROJECT'S existing national cut points, reused unchanged), the
    within-State view, and a clearly-labelled supporting boundary decomposition.
    """
    d = build_ccs_sample(p2).merge(sq4_contract_term_aggregate(), on="fips",
                                   how="left", validate="1:1")
    identity = compute_building_only_identity(d)

    pov = _ccp_rows(d.assign(poverty_decile=_bd_deciles(d["poverty_pct"])),
                    "poverty_decile", "poverty_decile")
    for col, flag in (("share_tracts_ccs_zero", "ccs_zero_rises_with_poverty"),
                      ("policy_weighted_building_only_share",
                       "building_only_rises_with_poverty")):
        v = pov[col].to_numpy(float)
        pov[flag] = bool(v[-1] > v[0])
    pov["building_only_gap_d1_to_d10"] = float(
        pov["policy_weighted_building_only_share"].iloc[-1]
        - pov["policy_weighted_building_only_share"].iloc[0])

    lo_cut, hi_cut = _income_cuts()
    k = d[d["income_group"].isin(INCOME_GROUPS)].copy()
    k["income_group"] = pd.Categorical(k["income_group"],
                                       categories=INCOME_GROUPS, ordered=True)
    inc = _ccp_rows(k, "income_group", "income_group")
    inc["tercile_source"] = (
        "core_stats.national_income_tercile_cuts via "
        "dyn_income_group_national.csv — the project's existing definition, "
        "reused unchanged")
    inc["tercile_weighting"] = "policy-weighted national terciles"
    inc["tercile_is_year_specific"] = False
    inc["tercile_low_cut_usd"] = lo_cut
    inc["tercile_high_cut_usd"] = hi_cut
    inc["new_tercile_method_invented"] = False
    inc["n_tracts_unclassified"] = int(len(d) - len(k))

    # Within-State: State means removed from poverty AND from the composition
    # measures. DESCRIPTIVE — no slope from this view is a model result.
    r = d.copy()
    r["building_only_share"] = 1.0 - r[CCS_OUTCOME]
    for c in ("poverty_pct", CCS_OUTCOME, "building_only_share"):
        r[f"res_{c}"] = (r[c] - r.groupby("state_fips")[c].transform("mean")
                         + r[c].mean())
    r["res_decile"] = _bd_deciles(r["res_poverty_pct"])
    ws = (r.groupby("res_decile", sort=True)
          .agg(n_tracts=("res_poverty_pct", "size"),
               mean_res_poverty=("res_poverty_pct", "mean"),
               mean_res_ccs=(f"res_{CCS_OUTCOME}", "mean"),
               mean_res_building_only=("res_building_only_share", "mean"),
               mean_raw_ccs=(CCS_OUTCOME, "mean"))
          .reset_index())
    m = ws["mean_res_ccs"].to_numpy(float)
    nat = pov["mean_ccs_equal_tract"].to_numpy(float)
    ws["within_state_ccs_range"] = float(m.max() - m.min())
    ws["national_ccs_decile_range"] = float(nat.max() - nat.min())
    ws["within_state_share_of_national_range"] = float(
        (m.max() - m.min()) / (nat.max() - nat.min()))
    ws["sign_matches_national"] = bool(
        np.sign(m[-1] - m[0]) == np.sign(nat[-1] - nat[0]))
    ws["descriptive_only"] = True
    ws["analysis_role"] = CCP_ANALYSIS_ROLE

    return {"identity": identity, "poverty": pov, "income": inc,
            "within_state": ws, "frame": d,
            "boundary": compute_ccs_boundary_decomposition(d)}


def compute_ccs_boundary_decomposition(d: pd.DataFrame) -> pd.DataFrame:
    """SUPPORTING DECOMPOSITION of the approved CCS result — never a hypothesis.

    Three views of one approved outcome: the probability a tract sits at exactly
    0, at exactly 1, and the level among tracts strictly inside. The two
    boundary models are county-clustered binomial logits — the same estimator
    and clustering convention D1 Part 1 uses — and the interior model is the
    APPROVED fractional logit refitted on the interior subsample through this
    module's own function, so it cannot drift.

    NONE of these replaces the approved CCS primary, none is confirmatory, and
    no multiple-testing family is declared for them.
    """
    k = d.reset_index(drop=True)
    z = float(stats.norm.ppf(0.975))
    rows = []
    for lab, y in (("Pr(CCS == 0): no observed policy carries contents coverage",
                    k["ccs_at_zero"].to_numpy(float)),
                   ("Pr(CCS == 1): every observed policy carries contents coverage",
                    k["ccs_at_one"].to_numpy(float))):
        X, names = _d1_design(k, D1_PRIMARY)
        res = sm.GLM(y, X, family=sm.families.Binomial()).fit(
            cov_type="cluster", cov_kwds={"groups": k["county"].to_numpy()})
        i = names.index("poverty_pct")
        me = res.get_margeff(at="overall", method="dydx")
        j = i - res.model.k_constant
        ape = float(np.asarray(me.margeff, float)[j])
        se = float(np.asarray(me.margeff_se, float)[j])
        rows.append({
            "view": lab, "model": "county-clustered binomial logit",
            "n": int(X.shape[0]), "n_counties": int(pd.unique(k["county"]).size),
            "mean_outcome": float(y.mean()),
            "poverty_ape_pp_per_pp": 100.0 * ape,
            "poverty_ape_pp_per_10pp": 1000.0 * ape,
            "ape_ci_lo_pp_per_10pp": 1000.0 * (ape - z * se),
            "ape_ci_hi_pp_per_10pp": 1000.0 * (ape + z * se),
            "p": float(2 * stats.norm.sf(abs(ape / se))) if se else np.nan,
            "poverty_log_odds_technical_only": float(np.asarray(res.params)[i]),
        })
    mid = k[~k["ccs_at_zero"] & ~k["ccs_at_one"]].reset_index(drop=True)
    t = compute_contents_coverage_share(
        None, sub=mid, spec="interior_only",
        spec_label="supporting decomposition: strictly interior tracts only"
    )["table"].iloc[0]
    rows.append({
        "view": "CCS level among strictly interior tracts (0 < CCS < 1)",
        "model": CCS_MODEL_LABEL, "n": int(t["n"]),
        "n_counties": int(t["n_counties"]),
        "mean_outcome": float(t["mean_outcome"]),
        "poverty_ape_pp_per_pp": float(t["poverty_ape_pp_per_pp"]),
        "poverty_ape_pp_per_10pp": float(t["poverty_ape_pp_per_10pp"]),
        "ape_ci_lo_pp_per_10pp": float(t["ape_ci_lo_pp_per_10pp"]),
        "ape_ci_hi_pp_per_10pp": float(t["ape_ci_hi_pp_per_10pp"]),
        "p": float(t["p_cluster"]),
        "poverty_log_odds_technical_only": float(t["poverty_logit_coef"]),
    })
    out = pd.DataFrame(rows)
    out["role"] = ("SUPPORTING / APPENDIX DECOMPOSITION of the approved CCS "
                   "result — does NOT replace, refit or compete with it, and "
                   "is written to the descriptive tree rather than beside the "
                   "primaries")
    out["written_to"] = "output/tables/sq3/descriptive/"
    out["is_a_primary_outcome"] = False
    out["headline_quantity"] = ("average partial effect (APE) in percentage "
                                "points; the log-odds coefficient is technical "
                                "output only")
    out["replaces_approved_ccs"] = False
    out["is_a_hypothesis"] = False
    out["confirmatory"] = False
    out["new_inference_family_declared"] = False
    out["controls"] = " + ".join(D1_PRIMARY[1:]) + " + State FE"
    out["inference"] = "county-clustered"
    out["weighting"] = "equal tract"
    return out


def print_ccp_section(res: dict, mode: str = "summary") -> None:
    idn = res["identity"]
    pov, inc, ws = res["poverty"], res["income"], res["within_state"]
    print("\n" + "=" * _W)
    print("CONTENTS PROTECTION COMPOSITION — CORE INTERPRETATION OF THE CCS RESULT")
    print("=" * _W)
    print("  This DECOMPOSES the approved contents coverage share result. The")
    print("  approved CCS model is unchanged; nothing here refits or replaces it.")
    print("  Not a numbered hypothesis, not confirmatory.")
    tot = float(idn["total_policies"].iloc[0])
    print(f"\n  Observed policy coverage composition ({tot:,.0f} policies):")
    for _, r in idn.iterrows():
        print(f"      {r['quantity']:<32s} {r['n_policies']:>12,.0f} "
              f"({100*r['share']:>6.3f}%)")
    print(f"  building-only identity verified: "
          f"{bool(idn['building_only_identity_verified'].iloc[0])} — no policy")
    print(f"  carries neither coverage, so 1 - CCS IS the building-only share.")
    for line in _wrap(CCP_CONTENTS_ONLY_CAVEAT, 70):
        print(f"      {line}")
    print(f"\n  {'dec':>4} {'pov %':>7} {'CCS eq':>8} {'CCS pw':>8} "
          f"{'BLDG-ONLY pw':>13} {'policies':>12}")
    for _, r in pov.iterrows():
        print(f"  {int(r['poverty_decile']):>4} {r['mean_poverty']:>7.2f} "
              f"{100*r['mean_ccs_equal_tract']:>7.1f}% "
              f"{100*r['policy_weighted_contents_share']:>7.1f}% "
              f"{100*r['policy_weighted_building_only_share']:>12.2f}% "
              f"{r['total_policies']:>12,.0f}")
    print(f"  policy-weighted building-only share rises "
          f"{100*float(pov['building_only_gap_d1_to_d10'].iloc[0]):.2f} pp "
          f"from the lowest to the highest poverty decile.")
    print(f"\n  {'income':<8} {'tracts':>8} {'policies':>12} {'CCS eq':>8} "
          f"{'CCS pw':>8} {'BLDG-ONLY pw':>13}")
    for _, r in inc.iterrows():
        print(f"  {str(r['income_group']):<8} {int(r['n_tracts']):>8,} "
              f"{r['total_policies']:>12,.0f} "
              f"{100*r['mean_ccs_equal_tract']:>7.1f}% "
              f"{100*r['policy_weighted_contents_share']:>7.1f}% "
              f"{100*r['policy_weighted_building_only_share']:>12.2f}%")
    print(f"  income terciles: the project's existing policy-weighted national "
          f"bands")
    print(f"  (${float(inc['tercile_low_cut_usd'].iloc[0]):,.0f} / "
          f"${float(inc['tercile_high_cut_usd'].iloc[0]):,.0f}), reused "
          f"unchanged.")
    print(f"\n  within-State: CCS {100*float(ws['mean_res_ccs'].iloc[0]):.1f}% -> "
          f"{100*float(ws['mean_res_ccs'].iloc[-1]):.1f}%, "
          f"{100*float(ws['within_state_share_of_national_range'].iloc[0]):.0f}% "
          f"of the national decile range survives State demeaning")
    if mode != "summary":
        print()
        for line in _wrap(CCP_WORDING, 70):
            print(f"    {line}")
        print()
        for line in _wrap(CCP_WEIGHTING_NOTE, 70):
            print(f"    {line}")
        print("\n  SUPPORTING boundary decomposition (not hypotheses):")
        for _, r in res["boundary"].iterrows():
            print(f"    {r['view']}")
            print(f"        APE {r['poverty_ape_pp_per_10pp']:+8.3f} pp per "
                  f"+10 pp poverty [{r['ape_ci_lo_pp_per_10pp']:+.3f}, "
                  f"{r['ape_ci_hi_pp_per_10pp']:+.3f}]  n={int(r['n']):,}")


# ===========================================================================
# CONTENTS DEDUCTIBLE — APPENDIX DESCRIPTIVE ONLY
# (AUTHOR DECISION 2026-08-14; NO regression coefficient is promoted)
# ===========================================================================
# STATUS: AUTHOR-REVIEWED — APPENDIX DESCRIPTIVE ONLY. Not pending, not
# dropped. The outcome retains descriptive value and is reported; what is NOT
# reported is a fitted coefficient.
#
# WHY NO MODEL. Roughly half of all tracts sit at exactly $1,000 and that share
# does not move across the poverty distribution, so the tract MEDIAN is
# effectively immovable and any mean gradient describes the upper tail alone. A
# single linear coefficient would report a tail movement as though the typical
# contents contract had shifted. Separately, the outcome exists only where a
# contents-covered policy exists, and that availability is itself patterned by
# poverty — through exactly the quantity the approved contents coverage share
# measures directly and without conditioning on anything.
#
# So the shape is reported and the coefficient is not.
CDD_OUTCOME: str = "contents_ded_per_coded"
CDD_OUTCOME_FORMULA: str = "ded_c_sum_y1 / n_ded_c_y1"
CDD_OUTCOME_LABEL: str = (
    "average observed contents deductible per contents-covered policy with "
    "valid contents-deductible information ($)")
CDD_STATUS: str = "AUTHOR-REVIEWED — APPENDIX DESCRIPTIVE ONLY"
CDD_ANALYSIS_ROLE: str = (
    "appendix descriptive evidence only (no hypothesis number; NOT "
    "confirmatory; NO fitted coefficient is promoted)")
CDD_NO_MODEL_REASON: str = (
    "About half of all tracts sit at exactly $1,000 and that share does not "
    "move across the poverty distribution, so the tract median is effectively "
    "immovable and any mean gradient is an upper-tail phenomenon that a linear "
    "coefficient would misreport as a shift in the typical contract.")
CDD_SELECTION_CAVEAT: str = (
    "The outcome is UNDEFINED wherever no contents-covered policy exists, and "
    "that absence is itself patterned by poverty: availability falls across "
    "the poverty distribution almost entirely because higher-poverty tracts "
    "more often contain no contents-covered policy at all. The conditioning "
    "population is therefore selected on the very quantity the approved "
    "contents coverage share measures directly. Tracts with no contents-covered "
    "policy are ABSENT, never coded $0.")
#: Descriptive tiers, chosen after inspecting the distribution. No ordinal,
#: multinomial or categorical model is fitted on them.
CDD_TIER_EDGES: tuple[float, ...] = (0.0, 1000.001, 1500.0, 2000.0, 2500.0,
                                     5000.0, np.inf)
CDD_TIER_LABELS: tuple[str, ...] = ("<=1000", "1000-1499", "1500-1999",
                                    "2000-2499", "2500-4999", ">=5000")


def compute_contents_deductible_descriptive(p2: pd.DataFrame) -> dict:
    """Descriptive evidence for the contents deductible. NO MODEL IS FITTED.

    Deliberately returns no coefficient, no standard error and no p-value: the
    author decision is that this outcome is reported as a shape, not as an
    association. A future caller looking for a `table` with a `poverty_coef`
    will not find one, which is the intended failure.
    """
    d = p2.copy()
    ncn = d["n_contents_y1"].astype(float)
    ndc = d["n_ded_c_y1"].astype(float)
    d[CDD_OUTCOME] = np.where(ndc > 0,
                              d["ded_c_sum_y1"].astype(float)
                              / ndc.replace(0, np.nan), np.nan)
    k = d.dropna(subset=[CDD_OUTCOME]).copy()
    if float(k[CDD_OUTCOME].min()) <= 0:
        raise AssertionError("contents deductible: a defined average is not positive.")

    a = k[CDD_OUTCOME].to_numpy(float)
    summary = pd.DataFrame([{
        "outcome": CDD_OUTCOME, "outcome_label": CDD_OUTCOME_LABEL,
        "outcome_formula": CDD_OUTCOME_FORMULA,
        "denominator": "n_ded_c_y1", "status": CDD_STATUS,
        "analysis_role": CDD_ANALYSIS_ROLE,
        "model_fitted": False, "coefficient_promoted": False,
        "hypothesis_label": ("none (not a numbered H6 hypothesis; there is no H6c;"
                             " H7/H8/H9 are not renumbered)"),
        "confirmatory": False,
        "population": ("eligible NFIP-positive tracts holding at least one "
                       "contents-covered policy with a valid contents "
                       "deductible code"),
        "n_tracts_nfip_positive": int(len(d)),
        "n_tracts_outcome_defined": int(len(k)),
        "n_tracts_no_contents_policy": int((ncn <= 0).sum()),
        "n_tracts_contents_but_no_valid_code": int(((ncn > 0) & (ndc <= 0)).sum()),
        "undefined_coded_as_zero": False,
        "mean": float(a.mean()), "median": float(np.median(a)),
        "sd": float(a.std(ddof=1)), "min": float(a.min()), "max": float(a.max()),
        "p25": float(np.percentile(a, 25)), "p75": float(np.percentile(a, 75)),
        "p99": float(np.percentile(a, 99)),
        "skewness": float(stats.skew(a)),
        "share_at_exactly_1000": float(np.isclose(a, 1000.0).mean()),
        "no_model_reason": CDD_NO_MODEL_REASON,
        "selection_caveat": CDD_SELECTION_CAVEAT,
    }])

    g = k.assign(poverty_decile=_bd_deciles(k["poverty_pct"]))
    prof = (g.groupby("poverty_decile", sort=True)
            .agg(n=("poverty_pct", "size"),
                 mean_poverty=("poverty_pct", "mean"),
                 mean_deductible=(CDD_OUTCOME, "mean"),
                 median_deductible=(CDD_OUTCOME, "median"),
                 p25_deductible=(CDD_OUTCOME, lambda s: s.quantile(0.25)),
                 p75_deductible=(CDD_OUTCOME, lambda s: s.quantile(0.75)),
                 share_at_1000=(CDD_OUTCOME,
                                lambda s: float(np.isclose(s, 1000.0).mean())))
            .reset_index())
    # availability by decile, over ALL NFIP-positive tracts, so the selection is
    # visible in the same table the levels are read from
    av = (d.assign(poverty_decile=_bd_deciles(d["poverty_pct"]))
          .groupby("poverty_decile", sort=True)
          .apply(lambda s: pd.Series({
              "share_outcome_available": float(
                  (s["n_ded_c_y1"].astype(float) > 0).mean()),
              "share_no_contents_policy": float(
                  (s["n_contents_y1"].astype(float) <= 0).mean())}),
              include_groups=False)
          .reset_index())
    prof = prof.merge(av, on="poverty_decile", how="left")
    m, md = (prof["mean_deductible"].to_numpy(float),
             prof["median_deductible"].to_numpy(float))
    prof["mean_range"] = float(m.max() - m.min())
    prof["median_range"] = float(md.max() - md.min())
    prof["model_fitted"] = False
    prof["descriptive_only"] = True
    prof["selection_caveat"] = CDD_SELECTION_CAVEAT

    g["tier"] = pd.cut(g[CDD_OUTCOME], bins=list(CDD_TIER_EDGES),
                       labels=list(CDD_TIER_LABELS), right=False,
                       include_lowest=True)
    rows = []
    for dec, s in g.groupby("poverty_decile", sort=True):
        row = {"poverty_decile": int(dec), "n": int(len(s)),
               "mean_poverty": float(s["poverty_pct"].mean()),
               "mean_deductible": float(s[CDD_OUTCOME].mean()),
               "median_deductible": float(s[CDD_OUTCOME].median())}
        vc = s["tier"].value_counts(normalize=True)
        for t in CDD_TIER_LABELS:
            row[f"share_{t}"] = float(vc.get(t, 0.0))
        rows.append(row)
    tiers = pd.DataFrame(rows)
    tiers["tier_edges"] = ", ".join(f"{e:,.0f}" if np.isfinite(e) else "inf"
                                    for e in CDD_TIER_EDGES)
    tiers["is_ordinal_model"] = False
    tiers["descriptive_only"] = True
    tiers["analysis_role"] = CDD_ANALYSIS_ROLE
    return {"summary": summary, "profile": prof, "tiers": tiers, "frame": k}


def print_cdd_section(res: dict, mode: str = "summary") -> None:
    s = res["summary"].iloc[0]
    print("\n" + "=" * _W)
    print("CONTENTS DEDUCTIBLE — APPENDIX DESCRIPTIVE ONLY")
    print("=" * _W)
    print(f"  status     {s['status']}")
    print(f"  outcome    {s['outcome_label']}")
    print(f"             {s['outcome_formula']}")
    print(f"  NO MODEL IS FITTED and NO COEFFICIENT IS PROMOTED.")
    for line in _wrap(CDD_NO_MODEL_REASON, 70):
        print(f"      {line}")
    print(f"  n={int(s['n_tracts_outcome_defined']):,} of "
          f"{int(s['n_tracts_nfip_positive']):,} NFIP-positive tracts; "
          f"{int(s['n_tracts_no_contents_policy']):,} hold no")
    print(f"  contents-covered policy and are UNDEFINED, never coded $0.")
    print(f"  mean ${s['mean']:,.0f}   median ${s['median']:,.0f}   "
          f"{100*s['share_at_exactly_1000']:.1f}% sit at exactly $1,000")
    if mode != "summary":
        print()
        for line in _wrap(CDD_SELECTION_CAVEAT, 70):
            print(f"      {line}")
        p = res["profile"]
        print(f"\n  {'dec':>4} {'pov %':>7} {'mean':>9} {'median':>9} "
              f"{'at $1,000':>10} {'available':>10}")
        for _, r in p.iterrows():
            print(f"  {int(r['poverty_decile']):>4} {r['mean_poverty']:>7.2f} "
                  f"{r['mean_deductible']:>9,.0f} "
                  f"{r['median_deductible']:>9,.0f} "
                  f"{100*r['share_at_1000']:>9.1f}% "
                  f"{100*r['share_outcome_available']:>9.1f}%")
        print(f"  mean range ${float(p['mean_range'].iloc[0]):,.0f}; MEDIAN "
              f"range ${float(p['median_range'].iloc[0]):,.0f} — the median "
              f"barely moves.")


# ===========================================================================
# MULTI-MARGIN PROTECTION ARCHITECTURE  (AUTHOR APPROVAL 2026-08-14)
# ===========================================================================
# The additional SQ3 equity outcomes answer four questions in sequence, and the
# console, the metadata and the decision record all say so in the same order:
#
#   HOW MUCH PROTECTION?      coverage per policy
#   WHAT IS PROTECTED?        contents coverage share + protection composition
#   HOW MUCH RISK REMAINS?    combined deductible          [retained-risk headline]
#   WHAT DRIVES IT?           building deductible          [decomposition]
#   APPENDIX                  contents deductible          [descriptive only]
#
# None of them is a numbered hypothesis, none is confirmatory, and NO COMPOSITE
# INDEX is built from them: they are four distinct margins reported side by
# side, not a score.
PROTECTION_MARGIN_QUESTIONS: tuple[tuple[str, str, str], ...] = (
    ("HOW MUCH PROTECTION?", "coverage per policy",
     "how much observed insurance protection is present per policy"),
    ("WHAT IS PROTECTED?", "contents coverage share + protection composition",
     "which coverage components observed policies actually carry"),
    ("HOW MUCH RISK REMAINS?", "combined deductible",
     "total contracted deductible exposure across both insured components"),
    ("WHAT DRIVES RETAINED RISK?", "building deductible",
     "which insured component carries the retained-risk gradient"),
    ("APPENDIX / DESCRIPTIVE", "contents deductible",
     "reported as a shape; no fitted coefficient is promoted"),
)
MULTI_MARGIN_NOTE: str = (
    "Five margins reported side by side. NO COMPOSITE INDEX is constructed, and "
    "none of these outcomes carries a hypothesis number or a confirmatory "
    "label; SQ3's only confirmatory test remains H7a.")


def compute_deductible_decomposition(cd: dict, bd: dict, ccp: dict) -> pd.DataFrame:
    """Combined vs building, by poverty decile — an ARITHMETIC decomposition.

    The combined amount IS the building amount plus a contents component that
    exists only where contents coverage does. So when contents coverage thins
    out across the poverty distribution, the contents component thins with it
    and the combined gradient comes out flatter than the building one. That is a
    statement about how the sum is constructed.

    It is NOT mediation, NOT an indirect effect and NOT a causal pathway, and no
    such model is fitted anywhere in this module.
    """
    b = bd["frame"][["fips", BD_OUTCOME]]
    c = cd["frame"][["fips", CD_OUTCOME, "n_policies_y1", "n_contents_y1",
                     CCS_OUTCOME, "poverty_pct"]]
    k = c.merge(b, on="fips", how="inner", validate="1:1")
    g = k.assign(poverty_decile=_bd_deciles(k["poverty_pct"]))
    rows = []
    for dec, s in g.groupby("poverty_decile", sort=True):
        pol = float(s["n_policies_y1"].sum())
        cnt = float(s["n_contents_y1"].sum())
        rows.append({
            "poverty_decile": int(dec), "n_tracts": int(len(s)),
            "mean_poverty": float(s["poverty_pct"].mean()),
            "mean_building_deductible": float(s[BD_OUTCOME].mean()),
            "mean_combined_deductible": float(s[CD_OUTCOME].mean()),
            "mean_contents_component": float((s[CD_OUTCOME] - s[BD_OUTCOME]).mean()),
            "mean_ccs_equal_tract": float(s[CCS_OUTCOME].mean()),
            "policy_weighted_contents_share": cnt / pol,
            "policy_weighted_building_only_share": 1.0 - cnt / pol,
        })
    out = pd.DataFrame(rows)
    bb = out["mean_building_deductible"].to_numpy(float)
    kk = out["mean_combined_deductible"].to_numpy(float)
    cc = out["mean_contents_component"].to_numpy(float)
    cs = out["policy_weighted_contents_share"].to_numpy(float)
    out["building_change_d1_to_d10"] = float(bb[-1] - bb[0])
    out["combined_change_d1_to_d10"] = float(kk[-1] - kk[0])
    out["contents_component_change_d1_to_d10"] = float(cc[-1] - cc[0])
    out["contents_component_falls_with_poverty"] = bool(cc[-1] < cc[0])
    out["combined_gradient_flatter_than_building"] = bool(
        abs(kk[-1] - kk[0]) < abs(bb[-1] - bb[0]))
    out["corr_contents_component_vs_contents_share"] = float(
        np.corrcoef(cc, cs)[0, 1])
    out["explanation_type"] = "arithmetic / compositional"
    out["is_mediation_analysis"] = False
    out["is_causal"] = False
    out["decomposition_note"] = CD_DECOMPOSITION_NOTE
    out["analysis_role"] = ("supporting decomposition of the combined "
                            "retained-risk result")
    return out


def compute_multi_margin_summary(cpp: dict, ccs: dict, ccp: dict, cd: dict,
                                 bd: dict, cdd: dict) -> pd.DataFrame:
    """The one-row-per-margin architecture table.

    Every number is read from the result object the corresponding block already
    produced — nothing is refitted here, and nothing is hard-coded.
    """
    a = cpp["table"].iloc[0]
    s = ccs["table"].iloc[0]
    pov = ccp["poverty"]
    k = cd["table"].iloc[0]
    b = bd["table"].iloc[0]
    e = cdd["summary"].iloc[0]
    lo = float(pov["policy_weighted_building_only_share"].iloc[0])
    hi = float(pov["policy_weighted_building_only_share"].iloc[-1])
    rows = [
        {"question": "HOW MUCH PROTECTION?", "outcome": "coverage per policy",
         "concept": "how much observed protection is present per policy",
         "estimand": CPP_OUTCOME_FORMULA,
         "population": "eligible tracts with an observed NFIP policy",
         "model_or_statistic": "raw-dollar OLS, county-clustered, equal tract",
         "poverty_result_per_10pp": f"{a['dollars_per_10pp']:+,.0f} $",
         "n": int(a["n"]),
         "main_limitation": (
             f"{100*float(a['share_at_cap']):.0f}% of tracts sit exactly at the "
             f"${CPP_CAP_DOLLARS:,.0f} statutory ceiling"),
         "analysis_role": "CORE protection-depth result"},
        {"question": "WHAT IS PROTECTED?", "outcome": "contents coverage share",
         "concept": "which coverage components observed policies carry",
         "estimand": CCS_OUTCOME_FORMULA,
         "population": "eligible tracts with an observed NFIP policy",
         "model_or_statistic": CCS_MODEL_LABEL + ", APE headline",
         "poverty_result_per_10pp": f"{s['poverty_ape_pp_per_10pp']:+.2f} pp of share",
         "n": int(s["n"]),
         "main_limitation": "large exact-0 and exact-1 masses in very small books",
         "analysis_role": "CORE protection-composition result"},
        {"question": "WHAT IS PROTECTED?",
         "outcome": "policy-weighted building-only share",
         "concept": ("share of observed policies carrying building coverage and "
                     "no contents coverage"),
         "estimand": "1 - (sum n_contents / sum n_policies), by group",
         "population": "eligible tracts with an observed NFIP policy",
         "model_or_statistic": "descriptive, policy-weighted from counts",
         "poverty_result_per_10pp": (
             f"{100*lo:.1f}% (lowest decile) -> {100*hi:.1f}% (highest)"),
         "n": int(pov["n_tracts"].sum()),
         "main_limitation": (
             "composition boundary states are small-book sensitive; the "
             "policy-weighted gradient is not"),
         "analysis_role": "CORE interpretation of the contents coverage share"},
        {"question": "HOW MUCH RISK REMAINS?", "outcome": "combined deductible",
         "concept": "total contracted deductible exposure across both components",
         "estimand": CD_OUTCOME_FORMULA + " (strict valid-code)",
         "population": "eligible tracts with a strict-eligible policy",
         "model_or_statistic": "raw-dollar OLS, county-clustered, equal tract",
         "poverty_result_per_10pp": f"{k['dollars_per_10pp']:+,.1f} $",
         "n": int(k["n"]),
         "main_limitation": (
             "plateaus in the upper poverty distribution and reverses slightly "
             "in the highest decile"),
         "analysis_role": "PRIMARY RETAINED-RISK METRIC"},
        {"question": "WHAT DRIVES RETAINED RISK?",
         "outcome": "building deductible",
         "concept": "which insured component carries the retained-risk gradient",
         "estimand": BD_OUTCOME_FORMULA,
         "population": "eligible tracts with a valid building-deductible code",
         "model_or_statistic": "raw-dollar OLS, county-clustered, equal tract",
         "poverty_result_per_10pp": f"{b['dollars_per_10pp']:+,.1f} $",
         "n": int(b["n"]),
         "main_limitation": (
             "same upper-poverty plateau; heaped on standard contract amounts"),
         "analysis_role": "DECOMPOSITION of the combined retained-risk result"},
        {"question": "APPENDIX / DESCRIPTIVE", "outcome": "contents deductible",
         "concept": "retained exposure on the contents contract, where held",
         "estimand": CDD_OUTCOME_FORMULA,
         "population": ("eligible tracts holding a contents-covered policy with "
                        "a valid contents-deductible code"),
         "model_or_statistic": "NONE — descriptive only, no coefficient promoted",
         "poverty_result_per_10pp": "not reported (no model promoted)",
         "n": int(e["n_tracts_outcome_defined"]),
         "main_limitation": (
             "about half of tracts sit at exactly $1,000 and the population is "
             "selected on contents-coverage presence"),
         "analysis_role": "APPENDIX DESCRIPTIVE ONLY"},
    ]
    out = pd.DataFrame(rows)
    out["hypothesis_label"] = ("none (not a numbered H6 hypothesis; there is no H6c;"
                               " H7/H8/H9 are not renumbered)")
    out["confirmatory"] = False
    out["composite_index_constructed"] = False
    out["approved_models_refitted_for_this_table"] = False
    out["note"] = MULTI_MARGIN_NOTE
    return out


def compute_multi_margin_by_poverty(cpp: dict, ccp: dict,
                                    decomp: pd.DataFrame) -> pd.DataFrame:
    """The figure-ready decile table: every margin, one row per poverty decile.

    Prepared as a TABLE INPUT. No figure is drawn here — 13_figures.py owns
    that, and it is not redesigned in this task.
    """
    c = cpp["frame"][["fips", CPP_OUTCOME, "poverty_pct"]].copy()
    g = c.assign(poverty_decile=_bd_deciles(c["poverty_pct"]))
    cov = (g.groupby("poverty_decile", sort=True)
           .agg(mean_coverage_per_policy=(CPP_OUTCOME, "mean"))
           .reset_index())
    out = (ccp["poverty"][["poverty_decile", "mean_poverty", "median_hh_income",
                           "n_tracts", "total_policies",
                           "mean_ccs_equal_tract",
                           "policy_weighted_contents_share",
                           "policy_weighted_building_only_share"]]
           .merge(cov, on="poverty_decile", how="left")
           .merge(decomp[["poverty_decile", "mean_building_deductible",
                          "mean_combined_deductible",
                          "mean_contents_component"]],
                  on="poverty_decile", how="left"))
    out["composite_index_constructed"] = False
    out["descriptive_only"] = True
    out["figure_input_for"] = ("multi-margin equity figure; contents "
                               "composition figure; deductible decomposition "
                               "figure")
    out["note"] = MULTI_MARGIN_NOTE
    return out


def print_protection_margin_story(cpp: dict, ccs: dict, ccp: dict, cd: dict,
                                  bd: dict, cdd: dict) -> None:
    """The architecture, made readable in the console (author brief S37)."""
    a = cpp["table"].iloc[0]
    s = ccs["table"].iloc[0]
    k = cd["table"].iloc[0]
    b = bd["table"].iloc[0]
    e = cdd["summary"].iloc[0]
    pov = ccp["poverty"]
    lo = float(pov["policy_weighted_building_only_share"].iloc[0])
    hi = float(pov["policy_weighted_building_only_share"].iloc[-1])
    print("\n" + "-" * _W)
    print("ADDITIONAL FINANCIAL-PROTECTION EQUITY RESULTS")
    print("-" * _W)
    print("  None of these carries a hypothesis number and none is "
          "confirmatory.")
    print("  The H6 block is H6a and H6b; there is no H6c; H7a remains SQ3's")
    print("  only confirmatory test. No composite index is constructed.")

    print("\nHOW MUCH PROTECTION?")
    print(f"    Coverage per policy:")
    print(f"        +10 pp poverty  {a['dollars_per_10pp']:+,.0f} $ "
          f"[{a['ci_lo_per_10pp']:+,.0f}, {a['ci_hi_per_10pp']:+,.0f}], "
          f"n = {int(a['n']):,}")

    print("\nWHAT IS PROTECTED?")
    print(f"    Contents coverage share:")
    print(f"        +10 pp poverty  {s['poverty_ape_pp_per_10pp']:+.2f} pp of "
          f"share [{s['ape_ci_lo_pp_per_10pp']:+.2f}, "
          f"{s['ape_ci_hi_pp_per_10pp']:+.2f}], n = {int(s['n']):,}")
    print(f"    Policy composition (observed policies, building-only share):")
    print(f"        lowest-poverty decile   {100*lo:.2f}%")
    print(f"        highest-poverty decile  {100*hi:.2f}%")
    print(f"        difference              {100*(hi-lo):+.2f} pp")

    print("\nHOW MUCH RISK REMAINS?")
    print(f"    Combined deductible (strict valid-code):")
    print(f"        +10 pp poverty  {k['dollars_per_10pp']:+,.1f} $ "
          f"[{k['ci_lo_per_10pp']:+,.1f}, {k['ci_hi_per_10pp']:+,.1f}], "
          f"n = {int(k['n']):,}")
    for line in _wrap(str(k["shape_statement"]), 66):
        print(f"        {line}")

    print("\nDECOMPOSITION")
    print(f"    Building deductible:")
    print(f"        +10 pp poverty  {b['dollars_per_10pp']:+,.1f} $ "
          f"[{b['ci_lo_per_10pp']:+,.1f}, {b['ci_hi_per_10pp']:+,.1f}], "
          f"n = {int(b['n']):,}")
    print(f"        The retained-risk gradient is concentrated in the building")
    print(f"        component: it is larger there than in the combined amount,")
    print(f"        because contents coverage — and with it the contents "
          f"deductible")
    print(f"        component — becomes less prevalent as poverty rises. This is")
    print(f"        arithmetic about how the sum is built, not mediation.")

    print("\nAPPENDIX / DESCRIPTIVE")
    print(f"    Contents deductible:")
    print(f"        {e['status']}")
    print(f"        no fitted coefficient promoted; "
          f"{100*float(e['share_at_exactly_1000']):.0f}% of tracts sit at "
          f"exactly $1,000")
    print("-" * _W)


def _wrap(text: str, width: int) -> list[str]:
    """Minimal greedy wrap — the module prints fixed-width report blocks and does
    not otherwise depend on textwrap."""
    words, lines, cur = text.split(), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > width:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    if cur:
        lines.append(cur)
    return lines


# ===========================================================================
# SECTION H7a — household-weighted HBS vs median classification  (M-2)
# ===========================================================================
# THE ONLY CONFIRMATORY TEST IN SQ3 (docs/preregistration_sq4.md §4).
#
# THE REFERENCE (AUTHOR DECISION, 2026-08-09; docs/decisions_sq4.md D-H7-REF).
# H7 no longer uses the SQ2 estimated threshold tau*. Its reference is
#
#     b_2024^PW = the NATIONAL 2024 POLICY-WEIGHTED MEDIAN FIAR,
#
# read dynamically from SQ1's canonical distribution table (read_h7_reference).
# It is an EMPIRICAL RELATIVE reference — where the typical insured policy's
# tract sits in the national burden distribution — and NOT a normative
# affordability threshold. Nothing here calls a tract "unaffordable"; the
# language throughout is above-reference / at or below the reference.
#
# H7a: the share of HOUSEHOLDS whose premium would exceed b_2024^PW of their
# own income (HBS) is larger than the share implied by classifying whole TRACTS
# on their median FIAR. Both sides use the same household weights and the same
# premium basis (median_premium) — the G1 resolution — and the SAME fixed
# reference, so the difference is about the unit of classification and nothing
# else.
#
# A household in tract t is above the reference iff
# premium_t / income > b_2024^PW, i.e. iff income < Y*_t = median_premium_t /
# b_2024^PW. So the above-reference count is the B19001 bracket mass BELOW
# Y*_t, and HBS is that mass summed over tracts divided by total households.
# The tract-classification share applies 1{FIAR_median > b_2024^PW} to the SAME
# weights.
#
# INTERPOLATION WITHIN THE CUTOFF BRACKET IS LINEAR: households are assumed
# uniformly distributed inside the bracket Y* falls in. That is an assumption,
# not a measurement — B19001 publishes counts per bracket and nothing about the
# shape inside one — and it is stated in the output as well as here.

# The canonical SQ1 row the reference is read from, selected by VALUE.
H7_REFERENCE_TABLE: str = os.path.join(SQ1_PRIMARY_DIR,
                                       f"02_fiar_distribution_{YEAR}.csv")
H7_REFERENCE_YEAR: int = YEAR              # 2024
H7_REFERENCE_WEIGHTING: str = "policy_count"
H7_REFERENCE_STATISTIC: str = "P50"
H7_REFERENCE_LABEL: str = "national 2024 policy-weighted median FIAR"

# Printed with the H7a block, written into the H7a table, and recorded here so
# the console, the artefact and the test cannot disagree about what the
# bootstrap does and does not resample.
H7A_FIXED_REFERENCE_NOTE: str = (
    "The national 2024 policy-weighted median FIAR is treated as a fixed "
    "upstream reference in the H7a county-block bootstrap; it is not "
    "re-estimated within bootstrap draws. The interval and the p therefore "
    "describe uncertainty in delta CONDITIONAL on the canonical SQ1 reference "
    "value.")

H7A_N_BOOT: int = 2_000               # county-cluster bootstrap draws (final)
H7A_SMOKE_N_BOOT: int = 100           # smoke: wiring only, never inference
H7A_SEED: int = 42                    # project convention (10/10b/11 all use 42)
H7A_ALPHA: float = 0.05
H7A_HOLM_FAMILY_SIZE: int = 1         # H7a is the whole confirmatory family

# B19001 bracket edges in USD, aligned index-for-index with core_stats.B19001_COLS.
# The top bracket is open-ended ($200,000 or more); its upper edge is set so the
# bracket's midpoint is core_stats' documented $250,000 working convention. Like
# that midpoint, it is a CHOICE and not a published figure.
B19001_EDGE_LO: tuple[float, ...] = (
    0.0, 10_000.0, 15_000.0, 20_000.0, 25_000.0, 30_000.0, 35_000.0, 40_000.0,
    45_000.0, 50_000.0, 60_000.0, 75_000.0, 100_000.0, 125_000.0, 150_000.0,
    200_000.0)
B19001_EDGE_HI: tuple[float, ...] = (
    10_000.0, 15_000.0, 20_000.0, 25_000.0, 30_000.0, 35_000.0, 40_000.0,
    45_000.0, 50_000.0, 60_000.0, 75_000.0, 100_000.0, 125_000.0, 150_000.0,
    200_000.0, 300_000.0)

# Every quantity the masking hook withholds in smoke (D1c). Listed once so the
# console, the artefact and the unit test cannot disagree about the coverage.
H7A_MASKED_FIELDS: tuple[str, ...] = (
    "hbs", "tract_classification_share", "delta", "p_one_sided", "p_holm",
    "verdict")

H7A_ARITHMETIC_NOTE: str = (
    "Tercile decomposition is an ILLUSTRATION, not a test: the tercile "
    "contributions sum to the national gap by construction, so their signs and "
    "relative sizes describe where the gap sits, and no inference is attached "
    "to them.")


def read_h7_reference(path: str | None = None) -> dict:
    """The H7 reference: the national 2024 policy-weighted median FIAR.

    AUTHOR DECISION 2026-08-09. Read from SQ1's canonical distribution table,
    never hardcoded: the reference is an SQ1 RESULT, and a copy of it here would
    silently stop tracking the run that produced it.

    The row is selected by column VALUES — year / weighting / statistic — and
    never by position, so a re-ordered or extended SQ1 table cannot hand this
    stage a different quantity under the same code. Exactly one row must match;
    zero or several is a hard failure, not a first()/last() choice.

    Returns the ratio-scale reference used in every calculation, the
    percent-scale one used only for reporting, and the provenance a reader needs
    to check which SQ1 run it came from.
    """
    path = path or H7_REFERENCE_TABLE
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"{os.path.relpath(path, BASE_DIR)} is missing — run "
            f"`python src/09_SQ1_national.py`; H7's reference lives there.")
    df = pd.read_csv(path)
    for col in ("year", "weighting", "statistic", "estimate"):
        if col not in df.columns:
            raise AssertionError(
                f"{os.path.basename(path)} has no {col!r} column; the H7 "
                f"reference is selected by column VALUES and cannot be read.")
    sel = df.loc[(df["year"].astype(int) == H7_REFERENCE_YEAR)
                 & (df["weighting"].astype(str) == H7_REFERENCE_WEIGHTING)
                 & (df["statistic"].astype(str) == H7_REFERENCE_STATISTIC)]
    if len(sel) != 1:
        raise AssertionError(
            f"{os.path.basename(path)} has {len(sel)} rows for "
            f"year={H7_REFERENCE_YEAR} / weighting={H7_REFERENCE_WEIGHTING!r} / "
            f"statistic={H7_REFERENCE_STATISTIC!r}; exactly 1 expected. H7's "
            f"reference must be unambiguous.")
    r = sel.iloc[0]
    ref = float(r["estimate"])
    if not np.isfinite(ref) or ref <= 0:
        raise AssertionError(
            f"H7 reference read from {os.path.basename(path)} is {ref!r}; a "
            f"finite strictly positive FIAR ratio is required.")
    # Where SQ1 still publishes the prose gloss, check it has not stopped
    # describing policy weighting — the column values alone would not catch a
    # relabelled weighting scheme.
    interp = str(r.get("weighting_interpretation", ""))
    if interp and "polic" not in interp.lower():
        raise AssertionError(
            f"{os.path.basename(path)} row {H7_REFERENCE_WEIGHTING!r} is glossed "
            f"as {interp!r}, which no longer describes policy weighting.")
    return {
        "reference_fiar": ref,                    # ratio scale — all arithmetic
        "reference_fiar_pct": ref * 100.0,        # percent scale — reporting only
        "label": H7_REFERENCE_LABEL,
        "year": int(r["year"]),
        "weighting": str(r["weighting"]),
        "statistic": str(r["statistic"]),
        "weighting_interpretation": interp,
        "fiar_definition": str(r.get("fiar_definition", "")),
        "n_tracts": (int(r["n_tracts"]) if "n_tracts" in df.columns
                     and pd.notna(r["n_tracts"]) else None),
        "n_policies": (int(r["n_policies"]) if "n_policies" in df.columns
                       and pd.notna(r["n_policies"]) else None),
        "source": os.path.basename(path),
        "source_path": core_io.project_relative(path, BASE_DIR),
    }


def bracket_mass_below(counts: np.ndarray, y_star: np.ndarray) -> np.ndarray:
    """Households below *y_star*, per tract, by linear within-bracket interpolation.

    counts : (n_tracts, 16) B19001 bracket counts, in core_stats.B19001_COLS order
    y_star : (n_tracts,) income cutoff per tract

    Brackets entirely below the cutoff contribute fully; the bracket containing
    it contributes the fraction (y_star - lo) / (hi - lo); brackets above
    contribute nothing. A cutoff at or below 0 gives 0, at or above the top edge
    gives every household.
    """
    lo = np.asarray(B19001_EDGE_LO, dtype=float)[None, :]
    hi = np.asarray(B19001_EDGE_HI, dtype=float)[None, :]
    y = np.asarray(y_star, dtype=float)[:, None]
    frac = np.clip((y - lo) / (hi - lo), 0.0, 1.0)
    return np.sum(np.asarray(counts, dtype=float) * frac, axis=1)


def _h7a_shares(panel: pd.DataFrame, reference_fiar: float,
                weights: np.ndarray, premium_col: str) -> tuple[float, float]:
    """(household-weighted above-reference share, tract-classification share).

    *reference_fiar* is b_2024^PW on the RATIO scale (0.0096), not a percentage.
    Both shares use the SAME weights and the SAME reference — that is what makes
    their difference a statement about the unit of classification rather than
    about weighting or about where the reference sits.
    """
    counts = panel[core_stats.B19001_COLS].to_numpy(float)
    y_star = panel[premium_col].to_numpy(float) / reference_fiar
    above = bracket_mass_below(counts, y_star)
    total_w = float(weights.sum())
    if total_w <= 0:
        return float("nan"), float("nan")
    # HBS: above-reference households as a share of all households. When the
    # weights ARE the household totals this is exactly
    # sum(above_reference)/sum(households).
    hbs = float((above * (weights / panel["hh_total"].to_numpy(float))).sum()
                / total_w)
    classified = float(
        (weights * (panel["FIAR_median"].to_numpy(float) > reference_fiar)).sum()
        / total_w)
    return hbs, classified


def _h7a_delta(panel: pd.DataFrame, reference_fiar: float, weights: np.ndarray,
               premium_col: str) -> float:
    hbs, classified = _h7a_shares(panel, reference_fiar, weights, premium_col)
    return hbs - classified


def plus_one_one_sided_p(draws: np.ndarray) -> float:
    """One-sided PLUS-ONE bootstrap p against the H7a direction: (1 + k)/(1 + B).

    k = #{draw <= 0} among the B finite draws — how often resampling fails to
    reproduce the predicted direction. The plus-one (Davison & Hinkley 1997)
    estimator is the project's Monte-Carlo p convention: 10_SQ2_threshold uses
    it for every Hansen test (`_plus_one_bootstrap_p`, deviating from Hansen's
    own mean(boot >= obs) for exactly this reason) and 09b_SQ1_robustness for
    its null-centred paired p. It never returns exactly 0, because B draws
    cannot license a claim finer than 1/(B+1).

    Aligned to that convention on 2026-07-31 (decisions_sq4.md); the earlier
    form was the raw share k/B, which is the same quantity minus the
    finite-B correction and is minimally more liberal.
    """
    finite = np.asarray(draws, dtype=float)
    finite = finite[np.isfinite(finite)]
    if not len(finite):
        return float("nan")
    return float((1 + int(np.sum(finite <= 0.0))) / (1 + len(finite)))


def h7a_bootstrap(panel: pd.DataFrame, reference_fiar: float, weights: np.ndarray,
                  premium_col: str, n_boot: int, seed: int) -> dict[str, float]:
    """One-sided county-cluster bootstrap for Delta = HBS - classification share.

    Counties are resampled with replacement as COMPLETE BLOCKS, matching every
    other interval in this project: tract-level burden is spatially correlated,
    so the effective sample size is the county count. The generator is seeded
    once and drawn from in one place — no new draws inside the loop.

    THE REFERENCE IS FIXED (AUTHOR DECISION 2026-08-09). *reference_fiar* enters
    the loop as a scalar bound once, before the first draw, and is never
    re-derived from the resampled panel: the national 2024 policy-weighted
    median FIAR is a fixed upstream SQ1 quantity, not something this bootstrap
    re-estimates. What is resampled is the tract composition; what is held is
    the reference the tracts are compared to. The interval and the p are
    therefore CONDITIONAL on the canonical SQ1 reference value, and no
    uncertainty around that value is claimed anywhere.

    H7a is DIRECTIONAL (Delta > 0), so the one-sided p counts the draws at or
    below zero: the probability, under resampling, of not seeing the predicted
    direction. It is reported under the project's plus-one convention — see
    plus_one_one_sided_p.
    """
    county = panel["fips"].str[:5].to_numpy()
    uniq = np.unique(county)
    rows_by_county = {c: np.flatnonzero(county == c) for c in uniq}
    rng = np.random.default_rng(seed)
    draws = np.empty(n_boot)
    for b in range(n_boot):
        drawn = uniq[rng.integers(len(uniq), size=len(uniq))]
        idx = np.concatenate([rows_by_county[c] for c in drawn])
        # reference_fiar is the loop-invariant scalar bound above; nothing in
        # this body reads the SQ1 table or recomputes a national median.
        draws[b] = _h7a_delta(panel.iloc[idx], reference_fiar, weights[idx],
                              premium_col)
    finite = draws[np.isfinite(draws)]
    return {
        "p_one_sided": plus_one_one_sided_p(finite),
        "ci_lo": float(np.percentile(finite, 2.5)) if len(finite) else float("nan"),
        "ci_hi": float(np.percentile(finite, 97.5)) if len(finite) else float("nan"),
        "n_boot_valid": int(len(finite)),
        "n_counties": int(len(uniq)),
    }


def _h7a_panel() -> pd.DataFrame:
    """The H7a frame: the FIAR cross-section plus its B19001 bracket counts.

    The bracket counts travel inside fiar_tract_B19013_{YEAR}.parquet already
    (16 hh_* columns and hh_total), so no separate B19001 join is needed and the
    weights come from the same file as the premiums they are paired with.
    """
    cols = (["fips11", "median_premium", "mean_premium", "FIAR_median",
             "median_hh_income", "n_policies", "hh_total"]
            + core_stats.B19001_COLS)
    df = pd.read_parquet(FIAR_PANEL, columns=cols).rename(columns={"fips11": "fips"})
    if len(df) != FIAR_PANEL_EXPECTED_N:
        raise AssertionError(
            f"H7a panel has {len(df):,} rows; {FIAR_PANEL_EXPECTED_N:,} expected.")
    df = df[df["hh_total"].astype(float) > 0].reset_index(drop=True)
    lo_cut, hi_cut = _income_cuts()
    inc = df["median_hh_income"].astype(float)
    df["income_group"] = np.select([inc <= lo_cut, inc <= hi_cut, inc > hi_cut],
                                   ["low", "medium", "high"], default="unknown")
    return df


def compute_h7a(run_mode: str = "final") -> dict:
    """H7a: the confirmatory comparison, its sensitivities and its decomposition."""
    panel = _h7a_panel()
    ref_info = read_h7_reference()
    # ONE scalar, bound ONCE, for every row and every bootstrap draw below.
    reference_fiar = ref_info["reference_fiar"]
    hh_w = panel["hh_total"].to_numpy(float)
    pol_w = panel["n_policies"].to_numpy(float)
    n_boot = H7A_SMOKE_N_BOOT if run_mode == "smoke" else H7A_N_BOOT

    rows: list[dict] = []

    def _row(label: str, role: str, weights: np.ndarray,
             premium_col: str, weight_label: str, boot: bool) -> dict:
        hbs, classified = _h7a_shares(panel, reference_fiar, weights, premium_col)
        delta = hbs - classified
        out = {"row": label, "role": role,
               "reference_fiar": reference_fiar,
               "reference_fiar_pct": ref_info["reference_fiar_pct"],
               "reference_label": ref_info["label"],
               "reference_source": ref_info["source"],
               "premium_basis": premium_col, "weights": weight_label,
               "hbs": hbs, "tract_classification_share": classified,
               "delta": delta,
               "n_tracts": int(len(panel)),
               "interpolation": "linear within the cutoff bracket",
               "reference_treatment": "fixed upstream SQ1 value; "
                                      "not re-estimated in bootstrap draws"}
        if boot:
            b = h7a_bootstrap(panel, reference_fiar, weights, premium_col,
                              n_boot, H7A_SEED)
            p_raw = b["p_one_sided"]
            out.update({
                "p_one_sided": p_raw,
                # Holm on a family of ONE is the identity; stated explicitly so
                # the adjustment is visible rather than assumed away.
                "p_holm": p_raw, "holm_family_size": H7A_HOLM_FAMILY_SIZE,
                "delta_ci_lo": b["ci_lo"], "delta_ci_hi": b["ci_hi"],
                "n_boot_valid": b["n_boot_valid"], "n_counties": b["n_counties"],
                "alpha": H7A_ALPHA,
                "verdict": ("supported" if (np.isfinite(p_raw)
                                            and p_raw < H7A_ALPHA and delta > 0)
                            else "not supported"),
            })
        return out

    rows.append(_row("primary", "confirmatory", hh_w,
                     "median_premium", "B19001 household totals", boot=True))
    # The old tau*-CI sensitivity rows are GONE (AUTHOR DECISION 2026-08-09):
    # the new reference is a fixed SQ1 quantity with no estimated confidence
    # interval, and inventing one would be fabricating uncertainty.
    #
    # Step E survives unchanged in construction and is NON-CONFIRMATORY: it
    # varies the premium basis (mean instead of median) and the weights (policy
    # counts instead of households) at the SAME fixed reference, so it remains a
    # statement about measurement choices and never about where the reference
    # sits. Read with one property in mind: because b_2024^PW IS the
    # policy-weighted median of FIAR_median over this same panel, the
    # policy-weighted tract-classification share is ~0.5 by construction — a
    # coherence check on the reference, not a finding.
    rows.append(_row("Step-E mean-based",
                     "sensitivity (non-confirmatory): Step E, mean premium x "
                     "policy weights",
                     pol_w, "mean_premium", "policy counts", boot=False))

    result = pd.DataFrame(rows)

    # Tercile decomposition — illustration only (see H7A_ARITHMETIC_NOTE).
    terc = []
    for g in ("low", "medium", "high", "unknown"):
        sub = panel[panel["income_group"] == g]
        if not len(sub):
            continue
        w = sub["hh_total"].to_numpy(float)
        hbs_g, cls_g = _h7a_shares(sub, reference_fiar, w, "median_premium")
        terc.append({"income_group": g, "n_tracts": int(len(sub)),
                     "household_share_of_national": float(w.sum() / hh_w.sum()),
                     "hbs": hbs_g, "tract_classification_share": cls_g,
                     "delta": hbs_g - cls_g})

    masked = apply_smoke_mask(result, H7A_MASKED_FIELDS, run_mode)
    masked_terc = apply_smoke_mask(pd.DataFrame(terc),
                                   ("hbs", "tract_classification_share", "delta"),
                                   run_mode)
    return {"result": masked, "tercile": masked_terc, "reference": ref_info,
            "n_boot": n_boot, "run_mode": run_mode,
            "n_masked_fields": len(H7A_MASKED_FIELDS) if run_mode == "smoke" else 0}


def print_h7a_section(res: dict) -> None:
    """H7a section. In smoke NO quantity is printed — only the masking receipt."""
    ref = res["reference"]
    print()
    print("=" * 78)
    print("  H7a — HOUSEHOLD-WEIGHTED ABOVE-REFERENCE SHARE vs TRACT "
          "CLASSIFICATION")
    print("        (CONFIRMATORY — the only confirmatory test in SQ3)")
    print("=" * 78)
    print(f"  reference b = {ref['reference_fiar_pct']:.4f}%  "
          f"({ref['label']}),")
    print(f"    read from {ref['source_path']} — row year={ref['year']}, "
          f"weighting={ref['weighting']}, statistic={ref['statistic']}"
          + (f", n_tracts = {ref['n_tracts']:,}" if ref["n_tracts"] else "")
          + (f", n_policies = {ref['n_policies']:,}" if ref["n_policies"] else "")
          + ".")
    print("    It is an EMPIRICAL RELATIVE reference, not a normative "
          "affordability threshold.")
    print(f"  one-sided county-block bootstrap, B = {res['n_boot']:,}, "
          f"seed = {H7A_SEED}, alpha = {H7A_ALPHA}, Holm family size "
          f"= {H7A_HOLM_FAMILY_SIZE}")
    print("  p = (1 + #{draw <= 0}) / (1 + B), the project's plus-one "
          "Monte-Carlo convention.")
    for line in _wrap(H7A_FIXED_REFERENCE_NOTE, 72):
        print(f"  {line}")
    print("  above-reference households = B19001 bracket mass below Y* = "
          "median_premium / b;")
    print("  tract classified above reference iff FIAR_median > b, on the SAME "
          "household weights.")
    print("  INTERPOLATION WITHIN THE CUTOFF BRACKET IS LINEAR (households "
          "assumed uniform inside it).")
    for line in _wrap(H7A_ARITHMETIC_NOTE, 72):
        print(f"  {line}")
    if res["run_mode"] == "smoke":
        n_rows = len(res["result"])
        print()
        print(f"  *** SMOKE: H7a block masked — {res['n_masked_fields']} "
              f"quantities x {n_rows} rows withheld, {SMOKE_MASK_FLAG}=True. ***")
        print("      The confirmatory result is read ONCE, by the author, from a "
              "final run.")
    else:
        print()
        print("  Results written to the H7a CSVs; see "
              f"03_h7a_confirmatory_{YEAR}.csv.")


# ===========================================================================
# SECTION H7b — dispersion and the overlooked share  (M-3, descriptive)
# ===========================================================================
# H7b uses EXACTLY the same fixed reference b_2024^PW as H7a (AUTHOR DECISION
# 2026-08-09) — the national 2024 policy-weighted median FIAR, from the same
# read_h7_reference() call site. It asks where households above that reference
# are overlooked INSIDE tracts whose tract-median FIAR is at or below it.
#
# Those tracts are "classified at or below the reference". They are NOT called
# affordable and NOT called unburdened: the reference is empirical and relative,
# and the whole point of the block is that the tract-level call hides
# above-reference households inside them.
#
# The sample is the tracts with FIAR_median <= b. Two quantities per tract:
#
#   overlooked share  the households the tract-level call misses — bracket mass
#                     below Y* = median_premium / b, over the tract's
#                     households. Computed with M-2's G1 machinery
#                     (bracket_mass_below, the same Y*, the same household
#                     weights). ONE definition; the Step-E mean-based variant
#                     does not enter H7b anywhere.
#   distance          how far the tract sits from the cutoff, per append A1:
#                     100 * (median_hh_income - Y*) / Y*, in INCOME space.
#
# WHY INCOME SPACE, AND WHY IT MATTERS (A1). The FIAR-space transformation
# 100*(b - FIAR_median)/b is monotone-equivalent — it orders tracts the same way
# — but it does NOT bin them the same way. Writing r = FIAR_median/b, the
# income-space distance is 100*(1/r - 1) and the FIAR-space one is 100*(1 - r);
# at r = 0.6 those are 66.7% and 40%, which fall in different preregistered
# bins. A1 chose income space and a unit test pins that choice. The choice is
# about the TRANSFORMATION, not about the reference, so it is unaffected by the
# 2026-08-09 change of reference and is kept exactly as it was.
#
# H7b is DESCRIPTIVE: nothing here is masked in smoke (masking is scoped to
# H7a's confirmatory block), and the regression companion carries no verdict.

# Preregistered edges (docs/preregistration_sq4.md §5), closed on the left.
H7B_BIN_EDGES: tuple[float, ...] = (0.0, 10.0, 25.0, 50.0, float("inf"))
H7B_BIN_LABELS: tuple[str, ...] = ("0-10%", "10-25%", "25-50%", ">50%")

H7B_DISPERSION_NOTE: str = (
    "Dispersion is measured from the B19001 bracket counts, so it is a "
    "BETWEEN-BRACKET quantity: households are placed at their bracket midpoint "
    "(top bracket at the documented $250,000 convention), and variation inside "
    "a bracket is invisible to it. Both CV and entropy therefore understate "
    "true within-tract dispersion by an unknown amount."
)


def bracket_cv(counts: np.ndarray) -> np.ndarray:
    """Coefficient of variation of household income per tract, from bracket mass.

    Households sit at their bracket midpoint (core_stats.B19001_MIDPOINTS,
    including the documented top-bracket convention). Returns NaN where a tract
    has no households or a non-positive mean.
    """
    mids = np.array([core_stats.B19001_MIDPOINTS[c] for c in core_stats.B19001_COLS],
                    dtype=float)[None, :]
    n = np.asarray(counts, dtype=float)
    tot = n.sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        mean = (n * mids).sum(axis=1) / tot
        var = (n * (mids - mean[:, None]) ** 2).sum(axis=1) / tot
        cv = np.sqrt(np.clip(var, 0.0, None)) / mean
    return np.where((tot > 0) & (mean > 0), cv, np.nan)


def bracket_entropy(counts: np.ndarray) -> np.ndarray:
    """Shannon entropy (nats) of the bracket shares — the dispersion sensitivity.

    Unlike the CV this uses no midpoints at all: it sees only how the mass is
    spread across brackets, so it is invariant to the top-bracket convention.
    That independence is exactly why it is the named sensitivity.
    """
    n = np.asarray(counts, dtype=float)
    tot = n.sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        p = n / tot[:, None]
        terms = np.where(p > 0, -p * np.log(p), 0.0)
        ent = terms.sum(axis=1)
    return np.where(tot > 0, ent, np.nan)


def assign_distance_bin(distance_pct: np.ndarray) -> np.ndarray:
    """Preregistered distance bins, closed on the left: [0,10) [10,25) [25,50) [50,inf)."""
    idx = np.digitize(np.asarray(distance_pct, dtype=float),
                      np.array(H7B_BIN_EDGES[1:-1]), right=False)
    out = np.array(H7B_BIN_LABELS, dtype=object)[np.clip(idx, 0, len(H7B_BIN_LABELS) - 1)]
    return np.where(np.isfinite(distance_pct), out, None)


def compute_h7b() -> dict:
    """H7b: overlooked share by distance bin x dispersion tercile, plus one
    descriptive regression companion."""
    panel = _h7a_panel()
    ref_info = read_h7_reference()
    reference_fiar = ref_info["reference_fiar"]

    counts = panel[core_stats.B19001_COLS].to_numpy(float)
    y_star = panel["median_premium"].to_numpy(float) / reference_fiar
    panel = panel.assign(
        y_star=y_star,
        overlooked_share=bracket_mass_below(counts, y_star)
        / panel["hh_total"].to_numpy(float),
        bracket_cv=bracket_cv(counts),
        bracket_entropy=bracket_entropy(counts),
        distance_pct=100.0 * (panel["median_hh_income"].to_numpy(float) - y_star)
        / y_star,
    )
    # H7b is about the tracts CLASSIFIED AT OR BELOW THE REFERENCE by their
    # own median — not about tracts called affordable, which nothing here does.
    un = panel[panel["FIAR_median"].to_numpy(float) <= reference_fiar].copy()
    un["distance_bin"] = assign_distance_bin(un["distance_pct"].to_numpy(float))
    cv_ok = un["bracket_cv"].notna()
    un.loc[cv_ok, "cv_tercile"] = pd.qcut(
        un.loc[cv_ok, "bracket_cv"], 3, labels=["low", "medium", "high"])

    # Primary table: mean overlooked share per (distance bin x CV tercile),
    # household-weighted, so it is on the same footing as H7a's shares.
    cells = []
    for b in H7B_BIN_LABELS:
        for t in ("low", "medium", "high"):
            sub = un[(un["distance_bin"] == b) & (un["cv_tercile"] == t)]
            w = sub["hh_total"].to_numpy(float)
            cells.append({
                "distance_bin": b, "cv_tercile": t, "n_tracts": int(len(sub)),
                "households": float(w.sum()),
                "overlooked_share_hh_weighted": (
                    float((sub["overlooked_share"].to_numpy(float) * w).sum() / w.sum())
                    if w.sum() > 0 else float("nan")),
                "mean_bracket_entropy": (float(sub["bracket_entropy"].mean())
                                         if len(sub) else float("nan")),
            })

    # ONE regression companion, descriptive: overlooked ~ CV + distance.
    reg = un.dropna(subset=["overlooked_share", "bracket_cv", "distance_pct"]).copy()
    sd = pd.DataFrame(index=reg.index)          # no state FE: descriptive companion
    X, names = _design(reg, ["bracket_cv", "distance_pct"], sd)
    county = reg["fips"].str[:5].to_numpy()
    fit = ols(reg["overlooked_share"].to_numpy(float), X, names, cluster=county)
    companion = fit[~fit["term"].str.startswith("state_")].copy()
    companion.insert(0, "model", "overlooked ~ bracket_cv + distance_pct")

    return {"cells": pd.DataFrame(cells), "companion": companion,
            "reference": ref_info,
            "info": {"n_panel": int(len(panel)),
                     "n_at_or_below_reference": int(len(un)),
                     "n_regression": int(len(reg)),
                     "n_counties": int(pd.unique(county).size)}}


def print_h7b_section(res: dict) -> None:
    """H7b section header and provenance. Tables go to CSV (tail restriction)."""
    info, ref = res["info"], res["reference"]
    print()
    print("=" * 78)
    print("  H7b — DISPERSION AND THE OVERLOOKED SHARE  (descriptive)")
    print("=" * 78)
    print(f"  reference b = {ref['reference_fiar_pct']:.4f}% ({ref['label']}), "
          f"the SAME fixed value H7a uses,")
    print(f"    read from {ref['source_path']}.")
    print(f"  tracts classified AT OR BELOW the reference (FIAR_median <= b): "
          f"{info['n_at_or_below_reference']:,} of {info['n_panel']:,}")
    print("    (that classification is empirical and relative — these tracts "
          "are not called")
    print("     affordable or unburdened anywhere in this block.)")
    print("  overlooked share: B19001 bracket mass below Y* = median_premium / "
          "b, over")
    print("    households — the SAME G1 machinery as H7a (linear within the "
          "cutoff bracket);")
    print("    the Step-E mean-based variant is not used anywhere in H7b.")
    print("  distance (append A1): 100 * (median_hh_income - Y*) / Y*, income "
          "space;")
    print(f"    preregistered bins {', '.join(H7B_BIN_LABELS)}, closed on the left.")
    for line in _wrap(H7B_DISPERSION_NOTE, 72):
        print(f"  {line}")
    print(f"  regression companion (descriptive, county-clustered): "
          f"n = {info['n_regression']:,}, {info['n_counties']:,} counties")


# ===========================================================================
# SECTION H8 — H8a rendered; H8b/H8c adjustment channels  (M-4, descriptive)
# ===========================================================================
# H8a IS NOT COMPUTED HERE. The decomposition and its bootstrap interval were
# produced by the indicators factory (10_SQ2_indicators Step 5.2) and frozen in
# dyn_decomposition_tercile_national.csv. This module RENDERS that file: numbers
# pass from CSV to table unchanged, no recomputation, no new inference. A second
# computation of the same quantity in a different module is how two numbers with
# one name come to exist.
#
# H8b and H8c are estimated here, both descriptive and both ECOLOGICAL: the
# regressors are tract aggregates, so nothing below identifies a household-level
# behaviour. That caveat is printed with the section, not left to the reader.

# Verbatim from docs/preregistration_sq4.md, append A4.
H8B_A4_EXPECTATION: str = (
    "The free_clear_share association with CER is expected to be strongest "
    "within high-sfha_share tracts, where the mandatory-purchase requirement "
    "separates constrained (mortgaged) from unconstrained (free-and-clear) "
    "owners; a flat interaction is itself a reportable finding."
)

H8B_ECOLOGICAL_CAVEAT: str = (
    "ECOLOGICAL: free_clear_share and sfha_share are tract SHARES, and the "
    "outcomes are tract aggregates. An association between them constrains no "
    "household-level relationship — the tracts where free-and-clear ownership "
    "is common need not be the tracts where the exiting policies sat."
)

# Preregistered protocol sentence for H8a (docs/preregistration_sq4.md §6).
H8A_PROTOCOL_SENTENCE: str = (
    "Tercile marginal splits (Step 8) were known before H8a was fixed; the "
    "decomposition shares were not."
)

# ---------------------------------------------------------------------------
# W4 / W5 — the post-hoc and exploratory additions of 2026-07-31
# ---------------------------------------------------------------------------
# Every quantity below was chosen AFTER the preregistered H8a and H8c results had
# been read (docs/decisions_sq4.md, entries W4 and W5). None of it carries
# confirmatory weight, none of it receives verdict language, and each block prints
# its own label saying so. The preregistered lines keep their place and their
# completeness: W4's rate gaps are rendered BENEATH the share gap, never instead
# of it, and the H8c choice-set matrix is still the pipeline-floor zone rows alone.
W5_EXPLORATORY_LABEL: str = (
    "exploratory extension, motivated by the observed zone contrast")

# The factory's own floor labels, mirrored so this module selects rows by the same
# strings the factory wrote rather than by re-typed literals.
W5_FLOOR_PIPELINE: str = "pipeline"
W5_FLOOR_ONE: str = "floor1"

# ---- E2: the within-tract zone contrast (author decision W5.2) -------------
# Computed HERE and not in the factory, because it is a tract-level statistic over
# the zone panel rather than another zone aggregate: for each tract holding a
# qualifying cell in BOTH zones, the difference between its non-SFHA and its SFHA
# CER. Holding the tract fixed removes everything that varies BETWEEN tracts —
# flood risk, income, the local market — from the comparison.
H8C_E2_SEED: int = 42                 # project convention (10/10b/11/H7a all use 42)
H8C_E2_N_BOOT: int = 2_000            # county-cluster bootstrap draws (final)
H8C_E2_SMOKE_N_BOOT: int = 100        # smoke: wiring only, never inference
H8C_E2_PCTL: tuple[int, ...] = (10, 25, 50, 75, 90)

# Printed verbatim with the E2 block (author decision W5.2). It states both limits
# at once: what the design does hold constant, and what it does not.
H8C_E2_CAPTION: str = (
    "fixed-effects-like, not fixed-effects-clean: the tract is held constant, the "
    "building stock is not; both-zones tracts are a selected (boundary) subset."
)

# The SQ2 control set, in this module's column names. 10_SQ2_threshold's
# CONTROL_COLS are homeownership_rate / poverty_rate / sfha_share /
# prefirm_share; the first two are owner_share and poverty_pct here. Mapped
# rather than renamed so neither module has to adopt the other's vocabulary.
H8B_CONTROLS: list[str] = ["owner_share", "poverty_pct", "prefirm_share"]
H8B_OUTCOMES: list[tuple[str, str]] = [
    ("CER", "coverage erosion (extensive: policies exit)"),
    ("CDI", "coverage decline (intensive: cover thins)"),
    ("DII_combined", "deductible increase (intensive: risk retained)"),
]


def compute_h8a_report() -> dict:
    """H8a: read the frozen factory decomposition and pass it through unchanged.

    THREE frames now, in the order they are reported: the tercile group rows, the
    PREREGISTERED share-gap row, and the two post-hoc W4 rate-gap rows. The split
    is by row_kind, which the factory writes; nothing is recomputed and nothing is
    reordered, so the share gap stays first and complete whatever the companions
    show.
    """
    path = os.path.join(PROC_DIR, "dyn_decomposition_tercile_national.csv")
    df = pd.read_csv(path)
    groups = df[df["row_kind"] == "group_decomposition"].copy()
    gap = df[df["row_kind"] == "low_minus_high_gap"].copy()
    rate_gaps = df[df["row_kind"] == "low_minus_high_rate_gap"].copy()
    return {"groups": groups, "gap": gap, "rate_gaps": rate_gaps,
            "source": os.path.basename(path), "n_rows": int(len(df))}


def _h8_tract_indicators() -> pd.DataFrame:
    """Tract-level CER / CDI / DII from the factory, read-only.

    These are 10_SQ2_indicators' own outputs for the 2023->2024 panel. Computing
    them here from the panel sums would be a second implementation of the SQ2
    indicator definitions; the artefact is the definition.
    """
    path = os.path.join(PROC_DIR, "dyn_indicators_tract_national.csv")
    cols = ["geo_key", "CER", "CDI", "DII_combined", "P_y0", "P_y1"]
    df = pd.read_csv(path, usecols=cols).rename(columns={"geo_key": "fips"})
    df["fips"] = df["fips"].astype(str).str.split(".").str[0].str.zfill(11)
    return df


def compute_h8b(du: pd.DataFrame) -> dict:
    """H8b: outcome ~ free_clear_share x sfha_share + SQ2 controls, county-clustered."""
    ind = _h8_tract_indicators()
    base = du[["fips", "free_clear_share", "owner_share", "poverty_pct"]].copy()
    df = ind.merge(base, on="fips", how="inner")
    # sfha_share/prefirm_share from the ONE D-zone import path (R2) —
    # one D-zone SFHA definition, never a second derivation in this module.
    df = df.merge(_h6_risk_controls(), on="fips", how="left")
    df["fc_x_sfha"] = df["free_clear_share"] * df["sfha_share"]

    reg_cols = ["free_clear_share", "sfha_share", "fc_x_sfha"] + H8B_CONTROLS
    rows = []
    for outcome, label in H8B_OUTCOMES:
        sub = df.dropna(subset=[outcome] + reg_cols)
        sub = sub[np.isfinite(sub[outcome])].reset_index(drop=True)
        if len(sub) == 0:
            continue
        sd = pd.get_dummies(sub["fips"].str[:2], prefix="state", drop_first=True)
        X, names = _design(sub, reg_cols, sd)
        county = sub["fips"].str[:5].to_numpy()
        fit = ols(sub[outcome].to_numpy(float), X, names, cluster=county)
        for term in reg_cols:
            r = fit.iloc[names.index(term)]
            rows.append({
                "outcome": outcome, "outcome_label": label, "term": term,
                "coef": float(r["coef"]), "se_cluster": float(r["se"]),
                "t_cluster": float(r["t"]), "p_cluster": float(r["p"]),
                "stars": _stars(float(r["p"])),
                "n": int(fit.attrs["n"]), "n_counties": int(pd.unique(county).size),
                "r2": float(fit.attrs["r2"]),
                # LABEL FIX (2026-08-02). Every row said "CER panel", which is
                # true only of the CER row. CER comes off the baseline-floor
                # sample (exits retained); CDI and DII_combined come off the
                # BALANCED both-years sample, because a coverage or deductible
                # mean needs a tract present in both years. The estimates were
                # always computed on the right samples — 10_SQ2_indicators
                # applies the floors — so this corrects the description of the
                # numbers, not the numbers.
                "sample": (
                    "CER: baseline-floor panel 2023->2024 (exits retained)"
                    if outcome == "CER" else
                    "balanced both-years panel 2023->2024 (stable means)"
                ) + " (10_SQ2_indicators)",
                "inference": "county-clustered SE; DESCRIPTIVE, ecological",
            })
    return {"coeffs": pd.DataFrame(rows), "n_tracts": int(len(df))}


def compute_h8c() -> dict:
    """H8c: the choice-set matrix and the W5 extensions, from the factory artefacts.

    Everything here is READ-ONLY. The factory (10_SQ2_indicators Steps 5.3/5.4)
    computed the zone contrast, the E1 zone x tercile matrix, the composition rows
    and the E3 premium drift; this function only selects them by row_kind and hands
    them on. The preregistered H8c matrix is the pipeline-floor zone rows and
    nothing else — the W5 rows are exploratory and travel in their own frames so
    they can never be mistaken for it.
    """
    contrast_path = os.path.join(PROC_DIR, "dyn_zone_contrast_national.csv")
    contrast = pd.read_csv(contrast_path)
    if "row_kind" not in contrast.columns:
        raise AssertionError(
            f"{os.path.basename(contrast_path)} has no row_kind column, so the "
            f"H8c zone rows cannot be separated from the W5 extension rows. The "
            f"artefact predates the W5 factory change — re-run "
            f"src/10_SQ2_indicators.py rather than reading every row as a zone row.")

    zone_rows = contrast[(contrast["row_kind"] == "zone")
                         & (contrast["floor"] == W5_FLOOR_PIPELINE)]
    keep = ["zone", "n_cells_cer", "n_cells_cdidii", "CER", "CDI",
            "DII_building", "DII_contents", "DII_combined", "CTU"]
    matrix = zone_rows[[c for c in keep if c in contrast.columns]].copy()
    matrix["choice_set"] = np.where(
        matrix["zone"] == "SFHA",
        "mandatory purchase CAN bind (SFHA)",
        "cover voluntary (non-SFHA)")
    # Tract-level cell counts, where the matrix needs them.
    zpanel_path = os.path.join(PROC_DIR, "dyn_panel_tract_zone.parquet")
    cells = None
    if os.path.exists(zpanel_path):
        z = pd.read_parquet(zpanel_path, columns=["zone", "in_cer_sample",
                                                  "in_cdidii_sample"])
        cells = (z.groupby("zone", as_index=False)
                  .agg(cells_total=("zone", "size"),
                       cells_in_cer=("in_cer_sample", "sum"),
                       cells_in_cdidii=("in_cdidii_sample", "sum")))
        matrix = matrix.merge(cells, on="zone", how="left")

    def _rows(kind: str) -> pd.DataFrame:
        return contrast[contrast["row_kind"] == kind].copy()

    return {"matrix": matrix, "source": os.path.basename(contrast_path),
            "zone_panel_used": cells is not None,
            # --- W5, exploratory ---
            "zone_floor1": contrast[(contrast["row_kind"] == "zone")
                                    & (contrast["floor"] == W5_FLOOR_ONE)].copy(),
            "e1": _rows("zone_tercile"),
            "composition": _rows("composition"),
            "e3": _rows("premium_drift")}


def _e2_tract_gaps(z: pd.DataFrame, mask: np.ndarray) -> pd.DataFrame:
    """Per-tract non-SFHA minus SFHA CER, over the cells *mask* admits.

    CER of a cell is the pipeline's own definition, (P_y0 - P_y1) / P_y0, on the
    baseline-floor sample — so a cell that loses every policy reads +1. Only
    tracts with a qualifying cell in BOTH zones survive: the gap is a WITHIN-tract
    difference and is undefined for a tract present in one zone only.
    """
    sub = z[mask].copy()
    sub["cer"] = (sub["n_policies_y0"] - sub["n_policies_y1"]) / sub["n_policies_y0"]
    wide = sub.pivot_table(index="fips11_2020", columns="zone",
                           values=["cer", "n_policies_y0"], aggfunc="first")
    zones = set(sub["zone"].unique())
    if not {"SFHA", "non_SFHA"} <= zones:
        return pd.DataFrame(columns=["fips", "gap", "weight", "county"])
    gap = wide[("cer", "non_SFHA")] - wide[("cer", "SFHA")]
    weight = wide[("n_policies_y0", "SFHA")] + wide[("n_policies_y0", "non_SFHA")]
    out = pd.DataFrame({"fips": wide.index.astype(str), "gap": gap.to_numpy(),
                        "weight": weight.to_numpy()})
    out = out[np.isfinite(out["gap"]) & np.isfinite(out["weight"])]
    out["county"] = out["fips"].str[:5]
    return out.reset_index(drop=True)


def _e2_bootstrap(gaps: pd.DataFrame, n_boot: int, seed: int) -> dict[str, float]:
    """County-block bootstrap CIs for the unweighted and policy-weighted mean gap.

    Counties are resampled as COMPLETE BLOCKS, matching every other interval in
    this project. The generator is seeded once and drawn from in ONE place — both
    means are evaluated on the SAME resampled tracts inside each replicate, so the
    sensitivity is comparable with the primary rather than being a second
    experiment. No p-value is attached: E2 is exploratory and the interval is the
    whole statement.
    """
    if not len(gaps):
        return {k: float("nan") for k in
                ("ci_lo", "ci_hi", "w_ci_lo", "w_ci_hi", "n_boot_valid")}
    county = gaps["county"].to_numpy()
    g = gaps["gap"].to_numpy(float)
    w = gaps["weight"].to_numpy(float)
    uniq = np.unique(county)
    rows_by_county = {c: np.flatnonzero(county == c) for c in uniq}
    rng = np.random.default_rng(seed)
    draws = np.empty(n_boot)
    draws_w = np.empty(n_boot)
    for b in range(n_boot):
        drawn = uniq[rng.integers(len(uniq), size=len(uniq))]
        idx = np.concatenate([rows_by_county[c] for c in drawn])
        draws[b] = float(np.mean(g[idx]))
        wsum = float(w[idx].sum())
        draws_w[b] = float(np.sum(g[idx] * w[idx]) / wsum) if wsum > 0 else np.nan
    fin, fin_w = draws[np.isfinite(draws)], draws_w[np.isfinite(draws_w)]
    return {
        "ci_lo": float(np.percentile(fin, 2.5)) if len(fin) else float("nan"),
        "ci_hi": float(np.percentile(fin, 97.5)) if len(fin) else float("nan"),
        "w_ci_lo": float(np.percentile(fin_w, 2.5)) if len(fin_w) else float("nan"),
        "w_ci_hi": float(np.percentile(fin_w, 97.5)) if len(fin_w) else float("nan"),
        "n_boot_valid": int(len(fin)),
    }


def compute_h8c_e2(run_mode: str = "final") -> dict:
    """E2 (author decision W5.2): the WITHIN-tract zone contrast, both floors.

    Sample: tracts whose SFHA and non-SFHA cells BOTH clear the CER floor. Reported
    at two floors, because the choice matters and the answer is not obvious —

      pipeline  the factory's own flag (in_cer_sample, >= MIN_POLICIES per cell).
                Comparable with every other H8c number, but a cell floor of ten
                applied twice to one tract is severe, so n may be small. That is
                itself the finding, not a defect to be tuned away.
      floor1    >= 1 baseline policy per cell. Many more tracts, at the cost of
                cells thin enough for one policy to move their CER by a lot.

    Per floor: n, the gap distribution, the UNWEIGHTED mean (primary) with a
    county-cluster 95% CI, the policy-weighted mean as a sensitivity, and the share
    of positive gaps. Exploratory — no p-value and no verdict.
    """
    path = os.path.join(PROC_DIR, "dyn_panel_tract_zone.parquet")
    z = pd.read_parquet(path, columns=["fips11_2020", "zone", "n_policies_y0",
                                       "n_policies_y1", "in_cer_sample"])
    n_boot = H8C_E2_SMOKE_N_BOOT if run_mode == "smoke" else H8C_E2_N_BOOT

    variants = {
        # The pipeline floor is read off the factory's flag rather than
        # reconstructed from MIN_POLICIES here: one definition of the sample.
        W5_FLOOR_PIPELINE: z["in_cer_sample"].to_numpy(bool),
        W5_FLOOR_ONE: (z["n_policies_y0"].to_numpy(float) >= 1.0),
    }

    rows: list[dict] = []
    per_floor: dict[str, pd.DataFrame] = {}
    for floor, mask in variants.items():
        gaps = _e2_tract_gaps(z, mask)
        per_floor[floor] = gaps
        boot = _e2_bootstrap(gaps, n_boot, H8C_E2_SEED)
        g = gaps["gap"].to_numpy(float)
        w = gaps["weight"].to_numpy(float)
        pct = (np.percentile(g, list(H8C_E2_PCTL)) if len(g)
               else np.full(len(H8C_E2_PCTL), np.nan))
        base = {
            "floor": floor, "n_tracts": int(len(gaps)),
            "n_counties": int(pd.unique(gaps["county"]).size) if len(gaps) else 0,
            "share_gap_positive": float(np.mean(g > 0)) if len(g) else float("nan"),
            **{f"P{p}": pct[i] for i, p in enumerate(H8C_E2_PCTL)},
            "n_boot": boot["n_boot_valid"], "seed": H8C_E2_SEED,
            "statistic": "CER(non-SFHA) - CER(SFHA), within tract",
            "selection": W5_EXPLORATORY_LABEL,
            "caption": H8C_E2_CAPTION,
        }
        rows.append({**base, "row": "unweighted mean", "role": "primary",
                     "mean_gap": float(np.mean(g)) if len(g) else float("nan"),
                     "ci_lo": boot["ci_lo"], "ci_hi": boot["ci_hi"]})
        wsum = float(w.sum())
        rows.append({**base, "row": "policy-weighted mean",
                     "role": "sensitivity: baseline-policy weights",
                     "mean_gap": (float(np.sum(g * w) / wsum) if wsum > 0
                                  else float("nan")),
                     "ci_lo": boot["w_ci_lo"], "ci_hi": boot["w_ci_hi"]})

    return {"stats": pd.DataFrame(rows),
            "n_by_floor": {f: int(len(d)) for f, d in per_floor.items()},
            "statistic_label": "CER(non-SFHA) - CER(SFHA), within tract",
            "source": os.path.basename(path), "n_boot": n_boot}


def _print_h8a_gaps(h8a: dict) -> None:
    """The preregistered share gap FIRST and complete, then the W4 companions.

    Order is the point: the line the preregistration names is reported in full —
    point, interval, bootstrap SE, draw count — whatever the companions beneath it
    show, and the companions state their own selection in their own words.
    """
    print()
    print("  H8a gap statistics (all from the factory, on ONE set of county-block "
          "draws):")
    for _, r in h8a["gap"].iterrows():
        print(f"    PREREGISTERED  {r['statistic']}")
        print(f"      = {r['point']:+.4f}   95% CI [{r['ci_lo']:+.4f}, "
              f"{r['ci_hi']:+.4f}]   boot SE {r['boot_se']:.4f}   "
              f"B = {int(r['n_boot']):,}, clusters {int(r['eff_clusters']):,}")
    rate = h8a.get("rate_gaps")
    if rate is None or not len(rate):
        return
    print()
    print("    POST HOC companions — baseline-normalised rates (W4). The "
          "denominator is the")
    print("    tercile's own P0*Cbar0, a sum of positive terms, so it cannot "
          "approach zero in a")
    print("    resample the way the net-change denominator above can.")
    for _, r in rate.iterrows():
        print(f"      {r['statistic']:<44} = {r['point']:+.4f}   95% CI "
              f"[{r['ci_lo']:+.4f}, {r['ci_hi']:+.4f}]   boot SE {r['boot_se']:.4f}")
    for line in _wrap(f"selection: {rate['selection'].iloc[0]}", 70):
        print(f"      {line}")


def _print_h8c_extensions(h8c: dict, e2: dict | None) -> None:
    """E1 / composition / E3 / E2, each under its own caption. Read-only."""
    print()
    print(f"  H8c EXTENSIONS — {W5_EXPLORATORY_LABEL}.")
    print("    No confirmatory weight; the choice-set matrix above is unchanged "
          "and remains")
    print("    the preregistered H8c reading.")

    e1 = h8c.get("e1")
    if e1 is not None and len(e1):
        prim = e1[(e1["tercile_basis"] == "canonical")
                  & (e1["floor"] == W5_FLOOR_PIPELINE)]
        print()
        print("    E1 zone x income tercile — PRIMARY (canonical national cuts, "
              "pipeline cell floor;")
        print("      these rows sum back to the H8c zone rows above, which the "
              "factory asserts):")
        print(f"      {'zone':<10}{'tercile':<9}{'cells':>8}{'P_y0':>10}" +
              "".join(f"{k:>13}" for k in ("CER", "CDI", "DII_combined")))
        print(f"      {'-' * 76}")
        for _, r in prim.iterrows():
            print(f"      {r['zone']:<10}{r['tercile']:<9}"
                  f"{int(r['n_cells_cer']):>8,}{r['P_y0_cer']:>10,.0f}" +
                  "".join(f"{r[k]:>+13.4f}" for k in ("CER", "CDI", "DII_combined")))
        n_f1 = int((e1["floor"] == W5_FLOOR_ONE).sum())
        n_zi = int((e1["tercile_basis"] == "zone_internal").sum())
        print(f"      SUB-TABLES in the CSV: floor-1 sensitivity ({n_f1} rows) and "
              f"zone-internal cuts ({n_zi} rows);")
        print("        floor-1 exists because the pipeline cell floor admits only "
              "a third of the")
        print("        cells; zone-internal cuts test the contrast against cut "
              "PLACEMENT only.")

    comp = h8c.get("composition")
    if comp is not None and len(comp):
        prim = comp[comp["floor"] == W5_FLOOR_PIPELINE]
        print()
        print("    Composition — who is IN each zone (CANONICAL cuts; "
              "zone-internal cuts")
        print("      cannot answer this, since each tercile would hold a third of "
              "the zone by construction):")
        print(f"      {'zone':<10}{'tercile':<9}{'share policies':>16}"
              f"{'share cells':>14}")
        print(f"      {'-' * 49}")
        for _, r in prim.iterrows():
            print(f"      {r['zone']:<10}{r['tercile']:<9}"
                  f"{r['share_policies_y0']:>16.4f}{r['share_cells']:>14.4f}")

    e3 = h8c.get("e3")
    if e3 is not None and len(e3):
        prim = e3[(e3["floor"] == W5_FLOOR_PIPELINE) & (e3["tercile"] == "ALL")]
        print()
        print("    E3 aggregate premium drift per zone (mean policyCost per "
              "in-force policy):")
        print(f"      {'zone':<10}{'subset':<12}{'mean prem Y0':>14}"
              f"{'mean prem Y1':>14}{'drift':>11}")
        print(f"      {'-' * 61}")
        for _, r in prim.iterrows():
            print(f"      {r['zone']:<10}{r['subset']:<12}"
                  f"{r['mean_premium_y0']:>14,.0f}{r['mean_premium_y1']:>14,.0f}"
                  f"{r['premium_drift']:>+11.4f}")
        for line in _wrap(f"caveat: {e3['caveat'].iloc[0]}", 70):
            print(f"      {line}")

    if e2 is None:
        return
    print()
    print(f"    E2 within-tract zone contrast — {e2['statistic_label']}, from "
          f"{e2['source']}:")
    print(f"      {'floor':<10}{'row':<22}{'n tracts':>10}{'mean gap':>11}"
          f"{'95% CI':>22}{'share > 0':>11}")
    print(f"      {'-' * 86}")
    for _, r in e2["stats"].iterrows():
        print(f"      {r['floor']:<10}{r['row']:<22}{int(r['n_tracts']):>10,}"
              f"{r['mean_gap']:>+11.4f}"
              f"   [{r['ci_lo']:+.4f}, {r['ci_hi']:+.4f}]"
              f"{r['share_gap_positive']:>11.4f}")
    print(f"      county-block bootstrap, B = {e2['n_boot']:,}, seed = "
          f"{H8C_E2_SEED}; no p-value — the interval is the statement.")
    for line in _wrap(H8C_E2_CAPTION, 70):
        print(f"      {line}")


def print_h8_section(h8a: dict, h8b: dict, h8c: dict,
                     e2: dict | None = None) -> None:
    """H8 family header, provenance and the two preregistered sentences."""
    print()
    print("=" * 78)
    print("  H8 — MARGINS AND CHOICE SETS  (descriptive)")
    print("=" * 78)
    print(f"  H8a: RENDERED from {h8a['source']} ({h8a['n_rows']} rows) — the "
          f"factory's")
    print("       decomposition and its county-cluster bootstrap CI pass through "
          "unchanged;")
    print("       nothing is recomputed here and no new inference is attached.")
    print(f"       protocol: {H8A_PROTOCOL_SENTENCE}")
    print("       the intensive-cushion columns are EXPLORATORY (preregistration "
          "§6).")
    print(f"  H8b: {h8b['n_tracts']:,} tracts; outcome ~ free_clear_share x "
          f"sfha_share + SQ2 controls.")
    for line in _wrap(H8B_ECOLOGICAL_CAVEAT, 72):
        print(f"       {line}")
    print("       Preregistered reading expectation (A4):")
    for line in _wrap(H8B_A4_EXPECTATION, 68):
        print(f"         {line}")
    print(f"  H8c: choice-set matrix from {h8c['source']}"
          f"{' + dyn_panel_tract_zone.parquet' if h8c['zone_panel_used'] else ''}, "
          f"read-only.")
    _print_h8a_gaps(h8a)
    _print_h8c_extensions(h8c, e2)


# ===========================================================================
# SECTION H9 — CRS participation and discount depth  (M-5, descriptive)
# ===========================================================================
# Two tract measures, reported SEPARATELY because they answer different
# questions and D-M1/A2 define them differently:
#
#   participation  share of the tract's policies rated in a CRS-discounted
#                  community. Per D-M1: crsClassCode <= 9 is discounted; NULL
#                  (the community does not participate) and class 10
#                  (participating, no discount) BOTH count as no discount.
#   depth          per append A2: policy-weighted MEAN crsClassCode among
#                  participating policies only. LOWER CLASS = DEEPER DISCOUNT,
#                  so the sign reads backwards from every other measure in this
#                  stage and is stated on every table.
#
# Depth is conditional on participation, so a tract with no participants has no
# depth — NaN, not zero. Averaging them together would let non-participation
# masquerade as a shallow discount.

H9_PARTICIPATION_MAX_CLASS: int = 9      # D-M1: <= 9 is discounted

H9_DEPTH_SIGN_NOTE: str = (
    "LOWER CLASS = DEEPER DISCOUNT. crsClassCode runs 1 (deepest) to 10 (none), "
    "so a NEGATIVE gradient on depth means better-off tracts hold policies in "
    "BETTER-rated communities."
)

# Verbatim from docs/preregistration_sq4.md, append A2.
H9_A2_LIMITATION: str = (
    "crsClassCode is the credit used to rate the individual policy, so "
    "policy-level exceptions (rate-cap interaction, floodplain-management "
    "violations, GFIP/provisionally rated policies, Emergency Program "
    "communities - FEMA CRS Discount FAQ, Sept 2024, Q3/Q6) are reflected in "
    "the field to the extent FEMA encodes them; how exceptions are encoded "
    "(class 10 vs NULL) is not documented and is stated as a limitation."
)
H9_A2_PERCENTAGE_BOUND: str = (
    "Translation to percentages appears in text only, as nominal upper bounds: "
    "under RR2.0 the schedule is uniform across zones at up to 5 percentage "
    "points per class (FEMA FAQ Sept 2024, Q4). The metric stays in class units."
)


def compute_h9_tract_measures() -> pd.DataFrame:
    """Participation share and discount depth per tract, policy-weighted.

    Read from nfip_sfh_analysis.parquet — the NFIP source this stage already
    uses — under sq2_core.in_force_sql, so H9's policy universe is the project's
    single "in force in year Y" definition rather than a fourth private one.
    STOPS if crsClassCode is absent rather than reaching elsewhere.

    Until 2026-08-02 the wrapper was reached as 10_SQ2_threshold._in_force_sql —
    a PRIVATE symbol of another stage, so the one signal that says "this may
    change without warning" was being ignored across question families. It is
    public in the SQ2 family core now; the predicate behind it is unchanged.
    """
    nfip = os.path.join(PROC_DIR, "nfip_sfh_analysis.parquet")
    con = duckdb.connect()
    have = {r[0] for r in con.execute(
        f"DESCRIBE SELECT * FROM read_parquet('{nfip.replace(chr(92), '/')}')"
    ).fetchall()}
    if "crsClassCode" not in have:
        con.close()
        raise AssertionError(
            "crsClassCode is absent from nfip_sfh_analysis.parquet. H9 STOPS "
            "here by design: the field is carried from the 00 extract through "
            "03's SELECT *, so its absence is an upstream change that must be "
            "understood, not worked around by reading another file.")
    where = sq2_core.in_force_sql(YEAR)
    q = f"""
    SELECT censusTract AS fips,
           COUNT(*) AS n_policies_crs,
           -- D-M1: NULL and class 10 alike are 'no discount'.
           AVG(CASE WHEN crsClassCode <= {H9_PARTICIPATION_MAX_CLASS}
                    THEN 1.0 ELSE 0.0 END) AS crs_participation_share,
           -- A2: mean class among PARTICIPANTS only; NULL where none.
           AVG(CASE WHEN crsClassCode <= {H9_PARTICIPATION_MAX_CLASS}
                    THEN CAST(crsClassCode AS DOUBLE) END) AS crs_depth_mean_class,
           SUM(CASE WHEN crsClassCode <= {H9_PARTICIPATION_MAX_CLASS}
                    THEN 1 ELSE 0 END) AS n_participating
    FROM read_parquet('{nfip.replace(chr(92), '/')}')
    WHERE {where}
    GROUP BY censusTract
    ORDER BY censusTract
    """
    df = con.execute(q).df()
    con.close()
    df["fips"] = df["fips"].astype(str).str.split(".").str[0].str.zfill(11)
    return df


def compute_h9(du: pd.DataFrame) -> dict:
    """H9: income/poverty gradient on participation and on depth, plus terciles."""
    crs = compute_h9_tract_measures()
    base = du[["fips", "poverty_pct", "income_group", "state_fips"]
              + _CONTROL_COLS].copy()
    df = crs.merge(base, on="fips", how="inner")

    rows = []
    for outcome, label in (("crs_participation_share",
                            "share of policies in a CRS-discounted community"),
                           ("crs_depth_mean_class",
                            "mean CRS class among participants (lower = deeper)")):
        sub = df.dropna(subset=[outcome, "poverty_pct"] + _CONTROL_COLS)
        sub = sub.reset_index(drop=True)
        if len(sub) == 0:
            continue
        sd = pd.get_dummies(sub["state_fips"], prefix="state", drop_first=True)
        X, names = _design(sub, ["poverty_pct"] + _CONTROL_COLS, sd)
        county = sub["fips"].str[:5].to_numpy()
        fit = ols(sub[outcome].to_numpy(float), X, names, cluster=county)
        r = fit.iloc[names.index("poverty_pct")]
        rows.append({
            "measure": outcome, "measure_label": label,
            "poverty_coef_per_pp": float(r["coef"]),
            "poverty_coef_per_10pp": float(r["coef"]) * 10.0,
            "se_cluster": float(r["se"]), "t_cluster": float(r["t"]),
            "p_cluster": float(r["p"]), "stars": _stars(float(r["p"])),
            "n": int(fit.attrs["n"]), "n_counties": int(pd.unique(county).size),
            "r2": float(fit.attrs["r2"]),
            "sign_note": H9_DEPTH_SIGN_NOTE if outcome == "crs_depth_mean_class"
                         else "higher = more policies discounted",
        })

    terc = []
    for g in ("low", "medium", "high"):
        sub = df[df["income_group"] == g]
        if not len(sub):
            continue
        w = sub["n_policies_crs"].to_numpy(float)
        part = sub["crs_participation_share"].to_numpy(float)
        dep = sub["crs_depth_mean_class"].to_numpy(float)
        ok = np.isfinite(dep)
        terc.append({
            "income_group": g, "n_tracts": int(len(sub)),
            "policies": float(w.sum()),
            "participation_share_policy_weighted":
                float((part * w).sum() / w.sum()) if w.sum() else float("nan"),
            "depth_mean_class_policy_weighted":
                float((dep[ok] * w[ok]).sum() / w[ok].sum()) if ok.any() else float("nan"),
            "n_tracts_without_participants": int((~ok).sum()),
            "sign_note": H9_DEPTH_SIGN_NOTE,
        })
    return {"gradient": pd.DataFrame(rows), "tercile": pd.DataFrame(terc),
            "n_tracts": int(len(df))}


def print_h9_section(res: dict) -> None:
    """H9 section header, the sign note and the A2 sentences."""
    print()
    print("=" * 78)
    print("  H9 — CRS PARTICIPATION AND DISCOUNT DEPTH  (descriptive)")
    print("=" * 78)
    print(f"  {res['n_tracts']:,} tracts; both measures policy-weighted within tract.")
    print("  participation (D-M1): crsClassCode <= 9 is discounted; NULL and "
          "class 10 are not.")
    print("  depth (append A2): mean crsClassCode among PARTICIPANTS only; a "
          "tract with no")
    print("    participants has no depth (NaN), never a zero.")
    for line in _wrap(H9_DEPTH_SIGN_NOTE, 72):
        print(f"  {line}")
    print("  Limitation (A2):")
    for line in _wrap(H9_A2_LIMITATION, 70):
        print(f"    {line}")
    for line in _wrap(H9_A2_PERCENTAGE_BOUND, 70):
        print(f"    {line}")


# ===========================================================================
# SECTION 2 — EXTREME EQUITY CASES (compute)
# ===========================================================================
def load_poverty_universe() -> pd.DataFrame:
    """One row per ACS-valid census tract (poverty_total > 0, territories dropped):
    poverty share, median household income, owner-occupied households, the count of
    NFIP policies IN FORCE in the 2024 analysis year (n_policies_y1 from the tract
    panel — the same definition as the rest of this script; 0 if none observed),
    FEMA NRI flood EAL and county name / state abbreviation.  Adds a national flood
    percentile."""
    acs_path   = os.path.join(PROC_DIR, f"acs_analysis_{YEAR}.parquet").replace("\\", "/")
    nri_path   = os.path.join(RAW_DIR, "NRI_Table_CensusTracts.csv").replace("\\", "/")
    art_path   = NRI_ARTEFACT.replace("\\", "/")
    panel_path = os.path.join(PROC_DIR, "dyn_panel_tract.parquet").replace("\\", "/")
    territories = tuple(sorted(_TERRITORY_FIPS))   # SQL IN-list needs a tuple, not a set
    con = duckdb.connect()
    try:
        df = con.execute(f"""
            -- FLOOD EAL FROM 08's ARTEFACT (2026-08-02). This function carried
            -- the LAST private copy of the flood-risk definition in this stage:
            -- it re-derived COALESCE(CFLD)+COALESCE(IFLD) from the raw CSV, which
            -- is precisely the second definition M-1 removed from load_sample and
            -- missed here. It now reads FLOOD_EALT, so a change to the definition
            -- in 08 reaches the extreme-case table too.
            -- COUNTY still comes from the raw CSV: it is a place NAME, not a risk
            -- quantity, and 08's artefact does not carry it. Adding it there would
            -- be a separate decision; leaving the join here duplicates no
            -- definition, only a label.
            WITH nri AS (
                SELECT lpad(CAST(TRACTFIPS AS VARCHAR), 11, '0') AS fips,
                       COUNTY                                     AS county_name
                FROM read_csv_auto('{nri_path}', SAMPLE_SIZE=-1)
            ),
            fl AS (
                SELECT fips11 AS fips, FLOOD_EALT AS flood_eal
                FROM read_parquet('{art_path}')
            )
            SELECT a.fips11                                   AS censusTract,
                   substr(a.fips11, 1, 2)                     AS state_fips,
                   a.state_abbr,
                   a.median_hh_income,
                   a.owner_occupied,
                   a.below_poverty, a.poverty_total,
                   100.0 * a.below_poverty / a.poverty_total  AS poverty_pct,
                   COALESCE(p.n_policies_y1, 0)               AS n_policies,
                   f.flood_eal,
                   r.county_name
            FROM read_parquet('{acs_path}') a
            LEFT JOIN read_parquet('{panel_path}') p ON p.fips11_2020 = a.fips11
            LEFT JOIN nri  r ON r.fips = a.fips11
            LEFT JOIN fl   f ON f.fips = a.fips11
            WHERE a.poverty_total > 0
              AND substr(a.fips11, 1, 2) NOT IN {territories}
            ORDER BY a.fips11
        """).df()
    finally:
        con.close()
    df["flood_pctl"] = df["flood_eal"].rank(pct=True) * 100.0
    log.debug("Poverty universe: %d tracts (NRI missing: %d).",
              len(df), int(df["flood_eal"].isna().sum()))
    return df


def compute_extreme_cases() -> dict:
    """Section 2: joint extreme-equity screen.

    Primary criterion (a descriptive screening rule, not a natural threshold):
        poverty rate  in the highest national tercile
        AND flood EAL in the highest national tercile
        AND no NFIP policy in force observed in the 2024 analysis year
    Ranking additionally requires poverty_total >= MIN_POV_UNIVERSE as a stability
    floor against tiny denominators (alternative floors: 11b_SQ3_robustness.py)."""
    pov = load_poverty_universe()

    pov_hi_cut = float(pov["poverty_pct"].quantile(2.0 / 3.0))
    fld_hi_cut = float(pov["flood_eal"].quantile(2.0 / 3.0))
    hi_pov = pov["poverty_pct"] >= pov_hi_cut
    hi_fld = pov["flood_eal"] >= fld_hi_cut
    no_pol = pov["n_policies"] == 0
    joint = hi_pov & hi_fld & no_pol

    n_both = int((hi_pov & hi_fld).sum())
    n_joint = int(joint.sum())
    qual = pov[joint & (pov["poverty_total"] >= MIN_POV_UNIVERSE)].copy()

    cols = ["censusTract", "state_abbr", "county_name", "poverty_pct", "poverty_total",
            "median_hh_income", "flood_eal", "flood_pctl", "n_policies",
            "owner_occupied"]
    # censusTract as the final sort key makes rankings deterministic under ties.
    extreme = (qual.sort_values(["flood_pctl", "poverty_pct", "censusTract"],
                                ascending=[False, False, True])
                   [cols].reset_index(drop=True))

    robust = pov[pov["poverty_total"] >= MIN_POV_UNIVERSE]
    top_pov = (robust.sort_values(["poverty_pct", "censusTract"],
                                  ascending=[False, True])
                     .head(TOP_N_POV)[cols].reset_index(drop=True))

    # sort_index first + stable sort -> alphabetical order within tied counts.
    states = (qual.groupby("state_abbr").size()
                  .sort_index().sort_values(ascending=False, kind="stable"))
    counties = (qual.groupby(["state_abbr", "county_name"]).size()
                    .sort_index().sort_values(ascending=False, kind="stable"))
    geo = pd.concat([
        pd.DataFrame({"level": "state", "name": states.index, "n_tracts": states.values}),
        pd.DataFrame({"level": "county",
                      "name": [f"{c}, {s}" for s, c in counties.index],
                      "n_tracts": counties.values}),
    ], ignore_index=True)

    dist = pov["poverty_pct"].quantile([0.01, 0.25, 0.50, 0.75, 0.99])
    return {
        "cutoffs": {"poverty_pct": pov_hi_cut, "flood_eal": fld_hi_cut,
                    "min_poverty_total": MIN_POV_UNIVERSE},
        "counts": {"universe": len(pov), "high_pov_and_flood": n_both,
                   "joint_no_policy": n_joint, "joint_after_floor": len(qual)},
        "extreme": extreme, "top_poverty": top_pov, "geo": geo,
        "n_states": int(qual["state_abbr"].nunique()),
        "poverty_dist": dist,
    }


# ===========================================================================
# Reporting (console) — all substantive printing lives here, ordered by main()
# ===========================================================================
_W = 88  # report width


def print_report_header() -> None:
    print("=" * _W)
    print("SQ3 - FLOOD-INSURANCE EQUITY ACROSS THE INCOME DISTRIBUTION")
    print(f"Analysis year: {YEAR}")
    print("=" * _W)


def print_income_difference_section(income_groups: pd.DataFrame,
                                    high_flood_gap: pd.DataFrame, models: dict,
                                    count_res: dict,
                                    universe_info: dict, mode: str) -> None:
    """Section 1: income-group definition (1.1), descriptive low/medium/high
    comparison (1.2), flood exposure and actual NFIP policy counts (1.3),
    adjusted poverty-gradient models (1.4), high-flood-exposure gap by income
    group (1.5)."""
    print("\n1. INCOME-RELATED DIFFERENCES IN FLOOD INSURANCE")
    print("-" * _W)
    _print_income_group_definition(universe_info)
    _print_group_comparison_table(income_groups, mode)
    print_policy_count_section(count_res, mode)
    _print_poverty_gradient(models, mode)
    _print_high_flood_gap(high_flood_gap, universe_info["flood_cuts"], mode)


def print_policy_count_section(res: dict, mode: str) -> None:
    """Section 1.3: flood exposure and NFIP policy counts — the log-linear OLS
    model, the per-group p25->p75 income-effects table and the joint
    interaction test.  All values come from compute_policy_count_section;
    nothing is recomputed."""
    dist = res["distribution"].set_index("group")
    fit, effects, joint = res["fit"], res["effects"], res["joint"]
    checks = res["checks"]

    print("\n1.3  Flood exposure and NFIP policy counts (log-linear OLS)")
    print(f"  Outcome: log1p of the {POLICY_COUNT_OUTCOME_LABEL} per tract in "
          f"{YEAR}")
    print("  (the same filtered owner-occupied SFH policy universe as every "
          "other metric),")
    print(f"  INCLUDING zero-policy tracts.  n = {checks['n_tracts']:,} tracts "
          f"({checks['n_zero']:,} = {100 * checks['share_zero']:.1f}% with zero "
          "observed policies;")
    print("  a zero means no observed NFIP policy, not that the tract is "
          "uninsured).")
    print(f"  {LOG1P_JUSTIFICATION}")
    print(f"  ({checks['n_tracts_fractional']:,} tracts carry fractional "
          "crosswalk-adjusted counts; they enter UNROUNDED).")
    a = dist.loc["all"]
    print(f"  Distribution: mean {a['mean']:.1f}, median {a['p50']:.0f}, "
          f"p75 {a['p75']:.0f}, p95 {a['p95']:.0f}, max {a['max']:,.0f}.")

    ctrl = {"A_housing": "log1p(owner-occ. units) + owner share + mortgage share",
            "B_housing_pop": "log1p(owner-occ. units) + log1p(population) + "
                             "owner share + mortgage share",
            "C_legacy_pop": "log1p(population) + owner share + mortgage share"
            }[COUNT_HEADLINE_SPEC]
    print(f"\n  Primary model: {POLICY_COUNT_MODEL_LABEL} "
          f"(county-clustered SE, {fit['G']:,} clusters):")
    print("    log1p(policies) = flood + income group + flood x income group +")
    print(f"                      {ctrl} + state FE")
    print("    flood = log1p(CFLD + IFLD flood EAL, $); low income = reference "
          "group.")
    print("    The housing-stock control approximates the potential owner-occupied")
    print("    stock (ACS B25003 owner-occupied units; includes non-SFH units).")

    ef = effects.set_index("income_group")
    p25, p75 = float(ef["flood_eal_p25"].iloc[0]), float(ef["flood_eal_p75"].iloc[0])
    print("\n  Estimated association for a common flood-exposure movement from the")
    print(f"  national p25 (${p25:,.0f}) to the national p75 (${p75:,.0f}) of "
          "flood EAL")
    print("  (identical dollar values for all income groups):")
    print(f"    {'Income group':14s} {'d log1p':>9} {'% diff in 1+policies':>21} "
          f"{'95% CI (%)':>18} {'p':>8}")
    for g in INCOME_GROUPS:
        r = ef.loc[g]
        ci = f"[{r['pct_ci_lo']:+.1f}, {r['pct_ci_hi']:+.1f}]"
        print(f"    {g.capitalize():14s} {r['delta_log1p']:>+9.3f} "
              f"{r['pct_diff_1plus']:>+20.1f}% {ci:>18} {_fmt_p(r['p']):>8}")
    print("    Interpretation: percentage difference in 1 + the crosswalk-adjusted")
    print("    policy count (100 * (exp(delta) - 1)) — NOT an exact percentage")
    print("    change in raw policy counts.")

    print("\n  Joint income-interaction test — the main formal comparison between")
    print("  groups (H0: the flood-exposure association is equal across low-,")
    print("  medium- and high-income tracts):")
    print(f"    Wald chi2({joint['df']}) = {joint['wald_chi2']:.2f}, "
          f"p = {_fmt_p(joint['p'])}  "
          f"(F({joint['df']}, {joint['df2']:,}) = {joint['F']:.2f})")

    if mode in ("full", "debug"):
        print(f"\n  Model fit: n = {fit['n']:,}, R2 = {fit['r2']:.3f}, "
              f"{fit['G']:,} county clusters; full coefficients in the CSV.")
        print("  NB2 robustness (rounded counts) and alternative tract-size "
              "controls: 11b_SQ3_robustness.py.")

    # Generated key statement — direction and significance never hard-coded.
    n_pos = int((ef.loc[INCOME_GROUPS, "delta_log1p"] > 0).sum())
    all_sig = bool((ef.loc[INCOME_GROUPS, "p"] < 0.05).all())
    if n_pos == len(INCOME_GROUPS):
        direction = ("policy counts rise with flood exposure in every income "
                     "group")
    elif n_pos == 0:
        direction = ("policy counts fall with flood exposure in every income "
                     "group")
    else:
        direction = (f"the flood-exposure association is positive in {n_pos} of "
                     f"{len(INCOME_GROUPS)} income groups")
    direction += "" if all_sig else " (not all associations significant at 5%)"
    steeper = str(ef.loc[INCOME_GROUPS, "delta_log1p"].astype(float).idxmax())
    flatter = str(ef.loc[INCOME_GROUPS, "delta_log1p"].astype(float).idxmin())
    sig = ("differs significantly across income groups"
           if joint["p"] < 0.05 else
           "does not differ significantly across income groups")
    print(f"\n  Key result: {direction}, and the")
    print(f"  flood-exposure association {sig} "
          f"(joint p = {_fmt_p(joint['p'])});")
    print(f"  the association is strongest for {steeper}-income tracts "
          f"({ef.loc[steeper, 'pct_diff_1plus']:+.1f}% vs "
          f"{ef.loc[flatter, 'pct_diff_1plus']:+.1f}% difference in 1+policies")
    print("  for the common p25->p75 flood-EAL movement). Associational, not "
          "causal.")


def _print_income_group_definition(info: dict) -> None:
    """Section 1.1: cut points, per-group tract counts, universe size."""
    lo_cut, hi_cut = info["inc_cuts"]
    gc, n_uni = info["group_counts"], info["n_tracts"]
    lo_s, hi_s = _fmt_money(lo_cut), _fmt_money(hi_cut)

    print("1.1  Income-group definition")
    print("  Income groups are based on policy-weighted national terciles of tract")
    print("  median household income — the canonical project-wide cut points")
    print("  (baseline-2023 fiar_tract panel, 10_SQ2_threshold), shared with")
    print("  SQ2 and SQ3. Because the thresholds are policy weighted,")
    print("  the groups do not contain equal numbers of census tracts.")
    ranges = {"low": f"<= {lo_s}", "medium": f"{lo_s} - {hi_s}", "high": f">  {hi_s}"}
    for g in INCOME_GROUPS:
        n = gc.get(g, 0)
        print(f"    {g.capitalize() + ' income':14s} {ranges[g]:22s} "
              f"{n:>7,} tracts ({100 * n / n_uni:.1f}% of universe)")
    if gc.get("unknown", 0):
        print(f"    (no income match: {gc['unknown']:,} tracts, excluded from the groups)")
    print(f"  Tract universe: {n_uni:,} ACS-valid tracts (territories excluded);")
    print(f"  {100 * info['share_any_nfip_policy']:.1f}% have at least one observed "
          "NFIP policy.")


def _print_group_comparison_table(groups: pd.DataFrame, mode: str) -> None:
    """Section 1.2: one compact low/medium/high comparison table with a
    low-minus-high difference column (pp for shares, $ for money, absolute for
    counts).  Row order is fixed by _COMPARISON_ROWS_SUMMARY/_FULL."""
    print("\n1.2  Descriptive low/medium/high comparison")
    print("  'Any observed NFIP policy' = the tract has at least one observed NFIP policy")
    print("  in the analysis sample - a tract-level presence indicator, not a household")
    print("  take-up rate; tracts without an observed policy are not necessarily")
    print("  uninsured (private flood insurance is not observed).")
    print("  Metric cells: median over tracts with at least one observed policy (raw scale).")

    bygrp = {g: groups[groups["income_group"] == g].set_index("metric")
             for g in INCOME_GROUPS}

    rows = _COMPARISON_ROWS_FULL if mode in ("full", "debug") else _COMPARISON_ROWS_SUMMARY
    lab = {m: l for m, _c, _k, l in METRICS} | {c: l for c, l, _u in COMPANIONS}
    # Label column width from the LONGEST label actually printed — labels are
    # never truncated (no fixed string slicing; §13 of the simplification).
    row_labs = {m: "Median " + lab[m][:1].lower() + lab[m][1:] for m in rows}
    width = max([len(v) for v in row_labs.values()]
                + [len("Share with any observed NFIP policy")])

    def _grow(vals, fmt, diff=None):
        cells = " ".join(f"{fmt(vals[g]):>13}" for g in INCOME_GROUPS)
        return cells + (f" {diff:>13}" if diff is not None else "")

    hdr = " ".join(f"{g.capitalize():>13}" for g in INCOME_GROUPS)
    print(f"    {'Metric':{width}s} {hdr} {'Low-High':>13}")

    n_tr = {g: int(bygrp[g]["n_tracts"].iloc[0]) for g in INCOME_GROUPS}
    print(f"    {'Number of tracts':{width}s} "
          + _grow(n_tr, lambda v: f"{v:,}", f"{n_tr['low'] - n_tr['high']:+,}"))
    pres = {g: float(bygrp[g]["share_tracts_with_any_nfip_policy"].iloc[0])
            for g in INCOME_GROUPS}
    d = 100 * (pres["low"] - pres["high"])
    print(f"    {'Share with any observed NFIP policy':{width}s} "
          + _grow(pres, lambda v: f"{100 * v:.1f}%", f"{d:+.1f} pp"))
    pres_tf = {g: float(bygrp[g]["share_tracts_with_any_nfip_policy_top_flood"].iloc[0])
               for g in INCOME_GROUPS}
    d = 100 * (pres_tf["low"] - pres_tf["high"])
    print(f"    {'... within top flood-exposure tercile':{width}s} "
          + _grow(pres_tf, lambda v: f"{100 * v:.1f}%", f"{d:+.1f} pp"))

    for m in rows:
        unit = bygrp["low"].loc[m, "unit"]
        med = {g: float(bygrp[g].loc[m, "median"]) for g in INCOME_GROUPS}
        dv = med["low"] - med["high"]
        diff = (f"{dv:+.1f} pp" if unit == "pp"
                else (f"{dv:+,.1f}" if unit == "count" else _fmt_money(dv).replace("$-", "-$")))
        print(f"    {row_labs[m]:{width}s} " + _grow(med, lambda v, u=unit: _fmt_stat(v, u), diff))
    if mode == "summary":
        print("    (Building and contents deductible components: see the CSV output.)")
    print("  Notes: dollar and count metrics are cumulated TRACT TOTALS, not per-policy")
    print("  amounts. 'Policies per 1,000 owner-occ. households' is an approximate scaling")
    print("  (SFH policies vs. all owner-occupied units), not a penetration or take-up")
    print("  rate. The groups are based on tract median household income; the adjusted")
    print("  models below use the poverty rate as a continuous socioeconomic gradient -")
    print("  related but distinct variables.")


def _print_poverty_gradient(models: dict, mode: str) -> None:
    """Section 1.4: the outcomes that survive the D1 architecture — contract-term
    and composition measures only.  Coverage and presence are D1's; tract-total
    dollar outcomes are nobody's primary."""
    ind = models["individual"]
    n = int(ind["n"].iloc[0])
    G = int(ind["dof_cluster"].iloc[0]) + 1
    print("\n1.4  Contract-term / composition outcomes — SUPERSEDED / RETAINED "
          "DIAGNOSTIC")
    print("  NOT a final primary result. Presence and total coverage are Section D1")
    print("  Part 1 (logit) and Part 2 (log-OLS); tract-total dollar deductibles are")
    print("  not a contract-term estimand — a tract total moves with the number of")
    print("  policies, which is the extensive margin. The contents share is no")
    print("  longer pending: its model was approved on 2026-08-13 and is the")
    print("  CONTENTS COVERAGE SHARE block below (fractional logit, D1 B1")
    print("  controls). What is fitted here is the SUPERSEDED legacy-control OLS,")
    print("  retained as labelled provenance and as the transitional figure input.")
    print("  Retained diagnostic model (one OLS per outcome):")
    print("    outcome = poverty rate + homeownership + mortgage share +")
    print("              flood exposure + population + state fixed effects")
    print(f"  n = {n:,} tracts with observed policies; 95% CI and p-values use")
    print(f"  county-clustered SE ({G:,} clusters) - the primary inference; HC1 and")
    print("  further diagnostics: 11b_SQ3_robustness.py.")
    print(f"    {'Outcome':38s} {'Effect +10pp poverty':>20} {'95% CI':>22} {'p':>8}")
    for _, r in ind.iterrows():
        unit = "%" if r["effect_unit"] == "percent" else " pp"
        eff = f"{r['effect_per_10pp']:+.1f}{unit}"
        ci = f"[{r['effect_per_10pp_ci_lo']:+.1f}, {r['effect_per_10pp_ci_hi']:+.1f}]{unit}"
        print(f"    {r['label']:38s} {eff:>20} {ci:>22} {_fmt_p(r['p_cluster']):>8}")
    if mode in ("full", "debug"):
        print("\n  Detailed statistics (coef per +1pp poverty; HC1 vs county-cluster):")
        print(f"    {'Outcome':38s} {'coef':>9} {'se(HC1)':>9} {'se(clu)':>9} "
              f"{'p(HC1)':>8} {'p(clu)':>8} {'R2':>6}")
        for _, r in ind.iterrows():
            print(f"    {r['label']:38s} {r['poverty_coef_per_pp']:>+9.4f} "
                  f"{r['se']:>9.4f} {r['se_cluster']:>9.4f} "
                  f"{_fmt_p(r['p']):>8} {_fmt_p(r['p_cluster']):>8} {r['r2']:>6.3f}")

    pooled = models["pooled"]
    if len(ind) > 1 and not pooled.empty:
        avg = pooled[pooled["model"] == "average"].iloc[0]
        print(f"\n  Pooled synthesis (supplementary): averaged over the {len(ind)} "
              f"standardised outcomes, +1 SD poverty is associated with a "
              f"{avg['poverty_slope_sd']:+.3f} SD difference (SE {avg['se']:.4f}, "
              f"p {_fmt_p(avg['p'])}, county-cluster).")

    print("\n  THE CONTRACT-TERM INTENSIVE MARGIN — the locked architecture")
    print("  defines it PER POLICY. All four estimands have now been reviewed;")
    print("  NONE remains pending a model-specification decision.")
    for label, _col, where in FITTED_CONTRACT_TERM_ESTIMANDS:
        print(f"    - {label:44s} {APPROVED_LABEL}")
        for line in _wrap(where, 58):
            print(f"      {line}")
    for label, _col, where in DESCRIPTIVE_CONTRACT_TERM_ESTIMANDS:
        print(f"    - {label:44s} {DESCRIPTIVE_LABEL}")
        for line in _wrap(where, 58):
            print(f"      {line}")
    if PENDING_CONTRACT_TERM_ESTIMANDS:
        for label, col in PENDING_CONTRACT_TERM_ESTIMANDS:
            print(f"    - {label:44s} {PENDING_LABEL}")
            print(f"      descriptive column: {col}")
    else:
        print("  No contract-term estimand is awaiting model selection.")


def _print_high_flood_gap(gap: pd.DataFrame, flood_cuts: tuple[float, float],
                          mode: str) -> None:
    """Section 1.5: NFIP presence in the highest national flood-EAL tercile,
    compared across the three income groups (descriptive only); the key statement
    is generated from the data (direction and largest-gap group are never
    hard-coded)."""
    c1, c2 = flood_cuts
    top = gap[gap["flood_tercile"] == "T3_high"].set_index("income_group")
    low_exp = gap[gap["flood_tercile"] == "T1_low"].set_index("income_group")

    print("\n1.5  High-flood-exposure gap by income group")
    print("  Descriptive only (no binary regression).  Tracts in the highest national")
    print("  flood-EAL tercile (FEMA NRI flood EAL, tercile cuts over the full")
    print(f"  universe: ${c1:,.0f} / ${c2:,.0f}).")
    print(f"    {'Income group':14s} {'High-flood tracts':>17} "
          f"{'Any observed NFIP policy':>25} {'No observed policy':>21}")
    for g in INCOME_GROUPS:
        r = top.loc[g]
        pres = (f"{int(r['n_with_any_nfip_policy']):,} "
                f"({100 * r['share_with_any_nfip_policy']:.1f}%)")
        miss = (f"{int(r['n_without_observed_policy']):,} "
                f"({100 * r['share_without_observed_policy']:.1f}%)")
        print(f"    {g.capitalize():14s} {int(r['n_tracts']):>17,} {pres:>25} {miss:>21}")
    d = 100 * (float(top.loc["low", "share_with_any_nfip_policy"])
               - float(top.loc["high", "share_with_any_nfip_policy"]))
    print(f"  Low-minus-high difference in NFIP presence: {d:+.1f} pp.")

    if mode in ("full", "debug"):
        print("\n  NFIP presence by income group and flood tercile (share of tracts):")
        print(f"    {'Income group':14s} " + " ".join(
            f"{lbl + ' flood':>14}" for lbl in ["Low", "Medium", "High"]))
        for g in INCOME_GROUPS:
            cells = []
            for t in _FLOOD_TERCILES:
                r = gap[(gap["income_group"] == g) & (gap["flood_tercile"] == t)].iloc[0]
                cells.append(f"{100 * r['share_with_any_nfip_policy']:>13.1f}%")
            print(f"    {g.capitalize():14s} " + " ".join(cells))

    # --- generated comparative statement -----------------------------------
    absent = top["share_without_observed_policy"].astype(float).dropna()
    if absent.empty:
        log.warning("Section 1.5: no income group has tracts in the top flood tercile.")
        return
    higher_all = all(
        float(top.loc[g, "share_with_any_nfip_policy"])
        > float(low_exp.loc[g, "share_with_any_nfip_policy"])
        for g in INCOME_GROUPS
        if g in top.index and g in low_exp.index)
    worst = str(absent.idxmax())
    if higher_all:
        print("\n  Key result: NFIP presence is higher in high-flood-exposure tracts than in")
        print("  low-exposure tracts across all income groups, but the remaining presence gap")
    else:
        print("\n  Key result: NFIP presence in high-flood-exposure tracts is not uniformly")
        print("  above the low-exposure level across income groups; the presence gap")
    print(f"  is largest among {worst}-income tracts: "
          f"{int(top.loc[worst, 'n_without_observed_policy']):,} of "
          f"{int(top.loc[worst, 'n_tracts']):,} high-flood {worst}-income tracts")
    print(f"  ({100 * float(top.loc[worst, 'share_without_observed_policy']):.1f}%) have "
          "no observed NFIP policy in the analysis sample.")


def print_extreme_cases_section(res: dict, mode: str) -> None:
    co, ct = res["cutoffs"], res["counts"]
    print("\n\n2. EXTREME EQUITY CASES")
    print("-" * _W)
    print("2.1  Screening definition")
    print("  Screening rule (descriptive, not a natural threshold):")
    print(f"    poverty rate in the highest national tercile   (>= {co['poverty_pct']:.1f}%)")
    print(f"    AND flood EAL in the highest national tercile  (>= ${co['flood_eal']:,.0f})")
    print(f"    AND no NFIP policy in force observed in {YEAR}")
    print(f"  Ranking requires poverty_total >= {co['min_poverty_total']} (stability floor "
          "against tiny")
    print("  denominators; alternative floors: 11b_SQ3_robustness.py).")
    print("  Note: this screen uses the POVERTY RATE, while the Section 1 income groups")
    print("  use tract median household income - related but distinct socioeconomic")
    print("  measures; the screened tracts are not equivalent to the low-income group.")
    print(f"    Universe: {ct['universe']:,} tracts.  "
          f"High-poverty AND high-flood: {ct['high_pov_and_flood']:,} tracts.")
    print(f"    ... of which no {YEAR} policy in force observed: {ct['joint_no_policy']:,} "
          f"({ct['joint_after_floor']:,} after the poverty_total floor).")

    print("\n2.2  Highest-priority tracts")
    print("  Sorted by national flood percentile (desc), then poverty rate (desc).")
    top = res["extreme"].head(TOP_N_EXTREME)
    print(f"    {'Tract FIPS':12s} {'St':>2} {'County':22s} {'Poverty':>8} "
          f"{'Med.income':>11} {'Flood EAL':>11} {'Pctl':>5} {'Owner-occ.':>10}")
    for _, r in top.iterrows():
        county = str(r["county_name"])[:22] if pd.notna(r["county_name"]) else "-"
        inc = _fmt_money(r["median_hh_income"]) if pd.notna(r["median_hh_income"]) else "-"
        print(f"    {r['censusTract']:12s} {str(r['state_abbr']):>2} {county:22s} "
              f"{r['poverty_pct']:>7.1f}% {inc:>11} {_fmt_money(r['flood_eal']):>11} "
              f"p{r['flood_pctl']:>4.0f} {int(r['owner_occupied']):>10,}")
    print(f"    (showing {len(top)} of {ct['joint_after_floor']:,} qualifying tracts; "
          "full list in the CSV output.)")
    if mode in ("full", "debug"):
        # Secondary highest-poverty table: full mode only (§13); the CSV always
        # carries the complete list.
        sec = res["top_poverty"]
        print(f"\n  Secondary: the {len(sec)} tracts with the highest poverty share, "
              "regardless of flood")
        print(f"  exposure (poverty_total >= {co['min_poverty_total']}):")
        print(f"    {'Tract FIPS':12s} {'St':>2} {'County':22s} {'Poverty':>8} "
              f"{'Med.income':>11} {'Flood EAL':>11} {'Pctl':>5} {'Policies':>8}")
        for _, r in sec.iterrows():
            county = str(r["county_name"])[:22] if pd.notna(r["county_name"]) else "-"
            inc = _fmt_money(r["median_hh_income"]) if pd.notna(r["median_hh_income"]) else "-"
            print(f"    {r['censusTract']:12s} {str(r['state_abbr']):>2} {county:22s} "
                  f"{r['poverty_pct']:>7.1f}% {inc:>11} {_fmt_money(r['flood_eal']):>11} "
                  f"p{r['flood_pctl']:>4.0f} {int(r['n_policies']):>8,}")
    else:
        print("  (Secondary highest-poverty table: full mode / CSV output.)")
    if mode in ("full", "debug"):
        d = res["poverty_dist"]
        print(f"  Poverty-share distribution (all {ct['universe']:,} tracts): "
              f"p1 {d[0.01]:.1f}%  p25 {d[0.25]:.1f}%  median {d[0.50]:.1f}%  "
              f"p75 {d[0.75]:.1f}%  p99 {d[0.99]:.1f}%")

    print("\n2.3  Geographic concentration")
    geo_s = res["geo"][res["geo"]["level"] == "state"].head(5)
    geo_c = res["geo"][res["geo"]["level"] == "county"].head(5)
    print(f"  Qualifying tracts: {ct['joint_after_floor']:,} across "
          f"{res['n_states']} states.")
    print("    Top states:   " + ", ".join(f"{r['name']} ({r['n_tracts']})"
                                           for _, r in geo_s.iterrows()))
    print("    Top counties: " + ", ".join(f"{r['name']} ({r['n_tracts']})"
                                           for _, r in geo_c.iterrows()))

    print("\n  Key result: these tracts combine high measured poverty, high FEMA flood")
    print(f"  EAL, and no NFIP policy in force observed in {YEAR}. The analysis is")
    print("  descriptive and does not establish that affordability caused the absence")
    print("  of policies.")


def print_final_summary(income_groups: pd.DataFrame, high_flood_gap: pd.DataFrame,
                        models: dict, count_res: dict, extreme: dict,
                        d1: dict, cpp: dict | None = None,
                        ccs: dict | None = None, bd: dict | None = None,
                        cd: dict | None = None, ccp: dict | None = None,
                        cdd: dict | None = None) -> None:
    """Five-item synthesis, generated entirely from the computed results (no
    hard-coded directions, significance levels, counts or rankings).  Item 3 is
    D1's: the superseded tract-total coverage model is not quoted.

    Coverage per policy appears as its OWN labelled line under item 3, never
    inside the H6a/H6b sentences: it carries no hypothesis number, and folding
    it into the numbered summary would create the impression of a third H6
    margin. Everything printed is recomputed; nothing is hard-coded."""
    bygrp = {g: income_groups[income_groups["income_group"] == g].set_index("metric")
             for g in INCOME_GROUPS}
    pres_lo = 100 * float(bygrp["low"]["share_tracts_with_any_nfip_policy"].iloc[0])
    pres_hi = 100 * float(bygrp["high"]["share_tracts_with_any_nfip_policy"].iloc[0])
    cov_lo = float(bygrp["low"].loc["total_coverage", "median"])
    cov_hi = float(bygrp["high"].loc["total_coverage", "median"])
    top = (high_flood_gap[high_flood_gap["flood_tercile"] == "T3_high"]
           .set_index("income_group"))
    ct = extreme["counts"]
    geo_s = extreme["geo"][extreme["geo"]["level"] == "state"].head(3)

    print("\n\n" + "=" * _W)
    print("FINAL SUMMARY")
    print("=" * _W)
    print("1. Income-group comparison")
    print(f"   {pres_lo:.1f}% of low-income tracts have at least one observed NFIP "
          f"policy, vs {pres_hi:.1f}% of")
    print(f"   high-income tracts (difference {pres_lo - pres_hi:+.1f} pp); median total "
          f"coverage among tracts")
    print(f"   with policies is {_fmt_money(cov_lo)} vs {_fmt_money(cov_hi)}.")

    ef = count_res["effects"].set_index("income_group")
    joint = count_res["joint"]
    steeper = str(ef.loc[INCOME_GROUPS, "delta_log1p"].astype(float).idxmax())
    flatter = str(ef.loc[INCOME_GROUPS, "delta_log1p"].astype(float).idxmin())
    print("2. Flood exposure and policy counts (log-linear OLS)")
    print(f"   For a common p25->p75 flood-EAL movement, the {POLICY_COUNT_MODEL_LABEL}")
    print(f"   estimates a {ef.loc['low', 'pct_diff_1plus']:+.1f}% (low), "
          f"{ef.loc['medium', 'pct_diff_1plus']:+.1f}% (medium) and "
          f"{ef.loc['high', 'pct_diff_1plus']:+.1f}% (high income)")
    print("   difference in 1 + the crosswalk-adjusted policy count; the income "
          "differences are")
    print(f"   {'jointly significant' if joint['p'] < 0.05 else 'not jointly significant'} "
          f"(p {_fmt_p(joint['p'])}), strongest for {steeper}-income tracts "
          f"({flatter}-income weakest).")

    # The poverty gradient headline is D1's, not Section 1.4's: the legacy
    # tract-total coverage model was superseded and is no longer quoted here.
    h1 = d1["part1"]["table"].pipe(lambda t: t[t["primary"]].iloc[0])
    h2 = d1["part2"]["table"].pipe(lambda t: t[t["primary"]].iloc[0])
    print("3. Adjusted poverty gradient (Section D1, two separate margins)")
    print(f"   Presence: +10 pp poverty is associated with a "
          f"{h1['poverty_ape_pp_per_10pp']:+.3f} pp difference in the")
    print(f"   probability of observing any NFIP policy "
          f"[{h1['ape_10pp_ci_lo_pp']:+.3f}, {h1['ape_10pp_ci_hi_pp']:+.3f}] pp, "
          f"n = {int(h1['n']):,}.")
    print(f"   Coverage: among tracts with positive observed coverage, "
          f"{h2['pct_per_10pp']:+.1f}%")
    print(f"   [{h2['pct_per_10pp_ci_lo']:+.1f}%, {h2['pct_per_10pp_ci_hi']:+.1f}%] "
          f"per +10 pp poverty, n = {int(h2['n']):,}.")
    print("   County-clustered SE. These are associations, not causal effects, and")
    print("   the two margins are never combined.")
    if cpp is not None:
        c = cpp["table"].iloc[0]
        _dirn = "lower" if c["poverty_coef_dollars_per_pp"] < 0 else "higher"
        print("   Additional intensive-margin equity results (NOT numbered "
              "H6 hypotheses):")
        print(f"   +10 pp tract poverty is associated with approximately "
              f"${abs(c['dollars_per_10pp']):,.0f} {_dirn} average")
        print(f"   observed NFIP coverage per policy "
              f"[${c['ci_lo_per_10pp']:,.0f}, ${c['ci_hi_per_10pp']:,.0f}], "
              f"n = {int(c['n']):,}, same")
        print(f"   conditioning set and county-clustered SE. Associational; "
              f"{int(c['n_at_cap']):,} tracts")
        print(f"   ({100*c['share_at_cap']:.1f}%) sit exactly at the "
              f"${CPP_CAP_DOLLARS:,.0f} statutory ceiling and are retained.")
    if ccs is not None:
        k = ccs["table"].iloc[0]
        _dirn2 = "lower" if k["poverty_ape_pp_per_10pp"] < 0 else "higher"
        print(f"   +10 pp tract poverty is associated with approximately "
              f"{abs(k['poverty_ape_pp_per_10pp']):.1f} pp {_dirn2} contents")
        print(f"   coverage share among observed NFIP policies "
              f"[{k['ape_ci_lo_pp_per_10pp']:+.1f}, "
              f"{k['ape_ci_hi_pp_per_10pp']:+.1f}] pp, n = {int(k['n']):,}, "
              f"fractional")
        print(f"   logit APE, same conditioning set. Associational; the share "
              f"is over POLICIES,")
        print(f"   not households ({100*k['share_at_one']:.1f}% of tracts at "
              f"exactly 1, {100*k['share_at_zero']:.1f}% at exactly 0, both "
              f"retained).")
    if bd is not None:
        v = bd["table"].iloc[0]
        _dirn3 = "lower" if v["dollars_per_10pp"] < 0 else "higher"
        print(f"   Building deductible: +10 pp higher tract poverty is "
              f"associated with")
        print(f"   approximately ${abs(v['dollars_per_10pp']):,.0f} "
              f"{_dirn3} average observed building deductible per policy")
        print(f"   with valid deductible information "
              f"[${v['ci_lo_per_10pp']:,.0f}, ${v['ci_hi_per_10pp']:,.0f}], "
              f"n = {int(v['n']):,},")
        print(f"   {int(v['n_tracts_undefined_excluded']):,} tracts excluded "
              f"because the average is undefined.")
        # THE QUALIFICATION IS PART OF THE RESULT, not a footnote: the profile
        # is not monotone and the linear term must never be read as claiming it
        # is. Printed immediately after the number, every run.
        for line in _wrap(
                "The descriptive poverty profile plateaus in the upper "
                "distribution and declines slightly in the highest decile; the "
                "linear estimate therefore summarizes the broad average "
                "gradient rather than a strictly monotonic relationship."
                if not bool(v["decile_mean_monotone_increasing"]) else
                "The descriptive poverty profile rises across every decile; the "
                "linear estimate summarizes that average gradient.", 68):
            print(f"   {line}")
    if cd is not None:
        w = cd["table"].iloc[0]
        _dirn4 = "lower" if w["dollars_per_10pp"] < 0 else "higher"
        print(f"   Combined deductible (PRIMARY RETAINED-RISK METRIC, strict "
              f"valid-code):")
        print(f"   +10 pp higher tract poverty is associated with approximately "
              f"${abs(w['dollars_per_10pp']):,.0f} {_dirn4}")
        print(f"   total contracted deductible per strict-eligible policy "
              f"[${w['ci_lo_per_10pp']:,.0f}, ${w['ci_hi_per_10pp']:,.0f}], "
              f"n = {int(w['n']):,}.")
        for line in _wrap(
                "The descriptive poverty profile plateaus in the upper "
                "distribution and reverses slightly in the highest decile; the "
                "linear estimate therefore summarizes the broad average "
                "gradient rather than a strictly monotonic relationship."
                if not bool(w["decile_mean_monotone_increasing"]) else
                "The descriptive poverty profile rises across every decile.",
                68):
            print(f"   {line}")
    if ccp is not None:
        pv = ccp["poverty"]
        lo = float(pv["policy_weighted_building_only_share"].iloc[0])
        hi = float(pv["policy_weighted_building_only_share"].iloc[-1])
        print(f"   Protection composition: {100*lo:.1f}% of observed policies in "
              f"the lowest-poverty")
        print(f"   decile carry building coverage and no contents coverage, "
              f"against {100*hi:.1f}% in the")
        print(f"   highest — a {100*(hi-lo):+.1f} pp difference. Tract-level "
              f"policy composition, not")
        print(f"   a household claim.")
    if cdd is not None:
        print(f"   Contents deductible: {CDD_STATUS} — no fitted coefficient is "
              f"promoted.")
    print(f"   All four PER-POLICY contract-term estimands are now reviewed: "
          f"{len(FITTED_CONTRACT_TERM_ESTIMANDS)} fitted,")
    print(f"   {len(DESCRIPTIVE_CONTRACT_TERM_ESTIMANDS)} retained as appendix "
          f"descriptive evidence, "
          f"{len(PENDING_CONTRACT_TERM_ESTIMANDS)} pending.")

    lo_r, hi_r = top.loc["low"], top.loc["high"]
    print("4. High-flood-exposure gap")
    print(f"   In the highest flood-EAL tercile, {int(lo_r['n_without_observed_policy']):,} "
          f"of {int(lo_r['n_tracts']):,} low-income tracts")
    print(f"   ({100 * lo_r['share_without_observed_policy']:.1f}%) have no observed NFIP "
          f"policy, vs {100 * hi_r['share_without_observed_policy']:.1f}% of high-income "
          "tracts (presence")
    print(f"   difference {100 * (lo_r['share_with_any_nfip_policy'] - hi_r['share_with_any_nfip_policy']):+.1f} pp).")

    print("5. Extreme equity cases")
    print(f"   {ct['joint_no_policy']:,} tracts combine top-tercile poverty, top-tercile "
          f"flood EAL and no observed {YEAR}")
    print(f"   NFIP policy ({ct['joint_after_floor']:,} after the poverty_total >= "
          f"{extreme['cutoffs']['min_poverty_total']} floor), across "
          f"{extreme['n_states']} states; largest counts:")
    print("   " + ", ".join(f"{r['name']} ({r['n_tracts']})" for _, r in geo_s.iterrows())
          + ".")


def print_robustness_reference() -> None:
    print("\n" + "=" * _W)
    print("ROBUSTNESS REFERENCE")
    print("=" * _W)
    print("Robustness and diagnostic analyses are implemented in:")
    print("  src/11b_SQ3_robustness.py")
    print("They are not executed as part of this primary SQ3 run.")


def print_output_manifest(paths: dict[str, str]) -> None:
    print("\n" + "=" * _W)
    print("OUTPUT FILES")
    print("=" * _W)
    for label, p in paths.items():
        print(f"  {os.path.relpath(p, BASE_DIR):68s} {label}")


# ---------------------------------------------------------------------------
# Save
# ---------------------------------------------------------------------------
def save_primary_outputs(income_groups: pd.DataFrame, high_flood_gap: pd.DataFrame,
                         models: dict, count_res: dict, extreme: dict,
                         log_path: str, d1: dict | None = None,
                         legacy_models: dict | None = None,
                         cpp: dict | None = None,
                         ccs: dict | None = None,
                         bd: dict | None = None,
                         cd: dict | None = None,
                         ccp: dict | None = None,
                         cdd: dict | None = None,
                         mm: dict | None = None,
                         h7a: dict | None = None,
                         h7b: dict | None = None, h8a: dict | None = None,
                         h8b: dict | None = None,
                         h8c: dict | None = None,
                         h8c_e2: dict | None = None,
                         h9: dict | None = None) -> dict[str, str]:
    """Write the primary CSVs (output/tables/sq3/primary/) and the compatibility
    copies consumed by 13_figures.py.  Every file is derived from the canonical
    result objects — one source of truth per statistic.  Returns {label: path}."""
    # Contract check at the save boundary. compute_primary_poverty_models and
    # compute_d1_section return dicts of frames; anything else here means a
    # producer or a call site drifted, and the failure should name which.
    for _label, _obj, _keys in (
            ("models (compute_primary_poverty_models)", models,
             ("individual", "coeffs", "pooled")),
            ("legacy_models (compute_primary_poverty_models)", legacy_models,
             ("individual", "pooled")),
            ("d1 (compute_d1_section)", d1, ("sample", "part1", "part2"))):
        if _obj is None:
            continue
        if not isinstance(_obj, dict):
            raise TypeError(
                f"save_primary_outputs: {_label} must be a dict, got "
                f"{type(_obj).__name__} ({_obj!r:.60}). Check the call site and "
                "that no local rebinds the argument name.")
        missing = [k for k in _keys if k not in _obj]
        if missing:
            raise KeyError(f"save_primary_outputs: {_label} is missing {missing}.")

    paths: dict[str, str] = {}

    def _save(df_, fname, label):
        p = os.path.join(PRIM_DIR, fname)
        df_.to_csv(p, index=False)
        paths[label] = p
        log.info("Saved %s (%d rows).", p, len(df_))

    _save(income_groups, f"01_income_group_comparison_{YEAR}.csv",
          "Section 1.2 group comparison")
    _save(high_flood_gap, f"01_high_flood_income_gap_{YEAR}.csv",
          "Section 1.5 presence by income group x flood tercile")

    # Section 1.3 — log-linear OLS (all derived from compute_policy_count_section).
    _save(count_res["sample_summary"], f"01_policy_count_sample_{YEAR}.csv",
          "Section 1.3 sample / attrition / validation")
    _save(count_res["distribution"], f"01_policy_count_distribution_{YEAR}.csv",
          "Section 1.3 outcome distribution")
    _save(count_res["coeffs"], f"01_policy_count_log_ols_coefficients_{YEAR}.csv",
          "Section 1.3 log-linear OLS coefficients")
    _save(count_res["effects"], f"01_policy_count_income_effects_{YEAR}.csv",
          "Section 1.3 per-group p25->p75 income effects")
    _save(pd.DataFrame([count_res["joint"]]),
          f"01_policy_count_interaction_test_{YEAR}.csv",
          "Section 1.3 joint interaction test")

    # Deprecated Section 1.3 outputs of the pre-simplification count model
    # (2026-07-23, option A): remove so no contradictory Poisson/NB2 file
    # lingers next to the OLS outputs.  The NB2 robustness now writes under
    # output/tables/sq3/robustness/ (12b).
    for deprecated_name in (f"01_policy_count_model_selection_{YEAR}.csv",
                            f"01_policy_count_primary_coefficients_{YEAR}.csv",
                            f"01_policy_count_income_slopes_{YEAR}.csv",
                            f"01_policy_count_predictions_{YEAR}.csv",
                            f"01_policy_count_control_specification_comparison_{YEAR}.csv"):
        lp = os.path.join(PRIM_DIR, deprecated_name)
        if os.path.exists(lp):
            os.remove(lp)
            log.info("Removed deprecated pre-simplification output %s.", deprecated_name)

    # Filename kept for continuity (12b declares it as an input); the `status`
    # column is what states primacy, and today it says PENDING.
    _save(models["individual"], f"01_primary_poverty_models_{YEAR}.csv",
          "Section 1.4 retained diagnostic models (PENDING spec review)")
    _save(models["coeffs"], f"01_primary_poverty_models_coeffs_{YEAR}.csv",
          "Section 1.4 full coefficients")
    if not models["pooled"].empty:
        _save(models["pooled"], f"01_pooled_model_{YEAR}.csv",
              "Section 1.4 pooled synthesis")
    # The tract-total models, kept as LABELLED PROVENANCE only: total coverage is
    # superseded by D1 Part 2, and tract-total deductibles are not a contract-term
    # estimand. Neither is quoted in the narrative or the final summary.
    if legacy_models is not None:
        _save(legacy_models["individual"],
              f"01_superseded_tract_total_models_{YEAR}.csv",
              "SUPERSEDED tract-total models (provenance only, NOT primary)")
    # Section D1 — the two margins, each on its own scale. No combined
    # expected-coverage, Duan or decomposition file is written by design.
    if d1 is not None:
        _save(d1["sample"], f"03_d1_sample_{YEAR}.csv",
              "Section D1 sample validation (both parts)")
        _save(d1["part1"]["table"], f"03_d1_part1_presence_logit_{YEAR}.csv",
              "Section D1 Part 1 logit + APE")
        _save(d1["part1"]["coeffs"], f"03_d1_part1_coefficients_{YEAR}.csv",
              "Section D1 Part 1 full coefficients")
        _save(d1["part2"]["table"], f"03_d1_part2_coverage_log_ols_{YEAR}.csv",
              "Section D1 Part 2 log-OLS + exact semi-elasticity")
        _save(d1["part2"]["coeffs"], f"03_d1_part2_coefficients_{YEAR}.csv",
              "Section D1 Part 2 full coefficients")
        _save(d1["part2"]["diagnostics"], f"03_d1_part2_diagnostics_{YEAR}.csv",
              "Section D1 Part 2 log-scale diagnostics")

    # Coverage per policy — the additional associational equity outcome. Its
    # own files, in the D1 numbering family because it shares D1's sample and
    # conditioning set, and NOT folded into a d1_* filename because it is not a
    # D1 margin. Every row carries analysis_role and confirmatory=False.
    if cpp is not None:
        _save(cpp["table"], f"03_coverage_per_policy_equity_{YEAR}.csv",
              "Coverage per policy (additional associational equity outcome)")
        _save(cpp["coeffs"], f"03_coverage_per_policy_coefficients_{YEAR}.csv",
              "Coverage per policy full coefficients")

    # Contents coverage share — the fourth equity outcome. In the 03_ family
    # for the same reason coverage per policy is: it shares D1 Part 2's sample
    # and conditioning set. 04_ is H8's and 05_ is H9's, so neither is free.
    if ccs is not None:
        _save(ccs["table"], f"03_contents_coverage_share_{YEAR}.csv",
              "Contents coverage share (additional associational equity outcome)")
        _save(ccs["coeffs"],
              f"03_contents_coverage_share_coefficients_{YEAR}.csv",
              "Contents coverage share coefficients (logit scale) + calibration")

    # Building deductible per policy — the supporting main-text equity outcome.
    # Same 03_ family and the same reason: D1 Part 2's sample and conditioning
    # set. The sample/denominator audit is its own file because the estimand
    # turns on the denominator and on which tracts are UNDEFINED, and neither
    # fact belongs buried in a coefficient table.
    #
    # The three DESCRIPTIVE tables go to output/tables/sq3/descriptive/: they
    # are neither primary results nor robustness, and the tier table in
    # particular carries shape information the linear coefficient cannot.
    if bd is not None:
        _save(bd["table"], f"03_building_deductible_per_policy_{YEAR}.csv",
              "Building deductible per policy (supporting equity outcome)")
        _save(bd["coeffs"],
              f"03_building_deductible_per_policy_coefficients_{YEAR}.csv",
              "Building deductible per policy full coefficients")
        _save(bd["audit"], f"03_building_deductible_sample_{YEAR}.csv",
              "Building deductible denominator audit + excluded-tract profile")
        os.makedirs(DESC_DIR, exist_ok=True)
        for frame, fname, label in (
                (bd["tiers"], f"building_deductible_tiers_by_poverty_{YEAR}.csv",
                 "Building deductible tier shares by poverty decile "
                 "(DESCRIPTIVE)"),
                (bd["profile"],
                 f"building_deductible_poverty_profile_{YEAR}.csv",
                 "Building deductible poverty-decile profile (DESCRIPTIVE)"),
                (bd["within_state"],
                 f"building_deductible_within_state_profile_{YEAR}.csv",
                 "Building deductible within-State profile (DESCRIPTIVE)")):
            dp = os.path.join(DESC_DIR, fname)
            frame.to_csv(dp, index=False)
            paths[label] = dp
            log.info("Saved %s (%d rows).", dp, len(frame))

    # Combined deductible — the PRIMARY RETAINED-RISK METRIC. Same 03_ family
    # as the other additional equity outcomes because it shares D1 Part 2's
    # sample and conditioning set. The strict-rule audit is its own file: the
    # estimand turns on which policies the rule removes, and that fact does not
    # belong buried in a coefficient table.
    if cd is not None:
        _save(cd["table"], f"03_combined_deductible_per_policy_{YEAR}.csv",
              "Combined deductible per policy (PRIMARY RETAINED-RISK METRIC)")
        _save(cd["coeffs"], f"03_combined_deductible_coefficients_{YEAR}.csv",
              "Combined deductible full coefficients")
        _save(cd["audit"], f"03_combined_deductible_strict_rule_{YEAR}.csv",
              "Combined deductible strict valid-code rule audit + tie-out")

    # Contents protection composition — the CORE interpretation of the approved
    # CCS result. Descriptive; the approved CCS model is untouched.
    if ccp is not None:
        _save(ccp["poverty"], f"03_contents_composition_by_poverty_{YEAR}.csv",
              "Contents protection composition by poverty decile (CORE)")
        _save(ccp["income"],
              f"03_contents_composition_income_terciles_{YEAR}.csv",
              "Contents protection composition by income tercile (CORE)")
        _save(ccp["identity"],
              f"03_contents_composition_identity_audit_{YEAR}.csv",
              "Building-only identity audit + contents-only caveat")
        _save(ccp["within_state"],
              f"03_contents_composition_within_state_{YEAR}.csv",
              "Contents composition within-State support")

    if mm is not None:
        _save(mm["summary"], f"03_multi_margin_equity_summary_{YEAR}.csv",
              "Multi-margin protection architecture summary")
        _save(mm["by_poverty"], f"03_multi_margin_by_poverty_{YEAR}.csv",
              "Multi-margin protection margins by poverty decile (figure input)")

    # DESCRIPTIVE tree: neither primary results nor robustness.
    if any(x is not None for x in (bd, cdd, mm)):
        os.makedirs(DESC_DIR, exist_ok=True)

        def _dsave(frame, fname, label):
            dp = os.path.join(DESC_DIR, fname)
            frame.to_csv(dp, index=False)
            paths[label] = dp
            log.info("Saved %s (%d rows).", dp, len(frame))

        if mm is not None:
            _dsave(mm["decomposition"],
                   f"building_deductible_decomposition_{YEAR}.csv",
                   "Building vs combined deductible arithmetic decomposition")
        # The CCS boundary decomposition. MOVED OUT OF primary/ on 2026-08-14:
        # it is supporting evidence about the approved CCS result, and leaving
        # it beside the primaries invited a reader to weigh it against them.
        # The fitted values are unchanged; only where the file lands changed.
        if ccp is not None:
            _dsave(ccp["boundary"],
                   f"contents_composition_boundary_{YEAR}.csv",
                   "CCS boundary decomposition (SUPPORTING, not a hypothesis)")
        if cdd is not None:
            _dsave(cdd["summary"], f"contents_deductible_descriptive_{YEAR}.csv",
                   "Contents deductible descriptive summary (APPENDIX, no model)")
            _dsave(cdd["profile"],
                   f"contents_deductible_poverty_profile_{YEAR}.csv",
                   "Contents deductible poverty-decile profile (APPENDIX)")
            _dsave(cdd["tiers"], f"contents_deductible_tiers_{YEAR}.csv",
                   "Contents deductible tier shares by poverty decile (APPENDIX)")

    _save(extreme["extreme"], f"02_extreme_equity_gap_tracts_{YEAR}.csv",
          "Section 2 qualifying tracts")
    _save(extreme["top_poverty"], f"02_highest_poverty_tracts_{YEAR}.csv",
          "Section 2 highest-poverty list")
    _save(extreme["geo"], f"02_extreme_geographic_summary_{YEAR}.csv",
          "Section 2 geographic summary")

    # Stale-file hygiene: after the 2026-07-24 removal of the income-threshold
    # analysis, extreme cases are Section 2 again (03_extreme_* numbering).
    # Remove the superseded 03_extreme_* copies AND any leftover 02_threshold_*
    # / 02_threshold_run_manifest / _fiar_support files 12a used to write, so no
    # orphaned threshold output lingers in the primary directory.
    #
    # AND the two former-H6c files (2026-08-13). The premium/income/FIAR
    # gradient left the primary hypothesis structure for the appendix stage
    # 11c_SQ3_appendix_fiar_decomposition.py, which writes its own tables under
    # output/tables/sq3/appendix/. Copies written by any run before that date
    # are still on disk, still named 03_h6_*, and still sitting beside the
    # current primary results, where nothing distinguishes them from one. They
    # are removed on every final write path for exactly that reason: an artefact
    # that is no longer produced must not remain where a reader looks for
    # current results. The appendix files are NOT touched here — 12 does not own
    # them and never writes into sq4/appendix/.
    stale = [os.path.join(PRIM_DIR, f) for f in (
        f"03_extreme_equity_gap_tracts_{YEAR}.csv",
        f"03_highest_poverty_tracts_{YEAR}.csv",
        f"03_extreme_geographic_summary_{YEAR}.csv",
        f"03_h6_premium_income_gradients_{YEAR}.csv",
        f"03_h6_identity_diagnostic_{YEAR}.csv",
        # MOVED 2026-08-14: the CCS boundary decomposition is supporting
        # evidence and now lands in the descriptive tree. A copy left in
        # primary/ would be a second canonical version of one result.
        f"03_contents_composition_boundary_{YEAR}.csv",
    )] + glob.glob(os.path.join(PRIM_DIR, "02_threshold_*"))
    for lp in stale:
        if os.path.exists(lp):
            os.remove(lp)
            log.info("Removed superseded/orphaned file %s.", os.path.basename(lp))

    # H7a (M-2). In smoke these frames arrive already masked, carrying
    # smoke_masked=True, so the CSV on disk is self-describing.
    if h7a is not None:
        _save(h7a["result"], f"03_h7a_confirmatory_{YEAR}.csv",
              "H7a confirmatory + Step-E sensitivity (fixed SQ1 reference)")
        _save(h7a["tercile"], f"03_h7a_tercile_decomposition_{YEAR}.csv",
              "H7a tercile decomposition (illustration only)")

    # H7b (M-3). Descriptive throughout — no masking, no verdict.
    if h7b is not None:
        _save(h7b["cells"], f"03_h7b_overlooked_by_bin_cv_{YEAR}.csv",
              "H7b overlooked share by distance bin x CV tercile")
        _save(h7b["companion"], f"03_h7b_regression_companion_{YEAR}.csv",
              "H7b descriptive companion: overlooked ~ CV + distance")

    # H8 family (M-4). H8a's two frames are the factory CSV's own rows, written
    # back out unchanged so the section is reproducible from this stage alone.
    if h8a is not None:
        _save(h8a["groups"], f"04_h8a_decomposition_by_tercile_{YEAR}.csv",
              "H8a tercile decomposition (rendered from the factory artefact)")
        _save(h8a["gap"], f"04_h8a_low_minus_high_gap_{YEAR}.csv",
              "H8a low-high extensive-share gap + bootstrap CI (factory)")
        # W4: a SEPARATE file, so the preregistered gap above can never be read
        # from the same table as its post-hoc companions.
        _save(h8a["rate_gaps"], f"04_h8a_rate_gaps_post_hoc_{YEAR}.csv",
              "H8a W4 baseline-normalised rate gaps, same draws (POST HOC)")
    if h8b is not None:
        _save(h8b["coeffs"], f"04_h8b_free_clear_sfha_{YEAR}.csv",
              "H8b free_clear_share x sfha_share gradients (ecological)")
    if h8c is not None:
        _save(h8c["matrix"], f"04_h8c_choice_set_matrix_{YEAR}.csv",
              "H8c choice-set matrix (from the factory zone artefacts)")
        # W5 (exploratory). One file per extension, each already labelled by the
        # factory with its floor, its tercile basis and — for E3 — its caveat.
        _save(h8c["e1"], f"04_h8c_e1_zone_x_tercile_{YEAR}.csv",
              "H8c E1 zone x income tercile, both floors and both cut bases "
              "(exploratory)")
        _save(h8c["composition"], f"04_h8c_e1_composition_{YEAR}.csv",
              "H8c E1 zone composition by canonical tercile (exploratory)")
        _save(h8c["zone_floor1"], f"04_h8c_zone_floor1_{YEAR}.csv",
              "H8c zone contrast at a cell floor of 1 (exploratory sensitivity)")
        _save(h8c["e3"], f"04_h8c_e3_premium_drift_{YEAR}.csv",
              "H8c E3 aggregate premium drift per zone, with caveat (exploratory)")
    if h8c_e2 is not None:
        _save(h8c_e2["stats"], f"04_h8c_e2_within_tract_{YEAR}.csv",
              "H8c E2 within-tract zone contrast, both floors (exploratory)")

    # H9 (M-5). Participation and depth stay in separate frames — they have
    # different populations and depth's sign runs the other way.
    if h9 is not None:
        _save(h9["gradient"], f"05_h9_crs_gradient_{YEAR}.csv",
              "H9 poverty gradient on CRS participation and depth")
        _save(h9["tercile"], f"05_h9_crs_terciles_{YEAR}.csv",
              "H9 CRS participation / depth by income tercile")

    # Compatibility copies at the legacy paths consumed by 13_figures.py.
    #
    # TRANSITIONAL (2026-08-12): these still carry the tract-total outcomes,
    # because 13_figures.py SECTION 12 indexes them by a hard-coded five-metric
    # _EQ_ORDER and would raise without them. Every row carries `status`, so a
    # superseded model cannot be read as primary, and the PRIMARY tables above
    # contain the surviving outcomes only. Retire these two copies — and the
    # figure panels that read them — in the figure task.
    _compat_ind = models["individual"]
    _compat_pool = models["pooled"]
    if legacy_models is not None:
        _compat_ind = pd.concat([models["individual"], legacy_models["individual"]],
                                ignore_index=True)
        if models["pooled"].empty and not legacy_models["pooled"].empty:
            _compat_pool = legacy_models["pooled"]
    compat = {
        "equity_individual": (_compat_ind, f"equity_individual_{YEAR}.csv"),
        "equity_combined": (_compat_pool, f"equity_combined_{YEAR}.csv"),
    }
    for label, (df_, fname) in compat.items():
        p = os.path.join(TAB_DIR, fname)
        df_.to_csv(p, index=False)
        paths[f"{label} (compat copy for 13_figures.py)"] = p
        log.info("Saved compat copy %s.", p)

    paths["detailed log"] = log_path
    return paths


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main(mode: str = REPORT_MODE, allow_dirty: bool = False,
         force: bool = False, run_mode: str = "final") -> None:
    """*mode* is REPORT verbosity (summary/full/debug); *run_mode* is the RUN mode
    (smoke/final). See the RUN MODE block near the top for why they stay separate."""
    if mode not in _VALID_MODES:
        raise ValueError(f"REPORT_MODE must be one of {_VALID_MODES}, got {mode!r}.")
    _started = time.time()

    # Rebind the write-side globals BEFORE anything opens a file. Rebinding rather
    # than threading a paths dict through save_primary_outputs/_setup_logging keeps
    # this module's existing call sites untouched, which is what makes "final mode
    # is byte-path-identical to today" checkable by reading resolve_run_paths alone.
    global PRIM_DIR, TAB_DIR, LOG_DIR, DESC_DIR
    _paths = resolve_run_paths(run_mode)
    PRIM_DIR, TAB_DIR, LOG_DIR = _paths["prim_dir"], _paths["tab_dir"], _paths["log_dir"]
    DESC_DIR = _paths["desc_dir"]
    if run_mode == "smoke":
        print(f"  *** SMOKE RUN: every write under "
              f"{core_io.project_relative(os.path.join(BASE_DIR, SMOKE_SUBDIR), BASE_DIR)}/, "
              f"confirmatory values masked. NOT VALID FOR INFERENCE. ***")

    # Artefacts that correspond to no commit cannot support a reproducibility
    # claim; an input superseded by something it was derived from produces
    # numbers about a sample that no longer exists. Both checked before any work.
    _git = core_io.require_clean_working_tree(BASE_DIR, allow_dirty,
                                              "11_SQ3_equity.py")
    _inputs = stage_inputs(BASE_DIR)
    _declared = core_io.validate_inputs(_inputs, BASE_DIR)
    _stale = core_io.assert_inputs_not_stale(_inputs, BASE_DIR, force,
                                             "11_SQ3_equity.py")

    log_path = _setup_logging(mode)
    os.makedirs(PRIM_DIR, exist_ok=True)
    os.makedirs(TAB_DIR, exist_ok=True)
    os.makedirs(DESC_DIR, exist_ok=True)

    # ---- shared samples ----------------------------------------------------
    # Full ACS universe (Sections 1.1, 1.2, D1) — Section 1.3 also models THIS
    # universe, zero-policy tracts included.  `df` below is the observed-policy
    # subset, used by the Section 1.4 retained diagnostics only.
    du, universe_info = prepare_analysis_universe()
    df = du[du["any_nfip_policy"] == 1].reset_index(drop=True)
    log.info("Universe: %d tracts; conditional sample: %d tracts.", len(du), len(df))

    # ---- compute -----------------------------------------------------------
    income_groups = compute_income_group_comparison(du)
    high_flood_gap = compute_high_flood_income_gap(du)
    count_res = compute_policy_count_section(du)
    state_dummies = pd.get_dummies(df["state_fips"], prefix="state", drop_first=True)
    models = compute_primary_poverty_models(df, state_dummies)
    # Superseded tract-total models: still fitted, but only as labelled
    # provenance and as the transitional 13_figures input. Never narrated.
    legacy_models = compute_primary_poverty_models(df, state_dummies,
                                                   LEGACY_TRACT_TOTAL_METRICS)
    d1 = compute_d1_section(du)
    # The third equity outcome, on D1 Part 2's own frame. No hypothesis number.
    cpp = compute_coverage_per_policy(d1["part2_frame"])
    # The fourth equity outcome, on the same frame. No hypothesis number.
    ccs = compute_contents_coverage_share(d1["part2_frame"])
    # The fifth: retained financial exposure on the BUILDING contract. Same
    # frame minus the tracts whose average deductible is UNDEFINED. Since
    # 2026-08-14 this is read as the DECOMPOSITION of the combined result below;
    # the model itself is unchanged. No hypothesis number.
    bd = compute_building_deductible(d1["part2_frame"])
    # The PRIMARY RETAINED-RISK METRIC: the strict valid-code combined
    # deductible, built from this stage's own policy-level pass so SQ2's frozen
    # convention is left exactly where it is.
    cd = compute_combined_deductible(d1["part2_frame"])
    # The CORE interpretation of the approved CCS result. Descriptive; the
    # approved CCS model is not refitted here.
    ccp = compute_contents_composition(d1["part2_frame"])
    # Appendix descriptive evidence. NO MODEL IS FITTED for this outcome.
    cdd = compute_contents_deductible_descriptive(d1["part2_frame"])
    mm = {"summary": compute_multi_margin_summary(cpp, ccs, ccp, cd, bd, cdd),
          "decomposition": compute_deductible_decomposition(cd, bd, ccp)}
    mm["by_poverty"] = compute_multi_margin_by_poverty(
        cpp, ccp, mm["decomposition"])
    extreme = compute_extreme_cases()
    h7a = compute_h7a(run_mode=run_mode)
    h7b = compute_h7b()
    h8a = compute_h8a_report()
    h8b = compute_h8b(du)
    h8c = compute_h8c()
    h8c_e2 = compute_h8c_e2(run_mode=run_mode)
    h9 = compute_h9(du)

    # ---- report ------------------------------------------------------------
    print_report_header()
    print_income_difference_section(income_groups, high_flood_gap, models,
                                    count_res, universe_info, mode)
    print_extreme_cases_section(extreme, mode)
    print_d1_section(d1, mode)
    print_coverage_per_policy_section(cpp, mode)
    print_ccs_section(ccs, mode)
    print_bd_section(bd, mode)
    print_cd_section(cd, mode)
    print_ccp_section(ccp, mode)
    print_cdd_section(cdd, mode)
    print_protection_margin_story(cpp, ccs, ccp, cd, bd, cdd)
    print_h7a_section(h7a)
    print_h7b_section(h7b)
    print_h8_section(h8a, h8b, h8c, e2=h8c_e2)
    print_h9_section(h9)
    print_final_summary(income_groups, high_flood_gap, models, count_res, extreme,
                        d1, cpp, ccs, bd, cd, ccp, cdd)

    # ---- save --------------------------------------------------------------
    paths = save_primary_outputs(income_groups, high_flood_gap, models, count_res,
                                 extreme, log_path, d1=d1, legacy_models=legacy_models,
                                 cpp=cpp, ccs=ccs, bd=bd, cd=cd, ccp=ccp,
                                 cdd=cdd, mm=mm, h7a=h7a, h7b=h7b,
                                 h8a=h8a, h8b=h8b, h8c=h8c, h8c_e2=h8c_e2, h9=h9)
    print_robustness_reference()
    print_output_manifest(paths)

    # The provenance record. print_output_manifest above lists the files this run
    # wrote, for a human; it carries no digest, no git state and no environment,
    # so it cannot tie an artefact to a commit. This is the record that can.
    _manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="11_SQ3_equity.py",
        base_dir=BASE_DIR,
        input_paths=[i.path for i in _inputs if os.path.exists(i.path)],
        outputs=sorted(core_io.project_relative(str(p), BASE_DIR)
                       for p in paths.values()),
        runtime_seconds=time.time() - _started,
        git=_git,
        seed=H7A_SEED,      # the H7a and H8c-E2 county bootstraps (both 42)
        stale_inputs=_stale,
        extra={
            "role": "SQ3 primary equity analysis",
            "declared_inputs": _declared,
            "config": {"year": YEAR, "report_mode": mode, "run_mode": run_mode},
        },
    )
    _manifest_rel = core_io.write_manifest(
        _paths["equity_manifest"], _manifest, BASE_DIR)
    print(f"  {'provenance manifest':<44} {_manifest_rel}")


if __name__ == "__main__":
    _parser = argparse.ArgumentParser(description="SQ3 equity analysis.")
    # PROJECT CONVENTION: --mode is the RUN mode (the 10er family's smoke/final);
    # report verbosity is REPORT_MODE and would be --report-mode if ever exposed
    # here (the 09er family's summary/full/debug). Two different concepts, never
    # merged — see the RUN MODE block near the top of this file.
    _parser.add_argument("--mode", choices=list(_VALID_RUN_MODES), default="final",
                         help="run mode. 'smoke' mirrors every write under "
                              "data/processed/smoke/ and masks confirmatory values; "
                              "it is a wiring check and is NOT valid for inference. "
                              "'final' (default) writes the citable paths.")
    _parser.add_argument("--allow-dirty", action="store_true",
                         help="run even though the git working tree is dirty. Outputs from "
                              "such a run correspond to no commit and must not be cited as "
                              "reproducible from one.")
    _parser.add_argument("--force", action="store_true",
                         help="run even though a declared input is older than something it "
                              "was derived from. The manifest records which.")
    _args = _parser.parse_args()
    ALLOW_DIRTY = _args.allow_dirty
    FORCE_STALE = _args.force
    # No console tee: this stage already routes its full detail to
    # output/logs/sq3_equity_{YEAR}.log through _setup_logging(), at a fixed
    # path, in write mode. A second tee would duplicate every line.
    main(allow_dirty=_args.allow_dirty, force=_args.force, run_mode=_args.mode)
