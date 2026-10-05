"""15_nfip_long_run_policy_count.py - national NFIP policies in force, 2009-2025

PURPOSE   Builds the annual national NFIP policies-in-force series at
          calendar-year-end point-in-time snapshots, as DESCRIPTIVE CONTEXT for
          the thesis. It answers one question - how large was the NFIP book on
          31 December of each year - and nothing else. No hypothesis is tested
          here and no equity quantity is computed.
INPUTS    data/raw/FimaNfipPoliciesV2.parquet - the local OpenFEMA v2 extract
            (pulled 2026-08-25, dataset refreshed 2026-06-01)
          https://www.fema.gov/api/open/v2/FimaNfipPolicies - the OpenFEMA v2
            API, frozen 2026-06-01, for the years the local extract cannot
            support and for the source-vintage bridge; every response cached
            under data/raw/openfema_v2_api/
          output/tables/pipeline/nfip_long_run/feasibility_2000_2025/
            annual_policy_snapshot_counts_2000_2025.csv - the completed
            feasibility diagnostic this stage reproduces (section [6])
OUTPUTS   output/tables/pipeline/nfip_long_run/:
            nfip_policies_in_force_2009_2025.csv          the series
            nfip_policies_in_force_validation_2009_2018.csv  against FEMA's
                                                          published series
            nfip_policycount_counting_unit_diagnostic.csv why rows are not
                                                          policies
            nfip_2025_source_bridge.csv                   local vs API, same date
            nfip_source_completeness.csv                  monthly effective-date
                                                          coverage
            nfip_jurisdiction_scope.csv                   50+DC vs territories
            nfip_puerto_rico_diagnostic.csv               the 2013-2015 break
            nfip_diagnostic_reproduction.csv              vs the prior diagnostic
            nfip_sfh_counting_unit_safety_check.csv       why SQ1-SQ4 are
                                                          unaffected
            provenance.json (a copy of nfip_long_run_policy_count_manifest.json)
          output/figures/diagnostics/nfip_policies_in_force_2009_2025.png and
            nfip_policies_in_force_2009_2025_plain.png (drawn here, not by 13)
          log output/logs/nfip_long_run_policy_count.log
RUN       python src/15_nfip_long_run_policy_count.py --allow-dirty
          python src/15_nfip_long_run_policy_count.py --allow-dirty --api-all-years
          python src/15_nfip_long_run_policy_count.py --allow-dirty --no-api
          also [--force] [--offline] (cached responses only). Primary-only
          (core_io.PRIMARY_ONLY_STAGES).
CONTENTS  1 IMPORTS                       (imports)
          2 PROVENANCE                    ANALYSIS_NAME
          3 CONSTANTS                     RAW_RELPATH
          4 STAGE INPUTS                  stage_inputs
          5 THE IN-FORCE RULE             _in_force_sql
          6 THE OPENFEMA API CLIENT       OpenFemaClient
          7 THE LOCAL EXTRACT             local_series
          8 SERIES ASSEMBLY               sanity_check
          9 FIGURE                        write_diagnostic_figure
          10 MAIN                         main
CONTRACT  2025 COMES FROM THE API ONLY, never from the local extract, and is
          published only behind the source-vintage bridge (both sources at
          2024-12-31, compared against VINTAGE_BRIDGE_MAX_ABS_PCT, fixed before
          the comparison); tests/test_nfip_long_run_policy_count.py locks it
          (without a refreshed source 2025 is NA, not a number). Whether 2025
          should now come from the extract, which the 2026-08-25 re-pull covers
          in full, is an OPEN author decision (D2, 2026-10-01): the rule stays
          until it is taken. The in-force rule is asked of
          07_acs_nfip_match.in_force_predicate through the one checked wrapper
          (test_in_force_single_definition counts its sites).
REGISTER  D2 (2026-10-01, open); D-CU; author decision 3 (2026-08-25,
          primary-only)

WHAT THIS STAGE OWNS, AND WHAT IT DELIBERATELY DOES NOT
-------------------------------------------------------
It owns the ALL-NFIP national stock: every occupancy type, every program, every
jurisdiction. It does NOT own, and must never be read as, the thesis analytical
sample: that sample is owner-occupied single-family, built by 00 -> 03 -> 07,
and it is roughly half of this. The two are reconciled in the implementation
doc; they are not interchangeable.

It is also NOT the CER. CER is a tract-level 2023->2024 change measure inside
the analytical panel. This is a national stock at annual snapshots. Same word
"policies", different population, different unit, different years.

The local extract's path is resolved HERE rather than from config.NFIP_PATH,
which points at a directory that does not exist on this machine. Repairing that
constant is 00_nfip_data_load.py's business, not this stage's, and doing it here
would change a file this analysis has no reason to touch.

WHY THE SERIES BEGINS IN 2009
------------------------------
OpenFEMA's v2 policy dataset declares its temporal coverage as "Beginning
January 1, 2009 (ongoing)", and FEMA states that because of data-retention
policy in place before 2009 it does not hold complete earlier policy records.
The local extract contains no record with an effective date before 2009-01-01.
2000-2008 is therefore not a hard year — it is an absent one, and this stage
emits no row for it rather than a zero that would read as a measurement.

THE COUNTING UNIT, AND WHY IT IS NOT THE ROW COUNT
---------------------------------------------------
The national quantity is SUM(policyCount). FEMA defines policyCount as "insured
units in an active status", and it is not 1 nationally: a Residential
Condominium Building Association Policy is one row covering up to 1,203 units.
Counting rows understates FEMA's own published series by about 20% in every
year; summing policyCount matches it to within about 2%. The row count is kept
in every output as a diagnostic column, never as the headline.

Inside the thesis SFH universe policyCount is exactly 1 in every year, so
COUNT(*) and SUM(policyCount) coincide there and the SQ1-SQ4 results are
untouched by this. That equivalence is a property of the SFH filter — which is
what removes condominium master policies — not of the NFIP book, and this stage
re-measures it rather than assuming it.

THE IN-FORCE RULE
-----------------
Asked of 07_acs_nfip_match.in_force_predicate through the checked wrapper
_in_force_sql() below, exactly as every other stage does. The rule is not
written out here in any form. The OpenFEMA API needs the same rule in OData
rather than SQL, so _api_snapshot_filter() builds it and then ASSERTS that the
canonical SQL predicate carries the same three clauses — a translation that
checks itself against the definition instead of drifting from it.

SOURCE VINTAGES, AND WHERE EACH YEAR COMES FROM
------------------------------------------------
2009-2024 come from the local extract. It is checksummed, archived, and will
still exist after OpenFEMA v2 is withdrawn on 2026-10-15, which the API will
not.

2025 comes from the API. That is the stage's rule, set when the local extract
was right-censored at approximately 2025-09; the 2026-08-25 re-pull covers 2025
in full (nfip_source_completeness.csv: local = API in every effective month
through 2025-12), and whether 2025 should now come from the extract is an open
author decision (D2, 2026-10-01), not a change made here. The rule stays. That
is a splice across two vintages of the same dataset version, so it is made only
after a bridge: both sources are computed at 2024-12-31 and compared against a
tolerance fixed BEFORE the comparison (VINTAGE_BRIDGE_MAX_ABS_PCT). If the gate
fails the run stops rather than joining two things that are not the same object.

--api-all-years additionally recomputes the local years from the API as an
independent single-vintage cross-check. It is best effort: the required years
(the bridge year and 2025) must succeed, but the endpoint sheds load under
sustained querying, and losing a cross-check year weakens the evidence without
touching the deliverable, so it is recorded rather than fatal.

Every API response is cached under data/raw/openfema_v2_api/, so a re-run
resumes rather than restarts and costs seconds; the cache is hashed into the
manifest, which is what keeps the 2025 figure reproducible after the endpoint
is withdrawn.
"""

