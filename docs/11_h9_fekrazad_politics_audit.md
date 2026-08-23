# Fekrazad × CRS political-context diagnostic (SQ3 H9)

**Diagnostic only.** No canonical code, output or figure was modified; nothing
committed; the frozen figure pipeline untouched. Every model here is temporary
and exploratory. Path note: the brief suggested `docs/diagnostics/`; this
repository keeps documentation flat in `docs/` with a stage prefix, so this file
follows that convention (as does `11_h9_crs_research_design_audit.md`).

---

## 1. Provenance

Branch `sq-analysis`, HEAD `29a22d3`, Python 3.12.13. Downloaded data kept in
the gitignored `data/diagnostic/fekrazad/`; diagnostic tables in
`output/tables/diagnostics/h9_politics/`; working scripts in the session
scratchpad.

## 2. Source verification

| | |
|---|---|
| paper | Fekrazad, A. (2025), *A dataset of US precinct votes allocated to Census geographies with precision*, **Scientific Data 12:794**, DOI `10.1038/s41597-025-05140-3` |
| dataset | Harvard Dataverse, DOI `10.7910/DVN/Z8TSH3`, *Reallocating U.S. Election Results from Precincts to Census Geographies* |
| version | **2.0**, released 2025-04-22 |
| licence | **CC0 1.0** (public-domain dedication) |
| code | https://github.com/fekrazad/precinct-to-census-mapping |

Dataverse metadata was read through the JSON API (the HTML page is JS-rendered
and returns nothing to a fetcher).

**Limitation, stated plainly.** The published article could not be retrieved
from this environment: `nature.com` redirects to an identity provider and the
PMC mirror (`PMC12081601`) is behind a reCAPTCHA. **I therefore cannot quote the
paper's numeric validation metrics.** What is established from the abstract and
dataset is qualitative: votes within a precinct are allocated in proportion to
household population, with population distributed from block groups to precinct
fractions by the **Regional Land Cover Regression (RLCR)** method, and RLCR is
reported to outperform the surface-area and imperviousness alternatives across
several error metrics in validation against census blocks and voter-level data.
Anyone citing specific validation figures must read the paper directly.

§18 below supplies direct evidence for *this* application, which is arguably the
more relevant test.

## 3. Exact file selected

Two combined files exist alongside 49 per-state archives:

| file | Dataverse id | bytes | md5 | verified |
|---|---|---|---|---|
| `000 Contiguous USA - Main Method.zip` | 11111135 | 111,351,274 | `4eb4e74bb0dab3b208d375f59b4eae76` | ✔ matched |
| `001 Contiguous USA - Alternative Methods.zip` | 11111134 | 222,065,223 | `bd2cb41d0202b31b1e6fc9d2c1329ceb` | ✔ matched |

Selected: **`Contiguous USA - Main Method/Census Tracts/tracts-2020-RLCR.csv`**
(68,043,191 bytes, **83,648 rows**, 538 columns). The archive also carries block
groups and ZCTAs, and 2016 alongside 2020. There is **no 2024 file** — consistent
with the paper's stated future expansion.

The 49 per-state archives are `010 AL` … `560 WY` plus `110 DC`: 48 conterminous
states + DC. **There is no `020 AK` and no `150 HI` file anywhere in the
dataset** — the exclusion is total, not merely absent from the combined file.

## 4. Election variables

Identified from the data, not from the paper's naming description. 46 columns
begin `G20PRE`:

* **`G20PRERTRU`** — Trump
* **`G20PREDBID`** — Biden
* 44 others (`G20PRELJOR` Jorgensen, `G20PREGHAW` Hawkins, `G20PREOWRI`
  write-in, and a long tail of state-specific minor candidates)

Identifier/ancillary columns: `tract_GEOID`, `tract_state_fp`,
`tract_county_fp`, `tract_population`, `tract_hh_population`, `tract_land_area`,
`tract_water_area`, `num_precincts_contributing`.

