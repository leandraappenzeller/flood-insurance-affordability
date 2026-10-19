"""io_index.py - what every stage reads and writes, from its declaration and manifests

PURPOSE   One index of the pipeline's files: per stage, the inputs its
          stage_inputs() declares plus those its committed manifests record,
          and the outputs those manifests list. Three uses: the INPUTS /
          OUTPUTS blocks of the stage headers (--headers), the Mermaid
          diagram in docs/data_flow.md (--mermaid), and the check that the
          two agree (tests/test_header_io.py imports this module).
INPUTS    src/<stage>.py and the scripts/<name>.py in SCRIPTS (imported;
          stage_inputs() is called, nothing runs);
          the tracked manifests named in MODULES and their pairs/2024_2025/
          copies; tests/capture_sq1_baseline.py, capture_sq2_baseline.py
          (which unread files a test pins)
OUTPUTS   none by default; --mermaid writes docs/data_flow.md
RUN       python scripts/io_index.py --check          # headers vs index, exit 1 on drift
          python scripts/io_index.py --headers STAGE  # print the generated blocks
          python scripts/io_index.py --mermaid        # rewrite docs/data_flow.md
REGISTER  D4.6; D4.7b

THE INDEX
---------
Paths are repository-relative with "/" and every four-digit year written as
<year> (normalise), so the index does not depend on config.YEARS and one entry
stands for the file of every year. A stage's INPUTS are the union of
  - stage_inputs(...) called with the primary-run arguments (DECLARED_ARGS),
    where the stage defines it, and
  - the /inputs every committed primary-lane manifest of the stage records
    (both income bases for 09 and 09b);
its OUTPUTS are the /outputs of those manifests plus the manifest files
themselves. Logs are not listed (untracked, one per stage, named in RUN).
The pass lane (FIA_PAIR=2024_2025) is read from the manifests' copies under
pairs/2024_2025/ and appears only in the diagram.

THE HEADER CONTRACT
-------------------
In a stage's module docstring, the INPUTS and OUTPUTS fields hold one ENTRY per
line: the path starting in column 10, then an annotation (`<- producer` for an
input, `-> readers` for an output). A line indented further is a NOTE and is
not parsed. The set of entry paths must equal the index; tests/test_header_io.py
asserts it for every stage in MODULES.

SCRIPTS (D4.7b). A script that writes a core_io.stage_manifest is a node like a
stage: its declaration and its manifests enter the index, so what it reads
is named in its producers' headers, and its own header obeys the contract.
"""

from __future__ import annotations

import argparse
import fnmatch
import importlib.util
import inspect
import json
import os
import posixpath
import re
import subprocess
import sys
from functools import cache

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASS_PREFIX = "pairs/2024_2025/"

