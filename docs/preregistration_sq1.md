# Preregistration — SQ1 counting-unit correction

| | |
|---|---|
| Written | 2026-07-27 |
| Git commit at time of writing | `5ea80a25792ed5d9f9a8c912ea117126328a43aa` (`5ea80a2`, branch `h3-threshold-leveljump`) |
| Working tree at time of writing | dirty (uncommitted edits to `09`, `09b`, `10`, `11`, `13`, tests; untracked `03b`, `09c`, `09d`, `sq1_core`) |
| Status | **Written BEFORE `07_acs_nfip_match.py` and `09_SQ1_B19013.py` are re-run under the new counting unit.** No estimate produced under the snapshot definition existed when the decisions below were fixed. |
---

## Current specification — read this first

This document is append-only: sections are never edited after the date they carry.
Corrections and decisions are therefore added at the end, and this index says what
currently holds. Where a later section supersedes an earlier one, the later one wins.

| # | Item | Currently in force | Fixed in | Superseded text |
|---|---|---|---|---|
| 1 | Counting unit | point-in-time snapshot | §1 | — |
| 2 | Primary snapshot date | 31 December | §2 | — |
| 3 | CBO premium comparison date | additionally 31 August, that comparison only | **A8.4** | A3 (open) |
| 4 | Cancellation treatment | exclude if cancelled on or before the snapshot | §3 | — |
| 5 | Primary income denominator | `B19013` | **A8.1** | §4 (open), A7.1 (open) |
| 6 | Alternative denominator | `B25119_002`, preregistered sensitivity, computed by `09e` | **A8.1**, A5 | §4 "no alternative is computed" — **false since 09e** |
| 7 | Minimum-policy floor | 10 primary, 25 preregistered sensitivity | §5 | — |
| 8 | H1 decision rule | four branches, two-sided 95 % interval, effective one-sided 2.5 % | §6 + **A8.2** | §6 lists only three branches |
| 9 | Reporting rule if H1 not supported | §7's four items **plus** equal prominence for sensitivities | §7 + **A8.3** | — |
| 10 | ROB7 | grid, no threshold is the result | A4 | — |
| 11 | Reference share unit | **tracts**, not households; policy-weighted difference withheld | A2 | earlier output said "67 % of households" — **factual error, corrected** |
| 12 | CBO source status | held in the repository, read page by page, per-fact page references | A1 | §4 and §8.5 "not stored in this repository" — **false** |
| 13 | Central two-thirds page | p. 18 | A1 | §8.5 "p. 18, p. 21" |
| 14 | CBO premium components | HFIAA surcharge confirmed; fee and reserve assessment undocumented; alignment stays partial | A1 | §8.5 "inferred" |
| 15 | `03b` → `sq1_core` import | named exception stands | **A8.5** | A7.5 (open) |

**Nothing in A7 is still open.** All five items are resolved in A8.

**Stale file names.** §5 and §9 name `09_SQ1_B19013.py` and
`09b_SQ1_robustness_B19013.py`, and §9 names `fiar_tract_{year}.parquet`. Those
files were renamed on 2026-07-28 to `09_SQ1_national.py`,
`09b_SQ1_robustness.py` and `fiar_tract_{basis}_{year}.parquet`. The names are
left as written; the referents are unchanged.

## Purpose

`07_acs_nfip_match.py` selects NFIP records with an **annual-window** condition
(`policyEffectiveDate <= 'Y-12-31' AND policyTerminationDate >= 'Y-01-01'`), which
retains every policy *term* that touches calendar year Y. With annual terms a
continuously insured household contributes two records to one analysis year, so
`n_policies` counts terms rather than policies in force, and `median_premium`
mixes two rate generations inside one analysis year.

This file fixes the specification of the correction **before** the estimates are
recomputed, so that no specification choice can be selected on the basis of the
result it produces. Every justification below is stated without reference to any
FIAR estimate or to the outcome of the benchmark comparison.

Numbers in this document come from one of two places and from nowhere else:
files under `output/tables/diagnostics/` (measured from this project's own data
by `src/03b_counting_unit_diagnostic.py`), and the CBO (2017) facts recorded in
the implementation brief of 2026-07-27, which the thesis author verified against
the source publication. The source publication itself is **not** held in this
repository (see the limitation note under decision 4).

---

## 1. Counting unit

**Decision.** A **point-in-time snapshot** replaces the annual window as the
definition of "in force in year Y". One record is one policy in force on the
snapshot date.

**Justification (independent of any estimate).** The annual window is an overlap
condition and therefore counts policy terms, not policies. The measured ratio of
window records to snapshot records is between 1.9993 and 2.0421 at all six
evaluated snapshot dates
(`03b_counting_unit_A_window_vs_snapshot.csv`), which is what annual terms
produce when each continuously insured household contributes exactly two terms
per calendar year. The premise that terms are annual is itself measured, not
assumed: the median term length is 365 or 366 days at every snapshot, and the
share of terms shorter than 300 days is 0.0 at every snapshot (same file, columns
`median_term_days_snapshot` and `share_term_shorter_than_300d`).

