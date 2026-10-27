"""11_SQ3_equity.py - SQ3: the distribution of observed NFIP protection, H4-H7

PURPOSE   How is observed NFIP protection distributed and changing across
          socioeconomic and racial-ethnic lines, and to what extent do
          tract-level affordability measures obscure within-tract burden?
          Standard models only: one statsmodels call per outcome type,
          cluster-robust on county, the same six diagnostics for every model,
          and no estimator of this project's own.
INPUTS    data/processed/acs_analysis_<year>.parquet  <- 06
          data/processed/acs_race_<year>.parquet  <- 04b
          data/processed/dyn_panel_tract.parquet  <- 10_SQ2_indicators
          data/processed/dyn_panel_unit.parquet  <- 10_SQ2_indicators
          data/processed/fiar_tract_B19013_<year>.parquet  <- 09
          data/processed/nfip_sfh_analysis.parquet  <- 03
          data/processed/nri_flood_index_tract.parquet  <- 08
          data/processed/unit_panel_<year>_<year>.parquet  <- 07b
          data/raw/acs22_cousub22_tract22_st09.txt  <- raw download
          data/raw/tab20_tract20_tract10_natl.txt  <- raw download
            nfip_sfh_analysis gives the 2024 presence count (policy_counts_2024); dyn_panel_tract
            the levels, dyn_panel_unit the changes (C20). In a pass only the two change-model
            files, under the run root (R4)
OUTPUTS   output/figures/sq3/diagnostics/EXIT-2_presence_exit.png
          output/figures/sq3/diagnostics/EXIT-nosize_presence_exit.png
          output/figures/sq3/diagnostics/EXIT_presence_exit.png
          output/figures/sq3/diagnostics/H4a_has_policy.png
          output/figures/sq3/diagnostics/H4b-USD_mean_cov_y1.png
          output/figures/sq3/diagnostics/H4b_max_share_y1.png
          output/figures/sq3/diagnostics/H4c_share_contents_y1.png
          output/figures/sq3/diagnostics/H4d_mean_dedb_y1.png
          output/figures/sq3/diagnostics/H5a_CER.png
          output/figures/sq3/diagnostics/H5b-MAX_max_share_decline.png
          output/figures/sq3/diagnostics/H5b_CDI.png
          output/figures/sq3/diagnostics/H5c_CTU.png
          output/figures/sq3/diagnostics/H5d_DII_building.png
          output/figures/sq3/diagnostics/H6a-P_has_policy.png
          output/figures/sq3/diagnostics/H6a_has_policy.png
          output/figures/sq3/diagnostics/H6b-P_max_share_y1.png
          output/figures/sq3/diagnostics/H6b-USD_mean_cov_y1.png
          output/figures/sq3/diagnostics/H6b_max_share_y1.png
          output/figures/sq3/diagnostics/H6c-P_share_contents_y1.png
          output/figures/sq3/diagnostics/H6c_share_contents_y1.png
          output/figures/sq3/diagnostics/H6d-P_mean_dedb_y1.png
          output/figures/sq3/diagnostics/H6d_mean_dedb_y1.png
          output/figures/sq3/diagnostics/H7a_crs_discount_share.png
          output/figures/sq3/diagnostics/H7b-5_crs_depth.png
          output/figures/sq3/diagnostics/H7b_crs_depth.png
          output/figures/sq3/sq3_H4_poverty.png
          output/figures/sq3/sq3_H5_poverty.png
          output/figures/sq3/sq3_H6_shares.png
          output/figures/sq3/sq3_misclassification.png
          output/tables/sq3/primary/sq3_coefficients.csv
          output/tables/sq3/primary/sq3_diagnostics.csv
          output/tables/sq3/primary/sq3_h6_poverty.csv
          output/tables/sq3/primary/sq3_manifest.json
          output/tables/sq3/primary/sq3_marginal_effects.csv
          output/tables/sq3/primary/sq3_misclassification.csv
          output/tables/sq3/primary/sq3_sample.csv
          output/tables/sq3/primary/sq3_verdicts.csv
            the figures are drawn here, not by 13; their sha256 is under figure_sha256 in the
            manifest (F-50). D4.9: H7a/H7b and EXIT (H4e and H5e until SQ3-DIR) are panel e
            of sq3_H4_poverty / sq3_H5_poverty and add six diagnostic figures; a pass writes
            sq3_marginal_effects.csv for EXIT; the coefficient and diagnostic tables carry the
            column registration
            log output/logs/11_SQ3_equity.log
RUN       python src/11_SQ3_equity.py [--allow-dirty] [--force]; after 08, 09,
            10_SQ2_indicators and 07b. Pass-capable (fits H5a-d and EXIT only, R4).
CONTENTS  1 IMPORTS AND RUN CONTEXT        SCRIPT
          2 INPUTS AND OUTPUTS             IN_ACS
          3 THE MODEL SPECIFICATION        RACE_SHARES
          4 PURE FUNCTIONS                 safe_div
          5 ESTIMATION AND DIAGNOSTICS     _family
          6 FIGURES                        DIAG_SCALE
          7 AVERAGE MARGINAL EFFECTS       AME_HYPS
          8 THE STAGE                      policy_counts_2024
CONTRACT  READ BY 11b AND 11c through core_io.load_sibling, so these names are
          an interface: 11c reads MODELS, SAMPLE_NAME, select_sample, CONTROLS,
          FE_COL, the IN_* paths, add_controls, add_outcomes,
          add_poverty_forms, build_tract_table, flag_rescue_successors,
          load_unit_table, policy_counts_2024, rescue_successor_set and
          stage_inputs; 11b reads county_key, safe_div, fit_model,
          coefficient_rows, diagnostics and FAMILY_LABEL;
          tests/test_sq3_hypotheses.py reads MODELS, select_sample, design,
          fit_model, coefficient_rows and the outcome builders.
          LAYERING: imports core_io, core_geo (the Connecticut rename for the
          flood-risk join) and core_stats (the B19001 midpoints of MIS); no
          sq1_core. Inside functions called from main() only: sq2_core (the
          one 2024 policy count 11b also uses), 11b through load_sibling (for
          rescue_successors) and 11c through load_sibling (_cluster_mean, for
          cluster_mean, the bin-mean CI of the figures). 11c loads THIS module
          too, so both loads must stay deferred.
          IMPORT CONTRACT: importing this module reads no file, prints nothing
          and writes nothing; sq2_core (which loads 07 when imported), 11b and
          11c are imported inside functions called from main().
REGISTER  D1 (B1 controls); D-CU; C20; CL-3.13; CL-3.14; CL-4.5; CL-4.9;
          CL-4.10 (F-38); PASS-1 (R4, F-23); preregistration_sq4.md A5, A8-A10, G1;
          D4.9 (H7a/H7b = SQ4 H9: D-SPEC, D-M1, A2; EXIT); SQ3-DIR (numbering)

HYPOTHESES AND MODELS
---------------------
    H4  2024 levels against the poverty rate
        H4a  any observed policy            GLM Binomial (logit)     owner units,
                                                                     excl. rescue
        H4b  max-coverage share             GLM Binomial on a share  observed
                                            = fractional logit
                                            (Papke & Wooldridge 1996)
        H4b-USD  mean coverage per policy   GLM Gamma (log link)     observed
                 (sensitivity: the dollar form H4b had until CL-4.9)
        H4c  contents coverage share        fractional logit         observed
        H4d  mean building deductible       GLM Gamma (log link)     observed
    H5  2023->2024 changes against the poverty rate, positive = adverse
        H5a  CER   share of the 2023 base lost               OLS
        H5b  CDI   decline in mean coverage per policy       OLS
        H5b-MAX    decline in the max-coverage share         OLS (sensitivity)
        H5c  CTU   decline in the contents coverage share    OLS
        H5d  DII   change in the mean building deductible    OLS
    EXIT  presence exit (every policy lost), the robustness check of H5a
          (methods 3.5, "complete exit"; role robustness, no verdict)
        EXIT         GLM Binomial, + book size                     exit
        EXIT-nosize  without the book-size control                 exit
        EXIT-2       units with >= 2 policies                      exit2
    H6  2024 levels against racial and ethnic composition: the same outcomes
        as H4a-d (and H4b-USD) on four shares (Black NH, Hispanic, Asian NH,
        other; White NH omitted), each a JOINT Wald test of the four.
        H6a-P..H6d-P add the poverty share (linear, as in H4) as a control;
        the JOINT test stays over the four shares. sq3_h6_poverty.csv puts
        both specifications side by side.
    H7  community premium relief: the CRS class used to rate the policy, 2024
        levels against the poverty rate (D4.9; see H7 AND EXIT below; labelled
        H4e until SQ3-DIR)
        H7a   share rated with a CRS   fractional logit    observed
                  discount class (1-9)
        H7b   mean CRS class among     OLS                 observed_crs
                  class 1-9 policies
        H7b-5 the same, >= 5 such      OLS (sensitivity)   observed_crs5
                  policies
    MIS the tract-median affordability rule against the household brackets
        (the misclassification appendix; labelled H7 until SQ3-DIR, now without
        a hypothesis number): a household is burdened when the FIAR of its own
        income bracket, median_premium / bracket midpoint (preregistration_sq4.md
        G1: the median premium on both sides), exceeds the threshold; it is
        compared, household by household, with the tract rule FIAR_median.
        Until CL-4.9 the bracket FIAR was 09's FIAR_hh_* (mean_premium /
        midpoint). MIS is DESCRIPTIVE (table and figure): the pre-registered
        confirmatory test is not implemented.

MAX-COVERAGE SHARE (CL-4.9). cov_sum / (BLDG_MAX_USD * n_policies + CONT_MAX_USD
* n_contents): the tract's building plus contents coverage in force over the
Regular Program maximum its policies could carry (44 CFR 61.6, 1-4 family
residential). cov_sum, n_policies and n_contents are the panel sums of
10_SQ2_indicators (cov_sum from _coverage_expr, n_contents = policies with
contents coverage > 0). A share above 1 + SHARE_TOL stops the run; the float
excess below it (apportioned tract counts, at most one ulp) is clipped to 1 and
counted in the manifest.

AVERAGE MARGINAL EFFECTS (F-38, CL-4.10). sq3_marginal_effects.csv carries the
AME of every regressor of the binomial and fractional logits (H4a-c and H7a
in all three poverty forms, EXIT and its two sensitivities, H6a-c, H6a-P..H6c-P;
a pass writes the table for EXIT; with a 95 % CI, ci95_low/ci95_high, from the
same fit): statsmodels get_margeff(at="overall",
method="dydx") on the fitted GLM, on the same county-clustered covariance as the
coefficients. In pp of the outcome per pp of a share regressor (the 0-1 dydx), or
per log point of a log regressor (x 100). The quadratic form reports one poverty
row, the total derivative mean(mu (1 - mu) (b1 + 2 b2 p)) with a delta-method SE.
sq3_coefficients.csv carries the same 95 % CI per term, the results' own
conf_int (normal, as the p; NaN on the JOINT and STATE_FE rows).

VERDICTS (SQ3-DIR, 2026-10-17). sq3_verdicts.csv applies the rule of methods 3.4
(THE VERDICT RULE, at DIRECTION): alpha 5 %, the two-sided county-cluster p of
the fits above, no correction; directed models (H4a-c and H4b-USD negative,
H5a-c, H5b-MAX and EXIT* positive, H7a negative, H7b and H7b-5 positive) are
supported / contradicted / not supported by sign and p, undirected ones (H4d,
H5d, H6a-d and their sensitivities) supported when p < 0.05. Focal estimate: the
linear poverty slope; H6: the JOINT Wald p of sq3_h6_poverty.csv, with one info
row per share (sign and p, no verdict). The words are 10b's (H2). Sensitivity
and robustness rows carry their role and enter no main verdict; a pass writes
its H5 and EXIT rows. No model is re-fitted.

ROLE. Every model row carries role: primary, sensitivity (H4b-USD, H6b-USD,
H5b-MAX, H7b-5), robustness (EXIT, EXIT-nosize, EXIT-2; SQ3-DIR) or poverty
control (H6a-P..H6d-P).
REGISTRATION (D4.9). The coefficient, diagnostic and AME rows of H7a/H7b and EXIT
carry registration (the AME rows since D4.9b, in both lanes): H7a/H7b
"preregistered as SQ4 H9 (D-SPEC, D-M1, A2); estimated by author decision
2026-10-09", EXIT "not preregistered (author decision
2026-10-09)"; empty for every other model, whose status is stated here and in
the register.

Every regression uses cov_type="cluster" on the five-digit county FIPS.
H4b-d and H6b-d are conditional on policies being observed; H4a says poverty
predicts that selection, so the estimand is conditional by construction and
the chapter must say so.

SAMPLES (CL-4.5, 2026-09-30). SAMPLE_NAME holds the wording every reader uses.
  owner_units_excl  H4a, H6a (CL-4.9): owner_units without the rescue
               successors (below).
  owner_units  every tract of acs_analysis_2024 with owner-occupied
               housing units (owner_occupied = B25003_002E > 0). The outcome
               has_policy is 1 when at least one in-force policy carries the
               tract's code at the 31 December 2024 snapshot, counted by
               sq2_core.aggregate_outcome_year_ct_harmonised (n_policies =
               COUNT(*), through 07_acs_nfip_match.in_force_predicate), the count
               11b_SQ3_coverage_gaps uses. The FIAR set plays no part in it.
               Until CL-4.5 has_policy also required FIAR-2024 membership, so
               tracts with 1-9 policies were coded as holding none.
  observed     H4b-d, H6b-d: at least 10 in-force policies in 2023 or 2024 (the
               FIAR-2024 set: 07's minimum-policies threshold with cross-year
               retention), with a row in acs_analysis_2024 and at least one
               2024 policy in dyn_panel_tract (in_fiar_sample, 24,850 tracts).
               The 633 other FIAR-2024 tracts are in neither ACS 2024 file
               (analysis or race); 239 are in Texas and 201 in Florida, and their
               FIAR_median distribution matches the rest (median 0.0106 vs
               0.0102; measured 2026-09-28 with C:/cl1_runs/check_633.py,
               read-only). They are dropped for missing covariates, not for the
               outcome.
  cer, cdidii  H5a, H5b-d: the in_cer_sample / in_cdidii_sample flags of
               dyn_panel_unit (C20, below): one row per tract UNIT.
  observed_crs H7b: observed tracts with at least one policy rated with a
               CRS discount class (1-9); observed_crs5 at least CRS_DEPTH_MIN_SENS.
  exit, exit2  EXIT: tract units with at least one (two) policies in force at the
               first year end.

C20 - TREATMENT A (merged tract units, 2026-09-30). The CHANGE models H5a-d
and EXIT are fitted on 07b_tract_units.py's UNITS, not on tracts: a retired 2010
tract code carrying policies is merged with its 2020 successors, because FEMA's
re-geocoding between the snapshots otherwise reads as exit at the old code and
gain at the new ones. build_unit_table reads the unit sums and sample flags of
data/processed/dyn_panel_unit.parquet (10_SQ2_indicators) and the unit
covariates of data/processed/unit_panel_2023_2024.parquet (07b): poverty from the
summed ACS 2024 counts (below_poverty / poverty_total), log_owner_occ from the
summed owner-occupied units, flood_eal from the summed FLOOD_EALT, State and
county of the unit's largest 2020 member. The LEVEL models H4 and H6 are
untouched and stay on the tract table.
A tract whose policies still carry a retired 2010 code reads as holding none
under has_policy. Those rescue successors - has_policy = 0 and a successor of a
retired 2010 code carrying 2024 policies, by 11b_SQ3_coverage_gaps's own
rescue_successors, the set 11b excludes - are excluded from H4a and H6a since
CL-4.9 (sample owner_units_excl); their number and the resulting n are in the
manifest.

H7 AND EXIT (D4.9, author decision 2026-10-09; the first written decision -
no earlier one exists; labelled H4e and H5e until SQ3-DIR, 2026-10-17). H7 is
SQ4's preregistered H9 (D-SPEC, D-M1, A2):
crsClassCode is the CRS class USED TO RATE THE POLICY, never "community
participation". Its counts come from the call that counts has_policy
(policy_counts_2024: sq2_core.aggregate_outcome_year_ct_harmonised with
include_crs, 07's in-force predicate - one counting definition, D-CU). Two
measures, reported separately: H7a, class 1-9 policies over policies in
force (NULL and class 10 = no discount, D-M1), a fractional logit on the
observed sample; H7b, the policy-weighted mean class among class 1-9
policies (lower = deeper, class units, no percentage mapping, A2), OLS on the
observed tracts with at least one such policy, and on at least five as the
sensitivity. B1 + State FE are a CHOICE: the preregistration names no
controls. EXIT is NOT preregistered: presence exit on 07b's merged units,
1 = at least one policy at the first year end and none at the second, GLM
Binomial on units with at least one policy, with B1 + State FE and the book
size log_n_policies_y0 (without it the outcome is mostly book size: 1,120 of
the 1,300 exits of 2023->2024 are one-policy units); EXIT-nosize drops the
book size, EXIT-2 keeps it on units with at least two policies. Both run the
six diagnostics, the three poverty forms (H7) and the AMEs (the logits).
11c reports H7's tercile descriptives (D-SPEC).

CONTROL SET (CL-3.13, 2026-09-29)
---------------------------------
Every model conditions on D1's B1 set: log_owner_occ = log1p(owner_occupied,
B25003_002E) and flood_eal = log1p(FLOOD_EALT), FLOOD_EALT = CFLD_EALT +
IFLD_EALT from 08's data/processed/nri_flood_index_tract.parquet (Connecticut
tract codes renamed through core_geo before the join), plus State fixed effects
(one dummy per State, the first dropped); standard errors stay cluster-robust on
county. For H4a-d this restores the recorded specification (D1 B1;
preregistration_sq4.md A5, A8-A10; decisions_sq4.md:825-826, 1135, 1338). For
H5a-d and H6a-d the controls are new in CL-3.13, an author decision of
2026-09-29, not preregistered. R1 (decisions_sq4.md:209-211) concerns the old
H6 premium mechanism block and applies to no current model. The 2026-09-28
rebuild ran without controls; the register entry records its bivariate numbers
as superseded. Analysis tracts without an NRI row drop from every fit; their
number is printed and recorded in the manifest as n_no_nri_eal. The coefficient
table reports const, the focal regressors and the two controls; the State
dummies appear as one STATE_FE row, the joint Wald test of all of them. The H4
and H5 model curves are the average prediction over each model's fitted
sample, with poverty set to each value and every tract keeping its own
controls and State.

POVERTY FORM, H4 (CL-3.14)
--------------------------
H4a-d are fitted in three poverty forms with the same controls, family and
sample: linear (poverty; the preregistered form, preregistration_sq4.md A5,
A8-A10, and the primary), log (log(poverty_pct + 1), poverty in percent) and
quadratic (poverty + poverty^2). All three are in sq3_coefficients.csv under
the column spec; H7a, H7b and H7b-5 are fitted in the same three forms
(POVERTY_FORM_HYPS), H5, EXIT and H6 rows carry linear; each such row of
sq3_diagnostics.csv
carries aic_ and deviance_ of the three and best_spec_by_aic. The six
diagnostics are those of the linear primary. The H4 figure draws, per panel,
the form with the lowest AIC, read from the best_spec_by_aic column of the
sq3_diagnostics.csv this run writes (CL-4.9; until then the log form only).

FIGURES (CL-4.9). Bin means carry a county-clustered 95 % CI (11c's
cluster_mean, loaded lazily; labels.ci('mean_county_cluster')). Model curves
run from the 5th to the 95th percentile of the panel's poverty share. The
diagnostic figures of the dollar outcomes plot fitted and calibration values in
USD thousand.

DIAGNOSTICS, the same six per model
-----------------------------------
    fit             R2 (OLS) or deviance and Pearson dispersion (GLM)
    concentration   share of the squared residuals in the largest 1/10/100
    influence       Cook's D, maximum and count above 4/n, from a plain refit
                    (influence is a property of the design, not of the
                    standard errors)
    link / form     Pregibon link test (GLM) or RESET on fitted^2, fitted^3,
                    both with county-clustered covariance
    collinearity    VIF, where there is more than one regressor
    calibration     observed against predicted by decile of the fitted value
plus a four-panel figure per model.
"""