# #####################################################################
# 1  IMPORTS
# #####################################################################
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from config import IN_FORCE_MODE, IN_FORCE_SNAPSHOT_MONTH_DAY

import duckdb
import pandas as pd

import core_io
import labels as GL

# The project's single in-force definition. Reached through the wrapper below,
# never called anywhere else in this file.
_MATCH = core_io.load_sibling("07_acs_nfip_match.py", "_longrun_match")

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The DATA/OUTPUT root. Identical to BASE_DIR unless FIA_PAIR is
# set, in which case this stage's data/processed,
# output/tables and output/logs move under the pass tree
# while BASE_DIR keeps identifying the repository (core_io.run_root).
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
# The figure with the FEMA published series overlaid, and the same figure
# with the reconstructed series only.
FIG_FILES: tuple[str, ...] = ("nfip_policies_in_force_2009_2025.png",
                              "nfip_policies_in_force_2009_2025_plain.png")

# #####################################################################
# 3  CONSTANTS
# #####################################################################

# The local raw extract, relative to the repository root. Resolved here because
# config.NFIP_PATH is stale (see the header).
RAW_RELPATH: str = os.path.join("data", "raw", "FimaNfipPoliciesV2.parquet")

# The first year OpenFEMA v2 can support, and why. Not a tuning parameter: it is
# the dataset's declared temporal coverage.
FIRST_OBSERVABLE_YEAR: int = 2009
FIRST_OBSERVABLE_REASON: str = (
    "OpenFEMA v2 declares its temporal coverage as 'Beginning January 1, 2009 "
    "(ongoing)'; FEMA states it does not hold complete policy records from "
    "before 2009 because of data-retention policy then in force.")

# The requested range, carried into every output so a reader never has to infer
# which years were asked for and which could be answered.
REQUESTED_YEARS: tuple[int, ...] = tuple(range(2009, 2026))
# The broader range the feasibility work covered, documented but not computed.
NOT_OBSERVABLE_YEARS: tuple[int, ...] = tuple(range(2000, 2009))

# The index base for the presentation column.
INDEX_BASE_YEAR: int = 2009

# FEMA, "Total Policies in Force by Calendar Year", measured at calendar
# year-end. The page was retired from fema.gov during 2020; these values are
# from the Internet Archive capture of 2020-06-01, whose own "Last Updated"
# stamp is 05/08/2020. Only the overlap with the microdata is carried here: the
# 1978-2008 part of that table is real and is discussed in the doc, but it is
# not a validation target because no microdata exist to compare it against.
FEMA_PUBLISHED_PIF: dict[int, int] = {
    2009: 5700235, 2010: 5645436, 2011: 5646144, 2012: 5620017, 2013: 5568642,
    2014: 5406725, 2015: 5205094, 2016: 5081470, 2017: 5133785, 2018: 5178978,
}
FEMA_PUBLISHED_SOURCE: str = (
    "FEMA, 'Total Policies in Force by Calendar Year', "
    "https://www.fema.gov/total-policies-force-calendar-year "
    "(page since retired; Internet Archive capture 2020-06-01, "
    "page 'Last Updated: 05/08/2020'). Measured at calendar year-end.")

