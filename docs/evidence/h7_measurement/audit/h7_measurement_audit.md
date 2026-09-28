# H7 affordability-measurement audit — final diagnostic report

**DIAGNOSTIC — NOT FOR THESIS REPORTING.**
Agent run, 2026-08-19, branch `sq-analysis` at `29a22d3`. Interpreter:
conda env `python_course`, Python 3.12.13.
No production file, no canonical output and no preregistration document was
modified. No confirmatory test was run, no hypothesis was reformulated, no
SUPPORTED / NOT SUPPORTED verdict is issued anywhere below.

Reproducible with:

```
scripts/h7_audit_fetch_b25118.py     # one-off ACS retrieval -> output/diagnostics/h7_measurement/
scripts/h7_measurement_audit.py      # everything else       -> output/diagnostics/h7_measurement_audit/
```

**48 of 48 implementation checks pass** (`10_implementation_checks.csv`).

---

## Notation

For tract *t* and burden level *b*:

```
Y*_t(b) = Premium_t / b                      Premium_t = median_premium_t (annual USD)
h_t(b)  = share of the tract income distribution strictly BELOW Y*_t(b)
T_t(b)  = 1{ Premium_t / Median_t > b }  =  1{ Median_t < Y*_t(b) }
```

Both inequalities are **strict**: a household — or a median — sitting exactly at
Y* is not counted. The two forms of T_t are algebraically identical for
Premium_t > 0, Median_t > 0, b > 0, and agree on all 25,486 tracts (0
disagreements, `10_implementation_checks.csv`).

Weighted by N_t (households under B19001, owner-occupied units under B25118):

```
H(b) = Σ N_t h_t / Σ N_t                 implied burden share
T(b) = Σ N_t T_t / Σ N_t                 share the tract-median rule calls burdened
U(b) = Σ N_t h_t (1 - T_t) / Σ N_t       overlooked / under-classified
O(b) = Σ N_t (1 - h_t) T_t / Σ N_t       over-classified
D(b) = U + O      MR(b) = U / H      OR(b) = O / T
```

The identity **H − T = U − O** is exact by construction, and holds numerically
at every level in both universes (max |error| 1.9e−16).

---

## A. Is there a coding bug in the current H7 implementation?

**NO.**

| evidence | result |
|---|---|
| published `hbs`, `tract_classification_share`, `delta`, Step-E `hbs` re-derived independently | reproduced exactly (max |diff| 9.4e−18) — `09_existing_h7_reproduction.csv` |
| 15 synthetic tracts with hand-computed answers, run through the production `bracket_mass_below` | **15/15 mass values match the hand calculation** — `08_synthetic_unit_tests.csv` |
| ACS variables `B19001_002E…B19001_017E` and their order vs `core_stats.B19001_COLS` | correct, no off-by-one |
| bracket counts vs published `B19001_001E` total, 25,486 tracts | max abs diff **0.0** |
| edges contiguous / increasing; midpoints = `core_stats.B19001_MIDPOINTS` | pass, including the open top ($200k–$300k → $250k) |
| interpolator monotone in Y*; 0 at Y*=0; total above the top edge | pass |
| scale: b = 0.0096 (ratio, not percent); Y* ∈ [$32,753, $474,558]; premium and income both annual USD | pass — no ×100, /100 or /12 error |
| `FIAR_median == median_premium / median_hh_income` | pass to 1e−10 |
| confirmatory row uses `median_premium`, not `mean_premium` | pass |
| SQ2 threshold τ* read or used anywhere in the H7 block | **no** — τ* survives only in prose recording the 2026-08-09 change of reference |
| income-tercile weights leaking into the national weights | **no** — terciles appear only in the illustrative decomposition |
| reference read from the canonical SQ1 table at run time, selected by column values | pass (`02_fiar_distribution_2024.csv`, year=2024 / policy_count / P50) |

Four synthetic cases initially reported FAIL. All four were **errors in the
audit's own expected values** (I asserted T=1 where the tract median sits at or
above Y*), not production defects; the production mass was right in every one.
They are corrected in the committed test table and now double as equality tests:
in cases **F** and **G** the median equals Y* exactly and the strict rule
correctly returns T = 0.

