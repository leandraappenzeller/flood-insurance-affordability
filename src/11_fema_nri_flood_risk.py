"""
11_FEMA_NRI_FLOOD_RISK.PY — FEMA flood risk by state (National Risk Index)
==============================================================================
INPUT:  data/raw/NRI_Table_CensusTracts.csv  (FEMA National Risk Index,
        Census Tract table — downloaded manually, see NRI_SOURCE_URL below;
        hazards.fema.gov is not reachable from this environment)
OUTPUT: output/tables/FEMA_NRI_Flood_Risk_Profile_States.xlsx

In plain terms: FEMA's National Risk Index (NRI) estimates, for every census
tract in the US, how many dollars of damage are expected per year from each
of 18 natural hazards — the "Expected Annual Loss" (EAL). This script adds
up the EAL for the three hazards that are purely flood-related, separately
for each US state, so states can be compared directly (e.g. "Florida is
expected to lose about $X/year to coastal and inland flooding").

Covers the 51 standard analysis states: the 50 US states + Washington DC.
US territories (Puerto Rico, Guam, the Virgin Islands, etc.) are excluded —
same state list as 12_nfip_flood_risk_distribution.py::US_STATES_AND_DC.

The three hazards counted as "flooding" here:
  CFLD = Coastal Flooding — flooding from the ocean / storm surge
  IFLD = Inland Flooding  — flooding from rivers, streams, heavy rain
  TSUN = Tsunami

Hurricane (HRCN) is deliberately excluded: FEMA reports HRCN as a single EAL
that mixes wind damage with storm-surge (flood) damage and does not break
the two apart, so it is not a clean flood figure — the flood-relevant part
of hurricane risk is already covered by CFLD (storm surge is coastal
flooding) and IFLD (hurricane rainfall is inland flooding).

Note: older FEMA NRI releases called the "Inland Flooding" hazard RFLD
("Riverine Flooding"). The file used here calls it IFLD — checked against
the actual column headers, not assumed.

STATES_OF_INTEREST (below) controls the console summary printed at the end:
list one, two, or any number of US state abbreviations and rerun the script
— see print_state_flood_risk further down.

Output workbook (3 sheets):
  Overview         — one row per state, highest total flood EAL first.
  Detail by Hazard — one row per state x hazard (51 x 3 = 153 rows).
  Legend & Sources — what each column means, caveats, data source, download date.
"""

# %%
# =============================================================
# SETUP
# =============================================================
import sys
import os
from datetime import datetime

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import RAW_DATA_DIR, OUTPUT_TABLES_DIR

import duckdb
import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

BASE_DIR  = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR   = os.path.join(BASE_DIR, RAW_DATA_DIR)
TABLE_DIR = os.path.join(BASE_DIR, OUTPUT_TABLES_DIR)
os.makedirs(TABLE_DIR, exist_ok=True)

NRI_CSV_FILENAME = "NRI_Table_CensusTracts.csv"
NRI_CSV_PATH     = os.path.join(RAW_DIR, NRI_CSV_FILENAME)
NRI_SOURCE_URL   = (
    "https://hazards.fema.gov/nri/Content/StaticDocuments/DataDownload//"
    "NRI_Table_CensusTracts/NRI_Table_CensusTracts.zip"
)
OUTPUT_XLSX_PATH = os.path.join(TABLE_DIR, "FEMA_NRI_Flood_Risk_Profile_States.xlsx")

# Flood-related hazard prefixes -> display label.
# IFLD is the current FEMA name for what older NRI versions called RFLD.
FLOOD_HAZARDS: dict[str, str] = {
    "CFLD": "Coastal Flooding (CFLD)",
    "IFLD": "Inland Flooding (IFLD)",
    "TSUN": "Tsunami (TSUN)",
}

# --- STATES OF INTEREST ---
# List one, two, or any number of USPS state abbreviations below — their
# flood risk profile is printed to the console (see get_state_flood_risk
# further down). Same pattern as 12_nfip_flood_risk_distribution.py.
STATES_OF_INTEREST: list[str] = ["FL", "AZ"]

print("Script started.")

if not os.path.exists(NRI_CSV_PATH):
    raise FileNotFoundError(
        f"{NRI_CSV_PATH} not found. Download the FEMA NRI Census Tract table "
        f"(format: Table/CSV) from {NRI_SOURCE_URL} and place the extracted "
        f"CSV at this path — hazards.fema.gov is not reachable from this "
        f"environment, so the download cannot be automated here."
    )

