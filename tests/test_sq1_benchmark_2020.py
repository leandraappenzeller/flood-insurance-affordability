"""Tests for the 2020 FIAR benchmark stage (09f_SQ1_benchmark_2020).

The pre-registration (docs/decisions_sq1.md, section SQ1-2020) is binding,
so its literals are pinned here as literals, not read back from the
module: a change that moves one fails here. The other tests check that the
statistics are deterministic, the stage is primary-only and a node of
io_index and the data-flow diagram, its manifest hashes what it declares,
it writes nothing outside its prefixed targets, and its ACS step composes
04 and 06 on the prefixed file names.

Notes
-----
Synthetic data only: ACS tables and a matched tract frame built in
tmp_path, with 04's download_table_for_vintage monkeypatched.
"""
from __future__ import annotations

import os
import re
import sys

import numpy as np
import pandas as pd
import pytest

import helpers

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO, "src")
STAGE = "09f_SQ1_benchmark_2020"


@pytest.fixture(scope="module")
def m():
    """Load 09f once for the module.

    Returns
    -------
    module
        The loaded stage.
    """
    return helpers.load_stage(f"{STAGE}.py", "_sq1_benchmark_2020_under_test")


def _source() -> str:
    """Return the stage's source text.

    Returns
    -------
    str
        Contents of src/09f_SQ1_benchmark_2020.py.
    """
    with open(os.path.join(SRC, f"{STAGE}.py"), encoding="utf-8") as fh:
        return fh.read()


# =============================================================
# 1. THE PRE-REGISTRATION, AS LITERALS
# =============================================================

def test_the_pre_registration_literals(m):
    assert m.SNAPSHOT_YEAR == 2020
    assert m.SNAPSHOT_DATE == "2020-12-31"
    assert m.ACS_VINTAGE == 2020
    assert m.ACS_TABLES == ("B19013", "B19001")
    assert m.INCOME_BASIS == "B19013"
    assert m.POLICY_FLOOR == 10
    assert m.N_BOOT == 2000
    assert m.SEED == 42
    assert m.MIN_VALID_DRAW_SHARE == 0.99
    assert m.CT_RELATIONSHIP_PATH == ""
    assert m.PREFIX == "sq1_benchmark_"
    assert m.CPI_YEARS == (2016, 2020)
    assert m.YEAR_LABEL == "pre-reform (class rating), year-end 2020"


def test_the_snapshot_date_is_07s_rule_for_2020(m):
    """The pinned date is what 07's in-force rule resolves for 2020."""
    assert m._MATCH.in_force_snapshot_date(m.SNAPSHOT_YEAR) == m.SNAPSHOT_DATE


def test_filter_1_is_the_primary_rule_for_one_year(m):
    """03's Filter 1 bound is min(YEARS) - 1 in the primary run (2022 for
    2023); for the single year 2020 that is 2019."""
    assert m.EFFECTIVE_DATE_MIN_YEAR == 2019
    import core_io
    assert m._FILTERS.POLICY_EFFECTIVE_DATE_MIN_YEAR == min(core_io.primary_years()) - 1


def test_the_bootstrap_rule_is_09s(m):
    assert m.MIN_VALID_DRAW_SHARE == m._SQ1.MIN_VALID_DRAW_SHARE
    assert m.N_BOOT == m._SQ1.N_BOOT and m.SEED == m._SQ1.RANDOM_SEED


def test_rr2_year_description_is_not_used(m):
    """2020 predates RR 2.0, so the stage calls no RR 2.0 label.

    Table 01 replaces the label 09's build_sample_audit computes; another
    test below pins that.
    """
    assert "rr2_year_description(" not in _source()


# =============================================================
# 2. OUTPUTS: PREFIXED, OWN NODES, NOTHING ELSE WRITTEN
# =============================================================

ALLOWED_DIRS = ("output/tables/sq1/benchmark_2020/", "data/raw/benchmark_2020/",
                "data/processed/")


def test_every_output_is_prefixed_and_in_an_allowed_directory(m):
    paths = m.output_paths(REPO)
    assert len(paths) == 10
    for p in paths:
        assert os.path.basename(p).startswith("sq1_benchmark_"), p
        assert p.startswith(ALLOWED_DIRS), p


def test_no_other_stage_writes_a_09f_output():
    """The prefix keeps 09f's files out of every other node of the index."""
    io_index = helpers.load_stage("io_index.py", "_io_index_sq1b",
                                  os.path.join(REPO, "scripts"))
    _, own = io_index.stage_io(STAGE)
    assert own, "09f has no outputs in the index"
    for stage in io_index.MODULES:
        if stage == STAGE:
            continue
        _, out = io_index.stage_io(stage)
        assert not (own & out), f"{stage} also writes {sorted(own & out)}"


