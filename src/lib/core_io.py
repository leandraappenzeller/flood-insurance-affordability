"""Run context, provenance and file I/O shared by every stage.

The module makes a stage's run reproducible: it says where a run may read
and write, records which commit, interpreter and input files produced an
artefact, and builds the manifest that records it. It also holds the
layering rule, the CPI-U reference loader, the file names several modules
share and the filter-attrition helpers. It knows files, hashes, git, the
interpreter and the console, and nothing about what a stage computes.
Every stage, the family cores and most scripts import it.

Notes
-----
Importing the module prints nothing, reads or writes no file, runs no
subprocess and changes no global state; pandas is imported inside the
functions that need it. When called, helpers read
data/reference/cpi_u_reference.csv, data/provenance.json, the environment
files, git and the files a caller hashes. Tests monkeypatch PAIR_YEARS,
validate_inputs, require_clean_working_tree, load_cpi_u,
assert_producer_inputs_current and table_content_digest, so stages read
them through this module at call time.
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

if TYPE_CHECKING:                    # annotations only; False at runtime, so
    import pandas as pd  # importing core_io still imports no pandas

# src/ itself; this module sits in src/lib.
_SRC_DIR: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
#: The src/ folders a stage file can sit in (load_sibling searches them).
SRC_FOLDERS: tuple[str, ...] = ('lib', 'preprocessing', 'analysis', 'figures', 'validation')

# =============================================================
# 1  RUN CONTEXT: the two roles of the project root
# =============================================================
# The git root identifies the repository (clean-tree guard, commit, tracked
# digest, the base of every recorded path); the data/output root holds
# data/processed, output/tables and output/logs. A time pass moves the second
# and not the first:
#
#     repo_root()   always the checkout
#     run_root()    the data/output root; moves under FIA_PAIR
#
# With FIA_PAIR unset the two are the same string, so every path equals the
# single-root layout's (tests/test_pass_safety.py::test_context_unset_is_identity).
#
# A pass is set by an environment variable, not a CLI flag, because it spans a
# dozen stage processes: a flag forgotten on one of them would mix a pass
# result into the primary tree. The pass segment sits at the root
# (<repo>/pairs/2024_2025/output/tables/...), so a path a stage forgets to
# route fails instead of landing in the primary tree.

FIA_PAIR_ENV: str = "FIA_PAIR"
#: The retired universe selector (docs/decisions_sq1.md); a run that still
#: sets it is refused instead of run as the primary pass.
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

#: The three trees re-rooted and guarded here. data/raw and data/reference are
#: shared (one download, one CPI table). output/figures also moves under a pass
#: (13 writes it from run_root()) but is not listed, so the guard does not
#: cover it.
REROOTED_TREES: tuple[tuple[str, ...], ...] = (
    ("data", "processed"),
    ("output", "tables"),
    ("output", "logs"),
)


@dataclass(frozen=True)
class RunContext:
    """Describe the pass this process runs and where it may write.

    `years` is a property, not a field: resolving the primary pair's years
    needs `config`, which a fresh clone lacks, while the roots need
    nothing. `run_root()` therefore works without a personal config.

    Attributes
    ----------
    pair : str
        "primary" or a key of PAIR_YEARS.
    universe : str
        Always PRIMARY_UNIVERSE; kept so every manifest records it.
    pass_role : str
        Role from PASS_ROLE_BY_PAIR.
    repo_root : str
        Checkout root.
    run_root : str
        Data and output root of the run.
    processed_dir : str
        data/processed under `run_root`.
    tables_dir : str
        output/tables under `run_root`.
    logs_dir : str
        output/logs under `run_root`.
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
        """Return the two analysis years of this run's pair.

        The years come from config for the primary pair and from PAIR_YEARS
        for a pass.

        Returns
        -------
        tuple of int
            The two years.

        Raises
        ------
        ValueError
            If the pair has other than two years: many sites read
            min(YEARS) and max(YEARS) as baseline and current, and none is
            defined for a third year.
        """
        years = _resolve_years(self.pair)
        if len(years) != 2:
            raise ValueError(
                f"the analysis years for pair {self.pair!r} are {list(years)}; "
                "exactly two are required. The pipeline reads "
                "min(YEARS)/max(YEARS) as 'baseline' and 'current' at many sites, "
                "none of them defined for a third year.")
        return years

    @property
    def is_primary(self) -> bool:
        """Check whether this run is the primary pair (FIA_PAIR unset).

        Stages branch on it for what only the primary run does: the SQ1 and
        SQ3 levels and the primary-only stages.

        Returns
        -------
        bool
            True on the primary run, False in a pass.
        """
        return self.pair == "primary"

    def as_pass_block(self) -> dict[str, object]:
        """Return the pass block that `stage_manifest` writes into every manifest.

        The block omits `years`: resolving them for the primary pair imports
        the gitignored config, so every manifest build would fail without a
        personal config. Stages record their years in their own `extra`.

        Returns
        -------
        dict
            The keys pair, universe and pass_role.
        """
        return {"pair": self.pair, "universe": self.universe,
                "pass_role": self.pass_role}


def repo_root() -> str:
    """Return the checkout root.

    The root is derived from this file, so it is right in a worktree, a
    clone or a CI checkout, and it never moves under a pass.

    Returns
    -------
    str
        The parent directory of src/.
    """
    return os.path.dirname(_SRC_DIR)


def _env(name: str) -> str:
    """Return an environment variable stripped, or "" when unset."""
    return (os.environ.get(name) or "").strip()


def _resolve_years(pair: str) -> tuple[int, ...]:
    """Return the analysis years of a pair.

    `config` is imported here, not at module level, so core_io stays
    importable without a personal config; only the primary pair needs it.
    """
    fixed = PAIR_YEARS[pair]
    if fixed is not None:
        return fixed
    import config  # noqa: PLC0415 — see above
    return tuple(config.YEARS)