`n_policies` keeps its column name because five downstream scripts read it and
are out of scope for this correction. The meaning is carried instead by a new
self-describing `counting_unit` column written into every artefact.

## 2. Snapshot date

**Decision.** **31 December of the analysis year**, as the single primary date
for all analyses, including the benchmark comparison. 30 June and 31 August are
retained as robustness dates.

**Justification (independent of any estimate).**

1. It is the year-end stock: the state of the book at the close of the analysis
   year, requiring no case-by-case reasoning about which date "represents" the
   year.
2. It is calendrically the closest of the three candidates to the end of the ACS
   5-year reference period the income denominator comes from.
3. **Matching CBO's calendar day (31 August 2016) was considered and rejected.**
   Every snapshot date covers a complete twelve-month renewal cycle, so every
   snapshot is a full annual stock and aligning the calendar day buys no
   comparability. Choosing 31 August would import a foreign convention without
   improving the comparison; choosing 31 December keeps the analysis internally
   consistent with the analysis-year convention used everywhere else in the
   pipeline.

The choice is recorded in `config.IN_FORCE_SNAPSHOT_MONTH_DAY` and in every
manifest, so a robustness result computed at a different date can never be read
against a primary result without the difference being visible.

## 3. Cancellation treatment

**Decision.** A record is **excluded** from the snapshot if it carries a
cancellation date on or before the snapshot date
(`cancellationDateOfFloodPolicy IS NULL OR cancellationDateOfFloodPolicy > snapshot`).
Controlled by `config.EXCLUDE_CANCELLED_AT_SNAPSHOT`, set to `True`.

**Justification (independent of any estimate).** A policy cancelled before the
snapshot date was not in force on the snapshot date. The exclusion is a
definitional consequence of decision 1, not a tuning parameter. It is needed
because cancelled records generally keep their scheduled termination date:
163,310 of 163,313 cancelled 2023 records and 128,207 of 128,211 cancelled 2024
records have a cancellation date earlier than their termination date
(`03b_counting_unit_B_cancellation.csv`), so without the clause they would count
as in force on a date when no coverage existed.

**Measured magnitude** (`03b_counting_unit_D_phantom_snapshot.csv`): such
"phantom" records are 1.74 % of the raw 2023 year-end snapshot (44,215 of
2,541,971) and 1.67 % of the raw 2024 year-end snapshot (41,894 of 2,505,033).

**Measured effect on the median premium:** \$0 at five of the six snapshot dates
and \$2 at one (2024-08-31: \$850 raw vs \$848 after exclusion). The decision
therefore rests on definitional correctness, **not** on effect size, and is
recorded here so that it cannot later be presented as a result-improving choice.

**Non-payment cancellations (reason code 05) are preserved as a separate count**
(4,447 records in the 2023 window, 3,321 in the 2024 window;
`03b_counting_unit_B_cancellation.csv`). A cancellation for non-payment is an
affordability *outcome* and a candidate SQ2 signal, not a data defect, and must
never be folded into a data-quality total.

## 4. Income denominator

**Decision.** `B19013`, tract-level **median household income of all
households**, ACS 5-year. Unchanged from the existing pipeline, and fixed by the
thesis author. No alternative denominator is computed anywhere in this project.

**Named comparability limitation.** CBO divides by the tract median income of
**households in single-family residences** (CBO 2017, Box 3; ACS 2010–2014,
converted to 2016 dollars). That is a different and systematically **larger**
denominator than the median across all households, because households in
single-family residences are, on average, higher-income than the tract as a
whole. Consequences, to be stated wherever the comparison is reported:

* This project's ratio is **inflated relative to CBO's** by an unquantified
  amount.
* Any reported difference from the benchmark must therefore be read as an
  **upper bound on the true difference**, not as a point estimate of it.
* The gap is not quantified in this project. Quantifying it — e.g. via a
  single-family-residence income denominator — is left to future work.

**Source status.** The CBO facts used here (0.8 % headline, 0.5 %–1.5 % central
two-thirds, 0.1 %–8.4 % full range, ≥ 25 policies per tract giving 13,800 of
58,435 tracts, primary single-family residences only, 50 states + DC, policies in
effect 31 August 2016, median single-family non-condominium coverage \$280,000)
are recorded from the author's verification of CBO publication 53028 against the
source. The publication is **not** stored in this repository, so the code's
existing comparability status — "close analog", never a replication — is
unchanged by this preregistration.

## 5. Minimum-policy floor

**Decision.** `MIN_POLICIES_PER_TRACT` **stays at 10** for the primary analysis.

**What changes is its meaning, not its value.** Under the window definition the
floor was a floor on policy *terms*, i.e. on roughly twice as many records as
insured households; under the snapshot definition it is a floor on policies in
force. A tract at the old floor of 10 terms held roughly 5 policies in force. The
primary analysis therefore becomes *more* restrictive in substance at an
unchanged nominal value, and this must be stated wherever the floor is reported.

**Floors and their roles:**

