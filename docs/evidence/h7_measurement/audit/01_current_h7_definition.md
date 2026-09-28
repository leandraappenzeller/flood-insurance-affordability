# 01 — What the current H7 actually computes

**DIAGNOSTIC — NOT FOR THESIS REPORTING.** Agent reconstruction of the H7a/H7b
code as implemented on `sq-analysis` at commit `29a22d3`, read line by line from
`src/11_SQ3_equity.py` (Section H7a, lines 4995–5421; Section H7b, lines
5422–5601) and every helper it calls. Nothing here is inferred from intent: each
statement names the line that produces it. No production file was modified.

---

## 1. Sample

| item | value |
|---|---|
| source | `data/processed/fiar_tract_B19013_2024.parquet` (`FIAR_PANEL`, line 296) |
| rows asserted | `FIAR_PANEL_EXPECTED_N = 25_486` (line 305); a different count is a hard failure |
| filter applied in `_h7a_panel()` | `hh_total > 0` — **no-op**, all 25,486 tracts already satisfy it (verified) |
| analysis tracts | **25,486** |
| geography | harmonised tract GEOIDs; 24,853 direct ACS matches, **633 vintage-rescued** retired 2010 tracts (631 `pure_split`, 2 `one_to_one`) |
| Connecticut | 285 tracts; 282 on 2022 planning-region GEOIDs, 3 vintage-rescued legacy-county GEOIDs |
| income group | added from `_income_cuts()` (line 910), used **only** in the illustrative tercile decomposition |

## 2. Variables

| symbol | column | definition | units |
|---|---|---|---|
| Premium_t | `median_premium` | `MEDIAN(policyCost)` over the tract's in-force policies (`07_acs_nfip_match.py:729`); policyCost = calculated premium + reserve fund + fees | USD / year |
| — | `mean_premium` | `AVG(policyCost)`; used **only** in the non-confirmatory Step-E row | USD / year |
| Median_t | `median_hh_income` | ACS **B19013** 5-year median household income, vintage 2024 (= ACS 2020–2024). For the 633 rescued tracts it is *not* published B19013 but a grouped-data median interpolated from the summed B19001 brackets of the tract's 2020 successors (`07_acs_nfip_match.py:1086`) | USD / year |
| n_k | `hh_lt10k … hh_200k_plus` | ACS **B19001** household counts, 16 brackets, `B19001_002E…B19001_017E` | households |
| N_t | `hh_total` | `B19001_001E`; equals the sum of the 16 brackets exactly in all 25,486 tracts (max abs diff 0.0) | households |
| FIAR_t | `FIAR_median` | `median_premium / median_hh_income` (`sq1_core.compute_fiar_ratios`) | ratio |
| b | reference | `read_h7_reference()` reads row `year=2024, weighting=policy_count, statistic=P50` from `output/tables/sq1/primary/02_fiar_distribution_2024.csv` → **b = 0.0096173779978236 (0.9617 %)** | ratio |

The reference is the **national 2024 policy-weighted median FIAR**, declared
explicitly as an empirical relative marker and *not* a normative affordability
threshold (module comment, lines 5006–5008). Exactly one row must match; zero or
several raise.

## 3. Bracket geometry

`B19001_EDGE_LO` / `B19001_EDGE_HI` (lines 5055–5065), index-aligned with
`core_stats.B19001_COLS`:

```
[0,10k) [10,15) [15,20) [20,25) [25,30) [30,35) [35,40) [40,45) [45,50)
[50,60) [60,75) [75,100) [100,125) [125,150) [150,200) [200,300)k
```

The last bracket is published as **open-ended ($200,000 or more)**; the
$300,000 upper edge is an assumption chosen so the bracket midpoint equals the
$250,000 convention used elsewhere in the project. Verified: the 16 edge
midpoints equal `core_stats.B19001_MIDPOINTS` exactly.

## 4. The two quantities

### 4.1 Household side (HBS)

Income cutoff, per tract:

```
Y*_t  =  median_premium_t / b
```

A household in tract *t* is above the reference iff

```
median_premium_t / Income_h  >  b     <=>     Income_h  <  Y*_t
```

`bracket_mass_below(counts, y_star)` (line 5152) computes the mass below Y* as

```
mass_t  =  SUM_k  n_kt * clip( (Y*_t - lo_k) / (hi_k - lo_k), 0, 1 )
```

i.e. brackets wholly below Y* contribute in full, the bracket containing Y*
contributes the linear fraction (**households assumed uniformly distributed
inside it** — an assumption, stated as such in the code and the output), and
brackets above contribute nothing.

The national statistic (`_h7a_shares`, line 5169) is

