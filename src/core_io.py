"""core_io.py - run context, provenance and file I/O for every stage

PURPOSE   Makes a stage's run reproducible: where it may read and write in this
          pass, which commit, interpreter and input files produced an artefact,
          and the manifest that records it. It knows about files, hashes, git,
          the interpreter and the console, and nothing about what any stage
          computes. Imported by every stage, by the family cores and by the
          scripts.
INPUTS    none (library). Reads only when called: data/reference/
          cpi_u_reference.csv (load_cpi_u), data/provenance.json and the
          environment files (provenance_block), git, and the files a caller
          hashes.
OUTPUTS   1 run context   RunContext, run_context, run_root, repo_root,
                          primary_years, assert_not_primary_tree, primary_input,
                          primary_reads_extra, require_primary_run,
                          FIA_PAIR_ENV, FIA_UNIVERSE_ENV, PAIR_YEARS,
                          PRIMARY_ONLY_STAGES, ARTEFACT_TREES
          2 file identity sha256_file, project_relative, tracked_digest,
                          table_content_digest, cached_content_digest,
                          content_digest_eligible, CONTENT_DIGEST_VERSION,
                          seed_content_digest_session,
                          CONTENT_DIGEST_SESSION_CACHE_ENV
          3 layering      load_sibling
          4 git state     git_state, require_clean_working_tree
          5 environment   environment_info, ENVIRONMENT_FILES, PROVENANCE_FILE
          6 provenance    file_provenance, provenance_block
          7 console       Tee, utf8_console
          8 inputs        StageInput, validate_inputs, assert_inputs_not_stale,
                          recorded_input_hashes, assert_producer_inputs_current,
                          TRACKED_REFERENCE_ORIGIN
          9 manifest      stage_manifest, input_record, write_table, write_csv,
                          figure_hashes, write_manifest, is_text_column
          10 references   load_cpi_u, CPI_U_REFERENCE_PATH,
                          CPI_U_REFERENCE_FILENAME, CPI_U_SERIES_ID
          11 names        the file names more than one module types:
                          *_FILENAME, *_FILENAME_TMPL, *_TABLE,
                          SQ1_*_MANIFEST, HLS_ALGORITHM_DOC
          12 attrition    apply_filter, print_attrition_report, AttritionLog
CONTENTS  1 RUN CONTEXT                                    RunContext
          2 FILE IDENTITY                                  sha256_file
          3 THE LAYERING RULE AND SIBLING-STAGE IMPORT     load_sibling
          4 GIT STATE                                      git_state
          5 ENVIRONMENT                                    environment_info
          6 PROVENANCE                                     file_provenance
          7 CONSOLE LOGGING                                Tee
          8 INPUT DECLARATION, VALIDATION AND STALENESS    StageInput
          9 MANIFEST SCAFFOLDING AND TABLE WRITING         stage_manifest
          10 VERSIONED REFERENCE TABLES                    load_cpi_u
          11 ARTEFACT NAMES                                NFIP_ANALYSIS_FILENAME
          12 FILTER ATTRITION                              apply_filter
CONTRACT  Importing this module MUST NOT print anything, read or write any
          file, run a subprocess or mutate global state; every helper touches
          the filesystem, git or the console only when CALLED. Holds THE
          LAYERING RULE (section 3), which core_stats, core_geo and sq2_core
          point to. Tests monkeypatch PAIR_YEARS, validate_inputs,
          require_clean_working_tree, load_cpi_u, assert_producer_inputs_current,
          write_table and write_manifest (test_pass_safety, test_sq1_core,
          test_sq1_appendix, test_sq2_eta_diagnostics): each is read through
          this module at call time. test_nfip_v2_provenance_pull reads this
          file's text for PROVENANCE_FILE; test_pass_safety exempts it from the
          BASE_DIR sweep by name and pins require_primary_run's message.
REGISTER  D9; A3 (run context); X-023; X-025; C24; A8.5; CL-4.1; PASS-1;
          D4.1 (F-134, F-135, F-48, F-49, F-50); D4.2; D4.4
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import platform
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING

if TYPE_CHECKING:                    # annotations only; False at runtime, so the
    import pandas as pd  # IMPORT CONTRACT above is not weakened

_SRC_DIR: str = os.path.dirname(os.path.abspath(__file__))

# =============================================================
# 1  RUN CONTEXT — the two roles of the project root, separated
# =============================================================
# The project root has two roles that must be separable: the GIT ROOT (what
# identifies the repository — the clean-tree guard, the commit, the tracked
# digest, the path a thesis-facing artefact is relativised against) and the
# DATA/OUTPUT ROOT (where `data/processed`, `output/tables` and `output/logs`
# live). A time pass has to move the second without moving the first, so the
# two are separated here:
#
#     repo_root()   always the checkout. Never moves.
#     run_root()    the data/output root. Moves under FIA_PAIR.
#
# With the environment variable unset the two are the same string, so every
# path in the project is character-identical to the single-root layout's. That
# identity is the acceptance criterion, not a hope: it is proved by
# `tests/test_pass_safety.py::test_context_unset_is_identity`.
#
# WHY AN ENVIRONMENT VARIABLE AND NOT A CLI FLAG
# ----------------------------------------------
# A pass is a property of a whole RUN — a dozen stages in sequence, each its own
# process. A flag would have to be threaded through every one of them and would
# be forgotten on exactly one, which is the failure that silently mixes a pass
# result into the primary tree. The variable is set once for the sequence and
# read at import, so a stage cannot be run "half in" a pass.
#
# WHY THE PASS SEGMENT SITS AT THE ROOT
# -------------------------------------
# `<repo>/pairs/2024_2025/output/tables/...`, not
# `<repo>/output/tables/pairs/2024_2025/...`. One prefix decides everything
# below it, so a stage that forgets to route ONE path cannot land that path in
# the primary tree — it lands nowhere and fails loudly. The alternative layout
# needs each tree to be re-rooted separately, and any site that is missed writes
# into the primary tree successfully and silently. The invariant is worth more
# than the prettier directory listing.

FIA_PAIR_ENV: str = "FIA_PAIR"
#: The retired universe selector. The universe passes were removed in CL-4.1
#: (docs/decisions_sq1.md); a run that still sets this variable is refused
#: rather than silently run as the primary pass.
FIA_UNIVERSE_ENV: str = "FIA_UNIVERSE"

#: The configured pairs. `primary` takes its years from `config.YEARS`; the
#: pass carries its own, because a pass must not change when config does.
PAIR_YEARS: dict[str, tuple[int, ...] | None] = {
    "primary": None,
    "2024_2025": (2024, 2025),
}

#: The one universe. Recorded in every manifest's pass block as a constant.
PRIMARY_UNIVERSE: str = "owner_sfh"

PASS_ROLE_BY_PAIR: dict[str, str] = {
    "primary": "primary",
    "2024_2025": "replication_2024_2025",
}

#: The three trees re-rooted and guarded here. `data/raw` and `data/reference`
#: are SHARED (one download, one CPI table). `output/figures` also moves under a
#: pass (13 writes it from run_root()) but is not listed, so the guard does not
#: cover it: a register finding of D3.0.
REROOTED_TREES: tuple[tuple[str, ...], ...] = (
    ("data", "processed"),
    ("output", "tables"),
    ("output", "logs"),
)


@dataclass(frozen=True)
class RunContext:
    """What pass this process is running, and where it may write.

    `universe` is always PRIMARY_UNIVERSE. It stays a field so that every
    manifest keeps recording it, exactly as the committed manifests do.

    `years` is a PROPERTY, not a field, and that is deliberate. Resolving the
    primary pair's years needs `config`, which a fresh clone does not have; the
    ROOTS need nothing. Keeping them apart means `run_root()` — the thing every
    path expression in the project calls — stays answerable without a
    personal config, so core_io remains importable exactly as its layering rule
    promises. Only a caller that actually asks for `years` pays that cost.
    """
    pair: str
    universe: str
    pass_role: str
    repo_root: str
    run_root: str
    processed_dir: str
    tables_dir: str
    logs_dir: str

    @property
    def years(self) -> tuple[int, ...]:
        """The two analysis years of this run's pair, as a sorted tuple.

        Resolved on access from config (the primary pair) or the pass's pair name, and
        validated here: anything but exactly two years raises ValueError, because the
        pipeline reads min(YEARS) / max(YEARS) as baseline and current at many sites
        and none of them is defined for a third year."""
        years = _resolve_years(self.pair)
        # The pipeline's many min/max(YEARS) sites assume exactly two years, so
        # a third year is refused rather than silently producing a design
        # nobody has specified.
        if len(years) != 2:
            raise ValueError(
                f"the analysis years for pair {self.pair!r} are {list(years)}; "
                "exactly two are required. The pipeline reads "
                "min(YEARS)/max(YEARS) as 'baseline' and 'current' at many sites, "
                "none of them defined for a third year.")
        return years

    @property
    def is_primary(self) -> bool:
        """True when this run is the primary pair (no FIA_PAIR set), False in a pass.

        The stages branch on it for what only the primary run does: the levels of SQ1
        and SQ3, the primary-only stages (require_primary_run)."""
        return self.pair == "primary"

    def as_pass_block(self) -> dict[str, object]:
        """Which pass produced an artefact — WITHOUT `years`.

        This is the block `stage_manifest` emits on every manifest. It
        deliberately omits `years`, because resolving them for the primary
        pair imports `config`, which is gitignored and absent from a fresh
        clone or a CI checkout: putting `years` here would make EVERY manifest
        build — and so every stage, and the tests that build a manifest — fail
        without a personal config. The years of a run are already recorded by
        the stages that have them (as `config.years` in their own `extra`).
        See `years` above for the same reasoning about `run_root()`.

        Returns {pair, universe, pass_role}, read from this context; no argument.
        """
        return {"pair": self.pair, "universe": self.universe,
                "pass_role": self.pass_role}


def repo_root() -> str:
    """The checkout root. Derived from this file, so it is right in a worktree,
    a clone or a CI checkout, and it never moves under a pass."""
    return os.path.dirname(_SRC_DIR)


def _env(name: str) -> str:
    return (os.environ.get(name) or "").strip()


def _resolve_years(pair: str) -> tuple[int, ...]:
    """The analysis years for *pair*.

    `config` is imported HERE rather than at module level: core_io is the neutral
    layer and must stay importable without a personal config (a fresh clone has
    none). Only the primary pair needs it.
    """
    fixed = PAIR_YEARS[pair]
    if fixed is not None:
        return fixed
    import config  # noqa: PLC0415 — see above
    return tuple(config.YEARS)


def run_context() -> RunContext:
    """Resolve FIA_PAIR into roots, years and a pass role.

    Not cached. Reading an environment variable and joining six paths is far
    cheaper than the confusion a stale cache causes in a test that sets the
    variable per case, and no stage calls this in a loop.

    Raises on an unknown pair, and whenever the retired FIA_UNIVERSE is set.
    The `len(years) == 2` rule is enforced by `RunContext.years`, where the
    years are actually resolved.
    """
    pair = _env(FIA_PAIR_ENV) or "primary"
    universe = _env(FIA_UNIVERSE_ENV)

    if universe:
        raise ValueError(
            f"{FIA_UNIVERSE_ENV}={universe!r} is set, but the universe passes "
            f"were removed (CL-4.1, docs/decisions_sq1.md). Unset the variable; "
            f"every run is on {PRIMARY_UNIVERSE}.")
    if pair not in PAIR_YEARS:
        raise ValueError(
            f"{FIA_PAIR_ENV}={pair!r} is not a configured pair. "
            f"Known: {sorted(PAIR_YEARS)}. Unset the variable for the primary pass.")

    root = repo_root()
    if pair != "primary":
        run = os.path.join(root, "pairs", pair)
        role = PASS_ROLE_BY_PAIR[pair]
    else:
        run = root                                   # identity: nothing moves
        role = "primary"

    return RunContext(
        pair=pair, universe=PRIMARY_UNIVERSE, pass_role=role,
        repo_root=root, run_root=run,
        processed_dir=os.path.join(run, "data", "processed"),
        tables_dir=os.path.join(run, "output", "tables"),
        logs_dir=os.path.join(run, "output", "logs"),
    )


def run_root() -> str:
    """The data/output root of this process: repo_root() on the primary pass,
    pairs/<pair> under a pass (FIA_PAIR). No argument; read from run_context(),
    so a stage resolves its data/processed, output/tables and output/logs from the
    same place as every other stage of the run."""
    return run_context().run_root


def primary_years() -> tuple[int, ...]:
    """`config.YEARS` — the PRIMARY pair, whatever pass is running.

    A different question from `run_context().years`, which is THIS run's pair.
    Some quantities are deliberately national-primary and must not be re-derived
    per pass — the income-tercile cut points above all. Bands cut on each pass's
    own baseline would put the same tract in different income groups depending
    on which pass looked at it, and the passes would stop being comparable,
    which is the only reason for running them side by side.

    Takes no argument; returns the primary pair's years as a sorted tuple.
    """
    return _resolve_years("primary")


def assert_not_primary_tree(path: str, ctx: RunContext | None = None) -> str:
    """Refuse a path that a pass would resolve into the primary tree.

    The last line of defence behind the root split: if a stage builds a path from
    `repo_root()` by mistake — or from a hard-coded string — a non-primary run
    must not write it. Returns *path* unchanged so it can wrap
    a path expression at the point of use.
    """
    ctx = ctx or run_context()
    if ctx.is_primary:
        return path
    target = os.path.abspath(path)
    for tree in REROOTED_TREES:
        primary = os.path.abspath(os.path.join(ctx.repo_root, *tree))
        if target == primary or target.startswith(primary + os.sep):
            raise RuntimeError(
                f"refusing to touch the primary tree from a non-primary run.\n"
                f"    pass_role : {ctx.pass_role}\n"
                f"    path      : {target}\n"
                f"    primary   : {primary}\n"
                f"    This path was built from repo_root() where it should have "
                f"used run_root(). Route it through core_io.run_context().")
    return path


#: Trees whose UNTRACKED files the clean-tree guard excuses. A stage that writes
#: a result table must not make the tree dirty for every stage after it, or the
#: chain could never run without --allow-dirty and every manifest of the thesis
#: run would record a dirty tree.
#:
#: `pairs/` is on the list because a pass writes its whole tree under it:
#: without it the FIRST stage of a pass would leave
#: untracked files that the SECOND stage refuses to start on — the guard would
#: make a pass unrunnable. Only UNTRACKED files, and only here: a modified or
#: deleted TRACKED file still counts wherever it lives, and an untracked file
#: anywhere else (a new source file, say) still counts.
ARTEFACT_TREES: tuple[str, ...] = ("output/", "data/", "pairs/")


#: Stages that are defined for the primary pass only.
#: Nothing in the pass chain (PASS-1, R3) invokes these under a pass,
#: and a stage whose paths merely RESOLVE is not the same as a stage
#: whose design has been specified for that cell. They abort at start rather
#: than quietly producing an artefact nobody has agreed the meaning of.
#:
#: 09 and 09b: root mixing (X-025). 11b and 11c: outside the pass chain.
PRIMARY_ONLY_STAGES: tuple[str, ...] = (
    "03b_counting_unit_diagnostic",
    "03c_rate_generation_cohorts",
    "09_SQ1_national",
    "09b_SQ1_robustness",
    "09d_benchmark_appendix",
    "09e_income_basis_comparison",
    "09f_SQ1_benchmark_2020",
    "11b_SQ3_coverage_gaps",
    "11c_SQ3_group_means",
    "14_casestudies",
    "14b_casestudies_robustness",
    "15_nfip_long_run_policy_count",
)


def primary_input(relpath: str) -> str:
    """The PRIMARY tree's copy of a shared input, for any run (PASS-1).

    A pass rebuilds only the change-outcome chain; the inputs it shares with the
    primary run (acs_analysis and fiar_tract of the reference year, the NRI
    tract index, and the NFIP analysis file for 07b's in-force check) exist only
    in the primary tree and are READ there, never rebuilt or copied. On the
    primary pass this is exactly the path run_root() would give. Read-only: every write still goes
    through run_root() and assert_not_primary_tree. A stage records what it read
    this way with primary_reads_extra().
    """
    return os.path.join(repo_root(), *str(relpath).replace("\\", "/").split("/"))


def primary_reads_extra(paths: Sequence[str]) -> dict[str, object]:
    """The manifest block of primary-tree reads (PASS-1), to splat
    into a stage manifest's ``extra``. Empty on the primary pass, whose manifest
    is unchanged. In a pass: one file_provenance record (path relative to the
    repository root, sha256, size, mtime) per declared input that lies OUTSIDE
    the pass's run root - the files the pass reads from the primary tree.

    *paths* are the stage's declared input paths (absolute); returns {} or
    {"primary_tree_reads": [file_provenance record, ...]}."""
    ctx = run_context()
    if ctx.is_primary:
        return {}
    own = os.path.normcase(os.path.normpath(ctx.run_root)) + os.sep
    shared = [p for p in paths
              if not os.path.normcase(os.path.normpath(p)).startswith(own)]
    return {"primary_tree_reads": [file_provenance(p, repo_root()) for p in shared]}


def require_primary_run(stage_name: str, ctx: RunContext | None = None) -> None:
    """Abort *stage_name* when a pass is configured.

    Called at the top of `main()` in every stage listed in PRIMARY_ONLY_STAGES.
    """
    ctx = ctx or run_context()
    if ctx.is_primary:
        return
    raise SystemExit(
        f"stage {stage_name} is not defined for pass {ctx.pair}; see "
        f"PASS-1 in docs/decisions_sq1.md")


# =============================================================
# 2  FILE IDENTITY
# =============================================================

def sha256_file(path: str, chunk: int = 1 << 20) -> str:
    """SHA-256 of a file, streamed so the multi-hundred-MB NFIP parquet does not
    have to be held in memory."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


#: F-134/F-135 (D4.1, 2026-10-06). A byte digest says two FILES are equal; for an
#: untracked intermediate that a producer rewrites, the question a manifest has
#: to answer is whether the CONTENT is equal. The content digest is recorded
#: beside the byte digest, never instead of it, and its value carries this tag
#: so a later definition cannot be mistaken for this one.
CONTENT_DIGEST_VERSION: str = "content-v1"
#: Inputs that get a content digest: the untracked intermediates. Raw extracts
#: keep their byte digest only (their bytes ARE the provenance) and tracked
#: tables are compared by git and the regression ledgers.
_CONTENT_DIGEST_SUFFIXES: tuple[str, ...] = (".parquet", ".csv")
#: The per-directory cache of content digests, keyed by file name and byte
#: digest, so a file version is digested once however many stages read it.
CONTENT_DIGEST_CACHE: str = ".content_digest.json"
#: Setting this environment variable to "off" stops the cache from being
#: WRITTEN (it is still read). tests/conftest.py sets it for the session, so a
#: test that builds a manifest over real inputs - or starts a stage that does,
#: as test_sq1_appendix starts 09d - never writes under data/.
CONTENT_DIGEST_CACHE_ENV: str = "FIA_CONTENT_DIGEST_CACHE"
#: D4.2: a second cache, one JSON file named by this environment variable and
#: kept OUTSIDE the project tree, keyed by (file suffix, byte digest) rather than
#: by directory. tests/conftest.py points it at a pytest temp file, so a file
#: version is digested once per test session even when the reader is a stage
#: subprocess in an isolated temporary root, where no sidecar exists and none
#: may be written. Unset, nothing is read or written there.
CONTENT_DIGEST_SESSION_CACHE_ENV: str = "FIA_CONTENT_DIGEST_SESSION_CACHE"
_CONTENT_NA: str = "\x00NA"
#: In-process memo in front of table_content_digest, keyed by (absolute path,
#: size, mtime_ns, byte digest): a stage that digests the same input for its
#: producer guard and again for its manifest pays once.
_CONTENT_DIGEST_MEMO: dict[tuple[str, int, int, str], str] = {}


def content_digest_eligible(relpath: str) -> bool:
    """Whether a project-relative *relpath* gets a content digest: a parquet or
    CSV file under data/processed/ (primary tree) or pairs/<pair>/data/processed/
    (a pass tree). Returns a bool and reads nothing."""
    rel = relpath.replace("\\", "/")
    in_processed = (rel.startswith("data/processed/")
                    or (rel.startswith("pairs/") and "/data/processed/" in rel))
    return in_processed and rel.endswith(_CONTENT_DIGEST_SUFFIXES)


def _canonical_column(series: pd.Series) -> pd.Series:
    """One column in the content-v1 canonical form.

    Numbers (bool included) become float64, so a value written as int 3 and as
    float 3.0 is the same content; -0.0 becomes 0.0 and every NaN the one
    canonical NaN. Everything else becomes text, every missing value one
    sentinel. Integers beyond 2**53 lose precision here - none of the project's
    intermediates carries one (identifiers are strings)."""
    import numpy as np
    import pandas as pd
    if pd.api.types.is_numeric_dtype(series) or pd.api.types.is_bool_dtype(series):
        if series.isna().any() and pd.api.types.is_bool_dtype(series):
            return series.astype("string").fillna(_CONTENT_NA)
        values = series.astype("float64").to_numpy(copy=True)
        values[values == 0.0] = 0.0
        values[np.isnan(values)] = np.nan
        return pd.Series(values)
    first = series.first_valid_index()
    if first is not None and isinstance(series[first], (bytes, bytearray)):
        # binary columns (the NFIP `id`, an arrow.uuid extension) as hex text
        series = series.map(lambda v: v.hex() if isinstance(v, (bytes, bytearray)) else v)
    return pd.Series(series.astype("string").fillna(_CONTENT_NA).to_numpy(dtype=object))


def table_content_digest(path: str, batch_rows: int = 500_000) -> str:
    """The content-v1 digest of one parquet or CSV table at *path*.

    Canonical form: columns sorted by name; each value canonicalised by
    _canonical_column; one 64-bit hash per row (pandas.util.hash_pandas_object,
    whose key is fixed, over the canonical columns in sorted order); the row
    hashes SORTED, so row order is not content; then SHA-256 over the column
    names and the sorted row hashes. Schema metadata (pandas, arrow), dtypes and
    file layout are not content. A CSV is read as text (every cell a string), so
    its content is what was written, independent of line endings.

    Returns "content-v1:<64 hex>". Reads the file in batches of *batch_rows*, so
    memory stays bounded for the 7.7-million-row NFIP file.
    """
    import numpy as np
    import pandas as pd
    if path.endswith(".parquet"):
        import pyarrow.parquet as pq
        pf = pq.ParquetFile(path)
        columns = sorted(str(c) for c in pf.schema_arrow.names)
        frames = (b.to_pandas() for b in pf.iter_batches(batch_size=batch_rows))
    else:
        columns = sorted(str(c) for c in pd.read_csv(path, nrows=0).columns)
        frames = pd.read_csv(path, chunksize=batch_rows, dtype=str,
                             keep_default_na=False, na_filter=False)
    row_hashes = []
    for frame in frames:
        frame.columns = [str(c) for c in frame.columns]
        canon = pd.DataFrame({c: _canonical_column(frame[c]).to_numpy() for c in columns})
        row_hashes.append(pd.util.hash_pandas_object(
            canon, index=False, categorize=False).to_numpy(dtype=np.uint64))
    hashes = (np.sort(np.concatenate(row_hashes)) if row_hashes
              else np.empty(0, dtype=np.uint64))
    h = hashlib.sha256()
    h.update("\x1f".join(columns).encode("utf-8"))
    h.update(b"\x00")
    h.update(hashes.astype("<u8").tobytes())
    return f"{CONTENT_DIGEST_VERSION}:{h.hexdigest()}"


def cached_content_digest(path: str, byte_sha256: str) -> str:
    """table_content_digest(*path*), cached beside the file in
    CONTENT_DIGEST_CACHE under (file name, *byte_sha256*): a file version is
    digested once, and a rewrite with new bytes is digested again. A cache that
    cannot be read or written is ignored, never trusted half-way; with
    CONTENT_DIGEST_CACHE_ENV set to "off" nothing is written.

    Before computing, the session cache (CONTENT_DIGEST_SESSION_CACHE_ENV, when
    set) and the in-process memo are consulted; a computed digest is added to
    both. Neither lives under the project tree."""
    cache_path = os.path.join(os.path.dirname(os.path.abspath(path)), CONTENT_DIGEST_CACHE)
    name = os.path.basename(path)
    cache = _read_json_or_empty(cache_path)
    hit = cache.get(name)
    if isinstance(hit, dict) and hit.get("sha256") == byte_sha256 \
            and str(hit.get("content_sha256", "")).startswith(CONTENT_DIGEST_VERSION + ":"):
        return hit["content_sha256"]
    digest = _session_or_memo_digest(path, byte_sha256)
    if os.environ.get(CONTENT_DIGEST_CACHE_ENV, "on") == "off":
        return digest
    cache[name] = {"sha256": byte_sha256, "content_sha256": digest}
    try:
        with open(cache_path, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(cache, fh, indent=1, sort_keys=True)
    except OSError:
        pass        # an unwritable cache costs a recomputation, nothing else
    return digest


def _read_json_or_empty(path: str) -> dict:
    """The JSON object at *path*, or {} when it is missing or unreadable."""
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _session_key(name: str, byte_sha256: str) -> str:
    """The session-cache key of a file version: (suffix, byte digest)."""
    return f"{os.path.splitext(name)[1].lower()}:{byte_sha256}"


def seed_content_digest_session(session_path: str, sidecars: Sequence[str]) -> int:
    """Write the session cache at *session_path* from the CONTENT_DIGEST_CACHE
    sidecars in *sidecars*, which are only READ (a missing one is skipped).
    tests/conftest.py seeds it from the primary tree's data/processed, so a
    stage run in an isolated test root finds the digests the real runs left.
    Returns the number of entries written."""
    session = _read_json_or_empty(session_path)
    for sidecar in sidecars:
        for name, hit in _read_json_or_empty(sidecar).items():
            if isinstance(hit, dict) and isinstance(hit.get("sha256"), str) \
                    and str(hit.get("content_sha256", "")).startswith(
                        CONTENT_DIGEST_VERSION + ":"):
                session[_session_key(name, hit["sha256"])] = hit["content_sha256"]
    with open(session_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(session, fh, indent=1, sort_keys=True)
    return len(session)


def _session_or_memo_digest(path: str, byte_sha256: str) -> str:
    """table_content_digest(*path*) through the session cache and the
    in-process memo (see CONTENT_DIGEST_SESSION_CACHE_ENV, _CONTENT_DIGEST_MEMO).
    The session key is (suffix, byte digest): equal bytes read the same way have
    one content digest wherever the file lies."""
    st = os.stat(path)
    memo_key = (os.path.abspath(path), st.st_size, st.st_mtime_ns, byte_sha256)
    session_path = os.environ.get(CONTENT_DIGEST_SESSION_CACHE_ENV, "")
    session_key = _session_key(path, byte_sha256)
    if memo_key in _CONTENT_DIGEST_MEMO:
        return _CONTENT_DIGEST_MEMO[memo_key]
    if session_path:
        got = _read_json_or_empty(session_path).get(session_key)
        if isinstance(got, str) and got.startswith(CONTENT_DIGEST_VERSION + ":"):
            _CONTENT_DIGEST_MEMO[memo_key] = got
            return got
    digest = table_content_digest(path)
    _CONTENT_DIGEST_MEMO[memo_key] = digest
    if session_path:
        session = _read_json_or_empty(session_path)
        session[session_key] = digest
        tmp = f"{session_path}.{os.getpid()}.tmp"
        try:
            with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
                json.dump(session, fh, indent=1, sort_keys=True)
            os.replace(tmp, session_path)
        except OSError:
            pass        # a lost session entry costs a recomputation, nothing else
    return digest


def project_relative(path: str, base_dir: str) -> str:
    """Path relative to the project root, with forward slashes. Thesis-facing
    outputs must never embed an absolute user path."""
    try:
        rel = os.path.relpath(os.path.abspath(path), os.path.abspath(base_dir))
    except ValueError:                      # different drive on Windows
        return os.path.basename(path)
    return rel.replace(os.sep, "/")


#: Field separator of the digest lines built by tracked_digest(): TWO spaces
#: between the blob hash and the path. tests/test_sq2_slopes.py re-types it
#: independently when it reproduces the recipe by hand.
_TRACKED_DIGEST_SEP: str = "  "


def tracked_digest(base_dir: str, pathspec: str = "output/tables"
                   ) -> dict[str, object]:
    """One digest over the TRACKED files under *pathspec*, for the brief-to-brief
    baseline quoted as "tracked-only baseline <hash> over <n> files".

    THE RECIPE, stated so a future reader can reproduce it by hand:

      1. `git ls-files -s -- <pathspec>` in *base_dir*. Each line is
         "<mode> <blob-sha1> <stage>", then a TAB, then "<path>".
      2. Keep the blob SHA-1 (field 2) and the path; drop mode and stage.
      3. Sort by PATH, bytewise, as Python's sorted() orders str.
      4. Join as "<blob-sha1>", two spaces, "<path>" -- one line each, joined
         by a single newline, with NO trailing newline.
      5. SHA-256 of that text, UTF-8 encoded.

    WHY THE BLOB SHA-1 AND NOT THE FILE BYTES. The question this answers is
    "does the COMMITTED artefact set still match the baseline", so it must read
    what git has rather than what is on disk: an uncommitted edit, or a stray
    untracked artefact, must not move the number. Reading the index also costs
    one git call instead of re-hashing several hundred megabytes.

    WHY PATHS ARE IN THE HASH. Two artefacts could swap names with every blob
    unchanged; including the path makes that a different digest.

    Returns a dict rather than a bare string: a digest that does not say what it
    counted cannot be compared against a brief that quotes a file count beside
    it, and silently digesting the wrong pathspec is the failure this guards.
    """
    out = subprocess.run(["git", "ls-files", "-s", "--", pathspec],
                         cwd=base_dir, capture_output=True, text=True,
                         timeout=60, check=False)
    if out.returncode != 0:
        raise RuntimeError(
            "git ls-files failed for pathspec %r in %s: %s"
            % (pathspec, base_dir, out.stderr.strip()))
    entries: list[tuple[str, str]] = []
    for line in out.stdout.splitlines():
        if not line.strip():
            continue
        meta, tab, path = line.partition("\t")
        if not tab:
            raise RuntimeError("git ls-files -s line has no tab: %r" % line)
        parts = meta.split()
        if len(parts) < 2:
            raise RuntimeError("unparsable git ls-files -s line: %r" % line)
        entries.append((path, parts[1]))
    entries.sort(key=lambda e: e[0])
    text = "\n".join(blob + _TRACKED_DIGEST_SEP + path for path, blob in entries)
    return {
        "digest": hashlib.sha256(text.encode("utf-8")).hexdigest(),
        "n_files": len(entries),
        "pathspec": pathspec,
        "recipe": ("sha256 of sorted-by-path '<blob-sha1>  <path>' lines from "
                   "`git ls-files -s -- <pathspec>`, newline-joined, no "
                   "trailing newline"),
    }


# =============================================================
# 3  THE LAYERING RULE AND SIBLING-STAGE IMPORT
# =============================================================
# THE NEUTRAL LAYER. This module knows about files, hashes, git, the interpreter
# and the console. It does not know what a FIAR is, what CBO published, what a
# burden threshold is, or what any hypothesis says. That is the whole point of
# it: SQ2 and SQ3 need a manifest exactly as much as SQ1 does, and manifest
# machinery inside the SQ1 helper library would mean importing SQ1 to reach it.
#
# LAYERING RULE (the one copy; core_stats, core_geo, labels and sq2_core point here)
#
#     core layer   (core_io, core_stats,   the bottom; may be imported by anything
#                   core_geo, labels)
#     family cores (sq1_core, sq2_core)    sit above it
#     stages       (00-15)                 sit above both
#
#     stages 00-15 may import the core layer.
#     ONLY these stages import sq1_core: 03b, 07b, 09, 09b, 09c, 09d, 09e, 13.
#     ONLY these stages import sq2_core: 07b, 10_SQ2_threshold,
#     10_SQ2_indicators, 11, 11b, 14.
#     Stages never import each other's private symbols.
#
# An SQ2 or SQ3 stage that imports sq1_core is asserting that it knows SQ1's
# benchmarks and verdicts, which is false and would make the SQ1 constants
# reachable -- and therefore changeable -- from outside SQ1. The same holds in the
# other direction for sq2_core, and the two family cores may not import each
# other.
#
# THE LAST LINE covers SIDEWAYS imports. An SQ3 stage reaching PRIVATE symbols
# of 10_SQ2_indicators.py or 10_SQ2_threshold.py is the same violation as a
# downward import, and loading a stage to borrow a function also EXECUTES that
# stage, which is the caveat in load_sibling's docstring below. The SQ2 indicator
# machinery is public in sq2_core; load_sibling remains for what it is for,
# reaching a digit-prefixed STAGE when a stage is genuinely what you need.
#
# weighted_quantiles lives in core_stats.py, the neutral NUMERICAL layer, as this
# file is the neutral PROVENANCE layer: a shared algorithm is moved to that
# layer, never excused as a cross-family import. What does NOT live here is
# anything that computes a statistic: this module is about files, core_stats is
# about numbers, and a stage that needs both imports both. Splitting them keeps
# "how do I record what I did" separable from "how do I compute it".
#
# ONE NAMED EXCEPTION:
#
#     03b_counting_unit_diagnostic.py may import CBO PUBLISHED-FACT CONSTANTS
#     from sq1_core (CBO_FLOOR_MIN_POLICIES, CBO_N_TRACTS, CBO_N_TRACTS_ANY_POLICY,
#     CBO_FLOOR_POLICY_LOSS_SHARE, its CBO_FLOOR_POLICY_LOSS_PHRASE qualifier and
#     their source string CBO_SOURCE_BOX3) -- and nothing else.
#
# The exception stands, as implemented (docs/preregistration_sq1.md, A8.5). The
# alternative was to move the CBO published-fact constants into a layer 03b may
# import without one; the trade was between two bad options. 03b's part C
# measures what this project's minimum-policy floor costs in POLICIES, and sets
# the floor-25 row against the same quantity CBO reports for its own floor of 25
# (Box 3, p. 20). Retyping those published numbers into 03b would create a
# second copy of a source fact -- which is how a wrong page reference survived in
# this project for a month -- so the constants are imported instead.
#
# What the exception does NOT permit, and what the rule is actually protecting
# against: 03b takes no benchmark comparison, no verdict logic and no FIAR
# definition. It computes no ratio and states no conclusion. The constants are
# read-only published numbers, so they remain changeable in exactly one place.

def load_sibling(filename: str, alias: str, src_dir: str | None = None):
    """
    Import a numbered sibling stage from src/ by FILE PATH.

    The repo convention this exists for: a module name starting with a digit is
    not a valid Python identifier, so `import 07_acs_nfip_match` is a syntax
    error and a stage that needs ONE definition from another stage has to reach
    it through importlib. Every stage that needs a definition from a numbered
    stage calls this function.

    THIS FUNCTION IS THE ONLY LOADER. A stage that grows a private copy has
    reintroduced the thing this docstring is about; import this one instead.

    *src_dir* defaults to the directory this module lives in, which IS src/, so
    a caller elsewhere in the tree does not have to compute it.

    CALLING this EXECUTES the target module top to bottom, so it is a
    REQUIREMENT ON THE CALLEE, not a guarantee this function can make: a stage
    that is loaded this way MUST guard its pipeline behind
    `if __name__ == "__main__":`, so that a load reads no data, runs no
    analysis, prints nothing and writes nothing.

    tests/test_figures_import_is_side_effect_free.py holds that guard in place
    for 13_figures.py, the one stage whose pipeline is large enough to make the
    difference visible.

    Importing core_io itself still does none of those things.

    *filename* is the stage file under *src_dir*, *alias* the module name it
    is registered under; returns the executed module object, and raises
    ImportError when the file cannot be loaded.
    """
    path = os.path.join(src_dir if src_dir is not None else _SRC_DIR, filename)
    spec = importlib.util.spec_from_file_location(alias, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load sibling module {filename!r} from {path!r}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# =============================================================
# 4  GIT STATE
# =============================================================

def git_state(base_dir: str) -> dict[str, object]:
    """Current commit and working-tree cleanliness, for the run manifest.
    Returns {'commit': None, ...} rather than raising when git is unavailable.

    *base_dir* is the repository to ask. Returns {commit, branch,
    working_tree_dirty, dirty_entries, untracked_artefacts_ignored}; untracked
    files under ARTEFACT_TREES do not make the tree dirty (counted in the last
    key), every other change does."""
    def _run(*args: str) -> str | None:
        try:
            out = subprocess.run(
                ["git", *args], cwd=base_dir, capture_output=True,
                text=True, timeout=20, check=False)
            # rstrip of the line end only: `git status --porcelain` starts a
            # modified-tracked-file line with a space, and strip() would drop it
            # from the first entry; rev-parse output loses just its newline.
            return out.stdout.rstrip("\r\n") if out.returncode == 0 else None
        except (OSError, subprocess.SubprocessError):
            return None

    commit = _run("rev-parse", "HEAD")
    status = _run("status", "--porcelain")
    branch = _run("rev-parse", "--abbrev-ref", "HEAD")

    # Cleanliness is a question about the CODE, not about the artefacts. A stage
    # that writes a result table would otherwise make the tree dirty for every
    # stage after it, so the chain could never run without --allow-dirty, and
    # every manifest of the run that produces the thesis numbers would record a
    # dirty tree. UNTRACKED files under the artefact trees are therefore excluded
    # — but only untracked ones, and only there: a modified or deleted tracked
    # file still counts wherever it lives, and an untracked file anywhere else
    # (a new source file, say) still counts.
    def _is_artefact_noise(line: str) -> bool:
        if not line.startswith("?? "):
            return False
        path = line[3:].strip().strip('"').replace("\\", "/")
        return path.startswith(ARTEFACT_TREES)

    dirty_lines: list[str] = []
    if status is not None:
        dirty_lines = [ln for ln in status.splitlines()
                       if ln.strip() and not _is_artefact_noise(ln)]

    return {
        "commit": commit,
        "branch": branch,
        "working_tree_dirty": None if status is None else bool(dirty_lines),
        "dirty_entries": dirty_lines,
        "untracked_artefacts_ignored": (
            None if status is None
            else len([ln for ln in status.splitlines() if _is_artefact_noise(ln)])),
    }


def require_clean_working_tree(
    base_dir: str,
    allow_dirty: bool,
    script_label: str,
) -> dict[str, object]:
    """
    Refuse to start when the git working tree is dirty, unless *allow_dirty*.

    A run whose outputs correspond to no commit cannot support a reproducibility
    claim: the manifest records a commit hash, but the code that actually ran was
    the commit PLUS an unknown set of edits, and nothing in the artefact says so.
    Printing a warning was not enough — the artefact outlives the console.

    Returns the git state (extended with the flag and a human-readable status) so
    the caller can record in its manifest both whether the tree was dirty and
    whether the run was explicitly permitted to proceed anyway.
    """
    state = dict(git_state(base_dir))
    dirty = state.get("working_tree_dirty")
    state["allow_dirty_flag"] = bool(allow_dirty)

    if dirty is None:
        state["reproducibility_status"] = (
            "UNKNOWN: git is unavailable, so the working tree could not be checked "
            "and the outputs cannot be tied to a commit")
        return state

    if not dirty:
        state["reproducibility_status"] = (
            "clean working tree: the outputs correspond exactly to the recorded commit")
        return state

    if allow_dirty:
        state["reproducibility_status"] = (
            "DIRTY working tree, permitted by --allow-dirty: the outputs correspond "
            "to the recorded commit PLUS uncommitted changes and must not be cited "
            "as reproducible from that commit")
        return state

    raise RuntimeError(
        f"[{script_label}] refusing to run: the git working tree is dirty.\n"
        f"    Outputs produced now would correspond to commit "
        f"{state.get('commit') or 'unknown'} plus uncommitted changes, and nothing "
        f"in the artefact would say so.\n"
        f"    Commit or stash the changes, or pass --allow-dirty to proceed "
        f"deliberately (the manifest will record that the tree was dirty).")


# =============================================================
# 5  ENVIRONMENT
# =============================================================

ENVIRONMENT_FILES: tuple[str, ...] = ("environment.yml", "requirements.lock.txt")
PROVENANCE_FILE: str = os.path.join("data", "provenance.json")


def environment_info() -> dict[str, object]:
    """The interpreter, platform and package versions of this process, for a manifest.

    No argument. Returns {python_version, platform, packages}, packages mapping
    numpy, pandas, duckdb, pyarrow, scipy and matplotlib to their __version__, or
    "not installed" where the import fails."""
    versions: dict[str, str] = {}
    for name in ("numpy", "pandas", "duckdb", "pyarrow", "scipy", "matplotlib"):
        try:
            versions[name] = __import__(name).__version__
        except (ImportError, AttributeError):   # not installed (or no __version__)
            versions[name] = "not installed"
    return {
        "python_version": sys.version.split()[0],
        "platform": platform.platform(),
        "packages": versions,
    }


# =============================================================
# 6  PROVENANCE
# =============================================================

def file_provenance(path: str, base_dir: str) -> dict[str, object]:
    """Everything recordable about one input file: project-relative path,
    SHA-256, size and modification time, and - for an untracked intermediate
    (content_digest_eligible) - its content-v1 digest, cached per file version.

    Size and mtime are not redundant beside the digest. A digest says two files
    are the same; a size and an mtime say WHICH file was on disk at run time, so
    a reader chasing a changed digest can tell a re-downloaded input apart from a
    re-derived one.

    *path* is the file (absolute), *base_dir* the root its path is recorded
    against. Returns {path, sha256, size_bytes, modified_utc, status: "read"} plus
    content_sha256 where eligible, or {path, status: "absent"} for a missing file.
    """
    rel = project_relative(path, base_dir)
    if not os.path.exists(path):
        return {"path": rel, "status": "absent"}
    st = os.stat(path)
    digest = sha256_file(path)
    rec: dict[str, object] = {
        "path": rel,
        "sha256": digest,
        "size_bytes": int(st.st_size),
        "modified_utc": datetime.fromtimestamp(
            st.st_mtime, tz=UTC).isoformat(timespec="seconds"),
        "status": "read",
    }
    if content_digest_eligible(rel):
        rec["content_sha256"] = cached_content_digest(path, digest)
    return rec


def provenance_block(input_paths: Sequence[str], base_dir: str) -> dict[str, object]:
    """The `provenance` block every manifest carries.

    Three things, and the third is the honest one:

      inputs       one record per input file ACTUALLY read by this run
      environment  the pinned environment files and their digests, so a manifest
                   identifies the package versions its numbers were produced with
      upstream     data/provenance.json if it exists, embedded verbatim

    UPSTREAM ACQUISITION FACTS live in data/provenance.json, which is gitignored
    and written by scripts/nfip_v2_provenance_pull.py and
    scripts/raw_inputs_provenance_fetch.py. A run without that file records
    which facts are missing, explicitly, rather than leaving the absence to be
    inferred, because a provenance block that is silent about what it does not
    know reads as though it knows everything.

    *input_paths* are the files read (absolute), *base_dir* the repository root
    the records and data/provenance.json are resolved against. Returns
    {inputs, environment, upstream}.
    """
    env: list[dict[str, object]] = []
    for name in ENVIRONMENT_FILES:
        rec = file_provenance(os.path.join(base_dir, name), base_dir)
        if rec.get("status") == "absent":
            rec["note"] = ("not captured; see the environment section of README.md "
                           "for the two commands that produce these files, so the "
                           "manifest can identify the package versions used")
        env.append(rec)

    upstream_path = os.path.join(base_dir, PROVENANCE_FILE)
    if os.path.exists(upstream_path):
        with open(upstream_path, encoding="utf-8") as fh:
            upstream: object = json.load(fh)
    else:
        upstream = {
            "status": "absent",
            "path": PROVENANCE_FILE.replace(os.sep, "/"),
            "unrecorded_acquisition_facts": [
                "the OpenFEMA NFIP download date and dataset version (established "
                "by 00_nfip_data_load.py, not written down)",
                "the ACS API call date (established by 04_acs_data_load.py, not "
                "written down)",
                "the Census 2020<->2010 tract relationship file's date and download "
                "source (a manual download)",
            ],
            "note": ("capturing these is a change to 00 and 04, which are outside "
                     "the scope of the SQ1 pass that added this block. Until then "
                     "this manifest can identify the FILES its numbers came from, "
                     "by digest, but not WHEN those files were obtained."),
        }

    return {
        "inputs": [file_provenance(p, base_dir) for p in input_paths],
        "environment_files": env,
        "upstream_acquisition": upstream,
    }


# =============================================================
# 7  CONSOLE LOGGING
# =============================================================

class Tee:
    """Duplicate stdout to a run log.

    Reporting stays plain print() at the call sites; the transcript is captured
    here so the full detail always reaches the stage's log file even when the
    console is in summary mode.

    The log is opened in WRITE mode, so a re-run REPLACES its stage's log rather
    than leaving a second file behind. output/logs/ accumulated four naming
    conventions for the same stages precisely because each run was free to
    invent a new filename; one fixed path per stage makes "the log of the last
    run of stage X" a question with one answer.
    """

    def __init__(self, stream, path: str) -> None:
        self._stream = stream
        os.makedirs(os.path.dirname(path), exist_ok=True)
        # a handle that lives as long as the Tee: close() closes it (SIM115 by design)
        self._fh = open(path, "w", encoding="utf-8")  # noqa: SIM115

    def write(self, data: str) -> int:
        """Write *data* to the console stream and to the log file; return its length,
        as a text stream's write() does."""
        self._stream.write(data)
        self._fh.write(data)
        return len(data)

    def flush(self) -> None:
        """Flush the console stream and the log file; returns nothing."""
        self._stream.flush()
        self._fh.flush()

    def close(self) -> None:
        """Close the log file (the console stream stays open); returns nothing."""
        self._fh.close()


def utf8_console() -> None:
    """Make stdout and stderr write UTF-8, with unencodable characters escaped.

    F-48: the stages print glossary strings (an arrow, tau-hat). On a Windows
    console, or with stdout redirected to a file under cp1252, the first such
    print raised UnicodeEncodeError - in 09b after its tables were written.
    Called first in every stage's main(), so a run no longer depends on the
    caller setting PYTHONIOENCODING. A stream that cannot be reconfigured (a
    test's capture object, an already-wrapped Tee) is left as it is. Changes
    the two process streams; returns nothing."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="backslashreplace")
        except ValueError:      # a stream already in use in an incompatible mode
            continue


# =============================================================
# 8  INPUT DECLARATION, VALIDATION AND STALENESS
# =============================================================

@dataclass(frozen=True)
class StageInput:
    """One file a stage declares it reads.

    path         absolute path on disk
    produced_by  the script a reader must run to create it. A FileNotFoundError
                 that names the producing script is actionable; one that names
                 only the missing path sends the reader to grep.
    depends_on   absolute paths this input is DERIVED FROM. If any of them is
                 newer than *path*, the input is superseded and the stage would
                 silently run on stale data. Empty for a raw or hand-curated
                 input, which is derived from nothing inside the repository.
    optional     a missing optional input is recorded, not raised.
    """

    path: str
    produced_by: str
    depends_on: tuple[str, ...] = field(default_factory=tuple)
    optional: bool = False


#: produced_by for an input that is version-controlled and produced by no script:
#: a reference table tracked in the repository. Named once so every stage that
#: reads such a table declares it the same way.
TRACKED_REFERENCE_ORIGIN: str = "(version-controlled reference table; nothing to run)"


def validate_inputs(inputs: Sequence[StageInput], base_dir: str) -> list[dict[str, object]]:
    """Every declared non-optional input must exist. Fails naming the producer.

    Returns one record per input so the manifest can state which optional inputs
    were absent, rather than leaving their absence to be inferred from a missing
    output.
    """
    missing = [i for i in inputs if not i.optional and not os.path.exists(i.path)]
    if missing:
        lines = [f"    {project_relative(i.path, base_dir)}"
                 f"  <- run `python src/{i.produced_by}`" for i in missing]
        raise FileNotFoundError(
            "Missing required input(s):\n" + "\n".join(lines))

    return [{"path": project_relative(i.path, base_dir),
             "produced_by": i.produced_by,
             "status": "present" if os.path.exists(i.path) else "absent (optional)"}
            for i in inputs]


def assert_inputs_not_stale(
    inputs: Sequence[StageInput],
    base_dir: str,
    force: bool,
    script_label: str,
) -> list[dict[str, object]]:
    """
    Refuse to run on a superseded intermediate, unless *force*.

    An input is STALE when something it was derived from is newer than it is.
    That state is invisible at run time: the file parses, the columns are right,
    the script completes, and the numbers describe a sample that no longer
    exists.

    Compares modification times, which is the only signal available: a digest
    proves two files differ, never which came first.

    Returns one record per stale input (empty when nothing is stale) so a
    --force run records in its manifest exactly what it overrode.
    """
    stale: list[dict[str, object]] = []
    for i in inputs:
        if not os.path.exists(i.path):
            continue
        own = os.path.getmtime(i.path)
        for dep in i.depends_on:
            if not os.path.exists(dep):
                continue
            dep_mtime = os.path.getmtime(dep)
            if dep_mtime > own:
                stale.append({
                    "input": project_relative(i.path, base_dir),
                    # Milliseconds, not seconds: two files written moments apart
                    # would otherwise print the same timestamp, and a message
                    # reading "X (12:00:01) is older than Y (12:00:01)" looks
                    # like the guard is wrong when it is right.
                    "input_modified_utc": datetime.fromtimestamp(
                        own, tz=UTC).isoformat(timespec="milliseconds"),
                    "newer_dependency": project_relative(dep, base_dir),
                    "dependency_modified_utc": datetime.fromtimestamp(
                        dep_mtime, tz=UTC).isoformat(timespec="milliseconds"),
                    "produced_by": i.produced_by,
                })

    if stale and not force:
        lines = []
        for s in stale:
            lines.append(
                f"    {s['input']} ({s['input_modified_utc']})\n"
                f"        is older than {s['newer_dependency']} "
                f"({s['dependency_modified_utc']}),\n"
                f"        which it is derived from. Re-run "
                f"`python src/{s['produced_by']}`.")
        raise RuntimeError(
            f"[{script_label}] refusing to run on superseded input(s):\n"
            + "\n".join(lines)
            + "\n    Pass --force to run anyway (the manifest will record that "
              "these inputs were stale).")

    return stale


def recorded_input_hashes(
    manifest: object, manifest_label: str, produced_by: str,
) -> list[tuple[str, str]]:
    """The (path, sha256) pairs a producer manifest recorded under /inputs.

    Every manifest stage_manifest() builds carries that list, one entry per input
    file the producer read, with its digest at the time. A manifest without the
    list, or an entry without both fields, is malformed for this purpose and
    raises rather than verifying nothing: an unverifiable claim of currency is
    worth less than an absent one.

    *manifest* is the loaded JSON, *manifest_label* and *produced_by* name it
    and its writer in the error message. Returns the list of (path, sha256) in
    /inputs order; raises RuntimeError when the list or a field is missing.
    """
    if not isinstance(manifest, dict):
        raise RuntimeError(
            f"{manifest_label} (written by {produced_by}) is not a manifest object; "
            "the inputs that run read cannot be verified.")
    entries = manifest.get("inputs")
    if not isinstance(entries, list):
        raise RuntimeError(
            f"{manifest_label} (written by {produced_by}) records no /inputs list; "
            "the inputs that run read cannot be verified.")
    pairs: list[tuple[str, str]] = []
    for i, rec in enumerate(entries):
        if (not isinstance(rec, dict) or not isinstance(rec.get("path"), str)
                or not isinstance(rec.get("sha256"), str)):
            raise RuntimeError(
                f"{manifest_label} (written by {produced_by}): /inputs[{i}] carries no "
                "path and sha256 pair; the inputs that run read cannot be verified.")
        pairs.append((rec["path"], rec["sha256"]))
    return pairs


def assert_producer_inputs_current(
    manifest_path: str,
    produced_by: str,
    base_dir: str,
    force: bool,
    script_label: str,
    entries: Callable[[dict[str, object], str, str], list[tuple[str, str]]] | None = None,
) -> list[dict[str, object]]:
    """
    Refuse to run when the stage that produced an input read files that have
    since changed, unless *force*.

    The producer's manifest records, for every file it read, the digest it had
    at the time. Re-hashing those files answers whether the producer's outputs
    still describe the inputs on disk, without a timestamp: a byte-identical
    rewrite hashes the same and passes; a changed file under an old modification
    time hashes differently and is refused. The check reaches one producer deep;
    the producer's own guard covers its producers at its next run.

    *manifest_path* is the producer's manifest and *produced_by* the script that
    writes it, named when the manifest is missing. *entries* reads the
    (path, sha256) pairs out of the loaded manifest; the default reads /inputs,
    and a caller whose producer records further digests under another key passes
    a reader that appends them. Paths are project-relative and are resolved
    against *base_dir*.

    A missing manifest raises FileNotFoundError and a malformed one RuntimeError,
    both naming the producer script and the path: without the manifest nothing
    can be verified, and running anyway would be the silent failure this guard
    exists for. A listed file that no longer exists is recorded with status
    "absent", not raised; a listed file whose digest differs is recorded with
    status "changed" and, without *force*, refused - unless the producer
    recorded a content digest for it and the content is unchanged (F-135). Returns every record so a
    --force run can write what it overrode into its manifest.
    """
    rel = project_relative(manifest_path, base_dir)
    if not os.path.exists(manifest_path):
        raise FileNotFoundError(
            f"[{script_label}] missing producer manifest {rel}"
            f"  <- run `python src/{produced_by}`; without it the inputs that run "
            "read cannot be verified against the files on disk.")
    try:
        with open(manifest_path, encoding="utf-8") as fh:
            manifest = json.load(fh)
    except ValueError as exc:
        raise RuntimeError(
            f"[{script_label}] producer manifest {rel} (written by {produced_by}) "
            f"is not valid JSON: {exc}") from exc
    if (not isinstance(manifest, dict) or not isinstance(manifest.get("script"), str)
            or not manifest["script"]):
        raise RuntimeError(
            f"[{script_label}] producer manifest {rel} (written by {produced_by}) "
            "names no /script; the inputs that run read cannot be verified.")
    producer = str(manifest["script"])
    read_entries = entries if entries is not None else recorded_input_hashes
    pairs = read_entries(manifest, rel, produced_by)

    # F-135 (D4.1): where the producer recorded a content digest, a file whose
    # bytes changed but whose content did not (a re-run of ITS producer) is
    # still the file the producer read.
    recorded_content = {r["path"]: r["content_sha256"] for r in manifest.get("inputs", [])
                        if isinstance(r, dict) and isinstance(r.get("content_sha256"), str)}
    records: list[dict[str, object]] = []
    for path, recorded in pairs:
        full = os.path.join(base_dir, *path.split("/"))
        if not os.path.exists(full):
            records.append({
                "input": path,
                "status": "absent",
                "recorded_sha256": recorded,
                "current_sha256": None,
                "producer_script": producer,
                "producer_manifest": rel,
            })
            continue
        current = sha256_file(full)
        if (current != recorded and path in recorded_content
                and cached_content_digest(full, current) == recorded_content[path]):
            continue
        if current != recorded:
            records.append({
                "input": path,
                "status": "changed",
                "recorded_sha256": recorded,
                "current_sha256": current,
                "producer_script": producer,
                "producer_manifest": rel,
            })

    changed = [r for r in records if r["status"] == "changed"]
    if changed and not force:
        lines = [
            f"    {r['input']}\n"
            f"        digest {str(r['recorded_sha256'])[:12]} when {producer} read it, "
            f"{str(r['current_sha256'])[:12]} now."
            for r in changed]
        raise RuntimeError(
            f"[{script_label}] refusing to run: {producer} read input(s) that have "
            f"changed since ({rel}), so its outputs describe files that no longer "
            "exist:\n" + "\n".join(lines)
            + f"\n    Re-run `python src/{producer}`, or pass --force to run anyway "
              "(the manifest will record what was overridden).")
    return records


# =============================================================
# 9  MANIFEST SCAFFOLDING AND TABLE WRITING
# =============================================================

def input_record(rel_path: str, sha256: str, base_dir: str) -> dict[str, object]:
    """One /inputs record for a project-relative *rel_path* whose byte digest the
    caller has already computed: path and SHA-256, plus content_sha256 for an
    untracked intermediate (F-135), so the regression ledgers can compare the
    content of an input whose bytes a producer re-run is free to change.

    D4.4: the stages that pass their own "inputs" list through stage_manifest's
    `extra` (09, 09b, 09e) build it with this, so their top-level list carries
    the content digest as stage_manifest's own does.

    Returns {path, sha256} or {path, sha256, content_sha256}; *base_dir* is
    the root *rel_path* is resolved against for the content digest."""
    rec: dict[str, object] = {"path": rel_path, "sha256": sha256}
    if content_digest_eligible(rel_path):
        rec["content_sha256"] = cached_content_digest(os.path.join(base_dir, rel_path),
                                                      sha256)
    return rec


def _input_record(path: str, base_dir: str) -> dict[str, object]:
    """input_record for an absolute *path*, hashed here."""
    return input_record(project_relative(path, base_dir), sha256_file(path), base_dir)


def stage_manifest(
    *,
    analysis: str,
    script: str,
    base_dir: str,
    input_paths: Sequence[str],
    outputs: Sequence[str],
    runtime_seconds: float,
    git: dict[str, object],
    seed: int | None = None,
    warnings: Sequence[str] = (),
    stale_inputs: Sequence[dict[str, object]] = (),
    extra: dict[str, object] | None = None,
) -> dict[str, object]:
    """Build the manifest every stage writes.

    The fixed part is what makes two manifests comparable: analysis, script,
    pair/universe/pass_role, executed_utc, runtime, environment, git, per-input
    SHA-256, outputs, seed and warnings. Stage-specific content goes in *extra*,
    which is merged at the top level so an SQ1 manifest keeps the shape it
    already has.

    `seed` is recorded as an explicit null when a stage draws no randomness.
    Omitting the key would make "this stage is deterministic" and "nobody wrote
    the seed down" look the same in the file.

    The keyword arguments: *analysis* and *script* name the stage; *base_dir* is
    the repository root every path is recorded against; *input_paths* the files
    read (absolute; the ones that exist are hashed into /inputs and
    /provenance/inputs); *outputs* the files written (project-relative);
    *runtime_seconds*, *git* (git_state or require_clean_working_tree), *seed*,
    *warnings* and *stale_inputs* (the staleness guard's overridden records) are
    recorded as given. Returns the manifest dict; write_manifest writes it.
    """
    manifest: dict[str, object] = {
        "analysis": analysis,
        "script": script,
        # Which pass and universe produced this artefact. Emitted here
        # so it cannot be forgotten by a stage, and BEFORE `extra` is merged so
        # a stage may still override it deliberately.
        **run_context().as_pass_block(),
        "executed_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "runtime_seconds": round(float(runtime_seconds), 3),
        "environment": environment_info(),
        "git": git,
        "inputs": [_input_record(p, base_dir) for p in input_paths if os.path.exists(p)],
        "provenance": provenance_block(list(input_paths), base_dir),
        "seed": seed,
        "warnings": list(warnings),
        "stale_inputs_overridden": list(stale_inputs),
        "outputs": list(outputs),
    }
    if extra:
        manifest.update(extra)
    return manifest


def write_table(df: pd.DataFrame, directory: str, filename: str, written: list[str],
                base_dir: str) -> None:
    """Write *df* to *directory*/*filename* as CSV and record it in *written*.

    index=False, always: the frames these stages build carry their key columns
    explicitly, so a written index would add an unnamed column that the frozen
    baselines do not have and that a reader cannot interpret.

    *written* is the caller's running list of outputs for the run manifest, and
    it accumulates PROJECT-RELATIVE paths (via project_relative) rather than
    absolute ones — a thesis-facing manifest must not embed a local user path.
    The list is mutated in place; nothing is returned.

    The frame is written as received. This function computes, rounds, filters
    and reorders nothing. Line endings are LF on every platform (write_csv).
    """
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, filename)
    write_csv(df, path)
    written.append(project_relative(path, base_dir))


def write_csv(df: pd.DataFrame, path_or_handle, **kwargs) -> None:
    """*df* to CSV at *path_or_handle* without the index and with LF line
    endings on every platform (F-49: pandas otherwise writes CRLF on Windows,
    so a re-run there rewrote every byte of a table whose numbers had not
    moved). Further to_csv keywords pass through. A handle must be opened
    with newline="" so the LF reaches the file untranslated. Writes the file;
    returns nothing."""
    df.to_csv(path_or_handle, index=False, lineterminator="\n", **kwargs)


def figure_hashes(paths: Sequence[str], base_dir: str) -> dict[str, str]:
    """{project-relative path: SHA-256} for every figure in *paths* that exists.

    F-50: figures are untracked (output/figures/ is gitignored), so the manifest
    is the only record of which PNG a run produced; without the hash a
    superseded figure cannot be told from the current one. 11b, 15 and
    sq2_segmented recorded this inline; every figure writer now calls this.

    *paths* are the figure files (absolute), *base_dir* the root the keys are
    relative to; a path that does not exist is left out of the returned dict."""
    return {project_relative(p, base_dir): sha256_file(p)
            for p in paths if os.path.exists(p)}


def write_manifest(path: str, manifest: dict[str, object], base_dir: str) -> str:
    """Write *manifest* as indented JSON and return its project-relative path,
    which the caller appends to its own output list."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    manifest["manifest_path"] = project_relative(path, base_dir)
    # D4.2e: LF on every platform, as write_csv (F-49); a manifest written CRLF
    # differs from its LF index blob only in line endings.
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(manifest, fh, indent=2, default=str)
    return project_relative(path, base_dir)


# --- the wording-sweep column predicate ------------------------------------
def is_text_column(series: pd.Series) -> bool:
    """Whether a wording sweep must read this column: object OR string dtype.

    Under pandas 3 with future.infer_string enabled, a column of text has dtype
    "str" (StringDtype), not object, so a guard written as a comparison of the
    dtype with object skips every prose column and screens nothing while
    passing. Neither pandas predicate covers the sweep's set on its own:
    is_string_dtype() is True for a string-dtype column and, for an object
    column, only when its elements are inferred as strings (False for an
    object column of ints, of bools with missing values, or of mixed values);
    is_object_dtype() is True for every object column and False for "str". The
    disjunction is therefore NECESSARY to select every object column and every
    string-dtype column. A categorical whose categories are strings is selected
    too, because is_string_dtype() infers it from the categories.

    This is the ONE definition of "text column" for the repository's wording
    guards. tests/test_text_column_predicate.py fails if a dtype-based text
    filter appears anywhere else.
    """
    import pandas as pd  # local: see IMPORT CONTRACT

    return bool(pd.api.types.is_object_dtype(series)
                or pd.api.types.is_string_dtype(series))


# =============================================================
# 10  VERSIONED REFERENCE TABLES
# =============================================================
# A published constant an analysis compares against, or deflates with, is DATA:
# it has a source, a series identifier and a retrieval date, and it belongs in a
# version-controlled file rather than in a dict in a script. Hardcoding it puts
# a number a reader cannot audit into code a reader cannot cite, and — as
# happened with the CPI-U here — lets a source comment point at a page the values
# did not come from.
#
# The loader lives in this module, not in sq1_core, for two reasons: it READS A
# FILE, which sq1_core's import contract forbids, and its hash belongs in the
# manifest, which is this module's business. It carries no SQ1 concept: the
# CPI-U is a national price index, not a benchmark, a verdict or a FIAR.

CPI_U_REFERENCE_FILENAME: str = "cpi_u_reference.csv"
CPI_U_REFERENCE_PATH: str = os.path.join("data", "reference", CPI_U_REFERENCE_FILENAME)

# The one series this project deflates with: All Urban Consumers, All Items,
# U.S. city average, not seasonally adjusted, 1982-84=100. Asserted rather than
# assumed, because a regional or seasonally adjusted series has the same shape
# and would deflate silently and wrongly.
CPI_U_SERIES_ID: str = "CUUR0000SA0"
CPI_U_REQUIRED_COLUMNS: frozenset[str] = frozenset({
    "year", "series_id", "index_value", "basis", "geography",
    "seasonal_adjustment", "source", "source_url", "retrieval_date",
})


def load_cpi_u(base_dir: str, required_years: Sequence[int] = ()) -> dict[int, float]:
    """
    Read and validate the version-controlled CPI-U annual averages.

    Returns {year: index_value}. Validation runs BEFORE any caller can deflate,
    so a missing year fails as a sentence rather than as a KeyError halfway
    through a table, and there is NO fallback: a deflator that silently defaults
    is a deflator nobody notices is wrong.

    Checked here:
      * the file exists;
      * every required column is present;
      * exactly one series ID appears, and it is CPI_U_SERIES_ID;
      * every year in *required_years* is present;
      * no year is duplicated;
      * every index value is positive.

    The values are the BLS-PUBLISHED ANNUAL AVERAGES, not means computed from
    monthly values; the two differ in the last digit and only the published one
    is citable.
    """
    import pandas as pd  # local: see IMPORT CONTRACT

    path = os.path.join(base_dir, CPI_U_REFERENCE_PATH)
    rel = CPI_U_REFERENCE_PATH.replace(os.sep, "/")
    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Missing {rel}. The CPI-U annual averages are version-controlled in "
            f"that file, with their series ID, geography, seasonal-adjustment "
            f"status, source URL and retrieval date. They are not hardcoded in "
            f"any script.")

    df = pd.read_csv(path)
    missing_cols = CPI_U_REQUIRED_COLUMNS - set(df.columns)
    if missing_cols:
        raise ValueError(f"{rel} is missing column(s) {sorted(missing_cols)}")

    series = set(df["series_id"].astype(str))
    if series != {CPI_U_SERIES_ID}:
        raise ValueError(
            f"{rel} must contain exactly the series {CPI_U_SERIES_ID} "
            f"(All Urban Consumers, All Items, U.S. city average, not seasonally "
            f"adjusted); found {sorted(series)}. Mixing series would deflate "
            f"different years with different indices.")

    years = df["year"].astype(int)
    duplicated = sorted(years[years.duplicated()].unique())
    if duplicated:
        raise ValueError(f"{rel} has more than one row for year(s) {duplicated}")

    table: dict[int, float] = {}
    for year, value in zip(years, df["index_value"].astype(float), strict=True):
        if not (value > 0):
            raise ValueError(f"{rel}: non-positive index value {value!r} for {year}")
        table[int(year)] = float(value)

    absent = sorted(set(int(y) for y in required_years) - set(table))
    if absent:
        raise ValueError(
            f"{rel} has no CPI-U value for year(s) {absent}. Add the BLS "
            f"published annual average, with its retrieval date, before running "
            f"an analysis that deflates to or from them.")
    return table


# =============================================================
# 11. ARTEFACT NAMES
# =============================================================
# D4.2: the file names more than one module types, each defined once. Names
# only: which directory a stage reads them from (its run root, the primary
# tree, a pass tree) stays with the stage, because that choice is the stage's
# PASS-1 contract, not a spelling. A template's fields are filled where it is
# used; the stage that writes a file and every stage that reads it take the
# name from here.

# --- data/raw ---------------------------------------------------------------
#: The Census 2020 <-> 2010 tract relationship file (07's vintage rescue).
CROSSWALK_FILENAME: str = "tab20_tract20_tract10_natl.txt"
#: The FEMA National Risk Index tract table (08, 14).
NRI_TABLE_FILENAME: str = "NRI_Table_CensusTracts.csv"

# --- data/processed ---------------------------------------------------------
NFIP_PRIMARY_FILENAME: str = "nfip_sfh_primary.parquet"                  # 00
NFIP_ANALYSIS_FILENAME: str = "nfip_sfh_analysis.parquet"                # 03
ACS_ANALYSIS_FILENAME_TMPL: str = "acs_analysis_{year}.parquet"          # 06
ACS_RACE_FILENAME_TMPL: str = "acs_race_{year}.parquet"                  # 04b
NRI_TRACT_FILENAME: str = "nri_flood_index_tract.parquet"                # 08
NRI_STATE_FILENAME: str = "nri_flood_index_state.parquet"                # 08
MATCHED_TRACT_FILENAME_TMPL: str = "matched_tract_{basis}_{year}.parquet"     # 07
UNMATCHED_TRACTS_FILENAME_TMPL: str = "fiar_unmatched_tracts_{basis}.csv"     # 07
FIAR_SAMPLE_COUNTS_FILENAME_TMPL: str = "fiar_sample_counts_{basis}.csv"      # 07
FIAR_TRACT_FILENAME_TMPL: str = "fiar_tract_{basis}_{year}.parquet"           # 09
DYN_PANEL_TRACT_FILENAME: str = "dyn_panel_tract.parquet"                # 10
DYN_PANEL_UNIT_FILENAME: str = "dyn_panel_unit.parquet"                  # 10
THRESHOLD_H3_PANEL_FILENAME_TMPL: str = "threshold_h3_panel_{stem}.parquet"           # 10
THRESHOLD_H3_LR_PROFILE_FILENAME_TMPL: str = "threshold_h3_lr_profile_{stem}.parquet"  # 10

# --- data/reference ---------------------------------------------------------
#: sq2_build_durlauf_johnson's CSV of hansen/dur_john.dat and its manifest.
DUR_JOHN_CSV_FILENAME: str = "dur_john_python.csv"
DUR_JOHN_MANIFEST_FILENAME: str = "dur_john_python.manifest.json"

# --- output/tables/sq1 ------------------------------------------------------
SQ1_AUDIT_TABLE: str = "01_sample_and_rr2_audit.csv"                     # 09
SQ1_PERCENTILES_TABLE: str = "06_fiar_percentiles_by_year.csv"           # 09
FIAR_RESPONSE_GRADIENT_TABLE: str = "fiar_response_gradient.csv"         # 09c
FIAR_RESPONSE_ASSOCIATION_TABLE: str = "fiar_response_association.csv"   # 09c
SQ1_R02_TABLE: str = "r02_no_contents_coverage_subsample.csv"            # 09b
SQ1_R03_TABLE: str = "r03_minimum_policy_floor.csv"                      # 09b
SQ1_R05_TABLE: str = "r05_upper_tail_concentration.csv"                  # 09b
SQ1_PRIMARY_MANIFEST: str = "sq1_primary_manifest.json"                  # 09
SQ1_ROBUSTNESS_MANIFEST: str = "sq1_robustness_manifest.json"            # 09b

# --- output/tables/sq2 ------------------------------------------------------
THRESHOLD_H3_SUMMARY_TABLE: str = "threshold_h3_summary.csv"             # 10
THRESHOLD_H3_HLS_SET_TABLE: str = "threshold_h3_hls_set.csv"             # 10
THRESHOLD_H3_HLS_GRID_TABLE: str = "threshold_h3_hls_grid.csv"           # 10
THRESHOLD_H3_HBS_TABLE: str = "threshold_h3_hbs.csv"                     # 10
THRESHOLD_H3_ROBUSTNESS_TABLE: str = "threshold_h3_robustness.csv"       # 10b
THRESHOLD_H3_HLS_SET_B999_TABLE: str = "threshold_h3_hls_set_b999.csv"   # 10b
SQ2_HLS_MANDATORY_POINTS_TABLE: str = "sq2_hls_mandatory_points.csv"     # sq2_hls

# --- docs -------------------------------------------------------------------
#: The written algorithm the HLS grid bootstrap implements (docs/).
HLS_ALGORITHM_DOC: str = "sq2_hls_grid_bootstrap_algorithm.md"


# =============================================================
# 12. FILTER ATTRITION
# =============================================================
# D4.4: the filter-and-report pair four stages carried as copies (03, 06, 07,
# 10_SQ2_threshold). A stage applies its filters through apply_filter, which
# logs each step, and prints the table once with print_attrition_report. The
# three formatting choices that differed between the copies are parameters, so
# every stage prints exactly what it printed before.

#: One row per filter step: (filter_id, description, n_removed, n_remaining).
AttritionLog = list[tuple[str, str, int, int]]


def apply_filter(df: pd.DataFrame, mask: pd.Series, filter_id: str, description: str,
                 attrition_log: AttritionLog) -> pd.DataFrame:
    """*df* restricted to the rows where *mask* is True; appends (filter_id,
    description, n_removed, n_remaining) to *attrition_log* and prints one
    summary line.

    Returns that restricted frame (*df* itself is not modified);
    *attrition_log* is extended in place."""
    n_before = len(df)
    df = df[mask]
    n_removed = n_before - len(df)
    attrition_log.append((filter_id, description, n_removed, len(df)))
    print(f"Filter {filter_id:<3} | {description:<48} "
          f"removed {n_removed:>8,} | remaining {len(df):,}")
    return df


def print_attrition_report(attrition_log: AttritionLog, n_start: int | None = None,
                           n_final: int | None = None, unit: str = "tracts",
                           removed_pct_decimals: int = 4,
                           signed_removed: bool = False) -> None:
    """Print the attrition table of *attrition_log*. *n_start* / *n_final*
    default to the log's own first pre-filter count and last remaining count,
    so the table is internally consistent by construction. *unit* names what is
    counted ("tracts", "records"); *removed_pct_decimals* is the precision of
    the removed share; *signed_removed* prints a negative removal (a step that
    ADDS rows, 07's vintage rescue) with its sign. A zero start prints 0 %."""
    if n_start is None:
        n_start = (attrition_log[0][2] + attrition_log[0][3]) if attrition_log else 0
    if n_final is None:
        n_final = attrition_log[-1][3] if attrition_log else n_start
    w = 100
    print(f"\n{'=' * w}")
    print(f"{'ATTRITION REPORT':^{w}}")
    print(f"{'=' * w}")
    print(f"  Starting sample: {n_start:,} {unit}")
    print(f"{'=' * w}")
    print(f"  {'Filter':<8} {'Description':<50} {'Removed':>10} "
          f"{'% of Start':>11} {'Remaining':>12} {'% of Start':>11}")
    print(f"  {'-' * 96}")
    for fid, desc, removed, remaining in attrition_log:
        pct_removed = 100 * removed / n_start if n_start else 0.0
        pct_remaining = 100 * remaining / n_start if n_start else 0.0
        removed_str = (f"{removed:+,}" if signed_removed and removed < 0
                       else f"{removed:,}")
        print(f"  {fid:<8} {desc:<50} {removed_str:>10} "
              f"{pct_removed:>10.{removed_pct_decimals}f}% {remaining:>12,} "
              f"{pct_remaining:>10.2f}%")
    print(f"  {'-' * 96}")
    total_removed = n_start - n_final
    print(f"  {'Total':<8} {'':<50} {total_removed:>10,} "
          f"{100 * total_removed / n_start if n_start else 0:>10.2f}% "
          f"{n_final:>12,} {100 * n_final / n_start if n_start else 0:>10.2f}%")
    print(f"{'=' * w}")
