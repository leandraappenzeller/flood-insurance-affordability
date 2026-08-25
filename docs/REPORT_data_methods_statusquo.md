# Data & Methods — status-quo diagnostic

Read-only inventory of the repository at the anchor commit, organised so that each of
the five planned Data & Methods sections can be drafted from this document alone. No
judgement of the methods is offered. Every item carries exactly one status label from §8.

---

## 0. Header — environment and integrity

### 0.1 Integrity (verbatim)

Worktree: `C:/wt_dm_statusquo`, created with
`git worktree add --detach /c/wt_dm_statusquo 95a3974df0fd6411ae85a794c1a194125d70a0d1`.

```
$ git rev-parse HEAD
95a3974df0fd6411ae85a794c1a194125d70a0d1

$ git rev-parse --abbrev-ref HEAD
HEAD

$ git status --porcelain
(no output)
```

`HEAD` is detached at the anchor, as the brief permits. The working tree was empty of
changes at start and again after `pytest` (§0.3).

**One deviation from the letter of the brief, stated up front.** `output/figures/`,
`output/logs/`, `data/` and `config.py` are gitignored, so they do not exist in a fresh
worktree. Every claim in this report about an artefact **timestamp**, about a **log
line**, about `config.py`, or about a raw input file is therefore read from the author's
main working tree at
`c:/Users/LeandraAppenzeller/OneDrive - Appenzellers.ch/1. Ausbildung/ETH/2. Master/Masterarbeit/Code`,
**read-only** (`ls`, `stat`, `cat`, `pandas.read_csv`). Nothing there was written, moved
or executed. Where a fact comes from the main tree it is marked `[main tree]`. Everything
about **code** comes from the worktree at the anchor.

### 0.2 Interpreter and packages

The canonical interpreter is the conda environment `python_course` (`README.md:41`,
`docs/decisions_sq2.md:872`). Measured in this session:

```
python 3.12.13 | Windows-11-10.0.26200-SP0
```

Package list derived from `grep -h "^import|^from"` over `git ls-files '*.py'`, then
versions read read-only from that interpreter:

| package | version installed | pinned in `environment.yml`? |
|---|---|---|
| numpy | 2.5.0 | yes (conda section) |
| pandas | 3.0.3 | yes |
| duckdb | 1.5.4 | yes |
| pyarrow | 24.0.0 | yes (pip section, `environment.yml:203`) |
| scipy | 1.18.0 | yes (`environment.yml:208`) |
| matplotlib | 3.11.0 | yes |
| statsmodels | 0.14.6 | yes (`environment.yml:209`) |
| pytest | 9.1.1 | yes |
| requests | 2.34.2 | yes (`environment.yml:206`) |
| census | 0.8.27 | yes (`environment.yml:195`) |
| us | 3.2.0 | yes (`environment.yml:211`) |
| urllib3 | 2.7.0 | yes (`environment.yml:210`) |
| boto3 | 1.43.74 | **NOT FOUND** in `environment.yml` (grep pattern `boto3`) |
| botocore | 1.43.74 | **NOT FOUND** in `environment.yml` |
| scikit-learn | **NOT INSTALLED** | **NOT FOUND** in `environment.yml` (grep `scikit`) |

The last row is a hard fact about executability:

```
scripts/sq4_d1_spatial_inference.py:61-67 @ 95a3974
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.neighbors import BallTree
```

so that script cannot run in the canonical environment. Status: `IMPLEMENTED, NOT MATERIALISED`.

Stdlib and first-party imports found by the same grep and excluded from the table:
`__future__ argparse ast collections contextlib dataclasses datetime functools glob
hashlib importlib inspect io itertools json logging math numbers os pathlib pickle
platform re shutil ssl subprocess sys tempfile textwrap time tokenize types typing
urllib warnings`; first-party `config core_geo core_io core_stats sq1_core sq2_core
sq2_hls sq2_hls_diagnostics sq2_hls_mc sq2_slopes sq3_changes_core sq3_equity_compat
sq3_equity_core sq3_h7_core sq3_h9_core sq3_levels_core sq3_race_core audit_lib
a03_compare capture_sq2_baseline conftest`.

### 0.3 Test suite

Command (in the worktree; `PYTHONPATH` pointed at the main tree so the gitignored
`config.py` was importable — nothing was written there):

```
python -m pytest -q -p no:cacheprovider --tb=line -o addopts=""
```

Final summary line, verbatim:

```
77 failed, 2001 passed, 465 skipped, 3 warnings, 2 errors in 77.95s (0:01:17)
```

```
$ git status --porcelain          # immediately afterwards
(no output)
```

**What the 77 failures are.** All but one are caused by the absence of gitignored
artefacts in a fresh worktree, not by the code:

| failing module | count | cause read from the traceback |
|---|---|---|
| `tests/test_sq1_regression.py` | 35 | `data/processed/fiar_tract_*.parquet` / `matched_tract_*.parquet` "is in the baseline but absent from the working tree" |
| `tests/test_sq2_trim_diagnostic.py` | 14 | `FileNotFoundError: data/processed/threshold_h3_panel_*_FIAR_bivariate.parquet` |
| `tests/test_figure_input_contracts.py` | 9 | `ValueError: figure input contract check failed -- NO figure was drawn` |
| `tests/test_sq2_regression.py` | 8 | same missing per-cell panels |
| `tests/test_sq1_appendix.py` | 4 | `09d failed: … Run "python src/09_SQ1_national.py" before this appendix` |
| `tests/test_figure_generation_ledger.py` | 2 | `output/figures/**.png` absent |
| `tests/test_sq2_hls_grid.py` | 2 (errors) | artefact fixtures absent |
| `test_sq2_slopes`, `test_sq2_dii_diagnostic`, `test_figure_provenance`, `test_09b_upstream_alignment` | 4 | missing `data/raw` and `data/processed` inputs |
| **`tests/test_figure_registry.py`** | **1** | **code-only; see below** |

`tests/test_figure_registry.py::test_every_registered_figure_is_produced_by_exactly_one_save_site`
reads **no artefact at all** — it parses `src/13_figures.py` with `ast` — and it fails at
the anchor. Re-run in isolation it still fails. 35 registry stems are reported as having
"2 save site(s)", and every one of them names `line 5628`:

```
src/13_figures.py:5628 @ 95a3974
        _p5 = fig_path(f'{_v5["name"]}.png')
```

`tests/test_figure_registry.py:103-113` turns an f-string argument into a regex with `.+`
per interpolation and then strips a trailing `\.png`, leaving the pattern `.+`, which
matches every registry entry. This is a genuine failing test at the anchor; whether the
defect is in the resolver or in the save site is not determined here. Status:
`STATUS TO BE CLARIFIED WITH AUTHOR`.

For comparison, `docs/sq2_parked_items.md:37` records "41 pre-existing suite failures" as
of 2026-08-21, and `docs/decisions_sq2.md:1120` records that a 102-failure figure reported
in one session is **void** because it was measured on the wrong interpreter. The 77 above
is a measurement of *this* run, in a fresh worktree without `data/` or `output/figures/`,
under Python 3.12.13 / numpy 2.5.0 / pandas 3.0.3.

### 0.4 Script inventory

`git ls-files '*.py' | sort` returns **170** files. The full table — one row per script,
the first sentence of its module docstring verbatim, and how many other tracked `.py`/`.md`
files mention its basename — is in **Appendix B**, generated mechanically. Structural
summary:

| group | files | role |
|---|---|---|
| `src/` numbered `00`–`15` | 32 | the pipeline, ordered by data dependency (`README.md:65`) |
| `src/core_*.py` | 3 | neutral layers: `core_io` (files/hashes/git/manifests), `core_stats` (numbers), `core_geo` (tract geography) |
| `src/sq1_core.py`, `src/sq2_core.py`, `src/sq3_*_core.py`, `src/sq3_equity_compat.py` | 9 | per-question shared libraries |
| `src/sq2_hls*.py`, `sq2_validate_hansen.py`, `sq2_slopes.py`, `sq2_trim_diagnostic.py`, `sq2_eta_diagnostics.py`, `sq2_build_durlauf_johnson.py` | 8 | un-numbered SQ2 method modules and diagnostics |
| `run_sq1.py`, `config_template.py` | 2 | SQ1 chain runner; config template |
| `scripts/` | 58 | tools that read the pipeline but are not part of it (`README.md:72`), incl. the 22-file `scripts/equity_2022_audit/` |
| `tests/` | 58 | the suite plus three capture/fixture builders |

Two modules outside the `00`–`15` naming, listed here as the brief §6 requires and not
treated as a stop: `src/sq2_hls_diagnostics.py` and `src/sq2_hls_mc.py`. Their
un-numbered status is a recorded decision — `docs/decisions_sq2.md:1111`: the E-series
"move out of the scratchpad into one diagnostics module under src/, with no pipeline
stage number".

### 0.5 Non-script inventory

**140** tracked files carry the extensions the brief names. Full list in **Appendix C**.
Roles by directory:

| directory | n | role |
|---|---|---|
| `./` | 5 | `README.md`, `environment.yml`, `requirements.lock.txt`, `pytest.ini`, `pyrightconfig.json` |
| `docs/` | 34 | 3 preregistrations, 4 decision records, 1 provenance inventory, 1 HLS algorithm transcription, 2 dead-code reports, 1 parked-items register, 2 results/baseline manifests, 20 dated audits and diagnostics |
| `hansen/` | 6 | Hansen's own distributed R (`thr_est.R`, `thr_het.R`, `thr_test.R`, `growth.R`, `readme.R`, `dj_readme.R`) plus the data file `dur_john.dat` |
| `archive/` | 4 | the 2026-07-24 `threshold_h4` archive plus its README |
| `data/` | 2 | `data/README.md` (the boundary rule); `data/reference/dur_john_python.manifest.json` |
| `tests/baseline/` | 5 | `BASELINE_MANIFEST.json`, `sq1_current/MANIFEST.sha256`, `sq2_current/MANIFEST.json`, two READMEs |
| `tests/fixtures/` | 1 | `sample_manifest.txt` |
| `output/tables/**` | ~82 | run manifests (`*_manifest.json`, `provenance.json`) plus two committed markdown reports under `output/tables/diagnostics/equity_reconstruction/` |
| `.claude/` | 1 | `settings.local.json` — permissions only, no credential (checked) |

`NOT FOUND`: no `.docx`, no `.yaml`, no `.toml`, no `.sh`, no `.sbatch` anywhere in
`git ls-files`. There is therefore **no cluster or SLURM script in the repository**
(Block E.9).

### 0.6 Depth-1 listings `[main tree]`

`data/` (nothing under it is tracked except `data/README.md` and `data/reference/*.csv`):

| dir | files at depth 1 | files total |
|---|---|---|
| `data/raw` | 26 | 91 |
| `data/processed` | 86 | 172 |
| `data/reference` | 4 | 4 |
| `data/diagnostic` | 0 | 22 |
| `data/figures` | 0 | 0 |

`data/provenance.json` — **absent**. This is the file `core_io.PROVENANCE_FILE`
(`src/core_io.py:366`) points at; its absence is what makes every manifest print the
`unrecorded_acquisition_facts` block (§7.3).

`output/`:

| dir | files at depth 1 | files total |
|---|---|---|
| `output/tables` | 0 | 817 |
| `output/figures` | 0 | 183 |
| `output/logs` | 32 | 32 |
| `output/diagnostics` | 0 | 19 |
| `output/reports` | 1 | 1 |

`output/tables/` at depth 1: `casestudies` 18, `diagnostics` 391, `figures` 1,
`nfip_long_run` 10, `nri` 1, `provenance` 4, `sq1` 41, `sq1_B25119` 25, `sq2` 21,
`sq3` 107, `sq4` 196, `validation` 2.

`output/figures/` at depth 1: `appendix` 30, `diagnostics` 43, `methods_data` 2,
`sq1` 12, `sq2` 27, `sq3` 14, `sq3_equity` 9, `sq4` 46.

Parquet schemas are deliberately not dumped: `.gitignore` excludes `*.parquet` everywhere
except three force-added files, and the large NFIP parquet was never opened (brief §2.1).

### 0.7 Manifest system

The writer is in the shared I/O layer, as expected. Confirmed:

```
src/core_io.py:615-621 @ 95a3974
def stage_manifest(
    *,
    analysis: str,
    script: str,
    base_dir: str,
    input_paths: Sequence[str],
```

`src/core_io.py:682` `write_manifest(path, manifest, base_dir)` writes it as indented JSON
and stamps `manifest_path`.

**Schema of one entry, verbatim** (`src/core_io.py:640-648`):

```python
    manifest: dict[str, object] = {
        "analysis": analysis,
        "script": script,
        "executed_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "runtime_seconds": round(float(runtime_seconds), 3),
        "environment": environment_info(),
        "git": git,
```

plus `"inputs"` (path + sha256 per input), `"provenance"`, `"seed"`, `"warnings"`,
`"stale_inputs_overridden"`, `"outputs"`, and any stage-specific `extra` merged at top
level.

**Manifest paths declared in code** (`grep -n "OUT_MANIFEST" src/*.py`): 23 declarations.
Nine land in `output/tables/provenance/`:

| declared by | filename | present `[main tree]` |
|---|---|---|
| `src/00_nfip_data_load.py:52` | `nfip_data_load_manifest.json` | **absent** |
| `src/03_nfip_filters_applied.py:71` | `nfip_filters_applied_manifest.json` | **absent** |
| `src/03b_counting_unit_diagnostic.py:150` | `counting_unit_diagnostic_manifest.json` | **absent** |
| `src/03c_rate_generation_cohorts.py:98` | `rate_generation_cohorts_manifest.json` | **absent** |
| `src/04_acs_data_load.py:52` | `acs_data_load_manifest.json` | present, 2026-08-20 |
| `src/04b_acs_race_load.py:74` | `acs_race_load_manifest.json` | present, 2026-08-20 |
| `src/06_acs_filters_applied.py:93` | `acs_filters_applied_manifest.json` | present, 2026-08-20 |
| `src/07_acs_nfip_match.py:378` | `acs_nfip_match_manifest.json` | **absent** |
| `src/15_nfip_long_run_policy_count.py:151` | `nfip_long_run_policy_count_manifest.json` | present, 2026-08-20 |

**Five of the nine stage-provenance manifests do not exist**, including those of the two
stages that build the analysis sample (03 and 07). One manifest per stage per run,
overwritten in place.

**The staleness rule** is mtime-based and enforced before any work:

```
src/core_io.py:573-578 @ 95a3974
        own = os.path.getmtime(i.path)
        for dep in i.depends_on:
            if not os.path.exists(dep):
                continue
            dep_mtime = os.path.getmtime(dep)
            if dep_mtime > own:
```

An input is stale when something it declares itself derived from is newer than it is;
`assert_inputs_not_stale(..., force=False)` raises, `--force` records the override in
`stale_inputs_overridden`. `src/core_io.py:563-564` states why a digest cannot do this
job: "a digest proves two files differ, never which came first".

### 0.8 Test infrastructure and the freeze ledger

| item | where | measured |
|---|---|---|
| artefact-tree guard | `tests/conftest.py:31-33` (`pytest_sessionstart`), `:36-60` (`pytest_sessionfinish`) | fingerprints `data/` and `output/` at true session start, re-checks at the very end, fails the session if anything moved |
| pre-correction SQ1 baseline | `tests/baseline/BASELINE_MANIFEST.json` | **20** files with SHA-256; `frozen_utc` `2026-07-27T11:55:36+00:00`; `git_commit` `b3ebfb4…`; freeze-time in-force definition recorded as the **annual window** |
| current SQ1 baseline | `tests/baseline/sq1_current/MANIFEST.sha256` | **74** frozen artefacts, one SHA-256 line each |
| current SQ2 baseline | `tests/baseline/sq2_current/MANIFEST.json` | **15** artefacts |
| SQ1 change ledger | `tests/test_sq1_regression.py:961` | `LEDGER` = **0** entries, `RETIRED` = **97** |
| SQ2 change ledger | `tests/test_sq2_regression.py:1620` | `LEDGER` = **10** entries, `RETIRED` = **38** |

`LEDGER` empty (SQ1) means nothing is licensed to differ from the frozen baseline;
`docs/decisions_sq1.md:305-307` states this in words.
---

## 1. Data Sources (chapter §1)

Datasets were identified by reading the ingest stages (`00`, `04`, `04b`, `08`, `15`) and
the shared layers (`core_io`, `core_geo`), not from the brief's checklist. Sizes and
modification times are `[main tree]`.

### 1.1 Dataset entries

```
Dataset:        OpenFEMA NFIP Redacted Policies, v2
File(s):        data/raw/FimaNfipPoliciesV2.parquet | 4,730,960,782 bytes
                manifest sha256 7f7a1b27e722c8448a9628afea3f64297b64b95d4c38da82cf1ccd82c4b8857e
                (recorded in output/tables/diagnostics/equity_2022_extension_audit/
                 shadow_receipts/shadow_A__nfip_data_load_manifest.json)
Provider/URL:   "downloaded from OpenFEMA - FimaNfipPoliciesV2" (src/00_nfip_data_load.py:70);
                API base https://www.fema.gov/api/open/v2/FimaNfipPolicies
                (src/15_nfip_long_run_policy_count.py:230)
Vintage:        v2. Data as-of approx 2025-09 (src/15_nfip_long_run_policy_count.py:24)
Access date:    NOT FOUND. Recorded nowhere; core_io names the gap explicitly
                (src/core_io.py:446-447). File mtime 2026-05-19 08:31:27 is the only
                proxy and is not a download date.
First reader:   src/00_nfip_data_load.py:141 (FROM read_parquet('{nfip_path}'))
Fields read:    src/00_nfip_data_load.py:98-139, verbatim column list:
                occupancyType, policyEffectiveDate, policyTerminationDate, id,
                censusTract, countyCode, propertyState, reportedZipCode,
                nfipRatedCommunityNumber, policyCost,
                totalBuildingInsuranceCoverage, totalContentsInsuranceCoverage,
                buildingReplacementCost, buildingDeductibleCode,
                contentsDeductibleCode, cancellationDateOfFloodPolicy,
                ratedFloodZone, floodZoneCurrent, crsClassCode,
                postFIRMConstructionIndicator, elevatedBuildingIndicator,
                floodproofedIndicator, mandatoryPurchaseFlag,
                grandfatheringTypeCode, subsidizedRateType, rateMethod,
                rolloverTransferCode, disasterAssistanceCoverageRequiredCode,
                cancellationVoidanceReasonCode, communityProbationSurcharge
                (13 further columns are read straight off the raw file by the
                 join in src/03_nfip_filters_applied.py:319-339)
Ingest filters: src/00_nfip_data_load.py:146-162, verbatim — see §2.1 step 0
Used by SQ:     SQ1, SQ2, SQ3 (all)
Layer:          code + artefact
Status:         IMPLEMENTED + MATERIALISED
```

The raw record count is stated only in a docstring — `71,194,889 records`
(`src/00_nfip_data_load.py:4`) — and the log that would have measured it
(`output/logs/nfip_data_load.log`) does not exist. Treat that figure as `NOT VERIFIED
(no artefact)`.

```
Dataset:        OpenFEMA NFIP Redacted Claims
Status:         NOT FOUND.  grep -rni "claims|FimaNfipClaims" src/  returns only the
                English word "claims" in prose. No claims dataset is read anywhere.
```

```
Dataset:        ACS 5-year, Census Data API
File(s):        data/raw/acs_{TABLE}_{YEAR}.parquet, 8 tables x 2 years = 16 files
                (+ acs_B01001_*, acs_B03002_* for race, 4 more)
                sizes 1.58-3.83 MB each
                manifest sha256 example: acs_B19013_2023.parquet =
                de329df96d0eb6916a47bbf34e89137502d9af6b69d0d077132aaf608cc52b7b
Provider/URL:   api.census.gov (src/04_acs_data_load.py:4); client `census.Census`
                (src/04_acs_data_load.py:71, :659), dataset `c.acs5`
                (src/04_acs_data_load.py:611)
Vintage:        ACS_VINTAGE = {2023: 2023, 2024: 2024}  (src/04_acs_data_load.py:94-97),
                i.e. analysis year 2023 -> ACS 5-year 2019-2023;
                analysis year 2024 -> ACS 5-year 2020-2024 (src/04_acs_data_load.py:18-20)
Access date:    NOT FOUND in any manifest — core_io.provenance_block names
                "the ACS API call date (established by 04_acs_data_load.py, not written
                down)" (src/core_io.py:448-449). File mtimes: B17001/B19001/B19013/
                B25003/B25091/B25119 = 2026-07-27; B25032/B25118 = 2026-08-19;
                B01001/B03002 = 2026-08-18/19.
Tables + variables read (src/04_acs_data_load.py:102-262, verbatim ids):
                B19013  B19013_001E/M/EA/MA                      median HH income
                B19001  B19001_001E/M + _002E..._017E            16 income brackets
                B25003  B25003_001E, _002E, _003E                tenure
                B17001  B17001_001E, _002E                       poverty
                B25091  B25091_001E, _002E, _013E                mortgage status
                B25119  B25119_001/002/003 E,M,EA,MA             median HH income by tenure
                B25032  B25032_001E,_002E,_003E/M,_004E/M,_005E..._012E   units in structure
                B25118  (owner-occupied household-income brackets)
                B01001, B03002 via src/04b_acs_race_load.py                 race/ethnicity
Geography:      {"for": "tract:*", "in": "state:{fips}"} per state
                (src/04_acs_data_load.py:511); ALL_STATES = us.states.STATES + [DC]
                (src/04_acs_data_load.py:279)
Ingest filters: none at download. Sentinel replacement only:
                SENTINEL_MAP  (src/04_acs_data_load.py:83-90)
                {-666666666, -999999999, -888888888, -222222222, -333333333,
                 -555555555} -> NaN
Used by SQ:     SQ1, SQ2, SQ3
Layer:          code + artefact
Status:         IMPLEMENTED + MATERIALISED
```

```
Dataset:        Census API credential
Where read:     src/04_acs_data_load.py:36  `from config import CENSUS_API_KEY, ...`
                src/04b_acs_race_load.py:53; scripts/h7_audit_fetch_b25118.py:35;
                scripts/sfh_denominator_fetch_b25032.py:34;
                scripts/equity_2022_audit/a20_acs_metadata.py:36
Credential file: config.py, line 18:  `CENSUS_API_KEY = REDACTED`
                 `git ls-files config.py` returns nothing -> UNTRACKED, and .gitignore:2
                 excludes it by name. The value is not printed anywhere in this report.
Status:         IMPLEMENTED + MATERIALISED (and correctly untracked)
```

```
Dataset:        Census 2020<->2010 tract relationship file
File:           data/raw/tab20_tract20_tract10_natl.txt | 18,686,287 bytes
                manifest sha256 3c2ea8e13bf359349cc6ee042980e539d0a8032328ce8c5ae10679b9000e3d17
URL:            https://www2.census.gov/geo/docs/maps-data/data/rel2020/tract/
                tab20_tract20_tract10_natl.txt  (src/07_acs_nfip_match.py:353-355)
Vintage:        2020<->2010 relationship (rel2020)
Access date:    NOT FOUND ("a manual download", src/core_io.py:450-451).
                mtime 2026-06-19 13:31:32.
First reader:   src/core_geo.py:415 `_load_relationship`; declared as a required
                StageInput at src/07_acs_nfip_match.py:409-411
Fields read:    GEOID_TRACT_20, GEOID_TRACT_10, AREALAND_PART (see core_geo topology)
Used by SQ:     SQ1 (vintage rescue), SQ2, SQ3 (CT map)
Status:         IMPLEMENTED + MATERIALISED
```

```
Dataset:        Census 2022 Connecticut relationship file
File:           data/raw/acs22_cousub22_tract22_st09.txt | 136,368 bytes
                manifest sha256 e3ed94f81229c0dd6bf5afb75922d60cc76020dce8becd4830db43ae9ff52591
URL:            https://www2.census.gov/geo/docs/maps-data/data/rel2022/
                (src/07_acs_nfip_match.py:363-364)
Access date:    NOT FOUND. mtime 2026-08-08 18:45:10.
Canonical name: core_geo.CT_RELATIONSHIP_FILENAME (src/core_geo.py:142)
Used by SQ:     SQ1, SQ2, SQ3
Status:         IMPLEMENTED + MATERIALISED
```

```
Dataset:        TIGER / cartographic boundary shapefiles (figures only)
Files:          data/raw/geo/cb_2020_us_tract_500k.zip (62.3 MB),
                cb_2020_us_state_500k.zip, plus six state tract files
                (06 CA, 08 CO, 12 FL, 27 MN, 34 NJ, 47 TN) and their extracts;
                data/raw/geojson-counties-fips.json (3.2 MB), data/raw/us-states.geojson
Vintage:        cb_2020 (2020 cartographic boundary series), from the filenames
Access date:    NOT FOUND; mtimes 2026-07-07 / 2026-07-08
Consumed by:    src/13_figures.py (maps only). No analysis stage reads a polygon —
                this is why the spatial diagnostics use a county-BLOCK weight rather
                than geometry (src/core_stats.py:321-322).
Status:         IMPLEMENTED + MATERIALISED
```

```
Dataset:        FEMA National Risk Index, census tracts
File:           data/raw/NRI_Table_CensusTracts.csv | 634,219,534 bytes
                manifest sha256 b9ba20ec2aaa9586d1d214e202d276c4320d237feb8311c02fed26581111e65d
                (recorded in output/tables/figures/figures_manifest.json)
URL:            https://hazards.fema.gov/nri/Content/StaticDocuments/DataDownload//
                NRI_Table_CensusTracts/NRI_Table_CensusTracts.zip
                (src/08_NRI.py:126-129, constant NRI_SOURCE_URL)
Vintage/edition: "NRI v1.20.0" — declared in src/sq3_equity_core.py:133, NOT in 08.
                See inconsistency #7.
Access date:    NOT FOUND. mtime 2026-06-18 13:38:55.
First reader:   src/08_NRI.py:251 `FROM read_csv('{nri_path_sql}')`
Fields read:    src/08_NRI.py:242-250 — TRACTFIPS, STATEFIPS, STATEABBRV, STATE,
                CFLD_EALT, IFLD_EALT, TSUN_EALT, POPULATION
Ingest filter:  `WHERE CAST(STATEFIPS AS INTEGER) <= 56`  (src/08_NRI.py:252),
                i.e. 50 states + DC; territories 60/66/69/72/78 excluded
Used by SQ:     SQ3 (11, 11b, 11c), figures (13), case studies (14, 14b)
Status:         IMPLEMENTED + MATERIALISED (artefact stale, see §8)
```

```
Dataset:        CRS (Community Rating System)
External file:  NOT FOUND. grep -rn "crsClassCode|CRS_" src/ finds no external CRS file
                anywhere; src/11d_SQ3_crs_context.py:591 writes, verbatim:
                    summ["crs_source"] = "NFIP policy crsClassCode only — no external CRS data"
Actual source:  the NFIP policy field `crsClassCode`, loaded at
                src/00_nfip_data_load.py:126 and used at src/sq3_h9_core.py:92
                (H9_FIELD = "crsClassCode").
Field semantics: docs/decisions_sq4.md:24-30 (D-M1, author-ratified 2026-07-30) —
                NULL = community does not participate; class 10 = participating with no
                discount; both are the no-discount group; "share of discounted policies"
                = crsClassCode <= 9; depth measured among participants only.
Validity range: CRS_CLASS_MIN = 1, CRS_CLASS_MAX = 10 (src/02_nfip_quality_check.py:80-81)
Used by SQ:     SQ3 Part IV (supporting institutional context)
Status:         IMPLEMENTED + MATERIALISED
```

```
Dataset:        First Street Foundation
Status:         IMPLEMENTED, NOT CONSUMED.  The only trace is
                scripts/check_firststreet_bucket.py — 18 lines, no module docstring,
                which lists the objects of the public S3 bucket
                "first-street-climate-risk-statistics-for-noncommercial-use"
                (line 5) and prints the raw response. No file is downloaded, nothing
                imports it, no artefact exists. grep "First Street|first_street" over
                *.py and *.md returns nothing else.
                -> STATUS TO BE CLARIFIED WITH AUTHOR
```

```
Dataset:        SFHA / FIRM designations
External file:  NOT FOUND — no FIRM or flood-map product is downloaded.
Definition:     from the NFIP policy record.
                SFHA:     ratedFloodZone LIKE 'A%' OR ratedFloodZone LIKE 'V%'
                          (src/sq2_core.py:303-304, verbatim)
                pre-FIRM: postFIRMConstructionIndicator is False
                          (src/sq2_core.py:305, `AVG(CASE WHEN postFIRMConstructionIndicator
                           THEN 0.0 ELSE 1.0 END) AS prefirm_share`)
Ratified:       docs/decisions_sq4.md:140 (D-zone, 2026-07-30) — "SFHA is defined on
                ratedFloodZone LIKE 'A%' OR LIKE 'V%' — the SAME rule the ..."
Null rate:      measured 0 of 7,696,049 rows for both fields (src/sq2_core.py:232-236)
Used by SQ:     SQ2 (censoring / control shares), SQ3 (H8c appendix)
Status:         IMPLEMENTED + MATERIALISED
```

```
Dataset:        BLS CPI-U (the deflator)
File:           data/reference/cpi_u_reference.csv | 758 bytes | TRACKED
Series:         CUUR0000SA0 — All Urban Consumers, All Items, U.S. city average,
                not seasonally adjusted (src/core_io.py:713, asserted at :758)
Basis:          1982-84 = 100
Values (verbatim from the file):  1994 148.2 | 2016 240.007 | 2023 304.702 | 2024 313.689
Source/URL:     U.S. Bureau of Labor Statistics, https://data.bls.gov/timeseries/CUUR0000SA0
Retrieval date: 2026-07-28   (in the file, column `retrieval_date`)
Loader:         core_io.load_cpi_u (src/core_io.py:720), validates the series id, the
                required years, duplicates and positivity; "there is NO fallback"
                (src/core_io.py:726-728)
Arithmetic:     core_stats.deflate_to (src/core_stats.py:382), value * cpi[to]/cpi[from]
Applied in:     09 (CBO premium restated to analysis-year dollars, src/09_SQ1_national.py:745),
                09b (:2722), 03b (:723-724), 13_figures (:4004, :4161 — the
                premium_vs_income_growth annotation)
Status:         IMPLEMENTED + MATERIALISED
```

```
Dataset:        Published ACS national/state income reference values
File:           data/reference/acs_income_reference.csv | 34,475 bytes | 208 data rows | TRACKED
Content:        geography, geography_type, year, acs_product (ACS 1-year / 5-year),
                acs_dataset, variable, variable_label, value_usd, source, retrieval_date
Retrieval date: 2026-06-16 (in the file)
Source:         "U.S. Census Bureau, Census Data API (api.census.gov)"
Consumed by:    src/09b_SQ1_robustness.py — ROB1, the ACS 1-year income-vintage check
                (src/09b_SQ1_robustness.py:28-29)
Status:         IMPLEMENTED + MATERIALISED
```

```
Dataset:        Durlauf-Johnson growth data (external validation)
Raw file:       hansen/dur_john.dat | 22,867 bytes | TRACKED
                sha256 8f125c0d060ea140e5955c31b390b96832e6dab463e667f5c55ea63a1c24d87a
                (data/reference/dur_john_python.manifest.json, key source.sha256)
Provenance:     "the Durlauf-Johnson file distributed with Hansen's own replication code"
                (src/sq2_build_durlauf_johnson.py:4)
Processed file: data/reference/dur_john_python.csv | 15,391 bytes | TRACKED | 96 rows
Build script:   src/sq2_build_durlauf_johnson.py — transcribes hansen/growth.R L25-51
                (filters) and hansen/dj_readme.R (column meanings), both named per rule
                at src/sq2_build_durlauf_johnson.py:21-34
Recorded attrition (manifest audit.filter_steps, verbatim):
                raw 121 -> GDP60 != -999 (-5) 116 -> GDP85 != -999 (-11) 105
                -> SCHOOL != -999 (-1) 104 -> LIT60 != -999 (-4) 100
                -> NONOIL == 1 (-4) 96 ;  hansen_published_n 96, matches_published_n true
Run environment recorded: Python 3.12.13, numpy 2.5.0, pandas 3.0.3, duckdb 1.5.4,
                pyarrow 24.0.0, scipy 1.18.0, matplotlib 3.11.0; commit b69df63; clean tree
Manifest note:  "Agent-produced and provisional, like every artefact in this repository
                not produced by the author in her own environment."
Used by SQ:     SQ2 estimator validation only (src/sq2_validate_hansen.py)
Status:         IMPLEMENTED + MATERIALISED
```

```
Dataset:        OpenFEMA v2 API — long-run policy-count series (descriptive context)
Endpoint:       https://www.fema.gov/api/open/v2/FimaNfipPolicies
                (src/15_nfip_long_run_policy_count.py:230, API_BASE)
Local cache:    data/raw/openfema_v2_api/nfip_snapshot_partitions.json | 300,134 bytes |
                mtime 2026-08-19 09:56
Window:         2009-2025; "OpenFEMA's v2 policy dataset declares its temporal coverage as
                'Beginning January 1, 2009 (ongoing)'" (src/15_nfip_long_run_policy_count.py:53-54)
Deprecation:    v2 depDate 2026-10-15, recorded in docs/sq2_parked_items.md:28
Used by SQ:     none — descriptive context only (src/15_nfip_long_run_policy_count.py:5-7)
Status:         IMPLEMENTED + MATERIALISED
```

### 1.2 Published benchmark constants hard-coded in the tree

All live in `src/sq1_core.py` and are the only literature numbers in the code. Source
strings are per fact since `docs/decisions_sq1.md:109-118` (D5, superseded by the author's
page-by-page reading).

| constant | value | source recorded in code | consumed by |
|---|---|---|---|
| `CBO_BENCHMARK` (`:158`) | `0.008` | `CBO_SOURCE_MEDIAN` = "CBO (2017) …, p. 18 (median of the tract ratios)" | 09 (the only H1 input), 09d |
| `CHOI_BENCHMARK` (`:159`) | `0.010` | "appendix-only; only change with a new source" | 09d only |
| `CBO_BENCHMARK_BAND` (`:179`) | `(0.005, 0.015)` | p. 18 (`CBO_SOURCE_BAND`) | 09 table 07 |
| `CBO_BENCHMARK_BAND_SHARE` (`:183`) | `2.0/3.0`, unit `"tracts"` (`:184`) | p. 18 | 09 table 07 |
| `CBO_BENCHMARK_RANGE_FULL` (`:190`) | `(0.001, 0.084)` | p. 21 | 09 |
| `CBO_FLOOR_MIN_POLICIES` (`:240`) | `25` | Box 3, p. 20 | 09b ROB3, 03b part C |
| `CBO_N_TRACTS` (`:241`) | `13_800` | Box 3 | 03b |
| `CBO_N_TRACTS_ANY_POLICY` (`:242`) | `58_435` | Box 3 | 03b |
| `CBO_N_POLICIES` (`:243`) | `2_500_000` | Box 3 | 09 |
| `CBO_DATA_SNAPSHOT` / `CBO_BENCHMARK_DATA_DATE` (`:244`, `:424`) | `"2016-08-31"` | Table 4 note, Box 3 | 09 |
| `CBO_FLOOR_POLICY_LOSS_SHARE` (`:247`) | `0.10` | Box 3, p. 20 | 03b |
| `CBO_PREMIUM_PRIMARY_SF_NONCONDO` (`:219`) | `450.0` | p. 19 | 09 table 03 |
| `CBO_PREMIUM_SF_NONCONDO` (`:222`) | `520.0` | p. 19 | 09 |
| `CBO_COVERAGE_SF_NONCONDO_TOTAL` (`:236`) | `280_000.0` | p. 19 | 09 |
| `CBO_SURCHARGE_PRIMARY` / `_NONPRIMARY` (`:229-230`) | `25.0` / `250.0` | p. 2 / p. 19 | 09 |
| `CBO_INCOME_NFIP_WEIGHTED` (`:364`) | `77_300.0` | Table 5, p. 21 | 09 diagnostics |
| `CBO_INCOME_ALL_SF_WEIGHTED` (`:368`) | `69_800.0` | Table 5, p. 21 | 09 diagnostics |
| `CBO_INCOME_NFIP_TO_ALL_RATIO` (`:371`) | `1.11` | Table 5, p. 21 | 09 diagnostics |
| `CBO_BENCHMARK_YEAR` / `_PUBLICATION_YEAR` (`:423`, `:425`) | `2016` / `2017` | D6, `docs/decisions_sq1.md:134-138` | 09 |
| `CHOI_BENCHMARK_YEAR` (`:426`) | `2024` | — | 09d |

The CBO source PDF is not held in the repository. `docs/preregistration_sq1.md:397-400`
(A1) records that the author read publication 53028 page by page and recorded the printed
page per fact; the publication itself remains outside the tree. Comparability is fixed at
`"close analog"` (`COMPARABILITY_CLOSE`, `src/sq1_core.py:431`) and
`assert_benchmark_definition` (`:1078`) forbids comparing CBO against anything but
`FIAR_median` and Choi against anything but `FIAR_mean`.

For the Hansen (2000) targets there is one more class of constant, in
`output/tables/diagnostics/hansen_validation/hansen_validation.csv` and in
`src/sq2_validate_hansen.py`. Per-row provenance is recorded in the artefact itself:
exactly one target is verifiable inside the repository — `gamma_hat = 863`, which
`hansen/growth.R` prints in its own banner — and the other four are
"author-confirmed 2026-07-29, to be page-verified against Hansen (2000) Section 5 by the
author before thesis citation".

### 1.3 Every constant that fixes a year, window or snapshot date

**In `config.py` (UNTRACKED — the single most important gap in §9):**