# #####################################################################
# 1  IMPORTS AND RUN CONTEXT
# #####################################################################

from __future__ import annotations

import argparse
import functools
import os
import sys
import time
from collections.abc import Sequence

import numpy as np
import pandas as pd

import core_geo
import core_io
import core_stats
import labels as GL
import nfip_universes

SCRIPT = "11_SQ3_equity.py"
ANALYSIS_NAME = "SQ3 equity: H4-H7 with standard models"
BASE_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The repo root on sys.path, as every other stage has it: run_years() reads
# config lazily, and `python src/11_SQ3_equity.py` puts only src/ on the path.
if BASE_DIR not in sys.path:
    sys.path.append(BASE_DIR)
# F-23 (PASS-1): the data/output root. Identical to BASE_DIR on the primary pass;
# pairs/<pair> under a pass, where this stage's tables, figures, log and the
# change-model inputs live. The level inputs are the primary tree's (BASE_DIR).
RUN_ROOT: str = core_io.run_root()

# #####################################################################
# 2  INPUTS AND OUTPUTS
# #####################################################################

# --- inputs -----------------------------------------------------------------
#: ACS 2024 in every run (R4): y1 of the primary pair, y0 of the 2024->2025 pass.
UNIT_ACS_YEAR: int = 2024
IN_ACS = os.path.join("data", "processed",
                      core_io.ACS_ANALYSIS_FILENAME_TMPL.format(year=UNIT_ACS_YEAR))
IN_RACE = os.path.join("data", "processed",
                       core_io.ACS_RACE_FILENAME_TMPL.format(year=UNIT_ACS_YEAR))
IN_DYN = os.path.join("data", "processed", core_io.DYN_PANEL_TRACT_FILENAME)
# C20: the change side. dyn_panel_unit is 10_SQ2_indicators' unit panel; the unit
# covariates come from 07b's unit panel of the run's pair (unit_panel_relpath).
IN_DYN_UNIT = os.path.join("data", "processed", core_io.DYN_PANEL_UNIT_FILENAME)


def run_years() -> tuple[int, ...]:
    """PASS-1: the run's pair - (2023, 2024) on the primary pass, (2024, 2025)
    in the pass. A function, not a constant: resolving the years reads config,
    which a clean-interpreter import of this module must not need.

    No argument. Returns the pair's two years, ascending."""
    return tuple(sorted(core_io.run_context().years))


def unit_panel_relpath() -> str:
    """07b's unit panel of the run's pair (07b UNIT_PANEL_TMPL).

    No argument. Returns the project-relative path
    data/processed/unit_panel_<y0>_<y1>.parquet."""
    y = run_years()
    return os.path.join("data", "processed", f"unit_panel_{y[0]}_{y[-1]}.parquet")


#: The samples fitted on the unit table (the change models H5a-d and EXIT).
UNIT_SAMPLES: tuple[str, ...] = ("cer", "cdidii", "exit", "exit2")
IN_FIAR24 = os.path.join(
    "data", "processed",
    core_io.FIAR_TRACT_FILENAME_TMPL.format(basis="B19013", year=UNIT_ACS_YEAR))
IN_NRI = os.path.join("data", "processed", core_io.NRI_TRACT_FILENAME)
# The policy table 03 writes, for the 2024 presence count (policy_counts_2024).
IN_NFIP = os.path.join("data", "processed", core_io.NFIP_ANALYSIS_FILENAME)
POLICY_YEAR: int = 2024
# The two Census files 07 reads, for the Connecticut rename of the NRI codes.
IN_CROSSWALK = os.path.join("data", "raw", core_io.CROSSWALK_FILENAME)
IN_CT_REL = os.path.join("data", "raw", core_geo.CT_RELATIONSHIP_FILENAME)

# --- outputs ----------------------------------------------------------------
OUT_TABLES = os.path.join("output", "tables", "sq3", "primary")
OUT_FIGURES = os.path.join("output", "figures", "sq3")
#: F-50 (D4.1): every figure this run saved, hashed into the manifest
#: (figure_sha256) - figures are untracked, so the manifest is the only record
#: of which PNG is current. Cleared at the start of main().
FIGURES_WRITTEN: list[str] = []
OUT_LOG = os.path.join("output", "logs", "11_SQ3_equity.log")
OUT_COEF = "sq3_coefficients.csv"
OUT_DIAG = "sq3_diagnostics.csv"
OUT_MIS = "sq3_misclassification.csv"
OUT_H6_POVERTY = "sq3_h6_poverty.csv"
OUT_AME = "sq3_marginal_effects.csv"
AME_COLUMNS: tuple[str, ...] = ("hypothesis", "spec", "term", "ame", "se", "p",
                                "ci95_low", "ci95_high", "n", "scale", "registration")
#: Two-sided level of the confidence intervals of the coefficient and AME rows.
CI_ALPHA: float = 0.05
OUT_SAMPLE = "sq3_sample.csv"
OUT_VERDICTS = "sq3_verdicts.csv"
OUT_MANIFEST = "sq3_manifest.json"


# #####################################################################
# 3  THE MODEL SPECIFICATION
# #####################################################################

RACE_SHARES: tuple[str, ...] = ("black_nh_share", "hispanic_share",
                                "asian_nh_share", "other_share")
#: Shown wherever shares are shown, never modelled (the H6 reference group).
DISPLAY_ONLY_SHARES: tuple[str, ...] = ("white_nh_share",)
BURDEN_GRID: tuple[float, ...] = (0.01, 0.02, 0.03, 0.05, 0.10)
BRACKETS: tuple[str, ...] = (
    "lt10k", "10k_15k", "15k_20k", "20k_25k", "25k_30k", "30k_35k",
    "35k_40k", "40k_45k", "45k_50k", "50k_60k", "60k_75k", "75k_100k",
    "100k_125k", "125k_150k", "150k_200k", "200k_plus")

# The NFIP Regular Program coverage limits for a 1-4 family residential building,
# the denominator of the max-coverage share. Source: 44 CFR 61.6 (Regular
# Program limits, 1-4 family residential): USD 250,000 building.
BLDG_MAX_USD: float = float(nfip_universes.NFIP_MAX_BUILDING_COVERAGE_USD)
# Source: 44 CFR 61.6 (Regular Program limits, 1-4 family residential):
# USD 100,000 contents.
CONT_MAX_USD: float = float(nfip_universes.NFIP_MAX_CONTENTS_COVERAGE_USD)
#: A max-coverage share above 1 + SHARE_TOL is a data defect and stops the run;
#: the float excess below it is clipped to 1 and counted.
SHARE_TOL: float = 1e-12

# (hypothesis, label, outcome column, regressors, family, sample)
# D1's B1 control set (docs/decisions_sq4.md:825-826): the two controls and
# State fixed effects on FE_COL. See CONTROL SET in the docstring.
CONTROLS: tuple[str, ...] = ("log_owner_occ", "flood_eal")
FE_COL: str = "state_fips"

# H4's poverty forms: spec -> (design columns, their values at poverty rate p).
# linear is the preregistered primary; the order is the drawing order.
POVERTY_SPECS: dict[str, tuple[tuple[str, ...], object]] = {
    "linear": (("poverty",), lambda p: [p]),
    "log": (("log_poverty_pct1",), lambda p: [np.log(100.0 * p + 1.0)]),
    "quadratic": (("poverty", "poverty_sq"), lambda p: [p, p ** 2]),
}

# sample -> the words for it, for every table, footnote and console line (11c
# reads this too). See SAMPLES in the docstring.
SAMPLE_NAME: dict[str, str] = {
    "owner_units": "ACS tracts with owner-occupied units",
    "owner_units_excl": ("ACS tracts with owner-occupied units, rescue successors "
                         "excluded"),
    "observed": ("tracts with at least 10 in-force policies in 2023 or 2024 "
                 "(the FIAR-2024 set)"),
    "cer": f"{GL.abbr('CER')} sample of {GL.label('tract_unit_plural', False)}",
    "cdidii": (f"{GL.abbr('CDI')}/{GL.abbr('DII')} sample of "
               f"{GL.label('tract_unit_plural', False)}"),
    # D4.9 (H7b): the observed tracts whose mean class exists, and the
    # sensitivity on at least CRS_DEPTH_MIN_SENS such policies
    "observed_crs": ("observed tracts with at least one policy rated with a CRS "
                     "discount class (1-9)"),
    "observed_crs5": ("observed tracts with at least 5 policies rated with a CRS "
                      "discount class (1-9)"),
    # D4.9 (EXIT): presence exit, on the merged tract units
    "exit": (f"{GL.label('tract_unit_plural', False)} with at least one policy in "
             f"force at the first year end"),
    "exit2": (f"{GL.label('tract_unit_plural', False)} with at least two policies in "
              f"force at the first year end"),
}
#: H7b's sensitivity floor: class 1-9 policies per tract (the floor of the
#: retired sq3_h9_core's H9b sensitivity, author ruling 2026-10-09).
CRS_DEPTH_MIN_SENS: int = 5