# stage -> its committed primary-lane manifests (the pass copies are found by prefix)
MODULES: dict[str, tuple[str, ...]] = {
    "00_nfip_data_load": ("output/tables/provenance/nfip_data_load_manifest.json",),
    "02_nfip_quality_check": (),
    "03_nfip_filters_applied": ("output/tables/provenance/nfip_filters_applied_manifest.json",),
    "03b_counting_unit_diagnostic": (
        "output/tables/provenance/counting_unit_diagnostic_manifest.json",),
    "03c_rate_generation_cohorts": (
        "output/tables/provenance/rate_generation_cohorts_manifest.json",),
    "04_acs_data_load": ("output/tables/provenance/acs_data_load_manifest.json",),
    "04b_acs_race_load": ("output/tables/provenance/acs_race_load_manifest.json",),
    "05_acs_quality_check": (),
    "06_acs_filters_applied": ("output/tables/provenance/acs_filters_applied_manifest.json",),
    "07_acs_nfip_match": ("output/tables/provenance/acs_nfip_match_manifest.json",),
    "07b_tract_units": ("output/tables/provenance/tract_units_manifest.json",),
    "08_NRI": ("output/tables/pipeline/nri/nri_manifest.json",),
    "09_SQ1_national": (
        "output/tables/sq1/primary/sq1_primary_manifest.json",
        "output/tables/sq1/owner_income_B25119/primary/sq1_primary_manifest.json"),
    "09b_SQ1_robustness": (
        "output/tables/sq1/robustness/sq1_robustness_manifest.json",
        "output/tables/sq1/owner_income_B25119/robustness/sq1_robustness_manifest.json"),
    "09c_FIAR_response_link": (
        "output/tables/sq1/primary/response/sq1_response_link_manifest.json",),
    "09d_benchmark_appendix": ("output/tables/sq1/appendix/sq1_choi_appendix_manifest.json",),
    "09e_income_basis_comparison": (
        "output/tables/sq1/diagnostics/sq1_income_basis_manifest.json",),
    "09f_SQ1_benchmark_2020": (
        "output/tables/sq1/benchmark_2020/sq1_benchmark_manifest.json",),
    "10_SQ2_indicators": ("output/tables/sq2/primary/sq2_indicators_manifest.json",),
    "sq2_hls": (
        "output/tables/sq2/diagnostics/hls_mandatory_points/"
        "sq2_hls_mandatory_points_manifest.json",),
    "10_SQ2_threshold": ("output/tables/sq2/primary/threshold_h3_manifest.json",),
    "10b_SQ2_robustness": ("output/tables/sq2/robustness/sq2_robustness_manifest.json",),
    "10d_SQ2_regime_coefficients": (
        "output/tables/sq2/primary/sq2_regime_coefficients_manifest.json",),
    "10e_SQ2_slopes": ("output/tables/sq2/primary/sq2_slopes_manifest.json",),
    "sq2_segmented": ("output/tables/sq2/robustness/sq2_segmented_manifest.json",),
    "sq2_eta_diagnostics": (
        "output/tables/sq2/diagnostics/eta_bandwidth/sq2_eta_diagnostics_manifest.json",),
    "sq2_trim_diagnostic": (
        "output/tables/sq2/diagnostics/trim/sq2_trim_diagnostic_manifest.json",),
    "sq2_validate_hansen": (
        "output/tables/sq2/diagnostics/hansen_replication/hansen_replication.manifest.json",
        "output/tables/sq2/diagnostics/hansen_validation/hansen_validation_manifest.json"),
    "sq2_hls_mc": ("output/tables/sq2/diagnostics/hls_mc/sq2_hls_mc_manifest.json",),
    "sq2_hls_diagnostics": (
        "output/tables/sq2/diagnostics/hls_mc/e7_grid_resolution_manifest.json",
        "output/tables/sq2/diagnostics/hls_mc/e8_bandwidth_constant_manifest.json",
        "output/tables/sq2/diagnostics/hls_mc/e9_step2_multiplier_manifest.json",
        "output/tables/sq2/diagnostics/hls_mc/sq2_hls_mc_unscaled_coverage_manifest.json"),
    "11_SQ3_equity": ("output/tables/sq3/primary/sq3_manifest.json",),
    "11b_SQ3_coverage_gaps": ("output/tables/sq3/primary/sq3_coverage_gaps_manifest.json",),
    "11c_SQ3_group_means": ("output/tables/sq3/primary/sq3_group_means_manifest.json",),
    "14_casestudies": ("output/tables/casestudies/fl_az_il/casestudies_manifest.json",),
    "14b_casestudies_robustness": (
        "output/tables/casestudies/fl_az_il/casestudies_robustness_manifest.json",),
    "13_figures": ("output/tables/provenance/figures_manifest.json",),
    "15_nfip_long_run_policy_count": (
        "output/tables/pipeline/nfip_long_run/nfip_long_run_policy_count_manifest.json",
        "output/tables/pipeline/nfip_long_run/provenance.json"),
}
# scripts/ that write a core_io.stage_manifest (D4.7b): reader and writer nodes
# of the index like the stages, loaded from scripts/. tests/test_header_io.py
# asserts that no other script writes one.
SCRIPTS: dict[str, tuple[str, ...]] = {
    "c20_rescue_code_diagnostic": (
        "output/tables/sq1/diagnostics/c20_rescue/c20_rescue_manifest.json",),
    "snapshot_2025_feasibility_build": (
        "output/tables/pipeline/snapshot_2025_feasibility/manifest.json",),
    "sq2_cap_diagnostic": (
        "output/tables/sq2/diagnostics/cap/sq2_cap_diagnostic_manifest.json",),
    "sq2_dii_diagnostic": (
        "output/tables/sq2/diagnostics/dii/sq2_dii_diagnostic_manifest.json",),
    "sq2_h2a_breadth": (
        "output/tables/sq2/diagnostics/h2a_breadth/sq2_h2a_breadth_manifest.json",),
    "stakeholder_map": ("output/tables/provenance/stakeholder_map_manifest.json",),
}
MODULES.update(SCRIPTS)


def _module_path(stage: str) -> str:
    """The file of an indexed node: scripts/<name>.py for SCRIPTS, else src/."""
    return os.path.join(REPO, "scripts" if stage in SCRIPTS else "src", stage + ".py")