| Floor | Role | Where |
|---|---|---|
| 10 | primary analysis | `config.MIN_POLICIES_PER_TRACT` |
| 25 | sensitivity; also CBO's own floor (CBO 2017, Box 3: ≥ 25 policies per tract, giving 13,800 of the 58,435 tracts with ≥ 1 policy) | `09b_SQ1_robustness_B19013.py`, ROB3 (`ROB3_MIN_POLICIES = 25`) |
| 10 / 25 / 50 | diagnostic consequence grid, NFIP-only | `03b_counting_unit_diagnostic.py`, part C |

No floor is changed by this correction. The benchmark-aligned floor (25) remains
a sensitivity and does not become the primary specification, because changing two
things at once — the counting unit and the floor — would make neither
attributable.

## 6. H1 decision rule

**As implemented** (`sq1_core.benchmark_verdict_directional`, read at commit
`5ea80a2`): the rule is **interval-based and two-sided**, using the 95 %
percentile bootstrap interval of the estimate, with the benchmark treated as a
fixed constant:

* benchmark **below** the CI lower bound → `"supported"`
* benchmark **above** the CI upper bound → `"contradicted"`
* benchmark **inside** the interval → `"not supported"`

H1 is directional ("above the benchmark"). A two-sided 95 % interval used
directionally implements an **effective one-sided level of 2.5 %**, i.e. it is
*conservative* relative to a one-sided 5 % test. The function's own docstring
already states this equivalence. It returns `"contradicted"` rather than
collapsing a significantly-below result into `"not supported"`, so a result
opposite to H1 is reported as such.

**This rule is not changed by the counting-unit correction.** It is documented
here so that the decision rule is on record before the estimates are recomputed.
Nothing in the correction touches the verdict logic, the bootstrap, the seed, the
draw count, or the Holm adjustment.

## 7. Behaviour if H1 is not supported

Fixed in advance:

1. If the recomputed estimate does **not** lie above the benchmark under the
   primary specification (31 December snapshot, cancellation exclusion on, floor
   10, `B19013` denominator, CBO 0.8 %), that result is reported as such — as
   `"not supported"` or `"contradicted"`, whichever the rule in decision 6
   returns.
2. The denominator limitation in decision 4 is then offered as a **candidate
   explanation**, stated as such and not as a correction: because this project's
   denominator is smaller than CBO's, its ratio is biased *upward* relative to
   CBO's, so a below-benchmark result cannot be explained away by that
   limitation, while an above-benchmark result is partly attributable to it.
3. **The primary specification is not changed in response to the result.**
4. Any specification changed after the estimates have been seen must be labelled
   **post-hoc** in the thesis, wherever it is reported.

---

## 8. Evidence table

All values measured from `data/processed/nfip_sfh_analysis.parquet` by
`src/03b_counting_unit_diagnostic.py`. No value below is an estimate, an
extrapolation, or a rounding of a number computed elsewhere.

### 8.1 Window versus snapshot, and the annual-term premise (Task A)

Source: `output/tables/diagnostics/03b_counting_unit_A_window_vs_snapshot.csv`

| Year | Snapshot | Records, window | Records, snapshot | Ratio | Median premium | share RR 2.0 | Median term (days) | Share of terms < 300 d |
|---|---|---|---|---|---|---|---|---|
| 2023 | 06-30 | 5,191,016 | 2,596,412 | 1.9993036544277256 | 690.0 | 0.9999896010340423 | 365.0 | 0.0 |
| 2023 | 08-31 | 5,191,016 | 2,577,416 | 2.0140388668340696 | 760.0 | 0.9999906883483303 | 366.0 | 0.0 |
| 2023 | 12-31 | 5,191,016 | 2,541,971 | 2.042122431766531  | 795.0 | 0.9999929188806639 | 366.0 | 0.0 |
| 2024 | 06-30 | 5,047,004 | 2,510,918 | 2.0100234256953033 | 800.0 | 0.9999948226106946 | 366.0 | 0.0 |
| 2024 | 08-31 | 5,047,004 | 2,498,513 | 2.0200030978425967 | 850.0 | 0.9999951971432608 | 365.0 | 0.0 |
| 2024 | 12-31 | 5,047,004 | 2,505,033 | 2.0147455143305497 | 906.0 | 0.9999956088402827 | 365.0 | 0.0 |

**The annual-term premise holds.** Median term length is 365 or 366 days at every
snapshot and the share of terms shorter than 300 days is exactly 0.0 at every
snapshot, so the ratio near 2.0 is attributable to renewal overlap rather than to
a mixture of term lengths.

**Note on `share_rr2`.** The snapshot RR 2.0 share is 99.999 % (not literally
100 %) at all six dates. The window-based 2023 run reports 91.6354 % with 419,283
non-RR 2.0 records in the retained sample. Both are correct and they are not in
conflict: RR 2.0 applied to renewals from 1 April 2022, so terms written
January–March 2022 were legacy-rated and ran out in January–March 2023. They
touch calendar year 2023 and so enter the window, but they have expired before
30 June 2023 and so enter no snapshot.