# family: 'binomial' | 'gamma' | 'fractional' | 'ols'
# sample: 'owner_units_excl' | 'observed' | 'cer' | 'cdidii'
# controls: True = CONTROLS plus State fixed effects
RACE_POV: tuple[str, ...] = (*RACE_SHARES, "poverty")
MODELS: tuple[tuple[str, str, str, tuple[str, ...], str, str, bool], ...] = (
    ("H4a", GL.label("presence", False),            "has_policy",        ("poverty",), "binomial",
     "owner_units_excl", True),
    ("H4b", GL.label("coverage_max_share", False),  "max_share_y1",      ("poverty",), "fractional",
     "observed", True),
    ("H4b-USD", GL.label("coverage", False),        "mean_cov_y1",       ("poverty",), "gamma",
     "observed", True),
    ("H4c", GL.label("contents", False),            "share_contents_y1", ("poverty",), "fractional",
     "observed", True),
    ("H4d", GL.label("deductible_building", False), "mean_dedb_y1",      ("poverty",), "gamma",
     "observed", True),
    ("H7a", GL.label("crs_discount_share", False), "crs_discount_share", ("poverty",),
     "fractional", "observed", True),
    ("H7b", GL.label("crs_class_depth", False), "crs_depth", ("poverty",), "ols",
     "observed_crs", True),
    ("H7b-5", GL.label("crs_class_depth", False), "crs_depth", ("poverty",), "ols",
     "observed_crs5", True),
    ("H5a", GL.label("CER", False),                 "CER",               ("poverty",), "ols",
     "cer",      True),
    ("H5b", GL.label("CDI", False),                 "CDI",               ("poverty",), "ols",
     "cdidii",   True),
    ("H5b-MAX", GL.label("max_share_change", False), "max_share_decline", ("poverty",), "ols",
     "cdidii",   True),
    ("H5c", GL.label("CTU", False),                 "CTU",               ("poverty",), "ols",
     "cdidii",   True),
    ("H5d", GL.label("DII_building", False),        "DII_building",      ("poverty",), "ols",
     "cdidii",   True),
    ("EXIT", GL.label("presence_exit", False),       "presence_exit",     ("poverty",), "binomial",
     "exit",     True),
    ("EXIT-nosize", GL.label("presence_exit", False), "presence_exit",    ("poverty",), "binomial",
     "exit",     True),
    ("EXIT-2", GL.label("presence_exit", False),     "presence_exit",     ("poverty",), "binomial",
     "exit2",    True),
    ("H6a", GL.label("presence", False),            "has_policy",        RACE_SHARES,  "binomial",
     "owner_units_excl", True),
    ("H6b", GL.label("coverage_max_share", False),  "max_share_y1",      RACE_SHARES,  "fractional",
     "observed", True),
    ("H6b-USD", GL.label("coverage", False),        "mean_cov_y1",       RACE_SHARES,  "gamma",
     "observed", True),
    ("H6c", GL.label("contents", False),            "share_contents_y1", RACE_SHARES,  "fractional",
     "observed", True),
    ("H6d", GL.label("deductible_building", False), "mean_dedb_y1",      RACE_SHARES,  "gamma",
     "observed", True),
    ("H6a-P", GL.label("presence", False),          "has_policy",        RACE_POV,     "binomial",
     "owner_units_excl", True),
    ("H6b-P", GL.label("coverage_max_share", False), "max_share_y1",     RACE_POV,     "fractional",
     "observed", True),
    ("H6c-P", GL.label("contents", False),          "share_contents_y1", RACE_POV,     "fractional",
     "observed", True),
    ("H6d-P", GL.label("deductible_building", False), "mean_dedb_y1",    RACE_POV,     "gamma",
     "observed", True),
)

#: hypothesis -> role of its rows; every model not listed is "primary".
ROLE: dict[str, str] = {
    "H4b-USD": "sensitivity", "H6b-USD": "sensitivity", "H5b-MAX": "sensitivity",
    **{f"H6{x}-P": "poverty control" for x in "abcd"},
    "H7b-5": "sensitivity",
    # SQ3-DIR: presence exit is the robustness check of H5a (methods 3.5)
    "EXIT": "robustness", "EXIT-nosize": "robustness", "EXIT-2": "robustness",
}
#: hypothesis -> its registration status, written into the coefficient and
#: diagnostic tables (column registration; empty for every other model, whose
#: status is in the docstring and the register). Author rulings 2026-10-09.
H7_REGISTRATION: str = ("preregistered as SQ4 H9 (D-SPEC, D-M1, A2); estimated by "
                         "author decision 2026-10-09")
EXIT_REGISTRATION: str = "not preregistered (author decision 2026-10-09)"
REGISTRATION: dict[str, str] = {
    **{h: H7_REGISTRATION for h in ("H7a", "H7b", "H7b-5")},
    **{h: EXIT_REGISTRATION for h in ("EXIT", "EXIT-nosize", "EXIT-2")},
}
#: Controls a model adds to CONTROLS (author ruling 2026-10-09): EXIT conditions
#: on the unit's book size, since without it presence exit is mostly book size
#: (1,120 of 1,300 exits in 2023->2024 are one-policy units); EXIT-nosize is the
#: sensitivity without it, EXIT-2 keeps it on units with >= 2 policies.
EXTRA_CONTROLS: dict[str, tuple[str, ...]] = {
    "EXIT": ("log_n_policies_y0",), "EXIT-2": ("log_n_policies_y0",),
}


def model_controls(hyp: str, ctl: bool) -> tuple[str, ...]:
    """The control columns of model *hyp*: CONTROLS plus its EXTRA_CONTROLS when
    the model is controlled (*ctl*), nothing otherwise.

    *hyp* is the model id, *ctl* whether it is controlled. Returns the column
    names, in order."""
    return (*CONTROLS, *EXTRA_CONTROLS.get(hyp, ())) if ctl else ()
#: The regressors the JOINT Wald row of a model tests: the four shares, also
#: when poverty is a control (H6a-P..H6d-P). Default: all focal regressors.
JOINT_TERMS: dict[str, tuple[str, ...]] = {f"H6{x}-P": RACE_SHARES for x in "abcd"}


def role(hyp: str) -> str:
    """The model's role in the tables: its ROLE entry, "primary" when it has none.

    *hyp* is the model id. Returns the role string."""
    return ROLE.get(hyp, "primary")

#: PASS-1 (R4): a pass fits the change models only. The SQ3 levels (H4, H6,
#: H7) and MIS stay the primary run's 2024; the pass's manifest says so.
PASS_MODELS = tuple(m for m in MODELS if m[5] in UNIT_SAMPLES)
PASS_SKIPPED_NOTE = ("H4, H6, H7 and MIS skipped (PASS-1 R4): the SQ3 levels stay the "
                     "primary run's 2024; a pass fits the change models H5a-d and EXIT "
                     "only")
#: The models fitted in the three poverty forms (CL-3.14): the LEVEL models on
#: the poverty rate alone - H4a-d, H4b-USD and (D4.9) H7a, H7b, H7b-5. Derived,
#: not a prefix test: H7 left the "H4" prefix with SQ3-DIR.
POVERTY_FORM_HYPS: tuple[str, ...] = tuple(
    m[0] for m in MODELS if m[3] == ("poverty",) and m[5] not in UNIT_SAMPLES)

# THE VERDICT RULE (SQ3-DIR, methods 3.4; register decisions_sq1.md SQ3-DIR).
# Written in the methods chapter before this code and applied as written: alpha
# 5 %, the two-sided county-cluster p of the existing fits, no correction across
# hypotheses. A DIRECTED model is "supported" when its focal coefficient has the
# stated sign and p < alpha, "contradicted" when it has the opposite sign and
# p < alpha, "not supported" otherwise; an UNDIRECTED one is "supported" when
# p < alpha whatever the sign, "not supported" otherwise. The focal estimate is
# the linear poverty slope (the preregistered form, CL-3.14) for H4, H5, H7 and
# EXIT, and the JOINT Wald test over the four shares for H6. Every model of
# MODELS has its direction here; sensitivities (H4b-USD, H6b-USD, H5b-MAX,
# H6x-P, H7b-5) and the robustness rows (EXIT*) take their parent's direction,
# carry their role and enter no main verdict. Signs: every outcome is oriented
# so that positive = erosion for H5; a higher CRS class is a smaller discount.
NEGATIVE, POSITIVE, UNDIRECTED = "negative", "positive", "undirected"
DIRECTION: dict[str, str] = {
    "H4a": NEGATIVE, "H4b": NEGATIVE, "H4b-USD": NEGATIVE, "H4c": NEGATIVE,
    "H4d": UNDIRECTED,
    "H7a": NEGATIVE, "H7b": POSITIVE, "H7b-5": POSITIVE,
    "H5a": POSITIVE, "H5b": POSITIVE, "H5b-MAX": POSITIVE, "H5c": POSITIVE,
    "H5d": UNDIRECTED,
    "EXIT": POSITIVE, "EXIT-nosize": POSITIVE, "EXIT-2": POSITIVE,
    **{f"H6{x}{v}": UNDIRECTED for x in "abcd" for v in ("", "-P")},
    "H6b-USD": UNDIRECTED,
}
VERDICT_ALPHA: float = 0.05
VERDICT_RULE: str = "methods 3.4; two-sided county-cluster p; alpha 0.05; no correction"
#: The verdict table's role: its model's role, the poverty-control models as the
#: sensitivities they are (register SQ3-DIR).
VERDICT_ROLE: dict[str, str] = {"poverty control": "sensitivity"}
VERDICT_COLUMNS: tuple[str, ...] = (
    "hypothesis", "role", "outcome", "term", "expected_direction", "coef", "se", "p",
    "n", "verdict", "registration", "rule")

DYN_PRODUCER = "10_SQ2_indicators.py"


# #####################################################################
# 4  PURE FUNCTIONS - no file I/O, testable on small frames
# #####################################################################

def safe_div(a, b) -> np.ndarray:
    """Elementwise a/b with NaN where b is not a positive finite number.

    *a* and *b* are aligned array-likes, coerced to float (unparseable values
    become NaN). Returns the float array."""
    a = pd.to_numeric(pd.Series(a), errors="coerce").to_numpy(dtype=float)
    b = pd.to_numeric(pd.Series(b), errors="coerce").to_numpy(dtype=float)
    ok = np.isfinite(b) & (b > 0)
    out = np.full(len(a), np.nan)
    out[ok] = a[ok] / b[ok]
    return out


def county_key(state_fips, county_fips) -> pd.Series:
    """Five-digit county FIPS. acs_analysis carries the 3-digit code within
    the state, so county 001 in Florida and county 001 in Texas would
    otherwise be one cluster."""
    return (pd.Series(state_fips).astype(str).str.zfill(2)
            + pd.Series(county_fips).astype(str).str.zfill(3))


def build_tract_table(acs: pd.DataFrame, race: pd.DataFrame,
                      dyn: pd.DataFrame, analysis_fips: Sequence[str],
                      policy_counts: pd.DataFrame) -> pd.DataFrame:
    """One row per ACS tract with poverty, composition, the 2023/2024 panel
    sums and the sample flags.

    *policy_counts* (fips11, n_policies; policy_counts_2024) decides
    has_policy: at least one in-force 2024 policy, whatever the FIAR set.
    *analysis_fips*, the 2024 FIAR tract set, decides in_fiar_sample, the
    H4b-d / H6b-d sample. dyn_panel_tract is wider than that and only supplies
    columns, never the sample.

    *acs* holds the ACS tract variables, *race* the composition shares, *dyn*
    dyn_panel_tract. Returns the tract table.
    """
    a = acs[["fips11", "state_fips", "county_fips", "poverty_total",
             "below_poverty"]].copy()
    a["fips11"] = a["fips11"].astype(str)
    a["poverty"] = safe_div(a["below_poverty"], a["poverty_total"])
    a["county"] = county_key(a["state_fips"], a["county_fips"])

    # white_nh_share is drawn in the share panels (the reference group of the H6
    # models, never a regressor); it is carried only when the race file has it.
    r = race[["fips11", *RACE_SHARES,
              *[c for c in DISPLAY_ONLY_SHARES if c in race.columns]]].copy()
    r["fips11"] = r["fips11"].astype(str)

    d = dyn.copy()
    d["fips11"] = d["fips11_2020"].astype(str)
    keep = ["fips11", "n_policies_y0", "n_policies_y1", "n_contents_y0",
            "n_contents_y1", "cov_sum_y0",
            "cov_sum_y1", "ded_b_sum_y0", "ded_b_sum_y1", "n_ded_b_y0",
            "n_ded_b_y1", "share_contents_y0", "share_contents_y1",
            "in_cer_sample", "in_cdidii_sample"]
    d = d[[c for c in keep if c in d.columns]].drop_duplicates("fips11")

    t = a.merge(r, on="fips11", how="left").merge(d, on="fips11", how="left")
    universe = set(str(f) for f in analysis_fips)
    t["in_analysis"] = t["fips11"].isin(universe).astype(int)
    t["in_fiar_sample"] = ((t["in_analysis"] == 1)
                           & (t["n_policies_y1"].fillna(0) > 0))
    n24 = (policy_counts.assign(fips11=policy_counts["fips11"].astype(str))
           .set_index("fips11")["n_policies"])
    t["has_policy"] = (t["fips11"].map(n24).fillna(0) >= 1).astype(int)
    for flag in ("in_cer_sample", "in_cdidii_sample"):
        t[flag] = t[flag].fillna(False).astype(bool) if flag in t else False
    if "n_crs_discount" in policy_counts.columns:
        t = add_crs(t, policy_counts)
    return t


#: The CRS columns of sq2_core.aggregate_outcome_year(include_crs=True).
CRS_COUNTS: tuple[str, ...] = ("n_crs_discount", "n_crs_class10", "n_crs_null",
                               "crs_class_mean_discount")


def add_crs(t: pd.DataFrame, policy_counts: pd.DataFrame) -> pd.DataFrame:
    """D4.9 (H7): the two tract measures of the CRS class used to rate the
    policy, from the same 2024 snapshot as has_policy (D-M1, A2):
      crs_discount_share  class 1-9 policies over policies in force
      crs_depth           policy-weighted mean class among class 1-9 policies
                          (lower = deeper; NaN where the tract has none)
    plus n_crs_discount. Raises ValueError when class 1-9, class 10 and NULL do
    not add up to the policies in force (an out-of-range class)."""
    c = policy_counts.assign(fips11=policy_counts["fips11"].astype(str)).set_index("fips11")
    tot = c["n_crs_discount"] + c["n_crs_class10"] + c["n_crs_null"]
    bad = int((tot != c["n_policies"]).sum())
    if bad:
        raise ValueError(f"{bad} tract(s) where CRS class 1-9 + class 10 + NULL != "
                         "policies in force: a crsClassCode outside 1-10")
    t = t.copy()
    for col in CRS_COUNTS:
        t[col] = t["fips11"].map(c[col])
    t["crs_discount_share"] = safe_div(t["n_crs_discount"], t["fips11"].map(c["n_policies"]))
    t["crs_depth"] = pd.to_numeric(t["crs_class_mean_discount"], errors="coerce")
    return t


def max_coverage_share(cov_sum, n_policies, n_contents) -> np.ndarray:
    """cov_sum / (BLDG_MAX_USD * n_policies + CONT_MAX_USD * n_contents), NaN
    where the denominator is not positive. Raises ValueError when a share
    exceeds 1 + SHARE_TOL (coverage above the 44 CFR 61.6 limits is a data
    defect, not rounding); the float excess below that is clipped to 1.

    *cov_sum*, *n_policies* and *n_contents* are aligned per-tract sums.
    Returns the share array."""
    den = (BLDG_MAX_USD * pd.to_numeric(pd.Series(n_policies), errors="coerce")
           + CONT_MAX_USD * pd.to_numeric(pd.Series(n_contents), errors="coerce"))
    share = safe_div(cov_sum, den)
    bad = share > 1.0 + SHARE_TOL
    if bad.any():
        raise ValueError(f"max-coverage share above 1 + {SHARE_TOL:g} in "
                         f"{int(bad.sum())} row(s); max {np.nanmax(share):.6g}")
    return np.minimum(share, 1.0)