nri_path_sql = NRI_CSV_PATH.replace("\\", "/")
con = duckdb.connect()


# %%
# =============================================================
# LOAD + NaN diagnostics — flood-hazard EALT columns, before fill
# =============================================================

null_count_select = ",\n        ".join(
    f"SUM(CASE WHEN {prefix}_EALT IS NULL THEN 1 ELSE 0 END) AS {prefix}_EALT_null"
    for prefix in FLOOD_HAZARDS
)
null_counts = con.execute(f"""
    SELECT
        COUNT(*) AS n_tracts_total,
        {null_count_select}
    FROM read_csv('{nri_path_sql}')
    WHERE CAST(STATEFIPS AS INTEGER) <= 56
""").df().iloc[0]

print(f"\nTracts read (50 states + DC): {int(null_counts['n_tracts_total']):,}")
print("NaN ('not applicable') counts in *_EALT, before treating as $0:")
for prefix in FLOOD_HAZARDS:
    n_null = int(null_counts[f"{prefix}_EALT_null"])
    pct = 100 * n_null / null_counts["n_tracts_total"]
    print(f"  {prefix}_EALT: {n_null:,} NaN ({pct:.1f}% of tracts) — "
          f"treated as $0 EAL for that hazard in that tract.")


# %%
# =============================================================
# AGGREGATE — tract level -> state level (50 states + DC)
# =============================================================
# EALT (expected annual loss, $) is additive: NaN -> 0 before summing.
# RISKS (0-100 risk-index score) is NOT additive (per FEMA NRI methodology);
# averaged here only as a rough, unweighted orientation figure, ignoring
# NaN tracts (standard SQL AVG behaviour) rather than treating them as 0.

agg_select = []
for prefix in FLOOD_HAZARDS:
    agg_select.append(f"SUM(COALESCE({prefix}_EALT, 0))  AS {prefix}_EALT_sum")
    agg_select.append(f"AVG({prefix}_RISKS)               AS {prefix}_RISKS_avg")
    agg_select.append(f"SUM(COALESCE({prefix}_AFREQ, 0))  AS {prefix}_AFREQ_sum")
agg_select_sql = ",\n        ".join(agg_select)

df_state = con.execute(f"""
    SELECT
        STATE, STATEABBRV, CAST(STATEFIPS AS INTEGER) AS state_fips,
        {agg_select_sql},
        SUM(COALESCE(EAL_VALT, 0)) AS NRI_EAL_total,
        COUNT(*)                  AS n_tracts
    FROM read_csv('{nri_path_sql}')
    WHERE CAST(STATEFIPS AS INTEGER) <= 56
    GROUP BY STATE, STATEABBRV, CAST(STATEFIPS AS INTEGER)
    ORDER BY state_fips
""").df()

assert len(df_state) == 51, f"Expected 51 states+DC, got {len(df_state)} — check STATEFIPS filter."

eal_cols = [f"{p}_EALT_sum" for p in FLOOD_HAZARDS]
df_state["FLOOD_EALT"] = df_state[eal_cols].sum(axis=1)
df_state["dominant_hazard"] = df_state[eal_cols].idxmax(axis=1).str.replace("_EALT_sum", "", regex=False)
df_state["dominant_hazard_label"] = df_state["dominant_hazard"].map(FLOOD_HAZARDS)

for prefix in FLOOD_HAZARDS:
    col = f"{prefix}_EALT_sum"
    df_state[f"{prefix}_us_rank"]  = df_state[col].rank(ascending=False, method="min").astype(int)
    df_state[f"{prefix}_us_share"] = df_state[col] / df_state[col].sum()

df_state["flood_us_share"] = df_state["FLOOD_EALT"] / df_state["FLOOD_EALT"].sum()

df_state = df_state.sort_values("FLOOD_EALT", ascending=False).reset_index(drop=True)


# %%
# =============================================================
# FEMA RISK RATING — per state x hazard, from FEMA's own tract-level rating
# =============================================================
# FEMA NRI already rates every tract on a 5-level scale per hazard
# (*_RISKR: Very High / Relatively High / Relatively Moderate / Relatively
# Low / Very Low, plus non-substantive labels like "Not Applicable"). This
# is FEMA's own category, not a derived score — per state and hazard, we
# report whichever rating accounts for the largest share of that hazard's
# dollar risk (EAL) in the state, i.e. "the rating where the money is".
# Falls back to the most common rating by tract count if EAL is $0
# everywhere (e.g. Tsunami in an inland state).

