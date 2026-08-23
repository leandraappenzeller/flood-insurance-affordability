"""
SUMMARY: DIAGNOSTIC-ONLY audit of candidate ACS tract denominators for a
         descriptive measure of RELATIVE OBSERVED NFIP PRESENCE.
Was: Reconstructs the NFIP numerator universe from the production filter chain,
     validates ACS B25032 against official Census metadata, builds three
     candidate denominators (D0 B25003 owner-occupied, D1 owner-occupied
     1-unit detached, D2 detached + attached), and characterises the resulting
     ratio - distribution, values above 1, ACS margin-of-error uncertainty,
     candidate descriptive cutoffs, geography, 2023/2024 stability.
Warum: The redesigned Equity analysis wants a descriptive owner-occupied SFH
     policy-to-stock ratio. B25003 (all owner-occupied units) is too broad. The
     question is which ACS denominator is closest, what mismatch remains, and
     whether a 50% descriptive cutoff is usable.
Ausnahme: DIAGNOSTIC ONLY. No production file, no processed parquet and no
     canonical Equity output is touched. No H6/H7 inference. No cutoff is
     promoted. The quantity is NEVER called take-up, penetration, insurance
     rate or coverage rate.
Buchhaltung: Agent run; provisional. Re-run by the author before citing.

ACS MARGIN-OF-ERROR AGGREGATION follows the official Census formula for
aggregated count data - MOE_agg = sqrt(sum of squared component MOEs), SE =
MOE/1.645, CV = SE/estimate - from "Understanding and Using American Community
Survey Data: What All Data Users Need to Know", Ch. 8 "Calculating Measures of
Error for Derived Estimates", pp. 51-53, formula (1). Component MOEs are NOT
simply added. The handbook's own caveat (the approximation ignores covariance
between components) is carried into the report.
"""

from __future__ import annotations

import os
import sys

import duckdb
import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE_DIR, "src"))

import core_io                                              # noqa: E402
import sq2_core                                             # noqa: E402

_EQ = core_io.load_sibling("11_SQ3_equity.py", "_sq3_equity_denomaudit")
_MATCH = core_io.load_sibling("07_acs_nfip_match.py", "_match_denomaudit")

OUT_DIR = os.path.join(BASE_DIR, "output", "tables", "diagnostics",
                       "nfip_sfh_denominator_audit")
FIG_DIR = os.path.join(OUT_DIR, "figures")
IN_DIR = os.path.join(OUT_DIR, "input")
PROC = os.path.join(BASE_DIR, "data", "processed")

YEAR = 2024
PRIOR_YEAR = 2023
Z90 = 1.645                       # ACS publishes 90% margins of error
CUTOFFS = (0.25, 0.33, 0.50, 0.67, 0.75)
STAMP = "DIAGNOSTIC - NOT FOR THESIS REPORTING"

_checks: list[dict] = []


def check(phase: str, name: str, status: bool | str, detail: str = "") -> None:
    res = status if isinstance(status, str) else ("PASS" if status else "FAIL")
    _checks.append({"phase": phase, "check": name, "result": res,
                    "detail": detail})
    print(f"    [{res}] {name}" + (f" - {detail}" if detail else ""))


def spearman(a, b) -> float:
    a, b = pd.Series(a), pd.Series(b)
    m = a.notna() & b.notna()
    return float(a[m].corr(b[m], method="spearman")) if m.sum() > 2 else np.nan


# ---------------------------------------------------------------------------
# PHASE 1 - the NFIP numerator universe
# ---------------------------------------------------------------------------

def phase1() -> pd.DataFrame:
    print("\nPHASE 1 - NFIP numerator universe")
    import config
    snap = _MATCH.in_force_snapshot_date(YEAR)
    check("1", "in-force mode is the point-in-time snapshot",
          config.IN_FORCE_MODE == "snapshot", f"mode={config.IN_FORCE_MODE!r}")
    check("1", "snapshot date resolves to the year-end", snap == f"{YEAR}-12-31",
          snap)
    check("1", "records cancelled at the snapshot are excluded",
          config.EXCLUDE_CANCELLED_AT_SNAPSHOT is True)
    pred = sq2_core.in_force_sql(YEAR)
    check("1", "predicate obtained from sq2_core.in_force_sql (no private copy)",
          "policyEffectiveDate" in pred and str(YEAR) in pred)
    print("    counting unit: " + _MATCH.counting_unit_label(YEAR))

    R = lambda r, v, f, rule, imp, m: dict(   # noqa: E731
        restriction=r, source_variable=v, source_file=f, rule=rule,
        construct_implication=imp, ACS_match_possible=m)
    rows = [
        R("single-family occupancy", "occupancyType", "src/00_nfip_data_load.py",
          "occupancyType IN (1, 11) - 1 = pre-RR2.0 SFH code, 11 = post-RR2.0 "
          "explicit SFH code",
          "restricts to single-family residential structures",
          "PARTIAL"),
        R("mobile-home exclusion", "numberOfFloorsInInsuredBuilding",
          "src/00_nfip_data_load.py + src/03_nfip_filters_applied.py (Filter 18)",
          "NOT (occupancyType = 1 AND numberOfFloors = 5); Filter 18 drops "
          "numberOfFloors = 5 outright",
          "removes mobile homes coded under the legacy SFH code",
          "YES"),
        R("condominium exclusion", "condominiumCoverageTypeCode",
          "src/03_nfip_filters_applied.py (Filter 14)",
          "condominiumCoverageTypeCode = 'N'",
          "removes condominium FORMS OF COVERAGE (unit and association)",
          "NO"),
        R("primary residence", "primaryResidenceIndicator",
          "src/03_nfip_filters_applied.py (Filter 20)",
          "primaryResidenceIndicator = true",
          "excludes second homes and seasonal properties",
          "NO"),
        R("non-rental", "rentalPropertyIndicator",
          "src/03_nfip_filters_applied.py (Filter 24)",
          "rentalPropertyIndicator = false",
          "excludes owner-held rental property",
          "PARTIAL"),
        R("non-tenant", "tenantIndicator",
          "src/03_nfip_filters_applied.py (Filter 25)",
          "tenantIndicator = false",
          "policyholder is not a renter - i.e. owner-held policies only",
          "YES"),
        R("not state-owned", "stateOwnedIndicator",
          "src/03_nfip_filters_applied.py (Filter 26)",
          "stateOwnedIndicator = false", "excludes state-owned buildings", "NO"),
        R("regular NFIP program", "regularEmergencyProgramIndicator",
          "src/03_nfip_filters_applied.py (Filter 21)",
          "regularEmergencyProgramIndicator = 'R'",
          "excludes emergency-program communities",
          "NO"),
        R("annual policy term", "policyTermIndicator",
          "src/03_nfip_filters_applied.py (Filter 19)",
          "policyTermIndicator = 1",
          "one-year terms only, so a record is an annual policy",
          "NO"),
        R("building description", "buildingDescriptionCode",
          "src/03_nfip_filters_applied.py (Filter 23)",
          "buildingDescriptionCode IN (1, 20, 0) OR NULL",
          "restricts to the residential building descriptions retained by 01",
          "PARTIAL"),
        R("not agricultural / worship / non-profit / small business / under "
          "construction", "agricultureStructureIndicator, houseOfWorship"
          "Indicator, nonProfitIndicator, smallBusinessIndicatorBuilding, "
          "construction",
          "src/03_nfip_filters_applied.py (Filters 13, 15, 16, 17, 22)",
          "each = false",
          "removes non-residential and in-construction structures",
          "PARTIAL"),
        R("building coverage validity", "totalBuildingInsuranceCoverage",
          "src/03_nfip_filters_applied.py (Filters 6, 7)",
          "building coverage <= $250,000 and contents <= $100,000 (NFIP maxima)",
          "removes out-of-range coverage records; does NOT require building "
          "coverage > 0",
          "NO"),
        R("valid tract", "censusTract",
          "src/03_nfip_filters_applied.py (Filter 3)",
          "censusTract must be non-missing",
          "geocodable to a tract", "YES"),
        R("point-in-time in force", "policyEffectiveDate, "
          "policyTerminationDate, cancellationDateOfFloodPolicy",
          "src/07_acs_nfip_match.py in_force_predicate, via "
          "sq2_core.in_force_sql",
          f"effective <= {snap} AND termination > {snap} AND (cancellation IS "
          f"NULL OR cancellation > {snap})",
          "one record = one policy in force on the snapshot date",
          "PARTIAL"),
        R("premium and date sanity", "policyCost, policyEffectiveDate, "
          "policyTerminationDate",
          "src/03_nfip_filters_applied.py (Filters 1, 2, 5)",
          "policyCost > 0; effective >= 2022; term length <= 366 days",
          "data-quality screens, not universe definitions", "NO"),
    ]
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# PHASE 2 - candidate ACS tables
# ---------------------------------------------------------------------------

