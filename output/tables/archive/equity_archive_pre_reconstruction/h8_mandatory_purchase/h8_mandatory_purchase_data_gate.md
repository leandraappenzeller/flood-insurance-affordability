# H8 MANDATORY-PURCHASE FLAG — DATA GATE

Diagnostic only. No production file was modified, no H8 regression was run, no
hypothesis p-value was computed.

| | |
|---|---|
| Snapshot helper | `sq2_core.in_force_sql(year)` → `07_acs_nfip_match.in_force_predicate(year)` |
| Snapshot dates | **2023-12-31**, **2024-12-31** (`IN_FORCE_MODE="snapshot"`, `12-31`, cancellation-excluding) |
| Population | `data/processed/nfip_sfh_analysis.parquet` — the final Equity input |
| Zone split | `10_SQ2_indicators.zone_expr_sql()` — `ratedFloodZone LIKE 'A%' OR 'V%'` |
| Outputs | `output/tables/diagnostics/h8_mandatory_purchase/` (11 CSVs + provenance) |

*Folder note: the brief suggested `output/diagnostics/…`; this repository keeps every
diagnostic under `output/tables/diagnostics/…` (crs_mapping, h9_politics, nfip_long_run),
so the established convention was followed.*

---

## 1. Executive verdict

### CONDITIONAL PASS

`mandatoryPurchaseFlag` is fully observed, cleanly carried through the pipeline,
and well supported at tract level. It is **not** usable as a policy-status
grouping variable, and it is **not** usable as a *change* measure between the two
snapshots. It is usable as a **fixed-baseline tract composition** exposure.

Four findings drive this.

1. **There is no missing category at all** — 0 nulls at every pipeline stage, in
   both snapshots. The feared `NA → False` conversion does not occur because no
   `NA` exists. But this is not the clean result it looks like: FEMA documents
   only Yes/No, so "not recorded" is **not separable from "recorded as not
   required"**, and the usual missingness bounds are degenerate.
2. **The recorded share is drifting, and the drift is a recording change.** The
   recorded-mandatory share falls **13.684% → 12.684%** (−1.000 pp, −7.3%
   relative) in one year. A shift-share decomposition attributes **−1.327 pp
   (132.7% of the total) to within-stratum recording** and **+0.363 pp to
   composition — in the opposite direction**. 52 of 55 jurisdictions fall.
3. **Policy-level linkage is impossible.** The 2023 and 2024 snapshots share
   **zero** `id` values. No status transition matrix can be produced, and a fall
   in a tract's recorded-mandatory count cannot be separated into exit versus
   re-recording at renewal.
4. **The drift is patterned on the equity dimension.** It is **3.4× larger in the
   highest-poverty quintile** (−1.41 pp) than the lowest (−0.42 pp).

Against that, the **cross-sectional** exposure is stable and well supported:
Spearman 0.9801 across years, 98.8% of CER tracts covered, and requiring flag
data shifts income-group composition by ≤0.44 pp.

---

## 2. Official variable definition

From the **OpenFEMA `DataSetFields` API** (`openFemaDataSet=FimaNfipPolicies`,
`datasetVersion=2`, retrieved 2026-08-19), verbatim:

> **mandatoryPurchaseFlag** — *"Indicates if the policy is required by the
> mortgage lender. Yes is indicated with either a 'true' or '1'. No is indicated
> with either a 'false' or '0'"*  Declared type: `boolean`.

Answering the specific questions:

| Question | Answer from the documentation |
|---|---|
| Does it indicate insurance required by a **mortgage lender**? | **Yes** — that is the literal wording. |
| Legal eligibility indicator or recorded policy attribute? | **A recorded policy attribute.** The documentation describes what is recorded on the policy, not a determination of statutory applicability. |
| Does `False` mean the policyholder was fully voluntary? | **No — this cannot be concluded.** FEMA documents only Yes/No with no unknown value. A policy whose lender requirement was never affirmatively recorded is indistinguishable from one recorded as not required. |
| Can mandatory purchase occur outside the recorded SFHA? | **Yes.** The statutory requirement attaches to federally-backed lending; lenders may also require cover outside the SFHA, and remapping/grandfathering can separate the rated zone from current status. The data show 34,589–40,021 such policies. Nothing in the documentation makes this an error. |
| Documented temporal / data-quality caveats for this field? | **None found.** No field-level caveat is published. **This is itself a finding**: the strong temporal non-stationarity in §4 is not documented by FEMA and is therefore unexplained by the source. |