def test_09f_is_a_node_of_the_data_flow_diagram():
    with open(os.path.join(REPO, "docs", "data_flow.md"), encoding="utf-8") as fh:
        text = fh.read()
    assert f"S_{STAGE}" in text


# =============================================================
# 3. ACS: 04's download, 06's merge, on the prefixed names
# =============================================================

def _fake_acs_table(table: str, n: int = 6) -> pd.DataFrame:
    """Return a synthetic ACS table in 04's layout.

    Parameters
    ----------
    table : str
        "B19013" for the median table; any other name gives the B19001
        bins.
    n : int, default 6
        Number of tracts; for B19013 the last median is NaN.

    Returns
    -------
    pandas.DataFrame
        One row per tract with 04's key columns.
    """
    fips = [f"0100100{i:04d}" for i in range(n)]
    base = pd.DataFrame({"fips11": fips, "name": "Tract", "state_abbr": "AL",
                         "analysis_year": 2020, "acs_vintage": 2020, "state_fips": "01",
                         "county_fips": "001", "tract_fips": [f[5:] for f in fips]})
    if table == "B19013":
        base["median_hh_income"] = [50_000.0] * (n - 1) + [np.nan]
        base["median_hh_income_moe"] = 5_000.0
    else:
        import core_stats
        for c in core_stats.B19001_COLS:
            base[c] = 10.0
        base["hh_total"] = 10.0 * len(core_stats.B19001_COLS)
    return base


@pytest.fixture()
def fake_download(m, monkeypatch):
    """Replace 04's download with one that writes a synthetic table.

    Parameters
    ----------
    m : module
        The loaded stage.
    monkeypatch : pytest.MonkeyPatch
        The pytest fixture.

    Returns
    -------
    list of tuple
        One entry per call: table, vintage, State count, file name and
        analysis year.
    """
    calls = []

    def fake(table, vintage, states, out_path, api_key=None, *, analysis_year=None,
             dataset=None, allow_missing_states=False):
        calls.append((table, vintage, len(states), os.path.basename(out_path), analysis_year))
        _fake_acs_table(table).to_parquet(out_path, index=False)
        return []

    monkeypatch.setattr(m._ACS, "download_table_for_vintage", fake)
    return calls


def test_ensure_acs_downloads_both_tables_under_the_prefixed_names(m, tmp_path, fake_download):
    recs = m.ensure_acs(str(tmp_path), force=False)
    assert fake_download == [
        ("B19013", 2020, 51, "sq1_benchmark_acs_B19013_2020.parquet", 2020),
        ("B19001", 2020, 51, "sq1_benchmark_acs_B19001_2020.parquet", 2020)]
    assert sorted(os.listdir(tmp_path)) == [
        "sq1_benchmark_acs_B19001_2020.parquet", "sq1_benchmark_acs_B19013_2020.parquet",
        "sq1_benchmark_acs_retrieval_2020.json"]
    for rec in recs.values():
        assert rec["action"] == "downloaded" and len(rec["sha256"]) == 64
        assert rec["retrieval_started_utc"] and rec["retrieval_finished_utc"]


def test_ensure_acs_keeps_existing_tables_and_force_downloads_again(m, tmp_path,
                                                                    fake_download):
    m.ensure_acs(str(tmp_path), force=False)
    n = len(fake_download)
    recs = m.ensure_acs(str(tmp_path), force=False)
    assert len(fake_download) == n
    assert {r["action"] for r in recs.values()} == {"kept"}
    assert all("retrieval_finished_utc" in r for r in recs.values())
    m.ensure_acs(str(tmp_path), force=True)
    assert len(fake_download) == n + 2


def test_the_acs_frame_is_06s_merge_and_filter(m, tmp_path, fake_download):
    m.ensure_acs(str(tmp_path), force=False)
    acs, raw_income, log = m.build_acs_frame(str(tmp_path))
    assert len(raw_income) == 6 and len(acs) == 5           # 06's Filter 1 removed one
    assert log[0][0] == "1" and log[0][2] == 1
    assert set(acs["acs_vintage_source"]) == {2020}
    assert bool(acs["fiar_level_valid"].all()) and not bool(acs["acs_vintage_reused"].any())


# =============================================================
# 4. STATISTICS: 09's builders, deterministic
# =============================================================