Validation: Trump NaN 0, Biden NaN 0, no negative values, **0 rows** where the
presidential total is less than Trump + Biden. Blank cells mean "candidate not on
that state's ballot" and are treated as absent, not zero (`min_count=1`).
**79,825 of 83,648 Trump values are non-integer** — a direct confirmation that
these are allocated estimates, not counts.

## 5. Trump-share construction

| measure | n | mean | sd | p5 | p25 | p50 | p75 | p95 | exact 0 | exact 1 |
|---|---|---|---|---|---|---|---|---|---|---|
| A two-party share | 82,775 | 0.4632 | 0.2217 | 0.0850 | 0.2939 | 0.4708 | 0.6363 | 0.8151 | 14 | 2 |
| B all-presidential share | 82,775 | 0.4548 | 0.2183 | 0.0838 | 0.2880 | 0.4617 | 0.6245 | 0.8027 | 14 | 2 |
| C two-party margin | 82,775 | −0.0735 | 0.4434 | −0.8300 | −0.4122 | −0.0584 | 0.2726 | 0.6303 | 7 | 2 |

873 tracts have a zero/undefined two-party denominator.

Correlations: A↔B **0.99977**, A↔C **1.00000** (C is an affine transform of A:
margin = 2·share − 1). The three are interchangeable in practice.

**Recommended: A, `trump_two_party_share`.** It is bounded [0,1], directly
interpretable, and the standard construction. B is the same thing with third-party
noise in the denominator that varies by state ballot access; C is A rescaled and
adds nothing.

## 6. Geography / GEOID vintage

All 83,648 GEOIDs are 11 characters, all unique, and the embedded state FIPS
matches `tract_state_fp` for every row. 49 distinct state FIPS.

Connecticut appears under **`09001`–`09015`**, i.e. **legacy county-equivalent
GEOIDs = 2020 Census tract vintage, pre-2022 planning-region reorganisation**.

## 7. Connecticut harmonisation

**Required — direct matching fails completely.**

| | tracts |
|---|---|
| CT tracts in Fekrazad | 883 |
| CT match to SQ3 **before** harmonisation | **0** |
| mapped by `core_geo.harmonize_ct_tracts` | 879 |
| unmapped | 4 |
| CT match to SQ3 **after** harmonisation | **282** |

The 4 unmapped GEOIDs are exactly the documented water tracts
(`09001990000`, `09007990100`, `09009990000`, `09011990100`), which `core_geo`
deliberately leaves alone. The **existing** mapping was used unchanged; no new
crosswalk was invented and `core_geo` was not modified.

## 8. Geographic coverage (measured)

| | |
|---|---|
| Fekrazad jurisdictions | 49 |
| SQ3 jurisdictions | **51** |
| DC (11) | **present in both** |
| AK (02) | **absent from Fekrazad** |
| HI (15) | **absent from Fekrazad** |
| territories | absent from both |
| SQ3 states missing from Fekrazad | **`02`, `15` only** |
| Fekrazad states missing from SQ3 | none |

**The SQ3 universe is NOT CONUS-only** — verified directly: 51 jurisdictions with
AK and HI present. The political extension does require a restricted sample.

## 9. Join rates

| sample | n | matched | % | states | policies | % of policies |
|---|---|---|---|---|---|---|
| NFIP-positive / H9a | 62,750 | 62,346 | **99.36%** | 48 | 2,405,266 | **99.67%** |
| H9b credited | 27,440 | 27,094 | **98.74%** | 47 | 1,955,492 | 99.66% |

Unmatched (404 tracts): **Alaska 115, Hawaii 288, other 1** (a single Kentucky
tract). **Connecticut: 0 unmatched** after harmonisation.

*Reconstruction note:* the panel was rebuilt read-only from
`acs_analysis_2024.parquet` + the NRI artefact, giving 62,750 tracts against the
canonical H9 fit of 62,727 (+23). SQ3 was not rerun. The difference is immaterial
for a diagnostic but means these numbers are not the canonical sample.

## 10. AK/HI restriction

Losing AK+HI costs **0.64% of tracts and 0.33% of policies**.

## 11. Full vs CONUS baseline — the mandatory decomposition