**Two things are absent rather than wrong**, and they are the substance of the
redesign: production computes **no U(b), no O(b), no MR(b), no D(b)** anywhere.
H7b computes the tract-level ingredient of U (its `overlooked_share` *is* h_t,
restricted to tracts the rule does not call burdened) but never aggregates it
nationally and never puts the over-classified counterpart beside it.

---

## B. Why were the household-weighted and tract-level national shares so similar?

**Cancellation — almost perfect, and essentially coincidental.**

At the current H7 reference (b = 0.9617 %), B19001, household-weighted:

| quantity | value |
|---|---|
| H (implied burden share) | 0.5080 |
| T (tract-median rule share) | 0.5089 |
| **net H − T** | **−0.00093** |
| **U (overlooked)** | **0.1564** |
| **O (over-classified)** | **0.1573** |
| D (total disagreement) | 0.3137 |
| MR = U/H | 0.3079 |
| OR = O/T | 0.3091 |
| cancellation ratio min(U,O)/max(U,O) | **0.994** |

The two methods do **not** classify nearly the same population. They disagree
about **31.4 % of all households** — roughly 14.0 million of 44.75 million — and
the disagreement is split so evenly between the two directions that the net
statistic is 0.1 % of it. Read the arithmetic literally: the published |delta| of
0.00093 is **1/337th** of the disagreement it is the net of.

Quantified split of the answer the brief asks for:

| component | share of households |
|---|---|
| genuine agreement (both rules give the same call, in expectation) | 0.6863 |
| under-classification U | 0.1564 |
| over-classification O | 0.1573 |
| of which cancels in the net statistic | 0.1564 (99.4 % of the smaller side) |
| coding error | **0.0** — see A |

**Where the cancellation comes from** (`05_cancellation_decomposition.csv`) — it
is not uniform, it is a clean income gradient:

| income tercile | tracts | H | T | U | O | net H−T | MR |
|---|---|---|---|---|---|---|---|
| low | 10,252 | 0.6847 | 0.8775 | 0.0503 | **0.2432** | **−0.1928** | 0.074 |
| medium | 7,433 | 0.5059 | 0.5140 | 0.1834 | 0.1914 | −0.0080 | 0.363 |
| high | 7,801 | 0.3073 | 0.0813 | **0.2524** | 0.0264 | **+0.2260** | 0.821 |

In low-income tracts the median rule *over*-calls by 19 pp; in high-income tracts
it *under*-calls by 23 pp. The national near-zero is these two errors meeting in
the middle. The published tercile decomposition already showed this — the audit's
contribution is to show that the same cancellation persists *within* the middle
tercile (U = 0.183 vs O = 0.191), so it is not merely a between-tercile artefact.

**One candidate explanation is ruled out.** T uses the published B19013 median
while h uses the B19001 brackets, and the two disagree by more than $5,000 in
14.3 % of tracts. Recomputing T from a median interpolated from the *same*
bracket table changes T by at most 0.002 at any level and U by at most 0.001
(`03_burden_grid_b19001.csv`, `tract_rule = interpolated_median`). The
misclassification is **within-tract income dispersion**, not an inconsistency
between two ACS tables.

**And the near-zero is a coincidence of where the reference sits.** The net gap
H − T changes sign between b = 0.5 % (−0.115) and b = 2 % (+0.160). The H7
reference, 0.9617 %, lands almost exactly on that crossing.

---

## C. Does B25118 materially improve population alignment?

**Conceptually yes, empirically modestly — and it is not a free win.**

Retrieval and validation (`07_sample_and_join_audit.csv`,
`output/diagnostics/h7_measurement/input_b25118_2024_metadata.json`):