def n_share_above_one(t: pd.DataFrame, sfx: str) -> int:
    """Rows whose max-coverage share of snapshot *sfx* exceeds 1 before the
    clip (all within SHARE_TOL, or max_coverage_share has stopped the run)."""
    den = (BLDG_MAX_USD * pd.to_numeric(t[f"n_policies_{sfx}"], errors="coerce")
           + CONT_MAX_USD * pd.to_numeric(t[f"n_contents_{sfx}"], errors="coerce"))
    return int((safe_div(t[f"cov_sum_{sfx}"], den) > 1.0).sum())


def add_outcomes(t: pd.DataFrame) -> pd.DataFrame:
    """Level outcomes for 2024 and the change margins, each oriented so that
    positive = adverse. Transparent recomputations from the panel sums."""
    t = t.copy()
    for sfx in ("y0", "y1"):
        t[f"max_share_{sfx}"] = max_coverage_share(
            t[f"cov_sum_{sfx}"], t[f"n_policies_{sfx}"], t[f"n_contents_{sfx}"])
    # H5b-MAX: positive = adverse, the share fell
    t["max_share_decline"] = -(t["max_share_y1"] - t["max_share_y0"])
    t["mean_cov_y1"] = safe_div(t["cov_sum_y1"], t["n_policies_y1"])
    t["mean_cov_y0"] = safe_div(t["cov_sum_y0"], t["n_policies_y0"])
    t["mean_dedb_y1"] = safe_div(t["ded_b_sum_y1"], t["n_ded_b_y1"])
    t["mean_dedb_y0"] = safe_div(t["ded_b_sum_y0"], t["n_ded_b_y0"])
    t["CER"] = safe_div(t["n_policies_y0"] - t["n_policies_y1"],
                        t["n_policies_y0"])
    t["CDI"] = safe_div(t["mean_cov_y0"] - t["mean_cov_y1"], t["mean_cov_y0"])
    t["CTU"] = (pd.to_numeric(t["share_contents_y0"], errors="coerce")
                - pd.to_numeric(t["share_contents_y1"], errors="coerce"))
    t["DII_building"] = safe_div(t["mean_dedb_y1"] - t["mean_dedb_y0"],
                                 t["mean_dedb_y0"])
    return t


def add_controls(t: pd.DataFrame, acs: pd.DataFrame, nri: pd.DataFrame,
                 crosswalk: str, ct_relationship: str) -> tuple[pd.DataFrame, dict]:
    """D1's B1 controls onto the tract table: log_owner_occ from ACS
    B25003_002E and flood_eal from 08's tract flood index, whose Connecticut
    codes are renamed first (the join 11b_SQ3_coverage_gaps.py makes).

    *t* is the tract table, *acs* the ACS tract variables (owner_occupied),
    *nri* 08's tract flood index; *crosswalk* and *ct_relationship* are the
    paths of the Census files of the Connecticut rename. Returns (the table
    with log_owner_occ and flood_eal, the CT rename report)."""
    o = acs[["fips11", "owner_occupied"]].copy()
    o["fips11"] = o["fips11"].astype(str)
    e = nri[["fips11", "FLOOD_EALT"]].copy()
    e["fips11"], report = core_geo.harmonize_ct_tracts(
        e["fips11"].astype(str), crosswalk, ct_relationship)
    t = t.merge(o, on="fips11", how="left").merge(e, on="fips11", how="left")
    t["log_owner_occ"] = np.log1p(t["owner_occupied"])
    t["flood_eal"] = np.log1p(t["FLOOD_EALT"])
    return t, report


def add_poverty_forms(t: pd.DataFrame) -> pd.DataFrame:
    """The two extra poverty columns H4 is also fitted on.

    *t* is the tract table (not modified). Returns a copy with log_poverty_pct1
    = log(100 * poverty + 1) and poverty_sq = poverty^2."""
    t = t.copy()
    t["log_poverty_pct1"] = np.log(100.0 * t["poverty"] + 1.0)
    t["poverty_sq"] = t["poverty"] ** 2
    return t


def build_unit_table(dyn_unit: pd.DataFrame, unit_panel: pd.DataFrame) -> pd.DataFrame:
    """C20: one row per tract unit for the change models H5a-d and EXIT.

    *dyn_unit* (dyn_panel_unit) supplies the pooled sums of both snapshots and the
    in_cer_sample / in_cdidii_sample flags; *unit_panel* (07b) supplies the
    covariates as sums of counts over the unit's 2020 member tracts (ACS
    UNIT_ACS_YEAR) and the unit's State and county. Rates are recomputed from the
    sums. The outcome formulas and control transforms are this file's own
    (add_outcomes, the log1p of add_controls, add_poverty_forms)."""
    keep = ["unit_id", "n_policies_y0", "n_policies_y1", "n_contents_y0",
            "n_contents_y1", "cov_sum_y0", "cov_sum_y1",
            "ded_b_sum_y0", "ded_b_sum_y1", "n_ded_b_y0", "n_ded_b_y1",
            "share_contents_y0", "share_contents_y1", "in_cer_sample", "in_cdidii_sample"]
    d = dyn_unit[keep].copy()
    d["unit_id"] = d["unit_id"].astype(str)
    y = UNIT_ACS_YEAR
    u = unit_panel[["unit_id", "is_merged", "n_tracts_2020", "state_fips", "county",
                    f"below_poverty_acs{y}", f"poverty_total_acs{y}",
                    f"owner_occupied_acs{y}", "FLOOD_EALT"]].copy()
    u["unit_id"] = u["unit_id"].astype(str)
    t = d.merge(u, on="unit_id", how="left", validate="one_to_one")
    t["poverty"] = safe_div(t[f"below_poverty_acs{y}"], t[f"poverty_total_acs{y}"])
    t["owner_occupied"] = t[f"owner_occupied_acs{y}"]
    t["county"] = t["county"].astype(str)
    t["state_fips"] = t["state_fips"].astype(str)
    t["is_merged"] = t["is_merged"].fillna(False).astype(bool)
    for flag in ("in_cer_sample", "in_cdidii_sample"):
        t[flag] = t[flag].fillna(False).astype(bool)
    t = add_outcomes(t)
    t["log_owner_occ"] = np.log1p(t["owner_occupied"])
    t["flood_eal"] = np.log1p(t["FLOOD_EALT"])
    return add_poverty_forms(add_exit(t))


def add_exit(t: pd.DataFrame) -> pd.DataFrame:
    """D4.9 (EXIT): presence exit on the unit table - 1 when the unit had at
    least one policy in force at the first year end and none at the second, 0
    when it kept at least one, NaN when it had none at the first - and the
    book-size control log_n_policies_y0 = log(policies at the first year end)."""
    t = t.copy()
    n0 = pd.to_numeric(t["n_policies_y0"], errors="coerce")
    n1 = pd.to_numeric(t["n_policies_y1"], errors="coerce")
    t["presence_exit"] = np.where(n0 >= 1, (n1 == 0).astype(float), np.nan)
    t["log_n_policies_y0"] = np.log(n0.where(n0 >= 1))
    return t


def load_unit_table(base_dir: str) -> pd.DataFrame:
    """build_unit_table on IN_DYN_UNIT and the run's unit panel.

    *base_dir* is the root both are read under (the run root). Returns the unit
    table the change models are fitted on."""
    return build_unit_table(pd.read_parquet(os.path.join(base_dir, IN_DYN_UNIT)),
                            pd.read_parquet(os.path.join(base_dir, unit_panel_relpath())))


def model_n_note(fits: dict, hyps: Sequence[str]) -> str:
    """The model n of each change panel - the rows the fit used, read from the
    fitted results - and how many of them are merged units."""
    parts = []
    for h in hyps:
        f = fits.get(h, {}).get("linear")
        parts.append(f"{h} not estimated" if f is None else
                     f"{h} {int(f['res'].nobs):,} (of which {f['n_merged']:,} merged)")
    return (f"Model n, {GL.label('tract_unit_plural', False)}: "
            f"{'; '.join(parts)}.")


def flag_rescue_successors(t: pd.DataFrame, successors) -> pd.DataFrame:
    """rescue_successor: has_policy = 0 and the tract succeeds a retired 2010
    code carrying 2024 policies (*successors*, 11b's rescue_successors) - the
    tracts 11b excludes, and owner_units_excl drops."""
    t = t.copy()
    t["rescue_successor"] = ((t["has_policy"] == 0)
                             & t["fips11"].astype(str).isin(set(successors)))
    return t


def select_sample(t: pd.DataFrame, sample: str) -> pd.DataFrame:
    """The rows of one named model sample.

    *t* is the tract or unit table, *sample* one of owner_units,
    owner_units_excl (rescue successors dropped), observed (the FIAR tracts),
    cer, cdidii, observed_crs and observed_crs5 (FIAR tracts with at least one /
    CRS_DEPTH_MIN_SENS CRS-discounted policies), exit and exit2 (at least one /
    two baseline policies). Returns the selected rows; raises ValueError on an
    unknown name."""
    if sample == "owner_units":
        return t[t["owner_occupied"] > 0]
    if sample == "owner_units_excl":
        return t[(t["owner_occupied"] > 0) & ~t["rescue_successor"].astype(bool)]
    if sample == "observed":
        return t[t["in_fiar_sample"]]
    if sample == "cer":
        return t[t["in_cer_sample"]]
    if sample == "cdidii":
        return t[t["in_cdidii_sample"]]
    if sample == "observed_crs":
        return t[t["in_fiar_sample"] & (t["n_crs_discount"].fillna(0) >= 1)]
    if sample == "observed_crs5":
        return t[t["in_fiar_sample"] & (t["n_crs_discount"].fillna(0) >= CRS_DEPTH_MIN_SENS)]
    if sample == "exit":
        return t[pd.to_numeric(t["n_policies_y0"], errors="coerce") >= 1]
    if sample == "exit2":
        return t[pd.to_numeric(t["n_policies_y0"], errors="coerce") >= 2]
    raise ValueError(sample)


def household_fiar(fiar24: pd.DataFrame) -> np.ndarray:
    """The household FIAR per tract and bracket (rows x BRACKETS): the tract's
    median_premium over the bracket's midpoint (core_stats.B19001_MIDPOINTS),
    preregistration_sq4.md G1 - the median premium on both sides of MIS."""
    mp = pd.to_numeric(fiar24["median_premium"], errors="coerce").to_numpy(dtype=float)
    mid = np.array([core_stats.B19001_MIDPOINTS[f"hh_{b}"] for b in BRACKETS])
    return mp[:, None] / mid[None, :]


def misclassification(fiar24: pd.DataFrame,
                         grid: Sequence[float] = BURDEN_GRID) -> pd.DataFrame:
    """The tract-median rule against the household brackets, one row per
    burden threshold.

    A tract is burdened when FIAR_median exceeds the threshold; a household
    when the FIAR of its own income bracket does (household_fiar, G1). Weights
    are the sixteen bracket counts. 'missed' are burdened households in
    tracts the rule does not flag, 'wrongly_flagged' the reverse. Descriptive: no
    test.
    """
    hh = fiar24[[f"hh_{b}" for b in BRACKETS]].to_numpy(dtype=float)
    fh = household_fiar(fiar24)
    fm = pd.to_numeric(fiar24["FIAR_median"], errors="coerce").to_numpy(dtype=float)
    ok = np.isfinite(fm) & np.isfinite(hh).all(axis=1)
    hh, fh, fm = hh[ok], fh[ok], fm[ok]
    total = float(np.nansum(hh))
    rows = []
    for thr in grid:
        tract_b = fm > thr
        hh_b = np.where(np.isfinite(fh), fh > thr, False)
        w_tract = float(np.nansum(hh[tract_b]))
        w_hh = float(np.nansum(np.where(hh_b, hh, 0.0)))
        fn = float(np.nansum(np.where(hh_b & ~tract_b[:, None], hh, 0.0)))
        fp = float(np.nansum(np.where(~hh_b & tract_b[:, None], hh, 0.0)))
        rows.append({
            "threshold": thr,
            "n_tracts": int(ok.sum()),
            "households_total": total,
            "hh_burdened_tract_rule": w_tract,
            "hh_burdened_household_rule": w_hh,
            "hh_missed": fn,
            "hh_wrongly_flagged": fp,
            "hh_net_difference": w_tract - w_hh,
            "share_tract_rule": w_tract / total if total else np.nan,
            "share_household_rule": w_hh / total if total else np.nan,
            "share_missed": fn / total if total else np.nan,
            "share_wrongly_flagged": fp / total if total else np.nan,
            "share_net_difference": (w_tract - w_hh) / total if total else np.nan,
        })
    return pd.DataFrame(rows)


# #####################################################################
# 5  ESTIMATION AND DIAGNOSTICS
# #####################################################################

def _family(name: str):
    import statsmodels.api as sm
    if name == "gamma":
        return sm.families.Gamma(sm.families.links.Log())
    return sm.families.Binomial()


def design(d: pd.DataFrame, xcols: Sequence[str], controls: Sequence[str] = (),
           fe_col: str | None = None) -> tuple[np.ndarray, list[str]]:
    """The design matrix and its column names: const, the focal regressors,
    the controls, then one dummy per value of *fe_col* with the first dropped.

    *d* is the sample, *xcols* the focal regressors, *controls* the controls
    and *fe_col* the fixed-effect column (None: no fixed effects). Returns (X,
    names)."""
    import statsmodels.api as sm
    Xdf = d[[*xcols, *controls]].astype(float)
    if fe_col is not None:
        fe = pd.get_dummies(d[fe_col].astype(str), prefix="fe", drop_first=True,
                            dtype=float)
        Xdf = pd.concat([Xdf, fe], axis=1)
    X = sm.add_constant(Xdf.to_numpy(dtype=float), has_constant="add")
    return X, ["const", *Xdf.columns]


def fit_model(frame: pd.DataFrame, ycol: str, xcols: Sequence[str],
              family: str, controls: Sequence[str] = (),
              fe_col: str | None = None):
    """One statsmodels fit, cluster-robust on county, on the focal regressors,
    the *controls* and fixed effects on *fe_col*. Returns (results, design
    frame, groups) or None with a reason string."""
    import statsmodels.api as sm
    cols = ["county", ycol, *xcols, *controls, *([fe_col] if fe_col else [])]
    d = frame[cols].replace([np.inf, -np.inf], np.nan).dropna()
    if len(d) < 100:
        return None, f"only {len(d)} usable rows"
    y = d[ycol].to_numpy(dtype=float)
    X, _ = design(d, xcols, controls, fe_col)
    g = pd.factorize(d["county"])[0]
    if family == "fractional" and (y.min() < 0 or y.max() > 1):
        return None, "outcome outside [0, 1]"
    if family == "gamma" and y.min() <= 0:
        return None, f"{int((y <= 0).sum())} non-positive outcome value(s)"
    kw = {"cov_type": "cluster", "cov_kwds": {"groups": g}}
    if family == "ols":
        res = sm.OLS(y, X).fit(**kw)
    else:
        res = sm.GLM(y, X, family=_family(family)).fit(**kw)
    return (res, d, g), None


def deviance(res) -> float:
    """The deviance of a fit: a GLM's own, the residual sum of squares of an OLS
    fit (the Gaussian deviance; D4.9, H7b is the first OLS level model)."""
    return float(res.deviance if hasattr(res, "deviance") else res.ssr)


FAMILY_LABEL = {
    "ols": "OLS",
    "binomial": "GLM Binomial (logit)",
    "fractional": "fractional logit (Papke-Wooldridge)",
    "gamma": "GLM Gamma (log link)",
}


