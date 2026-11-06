# Preregistration — SQ2 threshold analysis

| | |
|---|---|
| Written | 2026-07-29 |
| Git commit at time of writing | `d25a46084957809681f49b04252ceb4f6d426967` (`d25a460`, branch `h3-threshold-leveljump`) |
| Working tree at time of writing | dirty (uncommitted edits to `docs/10_dead_code_report.md`, `src/09_SQ1_national.py`, `src/10_SQ2_threshold.py`, `src/13_figures.py`; untracked `output/tables/sq2/`) |
| Status | **Written BEFORE the run that produces the first valid SQ2 threshold estimate.** No final-mode estimate, and no estimate under the sample of §2 or the quantile implementation of §3, existed when the decisions below were fixed. **The file is NOT written blind** — smoke-mode results had been seen, and exactly which ones is set out under "What was already known" below. |
| Artefacts existing at the time of writing | `--mode smoke` runs of `10_SQ2_threshold.py` and `10b_SQ2_robustness.py` (`n_boot = 100`, seed 42) under Python 3.14.6, plus the collinearity and weighted-quantile diagnostics. All produced by an **agent** environment, not the author's Python 3.12.13; under `docs/decisions_sq1.md` (D9) none of it is citable and all of it is provisional. |
---

## Current specification — read this first

This document is append-only: sections are never edited after the date they carry.
Corrections and decisions are therefore added at the end, and this index says what
currently holds. Where a later section supersedes an earlier one, the later one wins.

| # | Item | Currently in force | Fixed in | Where implemented | Status |
|---|---|---|---|---|---|
| 1 | `no_controls` variant | a threshold-LOCATION comparison, never a correctness check | §1 | reading rule — the variant it names was **deleted** on 2026-08-07, when that specification became the primary | **superseded by Entry 6** |
| 2 | CDI/DII estimation sample | minimum 10 in-force policies in **both** years | §2 | `10_SQ2_threshold.py` (`MIN_POLICIES_LATER_YEAR`, `apply_outcome_base_filters`) | **preregistered, NOT yet implemented** |
| 3 | Threshold-grid quantiles | `core_stats.weighted_quantiles` (stable sort) | §3 | `10_SQ2_threshold.build_threshold_grid` | **preregistered, NOT yet implemented** |
| 4 | `imposed_cer_tau` variant | premise inherited, never gated | §4 | reading rule — no code; behaviour already in `10b_SQ2_robustness._finalize_variant` | in force |
| 5 | H2 decision rule | per-outcome verdicts on CER/CDI/DII; CTU descriptive; effect size co-reported | Entry 5 | `10_SQ2_indicators.py`, rule and words in `sq2_core` (in `10b_SQ2_robustness.py` until 2026-11-06, register BATCH-F) | in force |
| 6 | SQ2 primary model | BIVARIATE (outcome on FIAR alone), fully switching; controls only in robustness | Entry 6 | `10_SQ2_threshold.py` (`MODEL_SPECIFICATION`), `10b_SQ2_robustness.py` | in force |

**§2 and §3 describe the specification that WILL hold.** They are deliberately
ahead of the code: the whole purpose of this file is that they are committed with
a date and a hash before the run that makes them matter. Anyone reading
`10_SQ2_threshold.py` at commit `d25a460` will find the later-year-only floor and
the unstable quantile implementation still in place. That is expected, not a
defect, and not a discrepancy to reconcile. They are implemented together in one
re-run and one re-freeze, in a separate brief.

## Purpose

`10_SQ2_threshold.py` estimates, for each of CER, CDI and DII, whether a FIAR
burden threshold exists, where it sits, and whether the FIAR→outcome slope
changes across it (hypothesis H3). This file fixes four specification and reading
decisions **before** the estimates that would be cited are produced, so that no
choice below can be selected on the basis of the result it produces.

