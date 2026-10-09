"""test_nfip_sfh_portfolio.py - 15's owner-SFH portfolio series (CL-4.12)

COVERS    15_nfip_long_run_policy_count.{sfh_safety_and_premium,
          sfh_portfolio_reference, assert_portfolio_matches_analysis,
          sfh_portfolio_table, write_sfh_portfolio_figure} and its constants
PINS      10_SQ2_indicators' has-contents rule and high-deductible levels
FIXTURES  mod, extract, analysis
DATA      synthetic only
REGISTER  CL-4.12; F-125; F-130

Stage 15's coverage, deductible and contents-cover series of owner-occupied
single-family policies, on a synthetic extract. Pinned is behaviour:
  * the column set of nfip_sfh_portfolio_2009_2025.csv;
  * every statistic on four hand-built owner_sfh policies (expected values
    derived by hand below), with a condo and a Puerto Rico policy planted that
    must not move them;
  * the definitions are 10_SQ2_indicators': its has-contents rule and its
    high-deductible levels;
  * the 2023/2024 check compares THE SAME ROWS (joined by id) and stops on a
    planted difference, and reports the rows 03 does not hold as the gap;
  * a withheld 2025 is NA with its reason; the figure name and table name.
"""
from __future__ import annotations

import ast
import os
from pathlib import Path

import duckdb
import pandas as pd
import pytest
from test_nfip_sfh_median_premium import OWNER_SFH

import core_stats  # noqa: E402  (src/ is on the path once a stage is loaded)
import helpers


@pytest.fixture(scope="module")
def mod():
    """15_nfip_long_run_policy_count.py, loaded once for the module."""
    return helpers.load_stage("15_nfip_long_run_policy_count.py", "_longrun_sfh_portfolio")


def _row(pid, bcov, ccov, bcode, ccode, **over):
    r = dict(OWNER_SFH, id=pid, policyCost=500.0, censusTract="12086000100",
             policyEffectiveDate="2020-06-01", policyTerminationDate="2021-06-01",
             totalBuildingInsuranceCoverage=bcov, totalContentsInsuranceCoverage=ccov,
             buildingDeductibleCode=bcode, contentsDeductibleCode=ccode)
    r.update(over)
    return r


# Four owner_sfh policies, values chosen so every definition is visible:
#   p1  200k + 50k   building '1' ($1,000)  contents '1' ($1,000)
#   p2  100k + 0     building 'A' ($10,000) no contents cover
#   p3  250k + 100k  building '5' ($5,000)  contents cover, NULL contents code
#   p4  150k + 20k   building NULL          contents '2' ($2,000)
ROWS = [_row("p1", 200_000, 50_000, "1", "1"),
        _row("p2", 100_000, 0, "A", None),
        _row("p3", 250_000, 100_000, "5", None),
        _row("p4", 150_000, 20_000, None, "2"),
        # planted, must not count: a condo and a Puerto Rico policy
        _row("x1", 250_000, 100_000, "E", "E", condominiumCoverageTypeCode="U"),
        _row("x2", 250_000, 100_000, "E", "E", propertyState="PR")]
# by hand:
#   n = 4; coverage = 250k + 100k + 350k + 170k = 870k, per policy 217,500
#   contents cover (contents > 0): p1, p3, p4 -> 3/4
#   building deductible over non-null codes p1, p2, p3: (1k + 10k + 5k) / 3
#   contents deductible over cover AND non-null code p1, p4: (1k + 2k) / 2
#   combined over non-null building codes: (2k + 10k + 5k) / 3  (p4 drops out)
#   >= 5,000: p2, p3 -> 2/3; >= 10,000: p2 -> 1/3
EXPECTED = {
    "n_policies_sfh": 4,
    "coverage_total_nominal": 870_000.0,
    "coverage_per_policy_nominal": 217_500.0,
    "share_with_contents_cover": 0.75,
    "building_deductible_per_policy_nominal": 16_000 / 3,
    "contents_deductible_per_contents_policy_nominal": 1_500.0,
    "combined_deductible_per_policy_nominal": 17_000 / 3,
    "share_building_deductible_ge_5000": 2 / 3,
    "share_building_deductible_ge_10000": 1 / 3,
}