**Ambiguity reported, not resolved:** the documentation does not state who
populates the field, at what point in the policy lifecycle, or whether it is
mandatory to complete. Those are precisely the facts that would decide whether
`False` means "not required" or "not captured". They are not available.

Throughout this report the categories are called **recorded mandatory-purchase
status** — never "mandatory households" versus "voluntary households".

---

## 3. Variable lineage and coding integrity

```
OpenFEMA FIMA NFIP Redacted Policies v2      boolean, 0 null
    ↓   selected verbatim, no cast, no fill
src/00_nfip_data_load.py                     bool,    0 null   (71,194,889 → 9,302,012)
    ↓   read-only check (isnull, value_counts, SFHA crosstab); writes nothing
src/02_nfip_quality_check.py                 bool,    0 null
    ↓   SELECT * passthrough; no filter references the flag
src/03_nfip_filters_applied.py               bool,    0 null   (→ 7,696,049)
    ↓   sq2_core.in_force_sql → 07.in_force_predicate (flag not referenced)
2023-12-31 / 2024-12-31 snapshots            bool,    0 null
    ↓
data/processed/nfip_sfh_analysis.parquet     bool (arrow, nullable=True), 0 null
```

Full table: `01_flag_lineage.csv`.

**Hard check — does `NA → False` occur anywhere?**

**No.** Verified two ways. (a) Every stage carries the column as arrow `bool`
with `nullable=True` and a measured null count of **0** — raw 71,194,889 rows,
`nfip_sfh_primary` 9,302,012, `nfip_sfh_analysis` 7,696,049. (b) The pipeline
contains no `.fillna`, no boolean cast, no categorical conversion and no
aggregation touching this column; the only references are the SELECT in `00` and
the read-only diagnostics in `02`. The flag survives into the final Equity input
unaltered.

**The real integrity concern is upstream of the pipeline**, not in it: the source
itself offers no way to express "unknown", so the pipeline is faithfully carrying
a variable whose `False` category is of uncertain composition.

**Policy weighting — proven, not assumed.** `policyCount` is **dropped at stage
00** and never reaches the analysis file. It is nevertheless safe to read row
counts as policy counts here, because across all **60,076,748** raw rows with
`occupancyType IN (1,11)` the field is identically 1 (min = max = 1, zero
exceptions), and the analysis file is a strict subset of that universe (its
`occupancyType` values are only 1 and 11). **One analysis row = one policy.** All
counts below are therefore simultaneously row counts and policy-weighted counts.

---

## 4. 2023 vs 2024 snapshot distributions

`02_flag_distribution_2023_2024.csv`

| Status | 2023 policies | % | 2024 policies | % | Δ pp |
|---|---|---|---|---|---|
| recorded mandatory | 341,792 | **13.684** | 312,421 | **12.684** | **−1.000** |
| recorded non-mandatory | 2,155,964 | 86.316 | 2,150,718 | 87.316 | +1.000 |
| missing | 0 | 0.000 | 0 | 0.000 | 0.000 |
| invalid / unexpected | 0 | 0.000 | 0 | 0.000 | 0.000 |
| **total** | **2,497,756** | 100 | **2,463,139** | 100 | |

Geographic support:

| Status | Tracts 2023 | Counties | States | Tracts 2024 | Counties | States | Median policies/tract |
|---|---|---|---|---|---|---|---|
| recorded mandatory | 32,646 | 2,658 | 54 | 30,461 | 2,626 | 54 | 2 |
| recorded non-mandatory | 70,336 | 3,026 | 55 | 67,286 | 3,028 | 55 | 5 |

