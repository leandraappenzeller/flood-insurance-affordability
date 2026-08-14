# SQ3 baseline hashes — the before-image for the 2026-07-30 SQ3 rebase

> **RETIRED — 2026-08-14.** Baseline hashes for the **former coastal/inland
> SQ3 analysis**, retired in the restructure of that date. Kept as the
> before-image those decisions were measured against. Not a current reference.

Task 0 of the SQ3 rebase brief. This is the regression reference every later
package diffs against. There was no frozen SQ3 baseline before this run: neither
`data/processed/sq3_coastal_inland_grouping.csv` nor `output/sq3/` existed, so
the SQ3 stages had never been run in their current form.

Produced by running the CURRENT (pre-edit) code at commit `3549c65`, clean
working tree:

```
python src/11_SQ3_statecomparison.py     # crashed AFTER writing all artefacts (see below)
python src/11_SQ3_coastal_inland.py      # exit 0
python src/11b_SQ3_robustness.py         # crashed AFTER writing all artefacts (see below)
```

Environment: Python 3.14.6, numpy 2.5.0, pandas 3.0.3, duckdb 1.5.4.
Note this differs from the author's SQ2 final-run environment (Python 3.12.13),
so these hashes are an AGENT-run reference for detecting change, not citable
artefacts (decisions_sq1.md D9).

## Two pre-existing crashes found by this run

Both are latent bugs in the committed code, not consequences of the rebase.
Both occur AFTER every CSV has been written, so the artefact hashes below are
complete and valid as a before-image.

1. **`11_SQ3_statecomparison.py:1877`** — `KeyError: 'scope'`.
   `print_final_summary` calls `_threshold_key_result(threshold['primary'])`
   with no guard, but `primary` is an empty `DataFrame()` whenever section 4 is
   disabled. `print_threshold_section` guards this correctly (line 1695);
   `print_final_summary` does not. Consequence: `sq3_statecomparison_manifest.json`
   is never written and `sq3_fl_az_il_summary.txt` is truncated mid-summary.

2. **`11b_SQ3_robustness.py:628`** — `NameError: name 'REPORT_MODE' is not defined`.
   The module docstring (line 27) claims it reuses `REPORT_MODE` from
   `11_SQ3_statecomparison.py`, but the binding block (lines 89–108) omits it.
   Consequence: `sq3_robustness_manifest.json` is never written.

## SHA-256 — data/processed

| File | SHA-256 |
|---|---|
| `dyn_coastal_inland_national.csv` | `A14A5A99610929D303AB82C9B71D061EC180816DAB1AD04939950FDBA91709E2` |
| `dyn_fl_az_il.csv` | `8EBF8E0E1515487A7A1384A51D563450DD7D793B1C44CA40971FDB271A7035AE` |
| `fiar_coastal_inland_comparison.csv` | `76BDD2D053F416EE728A4DB2C523575D0BF39DA9C9FDEDF991192CA8A5A83616` |
| `fiar_h2_fl_az_il_rank_test.csv` | `0F362115CFD2F766397CC729FDEAF86AEDDF18C836E5A4A78F02579664C53BE2` |
| `fiar_h2_state_rank_eal_corr.csv` | `C226A8DF63A0585C98D95448C91AE57F7C28C7FA3EB7B7DF36DB051EE33ED75A` |
| `fiar_h2_state_rank_summary.csv` | `110F5D6169652402C042388D99731AD84066BB6476639CD96B7D1079EAF23EB5` |
| `fiar_response_association_flazil.csv` | `17B7C787CF2F9DBC53DC030894B0A0C5D009A262F78E971E0FB4C0DE79AAC623` |
| `fiar_response_gradient_flazil.csv` | `41E5402FCAFCE6E2F2A4BD977D13C49CD5F3B992FE00109198E9C45056D02476` |
| `sq3_coastal_inland_grouping.csv` | `958D825FB4A348466C6A3EA6D53EC53BE493847F4E2DB77FCD2A47C024A9D9DA` |
| `sq3_flazil_flood_risk_profile.csv` | `96B829B60D2DDC6C647D78259A96817FA103B0BE98AFF6BD128FF455B6550015` |