# The 50 states plus the District of Columbia, as propertyState codes. The
# jurisdiction split is reported rather than chosen silently: FEMA's published
# series turns out to match the ALL-jurisdiction total more closely, which is
# evidence about what that series counts.
STATES_50_DC: frozenset[str] = frozenset(
    "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN "
    "MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA "
    "WV WI WY".split())
TERRITORIES: frozenset[str] = frozenset({"PR", "VI", "GU", "AS", "MP"})

# The years the Puerto Rico break is examined over.
PR_WINDOW: tuple[int, ...] = (2012, 2013, 2014, 2015, 2016)

# --- the source-vintage gate -------------------------------------------------
# Fixed BEFORE the bridge was computed, and stated here so it cannot be chosen
# after seeing the answer. The series exists to be read for year-over-year
# movement; the smallest absolute year-over-year change it carries is 0.16
# percentage points. A vintage difference an order of magnitude below that
# cannot change the sign or the magnitude of any reading taken from the series,
# so it is not a version break. Anything larger is, and stops the run.
VINTAGE_BRIDGE_YEAR: int = 2024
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
# both throttles and retries. These are not arbitrary: at API_TRIES = 6 and a
# 60 s backoff ceiling a single year's run was shed mid-pass, and the throttle
# is what stops the burst that provokes it in the first place.
API_TRIES: int = 9
API_MAX_BACKOFF: float = 120.0
API_MIN_INTERVAL_S: float = 0.35
API_CACHE_RELPATH: str = os.path.join("data", "raw", "openfema_v2_api",
                                      "nfip_snapshot_partitions.json")
# Months of effective-date history each snapshot is partitioned over. NFIP terms
# are annual, but the Flood Insurance Application also offers a 3-year term, so a
# policy effective up to three years before a snapshot can still be in force at
# it. 48 months covers that with a year to spare, and the partition sum is
# checked against an independent total so the coverage is proved, not assumed.
API_LOOKBACK_MONTHS: int = 48
# Wall-clock budget for the OPTIONAL cross-check years (--api-all-years). The
# required years are outside it: they are the deliverable and must succeed or
# stop the run.
API_OPTIONAL_BUDGET_S: float = 900.0


# #####################################################################
# 4  STAGE INPUTS
# #####################################################################

def stage_inputs(base_dir: str) -> list[core_io.StageInput]:
    """The local OpenFEMA extract, the only repository file this stage reads.

    depends_on is empty: the extract is a downloaded OpenFEMA release, derived
    from nothing inside this repository, so no upstream artefact can supersede
    it. The API is not a StageInput because it is not a file; its identity is
    recorded in the manifest instead, together with the digest of the cache the
    responses were written to.
    """
    return [core_io.StageInput(
        path=os.path.join(base_dir, RAW_RELPATH),
        produced_by="(downloaded from OpenFEMA - FimaNfipPoliciesV2)",
    )]


# #####################################################################
# 5  THE IN-FORCE RULE  (one wrapper, checked, used at every site)
# #####################################################################

def _in_force_sql(year: int, alias: str = "") -> str:
    """07's in-force predicate for *year*, checked against config before use.

    The condition itself is defined once, in 07_acs_nfip_match.in_force_predicate,
    and is never written out here. This wrapper only ASSERTS that what came back
    is the condition config.IN_FORCE_MODE declares: under "snapshot" it must name
    the resolved snapshot date and must not carry the annual window's year-open
    bound, and under "window" the reverse.

    The check exists because the failure it catches is SILENT. This stage reports
    a national stock; a predicate that drifted back to the annual window would
    roughly double it, and the result would still look like a plausible policy
    count. Nothing downstream would flag it.
    """
    predicate = _MATCH.in_force_predicate(year, alias=alias)
    window_bound = f">= '{year}-01-01'"
    if IN_FORCE_MODE == "snapshot":
        required, forbidden = f"DATE '{_MATCH.in_force_snapshot_date(year)}'", window_bound
    else:
        required, forbidden = window_bound, "DATE '"
    if required not in predicate or forbidden in predicate:
        raise RuntimeError(
            f"in-force predicate disagrees with config.IN_FORCE_MODE = "
            f"{IN_FORCE_MODE!r}: expected it to contain {required!r} and not "
            f"{forbidden!r}.\n    predicate: {predicate}\n"
            f"  07_acs_nfip_match.in_force_predicate and config have diverged; this "
            f"run would report a national stock under a counting unit nobody chose.")
    return predicate


def _require_snapshot_mode() -> None:
    """This stage is a point-in-time series and has no meaning under the window.

    Refusing is the whole point: under "window" the same code would emit a
    number about policy TERMS and call it a stock.
    """
    if IN_FORCE_MODE != "snapshot":
        raise RuntimeError(
            f"15_nfip_long_run_policy_count requires config.IN_FORCE_MODE == "
            f"'snapshot'; it is {IN_FORCE_MODE!r}. This stage reports a "
            f"point-in-time stock, which the annual window does not define.")