| constant | value | line |
|---|---|---|
| `YEARS` | `[2023, 2024]` | `config.py:11` |
| `OCCUPANCY_TYPE` | `[1, 11]` | `config.py:40` |
| `IN_FORCE_MODE` | `"snapshot"` | `config.py:66` |
| `IN_FORCE_SNAPSHOT_MONTH_DAY` | `"12-31"` | `config.py:71` |
| `EXCLUDE_CANCELLED_AT_SNAPSHOT` | `True` | `config.py:80` |
| `MIN_POLICIES_PER_TRACT` | `10` | `config.py:106` |
| `FIAR_PERCENTILES` | `[50, 75, 90, 95]` | `config.py:107` |
| `FIAR_P50/P75/P90/P95` | `None` (never populated) | `config.py:112-115` |
| `STATE_CODE` / `STATE_FIPS` | `"FL"` / `"12"` | `config.py:7-8` |
| `TEST_MODE` | `False` | `config.py:14` |

**In tracked code:**

| constant | value | path:line |
|---|---|---|
| `ACS_VINTAGE` | `{2023: 2023, 2024: 2024}` | `src/04_acs_data_load.py:94-97` |
| `POLICY_EFFECTIVE_DATE_MIN_YEAR` | `min(YEARS) - 1` = 2022 | `src/03_nfip_filters_applied.py:96` |
| `MAX_POLICY_DURATION_DAYS` | `366` | `src/03_nfip_filters_applied.py:98` |
| `ANALYSIS_YEAR_MIN/MAX` | `min/max(YEARS)` | `src/00_nfip_data_load.py:39-40` |
| `BASELINE_YEAR` | `2023` | `src/10_SQ2_threshold.py:89` |
| `OUTCOME_YEARS` | `(2023, 2024)` | `src/10_SQ2_threshold.py:90` |
| `YEAR` / `YEAR_BASE` (SQ3) | `2024` / `2023` | `src/sq3_equity_core.py:120-121` |
| `CBO_BENCHMARK_YEAR` / `_DATA_DATE` | `2016` / `"2016-08-31"` | `src/sq1_core.py:423-424` |
| `CBO_ALIGNED_SNAPSHOT_MONTH_DAY` | 31 August, premium comparison only | `src/09_SQ1_national.py` (per `docs/preregistration_sq1.md:479`) |
| `CHOI_BENCHMARK_YEAR` | `2024` | `src/sq1_core.py:426` |
| `NFIP_BUILDING_LIMIT_SET_YEAR` | (deflator base for the $250k limit) | `src/03b_counting_unit_diagnostic.py:911` |
| long-run series window | 2009-2025 | `src/15_nfip_long_run_policy_count.py:2, :51-58` |
| `CHANGE_ANALYSIS_CONTROL_TIMING` | `"BASELINE_YEAR"` (2023 controls for the 2023→2024 change models) | `src/sq3_equity_core.py:274` |
| `BASELINE_SUFFIX` | `"_2023"` | `src/sq3_equity_core.py:282` |

**Resolved snapshot dates.** `in_force_snapshot_date(year)` returns
`f"{year}-{IN_FORCE_SNAPSHOT_MONTH_DAY}"` (`src/07_acs_nfip_match.py:605`), so the two
production snapshots are **2023-12-31** and **2024-12-31**. The choice is justified in
`docs/preregistration_sq1.md:89-106` (§2): year-end stock; closest calendar match to the
end of the ACS 5-year reference period; matching CBO's 31 August was "considered and
rejected", with one later exception for the premium comparison only (A8.4, `:676-693`).
---

## 2. Sample Construction (chapter §2)

### 2.1 The stage chain, in code order

**Stage 00 — structural pre-filter** (`src/00_nfip_data_load.py`).
Raw parquet -> `data/processed/nfip_sfh_primary.parquet` (329,524,050 bytes,
mtime 2026-06-29 11:36 `[main tree]`). Verbatim predicate:

```sql
-- src/00_nfip_data_load.py:146-162 @ 95a3974
    WHERE occupancyType IN ({OCCUPANCY_TYPE_SQL})
    AND NOT (occupancyType = 1 AND numberOfFloorsInInsuredBuilding = {MOBILE_HOME_FLOOR_CODE})
    AND (
        (policyEffectiveDate <= '{ANALYSIS_YEAR_MIN}-12-31'
            AND policyTerminationDate >= '{ANALYSIS_YEAR_MIN}-01-01')
        OR
        (policyEffectiveDate <= '{ANALYSIS_YEAR_MAX}-12-31'
            AND policyTerminationDate >= '{ANALYSIS_YEAR_MAX}-01-01')
    )
```

with `OCCUPANCY_TYPE_SQL` = `"1, 11"` (`config.py:40`, joined at `:42`),
`MOBILE_HOME_FLOOR_CODE = 5` (`:37`), `ANALYSIS_YEAR_MIN/MAX = 2023/2024` (`:39-40`).
`occupancyType = 1` is the pre-RR2.0 single-family code, `11` the post-RR2.0 explicit
one (`:144-145`); the mobile-home exclusion uses `numberOfFloorsInInsuredBuilding = 5`
as FEMA's legacy proxy (`:148-151`).

**Note on stage 00's second pre-filter.** It is the *annual window*, not the snapshot.
That is deliberate — it is a superset filter that only widens the pool the later
snapshot predicate cuts from — but it means the phrase "in force" carries two different
meanings at two stages of the chain, and only the later one is the analysis definition.

**Stage 03 — the 26 quality filters** (`src/03_nfip_filters_applied.py`).
`nfip_sfh_primary.parquet` -> `data/processed/nfip_sfh_analysis.parquet`
(271,787,062 bytes, mtime 2026-06-29 13:44 `[main tree]`,
sha256 `7b1a7e06737c8ce92793979ecdb3ca9f2529db08fb0f9e20d718f0c1d1b82550`).

Filters 1-12 are applied in pandas on loaded columns (`apply_quality_filters`,
`:152-284`); filters 13-26 are applied as ONE join against the raw parquet
(`apply_explore_filters`, `:319-352`) and then decomposed for reporting only
(`:356-402`, "reporting only; does not modify df").

| id | verbatim predicate (retain = True) | path:line |
|---|---|---|
| 1 | `df['policyEffectiveDate'].dt.year >= POLICY_EFFECTIVE_DATE_MIN_YEAR` (=2022) | `:175` |
| 2 | `~(valid_dates & (duration > MAX_POLICY_DURATION_DAYS))` (366 d) | `:187` |
| 3 | `df['censusTract'].notnull()` | `:196` |
| 4 | `df['nfipRatedCommunityNumber'].notnull()` | `:205` |
| 5 | `df['policyCost'] > 0` | `:214` |
| 6 | `df['totalBuildingInsuranceCoverage'] <= NFIP_MAX_BUILDING_COVERAGE` (250,000) | `:223` |
| 7 | `df['totalContentsInsuranceCoverage'] <= NFIP_MAX_CONTENTS_COVERAGE` (100,000) | `:232` |
| 8 | `(df['buildingDeductibleCode'] != 'H') \| df['buildingDeductibleCode'].isnull()` | `:242` |
| 9 | `~(df['ratedFloodZone'].isnull() & df['floodZoneCurrent'].isnull())` | `:251` |
| 10 | `(df['subsidizedRateType'] != 'E') \| …isnull()` | `:260` |
| 11 | `(df['rateMethod'] != 'I') \| …isnull()` | `:269` |
| 12 | `(df['disasterAssistanceCoverageRequiredCode'] != 3) \| …isnull()` | `:278-279` |
| 13-26 | one SQL `WHERE` block, verbatim below | `:323-338` |

```sql
-- src/03_nfip_filters_applied.py:323-338 @ 95a3974
        WHERE r.agricultureStructureIndicator = false
        AND r.condominiumCoverageTypeCode = 'N'
        AND r.construction = false
        AND r.houseOfWorshipIndicator = false
        AND r.nonProfitIndicator = false
        AND (r.numberOfFloorsInInsuredBuilding != 5 OR … IS NULL)
        AND r.policyTermIndicator = 1
        AND r.primaryResidenceIndicator = true
        AND r.regularEmergencyProgramIndicator = 'R'
        AND r.smallBusinessIndicatorBuilding = false
        AND (r.buildingDescriptionCode IN (1, 20, 0) OR … IS NULL)
        AND r.rentalPropertyIndicator = false
        AND r.tenantIndicator = false
        AND r.stateOwnedIndicator = false
```

**Occupancy / policy-type exclusions, gathered:** single-family only
(`occupancyType IN (1,11)`, stage 00); mobile homes out (stage 00 and Filter 18);
condominium out (`condominiumCoverageTypeCode = 'N'`, Filter 14); non-residential out
(agriculture 13, house of worship 16, non-profit 17, small business 22, state-owned 26);
**primary residence only** (`primaryResidenceIndicator = true`, Filter 20);
**owner-occupier only** (rental 24 and tenant 25 both false); under-construction out (15);
Group Flood Insurance Policies out (Filter 8, deductible code H); emergency-program
policies out (Filters 10 and 21); annual terms only (`policyTermIndicator = 1`, Filter 19).

**The in-force predicate.** Canonical definition, one function:

```
src/07_acs_nfip_match.py:641-653 @ 95a3974
    p = f"{alias}." if alias else ""
    if IN_FORCE_MODE == "window":
        return (f"{p}policyEffectiveDate  <= '{year}-12-31'\n"
                f"      AND {p}policyTerminationDate >= '{year}-01-01'")
    d = in_force_snapshot_date(year)
    predicate = (f"{p}policyEffectiveDate  <= DATE '{d}'\n"
                 f"      AND {p}policyTerminationDate  > DATE '{d}'")
```

followed by, when `EXCLUDE_CANCELLED_AT_SNAPSHOT` is True (`:650-652`):

```python
        predicate += (f"\n      AND ({p}cancellationDateOfFloodPolicy IS NULL\n"
                      f"           OR {p}cancellationDateOfFloodPolicy > DATE '{d}')")
```

* **Type:** a **point-in-time snapshot**, not an interval count. `config.IN_FORCE_MODE`
  = `"snapshot"`; the `"window"` branch exists solely to reproduce pre-correction
  results and is documented as counting policy *terms*
  (`src/07_acs_nfip_match.py:611-614`; `config.py:57-65`).
* **Snapshot dates:** 2023-12-31 and 2024-12-31.
* **Canonical location:** `src/07_acs_nfip_match.py:608` `in_force_predicate`.
  `src/07_acs_nfip_match.py:596-599` states the single-definition rule and names the test
  that keeps it.
* **Consumers.** `src/sq2_core.py:147` `in_force_sql(year, alias)` is a *checked wrapper*:
  it calls `_MATCH.in_force_predicate` (`:168`) and then asserts the returned string
  against `config.IN_FORCE_MODE` (`:170-180`), raising `RuntimeError` on divergence.
  Direct callers of the definition or its wrapper: `src/07_acs_nfip_match.py:740`
  (`aggregate_year`), `src/sq2_core.py:298` (`aggregate_outcome_year`),
  `src/09_SQ1_national.py`, `src/09c_FIAR_response_link.py`,
  `src/10_SQ2_indicators.py`, `src/10_SQ2_threshold.py`, `src/13_figures.py`,
  `src/15_nfip_long_run_policy_count.py`, `src/11_SQ3_equity.py` (via `sq2_core`).
* **Second definition anywhere?** None found. `tests/test_in_force_single_definition.py`
  exists precisely to count definitions and passed in this run
  (it is absent from the failure list, §0.3). The historical duplication and its repair
  are recorded in `docs/decisions_sq1.md:331-354` (Package A, six SQL sites).
  Register outcome: **single definition, consistent** (§9 check 6).
* **Counting-unit label** carried into every artefact:
  `src/07_acs_nfip_match.py:656` `counting_unit_label(year)` ->
  `"policies in force at 2024-12-31, excluding records cancelled on or before that date"`.

**Stage 07 — aggregation, floor, ACS join.**

Step A+B (`aggregate_year`, `src/07_acs_nfip_match.py:679`) aggregates the in-force
records to tract level:

```sql
-- src/07_acs_nfip_match.py:718-743 @ 95a3974
        censusTract                       AS fips11,
        LEFT(censusTract, 2)              AS state_fips,
        COUNT(*)                          AS n_policies,
        AVG(policyCost)                   AS mean_premium,
        MEDIAN(policyCost)                AS median_premium,
        SUM(CASE WHEN totalContentsInsuranceCoverage > 0 …)/COUNT(*)  AS share_with_contents,
        SUM(CASE WHEN rateMethod = 'RatingEngine' …)/COUNT(*)         AS share_RR2
    FROM read_parquet('{nfip_path}')  WHERE {in_force_predicate(year)}  GROUP BY censusTract
```

Step C (`compute_per_year_passing_tracts`, `:760`) plus the **cross-year retention** in
`main()`:

```
src/07_acs_nfip_match.py:1843-1851 @ 95a3974
        own_pass     = df_tract["fips11"].isin(passing_by_year[year])
        other_pass   = set().union(*(s for y, s in passing_by_year.items() if y != year))
        rescued_mask = (~own_pass) & df_tract["fips11"].isin(other_pass)
        df_tract = apply_filter(
            df_tract, own_pass | rescued_mask,
            "C", f"n_policies < {MIN_POLICIES_PER_TRACT} in {year} AND every other year",
```

i.e. a tract survives if it clears the floor in **any** analysis year — so a tract's
presence in year Y can depend on year Y+1's data (`:768-773` says so).

**Tract assignment and geography.**

* NFIP field that maps a policy to a tract: `censusTract`
  (`src/07_acs_nfip_match.py:719`), zero-padded to 11 characters downstream
  (`src/sq2_core.py:333`).
* Tract vintage: the RAW NFIP code — "2020-native codes PLUS the retired-2010 codes 07
  kept and income-rescued" (`src/10_SQ2_threshold.py:1875-1878`).
* Vintage handling: four causes are classified before anything is dropped
  (`diagnose_unmatched_tracts`, `src/07_acs_nfip_match.py:801`, categories at `:820-834`:
  `territory`, `ct_reorg`, `suppressed`, `vintage`). Retired 2010 codes are then
  **reconstructed** where the 2020↔2010 relationship file shows an exact partition:
  `[main tree] output/logs/acs_nfip_match.log:31-35` records for 2023
  "644 of 1,734 retired-2010 tracts reconstructed (31,505). 1,076 excluded as
  vintage_requires_allocation (63,416) … 14 vintage_unrescued". Method: "B19001
  successor brackets summed over the exact partition; median estimated from the summed
  grouped counts."
* Vintage topology vocabulary: `src/core_geo.py:389-403`
  (`one_to_one`, `pure_split`, `merge`, `many_to_many`, `unmapped`;
  `EXACT_PARTITION_TOPOLOGIES` the admissible subset), tolerances
  `EXHAUSTION_ABS_M2 = 1.0`, `EXHAUSTION_REL = 1e-9` (`:409-410`).
* **Connecticut harmonisation.** `src/core_geo.py:210` `build_ct_tract_map`, called
  through `harmonize_ct_tracts` (`:294`) and `sq2_core.aggregate_outcome_year_ct_harmonised`
  (`:339`). It is a **rename**, forced bijective over the two official Census universes,
  "no allocation, no weighting, no imputation" (`src/core_geo.py:152-157`).
  `CT_EXPECTED_TRACT_PAIRS = 879` is asserted, not assumed (`:148`);
  8 legacy counties `09001…09015` (`:128-130`) map to 9 planning regions
  `09110…09190` (`:133-136`); four legacy 99xx water tracts are excluded
  (`ct_water_tract_geoids`, `:164`).
  Realised counts `[main tree]`:
  `output/logs/acs_nfip_match.log:25` — "282 of 286 legacy CT tracts renamed …
  4 left unrenamed (water tract or 2010-vintage code)";
  `output/logs/sq2_threshold.log:28,30` — "701 of 727" (2023) and "705 of 720" (2024)
  on the raw NFIP side.
* **Re-geocoding flag.** `flag_regeocoding_risk` (`src/10_SQ2_threshold.py:1642`),
  thresholds `REGEOCODE_CER_THRESHOLD = 0.80` and `REGEOCODE_OFFSET_RATIO = 0.50`
  (`:218-219`). It **drops nothing**: `src/10_SQ2_threshold.py:1989` says
  "REPORTING ONLY. regeocode_flag is COMPUTED here and FILTERS NOTHING". Realised:
  `[main tree] output/logs/sq2_threshold.log:38` — "13 of 25,505 tracts FLAGGED …
  every flagged tract stays in the CER estimation sample."

**Minimum-policy floors, every constant:**

| constant | value | governs | path:line |
|---|---|---|---|
| `MIN_POLICIES_PER_TRACT` | 10 | SQ1 Filter C (07 Step C) — the analysis universe every SQ inherits | `config.py:106` |
| `MIN_POLICIES_BOTH_YEARS` (= the same 10) | 10 | SQ2 CDI/DII, applied to **both** 2023 and 2024 | `src/10_SQ2_threshold.py:227` |
| — (CER exempt) | none | SQ2 CER keeps every row incl. full-exit tracts | `src/10_SQ2_threshold.py:3126-3127` |
| `ROB3_MIN_POLICIES` | 25 | SQ1 robustness ROB3 only | `src/09b_SQ1_robustness.py:224` |
| `CBO_FLOOR_MIN_POLICIES` | 25 | published fact, not applied | `src/sq1_core.py:240` |
| SQ3 primary | `"none"` | written into every H6a row as `"min_policy_floor": "none"` | `src/sq3_levels_core.py:305` |
| SQ3 robustness R5 | ≥ 5 observed policies | contents-coverage-share sensitivity only | `src/11b_SQ3_robustness.py:31, :313` |
| 03b diagnostic grid | 10 / 25 / 50 | diagnostic only, NFIP-only counts | `docs/preregistration_sq1.md:189` |

**Documented but not applied:** a *penetration floor* ("policies 2023 / B25003 ≥ 10 %, 25 %")
is recorded as `DECIDED` in `src/10c_SQ2_status_report.py:500` while the same file at
`:396-397` states "variants discussed but NOT present (as of 2026-08-24): penetration
floor, CER leave-top-k with free τ̂, controlled estimand (open)".
Status: `PREREGISTERED, NOT IMPLEMENTED` (see §10, Q6).

**ACS eligibility.** One filter, in `src/06_acs_filters_applied.py:308-312`:
`df['median_hh_income'].notnull()`, id `"1"`, description
`"median_hh_income missing (suppressed)"`. Everything else joins INNER except B25119,
which joins LEFT precisely so a suppressed tenure median cannot silently drop a tract
(`:29-36`). `src/06_acs_filters_applied.py:41-45` records the check that makes the single
filter sufficient: the zero-universe tracts of B19001/B25003/B25091/B17001 are strict
subsets of B19013's suppressed set.

**Bracket-interpolation rescue.** Active for the default basis only:
`INCOME_DEFINITIONS["B19013"]["rescue_from_brackets"] = True`
(`src/07_acs_nfip_match.py:319`); `INCOME_DEFINITIONS["B25119_owner"]` has it `False`
(`:331`). The rescue estimates a median from summed B19001 successor brackets over an
exact partition. `docs/preregistration_sq1.md:512-515` (A5) states that this asymmetry is
why `09e` reports the cross-basis comparison twice — once on all common tracts and once
on the unrescued subset.

**Control-variable completeness drops.** `drop_incomplete`
(`src/10_SQ2_threshold.py:2089-2092`):

```python
    mask = df[cols].notna().all(axis=1) & np.isfinite(df[cols].to_numpy(dtype=float)).all(axis=1)
```

Since the model became bivariate (D2, `docs/decisions_sq2.md:281-283`) `cols` is only
`[outcome, q_col]` for the primary. The four `CONTROL_COLS`
(`homeownership_rate, poverty_rate, sfha_share, prefirm_share`,
`src/10_SQ2_threshold.py:235`) no longer filter the primary sample; the realised
completeness loss is reported instead —
`[main tree] output/logs/sq2_threshold.log:43`: "Control completeness: 644 of 25,505
tracts miss >=1 control (excluded by the per-outcome drop_incomplete, not here)."

### 2.2 Attrition tables

Counts are `[main tree]` from `output/logs/`. Statuses use the §5.7 rule; the "stale"
verdicts are almost all the run-then-commit pattern and are explained in §8.

**(a) Raw NFIP -> analysis file (stages 00 and 03)**

| Step | Script:line | Predicate (verbatim) | Rows in | Rows out | Source of count | Status |
|---|---|---|---|---|---|---|
| 0 | `src/00_nfip_data_load.py:146-162` | occupancyType IN (1,11); NOT mobile home; in force in 2023 and/or 2024 (window) | 71,194,889 (docstring) | ~9.3M (docstring) | **docstring only — `output/logs/nfip_data_load.log` does not exist** | `NOT VERIFIED (no artefact)` |
| 1-26 | `src/03_nfip_filters_applied.py:171-402` | the 26 predicates above | ~9.3M | 7,696,049 | the row count is stated as a measurement inside `src/sq2_core.py:234` ("0 of 7,696,049 rows in the file"); no attrition log exists | `NOT VERIFIED (stale/absent artefact)` |

The per-filter removed/remaining counts of stage 03 are printed by
`print_attrition_report` (`:407`) but only to stdout; **no `output/logs/nfip_*.log`
exists and no `nfip_filters_applied_manifest.json` exists**. This is the single largest
evidential gap for chapter §2 (§10, Q1).

**(b) In-force tract universe -> SQ1 estimation sample (stage 07)**
Source: `[main tree] output/logs/acs_nfip_match.log:40-50` (2023) and `:151-161` (2024),
basis B19013.

| Step | Script:line | Predicate (verbatim) | Tracts in | Tracts out | Source of count | Status |
|---|---|---|---|---|---|---|
| A+B 2023 | `src/07_acs_nfip_match.py:740` | `in_force_predicate(2023)` | — | **71,338** tracts / 2,497,756 policies | log:6 | `IMPLEMENTED + MATERIALISED` |
| A+B 2024 | same | `in_force_predicate(2024)` | — | **68,239** tracts / 2,463,139 policies | log:7 | same |
| C 2023 | `:1848-1851` | `n_policies < 10 in 2023 AND every other year` | 71,338 | 26,728 (−44,610) | log:16 | same |
| C rescue 2023 | `:1853-1857` | cross-year retention, reported separately | — | 802 tracts (6,630 policies) kept | log:17-19 | same |
| D 2023 | `:1801+` | `no ACS match (territory/CT/income/vintage)` | 26,728 | 24,861 (−1,867) | log:26 | same |
| D_rescue 2023 | `:1801+` | vintage rescue, exact-partition geography | 24,861 | **25,505** (+644) | log:48 | same |
| C 2024 | `:1848-1851` | `n_policies < 10 in 2024 AND every other year` | 68,239 | 26,705 (−41,534) | log:127 | same |
| D 2024 | | `no ACS match …` | 26,705 | 24,853 (−1,852) | log:137 | same |
| D_rescue 2024 | | vintage rescue | 24,853 | **25,486** (+633) | log:161 | same |

Unmatched decomposition, 2023 (`log:27-31`): territory 88 tracts / 1,520 policies;
CT county reorg 0 / 0; ACS income suppressed 45 / 3,305; tract-vintage mismatch 1,734 /
95,396. For basis `B25119_owner` the same log gives 24,646 (2023) and 24,621 (2024).

**(c) ACS side (stage 06)** — `[main tree] output/logs/acs_filters_applied.log`

| Step | Script:line | Predicate | Tracts in | Tracts out | Source | Status |
|---|---|---|---|---|---|---|
| merge 8 tables 2023 | `src/06_acs_filters_applied.py` | inner on all but B25119 (left) | — | 84,400 | log:8 | `IMPLEMENTED + MATERIALISED` |
| Filter 1, 2023 | `:308-312` | `median_hh_income missing (suppressed)` | 84,400 | **82,917** (−1,483, 1.7571 %) | log:9,19 | same |
| merge 2024 | | | — | 84,401 | log:29 | same |
| Filter 1, 2024 | `:308-312` | same | 84,401 | **82,913** (−1,488, 1.7630 %) | log:30,40 | same |

**(d) SQ2 estimation samples** — `[main tree] output/logs/sq2_threshold.log`.
Threshold variable **FIAR** (the preregistered one); the poverty candidate is shown after.

| Step | Script:line | Predicate (verbatim) | Rows in | Rows out | Source | Status |
|---|---|---|---|---|---|---|
| A | `src/10_SQ2_threshold.py:1593-1597` | `national coverage (ALL)` | 25,505 | 25,505 | log:6 | `IMPLEMENTED + MATERIALISED` |
| CER | `:3126-3127` | CER keeps every row (no floor) | 25,505 | 25,505 | log:60 | same |
| CER completeness | `:3193` | `missing/non-finite value in ['CER', 'FIAR_median']` | 25,505 | **25,505** | log:60 | same |
| CDI/DII S1 | `:3128-3131` | `no in-force policy in 2024 (intensive-margin selection)` | 25,505 | 25,494 (−11) | log:71 | same |
| CDI/DII S2 | `:3132-3135` | `fewer than 10 in-force policies in 2024` | 25,494 | 24,245 (−1,249) | log:72 | same |
| CDI/DII S3 | `:3136-3139` | `fewer than 10 in-force policies in 2023` | 24,245 | **23,462** (−783) | log:73 | same |
| weight cost | `:3160-3163` | S2 removed 16,926 of 2,280,176 (0.7423 %); S3 removed 6,493 (0.2848 %) | — | — | log:74-75 | same |
| CDI completeness | `:3193` | `missing/non-finite value in ['CDI', 'FIAR_median']` | 23,462 | **23,462** | log:76 | same |
| DII completeness | `:3193` | `… ['DII', 'FIAR_median']` | 23,462 | **23,462** | log:97 | same |
| censoring controls | `:3193` | `… ['share_at_building_cap_2023']` etc. | 23,462 | 23,462 (−0) | log:87,108 | same |

Poverty candidate, same file: CER `['CER','poverty_rate']` removes **644** -> 24,861
(log:117); CDI/DII `['CDI'/'DII','poverty_rate']` removes **303** -> 23,159
(log:133,154). `docs/decisions_sq2.md:1068-1072` (D-F) records the 644 as "all ACS join
misses, none suppressed", and that the candidate-comparison table uses the common sample
while the primary rows keep each candidate's own full sample.

Realised n in the summary artefact
(`[main tree] output/tables/sq2/threshold_h3_summary.csv`): CER/FIAR 25,505 tracts /
2,014 counties; CDI and DII/FIAR 23,462 / 1,924; CER/poverty 24,861 / 2,011;
CDI and DII/poverty 23,159.

**(e) SQ3 estimation samples** — `[main tree] output/logs/sq3_equity.log`

| Step | Predicate / population | n | Source | Status |
|---|---|---|---|---|
| eligible tracts | ACS-valid, 51 units, zero-policy tracts RETAINED | **82,386** (3,142 counties, 51 states) | log:8; `src/11_SQ3_equity.py:27` | `IMPLEMENTED + MATERIALISED` |
| NFIP-positive | any observed in-force 2024 policy | **64,015** (77.70 %) | log:21 | same |
| no observed policy | | 18,371 (22.30 %) | log:20 | same |
| building-deductible defined | valid building-deductible code | **63,956** | log:53; `src/11_SQ3_equity.py:29` | same |
| H6b CER panel | canonical SQ2 `in_cer_sample` | **24,432** (1,986 counties) | log:65 | same |
| H6b CDI/CTU/DII panel | canonical SQ2 `in_cdidii_sample` | **23,304** (1,928 counties) | log:67-73 | same |
| H7 cross-section | FIAR available | **25,486** | `src/11_SQ3_equity.py:32` | same |
| flood-EAL identity check | max abs diff 0.0 over 84,093 tracts | 84,093 | log:10 | same |

### 2.3 Unit of analysis and weighting

| analysis | unit | weight | where fixed |
|---|---|---|---|
| SQ1 distribution | census tract | **both** reported: `WEIGHT_EQUAL = "equal_tract"` and `WEIGHT_POLICY = "policy_count"` (`src/sq1_core.py:448-449`), interpretations at `:451-458` | `sq1_core` |
| SQ1 H1 verdict | census tract | **equal-tract** median of tract ratios (artefact column `project_aggregation` = "equally-weighted median across retained tracts") | `output/tables/sq1/primary/03_benchmark_comparison_2024.csv` |
| SQ1 percentiles (table 06) | census tract | **policy-weighted** (`weighting_percentiles` = `policy_count`), with the equal-weighted median alongside (`weighting_ew_medians` = `equal_tract`) | artefact columns |
| SQ2 H3 | census tract | **equal, w_i = 1**. `REGRESSION_WEIGHTING = "equal; one tract = one observation"` (`src/10_SQ2_threshold.py:147`); D4, `docs/decisions_sq2.md:424-428` removed the policy weight from the objective, grid, SSE, LR scaling, covariance and every test | `10_SQ2_threshold` |
| SQ2 H2 | census tract | **policy-weighted mean change** (`docs/preregistration_sq2.md:336`) | `10b` |
| SQ3 H6a/H6b | census tract | **equal-tract**, county-clustered SEs (`src/sq3_levels_core.py:24`, `src/sq3_changes_core.py:57-59`) | `sq3_*_core` |
| income terciles | census tract | **policy-weighted national terciles** of tract median income, weight = baseline `n_policies` | `src/core_stats.py:257-311` |

`n_policies` still *builds* CER, enforces the floors and serves descriptive reporting —
"What it no longer does is weight one tract against another"
(`docs/decisions_sq2.md:434-436`).

### 2.4 Geography of the universe

* **NFIP side:** whatever `censusTract` contains; the ACS join then removes territories.
* **Territory exclusion, explicit list:** `TERRITORY_STATE_FIPS = {"60","66","69","72","78"}`
  (`src/07_acs_nfip_match.py:428`, with the comment "ACS 5-year publishes no tract-level
  income estimates for these"), duplicated as `C.TERRITORY_FIPS` in
  `src/sq3_equity_core.py:124`. In stage 08 the same exclusion is done numerically:
  `STATEFIPS <= 56` (`src/08_NRI.py:177, :252`).
* **Retained universe:** 50 states + DC ("the 51 standard analysis states",
  `src/08_NRI.py:59`; "51 units" in the SQ3 log).
* **Where PR is filtered:** at the ACS match (Filter D, cause `territory`), not earlier —
  88 tracts / 1,520 policies in 2023 (`acs_nfip_match.log:28`).
* `ANALYSIS_STATES = "ALL"` (`src/10_SQ2_threshold.py:88`) — SQ2 is national;
  `config.STATE_CODE = "FL"` is read only by the case-study family (§8).
---

## 3. Analysis Metrics (chapter §3)

### 3.1 FIAR — every definition in the tree

`grep -rn "FIAR_median\"\]\s*=\|FIAR_mean\"\]\s*="` over `src/` returns **exactly two
assignment sites, both in one function**:

```
src/sq1_core.py:769-773 @ 95a3974
    df = df_matched.copy()
    df[FIAR_DEF_CBO]  = df["median_premium"] / df["median_hh_income"]
    df[FIAR_DEF_MEAN] = df["mean_premium"]   / df["median_hh_income"]
    for col, midpoint in (bracket_midpoints or {}).items():
        df[f"FIAR_{col}"] = df["mean_premium"] / midpoint
    return df
```

`compute_fiar_ratios` (`src/sq1_core.py:735`) is labelled "THE canonical FIAR
calculation" (`:740`). Its docstring states the three families verbatim (`:743-745`):

```
        FIAR_median = median_premium / median_hh_income      (CBO analog)
        FIAR_mean   = mean_premium   / median_hh_income      (Choi analog)
        FIAR_<k>    = mean_premium   / midpoint_k            (B19001 brackets)
```

**Numerator.** `median_premium` = `MEDIAN(policyCost)` and `mean_premium` =
`AVG(policyCost)` over the tract's in-force policies (`src/07_acs_nfip_match.py:728-729`).
`policyCost` is the *total* premium: `docs/preregistration_sq1.md:423` records that "This
project's `policyCost` includes all three" of the HFIAA surcharge, the federal policy fee
and the reserve fund assessment, and that whether CBO's measure includes the latter two
"is not documented anywhere in the report", so the alignment "may never be upgraded to
full". No building-only premium exists in the data —
`src/09b_SQ1_robustness.py:44-46`: "The observed premium is STILL total policyCost — the
data carry no separately identified building-premium component".

**Aggregation across policies:** median (CBO analog) or mean (Choi analog), per tract.
**Aggregation across tracts** for the H1 estimand: equally-weighted median of the tract
ratios (artefact column `project_aggregation`).

**Denominator.** ACS 5-year tract median household income, all households, `B19013_001E`,
column `median_hh_income` (`src/07_acs_nfip_match.py:310-320`), **nominal** and paired to
the analysis year through `ACS_VINTAGE` — 2023 ratios use the 2019-2023 vintage, 2024
ratios the 2020-2024 vintage. No deflation is applied inside the ratio; the deflator is
used only to restate CBO's 2016 dollars (§1.1, CPI-U entry) and
`src/core_stats.py:390-394` explains why: ACS 5-year estimates are published in the
dollars of their final survey year.

**The formula string the code emits** is built, not hardcoded, so it always names the
denominator actually used:

```
src/sq1_core.py:456-457 @ 95a3974
    return (f"{definition} = {FIAR_NUMERATOR_PHRASE[definition]} / "
            f"{spec.fiar_denominator_phrase}")
```

Realised, `[main tree] output/tables/sq1/primary/03_benchmark_comparison_2024.csv`,
column `project_fiar_formula`:
`FIAR_median = tract median premium / tract median household income`.

**Which definition each SQ consumes:**

| SQ | primary FIAR | column | evidence |
|---|---|---|---|
| SQ1 (H1 verdict) | CBO analog | `FIAR_median` | `BENCHMARK_DEFINITION = {"CBO": FIAR_DEF_CBO, "Choi": FIAR_DEF_MEAN}` (`src/sq1_core.py:508-511`), enforced by `assert_benchmark_definition` (`:1078`); artefact `project_fiar_definition` = `FIAR_median` |
| SQ1 appendix (09d) | Choi analog | `FIAR_mean` | `FIAR_DEF_CHOI = FIAR_DEF_MEAN` "(09d only)" (`src/sq1_core.py:466`) |
| SQ2 (threshold variable q) | CBO analog | `FIAR_median` | `THRESHOLD_CANDIDATES = {"FIAR": "FIAR_median", …}` (`src/10_SQ2_threshold.py:2460-2463`); `FIAR_DEFINITION_COLS["CBO"] = ("FIAR_median","median_premium")` (`:241-244`); artefact column `fiar_definition` = `CBO` for all 12 rows |
| SQ2 robustness | Choi analog | `FIAR_mean` | `choi_fiar` variant, `src/10b_SQ2_robustness.py:559-560` |
| SQ3 | `FIAR_median`, and only in H7 / the 11c appendix | `FIAR_median` | `src/11c_SQ3_appendix_fiar_decomposition.py:509`; `FIAR_median` is in `EXCLUDED_FROM_PRIMARY` for every SQ3 model (`src/sq3_equity_core.py:244`) |

**Verdict: NOT AMBIGUOUS.** One definition site, one primary column (`FIAR_median`)
across SQ1 and SQ2, an explicitly appendix-only alias for the mean, and SQ3 excludes FIAR
from its primary designs by decision. The docstrings, `docs/decisions_sq2.md` and the
artefact columns agree (§9 check 1).

There is one *reporting* nuance the chapter must state: SQ1's H1 estimand is the
**equal-tract median of the tract ratios**, while SQ1 table 06's percentiles are
**policy-weighted**. Both weightings are labelled in the artefact and the two
interpretations are written out at `src/sq1_core.py:451-458`.

### 3.2 Income basis

* **Default:** `INCOME_BASIS_DEFAULT = "B19013"` (`src/sq1_core.py:528`);
  `PRIMARY_INCOME_BASIS = "B19013"` (`src/07_acs_nfip_match.py:339`).
* **Alternative defined:** `B25119_owner` — `acs_variable "B25119_002E"`, universe
  "owner-occupied housing units", denominator phrase "tract median household income of
  owner-occupied units (B25119_002E)" (`src/07_acs_nfip_match.py:321-332`).
* **Single source of truth:** `INCOME_DEFINITIONS` (`src/07_acs_nfip_match.py:309`), read
  by `sq1_core.basis_spec()` (`:604`) — "This dict is the SINGLE SOURCE OF TRUTH for what
  an income basis is" (`:306`).
* **Output trees:** `_BASIS_TREE` (`src/sq1_core.py:539-551`) — `sq1/` and `sq1_B25119/`.
* **Materialised?** Yes, both. `[main tree] output/tables/sq1_B25119/` holds 25 files
  (mtimes 2026-07-28), and `output/tables/sq1/diagnostics/09e_income_basis_comparison.csv`
  exists (2026-07-28). Status of the B25119 tree: `IMPLEMENTED, NOT MATERIALISED`
  (2026-07-28 artefacts against a 2026-08-14 last change to `09b`).
* **Decision:** `docs/preregistration_sq1.md:576-631` (A8.1) fixes B19013 as primary and
  B25119_002 as a preregistered sensitivity, on three criteria (coherence with the
  bracketed B19001 universe; neither variable reproduces CBO's denominator; measured data
  quality), and states "This decision is not revisited in the light of 09e's output".
* **Bracket-based denominators.** `FIAR_<k> = mean_premium / midpoint_k` over
  `B19001_MIDPOINTS` (`src/core_stats.py:231-248`) — 16 brackets, top bracket midpoint
  `250_000.0`. Used by the household-burden-share block, not as a FIAR primary.

### 3.3 Benchmarks

See the constant table in §1.2. Comparability vocabulary
(`src/sq1_core.py:430-436`): `"exact analog"`, `"close analog"`, `"approximate analog"`,
`"approximate operational analog"`. The realised value for CBO in the 2024 artefact is
**`close analog`**. `h1_overall_verdict` (`src/sq1_core.py:1242`) refuses to issue a
formal conclusion when comparability is `COMPARABILITY_APPROX` (`:1251-1253`).

### 3.4 Empirical thresholds (percentiles of the FIAR distribution)

* **Reported percentiles:** `DISTRIBUTION_PERCENTILES = (10, 25, 50, 75, 90, 95, 99)`
  (`src/sq1_core.py:444`). Materialised in
  `[main tree] output/tables/sq1/primary/06_fiar_percentiles_by_year.csv` — two rows:

  | year | P10 | P25 | P50 | P75 | P90 | P95 | P99 | equal-weighted median | n_tracts | n_policies |
  |---|---|---|---|---|---|---|---|---|---|---|
  | 2023 | 0.004933 | 0.006538 | 0.008902 | 0.012506 | 0.017951 | 0.023361 | 0.035986 | 0.009584 | 25,505 | 2,280,321 |
  | 2024 | 0.005120 | 0.006915 | 0.009617 | 0.013628 | 0.019542 | 0.025078 | 0.039316 | 0.010219 | 25,486 | 2,304,728 |

  Distribution: the retained tract panel of the year; weighting `policy_count` for the
  percentiles and `equal_tract` for the medians (artefact columns
  `weighting_percentiles`, `weighting_ew_medians`); definition `FIAR_median`.
* **AMBIGUOUS — a second, dead percentile list.** `config.FIAR_PERCENTILES = [50, 75, 90, 95]`
  (`config.py:107`) and `FIAR_P50/P75/P90/P95 = None` (`:112-115`) with the comment
  "Populated by 07_fiar.py -> fiar_national_percentiles.csv". **`07_fiar.py` does not
  exist** (`git ls-files` has no such file) and `fiar_national_percentiles.csv` is
  explicitly a *retired* name — `tests/test_sq1_core.py:992` asserts its absence.
  `grep -rn "FIAR_PERCENTILES|FIAR_P50"` over `src/` returns **no consumer**.
  Status: `OBSOLETE`.
* **No FIAR percentile is used as a burden threshold anywhere.** The two burden
  thresholds in the code are the published benchmarks
  `BURDEN_THRESHOLDS = (0.008, 0.010)` (`src/sq1_core.py:441`); SQ2's threshold is
  *estimated*, not set at a percentile; SQ3's H7 uses a prespecified grid
  `BURDEN_GRID = (0.005, 0.01, 0.02, 0.03, 0.04, 0.05)` (`src/sq3_h7_core.py:180`).

### 3.5 SQ2 outcomes

Six indicators are defined once, in `sq2_core`. Names and one-line meanings, verbatim:

```
src/sq2_core.py:474-481 @ 95a3974
INDICATOR_META: dict[str, tuple[str, str]] = {
    "CER":          ("Coverage Erosion Rate",          "share of policies lost Y0->Y1"),
    "CDI":          ("Coverage Decline Index",         "drop in mean $ coverage per policy"),
    "DII_building": ("Deductible Increase (building)", "rise in mean building deductible"),
    "DII_contents": ("Deductible Increase (contents)", "rise in mean contents deductible"),
    "DII_combined": ("Deductible Increase (combined)", "rise in mean total deductible"),
    "CTU":          ("Contents Take-Up fall",          "drop in share buying contents cover"),
}
```

Sign convention, LOCKED: "for ALL six a POSITIVE value is adverse, i.e. coverage erosion"
(`src/sq2_core.py:472-473`); `DII_SIGN = +1` (`:462`), described as a constant and not a
stage knob (`:457-461`).

Formulas, single site (`src/sq2_core.py:559-566`):

```python
        "CER":          _signed_rel_change(cer_p0, cer_p1, sign=-1.0),
        "CDI":          _signed_rel_change(cov_mean0, cov_mean1, sign=-1.0),
        "DII_building": dii_sign * _signed_rel_change(ded_bldg0, ded_bldg1, sign=1.0),
        "DII_contents": dii_sign * _signed_rel_change(ded_cont0, ded_cont1, sign=1.0),
        "DII_combined": dii_sign * _signed_rel_change(ded_comb0, ded_comb1, sign=1.0),
        "CTU":          takeup0 - takeup1,
```

with `_signed_rel_change(base, later, sign) = sign * (later - base) / base`, NaN where
`base <= 0` (`:515-527`), and every division guarded by `safe_ratio` (`:500`).

The threshold stage re-derives the same three headline outcomes directly on its own panel
(`src/10_SQ2_threshold.py:1925-1945`), verbatim:

```python
    df["CER"] = (df["n_policies"] - df["n_policies_y1"]) / df["n_policies"]
    df["CDI"] = (df["mean_coverage"] - df["mean_coverage_y1"]) / df["mean_coverage"]
    df["DII"] = (df["mean_deductible_combined_y1"] - df["mean_deductible_combined"]) / df["mean_deductible_combined"]
    df["CTU"] = df["share_contents"] - df["share_contents_y1"]
```

All are **changes**, base year 2023 (`OUTCOME_YEARS[0]`), later year 2024
(`OUTCOME_YEARS[1]`). Numerators/denominators of the per-policy means
(`src/sq2_core.py:545-551`, verbatim): coverage = `cov_sum / n_policies`; building
deductible = `ded_b_sum / n_ded_b`; contents deductible = `ded_c_sum / n_ded_c`
(holders only); **combined deductible = `ded_k_sum / n_ded_b`** — "NOT / n_policies:
ded_k_sum is NULL exactly when the building code is (~0.14 % of policies), so n_ded_b is
the denominator-consistent count"; contents take-up = `n_contents / n_policies`.

Coverage is measured at *total* (building + contents, NULL contents -> 0) for the headline
CDI (`src/sq2_core.py:311-312`) with `mean_coverage_building` carried as the building-only
sensitivity (`:313`). Deductible dollars come from `DEDUCTIBLE_USD`
(`src/sq2_core.py:194-198`), a 15-code schedule transcribed from
`02_nfip_quality_check.deductible_map`; code `'H'` is in the dict for parity only and is
removed upstream by Filter 8 (`:188-193`).

**Full market exits.** CER retains them: the later-year aggregate is LEFT-joined, missing
becomes 0 policies and CER = 1.0, "not dropped (the rule is
docs/10_cer_exclusion_audit.md, 'The complete market-exit tracts')"
(`src/10_SQ2_threshold.py:1857-1860`; `df["n_policies_y1"].fillna(0.0)` at `:1920`).