**H9a** — CRS-credit share, fractional logit, APE in share units per +1pp poverty:

| model | n | clusters | states | poverty APE | se | t | Trump |
|---|---|---|---|---|---|---|---|
| **A** full geography | 62,750 | 2,915 | 50 | −0.002810 | 0.000663 | −4.24 | — |
| **B** CONUS-restricted | 62,346 | 2,896 | 48 | −0.002822 | 0.000664 | −4.25 | — |
| **C** + Trump share | 62,346 | 2,896 | 48 | **−0.004576** | 0.000598 | −7.65 | −0.5883 (se 0.0425) |

**H9b** — strength = 10 − mean class, OLS, class units per +1pp poverty:

| model | n | clusters | states | poverty coef | se | t | Trump |
|---|---|---|---|---|---|---|---|
| **A** full geography | 27,440 | 844 | 49 | −0.004730 | 0.003137 | −1.51 | — |
| **B** CONUS-restricted | 27,094 | 835 | 47 | −0.004771 | 0.003143 | −1.52 | — |
| **C** + Trump share | 27,094 | 835 | 47 | **−0.009433** | 0.003875 | −2.43 | −1.0215 (se 0.2994) |

**A → B: no material change.** The sample restriction moves the poverty estimate
by 0.4% (H9a) and 0.9% (H9b). Dropping AK/HI is not doing any work.

**B → C: substantial.** Conditioning on political context roughly doubles the
poverty gradient in both margins (H9a −0.0028 → −0.0046; H9b −0.0048 → −0.0094).
Poverty and Trump share are *negatively* correlated within state (−0.24) while
both are negatively associated with CRS credit, so they partly offset until both
are in the model.

**Note for H9b:** under the B1 control set the poverty gradient on strength is
**not statistically distinguishable from zero** (t = −1.51) until Trump share is
added. The legacy-control result (+0.0062 on mean class, p = 0.021) does not
survive the move to B1. That is a finding about H9b's fragility, independent of
politics.

## 12. Trump main effect — p25 → p75 contrast

Trump two-party share: p25 = 0.3441, p50 = 0.5033, p75 = 0.6530 (Δ = 0.3090).

* **H9a**: −0.1818 share points, 95% CI [−0.2075, −0.1560] — i.e. **−18.2
  percentage points** of the CRS-credit share across the interquartile range.
* **H9b**: −0.3156 class units of strength, 95% CI [−0.4969, −0.1343].

Both are **descriptive associations**, conditional on B1 and State FE. Neither is
causal.

## 13. Poverty × Trump interaction (exploratory)

| | interaction | at p25 | at p50 | at p75 |
|---|---|---|---|---|
| H9a (index scale) | −0.0654 (se 0.0023) | −0.0248 (t −6.32) | −0.0352 (t −9.87) | −0.0450 (t −10.29) |
| H9b (class units) | −0.0205 (se 0.0096) | −0.0091 (t −2.34) | −0.0124 (t −3.35) | −0.0155 (t −3.81) |

The poverty gradient is **steeper in higher-Trump-share tracts** on both margins,
monotonically. Consistent in sign and shape across the two outcomes — which is
what makes it worth pursuing. Still exploratory.

## 14. State-FE identifying variation

* national Trump share range **0.0115 – 0.9832**, sd 0.2104
* within-State sd: mean 0.1766, median 0.1783, range 0.0323 – 0.2904
* **83.6% of the variance is WITHIN state**

There is ample within-State support: this is **not** a red-state/blue-state
comparison. Least within-State variation: DC (sd 0.032, mean 0.056), NH, SD, RI, VT.

## 15. CRS-community structure

* every one of the 62,346 matched tracts has a dominant NFIP community
* **80.3% of Trump-share variance is BETWEEN CRS communities**, 19.7% within
* community mean Trump share: **credited 0.5118** (n = 1,614) vs **non-credited
  0.5947** (n = 11,179)
* among credited communities, corr(Trump share, mean class) = **+0.134** — higher
  Trump share, higher class number, i.e. weaker classification