```
HBS  =  [ SUM_t  mass_t * (w_t / N_t) ]  /  SUM_t w_t
```

With the confirmatory weights `w_t = hh_total_t = N_t` this collapses to the
simple ratio `SUM_t mass_t / SUM_t N_t`. With Step-E's `w_t = n_policies_t` it
becomes a policy-weighted mean of the tract-level shares `mass_t / N_t`.

### 4.2 Tract side

```
classification share  =  [ SUM_t  w_t * 1{ FIAR_median_t > b } ]  /  SUM_t w_t
```

**Both sides use the same weights, the same premium basis and the same fixed
reference**, so the difference is about the unit of classification alone.

### 4.3 The reported quantities

```
delta        =  HBS  -  classification share
```

| quantity | published value | reproduced by this audit |
|---|---|---|
| HBS | 0.5079899106680019 | identical (diff 0.0) |
| tract classification share | 0.5089160645001409 | identical (diff 0.0) |
| delta | −0.0009261538321390 | identical (diff 9.4e−18) |
| Step-E HBS (mean premium × policy weights) | 0.5550988488107025 | identical |

## 5. Inequality and edge conventions, as implemented

| situation | implemented behaviour |
|---|---|
| household income exactly = Y* | **not** counted as above the reference. The interpolation counts mass strictly below Y*; a bracket whose upper edge equals Y* contributes in full, one whose lower edge equals Y* contributes nothing |
| tract median exactly = Y* (FIAR = b) | **not** classified above the reference (`>` is strict, line 5183) |
| Y* ≤ 0 | mass 0 (cannot arise: premiums are strictly positive) |
| Y* ≥ top edge ($300,000) | every household counted (clip at 1) |
| zero-count bracket | contributes 0; no division by zero |
| missing values | none arise — the panel has no missing bracket counts, no `hh_total ≤ 0`, and every premium and income is finite |

The two forms of the tract rule are **algebraically identical**: for
Premium_t > 0, Median_t > 0, b > 0,

```
Premium_t / Median_t > b   <=>   Median_t < Premium_t / b = Y*_t
```

Verified numerically on all 25,486 tracts: **0 disagreements**.

## 6. Inference (H7a only)

| item | implementation |
|---|---|
| resampling unit | county (`fips[:5]`), resampled as complete blocks with replacement, all 2,013 counties per draw |
| draws | `H7A_N_BOOT = 2000` (smoke: 100), `H7A_SEED = 42` |
| what is resampled | tract composition only. `reference_fiar` is bound once as a scalar before the loop and never re-estimated |
| p-value | one-sided, plus-one: `p = (1 + #{draw ≤ 0}) / (1 + B)` |
| interval | percentile 2.5 / 97.5 of the draws |
| multiplicity | Holm on a family of size 1 — the identity |
| published | p = 0.5772, CI [−0.01338, +0.01187], verdict "not supported" |

## 7. H7b as implemented

Sample: the **11,616** tracts with `FIAR_median ≤ b` (of 25,486).

```
overlooked_share_t  =  bracket_mass_below(counts_t, Y*_t)  /  hh_total_t
distance_pct_t      =  100 * (median_hh_income_t - Y*_t) / Y*_t        (income space)
bracket_cv_t        =  CV of household income using B19001 bracket MIDPOINTS
bracket_entropy_t   =  Shannon entropy (nats) of the 16 bracket shares
```

Reported as household-weighted mean `overlooked_share` per (distance bin ×
CV tercile) cell, plus one descriptive county-clustered OLS
`overlooked ~ bracket_cv + distance_pct`. Nothing in H7b is masked in smoke and
no verdict is attached.

**Note on the H7b sample definition.** `overlooked_share_t` is exactly `h_t(b)`
of the audit's notation, and it is computed *only* on tracts the median rule does
not call burdened — that is, H7b already reports the tract-level ingredient of
**U(b)**, but never aggregates it into a national quantity and never places the
over-classified counterpart **O(b)** beside it. That missing counterpart is the
subject of `05_cancellation_decomposition.csv`.

## 8. Correspondence to the audit's notation

| audit symbol | current H7 name | relation |
|---|---|---|
| Y*_t(b) | `y_star` | identical |
| h_t(b) | `overlooked_share` (H7b), `mass_t / N_t` (H7a) | identical |
| H(b) | `hbs` | identical at b = the H7 reference |
| T(b) | `tract_classification_share` | identical |
| H(b) − T(b) | `delta` | identical |
| U(b) | — | **not computed anywhere in production** |
| O(b) | — | **not computed anywhere in production** |
| MR(b), OR(b), D(b) | — | **not computed anywhere in production** |
