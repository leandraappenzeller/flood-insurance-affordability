# Raw inputs — provenance register

Generated 2026-08-25T10:17:42+00:00 by `python scripts/raw_inputs_provenance_fetch.py --staging DIR --main-tree DIR`. The script was retired on 2026-11-03 (commit `fc692f2`); the table and notes below are now maintained by hand. It describes the raw files of that retrieval run (data/raw/ is not tracked); the commit is the one that adds this version.

Corrected by hand: the rows, values and notes are those of the run above; the text around the table is maintained with it.

This register records the retrieval date, URL, sha256 and size of every raw input
other than the NFIP extract. The NFIP extract's own record is written by `scripts/nfip_v2_provenance_pull.py`
into `data/provenance.json` and its staging sidecar.

A row marked **no** was not replaced. Re-fetching is not the same as
replacing: a published vintage that no longer reproduces is an author decision,
not a download. The last column compares, per source:

- ACS tables: the re-pull with the frozen copy in `data/raw/`, by the six value checks
  documented in the module docstring of the retired `scripts/raw_inputs_provenance_fetch.py`
  (git history before `fc692f2`);
- relationship files and the NRI table: the sha256 of the download with the value fixed
  in the retired script (git history before `fc692f2`). A relationship file's note also
  compares the local frozen copy; when the NRI download fails, the local frozen copy is
  hashed instead.

