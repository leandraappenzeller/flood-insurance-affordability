"""
SUMMARY: DIAGNOSTIC-ONLY audit of the FEMA NRI flood Expected Annual Loss used
         as the flood-risk context variable in the SQ3 Equity analysis.
Was: Traces the project's variable lineage, audits the raw NRI schema, verifies
     FEMA's documented EAL consequence identity (EALT = EALB + EALPE [+ EALA]),
     joins the canonical artefact to the Equity universe through the project's
     own loader, and describes what total flood EAL tracks empirically -
     nationally and within state - plus rank stability, normalisations and
     predictor overlap.
Warum: The redesigned Equity analysis keeps NRI flood EAL as the working
     flood-risk measure. Before controls are finalised the author needs to know
     what EAL contains (is poverty or population mechanically inside it?), what
     it correlates with, and whether flood_eal + log_pop + log_owner_occ are
     three constructs or one measured three times.
Ausnahme: DIAGNOSTIC ONLY. Reads production code and canonical artefacts; writes
     ONLY under output/tables/diagnostics/nri_eal_equity_audit/. No production
     file, no processed parquet and no canonical Equity output is touched. No
     H6a/H6b test is run, no control is selected, no risk measure is replaced.
Buchhaltung: Agent run; provisional. Re-run by the author before citing.

FEMA sources are cited in 02_official_nri_construct.md; every claim about what
EAL contains comes from the official Technical Documentation, never from column
names.
"""

from __future__ import annotations

import json
import os
import re
import sys

import duckdb
import numpy as np
import pandas as pd

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE_DIR, "src"))

import core_io                                              # noqa: E402

_EQ = core_io.load_sibling("11_SQ3_equity.py", "_sq3_equity_nriaudit")

OUT_DIR = os.path.join(BASE_DIR, "output", "tables", "diagnostics",
                       "nri_eal_equity_audit")
FIG_DIR = os.path.join(OUT_DIR, "figures")
RAW_NRI = os.path.join(BASE_DIR, "data", "raw", "NRI_Table_CensusTracts.csv")
NRI_ARTEFACT = os.path.join(BASE_DIR, "data", "processed",
                            "nri_flood_index_tract.parquet")
STAMP = "DIAGNOSTIC - NOT FOR THESIS REPORTING"

# FEMA-documented meaning of every raw field this audit reads. Sourced from the
# National Risk Index Technical Documentation, December 2025 - v1.20 (sections
# 4.4, 5.2-5.3, 7.6, 15.7). NOT inferred from the suffix.
FIELD_DOC: dict[str, str] = {
    "POPULATION": "Population (Hazus 6.0 / 2020 Census) recorded for the tract; "
                  "the maximum possible population exposure (Tech Doc 5.3.2)",
    "BUILDVALUE": "Building value recorded for the tract (Hazus 6.0, inflation "
                  "adjusted); the maximum possible building exposure (5.3.2)",
    "AGRIVALUE": "Agriculture value (USDA 2017 Census of Agriculture) for the "
                 "tract; maximum possible agriculture exposure (5.3.2)",
    "AREA": "Tract area in square miles",
    "EAL_VALT": "Composite Expected Annual Loss Value, all 18 hazard types, USD/yr",
    "EAL_VALB": "Composite building Expected Annual Loss Value, USD/yr",
    "EAL_VALP": "Composite population Expected Annual Loss, in PEOPLE "
                "(fatalities + injuries/10), not dollars",
    "EAL_VALPE": "Composite population EQUIVALENCE Expected Annual Loss, USD/yr "
                 "(Value of Statistical Life: 1 fatality or 10 injuries = "
                 "$13.7M, 4.4)",
    "EAL_VALA": "Composite agriculture Expected Annual Loss Value, USD/yr",
    "SOVI_SCORE": "Social Vulnerability score - a SEPARATE risk component, "
                  "multiplied into Risk via the Community Risk Factor; NOT part "
                  "of Expected Annual Loss (3.1, 4.1, 4.3)",
    "SOVI_RATNG": "Social Vulnerability rating",
    "RESL_SCORE": "Community Resilience score - the consequence-reduction "
                  "component; NOT part of Expected Annual Loss (4.2)",
    "RISK_VALUE": "Risk Index Value = Expected Annual Loss x Community Risk "
                  "Factor (Equation 2). Carries Social Vulnerability; the "
                  "project does NOT use this column",
}
for _hz, _label in (("CFLD", "Coastal Flooding"), ("IFLD", "Inland Flooding"),
                    ("TSUN", "Tsunami")):
    FIELD_DOC.update({
        f"{_hz}_EVNTS": f"{_label}: number of recorded hazard occurrences",
        f"{_hz}_AFREQ": f"{_label}: annualized frequency of occurrence",
        f"{_hz}_EXP_AREA": f"{_label}: area of the tract exposed to the hazard",
        f"{_hz}_EXPB": f"{_label}: BUILDING value exposed (USD)",
        f"{_hz}_EXPP": f"{_label}: POPULATION exposed (people)",
        f"{_hz}_EXPPE": f"{_label}: population EQUIVALENCE value exposed (USD)",
        f"{_hz}_EXPA": f"{_label}: AGRICULTURE value exposed (USD)",
        f"{_hz}_EXPT": f"{_label}: total value exposed (USD)",
        f"{_hz}_HLRB": f"{_label}: historic loss ratio, building",
        f"{_hz}_HLRP": f"{_label}: historic loss ratio, population",
        f"{_hz}_HLRA": f"{_label}: historic loss ratio, agriculture",
        f"{_hz}_HLRR": f"{_label}: historic loss ratio, total (rating basis)",
        f"{_hz}_EALB": f"{_label}: BUILDING Expected Annual Loss (USD/yr) = "
                       f"building exposure x annualized frequency x building HLR",
        f"{_hz}_EALP": f"{_label}: POPULATION Expected Annual Loss in PEOPLE "
                       f"(not dollars)",
        f"{_hz}_EALPE": f"{_label}: population EQUIVALENCE Expected Annual Loss "
                        f"(USD/yr), the monetised form that enters EALT",
        f"{_hz}_EALA": f"{_label}: AGRICULTURE Expected Annual Loss (USD/yr)",
        f"{_hz}_EALT": f"{_label}: TOTAL Expected Annual Loss (USD/yr) = sum of "
                       f"the relevant consequence-type EALs",
        f"{_hz}_EALS": f"{_label}: Expected Annual Loss score (0-100 percentile)",
        f"{_hz}_EALR": f"{_label}: Expected Annual Loss rating",
        f"{_hz}_ALRB": f"{_label}: annualized loss RATE, building",
        f"{_hz}_ALRP": f"{_label}: annualized loss RATE, population",
        f"{_hz}_ALRA": f"{_label}: annualized loss RATE, agriculture",
        f"{_hz}_RISKV": f"{_label}: Risk Index Value (EAL x Community Risk "
                        f"Factor) - carries Social Vulnerability",
        f"{_hz}_RISKS": f"{_label}: Risk Index score",
        f"{_hz}_RISKR": f"{_label}: Risk Index rating",
    })

