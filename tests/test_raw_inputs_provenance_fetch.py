"""test_raw_inputs_provenance_fetch.py - the raw-input re-fetch verdicts

COVERS    scripts/raw_inputs_provenance_fetch.py
PINS      -
FIXTURES  -
DATA      synthetic only (no network, no data/raw)
REGISTER  -

PURPOSE
-------
`scripts/raw_inputs_provenance_fetch.py` decides whether a re-fetched raw input
still reproduces the file the frozen results were built on. That verdict is
what the author reads when deciding whether a Census table was revised, so the
comparison has to fail for the right reasons and — just as importantly — must
not fail for the wrong ones.

THE JUDGMENT CALL THIS FILE PINS
--------------------------------
pandas 3.0 reports text columns as `str` where 2.x reported `object`. The frozen
parquets were written under the older pandas; a fresh pull is read under the
newer one. Compared naively, every table with a text column reports
"column types: N differ" while agreeing on every value — a verdict about which
pandas wrote the file, dressed up as a verdict about the Census.

So `object`, `string` and `str` are normalised to one label for the TYPE check
only. That is a deliberate loosening, and loosening a check is exactly the kind
of decision that should be impossible to make silently, so:

  * `test_object_and_str_are_treated_as_the_same_type` pins the loosening;
  * `test_a_real_type_change_still_fails` pins its limit;
  * `test_the_value_digest_is_not_normalised` pins that the loosening does NOT
    leak into the checks that compare data — a text column whose CONTENT
    changed still fails, on the digest, where it should.

No network, no fixtures on disk: every frame is built in-process.
"""

from __future__ import annotations

import importlib.util
import os

import pandas as pd
import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(REPO_ROOT, "scripts", "raw_inputs_provenance_fetch.py")