# The src/ files with the uniform header that are not in MODULES, and why.
NOT_INDEXED: dict[str, str] = {
    "01_nfip_explore": "prints evidence only: no stage_inputs, no manifest",
    "sq2_build_durlauf_johnson": "one-off converter (hansen/ -> data/reference/); no "
                                 "manifest - sq2_validate_hansen records both files",
    "sq2_core": "library", "sq2_slopes": "library behind 10e_SQ2_slopes",
    "core_geo": "library", "core_io": "library", "core_stats": "library",
    "labels": "library", "nfip_universes": "library", "sq1_core": "library",
}
# Corrections to the committed record, each under a finding (D4.6). D4.8 fixed
# every finding in code; a correction stays only until the manifest it corrects
# is rewritten by the stage's next run, and then goes (it is redundant in the
# union from that run on).
#
# Inputs a stage reads that its manifest does not record and that it has no
# stage_inputs() to declare. Empty since run_d48 (fe75d70): 10d, 10e and sq2_hls
# record 07b's unit files themselves (D4.6-2).
EXTRA_INPUTS: dict[str, tuple[str, ...]] = {}
# Outputs a manifest lists that the stage does not write (D4.6-3): 04's /outputs
# globbed data/raw/acs_*.parquet and so claimed 04b's two raw pulls; until 04's
# next run (an ACS re-pull) its committed manifest still does.
EXCLUDE_OUTPUTS: dict[str, tuple[str, ...]] = {
    "04_acs_data_load": ("data/raw/acs_B01001_<year>.parquet",
                         "data/raw/acs_B03002_<year>.parquet"),
    # SQ3-DIR: 11's committed manifests still list the files under their old
    # labels (H4e -> H7a/H7b, H5e -> EXIT, H7 -> MIS) until its next run
    # (run_sq3dir) writes the new names (EXTRA_OUTPUTS / _PRIMARY below)
    "11_SQ3_equity": ("output/figures/sq3/diagnostics/H4e-share_crs_discount_share.png",
                      "output/figures/sq3/diagnostics/H4e-depth_crs_depth.png",
                      "output/figures/sq3/diagnostics/H4e-depth-5_crs_depth.png",
                      "output/figures/sq3/diagnostics/H5e_presence_exit.png",
                      "output/figures/sq3/diagnostics/H5e-nosize_presence_exit.png",
                      "output/figures/sq3/diagnostics/H5e-2_presence_exit.png",
                      "output/figures/sq3/sq3_H7_misclassification.png",
                      "output/tables/sq3/primary/sq3_h7_misclassification.csv"),
}
# Outputs a manifest does not list, with the reason.
EXTRA_OUTPUTS: dict[str, tuple[str, ...]] = {
    # 04b writes its raw pulls beside 04's; its /outputs lists them from its next
    # run (an ACS re-pull) on (D4.6-3)
    "04b_acs_race_load": ("data/raw/acs_B01001_<year>.parquet",
                          "data/raw/acs_B03002_<year>.parquet"),
    "sq2_validate_hansen": (
        # hansen_replication.manifest.json is the legacy format (inputs as a
        # dict, no /outputs); the table it describes sits beside it
        "output/tables/sq2/diagnostics/hansen_replication/hansen_replication.csv",),
    # SQ3-DIR: the EXIT diagnostics under their new names and the new verdict
    # table, both lanes, until 11's next run (run_sq3dir) lists them
    "11_SQ3_equity": ("output/figures/sq3/diagnostics/EXIT_presence_exit.png",
                      "output/figures/sq3/diagnostics/EXIT-nosize_presence_exit.png",
                      "output/figures/sq3/diagnostics/EXIT-2_presence_exit.png",
                      "output/tables/sq3/primary/sq3_verdicts.csv"),
}
# The same, for outputs of the primary run only. Emptied by run_d49 (e85ea32),
# which wrote 11's manifests with the H4e / H5e outputs (D4.9 pre-listed them).
EXTRA_OUTPUTS_PRIMARY: dict[str, tuple[str, ...]] = {
    # D4.7b-1: the committed DII manifest predates core_io.stage_manifest and
    # lists no outputs; its next run (run_d47b) lists exactly these
    "sq2_dii_diagnostic": tuple(
        f"output/tables/sq2/diagnostics/dii/sq2_dii_{n}" for n in (
            "binned_means.csv", "by_mortgage_share.csv", "cdi_substitution.csv",
            "code_distribution.csv", "floor_ceiling_by_fiar.csv",
            "floor_ceiling_tract_<year>.parquet", "granularity.csv", "lowess.csv",
            "new_business.csv", "residual_structure.csv", "sensitivity.csv"))
    + ("output/figures/diagnostics/sq2_dii_diagnostic.png",),
    # FIG-LR-1: 15's next run (run_fig_lr) writes the events copy; the long-run
    # table and figure normalise to paths its manifest already lists
    "15_nfip_long_run_policy_count": (
        "output/tables/pipeline/nfip_long_run/nfip_reform_events.csv",),
    # SQ1-2020: 09f's first run (run_sq1b) writes its manifest; until then its
    # outputs (prefixed sq1_benchmark_, register SQ1-2020 D2) are pre-listed
    "09f_SQ1_benchmark_2020": (
        "data/processed/sq1_benchmark_fiar_tract_<year>.parquet",
        "data/raw/benchmark_<year>/sq1_benchmark_acs_B19001_<year>.parquet",
        "data/raw/benchmark_<year>/sq1_benchmark_acs_B19013_<year>.parquet",
        "data/raw/benchmark_<year>/sq1_benchmark_acs_retrieval_<year>.json",
        "output/tables/sq1/benchmark_<year>/sq1_benchmark_01_sample_audit.csv",
        "output/tables/sq1/benchmark_<year>/sq1_benchmark_02_fiar_distribution_<year>.csv",
        "output/tables/sq1/benchmark_<year>/sq1_benchmark_03_benchmark_comparison_<year>.csv",
        "output/tables/sq1/benchmark_<year>/sq1_benchmark_04_attrition_<year>.csv",
        "output/tables/sq1/benchmark_<year>/sq1_benchmark_05_comparison_<year>_<year>.csv",
        "output/tables/sq1/benchmark_<year>/sq1_benchmark_manifest.json"),
    # FIG-B20: 13's next run (run_figb20) draws the SQ1-2020 figure; until its
    # manifest lists it, the PNG is pre-listed
    "13_figures": ("output/figures/sq1/fiar_benchmark_<year>_vs_<year>.png",),
    # FIG-SM-1: the stakeholder map's first run (run_fig_sm) writes its manifest;
    # until then the figures and the manifest are pre-listed
    "stakeholder_map": ("output/figures/diagnostics/nfip_stakeholder_map.pdf",
                        "output/figures/diagnostics/nfip_stakeholder_map.png",
                        "output/tables/provenance/stakeholder_map_manifest.json"),
    # SQ3-DIR: 11's primary-only files under their new names (H7, MIS) until its
    # next run (run_sq3dir) lists them
    "11_SQ3_equity": ("output/figures/sq3/diagnostics/H7a_crs_discount_share.png",
                      "output/figures/sq3/diagnostics/H7b_crs_depth.png",
                      "output/figures/sq3/diagnostics/H7b-5_crs_depth.png",
                      "output/figures/sq3/sq3_misclassification.png",
                      "output/tables/sq3/primary/sq3_misclassification.csv"),
}
# Where the declarations and manifests missed what the code does (D4.6,
# 2026-10-09), each fixed in code by D4.8 and realised in the record by the
# stage's next run.
FINDINGS: dict[str, str] = {
    "D4.6-1": "07's manifest /outputs globbed matched_tract_*.parquet only; "
              "fiar_unmatched_tracts_<basis>.csv and fiar_sample_counts_<basis>.csv "
              "were written but not listed. D4.8: 07.manifest_outputs",
    "D4.6-2": "reads that no declaration covered: 03b Part E (nfip_sfh_primary, "
              "cpi_u_reference); 07b's unit files through 10's build_base_panel in 10, "
              "10b, 10d, 10e and sq2_hls; the HLS mandatory points in 10 and 10b "
              "(_hls_set_for_cell); 09c's inputs in 14 (run_dose_response); the "
              "feasibility table in 15. D4.8: declared in stage_inputs (03b, 10 and "
              "through it 10b, 14, 15) or recorded through 10's unit_file_paths "
              "(10d, 10e, sq2_hls)",
    "D4.6-3": "04's /outputs globbed data/raw/acs_*.parquet and so listed 04b's B01001 "
              "and B03002 pulls; 04b's /outputs listed its processed file only. "
              "D4.8: 04.own_outputs, 04b lists its raw pulls; realised at the next "
              "ACS pull",
    "D4.6-4": "10_SQ2_threshold's manifest /inputs came from a dict of three files, "
              "so the two Census files its stage_inputs declares were not hashed. "
              "D4.8: the manifest hashes the declaration (manifest_inputs)",
    "D4.6-5": "in a pass 03 read the pass tree's nfip_sfh_primary.parquet but "
              "declared and recorded the primary tree's (stage_inputs(_base)). D4.8: "
              "stage_inputs(base_dir, run_root); until the pass 03 of run_d48 the "
              "diagram's S_00 -> P_03 edge is that record",
    "D4.7b-1": "scripts/sq2_dii_diagnostic.py read the DII thesis-primary residual "
               "diagnostics of 10 and no declaration named the read; its committed "
               "manifest (CL-4.7) predates core_io.stage_manifest and lists no inputs "
               "and no outputs. D4.7b: stage_inputs of its own, recorded in the "
               "manifest; the outputs pre-listed until run_d47b",
    "FIG-LR-1": "15 draws the long-run figure 1978-2025 from two new tracked "
                "references (declared in stage_inputs) and copies the reform "
                "events beside its tables; until run_fig_lr its committed manifest "
                "does not list the copy, so the copy is pre-listed",
    "FIG-SM-1": "scripts/stakeholder_map.py draws the stakeholder map from two new "
                "tracked references (declared in stage_inputs) and writes a stage "
                "manifest; until run_fig_sm no manifest is committed, so its two "
                "figures and the manifest itself are pre-listed",
}
# Stages whose manifest paths are relative to the run root (base_dir=RUN_ROOT),
# so in a pass "data/..." is the pass tree's and "../../data/raw" the shared raw.
RUN_ROOT_RELATIVE: frozenset[str] = frozenset({"13_figures"})
# The arguments stage_inputs() takes, by parameter name, for a primary run.
DECLARED_ARGS = ("base_dir", "proc_dir", "nfip_path", "years", "run_root")
ENTRY = re.compile(r"^(?:INPUTS {4}|OUTPUTS {3}| {10})"
                   r"((?:data|output|pairs|docs|hansen|tests)/\S+)")