### Is the −1.00 pp move comparability or composition?

**Recording.** Shift-share over `rateMethod × zone` strata
(`05_flag_missingness_by_rating_context.csv`):

| Component | Contribution | Share of total |
|---|---|---|
| composition (stratum mix moves) | **+0.363 pp** | −36.3% |
| **recording (within-stratum rate moves)** | **−1.327 pp** | **+132.7%** |
| interaction | −0.036 pp | +3.6% |
| **total** | **−1.000 pp** | 100% |

Composition pushes the share **up**; the observed fall is entirely a
within-stratum change in how the flag is recorded, and then some.

Candidate explanations, tested:

- **Different data vintage?** No — both snapshots come from the same local
  extract, and both are far inside its coverage.
- **Risk Rating 2.0 recording change?** Cannot be the stratifier: `rateMethod` is
  **degenerate**, with 2,497,740 of 2,497,756 (2023) and 2,463,130 of 2,463,139
  (2024) policies on `RatingEngine`. RR2.0 is **fully implemented in both
  snapshots** — which does confirm the H8 premise, but removes rating
  architecture as an explanation for the drift.
- **Source schema change?** None: same column, same type, same 0-null profile.
- **Upstream thesis transformation?** None: §3 shows no transformation exists.
- **Policy composition?** Quantified above at +0.363 pp, wrong sign.
- **A real change?** Terms are annual and the snapshots share zero ids, so every
  2024 policy had its flag re-recorded during 2024. Reading the move as real
  requires roughly **1 in 13.7 lender-required NFIP policies to have stopped
  being lender-required within twelve months**, in 52 of 55 jurisdictions
  simultaneously. Not credible.

The long series makes the same point: the recorded-TRUE share rises
**monotonically from 1.33% (2009) to 16.23% (2021)**, then falls to 11.19% (2025).
A twelve-fold rise over twelve years is administrative, not behavioural. **The
field is not temporally stationary**, and 2023→2024 sits on the falling limb.

---

## 5. Missingness structure

**There is no missingness to structure.** Zero missing values in either snapshot,
in every state, every zone, every rating stratum, every tract.

The brief's missingness diagnostics are therefore reported as the analogous
structural quantity — the **recorded-mandatory share and its drift** — because
that is where the informative variation actually sits.

**By state** (`04_flag_missingness_by_state.csv`): **52 of 55 jurisdictions fall**.
Median −0.78 pp; p25 −1.44; p75 −0.53; range −4.88 to +2.46. FL −2.10, NC −1.10,
PA −1.09, MA −1.25. The drift is systemic, not a few outliers.

**By rating context** (`05_…`): degenerate, as above.

**By cohort:** also degenerate. Annual terms mean every policy in force at
`Y-12-31` has an effective date inside year `Y`, so effective-date cohort and
snapshot year are the same variable. No cohort contrast exists.

**By SES** (`06_flag_missingness_by_ses.csv`, descriptive only) — the finding that
matters most for an Equity chapter:

| Poverty quintile | Mandatory share 2023 | 2024 | **Δ pp** | SFHA share 2024 |
|---|---|---|---|---|
| Q1 (lowest poverty) | 0.0741 | 0.0699 | **−0.42** | 0.302 |
| Q2 | 0.1000 | 0.0930 | −0.70 | 0.462 |
| Q3 | 0.1236 | 0.1111 | −1.25 | 0.566 |
| Q4 | 0.1377 | 0.1250 | −1.27 | 0.643 |
| Q5 (highest poverty) | 0.1489 | 0.1348 | **−1.41** | 0.700 |

The level gradient (mandatory share rising with poverty) tracks the SFHA gradient
almost exactly and is largely a flood-zone gradient rather than a socioeconomic
one. **The drift gradient is the problem**: the recording change is 3.4× larger in
the poorest quintile than the richest. A measurement artefact that is itself
correlated with the equity dimension is the most damaging kind for this chapter.

---

## 6. SFHA consistency

