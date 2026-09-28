# ACS overlapping-vintage interpretation

**DIAGNOSTIC — NOT FOR THESIS REPORTING**

## The estimate periods

Verified against the official Census API dataset metadata
(`api.census.gov/data/{year}/acs/acs5.json` and the group descriptions read by
`a20_acs_metadata.py`), and recorded per variable in
`21_acs_variable_vintage_comparability.csv`:

| analysis year | ACS 5-year release | estimate period |
|---|---|---|
| 2022 | ACS 2022 5-year | 2018–2022 |
| 2023 | ACS 2023 5-year | 2019–2023 |
| 2024 | ACS 2024 5-year | 2020–2024 |

The 2022 vintage is **2018–2022**. It is never 2017–2022.

## What follows, and what does not

Adjacent 5-year releases share **four of their five** survey years. The 2022 and
2023 releases have 2019, 2020, 2021 and 2022 in common; only 2018 leaves and
2023 enters. A difference between two adjacent vintages is therefore
**one-fifth new survey information plus four-fifths re-weighted overlap** — it
is *not* a clean one-year socioeconomic change, and it is heavily smoothed and
serially correlated by construction.

This matters most for the quantities the Equity block uses as context:

* **poverty** (B17001) — the share below poverty moves slowly across
  overlapping windows and understates any genuine one-year movement;
* **race/ethnicity composition** (B03002) — very slow-moving; an adjacent-vintage
  difference is close to noise plus a small demographic drift;
* **owner-occupied SFH stock** (B25032) — a housing-stock level, smoothed;
* **median household income** (B19013) — additionally denominated in a
  *different price year* per vintage (see `26_acs_dollar_basis.csv`).

## What it does NOT invalidate

Nothing here weakens the ACS variables' role as **baseline contextual
characteristics**. The frozen change design conditions on X at Y0 and models
ΔProtection over Y0→Y1; the covariate is a *level at the start of the interval*,
not a change. A smoothed five-year average is a perfectly serviceable — arguably
preferable — measure of a tract's standing socioeconomic context.

The interpretation rule for the extension is therefore:

* **USE** ACS 2022 as the 2022 baseline context for a 2022→2023 change model;
* **DO NOT** present an ACS-2022-to-ACS-2023 difference as a one-year change in
  poverty, composition, income or housing stock;
* **DO NOT** CPI-adjust anything automatically — see `26_acs_dollar_basis.csv`;
  the ratios the thesis uses are within-year and share one price basis.

## Sources

Estimate periods and universes are taken from the live Census API metadata
endpoints, recorded verbatim in `21_acs_variable_vintage_comparability.csv`
(`group_universe_*`, `group_description_*`, `label_*`). No period, universe or
label in this audit is inferred from a variable name.