FIELD = re.compile(r"^[A-Z][A-Z ]*[A-Z] {2,}\S|^[A-Z]+$")


def normalise(path: str) -> str:
    """Repository-relative, "/" separators, every four-digit year as <year>."""
    p = path.replace("\\", "/")
    if os.path.isabs(p):
        p = os.path.relpath(p, REPO).replace("\\", "/")
    prefix = PASS_PREFIX if p.startswith(PASS_PREFIX) else ""    # the pass tree keeps its name
    return prefix + re.sub(r"(?<![0-9])(?:19|20)[0-9]{2}(?![0-9])", "<year>", p[len(prefix):])


def tag(stage: str) -> str:
    """The short name a header uses for a stage: 03b, 07b, sq2_hls, 10_SQ2_threshold."""
    if stage.startswith("10_SQ2_"):
        return stage
    m = re.match(r"([0-9]+[a-z]?)_", stage)
    return m.group(1) if m else stage


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True,
                          cwd=REPO).stdout


@cache
def tracked() -> frozenset[str]:
    """Every git-tracked path under output/ and pairs/."""
    return frozenset(_git("ls-files", "output", "pairs").split())


def _manifest(path: str) -> dict:
    with open(os.path.join(REPO, path), encoding="utf-8") as fh:
        return json.load(fh)