def run_context() -> RunContext:
    """Resolve FIA_PAIR into roots and a pass role.

    The result is not cached, so a test can set the variable per case; no
    stage calls this in a loop. `RunContext.years` checks the two-year rule.

    Returns
    -------
    RunContext
        The context of this process.

    Raises
    ------
    ValueError
        If FIA_PAIR names an unknown pair or the retired FIA_UNIVERSE is
        set.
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
    """Return the data and output root of this process.

    Every stage of a run resolves data/processed, output/tables and
    output/logs from here.

    Returns
    -------
    str
        The repo_root() on the primary run, pairs/<pair> under a pass.
    """
    return run_context().run_root


def primary_years() -> tuple[int, ...]:
    """Return the primary pair's years, whatever pass is running.

    `run_context().years` answers for this run's pair instead. Some
    quantities stay national-primary in every pass, above all the
    income-tercile cut points: cut on each pass's own baseline, they would
    put a tract in different groups per pass and the passes would stop
    being comparable.

    Returns
    -------
    tuple of int
        The values of config.YEARS.
    """
    return _resolve_years("primary")


def assert_not_primary_tree(path: str, ctx: RunContext | None = None) -> str:
    """Refuse a path that a pass would resolve into the primary tree.

    This is the last guard behind the root split: a path built from
    `repo_root()` or a hard-coded string must not be written by a pass.

    Parameters
    ----------
    path : str
        Path about to be written.
    ctx : RunContext or None, optional
        Run context; `run_context()` when None.

    Returns
    -------
    str
        `path` unchanged, so the call can wrap a path expression.

    Raises
    ------
    RuntimeError
        If a pass would write under a re-rooted tree of the primary tree.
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


#: Trees whose untracked files the clean-tree guard excuses, so that a stage
#: writing a result does not make the tree dirty for every later stage. pairs/
#: is listed because a pass writes its whole tree there. A modified or deleted
#: tracked file still counts anywhere, and so does an untracked file elsewhere.
ARTEFACT_TREES: tuple[str, ...] = ("output/", "data/", "pairs/")


#: Stages defined for the primary pass only. The pass chain does not run them.
#: These stages have no design for a pass, even where their paths would
#: resolve, so they abort at start. 09 and 09b mix roots; 11b, 11c and 12
#: are outside the pass chain.
PRIMARY_ONLY_STAGES: tuple[str, ...] = (
    "04b_acs_race_load",
    "09_SQ1_national",
    "09b_SQ1_robustness",
    "09d_benchmark_appendix",
    "09e_income_basis_comparison",
    "09f_SQ1_benchmark_2020",
    "11b_SQ3_coverage_gaps",
    "11c_SQ3_group_means",
    "12_stability",
    "15_nfip_long_run_policy_count",
)


def primary_input(relpath: str) -> str:
    """Return the primary tree's copy of a shared input, for any run.

    A pass rebuilds only the change-outcome chain. The inputs it shares with
    the primary run (acs_analysis and fiar_tract of the reference year, the
    NRI tract index, the NFIP analysis file for 07b's in-force check) are
    read from the primary tree, never rebuilt or copied. Writes still go
    through run_root(); `primary_reads_extra` records such reads.

    Parameters
    ----------
    relpath : str
        Project-relative path, with / or \\ separators.

    Returns
    -------
    str
        Absolute path under repo_root(); on the primary run the same path
        run_root() would give.
    """
    return os.path.join(repo_root(), *str(relpath).replace("\\", "/").split("/"))


def primary_reads_extra(paths: Sequence[str]) -> dict[str, object]:
    """Return the manifest block of the inputs a pass reads from the primary tree.

    Parameters
    ----------
    paths : sequence of str
        The stage's declared input paths (absolute).

    Returns
    -------
    dict
        Empty on the primary run. In a pass, {"primary_tree_reads": [...]}
        with one `file_provenance` record per path outside the run root,
        for merging into the manifest's `extra`.
    """
    ctx = run_context()
    if ctx.is_primary:
        return {}
    own = os.path.normcase(os.path.normpath(ctx.run_root)) + os.sep
    shared = [p for p in paths
              if not os.path.normcase(os.path.normpath(p)).startswith(own)]
    return {"primary_tree_reads": [file_provenance(p, repo_root()) for p in shared]}


