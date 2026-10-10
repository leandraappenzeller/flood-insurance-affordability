"""helpers.py - helpers shared by several test modules

COVERS    -
PINS      -
FIXTURES  -
DATA      -
REGISTER  D3.5; CL-4.12 (F-123); D4.4

One copy of each helper that two or more test modules used to define
identically (D3.5, author's WEITER of 2026-10-05). The modules keep their own
names for them as thin wrappers, so no test body changed. Plain functions, not
fixtures: pytest.ini puts tests/ on the path, so a module imports them with
`import helpers`.

  load_stage                 a numbered src/ stage by file name
                             (09b_upstream_alignment, ct_geography,
                             sq1_appendix, stage07_repair, vintage_topology)
  ledger_for,                the change-ledger look-ups of
  licensed_columns           test_sq1_regression and test_sq2_regression,
                             over the ledger the caller passes
  scalar_leaves,             the two reference walks of the empty-container
  empty_container_paths      footprint tests in the same two modules
  empty_container_footprint_class
                             those tests themselves, one class (D4.4)
  write_crosswalk            the Census relationship file fixture of
                             stage07_repair and vintage_topology
  make_synthetic_threshold_data
                             the known-threshold generator of test_threshold
                             and test_threshold_h3
  write_manifest_json,       the producer-manifest and file writers of
  touch                      test_sq1_appendix and test_sq1_core (CL-4.12,
                             F-123)
"""

from __future__ import annotations

import importlib.util
import json
import os
from collections.abc import Iterable

import numpy as np

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO_ROOT, "src")


# =============================================================
# STAGE LOADER
# =============================================================

def load_stage(filename: str, alias: str, directory: str = SRC):
    """Import a numbered src/ module by path (its name starts with a digit), or a
    module of another *directory* (scripts/)."""
    spec = importlib.util.spec_from_file_location(alias, os.path.join(directory, filename))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# =============================================================
# CHANGE-LEDGER HELPERS
# =============================================================

def ledger_for(ledger: Iterable, artefact: str) -> list:
    """Every entry of *ledger* covering *artefact*."""
    return [e for e in ledger if e.artefact == artefact]


def licensed_columns(ledger: Iterable, artefact: str) -> set[str]:
    """The union of columns any entry of *ledger* licenses for *artefact*."""
    cols: set[str] = set()
    for e in ledger_for(ledger, artefact):
        cols.update(e.columns)
    return cols


def scalar_leaves(obj: object, prefix: str = "") -> dict[str, object]:
    """The scalar leaves only, without the empty-container rule: the reference the
    footprint test measures _flatten against."""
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
    """The paths of every empty dict or list inside *obj*."""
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
    """A minimal producer manifest at *path*: the script and its input digests."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    body = {"script": script, "inputs": [{"path": p, "sha256": d} for p, d in pairs]}
    body.update(extra or {})
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(body, fh)


def touch(path: str, payload: bytes = b"x") -> None:
    """Write *payload* to *path*, creating its directory."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(payload)


# =============================================================
# CENSUS RELATIONSHIP FILE FIXTURE
# =============================================================

def write_crosswalk(tmp_path, header: str, rows) -> str:
    """Write *header* and pipe-joined *rows* as tab20_fixture.txt; its path."""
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
    """Synthetic (y, q, X, w, cluster_ids) with a KNOWN threshold gamma_true
    and known beta1 < beta2. Cluster ids are county-like blocks so bootstrap
    resampling has structure."""
    rng = np.random.default_rng(seed)
    q = rng.uniform(0.001, 0.03, n)
    d = (q <= gamma_true).astype(float)
    y = d * (alpha1 + beta1 * q) + (1 - d) * (alpha2 + beta2 * q) + rng.normal(0, noise_sd, n)
    X = np.empty((n, 0))
    w = np.ones(n)
    cluster_ids = np.array([f"c{i % n_clusters:03d}" for i in range(n)])
    return y, q, X, w, cluster_ids


# =============================================================
# EMPTY-CONTAINER FOOTPRINT (D4.4)
# =============================================================

def empty_container_footprint_class(artefacts: Iterable[str], repo_root: str = REPO_ROOT):
    """The TestEmptyContainersAreLeaves class of test_sq1_regression and
    test_sq2_regression, which carried two identical copies (D4.4). A module
    binds the result under that name with ITS pinned JSON manifests, so pytest
    collects it there with the same ids as before."""
    import pytest

    from regression_compare import _flatten

    class TestEmptyContainersAreLeaves:
        """The footprint of the empty-container rule on this module's pinned
        manifests: every scalar leaf of a pinned manifest is still there with its
        value, and the only other leaves are the empty containers themselves. The
        rule's behaviour on synthetic manifests is held in
        tests/test_regression_compare.py."""

        @pytest.mark.parametrize("artefact", list(artefacts))
        def test_a_pinned_manifest_gains_exactly_its_empty_containers(self, artefact):
            """The footprint of the rule on the real manifests: every scalar leaf is
            still there with its value, and the only other leaves are the empty
            containers themselves."""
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