`03_flag_by_sfha.csv`, policy-weighted (rows = policies), canonical zone split.

**2023-12-31**

| | recorded mandatory | recorded non-mandatory | missing | total | % mandatory in zone |
|---|---|---|---|---|---|
| SFHA | 301,771 | 946,510 | 0 | 1,248,281 | **24.18%** |
| non-SFHA | 40,021 | 1,209,454 | 0 | 1,249,475 | 3.20% |

**2024-12-31**

| | recorded mandatory | recorded non-mandatory | missing | total | % mandatory in zone |
|---|---|---|---|---|---|
| SFHA | 277,832 | 995,770 | 0 | 1,273,602 | **21.82%** |
| non-SFHA | 34,589 | 1,154,948 | 0 | 1,189,537 | 2.91% |

Two quantities, neither treated as automatically erroneous.

**Mandatory recorded outside the SFHA: 40,021 (3.20%) → 34,589 (2.91%).** This is
**legitimate and expected**. Lenders may require flood cover outside the SFHA as a
matter of credit policy; remapping and grandfathering separate the rated zone from
current mapping; and the zone here is `ratedFloodZone`, the zone the policy was
*rated* in. The frequency is stable and falls slightly, in line with the overall
drift. No inconsistency is implied.

**SFHA recorded non-mandatory: 946,510 (75.83%) → 995,770 (78.19%).** This is the
material one. Three quarters of SFHA policies — rising to more than three
quarters — carry no recorded lender requirement. Since the statutory requirement
attaches to federally-backed lending on SFHA property, and mortgage prevalence in
these tracts is substantial, this is very hard to read as a complete census of
lender requirements. It is consistent with the field being **populated only when
affirmatively captured**, with everything else defaulting to `false`.

The share moves **+2.36 pp in one year**, in the same direction as the national
drift. The purpose here is to understand the flag rather than force it to match
the zone field, and what it shows is that `False` is a heterogeneous category
whose composition is itself changing.

---

## 7. Longitudinal linkage feasibility

`07_longitudinal_linkage_feasibility.csv`

> **Individual policy-level status transitions cannot be identified from the
> available redacted data.**

Evidence:

| Check | Result |
|---|---|
| Stable policy identifier in the schema? | **No.** The only candidate is `id`, defined by FEMA as *"Unique ID assigned to the record"* — a record key, not a policy key. |
| `id` unique within snapshot? | Yes — 2,497,756 rows / 2,497,756 distinct (2023); 2,463,139 / 2,463,139 (2024). |
| **`id` values present in BOTH snapshots** | **0 (0.0000%)** |
| Policy number present? | No — not in the redacted release. |
| Records aggregated / `policyCount > 1`? | Not in this universe: `policyCount ≡ 1` across all 60,076,748 SFH rows. |

Zero overlap is structural, not incidental: terms are annual, so a policy in
force on 2023-12-31 and its 2024 renewal are two different terms with two
different record ids. The two snapshot populations are **disjoint by
construction**.

**No transition matrix (M→M, M→N, N→M, …) is produced.** No pseudo-identifier
was constructed from geography, dates, premium or coverage, and none should be.

**The consequence is substantive, not merely presentational.** Because ~7.3% of
the recorded-mandatory group's membership turns over annually for recording
reasons, and because no policy can be followed, a fall in a tract's
recorded-mandatory count **cannot be decomposed into exit versus re-recording at
renewal**. CER is precisely a measure of policy-base erosion. Computing CER
*within* the recorded-mandatory group would therefore mix the outcome with the
exposure's own measurement drift, at comparable magnitude.

Valid aggregate diagnostics were substituted throughout: state-level changes
(§5), tract-level composition (§8), SES strata (§5), and the shift-share
decomposition (§4). Cohort comparison was attempted and found degenerate (§5).

---

## 8. Tract-level exposure feasibility

`08_tract_mandatory_share_distribution.csv`

`MandatoryShare(t,y) = recorded-mandatory policies / policies with observed
status`. Because observed status is universal, the denominator is simply all
in-force policies in the tract, and `MissingShare(t,y) = 0` everywhere.