def require_primary_run(stage_name: str, ctx: RunContext | None = None) -> None:
    """Abort a primary-only stage when a pass is configured.

    Every stage of PRIMARY_ONLY_STAGES calls this at the top of `main()`.

    Parameters
    ----------
    stage_name : str
        Stage name for the message.
    ctx : RunContext or None, optional
        Run context; `run_context()` when None.

    Raises
    ------
    SystemExit
        If the run is a pass.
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
    """Return the SHA-256 of a file, read in chunks to bound memory.

    Parameters
    ----------
    path : str
        File path.
    chunk : int, optional
        Read size in bytes; 1 MiB by default.

    Returns
    -------
    str
        The hex digest.
    """
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


#: A byte digest says two files are equal; for an untracked intermediate that a
#: producer rewrites, a manifest must say whether the content is equal. The
#: content digest is recorded beside the byte digest, never instead of it, and
#: carries this tag so a later definition cannot be mistaken for this one.
CONTENT_DIGEST_VERSION: str = "content-v1"
#: Suffixes of the untracked intermediates that get a content digest. Raw
#: extracts keep only their byte digest, and git and the regression ledgers
#: compare tracked tables.
_CONTENT_DIGEST_SUFFIXES: tuple[str, ...] = (".parquet", ".csv")
#: Per-directory cache of content digests, keyed by file name and byte digest,
#: so a file version is digested once however many stages read it.
CONTENT_DIGEST_CACHE: str = ".content_digest.json"
#: Set to "off" to stop writes to that cache (it is still read).
#: tests/conftest.py sets it so that no test writes under data/.
CONTENT_DIGEST_CACHE_ENV: str = "FIA_CONTENT_DIGEST_CACHE"
#: Names a second cache file outside the project tree, keyed by (suffix, byte
#: digest). tests/conftest.py points it at a pytest temp file, so a stage
#: subprocess in an isolated test root, where no sidecar may be written, still
#: digests each file version once per session. Unset, it is not used.
CONTENT_DIGEST_SESSION_CACHE_ENV: str = "FIA_CONTENT_DIGEST_SESSION_CACHE"
_CONTENT_NA: str = "\x00NA"
#: In-process memo in front of table_content_digest, keyed by (absolute path,
#: size, mtime_ns, byte digest): a stage that digests the same input for its
#: producer guard and again for its manifest pays once.
_CONTENT_DIGEST_MEMO: dict[tuple[str, int, int, str], str] = {}


def content_digest_eligible(relpath: str) -> bool:
    """Check whether a project-relative path gets a content digest.

    Parameters
    ----------
    relpath : str
        Project-relative path.

    Returns
    -------
    bool
        True for a parquet or CSV file under data/processed/ or
        pairs/<pair>/data/processed/.
    """
    rel = relpath.replace("\\", "/")
    in_processed = (rel.startswith("data/processed/")
                    or (rel.startswith("pairs/") and "/data/processed/" in rel))
    return in_processed and rel.endswith(_CONTENT_DIGEST_SUFFIXES)


def _canonical_column(series: pd.Series) -> pd.Series:
    """Convert one column to the content-v1 canonical form.

    Numbers, bool included, become float64, so int 3 and float 3.0 are the
    same content; -0.0 becomes 0.0 and every NaN one canonical NaN. Other
    values become text, with one sentinel for missing values. Integers
    beyond 2**53 lose precision; the project's identifiers are strings.

    Known limitation, kept so that recorded digests stay valid: pyarrow
    returns a nullable bool column as object in a batch that holds a null
    and as bool otherwise, so the digest of a table with such a column
    depends on the batch boundaries (batch_rows).
    """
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
    """Return the content-v1 digest of a parquet or CSV table.

    Parameters
    ----------
    path : str
        Parquet or CSV file.
    batch_rows : int, default 500_000
        Rows read per batch, which bounds memory.

    Returns
    -------
    str
        "content-v1:<64 hex>".

    Notes
    -----
    The columns are sorted by name and canonicalised by
    `_canonical_column`; pandas.util.hash_pandas_object (fixed key) hashes
    each row; the row hashes are sorted, so row order is not content; and
    SHA-256 runs over the column names and the sorted row hashes. Schema
    metadata, dtypes and file layout are not content. A CSV is read as
    text, so its content does not depend on line endings.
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
    """Return a table's content digest, cached beside the file.

    The cache CONTENT_DIGEST_CACHE is keyed by file name and byte digest,
    so a rewrite with new bytes is digested again. A cache that cannot be
    read or written is ignored; with CONTENT_DIGEST_CACHE_ENV "off"
    nothing is written. On a miss the session cache and the in-process
    memo are tried first.

    Parameters
    ----------
    path : str
        Parquet or CSV file.
    byte_sha256 : str
        The file's byte digest.

    Returns
    -------
    str
        The content-v1 digest.
    """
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
    """Read a JSON object, or return {} when it is missing or unreadable."""
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _session_key(name: str, byte_sha256: str) -> str:
    """Return the session-cache key of a file version."""
    return f"{os.path.splitext(name)[1].lower()}:{byte_sha256}"


def seed_content_digest_session(session_path: str, sidecars: Sequence[str]) -> int:
    """Write the session cache from existing per-directory cache files.

    tests/conftest.py seeds it from the primary tree's data/processed, so a
    stage run in an isolated test root finds the digests of the real runs.

    Parameters
    ----------
    session_path : str
        Session cache file to write; existing entries are kept.
    sidecars : sequence of str
        CONTENT_DIGEST_CACHE files to read; a missing one is skipped.

    Returns
    -------
    int
        Number of entries in the written cache.
    """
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
    """Return a table's content digest through the session cache and memo.

    The session key is (suffix, byte digest), because equal bytes read the
    same way have one content digest wherever the file lies.
    """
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
    """Return a path relative to the project root, with forward slashes.

    Thesis-facing outputs must never embed an absolute user path.

    Parameters
    ----------
    path : str
        Path to convert.
    base_dir : str
        Project root.

    Returns
    -------
    str
        The relative path; the base name when the two lie on different
        Windows drives.
    """
    try:
        rel = os.path.relpath(os.path.abspath(path), os.path.abspath(base_dir))
    except ValueError:                      # different drive on Windows
        return os.path.basename(path)
    return rel.replace(os.sep, "/")


#: Separator between blob hash and path in tracked_digest's lines: two spaces.
#: tests/test_sq2_slopes.py re-types it to reproduce the recipe by hand.
_TRACKED_DIGEST_SEP: str = "  "


