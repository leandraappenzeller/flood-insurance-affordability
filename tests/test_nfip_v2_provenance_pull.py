"""test_nfip_v2_provenance_pull.py - the NFIP v2 re-pull's parsers

COVERS    scripts/nfip_v2_provenance_pull.py; nfip_universes
PINS      source text read by the tests (text pins)
FIXTURES  datasets_payload, good_entry, good_doc
DATA      synthetic only (no network, no data/raw)
REGISTER  D-G

PURPOSE
-------
`scripts/nfip_v2_provenance_pull.py` downloads a 4.9 GB file from a service
that is deprecated and will be withdrawn on 2026-10-15. Nothing here touches
that service: every test runs against fixtures built in-process, so the suite
stays runnable after v2 is gone and stays honest while it is up (a test that
silently depends on a live endpoint reports the endpoint's health, not the
code's).

WHAT IS UNDER TEST, AND WHY THESE THREE THINGS
----------------------------------------------
  1. THE METADATA PARSER. It picks one record out of a list that contains every
     VERSION of the dataset. Taking `[0]` would work today and write the wrong
     `lastDataSetRefresh` into a provenance file the moment FEMA lists a v4 —
     an error that produces a plausible date, not a crash, so only a test finds it.

  2. THE PROVENANCE-JSON SCHEMA. `core_io.provenance_block()` embeds
     `data/provenance.json` VERBATIM into every stage manifest. A malformed or
     half-filled document therefore propagates into artefacts that are frozen
     and compared against baselines. The validator has to reject before the
     write, and these tests are what say it does.

  3. THE SCHEMA-CAST TABLE. This route converts nothing, so the cast table's job
     is purely to REPORT what FEMA changed. Its failure mode is silence — a
     renamed column reported as "identical" — which is exactly the failure a
     nine-hour pipeline run should not discover for us.

Plus one drift guard: the 44 required field names are transcribed into the
script (it must run before `config` exists), and `test_field_lists_match_the_stages`
re-derives them from `src/00_*.py` and `src/03_*.py` so the transcription cannot
rot without the suite saying so.
"""

from __future__ import annotations

import copy
import importlib.util
import json
import os
import re
from pathlib import Path

import pytest

import helpers

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT_PATH = os.path.join(REPO_ROOT, "scripts", "nfip_v2_provenance_pull.py")


