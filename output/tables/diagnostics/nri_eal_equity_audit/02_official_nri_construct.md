# 02 — What FEMA's Expected Annual Loss is, from official documentation only

**DIAGNOSTIC — NOT FOR THESIS REPORTING.** Every claim below is sourced from
official FEMA documentation. Where documentation does not settle a point it is
labelled **NOT ESTABLISHED FROM OFFICIAL DOCUMENTATION** rather than inferred
from column names or general knowledge.

## Sources used

| # | document | version / date | URL |
|---|---|---|---|
| S1 | National Risk Index Data — Technical Documentation | **v1.20**, December 2025 (PDF metadata title "National Risk Index v1.20 Technical Document"; revision history: revision 1, December 2025) | https://www.fema.gov/sites/default/files/documents/fema_national-risk-index_technical-documentation.pdf |
| S2 | National Risk Index Data — Version and Update Documentation | December 2025 | https://www.fema.gov/sites/default/files/documents/fema_national-risk-index_data-version-update-documentation.pdf |

`hazards.fema.gov` (the NRI data-download host, and the source of the project's
raw CSV) was **unreachable from this environment** — every request returned
connection failure, which independently confirms the note in `src/08_NRI.py`.
The NRI Data Dictionary hosted there could therefore not be retrieved, so field
semantics below come from S1's methodology sections rather than from the
dictionary file. Fields S1 does not name are marked NOT ESTABLISHED in
`03_raw_nri_schema_relevant_fields.csv`.

## Which data version the project holds

S2 lists the complete release history: v1.17.0 (October 2020), v1.18.0 (August
2021), v1.18.1 (November 2021), v1.19.0 (March 2023), **v1.20.0 (December 2025
documentation; publicly released 25 June 2025)**. There is **no November 2024
data version**, so the `_NRI_VINTAGE = "November 2024"` label in
`src/13_figures.py:3812` does not name a FEMA release.

The project's file can nonetheless be dated from its own schema: S2 records that
**"The v1.20.0 release has updated the name of 'Riverine Flooding' to 'Inland
Flooding'"**. `data/raw/NRI_Table_CensusTracts.csv` contains `IFLD_*` columns and
**no** `RFLD_*` columns, so it is a **v1.20.0** extract, and S1 (v1.20) is the
version-appropriate documentation for it. The stale vintage label is a
provenance-labelling issue for the author, not an analysis error.

---

## A. What Expected Annual Loss is

> "The Expected Annual Loss for each Census tract or county is **the average
> economic loss in dollars resulting from natural hazards each year**. Expected
> Annual Loss is computed for each hazard type and only quantifies loss for
> relevant consequence types (i.e., buildings, population, or agriculture)."
> — S1 §4.4, p. 4-6 (paraphrase of the definitional sentences)

EAL is a **combination**, not any one of hazard / exposure / consequence. S1
§3.2 states that EAL Values are calculated from three factors:

```
EAL(consequence type) = Exposure x Annualized Frequency x Historic Loss Ratio
```

where Exposure is "the economic value of exposed population, buildings, and
agriculture to a given hazard type", Annualized Frequency is "the probability of
that hazard type's occurrence each year", and the Historic Loss Ratio is "the
expected proportion of the exposed Values that may be lost due to a hazard
occurrence" (S1 §3.2, p. 3-2; Table 17, pp. 5-44/5-45).

So EAL simultaneously carries **hazard likelihood**, **what is there to be
damaged**, and **how much of it is historically lost**. It is a modelled
*outcome* quantity in dollars per year, not a measure of physical hazard, and
not a measure of exposure — exposure is a *separate* published field
(`*_EXPB`, `*_EXPPE`, `*_EXPA`, `*_EXPT`).

## B. Which consequence types enter EAL

S1 Table 17 (p. 5-45) shows the calculation for one hazard across all three
consequence types and states: **"The Values for each consequence are summed up
to produce total Expected Annual Loss Value"**. For the two flood hazards the
documentation is explicit and hazard-specific:

| hazard | documented tract-level identity | source |
|---|---|---|
| Coastal Flooding | `CFLD_EALT = building EAL + population-equivalence EAL` | S1 §7.6, **Equation 33**, p. 7-13 |
| Inland Flooding | `IFLD_EALT = building EAL + population-equivalence EAL + agriculture EAL` | S1 §15.7, **Equation 95**, pp. 15-16/15-17 |

