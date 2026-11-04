"""Helpers shared by several test modules.

The module holds one copy of each helper that two or more test modules
need: a stage loader, change-ledger look-ups, the empty-container
footprint test, fixture-file writers and a synthetic threshold-data
generator. Most test modules call them through thin wrappers of their own
names.

Notes
-----
Plain functions, not fixtures: pytest.ini puts tests/ on the path, so a
module imports them with `import helpers`.
"""

from __future__ import annotations

import glob
import importlib.util
import json
import os
from collections.abc import Iterable

import numpy as np

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO_ROOT, "src")


def src_file(name: str) -> str:
    """Return the path of a file under src/<folder>/ by its file name.

    Parameters
    ----------
    name : str
        File name, e.g. "09_SQ1_national.py".

    Returns
    -------
    str
        The one matching path.

    Raises
    ------
    FileNotFoundError
        If no file or more than one file has that name.
    """
    hits = glob.glob(os.path.join(SRC, "*", name))
    if len(hits) != 1:
        raise FileNotFoundError(f"{name}: {len(hits)} matches under {SRC}/*/")
    return hits[0]


def src_files() -> list[str]:
    """Return every .py file under src/<folder>/, sorted.

    Returns
    -------
    list of str
        The paths.
    """
    return sorted(glob.glob(os.path.join(SRC, "*", "*.py")))


# =============================================================
# STAGE LOADER
# =============================================================

