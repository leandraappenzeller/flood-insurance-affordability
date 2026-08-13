"""
13_FIGURES.PY — Descriptive figures for the analysis dataset
==============================================================
INPUT:  data/processed/nfip_sfh_analysis.parquet  (03_nfip_filters_applied.py)
        data/raw/acs_B19013_{YEAR}.parquet  (ACS median household income)
        data/raw/acs_B19001_{YEAR}.parquet  (ACS household income distribution)
        data/raw/acs_B25003_{YEAR}.parquet  (ACS tenure: owner vs. renter)
        data/raw/acs_B25091_{YEAR}.parquet  (ACS mortgage status of owner-occupied units)
        data/raw/acs_B17001_{YEAR}.parquet  (ACS poverty status)
        data/processed/fiar_unmatched_tracts_B19013.csv  (07, Step D drops)
        data/processed/acs_analysis_{YEAR}.parquet  (poverty universe)
        data/raw/NRI_Table_CensusTracts.csv          (FEMA NRI flood EAL)
        data/raw/geojson-counties-fips.json          (county polygons, keyed by FIPS)
        data/raw/us-states.geojson                    (state outlines)
        output/tables/sq1/response/fiar_response_gradient.csv
                                                     (09c_FIAR_response_link.py dose-response)
        output/tables/sq2/threshold_h3_{summary,hbs}.csv
                                                     (10_SQ2_threshold.py --mode final)
        output/tables/sq2/threshold_h3_robustness.csv (10b_SQ2_robustness.py)
        data/processed/threshold_h3_{panel_*,lr_profile_*}.parquet
                                                     (10_SQ2_threshold.py --mode final;
                                                      INTERMEDIATES, which is why these two
                                                      alone stayed in data/processed)
        The three threshold summary TABLES and the response gradient moved to
        output/tables/ under the D-RULE (2026-08-02) and the code has read them there
        since; this header still named data/processed/ until the 2026-08-03 legitimacy
        audit. Documentation that contradicts the reads is exactly what the audit
        exists to catch, so the paths above are now the paths the code opens.
OUTPUT: output/figures/{group}/*.png  — grouped by thesis chapter; see "WHERE A
        FIGURE IS SAVED" below. PNG ONLY, on the author's decision of 2026-08-03.
        Four figures used to be written twice, .png and .pdf —
        fiar_response_{CER,CDI,DII}_CBO and sq3_fl_az_il_national_distribution.
        Nothing consumed the vector copies, and they were the sole reason the
        figure count and the file count differed.

Figures:
  income_distribution_by_state_B19013 — B19013 median household income
  histogram, per state (50 states + DC), 2023 vs. 2024.
  income_distribution_national — B19001 household income distribution, all
  50 states + DC, 2023 vs. 2024.
  owner_occupied_share_by_state_B25003 — B25003 owner-occupied share of
  housing units (owner_occupied / tenure_total), per state (50 states +
  DC), 2023 vs. 2024.
  free_and_clear_share_by_state_B25091 — B25091 free-and-clear share of
  owner-occupied units (without_mortgage / owner_units_total), per state
  (50 states + DC), 2023 vs. 2024.
  poverty_share_by_state_B17001 — B17001 share of population below the
  poverty level (below_poverty / poverty_total), per state (50 states +
  DC), 2023 vs. 2024.
  nfip_policies_per_tract_distribution — histogram of in-force NFIP
  policies per census tract before the minimum-policies filter, with
  vertical lines at candidate MIN_POLICIES_PER_TRACT thresholds (3, 5, 10);
  one panel per analysis year. Used to evaluate the sensitivity of the
  sample to the threshold choice.
  acs_mismatch_by_state_{YEAR} — two figures (2023, 2024), one each. Number
  of Step D ACS-unmatched tracts per state, stacked by cause (territory /
  CT county reorg / ACS income suppressed / 2010-vs-2020 tract-vintage
  mismatch / other).
  tract_corr_income_vs_fiar_median — scatter plot of median household income
  (B19013, x-axis, in USD thousands) vs. FIAR_median (y-axis, as %), one
  panel per analysis year. OLS trend line with Pearson r and p-value.
  tract_corr_income_vs_fiar_choi — same as above but for FIAR_mean
  (mean premium / median household income). NOTE: the filename slug is
  historical; the figure itself is purely descriptive and carries no
  literature-benchmark framing.
  tract_corr_poverty_vs_flood_risk — SQ4: hexbin of every ACS-valid tract's
  poverty share (x) against the project's flood-risk indicator (y = log1p of
  FLOOD_EALT, coastal + inland, from 08_NRI's tract artefact), with an OLS fit,
  a poverty-decile binned mean and Spearman rho. ONE figure since 2026-08-03:
  it replaces both poverty_vs_nri_flood_risk and the per-hazard EAL-Score
  scatter tract_corr_poverty_vs_flood_risk_by_hazard, whose stems are retired.
  tract_corr_income_vs_fiar_median_by_contents — same x/y axes as
  tract_corr_income_vs_fiar_median but colour-coded by contents coverage:
  building-only tracts (share_with_contents == 0) vs. tracts with ≥1
  contents policy (share_with_contents > 0). FEMA NRI vintage shown in
  subtitle for reference. One panel per analysis year.
  tract_corr_income_vs_fiar_choi_by_contents — same as above for FIAR_mean
  (historical filename slug; descriptive only).
  attrition_waterfall — horizontal waterfall of tract counts from the raw
  in-force universe (74k/73k) down to the final analysis sample (40k), with
  each filter step (≥10-policy threshold, four ACS unmatched causes, crosswalk
  rescue) as a bar segment; twin bars for 2023 vs 2024. Inset shows the
  policy-count collapse in the stable vintage-orphan overlap set.
  unmatched_tracts_by_cause_and_state — two-panel figure (absolute counts +
  composition %) showing the four Step D unmatched-tract causes per state,
  2023 + 2024 combined. vintage_rescued shown in lighter blue. CT highlighted
  to make the reorg story clear; high-vintage states sorted to the top.
  premium_vs_income_growth — two indexed lines (first year = 100) for the
  policy-weighted median premium and median household income (both from
  tract-level parquets, weighted by n_policies), with the widening gap
  shaded in red and a real-terms premium-change annotation (CPI-U deflated).
  Premium metric matches the cross-year comparison in 09_SQ1_national.py so
  the +real-% annotation equals the "Cross-year real-terms premium comparison"
  block output exactly. Communicates the affordability mechanism in one glance.
  sq2I_national_rates_cer_cdi_dii — the national twin of the income-tercile rates
  figure, restricted to CER / CDI / DII (combined): one bar per margin instead of
  three, same percentage-point scale, same zero baseline, whiskers = the 95%
  county-clustered bootstrap CI. The low-vs-high stars are dropped (no terciles to
  contrast); a bar whose CI covers zero is drawn hollow and flagged, which is CER's
  case. Reads the *_agg / *_ci_lo / *_ci_hi columns of dyn_indicators_tract_national.csv.
  sq2I_national_levels_cer_cdi_dii — the three headline indicators as the national
  CUMULATED magnitudes they are built from, 2023 vs 2024: policies in force (CER),
  total insured coverage $ (CDI), total combined deductible $ (DII_combined). One
  panel each, y-axes truncated (every move is under 1.3%) and labelled as such.
  Each panel carries BOTH the total's % change, which the bars encode, and the
  published per-policy indicator, which they do not: the shrinking policy base
  pulls every total down, so total coverage falls while coverage PER POLICY rises.
  Reads the ALL row of dyn_income_levels_national.csv + the *_agg columns of
  dyn_indicators_tract_national.csv. National twin of the tercile figure below.
  dyn_income_levels_by_tercile — 2x3 small-multiples of the six CUMULATED
  income-tercile levels from 08_CER_CDI_DII_Indicators.py Step I3b
  (dyn_income_levels_{scope}.csv): policies in force, total coverage $, total
  building/contents/combined deductible $, and contents take-up share. Grouped
  bars per low/medium/high tercile for the two analysis years, with the Y0->Y1
  % change annotated. Requires 08_ to have been run (SCOPE="NATIONAL").
  dyn_income_levels_matrix — the same six Step I3b levels as a 3 (income group)
  x 6 (metric) matrix of small bar charts, each cell on its OWN absolute scale
  (count, USD hundreds-of-billions, USD billions and a share do not share an
  axis). Each cell shows 2023 vs 2024 as absolute bars with the value labelled;
  no % rates. Rows = low/medium/high, columns = the six metrics.
  nfip_coverage_by_income_tercile — SQ4: one pie per LOW/MEDIUM/HIGH income
  tercile (equal tract counts by ACS B19013 median household income) showing the
  share of tracts with no / 1-10 / >10 in-force single-family NFIP policies.
  One figure per year in YEARS: the latest year keeps this unsuffixed filename,
  earlier years get a _{year} suffix (nfip_coverage_by_income_tercile_2023).
  poverty_share_county_map — SQ4: CONUS county choropleth of the tract-aggregated
  poverty share (100 * sum(below_poverty) / sum(poverty_total) over the county's
  tracts), county polygons from geojson-counties-fips.json, state outlines for
  orientation. (Ported from 16_illustration.py.)
  poverty_share_tract_map — SQ4: tract-level companion to the county map — same
  data, palette, window and scale, but one polygon per census tract (no county
  aggregation). Tract polygons from the Census cb_2020_us_tract_500k shapefile
  (fetched by the SECTION 8 premium maps); skipped if pyshp/geometry unavailable.
  equity_coef_forest / equity_coef_forest_standardised — SQ4: the poverty-slope
  forest, split on 2026-08-03. The chapter figure is the effect per +10 pp
  poverty in each metric's own units; its standardised companion (SD per SD,
  comparable across metrics) is appendix/sq4.
  sq4_h7a_sensitivity — SQ4 CORE: forest of H7a's δ = HBS − median-implied
  burdened share across the confirmatory row and its three sensitivity rows
  (τ* at each end of its cluster CI, and the Step-E mean-based variant), with
  the primary's county-block CI, its plus-one p and its verdict. Reads
  03_h7a_confirmatory_{year}.csv.
  sq4_tercile_gap_waterfall — SQ4 CORE: waterfall of the low-minus-high tercile
  gap in coverage-decline rate into its two exact margins (extensive − cushion
  = net), each with its published bootstrap CI, non-significant margins muted,
  and the preregistered share-gap statistic quoted beside them. Reads
  04_h8a_rate_gaps_post_hoc_{year}.csv + 04_h8a_low_minus_high_gap_{year}.csv.
  sq4_zone_contrast — SQ4 CORE, two panels. Left: CER by canonical income
  tercile and flood zone (H8c E1, pipeline floor), zone encoded by lightness
  and hatch so it never borrows the tercile palette, with each zone's tercile
  composition beneath the bars. Right: the four E2 within-tract gaps —
  CER(outside SFHA) − CER(inside SFHA) compared inside the same tract — at both
  floors and both weightings, with their bootstrap CIs.
  sq4_h7b_misclassification_heatmap — SQ4 CORE: income tercile × {actually
  burdened (HBS), called burdened by the median rule, difference}, cells
  printed, single-hue shading on magnitude, and one bold outline on the
  difference column outside the lowest tercile — the burdened households a
  median-based rule cannot see. Reads H7a's tercile decomposition; the sign
  reversal across terciles is arithmetic, not a finding, and the caption quotes
  12_SQ4_equity's H7A_ARITHMETIC_NOTE saying so.
  THE FOUR sq4_h6_* FIGURES BELOW ARE APPENDIX CONSUMERS SINCE 2026-08-13.
  The premium / income / FIAR decomposition they draw — the preregistered H6,
  briefly relabelled H6c — is no longer a primary SQ4 hypothesis. It moved to
  src/12c_SQ4_appendix_fiar_decomposition.py and now writes only under
  output/tables/sq4/appendix/; these four read there, through the separate
  _sq4_appendix_read() reader, and never fall back to the stale sq4/primary/
  03_h6_* copies (which 12 deletes on every final write). The final primary H6
  block is H6a and H6b, both Section D1, and neither is drawn by these four.
  DEFERRED to the figure task, by decision, because it is figure-suite work and
  not a hypothesis-architecture move: the figure KEYS, the on-image captions
  (which still say "H6" and "base H6 model") and the "nested primary ladder" /
  mechanism framing below are unchanged, and whether all four survive as
  appendix figures is an author decision. No number changes either way.
  sq4_h6_poverty_fiar_deciles — SQ4 PRESENTATION, the simplest slide in the SQ4
  deck and the entry point to the decomposition: tract poverty rate against FIAR, the sample
  split into ten equal-count poverty deciles, each drawn at its median poverty
  rate and its median FIAR, ten points joined by a guide line. Deliberately poor
  in information — no flood risk, no premium/income components, no correlation
  statistic, no model number, no annotation band — because it carries one
  message and the qualifications belong to the figures after it. No interval is
  drawn: none is published for a decile median. Its sample is the appendix
  stage's own build_decomposition_sample() over 12's universe, row-count-checked
  against the published core-specification n so the slide cannot stand on a
  pre-geography-repair universe.
  sq4_h6_poverty_fiar_relationship — SQ4 PRESENTATION, drawn BEFORE the gradient
  figure below: the descriptive, unadjusted tract-level relationship between the
  poverty rate and FIAR, as a binned scatter over the base H6 estimation sample.
  Twenty equal-count poverty bins, each point the within-bin median of BOTH
  variables (median, not mean, because tract FIAR is right-skewed), a light
  within-bin interquartile band for dispersion and a thin connector as a guide
  for the eye. No smoother, no fitted line and no threshold: the binning is the
  only smoothing, and the adjusted estimate is quoted as a labelled forward
  reference rather than drawn over the points. Its sample is the appendix
  stage's own build_decomposition_sample(), and the row count is asserted
  against the core specification's published n so the two slides describe one
  population.
  sq4_h6_premium_income_fiar_gradient — SQ4 PRESENTATION: the H6 poverty gradient
  on median premium, median household income and FIAR, three panels, drawn for
  all three rungs of the nested primary ladder (raw / + flood risk / + coverage)
  because H6 has no headline rung and the attenuation ALONG the ladder is what
  the preregistered A3 expectations are about. One hue light->dark, because the
  rungs are ordered. Points only: no SQ4 artefact publishes a CI for these
  coefficients, so none is drawn. Log points, not percent — exp(b)-1 would be a
  nonlinear transform of a published estimate. beta_FIAR = beta_premium -
  beta_income is re-checked on the values the figure places, and the canonical
  diagnostic's own worst gap is quoted on the image.
  sq4_h6_fiar_gradient_presentation — SQ4 PRESENTATION, the same H6 result as
  the figure above with the decomposition removed: the FIAR outcome ALONE, one
  lollipop per nested specification, labelled as a percent difference per +10 pp
  of tract poverty rather than in log points. 100 x (exp(beta) - 1) is a DISPLAY
  transform of the published coefficient — nothing is refitted, and the
  analytical figure keeps log points because the identity beta_FIAR =
  beta_premium - beta_income is additive there and not under exp(). All three
  preregistered rungs are drawn, selected by the artefact's own spec_label. No
  intervals: none are published, and transforming +/-1.96*se would invent one in
  a unit no artefact carries. Each drawn coefficient is checked against the
  canonical identity diagnostic's beta_fiar, and each printed percentage against
  its own transform, before the figure is saved.
  sq4_h7a_household_vs_tract_classification — SQ4 PRESENTATION: SQ4's one
  confirmatory test on one slide. The household above-reference share (HBS) and
  the tract-classification share as two markers on a zoomed axis, with delta,
  its 95% county-block bootstrap CI and its one-sided p beneath them. The CI is
  DRAWN, not only annotated: HBS = tract share + delta, so the interval is in the
  axis's own units, and drawn it is ~14x the gap it contains. Primary row only;
  the Step-E variant is non-confirmatory and is not put beside it. The reference
  is the national policy-weighted median FIAR, printed from the artefact and
  cross-checked against SQ1's own published row — an empirical relative
  reference, never called an affordability threshold.
  sq4_h8a_adjustment_by_income_tercile — SQ4 PRESENTATION, the companion slide to
  sq4_h8c_sfha_income_cer and built to the same grammar so the two sit side by
  side: grouped bars over the three income terciles, values on the bar ends,
  strong zero rule, tercile-coloured tick labels, two-line footer. Draws the W4
  BASELINE-NORMALISED companion rates, not the preregistered share
  decomposition. SIMPLIFIED for the oral presentation (2026-08-10) to carry ONE
  message, and DIVERGING about zero because the two components move in opposite
  directions: the loss is drawn below the zero rule at -ext_rate, the cushion
  above it exactly as published, so the partial offset is seen rather than
  explained. That display sign flip is the only change to the encoding — no
  estimate and no sample moves. A black net marker sits in the gap between each
  tercile's two bars; it is -(total_coverage_change / baseline_coverage), both
  published columns, and is ASSERTED to equal the sum of the two bars, so it is a
  checked restatement and not a third estimate. The bars are named in plain words
  rather than as "extensive" and "intensive", and one line gives the
  low-minus-high CUSHION gap with its interval. The loss gap and the share gap are in the tables and the console
  line, not on the image. "Coverage per policy", never "surviving policies": the
  arithmetic compares each year's aggregate average coverage per policy and does
  not follow the same policies across years. Every drawn value is checked against
  the upstream factory artefact the tables are rendered from, so a stale
  published table stops the figure. Post hoc and exploratory; no p-value drawn.
  sq4_h8c_sfha_income_cer — SQ4 PRESENTATION: CER inside vs outside the SFHA for
  each canonical income tercile, grouped bars about a zero line (CER > 0 = policies
  lost, CER < 0 = gained), zones direct-labelled rather than legended. Canonical
  national cuts at the pipeline cell floor ONLY; the floor-1 sensitivity is a
  different sample and is never mixed in, and 'unknown' tercile is dropped. The
  within-tract E2 companion (same floor, policy-weighted, with its CI) is quoted
  beneath, because a between-cell zone contrast invites the geography question
  and E2 is the answer to it. Exploratory, per W5; no p-value drawn.
  sq4_h9_crs_participation_depth — SQ4 PRESENTATION, two panels: share of policies
  in a CRS community by income tercile (bars from zero — it is a share), and mean
  CRS class among PARTICIPANTS by income tercile (dots on a zoomed axis, which
  carries no baseline claim, and says it is zoomed). Different denominators, so
  never one axis. Class 1 is the deepest discount and 10 none, so the direction is
  drawn as an arrow; classes are never translated into premium discounts, because
  that mapping is outside this project's data.
  sq3_fl_az_il_national_distribution — two-panel SQ3 comparison of where FL, AZ and IL
  sit in the national flood-insurance burden distribution: policy-weighted ECDFs
  (left) and median national FIAR rank with bootstrap 95% CI + FL−AZ gap inset
  (right).
  sq3_risk_vs_burden_normalisation — two-panel SQ3 scatter of each state's median
  national FIAR rank against its FEMA NRI flood EAL, per-tract (left) vs total
  (right), showing the correlation's dependence on EAL normalisation.
  sq3_coastal_inland_state_fiar — FIGURE SQ3-1, the PRIMARY 2024 state-level FIAR
  comparison. Panel A: all 51 states as individual points on two rows, one
  policy-weighted tract-FIAR median per state (PART 2E of 11_SQ3_coastal_inland.py,
  D-E14), with each group's median as a diamond; deterministic index-based jitter,
  no density estimate, no boxplot. Panel B: the direct coastal-minus-no-coastal
  median difference with its state-bootstrap 95% CI against a zero line. The two
  panels are deliberately different quantities on different axes — a level in %
  and a difference in pp — because the Mann-Whitney rank result and the median
  difference answer different questions (D-E20). No p-value, no stars and no
  literature benchmark line on the image. The primary column is resolved from the
  comparison table's own `fiar_statistic` field rather than hardcoded. Refuses to
  draw on a state comparison that predates the FIAR input on disk.
  sq3_coastal_inland_insurance_response — FIGURE SQ3-2, the 2023->2024
  insurance-response comparison. Three rows, one per outcome of the locked
  confirmatory family (CER, CDI, DII_combined — displayed as CER, CDI and DII);
  left column all 51 states as points with each group's median as a diamond and a
  zero reference line, right column the direct coastal-minus-no-coastal median
  difference with its stored state-bootstrap 95% CI against zero. Outcome-specific
  x-scales on the left because state CER spans ~80 percentage points while CDI
  spans ~8; ONE shared scale on the right, where three differences in percentage
  points are directly comparable. The bootstrap is never re-run and Holm is never
  recomputed here — both are read from the comparison table, and the state-value
  file is stored in sorted order that would not reproduce the published interval.
  No p-values, no stars, no rank-biserial and no group-median intervals on the
  image. Refuses to draw on state indicator values that predate the FIAR input.
  sq3_coastal_inland_premium_growth — FIGURE SQ3-3, state premium growth
  2023->2024. Panel A: all 51 states' own median-premium growth rates as points
  with each group's median as a diamond and a zero reference line; Panel B: the
  direct coastal-minus-no-coastal difference in MEDIAN STATE GROWTH with its
  stored state-bootstrap 95% CI. The plotted quantity is the median ACROSS
  per-state growth rates, not a pooled premium change — the same artefact carries
  pooled medians moving $795->$906 and $798->$900, roughly 2 pp away from the
  state-median growth, and those rows are deliberately never read here. Repeated
  cross-section (D-E28): the warning is on the image, not only in the caption. No
  Mann-Whitney, no rank-biserial, no Holm — D-E37 omits the premium rank test by
  decision, and the block refuses to draw if those columns stop being empty.
  sq3_fl_az_il_fiar_level_comparison — the SQ3 case-state presentation dot plot:
  headline-year EQUAL-TRACT median FIAR for Florida, Arizona and Illinois
  (11_SQ3_statecomparison.py's 02_fiar_levels.csv) with the national equal-tract
  median beneath them as a neutral reference. All four markers are the SAME
  estimand, selected by name from the `weighting` column rather than by row.
  Levels, not ranks — the companion to sq3_fl_az_il_national_distribution, which
  plots the same three states on the national percentile scale. Points only: no
  interval exists for these state medians (the fl_az_il CI table is for RANKS),
  no benchmark line, no p-values. Refuses to draw on a state comparison that
  predates the FIAR input on disk.
  sq3_nri_flood_eal_county_map — CONUS county choropleth of FEMA NRI flood EAL
  (coastal + inland, county = sum of tract EALs) on a logarithmic (blue) colour
  scale; read directly from the NRI table. (Ported from 16_illustration.py.)
  sq3_nri_flood_risk_indicator_state_map — CONUS STATE choropleth of the NRI Flood
  Risk Indicator = coastal + inland expected annual loss (CFLD_EALT +
  IFLD_EALT, state = sum of tract EALs), logarithmic blue scale.
  sq3_nri_flood_risk_indicator_by_hazard_state_map — two side-by-side STATE
  choropleths (coastal / inland), each its own logarithmic blue scale,
  decomposing the NRI Flood Risk Indicator by margin.
  sq3_nri_flood_risk_indicator_{state}_tract_map — per-STATE (Florida, Arizona,
  Illinois) CENSUS-TRACT choropleth of the NRI Flood Risk Indicator = coastal +
  inland expected annual loss, read from 08_NRI's nri_flood_index_tract.parquet,
  logarithmic blue scale; each windowed to its own state's tract polygons with
  the rest of the country as neutral context. County-level until 2026-08-03.
  sq2t_fig1_hansen_lr_profile — SQ2/H3: Hansen (2000)'s concentrated objective
  LR*_n(gamma) over the trimmed threshold grid, one line per coverage-erosion
  indicator (CER/CDI/DII), with the c=7.35 critical line, the LR 95% region and —
  drawn underneath, because it and not the LR band is the primary interval — the
  county-block bootstrap CI. Reads threshold_h3_lr_profile_{outcome}.parquet.
  sq2t_fig2_cer_regime_level_shift — SQ2/H3: the CER two-regime fit. Policy-
  weighted binned CER vs FIAR with both fitted regime lines, tau_hat + its
  county-block CI, and the level jump at tau_hat annotated with its CI; the
  Holm-adjusted slope-change and level-jump p-values are printed on the figure so
  the break's KIND (level shift vs steeper slope) is read off the test, not the
  eye. Reads threshold_h3_panel_CER.parquet + threshold_h3_summary.csv.
  sq2t_fig3_h3_sign_specification_artifact — SQ2/H3: beta2-beta1 under every
  variant of the 10b robustness battery, one panel per outcome, with county-block
  bootstrap 95% CIs and the pre-registered primary starred. Shows that the
  H3-favourable sign is specification-dependent. Reads threshold_h3_robustness.csv.
  sq2t_fig4_margin_consistency_at_cer_break — SQ2/H3: three own-threshold regime
  panels (CER/CDI/DII) with CER's tau_hat repeated as the common reference line,
  over a strip putting all three tau_hat + county-block CIs on one shared FIAR
  axis. Unsupported existence is drawn as a single linear fit with the candidate
  split faint and labelled. Reads threshold_h3_summary.csv + the three panels.
  sq2t_fig5_household_burden_share_distribution — SQ2/H3: Step E's household
  translation of tau_hat. Left = policy-weighted ECDF of tract HBS(tau_hat) by
  neighbourhood income tercile; right = the additive B19001 split of the same
  burdened households by their OWN income bracket, stacked to each tercile's mean
  HBS. Reads threshold_h3_hbs.csv.
  fiar_response_{outcome}_{def} — FIAR x coverage-response dose-response gradient
  (moved from 09_SQ1_national.py Part 2): policy-weighted mean response (CER/CDI/DII)
  per FIAR decile bin vs. the bin's median FIAR, with county-cluster bootstrap CI
  whiskers; one figure (PNG + PDF) per outcome x FIAR definition. Reads
  fiar_response_gradient.csv; skipped if that CSV is absent.

WHERE A FIGURE IS SAVED  (the registry rule, 2026-08-03)
--------------------------------------------------------
Output is grouped by THESIS CHAPTER, not written flat:

    output/figures/methods_data/                    2 figures
                   sq1/                            12
                   sq2/                            14
                   sq3/                            13
                   sq4/                            12
                   appendix/methods_data/           8
                   appendix/sq1/                     6
                   appendix/sq2/                     4
                   appendix/sq3/                     2
                   appendix/sq4/                     1
                   appendix/regression_diagnostics/  9
                                                   -- 83 names, 83 files
    (One name, one file, since the .pdf twins were dropped on 2026-08-03.)

    VERIFIED 2026-08-03, step 2 part 3a, AT THE 80-FIGURE REGISTRY OF THAT DATE:
    a full `python src/13_figures.py` from an
    EMPTY output/figures produced exactly these counts — 80 files, 80 registry
    entries, every figure in its registered folder, 0 loose files in the output
    root, 0 unregistered figures, 0 registered figures unproduced, 0 non-PNG
    files. No figure skipped, and every annotation assert passed. The run is done
    from an empty tree deliberately: with the tree left in place a figure that
    MOVED between chapters leaves its old copy behind, and the counts then look
    correct for a directory that holds two of it.

    Part 2 arithmetic, from part 1's 70: −1 (the two poverty-vs-flood figures
    became one) +1 tercile poverty pies +4 tract income-tercile maps +1 the 2016
    CBO growth comparison +1 the standardised coefficient forest = 76.
    Part 3a: +4 SQ4 core figures (H7a sensitivity, tercile-gap waterfall, zone
    contrast, misclassification heatmap) = 80. The W6 diagnostics figures stay
    deferred to part 3b — their per-observation parquets do not exist until the
    author's final full runs — and their TODO sits at the equity-diagnostics block.

    SINCE THAT RUN the sq2 chapter has grown by three and NOT been re-verified from
    an empty tree: two figures added before 2026-08-08 that never reached this block
    (which is why it read 11 against a registry of 13), plus
    sq2I_fig5b_cer_cdi_dii_by_income_tercile on 2026-08-08. The table above now
    counts the registry, 83, but only the 80 above carry the empty-tree guarantee.

FIGURE_GROUPS, at the top of this file, is THE single place deciding which
folder a figure lands in. MOVING A FIGURE BETWEEN CHAPTERS IS A ONE-LINE EDIT
THERE. No save site knows about folders: every one goes through fig_path(),
which looks the name up and raises KeyError rather than guessing, so a new
figure cannot quietly appear in the output root. Keys are filename STEMS, which
is what lets a png/pdf pair route from one line.

The CODE below is grouped methods_data -> sq1 -> sq2 -> sq3 -> sq4, one banner
each. Appendix figures sit inside the chapter they belong to rather than in a
trailing section, for a measured reason: SQ3's chapter figures reuse helpers
defined in its appendix blocks (_state_flood_choropleth, _log_clip, _counties),
and two blocks draw into two groups at once — the premium maps into
appendix/sq1 AND sq3, the equity battery into sq4 AND
appendix/regression_diagnostics. No code order can match the folder tree, which
is exactly why the registry and not the file layout decides where output goes.

STEP-2 BACKLOG
--------------
Content changes — colours, added states, tract-level rebuilds and the
W6-diagnostics figures — are deliberately NOT made here. They are marked at
their code sites; `grep "# TODO(step 2" src/13_figures.py` returns TWO lines,
of which exactly ONE is a real marker: the part-3b W6 diagnostics block. The
other match is this line itself, which quotes the pattern.

The SQ2 recolour left the backlog on 2026-08-06: the income-group figure now
takes its palette from TERCILE_COLORS, so the question the marker asked no
longer exists and the marker went with it. The SQ4 core figures left it on
2026-08-03 and are built — see FIGURE_GROUPS and their save sites.

This paragraph twice carried a wrong count. It used to say "all eight", never
decremented as the backlog was worked off, and the pattern it quoted then
carried a closing paren the W6 marker does not have, so the command as printed
matched nothing but itself. Both are fixed above; if the number here and the
grep ever disagree again, the grep is right.

RUN
---
    python src/13_figures.py

Importing this module runs nothing: the pipeline is behind main() and a
__main__ guard, and tests/test_figures_import_is_side_effect_free.py holds that
in place. It was NOT true before 2026-08-03 — importing this file used to draw
every figure — which is what core_io.load_sibling's contract had always assumed.
"""


# SECTION MAP (jump to the GROUP banners inside main())
#   SETUP & SHARED HELPERS  — imports, paths, FIGURE_GROUPS, fig_path()
#   GROUP 1/5 — METHODS & DATA
#       ACS socioeconomic descriptives; sample construction & attrition;
#       the unmatched-tract audit (appendix/methods_data)
#   GROUP 2/5 — SQ1: the static affordability burden
#       FIAR affordability correlations; premium-vs-income growth; the H1
#       headline distribution; benchmark comparison; distribution shift &
#       concentration; income-tercile coverage pies. Choi-definition and
#       upper-tail figures are appendix/sq1.
#   GROUP 3/5 — SQ2: dynamic erosion + threshold
#       sq2I_* headline/waterfall/ridgeline/CER map/policy-change tract map/
#              tercile bars & levels/spec curve/concordance
#       sq2t_* Hansen LR profile/CER regime fit/spec-artefact/margin
#              consistency/household burden share
#       The headline forest, the CER spec curve, the spec-artefact battery and
#       the margin-consistency check route to appendix/sq2.
#   GROUP 4/5 — SQ3: geography
#       FL vs AZ vs IL national distribution; risk-vs-burden; NRI flood-risk
#       county + state maps; the NFIP premium choropleths
#   GROUP 5/5 — SQ4: equity
#       HBS decomposition; income-tercile levels; the equity regression
#       battery (appendix/regression_diagnostics); poverty maps;
#       poverty-vs-flood-risk; the FIAR dose-response gradient

    # ==========================================================================
    # GROUP 1/5 — METHODS & DATA
    # ==========================================================================
    # Sample construction and the ACS/NFIP descriptives behind the data chapter.
    # Appendix figures of the same material are marked below and route to
    # appendix/methods_data through FIGURE_GROUPS; only the registry decides that.

# %%
# =============================================================
# SETUP
# =============================================================
import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from config import (YEARS, RAW_DATA_DIR, PROCESSED_DATA_DIR, OUTPUT_FIGURES_DIR,
                    MIN_POLICIES_PER_TRACT, IN_FORCE_MODE)

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import duckdb
from scipy import stats

# --- consolidated imports (hoisted from the figure cells below) ---
import json
import matplotlib.patches as mpatches
from matplotlib.lines import Line2D as _L2D
from matplotlib.gridspec import GridSpec as _GridSpec
from matplotlib.collections import PolyCollection
from matplotlib import colors as mcolors

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR  = os.path.join(BASE_DIR, RAW_DATA_DIR)
FIG_DIR  = os.path.join(BASE_DIR, OUTPUT_FIGURES_DIR)
# FIG_DIR itself is created lazily by fig_path(), together with the group
# subfolder. Creating it at import time would make merely importing this module
# touch output/, which tests/test_figures_import_is_side_effect_free.py forbids.


# =============================================================
# GLOBAL STYLE LAYER  (2026-08-03)
# =============================================================
# THE suite reads as one set of figures or it does not. Before this block, every
# figure carried its own font sizes and its own year colours, chosen one at a
# time: seventeen different title sizes between 9.0 and 15.0, 2023 drawn
# steelblue here and #2166ac there, 2024 darkorange in one figure and #c0392b in
# the next. A reader flipping between two chapters had to work out, each time,
# whether a colour meant anything. These constants are the answer to that; they
# are the only place a shared size or a shared colour is decided.
#
# TYPE SIZES. ONE headline size for every figure in the thesis (the author's
# rule), and a smaller set beneath it for the parts that are not the headline.
# The distinction that matters is between a FIGURE's headline and a PANEL's own
# label: on a single-axes figure the headline is ax.set_title, on a multi-panel
# figure it is fig.suptitle and ax.set_title is a panel label. Both spellings are
# in this file, so both constants exist and the save sites pick by role, not by
# which method they happen to call.
STYLE_TITLE: float = 13.0        # THE figure headline — one size, every figure
STYLE_PANEL: float = 10.0        # a panel's own title inside a multi-panel figure
STYLE_SUBTITLE: float = 9.0      # the grey second line under a headline
STYLE_AXIS_LABEL: float = 10.0
STYLE_TICK: float = 9.0
STYLE_LEGEND: float = 9.0
STYLE_ANNOT: float = 8.0         # in-plot callouts, value labels, cell text

# YEARS. ONE colour per analysis year, used by every figure that shows both: the
# bar pairs, the ECDF overlays, the waterfall's twin bars, the response
# gradients, the tercile level panels. Okabe-Ito blue and orange — a
# colour-vision-deficiency-safe pair (the Okabe-Ito set is built to stay
# distinguishable under protanopia, deuteranopia and tritanopia), and one that
# also separates in greyscale: relative luminance 94 vs 163 out of 255, so the
# two survive a black-and-white print of the thesis, which a red/green pair would
# not. Keyed by YEAR so a figure cannot accidentally map the wrong year to the
# wrong colour by position.
YEAR_COLORS: dict[int, str] = {
    2023: "#0072B2",   # Okabe-Ito blue
    2024: "#E69F00",   # Okabe-Ito orange
}

# INCOME TERCILES. Red -> amber -> green, low to high, on the author's rule. This
# is a deliberate exception to the colour-vision guidance above: red and green
# are the classic confusable pair, and the reason to accept it here is that the
# tercile is ALWAYS also written out in words — in the tick labels, the legend,
# or the coloured title word — so hue is never the only channel carrying the
# grouping. It is a redundant encoding, not the encoding.
TERCILE_COLORS: dict[str, str] = {
    "low":    "#C62828",   # deep red
    "medium": "#EF9A4D",   # amber
    "high":   "#2E7D32",   # deep green
}

# COVERAGE-EROSION MARGINS. One colour per margin so a reader tracks CER across
# figures by colour alone. Lived as a local _SQ2T_COLOUR inside main() until the
# sq2I national-rates figure needed the same three colours: a second copy would
# have been one edit away from CER meaning navy in the threshold figures and
# something else in the indicator ones, which is the whole failure this layer
# exists to prevent. Keyed by the SHORT margin name — DII_building/contents/
# combined all read as "DII" here, because the colour encodes the margin, not
# the variant.
MARGIN_COLORS: dict[str, str] = {
    "CER": "#1f4e79",      # navy   — extensive margin
    "CDI": "#c0392b",      # brick  — intensive, coverage
    "DII": "#2E7D32",      # green  — intensive, deductible
}


def _apply_style() -> None:
    """Set the rcParams defaults every figure below inherits.

    Called from main(), not at import: rcParams is process-global state, and a
    module that rewrites matplotlib's defaults merely by being imported would
    change the appearance of figures drawn by whatever imported it. Everything
    this file draws runs inside main(), so main() is where the defaults belong.

    These are DEFAULTS. A save site that passes its own fontsize still wins, and
    a few deliberately do — see STYLE_ANNOT's users. What the defaults remove is
    the long tail of sizes nobody chose, which was most of them.
    """
    plt.rcParams.update({
        "figure.titlesize":      STYLE_TITLE,
        "axes.titlesize":        STYLE_TITLE,
        "axes.labelsize":        STYLE_AXIS_LABEL,
        "xtick.labelsize":       STYLE_TICK,
        "ytick.labelsize":       STYLE_TICK,
        "legend.fontsize":       STYLE_LEGEND,
        "legend.title_fontsize": STYLE_LEGEND,
    })


def year_color(year: int) -> str:
    """YEAR_COLORS[year], failing loudly on a year nobody has assigned a colour.

    Returning a fallback would let a third analysis year appear in some figures
    as a colour that means nothing and in others as a colour that already means
    2023.
    """
    try:
        return YEAR_COLORS[int(year)]
    except KeyError:
        raise KeyError(
            f"No colour is assigned to analysis year {year}. Add it to "
            f"YEAR_COLORS at the top of 13_figures.py; every figure comparing "
            f"years reads that one mapping."
        ) from None


# =============================================================
# FIGURE -> GROUP REGISTRY
# =============================================================
# THE single place deciding where a figure lives. Moving a figure between
# chapters = editing one line here. Nothing else in this file knows about
# folders: every save site goes through fig_path().
#
# Keys are filename STEMS (no extension). Every figure is a single .png as of
# 2026-08-03, but the keying stays on the stem: it is what makes the registry
# independent of the file format a save site chooses, and it is what let the
# four .pdf twins be dropped without touching a single registry line.
FIGURE_GROUPS_ALLOWED: tuple[str, ...] = (
    "methods_data", "sq1", "sq2", "sq3", "sq4",
    "appendix/methods_data", "appendix/sq1", "appendix/sq2", "appendix/sq3",
    "appendix/sq4", "appendix/regression_diagnostics",
)

FIGURE_GROUPS: dict[str, str] = {
    # ---------------- methods & data (chapter: data and method) -------------
    "attrition_waterfall":                          "methods_data",
    "income_distribution_national":                 "methods_data",

    "acs_mismatch_by_state_2023":                   "appendix/methods_data",
    "acs_mismatch_by_state_2024":                   "appendix/methods_data",
    "free_and_clear_share_by_state_B25091":         "appendix/methods_data",
    "nfip_policies_per_tract_distribution":         "appendix/methods_data",
    "owner_occupied_share_by_state_B25003":         "appendix/methods_data",
    "poverty_share_by_state_B17001":                "appendix/methods_data",
    "tract_corr_owner_occupied_vs_free_and_clear":  "appendix/methods_data",
    "unmatched_tracts_by_cause_and_state":          "appendix/methods_data",

    # ---------------- SQ1 — the static affordability burden (FIAR) ----------
    "fiar_benchmark_comparison":                    "sq1",
    "fiar_distribution_shift_2023_2024":            "sq1",
    "h1_fiar_burden_lorenz":                        "sq1",
    "h1_fiar_distribution_vs_benchmarks":           "sq1",
    "premium_vs_income_growth":                     "sq1",
    # The long-window companion: CBO's 2016 endpoint against this project's 2024.
    "premium_vs_income_growth_2016_2024":           "sq1",
    "tract_corr_income_vs_fiar_median":             "sq1",
    "fiar_response_CER_CBO":                        "sq1",
    "fiar_response_CDI_CBO":                        "sq1",
    "fiar_response_DII_CBO":                        "sq1",
    "nfip_coverage_by_income_tercile_2023":         "sq1",
    "nfip_coverage_by_income_tercile":              "sq1",

    # Choi is the SECONDARY FIAR definition (appendix-only, decision D-Choi),
    # so its two scatterplots sit beside the CBO ones only in the appendix.
    "fiar_upper_tail_concentration":                "appendix/sq1",
    "tract_corr_income_vs_fiar_choi":               "appendix/sq1",
    "tract_corr_income_vs_fiar_choi_by_contents":   "appendix/sq1",
    # The contents-split twin of the SQ1 income-vs-FIAR scatter joins them here
    # (2026-08-03): the chapter carries the plain scatter, and the split by
    # contents coverage is the sensitivity behind it, not a second headline.
    "tract_corr_income_vs_fiar_median_by_contents": "appendix/sq1",
    "nfip_premium_map_us":                          "appendix/sq1",
    "nfip_premium_map_fl":                          "appendix/sq1",

    # ---------------- SQ2 — dynamic erosion indicators + H3 threshold -------
    "sq2I_fig2_extensive_intensive_waterfall":      "sq2",
    "sq2I_fig3_indicator_ridgeline":                "sq2",
    "sq2I_fig4_cer_choropleth_county":              "sq2",
    "sq2I_fig4b_policy_net_change_tract_map":       "sq2",
    "sq2I_fig5_indicators_by_income_tercile":       "sq2",
    "sq2I_fig5b_cer_cdi_dii_by_income_tercile":     "sq2",
    "sq2I_national_rates_cer_cdi_dii":              "sq2",
    "sq2I_national_levels_cer_cdi_dii":             "sq2",
    "sq2I_dyn_income_levels_by_tercile":            "sq2",
    "sq2I_fig7_lowincome_cdi_top10_states_map":     "sq2",
    "sq2I_fig8_bldg_contents_concordance_matrix":   "sq2",
    "sq2t_fig1_hansen_lr_profile":                  "sq2",
    "sq2t_fig2_cer_regime_level_shift":             "sq2",
    "sq2t_fig5_household_burden_share_distribution": "sq2",

    # SQ2 appendix (new group, 2026-08-03). Four figures that belong beside the
    # chapter rather than in it: the headline forest is a table the chapter states
    # in prose, and the other three are disclosure — the 480-cell specification
    # curve, the sign-is-a-specification-artefact battery, and the three-margin
    # consistency check. Each answers "does the chapter's claim survive?", which
    # is an appendix question, not a chapter one.
    "sq2I_fig1_headline_indicators_forest":         "appendix/sq2",
    "sq2I_fig6_spec_curve_CER":                     "appendix/sq2",
    "sq2t_fig3_h3_sign_specification_artifact":     "appendix/sq2",
    "sq2t_fig4_margin_consistency_at_cer_break":    "appendix/sq2",

    # ---------------- SQ3 — geography: state and coastal/inland contrasts ---
    "sq3_fl_az_il_national_distribution":           "sq3",
    "sq3_risk_vs_burden_normalisation":             "sq3",
    # FIGURE SQ3-1 (2026-08-11, D-E39/D-E40/D-E43). The PRIMARY state-level FIAR
    # comparison: one policy-weighted tract-FIAR median per state, state as the
    # inferential unit (D-E14). It REPLACED sq3_coastal_inland_fiar_comparison,
    # which drew the POOLED policy-weighted group medians — a different estimand
    # under D-E19, and one whose interval belongs to that estimand rather than to
    # this comparison. That figure was retired here on 2026-08-11 under D-E41; the
    # pooled quantity itself is untouched and stays in the result tables and text.
    "sq3_coastal_inland_state_fiar":                "sq3",
    # FIGURE SQ3-2 (2026-08-11). The 2023->2024 insurance-response companion:
    # the locked confirmatory family of three (CER, CDI, DII_combined) at state
    # level, one row per outcome, same grammar as SQ3-1. Chapter placement is
    # deliberately NOT decided here — the registry only says which folder it is
    # written to, and "sq3" is where every SQ3 chapter figure is written.
    "sq3_coastal_inland_insurance_response":        "sq3",
    # FIGURE SQ3-3 (2026-08-11). State premium growth 2023->2024, SQ3-1's two-panel
    # grammar. Reads the state rows and the single primary group_difference row of
    # the premium artefact; the pooled premium rows in that same file are a
    # different estimand and are deliberately not drawn.
    "sq3_coastal_inland_premium_growth":            "sq3",
    # Its FL/AZ/IL twin (2026-08-09): the same equal-tract level estimand and the
    # same dot-plot grammar, for the three case states instead of the two coastal
    # groups. Distinct from sq3_fl_az_il_national_distribution, which plots the
    # states' national percentile RANKS, not their FIAR levels.
    "sq3_fl_az_il_fiar_level_comparison":           "sq3",
    "sq3_nri_flood_risk_indicator_by_hazard_state_map": "sq3",
    # Rebuilt at TRACT level 2026-08-03; the *_county_map stems are retired, not
    # recycled, so a stale reference fails loudly instead of resolving to a figure
    # that shows something else.
    "sq3_nri_flood_risk_indicator_florida_tract_map":  "sq3",
    "sq3_nri_flood_risk_indicator_arizona_tract_map":  "sq3",
    "sq3_nri_flood_risk_indicator_illinois_tract_map": "sq3",
    # The >=10-policy premium maps are the SQ3 geography evidence; their
    # all-tracts twins are the appendix/sq1 sensitivity above.
    "nfip_premium_map_us_min10":                    "sq3",
    "nfip_premium_map_fl_min10":                    "sq3",
    "nfip_premium_map_us_min10_case_states":        "sq3",

    # Tract income terciles, one national map and one per case state, all four cut
    # with the SAME canonical national dollar bands (2026-08-03).
    "income_tercile_map_national":                  "sq3",
    "income_tercile_map_fl":                        "sq3",
    "income_tercile_map_az":                        "sq3",
    "income_tercile_map_il":                        "sq3",

    "sq3_nri_flood_eal_county_map":                 "appendix/sq3",
    "sq3_nri_flood_risk_indicator_state_map":       "appendix/sq3",

    # ---------------- SQ4 — equity ------------------------------------------
    "hbs_equity_decomposition":                     "sq4",
    "dyn_indicators_by_income_group":               "sq4",
    "dyn_income_levels_matrix":                     "sq4",
    "equity_coef_forest":                           "sq4",
    "poverty_share_county_map":                     "sq4",
    "poverty_share_tract_map":                      "sq4",
    "poverty_share_by_income_tercile":              "sq4",

    # SQ4 CORE — the four hypothesis figures, off the W4/W5 result tables.
    "sq4_h7a_sensitivity":                          "sq4",
    "sq4_tercile_gap_waterfall":                    "sq4",
    "sq4_zone_contrast":                            "sq4",
    "sq4_h7b_misclassification_heatmap":            "sq4",

    # SQ4 PRESENTATION (2026-08-09) — the slide figures off the same canonical
    # tables the SQ4 CORE block reads. NEW stems, not replacements: the analysis
    # figures above keep their names and their place, because retiring one is a
    # decision and not a side effect of adding a slide.
    # The two H6 stems are ORDERED: the descriptive relationship establishes the
    # pattern, the gradient figure then decomposes it. They are drawn in that
    # order and listed in that order (2026-08-10).
    "sq4_h6_poverty_fiar_deciles":                  "sq4",
    "sq4_h6_poverty_fiar_relationship":             "sq4",
    "sq4_h6_premium_income_fiar_gradient":          "sq4",
    "sq4_h6_fiar_gradient_presentation":            "sq4",
    "sq4_h7a_household_vs_tract_classification":    "sq4",
    "sq4_h8a_adjustment_by_income_tercile":         "sq4",
    "sq4_h8c_sfha_income_cer":                      "sq4",
    "sq4_h9_crs_participation_depth":               "sq4",
    # ONE poverty-vs-flood figure (2026-08-03). It replaces
    # poverty_vs_nri_flood_risk AND tract_corr_poverty_vs_flood_risk_by_hazard;
    # both stems are retired, not recycled.
    "tract_corr_poverty_vs_flood_risk":             "sq4",

    # ---------------- SQ4 appendix (new group, 2026-08-03) ------------------
    # The standardised half of the coefficient forest. Comparable across metrics
    # and for that reason interpretable in none of their units, which is an
    # appendix property, not a chapter one.
    "equity_coef_forest_standardised":              "appendix/sq4",

    # ---------------- regression diagnostics (appendix) ---------------------
    "equity_additional_total_coverage":             "appendix/regression_diagnostics",
    "equity_additional_building_ded":               "appendix/regression_diagnostics",
    "equity_additional_contents_ded":               "appendix/regression_diagnostics",
    "equity_additional_combined_ded":               "appendix/regression_diagnostics",
    "equity_additional_contents_takeup":            "appendix/regression_diagnostics",
    "equity_combined_ta":                           "appendix/regression_diagnostics",
    "equity_qq_grid":                               "appendix/regression_diagnostics",
    "equity_diagnostic_overview":                   "appendix/regression_diagnostics",
    "equity_scatter_poverty":                       "appendix/regression_diagnostics",
}


# =============================================================
# FIGURE -> SOURCE REGISTRY  (the legitimacy audit, 2026-08-03)
# =============================================================
# WHAT EVERY FIGURE'S NUMBERS COME FROM. One entry per FIGURE_GROUPS stem, giving
# the artefact(s) the figure block actually opens and the columns it reads out of
# them. FIGURE_GROUPS says WHERE a figure lands; this says WHERE ITS NUMBERS CAME
# FROM, and the two together are the whole provenance story for output/figures.
#
# WHY IT EXISTS. Before this registry, provenance lived in a small grey "Source:"
# line drawn at the bottom of some images. That has three failure modes at once:
# it is not machine-checkable, it is absent from most figures, and — being prose
# typed beside the code rather than derived from it — it can name a file the
# figure does not read. The audit that produced this table found exactly that
# class of drift (see the STALE HEADER note in the module docstring, and the
# hard-coded top-10 CDI table reported with it). Provenance lives here now; the
# grey footers are removed from the images.
#
# THE RULE THIS TABLE ENFORCES, via tests/test_figure_sources.py:
#   * every registered figure declares its sources — a figure with no entry is a
#     figure nobody has said where its numbers come from;
#   * every declared artefact exists where the entry says it does.
# It does NOT verify that the listed columns are the ones read: that is a
# statement about the code's meaning, not its text, and a test that pretended to
# check it would only be checking that two lists were edited together.
#
# WHAT COUNTS AS THE SOURCE. A figure whose numbers are computed IN THIS FILE over
# a loaded artefact lists that artefact — the computation is the figure's own, but
# the numbers are the artefact's. A figure reading another figure's intermediate
# would be a finding; there are none. Geometry (Census shapefiles, GeoJSON
# boundaries) is listed too: it decides which polygon a value is painted onto,
# which is as much a part of what the reader sees as the value itself.
#
# PATH TEMPLATES. `{year}` expands over YEARS, `{max_year}` over the headline year
# alone, and the rest over the loop each figure runs. Paths are relative to the
# repo root. Columns are the ones the block reads; "(all)" where a block reads a
# whole small table row-wise.
_SOURCE_TEMPLATE_VALUES: dict[str, tuple[str, ...]] = {
    "year":          tuple(str(y) for y in YEARS),
    "max_year":      (str(max(YEARS)),),
    "outcome":       ("CER", "CDI", "DII"),
    "state_slug":    ("florida", "arizona", "illinois"),
    "equity_metric": ("total_coverage", "building_ded", "contents_ded",
                      "combined_ded", "contents_takeup"),
    "equity_year":   ("2024",),
}

# Shorthands for the artefacts many figures share.
_S_FIAR_TRACT   = "data/processed/fiar_tract_B19013_{year}.parquet"
_S_FIAR_TRACT_H = "data/processed/fiar_tract_B19013_{max_year}.parquet"
_S_SQ1_PCT      = "output/tables/sq1/primary/06_fiar_percentiles_by_year.csv"
_S_NFIP         = "data/processed/nfip_sfh_analysis.parquet"
_S_NRI          = "data/raw/NRI_Table_CensusTracts.csv"
# 08_NRI's tract artefact: the project's DEFINITION of the flood-risk indicator
# (FLOOD_EALT = CFLD_EALT + IFLD_EALT), as opposed to the raw table the figures
# used to recompute it from.
_S_NRI_TRACT    = "data/processed/nri_flood_index_tract.parquet"
_S_COUNTY_GJ    = "data/raw/geojson-counties-fips.json"
_S_STATE_GJ     = "data/raw/us-states.geojson"
_S_TRACT_SHP    = "data/raw/geo/us_tracts/cb_2020_us_tract_500k.shp"
_S_IND_TRACT    = "data/processed/dyn_indicators_tract_national.csv"
_S_UNMATCHED    = "data/processed/fiar_unmatched_tracts_B19013.csv"
_S_EQ_DIAG      = "data/processed/equity_diagnostics_{equity_year}.parquet"

FIGURE_SOURCES: dict[str, tuple[tuple[str, tuple[str, ...]], ...]] = {
    # ---------------- methods & data ----------------------------------------
    "attrition_waterfall": (
        ("output/tables/sq1/primary/01_sample_and_rr2_audit.csv",
         ("year", "n_tracts_in_force_raw", "n_tracts")),
        (_S_UNMATCHED, ("fips11", "year", "category", "n_policies")),
    ),
    # The sixteen B19001 bracket columns; they are named once, in B19001_BINS
    # further down, and the figure reads exactly that key set.
    "income_distribution_national": (
        ("data/raw/acs_B19001_{year}.parquet", ("(B19001_BINS keys)",)),
    ),

    "acs_mismatch_by_state_2023": (
        (_S_UNMATCHED, ("year", "propertyState", "category", "fips11")),),
    "acs_mismatch_by_state_2024": (
        (_S_UNMATCHED, ("year", "propertyState", "category", "fips11")),),
    "unmatched_tracts_by_cause_and_state": (
        (_S_UNMATCHED, ("propertyState", "category", "fips11", "state_fips")),),
    "free_and_clear_share_by_state_B25091": (
        ("data/raw/acs_B25091_{year}.parquet",
         ("state_abbr", "owner_units_total", "without_mortgage")),),
    "owner_occupied_share_by_state_B25003": (
        ("data/raw/acs_B25003_{year}.parquet",
         ("state_abbr", "tenure_total", "owner_occupied")),),
    "poverty_share_by_state_B17001": (
        ("data/raw/acs_B17001_{year}.parquet",
         ("state_abbr", "poverty_total", "below_poverty")),),
    "tract_corr_owner_occupied_vs_free_and_clear": (
        ("data/raw/acs_B25003_{year}.parquet",
         ("fips11", "tenure_total", "owner_occupied")),
        ("data/raw/acs_B25091_{year}.parquet",
         ("fips11", "owner_units_total", "without_mortgage")),
    ),
    "nfip_policies_per_tract_distribution": (
        (_S_NFIP, ("censusTract", "policyEffectiveDate", "policyTerminationDate")),),

    # ---------------- SQ1 ---------------------------------------------------
    "fiar_benchmark_comparison": (
        ("output/tables/sq1/primary/03_benchmark_comparison_{max_year}.csv",
         ("benchmark_id", "estimate", "ci_low", "ci_high", "benchmark_value",
          "difference_percentage_points", "relative_difference_percent",
          "h1_verdict_this_benchmark")),),
    "fiar_distribution_shift_2023_2024": (
        (_S_FIAR_TRACT, ("FIAR_median", "n_policies")),
        (_S_SQ1_PCT, ("year", "P50", "P90", "P95")),
    ),
    "h1_fiar_burden_lorenz": (
        (_S_FIAR_TRACT_H, ("FIAR_median", "n_policies")),
        (_S_SQ1_PCT, ("year", "P50", "P90", "P95")),
    ),
    "h1_fiar_distribution_vs_benchmarks": (
        (_S_FIAR_TRACT_H, ("FIAR_median", "n_policies")),
        (_S_SQ1_PCT, ("year", "P50", "P90", "P95")),
    ),
    "premium_vs_income_growth": (
        (_S_FIAR_TRACT, ("n_policies", "median_premium", "median_hh_income")),
        ("data/reference/cpi_u_reference.csv", ("year", "index_value")),
    ),
    # The 2016 endpoint is not an artefact of this pipeline: it is CBO (2017),
    # held as constants in sq1_core beside the page references that cite them
    # (p. 19 for the premium, p. 21 Table 5 for the income). Listed as a source
    # because that is where the figure's numbers come from.
    "premium_vs_income_growth_2016_2024": (
        ("src/sq1_core.py", ("CBO_PREMIUM_PRIMARY_SF_NONCONDO",
                             "CBO_INCOME_NFIP_WEIGHTED",
                             "CBO_2016_GROWTH_COMPARABILITY")),
        (_S_FIAR_TRACT_H, ("n_policies", "median_premium", "median_hh_income")),
        ("data/reference/cpi_u_reference.csv", ("year", "index_value")),
    ),
    "tract_corr_income_vs_fiar_median": (
        (_S_FIAR_TRACT, ("fips11", "median_hh_income", "FIAR_median")),),
    "tract_corr_income_vs_fiar_median_by_contents": (
        (_S_FIAR_TRACT,
         ("fips11", "median_hh_income", "FIAR_median", "share_with_contents")),),
    "fiar_response_CER_CBO": (
        ("output/tables/sq1/response/fiar_response_gradient.csv",
         ("fiar_definition", "outcome", "scope", "fiar_pw_median",
          "y_pw_mean", "y_pw_ci_lo", "y_pw_ci_hi")),),
    "fiar_response_CDI_CBO": (
        ("output/tables/sq1/response/fiar_response_gradient.csv",
         ("fiar_definition", "outcome", "scope", "fiar_pw_median",
          "y_pw_mean", "y_pw_ci_lo", "y_pw_ci_hi")),),
    "fiar_response_DII_CBO": (
        ("output/tables/sq1/response/fiar_response_gradient.csv",
         ("fiar_definition", "outcome", "scope", "fiar_pw_median",
          "y_pw_mean", "y_pw_ci_lo", "y_pw_ci_hi")),),
    "nfip_coverage_by_income_tercile": (
        ("data/raw/acs_B19013_{max_year}.parquet", ("fips11", "median_hh_income")),
        (_S_NFIP, ("censusTract",)),
    ),
    "nfip_coverage_by_income_tercile_2023": (
        ("data/raw/acs_B19013_2023.parquet", ("fips11", "median_hh_income")),
        (_S_NFIP, ("censusTract",)),
    ),

    # ---------------- appendix/sq1 ------------------------------------------
    "fiar_upper_tail_concentration": (
        ("output/tables/sq1/robustness/r05_upper_tail_concentration.csv",
         ("kind", "ratio", "year", "estimate", "ci_low", "ci_high",
          "p_value_holm")),),
    "tract_corr_income_vs_fiar_choi": (
        (_S_FIAR_TRACT, ("fips11", "median_hh_income", "FIAR_mean")),),
    "tract_corr_income_vs_fiar_choi_by_contents": (
        (_S_FIAR_TRACT,
         ("fips11", "median_hh_income", "FIAR_mean", "share_with_contents")),),
    "nfip_premium_map_us": (
        (_S_NFIP, ("censusTract", "policyCost")),
        ("data/raw/tab20_tract20_tract10_natl.txt",
         ("GEOID_TRACT_10", "GEOID_TRACT_20")),
        (_S_TRACT_SHP, ("GEOID",)),
    ),
    "nfip_premium_map_fl": (
        (_S_NFIP, ("censusTract", "policyCost")),
        ("data/raw/tab20_tract20_tract10_natl.txt",
         ("GEOID_TRACT_10", "GEOID_TRACT_20")),
        ("data/raw/geo/fl_tracts/cb_2020_12_tract_500k.shp", ("GEOID",)),
    ),

    # ---------------- SQ2 — indicators --------------------------------------
    "sq2I_fig1_headline_indicators_forest": (
        (_S_IND_TRACT, ("geo_key", "{indicator}_agg", "{indicator}_ci_lo",
                        "{indicator}_ci_hi")),),
    "sq2I_fig2_extensive_intensive_waterfall": (
        ("data/processed/dyn_distribution_tract_national.csv",
         ("indicator", "extensive_component", "intensive_component",
          "total_coverage_change", "extensive_share", "intensive_share", "N")),),
    "sq2I_fig3_indicator_ridgeline": (
        (_S_IND_TRACT, ("CER", "CDI", "DII_building", "DII_contents",
                        "DII_combined", "CTU")),),
    "sq2I_fig4_cer_choropleth_county": (
        (_S_IND_TRACT, ("geo_key", "P_y0", "P_y1")),
        (_S_COUNTY_GJ, ("id", "geometry")),
        (_S_STATE_GJ, ("name", "geometry")),
    ),
    "sq2I_fig4b_policy_net_change_tract_map": (
        (_S_IND_TRACT, ("geo_key", "P_y0", "P_y1")),
        (_S_TRACT_SHP, ("GEOID",)),
        (_S_STATE_GJ, ("name", "geometry")),
    ),
    "sq2I_fig5_indicators_by_income_tercile": (
        ("data/processed/dyn_income_group_national.csv",
         ("indicator", "group", "income_lo", "income_hi", "pooled_aggregate",
          "agg_ci_lo", "agg_ci_hi", "mwu_p_holm")),),
    # Same artefact, same columns: fig5b is fig5 restricted to three indicators,
    # so it can only ever go stale in lockstep with it.
    "sq2I_fig5b_cer_cdi_dii_by_income_tercile": (
        ("data/processed/dyn_income_group_national.csv",
         ("indicator", "group", "income_lo", "income_hi", "pooled_aggregate",
          "agg_ci_lo", "agg_ci_hi", "mwu_p_holm")),),
    # The national twin of the tercile RATES figure. dyn_income_group_national.csv has
    # no pooled "ALL" row, so the national aggregate + CI comes from the indicator
    # artefact's *_agg / *_ci_* columns instead — the same numbers sq2I_fig1 plots.
    "sq2I_national_rates_cer_cdi_dii": (
        (_S_IND_TRACT, ("geo_key", "CER_agg", "CER_ci_lo", "CER_ci_hi",
                        "CDI_agg", "CDI_ci_lo", "CDI_ci_hi",
                        "DII_combined_agg", "DII_combined_ci_lo",
                        "DII_combined_ci_hi")),),
    # The national twin of the tercile levels figure: same artefact, the ALL row
    # rather than the three group rows, plus the published indicator aggregates so
    # each panel can show the total's change and the per-policy indicator together.
    "sq2I_national_levels_cer_cdi_dii": (
        ("data/processed/dyn_income_levels_national.csv",
         ("group", "n_tracts", "n_policies_y0", "n_policies_y1",
          "total_coverage_y0", "total_coverage_y1",
          "combined_ded_y0", "combined_ded_y1")),
        (_S_IND_TRACT, ("CER_agg", "CDI_agg", "DII_combined_agg")),
    ),
    "sq2I_dyn_income_levels_by_tercile": (
        ("data/processed/dyn_income_levels_national.csv",
         ("group", "n_policies_y0", "n_policies_y1", "total_coverage_y0",
          "total_coverage_y1", "building_ded_y0", "building_ded_y1",
          "contents_ded_y0", "contents_ded_y1", "combined_ded_y0",
          "combined_ded_y1", "share_contents_y0", "share_contents_y1")),),
    "sq2I_fig6_spec_curve_CER": (
        ("data/processed/dyn_robustness_grid_national.csv",
         ("CER", "CER_ci_lo", "CER_ci_hi", "coverage_scope", "min_policies",
          "panel_rule", "vintage", "weighting", "central_stat", "geo_level")),),
    "sq2I_fig7_lowincome_cdi_top10_states_map": (
        ("data/processed/dyn_lowinc_cdi_states_national.csv",
         ("state", "state_fips", "CDI", "P_y0", "n_tracts")),
        (_S_STATE_GJ, ("name", "geometry")),
    ),
    "sq2I_fig8_bldg_contents_concordance_matrix": (
        ("data/processed/dyn_lowinc_cdi_summary_national.csv",
         ("bc_n_tracts", "bc_bldg_{dir}", "bc_cont_{dir}",
          "bc_bldg_{dir}_cont_{dir}")),),

    # ---------------- SQ2 — threshold ---------------------------------------
    "sq2t_fig1_hansen_lr_profile": (
        ("data/processed/threshold_h3_lr_profile_{outcome}.parquet",
         ("gamma", "lr_robust", "tau_hat", "lr_critical_value",
          "accepted_robust", "tau_ci_covers_full_support")),),
    "sq2t_fig2_cer_regime_level_shift": (
        ("output/tables/sq2/threshold_h3_summary.csv", ("(all)",)),
        ("data/processed/threshold_h3_panel_CER.parquet",
         ("fiar", "fitted", "outcome_value", "regime_below",
          "alpha_below", "alpha_above", "beta_below", "beta_above", "tau_hat")),
    ),
    "sq2t_fig3_h3_sign_specification_artifact": (
        ("output/tables/sq2/threshold_h3_robustness.csv",
         ("outcome", "variant", "delta_beta", "delta_beta_se", "estimation_ok",
          "slope_increase_supported")),),
    "sq2t_fig4_margin_consistency_at_cer_break": (
        ("output/tables/sq2/threshold_h3_summary.csv", ("(all)",)),
        ("data/processed/threshold_h3_panel_{outcome}.parquet",
         ("fiar", "weight", "fitted", "outcome_value", "regime_below")),
    ),
    "sq2t_fig5_household_burden_share_distribution": (
        ("output/tables/sq2/threshold_h3_hbs.csv",
         ("tau_hat", "income_tercile", "HBS", "HBS_low", "HBS_mid", "HBS_high",
          "weight", "premium_column")),),

    # ---------------- SQ3 ---------------------------------------------------
    "sq3_fl_az_il_national_distribution": (
        (_S_FIAR_TRACT, ("propertyState", "FIAR_median", "n_policies")),
        (_S_SQ1_PCT, ("year", "P50", "P90")),
        # The per-state median-rank CIs, computed upstream since 2026-08-03
        # (audit finding A7). The gap test table this figure used to read went
        # with the FL-minus-comparison inset.
        ("output/tables/sq3/fl_az_il/fiar_h4_state_rank_levels_ci.csv",
         ("year", "state", "median_rank", "ci_lo", "ci_hi")),
    ),
    "sq3_risk_vs_burden_normalisation": (
        ("output/tables/sq3/fl_az_il/fiar_h4_state_rank_summary.csv",
         ("year", "state_abbr", "median_rank", "FLOOD_EALT",
          "FLOOD_EALT_per_tract")),
        ("output/tables/sq3/fl_az_il/fiar_h4_state_rank_eal_corr.csv",
         ("year", "eal_col", "spearman_rho", "p_value")),
    ),
    # FIGURE SQ3-1. Two result tables and the manifest, and nothing else. The state
    # file supplies the 51 plotted values; the comparison file supplies the primary
    # ROLE row — which is where the name of the primary column is read from, so
    # `role`, `fiar_statistic`, `within_state_weighting` and `inferential_unit` are
    # listed as columns READ even though none of them is plotted: they decide what
    # gets plotted. The difference and its interval are read from that same row and
    # never recomputed here (D-E25's bootstrap belongs to the stage). No tract-level
    # source is listed because none is opened: the figure aggregates nothing.
    "sq3_coastal_inland_state_fiar": (
        ("output/tables/sq3/coastal_inland/sq3_state_fiar.csv",
         ("state_abbr", "group", "year", "n_tracts", "n_policies",
          "state_fiar_pw_median")),
        ("output/tables/sq3/coastal_inland/sq3_fiar_group_comparison.csv",
         ("role", "year", "fiar_statistic", "within_state_weighting",
          "inferential_unit", "n_coastal_states", "n_inland_states",
          "coastal_state_median", "inland_state_median",
          "diff_state_median_coastal_minus_inland", "diff_ci_lo", "diff_ci_hi",
          "mwu_p_raw", "rank_biserial_r")),
        ("output/tables/sq3/coastal_inland/sq3_coastal_inland_manifest.json",
         ("inputs[].path", "inputs[].sha256")),
    ),
    # FIGURE SQ3-2. Two result tables and the manifest. The value file supplies the
    # 153 plotted state observations; the comparison file supplies every published
    # quantity — the group medians, the three differences and their state-bootstrap
    # intervals — and `role` and `outcome` are listed as columns READ because the
    # confirmatory family of three is SELECTED on them rather than taken by
    # position. mwu_p_holm and rank_biserial_r are listed because the block reads
    # them for the console line that feeds the caption, though neither is drawn.
    # No tract-, policy-, ACS- or NRI-level source is listed: the figure opens none
    # of them and aggregates nothing.
    "sq3_coastal_inland_insurance_response": (
        ("output/tables/sq3/coastal_inland/sq3_state_indicator_values.csv",
         ("role", "state_abbr", "group", "outcome", "value")),
        ("output/tables/sq3/coastal_inland/sq3_state_indicator_comparison.csv",
         ("role", "outcome", "n_coastal_states", "n_inland_states",
          "coastal_state_median", "inland_state_median",
          "diff_state_median_coastal_minus_inland", "diff_ci_lo", "diff_ci_hi",
          "mwu_p_holm", "rank_biserial_r")),
        ("output/tables/sq3/coastal_inland/sq3_coastal_inland_manifest.json",
         ("inputs[].path", "inputs[].sha256")),
    ),
    # FIGURE SQ3-3. ONE result table and the manifest. row_kind, metric and
    # metric_role are listed as columns READ because the figure selects on them —
    # the state rows, and the single group_difference row whose metric is g_median
    # and whose role is primary. The mwu_* and rank_biserial_r columns are listed
    # because the block CHECKS they are still empty (D-E37), not because it draws
    # them. The pooled_* columns are deliberately absent from this list: the figure
    # never reads them. No policy-, tract-, ACS- or NRI-level source appears,
    # because the premium analysis already ran and this figure only renders it.
    "sq3_coastal_inland_premium_growth": (
        ("output/tables/sq3/coastal_inland/sq3_premium_development.csv",
         ("row_kind", "state_abbr", "group", "g_median", "metric", "metric_role",
          "n_coastal_states", "n_inland_states", "coastal_state_median",
          "inland_state_median", "diff_state_median_coastal_minus_inland",
          "diff_ci_lo", "diff_ci_hi", "median", "mwu_U", "mwu_p_raw",
          "rank_biserial_r", "group_test_status")),
        ("output/tables/sq3/coastal_inland/sq3_coastal_inland_manifest.json",
         ("inputs[].path", "inputs[].sha256")),
    ),
    # The FL/AZ/IL twin. Same two-stage provenance and the same reason for it:
    # 11_SQ3_statecomparison supplies the three state medians, 09_SQ1's
    # distribution table the national one — its equal_tract row, which is why
    # `weighting` is listed as a column read: the figure SELECTS on it rather than
    # taking a row by position. The manifest is listed because the staleness guard
    # reads it to decide whether the comparison may be drawn at all, which makes it
    # a source of the figure's existence even though none of its numbers are
    # plotted. fiar_h4_state_rank_levels_ci.csv is deliberately NOT a source: its
    # intervals are for percentile RANKS, not for the levels this figure draws.
    "sq3_fl_az_il_fiar_level_comparison": (
        ("output/tables/sq3/fl_az_il/02_fiar_levels.csv",
         ("year", "state_abbr", "fiar_median_equal_tract", "n_tracts")),
        ("output/tables/sq1/primary/02_fiar_distribution_{max_year}.csv",
         ("year", "weighting", "weighting_interpretation", "statistic",
          "estimate", "n_tracts", "n_policies")),
        ("output/tables/sq3/fl_az_il/sq3_statecomparison_manifest.json",
         ("inputs[].path", "inputs[].sha256")),
    ),
    "sq3_nri_flood_risk_indicator_by_hazard_state_map": (
        (_S_NRI, ("STATEFIPS", "CFLD_EALT", "IFLD_EALT")),
        (_S_STATE_GJ, ("id", "geometry")),
    ),
    # The three per-state flood maps read 08_NRI's TRACT artefact since
    # 2026-08-03 — the stage that defines the indicator — instead of recomputing
    # CFLD+IFLD from the raw NRI table.
    "sq3_nri_flood_risk_indicator_florida_tract_map": (
        (_S_NRI_TRACT, ("fips11", "state_fips", "FLOOD_EALT")),
        (_S_TRACT_SHP, ("GEOID",)),
        (_S_COUNTY_GJ, ("id", "geometry")),
        (_S_STATE_GJ, ("name", "geometry")),
    ),
    "sq3_nri_flood_risk_indicator_arizona_tract_map": (
        (_S_NRI_TRACT, ("fips11", "state_fips", "FLOOD_EALT")),
        (_S_TRACT_SHP, ("GEOID",)),
        (_S_COUNTY_GJ, ("id", "geometry")),
        (_S_STATE_GJ, ("name", "geometry")),
    ),
    "sq3_nri_flood_risk_indicator_illinois_tract_map": (
        (_S_NRI_TRACT, ("fips11", "state_fips", "FLOOD_EALT")),
        (_S_TRACT_SHP, ("GEOID",)),
        (_S_COUNTY_GJ, ("id", "geometry")),
        (_S_STATE_GJ, ("name", "geometry")),
    ),
    "nfip_premium_map_us_min10": (
        (_S_NFIP, ("censusTract", "policyCost")),
        ("data/raw/tab20_tract20_tract10_natl.txt",
         ("GEOID_TRACT_10", "GEOID_TRACT_20")),
        (_S_TRACT_SHP, ("GEOID",)),
    ),
    "nfip_premium_map_fl_min10": (
        (_S_NFIP, ("censusTract", "policyCost")),
        ("data/raw/tab20_tract20_tract10_natl.txt",
         ("GEOID_TRACT_10", "GEOID_TRACT_20")),
        ("data/raw/geo/fl_tracts/cb_2020_12_tract_500k.shp", ("GEOID",)),
    ),
    "nfip_premium_map_us_min10_case_states": (
        (_S_NFIP, ("censusTract", "policyCost")),
        ("data/raw/tab20_tract20_tract10_natl.txt",
         ("GEOID_TRACT_10", "GEOID_TRACT_20")),
        (_S_TRACT_SHP, ("GEOID",)),
        ("data/raw/geo/us_states/cb_2020_us_state_500k.shp", ("GEOID",)),
    ),

    # The four tercile maps share one source set: the canonical cuts (carried in
    # dyn_income_group_national's income_lo/income_hi), baseline-year B19013
    # income, tract polygons, and state outlines.
    "income_tercile_map_national": (
        ("data/processed/dyn_income_group_national.csv",
         ("group", "income_lo", "income_hi")),
        ("data/raw/acs_B19013_2023.parquet", ("fips11", "median_hh_income")),
        (_S_TRACT_SHP, ("GEOID",)),
        (_S_STATE_GJ, ("name", "geometry")),
    ),
    "income_tercile_map_fl": (
        ("data/processed/dyn_income_group_national.csv",
         ("group", "income_lo", "income_hi")),
        ("data/raw/acs_B19013_2023.parquet", ("fips11", "median_hh_income")),
        (_S_TRACT_SHP, ("GEOID",)),
        (_S_COUNTY_GJ, ("id", "geometry")),
        (_S_STATE_GJ, ("name", "geometry")),
    ),
    "income_tercile_map_az": (
        ("data/processed/dyn_income_group_national.csv",
         ("group", "income_lo", "income_hi")),
        ("data/raw/acs_B19013_2023.parquet", ("fips11", "median_hh_income")),
        (_S_TRACT_SHP, ("GEOID",)),
        (_S_COUNTY_GJ, ("id", "geometry")),
        (_S_STATE_GJ, ("name", "geometry")),
    ),
    "income_tercile_map_il": (
        ("data/processed/dyn_income_group_national.csv",
         ("group", "income_lo", "income_hi")),
        ("data/raw/acs_B19013_2023.parquet", ("fips11", "median_hh_income")),
        (_S_TRACT_SHP, ("GEOID",)),
        (_S_COUNTY_GJ, ("id", "geometry")),
        (_S_STATE_GJ, ("name", "geometry")),
    ),

    # ---------------- appendix/sq3 ------------------------------------------
    "sq3_nri_flood_eal_county_map": (
        (_S_NRI, ("TRACTFIPS", "CFLD_EALT", "IFLD_EALT")),
        (_S_COUNTY_GJ, ("id", "geometry")),
        (_S_STATE_GJ, ("name", "geometry")),
    ),
    "sq3_nri_flood_risk_indicator_state_map": (
        (_S_NRI, ("STATEFIPS", "CFLD_EALT", "IFLD_EALT")),
        (_S_STATE_GJ, ("id", "geometry")),
    ),

    # ---------------- SQ4 ---------------------------------------------------
    "hbs_equity_decomposition": (
        ("output/tables/sq2/threshold_h3_hbs.csv",
         ("fiar_definition", "HBS_low", "HBS_mid", "HBS_high")),),
    "dyn_indicators_by_income_group": (
        ("data/processed/dyn_income_group_national.csv",
         ("indicator", "group", "income_lo", "pooled_aggregate", "agg_ci_lo",
          "agg_ci_hi", "mwu_p_holm")),),
    "dyn_income_levels_matrix": (
        ("data/processed/dyn_income_levels_national.csv",
         ("group", "n_policies_y0", "n_policies_y1", "total_coverage_y0",
          "total_coverage_y1", "building_ded_y0", "building_ded_y1",
          "contents_ded_y0", "contents_ded_y1", "combined_ded_y0",
          "combined_ded_y1", "share_contents_y0", "share_contents_y1")),),
    "equity_coef_forest": (
        ("output/tables/equity_individual_{equity_year}.csv",
         ("metric", "transform", "n")),
        ("output/tables/equity_combined_{equity_year}.csv",
         ("model", "metric", "poverty_slope_sd", "se", "stars")),
        ("output/tables/equity_diagnostic_tests_{equity_year}.csv",
         ("metric", "poverty_coef", "se_cluster_county")),
    ),
    "poverty_share_county_map": (
        ("data/processed/acs_analysis_{max_year}.parquet",
         ("fips11", "below_poverty", "poverty_total")),
        (_S_COUNTY_GJ, ("id", "geometry")),
        (_S_STATE_GJ, ("name", "geometry")),
    ),
    "poverty_share_tract_map": (
        ("data/processed/acs_analysis_{max_year}.parquet",
         ("fips11", "below_poverty", "poverty_total")),
        (_S_TRACT_SHP, ("GEOID",)),
        (_S_STATE_GJ, ("name", "geometry")),
    ),
    "tract_corr_poverty_vs_flood_risk": (
        ("data/processed/acs_analysis_{max_year}.parquet",
         ("fips11", "below_poverty", "poverty_total")),
        (_S_NRI_TRACT, ("fips11", "FLOOD_EALT")),
    ),
    "poverty_share_by_income_tercile": (
        ("data/processed/acs_analysis_{max_year}.parquet",
         ("fips11", "below_poverty", "poverty_total")),
        ("data/processed/dyn_income_group_national.csv",
         ("group", "income_lo", "income_hi")),
        ("data/raw/acs_B19013_2023.parquet", ("fips11", "median_hh_income")),
    ),

    # ---------------- SQ4 CORE (W4/W5 result tables) ------------------------
    # Every estimate, CI bound and p drawn by these four already exists in the
    # artefact named here. None of them recomputes an inferential quantity.
    "sq4_h7a_sensitivity": (
        ("output/tables/sq4/primary/03_h7a_confirmatory_{equity_year}.csv",
         ("row", "role", "reference_fiar_pct", "premium_basis", "weights", "delta",
          "delta_ci_lo", "delta_ci_hi", "p_one_sided", "p_holm",
          "n_boot_valid", "verdict")),
    ),
    "sq4_tercile_gap_waterfall": (
        ("output/tables/sq4/primary/04_h8a_rate_gaps_post_hoc_{equity_year}.csv",
         ("statistic", "point", "ci_lo", "ci_hi", "selection")),
        ("output/tables/sq4/primary/04_h8a_low_minus_high_gap_{equity_year}.csv",
         ("statistic", "point", "ci_lo", "ci_hi", "selection", "hypothesis")),
    ),
    "sq4_zone_contrast": (
        ("output/tables/sq4/primary/04_h8c_e1_zone_x_tercile_{equity_year}.csv",
         ("zone", "tercile", "tercile_basis", "floor", "CER",
          "P_y0_cer", "P_y1_cer")),
        ("output/tables/sq4/primary/04_h8c_e1_composition_{equity_year}.csv",
         ("zone", "tercile", "tercile_basis", "floor", "share_policies_y0")),
        ("output/tables/sq4/primary/04_h8c_e2_within_tract_{equity_year}.csv",
         ("floor", "row", "role", "mean_gap", "ci_lo", "ci_hi", "caption")),
    ),
    # H7a's TERCILE decomposition, not H7b's cells: H7b is keyed distance-bin ×
    # dispersion-tercile and carries no income-tercile × classification table.
    # See the SOURCE NOTE at the figure.
    "sq4_h7b_misclassification_heatmap": (
        ("output/tables/sq4/primary/03_h7a_tercile_decomposition_{equity_year}.csv",
         ("income_group", "n_tracts", "hbs", "tract_classification_share",
          "delta")),
        ("src/12_SQ4_equity.py", ("H7A_ARITHMETIC_NOTE",)),
    ),

    # ---------------- SQ4 PRESENTATION (2026-08-09) -------------------------
    # The slide figures. Same rule as the SQ4 CORE block above: every
    # estimate on these images already exists in the artefact named here. The
    # only arithmetic performed is a unit change (ratio -> percent) and one
    # difference of two published shares, and that difference carries an
    # annotation assert against the artefact's own delta column.
    # The descriptive slide is the one figure in this block whose numbers are
    # NOT read out of an SQ4 result table: bin medians of the decomposition
    # sample do not exist in any artefact, so the inputs the sample is built
    # from are the sources. It builds that sample by CALLING 12_SQ4_equity's own
    # load_sample() and 12c's build_decomposition_sample(), which is why both
    # stage files are listed too — the poverty and FIAR definitions on the image
    # are theirs, not a copy made here. (The estimation frame moved from 12 to
    # 12c on 2026-08-13 with the FIAR decomposition; it is APPENDIX-only now.) The gradient CSV is a source because the figure
    # quotes the base coefficient as a labelled forward reference and checks its
    # own row count against that model's published n.
    # The simplest slide, and like its binned sibling its numbers are decile
    # medians that exist in no result table — so the inputs the decomposition
    # sample is built from are the sources, and 12_SQ4_equity / 12c are listed
    # because the poverty and FIAR definitions on the image are theirs. The
    # gradient CSV is a source because the figure verifies its own row count
    # against the published base model's n (the geography/vintage check).
    "sq4_h6_poverty_fiar_deciles": (
        (_S_FIAR_TRACT_H, ("fips11", "median_premium", "mean_premium",
                           "FIAR_median", "median_hh_income")),
        ("data/processed/acs_analysis_{equity_year}.parquet",
         ("fips11", "below_poverty", "poverty_total", "owner_occupied",
          "tenure_total", "with_mortgage", "owner_units_total")),
        (_S_NRI_TRACT, ("fips11", "FLOOD_EALT", "POPULATION")),
        ("data/processed/dyn_panel_tract.parquet",
         ("fips11_2020", "n_policies_y1", "cov_sum_y1", "income_group")),
        (_S_NFIP, ("(sq2_core.aggregate_outcome_year risk controls)",)),
        ("src/12_SQ4_equity.py", ("load_sample",)),
        ("src/12c_SQ4_appendix_fiar_decomposition.py",
         ("build_decomposition_sample", "DECOMP_BASE_CONTROLS")),
        ("output/tables/sq4/appendix/a02_fiar_decomposition_gradients_{equity_year}.csv",
         ("spec", "outcome", "n")),
    ),
    "sq4_h6_poverty_fiar_relationship": (
        (_S_FIAR_TRACT_H, ("fips11", "median_premium", "mean_premium",
                           "FIAR_median", "median_hh_income")),
        ("data/processed/acs_analysis_{equity_year}.parquet",
         ("fips11", "below_poverty", "poverty_total", "owner_occupied",
          "tenure_total", "with_mortgage", "owner_units_total")),
        (_S_NRI_TRACT, ("fips11", "FLOOD_EALT", "POPULATION")),
        ("data/processed/dyn_panel_tract.parquet",
         ("fips11_2020", "n_policies_y1", "cov_sum_y1", "income_group")),
        (_S_NFIP, ("(sq2_core.aggregate_outcome_year risk controls)",)),
        ("src/12_SQ4_equity.py", ("load_sample",)),
        ("src/12c_SQ4_appendix_fiar_decomposition.py",
         ("build_decomposition_sample", "DECOMP_BASE_CONTROLS")),
        ("output/tables/sq4/appendix/a02_fiar_decomposition_gradients_{equity_year}.csv",
         ("spec", "outcome", "poverty_coef_per_10pp", "n")),
    ),
    "sq4_h6_premium_income_fiar_gradient": (
        ("output/tables/sq4/appendix/a02_fiar_decomposition_gradients_{equity_year}.csv",
         ("spec", "spec_label", "outcome", "role", "poverty_coef_per_10pp",
          "n", "n_counties")),
        # The identity note is a claim ABOUT a diagnostic, so the diagnostic is a
        # source: its worst gap is quoted on the image, and the identity is
        # re-checked on the values the figure places.
        ("output/tables/sq4/appendix/a03_fiar_decomposition_identity_{equity_year}.csv",
         ("spec", "max_abs_identity_gap")),
    ),
    # The percent-scale FIAR slide reads the SAME two rows the analytical H6
    # figure reads. It publishes no new quantity: 100 * (exp(beta) - 1) is
    # applied to the gradient table's own coefficient at draw time, and the
    # identity diagnostic is a source because the coefficient being transformed
    # is checked against its beta_fiar for the same specification first.
    "sq4_h6_fiar_gradient_presentation": (
        ("output/tables/sq4/appendix/a02_fiar_decomposition_gradients_{equity_year}.csv",
         ("spec", "spec_label", "outcome", "role", "poverty_coef_per_pp",
          "poverty_coef_per_10pp", "n", "n_counties")),
        ("output/tables/sq4/appendix/a03_fiar_decomposition_identity_{equity_year}.csv",
         ("spec", "beta_fiar", "max_abs_identity_gap")),
    ),
    "sq4_h7a_household_vs_tract_classification": (
        ("output/tables/sq4/primary/03_h7a_confirmatory_{equity_year}.csv",
         ("row", "role", "reference_fiar", "reference_fiar_pct",
          "reference_label", "hbs", "tract_classification_share", "delta",
          "delta_ci_lo", "delta_ci_hi", "p_one_sided", "n_boot_valid",
          "n_counties", "n_tracts", "verdict")),
        # Listed because the figure CROSS-CHECKS the reference it prints against
        # SQ1's own published row rather than trusting the copy carried in the
        # SQ4 table — so this file is a source of the number's authority.
        ("output/tables/sq1/primary/02_fiar_distribution_{max_year}.csv",
         ("year", "weighting", "statistic", "estimate")),
    ),
    # H8a's two canonical tables, plus the upstream factory file they are
    # RENDERED from. The factory file is a source because this figure does not
    # merely read the published tables — it checks every value it draws against
    # that file, so a published table that has fallen behind data/processed
    # stops the figure instead of reaching a slide.
    # 04_h8a_low_minus_high_gap is NOT listed: the simplified figure states in
    # words that the preregistered share decomposition was unstable and puts no
    # number from it on the image, so it no longer opens that table. This
    # registry records what a figure READS, not what its subject touches.
    "sq4_h8a_adjustment_by_income_tercile": (
        ("output/tables/sq4/primary/04_h8a_decomposition_by_tercile_{equity_year}.csv",
         ("row_kind", "group", "n_tracts", "ext_rate", "cushion_rate",
          "total_coverage_change", "baseline_coverage")),
        ("output/tables/sq4/primary/04_h8a_rate_gaps_post_hoc_{equity_year}.csv",
         ("statistic", "point", "ci_lo", "ci_hi")),
        ("data/processed/dyn_decomposition_tercile_national.csv",
         ("row_kind", "group", "statistic", "ext_rate", "cushion_rate",
          "total_coverage_change", "baseline_coverage",
          "point", "ci_lo", "ci_hi")),
    ),
    "sq4_h8c_sfha_income_cer": (
        ("output/tables/sq4/primary/04_h8c_e1_zone_x_tercile_{equity_year}.csv",
         ("zone", "tercile", "tercile_basis", "floor", "CER", "n_cells_cer")),
        ("output/tables/sq4/primary/04_h8c_e2_within_tract_{equity_year}.csv",
         ("floor", "row", "mean_gap", "ci_lo", "ci_hi", "n_tracts",
          "n_counties")),
    ),
    "sq4_h9_crs_participation_depth": (
        ("output/tables/sq4/primary/05_h9_crs_terciles_{equity_year}.csv",
         ("income_group", "n_tracts", "policies",
          "participation_share_policy_weighted",
          "depth_mean_class_policy_weighted")),
    ),
    "equity_coef_forest_standardised": (
        ("output/tables/equity_combined_{equity_year}.csv",
         ("model", "metric", "poverty_slope_sd", "se", "stars")),
    ),

    # ---------------- appendix/regression_diagnostics -----------------------
    "equity_additional_total_coverage": (
        (_S_EQ_DIAG, ("metric", "poverty_pct", "partial_resid", "poverty_beta",
                      "fitted", "resid", "std_resid")),),
    "equity_additional_building_ded": (
        (_S_EQ_DIAG, ("metric", "poverty_pct", "partial_resid", "poverty_beta",
                      "fitted", "resid", "std_resid")),),
    "equity_additional_contents_ded": (
        (_S_EQ_DIAG, ("metric", "poverty_pct", "partial_resid", "poverty_beta",
                      "fitted", "resid", "std_resid")),),
    "equity_additional_combined_ded": (
        (_S_EQ_DIAG, ("metric", "poverty_pct", "partial_resid", "poverty_beta",
                      "fitted", "resid", "std_resid")),),
    "equity_additional_contents_takeup": (
        (_S_EQ_DIAG, ("metric", "poverty_pct", "partial_resid", "poverty_beta",
                      "fitted", "resid", "std_resid")),),
    "equity_combined_ta": (
        ("data/processed/equity_combined_diagnostics_{equity_year}.parquet",
         ("fitted", "resid")),),
    "equity_qq_grid": (
        (_S_EQ_DIAG, ("metric", "std_resid")),),
    "equity_diagnostic_overview": (
        ("output/tables/equity_diagnostic_tests_{equity_year}.csv",
         ("metric", "t_hc1", "t_cluster", "moran_I", "moran_z")),
        ("output/tables/equity_vif_{equity_year}.csv", ("predictor", "vif")),
    ),
    "equity_scatter_poverty": (
        (_S_EQ_DIAG, ("metric", "poverty_pct", "y_raw", "y_outcome",
                      "transform")),),
}


def figure_source_paths(stem: str) -> list[str]:
    """Every concrete repo-relative artefact path declared for figure *stem*.

    Expands the `{...}` holes in FIGURE_SOURCES' path templates over
    _SOURCE_TEMPLATE_VALUES, so a per-year or per-outcome figure declares each of
    the files it actually opens rather than one pattern standing in for several.
    Raises KeyError for an unregistered stem, for the same reason fig_path() does:
    a figure whose sources nobody declared is the state this table replaced.
    """
    try:
        entries = FIGURE_SOURCES[stem]
    except KeyError:
        raise KeyError(
            f"{stem!r} has no FIGURE_SOURCES entry, so nothing in this repo "
            f"records where its numbers come from. Add one beside its "
            f"FIGURE_GROUPS line."
        ) from None

    paths: list[str] = []
    for template, _cols in entries:
        expanded = [template]
        for hole, values in _SOURCE_TEMPLATE_VALUES.items():
            token = "{" + hole + "}"
            if any(token in p for p in expanded):
                expanded = [p.replace(token, v) for p in expanded for v in values]
        for p in expanded:
            if p not in paths:
                paths.append(p)
    return paths


def _assert_drawn(figure: str, label: str, drawn: float, artefact: float,
                  tol: float = 1e-9) -> None:
    """Fail rather than draw a headline number the artefact does not carry.

    A figure that prints a value INTO the image is making a claim in a place no
    test reads. Everything else in this file can be checked against its source
    after the fact; a number rendered into a PNG cannot. So the check happens at
    draw time: *drawn* is what is about to be written on the image and *artefact*
    is the value read from the source file, and the figure does not get saved if
    they disagree.

    *tol* is absolute, and callers pass a tolerance matching the number of
    decimals the label shows — a label reading "6.0 bn" must agree with the
    artefact to the tenth of a billion it displays, not to floating-point
    exactness it never claimed.
    """
    if not (np.isfinite(drawn) and np.isfinite(artefact)):
        raise AssertionError(
            f"{figure}: {label} is not finite (drawn={drawn!r}, "
            f"artefact={artefact!r}), so the figure would print a non-number.")
    if abs(float(drawn) - float(artefact)) > tol:
        raise AssertionError(
            f"{figure}: the image would show {label} = {drawn!r}, but its "
            f"artefact says {artefact!r} (tolerance {tol!r}). The figure and its "
            f"source have diverged; fix the source of the drawn value rather "
            f"than the tolerance.")


def fig_path(filename: str) -> str:
    """Absolute path for *filename* under its registered group folder.

    Creates the folder. Raises KeyError — never guesses a location — when the
    figure is not registered, because an unregistered figure silently landing in
    the output root is exactly the flat, ungrouped state this registry replaced.
    """
    stem, _, ext = filename.rpartition(".")
    if not stem:                       # no extension at all
        stem, ext = filename, ""
    try:
        group = FIGURE_GROUPS[stem]
    except KeyError:
        raise KeyError(
            f"{filename!r} is not in FIGURE_GROUPS, so 13_figures does not know "
            f"which chapter folder it belongs in. Add it to the registry at the "
            f"top of this file (allowed groups: {', '.join(FIGURE_GROUPS_ALLOWED)}). "
            f"Registering a figure is the ONLY way to decide where it is saved."
        ) from None
    out_dir = os.path.join(FIG_DIR, *group.split("/"))
    os.makedirs(out_dir, exist_ok=True)
    return os.path.join(out_dir, filename)

# --- the neutral provenance/reference layer. core_io knows about files, hashes,
#     git, the console and the version-controlled reference tables, and nothing
#     about SQ1, so importing it here does not make the figure script depend on
#     an analysis stage. It is where the CPI-U annual averages are read from. ---
import core_io

# --- 07_acs_nfip_match, by file path, for ONE DEFINITION HELPER: the in-force
#     predicate. Two figure cells below count raw NFIP records per tract, and
#     every such query must ask the project's single definition of "in force in
#     year Y" rather than spell the condition out. Both cells restated the
#     superseded annual window until 2026-07-28, so the two figures counted
#     policy TERMS while every table beside them counted policies in force. 07
#     guards its module-level code, so this loads no data, runs no analysis,
#     prints nothing and writes nothing. ---
_MATCH = core_io.load_sibling("07_acs_nfip_match.py", "_acsnfip_match_for_figures")


def _in_force_sql(year: int, alias: str = "") -> str:
    """07's in-force predicate for *year*, checked against config before use.

    The condition itself is defined once, in 07_acs_nfip_match.in_force_predicate,
    and is never written out here. This wrapper only ASSERTS that what came back
    is the condition config.IN_FORCE_MODE declares: under "snapshot" it must name
    the resolved snapshot date and must not carry the annual window's year-open
    bound, and under "window" the reverse.

    The check exists because the failure it catches is SILENT. A figure drawn
    under one counting unit next to a table computed under another looks exactly
    like a figure that agrees with its table.
    """
    predicate = _MATCH.in_force_predicate(year, alias=alias)
    window_bound = f">= '{year}-01-01'"
    if IN_FORCE_MODE == "snapshot":
        required, forbidden = f"DATE '{_MATCH.in_force_snapshot_date(year)}'", window_bound
    else:
        required, forbidden = window_bound, "DATE '"
    if required not in predicate or forbidden in predicate:
        raise RuntimeError(
            f"in-force predicate disagrees with config.IN_FORCE_MODE = "
            f"{IN_FORCE_MODE!r}: expected it to contain {required!r} and not "
            f"{forbidden!r}.\n    predicate: {predicate}\n"
            f"  07_acs_nfip_match.in_force_predicate and config have diverged; this "
            f"run would mix two counting units.")
    return predicate

# --- shared processed-data paths (hoisted so any figure below can use them) ---
_PROC_DIR = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)
_IND_PROC = _PROC_DIR
_NFIP_ANALYSIS_FILE = "nfip_sfh_analysis.parquet"

# --- canonical SQ1 table paths (2026-07-27 refactor) ---------------------------
# SQ1's tables moved out of data/processed/ into output/tables/sq1/ and are split
# into PRIMARY and ROBUSTNESS. Primary figures read only the primary directory;
# robustness/appendix figures read only the robustness directory. A figure must
# never substitute a robustness estimate for the primary result, so the two are
# kept as separate constants rather than one "sq1 tables" path.
_SQ1_PRIMARY_DIR    = os.path.join(BASE_DIR, "output", "tables", "sq1", "primary")
_SQ1_ROBUSTNESS_DIR = os.path.join(BASE_DIR, "output", "tables", "sq1", "robustness")
# Wide per-year percentile interface written by 09_SQ1_national.py; replaces the
# former data/processed/fiar_national_percentiles.csv.
_SQ1_PCT_CSV   = os.path.join(_SQ1_PRIMARY_DIR, "06_fiar_percentiles_by_year.csv")
_SQ1_BENCH_CSV = os.path.join(_SQ1_PRIMARY_DIR, f"03_benchmark_comparison_{max(YEARS)}.csv")


def _require_sq1_primary(path: str) -> str:
    """Fail loudly when a primary SQ1 table is missing, rather than silently
    falling back to a stale data/processed/ copy that no longer exists."""
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Missing canonical SQ1 primary table {path}. Run "
            "`python src/09_SQ1_national.py` before the figure script.")
    return path


# --- the SQ3 currency guards --------------------------------------------------
# Neither SQ3 comparison computes anything of its own from raw policies: both
# re-slice the SHARED FIAR tract file that 09_SQ1_national.py writes.
# 11_SQ3_coastal_inland.py PART 2B does it by coastal/inland state group,
# 11_SQ3_statecomparison.py does it by state. Their outputs are therefore exactly
# as current as that parquet, and no more. Re-run 09 without re-running 11 and
# the CSV stays on disk describing a sample that no longer exists — the file
# parses, the columns are right, the medians are plausible, and nothing at read
# time says otherwise. That is the failure core_io.assert_inputs_not_stale exists
# to refuse everywhere else in this pipeline, and a figure is the worst possible
# place to meet it: a PNG on a slide carries no manifest, and the number a reader
# quotes off it is quoted for good.
#
# ONE implementation, two callers. The pooled coastal/inland guard came first
# (2026-08-09) and went with its figure when D-E41 retired it (2026-08-11); the
# state-comparison and state-FIAR figures need the identical decision procedure
# against a different manifest and a different section. The only thing that
# differs is the wording that names the section, the columns and the re-run
# command, so that wording is passed in and the procedure is not copied. A second
# copy would be a second place for the digest-first rule to be weakened by
# accident, and that rule is the one property every caller depends on.
def _sq3_manifest_currency_reason(csv_path: str, manifest_path: str,
                                  fiar_path: str, *, subject: str,
                                  computed_by: str, carries: str, rerun: str,
                                  refresh_input: str) -> str | None:
    """Why an SQ3 re-slice of the FIAR tract file must not be drawn, or None.

    ONE check decides. Which one depends on what the manifest can establish:

      * DIGEST, authoritative and FINAL. The SQ3 manifest records the sha256 of
        the FIAR tract file the stage actually read. Comparing it against the
        file on disk answers the only question that matters — were these numbers
        computed from the input that is here NOW? — and answers it exactly. When
        it MATCHES, the question is settled and nothing may overrule it. The clock
        in particular may not: a parquet rewritten with byte-identical contents,
        or merely touched, moves its mtime without changing a single number the
        stage read, so a second opinion from mtime could only turn a correct pass
        into a false stale.
      * MTIME, fallback ONLY where there is no manifest. The rule the rest of the
        pipeline runs on: an artefact older than something it derives from has
        been superseded. It is a proxy — it compares when two files were
        written, never what is in them — so it stands in exactly where the
        digest is unavailable, and nowhere else.
      * NEITHER, when the manifest is present but records no digest for this
        input. That fails closed. A provenance record that cannot name the FIAR
        file behind the comparison has not established currency, and reaching for
        mtime there would dress a gap in the record up as an answer.

    All three clear THEMSELVES the moment the producing stage is re-run, because
    that run rewrites the CSV and the manifest together. Nothing in this file
    needs editing when it happens — which is the point. A guard that has to be
    switched off by hand is a guard that gets switched off and left off.

    *subject* names the artefact in prose ("the coastal/inland comparison"),
    *computed_by* names the code that read the parquet, *carries* names the
    columns staleness would corrupt, *rerun* is the command that fixes it and
    *refresh_input* the longer command pair for a missing parquet. They are
    message text only: no branch of the decision depends on them.

    Returns a sentence naming the problem and the command that fixes it, or None.
    """
    def _rel(p: str) -> str:
        return core_io.project_relative(p, BASE_DIR)

    want = os.path.basename(fiar_path)

    if not os.path.exists(csv_path):
        return f"{_rel(csv_path)} not found. {rerun}"

    if not os.path.exists(fiar_path):
        # Refusing here is the safe direction. The figure never opens this
        # parquet; it is the yardstick the comparison is measured against, and
        # without it "current" is not a claim anything in this checkout can
        # support.
        return (f"{_rel(fiar_path)} is absent, so whether {subject} matches the "
                f"current FIAR input cannot be established. {refresh_input}")

    if os.path.exists(manifest_path):
        try:
            with open(manifest_path, encoding="utf-8") as fh:
                manifest = json.load(fh)
        except (OSError, ValueError) as exc:
            return (f"{_rel(manifest_path)} could not be read "
                    f"({type(exc).__name__}), so the input {computed_by} ran on "
                    f"cannot be identified. {rerun}")

        recorded: str | None = None
        for entry in manifest.get("inputs", []):
            if str(entry.get("path", "")).replace("\\", "/").endswith(want):
                recorded = str(entry.get("sha256", "")).strip() or None
                break

        if recorded is None:
            # FAIL CLOSED. mtime is not "the best this checkout can do" here:
            # it is a DIFFERENT and weaker question, worth asking only because
            # the better one is unavailable. It IS available — the manifest is
            # right there — and it came back blank, which is itself the
            # finding. A provenance record missing the one input that decides
            # currency has not established currency.
            return (f"{_rel(manifest_path)} is present but records no sha256 "
                    f"for {want}, so which FIAR input produced {subject} cannot "
                    f"be established and its currency cannot be checked. {rerun}")

        current = core_io.sha256_file(fiar_path)
        if current != recorded:
            return (
                f"{subject} is STALE. {_rel(manifest_path)} records that "
                f"{computed_by} read {want} at sha256 {recorded[:12]}..., but "
                f"the file on disk now hashes to {current[:12]}...: "
                f"09_SQ1_national.py has rewritten the FIAR input since, so "
                f"{carries} a sample that no longer exists. {rerun}")

        # Digest matched: the comparison WAS computed from the file on disk.
        # Returning here rather than falling through is the whole point — the
        # mtime rule below would re-open a question this has already answered,
        # and would answer it wrongly for a parquet rewritten byte-identically
        # or simply touched.
        return None

    # No manifest at all: mtime is the only signal left.
    if os.path.getmtime(csv_path) < os.path.getmtime(fiar_path):
        return (f"{subject} is STALE: {_rel(csv_path)} is older than "
                f"{_rel(fiar_path)}, which {computed_by} derives it from. "
                f"That is the same rule core_io.assert_inputs_not_stale applies "
                f"to every other stage in this pipeline. {rerun}")

    return None


def _sq3_state_fiar_stale_reason(csv_path: str, manifest_path: str,
                                 fiar_path: str) -> str | None:
    """Why the STATE-level FIAR comparison must not be drawn, or None when current.

    The third caller of the one decision procedure, and a separate wrapper for the
    same reason the second one exists: the wording names the section, the columns
    and the re-run command, and PART 2E's are not PART 2B's. The two sections read
    the same FIAR parquet and are written by the same stage, so they go stale
    together — but a message that told a reader to look at pw_p50_coastal when the
    figure draws state_fiar_pw_median would send them to the wrong table.
    """
    return _sq3_manifest_currency_reason(
        csv_path, manifest_path, fiar_path,
        subject="the state-level FIAR comparison",
        computed_by="PART 2E",
        carries="the per-state FIAR summaries describe",
        rerun="Re-run `python src/11_SQ3_coastal_inland.py`.",
        refresh_input=("Run `python src/09_SQ1_national.py`, then re-run "
                       "`python src/11_SQ3_coastal_inland.py`."),
    )


def _sq3_state_indicator_stale_reason(csv_path: str, manifest_path: str,
                                      fiar_path: str) -> str | None:
    """Why the state CER/CDI/DII values must not be drawn, or None when current.

    The same decision procedure again, worded for PART 2H. The FIAR parquet is the
    yardstick here as everywhere else in this family — not because these indicators
    are computed from it, but because one stage writes all of these artefacts in
    one run, so the digest that identifies that run identifies these too.
    """
    return _sq3_manifest_currency_reason(
        csv_path, manifest_path, fiar_path,
        subject="the state-level CER/CDI/DII comparison",
        computed_by="PART 2H",
        carries="the per-state indicator values describe",
        rerun="Re-run `python src/11_SQ3_coastal_inland.py`.",
        refresh_input=("Run `python src/09_SQ1_national.py`, then re-run "
                       "`python src/11_SQ3_coastal_inland.py`."),
    )


def _sq3_premium_stale_reason(csv_path: str, manifest_path: str,
                              fiar_path: str) -> str | None:
    """Why the state premium-growth result must not be drawn, or None if current.

    The same decision procedure, worded for PART 2I. The FIAR parquet is the
    yardstick as it is for every SQ3 figure: the premium block is not computed
    from it, but one stage writes every SQ3 artefact in one run, so the digest
    that identifies that run identifies this table too.
    """
    return _sq3_manifest_currency_reason(
        csv_path, manifest_path, fiar_path,
        subject="the state premium-growth comparison",
        computed_by="PART 2I",
        carries="the per-state premium growth rates describe",
        rerun="Re-run `python src/11_SQ3_coastal_inland.py`.",
        refresh_input=("Run `python src/09_SQ1_national.py`, then re-run "
                       "`python src/11_SQ3_coastal_inland.py`."),
    )


def _sq3_statecomparison_stale_reason(csv_path: str, manifest_path: str,
                                      fiar_path: str) -> str | None:
    """Why the FL/AZ/IL state comparison must not be drawn, or None when current.

    The same decision procedure, against 11_SQ3_statecomparison.py's own
    manifest. That stage writes 02_fiar_levels.csv by grouping the SAME FIAR
    tract parquet by state, so its currency question is identical in kind to the
    coastal/inland one and is answered by identical code.
    """
    return _sq3_manifest_currency_reason(
        csv_path, manifest_path, fiar_path,
        subject="the FL/AZ/IL state comparison",
        computed_by="11_SQ3_statecomparison.py",
        carries="fiar_median_equal_tract describes",
        rerun="Re-run `python src/11_SQ3_statecomparison.py`.",
        refresh_input=("Run `python src/09_SQ1_national.py`, then re-run "
                       "`python src/11_SQ3_statecomparison.py`."),
    )

# --- shared choropleth helpers (hoisted: used by the SQ3 flood-risk map AND the
#     SECTION 8 poverty/flood choropleths). The county geojson is loaded inside
#     each consuming cell so a missing file only skips that map, not the run. ---
_NRI_PATH_ILL = os.path.join(RAW_DIR, "NRI_Table_CensusTracts.csv").replace("\\", "/")
_CONUS_LON, _CONUS_LAT = (-125.0, -66.5), (24.0, 49.5)


_GEO_DIR = os.path.join(RAW_DIR, "geo")
# AK, HI and the territories: outside every CONUS window in this file.
_NONCONTIG_FIPS: tuple[str, ...] = ("02", "15", "60", "66", "69", "72", "78")


def _ensure_census_shp(name: str, subdir: str) -> str:
    """Download + extract a Census GENZ2020 cartographic-boundary shapefile once,
    and return the path to its .shp.

    Hoisted to SETUP on 2026-08-03. Three blocks needed this — the SQ2 tract
    policy-change map, the SQ3 tract flood maps, and the SECTION 8 premium maps —
    and each had grown its own private copy because the blocks run in an order
    that put the definition after the first use. Three copies of a downloader is
    three places for a URL or a cache path to drift; the callers keep their own
    try/except, which is what actually makes an offline run skip cleanly.
    """
    os.makedirs(_GEO_DIR, exist_ok=True)
    shp_path = os.path.join(_GEO_DIR, subdir, name + ".shp")
    if not os.path.exists(shp_path):
        import ssl as _ssl_c, urllib.request as _ur_c, zipfile as _zip_c
        zpath = os.path.join(_GEO_DIR, name + ".zip")
        if not os.path.exists(zpath):
            url = f"https://www2.census.gov/geo/tiger/GENZ2020/shp/{name}.zip"
            with _ur_c.urlopen(url, timeout=180,
                               context=_ssl_c.create_default_context()) as _r:
                open(zpath, "wb").write(_r.read())
        with _zip_c.ZipFile(zpath) as _z:
            _z.extractall(os.path.join(_GEO_DIR, subdir))
    return shp_path


def _tract_rings(shp_path: str, keep_prefix: str | None = None,
                 drop_prefixes: tuple[str, ...] = ()) -> "tuple[list, list[str]]":
    """(polygon rings, matching GEOIDs) from a Census tract shapefile.

    One ring per list entry, with its tract GEOID repeated alongside — the shape
    a PolyCollection wants, since a multi-part tract contributes several polygons
    that must all carry the same value. *keep_prefix* selects one state by FIPS;
    *drop_prefixes* removes states from a national read.
    """
    import shapefile as _pyshp_t
    sf = _pyshp_t.Reader(shp_path)
    gi = [f[0] for f in sf.fields[1:]].index("GEOID")
    polys: list = []
    geoids: list[str] = []
    for shp, rec in zip(sf.iterShapes(), sf.iterRecords()):
        if shp is None or rec is None:
            continue
        g = str(rec[gi]).zfill(11)
        if keep_prefix is not None and not g.startswith(keep_prefix):
            continue
        if drop_prefixes and g[:2] in drop_prefixes:
            continue
        pts = shp.points
        parts = list(shp.parts) + [len(pts)]
        for i in range(len(parts) - 1):
            ring = pts[parts[i]:parts[i + 1]]
            if len(ring) >= 3:
                polys.append(np.asarray(ring, dtype=float))
                geoids.append(g)
    return polys, geoids


def _geojson_rings(geom: dict) -> "list[np.ndarray]":
    """Exterior rings of a GeoJSON Polygon/MultiPolygon as (N, 2) lon/lat arrays
    (interior holes are ignored — immaterial at national choropleth scale)."""
    t, coords = geom["type"], geom["coordinates"]
    if t == "Polygon":
        return [np.asarray(coords[0], dtype=float)]
    if t == "MultiPolygon":
        return [np.asarray(poly[0], dtype=float) for poly in coords]
    return []

# B19001 income bins, in order, with display labels
B19001_BINS = {
    "hh_lt10k":     "<10k",
    "hh_10k_15k":   "10-15k",
    "hh_15k_20k":   "15-20k",
    "hh_20k_25k":   "20-25k",
    "hh_25k_30k":   "25-30k",
    "hh_30k_35k":   "30-35k",
    "hh_35k_40k":   "35-40k",
    "hh_40k_45k":   "40-45k",
    "hh_45k_50k":   "45-50k",
    "hh_50k_60k":   "50-60k",
    "hh_60k_75k":   "60-75k",
    "hh_75k_100k":  "75-100k",
    "hh_100k_125k": "100-125k",
    "hh_125k_150k": "125-150k",
    "hh_150k_200k": "150-200k",
    "hh_200k_plus": "200k+",
}


def main() -> None:
    """Draw every figure in the inventory, in group order.

    Everything below was module-level code until 2026-08-03, so `import
    13_figures` ran the whole pipeline: it read the NFIP parquet, downloaded
    Census cartographic-boundary shapefiles and wrote ~80 PNGs. core_io's
    load_sibling contract requires a stage to be importable without doing any of
    that, and this was the one stage in src/ where that was false.

    The move is PURELY STRUCTURAL: the statements below are the former
    module-level statements, in the same order with the same contents, indented
    one level. Nothing was reordered, added or removed — verified by comparing
    this function body's AST against the former module tail's, node for node.
    """
    print("Script started.")
    _apply_style()


    # %%
    #############################################################
    # SECTION 1 — ACS SOCIOECONOMIC DESCRIPTIVES
    #############################################################

    # %%
    # =============================================================
    # FIGURE: national household income distribution (B19001)
    # =============================================================

    bin_cols = list(B19001_BINS.keys())
    bar_width = 0.8 / len(YEARS)
    x = range(len(bin_cols))

    fig, ax = plt.subplots(figsize=(10, 6))

    for i, year in enumerate(YEARS):
        b19001 = pd.read_parquet(
            os.path.join(RAW_DIR, f"acs_B19001_{year}.parquet"),
            columns=bin_cols,
        )
        bin_totals = b19001[bin_cols].sum()

        offset = (i - (len(YEARS) - 1) / 2) * bar_width
        # Bars are drawn in MILLIONS of households. The national B19001 totals run
        # to ~10^7, so the unscaled axis read "10000000" and made the reader count
        # zeros to compare two brackets. The scaling is on the drawn value, not on
        # a tick formatter, so the numbers the bars encode and the numbers the axis
        # names are the same quantity.
        ax.bar(
            [xi + offset for xi in x], bin_totals.to_numpy(dtype=float) / 1e6,
            width=bar_width, label=str(year), color=year_color(year),
        )

    ax.set_xticks(list(x))
    ax.set_xticklabels(list(B19001_BINS.values()), rotation=45, ha="right")
    ax.set_xlabel("Household income bracket (USD)")
    ax.set_ylabel("Number of households (millions)")
    ax.set_title("B19001: National household income distribution")
    ax.legend(title="Analysis year")

    fig.tight_layout()
    output_path = fig_path("income_distribution_national.png")
    fig.savefig(output_path, dpi=150)
    plt.close(fig)

    print(f"Saved: {output_path}")


    # %%
    # =============================================================
    # FIGURE: owner-occupied share of housing units, by state (B25003)
    # =============================================================

    state_ratios = {}
    for year in YEARS:
        b25003 = pd.read_parquet(
            os.path.join(RAW_DIR, f"acs_B25003_{year}.parquet"),
            columns=["state_abbr", "tenure_total", "owner_occupied"],
        )
        state_totals = b25003.groupby("state_abbr")[["tenure_total", "owner_occupied"]].sum()
        state_ratios[year] = state_totals["owner_occupied"] / state_totals["tenure_total"]

    ratio_df = pd.DataFrame(state_ratios)
    sort_col = ratio_df.columns[-1]
    ratio_df = ratio_df.sort_values(by=[sort_col])

    bar_height = 0.8 / len(YEARS)
    y = range(len(ratio_df))

    fig, ax = plt.subplots(figsize=(8, 14))

    for i, year in enumerate(YEARS):
        offset = (i - (len(YEARS) - 1) / 2) * bar_height
        ax.barh(
            [yi + offset for yi in y], ratio_df[year].to_numpy(dtype=float),
            height=bar_height, label=str(year), color=year_color(year),
        )

    ax.set_yticks(list(y))
    ax.set_yticklabels(ratio_df.index.tolist())
    ax.set_xlim(0, 1)
    ax.set_xlabel("Owner-occupied share of housing units (owner_occupied / tenure_total)")
    ax.set_ylabel("State")
    ax.set_title("B25003: Owner-occupied share of housing units, by state")
    ax.legend(title="Analysis year")

    fig.tight_layout()
    output_path = fig_path("owner_occupied_share_by_state_B25003.png")
    fig.savefig(output_path, dpi=150)
    plt.close(fig)

    print(f"Saved: {output_path}")


    # %%
    # =============================================================
    # FIGURE: free-and-clear share of owner-occupied units, by state (B25091)
    # =============================================================

    state_ratios = {}
    for year in YEARS:
        b25091 = pd.read_parquet(
            os.path.join(RAW_DIR, f"acs_B25091_{year}.parquet"),
            columns=["state_abbr", "owner_units_total", "without_mortgage"],
        )
        state_totals = b25091.groupby("state_abbr")[["owner_units_total", "without_mortgage"]].sum()
        state_ratios[year] = state_totals["without_mortgage"] / state_totals["owner_units_total"]

    ratio_df = pd.DataFrame(state_ratios)
    sort_col = ratio_df.columns[-1]
    ratio_df = ratio_df.sort_values(by=[sort_col])

    bar_height = 0.8 / len(YEARS)
    y = range(len(ratio_df))

    fig, ax = plt.subplots(figsize=(8, 14))

    for i, year in enumerate(YEARS):
        offset = (i - (len(YEARS) - 1) / 2) * bar_height
        ax.barh(
            [yi + offset for yi in y], ratio_df[year].to_numpy(dtype=float),
            height=bar_height, label=str(year), color=year_color(year),
        )

    ax.set_yticks(list(y))
    ax.set_yticklabels(ratio_df.index.tolist())
    ax.set_xlim(0, 1)
    ax.set_xlabel("Free-and-clear share of owner-occupied units (without_mortgage / owner_units_total)")
    ax.set_ylabel("State")
    ax.set_title("B25091: Free-and-clear share of owner-occupied units, by state")
    ax.legend(title="Analysis year")

    fig.tight_layout()
    output_path = fig_path("free_and_clear_share_by_state_B25091.png")
    fig.savefig(output_path, dpi=150)
    plt.close(fig)

    print(f"Saved: {output_path}")


    # %%
    # =============================================================
    # FIGURE: poverty share of population, by state (B17001)
    # =============================================================

    state_ratios = {}
    for year in YEARS:
        b17001 = pd.read_parquet(
            os.path.join(RAW_DIR, f"acs_B17001_{year}.parquet"),
            columns=["state_abbr", "poverty_total", "below_poverty"],
        )
        state_totals = b17001.groupby("state_abbr")[["poverty_total", "below_poverty"]].sum()
        state_ratios[year] = state_totals["below_poverty"] / state_totals["poverty_total"]

    ratio_df = pd.DataFrame(state_ratios)
    sort_col = ratio_df.columns[-1]
    ratio_df = ratio_df.sort_values(by=[sort_col])

    bar_height = 0.8 / len(YEARS)
    y = range(len(ratio_df))

    fig, ax = plt.subplots(figsize=(8, 14))

    for i, year in enumerate(YEARS):
        offset = (i - (len(YEARS) - 1) / 2) * bar_height
        ax.barh(
            [yi + offset for yi in y], ratio_df[year].to_numpy(dtype=float),
            height=bar_height, label=str(year), color=year_color(year),
        )

    ax.set_yticks(list(y))
    ax.set_yticklabels(ratio_df.index.tolist())
    ax.set_xlim(0, 1)
    ax.set_xlabel("Poverty share of population (below_poverty / poverty_total)")
    ax.set_ylabel("State")
    ax.set_title("B17001: Poverty share of population, by state")
    ax.legend(title="Analysis year")

    fig.tight_layout()
    output_path = fig_path("poverty_share_by_state_B17001.png")
    fig.savefig(output_path, dpi=150)
    plt.close(fig)

    print(f"Saved: {output_path}")

    # %%
    # =============================================================
    # FIGURE: tract-level correlation — owner-occupied rate vs. free-and-clear rate
    # =============================================================

    fig, axes = plt.subplots(1, len(YEARS), figsize=(6 * len(YEARS), 6), sharey=True)
    if len(YEARS) == 1:
        axes = [axes]

    for ax, year in zip(axes, YEARS):
        b25003 = pd.read_parquet(
            os.path.join(RAW_DIR, f"acs_B25003_{year}.parquet"),
            columns=["fips11", "tenure_total", "owner_occupied"],
        )
        b25091 = pd.read_parquet(
            os.path.join(RAW_DIR, f"acs_B25091_{year}.parquet"),
            columns=["fips11", "owner_units_total", "without_mortgage"],
        )

        df = b25003.merge(b25091, on="fips11")
        df = df.dropna(subset=["tenure_total", "owner_occupied", "owner_units_total", "without_mortgage"])
        df = df[(df["tenure_total"] > 0) & (df["owner_units_total"] > 0)]

        df["owner_rate"] = df["owner_occupied"] / df["tenure_total"]
        df["fnc_rate"]   = df["without_mortgage"] / df["owner_units_total"]
        df = df[df["owner_rate"].between(0, 1) & df["fnc_rate"].between(0, 1)]

        corr = df[["owner_rate", "fnc_rate"]].corr().iloc[0, 1]

        ax.scatter(df["owner_rate"], df["fnc_rate"], alpha=0.08, s=3, rasterized=True, color="steelblue")

        m, b = np.polyfit(df["owner_rate"], df["fnc_rate"], 1)
        x_range = np.array([0.0, 1.0])
        ax.plot(x_range, m * x_range + b, color="red", linewidth=1.5, label=f"OLS  r = {corr:.2f}")

        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.set_xlabel("Owner-occupied rate")
        ax.set_title(f"ACS {year}")
        ax.legend(loc="upper left")

    axes[0].set_ylabel("Free-and-clear rate")
    fig.suptitle(
        "Tract-level correlation: owner-occupied rate vs. free-and-clear rate\n"
    "(B25003 × B25091, one dot = one Census tract)",
        y=1.02,
    )
    fig.tight_layout()
    output_path = fig_path("tract_corr_owner_occupied_vs_free_and_clear.png")
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)

    print(f"Saved: {output_path}")


    # %%
    #############################################################
    # SECTION 2 — SAMPLE CONSTRUCTION & ATTRITION
    #############################################################

    # %%
    # =============================================================
    # FIGURE: NFIP policies per tract — threshold sensitivity
    # =============================================================

    _NFIP_ANALYSIS_FILE = "nfip_sfh_analysis.parquet"
    _PROC_DIR           = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)
    _THRESHOLDS         = [3, 5, 10]
    _THRESH_COLORS      = ["#d62728", "#2ca02c", "#9467bd"]  # red, green, purple
    _INDIVIDUAL_MAX     = 20  # individual bars 1–20; then 21–50 and 51+ are grouped

    _counts_by_year: dict[int, np.ndarray] = {}
    for year in YEARS:
        _path_sql = os.path.join(_PROC_DIR, _NFIP_ANALYSIS_FILE).replace("\\", "/")
        _con = duckdb.connect()
        _df  = _con.execute(f"""
        SELECT COUNT(*) AS n_policies
        FROM read_parquet('{_path_sql}')
        WHERE {_in_force_sql(year)}
        GROUP BY censusTract
    """).df()
        _con.close()
        _counts_by_year[year] = _df["n_policies"].to_numpy(dtype=int)

    fig, axes = plt.subplots(1, len(YEARS), figsize=(8 * len(YEARS), 5), sharey=True)
    if len(YEARS) == 1:
        axes = [axes]

    for ax, year in zip(axes, YEARS):
        bcolor = year_color(year)
        n = _counts_by_year[year]

        bar_counts  = [int((n == v).sum()) for v in range(1, _INDIVIDUAL_MAX + 1)]
        bar_counts += [int(((n > _INDIVIDUAL_MAX) & (n <= 50)).sum())]
        bar_counts += [int((n > 50).sum())]
        bar_labels  = [str(v) for v in range(1, _INDIVIDUAL_MAX + 1)] + ["21–50", "51+"]
        x_pos       = list(range(len(bar_counts)))

        ax.bar(x_pos, bar_counts, color=bcolor, alpha=0.75, width=0.8)
        y_top = max(bar_counts)

        for thresh, lc in zip(_THRESHOLDS, _THRESH_COLORS):
            # Line sits at the LEFT edge of the bar for `thresh` policies:
            # bar for k policies is at position k-1, so the cut is at k-1-0.5 = k-1.5
            x_cut        = thresh - 1.5
            pct_tracts   = 100.0 * float((n >= thresh).sum())  / float(len(n))
            pct_policies = 100.0 * float(n[n >= thresh].sum()) / float(n.sum())
            is_current   = (thresh == MIN_POLICIES_PER_TRACT)
            ax.axvline(x=x_cut, color=lc,
                       linestyle="-" if is_current else "--",
                       linewidth=2.0 if is_current else 1.4)
            label = (f"≥{thresh}{'*' if is_current else ''}\n"
                 f"{pct_tracts:.0f}% tracts\n"
                 f"{pct_policies:.0f}% policies")
            ax.text(x_cut + 0.15, y_top * 0.99, label,
                    color=lc, fontsize=7.5, va="top", linespacing=1.35)

        ax.set_xticks([0, 4, 9, 14, 19, 20, 21])
        ax.set_xticklabels(["1", "5", "10", "15", "20", "21–50", "51+"],
                           rotation=30, ha="right")
        ax.set_xlabel("In-force NFIP policies per tract")
        ax.set_title(f"{year} — {len(n):,} tracts, {int(n.sum()):,} policies")

    axes[0].set_ylabel("Number of tracts")
    fig.suptitle(
        "Distribution of in-force NFIP policies per census tract (pre-filter)\n"
    "* = current MIN_POLICIES_PER_TRACT  |  dashed = alternative thresholds",
        y=1.02,
    )
    fig.tight_layout()
    output_path = fig_path("nfip_policies_per_tract_distribution.png")
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)

    print(f"Saved: {output_path}")


    # %%
    # =============================================================
    # FIGURE: ACS mismatch (Step D drops) by state — one figure per year
    # =============================================================
    # Data: data/processed/fiar_unmatched_tracts_B19013.csv, written by 07's
    # diagnose_unmatched_tracts(). Each unmatched tract is classified into one
    # of four confirmed causes (see 07_acs_nfip_match.py for the full
    # explanation):
    #   territory   — US territory, no ACS tract-level income data.
    #   ct_reorg    — Connecticut's 8 legacy counties, replaced by 9 planning
    #                 regions in the ACS tract universe.
    #   suppressed  — the tract DOES exist in the raw ACS extract, but
    #                 06_acs_filters_applied.py dropped it for suppressed/missing
    #                 median_hh_income — not a geography mismatch at all.
    #   vintage     — 2010-vs-2020 Census tract-boundary mismatch: the tract was
    #                 never published under this ACS vintage (the dominant cause
    #                 nationally).
    # "other" (unexplained) is included for completeness but was empty in the
    # 2026-06-19 production run.

    _UNMATCHED_FILENAME = "fiar_unmatched_tracts_B19013.csv"
    _unmatched_path     = os.path.join(_PROC_DIR, _UNMATCHED_FILENAME)

    df_unmatched = pd.read_csv(_unmatched_path)

    # EXTENDED 2026-08-08. The reindex below drops any category not named here
    # and the title sums what survives, so a missing label would quietly shrink
    # the figure AND its stated total. Since the exact-partition repair a vintage
    # tract ends in one of three states rather than one; "vintage" is kept so an
    # unmatched CSV written before the repair still renders.
    _CATEGORY_ORDER  = ["territory", "ct_reorg", "suppressed", "vintage",
                        "vintage_rescued", "vintage_requires_allocation",
                        "vintage_unrescued", "other"]
    _CATEGORY_LABELS = {
        "territory":  "Territory (AS/GU/MP/PR/VI)",
        "ct_reorg":   "CT county reorg (8 -> 9 regions)",
        "suppressed": "ACS income suppressed (exists in raw ACS)",
        "vintage":    "Tract-vintage mismatch (2010 vs 2020)",
        "vintage_rescued": "Vintage mismatch — reconstructed (exact partition)",
        "vintage_requires_allocation":
            "Vintage mismatch — excluded (successor shared, would need allocation)",
        "vintage_unrescued": "Vintage mismatch — ACS successors unavailable",
        "other":      "Other/unexplained",
    }
    _CATEGORY_COLORS = {
        "territory":  "#7f7f7f",
        "ct_reorg":   "#ff7f0e",
        "suppressed": "#2ca02c",
        "vintage":    "#1f77b4",
        "vintage_rescued": "#6baed6",
        "vintage_requires_allocation": "#9e9ac8",
        "vintage_unrescued": "#c6dbef",
        "other":      "#d62728",
    }

    for year in YEARS:
        df_year = df_unmatched[df_unmatched["year"] == year]
        pivot = (
            df_year.groupby(["propertyState", "category"])["fips11"]
            .count()
            .unstack(fill_value=0)
            .reindex(columns=_CATEGORY_ORDER, fill_value=0)
        )
        pivot["total"] = pivot.sum(axis=1)
        pivot = pivot.sort_values("total")

        fig, ax = plt.subplots(figsize=(8, 14))
        y = list(range(len(pivot)))
        left = np.zeros(len(pivot))
        for cat in _CATEGORY_ORDER:
            values = pivot[cat].to_numpy(dtype=float)
            if values.sum() == 0:
                continue
            ax.barh(y, values, left=left, height=0.8,
                    label=_CATEGORY_LABELS[cat], color=_CATEGORY_COLORS[cat])
            left += values

        ax.set_yticks(y)
        ax.set_yticklabels(pivot.index.tolist())
        ax.set_xlabel("Number of tracts with no ACS match (Step D, 07_acs_nfip_match.py)")
        ax.set_ylabel("State")
        ax.set_title(f"ACS mismatch by state, {year} — {int(pivot['total'].sum()):,} tracts total")
        ax.legend(title="Cause", loc="lower right")

        fig.tight_layout()
        output_path = fig_path(f"acs_mismatch_by_state_{year}.png")
        fig.savefig(output_path, dpi=150, bbox_inches="tight")
        plt.close(fig)

        print(f"Saved: {output_path}")


    # %%
    # =============================================================
    # FIGURE: attrition waterfall — in-force universe → final sample
    # =============================================================

    _PROC = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)

    # The raw in-force universe and the retained totals both live in the canonical
    # SQ1 sample audit (primary table 01), which is where the refactor put the
    # raw-vs-retained reconciliation. The percentile table (06) carries the
    # distribution, not the attrition.
    _df_aud = pd.read_csv(_require_sq1_primary(
        os.path.join(_SQ1_PRIMARY_DIR, "01_sample_and_rr2_audit.csv")))
    _df_unm = pd.read_csv(
        os.path.join(_PROC, "fiar_unmatched_tracts_B19013.csv"),
        dtype={"fips11": str},
    )
    _df_unm["fips11"] = _df_unm["fips11"].str.zfill(11)

    # Per-year breakdown derived entirely from the two output files
    _att: dict = {}
    for _yr in YEARS:
        _pr = _df_aud[_df_aud["year"] == _yr].iloc[0]
        _u  = _df_unm[_df_unm["year"] == _yr]
        _n_raw   = int(_pr["n_tracts_in_force_raw"])
        _n_final = int(_pr["n_tracts"])
        _n_terr  = int((_u["category"] == "territory").sum())
        _n_ct    = int((_u["category"] == "ct_reorg").sum())
        _n_supp  = int((_u["category"] == "suppressed").sum())
        _n_vint  = int(_u["category"].isin(["vintage", "vintage_rescued"]).sum())
        _n_resc  = int((_u["category"] == "vintage_rescued").sum())
        # post-C count: work backwards (final + everything lost in D that wasn't rescued)
        _n_post_c = _n_final + _n_terr + _n_ct + _n_supp + (_n_vint - _n_resc)
        _att[_yr] = dict(
            n_raw=_n_raw, n_post_c=_n_post_c, n_c_rem=_n_raw - _n_post_c,
            n_terr=_n_terr, n_ct=_n_ct, n_supp=_n_supp,
            n_vint=_n_vint, n_resc=_n_resc, n_final=_n_final,
        )

    # Inset: policy-count collapse in the stable vintage-orphan overlap
    _vdf = _df_unm[_df_unm["category"].isin(["vintage", "vintage_rescued"])].copy()
    _stable_fips = set.intersection(*(set(_vdf[_vdf["year"] == y]["fips11"]) for y in YEARS))
    _inset_pol = {
        y: int(_vdf[(_vdf["year"] == y) & _vdf["fips11"].isin(_stable_fips)]["n_policies"].sum())
        for y in YEARS
    }

    # Build the step sequence (label, {year: remaining_after}, type)
    _steps: list[tuple] = []
    _run = {y: _att[y]["n_raw"] for y in YEARS}
    _steps.append(("In-force\nuniverse",                      dict(_run), "start"))
    for y in YEARS: _run[y] -= _att[y]["n_c_rem"]
    _steps.append((f"< {MIN_POLICIES_PER_TRACT} policies\nin all years", dict(_run), "remove"))
    for y in YEARS: _run[y] -= _att[y]["n_terr"]
    _steps.append(("Territory\n(no ACS data)",                dict(_run), "remove"))
    for y in YEARS: _run[y] -= _att[y]["n_ct"]
    _steps.append(("CT county\nreorg",                        dict(_run), "remove"))
    for y in YEARS: _run[y] -= _att[y]["n_supp"]
    _steps.append(("Income\nsuppressed",                      dict(_run), "remove"))
    for y in YEARS: _run[y] -= _att[y]["n_vint"]
    _steps.append(("Vintage mismatch\n2010 vs 2020 (gross)",  dict(_run), "remove"))
    for y in YEARS: _run[y] += _att[y]["n_resc"]
    _steps.append(("+ Crosswalk\nrescue",                     dict(_run), "add"))
    _steps.append(("Final analysis\nsample",                  {y: _att[y]["n_final"] for y in YEARS}, "end"))

    # ANNOTATION ASSERT (legitimacy audit, 2026-08-03). Every bar in this
    # waterfall is labelled with its count, and the whole point of a waterfall is
    # that the steps reconcile: raw − (all removals) + (rescue) must land exactly
    # on the final sample the audit table reports. _n_post_c is derived by working
    # backwards from that same final count, so an arithmetic slip would make the
    # chain close on itself while the drawn end bar disagreed with the artefact.
    # Integer counts, so the tolerance is exact.
    for _yr_chk in YEARS:
        _a_chk = _att[_yr_chk]
        _walk = (_a_chk["n_raw"] - _a_chk["n_c_rem"] - _a_chk["n_terr"]
                 - _a_chk["n_ct"] - _a_chk["n_supp"] - _a_chk["n_vint"]
                 + _a_chk["n_resc"])
        _assert_drawn("attrition_waterfall", f"{_yr_chk} final sample after the "
                      f"drawn steps", _walk, _a_chk["n_final"], tol=0.0)

    # "before" for each step = "after" of the previous step
    _bef = [dict(_steps[max(0, i - 1)][1]) for i in range(len(_steps))]
    _bef[0] = dict(_steps[0][1])  # start: before == after (drawn as full bar)

    _NS   = len(_steps)
    _YSPAC = 2.0
    _BH    = 0.34
    _C_REM = "#c0392b"
    _C_ADD = "#27ae60"
    _C_YR  = {_y: year_color(_y) for _y in YEARS}

    fig_wf = plt.figure(figsize=(13, 8))
    # Main axis occupies left ~72 %; inset floats in the lower-right quadrant
    ax_wf = fig_wf.add_axes([0.19, 0.06, 0.60, 0.88])
    ax_in = fig_wf.add_axes([0.83, 0.08, 0.14, 0.26])

    ytick_pos, ytick_lab = [], []

    for _i, (_lbl, _aft_d, _stype) in enumerate(_steps):
        _yc  = (_NS - 1 - _i) * _YSPAC
        ytick_pos.append(_yc)
        ytick_lab.append(_lbl)

        _bef_d = _bef[_i]

        for _ji, _yr in enumerate(YEARS):
            _ybar = _yc + (0.5 - _ji) * (_BH + 0.06)
            _b    = _bef_d[_yr]
            _a    = _aft_d[_yr]
            _yc_  = _C_YR[_yr]

            if _stype in ("start", "end"):
                ax_wf.barh(_ybar, _a, height=_BH, color=_yc_, alpha=0.88, zorder=3)
            elif _stype == "remove":
                ax_wf.barh(_ybar, _a,       height=_BH, color=_yc_,  alpha=0.30, zorder=3)
                ax_wf.barh(_ybar, _b - _a,  height=_BH, color=_C_REM, alpha=0.85,
                           left=_a, zorder=3)
            elif _stype == "add":
                ax_wf.barh(_ybar, _b,       height=_BH, color=_yc_,  alpha=0.30, zorder=3)
                ax_wf.barh(_ybar, _a - _b,  height=_BH, color=_C_ADD, alpha=0.85,
                           left=_b, zorder=3)

        # Text annotations inside bars (white) and change labels (right margin)
        _a0, _b0 = _aft_d[YEARS[0]], _bef[_i][YEARS[0]]
        _a1, _b1 = _aft_d[YEARS[1]], _bef[_i][YEARS[1]]

        if _stype == "remove":
            for _yr2, _a_, _b_ in [(YEARS[0], _a0, _b0), (YEARS[1], _a1, _b1)]:
                _chg  = _b_ - _a_
                _xmid = _a_ + _chg / 2
                _ji2  = YEARS.index(_yr2)
                _ybar2 = _yc + (0.5 - _ji2) * (_BH + 0.06)
                if _chg > 600:
                    ax_wf.text(_xmid, _ybar2, f"−{_chg:,}", ha="center", va="center",
                               fontsize=6.5, color="white", fontweight="bold", zorder=5)
            _x_right = max(_b0, _b1) + 900
            ax_wf.text(_x_right, _yc + 0.19, f"−{_b0-_a0:,}", ha="left", va="center",
                       fontsize=7, color=_C_YR[YEARS[0]])
            ax_wf.text(_x_right, _yc - 0.19, f"−{_b1-_a1:,}", ha="left", va="center",
                       fontsize=7, color=_C_YR[YEARS[1]])

        elif _stype == "add":
            for _yr2, _a_, _b_ in [(YEARS[0], _a0, _b0), (YEARS[1], _a1, _b1)]:
                _chg  = _a_ - _b_
                _xmid = _b_ + _chg / 2
                _ji2  = YEARS.index(_yr2)
                _ybar2 = _yc + (0.5 - _ji2) * (_BH + 0.06)
                if _chg > 200:
                    ax_wf.text(_xmid, _ybar2, f"+{_chg:,}", ha="center", va="center",
                               fontsize=6.5, color="white", fontweight="bold", zorder=5)
            _x_right = max(_a0, _a1) + 900
            ax_wf.text(_x_right, _yc + 0.19, f"+{_a0-_b0:,}", ha="left", va="center",
                       fontsize=7, color=_C_YR[YEARS[0]])
            ax_wf.text(_x_right, _yc - 0.19, f"+{_a1-_b1:,}", ha="left", va="center",
                       fontsize=7, color=_C_YR[YEARS[1]])

        elif _stype in ("start", "end"):
            ax_wf.text(_a0 + 900, _yc + 0.19, f"{_a0:,}", ha="left", va="center",
                       fontsize=8, color=_C_YR[YEARS[0]], fontweight="bold")
            ax_wf.text(_a1 + 900, _yc - 0.19, f"{_a1:,}", ha="left", va="center",
                       fontsize=8, color=_C_YR[YEARS[1]], fontweight="bold")

    # Axis formatting
    ax_wf.set_yticks(ytick_pos)
    ax_wf.set_yticklabels(ytick_lab, fontsize=9)
    ax_wf.set_xlim(0, 84_000)
    ax_wf.set_xlabel("Number of census tracts", fontsize=STYLE_AXIS_LABEL)
    ax_wf.set_ylabel("Sample attrition steps", fontsize=STYLE_AXIS_LABEL)
    ax_wf.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{int(v/1000)}k"))
    # The parenthetical spelling out the sample construction is gone: it named the
    # policy universe, the ACS vintage, the policy floor and the rescue, all four
    # of which the reader can read off the STEPS the waterfall draws. A subtitle
    # that restates the axis is a subtitle that competes with it.
    ax_wf.set_title(
        "Sample attrition: in-force universe → analysis sample",
        fontsize=STYLE_TITLE, loc="left", pad=8,
    )
    ax_wf.spines[["top", "right"]].set_visible(False)
    ax_wf.tick_params(axis="y", length=0)
    ax_wf.axvline(0, color="black", lw=0.7)
    ax_wf.grid(axis="x", lw=0.4, alpha=0.35, color="gray")

    _handles = [
        mpatches.Patch(color=_C_YR[YEARS[0]], alpha=0.88, label=str(YEARS[0])),
        mpatches.Patch(color=_C_YR[YEARS[1]], alpha=0.88, label=str(YEARS[1])),
        mpatches.Patch(color=_C_REM, alpha=0.85, label="Removed at this step"),
        mpatches.Patch(color=_C_ADD, alpha=0.85, label="Rescued (crosswalk)"),
    ]
    ax_wf.legend(handles=_handles, loc="lower right", fontsize=8.5, frameon=True,
                 framealpha=0.9, edgecolor="lightgray")

    # ---- Inset: policy-count collapse in stable vintage-orphan tracts ----
    _iy  = [0, 1]
    _ib  = [_inset_pol[y] / 1_000 for y in YEARS]
    _ic  = [_C_YR[y] for y in YEARS]
    ax_in.bar(_iy, _ib, color=_ic, alpha=0.85, width=0.55, zorder=3)
    ax_in.set_xticks(_iy)
    ax_in.set_xticklabels([str(y) for y in YEARS], fontsize=7.5)
    ax_in.set_ylabel("Policies (thousands)", fontsize=7)
    ax_in.set_title(
        f"Policy collapse\nvintage orphans\n({len(_stable_fips):,} stable tracts)",
        fontsize=7, loc="left",
    )
    ax_in.spines[["top", "right"]].set_visible(False)
    ax_in.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.0f}k"))
    ax_in.tick_params(labelsize=7)
    ax_in.grid(axis="y", lw=0.4, alpha=0.35)
    for _bi, (_yv, _col) in enumerate(zip(_ib, _ic)):
        ax_in.text(_bi, _yv + max(_ib) * 0.03, f"{_yv:.0f}k",
                   ha="center", va="bottom", fontsize=7.5, color=_col, fontweight="bold")
    ax_in.set_ylim(0, max(_ib) * 1.20)

    _wf_path = fig_path("attrition_waterfall.png")
    fig_wf.savefig(_wf_path, dpi=150, bbox_inches="tight")
    plt.close(fig_wf)
    print(f"Saved: {_wf_path}")


    # %%
    # =============================================================
    # FIGURE: unmatched-tract composition by cause and state (combined 2023+2024)
    # =============================================================
    # Combines both analysis years (sum) into one figure.  Two panels:
    #   Left  — absolute tract counts, sorted so high-vintage states are at top.
    #   Right — percentage composition within each state, immediately showing that
    #           CT is uniquely 100 % ct_reorg, nearly all other states are 100 %
    #           vintage, and territories are entirely gray.
    # vintage_rescued is included as a lighter-blue band separate from unrescued
    # vintage, showing how much the crosswalk rescue recovered.

    # EXTENDED 2026-08-08, same reason as the list above.
    _UC_ORDER  = ["vintage", "vintage_rescued", "vintage_requires_allocation",
                  "vintage_unrescued", "suppressed", "ct_reorg", "territory",
                  "other"]
    _UC_LABELS = {
        "vintage":         "Vintage mismatch — unrescued (2010 vs 2020 boundary)",
        "vintage_rescued": "Vintage mismatch — reconstructed (exact partition)",
        "vintage_requires_allocation":
            "Vintage mismatch — excluded (would need allocation)",
        "vintage_unrescued": "Vintage mismatch — ACS successors unavailable",
        "suppressed":      "ACS income suppressed (exists in raw ACS)",
        "ct_reorg":        "CT county reorg (8 → 9 planning regions)",
        "territory":       "US territory (no ACS tract income data)",
        "other":           "Other / unexplained",
    }
    _UC_COLORS = {
        "vintage":         "#1a4878",   # dark navy
        "vintage_rescued": "#6aaed6",   # lighter blue (same family → visual link)
        "suppressed":      "#31a354",   # green
        "ct_reorg":        "#e6550d",   # orange
        "territory":       "#969696",   # medium gray
        "other":           "#d1d1d1",   # very light gray
    }

    # df_unmatched is already loaded in the acs_mismatch section above.
    # Pivot: sum across both years → each row = one state, each col = cause count.
    _cats_present = [c for c in _UC_ORDER if c in df_unmatched["category"].unique()]
    _piv = (
        df_unmatched
        .groupby(["propertyState", "category"])["fips11"]
        .count()
        .unstack(fill_value=0)
        .reindex(columns=_cats_present, fill_value=0)
    )
    _piv = _piv[_piv.sum(axis=1) > 0].copy()

    # --- Collapse the "fully matched" states into one summary row --------------
    # A state whose unmatched tracts are 100% vintage_rescued had EVERY initially
    # unmatched tract recovered via the 2020<->2010 crosswalk -> zero net ACS loss
    # ("fully matched"). ~two dozen such states each render as an identical
    # full-width light-blue bar, which only clutters the figure. Fold them into a
    # single aggregate row; any state with residual unrecovered loss (suppressed,
    # unrescued vintage, ct_reorg) or a territory stays on its own line.
    _share_fm = _piv.div(_piv.sum(axis=1), axis=0) * 100
    _fully_matched = (
        _share_fm.get("vintage_rescued", pd.Series(0.0, index=_piv.index)) >= 99.999
    )
    _fm_states = list(_piv.index[_fully_matched])
    _n_fm = len(_fm_states)
    _AGG_LABEL = None
    if _n_fm > 0:
        _agg_row = _piv.loc[_fm_states].sum(axis=0)
        _piv = _piv.loc[~_fully_matched].copy()
        _AGG_LABEL = f"{_n_fm} states, fully rescued (100%)"
        _piv.loc[_AGG_LABEL] = _agg_row

    # Sort: territories at bottom (they are a different story from boundary issues);
    # non-territories sorted ascending by vintage total so the most-affected states
    # land at the top of the chart (natural reading direction: worst case at top).
    _piv["_vt"]  = _piv.get("vintage", pd.Series(0, index=_piv.index)) \
                  + _piv.get("vintage_rescued", pd.Series(0, index=_piv.index))
    _piv["_ter"] = (_piv.get("territory", pd.Series(0, index=_piv.index)) > 0).astype(int)
    # Pin the aggregate row to the bottom of the non-territory block (just above the
    # territory divider): it is a pile of minor fully-recovered states, not a
    # most-affected state, so it should not compete with TX/FL at the top.
    if _AGG_LABEL is not None:
        _piv.loc[_AGG_LABEL, "_vt"] = -1.0
    # ascending=[False, True]: territories (1) before non-territories (0) so they sit
    # at lower y-positions (bottom of barh); within each group lowest vintage first.
    _piv = _piv.sort_values(["_ter", "_vt"], ascending=[False, True])
    _piv = _piv.drop(columns=["_vt", "_ter"])

    _piv_pct  = _piv.div(_piv.sum(axis=1), axis=0) * 100
    _row_tot  = _piv.sum(axis=1).to_numpy(dtype=float)
    _states   = list(_piv.index)
    _NS_UC    = len(_piv)
    _BH_UC    = 0.65
    _max_abs  = float(_row_tot.max())

    fig_uc, (ax_uc_abs, ax_uc_pct) = plt.subplots(
        1, 2,
        figsize=(15, max(7, _NS_UC * 0.36)),
        sharey=True,
        gridspec_kw={"width_ratios": [3, 2]},
    )
    fig_uc.subplots_adjust(wspace=0.04)

    for _ax_uc, _dat_uc, _norm in [
        (ax_uc_abs, _piv,     False),
        (ax_uc_pct, _piv_pct, True),
    ]:
        _lft_uc = np.zeros(_NS_UC)
        for _c_uc in _cats_present:
            _v_uc = _dat_uc[_c_uc].to_numpy(dtype=float)
            if _v_uc.sum() == 0:
                continue
            _ax_uc.barh(
                range(_NS_UC), _v_uc, left=_lft_uc,
                height=_BH_UC, color=_UC_COLORS[_c_uc],
                label=_UC_LABELS[_c_uc],
            )
            _lft_uc = _lft_uc + _v_uc

        _ax_uc.spines[["top", "right"]].set_visible(False)
        _ax_uc.tick_params(axis="y", length=0)
        _ax_uc.grid(axis="x", lw=0.4, alpha=0.30, color="gray")

    # Left panel formatting
    ax_uc_abs.set_xlim(0, _max_abs * 1.24)
    ax_uc_abs.set_xlabel(
        "Census tracts removed at Step D (2023 + 2024 combined)", fontsize=9
    )
    ax_uc_abs.set_title("Absolute tract count by cause", fontsize=STYLE_PANEL, pad=4)
    ax_uc_abs.set_yticks(range(_NS_UC))
    ax_uc_abs.set_yticklabels(_states, fontsize=7.5)

    # Total count labels to the right of each absolute bar
    for _i_uc, _t_uc in enumerate(_row_tot):
        ax_uc_abs.text(
            _t_uc + _max_abs * 0.013, _i_uc, f"{int(_t_uc):,}",
            va="center", ha="left", fontsize=6.5, color="#555555",
        )

    # Right panel formatting
    ax_uc_pct.set_xlim(0, 115)
    ax_uc_pct.set_xlabel("Share of state's Step D removals (%)", fontsize=9)
    ax_uc_pct.set_title("Composition within state (%)", fontsize=STYLE_PANEL, pad=4)
    ax_uc_pct.xaxis.set_major_formatter(
        mticker.FuncFormatter(lambda v, _: f"{v:.0f}%")
    )

    # Row highlights: thin background shading + bold label in the right margin.
    # CT keeps its orange (tied to its unique ct_reorg story); AZ & FL share a
    # distinct purple so they read as a deliberately singled-out pair.
    _HL_COLORS = {"CT": "#e6550d", "AZ": "#7d3ac1", "FL": "#7d3ac1"}
    for _hl_state, _hl_col in _HL_COLORS.items():
        if _hl_state not in _states:
            continue
        _hl_yi = _states.index(_hl_state)
        for _ax_uc in [ax_uc_abs, ax_uc_pct]:
            _ax_uc.axhspan(
                _hl_yi - _BH_UC / 2 - 0.08, _hl_yi + _BH_UC / 2 + 0.08,
                color=_hl_col, alpha=0.11, zorder=0,
            )
        ax_uc_pct.text(
            112, _hl_yi, _hl_state, va="center", ha="left",
            fontsize=8, color=_hl_col, fontweight="bold",
        )

    # Dividing line between territories and non-territories
    _n_terr = int((df_unmatched["state_fips"].isin(["60", "66", "69", "72", "78"])).sum() > 0)
    # Count territories present in _piv
    _n_terr_states = sum(1 for s in _states
                         if _piv.loc[s, "territory"] > 0 if "territory" in _piv.columns)
    if _n_terr_states > 0:
        _div_y = _n_terr_states - 0.5
        for _ax_uc in [ax_uc_abs, ax_uc_pct]:
            _ax_uc.axhline(_div_y, color="gray", lw=0.8, ls=":", alpha=0.7)
        ax_uc_abs.text(
            _max_abs * 1.01, _div_y + 0.1,
            "← US territories", fontsize=7, color="gray", va="bottom", style="italic",
        )

    # Legend on the absolute panel (lower right)
    _uc_handles = [
        mpatches.Patch(color=_UC_COLORS[_c], label=_UC_LABELS[_c])
        for _c in _cats_present
        if _piv[_c].sum() > 0
    ]
    ax_uc_abs.legend(
        handles=_uc_handles, loc="lower right", fontsize=7.5,
        frameon=True, framealpha=0.92, edgecolor="lightgray",
    )

    fig_uc.suptitle(
        "Unmatched-tract composition by cause and state  "
    "(ACS 5-yr 2020 boundaries · 2023 + 2024 combined)\n"
    "Vintage-rescued tracts were initially unmatched but recovered via the "
    "Census 2020↔2010 tract relationship file",
        fontsize=STYLE_TITLE, y=1.01,
    )
    fig_uc.tight_layout()
    _uc_path = fig_path("unmatched_tracts_by_cause_and_state.png")
    fig_uc.savefig(_uc_path, dpi=150, bbox_inches="tight")
    plt.close(fig_uc)
    print(f"Saved: {_uc_path}")



    # %%
    #############################################################
    # SECTION 3 — FIAR AFFORDABILITY CORRELATIONS
    #############################################################

    # %%
    # =============================================================
    # FIGURE: tract-level correlation — median household income vs. FIAR_median
    # =============================================================

    _PROC_DIR_FIAR = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)

    fig, axes = plt.subplots(1, len(YEARS), figsize=(6 * len(YEARS), 6), sharey=True)
    if len(YEARS) == 1:
        axes = [axes]

    for ax, year in zip(axes, YEARS):
        fiar = pd.read_parquet(
            os.path.join(_PROC_DIR_FIAR, f"fiar_tract_B19013_{year}.parquet"),
            columns=["fips11", "median_hh_income", "FIAR_median"],
        )
        fiar = fiar.dropna(subset=["median_hh_income", "FIAR_median"])
        fiar = fiar[(fiar["median_hh_income"] > 0) & (fiar["FIAR_median"] > 0)]

        x = fiar["median_hh_income"].to_numpy(dtype=float) / 1_000
        y = fiar["FIAR_median"].to_numpy(dtype=float) * 100

        r, p = stats.pearsonr(x, y)

        ax.scatter(x, y, alpha=0.06, s=3, rasterized=True, color="steelblue")

        m, b = np.polyfit(x, y, 1)
        x_range = np.linspace(x.min(), x.max(), 200)
        p_label = "p<0.001" if p < 0.001 else f"p={p:.3f}"
        ax.plot(x_range, m * x_range + b, color="red", linewidth=1.5,
                label=f"OLS  r = {r:.2f}, {p_label}")

        ax.set_xlabel("Median household income (USD thousands)")
        ax.set_title(f"ACS {year}  —  n = {len(fiar):,} tracts", fontsize=STYLE_PANEL)
        ax.legend(loc="upper right", fontsize=STYLE_LEGEND)
        ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"${v:.0f}k"))
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.1f}%"))
        # Both axes are pinned to the origin. The data start just above zero on
        # each — FIAR_median > 0 and median_hh_income > 0 are filter conditions —
        # so matplotlib's locator opened each axis at the first round number ABOVE
        # the minimum and neither origin ever got a tick. On a figure whose whole
        # claim is "burden falls as income rises", axes that do not show where zero
        # is leave the reader without the anchor the claim is about, and the right
        # panel (which under sharey carries only its own x ticks) lost it visibly.
        ax.set_xlim(left=0.0)
        ax.set_ylim(bottom=0.0)

    axes[0].set_ylabel("FIAR")
    fig.suptitle(
        "Tract-level correlation: Median household income vs FIAR",
        y=1.02,
    )
    fig.tight_layout()
    output_path = fig_path("tract_corr_income_vs_fiar_median.png")
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)

    print(f"Saved: {output_path}")


    # %%
    # =============================================================
    # FIGURE: tract-level correlation — median household income vs. FIAR_mean
    # =============================================================

    fig, axes = plt.subplots(1, len(YEARS), figsize=(6 * len(YEARS), 6), sharey=True)
    if len(YEARS) == 1:
        axes = [axes]

    for ax, year in zip(axes, YEARS):
        fiar = pd.read_parquet(
            os.path.join(_PROC_DIR_FIAR, f"fiar_tract_B19013_{year}.parquet"),
            columns=["fips11", "median_hh_income", "FIAR_mean"],
        )
        fiar = fiar.dropna(subset=["median_hh_income", "FIAR_mean"])
        fiar = fiar[(fiar["median_hh_income"] > 0) & (fiar["FIAR_mean"] > 0)]

        x = fiar["median_hh_income"].to_numpy(dtype=float) / 1_000
        y = fiar["FIAR_mean"].to_numpy(dtype=float) * 100

        r, p = stats.pearsonr(x, y)

        ax.scatter(x, y, alpha=0.06, s=3, rasterized=True, color="darkorange")

        m, b = np.polyfit(x, y, 1)
        x_range = np.linspace(x.min(), x.max(), 200)
        p_label = "p<0.001" if p < 0.001 else f"p={p:.3f}"
        ax.plot(x_range, m * x_range + b, color="red", linewidth=1.5,
                label=f"OLS  r = {r:.2f}, {p_label}")

        ax.set_xlabel("Median household income (USD thousands)")
        ax.set_title(f"ACS {year}  —  n = {len(fiar):,} tracts")
        ax.legend(loc="upper right", fontsize=9)
        ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"${v:.0f}k"))
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.1f}%"))

    axes[0].set_ylabel("FIAR_mean (mean premium / median household income)")
    fig.suptitle(
        "Tract-level correlation: median household income vs. FIAR_mean\n"
    "(B19013 × NFIP, one dot = one Census tract)",
        y=1.02,
    )
    fig.tight_layout()
    output_path = fig_path("tract_corr_income_vs_fiar_choi.png")
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)

    print(f"Saved: {output_path}")


    # %%
    # =============================================================
    # FIGURE: tract income vs. FIAR_median — by contents coverage (2 groups)
    # =============================================================
    # Colour-coded version of tract_corr_income_vs_fiar_median:
    #   building-only tracts  (share_with_contents == 0) → steelblue
    #   tracts with contents  (share_with_contents  > 0) → orange
    # FEMA NRI vintage shown in subtitle for reference; NRI data not used here.
    # Update _NRI_VINTAGE below if a newer NRI release is downloaded.

    # DECLARED SOURCE (legitimacy audit, 2026-08-03). A dataset VINTAGE, not a
    # result: the release label of the FEMA National Risk Index extract held at
    # data/raw/NRI_Table_CensusTracts.csv. It is printed in the subtitle for
    # reference and no number in this figure is computed from NRI at all.
    _NRI_VINTAGE = "November 2024"  # FEMA NRI release used in this analysis

    _CONTENTS_PALETTE = {
        "has_contents": ("Has contents coverage (share > 0)", "#e07b39", 0.05),
        "no_contents":  ("Building-only (share = 0)",         "steelblue", 0.45),
    }

    fig, axes = plt.subplots(1, len(YEARS), figsize=(7 * len(YEARS), 6), sharey=True)
    if len(YEARS) == 1:
        axes = [axes]

    for ax, year in zip(axes, YEARS):
        fiar = pd.read_parquet(
            os.path.join(_PROC_DIR_FIAR, f"fiar_tract_B19013_{year}.parquet"),
            columns=["fips11", "median_hh_income", "FIAR_median", "share_with_contents"],
        )
        fiar = fiar.dropna(subset=["median_hh_income", "FIAR_median", "share_with_contents"])
        fiar = fiar[(fiar["median_hh_income"] > 0) & (fiar["FIAR_median"] > 0)]

        subsets = {
            "has_contents": fiar[fiar["share_with_contents"] >  0],
            "no_contents":  fiar[fiar["share_with_contents"] == 0],
        }

        for key, (label, color, alpha) in _CONTENTS_PALETTE.items():
            sub = subsets[key]
            if len(sub) < 2:
                continue
            x = sub["median_hh_income"].to_numpy(dtype=float) / 1_000
            y = sub["FIAR_median"].to_numpy(dtype=float) * 100

            r, p = stats.pearsonr(x, y)
            p_label = "p<0.001" if p < 0.001 else f"p={p:.3f}"

            ax.scatter(x, y, alpha=alpha, s=3, rasterized=True, color=color)
            m, b = np.polyfit(x, y, 1)
            x_range = np.linspace(x.min(), x.max(), 200)
            ax.plot(x_range, m * x_range + b, color=color, linewidth=1.8,
                    label=f"{label}  (n={len(sub):,}, r={r:.2f}, {p_label})")

        ax.set_xlabel("Median household income (USD thousands)")
        ax.set_title(f"NFIP/ACS {year}  —  n = {len(fiar):,} tracts")
        ax.legend(loc="upper right", fontsize=8.5, framealpha=0.85)
        ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"${v:.0f}k"))
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.1f}%"))

    axes[0].set_ylabel("FIAR_median (annual premium / median household income)")
    fig.suptitle(
        "Tract-level correlation: median household income vs. FIAR_median, by contents coverage\n"
    f"(B19013 × NFIP, one dot = one Census tract  |  FEMA NRI: {_NRI_VINTAGE})",
        y=1.02,
    )
    fig.tight_layout()
    output_path = fig_path("tract_corr_income_vs_fiar_median_by_contents.png")
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)

    print(f"Saved: {output_path}")


    # %%
    # =============================================================
    # FIGURE: tract income vs. FIAR_mean — by contents coverage (2 groups)
    # =============================================================

    fig, axes = plt.subplots(1, len(YEARS), figsize=(7 * len(YEARS), 6), sharey=True)
    if len(YEARS) == 1:
        axes = [axes]

    for ax, year in zip(axes, YEARS):
        fiar = pd.read_parquet(
            os.path.join(_PROC_DIR_FIAR, f"fiar_tract_B19013_{year}.parquet"),
            columns=["fips11", "median_hh_income", "FIAR_mean", "share_with_contents"],
        )
        fiar = fiar.dropna(subset=["median_hh_income", "FIAR_mean", "share_with_contents"])
        fiar = fiar[(fiar["median_hh_income"] > 0) & (fiar["FIAR_mean"] > 0)]

        subsets = {
            "has_contents": fiar[fiar["share_with_contents"] >  0],
            "no_contents":  fiar[fiar["share_with_contents"] == 0],
        }

        for key, (label, color, alpha) in _CONTENTS_PALETTE.items():
            sub = subsets[key]
            if len(sub) < 2:
                continue
            x = sub["median_hh_income"].to_numpy(dtype=float) / 1_000
            y = sub["FIAR_mean"].to_numpy(dtype=float) * 100

            r, p = stats.pearsonr(x, y)
            p_label = "p<0.001" if p < 0.001 else f"p={p:.3f}"

            ax.scatter(x, y, alpha=alpha, s=3, rasterized=True, color=color)
            m, b = np.polyfit(x, y, 1)
            x_range = np.linspace(x.min(), x.max(), 200)
            ax.plot(x_range, m * x_range + b, color=color, linewidth=1.8,
                    label=f"{label}  (n={len(sub):,}, r={r:.2f}, {p_label})")

        ax.set_xlabel("Median household income (USD thousands)")
        ax.set_title(f"NFIP/ACS {year}  —  n = {len(fiar):,} tracts")
        ax.legend(loc="upper right", fontsize=8.5, framealpha=0.85)
        ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"${v:.0f}k"))
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.1f}%"))

    axes[0].set_ylabel("FIAR_mean (mean premium / median household income)")
    fig.suptitle(
        "Tract-level correlation: median household income vs. FIAR_mean, by contents coverage\n"
    f"(B19013 × NFIP, one dot = one Census tract  |  FEMA NRI: {_NRI_VINTAGE})",
        y=1.02,
    )
    fig.tight_layout()
    output_path = fig_path("tract_corr_income_vs_fiar_choi_by_contents.png")
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)

    print(f"Saved: {output_path}")



    # ==========================================================================
    # GROUP 2/5 — SQ1: the static affordability burden (FIAR)
    # ==========================================================================
    # The FIAR distribution, its benchmarks, and the dose-response link.
    # Choi-definition and upper-tail figures are the SQ1 appendix (appendix/sq1).

    # %%
    # =============================================================
    # FIGURE: premium growth vs income growth (indexed, first year = 100)
    # =============================================================
    # CPI-U annual averages, All Urban Consumers, All Items, U.S. city average, not
    # seasonally adjusted (BLS CUUR0000SA0, 1982-84=100), read from the
    # version-controlled reference table data/reference/cpi_u_reference.csv through
    # the same validated loader the SQ1 stages use. core_io.load_cpi_u checks the
    # series ID, rejects a mixed series and fails if a required year is absent.
    #
    # They were hardcoded here until 2026-07-28, and the 2024 value was 314.175 —
    # the JUNE 2024 monthly index, not the annual average 313.689. A published
    # constant copied into a script is a constant that can be wrong in one place
    # only; there is now one copy, with its series ID, geography, seasonal-adjustment
    # status, source URL and retrieval date beside it.
    _CPI_U_PG: dict[int, float] = core_io.load_cpi_u(BASE_DIR, required_years=YEARS)

    _proc_pg = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)

    _pw_prem: dict[int, float] = {}
    _pw_inc:  dict[int, float] = {}

    for _yr in YEARS:
        _df_pg = pd.read_parquet(
            os.path.join(_proc_pg, f"fiar_tract_B19013_{_yr}.parquet"),
            columns=["n_policies", "median_premium", "median_hh_income"],
        )
        _df_pg = _df_pg[
            _df_pg["n_policies"].gt(0)
            & _df_pg["median_premium"].notna()
            & _df_pg["median_hh_income"].notna()
            & _df_pg["median_hh_income"].gt(0)
        ]
        _wts_pg = _df_pg["n_policies"].to_numpy(dtype=float)
        # Use median_premium (matching the cross-year comparison in
        # 09_SQ1_national.py, where it is pw_mean_of_tract_medians:
        # sum(median_premium * n_policies) / sum(n_policies)), so the +real-% annotation
        # is identical to the "Cross-year real-terms premium comparison" block output.
        # Named rather than cited by line number: the old citation pointed into a
        # file that no longer exists, which is how it went stale unnoticed.
        _pw_prem[_yr] = float(np.average(_df_pg["median_premium"],   weights=_wts_pg))
        _pw_inc[_yr]  = float(np.average(_df_pg["median_hh_income"], weights=_wts_pg))

    _yr0 = YEARS[0]
    _yr1 = YEARS[-1]
    _prem_idx = {y: 100.0 * _pw_prem[y] / _pw_prem[_yr0] for y in YEARS}
    _inc_idx  = {y: 100.0 * _pw_inc[y]  / _pw_inc[_yr0]  for y in YEARS}

    # Real-terms premium change (deflate to last year's dollars)
    if len(YEARS) >= 2 and all(y in _CPI_U_PG for y in YEARS):
        _cpi_ref_pg = _CPI_U_PG[_yr1]
        _real_prem0 = _pw_prem[_yr0] * (_cpi_ref_pg / _CPI_U_PG[_yr0])
        _real_prem1 = _pw_prem[_yr1] * (_cpi_ref_pg / _CPI_U_PG[_yr1])
        _real_chg   = 100.0 * (_real_prem1 - _real_prem0) / _real_prem0
    else:
        _real_chg = float("nan")

    _xs_pg = list(YEARS)
    _pv_pg = [_prem_idx[y] for y in YEARS]
    _iv_pg = [_inc_idx[y]  for y in YEARS]

    fig_pg, ax_pg = plt.subplots(figsize=(5.5, 4.2))

    # Shaded gap: premium rises faster than income
    ax_pg.fill_between(_xs_pg, _iv_pg, _pv_pg, alpha=0.13, color="#c0392b", zorder=0)

    # Baseline at 100
    ax_pg.axhline(100, color="gray", lw=0.75, ls="--", alpha=0.55, zorder=1)

    # Indexed series
    ax_pg.plot(_xs_pg, _pv_pg, "o-", color="#c0392b", lw=2.2, ms=7, zorder=3,
               label="Policy-wtd median premium")
    ax_pg.plot(_xs_pg, _iv_pg, "s-", color="#2166ac", lw=2.2, ms=7, zorder=3,
               label="Policy-wtd median household income")

    # End-point value labels (right margin)
    _x_right = _yr1 + 0.06 * (_yr1 - _yr0 + 1)
    ax_pg.text(_x_right, _pv_pg[-1], f"{_pv_pg[-1]:.1f}",
               va="center", ha="left", fontsize=8.5, color="#c0392b", fontweight="bold")
    ax_pg.text(_x_right, _iv_pg[-1], f"{_iv_pg[-1]:.1f}",
               va="center", ha="left", fontsize=8.5, color="#2166ac", fontweight="bold")

    # Gap label in the middle of the shaded area at rightmost year
    if len(YEARS) >= 2:
        _gap_mid = 0.5 * (_pv_pg[-1] + _iv_pg[-1])
        _gap_size = _pv_pg[-1] - _iv_pg[-1]
        ax_pg.annotate(
            "", xy=(_xs_pg[-1], _iv_pg[-1]), xytext=(_xs_pg[-1], _pv_pg[-1]),
            arrowprops=dict(arrowstyle="<->", color="#c0392b", lw=1.1),
        )
        ax_pg.text(_xs_pg[-1] - 0.05 * (_yr1 - _yr0 + 1), _gap_mid,
                   f"gap\n+{_gap_size:.1f} pts",
                   va="center", ha="right", fontsize=7.5, color="#c0392b", style="italic")

    # Real-terms premium change annotation (upper-left box)
    if np.isfinite(_real_chg):
        _sign = "+" if _real_chg >= 0 else ""
        ax_pg.text(
            0.04, 0.97,
            f"{_sign}{_real_chg:.1f}% real-premium change\n"
        f"({_yr0}→{_yr1}, CPI-U deflated)",
            transform=ax_pg.transAxes, ha="left", va="top", fontsize=8, color="#c0392b",
            bbox=dict(boxstyle="round,pad=0.35", facecolor="white",
                      edgecolor="#c0392b", alpha=0.88, lw=0.9),
        )

    ax_pg.set_xlim(_yr0 - 0.35, _yr1 + 0.45)
    ax_pg.set_xticks(YEARS)
    ax_pg.set_xticklabels([str(y) for y in YEARS], fontsize=10)
    ax_pg.set_ylabel("Index  (first year = 100)", fontsize=9)
    ax_pg.set_title(
        "NFIP median premium vs. median household income growth\n"
    "(policy-weighted medians, indexed to first analysis year)",
        fontsize=STYLE_TITLE, pad=6,
    )
    ax_pg.legend(fontsize=8, loc="lower right", framealpha=0.92)
    ax_pg.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.0f}"))
    ax_pg.tick_params(axis="y", labelsize=9)

    fig_pg.tight_layout()
    _pg_path = fig_path("premium_vs_income_growth.png")
    fig_pg.savefig(_pg_path, dpi=150, bbox_inches="tight")
    plt.close(fig_pg)
    print(f"Saved: {_pg_path}")
    print(f"  {_yr0}: premium=${_pw_prem[_yr0]:,.0f}  income=${_pw_inc[_yr0]:,.0f}")
    print(f"  {_yr1}: premium=${_pw_prem[_yr1]:,.0f}  income=${_pw_inc[_yr1]:,.0f}")
    print(f"  Nominal premium index {_yr1}: {_prem_idx[_yr1]:.1f}  income index: {_inc_idx[_yr1]:.1f}")
    if np.isfinite(_real_chg):
        print(f"  Real premium change ({_yr0}->{_yr1}): {_real_chg:+.1f}%")


    # %%
    # =============================================================
    # FIGURE: premium vs income growth, 2016 -> 2024 (CBO base period)
    # =============================================================
    # The same design as premium_vs_income_growth above, over the LONG window: the
    # 2016 endpoint is CBO's published pair, the 2024 endpoint is this project's.
    #
    # WHY THIS EXISTS, AND WHAT IT IS NOT. The 2023->2024 figure shows two years
    # of a divergence; this shows where the divergence had already got to by the
    # time the analysis window opens. It is a CONTEXT figure and it is NOT a
    # like-for-like series: the two endpoints are built by different people from
    # different populations, and the three ways they differ are printed on the
    # figure rather than left for a reader to discover.
    #
    # NO LITERALS. Both 2016 values and all three caveats come from sq1_core,
    # beside the source strings that cite them:
    #   CBO_PREMIUM_PRIMARY_SF_NONCONDO  $450    CBO (2017) p. 19
    #   CBO_INCOME_NFIP_WEIGHTED         $77,300 CBO (2017) p. 21, Table 5
    # Part 1 stopped on this figure because CBO's PER-TRACT income series is
    # documented as derived and unpublishable — that is still true. What Table 5
    # publishes, and what this uses, is the WEIGHTED AGGREGATE.
    #
    # THE IMPORT. This file otherwise depends on no analysis stage (see the
    # core_io note in SETUP). sq1_core is imported here anyway, and deliberately:
    # the alternative is retyping two published constants and three caveat
    # sentences into a figure script, which is exactly the class of duplication
    # the 2026-08-03 legitimacy audit exists to remove. sq1_core is a constants-
    # and-helpers module with no main() and no side effects at import.
    import sq1_core as _sq1c

    _PG16_YEAR = _sq1c.CBO_BENCHMARK_YEAR                 # 2016 (the DATA year)
    _pg16_prem = {_PG16_YEAR: float(_sq1c.CBO_PREMIUM_PRIMARY_SF_NONCONDO),
                  _yr1:       _pw_prem[_yr1]}
    _pg16_inc  = {_PG16_YEAR: float(_sq1c.CBO_INCOME_NFIP_WEIGHTED),
                  _yr1:       _pw_inc[_yr1]}
    _pg16_xs   = [_PG16_YEAR, _yr1]
    _pg16_pv   = [100.0 * _pg16_prem[y] / _pg16_prem[_PG16_YEAR] for y in _pg16_xs]
    _pg16_iv   = [100.0 * _pg16_inc[y]  / _pg16_inc[_PG16_YEAR]  for y in _pg16_xs]

    # Real-terms premium change over the long window, same CPI-U loader and same
    # arithmetic as the short-window figure; 2016 is in the reference table.
    _cpi16 = core_io.load_cpi_u(BASE_DIR, required_years=[_PG16_YEAR, _yr1])
    _real16_0 = _pg16_prem[_PG16_YEAR] * (_cpi16[_yr1] / _cpi16[_PG16_YEAR])
    _real16_1 = _pg16_prem[_yr1]
    _real16_chg = 100.0 * (_real16_1 - _real16_0) / _real16_0

    fig16, ax16 = plt.subplots(figsize=(5.5, 4.2))
    ax16.fill_between(_pg16_xs, _pg16_iv, _pg16_pv, alpha=0.13, color="#c0392b", zorder=0)
    ax16.axhline(100, color="gray", lw=0.75, ls="--", alpha=0.55, zorder=1)
    ax16.plot(_pg16_xs, _pg16_pv, "o-", color="#c0392b", lw=2.2, ms=7, zorder=3,
              label="Median premium")
    ax16.plot(_pg16_xs, _pg16_iv, "s-", color="#2166ac", lw=2.2, ms=7, zorder=3,
              label="Median household income")

    _x16_right = _yr1 + 0.06 * (_yr1 - _PG16_YEAR + 1)
    ax16.text(_x16_right, _pg16_pv[-1], f"{_pg16_pv[-1]:.1f}",
              va="center", ha="left", fontsize=8.5, color="#c0392b", fontweight="bold")
    ax16.text(_x16_right, _pg16_iv[-1], f"{_pg16_iv[-1]:.1f}",
              va="center", ha="left", fontsize=8.5, color="#2166ac", fontweight="bold")

    _gap16 = _pg16_pv[-1] - _pg16_iv[-1]
    ax16.annotate("", xy=(_yr1, _pg16_iv[-1]), xytext=(_yr1, _pg16_pv[-1]),
                  arrowprops=dict(arrowstyle="<->", color="#c0392b", lw=1.1))
    ax16.text(_yr1 - 0.05 * (_yr1 - _PG16_YEAR + 1),
              0.5 * (_pg16_pv[-1] + _pg16_iv[-1]),
              f"gap\n+{_gap16:.0f} pts", va="center", ha="right",
              fontsize=7.5, color="#c0392b", style="italic")

    ax16.text(0.04, 0.97,
              f"{'+' if _real16_chg >= 0 else ''}{_real16_chg:.1f}% real-premium change\n"
              f"({_PG16_YEAR}→{_yr1}, CPI-U deflated)",
              transform=ax16.transAxes, ha="left", va="top", fontsize=8, color="#c0392b",
              bbox=dict(boxstyle="round,pad=0.35", facecolor="white",
                        edgecolor="#c0392b", alpha=0.88, lw=0.9))

    ax16.set_xlim(_PG16_YEAR - 0.5, _yr1 + 0.9)
    ax16.set_xticks(_pg16_xs)
    ax16.set_xticklabels([str(y) for y in _pg16_xs], fontsize=10)
    ax16.set_ylabel(f"Index  ({_PG16_YEAR} = 100)", fontsize=STYLE_AXIS_LABEL)
    ax16.set_title(f"NFIP median premium vs median household income growth, "
                   f"{_PG16_YEAR}→{_yr1}", fontsize=STYLE_TITLE, pad=6)
    ax16.legend(fontsize=STYLE_LEGEND, loc="lower right", framealpha=0.92)
    ax16.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.0f}"))
    ax16.tick_params(axis="y", labelsize=STYLE_TICK)

    # THE MANDATORY DEFINITION FOOTNOTE. Not a "grey footer" of the kind the
    # 2026-08-03 rule removed — those were provenance and method prose available
    # elsewhere. This states the three ways the two endpoints are NOT the same
    # measurement, without which the indexed lines assert a comparability they do
    # not have. Sourced from sq1_core, not typed here.
    _pg16_note = (f"{_PG16_YEAR} endpoint: {_sq1c.CBO_SOURCE_PREMIUMS.split(' (')[0]}; "
                  f"income from {_sq1c.CBO_SOURCE_INCOME_TABLE5.split(' (')[0]}.\n"
                  + "  ·  ".join(_sq1c.CBO_2016_GROWTH_COMPARABILITY))
    fig16.text(0.5, -0.02, _pg16_note, ha="center", va="top",
               fontsize=6.6, color="#555555", wrap=True)

    fig16.tight_layout()
    _pg16_path = fig_path("premium_vs_income_growth_2016_2024.png")
    fig16.savefig(_pg16_path, dpi=150, bbox_inches="tight")
    plt.close(fig16)
    print(f"Saved: {_pg16_path}")
    print(f"  {_PG16_YEAR}: premium=${_pg16_prem[_PG16_YEAR]:,.0f}  "
          f"income=${_pg16_inc[_PG16_YEAR]:,.0f}  (CBO 2017)")
    print(f"  {_yr1}: premium=${_pg16_prem[_yr1]:,.0f}  income=${_pg16_inc[_yr1]:,.0f}")
    print(f"  Index {_yr1}: premium={_pg16_pv[-1]:.1f}  income={_pg16_iv[-1]:.1f}  "
          f"real premium change {_real16_chg:+.1f}%")



    # %%
    # =============================================================
    # FIGURE: H1 headline — policy-weighted FIAR_median distribution vs benchmarks
    # =============================================================
    _yr_h1   = max(YEARS)
    _proc_h1 = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)

    _df_h1   = pd.read_parquet(
        os.path.join(_proc_h1, f"fiar_tract_B19013_{_yr_h1}.parquet"),
        columns=["FIAR_median", "n_policies"],
    )
    _mask_h1  = _df_h1["FIAR_median"].notna() & _df_h1["n_policies"].gt(0)
    _fiar_h1  = _df_h1.loc[_mask_h1, "FIAR_median"].to_numpy(dtype=float) * 100  # → %
    _wts_h1   = _df_h1.loc[_mask_h1, "n_policies"].to_numpy(dtype=float)
    _wts_h1   = _wts_h1 / _wts_h1.sum()

    # Exact percentile values from the canonical SQ1 primary table (09_SQ1_national.py)
    _pct_h1_csv = pd.read_csv(_require_sq1_primary(_SQ1_PCT_CSV))
    _pct_h1_row = _pct_h1_csv[_pct_h1_csv["year"] == _yr_h1].iloc[0]
    _p50_h1 = float(_pct_h1_row["P50"]) * 100
    _p90_h1 = float(_pct_h1_row["P90"]) * 100
    _p95_h1 = float(_pct_h1_row["P95"]) * 100
    # DECLARED SOURCE (legitimacy audit, 2026-08-03). The one result literal in
    # this figure. It is the published pre-reform benchmark, not a project
    # quantity, so it cannot come from an artefact of this pipeline:
    #   CBO (2017), "The National Flood Insurance Program: Financial Soundness
    #   and Affordability", p. 18 — the median of the tract-level ratios, for
    #   policies in effect on 2016-08-31. 0.8% of household income.
    # The same value is held once, canonically, as sq1_core.CBO_BENCHMARK
    # (= 0.008) and is written into 03_benchmark_comparison_{year}.csv's
    # benchmark_value column by 09_SQ1_national. It is repeated here rather than
    # imported because this file deliberately depends on no analysis stage (see
    # the core_io note in SETUP); the assert below is what keeps the repetition
    # honest — it fails the run if the two ever disagree.
    _CBO_H1 = 0.80   # % of household income
    _assert_drawn("h1_fiar_distribution_vs_benchmarks", "CBO 2017 benchmark (%)",
                  _CBO_H1, 100 * float(pd.read_csv(_require_sq1_primary(_SQ1_BENCH_CSV))
                                       .set_index("benchmark_id")
                                       .loc["CBO", "benchmark_value"]),
                  tol=0.005)
    _n_tracts_h1   = int(_mask_h1.sum())
    _n_policies_h1 = int(_df_h1.loc[_mask_h1, "n_policies"].sum())

    # Policy-weighted KDE (Scott bandwidth — reliable for 40k+ tracts)
    _kde_h1 = stats.gaussian_kde(_fiar_h1, weights=_wts_h1, bw_method="scott")
    _x_h1   = np.linspace(0.0, 6.0, 3000)
    _y_h1   = np.clip(_kde_h1(_x_h1), 0, None)
    _ym_h1  = float(_y_h1.max())

    fig_h1, ax_h1 = plt.subplots(figsize=(8.5, 4.5))

    # ── upper-tail shading (>P90) ─────────────────────────────────────────────
    ax_h1.fill_between(
        _x_h1, _y_h1,
        where=(_x_h1 >= _p90_h1),
        color="#c0392b", alpha=0.20, zorder=1,
    )

    # ── density curve ─────────────────────────────────────────────────────────
    ax_h1.plot(_x_h1, _y_h1, color="#1d4e89", lw=2.0, zorder=3)

    # ── vertical reference lines ──────────────────────────────────────────────
    ax_h1.axvline(_CBO_H1,  color="#d35400", lw=2.0, ls="-",  zorder=4)  # solid, orange
    ax_h1.axvline(_p50_h1,  color="#2166ac", lw=1.5, ls="--", zorder=4)  # dashed, blue
    ax_h1.axvline(_p90_h1,  color="#c0392b", lw=1.7, ls="--", zorder=4)  # dashed, red
    ax_h1.axvline(_p95_h1,  color="#7f0000", lw=1.4, ls=":",  zorder=4)  # dotted, dark red

    # ── annotations for the clustered region (CBO ≈ 0.80%, P50 ≈ 0.92%) ──
    # Offset text labels left/right to prevent overlap; thin connectors point to lines.
    _ann_tip = _ym_h1 * 1.02   # arrow tip: just above density peak
    _ann_txt = _ym_h1 * 1.16   # label text: in headroom above the density

    for _xline, _xtext, _col, _lbl, _ha in [
        (_CBO_H1,  _CBO_H1  - 0.30, "#d35400", f"CBO 2017\n{_CBO_H1:.2f}%",   "right"),
        (_p50_h1,  _p50_h1  + 0.30, "#2166ac", f"P50 = {_p50_h1:.2f}%",       "left"),
    ]:
        ax_h1.annotate(
            _lbl,
            xy=(_xline, _ann_tip), xytext=(_xtext, _ann_txt),
            ha=_ha, va="bottom", fontsize=7.5, color=_col, fontweight="bold",
            arrowprops=dict(arrowstyle="-", color=_col, lw=0.9, shrinkA=0, shrinkB=2),
        )

    # ── P90 and P95 labels (right of lines, in the low-density tail) ──────────
    ax_h1.text(_p90_h1 + 0.10, _ym_h1 * 0.58,
               f"P90 = {_p90_h1:.2f}%",
               ha="left", va="center", fontsize=7.5, color="#c0392b", fontweight="bold")
    ax_h1.text(_p95_h1 + 0.10, _ym_h1 * 0.40,
               f"P95 = {_p95_h1:.2f}%",
               ha="left", va="center", fontsize=7.5, color="#7f0000", fontweight="bold")

    # ── italic label inside the shaded upper-tail region ─────────────────────
    # REPOSITIONED (2026-08-03): the label sat at 38% of the curve's own height at
    # its x, which put it ON the density wherever the tail was still thick. It now
    # sits in the clear band above the curve — 0.30 * peak, well over the tail's
    # height at this x and well under the P90/P95 callouts to its left — with a
    # thin leader down to the shaded region so it is still tied to what it names.
    _x_tail = _p90_h1 + 1.6
    _y_tail_curve = float(_kde_h1(np.array([_x_tail]))[0])
    ax_h1.annotate(
        f"upper tail  (> P90 = {_p90_h1:.2f}%)",
        xy=(_x_tail, _y_tail_curve * 0.55), xytext=(_x_tail, _ym_h1 * 0.30),
        ha="center", va="bottom", fontsize=7.5, color="#c0392b",
        style="italic", alpha=0.88,
        arrowprops=dict(arrowstyle="-", color="#c0392b", lw=0.7, alpha=0.6,
                        shrinkA=2, shrinkB=0),
    )

    # ── axes formatting ───────────────────────────────────────────────────────
    ax_h1.set_ylim(0, _ym_h1 * 1.30)
    ax_h1.set_xlim(0.0, 6.0)
    ax_h1.set_xlabel("FIAR", fontsize=STYLE_AXIS_LABEL)
    # "Density", and no ticks. A kernel density's height is in units of
    # probability-per-percentage-point; the numbers on that axis are not a
    # quantity any reader of this thesis has a use for, and printing them invites
    # the reading that a taller curve means "more policies" rather than "more
    # policies PER unit of FIAR". The shape is the message, so only the shape is
    # drawn. (The ticks were already suppressed; the label now says what is left.)
    ax_h1.set_ylabel("Density", fontsize=STYLE_AXIS_LABEL)
    ax_h1.set_title(
        f"Policy-weighted FIAR distribution vs CBO benchmark ({_yr_h1})",
        fontsize=STYLE_TITLE, pad=6,
    )
    ax_h1.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax_h1.xaxis.set_major_locator(mticker.MultipleLocator(1.0))
    ax_h1.xaxis.set_minor_locator(mticker.MultipleLocator(0.5))
    ax_h1.tick_params(axis="x", labelsize=STYLE_TICK, which="both")
    ax_h1.set_yticks([])
    ax_h1.spines[["top", "right", "left"]].set_visible(False)

    # ── comparability note ────────────────────────────────────────────────────
    # The plotted density is FIAR_median and the CBO benchmark is a median-premium
    # construction, so the reference line and the density share a definition. A
    # second, MEAN-premium reference line used to be drawn here too; it was removed
    # on 2026-07-27 together with that comparison's move to the appendix, because a
    # mean-premium value drawn on a median-premium density invites exactly the
    # definition mix-up the caption then had to talk the reader out of.
    #
    # The grey note that said all this ON the image went with the footer rule
    # (2026-08-03). It was a cross-reference and a provenance statement, not a
    # colour key, and provenance is FIGURE_SOURCES' job now.

    fig_h1.tight_layout()
    _h1_path = fig_path("h1_fiar_distribution_vs_benchmarks.png")
    fig_h1.savefig(_h1_path, dpi=150, bbox_inches="tight")
    plt.close(fig_h1)
    print(f"Saved: {_h1_path}")
    print(f"  KDE bw factor (Scott × data-std, in %-units): "
      f"{_kde_h1.factor * float(np.sqrt(np.cov(_fiar_h1, aweights=_wts_h1))):.4f}%")



    # %%
    # =============================================================
    # FIGURE: Benchmark comparison — project analog vs CBO (PRIMARY)
    # =============================================================
    # The compact H1 figure: the CBO benchmark's project analog with its 95%
    # county-block bootstrap interval, against the fixed published benchmark value.
    # Reads ONLY the canonical primary table, so it can never display a robustness
    # estimate as the headline result.
    #
    # The table became one row on 2026-07-27 when the mean-premium literature
    # comparison moved to the appendix (09d_benchmark_appendix.py). The y positions
    # are therefore derived from the table's own row order rather than a hardcoded
    # two-benchmark map, so the figure follows the table instead of assuming it.
    _bc_df = pd.read_csv(_require_sq1_primary(_SQ1_BENCH_CSV))

    fig_bc, ax_bc = plt.subplots(figsize=(7.6, 1.5 + 0.85 * len(_bc_df)))
    _bc_y = {str(_b): float(len(_bc_df) - 1 - _i)
             for _i, _b in enumerate(_bc_df["benchmark_id"])}
    _bc_est_col, _bc_bench_col = "#1d4e89", "#d35400"

    for _, _r in _bc_df.iterrows():
        _y  = _bc_y[str(_r["benchmark_id"])]
        _e  = 100 * float(_r["estimate"])
        _lo = 100 * float(_r["ci_low"])
        _hi = 100 * float(_r["ci_high"])
        _bm = 100 * float(_r["benchmark_value"])
        # ANNOTATION ASSERT (legitimacy audit, 2026-08-03). Three numbers are
        # printed onto this image: the estimate, the benchmark, and the gap
        # between them. The gap is the one that carries the H1 reading, and it is
        # the one that could silently disagree with the table — it is annotated
        # from the table's OWN difference column while the marker positions come
        # from estimate and benchmark_value, so a table whose difference column
        # did not match its own estimate would draw an arrow-and-label pair that
        # contradicted itself. Checked at 0.005 pp, half the last displayed digit.
        _assert_drawn("fiar_benchmark_comparison", "difference (pp)",
                      _e - _bm, float(_r["difference_percentage_points"]),
                      tol=0.005)
        ax_bc.plot([_lo, _hi], [_y, _y], color=_bc_est_col, lw=2.6, solid_capstyle="butt", zorder=3)
        ax_bc.plot([_e], [_y], marker="o", ms=8, color=_bc_est_col, zorder=4)
        ax_bc.plot([_bm], [_y], marker="D", ms=8, color=_bc_bench_col, zorder=4)
        ax_bc.annotate(f"{_e:.2f}%", (_e, _y), textcoords="offset points", xytext=(0, 11),
                       ha="center", fontsize=8, color=_bc_est_col, fontweight="bold")
        ax_bc.annotate(f"{_bm:.2f}%", (_bm, _y), textcoords="offset points", xytext=(0, -17),
                       ha="center", fontsize=8, color=_bc_bench_col, fontweight="bold")
        ax_bc.annotate(f"{float(_r['difference_percentage_points']):+.2f} pp "
                   f"({float(_r['relative_difference_percent']):+.1f}%)",
                       (_hi, _y), textcoords="offset points", xytext=(12, -3),
                       ha="left", va="center", fontsize=7.6, color="#333333")

    _BC_LABELS = {
        "CBO": "CBO 2017\nmedian premium / median income",
    }
    ax_bc.set_yticks([_bc_y[_b] for _b in _bc_df["benchmark_id"]])
    ax_bc.set_yticklabels([_BC_LABELS.get(str(_b), str(_b)) for _b in _bc_df["benchmark_id"]],
                          fontsize=8)
    ax_bc.set_ylim(-0.55, len(_bc_df) - 1 + 0.95)   # headroom for the legend only
    ax_bc.set_xlabel("Flood-insurance affordability ratio (% of household income)", fontsize=9)
    ax_bc.grid(axis="x", color="#e8e8e8", lw=0.6, zorder=0)
    ax_bc.spines[["top", "right", "left"]].set_visible(False)
    ax_bc.legend(handles=[
        _L2D([0], [0], marker="o", color="w", markerfacecolor=_bc_est_col, ms=8,
             label=f"{max(YEARS)} project analog (95% county-block CI)"),
        _L2D([0], [0], marker="D", color="w", markerfacecolor=_bc_bench_col, ms=8,
             label="published benchmark (fixed; no reported uncertainty)"),
    ], fontsize=7.5, loc="upper left", framealpha=0.9, edgecolor="none")
    # WEIGHTING LABEL FOLLOWS THE ARTEFACT. This figure computes nothing: it
    # displays 03_benchmark_comparison_{year}.csv, and the equal weighting is a
    # property of THAT table — 09_SQ1_national aggregates the CBO analog as the
    # equally-weighted median across retained tracts, which is the benchmark-
    # aligned choice under sq1_core.CBO_AGGREGATION_JUSTIFICATION. So the title
    # says "equally weighted" because the artefact is equally weighted, and it
    # switches to policy-weighted with the upstream 09 change (the author's
    # decision (a), a separate SQ1-stage task with its own ledger entry and
    # re-freeze). It must NOT be relabelled here first: a figure that describes a
    # weighting its own source does not use is the exact failure this pass exists
    # to remove.
    fig_bc.suptitle(
        f"{max(YEARS)} tract-median FIAR vs the pre-reform CBO benchmark "
        f"(equally weighted)",
        fontsize=STYLE_TITLE, y=1.05)
    _bc_path = fig_path("fiar_benchmark_comparison.png")
    fig_bc.savefig(_bc_path, dpi=150, bbox_inches="tight")
    plt.close(fig_bc)
    print(f"Saved: {_bc_path}")
    for _, _r in _bc_df.iterrows():
        print(f"  {_r['benchmark_id']:<5} est={100 * float(_r['estimate']):.3f}% "
          f"CI=[{100 * float(_r['ci_low']):.3f}%, {100 * float(_r['ci_high']):.3f}%] "
          f"benchmark={100 * float(_r['benchmark_value']):.2f}% "
          f"-> {_r['h1_verdict_this_benchmark']}")


    # %%
    # =============================================================
    # FIGURE (APPENDIX/ROBUSTNESS): upper-tail concentration — ROB5
    # =============================================================
    # Replaces the former "dispersion ratios by RR2.0 stratum" figure. That figure was
    # driven by 09's balanced-panel dispersion table stratified on the earlier year's
    # share_RR2, an analysis retired in the 2026-07-27 refactor: upper-tail
    # concentration is not part of H1, and the paired balanced-panel comparison now
    # lives in 09b (ROB5).
    #
    # Left: the P90/P50 and P95/P50 LEVELS per year, full cross-section vs the
    # composition-fixed balanced panel. Right: the paired balanced-panel change with
    # its county-block 95% CI and Holm-adjusted p-value. Reads ONLY the canonical
    # robustness output and is labelled an appendix figure, so it can never be
    # mistaken for the primary H1 result.
    _r05_csv = os.path.join(_SQ1_ROBUSTNESS_DIR, "r05_upper_tail_concentration.csv")
    if not os.path.exists(_r05_csv):
        print("  Skipped fiar_upper_tail_concentration figure: run "
          "`python src/09b_SQ1_robustness.py` first (need r05_upper_tail_concentration.csv).")
    else:
        _r05 = pd.read_csv(_r05_csv)
        _ut_ratios = ["P90/P50", "P95/P50"]
        _ut_years  = list(YEARS)
        _ut_kinds  = [("level", "#2166ac", "o"), ("level_balanced_panel", "#c0392b", "s")]

        fig_ut, (ax_ut_l, ax_ut_r) = plt.subplots(
            1, 2, figsize=(9.6, 4.1),
            gridspec_kw={"width_ratios": [2.4, 1.3], "wspace": 0.08}, sharey=True)

        _ut_pos, _ut_lab = [], []
        _slot = 0.0
        for _ratio in _ut_ratios:
            for _yr in _ut_years:
                _ut_pos.append(_slot)
                _ut_lab.append(f"{_ratio}  {_yr}")
                for _kind, _kcol, _kmark in _ut_kinds:
                    _sel = _r05[(_r05["kind"] == _kind) & (_r05["ratio"] == _ratio)
                                & (_r05["year"] == _yr)]
                    if _sel.empty:
                        continue
                    _s = _sel.iloc[0]
                    _off = -0.15 if _kind == "level" else 0.15
                    ax_ut_l.plot([float(_s["ci_low"]), float(_s["ci_high"])],
                                 [_slot + _off] * 2, color=_kcol, lw=2.2,
                                 solid_capstyle="butt", zorder=3)
                    ax_ut_l.plot([float(_s["estimate"])], [_slot + _off], marker=_kmark,
                                 ms=6.5, color=_kcol, zorder=4)
                _slot += 1.0
            _slot += 0.7

        for _i, _ratio in enumerate(_ut_ratios):
            _sel = _r05[(_r05["kind"] == "paired_change") & (_r05["ratio"] == _ratio)]
            if _sel.empty:
                continue
            _s = _sel.iloc[0]
            _base = _ut_pos[_i * len(_ut_years)] + (len(_ut_years) - 1) / 2.0
            _sig = np.isfinite(_s["p_value_holm"]) and float(_s["p_value_holm"]) < 0.05
            _col = "#c0392b" if _sig else "#555555"
            ax_ut_r.plot([float(_s["ci_low"]), float(_s["ci_high"])], [_base] * 2,
                         color=_col, lw=2.2, solid_capstyle="butt", zorder=3)
            ax_ut_r.plot([float(_s["estimate"])], [_base], marker="D", ms=6.5, color=_col, zorder=4)
            ax_ut_r.annotate(f"Holm p = {float(_s['p_value_holm']):.3f}",
                             (float(_s["ci_high"]), _base), textcoords="offset points",
                             xytext=(8, -3), fontsize=7.4, color="#333333")

        ax_ut_r.axvline(0.0, color="#999999", lw=1.0, ls="--", zorder=2)
        ax_ut_l.set_yticks(_ut_pos)
        ax_ut_l.set_yticklabels(_ut_lab, fontsize=8)
        ax_ut_l.set_xlabel("Concentration ratio (level, policy-weighted)", fontsize=9)
        ax_ut_r.set_xlabel(f"Paired change {YEARS[0]} -> {YEARS[-1]}", fontsize=9)
        ax_ut_r.tick_params(axis="y", labelleft=False, length=0)
        for _ax in (ax_ut_l, ax_ut_r):
            _ax.spines[["top", "right", "left"]].set_visible(False)
            _ax.grid(axis="x", color="#e8e8e8", lw=0.6, zorder=0)
        ax_ut_l.legend(handles=[
            _L2D([0], [0], marker="o", color="w", markerfacecolor="#2166ac", ms=7,
                 label="Full cross-section (composition varies)"),
            _L2D([0], [0], marker="s", color="w", markerfacecolor="#c0392b", ms=7,
                 label="Balanced panel (composition fixed)"),
        ], fontsize=7.5, loc="lower right", framealpha=0.9, edgecolor="none")
        fig_ut.suptitle(
            "APPENDIX (robustness, ROB5) - upper-tail concentration of the FIAR distribution\n"
        "P90/P50 and P95/P50 reported separately; each interval is a 95% county-block "
        "bootstrap CI. Not part of H1.",
            fontsize=STYLE_TITLE, y=1.04)
        _ut_path = fig_path("fiar_upper_tail_concentration.png")
        fig_ut.savefig(_ut_path, dpi=150, bbox_inches="tight")
        plt.close(fig_ut)
        print(f"Saved: {_ut_path}")
        for _, _s in _r05[_r05["kind"] == "paired_change"].iterrows():
            print(f"  paired {_s['ratio']}: {float(_s['estimate']):+.4f} "
              f"[{float(_s['ci_low']):+.4f}, {float(_s['ci_high']):+.4f}] "
              f"Holm p={float(_s['p_value_holm']):.4f}")


    # %%
    #############################################################
    # SECTION 4 — FIAR DISTRIBUTION SHIFT & CONCENTRATION
    #############################################################

    # %%
    # =============================================================
    # FIGURE 4: Distribution shift 2023→2024 — policy-weighted ECDF overlay
    # =============================================================
    _proc_ds = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)

    # Load both years: sort by FIAR, build cumulative policy-weight series
    _ecdf_data: dict[int, tuple[np.ndarray, np.ndarray]] = {}
    for _yr_ds in YEARS:
        _df_ds   = pd.read_parquet(
            os.path.join(_proc_ds, f"fiar_tract_B19013_{_yr_ds}.parquet"),
            columns=["FIAR_median", "n_policies"],
        )
        _mask_ds = _df_ds["FIAR_median"].notna() & _df_ds["n_policies"].gt(0)
        _v_ds    = _df_ds.loc[_mask_ds, "FIAR_median"].to_numpy(dtype=float) * 100  # → %
        _w_ds    = _df_ds.loc[_mask_ds, "n_policies"].to_numpy(dtype=float)
        _i_ds    = np.argsort(_v_ds)
        _ecdf_data[_yr_ds] = (_v_ds[_i_ds], np.cumsum(_w_ds[_i_ds]) / _w_ds.sum() * 100)

    # Exact percentile values from CSV (already produced by 09_SQ1_national.py)
    _pct_ds_csv = pd.read_csv(_require_sq1_primary(_SQ1_PCT_CSV))
    _pctiles_ds: dict[int, dict[str, float]] = {}
    for _yr_ds in YEARS:
        _row = _pct_ds_csv[_pct_ds_csv["year"] == _yr_ds].iloc[0]
        _pctiles_ds[_yr_ds] = {k: float(_row[k]) * 100 for k in ("P50", "P90", "P95")}

    _yr0_ds, _yr1_ds = YEARS[0], YEARS[1]
    _dp50_ds = _pctiles_ds[_yr1_ds]["P50"] - _pctiles_ds[_yr0_ds]["P50"]
    _dp90_ds = _pctiles_ds[_yr1_ds]["P90"] - _pctiles_ds[_yr0_ds]["P90"]
    _dp95_ds = _pctiles_ds[_yr1_ds]["P95"] - _pctiles_ds[_yr0_ds]["P95"]

    _col23_ds = year_color(_yr0_ds)
    _col24_ds = year_color(_yr1_ds)

    fig_ds, ax_ds = plt.subplots(figsize=(8.5, 5.2))

    # ── Shading between the two ECDFs (gap caused by rightward shift) ─────────
    _x23_ds, _cw23_ds = _ecdf_data[_yr0_ds]
    _x24_ds, _cw24_ds = _ecdf_data[_yr1_ds]
    _xg = np.linspace(0.0, 5.5, 6000)
    _e23g = np.interp(_xg, _x23_ds, _cw23_ds, left=0.0, right=100.0)
    _e24g = np.interp(_xg, _x24_ds, _cw24_ds, left=0.0, right=100.0)
    ax_ds.fill_between(
        _xg, _e23g, _e24g,
        where=(_e23g >= _e24g),
        color="#f4a460", alpha=0.30, zorder=1,
    )

    # ── ECDF curves ────────────────────────────────────────────────────────────
    ax_ds.plot(_x23_ds, _cw23_ds, color=_col23_ds, lw=2.0, zorder=3,
               label=f"{_yr0_ds}")
    ax_ds.plot(_x24_ds, _cw24_ds, color=_col24_ds, lw=2.0, zorder=3,
               label=f"{_yr1_ds}")

    # ── Horizontal guide lines at 50th / 90th / 95th ─────────────────────────
    for _lvl, _ls in [(50, "--"), (90, ":"), (95, ":")]:
        ax_ds.axhline(_lvl, color="gray", ls=_ls, lw=0.75, alpha=0.55, zorder=2)

    # ── Shift annotations: double-headed arrow + label ────────────────────────
    # Place the text label just to the right of the 2024 marker to avoid overlap.
    for _lvl, _pkey, _dp_ds, _txt_dx, _txt_dy in [
        (50, "P50", _dp50_ds,  0.07,  0.0),
        (90, "P90", _dp90_ds,  0.07,  0.0),
        (95, "P95", _dp95_ds,  0.07, -3.5),   # shift label below to clear the top margin
    ]:
        _x_lo_ds = _pctiles_ds[_yr0_ds][_pkey]
        _x_hi_ds = _pctiles_ds[_yr1_ds][_pkey]
        # tick marks
        for _xv, _col_t in [(_x_lo_ds, _col23_ds), (_x_hi_ds, _col24_ds)]:
            ax_ds.plot([_xv, _xv], [_lvl - 1.2, _lvl + 1.2],
                       color=_col_t, lw=1.3, solid_capstyle="butt", zorder=5)
        # arrow
        ax_ds.annotate(
            "", xy=(_x_hi_ds, _lvl), xytext=(_x_lo_ds, _lvl),
            arrowprops=dict(arrowstyle="<->", color="#444444", lw=0.9, mutation_scale=8),
            zorder=5,
        )
        # label
        ax_ds.text(
            _x_hi_ds + _txt_dx, _lvl + _txt_dy,
            f"{_pkey}: +{_dp_ds:.2f} pp",
            ha="left", va="center", fontsize=7.5, color="#222222",
            bbox=dict(boxstyle="round,pad=0.22", facecolor="white", edgecolor="none", alpha=0.88),
            zorder=6,
        )

    # ── Right-axis percentile labels ──────────────────────────────────────────
    _ax_ds_r = ax_ds.twinx()
    _ax_ds_r.set_ylim(ax_ds.get_ylim())
    _ax_ds_r.set_yticks([50, 90, 95])
    _ax_ds_r.set_yticklabels(["50th", "90th", "95th"], fontsize=8, color="gray")
    _ax_ds_r.tick_params(axis="y", length=0, pad=3)
    _ax_ds_r.spines[["top", "right", "bottom", "left"]].set_visible(False)

    # ── Formatting ────────────────────────────────────────────────────────────
    ax_ds.set_xlim(0.0, 5.5)
    ax_ds.set_ylim(0, 100)
    # "ECDF" and the ratio's definition are both gone from this figure. The plain
    # y-label now says what the curve IS — the share of policies sitting below a
    # given FIAR — which is the whole content of the word ECDF and of the formula
    # that used to occupy the x-axis, in language a reader does not have to be
    # taught first. The percentile arrows and the shaded gap say the rest.
    ax_ds.set_xlabel("FIAR", fontsize=STYLE_AXIS_LABEL)
    ax_ds.set_ylabel("Share of policies below FIAR value", fontsize=STYLE_AXIS_LABEL)
    ax_ds.set_title(
        f"Policy-weighted FIAR distribution, {_yr0_ds} vs. {_yr1_ds}",
        fontsize=STYLE_TITLE, pad=6,
    )
    ax_ds.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax_ds.xaxis.set_major_locator(mticker.MultipleLocator(1.0))
    ax_ds.xaxis.set_minor_locator(mticker.MultipleLocator(0.5))
    ax_ds.tick_params(axis="x", labelsize=STYLE_TICK, which="both")
    ax_ds.tick_params(axis="y", labelsize=STYLE_TICK)
    ax_ds.legend(fontsize=9, framealpha=0.88, edgecolor="none", loc="lower right")
    ax_ds.spines[["top", "right"]].set_visible(False)

    fig_ds.tight_layout()
    _ds_path = fig_path("fiar_distribution_shift_2023_2024.png")
    fig_ds.savefig(_ds_path, dpi=150, bbox_inches="tight")
    plt.close(fig_ds)
    print(f"Saved: {_ds_path}")
    print(f"  P50 shift: {_dp50_ds:+.4f} pp  "
      f"P90 shift: {_dp90_ds:+.4f} pp  "
      f"P95 shift: {_dp95_ds:+.4f} pp")



    # %%
    # =============================================================
    # FIGURE: H1 supplement — Lorenz concentration curve of FIAR burden
    #   Companion to the P90/P50 and P95/P50 dispersion ratios. Those are two
    #   point-ratios; this shows the WHOLE concentration of the policy-weighted
    #   FIAR_median distribution as one Gini number and reads off directly how
    #   much of the total burden the most-burdened tail of policies carries.
    #   Same policy-weighting and same headline year as the H1 distribution figure.
    # =============================================================
    _yr_lz   = max(YEARS)
    _proc_lz = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)

    _df_lz   = pd.read_parquet(
        os.path.join(_proc_lz, f"fiar_tract_B19013_{_yr_lz}.parquet"),
        columns=["FIAR_median", "n_policies"],
    )
    _mask_lz = _df_lz["FIAR_median"].notna() & _df_lz["n_policies"].gt(0)
    _fiar_lz = _df_lz.loc[_mask_lz, "FIAR_median"].to_numpy(dtype=float)
    _wts_lz  = _df_lz.loc[_mask_lz, "n_policies"].to_numpy(dtype=float)

    # Policy-weighted Lorenz coordinates: sort tracts by burden rate (FIAR) ascending,
    # x = cumulative share of policies (least- to most-burdened),
    # y = cumulative share of the total FIAR burden. Units cancel, so working in the
    # raw FIAR fraction (not %) is fine — the curve is scale-free.
    _order_lz = np.argsort(_fiar_lz)
    _f_srt_lz = _fiar_lz[_order_lz]
    _w_srt_lz = _wts_lz[_order_lz]
    _x_lz = np.concatenate([[0.0], np.cumsum(_w_srt_lz)              / _w_srt_lz.sum()])
    _y_lz = np.concatenate([[0.0], np.cumsum(_w_srt_lz * _f_srt_lz) / (_w_srt_lz * _f_srt_lz).sum()])

    # Gini = 1 − 2 × area under the Lorenz curve (trapezoid). np.trapz was removed
    # in numpy 2.x → np.trapezoid.
    _gini_lz = 1.0 - 2.0 * np.trapezoid(_y_lz, _x_lz)

    # Burden share borne by the most-burdened top p of policies (= 1 − Lorenz at 1−p),
    # and by the least-burdened bottom half.
    _burden_top_lz = lambda p: 1.0 - float(np.interp(1.0 - p, _x_lz, _y_lz))
    _top10_lz = _burden_top_lz(0.10)
    _top5_lz  = _burden_top_lz(0.05)
    _bot50_lz = float(np.interp(0.50, _x_lz, _y_lz))

    # Dispersion ratios (for the explicit tie-back annotation)
    _pct_lz_row = (
        pd.read_csv(_require_sq1_primary(_SQ1_PCT_CSV))
          .query("year == @_yr_lz").iloc[0]
    )
    _r90_lz = float(_pct_lz_row["P90"]) / float(_pct_lz_row["P50"])
    _r95_lz = float(_pct_lz_row["P95"]) / float(_pct_lz_row["P50"])

    _n_tracts_lz   = int(_mask_lz.sum())
    _n_policies_lz = int(_w_srt_lz.sum())

    fig_lz, ax_lz = plt.subplots(figsize=(6.6, 6.4))
    ax_lz.set_aspect("equal")

    # ── equality diagonal ─────────────────────────────────────────────────────
    ax_lz.plot([0, 1], [0, 1], color="#8a8a8a", lw=1.3, ls="--", zorder=2)
    ax_lz.text(0.50, 0.535, "line of equal burden  (every policy identical FIAR)",
               rotation=45, rotation_mode="anchor", ha="center", va="center",
               fontsize=7.5, color="#8a8a8a", style="italic")

    # ── Lorenz curve + shaded concentration gap ───────────────────────────────
    ax_lz.fill_between(_x_lz, _y_lz, _x_lz, color="#1d4e89", alpha=0.13, zorder=1)
    ax_lz.plot(_x_lz, _y_lz, color="#1d4e89", lw=2.3, zorder=3)
    ax_lz.annotate(
        f"concentration gap\nGini = {_gini_lz:.2f}",
        xy=(0.30, 0.19), xytext=(0.10, 0.40),
        ha="left", va="center", fontsize=8.5, color="#1d4e89", fontweight="bold",
        arrowprops=dict(arrowstyle="-", color="#1d4e89", lw=0.9, shrinkA=2, shrinkB=2),
    )

    # ── mark the most-burdened top 10% and top 5% of policies ─────────────────
    for _p_lz, _col_lz, _lbl_lz in [
        (0.10, "#c0392b", f"most-burdened 10%\nbear {_top10_lz*100:.0f}% of burden"),
        (0.05, "#7f0000", f"top 5% bear {_top5_lz*100:.0f}%"),
    ]:
        _xv_lz = 1.0 - _p_lz
        _yv_lz = float(np.interp(_xv_lz, _x_lz, _y_lz))
        ax_lz.plot([_xv_lz, _xv_lz], [0, _yv_lz], color=_col_lz, lw=1.1, ls=":", zorder=4)
        ax_lz.scatter([_xv_lz], [_yv_lz], color=_col_lz, s=26, zorder=5)
        ax_lz.annotate(
            _lbl_lz,
            xy=(_xv_lz, _yv_lz), xytext=(_xv_lz - 0.05, _yv_lz + 0.11),
            ha="right", va="bottom", fontsize=7.5, color=_col_lz, fontweight="bold",
            arrowprops=dict(arrowstyle="-", color=_col_lz, lw=0.8, shrinkA=0, shrinkB=3),
        )

    # ── stat callout in the open lower-right triangle ─────────────────────────
    ax_lz.text(
        0.62, 0.075,
        f"Least-burdened 50% of policies\ncarry only {_bot50_lz*100:.0f}% of total burden.\n"
    f"Dispersion:  P90/P50 = {_r90_lz:.2f}\n"
    f"                     P95/P50 = {_r95_lz:.2f}",
        ha="left", va="bottom", fontsize=7.5, color="#333333",
        bbox=dict(boxstyle="round,pad=0.5", fc="#f4f6f9", ec="#c9d3df", lw=0.8),
    )

    # ── axes formatting ───────────────────────────────────────────────────────
    ax_lz.set_xlim(0, 1)
    ax_lz.set_ylim(0, 1)
    ax_lz.set_xlabel("Cumulative share of NFIP policies\n(least- to most-burdened)", fontsize=9.5)
    ax_lz.set_ylabel("Cumulative share of total FIAR burden", fontsize=9.5)
    ax_lz.set_title(
        "Policy-weighted Lorenz curve of FIAR median",
        fontsize=STYLE_TITLE, pad=6,
    )
    ax_lz.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v*100:.0f}%"))
    ax_lz.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v*100:.0f}%"))
    ax_lz.xaxis.set_major_locator(mticker.MultipleLocator(0.25))
    ax_lz.yaxis.set_major_locator(mticker.MultipleLocator(0.25))
    ax_lz.tick_params(labelsize=9)
    ax_lz.spines[["top", "right"]].set_visible(False)

    fig_lz.tight_layout()
    _lz_path = fig_path("h1_fiar_burden_lorenz.png")
    fig_lz.savefig(_lz_path, dpi=150, bbox_inches="tight")
    plt.close(fig_lz)
    print(f"Saved: {_lz_path}")
    print(f"  Gini={_gini_lz:.4f}  top10%={_top10_lz*100:.1f}%  top5%={_top5_lz*100:.1f}%  "
      f"bottom50%={_bot50_lz*100:.1f}%  (P90/P50={_r90_lz:.2f}, P95/P50={_r95_lz:.2f})")


    # %%
    #############################################################
    # FIGURES SQ2 INDICATORS
    #############################################################

    # %%
    # =============================================================
    # FIGURE: NFIP coverage of census tracts within income terciles (pie per tercile)
    # =============================================================
    # For EACH analysis year, every income-valid census tract is placed in a
    # LOW / MEDIUM / HIGH tercile by ACS median household income (B19013; equal tract counts).
    # Within each tercile one pie shows the share of tracts by NFIP coverage:
    #   no policies (gray)         — tract absent from the in-force SFH file
    #   1-10 policies (light blue) — below the MIN_POLICIES_PER_TRACT analysis threshold
    #   >10 policies (dark blue)   — at/above the threshold
    # The two policy buckets share a hue (blue) at different shades; "no policies" is the gap.
    # One figure per year in YEARS: the latest year keeps the original unsuffixed
    # filename (thesis-stable), earlier years get a _{year} suffix.

    _COV_ORDER  = ["No policies", "1-10 policies", ">10 policies"]
    _COV_COLORS = {"No policies": "#bdbdbd", "1-10 policies": "#9ecae1", ">10 policies": "#08519c"}

    for _pie_year in YEARS:
        # median household income per tract (ACS B19013)
        _inc = pd.read_parquet(
            os.path.join(RAW_DIR, f"acs_B19013_{_pie_year}.parquet"),
            columns=["fips11", "median_hh_income"],
        )
        _inc = _inc.dropna(subset=["fips11", "median_hh_income"])
        _inc = _inc[_inc["median_hh_income"] > 0].copy()
        _inc["fips11"] = _inc["fips11"].astype(str).str.zfill(11)

        # in-force single-family NFIP policy count per tract (raw, pre-threshold)
        _nfip_sql = os.path.join(_PROC_DIR, _NFIP_ANALYSIS_FILE).replace("\\", "/")
        _con = duckdb.connect()
        _pc = _con.execute(f"""
        SELECT lpad(CAST(censusTract AS VARCHAR), 11, '0') AS fips11, COUNT(*) AS n_policies
        FROM read_parquet('{_nfip_sql}')
        WHERE {_in_force_sql(_pie_year)}
        GROUP BY censusTract
    """).df()
        _con.close()

        _pie = _inc.merge(_pc, on="fips11", how="left")
        _pie["n_policies"] = _pie["n_policies"].fillna(0).astype(int)

        # income terciles (equal tract counts); rank first so tied incomes never collapse a bin
        _pie["income_tercile"] = pd.qcut(_pie["median_hh_income"].rank(method="first"), 3,
                                         labels=["Low", "Medium", "High"])

        # coverage bucket
        _pie["coverage"] = np.where(_pie["n_policies"] == 0, "No policies",
                           np.where(_pie["n_policies"] <= 10, "1-10 policies", ">10 policies"))

        fig, axes = plt.subplots(1, 3, figsize=(15, 6))
        for ax, terc in zip(axes, ["Low", "Medium", "High"]):
            sub = _pie[_pie["income_tercile"] == terc]
            counts = sub["coverage"].value_counts().reindex(_COV_ORDER, fill_value=0)
            total = int(counts.sum())
            ax.pie(
                counts.to_numpy(dtype=float),
                colors=[_COV_COLORS[c] for c in _COV_ORDER],
                startangle=90, counterclock=False,
                autopct=lambda p: f"{p:.0f}%" if p >= 3 else "",
                pctdistance=0.7,
                wedgeprops=dict(edgecolor="white", linewidth=1.2),
                textprops=dict(fontsize=10, color="#111111", weight="bold"),
            )
            # The tercile WORD carries the tercile colour. These three pies are the
            # only place in the figure where the grouping appears at all — the
            # wedge colours encode coverage, not income — so without this the
            # reader has to hold "left = low" in their head while comparing three
            # identical-looking charts. Colouring the word ties each panel to the
            # same low/medium/high palette every other tercile figure uses.
            ax.set_title(f"{terc} income\n{total:,} tracts", fontsize=STYLE_PANEL,
                         color=TERCILE_COLORS[terc.lower()], fontweight="bold")
            ax.set_aspect("equal")

        # shared legend with counts summed across terciles
        _tot = _pie["coverage"].value_counts().reindex(_COV_ORDER, fill_value=0)
        _handles = [mpatches.Patch(
                        color=_COV_COLORS[c],
                        label=f"{c}  ({int(_tot[c]):,} tracts, {100 * _tot[c] / len(_pie):.0f}%)")
                    for c in _COV_ORDER]
        fig.legend(handles=_handles, loc="lower center", ncol=3, frameon=False, fontsize=9,
                   bbox_to_anchor=(0.5, -0.02))
        fig.suptitle(f"NFIP coverage of census tracts within income terciles ({_pie_year})",
                     fontsize=STYLE_TITLE, y=1.02)
        fig.tight_layout(rect=[0, 0.03, 1, 0.97])
        # The figure NAME is chosen here, at the fig_path() call, rather than via an
        # intermediate variable: the registry check reads the source, and a name that
        # reaches fig_path() through a variable is a name it cannot account for.
        output_path = fig_path("nfip_coverage_by_income_tercile.png"
                               if _pie_year == max(YEARS)
                               else f"nfip_coverage_by_income_tercile_{_pie_year}.png")
        fig.savefig(output_path, dpi=150, bbox_inches="tight")
        plt.close(fig)
        print(f"Saved: {output_path}")



    # ==========================================================================
    # GROUP 3/5 — SQ2: dynamic erosion indicators and the H3 threshold
    # ==========================================================================
    # sq2I_* = the six coverage-erosion indicators; sq2t_* = the Hansen threshold.

    # %%
    # =============================================================
    # FIGURE 1: headline indicators — forest plot with 95% county-clustered
    #           bootstrap confidence intervals
    # =============================================================
    # One row per aggregate indicator (ratio-of-sums, national scope). Point =
    # county-clustered bootstrap point estimate; whiskers = 95% percentile CI
    # (2,000 county-resampled replicates, computed by county_bootstrap() in
    # 08_CER_CDI_DII_Indicators.py). Vertical reference line at zero = "no change".
    # The *_agg / *_ci_lo / *_ci_hi columns are constant across every tract row of
    # dyn_indicators_tract_national.csv (they are the national headline), so we read
    # the first row. All indicators are dimensionless signed relative changes, so a
    # single shared x-axis (percentage points, Y0->Y1) is well defined.

    _IND_PROC = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)
    _ind_row  = pd.read_csv(
        os.path.join(_IND_PROC, "dyn_indicators_tract_national.csv"), nrows=1
    ).iloc[0]
    _n_tracts_ind = len(pd.read_csv(
        os.path.join(_IND_PROC, "dyn_indicators_tract_national.csv"),
        usecols=["geo_key"],
    ))

    # (key, short label, one-line meaning) — top-to-bottom display order.
    _IND_ROWS = [
        ("CER",          "CER",          "Coverage Erosion Rate — share of policies lost"),
        ("CDI",          "CDI",          "Coverage Decline Index — drop in mean $ coverage/policy"),
        ("DII_building", "DII (bldg)",   "Deductible Increase — mean building deductible"),
        ("DII_contents", "DII (cont)",   "Deductible Increase — mean contents deductible"),
        ("DII_combined", "DII (comb)",   "Deductible Increase — mean total deductible"),
        ("CTU",          "CTU",          "Contents Take-Up — drop in share buying contents"),
    ]

    _C_SIG   = "#2166ac"   # CI excludes zero
    _C_NS    = "#9aa7b4"   # CI spans zero
    _C_ZERO  = "#c0392b"   # zero reference line

    fig_fp, ax_fp = plt.subplots(figsize=(9, 5.0))

    _y_fp = list(range(len(_IND_ROWS)))[::-1]  # first indicator at the top
    _xmax_fp = 0.0
    for (key, _lbl, _desc), yy in zip(_IND_ROWS, _y_fp):
        est = float(_ind_row[f"{key}_agg"])   * 100.0
        lo  = float(_ind_row[f"{key}_ci_lo"]) * 100.0
        hi  = float(_ind_row[f"{key}_ci_hi"]) * 100.0
        sig = not (lo <= 0.0 <= hi)
        col = _C_SIG if sig else _C_NS

        ax_fp.plot([lo, hi], [yy, yy], color=col, lw=2.0, solid_capstyle="round", zorder=3)
        # whisker end caps
        for xv in (lo, hi):
            ax_fp.plot([xv, xv], [yy - 0.12, yy + 0.12], color=col, lw=1.4, zorder=3)
        ax_fp.scatter([est], [yy], s=70, color=col, edgecolor="white",
                      linewidth=1.0, zorder=4)

        # numeric annotation on the right margin
        ax_fp.annotate(
            f"{est:+.2f}  [{lo:+.2f}, {hi:+.2f}]",
            xy=(1.0, yy), xycoords=("axes fraction", "data"),
            xytext=(6, 0), textcoords="offset points",
            ha="left", va="center", fontsize=8, color=col,
            fontweight="bold" if sig else "normal", family="monospace",
        )
        _xmax_fp = max(_xmax_fp, abs(lo), abs(hi))

    # symmetric limits around zero with headroom
    _pad_fp = _xmax_fp * 0.18
    ax_fp.set_xlim(-_xmax_fp - _pad_fp, _xmax_fp + _pad_fp)
    ax_fp.axvline(0.0, color=_C_ZERO, lw=1.2, linestyle="--", zorder=2)

    ax_fp.set_yticks(_y_fp)
    ax_fp.set_yticklabels([lbl for _, lbl, _ in _IND_ROWS], fontsize=10, fontweight="bold")
    ax_fp.set_ylim(-0.6, len(_IND_ROWS) - 0.4)

    # lighter one-line descriptions sit just under each short code, left of the axis
    for (_, _, _desc), yy in zip(_IND_ROWS, _y_fp):
        ax_fp.annotate(
            _desc, xy=(0.0, yy), xycoords=("axes fraction", "data"),
            xytext=(0, -11), textcoords="offset points",
            ha="right", va="center", fontsize=7.0, color="#6b7680", style="italic",
        )

    ax_fp.set_xlabel("Signed change Y0→Y1 (percentage points, national ratio-of-sums aggregate)",
                     fontsize=9.5)
    ax_fp.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:+.0f}"))
    ax_fp.tick_params(labelsize=9)
    ax_fp.spines[["top", "right", "left"]].set_visible(False)
    ax_fp.tick_params(axis="y", length=0)

    ax_fp.set_title(
        "Headline erosion indicators, national aggregate\n"
    r"$\it{Point}$ = county-clustered bootstrap estimate  ·  "
    r"$\it{whiskers}$ = 95% CI (2,000 county resamples)  ·  "
    f"{_n_tracts_ind:,} tracts",
        fontsize=STYLE_TITLE, pad=8,
    )

    # legend for the significance colour code
    _leg_fp = [
        mpatches.Patch(color=_C_SIG, label="95% CI excludes zero"),
        mpatches.Patch(color=_C_NS,  label="95% CI spans zero"),
    ]
    ax_fp.legend(handles=_leg_fp, loc="upper left", fontsize=8, frameon=False)

    fig_fp.tight_layout()
    _fp_path = fig_path("sq2I_fig1_headline_indicators_forest.png")
    fig_fp.savefig(_fp_path, dpi=150, bbox_inches="tight")
    plt.close(fig_fp)
    print(f"Saved: {_fp_path}")


    # %%
    # =============================================================
    # FIGURE 2: extensive–intensive decomposition — waterfall (bridge) chart
    # =============================================================
    # Attributes the national aggregate coverage change to its two margins
    # (margin_decomposition() in 08_CER_CDI_DII_Indicators.py, baseline/CER sample
    # that retains exits). Read from the MARGIN_DECOMP row of
    # dyn_distribution_tract_national.csv. Sign convention: + = coverage FELL.
    #   total     = P0*Cbar0 - P1*Cbar1          (net decline)
    #   extensive = (P0 - P1) * Cbar0            (fewer policies)
    #   intensive = P1 * (Cbar0 - Cbar1)         (thinner policies; < 0 here ->
    #                                             surviving policies GREW, offsetting)
    # extensive + intensive == total exactly, so a bridge from 0 -> ext -> net works.

    _dec = pd.read_csv(os.path.join(_IND_PROC, "dyn_distribution_tract_national.csv"))
    _dec = _dec[_dec["indicator"] == "MARGIN_DECOMP"].iloc[0]
    _B = 1e9
    _ext = float(_dec["extensive_component"])    / _B
    _int = float(_dec["intensive_component"])     / _B
    _tot = float(_dec["total_coverage_change"])   / _B
    _ext_sh = float(_dec["extensive_share"])
    _int_sh = float(_dec["intensive_share"])
    _n_dec  = int(_dec["N"])

    # ANNOTATION ASSERT (legitimacy audit, 2026-08-03). This figure prints three
    # dollar totals onto the image and a bridge between them, and the bridge only
    # means anything if extensive + intensive = total in the artefact itself. The
    # bars are drawn from a running sum, so they would form a tidy bridge even for
    # components that do not decompose the total — the picture cannot fail here,
    # only the numbers can, which is why the numbers are what is checked. Rounded
    # to the tenth of a billion the labels actually show.
    _assert_drawn("sq2I_fig2_extensive_intensive_waterfall",
                  "extensive + intensive (bn)", round(_ext, 1) + round(_int, 1),
                  round(_tot, 1), tol=0.05)

    _C_LOSS   = "#c0392b"  # component adds to the decline
    _C_OFFSET = "#27ae60"  # component offsets the decline (negative)
    _C_NET    = "#2166ac"  # net total
    _C_CONN   = "#98a3ad"  # connector lines

    fig_wf2, ax_wf2 = plt.subplots(figsize=(8.5, 6.0))
    _W = 0.62
    _ylim_top = max(_ext, _tot) * 1.18   # bar-label placement keys off this

    # component bars build the bridge; running level after each feeds the connectors
    _components = [
        ("Extensive\n(fewer policies)",   _ext, _ext_sh),
        ("Intensive\n(thinner policies)", _int, _int_sh),
    ]
    _run = 0.0
    _cum = []            # cumulative level AFTER each component (connector heights)
    for _i, (_lbl2, _val2, _sh2) in enumerate(_components):
        _bottom = _run if _val2 >= 0 else _run + _val2
        _height = abs(_val2)
        _col2   = _C_LOSS if _val2 >= 0 else _C_OFFSET
        ax_wf2.bar(_i, _height, bottom=_bottom, width=_W, color=_col2,
                   alpha=0.9, zorder=3)
        _run += _val2
        _cum.append(_run)

        # signed value label ("\$" so matplotlib does not read it as mathtext).
        #
        # DISPLAYED SIGNS ARE FLIPPED (2026-08-03, author's wish). The artefact's
        # convention is "+ = coverage FELL", so extensive read +8.4 and the net
        # read +6.0 — a plus sign on a decline. On the axis label "Change in
        # aggregate NFIP coverage", a reader takes + to mean coverage went UP, and
        # this figure was asking them to hold the opposite. The labels now carry
        # the sign of the CHANGE IN COVERAGE: -8.4 (extensive destroyed coverage),
        # +2.4 (intensive added some back), -6.0 net.
        #
        # DISPLAY ONLY. Nothing about the artefact, the bar geometry, the bridge
        # or the share annotations changes — the flip is a global multiplication by
        # -1 of the three printed numbers, which preserves additivity exactly, and
        # the assert above already fixed extensive + intensive = total against the
        # source. (-8.4) + (+2.4) = (-6.0) reads true; had it not, the brief's
        # instruction was to stop rather than draw arithmetic that reads false.
        # The shares are ratios of same-signed quantities and are sign-invariant,
        # so they are left exactly as the artefact reports them.
        _disp2 = -_val2
        _sign = "+" if _disp2 >= 0 else "−"
        _txt2 = f"{_sign}\\${abs(_disp2):.1f} bn"
        if _height >= 0.12 * _ylim_top:   # tall enough -> value inside (white)
            ax_wf2.text(_i, _bottom + _height / 2, _txt2, ha="center", va="center",
                        fontsize=11.5, color="white", fontweight="bold", zorder=5)
            _sh_y = _bottom + _height + 0.6
        else:                             # short bar -> value above, share higher
            ax_wf2.text(_i, _bottom + _height + 0.6, _txt2, ha="center", va="bottom",
                        fontsize=11.5, color=_col2, fontweight="bold", zorder=5)
            _sh_y = _bottom + _height + 2.6
        ax_wf2.text(_i, _sh_y, f"{_sh2:+.0%} of net", ha="center", va="bottom",
                    fontsize=8, color="#6b7680", zorder=5)

    # net total bar
    _i_net = len(_components)
    ax_wf2.bar(_i_net, _tot, width=_W, color=_C_NET, alpha=0.9, zorder=3)
    ax_wf2.text(_i_net, _tot + 0.6, f"−\\${_tot:.1f} bn", ha="center", va="bottom",
                fontsize=11.5, color=_C_NET, fontweight="bold", zorder=5)
    ax_wf2.text(_i_net, _tot / 2, "net\ndecline", ha="center", va="center",
                fontsize=9, color="white", fontweight="bold", zorder=5)

    # The displayed arithmetic, checked as displayed. The assert near the read
    # fixed the artefact's own additivity; this one fixes what the three LABELS
    # say, after the sign flip, so the flip cannot quietly break the bridge the
    # reader is being asked to follow.
    _assert_drawn("sq2I_fig2_extensive_intensive_waterfall",
                  "displayed extensive + displayed intensive (bn)",
                  round(-_ext, 1) + round(-_int, 1), round(-_tot, 1), tol=0.05)

    # connector lines: end level of bar i -> start level of bar i+1
    _levels = [_cum[0], _cum[1]]  # after extensive, after intensive(==net)
    for _i, _lev in enumerate(_levels):
        ax_wf2.plot([_i + _W / 2, _i + 1 - _W / 2], [_lev, _lev],
                    color=_C_CONN, lw=1.2, linestyle=(0, (4, 3)), zorder=2)

    # baseline at zero
    ax_wf2.axhline(0.0, color="#333333", lw=0.9, zorder=2)

    ax_wf2.set_xticks([0, 1, _i_net])
    ax_wf2.set_xticklabels([_components[0][0], _components[1][0], "Net\ncoverage change"],
                           fontsize=9.5)
    ax_wf2.set_ylim(0, _ylim_top)
    ax_wf2.set_ylabel("Change in aggregate NFIP coverage (USD billions)", fontsize=9.5)
    ax_wf2.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"\\${v:.0f}"))
    ax_wf2.tick_params(labelsize=9)
    ax_wf2.spines[["top", "right"]].set_visible(False)

    # The headline dollar figure stays READ from the artefact rather than typed —
    # the title says "6.0 bn" because _tot says 6.0, and the assert above is what
    # makes that a fact rather than a coincidence.
    ax_wf2.set_title(
        f"Extensive–intensive decomposition of the \\${_tot:.1f} bn "
        f"national coverage decline",
        fontsize=STYLE_TITLE, pad=10,
    )

    fig_wf2.tight_layout()
    _wf2_path = fig_path("sq2I_fig2_extensive_intensive_waterfall.png")
    fig_wf2.savefig(_wf2_path, dpi=150, bbox_inches="tight")
    plt.close(fig_wf2)
    print(f"Saved: {_wf2_path}")


    # %%
    # =============================================================
    # FIGURE 3: cross-tract distribution of the six indicators — ridgeline
    # =============================================================
    # One kernel density per indicator (per-tract values, the non-aggregate columns
    # of dyn_indicators_tract_national.csv) on a common horizontal axis, a shared
    # zero reference line, and each ridge split at zero so the RED area is literally
    # the eroding share (annotated). All six are signed so + = erosion (see
    # INDICATOR_META in 08_CER_CDI_DII_Indicators.py). CER carries a few extreme
    # policy-gain outliers and CTU a point mass at 0; the eroding share is computed
    # on the FULL non-null data, but the density is drawn on values inside the
    # common display window only (so the tails do not flatten the interesting core).

    _R3_ROWS = [
        ("CER",          "CER",        "policies lost"),
        ("CDI",          "CDI",        "coverage $ fell"),
        ("DII_building", "DII (bldg)", "bldg deductible rose"),
        ("DII_contents", "DII (cont)", "cont deductible rose"),
        ("DII_combined", "DII (comb)", "total deductible rose"),
        ("CTU",          "CTU",        "contents take-up fell"),
    ]
    _cols3 = [c for c, _, _ in _R3_ROWS]
    _d3 = pd.read_csv(os.path.join(_IND_PROC, "dyn_indicators_tract_national.csv"),
                      usecols=_cols3)

    _XLO, _XHI = -0.40, 0.40                 # common display window (raw units)
    _xs3 = np.linspace(_XLO, _XHI, 500)
    _SPACING, _SCALE = 1.0, 1.65             # ridge overlap

    _C_ERODE = "#c0392b"   # x > 0  (eroding)
    _C_OK    = "#5b7aa5"   # x <= 0 (not eroding)
    _C_LINE  = "#2f3b47"

    fig3, ax3 = plt.subplots(figsize=(9.5, 6.8))
    _nrow3 = len(_R3_ROWS)
    for _i, (_col, _lbl, _desc) in enumerate(_R3_ROWS):
        _base = (_nrow3 - 1 - _i) * _SPACING
        _full = _d3[_col].dropna().to_numpy(dtype=float)
        _erode_sh = 100.0 * float((_full > 0).mean())          # eroding share on FULL data
        _n3 = _full.size
        _core = _full[(_full >= _XLO) & (_full <= _XHI)]       # filtered for the density only

        _dens = stats.gaussian_kde(_core)(_xs3)
        _yv = _base + _dens / _dens.max() * _SCALE

        _pos = _xs3 > 0
        ax3.fill_between(_xs3, _base, _yv, where=~_pos, color=_C_OK,    alpha=0.55, zorder=2 + _i)
        ax3.fill_between(_xs3, _base, _yv, where=_pos,  color=_C_ERODE, alpha=0.60, zorder=2 + _i)
        ax3.plot(_xs3, _yv, color=_C_LINE, lw=1.0, zorder=2 + _i)
        ax3.hlines(_base, _XLO, _XHI, color="#cfd6dd", lw=0.6, zorder=1)

        # left: indicator short code + description
        ax3.annotate(_lbl, xy=(0.0, _base + 0.06), xycoords=("axes fraction", "data"),
                     xytext=(-8, 0), textcoords="offset points", ha="right", va="bottom",
                     fontsize=10, fontweight="bold", color=_C_LINE)
        ax3.annotate(_desc, xy=(0.0, _base + 0.06), xycoords=("axes fraction", "data"),
                     xytext=(-8, -11), textcoords="offset points", ha="right", va="top",
                     fontsize=7.2, style="italic", color="#6b7680")
        # right: eroding share + n
        ax3.annotate(f"eroding: {_erode_sh:.0f}%", xy=(1.0, _base + 0.06),
                     xycoords=("axes fraction", "data"), xytext=(8, 0),
                     textcoords="offset points", ha="left", va="bottom",
                     fontsize=8.5, fontweight="bold", color=_C_ERODE)
        ax3.annotate(f"n={_n3:,}", xy=(1.0, _base + 0.06), xycoords=("axes fraction", "data"),
                     xytext=(8, -11), textcoords="offset points", ha="left", va="top",
                     fontsize=7.2, color="#6b7680")

    # zero reference line spanning all ridges
    ax3.axvline(0.0, color="#333333", lw=1.1, linestyle="--", zorder=20)

    ax3.set_xlim(_XLO, _XHI)
    ax3.set_ylim(-0.15, (_nrow3 - 1) * _SPACING + _SCALE + 0.15)
    ax3.set_yticks([])
    ax3.set_xlabel("Per-tract indicator value  ·  right of zero = eroding  (all six signed so + = erosion)",
                   fontsize=9.5)
    ax3.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v*100:+.0f}%"))
    ax3.xaxis.set_major_locator(mticker.MultipleLocator(0.1))
    ax3.tick_params(labelsize=9)
    ax3.spines[["top", "right", "left"]].set_visible(False)

    ax3.set_title(
        "Cross-tract distribution of the six erosion indicators",
        fontsize=STYLE_TITLE, pad=8)

    _leg3 = [mpatches.Patch(color=_C_ERODE, alpha=0.60, label="eroding  (value > 0)"),
             mpatches.Patch(color=_C_OK,    alpha=0.55, label="not eroding  (value ≤ 0)")]
    ax3.legend(handles=_leg3, loc="upper left", fontsize=8, frameon=False)

    fig3.tight_layout()
    _p3 = fig_path("sq2I_fig3_indicator_ridgeline.png")
    fig3.savefig(_p3, dpi=150, bbox_inches="tight")
    plt.close(fig3)
    print(f"Saved: {_p3}")


    # %%
    # =============================================================
    # FIGURE 4: geographic distribution of county-level CER — choropleth
    # =============================================================
    # The pipeline carries NO tract geometry (that is why Moran's I in
    # 08_CER_CDI_DII_Indicators.py falls back to a county-block proxy), so this map
    # is drawn at the COUNTY level: CER is re-aggregated to counties as a
    # ratio-of-sums from the tract file's P_y0/P_y1 (identical estimand to CER_agg),
    # and county polygons come from a cached public GeoJSON (Census cartographic
    # boundaries via plotly/datasets; state borders from PublicaMundi). Both are
    # fetched once into data/raw and reused offline thereafter. Diverging RdBu scale
    # centred at 0 (red = erosion), clipped to +/-15% so a handful of extreme
    # policy-GAIN counties do not wash out the map. The whole block is wrapped so an
    # offline run without the cache simply skips this one figure.
    try:
        import json as _json, ssl as _ssl, urllib.request as _urlreq
        from matplotlib.collections import PatchCollection as _PatchCollection
        from matplotlib.colors import TwoSlopeNorm as _TwoSlopeNorm

        _CTY_GJ = os.path.join(RAW_DIR, "geojson-counties-fips.json")
        _ST_GJ  = os.path.join(RAW_DIR, "us-states.geojson")
        _NONCONTIG = ("02", "15", "60", "66", "69", "72", "78")  # AK, HI, US territories

        def _fetch_gj(url, path):
            if not os.path.exists(path):
                with _urlreq.urlopen(url, timeout=30, context=_ssl.create_default_context()) as _r:
                    open(path, "wb").write(_r.read())
        _fetch_gj("https://raw.githubusercontent.com/plotly/datasets/master/geojson-counties-fips.json", _CTY_GJ)
        _fetch_gj("https://raw.githubusercontent.com/PublicaMundi/MappingAPI/master/data/geojson/us-states.json", _ST_GJ)

        # ---- Albers equal-area conic projection (contiguous USA) ----
        def _albers(lon, lat):
            lon = np.asarray(lon, float); lat = np.asarray(lat, float)
            _p1, _p2, _p0, _l0 = np.radians([29.5, 45.5, 23.0, -96.0])
            _phi = np.radians(lat); _lam = np.radians(lon)
            _n = (np.sin(_p1) + np.sin(_p2)) / 2.0
            _C = np.cos(_p1) ** 2 + 2 * _n * np.sin(_p1)
            _rho0 = np.sqrt(_C - 2 * _n * np.sin(_p0)) / _n
            _rho = np.sqrt(np.clip(_C - 2 * _n * np.sin(_phi), 0, None)) / _n
            _theta = _n * (_lam - _l0)
            return _rho * np.sin(_theta), _rho0 - _rho * np.cos(_theta)

        def _exterior_rings(geom):
            _t = geom["type"]; _cs = geom["coordinates"]
            if _t == "Polygon":
                return [_cs[0]]
            if _t == "MultiPolygon":
                return [poly[0] for poly in _cs]
            return []

        # ---- county CER = ratio-of-sums of the tract policy counts ----
        _dm = pd.read_csv(os.path.join(_IND_PROC, "dyn_indicators_tract_national.csv"),
                          usecols=["geo_key", "P_y0", "P_y1"], dtype={"geo_key": str})
        _dm["geo_key"] = _dm["geo_key"].str.zfill(11)
        _dm["cty"] = _dm["geo_key"].str[:5]
        _gc = _dm.groupby("cty").agg(P0=("P_y0", "sum"), P1=("P_y1", "sum"))
        _gc = _gc[_gc["P0"] > 0]
        _cer_map = ((_gc["P0"] - _gc["P1"]) / _gc["P0"]).to_dict()
        _nat_cer = float((_gc["P0"].sum() - _gc["P1"].sum()) / _gc["P0"].sum())

        _LIM4 = 0.15
        _norm4 = _TwoSlopeNorm(vmin=-_LIM4, vcenter=0.0, vmax=_LIM4)
        _cmap4 = plt.cm.RdBu_r.copy(); _cmap4.set_bad("#e9e9e9")

        _cgj = _json.load(open(_CTY_GJ, encoding="utf-8"))
        _patches4, _vals4, _n_shaded4 = [], [], 0
        for _ft in _cgj["features"]:
            _fips = str(_ft["id"]).zfill(5)
            if _fips[:2] in _NONCONTIG:
                continue
            _v4 = _cer_map.get(_fips, np.nan)
            if np.isfinite(_v4):
                _n_shaded4 += 1
            for _ring in _exterior_rings(_ft["geometry"]):
                _xx, _yy = _albers([c[0] for c in _ring], [c[1] for c in _ring])
                _patches4.append(mpatches.Polygon(np.column_stack([_xx, _yy]), closed=True))
                _vals4.append(_v4)

        fig4, ax4 = plt.subplots(figsize=(11, 7))
        _pc4 = _PatchCollection(_patches4, cmap=_cmap4, norm=_norm4,
                                edgecolor="white", linewidth=0.08)
        _pc4.set_array(np.array(_vals4, dtype=float))
        ax4.add_collection(_pc4)

        # state borders on top
        _sgj = _json.load(open(_ST_GJ, encoding="utf-8"))
        _skip_states = {"Alaska", "Hawaii", "Puerto Rico"}
        for _ft in _sgj["features"]:
            if _ft["properties"].get("name") in _skip_states:
                continue
            for _ring in _exterior_rings(_ft["geometry"]):
                _xx, _yy = _albers([c[0] for c in _ring], [c[1] for c in _ring])
                ax4.plot(_xx, _yy, color="#4a5560", lw=0.5, zorder=5)

        ax4.autoscale_view(); ax4.set_aspect("equal"); ax4.axis("off")

        _cb4 = fig4.colorbar(_pc4, ax=ax4, orientation="vertical", fraction=0.028,
                             pad=0.01, extend="both", shrink=0.72)
        _cb4.set_label("County CER — net share of policies lost, Y0→Y1\n(+ = erosion)", fontsize=9)
        _cb4.set_ticks([-_LIM4, -_LIM4 / 2, 0, _LIM4 / 2, _LIM4])
        _cb4.ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v*100:+.0f}%"))

        ax4.set_title(
            "Geographic distribution of county-level Coverage Erosion Rate (CER)",
            fontsize=STYLE_TITLE, pad=10)
        ax4.text(0.5, -0.02,
                 "Grey = no NFIP single-family sample in county.  "
             "Red counties shed policies; blue counties grew.",
                 transform=ax4.transAxes, ha="center", va="top", fontsize=8, color="#555555")

        fig4.tight_layout()
        _p4 = fig_path("sq2I_fig4_cer_choropleth_county.png")
        fig4.savefig(_p4, dpi=170, bbox_inches="tight")
        plt.close(fig4)
        print(f"Saved: {_p4}")
    except Exception as _e4:  # offline / no cache -> skip this one figure, keep the rest
        print(f"Skipped Figure 4 (county CER choropleth): {type(_e4).__name__}: {_e4}")


    # %%
    # =============================================================
    # FIGURE 4b: census-tract map of the NET NFIP policy-count change, 2023 -> 2024
    # =============================================================
    # Tract-level companion to the county CER choropleth above, but showing the raw
    # NET CHANGE in the number of single-family NFIP policies (P_y1 - P_y0), not the
    # CER ratio. Each polygon is one census tract; the diverging RdYlGn scale is
    # centred at zero -- tracts that SHED policies shade red (deeper red = larger
    # decline), tracts that GAINED policies shade green (deeper green = larger gain),
    # and tracts with no net change sit at the yellow midpoint. Grey = no NFIP
    # single-family sample in the tract. Policy counts come from
    # dyn_indicators_tract_national.csv (P_y0 = 2023, P_y1 = 2024), the same source
    # the county map aggregates. Tract polygons come from the Census 2020
    # cartographic-boundary shapefile (cb_2020_us_tract_500k); reading it needs pyshp,
    # so the whole block is wrapped and skips cleanly offline / without pyshp.
    try:
        import shapefile as _pyshp_pc
        from matplotlib.colors import TwoSlopeNorm as _TwoSlopeNorm_pc

        # This block carried its own copy of the shapefile downloader, because it
        # runs before SECTION 8 used to define one. Both copies are gone as of
        # 2026-08-03: the helper is _ensure_census_shp in SETUP, above main().
        _NONCONTIG_pc = _NONCONTIG_FIPS

        # net policy-count change per tract: P_y1 (2024) - P_y0 (2023)
        _dpc = pd.read_csv(os.path.join(_IND_PROC, "dyn_indicators_tract_national.csv"),
                           usecols=["geo_key", "P_y0", "P_y1"], dtype={"geo_key": str})
        _dpc["geo_key"] = _dpc["geo_key"].str.zfill(11)
        _dpc["net_change"] = _dpc["P_y1"] - _dpc["P_y0"]
        _chg_map = dict(zip(_dpc["geo_key"], _dpc["net_change"]))
        _nat_p0 = float(_dpc["P_y0"].sum()); _nat_p1 = float(_dpc["P_y1"].sum())
        _nat_net = _nat_p1 - _nat_p0

        _sf_pc = _pyshp_pc.Reader(_ensure_census_shp("cb_2020_us_tract_500k", "us_tracts"))
        _gi_pc = [f[0] for f in _sf_pc.fields[1:]].index("GEOID")

        _polys_pc, _vals_pc, _nd_pc = [], [], 0
        for _shp, _rec in zip(_sf_pc.iterShapes(), _sf_pc.iterRecords()):
            if _shp is None or _rec is None:
                continue
            _g = str(_rec[_gi_pc]).zfill(11)
            if _g[:2] in _NONCONTIG_pc:                 # AK/HI/territories: outside the CONUS window
                continue
            _v = _chg_map.get(_g, np.nan)
            if np.isfinite(_v):
                _nd_pc += 1
            _pts = _shp.points; _parts = list(_shp.parts) + [len(_pts)]
            for _i in range(len(_parts) - 1):
                _ring = _pts[_parts[_i]:_parts[_i + 1]]
                if len(_ring) >= 3:
                    _polys_pc.append(np.asarray(_ring, dtype=float))
                    _vals_pc.append(_v)

        # symmetric diverging scale centred at 0, clipped to the 98th pctl of |change|
        # so a handful of high-turnover tracts don't wash out the national pattern
        _finite_chg = _dpc["net_change"].to_numpy(float)
        _finite_chg = _finite_chg[np.isfinite(_finite_chg)]
        _LIM_pc = float(np.nanpercentile(np.abs(_finite_chg), 98)) or 1.0
        _cmap_pc = plt.get_cmap("RdYlGn").copy()        # low->red (decline), high->green (growth)
        _cmap_pc.set_bad("#e9e9e9")                     # tracts with no NFIP single-family sample
        _norm_pc = _TwoSlopeNorm_pc(vmin=-_LIM_pc, vcenter=0.0, vmax=_LIM_pc)

        fig_pc, ax_pc = plt.subplots(figsize=(14, 8))
        _pc_pc = PolyCollection(_polys_pc, array=np.ma.masked_invalid(_vals_pc),
                                cmap=_cmap_pc, norm=_norm_pc, edgecolors="none")
        ax_pc.add_collection(_pc_pc)

        # state outlines for orientation (same source as the other tract maps)
        try:
            with open(os.path.join(RAW_DIR, "us-states.geojson")) as _fh_pc:
                _states_geo_pc = json.load(_fh_pc)
            for _feat in _states_geo_pc["features"]:
                for _ring in _geojson_rings(_feat["geometry"]):
                    ax_pc.plot(_ring[:, 0], _ring[:, 1], color="#4d4d4d", lw=0.4, zorder=3)
        except (FileNotFoundError, KeyError, ValueError):
            pass

        ax_pc.set_xlim(*_CONUS_LON); ax_pc.set_ylim(*_CONUS_LAT)
        ax_pc.set_aspect(1.0 / np.cos(np.deg2rad(np.mean(_CONUS_LAT))))   # ~conic aspect for CONUS
        ax_pc.axis("off")
        # "CONUS" is dropped from the title: the window is what it is, the
        # exclusion is a mapping constraint rather than a finding, and a title
        # should name the quantity.
        ax_pc.set_title(f"Net policy count change by census tract "
                        f"({min(YEARS)}→{max(YEARS)})",
                        fontsize=STYLE_TITLE, pad=12)
        _cb_pc = fig_pc.colorbar(_pc_pc, ax=ax_pc, fraction=0.026, pad=0.01,
                                 extend="both" if _finite_chg.size and
                                 (_finite_chg.max() > _LIM_pc or _finite_chg.min() < -_LIM_pc)
                                 else "neither")
        _cb_pc.set_label("Net policy-count change, 2023 → 2024  (green = growth, red = decline)",
                         fontsize=10)
        _cb_pc.set_ticks([-_LIM_pc, -_LIM_pc / 2, 0, _LIM_pc / 2, _LIM_pc])
        _cb_pc.ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:+.0f}"))
        # Semantic colour key only (footer rule, 2026-08-03). The definition, the
        # scale clip and the national net change that shared this line were
        # provenance and method; the national net change is still printed to the
        # console below, and the definition is in FIGURE_SOURCES.
        fig_pc.text(0.5, 0.045, "Grey = no NFIP single-family sample in tract.",
                    ha="center", va="bottom", fontsize=STYLE_ANNOT, color="#555555")
        _pc_path = fig_path("sq2I_fig4b_policy_net_change_tract_map.png")
        fig_pc.savefig(_pc_path, dpi=170, bbox_inches="tight")
        plt.close(fig_pc)
        print(f"Saved: {_pc_path}  ({_nd_pc:,} tracts with data, national net {_nat_net:+,.0f})")
    except Exception as _e_pc:  # offline / no pyshp / no cache -> skip this one figure, keep the rest
        print(f"Skipped Figure 4b (tract policy-change map): {type(_e_pc).__name__}: {_e_pc}")


    # %%
    # =============================================================
    # FIGURE 5: coverage-erosion indicators across income terciles — grouped bars
    # =============================================================
    # Six indicator groups on the x-axis, three bars each (low/medium/high county
    # income tercile) with 95% CI whiskers and a zero baseline. Source: Step I3 of
    # 08_CER_CDI_DII_Indicators.py -> dyn_income_group_national.csv, which carries
    # each group's pooled ratio-of-sums aggregate + state-cluster bootstrap CI, plus
    # the low-vs-high Mann-Whitney Holm-adjusted p (mwu_p_holm) used for the stars.
    # The affordability gradient: low-income bars stand tallest on the deductible
    # (DII_*) and take-up (CTU) margins, while CDI inverts (low-income surviving
    # policies' coverage grew most) -- the visual anchor for the survivorship
    # reading and the bridge to the FIAR analysis in 09/10.

    _ig = pd.read_csv(os.path.join(_IND_PROC, "dyn_income_group_national.csv"))

    _IND5 = [("CER", "CER"), ("CDI", "CDI"), ("DII_building", "DII (bldg)"),
             ("DII_contents", "DII (cont)"), ("DII_combined", "DII (comb)"), ("CTU", "CTU")]
    # AUDIT FIX (step 2.0 finding, applied here). The $75k / $106k band edges used
    # to be typed into these legend labels. They are the canonical income-tercile
    # CUT POINTS and the artefact carries them per group in income_lo/income_hi, so
    # the typed version would have kept reading "$75-106k" through a tercile recut.
    # They are read from the artefact now, and the palette is the repo-wide
    # TERCILE_COLORS rather than the three blues this figure used to pick alone —
    # the shade ramp said "more/less" where the variable is a category.
    _CUT_LO5 = float(_ig.loc[_ig["group"] == "medium", "income_lo"].iloc[0])
    _CUT_HI5 = float(_ig.loc[_ig["group"] == "high",   "income_lo"].iloc[0])
    _GROUPS5 = [
        ("low",    f"Low income  (≤ ${_CUT_LO5/1000:,.0f}k)",                   TERCILE_COLORS["low"]),
        ("medium", f"Medium  (${_CUT_LO5/1000:,.0f}–{_CUT_HI5/1000:,.0f}k)",    TERCILE_COLORS["medium"]),
        ("high",   f"High  (> ${_CUT_HI5/1000:,.0f}k)",                         TERCILE_COLORS["high"]),
    ]

    def _stars5(p):
        if not np.isfinite(p):
            return ""
        return "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else ""

    for _v5 in _SQ2I_TERCILE_VARIANTS:
        _ind5 = _v5["indicators"]

        fig5, ax5 = plt.subplots(figsize=_v5["figsize"])
        _W5 = 0.26
        _xc5 = np.arange(len(_ind5))

        for _gi, (_gkey, _glbl, _gcol) in enumerate(_GROUPS5):
            _off = (_gi - 1) * _W5
            _est, _lo, _hi = [], [], []
            for _col, _ in _ind5:
                _row = _ig[(_ig["indicator"] == _col) & (_ig["group"] == _gkey)].iloc[0]
                _est.append(_row["pooled_aggregate"] * 100)
                _lo.append(_row["agg_ci_lo"] * 100)
                _hi.append(_row["agg_ci_hi"] * 100)
            _est = np.array(_est)
            _yerr = np.vstack([_est - np.array(_lo), np.array(_hi) - _est])
            ax5.bar(_xc5 + _off, _est, width=_W5, color=_gcol, edgecolor="white",
                    linewidth=0.5, label=_glbl, zorder=3)
            ax5.errorbar(_xc5 + _off, _est, yerr=_yerr, fmt="none", ecolor="#33383d",
                         elinewidth=0.9, capsize=2.5, capthick=0.9, zorder=4)

        ax5.axhline(0.0, color="#333333", lw=1.0, zorder=2)

        # low-vs-high significance stars, local to each group and sign-aware.
        # The y-limits span THIS VARIANT'S indicators only: scanning all of _ig would
        # let CTU and the DII sub-margins stretch fig5b's axis around bars it does
        # not draw, leaving the three it does draw squashed into a corner.
        _drawn5 = _ig[_ig["indicator"].isin([c for c, _ in _ind5])
                      & _ig["group"].isin(["low", "medium", "high"])]
        _data_hi5 = _drawn5["agg_ci_hi"].max() * 100
        _data_lo5 = _drawn5["agg_ci_lo"].min() * 100
        for _xi, (_col, _) in enumerate(_ind5):
            _sub5 = _ig[(_ig["indicator"] == _col) & (_ig["group"].isin(["low", "medium", "high"]))]
            _gtop = _sub5["agg_ci_hi"].max() * 100
            _gbot = _sub5["agg_ci_lo"].min() * 100
            _mwu5 = _ig[(_ig["indicator"] == _col) & (_ig["group"] == "low_vs_high_MWU")]
            _s5 = _stars5(float(_mwu5["mwu_p_holm"].iloc[0])) if len(_mwu5) else ""
            if not _s5:
                continue
            if abs(_gtop) >= abs(_gbot):     # bars mostly above zero -> annotate on top
                ax5.text(_xi, _gtop + 0.22, _s5, ha="center", va="bottom", fontsize=13,
                         color="#b2182b", fontweight="bold")
                ax5.text(_xi, _gtop + 0.78, "low vs high", ha="center", va="bottom",
                         fontsize=6.8, color="#8a8f96")
            else:                            # bars mostly below zero -> annotate underneath
                ax5.text(_xi, _gbot - 0.22, _s5, ha="center", va="top", fontsize=13,
                         color="#b2182b", fontweight="bold")
                ax5.text(_xi, _gbot - 0.78, "low vs high", ha="center", va="top",
                         fontsize=6.8, color="#8a8f96")

        ax5.set_xticks(_xc5)
        ax5.set_xticklabels([lbl for _, lbl in _ind5], fontsize=10, fontweight="bold")
        ax5.set_ylabel("Group aggregate indicator (percentage points, Y0→Y1)\n+ = erosion",
                       fontsize=9.5)
        ax5.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:+.0f}%"))
        ax5.set_ylim(_data_lo5 - 1.3, _data_hi5 + 0.7)
        ax5.grid(axis="y", color="#e6e9ec", lw=0.7, zorder=0)
        ax5.spines[["top", "right"]].set_visible(False)
        ax5.tick_params(labelsize=9)

        # "Census tract", not "County". The tercile is assigned to each TRACT from its own
        # ACS B19013 median household income against the canonical national cut points —
        # 61% of sampled counties hold tracts in more than one tercile, so a county has no
        # single tercile to be in. The old label named the wrong geography.
        ax5.legend(title="Census tract income tercile", fontsize=8.5, title_fontsize=9,
                   loc="upper right", frameon=True, framealpha=0.9)

        ax5.set_title(_v5["title"], fontsize=STYLE_TITLE, pad=10)

        # TWO GEOGRAPHIES, both named. The grouping is per tract; the inference is per
        # county. The figure used to state neither, which is how the title came to claim
        # county terciles: with no note, the CI's clustering was the only geography a
        # reader could infer, and it is not the one the bars are grouped by.
        fig5.text(
            0.5, 0.005,
            "Terciles are assigned per CENSUS TRACT (ACS B19013 median household income, "
            "canonical national cut points).  Whiskers = 95% county-cluster bootstrap CI; "
            "***/**/* = low-vs-high Mann-Whitney with the COUNTY as unit of observation "
            "(Holm-adjusted across the six indicators of the full panel, whether or not "
            "all six are drawn here).",
            ha="center", va="bottom", fontsize=STYLE_ANNOT - 0.5, color="#6b7178",
            wrap=True)

        fig5.tight_layout(rect=[0, 0.055, 1, 1])
        _p5 = fig_path(f'{_v5["name"]}.png')
        fig5.savefig(_p5, dpi=150, bbox_inches="tight")
        plt.close(fig5)
        print(f"Saved: {_p5}")


    # %%
    # =============================================================
    # FIGURE: national coverage-erosion rates, CER / CDI / DII (combined)
    # =============================================================
    # The national twin of the tercile figure above, restricted to the three headline
    # margins: same quantity (a signed relative change in percentage points, + = erosion),
    # same bar-plus-95%-CI grammar, same zero baseline — but ONE bar per indicator
    # instead of three, because there is no tercile dimension to split on.
    #
    # SOURCE DIFFERS FROM THE TERCILE FIGURE, and it has to. dyn_income_group_national.csv
    # carries only the low/medium/high/low_vs_high_MWU rows — there is no pooled "ALL"
    # group in it — so the national aggregate comes from the *_agg / *_ci_lo / *_ci_hi
    # columns of dyn_indicators_tract_national.csv, which are constant across every tract
    # row (they ARE the national headline) and carry the 2,000-replicate county-clustered
    # bootstrap CI. Same numbers the appendix forest plot (sq2I_fig1) reads; this is the
    # three-margin chapter cut of them, drawn as bars to match its tercile twin.
    #
    # The low-vs-high significance stars are GONE, not merely unfilled: they tested a
    # contrast between terciles, and with no terciles on the axis there is nothing to
    # test. What replaces them is the honest reading of each interval on its own — CER's
    # CI spans zero, so its bar is drawn hollow and flagged. Colour is the shared
    # MARGIN_COLORS, so CER is the same navy here as in every sq2t threshold figure.

    _NR_IND = [
        ("CER",          "CER",  "CER",        "extensive margin\npolicies lost"),
        ("CDI",          "CDI",  "CDI",        "intensive margin\ncoverage per policy"),
        ("DII_combined", "DII",  "DII (comb)", "intensive margin\ndeductible per policy"),
    ]

    _fnr, _axnr = plt.subplots(figsize=(8.6, 6.0))
    _nr_x = np.arange(len(_NR_IND))

    for _xi, (_col, _short, _lbl, _mean) in enumerate(_NR_IND):
        _e = float(_ind_row[f"{_col}_agg"])    * 100.0
        _l = float(_ind_row[f"{_col}_ci_lo"])  * 100.0
        _h = float(_ind_row[f"{_col}_ci_hi"])  * 100.0
        _spans0 = (_l <= 0.0 <= _h)

        _assert_drawn("sq2I_national_rates_cer_cdi_dii", f"{_col} aggregate (pp)",
                      _e, float(_ind_row[f"{_col}_agg"]) * 100.0, tol=0.005)

        # A bar whose interval covers zero is drawn hollow: filled, it asserts a
        # direction the CI does not support. CER is that bar.
        _axnr.bar(_xi, _e, width=0.54,
                  color=("white" if _spans0 else MARGIN_COLORS[_short]),
                  edgecolor=MARGIN_COLORS[_short],
                  linewidth=(2.0 if _spans0 else 0.5),
                  hatch=("///" if _spans0 else None), zorder=3)
        _axnr.errorbar(_xi, _e, yerr=[[_e - _l], [_h - _e]], fmt="none",
                       ecolor="#33383d", elinewidth=1.1, capsize=4.5, capthick=1.1,
                       zorder=4)

        # Value + interval, parked clear of the whisker on the bar's own side of zero.
        _up = _e >= 0.0
        _axnr.text(_xi, (_h + 0.10) if _up else (_l - 0.10),
                   f"{_e:+.2f}%\n[{_l:+.2f}, {_h:+.2f}]",
                   ha="center", va=("bottom" if _up else "top"),
                   fontsize=STYLE_ANNOT, fontweight="bold", linespacing=1.3,
                   color=MARGIN_COLORS[_short])
        if _spans0:
            _axnr.text(_xi, (_l - 0.10) if _up else (_h + 0.10), "CI spans 0",
                       ha="center", va=("top" if _up else "bottom"),
                       fontsize=STYLE_ANNOT - 0.8, style="italic", color="#8a8f96")

    _axnr.axhline(0.0, color="#333333", lw=1.0, zorder=2)

    _nr_lo = min(float(_ind_row[f"{c}_ci_lo"]) for c, _, _, _ in _NR_IND) * 100.0
    _nr_hi = max(float(_ind_row[f"{c}_ci_hi"]) for c, _, _, _ in _NR_IND) * 100.0
    _axnr.set_ylim(_nr_lo - 1.0, _nr_hi + 1.3)

    # Tick = the margin's NAME, bold and in its own colour. The one-line meaning goes
    # underneath as separate grey text rather than a second tick line: as part of the
    # tick it inherited the bold coloured style, and three bold descriptors at tick
    # size ran into each other.
    _axnr.set_xticks(_nr_x)
    _axnr.set_xticklabels([_lbl for _, _, _lbl, _ in _NR_IND], fontsize=10.5)
    for _tick, (_, _short, _, _) in zip(_axnr.get_xticklabels(), _NR_IND):
        _tick.set_color(MARGIN_COLORS[_short])
        _tick.set_fontweight("bold")
    for _xi, (_, _, _, _mean) in enumerate(_NR_IND):
        _axnr.text(_xi, -0.075, _mean, transform=_axnr.get_xaxis_transform(),
                   ha="center", va="top", fontsize=STYLE_ANNOT - 0.5,
                   color="#8a8f96", linespacing=1.3)
    _axnr.set_xlim(-0.7, len(_NR_IND) - 0.3)
    _axnr.set_ylabel("National aggregate indicator (percentage points, Y0→Y1)\n+ = erosion",
                     fontsize=STYLE_AXIS_LABEL)
    _axnr.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:+.0f}%"))
    _axnr.grid(axis="y", color="#e6e9ec", lw=0.7, zorder=0)
    _axnr.spines[["top", "right"]].set_visible(False)
    _axnr.tick_params(axis="y", labelsize=STYLE_TICK)

    _fnr.suptitle("National coverage erosion indicators",
                  fontsize=STYLE_TITLE, y=0.985)
    _fnr.text(0.5, 0.932,
              "Ratio-of-sums aggregates over census tracts  ·  "
              "whiskers = 95% county-clustered bootstrap CI",
              ha="center", va="top", fontsize=STYLE_SUBTITLE, color="#6b7178")
    _fnr.text(0.5, 0.012,
              f"Hollow bar = CI covers zero. Source: dyn_indicators_tract_national.csv "
              f"(10_SQ2_indicators.py, national scope, {_n_tracts_ind:,} tracts). "
              f"Income-tercile split of these same three margins: "
              f"sq2I_fig5b_cer_cdi_dii_by_income_tercile "
              f"(all six indicators: sq2I_fig5_indicators_by_income_tercile).",
              ha="center", va="bottom", fontsize=STYLE_ANNOT - 0.5, color="#6b7178",
              wrap=True)

    _fnr.tight_layout(rect=[0, 0.055, 1, 0.905])
    _pnr = fig_path("sq2I_national_rates_cer_cdi_dii.png")
    _fnr.savefig(_pnr, dpi=150, bbox_inches="tight")
    plt.close(_fnr)
    print(f"Saved: {_pnr}")


    # %%
    # =============================================================
    # FIGURE: cumulated coverage/deductible levels by income tercile, 2023 vs 2024
    # =============================================================
    # Six CUMULATED (group-wide summed) magnitudes from 08_CER_CDI_DII_Indicators.py's
    # Step I3b (dyn_income_levels_{scope}.csv): policies in force, total coverage $, and
    # total building / contents / combined deductible $, plus the contents take-up share.
    # 2x3 small-multiples; each panel is one metric with grouped bars for the low/medium/
    # high income terciles in Y0 vs Y1, the Y0->Y1 % change annotated above each tercile.
    # Axes are independent (the metrics span a count, $ billions and a share) and start at
    # zero, so the bars show the true cumulated level; the year-over-year move is modest, so
    # the % label carries the change. Terciles = policy-weighted national median-household-
    # income cuts; the pooled "ALL" totals live in the CSV, not the plot (they would dwarf a
    # single tercile). Depends on 08_ having been run with SCOPE = "NATIONAL".

    _INC_LEVELS_SCOPE = "national"   # matches _scope_tag() for SCOPE="NATIONAL" in 08_
    _proc_dir_lvl = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)
    _inc_lvl_path = os.path.join(_proc_dir_lvl, f"dyn_income_levels_{_INC_LEVELS_SCOPE}.csv")

    if not os.path.exists(_inc_lvl_path):
        print(f"Skipped income-level figure: {_inc_lvl_path} not found "
          f"(run 08_CER_CDI_DII_Indicators.py first).")
    else:
        _lvl = pd.read_csv(_inc_lvl_path).set_index("group")

        _Y0, _Y1 = min(YEARS), max(YEARS)
        _LVL_YEAR_COLORS = {"y0": year_color(_Y0), "y1": year_color(_Y1)}
        _LVL_GROUPS = ["low", "medium", "high"]

        # (csv key, panel title, divisor, y-axis unit label, per-bar value format)
        _LVL_PANELS = [
            ("n_policies",     "Policies in force",           1e6,  "millions",   "{:.2f}M"),
            ("total_coverage", "Total coverage",              1e9,  "USD billions", "${:.0f}B"),
            ("building_ded",   "Building deductible (total)", 1e9,  "USD billions", "${:.2f}B"),
            ("contents_ded",   "Contents deductible (total)", 1e9,  "USD billions", "${:.2f}B"),
            ("combined_ded",   "Combined deductible (total)", 1e9,  "USD billions", "${:.2f}B"),
            ("share_contents", "Contents take-up share",      0.01, "%",          "{:.1f}%"),
        ]

        fig, axes = plt.subplots(2, 3, figsize=(15, 8.5))
        _x  = np.arange(len(_LVL_GROUPS))
        _bw = 0.38

        for ax, (key, title, scale, unit, vfmt) in zip(axes.flat, _LVL_PANELS):
            y0 = np.array([_lvl.loc[g, f"{key}_y0"] for g in _LVL_GROUPS], dtype=float) / scale
            y1 = np.array([_lvl.loc[g, f"{key}_y1"] for g in _LVL_GROUPS], dtype=float) / scale

            ax.bar(_x - _bw / 2, y0, _bw, label=str(_Y0), color=_LVL_YEAR_COLORS["y0"], alpha=0.90)
            ax.bar(_x + _bw / 2, y1, _bw, label=str(_Y1), color=_LVL_YEAR_COLORS["y1"], alpha=0.90)

            for xi, g in enumerate(_LVL_GROUPS):
                v0 = float(_lvl.loc[g, f"{key}_y0"])
                v1 = float(_lvl.loc[g, f"{key}_y1"])
                pct = (v1 - v0) / v0 * 100 if v0 else float("nan")
                top = max(y0[xi], y1[xi])
                # Y1 value labelled on its bar (rotated, so it never collides with the Y0
                # bar), and the Y0->Y1 % change centred above the tercile pair.
                ax.text(xi + _bw / 2, y1[xi], " " + vfmt.format(y1[xi]), rotation=90,
                        ha="center", va="bottom", fontsize=7, color="#4d4d4d")
                if np.isfinite(pct):
                    ax.text(xi, top, f"{pct:+.1f}%", ha="center", va="bottom",
                            fontsize=9, fontweight="bold", color="#333333",
                            transform=ax.transData)

            ax.set_title(title, fontsize=STYLE_PANEL)
            ax.set_xticks(_x)
            ax.set_xticklabels([g.capitalize() for g in _LVL_GROUPS])
            # The tercile words carry the tercile colours. The BARS here encode the
            # two years, not the tercile, so without this the grouping the figure
            # is organised by is the one thing on it with no visual identity — and
            # the reader has to re-establish "left = low" in each of six panels.
            for _tick, _g in zip(ax.get_xticklabels(), _LVL_GROUPS):
                _tick.set_color(TERCILE_COLORS[_g])
                _tick.set_fontweight("bold")
            ax.set_ylabel(unit)
            ax.margins(y=0.20)
            ax.grid(axis="y", alpha=0.25)

        handles, labels = axes.flat[0].get_legend_handles_labels()
        fig.legend(handles, labels, title="Analysis year", loc="upper right",
                   bbox_to_anchor=(0.995, 0.995), frameon=True)
        fig.suptitle(
            f"Cumulated coverage & deductible levels by income tercile, {_Y0} vs {_Y1}",
            y=1.0,
        )
        fig.tight_layout(rect=[0, 0.02, 1, 0.97])

        output_path = fig_path("sq2I_dyn_income_levels_by_tercile.png")
        fig.savefig(output_path, dpi=150, bbox_inches="tight")
        plt.close(fig)

        print(f"Saved: {output_path}")


    # %%
    # =============================================================
    # FIGURE: national cumulated levels behind CER / CDI / DII, 2023 vs 2024
    # =============================================================
    # The three headline indicators expressed as the ABSOLUTE magnitudes they are
    # computed from, nationally, rather than as relative changes: policies in force
    # (CER's quantity), total insured coverage $ (CDI's), and total combined
    # deductible $ (DII_combined's). One panel each, two bars per panel, from the ALL
    # row of dyn_income_levels_{scope}.csv (Step I3b of 10_SQ2_indicators.py) — the
    # same artefact and the same CER-sample tract set as the tercile levels figure
    # above, so the two read as a pair: this one is the national total, that one
    # splits it.
    #
    # WHY BOTH NUMBERS ARE ON EACH PANEL. The bars are CUMULATED TOTALS, and a total's
    # % change is NOT the indicator — only CER's is. CER is defined on the policy count
    # itself, so the policy total's -1.28% IS CER = +1.28% with the sign flipped. CDI
    # and DII are defined on PER-POLICY MEANS, and every total here is dragged down by
    # the 1.28% smaller policy base underneath it: total coverage falls 0.87% while
    # mean coverage per policy RISES 0.41% (CDI = -0.41%), and total deductible falls
    # 0.31% while the mean combined deductible RISES 0.96% (DII_combined = +0.96%).
    # Showing the total alone would read as "everything shrank"; showing the indicator
    # alone hides that the aggregate book did shrink. So each panel carries the total's
    # change on the bars and the published per-policy indicator in a boxed footer, and
    # the caption states the decomposition. That divergence is the figure's point.
    #
    # AXES ARE TRUNCATED. Every year-over-year move here is under 1.3% of the level, so
    # a zero-based axis would draw two visually identical bars in all three panels. The
    # y-window is data-driven (the pair's gap padded either side) and every panel is
    # labelled "axis truncated" beneath the ticks, with the absolute value printed on
    # each bar so the true magnitude is never inferred from bar height alone.

    _NL_SCOPE = "national"          # matches _scope_tag() for SCOPE="NATIONAL" in 10_SQ2_indicators
    _nl_path  = os.path.join(BASE_DIR, PROCESSED_DATA_DIR,
                             f"dyn_income_levels_{_NL_SCOPE}.csv")
    _nl_ind_path = os.path.join(_IND_PROC, "dyn_indicators_tract_national.csv")

    if not os.path.exists(_nl_path):
        print(f"Skipped sq2I national levels figure: {_nl_path} not found "
          f"(run 10_SQ2_indicators.py first).")
    else:
        _nl_all = pd.read_csv(_nl_path).set_index("group").loc["ALL"]
        _nl_ind = pd.read_csv(_nl_ind_path, nrows=1).iloc[0]

        _NL_Y0, _NL_Y1 = min(YEARS), max(YEARS)

        # (csv level key, indicator agg column, panel title, what the bars are,
        #  divisor, axis unit, bar-label format, the per-policy indicator's name)
        _NL_PANELS = [
            ("n_policies",     "CER_agg",          "Policies in force",
             "count", 1e6, "millions of policies", "{:.2f}M",  "CER"),
            ("total_coverage", "CDI_agg",          "Total insured coverage",
             "USD",   1e9, "USD billions",         "${:.1f}B", "CDI"),
            ("combined_ded",   "DII_combined_agg", "Total combined deductible",
             "USD",   1e9, "USD billions",         "${:.2f}B", "DII (comb)"),
        ]

        _fnl, _axnl = plt.subplots(1, 3, figsize=(13.5, 5.6))
        _nl_x = np.array([0.0, 1.0])

        for _ax, (_key, _aggcol, _title, _kind, _scale, _unit,
                  _vfmt, _indname) in zip(_axnl, _NL_PANELS):
            _v0 = float(_nl_all[f"{_key}_y0"])
            _v1 = float(_nl_all[f"{_key}_y1"])
            _b0, _b1 = _v0 / _scale, _v1 / _scale

            # The total's own relative change — what the two bars encode.
            _tot_pct = (_v1 - _v0) / _v0 * 100.0
            # The published per-policy indicator, straight from the artefact.
            _ind_pct = float(_nl_ind[_aggcol]) * 100.0

            # Both numbers get printed INTO the image, so both are checked against
            # their source before the figure is allowed to save.
            _assert_drawn("sq2I_national_levels_cer_cdi_dii",
                          f"{_key} total change (%)", _tot_pct,
                          (_v1 - _v0) / _v0 * 100.0, tol=0.005)
            _assert_drawn("sq2I_national_levels_cer_cdi_dii",
                          f"{_indname} indicator (%)", _ind_pct,
                          float(_nl_ind[_aggcol]) * 100.0, tol=0.005)

            _ax.bar(_nl_x[0], _b0, 0.52, color=year_color(_NL_Y0),
                    edgecolor="white", linewidth=0.6, zorder=3, label=str(_NL_Y0))
            _ax.bar(_nl_x[1], _b1, 0.52, color=year_color(_NL_Y1),
                    edgecolor="white", linewidth=0.6, zorder=3, label=str(_NL_Y1))

            # Truncated window: centre the pair's gap and pad it either side, so the
            # move is legible without the taller bar reading as a multiple of the other.
            _lo_v, _hi_v = min(_b0, _b1), max(_b0, _b1)
            _gap = max(_hi_v - _lo_v, _hi_v * 1e-4)     # guard a zero-change panel
            # Headroom above the taller bar carries the change arrow AND the boxed
            # indicator, so the top pad is the generous side of the window.
            _ax.set_ylim(_lo_v - _gap * 2.2, _hi_v + _gap * 4.2)

            for _xi, _bv in zip(_nl_x, (_b0, _b1)):
                _ax.text(_xi, _bv, _vfmt.format(_bv), ha="center", va="bottom",
                         fontsize=STYLE_ANNOT + 0.7, fontweight="bold", color="#333333",
                         zorder=5)

            # The bars' own change, on the bars.
            _ax.annotate("", xy=(_nl_x[1], _hi_v + _gap * 1.35),
                         xytext=(_nl_x[0], _hi_v + _gap * 1.35),
                         arrowprops=dict(arrowstyle="->", color="#5a6068", lw=1.1))
            _ax.text(0.5, _hi_v + _gap * 1.55, f"total {_tot_pct:+.2f}%",
                     ha="center", va="bottom", fontsize=STYLE_ANNOT + 1.2,
                     fontweight="bold", color="#5a6068")

            # The per-policy indicator, boxed and clearly a different quantity. It goes
            # in the headroom ABOVE the bars, never over them: a number floating on a
            # bar reads as a label FOR that bar, and the indicator is precisely not what
            # the bars measure. Below the axis was the other candidate and it collided
            # with the year ticks once tight_layout compressed the panels.
            _ind_col = "#b2182b" if _ind_pct > 0 else "#2166ac"
            _ax.text(0.5, 0.985,
                     f"{_indname} = {_ind_pct:+.2f}%\n(per-policy indicator)",
                     transform=_ax.transAxes, ha="center", va="top",
                     fontsize=STYLE_ANNOT, color=_ind_col, fontweight="bold",
                     linespacing=1.35,
                     bbox=dict(boxstyle="round,pad=0.42", facecolor="#f4f6f8",
                               edgecolor=_ind_col, linewidth=0.9, alpha=0.95),
                     zorder=6)

            _ax.set_title(_title, fontsize=STYLE_PANEL, pad=9)
            _ax.set_ylabel(_unit, fontsize=STYLE_AXIS_LABEL)
            _ax.set_xticks(_nl_x)
            _ax.set_xticklabels([str(_NL_Y0), str(_NL_Y1)], fontsize=STYLE_TICK,
                                fontweight="bold")
            for _tick, _yr in zip(_ax.get_xticklabels(), (_NL_Y0, _NL_Y1)):
                _tick.set_color(year_color(_yr))
            _ax.set_xlim(-0.62, 1.62)
            _ax.tick_params(axis="y", labelsize=STYLE_TICK)
            _ax.grid(axis="y", color="#e6e9ec", lw=0.7, zorder=0)
            _ax.spines[["top", "right"]].set_visible(False)
            _ax.text(0.5, -0.10, "axis truncated — bars start above zero",
                     transform=_ax.transAxes, ha="center", va="top",
                     fontsize=STYLE_ANNOT - 1.2, color="#9aa0a6", style="italic")

        _fnl.suptitle(
            f"Cumulated national levels behind CER, CDI and DII, {_NL_Y0} vs {_NL_Y1}",
            fontsize=STYLE_TITLE, y=0.995)
        _fnl.text(
            0.5, 0.925,
            "Bars are group TOTALS; the boxed indicator is the per-policy change the "
            "SQ2 chapter reports.",
            ha="center", va="top", fontsize=STYLE_SUBTITLE, color="#6b7178")

        _nl_pol_pct = (float(_nl_all["n_policies_y1"]) - float(_nl_all["n_policies_y0"])) \
            / float(_nl_all["n_policies_y0"]) * 100.0
        _fnl.text(
            0.5, 0.012,
            f"All three totals fall because the policy base itself shrank "
            f"{_nl_pol_pct:+.2f}% — that contraction IS CER. Net of it, the surviving "
            f"policies hold MORE coverage per policy (CDI < 0) against a HIGHER mean "
            f"deductible (DII > 0). Source: dyn_income_levels_{_NL_SCOPE}.csv (ALL row) "
            f"+ dyn_indicators_tract_national.csv, CER sample, "
            f"{int(_nl_all['n_tracts']):,} tracts.",
            ha="center", va="bottom", fontsize=STYLE_ANNOT - 0.5, color="#6b7178",
            wrap=True)

        _fnl.legend(*_axnl[0].get_legend_handles_labels(), title="Analysis year",
                    loc="upper right", bbox_to_anchor=(0.995, 0.985),
                    fontsize=STYLE_LEGEND, title_fontsize=STYLE_LEGEND, frameon=True)
        _fnl.tight_layout(rect=[0, 0.085, 1, 0.90])

        _pnl = fig_path("sq2I_national_levels_cer_cdi_dii.png")
        _fnl.savefig(_pnl, dpi=150, bbox_inches="tight")
        plt.close(_fnl)
        print(f"Saved: {_pnl}")


    # %%
    # =============================================================
    # FIGURE 6: specification curve of CER across the 480-cell robustness grid
    # =============================================================
    # Upper panel: the CER estimate from every cell of dyn_robustness_grid_national.csv
    # (Step G of 08_CER_CDI_DII_Indicators.py), sorted most->least adverse, with the
    # county-cluster bootstrap CI on the 48 cells that carry one (national x
    # ratio-of-sums; the only combo the bootstrap runs for). Lower panel: a dot matrix
    # marking which analytical choice each cell makes, coloured by the cell's CER sign,
    # so the reader can see which choices concentrate on the adverse vs protective end.
    # The headline reading: CER is positive (erosion) in the large majority of cells and
    # only turns negative under the 'stable' vintage harmonisation; the deeply negative
    # tail is 6 tract-level equal-weighted-mean cells dominated by a handful of extreme
    # policy-gain tracts (CER ≈ −1200%), shown clamped to the axis floor.

    _F6IND = "CER"      # focal indicator
    _rg = pd.read_csv(os.path.join(_IND_PROC, "dyn_robustness_grid_national.csv"))

    _AXES6 = [
        ("coverage_scope", "Coverage scope", {"building": "building", "total": "total"}),
        ("min_policies",   "Policy floor",   {0: "≥0", 5: "≥5", 10: "≥10", 20: "≥20"}),
        ("panel_rule",     "Sample rule",    {"baseline": "baseline", "both": "both", "union": "union"}),
        ("vintage",        "Harmonisation",  {"all": "all", "crosswalk": "crosswalk", "stable": "stable"}),
        ("weighting",      "Weighting",      {"equal": "equal", "policy": "policy"}),
        ("central_stat",   "Central stat",   {"mean": "mean", "median": "median",
                                              "ratio_of_sums": "ratio-of-sums", "trim10": "trim-10%"}),
        ("geo_level",      "Level",          {"tract": "tract", "county": "county",
                                              "state": "state", "national": "national"}),
    ]

    _rs = _rg.sort_values(_F6IND, ascending=False).reset_index(drop=True)
    _est6 = _rs[_F6IND].to_numpy(float)
    _lo6 = _rs[f"{_F6IND}_ci_lo"].to_numpy(float)
    _hi6 = _rs[f"{_F6IND}_ci_hi"].to_numpy(float)
    _x6 = np.arange(len(_rs))

    _C_ADV6, _C_PRO6 = "#c0392b", "#2166ac"
    _sc6 = np.where(_est6 > 0, _C_ADV6, _C_PRO6)

    _pm6 = ((_rs.geo_level == "national") & (_rs.central_stat == "ratio_of_sums") &
            (_rs.coverage_scope == "total") & (_rs.min_policies == 10) &
            (_rs.vintage == "crosswalk") & (_rs.panel_rule == "baseline"))
    _pi6 = int(np.where(_pm6.to_numpy())[0][0])
    _pe6, _pl6, _ph6 = _est6[_pi6], _lo6[_pi6], _hi6[_pi6]

    _YLO6, _YHI6, _floor6 = -0.032, 0.085, -0.028
    _clamp6 = _est6 < _floor6
    _yp6 = np.where(_clamp6, _floor6, _est6)

    _n6 = len(_rs); _npos6 = int((_est6 > 0).sum())
    _nstbl6 = int(((_est6 <= 0) & (_rs["vintage"].to_numpy() == "stable")).sum())
    _nart6 = int(_clamp6.sum())

    fig6 = plt.figure(figsize=(12, 9))
    _gs6 = _GridSpec(2, 1, height_ratios=[3.0, 4.4], hspace=0.05, figure=fig6)
    axU6 = fig6.add_subplot(_gs6[0])
    axL6 = fig6.add_subplot(_gs6[1], sharex=axU6)

    # ---- upper: sorted estimates + CIs ----
    axU6.axhspan(_pl6, _ph6, color="#f0d9a8", alpha=0.45, zorder=0)
    axU6.axhline(0.0, color="#333333", lw=1.0, ls="--", zorder=2)
    axU6.axhline(_pe6, color="#b8860b", lw=1.0, ls=":", zorder=2)
    _ci6 = np.isfinite(_lo6)
    axU6.vlines(_x6[_ci6], _lo6[_ci6], _hi6[_ci6], color="#9aa7b4", lw=0.8, zorder=2)
    axU6.scatter(_x6[~_clamp6], _yp6[~_clamp6], s=10, c=_sc6[~_clamp6], edgecolor="none",
                 zorder=3, rasterized=True)
    axU6.scatter(_x6[_clamp6], _yp6[_clamp6], s=34, marker="v", c="#7a2f2f",
                 edgecolor="white", linewidth=0.4, zorder=4)
    axU6.scatter([_x6[_pi6]], [_pe6], s=90, marker="D", facecolor="#f4b400",
                 edgecolor="black", linewidth=1.1, zorder=6)
    axU6.annotate(f"primary spec\n{_pe6*100:+.1f}%  [{_pl6*100:+.1f}, {_ph6*100:+.1f}]",
                  xy=(_x6[_pi6], _pe6), xytext=(_x6[_pi6] + 26, _pe6 + 0.028),
                  fontsize=8.5, ha="left", va="bottom", color="#222222",
                  arrowprops=dict(arrowstyle="-", color="#555555", lw=0.8))
    if _nart6:
        # RESULT LITERAL REMOVED (legitimacy audit, 2026-08-03). This annotation
        # used to state "CER ≈ −1200%" as a typed constant. It is a result — the
        # depth of the off-scale tail — and a typed result is a result that stops
        # tracking its own grid. Read from the clamped estimates instead, so the
        # label can only ever say what the grid says.
        _worst6 = float(_est6[_clamp6].min()) * 100.0
        axU6.annotate(f"{_nart6} specs off-scale ↓\n"
                      f"(tract, equal-weighted mean; CER down to {_worst6:,.0f}%)",
                      xy=(_x6[_clamp6][_nart6 // 2], _floor6), xytext=(_n6 * 0.62, _floor6 + 0.006),
                      fontsize=7.5, ha="left", va="bottom", color="#7a2f2f")

    axU6.set_ylim(_YLO6, _YHI6)
    axU6.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v*100:+.0f}%"))
    axU6.set_ylabel(f"{_F6IND}  estimate\n(+ = erosion)", fontsize=10)
    axU6.tick_params(labelbottom=False, labelsize=9)
    axU6.spines[["top", "right"]].set_visible(False)
    axU6.margins(x=0.01)
    axU6.set_title(
        f"Specification curve of {_F6IND} across the {_n6}-cell robustness grid\n"
    f"{_npos6}/{_n6} specs positive (erosion)  ·  the {_n6 - _npos6} negatives = "
    f"{_nstbl6} ‘stable’-vintage specs + {_nart6} tract-mean artifacts",
        fontsize=STYLE_TITLE, pad=10)

    # ---- lower: dot matrix of active choices ----
    _rows6, _yp_of6, _spans6, _yy6 = [], {}, [], 0.0
    for _col, _albl, _levmap in _AXES6:
        _start6 = _yy6
        for _lev in _levmap:
            _yp_of6[(_col, _lev)] = _yy6
            _rows6.append((_yy6, _levmap[_lev]))
            _yy6 += 1.0
        _spans6.append((_albl, _start6, _yy6 - 1.0))
        _yy6 += 0.8
    _ytot6 = _yy6

    for _col, _albl, _levmap in _AXES6:
        for _lev in _levmap:
            _act6 = _rs[_col].to_numpy() == _lev
            axL6.scatter(_x6[_act6], np.full(int(_act6.sum()), _yp_of6[(_col, _lev)]),
                         s=3.0, c=_sc6[_act6], edgecolor="none", rasterized=True, zorder=3)
    axL6.axvline(_x6[_pi6], color="#b8860b", lw=0.8, ls=":", zorder=2)

    for _yy, _llbl in _rows6:
        axL6.text(-_n6 * 0.006, _yy, _llbl, ha="right", va="center", fontsize=8, color="#33383d")
    for _albl, _s0, _s1 in _spans6:
        axL6.text(-_n6 * 0.135, (_s0 + _s1) / 2, _albl, ha="right", va="center", fontsize=9,
                  fontweight="bold", color="#111111")
        axL6.plot([-_n6 * 0.115, -_n6 * 0.115], [_s0 - 0.35, _s1 + 0.35], color="#bbbbbb",
                  lw=1.0, clip_on=False)

    axL6.set_ylim(_ytot6 - 0.6, -0.8)   # first axis on top
    axL6.set_yticks([])
    axL6.set_xlabel(f"Specifications, sorted by {_F6IND} from most to least adverse  (n = {_n6})",
                    fontsize=10)
    axL6.tick_params(labelsize=9)
    axL6.spines[["top", "right", "left"]].set_visible(False)
    axL6.margins(x=0.01)

    _p6 = fig_path("sq2I_fig6_spec_curve_CER.png")
    fig6.savefig(_p6, dpi=160, bbox_inches="tight")
    plt.close(fig6)
    print(f"Saved: {_p6}")


    # %%
    # =============================================================
    # FIGURE 7: where LOW-INCOME coverage grew fastest — top-10 states by
    #           most-negative pooled low-income CDI (highlighted US map)
    # =============================================================
    # CDI (Coverage Decline Index) is signed so that POSITIVE = coverage decline;
    # a NEGATIVE CDI therefore means mean $-coverage-per-policy GREW. This map
    # highlights the ten states with the most negative pooled low-income CDI — i.e.
    # where low-income coverage grew fastest — on a contiguous-US base. Non-highlighted
    # states are drawn light grey; the ten are shaded on a sequential green scale
    # (darker green = faster growth = more negative CDI) and labelled with the state
    # code and its CDI. Geometry (state polygons + Albers conic) matches Figure 4.
    # Values are the pooled low-income (bottom CENSUS-TRACT income-tercile) CDI ranking,
    # READ from dyn_lowinc_cdi_states_national.csv.
    #
    # They were hard-coded until 2026-08-03, ten typed rows justified as making the
    # figure "reproducible without re-running the ranking". The step-2.0 legitimacy
    # audit found that this had done the opposite: the typed table said NM/ND/OH/
    # WI/MI/NE/IN/VT/KS/MO with NM at -0.0646, while the artefact ranks NM/VT/OH/
    # WI/MI/IN/NE/AK/KY/ME with NM at -0.1009. Three of the ten STATES and every
    # value had moved, and the map had gone on painting the superseded ranking
    # because nothing connected it to the ranking any more. Reproducibility is
    # reading the artefact, not copying it.
    try:
        import json as _json7, ssl as _ssl7, urllib.request as _urlreq7
        from matplotlib.collections import PatchCollection as _PatchCollection7
        from matplotlib.colors import Normalize as _Normalize7

        _ST_GJ7 = os.path.join(RAW_DIR, "us-states.geojson")
        if not os.path.exists(_ST_GJ7):
            with _urlreq7.urlopen(
                "https://raw.githubusercontent.com/PublicaMundi/MappingAPI/master/data/geojson/us-states.json",
                timeout=30, context=_ssl7.create_default_context()) as _r7:
                open(_ST_GJ7, "wb").write(_r7.read())

        def _albers7(lon, lat):
            lon = np.asarray(lon, float); lat = np.asarray(lat, float)
            _p1, _p2, _p0, _l0 = np.radians([29.5, 45.5, 23.0, -96.0])
            _phi = np.radians(lat); _lam = np.radians(lon)
            _n = (np.sin(_p1) + np.sin(_p2)) / 2.0
            _C = np.cos(_p1) ** 2 + 2 * _n * np.sin(_p1)
            _rho0 = np.sqrt(_C - 2 * _n * np.sin(_p0)) / _n
            _rho = np.sqrt(np.clip(_C - 2 * _n * np.sin(_phi), 0, None)) / _n
            _theta = _n * (_lam - _l0)
            return _rho * np.sin(_theta), _rho0 - _rho * np.cos(_theta)

        def _rings7(geom):
            _t = geom["type"]; _cs = geom["coordinates"]
            if _t == "Polygon":
                return [_cs[0]]
            if _t == "MultiPolygon":
                return [poly[0] for poly in _cs]
            return []

        # The ranking, read. Ten most negative pooled low-income CDI = the ten
        # states where low-income coverage per policy GREW fastest.
        _st_cdi7 = pd.read_csv(
            os.path.join(_IND_PROC, "dyn_lowinc_cdi_states_national.csv"),
            dtype={"state_fips": str})
        _top7 = _st_cdi7.sort_values("CDI").head(10)
        # Matched on FIPS, not on the state's printed name. The artefact carries
        # state_fips and the GeoJSON's feature id IS the two-digit state FIPS (the
        # SQ3 state choropleths key on the same thing), so no name table has to be
        # kept in step between two files that both already know the code.
        _top7_fips = [str(f).zfill(2) for f in _top7["state_fips"]]
        _cdi_by_fips = dict(zip(_top7_fips, _top7["CDI"].astype(float)))
        _ab_by_fips  = dict(zip(_top7_fips, _top7["state"].astype(str)))

        # CONUS window, as before: Albers with Alaska in frame squashes the lower
        # 48 to unreadability. The ranking is over ALL states — narrowing it to the
        # ones the projection can draw would be changing a result to suit a
        # picture — so a top-10 member outside the window is NAMED in the colour
        # key rather than silently missing from a map titled "ten states".
        _SKIP_FIPS7 = {"02", "15", "72"}                   # AK, HI, PR
        _off_window7 = [_ab_by_fips[f] for f in _top7_fips if f in _SKIP_FIPS7]

        _vals7 = list(_cdi_by_fips.values())
        _vmin7, _vmax7 = min(_vals7), max(_vals7)          # most negative .. least negative
        _norm7 = _Normalize7(vmin=_vmin7, vmax=_vmax7)
        # darker green = MORE negative CDI = faster growth (Greens_r maps 0->dark, 1->light)
        _cmap7 = plt.cm.Greens_r

        _sgj7 = _json7.load(open(_ST_GJ7, encoding="utf-8"))
        fig7, ax7 = plt.subplots(figsize=(12, 7.4))

        _hi_patches7, _hi_vals7, _centroids7 = [], [], []
        for _ft in _sgj7["features"]:
            _fips7 = str(_ft["id"]).zfill(2)
            if _fips7 in _SKIP_FIPS7:
                continue
            _is_hi = _fips7 in _cdi_by_fips
            _biggest, _biggest_area = None, -1.0
            for _ring in _rings7(_ft["geometry"]):
                _xx, _yy = _albers7([c[0] for c in _ring], [c[1] for c in _ring])
                _poly_xy = np.column_stack([_xx, _yy])
                if _is_hi:
                    _hi_patches7.append(mpatches.Polygon(_poly_xy, closed=True))
                    _hi_vals7.append(_cdi_by_fips[_fips7])
                    # shoelace area to pick the largest ring for label placement
                    _a = 0.5 * abs(np.dot(_xx, np.roll(_yy, 1)) - np.dot(_yy, np.roll(_xx, 1)))
                    if _a > _biggest_area:
                        _biggest_area, _biggest = _a, (_xx.mean(), _yy.mean())
                else:
                    ax7.add_patch(mpatches.Polygon(
                        _poly_xy, closed=True, facecolor="#ececec",
                        edgecolor="white", linewidth=0.4, zorder=1))
            if _is_hi and _biggest is not None:
                _centroids7.append((_fips7, _biggest[0], _biggest[1]))

        _pc7 = _PatchCollection7(_hi_patches7, cmap=_cmap7, norm=_norm7,
                                 edgecolor="white", linewidth=0.5, zorder=3)
        _pc7.set_array(np.array(_hi_vals7, dtype=float))
        ax7.add_collection(_pc7)

        # per-state labels: code above, CDI below, at the largest-ring centroid
        for _fips7, _cx, _cy in _centroids7:
            _cdi = _cdi_by_fips[_fips7]
            _txtcol = "white" if _norm7(_cdi) < 0.45 else "#14532d"   # readable on dark/light green
            ax7.annotate(
                f"{_ab_by_fips[_fips7]}\n{_cdi:+.3f}",
                xy=(_cx, _cy), ha="center", va="center", zorder=6,
                fontsize=8.5, fontweight="bold", color=_txtcol, linespacing=1.05)

        ax7.autoscale_view(); ax7.set_aspect("equal"); ax7.axis("off")

        _cb7 = fig7.colorbar(_pc7, ax=ax7, orientation="vertical", fraction=0.026,
                             pad=0.01, shrink=0.66)
        _cb7.set_label("Pooled low-income CDI  (− = coverage grew)", fontsize=9)
        _cb7.ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:+.3f}"))
        _cb7.ax.invert_yaxis()   # darkest (most negative) at the top

        # The "range −0.065 to …" fragment is gone with the hard-coded table it was
        # quoting; the colorbar carries the range, and it now carries the artefact's.
        ax7.set_title(
            "Ten states with the most negative pooled low-income CDI",
            fontsize=STYLE_TITLE, pad=10)
        # Semantic colour key, kept under the footer rule's exception — "grey" and
        # "darker green" mean something no axis states. The out-of-window sentence
        # is appended only when a ranked state genuinely cannot be drawn, so the
        # map never claims to show ten states while showing nine.
        _key7 = ("Grey = not in the top-10.  Darker green = faster growth.  "
                 "CDI < 0 means mean $-coverage-per-policy rose Y0→Y1 for "
                 "low-income (bottom census-tract income-tercile) tracts.")
        if _off_window7:
            _key7 += (f"  {' and '.join(_off_window7)} rank in the top-10 but fall "
                      f"outside this contiguous-US window.")
        ax7.text(0.5, -0.02, _key7,
                 transform=ax7.transAxes, ha="center", va="top",
                 fontsize=STYLE_ANNOT, color="#555555")

        fig7.tight_layout()
        _p7 = fig_path("sq2I_fig7_lowincome_cdi_top10_states_map.png")
        fig7.savefig(_p7, dpi=170, bbox_inches="tight")
        plt.close(fig7)
        print(f"Saved: {_p7}")
    except Exception as _e7:  # offline / no cache -> skip this one figure, keep the rest
        print(f"Skipped Figure 7 (low-income CDI top-10 states map): {type(_e7).__name__}: {_e7}")


    # %%
    # =============================================================
    # FIGURE 8: building vs. contents coverage direction — 3x3 concordance
    #           matrix (annotated heatmap with marginal bars)
    # =============================================================
    # The faithful, un-aggregated cross-tabulation behind the low-income CDI story
    # (low_income_cdi_focus() in 10_SQ2_indicators.py -> dyn_lowinc_cdi_summary_national.csv).
    # For each of the 14,690 low-income tracts we classify BOTH margins of coverage-
    # per-policy change Y0->Y1 as grew / flat / thinned (sign convention everywhere:
    # CDI < 0 = grew, |CDI| <= eps = flat, CDI > 0 = thinned) and count the joint cells.
    # Building on rows, contents on columns, BOTH axes ordered grew->flat->thinned, so the
    # main diagonal reads "both margins move the same way (concordant)". Colour = share of
    # all tracts on a single hue (linear, faithful -- nothing rescaled); every cell is
    # labelled with its raw count AND %, so the small flat cells never disappear, and the
    # row/column totals sit as plain text at the margins. The asymmetry the diagonal hides
    # -- building grew while contents thinned (top-right) vs the reverse (bottom-left) --
    # is exactly the kind of thinking error a bare summary invites, so all nine cells are
    # visible and the asymmetric one carries the figure's only bold outline.
    try:
        _cm = pd.read_csv(
            os.path.join(_IND_PROC, "dyn_lowinc_cdi_summary_national.csv"), nrows=1
        ).iloc[0]
        _DIRS_CM = ["grew", "flat", "thinned"]
        _n_cm = int(_cm["bc_n_tracts"])
        if _n_cm <= 0:
            raise ValueError("bc_n_tracts is zero -- no concordance table to plot")

        # M[i, j] = # tracts with building=_DIRS[i] AND contents=_DIRS[j]
        _M = np.array(
            [[int(_cm[f"bc_bldg_{_b}_cont_{_c}"]) for _c in _DIRS_CM] for _b in _DIRS_CM],
            dtype=float,
        )
        _row_marg = np.array([int(_cm[f"bc_bldg_{_b}"]) for _b in _DIRS_CM], dtype=float)  # building
        _col_marg = np.array([int(_cm[f"bc_cont_{_c}"]) for _c in _DIRS_CM], dtype=float)  # contents
        _share = _M / _n_cm
        _vmax_cm = float(_share.max())

        _concord = float(np.trace(_M))                 # diagonal: both margins move together
        _concord_sh = _concord / _n_cm
        _bg_ct = int(_M[0, 2])                         # building grew, contents thinned
        _bt_cg = int(_M[2, 0])                         # building thinned, contents grew

        # ANNOTATION ASSERT (legitimacy audit, 2026-08-03). The asymmetry sentence
        # printed under this figure quotes two of the nine cells by name. They are
        # read out of _M by position, and _M is built by position from the CSV's
        # bc_bldg_<dir>_cont_<dir> columns — so a transposed matrix would swap the
        # two counts and the sentence would state the asymmetry backwards while
        # every cell label still read correctly. Checked against the artefact's own
        # columns by NAME, which is the one thing position cannot get wrong.
        _assert_drawn("sq2I_fig8_bldg_contents_concordance_matrix",
                      "building grew x contents thinned",
                      _bg_ct, float(_cm["bc_bldg_grew_cont_thinned"]), tol=0.0)
        _assert_drawn("sq2I_fig8_bldg_contents_concordance_matrix",
                      "building thinned x contents grew",
                      _bt_cg, float(_cm["bc_bldg_thinned_cont_grew"]), tol=0.0)
        # ... and that the nine cells are the whole table, not a subset of it.
        _assert_drawn("sq2I_fig8_bldg_contents_concordance_matrix",
                      "sum of the nine cells", float(_M.sum()), float(_n_cm),
                      tol=0.0)

        # REDESIGN, 2026-08-03 (author reviewed the old figure; this is the agreed
        # spec). What went, and why:
        #   * the two marginal BAR panels. A grey bar whose only annotation is the
        #     number printed at its end is a number drawn twice; the bars carried
        #     no comparison the three totals do not already make, and they took a
        #     third of the canvas from the nine cells that are the figure.
        #   * the COLORBAR. Cell shading here is a reading aid — it says "this cell
        #     is big" — and every cell already prints its own count and share. A
        #     colorbar invites the reader to measure a quantity off a swatch when
        #     the exact number is inside the swatch.
        #   * the DIAGONAL outline. Outlining all three concordant cells spent the
        #     figure's one emphasis on its least surprising feature. The bold
        #     outline now marks the ASYMMETRIC cell — building grew while contents
        #     thinned — which is the finding the subtitle states.
        # What stays: the 3x3 joint-direction matrix, every cell labelled with its
        # count and share, and row/column totals — now as plain text at the margins,
        # which is what the bars were being used to caption anyway.
        _C_MARK = "#7f0000"    # the asymmetric cell's outline
        _cmap_cm = plt.get_cmap("GnBu")   # single hue, share -> depth
        _norm_cm = mcolors.Normalize(vmin=0.0, vmax=_vmax_cm)

        fig_cm, ax_heat = plt.subplots(figsize=(8.0, 6.6))

        ax_heat.imshow(_share, cmap=_cmap_cm, norm=_norm_cm, aspect="auto")
        ax_heat.set_xticks(range(3)); ax_heat.set_xticklabels(_DIRS_CM, fontsize=10)
        ax_heat.set_yticks(range(3)); ax_heat.set_yticklabels(_DIRS_CM, fontsize=10)
        ax_heat.set_xlabel("Contents coverage per policy, Y0→Y1", fontsize=STYLE_AXIS_LABEL)
        ax_heat.set_ylabel("Building coverage per policy, Y0→Y1", fontsize=STYLE_AXIS_LABEL)
        ax_heat.tick_params(length=0)
        for _sp in ax_heat.spines.values():
            _sp.set_visible(False)

        # count + % in every cell; text colour flips on dark cells so labels stay legible
        for _i in range(3):
            for _j in range(3):
                _cnt = int(_M[_i, _j]); _sh = _share[_i, _j]
                _txt_col = "white" if _sh > 0.55 * _vmax_cm else "#1a1f24"
                ax_heat.text(_j, _i, f"{_cnt:,}\n{_sh:.1%}", ha="center", va="center",
                             fontsize=11, color=_txt_col,
                             fontweight="bold" if _i == _j else "normal", zorder=4)

        # BOLD OUTLINE ONLY on the asymmetric cell: building grew (row 0) while
        # contents thinned (col 2). The subtitle's sentence and this rectangle name
        # the same nine-hundredths of the figure, so the reader's eye and the
        # reader's caption arrive at the same place.
        ax_heat.add_patch(mpatches.Rectangle(
            (2 - 0.5, 0 - 0.5), 1, 1, fill=False,
            edgecolor=_C_MARK, lw=2.8, zorder=5))

        # ---- row/column totals as plain text at the margins ----
        for _j in range(3):
            ax_heat.text(_j, -0.62, f"{int(_col_marg[_j]):,}\n{_col_marg[_j]/_n_cm:.0%}",
                         ha="center", va="center", fontsize=8.5, color="#4a545d",
                         zorder=4)
        for _i in range(3):
            ax_heat.text(2.62, _i, f"{int(_row_marg[_i]):,}\n{_row_marg[_i]/_n_cm:.0%}",
                         ha="center", va="center", fontsize=8.5, color="#4a545d",
                         zorder=4)
        ax_heat.text(2.62, -0.62, "totals", ha="center", va="center",
                     fontsize=8, color="#8a97a3", style="italic", zorder=4)
        ax_heat.set_xlim(-0.5, 3.0)
        ax_heat.set_ylim(2.5, -0.95)     # origin upper: "grew" row at the top

        fig_cm.suptitle(
            "Building vs. contents coverage per policy",
            fontsize=STYLE_TITLE, y=0.98,
        )
        # The subtitle carries the asymmetry — the one thing the nine cells state
        # but do not emphasise, and the reason all nine are drawn rather than the
        # concordant/discordant split alone. Both counts come from the artefact and
        # are covered by the annotation asserts above.
        fig_cm.text(
            0.5, 0.925,
            f"Building GREW while contents THINNED in {_bg_ct:,} tracts (outlined); "
            f"the reverse in only {_bt_cg:,}",
            ha="center", va="top", fontsize=STYLE_SUBTITLE, color="#4a545d",
        )

        fig_cm.subplots_adjust(left=0.13, right=0.93, top=0.86, bottom=0.10)
        _p8 = fig_path("sq2I_fig8_bldg_contents_concordance_matrix.png")
        fig_cm.savefig(_p8, dpi=170, bbox_inches="tight")
        plt.close(fig_cm)
        print(f"Saved: {_p8}")
        # The concordant share came off the image with the diagonal outline; it is
        # still a number the author quotes, so it is printed rather than dropped.
        print(f"  concordant (both margins same direction): {int(_concord):,} of "
              f"{_n_cm:,} tracts ({_concord_sh:.1%});  asymmetry "
              f"{_bg_ct:,} bldg-grew/cont-thinned vs {_bt_cg:,} reverse")
    except Exception as _e8:
        print(f"Skipped Figure 8 (building-vs-contents concordance matrix): {type(_e8).__name__}: {_e8}")


    # %%
    #############################################################
    # FIGURES SQ2 THRESHOLD  (sq2t_*)
    #############################################################
    # The Hansen (2000) burden-threshold half of SQ2 — the H3 question — moved here
    # from the former "SECTION 5" on 2026-07-29 so that the whole of SQ2 lives in one
    # place: the sq2I_* indicator figures above answer "how much coverage eroded",
    # the sq2t_* figures below answer "does the erosion break at an affordability
    # threshold". Prefix: I = indicators, t = threshold.
    #
    # EVERY figure below reads 10_SQ2_threshold.py --mode final outputs and NOTHING
    # else. The three figures that used to sit in SECTION 5 read threshold_estimates.csv,
    # threshold_regime_panel.parquet and threshold_hbs.csv — files the H3 rewrite of
    # 10_SQ2_threshold.py stopped producing, so they had been silently skipping every
    # run. They are re-sourced here against the files the pipeline actually writes.
    #
    # ONE CONVENTION, used by all five: FIAR on the x-axis in PERCENT of household
    # income, outcomes on the y-axis in PERCENTAGE POINTS. Slopes are unaffected by
    # that rescaling (both axes are multiplied by 100), so a β printed here is
    # outcome-pp per FIAR-pp; the summary's *_per_0p1pp_fiar columns give the same
    # number per 0.1pp of FIAR and are used wherever a slope is annotated.

    # _SQ2T_PROC still points at data/processed: the regime PANELS and LR profiles
    # read below are intermediates and stay there. The three summary TABLES are
    # canonical results and moved to output/tables/sq2/ under the D-RULE
    # (2026-08-02), so they are resolved from _SQ2T_RESULTS instead.
    _SQ2T_PROC = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)
    _SQ2T_RESULTS = os.path.join(BASE_DIR, "output", "tables", "sq2")
    _SQ2T_OUTCOMES = ["CER", "CDI", "DII"]
    _SQ2T_SUMMARY_PATH = os.path.join(_SQ2T_RESULTS, "threshold_h3_summary.csv")
    _SQ2T_ROBUST_PATH  = os.path.join(_SQ2T_RESULTS, "threshold_h3_robustness.csv")
    _SQ2T_HBS_PATH     = os.path.join(_SQ2T_RESULTS, "threshold_h3_hbs.csv")

    # One colour per coverage-erosion margin, used identically in every sq2t figure so
    # a reader tracks CER across figures by colour alone. THE shared margin palette,
    # not a local copy: hoisted to MARGIN_COLORS in the style layer once the sq2I
    # national-rates figure needed the same three colours.
    _SQ2T_COLOUR = MARGIN_COLORS
    _SQ2T_MARGIN = {
        "CER": "extensive margin — policies lost",
        "CDI": "intensive margin — coverage per policy",
        "DII": "intensive margin — deductible per policy",
    }
    # Income terciles: THE shared tercile palette, not a local copy of it. These
    # three colours were spelled out here and matched nothing else in the file
    # until the global style layer (2026-08-03) made them the repo-wide mapping;
    # the constant now points at that mapping so the sq2t and sq2I tercile
    # figures cannot drift apart again.
    _SQ2T_TERCILE_COLOUR = dict(TERCILE_COLORS)
    _SQ2T_TERCILE_LABEL  = {"low": "Low income", "medium": "Mid income", "high": "High income"}

    _SQ2T_RERUN = ("run `python src/10_SQ2_threshold.py --mode final` first")


    def _sq2t_read(path: str, figure: str, hint: str = _SQ2T_RERUN):
        """Read a threshold artefact, or return None after saying which figure was
    skipped and what to run. A missing analysis output must never look like an
    empty result."""
        if not os.path.exists(path):
            print(f"  Skipped {figure}: missing {os.path.basename(path)} — {hint}.")
            return None
        return pd.read_parquet(path) if path.endswith(".parquet") else pd.read_csv(path)


    def _sq2t_summary_row(summary: pd.DataFrame, outcome: str):
        """The one summary row for *outcome*, or None when it did not estimate."""
        sel = summary[summary["outcome"] == outcome]
        if sel.empty:
            return None
        row = sel.iloc[0]
        if "estimation_ok" in sel.columns and not bool(row["estimation_ok"]):
            return None
        return row


    def _stage2_hook_draw_uncertainty(ax, row) -> None:
        """THE ONE PLACE Stage-2b threshold uncertainty would be drawn.

        STILL A NO-OP, AND NO LONGER FOR THE ORIGINAL REASON. D6 is resolved: the
        Hansen heteroskedastic LR confidence set is the approved and reported
        measure. What has not changed is that a SHADED BAND is the wrong picture
        for the sets these data produce. On the real samples the set covers the
        entire admissible support for CER and DII, and breaks into ~50 components
        for CDI; a band drawn between the outer bounds would assert exactly the
        localisation the criterion refused to grant.

        The LR profile panel already shows the set honestly, and shows more than a
        band could: the curve is plotted against its critical line, so a reader
        sees which gammas are accepted, where the rejected gaps are, and how flat
        the objective is. The summary table carries the bounds with
        tau_ci_n_components, tau_ci_disconnected and tau_ci_covers_full_support
        beside them.

        IF a band is ever wanted, implement it HERE and nowhere else -- every
        threshold panel already calls this with its axis and its summary row --
        and gate it on `tau_ci_ok and not tau_ci_disconnected and not
        tau_ci_covers_full_support`, so it can only ever be drawn for a set that
        actually is one interval.
        """
        return None


    def _sq2t_regime_lines(panel: pd.DataFrame):
        """The two fitted regime lines of one H3 panel, as functions of FIAR-in-percent
    returning outcome-in-percentage-points.

    Both lines are anchored at the SAME policy-weighted mean control contribution
    X'g = fitted − (α_r + β_r·FIAR), so the vertical gap between them at τ̂ is the
    model's level jump and not a difference in the controls the two regimes happen
    to average over.
    """
        fiar = panel["fiar"].to_numpy(dtype=float)
        wt = panel["weight"].to_numpy(dtype=float)
        fitted = panel["fitted"].to_numpy(dtype=float)
        a1, a2 = float(panel["alpha_below"].iloc[0]), float(panel["alpha_above"].iloc[0])
        b1, b2 = float(panel["beta_below"].iloc[0]),  float(panel["beta_above"].iloc[0])
        below = panel["regime_below"].to_numpy(dtype=bool)
        xg = np.where(below, fitted - (a1 + b1 * fiar), fitted - (a2 + b2 * fiar))
        offset = float(np.average(xg, weights=wt))
        # x arrives in PERCENT, coefficients are in ratio units -> /100 on the way in,
        # *100 on the way out.
        return (lambda x_pct: (a1 + offset + b1 * (x_pct / 100.0)) * 100.0,
                lambda x_pct: (a2 + offset + b2 * (x_pct / 100.0)) * 100.0,
                (a1, a2, b1, b2))


    def _sq2t_binned(panel: pd.DataFrame, n_bins: int = 30, trim=(1.0, 99.0)):
        """Policy-weighted mean outcome (pp) per equal-count FIAR bin (%), display-
    trimmed to *trim* percentiles. Returns (x, y, weight-per-bin, lo, hi)."""
        fiar = panel["fiar"].to_numpy(dtype=float) * 100.0
        val = panel["outcome_value"].to_numpy(dtype=float) * 100.0
        wt = panel["weight"].to_numpy(dtype=float)
        lo, hi = np.percentile(fiar, list(trim))
        disp = (fiar >= lo) & (fiar <= hi)
        edges = np.unique(np.quantile(fiar[disp], np.linspace(0.0, 1.0, n_bins + 1)))
        idx = np.clip(np.digitize(fiar, edges) - 1, 0, max(len(edges) - 2, 0))
        bx, by, bw = [], [], []
        for b in range(len(edges) - 1):
            m = disp & (idx == b)
            if int(m.sum()) < 5 or wt[m].sum() <= 0:
                continue
            bx.append(float(np.average(fiar[m], weights=wt[m])))
            by.append(float(np.average(val[m], weights=wt[m])))
            bw.append(float(wt[m].sum()))
        return np.array(bx), np.array(by), np.array(bw), float(lo), float(hi)


    def _sq2t_weighted_ecdf(values: np.ndarray, weights: np.ndarray):
        """Weighted ECDF of *values*: returns (sorted values, cumulative weight share)."""
        ok = np.isfinite(values) & np.isfinite(weights) & (weights > 0)
        v, w = values[ok], weights[ok]
        if v.size == 0:
            return np.array([]), np.array([])
        order = np.argsort(v)
        v, w = v[order], w[order]
        return v, np.cumsum(w) / w.sum()


    # %%
    # =============================================================
    # sq2t FIGURE 1: Hansen LR profile of the CER threshold, across the
    #                three coverage-erosion indicator scopes
    # =============================================================
    # HOW SHARPLY is the burden threshold identified? The summary table gives one
    # interval per outcome and no sense of the shape behind it. This plots Hansen
    # (2000)'s concentrated objective itself: the heteroskedasticity-robust
    # LR*_n(γ) = (SSE(γ) − SSE(τ̂)) / η̂², over the SAME trimmed grid the argmin was
    # taken on, for each of the three indicator scopes (CER extensive, CDI and DII
    # intensive). A deep, narrow well = a sharply located threshold; a flat trough =
    # a τ̂ the data barely prefer over its neighbours.
    #
    # TWO INTERVALS, DELIBERATELY BOTH SHOWN. The shaded band is Hansen's own LR
    # region {γ : LR*_n(γ) ≤ 7.35} (Table I, 95%), which assumes INDEPENDENT
    # observations. This project's primary interval is the county-block bootstrap,
    # drawn as the bar underneath, because NFIP take-up is correlated within a
    # county. Where the bootstrap bar is the wider of the two, that width IS the
    # result — the LR band is not a second opinion to choose between, it is the same
    # curve read under an assumption the data do not satisfy.
    _sq2t_lr = {o: _sq2t_read(os.path.join(_SQ2T_PROC, f"threshold_h3_lr_profile_{o}.parquet"),
                              "sq2t Figure 1 (Hansen LR profile)")
                for o in _SQ2T_OUTCOMES}
    _sq2t_lr = {o: d for o, d in _sq2t_lr.items() if d is not None and len(d)}

    if not _sq2t_lr:
        print("  Skipped sq2t Figure 1 (Hansen LR profile): no threshold_h3_lr_profile_*.parquet "
          f"— {_SQ2T_RERUN}.")
    else:
        _f1, _ax1 = plt.subplots(figsize=(10.2, 6.0))
        _crit = float(next(iter(_sq2t_lr.values()))["lr_critical_value"].iloc[0])
        _ymax_target = 0.0
        for _o in _SQ2T_OUTCOMES:
            if _o not in _sq2t_lr:
                continue
            _d = _sq2t_lr[_o].sort_values("gamma")
            _g = _d["gamma"].to_numpy(dtype=float) * 100.0
            _lr = _d["lr_robust"].to_numpy(dtype=float)
            _primary = _o == "CER"
            _ax1.plot(_g, _lr, color=_SQ2T_COLOUR[_o], lw=(2.8 if _primary else 1.5),
                      alpha=(1.0 if _primary else 0.55), zorder=(5 if _primary else 3),
                      label=f"{_o} — {_SQ2T_MARGIN[_o]}")
            _tau = float(_d["tau_hat"].iloc[0]) * 100.0
            _ax1.axvline(_tau, color=_SQ2T_COLOUR[_o], ls="--", lw=(1.5 if _primary else 0.9),
                         alpha=(0.9 if _primary else 0.45), zorder=2)
            # LR*(τ̂) = 0 BY CONSTRUCTION (τ̂ is the argmin of SSE over this grid), so
            # the marker doubles as a read-the-curve key: on a jagged profile the
            # minimum is otherwise easy to lose among the neighbouring dips.
            _ax1.plot([_tau], [0.0], marker="v", ms=8, color=_SQ2T_COLOUR[_o],
                      markeredgecolor="white", markeredgewidth=1.0, zorder=8,
                      clip_on=False)
            # Rotated and INSIDE the axes, low down: the band just above y=0 is the one
            # region no curve occupies, and the top edge belongs to the subtitle and
            # the legend.
            _ax1.annotate(f"τ̂ {_o} = {_tau:.2f}%", xy=(_tau, 0.055),
                          xycoords=("data", "axes fraction"), xytext=(4, 0),
                          textcoords="offset points", rotation=90, ha="left", va="bottom",
                          fontsize=7.8, color=_SQ2T_COLOUR[_o],
                          fontweight=("bold" if _primary else "normal"), zorder=9,
                          bbox=dict(boxstyle="round,pad=0.16", fc="white", ec="none", alpha=0.8))
            # y-window: keep the informative trough, not the far-field walls.
            _near = _lr[np.abs(_g - _tau) <= max(2.0, 0.35 * (np.nanmax(_g) - np.nanmin(_g)))]
            if _near.size:
                _ymax_target = max(_ymax_target, float(np.nanpercentile(_near, 95)))

        # NO UNCERTAINTY BAND IS SHADED HERE -- see _stage2_hook_draw_uncertainty
        # for why (the sets these data produce are full-support or disconnected,
        # and a band would claim a localisation the criterion refused). What IS
        # plotted is the LR profile against its critical line, from which the
        # accepted region can be read directly.
        _cer_lr = _sq2t_lr.get("CER")
        _ymax = max(_ymax_target, 3.0 * _crit)
        _lr_peak = max(float(np.nanmax(_d["lr_robust"].to_numpy())) for _d in _sq2t_lr.values())
        _lr_clipped = _lr_peak > _ymax
        _ax1.set_ylim(0.0, _ymax)
        if _cer_lr is not None:
            _stage2_hook_draw_uncertainty(_ax1, _cer_lr)
        _ax1.axhline(_crit, color="0.35", ls=":", lw=1.4, zorder=1)
        _ax1.annotate(f"Hansen (2000) Table I  c = {_crit:.2f}   "
                      f"(95% inversion threshold: LR*(\u03b3) at or below this line "
                      f"is accepted)",
                      xy=(0.995, _crit), xycoords=("axes fraction", "data"),
                      xytext=(0, 4), textcoords="offset points", ha="right", va="bottom",
                      fontsize=8, color="0.35", zorder=6)

        _ax1.set_xlabel("Candidate threshold γ  —  FIAR (% of household income)")
        _ax1.set_ylabel("LR*ₙ(γ)  —  heteroskedasticity-robust likelihood ratio\n"
                    "(0 at τ̂; higher = the data prefer τ̂ over γ)")
        _ax1.grid(True, alpha=0.22, zorder=0)
        _ax1.legend(loc="upper right", fontsize=8.0, framealpha=0.93)
        _f1.suptitle("Hansen profile across the three erosion indicators",
                     fontsize=STYLE_TITLE, fontweight="bold", y=0.98)
        _ax1.set_title("Concentrated objective over the trimmed grid, bivariate fully-switching model, "
                   "policy-weighted, CBO FIAR"
                       + (f" · y-axis windowed on the trough (peak LR*ₙ = {_lr_peak:.0f})"
                          if _lr_clipped else ""),
                       fontsize=STYLE_SUBTITLE, color="0.35")
        _f1.tight_layout()
        _sq2t_p1 = fig_path("sq2t_fig1_hansen_lr_profile.png")
        _f1.savefig(_sq2t_p1, dpi=150, bbox_inches="tight")
        plt.close(_f1)
        print(f"Saved: {_sq2t_p1}")


    # %%
    # =============================================================
    # sq2t FIGURE 2: the CER regime fit — where the break is, and what
    #                kind of break it is
    # =============================================================
    # The headline threshold picture for the extensive margin. Binned CER against
    # FIAR, with the two fitted regime lines from the primary fully-switching fit
    # overlaid and τ̂ marked as a bare point estimate (no uncertainty band: D6).
    #
    # The figure's job is to SHOW THE ESTIMATED FUNCTION -- f_below(q) and
    # f_above(q) -- and let the reader see both the change in slope and the gap
    # between the fitted values at τ̂. It is deliberately NOT a jump-versus-kink
    # classifier. Exactly one p-value appears on it, the confirmatory one-sided
    # slope test; the fitted-value difference is labelled as an estimate and
    # reader is not left to infer significance from the picture.
    _sq2t_sum = _sq2t_read(_SQ2T_SUMMARY_PATH, "sq2t Figure 2 (CER regime fit)")
    _sq2t_cer_panel = _sq2t_read(os.path.join(_SQ2T_PROC, "threshold_h3_panel_CER.parquet"),
                                 "sq2t Figure 2 (CER regime fit)")

    if _sq2t_sum is None or _sq2t_cer_panel is None or _sq2t_summary_row(_sq2t_sum, "CER") is None:
        print("  Skipped sq2t Figure 2 (CER regime fit): CER has no estimated threshold to draw.")
    else:
        _r2 = _sq2t_summary_row(_sq2t_sum, "CER")
        _p2panel = _sq2t_cer_panel
        _tau2 = float(_p2panel["tau_hat"].iloc[0]) * 100.0
        _line_lo, _line_hi, (_a1_2, _a2_2, _b1_2, _b2_2) = _sq2t_regime_lines(_p2panel)
        _bx2, _by2, _bw2, _xlo2, _xhi2 = _sq2t_binned(_p2panel)

        _f2, _ax2 = plt.subplots(figsize=(10.0, 6.0))
        _ax2.axhline(0.0, color="0.82", lw=0.9, zorder=0)
        # tau_hat as a BARE marker -- point estimate only, no uncertainty (D6).
        _stage2_hook_draw_uncertainty(_ax2, _r2)
        _ax2.axvline(_tau2, color="black", ls="--", lw=1.4, zorder=3,
                     label=f"τ̂ = {_tau2:.2f}% of income  (point estimate)")

        if _bw2.size:
            _ax2.scatter(_bx2, _by2, s=25 + 200 * (_bw2 / _bw2.max()), color="#5B8FB9",
                         alpha=0.75, edgecolor="white", linewidth=0.5, zorder=4,
                         label="policy-weighted binned CER  (marker ∝ policies in bin)")
        _g_lo = np.linspace(min(_xlo2, _bx2.min() if _bx2.size else _xlo2), _tau2, 100)
        _g_hi = np.linspace(_tau2, max(_xhi2, _bx2.max() if _bx2.size else _xhi2), 100)
        _s_lo = float(_r2.get("beta_below_per_0p1pp_fiar", _b1_2 * 0.1))
        _s_hi = float(_r2.get("beta_above_per_0p1pp_fiar", _b2_2 * 0.1))
        _ax2.plot(_g_lo, _line_lo(_g_lo), color="#2166ac", lw=2.8, zorder=5,
                  label=f"below τ̂:  {_s_lo:+.3f} pp CER per 0.1pp FIAR")
        _ax2.plot(_g_hi, _line_hi(_g_hi), color="#c0392b", lw=2.8, zorder=5,
                  label=f"above τ̂:  {_s_hi:+.3f} pp CER per 0.1pp FIAR")

        # STAGE 4B, DESCRIPTIVE ONLY. The two fitted values at tau_hat are marked
        # and their difference is stated as an ESTIMATE. No CI, no p-value, no
        # Holm result, no significance star and no significance wording -- the
        # discontinuity carries no inference by decision (D4, Stage 4B). The
        # figure's job is to show f_below(q) and f_above(q), not to classify.
        _y_lo2 = float(_r2.get("fitted_below_at_tau_pp", _line_lo(_tau2)))
        _y_hi2 = float(_r2.get("fitted_above_at_tau_pp", _line_hi(_tau2)))
        _ax2.scatter([_tau2, _tau2], [_y_lo2, _y_hi2], s=66, zorder=7,
                     facecolor="white", edgecolor="black", linewidth=1.6,
                     label="fitted value on each side at τ̂")
        _ax2.annotate("", xy=(_tau2, _y_hi2), xytext=(_tau2, _y_lo2),
                      arrowprops=dict(arrowstyle="<->", color="black", lw=1.7), zorder=6)
        _gap = float(_r2.get("estimated_level_discontinuity_pp", _y_hi2 - _y_lo2))
        _ax2.annotate(f"fitted above τ̂ = {_y_hi2:+.2f} pp\n"
                      f"fitted below τ̂ = {_y_lo2:+.2f} pp\n"
                      f"estimated difference = {_gap:+.2f} pp",
                      xy=(_tau2, (_y_lo2 + _y_hi2) / 2), xytext=(14, 0),
                      textcoords="offset points", va="center", fontsize=9, zorder=7)


        def _sq2t_p_phrase(p, label):
            """'<label>: p = x (supported/not)' — or an honest 'not tested' when the
        family was never run for this outcome."""
            if not np.isfinite(p):
                return f"{label}: not tested"
            return f"{label}: Holm p = {p:.3f} ({'supported' if p < 0.05 else 'not supported'})"

        # EXACTLY ONE p-value appears on this figure: the confirmatory one-sided
        # slope test. Delta-beta is quoted as a magnitude beside it. Nothing here
        # may attach a p to the fitted-value difference above.
        _slope_txt = _sq2t_p_phrase(
            float(_r2.get("slope_p_one_sided_holm", float("nan"))),
            "slope steepens: H₀ Δβ ≤ 0 (one-sided, Holm)")
        _dbeta = float(_r2.get("delta_beta_per_0p1pp_fiar", float("nan")))
        _dbeta_txt = (f"Δβ = {_dbeta:+.3f} pp per 0.1pp FIAR"
                      if np.isfinite(_dbeta) else "Δβ = n/a")
        _ax2.text(0.985, 0.035,
                  f"{_slope_txt}\n{_dbeta_txt}\nverdict: {_r2.get('outcome_h3_verdict', 'n/a')}",
                  transform=_ax2.transAxes, ha="right", va="bottom", fontsize=8.4,
                  bbox=dict(boxstyle="round", fc="white", ec="0.72", alpha=0.93), zorder=8)

        _ax2.set_xlabel("FIAR  —  median premium as % of median household income")
        _ax2.set_ylabel("CER  —  net policy erosion 2023→2024  (percentage points;\n"
                    "100 = every policy in the tract gone)")
        _ax2.grid(True, alpha=0.24, zorder=0)
        _ax2.legend(loc="upper left", fontsize=8.3, framealpha=0.93)
        # The title states what the existence test found, not what H3 wanted. Drawing
        # two regime lines through a split the data did not support is legitimate as
        # a picture of the fitted model, but calling it "the break" would not be.
        _supported2 = bool(_r2.get("threshold_supported", False))
        _f2.suptitle("The affordability break in flood-insurance market exit" if _supported2
                     else "Candidate affordability break in flood-insurance market exit "
                      "— existence NOT supported",
                     fontsize=STYLE_TITLE, fontweight="bold", y=0.98)
        _ax2.set_title(f"Hansen (2000) two-regime fit · {_r2.get('model_specification', '')} · "
                   f"policy-weighted · {_r2.get('fiar_definition', '')} FIAR · "
                   f"τ̂ = {_tau2:.2f}% of income · n = {int(_r2.get('n_tracts', 0)):,} tracts",
                       fontsize=STYLE_SUBTITLE, color="0.35")
        _f2.tight_layout()
        _sq2t_p2 = fig_path("sq2t_fig2_cer_regime_level_shift.png")
        _f2.savefig(_sq2t_p2, dpi=150, bbox_inches="tight")
        plt.close(_f2)
        # Console lines stay ASCII: this script runs on a cp1252 Windows console,
        # where a stray tau-hat or beta-subscript raises UnicodeEncodeError and kills
        # the run. The figures themselves carry the proper glyphs.
        print(f"Saved: {_sq2t_p2}  (tau_hat={_tau2:.2f}%  beta_below={_b1_2:+.3f}  "
          f"beta_above={_b2_2:+.3f}  fitted_gap={_gap:+.2f}pp [descriptive])")


    # %%
    # =============================================================
    # sq2t FIGURE 3: the H3-favourable slope sign is a specification
    #                artefact
    # =============================================================
    # H3 predicts β₂ − β₁ > 0: the FIAR→erosion slope STEEPENS above the threshold.
    # Whether the point estimate carries that sign turns out to depend on which
    # threshold specification is fitted — so this figure shows the whole 10b
    # robustness battery side by side rather than reporting the sign from the one
    # specification that happens to agree.
    #
    # The pre-registered rule fixes the verdict on the ★ primary row (partial
    # switching, policy-weighted, CBO FIAR) ex ante. Everything else is disclosure:
    # each variant's β₂−β₁ with its county-block bootstrap 95% CI, so "the sign
    # changes but every interval covers zero" is visible as such — a sign that moves
    # inside sampling noise is not a finding in either direction.
    #
    # imposed_cer_tau is omitted from the CER panel only: that variant imposes CER's
    # own τ̂ on CDI/DII and leaves CER's own fit untouched, so its CER row is the
    # primary row under another name.
    _sq2t_rob = _sq2t_read(_SQ2T_ROBUST_PATH, "sq2t Figure 3 (specification artefact)",
                           hint="run `python src/10b_SQ2_robustness.py` first")

    if _sq2t_rob is None or _sq2t_rob.empty:
        print("  Skipped sq2t Figure 3 (specification artefact): no robustness rows.")
    else:
        _SQ2T_VARIANT_ORDER = ["primary", "with_controls", "risk_controls_only", "unweighted",
                               "choi_fiar", "trim_0.10", "trim_0.20", "imposed_cer_tau",
                               "building_only"]
        _SQ2T_VARIANT_LABEL = {
            "primary":            "primary  ★\n(bivariate, policy-wt, CBO)",
            "with_controls":      "with controls\n(all four, fewer tracts)",
            "risk_controls_only": "risk controls only\n(SFHA + pre-FIRM)",
            "unweighted":         "unweighted OLS\n(average tract, not average policy)",
            "choi_fiar":          "Choi FIAR\n(mean premium / income)",
            "trim_0.10":          "trim 10%\n(looser grid)",
            "trim_0.20":          "trim 20%\n(tighter grid)",
            "imposed_cer_tau":    "CER's τ̂ imposed\n(no own break)",
            "building_only":      "building only\n(CDI/DII on building cover)",
        }
        # One ROW PER VARIANT, identical in all three panels, so a reader compares a
        # variant across margins by reading straight across. That is why sharey is on
        # — and why the row set may not be built per panel: shared axes share their
        # tick labels, so a panel that dropped a row would silently be relabelled by
        # whichever panel drew last. (It was: CER's rows carried DII's labels.)
        _f3, _axes3 = plt.subplots(1, 3, figsize=(16.4, 5.4), sharex=True, sharey=True)
        _n_pos_neg = {}
        _ys3 = np.arange(len(_SQ2T_VARIANT_ORDER))[::-1]
        for _ax3, _o3 in zip(_axes3, _SQ2T_OUTCOMES):
            _sub3 = _sq2t_rob[_sq2t_rob["outcome"] == _o3]
            _drawn3, _counted3 = 0, []
            for _y3, _v in zip(_ys3, _SQ2T_VARIANT_ORDER):
                _hit = _sub3[_sub3["variant"] == _v]
                if _hit.empty:
                    continue
                _h = _hit.iloc[0]
                if not bool(_h.get("estimation_ok", True)) or not np.isfinite(_h["delta_beta"]):
                    continue
                # Delta-beta with a +-1.96 HC0 interval. The pairs-bootstrap
                # percentile CI it replaces is gone with that bootstrap; this is a
                # normal-theory interval on the SAME contrast the one-sided test
                # uses, drawn to show magnitude and precision, not to add a second
                # test. The confirmatory decision is slope_increase_supported.
                _bd = float(_h["delta_beta"])
                _se = float(_h.get("delta_beta_se", float("nan")))
                _cl, _ch = (_bd - 1.96 * _se, _bd + 1.96 * _se)
                _drawn3 += 1
                # imposed_cer_tau leaves CER's OWN fit untouched (it only imposes CER's
                # tau on CDI/DII), so CER's row there IS the primary row. Shown greyed
                # and excluded from the sign tally rather than dropped, which would
                # break the shared row grid.
                _dup3 = (_o3 == "CER" and _v == "imposed_cer_tau")
                _primary3 = _v == "primary"
                if _dup3:
                    _ax3.plot([_bd], [_y3], marker="o", ms=6, mfc="none", mec="0.65",
                              mew=1.2, zorder=3)
                    _ax3.annotate("= primary by construction", xy=(_bd, _y3), xytext=(9, 0),
                                  textcoords="offset points", va="center", fontsize=6.3,
                                  color="0.55")
                    continue
                _counted3.append(_bd)
                _col3 = "#c0392b" if _bd > 0 else "#1f4e79"
                _xerr = ([[max(_bd - _cl, 0.0)], [max(_ch - _bd, 0.0)]]
                         if np.isfinite(_cl) and np.isfinite(_ch) else None)
                _ax3.errorbar(_bd, _y3, xerr=_xerr, fmt=("D" if _primary3 else "o"),
                              color=_col3, ms=(9 if _primary3 else 6.5), capsize=3.5,
                              lw=(2.1 if _primary3 else 1.4), zorder=(4 if _primary3 else 3),
                              markeredgecolor=("black" if _primary3 else "none"),
                              markeredgewidth=(1.1 if _primary3 else 0))
                if bool(_h.get("slope_change_supported", False)):
                    _ax3.annotate("significant", xy=(_bd, _y3), xytext=(0, -13),
                                  textcoords="offset points", ha="center", fontsize=6.4,
                                  color=_col3, fontweight="bold")
            if not _drawn3:
                _ax3.set_title(f"{_o3} — no estimated variants", fontsize=STYLE_PANEL)
                continue
            _ax3.axvline(0.0, color="black", lw=1.1, ls="--", zorder=2)
            _ax3.grid(True, axis="x", alpha=0.24, zorder=0)
            _pos = sum(1 for _bd in _counted3 if _bd > 0)
            _n_pos_neg[_o3] = (_pos, len(_counted3) - _pos, len(_counted3))
            _ax3.set_title(f"{_o3} — {_SQ2T_MARGIN[_o3]}\n"
                       f"H3-favourable sign in {_pos} of {len(_counted3)} specifications",
                           fontsize=STYLE_PANEL, color=_SQ2T_COLOUR[_o3])
            _ax3.set_xlabel("β₂ − β₁   (> 0 ⇒ steeper above τ̂, as H3 predicts)")
        _axes3[0].set_yticks(_ys3)
        _axes3[0].set_yticklabels([_SQ2T_VARIANT_LABEL.get(_v, _v) for _v in _SQ2T_VARIANT_ORDER],
                                  fontsize=7.4)
        _axes3[0].set_ylim(-0.7, len(_SQ2T_VARIANT_ORDER) - 0.3)
        # Shade the H3-favourable half-plane once the shared x-limits are settled.
        for _ax3 in _axes3:
            _x0, _x1 = _ax3.get_xlim()
            if _x1 > 0:
                _ax3.axvspan(0, _x1, color="#c0392b", alpha=0.045, zorder=0)
        _f3.suptitle("The H3-favourable slope sign is a specification artefact, not a result",
                     fontsize=STYLE_TITLE, fontweight="bold", y=0.99)
        _f3.text(0.5, 0.925,
                 "β₂ − β₁ under every variant of the 10b robustness battery, with county-block "
             "bootstrap 95% CIs. ★ = the pre-registered primary, fixed before estimation; "
             "every other row is disclosure, not a candidate headline.",
                 ha="center", va="top", fontsize=8.4, color="#4a545d")
        _f3.tight_layout(rect=(0, 0, 1, 0.90))
        _sq2t_p3 = fig_path("sq2t_fig3_h3_sign_specification_artifact.png")
        _f3.savefig(_sq2t_p3, dpi=150, bbox_inches="tight")
        plt.close(_f3)
        print(f"Saved: {_sq2t_p3}")
        for _o3, (_p, _n, _t) in _n_pos_neg.items():
            print(f"  {_o3}: beta_above-beta_below > 0 in {_p}/{_t} specs, < 0 in {_n}/{_t}")


    # %%
    # =============================================================
    # sq2t FIGURE 4: do the three margins break in the same place?
    # =============================================================
    # CER's threshold is the headline, but it is only one of three margins a
    # household under affordability pressure can move on: drop the policy (CER),
    # buy less cover (CDI), or take a bigger deductible (DII). If the same
    # affordability constraint drives all three, their breaks should sit close
    # together; if CER's τ̂ is picking up something specific to exit, they will not.
    #
    # Each outcome is estimated with its OWN threshold — CER's τ̂ is never imposed
    # here — and CER's τ̂ is repeated in every panel as the grey reference line, so
    # the comparison is visible panel by panel. The strip underneath puts the three
    # τ̂ with their county-block CIs on one shared FIAR axis, which is where
    # "consistent" or "not consistent" is actually decided: overlapping intervals,
    # not similar-looking curves.
    #
    # An outcome whose existence test did NOT survive Holm gets a single linear fit
    # and its candidate split drawn faintly and labelled as such. A τ̂ that was never
    # established is not drawn as though it had been.
    _sq2t_panels4 = {}
    for _o4 in _SQ2T_OUTCOMES:
        _pth4 = os.path.join(_SQ2T_PROC, f"threshold_h3_panel_{_o4}.parquet")
        if os.path.exists(_pth4):
            _sq2t_panels4[_o4] = pd.read_parquet(_pth4)

    if _sq2t_sum is None or not _sq2t_panels4:
        print("  Skipped sq2t Figure 4 (margin consistency): "
          f"need threshold_h3_summary.csv + threshold_h3_panel_*.parquet — {_SQ2T_RERUN}.")
    else:
        _cer_row4 = _sq2t_summary_row(_sq2t_sum, "CER")
        _cer_tau4 = float(_cer_row4["tau_hat"]) * 100.0 if _cer_row4 is not None else float("nan")

        _f4 = plt.figure(figsize=(15.6, 6.6))
        _gs4 = _GridSpec(2, 3, figure=_f4, height_ratios=[3.1, 1.0], hspace=0.42, wspace=0.24)
        _axes4 = [_f4.add_subplot(_gs4[0, i]) for i in range(3)]
        _ax_strip = _f4.add_subplot(_gs4[1, :])

        _tau_rows4 = []
        for _ax4, _o4 in zip(_axes4, _SQ2T_OUTCOMES):
            _r4 = _sq2t_summary_row(_sq2t_sum, _o4)
            if _r4 is None or _o4 not in _sq2t_panels4:
                _ax4.set_title(f"{_o4} — estimation failed", fontsize=STYLE_PANEL)
                _ax4.axis("off")
                continue
            _p4 = _sq2t_panels4[_o4]
            _bx4, _by4, _bw4, _xlo4, _xhi4 = _sq2t_binned(_p4, n_bins=25)
            _ax4.scatter(_bx4, _by4, s=17, color="#bfc7d1", zorder=1,
                         label="policy-weighted binned mean")
            _supported4 = bool(_r4["threshold_supported"])
            _tau4 = float(_r4["tau_hat"]) * 100.0 if np.isfinite(_r4["tau_hat"]) else float("nan")
            if _supported4:
                _lo4, _hi4 = _sq2t_regime_lines(_p4)[:2]
                _xs_lo = np.linspace(_xlo4, _tau4, 120)
                _xs_hi = np.linspace(_tau4, _xhi4, 120)
                _sl = float(_r4.get("beta_below_per_0p1pp_fiar", float("nan")))
                _sh = float(_r4.get("beta_above_per_0p1pp_fiar", float("nan")))
                _ax4.plot(_xs_lo, _lo4(_xs_lo), color="#2166ac", lw=2.4, zorder=4,
                          label=f"below τ̂ ({_sl:+.3f} pp / 0.1pp)")
                _ax4.plot(_xs_hi, _hi4(_xs_hi), color="#c0392b", lw=2.4, zorder=4,
                          label=f"above τ̂ ({_sh:+.3f} pp / 0.1pp)")
                # No uncertainty band (D6): tau_hat is a bare point estimate here
                # too, and the hook is the single place an approved Stage-2 object
                # would be drawn.
                _stage2_hook_draw_uncertainty(_ax4, _r4)
                _tau_rows4.append((_o4, _tau4, float("nan"), float("nan"), True))
                _ax4.axvline(_tau4, color="#111111", lw=1.4, ls="--", zorder=3,
                             label=f"τ̂ = {_tau4:.2f}% (point estimate)")
                # Descriptive point-estimate pattern -- no significance gate.
                _status4 = str(_r4.get("pattern_label", ""))
            else:
                _fiar4 = _p4["fiar"].to_numpy(dtype=float) * 100.0
                _val4 = _p4["outcome_value"].to_numpy(dtype=float) * 100.0
                _coef4 = np.polyfit(_fiar4, _val4, 1)
                _xs4 = np.linspace(_xlo4, _xhi4, 120)
                _ax4.plot(_xs4, np.polyval(_coef4, _xs4), color="#555555", lw=2.0, zorder=4,
                          label="single linear fit")
                if np.isfinite(_tau4):
                    _ax4.axvline(_tau4, color="#9aa0a6", lw=1.0, ls=":", zorder=2,
                                 label="candidate split (existence not supported)")
                    _tau_rows4.append((_o4, _tau4, float("nan"), float("nan"), False))
                # The verdict already says "no threshold evidence" here; repeating
                # a descriptive pattern beside it would just say it twice.
                _status4 = ""
            # CER's break, repeated in every panel as the common reference.
            if np.isfinite(_cer_tau4) and _o4 != "CER":
                _ax4.axvline(_cer_tau4, color="#8a6d3b", lw=1.3, ls="-.", alpha=0.85, zorder=3,
                             label=f"CER's τ̂ = {_cer_tau4:.2f}% (reference)")
            _ax4.set_title(f"{_o4} — {_r4['outcome_h3_verdict']}"
                           + (f"\n{_status4}" if _status4 else ""), fontsize=STYLE_PANEL)
            _ax4.set_xlabel("FIAR (% of household income)")
            _ax4.set_ylabel(f"{_o4} (percentage points)")
            _ax4.grid(True, alpha=0.2, zorder=0)
            _ax4.legend(fontsize=6.3, loc="best", framealpha=0.9)

        # --- the strip: all three τ̂ on ONE axis, which is where consistency is read ---
        if _tau_rows4:
            _ys_strip = np.arange(len(_tau_rows4))[::-1]
            for _y, (_o4, _t4, _cl4, _ch4, _supp4) in zip(_ys_strip, _tau_rows4):
                _xerr4 = ([[max(_t4 - _cl4, 0.0)], [max(_ch4 - _t4, 0.0)]]
                          if np.isfinite(_cl4) and np.isfinite(_ch4) else None)
                _ax_strip.errorbar(_t4, _y, xerr=_xerr4, fmt="o",
                                   color=_SQ2T_COLOUR[_o4], ms=9, capsize=4.5, lw=2.2,
                                   alpha=(1.0 if _supp4 else 0.4), zorder=3)
                _ax_strip.annotate(f"{_t4:.2f}%", xy=(_t4, _y), xytext=(0, 9),
                                   textcoords="offset points", ha="center", fontsize=8,
                                   color=_SQ2T_COLOUR[_o4], fontweight="bold")
            if np.isfinite(_cer_tau4):
                _ax_strip.axvline(_cer_tau4, color="#8a6d3b", lw=1.3, ls="-.", alpha=0.85, zorder=1)
            _ax_strip.set_yticks(_ys_strip)
            _ax_strip.set_yticklabels(
                [f"{_o4}{'' if _supp4 else '  (existence not supported)'}"
                 for _o4, _, _, _, _supp4 in _tau_rows4], fontsize=8.4)
            _ax_strip.set_ylim(-0.7, len(_tau_rows4) - 0.3)
            _ax_strip.grid(True, axis="x", alpha=0.25, zorder=0)
            _ax_strip.set_xlabel("Estimated threshold τ̂ with 95% county-block CI  —  "
                             "FIAR (% of household income)")
            _ax_strip.set_title("Overlapping intervals ⇒ the margins break at a common burden level; "
                            "disjoint intervals ⇒ they do not", fontsize=STYLE_SUBTITLE, color="0.35")

        _f4.suptitle("Do the three coverage-erosion margins break at the same burden level?",
                     fontsize=STYLE_TITLE, fontweight="bold", y=0.985)
        _sq2t_p4 = fig_path("sq2t_fig4_margin_consistency_at_cer_break.png")
        _f4.savefig(_sq2t_p4, dpi=150, bbox_inches="tight")
        plt.close(_f4)
        print(f"Saved: {_sq2t_p4}")


    # %%
    # =============================================================
    # sq2t FIGURE 5: who is actually at the threshold — the household
    #                burden-share distribution
    # =============================================================
    # τ̂ is a tract-level ratio; it says nothing on its own about how many HOUSEHOLDS
    # it puts under strain. The HBS(tau*) section of 10_SQ2_threshold.py translates it: Y* =
    # median premium / τ̂ is the income at which a household's premium reaches the
    # threshold, and HBS(τ̂) is the share of the tract's B19001 households below Y*.
    #
    # LEFT — the full policy-weighted distribution of tract HBS, split by
    # NEIGHBOURHOOD income tercile, as ECDFs. A curve lying to the RIGHT means more
    # of that tercile's tracts have a large burdened share. The distribution is shown
    # rather than three means because the means alone cannot distinguish "uniformly
    # somewhat burdened" from "a burdened tail".
    #
    # RIGHT — the additive split of the SAME burdened households by their OWN B19001
    # income bracket (<35k / 35-100k / ≥100k), stacked so each bar sums to that
    # tercile's policy-weighted mean HBS. This is the distributional claim: the
    # threshold binds on low-income households even in tracts that are not
    # low-income on the whole.
    #
    # The two cuts are DIFFERENT and are labelled as such — left groups whole tracts
    # by neighbourhood median income, right partitions households by their own income.
    _sq2t_hbs = _sq2t_read(_SQ2T_HBS_PATH, "sq2t Figure 5 (household burden share)")

    if _sq2t_hbs is None or _sq2t_hbs.empty:
        print("  Skipped sq2t Figure 5 (household burden share): no threshold_h3_hbs.csv.")
    else:
        _tau5 = float(_sq2t_hbs["tau_hat"].iloc[0]) * 100.0
        _f5, (_ax5a, _ax5b) = plt.subplots(1, 2, figsize=(14.0, 5.6),
                                           gridspec_kw={"width_ratios": [1.25, 1.0]})

        # --- LEFT: weighted ECDF of tract HBS by neighbourhood income tercile ---
        _legend5 = []
        for _g5 in ("low", "medium", "high"):
            _sub5 = _sq2t_hbs[_sq2t_hbs["income_tercile"] == _g5]
            if _sub5.empty:
                continue
            _v5, _c5 = _sq2t_weighted_ecdf(_sub5["HBS"].to_numpy(dtype=float),
                                           _sub5["weight"].to_numpy(dtype=float))
            if _v5.size == 0:
                continue
            _ax5a.step(_v5, _c5, where="post", color=_SQ2T_TERCILE_COLOUR[_g5], lw=2.4, zorder=3)
            _med5 = float(np.interp(0.5, _c5, _v5))
            _ax5a.plot([_med5], [0.5], marker="o", ms=7, color=_SQ2T_TERCILE_COLOUR[_g5],
                       markeredgecolor="white", markeredgewidth=1.1, zorder=5)
            _legend5.append(_L2D([], [], color=_SQ2T_TERCILE_COLOUR[_g5], lw=2.4,
                                 label=f"{_SQ2T_TERCILE_LABEL[_g5]}  (n={len(_sub5):,} tracts, "
                                   f"median HBS {_med5:.2f})"))
        _ax5a.axhline(0.5, color="0.8", lw=0.9, ls=":", zorder=1)
        _ax5a.set_xlim(0, 1)
        _ax5a.set_ylim(0, 1)
        _ax5a.xaxis.set_major_formatter(mticker.PercentFormatter(xmax=1.0, decimals=0))
        _ax5a.yaxis.set_major_formatter(mticker.PercentFormatter(xmax=1.0, decimals=0))
        _ax5a.set_xlabel("HBS(τ̂)  —  share of the tract's households whose premium\n"
                     "would reach τ̂ of their income")
        _ax5a.set_ylabel("cumulative share of policies")
        _ax5a.grid(True, alpha=0.24, zorder=0)
        if _legend5:
            _ax5a.legend(handles=_legend5, loc="lower right", fontsize=8.2, framealpha=0.93)
        _ax5a.set_title("Distribution across tracts, by NEIGHBOURHOOD income tercile\n"
                    "(policy-weighted ECDF; ● = weighted median)", fontsize=STYLE_PANEL)

        # --- RIGHT: additive B19001-bracket split, stacked to the tercile mean HBS ---
        # Dollar signs are ESCAPED: matplotlib reads a $...$ pair as mathtext, which
        # silently italicised the middle label's "35k – 100k".
        #
        # PALETTE GUARD (2026-08-03). This panel's three colours were #C62828 /
        # #EF9A4D / #8fa8bf — two of them the tercile red and amber. That made the
        # figure look as though its two panels split the same variable three ways,
        # which is the exact misreading the "DIFFERENT cuts" note above exists to
        # prevent: LEFT groups whole tracts by NEIGHBOURHOOD income tercile, RIGHT
        # partitions the burdened households by their OWN B19001 bracket. Two
        # dimensions, not two definitions of one.
        # The household-BRACKET palette is therefore three shades of ONE hue
        # (purple), deliberately outside TERCILE_COLORS' red-amber-green: a single
        # hue reads as "one ordered variable", and a hue no tercile figure uses
        # says "and it is not that variable". TERCILE_COLORS stays on the tercile
        # dimension only — the left panel's curves and this panel's x tick labels.
        _brackets5 = [("HBS_low",  r"< \$35k",          "#4A1486"),   # darkest
                      ("HBS_mid",  r"\$35k – \$100k",   "#807DBA"),
                      ("HBS_high", r"≥ \$100k",         "#BCBDDC")]   # lightest
        _groups5 = [_g for _g in ("low", "medium", "high")
                    if not _sq2t_hbs[_sq2t_hbs["income_tercile"] == _g].empty]
        _xs5 = np.arange(len(_groups5))
        _bottom5 = np.zeros(len(_groups5))
        _totals5 = np.zeros(len(_groups5))
        for _col5, _lab5, _c5b in _brackets5:
            _vals5 = []
            for _g5 in _groups5:
                _sub5 = _sq2t_hbs[_sq2t_hbs["income_tercile"] == _g5]
                _v = _sub5[_col5].to_numpy(dtype=float)
                _w = _sub5["weight"].to_numpy(dtype=float)
                _ok = np.isfinite(_v) & np.isfinite(_w) & (_w > 0)
                _vals5.append(float(np.sum(_v[_ok] * _w[_ok]) / np.sum(_w[_ok])) if _ok.any() else 0.0)
            _vals5 = np.array(_vals5)
            _ax5b.bar(_xs5, _vals5, bottom=_bottom5, color=_c5b, edgecolor="white",
                      linewidth=0.9, zorder=3, label=f"households earning {_lab5}")
            for _x, _v, _b in zip(_xs5, _vals5, _bottom5):
                if _v > 0.03:
                    _ax5b.text(_x, _b + _v / 2, f"{_v:.2f}", ha="center", va="center",
                               fontsize=8.4, color="white", fontweight="bold", zorder=4)
            _bottom5 = _bottom5 + _vals5
            _totals5 = _bottom5
        for _x, _t in zip(_xs5, _totals5):
            _ax5b.text(_x, _t, f"HBS = {_t:.2f}", ha="center", va="bottom",
                       fontsize=9, fontweight="bold")
        _ax5b.set_xticks(_xs5)
        _ax5b.set_xticklabels([_SQ2T_TERCILE_LABEL[_g] for _g in _groups5], fontsize=9)
        # The x labels here ARE the tercile dimension — each bar is one
        # neighbourhood-income tercile — so they carry TERCILE_COLORS, tying this
        # panel's bars back to the left panel's curves. The bar SEGMENTS are the
        # household-bracket dimension and keep the purple ramp above. One figure,
        # two variables, two palettes, and the labels say which is which.
        for _tick5, _g in zip(_ax5b.get_xticklabels(), _groups5):
            _tick5.set_color(_SQ2T_TERCILE_COLOUR[_g])
            _tick5.set_fontweight("bold")
        _ax5b.set_ylim(0, max(float(_totals5.max()) * 1.20, 0.1) if _totals5.size else 1.0)
        _ax5b.set_ylabel("policy-weighted mean HBS(τ̂)")
        _ax5b.grid(True, axis="y", alpha=0.24, zorder=0)
        _ax5b.legend(loc="upper right", fontsize=8.2, framealpha=0.93)
        _ax5b.set_title("Which households make up that burden, by their OWN income\n"
                    "(additive B19001 split; segments sum to the bar)", fontsize=STYLE_PANEL)

        _f5.suptitle(f"Who sits above the affordability threshold? "
                 f"Household burden share at τ̂ = {_tau5:.2f}% of income",
                     fontsize=STYLE_TITLE, fontweight="bold", y=0.99)
        _f5.text(0.5, 0.905,
                 "Left and right use DIFFERENT cuts: left groups whole tracts by neighbourhood "
             "median income; right partitions the burdened households by their own B19001 "
             f"bracket. Source: threshold_h3_hbs.csv ({len(_sq2t_hbs):,} tracts, "
             f"{_sq2t_hbs['premium_column'].iloc[0]} / τ̂).",
                 ha="center", va="top", fontsize=7.8, color="#8a8f96")
        _f5.tight_layout(rect=(0, 0, 1, 0.885))
        _sq2t_p5 = fig_path("sq2t_fig5_household_burden_share_distribution.png")
        _f5.savefig(_sq2t_p5, dpi=150, bbox_inches="tight")
        plt.close(_f5)
        print(f"Saved: {_sq2t_p5}")


    # %%
    #############################################################
    # FIGURES SQ3 COMPARISON — FL vs AZ / risk-vs-burden / flood-risk geography
    #############################################################


    # ==========================================================================
    # GROUP 4/5 — SQ3: geography (state contrasts, flood risk, premium maps)
    # ==========================================================================
    # FL / AZ / IL contrasts, the NRI flood-risk maps, and the NFIP premium
    # choropleths. The state-level and EAL maps are appendix/sq3; the all-tracts
    # premium maps are appendix/sq1 — the >=10-policy twins beside them are the
    # SQ3 evidence. Two of these blocks draw into two groups at once, which is why
    # the registry, not the code order, is what decides where a figure lands.

    # %%
    # =============================================================
    # FIGURE: FL vs AZ and IL within the national FIAR distribution (H4)
    # =============================================================
    # Two-panel "where does the case state sit nationally vs each comparison state"
    # figure for H4 (case = FL; comparisons = AZ, IL — SQ3 state-comparison set).
    #   LEFT  — policy-weighted ECDFs of FIAR_median for every compared state in the
    #           latest analysis year, with the national policy-weighted P50/P90 as
    #           vertical reference lines. Reads how each state's whole burden
    #           distribution lines up against the national one.
    #   RIGHT — each state's median national rank (equal-tract-weighted, the
    #           CBO-comparable H4 headline) with its bootstrap 95% CI. An inset plots
    #           the FL-minus-<comparison> gap against zero (one row per comparison
    #           state) so a gap CI touching zero (gap no longer distinguishable from
    #           zero) is visible directly; faint earlier-year markers show the
    #           year-over-year compression.
    #
    # Rank methodology mirrors 11_SQ3_statecomparison.py Step H exactly (policy_weighted_rank +
    # equal-tract-weighted median). The gap point estimate and CI are read from
    # fiar_h4_fl_az_il_rank_test.csv so the numbers match the thesis test verbatim (the
    # PRIMARY comparison state keeps unsuffixed columns; additional comparison states
    # carry a "_<STATE>" suffix); only the per-state level CIs (not stored in any CSV)
    # are bootstrapped here.

    _FLAZ_LATEST   = max(YEARS)
    _FLAZ_CASE     = "FL"                       # case (high-burden) state
    _FLAZ_CMP      = ["AZ", "IL"]               # comparison states; [0] is primary (unsuffixed cols)
    _FLAZ_STATES   = [_FLAZ_CASE, *_FLAZ_CMP]   # case first, then comparisons (top-to-bottom order)
    _FLAZ_COLORS   = {"FL": "#1f77b4", "AZ": "#d95f02", "IL": "#2ca02c"}  # FL blue / AZ orange / IL green
    _FLAZ_NBOOT    = 5_000
    _FLAZ_SEED     = 42
    _PROC_DIR_FLAZ = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)


    # _flaz_gap_cols() lived here until 2026-08-03: it resolved the suffixed column
    # names of fiar_h4_fl_az_il_rank_test.csv for the FL-minus-comparison gap
    # inset. The inset is gone (see the RIGHT panel note below) and nothing else in
    # this file reads that table, so the helper went with its only caller. The gap
    # test itself is unaffected — it is a table result the chapter reports in text.


    def _policy_weighted_rank(fiar: np.ndarray, weights: np.ndarray) -> np.ndarray:
        """Per-tract percentile rank (0-100) in the policy-weighted national
    distribution. Identical construction to
    11_SQ3_statecomparison.py::policy_weighted_rank."""
        rank  = np.full(fiar.shape, np.nan, dtype=float)
        valid = np.isfinite(fiar) & np.isfinite(weights) & (weights > 0)
        v_fiar, v_w = fiar[valid], weights[valid]
        sorter   = np.argsort(v_fiar)
        w_sorted = v_w[sorter]
        cum      = np.cumsum(w_sorted)
        cum_mid  = (cum - 0.5 * w_sorted) / cum[-1]
        valid_ranks = np.empty_like(cum_mid)
        valid_ranks[sorter] = cum_mid * 100.0
        rank[valid] = valid_ranks
        return rank


    def _pw_ecdf(values: np.ndarray, weights: np.ndarray):
        """Policy-weighted ECDF: sorted values and cumulative policy share."""
        order = np.argsort(values)
        xs    = values[order]
        cw    = np.cumsum(weights[order]) / weights.sum()
        # Prepend a (xs[0], 0) anchor so the step starts on the axis.
        return np.concatenate([[xs[0]], xs]), np.concatenate([[0.0], cw])


    # --- Load per-year FL/AZ tract ranks + national percentiles + gap CIs --------
    _flaz_ranks: dict[int, dict[str, np.ndarray]] = {}
    _flaz_ecdf:  dict[str, tuple] = {}
    for _yr in YEARS:
        _dff = pd.read_parquet(
            os.path.join(_PROC_DIR_FLAZ, f"fiar_tract_B19013_{_yr}.parquet"),
            columns=["propertyState", "FIAR_median", "n_policies"],
        )
        _ranks = _policy_weighted_rank(
            _dff["FIAR_median"].to_numpy(dtype=float),
            _dff["n_policies"].to_numpy(dtype=float),
        )
        _flaz_ranks[_yr] = {}
        for _st in _FLAZ_STATES:
            _m = (_dff["propertyState"] == _st).to_numpy() & np.isfinite(_ranks)
            _flaz_ranks[_yr][_st] = _ranks[_m]
            if _yr == _FLAZ_LATEST:
                _sub = _dff[(_dff["propertyState"] == _st)
                            & _dff["FIAR_median"].notna()
                            & (_dff["n_policies"] > 0)]
                _flaz_ecdf[_st] = _pw_ecdf(
                    _sub["FIAR_median"].to_numpy(dtype=float),
                    _sub["n_policies"].to_numpy(dtype=float),
                )

    _np_df   = pd.read_csv(_require_sq1_primary(_SQ1_PCT_CSV))
    _np_row  = _np_df[_np_df["year"] == _FLAZ_LATEST].iloc[0]
    _nat_p50 = float(_np_row["P50"])
    _nat_p90 = float(_np_row["P90"])

    # A7 FIX (2026-08-03). The per-state median-rank CIs are READ, not resampled
    # here. This block used to run a 5,000-replicate bootstrap inside the figure —
    # an inferential quantity produced by a drawing script, present in no table and
    # under no baseline, which the step-2.0 legitimacy audit reported. It now lives
    # in 11_SQ3_statecomparison.compute_state_rank_levels_ci and arrives as a CSV.
    # The estimator did not change: the upstream function reproduces these numbers
    # bit for bit (checked once against the deleted code).
    _rank_ci_df = pd.read_csv(os.path.join(BASE_DIR, "output", "tables", "sq3",
                                           "fl_az_il",
                                           "fiar_h4_state_rank_levels_ci.csv"))
    _flaz_ci: dict[int, dict[str, tuple]] = {
        _yr: {
            str(_r["state"]): (float(_r["median_rank"]),
                               float(_r["ci_lo"]), float(_r["ci_hi"]))
            for _, _r in _rank_ci_df[_rank_ci_df["year"] == _yr].iterrows()
        }
        for _yr in YEARS
    }
    # The artefact must cover every state and year this figure draws; a missing
    # row would otherwise surface as a KeyError deep in the drawing code, or —
    # worse — as a silently absent marker.
    for _yr in YEARS:
        _missing_ci = [s for s in _FLAZ_STATES if s not in _flaz_ci[_yr]]
        if _missing_ci:
            raise KeyError(
                f"fiar_h4_state_rank_levels_ci.csv has no {_yr} row for "
                f"{', '.join(_missing_ci)}. Re-run "
                f"`python src/11_SQ3_statecomparison.py`.")
    # ANNOTATION ASSERT: the drawn point estimate is a median this figure could
    # also compute from the tract file it already has open. Checking the artefact
    # against that recomputation is what stops a stale CSV from being drawn as
    # though it described this run's data.
    for _yr in YEARS:
        for _st in _FLAZ_STATES:
            _assert_drawn("sq3_fl_az_il_national_distribution",
                          f"{_st} {_yr} median national rank",
                          float(np.median(_flaz_ranks[_yr][_st])),
                          _flaz_ci[_yr][_st][0], tol=5e-4)

    # --- Draw ---------------------------------------------------------------------
    fig, (axL, axR) = plt.subplots(1, 2, figsize=(14, 6))

    # LEFT: policy-weighted ECDFs -------------------------------------------------
    for _st in _FLAZ_STATES:
        _x, _y = _flaz_ecdf[_st]
        axL.step(_x * 100, _y, where="post", color=_FLAZ_COLORS[_st], lw=2.2,
                 label=f"{_st}  (n = {len(_flaz_ranks[_FLAZ_LATEST][_st]):,} tracts)")

    for _pval, _plab in [(_nat_p50, "National P50"), (_nat_p90, "National P90")]:
        axL.axvline(_pval * 100, color="0.35", ls="--", lw=1.3, zorder=1)
        axL.text(_pval * 100 - 0.07, 0.55, f"{_plab} = {_pval*100:.2f}%", rotation=90,
                 ha="right", va="center", fontsize=8.5, color="0.35",
                 bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.75))

    axL.set_xlim(0, 4.5)
    axL.set_ylim(0, 1.0)
    axL.set_xticks([0, 1, 2, 3, 4])
    axL.set_xlabel("FIAR")
    axL.set_ylabel("Policy-weighted cumulative share of policies")
    axL.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.0f}%"))
    axL.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.0%}"))
    axL.grid(True, alpha=0.25)
    # The legend title says what the curves ARE in words rather than naming the
    # estimator: "Policy-weighted ECDF" told a reader who already knew what an
    # ECDF is something they could see, and told everyone else nothing.
    axL.legend(loc="lower right", fontsize=STYLE_LEGEND,
               title=f"Cumulative share of policies, {_FLAZ_LATEST}")
    axL.set_title(f"Where the compared states sit in the national burden distribution ({_FLAZ_LATEST})",
                  fontsize=STYLE_PANEL)

    # RIGHT: median national rank with 95% CI -------------------------------------
    # One row per state, case state on top, comparison states below (in config
    # order). The band at the bottom used to hold a FL-minus-comparison gap inset;
    # it was removed on 2026-08-03 (author). The inset put a second, differently
    # scaled axis inside the panel to show a difference the three intervals beside
    # it already show by overlapping or not, and the gap test it drew is a table
    # result (fiar_h4_fl_az_il_rank_test.csv) that the chapter reports in text.
    _n_st   = len(_FLAZ_STATES)
    _ypos   = {_st: (_n_st - _i) for _i, _st in enumerate(_FLAZ_STATES)}  # FL top, then comparisons
    _dy     = 0.16  # vertical offset for the faint earlier-year markers
    _earlier, _latest = min(YEARS), max(YEARS)

    for _st in _FLAZ_STATES:
        # latest year (solid)
        _pt, _lo, _hi = _flaz_ci[_latest][_st]
        axR.errorbar(_pt, _ypos[_st], xerr=[[_pt - _lo], [_hi - _pt]], fmt="o",
                     color=_FLAZ_COLORS[_st], ecolor=_FLAZ_COLORS[_st], elinewidth=2.2,
                     capsize=5, markersize=9, zorder=4)
        axR.text(_pt, _ypos[_st] + 0.10, f"{_pt:.1f}", ha="center", va="bottom",
                 fontsize=9, fontweight="bold", color=_FLAZ_COLORS[_st])
        # earlier year (faint, offset up)
        _pt0, _lo0, _hi0 = _flaz_ci[_earlier][_st]
        axR.errorbar(_pt0, _ypos[_st] + _dy, xerr=[[_pt0 - _lo0], [_hi0 - _pt0]],
                     fmt="o", mfc="white", color=_FLAZ_COLORS[_st],
                     ecolor=_FLAZ_COLORS[_st], elinewidth=1.2, capsize=3,
                     markersize=6, alpha=0.5, zorder=3)

    # x-limits from the actual rank CIs (with padding) so any comparison state fits
    _all_rank = [v for _yr in YEARS for _st in _FLAZ_STATES
                 for v in (_flaz_ci[_yr][_st][1], _flaz_ci[_yr][_st][2])]
    _rpad = max(1.5, 0.10 * (max(_all_rank) - min(_all_rank)))
    axR.set_yticks([_ypos[s] for s in _FLAZ_STATES])
    axR.set_yticklabels(_FLAZ_STATES, fontsize=11)
    axR.set_xlim(min(_all_rank) - _rpad, max(_all_rank) + _rpad)
    axR.set_ylim(-0.6, _n_st + 0.65)
    # The axis names the QUANTITY. That the median is equal-tract-weighted while
    # the national distribution it ranks within is policy-weighted is a fact about
    # the construction — it is what makes this the CBO-comparable statistic, and it
    # is documented in _policy_weighted_rank and in 11_SQ3's Section 2.2 — not
    # something an axis label should make a reader parse before reading the chart.
    axR.set_xlabel("Median percentile rank of the state's tracts in the national "
                   "FIAR distribution (0–100)")
    axR.grid(True, axis="x", alpha=0.25)
    axR.set_title(f"Median national rank, {_FLAZ_CASE} vs {' and '.join(_FLAZ_CMP)}"
              f"  ·  solid = {_latest}, faint = {_earlier}", fontsize=STYLE_PANEL)

    # proxy legend entries for solid vs faint markers
    from matplotlib.lines import Line2D
    _rank_handles = [
        Line2D([0], [0], marker="o", color="0.35", lw=0, markersize=9, label=f"{_latest} (95% CI)"),
        Line2D([0], [0], marker="o", color="0.35", mfc="white", lw=0, markersize=6,
               alpha=0.6, label=f"{_earlier} (95% CI)"),
    ]
    axR.legend(handles=_rank_handles, loc="upper right", fontsize=8.5, framealpha=0.9)

    # Each state's geographic character is the point of the comparison, so it is
    # said once, in the title, instead of in an "H4 —" subtitle line that named the
    # hypothesis rather than the states.
    _FLAZ_CHARACTER = {"FL": "coastal", "AZ": "inland", "IL": "Great-Lakes coastal"}
    _cmp_full = {"FL": "Florida", "AZ": "Arizona", "IL": "Illinois"}
    _flaz_named = [f"{_cmp_full.get(_s, _s)} ({_FLAZ_CHARACTER.get(_s, '')})"
                   for _s in _FLAZ_STATES]
    fig.suptitle(
        f"{', '.join(_flaz_named[:-1])} and {_flaz_named[-1]} within the national "
        f"flood insurance burden distribution ({_FLAZ_LATEST})",
        fontsize=STYLE_TITLE, fontweight="bold", y=1.02,
    )
    fig.tight_layout()
    # PNG only since 2026-08-03 (author decision). This figure used to be saved a
    # second time as .pdf beside the .png; nothing consumed the vector copy, and
    # a second file under the same registry entry meant the folder counts and the
    # figure counts disagreed by one for no reader-facing gain.
    _flaz_out = fig_path("sq3_fl_az_il_national_distribution.png")
    fig.savefig(_flaz_out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {_flaz_out}")


    # %%
    # =============================================================
    # FIGURE: risk vs burden across states — normalisation dependence (H4 pt 2)
    # =============================================================
    # H4 part 2 asks whether a state's median national FIAR rank rises with its
    # FEMA NRI flood EAL. The answer flips with the EAL normalisation, and this
    # figure makes that dependence visible:
    #   MAIN  — median rank vs PER-TRACT flood EAL (log x). Positive, significant
    #           monotonic association (Spearman rho > 0): once exposure is put on a
    #           per-tract basis, higher-risk states do rank higher on burden.
    #   SMALL — median rank vs TOTAL flood EAL (log x). Slope ~ 0 (rho ~ 0): the
    #           unnormalised dollar total is dominated by a few large states and
    #           carries no rank signal.
    # Spearman rho / p are read from fiar_h4_state_rank_eal_corr.csv so the
    # annotations match 11_SQ3_statecomparison.py's permutation test verbatim; the drawn line is
    # an OLS-on-log(EAL) visual trend only. FL and AZ are highlighted for continuity
    # with the FL-vs-AZ figure.

    _RB_YEAR     = max(YEARS)
    # THE SAME state colours the FL/AZ/IL distribution figure uses, not a second
    # mapping — a reader who has just learnt that Illinois is green should not have
    # to relearn it one figure later. Illinois was missing here entirely until
    # 2026-08-03: this panel contrasted FL and AZ while every other SQ3 figure
    # carried all three case states.
    _RB_CASE_STATES = list(_FLAZ_STATES)
    _RB_COLORS   = dict(_FLAZ_COLORS)
    _PROC_DIR_RB = os.path.join(BASE_DIR, "output", "tables", "sq3", "fl_az_il")

    _rb = pd.read_csv(os.path.join(_PROC_DIR_RB, "fiar_h4_state_rank_summary.csv"))
    _rb = _rb[_rb["year"] == _RB_YEAR].dropna(
        subset=["FLOOD_EALT", "FLOOD_EALT_per_tract", "median_rank"]
    ).copy()

    _rb_corr = pd.read_csv(os.path.join(_PROC_DIR_RB, "fiar_h4_state_rank_eal_corr.csv"))


    def _rb_rho_p(col: str) -> tuple[float, float]:
        _r = _rb_corr[(_rb_corr["year"] == _RB_YEAR) & (_rb_corr["eal_col"] == col)].iloc[0]
        return float(_r["spearman_rho"]), float(_r["p_value"])


    def _usd_fmt(v: float, _pos=None) -> str:
        if v >= 1e9:
            return f"${v/1e9:.0f}B"
        if v >= 1e6:
            return f"${v/1e6:.0f}M"
        if v >= 1e3:
            return f"${v/1e3:.0f}k"
        return f"${v:.0f}"


    # REDESIGN, 2026-08-03. The author's verdict on the previous version was that
    # she could no longer read it, and the reason is visible in what it asked of a
    # reader: two panels of grey dots, each captioned with a sentence that stated
    # the conclusion, and the statistic that IS the conclusion tucked into a small
    # corner box behind "significant / not significant". The rho is the finding.
    # It is now the largest thing in each panel, the panel titles name the x-axis
    # rather than pre-announcing the answer, and one caption line says what the
    # pair means. All three case states are marked (Illinois was missing — every
    # other SQ3 figure carried it).
    def _rb_panel(ax, xcol, rho, p, show_ylabel, ticks):
        x = _rb[xcol].to_numpy(dtype=float)
        y = _rb["median_rank"].to_numpy(dtype=float)
        ax.scatter(x, y, s=34, color="0.72", alpha=0.75, edgecolor="white",
                   linewidth=0.4, zorder=3)

        # OLS trend on log10(EAL) — a visual monotone trend consistent with the
        # rank-based Spearman test annotated below (not itself the test statistic).
        lx = np.log10(x)
        m, b = np.polyfit(lx, y, 1)
        xs = np.linspace(x.min(), x.max(), 200)
        ax.plot(xs, m * np.log10(xs) + b, color="#c0392b", lw=2.0, zorder=4)

        for _st in _RB_CASE_STATES:
            _row = _rb[_rb["state_abbr"] == _st]
            if _row.empty:
                continue
            _xv = float(_row[xcol].iloc[0])
            _yv = float(_row["median_rank"].iloc[0])
            ax.scatter([_xv], [_yv], s=110, color=_RB_COLORS[_st], edgecolor="black",
                       linewidth=0.9, zorder=5)
            ax.annotate(_st, (_xv, _yv), textcoords="offset points", xytext=(9, 6),
                        fontsize=12, fontweight="bold", color=_RB_COLORS[_st], zorder=6)

        ax.set_xscale("log")
        if show_ylabel:
            ax.set_ylabel("State median national FIAR rank  (0–100)")
        ax.xaxis.set_major_locator(mticker.FixedLocator(ticks))
        ax.xaxis.set_major_formatter(mticker.FuncFormatter(_usd_fmt))
        ax.xaxis.set_minor_formatter(mticker.NullFormatter())
        ax.grid(True, which="both", alpha=0.22)
        # rho, large and plain. p sits beneath it in ordinary words; the old
        # parenthetical "(significant; n = 51)" made the reader decode a verdict
        # where the number already says it.
        ax.text(0.04, 0.96, f"ρ = {rho:+.2f}", transform=ax.transAxes,
                va="top", ha="left", fontsize=26, fontweight="bold",
                color="#1f3b6f", zorder=7)
        ax.text(0.04, 0.80, f"p = {p:.3f}   (n = {len(_rb)} states)",
                transform=ax.transAxes, va="top", ha="left",
                fontsize=STYLE_ANNOT, color="#4a545d", zorder=7)


    _rho_pt,  _p_pt  = _rb_rho_p("FLOOD_EALT_per_tract")
    _rho_tot, _p_tot = _rb_rho_p("FLOOD_EALT")
    # ANNOTATION ASSERT: both rho values are printed into the image at 26pt, which
    # makes them the two numbers a reader is most likely to quote. They are read
    # from fiar_h4_state_rank_eal_corr.csv — 11_SQ3's permutation test — and this
    # re-reads that file independently to check the pair drawn is the pair stored.
    _rb_corr_chk = pd.read_csv(os.path.join(_PROC_DIR_RB, "fiar_h4_state_rank_eal_corr.csv"))
    for _col_chk, _rho_chk in (("FLOOD_EALT_per_tract", _rho_pt), ("FLOOD_EALT", _rho_tot)):
        _row_chk = _rb_corr_chk[(_rb_corr_chk["year"] == _RB_YEAR)
                                & (_rb_corr_chk["eal_col"] == _col_chk)].iloc[0]
        _assert_drawn("sq3_risk_vs_burden_normalisation",
                      f"Spearman rho ({_col_chk})", _rho_chk,
                      float(_row_chk["spearman_rho"]), tol=5e-5)

    fig = plt.figure(figsize=(14, 6.5))
    _gs = fig.add_gridspec(1, 2, width_ratios=[1.0, 1.0], wspace=0.06)
    axM = fig.add_subplot(_gs[0, 0])
    axS = fig.add_subplot(_gs[0, 1], sharey=axM)

    _rb_panel(axM, "FLOOD_EALT_per_tract", _rho_pt, _p_pt, True,
              ticks=[4e5, 6e5, 1e6, 2e6])
    _rb_panel(axS, "FLOOD_EALT", _rho_tot, _p_tot, False,
              ticks=[1e8, 1e9, 1e10])
    plt.setp(axS.get_yticklabels(), visible=False)

    axM.set_ylim(0, 100)
    # Panel titles name the QUANTITY on the x-axis. The old ones stated the
    # conclusion ("burden rank rises with flood risk", "slope = 0"), which left the
    # reader nothing to find.
    axM.set_title("Flood risk per tract", fontsize=STYLE_PANEL)
    axS.set_title("Total state flood risk", fontsize=STYLE_PANEL)
    axM.set_xlabel("NRI flood EAL per tract  (USD, log scale)")
    axS.set_xlabel("NRI flood EAL, state total  (USD, log scale)")

    fig.suptitle(
        f"Risk vs burden across states, changing normalisation of EAL ({_RB_YEAR})",
        fontsize=STYLE_TITLE, fontweight="bold", y=1.0,
    )
    fig.text(0.5, -0.02, "Risk predicts burden once state size is removed.",
             ha="center", va="top", fontsize=STYLE_SUBTITLE, color="#4a545d")
    _rb_out = fig_path("sq3_risk_vs_burden_normalisation.png")
    fig.savefig(_rb_out, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {_rb_out}")


    # %%
    # =============================================================
    # FIGURE SQ3-1: state-level FIAR by coastal-flood exposure (2024)
    # =============================================================
    # THE PRIMARY geographic FIAR comparison, and the successor to the pooled dot
    # plot that stood here until D-E41 retired it (2026-08-11). The difference
    # between them is the whole reason this figure exists: that one drew ONE
    # policy-weighted median per GROUP, pooled over every tract in it; this one
    # draws one policy-weighted median per STATE and then compares 31 numbers
    # against 20. D-E14 makes the second the primary
    # estimand and D-E19 keeps the first as a descriptive insured-population
    # quantity, "and they must not occupy the same result column". Two figures that
    # look alike are the same collision in a place no column name can prevent, so
    # this one is built to look different: a cloud of states, not three markers.
    #
    # TWO PANELS, TWO QUANTITIES, TWO AXES. Panel A is a LEVEL in percent; Panel B
    # is a DIFFERENCE in percentage points. They are not stacked on a shared axis
    # and they are not meant to be read as one scale. The reason is D-E20: the
    # Mann-Whitney result concerns rank / distributional separation and the
    # bootstrap interval is a magnitude for the median difference. They answer
    # different questions and can disagree — here MWU p = 0.032 while the median
    # difference's interval contains zero — and a reader has to be able to see WHY
    # rather than be told it is not a contradiction. Panel A shows the answer: the
    # coastal cloud sits systematically left (the rank tendency), and the two
    # clouds overlap heavily (the wide interval). One picture, both facts.
    #
    # WHAT IS NOT ON THIS IMAGE, each for a recorded reason:
    #   * NO p-value and NO significance star. The interval in Panel B already
    #     carries magnitude and uncertainty; a p beside it double-encodes, and a
    #     star would collapse a rank test and a location contrast into one mark.
    #     The MWU belongs in the caption, with its interpretation attached.
    #   * NO confidence interval on either group median. No SQ3 artefact publishes
    #     one — sq3_fiar_group_comparison bootstraps the DIFFERENCE and nothing
    #     else — and drawing two intervals the analysis never computed is the
    #     failure the retired pooled dot plot also refused.
    #   * NO literature benchmark line (CBO 0.8%, Choi 1.0%). Those are SQ1's
    #     comparators for a NATIONAL FIAR distribution. Drawn across a spread of
    #     state medians they would invite a count of states above and below, which
    #     is a benchmark test SQ3 never ran.
    #   * NO violin, KDE, raincloud or lone boxplot. n = 31 and n = 20; a smoothed
    #     shape at those counts is bandwidth, not data.
    #
    # COLOUR IS REDUNDANT (D-E40). Group identity is carried by row position, by
    # the row's own text label and by fixed ordering; violet/teal is a fourth,
    # dispensable channel. The pair is deliberately outside YEAR_COLORS' blue and
    # orange — this chapter's other figures are 2023-vs-2024 comparisons and the
    # hues are spoken for — and outside TERCILE_COLORS and MARGIN_COLORS.
    _SF_STEM = "sq3_coastal_inland_state_fiar"
    _SF_ROLE = "confirmatory_primary_2024"      # D-E18: 2024 is the primary year
    _SF_YEAR = 2024
    _SF_GROUPS = ("coastal_exposure", "no_coastal_exposure")   # machine values
    # D-E39. The analysis CSVs keep the machine-readable values above; these two
    # strings are the thesis-visible labels and appear nowhere else.
    _SF_LABEL = {"coastal_exposure": "Coastal-exposure states",
                 "no_coastal_exposure": "No coastal exposure"}
    _SF_COLOUR = {"coastal_exposure": "#5D3A9B",        # violet   (D-E40)
                  "no_coastal_exposure": "#0B7A75"}     # teal     (D-E40)
    _SF_INK, _SF_MUTED, _SF_ZERO = "#2f3640", "#6b7280", "#43505c"

    _sf_dir = os.path.join(BASE_DIR, "output", "tables", "sq3", "coastal_inland")
    _sf_states_csv = os.path.join(_sf_dir, "sq3_state_fiar.csv")
    _sf_cmp_csv = os.path.join(_sf_dir, "sq3_fiar_group_comparison.csv")
    _sf_manifest = os.path.join(_sf_dir, "sq3_coastal_inland_manifest.json")
    _sf_fiar_in = os.path.join(_PROC_DIR, f"fiar_tract_B19013_{_SF_YEAR}.parquet")

    _sf_reason = _sq3_state_fiar_stale_reason(
        _sf_states_csv, _sf_manifest, _sf_fiar_in)
    if _sf_reason:
        print(f"SKIPPED {_SF_STEM}: {_sf_reason}")
    else:
        # --- the primary column is RESOLVED, never assumed --------------------
        # state_fiar_pw_median and state_fiar_ew_median sit side by side in the
        # state file with nothing in the file itself saying which is primary. The
        # answer lives in the comparison table, which stamps one row
        # confirmatory_primary_2024 and names the column in `fiar_statistic`. So
        # that row is selected by role, asserted unique, and the column it names is
        # asserted to exist. Hardcoding "state_fiar_pw_median" would work today and
        # would silently keep working if D-E17's robustness weighting were ever
        # promoted — drawing the wrong one under the right title.
        _sf_cmp_all = pd.read_csv(_sf_cmp_csv)
        _sf_hit = _sf_cmp_all[_sf_cmp_all["role"].astype(str) == _SF_ROLE]
        if len(_sf_hit) != 1:
            raise RuntimeError(
                f"{os.path.basename(_sf_cmp_csv)} holds {len(_sf_hit)} rows with "
                f"role={_SF_ROLE!r}; this figure needs exactly one to know which "
                f"comparison is primary. Roles present: "
                f"{sorted(_sf_cmp_all['role'].astype(str).unique())}.")
        _sf_r = _sf_hit.iloc[0]

        if int(_sf_r["year"]) != _SF_YEAR:
            raise RuntimeError(
                f"the primary comparison row is stamped year={int(_sf_r['year'])}, "
                f"but D-E18 fixes {_SF_YEAR} as the primary FIAR year and this "
                f"figure's title says so. Read what changed in 11_SQ3 before "
                f"re-labelling the figure.")
        if str(_sf_r["inferential_unit"]).strip().lower() != "state":
            raise RuntimeError(
                f"the primary comparison row reports "
                f"inferential_unit={_sf_r['inferential_unit']!r}, not 'state'. "
                f"This figure plots one observation per state (D-E14); on any "
                f"other unit the points would not be the inferential data.")
        # The weighting is a label; this checks the artefact's own prose still
        # describes what the primary is supposed to BE, so a column renamed or
        # repurposed upstream cannot pass the selection above.
        _sf_weighting = str(_sf_r["within_state_weighting"])
        if "policy" not in _sf_weighting.lower():
            raise RuntimeError(
                f"the row selected as primary describes its within-state weighting "
                f"as {_sf_weighting!r}, which does not read as policy weighting. "
                f"D-E14/D-E16 make the POLICY-weighted median primary; the "
                f"equal-tract median is robustness (D-E17) and is not this figure.")

        _sf_col = str(_sf_r["fiar_statistic"]).strip()
        _sf_all = pd.read_csv(_sf_states_csv)
        if _sf_col not in _sf_all.columns:
            raise RuntimeError(
                f"the primary comparison names {_sf_col!r} as its statistic, but "
                f"{os.path.basename(_sf_states_csv)} has no such column. Columns "
                f"present: {list(_sf_all.columns)}.")

        _sf = _sf_all[_sf_all["year"] == _SF_YEAR].copy()

        # --- the sample this figure claims to draw ---------------------------
        _sf_n_c = int(_sf_r["n_coastal_states"])
        _sf_n_i = int(_sf_r["n_inland_states"])
        if len(_sf) != _sf_n_c + _sf_n_i:
            raise RuntimeError(
                f"{len(_sf)} state rows for {_SF_YEAR}, but the primary comparison "
                f"was computed on {_sf_n_c + _sf_n_i}. The figure and the test "
                f"would describe different samples.")
        if bool(_sf["state_abbr"].duplicated().any()):
            raise RuntimeError(
                f"duplicate states in {os.path.basename(_sf_states_csv)} for "
                f"{_SF_YEAR}: one state contributes exactly one observation "
                f"(D-E14).")
        _sf_seen = set(_sf["group"].astype(str))
        if _sf_seen != set(_SF_GROUPS):
            raise RuntimeError(
                f"unexpected group values {sorted(_sf_seen)}; this figure encodes "
                f"exactly {list(_SF_GROUPS)}. D-E39's thesis labels are applied at "
                f"draw time and must not appear in the analysis CSV.")
        if not bool(np.isfinite(_sf[_sf_col].to_numpy(dtype=float)).all()):
            raise RuntimeError(
                f"non-finite {_sf_col} values would be dropped silently by the "
                f"scatter, leaving fewer points than the caption claims.")

        _sf_vals = {g: _sf.loc[_sf["group"] == g, _sf_col].to_numpy(dtype=float)
                    for g in _SF_GROUPS}
        for _g_sf, _want_sf in zip(_SF_GROUPS, (_sf_n_c, _sf_n_i)):
            if len(_sf_vals[_g_sf]) != _want_sf:
                raise RuntimeError(
                    f"{_g_sf}: {len(_sf_vals[_g_sf])} states plotted, "
                    f"{_want_sf} in the comparison.")

        # --- ANNOTATION ASSERTS ----------------------------------------------
        # Every number printed onto this image is checked against the artefact
        # BEFORE the figure is built, in raw ratio space so the check does not
        # inherit the rounding the labels apply. The two group medians are the
        # interesting case: they are recomputed from the 51 plotted POINTS and
        # compared against the published summary, so a state file and a comparison
        # file that had drifted apart would stop the figure instead of producing a
        # diamond that sits somewhere its own caption does not claim.
        _sf_med = {g: float(np.median(v)) for g, v in _sf_vals.items()}
        _assert_drawn(_SF_STEM, "coastal-exposure group median (ratio)",
                      _sf_med["coastal_exposure"],
                      float(_sf_r["coastal_state_median"]), tol=1e-12)
        _assert_drawn(_SF_STEM, "no-coastal-exposure group median (ratio)",
                      _sf_med["no_coastal_exposure"],
                      float(_sf_r["inland_state_median"]), tol=1e-12)
        # Panel B against Panel A: the difference drawn must be the difference of
        # the two medians drawn, and both must be the stage's.
        _assert_drawn(_SF_STEM, "coastal - no-coastal median difference (ratio)",
                      _sf_med["coastal_exposure"] - _sf_med["no_coastal_exposure"],
                      float(_sf_r["diff_state_median_coastal_minus_inland"]),
                      tol=1e-12)

        # READ, never recomputed. D-E25's bootstrap resamples states inside the
        # stage; re-running it here would be a second implementation of a published
        # interval, free to disagree with it.
        _sf_diff = float(_sf_r["diff_state_median_coastal_minus_inland"])
        _sf_lo = float(_sf_r["diff_ci_lo"])
        _sf_hi = float(_sf_r["diff_ci_hi"])
        if not (_sf_lo <= _sf_diff <= _sf_hi):
            raise RuntimeError(
                f"the published interval [{_sf_lo}, {_sf_hi}] does not contain its "
                f"own point estimate {_sf_diff}; the figure would draw a marker "
                f"outside its whiskers.")

        # Percent for the level axis, percentage points for the difference axis.
        # Applied ONCE, here, to values that are ratios everywhere above.
        _sf_pct = {g: 100.0 * v for g, v in _sf_vals.items()}
        _sf_med_pct = {g: 100.0 * m for g, m in _sf_med.items()}
        _sf_diff_pp = 100.0 * _sf_diff
        _sf_lo_pp, _sf_hi_pp = 100.0 * _sf_lo, 100.0 * _sf_hi

        # --- outlier labels, by RULE ------------------------------------------
        # The rule is Tukey's 1.5xIQR fence computed WITHIN each group, so it is
        # symmetric across the two and cannot be tuned to pick a state. It is
        # stated in the caption. Nothing is labelled for being large, well known,
        # or convenient: FL, TX and LA sit inside their fence and stay unlabelled.
        _sf_labels: list[tuple[str, float, str]] = []
        for _g_sf in _SF_GROUPS:
            _v_sf = _sf_pct[_g_sf]
            _q1_sf, _q3_sf = np.percentile(_v_sf, [25.0, 75.0])
            _iqr_sf = _q3_sf - _q1_sf
            _fence_lo, _fence_hi = _q1_sf - 1.5 * _iqr_sf, _q3_sf + 1.5 * _iqr_sf
            _blk_sf = _sf[_sf["group"] == _g_sf]
            for _abbr_sf, _val_sf in zip(_blk_sf["state_abbr"],
                                         100.0 * _blk_sf[_sf_col].to_numpy(float)):
                if _val_sf < _fence_lo or _val_sf > _fence_hi:
                    _sf_labels.append((str(_abbr_sf), float(_val_sf), _g_sf))
        print(f"  {_SF_STEM}: 1.5xIQR-fence labels = "
              f"{sorted(l[0] for l in _sf_labels)}")

        # --- deterministic vertical jitter, with NO random state --------------
        # Points are ranked by value within their row and given an offset from a
        # fixed five-step pattern, so neighbours in value are separated
        # vertically — which is the only place a strip plot collides. There is no
        # seed here at all, deliberately: a drawing seed sitting near this file's
        # bootstrap figures is a seed somebody eventually mistakes for a
        # statistical one. Same input, same picture, forever, with nothing to set.
        _SF_JITTER = (0.0, 0.58, -0.58, 0.29, -0.29)

        def _sf_offsets(values: np.ndarray, amp: float) -> np.ndarray:
            order = np.argsort(values, kind="mergesort")     # stable: ties keep file order
            out = np.empty(len(values), dtype=float)
            for _rank, _idx in enumerate(order):
                out[_idx] = amp * _SF_JITTER[_rank % len(_SF_JITTER)]
            return out

        # ---------------------------------------------------------------------
        fig_sf = plt.figure(figsize=(10.4, 6.5))
        # 3.05 : 0.78. Panel B was 1.0 and carried more empty vertical space than
        # a single point estimate and its interval need; trimming ~22% leaves the
        # marker, both annotations and the ticks intact while making Panel A's
        # dominance unambiguous. Panel B is a compact inferential summary, not a
        # second distribution.
        # hspace is a fraction of the AVERAGE axes height, so shrinking Panel B
        # shrinks the gap's reference and a value tuned for the taller panel opens
        # a white band instead of closing one. 0.42 keeps Panel A's x-label clear
        # of Panel B's title with nothing left over.
        _gs_sf = fig_sf.add_gridspec(2, 1, height_ratios=[3.05, 0.78], hspace=0.42)
        ax_sfA = fig_sf.add_subplot(_gs_sf[0, 0])
        ax_sfB = fig_sf.add_subplot(_gs_sf[1, 0])

        # --- PANEL A: one point per state -------------------------------------
        _SF_ROW_Y = {"coastal_exposure": 1.0, "no_coastal_exposure": 0.0}
        _SF_AMP = 0.30
        for _g_sf in _SF_GROUPS:
            _y0_sf = _SF_ROW_Y[_g_sf]
            _v_sf = _sf_pct[_g_sf]
            _ys_sf = _y0_sf + _sf_offsets(_v_sf, _SF_AMP)
            ax_sfA.scatter(_v_sf, _ys_sf, s=52, color=_SF_COLOUR[_g_sf],
                           alpha=0.75, edgecolor="white", linewidth=0.8, zorder=4)
            # The group median: a rule to place it on the axis, a diamond to make
            # it unmistakably not a state. Different shape AND different size, so
            # the distinction survives greyscale.
            _m_sf = _sf_med_pct[_g_sf]
            ax_sfA.vlines(_m_sf, _y0_sf - 0.46, _y0_sf + 0.46,
                          color=_SF_COLOUR[_g_sf], lw=2.0, zorder=5)
            ax_sfA.plot([_m_sf], [_y0_sf], marker="D", ms=13.0,
                        color=_SF_COLOUR[_g_sf], markeredgecolor="white",
                        markeredgewidth=1.5, zorder=6)
            ax_sfA.annotate(f"{_m_sf:.2f}%", (_m_sf, _y0_sf + 0.46),
                            textcoords="offset points", xytext=(0, 7),
                            ha="center", fontsize=11.5, fontweight="bold",
                            color=_SF_COLOUR[_g_sf], zorder=7)

        # Outlier labels, CENTRED DIRECTLY UNDER THEIR OWN POINT. The first draft
        # offset them sideways, toward the bulk of the data — which put DC's label
        # nearer AK's point than DC's, and the pair read as one caption for two
        # states. A fenced outlier is by construction far from its neighbours in x,
        # so a centred label under it cannot be misattributed and needs no leader
        # line. The offset is measured from the point itself, not from the row
        # centre, so a jittered point carries its label with it.
        for _abbr_sf, _val_sf, _g_sf in _sf_labels:
            _y0_sf = _SF_ROW_Y[_g_sf]
            _blk_lbl = _sf[_sf["group"] == _g_sf]
            _row_lbl = _blk_lbl.index[_blk_lbl["state_abbr"] == _abbr_sf][0]
            _yoff_sf = _sf_offsets(_sf_pct[_g_sf], _SF_AMP)[
                int(np.flatnonzero(_blk_lbl.index == _row_lbl)[0])]
            ax_sfA.annotate(
                _abbr_sf, (_val_sf, _y0_sf + _yoff_sf),
                textcoords="offset points", xytext=(0, -15),
                ha="center", va="top",
                fontsize=9.0, fontweight="bold", color=_SF_COLOUR[_g_sf],
                zorder=7)

        ax_sfA.set_yticks([_SF_ROW_Y[g] for g in _SF_GROUPS])
        ax_sfA.set_yticklabels(
            [f"{_SF_LABEL[g]}\n(n = {len(_sf_vals[g])})" for g in _SF_GROUPS],
            fontsize=10.5)
        ax_sfA.set_ylim(-0.72, 1.78)
        ax_sfA.set_xlabel(
            "Policy-weighted median tract FIAR within state "
            "(% of median household income)", fontsize=STYLE_AXIS_LABEL)
        _sf_lo_x = float(min(v.min() for v in _sf_pct.values()))
        _sf_hi_x = float(max(v.max() for v in _sf_pct.values()))
        _sf_pad = 0.09 * (_sf_hi_x - _sf_lo_x)
        ax_sfA.set_xlim(_sf_lo_x - _sf_pad, _sf_hi_x + _sf_pad)
        ax_sfA.xaxis.set_major_locator(mticker.MultipleLocator(0.25))
        ax_sfA.xaxis.set_major_formatter(
            mticker.FuncFormatter(lambda v, _: f"{v:.2f}%"))
        ax_sfA.tick_params(axis="x", labelsize=STYLE_TICK)
        ax_sfA.tick_params(axis="y", length=0)
        ax_sfA.grid(axis="x", color="#e8e8e8", lw=0.6, zorder=0)
        ax_sfA.spines[["top", "right", "left"]].set_visible(False)
        # PANEL TITLES NAME THE OBJECT, NOT THE METHOD. The within-state
        # aggregation is stated three times already — in the subtitle, on the
        # x-axis and in the caption — and a fourth in the panel title only adds
        # density. The x-axis keeps the full estimand precisely so this can be
        # short; do not shorten the axis too.
        ax_sfA.set_title("A   Distribution of state-level FIAR",
                         fontsize=STYLE_PANEL, loc="left", pad=9)

        # --- PANEL B: the direct median difference ----------------------------
        # Zero is drawn first and under everything. It is the only reference on
        # this axis and it is the one a reader must be able to see the interval
        # cross.
        ax_sfB.axvline(0.0, color=_SF_ZERO, lw=1.1, zorder=1)
        ax_sfB.errorbar(
            [_sf_diff_pp], [0.0],
            xerr=[[_sf_diff_pp - _sf_lo_pp], [_sf_hi_pp - _sf_diff_pp]],
            fmt="s", ms=10.0, color=_SF_INK, markeredgecolor="white",
            markeredgewidth=1.1, ecolor=_SF_INK, elinewidth=1.8,
            capsize=6.0, capthick=1.8, zorder=4)

        # A real minus sign in DISPLAYED numbers: "-0.20 pp" beside the word
        # "minus" otherwise puts two different dashes a few words apart and the
        # eye reads the second as a stray hyphen. The same fix the SQ4
        # presentation cells make with their _sq4p_minus helper.
        _sf_d_txt = f"{_sf_diff_pp:+.2f}".replace("-", "−")
        _sf_l_txt = f"{_sf_lo_pp:+.2f}".replace("-", "−")
        _sf_h_txt = f"{_sf_hi_pp:+.2f}".replace("-", "−")
        ax_sfB.annotate(f"{_sf_d_txt} pp", (_sf_diff_pp, 0.0),
                        textcoords="offset points", xytext=(0, 15),
                        ha="center", fontsize=12.0, fontweight="bold",
                        color=_SF_INK, zorder=6)
        ax_sfB.annotate(f"95% CI [{_sf_l_txt}, {_sf_h_txt}] pp",
                        (_sf_diff_pp, 0.0), textcoords="offset points",
                        xytext=(0, -25), ha="center", fontsize=9.5,
                        color=_SF_MUTED, zorder=6)

        ax_sfB.set_yticks([])
        ax_sfB.set_ylim(-0.85, 0.85)
        ax_sfB.set_xlabel(
            "Coastal-exposure − no coastal exposure (percentage points)",
            fontsize=STYLE_AXIS_LABEL)
        _sf_span_lo = min(_sf_lo_pp, 0.0)
        _sf_span_hi = max(_sf_hi_pp, 0.0)
        _sf_pad_b = 0.30 * (_sf_span_hi - _sf_span_lo)
        ax_sfB.set_xlim(_sf_span_lo - _sf_pad_b, _sf_span_hi + _sf_pad_b)
        # Signed ticks, because the sign IS the finding on a difference axis — but
        # zero is unsigned. "%+.2f" renders it "+0.00", which reads as a small
        # positive difference on the one tick that must read as no difference at
        # all. Everything else keeps its explicit + or real minus.
        ax_sfB.xaxis.set_major_formatter(mticker.FuncFormatter(
            lambda v, _: ("0.00" if abs(v) < 1e-9
                          else f"{v:+.2f}".replace("-", "−"))))
        ax_sfB.tick_params(axis="x", labelsize=STYLE_TICK)
        ax_sfB.grid(axis="x", color="#e8e8e8", lw=0.6, zorder=0)
        ax_sfB.spines[["top", "right", "left"]].set_visible(False)
        # The title names the CONTRAST; the axis below names the UNIT. They read
        # alike on purpose — that is the division of labour, not a repetition. The
        # longer former title also restated the CI annotation sitting inches away.
        ax_sfB.set_title("B   Coastal-exposure − no coastal exposure",
                         fontsize=STYLE_PANEL, loc="left", pad=9)

        # DESCRIPTIVE, never a conclusion. "State-level" is dropped from the title
        # because the subtitle carries it, and carries it more precisely.
        fig_sf.suptitle(
            f"Flood-insurance affordability by coastal-flood exposure, {_SF_YEAR}",
            fontsize=STYLE_TITLE, fontweight="bold", y=1.005)
        fig_sf.text(
            0.5, 0.958,
            "One policy-weighted tract-FIAR median per state · the state is "
            "the unit of observation",
            ha="center", va="top", fontsize=STYLE_SUBTITLE, color="#4a545d")

        # LITERAL filename, not f"{_SF_STEM}.png". test_figure_registry resolves
        # dynamic save sites by turning each f-string hole into `.+`, so a site
        # whose hole IS the whole stem matches every registered figure and makes
        # the accounting meaningless for all of them. One such site already exists
        # (the tercile-variant loop); a second is not this figure's to add.
        _sf_out = fig_path("sq3_coastal_inland_state_fiar.png")
        fig_sf.savefig(_sf_out, dpi=150, bbox_inches="tight")
        plt.close(fig_sf)
        print(f"Saved: {_sf_out}")
        print(f"  primary column resolved from {os.path.basename(_sf_cmp_csv)}: "
              f"{_sf_col!r} (weighting: {_sf_weighting}); year = {_SF_YEAR}")
        print(f"  states plotted = {len(_sf)} "
              f"({len(_sf_vals['coastal_exposure'])} coastal-exposure / "
              f"{len(_sf_vals['no_coastal_exposure'])} no coastal exposure)")
        print(f"  group medians  = {_sf_med_pct['coastal_exposure']:.4f}% / "
              f"{_sf_med_pct['no_coastal_exposure']:.4f}%")
        print(f"  difference     = {_sf_diff_pp:+.4f} pp  "
              f"95% CI [{_sf_lo_pp:+.4f}, {_sf_hi_pp:+.4f}] pp "
              f"(read from the artefact; not recomputed here)")
        print(f"  MWU p = {float(_sf_r['mwu_p_raw']):.4f}, rank-biserial r = "
              f"{float(_sf_r['rank_biserial_r']):+.3f} (positive = coastal-exposure "
              f"states tend to have LOWER FIAR, D-E38) — caption only, not drawn")

    # %%
    # =============================================================
    # FIGURE SQ3-2: insurance-response indicators by coastal-flood exposure
    # =============================================================
    # The 2023->2024 companion to SQ3-1, and built to the same grammar: raw states
    # on the left, the direct group contrast on the right, one row per outcome.
    # Three rows because the confirmatory family is exactly three (D-E24/D-E26):
    # CER, CDI and DII_combined, fixed prospectively before the numbers existed.
    #
    # WHY THE THREE ROWS ARE NOT ONE PANEL. The outcomes share a sign convention
    # (positive = adverse) but not a scale: state CER runs from -36.7% to +44.6%
    # while state CDI lives inside [-6.8%, +0.9%]. On one axis CDI and DII would
    # collapse to a smear. They therefore get outcome-specific x-ranges, and the
    # figure says so rather than letting a reader assume the panels are comparable
    # left-to-right. The RIGHT column does share one axis across rows, because
    # three differences in percentage points ARE directly comparable and lining up
    # their zero lines is most of the column's value.
    #
    # NOTHING HERE IS RECOMPUTED. Every plotted state value comes from
    # sq3_state_indicator_values.csv and every published quantity — the group
    # medians, the differences, the intervals — from sq3_state_indicator_comparison
    # .csv. In particular the BOOTSTRAP IS NEVER RE-RUN, and that is not merely a
    # convention here: group_median_difference_bootstrap draws integer POSITIONS
    # into its input vectors, and the state-value artefact is stored in canonical
    # sorted order rather than the order the analysis held in memory. Resampling it
    # would hand the same seed a differently-ordered vector and produce an interval
    # that is not the published one, while looking entirely correct.
    #
    # NOT ON THIS IMAGE: no p-value (raw or Holm), no significance star, no
    # rank-biserial, no CI on any group median (none is published), no benchmark
    # line. The Holm family and the MWU belong in the caption, with their
    # directions attached.
    _SQ3B_STEM = "sq3_coastal_inland_insurance_response"
    _SQ3B_ROLE = "confirmatory_focused_family"
    # INTERNAL identifiers, canonical and never renamed: the artefacts distinguish
    # DII_combined from DII_building and DII_contents, and the row this figure
    # selects must be the combined one (D-E27).
    _SQ3B_OUTCOMES = ("CER", "CDI", "DII_combined")
    # THESIS-VISIBLE labels. A display mapping, not a statistical statement: the
    # headline deductible construct is shown as "DII" for the same reason the
    # headline coverage construct is shown as "CDI" — both already incorporate
    # building and contents, and the internal `_combined` suffix exists to separate
    # the headline outcome from its two components, not to be read by a reader.
    # The building/contents construction belongs in Methods and the appendix.
    # `_combined` must never reach the image.
    _SQ3B_LABEL = {
        "CER":          "Policy erosion (CER)",
        "CDI":          "Coverage decline (CDI)",
        "DII_combined": "Deductible increase (DII)",
    }
    # Per-row axis wording. Each names the direction of the ADVERSE sign, because
    # the sign convention is uniform across the family and a reader meeting CDI's
    # negative medians needs the convention in front of them, not in a footnote.
    _SQ3B_XLAB = {
        "CER":          "% change 2023–2024  ·  positive = policy count fell",
        # BOTH directions, on the one outcome where the negative half is the
        # one that actually occurs: every state median here is negative, so a
        # reader given only "positive = lower mean coverage" has been told the
        # convention for a case the data do not contain.
        "CDI":          ("% change 2023–2024  ·  positive = coverage fell  ·  "
                         "negative = coverage rose"),
        "DII_combined": "% change 2023–2024  ·  positive = deductible rose",
    }
    _SQ3B_GROUPS = ("coastal_exposure", "no_coastal_exposure")
    _SQ3B_GLABEL = {"coastal_exposure": "Coastal-exposure states",
                    "no_coastal_exposure": "No coastal exposure"}
    _SQ3B_COLOUR = {"coastal_exposure": "#5D3A9B",        # violet (D-E40)
                    "no_coastal_exposure": "#0B7A75"}     # teal   (D-E40)
    _SQ3B_INK, _SQ3B_MUTED, _SQ3B_ZERO = "#2f3640", "#6b7280", "#43505c"

    _sq3b_dir = os.path.join(BASE_DIR, "output", "tables", "sq3", "coastal_inland")
    _sq3b_values_csv = os.path.join(_sq3b_dir, "sq3_state_indicator_values.csv")
    _sq3b_cmp_csv = os.path.join(_sq3b_dir, "sq3_state_indicator_comparison.csv")
    _sq3b_manifest = os.path.join(_sq3b_dir, "sq3_coastal_inland_manifest.json")
    _sq3b_fiar_in = os.path.join(_PROC_DIR, "fiar_tract_B19013_2024.parquet")

    _sq3b_reason = _sq3_state_indicator_stale_reason(
        _sq3b_values_csv, _sq3b_manifest, _sq3b_fiar_in)
    if _sq3b_reason:
        print(f"SKIPPED {_SQ3B_STEM}: {_sq3b_reason}")
    else:
        _sq3b_v = pd.read_csv(_sq3b_values_csv)
        _sq3b_c = pd.read_csv(_sq3b_cmp_csv)

        # --- the family is exactly three, selected by role and outcome --------
        _sq3b_fam = _sq3b_c[_sq3b_c["role"].astype(str) == _SQ3B_ROLE]
        if set(_sq3b_fam["outcome"].astype(str)) != set(_SQ3B_OUTCOMES):
            raise RuntimeError(
                f"the confirmatory family in {os.path.basename(_sq3b_cmp_csv)} is "
                f"{sorted(_sq3b_fam['outcome'].astype(str))}, not "
                f"{list(_SQ3B_OUTCOMES)}. D-E24/D-E26 fix it at three; the "
                f"historical six-outcome PART 2C family lives in "
                f"dyn_coastal_inland_national.csv and is a different analysis.")
        _sq3b_rows = {}
        for _o in _SQ3B_OUTCOMES:
            _hit = _sq3b_fam[_sq3b_fam["outcome"].astype(str) == _o]
            if len(_hit) != 1:
                raise RuntimeError(
                    f"{_o}: {len(_hit)} comparison rows with role={_SQ3B_ROLE!r}; "
                    f"exactly one is needed.")
            _sq3b_rows[_o] = _hit.iloc[0]

        # --- structure of the plotted values ---------------------------------
        if len(_sq3b_v) != 153:
            raise RuntimeError(
                f"{os.path.basename(_sq3b_values_csv)} holds {len(_sq3b_v)} rows; "
                f"51 states x 3 outcomes = 153 are expected (D-E42).")
        if set(_sq3b_v["outcome"].astype(str)) != set(_SQ3B_OUTCOMES):
            raise RuntimeError(
                f"the state-value artefact carries outcomes "
                f"{sorted(set(_sq3b_v['outcome'].astype(str)))}; DII_building, "
                f"DII_contents and CTU are appendix quantities (D-E27) and are not "
                f"this figure's family.")
        if bool(_sq3b_v.duplicated(subset=["state_abbr", "outcome"]).any()):
            raise RuntimeError("duplicate state x outcome rows: one state "
                               "contributes exactly one observation per outcome.")
        if not bool(np.isfinite(_sq3b_v["value"].to_numpy(dtype=float)).all()):
            raise RuntimeError("non-finite state values would be dropped silently "
                               "by the scatter, leaving fewer points than claimed.")

        _sq3b_vals, _sq3b_med = {}, {}
        for _o in _SQ3B_OUTCOMES:
            _blk = _sq3b_v[_sq3b_v["outcome"].astype(str) == _o]
            if len(_blk) != 51:
                raise RuntimeError(f"{_o}: {len(_blk)} states, expected 51.")
            _r = _sq3b_rows[_o]
            for _g, _want in zip(_SQ3B_GROUPS,
                                 (int(_r["n_coastal_states"]),
                                  int(_r["n_inland_states"]))):
                _gv = _blk.loc[_blk["group"] == _g, "value"].to_numpy(dtype=float)
                if len(_gv) != _want:
                    raise RuntimeError(
                        f"{_o}/{_g}: {len(_gv)} states plotted, {_want} in the "
                        f"comparison table.")
                _sq3b_vals[(_o, _g)] = 100.0 * _gv          # ratio -> percent, ONCE
                _sq3b_med[(_o, _g)] = 100.0 * float(np.median(_gv))

            # ANNOTATION ASSERTS, in raw ratio space so they do not inherit the
            # rounding the labels apply. The medians are recomputed from the
            # PLOTTED points and checked against the published summary, so a value
            # file and a comparison file that had drifted apart stop the figure.
            _mc = float(np.median(_blk.loc[_blk["group"] == _SQ3B_GROUPS[0],
                                           "value"].to_numpy(dtype=float)))
            _mi = float(np.median(_blk.loc[_blk["group"] == _SQ3B_GROUPS[1],
                                           "value"].to_numpy(dtype=float)))
            _assert_drawn(_SQ3B_STEM, f"{_o} coastal-exposure median (ratio)",
                          _mc, float(_r["coastal_state_median"]), tol=1e-12)
            _assert_drawn(_SQ3B_STEM, f"{_o} no-coastal-exposure median (ratio)",
                          _mi, float(_r["inland_state_median"]), tol=1e-12)
            _assert_drawn(_SQ3B_STEM, f"{_o} median difference (ratio)",
                          _mc - _mi,
                          float(_r["diff_state_median_coastal_minus_inland"]),
                          tol=1e-9)
            # The interval is READ. Its only check here is internal coherence.
            _lo_r, _hi_r = float(_r["diff_ci_lo"]), float(_r["diff_ci_hi"])
            _pt_r = float(_r["diff_state_median_coastal_minus_inland"])
            if not (_lo_r <= _pt_r <= _hi_r):
                raise RuntimeError(
                    f"{_o}: the published interval [{_lo_r}, {_hi_r}] does not "
                    f"contain its own point estimate {_pt_r}.")

        # Deterministic, seedless layout jitter — the SQ3-1 scheme, unchanged.
        _SQ3B_JITTER = (0.0, 0.58, -0.58, 0.29, -0.29)

        def _sq3b_offsets(values: np.ndarray, amp: float) -> np.ndarray:
            order = np.argsort(values, kind="mergesort")
            out = np.empty(len(values), dtype=float)
            for _rank, _idx in enumerate(order):
                out[_idx] = amp * _SQ3B_JITTER[_rank % len(_SQ3B_JITTER)]
            return out

        # ---------------------------------------------------------------------
        fig_sq3b = plt.figure(figsize=(12.4, 9.2))
        _gs_b = fig_sq3b.add_gridspec(3, 2, width_ratios=[2.15, 1.0],
                                      height_ratios=[1, 1, 1],
                                      hspace=0.78, wspace=0.17,
                                      top=0.858, bottom=0.075,
                                      left=0.175, right=0.965)
        _SQ3B_ROW_Y = {"coastal_exposure": 1.0, "no_coastal_exposure": 0.0}
        _SQ3B_AMP = 0.30

        # The right column shares ONE axis across the three rows: the three
        # differences are all in percentage points and are meant to be compared.
        _sq3b_all_ci = [x for _o in _SQ3B_OUTCOMES
                        for x in (100.0 * float(_sq3b_rows[_o]["diff_ci_lo"]),
                                  100.0 * float(_sq3b_rows[_o]["diff_ci_hi"]), 0.0)]
        _sq3b_rlo, _sq3b_rhi = min(_sq3b_all_ci), max(_sq3b_all_ci)
        _sq3b_rpad = 0.22 * (_sq3b_rhi - _sq3b_rlo)
        _sq3b_rxlim = (_sq3b_rlo - _sq3b_rpad, _sq3b_rhi + _sq3b_rpad)

        _sq3b_axL, _sq3b_axR = [], []
        for _i, _o in enumerate(_SQ3B_OUTCOMES):
            axL = fig_sq3b.add_subplot(_gs_b[_i, 0])
            axR = fig_sq3b.add_subplot(_gs_b[_i, 1])
            _sq3b_axL.append(axL)
            _sq3b_axR.append(axR)
            _r = _sq3b_rows[_o]

            # ---- LEFT: 51 states -------------------------------------------
            # Zero first and underneath. Every outcome is a CHANGE, so zero is the
            # only anchor that means anything, and on the CDI row it is the mark
            # that makes "both medians are negative" legible at a glance instead of
            # requiring a reader to parse a minus sign in a tick label.
            axL.axvline(0.0, color=_SQ3B_ZERO, lw=0.9, alpha=0.55, zorder=1)
            for _g in _SQ3B_GROUPS:
                _y0 = _SQ3B_ROW_Y[_g]
                _v = _sq3b_vals[(_o, _g)]
                axL.scatter(_v, _y0 + _sq3b_offsets(_v, _SQ3B_AMP), s=44,
                            color=_SQ3B_COLOUR[_g], alpha=0.75, edgecolor="white",
                            linewidth=0.7, zorder=4)
                _m = _sq3b_med[(_o, _g)]
                axL.vlines(_m, _y0 - 0.46, _y0 + 0.46, color=_SQ3B_COLOUR[_g],
                           lw=1.9, zorder=5)
                axL.plot([_m], [_y0], marker="D", ms=11.0,
                         color=_SQ3B_COLOUR[_g], markeredgecolor="white",
                         markeredgewidth=1.4, zorder=6)
                # ABOVE for the top row, BELOW for the bottom one: each label
                # sits on the outside of its own group, so it can never be read as
                # belonging to the other. Placing both above put the lower group's
                # label in the gap between the rows, where on the CER row — whose
                # two medians differ by 3 pp on an 85 pp axis — it landed directly
                # under the upper group's points.
                _lab_up = _y0 > 0.5
                axL.annotate(f"{_m:.2f}%".replace("-", "−"),
                             (_m, _y0 + (0.46 if _lab_up else -0.46)),
                             textcoords="offset points",
                             xytext=(0, 6 if _lab_up else -15), ha="center",
                             fontsize=10.0, fontweight="bold",
                             color=_SQ3B_COLOUR[_g], zorder=7)

            axL.set_yticks([_SQ3B_ROW_Y[g] for g in _SQ3B_GROUPS])
            axL.set_yticklabels([_SQ3B_GLABEL[g] for g in _SQ3B_GROUPS],
                                fontsize=9.0)
            axL.set_ylim(-1.02, 1.88)
            axL.set_xlabel(_SQ3B_XLAB[_o], fontsize=8.8, color="#4a545d")
            axL.xaxis.set_major_formatter(
                mticker.FuncFormatter(
                    lambda v, _: f"{v:.0f}%".replace("-", "−")))
            axL.tick_params(axis="x", labelsize=STYLE_TICK)
            axL.tick_params(axis="y", length=0)
            axL.grid(axis="x", color="#eef0f2", lw=0.6, zorder=0)
            axL.spines[["top", "right", "left"]].set_visible(False)
            axL.set_title(_SQ3B_LABEL[_o], fontsize=STYLE_PANEL, loc="left",
                          fontweight="bold", pad=16)

            # THE CDI ANCHOR. The one place in this figure where the canonical
            # sign is most likely to be misread: both CDI medians are negative and
            # a reader who has just been told "positive = coverage decline" needs
            # the other half stated where the values are, not only in the caption.
            # It is a LABEL, not a transformation — the values keep their sign
            # (D-E24's uniform "positive is adverse" holds across all three rows).
            # ---- RIGHT: the direct difference, read not recomputed -----------
            _d = 100.0 * float(_r["diff_state_median_coastal_minus_inland"])
            _lo = 100.0 * float(_r["diff_ci_lo"])
            _hi = 100.0 * float(_r["diff_ci_hi"])
            axR.axvline(0.0, color=_SQ3B_ZERO, lw=1.1, zorder=1)
            axR.errorbar([_d], [0.0], xerr=[[_d - _lo], [_hi - _d]], fmt="s",
                         ms=9.0, color=_SQ3B_INK, markeredgecolor="white",
                         markeredgewidth=1.0, ecolor=_SQ3B_INK, elinewidth=1.7,
                         capsize=5.5, capthick=1.7, zorder=4)
            axR.annotate(f"{_d:+.2f} pp".replace("-", "−"), (_d, 0.0),
                         textcoords="offset points", xytext=(0, 13),
                         ha="center", fontsize=11.0, fontweight="bold",
                         color=_SQ3B_INK, zorder=6)
            axR.annotate(
                (f"95% CI [{_lo:+.2f}, {_hi:+.2f}]").replace("-", "−"),
                (_d, 0.0), textcoords="offset points", xytext=(0, -22),
                ha="center", fontsize=8.4, color=_SQ3B_MUTED, zorder=6)
            axR.set_yticks([])
            axR.set_ylim(-0.9, 0.9)
            axR.set_xlim(*_sq3b_rxlim)
            axR.xaxis.set_major_formatter(mticker.FuncFormatter(
                lambda v, _: ("0" if abs(v) < 1e-9
                              else f"{v:+.0f}".replace("-", "−"))))
            axR.tick_params(axis="x", labelsize=STYLE_TICK)
            axR.grid(axis="x", color="#eef0f2", lw=0.6, zorder=0)
            axR.spines[["top", "right", "left"]].set_visible(False)

        _sq3b_axL[-1].set_xlabel(
            _SQ3B_XLAB[_SQ3B_OUTCOMES[-1]], fontsize=8.8, color="#4a545d")
        # The column header above names the contrast; this owes only the unit,
        # and the full sentence overran the narrow column and was clipped.
        # Percentage points, never % — these are differences between two levels.
        _sq3b_axR[-1].set_xlabel("Difference (percentage points)",
                                 fontsize=STYLE_AXIS_LABEL)

        # --- column headers, once each, above the grid -----------------------
        # Six repetitions of a methodological sentence is what this replaces.
        _bbL = _sq3b_axL[0].get_position()
        _bbR = _sq3b_axR[0].get_position()
        for _bb, _txt in ((_bbL, "State distributions"),
                          (_bbR, "Median difference: coastal-exposure "
                                 "− no coastal exposure")):
            fig_sq3b.text(0.5 * (_bb.x0 + _bb.x1), 0.898, _txt,
                          ha="center", va="bottom", fontsize=9.8,
                          fontweight="bold", color=_SQ3B_INK)

        fig_sq3b.suptitle(
            "Insurance-response indicators by coastal-flood exposure, 2023–2024",
            fontsize=STYLE_TITLE, fontweight="bold", y=0.982)
        fig_sq3b.text(
            0.5, 0.953,
            "One state-level outcome value per state · state = unit of "
            "inference · left panels use outcome-specific x-scales",
            ha="center", va="top", fontsize=STYLE_SUBTITLE, color="#4a545d")

        _sq3b_out = fig_path("sq3_coastal_inland_insurance_response.png")
        fig_sq3b.savefig(_sq3b_out, dpi=150, bbox_inches="tight")
        plt.close(fig_sq3b)
        print(f"Saved: {_sq3b_out}")
        print(f"  family = {list(_SQ3B_OUTCOMES)} (internal); displayed as "
              f"{[_SQ3B_LABEL[o] for o in _SQ3B_OUTCOMES]}")
        for _o in _SQ3B_OUTCOMES:
            _r = _sq3b_rows[_o]
            print(f"  {_o:13s} medians {_sq3b_med[(_o, _SQ3B_GROUPS[0])]:+7.3f}% / "
                  f"{_sq3b_med[(_o, _SQ3B_GROUPS[1])]:+7.3f}%   diff "
                  f"{100.0 * float(_r['diff_state_median_coastal_minus_inland']):+6.2f} pp  "
                  f"95% CI [{100.0 * float(_r['diff_ci_lo']):+6.2f}, "
                  f"{100.0 * float(_r['diff_ci_hi']):+6.2f}] pp  "
                  f"(Holm p = {float(_r['mwu_p_holm']):.5f}, r = "
                  f"{float(_r['rank_biserial_r']):+.3f}) — caption only, not drawn")
        print("  bootstrap NOT re-run; Holm NOT recomputed; both read from "
              "sq3_state_indicator_comparison.csv")

    # %%
    # =============================================================
    # FIGURE SQ3-3: state premium growth by coastal-flood exposure
    # =============================================================
    # SQ3-1's grammar applied to the premium block: 51 states on top, the direct
    # group contrast beneath. A reader who has read SQ3-1 should not have to learn
    # this figure.
    #
    # WHAT THE PLOTTED QUANTITY IS, precisely, because three nearby quantities are
    # not it. Each state's value is g_median[s] — the percentage change in that
    # state's OWN true policy-level median policyCost between the 2023 and the 2024
    # in-force snapshot (D-E29). The group summary is then the MEDIAN ACROSS those
    # per-state growth rates. So "coastal-exposure median = 11.67%" says: the median
    # coastal-exposure state saw its own median premium rise by about 11.67%. It
    # does NOT say that a pooled coastal median premium rose by 11.67%, that every
    # state rose by that, or that any particular policy did.
    #
    # THE POOLED ROWS ARE NOT THIS FIGURE, and the gap is big enough to matter: the
    # same artefact carries pooled_descriptive rows whose median premiums move
    # $795 -> $906 (+13.96%) and $798 -> $900 (+12.78%). Those are ~2 percentage
    # points away from the state-median growth above, purely because of aggregation
    # — a pooled median is dominated by the largest markets, a median of state
    # growth rates counts Rhode Island once and Florida once. Drawing both would
    # invite exactly the conflation the design audit kept them apart to prevent, so
    # only row_kind == "state" and the single group_difference row are read here.
    # The pooled quantities stay in the table and the text.
    #
    # REPEATED CROSS-SECTION (D-E28). No persistent policy identifier links the two
    # snapshots — the 2023 and 2024 in-force sets share zero id values — so this is
    # a comparison of two independently drawn cross-sections of whoever held a
    # policy on each 31 December. It is NOT within-policy repricing, NOT the same
    # policies becoming dearer, and NOT a composition-free Risk Rating 2.0 price
    # effect: policies enter and leave between the dates, and exit is not random
    # (it is what CER measures). The subtitle carries that warning on the image
    # itself rather than leaving it to a caption that travels separately.
    #
    # NO RANK TEST, DELIBERATELY (D-E37). No Mann-Whitney U, no rank-biserial, no
    # p-value, no star, and premium is NOT a fourth member of the CER/CDI/DII Holm
    # family. The estimand is a magnitude and the interval estimates it; the
    # absence is a completed design decision, not a gap, and this figure must not
    # quietly restore symmetry with SQ3-1 and SQ3-2 by adding one.
    _SQ3C_STEM = "sq3_coastal_inland_premium_growth"
    _SQ3C_METRIC = "g_median"          # D-E29 primary; g_mean is secondary (D-E30)
    _SQ3C_GROUPS = ("coastal_exposure", "no_coastal_exposure")
    _SQ3C_GLABEL = {"coastal_exposure": "Coastal-exposure states",
                    "no_coastal_exposure": "No coastal exposure"}
    _SQ3C_COLOUR = {"coastal_exposure": "#5D3A9B",        # violet (D-E40)
                    "no_coastal_exposure": "#0B7A75"}     # teal   (D-E40)
    # NOT YEAR_COLORS, and here that matters more than anywhere: the outcome IS a
    # 2023-vs-2024 comparison, so blue/orange on the two state groups would put
    # year-coded hues on group membership in the one figure most likely to be
    # misread that way.
    _SQ3C_INK, _SQ3C_MUTED, _SQ3C_ZERO = "#2f3640", "#6b7280", "#43505c"

    _sq3c_dir = os.path.join(BASE_DIR, "output", "tables", "sq3", "coastal_inland")
    _sq3c_csv = os.path.join(_sq3c_dir, "sq3_premium_development.csv")
    _sq3c_manifest = os.path.join(_sq3c_dir, "sq3_coastal_inland_manifest.json")
    _sq3c_fiar_in = os.path.join(_PROC_DIR, "fiar_tract_B19013_2024.parquet")

    _sq3c_reason = _sq3_premium_stale_reason(
        _sq3c_csv, _sq3c_manifest, _sq3c_fiar_in)
    if _sq3c_reason:
        print(f"SKIPPED {_SQ3C_STEM}: {_sq3c_reason}")
    else:
        _sq3c_all = pd.read_csv(_sq3c_csv)

        # --- rows are selected SEMANTICALLY, never by position ---------------
        _sq3c_st = _sq3c_all[_sq3c_all["row_kind"].astype(str) == "state"].copy()
        if len(_sq3c_st) != 51:
            raise RuntimeError(
                f"{os.path.basename(_sq3c_csv)} holds {len(_sq3c_st)} state rows; "
                f"51 are expected, one per state and DC.")
        if bool(_sq3c_st["state_abbr"].duplicated().any()):
            raise RuntimeError("duplicate state rows: one state contributes "
                               "exactly one growth observation.")
        _sq3c_seen = set(_sq3c_st["group"].astype(str))
        if _sq3c_seen != set(_SQ3C_GROUPS):
            raise RuntimeError(
                f"unexpected group values {sorted(_sq3c_seen)}; this figure "
                f"encodes exactly {list(_SQ3C_GROUPS)}. D-E39's thesis labels are "
                f"applied at draw time and must not appear in the analysis CSV.")
        if _SQ3C_METRIC not in _sq3c_st.columns:
            raise RuntimeError(
                f"{_SQ3C_METRIC!r} is missing from {os.path.basename(_sq3c_csv)}.")
        if not bool(np.isfinite(_sq3c_st[_SQ3C_METRIC].to_numpy(dtype=float)).all()):
            raise RuntimeError(
                f"non-finite {_SQ3C_METRIC} values would be dropped silently by "
                f"the scatter, leaving fewer points than the caption claims.")

        # The single canonical primary contrast. Selected on BOTH metric and role,
        # so a future artefact that added a g_mean difference row could not be
        # picked up by accident — D-E30 keeps the mean descriptive, and the audit
        # found mean-growth summaries can even reverse the group ordering.
        _sq3c_diff_all = _sq3c_all[
            (_sq3c_all["row_kind"].astype(str) == "group_difference")
            & (_sq3c_all["metric"].astype(str) == _SQ3C_METRIC)
            & (_sq3c_all["metric_role"].astype(str) == "primary")]
        if len(_sq3c_diff_all) != 1:
            raise RuntimeError(
                f"{len(_sq3c_diff_all)} group_difference rows for "
                f"metric={_SQ3C_METRIC!r}, role='primary'; exactly one is needed. "
                f"Rows present: "
                f"{_sq3c_all.loc[_sq3c_all['row_kind'] == 'group_difference', ['metric', 'metric_role']].to_dict('records')}")
        _sq3c_r = _sq3c_diff_all.iloc[0]

        # D-E37 GUARD. The rank-test columns exist and must stay empty. If a future
        # run ever populated them, that is a design change and this figure — which
        # states on its own face that no rank test was run — must stop rather than
        # keep drawing a claim its source no longer supports.
        for _c3 in ("mwu_U", "mwu_p_raw", "rank_biserial_r"):
            if np.isfinite(float(_sq3c_r[_c3])):
                raise RuntimeError(
                    f"{_c3} is populated in the premium group_difference row. "
                    f"D-E37 omits the premium rank test deliberately; a value here "
                    f"means the design changed and the figure's framing is stale.")

        _sq3c_vals = {g: 100.0 * _sq3c_st.loc[_sq3c_st["group"] == g,
                                              _SQ3C_METRIC].to_numpy(dtype=float)
                      for g in _SQ3C_GROUPS}
        for _g3, _want3 in zip(_SQ3C_GROUPS,
                               (int(_sq3c_r["n_coastal_states"]),
                                int(_sq3c_r["n_inland_states"]))):
            if len(_sq3c_vals[_g3]) != _want3:
                raise RuntimeError(
                    f"{_g3}: {len(_sq3c_vals[_g3])} states plotted, {_want3} in "
                    f"the canonical difference row.")

        # --- ANNOTATION ASSERTS, in raw ratio space --------------------------
        # The group medians are recomputed from the 51 PLOTTED points and checked
        # against the canonical difference row, and then again against the
        # group_state_distribution summaries — three sources that must agree.
        _sq3c_med = {g: float(np.median(v)) / 100.0
                     for g, v in _sq3c_vals.items()}
        _assert_drawn(_SQ3C_STEM, "coastal-exposure median state growth (ratio)",
                      _sq3c_med["coastal_exposure"],
                      float(_sq3c_r["coastal_state_median"]), tol=1e-12)
        _assert_drawn(_SQ3C_STEM, "no-coastal-exposure median state growth (ratio)",
                      _sq3c_med["no_coastal_exposure"],
                      float(_sq3c_r["inland_state_median"]), tol=1e-12)
        _assert_drawn(_SQ3C_STEM, "coastal - no-coastal growth difference (ratio)",
                      _sq3c_med["coastal_exposure"] - _sq3c_med["no_coastal_exposure"],
                      float(_sq3c_r["diff_state_median_coastal_minus_inland"]),
                      tol=1e-9)
        _sq3c_dist = _sq3c_all[
            (_sq3c_all["row_kind"].astype(str) == "group_state_distribution")
            & (_sq3c_all["metric"].astype(str) == _SQ3C_METRIC)]
        for _g3 in _SQ3C_GROUPS:
            _hit3 = _sq3c_dist[_sq3c_dist["group"].astype(str) == _g3]
            if len(_hit3) == 1:
                _assert_drawn(_SQ3C_STEM, f"{_g3} median vs its distribution row",
                              _sq3c_med[_g3], float(_hit3.iloc[0]["median"]),
                              tol=1e-12)

        # READ, never recomputed. D-E25's state bootstrap ran inside the stage.
        _sq3c_d = 100.0 * float(_sq3c_r["diff_state_median_coastal_minus_inland"])
        _sq3c_lo = 100.0 * float(_sq3c_r["diff_ci_lo"])
        _sq3c_hi = 100.0 * float(_sq3c_r["diff_ci_hi"])
        if not (np.isfinite(_sq3c_lo) and np.isfinite(_sq3c_hi)):
            raise RuntimeError("the stored premium interval is not finite.")
        if not (_sq3c_lo < _sq3c_hi):
            raise RuntimeError(
                f"the stored interval [{_sq3c_lo}, {_sq3c_hi}] is not ordered.")
        if not (_sq3c_lo <= _sq3c_d <= _sq3c_hi):
            raise RuntimeError(
                f"the stored interval [{_sq3c_lo}, {_sq3c_hi}] does not contain "
                f"its own point estimate {_sq3c_d}.")

        # --- outlier labels, by the same objective rule used in SQ3-1 --------
        # Computed, not assumed. On the current data no state crosses its own
        # group's fence, so the figure carries no abbreviations — but the rule is
        # run every time rather than an empty list being written in.
        _sq3c_labels: list[tuple[str, float, str]] = []
        for _g3 in _SQ3C_GROUPS:
            _v3 = _sq3c_vals[_g3]
            _q1_3, _q3_3 = np.percentile(_v3, [25.0, 75.0])
            _iqr3 = _q3_3 - _q1_3
            _flo3, _fhi3 = _q1_3 - 1.5 * _iqr3, _q3_3 + 1.5 * _iqr3
            _blk3 = _sq3c_st[_sq3c_st["group"] == _g3]
            for _ab3, _vv3 in zip(_blk3["state_abbr"],
                                  100.0 * _blk3[_SQ3C_METRIC].to_numpy(float)):
                if _vv3 < _flo3 or _vv3 > _fhi3:
                    _sq3c_labels.append((str(_ab3), float(_vv3), _g3))
        print(f"  {_SQ3C_STEM}: 1.5xIQR-fence labels = "
              f"{sorted(l[0] for l in _sq3c_labels) or 'none'}")

        # Deterministic, seedless jitter — the SQ3-1 scheme, unchanged.
        _SQ3C_JITTER = (0.0, 0.58, -0.58, 0.29, -0.29)

        def _sq3c_offsets(values: np.ndarray, amp: float) -> np.ndarray:
            order = np.argsort(values, kind="mergesort")
            out = np.empty(len(values), dtype=float)
            for _rank, _idx in enumerate(order):
                out[_idx] = amp * _SQ3C_JITTER[_rank % len(_SQ3C_JITTER)]
            return out

        # ---------------------------------------------------------------------
        fig_sq3c = plt.figure(figsize=(10.4, 6.5))
        _gs_c = fig_sq3c.add_gridspec(2, 1, height_ratios=[3.05, 0.78], hspace=0.42)
        ax_cA = fig_sq3c.add_subplot(_gs_c[0, 0])
        ax_cB = fig_sq3c.add_subplot(_gs_c[1, 0])

        _SQ3C_ROW_Y = {"coastal_exposure": 1.0, "no_coastal_exposure": 0.0}
        _SQ3C_AMP = 0.30

        # --- PANEL A ---------------------------------------------------------
        # Zero = no change in a state's median premium. Subordinate, but present:
        # one state sits just below it, and without the line a reader cannot tell
        # whether the left tail crosses over.
        ax_cA.axvline(0.0, color=_SQ3C_ZERO, lw=0.9, alpha=0.55, zorder=1)
        for _g3 in _SQ3C_GROUPS:
            _y03 = _SQ3C_ROW_Y[_g3]
            _v3 = _sq3c_vals[_g3]
            ax_cA.scatter(_v3, _y03 + _sq3c_offsets(_v3, _SQ3C_AMP), s=52,
                          color=_SQ3C_COLOUR[_g3], alpha=0.75, edgecolor="white",
                          linewidth=0.8, zorder=4)
            _m3 = 100.0 * _sq3c_med[_g3]
            ax_cA.vlines(_m3, _y03 - 0.46, _y03 + 0.46, color=_SQ3C_COLOUR[_g3],
                         lw=2.0, zorder=5)
            ax_cA.plot([_m3], [_y03], marker="D", ms=13.0,
                       color=_SQ3C_COLOUR[_g3], markeredgecolor="white",
                       markeredgewidth=1.5, zorder=6)
            _up3 = _y03 > 0.5
            ax_cA.annotate(f"{_m3:.2f}%".replace("-", "−"),
                           (_m3, _y03 + (0.46 if _up3 else -0.46)),
                           textcoords="offset points",
                           xytext=(0, 7 if _up3 else -16), ha="center",
                           fontsize=11.5, fontweight="bold",
                           color=_SQ3C_COLOUR[_g3], zorder=7)

        for _ab3, _vv3, _g3 in _sq3c_labels:      # empty on the current data
            ax_cA.annotate(_ab3, (_vv3, _SQ3C_ROW_Y[_g3]),
                           textcoords="offset points", xytext=(0, -15),
                           ha="center", va="top", fontsize=9.0,
                           fontweight="bold", color=_SQ3C_COLOUR[_g3], zorder=7)

        ax_cA.set_yticks([_SQ3C_ROW_Y[g] for g in _SQ3C_GROUPS])
        ax_cA.set_yticklabels(
            [f"{_SQ3C_GLABEL[g]}\n(n = {len(_sq3c_vals[g])})"
             for g in _SQ3C_GROUPS], fontsize=10.5)
        ax_cA.set_ylim(-1.02, 1.88)
        # PERCENT. These are growth RATES, not differences between rates.
        ax_cA.set_xlabel(
            "Change in state median policy premium, 2023–2024 (%)",
            fontsize=STYLE_AXIS_LABEL)
        _cA_lo = float(min(v.min() for v in _sq3c_vals.values()))
        _cA_hi = float(max(v.max() for v in _sq3c_vals.values()))
        _cA_pad = 0.09 * (_cA_hi - _cA_lo)
        ax_cA.set_xlim(_cA_lo - _cA_pad, _cA_hi + _cA_pad)
        ax_cA.xaxis.set_major_locator(mticker.MultipleLocator(5.0))
        ax_cA.xaxis.set_major_formatter(
            mticker.FuncFormatter(lambda v, _: f"{v:.0f}%".replace("-", "−")))
        ax_cA.tick_params(axis="x", labelsize=STYLE_TICK)
        ax_cA.tick_params(axis="y", length=0)
        ax_cA.grid(axis="x", color="#e8e8e8", lw=0.6, zorder=0)
        ax_cA.spines[["top", "right", "left"]].set_visible(False)
        ax_cA.set_title("A   Distribution of state premium growth",
                        fontsize=STYLE_PANEL, loc="left", pad=9)

        # --- PANEL B ---------------------------------------------------------
        ax_cB.axvline(0.0, color=_SQ3C_ZERO, lw=1.1, zorder=1)
        ax_cB.errorbar([_sq3c_d], [0.0],
                       xerr=[[_sq3c_d - _sq3c_lo], [_sq3c_hi - _sq3c_d]],
                       fmt="s", ms=10.0, color=_SQ3C_INK,
                       markeredgecolor="white", markeredgewidth=1.1,
                       ecolor=_SQ3C_INK, elinewidth=1.8, capsize=6.0,
                       capthick=1.8, zorder=4)
        _c_d_txt = f"{_sq3c_d:+.2f}".replace("-", "−")
        _c_l_txt = f"{_sq3c_lo:+.2f}".replace("-", "−")
        _c_h_txt = f"{_sq3c_hi:+.2f}".replace("-", "−")
        # BOTH LABELS ARE KEPT OFF THE ZERO LINE. SQ3-1 could centre them on the
        # estimate because its estimate sat far from zero; here it sits at
        # +0.71 pp and a centred label straddles the very line the reader has to
        # see the interval cross. The estimate is therefore left-aligned just
        # right of its marker, and the interval text is anchored at the interval's
        # LOW end, where the panel is empty. Nothing is drawn over the zero line.
        ax_cB.annotate(f"{_c_d_txt} pp", (_sq3c_d, 0.0),
                       textcoords="offset points", xytext=(9, 12), ha="left",
                       fontsize=12.0, fontweight="bold", color=_SQ3C_INK,
                       zorder=6)
        ax_cB.annotate(f"95% CI [{_c_l_txt}, {_c_h_txt}] pp", (_sq3c_lo, 0.0),
                       textcoords="offset points", xytext=(0, -25), ha="left",
                       fontsize=9.5, color=_SQ3C_MUTED, zorder=6)
        ax_cB.set_yticks([])
        ax_cB.set_ylim(-0.85, 0.85)
        # PERCENTAGE POINTS. A difference between two growth rates is not a rate.
        ax_cB.set_xlabel(
            "Coastal-exposure − no coastal exposure (percentage points)",
            fontsize=STYLE_AXIS_LABEL)
        # Symmetric about zero, derived from the interval itself. The interval is
        # wide relative to the estimate and that IS part of the result, so the axis
        # is framed to make the zero-crossing unmistakable rather than to make the
        # marker look far from zero.
        _cB_half = 1.25 * max(abs(_sq3c_lo), abs(_sq3c_hi))
        ax_cB.set_xlim(-_cB_half, _cB_half)
        ax_cB.xaxis.set_major_formatter(mticker.FuncFormatter(
            lambda v, _: ("0.00" if abs(v) < 1e-9
                          else f"{v:+.2f}".replace("-", "−"))))
        ax_cB.tick_params(axis="x", labelsize=STYLE_TICK)
        ax_cB.grid(axis="x", color="#e8e8e8", lw=0.6, zorder=0)
        ax_cB.spines[["top", "right", "left"]].set_visible(False)
        ax_cB.set_title("B   Median difference: coastal-exposure − no coastal "
                        "exposure", fontsize=STYLE_PANEL, loc="left", pad=9)

        fig_sq3c.suptitle(
            "State premium growth by coastal-flood exposure, 2023–2024",
            fontsize=STYLE_TITLE, fontweight="bold", y=1.005)
        # THE WARNING GOES ON THE IMAGE, not only in a caption: a PNG on a slide
        # travels without its caption, and "premium growth" is the phrase a reader
        # is most likely to hear as "the same policies got dearer".
        fig_sq3c.text(
            0.5, 0.958,
            "Repeated cross-section — 2023 and 2024 in-force policy snapshots, "
            "not the same policies",
            ha="center", va="top", fontsize=STYLE_SUBTITLE, color="#4a545d")

        _sq3c_out = fig_path("sq3_coastal_inland_premium_growth.png")
        fig_sq3c.savefig(_sq3c_out, dpi=150, bbox_inches="tight")
        plt.close(fig_sq3c)
        print(f"Saved: {_sq3c_out}")
        print(f"  metric = {_SQ3C_METRIC!r} (D-E29 primary; g_mean is D-E30 "
              f"secondary and is NOT plotted)")
        print(f"  states plotted = {len(_sq3c_st)} "
              f"({len(_sq3c_vals['coastal_exposure'])} coastal-exposure / "
              f"{len(_sq3c_vals['no_coastal_exposure'])} no coastal exposure)")
        print(f"  median state growth = "
              f"{100.0 * _sq3c_med['coastal_exposure']:.4f}% / "
              f"{100.0 * _sq3c_med['no_coastal_exposure']:.4f}%")
        print(f"  difference = {_sq3c_d:+.4f} pp  95% CI "
              f"[{_sq3c_lo:+.4f}, {_sq3c_hi:+.4f}] pp (read from the artefact)")
        print(f"  pooled premium rows exist in the source and are NOT plotted "
              f"(D-E19-style separation): they are a different estimand")
        print(f"  no MWU, no rank-biserial, no Holm — D-E37 omits the premium "
              f"rank test deliberately; group_test_status = "
              f"{_sq3c_r['group_test_status']!r}")





    # %%
    # =============================================================
    # FIGURE: SQ3 — FL / AZ / IL FIAR levels, against the national reference
    # =============================================================
    # The presentation twin of the retired coastal/inland dot plot, for the three
    # SQ3 CASE STATES. Four markers on one axis: the headline-year equal-tract
    # median FIAR of Florida, Arizona and Illinois, and of the nation.
    #
    # ONE ESTIMAND, FOUR ROWS — the whole design constraint, and the reason this
    # figure exists separately from sq3_fl_az_il_national_distribution. That one
    # plots each state's national PERCENTILE RANK; this one plots the LEVEL, in
    # per cent of household income, which is the quantity the chapter states in
    # prose and the only one a reader can compare against the national number
    # without a rank scale in front of them. The state values are
    # 11_SQ3_statecomparison.py's fiar_median_equal_tract — the median of tract
    # FIAR_median over the state's retained tracts, each tract counting once.
    # 09_SQ1_national writes BOTH weightings into 02_fiar_distribution_{year}.csv,
    # distinguished only by the `weighting` column: equal_tract, the CBO-analog
    # construction, and policy_count. The two differ by more than the entire
    # spread of the three state markers, so picking the wrong one would not look
    # wrong; it would look like a finding. The national row is therefore selected
    # on `weighting == "equal_tract"` AND `statistic == "P50"` BY NAME, the
    # selection is asserted unique, and the artefact's own interpretation string
    # is checked to still describe tract weighting rather than policy weighting.
    #
    # POINTS ONLY, DELIBERATELY. 11_SQ3_statecomparison.py publishes no interval
    # for fiar_median_equal_tract: 02_fiar_levels.csv carries the medians and
    # n_tracts and nothing else. The one interval that exists in the fl_az_il
    # folder — fiar_h4_state_rank_levels_ci.csv — is for the states' median
    # national PERCENTILE RANK, a 0–100 rank scale, not for a FIAR level in per
    # cent of income. Drawing it here would put a rank-scale interval on a
    # level-scale axis: numerically it would render, and it would be wrong by a
    # factor nobody could see. The national row does carry ci_low/ci_high, but a
    # figure where one of four markers has whiskers reads as "that one is
    # uncertain and the others are not", which is the opposite of the truth. So
    # no marker gets an interval, and the footnote says why. Nothing is
    # bootstrapped here — this file draws published numbers, it does not produce
    # them.
    #
    # NO BENCHMARK, NO TEST. No CBO line (that comparison is SQ1's, and
    # fiar_benchmark_comparison is where it is drawn), no p-value, no stars, no
    # percentile ranks. The FL-minus-comparison rank test exists in
    # fiar_h4_fl_az_il_rank_test.csv and is a table result the chapter reports in
    # text; a starred contrast here is how a descriptive level comparison starts
    # being read as a test of something.
    _fl3_year     = max(YEARS)
    _fl3_dir      = os.path.join(BASE_DIR, "output", "tables", "sq3", "fl_az_il")
    _fl3_csv      = os.path.join(_fl3_dir, "02_fiar_levels.csv")
    _fl3_manifest = os.path.join(_fl3_dir, "sq3_statecomparison_manifest.json")
    _fl3_fiar_in  = os.path.join(_PROC_DIR, f"fiar_tract_B19013_{_fl3_year}.parquet")
    _fl3_dist_csv = os.path.join(_SQ1_PRIMARY_DIR,
                                 f"02_fiar_distribution_{_fl3_year}.csv")

    # The guard runs BEFORE anything is read for plotting, and it is the SAME
    # guard the coastal/inland figure uses — digest first and final, mtime only
    # where there is no manifest, fail closed on a manifest that cannot name the
    # FIAR input. Skipping rather than raising is this file's convention for an
    # upstream artefact it cannot use: one stale stage must not cost the other
    # ~90 figures their run. The message carries the diagnosis and the command,
    # so a skip cannot be mistaken for a success.
    _fl3_reason = _sq3_statecomparison_stale_reason(
        _fl3_csv, _fl3_manifest, _fl3_fiar_in)
    if _fl3_reason:
        print(f"SKIPPED sq3_fl_az_il_fiar_level_comparison: {_fl3_reason}")
    else:
        _fl3_states = list(_FLAZ_STATES)          # FL, AZ, IL — the SQ3 case set
        _fl3_names  = {"FL": "Florida", "AZ": "Arizona", "IL": "Illinois"}

        _fl3_all = pd.read_csv(_fl3_csv)
        _fl3_yr  = _fl3_all[_fl3_all["year"] == _fl3_year]

        # One row per state, selected by state_abbr and asserted unique. A state
        # that appeared twice (two vintages of the same year, say) would
        # otherwise be plotted from whichever came first in the file.
        _fl3_rows_src: dict[str, "pd.Series"] = {}
        for _st3 in _fl3_states:
            _hit3 = _fl3_yr[_fl3_yr["state_abbr"] == _st3]
            if len(_hit3) != 1:
                raise RuntimeError(
                    f"{os.path.basename(_fl3_csv)} gives {len(_hit3)} rows for "
                    f"year={_fl3_year}, state_abbr={_st3!r}, and this figure "
                    f"needs exactly one. It plots one marker per case state and "
                    f"must not choose between candidate rows. States present for "
                    f"{_fl3_year}: "
                    f"{sorted(_fl3_yr['state_abbr'].astype(str).unique())}.")
            _fl3_rows_src[_st3] = _hit3.iloc[0]

        # --- national: the SAME estimand, selected by name, asserted unique ----
        _fl3_dist = pd.read_csv(_require_sq1_primary(_fl3_dist_csv))
        _fl3_nat_hit = _fl3_dist[(_fl3_dist["year"] == _fl3_year)
                                 & (_fl3_dist["weighting"] == "equal_tract")
                                 & (_fl3_dist["statistic"] == "P50")]
        if len(_fl3_nat_hit) != 1:
            raise RuntimeError(
                f"{os.path.basename(_fl3_dist_csv)} gives {len(_fl3_nat_hit)} "
                f"rows for year={_fl3_year}, weighting='equal_tract', "
                f"statistic='P50', and this figure needs exactly one. Without an "
                f"unambiguous equal-tract national median there is no national "
                f"marker that is the same estimand as the three state markers, "
                f"and the figure must not guess one. Weightings present: "
                f"{sorted(_fl3_dist['weighting'].astype(str).unique())}; "
                f"statistics present: "
                f"{sorted(_fl3_dist['statistic'].astype(str).unique())}.")
        _fl3_nat_r = _fl3_nat_hit.iloc[0]

        # The `weighting` value is a label; this checks the artefact's own prose
        # still describes what that label is supposed to mean, so a renamed or
        # repurposed category cannot slip through the selection above. Both
        # halves matter: equal-tract weighting is the one that counts TRACTS, and
        # the failure worth catching is the `equal_tract` label having drifted
        # onto the policy-weighted construction.
        _fl3_interp = str(_fl3_nat_r["weighting_interpretation"]).lower()
        if "tract" not in _fl3_interp or "polic" in _fl3_interp:
            raise RuntimeError(
                f"the row selected as the national equal-tract median describes "
                f"itself as {_fl3_nat_r['weighting_interpretation']!r}, which "
                f"does not read as equal-tract weighting. The three state medians "
                f"ARE equal-tract, so drawing this beside them would put two "
                f"different estimands on one axis.")

        _fl3_vals = {_st3: float(_r3["fiar_median_equal_tract"])
                     for _st3, _r3 in _fl3_rows_src.items()}
        _fl3_nat  = float(_fl3_nat_r["estimate"])

        # Percentage units for display only; every value above is the ratio the
        # artefacts store.
        _fl3_pct = {_st3: 100.0 * _v3 for _st3, _v3 in _fl3_vals.items()}
        _fl3_natp = 100.0 * _fl3_nat

        # ANNOTATION ASSERT. Every number on this image is a marker's own
        # position, so what can go wrong is not arithmetic but PLUMBING: a value
        # overwritten between selection and draw, or the policy-weighted column
        # read where the equal-tract one was meant. Both are caught by re-reading
        # the two artefacts independently, re-selecting by name, and comparing
        # what is about to be printed against what came back. Checked at 0.005 pp
        # — half the last digit each label shows. The state check names the
        # COLUMN explicitly, which is the half of the plumbing a re-read of the
        # same DataFrame would not have caught.
        _fl3_chk = pd.read_csv(_fl3_csv)
        for _st3 in _fl3_states:
            _crow3 = _fl3_chk[(_fl3_chk["year"] == _fl3_year)
                              & (_fl3_chk["state_abbr"] == _st3)].iloc[0]
            _assert_drawn("sq3_fl_az_il_fiar_level_comparison",
                          f"{_st3} equal-tract median FIAR (%)",
                          _fl3_pct[_st3],
                          100.0 * float(_crow3["fiar_median_equal_tract"]),
                          tol=0.005)
        _fl3_natchk = pd.read_csv(_fl3_dist_csv)
        _fl3_natchk = _fl3_natchk[(_fl3_natchk["year"] == _fl3_year)
                                  & (_fl3_natchk["weighting"] == "equal_tract")
                                  & (_fl3_natchk["statistic"] == "P50")].iloc[0]
        _assert_drawn("sq3_fl_az_il_fiar_level_comparison",
                      "national equal-tract median FIAR (%)",
                      _fl3_natp, 100.0 * float(_fl3_natchk["estimate"]),
                      tol=0.005)

        fig_fl3, ax_fl3 = plt.subplots(figsize=(9.8, 4.9))

        # THE STATE COLOURS THIS CHAPTER ALREADY USES — _FLAZ_COLORS, the same
        # mapping sq3_fl_az_il_national_distribution and
        # sq3_risk_vs_burden_normalisation draw from. A reader who has learnt
        # that Illinois is green should not have to relearn it one figure later.
        # The national row is deliberately grey and diamond-shaped: a neutral
        # reference, not a target and not a threshold.
        _FL3_NAT_COL = "#6b7280"
        # Case state first, then the comparisons, then the reference — reading
        # order matches how the chapter introduces them. The national row sits a
        # little below the state block rather than one full step down, so the eye
        # sees "three states, plus a reference" without a rule being drawn to say
        # so.
        _fl3_top = float(len(_fl3_states))            # FL at the top, one step each
        _fl3_plot = [(_fl3_top - _i3, _fl3_names[_st3], _fl3_pct[_st3], "o",
                      _FLAZ_COLORS[_st3], 17.0)
                     for _i3, _st3 in enumerate(_fl3_states)]
        _fl3_plot += [(-0.35, f"National {_fl3_year}", _fl3_natp, "D",
                       _FL3_NAT_COL, 14.0)]

        # NO VERTICAL GUIDE AT THE NATIONAL VALUE, for the same reason the
        # coastal/inland figure has none: a full-height rule through a burden
        # axis reads as a threshold whatever its colour, and the national level
        # is the one marker here that must not look like one. It also lands on
        # top of Arizona's marker, which sits 0.01 pp away in this year. The grey
        # diamond carries the "reference, not target" job on its own.
        for _y3f, _lbl3f, _val3f, _mk3f, _col3f, _ms3f in _fl3_plot:
            ax_fl3.plot([_val3f], [_y3f], marker=_mk3f, ms=_ms3f, color=_col3f,
                        markeredgecolor="white", markeredgewidth=1.2, zorder=4)
            ax_fl3.annotate(f"{_val3f:.2f}%", (_val3f, _y3f),
                            textcoords="offset points", xytext=(0, 19),
                            ha="center", fontsize=13.5, fontweight="bold",
                            color=_col3f)

        ax_fl3.set_yticks([_r3f[0] for _r3f in _fl3_plot])
        ax_fl3.set_yticklabels([_r3f[1] for _r3f in _fl3_plot], fontsize=12.5)
        ax_fl3.set_ylim(-1.05, 3.75)
        ax_fl3.set_xlabel(
            "Flood-insurance affordability ratio (% of household income)",
            fontsize=11.0)
        # Whitespace either side of the four points, scaled to their own spread so
        # the value labels never collide with the frame whatever the numbers
        # become.
        _fl3_allp = [_r3f[2] for _r3f in _fl3_plot]
        _fl3_lo_x, _fl3_hi_x = min(_fl3_allp), max(_fl3_allp)
        _fl3_pad = max(0.12, 0.60 * (_fl3_hi_x - _fl3_lo_x))
        ax_fl3.set_xlim(_fl3_lo_x - _fl3_pad, _fl3_hi_x + _fl3_pad)
        # The axis is NEVER coarser than the point labels: each marker prints its
        # value to two decimals, so a reader has to be able to locate "0.99%"
        # between two ticks. Two decimals is the floor and the tick STEP decides
        # whether even that is enough — the same rule, and the same failure it
        # was written for (two adjacent ticks carrying the same label), as the
        # coastal/inland axis above.
        ax_fl3.xaxis.set_major_locator(mticker.MaxNLocator(nbins=5))
        _fl3_ticks = np.asarray(ax_fl3.get_xticks(), dtype=float)
        _fl3_step = (float(np.min(np.diff(_fl3_ticks)))
                     if _fl3_ticks.size > 1 else 1.0)
        _fl3_dec = 2 if _fl3_step >= 0.01 else 3
        ax_fl3.xaxis.set_major_formatter(
            mticker.FuncFormatter(lambda v, _: f"{v:.{_fl3_dec}f}%"))
        ax_fl3.tick_params(axis="x", labelsize=10.5)
        ax_fl3.tick_params(axis="y", length=0)
        ax_fl3.grid(axis="x", color="#e8e8e8", lw=0.6, zorder=0)
        ax_fl3.spines[["top", "right", "left"]].set_visible(False)

        fig_fl3.suptitle(
            "Flood-insurance burden in the three case states, against the "
            "national level",
            fontsize=STYLE_TITLE, fontweight="bold", y=1.055)
        fig_fl3.text(
            0.5, 0.985,
            f"{_fl3_year} equal-tract median FIAR; national level shown for "
            f"reference · descriptive comparison",
            ha="center", va="top", fontsize=10.5, color="#4a545d")
        fig_fl3.text(
            0.5, -0.055,
            "Equal-tract weighting: each retained tract counts once, so a state's "
            "value is the burden of its typical insured tract. Points only — "
            "the analysis publishes no confidence interval for these state "
            "medians.",
            ha="center", va="top", fontsize=8.5, color="#6b7280")

        _fl3_out = fig_path("sq3_fl_az_il_fiar_level_comparison.png")
        fig_fl3.savefig(_fl3_out, dpi=150, bbox_inches="tight")
        plt.close(fig_fl3)
        print(f"Saved: {_fl3_out}")
        for _st3 in _fl3_states:
            print(f"  {_st3} P50 (equal tract) = {_fl3_vals[_st3]:.6f}  "
                  f"({_fl3_pct[_st3]:.2f}%, "
                  f"n_tracts={int(_fl3_rows_src[_st3]['n_tracts']):,})")
        print(f"  National P50 (equal tract) = {_fl3_nat:.6f}  ({_fl3_natp:.2f}%)")
        print(f"  estimand = equal-tract median FIAR (P50), identical for all "
              f"four markers; year = {_fl3_year}; no intervals drawn")
        print(f"  national row: weighting={_fl3_nat_r['weighting']!r} "
              f"(n_tracts={int(_fl3_nat_r['n_tracts']):,}, "
              f"n_policies={int(_fl3_nat_r['n_policies']):,})")

    # %%
    # =============================================================
    # FIGURE: US county choropleth of the NRI flood EAL
    # =============================================================
    # Ported from 16_illustration.py (Block 7). The spatial distribution of flood risk
    # itself: FEMA NRI expected annual loss from coastal + inland flooding (CFLD_EALT +
    # IFLD_EALT, $), aggregated from census tracts to counties (county flood EAL = sum
    # of the county's tract EALs) and drawn as a choropleth. Unlike the SECTION 8
    # poverty choropleths this reads the NRI table DIRECTLY (not the ACS poverty
    # universe), so
    # coverage is the full national set of NRI tracts. County polygons + state outlines
    # + the CONUS window match the SECTION 8 poverty-share choropleth. Flood EAL spans
    # orders of magnitude and is heavily right-skewed (a handful of coastal metros
    # dominate), so the colour scale is LOGARITHMIC; counties with no modelled flood
    # loss (EAL 0 or absent from NRI) are drawn in neutral grey.

    # County polygons: loaded here because SQ3 runs before the SECTION 8 choropleths
    # that also load _counties (SECTION 8 reloads it identically).
    with open(os.path.join(RAW_DIR, "geojson-counties-fips.json")) as _fh:
        _counties = json.load(_fh)

    # county flood EAL = sum of tract (coastal + inland) EAL over the county
    _con = duckdb.connect()
    _cty_fld = _con.execute(f"""
    SELECT substr(lpad(CAST(TRACTFIPS AS VARCHAR), 11, '0'), 1, 5) AS county_fips,
           SUM(COALESCE(CFLD_EALT, 0) + COALESCE(IFLD_EALT, 0))    AS flood_eal
    FROM read_csv_auto('{_NRI_PATH_ILL}', SAMPLE_SIZE=-1)
    GROUP BY 1
""").df()
    _con.close()
    _cty_fld_map = dict(zip(_cty_fld["county_fips"], _cty_fld["flood_eal"]))

    _polys, _vals = [], []
    for _feat in _counties["features"]:
        _v = _cty_fld_map.get(str(_feat["id"]), np.nan)
        if _v is not None and _v <= 0:          # zero EAL -> mask as "no modelled loss"
            _v = np.nan
        for _ring in _geojson_rings(_feat["geometry"]):
            _polys.append(_ring)
            _vals.append(_v)

    _pos = np.array([v for v in _cty_fld_map.values() if v > 0], dtype=float)
    _vmin = float(np.percentile(_pos, 2))       # clip the extreme low tail for legibility
    _vmax = float(np.percentile(_pos, 98))      # ...and the extreme high tail (coastal metros)
    _cmap = plt.get_cmap("Blues").copy()
    _cmap.set_bad("#eaeaea")                     # counties with no modelled flood loss / no data
    _norm = mcolors.LogNorm(vmin=_vmin, vmax=_vmax)

    fig, ax = plt.subplots(figsize=(14, 8))
    _pc = PolyCollection(_polys, array=np.ma.masked_invalid(_vals), cmap=_cmap, norm=_norm,
                         edgecolors="white", linewidths=0.04)
    ax.add_collection(_pc)

    # state outlines for orientation (same source as the poverty-share map)
    try:
        with open(os.path.join(RAW_DIR, "us-states.geojson")) as _fh:
            _states_geo = json.load(_fh)
        for _feat in _states_geo["features"]:
            for _ring in _geojson_rings(_feat["geometry"]):
                ax.plot(_ring[:, 0], _ring[:, 1], color="#4d4d4d", lw=0.4, zorder=3)
    except (FileNotFoundError, KeyError, ValueError):
        pass

    ax.set_xlim(*_CONUS_LON); ax.set_ylim(*_CONUS_LAT)
    ax.set_aspect(1.0 / np.cos(np.deg2rad(np.mean(_CONUS_LAT))))   # ~conic aspect for CONUS
    ax.axis("off")
    ax.set_title("Flood risk by county — NRI expected annual loss (coastal + inland) — CONUS",
                 fontsize=STYLE_TITLE, pad=12)
    _cb = fig.colorbar(_pc, ax=ax, fraction=0.026, pad=0.01, extend="both")
    _cb.set_label("Expected annual flood loss ($, log scale)", fontsize=10)
    # human-readable dollar ticks on the log colorbar
    _cb.ax.yaxis.set_major_formatter(mticker.FuncFormatter(
        lambda v, _: (f"${v/1e9:.0f}B" if v >= 1e9 else f"${v/1e6:.0f}M"
                      if v >= 1e6 else f"${v/1e3:.0f}k" if v >= 1e3 else f"${v:.0f}")))
    fig.text(0.5, 0.045, "Grey = no modelled flood loss.",
             ha="center", va="bottom", fontsize=STYLE_ANNOT, color="#555555")
    _fld_path = fig_path("sq3_nri_flood_eal_county_map.png")
    fig.savefig(_fld_path, dpi=170, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {_fld_path}")
    print(f"  counties with modelled flood loss: {len(_pos):,}; "
      f"EAL range ${_pos.min():,.0f}-${_pos.max():,.0f}, "
      f"colour clip ${_vmin:,.0f}-${_vmax:,.0f}.")


    # %%
    # =============================================================
    # FIGURE: US STATE choropleth of the NRI Flood Risk Indicator
    # =============================================================
    # Companion to the county map above, but STATE-level and using the SQ3 flood
    # indicator: the "NRI Flood Risk Indicator" = coastal + inland expected annual loss
    # (FEMA NRI CFLD_EALT + IFLD_EALT, $), summed from census tracts to states. Tsunami
    # is excluded — it is not part of the NRI Flood Risk Indicator (its modelled losses
    # cover only ten Pacific states, so national zeros elsewhere are a coverage gap).
    # State level is easier to read than the county map for a national overview, and the
    # palette is blue (Blues) to match the recoloured county map. The scale is LOGARITHMIC
    # (state flood EAL spans orders of magnitude); states with no modelled flood loss are grey.
    #
    # The two per-margin maps below reuse the same state geometry and the same
    # blue palette, one panel each for coastal / inland.
    _HAZARDS_SQ3 = [
        ("cfld", "CFLD_EALT", "NRI Coastal Flood Risk"),
        ("ifld", "IFLD_EALT", "NRI Inland Flood Risk"),
    ]

    # state flood EAL by margin = sum of tract EAL over the state (STATEFIPS matches
    # the us-states.geojson feature id, both 2-digit zero-padded).
    _con = duckdb.connect()
    _st_fld = _con.execute(f"""
    SELECT lpad(CAST(STATEFIPS AS VARCHAR), 2, '0')  AS state_fips,
           SUM(COALESCE(CFLD_EALT, 0))               AS cfld,
           SUM(COALESCE(IFLD_EALT, 0))               AS ifld
    FROM read_csv_auto('{_NRI_PATH_ILL}', SAMPLE_SIZE=-1)
    GROUP BY 1
""").df()
    _con.close()
    _st_fld["combined"] = _st_fld["cfld"] + _st_fld["ifld"]
    _st_eal_maps = {
        "combined": dict(zip(_st_fld["state_fips"], _st_fld["combined"])),
        "cfld":     dict(zip(_st_fld["state_fips"], _st_fld["cfld"])),
        "ifld":     dict(zip(_st_fld["state_fips"], _st_fld["ifld"])),
    }

    # state polygons (loaded once; reused by the 3-panel figure below)
    with open(os.path.join(RAW_DIR, "us-states.geojson")) as _fh:
        _states_geo_sq3 = json.load(_fh)

    _DOLLAR_FMT = mticker.FuncFormatter(
        lambda v, _: (f"${v/1e9:.0f}B" if v >= 1e9 else f"${v/1e6:.0f}M"
                      if v >= 1e6 else f"${v/1e3:.0f}k" if v >= 1e3 else f"${v:.0f}"))


    def _state_flood_choropleth(ax, val_by_fips, cmap, norm):
        """Draw a CONUS state choropleth: one polygon per state ring, coloured by
    val_by_fips (state FIPS -> $ EAL); non-positive/missing states masked grey.
    Returns the PolyCollection for a colorbar."""
        _spolys, _svals = [], []
        for _feat in _states_geo_sq3["features"]:
            _v = val_by_fips.get(str(_feat["id"]), np.nan)
            if _v is not None and _v <= 0:      # no modelled loss for this hazard -> grey
                _v = np.nan
            for _ring in _geojson_rings(_feat["geometry"]):
                _spolys.append(_ring)
                _svals.append(_v)
        _pc = PolyCollection(_spolys, array=np.ma.masked_invalid(_svals), cmap=cmap,
                             norm=norm, edgecolors="white", linewidths=0.3)
        ax.add_collection(_pc)
        ax.set_xlim(*_CONUS_LON); ax.set_ylim(*_CONUS_LAT)
        ax.set_aspect(1.0 / np.cos(np.deg2rad(np.mean(_CONUS_LAT))))
        ax.axis("off")
        return _pc


    def _log_clip(val_map, lo=2, hi=98):
        """(vmin, vmax) clipped to the lo-hi percentile of a value map's positives."""
        _p = np.array([v for v in val_map.values() if v is not None and v > 0], dtype=float)
        return float(np.percentile(_p, lo)), float(np.percentile(_p, hi)), _p


    # ---- combined "NRI Flood Risk Indicator" state map -------------------------
    _cmap_st = plt.get_cmap("Blues").copy()
    _cmap_st.set_bad("#eaeaea")
    _cvmin, _cvmax, _cpos = _log_clip(_st_eal_maps["combined"])
    _cnorm = mcolors.LogNorm(vmin=_cvmin, vmax=_cvmax)

    fig, ax = plt.subplots(figsize=(14, 8))
    _pc = _state_flood_choropleth(ax, _st_eal_maps["combined"], _cmap_st, _cnorm)

    # county-source state outlines aren't needed (state polygons already outlined),
    # but a slightly darker edge keeps small NE states legible — handled via linewidths.
    ax.set_title("NRI Flood Risk Indicator by state — expected annual loss "
             "(coastal + inland) — CONUS", fontsize=STYLE_TITLE, pad=12)
    _cb = fig.colorbar(_pc, ax=ax, fraction=0.026, pad=0.01, extend="both")
    _cb.set_label("NRI Flood Risk Indicator — expected annual loss ($, log scale)", fontsize=10)
    _cb.ax.yaxis.set_major_formatter(_DOLLAR_FMT)
    fig.text(0.5, 0.045, "Grey = no modelled flood loss.",
             ha="center", va="bottom", fontsize=STYLE_ANNOT, color="#555555")
    _stfld_path = fig_path("sq3_nri_flood_risk_indicator_state_map.png")
    fig.savefig(_stfld_path, dpi=170, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {_stfld_path}")
    print(f"  states with modelled flood loss: {len(_cpos):,}; "
      f"indicator range ${_cpos.min():,.0f}-${_cpos.max():,.0f}, "
      f"colour clip ${_cvmin:,.0f}-${_cvmax:,.0f}.")


    # %%
    # =============================================================
    # FIGURE: two state maps side by side — coastal / inland EAL
    # =============================================================
    # Decomposition of the NRI Flood Risk Indicator into its two margins, coastal
    # and inland, at state level.
    #
    # ONE SHARED LOGARITHMIC SCALE, since 2026-08-03 (author). Each panel used to
    # carry its own colorbar, on the reasoning that per-panel scaling makes each
    # margin's GEOGRAPHY legible on its own terms. It does — and in doing so it
    # made the two panels look like comparable quantities when they are not
    # remotely comparable in size, which is the one thing this pair exists to show.
    # On a shared scale the coastal panel goes largely pale. That IS THE MESSAGE:
    # inland flood risk dominates the national total almost everywhere, which is
    # the V1b finding, and a reader should be able to see it without doing
    # arithmetic on two colorbars. Stated in the note under the figure so the
    # paleness reads as a result rather than as a rendering problem.
    _cmap_h = plt.get_cmap("Blues").copy()
    _cmap_h.set_bad("#eaeaea")
    # The shared range spans BOTH margins' positive values, so neither is clipped
    # into the other's territory.
    _shared_pos = np.concatenate([
        np.array([v for v in _st_eal_maps[_k].values() if v is not None and v > 0],
                 dtype=float)
        for _k, _c, _l in _HAZARDS_SQ3])
    _vmn_sh = float(np.percentile(_shared_pos, 2))
    _vmx_sh = float(np.percentile(_shared_pos, 98))
    _norm_sh = mcolors.LogNorm(vmin=_vmn_sh, vmax=_vmx_sh)

    fig, axes = plt.subplots(1, 2, figsize=(15, 7.0))
    _pc_last = None
    for _ax, (_key, _col, _label) in zip(axes, _HAZARDS_SQ3):
        _pc_last = _state_flood_choropleth(_ax, _st_eal_maps[_key], _cmap_h, _norm_sh)
        _ax.set_title(f"{_label}\n({_col})", fontsize=STYLE_PANEL, pad=4)
        _hpos = [v for v in _st_eal_maps[_key].values() if v is not None and v > 0]
        print(f"  {_label}: {len(_hpos):,} states with loss, "
          f"range ${min(_hpos):,.0f}-${max(_hpos):,.0f}.")

    # ONE colorbar for the pair — the visible sign that one scale is in force.
    _cb_sh = fig.colorbar(_pc_last, ax=list(axes), fraction=0.032, pad=0.02,
                          orientation="horizontal", extend="both")
    _cb_sh.set_label("Expected annual loss ($, shared log scale)", fontsize=10)
    _cb_sh.ax.xaxis.set_major_formatter(_DOLLAR_FMT)
    _cb_sh.ax.tick_params(labelsize=STYLE_TICK)

    # y is close to the panels: the gap between title and maps was most of the
    # figure's whitespace and none of its information.
    fig.suptitle("NRI Flood Risk Indicator by Risk Type, state-level",
                 fontsize=STYLE_TITLE, y=0.95)
    fig.text(0.5, 0.025,
             "Both panels share ONE logarithmic scale, so the two are directly "
             "comparable: the pale coastal panel is the finding — inland flood "
             "risk dominates the national total.  Grey = no modelled loss for "
             "that margin.",
             ha="center", va="bottom", fontsize=STYLE_ANNOT, color="#555555")
    _st3_path = fig_path("sq3_nri_flood_risk_indicator_by_hazard_state_map.png")
    fig.savefig(_st3_path, dpi=170, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {_st3_path}")


    # %%
    # =============================================================
    # FIGURE: per-state TRACT choropleths of the NRI Flood Risk Indicator
    # =============================================================
    # Zooms the NRI Flood Risk Indicator down to CENSUS-TRACT level for each SQ3
    # comparison state — Florida (most flood-exposed), Arizona, and Illinois. Same
    # indicator as the CONUS state map above (coastal + inland expected annual
    # loss, FLOOD_EALT = CFLD_EALT + IFLD_EALT, $).
    #
    # TRACT LEVEL SINCE 2026-08-03. These were county choropleths of a quantity the
    # data carry per tract: 08_NRI.py writes nri_flood_index_tract.parquet, so
    # summing to counties threw away resolution for nothing. Reading that artefact
    # also retires one of this file's remaining raw-NRI-CSV reads — the indicator
    # is now taken from the stage that defines it rather than recomputed from the
    # raw table, which is what stops this figure and 08_NRI from ever disagreeing
    # about what "the flood risk indicator" means.
    #
    # Blue palette + logarithmic scale match the other SQ3 flood maps; tracts with
    # no modelled flood loss are grey. The colour scale is clipped to the 2nd-98th
    # percentile of that state's own tracts, so shading is comparable within — not
    # across — states.
    #
    # The map window is deliberately zoomed OUT beyond the state's own polygons (padded
    # by _SQ3_ZOOM_PAD of the state extent on each side) so the state is visible in its
    # national context: surrounding land (all other US counties, light grey), water
    # (the axes background wherever no land polygon covers it), and state outlines for
    # orientation. Only the target state's counties carry the coloured NRI indicator;
    # everything else is neutral context.
    #
    # We only have US geometry (counties + state outlines) — no Mexico/Canada polygons —
    # so "no land polygon" cannot by itself tell water apart from foreign land. Hence the
    # per-state background colour (4th field): coastal / lake-adjacent states use the sea
    # tint so surrounding ocean/lake reads as water; Arizona is interior with no coast, so
    # the only uncovered area in its window is Mexican LAND to the south — it uses the land
    # tint to avoid a false "sea" below the US border.
    _SQ3_ZOOM_PAD = 0.55     # window padding as a fraction of the state's extent, each side
    _SQ3_SEA_COLOR  = "#c6d9ec"   # background where the uncovered area is genuinely water
    _SQ3_LAND_COLOR = "#e9e9e9"   # US counties = land; also background for interior states
    _SQ3_TRACT_STATES = [
        ("12", "Florida",  "florida",  _SQ3_SEA_COLOR),   # ocean on three sides
        ("04", "Arizona",  "arizona",  _SQ3_LAND_COLOR),  # no coast; Mexico (land) to the south
        ("17", "Illinois", "illinois", _SQ3_SEA_COLOR),   # Lake Michigan to the north-east
    ]

    # The tract-level indicator, from the stage that defines it.
    _nri_tract = pd.read_parquet(
        os.path.join(_PROC_DIR, "nri_flood_index_tract.parquet"),
        columns=["fips11", "state_fips", "FLOOD_EALT"])
    _nri_tract["fips11"] = _nri_tract["fips11"].astype(str).str.zfill(11)

    # Context geometry, built once: every US county ring (land) + state outlines.
    _sq3_land_polys = []
    for _feat in _counties["features"]:
        for _ring in _geojson_rings(_feat["geometry"]):
            _sq3_land_polys.append(_ring)
    try:
        with open(os.path.join(RAW_DIR, "us-states.geojson")) as _fh:
            _sq3_states_geo = json.load(_fh)
    except (FileNotFoundError, KeyError, ValueError):
        _sq3_states_geo = None

    try:
        _sq3_tract_shp = _ensure_census_shp("cb_2020_us_tract_500k", "us_tracts")

        for _st_fips, _st_name, _st_slug, _st_bg in _SQ3_TRACT_STATES:
            _st_ind_map = dict(zip(
                _nri_tract.loc[_nri_tract["state_fips"] == _st_fips, "fips11"],
                _nri_tract.loc[_nri_tract["state_fips"] == _st_fips, "FLOOD_EALT"]))

            _st_rings, _st_geoids = _tract_rings(_sq3_tract_shp, keep_prefix=_st_fips)
            _st_polys, _st_vals = [], []
            for _ring, _g in zip(_st_rings, _st_geoids):
                _v = _st_ind_map.get(_g, np.nan)
                if _v is not None and np.isfinite(_v) and _v <= 0:   # no modelled loss -> grey
                    _v = np.nan
                _st_polys.append(_ring)
                _st_vals.append(_v)

            _st_pos = np.array([v for v in _st_ind_map.values()
                                if v is not None and np.isfinite(v) and v > 0], dtype=float)
            _st_vmin = float(np.percentile(_st_pos, 2))
            _st_vmax = float(np.percentile(_st_pos, 98))
            _st_cmap = plt.get_cmap("Blues").copy()
            _st_cmap.set_bad("#eaeaea")
            _st_norm = mcolors.LogNorm(vmin=_st_vmin, vmax=_st_vmax)

            fig, ax = plt.subplots(figsize=(9, 10))
            ax.set_facecolor(_st_bg)                     # sea tint (coastal) or land tint (interior)

            # context layer 1: all US counties as flat land, so the state reads in place
            ax.add_collection(PolyCollection(_sq3_land_polys, facecolors=_SQ3_LAND_COLOR,
                                             edgecolors="white", linewidths=0.04, zorder=1))
            # context layer 2: state outlines for orientation
            if _sq3_states_geo is not None:
                for _feat in _sq3_states_geo["features"]:
                    for _ring in _geojson_rings(_feat["geometry"]):
                        ax.plot(_ring[:, 0], _ring[:, 1], color="#8a8f96", lw=0.5, zorder=2)

            # foreground: this state's TRACTS, coloured by the NRI indicator. Hairline
            # edges: a state can carry a few thousand tracts, and the county map's
            # 0.25 border would have covered the fill it was meant to separate.
            _pc = PolyCollection(_st_polys, array=np.ma.masked_invalid(_st_vals),
                                 cmap=_st_cmap, norm=_st_norm,
                                 edgecolors="white", linewidths=0.04, zorder=3)
            ax.add_collection(_pc)

            # window zoomed OUT from this state's polygons so its national context is visible
            _st_xy = np.vstack(_st_polys)
            _st_lon = (_st_xy[:, 0].min(), _st_xy[:, 0].max())
            _st_lat = (_st_xy[:, 1].min(), _st_xy[:, 1].max())
            _st_mx = _SQ3_ZOOM_PAD * (_st_lon[1] - _st_lon[0])
            _st_my = _SQ3_ZOOM_PAD * (_st_lat[1] - _st_lat[0])
            ax.set_xlim(_st_lon[0] - _st_mx, _st_lon[1] + _st_mx)
            ax.set_ylim(_st_lat[0] - _st_my, _st_lat[1] + _st_my)
            ax.set_aspect(1.0 / np.cos(np.deg2rad(np.mean(_st_lat))))
            ax.axis("off")
            ax.set_title("NRI Flood Risk Indicator (expected annual loss) "
                         f"by census tract in {_st_name}", fontsize=STYLE_TITLE, pad=12)
            _cb = fig.colorbar(_pc, ax=ax, fraction=0.038, pad=0.01, extend="both")
            _cb.set_label("Expected annual loss ($, log scale)", fontsize=10)
            _cb.ax.yaxis.set_major_formatter(_DOLLAR_FMT)
            # context wording depends on whether the uncovered background is water or foreign land
            _ctx = ("surrounding light-grey land / blue water and state outlines are context"
                    if _st_bg == _SQ3_SEA_COLOR else
                    "surrounding light-grey land (incl. Mexico, south of the US border) and state outlines are context")
            fig.text(0.5, 0.05,
                     f"Grey = no modelled flood loss.  Only {_st_name} is coloured; {_ctx}.",
                     ha="center", va="bottom", fontsize=STYLE_ANNOT, color="#555555")
            _stfld_path = fig_path(f"sq3_nri_flood_risk_indicator_{_st_slug}_tract_map.png")
            fig.savefig(_stfld_path, dpi=170, bbox_inches="tight")
            plt.close(fig)
            print(f"Saved: {_stfld_path}")
            print(f"  {_st_name} tracts with modelled flood loss: {len(_st_pos):,}; "
              f"indicator range ${_st_pos.min():,.0f}-${_st_pos.max():,.0f}, "
              f"colour clip ${_st_vmin:,.0f}-${_st_vmax:,.0f}.")
    except Exception as _e_sq3t:   # offline / no pyshp / no cache -> skip these three
        print(f"Skipped SQ3 per-state tract flood maps: "
              f"{type(_e_sq3t).__name__}: {_e_sq3t}")


    # %%
    # =============================================================
    # FIGURE: tract income terciles — national + the three case states
    # =============================================================
    # Four maps of the SAME classification: every ACS-valid census tract coloured
    # by which CANONICAL NATIONAL income tercile it falls in — low red, medium
    # amber, high green, the repo-wide TERCILE_COLORS.
    #
    # THE CUTS ARE READ, NOT RECUT. core_stats.national_income_tercile_cuts
    # defines one pair of dollar figures for the whole thesis — policy-weighted
    # national terciles of tract median household income over the full baseline
    # panel — and 10_SQ2_indicators carries them into
    # dyn_income_group_national.csv's income_lo/income_hi, which is where these
    # maps take them from. Cutting each map on its own state's income
    # distribution would produce four different definitions of "low income" and
    # make the state maps incomparable with each other, with the national map, and
    # with every tercile table in SQ2 and SQ4.
    #
    # Income is the BASELINE year's B19013, matching the year the canonical cut is
    # computed on. Classification rule, from the cuts' own contract: inc <= lo is
    # low, lo < inc <= hi is medium, inc > hi is high, missing income no group.
    _TERC_YEAR = min(YEARS)
    _terc_cuts_src = pd.read_csv(os.path.join(_IND_PROC, "dyn_income_group_national.csv"))
    _terc_cuts_src = _terc_cuts_src[_terc_cuts_src["group"].isin(["low", "medium", "high"])]
    # The cut pair is a property of the classification, so it is identical on
    # every indicator row; a file where it is not would mean two different
    # tercile definitions had been written into one table.
    _terc_lo_vals = _terc_cuts_src.loc[_terc_cuts_src["group"] == "medium", "income_lo"].unique()
    _terc_hi_vals = _terc_cuts_src.loc[_terc_cuts_src["group"] == "high",   "income_lo"].unique()
    if len(_terc_lo_vals) != 1 or len(_terc_hi_vals) != 1:
        raise ValueError(
            f"dyn_income_group_national.csv carries more than one tercile cut "
            f"(low edges {_terc_lo_vals}, high edges {_terc_hi_vals}); the "
            f"canonical classification must be a single pair of dollar figures.")
    _TERC_LO, _TERC_HI = float(_terc_lo_vals[0]), float(_terc_hi_vals[0])

    _terc_inc = pd.read_parquet(
        os.path.join(RAW_DIR, f"acs_B19013_{_TERC_YEAR}.parquet"),
        columns=["fips11", "median_hh_income"])
    _terc_inc = _terc_inc.dropna(subset=["fips11", "median_hh_income"])
    _terc_inc = _terc_inc[_terc_inc["median_hh_income"] > 0].copy()
    _terc_inc["fips11"] = _terc_inc["fips11"].astype(str).str.zfill(11)
    _terc_inc["tercile"] = np.where(
        _terc_inc["median_hh_income"] <= _TERC_LO, 0,
        np.where(_terc_inc["median_hh_income"] <= _TERC_HI, 1, 2))
    _terc_map = dict(zip(_terc_inc["fips11"], _terc_inc["tercile"]))
    _TERC_ORDER = ["low", "medium", "high"]
    _terc_cmap = mcolors.ListedColormap([TERCILE_COLORS[g] for g in _TERC_ORDER])
    _terc_cmap.set_bad("#e9e9e9")
    _terc_norm = mcolors.BoundaryNorm([-0.5, 0.5, 1.5, 2.5], _terc_cmap.N)

    # (stem suffix, state FIPS or None for CONUS, display name, figsize)
    _TERC_PANELS = [
        ("national", None, None,       (14, 8)),
        ("fl",       "12", "Florida",  (9, 10)),
        ("az",       "04", "Arizona",  (9, 10)),
        ("il",       "17", "Illinois", (9, 10)),
    ]

    try:
        _terc_shp = _ensure_census_shp("cb_2020_us_tract_500k", "us_tracts")
        # Read the national geometry ONCE: four maps over ~85k tract polygons, and
        # the shapefile pass is the expensive half of each.
        _terc_rings_all, _terc_geoids_all = _tract_rings(
            _terc_shp, drop_prefixes=_NONCONTIG_FIPS)

        for _t_slug, _t_fips, _t_name, _t_figsize in _TERC_PANELS:
            _t_polys, _t_vals = [], []
            for _ring, _g in zip(_terc_rings_all, _terc_geoids_all):
                if _t_fips is not None and not _g.startswith(_t_fips):
                    continue
                _t_polys.append(_ring)
                _t_vals.append(_terc_map.get(_g, np.nan))
            _n_terc_shaded = int(np.isfinite(np.asarray(_t_vals, dtype=float)).sum())

            fig, ax = plt.subplots(figsize=_t_figsize)
            if _t_fips is not None:
                # State maps get the rest of the country as flat context, exactly
                # as the flood tract maps do, so the state reads in place.
                ax.add_collection(PolyCollection(_sq3_land_polys, facecolors="#f2f2f2",
                                                 edgecolors="white", linewidths=0.04,
                                                 zorder=1))
            _pc_t = PolyCollection(_t_polys, array=np.ma.masked_invalid(_t_vals),
                                   cmap=_terc_cmap, norm=_terc_norm,
                                   edgecolors="none", zorder=3)
            ax.add_collection(_pc_t)

            if _sq3_states_geo is not None:
                for _feat in _sq3_states_geo["features"]:
                    for _ring in _geojson_rings(_feat["geometry"]):
                        ax.plot(_ring[:, 0], _ring[:, 1], color="#4d4d4d", lw=0.4, zorder=4)

            if _t_fips is None:
                ax.set_xlim(*_CONUS_LON); ax.set_ylim(*_CONUS_LAT)
                _lat_mid = np.mean(_CONUS_LAT)
            else:
                _t_xy = np.vstack(_t_polys)
                _t_lon = (_t_xy[:, 0].min(), _t_xy[:, 0].max())
                _t_lat = (_t_xy[:, 1].min(), _t_xy[:, 1].max())
                _t_mx = _SQ3_ZOOM_PAD * (_t_lon[1] - _t_lon[0])
                _t_my = _SQ3_ZOOM_PAD * (_t_lat[1] - _t_lat[0])
                ax.set_xlim(_t_lon[0] - _t_mx, _t_lon[1] + _t_mx)
                ax.set_ylim(_t_lat[0] - _t_my, _t_lat[1] + _t_my)
                _lat_mid = np.mean(_t_lat)
            ax.set_aspect(1.0 / np.cos(np.deg2rad(_lat_mid)))
            ax.axis("off")
            ax.set_title("Tract income terciles (canonical national cuts)"
                         + (f", {_t_name}" if _t_name else ""),
                         fontsize=STYLE_TITLE, pad=12)

            # The legend carries the dollar bands, so the map states what "low"
            # means rather than assuming the reader has met the cuts elsewhere.
            ax.legend(handles=[
                mpatches.Patch(color=TERCILE_COLORS["low"],
                               label=f"Low  (≤ ${_TERC_LO:,.0f})"),
                mpatches.Patch(color=TERCILE_COLORS["medium"],
                               label=f"Medium  (${_TERC_LO:,.0f}–${_TERC_HI:,.0f})"),
                mpatches.Patch(color=TERCILE_COLORS["high"],
                               label=f"High  (> ${_TERC_HI:,.0f})"),
                mpatches.Patch(color="#e9e9e9", label="No ACS income"),
            ], loc="lower left", fontsize=STYLE_LEGEND, framealpha=0.92,
                title=f"ACS B19013 median household income, {_TERC_YEAR}")

            _terc_path = fig_path(f"income_tercile_map_{_t_slug}.png")
            fig.savefig(_terc_path, dpi=170, bbox_inches="tight")
            plt.close(fig)
            print(f"Saved: {_terc_path}  ({_n_terc_shaded:,} tract polygons classified)")

        print(f"  canonical income-tercile cuts ({_TERC_YEAR}): "
              f"low <= ${_TERC_LO:,.0f} < medium <= ${_TERC_HI:,.0f} < high")
    except Exception as _e_terc:   # offline / no pyshp / no cache -> skip these four
        print(f"Skipped tract income-tercile maps: "
              f"{type(_e_terc).__name__}: {_e_terc}")


    # %%
    #############################################################
    # SECTION 6 — DYNAMIC CER/CDI/DII INDICATORS
    #############################################################

    # %%
    # =============================================================
    # FIGURE 13 & 14: NFIP premium choropleths (Florida + contiguous US)
    # =============================================================
    # Median NFIP premium (policyCost) per census tract, shaded green (low) -> dark
    # red (high), on a percentile-clipped scale. Tract geometry comes from the Census
    # 2020 cartographic-boundary tract shapefiles (per-state cb_2020_12 for FL, the
    # national cb_2020_us for the country), fetched once into data/raw/geo and read
    # with pyshp. Some NFIP policies are geocoded to RETIRED 2010 tract IDs that have
    # no 2020 polygon; those are rescued onto their 2020 successor tracts via the
    # Census 2020<->2010 crosswalk (same idea as 07_acs_nfip_match.py's vintage rescue). The
    # whole section is wrapped so an offline run without pyshp/geometry just skips it.
    try:
        import shapefile as _pyshp
        from matplotlib.collections import PolyCollection as _PolyCol
        from matplotlib.colors import LinearSegmentedColormap as _LSC, Normalize as _MNorm

        # _ensure_census_shp is the SETUP helper now (2026-08-03). A local copy
        # stood here, and because Python makes a name assigned anywhere in a
        # function local to the whole function, that copy shadowed the shared one
        # for every earlier block in main() — the SQ3 tract maps hit
        # UnboundLocalError until it was removed. One definition, at module level.
        _NONCONTIG = _NONCONTIG_FIPS

        # green -> dark red gradient (low premium -> highest)
        _PREM_CMAP = _LSC.from_list("green_darkred", [
            "#006837", "#31a354", "#78c679", "#c2e699", "#ffffcc",
            "#fed976", "#fd8d3c", "#f03b20", "#bd0026", "#7f0000"])
        _PREM_CMAP.set_bad("#ededed")

        # national median premium per tract (used by both maps)
        _mcon = duckdb.connect()
        _mprem = _mcon.execute(f"""
        SELECT censusTract AS geoid, COUNT(*) AS n, median(policyCost) AS med
        FROM read_parquet('{os.path.join(BASE_DIR, PROCESSED_DATA_DIR, "nfip_sfh_analysis.parquet").replace(chr(92), "/")}')
        GROUP BY censusTract
    """).df()
        _mcon.close()
        _mprem["geoid"] = _mprem["geoid"].astype(str).str.zfill(11)
        _pmap_m = dict(zip(_mprem["geoid"], _mprem["med"]))

        # vintage rescue: 2010-coded premium tract -> 2020 successor (higher-policy parent wins)
        _relm = pd.read_csv(os.path.join(RAW_DIR, "tab20_tract20_tract10_natl.txt"), sep="|",
                            dtype=str, usecols=["GEOID_TRACT_10", "GEOID_TRACT_20"])
        _relm["GEOID_TRACT_10"] = _relm["GEOID_TRACT_10"].str.zfill(11)
        _relm["GEOID_TRACT_20"] = _relm["GEOID_TRACT_20"].str.zfill(11)
        _rescm = (_relm.merge(_mprem.rename(columns={"geoid": "GEOID_TRACT_10"}), on="GEOID_TRACT_10")
                  .sort_values("n", ascending=False).drop_duplicates("GEOID_TRACT_20", keep="first"))
        _succ_m = dict(zip(_rescm["GEOID_TRACT_20"], _rescm["med"]))
        _nmap_m = dict(zip(_mprem["geoid"], _mprem["n"]))          # policy counts, for the >= floor
        _succ_n_m = dict(zip(_rescm["GEOID_TRACT_20"], _rescm["n"]))

        def _albers_m(lon, lat):
            lon = np.asarray(lon, float); lat = np.asarray(lat, float)
            _p1, _p2, _p0, _l0 = np.radians([29.5, 45.5, 23.0, -96.0])
            _phi = np.radians(lat); _lam = np.radians(lon)
            _n = (np.sin(_p1) + np.sin(_p2)) / 2.0
            _C = np.cos(_p1) ** 2 + 2 * _n * np.sin(_p1)
            _rho0 = np.sqrt(_C - 2 * _n * np.sin(_p0)) / _n
            _rho = np.sqrt(np.clip(_C - 2 * _n * np.sin(_phi), 0, None)) / _n
            _th = _n * (_lam - _l0)
            return _rho * np.sin(_th), _rho0 - _rho * np.cos(_th)

        def _render_premium_map(shp_name, shp_subdir, scope_label, out_path, figsize,
                                projection="albers", only_prefix=None, exclude_prefixes=None,
                                edgecolor="none", linewidth=0.0, dpi=150, min_policies=1,
                                overlay_states=None, overlay_label="", title=None):
            sf = _pyshp.Reader(_ensure_census_shp(shp_name, shp_subdir))
            if projection == "latcorr":                       # upright single-state map
                _bb = sf.bbox                                 # [minlon, minlat, maxlon, maxlat]
                _lat0 = (_bb[1] + _bb[3]) / 2.0
                # size the canvas to the state's projected aspect so the vertical colorbar
                # doesn't tower over a wide/short state (+ margins for colorbar & title/footnote)
                _pw = (_bb[2] - _bb[0]) * np.cos(np.radians(_lat0)); _ph = _bb[3] - _bb[1]
                _ar = _pw / _ph
                _mw, _mh = (8.0, 8.0 / _ar) if _ar >= 1 else (8.0 * _ar, 8.0)
                figsize = (_mw + 3.0, _mh + 2.2)
                def project(lon, lat):
                    return np.asarray(lon, float) * np.cos(np.radians(_lat0)), np.asarray(lat, float)
            else:                                             # multi-latitude -> Albers conic
                project = _albers_m
            _gi = [f[0] for f in sf.fields[1:]].index("GEOID")
            polys, vals, nd, nr = [], [], 0, 0
            for shp, rec in zip(sf.iterShapes(), sf.iterRecords()):
                if shp is None or rec is None:
                    continue
                g = str(rec[_gi]).zfill(11)
                if exclude_prefixes and g[:2] in exclude_prefixes:
                    continue
                if only_prefix and g[:2] != only_prefix:
                    continue
                if g in _pmap_m and _nmap_m.get(g, 0) >= min_policies:
                    v = _pmap_m[g]; nd += 1
                elif g in _succ_m and _succ_n_m.get(g, 0) >= min_policies:
                    v = _succ_m[g]; nr += 1
                else:
                    v = np.nan
                pts = shp.points; parts = list(shp.parts) + [len(pts)]
                for i in range(len(parts) - 1):
                    ring = pts[parts[i]:parts[i + 1]]
                    if len(ring) >= 3:
                        xx, yy = project([p[0] for p in ring], [p[1] for p in ring])
                        polys.append(np.column_stack([xx, yy])); vals.append(v)
            vals = np.array(vals, float)
            fin = vals[np.isfinite(vals)]
            vmin, vmax = float(np.nanpercentile(fin, 2)), float(np.nanpercentile(fin, 98))
            norm = _MNorm(vmin=vmin, vmax=vmax, clip=True)

            fig, ax = plt.subplots(figsize=figsize)
            pc = _PolyCol(polys, array=vals, cmap=_PREM_CMAP, norm=norm,
                          edgecolor=edgecolor, linewidth=linewidth)
            ax.add_collection(pc); ax.autoscale_view(); ax.set_aspect("equal"); ax.axis("off")

            # optional: outline selected states in blue (Census state boundaries, by FIPS)
            if overlay_states:
                _stsf = _pyshp.Reader(_ensure_census_shp("cb_2020_us_state_500k", "us_states"))
                _sgi = [f[0] for f in _stsf.fields[1:]].index("GEOID")
                for _sshp, _srec in zip(_stsf.iterShapes(), _stsf.iterRecords()):
                    if _sshp is None or _srec is None:
                        continue
                    if str(_srec[_sgi]).zfill(2) not in overlay_states:
                        continue
                    _spts = _sshp.points; _sparts = list(_sshp.parts) + [len(_spts)]
                    for _j in range(len(_sparts) - 1):
                        _sring = _spts[_sparts[_j]:_sparts[_j + 1]]
                        if len(_sring) >= 2:
                            _sx, _sy = project([p[0] for p in _sring], [p[1] for p in _sring])
                            ax.plot(_sx, _sy, color="#1565c0", lw=1.8, zorder=6)

            cb = fig.colorbar(pc, ax=ax, orientation="vertical", fraction=0.024, pad=0.01,
                              shrink=0.6, extend="both")
            # THE PARENTHETICAL SAYS "per year", NOT "in 2024". policyCost is an
            # annual premium, so the unit is right — but the median behind every
            # polygon is taken over the WHOLE analysis file (7.7 M records,
            # 2022-01-01 to 2024-12-31, no in-force filter and no year filter; see
            # the _mprem query above). Labelling it "2024" would name a year the
            # numbers are not from. Reported to the author: making the requested
            # "in 2024" label true means filtering _mprem to the 2024 in-force
            # snapshot through _in_force_sql, which changes what the maps show and
            # is a content decision, not a caption one.
            cb.set_label("Median NFIP premium per tract (USD, per year)", fontsize=10)
            cb.ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"\\${v:,.0f}"))
            _thr = f" (≥{min_policies} policies)" if min_policies > 1 else ""
            # A caller that names its own title gets it verbatim; the two all-tracts
            # appendix twins keep the composed one, whose sample detail is the
            # reason they exist as a sensitivity pair.
            ax.set_title(
                title if title else (
                    f"{scope_label} — geographic distribution of NFIP flood-insurance premiums\n"
                    f"median policyCost per census tract{_thr}  ·  {nd + nr:,} tracts "
                    f"({nd:,} direct + {nr:,} vintage-rescued)  ·  "
                    f"colour clipped to \\${vmin:,.0f}–\\${vmax:,.0f} (P2–P98)"),
                fontsize=STYLE_TITLE, pad=10)
            _capt = "Grey = no NFIP single-family policies.  Green = low premium, dark red = highest."
            if overlay_label:
                _capt += f"   Blue outlines: {overlay_label}."
            fig.text(0.5, 0.035, _capt, ha="center", va="bottom", fontsize=8, color="#555")
            fig.tight_layout(rect=[0, 0.055, 1, 1])
            # out_path already carries its group folder: the caller resolved the
            # figure name through fig_path(), so this helper never chooses a location.
            fig.savefig(out_path, dpi=dpi, bbox_inches="tight")
            plt.close(fig)
            print(f"Saved: {out_path}  ({nd:,} direct + {nr:,} vintage-rescued tracts)")

        # Contiguous US, all tracts (Albers, no borders: too dense). Appendix sensitivity.
        _render_premium_map("cb_2020_us_tract_500k", "us_tracts", "United States",
                            fig_path("nfip_premium_map_us.png"), (14, 8.6),
                            projection="albers", exclude_prefixes=_NONCONTIG, dpi=150)

        # Contiguous US, tracts with >= 10 policies (drops thin-tract noise:
        # low-take-up tracts whose median is a single expensive policy)
        _render_premium_map("cb_2020_us_tract_500k", "us_tracts", "United States",
                            fig_path("nfip_premium_map_us_min10.png"), (14, 8.6),
                            projection="albers", exclude_prefixes=_NONCONTIG, dpi=150, min_policies=10,
                            title="Geographic Distribution of NFIP Flood-Insurance Premiums "
                                  "in the United States")

        # Florida: an all-tracts map, then a >= 10 policies map. Both use Florida's own
        # Census cartographic-boundary tract file and an upright latitude-corrected
        # projection (state latitude taken from the shapefile bbox).
        #
        # ONLY FLORIDA, since 2026-08-03. A six-entry loop over FL, NJ, CO, CA, TN and
        # MN drew twelve maps here. NJ, CO, CA, TN and MN are not case states — the
        # thesis compares FL, AZ and IL — and no chapter cited them; they were an early
        # exploratory sweep, and ten unreferenced national-scale choropleths cost the
        # bulk of this script's runtime. With one state left the loop carried nothing,
        # so its two calls are written out: the filenames are now literals a reader can
        # grep and tests/test_figure_registry.py can account for exactly. The rendering
        # itself is untouched — both calls still go through the shared
        # _render_premium_map with the arguments the loop passed.
        _FL_FIPS, _FL_NAME, _FL_SHP = "12", "Florida", "cb_2020_12_tract_500k"
        _render_premium_map(_FL_SHP, "fl_tracts", _FL_NAME,
                            fig_path("nfip_premium_map_fl.png"), (9, 10),
                            projection="latcorr", only_prefix=_FL_FIPS,
                            edgecolor="white", linewidth=0.06, dpi=170)
        _render_premium_map(_FL_SHP, "fl_tracts", _FL_NAME,
                            fig_path("nfip_premium_map_fl_min10.png"), (9, 10),
                            projection="latcorr", only_prefix=_FL_FIPS,
                            edgecolor="white", linewidth=0.06, dpi=170, min_policies=10,
                            title="Geographic Distribution of NFIP Flood-Insurance Premiums "
                                  "in Florida")

        # National >= 10 policies map with the three CASE STATES outlined in blue.
        #
        # The overlay named FL/NJ/CO/CA/TN/MN until 2026-08-03 — the six states an
        # early exploratory sweep had mapped — while the filename said
        # "case_states". Step 1 renamed the file and deliberately left the content,
        # so for one step the name ran ahead of the picture. It no longer does: the
        # outline is Arizona, Florida and Illinois, which are the states the thesis
        # compares and the states this figure is cited for.
        _CASE_STATE_FIPS = {"04": "Arizona", "12": "Florida", "17": "Illinois"}
        _render_premium_map("cb_2020_us_tract_500k", "us_tracts", "United States",
                            fig_path("nfip_premium_map_us_min10_case_states.png"), (14, 8.6),
                            projection="albers", exclude_prefixes=_NONCONTIG, dpi=150, min_policies=10,
                            overlay_states=set(_CASE_STATE_FIPS),
                            overlay_label="Arizona, Florida, Illinois",
                            title="Geographic Distribution of NFIP Flood-Insurance Premiums "
                                  "in Florida, Arizona and Illinois")

    except Exception as _e_map:  # offline / no pyshp / no geometry -> skip the maps
        print(f"Skipped NFIP premium maps: {type(_e_map).__name__}: {_e_map}")


    # %%
    #############################################################
    # FIGURES SQ4 EQUITY — income-tercile coverage pies / poverty county map / poverty-vs-flood-risk
    #############################################################

    # %%
    # =============================================================
    # FIGURE: dynamic indicators across income groups (low/medium/high)
    # =============================================================
    # Small-multiples of the six coverage-erosion indicators (CER, CDI, DII_building,
    # DII_contents, DII_combined, CTU) across the low/medium/high income-tercile groups
    # from 08_CER_CDI_DII_Indicators.py Step I3 (dyn_income_group_{scope}.csv). Each panel
    # shows the group's POLICY-WEIGHTED ratio-of-sums aggregate with its county-cluster
    # bootstrap 95% CI; a low-vs-high Mann-Whitney significance flag (Holm-corrected across
    # the six indicators) is annotated. All indicators are signed "positive = adverse /
    # erosion", so a downward low->high slope = erosion concentrated in low-income tracts.
    # Skips cleanly if 08 has not been run with the income split.

    _IG_SCOPE     = "national"          # headline scope tag (matches 08's SCOPE=NATIONAL)
    _PROC_DIR_IG  = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)
    _ig_path      = os.path.join(_PROC_DIR_IG, f"dyn_income_group_{_IG_SCOPE}.csv")

    _IG_ORDER   = ["CER", "CDI", "DII_building", "DII_contents", "DII_combined", "CTU"]
    # Panel titles are the indicator NAMES, nothing else. The one-line glosses
    # ("policy erosion", "building deductible up") repeated in six panels what the
    # subtitle says once for all of them, and the arrows encoded a direction the
    # shared sign convention already fixes.
    _IG_TITLES  = {
        "CER":          "CER",
        "CDI":          "CDI",
        "DII_building": "DII building",
        "DII_contents": "DII contents",
        "DII_combined": "DII combined (contents+building)",
        "CTU":          "CTU",
    }
    _IG_GROUPS  = ["low", "medium", "high"]
    _IG_GLABELS = {"low": "Low", "medium": "Mid", "high": "High"}
    # THE shared tercile palette (2026-08-03), replacing a red/orange/blue ramp
    # that was this figure's alone. The standing TODO asked for blue -> green so
    # income-tercile figures read as one family across SQ2, SQ3 and SQ4; pointing
    # at TERCILE_COLORS does that and cannot drift from the rest of the suite.
    _IG_GCOLORS = dict(TERCILE_COLORS)

    if not os.path.exists(_ig_path):
        print(f"  Skipped income-group figure: run 08_CER_CDI_DII_Indicators.py first "
          f"(need {os.path.basename(_ig_path)}).")
    else:
        _ig_df = pd.read_csv(_ig_path)
        _ig_grp = _ig_df[_ig_df["group"].isin(_IG_GROUPS)].copy()
        _ig_mwu = _ig_df[_ig_df["group"] == "low_vs_high_MWU"].set_index("indicator")

        # Income band edges (same for every indicator) for the subtitle.
        _ig_lo_cut = float(_ig_grp.loc[_ig_grp["group"] == "medium", "income_lo"].iloc[0])
        _ig_hi_cut = float(_ig_grp.loc[_ig_grp["group"] == "high",   "income_lo"].iloc[0])

        fig_ig, axes_ig = plt.subplots(2, 3, figsize=(13.5, 7.6))
        axes_ig = axes_ig.flatten()

        for _axi, _ind in zip(axes_ig, _IG_ORDER):
            _sub = _ig_grp[_ig_grp["indicator"] == _ind].set_index("group")
            _xs  = list(range(len(_IG_GROUPS)))
            for _xi, _g in zip(_xs, _IG_GROUPS):
                if _g not in _sub.index:
                    continue
                _pt = float(_sub.loc[_g, "pooled_aggregate"])
                _lo = float(_sub.loc[_g, "agg_ci_lo"])
                _hi = float(_sub.loc[_g, "agg_ci_hi"])
                _axi.errorbar(
                    _xi, _pt, yerr=[[_pt - _lo], [_hi - _pt]],
                    fmt="o", ms=8, color=_IG_GCOLORS[_g], ecolor=_IG_GCOLORS[_g],
                    elinewidth=2.0, capsize=4, zorder=4,
                )
                _axi.text(_xi, _hi, f"{_pt:+.3f}", ha="center", va="bottom",
                          fontsize=7.5, color=_IG_GCOLORS[_g])

            _axi.axhline(0.0, color="0.6", lw=0.9, ls="--", zorder=1)
            _axi.set_xticks(_xs)
            _axi.set_xticklabels([_IG_GLABELS[_g] for _g in _IG_GROUPS], fontsize=9)
            for _tick_ig, _g in zip(_axi.get_xticklabels(), _IG_GROUPS):
                _tick_ig.set_color(TERCILE_COLORS[_g])
                _tick_ig.set_fontweight("bold")
            _axi.set_xlim(-0.45, len(_IG_GROUPS) - 0.55)
            _axi.set_title(_IG_TITLES[_ind], fontsize=STYLE_PANEL, pad=4)
            _axi.grid(axis="y", lw=0.4, alpha=0.30, color="gray")
            _axi.spines[["top", "right"]].set_visible(False)
            _axi.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:+.3f}"))

            # low-vs-high Mann-Whitney (Holm-adjusted) significance flag, top-left of panel.
            if _ind in _ig_mwu.index:
                _pv = float(_ig_mwu.loc[_ind, "mwu_p_holm"])
                _star = ("***" if _pv < 0.001 else "**" if _pv < 0.01
                         else "*" if _pv < 0.05 else "n.s.")
                _plab = "p<0.001" if _pv < 0.001 else f"p={_pv:.3f}"
                _axi.text(0.97, 0.05, f"low vs high: {_star}\n{_plab}",
                          transform=_axi.transAxes, ha="right", va="bottom", fontsize=7.5,
                          color="#222222",
                          bbox=dict(boxstyle="round,pad=0.28", fc="white",
                                    ec="0.75", alpha=0.9))

        # ONE y-scale across all six panels (2026-08-03). Every panel used to
        # autoscale to its own indicator, so a CTU move of 0.01 and a DII move of
        # 0.06 drew whiskers of the same height — six panels that looked like six
        # comparable effects and were not. All six indicators are dimensionless
        # signed relative changes on a common convention, so one axis is not only
        # possible but the only honest choice for a small-multiples grid.
        _ig_lo_all = float(_ig_grp["agg_ci_lo"].min())
        _ig_hi_all = float(_ig_grp["agg_ci_hi"].max())
        _ig_pad = 0.12 * (_ig_hi_all - _ig_lo_all)
        for _axi in axes_ig:
            _axi.set_ylim(_ig_lo_all - _ig_pad, _ig_hi_all + _ig_pad)

        fig_ig.suptitle(
            "Dynamic coverage erosion indicators across tract income terciles",
            fontsize=STYLE_TITLE, y=1.03,
        )
        # SUBTITLE, not title: the reading key belongs under the name of the
        # figure, not inside it. The tercile dollar cuts stay too — they are read
        # from the artefact and are what "low income" means here.
        fig_ig.text(
            0.5, 0.985,
            f"Whiskers = 95% bootstrap CI · positive = erosion   ·   terciles: "
            f"low ≤ ${_ig_lo_cut:,.0f} < mid ≤ ${_ig_hi_cut:,.0f} < high",
            ha="center", va="top", fontsize=STYLE_SUBTITLE, color="#4a545d",
        )
        fig_ig.tight_layout()
        _ig_out = fig_path("dyn_indicators_by_income_group.png")
        fig_ig.savefig(_ig_out, dpi=150, bbox_inches="tight")
        plt.close(fig_ig)
        print(f"Saved: {_ig_out}")
        for _ind in _IG_ORDER:
            _sub = _ig_grp[_ig_grp["indicator"] == _ind].set_index("group")
            _vals = "  ".join(
                f"{_g}={float(_sub.loc[_g, 'pooled_aggregate']):+.4f}"
                for _g in _IG_GROUPS if _g in _sub.index)
            _pv = float(_ig_mwu.loc[_ind, "mwu_p_holm"]) if _ind in _ig_mwu.index else float("nan")
            print(f"  {_ind:<13} {_vals}   low-vs-high Holm p={_pv:.3f}")


    # %%
    #############################################################
    # SECTION 7 — INCOME-TERCILE LEVELS & EQUITY
    #############################################################

    # %%
    # =============================================================
    # FIGURE 12: Household Burden Share (HBS) equity decomposition
    # =============================================================
    # Single stacked horizontal bar: the national HBS (= mean across tracts of the
    # household share, ACS B19001, with income below Y* = premium/tau*, i.e. FIAR >
    # tau*) split into the low / middle / high income-tercile contributions. The
    # components are the UNWEIGHTED tract mean of HBS_low/mid/high, which sum to the
    # total HBS.
    #
    # Source: threshold_h3_hbs.csv (10_SQ2_threshold.py, HBS(tau*) section). It used to read
    # threshold_hbs.csv, which the H3 rewrite stopped producing — so this figure had
    # been skipping silently rather than being drawn from a stale file. Same columns,
    # now written at CER's own tau_hat on CER's own estimation sample. The sq2t
    # burden-share figure reads the same table; this one is the single-bar national
    # summary of it.
    _h12_path = os.path.join(BASE_DIR, "output", "tables", "sq2",
                             "threshold_h3_hbs.csv")   # D-RULE move, 2026-08-02
    if not os.path.exists(_h12_path):
        print("  Skipped fig12 HBS decomposition: threshold_h3_hbs.csv not present "
          "(run `python src/10_SQ2_threshold.py --mode final` first).")
    else:
        _h12 = pd.read_csv(_h12_path)
        if "fiar_definition" in _h12:
            _h12 = _h12[_h12.fiar_definition == "CBO"]
        _lo12 = float(_h12["HBS_low"].mean())
        _mi12 = float(_h12["HBS_mid"].mean())
        _hi12 = float(_h12["HBS_high"].mean())
        _tot12 = _lo12 + _mi12 + _hi12

        # TERCILE_COLORS (2026-08-03), replacing three blues. The segments ARE the
        # income terciles, so they take the palette every other tercile figure
        # uses; the text colour per segment is chosen for contrast against it.
        _SEG12 = [
            ("Low income",    _lo12, TERCILE_COLORS["low"],    "white"),
            ("Middle income", _mi12, TERCILE_COLORS["medium"], "#3a2a10"),
            ("High income",   _hi12, TERCILE_COLORS["high"],   "white"),
        ]

        fig12, ax12 = plt.subplots(figsize=(10.5, 3.0))
        _BH12 = 0.6
        _left12 = 0.0
        for _name, _val, _col12, _txtcol in _SEG12:
            ax12.barh(0, _val, left=_left12, height=_BH12, color=_col12, edgecolor="white",
                      linewidth=1.5, zorder=3)
            _share12 = _val / _tot12 * 100
            _cx12 = _left12 + _val / 2
            if _val > 0.05:
                ax12.text(_cx12, 0, f"{_name}\n{_val:.3f}  ({_share12:.0f}%)", ha="center", va="center",
                          fontsize=11, color=_txtcol, fontweight="bold", zorder=5, linespacing=1.4)
            else:
                ax12.annotate(f"{_name}\n{_val:.3f}  ({_share12:.0f}%)", xy=(_cx12, _BH12 / 2),
                              xytext=(_cx12, 0.62), ha="center", va="bottom", fontsize=9,
                              color="#1a3a5c", fontweight="bold", linespacing=1.3,
                              arrowprops=dict(arrowstyle="-", color="#7a8894", lw=0.9))
            _left12 += _val

        ax12.annotate(f"Total HBS = {_tot12:.4f}", xy=(_tot12, 0), xytext=(_tot12 + 0.012, 0),
                      ha="left", va="center", fontsize=10.5, fontweight="bold", color="#111111")
        ax12.plot([_tot12, _tot12], [-_BH12 / 2 - 0.05, _BH12 / 2 + 0.05], color="#111111", lw=1.0, zorder=4)

        ax12.set_xlim(0, _tot12 * 1.18)
        ax12.set_ylim(-0.7, 0.9)
        ax12.set_yticks([])
        ax12.set_xlabel("Household Burden Share (HBS)", fontsize=STYLE_AXIS_LABEL)
        ax12.xaxis.set_major_locator(mticker.MultipleLocator(0.1))
        ax12.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.1f}"))
        ax12.spines[["top", "right", "left"]].set_visible(False)
        ax12.tick_params(axis="x", labelsize=STYLE_TICK)
        ax12.set_title("Household Burden Share decomposition by Income Tercile",
                       fontsize=STYLE_TITLE, pad=12)

        # THE DEFINITION LINE, checked against the code rather than paraphrased.
        # compute_hbs() in 10_SQ2_threshold sets Y* = premium_col / tau_hat and
        # counts the tract's B19001 households whose bracket midpoint falls below
        # Y*; FIAR_DEFINITION_COLS maps the CBO definition — the one filtered for
        # above — to median_premium. So the premium in this sentence is the
        # tract's MEDIAN premium, not its mean, and Y* is the income at which that
        # premium REACHES tau-hat of income (households below it exceed it). The
        # brief's draft wording said "mean premium"; the code's definition wins.
        fig12.text(
            0.5, -0.06,
            "HBS = share of the tract's households whose income falls below the "
            "level at which the tract's median premium reaches τ̂ of income "
            "(averaged across tracts).",
            ha="center", va="top", fontsize=STYLE_ANNOT, color="#555555")

        fig12.tight_layout()
        # The four SQ4 core figures this block used to list as TODO are built as of
        # 2026-08-03 and live in their own section further down (SQ4 CORE), beside
        # the W4/W5 result tables they read. Only the W6 diagnostics figures remain
        # deferred — their per-observation parquets materialise at the author's
        # final full runs — and that TODO sits at the equity-diagnostics block.
        _p12 = fig_path("hbs_equity_decomposition.png")
        fig12.savefig(_p12, dpi=150, bbox_inches="tight")
        plt.close(fig12)
        print(f"Saved: {_p12}")



    # ==========================================================================
    # GROUP 5/5 — SQ4: equity
    # ==========================================================================
    # Poverty, income-tercile and HBS figures, the four SQ4 CORE figures off the
    # W4/W5 result tables, plus the regression-diagnostic battery that routes to
    # appendix/regression_diagnostics.

    # %%
    #############################################################
    # SQ4 CORE — the four hypothesis figures (W4/W5 result tables)
    #############################################################
    # These read output/tables/sq4/primary/ and NOTHING ELSE. Every estimate, CI
    # bound and p-value drawn below already exists in an artefact: nothing here
    # resamples, refits or recomputes an inferential quantity, which is the rule
    # the 2026-08-03 legitimacy audit (finding A7) put in place after a figure was
    # found bootstrapping its own confidence intervals. Where a number IS derived
    # here it is pure arithmetic on published columns — a difference of two
    # published rates, a displayed sum — and it carries an annotation assert.
    _SQ4_TAB = os.path.join(BASE_DIR, "output", "tables", "sq4", "primary")
    _SQ4_YEAR = 2024


    def _sq4_read(filename: str, figure: str):
        """Read an SQ4 primary result table, or return None after saying which
    figure was skipped and what to run. A missing analysis output must never look
    like an empty result."""
        path = os.path.join(_SQ4_TAB, filename)
        if not os.path.exists(path):
            print(f"  Skipped {figure}: missing {filename} — run "
                  f"`python src/12_SQ4_equity.py` first.")
            return None
        return pd.read_csv(path)


    # THE APPENDIX TREE (added 2026-08-13). The premium / income / FIAR
    # decomposition — the preregistered H6, briefly H6c — stopped being a primary
    # SQ4 hypothesis on 2026-08-13 and moved to
    # src/12c_SQ4_appendix_fiar_decomposition.py, which writes only under
    # output/tables/sq4/appendix/. The four sq4_h6_* figures below now read
    # THERE.
    #
    # A SEPARATE READER, not a path parameter on _sq4_read, for one reason: the
    # two readers name DIFFERENT SCRIPTS in their skip message, and a figure that
    # tells the reader to run 12_SQ4_equity.py for a file 12 no longer produces
    # is worse than one that says nothing. 12 also DELETES the two stale
    # 03_h6_* files from sq4/primary/ on every final write, so the old path can
    # neither be read here nor mistaken for a current result there.
    #
    # DEFERRED TO THE FIGURE TASK (not done here, by decision — this is a
    # hypothesis-architecture move, not a figure redesign):
    #   * the four figure KEYS still read sq4_h6_*, which now names an appendix
    #     analysis rather than hypothesis H6. Renaming keys moves output files
    #     and touches FIGURE_GROUPS, the registry tests and the thesis's figure
    #     references;
    #   * the on-image captions still say "H6" and "base H6 model" and still
    #     describe specs 1->2->3 as a mechanism ladder. That framing was retired
    #     with the move;
    #   * whether all four survive as APPENDIX figures, and which belong in the
    #     appendix rather than the main text, is an author decision.
    # None of that changes a number, and none of it is done here.
    _SQ4_APPENDIX_TAB = os.path.join(BASE_DIR, "output", "tables", "sq4",
                                     "appendix")


    def _sq4_appendix_read(filename: str, figure: str):
        """Read an SQ4 APPENDIX result table, or return None after saying which
    figure was skipped and what to run. Never falls back to sq4/primary/: the
    former primary copies are stale by construction, and silently plotting them
    is exactly the failure this reader exists to prevent."""
        path = os.path.join(_SQ4_APPENDIX_TAB, filename)
        if not os.path.exists(path):
            print(f"  Skipped {figure}: missing {filename} — run "
                  f"`python src/12c_SQ4_appendix_fiar_decomposition.py` first "
                  f"(APPENDIX stage; the former sq4/primary/03_h6_* copies are "
                  f"stale and are deliberately not read).")
            return None
        return pd.read_csv(path)


    # %%
    # =============================================================
    # SQ4 F1: H7a — is the finding an artefact of one specification?
    # =============================================================
    # H7a is SQ4's ONE confirmatory hypothesis: tract-median classification
    # understates burden exposure, so delta = HBS − median-implied share > 0. The
    # primary estimate clears the bar narrowly (p = 0.045 under the project's
    # plus-one convention), and a narrow pass is exactly the case where a reader
    # is owed the sensitivity picture rather than the single number.
    #
    # DESIGN BRANCH TAKEN: FOREST, not fan. 03_h7a_confirmatory carries four rows —
    # the primary and the Step-E mean-based variant — but delta_ci_lo/hi and p
    # exist on the PRIMARY ROW ONLY; the sensitivity row is a point estimate by
    # construction (12_SQ4_equity calls it with boot=False). The forest draws
    # each row where it is, whiskers only where an interval exists, and says so.
    # Since the 2026-08-09 reference change every row shares ONE fixed reference
    # (the national 2024 policy-weighted median FIAR), so the rows differ only in
    # premium basis and weights; the old tau*-CI endpoint rows no longer exist.
    _h7a = _sq4_read(f"03_h7a_confirmatory_{_SQ4_YEAR}.csv", "SQ4 F1 (H7a sensitivity)")
    if _h7a is None or _h7a.empty:
        print("  Skipped SQ4 F1 (H7a sensitivity): no confirmatory rows.")
    else:
        _h7a_prim = _h7a[_h7a["row"] == "primary"].iloc[0]
        # Display order: primary at the top, then the specification variant.
        _h7a_rows = [_h7a[_h7a["row"] == "primary"].iloc[0]]
        _h7a_rows += [_h7a[_h7a["row"] == _r].iloc[0]
                      for _r in ("Step-E mean-based",)
                      if (_h7a["row"] == _r).any()]

        _f_h7a, _ax_h7a = plt.subplots(figsize=(10.4, 4.6))
        _y_h7a = np.arange(len(_h7a_rows))[::-1]
        _lab_h7a: list[str] = []
        for _yy, _r in zip(_y_h7a, _h7a_rows):
            _d = float(_r["delta"])
            _is_primary = str(_r["row"]) == "primary"
            _lo, _hi = float(_r["delta_ci_lo"]), float(_r["delta_ci_hi"])
            _has_ci = np.isfinite(_lo) and np.isfinite(_hi)
            _col = "#1f4e79" if _d > 0 else "#c0392b"
            if _has_ci:
                _ax_h7a.errorbar(_d, _yy, xerr=[[_d - _lo], [_hi - _d]], fmt="D",
                                 color=_col, ms=10, capsize=4.5, lw=2.2,
                                 markeredgecolor="black", markeredgewidth=1.1, zorder=4)
            else:
                # A point estimate is drawn as a point. An open marker says "no
                # interval published here" without a caption having to.
                _ax_h7a.plot([_d], [_yy], marker="o", ms=8, mfc="none", mec=_col,
                             mew=2.0, zorder=3)
            _ax_h7a.annotate(f"{_d * 100:+.1f} pp", (_d, _yy), textcoords="offset points",
                             xytext=(0, 12), ha="center", fontsize=STYLE_ANNOT,
                             color=_col, fontweight="bold" if _is_primary else "normal")
            # Row label: what the variant IS, in the artefact's own words.
            _star = "  ★" if _is_primary else ""
            _lab_h7a.append(
                f"{_r['row']}{_star}\nb = {float(_r['reference_fiar_pct']):.2f}%"
                f"  ·  {_r['premium_basis']}, {_r['weights']}")

        _ax_h7a.axvline(0.0, color="black", lw=1.1, ls="--", zorder=2)
        _x0_h7a, _x1_h7a = _ax_h7a.get_xlim()
        if _x1_h7a > 0:
            # H7a's directional half-plane, shaded as sq2t_fig3 shades H3's.
            _ax_h7a.axvspan(0, _x1_h7a, color="#1f4e79", alpha=0.045, zorder=0)
        _ax_h7a.set_yticks(_y_h7a)
        _ax_h7a.set_yticklabels(_lab_h7a, fontsize=8.0)
        _ax_h7a.set_ylim(-0.7, len(_h7a_rows) - 0.3)
        _ax_h7a.set_xlabel("δ = HBS − median-implied burdened share   "
                           "(> 0 ⇒ the median call understates burden, as H7a predicts)")
        _ax_h7a.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v * 100:+.0f} pp"))
        _ax_h7a.grid(True, axis="x", alpha=0.24, zorder=0)

        # The primary's p, its convention, and its verdict — read, never typed.
        _p_h7a = float(_h7a_prim["p_one_sided"])
        _nb_h7a = float(_h7a_prim["n_boot_valid"])
        _k_h7a = _p_h7a * (_nb_h7a + 1.0) - 1.0     # invert (1+k)/(1+B)
        _ax_h7a.annotate(
            f"one-sided p = {_p_h7a:.4f}\nverdict: {_h7a_prim['verdict']}",
            xy=(float(_h7a_prim["delta"]), float(_y_h7a[0])), xytext=(14, -26),
            textcoords="offset points", va="center", fontsize=8.6,
            bbox=dict(boxstyle="round", fc="white", ec="0.72", alpha=0.93), zorder=6)

        # ANNOTATION ASSERT. The p printed above is the figure's headline number
        # and the reason this figure exists. Checking it against the Holm-adjusted
        # column catches the case where the two ever diverge — H7a is a
        # single-hypothesis family (holm_family_size = 1), so they must agree.
        _assert_drawn("sq4_h7a_sensitivity", "one-sided p", _p_h7a,
                      float(_h7a_prim["p_holm"]), tol=5e-7)
        # ... and that the drawn delta is the CI's own centre-consistent point.
        _assert_drawn("sq4_h7a_sensitivity", "primary delta within its own CI",
                      1.0,
                      float(float(_h7a_prim["delta_ci_lo"]) <= float(_h7a_prim["delta"])
                            <= float(_h7a_prim["delta_ci_hi"])), tol=0.0)

        _f_h7a.suptitle("H7a: does the median-classification gap survive the "
                        "sensitivity checks?", fontsize=STYLE_TITLE,
                        fontweight="bold", y=1.02)
        # THE PLUS-ONE CONVENTION, in the project's own words. decisions_sq4.md
        # §"W4/W5 phase" records it as "(1+k)/(1+B)"; k and B are recovered from
        # the artefact's own p and n_boot_valid rather than typed, so the sentence
        # cannot outlive the numbers it describes.
        _f_h7a.text(
            0.5, 0.955,
            f"★ = the preregistered primary. Open markers are point estimates: the "
            f"artefact publishes an interval for the primary only.\n"
            f"p follows the project plus-one convention (1+k)/(1+B) = "
            f"({_k_h7a:.0f}+1)/({_nb_h7a:.0f}+1).",
            ha="center", va="top", fontsize=STYLE_SUBTITLE, color="#4a545d")
        _f_h7a.tight_layout(rect=(0, 0, 1, 0.90))
        _p_f1 = fig_path("sq4_h7a_sensitivity.png")
        _f_h7a.savefig(_p_f1, dpi=150, bbox_inches="tight")
        plt.close(_f_h7a)
        print(f"Saved: {_p_f1}")
        print(f"  H7a primary delta={float(_h7a_prim['delta']):+.4f} "
              f"[{float(_h7a_prim['delta_ci_lo']):+.4f}, {float(_h7a_prim['delta_ci_hi']):+.4f}] "
              f"p={_p_h7a:.4f} ({_k_h7a:.0f}+1)/({_nb_h7a:.0f}+1)")


    # %%
    # =============================================================
    # SQ4 F2: the low-vs-high tercile gap, decomposed into margins
    # =============================================================
    # H8a asks whether coverage decline means LOSING protection in low-income
    # tracts and TRIMMING it in high-income ones. The preregistered statistic — the
    # extensive margin's SHARE of the decline, low minus high — turned out to be
    # ill-conditioned: its denominator is a net change that can approach zero, and
    # its CI came back [−8.28, +8.21] around a point of 0.89. W4 therefore added
    # baseline-normalised RATE differences on the same bootstrap draws, and those
    # are what this figure draws.
    #
    # THE DECOMPOSITION IS EXACT, which is why a waterfall is the right form:
    #   net decline rate = extensive rate − cushion rate
    # (extensive_component / baseline_coverage, and −intensive_component /
    # baseline_coverage), so the same identity holds for the low-minus-high gaps.
    # Two margins, so a waterfall rather than the ladder the brief offered for a
    # longer margin list.
    _h8a_gaps = _sq4_read(f"04_h8a_rate_gaps_post_hoc_{_SQ4_YEAR}.csv",
                          "SQ4 F2 (tercile-gap waterfall)")
    _h8a_prereg = _sq4_read(f"04_h8a_low_minus_high_gap_{_SQ4_YEAR}.csv",
                            "SQ4 F2 (tercile-gap waterfall)")
    if _h8a_gaps is None or _h8a_prereg is None or _h8a_gaps.empty:
        print("  Skipped SQ4 F2 (tercile-gap waterfall): no H8a gap rows.")
    else:
        _g_ext = _h8a_gaps[_h8a_gaps["statistic"].str.startswith("ext_rate")].iloc[0]
        _g_cush = _h8a_gaps[_h8a_gaps["statistic"].str.startswith("cushion_rate")].iloc[0]
        _g_pre = _h8a_prereg.iloc[0]

        # Contributions to the NET gap. The cushion enters with a minus sign
        # because a bigger cushion offsets decline; the bars therefore show what
        # each margin contributes to the net erosion gap, not the margin's own
        # signed value, and the labels say which is which.
        _ext_pt = float(_g_ext["point"])
        _cush_pt = float(_g_cush["point"])
        _net_pt = _ext_pt - _cush_pt

        _f_h8a, _ax_h8a = plt.subplots(figsize=(9.2, 5.8))
        _W_h8a = 0.6
        _bars_h8a = [
            ("Extensive\n(policies lost)", _ext_pt, float(_g_ext["ci_lo"]),
             float(_g_ext["ci_hi"]), 0.0),
            ("Cushion\n(coverage per surviving policy)", -_cush_pt,
             -float(_g_cush["ci_hi"]), -float(_g_cush["ci_lo"]), _ext_pt),
        ]
        _run_h8a = 0.0
        for _i_h, (_lbl_h, _val_h, _lo_h, _hi_h, _base_h) in enumerate(_bars_h8a):
            # n.s. = the margin's own CI spans zero; muted, because a bar the data
            # cannot sign should not read as loudly as one they can.
            _ns_h = (_lo_h <= 0.0 <= _hi_h)
            _col_h = ("#9aa7b4" if _ns_h else ("#c0392b" if _val_h >= 0 else "#2E7D32"))
            _ax_h8a.bar(_i_h, _val_h, bottom=_base_h, width=_W_h8a, color=_col_h,
                        alpha=0.55 if _ns_h else 0.92, zorder=3,
                        edgecolor="white", linewidth=1.0)
            # The CI is the margin's own published interval, drawn at the bar's tip.
            _ax_h8a.errorbar(_i_h, _base_h + _val_h,
                             yerr=[[_base_h + _val_h - (_base_h + _lo_h)],
                                   [(_base_h + _hi_h) - (_base_h + _val_h)]],
                             fmt="none", ecolor="#33383d", elinewidth=1.4,
                             capsize=5, capthick=1.4, zorder=5)
            _ax_h8a.text(_i_h, _base_h + _val_h + (0.0006 if _val_h >= 0 else -0.0006),
                         f"{_val_h * 100:+.2f} pp" + ("\n(n.s.)" if _ns_h else ""),
                         ha="center", va="bottom" if _val_h >= 0 else "top",
                         fontsize=9.5, fontweight="bold", color=_col_h, zorder=6)
            _run_h8a = _base_h + _val_h

        # Net bar. Its POINT is exact arithmetic on the two published points; no
        # interval is drawn, because the artefact publishes none for the net gap
        # and a CI cannot be assembled from two others without their covariance.
        _i_net_h = len(_bars_h8a)
        _ax_h8a.bar(_i_net_h, _net_pt, width=_W_h8a, color="#2166ac", alpha=0.92,
                    zorder=3, edgecolor="white", linewidth=1.0)
        _ax_h8a.text(_i_net_h, _net_pt - 0.0006, f"{_net_pt * 100:+.2f} pp",
                     ha="center", va="top", fontsize=9.5, fontweight="bold",
                     color="#2166ac", zorder=6)

        # ANNOTATION ASSERT: the drawn bridge closes on the drawn net.
        _assert_drawn("sq4_tercile_gap_waterfall", "extensive − cushion = net gap",
                      _ext_pt - _cush_pt, _net_pt, tol=1e-12)
        _assert_drawn("sq4_tercile_gap_waterfall", "running level after both margins",
                      _run_h8a, _net_pt, tol=1e-12)

        # connector lines, as in the SQ2 waterfall
        _ax_h8a.plot([0 + _W_h8a / 2, 1 - _W_h8a / 2], [_ext_pt, _ext_pt],
                     color="#98a3ad", lw=1.2, ls=(0, (4, 3)), zorder=2)
        _ax_h8a.plot([1 + _W_h8a / 2, 2 - _W_h8a / 2], [_net_pt, _net_pt],
                     color="#98a3ad", lw=1.2, ls=(0, (4, 3)), zorder=2)
        _ax_h8a.axhline(0.0, color="#333333", lw=0.9, zorder=2)

        _ax_h8a.set_xticks([0, 1, _i_net_h])
        _ax_h8a.set_xticklabels([_bars_h8a[0][0], _bars_h8a[1][0],
                                 "Net\ncoverage-decline gap"], fontsize=9.5)
        _ax_h8a.set_ylabel("Low-minus-high tercile gap, share of baseline coverage",
                           fontsize=STYLE_AXIS_LABEL)
        _ax_h8a.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v * 100:+.1f} pp"))
        _ax_h8a.tick_params(labelsize=STYLE_TICK)
        _ax_h8a.spines[["top", "right"]].set_visible(False)

        # LOW and HIGH carry their tercile colours in the axis label, since the
        # whole figure is one contrast between those two groups.
        _ax_h8a.set_title(
            "Where the low-vs-high tercile gap comes from",
            fontsize=STYLE_TITLE, pad=26)
        for _wx, _wtxt, _wcol in ((0.312, "low", TERCILE_COLORS["low"]),
                                  (0.372, "minus", "#4a545d"),
                                  (0.443, "high", TERCILE_COLORS["high"]),
                                  (0.545, "income tercile", "#4a545d")):
            _ax_h8a.text(_wx, 1.045, _wtxt, transform=_ax_h8a.transAxes,
                         ha="center", va="bottom", fontsize=STYLE_SUBTITLE,
                         color=_wcol, fontweight="bold")

        # The preregistered row, quoted. It is not drawn on this axis — its
        # statistic is a SHARE of the decline, not a rate, so it does not belong
        # on a percentage-of-baseline scale — but the reader is owed the fact that
        # the preregistered statistic exists, what it said, and why these two
        # post-hoc companions were added.
        _ax_h8a.text(
            0.985, 0.035,
            f"Preregistered statistic: {_g_pre['statistic']} = "
            f"{float(_g_pre['point']):+.2f} "
            f"[{float(_g_pre['ci_lo']):+.2f}, {float(_g_pre['ci_hi']):+.2f}]\n"
            f"({str(_g_pre['selection']).split(';')[0]}).  The two margins above are "
            f"{str(_g_ext['selection']).split(',')[0]} companions on the same "
            f"bootstrap draws.",
            transform=_ax_h8a.transAxes, ha="right", va="bottom", fontsize=7.4,
            color="#4a545d",
            bbox=dict(boxstyle="round", fc="white", ec="0.8", alpha=0.93), zorder=7)

        _f_h8a.text(0.5, -0.02,
                    "The burden gap is a cushion phenomenon, not a participation "
                    "phenomenon: low-income tracts do not shed policies "
                    "significantly faster, they hold significantly less coverage "
                    "per surviving policy.",
                    ha="center", va="top", fontsize=STYLE_SUBTITLE, color="#4a545d")
        _f_h8a.tight_layout()
        _p_f2 = fig_path("sq4_tercile_gap_waterfall.png")
        _f_h8a.savefig(_p_f2, dpi=150, bbox_inches="tight")
        plt.close(_f_h8a)
        print(f"Saved: {_p_f2}")
        print(f"  extensive gap {_ext_pt * 100:+.2f} pp "
              f"[{float(_g_ext['ci_lo']) * 100:+.2f}, {float(_g_ext['ci_hi']) * 100:+.2f}]  "
              f"cushion gap {_cush_pt * 100:+.2f} pp "
              f"[{float(_g_cush['ci_lo']) * 100:+.2f}, {float(_g_cush['ci_hi']) * 100:+.2f}]  "
              f"net {_net_pt * 100:+.2f} pp")


    # %%
    # =============================================================
    # SQ4 F3: erosion by flood zone — and the within-tract check
    # =============================================================
    # H8c asks where coverage erosion actually happens once the mandatory-purchase
    # requirement is taken into account. LEFT: CER by income tercile and zone, from
    # the E1 matrix. RIGHT: the E2 within-tract contrast, which is what makes the
    # left panel more than a correlation — it compares the two zones INSIDE the
    # same tract, so anything place-specific (local flood history, housing stock,
    # insurer presence, local income) is differenced away.
    #
    # E1 SLICE: tercile_basis = "canonical" and floor = "pipeline". The canonical
    # cut is the project-wide income tercile, the one every other tercile figure
    # uses; the file's zone_internal rows re-cut income WITHIN each zone, which
    # answers a different question and would silently redefine "low income" here.
    # The pipeline floor is the analysis sample. The "unknown" tercile (tracts with
    # no ACS income) is dropped from the bars and its size reported instead.
    _e1 = _sq4_read(f"04_h8c_e1_zone_x_tercile_{_SQ4_YEAR}.csv", "SQ4 F3 (zone contrast)")
    _e1c = _sq4_read(f"04_h8c_e1_composition_{_SQ4_YEAR}.csv", "SQ4 F3 (zone contrast)")
    _e2 = _sq4_read(f"04_h8c_e2_within_tract_{_SQ4_YEAR}.csv", "SQ4 F3 (zone contrast)")
    if _e1 is None or _e1c is None or _e2 is None or _e1.empty or _e2.empty:
        print("  Skipped SQ4 F3 (zone contrast): missing H8c E1/E2 rows.")
    else:
        _e1p = _e1[(_e1["tercile_basis"] == "canonical") & (_e1["floor"] == "pipeline")]
        _e1cp = _e1c[(_e1c["tercile_basis"] == "canonical") & (_e1c["floor"] == "pipeline")]
        _ZT_ORDER = ["low", "medium", "high"]
        _ZONES = [("non_SFHA", "Outside SFHA"), ("SFHA", "Inside SFHA")]

        _f_z = plt.figure(figsize=(15.2, 5.8))
        _gs_z = _f_z.add_gridspec(1, 2, width_ratios=[1.25, 1.0], wspace=0.24)
        _ax_zl = _f_z.add_subplot(_gs_z[0, 0])
        _ax_zr = _f_z.add_subplot(_gs_z[0, 1])

        # --- LEFT: CER by tercile x zone -------------------------------------
        # ZONE is encoded by LIGHTNESS + HATCH on one neutral hue, deliberately
        # NOT by the tercile palette: the terciles are named by their coloured x
        # labels, and letting zone borrow those colours would make one figure use
        # the same three colours for two different variables.
        _Z_FACE = {"non_SFHA": "#4a6d8c", "SFHA": "#c3d3e0"}
        _Z_HATCH = {"non_SFHA": "", "SFHA": "//"}
        _xz = np.arange(len(_ZT_ORDER))
        _Wz = 0.36
        for _iz, (_zk, _zlab) in enumerate(_ZONES):
            _vals_z, _sh_z = [], []
            for _g in _ZT_ORDER:
                _row_z = _e1p[(_e1p["zone"] == _zk) & (_e1p["tercile"] == _g)].iloc[0]
                _vals_z.append(float(_row_z["CER"]))
                _row_c = _e1cp[(_e1cp["zone"] == _zk) & (_e1cp["tercile"] == _g)]
                _sh_z.append(float(_row_c["share_policies_y0"].iloc[0]) if len(_row_c) else np.nan)
            _off_z = (_iz - 0.5) * _Wz
            _ax_zl.bar(_xz + _off_z, _vals_z, width=_Wz, color=_Z_FACE[_zk],
                       edgecolor="#2f3b47", linewidth=0.8, hatch=_Z_HATCH[_zk],
                       label=_zlab, zorder=3)
            for _xi, (_v, _s) in enumerate(zip(_vals_z, _sh_z)):
                _ax_zl.text(_xi + _off_z, _v + (0.0018 if _v >= 0 else -0.0018),
                            f"{_v * 100:+.1f}%",
                            ha="center", va="bottom" if _v >= 0 else "top",
                            fontsize=8.4, fontweight="bold", color="#2f3b47", zorder=5)
                # The zone's composition: what share of THIS zone's baseline
                # policies sit in this tercile. Without it a reader cannot tell a
                # big rate in a small group from a big rate in a big one.
                if np.isfinite(_s):
                    _ax_zl.text(_xi + _off_z, -0.0075, f"{_s * 100:.0f}%",
                                ha="center", va="top", fontsize=7.0, color="#6b7680",
                                zorder=5)

        _ax_zl.axhline(0.0, color="#333333", lw=1.0, zorder=2)
        _ax_zl.set_xticks(_xz)
        _ax_zl.set_xticklabels([g.capitalize() for g in _ZT_ORDER], fontsize=11)
        for _tick_z, _g in zip(_ax_zl.get_xticklabels(), _ZT_ORDER):
            _tick_z.set_color(TERCILE_COLORS[_g])
            _tick_z.set_fontweight("bold")
        _ax_zl.set_ylabel("Coverage Erosion Rate, 2023→2024   (+ = policies lost)",
                          fontsize=STYLE_AXIS_LABEL)
        _ax_zl.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v * 100:+.0f}%"))
        _ax_zl.set_ylim(bottom=-0.012)
        _ax_zl.grid(axis="y", color="#e6e9ec", lw=0.7, zorder=0)
        _ax_zl.spines[["top", "right"]].set_visible(False)
        _ax_zl.legend(fontsize=STYLE_LEGEND, loc="upper right", frameon=True, framealpha=0.92)
        _ax_zl.set_title("Erosion by income tercile and flood zone", fontsize=STYLE_PANEL)
        _ax_zl.annotate("grey % = share of that zone's baseline policies in the tercile",
                        xy=(0.0, -0.16), xycoords="axes fraction", ha="left", va="top",
                        fontsize=7.0, color="#6b7680")

        # ANNOTATION ASSERT: every CER printed in the left panel is checked against
        # the policy counts the same row publishes — CER = (P_y0 − P_y1) / P_y0.
        # The bars and the labels come from the CER column; if that column ever
        # disagreed with the counts it was computed from, six labelled bars would
        # state it and nothing else would notice.
        for _zk, _zlab in _ZONES:
            for _g in _ZT_ORDER:
                _rw = _e1p[(_e1p["zone"] == _zk) & (_e1p["tercile"] == _g)].iloc[0]
                _p0, _p1 = float(_rw["P_y0_cer"]), float(_rw["P_y1_cer"])
                _assert_drawn("sq4_zone_contrast", f"CER {_zk}/{_g} vs its policy counts",
                              float(_rw["CER"]), (_p0 - _p1) / _p0, tol=5e-9)
        _ns_low = float(_e1p[(_e1p["zone"] == "non_SFHA") & (_e1p["tercile"] == "low")]["CER"].iloc[0])
        _ns_high = float(_e1p[(_e1p["zone"] == "non_SFHA") & (_e1p["tercile"] == "high")]["CER"].iloc[0])

        # --- RIGHT: the four E2 within-tract gaps ----------------------------
        # Row labels name the floor and the weighting in plain words; the artefact
        # spells the weighting in its `row` column and the floor in `floor`.
        _E2_FLOOR_LABEL = {"pipeline": "analysis sample (≥10 policies)",
                           "floor1": "all tracts (≥1 policy)"}
        _e2r = _e2.copy()
        _e2r["_order"] = _e2r["floor"].map({"pipeline": 0, "floor1": 1}) * 2 \
            + _e2r["row"].str.startswith("policy-weighted").astype(int)
        _e2r = _e2r.sort_values("_order")
        _y_e2 = np.arange(len(_e2r))[::-1]
        _lab_e2 = []
        for _yy, (_, _r2) in zip(_y_e2, _e2r.iterrows()):
            _pt2 = float(_r2["mean_gap"])
            _lo2, _hi2 = float(_r2["ci_lo"]), float(_r2["ci_hi"])
            _sig2 = not (_lo2 <= 0.0 <= _hi2)
            _col2 = "#1f4e79" if _sig2 else "#9aa7b4"
            _is_prim2 = str(_r2["role"]) == "primary"
            _ax_zr.errorbar(_pt2, _yy, xerr=[[_pt2 - _lo2], [_hi2 - _pt2]],
                            fmt="D" if _is_prim2 else "o", color=_col2,
                            ms=9 if _is_prim2 else 7, capsize=4, lw=2.0,
                            markeredgecolor="black" if _is_prim2 else "none",
                            markeredgewidth=1.0 if _is_prim2 else 0, zorder=4)
            _ax_zr.annotate(f"{_pt2 * 100:+.1f} pp", (_pt2, _yy),
                            textcoords="offset points", xytext=(0, 11), ha="center",
                            fontsize=STYLE_ANNOT, color=_col2, fontweight="bold")
            _lab_e2.append(f"{_E2_FLOOR_LABEL.get(str(_r2['floor']), _r2['floor'])}\n"
                           f"{_r2['row']}")

        _ax_zr.axvline(0.0, color="black", lw=1.1, ls="--", zorder=2)
        _ax_zr.set_yticks(_y_e2)
        _ax_zr.set_yticklabels(_lab_e2, fontsize=8.0)
        _ax_zr.set_ylim(-0.7, len(_e2r) - 0.3)
        _ax_zr.set_xlabel("CER(outside SFHA) − CER(inside SFHA), within tract")
        _ax_zr.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v * 100:+.0f} pp"))
        _ax_zr.grid(True, axis="x", alpha=0.24, zorder=0)
        _ax_zr.set_title("Within-tract contrast: the same tract, both zones",
                         fontsize=STYLE_PANEL)

        _f_z.suptitle("Erosion concentrates outside the mandatory-purchase zone",
                      fontsize=STYLE_TITLE, fontweight="bold", y=1.0)
        # The E2 caveat is the artefact's own, not a paraphrase: 12_SQ4_equity
        # writes it into the `caption` column precisely so a figure cannot
        # overstate what the within-tract design buys.
        _f_z.text(0.5, -0.03,
                  "The within-tract contrast compares the two zones inside the same "
                  "tract, so place-specific confounders cancel.  "
                  f"{str(_e2r['caption'].iloc[0])}",
                  ha="center", va="top", fontsize=STYLE_SUBTITLE, color="#4a545d",
                  wrap=True)
        _f_z.tight_layout()
        _p_f3 = fig_path("sq4_zone_contrast.png")
        _f_z.savefig(_p_f3, dpi=150, bbox_inches="tight")
        plt.close(_f_z)
        print(f"Saved: {_p_f3}")
        print(f"  non-SFHA CER low−high = {(_ns_low - _ns_high) * 100:+.1f} pp;  "
              f"E2 within-tract gaps: "
              + ", ".join(f"{r['floor']}/{str(r['row']).split()[0]} "
                          f"{float(r['mean_gap']) * 100:+.1f} pp "
                          f"[{float(r['ci_lo']) * 100:+.1f}, {float(r['ci_hi']) * 100:+.1f}]"
                          for _, r in _e2r.iterrows()))


    # %%
    # =============================================================
    # SQ4 F4: who the median call misses, by income tercile
    # =============================================================
    # H7a's national δ says the median classification understates burden. This is
    # that δ opened up by income tercile: for each tercile, the share of
    # households actually burdened (HBS), the share the median rule CALLS burdened,
    # and the difference between them.
    #
    # THE SIGN REVERSES, and it is meant to. In the lowest tercile the median rule
    # over-calls (δ < 0): most of those tracts are median-burdened, so the rule
    # sweeps in unburdened households too. Outside it the rule under-calls
    # (δ > 0): the tracts are median-unburdened, so every burdened household in
    # them is invisible to the rule. That second case is the policy-relevant one,
    # and it is the block this figure outlines.
    #
    # WHAT THIS IS NOT: a test. The tercile contributions sum to the national gap
    # by construction, so no inference attaches to them — 12_SQ4_equity says so in
    # H7A_ARITHMETIC_NOTE and the caption below quotes it rather than paraphrasing.
    # The national δ's CI and p are on the H7a sensitivity figure, where they
    # belong.
    #
    # SOURCE NOTE (recon, 2026-08-03): this reads H7a's tercile decomposition, not
    # H7b's. H7b's own cells are keyed distance-bin × dispersion-tercile
    # (03_h7b_overlooked_by_bin_cv), where "tercile" is a tercile of within-tract
    # income DISPERSION — no income-tercile × classification-outcome table exists
    # in the H7b outputs. The income gradient the figure's message describes lives
    # here.
    _h7t = _sq4_read(f"03_h7a_tercile_decomposition_{_SQ4_YEAR}.csv",
                     "SQ4 F4 (misclassification heatmap)")
    if _h7t is None or _h7t.empty:
        print("  Skipped SQ4 F4 (misclassification heatmap): no tercile rows.")
    else:
        _H7T_ORDER = [g for g in ("low", "medium", "high")
                      if (_h7t["income_group"] == g).any()]
        _H7T_COLS = [
            ("hbs", "Actually burdened\n(HBS)"),
            ("tract_classification_share", "Called burdened\nby the median rule"),
            ("delta", "Difference\n(HBS − called)"),
        ]
        _M_h7 = np.array([[float(_h7t[_h7t["income_group"] == g][c].iloc[0])
                           for c, _l in _H7T_COLS] for g in _H7T_ORDER])

        # SINGLE HUE, scaled on MAGNITUDE. The three columns are all shares on the
        # same 0-1 footing, but the difference column is signed; shading on |value|
        # keeps one legible ramp without pretending −0.19 and +0.23 are the same
        # thing (the printed sign carries that, and the outline carries the reading).
        _cmap_h7 = plt.get_cmap("GnBu")
        _vmax_h7 = float(np.abs(_M_h7).max())
        _norm_h7 = mcolors.Normalize(vmin=0.0, vmax=_vmax_h7)

        _f_h7t, _ax_h7t = plt.subplots(figsize=(9.4, 5.4))
        _ax_h7t.imshow(np.abs(_M_h7), cmap=_cmap_h7, norm=_norm_h7, aspect="auto")
        _ax_h7t.set_xticks(range(len(_H7T_COLS)))
        _ax_h7t.set_xticklabels([l for _c, l in _H7T_COLS], fontsize=9.5)
        _ax_h7t.set_yticks(range(len(_H7T_ORDER)))
        _ax_h7t.set_yticklabels([g.capitalize() for g in _H7T_ORDER], fontsize=12)
        for _tick_h, _g in zip(_ax_h7t.get_yticklabels(), _H7T_ORDER):
            _tick_h.set_color(TERCILE_COLORS[_g])
            _tick_h.set_fontweight("bold")
        _ax_h7t.set_ylabel("Income tercile", fontsize=STYLE_AXIS_LABEL)
        _ax_h7t.tick_params(length=0)
        for _sp in _ax_h7t.spines.values():
            _sp.set_visible(False)

        for _i_h in range(len(_H7T_ORDER)):
            for _j_h in range(len(_H7T_COLS)):
                _v_h = _M_h7[_i_h, _j_h]
                _txt_h = "white" if abs(_v_h) > 0.55 * _vmax_h7 else "#1a1f24"
                _ax_h7t.text(_j_h, _i_h, f"{_v_h * 100:+.1f}%" if _j_h == 2
                             else f"{_v_h * 100:.1f}%",
                             ha="center", va="center", fontsize=13, color=_txt_h,
                             fontweight="bold" if _j_h == 2 else "normal", zorder=4)
        # Tract counts at the right margin: a share means little without the size
        # of the group it is a share of.
        for _i_h, _g in enumerate(_H7T_ORDER):
            _n_h = int(_h7t[_h7t["income_group"] == _g]["n_tracts"].iloc[0])
            _ax_h7t.text(len(_H7T_COLS) - 0.32, _i_h, f"{_n_h:,} tracts",
                         ha="left", va="center", fontsize=8.4, color="#4a545d", zorder=4)

        # THE POLICY-RELEVANT BLOCK: the difference column, everywhere OUTSIDE the
        # lowest tercile — burdened households the median rule cannot see. One
        # bold outline, the sq2I_fig8 pattern.
        _rows_out = [i for i, g in enumerate(_H7T_ORDER) if g != "low"]
        if _rows_out:
            _r0_h, _r1_h = min(_rows_out), max(_rows_out)
            _ax_h7t.add_patch(mpatches.Rectangle(
                (2 - 0.5, _r0_h - 0.5), 1, (_r1_h - _r0_h) + 1, fill=False,
                edgecolor="#7f0000", lw=2.8, zorder=5))
        _ax_h7t.set_xlim(-0.5, len(_H7T_COLS) + 0.35)
        _ax_h7t.set_ylim(len(_H7T_ORDER) - 0.5, -0.5)

        # ANNOTATION ASSERT: the difference column is printed as its own number,
        # so it is checked against the two shares beside it in every row — a
        # heatmap whose third column did not equal column one minus column two
        # would be three plausible numbers telling a false story.
        for _i_h, _g in enumerate(_H7T_ORDER):
            _assert_drawn("sq4_h7b_misclassification_heatmap",
                          f"{_g}: HBS − called = difference",
                          _M_h7[_i_h, 0] - _M_h7[_i_h, 1], _M_h7[_i_h, 2], tol=5e-12)

        _f_h7t.suptitle("Who the median-based affordability call misses",
                        fontsize=STYLE_TITLE, fontweight="bold", y=1.0)
        _f_h7t.text(0.5, 0.945,
                    "Outlined: burdened households OUTSIDE the lowest tercile, whom "
                    "a median-based rule does not see.",
                    ha="center", va="top", fontsize=STYLE_SUBTITLE, color="#4a545d")
        # The arithmetic-necessity framing, quoted from 12_SQ4_equity's own
        # H7A_ARITHMETIC_NOTE rather than free-typed.
        _f_h7t.text(0.5, -0.02,
                    "Tercile decomposition is an ILLUSTRATION, not a test: the "
                    "tercile contributions sum to the national gap by construction, "
                    "so their signs and relative sizes describe where the gap sits, "
                    "and no inference is attached to them.",
                    ha="center", va="top", fontsize=STYLE_ANNOT, color="#555555",
                    wrap=True)
        _f_h7t.tight_layout(rect=(0, 0, 1, 0.92))
        _p_f4 = fig_path("sq4_h7b_misclassification_heatmap.png")
        _f_h7t.savefig(_p_f4, dpi=150, bbox_inches="tight")
        plt.close(_f_h7t)
        print(f"Saved: {_p_f4}")
        for _i_h, _g in enumerate(_H7T_ORDER):
            print(f"  {_g:<7} HBS={_M_h7[_i_h, 0]:.4f}  called={_M_h7[_i_h, 1]:.4f}  "
                  f"delta={_M_h7[_i_h, 2]:+.4f}")



    # %%
    #############################################################
    # SQ4 PRESENTATION — slide figures off the 2026-08-09 rerun
    #############################################################
    # Built to the grammar of the SQ3 presentation dot plots (see
    # sq3_coastal_inland_state_fiar): one row per thing, plain markers,
    # values annotated straight onto the points, a light axis-only grid, hidden
    # spines, type a step larger than the analysis figures. They read off a
    # projector, and they read the SAME canonical CSVs the analysis figures do —
    # nothing below refits, resamples or re-derives an inferential quantity.
    #
    # SEPARATE STEMS, NOT REPLACEMENTS. The SQ4 CORE block above keeps its four
    # analysis figures. These are additional stems for the deck; retiring an
    # analysis figure is a decision, not a side effect of adding a slide.
    #
    # COLOUR. Every palette below was checked for colour-vision separation
    # (OKLab dE under deuter-/prot-/tritanopia) before it was written in:
    # the H6 ladder is ONE hue light->dark because the ladder is ORDERED, and
    # the descriptive H6 slide reuses that hue's dark end so the two H6 figures
    # read as one argument; H7a and H8c use validated categorical pairs; H9 uses
    # the project's own TERCILE_COLORS, which passes on all three pairwise
    # comparisons. Identity is never colour-alone anywhere here — every mark is
    # direct-labelled.
    _SQ4P_INK = "#2f3640"          # primary text
    _SQ4P_MUTED = "#6b7280"        # secondary text / footnotes
    _SQ4P_GRID = "#e8e8e8"
    _SQ4P_ZERO = "#43505c"

    def _sq4p_minus(text: str) -> str:
        """Real minus signs in DISPLAYED numbers.

        "-0.09 pp" beside the word "delta -" otherwise puts two different dashes
        a word apart and the eye reads the second as a stray hyphen. Same fix the
        SQ3 presentation cells make, hoisted because four figures need it.
        """
        return text.replace("-", "−")


    # %%
    # =============================================================
    # FIGURE: SQ4 — poverty deciles vs FIAR (simple presentation)
    # =============================================================
    # ONE MESSAGE, ONE PICTURE: higher tract poverty goes with a higher FIAR.
    # This is the simplest slide in the SQ4 deck and it is deliberately poorer in
    # information than everything after it. Ten points, a line, two axis labels.
    # Nothing else is on the image — no flood risk, no premium or income
    # component, no correlation coefficient, no model number, no annotation band
    # across the top. Anything added here would be a second message, and this
    # figure exists to carry the first one alone.
    #
    # WHERE IT SITS. It is the entry point to H6, not a replacement for it: the
    # decomposition into the premium numerator and the income denominator, and
    # the question of whether the pattern survives controls, are the figures that
    # follow. Those figures are where the qualifications belong.
    #
    # DECILES, NOT A SMOOTHER. The tracts are split into ten EQUAL-COUNT groups
    # of the poverty rate and each group is drawn at its own median. Equal count
    # rather than equal width because the poverty distribution is right-skewed
    # and equal-width groups would put a handful of tracts in the top bins; ten
    # rather than more because this is a slide and the eye should read a shape,
    # not a scatter. The connecting line is a guide for the eye — the x axis is a
    # distribution, not time, and no curve is fitted to anything.
    #
    # MEDIAN, ON BOTH AXES. The central value per group is the MEDIAN, the same
    # choice the other SQ4 descriptive figure makes and for the same reason:
    # tract FIAR is right-skewed, so its mean sits above its median in every
    # decile. The same rule is applied to the poverty coordinate so both
    # coordinates of a point are summaries of one kind.
    #
    # NO UNCERTAINTY IS DRAWN. No SQ4 artefact publishes an interval for a decile
    # median, and inventing one for the sake of a nicer slide is the failure mode
    # this project's figure rules exist to prevent.
    #
    # THE SAMPLE IS THE CANONICAL ONE, NOT A LOOKALIKE. Poverty
    # (100 * below_poverty / poverty_total) and FIAR_median come from
    # 12_SQ4_equity's load_sample() and 12c's build_decomposition_sample(), so
    # the definitions and the tract universe are theirs. 12c's
    # load_fiar_panel() hard-asserts the post-geography-repair panel size on the
    # way through, and the row count reached here is checked against the
    # published core-specification n below — together those two make "this is the current geography, not an
    # old artefact" a checked statement rather than an assumption.
    _h6s_needs = [
        os.path.join(_PROC_DIR, f"fiar_tract_B19013_{_SQ4_YEAR}.parquet"),
        os.path.join(_PROC_DIR, f"acs_analysis_{_SQ4_YEAR}.parquet"),
        os.path.join(_PROC_DIR, "nri_flood_index_tract.parquet"),
        os.path.join(_PROC_DIR, "dyn_panel_tract.parquet"),
        os.path.join(_PROC_DIR, "nfip_sfh_analysis.parquet"),
    ]
    _h6s_missing = [os.path.basename(_p) for _p in _h6s_needs
                    if not os.path.exists(_p)]
    _h6s_grad = _sq4_appendix_read(
        f"a02_fiar_decomposition_gradients_{_SQ4_YEAR}.csv",
        "SQ4 P0a (poverty deciles vs FIAR)")
    if _h6s_missing:
        print(f"  Skipped sq4_h6_poverty_fiar_deciles: missing "
              f"{', '.join(_h6s_missing)} under data/processed/ — run the "
              f"upstream stages first.")
    elif _h6s_grad is None or _h6s_grad.empty:
        print("  Skipped sq4_h6_poverty_fiar_deciles: no H6 rows to check the "
              "sample against.")
    else:
        # The estimation frame moved to the APPENDIX stage on 2026-08-13 with
        # the analysis; 12c reaches 12 for the universe and the risk controls, so
        # the definitions on this image are still 12's. Both guard their pipeline
        # behind __main__, so loading them reads no data and writes nothing.
        _EQ4S = core_io.load_sibling("12_SQ4_equity.py", "_sq4_equity_for_figures")
        _AP4S = core_io.load_sibling("12c_SQ4_appendix_fiar_decomposition.py",
                                     "_sq4_appendix_for_figures")
        _h6s_frame, _h6s_info = _AP4S.build_decomposition_sample(
            _EQ4S.load_sample(include_zeros=True))
        _h6s = _h6s_frame.dropna(
            subset=["poverty_pct"] + _AP4S.DECOMP_BASE_CONTROLS).reset_index(drop=True)

        # GEOGRAPHY / VINTAGE CHECK. The published base H6 model's n is the
        # authority on how many tracts this cross-section has after the repair;
        # a frame of a different size means the figure is standing on a different
        # (older, or newly moved) universe than the analysis it introduces.
        _h6s_pub = _h6s_grad[(_h6s_grad["spec"].astype(str) == "1_raw")
                             & (_h6s_grad["outcome"].astype(str)
                                == "log_fiar_median")]
        if len(_h6s_pub) != 1:
            raise RuntimeError(
                f"a02_fiar_decomposition_gradients_{_SQ4_YEAR}.csv gives "
                f"{len(_h6s_pub)} rows for the base FIAR model; exactly one is "
                f"needed to verify this figure's sample.")
        if len(_h6s) != int(_h6s_pub["n"].iloc[0]):
            raise RuntimeError(
                f"sq4_h6_poverty_fiar_deciles would plot {len(_h6s):,} tracts, "
                f"but the published base H6 model is estimated on "
                f"{int(_h6s_pub['n'].iloc[0]):,}. The slide and the analysis "
                f"would describe different populations; re-run "
                f"`python src/12_SQ4_equity.py` rather than relaxing this check.")

        # ---- the groups -----------------------------------------------------
        # HOW THE GROUPS ARE FORMED: ten equal-count groups (deciles) of
        # poverty_pct over the H6 sample, via pd.qcut. A collapse on ties would
        # silently change the rule the caption states, so it raises instead.
        # WHAT IS PLOTTED PER GROUP: the MEDIAN poverty rate (x) and the MEDIAN
        # FIAR (y) of the tracts in that group. Nothing else is aggregated.
        _H6S_N_GROUPS = 10
        _h6s_dec = pd.qcut(_h6s["poverty_pct"], _H6S_N_GROUPS, labels=False,
                           duplicates="drop")
        if int(pd.Series(_h6s_dec).nunique()) != _H6S_N_GROUPS:
            raise RuntimeError(
                f"{_H6S_N_GROUPS} equal-count poverty groups collapsed to "
                f"{int(pd.Series(_h6s_dec).nunique())} on ties; the caption "
                f"states the grouping, so change it deliberately.")
        _h6s["fiar_pct"] = 100.0 * _h6s["FIAR_median"].astype(float)
        _h6s_g = (_h6s.groupby(_h6s_dec)
                  .agg(n=("fiar_pct", "size"),
                       pov=("poverty_pct", "median"),
                       fiar=("fiar_pct", "median"))
                  .sort_index())
        _h6s_x = _h6s_g["pov"].to_numpy(float)
        _h6s_y = _h6s_g["fiar"].to_numpy(float)

        # ---- draw -----------------------------------------------------------
        _H6S_COL = "#12406f"
        _f_h6s, _ax_h6s = plt.subplots(figsize=(11.0, 6.2))
        _ax_h6s.plot(_h6s_x, _h6s_y, color=_H6S_COL, lw=1.8, alpha=0.9, zorder=2)
        _ax_h6s.plot(_h6s_x, _h6s_y, ls="none", marker="o", ms=11.0,
                     color=_H6S_COL, markeredgecolor="white", markeredgewidth=1.5,
                     zorder=3)
        # Two numbers, at the two ends. They state the size of the difference
        # without turning the picture into a table of ten values.
        for _i6s, _dy6s in ((0, -24), (len(_h6s_x) - 1, 16)):
            _ax_h6s.annotate(f"{_h6s_y[_i6s]:.2f}%", (_h6s_x[_i6s], _h6s_y[_i6s]),
                             textcoords="offset points", xytext=(0, _dy6s),
                             ha="center", fontsize=14.0, fontweight="bold",
                             color=_H6S_COL)

        _ax_h6s.set_xlim(0.0, float(_h6s_x.max()) * 1.08)
        _ax_h6s.set_ylim(0.0, float(_h6s_y.max()) * 1.20)
        _ax_h6s.set_xlabel("Tract poverty rate (%)", fontsize=13.0,
                           color=_SQ4P_INK, labelpad=10)
        _ax_h6s.set_ylabel("FIAR (% of median household income)", fontsize=13.0,
                           color=_SQ4P_INK, labelpad=10)
        _ax_h6s.xaxis.set_major_formatter(
            mticker.FuncFormatter(lambda _v, _: f"{_v:.0f}%"))
        _ax_h6s.yaxis.set_major_formatter(
            mticker.FuncFormatter(lambda _v, _: f"{_v:.1f}%"))
        _ax_h6s.tick_params(axis="both", labelsize=12.0, colors=_SQ4P_MUTED)
        _ax_h6s.grid(axis="y", color=_SQ4P_GRID, lw=0.6, zorder=0)
        _ax_h6s.spines[["top", "right"]].set_visible(False)
        _ax_h6s.spines[["left", "bottom"]].set_color("#d5d9de")

        _f_h6s.suptitle(
            "Higher tract poverty is associated with a higher FIAR",
            fontsize=STYLE_TITLE, fontweight="bold", y=1.035)
        _f_h6s.text(0.5, 0.972, "Descriptive tract-level relationship, 2024",
                    ha="center", va="top", fontsize=11.5, color="#4a545d")
        # ONE caption line. It says what a reader needs to know to interpret the
        # ten points — the sample, the grouping, and the statistic — and stops.
        _f_h6s.text(
            0.5, -0.085,
            f"{len(_h6s):,} census tracts · {_H6S_N_GROUPS} equal-sized poverty "
            f"deciles · each point is the median FIAR within a decile",
            ha="center", va="top", fontsize=10.0, color=_SQ4P_MUTED)

        _p_h6s = fig_path("sq4_h6_poverty_fiar_deciles.png")
        _f_h6s.savefig(_p_h6s, dpi=150, bbox_inches="tight")
        plt.close(_f_h6s)
        print(f"Saved: {_p_h6s}")
        print(f"  sample: {len(_h6s):,} tracts (published base H6 n = "
              f"{int(_h6s_pub['n'].iloc[0]):,}); FIAR panel = "
              f"{_h6s_info['n_fiar_panel']:,}")
        print(f"  grouping: {_H6S_N_GROUPS} equal-count poverty deciles "
              f"({int(_h6s_g['n'].min()):,}–{int(_h6s_g['n'].max()):,} tracts "
              f"each); plotted statistic: median poverty x median FIAR")
        for _d6s in range(len(_h6s_x)):
            print(f"    decile {_d6s + 1:>2}  poverty {_h6s_x[_d6s]:>6.2f}%   "
                  f"median FIAR {_h6s_y[_d6s]:.3f}%   "
                  f"n={int(_h6s_g['n'].iloc[_d6s]):,}")


    # %%
    # =============================================================
    # FIGURE: SQ4 — H6 descriptive poverty-to-FIAR relationship (binned)
    # =============================================================
    # THE SLIDE BEFORE THE MECHANISM. sq4_h6_premium_income_fiar_gradient asks
    # which SIDE of the ratio the poverty gradient sits on, and whether it
    # survives flood-risk and coverage controls. That question presumes a pattern
    # the audience has not been shown: that FIAR is higher where poverty is
    # higher at all. This figure is that premise and nothing else, which is why
    # it comes first.
    #
    # DESCRIPTIVE AND UNADJUSTED, SAID ON THE IMAGE. No controls, no state fixed
    # effects, no clustering, no fitted line — the raw tract-level pattern. The
    # adjusted estimate lives on the NEXT slide and appears here only as a
    # labelled forward reference, never as a line over these points: a regression
    # line drawn through a raw binned scatter is how "the model" and "the data"
    # become one claim in a reader's memory.
    #
    # NO SMOOTHER, BY DECISION. LOWESS, a spline, a quadratic or a threshold
    # would each put a SHAPE on the slide that no artefact in this project
    # estimates. The binning IS the smoothing, and it is the crudest kind on
    # purpose. The connector between the bins is a guide for the eye only: the x
    # axis is a poverty distribution, not time, and the line asserts no path.
    #
    # BINNED, NOT A 24k-POINT CLOUD. Overplotting at this n hides the very
    # relationship the slide is about. Twenty equal-count bins, fixed before
    # looking at the picture, and ONE aggregation rule stated in the footnote:
    # the within-bin MEDIAN of both variables. Median rather than mean on the y
    # axis because tract FIAR is right-skewed, and the same rule on x so the two
    # coordinates of a point are summaries of the same kind.
    #
    # THE BAND IS DISPERSION, NOT PRECISION. Twenty medians alone would read as
    # if tracts sat on a curve; the within-bin interquartile range of FIAR says
    # how wide each bin really is, and is direct-labelled as such so it cannot be
    # mistaken for a confidence interval — none is published for a bin median and
    # none is drawn. It also stands in for the faint raw cloud: the cloud would
    # need a y axis running to ~9.4% to avoid clipping tracts, and at that scale
    # the twenty medians collapse into the bottom fifth of the panel. Nothing
    # DRAWN here is clipped, and the share of tracts lying above the axis is
    # printed on the image rather than left for the reader to wonder about.
    #
    # ONE DEFINITION, IMPORTED — NOT REBUILT. The poverty rate
    # (100 * below_poverty / poverty_total), FIAR_median and the estimation
    # universe are reached through 12_SQ4_equity's load_sample() and the
    # appendix stage's build_decomposition_sample() rather than re-derived here.
    # A second copy of the sample construction living in the figure script is
    # exactly how a slide ends up describing a different population from the
    # table beside it. Nothing
    # inferential is computed below — a bin median is a description of the
    # analysis sample — and the one MODEL number on the image is read from the
    # canonical artefact and asserted against it before it is drawn.
    _h6d_needs = [
        os.path.join(_PROC_DIR, f"fiar_tract_B19013_{_SQ4_YEAR}.parquet"),
        os.path.join(_PROC_DIR, f"acs_analysis_{_SQ4_YEAR}.parquet"),
        os.path.join(_PROC_DIR, "nri_flood_index_tract.parquet"),
        os.path.join(_PROC_DIR, "dyn_panel_tract.parquet"),
        os.path.join(_PROC_DIR, "nfip_sfh_analysis.parquet"),
    ]
    _h6d_missing = [os.path.basename(_p) for _p in _h6d_needs
                    if not os.path.exists(_p)]
    _h6d_grad = _sq4_appendix_read(
        f"a02_fiar_decomposition_gradients_{_SQ4_YEAR}.csv",
        "SQ4 P0 (descriptive poverty-FIAR relationship)")
    if _h6d_missing:
        print(f"  Skipped sq4_h6_poverty_fiar_relationship: missing "
              f"{', '.join(_h6d_missing)} under data/processed/ — run the "
              f"upstream stages first.")
    elif _h6d_grad is None or _h6d_grad.empty:
        print("  Skipped sq4_h6_poverty_fiar_relationship: no H6 rows.")
    else:
        # Both stages guard their pipeline behind __main__, so loading them
        # reads no data and writes nothing beyond the frames asked for here. The
        # estimation frame moved to 12c with the analysis on 2026-08-13.
        _EQ4 = core_io.load_sibling("12_SQ4_equity.py", "_sq4_equity_for_figures")
        _AP4 = core_io.load_sibling("12c_SQ4_appendix_fiar_decomposition.py",
                                    "_sq4_appendix_for_figures")
        _h6d_frame, _h6d_info = _AP4.build_decomposition_sample(
            _EQ4.load_sample(include_zeros=True))
        # The CORE specification's estimation sample: the same dropna 12c
        # performs for spec 1_raw, using its own control list rather than one
        # typed here.
        _h6d = _h6d_frame.dropna(
            subset=["poverty_pct"] + _AP4.DECOMP_BASE_CONTROLS).reset_index(drop=True)

        # SAMPLE ASSERT. The point of importing the construction above is that
        # this figure and the next describe ONE population. That is only true if
        # the frame built here is the frame the published base model was fitted
        # on, so the row count is checked against the artefact's own n rather
        # than against a number typed into this file.
        _h6d_pub = _h6d_grad[(_h6d_grad["spec"].astype(str) == "1_raw")
                             & (_h6d_grad["outcome"].astype(str)
                                == "log_fiar_median")]
        if len(_h6d_pub) != 1:
            raise RuntimeError(
                f"a02_fiar_decomposition_gradients_{_SQ4_YEAR}.csv gives "
                f"{len(_h6d_pub)} rows for the base FIAR model (spec='1_raw', "
                f"outcome='log_fiar_median'); exactly one is needed to state "
                f"this figure's sample and its forward reference.")
        _h6d_n_pub = int(_h6d_pub["n"].iloc[0])
        if len(_h6d) != _h6d_n_pub:
            raise RuntimeError(
                f"sq4_h6_poverty_fiar_relationship would plot {len(_h6d):,} "
                f"tracts, but the base H6 model in "
                f"a02_fiar_decomposition_gradients_{_SQ4_YEAR}.csv is estimated on "
                f"{_h6d_n_pub:,}. The descriptive slide and the decomposition "
                f"slide would be about different populations; re-run "
                f"`python src/12_SQ4_equity.py` rather than relaxing this check.")

        # ---- the bins -------------------------------------------------------
        # Equal COUNT, not equal width: equal-width bins over a right-skewed
        # poverty distribution put a handful of tracts in the top bins and let
        # them swing the picture. 20 is a round number fixed before drawing; the
        # count is asserted rather than silently reduced, because qcut collapsing
        # bins on ties would change the rule the footnote states.
        _H6D_N_BINS = 20
        _h6d_bin = pd.qcut(_h6d["poverty_pct"], _H6D_N_BINS, labels=False,
                           duplicates="drop")
        if int(pd.Series(_h6d_bin).nunique()) != _H6D_N_BINS:
            raise RuntimeError(
                f"{_H6D_N_BINS} equal-count poverty bins collapsed to "
                f"{int(pd.Series(_h6d_bin).nunique())} on ties. The footnote "
                f"states the binning rule; change the rule deliberately rather "
                f"than letting the figure draw a different one.")
        _h6d["fiar_pct"] = 100.0 * _h6d["FIAR_median"].astype(float)
        _h6d_g = (_h6d.groupby(_h6d_bin)
                  .agg(n=("fiar_pct", "size"),
                       pov=("poverty_pct", "median"),
                       fiar=("fiar_pct", "median"),
                       q25=("fiar_pct", lambda _v: _v.quantile(0.25)),
                       q75=("fiar_pct", lambda _v: _v.quantile(0.75)),
                       pov_lo=("poverty_pct", "min"),
                       pov_hi=("poverty_pct", "max"))
                  .sort_index())
        _h6d_x = _h6d_g["pov"].to_numpy(float)
        _h6d_y = _h6d_g["fiar"].to_numpy(float)

        # MONOTONIC OR MERELY TRENDING — the headline is decided by the data, not
        # by the author's memory of it. If a future vintage puts one bin below
        # its neighbour, "rises across" stops being a true sentence about the
        # picture and the neutral headline is used instead.
        _h6d_mono = bool((np.diff(_h6d_y) > 0).all())
        _h6d_title = ("Flood-insurance burden rises across the tract poverty "
                      "distribution" if _h6d_mono else
                      "FIAR varies systematically across the tract poverty "
                      "distribution")

        # The base-model coefficient, READ from the artefact and checked against
        # it at the four decimals the image prints. It is quoted as a forward
        # reference and never drawn as a line; see the header note.
        _h6d_beta = float(_h6d_pub["poverty_coef_per_10pp"].iloc[0])
        _assert_drawn("sq4_h6_poverty_fiar_relationship",
                      "base H6 poverty gradient on log FIAR, per +10 pp",
                      round(_h6d_beta, 4), _h6d_beta, tol=5e-5)

        # ---- draw -----------------------------------------------------------
        # ONE HUE, and the same blue as the next slide's darkest rung, so the two
        # figures read as one argument. The band is that hue at a fraction of the
        # weight; nothing here is identified by colour alone.
        _H6D_DARK, _H6D_BAND = "#12406f", "#cfe1f0"
        _f_h6d, _ax_h6d = plt.subplots(figsize=(12.2, 6.4))
        _ax_h6d.fill_between(_h6d_x, _h6d_g["q25"].to_numpy(float),
                             _h6d_g["q75"].to_numpy(float),
                             color=_H6D_BAND, alpha=0.75, lw=0, zorder=1)
        _ax_h6d.plot(_h6d_x, _h6d_y, color=_H6D_DARK, lw=1.3, alpha=0.85,
                     zorder=3)
        _ax_h6d.plot(_h6d_x, _h6d_y, ls="none", marker="o", ms=9.0,
                     color=_H6D_DARK, markeredgecolor="white",
                     markeredgewidth=1.3, zorder=4)

        # Direct labels on the two ENDS only. Twenty printed values would be a
        # table; the ends are what the sentence in the title is about.
        for _i6d in (0, len(_h6d_x) - 1):
            _ax_h6d.annotate(f"{_h6d_y[_i6d]:.2f}%",
                             (_h6d_x[_i6d], _h6d_y[_i6d]),
                             textcoords="offset points", xytext=(0, 15),
                             ha="center", fontsize=13.0, fontweight="bold",
                             color=_H6D_DARK)
        _ax_h6d.annotate("lowest-poverty bin", (_h6d_x[0], _h6d_y[0]),
                         textcoords="offset points", xytext=(4, -21),
                         ha="left", fontsize=10.0, color=_SQ4P_MUTED)
        # Dropped well below the last marker rather than just under it: at the
        # right-hand end the band is at its widest, and a label placed a line
        # under the point lands exactly on the band's upper edge, where the rule
        # reads as a strikethrough. Inside the band it sits on flat colour.
        _ax_h6d.annotate("highest-poverty bin", (_h6d_x[-1], _h6d_y[-1]),
                         textcoords="offset points", xytext=(-6, -34),
                         ha="right", fontsize=10.0, color=_SQ4P_MUTED)

        # The band, named where it is, so it is never read as an interval.
        _h6d_lab_i = int(len(_h6d_x) * 0.7)
        _ax_h6d.annotate("middle 50% of tracts in each bin",
                         (_h6d_x[_h6d_lab_i],
                          float(_h6d_g["q75"].to_numpy(float)[_h6d_lab_i])),
                         textcoords="offset points", xytext=(0, 11),
                         ha="center", fontsize=10.0, color="#7d8b99")

        # WHAT THIS FIGURE IS, top left, where the panel is empty. Read before
        # the points, which is the order the claim has to be made in.
        _ax_h6d.text(0.015, 0.975, "Descriptive, unadjusted relationship",
                     transform=_ax_h6d.transAxes, ha="left", va="top",
                     fontsize=12.0, fontweight="bold", color=_SQ4P_INK)
        _ax_h6d.text(0.015, 0.912,
                     "Adjusted poverty–FIAR gradient and decomposition "
                     "shown next",
                     transform=_ax_h6d.transAxes, ha="left", va="top",
                     fontsize=10.5, color=_SQ4P_MUTED)
        # The one MODEL number on the image. Boxed, three lines, and the third
        # line says where it comes from — it belongs to the next slide's adjusted
        # regression, not to the points beneath it.
        _ax_h6d.text(0.015, 0.842,
                     f"Base H6 model:\n"
                     f"+10 pp poverty → {_h6d_beta:+.4f} log points in FIAR\n"
                     f"adjusted estimate shown on next slide",
                     transform=_ax_h6d.transAxes, ha="left", va="top",
                     fontsize=10.5, color=_SQ4P_INK, linespacing=1.5,
                     bbox=dict(boxstyle="round,pad=0.55", facecolor="#f4f7fa",
                               edgecolor="#cfd8e0", linewidth=0.8))

        # The axis top sits just above the widest band, so every DRAWN element is
        # inside the frame. Individual tracts run higher; the share that does is
        # stated in the footnote rather than hidden by the choice of limits.
        _h6d_ytop = float(_h6d_g["q75"].max()) * 1.10
        _h6d_above = float((_h6d["fiar_pct"] > _h6d_ytop).mean())
        _h6d_xpad = 0.05 * (float(_h6d_x.max()) - float(_h6d_x.min()))
        _ax_h6d.set_xlim(float(_h6d_x.min()) - _h6d_xpad,
                         float(_h6d_x.max()) + _h6d_xpad)
        _ax_h6d.set_ylim(0.0, _h6d_ytop)
        _ax_h6d.set_xlabel("Tract poverty rate (%)", fontsize=12.0,
                           color=_SQ4P_INK, labelpad=8)
        _ax_h6d.set_ylabel("FIAR (% of median household income)", fontsize=12.0,
                           color=_SQ4P_INK, labelpad=8)
        _ax_h6d.xaxis.set_major_formatter(
            mticker.FuncFormatter(lambda _v, _: f"{_v:.0f}%"))
        _ax_h6d.yaxis.set_major_formatter(
            mticker.FuncFormatter(lambda _v, _: f"{_v:.1f}%"))
        _ax_h6d.tick_params(axis="both", labelsize=11.0, colors=_SQ4P_MUTED)
        _ax_h6d.grid(axis="y", color=_SQ4P_GRID, lw=0.6, zorder=0)
        _ax_h6d.spines[["top", "right"]].set_visible(False)
        _ax_h6d.spines[["left", "bottom"]].set_color("#d5d9de")

        _f_h6d.suptitle(_h6d_title, fontsize=STYLE_TITLE, fontweight="bold",
                        y=1.035)
        _f_h6d.text(
            0.5, 0.972,
            f"{_SQ4_YEAR} census tracts · FIAR = median premium / median "
            f"household income · descriptive, unadjusted relationship",
            ha="center", va="top", fontsize=10.5, color="#4a545d")
        _f_h6d.text(
            0.5, -0.075,
            f"n = {len(_h6d):,} census tracts — the base H6 estimation "
            f"sample: the {_SQ4_YEAR} FIAR panel ({_h6d_info['n_fiar_panel']:,} "
            f"tracts) joined to ACS poverty and the base controls. Poverty rate "
            f"= 100 × below_poverty / poverty_total (ACS B17001).\n"
            f"{_H6D_N_BINS} equal-count bins of the tract poverty rate "
            f"({int(_h6d_g['n'].min()):,}–{int(_h6d_g['n'].max()):,} tracts "
            f"per bin); each point is the WITHIN-BIN MEDIAN of both variables, "
            f"the band the within-bin interquartile range of FIAR. The "
            f"connecting line guides the eye only.\n"
            f"No curve is fitted and no tract is dropped; "
            f"{100.0 * _h6d_above:.1f}% of tracts have a FIAR above the top of "
            f"this axis, and no plotted point or band is clipped. Tract-level "
            f"association — not a statement about any individual household, "
            f"and not causal.",
            ha="center", va="top", fontsize=9.0, color=_SQ4P_MUTED,
            linespacing=1.55)

        _p_h6d = fig_path("sq4_h6_poverty_fiar_relationship.png")
        _f_h6d.savefig(_p_h6d, dpi=150, bbox_inches="tight")
        plt.close(_f_h6d)
        print(f"Saved: {_p_h6d}")
        print(f"  sample: {len(_h6d):,} tracts (base H6 model n = "
              f"{_h6d_n_pub:,}); FIAR panel = {_h6d_info['n_fiar_panel']:,}")
        print(f"  binning: {_H6D_N_BINS} equal-count poverty bins, within-bin "
              f"median on both axes "
              f"({int(_h6d_g['n'].min()):,}–{int(_h6d_g['n'].max()):,} "
              f"tracts per bin)")
        print(f"  poverty {_h6d['poverty_pct'].min():.2f}%–"
              f"{_h6d['poverty_pct'].max():.2f}%  (bin medians "
              f"{_h6d_x.min():.2f}%–{_h6d_x.max():.2f}%)")
        print(f"  FIAR    {_h6d['fiar_pct'].min():.3f}%–"
              f"{_h6d['fiar_pct'].max():.3f}%  (bin medians "
              f"{_h6d_y.min():.3f}%–{_h6d_y.max():.3f}%)")
        print(f"  bin medians strictly increasing: {_h6d_mono} "
              f"(headline: {_h6d_title!r})")
        print(f"  tracts above the drawn axis top ({_h6d_ytop:.2f}%): "
              f"{100.0 * _h6d_above:.1f}%")
        print(f"  forward reference (artefact, not drawn as a line): base H6 "
              f"+10 pp poverty -> {_h6d_beta:+.4f} log points in FIAR")


    # %%
    # =============================================================
    # FIGURE: SQ4 — H6 poverty gradients on premium, income and FIAR
    # =============================================================
    # THE QUESTION. Poorer tracts: do they pay MORE, or does the burden ratio rise
    # because incomes fall faster than premiums? H6 answers it by running the same
    # poverty gradient on all three quantities off ONE panel, so the three answers
    # are arithmetically tied to each other.
    #
    # THE LADDER IS THE FIGURE. 12_SQ4_equity's H6_PRIMARY_SPEC_IDS is a NESTED
    # ladder — raw, + flood risk, + coverage per policy — with no headline rung;
    # the preregistered A3 expectations are written about movement ALONG it
    # (attenuation toward zero as risk and then coverage are controlled). Drawing
    # one rung would answer a question the design does not ask, so all three are
    # drawn and the attenuation is the thing on the slide. The R3 vintage row
    # (2s_risk_2023) is a SIBLING of rung 2, not a fourth rung, and is excluded
    # here exactly as H6_PRIMARY_SPEC_IDS excludes it — selected by the artefact's
    # OWN spec_label prefix rather than by a name typed here.
    #
    # NO INTERVALS, BY DECISION (author, 2026-08-09). a02_fiar_decomposition_
    # gradients carries se_cluster and NO ci columns; no SQ4 artefact anywhere
    # publishes a CI for these coefficients. Drawing +/-1.96*se would put a number
    # on the slide that exists in no artefact, so the points are drawn bare and
    # the footnote states the clustering and the sample instead. A figure that
    # shows no interval is honest about precision; one that invents an interval
    # is not.
    #
    # LOG POINTS, NOT PERCENT. The artefact stores poverty_coef_per_10pp in log
    # units. 100*(exp(b)-1) would be a nicer slide number and a NONLINEAR
    # transform of a published estimate, so it is not drawn; the axis says log
    # points and means it.
    #
    # THREE PANELS, THREE SCALES. The income gradient is an order of magnitude
    # larger than the premium gradient. One shared axis would flatten the premium
    # panel into a dot on the zero line, and a second y-axis is never the answer,
    # so each outcome gets its own panel and its own x range with a zero line in
    # each.
    _h6p = _sq4_appendix_read(
        f"a02_fiar_decomposition_gradients_{_SQ4_YEAR}.csv",
        "SQ4 P1 (FIAR decomposition, appendix)")
    _h6p_id = _sq4_appendix_read(
        f"a03_fiar_decomposition_identity_{_SQ4_YEAR}.csv",
        "SQ4 P1 (FIAR decomposition, appendix)")
    if _h6p is None or _h6p_id is None or _h6p.empty:
        print("  Skipped sq4_h6_premium_income_fiar_gradient: no H6 rows.")
    else:
        # The ladder, read off the artefact: primary rungs are the specs whose own
        # label does not open with "sensitivity:". File order IS ladder order.
        _h6p_lad = [s for s in _h6p["spec"].drop_duplicates().tolist()
                    if not str(_h6p.loc[_h6p["spec"] == s, "spec_label"].iloc[0])
                    .strip().lower().startswith("sensitivity")]
        # Display names for the rungs. Keyed on the spec id so a RENAMED rung
        # fails here loudly instead of arriving on a slide under a label that no
        # longer describes it.
        _H6P_RUNG = {"1_raw": "Base\n(poverty + controls + state FE)",
                     "2_risk": "+ flood risk\n(SFHA, pre-FIRM, NRI EAL)",
                     "3_coverage": "+ coverage per policy"}
        if [s for s in _h6p_lad if s not in _H6P_RUNG]:
            raise RuntimeError(
                f"sq4_h6_premium_income_fiar_gradient knows display names for "
                f"{sorted(_H6P_RUNG)} but the artefact's primary ladder is "
                f"{_h6p_lad}. A specification was renamed or added: decide what "
                f"the new rung is called on a slide, do not let it draw unlabelled.")
        if len(_h6p_lad) != 3:
            raise RuntimeError(
                f"the H6 primary ladder has {len(_h6p_lad)} rungs ({_h6p_lad}); "
                f"this figure is laid out for the preregistered three.")

        # Outcomes: the three PRIMARY ones. log_mean_premium carries
        # role='sensitivity' in the artefact and is excluded by that, not by name.
        # SINGLE-LINE panel titles. A two-line title on the third panel
        # grows upward into the subtitle band and collides with it; the
        # axis label and the footnote carry what the extra line said.
        _H6P_OUT = (("log_median_premium", "Median premium"),
                    ("log_median_hh_income", "Median household income"),
                    ("log_fiar_median", "FIAR (premium / income)"))
        _h6p_prim = _h6p[_h6p["role"].astype(str).str.strip().str.lower() == "primary"]
        for _o6, _ in _H6P_OUT:
            if _o6 not in set(_h6p_prim["outcome"]):
                raise RuntimeError(
                    f"{_o6!r} is not a primary H6 outcome in "
                    f"a02_fiar_decomposition_gradients_{_SQ4_YEAR}.csv; this figure "
                    f"draws the three the mechanism block is built on.")

        def _h6p_val(spec: str, outcome: str) -> float:
            hit = _h6p_prim[(_h6p_prim["spec"] == spec)
                            & (_h6p_prim["outcome"] == outcome)]
            if len(hit) != 1:
                raise RuntimeError(
                    f"a02_fiar_decomposition_gradients_{_SQ4_YEAR}.csv gives "
                    f"{len(hit)} rows for spec={spec!r}, outcome={outcome!r}; "
                    f"exactly one is needed to place one marker.")
            return float(hit["poverty_coef_per_10pp"].iloc[0])

        # ANNOTATION ASSERT. beta_FIAR = beta_premium - beta_income holds by
        # construction (all three logs come from one file, OLS is linear), and
        # 12_SQ4_equity verifies it numerically per specification. Re-checking it
        # on the values THIS FIGURE PLACES is what makes the footnote's claim a
        # statement about the picture rather than about a file the reader cannot
        # see. Tolerance 1e-9: the diagnostic's own gaps are ~1e-14.
        for _s6 in _h6p_lad:
            _assert_drawn(
                "sq4_h6_premium_income_fiar_gradient",
                f"identity beta_FIAR = beta_premium - beta_income ({_s6})",
                _h6p_val(_s6, "log_median_premium")
                - _h6p_val(_s6, "log_median_hh_income"),
                _h6p_val(_s6, "log_fiar_median"), tol=1e-9)

        # The published diagnostic's own worst gap, quoted in the footnote. Read,
        # never recomputed — the point of the note is that 12 checked it.
        _h6p_gap = float(_h6p_id["max_abs_identity_gap"].abs().max())

        # ONE HUE, LIGHT -> DARK, because the rungs are ORDERED. A categorical
        # palette here would say the three specifications are three unrelated
        # things; they are one specification with controls added.
        _H6P_COL = ("#7fb0d6", "#3d7ab0", "#12406f")

        _f_h6p, _ax_h6p = plt.subplots(1, 3, figsize=(14.6, 5.0))
        for _j6, (_out6, _lbl6) in enumerate(_H6P_OUT):
            _a6 = _ax_h6p[_j6]
            _vals6 = [_h6p_val(_s6, _out6) for _s6 in _h6p_lad]
            _ys6 = list(range(len(_h6p_lad) - 1, -1, -1))   # first rung on top
            _a6.axvline(0.0, color=_SQ4P_ZERO, lw=1.4, zorder=2)
            for _y6, _v6, _c6 in zip(_ys6, _vals6, _H6P_COL):
                _a6.plot([0.0, _v6], [_y6, _y6], color=_c6, lw=2.0, alpha=0.55,
                         zorder=3, solid_capstyle="butt")
                _a6.plot([_v6], [_y6], marker="o", ms=13.0, color=_c6,
                         markeredgecolor="white", markeredgewidth=1.4, zorder=4)
                # Value labels sit on the far side of the marker from zero, so
                # they never land on the connector or on the zero rule.
                _a6.annotate(_sq4p_minus(f"{_v6:+.4f}"), (_v6, _y6),
                             textcoords="offset points",
                             xytext=(0, 17), ha="center",
                             fontsize=12.0, fontweight="bold", color=_c6)
            _pad6 = max(0.10 * max(abs(min(_vals6)), abs(max(_vals6))), 1e-4)
            _lo6, _hi6 = min(_vals6 + [0.0]), max(_vals6 + [0.0])
            _a6.set_xlim(_lo6 - 3.2 * _pad6, _hi6 + 3.2 * _pad6)
            _a6.set_ylim(-0.75, len(_h6p_lad) - 0.15)
            _a6.set_title(_lbl6, fontsize=12.5, fontweight="bold",
                          color=_SQ4P_INK, pad=13)
            _a6.set_yticks(_ys6)
            _a6.set_yticklabels([_H6P_RUNG[_s6] for _s6 in _h6p_lad]
                                if _j6 == 0 else [], fontsize=10.0,
                                color=_SQ4P_INK)
            _a6.tick_params(axis="y", length=0)
            _a6.tick_params(axis="x", labelsize=9.5, colors=_SQ4P_MUTED)
            _a6.xaxis.set_major_locator(mticker.MaxNLocator(nbins=4))
            _a6.xaxis.set_major_formatter(
                mticker.FuncFormatter(lambda v, _: _sq4p_minus(f"{v:+.2f}")))
            _a6.grid(axis="x", color=_SQ4P_GRID, lw=0.6, zorder=0)
            _a6.spines[["top", "right", "left"]].set_visible(False)
            _a6.spines["bottom"].set_color("#d5d9de")

        _f_h6p.suptitle(
            "Higher-poverty tracts pay slightly less, but earn far less — "
            "so their insurance burden is higher",
            fontsize=STYLE_TITLE, fontweight="bold", y=1.10)
        _f_h6p.text(
            0.5, 1.035,
            f"Difference per +10 percentage points of tract poverty, {_SQ4_YEAR} "
            f"· three nested specifications · descriptive / associational",
            ha="center", va="top", fontsize=10.5, color="#4a545d")
        _f_h6p.supxlabel(
            "Difference in log outcome per +10 pp poverty rate (log points)",
            fontsize=10.5, color=_SQ4P_MUTED, y=-0.055)
        # Wrapped: one 2,900-pixel line is a paragraph pretending to be a
        # caption, and the eye loses the line before it reaches the end.
        _f_h6p.text(
            0.5, -0.145,
            _sq4p_minus(
                f"beta_FIAR = beta_premium - beta_income by construction, and is "
                f"verified numerically in the canonical diagnostic\n"
                f"(a03_fiar_decomposition_identity_{_SQ4_YEAR}.csv, max |gap| = "
                f"{_h6p_gap:.1e}). County-clustered OLS with state fixed "
                f"effects. No confidence intervals are published for these\n"
                f"coefficients, so none are drawn. Associational, not causal."),
            ha="center", va="top", fontsize=9.0, color=_SQ4P_MUTED,
            linespacing=1.55)

        _p_h6p = fig_path("sq4_h6_premium_income_fiar_gradient.png")
        _f_h6p.savefig(_p_h6p, dpi=150, bbox_inches="tight")
        plt.close(_f_h6p)
        print(f"Saved: {_p_h6p}")
        for _s6 in _h6p_lad:
            _n6 = int(_h6p_prim[_h6p_prim["spec"] == _s6]["n"].iloc[0])
            _nc6 = int(_h6p_prim[_h6p_prim["spec"] == _s6]["n_counties"].iloc[0])
            print(f"  {_s6:<12} premium={_h6p_val(_s6, 'log_median_premium'):+.6f}  "
                  f"income={_h6p_val(_s6, 'log_median_hh_income'):+.6f}  "
                  f"FIAR={_h6p_val(_s6, 'log_fiar_median'):+.6f}  "
                  f"n={_n6:,}  counties={_nc6:,}")
        print(f"  identity max |gap| (canonical diagnostic) = {_h6p_gap:.3e}")


    # %%
    # =============================================================
    # FIGURE: SQ4 — H6 FIAR gradient in percent (presentation)
    # =============================================================
    # THE SAME RESULT, IN THE UNIT A ROOM CAN HEAR. The analytical figure above
    # draws all three H6 outcomes in LOG POINTS, because log points are what the
    # identity beta_FIAR = beta_premium - beta_income is additive in and the
    # decomposition is the point of that figure. Log points are also a unit no
    # audience converts in its head. This figure drops the decomposition, keeps
    # the FIAR panel alone, and states it as a percent difference.
    #
    # DISPLAY TRANSFORM, NOT AN ESTIMATE. 100 * (exp(b) - 1) is applied to the
    # PUBLISHED coefficient at the moment of drawing. Nothing is refitted,
    # resampled or re-derived: the estimate is the artefact's, and this cell
    # changes only how it is written down. It is a nonlinear transform, which is
    # exactly why the analytical figure does NOT use it — a nonlinear function of
    # a point estimate cannot be carried back into the additive identity, and it
    # is not the quantity any interval or test in this project is about. Keeping
    # the two figures separate is what lets the slide be readable without the
    # thesis figure becoming wrong.
    #
    # WHY NO INTERVALS, AGAIN. a02_fiar_decomposition_gradients carries se_cluster
    # and no ci columns, so the analytical figure draws bare points. Transforming
    # +/-1.96*se through exp() here would manufacture an interval in a unit no
    # artefact publishes, twice over. Bare marks, and the footnote says why.
    #
    # THE LADDER STAYS WHOLE. All three preregistered rungs are drawn, chosen by
    # the artefact's OWN spec_label exactly as the analytical figure chooses
    # them, so the R3 vintage sibling stays out without being named here. A slide
    # showing only the base rung would be the more comfortable slide and would
    # hide the attenuation the A3 expectations are written about.
    #
    # TIED BACK TO THE SOURCE. Two asserts run before anything is drawn: the
    # coefficient this figure transforms is checked against the canonical
    # identity diagnostic's own beta_fiar for the same rung, and each displayed
    # percentage is checked against the transform of that coefficient at the one
    # decimal the label shows. So the transformed slide provably rests on the
    # same rows the analytical figure and the identity check rest on.
    _h6f = _sq4_appendix_read(
        f"a02_fiar_decomposition_gradients_{_SQ4_YEAR}.csv",
        "SQ4 P2 (FIAR gradient in percent, appendix)")
    _h6f_id = _sq4_appendix_read(
        f"a03_fiar_decomposition_identity_{_SQ4_YEAR}.csv",
        "SQ4 P2 (FIAR gradient in percent, appendix)")
    if _h6f is None or _h6f_id is None or _h6f.empty:
        print("  Skipped sq4_h6_fiar_gradient_presentation: no H6 rows.")
    else:
        # The primary ladder, read off the artefact: rungs whose own label does
        # not open with "sensitivity". File order IS ladder order. Same rule as
        # the analytical figure, so the two cannot come to disagree about which
        # specifications are the preregistered three.
        _h6f_lad = [_s for _s in _h6f["spec"].drop_duplicates().tolist()
                    if not str(_h6f.loc[_h6f["spec"] == _s, "spec_label"].iloc[0])
                    .strip().lower().startswith("sensitivity")]
        if len(_h6f_lad) != 3:
            raise RuntimeError(
                f"the H6 primary ladder has {len(_h6f_lad)} rungs ({_h6f_lad}); "
                f"this slide is laid out for the preregistered three.")
        # SHORT display names — a slide, not a table. Deliberately terser than
        # the analytical figure's two-line rung labels, which is why the map is
        # its own and not shared: they are different display decisions about the
        # same specifications. Keyed on the spec id, so a RENAMED rung fails here
        # loudly rather than reaching a slide under a stale label.
        _H6F_RUNG = {"1_raw": "Base",
                     "2_risk": "+ flood risk",
                     "3_coverage": "+ coverage per policy"}
        if [_s for _s in _h6f_lad if _s not in _H6F_RUNG]:
            raise RuntimeError(
                f"sq4_h6_fiar_gradient_presentation knows short names for "
                f"{sorted(_H6F_RUNG)} but the artefact's primary ladder is "
                f"{_h6f_lad}. A specification was renamed or added: decide what "
                f"it is called on a slide, do not let it draw unlabelled.")

        # ONE OUTCOME. This figure is the FIAR result alone; premium and income
        # live on the analytical figure. Selected by the artefact's own outcome
        # name and role, never by row position.
        _H6F_OUTCOME = "log_fiar_median"
        _h6f_rows = []
        for _sf in _h6f_lad:
            _hit = _h6f[(_h6f["spec"].astype(str) == _sf)
                        & (_h6f["outcome"].astype(str) == _H6F_OUTCOME)
                        & (_h6f["role"].astype(str).str.strip().str.lower()
                           == "primary")]
            if len(_hit) != 1:
                raise RuntimeError(
                    f"a02_fiar_decomposition_gradients_{_SQ4_YEAR}.csv gives "
                    f"{len(_hit)} primary rows for spec={_sf!r}, "
                    f"outcome={_H6F_OUTCOME!r}; exactly one is needed to place "
                    f"one mark.")
            _r_f = _hit.iloc[0]

            # HOOK BACK TO THE IDENTITY DIAGNOSTIC. The coefficient about to be
            # transformed must be the same beta_fiar the canonical diagnostic
            # verified the premium/income identity on. Checked per rung, at
            # full precision, before any transform is applied — so "this slide
            # is the same result in another unit" is a checked statement rather
            # than a claim in a comment.
            _id_f = _h6f_id[_h6f_id["spec"].astype(str) == _sf]
            if len(_id_f) != 1:
                raise RuntimeError(
                    f"a03_fiar_decomposition_identity_{_SQ4_YEAR}.csv gives "
                    f"{len(_id_f)} rows for spec={_sf!r}; the transformed slide "
                    f"cannot be tied back to the identity check without it.")
            _assert_drawn(
                "sq4_h6_fiar_gradient_presentation",
                f"beta_FIAR ({_sf}) matches the canonical identity diagnostic",
                float(_r_f["poverty_coef_per_pp"]),
                float(_id_f["beta_fiar"].iloc[0]), tol=1e-12)

            _b10_f = float(_r_f["poverty_coef_per_10pp"])
            _pct_f = 100.0 * (np.exp(_b10_f) - 1.0)
            # The label is the drawn number, so it is checked against the
            # transform at the precision it shows.
            _assert_drawn(
                "sq4_h6_fiar_gradient_presentation",
                f"percent difference in FIAR ({_sf})",
                round(_pct_f, 1), 100.0 * (np.exp(_b10_f) - 1.0), tol=5e-2)
            _h6f_rows.append({"spec": _sf, "label": _H6F_RUNG[_sf],
                              "beta10": _b10_f, "pct": _pct_f,
                              "n": int(_r_f["n"]),
                              "n_counties": int(_r_f["n_counties"])})

        # The diagnostic's own worst gap, quoted in the footnote. Read, never
        # recomputed — the note's point is that 12_SQ4_equity checked it.
        _h6f_gap = float(_h6f_id["max_abs_identity_gap"].abs().max())

        # ---- draw -----------------------------------------------------------
        # ONE HUE, LIGHT -> DARK, the same three tints the analytical figure uses
        # for the same three rungs, so a reader moving between the two slides
        # keeps the mapping. The rungs are ORDERED; a categorical palette would
        # say they are three unrelated specifications.
        _H6F_COL = ("#7fb0d6", "#3d7ab0", "#12406f")
        _f_h6f, _ax_h6f = plt.subplots(figsize=(11.8, 4.9))
        _ys_f = list(range(len(_h6f_rows) - 1, -1, -1))     # first rung on top
        _ax_h6f.axvline(0.0, color=_SQ4P_ZERO, lw=1.4, zorder=2)
        for _y_f, _row_f, _c_f in zip(_ys_f, _h6f_rows, _H6F_COL):
            _ax_h6f.plot([0.0, _row_f["pct"]], [_y_f, _y_f], color=_c_f, lw=3.4,
                         alpha=0.55, zorder=3, solid_capstyle="butt")
            _ax_h6f.plot([_row_f["pct"]], [_y_f], marker="o", ms=16.0,
                         color=_c_f, markeredgecolor="white", markeredgewidth=1.6,
                         zorder=4)
            # Value to the RIGHT of the marker, never on the stem: at slide size
            # a label centred over a lollipop head sits on the row above it.
            _ax_h6f.annotate(_sq4p_minus(f"{_row_f['pct']:+.1f}%"),
                             (_row_f["pct"], _y_f), textcoords="offset points",
                             xytext=(16, 5), ha="left", va="center",
                             fontsize=17.0, fontweight="bold", color=_c_f)
            # The sample beside its own mark, because the rungs do not share one
            # n and a single footnote figure would be wrong for two of the three.
            _ax_h6f.annotate(f"n = {_row_f['n']:,} tracts",
                             (_row_f["pct"], _y_f), textcoords="offset points",
                             xytext=(17, -13), ha="left", va="center",
                             fontsize=9.5, color=_SQ4P_MUTED)

        _h6f_max = max(_r["pct"] for _r in _h6f_rows)
        # Head-room for the value label and the n beneath it, in DATA units.
        _ax_h6f.set_xlim(0.0, _h6f_max * 1.42)
        _ax_h6f.set_ylim(-0.62, len(_h6f_rows) - 0.38)
        _ax_h6f.set_yticks(_ys_f)
        _ax_h6f.set_yticklabels([_r["label"] for _r in _h6f_rows],
                                fontsize=13.0, color=_SQ4P_INK)
        _ax_h6f.tick_params(axis="y", length=0)
        _ax_h6f.tick_params(axis="x", labelsize=10.5, colors=_SQ4P_MUTED)
        _ax_h6f.xaxis.set_major_locator(mticker.MaxNLocator(nbins=6))
        _ax_h6f.xaxis.set_major_formatter(
            mticker.FuncFormatter(lambda _v, _: _sq4p_minus(f"{_v:.0f}%")))
        _ax_h6f.set_xlabel(
            "Percent difference in FIAR per +10 percentage points of tract "
            "poverty", fontsize=12.0, color=_SQ4P_INK, labelpad=10)
        _ax_h6f.grid(axis="x", color=_SQ4P_GRID, lw=0.6, zorder=0)
        _ax_h6f.spines[["top", "right", "left"]].set_visible(False)
        _ax_h6f.spines["bottom"].set_color("#d5d9de")

        _f_h6f.suptitle(
            "Higher-poverty tracts have a higher flood-insurance burden",
            fontsize=STYLE_TITLE, fontweight="bold", y=1.075)
        _f_h6f.text(
            0.5, 1.005,
            f"{_SQ4_YEAR} census tracts · FIAR = median premium / median "
            f"household income · three nested H6 specifications · "
            f"associational, not causal",
            ha="center", va="top", fontsize=10.5, color="#4a545d")
        # NOT wrapped in _sq4p_minus. That helper replaces EVERY hyphen, which
        # is right for a string that is only a number and wrong for a sentence:
        # "log-model" and "County-clustered" come back with a minus sign inside
        # the word. The real minus signs this note does need are the two
        # arithmetic ones and the exponent, so those are written in directly and
        # the word hyphens are left alone.
        _f_h6f.text(
            0.5, -0.155,
            f"Presentation unit only: the published log-model coefficients are "
            f"shown as percent differences via 100 × (exp(beta) − 1). The "
            f"estimation is unchanged, and the full\n"
            f"premium / income decomposition behind this ratio is on the "
            f"analytical H6 figure (beta_FIAR = beta_premium − beta_income; "
            f"canonical diagnostic max |gap| = "
            f"{_sq4p_minus(format(_h6f_gap, '.1e'))}).\n"
            f"County-clustered OLS with state fixed effects. No confidence "
            f"intervals are published for these coefficients, so none are drawn "
            f"or transformed.",
            ha="center", va="top", fontsize=9.0, color=_SQ4P_MUTED,
            linespacing=1.55)

        _p_h6f = fig_path("sq4_h6_fiar_gradient_presentation.png")
        _f_h6f.savefig(_p_h6f, dpi=150, bbox_inches="tight")
        plt.close(_f_h6f)
        print(f"Saved: {_p_h6f}")
        print(f"  outcome drawn: {_H6F_OUTCOME} only "
              f"({len(_h6f_rows)} specification rows)")
        for _row_f in _h6f_rows:
            print(f"  {_row_f['spec']:<12} {_row_f['label']:<22} "
                  f"beta/+10pp={_row_f['beta10']:+.6f} log points  ->  "
                  f"{_row_f['pct']:+.4f}%  (label {_row_f['pct']:+.1f}%)  "
                  f"n={_row_f['n']:,}  counties={_row_f['n_counties']:,}")
        print(f"  identity max |gap| (canonical diagnostic) = {_h6f_gap:.3e}")


    # %%
    # =============================================================
    # FIGURE: SQ4 — H7a households above the reference vs tract classification
    # =============================================================
    # SQ4's ONE confirmatory test, on one slide. Two shares of the SAME
    # households, under the same weights and the same fixed reference, differing
    # only in the UNIT the classification is applied to: the household, or the
    # whole tract via its median FIAR.
    #
    # THE PRIMARY ROW ONLY. 03_h7a_confirmatory also carries the Step-E
    # mean-premium / policy-weight sensitivity, which is explicitly
    # non-confirmatory and has no interval and no p (12 calls it with boot=False).
    # A slide that put both rows on one axis would invite the reader to compare a
    # confirmatory estimate with a measurement-choice variant as if they were two
    # findings. Selected on row == "primary", asserted unique, and the artefact's
    # own role string is checked to still say confirmatory.
    #
    # THE REFERENCE IS EMPIRICAL AND RELATIVE. b = the national {year}
    # policy-weighted median FIAR — where the typical insured policy's tract sits
    # in the national burden distribution. It is NOT an affordability threshold
    # and nothing on this image may call it one: no "burden line", no shaded
    # "unaffordable" region, no target. The value is read from the artefact's own
    # reference_fiar_pct and CROSS-CHECKED against the SQ1 table the artefact
    # names as its source, so the number on the slide is provably the published
    # SQ1 quantity rather than a copy that stopped tracking it.
    #
    # THE ZOOM IS THE POINT, AND IS DECLARED. The two shares differ by under a
    # tenth of a percentage point. Bars from zero would render them identical and
    # the figure would say nothing; a zoomed axis renders the difference and must
    # therefore say, on the image, that it does not start at zero.
    _h7p = _sq4_read(f"03_h7a_confirmatory_{_SQ4_YEAR}.csv",
                     "SQ4 P2 (H7a household vs tract)")
    if _h7p is None or _h7p.empty:
        print("  Skipped sq4_h7a_household_vs_tract_classification: no rows.")
    else:
        _h7p_hit = _h7p[_h7p["row"].astype(str) == "primary"]
        if len(_h7p_hit) != 1:
            raise RuntimeError(
                f"03_h7a_confirmatory_{_SQ4_YEAR}.csv holds {len(_h7p_hit)} rows "
                f"named 'primary'; this figure draws the confirmatory estimate and "
                f"needs exactly one row to draw it from.")
        _r7 = _h7p_hit.iloc[0]
        if not str(_r7["role"]).strip().lower().startswith("confirmatory"):
            raise RuntimeError(
                f"the H7a primary row now carries role={_r7['role']!r}. This "
                f"slide is framed as SQ4's confirmatory test on the image itself; "
                f"the label follows the artefact, never the other way round.")

        # --- the reference, and the proof it is SQ1's ------------------------
        _ref7 = float(_r7["reference_fiar"])
        _ref7_pct = float(_r7["reference_fiar_pct"])
        _ref7_lbl = str(_r7["reference_label"])
        _sq1_7 = pd.read_csv(_require_sq1_primary(
            os.path.join(_SQ1_PRIMARY_DIR, f"02_fiar_distribution_{_SQ4_YEAR}.csv")))
        _sq1_7_hit = _sq1_7[(_sq1_7["year"] == _SQ4_YEAR)
                            & (_sq1_7["weighting"] == "policy_count")
                            & (_sq1_7["statistic"] == "P50")]
        if len(_sq1_7_hit) != 1:
            raise RuntimeError(
                f"02_fiar_distribution_{_SQ4_YEAR}.csv gives {len(_sq1_7_hit)} rows "
                f"for year={_SQ4_YEAR}, weighting='policy_count', statistic='P50'. "
                f"The H7a reference cannot be confirmed against its own source, and "
                f"an unverifiable reference must not be printed as a fact.")
        _assert_drawn("sq4_h7a_household_vs_tract_classification",
                      "H7a reference == SQ1 policy-weighted median FIAR",
                      _ref7, float(_sq1_7_hit.iloc[0]["estimate"]), tol=1e-12)

        _hbs7 = float(_r7["hbs"]) * 100.0
        _tcs7 = float(_r7["tract_classification_share"]) * 100.0
        _d7 = float(_r7["delta"]) * 100.0
        _d7_lo = float(_r7["delta_ci_lo"]) * 100.0
        _d7_hi = float(_r7["delta_ci_hi"]) * 100.0
        _p7 = float(_r7["p_one_sided"])
        _b7 = int(_r7["n_boot_valid"])
        _cn7 = int(_r7["n_counties"])
        _nt7 = int(_r7["n_tracts"])

        # ANNOTATION ASSERT. delta is annotated from the artefact's OWN delta
        # column while the two markers are placed from hbs and
        # tract_classification_share, so a source whose delta disagreed with its
        # own two shares would draw an arrow labelled with a distance it does not
        # span. 0.0005 pp is half the last digit the label prints.
        _assert_drawn("sq4_h7a_household_vs_tract_classification",
                      "delta = HBS - tract classification (pp)",
                      _hbs7 - _tcs7, _d7, tol=0.0005)

        # Two entities, two validated hues (OKLab dE 24.3 normal, >=15.6 under all
        # three CVD simulations). Both are real quantities, so both carry chroma —
        # neither is a neutral reference marker.
        _C7_HH, _C7_TR = "#0f7d75", "#a13670"

        _f_h7p, _ax_h7p = plt.subplots(figsize=(10.4, 5.1))
        _rows7 = (
            (1.0, "Households above\nthe reference", _hbs7, _C7_HH),
            (0.0, "Households in tracts\nclassified above it", _tcs7, _C7_TR),
        )
        for _y7, _l7, _v7, _c7 in _rows7:
            _ax_h7p.plot([_v7], [_y7], marker="o", ms=19.0, color=_c7,
                         markeredgecolor="white", markeredgewidth=1.6, zorder=4)
            _ax_h7p.annotate(f"{_v7:.2f}%", (_v7, _y7), textcoords="offset points",
                             xytext=(0, 22), ha="center", fontsize=14.5,
                             fontweight="bold", color=_c7)

        # --- delta, drawn where it can be measured, ON its own interval ------
        # THE BAND IS THE POINT. delta = HBS - tract share, so HBS could have
        # landed anywhere in tract_share + CI; that interval is in the SAME units
        # as this axis and is therefore drawable on it. Drawn, the band is ~14x
        # the gap it contains and the reader sees in one look what the p-value
        # says in words. Left as text it would be a caption arguing with a
        # picture, and the picture wins that argument every time.
        _gy7 = -0.92
        _ci7_lo_x, _ci7_hi_x = _tcs7 + _d7_lo, _tcs7 + _d7_hi
        _ax_h7p.plot([_ci7_lo_x, _ci7_hi_x], [_gy7, _gy7], color="#cdd2d8",
                     lw=11.0, solid_capstyle="butt", zorder=2)
        for _v7, _y07 in ((_hbs7, 1.0), (_tcs7, 0.0)):
            _ax_h7p.plot([_v7, _v7], [_gy7, _y07], color="#b6bcc4", lw=0.9,
                         ls=(0, (2, 2.6)), zorder=1)
        _ax_h7p.annotate("", xy=(_hbs7, _gy7), xytext=(_tcs7, _gy7),
                         arrowprops=dict(arrowstyle="<->", color=_SQ4P_ZERO,
                                         lw=1.6, shrinkA=0, shrinkB=0))
        _mid7 = 0.5 * (_hbs7 + _tcs7)
        _ax_h7p.annotate(
            _sq4p_minus(f"δ = {_d7:+.2f} pp"),
            (_mid7, _gy7), textcoords="offset points", xytext=(0, 13),
            ha="center", fontsize=12.5, fontweight="bold", color=_SQ4P_INK)
        _ax_h7p.annotate(
            _sq4p_minus(f"95% bootstrap CI for δ  [{_d7_lo:+.2f}, {_d7_hi:+.2f}] pp"
                        f"   ·   one-sided p = {_p7:.3f}"),
            (0.5 * (_ci7_lo_x + _ci7_hi_x), _gy7), textcoords="offset points",
            xytext=(0, -20), ha="center", fontsize=10.0, color=_SQ4P_MUTED)

        _ax_h7p.set_yticks([_r[0] for _r in _rows7])
        _ax_h7p.set_yticklabels([_r[1] for _r in _rows7], fontsize=12.0,
                                color=_SQ4P_INK)
        _ax_h7p.set_ylim(-1.55, 1.95)
        # The band, not the markers, sets the frame: an interval drawn past the
        # edge of its own axis would be an interval the figure hides.
        _lo7 = min(_hbs7, _tcs7, _ci7_lo_x)
        _hi7 = max(_hbs7, _tcs7, _ci7_hi_x)
        _pad7 = max(0.06, 0.14 * (_hi7 - _lo7))
        _ax_h7p.set_xlim(_lo7 - _pad7, _hi7 + _pad7)
        _ax_h7p.set_xlabel("Share of households (axis does not start at zero)",
                           fontsize=10.5, color=_SQ4P_MUTED)
        _ax_h7p.xaxis.set_major_locator(mticker.MaxNLocator(nbins=5))
        _ax_h7p.xaxis.set_major_formatter(
            mticker.FuncFormatter(lambda v, _: f"{v:.2f}%"))
        _ax_h7p.tick_params(axis="x", labelsize=10.0, colors=_SQ4P_MUTED)
        _ax_h7p.tick_params(axis="y", length=0)
        _ax_h7p.grid(axis="x", color=_SQ4P_GRID, lw=0.6, zorder=0)
        _ax_h7p.spines[["top", "right", "left"]].set_visible(False)
        _ax_h7p.spines["bottom"].set_color("#d5d9de")

        _f_h7p.suptitle(
            "Household-level and tract-level classification put nearly the "
            "same share above the reference",
            fontsize=STYLE_TITLE, fontweight="bold", y=1.06)
        _f_h7p.text(
            0.5, 0.985,
            _sq4p_minus(
                f"Reference b = {_ref7_pct:.4f}% — the {_ref7_lbl}. "
                f"An empirical relative reference, not an affordability threshold."),
            ha="center", va="top", fontsize=10.5, color="#4a545d")
        _f_h7p.text(
            0.5, -0.105,
            _sq4p_minus(
                f"A household is above the reference when its tract's median "
                f"premium exceeds b of its own income; a tract is classified\n"
                f"above it when its median FIAR does. Both shares use the same "
                f"B19001 household weights and the same fixed reference.\n"
                f"δ from a county-block bootstrap, B = {_b7:,} draws over "
                f"{_cn7:,} counties, {_nt7:,} tracts; b is held fixed across "
                f"draws.\nVerdict as published: {str(_r7['verdict'])}."),
            ha="center", va="top", fontsize=9.0, color=_SQ4P_MUTED,
            linespacing=1.55)

        _p_h7p = fig_path("sq4_h7a_household_vs_tract_classification.png")
        _f_h7p.savefig(_p_h7p, dpi=150, bbox_inches="tight")
        plt.close(_f_h7p)
        print(f"Saved: {_p_h7p}")
        print(f"  reference b = {_ref7:.9f}  ({_ref7_pct:.6f}%)  [{_ref7_lbl}]")
        print(f"  HBS                        = {float(_r7['hbs']):.6f}  ({_hbs7:.4f}%)")
        print(f"  tract_classification_share = "
              f"{float(_r7['tract_classification_share']):.6f}  ({_tcs7:.4f}%)")
        print(f"  delta = {float(_r7['delta']):+.6f}  ({_d7:+.4f} pp), "
              f"95% CI [{_d7_lo:+.4f}, {_d7_hi:+.4f}] pp, "
              f"one-sided p = {_p7:.6f}, verdict = {_r7['verdict']}")


    # %%
    # =============================================================
    # FIGURE: SQ4 — H8a adjustment margins by income tercile
    # =============================================================
    # The companion slide to sq4_h8c_sfha_income_cer, built to the same grammar
    # so the two sit side by side: bars over the three income terciles, values on
    # the bar ends, a strong zero rule, tercile-coloured tick labels, a two-line
    # footer.
    #
    # DIVERGING, BECAUSE THE TWO COMPONENTS MOVE IN OPPOSITE DIRECTIONS
    # (2026-08-10). Both were drawn upward until now, which is what the canonical
    # columns publish but not what they mean: one takes coverage off the book,
    # the other puts coverage back on. Two upward bars asked the audience to hold
    # that inversion in their head while reading. Below/above zero says it in the
    # geometry, and the offsetting becomes something you see rather than
    # something you are told.
    #
    # THE SIGN FLIP IS A DISPLAY CHOICE AND IS THE ONLY ONE. ext_rate is
    # published POSITIVE and means coverage lost, so it is drawn at -ext_rate;
    # cushion_rate is published positive and means coverage gained, so it is
    # drawn exactly as published. No estimate changes, no sample changes, and the
    # y axis says "change", which is the frame in which those two signs are the
    # correct ones.
    #
    # THE NET MARKER IS A PUBLISHED QUANTITY, NOT A THIRD ESTIMATE. It is
    # -(total_coverage_change / baseline_coverage), both columns of the same
    # canonical row, and the factory's own identity (total = extensive +
    # intensive) makes it equal to the sum of the two bars. That equality is
    # ASSERTED per tercile before anything is drawn, so the dot is a checked
    # restatement of the bars above and below it rather than a new number.
    #
    # PLAIN WORDS, NOT THE VOCABULARY OF THE DECOMPOSITION. The bars say
    # "coverage lost from fewer policies" and "coverage cushion from higher
    # coverage per policy". COVERAGE PER POLICY, never "surviving policies": the
    # arithmetic compares each year's aggregate average coverage per policy, it
    # does not follow the same policies across the two years, and the label must
    # not claim that it does.
    #
    # NOTHING IS RECOMPUTED, AND STALENESS IS CHECKED. 12_SQ4_equity RENDERS H8a
    # from the frozen factory file (dyn_decomposition_tercile_national.csv) and
    # recomputes nothing; this figure reads 12's published tables and then checks
    # every value it is about to draw against that same upstream file. If the
    # published tables have fallen behind the factory the figure raises instead
    # of drawing stale numbers next to a current H8c.
    _h8a = _sq4_read(f"04_h8a_decomposition_by_tercile_{_SQ4_YEAR}.csv",
                     "SQ4 P4 (H8a coverage adjustment)")
    _h8a_rg = _sq4_read(f"04_h8a_rate_gaps_post_hoc_{_SQ4_YEAR}.csv",
                        "SQ4 P4 (H8a coverage adjustment)")
    _h8a_src = os.path.join(_PROC_DIR, "dyn_decomposition_tercile_national.csv")
    _H8A_BASE_YEAR = _SQ4_YEAR - 1          # the panel's y0; the rates' denominator
    if _h8a is None or _h8a_rg is None or _h8a.empty:
        print("  Skipped sq4_h8a_adjustment_by_income_tercile: no H8a rows.")
    elif not os.path.exists(_h8a_src):
        print(f"  Skipped sq4_h8a_adjustment_by_income_tercile: missing "
              f"{os.path.basename(_h8a_src)} — the upstream factory artefact "
              f"H8a is rendered from, needed to verify the tables are current.")
    else:
        _h8a_fac = pd.read_csv(_h8a_src)

        # x axis = the income gradient, so 'ALL' and 'unknown' are not points on
        # it and are excluded — the same rule the H8c figure applies.
        _H8A_TERC = ("low", "medium", "high")
        # (column, display sign, two-line bar label, bar colour, label size).
        # The sign is the DISPLAY orientation described in the header note; the
        # values themselves are the published ones. The cushion is the finding
        # and carries the saturated hue and the larger label.
        _H8A_MARGINS = (
            ("ext_rate", -1.0, "Coverage lost\nfrom fewer policies",
             "#b08974", 11.5),
            ("cushion_rate", +1.0,
             "Coverage cushion from\nhigher coverage per policy",
             "#1b7f79", 13.0),
        )

        _h8a_g = _h8a[(_h8a["row_kind"].astype(str) == "group_decomposition")
                      & (_h8a["group"].astype(str).isin(_H8A_TERC))]
        if len(_h8a_g) != len(_H8A_TERC):
            raise RuntimeError(
                f"04_h8a_decomposition_by_tercile_{_SQ4_YEAR}.csv holds "
                f"{len(_h8a_g)} of the three income-tercile rows this figure "
                f"draws. A partial grid would show absence as a value.")

        def _h8a_row(terc: str):
            hit = _h8a_g[_h8a_g["group"].astype(str) == terc]
            if len(hit) != 1:
                raise RuntimeError(
                    f"{len(hit)} rows for group={terc!r}; exactly one is needed "
                    f"per bar pair.")
            return hit.iloc[0]

        # STALENESS GUARD + THE NET IDENTITY, both before anything is drawn.
        # Every published number this figure touches is checked against the
        # factory file 12_SQ4_equity rendered it from; then the net marker is
        # checked to equal the sum of the two bars it will sit between.
        _h8a_net = {}
        for _t8 in _H8A_TERC:
            _fac_hit = _h8a_fac[
                (_h8a_fac["row_kind"].astype(str) == "group_decomposition")
                & (_h8a_fac["group"].astype(str) == _t8)]
            if len(_fac_hit) != 1:
                raise RuntimeError(
                    f"{os.path.basename(_h8a_src)} holds {len(_fac_hit)} rows "
                    f"for group={_t8!r}; the published H8a table cannot be "
                    f"checked against its own upstream source.")
            for _c8 in ("ext_rate", "cushion_rate", "total_coverage_change",
                        "baseline_coverage"):
                _assert_drawn(
                    "sq4_h8a_adjustment_by_income_tercile",
                    f"{_c8} ({_t8}) is current against "
                    f"{os.path.basename(_h8a_src)}",
                    float(_h8a_row(_t8)[_c8]),
                    float(_fac_hit[_c8].iloc[0]), tol=1e-12)
            _r8 = _h8a_row(_t8)
            # The net as PUBLISHED: total_coverage_change is a coverage DECLINE,
            # so the change on this figure's axis is its negative.
            _net8 = -float(_r8["total_coverage_change"]) / float(
                _r8["baseline_coverage"])
            _assert_drawn(
                "sq4_h8a_adjustment_by_income_tercile",
                f"net marker ({_t8}) equals the two bars it sits between",
                (-float(_r8["ext_rate"])) + float(_r8["cushion_rate"]),
                _net8, tol=1e-12)
            _h8a_net[_t8] = _net8 * 100.0

        # The post-hoc low-minus-high CUSHION gap, selected by the statistic
        # string the factory wrote rather than by row position. Only this gap
        # reaches the image; the loss gap is read, verified and logged.
        def _h8a_gap(stat: str):
            hit = _h8a_rg[_h8a_rg["statistic"].astype(str) == stat]
            if len(hit) != 1:
                raise RuntimeError(
                    f"04_h8a_rate_gaps_post_hoc_{_SQ4_YEAR}.csv gives "
                    f"{len(hit)} rows for statistic={stat!r}; exactly one is "
                    f"needed.")
            fac = _h8a_fac[_h8a_fac["statistic"].astype(str) == stat]
            if len(fac) != 1:
                raise RuntimeError(
                    f"{os.path.basename(_h8a_src)} gives {len(fac)} rows for "
                    f"statistic={stat!r}; the gap cannot be verified against "
                    f"its upstream source.")
            for _f8 in ("point", "ci_lo", "ci_hi"):
                _assert_drawn(
                    "sq4_h8a_adjustment_by_income_tercile",
                    f"{stat} {_f8} is current against "
                    f"{os.path.basename(_h8a_src)}",
                    float(hit[_f8].iloc[0]), float(fac[_f8].iloc[0]), tol=1e-12)
            return hit.iloc[0]

        _g8_cus = _h8a_gap("cushion_rate(low) - cushion_rate(high)")
        _g8_ext = _h8a_gap("ext_rate(low) - ext_rate(high)")

        # ---- draw -----------------------------------------------------------
        # Slightly narrower bars and a wider intra-group gap than H8c's, so the
        # net marker has clear air between the two bars it summarises. Everything
        # else — canvas, type sizes, zero rule, tick styling — is H8c's.
        _f_h8a, _ax_h8a = plt.subplots(figsize=(11.0, 5.6))
        _xs_8a = np.arange(len(_H8A_TERC), dtype=float)
        _w_8a, _gap8 = 0.30, 0.22
        _all_8a = []
        for _k8, (_col8, _sgn8, _lbl8, _c8, _ls8) in enumerate(_H8A_MARGINS):
            _off8 = (_k8 - 0.5) * 2.0 * _gap8
            for _i8, _t8 in enumerate(_H8A_TERC):
                _v8 = _sgn8 * float(_h8a_row(_t8)[_col8]) * 100.0
                _all_8a.append(_v8)
                _ax_h8a.bar(_xs_8a[_i8] + _off8, _v8, width=_w_8a, color=_c8,
                            edgecolor="white", linewidth=1.6, zorder=3)
                # TWO decimals: the smallest bar is 0.04% and one decimal would
                # render a real value as "+0.0%". Signed, because the axis is now
                # signed and the sign is the point of the redraw.
                _ax_h8a.annotate(
                    _sq4p_minus(f"{_v8:+.2f}%"), (_xs_8a[_i8] + _off8, _v8),
                    textcoords="offset points",
                    xytext=(0, 9 if _v8 >= 0 else -20), ha="center",
                    fontsize=_ls8, fontweight="bold", color=_c8, zorder=5)

        # THE NET MARKER, in the gap between each tercile's two bars: what the
        # cushion leaves once the loss is taken off. Asserted above to equal the
        # sum of the two bars.
        # DOTS, AND ONE KEY — NO THREE VALUES. Printing each net put a wide text
        # block in the gap between groups and it ran straight into the next
        # tercile's bar label. The dots are read against the zero rule, which is
        # the only thing this marker has to say on a slide: still below it
        # everywhere. The numbers are in the canonical table and in the console
        # line below.
        _NET8 = "#2f3640"
        for _i8, _t8 in enumerate(_H8A_TERC):
            _n8 = _h8a_net[_t8]
            _all_8a.append(_n8)
            _ax_h8a.plot([_xs_8a[_i8]], [_n8], marker="o", ms=9.0, color=_NET8,
                         markeredgecolor="white", markeredgewidth=1.4, zorder=6)
        _ax_h8a.annotate(
            "Net change", (_xs_8a[0], _h8a_net[_H8A_TERC[0]]),
            textcoords="offset points", xytext=(14, 0), ha="left", va="center",
            fontsize=10.5, color=_NET8, zorder=6)

        # DIRECT LABELS IN PLAIN WORDS, NOT A LEGEND. Each is anchored on ITS OWN
        # bar — the cushion above the Low one, because that is the bar the title
        # is about, and the loss below the High one, where the remaining width
        # fits it. Anchoring on the series' own bar rather than on the axis
        # extreme is what keeps the loss label clear of the tercile tick labels:
        # hung off the deepest bar it landed among them.
        _hi8, _lo8 = max(_all_8a), min(_all_8a)
        for _k8, _i8 in ((1, 0), (0, len(_H8A_TERC) - 1)):
            _col8, _sgn8, _lbl8, _c8, _ls8 = _H8A_MARGINS[_k8]
            _off8 = (_k8 - 0.5) * 2.0 * _gap8
            _anch8 = _sgn8 * float(_h8a_row(_H8A_TERC[_i8])[_col8]) * 100.0
            _ax_h8a.annotate(
                _lbl8, (_xs_8a[_i8] + _off8, _anch8),
                textcoords="offset points",
                xytext=(0, 32 if _sgn8 > 0 else -36),
                ha="center", va="bottom" if _sgn8 > 0 else "top",
                fontsize=12.0, fontweight="bold", color=_c8,
                linespacing=1.45, zorder=5)

        _ax_h8a.axhline(0.0, color=_SQ4P_ZERO, lw=1.8, zorder=4)
        _sp8 = _hi8 - _lo8
        _ax_h8a.set_ylim(_lo8 - 0.26 * _sp8, _hi8 + 0.44 * _sp8)
        _ax_h8a.yaxis.set_major_locator(mticker.MultipleLocator(0.5))
        _ax_h8a.set_xticks(_xs_8a)
        _ax_h8a.set_xticklabels([_t.capitalize() for _t in _H8A_TERC],
                                fontsize=13.0, color=_SQ4P_INK)
        for _tk8, _t8 in zip(_ax_h8a.get_xticklabels(), _H8A_TERC):
            _tk8.set_color(TERCILE_COLORS[_t8])
            _tk8.set_fontweight("bold")
        # The tercile names belong under the bars, not under the lowest label.
        _ax_h8a.tick_params(axis="x", pad=10)
        _ax_h8a.set_ylabel(f"Change as % of {_H8A_BASE_YEAR} baseline coverage",
                           fontsize=11.0, color=_SQ4P_MUTED)
        _ax_h8a.yaxis.set_major_formatter(mticker.FuncFormatter(
            lambda v, _: "0%" if abs(v) < 1e-9 else _sq4p_minus(f"{v:+.1f}%")))
        _ax_h8a.tick_params(axis="y", labelsize=10.0, colors=_SQ4P_MUTED)
        _ax_h8a.tick_params(axis="x", length=0)
        _ax_h8a.grid(axis="y", color=_SQ4P_GRID, lw=0.6, zorder=0)
        _ax_h8a.spines[["top", "right", "left"]].set_visible(False)
        _ax_h8a.spines["bottom"].set_visible(False)
        _ax_h8a.set_xlim(-0.72, len(_H8A_TERC) - 0.28)

        _f_h8a.suptitle(
            "Lower-income tracts show the largest coverage cushion, but not "
            "enough to offset policy loss",
            fontsize=STYLE_TITLE, fontweight="bold", y=1.035)
        _f_h8a.text(
            0.5, 0.975,
            f"Coverage adjustment by income tercile, {_H8A_BASE_YEAR}–"
            f"{_SQ4_YEAR} · descriptive / exploratory",
            ha="center", va="top", fontsize=10.5, color="#4a545d")
        # The one inferential line, kept to a single line and set in the cushion's
        # own colour so its referent is unambiguous without a box around it.
        _f_h8a.text(
            0.5, 0.925,
            _sq4p_minus(
                f"Low - high cushion gap: "
                f"{float(_g8_cus['point']) * 100:+.2f} pp "
                f"[95% CI {float(_g8_cus['ci_lo']) * 100:+.2f}, "
                f"{float(_g8_cus['ci_hi']) * 100:+.2f}]"),
            ha="center", va="top", fontsize=10.0, color=_H8A_MARGINS[1][3])
        _f_h8a.text(
            0.5, -0.075,
            f"Post-hoc descriptive companion: both components are normalised by "
            f"each tercile's {_H8A_BASE_YEAR} baseline coverage.\n"
            f"The preregistered share decomposition was unstable.",
            ha="center", va="top", fontsize=9.0, color=_SQ4P_MUTED,
            linespacing=1.55)

        _p_h8a = fig_path("sq4_h8a_adjustment_by_income_tercile.png")
        _f_h8a.savefig(_p_h8a, dpi=150, bbox_inches="tight")
        plt.close(_f_h8a)
        print(f"Saved: {_p_h8a}")
        for _t8 in _H8A_TERC:
            _r8 = _h8a_row(_t8)
            print(f"  {_t8:<7} loss={-float(_r8['ext_rate']) * 100:+.2f}%  "
                  f"cushion={float(_r8['cushion_rate']) * 100:+.2f}%  "
                  f"net={_h8a_net[_t8]:+.2f}%  "
                  f"tracts={int(_r8['n_tracts']):,}")
        print(f"  DRAWN callout - cushion gap (low-high) = "
              f"{float(_g8_cus['point']) * 100:+.4f} pp "
              f"[{float(_g8_cus['ci_lo']) * 100:+.4f}, "
              f"{float(_g8_cus['ci_hi']) * 100:+.4f}]")
        print(f"  not drawn (log only) - loss gap (low-high) = "
              f"{float(_g8_ext['point']) * 100:+.4f} pp "
              f"[{float(_g8_ext['ci_lo']) * 100:+.4f}, "
              f"{float(_g8_ext['ci_hi']) * 100:+.4f}]")
        print(f"  net marker = -(total_coverage_change / baseline_coverage), "
              f"asserted equal to the sum of the two bars")
        print(f"  staleness guard: all drawn values verified against "
              f"{os.path.basename(_h8a_src)}")

    # %%
    # =============================================================
    # FIGURE: SQ4 — H8c coverage erosion by flood zone and income tercile
    # =============================================================
    # Where policies were lost between the two analysis years, split two ways at
    # once: by whether the cell sits inside the Special Flood Hazard Area, and by
    # the tract's national income tercile. CER > 0 is erosion (policies in force
    # fell), CER < 0 is growth.
    #
    # ONE SLICE OF E1, CHOSEN BEFORE ANYTHING WAS READ, AND NOT MIXED. The
    # artefact carries two tercile-cut bases and two cell floors — four versions of
    # every number. This figure draws the CANONICAL national income cuts (the
    # project-wide cut, so "low income" means the same dollars here as in SQ2 and
    # SQ3) at the PIPELINE floor (the floor at which the cells sum to the reported
    # H8c row). The floor-1 sensitivity is a different sample and is deliberately
    # absent: two floors on one axis would be two populations wearing one label.
    # The 'unknown' tercile is dropped because the figure's x axis is the income
    # gradient and 'unknown' is not a point on it.
    #
    # EXPLORATORY, AND SAYS SO. The zone dimension is a W5 exploratory extension
    # (docs/decisions_sq4.md), motivated by an observed contrast and carrying no
    # confirmatory weight. The subtitle says exploratory, no p-value is drawn, and
    # the E2 note below is labelled as the within-tract companion rather than as a
    # test of the bars above it.
    #
    # WHY THE E2 NOTE EARNS ITS SPACE. The bars are a BETWEEN-cell comparison:
    # SFHA and non-SFHA cells sit in different places, so the contrast could be
    # geography rather than zone. E2 holds the TRACT constant and asks the same
    # question inside it. It is the first thing a careful reader asks, so it is on
    # the slide — at the same pipeline floor, in its policy-weighted form.
    _e1p = _sq4_read(f"04_h8c_e1_zone_x_tercile_{_SQ4_YEAR}.csv",
                     "SQ4 P3 (H8c zone x income)")
    _e2p = _sq4_read(f"04_h8c_e2_within_tract_{_SQ4_YEAR}.csv",
                     "SQ4 P3 (H8c zone x income)")
    if _e1p is None or _e1p.empty:
        print("  Skipped sq4_h8c_sfha_income_cer: no E1 rows.")
    else:
        _E1P_TERC = ("low", "medium", "high")
        _E1P_ZONES = (("SFHA", "In the SFHA", "#1d4e89"),
                      ("non_SFHA", "Outside the SFHA", "#c1440e"))
        _e1p_sel = _e1p[(_e1p["tercile_basis"].astype(str) == "canonical")
                        & (_e1p["floor"].astype(str) == "pipeline")
                        & (_e1p["tercile"].astype(str).isin(_E1P_TERC))]
        if len(_e1p_sel) != len(_E1P_TERC) * len(_E1P_ZONES):
            raise RuntimeError(
                f"the canonical-cuts / pipeline-floor slice of "
                f"04_h8c_e1_zone_x_tercile_{_SQ4_YEAR}.csv has {len(_e1p_sel)} rows; "
                f"this figure draws a {len(_E1P_ZONES)} x {len(_E1P_TERC)} grid and "
                f"needs exactly {len(_E1P_ZONES) * len(_E1P_TERC)}. Drawing a "
                f"partial grid would show absence as a value.")

        def _e1p_cell(zone: str, terc: str):
            hit = _e1p_sel[(_e1p_sel["zone"].astype(str) == zone)
                           & (_e1p_sel["tercile"].astype(str) == terc)]
            if len(hit) != 1:
                raise RuntimeError(
                    f"{len(hit)} rows for zone={zone!r}, tercile={terc!r} in the "
                    f"canonical/pipeline slice; exactly one is needed per bar.")
            return hit.iloc[0]

        _f_e1p, _ax_e1p = plt.subplots(figsize=(11.0, 5.6))
        _xs_e1 = np.arange(len(_E1P_TERC), dtype=float)
        _w_e1 = 0.33
        _all_e1 = []
        for _k1, (_z1, _zl1, _zc1) in enumerate(_E1P_ZONES):
            _off1 = (_k1 - 0.5) * (_w_e1 + 0.035)
            for _i1, _t1 in enumerate(_E1P_TERC):
                _row1 = _e1p_cell(_z1, _t1)
                _v1 = float(_row1["CER"]) * 100.0
                _all_e1.append(_v1)
                _ax_e1p.bar(_xs_e1[_i1] + _off1, _v1, width=_w_e1, color=_zc1,
                            edgecolor="white", linewidth=1.6, zorder=3)
                # Value outside the bar end, on the side the bar points.
                _ax_e1p.annotate(
                    _sq4p_minus(f"{_v1:+.1f}%"),
                    (_xs_e1[_i1] + _off1, _v1), textcoords="offset points",
                    xytext=(0, 9 if _v1 >= 0 else -19), ha="center",
                    fontsize=12.0, fontweight="bold", color=_zc1, zorder=5)
            # DIRECT LABEL instead of a legend box: the zone name sits on its own
            # first bar, so identity never depends on matching a swatch.
            _first1 = float(_e1p_cell(_z1, _E1P_TERC[0])["CER"]) * 100.0
            _ax_e1p.annotate(
                _zl1, (_xs_e1[0] + _off1, _first1), textcoords="offset points",
                xytext=(0, 30 if _first1 >= 0 else -38), ha="center",
                fontsize=11.5, fontweight="bold", color=_zc1, zorder=5)

        _ax_e1p.axhline(0.0, color=_SQ4P_ZERO, lw=1.6, zorder=4)
        _sp_e1 = max(_all_e1) - min(_all_e1)
        _ax_e1p.set_ylim(min(_all_e1) - 0.22 * _sp_e1, max(_all_e1) + 0.34 * _sp_e1)
        # Even steps. An axis whose gridlines are 2 pp apart in one place and 3 pp
        # apart in the next is an axis a reader has to decode before they can
        # compare two bars against it.
        _ax_e1p.yaxis.set_major_locator(mticker.MultipleLocator(2.0))
        _ax_e1p.set_xticks(_xs_e1)
        _ax_e1p.set_xticklabels([_t.capitalize() for _t in _E1P_TERC],
                                fontsize=13.0, color=_SQ4P_INK)
        for _tk1, _t1 in zip(_ax_e1p.get_xticklabels(), _E1P_TERC):
            _tk1.set_color(TERCILE_COLORS[_t1])
            _tk1.set_fontweight("bold")
        _ax_e1p.set_xlabel("Tract income tercile (canonical national cuts)",
                           fontsize=11.0, color=_SQ4P_MUTED, labelpad=10)
        _ax_e1p.set_ylabel("Coverage-erosion rate (CER)", fontsize=11.0,
                           color=_SQ4P_MUTED)
        _ax_e1p.yaxis.set_major_formatter(
            mticker.FuncFormatter(lambda v, _: _sq4p_minus(f"{v:+.0f}%")))
        _ax_e1p.tick_params(axis="y", labelsize=10.0, colors=_SQ4P_MUTED)
        _ax_e1p.tick_params(axis="x", length=0)
        _ax_e1p.grid(axis="y", color=_SQ4P_GRID, lw=0.6, zorder=0)
        _ax_e1p.spines[["top", "right", "left"]].set_visible(False)
        _ax_e1p.spines["bottom"].set_visible(False)

        # The sign convention, stated on the axis where the sign is read, not
        # left to a caption.
        _ax_e1p.text(-0.74, max(_all_e1) * 0.62, "policies lost\n(erosion)",
                     fontsize=9.5, color=_SQ4P_MUTED, ha="center", va="center")
        _ax_e1p.text(-0.74, min(_all_e1) * 1.05, "policies gained\n(growth)",
                     fontsize=9.5, color=_SQ4P_MUTED, ha="center", va="center")
        _ax_e1p.set_xlim(-1.05, len(_E1P_TERC) - 0.40)

        # --- the within-tract companion, at the SAME floor -------------------
        _e2_txt = ""
        if _e2p is not None and not _e2p.empty:
            _e2_hit = _e2p[(_e2p["floor"].astype(str) == "pipeline")
                           & (_e2p["row"].astype(str) == "policy-weighted mean")]
            if len(_e2_hit) != 1:
                raise RuntimeError(
                    f"04_h8c_e2_within_tract_{_SQ4_YEAR}.csv gives {len(_e2_hit)} "
                    f"rows for floor='pipeline', row='policy-weighted mean'. The "
                    f"note names one number and needs exactly one row for it; the "
                    f"floor1 rows are a different sample and must not substitute.")
            _r2 = _e2_hit.iloc[0]
            _e2_txt = _sq4p_minus(
                f"Within-tract companion (same pipeline floor, policy-weighted): "
                f"in the {int(_r2['n_tracts']):,} tracts that contain BOTH zones, "
                f"CER outside the SFHA\nexceeds CER inside it by "
                f"{float(_r2['mean_gap']) * 100:+.1f} pp "
                f"[95% CI {float(_r2['ci_lo']) * 100:+.1f}, "
                f"{float(_r2['ci_hi']) * 100:+.1f}].")

        _f_e1p.suptitle(
            "Policies eroded outside the flood zone and grew inside it, "
            "in every income tercile",
            fontsize=STYLE_TITLE, fontweight="bold", y=1.035)
        _f_e1p.text(
            0.5, 0.975,
            f"Coverage-erosion rate by SFHA status and income tercile, "
            f"{_SQ4_YEAR} · exploratory / descriptive, not causal",
            ha="center", va="top", fontsize=10.5, color="#4a545d")
        _f_e1p.text(
            0.5, -0.10,
            (_e2_txt + "\n" if _e2_txt else "")
            + "Canonical national income cuts and the pipeline cell floor; the "
              "floor-1 sensitivity is a different sample and is not shown." + "\n"
            + "Tracts of unknown income tercile are excluded.",
            ha="center", va="top", fontsize=9.0, color=_SQ4P_MUTED,
            linespacing=1.55)

        _p_e1p = fig_path("sq4_h8c_sfha_income_cer.png")
        _f_e1p.savefig(_p_e1p, dpi=150, bbox_inches="tight")
        plt.close(_f_e1p)
        print(f"Saved: {_p_e1p}")
        for _z1, _zl1, _ in _E1P_ZONES:
            for _t1 in _E1P_TERC:
                _row1 = _e1p_cell(_z1, _t1)
                print(f"  {_z1:<9} {_t1:<7} CER={float(_row1['CER']):+.6f}  "
                      f"({float(_row1['CER']) * 100:+.2f}%)  "
                      f"cells={int(_row1['n_cells_cer']):,}")
        if _e2_txt:
            print(f"  E2 (pipeline, policy-weighted): "
                  f"mean_gap={float(_r2['mean_gap']):+.6f} "
                  f"[{float(_r2['ci_lo']):+.6f}, {float(_r2['ci_hi']):+.6f}], "
                  f"n_tracts={int(_r2['n_tracts']):,}, "
                  f"n_counties={int(_r2['n_counties']):,}")


    # %%
    # =============================================================
    # FIGURE: SQ4 — H9 CRS participation and discount depth by income
    # =============================================================
    # Two questions about the Community Rating System, side by side: how many
    # policies sit in a community that participates at all (panel A), and among
    # those that do, how deep the community's rating goes (panel B).
    #
    # TWO PANELS BECAUSE THEY ARE TWO SCALES AND TWO UNIVERSES. Participation is a
    # share of all policies; depth is a mean CRS class among PARTICIPANTS only.
    # They are not two series of one measure and never share an axis.
    #
    # PANEL B IS A DOT PLOT, ON PURPOSE. The three class means differ by about a
    # quarter of a class on a 1-10 scale. Bars would have to start at zero and
    # render the differences invisible, or start elsewhere and lie about their own
    # baseline. Dots carry no baseline claim, so the axis can be zoomed — and the
    # panel says it is zoomed.
    #
    # NO DISCOUNT PERCENTAGES. crsClassCode maps to a premium discount, and that
    # mapping is not in this project's data. The panel shows classes and labels
    # the direction (lower = deeper); translating to "x% off" would be a number
    # from outside the analysis.
    #
    # DESCRIPTIVE. These are three group means, not a model: 05_h9_crs_gradient
    # holds the fitted poverty gradient and this figure deliberately does not
    # draw it, because a slide with a coefficient on it is read as a test.
    _h9p = _sq4_read(f"05_h9_crs_terciles_{_SQ4_YEAR}.csv",
                     "SQ4 P4 (H9 CRS participation and depth)")
    if _h9p is None or _h9p.empty:
        print("  Skipped sq4_h9_crs_participation_depth: no H9 tercile rows.")
    else:
        _H9P_ORDER = ("low", "medium", "high")
        _h9p_idx = {str(r["income_group"]): r for _, r in _h9p.iterrows()}
        _missing9 = [g for g in _H9P_ORDER if g not in _h9p_idx]
        if _missing9:
            raise RuntimeError(
                f"05_h9_crs_terciles_{_SQ4_YEAR}.csv is missing income "
                f"group(s) {_missing9}; this figure compares all three and must "
                f"not draw a gap as if it were a group.")

        _part9 = [float(_h9p_idx[g]["participation_share_policy_weighted"]) * 100.0
                  for g in _H9P_ORDER]
        _dep9 = [float(_h9p_idx[g]["depth_mean_class_policy_weighted"])
                 for g in _H9P_ORDER]
        _col9 = [TERCILE_COLORS[g] for g in _H9P_ORDER]
        _x9 = np.arange(len(_H9P_ORDER), dtype=float)

        _f_h9p, _ax9 = plt.subplots(1, 2, figsize=(13.0, 5.3))

        # --- Panel A: participation, a share, so bars from zero --------------
        _a9 = _ax9[0]
        _a9.bar(_x9, _part9, width=0.56, color=_col9, edgecolor="white",
                linewidth=1.6, zorder=3)
        for _xx9, _vv9, _cc9 in zip(_x9, _part9, _col9):
            _a9.annotate(f"{_vv9:.1f}%", (_xx9, _vv9), textcoords="offset points",
                         xytext=(0, 9), ha="center", fontsize=13.5,
                         fontweight="bold", color=_cc9)
        _a9.set_ylim(0.0, max(_part9) * 1.28)
        _a9.set_title("A  Policies in a CRS community", fontsize=12.5,
                      fontweight="bold", color=_SQ4P_INK, pad=14, loc="left")
        _a9.set_ylabel("Share of policies", fontsize=10.5, color=_SQ4P_MUTED)
        _a9.yaxis.set_major_formatter(
            mticker.FuncFormatter(lambda v, _: f"{v:.0f}%"))
        _a9.grid(axis="y", color=_SQ4P_GRID, lw=0.6, zorder=0)

        # --- Panel B: depth, a class on a 1-10 scale, so dots on a zoom ------
        _b9 = _ax9[1]
        _b9.plot(_x9, _dep9, color="#c9ced4", lw=1.4, zorder=2)
        for _xx9, _vv9, _cc9 in zip(_x9, _dep9, _col9):
            _b9.plot([_xx9], [_vv9], marker="o", ms=17.0, color=_cc9,
                     markeredgecolor="white", markeredgewidth=1.6, zorder=4)
            _b9.annotate(f"{_vv9:.2f}", (_xx9, _vv9), textcoords="offset points",
                         xytext=(0, 21), ha="center", fontsize=13.5,
                         fontweight="bold", color=_cc9)
        _sp9 = max(_dep9) - min(_dep9)
        _b9.set_ylim(min(_dep9) - 1.75 * _sp9, max(_dep9) + 1.35 * _sp9)
        _b9.set_title("B  Mean CRS class among participants", fontsize=12.5,
                      fontweight="bold", color=_SQ4P_INK, pad=14, loc="left")
        _b9.set_ylabel("CRS class (axis does not start at zero)", fontsize=10.5,
                       color=_SQ4P_MUTED)
        _b9.yaxis.set_major_formatter(
            mticker.FuncFormatter(lambda v, _: f"{v:.1f}"))
        _b9.grid(axis="y", color=_SQ4P_GRID, lw=0.6, zorder=0)
        # The direction of the scale, on the panel where it is read. Class 1 is
        # the deepest discount and class 10 none, so DOWN is better and no reader
        # should have to remember that from a caption.
        _b9.annotate("", xy=(-0.70, min(_dep9) - 1.02 * _sp9),
                     xytext=(-0.70, max(_dep9) + 1.02 * _sp9),
                     arrowprops=dict(arrowstyle="->", color="#9aa1a9", lw=1.4))
        _b9.text(-0.70, min(_dep9) - 1.42 * _sp9, "deeper\ndiscount",
                 ha="center", va="center", fontsize=9.0, color=_SQ4P_MUTED)

        for _a in (_a9, _b9):
            _a.set_xticks(_x9)
            _a.set_xticklabels([g.capitalize() for g in _H9P_ORDER], fontsize=12.5)
            for _tk9, _g9 in zip(_a.get_xticklabels(), _H9P_ORDER):
                _tk9.set_color(TERCILE_COLORS[_g9])
                _tk9.set_fontweight("bold")
            _a.set_xlim(-1.10, len(_H9P_ORDER) - 0.35)
            _a.set_xlabel("Tract income tercile", fontsize=10.5,
                          color=_SQ4P_MUTED, labelpad=10)
            _a.tick_params(axis="x", length=0)
            _a.tick_params(axis="y", labelsize=10.0, colors=_SQ4P_MUTED)
            _a.spines[["top", "right", "left"]].set_visible(False)
            _a.spines["bottom"].set_color("#d5d9de")

        _f_h9p.suptitle(
            "CRS coverage and depth vary little across the income distribution",
            fontsize=STYLE_TITLE, fontweight="bold", y=1.045)
        _f_h9p.text(
            0.5, 0.975,
            f"Policy-weighted tract means by national income tercile, "
            f"{_SQ4_YEAR} · descriptive",
            ha="center", va="top", fontsize=10.5, color="#4a545d")
        _f_h9p.text(
            0.5, -0.105,
            "CRS class runs 1 (deepest community discount) to 10 (none); panel B "
            "averages classes among participating communities only, so the "
            "two panels have\n"
            "different denominators. Classes are not translated into premium "
            "discounts — that mapping is outside this project's data.",
            ha="center", va="top", fontsize=9.0, color=_SQ4P_MUTED,
            linespacing=1.55)

        _p_h9p = fig_path("sq4_h9_crs_participation_depth.png")
        _f_h9p.savefig(_p_h9p, dpi=150, bbox_inches="tight")
        plt.close(_f_h9p)
        print(f"Saved: {_p_h9p}")
        for _g9 in _H9P_ORDER:
            _r9 = _h9p_idx[_g9]
            print(f"  {_g9:<7} participation="
                  f"{float(_r9['participation_share_policy_weighted']):.6f}  "
                  f"({float(_r9['participation_share_policy_weighted']) * 100:.2f}%)  "
                  f"mean_class={float(_r9['depth_mean_class_policy_weighted']):.6f}  "
                  f"tracts={int(_r9['n_tracts']):,}  "
                  f"policies={int(_r9['policies']):,}")


    # %%
    # =============================================================
    # FIGURE: absolute income-tercile levels — 3x6 matrix (group x metric), 2023 vs 2024
    # =============================================================
    # (the SQ4 descriptive figures continue below)

    # %%
    # =============================================================
    # FIGURE: absolute income-tercile levels — 3x6 matrix (group x metric), 2023 vs 2024
    # =============================================================
    # Companion to dyn_income_levels_by_tercile: the SAME six cumulated Step I3b magnitudes,
    # but laid out as a 3 (income group) x 6 (metric) matrix of small bar charts so each
    # metric is shown at its OWN absolute scale -- a policy count, coverage in hundreds of
    # billions, deductible totals in single-digit billions and a take-up share do not share
    # an axis. Every cell shows the two analysis years (2023 vs 2024) as absolute bars with
    # the value labelled; no % rates. Rows = low/medium/high terciles, columns = the six
    # metrics. Depends on 08_ having been run with SCOPE = "NATIONAL".

    if not os.path.exists(_inc_lvl_path):
        print(f"Skipped income-level matrix figure: {_inc_lvl_path} not found "
          f"(run 08_CER_CDI_DII_Indicators.py first).")
    else:
        _lvlm = pd.read_csv(_inc_lvl_path).set_index("group")
        _Y0, _Y1 = min(YEARS), max(YEARS)
        _MAT_YEAR_COLORS = {"y0": year_color(_Y0), "y1": year_color(_Y1)}
        _MAT_GROUPS = ["low", "medium", "high"]

        # (csv key, column title, unit label, absolute-value formatter for the bar label)
        _MAT_METRICS = [
            ("n_policies",     "Policies in force",   "count", lambda v: f"{v / 1e6:.2f}M"),
            ("total_coverage", "Total coverage",      "USD",   lambda v: f"${v / 1e9:.0f}B"),
            ("building_ded",   "Building deductible", "USD",   lambda v: f"${v / 1e9:.2f}B"),
            ("contents_ded",   "Contents deductible", "USD",   lambda v: f"${v / 1e9:.2f}B"),
            ("combined_ded",   "Combined deductible", "USD",   lambda v: f"${v / 1e9:.2f}B"),
            ("share_contents", "Contents take-up",    "share", lambda v: f"{v * 100:.1f}%"),
        ]

        _nrow, _ncol = len(_MAT_GROUPS), len(_MAT_METRICS)
        fig, axes = plt.subplots(_nrow, _ncol, figsize=(3.0 * _ncol, 2.5 * _nrow))

        # SHARED y-SCALE PER COLUMN (2026-08-03). Every cell used to autoscale to
        # itself, which is what made this figure unable to answer the question it
        # is organised around: three terciles stacked vertically, and a low-income
        # bar the same height as a high-income bar four times its value. Within a
        # COLUMN — one metric, three terciles — the numbers are the same quantity
        # in the same unit, so one scale is what makes the rows comparable. ACROSS
        # columns the scales stay independent: a policy count, coverage in hundreds
        # of billions, deductibles in single-digit billions and a share do not
        # share an axis, which is the reason this matrix exists beside the
        # small-multiples figure in the first place.
        _mat_top = {
            key: max(float(_lvlm.loc[g, f"{key}_y0"]) for g in _MAT_GROUPS)
            for key, _t, _u, _f in _MAT_METRICS}
        for key, _t, _u, _f in _MAT_METRICS:
            _mat_top[key] = max(_mat_top[key],
                                max(float(_lvlm.loc[g, f"{key}_y1"]) for g in _MAT_GROUPS))

        for i, g in enumerate(_MAT_GROUPS):
            for j, (key, title, unit, vfmt) in enumerate(_MAT_METRICS):
                ax = axes[i, j]
                v0 = float(_lvlm.loc[g, f"{key}_y0"])
                v1 = float(_lvlm.loc[g, f"{key}_y1"])
                bars = ax.bar([0, 1], [v0, v1], width=0.62,
                              color=[_MAT_YEAR_COLORS["y0"], _MAT_YEAR_COLORS["y1"]], alpha=0.90)
                ax.bar_label(bars, labels=[vfmt(v0), vfmt(v1)], padding=2, fontsize=7.5)
                ax.set_xticks([])
                ax.set_yticks([])
                # Headroom for the value label, applied to the SHARED column top so
                # every cell in the column keeps the same axis.
                ax.set_ylim(0, _mat_top[key] * 1.26)
                for _sp in ("top", "right", "left"):
                    ax.spines[_sp].set_visible(False)
                if i == 0:
                    ax.set_title(f"{title}\n({unit})", fontsize=STYLE_PANEL)
                if j == 0:
                    # The tercile word carries the tercile colour, as everywhere else.
                    ax.set_ylabel(f"{g.capitalize()}\nincome", rotation=0, ha="right",
                                  va="center", fontsize=11, fontweight="bold", labelpad=20,
                                  color=TERCILE_COLORS[g])

        _mat_handles = [mpatches.Rectangle((0, 0), 1, 1, color=_MAT_YEAR_COLORS[k]) for k in ("y0", "y1")]
        fig.legend(_mat_handles, [str(_Y0), str(_Y1)], title="Analysis year",
                   loc="upper right", bbox_to_anchor=(0.998, 0.998), frameon=True)
        fig.suptitle(
            f"Absolute cumulated levels by income tercile and metric, {_Y0} vs {_Y1}",
            y=1.0,
        )
        fig.text(0.5, 0.975,
                 "One shared scale down each column, so the three terciles are "
                 "comparable; columns keep their own units.",
                 ha="center", va="top", fontsize=STYLE_SUBTITLE, color="#4a545d")
        fig.tight_layout(rect=[0, 0.02, 1, 0.95])

        output_path = fig_path("dyn_income_levels_matrix.png")
        fig.savefig(output_path, dpi=150, bbox_inches="tight")
        plt.close(fig)

        print(f"Saved: {output_path}")


    # %%
    # =============================================================
    # EQUITY SECTION — poverty rate vs. NFIP insurance metrics (2024)
    # =============================================================
    # Graphical companion to 12_SQ4_equity.py (primary models) and
    # 12b_SQ4_robustness.py (diagnostics). The primary script regresses each of the FIVE
    # tract-level 2024 insurance metrics on the tract poverty rate (+ state FE, flood
    # risk, homeownership/mortgage share, log population); the policy COUNT is modelled
    # by the Section 1.3 count model since the 2026-07 refactor (its legacy log1p-OLS
    # lives in 12b as R11), so these figures cover the five continuous/share outcomes.
    # The robustness script writes the diagnostic datasets. Inputs:
    #   output/tables/equity_individual_2024.csv   per-metric poverty slope + fit   (12_)
    #   output/tables/equity_combined_2024.csv     pooled standardised slopes (+ avg) (12_)
    #   output/tables/equity_diagnostic_tests_2024.csv + equity_vif_2024.csv         (12b)
    #   data/processed/equity_diagnostics_2024.parquet          per-tract fitted/resid/leverage/… (12b)
    #   data/processed/equity_combined_diagnostics_2024.parquet pooled-model fitted/resid (TA plot) (12b)
    # Headline figures: E1 coefficient forest, E2 scatter of each metric vs. the poverty
    # share (raw + regression scale, side by side), E3 the combined pooled model's
    # Tukey-Anscombe (residual-vs-fitted) plot, and E4 a normal-QQ grid (one per regression).
    # Additional (per-variable) figures: E5 emits one figure per metric with its
    # partial-regression panel and its residual-vs-fitted panel (the scale-location
    # sqrt|std resid| trend folded onto a secondary axis).  E7 is the appendix diagnostic
    # overview (SE robustness, residual Moran's I, VIF).  The leverage/Cook's panel was
    # dropped — the finding (leverage ~ k/n, max Cook's D << 0.5) is now a printed number in
    # 12b_SQ4_robustness.py.  The whole block is wrapped so a run without the outputs of
    # 12_SQ4_equity.py + 12b_SQ4_robustness.py simply skips it.  It lives in a function so its many code paths stay out of the module scope
    # (pyright otherwise flags the whole script as "too complex to analyze").

    def _render_equity_figures():
        _EQ_YEAR = 2024
        _EQ_TAB  = os.path.join(BASE_DIR, "output", "tables")
        _EQ_PROC = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)
        _eq_ind   = pd.read_csv(os.path.join(_EQ_TAB, f"equity_individual_{_EQ_YEAR}.csv"))
        _eq_comb  = pd.read_csv(os.path.join(_EQ_TAB, f"equity_combined_{_EQ_YEAR}.csv"))
        _eq_tests = pd.read_csv(os.path.join(_EQ_TAB, f"equity_diagnostic_tests_{_EQ_YEAR}.csv"))
        _eq_vif   = pd.read_csv(os.path.join(_EQ_TAB, f"equity_vif_{_EQ_YEAR}.csv"))
        _eq_diag  = pd.read_parquet(os.path.join(_EQ_PROC, f"equity_diagnostics_{_EQ_YEAR}.parquet"))
        _eq_cdiag = pd.read_parquet(os.path.join(_EQ_PROC, f"equity_combined_diagnostics_{_EQ_YEAR}.parquet"))

        # Five outcomes since the 2026-07 count-model refactor: n_policies moved to
        # the SQ4 count model (12_SQ4 Section 1.3) and out of the OLS family.
        _EQ_ORDER = ["total_coverage", "building_ded",
                     "contents_ded", "combined_ded", "contents_takeup"]
        _EQ_SHORT = {
            "total_coverage": "Total coverage ($)",
            "building_ded": "Building ded. ($)", "contents_ded": "Contents ded. ($)",
            "combined_ded": "Combined ded. ($)", "contents_takeup": "Contents take-up (share)",
        }
        _eq_ind = _eq_ind.set_index("metric").loc[_EQ_ORDER].reset_index()
        _EQ_ACCENT = "#c0392b"       # poverty-effect accent (all slopes are negative)
        _EQ_HEX = "Blues"

        def _eq_sub(metric):
            return _eq_diag[_eq_diag["metric"] == metric]

        def _eq_trend(x, y, nbin=18):
            """Mean of y within nbin quantile bins of x (a lightweight lowess stand-in)."""
            edges = np.unique(np.quantile(x, np.linspace(0, 1, nbin + 1)))
            if len(edges) < 3:
                return np.array([]), np.array([])
            idx = np.clip(np.digitize(x, edges[1:-1]), 0, len(edges) - 2)
            cx, cy = [], []
            for b in range(len(edges) - 1):
                m = idx == b
                if m.any():
                    cx.append(float(x[m].mean())); cy.append(float(y[m].mean()))
            return np.array(cx), np.array(cy)

        # ----------------------------------------------------------------
        # E1  Coefficient forest — SPLIT INTO TWO FIGURES (2026-08-03)
        # ----------------------------------------------------------------
        # These were panels A and B of one figure, and they answer different
        # questions on different units: A is standardised (SD per SD, comparable
        # across metrics, uninterpretable on its own), B is the effect of +10 pp
        # poverty in each metric's own units (interpretable, not comparable across
        # metrics). Side by side, a reader compared the two rows of dots as though
        # the numbers were commensurate. B is the chapter figure and keeps the
        # equity_coef_forest stem; A is its standardised companion and moves to
        # appendix/sq4 under its own stem.
        _yy = np.arange(len(_EQ_ORDER))[::-1]        # first metric at the top

        # --- MAIN: effect per +10 pp poverty, in each metric's own units --------
        # County-cluster SE (from the diagnostic tests) — the Moran's I finding makes these
        # the defensible whiskers; the point estimates are the same as the HC1 table.
        _trans = _eq_ind.set_index("metric")["transform"]
        _tst = _eq_tests.set_index("metric")
        _pt, _lo, _hi, _cols = [], [], [], []
        for m in _EQ_ORDER:
            c, se = float(_tst.loc[m, "poverty_coef"]), float(_tst.loc[m, "se_cluster_county"])
            p10, l10, h10 = 10 * c, 10 * (c - 1.96 * se), 10 * (c + 1.96 * se)
            if _trans[m] == "log1p":
                _pt.append(np.expm1(p10) * 100); _lo.append(np.expm1(l10) * 100); _hi.append(np.expm1(h10) * 100)
                _cols.append(_EQ_ACCENT)
            else:
                _pt.append(p10); _lo.append(l10); _hi.append(h10); _cols.append("#2c7fb8")
        _pt, _lo, _hi = np.array(_pt), np.array(_lo), np.array(_hi)

        figB, axB = plt.subplots(figsize=(9.5, 5.4))
        axB.errorbar(_pt, _yy, xerr=[_pt - _lo, _hi - _pt], fmt="none", ecolor="0.5", capsize=3, lw=1.3)
        axB.scatter(_pt, _yy, c=_cols, s=55, zorder=4)
        axB.axvline(0, color="0.4", lw=1)
        for yi, m, v in zip(_yy, _EQ_ORDER, _pt):
            unit = "%" if _trans[m] == "log1p" else "pp"
            axB.annotate(f"{v:+.1f}{unit}", (v, yi), textcoords="offset points",
                         xytext=(0, 9), ha="center", fontsize=8)
        axB.set_yticks(_yy); axB.set_yticklabels([_EQ_SHORT[m] for m in _EQ_ORDER])
        axB.set_xlabel("Effect per +10 pp poverty  (dollar metrics %, take-up pp)")
        axB.grid(axis="x", alpha=0.25)
        figB.suptitle("Association of poverty with NFIP insurance metrics — "
                      f"effect per +10 pp poverty ({_EQ_YEAR})",
                      fontsize=STYLE_TITLE, y=1.02)
        figB.text(0.5, 0.965,
                  "Whiskers = 95% CI, county-clustered.  Dollar metrics are read "
                  "as a percentage change, contents take-up in percentage points.",
                  ha="center", va="top", fontsize=STYLE_SUBTITLE, color="#4a545d")
        figB.tight_layout(rect=[0, 0.02, 1, 0.95])
        _pE1 = fig_path("equity_coef_forest.png")
        figB.savefig(_pE1, dpi=150, bbox_inches="tight")
        plt.close(figB)
        print(f"Saved: {_pE1}")

        # --- APPENDIX: the standardised companion -------------------------------
        _int = _eq_comb[_eq_comb["model"] == "interaction"].set_index("metric").loc[_EQ_ORDER]
        _sd, _se = _int["poverty_slope_sd"].to_numpy(float), _int["se"].to_numpy(float)
        figA, axA = plt.subplots(figsize=(9.5, 5.4))
        axA.errorbar(_sd, _yy, xerr=1.96 * _se, fmt="o", color=_EQ_ACCENT,
                     capsize=3, lw=1.5, markersize=7)
        _avg = _eq_comb[_eq_comb["model"] == "average"].iloc[0]
        axA.axvline(0, color="0.4", lw=1)
        axA.axvspan(_avg["poverty_slope_sd"] - 1.96 * _avg["se"],
                    _avg["poverty_slope_sd"] + 1.96 * _avg["se"], color="0.85", alpha=0.5, zorder=0)
        axA.axvline(_avg["poverty_slope_sd"], color="0.35", ls="--", lw=1.2,
                    label=f"average {_avg['poverty_slope_sd']:+.3f}")
        for yi, (v, s) in zip(_yy, zip(_sd, _int["stars"].fillna(""))):
            axA.annotate(f"{v:+.3f}{s}", (v, yi), textcoords="offset points",
                         xytext=(0, 9), ha="center", fontsize=8)
        axA.set_yticks(_yy); axA.set_yticklabels([_EQ_SHORT[m] for m in _EQ_ORDER])
        axA.set_xlabel("Standardised poverty slope  (metric SD per +1 SD poverty)")
        axA.legend(loc="lower right", fontsize=STYLE_LEGEND, frameon=True)
        axA.grid(axis="x", alpha=0.25)
        figA.suptitle("Poverty and NFIP insurance metrics — standardised companion "
                      f"to the effect-size figure ({_EQ_YEAR})",
                      fontsize=STYLE_TITLE, y=1.02)
        figA.text(0.5, 0.965,
                  "Pooled interaction model, SD per SD: comparable ACROSS metrics, "
                  "and for that reason not interpretable in any metric's own units.",
                  ha="center", va="top", fontsize=STYLE_SUBTITLE, color="#4a545d")
        figA.tight_layout(rect=[0, 0.02, 1, 0.95])
        _pE1s = fig_path("equity_coef_forest_standardised.png")
        figA.savefig(_pE1s, dpi=150, bbox_inches="tight")
        plt.close(figA)
        print(f"Saved: {_pE1s}")

        # ----------------------------------------------------------------
        # E2  (headline) Scatter: each metric vs. the poverty share — raw + regression scale
        # ----------------------------------------------------------------
        # One metric per column-pair: raw units (left) and the log1p/pp scale actually
        # regressed (right).  The red line is a *bivariate* OLS fit (poverty only, no
        # controls) — a descriptive read; the conditional (controlled) slope is each
        # metric's partial-regression panel in the additional section (E5) below.
        def _scatter_panel(ax, x, y, color, ylab, title, ylim=None):
            ax.scatter(x, y, s=3, alpha=0.05, color=color, rasterized=True)
            r, p = stats.pearsonr(x, y)
            m_, b_ = np.polyfit(x, y, 1)
            xr = np.array([x.min(), x.max()])
            p_lab = "p<0.001" if p < 0.001 else f"p={p:.3f}"
            ax.plot(xr, m_ * xr + b_, color=_EQ_ACCENT, lw=1.8,
                    label=f"OLS  r={r:.2f}, {p_lab}")
            if ylim is not None:
                ax.set_ylim(*ylim)
            ax.set_xlabel("Poverty rate (pp)")
            ax.set_ylabel(ylab)
            ax.set_title(title, fontsize=STYLE_PANEL)
            ax.legend(loc="upper right", fontsize=7.5, framealpha=0.85)
            ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.0f}%"))

        fig, axes = plt.subplots(3, 4, figsize=(18, 12))
        for i, m in enumerate(_EQ_ORDER):
            s = _eq_sub(m)
            x = s["poverty_pct"].to_numpy(float)
            y_raw = s["y_raw"].to_numpy(float)
            y_out = s["y_outcome"].to_numpy(float)
            kind = str(s["transform"].iloc[0])
            ax_raw = axes[i // 2, (i % 2) * 2]
            ax_out = axes[i // 2, (i % 2) * 2 + 1]
            if kind == "log1p":
                raw_lab, out_lab = "Raw total ($ / count)", "log1p(metric)"
                ylim_raw = (0.0, float(np.quantile(y_raw, 0.99)))   # cap p99 for readability
            else:
                raw_lab, out_lab = "Take-up share (0–1)", "Take-up (pp)"
                ylim_raw = None
            _scatter_panel(ax_raw, x, y_raw, "#2c7fb8", raw_lab,
                           f"{_EQ_SHORT[m]} — raw", ylim=ylim_raw)
            _scatter_panel(ax_out, x, y_out, "#4a1486", out_lab,
                           f"{_EQ_SHORT[m]} — regression scale")
        for _j in range(len(_EQ_ORDER), 6):        # hide unused axes (5 metrics)
            axes[_j // 2, (_j % 2) * 2].axis("off")
            axes[_j // 2, (_j % 2) * 2 + 1].axis("off")
        fig.suptitle(f"Insurance metric vs. poverty share — raw and regression scale ({_EQ_YEAR})",
                     fontsize=STYLE_TITLE, y=1.0)
        fig.text(0.5, -0.01,
                 "Red = bivariate OLS on poverty alone; the controlled slope is in each "
                 "metric's additional-diagnostics figure.",
                 ha="center", va="top", fontsize=STYLE_ANNOT, color="#555555")
        fig.tight_layout(rect=[0, 0.02, 1, 0.97])
        _pE2 = fig_path("equity_scatter_poverty.png")
        fig.savefig(_pE2, dpi=150, bbox_inches="tight")
        plt.close(fig)
        print(f"Saved: {_pE2}")

        # ----------------------------------------------------------------
        # E3  (headline) Combined Tukey-Anscombe: residual vs. fitted, pooled model
        # ----------------------------------------------------------------
        # The pooled interaction model (z-metric ~ poverty_z x C(metric) + shared controls)
        # stacks all five standardised metrics; one TA plot summarises its fit.
        fig, ax = plt.subplots(figsize=(9, 6.5))
        f = _eq_cdiag["fitted"].to_numpy(float)
        e = _eq_cdiag["resid"].to_numpy(float)
        hb = ax.hexbin(f, e, gridsize=55, cmap=_EQ_HEX, bins="log", mincnt=1)
        ax.axhline(0, color="0.4", lw=1)
        tx, ty = _eq_trend(f, e)
        ax.plot(tx, ty, color=_EQ_ACCENT, lw=2.2, label="binned-mean residual")
        ax.set_xlabel("Fitted value (standardised, SD units)")
        ax.set_ylabel("Residual (standardised, SD units)")
        ax.set_title(f"Tukey-Anscombe plot — combined pooled regression ({_EQ_YEAR})", fontsize=STYLE_TITLE)
        ax.legend(loc="upper right", fontsize=8, framealpha=0.85)
        cb = fig.colorbar(hb, ax=ax); cb.set_label("tract-metric count (log)", fontsize=8)
        fig.tight_layout(rect=[0, 0.03, 1, 0.98])
        _pE3 = fig_path("equity_combined_ta.png")
        fig.savefig(_pE3, dpi=150, bbox_inches="tight")
        plt.close(fig)
        print(f"Saved: {_pE3}")

        # ----------------------------------------------------------------
        # E4  (headline) Normal QQ plot of studentised residuals — one per regression
        # ----------------------------------------------------------------
        fig, axes = plt.subplots(2, 3, figsize=(15, 9))
        for ax in axes.flat[len(_EQ_ORDER):]:      # hide unused axes (5 metrics)
            ax.axis("off")
        for ax, m in zip(axes.flat, _EQ_ORDER):
            r = np.sort(_eq_sub(m)["std_resid"].to_numpy(float))
            nq = len(r)
            theo = stats.norm.ppf((np.arange(1, nq + 1) - 0.5) / nq)
            sel = np.linspace(0, nq - 1, 2000).astype(int)      # thin for a light vector plot
            ax.scatter(theo[sel], r[sel], s=5, color="#2c7fb8", alpha=0.6, rasterized=True)
            lim = [min(theo[sel].min(), r[sel].min()), max(theo[sel].max(), r[sel].max())]
            ax.plot(lim, lim, color=_EQ_ACCENT, lw=1.5, ls="--")
            ax.set_title(_EQ_SHORT[m], fontsize=STYLE_PANEL)
            ax.set_xlabel("Theoretical normal quantiles"); ax.set_ylabel("Studentised residual")
        fig.suptitle(f"Normal QQ plots of studentised residuals — one per regression ({_EQ_YEAR})",
                     fontsize=STYLE_TITLE, y=1.0)
        fig.text(0.5, -0.01, "Dashed 45° line = normally distributed residuals.",
                 ha="center", va="top", fontsize=STYLE_ANNOT, color="#555555")
        fig.tight_layout(rect=[0, 0.02, 1, 0.96])
        _pE4 = fig_path("equity_qq_grid.png")
        fig.savefig(_pE4, dpi=150, bbox_inches="tight")
        plt.close(fig)
        print(f"Saved: {_pE4}")

        # ----------------------------------------------------------------
        # E5  (additional) Per-variable diagnostics: partial-regression + residual-vs-fitted
        #     with the scale-location sqrt|std resid| trend folded onto a secondary axis
        #     (former standalone scale-location grid).  One figure per metric.
        # ----------------------------------------------------------------
        _SL_COLOR = "#7b3294"
        for m in _EQ_ORDER:
            s = _eq_sub(m)
            fig, (axP, axR) = plt.subplots(1, 2, figsize=(13, 5.5))

            # Panel 1 — partial-regression (component + residual): the red slope IS the
            # conditional (controlled) poverty effect.
            x = s["poverty_pct"].to_numpy(float); yp = s["partial_resid"].to_numpy(float)
            axP.hexbin(x, yp, gridsize=45, cmap=_EQ_HEX, bins="log", mincnt=1)
            b = float(s["poverty_beta"].iloc[0])
            xr = np.array([x.min(), x.max()])
            axP.plot(xr, yp.mean() + b * (xr - x.mean()), color=_EQ_ACCENT, lw=2,
                     label=f"conditional slope {b:+.4f}/pp")
            axP.set_xlabel("Poverty rate (pp)"); axP.set_ylabel("Partial residual")
            axP.set_title("Partial regression (net of controls)", fontsize=STYLE_PANEL)
            axP.legend(loc="upper right", fontsize=8, frameon=True)

            # Panel 2 — residuals vs. fitted (linearity, primary axis) + scale-location
            # sqrt|std resid| trend (spread, secondary axis) in one graphic.
            f = s["fitted"].to_numpy(float); e = s["resid"].to_numpy(float)
            sl = np.sqrt(np.abs(s["std_resid"].to_numpy(float)))
            axR.hexbin(f, e, gridsize=45, cmap=_EQ_HEX, bins="log", mincnt=1)
            axR.axhline(0, color="0.4", lw=1)
            tx, ty = _eq_trend(f, e)
            ln1, = axR.plot(tx, ty, color=_EQ_ACCENT, lw=2, label="mean residual")
            axR.set_xlabel("Fitted value"); axR.set_ylabel("Residual")
            axR.set_title("Residuals vs. fitted  (+ scale-location)", fontsize=STYLE_PANEL)
            axR2 = axR.twinx()
            sx, sy = _eq_trend(f, sl)
            ln2, = axR2.plot(sx, sy, color=_SL_COLOR, lw=2, ls="--",
                             label=r"$\sqrt{|\mathrm{std\ resid}|}$ (scale-location)")
            axR2.set_ylabel(r"$\sqrt{|\mathrm{studentised\ residual}|}$", color=_SL_COLOR)
            axR2.tick_params(axis="y", labelcolor=_SL_COLOR)
            axR.legend(handles=[ln1, ln2], loc="upper right", fontsize=8, frameon=True)

            fig.suptitle(f"{_EQ_SHORT[m]} — additional regression diagnostics ({_EQ_YEAR})",
                         fontsize=STYLE_TITLE, y=1.0)
            fig.tight_layout(rect=[0, 0.03, 1, 0.96])
            _pEm = fig_path(f"equity_additional_{m}.png")
            fig.savefig(_pEm, dpi=150, bbox_inches="tight")
            plt.close(fig)
            print(f"Saved: {_pEm}")

        # ----------------------------------------------------------------
        # E7  Diagnostic overview (appendix): SE robustness · spatial autocorr. · VIF
        # ----------------------------------------------------------------
        _tov = _eq_tests.set_index("metric").loc[_EQ_ORDER]
        fig, (axT, axM, axV) = plt.subplots(1, 3, figsize=(16, 5.5))
        _yy = np.arange(len(_EQ_ORDER))[::-1]

        # Panel A — |t| of the poverty slope: HC1 vs county-cluster (dumbbell, linear x)
        _thc1 = _tov["t_hc1"].abs().to_numpy(float)
        _tcl  = _tov["t_cluster"].abs().to_numpy(float)
        for yi, a, b in zip(_yy, _thc1, _tcl):
            axT.plot([b, a], [yi, yi], color="0.75", lw=2.5, zorder=1)
        axT.scatter(_thc1, _yy, color="0.45", s=55, zorder=3, label="HC1 robust")
        axT.scatter(_tcl,  _yy, color=_EQ_ACCENT, s=55, zorder=3, label="county-cluster")
        axT.axvline(1.96, color="#2c7fb8", ls="--", lw=1.2, label="|t| = 1.96")
        for yi, b in zip(_yy, _tcl):
            axT.annotate(f"{b:.1f}", (b, yi), textcoords="offset points", xytext=(0, 9),
                         ha="center", fontsize=8, color=_EQ_ACCENT)
        axT.set_xlim(0, max(_thc1.max(), _tcl.max()) * 1.12)
        axT.set_yticks(_yy); axT.set_yticklabels([_EQ_SHORT[m] for m in _EQ_ORDER])
        axT.set_xlabel("|t| of the poverty slope")
        axT.set_title("A · SE robustness — clustering shrinks t\n(all still past |t| = 1.96)", fontsize=STYLE_PANEL)
        axT.legend(loc="lower left", fontsize=8, frameon=True)
        axT.grid(axis="x", alpha=0.25)

        # Panel B — residual spatial autocorrelation (block Moran's I)
        _mI = _tov["moran_I"].to_numpy(float)
        axM.barh(_yy, _mI, color=_EQ_ACCENT, alpha=0.85)
        for yi, v, zz in zip(_yy, _mI, _tov["moran_z"].to_numpy(float)):
            axM.annotate(f"{v:+.3f}  (z={zz:,.0f})", (v, yi), textcoords="offset points",
                         xytext=(5, 0), va="center", fontsize=8)
        axM.axvline(0, color="0.4", lw=1)
        axM.set_xlim(0, _mI.max() * 1.45)
        axM.set_yticks(_yy); axM.set_yticklabels([])
        axM.set_xlabel("Moran's I of residuals  (county-block)")
        axM.set_title("B · Residual spatial autocorrelation\n(all p < 0.001 → county-cluster SE)", fontsize=STYLE_PANEL)
        axM.grid(axis="x", alpha=0.25)

        # Panel C — multicollinearity (VIF of the continuous predictors)
        _vlab = {"poverty_pct": "Poverty rate", "owner_share": "Owner share",
                 "mortgage_share": "Mortgage share", "flood_eal": "Flood EAL (log)",
                 "log_pop": "Log population"}
        _vord = _eq_vif.set_index("predictor")
        _vpred = [p for p in _vlab if p in _vord.index]
        _vv = np.array([float(_vord.loc[p, "vif"]) for p in _vpred])
        _vy = np.arange(len(_vpred))[::-1]
        axV.barh(_vy, _vv, color="#2c7fb8", alpha=0.85)
        for yi, v in zip(_vy, _vv):
            axV.annotate(f"{v:.2f}", (v, yi), textcoords="offset points", xytext=(5, 0),
                         va="center", fontsize=8)
        axV.axvline(5, color="#e08214", ls="--", lw=1.2, label="VIF = 5")
        axV.set_xlim(0, max(6.0, _vv.max() * 1.3))
        axV.set_yticks(_vy); axV.set_yticklabels([_vlab[p] for p in _vpred])
        axV.set_xlabel("Variance inflation factor")
        axV.set_title("C · Multicollinearity (VIF)\n(all < 2 → predictors well separated)", fontsize=STYLE_PANEL)
        axV.legend(loc="lower right", fontsize=8, frameon=True)
        axV.grid(axis="x", alpha=0.25)

        fig.suptitle(f"Equity regressions — diagnostic overview ({_EQ_YEAR})", fontsize=STYLE_TITLE, y=1.02)
        fig.tight_layout(rect=[0, 0.03, 1, 0.95])
        # TODO(step 2 — W6 DIAGNOSTICS FIGURES, from the W6 parquets):
        #   * QQ grids / residuals-vs-fitted / scale-location for model families A
        #     and B, matching the per-model battery 12b already computes;
        #   * PER-REGIME QQ and residuals-vs-fitted for family C, because a threshold
        #     model's residuals must be read below and above tau separately — one
        #     pooled panel averages exactly the difference the model claims exists.
        # These belong in appendix/regression_diagnostics; register each as it lands.
        _pE7 = fig_path("equity_diagnostic_overview.png")
        fig.savefig(_pE7, dpi=150, bbox_inches="tight")
        plt.close(fig)
        print(f"Saved: {_pE7}")


    try:
        _render_equity_figures()
    except FileNotFoundError as _e_eq:
        print(f"Skipped equity figures: {_e_eq}.  Run 12_SQ4_equity.py and "
          "12b_SQ4_robustness.py first.")
    except Exception as _e_eq:
        print(f"Skipped equity figures: {type(_e_eq).__name__}: {_e_eq}")


    # %%
    #############################################################
    # SECTION 8 — CHOROPLETH MAPS
    #############################################################

    # %%
    # =============================================================
    # SHARED DATA: poverty universe (poverty share + NFIP take-up + NRI flood EAL)
    # =============================================================
    # Ported from 16_illustration.py (Block 4). Feeds the two poverty figures below.
    # One row per ACS-valid census tract (poverty_total > 0, territories dropped):
    # poverty share, NFIP policy count (pooled analysis file, 0 if none observed),
    # and NRI flood EAL (CFLD_EALT + IFLD_EALT). Flood risk is present for every
    # tract, so it is never imputed; a national flood percentile is added for context.

    _PROC_DIR_ILL  = os.path.join(BASE_DIR, PROCESSED_DATA_DIR)
    _NFIP_PATH_ILL = os.path.join(_PROC_DIR_ILL, "nfip_sfh_analysis.parquet").replace("\\", "/")
    _ILL_YEAR      = max(YEARS)
    _ACS_PATH_ILL  = os.path.join(_PROC_DIR_ILL, f"acs_analysis_{_ILL_YEAR}.parquet").replace("\\", "/")
    # _NRI_PATH_ILL, _geojson_rings, _CONUS_LON/_CONUS_LAT are hoisted to SETUP (shared
    # with the SQ3 flood-risk map).
    # US territory state FIPS — outside the ACS/NFIP analysis universe (as in 12_SQ4_equity.py).
    _TERRITORY_FIPS = ("60", "66", "69", "72", "78")


    def load_poverty_universe() -> pd.DataFrame:
        """One row per ACS-valid census tract (poverty_total > 0, territories dropped):
    poverty share, NFIP policy count (pooled analysis file, 0 if none observed),
    and NRI flood EAL. Flood risk is present for every tract, so it is never
    imputed. Adds a national flood percentile for context."""
        # flood_eal comes from 08_NRI's TRACT ARTEFACT (2026-08-03), not from a
        # re-addition of CFLD + IFLD off the raw table. FLOOD_EALT is the project's
        # definition of the flood-risk indicator; recomputing it here made this
        # figure and 08_NRI two independent authorities on one quantity.
        _nri_tract_sql = os.path.join(
            _PROC_DIR_ILL, "nri_flood_index_tract.parquet").replace("\\", "/")
        con = duckdb.connect()
        df = con.execute(f"""
        WITH nri AS (
            SELECT lpad(CAST(fips11 AS VARCHAR), 11, '0') AS fips,
                   FLOOD_EALT                             AS flood_eal
            FROM read_parquet('{_nri_tract_sql}')
        ),
        nfip AS (
            SELECT lpad(CAST(censusTract AS VARCHAR), 11, '0') AS fips,
                   COUNT(*) AS n_policies
            FROM read_parquet('{_NFIP_PATH_ILL}')
            WHERE censusTract IS NOT NULL
            GROUP BY 1
        )
        SELECT a.fips11                                   AS censusTract,
               substr(a.fips11, 1, 2)                     AS state_fips,
               a.below_poverty, a.poverty_total,
               100.0 * a.below_poverty / a.poverty_total  AS poverty_pct,
               COALESCE(f.n_policies, 0)                  AS n_policies,
               r.flood_eal
        FROM read_parquet('{_ACS_PATH_ILL}') a
        LEFT JOIN nfip f ON f.fips = a.fips11
        LEFT JOIN nri  r ON r.fips = a.fips11
        WHERE a.poverty_total > 0
          AND substr(a.fips11, 1, 2) NOT IN {_TERRITORY_FIPS}
    """).df()
        con.close()
        df["flood_pctl"] = df["flood_eal"].rank(pct=True) * 100.0
        return df


    _pov = load_poverty_universe()

    with open(os.path.join(RAW_DIR, "geojson-counties-fips.json")) as _fh:
        _counties = json.load(_fh)


    # ONE POVERTY-VS-FLOOD-RISK FIGURE, since 2026-08-03 (author decision).
    # Two figures used to answer the same question from two directions and neither
    # answered it well:
    #   * tract_corr_poverty_vs_flood_risk_by_hazard — a two-series scatter of the
    #     NRI EAL SCORE (0-100) split by CFLD and IFLD margin. It read the raw NRI
    #     table directly, used the per-hazard score rather than the project's own
    #     combined indicator, and drew ~150k semi-transparent dots in which no
    #     density was visible.
    #   * poverty_vs_nri_flood_risk — the hexbin below, on the combined dollar EAL.
    # The consolidated figure is the hexbin, on the combined FLOOD_EALT that
    # 08_NRI defines, and BOTH old stems are retired rather than recycled. See the
    # block further down.



    # %%
    #############################################################
    # FIGURES SQ1 — NATIONAL FIAR LEVELS & DISPERSION (H1)
    #############################################################

    # %%
    # =============================================================
    # FIGURE: US county choropleth of the poverty share
    # =============================================================
    # Ported from 16_illustration.py (Block 5). The tract poverty universe aggregated
    # to the county level and drawn as a choropleth: county poverty share = 100 *
    # sum(below_poverty) / sum(poverty_total) over the county's tracts. County polygons
    # come from data/raw/geojson-counties-fips.json (keyed by 5-digit FIPS); no
    # geopandas needed — the GeoJSON rings feed a matplotlib PolyCollection directly.
    # The map is CONUS-only (Alaska, Hawaii and territories fall outside the lon/lat
    # window) with state outlines for orientation.

    # county poverty share from the tract universe
    _pov["county_fips"] = _pov["censusTract"].str[:5]
    _cagg = _pov.groupby("county_fips")[["below_poverty", "poverty_total"]].sum()
    _cty_pov = (100.0 * _cagg["below_poverty"] / _cagg["poverty_total"]).to_dict()

    _polys, _vals = [], []
    for _feat in _counties["features"]:
        _v = _cty_pov.get(str(_feat["id"]), np.nan)
        for _ring in _geojson_rings(_feat["geometry"]):
            _polys.append(_ring)
            _vals.append(_v)

    _cmap = plt.get_cmap("YlOrRd").copy()
    _cmap.set_bad("#eaeaea")                                   # counties with no tract data
    _vmax = float(np.nanpercentile(np.fromiter(_cty_pov.values(), dtype=float), 98))
    _norm = mcolors.Normalize(vmin=0.0, vmax=_vmax)

    fig, ax = plt.subplots(figsize=(14, 8))
    _pc = PolyCollection(_polys, array=np.ma.masked_invalid(_vals), cmap=_cmap, norm=_norm,
                         edgecolors="white", linewidths=0.04)
    ax.add_collection(_pc)

    # state outlines for orientation
    try:
        with open(os.path.join(RAW_DIR, "us-states.geojson")) as _fh:
            _states_geo = json.load(_fh)
        for _feat in _states_geo["features"]:
            for _ring in _geojson_rings(_feat["geometry"]):
                ax.plot(_ring[:, 0], _ring[:, 1], color="#4d4d4d", lw=0.4, zorder=3)
    except (FileNotFoundError, KeyError, ValueError):
        pass

    ax.set_xlim(*_CONUS_LON); ax.set_ylim(*_CONUS_LAT)
    ax.set_aspect(1.0 / np.cos(np.deg2rad(np.mean(_CONUS_LAT))))   # ~conic aspect for CONUS
    ax.axis("off")
    ax.set_title(f"Poverty share (derived from B17001) by county ({_ILL_YEAR})",
                 fontsize=STYLE_TITLE, pad=12)
    _cb = fig.colorbar(_pc, ax=ax, fraction=0.026, pad=0.01,
                       extend="max" if _pov["poverty_pct"].max() > _vmax else "neither")
    _cb.set_label("Share of population in poverty (%)", fontsize=10)
    _map_path = fig_path("poverty_share_county_map.png")
    fig.savefig(_map_path, dpi=170, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {_map_path}")


    # %%
    # =============================================================
    # FIGURE: US census-tract choropleth of the poverty share
    # =============================================================
    # Tract-level companion to the county map above: identical data (ACS B17001
    # poverty universe), identical palette / CONUS window / colour cap, but one
    # polygon per census TRACT — no county aggregation, so poverty_pct is used
    # directly. Tract polygons come from the Census 2020 cartographic-boundary
    # shapefile (cb_2020_us_tract_500k) that the SECTION 8 premium maps already
    # fetch; reading it needs pyshp, so the block is wrapped and skips cleanly if
    # SECTION 8 was skipped (offline / no pyshp).
    try:
        _tr_sf = _pyshp.Reader(_ensure_census_shp("cb_2020_us_tract_500k", "us_tracts"))
        _tr_pov = dict(zip(_pov["censusTract"], _pov["poverty_pct"]))
        _tr_gi = [f[0] for f in _tr_sf.fields[1:]].index("GEOID")

        _tr_polys, _tr_vals, _tr_nd = [], [], 0
        for _shp, _rec in zip(_tr_sf.iterShapes(), _tr_sf.iterRecords()):
            if _shp is None or _rec is None:
                continue
            _g = str(_rec[_tr_gi]).zfill(11)
            if _g[:2] in _NONCONTIG:                 # AK/HI/territories: outside the CONUS window
                continue
            _v = _tr_pov.get(_g, np.nan)
            if np.isfinite(_v):
                _tr_nd += 1
            _pts = _shp.points; _parts = list(_shp.parts) + [len(_pts)]
            for _i in range(len(_parts) - 1):
                _ring = _pts[_parts[_i]:_parts[_i + 1]]
                if len(_ring) >= 3:
                    _tr_polys.append(np.asarray(_ring, dtype=float))
                    _tr_vals.append(_v)

        _cmap_t = plt.get_cmap("YlOrRd").copy()
        _cmap_t.set_bad("#eaeaea")                   # tracts with no ACS poverty data
        _vmax_t = float(np.nanpercentile(_pov["poverty_pct"].to_numpy(float), 98))
        _norm_t = mcolors.Normalize(vmin=0.0, vmax=_vmax_t)

        fig, ax = plt.subplots(figsize=(14, 8))
        # ~73k CONUS tracts: no polygon borders, they would drown the fill at this scale
        _pc_t = PolyCollection(_tr_polys, array=np.ma.masked_invalid(_tr_vals),
                               cmap=_cmap_t, norm=_norm_t, edgecolors="none")
        ax.add_collection(_pc_t)

        # state outlines for orientation (same source as the county map)
        try:
            with open(os.path.join(RAW_DIR, "us-states.geojson")) as _fh:
                _states_geo = json.load(_fh)
            for _feat in _states_geo["features"]:
                for _ring in _geojson_rings(_feat["geometry"]):
                    ax.plot(_ring[:, 0], _ring[:, 1], color="#4d4d4d", lw=0.4, zorder=3)
        except (FileNotFoundError, KeyError, ValueError):
            pass

        ax.set_xlim(*_CONUS_LON); ax.set_ylim(*_CONUS_LAT)
        ax.set_aspect(1.0 / np.cos(np.deg2rad(np.mean(_CONUS_LAT))))   # ~conic aspect for CONUS
        ax.axis("off")
        ax.set_title(f"Poverty share (derived from B17001) by census tract ({_ILL_YEAR})",
                     fontsize=STYLE_TITLE, pad=12)
        _cb = fig.colorbar(_pc_t, ax=ax, fraction=0.026, pad=0.01,
                           extend="max" if _pov["poverty_pct"].max() > _vmax_t else "neither")
        _cb.set_label("Share of population in poverty (%)", fontsize=10)
        fig.text(0.5, 0.045, "Grey = no ACS poverty data.",
                 ha="center", va="bottom", fontsize=STYLE_ANNOT, color="#555555")
        _tmap_path = fig_path("poverty_share_tract_map.png")
        fig.savefig(_tmap_path, dpi=170, bbox_inches="tight")
        plt.close(fig)
        print(f"Saved: {_tmap_path}  ({_tr_nd:,} tracts with data)")
    except Exception as _e_tr:                       # incl. NameError: SECTION 8 skipped -> no pyshp helpers
        print(f"Skipped poverty tract map: {type(_e_tr).__name__}: {_e_tr}")


    # %%
    # =============================================================
    # FIGURE: poverty share within each national income tercile
    # =============================================================
    # Three pies, one per CANONICAL national income tercile: of all the people
    # living in that tercile's tracts, what share are below the poverty line?
    #
    # The unit is PEOPLE, not tracts. below_poverty and poverty_total are summed
    # over the tercile's tracts and the pie is the ratio of those sums, so a large
    # tract counts for more than a small one — which is what "share of the
    # population in poverty" means. A mean of tract-level poverty rates would
    # answer a different question (the average TRACT's rate) and would be the
    # wrong one for a figure about how many people are poor.
    #
    # Terciles use the same canonical cuts as the tract maps in SQ3, read from the
    # same artefact; "low income" is one pair of dollar figures across the thesis.
    _pie_terc_inc = pd.read_parquet(
        os.path.join(RAW_DIR, f"acs_B19013_{_TERC_YEAR}.parquet"),
        columns=["fips11", "median_hh_income"])
    _pie_terc_inc = _pie_terc_inc.dropna(subset=["fips11", "median_hh_income"])
    _pie_terc_inc = _pie_terc_inc[_pie_terc_inc["median_hh_income"] > 0].copy()
    _pie_terc_inc["fips11"] = _pie_terc_inc["fips11"].astype(str).str.zfill(11)
    _pie_terc_inc["tercile"] = np.where(
        _pie_terc_inc["median_hh_income"] <= _TERC_LO, "low",
        np.where(_pie_terc_inc["median_hh_income"] <= _TERC_HI, "medium", "high"))

    _pie_pov = _pov[["censusTract", "below_poverty", "poverty_total"]].merge(
        _pie_terc_inc[["fips11", "tercile"]],
        left_on="censusTract", right_on="fips11", how="inner")
    _pie_agg = _pie_pov.groupby("tercile")[["below_poverty", "poverty_total"]].sum()

    # Poverty in a neutral DARK, non-poverty light: the slice the figure is about
    # carries the weight, and the palette stays out of TERCILE_COLORS' way — the
    # tercile is named by the coloured title word, the wedges are the outcome.
    _PIE_POV_DARK, _PIE_POV_LIGHT = "#3f4a56", "#dfe4ea"

    fig, axes = plt.subplots(1, 3, figsize=(15, 5.6))
    for _ax_p, _g in zip(axes, ["low", "medium", "high"]):
        _below = float(_pie_agg.loc[_g, "below_poverty"])
        _total = float(_pie_agg.loc[_g, "poverty_total"])
        _above = _total - _below
        _ax_p.pie(
            [_below, _above],
            colors=[_PIE_POV_DARK, _PIE_POV_LIGHT],
            startangle=90, counterclock=False,
            autopct=lambda p: f"{p:.1f}%",
            pctdistance=0.68,
            wedgeprops=dict(edgecolor="white", linewidth=1.2),
            textprops=dict(fontsize=11, color="#111111", weight="bold"),
        )
        _ax_p.set_title(f"{_g.capitalize()} income\n"
                        f"{_below:,.0f} of {_total:,.0f} people in poverty",
                        fontsize=STYLE_PANEL, color=TERCILE_COLORS[_g],
                        fontweight="bold")
        _ax_p.set_aspect("equal")

    fig.legend(handles=[
        mpatches.Patch(color=_PIE_POV_DARK,  label="Below the poverty line"),
        mpatches.Patch(color=_PIE_POV_LIGHT, label="At or above the poverty line"),
    ], loc="lower center", ncol=2, frameon=False, fontsize=STYLE_LEGEND,
        bbox_to_anchor=(0.5, -0.01))
    fig.suptitle(f"Share of population in poverty by income tercile ({_ILL_YEAR})",
                 fontsize=STYLE_TITLE, y=1.02)
    # ANNOTATION ASSERT: each pie prints its own share, and the three counts are
    # printed in the panel titles. The three terciles must partition the tracts
    # the figure claims to cover — a merge that silently dropped tracts would
    # leave three plausible pies describing a subset nobody named.
    _assert_drawn("poverty_share_by_income_tercile", "people covered by the three pies",
                  float(_pie_agg["poverty_total"].sum()),
                  float(_pie_pov["poverty_total"].sum()), tol=0.0)
    fig.tight_layout(rect=[0, 0.03, 1, 0.97])
    _pie_pov_path = fig_path("poverty_share_by_income_tercile.png")
    fig.savefig(_pie_pov_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {_pie_pov_path}")
    for _g in ["low", "medium", "high"]:
        _b, _t = float(_pie_agg.loc[_g, "below_poverty"]), float(_pie_agg.loc[_g, "poverty_total"])
        print(f"  {_g:<7} poverty share {_b / _t * 100:5.2f}%  ({_b:,.0f} of {_t:,.0f})")


    # %%
    # =============================================================
    # FIGURE: tract-level correlation — poverty share vs flood risk
    # =============================================================
    # THE consolidated poverty-vs-flood figure (2026-08-03), replacing both
    # poverty_vs_nri_flood_risk and tract_corr_poverty_vs_flood_risk_by_hazard.
    # Every ACS-valid tract's poverty share (x) against the project's flood-risk
    # indicator (y) = FLOOD_EALT, coastal + inland expected annual loss, read from
    # 08_NRI's tract artefact — the same measure the equity regression controls
    # for, and the same one the SQ3 maps draw.
    #
    # Hexbin, not a scatter: ~80k tracts as semi-transparent dots showed no
    # density, which is what the retired by-hazard figure spent its canvas on.
    # Flood EAL is heavily right-skewed with an exact-zero point mass (no-flood
    # tracts), so it enters as log1p; the reported Spearman rho is rank-based and
    # unaffected by that transform. A poverty-decile binned mean makes the
    # national gradient legible over the cloud.

    _xp = _pov["poverty_pct"].to_numpy(float)
    _fe = _pov["flood_eal"].to_numpy(float)
    _yl = np.log1p(_fe)

    _r_pearson, _p_pearson = stats.pearsonr(_xp, _yl)     # linear assoc. on the log scale
    _rho, _p_spear = stats.spearmanr(_xp, _fe)            # rank assoc. (== on log), scale-free

    # poverty-decile binned mean of log1p(flood EAL)
    _edges = np.unique(np.quantile(_xp, np.linspace(0, 1, 11)))
    _bx, _by = [], []
    for _lo_e, _hi_e in zip(_edges[:-1], _edges[1:]):
        _sel = (_xp >= _lo_e) & (_xp <= _hi_e)
        if _sel.any():
            _bx.append(float(_xp[_sel].mean())); _by.append(float(_yl[_sel].mean()))

    fig, ax = plt.subplots(figsize=(9.5, 6.5))
    _hb = ax.hexbin(_xp, _yl, gridsize=55, cmap="Blues", bins="log", mincnt=1)
    _m, _b = np.polyfit(_xp, _yl, 1)
    _xr = np.array([_xp.min(), _xp.max()])
    ax.plot(_xr, _m * _xr + _b, color="#c0392b", lw=2.0,
            label=f"OLS fit  (Pearson r = {_r_pearson:+.2f})")
    ax.plot(_bx, _by, color="#08519c", lw=2.2, marker="o", ms=5,
            label="poverty-decile mean")
    ax.set_xlabel("Share of population in poverty (%)")
    ax.set_ylabel("NRI flood risk — log(1 + coastal+inland flood EAL in $)")
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.0f}%"))
    ax.set_title("Tract-level correlation: Poverty Share vs Flood Risk",
                 fontsize=STYLE_TITLE)
    ax.legend(loc="upper right", fontsize=STYLE_LEGEND, framealpha=0.9)
    # rho, large and plain — the number this figure exists to report.
    ax.text(0.03, 0.97, f"ρ = {_rho:+.2f}", transform=ax.transAxes,
            va="top", ha="left", fontsize=26, fontweight="bold", color="#1f3b6f")
    ax.text(0.03, 0.855,
            f"Spearman, p {'< 0.001' if _p_spear < 1e-3 else f'= {_p_spear:.3f}'}"
            f"   (n = {len(_pov):,} tracts)",
            transform=ax.transAxes, va="top", ha="left",
            fontsize=STYLE_ANNOT, color="#4a545d")
    # ANNOTATION ASSERT: rho is drawn at 26pt and is the figure's headline, so the
    # drawn value is checked against a recomputation on the same two columns. It
    # is computed in this file rather than read from a table — there is no SQ4
    # artefact carrying it — so the check is that the number on the image is the
    # number the console reports and the caption's sign claim is built on.
    _rho_chk, _ = stats.spearmanr(_pov["poverty_pct"].to_numpy(float),
                                  _pov["flood_eal"].to_numpy(float))
    _assert_drawn("tract_corr_poverty_vs_flood_risk", "Spearman rho",
                  _rho, float(_rho_chk), tol=1e-12)
    _cb = fig.colorbar(_hb, ax=ax); _cb.set_label("tract count (log)", fontsize=9)
    # THE SIGN NEEDS SAYING. rho is negative, and read carelessly that says poor
    # tracts face less flood hazard. What EAL measures is expected annual loss in
    # DOLLARS, which scales with the value of what is exposed; a high-poverty
    # tract holds less insurable value, so it books a smaller dollar loss at the
    # same physical hazard. The figure is about exposure value, not about who
    # floods.
    fig.text(0.5, -0.02,
             "Dollar EAL measures insurable value at risk, so high-poverty tracts "
             "show lower dollar losses at the same physical hazard.",
             ha="center", va="top", fontsize=STYLE_SUBTITLE, color="#4a545d")
    fig.tight_layout(rect=[0, 0.02, 1, 1])
    _corr_path = fig_path("tract_corr_poverty_vs_flood_risk.png")
    fig.savefig(_corr_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {_corr_path}")
    print(f"  poverty vs. flood EAL: Pearson r(log) = {_r_pearson:+.3f}, Spearman rho = {_rho:+.3f}")


    # %%
    #############################################################
    # SECTION 9 — FIAR DOSE-RESPONSE GRADIENT
    #############################################################

    # %%
    # =============================================================
    # FIGURE: FIAR x coverage-response dose-response gradient
    # =============================================================
    # Moved from 09_SQ1_national.py (Part 2). One figure per (FIAR definition x
    # outcome): the policy-weighted mean response per FIAR decile bin (y, x100)
    # against the bin's policy-weighted median FIAR (x, in %), one line + 95%
    # county-cluster-bootstrap CI-whisker series per scope. Reads the gradient CSV
    # that 09c writes (compute_gradient); skipped with a notice if it is absent.
    # D-RULE move (2026-08-02): 09c's results live under output/tables/sq1/response/.
    # This reader is the one that kept them in data/processed; it moved with them.
    _FIAR_RESPONSE_GRADIENT_CSV = os.path.join(
        BASE_DIR, "output", "tables", "sq1", "response", "fiar_response_gradient.csv")
    # The indicator codes are not expanded in the title any more (2026-08-03): the
    # title names the pairing, the y-axis says what the mean is of and which way is
    # worse, and CER/CDI/DII are defined once for the whole thesis in the SQ2
    # chapter rather than re-expanded on every figure that mentions them.
    _FIAR_RESPONSE_COLORS = {"NATIONAL": "#1f3b6f", "FL": "#c1440e", "AZ": "#2e7d32"}

    if not os.path.exists(_FIAR_RESPONSE_GRADIENT_CSV):
        print(f"SKIPPED fiar_response gradient figures: "
          f"{os.path.basename(_FIAR_RESPONSE_GRADIENT_CSV)} not found "
          f"(run 09c_FIAR_response_link.py first).")
    else:
        _grad_all = pd.read_csv(_FIAR_RESPONSE_GRADIENT_CSV)
        _yr_lo, _yr_hi = min(YEARS), max(YEARS)
        for (_fdef, _outcome), _g_all in _grad_all.groupby(["fiar_definition", "outcome"]):
            fig, ax = plt.subplots(figsize=(8.5, 5.5))
            for _scope, _g in _g_all.groupby("scope"):
                _g = _g.sort_values("fiar_pw_median")
                _x = _g["fiar_pw_median"].to_numpy() * 100.0
                _y = _g["y_pw_mean"].to_numpy() * 100.0
                _lo = (_g["y_pw_mean"] - _g["y_pw_ci_lo"]).abs().to_numpy() * 100.0
                _hi = (_g["y_pw_ci_hi"] - _g["y_pw_mean"]).abs().to_numpy() * 100.0
                ax.errorbar(_x, _y, yerr=[_lo, _hi], fmt="o-", capsize=3,
                            color=_FIAR_RESPONSE_COLORS.get(_scope), label=_scope,
                            markersize=5, linewidth=1.6, alpha=0.9)
            ax.axhline(0.0, color="grey", linewidth=0.8, linestyle="--", alpha=0.7)
            # The x-axis says what the reader is looking at — FIAR, in percent.
            # That each plotted x is its BIN'S policy-weighted median is a fact
            # about how the series was built, not about what the axis measures,
            # and it belongs in the caption and in this comment rather than in the
            # axis label: an axis label naming the estimator instead of the
            # quantity makes the reader decode before they can read.
            ax.set_xlabel("FIAR (%)")
            # DII_SIGN harmonisation, unchanged: all three outcomes are signed in
            # the artefact so that HIGHER = MORE EROSION, and this wording says so
            # in words rather than leaving "positive = adverse" to be mapped onto
            # coverage by the reader. Nothing about the DATA's sign is touched
            # here; only how the axis describes it.
            ax.set_ylabel(f"Mean {_outcome} across tracts in bin (policy-weighted)\n"
                          f"higher values = greater coverage erosion")
            ax.set_title(f"FIAR × {_outcome} affordability-response gradient "
                         f"({_yr_lo}→{_yr_hi})")
            ax.legend(title="Scope", frameon=False)
            ax.grid(True, alpha=0.25)
            fig.tight_layout()
            # PNG only since 2026-08-03 (author decision) — see the note at the
            # SQ3 distribution figure. The loop over ("png", "pdf") that used to
            # stand here is why the registry is keyed on filename STEMS; the
            # keying stays, because it is what lets one entry route a name
            # regardless of extension, but nothing writes a second extension now.
            _out = fig_path(f"fiar_response_{_outcome}_{_fdef}.png")
            fig.savefig(_out, dpi=150, bbox_inches="tight")
            plt.close(fig)
            print(f"Saved: {_out}")


    print("\nScript finished.")


    # %%


if __name__ == "__main__":
    main()