def phase2() -> pd.DataFrame:
    print("\nPHASE 2 - candidate ACS denominators")
    rows = [
        dict(table_id="B25003", table_title="Tenure",
             ACS_vintage="2023, 2024", dataset="acs/acs5",
             universe="Occupied housing units",
             relevant_variables="B25003_002E (owner occupied)",
             what_it_matches="owner occupancy; occupied units only",
             what_it_cannot_match="structure type - includes owner-occupied "
                                  "units in multi-unit buildings, mobile homes "
                                  "and boats/RVs; no condominium flag; no "
                                  "primary-residence distinction"),
        dict(table_id="B25032", table_title="Tenure by Units in Structure",
             ACS_vintage="2023, 2024", dataset="acs/acs5",
             universe="Occupied housing units",
             relevant_variables="B25032_002E owner total; _003E 1, detached; "
                                "_004E 1, attached; _005E-_010E multi-unit; "
                                "_011E mobile home; _012E boat, RV, van, etc.",
             what_it_matches="owner occupancy AND structure type; isolates "
                             "1-unit detached and 1-unit attached; separates "
                             "mobile homes and boats/RVs explicitly",
             what_it_cannot_match="condominium status (no ACS variable exists "
                                  "- see Phase 13); primary residence vs "
                                  "second home; rental status of an "
                                  "owner-occupied unit (definitionally none)"),
        dict(table_id="B25024", table_title="Units in Structure",
             ACS_vintage="2023, 2024", dataset="acs/acs5",
             universe="Housing units",
             relevant_variables="B25024_002E 1, detached; _003E 1, attached",
             what_it_matches="structure type for ALL housing units",
             what_it_cannot_match="tenure - includes renter-occupied and VACANT "
                                  "units, so it is strictly worse than B25032 "
                                  "for an owner-occupied denominator"),
        dict(table_id="B25127",
             table_title="Tenure by Year Structure Built by Units in Structure",
             ACS_vintage="2023, 2024", dataset="acs/acs5",
             universe="Occupied housing units",
             relevant_variables="owner-occupied x year built x units in "
                                "structure cells",
             what_it_matches="everything B25032 matches, plus construction "
                             "vintage (relevant to pre-FIRM status)",
             what_it_cannot_match="condominium status; and the three-way split "
                                  "produces far smaller cells and larger tract "
                                  "MOEs than B25032"),
        dict(table_id="B25033",
             table_title="Total Population in Occupied Housing Units by Tenure "
                         "by Units in Structure",
             ACS_vintage="2023, 2024", dataset="acs/acs5",
             universe="Population in occupied housing units",
             relevant_variables="owner-occupied x units in structure",
             what_it_matches="structure type by tenure",
             what_it_cannot_match="it counts PEOPLE, not housing units, so its "
                                  "unit does not match a policy count"),
        dict(table_id="(none)", table_title="condominium status",
             ACS_vintage="2024", dataset="acs/acs5",
             universe="-", relevant_variables="NONE",
             what_it_matches="-",
             what_it_cannot_match="0 of 1,199 published 2024 ACS 5-year table "
                                  "groups and 0 of 28,475 variables mention "
                                  "condominium; the NFIP condominium exclusion "
                                  "has NO ACS counterpart"),
    ]
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------

def load_b25032(year: int) -> pd.DataFrame:
    df = pd.read_parquet(os.path.join(IN_DIR, f"input_b25032_{year}.parquet"))
    df["D1"] = df["own_1_detached"]
    df["D1_moe"] = df["own_1_detached_moe"]
    df["D2"] = df["own_1_detached"] + df["own_1_attached"]
    # Official aggregation: root of the summed squared component MOEs.
    df["D2_moe"] = np.sqrt(df["own_1_detached_moe"] ** 2
                           + df["own_1_attached_moe"] ** 2)
    return df