def coefficient_rows(hyp: str, label: str, ycol: str, xcols: Sequence[str],
                     family: str, res, n: int, n_counties: int,
                     controls: Sequence[str] = (),
                     spec: str = "linear",
                     joint_terms: Sequence[str] | None = None) -> list[dict]:
    """One row per regressor (const, focal, controls), a JOINT Wald row over
    *joint_terms* (default: the focal regressors) when they are more than one,
    and a STATE_FE row, the joint Wald test of every fixed-effect dummy, when
    the fit has any.

    *hyp*, *label*, *ycol* and *spec* label the rows; *xcols* and *controls*
    are the regressors in design order, *family* the model family, *res* the
    fitted results, *n* and *n_counties* the sample sizes. ci95_low/ci95_high
    are the results' own conf_int(CI_ALPHA) on the same county-clustered
    covariance (NaN on the Wald rows). Returns the rows as dicts."""
    names = ["const", *xcols, *controls]
    ci = np.asarray(res.conf_int(alpha=CI_ALPHA), dtype=float)
    rows = []
    for j, nm in enumerate(names):
        rows.append({
            "hypothesis": hyp, "spec": spec, "outcome": ycol, "outcome_label": label,
            "model": FAMILY_LABEL[family], "term": nm,
            "coef": float(res.params[j]), "se": float(res.bse[j]),
            "z": float(res.params[j] / res.bse[j]) if res.bse[j] else np.nan,
            "p_two_sided": float(res.pvalues[j]),
            "ci95_low": float(ci[j, 0]), "ci95_high": float(ci[j, 1]),
            "n": n, "n_counties": n_counties,
        })
    joint = list(xcols if joint_terms is None else joint_terms)
    if len(joint) > 1:
        k = len(res.params)
        R = np.zeros((len(joint), k))
        for i, term in enumerate(joint):
            R[i, 1 + list(xcols).index(term)] = 1.0
        w = res.wald_test(R, scalar=True)
        rows.append({
            "hypothesis": hyp, "spec": spec, "outcome": ycol, "outcome_label": label,
            "model": FAMILY_LABEL[family], "term": "JOINT",
            "coef": np.nan, "se": np.nan, "z": float(w.statistic),
            "p_two_sided": float(w.pvalue), "ci95_low": np.nan, "ci95_high": np.nan,
            "n": n, "n_counties": n_counties,
        })
    k = len(res.params)
    first_fe = 1 + len(xcols) + len(controls)
    if k > first_fe:
        R = np.zeros((k - first_fe, k))
        for i in range(k - first_fe):
            R[i, first_fe + i] = 1.0
        w = res.wald_test(R, scalar=True)
        rows.append({
            "hypothesis": hyp, "spec": spec, "outcome": ycol, "outcome_label": label,
            "model": FAMILY_LABEL[family], "term": "STATE_FE",
            "coef": np.nan, "se": np.nan, "z": float(w.statistic),
            "p_two_sided": float(w.pvalue), "ci95_low": np.nan, "ci95_high": np.nan,
            "n": n, "n_counties": n_counties,
        })
    return rows


def diagnostic_errors() -> tuple[type[BaseException], ...]:
    """D4.4: the numerical failures a diagnostic may meet on a fitted design - a
    singular matrix, a perfectly separated or degenerate auxiliary fit, a
    decile split that cannot be made. diagnostics() records these in
    diag_failures; anything else is a programming error and raises.

    No argument. Returns the exception classes."""
    from statsmodels.tools.sm_exceptions import MissingDataError, PerfectSeparationError
    return (np.linalg.LinAlgError, ValueError, ZeroDivisionError, FloatingPointError,
            PerfectSeparationError, MissingDataError)


def diagnostics(res, d: pd.DataFrame, ycol: str, xcols: Sequence[str],
                family: str, g: np.ndarray, controls: Sequence[str] = (),
                fe_col: str | None = None,
                vif_each: bool = False) -> tuple[dict, dict]:
    """The six checks, on the full design the model was fitted on. VIF covers
    the focal regressors and the controls, not the fixed-effect dummies;
    *vif_each* adds one vif_<regressor> per focal regressor. A check that fails
    numerically (diagnostic_errors) leaves its numbers NaN and is named, with
    the error, in diag_failures ("" when every check ran). Returns (numbers,
    arrays-for-the-figure)."""
    import statsmodels.api as sm
    errors = diagnostic_errors()
    failures: list[str] = []
    y = d[ycol].to_numpy(dtype=float)
    X, _ = design(d, xcols, controls, fe_col)
    n = len(y)
    out: dict[str, object] = {}
    fitted = np.asarray(res.fittedvalues, dtype=float)

    if family == "ols":
        resid = np.asarray(res.resid, dtype=float)
        out["r2"] = float(res.rsquared)
        out["dispersion"] = np.nan
        out["deviance"] = np.nan
    else:
        resid = np.asarray(res.resid_deviance, dtype=float)
        out["r2"] = np.nan
        out["deviance"] = float(res.deviance)
        out["dispersion"] = float(res.pearson_chi2) / float(res.df_resid)

    sq = resid ** 2
    tot = float(np.nansum(sq))
    o = np.argsort(-sq)
    for k in (1, 10, 100):
        out[f"resid_share_top{k}"] = (float(np.nansum(sq[o[:k]])) / tot
                                      if tot > 0 else np.nan)

    cook = None
    try:
        plain = (sm.OLS(y, X).fit() if family == "ols"
                 else sm.GLM(y, X, family=_family(family)).fit())
        cook = np.asarray(plain.get_influence().cooks_distance[0], dtype=float)
        out["cooks_max"] = float(np.nanmax(cook))
        out["cooks_n_above_4n"] = int(np.nansum(cook > 4.0 / n))
    except errors as exc:
        out["cooks_max"] = np.nan
        out["cooks_n_above_4n"] = np.nan
        failures.append(f"cooks: {type(exc).__name__}: {exc}")

    try:
        if family == "ols":
            # RESET exactly as statsmodels linear_reset(power=3, test_type="fitted"), built here
            # because linear_reset (statsmodels 0.14.6) does not pass cov_kwargs on to OLS.fit
            # and so cannot use the county-clustered covariance.
            Z = np.column_stack([X, fitted ** 2, fitted ** 3])
            aux = sm.OLS(y, Z).fit(cov_type="cluster", cov_kwds={"groups": g})
            k = X.shape[1]
            R = np.zeros((2, Z.shape[1]))
            R[0, k] = 1.0
            R[1, k + 1] = 1.0
            w = aux.wald_test(R, scalar=True)
            out["form_test"] = "RESET"
            out["form_stat"] = float(w.statistic)
            out["form_p"] = float(w.pvalue)
        else:
            eta = np.asarray(res.predict(which="linear"), dtype=float)
            Z = sm.add_constant(np.column_stack([eta, eta ** 2]))
            aux = sm.GLM(y, Z, family=_family(family)).fit(cov_type="cluster", cov_kwds={"groups": g})
            out["form_test"] = "Pregibon link"
            out["form_stat"] = float(aux.params[2])
            out["form_p"] = float(aux.pvalues[2])
    except errors as exc:
        out["form_test"], out["form_stat"], out["form_p"] = "n/a", np.nan, np.nan
        failures.append(f"form: {type(exc).__name__}: {exc}")

    out["vif_max"] = np.nan
    n_reg = len(xcols) + len(controls)
    if n_reg > 1:
        try:
            from statsmodels.stats.outliers_influence import variance_inflation_factor as vif
            out["vif_max"] = float(max(vif(X, j + 1)
                                       for j in range(n_reg)))
            if vif_each:
                for j, nm in enumerate(xcols):
                    out[f"vif_{nm}"] = float(vif(X, j + 1))
        except errors as exc:
            failures.append(f"vif: {type(exc).__name__}: {exc}")

    cal = None
    try:
        q = pd.qcut(pd.Series(fitted), 10, duplicates="drop", labels=False)
        c = pd.DataFrame({"q": q, "obs": y, "pred": fitted})
        cal = c.groupby("q", observed=True).agg(obs=("obs", "mean"),
                                                pred=("pred", "mean"))
        gap = (np.abs(cal["obs"] - cal["pred"])
               / np.where(np.abs(cal["pred"]) > 0, np.abs(cal["pred"]), np.nan))
        out["calibration_max_rel_gap"] = float(np.nanmax(gap))
    except errors as exc:
        out["calibration_max_rel_gap"] = np.nan
        failures.append(f"calibration: {type(exc).__name__}: {exc}")

    out["diag_failures"] = "; ".join(failures)
    return out, {"fitted": fitted, "resid": resid, "cook": cook, "cal": cal,
                 "n": n}


# #####################################################################
# 6  FIGURES
# #####################################################################

#: Outcomes in USD whose diagnostic figures plot fitted and calibration values
#: in USD thousand: column -> (multiplier, unit).
DIAG_SCALE: dict[str, tuple[float, str]] = {
    "mean_cov_y1": (1e-3, GL.USD_THOUSAND),
    "mean_dedb_y1": (1e-3, GL.USD_THOUSAND),
}


def draw_diagnostics(hyp: str, label: str, arrays: dict, path: str,
                     ycol: str | None = None) -> None:
    """Draw one model's four diagnostic panels: residuals vs fitted, the normal
    Q-Q of the residuals, calibration by decile and Cook's D (dashed at 4/n).

    *hyp* and *label* name the model, *arrays* is diagnostics()' record
    (fitted, resid, cal, cook, n), *path* the PNG written, *ycol* the outcome
    (DIAG_SCALE sets its display unit). Records the file in FIGURES_WRITTEN;
    returns nothing."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import statsmodels.api as sm
    k, unit = DIAG_SCALE.get(ycol, (1.0, None))
    suffix = f" ({unit})" if unit else ""
    fig, ax = plt.subplots(2, 2, figsize=(9.2, 6.6))
    fv, rs = arrays["fitted"], arrays["resid"]
    ax[0, 0].scatter(k * fv, rs, s=3, alpha=0.25, edgecolors="none")
    ax[0, 0].axhline(0, color="0.5", lw=0.8)
    ax[0, 0].set_xlabel(f"fitted{suffix}")
    ax[0, 0].set_ylabel("residual")
    ax[0, 0].set_title("residuals vs fitted", fontsize=9)
    sm.qqplot(rs, line="s", ax=ax[0, 1], markersize=2, alpha=0.3)
    ax[0, 1].set_title("normal Q-Q of residuals", fontsize=9)
    cal = arrays["cal"]
    if cal is not None:
        ax[1, 0].plot(k * cal["pred"], k * cal["obs"], "o-", ms=4)
        lo = k * float(min(cal["pred"].min(), cal["obs"].min()))
        hi = k * float(max(cal["pred"].max(), cal["obs"].max()))
        ax[1, 0].plot([lo, hi], [lo, hi], "--", color="0.5", lw=0.9)
        ax[1, 0].set_xlabel(f"mean predicted{suffix}")
        ax[1, 0].set_ylabel(f"mean observed{suffix}")
    ax[1, 0].set_title("calibration by decile", fontsize=9)
    cook = arrays["cook"]
    if cook is not None:
        ax[1, 1].plot(np.arange(len(cook)), cook, lw=0.4)
        ax[1, 1].axhline(4.0 / arrays["n"], color="0.5", ls="--", lw=0.9)
        ax[1, 1].set_xlabel("observation")
        ax[1, 1].set_ylabel("Cook's D")
    ax[1, 1].set_title("influence (dashed = 4/n)", fontsize=9)
    fig.suptitle(f"{GL.cap(label)}  (n={arrays['n']})", fontsize=11)
    foot = GL.wrap(f"Model {hyp}.", fig.get_figwidth(), 8)
    fig.text(0.5, 0.005, foot, ha="center", va="bottom", fontsize=GL.STYLE_ANNOT)
    fig.tight_layout(rect=(0, 0.01 + GL.text_height(foot, fig.get_figheight(), 8), 1, 1))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=130)
    FIGURES_WRITTEN.append(path)
    plt.close(fig)


def draw_misclassification(mis: pd.DataFrame, path: str) -> None:
    """Draw MIS: the share of households the tract-median rule misses, wrongly
    flags and the absolute net difference, by burden threshold.
    Descriptive.

    *mis* is the MIS table, *path* the PNG written. Records the file in
    FIGURES_WRITTEN; returns nothing."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    x = mis["threshold"]
    ax.plot(x, 100 * mis["share_missed"], "o-",
            label="missed by the tract rule")
    ax.plot(x, 100 * mis["share_wrongly_flagged"], "s-",
            label="wrongly flagged")
    ax.plot(x, 100 * mis["share_net_difference"].abs(), "^--",
            label="net difference")
    ax.set_xlabel(f"burden threshold, {GL.abbr('FIAR')} (premium / income)")
    ax.set_ylabel(f"share of households ({GL.PCT})")
    ax.set_title("Households the tract-median rule misclassifies, "
                 "by burden threshold")
    ax.legend(frameon=False, fontsize=8)
    foot = GL.wrap("Misclassification appendix (MIS). Household "
                   f"{GL.abbr('FIAR')}: tract median premium / income-bracket "
                   "midpoint (B19001). Descriptive.", fig.get_figwidth(), 8)
    fig.text(0.5, 0.005, foot, ha="center", va="bottom", fontsize=GL.STYLE_ANNOT)
    fig.tight_layout(rect=(0, 0.01 + GL.text_height(foot, fig.get_figheight(), 8), 1, 1))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=150)
    FIGURES_WRITTEN.append(path)
    plt.close(fig)


# (column) -> (panel title, multiplier, unit) for the result figures
PANEL_UNITS: dict[str, tuple[str, float, str]] = {
    "has_policy":        (GL.label("presence", False), 100.0, GL.UNIT["presence"]),
    "max_share_y1":      (GL.label("coverage_max_share", False), 100.0,
                          GL.UNIT["coverage_max_share"]),
    "mean_cov_y1":       (GL.label("coverage", False), 1e-3, GL.USD_THOUSAND),
    "share_contents_y1": (GL.label("contents", False), 100.0, GL.UNIT["contents"]),
    "mean_dedb_y1":      (GL.label("deductible_building", False), 1.0,
                          GL.UNIT["deductible_building"]),
    "CER":               (GL.label("CER", False), 100.0, GL.UNIT["CER"]),
    "CDI":               (GL.label("CDI", False), 100.0, GL.UNIT["CDI"]),
    "CTU":               (GL.label("CTU", False), 100.0, GL.UNIT["CTU"]),
    "DII_building":      (GL.label("DII_building", False), 100.0,
                          GL.UNIT["DII_building"]),
    "crs_discount_share": (GL.label("crs_discount_share", False), 100.0,
                           GL.UNIT["crs_discount_share"]),
    "crs_depth":         (GL.label("crs_class_depth", False), 1.0,
                          GL.UNIT["crs_class_depth"]),
    "presence_exit":     (GL.label("presence_exit", False), 100.0,
                          GL.UNIT["presence_exit"]),
}
#: Change-figure panels whose quantity is a rate over the period, not a change
#: of a level: the axis names the period without "change".
RATE_PANELS: frozenset[str] = frozenset({"presence_exit"})
#: share column -> legend label, in display order (White first; never modelled).
GROUP_LABEL: dict[str, str] = {GL.RACE_COLUMN[k]: GL.abbr(k) for k in GL.RACE_KEYS}
SHARE_BINS: tuple[float, ...] = (0.0, 0.10, 0.25, 0.50, 1.0001)
SHARE_LABELS: tuple[str, ...] = ("<10", "10-25", "25-50", ">50")
MIN_BIN_N: int = 30   # a share class with fewer tracts is not drawn
Z95: float = 1.96     # every whisker is a 95 % confidence interval
#: The bin-mean CI of every result figure (CL-4.9).
CI_KEY: str = "mean_county_cluster"
#: Model curves run between these quantiles of the panel's poverty share.
CURVE_QUANTILES: tuple[float, float] = (0.05, 0.95)


