"""
CL1_COMPARE.PY — behaviour-equivalence check for CL-1 batch B4 (and the seal)
============================================================================
Read-only with respect to the repository: it COPIES artefacts out and writes only
into the snapshot directory you name (keep that OUTSIDE the repo). It runs no
stage; you run the stages, this records and compares what they wrote.

WHY SMOKE MODE IS USED HERE
---------------------------
Smoke mode was retired as a TEST GUARD in C4-R (decision 5.1/a): the smoke tree is
gitignored and its frozen values described a superseded extract, so pinning it in
the suite asserted nothing citable. That retirement does not touch its use as a
COMPARISON INSTRUMENT. Two smoke runs of the same inputs, the same seed and the
same draw count, one on the pre-B4 code and one on the B4 code, must write
value-identical artefacts if B4 changed structure only. That is what this script
checks. The final-mode run at the end of CL-1 seals the same property in final
mode.

WHAT IS COMPARED
----------------
Target `smoke10` (python src/10_SQ2_threshold.py --mode smoke):
  every file 10 writes into the smoke tree, located through 10's own
  resolve_out_dirs("smoke") and filename constants: the summary, HLS set, HLS
  grid, candidate comparison, poverty-missing profile, HBS table and manifest in
  results_dir, and the four per-cell intermediates (panel, LR profile, residual
  diagnostics, regime VIF) for every cell stem that exists.
Target `final10e` (python src/10e_SQ2_slopes.py):
  threshold_h3_slopes_over_set.parquet, threshold_h3_slopes_summary.csv,
  threshold_h3_second_threshold.csv and sq2_slopes_manifest.json in the FINAL
  results_dir.

For every table (CSV or parquet):
  * the d3c fingerprint of C4-R, verbatim (value-level, never file bytes), with
    the row key = ALL columns, so values_sha256 is the order-independent identity
    of the row multiset: same rows with same values, bit for bit (DOUBLE->VARCHAR
    is DuckDB's shortest round-trip representation);
  * per-column UNKEYED value sums, so a difference names the columns that moved;
  * a SHA-256 of any leading '#' comment header (the HLS tables carry one),
    compared separately; the header is stripped before the CSV is read.
For every manifest (JSON): the document with the volatile keys removed
(/executed_utc, /runtime_seconds, /git, /environment — the same list as
tests/test_sq1_regression.py::VOLATILE_MANIFEST_KEYS), compared key by key.
FRESHNESS: every file in the AFTER snapshot must be newer than the same file in
the BEFORE snapshot, so a stage that silently did not write is caught instead of
comparing a file with itself.

On a difference, the copies are loaded with pandas and each numeric column is
reported with its largest absolute difference between the sorted value vectors.

USAGE (cwd = the repository root, python_course env, PYTHONPATH / FIA_PAIR /
FIA_UNIVERSE unset)
  python C:\\cl1_tools\\cl1_compare.py snapshot smoke10  <DIR>
  python C:\\cl1_tools\\cl1_compare.py snapshot final10e <DIR>
  python C:\\cl1_tools\\cl1_compare.py compare <BEFORE_DIR> <AFTER_DIR>
Exit code of `compare`: 0 = equivalent, 1 = a difference, 2 = unusable input.
"""
from __future__ import annotations

import datetime
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys

import duckdb

REPO = os.getcwd()
VOLATILE = ("executed_utc", "runtime_seconds", "git", "environment")


def _fail(msg: str) -> None:
    print(f"ERROR: {msg}")
    sys.exit(2)


def _guard_environment() -> None:
    if not (os.path.isdir(os.path.join(REPO, "src")) and os.path.exists(os.path.join(REPO, "config.py"))):
        _fail("run from the repository root (src/ and config.py must be here)")
    for var in ("PYTHONPATH", "FIA_PAIR", "FIA_UNIVERSE"):
        if os.environ.get(var):
            _fail(f"{var} is set; unset it")