def recorded_inputs(m: dict) -> list[str]:
    """/inputs as paths: a list of {path, ...} records, or the legacy dict of
    name -> path (sha256 entries skipped)."""
    ins = m.get("inputs")
    if isinstance(ins, list):
        return [r["path"] for r in ins if isinstance(r, dict) and isinstance(r.get("path"), str)]
    if isinstance(ins, dict):
        return [v for k, v in ins.items() if isinstance(v, str) and not k.endswith("sha256")]
    return []


def _is_log(path: str) -> bool:
    """A run log (output/logs/, in either tree): untracked, named in RUN, not indexed."""
    return path.replace("\\", "/").split(PASS_PREFIX)[-1].startswith("output/logs/")


def recorded_outputs(m: dict) -> list[str]:
    """/outputs as paths, plus the figures a stage records under figure_sha256
    (11, 11b, 15) rather than in /outputs."""
    outs = m.get("outputs")
    paths = [o if isinstance(o, str) else o.get("path", "") for o in outs
             if isinstance(o, (str, dict))] if isinstance(outs, list) else []
    figs = m.get("figure_sha256")
    return paths + (list(figs) if isinstance(figs, dict) else [])


def _load_stage(stage: str):
    src = os.path.join(REPO, "src")
    for p in (src, REPO):
        if p not in sys.path:
            sys.path.insert(0, p)
    spec = importlib.util.spec_from_file_location(f"io_index_{stage}",
                                                  _module_path(stage))
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