**Consequence for the wording of 2023.** Under the snapshot definition, 2023 is
not a "transition year". Any such label must be generated from the measured
`share_policies_rr2` (as `sq1_core.rr2_year_description` already does) and never
hardcoded. The verified reason 2023 cannot serve as a pre-reform counterfactual
is **not** that it is partially legacy-rated: it is that **the dataset contains
no pre-RR 2.0 year at all**, because Filter 1 in `03_nfip_filters_applied.py`
removes effective dates before 2022 and RR 2.0 already applied to renewals from
April 2022.

### 8.2 Cancellation handling

Source: `output/tables/diagnostics/03b_counting_unit_B_cancellation.csv`

| Quantity | 2023 | 2024 |
|---|---|---|
| Records in the annual window | 5,191,016 | 5,047,004 |
| Cancelled records in the window | 163,313 (3.1461 %) | 128,211 (2.5403 %) |
| …whose termination date was **not** closed to the cancellation date | 163,310 | 128,207 |
| …carrying a cancel/rewrite code (03, 22, 24, 25) | 44,506 | 19,196 |
| …carrying an acknowledged duplicate code (04, 17, 26) | 8,247 | 9,098 |
| …carrying the non-payment code (05) | 4,447 | 3,321 |
| Median `policyCost`, cancelled / not cancelled | 769.0 / 712.0 | 864.0 / 800.0 |

### 8.3 Phantom in-force records inside the snapshot

Source: `output/tables/diagnostics/03b_counting_unit_D_phantom_snapshot.csv`

| Year | Snapshot | Raw | Phantom | Share | Clean | Median premium raw → clean |
|---|---|---|---|---|---|---|
| 2023 | 06-30 | 2,596,412 | 49,969 | 1.9245 % | 2,546,443 | 690.0 → 690.0 |
| 2023 | 08-31 | 2,577,416 | 47,609 | 1.8472 % | 2,529,807 | 760.0 → 760.0 |
| 2023 | 12-31 | 2,541,971 | 44,215 | 1.7394 % | 2,497,756 | 795.0 → 795.0 |
| 2024 | 06-30 | 2,510,918 | 43,916 | 1.7490 % | 2,467,002 | 800.0 → 800.0 |
| 2024 | 08-31 | 2,498,513 | 42,425 | 1.6980 % | 2,456,088 | 850.0 → 848.0 |
| 2024 | 12-31 | 2,505,033 | 41,894 | 1.6724 % | 2,463,139 | 906.0 → 906.0 |

### 8.4 Consequence for the quantities SQ1 reports (NFIP only)

Source: `output/tables/diagnostics/03b_counting_unit_C_consequence.csv`

These counts are computed from NFIP alone — **no cross-year rescue, no ACS
join** — so their tract counts are *not* comparable with the SQ1 analysis sample
and the difference must not be read as a defect.

| Year | Floor | Tracts, window | Tracts, snapshot | EW median of tract medians, window | …snapshot | Rel. diff |
|---|---|---|---|---|---|---|
| 2023 | 10 | 39,735 | 26,361 | 723.0 | 795.0 | +9.958506 % |
| 2023 | 25 | 23,004 | 14,386 | 708.0 | 795.0 | +12.288136 % |
| 2023 | 50 | 14,596 | 9,164 | 693.0 | 795.0 | +14.718615 % |
| 2024 | 10 | 38,166 | 25,233 | 801.0 | 906.0 | +13.108614 % |
| 2024 | 25 | 22,050 | 13,610 | 800.5 | 907.0 | +13.304185 % |
| 2024 | 50 | 14,011 | 8,643 | 800.0 | 911.0 | +13.875000 % |

### 8.5 CBO (2017) reference facts

Recorded from the author's verification of CBO publication 53028, *The National
Flood Insurance Program: Financial Soundness and Affordability* (September 2017).
The publication is **not** held in this repository; these values are quoted from
the implementation brief of 2026-07-27, with the source location the author
recorded for each.

| Fact | Value | Location |
|---|---|---|
| Data snapshot | policies in effect 31 August 2016 | Table 4 note, Box 3 |
| Headline ratio | 0.8 % = median across tracts of (tract median premium ÷ tract median income of households in single-family residences) | p. 18 |
| Central two-thirds | 0.5 %–1.5 % | p. 18, p. 21 |
| Full range of ratios | 0.1 %–8.4 % | p. 21 |
| Minimum policies per tract | ≥ 25, giving 13,800 tracts from 58,435 with ≥ 1 policy | Box 3 |
| Policy universe | primary single-family residences only (57 % of residential policies); non-primary and multifamily excluded | Box 3 |
| Geography | 50 states + DC | Figure 5 note |
| Income denominator | tract median income **for households in single-family residences**, ACS 2010–2014, in 2016 dollars | Box 3 |
| Premium measure | includes the HFIAA surcharge — **inferred** by the author from the report attributing \$225 of the \$290 primary/non-primary premium gap to fees; not stated verbatim in the source | p. 19 |
| Median coverage, single-family non-condominium (structure + contents) | \$280,000 | p. 19 |