Numbers in this document come from one of two places and from nowhere else:
artefacts held in this repository (named per number in "What was already known"),
and the author's review conversation of 2026-07-29. Every number is marked
**verified** against the artefact it was checked against, or `as reported`.

---

## What was already known when these entries were written

This section carries the file's credibility and is written to be unflattering.
A preregistration that quietly omits what its author had already seen invites a
reader to discover it later and conclude the document overclaims. Everything
below was known.

### The status of every SQ2 result produced so far

Every SQ2 threshold result in existence at this commit comes from `--mode smoke`
runs with `n_boot = 100`, executed by a coding agent under **Python 3.14.6**, not
by the author under **Python 3.12.13**. Under the project's environment rule
(`docs/decisions_sq1.md`, D9: an artefact must be produced by the environment that
produces the results, by the author, in her own shell), **none of it is citable
and all of it is provisional**. Smoke outputs are written to
`data/processed/smoke/` and carry `valid_for_inference = False`.

*Verified:* `mode = "smoke"`, `n_boot = 100`, seed 42 and `python_version =
3.14.6` in `data/processed/smoke/threshold_h3_manifest.json` and
`output/tables/sq2/sq2_robustness_manifest.json`; the author's 3.12.13 in
`docs/decisions_sq1.md` (D9).

### Specifically known to the author

| Fact known | Value | Status |
|---|---|---|
| Robustness battery, verdict pattern | **8 of 27** non-primary cells differ from the primary verdict | **verified** — `data/processed/smoke/threshold_h3_robustness.csv` (30 rows, 3 primary, 9 non-primary variants × 3 outcomes); see the correction below |
| `no_controls` tau_hat vs primary | identical at grid resolution for **all three** outcomes (`tau_hat_diff_vs_primary` = 0.0 for CER, CDI, DII) | **verified** — same file |
| `no_controls` side fact, CDI | existence p 0.881188 → 0.009901 without controls | **verified** — same file, column `existence_p_raw` |
| `no_controls` side fact, DII | existence p 0.059406 → 0.158416 without controls | **verified** — same file, column `existence_p_raw` |
| Tracts below the baseline-year floor | **778** of the **23,670** CDI/DII tracts | **verified** — stated verbatim in `src/10_SQ2_threshold.py` (the `TODO(author decision)` above `MIN_POLICIES_LATER_YEAR`) and in `docs/decisions_sq1.md`; 23,670 independently confirmed in `threshold_h3_summary.csv` and `output/logs/sq2_threshold.log` |
| Tracts removed by the later-year floor | **907** (3.69 %), carrying **0.45 %** of the regression weight; 24,577 → 23,670 | **verified** — `docs/decisions_sq1.md` |
| CER existence test (smoke) | p_raw **0.009901**, p_Holm **0.029703**, `threshold_supported = True` | **verified** — `threshold_h3_summary.csv` and `threshold_h3_robustness.csv`; see the correction below |
| Quantile diagnostic — ties in q | **98 / 95 / 95** tied values (CER / CDI / DII); largest tie group **14** (CER), **13** (CDI, DII) | **verified** — `output/tables/sq2/diagnostics/sq2_weighted_quantile_implementations.csv` |
| Quantile diagnostic — grids | candidate grids differ by **4 / 2 / 2** of **300** points | **verified** — same file |
| Quantile diagnostic — tau_hat | **identical** under both implementations for all three outcomes (`tau_hat_difference` = 0.0) | **verified** — same file |

**Two corrections to the figures supplied for this entry.** Both are recorded
rather than silently adopted, per the rule that no number here is invented.

1. The battery pattern was supplied as **7 of 24** non-primary cells. The battery
   at this commit has **27** non-primary cells and **8** differ. 7-of-24 matches
   the battery *before* the `no_controls` variant was added (8 non-primary
   variants × 3 outcomes = 24); adding it took the count to 9 × 3 = 27, and the
   CDI `no_controls` cell is the additional differing verdict. Both readings are
   of the same artefact at different times; the current file says 8 of 27.