@cache
def declared_inputs(stage: str) -> frozenset[str]:
    """stage_inputs(...) with the primary-run arguments; empty if the stage
    defines none. Paths only - no file is opened."""
    if "FIA_PAIR" in os.environ and os.environ["FIA_PAIR"]:
        raise RuntimeError("io_index describes the primary run; unset FIA_PAIR")
    module = _load_stage(stage)
    func = getattr(module, "stage_inputs", None)
    if func is None:
        return frozenset()
    import core_io  # noqa: PLC0415 - importable only after _load_stage set sys.path
    proc = os.path.join(REPO, "data", "processed")
    values = {"base_dir": REPO, "proc_dir": proc, "run_root": None,
              "nfip_path": os.path.join(proc, core_io.NFIP_ANALYSIS_FILENAME),
              "years": core_io.run_context().years}
    params = inspect.signature(func).parameters
    kwargs = {k: values[k] for k in params if k in DECLARED_ARGS}
    return frozenset(normalise(i.path) for i in func(**kwargs))


@cache
def stage_io(stage: str, lane: str = "primary") -> tuple[frozenset[str], frozenset[str]]:
    """(inputs, outputs) of a stage, normalised. lane="pass" reads the
    pairs/2024_2025/ manifest copies only (no declaration)."""
    ins: set[str] = set()
    outs: set[str] = set()
    found = False
    for man in MODULES[stage]:
        path = PASS_PREFIX + man if lane == "pass" else man
        if path not in tracked():
            continue
        found = True
        m = _manifest(path)
        rec_in, rec_out = recorded_inputs(m), recorded_outputs(m)
        if lane == "pass" and stage in RUN_ROOT_RELATIVE:
            rec_in = [posixpath.normpath(PASS_PREFIX + p) for p in rec_in]
            rec_out = [posixpath.normpath(PASS_PREFIX + p) for p in rec_out]
        ins |= {normalise(p) for p in rec_in}
        outs |= {normalise(p) for p in rec_out if p and not _is_log(p)}
        outs.add(normalise(path))
    if lane == "primary":
        ins |= declared_inputs(stage)
    if lane == "primary" or found:
        # in a pass, the run's own files sit under the pass tree
        def lane_path(p: str) -> str:
            return PASS_PREFIX + p if lane == "pass" and p.startswith(("data/processed/",
                                                                      "output/")) else p
        ins |= {lane_path(p) for p in EXTRA_INPUTS.get(stage, ())}
        outs |= {lane_path(p) for p in EXTRA_OUTPUTS.get(stage, ())}
        if lane == "primary":
            outs |= set(EXTRA_OUTPUTS_PRIMARY.get(stage, ()))
        outs -= {lane_path(p) for p in EXCLUDE_OUTPUTS.get(stage, ())}
    return frozenset(ins), frozenset(outs)


@cache
def producers(lane: str = "primary") -> dict[str, str]:
    """normalised path -> the stage whose manifests list it as an output."""
    out: dict[str, str] = {}
    for stage in MODULES:
        for p in stage_io(stage, lane)[1]:
            out.setdefault(p, stage)
    return out


@cache
def readers() -> dict[str, tuple[str, ...]]:
    """{path: the stages that read it}, from the index."""
    out: dict[str, list[str]] = {}
    for stage in MODULES:
        for p in stage_io(stage)[0]:
            out.setdefault(p, []).append(stage)
    return {p: tuple(v) for p, v in out.items()}


@cache
def test_pins() -> tuple[str, ...]:
    """The data/processed patterns the two regression baselines capture."""
    pats: list[str] = []
    for f in ("tests/capture_sq1_baseline.py", "tests/capture_sq2_baseline.py"):
        with open(os.path.join(REPO, f), encoding="utf-8") as fh:
            pats += re.findall(r'"(data/processed/[^"]+)"', fh.read())
    return tuple(normalise(p) for p in pats)


def source_of(path: str, stage: str) -> str:
    """The annotation of an input: the producing stage, or the kind of file."""
    prod = producers().get(path)
    if prod and prod != stage:
        return tag(prod)
    for prefix, label in (("data/raw/", "raw download"), ("data/reference/", "reference"),
                          ("hansen/", "Hansen's files"), ("docs/", "document"),
                          ("output/", "tracked table")):
        if path.startswith(prefix):
            return label
    return "?"


def readers_of(path: str, stage: str) -> str:
    """The annotation of an output: the stages that read it; for an unread
    intermediate, whether a test pins it."""
    rs = [tag(r) for r in readers().get(path, ()) if r != stage]
    if rs:
        return "-> " + ", ".join(rs)
    if path.startswith("data/"):
        if any(fnmatch.fnmatch(path, p) for p in test_pins()):
            return "-> no stage; pinned by the regression baseline"
        return "-> no stage (inspection artefact)"
    return ""