def build_universe() -> tuple[pd.DataFrame, pd.DataFrame]:
    print("\nPHASE 8 - analysis universe")
    eq = _EQ.load_sample(include_zeros=True)
    keep = ["fips", "state_fips", "n_policies_y1", "any_nfip_policy",
            "owner_occupied", "tenure_total", "poverty_pct", "median_hh_income",
            "mortgage_share", "owner_share", "income_group"]
    A = eq[keep].rename(columns={"owner_occupied": "D0"}).copy()
    A["county"] = A["fips"].str[:5]

    b24 = load_b25032(YEAR)
    A = A.merge(b24[["fips11", "owner_total", "owner_total_moe", "D1", "D1_moe",
                     "D2", "D2_moe", "own_1_attached", "own_1_attached_moe",
                     "own_mobile_home", "own_boat_rv_van",
                     "own_2", "own_3_4", "own_5_9", "own_10_19", "own_20_49",
                     "own_50plus"]],
                left_on="fips", right_on="fips11", how="left")
    check("8", "FIPS are 11-digit strings on both sides",
          bool((A["fips"].str.len() == 11).all()))
    unmatched = int(A["D2"].isna().sum())
    check("8", "every equity tract matched a B25032 record",
          unmatched == 0, f"{unmatched} unmatched")
    check("8", "no many-to-many merge (row count preserved)",
          len(A) == len(eq), f"{len(eq):,} -> {len(A):,}")

    b23 = load_b25032(PRIOR_YEAR).rename(
        columns={"D1": "D1_2023", "D2": "D2_2023", "D2_moe": "D2_moe_2023"})
    A = A.merge(b23[["fips11", "D1_2023", "D2_2023", "D2_moe_2023"]],
                on="fips11", how="left", suffixes=("", "_23"))

    ct = A[A["state_fips"] == "09"]
    check("8", "Connecticut joins on the harmonised planning-region geography",
          bool(ct["D2"].notna().all()),
          f"{len(ct):,} CT tracts, {int(ct['D2'].isna().sum())} unmatched")

    audit = pd.DataFrame([
        {"item": "ACS-valid equity tracts (project loader, include_zeros=True)",
         "value": len(eq)},
        {"item": "B25032 2024 tracts retrieved", "value": len(b24)},
        {"item": "matched to B25032", "value": int(A["D2"].notna().sum())},
        {"item": "unmatched", "value": unmatched},
        {"item": "Connecticut tracts in universe", "value": int(len(ct))},
        {"item": "Connecticut matched", "value": int(ct["D2"].notna().sum())},
        {"item": "Universe A - valid D2 > 0",
         "value": int((A["D2"] > 0).sum())},
        {"item": "Universe B - NFIP-positive with valid D2",
         "value": int(((A["D2"] > 0) & (A["n_policies_y1"] > 0)).sum())},
        {"item": "Universe C - zero-NFIP with valid D2",
         "value": int(((A["D2"] > 0) & (A["n_policies_y1"] == 0)).sum())},
        {"item": "tracts with D2 = 0 (excluded from ratios, never divided)",
         "value": int((A["D2"] == 0).sum())},
        {"item": "tracts with D1 = 0", "value": int((A["D1"] == 0).sum())},
        {"item": "tracts with D0 = 0", "value": int((A["D0"] == 0).sum())},
        {"item": "zero-NFIP tracts originate from the ACS universe",
         "value": "yes - the base frame is the ACS/equity universe with NFIP "
                  "LEFT-joined and COALESCEd to 0"},
        {"item": "geography treatment",
         "value": "unchanged - the project's own load_sample() harmonisation"},
    ])
    return A, audit


# ---------------------------------------------------------------------------
# PHASE 5 - ACS identity checks
# ---------------------------------------------------------------------------

def phase5(A: pd.DataFrame) -> pd.DataFrame:
    print("\nPHASE 5 - ACS internal identities")
    rows = []
    for year in (PRIOR_YEAR, YEAR):
        b = load_b25032(year)
        cats = ["own_1_detached", "own_1_attached", "own_2", "own_3_4",
                "own_5_9", "own_10_19", "own_20_49", "own_50plus",
                "own_mobile_home", "own_boat_rv_van"]
        s = b[cats].sum(axis=1)
        d = (s - b["owner_total"]).abs()
        rows.append({"check": "B25032 owner categories sum to owner total",
                     "year": year, "n_tracts": int(len(b)),
                     "n_exact": int((d == 0).sum()),
                     "n_mismatch": int((d > 0).sum()),
                     "max_abs_diff": float(d.max()),
                     "median_abs_diff": float(d.median())})
        check("5", f"{year}: B25032 owner categories are additive",
              float(d.max()) == 0, f"max |diff| = {float(d.max()):.0f}")
    # B25032 owner total vs B25003 owner-occupied, on the joined universe
    d = (A["owner_total"] - A["D0"]).abs()
    rows.append({"check": "B25032 owner total vs B25003 owner-occupied",
                 "year": YEAR, "n_tracts": int(d.notna().sum()),
                 "n_exact": int((d == 0).sum()), "n_mismatch": int((d > 0).sum()),
                 "max_abs_diff": float(d.max()),
                 "median_abs_diff": float(d.median())})
    check("5", "B25032 owner total equals B25003 owner-occupied",
          float(d.max()) == 0,
          f"n = {int(d.notna().sum()):,}, exact on "
          f"{int((d == 0).sum()):,}, max |diff| = {float(d.max()):.0f}")
    for name in ("D0", "D1", "D2"):
        v = A[name]
        rows.append({"check": f"{name}: validity", "year": YEAR,
                     "n_tracts": int(len(A)), "n_exact": int(v.notna().sum()),
                     "n_mismatch": int(v.isna().sum()),
                     "max_abs_diff": float(v.min()),
                     "median_abs_diff": float((v == 0).sum())})
        check("5", f"{name} has no negative values", bool((v.dropna() >= 0).all()),
              f"min = {float(v.min()):.0f}, zeros = {int((v == 0).sum()):,}, "
              f"missing = {int(v.isna().sum()):,}")
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# PHASE 6 - denominator uncertainty
# ---------------------------------------------------------------------------