**Auxiliary shares used as controls.** Two families:

| share | definition (verbatim SQL) | role |
|---|---|---|
| `sfha_share` | `AVG(CASE WHEN ratedFloodZone LIKE 'A%' OR ratedFloodZone LIKE 'V%' THEN 1.0 ELSE 0.0 END)` (`src/sq2_core.py:303-304`) | in `CONTROL_COLS`, **out of** the SQ2 primary since D2 |
| `prefirm_share` | `AVG(CASE WHEN postFIRMConstructionIndicator THEN 0.0 ELSE 1.0 END)` (`src/sq2_core.py:305`) | same |
| `share_at_building_cap_2023` | built by `censoring_shares_year` at `CENSORING_BUILDING_CAP_USD = 250_000` (`src/10_SQ2_threshold.py:1785`) | CDI's censoring control |
| `share_at_min_deductible_2023` | at `CENSORING_DED_FLOOR_USD = 1_250.0` — "empirical mode, NOT a statutory minimum" (`:1786`) | DII's censoring control |
| `share_at_max_deductible_2023` | at `CENSORING_DED_CEILING_USD = 10_000.0` — "highest observed, NOT a statutory maximum" (`:1787`) | DII's censoring control |
| `share_below_mode_2023` | carried "so the fact that policies sit below the mode stays visible" (`docs/decisions_sq2.md:1046-1048`) | reporting |

All censoring shares are measured in the **baseline year only** — "a control measured in
the outcome year would be measured after the change it is meant to condition on"
(`src/10_SQ2_threshold.py:1949-1950`) — and are built under the same in-force predicate
and the same Connecticut harmonisation as the outcomes (`docs/decisions_sq2.md:1041-1043`).

### 3.6 SQ2 threshold variables

```
src/10_SQ2_threshold.py:2460-2463 @ 95a3974
THRESHOLD_CANDIDATES: dict[str, str] = {
    "FIAR": "FIAR_median",
    "poverty": "poverty_rate",
}
```

| candidate | column | source table | transform |
|---|---|---|---|
| FIAR | `FIAR_median` | NFIP `policyCost` / ACS `B19013_001E` | ratio, no transform |
| poverty | `poverty_rate` | ACS `B17001_002E / B17001_001E` (built in `build_controls`, `src/10_SQ2_threshold.py:2010`, from `_ACS_RAW_COLS = ["tenure_total","owner_occupied","poverty_total","below_poverty"]`, `:2043`) | share, no transform |

FIAR remains the preregistered threshold variable; poverty is run beside it "so the
comparison is of the VARIABLE and of nothing else" and Hansen's smaller-p rule is
reported **descriptively only** (`HANSEN_CANDIDATE_RULE`, `src/10_SQ2_threshold.py:2464-2468`;
D-F, `docs/decisions_sq2.md:1058-1063`).

### 3.7 SQ2 controls

* `CONTROL_COLS = ["homeownership_rate", "poverty_rate", "sfha_share", "prefirm_share"]`
  (`src/10_SQ2_threshold.py:235`). **These do not enter any current estimation.**
  D-E (`docs/decisions_sq2.md:1038-1039`): "`CONTROL_COLS` (homeownership, poverty, SFHA,
  pre-FIRM) **stays out** of the estimation, unchanged by this decision."
* The two specifications actually run per cell:
  `SPEC_BIVARIATE = "bivariate"` and `SPEC_CENSORING = "censoring_controls"`
  (`src/10_SQ2_threshold.py:2421-2422`), with outcome-specific control lists:

```python
# src/10_SQ2_threshold.py:2433-2437 @ 95a3974
CENSORING_CONTROLS: dict[str, List[str]] = {
    "CER": [],
    "CDI": ["share_at_building_cap_2023"],
    "DII": ["share_at_min_deductible_2023", "share_at_max_deductible_2023"],
}
```

* Which cell the thesis reports as primary:
  `PRIMARY_SPECIFICATION = {"CER": SPEC_BIVARIATE, "CDI": SPEC_CENSORING, "DII": SPEC_CENSORING}`
  (`:2470-2474`), carried per row as `primary_specification` / `is_thesis_primary_cell`.
* **What switches across regimes:** everything. `MODEL_SPECIFICATION = "fully_switching"`
  (`:153`); under fully switching "the switching subset U is the whole null design"
  (`docs/decisions_sq2.md:265-266`), so intercept, the FIAR slope and every control
  coefficient switch. There is no partially-switching branch left —
  `_design_matrix`'s `switching_intercept` / `common_intercept` branches were deleted
  (`docs/decisions_sq2.md:261-267`).
* A comparison set exists but changes nothing:
  `COMPARISON_CONTROLS` (`src/10_SQ2_threshold.py:2443-2447`) gives CER and DII the cap
  share "when the question is 'does this control matter here?'".

### 3.8 SQ3 equity metrics

**Focal variable:** `FOCAL = "poverty_pct"` — the tract poverty rate in percentage points
(`src/sq3_equity_core.py:223, :249`).

**Primary conditioning set:** `PRIMARY_CONTROLS = ("log_owner_occ_sfh", "flood_eal")`,
`PRIMARY_DESIGN = (FOCAL,) + PRIMARY_CONTROLS` (`:230-231`), plus State fixed effects
(`"state_fe": True`, `src/sq3_levels_core.py:307`).

* `log_owner_occ_sfh` = `log1p(B25032_003E + B25032_004E)` — owner-occupied
  single-family detached + attached (`output/tables/diagnostics/equity_reconstruction/03_migration_plan.md:37`;
  the construct is built in `src/06_acs_filters_applied.py:21-24`).
* `flood_eal` = `log1p(FLOOD_EALT)` (`src/sq3_equity_core.py:251`), never re-vintaged
  (`FIXED_CONTEXT_COLUMNS = {"flood_eal", "flood_eal_raw"}`, `:307`).
* Legacy diagnostic design: `LEGACY_CONTROLS = ("log_owner_occ", "flood_eal")` with
  `log_owner_occ` = `log1p(B25003_002E)` (`:235`), refitted for every margin into
  `04_h6_control_migration.csv`.
* **Excluded from every primary by decision** (`:242-246`): `log_pop, population,
  owner_share, mortgage_share, sfha_share, prefirm_share, n_policies_y1, FIAR_median,
  median_hh_income, median_premium, BUILDVALUE, crs_discount_class_share`.

**The eight prespecified margins, two Holm families of four** (`:198-218`):

| family | id | outcome column | model | unit of the reported effect |
|---|---|---|---|---|
| `H6a_levels_2024` | H6a-1 | `any_nfip_2024` | binomial logit (GLM, canonical link), APE | pp of presence probability |
| | H6a-2 | `coverage_per_policy` | raw-dollar OLS, linear poverty term | dollars |
| | H6a-3 | `contents_coverage_share` | fractional logit (Papke-Wooldridge QMLE), APE | pp of the share |
| | H6a-4 | `building_deductible_per_policy` | raw-dollar OLS | dollars |
| `H6b_changes_2023_2024` | H6b-1 | `CER` | raw-outcome OLS | pp of the 2023 policy base |
| | H6b-2 | `CDI` | raw-outcome OLS | pp of 2023 mean coverage per policy |
| | H6b-3 | `CTU` | raw-outcome OLS | pp of the contents-coverage share |
| | H6b-4 | `DII_building` | raw-outcome OLS | pp of the 2023 mean building deductible |

`H6A_FAMILY_SIZE = H6B_FAMILY_SIZE = 4` (`:200-201`); they are Holm-corrected
**separately** and "never merged into one family of eight"
(`src/11_SQ3_equity.py:40-42`). Both use **two-sided** p-values; directional expectations
are interpretation, not one-sided tests (`src/11_SQ3_equity.py:41-43`).

**The descriptive presence ratio** (`src/sq3_equity_core.py:145-152`):
`relative_nfip_presence = n_policies_2024 / owner_occ_sfh_2024`, label
"observed NFIP policy-to-owner-occupied-SFH-stock ratio", short "relative observed NFIP
presence". `src/11_SQ3_equity.py:76-81` states in full why it is **not** a take-up,
penetration, insurance, coverage or insured-share rate, and that it exceeds 1 in 74 tracts
and is never clipped. `[main tree] output/logs/sq3_equity.log:23-29` gives the realised
cut (median of the positive ratio 0.00666 over 63,930 tracts) and the national aggregate
(0.0330).

**Tercile / quantile cuts.** One function for the whole project:

```
src/core_stats.py:305-311 @ 95a3974
    nat = pd.read_parquet(fiar_tract_path, columns=["median_hh_income", "n_policies"])
    lo_cut, hi_cut = weighted_quantiles(
        nat["median_hh_income"].to_numpy(dtype=float),
        nat["n_policies"].to_numpy(dtype=float),
        [100.0 / 3.0, 200.0 / 3.0],
    )
```

Policy-weighted national terciles of `B19013` tract median income over the FULL baseline
`fiar_tract` panel, so the cut is scope-independent (`:262-269`). Membership rule fixed at
`:276-277`: `inc <= lo_cut` low, `lo_cut < inc <= hi_cut` medium, `inc > hi_cut` high,
missing income in no group. **Values, recorded in the docstring and in
`docs/decisions_sq2.md:44-45`: low `$75,326.36`, high `$106,288.30`** (the low cut moved
from `$75,326.00` when the unstable sort was replaced; no tract changed tercile).
Materialised in `data/processed/dyn_income_group_national.csv`
(`src/10_SQ2_indicators.py:2251`), which carries the two figures onward to SQ3.
Consumers named at `src/core_stats.py:271-273`: `10_SQ2_threshold`, `10_SQ2_indicators`,
`14_casestudies`.

**CRS variables** (`src/sq3_h9_core.py`, `src/11d_SQ3_crs_context.py`): two tract measures,
reported separately (`docs/preregistration_sq4.md` item 22) — the **share of discounted
policies** (`crsClassCode <= 9`) and the **mean discount depth among participants**
(policy-weighted mean `crsClassCode` among class ≤ 9, lower = deeper; A2, item 23).
Aggregation is policy-weighted within tract. Source is the policy field only
(`src/11d_SQ3_crs_context.py:591`).

**Decomposition components.** SQ3 Part VII writes `synthesis/` (9 files `[main tree]`)
pairing each margin's level effect with its change effect and a race-extension flag
(`output/logs/sq3_equity.log:120-124`). H7's decomposition components are U / O / MR / D
over the burden grid (§4.6).

### 3.9 NRI — definitions and readers

**One definition, in one place.**

```
src/08_NRI.py:14-18 @ 95a3974
    NRI Flood Risk Indicator  (column FLOOD_EALT)
        = CFLD_EALT + IFLD_EALT
        CFLD = "NRI Coastal Flood Risk" — ocean / storm surge
        IFLD = "NRI Inland Flood Risk"  — rivers, streams, heavy rain
               (older NRI releases called this RFLD "Riverine Flooding")
```

Prefix lists at `src/08_NRI.py:133-137`: components `["CFLD","IFLD","TSUN"]`, the
canonical indicator `["CFLD","IFLD"]`, the robustness variant `["CFLD","IFLD","TSUN"]`.
The code says it is canonical: "The ONE place the flood index is built … every other
script that needs a tract's flood risk reads that artifact instead of re-deriving it"
(`:4-10`). Hurricane excluded because NRI models it as a wind hazard (`:25-28`); tsunami
excluded from the primary because of a coverage gap (`:30-37`) and retained only as
`FLOOD_EALT_tsun_robust`.

**Downstream readers of the artefact** (`grep -rn "nri_flood_index" src/ tests/`):
`src/11_SQ3_equity.py:166`, `src/11b_SQ3_robustness.py:103`,
`src/11c_SQ3_appendix_fiar_decomposition.py:130`, `src/13_figures.py:858, 2324, 8548,
9431, 9622, 10404`, `src/14_casestudies.py:90`, `src/14b_casestudies_robustness.py:39,42`.
So: **consumed**, by SQ3, the figures and the case studies. Nothing in SQ1 or SQ2 reads it.

**The two labels that differ.** `src/sq3_equity_core.py:133-136` adds
`NRI_VERSION = "NRI v1.20.0"`, `NRI_LABEL = "modelled expected annual flood loss"` and a
building-share note; `src/08_NRI.py` — the module that owns the definition — carries **no
version constant** (grep `NRI_VERSION` in `src/08_NRI.py` returns nothing). See §9 check 7.

### 3.10 Penetration rate

`NOT FOUND as an implemented metric.` `grep -rni "penetration"` returns 21 hits and every
one in `src/` is a **prohibition**, not a computation:

```
src/11_SQ3_equity.py:76 @ 95a3974
It is NOT a take-up, penetration, insurance, coverage or insured-share rate. The
```

`scripts/nfip_sfh_denominator_audit.py:927-929` runs check 9, "no variable is named
takeup / penetration / insurance rate", against the token list
`("takeup","take_up","penetration","insurance_rate", …)`.

The quantity that plays that structural role is `relative_nfip_presence` (§3.8), whose
denominator is the ACS owner-occupied single-family stock, not the insurable universe.
The single place where a *floor* on such a ratio is contemplated is
`src/10c_SQ2_status_report.py:500` ("10b penetration-floor variant"), which the same file
records as not present in the code. Status: `PREREGISTERED, NOT IMPLEMENTED`.
---

## 4. Empirical Strategy (chapter §4)

### 4.0 A note on hypothesis numbering, before the map

The hypothesis numbers in this repository were assigned under an older four-SQ structure
and are **not** renumbered. The mapping is documented, not inferred:

* `docs/decisions_sq3.md:3-10` — banner: "**RETIRED — 2026-08-14.** This document records
  the **former coastal/inland SQ3 analysis** … The thesis's SQ3 is now the **EQUITY**
  analysis (`src/11_SQ3_equity.py`), whose decision record is `docs/decisions_sq4.md` —
  kept under its original name because the decisions in it were taken while Equity was
  numbered SQ4."
* `docs/decisions_sq4.md:2122-2140` — "Migration note — Equity renumbered SQ4 → SQ3
  (2026-08-14)", with the file-by-file rename table and "**No statistical change.** …
  95 files, 1,906 columns, **zero mismatches**".
* `docs/decisions_sq3.md:163-174` — the historical numbering table, which assigns H4 and
  H5 to `11_SQ3_statecomparison.py` and `11_SQ3_coastal_inland.py`. **Neither file exists
  at the anchor** (`git ls-files | grep -i "statecomparison\|coastal"` returns nothing).

**Mapping note for the chapter.** Under the current three-SQ structure: H1 -> SQ1;
H2 and H3 -> SQ2; H6a, H6b, H7, H8, H9 -> SQ3. H4 and H5 belong to the retired
coastal/inland analysis and have no implementation. Numbers beyond 1-3 that appear in
file names (`output/tables/sq4/`, `docs/decisions_sq4.md`, `docs/preregistration_sq4.md`,
`scripts/sq4_*.py`, the `"sq4"` figure group) are **historical labels**, reported here as
found and not presented as thesis structure.

### 4.1 Hypothesis map

| H | SQ (current) | Text (doc, date) | Test / statistic | Script:function | Result artefact | Decision date | Status |
|---|---|---|---|---|---|---|---|
| **H1** | SQ1 | "fully implemented risk-based pricing is associated with a FIAR **above** the pre-reform literature benchmark (CBO 2017)" — `src/09_SQ1_national.py:13-14`, directional, approved 2026-07-27 | interval-based, no p-value: 95 % percentile CI from a county-block bootstrap vs a fixed benchmark | `src/sq1_core.py:1208 benchmark_verdict_directional` -> `:1242 h1_overall_verdict`, called by `09_SQ1_national` | `output/tables/sq1/primary/03_benchmark_comparison_2024.csv`, `04_h1_summary_2024.csv` | rule affirmed 2026-07-28, `docs/preregistration_sq1.md:633-653` (A8.2) | `IMPLEMENTED, NOT MATERIALISED` (artefact 2026-08-09 09:18 vs producer commit 2026-08-09 09:52) |
| **H2** | SQ2 | policy-weighted 2023→2024 mean change per margin; H0 mean change = 0 — `docs/preregistration_sq2.md:334-346` (Entry 5) | county-block bootstrap of the weighted mean; **two-sided p is the headline**, one-sided (adverse) reported but never decisive | `src/10b_SQ2_robustness.py:799 assign_h2_verdict` | `output/tables/sq2/threshold_h2_year_change.csv` | 2026-07-29 (Entry 5); Holm dropped 2026-08-20 (D-A) | `IMPLEMENTED + MATERIALISED` (2026-08-23 13:41 vs producer 2026-08-23 13:31) |
| **H3** | SQ2 | "Above some level of insurance burden, does the FIAR-to-erosion relationship get STEEPER?" — `src/10_SQ2_threshold.py:4-5` | 5 stages; two inferential inputs only: Hansen heteroskedastic sup-LM existence, and a one-sided **intersection-union** slope test | `src/10_SQ2_threshold.py:2844 assign_h3_verdict`, driven by `:3703 run_h3_analysis` | `output/tables/sq2/threshold_h3_summary.csv` (12 rows) | D-A/D-B/D-C/D-D/D-E/D-F, all 2026-08-20 | `IMPLEMENTED, NOT MATERIALISED` (2026-08-23 12:06 vs producer 2026-08-24 15:52; the two later commits are comment-only, see §8) |
| **H4** | — | "do state FIAR ranks differ, and do they track flood risk?" — `docs/decisions_sq3.md:169` | — | `11_SQ3_statecomparison.py` — **NOT FOUND** | — | retired 2026-08-14 | `OBSOLETE` |
| **H5** | — | "does the burden differ coastal vs inland? (descriptive — D-E2)" — `docs/decisions_sq3.md:170` | — | `11_SQ3_coastal_inland.py` — **NOT FOUND** | — | retired 2026-08-11 (D-E9) / 2026-08-14 | `OBSOLETE` |
| **H6a** | SQ3 | four prespecified 2024 **level** margins (`docs/…/03_migration_plan.md:29`) | per margin: county-clustered z on the APE or the dollar coefficient; Holm across the family of 4, two-sided | `src/sq3_levels_core.py:318 fit_logit_margin`, `:401` OLS, `:478 fit_frac_logit_margin` | `output/tables/sq3/h6a_levels/` | 2026-08-19 reconstruction brief | `IMPLEMENTED, NOT MATERIALISED` (2026-08-20 09:10 vs producer 2026-08-20 11:40) |
| **H6b** | SQ3 | four prespecified 2023→2024 **change** margins | raw-outcome OLS, State FE, county-clustered, Holm across the family of 4, two-sided | `src/sq3_changes_core.py:403` | `output/tables/sq3/h6b_changes/` | **frozen 2026-08-19** (`src/11_SQ3_equity.py:46`; freeze report §1) | `IMPLEMENTED, NOT MATERIALISED` |
| **H7** | SQ3 | preregistered as **confirmatory, one-sided** (`docs/preregistration_sq4.md:203-221`); now a "STRUCTURED DESCRIPTIVE MEASUREMENT ANALYSIS, frozen 2026-08-19. Inference NONE, multiplicity family NONE, verdict NOT ISSUED — by decision, not by omission" (`src/11_SQ3_equity.py:85-86`) | none. U / O / MR / D over a 0.5-5 % grid with assumption-free interpolation bounds | `src/sq3_h7_core.py` (`STATUS = STRUCTURED_MEASUREMENT`, `MEASUREMENT_STATUS = FROZEN`, `FREEZE_DATE = "2026-08-19"`, `:130-132`) | `output/tables/sq3/h7_measurement/` (7 files) | 2026-08-19 | **`DEVIATION (decision dated 2026-08-19)`** — see §4.7 |
| **H8** | SQ3 | H8a/H8b/H8c texts at `docs/decisions_sq4.md:80-99` | descriptive; no verdict | `src/11e_SQ3_appendix_mandatory_purchase.py` | `output/tables/sq3/appendix/` | moved appendix-only, `03_migration_plan.md:34` | `IMPLEMENTED, NOT MATERIALISED` |
| **H9** | SQ3 | "Tracts with greater economic disadvantage are located in communities with weaker CRS classifications …" — `docs/decisions_sq4.md:101-104` | descriptive gradient + tercile descriptives, Holm within the CRS block only | `src/sq3_h9_core.py`, `src/11d_SQ3_crs_context.py` | `output/tables/sq3/crs/` (23 files) | labels retired: "the H9a/H9b labels and their verdicts are retired" (`src/11_SQ3_equity.py:823`) | `IMPLEMENTED, NOT MATERIALISED` |

### 4.2 SQ1 — what is compared with what

* **Estimand for the verdict:** the equally-weighted median of the tract `FIAR_median`
  values in the retained 2024 sample (`project_aggregation` in the artefact).
  Realised: `estimate = 0.010219397978430423`, `ci_low = 0.009884761187865302`,
  `ci_high = 0.010584569789442699`, `n_tracts = 25,486`, `n_policies = 2,304,728`
  `[main tree]`.
* **Uncertainty:** `bootstrap_unit = "county (complete 5-digit FIPS blocks)"`,
  `bootstrap_draws = 2000`, `seed = 42`; implemented at
  `src/sq1_core.py:956 county_block_bootstrap`, county key from `:942 county_codes`
  (first five digits of `fips11`), interval from `:1063 percentile_ci` at level 95.
* **Both weightings reported:** `weighted_quantiles` (`src/core_stats.py:141`) is used with
  `equal_weights(n)` (`src/sq1_core.py:788`) for the equal-tract estimand and with the
  policy counts for the policy-weighted one. `WEIGHTING_INTERPRETATION`
  (`src/sq1_core.py:451-458`) writes out what each one describes.
* **Band rules.** `CBO_BENCHMARK_BAND = (0.005, 0.015)` with
  `CBO_BENCHMARK_BAND_SHARE = 2/3` and `CBO_BENCHMARK_BAND_SHARE_UNIT = "tracts"`
  (`src/sq1_core.py:179-185`). `weighted_share_within` (`:812`) computes this project's
  share inside the band; `central_mass_percentiles(share)` (`:840`) turns the 2/3 into the
  percentile pair for the project's own central interval; `band_comparison_metrics`
  (`:1120`) assembles table 07. The **unit rule** is a preregistered specification:
  `docs/preregistration_sq1.md:437-443` (A2) — a share of tracts may be differenced only
  against the equal-weighted share; the policy-weighted row keeps its share and interval
  but its **difference against the reference is withheld**.
* **Verdict vocabulary**, verbatim (`src/sq1_core.py:1233-1239`):

```python
    if not np.isfinite(ci_lo) or not np.isfinite(ci_hi):
        return "inconclusive (no valid interval)"
    if benchmark < ci_lo:
        return "supported"
    if benchmark > ci_hi:
        return "contradicted"
    return "not supported"
```

  and the overall verdict (`:1251-1258`): `"formal conclusion unavailable: benchmark
  comparability insufficient for the primary benchmark"` when comparability is
  approximate, else `"H1 supported"` / `"H1 not supported: the estimate is significantly
  BELOW the primary benchmark"` / `"H1 not supported"`.
* **No p-value.** `04_h1_summary_2024.csv`, column `inference`, verbatim:
  "95% percentile CI, county (complete 5-digit FIPS blocks) bootstrap, 2,000 draws,
  seed 42; no p-value reported".
* **Realised verdict** `[main tree]`: `direction = above`,
  `inferential_status = "estimate above benchmark; benchmark outside 95% CI"`,
  `h1_verdict_this_benchmark = supported`, `overall_h1_verdict = "H1 supported"`,
  `causal_claim_permitted = False`.
* **Multiple testing:** none in SQ1's primary. `grep -n "holm"` over `src/sq1_core.py`
  and `src/09_SQ1_national.py` returns nothing. The only Holm in the SQ1 family is
  `src/09b_SQ1_robustness.py:609 holm_adjust`, invoked once at `:2001`, inside ROB5's
  upper-tail-concentration change test.

### 4.3 SQ2 — H2, the change in coverage outcomes

* **Where tested:** `src/10b_SQ2_robustness.py`, constants at `:774-792`, verdict at `:799`.
* **Family:** `H2_FAMILY = ["CER", "CDI", "DII"]` confirmatory,
  `H2_DESCRIPTIVE = ["CTU"]` (`:779-780`) — CTU carries
  `"descriptive -- no verdict"` (`:785`).
* **Estimand:** the policy-weighted mean 2023→2024 change per margin, on the same
  estimation sample as that margin's H3 analysis (`docs/preregistration_sq2.md:336-339`).
  The artefact records `weighting` = "policy (w = baseline in-force policies) -- H2's own,
  unchanged by D4".
* **Test:** county-block bootstrap of the weighted mean; two-sided p is the headline.
  Verdict rule, verbatim (`src/10b_SQ2_robustness.py:809-811`):
  `supported` iff `p_two_raw < alpha` and the estimate is adverse (> 0);
  `contradicted` iff `p_two_raw < alpha` and favourable (< 0); else `not supported`.
* **Clustering level:** county blocks (the resample unit).
* **Bootstrap details** `[main tree]`, from `threshold_h2_year_change.csv`:
  `bootstrap_draws = 500`, `seed = 42`, `run_mode = final`,
  `multiplicity_correction` recorded per row.
* **Realised**: CER −1.0689 pp [−3.7368, 0.4909] p 0.363 `not supported`;
  CDI −0.5013 pp [−0.6197, −0.3859] p 0.003992 `contradicted`;
  DII +0.9362 pp [0.7875, 1.0895] p 0.003992 `supported`;
  CTU +0.8432 pp, descriptive.
* **Resolution floor:** D-A changed it to `2/(1+B)` with no `len(family)` multiplier —
  "three times smaller, so a draw count that used to be uninformative may no longer be"
  (`docs/decisions_sq2.md:842-844`).

**Every multiple-testing correction function in the tree, and every live invocation:**

| definition | `path:line` | live invocations |
|---|---|---|
| `holm_adjust` | `src/09b_SQ1_robustness.py:609` | `src/09b_SQ1_robustness.py:2001` (ROB5) |
| `holm_correction` | `src/10_SQ2_threshold.py:321` | **no live invocation.** `:3808` comments "holm_correction() is retained above, unit-tested and unused"; `docs/decisions_sq2.md:845-847` (D-A) and `:1124` (reconfirmed 2026-08-24) record the deliberate retention |
| `holm_pvalues` | `src/sq2_core.py:773` | `src/10_SQ2_indicators.py:2367` (Mann-Whitney across the six indicators) |
| `holm` (SQ3) | `src/sq3_equity_core.py:643` | `src/sq3_equity_core.py:707` inside `MultiplicityRegistry.finalise`, applied to the two declared families only; `src/sq3_changes_core.py:549` for the sensitivity block, which is stamped `enters_holm_family = False` (`:552`) |
| `holm` (H9) | `src/sq3_h9_core.py:588` | `src/11d_SQ3_crs_context.py:479` and `:542`, CRS block only |

**Register outcome (§9 check 3):** five definitions, four with live invocations, one
deliberately uncalled with a dated decision behind it. Nothing is applied to the SQ2
confirmatory tests, and `MULTIPLICITY_CORRECTION` says so in every artefact row
(`src/10_SQ2_threshold.py:2476-2478`).

### 4.4 SQ2 — H3, the threshold hypothesis

**The five stages**, verbatim from the module banner (`src/10_SQ2_threshold.py:10-24`):

```
  1   EXISTENCE   heteroskedasticity-robust sup-LM of the joint no-threshold
                  null; wild bootstrap, FULL admissible grid, no cap (D-B).
  2a  LOCATION    tau_hat = argmin SSE(gamma) over admissible OBSERVED values.
  2b  UNCERTAINTY Hansen heteroskedastic LR set, quadratic nuisance scale
                  (nonpar=1 primary, D8.1), kept as a SET, never a hull (D8.3).
```

**The verdict logic in full** (`src/10_SQ2_threshold.py:2869-2880`):

```python
    if not estimation_ok or not identification_ok:
        return H3_VERDICT_INSUFFICIENT
    if not existence_supported:
        return H3_VERDICT_NO_THRESHOLD
    if slope_increase_supported and not beta_above_supported:
        return H3_VERDICT_SLOPE_UP_BUT_NOT_ADVERSE
    if not slope_increase_supported:
        return H3_VERDICT_NO_SLOPE_INCREASE
    return H3_VERDICT_SUPPORTED
```

* **Which coefficients are tested:** two, jointly, as an intersection-union test.
  `SLOPE_HYPOTHESIS` (`:2395-2398`), verbatim:
  `"H0: beta_above <= 0 OR delta_beta <= 0 vs H1: beta_above > 0 AND delta_beta > 0
  (intersection-union test; two one-sided HC0 tests, each at alpha, no adjustment)"`
  with `delta_beta = beta_above − beta_below`.
* **One- or two-sided:** **one-sided**, both components. `:2391-2394` — "There is no
  downward mirror and no third family — failing to reject yields
  `H3_VERDICT_NO_SLOPE_INCREASE`, never a 'contradicted' verdict, because this test is not
  powered to establish the opposite sign."
* **Variance estimator:** White **HC0** at `tau_hat` (`hc0_vcov`,
  `src/10_SQ2_threshold.py:839`; `HETEROSKEDASTICITY = "allowed"`, `:149`).
  `cluster_robust_vcov` exists at `:880` but does not reach Stage 3 or 4 —
  `docs/decisions_sq2.md:625` "no county-clustered SE reaches Stage 3 or Stage 4".
* **Significance level:** `H3_ALPHA = 0.05` (`:2386`).
* **Adjustment:** **none**. `MULTIPLICITY_CORRECTION` (`:2476-2478`):
  `"none - CER/CDI/DII are reported as three independent tests, each at alpha; no union
  claim across outcomes is made (author decision 2026-08-20)"`. Why an IUT needs none is
  argued at `:2400-2407`.
* **Verdict categories and their exact conditions** (`:2772-2784`), five strings:

| verdict | condition |
|---|---|
| `Threshold estimate not interpretable / estimation failed` | `not estimation_ok or not identification_ok` |
| `H3 not supported - no threshold evidence` | existence test does not reject at `H3_ALPHA` |
| `H3 not supported - slope increases above tau but deterioration does not rise with FIAR (beta_above <= 0)` | `slope_increase_supported and not beta_above_supported` |
| `H3 not supported - no evidence of slope steepening` | `not slope_increase_supported` |
| `H3 supported` | both components reject |

* **Additional test: the level jump (Stage 4B).** `J(tau) = f_above(tau) − f_below(tau)`,
  one-sided delta-method test on the HC0 covariance with
  `g = (−1, +1, −tau, +tau)` (D-D, `docs/decisions_sq2.md:1002-1004`). Columns carry a
  `_jumpspec` suffix and the constant note (`src/10_SQ2_threshold.py:2762`,
  `docs/decisions_sq2.md:1007-1010`): "delta-method test conditional on the jump
  specification (Hansen 2000, Lemma A.12; tau treated as known); **not a test for the
  presence of a discontinuity**; under a kink the estimate is uninformative (Hidalgo, Lee
  & Seo 2019, Prop. 1, Remark 1)."
  **It enters no verdict:** `assign_h3_verdict` does not take it, and
  `tests/test_sq2_iut.py` "drives the jump p across [0, 1] on every real row and asserts
  every verdict is unchanged" (`docs/decisions_sq2.md:1012-1014`).
  It is computed on **bivariate rows only**; controlled rows carry NaN with a stated reason.
  `LEVEL_SHIFT_INFERENTIAL_STATUS` (`:2754`) and the `H3_PATTERN_PREFIX`
  `"DESCRIPTIVE (not an H3 verdict): "` (`:2628`) travel with every row.
* **Second threshold (Stage 6, labelled extension).** Production Stage-1 test on
  `q > tau_hat` for the three thesis primaries, `output/tables/sq2/threshold_h3_second_threshold.csv`
  (3 rows) `[main tree]`: `extension_status = "labelled extension; conditional on
  estimated tau_hat; post-selection; enters no verdict"`; testable gate
  `min_n_upper_required = 2000`, `min_per_subregime_required = 300`;
  supF 8.500/8.289/10.394 with `p_boot` 0.182/0.545/0.520 at B = 2,000, seed 42.
  None rejects at 5 % (`src/10c_SQ2_status_report.py:482-484`).
* **Realised H3 verdicts** `[main tree]`, all twelve cells:

