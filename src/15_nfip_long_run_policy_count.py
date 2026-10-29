"""Build the national NFIP policies-in-force series, 2009-2025.

The stage counts the national NFIP stock at each calendar year-end as
descriptive context; it tests no hypothesis and computes no equity
quantity. The stock covers every occupancy type, program and jurisdiction,
so it is neither the owner-occupied single-family analysis sample of
00 -> 03 -> 07 (about half of it) nor the tract-level CER. The stage also
builds the owner-SFH median premium 2009-2025 and draws both series as
Figures 2 and 3 of the thesis.

Notes
-----
Run::

    python src/15_nfip_long_run_policy_count.py --allow-dirty
        [--force] [--no-api | --offline] [--api-all-years]

Run after 03, on the primary run only (core_io.PRIMARY_ONLY_STAGES). The
stage refuses a dirty working tree unless --allow-dirty and a stale input
unless --force.

Every year comes from the local extract, which is archived and outlives
the OpenFEMA v2 API (withdrawn 2026-10-15). The API is the independent
cross-check: both sources are counted at 2024-12-31 and 2025-12-31
(GATE_YEARS), and a difference beyond VINTAGE_BRIDGE_MAX_ABS_PCT, fixed
before the comparison, stops the run because the two sources are then not
the same object. Without an API answer for 2025 (--no-api, or an offline
cache without it), 2025 is NA in the count and premium tables. API
responses are cached under data/raw/openfema_v2_api/ and hashed into the
manifest, so the check stays reproducible after the endpoint is gone.

The stage resolves the extract path itself (RAW_RELPATH) because
config.NFIP_PATH points at a directory that does not exist; repairing that
constant belongs to 00_nfip_data_load.py.

The count is SUM(policyCount), FEMA's "insured units in an active status",
not the row count: one condominium association policy can cover up to
1,203 units, and counting rows understates FEMA's published series by
about 20% in every year, while the sum matches it within about 2%. Inside
the SFH universe policyCount is 1 in every year, so SQ1-SQ4 are unaffected;
the stage re-measures this on every run. The in-force rule comes from
07_acs_nfip_match.in_force_predicate through the checked wrapper.

Inputs:

data/processed/nfip_sfh_analysis.parquet
    From 03.
data/raw/FimaNfipPoliciesV2.parquet
    Raw download.
data/reference/cpi_u_reference.csv
    Reference file.
data/reference/fema_policies_in_force_<year>_<year>.csv
    Reference file.
data/reference/nfip_reform_events.csv
    Reference file.

The stage also reads the OpenFEMA v2 API (dataset frozen 2026-06-01) for
the check dates.

Outputs:

output/figures/diagnostics/nfip_policies_in_force_<year>_<year>.png
output/figures/diagnostics/nfip_sfh_median_premium_<year>_<year>.png
output/tables/pipeline/nfip_long_run/nfip_long_run_policy_count_manifest.json
output/tables/pipeline/nfip_long_run/nfip_policies_in_force_<year>_<year>.csv
output/tables/pipeline/nfip_long_run/nfip_policies_in_force_validation_<year>_<year>.csv
output/tables/pipeline/nfip_long_run/nfip_sfh_median_premium_<year>_<year>.csv

The checks stop the run or warn and print their numbers to the log; they
write no table. This stage, not 13, draws Figures 2 and 3.

Log output/logs/nfip_long_run_policy_count.log.
"""

# #####################################################################
# 1  IMPORTS
# #####################################################################
from __future__ import annotations

import argparse
import http.client
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import duckdb
import pandas as pd

import core_io
import core_stats
import labels as GL
import nfip_universes
from config import IN_FORCE_MODE, IN_FORCE_SNAPSHOT_MONTH_DAY

# 07 holds the project's single in-force definition; this file reaches it only
# through the wrapper in section 5.
_MATCH = core_io.load_sibling("07_acs_nfip_match.py", "_longrun_match")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Data and output root. It equals BASE_DIR unless FIA_PAIR is set; then
# data/processed, output/tables and output/logs move under the pass tree,
# and BASE_DIR still names the repository (core_io.run_root).
RUN_ROOT: str = core_io.run_root()

# #####################################################################
# 2  PROVENANCE
# #####################################################################
ANALYSIS_NAME: str = ("national NFIP policies in force at calendar-year-end "
                      "snapshots, 2009-2025 (descriptive context)")
LOG_PATH: str = os.path.join("output", "logs", "nfip_long_run_policy_count.log")
OUT_MANIFEST: str = os.path.join("output", "tables", "pipeline", "nfip_long_run",
                                 "nfip_long_run_policy_count_manifest.json")
OUT_DIR: str = os.path.join("output", "tables", "pipeline", "nfip_long_run")
FIG_DIR: str = os.path.join("output", "figures", "diagnostics")
# The median annual premium of owner-occupied single-family policies.
SFH_PREMIUM_TABLE: str = "nfip_sfh_median_premium_2009_2025.csv"
SFH_PREMIUM_FIG: str = "nfip_sfh_median_premium_2009_2025.png"
# Policies in force 1978-2025 as one line: FEMA's published counts to 2008,
# this stage's series from 2009.
LONG_RUN_TABLE: str = "nfip_policies_in_force_1978_2025.csv"
LONG_RUN_FIG: str = "nfip_policies_in_force_1978_2025.png"

# #####################################################################
# 3  CONSTANTS
# #####################################################################

# The local raw extract, relative to the repository root (config.NFIP_PATH is
# stale; see the module docstring).
RAW_RELPATH: str = os.path.join("data", "raw", "FimaNfipPoliciesV2.parquet")

# --- the SFH median premium ----------------------------------------------------
#: 03's analysis file: the 2023/2024 reference the SFH median must reproduce.
ANALYSIS_RELPATH: str = os.path.join("data", "processed", core_io.NFIP_ANALYSIS_FILENAME)
#: The CPI-U annual averages (BLS CUUR0000SA0), the series 03, 09 and 13 deflate with.
CPI_RELPATH: str = core_io.CPI_U_REFERENCE_PATH
#: The universe: the owner-occupied single-family predicate stages 00 and 03 apply.
SFH_UNIVERSE: str = "owner_sfh"
#: Real values are stated in this year's dollars (core_stats.deflate_to).
SFH_PREMIUM_REAL_YEAR: int = 2024
#: The real-dollar median premium column of the published table.
SFH_PREMIUM_REAL_COLUMN: str = f"median_premium_real_{SFH_PREMIUM_REAL_YEAR}"
#: The years whose median must equal 03's file exactly (the years it holds).
SFH_PREMIUM_CHECK_YEARS: tuple[int, ...] = (2023, 2024)
#: Table 05 reports these for the FIAR sample only (09 joins the retained tracts).
TABLE05_POLICY_LEVEL_MEDIAN: dict[int, float] = {2023: 797.0, 2024: 907.0}
#: CBO (2017) p. 19: the 2016 median premium of primary single-family non-condo
#: policies at 31 August 2016 - a cross-check note, not an input.
CBO_2016_MEDIAN_PREMIUM: float = 450.0
#: The snapshot year that cross-check note is attached to.
CBO_2016_MEDIAN_PREMIUM_YEAR: int = 2016
#: The snapshot year of the counting-unit diagnostics in main (the primary year).
COUNTING_UNIT_YEAR: int = 2024

# The first year OpenFEMA v2 supports: the dataset's declared coverage, not a
# tuning parameter. The local extract holds no record effective before
# 2009-01-01, so the stage emits no row for earlier years rather than a zero
# that would read as a measurement.
FIRST_OBSERVABLE_YEAR: int = 2009
FIRST_OBSERVABLE_REASON: str = (
    "OpenFEMA v2 declares its temporal coverage as 'Beginning January 1, 2009 "
    "(ongoing)'; FEMA states it does not hold complete policy records from "
    "before 2009 because of data-retention policy then in force.")

# The requested range, carried into every output so a reader sees which years
# were asked for and which could be answered.
REQUESTED_YEARS: tuple[int, ...] = tuple(range(2009, 2026))
# Earlier years, documented in the outputs but not computed.
NOT_OBSERVABLE_YEARS: tuple[int, ...] = tuple(range(2000, 2009))

INDEX_BASE_YEAR: int = 2009

# FEMA, "Total Policies in Force by Calendar Year", measured at calendar
# year-end. The page was retired from fema.gov during 2020; the values come
# from the Internet Archive capture of 2020-06-01, whose own "Last Updated"
# stamp is 05/08/2020. The tracked reference FEMA_PIF_RELPATH holds the whole
# table, 1978-2018, and is the values' only home. The validation reads the
# overlap with the microdata, 2009-2018; the long-run figure alone draws
# 1978-2008.
FEMA_PIF_RELPATH: str = os.path.join("data", "reference",
                                     "fema_policies_in_force_1978_2018.csv")
#: The reform events the long-run figure marks (dates, labels, citations).
REFORM_EVENTS_RELPATH: str = os.path.join("data", "reference", "nfip_reform_events.csv")
#: The validation years: FEMA's published series overlaps the microdata here.
FEMA_VALIDATION_YEARS: tuple[int, ...] = tuple(range(2009, 2019))


def fema_published_pif(base_dir: str,
                       years: tuple[int, ...] = FEMA_VALIDATION_YEARS) -> dict[int, int]:
    """Return FEMA's published year-end counts, read from the reference file.

    Parameters
    ----------
    base_dir : str
        Repository root.
    years : tuple of int, default FEMA_VALIDATION_YEARS
        Years to return.

    Returns
    -------
    dict
        Policies in force by year.
    """
    t = pd.read_csv(os.path.join(base_dir, FEMA_PIF_RELPATH))
    t = t[t["year"].isin(years)]
    return {int(y): int(v) for y, v in zip(t["year"], t["policies_in_force"], strict=True)}


FEMA_PUBLISHED_PIF: dict[int, int] = fema_published_pif(BASE_DIR)
FEMA_PUBLISHED_SOURCE: str = (
    "FEMA, 'Total Policies in Force by Calendar Year', "
    "https://www.fema.gov/total-policies-force-calendar-year "
    "(page since retired; Internet Archive capture 2020-06-01, "
    "page 'Last Updated: 05/08/2020'). Measured at calendar year-end.")

# The 50 states plus the District of Columbia, as propertyState codes. The
# stage reports both jurisdiction totals rather than choosing one silently;
# FEMA's published series matches the all-jurisdiction total more closely,
# which is evidence about what that series counts.
# The split string is kept on purpose (SIM905): 51 codes read as a list here.
STATES_50_DC: frozenset[str] = frozenset(
    "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN "  # noqa: SIM905
    "MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA "
    "WV WI WY".split())
TERRITORIES: frozenset[str] = frozenset({"PR", "VI", "GU", "AS", "MP"})

# --- the source-vintage gate -------------------------------------------------
# The gate was fixed before the bridge was computed, so it cannot be chosen
# after seeing the answer. The series is read for year-over-year movement, and
# its smallest absolute year-over-year change is 0.16 percentage points. A
# vintage difference an order of magnitude below that cannot change the sign
# or size of any such reading, so it is not a version break; a larger one
# stops the run.
VINTAGE_BRIDGE_YEAR: int = 2024
#: The last requested year: taken from the extract and published only behind
#: its own local-vs-API check at its snapshot date.
LAST_YEAR: int = REQUESTED_YEARS[-1]
#: The two dates both sources are compared at, each against the same tolerance.
GATE_YEARS: tuple[int, ...] = (VINTAGE_BRIDGE_YEAR, LAST_YEAR)
VINTAGE_BRIDGE_MAX_ABS_PCT: float = 0.10
VINTAGE_BRIDGE_RATIONALE: str = (
    "Gate fixed before the bridge was computed. The series is read for "
    "year-over-year movement and its smallest |YoY| is 0.16 pp; a vintage "
    "difference below 0.10% cannot alter the sign or magnitude of any such "
    "reading, so it is a revision rather than a version break.")