---

## 9. What this preregistration does not cover

Out of scope, unchanged, and not to be modified as part of this correction: the
FIAR formulas; the `sq1_core.py` statistical functions; the county-block
bootstrap, its seed (42) and its draw count (2,000); the Holm adjustment; the
percentile definitions; the hypothesis text; `09b`'s ROB2 design; and the filters
in `00`–`06`. The counting-unit change is applied at three call sites only
(`07_acs_nfip_match.aggregate_year`, `09_SQ1_B19013.policy_level_premium_and_coverage`,
`09_SQ1_B19013.build_unstable_ranking`), all of which are routed through a
single SQL predicate so that the definition exists in exactly one place.

**Known cross-script inconsistency, recorded rather than fixed.** The same
annual-window condition also appears in `09c_FIAR_response_link.py`,
`10_SQ2_indicators.py`, `10_SQ2_threshold.py` and `13_figures.py`. Those files
are explicitly out of scope for this correction, so after it lands they will
continue to aggregate NFIP records under the window definition while reading
`fiar_tract_{year}.parquet` produced under the snapshot definition. This is
recorded here so the inconsistency is documented before it exists, and is left
for the author to schedule.


---

# Addendum — 2026-07-28, after the CBO source was read page by page

| | |
|---|---|
| Written | 2026-07-28 |
| Git commit at time of writing | `2c42d61` (branch `h3-threshold-leveljump`) |
| Working tree at time of writing | dirty (uncommitted edits to `sq1_core`, `09`, `09b`, `03b`, `core_io`, tests) |
| Status | **Drafted by an agent for the author's review. Nothing here is decided by the drafter.** Every entry either transcribes a decision already on record, with the file it came from, or is marked `TODO(author decision)` and left open. |
| Artefacts existing at the time of writing | the SQ1 chain last run at this commit for both income bases (`09`, `09b`, `09d`), and `03b_counting_unit_diagnostic.py`. Those runs were produced by an **agent** environment (Python 3.14.6) and are provisional; see `docs/decisions_sq1.md`, which records that artefacts frozen as baselines or cited in the thesis are produced by the author, in the author's environment. |

**No result appears in this addendum.** Not one FIAR value, benchmark
difference, verdict, premium comparison or coverage comparison. The entries below
fix specification choices and record source facts; the sections above them do the
same for the counting-unit correction.

## Why this addendum exists rather than a rewrite

Sections 1–9 above were written on 2026-07-27, **before** the counting-unit
estimates were recomputed. That "written before" property is the whole value of
the document and cannot survive an edit in place, so nothing above is altered.
What follows adds the entries that the CBO source reading opened, and corrects
two statements above that the reading made false.

---

## A1. Correction to §4 and §8.5 — the source IS held, and has been read

Both sections state that the CBO publication is **not** stored in this repository
and that its facts are quoted at second hand from an implementation brief. That
was true when they were written. The author has since read CBO publication 53028
page by page and recorded the printed page for each fact.

Three consequences, none of which changes a specification:

1. **Page references are now per fact.** `sq1_core.py` carries one source string
   per fact — the median and the central two-thirds on p. 18, the full range on
   p. 21, the sample construction and the income concept in Box 3 on p. 20, and
   the premiums, the coverage and the geography on p. 19 — replacing the single
   `pp. 19-21` range. §8.5 above gives "p. 18, p. 21" for the central two-thirds;
   the verified location is **p. 18**.
2. **The income CONCEPT is identical, and only the POPULATION differs.** CBO
   defines household income as before-tax income consisting of earnings and cash
   transfers, excluding in-kind benefits, citing Census Bureau, *ACS and Puerto
   Rico Community Survey: 2015 Subject Definitions*, pp. 80–81 — the same concept
   that underlies ACS B19013 and B25119. §4's limitation therefore stands in
   substance (CBO's denominator population is households in single-family
   residences, and is **derived** rather than taken from a published table, so it
   is not reproducible) but must not be stated as a difference in the income
   variable.
3. **The premium-component alignment is PARTIAL and stays partial.** §8.5 records
   the HFIAA surcharge as *inferred*; the reading confirms it on p. 2 and via the
   $225-of-$290 fee attribution on p. 19. Whether the federal policy fee and the
   reserve fund assessment are inside CBO's premium measure is **not documented
   anywhere in the report**. This project's `policyCost` includes all three. The
   alignment may never be upgraded to full.

Recorded in `sq1_core.CBO_SOURCE_*`, `CBO_INCOME_CONCEPT`,
`CBO_INCOME_DENOMINATOR_POPULATION` and `CBO_PREMIUM_COMPONENT_ALIGNMENT`.

## A2. Correction to the reference share's unit — tracts, not households

**This was a factual error in the output, not an open choice.** The project
described CBO's 0.5%–1.5% band as holding "about 67% of households". The source
says the central two thirds **of the ratios** (p. 18), and a ratio there is one
tract's median premium over that tract's median income, so the reference share
counts **tracts**.