# Consequence types FEMA documents for each flood hazard (Tech Doc Eq. 33, 95).
FLOOD_IDENTITY = {
    "CFLD": ["CFLD_EALB", "CFLD_EALPE"],                 # no agriculture
    "IFLD": ["IFLD_EALB", "IFLD_EALPE", "IFLD_EALA"],
}

_checks: list[dict] = []


def check(phase: str, name: str, passed: bool, detail: str = "") -> bool:
    _checks.append({"phase": phase, "check": name,
                    "result": "PASS" if passed else "FAIL", "detail": detail})
    print(f"    [{'PASS' if passed else 'FAIL'}] {name}" + (f" - {detail}" if detail else ""))
    return passed


def spearman(a: pd.Series, b: pd.Series) -> float:
    m = a.notna() & b.notna()
    return float(a[m].corr(b[m], method="spearman")) if m.sum() > 2 else np.nan


def pearson(a: pd.Series, b: pd.Series) -> float:
    m = a.notna() & b.notna()
    return float(a[m].corr(b[m])) if m.sum() > 2 else np.nan


# ---------------------------------------------------------------------------
# PHASE 1 - project variable lineage
# ---------------------------------------------------------------------------

def phase1_lineage() -> pd.DataFrame:
    print("\nPHASE 1 - project variable lineage")
    src = open(os.path.join(BASE_DIR, "src", "11_SQ3_equity.py"),
               encoding="utf-8").read()
    nri = open(os.path.join(BASE_DIR, "src", "08_NRI.py"), encoding="utf-8").read()

    check("1", "08_NRI defines FLOOD_EALT as CFLD + IFLD only",
          'FLOOD_INDICATOR_PREFIXES: list[str] = ["CFLD", "IFLD"]' in nri)
    check("1", "tsunami enters only the robustness variant",
          'FLOOD_ROBUST_PREFIXES: list[str] = ["CFLD", "IFLD", "TSUN"]' in nri)
    check("1", "NULL hazard EAL is COALESCEd to 0 before summing",
          "COALESCE({p}_EALT, 0)" in nri)
    check("1", "POPULATION is passed through 08's artefact unchanged (no COALESCE)",
          "POPULATION\n        FROM read_csv" in nri.replace("\r\n", "\n"))
    # The analysis loader must read 08's artefact. The raw CSV still appears in
    # this file, but only inside nri_equivalence_max_diff /
    # nri_population_equivalence_max_diff, which exist to ASSERT that the
    # artefact reproduces the old raw derivation - not to feed any model.
    loader = src[src.index("def load_sample"):src.index("def load_sample") + 4000]
    raw_uses = [ln.strip() for ln in src.splitlines()
                if "NRI_Table_CensusTracts" in ln and not ln.strip().startswith("#")
                and "data/raw/NRI_Table" not in ln]
    check("1", "the equity loader reads 08's artefact, not the raw NRI CSV",
          "read_parquet('{NRI_ARTEFACT}')" in loader
          and "NRI_Table_CensusTracts" not in loader,
          f"raw CSV still referenced in {len(raw_uses)} non-comment lines, all in "
          f"equivalence-check helpers and the stage-input declaration")
    check("1", "flood_eal = log1p(FLOOD_EALT)",
          'df["flood_eal"]      = np.log1p(df["flood_eal_raw"].fillna(0.0).clip(lower=0))'
          in src)
    check("1", "log_pop = log1p(NRI POPULATION)",
          'df["log_pop"]        = np.log1p(df["population"].fillna(0.0).clip(lower=0))'
          in src)
    check("1", "log_pop is EXCLUDED from the D1 primary specification",
          '"log_pop"' in src[src.index("D1_EXCLUDED_FROM_PRIMARY"):
                             src.index("D1_EXCLUDED_FROM_PRIMARY") + 400])

    rows = [
        dict(variable="FLOOD_EALT", source_file="src/08_NRI.py",
             source_table_or_field="NRI_Table_CensusTracts.csv: CFLD_EALT + IFLD_EALT "
                                   "(NULL -> 0)",
             universe="census tract, 50 states + DC (STATEFIPS <= 56)",
             transformation="sum of two hazard totals; tsunami excluded",
             current_use="canonical flood-risk artefact "
                         "(data/processed/nri_flood_index_tract.parquet)",
             construct_role="modelled expected annual flood loss (USD/yr)"),
        dict(variable="FLOOD_EALT_tsun_robust", source_file="src/08_NRI.py",
             source_table_or_field="CFLD_EALT + IFLD_EALT + TSUN_EALT",
             universe="same", transformation="sum of three hazard totals",
             current_use="11b robustness only, never primary",
             construct_role="tsunami-sensitivity variant"),
        dict(variable="flood_pctl_national", source_file="src/08_NRI.py",
             source_table_or_field="rank(pct) of FLOOD_EALT",
             universe="same", transformation="national percentile 0-100 "
                                             "(ties averaged; zero point mass)",
             current_use="artefact column",
             construct_role="relative national position of expected flood loss"),
        dict(variable="flood_eal_raw", source_file="src/11_SQ3_equity.py",
             source_table_or_field="artefact FLOOD_EALT",
             universe="ACS-valid equity tracts",
             transformation="read unchanged",
             current_use="descriptives, terciles, quartile cuts",
             construct_role="modelled expected annual flood loss (USD/yr)"),
        dict(variable="flood_eal", source_file="src/11_SQ3_equity.py",
             source_table_or_field="log1p(flood_eal_raw), NaN -> 0, clipped >= 0",
             universe="ACS-valid equity tracts",
             transformation="log1p",
             current_use="control in Section 1.3, D1 B1, coverage-per-policy, "
                         "legacy _CONTROL_COLS",
             construct_role="flood-loss context control"),
        dict(variable="population", source_file="src/11_SQ3_equity.py",
             source_table_or_field="artefact POPULATION (= NRI POPULATION column, "
                                   "Hazus 6.0 / 2020 Census)",
             universe="same 51-state NRI universe as the flood columns",
             transformation="passed through unchanged; NULL stays NULL",
             current_use="input to log_pop",
             construct_role="tract population count"),
        dict(variable="log_pop", source_file="src/11_SQ3_equity.py",
             source_table_or_field="log1p(population)",
             universe="ACS-valid equity tracts", transformation="log1p",
             current_use="specs B_housing_pop and C_legacy_pop; legacy "
                         "_CONTROL_COLS; EXCLUDED from D1 primary",
             construct_role="general tract size / population scale"),
        dict(variable="owner_occupied", source_file="src/11_SQ3_equity.py",
             source_table_or_field="ACS B25003_002E (owner-occupied housing units)",
             universe="occupied housing units",
             transformation="none",
             current_use="input to log_owner_occ and owner_share",
             construct_role="approximate potential NFIP policy stock"),
        dict(variable="log_owner_occ", source_file="src/11_SQ3_equity.py",
             source_table_or_field="log1p(owner_occupied)",
             universe="same", transformation="log1p",
             current_use="Section 1.3 headline spec A; D1 B0/B1; "
                         "coverage-per-policy",
             construct_role="market-size / potential-policy-stock control"),
        dict(variable="owner_share", source_file="src/11_SQ3_equity.py",
             source_table_or_field="B25003_002E / B25003_001E",
             universe="occupied housing units", transformation="ratio",
             current_use="Section 1.3 all specs; legacy _CONTROL_COLS; "
                         "excluded from D1 primary",
             construct_role="tenure composition"),
        dict(variable="mortgage_share", source_file="src/11_SQ3_equity.py",
             source_table_or_field="B25091_002E / B25091_001E",
             universe="owner-occupied housing units", transformation="ratio",
             current_use="Section 1.3 all specs; legacy _CONTROL_COLS; "
                         "excluded from D1 primary",
             construct_role="financing context (mandatory-purchase channel)"),
        dict(variable="free_clear_share", source_file="src/11_SQ3_equity.py",
             source_table_or_field="B25091_013E / B25091_001E",
             universe="owner-occupied housing units", transformation="ratio",
             current_use="H8b", construct_role="financing context"),
        dict(variable="poverty_pct", source_file="src/11_SQ3_equity.py",
             source_table_or_field="100 * B17001_002E / B17001_001E",
             universe="population for whom poverty status is determined",
             transformation="percentage points",
             current_use="focal variable in D1 B0/B1 and every equity outcome",
             construct_role="socioeconomic disadvantage (focal)"),
    ]
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# PHASE 3 - raw NRI schema
# ---------------------------------------------------------------------------