NON_SUBSTANTIVE_RATINGS = {"No Rating", "Not Applicable", "Insufficient Data"}

riskr_union_sql = " UNION ALL ".join(
    f"""
    SELECT STATEABBRV, '{prefix}' AS hazard_prefix, {prefix}_RISKR AS rating,
           SUM(COALESCE({prefix}_EALT, 0)) AS eal_sum, COUNT(*) AS n_tracts
    FROM read_csv('{nri_path_sql}')
    WHERE CAST(STATEFIPS AS INTEGER) <= 56
    GROUP BY STATEABBRV, {prefix}_RISKR
    """
    for prefix in FLOOD_HAZARDS
)
df_riskr = con.execute(riskr_union_sql).df()
df_riskr["is_substantive"] = df_riskr["rating"].notna() & ~df_riskr["rating"].isin(NON_SUBSTANTIVE_RATINGS)


def _pick_dominant_rating(group: pd.DataFrame) -> str:
    real = group[group["is_substantive"]]
    if len(real) == 0:
        return group.sort_values("n_tracts", ascending=False)["rating"].iloc[0]
    if real["eal_sum"].sum() > 0:
        return real.sort_values("eal_sum", ascending=False)["rating"].iloc[0]
    return real.sort_values("n_tracts", ascending=False)["rating"].iloc[0]


dominant_rating = (
    df_riskr.groupby(["STATEABBRV", "hazard_prefix"])[["rating", "eal_sum", "n_tracts", "is_substantive"]]
    .apply(_pick_dominant_rating)
    .reset_index(name="rating")
)
rating_lookup = dominant_rating.pivot(index="STATEABBRV", columns="hazard_prefix", values="rating")

for prefix in FLOOD_HAZARDS:
    df_state[f"{prefix}_rating"] = df_state["STATEABBRV"].map(rating_lookup[prefix])

df_state["dominant_hazard_rating"] = df_state.apply(
    lambda r: r[f"{r['dominant_hazard']}_rating"], axis=1
)


# %%
# =============================================================
# VERIFY (Step 5)
# =============================================================

print(f"\nStates aggregated: {len(df_state)} (expected: 51)")

print("\nTop 5 states by FLOOD_EALT:")
top5 = df_state[["STATE", "STATEABBRV", "FLOOD_EALT", "dominant_hazard_label", "flood_us_share"]].head(5)
for _, row in top5.iterrows():
    print(f"  {row['STATEABBRV']:<4} ${row['FLOOD_EALT']:>15,.0f}  "
          f"({100*row['flood_us_share']:.1f}% of US flood EAL)  "
          f"dominant: {row['dominant_hazard_label']}")

# Cross-check: sum of state-level EALT (50 states + DC) vs. the equivalent
# sum computed directly from raw tracts INCLUDING territories, to confirm
# the only gap is the excluded territory tracts (AS/GU/MP/PR/VI).
us_incl_territories = con.execute(f"""
    SELECT
        SUM(COALESCE(CFLD_EALT,0)) + SUM(COALESCE(IFLD_EALT,0)) +
        SUM(COALESCE(TSUN_EALT,0)) AS flood_eal_all
    FROM read_csv('{nri_path_sql}')
""").df().iloc[0]["flood_eal_all"]
us_51_states = df_state["FLOOD_EALT"].sum()
gap_pct = 100 * (us_incl_territories - us_51_states) / us_incl_territories
print(f"\nUS flood EAL, 51 states+DC:        ${us_51_states:>18,.0f}")
print(f"US flood EAL, incl. territories:   ${us_incl_territories:>18,.0f}")
print(f"Gap (territories AS/GU/MP/PR/VI):  {gap_pct:.2f}%")

# Spot-check: Florida coastal flooding EAL, recomputed independently from
# raw tracts, must match the aggregated table exactly.
fl_check = con.execute(f"""
    SELECT SUM(COALESCE(CFLD_EALT, 0)) AS cfld_sum
    FROM read_csv('{nri_path_sql}')
    WHERE STATEABBRV = 'FL'
""").df().iloc[0]["cfld_sum"]
fl_table = df_state.loc[df_state["STATEABBRV"] == "FL", "CFLD_EALT_sum"].iloc[0]
assert np.isclose(fl_check, fl_table), "Florida CFLD spot-check failed — aggregation bug."
print(f"\nSpot-check FL coastal flooding EAL: table=${fl_table:,.0f}  "
      f"independent recompute=${fl_check:,.0f}  MATCH")