2. CER's smoke existence result was supplied as **p_Holm = 0.0099**. 0.009901 is
   CER's **raw** existence p; its **Holm-adjusted** p is **0.029703**. The
   substantive claim is unaffected — `threshold_supported = True`, H3_ALPHA =
   0.05, so the premise of §4 held and its contingency has not occurred — but the
   number is recorded here under its correct name.

**The tie-count diagnostic's source brief is not held in this repository.** The
results above are read from the diagnostic's own committed output
(`sq2_weighted_quantile_implementations.csv`, written by
`10_SQ2_threshold.weighted_quantile_implementation_diagnostic`), not from the
brief that commissioned it.

### What was NOT known

Not known to anyone when these entries were fixed, and not knowable from any
artefact at this commit:

* Any **final-mode** estimate of anything in SQ2.
* Any result under the **corrected sample of §2**. The 778 count is a count of
  tracts, not a direction of effect; no estimate has been produced on the
  both-year sample.
* Any result computed **end-to-end under the quantile implementation of §3**. The
  diagnostic measured tau_hat invariance on the current panel and nothing more:
  slopes, confidence intervals, existence tests and bootstrap distributions under
  the substituted grid **have not been produced**. Grid-resolution invariance of
  a point estimate is not invariance of an interval.
* Any number at all from **the author's own environment**.

---

## 1. The `no_controls` variant is a location comparison, not a check

**Decision.** The robustness variant `no_controls` estimates the threshold without
controls. Its purpose is to check whether the estimated threshold **location**
depends on conditioning. **The comparison of interest is tau_hat against the
primary specification, not the variant's own verdict.**

**This variant is NOT an unbiased estimate of the same quantity.** FIAR is premium
over income, and the poverty rate is mechanically related to that denominator; the
SFHA share raises premiums and therefore raises FIAR. Without controls, a
threshold located in FIAR may be a threshold in poverty. The variant is therefore
reported as a **location comparison** and as a **verdict comparison**, and never
as a check on whether the primary estimate is correct. No sentence anywhere in
this project may read the variant as corroborating or refuting the primary
estimate's correctness.

**The completeness filter keeps the four controls even here.** The variant runs on
the primary's exact estimation sample — the same tracts, dropped by the same
`drop_incomplete` call on the same four control columns — so the comparison
isolates **conditioning** and is not confounded with a change of sample. A variant
that also changed the sample would answer a different question and could not be
differenced against the primary at all.