def phase3_schema(con: duckdb.DuckDBPyConnection) -> tuple[pd.DataFrame, list[str]]:
    print("\nPHASE 3 - raw NRI schema")
    cols = con.execute(
        f"SELECT * FROM read_csv('{RAW_NRI.replace(os.sep, '/')}') LIMIT 0").df().columns
    cols = [c.strip("﻿") for c in cols]
    pat = re.compile(r"^(CFLD|IFLD|TSUN)|EAL|^POP|^BUILD|^AGRI|VALUE|EXP", re.I)
    rel = [c for c in cols if pat.search(c)]
    check("3", "raw file uses IFLD (v1.20) naming, not RFLD (<= v1.19)",
          any(c.startswith("IFLD") for c in rel)
          and not any(c.startswith("RFLD") for c in cols),
          "the v1.20.0 release renamed Riverine Flooding to Inland Flooding")

    # ONE scan of the 634 MB file for all relevant columns; per-column statistics
    # are then computed in memory (84k rows). A query per column would re-read
    # the whole CSV ~110 times.
    sel = ", ".join(f'"{c}"' for c in rel)
    dat = con.execute(f"""
        SELECT {sel} FROM read_csv('{RAW_NRI.replace(os.sep, '/')}')
        WHERE CAST(STATEFIPS AS INTEGER) <= 56""").df()
    stats = []
    for c in rel:
        s = dat[c]
        num = pd.to_numeric(s, errors="coerce") if s.dtype == object else s
        is_num = pd.api.types.is_numeric_dtype(num) and num.notna().any()
        stats.append({
            "column": c, "non_null_n": int(s.notna().sum()),
            "zero_n": int((num == 0).sum()) if is_num else np.nan,
            "min": float(num.min()) if is_num else np.nan,
            "median": float(num.median()) if is_num else np.nan,
            "p95": float(num.quantile(.95)) if is_num else np.nan,
            "max": float(num.max()) if is_num else np.nan,
        })
    df = pd.DataFrame(stats)
    dtypes = con.execute(
        f"DESCRIBE SELECT * FROM read_csv('{RAW_NRI.replace(os.sep, '/')}') LIMIT 0").df()
    dmap = dict(zip([c.strip("﻿") for c in dtypes["column_name"]],
                    dtypes["column_type"]))
    df["dtype"] = df["column"].map(dmap)
    df["official_definition"] = df["column"].map(
        lambda c: FIELD_DOC.get(c, "NOT ESTABLISHED FROM OFFICIAL DOCUMENTATION"))
    df["documented"] = df["official_definition"].ne(
        "NOT ESTABLISHED FROM OFFICIAL DOCUMENTATION")
    df = df[["column", "dtype", "non_null_n", "zero_n", "min", "median", "p95",
             "max", "official_definition", "documented"]]
    print(f"    {len(df)} relevant fields; "
          f"{int(df['documented'].sum())} carry an official definition")
    return df, rel


# ---------------------------------------------------------------------------
# PHASE 4 - consequence-component identity
# ---------------------------------------------------------------------------

