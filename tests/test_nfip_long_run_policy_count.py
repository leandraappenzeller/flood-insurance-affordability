"""test_nfip_long_run_policy_count.py - 15's national policies-in-force series

COVERS    15_nfip_long_run_policy_count.{_in_force_sql, add_derived_columns,
          bridge_table, gate_verdicts, local_series, OpenFemaClient._get,
          fema_published_pif, long_run_table, draw_long_run,
          write_sfh_premium_figure} and its constants
PINS      -
FIXTURES  mod, source, series, synthetic, synth_result
DATA      reads tracked output/ tables and data/reference/ files
REGISTER  F-105; CL-4.12; F-127; D4.4; FIG-LR; FIG-PR2

PURPOSE
-------
15_nfip_long_run_policy_count.py reports a single headline number per year, and
almost every way of getting that number wrong produces a plausible-looking one.
Counting rows instead of insured units understates the national stock by about
20%; de-duplicating on a field that is not a policy key would understate it
again; emitting zeros for 2000-2008 would turn "FEMA does not hold these
records" into "the NFIP had no policies"; and computing 2025 from a
right-censored extract would report a 30% collapse that did not happen.

None of those failures announces itself in the output, so they are asserted
here instead.

WHAT IS TESTED
--------------
  * the series starts in 2009 because the data start there, and pre-2009 is
    documented as unobservable rather than emitted as zero;
  * the headline is SUM(policyCount) and the row count is carried only as a
    diagnostic;
  * the snapshot boundaries — termination and cancellation — behave exactly as
    the canonical predicate says, tested on synthetic records built to sit on
    the boundary;
  * records with policyCount > 1 survive, and identical records are not
    collapsed;
  * 2025 is taken from the local extract like every other year (author decision
    2026-10-05, F-105), and is published only behind two local-vs-API checks,
    at 2024-12-31 and 2025-12-31, whose threshold was fixed before the
    comparison; without an API answer it is NA, not a number;
  * the year-over-year and index arithmetic is exact;
  * no historical owner-occupied-SFH series is produced;
  * the stage writes nowhere near the frozen figure pipeline or the SQ1-SQ3
    output trees.

The boundary and counting tests run against a small synthetic parquet built in
tmp_path, not against the 4.7 GB extract: the property under test is the
predicate's behaviour at a boundary, and a fixture that puts records exactly on
it tests that far more sharply than a national aggregate ever could.

RUN
---
  python -m pytest tests/test_nfip_long_run_policy_count.py -v
"""

from __future__ import annotations

import importlib.util
import os
import sys

import pandas as pd
import pytest