# ---- verbatim from tests/test_pass_invariance.py (the d3c convention) ---------
def fingerprint(path: str, key: tuple[str, ...]) -> dict[str, object]:
    """Shape + a SHA-256 over values (never over file bytes) of one artefact."""
    p = path.replace("\\", "/")
    src = (f"read_parquet('{p}')" if p.endswith(".parquet")
           else f"read_csv('{p}', header=true, all_varchar=true)")
    con = duckdb.connect()
    try:
        con.execute("SET memory_limit='4GB'")
        described = con.execute(f"DESCRIBE SELECT * FROM {src}").fetchall()
        types = {r[0]: r[1] for r in described}
        missing = [k for k in key if k not in types]
        if missing:
            raise KeyError(f"key column(s) {missing} absent from {path}")
        key_sql = " || '|' || ".join(
            f"COALESCE(CAST(\"{k}\" AS VARCHAR), '<NULL>')" for k in key)
        n_rows, n_keys = con.execute(
            f"SELECT COUNT(*), COUNT(DISTINCT {key_sql}) FROM {src}").fetchone()
        names = sorted(types)
        sums = con.execute("SELECT " + ", ".join(
            f"CAST(SUM(CAST(hash({key_sql} || '|' || "
            f"COALESCE(CAST(\"{c}\" AS VARCHAR), '<NULL>')) AS HUGEINT)) AS VARCHAR)"
            for c in names) + f" FROM {src}").fetchone()
    finally:
        con.close()
    per_column = dict(zip(names, sums))
    return {
        "n_rows": int(n_rows),
        "n_keys": int(n_keys),
        "n_columns": len(names),
        "columns_sha256": hashlib.sha256(
            "\n".join(f"{c}:{types[c]}" for c in names).encode()).hexdigest(),
        "values_sha256": hashlib.sha256(
            "\n".join(f"{c}={per_column[c]}" for c in names).encode()).hexdigest(),
        "per_column": per_column,
    }
# ---- end verbatim -------------------------------------------------------------


def _columns(path: str) -> list[str]:
    p = path.replace("\\", "/")
    src = (f"read_parquet('{p}')" if p.endswith(".parquet")
           else f"read_csv('{p}', header=true, all_varchar=true)")
    con = duckdb.connect()
    try:
        return [r[0] for r in con.execute(f"DESCRIBE SELECT * FROM {src}").fetchall()]
    finally:
        con.close()


def _unkeyed_sums(path: str) -> dict[str, str]:
    p = path.replace("\\", "/")
    src = (f"read_parquet('{p}')" if p.endswith(".parquet")
           else f"read_csv('{p}', header=true, all_varchar=true)")
    cols = _columns(path)
    con = duckdb.connect()
    try:
        row = con.execute("SELECT " + ", ".join(
            f"CAST(SUM(CAST(hash(COALESCE(CAST(\"{c}\" AS VARCHAR), '<NULL>')) AS HUGEINT)) AS VARCHAR)"
            for c in cols) + f" FROM {src}").fetchone()
    finally:
        con.close()
    return dict(zip(cols, row))


def _strip_comment_header(src_path: str, dst_path: str) -> str:
    """Copy a CSV without its leading '#' lines; return the header's SHA-256."""
    with open(src_path, encoding="utf-8", newline="") as fh:
        lines = fh.readlines()
    i = 0
    while i < len(lines) and lines[i].startswith("#"):
        i += 1
    with open(dst_path, "w", encoding="utf-8", newline="") as fh:
        fh.writelines(lines[i:])
    return hashlib.sha256("".join(lines[:i]).encode("utf-8")).hexdigest()