def _matched_frame(n: int = 40) -> pd.DataFrame:
    """Return a synthetic matched tract frame in 07's layout.

    Parameters
    ----------
    n : int, default 40
        Number of tracts, spread over eight counties of state 01.

    Returns
    -------
    pandas.DataFrame
        One row per tract with premiums, income and the B19001 bins.
    """
    import core_stats
    rng = np.random.default_rng(7)
    df = pd.DataFrame({
        "fips11": [f"01{(i % 8) + 1:03d}{i:06d}" for i in range(n)],
        "state_fips": "01", "propertyState": "AL", "analysis_year": 2020,
        "n_policies": rng.integers(10, 60, n),
        "mean_premium": rng.uniform(400, 1500, n),
        "median_premium": rng.uniform(400, 1400, n),
        "share_with_contents": 0.8, "share_RR2": 0.0,
        "median_hh_income": rng.uniform(40_000, 120_000, n)})
    for c in core_stats.B19001_COLS:
        df[c] = 5.0
    df["hh_total"] = 5.0 * len(core_stats.B19001_COLS)
    df["counting_unit"] = "policies in force at 2020-12-31"
    df["income_vintage_rescued"] = False
    df["vintage_topology"] = "direct_match"
    df["income_basis"] = "B19013 (B19013_001E)"
    df["fiar_level_valid"] = True
    return df


def _coverage(n: int) -> dict[str, float]:
    """Return a fixed policy-level premium and coverage record.

    Parameters
    ----------
    n : int
        Policy count of the record.

    Returns
    -------
    dict
        The fields 09's benchmark comparison reads.
    """
    return {"n_policies": float(n), "policy_level_median_premium": 700.0,
            "policy_level_mean_premium": 800.0,
            "policy_level_median_building_coverage": 250_000.0,
            "policy_level_mean_building_coverage": 220_000.0,
            "policy_level_median_total_coverage": 350_000.0,
            "share_policies_at_building_limit": 0.7, "share_policies_with_contents": 0.8}


def _statistics(m, n_boot: int = 60):
    """Run the stage's statistics on the synthetic frame.

    Parameters
    ----------
    m : module
        The loaded stage.
    n_boot : int, default 60
        Bootstrap draws.

    Returns
    -------
    df : pandas.DataFrame
        The FIAR tract frame.
    tables : dict
        The tables from build_statistics.
    """
    m._SQ1.set_income_basis("B19013")
    df = m.build_fiar_frame(_matched_frame())
    unmatched = pd.DataFrame({"year": [2020], "fips11": ["01001999999"], "n_policies": [12],
                              "category": ["vintage_requires_allocation"]})
    primary = m._SQ1.build_distribution_table(df, 2024, n_boot=n_boot, seed=1)
    return df, m.build_statistics(
        df, {"n_tracts_raw": 50, "n_policies_raw": int(df["n_policies"].sum()) + 100},
        unmatched, _coverage(int(df["n_policies"].sum())), _coverage(int(df["n_policies"].sum())),
        {2016: 240.007, 2020: 258.811}, primary, n_boot=n_boot, seed=42)


def test_the_statistics_are_deterministic(m):
    _, a = _statistics(m)
    _, b = _statistics(m)
    for key in ("audit", "distribution", "benchmark", "comparison"):
        pd.testing.assert_frame_equal(a[key], b[key])


def test_table_02_has_09s_columns_and_table_01_the_pre_reform_label(m):
    df, t = _statistics(m)
    ref = m._SQ1.build_distribution_table(df, 2020, n_boot=60, seed=42)
    assert list(t["distribution"].columns) == list(ref.columns)
    assert set(t["audit"]["year_description"]) == {m.YEAR_LABEL}


def test_the_sample_text_states_no_cross_year_retention_and_09s_is_untouched(m):
    """Tables 01-03 carry the single-year text; 09's module text never changes."""
    before = m._SQ1.SAMPLE_DEFINITION
    _, t = _statistics(m)
    for key, col in (("audit", "sample"), ("distribution", "sample_definition"),
                     ("benchmark", "project_sample")):
        texts = set(t[key][col])
        assert len(texts) == 1, (key, texts)
        text = texts.pop()
        assert "single snapshot year 2020, no cross-year retention" in text, key
        assert "cross-year rescue" not in text, key
    assert m._SQ1.SAMPLE_DEFINITION == before


def test_the_sample_text_is_sq1_cores_with_the_single_year_clause(m):
    """The text is sq1_core.sample_definition with 09f's clause.

    The default path still carries 09's cross-year clause.
    """
    _, t = _statistics(m)
    assert set(t["audit"]["sample"]) == {m.sample_definition()}
    default = m._SQ1.core.sample_definition(
        m._SQ1.BASIS, min_policies=10, in_force_mode=m._SQ1.IN_FORCE_MODE,
        snapshot_month_day=m._SQ1.IN_FORCE_SNAPSHOT_MONTH_DAY,
        exclude_cancelled=m._SQ1.EXCLUDE_CANCELLED_AT_SNAPSHOT)
    assert "(cross-year rescue: retained if the floor is cleared in any analysis year)" \
        in default
    assert m.sample_definition() == default.replace(
        "(cross-year rescue: retained if the floor is cleared in any analysis year)",
        "(single snapshot year 2020, no cross-year retention)")