def header_entries(stage: str) -> tuple[list[str], list[str]]:
    """The generated entry lines (without the 10-column prefix) of INPUTS and OUTPUTS."""
    ins, outs = stage_io(stage)
    width = 99 - 10

    def fmt(path: str, note: str) -> list[str]:
        if not note:
            return [path]
        one = f"{path}  {note}"
        if len(one) <= width:
            return [one]
        out, line = [path], "   "
        for word in note.split(" "):
            if len(line) + 1 + len(word) > width:
                out.append(line)
                line = "      "
            line += " " + word
        return out + [line]

    in_lines = [line for p in sorted(ins) for line in fmt(p, "<- " + source_of(p, stage))]
    out_lines = [line for p in sorted(outs) for line in fmt(p, readers_of(p, stage))]
    return in_lines, out_lines


def module_docstring_lines(stage: str) -> list[str]:
    """The lines of an indexed module's docstring (src/ or scripts/)."""
    with open(_module_path(stage), encoding="utf-8") as fh:
        text = fh.read()
    start = text.index('"""') + 3
    return text[start:text.index('"""', start)].split("\n")


def header_paths(stage: str) -> tuple[set[str], set[str]]:
    """The entry paths the header's INPUTS and OUTPUTS fields list."""
    blocks: dict[str, set[str]] = {"INPUTS": set(), "OUTPUTS": set()}
    current = None
    for line in module_docstring_lines(stage):
        if FIELD.match(line):
            current = line.split()[0] if line.split()[0] in blocks else None
        if current is None:
            continue
        m = ENTRY.match(line)
        if m:
            blocks[current].add(m.group(1))
    return blocks["INPUTS"], blocks["OUTPUTS"]


def drift(stage: str) -> list[str]:
    """Where a stage's header INPUTS/OUTPUTS disagree with the index."""
    ins, outs = stage_io(stage)
    h_in, h_out = header_paths(stage)
    msgs = [f"INPUTS lacks {p}" for p in sorted(ins - h_in)]
    msgs += [f"INPUTS lists {p}, which the index does not" for p in sorted(h_in - ins)]
    msgs += [f"OUTPUTS lacks {p}" for p in sorted(outs - h_out)]
    msgs += [f"OUTPUTS lists {p}, which the index does not" for p in sorted(h_out - outs)]
    return msgs


# ---------------------------------------------------------------- Mermaid
def _node(stage: str, lane: str) -> str:
    return ("P_" if lane == "pass" else "S_") + re.sub(r"\W", "_", stage)


def _file_node(path: str) -> str:
    return "F_" + re.sub(r"\W", "_", path)


def _label(paths: list[str], limit: int = 3) -> str:
    names = sorted({os.path.basename(p) for p in paths})
    shown = names[:limit] + ([f"+{len(names) - limit} more"] if len(names) > limit else [])
    return "<br/>".join(n.replace("<year>", "YYYY") for n in shown)


def _sink(path: str) -> str | None:
    """The output group a tracked table or figure belongs to."""
    p = path[len(PASS_PREFIX):] if path.startswith(PASS_PREFIX) else path
    parts = p.split("/")
    if parts[:2] == ["output", "tables"]:
        return "output/tables/" + parts[2]
    if parts[:2] == ["output", "figures"]:
        return "output/figures"
    return None