@functools.lru_cache(maxsize=1)
def _cluster_mean():
    """11c's cluster_mean (OLS on a constant, cluster-robust on county): the one
    county-clustered mean of SQ3, loaded lazily - 11c loads this module."""
    return core_io.load_sibling("11c_SQ3_group_means.py",
                                "_group_means_for_sq3_equity").cluster_mean


def _bin_means(d: pd.DataFrame, xcol: str, ycol: str, bins) -> pd.DataFrame:
    """Mean of *xcol* and *ycol* within *bins*, n, and the county-clustered
    standard error of the *ycol* mean (11c.cluster_mean on d['county'])."""
    cm = _cluster_mean()
    rows = {}
    for key, g in d.groupby(bins, observed=True):
        n, m, se = cm(g[ycol], g["county"])
        rows[key] = {"x": float(g[xcol].mean()), "y": m, "n": n, "se": se}
    return pd.DataFrame.from_dict(rows, orient="index", columns=["x", "y", "n", "se"])


def _curve_range_note() -> str:
    lo, hi = (int(round(100 * q)) for q in CURVE_QUANTILES)
    return (f"drawn from the {lo}th to the {hi}th percentile of the "
            f"{GL.label('poverty', False)}")


CURVE_NOTE: str = (f"Model curve: average prediction over the fitted sample with "
                   f"the {GL.label('poverty', False)} set to each value; each tract "
                   f"keeps its own controls and State; {_curve_range_note()}. "
                   f"Whiskers: {GL.ci(CI_KEY)}.")


def h4_curve_note(best: dict) -> str:
    """The H4 footnote: the form drawn in each panel and the AIC rule.

    *best* maps each H4 panel's model to its lowest-AIC poverty form. Returns the
    footnote text."""
    forms = ", ".join(f"{h} {best.get(h, 'none')}" for h in sorted(best))
    return (f"Model curve per panel: the {GL.label('poverty', False)} form (linear, "
            f"log, quadratic) with the lowest AIC, read from best_spec_by_aic in "
            f"sq3_diagnostics.csv ({forms}); the preregistered form is linear, all "
            f"three are in sq3_coefficients.csv. Average prediction over the fitted "
            f"sample with the {GL.label('poverty', False)} set to each value; each "
            f"tract keeps its own controls and State; {_curve_range_note()}. "
            f"Whiskers: {GL.ci(CI_KEY)}.")


def draw_poverty_panels(t: pd.DataFrame, fits: dict, hyps: Sequence[str],
                        title: str, path: str, zero_line: bool,
                        specs: Sequence[str] = ("linear",),
                        note: str = CURVE_NOTE,
                        best: dict | None = None) -> None:
    """One panel per hypothesis: 20 poverty-quantile bin means with their 95 %
    county-clustered confidence intervals (points) and the fitted model's curve
    (line): at each poverty value,
    poverty is set to that value for every tract in the fitted sample, each
    tract keeps its own controls and State, the model predicts on the response
    scale and the predictions are averaged (the construction of an average
    partial effect; for OLS it equals the prediction at the means). *best*
    (hypothesis -> form) overrides *specs* per panel."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rows = [m for m in MODELS if m[0] in hyps]
    fig, axes = plt.subplots(1, len(rows), figsize=(3.9 * len(rows), 3.8))
    axes = np.atleast_1d(axes)
    for ax, (hyp, _lab, ycol, _x, _fam, samp, _ctl) in zip(axes, rows, strict=False):
        name, k, unit = PANEL_UNITS[ycol]
        d = select_sample(t, samp)[["poverty", "county", ycol]].replace(
            [np.inf, -np.inf], np.nan).dropna()
        if len(d) >= 100:
            gg = _bin_means(d, "poverty", ycol,
                            pd.qcut(d["poverty"], 20, duplicates="drop"))
            ax.errorbar(100 * gg["x"], k * gg["y"], yerr=k * Z95 * gg["se"],
                        fmt="o", ms=3.5, lw=0.9, capsize=2, color="C0",
                        label=f"bin mean, 20 {GL.label('poverty', False)} bins "
                              f"(95 % CI)")
            if hyp in fits:
                p = np.linspace(d["poverty"].quantile(CURVE_QUANTILES[0]),
                                d["poverty"].quantile(CURVE_QUANTILES[1]), 100)
                drawn = (best[hyp],) if best and hyp in best else specs
                for spec, fit in fits[hyp].items():
                    if spec not in drawn:
                        continue
                    cols, values = POVERTY_SPECS[spec]
                    colour, style, name_ = CURVE_STYLE[spec]
                    curve = []
                    for pv in p:
                        Xp = fit["X"].copy()
                        # the poverty columns follow const (design order)
                        Xp[:, 1:1 + len(cols)] = values(pv)
                        curve.append(float(np.mean(fit["res"].predict(Xp))))
                    ax.plot(100 * p, k * np.asarray(curve), color=colour,
                            linestyle=style, lw=1.6, label=name_)
        if zero_line:
            ax.axhline(0.0, color="0.6", lw=0.8)
        ax.set_xlabel(GL.label("poverty"))
        # a change panel (H5) names its quantity on the axis: one quantity, one unit
        # (a rate over the period, such as presence exit, is not a "change")
        if zero_line:
            what = "" if ycol in RATE_PANELS else "change "
            ax.set_ylabel(f"{what}{GL.period(*run_years())} ({unit})")
        else:
            ax.set_ylabel(unit)
        ax.set_title(GL.cap(name), fontsize=GL.STYLE_PANEL)
    axes[0].legend(frameon=False, fontsize=8, loc="best")
    fig.suptitle(title, fontsize=11)
    sign = GL.sign_note([m[2] for m in rows]) if zero_line else ""
    foot = GL.wrap(f"{note} {sign} Panels, left to right: models "
                   f"{', '.join(m[0] for m in rows)}.".replace("  ", " "),
                   fig.get_figwidth(), 8)
    fig.text(0.5, 0.01, foot, ha="center", va="bottom", fontsize=GL.STYLE_ANNOT)
    fig.tight_layout(rect=(0, 0.02 + GL.text_height(foot, fig.get_figheight(), 8), 1, 1))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=150)
    FIGURES_WRITTEN.append(path)
    plt.close(fig)


# spec -> (colour, line style, legend label)
CURVE_STYLE: dict[str, tuple[str, str, str]] = {
    "linear": ("C3", "-", "model curve, linear (preregistered)"),
    "log": ("C3", "-", f"model curve, log({GL.label('poverty', False)} + 1)"),
    "quadratic": ("C1", ":", "model curve, quadratic"),
}


def draw_share_panels(t: pd.DataFrame, hyps: Sequence[str], title: str,
                      path: str) -> None:
    """One panel per outcome; within it, the outcome mean (with its 95 %
    county-clustered confidence interval) by the share of each group in the
    tract, in four classes.
    White, non-Hispanic is drawn although it is the models' reference group and
    never a regressor. This is descriptive: the joint Wald tests are in the
    coefficient table.

    *t* is the tract table, *hyps* the models (one panel each), *title* the
    figure title and *path* the PNG written. Records the file in
    FIGURES_WRITTEN; returns nothing."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    rows = [m for m in MODELS if m[0] in hyps]
    fig, axes = plt.subplots(1, len(rows), figsize=(3.9 * len(rows), 3.8))
    axes = np.atleast_1d(axes)
    pos = np.arange(len(SHARE_LABELS))
    for ax, (_hyp, _lab, ycol, _x, _fam, samp, _ctl) in zip(axes, rows, strict=False):
        name, k, unit = PANEL_UNITS[ycol]
        base = select_sample(t, samp)
        shown = [s for s in GROUP_LABEL if s in base.columns]
        for j, share in enumerate(shown):
            d = base[[share, "county", ycol]].replace([np.inf, -np.inf], np.nan).dropna()
            if len(d) < 100:
                continue
            b = pd.cut(d[share], SHARE_BINS, right=False, labels=SHARE_LABELS)
            gg = _bin_means(d, share, ycol, b).reindex(SHARE_LABELS)
            gg.loc[gg["n"].fillna(0) < MIN_BIN_N, ["y", "se"]] = np.nan
            off = (j - (len(shown) - 1) / 2) * 0.12
            ax.errorbar(pos + off, k * gg["y"], yerr=k * Z95 * gg["se"], fmt="o-",
                        ms=3.5, lw=1.0, capsize=2, label=GROUP_LABEL[share])
        ax.set_xticks(pos, SHARE_LABELS)
        ax.set_xlabel(f"share of population ({GL.PCT}), class")
        ax.set_ylabel(f"{GL.cap(name)} ({unit})")      # quantity + unit (CL-4.6)
        ax.set_title(GL.cap(name), fontsize=GL.STYLE_PANEL)
    axes[0].legend(frameon=False, fontsize=8, loc="best")
    fig.suptitle(title, fontsize=11)
    foot = GL.wrap(f"Whiskers: {GL.ci(CI_KEY)}. Panels, left to right: "
                   f"models {', '.join(m[0] for m in rows)}.", fig.get_figwidth(), 8)
    fig.text(0.5, 0.01, foot, ha="center", va="bottom", fontsize=GL.STYLE_ANNOT)
    fig.tight_layout(rect=(0, 0.02 + GL.text_height(foot, fig.get_figheight(), 8), 1, 1))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=150)
    FIGURES_WRITTEN.append(path)
    plt.close(fig)


def h6_side_by_side(coef: pd.DataFrame) -> pd.DataFrame:
    """H6a-d without and with the poverty control, one row per hypothesis and
    term (the four shares, poverty, JOINT over the four shares)."""
    rows = []
    for x in "abcd":
        base, pov = f"H6{x}", f"H6{x}-P"
        a = coef[(coef["hypothesis"] == base) & (coef["spec"] == "linear")].set_index("term")
        b = coef[(coef["hypothesis"] == pov) & (coef["spec"] == "linear")].set_index("term")
        if a.empty and b.empty:
            continue
        for term in (*RACE_SHARES, "poverty", "JOINT"):
            row = {"hypothesis": base, "outcome": (a if not a.empty else b)["outcome"].iloc[0],
                   "term": term}
            for tag, src in (("without_poverty", a), ("with_poverty", b)):
                hit = src.loc[term] if term in src.index else None
                for col in ("coef", "se", "z", "p_two_sided", "n"):
                    row[f"{col}_{tag}"] = (float(hit[col]) if hit is not None
                                           else np.nan)
            rows.append(row)
    return pd.DataFrame(rows)


@functools.cache
def verdict_words() -> dict[str, str]:
    """The three verdict words and the no-verdict marker, imported from
    10b_SQ2_robustness (H2's), so SQ2 and SQ3 say the same thing in the same
    words. Loaded on first use, never at import (IMPORT CONTRACT).

    Returns {"supported", "contradicted", "not supported", "descriptive"} ->
    the words."""
    rob = core_io.load_sibling("10b_SQ2_robustness.py", "_rob_for_sq3_verdicts")
    return {"supported": rob.H2_VERDICT_SUPPORTED,
            "contradicted": rob.H2_VERDICT_CONTRADICTED,
            "not supported": rob.H2_VERDICT_NOT_SUPPORTED,
            "descriptive": rob.H2_VERDICT_DESCRIPTIVE}


def assign_verdict(coef: float, p: float, direction: str,
                   alpha: float = VERDICT_ALPHA) -> str:
    """The methods-3.4 verdict of one focal estimate (see THE VERDICT RULE).

    *coef* is the focal coefficient (ignored when undirected; NaN for a joint
    test), *p* its two-sided p, *direction* NEGATIVE, POSITIVE or UNDIRECTED,
    *alpha* the level, applied strictly (p == alpha is not significant).
    Returns one of the three verdict words."""
    w = verdict_words()
    if not np.isfinite(p) or p >= alpha:
        return w["not supported"]
    if direction == UNDIRECTED:
        return w["supported"]
    if direction not in (NEGATIVE, POSITIVE):
        raise ValueError(f"unknown direction {direction!r}")
    if not np.isfinite(coef) or coef == 0:
        return w["not supported"]
    stated = coef < 0 if direction == NEGATIVE else coef > 0
    return w["supported"] if stated else w["contradicted"]


def verdict_rows(coef: pd.DataFrame, h6: pd.DataFrame | None) -> pd.DataFrame:
    """sq3_verdicts.csv: one verdict row per fitted model of MODELS, in MODELS
    order, plus, for H6a-d, one row per share with its sign and p and no
    verdict (info).

    *coef* is the coefficient table this run wrote, *h6* the H6-poverty table
    (None in a pass, which fits no H6 model). Focal estimate: the linear poverty
    row (H4, H5, H7, EXIT); for H6a-d and H6a-P..H6d-P the JOINT Wald p of the
    H6-poverty table (without / with poverty), which must equal the coefficient
    table's JOINT row - it is copied from it; H6b-USD (not in that table) its
    JOINT row. No model is re-fitted. Returns the frame in VERDICT_COLUMNS."""
    lin = coef[coef["spec"] == "linear"]
    fitted = set(lin["hypothesis"])
    rows: list[dict] = []

    def row(hyp: str, r: pd.Series, term: str, p: float, verdict: str) -> dict:
        rl = role(hyp)
        return {"hypothesis": hyp, "role": VERDICT_ROLE.get(rl, rl),
                "outcome": r["outcome"], "term": term,
                "expected_direction": DIRECTION[hyp],
                "coef": float(r["coef"]), "se": float(r["se"]), "p": float(p),
                "n": int(r["n"]), "verdict": verdict,
                "registration": REGISTRATION.get(hyp, ""), "rule": VERDICT_RULE}

    for hyp, _lab, _y, xcols, *_ in MODELS:
        if hyp not in fitted:
            continue
        m = lin[lin["hypothesis"] == hyp].set_index("term")
        if len(xcols) > 1:                             # H6: the joint Wald test
            r = m.loc["JOINT"]
            p = float(r["p_two_sided"])
            base, pov = hyp.removesuffix("-P"), hyp.endswith("-P")
            if h6 is not None and base in set(h6["hypothesis"]):
                hit = h6[(h6["hypothesis"] == base) & (h6["term"] == "JOINT")].iloc[0]
                p6 = float(hit["p_two_sided_with_poverty" if pov
                               else "p_two_sided_without_poverty"])
                if p6 != p:
                    raise AssertionError(f"{hyp}: the H6-poverty table's JOINT p {p6} "
                                         f"is not the coefficient table's {p}")
                p = p6
            rows.append(row(hyp, r, "JOINT", p,
                            assign_verdict(np.nan, p, DIRECTION[hyp])))
            if role(hyp) == "primary":                 # info: each share, no verdict
                for share in RACE_SHARES:
                    s_r = m.loc[share]
                    rows.append(row(hyp, s_r, share, float(s_r["p_two_sided"]),
                                    verdict_words()["descriptive"]))
        else:
            r = m.loc[xcols[0]]
            rows.append(row(hyp, r, xcols[0], float(r["p_two_sided"]),
                            assign_verdict(float(r["coef"]), float(r["p_two_sided"]),
                                           DIRECTION[hyp])))
    return pd.DataFrame(rows, columns=list(VERDICT_COLUMNS))