| file | URL | version | retrieval date (UTC) | sha256 | size (bytes) | matches reference |
|---|---|---|---|---|---|---|
| `data/raw/NRI_Table_CensusTracts.csv` | https://hazards.fema.gov/nri/Content/StaticDocuments/DataDownload//NRI_Table_CensusTracts/NRI_Table_CensusTracts.zip | NRI v1.20.0 | 2026-08-25T10:17:42+00:00 | `b9ba20ec2aaa9586d1d214e202d276c4320d237feb8311c02fed26581111e65d` | 634,219,534 | UPSTREAM_UNREACHABLE_LOCAL_VERIFIED |
| `data/raw/acs22_cousub22_tract22_st09.txt` | https://www2.census.gov/geo/docs/maps-data/data/rel2022/acs22_cousub22_tract22_st09.txt | rel2022 | 2026-08-25T10:17:40+00:00 | `e3ed94f81229c0dd6bf5afb75922d60cc76020dce8becd4830db43ae9ff52591` | 136,368 | yes |
| `data/raw/acs_B01001_2023.parquet` | https://api.census.gov/data/2023/acs/acs5 | ACS 5-year 2023 | 2026-08-25T10:17:04+00:00 | `5d15c69f51c9dca2e65ba34da722a69b9ecf1333e8a63794c2531e8358d811ab` | 1,579,913 | yes |
| `data/raw/acs_B01001_2024.parquet` | https://api.census.gov/data/2024/acs/acs5 | ACS 5-year 2024 | 2026-08-25T10:17:36+00:00 | `c2a134bae987ef033b8718b1b11b460a9e400fa7f3dd194509762d43fe589bec` | 1,580,862 | yes |
| `data/raw/acs_B03002_2023.parquet` | https://api.census.gov/data/2023/acs/acs5 | ACS 5-year 2023 | 2026-08-25T10:17:01+00:00 | `9c80ee87a754832757c996c0d06722003362ee9c71968c1c025fb74608247e63` | 2,254,497 | yes |
| `data/raw/acs_B03002_2024.parquet` | https://api.census.gov/data/2024/acs/acs5 | ACS 5-year 2024 | 2026-08-25T10:17:33+00:00 | `b0c969c017148f47d5d0da6a558db42f67d171843a7ee34b6a6f5cd82e857602` | 2,256,217 | yes |
| `data/raw/acs_B17001_2023.parquet` | https://api.census.gov/data/2023/acs/acs5 | ACS 5-year 2023 | 2026-08-25T10:16:44+00:00 | `310c68c800f46015112483ffa31e61a823e94b2170d0d5568cdc8950e3f312ea` | 1,715,961 | yes |
| `data/raw/acs_B17001_2024.parquet` | https://api.census.gov/data/2024/acs/acs5 | ACS 5-year 2024 | 2026-08-25T10:17:16+00:00 | `4c1bc2fe3e5e4e1557282a38a53a4325434f9e523e80ae21d608c619805878cb` | 1,716,960 | yes |
| `data/raw/acs_B19001_2023.parquet` | https://api.census.gov/data/2023/acs/acs5 | ACS 5-year 2023 | 2026-08-25T10:16:37+00:00 | `1e606e3b723d112a848849f5f13ba605c05435d4268a3476f9112fdaa39193cf` | 3,335,367 | yes |
| `data/raw/acs_B19001_2024.parquet` | https://api.census.gov/data/2024/acs/acs5 | ACS 5-year 2024 | 2026-08-25T10:17:08+00:00 | `4aedb2989b90006c8e3fe45fb826c73f39ea9d3e429b4c60fcb6d8f18f0fb1c4` | 3,334,602 | yes |
| `data/raw/acs_B19013_2023.parquet` | https://api.census.gov/data/2023/acs/acs5 | ACS 5-year 2023 | 2026-08-25T10:16:35+00:00 | `a476890e2c5a16b889d2aaffae480224ebf6017a8dcd0d2b61846fba03517142` | 2,647,092 | yes |
| `data/raw/acs_B19013_2024.parquet` | https://api.census.gov/data/2024/acs/acs5 | ACS 5-year 2024 | 2026-08-25T10:17:06+00:00 | `2e6ee1e4f8ee7a793ed5d46267710f0541844287408b5a2b79ece5b2ef1e9be0` | 2,390,250 | yes |
| `data/raw/acs_B25003_2023.parquet` | https://api.census.gov/data/2023/acs/acs5 | ACS 5-year 2023 | 2026-08-25T10:16:42+00:00 | `ad19ebcb4489042392434f97c819b42a55db48a4f2c6879d79d5744c394a387c` | 1,825,944 | yes |
| `data/raw/acs_B25003_2024.parquet` | https://api.census.gov/data/2024/acs/acs5 | ACS 5-year 2024 | 2026-08-25T10:17:14+00:00 | `2050cdbe74a75bcbd5264fd8f9f3743f86b3143ac7164e29f5c034f19e40506b` | 1,827,179 | yes |
| `data/raw/acs_B25032_2023.parquet` | https://api.census.gov/data/2023/acs/acs5 | ACS 5-year 2023 | 2026-08-25T10:16:52+00:00 | `4415f27c21e7b44da4033718978d7fbe3c36c42ad142845ae04b52a7eb2263e2` | 2,506,611 | yes |
| `data/raw/acs_B25032_2024.parquet` | https://api.census.gov/data/2024/acs/acs5 | ACS 5-year 2024 | 2026-08-25T10:17:24+00:00 | `095b200d4af77a259097782da9d8ab50d8c5163c71716c7d29692c4939711fa8` | 2,509,499 | yes |
| `data/raw/acs_B25091_2023.parquet` | https://api.census.gov/data/2023/acs/acs5 | ACS 5-year 2023 | 2026-08-25T10:16:46+00:00 | `cca4c006ec6ffc8759a8002fb9dc05460f69958aa6b32193d440c8d028c7768c` | 1,801,994 | yes |
| `data/raw/acs_B25091_2024.parquet` | https://api.census.gov/data/2024/acs/acs5 | ACS 5-year 2024 | 2026-08-25T10:17:18+00:00 | `2dd819811c36277ddabc595e7b32400071875b2e089779cba0ff51a8de23fefd` | 1,803,053 | yes |
| `data/raw/acs_B25118_2023.parquet` | https://api.census.gov/data/2023/acs/acs5 | ACS 5-year 2023 | 2026-08-25T10:16:57+00:00 | `5c97403dd04308b3991922ee7c9bb5018f44afc1bb9cce336b8b23b63d64107c` | 2,886,463 | yes |
| `data/raw/acs_B25118_2024.parquet` | https://api.census.gov/data/2024/acs/acs5 | ACS 5-year 2024 | 2026-08-25T10:17:29+00:00 | `471373c51d99da065dd46e20e25d0dac3a1005a68df4ec8ebe68d8a6f898648c` | 2,891,952 | yes |
| `data/raw/acs_B25119_2023.parquet` | https://api.census.gov/data/2023/acs/acs5 | ACS 5-year 2023 | 2026-08-25T10:16:49+00:00 | `c0b412dfc326bea03302361ea3287d82e4e2a3140d53ecc740daa90174f04342` | 3,791,147 | yes |
| `data/raw/acs_B25119_2024.parquet` | https://api.census.gov/data/2024/acs/acs5 | ACS 5-year 2024 | 2026-08-25T10:17:20+00:00 | `f34e8a547819ecd0e33dbfad036bfaf574d9b46d0cf0d02af27ade7d9b840ab4` | 3,832,962 | yes |
| `data/raw/tab20_tract20_tract10_natl.txt` | https://www2.census.gov/geo/docs/maps-data/data/rel2020/tract/tab20_tract20_tract10_natl.txt | rel2020 | 2026-08-25T10:17:39+00:00 | `3c2ea8e13bf359349cc6ee042980e539d0a8032328ce8c5ae10679b9000e3d17` | 18,686,287 | yes |