def phase4_identity(con: duckdb.DuckDBPyConnection) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    print("\nPHASE 4 - EAL consequence identity")
    need = ["TRACTFIPS", "STATEFIPS", "POPULATION", "BUILDVALUE", "AGRIVALUE",
            "CFLD_EALT", "CFLD_EALB", "CFLD_EALPE", "CFLD_EALP",
            "IFLD_EALT", "IFLD_EALB", "IFLD_EALPE", "IFLD_EALP", "IFLD_EALA"]
    raw = con.execute(f"""
        SELECT lpad(CAST(TRACTFIPS AS VARCHAR), 11, '0') AS fips,
               {', '.join(c for c in need if c not in ('TRACTFIPS',))}
        FROM read_csv('{RAW_NRI.replace(os.sep, '/')}')
        WHERE CAST(STATEFIPS AS INTEGER) <= 56
    """).df()

    rows = []
    for hz, parts in FLOOD_IDENTITY.items():
        tot = raw[f"{hz}_EALT"].fillna(0.0)
        rebuilt = raw[parts].fillna(0.0).sum(axis=1)
        # FEMA marks a hazard that does not apply as NULL, not 0; residuals are
        # therefore computed on the COALESCEd form the project already uses.
        resid = tot - rebuilt
        rel = np.where(tot > 0, np.abs(resid) / tot.replace(0, np.nan), np.nan)
        rows.append({
            "hazard": hz, "identity": f"{hz}_EALT = " + " + ".join(parts),
            "documented_in": ("Tech Doc v1.20 Eq. 33 (7.6)" if hz == "CFLD"
                              else "Tech Doc v1.20 Eq. 95 (15.7)"),
            "n_tracts": int(len(raw)),
            "n_total_null": int(raw[f"{hz}_EALT"].isna().sum()),
            "n_any_component_null": int(raw[parts].isna().any(axis=1).sum()),
            "max_abs_residual": float(np.abs(resid).max()),
            "max_rel_residual": float(np.nanmax(rel)) if np.isfinite(rel).any() else np.nan,
            "n_fail_abs_gt_1usd": int((np.abs(resid) > 1.0).sum()),
            "n_fail_rel_gt_1e_6": int(np.nansum(rel > 1e-6)),
            "na_treatment": "NULL treated as $0, matching 08_NRI.py's COALESCE",
        })
        # Judged on the RELATIVE residual: FEMA publishes rounded dollar values,
        # so a sum of rounded parts cannot match a rounded total to the cent.
        # 1e-4 relative is far below any analytic relevance and far above
        # published precision.
        rel_max = float(np.nanmax(rel)) if np.isfinite(rel).any() else 0.0
        check("4", f"{hz}_EALT reproduces from its documented components",
              rel_max < 1e-4,
              f"max relative residual = {rel_max:.2e} "
              f"(max absolute ${float(np.abs(resid).max()):.2f}; "
              f"published-rounding scale)")

    # flood-level components
    comp = pd.DataFrame({
        "fips": raw["fips"],
        "eal_building": raw["CFLD_EALB"].fillna(0) + raw["IFLD_EALB"].fillna(0),
        "eal_population_equiv": raw["CFLD_EALPE"].fillna(0) + raw["IFLD_EALPE"].fillna(0),
        "eal_agriculture": raw["IFLD_EALA"].fillna(0),     # CFLD has no agriculture
        "eal_population_people": raw["CFLD_EALP"].fillna(0) + raw["IFLD_EALP"].fillna(0),
        "flood_ealt_raw": raw["CFLD_EALT"].fillna(0) + raw["IFLD_EALT"].fillna(0),
        "buildvalue": raw["BUILDVALUE"], "agrivalue": raw["AGRIVALUE"],
        "nri_population": raw["POPULATION"],
    })
    comp["eal_components_sum"] = (comp["eal_building"]
                                  + comp["eal_population_equiv"]
                                  + comp["eal_agriculture"])
    res = comp["flood_ealt_raw"] - comp["eal_components_sum"]
    rows.append({
        "hazard": "FLOOD (CFLD+IFLD)",
        "identity": "FLOOD_EALT = building + population equivalence + agriculture",
        "documented_in": "Tech Doc v1.20 Eq. 33 + Eq. 95, summed",
        "n_tracts": int(len(comp)), "n_total_null": 0,
        "n_any_component_null": 0,
        "max_abs_residual": float(res.abs().max()),
        "max_rel_residual": float((res.abs() / comp["flood_ealt_raw"]
                                   .replace(0, np.nan)).max()),
        "n_fail_abs_gt_1usd": int((res.abs() > 1.0).sum()),
        "n_fail_rel_gt_1e_6": int(((res.abs() / comp["flood_ealt_raw"]
                                    .replace(0, np.nan)) > 1e-6).sum()),
        "na_treatment": "NULL treated as $0, matching 08_NRI.py's COALESCE",
    })
    rel_flood = float((res.abs() / comp["flood_ealt_raw"].replace(0, np.nan)).max())
    check("4", "canonical FLOOD_EALT = building + pop-equivalence + agriculture",
          rel_flood < 1e-4,
          f"max relative residual = {rel_flood:.2e} "
          f"(max absolute ${float(res.abs().max()):.2f})")

    # artefact agreement
    art = pd.read_parquet(NRI_ARTEFACT, columns=["fips11", "FLOOD_EALT",
                                                 "CFLD_EALT", "IFLD_EALT",
                                                 "POPULATION"])
    m = comp.merge(art, left_on="fips", right_on="fips11", how="inner")
    d = (m["flood_ealt_raw"] - m["FLOOD_EALT"]).abs().max()
    check("4", "processed artefact satisfies FLOOD_EALT = CFLD_EALT + IFLD_EALT",
          float((m["CFLD_EALT"] + m["IFLD_EALT"] - m["FLOOD_EALT"]).abs().max()) < 1e-6
          and float(d) < 1e-6,
          f"n = {len(m):,}, max |diff vs raw| = {float(d):.2e}")

    summ = pd.DataFrame([{
        "quantity": q,
        "n_tracts": int(len(comp)),
        "n_zero": int((comp[c] == 0).sum()),
        "total_usd_per_year": float(comp[c].sum()),
        "share_of_flood_eal_total": float(comp[c].sum() / comp["flood_ealt_raw"].sum()),
        "median": float(comp[c].median()), "p95": float(comp[c].quantile(.95)),
        "max": float(comp[c].max()),
    } for q, c in (("total flood EAL", "flood_ealt_raw"),
                   ("building EAL", "eal_building"),
                   ("population-equivalence EAL", "eal_population_equiv"),
                   ("agriculture EAL", "eal_agriculture"))])
    return pd.DataFrame(rows), summ, comp