def _write(tmp_path, rows, name) -> str:
    df = pd.DataFrame(rows)
    for c in ("policyEffectiveDate", "policyTerminationDate",
              "cancellationDateOfFloodPolicy"):
        df[c] = pd.to_datetime(df[c])
    path = tmp_path / name
    df.to_parquet(path, index=False)
    return str(path).replace("\\", "/")


@pytest.fixture
def extract(tmp_path) -> str:
    """The synthetic extract plus one owner_sfh row 03 does not hold."""
    # one more owner_sfh policy that 03 does not hold: no censusTract (filter 3)
    return _write(tmp_path, ROWS + [_row("p5", 90_000, 0, "0", None, censusTract=None)],
                  "extract.parquet")


@pytest.fixture
def analysis(tmp_path) -> str:
    """03's file: the four owner_sfh rows of the extract (p5 dropped by filter 3)."""
    return _write(tmp_path, ROWS[:4], "analysis.parquet")


def test_the_portfolio_columns_are_the_briefs(mod):
    assert mod.PORTFOLIO_COLUMNS == (
        "year", "snapshot_date", "n_policies_sfh",
        "coverage_total_nominal", "coverage_per_policy_nominal",
        "coverage_per_policy_real_2024",
        "building_deductible_per_policy_nominal",
        "contents_deductible_per_contents_policy_nominal",
        "combined_deductible_per_policy_nominal",
        "building_deductible_per_policy_real_2024",
        "contents_deductible_per_contents_policy_real_2024",
        "combined_deductible_per_policy_real_2024",
        "share_with_contents_cover",
        "share_building_deductible_ge_5000", "share_building_deductible_ge_10000",
        "cpi_u", "notes")


def test_the_definitions_are_10s(mod):
    """The has-contents rule is the string 10_SQ2_indicators.aggregate_year
    uses; the high-deductible levels are its HIGH_DEDUCTIBLE_THRESHOLDS."""
    src = Path(os.path.join(helpers.SRC, "10_SQ2_indicators.py")).read_text(encoding="utf-8")
    fn = next(n for n in ast.parse(src).body
              if isinstance(n, ast.FunctionDef) and n.name == "aggregate_year")
    assert f'has_c = "{mod.HAS_CONTENTS_SQL}"' in ast.get_source_segment(src, fn)
    assert mod.PORTFOLIO_HIGH_DEDUCTIBLE_USD == (5_000, 10_000)
    assert mod.PORTFOLIO_HIGH_DEDUCTIBLE_USD == tuple(
        int(t) for t in mod._IND.HIGH_DEDUCTIBLE_THRESHOLDS)


def test_every_statistic_on_four_hand_built_policies(mod, analysis):
    _, prem = mod.sfh_safety_and_premium(duckdb.connect(), analysis, [2020])
    r = prem.iloc[0]
    for k, v in EXPECTED.items():
        assert r[k] == pytest.approx(v, rel=1e-12), k


def test_the_planted_rows_do_not_count(mod, extract):
    _, prem = mod.sfh_safety_and_premium(duckdb.connect(), extract, [2020])
    r = prem.iloc[0]
    assert r.n_policies_sfh == 5                 # p1-p5; never the condo or PR
    assert r.coverage_total_nominal == 870_000 + 90_000


def test_the_check_compares_the_same_rows_and_reports_the_gap(mod, extract, analysis):
    con = duckdb.connect()
    _, prem = mod.sfh_safety_and_premium(con, extract, [2020])
    ref = mod.sfh_portfolio_reference(con, extract, analysis, prem, years=(2020,))
    on_03, file_03 = ref[2020]["extract_on_03_rows"], ref[2020]["analysis_file"]
    assert on_03 == file_03
    for k, v in EXPECTED.items():
        assert file_03[k] == pytest.approx(v, rel=1e-12), k
    assert ref[2020]["gap"] == {"n_rows": 1, "n_census_tract_null": 1, "pct": 25.0}
    mod.assert_portfolio_matches_analysis(ref)