# #####################################################################
# 7  AVERAGE MARGINAL EFFECTS OF THE LOGITS (F-38, CL-4.10)
# #####################################################################
#: The binomial and fractional logits whose AMEs sq3_marginal_effects.csv carries.
AME_HYPS: tuple[str, ...] = ("H4a", "H4b", "H4c", "H7a", "EXIT", "EXIT-nosize",
                             "EXIT-2", "H6a", "H6b", "H6c", "H6a-P", "H6b-P", "H6c-P")
#: The outcome as the scale text names it.
AME_OUTCOME_NOUN: dict[str, str] = {
    "has_policy": "presence",
    "max_share_y1": GL.label("coverage_max_share", False),
    "share_contents_y1": GL.label("contents", False),
    "crs_discount_share": GL.label("crs_discount_share", False),
    "presence_exit": "presence exit",
}
#: Regressors in log points (log1p of a count or a loss, log of poverty % + 1,
#: log of the policies at the first year end).
AME_LOG_TERMS: frozenset[str] = frozenset({"log_owner_occ", "flood_eal",
                                           "log_poverty_pct1", "log_n_policies_y0"})


def _ame_term_noun(term: str) -> str:
    if term == "poverty":
        return GL.label("poverty", False)
    if term in RACE_SHARES:
        key = next(k for k, c in GL.RACE_COLUMN.items() if c == term)
        return f"{GL.label(key, False)} share"
    return {"log_owner_occ": "owner-occupied units (log1p)",
            "flood_eal": f"{GL.label('flood_eal_short', False)} (log1p)",
            "log_poverty_pct1": f"({GL.label('poverty', False)} in % + 1)",
            "log_n_policies_y0": "policies in force at the first year end (log)",
            }.get(term, term)


def ame_scale(ycol: str, term: str, total: bool = False) -> tuple[float, str]:
    """(multiplier from the 0-1 dydx, scale text). The outcome is a 0-1 share or
    probability, written in pp; a share regressor is per pp of the share, which
    leaves the 0-1 dydx unchanged; a log regressor is per log point (x 100).

    *ycol* is the outcome, *term* the regressor, *total* marks the quadratic
    total effect."""
    outcome = AME_OUTCOME_NOUN.get(ycol, ycol)
    if term in AME_LOG_TERMS:
        return 100.0, f"pp of {outcome} per log point of {_ame_term_noun(term)}"
    text = f"pp of {outcome} per pp of {_ame_term_noun(term)}"
    return 1.0, text + ("; total effect, linear + quadratic" if total else "")


def quadratic_total_ame(res, X: np.ndarray, p_col: int = 1,
                        q_col: int = 2) -> tuple[float, float]:
    """The total derivative d mean / d poverty of a logit-link GLM with poverty
    in column *p_col* and poverty^2 in *q_col*, averaged over the fitted sample:
    mean(mu (1 - mu) (b_p + 2 b_q p)). SE by the delta method on the results'
    own (county-clustered) covariance, with a central-difference gradient.

    *res* is the fitted GLM, *X* its design. Returns (AME, SE)."""
    X = np.asarray(X, dtype=float)
    beta = np.asarray(res.params, dtype=float)
    p = X[:, p_col]

    def ame(b: np.ndarray) -> float:
        mu = 1.0 / (1.0 + np.exp(-(X @ b)))
        return float(np.mean(mu * (1.0 - mu) * (b[p_col] + 2.0 * b[q_col] * p)))

    grad = np.zeros_like(beta)
    for j in range(len(beta)):
        h = 1e-6 * max(1.0, abs(beta[j]))
        up, dn = beta.copy(), beta.copy()
        up[j] += h
        dn[j] -= h
        grad[j] = (ame(up) - ame(dn)) / (2.0 * h)
    se = float(np.sqrt(grad @ np.asarray(res.cov_params(), dtype=float) @ grad))
    return ame(beta), se


def marginal_effect_rows(hyp: str, spec: str, ycol: str, xcols: Sequence[str],
                         res, X: np.ndarray, n: int,
                         controls: Sequence[str] = ()) -> list[dict]:
    """The AME of every focal regressor and control of one fitted logit-link
    GLM: statsmodels get_margeff(at="overall", method="dydx") on the GLM
    results (county-clustered covariance), except the quadratic poverty form,
    whose single poverty row is the total derivative (quadratic_total_ame).
    Columns: AME_COLUMNS. ci95_low/ci95_high: get_margeff's conf_int(CI_ALPHA),
    and for the quadratic total effect AME -/+ z(1 - CI_ALPHA/2) * SE (normal,
    as its p).

    *hyp* and *spec* label the rows, *ycol* is the outcome, *xcols* and
    *controls* the regressors in design order, *res* the fitted GLM, *X* its
    design and *n* the sample size. Returns the rows as dicts."""
    from scipy import stats
    rows = []
    terms = [*xcols, *controls]
    m = res.get_margeff(at="overall", method="dydx")
    m_ci = np.asarray(m.conf_int(alpha=CI_ALPHA), dtype=float)
    z_crit = float(stats.norm.ppf(1.0 - CI_ALPHA / 2.0))
    for j, term in enumerate(terms):
        if spec == "quadratic" and term == "poverty_sq":
            continue
        if spec == "quadratic" and term == "poverty":
            a, se = quadratic_total_ame(res, X, 1 + j, 1 + terms.index("poverty_sq"))
            k, scale = ame_scale(ycol, term, total=True)
            p = float(2.0 * stats.norm.sf(abs(a / se))) if se > 0 else np.nan
            lo, hi = a - z_crit * se, a + z_crit * se
        else:
            a, se = float(m.margeff[j]), float(m.margeff_se[j])
            k, scale = ame_scale(ycol, term)
            p = float(m.pvalues[j])
            lo, hi = float(m_ci[j, 0]), float(m_ci[j, 1])
        rows.append({"hypothesis": hyp, "spec": spec, "term": term, "ame": k * a,
                     "se": k * se, "p": p, "ci95_low": k * lo, "ci95_high": k * hi,
                     "n": n, "scale": scale,
                     "registration": REGISTRATION.get(hyp, "")})
    return rows


# #####################################################################
# 8  THE STAGE
# #####################################################################

def policy_counts_2024(base_dir: str, context: str = SCRIPT
                       ) -> tuple[pd.DataFrame, dict]:
    """In-force policies per tract code at the POLICY_YEAR snapshot, Connecticut
    codes renamed: sq2_core.aggregate_outcome_year_ct_harmonised, the call
    11b_SQ3_coverage_gaps makes - since D4.9 with include_crs, so H7's CRS
    class counts come from the same rows and the same in-force predicate.
    Returns (fips11, n_policies and the CRS_COUNTS columns, the CT report).

    *base_dir* is the root the inputs are read under, *context* names the
    caller in the CT rename's messages."""
    import duckdb

    import sq2_core
    con = duckdb.connect()
    try:
        counts, report = sq2_core.aggregate_outcome_year_ct_harmonised(
            con, os.path.join(base_dir, IN_NFIP), POLICY_YEAR, False,
            os.path.join(base_dir, IN_CROSSWALK), os.path.join(base_dir, IN_CT_REL),
            context=context, include_crs=True)
    finally:
        con.close()
    counts = counts[["fips11", "n_policies", *CRS_COUNTS]].copy()
    counts["fips11"] = counts["fips11"].astype(str)
    return counts, report


def rescue_successor_set(counts: pd.DataFrame, base_dir: str) -> set[str]:
    """The 2020 tracts that succeed a retired 2010 code carrying 2024 policies,
    by 11b_SQ3_coverage_gaps's own rescue_successors and relationship reader:
    the set 11b excludes (CL-4.9 ruling S1). flag_rescue_successors applies it."""
    m11b = core_io.load_sibling("11b_SQ3_coverage_gaps.py", "_coverage_gaps_for_sq3")
    rel = m11b._read_relationship(os.path.join(base_dir, IN_CROSSWALK),
                                  os.path.join(base_dir, IN_CT_REL))
    return m11b.rescue_successors(rel, set(counts.loc[counts["n_policies"] > 0, "fips11"]))


def stage_inputs(base_dir: str, run_root: str | None = None
                 ) -> list[core_io.StageInput]:
    """PASS-1: in a pass only the two change-model files, under *run_root*
    (R4: the level inputs belong to the primary run's H4/H6/H7 and MIS)."""
    if not core_io.run_context().is_primary:
        r = lambda p: os.path.join(run_root or base_dir, p)  # noqa: E731
        return [core_io.StageInput(r(IN_DYN_UNIT), DYN_PRODUCER),
                core_io.StageInput(r(unit_panel_relpath()), "07b_tract_units.py")]
    j = lambda p: os.path.join(base_dir, p)  # noqa: E731
    return [
        core_io.StageInput(j(IN_NFIP), "03_nfip_filters_applied.py"),
        core_io.StageInput(j(IN_ACS), "06_acs_filters_applied.py"),
        core_io.StageInput(j(IN_RACE), "04b_acs_race_load.py"),
        core_io.StageInput(j(IN_DYN), DYN_PRODUCER),
        core_io.StageInput(j(IN_DYN_UNIT), DYN_PRODUCER),
        core_io.StageInput(j(unit_panel_relpath()), "07b_tract_units.py"),
        core_io.StageInput(j(IN_FIAR24), "09_SQ1_national.py"),
        core_io.StageInput(j(IN_NRI), "08_NRI.py"),
        core_io.StageInput(j(IN_CROSSWALK),
                           "(downloaded from the Census tract relationship files)"),
        core_io.StageInput(j(IN_CT_REL),
                           "(downloaded from the Census 2022 Connecticut relationship files)"),
    ]