**Consequence, fixed here as a specification.** A share of tracts may be
differenced only against this project's **equal-weighted** share, which is also a
share of tracts. The **policy-weighted** row of table 07 measures a share of
policies: it keeps its share, its interval and its central interval, and its
difference against the reference is withheld rather than computed. The
central-two-thirds interval is unrestricted under both weightings, because it is
a property of this project's own distribution and not a comparison.

## A3. `TODO(author decision)` — the 31 August premium comparison date

**This entry is NOT decided. It is drafted because the code now implements it,
and it needs the author's affirmation or rejection before any figure it produces
is reported.**

**The question.** Should the CBO **premium** comparison — the policy-level median
annual premium against CBO's primary single-family non-condominium figure — be
computed at **31 August**, CBO's own snapshot date, in addition to this project's
primary 31 December snapshot?

**Why it is open rather than transcribed.** §2 above already considered and
**rejected** matching CBO's calendar day, on the ground that every snapshot date
covers a complete twelve-month renewal cycle, so every snapshot is a full annual
stock and aligning the calendar day buys no comparability. That argument is about
the **composition of the book**, and it is untouched.

The premium comparison raises a different question, about the **level of the
price** rather than the composition of the stock: the within-year median premium
is not flat, so a 31 December median and a 31 August median differ by an amount
that has nothing to do with the period being compared. Whether that makes
calendar-day alignment worth having for this one comparison — while §2's
rejection continues to govern the snapshot for every other analysis, including
the ratio and the H1 verdict — is the author's call.

**Evidence available for the decision**, and no more: the within-year movement of
the median premium across the three evaluated snapshot dates is measured, per
year, in `output/tables/diagnostics/03b_counting_unit_A_window_vs_snapshot.csv`
(column `median_premium_snapshot`) and in
`03b_counting_unit_D_phantom_snapshot.csv` (`median_premium_clean`).

**What the code currently does**, pending that decision: table 03 reports the
premium comparison at **both** dates, in nominal and real terms, and marks the
31 August figure as the CBO-aligned one
(`09_SQ1_national.CBO_ALIGNED_SNAPSHOT_MONTH_DAY`). Nothing else uses the second
date: no sample, no ratio, no interval and no verdict depends on it.

## A4. ROB7 is reported as a grid; no CV threshold is the result

**Decision, already taken** (`docs/decisions_sq1.md`, closed 2026-07-28).

The CV cut-off above which a tract's income denominator is too imprecisely
estimated to retain is **not chosen, and will not be**. ROB7 reports the estimate
as a function of the threshold over a declared grid, and **no row on that grid is
the result**.

**Justification.** The question ROB7 asks is whether the estimate depends on the
precision of the income denominator. A grid answers that at every cut-off on a
declared range, which is the whole dependence; a single cut-off answers it at one
arbitrary point. A threshold chosen after the grid can be seen would also be a
post-hoc selection, because the cut-off decides which tracts leave and those
tracts are systematically the least precisely measured.

`ROB7_CV_GRID` was declared before the check was first executed and is not
derived from the data (`09b_SQ1_robustness.py`). ROB7 carries no stability
verdict, appears in `r08_income_denominator_precision.csv` and in the robustness
manifest's `grid_reported_checks`, and is absent from `r06`, whose rows each
carry a verdict.

## A5. Correction to §4 — a second denominator IS computed

§4 states that "no alternative denominator is computed anywhere in this project".
That has not been true since `09e_income_basis_comparison.py` was added
(`docs/decisions_sq1.md`, D3). Both bases are computed, and `09e` reports the
comparison twice: on **all common tracts**, and on the **unrescued subset**
separately.

**Why the split is the specification, not a convenience.** The two bases differ
in the denominator **and** in the vintage-rescue estimator
(`07_acs_nfip_match.rescue_vintage_tracts`), so only the unrescued subset — where
income is read directly from ACS on both sides — isolates the denominator.

**No scalar rescaling between denominators.** The median of a ratio is not the
ratio of medians, and quantile ratios and exceedance shares do not transform like
medians under a scalar factor. A scalar approximation may be reported only if the
measured distribution of the ratio is narrow and uncorrelated with FIAR, and then
only labelled explicitly as an approximation.

§4's *choice* of `B19013` for the primary analysis is unchanged and remains open
per A7 below.

## A6. Additions to the evidence table (§8)

Measured by `src/03b_counting_unit_diagnostic.py`. Values are in the files named;
none is reproduced here.