*(This scoping decision was taken by the implementing agent within the supplement
brief's intent, and is ratified by the author here.)*

**Contamination note.** Smoke-mode results of this variant **had been seen** when
this entry was written; they are listed in "What was already known" above
(tau_hat identical to the primary for all three outcomes; CDI's existence p moving
0.881188 → 0.009901; DII's 0.059406 → 0.158416). This entry therefore **does not
claim blindness**. What it does is fix the reading rule before any citable
estimate exists — in particular before the CDI existence movement can be read as
though the uncontrolled specification had found something the primary missed.

## 2. The CDI/DII sample floor applies to BOTH years

**Decision.** The CDI/DII estimation sample requires **at least
`MIN_POLICIES_PER_TRACT` (= 10) in-force policies in BOTH years**, not the later
year alone. **CER is exempt and stays on the baseline year**: its extensive margin
is exactly the tracts that lost policies, including the full exits with
`n_policies_y1 == 0`, which a later-year floor would remove.

**This is the enforcement of a pre-existing rule at a second site, not a new
sample choice.** `10_SQ2_indicators.py` fixed `PANEL_CDIDII = "both"` — ">= MIN in
BOTH years (stable means)" — before any threshold estimation existed
(*verified*: `src/10_SQ2_indicators.py`, `PANEL_CDIDII = "both"`).
`10_SQ2_threshold.py` reads its panel from `fiar_tract`, whose Filter C
(`07_acs_nfip_match.py`) admits a tract by a **cross-year rescue** — it is kept if it
passes the floor in **any** analysis year (*verified*: `src/07_acs_nfip_match.py`,
"Step C — minimum-policies filter, with an explicit cross-year rescue"). The two
scripts therefore currently estimate CDI and DII on different samples.

**Measured magnitude, known before the decision:** **778 of the 23,670** tracts in
the current CDI/DII estimation sample carry fewer than 10 policies in the baseline
year (*verified*, sources in the table above). For scale, raising the floor on the
later year alone had already removed **907 tracts (3.69 %), carrying 0.45 % of the
regression weight** (24,577 → 23,670; *verified*, `docs/decisions_sq1.md`).

The forthcoming implementation extends the existing later-year floor
(`MIN_POLICIES_LATER_YEAR`) to the baseline year inside
`apply_outcome_base_filters`, the single function both the primary and the
robustness battery use, so the two cannot diverge.

**What was known and what was not.** The 778 count was known when this entry was
written. **The direction and size of any effect on any estimate were not** — no
estimate has been produced on the both-year sample, in either mode.

**Supersedes** the open item recorded at `src/10_SQ2_threshold.py`
(`TODO(author decision)` above `MIN_POLICIES_LATER_YEAR`) and in
`docs/decisions_sq1.md` ("The CDI/DII floor is on the later year only"). That TODO
is answered by this entry and is removed when the change lands, not before.

## 3. The threshold grid moves to the stable quantile implementation

**Decision.** `10_SQ2_threshold.build_threshold_grid` will take its quantiles from
**`core_stats.weighted_quantiles`**, replacing
`10_SQ2_threshold.policy_weighted_quantiles`.

**Ground of the decision: reproducibility, and reproducibility alone.**
`policy_weighted_quantiles` sorts with `np.argsort`, whose default is not stable.
Among tracts sharing a value of FIAR the order of the corresponding weights is
therefore undetermined, `np.cumsum(w)` depends on it, and so — potentially — do
the trim bounds and the candidate grid. That makes the grid a property of **the
numpy version** rather than of the data. It is the **only unstable quantile
implementation remaining in the project**: `09c` and `11_SQ3_statecomparison`
rebind the name to `core_stats.weighted_quantiles`, `11_SQ3_coastal_inland`
inherits that binding, and `10_SQ2_indicators._weighted_quantiles` sorts with
`kind="stable"`. The two implementations share one interpolation definition and
one quantile-level unit (percent), so the substitution changes the tie order and
nothing else.

**The sequence matters and is recorded so it cannot be mistaken for something
else.** The decision was taken in the review conversation of **2026-07-29, on
reproducibility grounds, BEFORE the tie-count diagnostic's results were read**. By
the time this entry is committed the diagnostic exists, and its results are listed
in "What was already known": ties are present (98 / 95 / 95 tied values, largest
group 14), the candidate grids differ by 4 / 2 / 2 of 300 points, and tau_hat is
identical under both implementations for all three outcomes.

That is a **favourable cost estimate, and it is not the ground of the decision**.
The decision would have stood regardless of what the diagnostic found — an
estimator whose grid depends on a sort's tie-breaking is not reproducible whether
or not the dependence happens to bite on the panel in hand. Deciding **after** the
measurement would have made this a result-dependent choice; the ordering is
recorded here precisely so that it cannot be read as one.

**What the diagnostic did not establish.** It measured tau_hat invariance at grid
resolution on the current panel, in smoke mode. Slopes, confidence intervals,
existence tests and bootstrap distributions under the substituted grid have not
been produced.

**Implemented together with §2**, in one re-run and one re-freeze, so that the
sample change and the grid change are not separately attributable — and so that
the re-freeze happens once.

**Supersedes** the open item recorded at `docs/decisions_sq1.md`
(`policy_weighted_quantiles` keeps its unstable-sort tie order because the
threshold grid is built on it) and the `TODO(author decision)` in
`policy_weighted_quantiles`' own docstring.

## 4. The imposed-tau variant inherits CER's existence result, and is never gated

**Decision.** The robustness variant `imposed_cer_tau` evaluates CDI and DII at
**CER's estimated threshold**. If CER's own Holm-adjusted existence test does not
support a threshold, **the variant still runs and is still reported**. Its verdict
reads "Threshold existence not supported", a NOTE names CER's p-value, and the row
counts as evidence for H3 in **neither** direction.

**No gate is added.** A suppressed cell raises the question of what it would have
shown; a reported cell that names its failed premise answers it. Suppression would
also make the battery's composition depend on a result, which is the pattern this
file exists to prevent.

**This behaviour already exists** in `10b_SQ2_robustness.py`, in
`_finalize_variant` and its caller, which inherit the variant's threshold-support
flag from CER's own Holm-adjusted existence result and emit the NOTE (*verified*:
`src/10b_SQ2_robustness.py`, `_finalize_variant`, and the
`NOTE [imposed_cer_tau]: CER's own threshold is NOT supported` branch). **This
entry adds no code; it fixes the reading rule.**

**Fixed while the contingency has not occurred.** In the only run to date (smoke,
2026-07-29) CER's existence test gave p_raw **0.009901** and p_Holm **0.029703**
against H3_ALPHA = 0.05, `threshold_supported = True` — the premise held, and the
"not supported" branch has never been exercised on real data. The rule is
therefore set **blind to whom it will affect**: at the time of writing nobody
knows whether CER's threshold survives the final-mode run, the both-year sample of
§2 or the stable grid of §3.

**Supersedes** the open item recorded at `docs/decisions_sq1.md` ("Nothing gates
the imposed-tau variant on CER's own existence result") — which is answered by
this entry deciding that nothing should.

---

## 5. What this preregistration does not cover

Out of scope and not fixed here: the FIAR definition and the CBO/Choi premium
definitions; the Hansen (2000) estimator and its provenance; the trim fraction
(0.15), the grid cap (300), the minimum regime fraction (0.10) and the primary
specification (`switching_intercept`); the county-block bootstrap, its seed (42)
and its draw counts; the Holm families; the H3 verdict logic and the shape
classifier; the weak-identification diagnostics; the control set; and every
`00`–`09` filter feeding `fiar_tract`.

**Not a specification decision, and recorded rather than fixed:** the
weighted-quantile *unit* convention (`core_stats.weighted_quantiles` and
`10_SQ2_threshold.policy_weighted_quantiles` take percent;
`10_SQ2_indicators._weighted_quantiles` takes a fraction). §3 removes one of the
three implementations from the estimation path but does not unify the convention,
and no entry here depends on it.
---

## Editorial note — 2026-07-29, after SQ2 decisions were split out

**No entry above is modified.** This file is append-only and this note adds no
decision, changes no number and reopens nothing; it records where cited content
now lives.

Several passages above cite `docs/decisions_sq1.md` for SQ2 facts — the CDI/DII
sample change and its counts (907 tracts, 3.69 %, 0.45 % of the regression
weight, 24,577 -> 23,670), and the "Open after package B" items that §2, §3 and
§4 each name as superseded. That content was relocated **verbatim** to
`docs/decisions_sq2.md` on 2026-07-29, because a file whose name says SQ1 had
come to record SQ2 decisions.

Read those citations against `docs/decisions_sq2.md`. The citations that point at
`docs/decisions_sq1.md` for the **environment rule** (D9: an artefact must be
produced by the environment that produces the results) are unaffected — D9 is
project-wide and stayed where it is.

The relocation moved text between documents. It did not change what any entry
above preregisters.
---

## Entry 5 — the H2 decision rule (appended 2026-07-29)

Numbered "Entry 5" rather than "§5" because §5 above is already
"What this preregistration does not cover". This is the fifth DECISION; the
heading is distinct so the two cannot be confused.

**Fixed by the author on 2026-07-29, BEFORE any test of this null was computed.**

### Family and scope

The confirmatory family is **CER, CDI, DII** — the three margins the SQ2 question
names. **CTU is reported alongside as DESCRIPTIVE only: no Holm membership, no
verdict.**

### Estimand

Per outcome, the **policy-weighted mean 2023→2024 change** (each outcome is
already oriented so positive = adverse), on the **SAME estimation sample, weights
and county clusters as the H3 analysis of that outcome** — CER: the baseline
sample; CDI/DII: the both-year-floored sample of preregistration entry 2.

### Test

County-block bootstrap of the weighted mean; H0: mean change = 0. The **two-sided
p is the headline**; the one-sided (adverse) p is reported and is **never
decisive**. Holm correction across the three two-sided p-values;
alpha = H3_ALPHA = 0.05.

### Verdict, PER OUTCOME (no aggregate verdict)

* **"supported"** if p_Holm < alpha AND the point estimate is adverse;
* **"contradicted"** if p_Holm < alpha AND the point estimate is favourable;
* **"not supported"** otherwise.

The thesis reports three margin-level verdicts. **Any sentence about H2 as a
whole is narrative, not a computed verdict.**

### Effect size is a mandatory co-report

Point estimate with bootstrap 95% CI in **percentage-point units**, next to every
verdict. The verdict text carries this fixed sentence, verbatim:

> At this sample size (~22,900–24,600 tracts per outcome, ~1,900–2,000 county
> clusters), statistical significance is a weak filter: p-values shrink
> mechanically as samples grow (Lin, Lucas & Shmueli 2013), so the effect-size
> column, not the verdict, is the substantive quantity.

**Reference.** Lin, M., Lucas, H. C., Jr., & Shmueli, G. (2013), Research
Commentary — Too Big to Fail: Large Samples and the p-Value Problem,
*Information Systems Research* 24(4), 906–917, doi:10.1287/isre.2013.0480.

**No minimum effect size (SESOI) is preregistered**; one may later be **ADDED as
a tightening, never removed**.

*Count note.* The two ranges in the fixed sentence are the realised post-A1
samples, verified against `data/processed/smoke/threshold_h3_summary.csv`: CER
24,579 tracts / 2,002 county clusters, CDI and DII 22,892 tracts / 1,916 county
clusters. The tract range was supplied as ~22,900–24,600 and is a fair rounding.
The cluster range was supplied as **~1,800**, which the realised 1,916–2,002 does
not support, so it was corrected to **~1,900–2,000** in the commit that appended
this entry. Nothing else in the sentence is alterable.

### Status honesty

**At the time of writing, no test of this null has ever been computed.**
`10_SQ2_threshold.test_h2_year_change` exists but is **unreached by any caller**
(verified: one definition, zero call sites repo-wide; `docs/10_dead_code_report.md`
independently records it as unreferenced anywhere). It is deleted by the commits
that implement this entry, and its income-tercile breakdown is deliberately not
carried over — the confirmatory scope here is overall-only.

Descriptive year-change aggregates **have appeared in provisional smoke artefacts
of `10_SQ2_indicators.py`** — that script declares `dyn_indicators_{geo}_{scope}.csv`
carrying CER, CDI and the DII variants, and `docs/decisions_sq1.md` records its
results as existing-but-stale. This is `as reported`: no such artefact is on disk
at the time of writing, so the claim is verified from the script's declared
outputs and that record, not from a file. Those aggregates rest on a **different,
2020-harmonised panel** — `10_SQ2_indicators.py` harmonises every tract to 2020
tract geography and keys on `fips11_2020` (its Step B), whereas the H3/H2 panel
here does not — so they are not comparable with the numbers this entry governs.

**No p-value, CI or verdict of the rule above has been seen.**

*(The source brief cited a "note N6" for the panel difference. No such note exists
anywhere in this repository; the panel difference is stated directly above
instead, and the dangling pointer is not reproduced.)*

---

## Entry 6 — the primary model becomes bivariate (appended 2026-08-07)

**Decision taken by the author, 2026-08-07.** Drafted by the implementing agent
at her instruction and ratified by her here, in the same form as the scoping
decision in §1. It supersedes Entry 1 and the specification named in §5.

*(Correction to the draft of this entry: it stated that the specification being
replaced had been co-fixed with the author's supervisor, on the strength of a
comment in `src/10b_SQ2_robustness.py` reading "the PRE-REGISTERED spec (Leandra
+ Bresch, 2026-07-06)". The author records that no such joint decision took
place. The comment was removed by the refactor this entry governs, and the claim
is withdrawn rather than carried forward.)*

**Decision.** The SQ2 primary model is BIVARIATE — each coverage
outcome on FIAR alone — and fully switching, which is Hansen's own
specification. No control variable enters the primary regression, and the
completeness filter drops a tract only for a missing outcome or a missing FIAR.
The conditioning question moves to two robustness variants, `with_controls` (all
four) and `risk_controls_only` (SFHA share, pre-FIRM share), each estimated on
the tracts where the controls it uses are present.

**What this supersedes.** Entry 1 fixed `no_controls` as a location comparison
and forbade reading it as a check on the primary. That variant no longer exists:
its specification IS the primary. The prohibition Entry 1 imposed cannot simply
be transferred — a reading rule written to stop a robustness row being read as a
result does not apply to the result itself — but the SUBSTANCE behind it does,
and is restated below.

**The cost, restated and not softened.** FIAR is premium over income and the
poverty rate is mechanically related to that denominator; the SFHA share raises
premiums and therefore raises FIAR. The primary estimate is therefore an
UNCONDITIONAL relationship, and a threshold located in FIAR may be a threshold in
something correlated with FIAR. Every sentence in the thesis that reports a
primary SQ2 threshold must be readable alongside the with-controls variants, and
none may claim that conditioning has been ruled out.

**Contamination note.** Results of the OLD `no_controls` variant had been seen
when this entry was written; they are listed under "Specifically known to the
author" above (tau_hat identical to the primary for all three outcomes; CDI's
existence p 0.881188 -> 0.009901; DII's 0.059406 -> 0.158416). This entry
therefore **does not claim blindness**. Two things must be said about those
numbers rather than left to be inferred:

1. They were measured on the OLD sample, which kept the control filter. The new
   primary drops it. They are therefore **not** predictions of what the new
   primary will report, and are not to be cited as such.
2. The CDI movement is the reason a reading rule was written in the first place.
   It must not be read, now or later, as the bivariate model having "found"
   something the controlled model missed. If CDI's existence result changes under
   the new primary, that is a difference between two specifications on two
   samples, and the with-controls variant is reported beside it.

**WHAT WAS KNOWN WHEN — drafted blind, ratified sighted.** This entry has two
timestamps and they matter, so both are recorded rather than collapsed into one.

It was DRAFTED before any estimate under the new primary existed: the change was
implemented, the test suite was green, and no `--mode final` run had been made.
The reading rules above were fixed at that point.

It was RATIFIED afterwards, on the same day, and by then the author HAD seen the
first final-mode results. In particular she had seen that CDI's existence p moved
0.897 -> 0.0040 and that its verdict became `Threshold estimate weakly identified`
(tau_hat at the grid boundary; 1,700 distinct bootstrap tau out of 2,000; modal
share 2.4%), and that DII's threshold is supported under both with-controls
variants but not under the primary. **This entry therefore does not claim
blindness at ratification, only at drafting.** The distinction is the honest one
and is left visible rather than argued away: the decision to make the model
bivariate was taken and written down before those numbers existed; the signature
under it was given after.

Still outstanding at ratification: the SQ2 baseline
(`tests/baseline/sq2_current/`) had not yet been re-captured, so it still held the
artefacts of the old specification.

*(Implementation is recorded in `docs/decisions_sq2.md`, entry D2, 2026-08-07.)*