def _api_snapshot_filter(year: int) -> str:
    """The canonical in-force rule for *year*, expressed as an OData filter.

    The OpenFEMA API speaks OData, not SQL, so the rule has to be written in a
    second syntax. To stop the two from drifting, the canonical SQL predicate is
    fetched from the checked wrapper and its clauses are asserted here: same
    snapshot date, same three conditions, same cancellation handling. If 07 or
    config changes in a way this translation does not follow, the assertion
    fails instead of the API quietly answering a different question.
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
    """OData clause restricting policyEffectiveDate to [start, end)."""
    return (f" and policyEffectiveDate ge '{start}T00:00:00.000Z'"
            f" and policyEffectiveDate lt '{end}T00:00:00.000Z'")


def month_windows(year: int, months_back: int) -> list[tuple[str, str]]:
    """Half-open [start, end) month windows ending with *year*-12."""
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
    """A retrying, caching reader for the OpenFEMA v2 policy endpoint.

    Every result is cached to disk by query, for three reasons: the API is slow
    and rate-limited, a re-run must not depend on the service being up, and
    OpenFEMA v2 is withdrawn on 2026-10-15 — after which the cache is the only
    way this series can be reproduced at all. The cache is hashed into the run
    manifest so it is an auditable artefact rather than a convenience.
    """

    def __init__(self, cache_path: str, offline: bool = False) -> None:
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
            except Exception as exc:                       # noqa: BLE001 - reported below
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
        os.makedirs(os.path.dirname(self.cache_path), exist_ok=True)
        with open(self.cache_path, "w", encoding="utf-8") as fh:
            json.dump(self.cache, fh, indent=1, sort_keys=True)

    # --- queries ----------------------------------------------------------
    def count(self, filt: str) -> int:
        """Number of records matching *filt*. One cheap request."""
        def _run() -> int:
            body = self._get({"$inlinecount": "allpages", "$top": "1",
                              "$select": "id", "$filter": filt})
            return int(body["metadata"]["count"])
        return int(self._cached("count|" + filt, _run))

    def sum_extra_units(self, filt: str, expected_rows: int) -> int:
        """sum(policyCount - 1) over records matching *filt*, which must already
        restrict to policyCount > 1.

        Paged, and the page walk is checked against the count the API reported
        for the same filter: a short read would silently undercount the stock,
        and that is exactly the failure this whole stage exists to avoid.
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
        """One year's national stock, with its coverage proof.

        SUM(policyCount) = COUNT(*) + sum(policyCount - 1 | policyCount > 1).
        The API will not scan `policyCount gt 1` across the whole table, but it
        will inside an effective-date window, so the snapshot is partitioned by
        month and the parts are added up. The partition sum is then checked
        against an independently obtained total for the same snapshot: if the
        two agree, the windows demonstrably covered every active record.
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
                 years: "tuple[int, ...] | list[int]") -> pd.DataFrame:
    """Per-jurisdiction active rows and policyCount for every year, in ONE scan.

    The parquet is 4.7 GB. Seventeen separate scans would read it seventeen
    times for no gain: the snapshot conditions are independent column
    comparisons, so they can all be evaluated as FILTER clauses in a single
    grouped aggregate. Only the four columns the rule and the unit need are
    projected.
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
    """Collapse the per-jurisdiction frame to national totals and scope splits."""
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
    """Why one row is not one insured unit: the policyCount distribution, and
    the structural reason for the large values.

    Descriptive only. Nothing here becomes a filter — the whole point of the
    series is that condominium master policies are counted as the units they
    insure, not dropped for being awkward.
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


def sfh_safety_check(con: duckdb.DuckDBPyConnection, raw_sql_path: str,
                     years: "tuple[int, ...] | list[int]") -> pd.DataFrame:
    """policyCount inside the thesis SFH universe, per year.

    This is a code-safety check on the EXISTING analyses, not a historical
    series: it shows that within occupancyType in (1, 11) the row count and the
    insured-unit count coincide, so the national counting-unit finding does not
    reach back into SQ1-SQ4. No trend is computed from it and none should be.
    """
    rows = []
    for y in years:
        pred = _in_force_sql(y)
        r = con.execute(f"""
            SELECT COUNT(*) AS sfh_active_rows,
                   SUM(policyCount)::BIGINT AS sfh_sum_policyCount,
                   MIN(policyCount) AS min_policyCount,
                   MAX(policyCount) AS max_policyCount,
                   SUM(policyCount <> 1)::BIGINT AS n_rows_policycount_ne_1
            FROM read_parquet('{raw_sql_path}')
            WHERE {pred} AND occupancyType IN (1, 11)""").df().iloc[0]
        rows.append({"year": y,
                     "snapshot_date": _MATCH.in_force_snapshot_date(y),
                     **{k: int(v) for k, v in r.items()}})
    out = pd.DataFrame(rows)
    out["count_equals_sum"] = out.sfh_active_rows == out.sfh_sum_policyCount
    return out


def monthly_effective_completeness(con: duckdb.DuckDBPyConnection, raw_sql_path: str,
                                   client: "OpenFemaClient | None",
                                   first_month: str, last_month: str) -> pd.DataFrame:
    """Records by effective month in each source, side by side.

    This is what makes any right-censoring of a source visible rather than
    inferred (the 2026-08-25 extract shows none): a source that has stopped
    receiving records shows a collapse in
    the months before its as-of date, and the comparison names which source it
    is happening in.
    """
    y0, m0 = (int(x) for x in first_month.split("-"))
    y1, m1 = (int(x) for x in last_month.split("-"))
    months: list[tuple[str, str]] = []
    y, m = y0, m0
    while (y, m) <= (y1, m1):
        ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
        months.append((f"{y}-{m:02d}-01", f"{ny}-{nm:02d}-01"))
        y, m = ny, nm

    loc = con.execute(f"""
        SELECT strftime(policyEffectiveDate, '%Y-%m') AS ym, COUNT(*) AS n
        FROM read_parquet('{raw_sql_path}')
        WHERE policyEffectiveDate >= DATE '{months[0][0]}'
          AND policyEffectiveDate < DATE '{months[-1][1]}'
        GROUP BY 1""").df().set_index("ym")["n"].to_dict()

    rows = []
    for start, end in months:
        ym = start[:7]
        rec = {"effective_month": ym,
               "local_extract_records": int(loc.get(ym, 0)),
               "api_records": None}
        if client is not None:
            rec["api_records"] = client.count(
                f"policyEffectiveDate ge '{start}T00:00:00.000Z' and "
                f"policyEffectiveDate lt '{end}T00:00:00.000Z'")
        rows.append(rec)
    out = pd.DataFrame(rows)
    if client is not None:
        out["local_as_share_of_api_pct"] = (
            100 * out.local_extract_records / out.api_records.replace(0, pd.NA)
        ).round(2)
    return out


# #####################################################################
# 8  SERIES ASSEMBLY
# #####################################################################

def add_derived_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Year-over-year change and the 2009 = 100 index, from exact counts.

    Rounding happens here and only here: the differences are formed from the
    unrounded integers, then the presentation columns are rounded, so a reader
    who re-derives a change from the rounded columns gets the same answer.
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
    """Structural checks on every observed year. Violations are reported, not
    silently repaired: a stock below its own row count means the counting unit
    broke, and quietly clamping it would hide exactly that."""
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
    """The series against FEMA's published calendar-year-end counts.

    Levels AND movements: a reconstruction can sit a fixed distance below a
    published aggregate and still reproduce its dynamics exactly, and that is a
    different — and for a descriptive trend, more relevant — claim than matching
    the level. Both are reported so neither can be quoted alone.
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
    """Local vintage against API vintage, at every year both can see.

    The design requires one bridge year. Sixteen are reported because the
    question the bridge answers — are these two sources the same statistical
    object — is answered far better by sixteen agreements than by one.
    """
    l = local.set_index("year")
    a = api.set_index("year")
    rows = []
    for y in sorted(set(l.index) & set(a.index)):
        lp, ap = int(l.at[y, "policies_in_force"]), int(a.at[y, "policies_in_force"])
        lr, ar = int(l.at[y, "active_rows"]), int(a.at[y, "active_rows"])
        rows.append({
            "year": y,
            "snapshot_date": l.at[y, "snapshot_date"],
            "local_policies_in_force": lp,
            "api_policies_in_force": ap,
            "policies_absolute_difference": ap - lp,
            "policies_pct_difference": round(100 * (ap - lp) / lp, 5),
            "local_active_rows": lr,
            "api_active_rows": ar,
            "rows_absolute_difference": ar - lr,
            "rows_pct_difference": round(100 * (ar - lr) / lr, 5),
            "is_designated_bridge_year": y == VINTAGE_BRIDGE_YEAR,
            "gate_max_abs_pct": VINTAGE_BRIDGE_MAX_ABS_PCT,
            "gate_rationale": VINTAGE_BRIDGE_RATIONALE,
            "gate_passed": abs(100 * (ap - lp) / lp) <= VINTAGE_BRIDGE_MAX_ABS_PCT,
        })
    return pd.DataFrame(rows)