**All tracts with ≥1 in-force policy (2024):** 68,239 tracts, 2,463,139 policies.
Mean share 0.100, **median 0.000**; 55.36% of tracts at exactly 0, 1.40% at
exactly 1, 43.24% mixed. Median 5 policies per tract.

**Within the outcome samples** (which impose the ≥10-policy floor) the measure is
much better behaved:

| | CER sample | CDI / DII_building / CTU sample |
|---|---|---|
| tracts | 24,237 | 23,118 |
| median share 2023 | 0.1118 | 0.1176 |
| median share 2024 | 0.1053 | 0.1053 |
| tracts at exactly 0 (2024) | 4,584 (18.9%) | 4,010 (17.3%) |
| **tracts at exactly 1 (2024)** | **0** | **0** |

**No tract in either outcome sample is wholly recorded-mandatory.** That is
decisive for design: treating a tract as "a mandatory tract" is not available.
The only honest tract-level construct is a **composition share**, exactly as the
brief anticipated — the composition of a tract's observed policy book by recorded
mandatory-purchase status, not a label for the tract.

**Cross-sectional stability is good**: Spearman 0.9801, Pearson 0.9765 between
the 2023 and 2024 tract shares.

---

## 9. Support for CER / CDI / CTU / DII_building

`09_outcome_support.csv`

| | CER | CDI / DII_building / CTU |
|---|---|---|
| eligible tracts | 24,528 | 23,386 |
| retained with usable flag both years | **24,237 (98.81%)** | **23,118 (98.85%)** |
| policies represented 2023 / 2024 | 2,234,886 / 2,281,171 | 2,223,214 / 2,272,269 |
| counties | 1,976 | 1,920 |
| states | 50 | 50 |
| max shift in income-group composition | **0.411 pp** | **0.436 pp** |

**Requiring usable flag information costs essentially nothing.** The ~1.2% not
retained is **not** flag missingness — it is the tract-key crosswalk, because this
diagnostic keys on raw `censusTract` while the panel uses `fips11_2020` after
`core_geo` harmonisation (2010-vintage and Connecticut tracts). A production
implementation reusing the pipeline's own harmonisation would recover most of it.

The sample would therefore be **substantively representative**: half the panel's
poverty/income composition is unmoved (≤0.44 pp), 50 states, ~1,950 counties,
~2.2 million policies. **Selection is not the problem with this variable.**

---

## 10. Missingness-bound sensitivity

`10_missingness_bounds.csv`

The three prescribed exercises are **algebraically identical here**, because the
missing set is empty:

| Exercise | Missing policies | Corr. with observed case | Median abs. tract diff | Tracts reclassified |
|---|---|---|---|---|
| Observed-case (True/False only) | 0 | 1.000 | 0.000 | 0 |
| Bound A (missing → mandatory) | 0 | 1.000 | 0.000 | 0 |
| Bound B (missing → non-mandatory) | 0 | 1.000 | 0.000 | 0 |

**This must not be read as evidence that the exposure is robust.** It shows only
that the source carries no explicit unknown category. Any under-recording is
absorbed into `False` and is therefore **invisible to, and unboundable by, this
exercise**. Reporting "the exposure is insensitive to missingness assumptions"
from this table would be actively misleading.

The bound that actually binds is the **year-on-year recording drift**:

| Quantity | Value |
|---|---|
| Pearson / Spearman of tract share across years | 0.9765 / **0.9801** |
| mean Δ | −0.0092 |
| median Δ | −0.0015 |
| median \|Δ\| | 0.0065 |
| p90 \|Δ\| | **0.0401** |
| tracts falling / rising / unchanged | 52.98% / 19.10% / 27.92% |
| flips a median split (year-specific cut) | 979 (**4.04%**) |
| flips a median split (fixed 2023 cut) | 952 (**3.93%**) |
| changes tercile | 1,998 (**8.24%**) |