# %%
# =============================================================
# BUILD OUTPUT TABLES
# =============================================================

# --- Sheet 1: Overview ---
df_overview = pd.DataFrame({
    "State":                       df_state["STATE"],
    "Abbr.":                       df_state["STATEABBRV"],
    "Total Flood EAL ($/yr)":      df_state["FLOOD_EALT"],
    "Dominant Flood Hazard":       df_state["dominant_hazard_label"],
    "Dominant Hazard Risk Rating": df_state["dominant_hazard_rating"],
    "Inland EAL, IFLD ($/yr)":     df_state["IFLD_EALT_sum"],
    "Coastal EAL, CFLD ($/yr)":    df_state["CFLD_EALT_sum"],
    "Tsunami EAL, TSUN ($/yr)":    df_state["TSUN_EALT_sum"],
    "Share of US Flood EAL (%)":   df_state["flood_us_share"],
    "NRI Total EAL ($/yr)":        df_state["NRI_EAL_total"],
})

# --- Sheet 2: Detail by Hazard (long format, one row per state x hazard) ---
detail_rows = []
for _, row in df_state.iterrows():
    for prefix, label in FLOOD_HAZARDS.items():
        detail_rows.append({
            "State":                              row["STATE"],
            "Hazard":                              label,
            "FEMA Risk Rating":                    row[f"{prefix}_rating"],
            "EAL ($/yr)":                          row[f"{prefix}_EALT_sum"],
            "US Rank":                              row[f"{prefix}_us_rank"],
            "Share of US (%)":                      row[f"{prefix}_us_share"],
            "Avg. Risk Score (Tract, unweighted)*": row[f"{prefix}_RISKS_avg"],
            "Annualized Frequency (sum)":           row[f"{prefix}_AFREQ_sum"],
        })
df_detail = pd.DataFrame(detail_rows)


# %%
# =============================================================
# LOOK UP — flood risk profile for one, two, or any number of states
# =============================================================