def reproduction_table(new: pd.DataFrame, prior_csv: str) -> pd.DataFrame:
    """This stage against the completed feasibility diagnostic, year by year.

    Production code that silently disagrees with the diagnostic it was built
    from has changed something nobody decided to change, so the comparison is an
    artefact rather than a console check.
    """
    if not os.path.exists(prior_csv):
        return pd.DataFrame([{"note": f"prior diagnostic not found at {prior_csv}"}])
    prior = pd.read_csv(prior_csv)
    prior = prior[prior.n_policies_in_force.notna()][
        ["year", "n_policies_in_force", "n_contracts_rows_after_cancellation"]]
    prior.columns = ["year", "diagnostic_policies_in_force", "diagnostic_active_rows"]
    m = new.merge(prior, on="year", how="inner")
    m["policies_difference"] = (m.policies_in_force - m.diagnostic_policies_in_force).astype("Int64")
    m["rows_difference"] = (m.active_rows - m.diagnostic_active_rows).astype("Int64")
    m["exact_match"] = (m.policies_difference == 0) & (m.rows_difference == 0)
    return m[["year", "snapshot_date", "policies_in_force", "diagnostic_policies_in_force",
              "policies_difference", "active_rows", "diagnostic_active_rows",
              "rows_difference", "exact_match"]]