def test_table_03_drops_the_h1_verdict_and_09_keeps_it(m):
    """2020 is a benchmark, not an H1 test; 09's own table is unchanged."""
    df, t = _statistics(m)
    assert "h1_verdict_this_benchmark" not in t["benchmark"].columns
    cov = _coverage(int(df["n_policies"].sum()))
    full = m._SQ1.build_benchmark_comparison(df, 2020, cov, cov, {2016: 240.007, 2020: 258.811},
                                             n_boot=60, seed=42)
    assert "h1_verdict_this_benchmark" in full.columns
    assert list(t["benchmark"].columns) == [c for c in full.columns
                                            if c != "h1_verdict_this_benchmark"]


def test_every_other_tract_gets_a_cause_row(m):
    """Each tract 07 leaves as "other" is listed with its cause.

    The Alaska tract has the established cause; an unknown one says so.
    """
    unmatched = pd.DataFrame({
        "fips11": ["02261000300", "99999999999", "01001000100"],
        "category": ["other", "other", "suppressed"], "n_policies": [11, 3, 20],
        "vintage_topology": [pd.NA, pd.NA, pd.NA],
        "vintage_unrescued_reason": [pd.NA, pd.NA, pd.NA]})
    agg = pd.DataFrame({"fips11": ["a", "b"], "n_policies": [10, 20]})
    out = m.build_attrition({"raw_in_force_rows": 100, "owner_sfh_rows": 90}, [], agg, [],
                            unmatched, pd.DataFrame({"n_policies": [10]}))
    causes = out[out["section"] == "other (cause)"].set_index("step")
    assert list(causes.index) == ["02261000300", "99999999999"]
    assert "Valdez-Cordova" in causes.loc["02261000300", "description"]
    assert "many_to_many" in causes.loc["02261000300", "description"]
    assert causes.loc["99999999999", "description"] == "cause not established"
    assert int(causes.loc["02261000300", "policies"]) == 11


def test_table_05_sets_the_years_side_by_side_without_a_difference(m):
    _, t = _statistics(m)
    cols = list(t["comparison"].columns)
    assert "estimate_2020" in cols and "estimate_2024" in cols
    assert not [c for c in cols if re.search(r"diff|delta|change", c)], cols


# =============================================================
# 5. OUTPUT, MANIFEST, PRIMARY-ONLY
# =============================================================

def test_write_outputs_writes_exactly_its_targets(m, tmp_path):
    df, t = _statistics(m)
    t["attrition"] = pd.DataFrame({"section": ["x"], "tracts": [1], "policies": [1]})
    written = m.write_outputs(str(tmp_path), str(tmp_path), t, df)
    on_disk = sorted(os.path.relpath(os.path.join(d, f), tmp_path).replace("\\", "/")
                     for d, _, fs in os.walk(tmp_path) for f in fs)
    assert on_disk == sorted(written)
    expected = [p for p in m.output_paths(str(tmp_path))
                if "data/raw/" not in p and not p.endswith("manifest.json")]
    assert on_disk == sorted(expected)


def test_the_manifest_hashes_every_declared_input(m, tmp_path):
    rel = sorted(os.path.relpath(i.path, str(tmp_path)).replace("\\", "/")
                 for i in m.stage_inputs(str(tmp_path)) if i.path != m.NFIP_PATH)
    assert rel == ["data/raw/tab20_tract20_tract10_natl.txt",
                   "data/reference/cpi_u_reference.csv",
                   "output/tables/sq1/primary/02_fiar_distribution_2024.csv"]
    assert any(i.path == m.NFIP_PATH for i in m.stage_inputs(str(tmp_path)))
    assert "input_paths=[i.path for i in inputs]" in _source()


def test_09f_is_primary_only(m, monkeypatch):
    import core_io
    assert STAGE in core_io.PRIMARY_ONLY_STAGES
    src = _source()
    main_block = src[src.index('if __name__ == "__main__":'):]
    assert main_block.index(f'core_io.require_primary_run("{STAGE}")') < \
        main_block.index("core_io.Tee(")
    monkeypatch.setenv("FIA_PAIR", "2024_2025")
    monkeypatch.setattr(m.core_io, "validate_inputs",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("read")))
    with pytest.raises(SystemExit, match="not defined for pass 2024_2025"):
        m.main()


def test_09f_binds_07s_checked_wrapper_once():
    src = _source()
    assert len(re.findall(r"^_in_force_sql = _MATCH\.in_force_sql_checked$", src, re.M)) == 1
    assert "_MATCH.in_force_predicate(" not in src
    assert "policyTerminationDate" not in src      # no restated in-force condition


if __name__ == "__main__":                          # pragma: no cover
    sys.exit(pytest.main([__file__, "-q"]))