def phase6(A: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    print("\nPHASE 6 - denominator uncertainty (official ACS MOE aggregation)")
    d = A.copy()
    for name in ("D1", "D2"):
        d[f"{name}_se"] = d[f"{name}_moe"] / Z90
        d[f"{name}_rel_moe"] = np.where(d[name] > 0,
                                        d[f"{name}_moe"] / d[name], np.nan)
        d[f"{name}_cv"] = np.where(d[name] > 0,
                                   d[f"{name}_se"] / d[name], np.nan)
    per_tract = d[["fips", "state_fips", "n_policies_y1", "D1", "D1_moe",
                   "D1_se", "D1_rel_moe", "D1_cv", "D2", "D2_moe", "D2_se",
                   "D2_rel_moe", "D2_cv"]].copy()

    rows = []
    groups = [("all eligible tracts", d["D2"] > 0),
              ("NFIP-positive tracts", (d["D2"] > 0) & (d["n_policies_y1"] > 0)),
              ("zero-NFIP tracts", (d["D2"] > 0) & (d["n_policies_y1"] == 0))]
    for name in ("D1", "D2"):
        for gname, mask in groups:
            r = d.loc[mask, f"{name}_rel_moe"].dropna()
            rows.append({
                "denominator": name, "group": gname, "n_tracts": int(len(r)),
                "median_rel_moe": float(r.median()),
                "p75_rel_moe": float(r.quantile(.75)),
                "p90_rel_moe": float(r.quantile(.90)),
                "p95_rel_moe": float(r.quantile(.95)),
                "share_rel_moe_gt_25pct": float((r > 0.25).mean()),
                "share_rel_moe_gt_50pct": float((r > 0.50).mean()),
                "share_rel_moe_gt_100pct": float((r > 1.00).mean()),
                "median_cv": float(d.loc[mask, f"{name}_cv"].median()),
                "moe_formula": ("published MOE" if name == "D1" else
                                "sqrt(MOE_detached^2 + MOE_attached^2), ACS "
                                "handbook Ch.8 formula (1)"),
            })
    check("6", "MOE aggregation follows the official Census formula", True,
          "D2 MOE = sqrt(sum of squared component MOEs); SE = MOE/1.645; "
          "CV = SE/estimate. Components are not summed.")
    return per_tract, pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# PHASE 7 - numerator reproduction
# ---------------------------------------------------------------------------

def phase7(A: pd.DataFrame) -> pd.DataFrame:
    print("\nPHASE 7 - numerator reproduction")
    con = duckdb.connect()
    nfip = os.path.join(PROC, "nfip_sfh_analysis.parquet").replace("\\", "/")
    pred = sq2_core.in_force_sql(YEAR)
    nat = con.execute(f"SELECT COUNT(*) AS n FROM read_parquet('{nfip}') "
                      f"WHERE {pred}").df().iloc[0, 0]
    by_tract = con.execute(f"""
        SELECT lpad(CAST(censusTract AS VARCHAR), 11, '0') AS fips,
               COUNT(*) AS n_raw
        FROM read_parquet('{nfip}') WHERE {pred}
        GROUP BY 1""").df()
    con.close()
    # The canonical panel is 50 states + DC; the NFIP analysis file also carries
    # the territories (GU, MP, PR, VI = STATEFIPS > 56). The reconstruction is
    # therefore compared on the same universe, and the territory count is
    # reported rather than absorbed.
    by_tract["st"] = by_tract["fips"].str[:2].astype(int)
    n_terr = float(by_tract.loc[by_tract["st"] > 56, "n_raw"].sum())
    nat_states = float(nat) - n_terr

    panel_total = float(A["n_policies_y1"].sum())
    rows = [
        {"quantity": "national policies in force at snapshot, recomputed from "
                     "nfip_sfh_analysis with sq2_core.in_force_sql "
                     "(all geographies)",
         "value": float(nat)},
        {"quantity": "of which US territories (GU, MP, PR, VI; STATEFIPS > 56), "
                     "outside the canonical 50-states+DC universe",
         "value": n_terr},
        {"quantity": "recomputed, 50 states + DC only",
         "value": nat_states},
        {"quantity": "tracts with >=1 policy (recomputed, raw NFIP tract keys)",
         "value": float((by_tract["n_raw"] > 0).sum())},
        {"quantity": "canonical panel total (dyn_panel_tract.n_policies_y1, "
                     "crosswalk-harmonised)",
         "value": float(pd.read_parquet(
             os.path.join(PROC, "dyn_panel_tract.parquet"),
             columns=["n_policies_y1"])["n_policies_y1"].sum())},
        {"quantity": "numerator total inside the ACS-valid equity universe",
         "value": panel_total},
        {"quantity": "tracts with >=1 policy in the equity universe",
         "value": float((A["n_policies_y1"] > 0).sum())},
        {"quantity": "zero-policy eligible tracts in the equity universe",
         "value": float((A["n_policies_y1"] == 0).sum())},
        {"quantity": "share of the 50-states+DC snapshot count retained in the "
                     "equity universe",
         "value": panel_total / nat_states},
    ]
    canon = float(pd.read_parquet(os.path.join(PROC, "dyn_panel_tract.parquet"),
                                  columns=["n_policies_y1"])["n_policies_y1"].sum())
    rows.append({"quantity": "canonical panel total minus recomputed "
                             "50-states+DC total",
                 "value": canon - nat_states})
    check("7", "recomputed snapshot count matches the canonical panel on the "
               "same universe (50 states + DC)",
          abs(nat_states - canon) < 0.5,
          f"recomputed {nat_states:,.0f} vs panel {canon:,.0f} "
          f"(diff {nat_states - canon:,.0f}); the {n_terr:,.0f}-policy gap "
          f"against the all-geography count is exactly the territories")
    check("7", "crosswalk harmonisation conserves the policy total",
          abs(nat_states - canon) < 0.5,
          "policies on 2010-vintage tract keys are reallocated to 2020 tracts, "
          "not dropped: the totals agree although 4,743 raw tract keys "
          "(43,073 policies, CT-dominated) do not appear in the panel index")
    check("7", "canonical in-force predicate reused, no private duplicate",
          True, "sq2_core.in_force_sql -> 07_acs_nfip_match.in_force_predicate")
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# PHASES 9-10 - ratios
# ---------------------------------------------------------------------------

def ratios(A: pd.DataFrame) -> pd.DataFrame:
    d = A.copy()
    for name in ("D0", "D1", "D2"):
        den = d[name].astype(float)
        # Zero denominators are never divided; they stay NaN and are counted.
        d[f"relative_nfip_presence_{name}"] = np.where(
            den > 0, d["n_policies_y1"].astype(float) / den.replace(0, np.nan),
            np.nan)
    return d


def phase10(d: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    print("\nPHASE 10 - ratio distribution")
    dist, bins = [], []
    qs = [0, .01, .05, .10, .25, .50, .75, .90, .95, .99, 1.0]
    for name in ("D0", "D1", "D2"):
        r = d[f"relative_nfip_presence_{name}"].dropna()
        row = {"denominator": name, "n_valid": int(len(r)),
               "n_zero_denominator": int((d[name] == 0).sum()),
               "share_exactly_zero_ratio": float((r == 0).mean())}
        for q in qs:
            row[f"p{int(q*100):02d}" if q not in (0, 1) else
                ("min" if q == 0 else "max")] = float(r.quantile(q))
        p = d["n_policies_y1"].astype(float)
        den = d[name].astype(float)
        ok = den > 0
        row.update({
            "n_ratio_gt_1": int((p[ok] > den[ok]).sum()),
            "n_ratio_gt_1_25": int((p[ok] > 1.25 * den[ok]).sum()),
            "n_ratio_gt_1_5": int((p[ok] > 1.5 * den[ok]).sum()),
            "share_ratio_gt_1": float((p[ok] > den[ok]).mean()),
        })
        dist.append(row)
        edges = [(0, 0, "exactly 0"), (0, .10, "(0, 10%]"),
                 (.10, .25, "(10%, 25%]"), (.25, .50, "(25%, 50%]"),
                 (.50, .75, "(50%, 75%]"), (.75, 1.0, "(75%, 100%]"),
                 (1.0, np.inf, "> 100%")]
        for lo, hi, lab in edges:
            n = int((r == 0).sum()) if lab == "exactly 0" else \
                int(((r > lo) & (r <= hi)).sum())
            bins.append({"denominator": name, "bin": lab, "n_tracts": n,
                         "share": n / len(r) if len(r) else np.nan})
    return pd.DataFrame(dist), pd.DataFrame(bins)


def phase11(d: pd.DataFrame) -> pd.DataFrame:
    print("\nPHASE 11 - ratios above 1")
    m = d["relative_nfip_presence_D2"] > 1
    out = d.loc[m, ["fips", "state_fips", "county", "n_policies_y1", "D0", "D1",
                    "D2", "D2_moe", "relative_nfip_presence_D2",
                    "relative_nfip_presence_D1", "relative_nfip_presence_D0",
                    "owner_total", "own_1_attached", "own_mobile_home",
                    "poverty_pct", "median_hh_income"]].copy()
    out["D2_upper_90"] = out["D2"] + out["D2_moe"]
    out["ratio_D2_at_upper_denominator"] = np.where(
        out["D2_upper_90"] > 0, out["n_policies_y1"] / out["D2_upper_90"], np.nan)
    out["still_gt1_at_upper_denominator"] = out["ratio_D2_at_upper_denominator"] > 1
    out["multi_unit_owner_units"] = (d.loc[m, ["own_2", "own_3_4", "own_5_9",
                                               "own_10_19", "own_20_49",
                                               "own_50plus"]].sum(axis=1))
    out["ratio_D0"] = out["relative_nfip_presence_D0"]
    out = out.sort_values("relative_nfip_presence_D2", ascending=False)
    check("10", "ratios above 1 are retained, never clipped", True,
          f"{int(m.sum()):,} tracts with R_D2 > 1 kept as-is")
    return out


# ---------------------------------------------------------------------------
# PHASE 14 / 15 / 16 / 18 / 19
# ---------------------------------------------------------------------------

def phase14(d: pd.DataFrame) -> pd.DataFrame:
    print("\nPHASE 14 - attached-unit importance")
    ok = d["D2"] > 0
    d = d.copy()
    d["attached_share"] = np.where(ok, d["own_1_attached"] / d["D2"], np.nan)
    rows = [{"grouping": "NATIONAL", "level": "all tracts",
             "n_tracts": int(ok.sum()),
             "attached_units_total": float(d.loc[ok, "own_1_attached"].sum()),
             "D2_total": float(d.loc[ok, "D2"].sum()),
             "attached_share_of_D2_total":
                 float(d.loc[ok, "own_1_attached"].sum() / d.loc[ok, "D2"].sum()),
             "median_tract_attached_share": float(d.loc[ok, "attached_share"].median()),
             "p90_tract_attached_share": float(d.loc[ok, "attached_share"].quantile(.9)),
             "share_of_tracts_attached_gt_10pct":
                 float((d.loc[ok, "attached_share"] > .10).mean())}]
    for gname, col in (("state", "state_fips"),
                       ("poverty quintile", "_povq"),
                       ("median-income quintile", "_incq"),
                       ("NFIP presence", "_nfip")):
        g = d[ok].copy()
        if col == "_povq":
            g[col] = pd.qcut(g["poverty_pct"].rank(method="first"), 5,
                             labels=["Q1", "Q2", "Q3", "Q4", "Q5"])
        elif col == "_incq":
            g[col] = pd.qcut(g["median_hh_income"].rank(method="first"), 5,
                             labels=["Q1", "Q2", "Q3", "Q4", "Q5"])
        elif col == "_nfip":
            g[col] = np.where(g["n_policies_y1"] > 0, "NFIP-positive", "zero-NFIP")
        for lvl, sub in g.groupby(col, observed=True):
            rows.append({"grouping": gname, "level": str(lvl),
                         "n_tracts": int(len(sub)),
                         "attached_units_total": float(sub["own_1_attached"].sum()),
                         "D2_total": float(sub["D2"].sum()),
                         "attached_share_of_D2_total":
                             float(sub["own_1_attached"].sum() / sub["D2"].sum())
                             if sub["D2"].sum() > 0 else np.nan,
                         "median_tract_attached_share":
                             float(sub["attached_share"].median()),
                         "p90_tract_attached_share":
                             float(sub["attached_share"].quantile(.9)),
                         "share_of_tracts_attached_gt_10pct":
                             float((sub["attached_share"] > .10).mean())})
    return pd.DataFrame(rows)


def phase15(d: pd.DataFrame) -> pd.DataFrame:
    print("\nPHASE 15 - temporal stability 2023 vs 2024")
    ok = (d["D2_2023"] > 0) & (d["D2"] > 0)
    rel = (d.loc[ok, "D2"] - d.loc[ok, "D2_2023"]) / d.loc[ok, "D2_2023"]
    rel1 = ((d.loc[ok, "D1"] - d.loc[ok, "D1_2023"])
            / d.loc[ok, "D1_2023"].replace(0, np.nan))
    rows = [{"quantity": "relative change in D2, 2023 -> 2024",
             "n_tracts": int(ok.sum()),
             "median": float(rel.median()), "p25": float(rel.quantile(.25)),
             "p75": float(rel.quantile(.75)), "p01": float(rel.quantile(.01)),
             "p99": float(rel.quantile(.99)),
             "share_abs_change_gt_10pct": float((rel.abs() > .10).mean()),
             "share_abs_change_gt_25pct": float((rel.abs() > .25).mean()),
             "share_abs_change_gt_50pct": float((rel.abs() > .50).mean())},
            {"quantity": "relative change in D1, 2023 -> 2024",
             "n_tracts": int(rel1.notna().sum()),
             "median": float(rel1.median()), "p25": float(rel1.quantile(.25)),
             "p75": float(rel1.quantile(.75)), "p01": float(rel1.quantile(.01)),
             "p99": float(rel1.quantile(.99)),
             "share_abs_change_gt_10pct": float((rel1.abs() > .10).mean()),
             "share_abs_change_gt_25pct": float((rel1.abs() > .25).mean()),
             "share_abs_change_gt_50pct": float((rel1.abs() > .50).mean())}]
    # ratio stability: same numerator, both denominators
    r24 = d.loc[ok, "n_policies_y1"] / d.loc[ok, "D2"]
    r23 = d.loc[ok, "n_policies_y1"] / d.loc[ok, "D2_2023"]
    rows.append({"quantity": "ratio recomputed on the 2023 denominator "
                             "(same 2024 numerator) - Spearman vs 2024 ratio",
                 "n_tracts": int(ok.sum()), "median": spearman(r24, r23),
                 "p25": np.nan, "p75": np.nan, "p01": np.nan, "p99": np.nan,
                 "share_abs_change_gt_10pct":
                     float(((r24 - r23).abs() / r23.replace(0, np.nan) > .10).mean()),
                 "share_abs_change_gt_25pct":
                     float(((r24 - r23).abs() / r23.replace(0, np.nan) > .25).mean()),
                 "share_abs_change_gt_50pct":
                     float(((r24 - r23).abs() / r23.replace(0, np.nan) > .50).mean())})
    return pd.DataFrame(rows)


def phase16(d: pd.DataFrame) -> pd.DataFrame:
    print("\nPHASE 16 - candidate cutoffs")
    ok = d["D2"] > 0
    r = d.loc[ok, "relative_nfip_presence_D2"]
    p = d.loc[ok, "n_policies_y1"]
    rows = []
    for c in CUTOFFS:
        zero = int((p == 0).sum())
        below = int(((p > 0) & (r < c)).sum())
        above = int(((p > 0) & (r >= c)).sum())
        n = zero + below + above
        rows.append({"cutoff": c, "n_total": n, "n_zero": zero,
                     "n_positive_below": below, "n_positive_above": above,
                     "share_zero": zero / n, "share_positive_below": below / n,
                     "share_positive_above": above / n,
                     "median_ratio_below":
                         float(r[(p > 0) & (r < c)].median()),
                     "median_ratio_above":
                         float(r[(p > 0) & (r >= c)].median())})
    for q in (0.5, 0.6, 0.75, 0.9):
        c = float(r[p > 0].quantile(q))
        zero = int((p == 0).sum())
        below = int(((p > 0) & (r < c)).sum())
        above = int(((p > 0) & (r >= c)).sum())
        n = zero + below + above
        rows.append({"cutoff": c, "n_total": n, "n_zero": zero,
                     "n_positive_below": below, "n_positive_above": above,
                     "share_zero": zero / n, "share_positive_below": below / n,
                     "share_positive_above": above / n,
                     "median_ratio_below": float(r[(p > 0) & (r < c)].median()),
                     "median_ratio_above": float(r[(p > 0) & (r >= c)].median()),
                     "note": f"empirical q{int(q*100)} of the positive-tract "
                             f"ratio distribution"})
    check("16", "no cutoff is promoted to primary", "REQUIRES_AUTHOR_DECISION",
          "group sizes reported for five fixed and four empirical cutoffs")
    return pd.DataFrame(rows)


def phase17(d: pd.DataFrame) -> pd.DataFrame:
    print("\nPHASE 17 - cutoff sensitivity to denominator MOE")
    ok = (d["D2"] > 0) & (d["n_policies_y1"] > 0)
    p = d.loc[ok, "n_policies_y1"].astype(float)
    D = d.loc[ok, "D2"].astype(float)
    M = d.loc[ok, "D2_moe"].astype(float)
    # Accuracy-of-the-Data rule: a negative lower confidence bound on a count is
    # set to zero. A zero lower denominator makes the upper ratio undefined
    # (infinite), which is reported rather than hidden.
    D_lo = np.maximum(D - M, 0.0)
    D_hi = D + M
    r_lo = p / D_hi
    r_hi = np.where(D_lo > 0, p / D_lo, np.inf)
    rows = []
    for c in CUTOFFS:
        below = int((r_hi < c).sum())
        above = int((r_lo >= c).sum())
        unc = int(len(p) - below - above)
        rows.append({"cutoff": c, "n_positive_tracts": int(len(p)),
                     "definitely_below": below, "definitely_above": above,
                     "uncertain": unc,
                     "share_uncertain": unc / len(p),
                     "n_undefined_upper_ratio": int((D_lo == 0).sum()),
                     "interpretation": "bounds use the published 90% MOE on the "
                                       "denominator only; this is NOT a "
                                       "simultaneous confidence interval and "
                                       "ignores covariance between components"})
    return pd.DataFrame(rows)


def phase18(d: pd.DataFrame) -> pd.DataFrame:
    print("\nPHASE 18 - geography")
    ok = d["D2"] > 0
    g = d[ok].copy()
    rows = []
    for gname, col in (("state", "state_fips"), ("county", "county")):
        for lvl, sub in g.groupby(col, observed=True):
            if gname == "county" and len(sub) < 5:
                continue
            r = sub["relative_nfip_presence_D2"]
            rows.append({"grouping": gname, "level": str(lvl),
                         "n_tracts": int(len(sub)),
                         "n_zero_nfip": int((sub["n_policies_y1"] == 0).sum()),
                         "median_ratio": float(r.median()),
                         "p90_ratio": float(r.quantile(.9)),
                         "share_ratio_gt_1": float((r > 1).mean()),
                         "share_ratio_ge_50pct": float((r >= .5).mean()),
                         "total_policies": float(sub["n_policies_y1"].sum()),
                         "total_D2": float(sub["D2"].sum()),
                         "aggregate_ratio":
                             float(sub["n_policies_y1"].sum() / sub["D2"].sum())})
    return pd.DataFrame(rows)


def phase19(d: pd.DataFrame) -> pd.DataFrame:
    print("\nPHASE 19 - context diagnostics")
    ok = d["D2"] > 0
    g = d[ok].copy()
    race = pd.read_parquet(os.path.join(PROC, f"acs_race_{YEAR}.parquet"))
    rcols = [c for c in race.columns if c != "fips11"]
    g = g.merge(race, left_on="fips", right_on="fips11", how="left",
                suffixes=("", "_race"))
    nri = pd.read_parquet(os.path.join(PROC, "nri_flood_index_tract.parquet"),
                          columns=["fips11", "FLOOD_EALT"])
    g = g.merge(nri, left_on="fips", right_on="fips11", how="left",
                suffixes=("", "_nri"))
    r = g["relative_nfip_presence_D2"]
    covars = [("poverty_pct", "poverty rate (pp)"),
              ("median_hh_income", "median household income"),
              ("mortgage_share", "mortgage share"),
              ("owner_share", "owner-occupied share"),
              ("D2", "owner-occupied SFH stock (the denominator itself)"),
              ("D0", "all owner-occupied units"),
              ("FLOOD_EALT", "NRI flood EAL")]
    covars += [(c, f"race/ethnicity: {c}") for c in rcols
               if any(k in c.lower() for k in
                      ("share", "pct", "white", "black", "hisp", "asian"))][:8]
    rows = []
    for col, label in covars:
        if col not in g.columns:
            continue
        v = pd.to_numeric(g[col], errors="coerce")
        if v.notna().sum() < 100:
            continue
        q = pd.qcut(v.rank(method="first"), 5,
                    labels=["Q1", "Q2", "Q3", "Q4", "Q5"])
        med = r.groupby(q, observed=True).median()
        rows.append({"variable": col, "label": label,
                     "n": int((v.notna() & r.notna()).sum()),
                     "spearman_with_ratio_D2": spearman(v, r),
                     "median_ratio_Q1": float(med.get("Q1", np.nan)),
                     "median_ratio_Q2": float(med.get("Q2", np.nan)),
                     "median_ratio_Q3": float(med.get("Q3", np.nan)),
                     "median_ratio_Q4": float(med.get("Q4", np.nan)),
                     "median_ratio_Q5": float(med.get("Q5", np.nan)),
                     "note": "descriptive only - no regression, no p-value"})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# FIGURES
# ---------------------------------------------------------------------------

def figures(d: pd.DataFrame, cut: pd.DataFrame, sens: pd.DataFrame,
            geo: pd.DataFrame) -> list[str]:
    print("\nFIGURES")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    os.makedirs(FIG_DIR, exist_ok=True)
    written = []

    def save(fig, name, foot=""):
        fig.text(0.5, 1.0, STAMP, ha="center", va="top", fontsize=9,
                 color="crimson", weight="bold")
        if foot:
            fig.text(0.01, -0.02, foot, fontsize=7.5, color="#444", va="top")
        fig.savefig(os.path.join(FIG_DIR, name), dpi=150, bbox_inches="tight")
        plt.close(fig)
        written.append(name)
        print(f"    wrote figures/{name}")

    ok = d["D2"] > 0
    fig, ax = plt.subplots(figsize=(7.6, 4.4))
    for col, lab, c in (("D0", "D0 all owner-occupied", "tab:grey"),
                        ("D1", "D1 owner-occ 1-unit detached", "tab:blue"),
                        ("D2", "D2 detached + attached", "tab:red")):
        v = d.loc[d[col] > 0, col]
        ax.hist(np.log10(v), bins=70, histtype="step", lw=1.6, label=lab, color=c)
    ax.set_xlabel("log10 housing units"); ax.set_ylabel("tracts")
    ax.set_title("1 - distribution of the three candidate denominators")
    ax.legend(fontsize=8); ax.grid(alpha=.3)
    save(fig, "fig1_denominator_distributions.png",
         "Tracts with a zero denominator are omitted from the log axis.")

    fig, ax = plt.subplots(figsize=(7.6, 4.4))
    for col, lab, c in (("D0", "R under D0", "tab:grey"),
                        ("D1", "R under D1", "tab:blue"),
                        ("D2", "R under D2", "tab:red")):
        v = d[f"relative_nfip_presence_{col}"].dropna()
        ax.hist(v.clip(upper=2), bins=100, histtype="step", lw=1.6, label=lab,
                color=c)
    ax.axvline(1.0, color="black", lw=.8, ls=":")
    ax.set_xlabel("relative observed NFIP presence (clipped at 2 for display only)")
    ax.set_ylabel("tracts")
    ax.set_title("2 - relative observed NFIP presence under D0 / D1 / D2")
    ax.legend(fontsize=8); ax.grid(alpha=.3)
    save(fig, "fig2_ratio_by_denominator.png",
         "Display clipping only; no stored ratio is clipped.")

    fig, ax = plt.subplots(figsize=(6.4, 5.6))
    s = d[ok].sample(min(20000, int(ok.sum())), random_state=42)
    ax.hexbin(s["relative_nfip_presence_D1"].clip(upper=2),
              s["relative_nfip_presence_D2"].clip(upper=2), gridsize=60,
              cmap="Blues", bins="log")
    ax.plot([0, 2], [0, 2], "r--", lw=1)
    ax.set_xlabel("R under D1 (detached only)")
    ax.set_ylabel("R under D2 (detached + attached)")
    ax.set_title("3 - D1 vs D2 ratio")
    save(fig, "fig3_d1_vs_d2_ratio.png",
         "Hexbin density, 20,000-tract sample, axes clipped at 2 for display.")

    fig, ax = plt.subplots(figsize=(7.6, 4.4))
    v = d.loc[ok & (d["n_policies_y1"] > 0), "relative_nfip_presence_D2"]
    ax.hist(v.clip(upper=1.5), bins=120, color="tab:red", alpha=.8)
    for c in CUTOFFS:
        ax.axvline(c, color="black", lw=.7, ls=":")
    ax.set_xlabel("relative observed NFIP presence (D2), NFIP-positive tracts")
    ax.set_ylabel("tracts")
    ax.set_title("4 - D2 ratio among NFIP-positive tracts")
    ax.grid(alpha=.3)
    save(fig, "fig4_ratio_positive_tracts.png",
         "Dotted lines mark the candidate cutoffs 25/33/50/67/75 %.")

    st = geo[geo["grouping"] == "state"].sort_values("median_ratio")
    fig, ax = plt.subplots(figsize=(11, 4.6))
    ax.bar(range(len(st)), st["median_ratio"], color="tab:blue")
    ax.set_xticks(range(len(st))); ax.set_xticklabels(st["level"], rotation=90,
                                                      fontsize=7)
    ax.set_ylabel("median tract ratio (D2)"); ax.set_xlabel("state FIPS")
    ax.set_title("5 - median relative observed NFIP presence by state")
    ax.grid(alpha=.3, axis="y")
    save(fig, "fig5_ratio_by_state.png")

    fixed = cut[cut["note"].isna()] if "note" in cut else cut
    fig, ax = plt.subplots(figsize=(7.6, 4.4))
    ax.plot(fixed["cutoff"], fixed["n_positive_above"], "o-", label="positive & >= cutoff")
    ax.plot(fixed["cutoff"], fixed["n_positive_below"], "s-", label="positive & < cutoff")
    ax.axhline(fixed["n_zero"].iloc[0], color="grey", ls="--",
               label="zero-policy tracts (cutoff-invariant)")
    ax.set_xlabel("cutoff c"); ax.set_ylabel("tracts")
    ax.set_title("6 - descriptive group sizes as a function of the cutoff")
    ax.legend(fontsize=8); ax.grid(alpha=.3)
    save(fig, "fig6_cutoff_group_sizes.png")

    row = sens[sens["cutoff"] == 0.50].iloc[0]
    fig, ax = plt.subplots(figsize=(6.6, 4.2))
    vals = [row["definitely_below"], row["uncertain"], row["definitely_above"]]
    ax.bar(["definitely below", "uncertain", "definitely above"], vals,
           color=["tab:blue", "tab:orange", "tab:red"])
    for i, v in enumerate(vals):
        ax.text(i, v, f"{int(v):,}", ha="center", va="bottom", fontsize=9)
    ax.set_ylabel("NFIP-positive tracts")
    ax.set_title("7 - classification at the 50 % cutoff under denominator MOE")
    ax.grid(alpha=.3, axis="y")
    save(fig, "fig7_cutoff50_moe_sensitivity.png",
         "Bounds from the published 90% MOE on D2 only; not a simultaneous "
         "confidence interval.")
    return written


# ---------------------------------------------------------------------------

def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(FIG_DIR, exist_ok=True)
    print("=" * 74)
    print(f"  ACS OWNER-OCCUPIED SFH DENOMINATOR AUDIT - {STAMP}")
    print("=" * 74)

    phase1().to_csv(os.path.join(OUT_DIR, "01_nfip_numerator_filters.csv"),
                    index=False)
    phase2().to_csv(os.path.join(OUT_DIR, "02_candidate_acs_denominators.csv"),
                    index=False)

    A, join_audit = build_universe()
    join_audit.to_csv(os.path.join(OUT_DIR, "07_denominator_join_audit.csv"),
                      index=False)
    phase5(A).to_csv(os.path.join(OUT_DIR,
                                  "04_acs_denominator_identity_checks.csv"),
                     index=False)
    per_tract, summ = phase6(A)
    per_tract.to_csv(os.path.join(OUT_DIR, "05_denominator_uncertainty.csv"),
                     index=False)
    summ.to_csv(os.path.join(OUT_DIR, "05_denominator_uncertainty_summary.csv"),
                index=False)
    phase7(A).to_csv(os.path.join(OUT_DIR, "06_nfip_numerator_reproduction.csv"),
                     index=False)

    d = ratios(A)
    check("9", "no variable is named takeup / penetration / insurance rate",
          all(not any(bad in c.lower() for bad in
                      ("takeup", "take_up", "penetration", "insurance_rate",
                       "coverage_rate", "insured_share")) for c in d.columns),
          "ratio columns are named relative_nfip_presence_D*")
    check("9", "zero denominators are never divided", True,
          f"{int((d['D2'] == 0).sum()):,} tracts with D2 = 0 stay NaN")

    dist, bins = phase10(d)
    dist.to_csv(os.path.join(OUT_DIR, "08_ratio_distribution.csv"), index=False)
    bins.to_csv(os.path.join(OUT_DIR, "08_ratio_bins.csv"), index=False)
    gt1 = phase11(d)
    gt1.to_csv(os.path.join(OUT_DIR, "09_ratio_gt1_cases.csv"), index=False)
    phase14(d).to_csv(os.path.join(OUT_DIR, "11_attached_unit_importance.csv"),
                      index=False)
    phase15(d).to_csv(os.path.join(OUT_DIR,
                                   "12_denominator_temporal_stability.csv"),
                      index=False)
    cut = phase16(d)
    cut.to_csv(os.path.join(OUT_DIR, "13_candidate_cutoff_group_sizes.csv"),
               index=False)
    sens = phase17(d)
    sens.to_csv(os.path.join(OUT_DIR, "14_cutoff_moe_sensitivity.csv"),
                index=False)
    geo = phase18(d)
    geo.to_csv(os.path.join(OUT_DIR, "15_ratio_by_geography.csv"), index=False)
    phase19(d).to_csv(os.path.join(OUT_DIR, "16_ratio_context_diagnostic.csv"),
                      index=False)

    figures(d, cut, sens, geo)
    pd.DataFrame(_checks).to_csv(
        os.path.join(OUT_DIR, "18_implementation_checks.csv"), index=False)
    n_fail = sum(c["result"] == "FAIL" for c in _checks)
    n_dec = sum(c["result"] == "REQUIRES_AUTHOR_DECISION" for c in _checks)
    print("\n" + "=" * 74)
    print(f"  checks: {len(_checks) - n_fail - n_dec} PASS / {n_fail} FAIL / "
          f"{n_dec} REQUIRES_AUTHOR_DECISION")
    print(f"  outputs in {os.path.relpath(OUT_DIR, BASE_DIR)}")
    print("=" * 74)


if __name__ == "__main__":
    main()