def tracked_digest(base_dir: str, pathspec: str = "output/tables"
                   ) -> dict[str, object]:
    """Return one digest over the tracked files under a pathspec.

    The digest answers whether the committed artefact set still matches a
    baseline, so it reads git's blob hashes, not the files on disk: an
    uncommitted edit or a stray untracked file must not move it. Paths are
    in the hash, so two artefacts that swap names change it.

    Parameters
    ----------
    base_dir : str
        Repository root.
    pathspec : str, default "output/tables"
        Git pathspec.

    Returns
    -------
    dict
        The keys digest, n_files, pathspec and recipe, so the digest says
        what it counted.

    Raises
    ------
    RuntimeError
        If git ls-files fails or prints an unparsable line.

    Notes
    -----
    The recipe, to reproduce by hand: run `git ls-files -s -- <pathspec>`
    in `base_dir`; keep the blob SHA-1 and the path of each line; sort by
    path as Python's sorted() orders str; join "<blob-sha1>", two spaces,
    "<path>" lines with single newlines and no trailing newline; take
    SHA-256 of the UTF-8 text.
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
# This module knows files, hashes, git, the interpreter and the console, not
# FIAR, benchmarks or hypotheses: SQ2 and SQ3 need a manifest as much as SQ1,
# and they must not import SQ1 to reach one.
#
# LAYERING RULE (the one copy; core_stats, core_geo, labels and sq2_core point here)
#
#     core layer   (core_io, core_stats,   the bottom; may be imported by anything
#                   core_geo, labels)
#     family cores (sq1_core, sq2_core)    sit above it
#     stages       (00-15)                 sit above both
#
#     stages 00-15 may import the core layer.
#     Only these stages import sq1_core: 07b, 09, 09b, 09d, 09e.
#     Only these stages import sq2_core: 10_SQ2_threshold,
#     10_SQ2_indicators, 11, 11b.
#     Stages never import each other's private symbols.
#     One exception runs downward: sq2_core loads stage 07_acs_nfip_match.py
#     (load_sibling) for the in-force predicate, so that family core depends
#     on a stage.
#
# A stage outside SQ1 that imports sq1_core would make SQ1's benchmarks and
# verdicts reachable, and changeable, from outside SQ1; the same holds for
# sq2_core, and the two family cores do not import each other. Reaching private
# symbols of another stage sideways is the same violation, and loading a stage
# executes it (see load_sibling). A shared algorithm moves down to the core
# layer instead: core_stats holds the numerical rules, this module the
# provenance, and a stage that needs both imports both.

def load_sibling(filename: str, alias: str, src_dir: str | None = None):
    """Import a numbered sibling stage from a src/ folder by file path.

    A module name that starts with a digit is not a Python identifier, so a
    stage that needs a definition from a numbered stage loads it through
    importlib. This is the only loader; stages do not keep private copies.

    Parameters
    ----------
    filename : str
        Stage file under `src_dir`.
    alias : str
        Module name to register it under.
    src_dir : str or None, optional
        Directory of the stage; src/ when None.

    Returns
    -------
    module
        The executed module.

    Raises
    ------
    ImportError
        If the file cannot be loaded.

    Notes
    -----
    Loading executes the target module top to bottom, so a stage loaded
    this way must guard its pipeline behind `if __name__ == "__main__":`.
    tests/test_figures_import_is_side_effect_free.py checks that guard for
    13_figures.py.
    """
    if src_dir is not None:
        path = os.path.join(src_dir, filename)
    else:
        hits = [os.path.join(_SRC_DIR, f, filename) for f in SRC_FOLDERS
                if os.path.isfile(os.path.join(_SRC_DIR, f, filename))]
        if len(hits) != 1:
            raise ImportError(f"{filename!r} found {len(hits)} times under "
                              f"{_SRC_DIR!r}; expected exactly once")
        path = hits[0]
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
    """Return the current commit and working-tree state for a manifest.

    Untracked files under ARTEFACT_TREES do not make the tree dirty, because
    cleanliness concerns the code, not the artefacts; every other change
    does. A tracked artefact that differs from the commit therefore makes
    the tree dirty, but not the code: code_dirty is True only when a path
    outside ARTEFACT_TREES differs, and artefacts_modified counts the
    tracked artefacts that differ. In a chained run every stage rewrites
    tracked tables and manifests, so from the second stage on the tree is
    dirty while the code still matches the commit (decision GIT-STATE,
    2026-11-03, docs/decisions_sq1.md).

    Parameters
    ----------
    base_dir : str
        Repository to ask.

    Returns
    -------
    dict
        The keys commit, branch, working_tree_dirty, dirty_entries,
        untracked_artefacts_ignored, code_dirty and artefacts_modified;
        values are None, not an exception, when git is unavailable.
    """
    def _run(*args: str) -> str | None:
        try:
            out = subprocess.run(
                ["git", *args], cwd=base_dir, capture_output=True,
                text=True, timeout=20, check=False)
            # Strip only the line end: a porcelain line for a modified tracked
            # file starts with a space, which strip() would drop.
            return out.stdout.rstrip("\r\n") if out.returncode == 0 else None
        except (OSError, subprocess.SubprocessError):
            return None

    commit = _run("rev-parse", "HEAD")
    status = _run("status", "--porcelain")
    branch = _run("rev-parse", "--abbrev-ref", "HEAD")

    def _under_artefact_tree(line: str) -> bool:
        # A porcelain line is "XY path", or "XY old -> new" for a rename;
        # every path it names must lie under ARTEFACT_TREES.
        body = line[3:]
        paths = body.split(" -> ") if " -> " in body else [body]
        return all(p.strip().strip('"').replace("\\", "/").startswith(ARTEFACT_TREES)
                   for p in paths)

    def _is_artefact_noise(line: str) -> bool:
        return line.startswith("?? ") and _under_artefact_tree(line)

    dirty_lines: list[str] = []
    if status is not None:
        dirty_lines = [ln for ln in status.splitlines()
                       if ln.strip() and not _is_artefact_noise(ln)]
    code_lines = [ln for ln in dirty_lines if not _under_artefact_tree(ln)]

    return {
        "commit": commit,
        "branch": branch,
        "working_tree_dirty": None if status is None else bool(dirty_lines),
        "dirty_entries": dirty_lines,
        "untracked_artefacts_ignored": (
            None if status is None
            else len([ln for ln in status.splitlines() if _is_artefact_noise(ln)])),
        "code_dirty": None if status is None else bool(code_lines),
        "artefacts_modified": (
            None if status is None else len(dirty_lines) - len(code_lines)),
    }


def require_clean_working_tree(
    base_dir: str,
    allow_dirty: bool,
    script_label: str,
) -> dict[str, object]:
    """Record the git working-tree state for the manifest; never refuse.

    Outputs of a run whose code differs from the commit correspond to the
    recorded commit plus unknown edits, so they cannot support a
    reproducibility claim. Until 2026-11-03 the guard refused such a run;
    it now prints a warning and the manifest records the commit, the dirty
    flag and the dirty entries, which is what a reader needs to judge an
    output (decision 2026-11-03, after the code review: an analysis should
    not depend on the state of the repository). The status rests on the
    code alone (code_dirty): tracked artefacts that differ from the commit,
    as when earlier stages of the same run rewrote them, are counted and
    listed but do not make the status DIRTY (decision GIT-STATE).

    Parameters
    ----------
    base_dir : str
        Repository root.
    allow_dirty : bool
        Kept for the stages' --allow-dirty flag; it only marks the run as
        deliberately dirty. A stage that writes a manifest records the flag.
    script_label : str
        Script name for the error message.

    Returns
    -------
    dict
        The `git_state` record plus allow_dirty_flag and a readable
        reproducibility_status, for the manifest.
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

    if not state.get("code_dirty"):
        n_artefacts = state.get("artefacts_modified") or 0
        state["reproducibility_status"] = (
            "clean code: the code corresponds exactly to the recorded commit; "
            f"{n_artefacts} tracked artefact file(s) under {', '.join(ARTEFACT_TREES)} "
            "differ from it, as when earlier stages of the same run rewrote them "
            "(see dirty_entries)")
        print(f"[{script_label}] note: the code matches commit "
              f"{state.get('commit') or 'unknown'}; {n_artefacts} tracked artefact "
              "file(s) differ from it (see dirty_entries in the manifest).")
        return state

    if allow_dirty:
        state["reproducibility_status"] = (
            "DIRTY working tree, marked with --allow-dirty: the outputs correspond "
            "to the recorded commit plus uncommitted changes and must not be cited "
            "as reproducible from that commit")
        return state

    state["reproducibility_status"] = (
        "DIRTY working tree: the outputs correspond to the recorded commit plus "
        "uncommitted changes and must not be cited as reproducible from that commit")
    print(f"[{script_label}] WARNING: the git working tree is dirty; the manifest records "
          f"commit {state.get('commit') or 'unknown'} and the dirty entries.")
    return state