def test_the_check_stops_on_a_difference(mod, extract, tmp_path):
    rows = [dict(r) for r in ROWS[:4]]
    rows[0]["totalBuildingInsuranceCoverage"] = 199_999          # one dollar
    planted = _write(tmp_path, rows, "analysis_planted.parquet")
    con = duckdb.connect()
    _, prem = mod.sfh_safety_and_premium(con, extract, [2020])
    ref = mod.sfh_portfolio_reference(con, extract, planted, prem, years=(2020,))
    with pytest.raises(RuntimeError, match="2020 coverage_total_nominal"):
        mod.assert_portfolio_matches_analysis(ref)


def test_the_table_deflates_and_withholds_2025(mod, analysis):
    _, prem = mod.sfh_safety_and_premium(duckdb.connect(), analysis, [2020])
    cpi = {2020: 258.811, 2024: 313.689}
    tbl = mod.sfh_portfolio_table(prem, cpi, withheld={2025: "no API answer"})
    assert tuple(tbl.columns) == mod.PORTFOLIO_COLUMNS
    assert list(tbl.year) == list(mod.REQUESTED_YEARS)
    r = tbl[tbl.year == 2020].iloc[0]
    assert r.coverage_per_policy_real_2024 == core_stats.deflate_to(
        217_500.0, 2020, 2024, cpi)
    last = tbl[tbl.year == 2025].iloc[0]
    assert pd.isna(last.n_policies_sfh) and pd.isna(last.coverage_per_policy_nominal)
    assert last.notes == "no API answer"


def test_the_gap_goes_into_the_notes(mod, analysis):
    _, prem = mod.sfh_safety_and_premium(duckdb.connect(), analysis, [2020])
    gap = {2020: {"n_rows": 7_878, "n_census_tract_null": 7_858, "pct": 0.3156}}
    tbl = mod.sfh_portfolio_table(prem, {2020: 258.811, 2024: 313.689}, gap=gap)
    note = tbl[tbl.year == 2020].iloc[0].notes
    assert "7,878 in 2020 (0.32 %, 7,858 without a censusTract)" in note
    assert "equals nfip_sfh_analysis.parquet" in note


def test_the_2009_and_the_whole_thousands_notes(mod, analysis):
    """F-131 and F-47 (D4.1): the measured causes stand in the table, on 2009
    and on every year from 2023, and nowhere else."""
    _, prem = mod.sfh_safety_and_premium(duckdb.connect(), analysis, [2020])
    rows = [prem.assign(year=y) for y in (2009, 2020, 2023, 2025)]
    tbl = mod.sfh_portfolio_table(pd.concat(rows, ignore_index=True),
                                  {2009: 214.537, 2020: 258.811, 2023: 304.702,
                                   2024: 313.689, 2025: 321.0})
    notes = dict(zip(tbl.year, tbl.notes, strict=True))
    assert mod.DEDUCTIBLE_2009_NOTE in notes[2009]
    assert "1 October 2009" in notes[2009]
    assert mod.COVERAGE_THOUSANDS_NOTE in notes[2023]
    assert mod.COVERAGE_THOUSANDS_NOTE in notes[2025]
    assert mod.DEDUCTIBLE_2009_NOTE not in notes[2020]
    assert mod.COVERAGE_THOUSANDS_NOTE not in notes[2020]
    assert "W-09021" not in mod.DEDUCTIBLE_2009_NOTE


def test_the_names_are_pinned(mod):
    assert mod.SFH_PORTFOLIO_TABLE == "nfip_sfh_portfolio_2009_2025.csv"
    assert mod.SFH_PORTFOLIO_FIG == "nfip_sfh_portfolio_2009_2025.png"


def test_the_figure_is_drawn(mod, analysis, tmp_path):
    con = duckdb.connect()
    _, prem = mod.sfh_safety_and_premium(con, analysis, [2020])
    cpi = {2020: 258.811, 2024: 313.689}
    prem_tbl = mod.sfh_premium_table(prem, cpi)
    path = str(tmp_path / mod.SFH_PORTFOLIO_FIG)
    assert mod.write_sfh_portfolio_figure(mod.sfh_portfolio_table(prem, cpi), prem_tbl,
                                          path, gap=None)
    assert os.path.getsize(path) > 0