# ---------------------------------------------------------------------------
# PHASE 5 - the diagnostic universe
# ---------------------------------------------------------------------------

def phase5_universe(comp: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    print("\nPHASE 5 - equity x NRI join")
    full = _EQ.load_sample(include_zeros=True)
    pos = _EQ.load_sample(include_zeros=False)
    check("5", "Sample A (full eligible universe) loaded through the project loader",
          len(full) > 0, f"{len(full):,} tracts")
    check("5", "Sample B (NFIP-positive) is a subset of Sample A",
          set(pos["fips"]).issubset(set(full["fips"])), f"{len(pos):,} tracts")

    keep = ["fips", "state_fips", "flood_eal_raw", "flood_eal", "population",
            "log_pop", "owner_occupied", "poverty_pct", "median_hh_income",
            "mortgage_share", "owner_share", "any_nfip_policy", "n_policies_y1",
            "income_group"]
    A = full[keep].copy()
    A = A.merge(comp[["fips", "eal_building", "eal_population_equiv",
                      "eal_agriculture", "eal_population_people", "buildvalue",
                      "agrivalue"]], on="fips", how="left")
    A["log_owner_occ"] = np.log1p(A["owner_occupied"].astype(float).clip(lower=0))
    A["county"] = A["fips"].str[:5]
    B = A[A["any_nfip_policy"] == 1].reset_index(drop=True)

    n_comp_missing = int(A["eal_building"].isna().sum())
    check("5", "every equity tract carries the raw consequence components",
          n_comp_missing == 0, f"{n_comp_missing} without components")

    audit = pd.DataFrame([
        {"item": "NRI artefact tracts (50 states + DC)",
         "value": int(len(pd.read_parquet(NRI_ARTEFACT, columns=["fips11"])))},
        {"item": "Sample A - full eligible equity universe", "value": int(len(A))},
        {"item": "Sample B - NFIP-positive tracts", "value": int(len(B))},
        {"item": "Sample B share of Sample A",
         "value": round(len(B) / len(A), 4)},
        {"item": "Sample A tracts missing NRI flood EAL",
         "value": int(A["flood_eal_raw"].isna().sum())},
        {"item": "Sample A tracts missing NRI population",
         "value": int(A["population"].isna().sum())},
        {"item": "Sample A tracts missing consequence components",
         "value": n_comp_missing},
        {"item": "Sample A tracts with FLOOD_EALT = 0",
         "value": int((A["flood_eal_raw"] == 0).sum())},
        {"item": "Sample A tracts with owner_occupied = 0",
         "value": int((A["owner_occupied"] == 0).sum())},
        {"item": "Sample A tracts with population = 0",
         "value": int((A["population"] == 0).sum())},
        {"item": "states represented (Sample A)",
         "value": int(A["state_fips"].nunique())},
        {"item": "geography treatment",
         "value": "unchanged - the project's own load_sample() join "
                  "(ACS 2024 x dyn_panel_tract x nri_flood_index_tract)"},
    ])
    return A, B, audit


# ---------------------------------------------------------------------------
# PHASES 6-7 - empirical association, national and within state
# ---------------------------------------------------------------------------

COVARS = [
    ("population", "log1p", "NRI population"),
    ("owner_occupied", "log1p", "ACS owner-occupied units"),
    ("poverty_pct", "raw", "poverty rate (pp)"),
    ("median_hh_income", "log1p", "ACS median household income"),
    ("mortgage_share", "raw", "share of owner units with a mortgage"),
    ("owner_share", "raw", "owner-occupied share of occupied units"),
    ("buildvalue", "log1p", "NRI building value (Hazus)"),
]


def _demean(df: pd.DataFrame, cols: list[str], by: str = "state_fips") -> pd.DataFrame:
    return df[cols].sub(df.groupby(by)[cols].transform("mean"))


def phase67(A: pd.DataFrame, B: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    print("\nPHASE 6/7 - covariate associations")
    nat_rows, ws_rows = [], []
    for name, df in (("A_full_universe", A), ("B_nfip_positive", B)):
        eal = df["flood_eal_raw"].astype(float)
        leal = np.log1p(eal.clip(lower=0))
        for col, tf, label in COVARS:
            v = df[col].astype(float)
            lv = np.log1p(v.clip(lower=0)) if tf == "log1p" else v
            nat_rows.append({
                "variable": col, "label": label, "sample": name,
                "transform_for_pearson": ("log1p(EAL) vs log1p(x)" if tf == "log1p"
                                          else "log1p(EAL) vs x"),
                "spearman_rho": spearman(eal, v),
                "pearson_log": pearson(leal, lv),
                "n": int((eal.notna() & v.notna()).sum()),
            })
            # within state: residualise both on state means, then correlate
            tmp = pd.DataFrame({"state_fips": df["state_fips"], "y": leal, "x": lv,
                                "yr": eal.rank(), "xr": v.rank()}).dropna()
            dm = _demean(tmp, ["y", "x", "yr", "xr"])
            ws_rows.append({
                "variable": col, "label": label, "sample": name,
                "spearman_rho_national": spearman(eal, v),
                "spearman_rho_within_state": pearson(dm["yr"], dm["xr"]),
                "pearson_log_national": pearson(leal, lv),
                "pearson_log_within_state": pearson(dm["y"], dm["x"]),
                "n": int(len(tmp)),
                "note": "within-state = correlation of state-demeaned values "
                        "(rank-demeaned for the Spearman analogue); descriptive "
                        "decomposition only, no causal reading",
            })
    return pd.DataFrame(nat_rows), pd.DataFrame(ws_rows)


# ---------------------------------------------------------------------------
# PHASE 8 - component shares
# ---------------------------------------------------------------------------

def phase8(A: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    print("\nPHASE 8 - consequence-component shares")
    d = A.copy()
    tot = d["flood_eal_raw"].astype(float)
    pos = tot > 0
    for c, s in (("eal_building", "s_building"),
                 ("eal_population_equiv", "s_population"),
                 ("eal_agriculture", "s_agriculture")):
        d[s] = np.where(pos, d[c] / tot.replace(0, np.nan), np.nan)

    overall = pd.DataFrame([{
        "component": lab, "n_tracts_positive_eal": int(pos.sum()),
        "n_tracts_zero_eal": int((~pos).sum()),
        "national_dollar_share": float(d.loc[pos, c].sum() / tot[pos].sum()),
        "median_tract_share": float(d.loc[pos, s].median()),
        "p25": float(d.loc[pos, s].quantile(.25)),
        "p75": float(d.loc[pos, s].quantile(.75)),
        "share_of_tracts_where_dominant":
            float((d.loc[pos, ["s_building", "s_population", "s_agriculture"]]
                   .idxmax(axis=1) == s).mean()),
    } for lab, c, s in (("building", "eal_building", "s_building"),
                        ("population equivalence", "eal_population_equiv", "s_population"),
                        ("agriculture", "eal_agriculture", "s_agriculture"))])

    ctx = []
    for qname, qcol in (("flood EAL quintile", "flood_eal_raw"),
                        ("poverty quintile", "poverty_pct"),
                        ("median-income quintile", "median_hh_income"),
                        ("owner-occupied stock quintile", "owner_occupied")):
        sub = d[pos].copy()
        try:
            sub["q"] = pd.qcut(sub[qcol].rank(method="first"), 5,
                               labels=["Q1", "Q2", "Q3", "Q4", "Q5"])
        except ValueError:
            continue
        for q, g in sub.groupby("q", observed=True):
            ctx.append({
                "context": qname, "quintile": str(q), "n_tracts": int(len(g)),
                "median_flood_eal": float(g["flood_eal_raw"].median()),
                "dollar_share_building":
                    float(g["eal_building"].sum() / g["flood_eal_raw"].sum()),
                "dollar_share_population":
                    float(g["eal_population_equiv"].sum() / g["flood_eal_raw"].sum()),
                "dollar_share_agriculture":
                    float(g["eal_agriculture"].sum() / g["flood_eal_raw"].sum()),
                "median_tract_share_building": float(g["s_building"].median()),
                "median_tract_share_population": float(g["s_population"].median()),
                "median_tract_share_agriculture": float(g["s_agriculture"].median()),
            })
    return overall, pd.DataFrame(ctx)


# ---------------------------------------------------------------------------
# PHASE 9 - rank / high-risk classification stability
# ---------------------------------------------------------------------------

def phase9(A: pd.DataFrame) -> pd.DataFrame:
    print("\nPHASE 9 - rank and high-risk overlap")
    base = A["flood_eal_raw"].astype(float)
    alts = {
        "building-only flood EAL": A["eal_building"],
        "population-equivalence-only flood EAL": A["eal_population_equiv"],
        "agriculture-only flood EAL": A["eal_agriculture"],
        "building + agriculture (property/crop only)":
            A["eal_building"] + A["eal_agriculture"],
    }
    rows = []
    for label, alt in alts.items():
        alt = alt.astype(float)
        r = {"alternative": label, "n_tracts": int(len(A)),
             "spearman_vs_canonical": spearman(base, alt),
             "n_zero_alternative": int((alt == 0).sum())}
        for tag, frac in (("top20", 0.20), ("top10", 0.10)):
            k = int(round(len(A) * frac))
            cset = set(base.nlargest(k).index)
            aset = set(alt.nlargest(k).index)
            inter = len(cset & aset)
            r[f"{tag}_k"] = k
            r[f"{tag}_overlap_n"] = inter
            r[f"{tag}_jaccard"] = inter / len(cset | aset)
            r[f"{tag}_canonical_retained"] = inter / k
        rows.append(r)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# PHASE 10 - diagnostic normalisations
# ---------------------------------------------------------------------------

def phase10(A: pd.DataFrame) -> pd.DataFrame:
    print("\nPHASE 10 - normalisation diagnostics")
    base = A["flood_eal_raw"].astype(float)
    specs = [
        ("EAL per capita", base, A["population"].astype(float)),
        ("EAL per owner-occupied unit", base, A["owner_occupied"].astype(float)),
        ("building EAL per owner-occupied unit", A["eal_building"].astype(float),
         A["owner_occupied"].astype(float)),
    ]
    rows = []
    for label, num, den in specs:
        ok = den > 0
        val = pd.Series(np.where(ok, num / den.replace(0, np.nan), np.nan),
                        index=A.index)
        k = int(round(len(A) * 0.20))
        cset = set(base.nlargest(k).index)
        aset = set(val.dropna().nlargest(k).index)
        rows.append({
            "normalisation": label,
            "n_tracts": int(len(A)),
            "n_invalid_denominator": int((~ok).sum()),
            "pct_invalid_denominator": round(100 * float((~ok).mean()), 3),
            "median": float(val.median()), "p95": float(val.quantile(.95)),
            "max": float(val.max()),
            "spearman_vs_canonical_eal": spearman(base[ok], val[ok]),
            "top20_overlap_n": len(cset & aset),
            "top20_canonical_retained": len(cset & aset) / k,
            "spearman_vs_poverty_pct": spearman(val[ok], A.loc[ok, "poverty_pct"]),
            "spearman_vs_median_income": spearman(val[ok],
                                                  A.loc[ok, "median_hh_income"]),
            "caution": "diagnostic quantity only; NOT proposed as a risk measure",
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# PHASE 11 - predictor overlap
# ---------------------------------------------------------------------------

def _vif_block(X: pd.DataFrame) -> pd.DataFrame:
    Xv = X.dropna()
    A_ = np.column_stack([np.ones(len(Xv)), Xv.to_numpy(float)])
    names = list(Xv.columns)
    out = []
    for i, nm in enumerate(names):
        y = Xv[nm].to_numpy(float)
        others = [c for c in names if c != nm]
        Z = np.column_stack([np.ones(len(Xv))] + [Xv[c].to_numpy(float) for c in others])
        beta, *_ = np.linalg.lstsq(Z, y, rcond=None)
        resid = y - Z @ beta
        ss_res = float(resid @ resid)
        ss_tot = float(((y - y.mean()) ** 2).sum())
        r2 = 1 - ss_res / ss_tot if ss_tot > 0 else np.nan
        out.append({"variable": nm, "r2_on_other_predictors": r2,
                    "vif": (1 / (1 - r2)) if r2 < 1 else np.inf})
    sd = A_[:, 1:].std(axis=0, ddof=1)
    Xs = (A_[:, 1:] - A_[:, 1:].mean(axis=0)) / np.where(sd > 0, sd, 1)
    sv = np.linalg.svd(np.column_stack([np.ones(len(Xs)), Xs]), compute_uv=False)
    cond = float(sv.max() / sv.min()) if sv.min() > 0 else np.inf
    for r in out:
        r["condition_number_of_block"] = cond
        r["n"] = int(len(Xv))
    return pd.DataFrame(out)


def phase11(A: pd.DataFrame, B: pd.DataFrame) -> pd.DataFrame:
    print("\nPHASE 11 - predictor overlap / VIF")
    block = ["poverty_pct", "flood_eal", "log_owner_occ", "log_pop",
             "mortgage_share", "owner_share"]
    rows = []
    for sname, df in (("A_full_universe", A), ("B_nfip_positive", B)):
        X = df[block].replace([np.inf, -np.inf], np.nan)
        v = _vif_block(X)
        v.insert(0, "sample", sname)
        v.insert(1, "variant", "A_raw_no_state_dummies")
        rows.append(v)
        dm = _demean(df.assign(**{c: X[c] for c in block}).dropna(subset=block),
                     block)
        v2 = _vif_block(dm)
        v2.insert(0, "sample", sname)
        v2.insert(1, "variant", "B_within_state_demeaned")
        rows.append(v2)
        # pairwise, the pair the brief singles out
        for tag, frame in (("raw", X.dropna()), ("within_state", dm)):
            rows.append(pd.DataFrame([{
                "sample": sname, "variant": f"pairwise_{tag}",
                "variable": "corr(flood_eal, log_pop)",
                "r2_on_other_predictors": np.nan,
                "vif": np.nan, "condition_number_of_block": np.nan,
                "n": int(len(frame)),
                "pearson": pearson(frame["flood_eal"], frame["log_pop"]),
            }]))
            rows.append(pd.DataFrame([{
                "sample": sname, "variant": f"pairwise_{tag}",
                "variable": "corr(flood_eal, log_owner_occ)",
                "r2_on_other_predictors": np.nan, "vif": np.nan,
                "condition_number_of_block": np.nan, "n": int(len(frame)),
                "pearson": pearson(frame["flood_eal"], frame["log_owner_occ"]),
            }]))
            rows.append(pd.DataFrame([{
                "sample": sname, "variant": f"pairwise_{tag}",
                "variable": "corr(log_pop, log_owner_occ)",
                "r2_on_other_predictors": np.nan, "vif": np.nan,
                "condition_number_of_block": np.nan, "n": int(len(frame)),
                "pearson": pearson(frame["log_pop"], frame["log_owner_occ"]),
            }]))
    out = pd.concat(rows, ignore_index=True)
    out["note"] = ("values are reported, not applied as a selection rule; no VIF "
                   "cutoff is used anywhere in this audit")
    return out


# ---------------------------------------------------------------------------
# PHASE 13 - terminology audit
# ---------------------------------------------------------------------------

TERM_PATTERNS = [
    (r"flood exposure", "flood exposure"),
    (r"physical exposure", "physical exposure"),
    (r"pure hazard", "pure hazard"),
    (r"flood risk", "flood risk"),
    (r"expected annual loss", "expected annual loss"),
    (r"expected flood-loss risk", "expected flood-loss risk"),
    (r"flood-risk", "flood-risk"),
]
TERM_FILES = ["src/08_NRI.py", "src/11_SQ3_equity.py", "src/11b_SQ3_robustness.py",
              "src/13_figures.py", "src/11c_SQ3_appendix_fiar_decomposition.py"]


def phase13() -> pd.DataFrame:
    print("\nPHASE 13 - terminology audit")
    rows = []
    for rel in TERM_FILES:
        path = os.path.join(BASE_DIR, rel)
        if not os.path.exists(path):
            continue
        for i, line in enumerate(open(path, encoding="utf-8").read().splitlines(), 1):
            low = line.lower()
            for pat, label in TERM_PATTERNS:
                if re.search(pat, low):
                    is_label = ("print(" in line or '"""' in line
                                or "label" in low or "title" in low)
                    if label == "flood exposure":
                        cls, why = ("SHOULD BE REPHRASED",
                                    "EAL is a modelled LOSS (exposure x frequency x "
                                    "historic loss ratio), not exposure itself; "
                                    "exposure is a separate NRI field (EXPB/EXPPE)")
                    elif label in ("physical exposure", "pure hazard"):
                        cls, why = ("SHOULD BE REPHRASED",
                                    "EAL embeds consequence and frequency, not "
                                    "hazard alone")
                    elif label == "expected annual loss":
                        cls, why = ("ACCURATE", "FEMA's own term")
                    elif label == "expected flood-loss risk":
                        cls, why = ("ACCURATE",
                                    "names loss and keeps the risk framing")
                    else:                       # flood risk / flood-risk
                        cls, why = ("ACCEPTABLE SHORTHAND WITH DEFINITION",
                                    "acceptable where the CFLD+IFLD EAL definition "
                                    "is stated nearby; NRI reserves 'Risk' for "
                                    "EAL x Community Risk Factor, which this "
                                    "project does not use")
                    rows.append({"file": rel, "line": i, "phrase_class": label,
                                 "classification": cls, "reason": why,
                                 "thesis_facing": bool(is_label),
                                 "text": line.strip()[:160]})
                    break
    df = pd.DataFrame(rows)
    print(f"    {len(df)} occurrences; "
          f"{int((df['classification'] == 'SHOULD BE REPHRASED').sum())} "
          f"flagged for rephrasing")
    return df


# ---------------------------------------------------------------------------
# FIGURES
# ---------------------------------------------------------------------------

def figures(A: pd.DataFrame) -> list[str]:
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

    eal = A["flood_eal_raw"].astype(float)
    pos = eal > 0

    fig, ax = plt.subplots(figsize=(7.6, 4.4))
    ax.hist(np.log10(eal[pos]), bins=80, color="tab:blue", alpha=.85)
    ax.set_xlabel("log10 flood EAL (USD/yr)"); ax.set_ylabel("tracts")
    ax.set_title("1 - distribution of canonical tract flood EAL (log scale)")
    ax.grid(alpha=.3)
    save(fig, "fig1_flood_eal_distribution.png",
         f"{int((~pos).sum()):,} of {len(A):,} tracts have exactly zero flood EAL "
         f"and are omitted from the log axis.")

    def binned(xcol, xlabel, name, logx=True, foot=""):
        x = A[xcol].astype(float)
        m = x.notna() & eal.notna() & (x > 0 if logx else True)
        xv = np.log10(x[m]) if logx else x[m]
        q = pd.qcut(xv.rank(method="first"), 25, labels=False)
        g = pd.DataFrame({"x": xv, "y": eal[m], "q": q}).groupby("q")
        fig, ax = plt.subplots(figsize=(7.6, 4.4))
        ax.plot(g["x"].median(), g["y"].median(), "o-", color="tab:blue",
                label="median flood EAL")
        ax.fill_between(g["x"].median(), g["y"].quantile(.25),
                        g["y"].quantile(.75), alpha=.25, color="tab:blue",
                        label="IQR")
        ax.set_yscale("symlog", linthresh=100)
        ax.set_xlabel(xlabel); ax.set_ylabel("flood EAL (USD/yr, symlog)")
        ax.set_title(name.split("_", 1)[0].replace("fig", "") + " - " + xlabel
                     + " vs flood EAL (25 binned quantiles)")
        ax.grid(alpha=.3); ax.legend(fontsize=8)
        save(fig, name, foot)

    binned("owner_occupied", "log10 owner-occupied units",
           "fig2_eal_vs_owner_occupied.png",
           foot="Binned medians with IQR band - 25 equal-count bins, not raw points.")
    binned("population", "log10 NRI population", "fig3_eal_vs_population.png",
           foot="Binned medians with IQR band - 25 equal-count bins, not raw points.")

    for col, lab, name in (("poverty_pct", "poverty rate quintile",
                            "fig4_eal_by_poverty_quintile.png"),
                           ("median_hh_income", "median-income quintile",
                            "fig5_eal_by_income_quintile.png")):
        d = A.dropna(subset=[col]).copy()
        d["q"] = pd.qcut(d[col].rank(method="first"), 5,
                         labels=["Q1", "Q2", "Q3", "Q4", "Q5"])
        fig, ax = plt.subplots(figsize=(7.0, 4.4))
        data = [np.log10(d.loc[d["q"] == q, "flood_eal_raw"]
                         .clip(lower=1).astype(float)) for q in
                ["Q1", "Q2", "Q3", "Q4", "Q5"]]
        ax.boxplot(data, tick_labels=["Q1", "Q2", "Q3", "Q4", "Q5"], showfliers=False)
        ax.set_xlabel(lab); ax.set_ylabel("log10 flood EAL (clipped at $1)")
        ax.set_title(f"{name[3]} - flood EAL across {lab}s")
        ax.grid(alpha=.3)
        save(fig, name, "Zero-EAL tracts clipped to $1 so they remain visible on "
                        "the log axis; boxes hide outliers.")

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4))
    for ax, col, lab in ((axes[0], "eal_building", "building-only EAL"),
                         (axes[1], "eal_population_equiv",
                          "population-equivalence-only EAL")):
        r1 = eal.rank(pct=True) * 100
        r2 = A[col].astype(float).rank(pct=True) * 100
        ax.hexbin(r1, r2, gridsize=45, cmap="Blues", bins="log")
        ax.plot([0, 100], [0, 100], "r--", lw=1)
        ax.set_xlabel("canonical total flood EAL percentile")
        ax.set_ylabel(f"{lab} percentile")
        ax.set_title(f"total vs {lab}")
    fig.suptitle("6 - rank agreement between total and component flood EAL", y=1.04)
    save(fig, "fig6_component_rank_agreement.png",
         "Hexbin density of tract percentile ranks; red line is exact agreement.")
    return written


# ---------------------------------------------------------------------------

def main() -> None:
    os.makedirs(OUT_DIR, exist_ok=True)
    os.makedirs(FIG_DIR, exist_ok=True)
    print("=" * 74)
    print(f"  NRI FLOOD EAL / EQUITY CONTROL AUDIT - {STAMP}")
    print("=" * 74)
    con = duckdb.connect()

    phase1_lineage().to_csv(os.path.join(OUT_DIR, "01_project_variable_lineage.csv"),
                            index=False)
    schema, _ = phase3_schema(con)
    schema.to_csv(os.path.join(OUT_DIR, "03_raw_nri_schema_relevant_fields.csv"),
                  index=False)
    ident, summ, comp = phase4_identity(con)
    ident.to_csv(os.path.join(OUT_DIR, "04_eal_component_identity.csv"), index=False)
    summ.to_csv(os.path.join(OUT_DIR, "04_eal_component_summary.csv"), index=False)
    con.close()

    A, B, join_audit = phase5_universe(comp)
    join_audit.to_csv(os.path.join(OUT_DIR, "05_equity_nri_join_audit.csv"),
                      index=False)

    nat, ws = phase67(A, B)
    nat.to_csv(os.path.join(OUT_DIR, "06_eal_covariate_correlations.csv"), index=False)
    ws.to_csv(os.path.join(OUT_DIR, "07_eal_within_state_correlations.csv"), index=False)

    sh, shctx = phase8(A)
    sh.to_csv(os.path.join(OUT_DIR, "08_eal_component_shares.csv"), index=False)
    shctx.to_csv(os.path.join(OUT_DIR, "08_eal_component_shares_by_context.csv"),
                 index=False)

    phase9(A).to_csv(os.path.join(OUT_DIR, "09_risk_rank_overlap.csv"), index=False)
    phase10(A).to_csv(os.path.join(OUT_DIR, "10_eal_normalisation_diagnostics.csv"),
                      index=False)
    phase11(A, B).to_csv(os.path.join(OUT_DIR, "11_predictor_overlap_vif.csv"),
                         index=False)
    phase13().to_csv(os.path.join(OUT_DIR, "13_terminology_audit.csv"), index=False)

    figs = figures(A)
    pd.DataFrame(_checks).to_csv(os.path.join(OUT_DIR, "00_audit_checks.csv"),
                                 index=False)
    n_fail = sum(c["result"] == "FAIL" for c in _checks)
    print("\n" + "=" * 74)
    print(f"  checks: {len(_checks) - n_fail} PASS / {n_fail} FAIL   figures: {len(figs)}")
    print(f"  outputs in {os.path.relpath(OUT_DIR, BASE_DIR)}")
    print("=" * 74)


if __name__ == "__main__":
    main()