# =============================================================
# 5  ENVIRONMENT
# =============================================================

ENVIRONMENT_FILES: tuple[str, ...] = ("environment.yml", "requirements.lock.txt")
PROVENANCE_FILE: str = os.path.join("data", "provenance.json")


def environment_info() -> dict[str, object]:
    """Return the interpreter, platform and package versions of this process.

    Returns
    -------
    dict
        The keys python_version, platform and packages; packages maps
        numpy, pandas, duckdb, pyarrow, scipy and matplotlib to their
        __version__, or to "not installed".
    """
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
    """Return the provenance record of one input file.

    Size and mtime are kept beside the digest: they say which file was on
    disk at run time, so a reader can tell a re-downloaded input from a
    re-derived one.

    Parameters
    ----------
    path : str
        File (absolute).
    base_dir : str
        Root the path is recorded against.

    Returns
    -------
    dict
        The keys path, sha256, size_bytes, modified_utc and status "read",
        plus content_sha256 for an untracked intermediate; path and status
        "absent" for a missing file.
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
    """Return the provenance block every manifest carries.

    Upstream acquisition facts live in the gitignored data/provenance.json,
    written by scripts/nfip_v2_provenance_pull.py. Without that file the block
    lists the missing facts explicitly, so it does not read as complete.

    Parameters
    ----------
    input_paths : sequence of str
        Files the run read (absolute).
    base_dir : str
        Repository root for the records and data/provenance.json.

    Returns
    -------
    dict
        The keys inputs (one `file_provenance` record per file),
        environment_files (the pinned environment files and their digests)
        and upstream_acquisition (data/provenance.json verbatim, or an
        "absent" record).
    """
    env: list[dict[str, object]] = []
    for name in ENVIRONMENT_FILES:
        rec = file_provenance(os.path.join(base_dir, name), base_dir)
        if rec.get("status") == "absent":
            rec["note"] = ("not captured; restore environment.yml from the repository "
                           "and write requirements.lock.txt with `conda list --explicit "
                           "> requirements.lock.txt`, so the manifest can identify the "
                           "package versions used")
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
                "the OpenFEMA NFIP download date and dataset version",
                "the ACS API call date",
                "the Census 2020<->2010 tract relationship file's date and download "
                "source",
            ],
            "note": ("data/provenance.json is absent; run "
                     "scripts/nfip_v2_provenance_pull.py to record the "
                     "acquisition facts. Without it this manifest identifies the "
                     "files its numbers came from, by digest, but not when they "
                     "were obtained."),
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
    """Duplicate stdout to a stage's log file.

    Call sites keep plain print(); the full transcript reaches the log. The
    log is opened in write mode, so a re-run replaces its stage's single
    fixed-path log.

    Parameters
    ----------
    stream : object
        Console stream to write through, usually sys.stdout.
    path : str
        Log file; its directory is created.
    """

    def __init__(self, stream, path: str) -> None:
        """Open the log file for writing.

        Parameters
        ----------
        stream : object
            Console stream.
        path : str
            Log file.
        """
        self._stream = stream
        os.makedirs(os.path.dirname(path), exist_ok=True)
        # The handle lives as long as the Tee; close() closes it.
        self._fh = open(path, "w", encoding="utf-8")  # noqa: SIM115

    def write(self, data: str) -> int:
        """Write text to the console stream and the log file.

        Parameters
        ----------
        data : str
            Text to write.

        Returns
        -------
        int
            Its length, as a text stream's write() returns.
        """
        self._stream.write(data)
        self._fh.write(data)
        return len(data)

    def flush(self) -> None:
        """Flush the console stream and the log file."""
        self._stream.flush()
        self._fh.flush()

    def close(self) -> None:
        """Close the log file; the console stream stays open."""
        self._fh.close()


def utf8_console() -> None:
    """Make stdout and stderr write UTF-8, escaping unencodable characters.

    The stages print glossary strings (an arrow, tau-hat), which raise
    UnicodeEncodeError on a Windows console or under cp1252 redirection.
    Every stage's main() calls this first, so a run does not depend on
    PYTHONIOENCODING. A stream that cannot be reconfigured (a test capture,
    a Tee) is left as it is.
    """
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
    """Declare one file a stage reads.

    Attributes
    ----------
    path : str
        Absolute path on disk.
    produced_by : str
        Script that creates it, named in the error when it is missing.
    depends_on : tuple of str
        Absolute paths the input is derived from; if one is newer, the
        input is stale. Empty for a raw or hand-curated input.
    optional : bool
        A missing optional input is recorded, not raised.
    """

    path: str
    produced_by: str
    depends_on: tuple[str, ...] = field(default_factory=tuple)
    optional: bool = False


#: produced_by of a version-controlled reference table that no script
#: produces, named once so every stage declares such a table the same way.
TRACKED_REFERENCE_ORIGIN: str = "(version-controlled reference table; nothing to run)"


def _producer_hint(produced_by: str) -> str:
    """Return the remedy for a missing input, as `validate_inputs` prints it.

    Notes
    -----
    A producer whose first word is a .py file is a stage, and the hint is
    its run command. Any other producer is a download or reference note,
    which is printed as it stands.
    """
    words = produced_by.split()
    if words and words[0].endswith(".py"):
        return f"run `python src/{produced_by}`"
    return produced_by


def validate_inputs(inputs: Sequence[StageInput], base_dir: str) -> list[dict[str, object]]:
    """Check that every non-optional declared input exists.

    Parameters
    ----------
    inputs : sequence of StageInput
        Declared inputs.
    base_dir : str
        Repository root for the recorded paths.

    Returns
    -------
    list of dict
        One record per input (path, produced_by, status), so the manifest
        states which optional inputs were absent.

    Raises
    ------
    FileNotFoundError
        If a required input is missing; the message names its producer.
    """
    missing = [i for i in inputs if not i.optional and not os.path.exists(i.path)]
    if missing:
        lines = [f"    {project_relative(i.path, base_dir)}"
                 f"  <- {_producer_hint(i.produced_by)}" for i in missing]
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
    """Refuse to run on a superseded intermediate unless forced.

    An input is stale when something it was derived from is newer. The
    stage would complete, and its numbers would describe a sample that no
    longer exists. The check compares modification times, because a digest
    shows that files differ, never which came first.

    Parameters
    ----------
    inputs : sequence of StageInput
        Declared inputs with their `depends_on` paths.
    base_dir : str
        Repository root for the recorded paths.
    force : bool
        Run although an input is stale.
    script_label : str
        Script name for the error message.

    Returns
    -------
    list of dict
        One record per stale input, empty when none is, so a forced run
        records what it overrode.

    Raises
    ------
    RuntimeError
        If an input is stale and `force` is False.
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
                    # Milliseconds: at second resolution two files written
                    # moments apart print the same time, and the message
                    # looks wrong.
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
    """Return the (path, sha256) pairs a producer manifest recorded under /inputs.

    A manifest without the list, or an entry without both fields, raises
    instead of verifying nothing.

    Parameters
    ----------
    manifest : object
        Loaded manifest JSON.
    manifest_label : str
        Manifest name for the error message.
    produced_by : str
        Script that writes it, for the error message.

    Returns
    -------
    list of tuple of str
        The pairs in /inputs order.

    Raises
    ------
    RuntimeError
        If the manifest is not a dict, has no /inputs list or an entry
        lacks path or sha256.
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
    """Refuse to run when a producer's recorded inputs have changed, unless forced.

    The producer's manifest records the digest of every file it read.
    Re-hashing them shows whether its outputs still describe the files on
    disk, independent of timestamps. The check reaches one producer deep;
    each producer's own guard covers its producers.

    Parameters
    ----------
    manifest_path : str
        The producer's manifest.
    produced_by : str
        Script that writes it, named when it is missing.
    base_dir : str
        Root the recorded project-relative paths resolve against.
    force : bool
        Run although a recorded input changed.
    script_label : str
        Script name for the error message.
    entries : callable or None, optional
        Reader of the (path, sha256) pairs from the loaded manifest;
        `recorded_input_hashes` when None. A caller whose producer records
        further digests under another key passes a reader that adds them.

    Returns
    -------
    list of dict
        One record per listed file that is "absent" or "changed", so a
        forced run can record what it overrode.

    Raises
    ------
    FileNotFoundError
        If the manifest is missing.
    RuntimeError
        If the manifest is malformed, or a listed file changed and `force`
        is False.

    Notes
    -----
    A changed byte digest is accepted when the producer recorded a content
    digest for the file and the content is unchanged.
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

    # Where the producer recorded a content digest, a file whose bytes changed
    # but whose content did not (a re-run of its own producer) is still the
    # file the producer read.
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
    """Build one /inputs record from a byte digest the caller computed.

    The content digest lets the regression ledgers compare an input whose
    bytes a producer re-run may change. Stages 09, 09b and 09e build their
    own "inputs" list with this.

    Parameters
    ----------
    rel_path : str
        Project-relative path.
    sha256 : str
        Byte digest of the file.
    base_dir : str
        Root `rel_path` resolves against for the content digest.

    Returns
    -------
    dict
        The keys path and sha256, plus content_sha256 for an untracked
        intermediate.
    """
    rec: dict[str, object] = {"path": rel_path, "sha256": sha256}
    if content_digest_eligible(rel_path):
        rec["content_sha256"] = cached_content_digest(os.path.join(base_dir, rel_path),
                                                      sha256)
    return rec