## Notes

- `NRI_Table_CensusTracts.csv` — upstream not re-fetched: URLError: <urlopen error [WinError 10054] Eine vorhandene Verbindung wurde vom Remotehost geschlossen>. The download from hazards.fema.gov failed; src/08_NRI.py takes a manual download for that reason. The sha256 recorded here is of the local frozen file, which matches the manifest value. Whether FEMA still publishes NRI v1.20.0 is not verified. https://hazards.fema.gov/nri/data-resources -> URLError ; https://hazards.fema.gov/nri/ -> URLError 
- `acs22_cousub22_tract22_st09.txt` — manifest sha256 e3ed94f81229c0dd6bf5afb75922d60cc76020dce8becd4830db43ae9ff52591 matches; local file matches
- `tab20_tract20_tract10_natl.txt` — manifest sha256 3c2ea8e13bf359349cc6ee042980e539d0a8032328ce8c5ae10679b9000e3d17 matches; local file matches

## Standing notes about the sources

Findings about a source rather than about one fetch. They are kept with the
table and its notes.

- **2026-08-25, CPI-U (BLS series CUUR0000SA0).** The unauthenticated v1 JSON API `api.bls.gov/publicAPI/v1/timeseries/data/CUUR0000SA0` **silently ignores `startyear`/`endyear`**. Asked for 2022 it returned `status: REQUEST_SUCCEEDED` with an `Annual` value of 321.943 — the **2025** annual average — and no 2022 row at all. Right series, right magnitude, success status, wrong year; written into the deflator table it would have deflated every 2022 dollar figure by a 2025 index. The **source of record is the bulk file** `download.bls.gov/pub/time.series/cu/cu.data.1.AllItems`, which labels every row with its own year. Against it, all four rows that pre-dated 2026-08-25 — 1994 = 148.2, 2016 = 240.007, 2023 = 304.702, 2024 = 313.689 — reproduced exactly, and 2022 = 292.655 was taken from it. The year check now lives in `core_io.load_cpi_u`, which validates the series, duplicate years and required years before any stage deflates. Note also that BLS throttles the bulk path hard: a 403 shortly after a successful fetch is a rate limit, not a header problem, and varying the user-agent does not help.

- **2026-11-09, OpenFEMA NFIP v2.** The dataset is no longer listed in `/api/open/v1/DataSets` and `/api/open/v2/FimaNfipPolicies` returns 404, so `scripts/nfip_v2_provenance_pull.py` cannot resolve its bulk URL. The parquet is still served at `https://www.fema.gov/about/reports-and-data/openfema/v2/FimaNfipPoliciesV2.parquet`; the file downloaded there on 2026-11-09 matches the recorded sha256 `99926636a25c017946aab4d4dec27788cd06139b67ebd06577ef0e12e9ff18f4` and the 4,886,972,727-byte size.
- **2026-11-09, NRI v1.20.0.** `hazards.fema.gov` refuses connections. The same v1.20.0 Table/CensusTracts archive is served at `https://www.fema.gov/about/reports-and-data/openfema/nri/v120/NRI_Table_CensusTracts.zip`; the extracted CSV matches the recorded sha256 `b9ba20ec2aaa9586d1d214e202d276c4320d237feb8311c02fed26581111e65d` and the 634,219,534-byte size. The table row above records the original retrieval and is left unchanged.