# --- OpenFEMA API ------------------------------------------------------------
API_BASE: str = "https://www.fema.gov/api/open/v2/FimaNfipPolicies"
API_DATASET: str = "FimaNfipPolicies"
API_VERSION: int = 2
API_UA: str = "Mozilla/5.0 (research; ETH Zurich masters thesis, NFIP descriptive series)"
API_PAGE: int = 10000
API_TIMEOUT: int = 420
# The endpoint sheds load with HTTP 503 under sustained querying, so the client
# both throttles and retries. With 6 tries and a 60 s backoff ceiling a single
# year's run was shed mid-pass; the throttle prevents the burst that provokes
# the shedding.
API_TRIES: int = 9
API_MAX_BACKOFF: float = 120.0
API_MIN_INTERVAL_S: float = 0.35
API_CACHE_RELPATH: str = os.path.join("data", "raw", "openfema_v2_api",
                                      "nfip_snapshot_partitions.json")
# Months of effective-date history each snapshot is partitioned over. NFIP terms
# are annual, but the Flood Insurance Application also offers a 3-year term, so a
# policy effective up to three years before a snapshot can still be in force at
# it. 48 months covers that with a year to spare; OpenFemaClient.snapshot checks
# the coverage against an independent total.
API_LOOKBACK_MONTHS: int = 48
# Wall-clock budget for the optional cross-check years (--api-all-years). The
# required years are outside it: they must succeed or stop the run.
API_OPTIONAL_BUDGET_S: float = 900.0


# #####################################################################
# 4  STAGE INPUTS
# #####################################################################

def stage_inputs(base_dir: str) -> list[core_io.StageInput]:
    """Return every repository file this stage reads.

    Parameters
    ----------
    base_dir : str
        Repository root.

    Returns
    -------
    list of core_io.StageInput
        The local OpenFEMA extract, 03's analysis file, the CPI-U reference,
        FEMA's published counts and the reform events.

    Notes
    -----
    The extract has no depends_on: it is a downloaded OpenFEMA release, so
    no artefact in the repository can supersede it. The API is not a file;
    the manifest records its identity and the digest of the response cache.
    """
    raw = os.path.join(base_dir, RAW_RELPATH)
    return [
        core_io.StageInput(
            path=raw,
            produced_by="(downloaded from OpenFEMA - FimaNfipPoliciesV2)"),
        # The reference for the 2023/2024 SFH median, and the deflator.
        core_io.StageInput(
            path=os.path.join(base_dir, ANALYSIS_RELPATH),
            produced_by="03_nfip_filters_applied.py", depends_on=(raw,)),
        core_io.StageInput(
            path=os.path.join(base_dir, CPI_RELPATH),
            produced_by="(tracked; BLS CPI-U annual averages, scripts/cpi_u_fetch.py)"),
        # The validation counts 2009-2018 and the long-run figure.
        core_io.StageInput(
            path=os.path.join(base_dir, FEMA_PIF_RELPATH),
            produced_by="(tracked; FEMA's published counts 1978-2018, archived page)"),
        core_io.StageInput(
            path=os.path.join(base_dir, REFORM_EVENTS_RELPATH),
            produced_by="(tracked; the reform events of the chapter 2 figure)"),
    ]


# #####################################################################
# 5  THE IN-FORCE RULE  (one wrapper, checked, used at every site)
# #####################################################################

#: 07's checked in-force wrapper, the only copy. The name stays, so the call
#: sites below and the callers outside this file keep reading it.
_in_force_sql = _MATCH.in_force_sql_checked


def _require_snapshot_mode() -> None:
    """Stop unless the in-force mode is the point-in-time snapshot.

    Raises
    ------
    RuntimeError
        If config.IN_FORCE_MODE is not "snapshot".

    Notes
    -----
    Under "window" the same code would count policy terms and call the
    result a stock.
    """
    if IN_FORCE_MODE != "snapshot":
        raise RuntimeError(
            f"15_nfip_long_run_policy_count requires config.IN_FORCE_MODE == "
            f"'snapshot'; it is {IN_FORCE_MODE!r}. This stage reports a "
            f"point-in-time stock, which the annual window does not define.")


def _api_snapshot_filter(year: int) -> str:
    """Return the in-force rule for one snapshot year as an OData filter.

    Parameters
    ----------
    year : int
        Snapshot year.

    Returns
    -------
    str
        The OData filter.

    Raises
    ------
    RuntimeError
        If the canonical SQL predicate lacks a clause the translation uses.

    Notes
    -----
    The OpenFEMA API speaks OData, not SQL. To keep the two syntaxes from
    drifting, the function fetches the canonical SQL predicate from the
    checked wrapper and checks that it carries the same snapshot date,
    conditions and cancellation handling. A change in 07 or config that the
    translation does not follow then stops the run instead of letting the
    API answer a different question.
    """
    _require_snapshot_mode()
    d = _MATCH.in_force_snapshot_date(year)
    sql = " ".join(_in_force_sql(year).split())          # normalise whitespace

    clauses = [f"policyEffectiveDate <= DATE '{d}'",
               f"policyTerminationDate > DATE '{d}'"]
    odata = (f"policyEffectiveDate le '{d}T00:00:00.000Z'"
             f" and policyTerminationDate gt '{d}T00:00:00.000Z'")

    cancels = "cancellationDateOfFloodPolicy" in sql
    if cancels:
        clauses.append(f"OR cancellationDateOfFloodPolicy > DATE '{d}'")
        odata += (f" and (cancellationDateOfFloodPolicy eq null"
                  f" or cancellationDateOfFloodPolicy gt '{d}T00:00:00.000Z')")

    missing = [c for c in clauses if c not in sql]
    if missing:
        raise RuntimeError(
            "the OData translation of the in-force rule no longer matches the "
            "canonical SQL predicate. Missing clause(s):\n"
            + "\n".join(f"    {c}" for c in missing)
            + f"\n  canonical SQL: {sql}\n  OData built:   {odata}\n"
              "  Update _api_snapshot_filter to follow 07, or stop using the API.")
    return odata


def _eff_window_odata(start: str, end: str) -> str:
    """Return an OData clause restricting the effective date to a window.

    Parameters
    ----------
    start : str
        First day of the window, ISO date, included.
    end : str
        Day after the window, ISO date, excluded.

    Returns
    -------
    str
        The clause, starting with " and ".
    """
    return (f" and policyEffectiveDate ge '{start}T00:00:00.000Z'"
            f" and policyEffectiveDate lt '{end}T00:00:00.000Z'")


def month_windows(year: int, months_back: int) -> list[tuple[str, str]]:
    """Return half-open month windows that end with December of a year.

    Parameters
    ----------
    year : int
        Year of the last month.
    months_back : int
        Number of months.

    Returns
    -------
    list of tuple of str
        The (start, end) ISO dates of each window, ascending; end is the
        first day of the next month.
    """
    out: list[tuple[str, str]] = []
    y, m = year, 12
    for _ in range(months_back):
        ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
        out.append((f"{y}-{m:02d}-01", f"{ny}-{nm:02d}-01"))
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    return sorted(out)


# #####################################################################
# 6  THE OPENFEMA API CLIENT
# #####################################################################