def mermaid() -> tuple[str, list[tuple[str, str, str, str]]]:
    """The data-flow diagram source and its edge rows, both lanes."""
    lines = ["flowchart LR"]
    edge_rows: list[tuple[str, str, str, str]] = []
    for lane, title in (("primary", "primary run (config.YEARS)"),
                        ("pass", "2024_2025 pass (FIA_PAIR=2024_2025)")):
        stages = [s for s in MODULES if lane == "primary" or any(
            PASS_PREFIX + m in tracked() for m in MODULES[s])]
        lines.append(f'  subgraph {lane.upper()}["{title}"]')
        lines.append("    direction LR")
        for s in stages:
            lines.append(f'    {_node(s, lane)}(["{s}"])')
        lines.append("  end")
        prim = producers("primary")
        own = producers(lane)
        externals: dict[str, list[str]] = {}
        stage_edges: dict[tuple[str, str], list[str]] = {}
        sink_edges: dict[tuple[str, str], list[str]] = {}
        for s in stages:
            ins, outs = stage_io(s, lane)
            for p in ins:
                src_stage = own.get(p) or prim.get(p)
                src_lane = lane if p in own else "primary"
                if src_stage and src_stage != s:
                    key = (_node(src_stage, src_lane), _node(s, lane))
                    stage_edges.setdefault(key, []).append(p)
                elif not src_stage:
                    externals.setdefault(p, []).append(s)
            for p in outs:
                sink = _sink(p)
                if sink and not p.endswith(".json"):
                    sink_edges.setdefault((_node(s, lane), sink), []).append(p)
        for p, users in sorted(externals.items()):
            # one node per file: the pass lane draws its edges to the same node
            lines.append(f'  {_file_node(p)}[/"{p.replace("<year>", "YYYY")}"/]')
            for u in users:
                lines.append(f"  {_file_node(p)} --> {_node(u, lane)}")
                edge_rows.append((lane, p, "", u))
        for (a, b), ps in sorted(stage_edges.items()):
            lines.append(f'  {a} -->|"{_label(ps)}"| {b}')
            for p in sorted(ps):
                edge_rows.append((lane, p, a, b))
        for (a, sink), ps in sorted(sink_edges.items()):
            node = ("PT_" if lane == "pass" else "T_") + re.sub(r"\W", "_", sink)
            lines.append(f'  {node}[("{(PASS_PREFIX if lane == "pass" else "") + sink}")]')
            lines.append(f'  {a} -->|"{len(ps)} file{"s" if len(ps) != 1 else ""}"| {node}')
    return "\n".join(dict.fromkeys(lines)) + "\n", edge_rows


def data_flow_md() -> str:
    """The text of docs/data_flow.md: diagram, edge table, findings."""
    head = _git("rev-parse", "--short", "HEAD").strip()
    diagram, rows = mermaid()
    out = [
        "# Data flow",
        "",
        "Generated by `python scripts/io_index.py --mermaid` from the committed",
        f"manifests (and each stage's `stage_inputs()` declaration) at {head}; do not",
        "edit by hand. Stages are the rounded nodes; a slanted node is a file no stage",
        "writes (raw downloads, reference tables, Hansen's files); a cylinder is a",
        "group of result tables or the figures. An edge between two stages carries",
        "the names of the files the second reads from the first (YYYY = every year).",
        "The pass lane reads the primary tree's level files (ACS, the baseline FIAR);",
        "those edges cross the lanes.",
        "",
        "```mermaid",
        diagram.rstrip("\n"),
        "```",
        "",
        "## Every edge",
        "",
        "| Lane | File | From | To |",
        "|---|---|---|---|",
    ]
    for lane, p, a, b in sorted(rows, key=lambda r: (r[0] != "primary", r[3], r[1])):
        src = a.split("_", 1)[1] if a else "(no stage)"
        dst = b if not b.startswith(("S_", "P_")) else b.split("_", 1)[1]
        out.append(f"| {lane} | `{p}` | {src} | {dst} |")
    out += ["", "## Where the record misses the code", "",
            "The index adds what a stage reads or writes without declaring it",
            "(`EXTRA_INPUTS`, `EXTRA_OUTPUTS`) and drops what a manifest claims",
            "wrongly (`EXCLUDE_OUTPUTS`), each under a finding:", ""]
    def md(text: str) -> str:
        return text.replace("<", "&lt;").replace(">", "&gt;").replace("*", "\\*")
    out += [f"- **{k}** {md(v)}." for k, v in FINDINGS.items()]
    out.append("")
    out.append("Stages not in the index: " + "; ".join(
        f"`{k}` ({v})" for k, v in NOT_INDEXED.items()) + ".")
    out.append("")
    return "\n".join(out)


def main() -> int:
    """--headers STAGE, --mermaid, or (default) check every header; exit code."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--headers", metavar="STAGE")
    ap.add_argument("--mermaid", action="store_true")
    a = ap.parse_args()
    if a.headers:
        ins, outs = header_entries(a.headers)
        print("INPUTS    " + ("\n          ".join(ins) if ins else "(none)"))
        print("OUTPUTS   " + ("\n          ".join(outs) if outs else "(none)"))
        return 0
    if a.mermaid:
        with open(os.path.join(REPO, "docs", "data_flow.md"), "w", encoding="utf-8",
                  newline="\n") as fh:
            fh.write(data_flow_md())
        print("wrote docs/data_flow.md")
        return 0
    bad = 0
    for stage in MODULES:
        msgs = drift(stage)
        bad += bool(msgs)
        print(f"{'OK  ' if not msgs else 'DRIFT'} {stage}")
        for m in msgs:
            print("      " + m)
    print(f"{len(MODULES) - bad} of {len(MODULES)} headers agree with the index")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