| item | value |
|---|---|
| table | **B25118**, *Tenure by Household Income in the Past 12 Months (in 2024 Inflation-Adjusted Dollars)* |
| universe | **Occupied housing units** (B19001's is *Households*) |
| variables | owner subtotal `B25118_002E`; categories `B25118_003E…B25118_013E` (11) — read back from the official `/groups/B25118.json` metadata and label-checked, never guessed |
| dataset / vintage | `acs/acs5` 2024 = ACS 2020–2024 5-year — the **same vintage and inflation basis** as production's B19001 |
| retrieved | 2026-08-19T11:56:40Z, 84,401 tracts |
| join to the production panel | 24,853 direct + **633 by vintage successor sum** (the same exact-partition rule 07 uses for B19001) = **25,486, zero unjoined** |
| Connecticut | 285/285 joined; 282 direct on planning-region GEOIDs, 3 via vintage rescue |
| category sums vs `B25118_002E` | max abs diff **0.0** across all 84,401 ACS tracts |
| owner subtotal vs the project's independent B25003 `owner_occupied` | max abs diff **0.0** across all 24,853 direct tracts |
| attrition | **1 tract** (owner_total = 0) |
| coverage | 32,258,958 owner-occupied units vs 44,750,910 households — **72.1 %** |

**In favour.** The universe moves toward the NFIP owner-occupied population:
same vintage, same inflation basis, an exact match against the project's own
tenure count, no meaningful sample loss, and — unlike B25119, which carries only
a median — it supplies a *bracket distribution*, which is what H7 needs. Note the
consequence for `07_acs_nfip_match.py`: the comment there says the B25119 owner
basis "receives no vintage reconstruction at all" **because no owner-occupied
bracket table is pulled**. B25118 is exactly that missing table, so adopting it
would close that gap (633 tracts).

**Against, and material.**
1. **It is still not the policyholder population.** Owner-occupied ≠
   owner-occupied single-family ≠ NFIP-insured. Nothing derived from it may be
   called policyholder income.
2. **Coarser brackets.** 11 categories against B19001's 16, and the top category
   opens at **$150,000** rather than $200,000. The interpolation assumption
   therefore does *more* work: at b = 0.5 % the audit's Y* falls inside the open
   top category for **62.8 %** of owner-occupied units, against 19.3 % under
   B19001. That is visible in the bounds (F below).
3. **CV and entropy are not portable.** B19001's midpoints and the 16-category
   entropy cannot be reused; B25118 needs its own midpoints, and entropy is not
   comparable across tables at all (max ln 11 = 2.398 vs ln 16 = 2.773).

**Empirically** (`04_b19001_vs_b25118.csv`): owners are richer, so H is 3–8 pp
lower at every level and U is lower in absolute terms — but **MR is uniformly
slightly higher** (e.g. 0.799 vs 0.773 at 2 %). Every qualitative conclusion in
this report is identical under both universes. **The choice of universe does not
drive the finding**, which is the useful result: it means the redesign can be
justified on construct validity rather than on whether the number moves.

---

## D. Does tract-median misclassification vary across the 0.5–5 % grid?

**Yes, strongly — and not monotonically.** B19001, household-weighted
(`03_burden_grid_b19001.csv`; B25118 in `02_…`, same shape):

| b | H | T | U | O | net H−T | D | MR | OR | tracts called burdened |
|---|---|---|---|---|---|---|---|---|---|
| 0.5 % | 0.7707 | 0.8858 | 0.0412 | 0.1563 | **−0.1151** | 0.1975 | 0.053 | 0.176 | 22,708 |
| 1 % | 0.4920 | 0.4809 | 0.1630 | 0.1520 | +0.0110 | **0.3150** | 0.331 | 0.316 | 13,167 |
| 2 % | 0.2532 | 0.0929 | **0.1957** | 0.0355 | **+0.1602** | 0.2312 | 0.773 | 0.382 | 2,840 |
| 3 % | 0.1620 | 0.0221 | 0.1489 | 0.0090 | +0.1399 | 0.1579 | 0.919 | 0.409 | 714 |
| 4 % | 0.1169 | 0.0070 | 0.1129 | 0.0030 | +0.1099 | 0.1159 | 0.966 | 0.425 | 232 |
| 5 % | 0.0908 | 0.0022 | 0.0895 | 0.0010 | +0.0886 | 0.0905 | 0.986 | 0.436 | 72 |

Adjacent-level changes, stated rather than smoothed:

- **net H − T**: −0.115 → +0.011 → +0.160 → +0.140 → +0.110 → +0.089. **Sign
  change** between 0.5 % and 1 %, peak at 2 %, then decline. Not monotonic.
- **U**: rises 0.041 → 0.163 → 0.196, then **falls** to 0.089. Peak at 2 %.
- **O**: falls monotonically, 0.156 → 0.001.
- **D**: rises to a peak of 0.315 at 1 %, then falls monotonically to 0.091.
- **MR**: **monotonically increasing** at every step, 0.053 → 0.986.
- **OR**: monotonically increasing, 0.176 → 0.436.

Sample composition changes drastically across the grid and must travel with any
statement about it: at 0.5 % the rule calls 22,708 of 25,486 tracts burdened; at
5 % it calls 72. The 5 % column describes an almost-empty tract-rule positive set,
which is why OR there rests on very few tracts.

---

## E. At higher burden levels, does the tract-median method miss a larger fraction of the implied-burdened households?

**Yes — on the rate; no — on the absolute quantity.** This is exactly the
distinction the brief demanded, and here it is the whole story.

- **MR(b) = U/H rises monotonically**, 0.053 → 0.331 → 0.773 → 0.919 → 0.966 →
  0.986 (B19001); 0.064 → 0.990 (B25118). At b = 5 % the tract-median rule misses
  **98.6 %** of the households implied to exceed the level.
- **U(b) in absolute terms peaks at 2 % (0.196) and then falls** to 0.089 at
  5 % — lower than at 1 %.

Both statements are true simultaneously: as b rises, the implied-burdened
population shrinks and concentrates in the low-income tail of tracts whose
*median* is nowhere near the cutoff, so the rule catches an ever-smaller
fraction of an ever-smaller group. Reporting only the absolute overlooked share
would suggest the problem peaks at 2 % and recedes; reporting only the rate would
suggest it grows without limit. Neither alone is honest.

The mechanism is directly visible: MR is high exactly where dispersion matters.
Among tracts the rule does **not** call burdened, the rank correlation between
bracket CV and U_t is 0.45 at 0.5 %, rising to **0.76 at 2 %**
(`11_within_tract_heterogeneity.csv`), and the correlation between distance from
the cutoff and U_t is strongly negative throughout (Spearman −0.79 to −0.94).
Both hold under B25118 with its own midpoints (CV correlations 0.26 → 0.76).

---

## F. How sensitive are the results to within-bracket interpolation?

**H is sensitive; U is moderately sensitive; MR is robust.**
`06_interpolation_bounds.csv` — no parametric within-bracket distribution was
invented; the bounds put *all* cutoff-bracket mass below, then above, Y*.

B19001 (all households):

| b | H lower | H linear | H upper | U lower | U linear | U upper | MR lower | MR linear | MR upper |
|---|---|---|---|---|---|---|---|---|---|
| 0.5 % | 0.721 | 0.771 | 0.827 | 0.036 | 0.041 | 0.050 | 0.049 | 0.053 | 0.061 |
| 1 % | 0.443 | 0.492 | 0.543 | 0.142 | 0.163 | 0.187 | 0.320 | 0.331 | 0.345 |
| 2 % | 0.235 | 0.253 | 0.278 | 0.181 | 0.196 | 0.216 | 0.772 | 0.773 | 0.777 |
| 5 % | 0.076 | 0.091 | 0.104 | 0.074 | 0.089 | 0.103 | 0.985 | 0.986 | 0.987 |

B25118 (owner-occupied) is **wider**, as its coarser categories imply — at 0.5 %,
H ∈ [0.619, 0.883] against a point estimate of 0.711, because Y* falls in the
open top category for 62.8 % of units at that level. Its MR is nonetheless just
as tight (0.055–0.084 at 0.5 %, 0.990–0.991 at 5 %).

**Reading.** Any *level* statement about H (and therefore about the absolute size
of the overlooked population) inherits a band of ±5 pp or more and should be
reported with the bounds. Every *ratio* statement — MR, and the qualitative
pattern in D and E — survives the assumption intact, at both ends, in both
universes. If the redesigned H7 rests on MR, the interpolation assumption is not
load-bearing; if it rests on H, it is.

---

## G. Is the redesigned H7 promising enough to retain?

### **PROMISING BUT REQUIRES METHODOLOGICAL REVISION**

*This verdict is about the measurement design, not about statistical significance.*

**Why promising.**
1. The phenomenon is large and real: 31 % of households classified differently by
   the two rules at the current reference; MR from 5 % to 99 % across the grid.
2. The current single-number estimand was hiding it. U and O are each ~0.16 at
   the reference and the reported delta is −0.0009. A quantity that is the
   difference of two errors 170× its own size is a fragile thing to have made the
   confirmatory test.
3. It is a measurement claim that needs no causal identification — the estimand
   is an arithmetic property of published ACS distributions plus NFIP premiums.
4. It is robust where it matters: identical qualitatively under both income
   universes, under both median sources, and across the interpolation bounds.
5. It has a clear policy reading — area-median targeting misses households in
   exactly the direction means-testing is meant to catch, and the miss is
   concentrated in high-income tracts (MR 0.82 there vs 0.07 in low-income tracts).

**Why revision is required.**
1. **The estimand must change.** The net delta is the wrong summary; U, O, MR, D
   are the informative quantities and none exists in production.
2. **The grid, not a level.** The sign of H − T changes inside the grid, so any
   single-level result is an artefact of the level chosen. This is also why
   picking the level *after* seeing results would be indefensible.
3. **One-sided directional inference no longer fits.** The old H7a direction
   (delta > 0) is false at 0.5 %, true at 2 %, and near-zero at the current
   reference — the direction is a function of b, not a property of the world.
4. **Interpolation bounds must be carried** on every H-level statement (F).
5. **The population caveat is load-bearing.** Neither B19001 nor B25118 is the
   NFIP policyholder population, and h_t(b) is a statement about *implied* burden
   for households in the tract, not about premiums those households actually pay.
6. **Premium heterogeneity is ignored on the numerator side.** Every household in
   a tract is assigned the tract's *median* premium, so the design accounts for
   income dispersion while assuming premium homogeneity. That asymmetry is the
   most obvious line of attack on the redesign.

---

## H. QUESTIONS_FOR_METHODS_PROFESSOR

Only what the audit could not settle. No email drafted.

1. **Estimand.** Is the defensible estimand the *function* b ↦ (U(b), O(b),
   MR(b)) over a preregistered grid, or a single scalar at a justified level? If
   the function, what is the appropriate summary — a curve reported descriptively,
   or an integrated/averaged functional?
2. **Confirmatory status.** Can a *measurement-discrepancy* quantity be
   confirmatory at all, given that H − T ≠ 0 is guaranteed by within-tract
   dispersion whenever the distribution is non-degenerate? Is a point null here
   ever informative, or is the honest framing purely descriptive with uncertainty
   bands?
3. **Direction.** Given that sign(H − T) changes inside the grid, is a directional
   hypothesis defensible at any level, and if so on what a-priori grounds?
4. **Multiplicity.** If six levels are reported, does Holm/Bonferroni apply at
   all, given the six statistics are computed from the same tracts and are
   mechanically near-perfectly dependent (a smooth function of one b)? Or is a
   simultaneous band (e.g. bootstrap sup-t over the grid) the right object?
5. **Uncertainty.** County-block bootstrap resamples tracts only. It captures
   neither ACS sampling error in the bracket counts and medians (MOEs are in the
   panel and unused here) nor NFIP premium sampling. For a *measurement*
   quantity, is tract-composition uncertainty the relevant one at all, or should
   the ACS MOEs dominate the interval?
6. **Interpolation.** Is reporting a linear point estimate flanked by the
   assumption-free bounds sufficient, or is a shape assumption inside the cutoff
   bracket (e.g. Pareto tail on the open top category) expected in this
   literature?
7. **The open top category.** With B25118 topping out at $150,000, and Y* falling
   inside that open category for 63 % of units at b = 0.5 %, is the low end of the
   grid usable under that universe at all?
8. **Premium homogeneity.** Is it acceptable to model income dispersion within a
   tract while holding the premium at the tract median — and if not, what is the
   minimal defensible correction given that policy-level premiums are observed but
   are not linkable to household income?
9. **Universe.** Owner-occupied (B25118) vs all households (B19001): which is the
   right denominator for a claim about *flood-insurance* affordability targeting,
   given that NFIP policyholders are a subset of owners but renters can hold
   contents policies?
10. **Relation to CBO/Choi.** Does reframing H7 as classification error move it
    outside the CBO (2017) tract-median tradition the thesis benchmarks against,
    and does that create a comparability problem for SQ1?

---

## REQUIRES_AUTHOR_DECISION

No agent decision on any of these.

| # | open item | what the audit can say |
|---|---|---|
| 1 | final H7 hypothesis wording | not drafted here |
| 2 | whether H7 remains confirmatory | the old confirmatory quantity is a near-perfect cancellation; see G and Q2 |
| 3 | framing: classification error / targeting error / measurement discrepancy | all three are supportable by the same numbers; the choice is rhetorical and normative |
| 4 | primary burden level, if any | **must not** be chosen from these results — the sign of H−T changes across the grid |
| 5 | grid-as-estimand vs one level | see D; the grid carries information a level destroys |
| 6 | final interpolation treatment | bounds are computed (`06_…`); which becomes primary is the author's |
| 7 | whether bootstrap inference is appropriate | not run; see Q5 |
| 8 | multiple-testing treatment across levels | not applied; see Q4 |
| 9 | B25118 replaces or supplements B19001 | both grids exist and agree qualitatively; see C |
| 10 | final thesis figures | the five here are diagnostic and stamped as such |

---

## Output inventory

| file | contents |
|---|---|
| `01_current_h7_definition.md` | line-by-line reconstruction of the current H7, with every formula |
| `02_burden_grid_b25118.csv` | full grid, B25118 owner-occupied, both tract-median rules |
| `03_burden_grid_b19001.csv` | full grid, B19001 all households, both tract-median rules |
| `04_b19001_vs_b25118.csv` | universe comparison at every level |
| `05_cancellation_decomposition.csv` | H, T, U, O side by side — overall and by income tercile, at the H7 reference and every grid level |
| `06_interpolation_bounds.csv` | assumption-free lower/upper bounds vs linear interpolation |
| `07_sample_and_join_audit.csv` | B25118 retrieval, join routes, CT, attrition |
| `08_synthetic_unit_tests.csv` | 15 hand-computed tracts vs the production interpolator |
| `09_existing_h7_reproduction.csv` | published H7 quantities vs independent recomputation |
| `10_implementation_checks.csv` | all 48 PASS/FAIL checks with detail |
| `11_within_tract_heterogeneity.csv` | dispersion, entropy and their relation to U_t |
| `figures/figA…figE` | the five required diagnostic figures, each stamped |
| `../h7_measurement/input_b25118_2024.parquet` + `_metadata.json` | cached ACS input, kept out of the canonical pipeline |

## Notes for the author

1. **Environment.** `matplotlib.savefig`, `np.corrcoef`, `pandas.corr` and any
   OLS terminate the interpreter (exit 127, no traceback) when
   `envs/python_course/python.exe` is invoked by absolute path without the env's
   DLL directories on PATH. Use `conda run -n python_course` or prepend
   `$ENV;$ENV/Library/bin;$ENV/Library/mingw-w64/bin;$ENV/Scripts`. This is an
   invocation issue, not a package defect.
2. **Directory convention.** The brief specified
   `output/diagnostics/h7_measurement_audit/`; the repository's existing
   convention is `output/tables/diagnostics/<name>/`. The brief was followed.
   Note that `.gitignore` excludes `output/*` except `output/tables/`, so these
   diagnostic outputs are untracked.
3. `scripts/h7_audit_fetch_b25118.py` reads `config.CENSUS_API_KEY`; the key is
   never written to any output.