class OpenFemaClient:
    """Read the OpenFEMA v2 policy endpoint with retries and a disk cache.

    The client caches every result by query: the API is slow and
    rate-limited, a re-run must not depend on the service, and after the
    endpoint's withdrawal the cache is the only way to reproduce the API
    figures.

    Parameters
    ----------
    cache_path : str
        JSON file of cached responses.
    offline : bool, default False
        Answer from the cache only; a cache miss raises RuntimeError.
    """

    def __init__(self, cache_path: str, offline: bool = False) -> None:
        """Load the response cache if it exists and reset the counters.

        Parameters
        ----------
        cache_path : str
            JSON file of cached responses.
        offline : bool, default False
            Answer from the cache only.
        """
        self.cache_path = cache_path
        self.offline = offline
        self.requests = 0
        self.cache_hits = 0
        self.cache: dict[str, object] = {}
        self._last_call = 0.0
        if os.path.exists(cache_path):
            with open(cache_path, encoding="utf-8") as fh:
                self.cache = json.load(fh)

    # --- plumbing ---------------------------------------------------------
    def _get(self, params: dict[str, str]) -> dict:
        """Send one throttled GET request, retrying network failures.

        Parameters
        ----------
        params : dict
            OData query parameters.

        Returns
        -------
        dict
            The decoded JSON body.

        Raises
        ------
        RuntimeError
            If every one of API_TRIES attempts fails.

        Notes
        -----
        Only network, HTTP, timeout and decode failures are retried, with
        exponential backoff up to API_MAX_BACKOFF; any other exception is a
        bug and propagates at once.
        """
        url = API_BASE + "?" + urllib.parse.urlencode(params)
        delay, last = 4.0, "no attempt made"
        for attempt in range(API_TRIES):
            gap = API_MIN_INTERVAL_S - (time.time() - self._last_call)
            if gap > 0:
                time.sleep(gap)
            try:
                req = urllib.request.Request(url, headers={"User-Agent": API_UA})
                with urllib.request.urlopen(req, timeout=API_TIMEOUT) as resp:
                    body = json.loads(resp.read().decode("utf-8"))
                self.requests += 1
                self._last_call = time.time()
                return body
            except (OSError, ValueError, http.client.HTTPException) as exc:
                self._last_call = time.time()
                code = getattr(exc, "code", None)
                last = f"{type(exc).__name__}{f' {code}' if code else ''}"
                if attempt < API_TRIES - 1:
                    time.sleep(delay)
                    delay = min(delay * 2, API_MAX_BACKOFF)
        raise RuntimeError(
            f"OpenFEMA API failed after {API_TRIES} attempts ({last}).\n    {url}\n"
            f"  The endpoint sheds load under sustained querying. Everything "
            f"already fetched is in the cache, so re-running resumes rather than "
            f"restarts; --no-api produces the local-extract years only.")

    def _cached(self, key: str, fn):
        """Return the cached value of a query, computing and storing it on a miss.

        Parameters
        ----------
        key : str
            Cache key of the query.
        fn : callable
            Function without arguments that computes the value.

        Returns
        -------
        object
            The cached or computed value.

        Raises
        ------
        RuntimeError
            If the client is offline and the cache has no entry for `key`.
        """
        if key in self.cache:
            self.cache_hits += 1
            return self.cache[key]
        if self.offline:
            raise RuntimeError(
                f"--offline was requested but the API cache has no entry for:\n"
                f"    {key}\n  Run once without --offline to populate the cache.")
        value = fn()
        self.cache[key] = value
        return value

    def save(self) -> None:
        """Write the response cache to its JSON file.

        The file gets sorted keys and LF line endings; the directory is
        created if needed.
        """
        os.makedirs(os.path.dirname(self.cache_path), exist_ok=True)
        with open(self.cache_path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(self.cache, fh, indent=1, sort_keys=True)

    # --- queries ----------------------------------------------------------
    def count(self, filt: str) -> int:
        """Return the number of records that match a filter.

        One cheap, cached request.

        Parameters
        ----------
        filt : str
            OData filter.

        Returns
        -------
        int
            The record count the API reports.
        """
        def _run() -> int:
            body = self._get({"$inlinecount": "allpages", "$top": "1",
                              "$select": "id", "$filter": filt})
            return int(body["metadata"]["count"])
        return int(self._cached("count|" + filt, _run))

    def sum_extra_units(self, filt: str, expected_rows: int) -> int:
        """Return the sum of policyCount - 1 over the records of a filter.

        Parameters
        ----------
        filt : str
            OData filter, already restricted to policyCount > 1.
        expected_rows : int
            Record count the API reported for `filt`.

        Returns
        -------
        int
            The extra insured units beyond one per record.

        Raises
        ------
        RuntimeError
            If the page walk does not return `expected_rows` records.

        Notes
        -----
        The function pages through the records and checks the page walk
        against the reported count, because a short read would undercount
        the stock without notice.
        """
        def _run() -> int:
            values: list[int] = []
            skip = 0
            while True:
                params = {"$top": str(API_PAGE), "$select": "policyCount",
                          "$orderby": "id", "$filter": filt}
                if skip:
                    params["$skip"] = str(skip)
                recs = self._get(params).get(API_DATASET, [])
                values.extend(int(r["policyCount"]) for r in recs)
                if len(recs) < API_PAGE:
                    break
                skip += API_PAGE
            if len(values) != expected_rows:
                raise RuntimeError(
                    f"paged {len(values)} rows but the API counted {expected_rows} "
                    f"for the same filter. Refusing to sum an incomplete page walk.\n"
                    f"    {filt}")
            return sum(v - 1 for v in values)
        return int(self._cached(f"extra|{expected_rows}|" + filt, _run))

    def snapshot(self, year: int) -> dict[str, object]:
        """Return one year's national stock from the API, with its coverage proof.

        Parameters
        ----------
        year : int
            Snapshot year.

        Returns
        -------
        dict
            The keys year, snapshot_date, active_rows, policies_in_force,
            rows_policycount_gt1, extra_units_from_policycount and
            partition_residual_rows.

        Raises
        ------
        RuntimeError
            If the month partition leaves active records uncovered.

        Notes
        -----
        SUM(policyCount) = COUNT(*) + sum(policyCount - 1 | policyCount > 1).
        The API does not scan `policyCount gt 1` across the whole table, but
        it does inside an effective-date window, so the method partitions the
        snapshot by month and adds up the parts. It then checks the partition
        sum against an independent total for the same snapshot; agreement
        shows that the windows covered every active record.
        """
        base = _api_snapshot_filter(year)
        total_rows = self.count(base)

        rows_in_parts = 0
        extra_units = 0
        n_pc_gt1 = 0
        for start, end in month_windows(year, API_LOOKBACK_MONTHS):
            win = base + _eff_window_odata(start, end)
            n = self.count(win)
            if n == 0:
                continue
            rows_in_parts += n
            gt1 = self.count(win + " and policyCount gt 1")
            if gt1:
                n_pc_gt1 += gt1
                extra_units += self.sum_extra_units(win + " and policyCount gt 1", gt1)

        uncovered = total_rows - rows_in_parts
        if uncovered != 0:
            raise RuntimeError(
                f"{year}-12-31: the {API_LOOKBACK_MONTHS}-month effective-date "
                f"partition covered {rows_in_parts:,} of {total_rows:,} active "
                f"records, leaving {uncovered:,} unaccounted for. Widen "
                f"API_LOOKBACK_MONTHS; do not publish a partial sum.")
        return {
            "year": year,
            "snapshot_date": _MATCH.in_force_snapshot_date(year),
            "active_rows": total_rows,
            "policies_in_force": total_rows + extra_units,
            "rows_policycount_gt1": n_pc_gt1,
            "extra_units_from_policycount": extra_units,
            "partition_residual_rows": uncovered,
        }


# #####################################################################
# 7  THE LOCAL EXTRACT  (one pass over the parquet, all years at once)
# #####################################################################

def local_series(con: duckdb.DuckDBPyConnection, raw_sql_path: str,
                 years: tuple[int, ...] | list[int]) -> pd.DataFrame:
    """Count active rows and policyCount per jurisdiction and year in one scan.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Open DuckDB connection.
    raw_sql_path : str
        Path of the extract in SQL form (forward slashes).
    years : tuple of int or list of int
        Snapshot years.

    Returns
    -------
    pandas.DataFrame
        One row per propertyState and year with any active row, with the
        columns propertyState, active_rows, policies_in_force and year.

    Notes
    -----
    The parquet is 4.7 GB. The snapshot conditions are independent column
    comparisons, so one grouped aggregate evaluates all years as FILTER
    clauses instead of scanning the file once per year.
    """
    _require_snapshot_mode()
    parts = []
    for y in years:
        pred = _in_force_sql(y)
        parts.append(
            f"COUNT(*) FILTER (WHERE {pred}) AS rows_{y}, "
            f"SUM(policyCount) FILTER (WHERE {pred}) AS pc_{y}")
    sql = ("SELECT COALESCE(propertyState, '(null)') AS propertyState, "
           + ", ".join(parts)
           + f" FROM read_parquet('{raw_sql_path}') GROUP BY 1")
    wide = con.execute(sql).df()

    frames = []
    for y in years:
        f = wide[["propertyState", f"rows_{y}", f"pc_{y}"]].copy()
        f.columns = ["propertyState", "active_rows", "policies_in_force"]
        f["year"] = y
        frames.append(f[f.active_rows > 0])
    out = pd.concat(frames, ignore_index=True)
    out["policies_in_force"] = out["policies_in_force"].fillna(0).astype("int64")
    out["active_rows"] = out["active_rows"].astype("int64")
    return out


def national_from_jurisdictions(juris: pd.DataFrame) -> pd.DataFrame:
    """Collapse the per-jurisdiction counts to national totals and scope splits.

    Parameters
    ----------
    juris : pandas.DataFrame
        Output of `local_series`.

    Returns
    -------
    pandas.DataFrame
        One row per year: the all-jurisdiction totals, the 50 states + DC
        and territory splits, and the jurisdictions present or missing.
    """
    def _scope(df: pd.DataFrame, keep) -> pd.Series:
        sub = df[df.propertyState.isin(keep)]
        return pd.Series({"active_rows": int(sub.active_rows.sum()),
                          "policies_in_force": int(sub.policies_in_force.sum())})

    rows = []
    for y, g in juris.groupby("year"):
        all_j = _scope(g, set(g.propertyState))
        dc50 = _scope(g, STATES_50_DC)
        terr = _scope(g, TERRITORIES)
        rows.append({
            "year": int(y),
            "active_rows": all_j.active_rows,
            "policies_in_force": all_j.policies_in_force,
            "policies_in_force_50_states_dc": dc50.policies_in_force,
            "active_rows_50_states_dc": dc50.active_rows,
            "policies_in_force_territories": terr.policies_in_force,
            "active_rows_territories": terr.active_rows,
            "n_states_50_dc_present": int(
                g[g.propertyState.isin(STATES_50_DC)].propertyState.nunique()),
            "states_50_dc_missing": "|".join(
                sorted(STATES_50_DC - set(g.propertyState))),
            "territories_present": "|".join(
                sorted(TERRITORIES & set(g.propertyState))),
            "other_state_codes_present": "|".join(
                sorted(set(g.propertyState) - STATES_50_DC - TERRITORIES)),
        })
    return pd.DataFrame(rows).sort_values("year").reset_index(drop=True)


def counting_unit_diagnostic(con: duckdb.DuckDBPyConnection, raw_sql_path: str,
                             year: int) -> pd.DataFrame:
    """Describe why one row is not one insured unit at one snapshot.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Open DuckDB connection.
    raw_sql_path : str
        Path of the extract in SQL form.
    year : int
        Snapshot year.

    Returns
    -------
    pandas.DataFrame
        The integrity row, the policyCount value distribution and the
        occupancy and condominium structure of the rows with policyCount > 1.

    Notes
    -----
    The diagnostic is descriptive; nothing in it becomes a filter. The
    series counts condominium master policies as the units they insure.
    """
    pred = _in_force_sql(year)
    dist = con.execute(f"""
        SELECT 'value_distribution' AS section,
               CASE WHEN policyCount = 1 THEN '1'
                    WHEN policyCount = 2 THEN '2'
                    WHEN policyCount BETWEEN 3 AND 10 THEN '3-10'
                    WHEN policyCount BETWEEN 11 AND 100 THEN '11-100'
                    ELSE '>100' END AS bucket,
               NULL::SMALLINT AS occupancyType,
               NULL::VARCHAR AS condominiumCoverageTypeCode,
               COUNT(*) AS n_rows, SUM(policyCount)::BIGINT AS sum_policyCount
        FROM read_parquet('{raw_sql_path}') WHERE {pred}
        GROUP BY 1, 2
        ORDER BY CASE bucket WHEN '1' THEN 1 WHEN '2' THEN 2 WHEN '3-10' THEN 3
                             WHEN '11-100' THEN 4 ELSE 5 END""").df()
    struct = con.execute(f"""
        SELECT 'structure_of_policycount_gt1' AS section, '>1' AS bucket,
               occupancyType, condominiumCoverageTypeCode,
               COUNT(*) AS n_rows, SUM(policyCount)::BIGINT AS sum_policyCount
        FROM read_parquet('{raw_sql_path}') WHERE {pred} AND policyCount > 1
        GROUP BY 1, 2, 3, 4 HAVING COUNT(*) >= 100
        ORDER BY sum_policyCount DESC""").df()
    integrity = con.execute(f"""
        SELECT 'integrity' AS section, 'all_active_rows' AS bucket,
               NULL::SMALLINT AS occupancyType, NULL::VARCHAR AS condominiumCoverageTypeCode,
               COUNT(*) AS n_rows, SUM(policyCount)::BIGINT AS sum_policyCount,
               MIN(policyCount) AS min_policyCount, MAX(policyCount) AS max_policyCount,
               SUM(policyCount IS NULL)::BIGINT AS n_null,
               SUM(policyCount = 0)::BIGINT AS n_zero,
               SUM(policyCount < 0)::BIGINT AS n_negative,
               SUM(policyCount <> FLOOR(policyCount))::BIGINT AS n_non_integer,
               SUM(policyCount = 1)::BIGINT AS n_eq_1,
               SUM(policyCount > 1)::BIGINT AS n_gt_1
        FROM read_parquet('{raw_sql_path}') WHERE {pred}""").df()
    out = pd.concat([integrity, dist, struct], ignore_index=True)
    out.insert(0, "snapshot_date", _MATCH.in_force_snapshot_date(year))
    return out


def sfh_where_sql() -> str:
    """Return the owner-SFH universe in the 50 states + DC as one SQL boolean.

    Returns
    -------
    str
        The owner_sfh predicate of nfip_universes (stage 00's occupancy
        selector and stage 03's filters 13-26) and the propertyState
        restriction.
    """
    states = ", ".join(f"'{s}'" for s in sorted(STATES_50_DC))
    return (f"({nfip_universes.occupancy_predicate(SFH_UNIVERSE)})\n"
            f"      AND {nfip_universes.explore_filter_sql(SFH_UNIVERSE, alias='')}\n"
            f"      AND propertyState IN ({states})")


def sfh_safety_check(con: duckdb.DuckDBPyConnection, raw_sql_path: str,
                     years: tuple[int, ...] | list[int]) -> pd.DataFrame:
    """Return the policyCount check inside the thesis SFH universe, per year.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Open DuckDB connection.
    raw_sql_path : str
        Path of the extract in SQL form.
    years : tuple of int or list of int
        Snapshot years.

    Returns
    -------
    pandas.DataFrame
        One row per year with the row count, the policyCount sum and range,
        and count_equals_sum.

    Notes
    -----
    The check guards the existing analyses and is not a historical series:
    it shows that within occupancyType in (1, 11) the row count and the
    insured-unit count coincide, so the national counting-unit finding does
    not reach SQ1-SQ4. No trend is computed from it.
    """
    return _sfh_snapshot_queries(con, raw_sql_path, years, sfh_where=None)[0]


def sfh_safety_and_premium(con: duckdb.DuckDBPyConnection, raw_sql_path: str,
                           years: tuple[int, ...] | list[int]
                           ) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return the SFH safety check and the SFH median premium from one query set.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Open DuckDB connection.
    raw_sql_path : str
        Path of the extract in SQL form.
    years : tuple of int or list of int
        Snapshot years.

    Returns
    -------
    safety : pandas.DataFrame
        The table of `sfh_safety_check`.
    premium : pandas.DataFrame
        One row per year with n_policies_sfh, median_premium_nominal,
        n_building_description_null and the in-force predicate used.

    Notes
    -----
    owner_sfh in the 50 states + DC is a subset of the occupancyType IN
    (1, 11) rows the safety queries select, so FILTER clauses add the
    owner-SFH count, the median policyCost and the count with a NULL
    buildingDescriptionCode (filter 23 keeps those rows) without another
    pass over the extract; `local_series` groups by state and would need
    minutes for a national median. The premium frame carries each year's
    predicate, so `sfh_analysis_medians` asks 03's file under the identical
    condition. owner_sfh keeps the rows 03's quality filters 1-12 drop
    (0.31 % in 2023, 0.07 % in 2024, almost all a NULL censusTract).
    """
    return _sfh_snapshot_queries(con, raw_sql_path, years, sfh_where=sfh_where_sql())


def _sfh_snapshot_queries(con: duckdb.DuckDBPyConnection, raw_sql_path: str,
                          years: tuple[int, ...] | list[int], sfh_where: str | None
                          ) -> tuple[pd.DataFrame, pd.DataFrame | None]:
    """Run the per-snapshot SFH queries, with or without the premium columns.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Open DuckDB connection.
    raw_sql_path : str
        Path of the extract in SQL form.
    years : tuple of int or list of int
        Snapshot years.
    sfh_where : str or None
        SQL boolean of the owner-SFH universe; None skips the premium
        columns.

    Returns
    -------
    safety : pandas.DataFrame
        One row per year with the safety counts and count_equals_sum.
    premium : pandas.DataFrame or None
        The premium frame, or None when `sfh_where` is None.
    """
    rows, prem = [], []
    safety = ["sfh_active_rows", "sfh_sum_policyCount", "min_policyCount",
              "max_policyCount", "n_rows_policycount_ne_1"]
    for y in years:
        pred = _in_force_sql(y)
        extra = ("" if sfh_where is None else
                 f""",
                   COUNT(*) FILTER (WHERE {sfh_where}) AS sfh_n,
                   median(policyCost) FILTER (WHERE {sfh_where}) AS sfh_med,
                   COUNT(*) FILTER (WHERE ({sfh_where})
                                    AND buildingDescriptionCode IS NULL)
                       AS sfh_bdc_null""")
        r = con.execute(f"""
            SELECT COUNT(*) AS sfh_active_rows,
                   SUM(policyCount)::BIGINT AS sfh_sum_policyCount,
                   MIN(policyCount) AS min_policyCount,
                   MAX(policyCount) AS max_policyCount,
                   SUM(policyCount <> 1)::BIGINT AS n_rows_policycount_ne_1{extra}
            FROM read_parquet('{raw_sql_path}')
            WHERE {pred} AND occupancyType IN (1, 11)""").df().iloc[0]
        rows.append({"year": y,
                     "snapshot_date": _MATCH.in_force_snapshot_date(y),
                     **{k: int(r[k]) for k in safety}})
        if sfh_where is not None:
            prem.append({
                "year": y,
                "n_policies_sfh": int(r["sfh_n"]),
                "median_premium_nominal": (float(r["sfh_med"]) if pd.notna(r["sfh_med"])
                                           else float("nan")),
                "n_building_description_null": int(r["sfh_bdc_null"]),
                "predicate": pred,
            })
    out = pd.DataFrame(rows)
    out["count_equals_sum"] = out.sfh_active_rows == out.sfh_sum_policyCount
    return out, (pd.DataFrame(prem) if sfh_where is not None else None)


def sfh_analysis_medians(con: duckdb.DuckDBPyConnection, analysis_sql_path: str,
                         sfh: pd.DataFrame,
                         years: tuple[int, ...] = SFH_PREMIUM_CHECK_YEARS
                         ) -> dict[int, float]:
    """Return the median policyCost of 03's analysis file at each check year.

    The query uses the in-force predicate the scan used, read from `sfh`
    and never rebuilt, and the same 50 states + DC restriction. It runs
    over 03's 2.5M-row file, not a second pass over the extract.

    Parameters
    ----------
    con : duckdb.DuckDBPyConnection
        Open DuckDB connection.
    analysis_sql_path : str
        Path of 03's nfip_sfh_analysis.parquet in SQL form.
    sfh : pandas.DataFrame
        Premium frame of `sfh_safety_and_premium`; its predicate column is
        read.
    years : tuple of int, default SFH_PREMIUM_CHECK_YEARS
        Check years.

    Returns
    -------
    dict
        Median policyCost by year.
    """
    states = ", ".join(f"'{s}'" for s in sorted(STATES_50_DC))
    pred = sfh.set_index("year")["predicate"]
    return {y: float(con.execute(
        f"SELECT median(policyCost) FROM read_parquet('{analysis_sql_path}') "
        f"WHERE ({pred[y]}) AND propertyState IN ({states})").fetchone()[0])
        for y in years}


def assert_sfh_matches_analysis(sfh: pd.DataFrame, reference: dict[int, float]) -> None:
    """Check that the SFH medians equal those of 03's file at the check years.

    Both use the same universe, snapshot rule and in-force predicate, so a
    difference is a universe or predicate mismatch.

    Parameters
    ----------
    sfh : pandas.DataFrame
        Premium frame of `sfh_safety_and_premium`.
    reference : dict
        Median by year from `sfh_analysis_medians`.

    Raises
    ------
    RuntimeError
        If any year's median differs from the reference.
    """
    got = sfh.set_index("year")["median_premium_nominal"]
    bad = {y: (float(got[y]), v) for y, v in reference.items() if float(got[y]) != v}
    if bad:
        raise RuntimeError(
            "SFH median premium differs from 03's nfip_sfh_analysis.parquet "
            + "; ".join(f"{y}: extract {a} vs 03 {b}"
                        for y, (a, b) in sorted(bad.items()))
            + ". Same universe, snapshot and predicate should give the same median:"
            " check nfip_universes' owner_sfh, 03's quality filters 1-12 and the"
            " in-force predicate before publishing this series.")


def load_sfh_cpi(base_dir: str, years: list[int]) -> dict[int, float]:
    """Return the CPI-U annual averages the real column needs.

    The stage writes no nominal-only series: every year of the table needs
    its BLS annual average in data/reference/cpi_u_reference.csv before the
    scan starts.

    Parameters
    ----------
    base_dir : str
        Repository root.
    years : list of int
        Years of the table; the real-dollar year is added.

    Returns
    -------
    dict
        CPI-U annual average by year.

    Raises
    ------
    SystemExit
        If a year is missing, with the commands that fetch it.
    """
    need = sorted(set(years) | {SFH_PREMIUM_REAL_YEAR})
    try:
        return core_io.load_cpi_u(base_dir, required_years=need)
    except ValueError as exc:
        raise SystemExit(
            f"15 needs a CPI-U annual average for every year {need[0]}-{need[-1]} "
            f"to deflate the SFH median premium, and refuses to write a nominal-only "
            f"series.\n  {exc}\n  Fetch the missing years with\n"
            f"    python scripts/cpi_u_fetch.py --year <YYYY> [--year <YYYY> ...]\n"
            f"  add each printed value to {CPI_RELPATH.replace(os.sep, '/')} with its "
            f"retrieval_date, check with\n    python scripts/cpi_u_fetch.py --verify\n"
            f"  and run 15 again.") from exc


def sfh_premium_table(sfh: pd.DataFrame, cpi: dict[int, float],
                      cbo_value: float = CBO_2016_MEDIAN_PREMIUM,
                      withheld: dict[int, str] | None = None) -> pd.DataFrame:
    """Build the published SFH median premium table.

    Parameters
    ----------
    sfh : pandas.DataFrame
        Premium frame of `sfh_safety_and_premium`.
    cpi : dict
        CPI-U annual average by year.
    cbo_value : float, default CBO_2016_MEDIAN_PREMIUM
        CBO (2017) median premium quoted in the 2016 note.
    withheld : dict or None, optional
        Years to write as NA, with the reason used as their note (2025
        without its API check).

    Returns
    -------
    pandas.DataFrame
        One row per requested year: counts, nominal and real median
        (core_stats.deflate_to), CPI-U, source and notes.
    """
    withheld = withheld or {}
    rows = []
    for _, r in sfh.iterrows():
        y = int(r.year)
        if y in withheld:
            continue
        nominal = float(r.median_premium_nominal)
        share_null = (r.n_building_description_null / r.n_policies_sfh
                      if r.n_policies_sfh else float("nan"))
        notes = [f"owner_sfh, 50 states + DC; buildingDescriptionCode NULL on "
                 f"{share_null:.1%} of rows (filter 23 keeps them)"]
        if y in TABLE05_POLICY_LEVEL_MEDIAN:
            notes.append(f"table 05 reports {TABLE05_POLICY_LEVEL_MEDIAN[y]:,.0f}: "
                         "09's median is over policies in FIAR-sample tracts only")
        if y == CBO_2016_MEDIAN_PREMIUM_YEAR:
            notes.append(f"CBO (2017) reports {cbo_value:,.0f} for 2016 (primary "
                         "single-family non-condo, 31 August 2016)")
        rows.append({
            "year": y,
            "snapshot_date": _MATCH.in_force_snapshot_date(y),
            "n_policies_sfh": int(r.n_policies_sfh),
            "median_premium_nominal": nominal,
            SFH_PREMIUM_REAL_COLUMN: core_stats.deflate_to(
                nominal, y, SFH_PREMIUM_REAL_YEAR, cpi),
            "cpi_u": cpi[y],
            "source": "local OpenFEMA v2 extract (pulled 2026-08-25)",
            "notes": "; ".join(notes),
        })
    done = {int(r["year"]) for r in rows}
    for y in [y for y in REQUESTED_YEARS if y not in done]:
        rows.append({
            "year": y, "snapshot_date": _MATCH.in_force_snapshot_date(y),
            "n_policies_sfh": pd.NA, "median_premium_nominal": float("nan"),
            SFH_PREMIUM_REAL_COLUMN: float("nan"), "cpi_u": float("nan"),
            "source": "not computed",
            "notes": withheld.get(y, "not computed in this run"),
        })
    return pd.DataFrame(rows).sort_values("year", ignore_index=True)


# #####################################################################
# 8  SERIES ASSEMBLY
# #####################################################################

def add_derived_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Add the year-over-year change and the 2009 = 100 index.

    Parameters
    ----------
    df : pandas.DataFrame
        Series with year, policies_in_force and active_rows.

    Returns
    -------
    pandas.DataFrame
        A sorted copy with yoy_absolute_change, yoy_pct_change,
        index_2009_100 and policies_per_active_row.

    Notes
    -----
    The function forms the differences from the unrounded counts and rounds
    only the presentation columns; no other function rounds.
    """
    out = df.sort_values("year").reset_index(drop=True).copy()
    obs = out.policies_in_force.astype("Float64")
    out["yoy_absolute_change"] = obs.diff().astype("Int64")
    out["yoy_pct_change"] = (100 * (obs - obs.shift()) / obs.shift()).round(4)
    base = out.loc[out.year == INDEX_BASE_YEAR, "policies_in_force"]
    if len(base) == 1 and pd.notna(base.iloc[0]) and base.iloc[0] > 0:
        out["index_2009_100"] = (100 * obs / float(base.iloc[0])).round(3)
    else:
        out["index_2009_100"] = pd.NA
    out["policies_per_active_row"] = (
        obs / out.active_rows.astype("Float64")).round(6)
    return out


def sanity_check(df: pd.DataFrame) -> list[str]:
    """Run the structural checks on every observed year.

    Parameters
    ----------
    df : pandas.DataFrame
        Series after `add_derived_columns`.

    Returns
    -------
    list of str
        One message per violation; empty when all checks pass.

    Notes
    -----
    Violations are reported, not repaired: a stock below its own row count
    means the counting unit broke, and clamping it would hide that.
    """
    problems: list[str] = []
    for _, r in df.iterrows():
        if pd.isna(r.policies_in_force):
            continue
        y = int(r.year)
        if r.policies_in_force <= 0:
            problems.append(f"{y}: policies_in_force = {r.policies_in_force} (must be > 0)")
        if r.active_rows <= 0:
            problems.append(f"{y}: active_rows = {r.active_rows} (must be > 0)")
        if r.policies_in_force < r.active_rows:
            problems.append(
                f"{y}: policies_in_force ({r.policies_in_force:,}) < active_rows "
                f"({r.active_rows:,}); SUM(policyCount) cannot be below COUNT(*) "
                f"when policyCount >= 1")
        if r.policies_per_active_row < 1:
            problems.append(f"{y}: policies_per_active_row = {r.policies_per_active_row} (< 1)")
    return problems


def validation_table(series: pd.DataFrame) -> pd.DataFrame:
    """Compare the series with FEMA's published calendar-year-end counts.

    Parameters
    ----------
    series : pandas.DataFrame
        Published series after `add_derived_columns`.

    Returns
    -------
    pandas.DataFrame
        One row per validation year with an observed count: level and
        year-over-year differences, and the level difference a row count
        would give.

    Notes
    -----
    The table reports levels and movements. A reconstruction can sit a
    fixed distance below a published aggregate and still reproduce its
    dynamics exactly, which for a descriptive trend is the more relevant
    claim; reporting both keeps either from being quoted alone.
    """
    s = series.set_index("year")
    rows = []
    for y in sorted(FEMA_PUBLISHED_PIF):
        if y not in s.index or pd.isna(s.at[y, "policies_in_force"]):
            continue
        official = FEMA_PUBLISHED_PIF[y]
        recon = int(s.at[y, "policies_in_force"])
        prev_off = FEMA_PUBLISHED_PIF.get(y - 1)
        recon_yoy = s.at[y, "yoy_pct_change"] if y - 1 in s.index else pd.NA
        off_yoy = (100 * (official - prev_off) / prev_off) if prev_off else pd.NA
        rows.append({
            "year": y,
            "snapshot_date": s.at[y, "snapshot_date"],
            "reconstructed_policies_in_force": recon,
            "reconstructed_active_rows": int(s.at[y, "active_rows"]),
            "fema_published_count": official,
            "fema_published_count_date": f"{y}-12-31 (calendar year-end)",
            "date_difference_days": 0,
            "absolute_difference": recon - official,
            "pct_difference": round(100 * (recon - official) / official, 4),
            "pct_difference_if_rows_were_used": round(
                100 * (int(s.at[y, "active_rows"]) - official) / official, 4),
            "reconstructed_yoy_pct": (round(float(recon_yoy), 4)
                                      if pd.notna(recon_yoy) else pd.NA),
            "official_yoy_pct": (round(float(off_yoy), 4)
                                 if pd.notna(off_yoy) else pd.NA),
            "yoy_difference_pp": (round(float(recon_yoy) - float(off_yoy), 4)
                                  if pd.notna(recon_yoy) and pd.notna(off_yoy) else pd.NA),
            "source": FEMA_PUBLISHED_SOURCE,
        })
    return pd.DataFrame(rows)


def bridge_table(local: pd.DataFrame, api: pd.DataFrame) -> pd.DataFrame:
    """Compare the local and the API vintage at every year both cover.

    Parameters
    ----------
    local : pandas.DataFrame
        National series from the local extract.
    api : pandas.DataFrame
        National series from the API.

    Returns
    -------
    pandas.DataFrame
        One row per common year: both counts, their differences, the gate
        and whether the year passed it.

    Notes
    -----
    The gate needs only the check dates, but agreement in every common year
    is stronger evidence that the two sources are the same object.
    """
    loc_y = local.set_index("year")
    a = api.set_index("year")
    rows = []
    for y in sorted(set(loc_y.index) & set(a.index)):
        lp, ap = int(loc_y.at[y, "policies_in_force"]), int(a.at[y, "policies_in_force"])
        lr, ar = int(loc_y.at[y, "active_rows"]), int(a.at[y, "active_rows"])
        rows.append({
            "year": y,
            "snapshot_date": loc_y.at[y, "snapshot_date"],
            "local_policies_in_force": lp,
            "api_policies_in_force": ap,
            "policies_absolute_difference": ap - lp,
            "policies_pct_difference": round(100 * (ap - lp) / lp, 5),
            "local_active_rows": lr,
            "api_active_rows": ar,
            "rows_absolute_difference": ar - lr,
            "rows_pct_difference": round(100 * (ar - lr) / lr, 5),
            "is_designated_bridge_year": y == VINTAGE_BRIDGE_YEAR,
            "is_gate_year": y in GATE_YEARS,
            "gate_max_abs_pct": VINTAGE_BRIDGE_MAX_ABS_PCT,
            "gate_rationale": VINTAGE_BRIDGE_RATIONALE,
            "gate_passed": abs(100 * (ap - lp) / lp) <= VINTAGE_BRIDGE_MAX_ABS_PCT,
        })
    return pd.DataFrame(rows)


def gate_verdicts(bridge: pd.DataFrame) -> dict[int, bool | None]:
    """Return the gate verdict at each check date.

    Parameters
    ----------
    bridge : pandas.DataFrame
        Output of `bridge_table`; may be empty.

    Returns
    -------
    dict
        For each year of GATE_YEARS, whether the gate passed, or None when
        the bridge has no row for it (no API answer). The stage stops on a
        False and publishes LAST_YEAR only on a True.
    """
    rows = bridge.set_index("year") if not bridge.empty else pd.DataFrame()
    return {y: (bool(rows.at[y, "gate_passed"]) if y in rows.index else None)
            for y in GATE_YEARS}


# #####################################################################
# 9  FIGURES  (Figures 2 and 3 of the thesis)
# #####################################################################


#: The SFH median premium figure in the long-run layout: its x-limits (half a
#: year of margin either side of 2009-2025) and y-axis top. The event labels
#: sit at the policies figure's shares of the axis (LONG_RUN_LABEL_Y).
SFH_PREMIUM_XLIM: tuple[str, str] = ("2009-07-01", "2026-07-01")
SFH_PREMIUM_Y_MAX: float = 1200.0
SFH_PREMIUM_YLABEL: str = (f"Median premium, owner-occupied single-family policies "
                           f"(USD {SFH_PREMIUM_REAL_YEAR})")
SFH_PREMIUM_NOTE: str = (
    "Median policyCost of owner-occupied single-family NFIP policies in force at "
    "calendar year-end, 50 states + DC, OpenFEMA v2 (this thesis); CPI-U, "
    f"{SFH_PREMIUM_REAL_YEAR} dollars")


def write_sfh_premium_figure(tbl: pd.DataFrame, events: pd.DataFrame, path: str) -> bool:
    """Draw the SFH median premium figure in the long-run layout.

    The figure shows the real median (SFH_PREMIUM_REAL_COLUMN) as one line
    with markers at the year-ends, in the layout of `write_long_run_figure`
    without the grey no-data span and with one tick per year. The nominal
    median and years without a value are not drawn.

    Parameters
    ----------
    tbl : pandas.DataFrame
        Output of `sfh_premium_table`.
    events : pandas.DataFrame
        Output of `read_reform_events`.
    path : str
        PNG file to write.

    Returns
    -------
    bool
        The value of `write_long_run_figure`.
    """
    obs = tbl[tbl[SFH_PREMIUM_REAL_COLUMN].notna()].reset_index(drop=True)
    return write_long_run_figure(
        obs, events, path, note=SFH_PREMIUM_NOTE, xlim=SFH_PREMIUM_XLIM, no_data_note=None,
        tick_years=None, column=SFH_PREMIUM_REAL_COLUMN, scale=1.0, y_max=SFH_PREMIUM_Y_MAX,
        label_y=tuple(v / LONG_RUN_Y_MAX * SFH_PREMIUM_Y_MAX for v in LONG_RUN_LABEL_Y),
        ylabel=SFH_PREMIUM_YLABEL)


# --- policies in force 1978-2025 (chapter 2 background) ---------------------
#: The three narrative periods of the chapter: (title, start, end).
LONG_RUN_PERIODS: tuple[tuple[str, str, str], ...] = (
    ("Part 1: 1968-2012", "1968-01-01", "2012-07-06"),
    ("Part 2: 2012-2021", "2012-07-06", "2021-10-01"),
    ("Part 3: 2021-present", "2021-10-01", "2026-01-01"))
#: Height of the header strip that holds the period titles, as a share of the
#: figure, directly on top of the plot.
LONG_RUN_HEADER_FRAC: float = 0.05
#: The x-limits: half a year of margin either side.
LONG_RUN_XLIM: tuple[str, str] = ("1967-07-01", "2026-07-01")
#: The policies figure's y-axis top (millions) and the two heights its event
#: labels alternate between; the SFH premium figure keeps the same shares.
LONG_RUN_Y_MAX: float = 6.5
LONG_RUN_LABEL_Y: tuple[float, float] = (0.12, 1.55)
#: The last year drawn from FEMA's published counts; the stage's series follows.
LONG_RUN_FEMA_LAST_YEAR: int = 2008
#: The header note over the no-data span.
LONG_RUN_NO_DATA_NOTE: str = "no published annual series before 1978"
LONG_RUN_SOURCE_FEMA: str = "FEMA"
LONG_RUN_SOURCE_OWN: str = "OpenFEMA reconstruction"
LONG_RUN_NOTE: str = (
    "1978-2008: FEMA, Total Policies in Force by Calendar Year; 2009-2025: OpenFEMA v2 "
    "year-end snapshots (this thesis), about 2 % below FEMA's published counts in the "
    "overlap years 2009-2018")


def read_reform_events(path: str) -> pd.DataFrame:
    """Read the reform events with every column as text.

    A month-precision date stays YYYY-MM.

    Parameters
    ----------
    path : str
        Events file.

    Returns
    -------
    pandas.DataFrame
        The events.
    """
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def event_date(date: str) -> pd.Timestamp:
    """Return the date at which an event is drawn.

    Parameters
    ----------
    date : str
        Date cell of the events file; a month-precision date (YYYY-MM) is
        drawn on the 15th.

    Returns
    -------
    pandas.Timestamp
        The date.
    """
    return pd.Timestamp(date if len(date) == 10 else f"{date}-15")


def long_run_table(fema: pd.DataFrame, series: pd.DataFrame) -> pd.DataFrame:
    """Join FEMA's published counts and the stage's series into one table.

    FEMA's counts run to LONG_RUN_FEMA_LAST_YEAR and the stage's series
    from the next year on, joined without any adjustment.

    Parameters
    ----------
    fema : pandas.DataFrame
        The FEMA_PIF_RELPATH table.
    series : pandas.DataFrame
        The stage's published series.

    Returns
    -------
    pandas.DataFrame
        One row per year with year, policies_in_force, source and
        fema_published (FEMA's count in the overlap years, empty elsewhere).
    """
    a = fema.loc[fema["year"] <= LONG_RUN_FEMA_LAST_YEAR, ["year", "policies_in_force"]]
    a = a.assign(source=LONG_RUN_SOURCE_FEMA)
    b = series.loc[series["year"] > LONG_RUN_FEMA_LAST_YEAR, ["year", "policies_in_force"]]
    b = b.assign(source=LONG_RUN_SOURCE_OWN)
    out = pd.concat([a, b], ignore_index=True)
    out["year"] = out["year"].astype(int)
    out["policies_in_force"] = out["policies_in_force"].astype("Int64")
    overlap = fema.set_index("year")["policies_in_force"]
    out["fema_published"] = [overlap[y] if y > LONG_RUN_FEMA_LAST_YEAR and y in overlap.index
                             else pd.NA for y in out["year"]]
    out["fema_published"] = out["fema_published"].astype("Int64")
    return out.sort_values("year", ignore_index=True)


def draw_reform_events(ax, events: pd.DataFrame, label_y: tuple[float, float],
                       xlim: tuple[str, str]) -> None:
    """Draw the reform lines of the long-run layout for both figures.

    Each event inside `xlim` gets a thin vertical line, the period
    boundaries (BW-12, Risk Rating 2.0) a heavier one. Each short label is
    rotated and right-aligned against its line, alternating between the
    two heights of `label_y` in date order.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        The plot.
    events : pandas.DataFrame
        Output of `read_reform_events`.
    label_y : tuple of float
        The two label heights in data units.
    xlim : tuple of str
        The x-limits as ISO dates.
    """
    x_lo, x_hi = (pd.Timestamp(d) for d in xlim)
    inside = [e for _, e in events.iterrows() if x_lo <= event_date(e["date"]) <= x_hi]
    for i, e in enumerate(inside):
        d = event_date(e["date"])
        boundary = bool(e["period_boundary"])
        ax.axvline(d, color="#444444" if boundary else "#666666",
                   lw=1.3 if boundary else 0.7, zorder=2)
        ax.text(d, label_y[i % 2], f"{e['short_label']} ", rotation=90, ha="right",
                va="bottom", fontsize=7.0, color="#333333", zorder=5)


def draw_long_run(ax, table: pd.DataFrame, events: pd.DataFrame,
                  column: str = "policies_in_force", scale: float = 1e6,
                  y_max: float = LONG_RUN_Y_MAX,
                  label_y: tuple[float, float] = LONG_RUN_LABEL_Y,
                  ylabel: str = "Policies in force (millions)",
                  xlim: tuple[str, str] = LONG_RUN_XLIM, shade_no_data: bool = True) -> None:
    """Draw the plot of the long-run figure.

    The plot shows one line of the series at each year-end, the reform
    lines of `draw_reform_events`, and a shaded no-data span from the
    programme's start to the first data point. The period titles and the
    pre-1978 note sit in the header strip (`draw_period_header`). The
    defaults draw the policies figure; the SFH premium figure overrides
    them.

    Parameters
    ----------
    ax : matplotlib.axes.Axes
        The plot.
    table : pandas.DataFrame
        Output of `long_run_table`, or the premium table.
    events : pandas.DataFrame
        Output of `read_reform_events`.
    column : str, default "policies_in_force"
        Column of `table` drawn as the line; also the line's gid.
    scale : float, default 1e6
        Divisor applied to `column`.
    y_max : float, default LONG_RUN_Y_MAX
        Top of the y-axis.
    label_y : tuple of float, default LONG_RUN_LABEL_Y
        The two event-label heights in data units.
    ylabel : str, default "Policies in force (millions)"
        The y-axis label.
    xlim : tuple of str, default LONG_RUN_XLIM
        The x-limits as ISO dates.
    shade_no_data : bool, default True
        Whether to shade the no-data span.
    """
    x_lo, x_hi = (pd.Timestamp(d) for d in xlim)
    x = [pd.Timestamp(int(y), 12, 31) for y in table["year"]]
    if shade_no_data:
        ax.axvspan(pd.Timestamp(LONG_RUN_PERIODS[0][1]), x[0], color="#ececec", zorder=0,
                   lw=0)
    ax.plot(x, table[column].astype(float) / scale, "-", color="#1f4e79",
            lw=1.8, marker="o", ms=3, zorder=3, gid=column)
    draw_reform_events(ax, events, label_y, xlim)
    # Half a year of margin: the 2025 marker clears the right spine, NFIA 1968
    # the left one.
    ax.set_xlim(x_lo, x_hi)
    ax.set_ylim(0, y_max)
    ax.set_ylabel(ylabel, fontsize=GL.STYLE_AXIS_LABEL)
    ax.tick_params(labelsize=GL.STYLE_TICK)
    ax.grid(axis="y", alpha=0.3)
    ax.grid(axis="x", visible=False)


def draw_period_header(fig, ax, table: pd.DataFrame,
                       xlim: tuple[str, str] = LONG_RUN_XLIM,
                       no_data_note: str | None = LONG_RUN_NO_DATA_NOTE) -> list[tuple]:
    """Draw the header strip with the period titles above the plot.

    The strip is a thin axes of LONG_RUN_HEADER_FRAC of the figure's height
    on top of `ax`, sharing its x-axis, without gap, ticks or spines. It
    holds one light grey box per period with the title centred in one line
    at GL.STYLE_ANNOT; the outer boxes run to the x-limits. Inside the
    Part 1 box, above the grey no-data span, the pre-1978 note sits
    left-aligned at 7 pt.

    Parameters
    ----------
    fig : matplotlib.figure.Figure
        The figure.
    ax : matplotlib.axes.Axes
        The plot, already laid out.
    table : pandas.DataFrame
        The plotted table; its first year-end bounds the note.
    xlim : tuple of str, default LONG_RUN_XLIM
        The plot's x-limits as ISO dates.
    no_data_note : str or None, default LONG_RUN_NO_DATA_NOTE
        The note; None draws none, for a figure without a no-data span.

    Returns
    -------
    list of tuple
        One (text, x0, x1, fallback text, fallback size) per label, x in
        date numbers, for `fit_period_titles`.
    """
    import matplotlib.dates as mdates
    import matplotlib.transforms as mtransforms
    from matplotlib.patches import Rectangle
    pos = ax.get_position()
    hax = fig.add_axes((pos.x0, pos.y1, pos.width, LONG_RUN_HEADER_FRAC), sharex=ax)
    hax.set_ylim(0, 1)
    hax.set_axis_off()
    x_lo, x_hi = (pd.Timestamp(d) for d in xlim)
    out = []
    for k, (title, start, end) in enumerate(LONG_RUN_PERIODS):
        last = k == len(LONG_RUN_PERIODS) - 1
        # The outer boxes run to the x-limits, so the strip spans the plot's
        # full width, flush with both spines.
        x0 = mdates.date2num(x_lo if k == 0 else pd.Timestamp(start))
        x1 = mdates.date2num(x_hi if last else pd.Timestamp(end))
        hax.add_patch(Rectangle((x0, 0), x1 - x0, 1, facecolor="#e8e8e8",
                                edgecolor="#333333", lw=0.8, clip_on=False))
        text = hax.text(x0 + (x1 - x0) / 2, 0.5, title.replace(": ", "  "), ha="center",
                        va="center", fontsize=GL.STYLE_ANNOT, color="#333333")
        out.append((text, x0, x1, title.replace(": ", "\n"), 7.0))
    if no_data_note is None:
        return out
    # the pre-1978 note, left-aligned 3 pt inside the box, over the no-data span
    x0 = mdates.date2num(x_lo)
    x1 = mdates.date2num(pd.Timestamp(int(table["year"].min()), 12, 31))
    pad = mtransforms.ScaledTranslation(3 / 72, 0, fig.dpi_scale_trans)
    note = hax.text(x0, 0.5, no_data_note, ha="left", va="center", fontsize=7.0,
                    color="#555555", transform=hax.transData + pad)
    out.append((note, x0, x1, no_data_note.replace(" series", "\nseries"), 7.0))
    return out


def fit_period_titles(header: list[tuple]) -> None:
    """Switch header labels that do not fit their span to the two-line form.

    A label falls back when its one-line width, measured on the drawn
    figure after layout, exceeds its span less a 3 pt pad on either side.

    Parameters
    ----------
    header : list of tuple
        Output of `draw_period_header`.
    """
    for text, x0, x1, fallback, fallback_size in header:
        fig = text.figure
        r = fig.canvas.get_renderer()
        hax = text.axes
        box = abs(hax.transData.transform((x1, 0))[0] - hax.transData.transform((x0, 0))[0])
        if text.get_window_extent(renderer=r).width > box - 2 * 3 * fig.dpi / 72:
            text.set_text(fallback)
            text.set_fontsize(fallback_size)


def write_long_run_figure(table: pd.DataFrame, events: pd.DataFrame, path: str,
                          note: str = LONG_RUN_NOTE, xlim: tuple[str, str] = LONG_RUN_XLIM,
                          no_data_note: str | None = LONG_RUN_NO_DATA_NOTE,
                          tick_years: int | None = 5, title: str | None = None,
                          **draw) -> bool:
    """Write the chapter 2 figure of NFIP policies in force, 1978-2025.

    The figure shows the series as one line with the reforms marked
    (`draw_long_run`) and the three periods titled in the header strip. The
    source note is printed for the caption; the figure has no title and no
    in-figure note, because the caption carries both. The defaults draw the
    policies figure; the SFH premium figure overrides them.

    Parameters
    ----------
    table : pandas.DataFrame
        Output of `long_run_table`, or the premium table.
    events : pandas.DataFrame
        Output of `read_reform_events`.
    path : str
        PNG file to write.
    note : str, default LONG_RUN_NOTE
        Source note printed for the caption.
    xlim : tuple of str, default LONG_RUN_XLIM
        The x-limits as ISO dates.
    no_data_note : str or None, default LONG_RUN_NO_DATA_NOTE
        Header note over the grey no-data span; None draws neither.
    tick_years : int or None, default 5
        X-tick step in years; None puts one tick at each plotted year-end.
    title : str or None, optional
        Figure title; None draws none.
    **draw
        Passed on to `draw_long_run`.

    Returns
    -------
    bool
        False when matplotlib is unavailable, True otherwise.
    """
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.dates as mdates
        import matplotlib.pyplot as plt
    except ImportError as exc:     # only a missing matplotlib skips the figure
        print(f"  figure skipped: matplotlib unavailable ({type(exc).__name__}: {exc})")
        return False

    fig, ax = plt.subplots(figsize=(10, 5.6))
    draw_long_run(ax, table, events, xlim=xlim, shade_no_data=no_data_note is not None,
                  **draw)
    if tick_years is None:
        ax.set_xticks([pd.Timestamp(int(y), 12, 31) for y in table["year"]])
    else:
        ax.xaxis.set_major_locator(mdates.YearLocator(tick_years))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    print("  caption note: " + " ".join(note.split()))
    title_frac = 0.0
    if title:
        fig.suptitle(title, fontsize=GL.STYLE_TITLE, y=0.995, va="top")
        title_frac = 0.06
    # Lay out the plot first, leaving the strip's height (and the title's) free
    # at the top; then place the strip on the plot's top spine.
    fig.tight_layout(rect=(0, 0, 1, 1 - LONG_RUN_HEADER_FRAC - title_frac))
    fit_period_titles(draw_period_header(fig, ax, table, xlim=xlim,
                                         no_data_note=no_data_note))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return True


# #####################################################################
# 10  MAIN
# #####################################################################

def main(allow_dirty: bool = False, force: bool = False,
         use_api: bool = True, offline: bool = False,
         api_all_years: bool = False) -> None:
    """Build the series, validate it, and write the tables and figures.

    Parameters
    ----------
    allow_dirty : bool, default False
        Run on a dirty git working tree.
    force : bool, default False
        Run although a declared input is stale.
    use_api : bool, default True
        Run the OpenFEMA API pass; without it the last year is NA.
    offline : bool, default False
        Use only the cached API responses.
    api_all_years : bool, default False
        Also query the API for every year the extract covers.

    Raises
    ------
    RuntimeError
        If a required API year fails, a gate fails or cannot be evaluated,
        a sanity check fails, or policyCount has invalid values.
    """
    # The stage is defined for the primary pass on the primary universe only.
    # Its paths would resolve under a pass, so the refusal is explicit: a
    # resolvable path is not a specified design.
    core_io.utf8_console()      # UTF-8 console, whatever the caller set
    core_io.require_primary_run("15_nfip_long_run_policy_count")
    started = time.time()
    base_dir = BASE_DIR
    _require_snapshot_mode()

    git = core_io.require_clean_working_tree(base_dir, allow_dirty,
                                             "15_nfip_long_run_policy_count.py")
    inputs = stage_inputs(base_dir)
    declared = core_io.validate_inputs(inputs, base_dir)
    stale = core_io.assert_inputs_not_stale(inputs, base_dir, force,
                                            "15_nfip_long_run_policy_count.py")

    raw_path = os.path.join(base_dir, RAW_RELPATH)
    raw_sql_path = raw_path.replace("\\", "/")
    # Stop before the scan if a CPI-U year is missing. Every requested year comes
    # from the extract; LAST_YEAR is published only behind its own API check.
    local_years = list(REQUESTED_YEARS)
    sfh_cpi = load_sfh_cpi(base_dir, local_years)
    out_dir = os.path.join(RUN_ROOT, OUT_DIR)
    os.makedirs(out_dir, exist_ok=True)
    written: list[str] = []
    warnings: list[str] = []

    print("=" * 78)
    print("NATIONAL NFIP POLICIES IN FORCE — calendar-year-end snapshots")
    print("=" * 78)
    print(f"  in-force mode        {IN_FORCE_MODE}")
    print(f"  snapshot month-day   {IN_FORCE_SNAPSHOT_MONTH_DAY}")
    print(f"  counting unit        SUM(policyCount) — {_MATCH.counting_unit_label(2024)}")
    print(f"  requested years      {REQUESTED_YEARS[0]}-{REQUESTED_YEARS[-1]} "
          f"({len(REQUESTED_YEARS)} snapshots)")
    print(f"  not observable       {NOT_OBSERVABLE_YEARS[0]}-{NOT_OBSERVABLE_YEARS[-1]}"
          f" — {FIRST_OBSERVABLE_REASON}")

    con = duckdb.connect()
    con.execute("SET memory_limit='6GB'")
    con.execute("SET threads=4")

    # --- the local extract, one pass -------------------------------------
    print("\n[1] local extract — one pass, all years")
    t0 = time.time()
    juris_local = local_series(con, raw_sql_path, local_years)
    nat_local = national_from_jurisdictions(juris_local)
    nat_local["snapshot_date"] = [_MATCH.in_force_snapshot_date(int(y))
                                  for y in nat_local.year]
    nat_local["data_source"] = "local OpenFEMA v2 parquet extract"
    nat_local["source_vintage"] = ("local extract, pulled 2026-08-25, dataset refreshed "
                                   "2026-06-01")
    print(f"    {len(nat_local)} years in {time.time() - t0:.0f}s")
    for _, r in nat_local.iterrows():
        print(f"      {int(r.year)}  rows={r.active_rows:>10,}  "
              f"policies={r.policies_in_force:>10,}")

    # --- the API, single vintage -----------------------------------------
    # The API is required for the two GATE_YEARS; without both, LAST_YEAR cannot
    # be published. Every other year is a cross-check, so an outage there
    # narrows the evidence, not the deliverable, and is recorded as a warning.
    client = None
    nat_api = pd.DataFrame()
    api_failures: dict[int, str] = {}
    if use_api:
        print("\n[2] OpenFEMA v2 API — refreshed source (dataset frozen 2026-06-01)")
        client = OpenFemaClient(os.path.join(base_dir, API_CACHE_RELPATH), offline=offline)
        required = list(GATE_YEARS)
        # Query the required years first. A cross-check year can take many
        # minutes of backoff, and an outage late in the run should cost the
        # cross-check, not the series.
        optional = [y for y in REQUESTED_YEARS if y not in required] if api_all_years else []
        recs = []
        optional_started = None
        for y in required + optional:
            # The optional phase has a time budget: a year that keeps being shed
            # can absorb hours across its ~50 partition queries. Cached years
            # cost almost nothing against the budget.
            if y in optional:
                if optional_started is None:
                    optional_started = time.time()
                elif time.time() - optional_started > API_OPTIONAL_BUDGET_S:
                    remaining = [z for z in optional if z >= y and z not in api_failures]
                    for z in remaining:
                        api_failures[z] = "optional-phase time budget exhausted"
                    print(f"      cross-check budget exhausted; skipping "
                          f"{', '.join(str(z) for z in remaining)}")
                    break
            t0 = time.time()
            try:
                r = client.snapshot(y)
            except RuntimeError as exc:
                client.save()
                if y in required:
                    raise RuntimeError(
                        f"[STOP] the API could not deliver {y}, which is required: "
                        f"{VINTAGE_BRIDGE_YEAR} and "
                        f"{LAST_YEAR} are the two local-vs-API check dates. Without "
                        f"both, {LAST_YEAR} must not be published.\n{exc}") from exc
                api_failures[y] = str(exc).splitlines()[0]
                print(f"      {y}  cross-check unavailable ({api_failures[y]})")
                continue
            client.save()
            recs.append(r)
            print(f"      {y}  rows={r['active_rows']:>10,}  "
                  f"policies={r['policies_in_force']:>10,}  "
                  f"residual={r['partition_residual_rows']}  [{time.time() - t0:.0f}s]")
        nat_api = pd.DataFrame(recs)
        nat_api["data_source"] = "OpenFEMA v2 API"
        nat_api["source_vintage"] = "API, dataset frozen 2026-06-01"
        if api_failures:
            warnings.append(
                "OpenFEMA API shed load on the optional cross-check years "
                + ", ".join(str(y) for y in sorted(api_failures))
                + "; the required years and the vintage bridge completed, so the "
                  "series is unaffected and the cross-check is narrower than intended.")
    else:
        print("\n[2] OpenFEMA v2 API — SKIPPED (--no-api)")
        warnings.append(f"API pass skipped; {LAST_YEAR} cannot be checked against the "
                        f"API, so it is NA in the count and premium tables.")

    # --- the bridge -------------------------------------------------------
    bridge = pd.DataFrame()
    gate_passed = None
    if not nat_api.empty:
        print(f"\n[3] source-vintage bridge (gate fixed in advance: "
              f"|diff| <= {VINTAGE_BRIDGE_MAX_ABS_PCT}%)")
        bridge = bridge_table(nat_local, nat_api)
        for _, r in bridge.iterrows():
            mark = "  <== designated bridge year" if r.is_designated_bridge_year else ""
            print(f"      {int(r.year)}  local={r.local_policies_in_force:>10,}  "
                  f"api={r.api_policies_in_force:>10,}  "
                  f"diff={r.policies_pct_difference:+.5f}%{mark}")
        for gy, passed in gate_verdicts(bridge).items():
            if passed is None:
                raise RuntimeError(
                    f"the check date {gy} is not present in both sources; the "
                    f"local-vs-API gate cannot be evaluated.")
            row = bridge[bridge.year == gy].iloc[0]
            print(f"    gate {gy}: {'PASSED' if passed else 'FAILED'} "
                  f"({row.policies_pct_difference:+.5f}% vs "
                  f"+/-{VINTAGE_BRIDGE_MAX_ABS_PCT}%)")
            if not passed:
                raise RuntimeError(
                    f"[STOP] local and API differ by {row.policies_pct_difference:+.5f}% "
                    f"at {gy}-12-31, outside the gate of +/-{VINTAGE_BRIDGE_MAX_ABS_PCT}% "
                    f"fixed before the comparison.\n  {VINTAGE_BRIDGE_RATIONALE}\n"
                    f"  The two sources are not the same statistical object. Do not "
                    f"pick one; return this to the author.")
        gate_passed = True

    # --- the published series --------------------------------------------
    # LAST_YEAR is published only when its own local-vs-API check passed (a
    # failed check has already stopped the run); without an API answer it is NA
    # in the count and premium tables alike.
    publish_last = bool(gate_passed) and not nat_api.empty
    withheld: dict[int, str] = {} if publish_last else {LAST_YEAR: (
        f"{LAST_YEAR} not published: no API answer was read in this run, so its "
        f"local-vs-API check at {_MATCH.in_force_snapshot_date(LAST_YEAR)} could not "
        f"be evaluated")}
    series = nat_local[["year", "snapshot_date", "policies_in_force", "active_rows",
                        "data_source", "source_vintage",
                        "policies_in_force_50_states_dc",
                        "policies_in_force_territories"]].copy()
    series["completeness_status"] = "COMPLETE"
    series["notes"] = ""
    if publish_last:
        diff = float(bridge.set_index("year").at[LAST_YEAR, "policies_pct_difference"])
        series.loc[series.year == LAST_YEAR, "notes"] = (
            f"from the local extract; published after the local-vs-API checks at "
            f"{_MATCH.in_force_snapshot_date(VINTAGE_BRIDGE_YEAR)} and "
            f"{_MATCH.in_force_snapshot_date(LAST_YEAR)} passed a gate fixed before "
            f"the comparison ({LAST_YEAR}: {diff:+.5f}%)")
    else:
        series = pd.concat([series[series.year != LAST_YEAR], pd.DataFrame([{
            "year": LAST_YEAR, "snapshot_date": _MATCH.in_force_snapshot_date(LAST_YEAR),
            "policies_in_force": pd.NA, "active_rows": pd.NA,
            "data_source": "none", "source_vintage": "n/a",
            "policies_in_force_50_states_dc": pd.NA,
            "policies_in_force_territories": pd.NA,
            "completeness_status": "INCOMPLETE SOURCE",
            "notes": withheld[LAST_YEAR],
        }])], ignore_index=True)
    series["validation_status"] = [
        "validated against FEMA published series" if y in FEMA_PUBLISHED_PIF
        else ("not observed" if pd.isna(v)
              else "no official FEMA aggregate located for this year")
        for y, v in zip(series.year, series.policies_in_force, strict=True)]

    series = add_derived_columns(series)
    series["counting_method"] = "SUM(policyCount)"
    series["in_force_mode"] = IN_FORCE_MODE
    series["snapshot_month_day"] = IN_FORCE_SNAPSHOT_MONTH_DAY
    series["requested_range"] = (f"{REQUESTED_YEARS[0]}-{REQUESTED_YEARS[-1]} "
                                 f"({len(REQUESTED_YEARS)} snapshots)")
    series["pre_2009_status"] = "NOT OBSERVABLE FROM OPENFEMA MICRODATA"
    cols = ["year", "snapshot_date", "policies_in_force", "active_rows",
            "policies_per_active_row", "yoy_absolute_change", "yoy_pct_change",
            "index_2009_100", "counting_method", "data_source", "source_vintage",
            "completeness_status", "validation_status",
            "policies_in_force_50_states_dc", "policies_in_force_territories",
            "in_force_mode", "snapshot_month_day", "requested_range",
            "pre_2009_status", "notes"]
    series = series[cols]

    print("\n[4] sanity checks")
    problems = sanity_check(series)
    if problems:
        for p in problems:
            print(f"    VIOLATION  {p}")
        raise RuntimeError(
            "structural sanity checks failed:\n" + "\n".join(f"    {p}" for p in problems)
            + "\n  These are not rounding issues. Investigate before publishing.")
    print("    all observed years: policies > 0, rows > 0, policies >= rows, "
          "policies/row >= 1")

    # --- validation against FEMA's published series ----------------------
    print("\n[5] validation against FEMA's published series")
    val = validation_table(series)
    if not val.empty:
        print(f"    years {int(val.year.min())}-{int(val.year.max())}  "
              f"mean level deviation {val.pct_difference.mean():+.3f}%  "
              f"max |deviation| {val.pct_difference.abs().max():.3f}%")
        yoy = val.yoy_difference_pp.dropna()
        if len(yoy):
            print(f"    max |YoY difference| {yoy.abs().max():.4f} pp "
                  f"(row-count would deviate "
                  f"{val.pct_difference_if_rows_were_used.mean():+.2f}% on average)")

    print("\n[6] counting-unit checks and the SFH median premium")
    cu = counting_unit_diagnostic(con, raw_sql_path, COUNTING_UNIT_YEAR)
    integ = cu[cu.section == "integrity"].iloc[0]
    print(f"    policyCount at 2024-12-31: min={int(integ.min_policyCount)}, "
          f"max={int(integ.max_policyCount)}, null={int(integ.n_null)}, "
          f"zero={int(integ.n_zero)}, negative={int(integ.n_negative)}, "
          f"non-integer={int(integ.n_non_integer)}")
    share_gt1 = 100 * int(integ.n_gt_1) / int(integ.n_rows)
    print(f"    share of active rows with policyCount > 1: {share_gt1:.3f}%")
    if int(integ.n_null) or int(integ.n_zero) or int(integ.n_negative) or int(integ.n_non_integer):
        raise RuntimeError(
            "[STOP] policyCount has null, zero, negative or non-integer values among "
            "active rows. The national total is a sum of this field; publishing it "
            "without understanding those values would be unsound.")
    sfh, sfh_prem = sfh_safety_and_premium(con, raw_sql_path, local_years)
    # The SFH median must reproduce 03's file at 2023 and 2024.
    sfh_reference = sfh_analysis_medians(
        con, os.path.join(base_dir, ANALYSIS_RELPATH).replace(os.sep, "/"), sfh_prem)
    assert_sfh_matches_analysis(sfh_prem, sfh_reference)
    sfh_tbl = sfh_premium_table(sfh_prem, sfh_cpi, withheld=withheld)
    print("    SFH median premium (owner_sfh, 50 states + DC): "
          + ", ".join(f"{int(r.year)} {r.median_premium_nominal:,.0f}"
                      for _, r in sfh_prem.iterrows())
          + f"; 2023/2024 equal 03's file ({sfh_reference})")
    if not bool(sfh.count_equals_sum.all()):
        warnings.append("policyCount is not identically 1 in the SFH universe in "
                        "every year; the SQ1-SQ4 safety claim needs re-examination")
    print(f"    SFH universe: COUNT(*) == SUM(policyCount) in "
          f"{int(sfh.count_equals_sum.sum())}/{len(sfh)} years")

    # --- write ------------------------------------------------------------
    print("\n[7] writing")
    core_io.write_table(series, out_dir, "nfip_policies_in_force_2009_2025.csv",
                        written, base_dir)
    core_io.write_table(val, out_dir,
                        "nfip_policies_in_force_validation_2009_2018.csv",
                        written, base_dir)
    core_io.write_table(sfh_tbl, out_dir, SFH_PREMIUM_TABLE, written, base_dir)
    # The long-run table; the events it marks are read from the reference.
    fema_ref = pd.read_csv(os.path.join(base_dir, FEMA_PIF_RELPATH))
    events = read_reform_events(os.path.join(base_dir, REFORM_EVENTS_RELPATH))
    long_run = long_run_table(fema_ref, series)
    core_io.write_table(long_run, out_dir, LONG_RUN_TABLE, written, base_dir)

    # Figure 3, the owner-SFH median premium, and Figure 2, policies in force
    # 1978-2025.
    fig_written: list[str] = []
    fig_path = os.path.join(base_dir, FIG_DIR, SFH_PREMIUM_FIG)
    if write_sfh_premium_figure(sfh_tbl, events, fig_path):
        written.append(core_io.project_relative(fig_path, base_dir))
        fig_written.append(fig_path)
    fig_path = os.path.join(base_dir, FIG_DIR, LONG_RUN_FIG)
    if write_long_run_figure(long_run, events, fig_path):
        written.append(core_io.project_relative(fig_path, base_dir))
        fig_written.append(fig_path)

    # --- manifest ---------------------------------------------------------
    cache_abs = os.path.join(base_dir, API_CACHE_RELPATH)
    api_block: dict[str, object] = {"used": bool(use_api)}
    if client is not None:
        client.save()
        api_block.update({
            "endpoint": API_BASE,
            "dataset": API_DATASET,
            "dataset_version": API_VERSION,
            "http_requests_made": client.requests,
            "cache_hits": client.cache_hits,
            "cache_path": core_io.project_relative(cache_abs, base_dir),
            "cache_sha256": core_io.sha256_file(cache_abs),
            "cache_entries": len(client.cache),
            "queried_utc": pd.Timestamp.now("UTC").isoformat(),
            "deprecation": "v2 frozen 2026-06-01; withdrawn 2026-10-15; successor v3",
            "filter_shape": ("canonical in-force rule translated to OData and "
                             "asserted against 07's SQL predicate; snapshot "
                             "partitioned by effective-date month, partition sum "
                             "checked against an independent total"),
            "lookback_months": API_LOOKBACK_MONTHS,
            "required_years": list(GATE_YEARS),
            "cross_check_years_requested": bool(api_all_years),
            "cross_check_years_delivered": sorted(
                int(y) for y in nat_api.year if int(y) not in GATE_YEARS),
            "cross_check_years_unavailable": {str(k): v for k, v in api_failures.items()},
        })

    manifest = core_io.stage_manifest(
        analysis=ANALYSIS_NAME,
        script="15_nfip_long_run_policy_count.py",
        base_dir=base_dir,
        input_paths=[i.path for i in inputs if os.path.exists(i.path)],
        outputs=written,
        runtime_seconds=time.time() - started,
        git=git,
        seed=None,
        warnings=warnings,
        stale_inputs=stale,
        extra={
            "role": "descriptive national context (stage 15); not a hypothesis test",
            "declared_inputs": declared,
            "requested_years": list(REQUESTED_YEARS),
            "years_not_observable": list(NOT_OBSERVABLE_YEARS),
            "pre_2009_microdata": {
                "available": False,
                "reason": FIRST_OBSERVABLE_REASON,
                "emitted_as": "no row; documented as NOT OBSERVABLE FROM OPENFEMA MICRODATA",
            },
            "counting_unit": {
                "primary": "SUM(policyCount)",
                "definition": ("FEMA: 'Insured units in an active status. A policy "
                               "contract ceases to be in an active status as of the "
                               "cancellation date or the expiration date.'"),
                "definition_source": ("OpenFEMA DataSetFields API, openFemaDataSet="
                                      "FimaNfipPolicies, datasetVersion=2"),
                "row_count_role": "diagnostic only, never the headline",
                "deduplication_applied": False,
                "deduplication_reason": ("id is a per-row UUID and no policy "
                                         "identifier survives redaction; at a "
                                         "point-in-time snapshot the file behaves as "
                                         "term-level, so collapsing rows would "
                                         "invent a key that does not exist"),
            },
            "in_force": {
                "mode": IN_FORCE_MODE,
                "snapshot_month_day": IN_FORCE_SNAPSHOT_MONTH_DAY,
                "dates": {str(y): _MATCH.in_force_snapshot_date(y) for y in REQUESTED_YEARS},
                "label": {str(y): _MATCH.counting_unit_label(y) for y in REQUESTED_YEARS},
                "defined_in": "07_acs_nfip_match.in_force_predicate",
            },
            "sources": {
                "local_extract": {
                    "path": core_io.project_relative(raw_path, base_dir),
                    "role": (f"source for every year {REQUESTED_YEARS[0]}-{LAST_YEAR}; "
                             f"{LAST_YEAR} published only behind its local-vs-API "
                             f"check (author decision 2026-10-05, F-105)"),
                },
                "openfema_api": api_block,
                "fema_published_aggregate": {
                    "source": FEMA_PUBLISHED_SOURCE,
                    "years": sorted(FEMA_PUBLISHED_PIF),
                    "values": FEMA_PUBLISHED_PIF,
                },
            },
            "source_vintage_gate": {
                "bridge_year": VINTAGE_BRIDGE_YEAR,
                "max_abs_pct": VINTAGE_BRIDGE_MAX_ABS_PCT,
                "rationale": VINTAGE_BRIDGE_RATIONALE,
                "fixed_before_comparison": True,
                "check_dates": [_MATCH.in_force_snapshot_date(y) for y in GATE_YEARS],
                "passed": gate_passed,
                # The gate's own numbers; no bridge table is written.
                "pct_difference_local_vs_api": (
                    {} if bridge.empty else
                    {str(int(r.year)): float(r.policies_pct_difference)
                     for _, r in bridge.iterrows() if int(r.year) in GATE_YEARS}),
                "last_year_published": publish_last,
            },
            "scope": {
                "headline": "all NFIP jurisdictions (50 states + DC + territories)",
                "alternative_reported": "50 states + DC, as a column",
                "reason": ("FEMA's published series sits closer to the "
                           "all-jurisdiction total, which is evidence about what "
                           "that series counts"),
            },
            "interpretation_guard": (
                "descriptive only. This is a national stock at annual snapshots, not "
                "the thesis analytical sample and not the CER. It identifies no "
                "causal effect of Risk Rating 2.0 or of any other reform; movements "
                "around a reform date are description, not estimation."),
            # Figures are untracked; their sha256 is tracked here.
            "figure_sha256": core_io.figure_hashes(fig_written, base_dir),
        },
    )
    manifest_rel = core_io.write_manifest(os.path.join(RUN_ROOT, OUT_MANIFEST),
                                          manifest, base_dir)
    written.append(manifest_rel)

    for w in written:
        print(f"    {w}")
    print(f"\nDone in {time.time() - started:.0f}s.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="National NFIP policies in force at calendar-year-end "
                    "snapshots, 2009-2025 (stage 15, descriptive context).")
    parser.add_argument("--allow-dirty", action="store_true",
                        help="run even though the git working tree is dirty. Outputs "
                             "from such a run correspond to no commit and must not be "
                             "cited as reproducible from one.")
    parser.add_argument("--force", action="store_true",
                        help="run even though a declared input is older than something "
                             "it was derived from. The manifest records which.")
    parser.add_argument("--no-api", action="store_true",
                        help="skip the OpenFEMA API pass. The 2025 local-vs-API check "
                             "then cannot be evaluated, so 2025 is written as NA in the "
                             "count and premium tables.")
    parser.add_argument("--offline", action="store_true",
                        help="use only the cached API responses; fail rather than "
                             "make a request. For reproducing a previous run.")
    parser.add_argument("--api-all-years", action="store_true",
                        help="also query the API for every year the local extract "
                             "already covers, as an independent single-vintage "
                             "cross-check. Best effort: the required years still "
                             "have to succeed, but a shed request on a cross-check "
                             "year is recorded rather than fatal.")
    args = parser.parse_args()
    _tee = core_io.Tee(sys.stdout, os.path.join(RUN_ROOT, LOG_PATH))
    _orig = sys.stdout
    sys.stdout = _tee                                      # type: ignore[assignment]
    try:
        main(allow_dirty=args.allow_dirty, force=args.force,
             use_api=not args.no_api, offline=args.offline,
             api_all_years=args.api_all_years)
    finally:
        sys.stdout = _orig
        _tee.close()