def _normalise_manifest(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        doc = json.load(fh)
    return {k: v for k, v in doc.items() if k not in VOLATILE}


def _flatten(obj, prefix="") -> dict[str, object]:
    out: dict[str, object] = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.update(_flatten(v, f"{prefix}/{k}"))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out.update(_flatten(v, f"{prefix}[{i}]"))
    else:
        out[prefix] = obj
    return out


def _target_files(target: str) -> list[str]:
    sys.path.insert(0, os.path.join(REPO, "src"))
    import core_io  # noqa: E402
    tr = core_io.load_sibling("10_SQ2_threshold.py", "_cl1_compare_threshold")
    if target == "smoke10":
        dirs = tr.resolve_out_dirs("smoke", REPO)
        res, proc = dirs["results_dir"], dirs["proc_dir"]
        files = [os.path.join(res, n) for n in (
            tr.THRESHOLD_H3_SUMMARY_FILENAME, tr.THRESHOLD_H3_HLS_SET_FILENAME,
            tr.THRESHOLD_H3_HLS_GRID_FILENAME, tr.THRESHOLD_H3_CANDIDATE_FILENAME,
            tr.THRESHOLD_H3_POVERTY_MISSING_FILENAME, tr.THRESHOLD_H3_HBS_FILENAME,
            tr.THRESHOLD_H3_MANIFEST_FILENAME)]
        for cand in tr.THRESHOLD_CANDIDATES:
            for outcome in tr.H3_OUTCOMES:
                for spec in (tr.SPEC_BIVARIATE, tr.SPEC_CENSORING):
                    stem = tr.intermediates_stem(outcome, cand, spec)
                    for tmpl in (tr.THRESHOLD_H3_PANEL_TMPL, tr.THRESHOLD_H3_LR_PROFILE_TMPL,
                                 tr.THRESHOLD_H3_RESID_DIAG_TMPL, tr.THRESHOLD_H3_REGIME_VIF_TMPL):
                        path = os.path.join(proc, tmpl.format(stem=stem))
                        if os.path.exists(path):
                            files.append(path)
        return files
    if target == "final10e":
        import sq2_slopes  # noqa: E402
        res = tr.resolve_out_dirs("final", REPO)["results_dir"]
        return [os.path.join(res, n) for n in (
            sq2_slopes.SLOPES_OVER_SET_FILENAME, sq2_slopes.SLOPES_SUMMARY_FILENAME,
            sq2_slopes.SECOND_THRESHOLD_FILENAME, "sq2_slopes_manifest.json")]
    _fail(f"unknown target {target!r} (smoke10 | final10e)")
    return []


def snapshot(target: str, out_dir: str) -> None:
    _guard_environment()
    if os.path.abspath(out_dir).startswith(os.path.abspath(REPO)):
        _fail("the snapshot directory must be OUTSIDE the repository")
    if os.path.exists(out_dir) and os.listdir(out_dir):
        _fail(f"{out_dir} is not empty; use a fresh directory")
    os.makedirs(os.path.join(out_dir, "files"), exist_ok=True)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()
    record = {"target": target, "repo": REPO, "head": head,
              "taken_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
              "duckdb": duckdb.__version__, "python": sys.version.split()[0], "files": {}}
    missing = []
    for path in _target_files(target):
        rel = os.path.relpath(path, REPO).replace("\\", "/")
        if not os.path.exists(path):
            missing.append(rel)
            continue
        copy = os.path.join(out_dir, "files", rel.replace("/", "__"))
        entry = {"size": os.path.getsize(path), "mtime": os.path.getmtime(path)}
        if path.endswith(".json"):
            shutil.copyfile(path, copy)
            entry["kind"] = "manifest"
            entry["normalised_sha256"] = hashlib.sha256(
                json.dumps(_normalise_manifest(path), sort_keys=True).encode()).hexdigest()
        else:
            if path.endswith(".csv"):
                entry["comment_header_sha256"] = _strip_comment_header(path, copy)
            else:
                shutil.copyfile(path, copy)
            cols = tuple(sorted(_columns(copy)))
            fp = fingerprint(copy, cols)
            entry.update(kind="table", fingerprint={k: v for k, v in fp.items() if k != "per_column"},
                         unkeyed_sums=_unkeyed_sums(copy))
        entry["copy"] = os.path.basename(copy)
        record["files"][rel] = entry
        print(f"  recorded {rel}")
    record["missing"] = missing
    with open(os.path.join(out_dir, "snapshot.json"), "w", encoding="utf-8") as fh:
        json.dump(record, fh, indent=2, sort_keys=True)
    print(f"\nsnapshot {target} at HEAD {head[:7]}: {len(record['files'])} files recorded, "
          f"{len(missing)} expected but absent{': ' + ', '.join(missing) if missing else ''}")
    print(f"written: {os.path.join(out_dir, 'snapshot.json')}")


def compare(before_dir: str, after_dir: str) -> None:
    try:
        b = json.load(open(os.path.join(before_dir, "snapshot.json"), encoding="utf-8"))
        a = json.load(open(os.path.join(after_dir, "snapshot.json"), encoding="utf-8"))
    except OSError as exc:
        _fail(str(exc))
    if a["target"] != b["target"]:
        _fail(f"different targets: {b['target']} vs {a['target']}")
    print(f"target {a['target']}: BEFORE head {b['head'][:7]}  ->  AFTER head {a['head'][:7]}")
    if a["duckdb"] != b["duckdb"]:
        _fail(f"DuckDB version changed ({b['duckdb']} -> {a['duckdb']}); fingerprints are not comparable")
    problems: list[str] = []
    only_b = sorted(set(b["files"]) - set(a["files"]))
    only_a = sorted(set(a["files"]) - set(b["files"]))
    if only_b:
        problems.append(f"files only BEFORE: {only_b}")
    if only_a:
        problems.append(f"files only AFTER: {only_a}")
    for rel in sorted(set(a["files"]) & set(b["files"])):
        eb, ea = b["files"][rel], a["files"][rel]
        verdict = "IDENTICAL"
        details: list[str] = []
        if ea["mtime"] <= eb["mtime"]:
            verdict = "STALE"
            details.append("AFTER file is not newer than BEFORE: the stage did not rewrite it")
        if ea["kind"] == "manifest":
            if ea["normalised_sha256"] != eb["normalised_sha256"]:
                verdict = "DIFFERS"
                fb = _flatten(_normalise_manifest(os.path.join(before_dir, "files", eb["copy"])))
                fa = _flatten(_normalise_manifest(os.path.join(after_dir, "files", ea["copy"])))
                keys = sorted(k for k in set(fb) | set(fa) if fb.get(k) != fa.get(k))
                details.append(f"{len(keys)} manifest key(s) differ: {keys[:15]}")
        else:
            if ea.get("comment_header_sha256") != eb.get("comment_header_sha256"):
                verdict = "DIFFERS"
                details.append("the leading '#' comment header differs")
            if ea["fingerprint"] != eb["fingerprint"]:
                verdict = "DIFFERS"
                for k in ("n_rows", "n_keys", "n_columns", "columns_sha256"):
                    if ea["fingerprint"][k] != eb["fingerprint"][k]:
                        details.append(f"{k}: {eb['fingerprint'][k]} -> {ea['fingerprint'][k]}")
                moved = sorted(c for c in set(ea["unkeyed_sums"]) | set(eb["unkeyed_sums"])
                               if ea["unkeyed_sums"].get(c) != eb["unkeyed_sums"].get(c))
                details.append(f"columns whose values moved: {moved[:25]}")
                details.extend(_numeric_detail(os.path.join(before_dir, "files", eb["copy"]),
                                               os.path.join(after_dir, "files", ea["copy"]), moved))
        print(f"  {verdict:<9} {rel}")
        for d in details:
            print(f"            {d}")
        if verdict != "IDENTICAL":
            problems.append(rel)
    print()
    if problems:
        print(f"NOT EQUIVALENT: {len(problems)} problem(s)")
        sys.exit(1)
    print(f"EQUIVALENT: all {len(a['files'])} files value-identical and freshly written")
    sys.exit(0)


def _numeric_detail(before_copy: str, after_copy: str, columns: list[str]) -> list[str]:
    import numpy as np
    import pandas as pd
    read = pd.read_parquet if before_copy.endswith(".parquet") else pd.read_csv
    try:
        fb, fa = read(before_copy), read(after_copy)
    except Exception as exc:  # report, never mask
        return [f"(could not load copies for numeric detail: {type(exc).__name__}: {exc})"]
    out = []
    for c in columns:
        if c in fb and c in fa and pd.api.types.is_numeric_dtype(fb[c]) and pd.api.types.is_numeric_dtype(fa[c]):
            xb = np.sort(fb[c].to_numpy(dtype=float))
            xa = np.sort(fa[c].to_numpy(dtype=float))
            if xb.shape == xa.shape:
                both_nan = np.isnan(xb) & np.isnan(xa)
                diff = np.where(both_nan, 0.0, np.abs(xb - xa))
                out.append(f"{c}: max |sorted diff| = {np.nanmax(diff) if diff.size else 0.0:.3e}")
            else:
                out.append(f"{c}: length {xb.size} -> {xa.size}")
    return out


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "snapshot":
        snapshot(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 4 and sys.argv[1] == "compare":
        compare(sys.argv[2], sys.argv[3])
    else:
        print(__doc__)
        sys.exit(2)