def load_stage(filename: str, alias: str, directory: str | None = None):
    """Import a module by file path.

    Numbered src/ modules need this because their names start with a digit.

    Parameters
    ----------
    filename : str
        File name of the module, e.g. "09b_SQ1_robustness.py".
    alias : str
        Module name to import it under.
    directory : str or None, optional
        Directory that holds the file, e.g. scripts/; None finds the file
        in its src/ folder.

    Returns
    -------
    module
        The executed module.
    """
    path = src_file(filename) if directory is None else os.path.join(directory, filename)
    spec = importlib.util.spec_from_file_location(alias, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# =============================================================
# CHANGE-LEDGER HELPERS
# =============================================================

def ledger_for(ledger: Iterable, artefact: str) -> list:
    """Return every ledger entry that covers one artefact.

    Parameters
    ----------
    ledger : Iterable
        Change-ledger entries with an `artefact` attribute.
    artefact : str
        Repository-relative artefact path.

    Returns
    -------
    list
        The entries whose `artefact` equals `artefact`.
    """
    return [e for e in ledger if e.artefact == artefact]


def licensed_columns(ledger: Iterable, artefact: str) -> set[str]:
    """Return the columns that any ledger entry licenses for an artefact.

    Parameters
    ----------
    ledger : Iterable
        Change-ledger entries with `artefact` and `columns` attributes.
    artefact : str
        Repository-relative artefact path.

    Returns
    -------
    set of str
        Union of the `columns` of the matching entries.
    """
    cols: set[str] = set()
    for e in ledger_for(ledger, artefact):
        cols.update(e.columns)
    return cols


def scalar_leaves(obj: object, prefix: str = "") -> dict[str, object]:
    """Flatten a JSON tree to its scalar leaves.

    Unlike regression_compare._flatten, empty containers yield no leaf;
    the footprint test uses this as its reference.

    Parameters
    ----------
    obj : object
        JSON tree (dicts, lists and scalars).
    prefix : str, default ""
        Path prefix for the keys.

    Returns
    -------
    dict
        Slash path (list items as [i]) mapped to the scalar value.
    """
    out: dict[str, object] = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.update(scalar_leaves(v, f"{prefix}/{k}"))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out.update(scalar_leaves(v, f"{prefix}[{i}]"))
    else:
        out[prefix] = obj
    return out


def empty_container_paths(obj: object, prefix: str = "") -> list[str]:
    """Return the paths of every empty dict or list in a JSON tree.

    Parameters
    ----------
    obj : object
        JSON tree (dicts, lists and scalars).
    prefix : str, default ""
        Path prefix, in the form `scalar_leaves` uses.

    Returns
    -------
    list of str
        One path per empty container.
    """
    out: list[str] = []
    if isinstance(obj, dict):
        if not obj:
            out.append(prefix)
        for k, v in obj.items():
            out += empty_container_paths(v, f"{prefix}/{k}")
    elif isinstance(obj, list):
        if not obj:
            out.append(prefix)
        for i, v in enumerate(obj):
            out += empty_container_paths(v, f"{prefix}[{i}]")
    return out


# =============================================================
# PRODUCER-MANIFEST FIXTURE WRITERS
# =============================================================

def write_manifest_json(path: str, script: str, pairs, extra=None) -> None:
    """Write a minimal producer manifest: the script and its input digests.

    Parameters
    ----------
    path : str
        Manifest path; its directory is created.
    script : str
        Value of the "script" key.
    pairs : iterable of tuple of str
        (path, sha256) pairs for the "inputs" list.
    extra : dict or None, optional
        Further top-level keys merged into the manifest.
    """
    os.makedirs(os.path.dirname(path), exist_ok=True)
    body = {"script": script, "inputs": [{"path": p, "sha256": d} for p, d in pairs]}
    body.update(extra or {})
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(body, fh)


def touch(path: str, payload: bytes = b"x") -> None:
    """Write bytes to a file, creating its directory.

    Parameters
    ----------
    path : str
        File path.
    payload : bytes, default b"x"
        Content to write.
    """
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(payload)


# =============================================================
# CENSUS RELATIONSHIP FILE FIXTURE
# =============================================================

def write_crosswalk(tmp_path, header: str, rows) -> str:
    """Write a Census relationship-file fixture as tab20_fixture.txt.

    Parameters
    ----------
    tmp_path : pathlib.Path
        Directory to write into (pytest's tmp_path).
    header : str
        Header line.
    rows : iterable of sequence
        Data rows; each is written pipe-joined.

    Returns
    -------
    str
        Path of the written file.
    """
    lines = [header] + ["|".join(str(v) for v in r) for r in rows]
    p = tmp_path / "tab20_fixture.txt"
    p.write_text("\n".join(lines), encoding="utf-8")
    return str(p)


# =============================================================
# SYNTHETIC THRESHOLD DATA
# =============================================================

def make_synthetic_threshold_data(
    n: int = 3000, gamma_true: float = 0.012, beta1: float = 0.3, beta2: float = 4.0,
    alpha1: float = 0.0, alpha2: float = 0.0, noise_sd: float = 0.0015,
    n_clusters: int = 50, seed: int = 7,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Generate threshold-regression data with a known threshold.

    Parameters
    ----------
    n : int, default 3000
        Number of observations.
    gamma_true : float, default 0.012
        Threshold on q; regime 1 is q <= gamma_true.
    beta1 : float, default 0.3
        Slope on q in regime 1.
    beta2 : float, default 4.0
        Slope on q in regime 2.
    alpha1 : float, default 0.0
        Intercept in regime 1.
    alpha2 : float, default 0.0
        Intercept in regime 2.
    noise_sd : float, default 0.0015
        Standard deviation of the normal noise on y.
    n_clusters : int, default 50
        Number of cluster ids, assigned round-robin.
    seed : int, default 7
        Seed of the random generator.

    Returns
    -------
    y : numpy.ndarray
        Outcome.
    q : numpy.ndarray
        Threshold variable, uniform on [0.001, 0.03].
    X : numpy.ndarray
        Covariate matrix with zero columns.
    w : numpy.ndarray
        Unit weights.
    cluster_ids : numpy.ndarray
        County-like cluster labels, so bootstrap resampling has structure.
    """
    rng = np.random.default_rng(seed)
    q = rng.uniform(0.001, 0.03, n)
    d = (q <= gamma_true).astype(float)
    y = d * (alpha1 + beta1 * q) + (1 - d) * (alpha2 + beta2 * q) + rng.normal(0, noise_sd, n)
    X = np.empty((n, 0))
    w = np.ones(n)
    cluster_ids = np.array([f"c{i % n_clusters:03d}" for i in range(n)])
    return y, q, X, w, cluster_ids


# =============================================================
# EMPTY-CONTAINER FOOTPRINT
# =============================================================

def empty_container_footprint_class(artefacts: Iterable[str], repo_root: str = REPO_ROOT):
    """Build the TestEmptyContainersAreLeaves class for pinned manifests.

    test_sq1_regression and test_sq2_regression bind the result under that
    name with their own pinned JSON manifests, so pytest collects it there.

    Parameters
    ----------
    artefacts : Iterable of str
        Repository-relative paths of the pinned JSON manifests.
    repo_root : str, default REPO_ROOT
        Root that the artefact paths are relative to.

    Returns
    -------
    type
        The test class, parametrized over `artefacts`.
    """
    import pytest

    from regression_compare import _flatten

    class TestEmptyContainersAreLeaves:
        """Footprint of the empty-container rule on the pinned manifests.

        The rule's behaviour on synthetic manifests is tested in
        tests/test_regression_compare.py.
        """

        @pytest.mark.parametrize("artefact", list(artefacts))
        def test_a_pinned_manifest_gains_exactly_its_empty_containers(self, artefact):
            """Check that only the empty containers are added as leaves.

            Every scalar leaf keeps its value, and the only other leaves are
            the empty containers themselves.
            """
            path = os.path.join(repo_root, artefact)
            if not os.path.exists(path):
                pytest.skip("covered by test_artefact_present")
            with open(path, encoding="utf-8") as fh:
                manifest = json.load(fh)
            flat = _flatten(manifest)
            scalars = scalar_leaves(manifest)
            empties = empty_container_paths(manifest)
            assert set(flat) == set(scalars) | set(empties)
            assert all(flat[k] is scalars[k] or flat[k] == scalars[k] for k in scalars)
            assert all(flat[p] in ({}, []) for p in empties)

    return TestEmptyContainersAreLeaves