| Evidence | Where | What it supports |
|---|---|---|
| What the minimum-policy floor costs in **policies**, not only in tracts, per year and per floor (10, 25, 50) | `03b_counting_unit_C_consequence.csv`, columns `share_policies_lost_to_floor_snapshot`, `share_tracts_lost_to_floor_snapshot` | §5. The floor's cost had only ever been measured in tracts |
| The same quantity at CBO's own floor of 25, beside CBO's reported figure | same file, columns `cbo_floor_policy_loss_share`, `policy_loss_difference_vs_cbo_pp` | A **structural correspondence check**: does this project's floor do to its data what CBO's floor did to CBO's? It is not a robustness check and decides nothing |
| Whether the $100,000 contents cap is an external limit or an artefact of Filter 7, measured **before** Filter 7 | `03b_counting_unit_E_coverage_caps.csv`, row `E1_...` | Any statement about the share of policies at the joint coverage maximum. **The reading is the author's to write; the file states the measurement only** |
| The real erosion of the never-indexed $250,000 statutory building limit, from both ends | same file, rows `E2_...` | Context for the coverage comparison. Carries the caveat that CPI-U is a consumer price index, not a reconstruction-cost index, so the figure is a lower bound in rebuilding terms |
| The two weightings of tract median income and their difference, with a county-block interval | `output/tables/sq1/diagnostics/income_weighting_replication.csv` | A replication of the **pattern** CBO reports at p. 2, on this project's retained sample. Not of CBO's number: the sample is this project's. The table states no conclusion and carries no FIAR figure |

## A7. Still open — `TODO(author decision)`

Stated as questions. No answer is suggested, and the drafter has supplied none.

1. **The primary income denominator.** `B19013` is the default and the basis
   every downstream script reads. `09e` reports how far the two bases differ, on
   all common tracts and on the unrescued subset. The decision is the author's,
   after seeing `09e`. (Also open in §"Still outstanding" of
   `docs/decisions_sq1.md`.)
2. **The H1 decision rule.** §6 above records, in neutral terms, what
   `sq1_core.benchmark_verdict_directional` implements. It is a description of
   the code, not an affirmation by the author that the rule is the one she
   chose. **Her affirmation is outstanding.**
3. **The reporting rule if H1 is not supported.** §7 above states what is
   reported and that the primary specification is not changed in response.
   Confirm that §7 is her decision and not a description of current behaviour.
4. **The 31 August premium comparison date** — see A3, and note that it stands
   in tension with §2's recorded rejection of calendar-day alignment.
5. **The `03b` → `sq1_core` import.** `03b_counting_unit_diagnostic.py` now
   imports the CBO published-fact constants so that comparing this project's
   floor against CBO's does not require a second copy of four published numbers.
   That is a named exception to the layering rule in `core_io.py`. Keep it, or
   move those constants to a layer `03b` may import without one?

---

# A8. Author decisions — resolving A3 and A7

Written by the author on 2026-07-28, at commit 9fbd77f, before the corrected estimates were read.
A3 and A7 above are left as the record of what was open; this section supersedes them.

**A note on sequencing.** A7.1 states that the denominator decision follows from seeing `09e`.
That framing is rejected here. `09e` is a result, and a specification chosen after its effect is
known is not preregistered. The decision below rests on definition, on coherence across research
questions, and on the data-quality measurements in `05_acs_quality_check.py`, which are
properties of the ACS estimates and not of any FIAR figure.

## A8.1 — resolves A7.1: the primary income denominator

**Decision. `B19013` (median household income, all households) is the primary denominator.
`B25119_002` (owner-occupied) is a preregistered sensitivity.**

Three criteria, none of which refers to an estimate of FIAR or to any comparison with the
benchmark.

(a) **Coherence across research questions.** SQ4's Household Burden Share and its income strata
are built on `B19001`, the bracketed household-income distribution, which the ACS publishes for
all households only. No owner-occupied bracketed equivalent exists at tract level. An
owner-occupied denominator in SQ1 would put SQ1 and SQ4 on different income universes and would
make the HBS incomputable on SQ1's universe.

(b) **Neither variable reproduces the benchmark's denominator.** CBO divides by the median
income of households in single-family residences (Box 3, p. 20), derived from ACS 2010-2014
rather than taken from a published table. `B25119_002` covers owner-occupied units of every
structure type, including condominiums and units in 2-4 family buildings. Switching would
exchange one documented mismatch for a different one, not close the gap.

(c) **Data quality.** Measured by `src/05_acs_quality_check.py`, CHECK 9 and CHECK 12, on the
2024 analysis year (2023 figures in brackets where they differ).

  - *Coverage.* Of the 82,913 [82,917] tracts retained by Filter 1, 80,216 [80,263] carry a
    non-null `median_hh_income_owner`, i.e. 96.75% [96.80%]. The 2,697 [2,654] tracts without
    one include 527 [506] with no owner-occupied units at all; among the remainder the median
    tract has 87 [85] owner-occupied units. The coverage loss is therefore small and
    concentrated in tracts with few owner-occupiers.

  - *Precision.* The owner median is estimated on a subpopulation and is correspondingly less
    precise. Its median coefficient of variation is 13.47% [13.33%] against 12.35% [12.22%] for
    B19013, and it exceeds the 30% threshold in 9.54% [9.48%] of paired tracts against 4.37%
    [4.42%] — more than twice the share. The owner CV is strictly larger in 56.7% of paired
    tracts, with a median difference of +0.78 [+0.77] percentage points.

  - *Top-coding.* The owner median is top-coded at $250,001 in 1,436 [1,231] tracts, 1.70%
    [1.46%] of all tracts, against 553 [483] and 0.66% [0.57%] for B19013 — roughly 2.6 times
    the rate. A top-coded denominator is censored from above, and the censoring is concentrated
    in CA, NY, TX, NJ and MA.

  This criterion supports the choice but does not decide it: a 3.25% coverage loss is not
  disqualifying on its own. Criterion (a) is the decisive one; (c) records that the alternative
  is also the less precisely estimated of the two.

  Validation of the acquisition: CHECK 8 confirms that B25119_001 reproduces B19013_001 exactly
  in 100.00% of tracts in both years, mean absolute difference $0.00. The B25119 pull is
  therefore correct, and the differences above are properties of the owner subpopulation rather
  than of the retrieval.