def _load_module():
    """Import the script by path: `scripts/` is not a package."""
    spec = importlib.util.spec_from_file_location("nfip_v2_provenance_pull",
                                                  SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pull = _load_module()


# =============================================================
# FIXTURES — shaped like the real replies, trimmed to what is read
# =============================================================

@pytest.fixture
def datasets_payload() -> dict:
    """A `DataSets` reply carrying TWO versions, as the live endpoint does."""
    return {
        "metadata": {"count": 2},
        "DataSets": [
            {"name": "FimaNfipPolicies", "version": 1,
             "lastDataSetRefresh": "2019-06-01T00:00:00.000Z",
             "lastRefresh": "2019-06-02T00:00:00.000Z",
             "recordCount": 50000000,
             "distribution": [
                 {"format": "parquet",
                  "accessURL": "https://example.invalid/v1.parquet"}]},
            {"name": "FimaNfipPolicies", "version": 2,
             "title": "FIMA NFIP Redacted Policies",
             "lastDataSetRefresh": "2026-06-01T23:31:01.731Z",
             "lastRefresh": "2026-07-27T22:39:30.327Z",
             "recordCount": 73601802,
             "depDate": "2026-10-15T00:00:00.000Z",
             "webService": "https://www.fema.gov/api/open/v2/FimaNfipPolicies",
             "publisher": "FEMA/Resilience/Federal Insurance Directorate",
             "identifier": "openfema-74",
             "notAKeyWeRecord": "should be dropped",
             "distribution": [
                 {"format": "csv",
                  "accessURL": "https://example.invalid/v2.csv",
                  "datasetSize": "x-large (> 10GB)"},
                 {"format": "parquet",
                  "accessURL": "https://example.invalid/v2.parquet",
                  "datasetSize": "large (500MB - 10GB)"}]},
        ],
    }


@pytest.fixture
def good_entry() -> dict:
    """A valid provenance entry with placeholder digests."""
    return pull.build_entry(
        pull_timestamp_utc="2026-08-25T09:44:12+00:00",
        last_data_set_refresh="2026-06-01T23:31:01.731Z",
        sha256="a" * 64,
        endpoint="https://example.invalid/v2.parquet",
        filter_=None,
        row_count=73601802,
        schema_hash_="b" * 64,
        details={"dataset": "FimaNfipPolicies"},
    )


@pytest.fixture
def good_doc(good_entry) -> dict:
    """A valid provenance document holding good_entry."""
    return {"schema_version": "1.0",
            "generated_utc": "2026-08-25T10:00:00+00:00",
            "entries": {pull.RAW_RELPATH: good_entry}}


# =============================================================
# 1. THE METADATA PARSER
# =============================================================

class TestMetadataParser:

    def test_picks_the_v2_record_not_the_first_one(self, datasets_payload):
        rec = pull.parse_dataset_metadata(datasets_payload)
        assert rec["version"] == 2
        assert rec["lastDataSetRefresh"] == "2026-06-01T23:31:01.731Z"
        assert rec["recordCount"] == 73601802

    def test_raises_when_the_version_is_absent(self, datasets_payload):
        datasets_payload["DataSets"] = [
            r for r in datasets_payload["DataSets"] if r["version"] != 2]
        with pytest.raises(ValueError, match="expected exactly one"):
            pull.parse_dataset_metadata(datasets_payload)

    def test_raises_on_duplicate_v2_records(self, datasets_payload):
        dup = copy.deepcopy(datasets_payload["DataSets"][1])
        datasets_payload["DataSets"].append(dup)
        with pytest.raises(ValueError, match="found 2"):
            pull.parse_dataset_metadata(datasets_payload)

    def test_raises_when_the_envelope_is_wrong(self):
        with pytest.raises(ValueError, match="no 'DataSets' list"):
            pull.parse_dataset_metadata({"Datasets": []})
        with pytest.raises(TypeError):
            pull.parse_dataset_metadata(["not", "a", "dict"])

    def test_metadata_block_keeps_values_verbatim_and_drops_unknown_keys(
            self, datasets_payload):
        rec = pull.parse_dataset_metadata(datasets_payload)
        block = pull.metadata_block(rec)
        assert block["lastDataSetRefresh"] == rec["lastDataSetRefresh"]
        assert block["recordCount"] == 73601802          # int, not stringified
        assert "notAKeyWeRecord" not in block

    def test_metadata_block_omits_absent_keys_rather_than_nulling_them(
            self, datasets_payload):
        rec = pull.parse_dataset_metadata(datasets_payload)
        del rec["recordCount"]
        block = pull.metadata_block(rec)
        # Absent must be distinguishable from "published as null".
        assert "recordCount" not in block

    def test_download_url_prefers_the_requested_format(self, datasets_payload):
        rec = pull.parse_dataset_metadata(datasets_payload)
        assert pull.download_url_from(rec, "parquet").endswith("v2.parquet")
        assert pull.download_url_from(rec, "csv").endswith("v2.csv")

    def test_download_url_raises_with_the_formats_it_did_find(self,
                                                              datasets_payload):
        rec = pull.parse_dataset_metadata(datasets_payload)
        with pytest.raises(ValueError, match="formats present"):
            pull.download_url_from(rec, "avro")

    def test_download_url_raises_when_distribution_is_missing(self,
                                                              datasets_payload):
        rec = pull.parse_dataset_metadata(datasets_payload)
        del rec["distribution"]
        with pytest.raises(ValueError, match="API-paging"):
            pull.download_url_from(rec)


# =============================================================
# 2. THE PROVENANCE-JSON SCHEMA
# =============================================================

class TestProvenanceSchema:

    def test_a_well_formed_document_validates(self, good_doc):
        pull.validate_provenance_document(good_doc)          # must not raise

    def test_build_entry_emits_every_required_key(self, good_entry):
        for key in pull.REQUIRED_ENTRY_KEYS:
            assert key in good_entry

    def test_the_five_D_G_fields_are_required(self):
        """D-G item 1 names these five; they are not optional."""
        for key in ("pull_timestamp_utc", "last_data_set_refresh", "sha256",
                    "endpoint", "filter"):
            assert key in pull.REQUIRED_ENTRY_KEYS

    @pytest.mark.parametrize("missing", pull.REQUIRED_ENTRY_KEYS)
    def test_dropping_any_required_key_is_rejected(self, good_doc, missing):
        del good_doc["entries"][pull.RAW_RELPATH][missing]
        with pytest.raises(ValueError, match="missing required key"):
            pull.validate_provenance_document(good_doc)

    @pytest.mark.parametrize("top", ["schema_version", "generated_utc", "entries"])
    def test_dropping_a_top_level_key_is_rejected(self, good_doc, top):
        del good_doc[top]
        with pytest.raises(ValueError, match="missing"):
            pull.validate_provenance_document(good_doc)

    def test_null_filter_is_valid_and_means_the_full_dataset(self, good_doc):
        good_doc["entries"][pull.RAW_RELPATH]["filter"] = None
        pull.validate_provenance_document(good_doc)

    def test_a_non_string_filter_is_rejected(self, good_doc):
        good_doc["entries"][pull.RAW_RELPATH]["filter"] = {"eq": "x"}
        with pytest.raises(TypeError, match="filter"):
            pull.validate_provenance_document(good_doc)

    @pytest.mark.parametrize("bad", ["", "abc", "A" * 63, "A" * 65, 12345, None])
    def test_a_digest_that_is_not_64_characters_is_rejected(self, good_doc, bad):
        good_doc["entries"][pull.RAW_RELPATH]["sha256"] = bad
        with pytest.raises(ValueError, match="64 hex"):
            pull.validate_provenance_document(good_doc)

    @pytest.mark.parametrize("bad", [-1, "73601802", 3.5, True])
    def test_a_bad_row_count_is_rejected(self, good_doc, bad):
        good_doc["entries"][pull.RAW_RELPATH]["row_count"] = bad
        with pytest.raises(ValueError, match="row_count"):
            pull.validate_provenance_document(good_doc)

    def test_entries_must_be_a_mapping_not_a_list(self, good_doc, good_entry):
        good_doc["entries"] = [good_entry]
        with pytest.raises(TypeError, match="mapping"):
            pull.validate_provenance_document(good_doc)

    def test_the_document_round_trips_through_json(self, good_doc):
        """It is written with json.dump and read back by core_io."""
        reloaded = json.loads(json.dumps(good_doc))
        pull.validate_provenance_document(reloaded)
        assert reloaded["entries"][pull.RAW_RELPATH]["filter"] is None


class TestMergeProvenance:

    def test_merging_into_nothing_produces_a_valid_document(self, good_entry):
        doc = pull.merge_provenance(None, {pull.RAW_RELPATH: good_entry},
                                    "2026-08-25T10:00:00+00:00")
        assert list(doc["entries"]) == [pull.RAW_RELPATH]
        assert doc["schema_version"] == pull.PROVENANCE_SCHEMA_VERSION

    def test_unrelated_entries_survive_an_nfip_only_repull(self, good_doc,
                                                           good_entry):
        """Task 4's ACS and NRI rows must not be dropped by a later NFIP pull."""
        acs = dict(good_entry, sha256="c" * 64, endpoint="https://acs.invalid")
        good_doc["entries"]["data/raw/acs_B19013_2023.parquet"] = acs
        merged = pull.merge_provenance(
            good_doc, {pull.RAW_RELPATH: good_entry},
            "2026-08-25T11:00:00+00:00")
        assert "data/raw/acs_B19013_2023.parquet" in merged["entries"]
        assert merged["entries"]["data/raw/acs_B19013_2023.parquet"] == acs

    def test_an_entry_is_replaced_wholesale_never_deep_merged(self, good_doc,
                                                              good_entry):
        """A new sha256 beside an old pull date is worse than either alone."""
        fresh = pull.build_entry(
            pull_timestamp_utc="2026-09-01T00:00:00+00:00",
            last_data_set_refresh="2026-06-01T23:31:01.731Z",
            sha256="d" * 64,
            endpoint="https://example.invalid/v2.parquet",
            filter_=None, row_count=99, schema_hash_="e" * 64,
            details={},
        )
        merged = pull.merge_provenance(good_doc, {pull.RAW_RELPATH: fresh},
                                       "2026-09-01T00:00:00+00:00")
        entry = merged["entries"][pull.RAW_RELPATH]
        assert entry["sha256"] == "d" * 64
        assert entry["pull_timestamp_utc"] == "2026-09-01T00:00:00+00:00"
        assert entry["details"] == {}          # not merged with the old details

    def test_merging_an_invalid_entry_raises(self, good_entry):
        broken = dict(good_entry)
        del broken["sha256"]
        with pytest.raises(ValueError):
            pull.merge_provenance(None, {pull.RAW_RELPATH: broken},
                                  "2026-08-25T10:00:00+00:00")

    def test_generated_utc_is_the_value_passed_in(self, good_entry):
        doc = pull.merge_provenance(None, {pull.RAW_RELPATH: good_entry},
                                    "2026-08-25T12:34:56+00:00")
        assert doc["generated_utc"] == "2026-08-25T12:34:56+00:00"


# =============================================================
# 3. THE SCHEMA-CAST TABLE
# =============================================================

OLD = {"id": "fixed_size_binary[16]", "censusTract": "string",
       "policyCost": "int32", "crsClassCode": "int16",
       "policyEffectiveDate": "date32[day]"}
REQ = ["id", "censusTract", "policyCost", "policyEffectiveDate"]


class TestSchemaComparison:

    def test_identical_schemas_report_identical_and_nothing_else(self):
        out = pull.compare_schemas(OLD, dict(OLD), REQ)
        assert out["identical"] is True
        assert out["removed"] == [] and out["added"] == []
        assert out["type_changed"] == [] and out["missing_required"] == []
        assert out["n_columns_old"] == out["n_columns_new"] == len(OLD)

    def test_a_changed_type_is_reported_and_kills_identical(self):
        new = dict(OLD, policyCost="int64")
        out = pull.compare_schemas(OLD, new, REQ)
        assert out["identical"] is False
        assert out["type_changed"] == [
            {"column": "policyCost", "old_type": "int32", "new_type": "int64",
             "required_by_stage_00_or_03": True}]

    def test_a_type_change_outside_the_required_set_is_flagged_as_such(self):
        new = dict(OLD, crsClassCode="int32")
        out = pull.compare_schemas(OLD, new, REQ)
        assert out["type_changed"][0]["required_by_stage_00_or_03"] is False

    def test_a_renamed_column_shows_as_both_removed_and_added(self):
        new = {k: v for k, v in OLD.items() if k != "censusTract"}
        new["censusGeoid"] = "string"                 # the v3 rename, in miniature
        out = pull.compare_schemas(OLD, new, REQ)
        assert out["removed"] == ["censusTract"]
        assert out["added"] == ["censusGeoid"]
        assert out["missing_required"] == ["censusTract"]
        assert out["identical"] is False

    def test_missing_required_is_ordered_as_the_stages_name_them(self):
        new = {"policyCost": "int32"}
        out = pull.compare_schemas(OLD, new, REQ)
        assert out["missing_required"] == ["id", "censusTract",
                                           "policyEffectiveDate"]

    def test_an_added_column_alone_does_not_make_anything_missing(self):
        new = dict(OLD, someNewField="string")
        out = pull.compare_schemas(OLD, new, REQ)
        assert out["added"] == ["someNewField"]
        assert out["missing_required"] == []
        assert out["identical"] is False

    def test_this_route_declares_no_casts(self):
        """The bulk parquet is stored as served, so the cast list stays empty."""
        assert pull.compare_schemas(OLD, dict(OLD), REQ)["casts_applied"] == []


class TestSchemaHash:

    def test_the_hash_is_stable_and_64_hex(self):
        h = pull.schema_hash(OLD)
        assert h == pull.schema_hash(dict(OLD))
        assert re.fullmatch(r"[0-9a-f]{64}", h)

    def test_column_order_does_not_change_the_hash(self):
        """Every stage reads by name, so a reorder is not a schema change."""
        reordered = {k: OLD[k] for k in reversed(list(OLD))}
        assert pull.schema_hash(reordered) == pull.schema_hash(OLD)

    def test_a_changed_type_changes_the_hash(self):
        assert pull.schema_hash(dict(OLD, policyCost="int64")) \
            != pull.schema_hash(OLD)

    def test_a_renamed_column_changes_the_hash(self):
        renamed = {("censusGeoid" if k == "censusTract" else k): v
                   for k, v in OLD.items()}
        assert pull.schema_hash(renamed) != pull.schema_hash(OLD)

    def test_canonical_schema_map_stringifies_arrow_types(self):
        m = pull.canonical_schema_map([("a", "int32"), ("b", "string")])
        assert m == {"a": "int32", "b": "string"}


# =============================================================
# 4. DRIFT GUARD — the transcribed field lists vs the stages themselves
# =============================================================

class TestRequiredFields:

    def test_the_union_is_44_names_and_deduplicated(self):
        req = pull.required_fields()
        assert len(req) == 44
        assert len(set(req)) == 44

    def test_the_overlap_between_the_two_stages_is_the_mobile_home_proxy(self):
        overlap = set(pull.STAGE00_FIELDS) & set(pull.STAGE03_FIELDS)
        assert overlap == {"numberOfFloorsInInsuredBuilding"}

    def test_field_lists_match_the_stages(self):
        """Re-derive both lists from src/ and fail if the transcription drifted.

        D4.4: stage 00's columns are its SELECT_COLUMNS constant, read from the
        loaded module (00's pipeline is behind __main__), not parsed out of the
        query text.
        """
        s00 = os.path.join(REPO_ROOT, "src", "00_nfip_data_load.py")
        s03 = os.path.join(REPO_ROOT, "src", "03_nfip_filters_applied.py")
        for path in (s00, s03):
            assert os.path.exists(path), f"{path} is missing"

        stage00 = helpers.load_stage("00_nfip_data_load.py", "_stage00_for_pull_fields")
        derived00 = list(stage00.SELECT_COLUMNS)
        # plus the one the WHERE clause reads and the SELECT list does not
        text00 = Path(s00).read_text(encoding="utf-8")
        assert "numberOfFloorsInInsuredBuilding" in text00
        derived00.append("numberOfFloorsInInsuredBuilding")

        assert sorted(set(derived00)) == sorted(set(pull.STAGE00_FIELDS)), (
            "the stage-00 field list in scripts/nfip_v2_provenance_pull.py has "
            "drifted from src/00_nfip_data_load.py")

        # Stage 03's filter clauses come from `src/nfip_universes.py`, so that
        # the stage-00 occupancy selector and filter 18 — opposite statements
        # about the same field — cannot drift apart. The fields are therefore
        # derived from the GENERATED SQL rather than from either file's text,
        # which is also what makes this survive a move of the clauses.
        #
        # `id` comes back too: it is the join key (`ON k.id = r.id`), not a
        # filter variable, and it is carried in the stage-00 list, so the union
        # is what has to cover it.
        text03 = Path(s03).read_text(encoding="utf-8")
        assert "nfip_universes.explore_filter_clauses" in text03, (
            "stage 03 no longer builds its filters from nfip_universes, so this "
            "test is deriving the fields from the wrong place")

        import sys  # noqa: PLC0415
        if os.path.join(REPO_ROOT, "src") not in sys.path:
            sys.path.insert(0, os.path.join(REPO_ROOT, "src"))
        import nfip_universes  # noqa: PLC0415

        derived03: set[str] = set()
        for universe in nfip_universes.UNIVERSES:
            sql = nfip_universes.explore_filter_sql(universe, alias="r")
            derived03 |= set(re.findall(r"\br\.([a-zA-Z][a-zA-Z0-9]*)", sql))
        assert derived03, "no fields derived — the generator returned nothing"

        assert derived03 - {"id"} == set(pull.STAGE03_FIELDS), (
            "the stage-03 field list in scripts/nfip_v2_provenance_pull.py has "
            "drifted from the filter clauses in src/nfip_universes.py")
        # The property that actually matters: nothing stage 03 reads off the raw
        # file is missing from the union the pull verifies.
        assert derived03 <= set(pull.required_fields()), (
            "stage 03 reads a raw column the re-pull does not verify: "
            f"{sorted(derived03 - set(pull.required_fields()))}")

    def test_the_three_date_fields_the_pull_summarises_are_in_the_list(self):
        req = set(pull.required_fields())
        for col in ("policyEffectiveDate", "policyTerminationDate",
                    "cancellationDateOfFloodPolicy"):
            assert col in req


# =============================================================
# 5. CONSTANTS THAT ENCODE A MEASURED FACT
# =============================================================

class TestPullConstants:

    def test_the_user_agent_is_not_a_browser_string(self):
        """Measured 2026-08-25: Mozilla/... gets 403 from the bulk-download path."""
        assert "Mozilla" not in pull.USER_AGENT

    def test_the_filter_is_none_meaning_the_full_dataset(self):
        assert pull.PULL_FILTER is None

    def test_the_metadata_endpoint_is_v1(self):
        """/api/open/v2/DataSets is a 404; the metadata endpoint stayed at v1."""
        assert "/v1/DataSets" in pull.META_URL

    def test_the_provenance_path_matches_core_io(self):
        """`core_io.PROVENANCE_FILE` is what stage manifests embed."""
        core_io_text = Path(os.path.join(REPO_ROOT, "src", "core_io.py")).read_text(
            encoding="utf-8")
        assert 'PROVENANCE_FILE' in core_io_text
        assert '"data", "provenance.json"' in core_io_text
        assert pull.PROVENANCE_RELPATH == os.path.join("data", "provenance.json")