def puerto_rico_table(juris: pd.DataFrame, national: pd.DataFrame) -> pd.DataFrame:
    """Puerto Rico across the break, and what it contributed nationally.

    No cause is asserted. The prior diagnostic could not establish one from
    available documentation, and inventing one here would be worse than saying
    so in a column.
    """
    nat = national.set_index("year")["policies_in_force"].to_dict()
    pr = (juris[juris.propertyState == "PR"]
          .set_index("year")["policies_in_force"].to_dict())
    rows = []
    for y in sorted(pr):
        prev_pr, prev_nat = pr.get(y - 1), nat.get(y - 1)
        d_pr = pr[y] - prev_pr if prev_pr is not None else None
        d_nat = nat[y] - prev_nat if prev_nat is not None else None
        rows.append({
            "year": y,
            "puerto_rico_policies_in_force": int(pr[y]),
            "pr_yoy_absolute_change": d_pr,
            "pr_yoy_pct_change": (round(100 * d_pr / prev_pr, 3)
                                  if prev_pr else None),
            "national_policies_in_force": int(nat[y]),
            "pr_share_of_national_pct": round(100 * pr[y] / nat[y], 4),
            "national_yoy_absolute_change": d_nat,
            "pr_contribution_to_national_change_pct": (
                round(100 * d_pr / d_nat, 2)
                if d_pr is not None and d_nat not in (None, 0) else None),
            "in_break_window": y in PR_WINDOW,
            "cause_established": False,
            "note": ("unexplained in available data and documentation; no cause "
                     "asserted. Puerto Rico is retained in the all-jurisdiction "
                     "series — an unusual pattern is not grounds for removal."),
        })
    return pd.DataFrame(rows)


# #####################################################################
# 9  FIGURE  (diagnostic only; the frozen figure pipeline is untouched)
# #####################################################################