def get_state_flood_risk(states: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Look up the FEMA NRI flood risk profile for the given USPS state
    abbreviations — works with one, two, or any number of states.

    Returns
    -------
    (overview_subset, detail_subset)
        overview_subset : one row per state (headline figures, df_overview).
        detail_subset   : one row per state x hazard (breakdown, df_detail).
        Both preserve the order of *states*.
    """
    missing = [s for s in states if s not in df_overview["Abbr."].values]
    if missing:
        print(f"WARNING: no FEMA NRI data found for: {', '.join(missing)}")
    present = [s for s in states if s not in missing]

    overview_subset = df_overview.set_index("Abbr.").loc[present].reset_index()
    detail_subset = df_detail.set_index("State").loc[overview_subset["State"].tolist()].reset_index()
    return overview_subset, detail_subset


def print_state_flood_risk(states: list[str]) -> None:
    """
    Console-friendly print of the flood risk profile for one, two, or any
    number of states: one short block per state (avoids the unreadable wide
    table you get from printing df_overview directly), then a compact,
    formatted detail-by-hazard table.
    """
    overview_subset, detail_subset = get_state_flood_risk(states)

    label_width = 30
    for _, row in overview_subset.iterrows():
        print(f"\n{row['Abbr.']} — {row['State']}")
        print(f"  {'Total flood EAL:':<{label_width}}${row['Total Flood EAL ($/yr)']:>15,.0f}/yr  "
              f"({100*row['Share of US Flood EAL (%)']:.1f}% of US flood EAL)")
        print(f"  {'Dominant flood hazard:':<{label_width}}{row['Dominant Flood Hazard']}")
        print(f"  {'FEMA risk rating:':<{label_width}}{row['Dominant Hazard Risk Rating']}")
        print(f"  {'Coastal Flooding (CFLD):':<{label_width}}${row['Coastal EAL, CFLD ($/yr)']:>15,.0f}/yr")
        print(f"  {'Inland Flooding (IFLD):':<{label_width}}${row['Inland EAL, IFLD ($/yr)']:>15,.0f}/yr")
        print(f"  {'Tsunami (TSUN):':<{label_width}}${row['Tsunami EAL, TSUN ($/yr)']:>15,.0f}/yr")
        print(f"  {'NRI total EAL (all hazards):':<{label_width}}${row['NRI Total EAL ($/yr)']:>15,.0f}/yr")

    detail_fmt = detail_subset.copy()
    detail_fmt["EAL ($/yr)"] = detail_fmt["EAL ($/yr)"].map(lambda v: f"${v:,.0f}")
    detail_fmt["Share of US (%)"] = detail_fmt["Share of US (%)"].map(lambda v: f"{100*v:.1f}%")
    detail_fmt["Avg. Risk Score (Tract, unweighted)*"] = detail_fmt["Avg. Risk Score (Tract, unweighted)*"].map(
        lambda v: f"{v:.1f}" if pd.notna(v) else "n/a"
    )
    detail_fmt["Annualized Frequency (sum)"] = detail_fmt["Annualized Frequency (sum)"].map(lambda v: f"{v:,.1f}")
    print("\nDetail by hazard:")
    print(detail_fmt.to_string(index=False))


print(f"\nFlood risk profile for: {', '.join(STATES_OF_INTEREST)}")
print_state_flood_risk(STATES_OF_INTEREST)


# --- Sheet 3: Legend & Sources ---
download_date = datetime.fromtimestamp(os.path.getmtime(NRI_CSV_PATH)).strftime("%Y-%m-%d")
legend_rows = [
    ("Column / Term", "Explanation"),
    ("State / Abbr.", "US state (name / 2-letter abbreviation), incl. DC; 50 states + DC, territories excluded (AS/GU/MP/PR/VI)."),
    ("Total Flood EAL ($/yr)", "Sum of Expected Annual Loss ($) across the three flood hazards CFLD+IFLD+TSUN, summed over all census tracts per state. Hurricane (HRCN) is intentionally excluded — see the caveat below."),
    ("Dominant Flood Hazard", "Of the three hazards, the one with the highest EAL share in that state."),
    ("Dominant Hazard Risk Rating / FEMA Risk Rating", "FEMA's own qualitative rating (Very High / Relatively High / Relatively Moderate / Relatively Low / Very Low) for that hazard, NOT a score we derived. Per state and hazard, this is whichever rating category accounts for the largest share of that hazard's EAL within the state — i.e. the FEMA rating of the tracts where most of the dollar risk actually sits. Falls back to the most common rating by tract count if EAL is $0 throughout (e.g. Tsunami in most inland states)."),
    ("Coastal/Inland/Tsunami EAL ($/yr)", "Expected Annual Loss for each individual hazard, $/yr, summed over all tracts in the state. NaN ('not applicable' per FEMA NRI) was set to 0 before summing — see the NaN notes below."),
    ("Share of US Flood EAL (%)", "State's share of Total Flood EAL summed across all 51 states."),
    ("NRI Total EAL ($/yr)", "EAL_VALT summed per state — Expected Annual Loss across ALL 18 NRI hazards (not just flood), included for context."),
    ("US Rank", "State's rank for that individual hazard by EAL, descending (1 = highest EAL)."),
    ("Share of US (%)", "State's share of the US total for that individual hazard."),
    ("Avg. Risk Score (Tract, unweighted)*", "Simple (unweighted) mean of the FEMA Risk Index score (0-100) across all tracts in the state, NaN tracts excluded (not set to 0, since NaN here means 'not applicable' rather than 'no risk')."),
    ("Annualized Frequency (sum)", "Sum of the annualized event frequency (*_AFREQ) across all tracts in the state — an orientation figure only, not a state-level probability."),
    ("* Caveat: Avg. Risk Score (numeric, 0-100)", "Not the same as the FEMA Risk Rating column. FEMA NRI Risk Index scores are NOT officially additive/aggregable per the methodology. The mean shown here is a rough orientation figure, not an official state score — FEMA does not publish official state-level scores. The FEMA Risk Rating column is different: it surfaces FEMA's own categorical label rather than averaging a number."),
    ("Caveat: Hurricane (HRCN) excluded", "HRCN is deliberately left out of the flood totals. FEMA reports HRCN as a single EAL that mixes wind damage with storm-surge (flood) damage and does not separate the two, so it is not a clean flood figure. The flood-relevant share of hurricane risk is already captured by CFLD (storm surge) and IFLD (hurricane rainfall)."),
    ("Caveat: RFLD -> IFLD", "The column prefix labelled RFLD ('Riverine Flooding') in older NRI versions (v1.x) no longer exists in this data version; the CSV header uses IFLD ('Inland Flooding') instead, same methodology under a new name. Verified against the actual CSV header before computing."),
    ("Caveat: tract- vs. county-level", "This analysis uses NRI_Table_CensusTracts.csv (census tract level), not the county table — finer granularity, identical state-level summation logic."),
    ("Data source", "FEMA National Risk Index, Census Tract Table (NRI_Table_Counties is the analogous county-level table)."),
    ("Download URL", NRI_SOURCE_URL),
    ("Download/file date", download_date),
]
for prefix in FLOOD_HAZARDS:
    n_null = int(null_counts[f"{prefix}_EALT_null"])
    pct = 100 * n_null / null_counts["n_tracts_total"]
    legend_rows.append((
        f"NaN note: {prefix}_EALT",
        f"{n_null:,} of {int(null_counts['n_tracts_total']):,} tracts ({pct:.1f}%) had NaN "
        f"(hazard not applicable per FEMA NRI) and were set to $0 before summing.",
    ))
df_legend = pd.DataFrame(legend_rows[1:], columns=legend_rows[0])


# %%
# =============================================================
# WRITE EXCEL — 3 sheets, formatted
# =============================================================

HEADER_FILL = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
HEADER_FONT = Font(bold=True)

DOLLAR_FMT  = "#,##0"
PERCENT_FMT = "0.0%"
SCORE_FMT   = "0.0"
FREQ_FMT    = "0.000"

SHEET_NUMBER_FORMATS = {
    "Overview": {
        "Total Flood EAL ($/yr)": DOLLAR_FMT,
        "Inland EAL, IFLD ($/yr)": DOLLAR_FMT,
        "Coastal EAL, CFLD ($/yr)": DOLLAR_FMT,
        "Tsunami EAL, TSUN ($/yr)": DOLLAR_FMT,
        "Share of US Flood EAL (%)": PERCENT_FMT,
        "NRI Total EAL ($/yr)": DOLLAR_FMT,
    },
    "Detail by Hazard": {
        "EAL ($/yr)": DOLLAR_FMT,
        "Share of US (%)": PERCENT_FMT,
        "Avg. Risk Score (Tract, unweighted)*": SCORE_FMT,
        "Annualized Frequency (sum)": FREQ_FMT,
    },
}

wb = Workbook()
wb.remove(wb.active)

for sheet_name, df_sheet in [
    ("Overview", df_overview),
    ("Detail by Hazard", df_detail),
    ("Legend & Sources", df_legend),
]:
    ws = wb.create_sheet(sheet_name)
    ws.append(list(df_sheet.columns))
    for cell in ws[1]:
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
    for row in df_sheet.itertuples(index=False):
        ws.append([None if isinstance(v, float) and np.isnan(v) else v for v in row])

    number_formats = SHEET_NUMBER_FORMATS.get(sheet_name, {})
    for col_idx, col_name in enumerate(df_sheet.columns, start=1):
        fmt = number_formats.get(col_name)
        if fmt:
            for row_idx in range(2, ws.max_row + 1):
                ws.cell(row=row_idx, column=col_idx).number_format = fmt

        max_len = max(
            len(str(col_name)),
            max((len(str(v)) for v in df_sheet[col_name]), default=0),
        )
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max(max_len + 2, 10), 42)

    ws.freeze_panes = "A2"

wb.save(OUTPUT_XLSX_PATH)
print(f"\nSaved: {OUTPUT_XLSX_PATH}")


# %%
# =============================================================
# MARKDOWN SUMMARY
# =============================================================

print("\n" + "=" * 70)
print("## FEMA NRI Flood Risk Profile — Top Results\n")
print(f"- **{len(df_state)} states** (50 + DC) aggregated from "
      f"**{int(null_counts['n_tracts_total']):,} census tracts**.")
print(f"- Total US flood EAL (51 states): **${us_51_states:,.0f}/yr** "
      f"({gap_pct:.2f}% lower than including territories).")
print("\n**Top 5 states by total flood EAL:**\n")
print("| Rank | State | Flood EAL ($/yr) | Share of US Flood EAL | Dominant Hazard |")
print("|---|---|---|---|---|")
for i, row in top5.reset_index(drop=True).iterrows():
    print(f"| {i+1} | {row['STATEABBRV']} | ${row['FLOOD_EALT']:,.0f} | "
          f"{100*row['flood_us_share']:.1f}% | {row['dominant_hazard_label']} |")
print("=" * 70)

print("\nScript finished.")