## SHA-256 — output/sq3

| File | SHA-256 |
|---|---|
| `fl_az_il/01_flood_risk_profile.csv` | `96B829B60D2DDC6C647D78259A96817FA103B0BE98AFF6BD128FF455B6550015` |
| `fl_az_il/02_fiar_levels.csv` | `45AB016E8BD52C873B85C613E0060569FA542CB8339D9580397B78B2069E56BA` |
| `fl_az_il/02_fiar_percentile_comparison.csv` | `0F362115CFD2F766397CC729FDEAF86AEDDF18C836E5A4A78F02579664C53BE2` |
| `fl_az_il/02_fiar_risk_correlation.csv` | `C226A8DF63A0585C98D95448C91AE57F7C28C7FA3EB7B7DF36DB051EE33ED75A` |
| `fl_az_il/03_fiar_indicator_association.csv` | `48EB7FFDD4436EFC3B43F8902076740A2E2D7EABC5EF6F5F386A6301CC72A6F2` |
| `fl_az_il/03_indicator_comparison.csv` | `8EBF8E0E1515487A7A1384A51D563450DD7D793B1C44CA40971FDB271A7035AE` |
| `fl_az_il/06_tsunami_robustness_correlation.csv` | `04671C12E7EDDACC065AC7B57CC82AB1101EAA8FECB61971BCAC924A557046F1` |
| `fl_az_il/06_tsunami_robustness_ranks.csv` | `6F954ACF3E171489C2B59B6C6DAD25909B00BE9337D681D39C2F0A9B2F01F67B` |
| `fl_az_il/sq3_fl_az_il_summary.txt` | `769396078F22F86CC4C3C49A04CC7ECD7AF1604B9B38E1A3D420460DE2391DE0` |
| `fl_az_il/sq3_fl_az_il_robustness_summary.txt` | `4C2DAA9FFA3D40E655490E5877A8CE6E577A162712EA43622768BD8863FD8E68` |
| `coastal_inland/sq3_coastal_inland_manifest.json` | `072433A6AC0BFF438620A02E1CA12EF790E3D44D7E0381933470682A4204313A` |

Log files (`*.log`) are a per-run transcript and are excluded from the
comparison set — they embed timestamps and differ between identical runs.

## Files the baseline deliberately does NOT contain

Confirming these are dead outputs, not omissions:

- `data/processed/threshold_*_flazil*.csv` — section 4 is disabled, so the
  FL/AZ/IL Hansen battery is not produced.
- `output/sq3/fl_az_il/04_threshold_primary.csv`, `04_threshold_secondary.csv`,
  `04_threshold_robustness.csv` — the report layer's `_save()` skips empty frames.
- `output/sq3/fl_az_il/05_threshold_robustness_report.csv` — 11b Part A skipped.
- `output/sq3/fl_az_il/sq3_statecomparison_manifest.json` and
  `sq3_robustness_manifest.json` — not written, due to the two crashes above.

## Measurement M0 (author decision D-E1) — the empirical coastal/inland grouping

`data/processed/sq3_coastal_inland_grouping.csv`, Illinois row, verbatim:

```
state_abbr,group
IL,coastal
```

Coastal states: **31**. Inland states: **20**. Total rows: 51.

Coastal (31): AK, AL, CA, CT, DC, DE, FL, GA, HI, IL, IN, LA, MA, MD, ME, MI,
MN, MS, NC, NH, NJ, NY, OH, OR, PA, RI, SC, TX, VA, WA, WI

Inland (20): AR, AZ, CO, IA, ID, KS, KY, MO, MT, ND, NE, NM, NV, OK, SD, TN,
UT, VT, WV, WY

**Illinois classifies COASTAL** under the operative definition (≥1 tract with
`CFLD_EALT > 0` in FEMA NRI), because of its Lake Michigan shoreline. This is
the measured answer D-E1 called for; the SQ3 prose follows it.