**Community fixed effects are not an option.** CRS class is constant within
community, so community FE would absorb the H9b outcome entirely — H9b is not
identified with them. For H9a, community FE would leave only the 23.7% of tracts
that span communities: a different and far thinner estimand. This must be stated
rather than left for a reader to propose.

The political relationship is therefore predominantly **between communities** —
consistent with CRS participation being a jurisdiction-level decision.

## 16. Collinearity

Correlation of Trump share with (raw / State-FE residualised):

| variable | raw | residualised |
|---|---|---|
| poverty_pct | −0.150 | **−0.239** |
| median_hh_income | −0.128 | +0.007 |
| log_owner_occ | +0.273 | +0.292 |
| flood_eal | +0.182 | +0.219 |
| log_pop | −0.032 | +0.005 |
| owner_share | +0.443 | **+0.462** |
| mortgage_share | −0.239 | −0.161 |

VIF within the State-FE design: poverty 1.258, log_owner_occ 1.495, flood_eal
1.194, **Trump share 1.089**. No collinearity problem. The strongest overlap is
with owner-occupancy share, which is not in B1.

## 17. Raw vote counts — why not primary

| correlation with | raw Trump votes | Trump **share** |
|---|---|---|
| tract_population | **+0.557** | −0.041 |
| tract_hh_population | **+0.569** | −0.037 |
| total presidential votes | **+0.747** | +0.039 |
| owner_occupied units | **+0.775** | +0.231 |

Raw counts are dominated by scale and turnout — correlating 0.78 with
owner-occupied units, a *control already in B1*. The share is essentially
orthogonal to all of them. This is why the variable is **2020 Trump vote share**,
not "Trump votes".

## 18. Allocation-method sensitivity

Correlations on the SQ3 join sample: RLCR↔areal **0.99932**, RLCR↔imperviousness
**0.99961**, areal↔imperviousness 0.99905. Absolute differences: RLCR vs areal
mean 0.00302 / p95 0.01299 / max 0.22792; RLCR vs imperviousness mean 0.00242 /
p95 0.00992 / max 0.16287.

The association is **unchanged** by allocation method:

| political variable | H9a APE | H9b coef |
|---|---|---|
| RLCR (main) | −0.588317 | −1.021494 |
| areal | −0.589385 | −1.026418 |
| imperviousness | −0.587953 | −1.023131 |

Differences in the fourth decimal. **The allocation method is not a threat to
this result** — direct evidence for this application, obtained without any new
GIS work.

## 19. Descriptive Trump-share gradient

**Equal-tract** (`output/tables/diagnostics/h9_politics/trump_quintile_equal_tract.csv`):

| quintile | tracts | Trump | credit share | any credit | strength | poverty | median income |
|---|---|---|---|---|---|---|---|
| Q1 lowest | 12,470 | 0.180 | **0.528** | 0.545 | 3.006 | 15.48 | 81,871 |
| Q2 | 12,469 | 0.378 | 0.480 | 0.506 | 3.026 | 11.81 | 88,072 |
| Q3 | 12,469 | 0.503 | 0.420 | 0.456 | 3.066 | 10.10 | 89,792 |
| Q4 | 12,469 | 0.622 | 0.379 | 0.421 | 2.880 | 10.11 | 83,393 |
| Q5 highest | 12,469 | 0.775 | **0.207** | 0.245 | 2.213 | 12.12 | 71,379 |

**Policy-weighted**: 0.800, 0.763, 0.781, 0.795, **0.619** — nearly flat except
for the top quintile. The two weightings tell materially different stories and
must never be shown as one.

Note poverty is **U-shaped** across the Trump gradient (15.5 → 10.1 → 12.1), so
the political gradient is not a repackaged poverty gradient.

## 20. Interpretation and limitations

* Tract vote totals are **allocated estimates**, never observed counts. Always
  "estimated 2020 Trump vote share", or the full form "allocated from precinct
  returns to Census tracts using Fekrazad's RLCR method".