def main(allow_dirty: bool = False, force: bool = False,
         base_dir: str = BASE_DIR, run_root: str = RUN_ROOT) -> None:
    """Entry point: SQ3 equity models.

    Checks a clean working tree (unless *allow_dirty*) and the declared inputs
    (stale ones refused unless *force*); *base_dir* is the repository root and
    *run_root* the root outputs are written under (base_dir on the primary
    pass). On the primary pass it fits MODELS, the level models included, and
    writes the coefficient, diagnostics, H6-poverty, verdict, AME, MIS and sample tables
    under output/tables/sq3/primary/ and the H4, H5, H6 and MIS figures under
    output/figures/sq3/. A pass fits PASS_MODELS only: no level models, so no
    H6-poverty or MIS table, verdicts for its H5 and EXIT rows and only the H5
    figure. Then writes the manifest.
    Returns nothing."""
    core_io.utf8_console()
    FIGURES_WRITTEN.clear()
    started = time.time()
    label = SCRIPT
    # F-23: outputs under run_root (== base_dir on the primary pass).
    tables_dir = os.path.join(run_root, OUT_TABLES)
    figures_dir = os.path.join(run_root, OUT_FIGURES)

    git = core_io.require_clean_working_tree(base_dir, allow_dirty, label)
    inputs = stage_inputs(base_dir, run_root)
    declared = core_io.validate_inputs(inputs, base_dir)
    stale = core_io.assert_inputs_not_stale(inputs, base_dir, force, label)
    # PASS-1 (R4): levels on the primary run only; a pass runs the same loop
    # over PASS_MODELS.
    level = core_io.run_context().is_primary
    models = MODELS if level else PASS_MODELS

    print(f"[{label}] {ANALYSIS_NAME}")
    print(f"  commit {git.get('commit')}  {git.get('reproducibility_status')}")

    tu_t = load_unit_table(run_root)          # C20: the change models' frame
    t = None
    level_rows: list[dict] = []
    if level:
        acs = pd.read_parquet(os.path.join(base_dir, IN_ACS))
        race = pd.read_parquet(os.path.join(base_dir, IN_RACE))
        dyn = pd.read_parquet(os.path.join(base_dir, IN_DYN))
        fiar24 = pd.read_parquet(os.path.join(base_dir, IN_FIAR24))
        fiar24["fips11"] = fiar24["fips11"].astype(str)

        counts24, ct_report_counts = policy_counts_2024(base_dir)
        t = add_outcomes(build_tract_table(acs, race, dyn, fiar24["fips11"], counts24))
        nri = pd.read_parquet(os.path.join(base_dir, IN_NRI), columns=["fips11", "FLOOD_EALT"])
        t, ct_report = add_controls(t, acs, nri, os.path.join(base_dir, IN_CROSSWALK),
                                    os.path.join(base_dir, IN_CT_REL))
        t = add_poverty_forms(t)
        t = flag_rescue_successors(t, rescue_successor_set(counts24, base_dir))
        n_no_nri_eal = int(((t["in_analysis"] == 1) & t["FLOOD_EALT"].isna()).sum())
        owner_units = select_sample(t, "owner_units")
        h4a_universe = select_sample(t, "owner_units_excl")
        n_owner_dropped = int(len(t) - len(owner_units))
        n_rescue_excluded = int(owner_units["rescue_successor"].sum())
        level_rows = [
            {"set": "acs_analysis_2024 tracts", "n": len(t)},
            {"set": f"with a {GL.label('poverty', False)}",
             "n": int(t["poverty"].notna().sum())},
            {"set": SAMPLE_NAME["owner_units"], "n": len(owner_units)},
            {"set": "of those, rescue successors (excluded)", "n": n_rescue_excluded},
            {"set": f"{SAMPLE_NAME['owner_units_excl']} (H4a, H6a)",
             "n": len(h4a_universe)},
            {"set": f"of those, with {GL.label('presence_any')} in {POLICY_YEAR}",
             "n": int(h4a_universe["has_policy"].sum())},
            {"set": "fiar_tract_2024 tracts", "n": int(fiar24["fips11"].nunique())},
            {"set": "in the 2024 analysis set", "n": int(t["in_analysis"].sum())},
            {"set": f"{SAMPLE_NAME['observed']} (H4b-d, H6b-d)",
             "n": int(t["in_fiar_sample"].sum())},
        ]

    unit_rows = [
        {"set": f"{SAMPLE_NAME['cer']} (H5a; "
                f"{int(tu_t.loc[tu_t['in_cer_sample'], 'is_merged'].sum()):,} merged)",
         "n": int(tu_t["in_cer_sample"].sum())},
        {"set": f"{SAMPLE_NAME['cdidii']} (H5b-d; "
                f"{int(tu_t.loc[tu_t['in_cdidii_sample'], 'is_merged'].sum()):,} merged)",
         "n": int(tu_t["in_cdidii_sample"].sum())},
    ]
    # D4.9: the H7 and EXIT samples, appended so every earlier row keeps its place
    new_rows: list[dict] = []
    if level:
        new_rows += [{"set": f"{SAMPLE_NAME[s]} ({h})", "n": len(select_sample(t, s))}
                     for s, h in (("observed_crs", "H7b"),
                                  ("observed_crs5", "H7b-5"))]
    for s, h in (("exit", "EXIT, EXIT-nosize"), ("exit2", "EXIT-2")):
        u = select_sample(tu_t, s)
        new_rows.append({"set": f"{SAMPLE_NAME[s]} ({h}; {int(u['is_merged'].sum()):,} "
                                f"merged; {int(u['presence_exit'].sum()):,} exits)",
                         "n": len(u)})

    sample = pd.DataFrame(level_rows + unit_rows + new_rows)
    if level:
        print(f"  tracts without owner-occupied units (outside H4a/H6a): {n_owner_dropped}")
        print(f"  H4a tracts with no policy that succeed a retired 2010 code "
              f"carrying policies (excluded): {n_rescue_excluded}")
    else:
        print(f"  {PASS_SKIPPED_NOTE}")
    for _, r in sample.iterrows():
        print(f"  {r['set']:<28} {r['n']:>7}")
    if level:
        print(f"  analysis tracts without an NRI row (drop from every fit): "
              f"{n_no_nri_eal}")

    written: list[str] = []
    coef_rows: list[dict] = []
    ame_rows: list[dict] = []
    diag_rows: list[dict] = []
    warnings: list[str] = []
    fits: dict = {}
    best_by_aic: dict = {}

    for hyp, lab, ycol, xcols, family, samp, ctl in models:
        controls = model_controls(hyp, ctl)
        reg = REGISTRATION.get(hyp, "")
        fe_col = FE_COL if ctl else None
        frame = select_sample(tu_t if samp in UNIT_SAMPLES else t, samp)
        fitted, why = fit_model(frame, ycol, xcols, family, controls, fe_col)
        if fitted is None:
            warnings.append(f"{hyp} {ycol}: not estimated ({why})")
            print(f"  {hyp}  {lab:<36} SKIPPED: {why}")
            continue
        res, d, g = fitted
        n_merged = (int(frame.loc[d.index, "is_merged"].sum())
                    if "is_merged" in frame.columns else 0)
        fits[hyp] = {"linear": {"res": res, "n_merged": n_merged,
                                "X": design(d, xcols, controls, fe_col)[0]}}
        n, nc = len(d), int(pd.Series(g).nunique())
        rows = coefficient_rows(hyp, lab, ycol, xcols, family, res, n, nc,
                                controls, joint_terms=JOINT_TERMS.get(hyp))
        rows = [{**r, "role": role(hyp), "registration": reg} for r in rows]
        coef_rows.extend(rows)
        if hyp in AME_HYPS:
            ame_rows.extend(marginal_effect_rows(hyp, "linear", ycol, xcols, res,
                                                 fits[hyp]["linear"]["X"], n, controls))
        dg, arrays = diagnostics(res, d, ycol, xcols, family, g, controls, fe_col,
                                 vif_each=True)
        if dg["diag_failures"]:
            warnings.append(f"{hyp} {ycol}: diagnostics failed ({dg['diag_failures']})")
            print(f"  WARNING {hyp} {ycol}: diagnostics failed ({dg['diag_failures']})")
        dg = {"hypothesis": hyp, "role": role(hyp), "outcome": ycol,
              "model": FAMILY_LABEL[family], "n": n, "n_counties": nc, **dg}
        if hyp in POVERTY_FORM_HYPS:
            aic = {"linear": float(res.aic)}
            dev = {"linear": deviance(res)}
            for spec in ("log", "quadratic"):
                xs = POVERTY_SPECS[spec][0]
                alt, why_alt = fit_model(frame, ycol, xs, family, controls, fe_col)
                if alt is None:
                    warnings.append(f"{hyp} {spec}: not estimated ({why_alt})")
                    continue
                r_alt, d_alt, g_alt = alt
                fits[hyp][spec] = {"res": r_alt,
                                   "X": design(d_alt, xs, controls, fe_col)[0]}
                coef_rows.extend({**r, "role": role(hyp), "registration": reg}
                                 for r in coefficient_rows(
                    hyp, lab, ycol, xs, family, r_alt, len(d_alt),
                    int(pd.Series(g_alt).nunique()), controls, spec))
                if hyp in AME_HYPS:
                    ame_rows.extend(marginal_effect_rows(
                        hyp, spec, ycol, xs, r_alt, fits[hyp][spec]["X"], len(d_alt),
                        controls))
                aic[spec] = float(r_alt.aic)
                dev[spec] = deviance(r_alt)
            for spec in ("linear", "log", "quadratic"):
                dg[f"aic_{spec}"] = aic.get(spec, np.nan)
                dg[f"deviance_{spec}"] = dev.get(spec, np.nan)
            dg["best_spec_by_aic"] = best_by_aic[hyp] = min(aic, key=aic.get)
        dg["registration"] = reg
        diag_rows.append(dg)
        draw_diagnostics(hyp, lab, arrays,
                         os.path.join(figures_dir, "diagnostics", f"{hyp}_{ycol}.png"),
                         ycol)
        is_joint = len(JOINT_TERMS.get(hyp, xcols)) > 1
        focal = next(r for r in rows
                     if r["term"] == ("JOINT" if is_joint else xcols[0]))
        print(f"  {hyp:<7}  {lab:<36} n={n:>6}  "
              f"{'JOINT p' if is_joint else 'p'}={focal['p_two_sided']:.3g}")

    coef = pd.DataFrame(coef_rows)
    diag = pd.DataFrame(diag_rows)
    core_io.write_table(coef, tables_dir, OUT_COEF, written, base_dir)
    core_io.write_table(diag, tables_dir, OUT_DIAG, written, base_dir)
    h6 = h6_side_by_side(coef) if level else None
    if level:
        core_io.write_table(h6, tables_dir, OUT_H6_POVERTY, written, base_dir)
    # SQ3-DIR: the methods-3.4 verdicts (a pass: its H5 and EXIT rows)
    verdicts = verdict_rows(coef, h6)
    core_io.write_table(verdicts, tables_dir, OUT_VERDICTS, written, base_dir)
    if level or ame_rows:
        # a pass has logit AMEs since D4.9 (EXIT); before, it fitted OLS only
        core_io.write_table(pd.DataFrame(ame_rows, columns=list(AME_COLUMNS)),
                            tables_dir, OUT_AME, written, base_dir)
    if level:
        mis = misclassification(fiar24)
        core_io.write_table(mis, tables_dir, OUT_MIS, written, base_dir)
    # D4.9b: the EXIT samples' units without a control, dropped from the fit (the
    # model n is read from the fitted results); appended after every earlier row
    dropped = []
    for samp, hyp in (("exit", "EXIT"), ("exit2", "EXIT-2")):
        f = fits.get(hyp, {}).get("linear")
        if f is not None:
            n_samp = len(select_sample(tu_t, samp))
            dropped.append({"set": f"of those ({SAMPLE_NAME[samp]}), dropped from {hyp} "
                                   f"for a missing control (model n {int(f['res'].nobs):,})",
                            "n": n_samp - int(f["res"].nobs)})
    sample = pd.concat([sample, pd.DataFrame(dropped)], ignore_index=True)
    core_io.write_table(sample, tables_dir, OUT_SAMPLE, written, base_dir)

    # D4.9: panel e of each figure - H7's two measures, EXIT (author ruling)
    h4_panels = ("H4a", "H4b", "H4c", "H4d", "H7a", "H7b")
    h5_panels = ("H5a", "H5b", "H5c", "H5d", "EXIT")
    if level:
        draw_misclassification(mis, os.path.join(figures_dir, "sq3_misclassification.png"))
        # the form per panel is read from the table this run wrote, not re-fitted
        written_diag = pd.read_csv(os.path.join(tables_dir, OUT_DIAG))
        best = {h: s for h, s in zip(written_diag["hypothesis"],
                                     written_diag["best_spec_by_aic"], strict=True)
                if h in h4_panels and isinstance(s, str)}
        draw_poverty_panels(t, fits, h4_panels,
                            f"Observed NFIP protection in 2024 by "
                            f"{GL.label('poverty', False)}",
                            os.path.join(figures_dir, "sq3_H4_poverty.png"), False,
                            note=h4_curve_note(best), best=best)
    draw_poverty_panels(tu_t, fits, h5_panels,
                        f"Change {GL.period(*run_years())} by "
                        f"{GL.label('poverty', False)}",
                        os.path.join(figures_dir, "sq3_H5_poverty.png"), True,
                        note=(f"{CURVE_NOTE} Observations: "
                              f"{GL.label('tract_unit_plural', False)} (C20). "
                              f"{model_n_note(fits, h5_panels)}"))
    if level:
        draw_share_panels(t, ("H6a", "H6b", "H6c", "H6d"),
                          "Observed NFIP protection in 2024 by the racial and ethnic "
                          "composition of the tract",
                          os.path.join(figures_dir, "sq3_H6_shares.png"))
        print(f"  MIS  tract-median rule vs household brackets  "
              f"{len(mis)} thresholds")

    level_extra = {} if not level else {
        "n_no_nri_eal": n_no_nri_eal,
        "presence_count": {
            "function": "sq2_core.aggregate_outcome_year_ct_harmonised "
                        "(n_policies = COUNT(*), 07 in_force_predicate)",
            "year": POLICY_YEAR,
            "rule": "has_policy = n_policies >= 1, independent of the FIAR set",
            "n_owner_units": int(len(owner_units)),
            "n_dropped_no_owner_units": n_owner_dropped,
            "n_rescue_successors_excluded": n_rescue_excluded,
            "rescue_successor_rule": ("has_policy = 0 and a successor of a retired "
                                      "2010 code carrying 2024 policies "
                                      "(11b_SQ3_coverage_gaps.rescue_successors)"),
            "n_owner_units_excl": int(len(h4a_universe)),
            "n_has_policy_in_owner_units_excl": int(h4a_universe["has_policy"].sum()),
            "n_in_fiar_sample": int(t["in_fiar_sample"].sum()),
            "ct_harmonisation": {k: v for k, v in ct_report_counts.items()
                                 if k != "unmapped_geoids"}},
        "ct_harmonisation_nri": {k: v for k, v in ct_report.items()
                                 if k != "unmapped_geoids"},
        "mis": {"household_fiar": "median_premium / B19001 bracket midpoint "
                                 "(core_stats.B19001_MIDPOINTS; preregistration_sq4.md "
                                 "G1)",
               "inference": "descriptive; the pre-registered confirmatory test "
                            "is not implemented"},
    }
    share_extra = {
        "max_coverage_share": {
            "formula": "cov_sum / (BLDG_MAX_USD * n_policies + CONT_MAX_USD * n_contents)",
            "bldg_max_usd": BLDG_MAX_USD, "cont_max_usd": CONT_MAX_USD,
            "source": "44 CFR 61.6 (Regular Program limits, 1-4 family residential)",
            "tolerance": SHARE_TOL,
            "n_above_1_clipped": {
                **({f"tracts_{s}": n_share_above_one(t, s) for s in ("y0", "y1")}
                   if level else {}),
                **({"observed_sample_y1": n_share_above_one(
                    select_sample(t, "observed"), "y1")} if level else {}),
                **{f"units_{s}": n_share_above_one(tu_t, s) for s in ("y0", "y1")},
            }}}
    pass_extra = {} if level else {
        "pass_scope": PASS_SKIPPED_NOTE,
        "unit_acs_year": UNIT_ACS_YEAR,
        **core_io.primary_reads_extra([i.path for i in inputs]),
    }
    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME, script=SCRIPT, base_dir=base_dir,
        input_paths=[i.path for i in inputs],
        outputs=written, runtime_seconds=time.time() - started,
        git=git, seed=None, warnings=warnings, stale_inputs=stale,
        extra={
            "declared_inputs": declared,
            "models": [{"hypothesis": h, "role": role(h), "outcome": y,
                        "regressors": list(x),
                        "joint_terms": list(JOINT_TERMS.get(h, x)),
                        "controls": list(model_controls(h, c)),
                        "state_fixed_effects": bool(c),
                        "family": FAMILY_LABEL[f], "sample": s,
                        **({"registration": REGISTRATION[h]} if h in REGISTRATION else {})}
                       for h, _, y, x, f, s, c in models],
            **share_extra,
            "control_set": {
                "controls": list(CONTROLS), "fixed_effects": FE_COL,
                "h4a_d": "restores D1 B1 (preregistration_sq4.md A5, A8-A10; "
                         "decisions_sq4.md:825-826, 1135, 1338)",
                "h5a_d_h6a_d": "new in CL-3.13, author decision 2026-09-29, "
                               "not preregistered",
                "h7": "a choice: the preregistration (D-SPEC H9) names no controls; "
                       "B1 + State FE as for H4a-d (author ruling 2026-10-09)",
                "exit": "B1 + State FE + log_n_policies_y0 (book size; EXIT-nosize "
                       "without it), author ruling 2026-10-09",
                "r1": "decisions_sq4.md:209-211 applies to no current model"},
            "h7_crs": {
                "field": "crsClassCode, the CRS class used to rate the policy "
                         "(never community participation)",
                "count": "sq2_core.aggregate_outcome_year_ct_harmonised(include_crs="
                         "True): the rows and in-force predicate of n_policies",
                "share": "class 1-9 policies / policies in force; NULL and class 10 "
                         "= no discount (D-M1)",
                "depth": "policy-weighted mean class among class 1-9 policies, lower = "
                         "deeper, class units (A2)",
                "depth_sensitivity_floor": CRS_DEPTH_MIN_SENS},
            "exit": {
                "outcome": "1 = >= 1 policy in force at the first year end and none at "
                           "the second; on 07b's merged tract units (C20)",
                "universe": ">= 1 policy at the first year end (EXIT-2: >= 2)"},
            **({"n_no_nri_eal": level_extra.pop("n_no_nri_eal")} if level else {}),
            "samples": {k: {"name": v, "hypotheses": [m[0] for m in models if m[5] == k]}
                        for k, v in SAMPLE_NAME.items()},
            **level_extra,
            **pass_extra,
            "vcov": "cluster-robust on five-digit county FIPS",
            "burden_grid": list(BURDEN_GRID),
            "figure_sha256": core_io.figure_hashes(FIGURES_WRITTEN, base_dir),
        })
    rel = core_io.write_manifest(os.path.join(tables_dir, OUT_MANIFEST),
                                 manifest, base_dir)
    print(f"  {'provenance manifest':<40} {rel}")
    print(f"[{label}] done in {time.time() - started:.1f} s")


if __name__ == "__main__":
    _parser = argparse.ArgumentParser(description=ANALYSIS_NAME)
    _parser.add_argument("--allow-dirty", action="store_true",
                         help="run even though the git working tree is dirty. "
                              "Outputs from such a run correspond to no commit "
                              "and must not be cited as reproducible from one.")
    _parser.add_argument("--force", action="store_true",
                         help="run even though a declared input is older than "
                              "something it was derived from. The manifest "
                              "records which.")
    _args = _parser.parse_args()
    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, OUT_LOG))   # F-23
    sys.stdout = _tee
    try:
        main(allow_dirty=_args.allow_dirty, force=_args.force)
    finally:
        sys.stdout = _tee._stream
        _tee.close()