def _load():
    spec = importlib.util.spec_from_file_location(
        "raw_inputs_provenance_fetch", SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fetch = _load()


def frame(**cols) -> pd.DataFrame:
    """A DataFrame from keyword columns."""
    return pd.DataFrame(cols)


BASE = dict(fips11=["01001020100", "01001020200", "01001020300"],
            median_hh_income=[52000.0, 61000.0, 47500.0],
            name=["Tract 1", "Tract 2", "Tract 3"])


def verdicts(old, new, key="fips11") -> dict[str, str]:
    """{check: verdict} of compare_frames on *old* and *new*."""
    rows = fetch.compare_frames(old, new, "unit test", key=key)
    return {r["check"]: r["verdict"] for r in rows}


class TestIdenticalFrames:

    def test_an_identical_frame_passes_all_six(self):
        v = verdicts(frame(**BASE), frame(**BASE))
        assert len(v) == 6
        assert set(v.values()) == {"PASS"}

    def test_row_order_does_not_matter(self):
        old = frame(**BASE)
        new = old.iloc[::-1].reset_index(drop=True)
        assert set(verdicts(old, new).values()) == {"PASS"}

    def test_column_order_does_not_matter(self):
        old = frame(**BASE)
        new = old[list(reversed(old.columns))]
        assert set(verdicts(old, new).values()) == {"PASS"}


class TestDtypeNormalisation:

    def test_object_and_str_are_treated_as_the_same_type(self):
        """The pandas 3.0 label change must not read as a Census revision."""
        old = frame(**BASE)
        new = frame(**BASE)
        old["name"] = old["name"].astype("object")
        new["name"] = new["name"].astype("str")
        assert verdicts(old, new)["column types"] == "PASS"

    def test_the_normalisation_is_recorded_in_the_note_not_hidden(self):
        old, new = frame(**BASE), frame(**BASE)
        old["name"] = old["name"].astype("object")
        new["name"] = new["name"].astype("str")
        row = next(r for r in fetch.compare_frames(old, new, "t")
                   if r["check"] == "column types")
        assert "label-only difference" in row["note"]
        assert "name" in row["note"]

    def test_a_real_type_change_still_fails(self):
        old, new = frame(**BASE), frame(**BASE)
        new["median_hh_income"] = new["median_hh_income"].astype("int64")
        assert verdicts(old, new)["column types"] == "FAIL"

    @pytest.mark.parametrize("alias", ["object", "string", "str"])
    def test_every_text_alias_normalises_to_one_label(self, alias):
        assert fetch._norm_dtype(alias) == "str"

    def test_a_numeric_dtype_is_left_alone(self):
        for d in ("int64", "float64", "int32"):
            assert fetch._norm_dtype(d) == d

    def test_the_value_digest_is_not_normalised(self):
        """A text column whose CONTENT changed must still fail — on the digest."""
        old = frame(**BASE)
        new = frame(**{**BASE, "name": ["Tract 1", "Tract 2", "Tract THREE"]})
        old["name"] = old["name"].astype("object")
        new["name"] = new["name"].astype("str")
        v = verdicts(old, new)
        assert v["column types"] == "PASS"          # label difference forgiven
        assert v["per-column order-independent value digest"] == "FAIL"


class TestRealDifferences:

    def test_a_dropped_column_fails_the_column_set(self):
        new = frame(**BASE).drop(columns=["name"])
        v = verdicts(frame(**BASE), new)
        assert v["column set"] == "FAIL"

    def test_a_dropped_row_fails_the_row_count_and_the_key_set(self):
        new = frame(**BASE).iloc[:2].reset_index(drop=True)
        v = verdicts(frame(**BASE), new)
        assert v["row count"] == "FAIL"
        assert v["key set on fips11"] == "FAIL"

    def test_a_changed_number_fails_the_digest_and_the_aggregates(self):
        new = frame(**{**BASE, "median_hh_income": [52000.0, 61000.0, 47501.0]})
        v = verdicts(frame(**BASE), new)
        assert v["per-column order-independent value digest"] == "FAIL"
        assert v["numeric aggregates within 1e-09 relative tolerance"] == "FAIL"

    def test_a_swapped_key_is_caught_even_at_the_same_row_count(self):
        new = frame(**{**BASE, "fips11": ["01001020100", "01001020200",
                                          "01001020999"]})
        v = verdicts(frame(**BASE), new)
        assert v["row count"] == "PASS"
        assert v["key set on fips11"] == "FAIL"

    def test_a_duplicated_key_is_caught(self):
        """A 1:1 join that silently became 1:many is what this guards."""
        new = frame(**{**BASE, "fips11": ["01001020100", "01001020100",
                                          "01001020300"]})
        assert verdicts(frame(**BASE), new)["key set on fips11"] == "FAIL"

    def test_a_missing_join_key_column_gets_a_fail_verdict(self):
        old = frame(**BASE).drop(columns=["fips11"])
        new = frame(**BASE).drop(columns=["fips11"])
        assert verdicts(old, new)["key set on fips11"] == "FAIL"


class TestNumericTolerance:

    def test_a_difference_below_the_tolerance_passes(self):
        new = frame(**{**BASE,
                       "median_hh_income": [52000.0 * (1 + 1e-12), 61000.0,
                                            47500.0]})
        v = verdicts(frame(**BASE), new)
        assert v["numeric aggregates within 1e-09 relative tolerance"] == "PASS"

    def test_a_difference_above_the_tolerance_fails(self):
        new = frame(**{**BASE,
                       "median_hh_income": [52000.0 * (1 + 1e-6), 61000.0,
                                            47500.0]})
        v = verdicts(frame(**BASE), new)
        assert v["numeric aggregates within 1e-09 relative tolerance"] == "FAIL"

    def test_close_handles_zero_without_dividing_by_it(self):
        assert fetch._close(0.0, 0.0)
        assert not fetch._close(0.0, 1.0)


class TestReceiptShape:

    def test_every_row_carries_the_receipt_columns(self):
        rows = fetch.compare_frames(frame(**BASE), frame(**BASE), "label")
        for r in rows:
            assert set(r) == {"comparison", "check", "expected_frozen",
                              "observed_repull", "verdict", "note"}
            assert r["comparison"] == "label"
            assert r["verdict"] in {"PASS", "FAIL"}

    def test_the_six_checks_are_the_audits_six(self):
        checks = [r["check"] for r in
                  fetch.compare_frames(frame(**BASE), frame(**BASE), "l")]
        assert checks == [
            "column set",
            "column types",
            "row count",
            "key set on fips11",
            "per-column order-independent value digest",
            "numeric aggregates within 1e-09 relative tolerance",
        ]


class TestProvenanceEntries:

    def test_a_record_without_a_digest_makes_no_entry(self):
        """A failed download must not leave a half-entry behind."""
        rec = [{"relpath": "data/raw/x.txt", "url": "u", "version": "v",
                "retrieval_started_utc": "2026-08-25T00:00:00+00:00",
                "retrieval_finished_utc": "2026-08-25T00:00:01+00:00",
                "sha256": "", "size_bytes": 0, "row_count": 0,
                "schema_hash": "", "verdict": "DOWNLOAD_FAILED",
                "staged_as": "", "filter": None, "source_stage": "s"}]
        assert fetch.to_provenance_entries(rec) == {}

    def test_a_good_record_validates_against_the_pull_schema(self):
        rec = [{"relpath": "data/raw/x.parquet", "url": "https://u",
                "version": "ACS 5-year 2023",
                "retrieval_started_utc": "2026-08-25T00:00:00+00:00",
                "retrieval_finished_utc": "2026-08-25T00:00:01+00:00",
                "sha256": "a" * 64, "size_bytes": 10, "row_count": 84400,
                "schema_hash": "b" * 64, "verdict": "IDENTICAL",
                "staged_as": "x.parquet", "filter": None,
                "source_stage": "04_acs_data_load.py"}]
        entries = fetch.to_provenance_entries(rec)
        doc = fetch.pull.merge_provenance(None, entries,
                                          "2026-08-25T00:00:02+00:00")
        fetch.pull.validate_provenance_document(doc)      # must not raise
        assert doc["entries"]["data/raw/x.parquet"]["row_count"] == 84400
        assert (doc["entries"]["data/raw/x.parquet"]["details"]
                ["replaced_in_data_raw"] is False)


# =============================================================
# THE EMPTY-REGISTER GUARD
# =============================================================

class TestEmptyRegisterGuard:
    """`docs/raw_inputs_provenance.md` must not be emptied by regeneration.

    `data/provenance.json` is gitignored, so it exists only in the tree where
    the fetches actually ran. Regenerating from a worktree yields empty record
    sets, and a faithful writer would then produce a register with no rows —
    discarding 23 dated entries; this is the standing guard against that.
    """

    def test_main_refuses_when_the_provenance_file_is_absent(self, tmp_path,
                                                             capsys):
        repo = tmp_path / "repo"
        (repo / "docs").mkdir(parents=True)
        register = repo / "docs" / "raw_inputs_provenance.md"
        register.write_text("# register\n\n| a | b |\n", encoding="utf-8")
        before = register.read_text(encoding="utf-8")
        staging = tmp_path / "staging"
        staging.mkdir()

        with pytest.raises(SystemExit) as exc:
            fetch.main(["--staging", str(staging),
                        "--main-tree", str(repo),
                        "--repo-root", str(repo),
                        "--compare-only", "--only", "acs"])

        assert "refusing to write an empty register" in str(exc.value)
        assert "MAIN TREE" in str(exc.value)
        # the point of the guard: the file is exactly as it was
        assert register.read_text(encoding="utf-8") == before

    def test_the_guard_names_the_provenance_file_it_looked_for(self, tmp_path):
        repo = tmp_path / "repo"
        (repo / "docs").mkdir(parents=True)
        (repo / "docs" / "raw_inputs_provenance.md").write_text("x",
                                                                encoding="utf-8")
        staging = tmp_path / "staging"
        staging.mkdir()
        with pytest.raises(SystemExit) as exc:
            fetch.main(["--staging", str(staging), "--main-tree", str(repo),
                        "--repo-root", str(repo), "--compare-only",
                        "--only", "acs"])
        assert "provenance.json" in str(exc.value)

    def test_the_guard_stands_down_when_the_provenance_file_exists(self,
                                                                   tmp_path):
        """With the file present the run proceeds — the guard is about the
        WRONG TREE, not about refusing work."""
        import json
        repo = tmp_path / "repo"
        (repo / "docs").mkdir(parents=True)
        (repo / "data").mkdir(parents=True)
        (repo / "data" / "provenance.json").write_text(
            json.dumps({"schema_version": "1.0",
                        "generated_utc": "2026-08-25T00:00:00+00:00",
                        "entries": {}}), encoding="utf-8")
        staging = tmp_path / "staging"
        staging.mkdir()
        rc = fetch.main(["--staging", str(staging), "--main-tree", str(repo),
                         "--repo-root", str(repo), "--compare-only",
                         "--only", "acs"])
        assert rc == 0
        assert (repo / "docs" / "raw_inputs_provenance.md").exists()


class TestStandingNotes:

    def test_the_bls_finding_is_emitted_on_every_run(self):
        """A hand-written line in a generated file survives until the next run;
        this one is in the generator, so it cannot be dropped."""
        assert fetch.STANDING_NOTES, "no standing notes are declared"
        joined = " ".join(fetch.STANDING_NOTES)
        assert "CUUR0000SA0" in joined
        assert "ignores" in joined and "startyear" in joined
        assert "321.943" in joined and "292.655" in joined
        assert "cu.data.1.AllItems" in joined

    def test_the_notes_reach_the_written_register(self, tmp_path):
        out = tmp_path / "register.md"
        fetch.write_markdown([], str(out), "2026-08-25T00:00:00+00:00")
        text = out.read_text(encoding="utf-8")
        assert "## Standing notes about the sources" in text
        for note in fetch.STANDING_NOTES:
            assert note in text