**Acknowledged counter-argument, recorded because it is real.** Filters 20, 24 and 25 admit only
owner-occupying households to the numerator, so `B19013` includes in the denominator households
that cannot appear in the numerator. The resulting denominator is smaller than an owner-occupied
one, which inflates the ratio. The direction of this bias is stated wherever the estimate is
compared with the benchmark; its magnitude is what `09e` measures.

**This decision is not revisited in the light of `09e`'s output.**

## A8.2 — resolves A7.2: affirmation of the H1 decision rule

I have read §6 and `sq1_core.benchmark_verdict_directional`. **The rule recorded in §6 is my
decision, not merely a description of existing behaviour.**

I affirm in particular that the two-sided 95% interval implements a one-sided test at the 2.5%
level against a directional alternative, that this conservative level is chosen deliberately,
and that it is not adjusted after the result is known. I further affirm that a below-benchmark
result is reported as `contradicted` and never collapsed into `not supported`.
I further note that §6 lists three branches while the function has a fourth: it
returns "inconclusive (no valid interval)" when either interval bound is
non-finite. That branch is part of the rule I affirm; §6's omission of it is an
incompleteness in the description, not a difference in the rule.

I record two limitations of the rule rather than leaving them to be discovered. First, the
interval covers the sampling uncertainty of this study's estimate only: CBO publishes no
sampling uncertainty for its figure, so the benchmark is treated as a fixed constant, the
comparison is not a two-sample test, and "benchmark outside the interval" says nothing about the
benchmark's own precision. Second, the interval is a percentile bootstrap interval; percentile
intervals can under-cover for skewed or biased estimators, and no bias-corrected variant is
used. The consequences of both are discussed in the methods chapter.

## A8.3 — resolves A7.3: affirmation of the reporting rule, and one addition

I have read §7. **§7 is my decision, not a description of current behaviour.** I
affirm its four items as written, including the asymmetry recorded in item 2:
because this project's denominator is smaller than CBO's, an above-benchmark
result is partly attributable to that limitation, while a below-benchmark result
cannot be explained away by it.

**One addition, which §7 does not contain.** The preregistered sensitivities —
the alternative income denominator, the floor-25 specification, the alternative
snapshot dates and the robustness battery — are reported in full in every case. A
sensitivity that agrees with the primary result and one that disagrees receive the
same treatment and the same prominence. Neither may be moved to an appendix on the
ground of its outcome.

This is added rather than affirmed because §7 does not state it. It is a rule that
only binds more tightly: it forbids selective placement and permits nothing that §7
already forbade. A rule that only removes options cannot license a choice that was
not available before it, so adding it at this point does not weaken the
preregistration.

## A8.4 — resolves A3 and A7.4: the 31 August premium comparison date

**Decision. §2 stands unchanged. The 31 August date applies to one comparison only.**

§2 rejected calendar-day alignment on the ground that every snapshot covers a complete
twelve-month renewal cycle, so alignment buys no comparability. That argument concerns the
**composition** of the in-force book and is unaffected by what follows.

The premium comparison raises a different question: the **level** of the price. The policy-level
median premium was measured moving materially between the 30 June and 31 December snapshots of
the same year (`03b` part A), because a snapshot's rate-generation mixture depends on the
calendar day even though its renewal-month composition does not. Comparing a 31 December figure
against CBO's 31 August figure would carry a wedge unrelated to the eight years being compared.

Accordingly: **31 December remains the snapshot for the FIAR distribution, for the band
comparison and for the H1 verdict, without exception.** The CBO **premium** comparison is
additionally reported at 31 August and marked as calendar-aligned. Both dates are reported with
equal prominence; reporting only the aligned one would be selection on the outcome.

## A8.5 — resolves A7.5: the `03b` → `sq1_core` import

**Decision. The exception stands, scoped as implemented.**

What `03b` imports is read-only published constants — no benchmark comparison, no verdict, no
FIAR definition — and `03b` computes no ratio and states no conclusion. The alternative was a
second copy of four numbers CBO printed, which is the mechanism by which a wrong page reference
survived in this repository for a month. A single source for a published constant outweighs a
layering rule this project set for itself. The exception remains named in `core_io.py` and is
not generalised.