def _input_record(path: str, base_dir: str) -> dict[str, object]:
    """Hash an absolute path and build its /inputs record."""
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

    The fixed keys make two manifests comparable; stage-specific content
    goes in `extra`, merged at the top level.

    Parameters
    ----------
    analysis : str
        Description of the stage's analysis.
    script : str
        Stage file name.
    base_dir : str
        Repository root every path is recorded against.
    input_paths : sequence of str
        Files read (absolute); those that exist are hashed into /inputs
        and /provenance/inputs.
    outputs : sequence of str
        Files written (project-relative).
    runtime_seconds : float
        Run time.
    git : dict
        Result of `git_state` or `require_clean_working_tree`.
    seed : int or None, optional
        Random seed; an explicit null for a deterministic stage, so it
        differs from a seed nobody recorded.
    warnings : sequence of str, optional
        Warnings to record.
    stale_inputs : sequence of dict, optional
        Records the staleness guard overrode.
    extra : dict or None, optional
        Stage-specific keys merged last.

    Returns
    -------
    dict
        The manifest; `write_manifest` writes it.
    """
    manifest: dict[str, object] = {
        "analysis": analysis,
        "script": script,
        # The pass block is emitted here so no stage can forget it, and before
        # `extra` is merged so a stage can still override it.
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
    """Write a frame as CSV and record its project-relative path.

    The frame is written as received, without index and with LF line
    endings (`write_csv`): the frames carry their key columns, so an index
    would add an unnamed column the frozen baselines lack.

    Parameters
    ----------
    df : pandas.DataFrame
        Table to write.
    directory : str
        Output directory; created if needed.
    filename : str
        File name.
    written : list of str
        The caller's output list for the manifest; the project-relative
        path is appended in place.
    base_dir : str
        Project root.
    """
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, filename)
    write_csv(df, path)
    written.append(project_relative(path, base_dir))


def write_csv(df: pd.DataFrame, path_or_handle, **kwargs) -> None:
    """Write a frame as CSV without index and with LF line endings.

    pandas writes CRLF on Windows, which would rewrite every byte of a table
    whose numbers did not change.

    Parameters
    ----------
    df : pandas.DataFrame
        Table to write.
    path_or_handle : str or file object
        Target; a handle must be opened with newline="".
    **kwargs
        Further to_csv keywords.
    """
    df.to_csv(path_or_handle, index=False, lineterminator="\n", **kwargs)


def figure_hashes(paths: Sequence[str], base_dir: str) -> dict[str, str]:
    """Return the SHA-256 of every figure that exists.

    output/figures/ is gitignored, so the manifest is the only record of
    which PNG a run produced. 11, 11b, 15 and src/figures/stakeholder_map.py
    call this; 13_figures and sq2_segmented hash their PNGs with
    `sha256_file` directly.

    Parameters
    ----------
    paths : sequence of str
        Figure files (absolute).
    base_dir : str
        Root the keys are relative to.

    Returns
    -------
    dict
        Digests keyed by project-relative path; missing files are left out.
    """
    return {project_relative(p, base_dir): sha256_file(p)
            for p in paths if os.path.exists(p)}


def write_manifest(path: str, manifest: dict[str, object], base_dir: str) -> str:
    """Write a manifest as indented JSON.

    Parameters
    ----------
    path : str
        Manifest file; its directory is created.
    manifest : dict
        The manifest; manifest_path is added in place.
    base_dir : str
        Project root.

    Returns
    -------
    str
        Project-relative path of the manifest, for the caller's output list.
    """
    os.makedirs(os.path.dirname(path), exist_ok=True)
    manifest["manifest_path"] = project_relative(path, base_dir)
    # LF on every platform, as write_csv; a CRLF manifest would differ from
    # its LF index blob in line endings only.
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(manifest, fh, indent=2, default=str)
    return project_relative(path, base_dir)


# --- the wording-sweep column predicate ------------------------------------
def is_text_column(series: pd.Series) -> bool:
    """Check whether a wording sweep must read a column.

    This is the one definition of a text column for the wording guards
    (tests/test_text_column_predicate.py).

    Parameters
    ----------
    series : pandas.Series
        Column to test.

    Returns
    -------
    bool
        True for object or string dtype, including a categorical with
        string categories.

    Notes
    -----
    Under pandas 3 with future.infer_string, text has dtype "str", not
    object, so a test against object alone would skip every prose column.
    Neither pandas predicate suffices alone: is_string_dtype() is False for
    an object column of ints, of bools with missing values or of mixed
    values, and is_object_dtype() is False for "str". The disjunction
    selects both.
    """
    import pandas as pd  # local: importing core_io imports no pandas

    return bool(pd.api.types.is_object_dtype(series)
                or pd.api.types.is_string_dtype(series))


# =============================================================
# 10  VERSIONED REFERENCE TABLES
# =============================================================
# A published constant an analysis compares against or deflates with is data:
# it has a source, a series identifier and a retrieval date, so it lives in a
# version-controlled file a reader can audit, not in a dict in a script.
#
# The loader lives here, not in sq1_core, because it reads a file, which
# sq1_core's import contract forbids, and its hash belongs in the manifest.
# The CPI-U is a national price index, not an SQ1 concept.

CPI_U_REFERENCE_FILENAME: str = "cpi_u_reference.csv"
CPI_U_REFERENCE_PATH: str = os.path.join("data", "reference", CPI_U_REFERENCE_FILENAME)

# The one series this project deflates with: All Urban Consumers, All Items,
# U.S. city average, not seasonally adjusted, 1982-84=100. It is asserted,
# because a regional or seasonally adjusted series has the same shape and
# would deflate silently and wrongly.
CPI_U_SERIES_ID: str = "CUUR0000SA0"
CPI_U_REQUIRED_COLUMNS: frozenset[str] = frozenset({
    "year", "series_id", "index_value", "basis", "geography",
    "seasonal_adjustment", "source", "source_url", "retrieval_date",
})


def load_cpi_u(base_dir: str, required_years: Sequence[int] = ()) -> dict[int, float]:
    """Read and validate the version-controlled CPI-U annual averages.

    Validation runs before any caller deflates, so a missing year fails
    with a message instead of a KeyError mid-table; there is no fallback.
    The values are the BLS-published annual averages, not means of monthly
    values; the two differ in the last digit and only the published one is
    citable.

    Parameters
    ----------
    base_dir : str
        Repository root.
    required_years : sequence of int, optional
        Years that must be present.

    Returns
    -------
    dict
        Index values keyed by year.

    Raises
    ------
    FileNotFoundError
        If the reference file is missing.
    ValueError
        If a required column is missing, the series is not
        CPI_U_SERIES_ID alone, a year is duplicated, an index value is not
        positive or a required year is absent.
    """
    import pandas as pd  # local: importing core_io imports no pandas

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
# File names shared across modules, or kept here with their siblings, each
# defined once; the writer and every reader take the name from here. Names only: which tree a stage
# reads from stays with the stage. A template's fields are filled where it
# is used.

# --- data/raw ---------------------------------------------------------------
#: The Census 2020 <-> 2010 tract relationship file (07's vintage rescue).
CROSSWALK_FILENAME: str = "tab20_tract20_tract10_natl.txt"
#: The FEMA National Risk Index tract table (08).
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
SQ1_R02_TABLE: str = "r02_no_contents_coverage_subsample.csv"            # 09b
SQ1_R03_TABLE: str = "r03_minimum_policy_floor.csv"                      # 09b
SQ1_R05_TABLE: str = "r05_upper_tail_concentration.csv"                  # 09b
SQ1_PRIMARY_MANIFEST: str = "sq1_primary_manifest.json"                  # 09
SQ1_ROBUSTNESS_MANIFEST: str = "sq1_robustness_manifest.json"            # 09b

# --- output/tables/sq2 ------------------------------------------------------
THRESHOLD_H3_SUMMARY_TABLE: str = "threshold_h3_summary.csv"             # 10
THRESHOLD_H3_HLS_SET_TABLE: str = "threshold_h3_hls_set.csv"             # 10
THRESHOLD_H3_HLS_GRID_TABLE: str = "threshold_h3_hls_grid.csv"           # 10
THRESHOLD_H3_ROBUSTNESS_TABLE: str = "threshold_h3_robustness.csv"       # 10b
SQ2_HLS_MANDATORY_POINTS_TABLE: str = "sq2_hls_mandatory_points.csv"     # sq2_hls

# --- docs -------------------------------------------------------------------
#: The written algorithm the HLS grid bootstrap implements (docs/).
HLS_ALGORITHM_DOC: str = "sq2_hls_grid_bootstrap_algorithm.md"


# =============================================================
# 12. FILTER ATTRITION
# =============================================================
# Shared by 03, 06, 07, 09f and 10_SQ2_threshold. A stage applies each filter with
# apply_filter, which logs the step, and prints the table once with
# print_attrition_report, whose parameters cover the stages' formatting.

#: One row per filter step: (filter_id, description, n_removed, n_remaining).
AttritionLog = list[tuple[str, str, int, int]]


def apply_filter(df: pd.DataFrame, mask: pd.Series, filter_id: str, description: str,
                 attrition_log: AttritionLog) -> pd.DataFrame:
    """Keep the rows where a mask is True, log the step and print one line.

    Parameters
    ----------
    df : pandas.DataFrame
        Rows before the filter; not modified.
    mask : pandas.Series
        Boolean mask aligned with `df`.
    filter_id : str
        Filter label.
    description : str
        What the filter removes.
    attrition_log : AttritionLog
        Log; (filter_id, description, n_removed, n_remaining) is appended
        in place.

    Returns
    -------
    pandas.DataFrame
        The rows that pass.
    """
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
    """Print the attrition table of a log.

    Parameters
    ----------
    attrition_log : AttritionLog
        Filter steps.
    n_start : int or None, optional
        Starting count; the log's first pre-filter count when None.
    n_final : int or None, optional
        Final count; the log's last remaining count when None.
    unit : str, default "tracts"
        What is counted, e.g. "records".
    removed_pct_decimals : int, default 4
        Decimals of the removed share.
    signed_removed : bool, default False
        Print a negative removal (a step that adds rows, as 07's vintage
        rescue) with its sign.

    Notes
    -----
    With the defaults the table is consistent with the log by
    construction. A zero start prints 0 %.
    """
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