**Read together, these say: the exposure is stable in *ordering* and unstable in
*level*.** Rank correlation 0.98 and only ~4% boundary flips mean a
cross-sectional exposure measured once is robust. A mean shift of −0.92 pp per
tract — matching the −1.33 pp national recording effect — means the *change* in
the exposure is dominated by recording, not behaviour.

---

## 11. Relationship to the existing SFHA / mortgage proxies

`11_old_proxy_relationships.csv` (CER sample, n = 24,181 complete cases)

| Pair | Pearson | Spearman |
|---|---|---|
| mandatory share × **SFHA share** | **+0.7065** | **+0.7497** |
| mandatory share × **mortgage share** | **−0.0795** | **−0.1087** |
| mandatory share × free-and-clear share | +0.0795 | +0.1087 |
| mandatory share × poverty rate | +0.1167 | +0.1645 |
| mandatory share × median income | −0.2168 | −0.2189 |

Descriptive partial relationship: regressing the tract mandatory share on SFHA
share gives slope 0.2241, **R² = 0.4991** — SFHA share explains **49.9%** of the
variance, leaving **50.1% not shared with the zone proxy**. But the residual
correlates only **+0.0415** with mortgage share and −0.008 with poverty.

**Answering the question posed:** the recorded flag is **not** simply a
re-labelled SFHA share — half its variance is unshared. But the unshared half is
**not explained by mortgage prevalence either**, which is what one would expect of
a genuine lender-requirement measure. Most strikingly, the flag's correlation
with mortgage share is **≈0 and slightly negative** in both Pearson and Spearman.
A variable that truly measured lender requirement should move *with* the share of
owner-occupied units carrying a mortgage. It does not.

The most defensible reading of the evidence: the flag carries real zone-linked
signal plus a large idiosyncratic component that is consistent with variation in
carrier/agent recording practice, and it is **not** a direct improvement on the
mortgage proxy for measuring institutional purchase constraint.

**Note for any model that keeps both:** `mortgage_share` and
`free_and_clear_share` are **perfectly collinear (r = −1.000)** by construction —
they sum to 1 within `owner_units_total`. Only one may enter a specification.

---

## 12. Verdict

### CONDITIONAL PASS

The variable is usable **only** under a clearly limited estimand. The restrictions
are not stylistic; each maps to a specific finding above.

**Required restrictions**

1. **Tract composition only — not policy grouping.** No tract in either outcome
   sample is wholly recorded-mandatory (§8), and policy-level linkage does not
   exist (§7). Only a share is defensible.
2. **Exposure fixed at a single baseline year.** The *level* drifts (−1.00 pp,
   132.7% recording) while the *ordering* is stable (Spearman 0.9801). Use the
   2023 baseline share as exposure; do **not** use the change in the exposure.
3. **Outcomes must stay defined on the whole tract book.** CER/CDI/CTU/DII as
   currently defined aggregate all in-force policies. Recomputing them within
   recorded-status subsets would confound exit with re-recording (§7).
4. **SFHA share must be in the specification.** The exposure shares 49.9% of its
   variance with it (§11); without it, the exposure is partly a zone proxy.
5. **Associational language only**, and the terminology "recorded
   mandatory-purchase composition" — never "mandatory vs voluntary households".
6. **The drift must be disclosed as a limitation, including that it is
   SES-patterned** (−0.42 pp to −1.41 pp across poverty quintiles, §5). In an
   Equity chapter this is material.

**Why not PASS:** temporal comparability of the level fails, the `False` category
has uncertain composition that the source cannot resolve, and the standard
missingness bounds are uninformative by construction.

**Why not FAIL:** the two usual killers are absent. Selection is negligible
(98.8% retention, ≤0.44 pp composition shift), and a defensible aggregate
exposure does exist and is cross-sectionally stable. The failure is confined to
the temporal and status-grouping dimensions, and those can be designed around.

---

## 13. Technically feasible H8 designs