| threshold var | outcome | spec | n | tau_hat | existence p_raw | slope p (1-sided) | beta_above p | verdict |
|---|---|---|---|---|---|---|---|---|
| FIAR | CER | bivariate* | 25,505 | 0.010030 | 0.016992 | 0.298892 | 0.958005 | no evidence of slope steepening |
| FIAR | CER | censoring | 25,505 | 0.010030 | 0.001999 | 0.318138 | 0.991091 | no evidence of slope steepening |
| FIAR | CDI | bivariate | 23,462 | 0.018955 | 0.000500 | 4.019e-10 | 0.199094 | slope up but not adverse |
| FIAR | CDI | censoring* | 23,462 | 0.012859 | 0.000500 | 1.000000 | 0.593619 | no evidence of slope steepening |
| FIAR | DII | bivariate | 23,462 | 0.018654 | 0.115942 | 0.863694 | 0.289306 | **no threshold evidence** |
| FIAR | DII | censoring* | 23,462 | 0.008397 | 0.000500 | 0.982944 | 0.068507 | no evidence of slope steepening |
| poverty | CER | bivariate | 24,861 | 0.158954 | 0.006497 | 1.683e-03 | 0.315025 | slope up but not adverse |
| poverty | CER | censoring | 24,861 | 0.135018 | 0.001000 | 1.764e-04 | 0.200464 | slope up but not adverse |
| poverty | CDI | bivariate | 23,159 | 0.248535 | 0.000500 | 1.980e-04 | 0.769698 | slope up but not adverse |
| poverty | CDI | censoring | 23,159 | 0.276287 | 0.382809 | 0.162849 | 0.025997 | no threshold evidence |
| poverty | DII | bivariate | 23,159 | 0.027397 | 0.982509 | 0.963286 | 0.567834 | no threshold evidence |
| poverty | DII | censoring | 23,159 | 0.045427 | 0.006497 | 0.835281 | 0.980138 | no evidence of slope steepening |

`*` = `is_thesis_primary_cell = True`. **No cell reaches `H3 supported`**, which
`docs/decisions_sq2.md:995` also states ("No cell of the twelve reaches verdict A").
`existence_bootstrap_draws = 2000`, `seed = 42`, `run_mode = final`,
`valid_for_inference = True` for all twelve.

### 4.5 The two candidate threshold variables

* Both run through the identical pipeline — "same model, same grid rule, same alpha, same
  five stages — so the comparison is of the **variable** and of nothing else"
  (`docs/decisions_sq2.md:1058-1060`).
* **No selection rule is coded.** Hansen's own Section-5 rule (smaller existence p is the
  better-supported split) is stored as a *string* and reported descriptively:
  `HANSEN_CANDIDATE_RULE` (`src/10_SQ2_threshold.py:2464-2468`) ends "DESCRIPTIVE here --
  FIAR is the preregistered threshold variable and no result downstream reads this
  comparison."
* **Labelling:** every row carries `threshold_variable` and
  `threshold_variable_column`; the comparison table
  `output/tables/sq2/threshold_h3_candidate_comparison.csv` uses the **common sample**
  while the primary rows keep each candidate's own full sample, "and neither corrects the
  other" (`docs/decisions_sq2.md:1070-1072`). The summary therefore carries
  **12 rows = 2 candidates × 3 outcomes × 2 specifications** (`:1065-1066`), confirmed.
* The robustness battery runs the **FIAR candidate only**
  (`src/10b_SQ2_robustness.py:39-43`); whether to extend it is parked
  (`docs/sq2_parked_items.md:35`).

### 4.6 SQ3 — model form per hypothesis

| block | estimator | weights | standard errors | fixed effects | interactions |
|---|---|---|---|---|---|
| H6a-1 `any_nfip_2024` | binomial logit (GLM, canonical logit link), reported as APE in pp | equal-tract | county-clustered (`cov_type="cluster"`, `src/sq3_levels_core.py:337`) | State | none |
| H6a-2 `coverage_per_policy` | raw-dollar OLS, **linear** poverty term | equal-tract | county-clustered (`C.ols(y, X, names, cluster=county)`, `:415`) | State | none |
| H6a-3 `contents_coverage_share` | fractional logit, Papke-Wooldridge Bernoulli QMLE, logit mean; APE in pp | equal-tract | county-clustered (`C.frac_logit(y, X, county)`, `:493`) | State | none |
| H6a-4 `building_deductible_per_policy` | raw-dollar OLS | equal-tract | county-clustered | State | none |
| H6b-1..4 | raw-outcome OLS, linear poverty term (`"model_family": "raw-outcome OLS, linear poverty term"`, `src/sq3_changes_core.py:451`) | equal-tract | county-clustered (`:457`) | State (`"state_fe": True`, `:455`) | none |
| Race (Part V) | joint Wald over the four composition shares | equal-tract | county-clustered | State | `R1_distributional` and `R2_conditional_on_poverty` |
| H7 | **no estimator** — deterministic measurement | household weights (B25118 primary, B19001 sensitivity) | none | — | — |
| H9 / CRS | gradient regression + tercile descriptives | policy-weighted within tract | per `sq3_h9_core` | — | interaction terms Holm-adjusted within the block (`src/11d_SQ3_crs_context.py:542`) |

Statsmodels' finite-cluster factor is used, and the code says so:
`src/sq3_levels_core.py:324-326` — "statsmodels applies the same finite-cluster factor
G/(G-1)*(n-1)/(n-k) that `sq3_equity_core.ols` uses, so every margin shares one
clustering". Design width is asserted before any fit
(`src/sq3_equity_core.py:633-637`: "the design must be exactly …").