def write_diagnostic_figure(series: pd.DataFrame, path: str,
                            with_published: bool = True) -> bool:
    """A plain line chart of the series for human review.

    with_published=False draws the reconstructed series only: no FEMA published
    series and no legend, on the same axes, under the first title line only.

    Project plotting defaults, deliberately: this figure exists to let a person
    look at the numbers, and the thesis-facing version belongs to the figure
    refactor, not here. A year with no observation is shaded and annotated;
    the line itself joins the observed years (no year of 2009-2025 is missing).
    """
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception as exc:                               # noqa: BLE001
        print(f"  figure skipped: matplotlib unavailable ({type(exc).__name__}: {exc})")
        return False

    obs = series[series.policies_in_force.notna()]
    missing = series[series.policies_in_force.isna()]

    fig, ax = plt.subplots(figsize=(10, 5.5))
    ax.plot(obs.year, obs.policies_in_force / 1e6, marker="o", label="Reconstructed (OpenFEMA microdata)")
    off_years = [y for y in FEMA_PUBLISHED_PIF if y in set(series.year)]
    if with_published and off_years:
        ax.plot(off_years, [FEMA_PUBLISHED_PIF[y] / 1e6 for y in off_years],
                marker="s", linestyle="--", label="FEMA published (calendar year-end)")
    for _, r in missing.iterrows():
        ax.axvspan(r.year - 0.4, r.year + 0.4, alpha=0.12, color="grey")
        ax.annotate("no\nobservation", (r.year, ax.get_ylim()[0]),
                    ha="center", va="bottom", fontsize=8)
    ax.set_xlabel("Year")
    ax.set_ylabel(f"{GL.label('policies_in_force').capitalize()} at 31 December (million)")
    title = f"National NFIP {GL.label('policies_in_force')}, 31 December of each year"
    if with_published:
        title += "\nSUM(policyCount); all NFIP jurisdictions"
    ax.set_title(title)
    ax.set_xticks(list(series.year))
    ax.tick_params(axis="x", rotation=45)
    ax.grid(alpha=0.3)
    if with_published:
        ax.legend()
    fig.tight_layout()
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
    """Build the series, validate it, and write the tables. Orchestration only."""
    # Author decision 3, 2026-08-25: this stage is defined for the primary
    # pass on the primary universe only. Its paths would resolve under a
    # pass, which is exactly why the refusal is explicit — a resolvable
    # path is not a specified design.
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
    local_years = [y for y in REQUESTED_YEARS if y <= 2024]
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
    # The API is REQUIRED for two years and optional for the rest. 2025 is the
    # year the stage takes from the API only, and VINTAGE_BRIDGE_YEAR is the year the
    # two sources are compared at; without both, 2025 cannot be published at all.
    # Every other year is a cross-check, so a third-party outage there degrades
    # the evidence rather than the deliverable — it is recorded as a warning
    # instead of failing a run whose required output is already complete.
    client = None
    nat_api = pd.DataFrame()
    api_failures: dict[int, str] = {}
    if use_api:
        print("\n[2] OpenFEMA v2 API — refreshed source (dataset frozen 2026-06-01)")
        client = OpenFemaClient(os.path.join(base_dir, API_CACHE_RELPATH), offline=offline)
        required = [VINTAGE_BRIDGE_YEAR, 2025]
        # Required years FIRST, deliberately. The endpoint sheds load and a
        # cross-check year can take many minutes of backoff; querying in year
        # order would leave the deliverable queued behind work that is optional
        # by construction, and an outage late in the run would then cost the
        # series rather than the cross-check it was supposed to cost.
        optional = [y for y in REQUESTED_YEARS if y not in required] if api_all_years else []
        recs = []
        optional_started = None
        for y in required + optional:
            # The optional phase is bounded. A shed request retries with backoff,
            # and a year that keeps being shed can absorb hours across its ~50
            # partition queries — for evidence that is, by construction, a bonus.
            # Cached years cost nothing and are always taken; the budget only
            # stops the run from chasing an endpoint that is refusing to serve.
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
                        f"{VINTAGE_BRIDGE_YEAR} is the source-vintage bridge year and "
                        f"2025 is taken from the API only. Without both, "
                        f"2025 must not be published.\n{exc}") from exc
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
        warnings.append("API pass skipped; the stage takes 2025 from the API only, so "
                        "the series ends at 2024.")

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
        row = bridge[bridge.is_designated_bridge_year]
        if row.empty:
            raise RuntimeError(
                f"the designated bridge year {VINTAGE_BRIDGE_YEAR} is not present in "
                f"both sources; the vintage gate cannot be evaluated.")
        gate_passed = bool(row.iloc[0].gate_passed)
        print(f"    gate: {'PASSED' if gate_passed else 'FAILED'} "
              f"({row.iloc[0].policies_pct_difference:+.5f}% vs "
              f"+/-{VINTAGE_BRIDGE_MAX_ABS_PCT}%)")
        if not gate_passed:
            raise RuntimeError(
                f"[STOP] the {VINTAGE_BRIDGE_YEAR} bridge differs by "
                f"{row.iloc[0].policies_pct_difference:+.5f}%, outside the gate of "
                f"+/-{VINTAGE_BRIDGE_MAX_ABS_PCT}% fixed before the comparison.\n"
                f"  {VINTAGE_BRIDGE_RATIONALE}\n"
                f"  The two vintages are not the same statistical object. Do not "
                f"splice them; recompute the whole series from one source or return "
                f"this to the author.")

    # --- the published series --------------------------------------------
    # 2009-2024 come from the local extract: it is a checksummed, archived file,
    # it reproduces the completed diagnostic exactly, and it will still exist
    # after OpenFEMA v2 is withdrawn. 2025 comes from the API, by the stage's rule
    # (see the module docstring). That is a splice, so it is made only after the
    # bridge gate passes, and the source of every year is named in its own row
    # rather than left to a footnote.
    series = nat_local[["year", "snapshot_date", "policies_in_force", "active_rows",
                        "data_source", "source_vintage",
                        "policies_in_force_50_states_dc",
                        "policies_in_force_territories"]].copy()
    series["completeness_status"] = "COMPLETE"
    series["notes"] = ""

    api_2025 = nat_api[nat_api.year == 2025] if not nat_api.empty else pd.DataFrame()
    if not api_2025.empty and gate_passed:
        r = api_2025.iloc[0]
        tail = pd.DataFrame([{
            "year": 2025, "snapshot_date": r.snapshot_date,
            "policies_in_force": int(r.policies_in_force),
            "active_rows": int(r.active_rows),
            "data_source": "OpenFEMA v2 API",
            "source_vintage": "API, dataset frozen 2026-06-01",
            "policies_in_force_50_states_dc": pd.NA,
            "policies_in_force_territories": pd.NA,
            "completeness_status": "COMPLETE",
            "notes": ("from the refreshed OpenFEMA v2 source, by the stage's rule (the "
                      "local extract agrees month by month, nfip_source_completeness.csv)"
                      f". Appended after the "
                      f"{VINTAGE_BRIDGE_YEAR} vintage bridge passed a gate fixed "
                      f"before the comparison. Jurisdiction split not computed for "
                      f"this year (it is a local-extract diagnostic)."),
        }])
    else:
        why = ("no refreshed source was read in this run" if api_2025.empty
               else "the source-vintage bridge did not pass")
        tail = pd.DataFrame([{
            "year": 2025, "snapshot_date": _MATCH.in_force_snapshot_date(2025),
            "policies_in_force": pd.NA, "active_rows": pd.NA,
            "data_source": "none", "source_vintage": "n/a",
            "policies_in_force_50_states_dc": pd.NA,
            "policies_in_force_territories": pd.NA,
            "completeness_status": "INCOMPLETE SOURCE",
            "notes": (f"2025 is taken from the API only, and {why}"),
        }])
    series = pd.concat([series, tail], ignore_index=True)
    series["validation_status"] = [
        "validated against FEMA published series" if y in FEMA_PUBLISHED_PIF
        else ("not observed" if pd.isna(v)
              else "no official FEMA aggregate located for this year")
        for y, v in zip(series.year, series.policies_in_force)]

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

    # --- validation, reproduction, scope, PR, completeness ----------------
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

    print("\n[6] reproduction of the completed feasibility diagnostic")
    prior_csv = os.path.join(RUN_ROOT, "output", "tables", "pipeline",
                             "nfip_long_run", "feasibility_2000_2025",
                             "annual_policy_snapshot_counts_2000_2025.csv")
    repro = reproduction_table(nat_local, prior_csv)
    if "exact_match" in repro.columns:
        n_ok = int(repro.exact_match.sum())
        print(f"    {n_ok}/{len(repro)} years reproduce the diagnostic exactly")
        if n_ok != len(repro):
            bad = repro[~repro.exact_match]
            for _, r in bad.iterrows():
                print(f"      {int(r.year)}: policies {r.policies_difference:+}, "
                      f"rows {r.rows_difference:+}")
            raise RuntimeError(
                "[STOP] production does not reproduce the completed diagnostic. "
                "Something changed that nobody decided to change; resolve before "
                "publishing.")
    else:
        warnings.append("prior diagnostic counts not found; reproduction not checked")

    print("\n[7] jurisdiction scope, Puerto Rico, source completeness")
    scope_tbl = nat_local[[
        "year", "policies_in_force", "policies_in_force_50_states_dc",
        "policies_in_force_territories", "active_rows", "active_rows_50_states_dc",
        "active_rows_territories", "n_states_50_dc_present", "states_50_dc_missing",
        "territories_present", "other_state_codes_present"]].copy()
    scope_tbl["territories_share_of_all_pct"] = (
        100 * scope_tbl.policies_in_force_territories / scope_tbl.policies_in_force).round(4)
    scope_tbl["fema_published_matches_scope"] = [
        ("all jurisdictions closer" if y in FEMA_PUBLISHED_PIF and
         abs(scope_tbl.loc[scope_tbl.year == y, "policies_in_force"].iloc[0] - FEMA_PUBLISHED_PIF[y])
         < abs(scope_tbl.loc[scope_tbl.year == y, "policies_in_force_50_states_dc"].iloc[0] - FEMA_PUBLISHED_PIF[y])
         else ("50+DC closer" if y in FEMA_PUBLISHED_PIF else "no official comparator"))
        for y in scope_tbl.year]
    pr = puerto_rico_table(juris_local, nat_local)
    completeness = monthly_effective_completeness(
        con, raw_sql_path, client, "2024-01", "2026-06")

    print("\n[8] counting-unit diagnostics")
    cu = counting_unit_diagnostic(con, raw_sql_path, 2024)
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
    sfh = sfh_safety_check(con, raw_sql_path, local_years)
    if not bool(sfh.count_equals_sum.all()):
        warnings.append("policyCount is not identically 1 in the SFH universe in "
                        "every year; the SQ1-SQ4 safety claim needs re-examination")
    print(f"    SFH universe: COUNT(*) == SUM(policyCount) in "
          f"{int(sfh.count_equals_sum.sum())}/{len(sfh)} years")

    # --- write ------------------------------------------------------------
    print("\n[9] writing")
    core_io.write_table(series, out_dir, "nfip_policies_in_force_2009_2025.csv",
                        written, base_dir)
    core_io.write_table(val, out_dir,
                        "nfip_policies_in_force_validation_2009_2018.csv",
                        written, base_dir)
    core_io.write_table(cu, out_dir,
                        "nfip_policycount_counting_unit_diagnostic.csv",
                        written, base_dir)
    core_io.write_table(bridge if not bridge.empty
                        else pd.DataFrame([{"note": "API pass not run (--no-api)"}]),
                        out_dir, "nfip_2025_source_bridge.csv", written, base_dir)
    core_io.write_table(completeness, out_dir, "nfip_source_completeness.csv",
                        written, base_dir)
    core_io.write_table(scope_tbl, out_dir, "nfip_jurisdiction_scope.csv",
                        written, base_dir)
    core_io.write_table(pr, out_dir, "nfip_puerto_rico_diagnostic.csv",
                        written, base_dir)
    core_io.write_table(repro, out_dir, "nfip_diagnostic_reproduction.csv",
                        written, base_dir)
    core_io.write_table(sfh, out_dir, "nfip_sfh_counting_unit_safety_check.csv",
                        written, base_dir)

    fig_written: list[str] = []
    for fig_name, with_published in zip(FIG_FILES, (True, False)):
        fig_path = os.path.join(base_dir, FIG_DIR, fig_name)
        if write_diagnostic_figure(series, fig_path, with_published=with_published):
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
            "required_years": [VINTAGE_BRIDGE_YEAR, 2025],
            "cross_check_years_requested": bool(api_all_years),
            "cross_check_years_delivered": sorted(
                int(y) for y in nat_api.year if int(y) not in (VINTAGE_BRIDGE_YEAR, 2025)),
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
                    "role": ("source for 2009-2024; covers 2025 but is not used for it "
                             "(the stage takes 2025 from the API)"),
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
                "passed": gate_passed,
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
            # Figures are untracked; their sha256 is tracked here (CL-3.5).
            "figure_sha256": {core_io.project_relative(p, base_dir):
                              core_io.sha256_file(p) for p in fig_written},
        },
    )
    manifest_rel = core_io.write_manifest(os.path.join(RUN_ROOT, OUT_MANIFEST),
                                          manifest, base_dir)
    core_io.write_manifest(os.path.join(out_dir, "provenance.json"), manifest, base_dir)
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
                        help="skip the OpenFEMA API pass. The series then ends at "
                             "2024 and 2025 is written as NA, because the stage takes "
                             "2025 from the API only.")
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
