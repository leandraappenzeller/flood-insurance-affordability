"""Tests that the SQ3 stage imports and starts from a clean interpreter.

`config.py` lives at the repository root, not in `src/`, and
`python src\\<stage>.py` puts only the script's directory on `sys.path`.
A stage that reads `config` but appends only `src/` dies with "No module
named 'config'"; one that works only because an earlier import put the
root on the path depends on import order. The tests run 11_SQ3_equity.py
in a separate, isolated interpreter (`-I`: no PYTHONPATH, no cwd on the
path) with `sys.path[0]` set to `src/`, as script execution sets it.

Notes
-----
The module is executed under a name other than `__main__`, so `main()`
does not run: the tests read no data and run no stage. They start Python
subprocesses and are skipped without a personal config.py.
"""

from __future__ import annotations

import os
import subprocess
import sys

import pytest

# Every test here starts a pipeline stage (pytest.ini: runs_stage).
pytestmark = pytest.mark.runs_stage

_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_REPO, "src")

# The SQ3 stage.
_STAGES = (
    "11_SQ3_equity.py",
)

# Runs in the child. Mirrors `python src\<stage>.py`: sys.path[0] is the script's
# directory and nothing else of the repo is on the path.
_PROBE = r"""
import importlib.util, os, sys
path = sys.argv[1]
sys.path.insert(0, os.path.dirname(path))
spec = importlib.util.spec_from_file_location("_clean_interpreter_probe", path)
spec.loader.exec_module(importlib.util.module_from_spec(spec))
"""


@pytest.mark.skipif(not os.path.exists(os.path.join(_REPO, "config.py")),
                    reason="no personal config.py in this checkout: the stages "
                           "legitimately cannot import, which is not X-018")
@pytest.mark.parametrize("stage", _STAGES)
def test_stage_imports_without_pythonpath_help(stage: str, tmp_path) -> None:
    env = {k: v for k, v in os.environ.items()
           if k not in ("PYTHONPATH", "FIA_PAIR", "FIA_UNIVERSE")}
    r = subprocess.run(
        [sys.executable, "-I", "-c", _PROBE, os.path.join(_SRC, stage)],
        cwd=str(tmp_path), env=env, capture_output=True, text=True, timeout=300, check=False)
    assert r.returncode == 0, (
        f"{stage} cannot be imported from a clean interpreter:\n{r.stderr[-2000:]}\n"
        "Append the repo root to sys.path before the stage's imports, as every "
        "other stage does (X-018).")


# Runs in the child with the repo root as cwd, as `python src\11_SQ3_equity.py`
# is run: sys.path[0] is src/ and nothing else of the repo is on the path. It
# stops after stage_inputs: main() is never called, so no stage executes here.
_STAGE_INPUTS_PROBE = r"""
import importlib.util, os, sys
path = sys.argv[1]
sys.path.insert(0, os.path.dirname(path))
spec = importlib.util.spec_from_file_location("_stage_inputs_probe", path)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
inputs = mod.stage_inputs(mod.BASE_DIR, mod.RUN_ROOT)
print("STAGE_INPUTS_OK", len(inputs))
"""


@pytest.mark.skipif(not os.path.exists(os.path.join(_REPO, "config.py")),
                    reason="no personal config.py in this checkout: the stages "
                           "legitimately cannot import, which is not X-018")
def test_11_gets_past_stage_inputs_from_the_repo_root() -> None:
    """11 gets past stage_inputs when started from the repository root.

    11's lazy run_years() reads config inside stage_inputs, so a start with
    only src/ on the path could fail there although the import succeeded.
    """
    env = {k: v for k, v in os.environ.items()
           if k not in ("PYTHONPATH", "FIA_PAIR", "FIA_UNIVERSE")}
    r = subprocess.run(
        [sys.executable, "-I", "-c", _STAGE_INPUTS_PROBE,
         os.path.join(_SRC, "11_SQ3_equity.py")],
        cwd=_REPO, env=env, capture_output=True, text=True, timeout=300, check=False)
    assert r.returncode == 0 and "STAGE_INPUTS_OK" in r.stdout, (
        f"11_SQ3_equity.py did not get past stage_inputs:\n{r.stderr[-2000:]}")