_TESTS = os.path.dirname(os.path.abspath(__file__))
_REPO = os.path.dirname(_TESTS)
_SRC = os.path.join(_REPO, "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

MODULE = "15_nfip_long_run_policy_count.py"
OUT_DIR = os.path.join(_REPO, "output", "tables", "pipeline", "nfip_long_run")
SERIES_CSV = os.path.join(OUT_DIR, "nfip_policies_in_force_2009_2025.csv")


@pytest.fixture(scope="module")
def mod():
    """15_nfip_long_run_policy_count.py, loaded once for the module."""
    spec = importlib.util.spec_from_file_location(
        "_longrun_stage", os.path.join(_SRC, MODULE))
    assert spec is not None and spec.loader is not None
    m = importlib.util.module_from_spec(spec)
    sys.modules["_longrun_stage"] = m
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def source(mod) -> str:
    """The stage's source text."""
    with open(os.path.join(_SRC, MODULE), encoding="utf-8") as fh:
        return fh.read()


@pytest.fixture
def series() -> pd.DataFrame:
    """The committed national series (skipped when not built)."""
    if not os.path.exists(SERIES_CSV):
        pytest.skip(f"{SERIES_CSV} not built yet; run the stage first")
    return pd.read_csv(SERIES_CSV)


# =============================================================
# A synthetic extract, built to sit ON the boundaries
# =============================================================

@pytest.fixture
def synthetic(tmp_path) -> str:
    """Records chosen so that every one of them tests a decision.

    Snapshot under test is 2020-12-31.
    """
    D = pd.Timestamp
    rows = [
        # --- termination boundary -------------------------------------
        # terminates exactly ON the snapshot: NOT in force (the rule is
        # strictly-after, because a term ending that day provides no cover on it)
        dict(tag="term_on_snapshot", eff=D("2020-01-01"), term=D("2020-12-31"),
             canc=None, pc=1, st="FL"),
        # terminates one day after: in force
        dict(tag="term_after_snapshot", eff=D("2020-01-01"), term=D("2021-01-01"),
             canc=None, pc=1, st="FL"),
        # --- effective boundary ---------------------------------------
        dict(tag="eff_on_snapshot", eff=D("2020-12-31"), term=D("2021-12-31"),
             canc=None, pc=1, st="FL"),
        dict(tag="eff_after_snapshot", eff=D("2021-01-01"), term=D("2022-01-01"),
             canc=None, pc=1, st="FL"),
        # --- cancellation boundary ------------------------------------
        # cancelled exactly ON the snapshot: excluded
        dict(tag="cancelled_on_snapshot", eff=D("2020-01-01"), term=D("2021-01-01"),
             canc=D("2020-12-31"), pc=1, st="TX"),
        # cancelled after the snapshot: still in force at it
        dict(tag="cancelled_after_snapshot", eff=D("2020-01-01"), term=D("2021-01-01"),
             canc=D("2021-06-01"), pc=1, st="TX"),
        # --- the counting unit ----------------------------------------
        # one row, many insured units (an RCBAP-shaped record)
        dict(tag="condo_master", eff=D("2020-06-01"), term=D("2021-06-01"),
             canc=None, pc=250, st="FL"),
        # --- de-duplication ------------------------------------------
        # two byte-identical in-force records: both must count
        dict(tag="dup_a", eff=D("2020-03-01"), term=D("2021-03-01"),
             canc=None, pc=1, st="PR"),
        dict(tag="dup_b", eff=D("2020-03-01"), term=D("2021-03-01"),
             canc=None, pc=1, st="PR"),
    ]
    df = pd.DataFrame([{
        "policyEffectiveDate": r["eff"],
        "policyTerminationDate": r["term"],
        "cancellationDateOfFloodPolicy": r["canc"],
        "policyCount": r["pc"],
        "propertyState": r["st"],
        "occupancyType": 11,
    } for r in rows])
    for c in ("policyEffectiveDate", "policyTerminationDate",
              "cancellationDateOfFloodPolicy"):
        df[c] = pd.to_datetime(df[c])
    path = tmp_path / "synthetic.parquet"
    df.to_parquet(path, index=False)
    return str(path).replace("\\", "/")


@pytest.fixture
def synth_result(mod, synthetic) -> pd.DataFrame:
    """local_series on the synthetic extract for 2020."""
    import duckdb
    con = duckdb.connect()
    return mod.local_series(con, synthetic, [2020])


# =============================================================
# A — the series starts in 2009, because the data do
# =============================================================

def test_first_observable_year_is_2009(mod) -> None:
    assert mod.FIRST_OBSERVABLE_YEAR == 2009
    assert mod.REQUESTED_YEARS[0] == 2009
    reason = mod.FIRST_OBSERVABLE_REASON.lower()
    assert "2009" in reason and "openfema" in reason, (
        "the 2009 start must be justified by the source's declared coverage, not "
        "left as a bare constant")


def test_the_unobservable_years_are_named(mod) -> None:
    assert tuple(mod.NOT_OBSERVABLE_YEARS) == tuple(range(2000, 2009))


# =============================================================
# B — no fake zeroes before 2009
# =============================================================

def test_no_pre_2009_rows_at_all(series) -> None:
    early = series[series.year < 2009]
    assert early.empty, (
        f"the series contains {len(early)} row(s) before 2009. A zero there would "
        f"read as 'the NFIP had no policies', when the fact is that FEMA does not "
        f"hold the records.")


def test_pre_2009_status_is_documented_in_the_output(series) -> None:
    assert "pre_2009_status" in series.columns
    assert (series.pre_2009_status
            == "NOT OBSERVABLE FROM OPENFEMA MICRODATA").all()


# =============================================================
# C, D — the counting unit
# =============================================================

def test_headline_counting_method_is_sum_policycount(series) -> None:
    assert (series.counting_method == "SUM(policyCount)").all()


def test_row_count_is_carried_but_is_not_the_headline(series) -> None:
    obs = series[series.policies_in_force.notna()]
    assert "active_rows" in series.columns, "the row count must still be reported"
    assert (obs.policies_in_force > obs.active_rows).all(), (
        "policies_in_force equals or falls below the row count in some year, which "
        "means the headline has become COUNT(*)")
    assert (obs.policies_per_active_row > 1).all()


def test_sum_policycount_counts_units_not_rows(synth_result) -> None:
    """The condo master record contributes 250 units from one row."""
    total = synth_result.policies_in_force.sum()
    rows = synth_result.active_rows.sum()
    # In force at 2020-12-31: term_after, eff_on, cancelled_after, condo_master,
    # dup_a, dup_b. Excluded: term_on_snapshot, eff_after, cancelled_on_snapshot.
    assert rows == 6, f"expected 6 in-force rows in the fixture, got {rows}"
    assert total == 255, (
        f"expected 255 insured units (5 singles + one 250-unit master), got {total}")


# =============================================================
# E — policyCount > 1 records are preserved, never filtered
# =============================================================

def test_policycount_gt_1_records_are_not_dropped(synth_result) -> None:
    fl = synth_result[synth_result.propertyState == "FL"]
    assert int(fl.policies_in_force.iloc[0]) == 252, (
        "the 250-unit master policy was dropped or collapsed; it must be counted "
        "as the units it insures")


# =============================================================
# F, G — the snapshot boundaries
# =============================================================

def test_termination_on_the_snapshot_is_not_in_force(synth_result, mod, synthetic) -> None:
    import duckdb
    con = duckdb.connect()
    pred = mod._in_force_sql(2020)
    got = con.execute(
        f"SELECT COUNT(*) FROM read_parquet('{synthetic}') "
        f"WHERE ({pred}) AND policyTerminationDate = DATE '2020-12-31'").fetchone()[0]
    assert got == 0, (
        "a policy whose term ends ON the snapshot date was counted as in force. "
        "The canonical rule is strictly-after: that term provides no cover on the "
        "snapshot day.")


def test_termination_after_the_snapshot_is_in_force(mod, synthetic) -> None:
    import duckdb
    con = duckdb.connect()
    pred = mod._in_force_sql(2020)
    got = con.execute(
        f"SELECT COUNT(*) FROM read_parquet('{synthetic}') "
        f"WHERE ({pred}) AND policyTerminationDate = DATE '2021-01-01'").fetchone()[0]
    assert got == 2, f"expected the two terms ending 2021-01-01 to be in force, got {got}"


def test_effective_on_the_snapshot_is_in_force(mod, synthetic) -> None:
    import duckdb
    con = duckdb.connect()
    pred = mod._in_force_sql(2020)
    got = con.execute(
        f"SELECT COUNT(*) FROM read_parquet('{synthetic}') "
        f"WHERE ({pred}) AND policyEffectiveDate = DATE '2020-12-31'").fetchone()[0]
    assert got == 1, "a policy effective ON the snapshot date must be in force"


def test_cancellation_boundary_follows_the_canonical_rule(mod, synthetic) -> None:
    import duckdb

    from config import EXCLUDE_CANCELLED_AT_SNAPSHOT
    if not EXCLUDE_CANCELLED_AT_SNAPSHOT:
        pytest.skip("cancellation exclusion is disabled in config")
    con = duckdb.connect()
    pred = mod._in_force_sql(2020)
    on = con.execute(
        f"SELECT COUNT(*) FROM read_parquet('{synthetic}') "
        f"WHERE ({pred}) AND cancellationDateOfFloodPolicy = DATE '2020-12-31'"
    ).fetchone()[0]
    after = con.execute(
        f"SELECT COUNT(*) FROM read_parquet('{synthetic}') "
        f"WHERE ({pred}) AND cancellationDateOfFloodPolicy = DATE '2021-06-01'"
    ).fetchone()[0]
    assert on == 0, "a policy cancelled ON the snapshot date must be excluded"
    assert after == 1, "a policy cancelled AFTER the snapshot was in force at it"


# =============================================================
# H — no de-duplication
# =============================================================

def test_identical_records_are_both_counted(synth_result) -> None:
    pr = synth_result[synth_result.propertyState == "PR"]
    assert int(pr.active_rows.iloc[0]) == 2, (
        "two byte-identical in-force records collapsed to one. There is no policy "
        "identifier in the redacted data, so collapsing them would invent a key "
        "that does not exist.")
    assert int(pr.policies_in_force.iloc[0]) == 2


# =============================================================
# I, J — 2025 and the source-vintage gate
# =============================================================


def test_2025_comes_from_the_extract_behind_both_checks(series) -> None:
    """The rule of 2026-10-05 (F-105), on the published series: 2025 carries a
    number only from the local extract, and only after both local-vs-API checks
    passed; otherwise it is NA and marked INCOMPLETE SOURCE. Reads the tracked
    series, so it describes the last run of 15 (F-127: re-run 15 first)."""
    row = series[series.year == 2025]
    if row.empty:
        pytest.skip("2025 not present in this build")
    r = row.iloc[0]
    if r.completeness_status == "COMPLETE":
        assert r.data_source == "local OpenFEMA v2 parquet extract", (
            f"2025 is published from {r.data_source!r}; since 2026-10-05 every "
            "year comes from the local extract.")
        assert "2024-12-31" in r.notes and "2025-12-31" in r.notes, (
            "a published 2025 must name the two local-vs-API checks it passed")
    else:
        assert pd.isna(r.policies_in_force), (
            "2025 is marked incomplete but still carries a number; an incomplete "
            "source must yield NA, never a value.")
        assert r.completeness_status == "INCOMPLETE SOURCE"


def test_both_check_dates_gate_2025(mod) -> None:
    """gate_verdicts reads the bridge at BOTH check dates: a pass, a fail, and
    no API row (None, so 2025 is withheld) are told apart."""
    assert mod.GATE_YEARS == (2024, 2025)
    local = pd.DataFrame([
        {"year": 2024, "snapshot_date": "2024-12-31",
         "policies_in_force": 4_698_874, "active_rows": 3_633_372},
        {"year": 2025, "snapshot_date": "2025-12-31",
         "policies_in_force": 4_600_000, "active_rows": 3_600_000}])
    api = local.copy()
    api.loc[api.year == 2025, "policies_in_force"] = 4_800_000      # +4.3%
    assert mod.gate_verdicts(mod.bridge_table(local, api)) == {2024: True, 2025: False}
    assert mod.gate_verdicts(mod.bridge_table(local, local)) == {2024: True, 2025: True}
    assert mod.gate_verdicts(mod.bridge_table(local, api[api.year == 2024])) == {
        2024: True, 2025: None}
    assert mod.gate_verdicts(pd.DataFrame()) == {2024: None, 2025: None}
    assert list(mod.bridge_table(local, local).is_gate_year) == [True, True]


def test_the_vintage_gate_threshold_was_fixed_in_advance(mod) -> None:
    assert isinstance(mod.VINTAGE_BRIDGE_MAX_ABS_PCT, float)
    assert mod.VINTAGE_BRIDGE_YEAR == 2024
    rationale = mod.VINTAGE_BRIDGE_RATIONALE.lower()
    assert "before" in rationale, (
        "the gate must record that it was fixed before the comparison, or it is "
        "just a threshold chosen to fit the answer")


def test_the_gate_rejects_a_material_vintage_difference(mod) -> None:
    """The gate must actually bite — a gate that always passes is decoration."""
    local = pd.DataFrame([{"year": 2024, "snapshot_date": "2024-12-31",
                           "policies_in_force": 4_698_874, "active_rows": 3_633_372}])
    api = pd.DataFrame([{"year": 2024, "snapshot_date": "2024-12-31",
                         "policies_in_force": 4_900_000, "active_rows": 3_700_000}])
    b = mod.bridge_table(local, api)
    assert not bool(b.iloc[0].gate_passed), (
        "a 4% vintage difference passed the gate; the gate is not doing anything")

    api_close = api.copy()
    api_close["policies_in_force"] = 4_698_000       # -0.019%
    b2 = mod.bridge_table(local, api_close)
    assert bool(b2.iloc[0].gate_passed)


# =============================================================
# K, L — the arithmetic
# =============================================================

def test_yoy_and_index_are_exact(mod) -> None:
    df = pd.DataFrame([
        {"year": 2009, "snapshot_date": "2009-12-31",
         "policies_in_force": 5_000_000, "active_rows": 4_000_000},
        {"year": 2010, "snapshot_date": "2010-12-31",
         "policies_in_force": 4_500_000, "active_rows": 3_600_000},
        {"year": 2011, "snapshot_date": "2011-12-31",
         "policies_in_force": 4_950_000, "active_rows": 3_900_000},
    ])
    out = mod.add_derived_columns(df).set_index("year")
    assert pd.isna(out.at[2009, "yoy_absolute_change"])
    assert out.at[2010, "yoy_absolute_change"] == -500_000
    assert out.at[2010, "yoy_pct_change"] == pytest.approx(-10.0)
    assert out.at[2011, "yoy_absolute_change"] == 450_000
    assert out.at[2011, "yoy_pct_change"] == pytest.approx(10.0)
    assert out.at[2009, "index_2009_100"] == pytest.approx(100.0)
    assert out.at[2010, "index_2009_100"] == pytest.approx(90.0)
    assert out.at[2011, "index_2009_100"] == pytest.approx(99.0)


def test_index_base_year_is_2009_in_the_built_series(series) -> None:
    base = series[series.year == mod_index_base()]
    assert not base.empty
    assert float(base.iloc[0].index_2009_100) == pytest.approx(100.0)


def mod_index_base() -> int:
    """The year the series is indexed on (2009)."""
    return 2009


def test_yoy_is_consistent_with_the_published_levels(series) -> None:
    """A reader who re-derives the change from the level columns gets the same
    number the change column reports."""
    obs = series[series.policies_in_force.notna()].sort_values("year")
    lvl = obs.policies_in_force.astype(float).tolist()
    yoy = obs.yoy_pct_change.tolist()
    for i in range(1, len(lvl)):
        if pd.isna(yoy[i]):
            continue
        assert yoy[i] == pytest.approx(100 * (lvl[i] - lvl[i - 1]) / lvl[i - 1], abs=1e-3)


# =============================================================
# N, O — blast radius
# =============================================================

def test_the_stage_writes_only_to_its_own_trees(mod) -> None:
    assert mod.OUT_DIR == os.path.join("output", "tables", "pipeline", "nfip_long_run")
    assert mod.FIG_DIR == os.path.join("output", "figures", "diagnostics")
    assert mod.LOG_PATH.startswith(os.path.join("output", "logs"))
    assert mod.OUT_MANIFEST.startswith(os.path.join("output", "tables", "pipeline",
                                                    "nfip_long_run"))


def test_the_diagnostic_figure_lands_in_the_diagnostics_tree(mod) -> None:
    assert "diagnostics" in mod.FIG_DIR


def test_the_two_stock_figure_names_are_pinned(mod) -> None:
    assert mod.FIG_FILES == ("nfip_policies_in_force_2009_2025.png",
                             "nfip_policies_in_force_2009_2025_plain.png")


def test_config_nfip_path_is_neither_imported_nor_repaired(mod, source) -> None:
    """The stale constant is 00_nfip_data_load's business. This stage resolves the
    extract itself rather than repairing a file it has no reason to edit — so it
    may EXPLAIN the situation in prose, but must not import or depend on it."""
    assert not hasattr(mod, "NFIP_PATH"), (
        "the stage imported config.NFIP_PATH, which points at a directory that "
        "does not exist on this machine")
    import re
    code = "\n".join(ln for ln in source.splitlines()
                     if not ln.lstrip().startswith("#"))
    assert not re.search(r"^\s*from config import[^\n]*NFIP_PATH", code, re.M)
    assert mod.RAW_RELPATH.endswith("FimaNfipPoliciesV2.parquet")


# =============================================================
# The estimand is stated, not left to be inferred
# =============================================================


def test_scope_columns_report_both_jurisdiction_definitions(series) -> None:
    for c in ("policies_in_force_50_states_dc", "policies_in_force_territories"):
        assert c in series.columns, (
            f"{c} missing: an all-jurisdiction total must never be published "
            f"without the 50-states-plus-DC alternative beside it.")


# =============================================================
# D4.4: THE API RETRY CATCHES NETWORK FAILURES ONLY
# =============================================================

def _client(mod, tmp_path, monkeypatch, fail):
    calls = []

    def urlopen(req, timeout):
        calls.append(req)
        raise fail
    monkeypatch.setattr(mod.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(mod.time, "sleep", lambda s: None)
    return mod.OpenFemaClient(str(tmp_path / "cache.json")), calls


def test_a_network_failure_is_retried_then_reported(mod, tmp_path, monkeypatch) -> None:
    client, calls = _client(mod, tmp_path, monkeypatch,
                            mod.urllib.error.URLError("connection reset"))
    with pytest.raises(RuntimeError, match="failed after"):
        client._get({"$top": "1"})
    assert len(calls) == mod.API_TRIES


def test_a_programming_error_in_the_request_is_not_retried(mod, tmp_path,
                                                            monkeypatch) -> None:
    client, calls = _client(mod, tmp_path, monkeypatch, TypeError("bad argument"))
    with pytest.raises(TypeError, match="bad argument"):
        client._get({"$top": "1"})
    assert len(calls) == 1


# =============================================================
# FIG-LR: policies in force 1978-2025
# =============================================================

FEMA_REF = os.path.join(_REPO, "data", "reference", "fema_policies_in_force_1978_2018.csv")
EVENTS_REF = os.path.join(_REPO, "data", "reference", "nfip_reform_events.csv")


@pytest.fixture
def long_run(mod, series) -> pd.DataFrame:
    """long_run_table on the reference file and the committed series."""
    return mod.long_run_table(pd.read_csv(FEMA_REF), series)


def test_fema_published_pif_has_one_home(mod, source) -> None:
    """FIG-LR (D4.2, one home per value): the validation counts are the reference
    file's 2009-2018 rows, and no count is typed in the stage."""
    ref = pd.read_csv(FEMA_REF).set_index("year")["policies_in_force"]
    assert mod.FEMA_PUBLISHED_PIF == {y: int(ref[y]) for y in range(2009, 2019)}
    for value in ref.loc[2009:2018]:
        assert str(int(value)) not in source


def test_long_run_table_fema_rows_equal_the_reference(long_run) -> None:
    """1978-2008 is FEMA's published count, row for row; 2009-2018 carries FEMA's
    count beside the stage's own as fema_published."""
    ref = pd.read_csv(FEMA_REF).set_index("year")["policies_in_force"]
    fema = long_run[long_run["source"] == "FEMA"].set_index("year")
    assert list(fema.index) == list(range(1978, 2009))
    assert (fema["policies_in_force"] == ref.loc[1978:2008]).all()
    overlap = long_run.set_index("year").loc[2009:2018, "fema_published"]
    assert (overlap == ref.loc[2009:2018]).all()
    assert long_run.set_index("year")["fema_published"].drop(range(2009, 2019)).isna().all()


def test_plotted_values_equal_the_two_sources(mod, series, long_run) -> None:
    """The one line is FEMA's reference counts for 1978-2008 and the stage's own
    series for 2009-2025, joined without any adjustment."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    mod.draw_long_run(ax, long_run, mod.read_reform_events(EVENTS_REF))
    (line,) = [ln for ln in ax.get_lines() if ln.get_gid() == "policies_in_force"]
    plotted = [round(v * 1e6) for v in line.get_ydata()]
    plt.close(fig)
    ref = pd.read_csv(FEMA_REF).set_index("year")["policies_in_force"]
    own = series.set_index("year")["policies_in_force"]
    expected = [int(ref[y]) for y in range(1978, 2009)] + [int(own[y]) for y in range(2009, 2026)]
    assert plotted == expected


def test_every_event_has_a_date_label_and_source() -> None:
    """The reform events file: a full or month-precision date, a short label and
    a source per row; the two period boundaries are BW-12 and Risk Rating 2.0."""
    events = pd.read_csv(EVENTS_REF, dtype=str, keep_default_na=False)
    assert events["date"].str.fullmatch(r"\d{4}-\d{2}(-\d{2})?").all()
    assert (events["short_label"] != "").all() and (events["source"] != "").all()
    bounds = events[events["period_boundary"] != ""].set_index("short_label")
    assert bounds["period_boundary"].to_dict() == {"BW-12": "start of Part 2",
                                                   "Risk Rating 2.0": "start of Part 3"}


def test_the_long_run_figure_is_hashed_in_the_manifest(source) -> None:
    """F-50: main appends the long-run figure to fig_written, the list whose
    sha256 the manifest records under figure_sha256."""
    import ast
    main = next(n for n in ast.walk(ast.parse(source))
                if isinstance(n, ast.FunctionDef) and n.name == "main")
    hits = [n for n in ast.walk(main) if isinstance(n, ast.If)
            and "write_long_run_figure" in ast.unparse(n.test)
            and "fig_written.append(fig_path)" in ast.unparse(n)]
    assert len(hits) == 1
    assert "core_io.figure_hashes(fig_written" in ast.unparse(main)



def test_the_sfh_premium_figure_draws_the_real_median_only(mod, monkeypatch) -> None:
    """FIG-PR2: the SFH premium figure is one line, the committed table's 2024-dollar
    median at every year with a value, in the long-run layout without a no-data
    span; the nominal median is not drawn."""
    path = os.path.join(OUT_DIR, mod.SFH_PREMIUM_TABLE)
    if not os.path.exists(path):
        pytest.skip(f"{path} not built yet; run the stage first")
    tbl = pd.read_csv(path)
    seen = {}

    def capture(table, events, out, **kw):
        seen.update(table=table, kw=kw)
        return True

    events = mod.read_reform_events(EVENTS_REF)
    monkeypatch.setattr(mod, "write_long_run_figure", capture)
    mod.write_sfh_premium_figure(tbl, events, "unused.png")
    kw = seen["kw"]
    assert kw["no_data_note"] is None and kw["xlim"] == mod.SFH_PREMIUM_XLIM
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    draw = {k: v for k, v in kw.items() if k not in ("note", "no_data_note", "tick_years", "title")}
    mod.draw_long_run(ax, seen["table"], events, shade_no_data=False, **draw)
    lines = [ln for ln in ax.get_lines() if ln.get_gid()]
    plt.close(fig)
    assert [ln.get_gid() for ln in lines] == [mod.SFH_PREMIUM_REAL_COLUMN]
    obs = tbl[tbl[mod.SFH_PREMIUM_REAL_COLUMN].notna()]
    assert [float(v) for v in lines[0].get_ydata()] == list(
        obs[mod.SFH_PREMIUM_REAL_COLUMN].astype(float))