**The CRS endogeneity caveat.** The nearest thing in the tree is
`src/11d_SQ3_crs_context.py:30` — "`crsClassCode` is a field on an NFIP POLICY, so a
tract's CRS classification is …" — plus the hypothesis-neutrality note at
`src/11_SQ3_equity.py:823` ("hypothesis-neutral; the H9a/H9b labels and their verdicts are
retired"), the design audits `docs/11_h9_crs_research_design_audit.md` and
`docs/11_h9_final_measurement_audit.md`, and the measurement note that CRS is read from
the tract's *observed* policies (`src/11_SQ3_equity.py:456, :506`). A caveat phrased as
**endogeneity** — CRS class being a choice correlated with the outcome — is
**NOT FOUND** (grep `endogen` over `src/` returns only `src/10c_SQ2_status_report.py:503`,
which is about SQ2's `q`). See §10, Q7.

### 4.7 Preregistration vs implementation

**`docs/preregistration_sq1.md`** — 15 indexed items plus A1-A8.

| item | preregistered | implementation | status |
|---|---|---|---|
| 1 counting unit | point-in-time snapshot | `config.IN_FORCE_MODE = "snapshot"` | implemented |
| 2 snapshot date | 31 December | `IN_FORCE_SNAPSHOT_MONTH_DAY = "12-31"` | implemented |
| 3 CBO premium date | additionally 31 August, that comparison only (A8.4) | `CBO_ALIGNED_SNAPSHOT_MONTH_DAY`; artefact columns `project_median_premium_cbo_aligned_*` present | implemented |
| 4 cancellation | exclude if cancelled on or before the snapshot | `EXCLUDE_CANCELLED_AT_SNAPSHOT = True`; predicate at `src/07_acs_nfip_match.py:650-652` | implemented |
| 5 primary denominator | `B19013` (A8.1) | `INCOME_BASIS_DEFAULT = "B19013"` | implemented |
| 6 alternative denominator | `B25119_002`, computed by 09e | `INCOME_DEFINITIONS["B25119_owner"]`, `09e` exists, tree materialised | implemented |
| 7 floor | 10 primary, 25 sensitivity | `MIN_POLICIES_PER_TRACT = 10`, `ROB3_MIN_POLICIES = 25` | implemented |
| 8 H1 decision rule | four branches, two-sided 95 % interval | `benchmark_verdict_directional`, four returns incl. `"inconclusive (no valid interval)"` | implemented |
| 9 reporting rule | §7's four items plus equal prominence (A8.3) | reporting rule, not code | `NOT VERIFIED` (a property of the written chapter, not of the tree) |
| 10 ROB7 | grid, no threshold is the result | `ROB7_CV_GRID = (0.15, 0.20, 0.25, 0.30, 0.40, 0.50)` (`src/09b_SQ1_robustness.py:237`); ROB7 carries no verdict and is absent from `r06` — verified: `r06_robustness_summary.csv` has no ROB7 row | implemented |
| 11 reference share unit | tracts; policy-weighted difference withheld | `CBO_BENCHMARK_BAND_SHARE_UNIT = "tracts"` | implemented |
| 12-14 CBO source status | per-fact pages | `CBO_SOURCE_*` constants | implemented |
| 15 `03b` -> `sq1_core` import | named exception stands | named at `src/core_io.py:46-59` | implemented |

`docs/preregistration_sq1.md:35` — "**Nothing in A7 is still open.** All five items are
resolved in A8." One purely nominal drift is flagged by the document itself at `:37-41`:
§5 and §9 name `09_SQ1_B19013.py` and `09b_SQ1_robustness_B19013.py`, renamed on
2026-07-28; the referents are unchanged.

**`docs/preregistration_sq2.md`** — six entries, all with an explicit status column
(`:20-25`):

| entry | preregistered | implementation at the anchor | status |
|---|---|---|---|
| 1 `no_controls` reading rule | a location comparison, never a correctness check | the variant was **deleted**; its specification became the primary | `DEVIATION (Entry 6, 2026-08-07)` — superseded, and the document says so |
| 2 CDI/DII floor in BOTH years | `MIN_POLICIES_PER_TRACT` in both years | `MIN_POLICIES_BOTH_YEARS` applied as S2 and S3 in `apply_outcome_base_filters` (`src/10_SQ2_threshold.py:3132-3139`) | implemented (the index still reads "preregistered, NOT yet implemented" — a stale index row, §9 #10) |
| 3 stable quantile grid | `core_stats.weighted_quantiles` | `policy_weighted_quantiles` is gone; `build_threshold_grid` takes observed values only | implemented, then superseded by D-B (grid rule replaced entirely) |
| 4 `imposed_cer_tau` never gated | premise inherited, never gated | `src/10b_SQ2_robustness.py:578`, row always emitted | implemented |
| 5 H2 decision rule | per-outcome verdicts on CER/CDI/DII, CTU descriptive, effect size co-reported, **Holm across the three two-sided p-values** | Holm **removed** by D-A (2026-08-20) | `DEVIATION (decision dated 2026-08-20, docs/decisions_sq2.md:819-856)` |
| 6 primary model bivariate | bivariate, fully switching | `MODEL_SPECIFICATION = "fully_switching"`, zero-column X on the primary path | implemented |

`docs/preregistration_sq2.md:283-287` puts out of scope: the trim fraction (0.15), the
grid cap (300), the minimum regime fraction (0.10) and the specification
`switching_intercept`. **All four of those have since changed** — the trim was deleted,
the cap retired, the floor moved 0.10 -> 0.05, and `switching_intercept` no longer exists.
Each change is carried by a dated decision (D-B and D2), so each is a
`DEVIATION (decision dated 2026-08-20 / 2026-08-07)` from a §5 "not covered" statement
rather than from a preregistered choice.

**`docs/preregistration_sq4.md`** (= SQ3 Equity) — 25 indexed items.

| item | preregistered | implementation | status |
|---|---|---|---|
| 3, 9, 10, 11 | **H7a confirmatory**, one-sided, alpha 0.05, Holm family of size 1, county-cluster bootstrap | H7 is `STRUCTURED_MEASUREMENT` / `FROZEN`, `INFERENCE = "NONE"`, `MULTIPLICITY_FAMILY = "NONE"`, `VERDICT = "NOT ISSUED"` (`src/sq3_h7_core.py:130-137`) | **`DEVIATION (decision dated 2026-08-19)`** — the override is recorded at `output/tables/diagnostics/equity_reconstruction/03_migration_plan.md:88-96` and the freeze at `.../equity_result_freeze_report.md:21` |
| 12 | H7a household weights from B19001 | primary universe is now **B25118**, B19001 the named sensitivity (`src/11_SQ3_equity.py:90-91`; settled by brief §12.3, `03_migration_plan.md:115`) | `DEVIATION (decision dated 2026-08-19)` |
| 13 | `median_premium` on both sides | `PREMIUM_ASSUMPTION` (`src/sq3_h7_core.py:189`) | implemented |
| 14 | tau* sensitivity rows at 0.62 % and 1.48 % | replaced by `BURDEN_GRID = (0.005, 0.01, 0.02, 0.03, 0.04, 0.05)` (`src/sq3_h7_core.py:180`) | `DEVIATION (decision dated 2026-08-19)` |
| 15, 16 | H7b bin edges 0-10/10-25/25-50/>50; reference quantity fixed in A1 | **no H7b distance-bin table exists** in `output/tables/sq3/h7_measurement/` | `PREREGISTERED, NOT IMPLEMENTED` |
| 17, 18 | H8a protocol | H8 is appendix-only, no verdict (`03_migration_plan.md:34`) | `DEVIATION (decision dated 2026-08-19)` |
| 20 | H6 `median_premium` primary / `mean_premium` sensitivity | the H6 label was reassigned to two families of four margins; the premium gradient moved to the 11c appendix | `DEVIATION (decision dated 2026-08-19)` |
| 22, 23 | H9 two tract measures; depth = policy-weighted mean class among participants | implemented in `sq3_h9_core` | implemented |
| others (1, 2, 4-8, 19, 21, 24, 25) | hypothesis texts, inferential characters, reading rules | carried | implemented |

`docs/preregistration_sq4.md:48-51` asserts "**Nothing is open.**" That statement is true
of items 16 and 23 as of 2026-07-31 and is **not** a statement about the 2026-08-19
reconstruction, which supersedes items 3, 9-14, 17, 18 and 20. The overrides are recorded
— `03_migration_plan.md:42-46` is explicit that each "is a reversal of an author decision
that is still on file, and the record must not read as if the earlier decision never
happened" — but they are recorded in an **artefact directory**
(`output/tables/diagnostics/equity_reconstruction/`), not in `docs/`. See §10, Q3.

**Sign-off fields that are empty or undated** (register check 13):

| document | field | state |
|---|---|---|
| `docs/preregistration_sq1.md` | A7.1-A7.5 "`TODO(author decision)`" | **resolved** — A8.1-A8.5, all dated 2026-07-28, and `:35` says so |
| `docs/preregistration_sq2.md` | index rows 2 and 3, "Status" column | reads "**preregistered, NOT yet implemented**" while the code implements both — an **undated, stale status field** |
| `docs/preregistration_sq4.md` | §5 item 16 | marked OPEN in §5, resolved in A1 (2026-07-31); the index row 16 carries the resolution |
| `docs/preregistration_sq4.md` | A5, A6, A7 headers | each carries `Written`, a commit and a `Status`; **none carries a signature line** — the documents have no explicit sign-off field at all |
| `docs/decisions_sq4.md` header | "Outstanding" row | discharged by D-SPEC (`:38-42`) |
| `output/…/03_migration_plan.md:121-132` | six `REQUIRES_AUTHOR_DECISION` items | three resolved by the freeze report (`H6B_MODEL_FAMILY`, `H6B_CONTROL_VINTAGE`, `H7_INFERENCE`); **`H6A_HOUSING_CONTROL`, `RACE_PROMOTION` and `DED_CONVENTION_GAP` carry no dated resolution anywhere in the tree** |

No preregistration document in this repository contains a field literally named
"signature", "signed" or "sign-off" (grep). The closest instruments are the dated
`Written` / `Status` headers and the author's first-person affirmations (A8.2, A8.3).

### 4.8 Robustness inventory

**SQ1 — `src/09b_SQ1_robustness.py`** (docstring `:21-…`, ids and files at `:128`):

| id | what changes | constant / switch | artefact `[main tree]` |
|---|---|---|---|
| ROB1 | income denominator ACS 5-year -> **1-year** | `ROB1_GEOGRAPHIES = ["National"]` (`:243`); values from `data/reference/acs_income_reference.csv` | `r01_income_vintage.csv` |
| ROB1b | previous ACS **5-year vintage**, tract-level, common-support subset | — | `r01b_income_vintage_tract_level.csv` |
| ROB2a/2b | no-contents subsample vs all policies on a fixed tract set T, plus the two differences | — | `r02_no_contents_coverage_subsample.csv` |
| ROB3 | minimum-policy floor **10 -> 25** | `ROB3_MIN_POLICIES = 25` (`:224`) | `r03_minimum_policy_floor.csv` |
| ROB3b | rescue rules removed (no cross-year retention, no vintage rescue) | `:1361-1362` | same file |
| ROB4 | vintage-crosswalk audit | — | `r04_vintage_crosswalk_audit.csv`, `r04_..._tract_diagnostic.csv` |
| ROB5 | upper-tail concentration (P90/P50, P95/P50), level + balanced panel + paired/unpaired change; **the only SQ1 Holm** | `holm_adjust` at `:2001` | `r05_upper_tail_concentration.csv` |
| ROB6 | the summary table itself, one row per check with a verdict | — | `r06_robustness_summary.csv` (23 rows) |
| ROB7 | income-denominator precision, reported as a **grid**, no verdict | `ROB7_CV_GRID = (0.15, 0.20, 0.25, 0.30, 0.40, 0.50)` (`:237`) | `r08_income_denominator_precision.csv`; absent from `r06` — verified |

All ten `r0*.csv` files exist — the eight above plus `r07_burden_band_robustness.csv`
(the burden-band companion to table 07) and `r08_income_denominator_precision.csv` — with
mtimes 2026-08-09 16:11 against a producer last changed 2026-08-14 ->
`IMPLEMENTED, NOT MATERIALISED`.

**SQ2 — `src/10b_SQ2_robustness.py`**, variant table verbatim at `:550-583`:

| variant | what varies | constant | artefact |
|---|---|---|---|
| `primary` | — (the approved specification, re-run for comparability) | `tr.MIN_REGIME_FRAC` | `threshold_h3_robustness.csv` |
| `choi_fiar` | FIAR definition -> `FIAR_mean` | `choi` q-column | same |
| `regime_floor_0.025` | looser floor | `0.025` | same |
| `regime_floor_0.10` | tighter floor — the pre-D-B value | `0.10` | same |
| `trim_0.15_legacy` | **the retired rule**: Hansen's 15 % quantile trim with the 10 % floor; the bit-identity anchor | `legacy_trim = 0.15` | same |
| `imposed_cer_tau` | CDI/DII evaluated at CER's tau, deterministic | `use_imposed = True` | same |
| `building_only` | `CDI_building` / `DII_building` outcomes | outcome map | same |

Removed and named as removed: `with_controls`, `risk_controls_only`
(`docs/decisions_sq2.md:690-694`), `fully_switching`, `common_intercept`, `no_controls`
(`:290-291`), `trim_0.10`, `trim_0.20` (`:904-905`). One HLS sensitivity cell exists:
`threshold_h3_hls_set_b999.csv` (`B = 999`, CDI/FIAR/censoring_controls), present
`[main tree]`, 2026-08-23 13:41.
Battery status: `IMPLEMENTED + MATERIALISED`.

**SQ3 — `src/11b_SQ3_robustness.py`**, blocks verbatim at `:21-40`:

| block | what varies | artefact tree |
|---|---|---|
| R1 INFERENCE | HC1 vs county-clustered SEs, all eight primary margins | `output/tables/sq3/h6a_levels/robustness/`, `h6b_changes/robustness/` |
| R2 CLUSTER LEVEL | State-clustered and two-way alternatives | same |
| R3 FIXED EFFECTS | county FE instead of State FE | same |
| R4 ESTIMATOR FORM | LPM for the presence margin; log-dollar OLS for the two dollar margins | same |
| R5 TARGETED SAMPLE | $350,000 ceiling exclusion; ≥ 5 observed-policy floor | same |
| R6 LEAVE-ONE-STATE-OUT | 51 refits of the contents coverage share | same |
| R7 CHANGE MARGINS | H6b under alternative inference and FE | same |
| R8 RESIDUAL DEPENDENCE | county-block Moran's I of the residuals, all eight margins | same |

`:42-44`: "NONE OF THIS IS A MULTIPLICITY FAMILY … A robustness fit can never join one."
`:46-48`: "NO ESTIMATOR IS SELECTED HERE." The legacy R1-R11 battery is recorded as gone
(`:11-17`). Status: `IMPLEMENTED, NOT MATERIALISED` (2026-08-19 18:41 vs producer
2026-08-20 11:40).
---

## 5. Model Characteristics (chapter §5)

Everything here is `src/10_SQ2_threshold.py` and `src/sq2_hls.py` unless stated.

### 5.1 Estimator

**The model.** Fully switching two-regime regression. Null design and switching design:

```
src/10_SQ2_threshold.py:399-400 @ 95a3974
    ones = np.ones_like(q)
    return np.column_stack([ones, q, X]) if X.size else np.column_stack([ones, q])
```

```
src/10_SQ2_threshold.py:429-448 @ 95a3974
    d1 = (q <= gamma).astype(float)
    d2 = (q > gamma).astype(float)
    …
    Zmat = np.column_stack([d1, d2, d1 * q, d2 * q])
    names = ["alpha1", "alpha2", "beta1", "beta2"]
    if X.size:
        Zmat = np.column_stack([Zmat, d1[:, None] * X, d2[:, None] * X])
```

The split rule is `q <= gamma` / `q > gamma`, exactly and complementarily
(`:424-428` explains why `d2` is computed rather than `1 - d1`).
`MODEL_SPECIFICATION = "fully_switching"` (`:153`) is "Hansen's own spec, the only one
implemented; recorded in every output".

**Grid-based concentrated least squares.**

```
src/10_SQ2_threshold.py:830-834 @ 95a3974
    prep = _prepare_incremental_concentration(q, X, grid)
    sse_seq, _ = _incremental_sse_sequence(prep, y)
    i_star = int(np.argmin(sse_seq))
    tau_hat = float(grid[i_star])
    fit_at_tau = fit_regime_ols(y, q, X, tau_hat, x_names)
```

"the point estimate is a deterministic minimisation" (`:825-826`), provenance
"Hansen thr_est.R L141-143" (`:829`).

**Grid construction rules — there are two, and only one is on the pipeline path.**

| function | rule | callers |
|---|---|---|
| `build_threshold_grid(q, max_points, min_regime_frac)` (`:557`) | observed unique values, admissible by a **regime-size floor only**; takes **no trim argument** | the pipeline |
| `build_threshold_grid_hansen_trim(q, trim_fraction, max_points, min_regime_frac)` (`:657`) | Hansen's symmetric quantile trim **on top of** the floor | `sq2_validate_hansen.py`, `sq2_trim_diagnostic.py`, 10b's `trim_0.15_legacy` |

The candidate set is Hansen's, and the code names his lines:

```
src/10_SQ2_threshold.py:645-652 @ 95a3974
    n = len(q)
    qs = np.unique(q)                       # his `unique(q)`
    cqq = low_regime_counts(q, qs)          # his `cqq`
    admissible = (cqq >= min_regime_frac * n) & ((n - cqq) >= min_regime_frac * n)
    candidates = qs[admissible]
    return _apply_max_points(candidates, max_points)
```

with `low_regime_counts` = `np.searchsorted(np.sort(q), candidates, side="right")`
(`:554`), a vectorised form of his cumulative tie multiplicities
(thr_test.R L86-87, thr_het.R L108-109). Three properties are asserted at `:578-591`:
every candidate is an observed value; admissibility is a **count** under the exact
`q <= gamma` split; ties cannot be split.

Hansen's own rule, for comparison (`:692`):
`admissible = (cqq >= math.floor(n * trim_fraction)) & (cqq <= math.floor(n * (1.0 - trim_fraction)))`,
then `&=` the same regime floor (`:695`).

**Admissibility constants — every one, its value, whether it is applied, and in what order.**

| constant | value | applied? | order |
|---|---|---|---|
| `TRIM_FRACTION` | **deleted** | no — "TRIM_FRACTION was deleted with the quantile-trim rule it parameterised" (`:92-93`) | — |
| `MIN_REGIME_FRAC` | **0.05** (`:102`) | yes, and it is the **only** admissibility rule on the pipeline grid | 1st and only |
| `GRID_MAX_POINTS` | **None** (`:119`) | no cap; "None means no cap" | applied last, when set |
| `EXISTENCE_GRID_MAX_POINTS` | **None** (`:139`) | no cap; "THIS IS NOT A RUNTIME KNOB" (`:121`) | — |
| `trim_fraction` in the legacy function | 0.15 when named | only via `build_threshold_grid_hansen_trim` | trim first, floor second (`:692-695`) |

The order inside the legacy function matters and is explicit: Hansen's count trim is
applied first, then the regime floor is `&=`-ed underneath, "so a rung below the floor
cannot silently produce a one-observation regime" (`:693-694`).

`ADMISSIBILITY_RULE` (`:107-109`) is carried into every manifest, verbatim:
`"regime-size floor only: every candidate leaves >= MIN_REGIME_FRAC of the tracts on each
side; NO quantile trim (D-B, 2026-08-20)"`. The artefact confirms it.

The measurement that retired the trim is stated at `:603-616` and in
`docs/decisions_sq2.md:885-893`: under `TRIM_FRACTION = 0.15` the grid ended at
`q = 0.0167` and "the **global minimum of SSE(γ) lay outside it for all three
outcomes**". The floor is still binding: at 0.05 it excludes CER's global SSE minimum at
`gamma = 0.033509`, which leaves 329 of 25,505 tracts (1.29 %) above.

`_apply_max_points` (`:701`) takes an evenly spaced subset **by rank** of the admissible
observed values — never interpolated quantiles.

**Realised grid sizes** `[main tree]`: 22,889 candidates (CER/FIAR), 21,054
(CDI and DII/FIAR), 22,019 (CER/poverty), 20,542 (CDI and DII/poverty), identical for
estimation and existence (`n_grid_candidates` = `n_grid_candidates_existence` on all
twelve rows).

### 5.2 Specification

**One specification is implemented.** `switching_intercept` and `common_intercept` were
deleted with `_switching_regressors`, `switching_restriction_wald` and `chi2_sf`
(`docs/decisions_sq2.md:261-267`); `grep -rn "switching_intercept|common_intercept" src/`
returns nothing in the SQ2 sources.

* **Primary** = fully switching, and this is recorded per row as `model_specification`
  (constant at `:153`).
* **Two control settings** per cell: `bivariate` and `censoring_controls` (§3.7).
  Which is thesis-primary is recorded as data, per row: `primary_specification` and
  `is_thesis_primary_cell` (`:2470-2474`).
* `X` remains in every estimator signature deliberately, because two callers need it:
  10b's variants and `sq2_validate_hansen.py`, "which pushes Hansen's three growth
  regressors through these same functions" — "Removing X would have destroyed the
  project's only external validation of the estimator" (`docs/decisions_sq2.md:273-279`).

### 5.3 Existence test (Stage 1)

* **Statistic:** heteroskedasticity-robust **sup-LM**, Hansen's `thr_het.R` `quick = 2`
  scheme. `_sup_lm_het` (`:1095`) implements his `mmi`:

```
src/10_SQ2_threshold.py:1109-1117 @ 95a3974
    # mmi = vv - mm mi vv - vv mi mm + mm mi vi mi mm
    C = mi @ vi @ mi
    mmi = VV - MM @ (mi @ VV) - VV @ (mi @ MM) + MM @ C @ MM
    sn = np.zeros(len(cqq))
    ok = np.linalg.matrix_rank(mmi) == k                   # his qr(mmi)$rank test
    if np.any(ok):
        sol = np.linalg.solve(mmi[ok], SUME[ok][:, :, None])[:, :, 0]
        sn[ok] = np.einsum("ri,ri->r", SUME[ok], sol)
```

  provenance "Hansen thr_het.R L186-190 (quick=2) — implemented as published" (`:1101`).
  The statistic is `max(sn)` over the **full admissible grid**.
* **Null:** `H0: alpha1 = alpha2 AND beta1 = beta2, jointly` (`:1126`); gamma is
  unidentified under it, "so the statistic has no standard null distribution and the
  bootstrap has to supply one" (`:1128-1129`).
* **Bootstrap:**

```
src/10_SQ2_threshold.py:1152-1160 @ 95a3974
    rng = np.random.default_rng(seed)
    n = prep["n"]
    count_ge = 0
    for _ in range(n_boot):
        y_star = rng.standard_normal(n) * e
        e_star = y_star - Zs @ (mi @ (Zs.T @ y_star))
        if float(_sup_lm_het(prep, e_star).max()) >= supLM:
            count_ge += 1
    p = (1 + count_ge) / (1 + n_boot)          # plus-one convention (project choice)
```

  * **Replication count:** `FINAL_N_BOOT = 2000` (`:3081`), `SMOKE_N_BOOT = 100`
    (`:3080`). Realised: `existence_bootstrap_draws = 2000` on all twelve rows.
  * **Residual source:** the **NULL model**. `e` at `:1145` is
    `y_sorted - Zs @ (mi @ (Zs.T @ y_sorted))`, i.e. the residual of `[1, q, X]`.
    `docs/decisions_sq2.md:142-143` records this as a declared, deliberate choice:
    "Bootstrap residuals taken from the NULL model, which matches Hansen's CODE
    (`thr_het.R` L116/L153/L198) against his imprecise Section-5 text."
  * **Multiplier law:** per-observation `N(0,1)` (`rng.standard_normal(n)`),
    "never Rademacher, never county-blocked" (`docs/decisions_sq2.md:605`).
  * **Seed:** `RANDOM_SEED = 42` (`:151`). Realised `seed = 42` on every row.
  * **p-value construction:** the **plus-one** Monte-Carlo estimator `(1+count)/(1+B)`,
    a project convention, not Hansen's raw proportion — declared as such at `:1160`,
    `:31-32` and `docs/decisions_sq2.md:140-141` ("at most 0.001 at n_boot = 1000").

### 5.4 Confidence set for the threshold — the Hansen LR inversion (Stage 2b)

* **Confidence level:** `LR_CONF_LEVEL = 0.95` (`:154`).
* **Critical value, derived not typed:**

```
src/10_SQ2_threshold.py:155 @ 95a3974
LR_CRITICAL_VALUE: float = -2.0 * math.log(1.0 - math.sqrt(LR_CONF_LEVEL)) #At conf=0.95 this is 7.3522767, i.e. his Table I value 7.35.
```

* **The statistic** (`:1527-1533`):

```python
    lr_homosk = n * (sse_seq - sse_tau) / sse_tau
    lr_robust = (sse_seq - sse_tau) / eta_hat_sq
    accepted_robust = np.asarray(lr_robust) <= LR_CRITICAL_VALUE
```

  with the docstring stating "eta_hat_sq REPLACES sighat outright -- it is NOT a
  multiplicative correction applied on top of LR_n(gamma)" (`:1505-1506`).
* **Nuisance-scale estimators — both implemented, one primary.**

| option | function | status | constant |
|---|---|---|---|
| `nonpar = 1`, quadratic regression of `r1` and `r2` on `[1, q, q^2]`, `eta^2 = g2/g1` at `tau_hat` | `estimate_eta_hat_sq` (`:1336`) | **PRIMARY** | `ETA_NONPAR_PRIMARY = ETA_NONPAR_QUADRATIC = 1` (`:188-190`) |
| `nonpar = 2`, Epanechnikov kernel with Hansen's plug-in bandwidth | `hansen_kernel_eta_hat_sq` (`:1167`) | **DIAGNOSTIC / REPRODUCTION ONLY** | `ETA_NONPAR_DIAGNOSTIC = ETA_NONPAR_KERNEL = 2` (`:189, :191`) |

  The kernel option is a **literal** transcription of `thr_est.R` L193-207, with the R on
  the left of the docstring (`:1175-1188`) and the pilot bandwidth
  `hband_pilot = 2.344 * sigq / n**0.2` (`:1260`) and the **second** plug-in bandwidth
  `hband = sige / denom` with
  `denom = 4*f*((m1[2] + (m1[1] + 2*m1[2]*gamma_hat)*dfd/f)**2)` (`:1272-1277`).
  `:1192-1201` states what is deliberately *not* done: "does not add a fifth root, does
  not substitute Silverman's rule, does not call a bandwidth selector, does not impose a
  floor on the bandwidth and has no adaptive fallback."
  A degeneracy **check** was added and the formula was not touched
  (`ETA_KERNEL_MIN_IN_BANDWIDTH = 2`, `:209`; the check at `:1308-1317`).
  The finding: the plug-in bandwidth collapses to 3.84e-37 (CER), 2.68e-39 (CDI),
  1.73e-34 (DII), leaving **one** observation of 25,505 / 23,462 / 23,462 inside the
  kernel (`:166-168`; `docs/decisions_sq2.md:664-668`, D8 `:723-727`). The cause is
  recorded as algebraic in the bivariate model — `r1` is an exact quadratic in `q`, so the
  nonparametric residual is identically zero (`:174-183`, M1 correction 2026-08-20).
  D8.1 (`docs/decisions_sq2.md:714-732`) is the author decision that makes `nonpar=1`
  primary "rather than modifying the kernel bandwidth rule".
  `TAU_CI_METHOD` (`:2489-2490`) and `TAU_CI_DIAGNOSTIC_NOTE` (`:2494-2502`) carry both
  facts into every row.
* **Disconnected accepted sets are kept as sets, never as a hull.**

```
src/10_SQ2_threshold.py:1470-1479 @ 95a3974
    WHY COMPONENTS AND NOT AN INTERVAL. The accepted set of an LR inversion has no
    reason to be an interval -- the profile can rise above the critical value and
    fall back -- and on a fine candidate grid it frequently is not. Reporting
    (min, max) would replace the set by its convex HULL, silently asserting
    coverage of every gamma in between, including gammas the criterion rejected.
```

  `accepted_set_components` (`:1464`) returns `(lo, hi, n_candidates)` per connected
  component. `lr_sequence_and_ci` returns the per-candidate boolean mask
  (`accepted_robust`), the components, the counts, `covers_full_support_*`,
  `disconnected_robust`, and — as a **Hansen-style outer bound only** —
  `tau_ci_low` / `tau_ci_high` (`:1550-1560`). `TAU_CI_SET_SEMANTICS` (`:2506-2508`):
  "accepted-candidate SET; outer bounds are a convenience envelope only and interior
  candidates may be rejected". The component **count** is explicitly not a substantive
  quantity: "Read the components; do not interpret how many there are" (`:1476-1479`).
* **Failure is local:** an invalid quadratic scale sets `tau_ci_ok = False` with a stated
  reason and leaves `tau_hat`, Stages 1, 3, 4A, 4B and the verdict untouched
  (`docs/decisions_sq2.md:546-550`).
  Realised `[main tree]`: three FIAR cells have `tau_ci_ok = False` —
  CDI/censoring (`g1 <= 0`), DII/bivariate and DII/censoring (`g2 <= 0`).
* **Stage 2b decides nothing.** `docs/decisions_sq2.md:568-575`; enforced by
  `tests/test_sq2_stage2_is_quarantined.py` (16 tests).
* **Realised sets** `[main tree]`, `threshold_h3_summary.csv`, robust acceptance:
  CER/FIAR/bivariate 14 components, not full support; CER/FIAR/censoring 33;
  CDI/FIAR/bivariate 15; CER/poverty/bivariate 1 component and
  `tau_ci_covers_full_support = True` (i.e. **not localised**); CDI/poverty/bivariate,
  CDI/poverty/censoring, DII/poverty/bivariate all full support; DII/poverty/censoring 61.

### 5.5 Grid-bootstrap inference (HLS-type) — present, and primary since 2026-08-22

* **Location:** `src/sq2_hls.py` (the algorithm) and
  `src/10_SQ2_threshold.py:4118 _hls_set_for_cell` / `:4188 build_hls_set_table` /
  `:4247 build_hls_grid_table` (the wiring). Transcription of the source paper is
  `docs/sq2_hls_grid_bootstrap_algorithm.md` (233 lines), citing Hidalgo, Lee & Seo
  (2019), *J. Econometrics* 210(2), 291-309 (working-paper pagination throughout except
  one line).
* **Status:** the module banner records it as superseding the Hansen LR set as primary —
  `src/10_SQ2_threshold.py:16-18`: "SUPERSEDED as primary 2026-08-22 by the HLS
  grid-bootstrap set … tau_ci_* stay as the Hansen comparison layer (2026-08-24)".
* **Region:** `{gamma : xi_hat^-1 QLR_n(gamma) <= F*_n(s | gamma)}`
  (`src/sq2_hls.py:1047`), `F*_n` estimated at the bootstrap grid points and **linearly
  interpolated**, `QLR_n` read off the **full Stage-2 grid**, "so the set's resolution is
  the estimation grid's, not the bootstrap grid's" (`:1049-1050`).
* **Grid rule (A.6 as amended).** Reference grid = 38 quantiles of `q` at equally spaced
  probability levels within the admissible support, both boundaries included
  (`build_reference_grid(q_support, g_ref=38)`, `src/sq2_hls.py:578`); plus mandatory
  points — `gamma_hat`, `gamma_tilde` (the CLSE, `clse_gamma_tilde`, `:484`) and up to
  `N_MANDATORY_LOCAL_MINIMA = 10` (`:678`) strict local SSE minima, collapsed to one per
  reference cell. Mandatory points are **read from an artefact, never rebuilt**:
  `load_mandatory_points` (`:912`) reads
  `output/tables/diagnostics/sq2_hls_mandatory_points.csv`
  (`MANDATORY_POINTS_RELPATH`, `:674`). Rules (i)-(iii) are transcribed at
  `docs/sq2_hls_grid_bootstrap_algorithm.md:135-139`.
  Realised: **G = 49** for every one of the twelve cells, `mandatory_points_merged = 0`,
  `mandatory_points_dropped` empty.
* **Re-estimation at each grid point:** yes — STEP 3 is "a full grid search for
  `gamma_hat*` in every draw" (`docs/sq2_hls_grid_bootstrap_algorithm.md:103`);
  `_sse_sweep` (`src/sq2_hls.py:967`) and `_xi_star_by_group` (`:1014`) are the vectorised
  implementation.
* **STEP 2 generator — a declared DEVIATION.** Variant **V1**:
  `y*_t = alpha_hat(gamma_j)' x_t(gamma_j) + eps_hat_t(gamma_hat) * eta_t`, i.e. alpha is
  re-estimated at the null `gamma_j` while the multiplied residuals stay those of the
  `gamma_hat` fit (`v1_bootstrap_sample`, `src/sq2_hls.py:335`;
  `docs/sq2_hls_grid_bootstrap_algorithm.md:121`, with the Monte-Carlo evidence and the
  statement that it "DEPARTS from … what HLS print").
* **Multiplier:** `eta_t ~ N(0,1)`, "the same convention as Stage 1 … so that both wild
  bootstraps in the pipeline share one multiplier law"
  (`docs/sq2_hls_grid_bootstrap_algorithm.md:101`).
* **Kernel:** Epanechnikov, `K(u) = 0.75 (1 - u^2)` on `|u| <= 1`
  (`src/sq2_hls.py:86-99`), with `KAPPA_2 = 1/5` and `KAPPA_4 = 3/35` carried so the
  test suite can show it is second-order (`:60-61`); a fourth-order kernel is forbidden
  (`:90-93`, A.10).
* **Bandwidth:** the rule of thumb, chosen a priori.

```
src/sq2_hls.py:315 @ 95a3974
    return float(c) * CV_CONSTANT * s_q * n ** (-1.0 / 5.0)
```

  with `CV_CONSTANT = 2.344` (`:65`), `ROT_C = 1.0` (`:75`) and
  `ROT_C_SENSITIVITY = (0.5, 2.0)` (`:76`). `s_q` is the full-sample `np.std(q, ddof=1)`
  (`:309`). The leave-one-out CV rule (`cv_bandwidth`, `:193`) is **retained but
  superseded and uncalled** — `:300-303` gives the one-line reason ("when q_t is an
  element of x_t, r_2t is an EXACT function of q_t, so leave-one-out CV of a noiseless
  response is minimised at the smallest available bandwidth and drives n a^3 to O(0.1),
  failing K4 in practice"). Realised bandwidths `[main tree]`: `bandwidth_a` = 0.002093
  (CER/FIAR), 0.002141 (CDI, DII/FIAR), 0.028034 (CER/poverty), 0.028489
  (CDI, DII/poverty).
* **Replication count:** `HLS_B_PRIMARY = 399` (`src/sq2_hls.py:908`),
  `HLS_LEVEL = 0.95` (`:909`). Rationale verbatim at `:904-907`. One sensitivity cell at
  `B = 999` (`threshold_h3_hls_set_b999.csv`).
* **Seeds:** per cell, a pure function of the cell and the run seed
  (`_hls_cell_seed`, `src/10_SQ2_threshold.py:4107-4115`,
  `int(sha256(f"{tv}|{outcome}|{spec}|{seed}").hexdigest()[:8], 16)`), recorded on the row.
* **The full list of production cells** `[main tree]`,
  `output/tables/sq2/threshold_h3_hls_set.csv` (12 rows, mtime 2026-08-23 12:06;
  the per-grid-point view is `threshold_h3_hls_grid.csv`, same mtime):

| threshold var | outcome | spec | tau_hat | gamma_tilde | bandwidth a | xi_hat | G | B | set low | set high | width (pp) | components | full support | seed |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| FIAR | CER | bivariate | 0.010030 | 0.019969 | 0.002093 | 0.863632 | 49 | 399 | 0.009183 | 0.023731 | 0.012199 | 12 | False | 1558066847 |
| FIAR | CER | censoring | 0.010030 | 0.020088 | 0.002093 | 0.477654 | 49 | 399 | 0.008578 | 0.010544 | 0.001217 | 9 | False | 2236853062 |
| FIAR | CDI | bivariate | 0.018955 | 0.022428 | 0.002141 | 1.711148 | 49 | 399 | 0.009347 | 0.023883 | 0.014525 | 5 | False | 1817845029 |
| FIAR | CDI | censoring | 0.012859 | 0.015828 | 0.002141 | 2.520623 | 49 | 399 | 0.012276 | 0.014771 | 0.001013 | 10 | False | 2934288796 |
| FIAR | DII | bivariate | 0.018654 | 0.009281 | 0.002141 | 1.263932 | 49 | 399 | 0.003769 | 0.023883 | 0.020114 | 1 | **True** | 3569842792 |
| FIAR | DII | censoring | 0.008397 | 0.016615 | 0.002141 | 0.934911 | 49 | 399 | 0.007139 | 0.018682 | 0.002973 | 32 | False | 2054396850 |
| poverty | CER | bivariate | 0.158954 | 0.135034 | 0.028034 | 1.691004 | 49 | 399 | 0.017320 | 0.298595 | 0.281275 | 1 | **True** | 991617538 |
| poverty | CER | censoring | 0.135018 | 0.135034 | 0.028034 | 8.413320 | 49 | 399 | 0.017320 | 0.298595 | 0.281275 | 1 | **True** | 2351829700 |
| poverty | CDI | bivariate | 0.248535 | 0.224878 | 0.028489 | 1.570992 | 49 | 399 | 0.057637 | 0.299954 | 0.229870 | 32 | False | 1518209548 |
| poverty | CDI | censoring | 0.276287 | 0.090247 | 0.028489 | 3.641925 | 49 | 399 | 0.017531 | 0.299954 | 0.282423 | 1 | **True** | 925914917 |
| poverty | DII | bivariate | 0.027397 | 0.023059 | 0.028489 | 0.984081 | 49 | 399 | 0.017531 | 0.299954 | 0.282423 | 1 | **True** | 2574022809 |
| poverty | DII | censoring | 0.045427 | 0.023070 | 0.028489 | 1.027182 | 49 | 399 | 0.017531 | 0.111165 | 0.085382 | 17 | False | 3194831711 |

`hls_ok = True` and `mandatory_points_dropped` empty for all twelve; `gamma_tilde` is in
support for all twelve. Three reporting definitions — outer hull, **measure** width, and
component count — are fixed at `src/sq2_hls.py:1058-1066`, with the note that on a
disconnected set the hull and the measure differ "and the measure is the honest one".

**Slopes over the accepted set.** `src/sq2_slopes.py` + the runner
`src/10e_SQ2_slopes.py` refit the production model at every gamma the HLS set accepts —
158,357 rows over the twelve cells — into
`output/tables/sq2/threshold_h3_slopes_over_set.parquet` (16.8 MB, force-added to git by
author decision, `docs/decisions_sq2.md:1118`) with the per-cell envelope in
`threshold_h3_slopes_summary.csv` (12 rows, 29 columns). Both scopes are labelled
non-inferential: "Scope A's two shares are DESCRIPTIVE SENSITIVITY over the accepted set,
Scope B is a LABELLED EXTENSION … and no artefact carries a verdict column"
(`docs/decisions_sq2.md:1116`, decision 7). Status: `IMPLEMENTED + MATERIALISED`.

### 5.6 Slope inference

| estimator | function | used where |
|---|---|---|
| **HC0** White sandwich | `hc0_vcov` (`src/10_SQ2_threshold.py:839`) | Stage 3 regime estimation and Stage 4A/4B in **every** SQ2 cell |
| cluster-robust sandwich | `cluster_robust_vcov` (`:880`) | **no caller in the primary H3 path** — the code says so at `:874-879` and states it "is NOT evidence that the primary analysis clusters anything -- it does not" |
| county-block bootstrap | `sq1_core.county_block_bootstrap` (`src/sq1_core.py:956`) | SQ1's H1 interval and SQ2's **H2** only |
| county-clustered (statsmodels) | `cov_type="cluster"` / `C.ols(..., cluster=county)` | every SQ3 margin |

HC0 carries **no small-sample correction**, and the reason is Hansen's:

```
src/10_SQ2_threshold.py:852-853 @ 95a3974
    and `t(xe)%*%xe` is exactly Z' diag(e^2) Z. No small-sample correction is
    applied, because he applies none.
```

The SQ3 cluster estimator does carry one — statsmodels' `G/(G-1)*(n-1)/(n-k)`
(`src/sq3_levels_core.py:324-326`). Cluster variable throughout SQ3: the 5-digit county
FIPS.

**Weak-identification diagnostics** (`compute_weak_id_flags`, `:2790`), three flags:
`threshold_at_grid_boundary`, `objective_profile_flat`
(`WEAK_ID_FLAT_SSE_FRAC = 1e-4`, `:2514`), `insufficient_common_support`
(`WEAK_ID_MIN_REGIME_TRACTS = 30`, `:2513`). Only the two "hard" ones reach the verdict.
A CI-width flag is "deliberately absent rather than recomputed on the Stage-2b LR set"
(`:2804-2810`). `WEAK_ID_MIN_REGIME_COUNTIES = 10` (`:2518`) is descriptive only.
Realised: no cell sits at a grid boundary and no weak-identification flag fires
(`docs/decisions_sq2.md:1084-1086`; artefact columns confirm).

### 5.7 Spatial dependence

* **Statistic:** county-**block** Moran's I of the fitted residuals, geometry-free.

```
src/core_stats.py:318-329 @ 95a3974
def morans_i_block_residuals(values, blocks):
    """Block Moran's I of *values* under co-membership weights within *blocks*.

    A geometry-free proxy for spatial autocorrelation, for a pipeline that carries
    no tract polygons: two observations are "neighbours" iff they sit in the same
    block (in this project, the same county), with row-standardised weights
    w_ij = 1/(m_c - 1) for i != j in block c of size m_c.
```

  `E[I] = -1/(n-1)`, normal-approximation p (Cliff & Ord 1972), closed-form `z'Wz`
  keeping the whole statistic O(n) (`:326-329`). Singleton blocks are kept, which the
  docstring flags as making the proxy **conservative** (`:331-334`).
* **A second, different Moran** exists for a different object:
  `src/10_SQ2_indicators.py:2123 morans_i_county_block`, on tract-level **CER** (not
  residuals), with a permutation p-value at `N_PERM = 999` (`:266`). The code names the
  distinction at `:2130`: "NOT core_stats.morans_i_block_residuals, and not a candidate
  for merging with …".
* **Materialised** `[main tree]`: `output/tables/diagnostics/sq2_residual_dependence.csv`,
  3 rows, produced by `scripts/sq2_residual_dependence_diagnostic.py`:

| outcome | n_tracts | n_counties | singleton counties | tau_hat in the file | Moran I (project) | Moran I (PySAL) | perm p | z (analytic) |
|---|---|---|---|---|---|---|---|---|
| CER | 25,505 | 2,014 | 471 | 0.01002974 | 0.18799400939036928 | 0.18799400939036928 | 0.001 | 72.62 |
| CDI | 23,462 | 1,924 | 455 | 0.01008380 | 0.06268888254310728 | 0.06268888254310731 | 0.001 | 22.70 |
| DII | 23,462 | 1,924 | 455 | 0.00826592 | 0.02074474529862273 | 0.020744745298622726 | 0.001 | 7.52 |

  999 permutations, seed 42, weights "row-standardised county-block co-membership",
  self-neighbour excluded, `pysal_status = ok`, `implementations_agree = True` at
  tolerance 1e-10.
* **Positioning: a limitation, not a modelled feature.** Every row carries
  `role = "DIAGNOSTIC ONLY — DOES NOT ALTER H3 INFERENCE"`.
  `docs/decisions_sq2.md:614-638` (D7) states the posture in full: dependence is
  "present and measured"; the reason for independent-observation inference is that
  "Hansen's distributed procedures supply no county-cluster version of the
  unidentified-threshold inference"; "the Moran statistic selects no estimator and is
  labelled **ASSUMPTION / LIMITATION DIAGNOSTIC — NOT AN ESTIMATOR-SELECTION TEST**";
  and the Methods-chapter sentence is written out at `:634-638`.
* **Staleness.** The file's `tau_hat` values (0.01008380 for CDI, 0.00826592 for DII) are
  the **pre-D-B** estimates; the current ones are 0.018955 and 0.018654 (bivariate) /
  0.012859 and 0.008397 (censoring). The artefact is dated 2026-08-10 13:16 UTC against a
  producer last changed 2026-08-21 09:49. Status: `IMPLEMENTED, NOT MATERIALISED`.
  A per-cell residual export exists instead —
  `data/processed/threshold_h3_residual_diagnostics_{stem}.parquet`
  (`THRESHOLD_H3_RESID_DIAG_TMPL`, `src/10_SQ2_threshold.py:3041`) — and the commit
  message of `950cdb0` (2026-08-21) records "DII residual structure now from the
  thesis-primary cell (Moran's I 0.0240, p 2.97e-18)".
  See §9 #14 and §10, Q5.

### 5.8 Validation

**(a) Published-example replication.** `src/sq2_validate_hansen.py` (799 lines), run under
`--emit validation`, writes
`output/tables/diagnostics/hansen_validation/hansen_validation.csv`
(mtime 2026-08-24 12:57:39 UTC; producer last commit 2026-08-24 12:57:28 UTC ->
`IMPLEMENTED + MATERIALISED`) with a `core_io.stage_manifest`
(`runtime_seconds = 3.054`, `seed = 42`).

Design and tolerances were fixed **before** the run
(`docs/decisions_sq2.md:89-152`): Hansen's model exactly, `fully_switching`, unit weights,
`TRIM_FRACTION = 0` for the estimation grid, `n_boot = 1000`, seeds {42, 43, 44},
n = 96. Three pre-declared legitimate divergences (`:135-143`) and an attribution rule
(`:145-152`) that forbids re-describing an unexplained difference as noise.

Realised, 21 rows (verbatim from the artefact):

| target | target value | ours | diff | tolerance | verdict | eta-variant |
|---|---|---|---|---|---|---|
| gamma_hat, split 1 (GDP1960 level) | 863 | 863 | 0 | exact | **pass** | (none) |
| regime count below gamma_hat | 18 | 18 | 0 | exact | **pass** | (none) |
| regime count above gamma_hat | 78 | 78 | 0 | exact | **pass** | (none) |
| 95 % LR interval low, split 1 | 594 | 517 | −77 | exact | divergence (declared) | quadratic (nonpar=1) |
| 95 % LR interval high, split 1 | 1794 | 5119 | +3325 | exact | divergence (declared) | quadratic (nonpar=1) |
| countries inside 95 % LR interval | 40 | 74 | +34 | exact | divergence (declared) | quadratic (nonpar=1) |
| 95 % LR interval low, split 1 | 594 | 594 | 0 | exact | **pass** | kernel (nonpar=2) |
| 95 % LR interval high, split 1 | 1794 | 1794 | 0 | exact | **pass** | kernel (nonpar=2) |
| countries inside 95 % LR interval | 40 | 40 | 0 | exact | **pass** | kernel (nonpar=2) |
| LR critical value c(95 %) | 7.35 | 7.352277 | +0.002277 | ±0.005 | **pass** | (none) |
| existence p, split 1, seeds 42/43/44 | 0.088 | 0.081918 / 0.071928 / 0.081918 | −0.0061 / −0.0161 / −0.0061 | ±0.02 | **pass** ×3 | (none) |
| existence p, split 2, seeds 42/43/44 | 0.152 | 0.143856 / 0.128871 / 0.145854 | −0.0081 / −0.0231 / −0.0061 | ±0.02, **not author-fixed** | pass / **outside band (band not author-fixed)** / pass | (none) |
| five literacy targets | 0.214, 0.078, 45 %, [19, 57], 19 | not run | — | — | **blocked** ×5 | (none) |

The five blocked targets are blocked structurally, not numerically: "Hansen thresholds on
literacy while keeping x = [1, gdp60, iony, pgro, sch]. This estimator's null design is
[1, q, X], so q = lit would give a six-column null model where Hansen has five. Not
reachable through existing parameters; not approximated." The scope decision is
`docs/decisions_sq2.md:160-182` (decision A, taken by the author 2026-07-29).

`gamma_hat` reproduces **exactly**, and the eta-variant rows are the point: the LR
endpoints reproduce exactly under `nonpar=2` and miss under `nonpar=1`, which is the
declared divergence class (b). Which variant counts as the declared divergence is read
off the run, never hard-coded (`docs/decisions_sq2.md:1122`, decision 3).

**A second, older validation artefact exists and is stale.**
`output/tables/validation/hansen_replication.csv` (2026-07-29 14:39 UTC) is superseded;
`docs/sq2_parked_items.md:52` records it: "STALE relative to `src`: it carries
`p_robust_iid` / `p_homosk (secondary)` rows from the homoskedastic branch removed at D4".
Status: `OBSOLETE`.

**(b) Monte-Carlo replication of a published design.** Present.
`src/sq2_hls_mc.py` (740 lines) replicates HLS (2019) Section 5.

* **Designs:** A (`q != x`), B (`q = x`), C (kink), transcribed at
  `docs/sq2_hls_grid_bootstrap_algorithm.md:155-165` with the published Tables 1-3 target
  cells copied at `:169-192`.
* **Protocol:** coverage only; `R = 1,000` replications; `n = 100 / 250 / 500` with only
  250 and 500 gated; plus one Setting-C design at `n ≈ 23,000`, `R = 200`, ungated
  (`:196`).
* **Gate, fixed before any gated cell was run** (`:200`): limb (i) global — no gated cell
  with `|d| > 0.04` at any zeta; limb (ii) per design A, B, C separately — mean signed
  deviation within ±0.01. Pooling across designs was explicitly rejected.
* **Outcome, recorded** (`:202`, and `docs/decisions_sq2.md:1109`): B and C pass both
  limbs; **A fails limb (i) by 0.004 and limb (ii) by 0.008, one-signed, in the
  conservative direction, confined to n = 250**; 57 of 60 gated comparisons within 0.04.
  It is recorded as a **documented conservative exception**, not repaired.
* **Artefact** `[main tree]`:
  `output/tables/diagnostics/sq2_hls_mc/sq2_hls_mc_coverage.csv` — **102 rows**
  (design A: 36 gated + 9 ungated; B: 36 gated; C: 18 gated + 3 ungated), 19 columns
  including `published`, `ours`, `abs_diff`, `within_tolerance`, `median_bandwidth_a`,
  `median_n_a3`, `c`, `production_structure`, `gated`, `block`, `seed`, `seconds`.
  Manifest `runtime_seconds = 9915.851`, executed 2026-08-21 23:16 UTC.
  Status: `IMPLEMENTED + MATERIALISED`.
* **E-series supporting diagnostics.** `src/sq2_hls_diagnostics.py`, three artefacts —
  `e7_grid_resolution.csv` (grid resolution), `e8_bandwidth_constant.csv` (the bandwidth
  constant c), `e9_step2_multiplier.csv` (STEP 2 variant and multiplier law) — each with
  its own manifest, all 2026-08-22 20:53 UTC. **Default invocation validates rather than
  computes**: it recomputes each committed CSV's sha256 and compares it with the hash its
  own manifest records, because re-deriving them costs about seven hours
  (`docs/decisions_sq2.md:1112`). Their values are transcriptions of the 2026-08-22
  console run, declared as such in each manifest's `values_source`, and
  `docs/sq2_parked_items.md:47` records that the author must re-materialise them via
  `--run all` in her own environment before any thesis citation.
  Status: `IMPLEMENTED, NOT MATERIALISED` (artefacts 2026-08-22 20:53 vs producer
  2026-08-23 08:58) **and** `NOT VERIFIED (transcribed values)`.

**(c) Unit tests pinning estimator outputs.** Test classes in `tests/test_threshold.py`:
`TestIncrementalConcentration`, `TestLMAgreesWithIndependentWald`,
`TestEmptyControlDesign`, `TestStage2bHansenLrConfidenceSet`,
`TestHC0MatchesHansensWhiteSandwich`, `TestKnownThresholdRecovery`, `TestNoThresholdNull`,
`TestEtaHatSq`, `TestFullySwitchingSpec`, `TestSlopeInference`, `TestHolmCorrection`,
`TestRegeocodingFlag`, `TestComputeHBS`, `TestAggregateOutcomeYear`,
`TestIncomeTercileSingleSource`, `TestThresholdSampleTooThin`.
Test counts in the SQ2 method modules: `test_hansen_replication.py` 31,
`test_sq2_method_lock.py` 34, `test_sq2_hls_mc.py` 26, `test_sq2_hls_set.py` 25,
`test_sq2_hls.py` 24, `test_sq2_hls_grid.py` 22, `test_sq2_threshold_grid.py` 20,
`test_sq2_nonpar2.py` 19, `test_sq2_stage2_is_quarantined.py` 16, `test_sq2_iut.py` 12,
`test_sq2_existence.py` 11. The three Hansen correspondences are asserted by test, not
described: grid rule, sup-LM `quick=2`, HC0 (`src/10_SQ2_threshold.py:28-32`).

### 5.9 Computation

* **DuckDB settings:** `SET memory_limit='3GB'` and `SET threads=2` at **15** call sites
  across `src/`; one outlier, `src/15_nfip_long_run_policy_count.py:983-984`, uses
  `'6GB'` and `threads=4`.
* **Cluster / SLURM:** `NOT FOUND`. No `.sh` or `.sbatch` is tracked (§0.5). The only
  reference to a cluster anywhere is prose: `docs/decisions_sq2.md:1112` and
  `docs/sq2_parked_items.md:47` say the author may re-materialise the E-series
  "on Euler if needed". So the intent is documented, the infrastructure is not present.
* **Logged runtimes per production stage** `[main tree]`, from the manifests:

| stage | artefact manifest | `runtime_seconds` | `executed_utc` | `seed` |
|---|---|---|---|---|
| 10 (H3, final, 12 cells, B = 2000) | `output/tables/sq2/threshold_h3_manifest.json` | **2675.618** | 2026-08-23T10:18:31Z | 42 |
| 10b (robustness + H2) | `sq2_robustness_manifest.json` | 434.186 | 2026-08-23T11:41:03Z | 42 |
| 10e (slopes over the set) | `sq2_slopes_manifest.json` | 433.583 | 2026-08-24T11:40:49Z | 42 |
| HLS Monte Carlo | `sq2_hls_mc_manifest.json` | **9915.851** | 2026-08-21T23:16:45Z | null |
| Hansen validation | `hansen_validation_manifest.json` | 3.054 | 2026-08-24T12:57:39Z | 42 |
| 11 (SQ3 equity, final) | `sq3_equity_manifest.json` | 41.025 | 2026-08-20T07:10:23Z | null |

  `docs/decisions_sq1.md:226-229` records the SQ1 chain end-to-end with `--force`:
  265.6 s for `B19013` (eight stages), 84.0 s for `B25119_owner` (five stages).
  Cost measurements behind the uncapped grids are at `src/10_SQ2_threshold.py:113-118`
  (0.21-0.24 s per outcome for the full point-estimate search) and `:129-138`
  (~26 minutes for three outcomes at 2,000 draws on the full existence grid).

### 5.10 Diagnostic artefact series required before citation

| series | required by | present `[main tree]` | timestamp | status |
|---|---|---|---|---|
| `sq2_hls_mandatory_points.csv` (+ manifest) | the grid builder reads it, never rebuilds (`src/sq2_hls.py:912-914`) | yes | 2026-08-21 13:02 UTC | `IMPLEMENTED, NOT MATERIALISED` (producer `sq2_hls.py` 2026-08-24) |
| `sq2_hls_mc_coverage.csv` | A.7, cited as the validation record | yes, 102 rows | 2026-08-21 23:16 UTC | `IMPLEMENTED + MATERIALISED` |
| `e7/e8/e9_*.csv` | A.3, A.5, A.7 paragraphs | yes | 2026-08-22 20:53 UTC | `IMPLEMENTED, NOT MATERIALISED` + `NOT VERIFIED (transcribed)` |
| `sq2_trim_local_minima.csv`, `sq2_trim_sensitivity.csv` | D-B's evidence; cited in the grid docstring | yes | 2026-08-20 20:05 UTC | `IMPLEMENTED, NOT MATERIALISED` |
| `sq2_eta_bandwidth_{CER,CDI,DII}.csv` (+ manifest) | the nonpar=2 degeneracy finding | yes | 2026-08-20 07:04 UTC | `IMPLEMENTED, NOT MATERIALISED` |
| `sq2_residual_dependence.csv` | D7's dependence posture | yes | 2026-08-10 13:16 UTC | `IMPLEMENTED, NOT MATERIALISED` — and numerically pre-D-B (§5.7) |
| `03b_counting_unit_A…E*.csv` (6 files) | the whole counting-unit preregistration §8 | yes | 2026-07-28 12:42 UTC | `IMPLEMENTED, NOT MATERIALISED` (producer 2026-08-06) |
| `hansen_validation.csv` | the estimator's external validation | yes | 2026-08-24 12:57 UTC | `IMPLEMENTED + MATERIALISED` |
| `hansen_replication.csv` (old) | superseded | yes | 2026-07-29 14:39 UTC | `OBSOLETE` |
---

## 6. Figures inventory (Data & Methods relevant)

The registry is `FIGURE_GROUPS` (`src/13_figures.py:639-800`), "THE single place deciding
which" folder a figure lands in (`:376-377`); the declared data source per stem is
`FIGURE_SOURCES` (`:866`), added by the "legitimacy audit, 2026-08-03" (`:804-808`).
Allowed groups at `:633-637`.

**Status class for every figure.** `output/figures/` is gitignored, so no figure is ever
committed alongside the code that draws it. Under the §5.7 rule (artefact timestamp ≥ last
commit touching the producing script) **every PNG in the tree is `IMPLEMENTED, NOT
MATERIALISED`**: the last full figure run wrote at 2026-08-23 18:08-18:09 `[main tree]`,
and `src/13_figures.py` was last committed at 2026-08-23 18:42 (`714112f`, "Part E: HLS
confidence-set profile figures"). The run preceded the commit by ~34 minutes on the same
day — the ordinary run-then-commit pattern, not evidence of a superseded figure. The
label is applied mechanically as the brief requires; the explanation is here so it is not
misread.

### 6.1 Methods & data figures — the chapter-relevant set

| stem | group | declared source (artefact + columns, `FIGURE_SOURCES`) | PNG `[main tree]` | timestamp | non-layout numeric literals in the figure code |
|---|---|---|---|---|---|
| `attrition_waterfall` | `methods_data` | `output/tables/sq1/primary/01_sample_and_rr2_audit.csv` (`year`, `n_tracts_in_force_raw`, `n_tracts`); `_S_UNMATCHED` (`fips11`, `year`, `category`, `n_policies`) — `:868-872` | yes | 2026-08-23 18:08 | none. The walk is closed by an assertion, not by a constant: `:3392-3396` `n_raw − n_c_rem − n_terr − n_ct − n_supp − n_vint + n_resc` must equal `n_final` at `tol=0.0`. The docstring's "74k/73k … 40k" (`:81`) is **prose and is wrong against the current artefact** (71,338 / 68,239 -> 25,505 / 25,486) — see §9 #11 |
| `income_distribution_national` | `methods_data` | `data/raw/acs_B19001_{year}.parquet`, "(B19001_BINS keys)" — `:875-877` | yes | 2026-08-23 18:08 | the 16 B19001 bin keys, named once in `B19001_BINS` and read from there (`:873-874`) |
| `nfip_policies_per_tract_distribution` | `appendix/methods_data` | `_S_NFIP` (`censusTract`, `policyEffectiveDate`, `policyTerminationDate`) — `:900-901` | yes | 2026-08-23 18:08 | **`_THRESHOLDS = [3, 5, 10]`** (`:3163`) — the candidate minimum-policy floors drawn as vertical lines; `_INDIVIDUAL_MAX = 20` (`:3165`, "individual bars 1–20; then 21–50 and 51+ are grouped"); the `50` grouping cut at `:3189-3190`. The current floor is marked from the constant, not typed: `is_current = (thresh == MIN_POLICIES_PER_TRACT)` (`:3203`), caption "* = current MIN_POLICIES_PER_TRACT | dashed = alternative thresholds" (`:3222`) |
| `acs_mismatch_by_state_2023` / `_2024` | `appendix/methods_data` | `_S_UNMATCHED` (`year`, `propertyState`, `category`, `fips11`) — `:879-882` | yes (both) | 2026-08-23 18:08 | none found |
| `unmatched_tracts_by_cause_and_state` | `appendix/methods_data` | `_S_UNMATCHED` (`propertyState`, `category`, `fips11`, `state_fips`) — `:883-884` | yes | 2026-08-23 18:08 | none found |
| `owner_occupied_share_by_state_B25003` | `appendix/methods_data` | `data/raw/acs_B25003_{year}.parquet` (`state_abbr`, `tenure_total`, `owner_occupied`) — `:888-890` | yes | 2026-08-23 18:08 | none |
| `poverty_share_by_state_B17001` | `appendix/methods_data` | `data/raw/acs_B17001_{year}.parquet` (`state_abbr`, `poverty_total`, `below_poverty`) — `:891-893` | yes | 2026-08-23 18:08 | none |
| `free_and_clear_share_by_state_B25091` | `appendix/methods_data` | `data/raw/acs_B25091_{year}.parquet` (`state_abbr`, `owner_units_total`, `without_mortgage`) — `:885-887` | yes | 2026-08-23 18:08 | none |
| `tract_corr_owner_occupied_vs_free_and_clear` | `appendix/methods_data` | B25003 + B25091 raw parquets, `fips11` joined — `:894-899` | yes | 2026-08-23 18:08 | none |

### 6.2 FIAR distribution and percentile lines

| stem | group | declared source | PNG | timestamp |
|---|---|---|---|---|
| `h1_fiar_distribution_vs_benchmarks` | `sq1` | `_S_FIAR_TRACT_H` (`FIAR_median`, `n_policies`); `_S_SQ1_PCT` (`year`, `P50`, `P90`, `P95`) — `:917-920` | yes | 2026-08-23 18:08 |
| `fiar_distribution_shift_2023_2024` | `sq1` | same pair — `:909-912` | yes | 2026-08-23 18:08 |
| `h1_fiar_burden_lorenz` | `sq1` | same pair — `:913-916` | yes | 2026-08-23 18:08 |
| `fiar_benchmark_comparison` | `sq1` | `03_benchmark_comparison_{max_year}.csv` (`benchmark_id`, `estimate`, `ci_low`, `ci_high`, `benchmark_value`, `difference_percentage_points`, `relative_difference_percent`, `h1_verdict_this_benchmark`) — `:904-908` | yes | 2026-08-23 18:08 |
| `fiar_upper_tail_concentration` | `appendix/sq1` | `r05_upper_tail_concentration.csv` incl. `p_value_holm` (`:966`) | yes | 2026-08-23 18:08 |
| `premium_vs_income_growth` | `sq1` | `_S_FIAR_TRACT` (`n_policies`, `median_premium`, `median_hh_income`); **`data/reference/cpi_u_reference.csv` (`year`, `index_value`)** — `:921-924` | yes | 2026-08-23 18:08 |
| `premium_vs_income_growth_2016_2024` | `sq1` | **`src/sq1_core.py`** as a declared source, naming the CBO constants — `:929-930` | yes | 2026-08-23 18:08 |

Only the percentile lines drawn are `P50`, `P90`, `P95` — a subset of the seven
percentiles in the artefact (§3.4). The literal CPI values are **not** in the figure code:
`:4004` and `:4161` call `core_io.load_cpi_u(BASE_DIR, …)`; the historical hardcode is
recorded as history at `:3999` ("They were hardcoded here until 2026-07-28, and the 2024
value was 314.175 —").

### 6.3 Floor sensitivity

The only floor-sensitivity figure in the registry is
`nfip_policies_per_tract_distribution` (§6.1). A figure of the *estimate* as a function of
the floor is `NOT FOUND` — the floor sensitivity is a table
(`output/tables/sq1/robustness/r03_minimum_policy_floor.csv`, ROB3/ROB3b), not a figure.

### 6.4 SSE profile / LR sequence, and the confidence-set plots

| stem | group | declared source | PNG | timestamp |
|---|---|---|---|---|
| `sq2t_fig1_hansen_lr_profile` | `sq2` | `threshold_h3_lr_profile_{outcome}.parquet` (docstring `:303-307`) | yes | 2026-08-23 18:08 |
| `sq2t_fig2_cer_regime_level_shift` | `sq2` | `threshold_h3_panel_CER.parquet` + `threshold_h3_summary.csv` (docstring `:308-313`) | yes | 2026-08-23 18:08 |
| `sq2t_fig6_hls_set_{outcome}_{var}_{spec}` (12 stems) | `sq2` | per cell: `threshold_h3_lr_profile_*.parquet` (`gamma`, `sse`); `threshold_h3_hls_set.csv` (14 named columns); `threshold_h3_hls_grid.csv` (`gamma_j`, `bootstrap_q95`, `qlr_scaled`); `threshold_h3_summary.csv` (`n_tracts`); `sq2_hls_mandatory_points.csv` (`gamma`, `kind`) — `:1056-1069` | yes, all 12 | 2026-08-23 18:08-18:09 |
| `sq2t_fig6b_hls_set_cdi_fiar_censoring_controls_b999` | `sq2` | the `B = 999` companion | yes | 2026-08-23 18:09 |
| `sq2t_fig5_household_burden_share_distribution` | `sq2` | `threshold_h3_hbs.csv` (docstring `:323-327`) | yes | 2026-08-23 18:08 |

`sq2t_fig1`'s critical line is `c = 7.35` (docstring `:305`), which is `LR_CRITICAL_VALUE`
rounded; the code reads the constant.

**Two content-vs-label drifts in this block** (register §9 #10):

1. `src/13_figures.py:6703-6709`, verbatim: "TWO INTERVALS, DELIBERATELY BOTH SHOWN. The
   shaded band is Hansen's own LR region … **This project's primary interval is the
   county-block bootstrap**, drawn as the bar underneath". The county-block bootstrap for
   tau was **deleted** by D4 (`docs/decisions_sq2.md:445-451`: "no county block bootstrap
   reaches τ", D7 `:627`), and the primary set has since been the HLS grid bootstrap
   (2026-08-22).
2. `src/13_figures.py:6876` reads `_r2.get("slope_p_one_sided_holm", …)` and labels it
   "slope steepens: H₀ Δβ ≤ 0 (one-sided, Holm)" (`:6877`). That column was **removed**
   from `threshold_h3_summary.csv` by D-A (`docs/decisions_sq2.md:836-838`: "columns
   `existence_p_holm`, `existence_family_size`, `slope_p_one_sided_holm`,
   `slope_family_size` removed"). Verified against the artefact: `slope_p_one_sided` is
   present, `slope_p_one_sided_holm` is not. Because the read is `.get(..., nan)` the
   figure draws `Holm p = nan` rather than failing.

### 6.5 Spatial diagnostic

`NOT FOUND` as a figure. `grep -n "moran\|Moran" src/13_figures.py` returns nothing;
`grep` over `FIGURE_GROUPS` finds no spatial or residual-dependence stem. The spatial
diagnostic exists only as the table `output/tables/diagnostics/sq2_residual_dependence.csv`
and as per-cell parquet exports (§5.7). `src/10_SQ2_threshold.py:3226-3227` records that
the per-observation export exists "so the later 13_figures step can draw a PER-REGIME QQ
plot as an outlier screen" — that QQ figure is also `NOT FOUND` in the registry.

### 6.6 Chapter-relevant figures that do not exist

| what the chapter would want | status |
|---|---|
| residual spatial-dependence figure (Moran scatter or map) | `NOT FOUND` |
| per-regime QQ plot / outlier screen | `NOT FOUND` (planned in `src/10_SQ2_threshold.py:3227`) |
| estimate-vs-floor sensitivity curve | `NOT FOUND` (table only) |
| in-force snapshot vs annual window comparison | `NOT FOUND` (table only: `03b_counting_unit_A_window_vs_snapshot.csv`) |
| Connecticut harmonisation figure | `NOT FOUND` |
| controlled regime-fit lines at control means | `NOT FOUND` — parked, `docs/sq2_parked_items.md:43`, inputs already written to `threshold_h3_control_means.csv` |
| set-tercile CDFs of ΔCER/ΔCDI/ΔDII | `NOT FOUND` — parked, `docs/sq2_parked_items.md:42` |

### 6.7 Two registry facts the chapter should know

* The **SQ3 equity figures are filed under the group `"sq4"`** (`:769-792`:
  `hbs_equity_decomposition`, `dyn_indicators_by_income_group`, `dyn_income_levels_matrix`,
  `poverty_share_county_map`, `poverty_share_tract_map`, `poverty_share_by_income_tercile`,
  `sq4_h6_*` ×4, `tract_corr_poverty_vs_flood_risk`), while the group `"sq3"` holds the
  **retired** coastal/inland and FL/AZ/IL state figures. The section comment at `:768`
  reads "---------------- SQ3 — equity ------------------", i.e. the comment says SQ3 and
  the group string says `sq4`. Register §9 #9.
* The figure manifest is `output/tables/figures/figures_manifest.json`
  (`FIGURE_MANIFEST_PATH`, `:507`), 55,243 bytes, 2026-08-23 18:10 `[main tree]` — the only
  tracked file under `output/tables/figures/`.

### 6.8 A second figure producer, with no registry

`src/13b_SQ3_figures.py` (593 lines) draws the reconstructed SQ3 figures into
`output/figures/sq3_equity/` through its own one-line saver
(`:88-92`: `p = os.path.join(FIG_DIR, f"{stem}.png")`, `fig.savefig(p, dpi=150,
bbox_inches="tight")`). It has **no `FIGURE_GROUPS`, no `FIGURE_SOURCES` and no manifest
of drawn stems** — the registry, the source contract and the generation ledger that
`13_figures.py` carries do not apply to it. Nine PNGs exist `[main tree]`, all
2026-08-20 09:11 against a producer last committed 2026-08-20 11:40 ->
`IMPLEMENTED, NOT MATERIALISED`:

`h6a_margin_gradients`, `h6b_margin_gradients`, `h7_misclassification_curves`,
`landscape_crs`, `landscape_flood_risk_by_context`, `landscape_presence_map`,
`landscape_protection_gap_hotspot_map`, `landscape_relative_presence_distribution`,
`race_change_extension_r1_r2`.

Its manifest is `output/tables/sq3/sq3_figures_manifest.json`
(`src/13b_SQ3_figures.py:72`), 14,489 bytes, 2026-08-20 09:11.

### 6.9 Retired figure stems

`src/13_figures.py` ends with a hand-maintained map of retired stems and why each was
retired (`:10940-10961`). Relevant to the chapter: `equity_qq_grid`,
`equity_diagnostic_overview`, `equity_scatter_poverty` — "diagnostics of the retired
Section-1.4 specifications"; `equity_coef_forest` — "replaced by the four-margin gradient
plots (13b_SQ3_figures.py: h6a_margin_gradients / h6b_margin_gradients)";
`equity_coef_forest_standardised` — "a standardised forest is comparable across metrics
and interpretable in none of their units". A retired stem "fails loudly instead of
resolving to a figure that shows something else" (`:746-748`).
---

## 7. Reproducibility infrastructure

### 7.1 The clean-tree guard

`core_io.require_clean_working_tree(base_dir, allow_dirty, script_label)`
(`src/core_io.py:313`) refuses to start on a dirty tree, and the reason is written into
the function itself (`:320-324`): "A run whose outputs correspond to no commit cannot
support a reproducibility claim … Printing a warning was not enough — the artefact
outlives the console." It raises a `RuntimeError` naming the commit and the escape
(`:352-358`). With `--allow-dirty` it returns instead, stamping
`reproducibility_status` = "DIRTY working tree, permitted by --allow-dirty: the outputs
correspond to the recorded commit PLUS uncommitted changes and must not be cited as
reproducible from that commit" (`:346-349`).

**Artefact trees covered.** The cleanliness test is deliberately about the *code*:

```
src/core_io.py:289-295 @ 95a3974
    ARTEFACT_TREES = ("output/", "data/")

    def _is_artefact_noise(line: str) -> bool:
        if not line.startswith("?? "):
            return False
        path = line[3:].strip().strip('"').replace("\\", "/")
        return path.startswith(ARTEFACT_TREES)
```

Only **untracked** files under `output/` and `data/` are excused; "a modified or deleted
tracked file still counts wherever it lives, and an untracked file anywhere else (a new
source file, say) still counts" (`:286-288`). The count of excused files is recorded as
`untracked_artefacts_ignored`.

**Call sites:** 32 stage scripts declare and call it (`grep -rln
"require_clean_working_tree" src/`), i.e. every numbered stage `00`-`15` plus `13b`.
Not covered: `10c_SQ2_status_report.py` (read-only report),
`sq2_validate_hansen.py`, `sq2_hls_mc.py`, `sq2_hls_diagnostics.py`,
`sq2_trim_diagnostic.py`, `sq2_eta_diagnostics.py`, `sq2_build_durlauf_johnson.py`,
and everything in `scripts/`.

**Override flags.** Every guarded stage carries the module-level pair
`ALLOW_DIRTY: bool = False` / `FORCE_STALE: bool = False`, "Set from the CLI in
`__main__`; read by `main()`" (e.g. `src/00_nfip_data_load.py:56-57`), exposed as
`--allow-dirty` and `--force`. `docs/decisions_sq2.md:921-940` records a dated author
decision permitting `--allow-dirty` for the duration of one brief, under the condition
that `git diff --quiet -- src/10_SQ2_threshold.py src/10b_SQ2_robustness.py
src/sq2_core.py src/core_*.py` passes first, "so that a canonical artefact is never
produced from uncommitted stage code". `docs/decisions_sq4.md:2095-2100` records the
opposite-signed reason for SQ3: "`--allow-dirty` was necessary because the canonical
outputs are themselves version-controlled … so the tree cannot be clean at the moment of
the run. The manifests therefore record `working_tree_dirty: true` for this run."

### 7.2 Hashing and file identity

`sha256_file(path, chunk=1<<20)` (`src/core_io.py:120`) streams "so the multi-hundred-MB
NFIP parquet does not have to be held in memory". `project_relative` (`:130`) makes every
recorded path repo-relative with forward slashes — "Thesis-facing outputs must never embed
an absolute user path" (`:131-132`).

`tracked_digest(base_dir, pathspec="output/tables")` (`:146`) is THE definition of the
tracked-only artefact baseline. The recipe is in the docstring (`:151-159`) and is
re-executed by a test:

```
src/core_io.py:153-159 @ 95a3974
      1. `git ls-files -s -- <pathspec>` in *base_dir*. Each line is
         "<mode> <blob-sha1> <stage>", then a TAB, then "<path>".
      2. Keep the blob SHA-1 (field 2) and the path; drop mode and stage.
      3. Sort by PATH, bytewise, as Python's sorted() orders str.
      4. Join as "<blob-sha1>", two spaces, "<path>" -- one line each, joined
         by a single newline, with NO trailing newline.
      5. SHA-256 of that text, UTF-8 encoded.
```

It returns a dict, not a bare string, "because a digest that does not say what it counted
cannot be compared against a brief that quotes a file count beside it" (`:170-172`).
`docs/decisions_sq2.md:1119` (author decision 2026-08-24) makes this **the** definition
and voids three historical in-session labels — `b6944434`, `26999d90`, `337f5bb0` — as
"NOT reproducible constants … They are not to be quoted as baselines again." Baselines
under the new definition are recorded there: `d10420fa` on 447 files at anchor `714112f`,
`8b06796a` on 450 after `c8a11f0`.

### 7.3 Provenance recorded per run

`provenance_block(input_paths, base_dir)` (`src/core_io.py:411`) records three things and
is explicit that the third is the honest one (`:414-426`): per-input record
(`file_provenance`, `:388` — repo-relative path, SHA-256, size, mtime), the two
environment files with their digests, and `data/provenance.json` embedded **if present**.
It is not present, so every manifest carries instead:

```
src/core_io.py:445-456 @ 95a3974
            "unrecorded_acquisition_facts": [
                "the OpenFEMA NFIP download date and dataset version (established "
                "by 00_nfip_data_load.py, not written down)",
                "the ACS API call date (established by 04_acs_data_load.py, not "
                "written down)",
                "the Census 2020<->2010 tract relationship file's date and download "
                "source (a manual download)",
            ],
```

Verified present verbatim in `[main tree] output/tables/provenance/acs_data_load_manifest.json`.
This is the mechanism by which the missing access dates of §1.1 are *declared* rather than
silently absent — the code's own words: "a provenance block that is silent about what it
does not know reads as though it knows everything" (`:425-426`).

### 7.4 Sibling loading

`load_sibling(filename, alias, src_dir=None)` (`src/core_io.py:208`) is the single
importlib shim for digit-prefixed stages, because "a module name starting with a digit is
not a valid Python identifier" (`:212-214`). Nine files had grown byte-identical private
copies; they were removed on 2026-08-06 and the eight current callers are named in the
docstring (`:218-220`). The load-time contract is a **requirement on the callee**
(`:234-238`): a stage reached this way must guard its pipeline behind
`if __name__ == "__main__":`. `:240-248` records that this was asserted as a fact before it
was one — importing `13_figures` used to run the whole pipeline — and names the test that
now holds it: `tests/test_figures_import_is_side_effect_free.py`.

### 7.5 Staleness checks and input declaration

`StageInput` (`src/core_io.py:506`) is a frozen dataclass of `path`, `produced_by`,
`depends_on`, `optional`. `validate_inputs` (`:527`) raises a `FileNotFoundError` that
names the producing script — "A `FileNotFoundError` that names the producing script is
actionable; one that names only the missing path sends the reader to grep" (`:511-513`).
`assert_inputs_not_stale` (`:547`) is the mtime rule of §0.7; its docstring names the
concrete failure it was written for (`:558-561`) and returns the stale records so a
`--force` run "records in its manifest exactly what it overrode" (`:566-567`).

### 7.6 Log naming

`Tee` (`src/core_io.py:470`) duplicates stdout into a fixed per-stage path, opened in
**write** mode so a re-run replaces its log: "output/logs/ accumulated four naming
conventions for the same stages precisely because each run was free to invent a new
filename; one fixed path per stage makes 'the log of the last run of stage X' a question
with one answer" (`:477-481`). Each stage declares `LOG_PATH` at module level, all under
`output/logs/`. 32 logs exist `[main tree]`; **`nfip_data_load.log`,
`nfip_quality_check.log` and `nfip_filters_applied.log` are absent**, and
`sq1_national.log` is **0 bytes**.

### 7.7 The shared statistics layer — public API

`src/core_stats.py`, six public objects:

| object | line | what |
|---|---|---|
| `weighted_quantiles(...)` | `:141` | the one weighted-quantile algorithm; midpoint interpolation, stable mergesort; quantile levels in **percent** |
| `B19001_MIDPOINTS` / `B19001_COLS` | `:231` / `:249` | the 16 income-bracket midpoints and their order |
| `national_income_tercile_cuts(fiar_tract_path)` | `:257` | THE canonical income-tercile cut, `lru_cache`d by path |
| `morans_i_block_residuals(values, blocks)` | `:318` | block Moran's I, `(I, E, z, p)` |
| `deflate_to(value, from_year, to_year, cpi_u)` | `:382` | CPI-U restatement; the table is a **parameter**, so the module reads no file |

The import contract is the same as `core_io`'s: pandas and scipy are imported *inside* the
functions that need them (`:296`, `:341-342`), so importing the module reads nothing.

`src/core_geo.py` is the third neutral layer: CT constants and the harmonisation
(`:128-357`), and the vintage-topology classifier (`:389-556`).

### 7.8 Provenance columns written into the output tables

Measured over the **675 CSVs** under `output/tables/` `[main tree]` (header scan,
comment lines skipped):

| column | number of CSVs carrying it |
|---|---|
| `seed` | 24 |
| `counting_unit` | 8 |
| `run_mode` | 5 |
| `valid_for_inference` | 5 |
| `boot_seed` | 3 |
| `seeds` | 2 |
| `target_provenance` | 2 |
| `counting_unit_label`, `seed_data`, `seed_eta` | 1 each |

**There is no commit-hash column in any output table** (no header matched `commit`), and
no `analysis_name` or `source_script` column. The commit is recorded **only in the
manifests**, via `stage_manifest`'s `"git"` block. That is a deliberate division —
`README.md:9-11`: "Every stage that writes an artefact also writes a manifest recording
the commit, the interpreter, the package versions, and the SHA-256 of every input it
read." The consequence for the chapter: a CSV lifted out of the tree carries its seed and
its counting unit but **not** the commit that produced it; the manifest beside it must
travel with it. Given §0.7 (five of nine stage manifests absent), that chain is broken for
stages 00, 03, 03b, 03c and 07.

### 7.9 Test-suite structure

`pytest.ini` sets `testpaths = tests`, `pythonpath = tests`, `addopts = -v --tb=short`,
markers `nfip` / `acs` / `integration`, and one filterwarning
(`ignore::DeprecationWarning:duckdb`). 58 test modules. Structure by purpose:

| kind | modules (examples) |
|---|---|
| guard | `test_no_writes_to_data_or_output.py` (+ the `conftest.py` session hooks), `test_environment_agreement.py`, `test_figures_import_is_side_effect_free.py` |
| single-definition | `test_in_force_single_definition.py`, `test_sq2_method_lock.py`, `test_sq2_stage2_is_quarantined.py` |
| regression / freeze | `test_sq1_regression.py`, `test_sq2_regression.py`, `test_threshold_h3.py`, `test_sq2_tract_inputs_frozen.py`, `test_sq3_equity_result_freeze.py`, `test_regression_counting_unit.py` |
| estimator | `test_threshold.py`, `test_hansen_replication.py`, `test_sq2_existence.py`, `test_sq2_threshold_grid.py`, `test_sq2_nonpar2.py`, `test_sq2_hls*.py`, `test_sq2_iut.py` |
| figure contracts | `test_figure_registry.py`, `test_figure_sources.py`, `test_figure_input_contracts.py`, `test_figure_generation_ledger.py`, `test_figure_provenance.py` |
| provenance | `test_provenance_rollout.py` — asserts which stages declare a manifest; `01`, `02` and `05` deliberately have none, "and that absence is asserted rather than left to be noticed" (`:14-15`) |
| capture / fixtures | `capture_sq1_baseline.py`, `capture_sq2_baseline.py`, `create_test_sample.py` |

### 7.10 The one-command runner

`run_sq1.py` (356 lines) covers the SQ1 chain only —
`03b → 03c → 07 → 09 → 09b → 09c → 09d → 09e`, with `--income-basis` passed through,
skipping a stage whose outputs are newer than its inputs unless `--force`, stopping at the
first non-zero exit (`docs/decisions_sq1.md:220-224`). **There is no equivalent runner for
SQ2 or SQ3**: `grep` finds no `run_sq2.py` / `run_sq3.py`, and
`docs/sq2_parked_items.md:48` records that stages 10 and 10b "cannot run back-to-back
under the clean-tree guard because 10's manifest rewrite dirties the tree", parked as a
refactoring item.
---

## 8. Status classification

### 8.1 How the timestamp rule behaves in this repository, before the table

§5.7 defines `IMPLEMENTED + MATERIALISED` as "artefact timestamp ≥ last commit touching
the producing script". Applied mechanically here it marks most artefacts stale, for a
reason that is structural rather than substantive: the author's workflow is **run, then
commit the code and the artefact together**, so an artefact is routinely 30 minutes to
3 hours older than the commit that carries it. `docs/decisions_sq4.md:2095-2100` states
this in the author's own words for SQ3.

The labels below are therefore applied **exactly as §5.7 defines them**, with an extra
column separating the two cases so the chapter is not misled:

* **run-then-commit** — the artefact predates the commit by hours, on the same day, and
  the intervening commits do not change what the stage computes;
* **superseded** — the artefact predates the producing script by days, or the producing
  script changed something the artefact's own contents contradict.

### 8.2 The classification

| item | label | class | evidence |
|---|---|---|---|
| Raw NFIP extract, ACS raw tables, NRI CSV, both Census relationship files | `IMPLEMENTED + MATERIALISED` | — | present, digests recorded in manifests (§1.1) |
| `data/reference/cpi_u_reference.csv`, `acs_income_reference.csv`, `dur_john_python.csv` | `IMPLEMENTED + MATERIALISED` | — | tracked, with source and retrieval date in the file |
| **`config.py`** | `IMPLEMENTED, NOT MATERIALISED` **for reproduction from the anchor** | — | present on the author's machine, **untracked**; the anchor tree cannot resolve `IN_FORCE_MODE`, `MIN_POLICIES_PER_TRACT`, `YEARS` or `OCCUPANCY_TYPE` without it (§9 #1) |
| `data/provenance.json` | `PREREGISTERED, NOT IMPLEMENTED` | — | absent; declared in `core_io.PROVENANCE_FILE`; `docs/decisions_sq1.md:176` records it as "absent — not created"; `docs/sq2_parked_items.md:27` parks it as "Stage-00 provenance mandatory" |
| Stage 00 / 03 attrition record | `IMPLEMENTED, NOT MATERIALISED` | — | code prints it; no log and no manifest exist |
| `output/tables/provenance/` manifests for 00, 03, 03b, 03c, 07 | `IMPLEMENTED, NOT MATERIALISED` | — | declared in code, absent on disk (§0.7) |
| `acs_data_load_manifest.json`, `acs_filters_applied_manifest.json`, `acs_race_load_manifest.json`, `nfip_long_run_policy_count_manifest.json` | `IMPLEMENTED + MATERIALISED` | — | 2026-08-20 09:41 UTC ≥ producer 2026-08-20 09:40 UTC |
| SQ1 primary tables (`sq1/primary/*.csv`) | `IMPLEMENTED, NOT MATERIALISED` | run-then-commit | 2026-08-09 07:18 UTC vs `09_SQ1_national.py` 2026-08-09 07:52 UTC (34 min) |
| SQ1 robustness tables (`sq1/robustness/*.csv`, 10 files) | `IMPLEMENTED, NOT MATERIALISED` | **superseded** | 2026-08-09 14:11 UTC vs `09b_SQ1_robustness.py` 2026-08-14 10:25 UTC (5 days) |
| SQ1 appendix (`sq1/appendix/*.csv`) | `IMPLEMENTED + MATERIALISED` | — | 2026-08-17 09:38 UTC ≥ `09d` 2026-08-06 07:33 UTC |
| SQ1 income-basis diagnostic (`09e_income_basis_comparison.csv`) | `IMPLEMENTED, NOT MATERIALISED` | **superseded** | 2026-07-28 12:48 UTC vs `09e` 2026-08-06 08:08 UTC (9 days) |
| `output/tables/sq1_B25119/` (25 files) | `IMPLEMENTED, NOT MATERIALISED` | **superseded** | 2026-07-28 vs `09b` 2026-08-14 |
| SQ1 response link (`sq1/response/*`) | `IMPLEMENTED, NOT MATERIALISED` | run-then-commit | 2026-08-17 09:38 UTC vs `09c` 2026-08-17 10:08 UTC (30 min) |
| `threshold_h3_summary.csv`, `threshold_h3_hls_set.csv`, `threshold_h3_hls_grid.csv`, `threshold_h3_hbs.csv`, `threshold_h3_candidate_comparison.csv`, `threshold_h3_poverty_missing_profile.csv` | `IMPLEMENTED, NOT MATERIALISED` | run-then-commit **across one day** | 2026-08-23 10:06-10:18 UTC vs `10_SQ2_threshold.py` 2026-08-24 13:52 UTC. The two intervening commits, `59add44` ("Tranche A: compress the script-10 banner 235 -> 40 lines") and `c982bc5` ("Tranche B: name the consumers of the two retained-but-non-primary objects"), are **documentation-only**: `git show --stat` gives 267 changed lines in `10_SQ2_threshold.py` for A (231 deletions of banner text) and 9 added lines for B, plus 15 comment lines in `sq2_hls.py`. No estimator, constant or column changed |
| `threshold_h3_robustness.csv`, `threshold_h3_hls_set_b999.csv`, `threshold_h2_year_change.csv` | `IMPLEMENTED + MATERIALISED` | — | 2026-08-23 11:38-11:41 UTC ≥ `10b` 2026-08-23 11:31 UTC |
| `threshold_h3_slopes_summary.csv`, `threshold_h3_slopes_over_set.parquet`, `threshold_h3_second_threshold.csv` | `IMPLEMENTED + MATERIALISED` | — | 2026-08-24 11:37-11:40 UTC ≥ `10e` 2026-08-24 08:13 UTC |
| `threshold_h3_regime_coefficients.csv`, `threshold_h3_control_means.csv` | `IMPLEMENTED, NOT MATERIALISED` | run-then-commit | 2026-08-21 06:02 UTC vs `10d` 2026-08-21 06:17 UTC (15 min) |
| `sq2_indicators_manifest.json` and the `dyn_*` intermediates | `IMPLEMENTED, NOT MATERIALISED` | **superseded** | 2026-08-09 15:53 UTC vs `10_SQ2_indicators.py` 2026-08-17 07:36 UTC (8 days) |
| `sq2_collinearity_by_regime.csv` | `OBSOLETE` | — | 2026-08-07; the diagnostic "existed only to defend" the with-controls variants, removed with them (`docs/decisions_sq2.md:690-692`) |
| `sq2_weighted_quantile_implementations.csv` | `OBSOLETE` | — | 2026-07-29; it compared `policy_weighted_quantiles` against `core_stats.weighted_quantiles`, and the former was deleted |
| SQ3 canonical tree (`output/tables/sq3/**`, 107 files) | `IMPLEMENTED, NOT MATERIALISED` | run-then-commit | 2026-08-19 16:41 - 2026-08-20 07:11 UTC vs the SQ3 sources 2026-08-20 09:40 UTC |
| SQ3 `sq3_equity_manifest.json` | `IMPLEMENTED, NOT MATERIALISED` | run-then-commit | 2026-08-20 07:10 UTC vs producer 2026-08-20 09:40 UTC |
| `output/tables/sq4/diagnostics/` (196 files) | `IMPLEMENTED, NOT CONSUMED` | — | the pre-approval SQ4 diagnostics; no current stage reads them; `docs/sq2_parked_items.md:36` parks the directory name as stale |
| `output/tables/nri/nri_manifest.json` | `IMPLEMENTED, NOT MATERIALISED` | **superseded** | 2026-08-02 14:33 UTC vs `08_NRI.py` 2026-08-14 10:25 UTC (12 days) |
| `output/tables/validation/hansen_replication.csv` (+ manifest) | `OBSOLETE` | — | 2026-07-29; `docs/sq2_parked_items.md:52` records it as stale relative to `src` |
| `output/tables/diagnostics/hansen_validation/hansen_validation.csv` | `IMPLEMENTED + MATERIALISED` | — | 2026-08-24 12:57:39 UTC ≥ producer 2026-08-24 12:57:28 UTC |
| `sq2_hls_mc_coverage.csv` (+ manifest) | `IMPLEMENTED + MATERIALISED` | — | 2026-08-21 23:16 UTC ≥ `sq2_hls_mc.py` 2026-08-21 20:31 UTC |
| `e7/e8/e9_*.csv` | `IMPLEMENTED, NOT MATERIALISED` + `NOT VERIFIED (transcribed values)` | **superseded** | 2026-08-22 20:53 UTC vs `sq2_hls_diagnostics.py` 2026-08-23 06:58 UTC; values transcribed from a console run (`docs/decisions_sq2.md:1112`) |
| `sq2_hls_mandatory_points.csv` | `IMPLEMENTED, NOT MATERIALISED` | run-then-commit | 2026-08-21 13:02 UTC vs `sq2_hls.py` 2026-08-24 13:52 UTC (comment-only commits, as above) |
| `sq2_trim_local_minima.csv`, `sq2_trim_sensitivity.csv`, the three `sq2_trim_sse_profile_*.parquet` | `IMPLEMENTED, NOT MATERIALISED` | run-then-commit (+14 h) | 2026-08-20 20:05 UTC vs producer 2026-08-21 07:49 UTC |
| `sq2_eta_bandwidth_{CER,CDI,DII}.csv` | `IMPLEMENTED, NOT MATERIALISED` | **superseded** (+27 h) | 2026-08-20 07:04 UTC vs producer 2026-08-21 07:49 UTC |
| `sq2_residual_dependence.csv` | `IMPLEMENTED, NOT MATERIALISED` | **superseded** | 2026-08-10 13:16 UTC vs producer 2026-08-21 07:49 UTC; and its `tau_hat` values are pre-D-B (§5.7) |
| `03b_counting_unit_*.csv` (6), `03c_*.csv` (2) | `IMPLEMENTED, NOT MATERIALISED` | **superseded** | 2026-07-28 12:42 UTC vs `03b` 2026-08-06 13:12 UTC |
| `output/tables/casestudies/` (18 files) | `STATUS TO BE CLARIFIED WITH AUTHOR` | run-then-commit | 2026-08-17 06:48 UTC vs `14_casestudies.py` 2026-08-17 10:08 UTC. `README.md:5` calls the FL/AZ/IL contrast "appendix case studies"; the brief §2.3 excludes state case-study framing from this report, so the role is recorded and not interpreted |
| `output/tables/nfip_long_run/` (10 files) | `IMPLEMENTED, NOT MATERIALISED` | run-then-commit | 2026-08-19 07:56 UTC vs `15_` 2026-08-20 09:40 UTC |
| Every PNG under `output/figures/` (183 files) | `IMPLEMENTED, NOT MATERIALISED` | run-then-commit | §6 opening note |
| `scripts/check_firststreet_bucket.py` | `STATUS TO BE CLARIFIED WITH AUTHOR` | — | 18 lines, no docstring, no reader, no artefact |
| `scripts/sq4_d1_spatial_inference.py` | `IMPLEMENTED, NOT MATERIALISED` | — | imports `sklearn`, which is not installed and not pinned; the model it diagnoses (`log_owner_occ`, B25003) was replaced by `log_owner_occ_sfh` in the 2026-08-19 reconstruction |
| `scripts/equity_2022_audit/` (22 modules) | `IMPLEMENTED, NOT CONSUMED` | — | a self-contained audit; `output/tables/diagnostics/equity_2022_extension_audit/` exists; nothing in `src/` imports it |
| `config.FIAR_PERCENTILES`, `FIAR_P50/P75/P90/P95` | `OBSOLETE` | — | no consumer; the producer named in the comment (`07_fiar.py`) does not exist; the output named (`fiar_national_percentiles.csv`) is asserted absent by `tests/test_sq1_core.py:992` |
| `10_SQ2_threshold.holm_correction` | `IMPLEMENTED, NOT CONSUMED` | — | deliberately retained and uncalled, twice reconfirmed (`docs/decisions_sq2.md:845-847`, `:1124`) |
| `10_SQ2_threshold.cluster_robust_vcov` | `IMPLEMENTED, NOT CONSUMED` | — | "NO CALLER IN THE PRIMARY H3 PATH" (`src/10_SQ2_threshold.py:874`) |
| `sq2_hls.cv_bandwidth` | `OBSOLETE` (retained-superseded) | — | "retained in `src/sq2_hls.py`, marked superseded 2026-08-21, and is not called by the production path" (`docs/sq2_hls_grid_bootstrap_algorithm.md:77`) |
| `11_SQ3_statecomparison.py`, `11_SQ3_coastal_inland.py`, `12_SQ4_equity.py`, `12b_SQ4_robustness.py`, `12c_SQ4_appendix_fiar_decomposition.py`, `11d_SQ3_h9_crs_equity.py`, `07_fiar.py`, `scripts/make_b25119_edition.py`, `scripts/capture_environment.py` | `OBSOLETE` | — | all named in `docs/` and none exists at the anchor (`git ls-files`) |
| H4, H5 | `OBSOLETE` | — | `docs/decisions_sq3.md:3-10` retirement banner |
| H7 preregistered confirmatory test | `DEVIATION (decision dated 2026-08-19)` | — | §4.7 |
| H7b distance-bin table and its regression companion | `PREREGISTERED, NOT IMPLEMENTED` | — | §4.7 |
| SQ2 "penetration floor" variant | `PREREGISTERED, NOT IMPLEMENTED` | — | `src/10c_SQ2_status_report.py:396-397, :500` |
| GFIP / deductible-code-H check on CER | `PREREGISTERED, NOT IMPLEMENTED` | — | `docs/sq2_parked_items.md:54`: "OPEN SUBSTANCE, NO CODE SITE" |
| `docs/provenance_inventory.md` | `OBSOLETE` | — | its whole §4.1 table describes `11_SQ3_coastal_inland`, `11_SQ3_statecomparison`, `12_SQ4_equity`, `12b` and manifest paths under `data/processed/`, none of which exist at the anchor |
| `docs/sq3_baseline_hashes.md`, `docs/decisions_sq3.md` | `OBSOLETE` (banner-marked) | — | both carry a "RETIRED — 2026-08-14" banner in the file |
| `docs/sq3_results_manifest.md` | `OBSOLETE` | — | frozen 2026-08-14; every output path it names (`primary/`, `robustness/`, `descriptive/`) was replaced by the 2026-08-19 reconstruction's tree (`landscape/`, `h6a_levels/`, `h6b_changes/`, `race/`, `h7_measurement/`, `crs/`, `synthesis/`) |
| `docs/FINAL_ANALYSIS_READINESS_DIAGNOSTIC.md` (1,025 lines) | `OBSOLETE` | — | its own header dates it: "**HEAD:** `a0b5c82` · **Audit date:** 2026-08-10" (`:4`). Every decision from D-A onward, the whole HLS work and the SQ3 reconstruction postdate it; it is cited from many script docstrings, so a reader can reach it from current code |
| `archive/2026-07-24_threshold_h4/` | `OBSOLETE` | — | an explicit archive with its own README |
---

## 9. Inconsistency register

Reported, not resolved. The thirteen mandatory checks are numbered 1-13 in the brief's
order and each is answered even where the outcome is "consistent"; items 14 onward are
additional findings.

### 9.1 The thirteen mandatory checks

| # | Item | Layer 1 says (cite) | Layer 2 says (cite) | Type | Affected chapter section |
|---|---|---|---|---|---|
| **1** | **FIAR: number of definitions; primary per SQ; agreement across layers** | **code**: two assignment sites, both in `src/sq1_core.py:770-771`; `FIAR_DEF_CBO = "FIAR_median"`, `FIAR_DEF_MEAN = "FIAR_mean"` (`:464-466`) | **docs**: `docs/preregistration_sq1.md:145-147` fixes B19013 as the denominator; **artefact**: `project_fiar_definition = FIAR_median`, `project_fiar_formula = "FIAR_median = tract median premium / tract median household income"`; SQ2 `fiar_definition = CBO` on all 12 rows | **CONSISTENT** — one definition, one primary column, an explicitly appendix-only mean alias | §3 |
| **2** | **Admissibility constants in the threshold estimator: code vs the latest dated decision** | **code**: `MIN_REGIME_FRAC = 0.05` (`src/10_SQ2_threshold.py:102`), `TRIM_FRACTION` deleted (`:92-93`), `GRID_MAX_POINTS = None` (`:119`) | **docs**: D-B, `docs/decisions_sq2.md:881-882` — "`TRIM_FRACTION` is deleted. `MIN_REGIME_FRAC` goes **0.10 → 0.05** and becomes the *only* admissibility rule"; **artefact**: `admissibility_rule` column reproduces the constant verbatim | **CONSISTENT** | §5 |
| **3** | **Multiple-testing corrections: defined vs invoked vs latest decision** | **code**: five Holm implementations (§4.3); `holm_correction` has **no live invocation** | **docs**: D-A, `docs/decisions_sq2.md:819-847` — no correction anywhere in SQ2, `holm_correction` "retained, unit-tested and deliberately uncalled"; `src/sq3_equity_core.py:198-201` declares the two SQ3 families of four | **CONSISTENT in SQ2 and SQ3**; **INCONSISTENT in one figure** — `src/13_figures.py:6876` still reads the removed column `slope_p_one_sided_holm` (see #10) | §4, §6 |
| **4** | **Bandwidth: formula per function vs the description in docs** | **code**: `rot_bandwidth` returns `c * 2.344 * s_q * n**(-1/5)` with `ROT_C = 1.0` (`src/sq2_hls.py:315, :75`); `hansen_kernel_eta_hat_sq` reproduces `thr_est.R`'s two bandwidth lines literally (`src/10_SQ2_threshold.py:1260, :1272-1277`) | **docs**: `docs/sq2_hls_grid_bootstrap_algorithm.md:77` — the CV rule "is withdrawn … Replacement: a = c · 2.344 s_q n^(-1/5) with c = 1"; `:73` still carries the superseded CV **DEVIATION** paragraph above it | **CONSISTENT in substance; the doc keeps the superseded paragraph by design** (the file is append-only and marks supersession in place) | §5 |
| **5** | **Nuisance-scale estimator: primary choice in code vs any statement in docs about its validity** | **code**: `ETA_NONPAR_PRIMARY = ETA_NONPAR_QUADRATIC = 1` (`src/10_SQ2_threshold.py:190`) | **docs**: D7 `docs/decisions_sq2.md:607` sets **`nonpar=2` primary**; D8.1 `:708, :714-721` **supersedes D7 on Stage 2b only** and makes `nonpar=1` primary | **CONSISTENT with the later decision.** A reader who stops at D7 gets the opposite answer; D8's header says "Supersedes D7 on Stage 2b only" | §5 |
| **6** | **In-force predicate: single definition vs residual alternative logic** | **code**: one definition, `src/07_acs_nfip_match.py:608`; one checked wrapper, `src/sq2_core.py:147`; `tests/test_in_force_single_definition.py` passed in this run | **docs**: `docs/decisions_sq1.md:331-354` records the six historical sites and their repair | **CONSISTENT.** One caveat for the chapter, not an inconsistency: stage 00's pre-filter (`src/00_nfip_data_load.py:156-162`) uses the **annual window** as a superset filter, so the phrase "in force" carries two meanings at two stages | §2 |
| **7** | **NRI: definitions vs readers** | **code**: one definition, `src/08_NRI.py:133-137`; readers = `11`, `11b`, `11c`, `13`, `14`, `14b` | **code, second file**: `src/sq3_equity_core.py:133` declares `NRI_VERSION = "NRI v1.20.0"`, `:134` restates the definition string, `:135` the label. `src/08_NRI.py` — the owner — has **no version constant** | **INCONSISTENT (locational).** The dataset's *edition* is declared by a consumer, not by the module that reads the file. The formula agrees in both places | §1, §3 |
| **8** | **Script filenames in docs/decisions vs actual filenames on disk** | **docs** name: `11_SQ3_statecomparison.py`, `11_SQ3_coastal_inland.py`, `12_SQ4_equity.py`, `12b_SQ4_robustness.py`, `12c_SQ4_appendix_fiar_decomposition.py`, `11d_SQ3_h9_crs_equity.py`, `07_fiar.py`, `scripts/make_b25119_edition.py`, `scripts/capture_environment.py`, `09_SQ1_B19013.py`, `09b_SQ1_robustness_B19013.py` | **code**: `git ls-files` returns **none** of them | **INCONSISTENT, and mostly self-declared.** `docs/preregistration_sq1.md:37-41` flags its own two stale names; `docs/decisions_sq4.md:2130-2136` gives the 12→11 rename table; `docs/decisions_sq3.md:3-13` banners the retirement. **`docs/provenance_inventory.md:22-29` is NOT self-declared** — its whole §4.1 table describes files that no longer exist, and it also names manifest paths under `data/processed/` that moved to `output/tables/sq2/` (`docs/sq2_parked_items.md:69-71` corrects one of them) | §2, §4 |
| **9** | **SQ numbering in file names and docs vs the three-SQ structure** | **docs/artefacts** carry `sq4`: `docs/decisions_sq4.md`, `docs/preregistration_sq4.md`, `output/tables/sq4/diagnostics/` (196 files), `scripts/sq4_*.py` (11 files), figure group `"sq4"` for 12 stems (`src/13_figures.py:769-792`), figure stems `sq4_h6_*` | **docs**: `docs/decisions_sq4.md:2122-2150` — the rename is "**structural only**", "No statistical change", and the SQ4 names are kept deliberately because "frozen provenance strings name them" | **INCONSISTENT BY DESIGN, and documented.** One place is *not* covered by that rationale: `src/13_figures.py:768` has the section comment "SQ3 — equity" immediately above entries whose group string is `"sq4"`, so the registry and its own comment disagree. `docs/sq2_parked_items.md:36` parks "`output/tables/sq4/` folder name is stale — no SQ4 exists" | all sections |
| **10** | **Figure stem labels vs figure content** | **code**: `src/13_figures.py:6703-6709` says "This project's primary interval is the county-block bootstrap"; `:6876-6877` reads `slope_p_one_sided_holm` and labels it "(one-sided, Holm)"; `:81` says the waterfall runs "(74k/73k) down to the final analysis sample (40k)" | **docs/artefact**: the county-block bootstrap for tau was deleted at D4 (`docs/decisions_sq2.md:445-451`); `slope_p_one_sided_holm` was removed from the artefact at D-A (`:836-838`) and is **absent** from `threshold_h3_summary.csv`; the realised waterfall is 71,338 / 68,239 → 25,505 / 25,486 | **INCONSISTENT, three instances.** The Holm read is `.get(..., nan)`, so the figure prints `Holm p = nan` rather than failing. `src/10c_SQ2_status_report.py:422-444` (`DRIFT_CHECKS`) is the project's own machinery for exactly this class and does not currently scan `13_figures.py` | §6 |
| **11** | **Minimum-policy floors: values per SQ vs docs** | **code**: 10 (`config.py:106`) for the SQ1 universe and SQ2 CDI/DII both-years; CER exempt (`src/10_SQ2_threshold.py:3126-3127`); 25 in ROB3 only; SQ3 primary `"none"` (`src/sq3_levels_core.py:305`), ≥ 5 in SQ3 R5 | **docs**: `docs/preregistration_sq1.md:185-189` — the floor table (10 primary / 25 sensitivity / 10-25-50 diagnostic); `docs/preregistration_sq2.md:162-166` — CDI/DII both years, CER exempt; `docs/decisions_sq4.md:2020-2021` — "≥ 5 is now the single targeted small-denominator sensitivity", `CCS_FLOORS` and `CCP_FLOORS` both `(5,)` | **CONSISTENT.** Two gaps, both flagged elsewhere: the figure docstring's "(40k)" (#10), and the never-implemented penetration floor (§8) | §2 |
| **12** | **Any credential file: presence/absence and whether it is tracked** | `config.py` exists on the author's machine and carries `CENSUS_API_KEY` at line 18 | `git ls-files config.py` -> empty; `.gitignore:2` — "# Personal config with local paths and API key — never commit" then `config.py` | **CONSISTENT AND CORRECT.** No key is printed in this report. `.claude/settings.local.json` was read and contains permissions only | — |
| **13** | **Preregistration documents: every empty or undated sign-off field** | see the table in §4.7 | — | **Findings:** (a) no preregistration document contains a field named "signature"/"signed"/"sign-off" — the instruments are dated `Written`/`Status` headers and first-person affirmations (A8.2, A8.3); (b) `docs/preregistration_sq2.md:21-22` carries an **undated, stale status field**: index rows 2 and 3 read "preregistered, NOT yet implemented" while both are implemented; (c) `docs/preregistration_sq4.md:48` asserts "**Nothing is open**", which is true of 2026-07-31 and false of the 2026-08-19 reconstruction; (d) three `REQUIRES_AUTHOR_DECISION` items — `H6A_HOUSING_CONTROL`, `RACE_PROMOTION`, `DED_CONVENTION_GAP` (`output/tables/diagnostics/equity_reconstruction/03_migration_plan.md:129-132`) — carry **no dated resolution anywhere in the tree** | §4 |

### 9.2 Additional findings

| # | Item | Layer 1 says (cite) | Layer 2 says (cite) | Type | Affected chapter section |
|---|---|---|---|---|---|
| 14 | The spatial-dependence artefact is numerically pre-D-B | **artefact**: `sq2_residual_dependence.csv` carries `tau_hat` 0.01008380 (CDI) and 0.00826592 (DII) | **artefact**: `threshold_h3_summary.csv` carries 0.018955 / 0.012859 (CDI) and 0.018654 / 0.008397 (DII) | **INCONSISTENT.** The Moran figures quoted in `docs/decisions_sq2.md:617-618` are from the older fit; the commit message of `950cdb0` gives a newer DII value (0.0240) from the thesis-primary cell | §5 |
| 15 | `config.py` is the single point of failure for reproduction from the anchor | **code**: **34** tracked modules import `config`; the union of names they import is 11: `CENSUS_API_KEY, EXCLUDE_CANCELLED_AT_SNAPSHOT, IN_FORCE_MODE, IN_FORCE_SNAPSHOT_MONTH_DAY, MIN_POLICIES_PER_TRACT, NFIP_PATH, OCCUPANCY_TYPE, OUTPUT_FIGURES_DIR, PROCESSED_DATA_DIR, RAW_DATA_DIR, YEARS` | **code**: `config_template.py` (tracked) defines 8 names: `BASE_DIR, CENSUS_API_KEY, NFIP_PATH, PROCESSED_DATA_DIR, RAW_DATA_DIR, STATE_CODE, TEST_MODE, YEARS`. **Six imported names are absent from the template**: `EXCLUDE_CANCELLED_AT_SNAPSHOT, IN_FORCE_MODE, IN_FORCE_SNAPSHOT_MONTH_DAY, MIN_POLICIES_PER_TRACT, OCCUPANCY_TYPE, OUTPUT_FIGURES_DIR` — i.e. every counting-unit constant, the minimum-policy floor and the occupancy filter | **INCONSISTENT.** A reader who follows `config_template.py:1-7` ("Copy this file and rename the copy to config.py") produces a config that will not run the pipeline | §2, §7 |
| 16 | `config.py:27` points at a path that does not exist | **code**: `NFIP_PATH = r"C:\Users\User\OneDrive - …\FimaNfipPoliciesV2.parquet"` | **code**: `src/15_nfip_long_run_policy_count.py:31-34` — "The local extract's path is resolved HERE rather than from `config.NFIP_PATH`, which points at a directory that does not exist on this machine" | **INCONSISTENT, self-declared.** Stage 00 would fail on the recorded path | §1, §2 |
| 17 | `README.md` describes the environment files as left un-regenerated | **docs**: `README.md:42-44` — "The files themselves were left as they are — overwriting them from the wrong environment is what caused the problem" | **code/git**: `environment.yml:158` pins `python=3.12.13`; `git log -1` on both files gives `90dafeb`, 2026-07-28, "build: pin the environment from the author's interpreter (Python 3.12.13, conda-forge)" | **INCONSISTENT.** The files *were* regenerated correctly; the README paragraph describes the state before that commit | §7 |
| 18 | `environment.yml` does not pin two packages the tracked code imports | **code**: `scripts/check_firststreet_bucket.py:1-2` imports `boto3`/`botocore`; `scripts/sq4_d1_spatial_inference.py:67` imports `sklearn` | **docs/env**: `environment.yml` pins neither; `scikit-learn` is **not installed** in the canonical environment | **INCONSISTENT.** One script is unrunnable, one runs on an unpinned package | §7 |
| 19 | Five of nine declared stage manifests do not exist | **code**: `OUT_MANIFEST` declared in `00`, `03`, `03b`, `03c`, `07` | **artefact**: `output/tables/provenance/` holds four files, none of them those five | **INCONSISTENT.** The commit-to-artefact chain is broken for the two stages that build the analysis sample | §2, §7 |
| 20 | Three stage logs do not exist and one is empty | **code**: `LOG_PATH` declared in `00`, `02`, `03` | **artefact**: `output/logs/` has no `nfip_data_load.log`, `nfip_quality_check.log`, `nfip_filters_applied.log`; `sq1_national.log` is 0 bytes | **INCONSISTENT.** The 26-filter attrition table has no artefact anywhere | §2 |
| 21 | `B19001_MIDPOINTS` has a second copy | **code**: `src/core_stats.py:231` is the canonical dict; `:225-229` records "whether `09_SQ1_national.py`'s copy goes" as a `TODO(author decision)`, noting the two are "NUMERICALLY IDENTICAL — 16 keys, no differing value" | **docs**: `docs/decisions_sq2.md:64` lists it as open after package B | **INCONSISTENT (duplication), measured harmless, open by decision** | §3 |
| 22 | `docs/sq3_results_manifest.md` names an output tree that no longer exists | **docs**: it lists `03_d1_part1_presence_logit_2024.csv`, `primary/`, `robustness/`, `descriptive/` and headline values (−3.783 pp, −17.84 %, −$18,791, −3.678 pp, +$38.82, +$86.97) | **artefact**: `output/tables/sq3/` holds `landscape/ h6a_levels/ h6b_changes/ crs/ race/ h7_measurement/ synthesis/ appendix/ diagnostics/`; the realised H6a values in `output/logs/sq3_equity.log:44-53` are −3.781 pp, −$19,360.32, −3.954 pp, +$95.925 | **INCONSISTENT.** Both the file names and four of the six headline numbers changed at the 2026-08-19 reconstruction; the manifest was not reissued | §4 |
| 23 | Two SQ2 decision records disagree with each other on Stage 2b's primary status, by design | **docs**: D7 (`:589`) "nonpar=2 primary"; D8 (`:706`) "Supersedes D7 on Stage 2b only … `nonpar=1` is PRIMARY"; the module banner (`src/10_SQ2_threshold.py:14-18`) then records that Stage 2b **itself** was superseded as primary by the HLS set on 2026-08-22 | — | **CHAIN OF THREE SUPERSESSIONS.** Correctly recorded, but a reader must follow all three to arrive at the current primary (HLS grid bootstrap, with the Hansen LR set as a comparison layer) | §5 |
| 24 | `docs/FINAL_ANALYSIS_READINESS_DIAGNOSTIC.md` predates the current specification | **docs**: header "**HEAD:** `a0b5c82` · **Audit date:** 2026-08-10" | **code/docs**: D-A, D-B, D-C..D-F (all 2026-08-20), the HLS briefs (2026-08-21..23), the SQ3 reconstruction (2026-08-19/20) and the Hansen validation (2026-08-24) all postdate it | **STALE, dated.** It is cited from many script docstrings, so a reader may reach it from current code | all sections |
| 25 | The tests' own count of pre-existing failures is not the count this run produced | **docs**: `docs/sq2_parked_items.md:37` — "41 pre-existing suite failures … 33 are `test_sq1_regression` ledger, 5 `test_sq1_appendix` …" | **measured**: 77 failed / 2,001 passed / 465 skipped in a **fresh worktree without `data/` or `output/figures/`** | **NOT COMPARABLE.** Neither figure is wrong; they measure different trees. `docs/decisions_sq2.md:1120` already establishes the reporting rule that made a third figure (102) void | §7 |
---

## 10. Open questions for the author

Each question states what cannot be written without an answer, and lists the candidate
answers that exist in the tree, with citations. No recommendation is offered.

**Q1. What are the record counts at each of the 26 stage-03 filters?**

*Why the chapter cannot be written without it.* §2 of Data & Methods is an attrition
narrative from raw records to the estimation sample. The chain is fully evidenced from the
in-force tract universe onward (§2.2b-e), but the **first two links have no artefact at
all**: `output/logs/nfip_data_load.log` and `output/logs/nfip_filters_applied.log` do not
exist, and neither does `nfip_data_load_manifest.json` or
`nfip_filters_applied_manifest.json`.

*Candidates in the tree.*
(a) The module docstrings: "71,194,889 records" raw and "~9.3M" after the pre-filter
(`src/00_nfip_data_load.py:4-5`), "~9.3M records" and per-filter findings in
`src/03_nfip_filters_applied.py:4, :18-43` ("14 entries with policyEffectiveDate before
2022", "113 policies with duration > 366 days", "32,633 records with no census tract",
"35 missing entries", "2 negative and 1 zero policyCost", "94 entries exceed …", "113
entries" for code H, "318 of 321 null ratedFloodZone", "49 entries", "28 entries").
Those are comments, not measurements of the current file.
(b) One measurement of the *output*: `src/sq2_core.py:234` — "0 of 7,696,049 rows in the
file", measured 2026-07-29.
(c) A re-run of `00` and `03`, which this diagnostic did not perform.

**Q2. Which decision fixes `data/provenance.json` and the acquisition dates, and when?**

*Why.* Every dataset entry in §1 carries `Access date: NOT FOUND`. The code names the gap
in every manifest, so the chapter can state it honestly — but a Data Sources section that
cannot date its own downloads is a section with a stated hole in it.

*Candidates.* (a) `docs/decisions_sq1.md:206-212` (D9) — recorded as out of scope for the
SQ1 pass; (b) `docs/sq2_parked_items.md:27` — "Stage-00 provenance mandatory for every raw
extract: pull timestamp UTC, publisher `lastDataSetRefresh`, sha256, endpoint, filter",
target brief "stage-00 re-pull brief"; (c) `docs/sq2_parked_items.md:28` — a v2 re-pull
before the 2026-10-15 deprecation of OpenFEMA v2. None is scheduled.

**Q3. Where should the 2026-08-19 SQ3 overrides live — in `docs/`, or in an artefact directory?**

*Why.* §4 must state, per hypothesis, what was preregistered and what was run. For SQ3 the
overriding instrument is
`output/tables/diagnostics/equity_reconstruction/03_migration_plan.md` and
`.../equity_result_freeze_report.md`, i.e. **artefacts, not documents**. They are tracked,
so they are citable — but `docs/decisions_sq4.md` ends on 2026-08-14 and
`docs/preregistration_sq4.md` ends on 2026-08-13, so a reader following the documented
decision trail never reaches the reconstruction.

*Candidates.* (a) leave as is and cite the artefact paths;
(b) append the overrides to `docs/decisions_sq4.md`, which is append-only by its own rule
(`:15-16`); (c) open a new dated `docs/` entry. `03_migration_plan.md:42-46` states the
requirement the answer has to satisfy: "each is a reversal of an author decision that is
still on file, and the record must not read as if the earlier decision never happened".

**Q4. Is H7 confirmatory or descriptive in the thesis?**

*Why.* `docs/preregistration_sq4.md:203-221` declares H7a as "the only confirmatory test in
SQ4", one-sided at alpha 0.05 with a county-cluster bootstrap and a Holm family of size 1.
The code declares the opposite: `INFERENCE = "NONE"`, `MULTIPLICITY_FAMILY = "NONE"`,
`VERDICT = "NOT ISSUED"` (`src/sq3_h7_core.py:134-137`). §4 of the chapter cannot state
SQ3's confirmatory structure until one of the two is named as current.

*Candidates.* (a) The preregistered version, with the tau*-CI sensitivity rows 0.62 % and
1.48 %; (b) the frozen version — the 0.5-5 % grid, U/O/MR/D, assumption-free interpolation
bounds, B25118 primary and B19001 sensitivity, no verdict
(`src/11_SQ3_equity.py:83-91`; `equity_result_freeze_report.md` §4). The evidentiary basis
for (b) is recorded at `03_migration_plan.md:93-96`: "at the current reference the net
delta is **−0.00093** while **U = 0.1564** and **O = 0.1573**, i.e. the confirmatory
statistic was 1/337th of the disagreement it is the net of, and the *sign* of H − T changes
between 0.5 % and 2 %."

**Q5. Which spatial-dependence numbers does the Methods chapter quote?**

*Why.* §5's limitation paragraph is written out verbatim in
`docs/decisions_sq2.md:634-638` and quotes Moran's I = +0.187994 (CER), +0.062689 (CDI),
+0.020745 (DII). Those come from `sq2_residual_dependence.csv`, whose `tau_hat` values are
pre-D-B (§5.7). The current fits give different thresholds and, for DII at least, a
different Moran (`950cdb0`'s message records 0.0240, p 2.97e-18, from the thesis-primary
cell).

*Candidates.* (a) The committed CSV, labelled with its pre-D-B tau; (b) the per-cell
`threshold_h3_residual_diagnostics_{stem}.parquet` exports, which are current but have no
summary table; (c) a re-run of `scripts/sq2_residual_dependence_diagnostic.py`, which this
diagnostic did not perform.

**Q6. Do the three never-implemented items enter the chapter as planned work, as
limitations, or not at all?**

*Why.* §4's robustness inventory has to be complete in one direction or the other.

*Candidates, with citations.*
(a) **The penetration floor** — `src/10c_SQ2_status_report.py:500` records it `DECIDED`
("10b penetration-floor variant (policies 2023 / B25003 ≥ 10 %, 25 %)") while `:396-397` of
the same file records it as not present.
(b) **The GFIP / deductible-code-H check on CER** —
`docs/sq2_parked_items.md:54`: "OPEN SUBSTANCE, NO CODE SITE … any note describing a 'GFIP
one-liner in 10' points at nothing."
(c) **H7b's distance-bin table and its regression companion** — preregistered edges
(`docs/preregistration_sq4.md:237`) and a resolved reference quantity (A1), but no artefact
in `output/tables/sq3/h7_measurement/`.

**Q7. Is there a CRS endogeneity caveat, and where does it live?**

*Why.* §4's SQ3 subsection reports a CRS gradient. The tree carries the *measurement*
caveat — CRS class is read from a tract's observed policies
(`src/11d_SQ3_crs_context.py:30`; `src/11_SQ3_equity.py:456, :506`) — and the
hypothesis-neutrality note (`src/11_SQ3_equity.py:823`), but a caveat phrased as
**endogeneity** is `NOT FOUND` (`grep -rn "endogen" src/` returns one hit, and it is about
SQ2's `q`: `src/10c_SQ2_status_report.py:503`).

*Candidates.* (a) It exists in one of the five untracked-at-the-time H9 audits now tracked
under `docs/11_h9_*.md` — `docs/11_h9_crs_research_design_audit.md` (731 lines) and
`docs/11_h9_final_measurement_audit.md` (446 lines) are the two most likely homes, and were
not read line by line for this report; (b) it does not exist and must be written.

**Q8. Which environment file is the reproducibility claim made against?**

*Why.* §5 of the chapter (Model Characteristics) and §7 (Reproducibility) both rest on a
pinned environment. `environment.yml` and `requirements.lock.txt` were regenerated
correctly on 2026-07-28 (`90dafeb`), but `README.md:42-44` still says they were left
un-regenerated, and neither pins `boto3` or `scikit-learn`, both of which tracked code
imports (§9 #17, #18).

*Candidates.* (a) The two pinned files, with the README paragraph corrected;
(b) the per-run `environment` block that every manifest carries independently
(`src/core_io.py:369-381`), which `README.md:57-58` already nominates: "the environment
files are documentation and the manifests are evidence. When they disagree, the manifests
are right."

**Q9. Which minimum-policy floor governs SQ3, and is `"none"` a decision?**

*Why.* §2's floor table has a blank cell. SQ1 and SQ2 have dated decisions for 10 and for
the both-years rule; SQ3 writes `"min_policy_floor": "none"` into every H6a row
(`src/sq3_levels_core.py:305`) and applies ≥ 5 only in robustness block R5.

*Candidates.* (a) `docs/decisions_sq4.md` §"Why no minimum-policy floor in the primary"
(`:1382`) — read in outline for this report, not quoted; (b) the ≥ 5 sensitivity as the
only floor statement, per `docs/decisions_sq4.md:2020-2021`.

**Q10. Does `tests/test_figure_registry.py`'s failure indicate a defect in the resolver
or in `src/13_figures.py:5628`?**

*Why.* It is the only code-only test failure at the anchor (§0.3), and §6 of the chapter
inventories figures from that registry. Until it is resolved, the registry's guarantee —
"No stale entries, and no figure drawn twice into one registered name"
(`tests/test_figure_registry.py:138`) — is not in force.

*Candidates.* (a) The resolver: `tests/test_figure_registry.py:103-113` reduces an
f-string whose only content is an interpolation plus `.png` to the pattern `.+`, which
matches everything; (b) the save site: `src/13_figures.py:5628`
`fig_path(f'{_v5["name"]}.png')` takes its stem from a runtime variable, which no static
resolver can bind.
---

## Appendix A — verbatim command log

Every command run for this diagnostic, in order. Nothing here writes to the author's main
working tree. `MT` denotes
`c:/Users/LeandraAppenzeller/OneDrive - Appenzellers.ch/1. Ausbildung/ETH/2. Master/Masterarbeit/Code`;
`WT` denotes `/c/wt_dm_statusquo`. `PY` denotes the conda interpreter reached by
prepending the `python_course` env's DLL directories to `PATH`.

### A.1 Worktree setup and integrity

```
cd MT && git rev-parse HEAD && git rev-parse --abbrev-ref HEAD && git worktree list
cd MT && git worktree add --detach /c/wt_dm_statusquo 95a3974df0fd6411ae85a794c1a194125d70a0d1
cd WT && git rev-parse HEAD
cd WT && git rev-parse --abbrev-ref HEAD
cd WT && git status --porcelain
```

### A.2 Inventory

```
cd WT && git ls-files '*.py' | sort
cd WT && git ls-files | wc -l
cd WT && ls -la
cd WT && git ls-files | grep -v '\.py$' | sed 's/.*\.//' | sort | uniq -c | sort -rn
cd WT && git ls-files 'docs/*'
cd WT && cat .gitignore
cd WT && cat -n config_template.py ; cat -n pytest.ini
cd WT && wc -l src/*.py run_sq1.py | sort -n
cd WT && wc -l docs/*.md README.md archive/README.md tests/baseline/README.md | sort -n
cd WT && for f in src/core_stats.py src/core_geo.py src/sq2_core.py src/sq1_core.py; do grep -n "^def |^class |^[A-Z_][A-Z0-9_]* *[:=]" "$f"; done
cd WT && grep -n "^def |^class " src/10_SQ2_threshold.py
cd WT && grep -n "^[A-Z_][A-Z0-9_]*\s*[:=]\|^def " src/sq2_hls.py
cd WT && grep -rn "OUT_MANIFEST\s*[:=]" src/*.py
cd WT && grep -rln "require_clean_working_tree" src/
cd WT && grep -rn "memory_limit" src/*.py ; grep -rhn "SET threads" src/*.py
cd WT && grep -h "^import \|^from " $(git ls-files '*.py') | sed -E '...' | sort -u
```

### A.3 Reading (representative; every `path:line` cited in the report was read this way)

```
cd WT && cat -n src/core_io.py
cd WT && awk 'NR>=a && NR<=b {printf "%d: %s\n", NR, $0}' <file>      # the snippet extractor
cd WT && cat -n docs/preregistration_sq1.md
cd WT && cat -n docs/preregistration_sq2.md
cd WT && cat -n docs/decisions_sq1.md
cd WT && awk '…' docs/decisions_sq2.md                                # in four blocks, to line 1126
cd WT && grep -n "^#\|^##" docs/decisions_sq3.md docs/decisions_sq4.md docs/preregistration_sq4.md
cd WT && cat -n docs/sq2_parked_items.md
cd WT && cat -n docs/sq3_results_manifest.md
cd WT && grep -n "^##\|DEVIATION\|READING" docs/sq2_hls_grid_bootstrap_algorithm.md
cd WT && awk '…' output/tables/diagnostics/equity_reconstruction/03_migration_plan.md
```

### A.4 Tests

```
PY -m pytest -q -p no:cacheprovider --tb=line -o addopts=""        # in WT, PYTHONPATH=MT
cd WT && git status --porcelain                                     # after the run: empty
PY -m pytest -q -p no:cacheprovider -o addopts="" --tb=long tests/test_figure_registry.py \
      tests/test_09b_upstream_alignment.py::TestInputAndOutputContract::test_the_geography_files_are_declared_inputs
PY -m pytest -p no:cacheprovider -o addopts="" --tb=long tests/test_figure_registry.py
PY -c "import importlib, sys; sys.path.insert(0,'tests'); …"        # LEDGER / RETIRED counts
```

### A.5 Environment measurement

```
PY --version ; PY -c "import numpy,pandas;print(numpy.__version__,pandas.__version__)"
PY -c "import importlib.metadata as md, platform, sys; …"           # the version table of §0.2
```

### A.6 Read-only reads of the main tree (`[main tree]` facts)

```
cd MT && ls -la config.py ; git ls-files config.py
cd MT && sed -n '1,400p' config.py | sed -E 's/(CENSUS_API_KEY[^=]*=).*/\1 REDACTED/' | cat -n
cd MT && for d in data/*/ output/*/ ; do  … find | wc -l …  ; done
cd MT && ls -la --time-style=long-iso data/raw data/reference output/logs output/tables/* output/figures/*
cd MT && for f in <raw inputs>; do stat -c "%s %y" "$f"; done
cd MT && sed -n '1,75p'   output/logs/acs_nfip_match.log
cd MT && grep -n "…"      output/logs/acs_nfip_match.log
cd MT && grep -n "…"      output/logs/sq2_threshold.log
cd MT && cat              output/logs/acs_filters_applied.log
cd MT && sed -n '1,200p'  output/logs/sq3_equity.log
cd MT && head -140        output/tables/provenance/acs_data_load_manifest.json
cd MT && cat              output/tables/diagnostics/sq2_residual_dependence.csv
cd MT && cat              data/reference/cpi_u_reference.csv
cd MT && head -3          data/reference/acs_income_reference.csv
cd MT && cat              data/reference/dur_john_python.manifest.json
```

Python reads (all read-only, `pandas.read_csv` / `json.load` only):

```
PY -c "pd.read_csv('output/tables/sq2/threshold_h3_summary.csv', float_precision='round_trip')"
PY -c "pd.read_csv('output/tables/sq2/threshold_h3_hls_set.csv', comment='#', …)"
PY -c "pd.read_csv('output/tables/sq2/threshold_h2_year_change.csv')"
PY -c "pd.read_csv('output/tables/sq2/threshold_h3_second_threshold.csv', comment='#')"
PY -c "pd.read_csv('output/tables/sq2/threshold_h3_slopes_summary.csv', comment='#')"
PY -c "pd.read_csv('output/tables/diagnostics/hansen_validation/hansen_validation.csv', comment='#')"
PY -c "pd.read_csv('output/tables/diagnostics/sq2_hls_mc/sq2_hls_mc_coverage.csv')"
PY -c "pd.read_csv('output/tables/sq1/primary/{03,04,06}*.csv', float_precision='round_trip')"
PY -c "pd.read_csv('output/tables/sq1/robustness/r06_robustness_summary.csv')"
PY - <<'…'   # the artefact-vs-producer staleness table of §8, os.path.getmtime + git log -1 --format=%cI
PY - <<'…'   # the recorded-sha256 sweep of §1.1, walking every output/tables/**/*.json
PY - <<'…'   # the provenance-column scan of §7.8, header-only over 675 CSVs
PY - <<'…'   # the config-name / template comparison of §9 #15, ast only
```

### A.7 Generated appendices

```
PY - <<'…'  > scratchpad/script_inventory.md      # ast.get_docstring over git ls-files '*.py'
PY - <<'…'  > scratchpad/nonscript_inventory.md   # git ls-files, grouped by directory
```

### A.8 Final integrity check

```
cd WT && git status --porcelain
```

The only entry expected is the untracked `REPORT_data_methods_statusquo.md`
(and `src/__pycache__/`, `tests/__pycache__/`, which `.gitignore` excludes and which the
pytest run created inside the worktree). The report is **not committed**.

---

## Appendix B — script inventory (`git ls-files '*.py' | sort`, 170 files)

Generated mechanically: module docstring first sentence via `ast.get_docstring`; the last
column counts other tracked `.py`/`.md` files whose text contains the script's basename
(the brief's "callers/readers" question, answered by reference count; where the count is
1-4 the referring files are named).

| # | script | first sentence of module docstring | referenced by N tracked files |
|---|---|---|---|
| 1 | `config_template.py` | config_template.py — Configuration template   SETUP INSTRUCTIONS: | 0 |
| 2 | `run_sq1.py` | RUN_SQ1.PY — run the SQ1 chain, in order, for one income basis   PURPOSE | 8 |
| 3 | `scripts/audit_reproducibility.py` | AUDIT_REPRODUCIBILITY.PY — which pipeline stages carry a provenance record,                            and which artefacts are stale | 2: README.md, FINAL_ANALYSIS_READINESS_DIAGNOSTIC.md |
| 4 | `scripts/check_firststreet_bucket.py` | (no module docstring) | 0 |
| 5 | `scripts/draw_sq3_presentation.py` | Draw ONLY the two SQ3 presentation dot plots, without running all ~90 figures. | 3: FINAL_ANALYSIS_READINESS_DIAGNOSTIC.md, figure_pipeline_freeze_2026-08-17.md, draw_sq4_presentation.py |
| 6 | `scripts/draw_sq4_presentation.py` | Draw ONLY the SQ4 presentation figures, without running all ~90 figures. | 2: FINAL_ANALYSIS_READINESS_DIAGNOSTIC.md, figure_pipeline_freeze_2026-08-17.md |
| 7 | `scripts/equity_2022_audit/a00_issue_log.py` | A00 — the stop-the-line issue log. | 0 |
| 8 | `scripts/equity_2022_audit/a01_frozen_reference.py` | A01 — the immutable reference state. | 0 |
| 9 | `scripts/equity_2022_audit/a02_shadow_setup.py` | A02 — build the isolated shadow environment. | 1: a00_issue_log.py |
| 10 | `scripts/equity_2022_audit/a03_compare.py` | A03_COMPARE — value-level comparison primitives for the positive control. | 3: 53_required_future_regression_tests.md, a04_positive_control.py, a46_value_and_future.py |
| 11 | `scripts/equity_2022_audit/a04_positive_control.py` | A04 — THE POSITIVE-CONTROL GATE. | 1: a03_compare.py |
| 12 | `scripts/equity_2022_audit/a06_snapshot_completeness.py` | A06 — Stage-00 prefilter audit, raw-vs-Stage-00 snapshot completeness,       the 2021-effective recovery check, and the 2022 snapshot passport. | 0 |
| 13 | `scripts/equity_2022_audit/a07_predicate_and_filters.py` | A07 — the snapshot predicate audit and the filter definition registry. | 0 |
| 14 | `scripts/equity_2022_audit/a08_pair_assumptions.py` | A08 — the repository-wide pair-assumption inventory (brief section 8). | 0 |
| 15 | `scripts/equity_2022_audit/a09_null_propagation.py` | A09 — the Stage-03 explore-filter NULL divergence. | 0 |
| 16 | `scripts/equity_2022_audit/a10_filter_attrition.py` | A10 — per-year filter attrition (brief sections 14). | 0 |
| 17 | `scripts/equity_2022_audit/a12_nfip_comparability.py` | A12 — NFIP codebook stability and policy-variable comparability, 2022/2023/2024. | 0 |
| 18 | `scripts/equity_2022_audit/a20_acs_metadata.py` | A20 — the ACS dependency registry and the 2022/2023/2024 variable-vintage check. | 3: 25_acs_overlap_interpretation.md, a00_issue_log.py, a22_acs_validation.py |
| 19 | `scripts/equity_2022_audit/a22_acs_validation.py` | A22 — the 2022 ACS construct validation. | 0 |
| 20 | `scripts/equity_2022_audit/a31_pair_invariance.py` | A31 — the 2023 snapshot invariance gate, and the pair-dependence of analytical       eligibility (brief sections 35, 36). | 0 |
| 21 | `scripts/equity_2022_audit/a33_geography_and_indicators.py` | A33 — geography, crosswalk conservation, tract primitives and the independent       indicator check (brief sections 28, 31-34, 38, 40). | 0 |
| 22 | `scripts/equity_2022_audit/a40_equity_adapter.py` | A40 — THE EQUITY ADAPTER, and the H6b interval comparison. | 1: a44_levels_and_sensitivity.py |
| 23 | `scripts/equity_2022_audit/a41_descriptives.py` | A41 — three-year descriptives, the relative-presence ratio, persistence, and       the rating-regime context (brief sections 39-42, 45-48, 59, 60, 65). | 0 |
| 24 | `scripts/equity_2022_audit/a44_levels_and_sensitivity.py` | A44 — the 2022 H6a level diagnostic, and the common-sample H6b sensitivity. | 0 |
| 25 | `scripts/equity_2022_audit/a46_value_and_future.py` | A46 — research value, future architecture, regression tests, the panel quality       passport, the implementation checks, and the snapshot passport prose. | 0 |
| 26 | `scripts/equity_2022_audit/a49_race_extension.py` | A49 — the race R1/R2 change extension for 2022->2023 (brief section 61). | 0 |
| 27 | `scripts/equity_2022_audit/a60_figures.py` | A60 — the fifteen required diagnostic figures (brief section 74). | 0 |
| 28 | `scripts/equity_2022_audit/a99_finalise.py` | A99 — finalisation: resolve the filter registry's pending column, collect the       shadow run logs, and RE-VERIFY that nothing in production moved. | 0 |
| 29 | `scripts/equity_2022_audit/audit_lib.py` | AUDIT_LIB.PY — shared helpers for the 2022 NFIP/ACS extension diagnostic audit. | 0 |
| 30 | `scripts/equity_baseline_vintage_patch.py` | SQ3 Equity — the baseline-vintage consistency patch: inventory, pre-patch freeze, and the numerical diff receipt. | 0 |
| 31 | `scripts/equity_baseline_vintage_sample_drift.py` | SQ3 Equity — what the baseline-vintage patch costs each supporting sample. | 0 |
| 32 | `scripts/equity_reconstruction_inventory.py` | PHASE A — legacy migration audit for the SQ3 Equity reconstruction. | 2: 03_migration_plan.md, equity_reconstruction_report.md |
| 33 | `scripts/equity_reconstruction_receipt.py` | PHASE L — the Equity reconstruction MIGRATION RECEIPT, and the legacy cleanup. | 1: equity_reconstruction_report.md |
| 34 | `scripts/equity_result_freeze_diff.py` | The Equity RESULT-FREEZE numerical diff receipt. | 1: equity_result_freeze_report.md |
| 35 | `scripts/h7_audit_fetch_b25118.py` | SUMMARY: DIAGNOSTIC retrieval of ACS 2024 5-year B25118 (Tenure by Household          Income) at census-tract level, owner-occupied categories only. | 0 |
| 36 | `scripts/h7_measurement_audit.py` | SUMMARY: DIAGNOSTIC-ONLY measurement audit of H7a/H7b (11_SQ3_equity.py). | 0 |
| 37 | `scripts/nfip_sfh_denominator_audit.py` | SUMMARY: DIAGNOSTIC-ONLY audit of candidate ACS tract denominators for a          descriptive measure of RELATIVE OBSERVED NFIP PRESENCE. | 0 |
| 38 | `scripts/nri_eal_equity_audit.py` | SUMMARY: DIAGNOSTIC-ONLY audit of the FEMA NRI flood Expected Annual Loss used          as the flood-risk context variable in the SQ3 Equity analysis. | 0 |
| 39 | `scripts/sfh_denominator_fetch_b25032.py` | SUMMARY: DIAGNOSTIC retrieval of ACS 5-year B25032 (Tenure by Units in          Structure) at census-tract level for 2023 and 2024, estimates AND          margins of error. | 0 |
| 40 | `scripts/snapshot_2025_feasibility_build.py` | SNAPSHOT_2025_FEASIBILITY_BUILD.PY — build the snapshot-2025 feasibility outputs. | 1: sq2_parked_items.md |
| 41 | `scripts/sq2_cap_diagnostic.py` | SQ2 coverage-cap diagnostic -- MEASUREMENT AND LABELLED SENSITIVITY ONLY. | 3: sq2_dii_diagnostic.py, 10_SQ2_threshold.py, test_sq2_cap_diagnostic.py |
| 42 | `scripts/sq2_dii_diagnostic.py` | SQ2 DII diagnostic -- MEASUREMENT ONLY. | 3: test_sq2_controls.py, test_sq2_dii_diagnostic.py, test_sq2_intermediates.py |
| 43 | `scripts/sq2_residual_dependence_diagnostic.py` | SQ2_RESIDUAL_DEPENDENCE_DIAGNOSTIC.PY   **DIAGNOSTIC ONLY — DOES NOT ALTER H3 INFERENCE.** | 2: SQ2_RESIDUAL_DEPENDENCE_DIAGNOSTIC.md, sq4_d1_two_part_diagnostic.py |
| 44 | `scripts/sq2_sample_delta_by_state.py` | SQ2 estimation-sample composition by state -- MEASUREMENT ONLY. | 0 |
| 45 | `scripts/sq4_building_deductible_final_diagnostic.py` | SQ4_BUILDING_DEDUCTIBLE_FINAL_DIAGNOSTIC.PY   **DIAGNOSTIC ONLY — NOT FINAL SQ4 RESULTS. | 0 |
| 46 | `scripts/sq4_contents_composition_diagnostic.py` | scripts/sq4_contents_composition_diagnostic.py   SQ4 — CONTENTS PROTECTION COMPOSITION FINAL DIAGNOSTIC. | 0 |
| 47 | `scripts/sq4_contents_takeup_final_diagnostic.py` | SQ4_CONTENTS_TAKEUP_FINAL_DIAGNOSTIC.PY   **DIAGNOSTIC ONLY — NOT FINAL SQ4 RESULTS. | 0 |
| 48 | `scripts/sq4_contract_terms_step0.py` | SQ4_CONTRACT_TERMS_STEP0.PY   **DIAGNOSTIC ONLY — NO MODEL SELECTED, NO CANONICAL WRITE, NOTHING FROZEN.** | 1: sq4_coverage_per_policy_final_diagnostic.py |
| 49 | `scripts/sq4_coverage_per_policy_final_diagnostic.py` | SQ4_COVERAGE_PER_POLICY_FINAL_DIAGNOSTIC.PY   **DIAGNOSTIC ONLY — NOT FINAL SQ4 RESULTS. | 1: decisions_sq4.md |
| 50 | `scripts/sq4_d1_final_parsimonious.py` | SQ4_D1_FINAL_PARSIMONIOUS.PY   **DIAGNOSTIC ONLY - NOTHING PROMOTED, NOTHING FROZEN, NO CANONICAL WRITES.** | 1: sq4_d1_spatial_inference.py |
| 51 | `scripts/sq4_d1_part2_form_and_controls.py` | SQ4_D1_PART2_FORM_AND_CONTROLS.PY   **DIAGNOSTIC ONLY - NOT FINAL SQ4 RESULTS.** | 0 |
| 52 | `scripts/sq4_d1_part2_risk_increments.py` | SQ4_D1_PART2_RISK_INCREMENTS.PY   **DIAGNOSTIC ONLY - NOT FINAL SQ4 RESULTS.** | 0 |
| 53 | `scripts/sq4_d1_part2_sfha_five_bin.py` | SQ4_D1_PART2_SFHA_FIVE_BIN.PY   **DIAGNOSTIC ONLY - NOT FINAL SQ4 RESULTS.** | 0 |
| 54 | `scripts/sq4_d1_revised_specification.py` | SQ4_D1_REVISED_SPECIFICATION.PY   **DIAGNOSTIC ONLY - NOT FINAL SQ4 RESULTS. | 0 |
| 55 | `scripts/sq4_d1_spatial_inference.py` | SQ4_D1_SPATIAL_INFERENCE.PY   **DIAGNOSTIC ONLY - NOTHING PROMOTED, NOTHING FROZEN, NO CANONICAL WRITES.** | 1: decisions_sq4.md |
| 56 | `scripts/sq4_d1_specification_diagnostic.py` | SQ4_D1_SPECIFICATION_DIAGNOSTIC.PY   **DIAGNOSTIC ONLY — NOT A FINAL SQ4 MODEL.** | 1: sq4_d1_two_part_diagnostic.py |
| 57 | `scripts/sq4_d1_two_part_diagnostic.py` | SQ4_D1_TWO_PART_DIAGNOSTIC.PY   **TWO-PART D1 — AUTHOR-APPROVED ARCHITECTURE.** | 0 |
| 58 | `scripts/sq4_final_deductibles_diagnostic.py` | scripts/sq4_final_deductibles_diagnostic.py   SQ4 — CONTENTS + COMBINED DEDUCTIBLE FINAL MODEL DIAGNOSTIC. | 0 |
| 59 | `src/00_nfip_data_load.py` | 00_NFIP_DATA_LOAD.PY — Filter and store NFIP data   INPUT:  FimaNfipPoliciesV2.parquet (raw NFIP dataset, 71,194,889 records) | 20 |
| 60 | `src/01_nfip_explore.py` | 01_NFIP_EXPLORE.PY — Exploratory checks on non-analytical variables   ROLE IN THE PIPELINE (D-S3): THIS STAGE PRODUCES NO ARTEFACT AND FEEDS | 10 |
| 61 | `src/02_nfip_quality_check.py` | 02_NFIP_QUALITY_CHECK.PY — Quality checks on pre-filtered NFIP dataset   INPUT:  nfip_sfh_primary.parquet (pre-filtered, ~9.3M records, | 12 |
| 62 | `src/03_nfip_filters_applied.py` | 03_NFIP_FILTERS_APPLIED.PY — Apply quality filters to pre-filtered NFIP dataset   INPUT:  nfip_sfh_primary.parquet (pre-filtered, ~9.3M records, | 34 |
| 63 | `src/03b_counting_unit_diagnostic.py` | 03b_COUNTING_UNIT_DIAGNOSTIC.PY — what does one row of nfip_sfh_analysis mean? | 11 |
| 64 | `src/03c_rate_generation_cohorts.py` | 03c_RATE_GENERATION_COHORTS.PY — what does a snapshot median premium measure? | 4: FINAL_ANALYSIS_READINESS_DIAGNOSTIC.md, decisions_sq1.md, run_sq1.py, test_provenance_rollout.py |
| 65 | `src/04_acs_data_load.py` | 04_ACS_DATA_LOAD.PY — Load ACS data for all US states   INPUT:  Census API (api.census.gov) | 24 |
| 66 | `src/04b_acs_race_load.py` | 04B_ACS_RACE_LOAD.PY — ACS B03002 race/ethnicity by tract (H9 supporting extension)   INPUT:  Census API (api.census.gov), ACS 5-year, table B03002 (+ B01001_001E) | 8 |
| 67 | `src/05_acs_quality_check.py` | 05_ACS_QUALITY_CHECK.PY — Quality checks on ACS data   INPUT:  data/raw/acs_{TABLE}_{YEAR}.parquet (output of 04_acs_data_load.py) | 13 |
| 68 | `src/06_acs_filters_applied.py` | 06_ACS_FILTERS_APPLIED.PY — Merge ACS tables and apply quality filter   INPUT:  data/raw/acs_{TABLE}_{YEAR}.parquet (output of 04_acs_data_load.py), | 20 |
| 69 | `src/07_acs_nfip_match.py` | 07_acs_nfip_match.PY — NFIP ↔ ACS tract matching (SHARED upstream input)   Builds the matched tract-level panel that the SQ1 FIAR calculation reads. | 54 |
| 70 | `src/08_NRI.py` | 08_NRI.PY — NRI Flood Risk Indicator (SINGLE canonical source)   The ONE place the flood index is built. | 17 |
| 71 | `src/09_SQ1_national.py` | 09_SQ1_NATIONAL.PY — SQ1 primary analysis: the post-RR 2.0 FIAR distribution                      and its departure from pre-reform benchmarks | 31 |
| 72 | `src/09b_SQ1_robustness.py` | 09b_SQ1_ROBUSTNESS.PY — SQ1 robustness battery   PURPOSE | 16 |
| 73 | `src/09c_FIAR_response_link.py` | 09c_FIAR_RESPONSE_LINK.PY — the FIAR x coverage-response dose-response link   WHY THIS IS ITS OWN FILE | 13 |
| 74 | `src/09d_benchmark_appendix.py` | 09D_BENCHMARKAPPENDIX.PY — SQ1 appendix: supplementary Choi et al. | 10 |
| 75 | `src/09e_income_basis_comparison.py` | 09E_INCOME_BASIS_COMPARISON.PY — what changes when the FIAR denominator changes   PURPOSE | 7 |
| 76 | `src/10_SQ2_indicators.py` | 10_SQ2_INDICATORS.PY — Dynamic coverage-erosion indicators   Level-2 dynamic indicators (extensive + intensive margin), a companion to the | 36 |
| 77 | `src/10_SQ2_threshold.py` | 10_SQ2_threshold.PY — SQ2 / H3: the FIAR burden threshold, at tract level   THE QUESTION. | 66 |
| 78 | `src/10b_SQ2_robustness.py` | 10b_SQ2_robustness.PY — SQ2 / H3 robustness battery for the national threshold   Robustness companion to 10_SQ2_threshold.py. | 20 |
| 79 | `src/10c_SQ2_status_report.py` | 10c_SQ2_status_report.PY — read-only status report for SQ2 (10_SQ2_threshold + 10b)   PURPOSE. | 2: sq2_parked_items.md, test_sq2_status_report.py |
| 80 | `src/10d_SQ2_regime_coefficients.py` | 10d_SQ2_regime_coefficients.PY — what actually differs across the regimes   WHY THIS STAGE EXISTS | 1: test_sq2_regime_coefficients.py |
| 81 | `src/10e_SQ2_slopes.py` | 10e_SQ2_slopes.PY — run the slope sweep over the HLS set, and the second-threshold extension | 2: decisions_sq2.md, test_sq2_slopes.py |
| 82 | `src/11_SQ3_equity.py` | 11_SQ3_EQUITY.PY — SQ3, the Equity stage. | 48 |
| 83 | `src/11b_SQ3_robustness.py` | 11B_SQ3_ROBUSTNESS.PY — robustness for the reconstructed SQ3 Equity primaries. | 40 |
| 84 | `src/11c_SQ3_appendix_fiar_decomposition.py` | 11c_SQ3_APPENDIX_FIAR_DECOMPOSITION.PY SQ3 appendix — socioeconomic decomposition of the FIAR gradient | 13 |
| 85 | `src/11d_SQ3_crs_context.py` | 11D_SQ3_CRS_CONTEXT.PY — PART IV: CRS as SUPPORTING INSTITUTIONAL CONTEXT. | 5 |
| 86 | `src/11e_SQ3_appendix_mandatory_purchase.py` | 11E_SQ3_APPENDIX_MANDATORY_PURCHASE.PY — APPENDIX: recorded mandatory-purchase status and the 2023 -> 2024 protection changes. | 7 |
| 87 | `src/13_figures.py` | 13_FIGURES.PY — Descriptive figures for the analysis dataset   INPUT:  data/processed/nfip_sfh_analysis.parquet  (03_nfip_filters_applied.py) | 49 |
| 88 | `src/13b_SQ3_figures.py` | 13B_SQ3_FIGURES.PY — the figures of the reconstructed SQ3 Equity stage. | 3: equity_reconstruction_report.md, equity_result_freeze_report.md, 13_figures.py |
| 89 | `src/14_casestudies.py` | 14_casestudies.PY — APPENDIX CASE STUDIES: state cross-geography comparison of the affordability burden   ILLUSTRATIVE CASE STUDIES (appendix; NOT a core subquestion) | 16 |
| 90 | `src/14b_casestudies_robustness.py` | 14b_casestudies_robustness.PY — appendix case-study robustness reporter   RENAMED 2026-08-14 from 11b_SQ3_robustness.py. | 2: 14_casestudies.py, test_casestudies_cleanup.py |
| 91 | `src/15_nfip_long_run_policy_count.py` | 15_NFIP_LONG_RUN_POLICY_COUNT.PY — national NFIP policies in force, 2009-2025   Builds the annual national NFIP policies-in-force series at calendar-year-end | 6 |
| 92 | `src/core_geo.py` | core_geo — the project's shared Census-geography vocabulary. | 4: FINAL_ANALYSIS_READINESS_DIAGNOSTIC.md, a08_pair_assumptions.py, test_ct_geography.py, test_vintage_topology.py |
| 93 | `src/core_io.py` | CORE_IO.PY — the neutral provenance and I/O layer   Everything a stage needs to make its run REPRODUCIBLE, and nothing about what | 8 |
| 94 | `src/core_stats.py` | CORE_STATS.PY — the neutral numerical layer   Statistical primitives that are true of any weighted sample. | 10 |
| 95 | `src/sq1_core.py` | SQ1_CORE.PY — pure, side-effect-free helpers shared by the SQ1 scripts   This module is the SINGLE canonical definition of | 14 |
| 96 | `src/sq2_build_durlauf_johnson.py` | SQ2_BUILD_DURLAUF_JOHNSON.PY — rebuild Hansen's Section-5 reference dataset   Reads `hansen/dur_john.dat` (the Durlauf–Johnson file distributed with Hansen's | 6 |
| 97 | `src/sq2_core.py` | SQ2_CORE.PY — the SQ2 indicator core, shared by the SQ2 / SQ3 / SQ4 scripts   This module is the SINGLE canonical definition of | 13 |
| 98 | `src/sq2_eta_diagnostics.py` | sq2_eta_diagnostics.py -- WHAT HANSEN'S nonpar=2 BANDWIDTH IS DOING, MEASURED. | 3: 10_SQ2_threshold.py, sq2_trim_diagnostic.py, test_sq2_eta_diagnostics.py |
| 99 | `src/sq2_hls.py` | SQ2_HLS.PY — the HLS (2019) grid-bootstrap primitives. | 5 |
| 100 | `src/sq2_hls_diagnostics.py` | SQ2_HLS_DIAGNOSTICS.PY — the E-series behind the HLS validation decisions. | 3: decisions_sq2.md, sq2_hls.py, test_sq2_hls_diagnostics.py |
| 101 | `src/sq2_hls_mc.py` | SQ2_HLS_MC.PY — Part D of brief 3: Monte Carlo validation of the HLS grid bootstrap, BEFORE Part C touches real data. | 1: sq2_hls.py |
| 102 | `src/sq2_slopes.py` | sq2_slopes.PY — the regime slopes across the whole HLS confidence set, and a labelled second-threshold check inside the upper regime | 3: decisions_sq2.md, 10e_SQ2_slopes.py, test_sq2_slopes.py |
| 103 | `src/sq2_trim_diagnostic.py` | sq2_trim_diagnostic.py -- DOES THE 15 % TRIM SET THE THRESHOLD? | 3: decisions_sq2.md, 10_SQ2_threshold.py, test_sq2_trim_diagnostic.py |
| 104 | `src/sq2_validate_hansen.py` | SQ2_VALIDATE_HANSEN.PY — replicate Hansen (2000) Section 5 with THIS estimator   Runs Hansen's own Durlauf–Johnson data through `10_SQ2_threshold.py` and compares | 9 |
| 105 | `src/sq3_changes_core.py` | SQ3_CHANGES_CORE.PY — PART III: H6b, the 2023 -> 2024 protection DYNAMICS. | 3: equity_reconstruction_report.md, equity_result_freeze_report.md, a08_pair_assumptions.py |
| 106 | `src/sq3_equity_compat.py` | SQ3_EQUITY_COMPAT.PY — the symbols the two UNCHANGED SQ3 companions still need. | 4: equity_reconstruction_report.md, 13_figures.py, test_sq2_ct_harmonisation.py, test_sq3_appendix_fiar_decomposition.py |
| 107 | `src/sq3_equity_core.py` | SQ3_EQUITY_CORE.PY — the shared spine of the reconstructed SQ3 Equity stage. | 5 |
| 108 | `src/sq3_h7_core.py` | SQ3_H7_CORE.PY — PART VI: H7, the affordability MEASUREMENT gap. | 2: equity_reconstruction_report.md, equity_result_freeze_report.md |
| 109 | `src/sq3_h9_core.py` | SQ3_H9_CORE.PY — H9 CRS policy-rating equity: construction and estimation   H9 asks ONE question: | 7 |
| 110 | `src/sq3_levels_core.py` | SQ3_LEVELS_CORE.PY — PART II: H6a, the 2024 protection LEVELS. | 3: equity_reconstruction_report.md, a08_pair_assumptions.py, test_in_force_single_definition.py |
| 111 | `src/sq3_race_core.py` | SQ3_RACE_CORE.PY — PART V: racial/ethnic distributional equity. | 3: equity_reconstruction_report.md, equity_result_freeze_report.md, a08_pair_assumptions.py |
| 112 | `tests/capture_sq1_baseline.py` | CAPTURE_SQ1_BASELINE.PY — freeze the current SQ1 artefacts as the regression baseline   PURPOSE | 5 |
| 113 | `tests/capture_sq2_baseline.py` | CAPTURE_SQ2_BASELINE.PY — freeze the current SQ2 artefacts as the regression baseline   PURPOSE | 3: FINAL_ANALYSIS_READINESS_DIAGNOSTIC.md, README.md, test_sq2_regression.py |
| 114 | `tests/conftest.py` | tests/conftest.py — Shared fixtures for the NFIP/ACS pipeline test suite   pytest loads this file automatically before any test module. | 2: test_no_writes_to_data_or_output.py, test_threshold.py |
| 115 | `tests/create_test_sample.py` | create_test_sample.py — Create minimal test dataset   Run once before the test suite: | 1: conftest.py |
| 116 | `tests/test_09b_upstream_alignment.py` | tests/test_09b_upstream_alignment.py — the robustness battery reproduces the FINAL Stage-07 geography, and changes only what each check says it changes | 0 |
| 117 | `tests/test_casestudies.py` | Unit tests for the pure helpers in src/14_casestudies.py (appendix case studies: state comparison) that no other suite covers: | 0 |
| 118 | `tests/test_casestudies_cleanup.py` | tests/test_casestudies_cleanup.py   The Phase-1 cleanup defects that apply to the RETAINED case-study analysis. | 0 |
| 119 | `tests/test_ct_geography.py` | tests/test_ct_geography.py — the Connecticut tract rename is a rename   WHAT THIS PROVES, AND WHY EACH PART IS HERE. | 5 |
| 120 | `tests/test_dynamic_indicators.py` | tests/test_dynamic_indicators.py — Unit tests for 10_SQ2_indicators.py   Dynamic coverage-erosion indicators: CER (extensive), CDI (intensive coverage), | 4: 10_dead_code_report.md, test_fiar_response.py, test_pure_helpers.py, test_sq3_appendix_fiar_decomposition.py |
| 121 | `tests/test_environment_agreement.py` | TEST_ENVIRONMENT_AGREEMENT.PY — were these artefacts produced HERE? | 9 |
| 122 | `tests/test_fiar.py` | tests/test_fiar.py — Unit tests for the FIAR calculation (07_acs_nfip_match.py)   FIAR = Flood Insurance Affordability Ratio | 4: 10_dead_code_report.md, sq1_core.py, test_dynamic_indicators.py, test_threshold.py |
| 123 | `tests/test_fiar_response.py` | tests/test_fiar_response.py — Unit tests for 09_SQ1_national.py   The FIAR x coverage-response (SQ1) dose-response link, all margins. | 0 |
| 124 | `tests/test_figure_generation_ledger.py` | tests/test_figure_generation_ledger.py   Two contracts the figure stage lacked until 2026-08-17: the equity outcome | 2: equity_reconstruction_report.md, test_figure_input_contracts.py |
| 125 | `tests/test_figure_input_contracts.py` | tests/test_figure_input_contracts.py   The figure stage's input contracts: declared columns, SQ2 estimation validity, | 1: equity_reconstruction_report.md |
| 126 | `tests/test_figure_provenance.py` | tests/test_figure_provenance.py   The figure stage's execution and provenance safeguards, added 2026-08-17. | 1: 13_figures.py |
| 127 | `tests/test_figure_registry.py` | TEST_FIGURE_REGISTRY.PY — every figure has exactly one declared home   PURPOSE | 3: nfip_long_run_policy_count_implementation.md, equity_reconstruction_report.md, 13_figures.py |
| 128 | `tests/test_figure_sources.py` | TEST_FIGURE_SOURCES.PY — every figure says where its numbers come from   PURPOSE | 2: FINAL_ANALYSIS_READINESS_DIAGNOSTIC.md, 13_figures.py |
| 129 | `tests/test_figure_sq2_tercile_variants.py` | tests/test_figure_sq2_tercile_variants.py   The SQ2 income-tercile figure variant configuration. | 0 |
| 130 | `tests/test_figure_unmatched_taxonomy.py` | tests/test_figure_unmatched_taxonomy.py   The unmatched-tract category vocabulary, as the figure stage consumes it. | 0 |
| 131 | `tests/test_figures_import_is_side_effect_free.py` | TEST_FIGURES_IMPORT_IS_SIDE_EFFECT_FREE.PY — importing a stage draws nothing   PURPOSE | 4: draw_sq3_presentation.py, 13_figures.py, core_io.py, test_figure_provenance.py |
| 132 | `tests/test_hansen_replication.py` | tests/test_hansen_replication.py — the permanent Hansen (2000) Section 5 pin   WHAT THIS PROVES. | 1: decisions_sq2.md |
| 133 | `tests/test_in_force_single_definition.py` | TEST_IN_FORCE_SINGLE_DEFINITION.PY — one in-force definition, one copy of it   PURPOSE | 6 |
| 134 | `tests/test_integration.py` | tests/test_integration.py — End-to-end integration test   Verifies that the central figure of the thesis is reproducible | 1: test_nfip_filters.py |
| 135 | `tests/test_mwu_normal_approx.py` | Regression tests for the tie-aware Mann-Whitney U in src/sq2_core.py. | 1: sq2_core.py |
| 136 | `tests/test_nfip_filters.py` | tests/test_nfip_filters.py — Quality filter tests (Filters 1–12)   Tests the filter logic from 03_nfip_filters_applied.py. | 0 |
| 137 | `tests/test_nfip_long_run_policy_count.py` | TEST_NFIP_LONG_RUN_POLICY_COUNT.PY — the national policies-in-force series   PURPOSE | 1: nfip_long_run_policy_count_implementation.md |
| 138 | `tests/test_no_writes_to_data_or_output.py` | TEST_NO_WRITES_TO_DATA_OR_OUTPUT.PY — the suite must not touch the artefacts   PURPOSE | 5 |
| 139 | `tests/test_nri.py` | tests/test_nri.py — unit tests for 08_NRI.py   08 is the project's SINGLE source of the NRI flood risk indicator. | 0 |
| 140 | `tests/test_provenance_rollout.py` | tests/test_provenance_rollout.py — the SQ1 provenance standard on stages 00–08   Stages 00–08 carried no provenance at all until 2026-08-02: no manifest, no | 0 |
| 141 | `tests/test_pure_helpers.py` | Unit tests for pure helpers of the SQ2 dynamic indicators that the main suite (tests/test_dynamic_indicators.py) does NOT already cover: safe division, signed relative change, the dii_sign p... | 1: sq2_core.py |
| 142 | `tests/test_regression_counting_unit.py` | tests/test_regression_counting_unit.py — the counting-unit correction   Three things are tested, and they answer three different questions. | 9 |
| 143 | `tests/test_sq1_appendix.py` | TEST_SQ1_APPENDIX.PY — regression tests for the SQ1 Choi appendix (09d)   These tests guard the properties that moving the Choi comparison out of the | 5 |
| 144 | `tests/test_sq1_core.py` | TEST_SQ1_CORE.PY — regression tests for the SQ1 primary/robustness refactor   These tests guard the properties that the 2026-07-27 refactor was carried out | 0 |
| 145 | `tests/test_sq1_regression.py` | TEST_SQ1_REGRESSION.PY — the SQ1 change ledger   PURPOSE | 13 |
| 146 | `tests/test_sq1_response_diagnostics.py` | tests/test_sq1_response_diagnostics.py — W6 family-B slope diagnostics (09c)   09c reports weighted BIVARIATE slopes, so the battery that applies to them is | 1: equity_reconstruction_report.md |
| 147 | `tests/test_sq2_candidates.py` | TEST_SQ2_CANDIDATES.PY — two threshold variables, twelve cells, one comparison   PURPOSE | 0 |
| 148 | `tests/test_sq2_cap_diagnostic.py` | TEST_SQ2_CAP_DIAGNOSTIC.PY — the cap flags mean what they say   PURPOSE | 0 |
| 149 | `tests/test_sq2_cleanup.py` | TEST_SQ2_CLEANUP.PY — the retired conventions stay retired   PURPOSE | 3: 10_SQ2_threshold.py, sq2_trim_diagnostic.py, test_sq2_regression.py |
| 150 | `tests/test_sq2_controls.py` | TEST_SQ2_CONTROLS.PY — the censoring controls are what they claim to be   PURPOSE | 2: sq2_dii_diagnostic.py, 10_SQ2_threshold.py |
| 151 | `tests/test_sq2_ct_harmonisation.py` | TEST_SQ2_CT_HARMONISATION.PY — the SQ2 threshold path joins Connecticut correctly   WHAT BROKE, AND WHAT THESE TESTS PIN | 3: decisions_sq4.md, equity_reconstruction_report.md, test_sq2_dii_diagnostic.py |
| 152 | `tests/test_sq2_dii_diagnostic.py` | TEST_SQ2_DII_DIAGNOSTIC.PY — the DII diagnostic measures the primary DII   PURPOSE | 1: sq2_dii_diagnostic.py |
| 153 | `tests/test_sq2_eta_diagnostics.py` | tests for sq2_eta_diagnostics.py -- the eta^2 bandwidth sweep. | 0 |
| 154 | `tests/test_sq2_existence.py` | tests/test_sq2_existence.py — Stage 1 reproduces thr_het.R (quick=2)   WHAT THIS PROVES. | 2: 10_test_coverage_migration.md, 10_SQ2_threshold.py |
| 155 | `tests/test_sq2_h3_is_tract_level.py` | tests/test_sq2_h3_is_tract_level.py — H3 estimates on the TRACT VECTOR, nothing else   WHAT THIS PROVES. | 1: 10_test_coverage_migration.md |
| 156 | `tests/test_sq2_hls.py` | TEST_SQ2_HLS.PY — Part A of brief 3: the kernel, the CV bandwidth, xi_hat. | 1: sq2_hls.py |
| 157 | `tests/test_sq2_hls_diagnostics.py` | The E-series diagnostics module: artefact validation plus an end-to-end smoke run of each path. | 0 |
| 158 | `tests/test_sq2_hls_grid.py` | TEST_SQ2_HLS_GRID.PY — Part B of brief 3: CLSE gamma_tilde, mandatory points, and the bootstrap grid. | 0 |
| 159 | `tests/test_sq2_hls_mc.py` | Part D: the Monte Carlo validation harness for the HLS grid bootstrap. | 2: sq2_hls.py, sq2_hls_mc.py |
| 160 | `tests/test_sq2_hls_set.py` | Stage 2b replacement: the HLS grid-bootstrap confidence set. | 0 |
| 161 | `tests/test_sq2_imposed_tau.py` | tests/test_sq2_imposed_tau.py — an imposed threshold is imposed, not re-estimated   THE BUG THIS PINS, AND WHY IT IS ITS OWN THING. | 2: 10_test_coverage_migration.md, decisions_sq2.md |
| 162 | `tests/test_sq2_intermediates.py` | TEST_SQ2_INTERMEDIATES.PY — no consumer inherits a cell it did not name   PURPOSE | 4: sq2_slopes.py, sq2_trim_diagnostic.py, test_sq2_regression.py, test_sq2_slopes.py |
| 163 | `tests/test_sq2_iut.py` | TEST_SQ2_IUT.PY — the intersection-union rule, and the jump test's quarantine   PURPOSE | 4: decisions_sq2.md, 10_SQ2_threshold.py, test_sq2_method_lock.py, test_threshold_h3.py |
| 164 | `tests/test_sq2_method_lock.py` | TEST_SQ2_METHOD_LOCK.PY — the author-approved SQ2/H3 method lock (D8, 2026-08-10)   Four properties, each of which a future edit could plausibly break silently: | 1: test_sq2_nonpar2.py |
| 165 | `tests/test_sq2_nonpar2.py` | TEST_SQ2_NONPAR2.PY — Hansen's distributed nonpar=2 kernel nuisance scale   WHAT IS UNDER TEST | 2: decisions_sq2.md, 10_SQ2_threshold.py |
| 166 | `tests/test_sq2_regime_coefficients.py` | TEST_SQ2_REGIME_COEFFICIENTS.PY — the decomposition describes the fit 10 reported   PURPOSE | 1: 10d_SQ2_regime_coefficients.py |
| 167 | `tests/test_sq2_regression.py` | TEST_SQ2_REGRESSION.PY — the SQ2 change ledger   PURPOSE | 6 |
| 168 | `tests/test_sq2_robustness_reporting.py` | TEST_SQ2_ROBUSTNESS_REPORTING.PY — 10b's reporting path actually executes   THE FAILURE THIS EXISTS TO CATCH | 2: 10b_SQ2_robustness.py, test_figure_sq2_tercile_variants.py |
| 169 | `tests/test_sq2_slopes.py` | TEST_SQ2_SLOPES.PY — the sweep describes the set and the fit that were reported   PURPOSE | 2: decisions_sq2.md, sq2_slopes.py |
| 170 | `tests/test_sq2_stage2_is_quarantined.py` | tests/test_sq2_stage2_is_quarantined.py — the Stage-2b confidence set decides nothing   WHAT THIS PROVES. | 3: 10_test_coverage_migration.md, decisions_sq2.md, test_threshold_h3.py |
| 171 | `tests/test_sq2_status_report.py` | TEST_SQ2_STATUS_REPORT.PY — the reporter reads, and reads what is actually there   PURPOSE | 0 |
| 172 | `tests/test_sq2_threshold_grid.py` | tests/test_sq2_threshold_grid.py — the candidate grid is Hansen's, on tracts   WHAT THIS PROVES. | 2: 10_test_coverage_migration.md, 10_SQ2_threshold.py |
| 173 | `tests/test_sq2_tract_inputs_frozen.py` | tests/test_sq2_tract_inputs_frozen.py — the H3 estimation INPUT is frozen   WHAT THIS PROVES. | 4: 10_test_coverage_migration.md, decisions_sq2.md, sq2_sample_delta_by_state.py, test_sq2_h3_is_tract_level.py |
| 174 | `tests/test_sq2_trim_diagnostic.py` | TEST_SQ2_TRIM_DIAGNOSTIC.PY — the trim diagnostic measures, and measures the right object | 0 |
| 175 | `tests/test_sq3_appendix_fiar_decomposition.py` | tests/test_sq3_appendix_fiar_decomposition.py   The 2026-08-13 author decision, held in place by tests: | 1: equity_reconstruction_report.md |
| 176 | `tests/test_sq3_baseline_vintage_alignment.py` | The SQ3 Equity baseline-vintage consistency patch (2026-08-20). | 1: equity_baseline_vintage_patch_report.md |
| 177 | `tests/test_sq3_crs_context.py` | Targeted tests for H9 — CRS policy-rating equity (S58 of the implementation brief). | 1: equity_reconstruction_report.md |
| 178 | `tests/test_sq3_equity_reconstruction.py` | The reconstructed SQ3 Equity stage — the properties that must hold. | 2: equity_reconstruction_report.md, equity_result_freeze_report.md |
| 179 | `tests/test_sq3_equity_result_freeze.py` | The 2026-08-19 SQ3 Equity RESULT FREEZE — the properties the three author decisions must have, and the invariance they must not break. | 2: equity_result_freeze_report.md, test_sq3_equity_reconstruction.py |
| 180 | `tests/test_stage07_repair.py` | tests/test_stage07_repair.py — Stage 07 reconstructs a whole partition or nothing, and every income basis starts from the same place | 0 |
| 181 | `tests/test_threshold.py` | tests/test_threshold.py — Unit tests for src/10_SQ2_threshold.py   Imports the real module by file path (importlib) rather than re-implementing | 6 |
| 182 | `tests/test_threshold_h3.py` | tests/test_threshold_h3.py — Unit tests for the H3 analytical core of src/10_SQ2_threshold.py | 8 |
| 183 | `tests/test_vintage_topology.py` | tests/test_vintage_topology.py — the vintage rescue reconstructs only what the official Census relationship makes exact | 0 |

---

## Appendix C — non-script tracked inventory

total non-script tracked files matching the brief's extensions: 140


### `.claude/` (1)

- `.claude/settings.local.json`

### `./` (5)

- `README.md`
- `environment.yml`
- `pyrightconfig.json`
- `pytest.ini`
- `requirements.lock.txt`

### `archive/2026-07-24_threshold_h4/smoke/` (1)

- `archive/2026-07-24_threshold_h4/smoke/threshold_h4_manifest.json`

### `archive/2026-07-24_threshold_h4/` (1)

- `archive/2026-07-24_threshold_h4/threshold_h4_manifest.json`

### `archive/` (1)

- `archive/README.md`

### `data/` (1)

- `data/README.md`

### `data/reference/` (1)

- `data/reference/dur_john_python.manifest.json`

### `docs/` (34)

- `docs/10_bootstrap_p_calibration.md`
- `docs/10_cer_exclusion_audit.md`
- `docs/10_dead_code_report.md`
- `docs/10_test_coverage_migration.md`
- `docs/11_crs_2024_vintage_reconstruction_audit.md`
- `docs/11_crs_community_to_tract_mapping_audit.md`
- `docs/11_dead_code_report.md`
- `docs/11_h9_crs_policy_rating_equity_implementation.md`
- `docs/11_h9_crs_research_design_audit.md`
- `docs/11_h9_fekrazad_politics_audit.md`
- `docs/11_h9_final_measurement_audit.md`
- `docs/11_h9_race_ethnicity_crs_participation_audit.md`
- `docs/11_h9c_april_vs_december_snapshot_audit.md`
- `docs/11_h9c_utah_snapshot_anomaly_audit.md`
- `docs/11_multiple_loss_hotspot_research_design_audit.md`
- `docs/11_nfip_community_participation_2024_audit.md`
- `docs/FINAL_ANALYSIS_READINESS_DIAGNOSTIC.md`
- `docs/SQ2_RESIDUAL_DEPENDENCE_DIAGNOSTIC.md`
- `docs/decisions_sq1.md`
- `docs/decisions_sq2.md`
- `docs/decisions_sq3.md`
- `docs/decisions_sq4.md`
- `docs/figure_pipeline_freeze_2026-08-17.md`
- `docs/nfip_long_run_policy_count_feasibility.md`
- `docs/nfip_long_run_policy_count_implementation.md`
- `docs/preregistration_sq1.md`
- `docs/preregistration_sq2.md`
- `docs/preregistration_sq4.md`
- `docs/provenance_inventory.md`
- `docs/sq2_hls_grid_bootstrap_algorithm.md`
- `docs/sq2_parked_items.md`
- `docs/sq2_snapshot_2025_feasibility.md`
- `docs/sq3_baseline_hashes.md`
- `docs/sq3_results_manifest.md`

### `hansen/` (7)

- `hansen/dj_readme.R`
- `hansen/dur_john.dat`
- `hansen/growth.R`
- `hansen/readme.R`
- `hansen/thr_est.R`
- `hansen/thr_het.R`
- `hansen/thr_test.R`

### `output/tables/casestudies/fl_az_il/` (2)

- `output/tables/casestudies/fl_az_il/casestudies_manifest.json`
- `output/tables/casestudies/fl_az_il/casestudies_robustness_manifest.json`

### `output/tables/diagnostics/equity_2022_extension_audit/` (4)

- `output/tables/diagnostics/equity_2022_extension_audit/19_nfip_2022_snapshot_passport.md`
- `output/tables/diagnostics/equity_2022_extension_audit/2022_extension_audit_report.md`
- `output/tables/diagnostics/equity_2022_extension_audit/25_acs_overlap_interpretation.md`
- `output/tables/diagnostics/equity_2022_extension_audit/53_required_future_regression_tests.md`

### `output/tables/diagnostics/equity_2022_extension_audit/logs/` (17)

- `output/tables/diagnostics/equity_2022_extension_audit/logs/shadow_A__06_acs_filters_applied_console.txt`
- `output/tables/diagnostics/equity_2022_extension_audit/logs/shadow_A__07_acs_nfip_match_console.txt`
- `output/tables/diagnostics/equity_2022_extension_audit/logs/shadow_A__09_SQ1_national_console.txt`
- `output/tables/diagnostics/equity_2022_extension_audit/logs/shadow_A__10_SQ2_indicators_console.txt`
- `output/tables/diagnostics/equity_2022_extension_audit/logs/shadow_A__stage00_console.txt`
- `output/tables/diagnostics/equity_2022_extension_audit/logs/shadow_A__stage03_console.txt`
- `output/tables/diagnostics/equity_2022_extension_audit/logs/shadow_B__05_acs_quality_check_console.txt`
- `output/tables/diagnostics/equity_2022_extension_audit/logs/shadow_B__06_acs_filters_applied_console.txt`
- `output/tables/diagnostics/equity_2022_extension_audit/logs/shadow_B__07_acs_nfip_match_console.txt`
- `output/tables/diagnostics/equity_2022_extension_audit/logs/shadow_B__09_SQ1_national_console.txt`
- `output/tables/diagnostics/equity_2022_extension_audit/logs/shadow_B__10_SQ2_indicators_console.txt`
- `output/tables/diagnostics/equity_2022_extension_audit/logs/shadow_B__stage00_console.txt`
- `output/tables/diagnostics/equity_2022_extension_audit/logs/shadow_B__stage03_console.txt`
- `output/tables/diagnostics/equity_2022_extension_audit/logs/shadow_D__stage00_console.txt`
- `output/tables/diagnostics/equity_2022_extension_audit/logs/shadow_D__stage03_console.txt`
- `output/tables/diagnostics/equity_2022_extension_audit/logs/shadow_D__stage04_console.txt`
- `output/tables/diagnostics/equity_2022_extension_audit/logs/shadow_D__stage04b_console.txt`

### `output/tables/diagnostics/equity_2022_extension_audit/shadow_receipts/` (12)

- `output/tables/diagnostics/equity_2022_extension_audit/shadow_receipts/shadow_A__acs_filters_applied_manifest.json`
- `output/tables/diagnostics/equity_2022_extension_audit/shadow_receipts/shadow_A__acs_nfip_match_manifest.json`
- `output/tables/diagnostics/equity_2022_extension_audit/shadow_receipts/shadow_A__nfip_data_load_manifest.json`
- `output/tables/diagnostics/equity_2022_extension_audit/shadow_receipts/shadow_A__nfip_filters_applied_manifest.json`
- `output/tables/diagnostics/equity_2022_extension_audit/shadow_receipts/shadow_B__acs_filters_applied_manifest.json`
- `output/tables/diagnostics/equity_2022_extension_audit/shadow_receipts/shadow_B__acs_nfip_match_manifest.json`
- `output/tables/diagnostics/equity_2022_extension_audit/shadow_receipts/shadow_B__nfip_data_load_manifest.json`
- `output/tables/diagnostics/equity_2022_extension_audit/shadow_receipts/shadow_B__nfip_filters_applied_manifest.json`
- `output/tables/diagnostics/equity_2022_extension_audit/shadow_receipts/shadow_D__acs_data_load_manifest.json`
- `output/tables/diagnostics/equity_2022_extension_audit/shadow_receipts/shadow_D__acs_race_load_manifest.json`
- `output/tables/diagnostics/equity_2022_extension_audit/shadow_receipts/shadow_D__nfip_data_load_manifest.json`
- `output/tables/diagnostics/equity_2022_extension_audit/shadow_receipts/shadow_D__nfip_filters_applied_manifest.json`

### `output/tables/diagnostics/equity_baseline_vintage_patch/` (1)

- `output/tables/diagnostics/equity_baseline_vintage_patch/equity_baseline_vintage_patch_report.md`

### `output/tables/diagnostics/equity_reconstruction/` (3)

- `output/tables/diagnostics/equity_reconstruction/03_migration_plan.md`
- `output/tables/diagnostics/equity_reconstruction/equity_reconstruction_report.md`
- `output/tables/diagnostics/equity_reconstruction/equity_result_freeze_report.md`

### `output/tables/diagnostics/hansen_validation/` (1)

- `output/tables/diagnostics/hansen_validation/hansen_validation_manifest.json`

### `output/tables/diagnostics/nfip_long_run/` (1)

- `output/tables/diagnostics/nfip_long_run/provenance.json`

### `output/tables/diagnostics/snapshot_2025_feasibility/` (1)

- `output/tables/diagnostics/snapshot_2025_feasibility/manifest.json`

### `output/tables/diagnostics/sq2_cap/` (1)

- `output/tables/diagnostics/sq2_cap/sq2_cap_diagnostic_manifest.json`

### `output/tables/diagnostics/sq2_dii/` (1)

- `output/tables/diagnostics/sq2_dii/sq2_dii_diagnostic_manifest.json`

### `output/tables/diagnostics/` (2)

- `output/tables/diagnostics/sq2_eta_diagnostics_manifest.json`
- `output/tables/diagnostics/sq2_hls_mandatory_points_manifest.json`

### `output/tables/diagnostics/sq2_hls_mc/` (4)

- `output/tables/diagnostics/sq2_hls_mc/e7_grid_resolution_manifest.json`
- `output/tables/diagnostics/sq2_hls_mc/e8_bandwidth_constant_manifest.json`
- `output/tables/diagnostics/sq2_hls_mc/e9_step2_multiplier_manifest.json`
- `output/tables/diagnostics/sq2_hls_mc/sq2_hls_mc_manifest.json`

### `output/tables/diagnostics/sq2_sample_delta/` (1)

- `output/tables/diagnostics/sq2_sample_delta/sq2_sample_delta_manifest.json`

### `output/tables/figures/` (1)

- `output/tables/figures/figures_manifest.json`

### `output/tables/nfip_long_run/` (1)

- `output/tables/nfip_long_run/provenance.json`

### `output/tables/nri/` (1)

- `output/tables/nri/nri_manifest.json`

### `output/tables/sq1/appendix/` (1)

- `output/tables/sq1/appendix/sq1_choi_appendix_manifest.json`

### `output/tables/sq1/` (4)

- `output/tables/sq1/sq1_income_basis_manifest.json`
- `output/tables/sq1/sq1_primary_manifest.json`
- `output/tables/sq1/sq1_response_link_manifest.json`
- `output/tables/sq1/sq1_robustness_manifest.json`

### `output/tables/sq1_B25119/` (2)

- `output/tables/sq1_B25119/sq1_primary_manifest.json`
- `output/tables/sq1_B25119/sq1_robustness_manifest.json`

### `output/tables/sq2/` (5)

- `output/tables/sq2/sq2_indicators_manifest.json`
- `output/tables/sq2/sq2_regime_coefficients_manifest.json`
- `output/tables/sq2/sq2_robustness_manifest.json`
- `output/tables/sq2/sq2_slopes_manifest.json`
- `output/tables/sq2/threshold_h3_manifest.json`

### `output/tables/sq3/appendix/mandatory_purchase/` (1)

- `output/tables/sq3/appendix/mandatory_purchase/sq3_mandatory_purchase_manifest.json`

### `output/tables/sq3/appendix/` (1)

- `output/tables/sq3/appendix/sq3_fiar_decomposition_manifest.json`

### `output/tables/sq3/crs/` (1)

- `output/tables/sq3/crs/sq3_crs_context_manifest.json`

### `output/tables/sq3/` (3)

- `output/tables/sq3/sq3_equity_manifest.json`
- `output/tables/sq3/sq3_figures_manifest.json`
- `output/tables/sq3/sq3_robustness_manifest.json`

### `output/tables/validation/` (1)

- `output/tables/validation/hansen_replication.manifest.json`

### `tests/baseline/` (2)

- `tests/baseline/BASELINE_MANIFEST.json`
- `tests/baseline/README.md`

### `tests/baseline/sq1_current/` (2)

- `tests/baseline/sq1_current/MANIFEST.sha256`
- `tests/baseline/sq1_current/README.md`

### `tests/baseline/sq1_current/artefacts/output/tables/sq1/appendix/` (1)

- `tests/baseline/sq1_current/artefacts/output/tables/sq1/appendix/sq1_choi_appendix_manifest.json`

### `tests/baseline/sq1_current/artefacts/output/tables/sq1/` (4)

- `tests/baseline/sq1_current/artefacts/output/tables/sq1/sq1_income_basis_manifest.json`
- `tests/baseline/sq1_current/artefacts/output/tables/sq1/sq1_primary_manifest.json`
- `tests/baseline/sq1_current/artefacts/output/tables/sq1/sq1_response_link_manifest.json`
- `tests/baseline/sq1_current/artefacts/output/tables/sq1/sq1_robustness_manifest.json`

### `tests/baseline/sq1_current/artefacts/output/tables/sq1_B25119/` (2)

- `tests/baseline/sq1_current/artefacts/output/tables/sq1_B25119/sq1_primary_manifest.json`
- `tests/baseline/sq1_current/artefacts/output/tables/sq1_B25119/sq1_robustness_manifest.json`

### `tests/baseline/sq2_current/` (1)

- `tests/baseline/sq2_current/MANIFEST.json`

### `tests/baseline/sq2_current/artefacts/output/tables/sq2/` (2)

- `tests/baseline/sq2_current/artefacts/output/tables/sq2/sq2_indicators_manifest.json`
- `tests/baseline/sq2_current/artefacts/output/tables/sq2/sq2_robustness_manifest.json`

### `tests/fixtures/` (1)

- `tests/fixtures/sample_manifest.txt`