Coastal Flooding has **no agriculture term**: S1 §4.4 lists the hazards for which
agriculture is a relevant consequence type — Cold Wave, Hail, Heat Wave,
Hurricane, **Inland Flooding**, Strong Wind, Tornado, Wildfire, Winter Weather —
and Coastal Flooding is not among them ("Agriculture is considered a relevant
consequence type for hazard types where it has historically contributed greater
than 1% of the total reported losses").

Both identities are verified numerically on the project's own file in
`04_eal_component_identity.csv`.

Units differ between two population fields, and confusing them would be an
error: `*_EALP` is population loss **in people** (fatalities plus injuries/10),
while `*_EALPE` is the **monetised** population-equivalence value in dollars. It
is `EALPE`, not `EALP`, that enters `EALT`.

## C. Poverty and social vulnerability — is either mechanically inside EAL?

### **NO.**

Social Vulnerability is a **separate component of the Risk Index**, applied to
EAL *after* it is computed:

> "The Social Vulnerability and Community Resilience components are combined into
> one Community Risk Factor which is **multiplied by the Expected Annual Loss
> component** to calculate risk" — S1 §3.1, Equation 2, p. 3-1

```
Risk Index Value = Expected Annual Loss  x  Community Risk Factor
Community Risk Factor = f(Social Vulnerability / Community Resilience)
```

Social Vulnerability's own source data is the **Census Community Resilience
Estimates Social Vulnerability Measure**, built from 10 socioeconomic variables,
of which the **first listed is Income-to-Poverty Ratio** (S1 §4.1.1, p. 4-2).
Poverty is therefore inside the NRI's *Risk* products (`RISK_VALUE`,
`*_RISKV/RISKS/RISKR`) and inside `SOVI_*` — but **not** inside any `*_EAL*`
field.

The project uses `CFLD_EALT` and `IFLD_EALT` only. It reads **no** `RISK*` and
**no** `SOVI*` column (verified across `src/08_NRI.py` and the equity stages).
So the socioeconomic content of the NRI never enters the project's flood
measure.

The three EAL inputs are, by documentation, free of household-level
socioeconomics: exposure comes from **Hazus 6.0 building values / population**
(derived from the 2020 Census) and **USDA 2017 Census of Agriculture** values
(S1 §5.3.2, pp. 5-9/5-11); annualized frequency comes from hazard occurrence
records; the Historic Loss Ratio comes from historical loss records. The one
socioeconomic parameter anywhere in EAL is the **Value of Statistical Life**,
and it is a **single national constant** — $13.7 million per fatality or ten
injuries (S1 §4.4, p. 4-6) — identical in every tract, rich or poor. It cannot
transmit any tract's income or poverty into its EAL.

## D. How population enters EAL — precisely

Population enters as an **exposure input to one consequence term**, then is
monetised. It does **not** rescale, normalise or divide the measure.

1. **Population exposure** = "the estimated number of people determined to be
   exposed to a hazard according to a hazard type-specific methodology. The
   maximum possible population exposure of an area … is its population as
   recorded in Hazus 6.0" (S1 §5.3.2, p. 5-10). Only the *exposed* part of a
   tract's population counts, not its whole population.
2. **Population loss** is modelled as exposure × annualized frequency ×
   population Historic Loss Ratio — a number of **fatalities and injuries**
   (`*_EALP`).
3. That loss is **monetised** at the constant Value of Statistical Life into
   `*_EALPE` (dollars).
4. `EALPE` is then **added** to building (and, for Inland Flooding, agriculture)
   EAL to form `EALT`.

Two statements that must not be conflated:

- **True:** population is an input to one additive consequence term of EAL.
- **False:** EAL is population-adjusted, per-capita, or a population-scaled
  quantity. It is an unnormalised dollar total, and its building term — which
  dominates empirically, see `08_eal_component_shares.csv` — is driven by
  **building value**, not by headcount.

The standalone `POPULATION` column is a **different quantity from the population
that enters the loss calculation**: it is the tract's total population as
recorded in Hazus 6.0 (S1 §5.3.2 describes it as the *maximum possible*
population exposure), whereas the loss term uses the hazard-specific *exposed*
subset. The project's `log_pop` is built from the standalone column
(`src/11_SQ3_equity.py:1054` via 08's artefact), i.e. from tract size, not from
flood-exposed population.

## E. Terms FEMA itself uses

| concept | FEMA's term | source |
|---|---|---|
| the dollar-per-year loss quantity | **Expected Annual Loss (Value)** | S1 §3.2, §4.4 |
| EAL × Community Risk Factor | **Risk (Index Value)** | S1 §3.1 |
| value that could be damaged | **Exposure** | S1 §5.3.2 |
| the socioeconomic component | **Social Vulnerability** | S1 §4.1 |

FEMA reserves the word **"Risk"** for the quantity that includes Social
Vulnerability and Community Resilience. The project's variable is EAL, not Risk
in FEMA's sense — which is exactly why calling it "flood risk" without a stated
definition invites a reader to assume socioeconomics are inside it when they are
not, and calling it "flood exposure" names a different NRI field entirely.
Preferred wording, supported by S1: **"modelled expected annual flood loss"**, or
where a shorter contextual label is needed, **"expected flood-loss risk"**.

## Points NOT established from official documentation

- The exact contents of the NRI Data Dictionary CSV (host unreachable), so a
  handful of raw fields carry the NOT ESTABLISHED label in
  `03_raw_nri_schema_relevant_fields.csv`.
- Whether the project's specific CSV download equals the June 2025 v1.20.0
  public release **bit for bit** — the file carries no version field. The IFLD
  naming establishes v1.20.0 as the *release*, not the exact refresh.