* **Ecological**: the unit is the tract and the CRS attribute belongs to a
  community. Say "tracts with higher estimated Trump vote shares", never "Trump
  voters receive fewer CRS benefits".
* **Not causal.** CRS classifications largely predate the 2020 election; the
  relationship is political *geography*, not political *effect*.
* The association is mostly **between communities**, so it is closer to a
  statement about which jurisdictions join the CRS than about tracts.

**Safe titles**: "Political geography of CRS benefits"; "CRS benefits across the
2020 Trump-vote gradient"; "Do tracts with higher estimated Trump vote shares
receive different CRS-related credits?" — **Unsafe**: anything of the form "Trump
voting reduces CRS" or "Republicans receive fewer benefits".

## 21. Recommended role

**Exploratory / supporting extension**, reported after the primary H9a/H9b
results, never in the primary control set. It is unusually well supported for an
exploratory variable — 99.4% join, method-invariant, no collinearity, 83.6%
within-State variation, and a large, monotone, sign-consistent gradient across
both margins — but it remains a contextual correlate of a jurisdiction-level
decision.

## 22. Author decisions required

1. Adopt the political extension at all — yes/no.
2. Sample: report politics on the CONUS-restricted sample **with** the A/B/C
   decomposition, or restrict all of H9 (**not** recommended — H9 should keep its
   51-jurisdiction universe and the extension should be explicitly restricted).
3. Whether to promote the poverty × Trump interaction beyond exploratory.
4. Whether to include the allocation-method sensitivity in the appendix.
5. Terminology sign-off on "estimated 2020 Trump vote share".
6. Whether a *county*-level source (e.g. MEDSL) should be reported alongside, as
   a coarser but independently sourced check.
7. 2020 stands; if Dataverse later adds 2024, that is a separate decision.

## 23. Proposed implementation path (NOT implemented)

1. A loader for the Fekrazad tract file into `data/processed/`, with CT
   harmonisation via the existing `core_geo` call and the recorded md5.
2. A political-context block in `11b_SQ3_robustness.py` (robustness/exploratory),
   **not** in `11_SQ3_equity.py`.
3. The A/B/C decomposition table as a permanent output — the restriction must
   always travel with the result.
4. Figures only after the H9 rewrite, as a separate author-approved step.
5. `docs/decisions_sq3.md` entries for the source, the restriction, and the
   exploratory status.

---

```
Fekrazad source verified: yes  (Dataverse API metadata + both md5 checksums matched)
exact tract RLCR file identified: yes  (Contiguous USA - Main Method/Census Tracts/tracts-2020-RLCR.csv)
2020 tract GEOIDs compatible: yes, after CT harmonisation
CT harmonisation needed: yes  (0 -> 282 CT matches; existing core_geo mapping, unmodified)
DC included: yes
AK included: no
HI included: no

SQ3 full universe is CONUS-only: NO  (verified: 51 jurisdictions, AK + HI present)
political extension requires restricted geography: yes  (48 states + DC; -0.64% tracts, -0.33% policies)

preferred variable:
    trump_two_party_share = Trump / (Trump + Biden), 2020 presidential,
    RLCR-allocated to 2020 Census tracts  ->  "estimated 2020 Trump vote share"

raw Trump votes recommended:
    NO  (corr +0.78 with owner-occupied units, +0.75 with total votes, +0.56 with population)

Trump vote share recommended:
    yes

preferred denominator:
    two-party  (all-presidential correlates 0.99977; margin is an affine transform)

full->CONUS baseline materially changes H9a:
    no  (APE -0.002810 -> -0.002822)
full->CONUS baseline materially changes H9b:
    no  (coef -0.004730 -> -0.004771)

Trump main association H9a:
    descriptive result only  (p25->p75 = -18.2 pp of the credit share)

Trump main association H9b:
    descriptive result only  (p25->p75 = -0.32 class units of strength)

poverty x Trump extension:
    promising  (monotone, sign-consistent across both margins; still exploratory)

recommended scientific role:
    exploratory / supporting

canonical code modified:
    NO

canonical outputs modified:
    NO

commit created:
    NO
```