**Design A — policy-status-group comparison: NOT FEASIBLE.**
Requires either following policies across snapshots (impossible: zero shared ids,
§7) or computing status-specific change measures. The latter fails because ~7.3%
of the recorded-mandatory group turns over annually for recording reasons, which
is the same order of magnitude as the CER/CDI/DII/CTU signals themselves. A
"mandatory-group CER" would substantially measure re-recording. Not rescuable by
robustness checks.

**Design B — tract policy-book composition: FEASIBLE**, under the §12
restrictions. Exposure = `MandatoryShare(t, 2023)`; outcomes = the existing
tract-level CER/CDI/DII_building/CTU. Support is strong (24,237 / 23,118 tracts,
~2.2M policies, 50 states, 1,976 counties) and the exposure is cross-sectionally
stable. This is the only design the evidence supports.

**Design C — abandon the direct flag: POSSIBLE BUT NOT REQUIRED.**
The flag retains 50.1% of variance unshared with SFHA share, so it is not
redundant. Design C would be the fallback if the author judges the recording
ambiguity in §2 and §6 too severe to interpret at all — a scientific judgment,
not a data-gate finding.

---

## 14. Unresolved author decisions

**REQUIRES_AUTHOR_DECISION**

1. **Exposure functional form** — continuous `MandatoryShare`, quantile bins, or
   a share-plus-zero-mass specification? 18.9% of CER-sample tracts sit at
   exactly 0 and none at 1, so the variable is bounded with a point mass at the
   floor. The evidence describes the distribution; the form is yours.
2. **Baseline year for the fixed exposure** — 2023 (pre-period, recommended by
   the logic of restriction 2) or 2024? Both are supplied.
3. **Is the SES-patterned drift acceptable?** The recording change is 3.4× larger
   in the poorest quintile. Whether an Equity-chapter hypothesis can carry that
   limitation is a scientific judgment.
4. **Does H8 remain a numbered hypothesis** or become an associational
   descriptive section? Given restrictions 1–6, a numbered confirmatory H8 may
   claim more than the variable supports.
5. **Do SFHA share and mortgage/free-and-clear share remain in the final model?**
   SFHA share is required (restriction 4). Mortgage share is near-orthogonal to
   the exposure and may or may not still earn its place; only one of
   mortgage/free-and-clear may enter.
6. **Clustering structure**, **multiple-testing family** (four outcomes), and
   whether Design B enters the existing SQ3 family or stands alone.
7. **Whether the ~1.2% crosswalk shortfall is worth closing** by reusing
   `core_geo` harmonisation in the production implementation.

---

## Final question

> **Can `mandatoryPurchaseFlag` credibly support an analysis of whether
> institutional purchase constraints are associated with different CER, CDI, CTU
> and DII_building adjustment patterns between the 2023 and 2024 NFIP snapshots?
> If yes, what is the narrowest defensible estimand?**

**Qualified yes — but not as a measure of institutional constraint on identified
policies, and not as anything that changes between the two snapshots.**

The flag is fully observed, cleanly carried, and well supported at tract level,
and its cross-sectional ordering across tracts is stable (Spearman 0.980). But it
cannot group policies (no tract is wholly recorded-mandatory; no policy can be
followed across snapshots), its level is drifting for recording reasons
(−1.327 pp of a −1.000 pp move) in an SES-patterned way, its `False` category
conflates "not required" with "not recorded" (78% of SFHA policies), and it is
essentially uncorrelated with mortgage prevalence (r = −0.08) — which is what a
lender-requirement measure should track.

**The narrowest defensible estimand:**

> The cross-sectional association, across census tracts, between the **recorded
> mandatory-purchase composition of a tract's NFIP policy book at 2023-12-31**
> and that tract's subsequent 2023→2024 change in CER, CDI, DII_building and
> CTU — estimated on all in-force policies in the tract, conditional on SFHA
> share and the existing controls, reported as **associational only**, and
> explicitly framed as a property of *recorded policy composition* rather than of
> households' insurance obligations.

**What it cannot support:** any statement about mandatory versus voluntary
households; any policy-level transition; any claim about how the constrained and
unconstrained groups *differ in their adjustment* as groups; and any causal
reading whatsoever.
