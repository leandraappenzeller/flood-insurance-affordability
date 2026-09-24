"""
tests/test_stage_import_from_clean_interpreter.py — the SQ3 chain starts from a fresh shell
===========================================================================================
`sq3_equity_core` resolves the run's years at IMPORT, through
`core_io.run_context().years`, which imports `config` — and `config.py` lives at the
repo ROOT, not in `src/`. `python src\\<stage>.py` puts only the script's own
directory on `sys.path`, so a stage that appends `src/` but not the root dies with
`ModuleNotFoundError: No module named 'config'` before `main()` is reached.

A stage that survives only because an earlier import happens to put the root on the
path first (`import sq2_core` appends it at import time) depends on import ORDER, one
tidy-up away from the same crash; such a chain runs only under
`set PYTHONPATH=%CD%;%CD%\\src`.

Every other stage appends the root before its imports (10_SQ2_threshold.py and
09_SQ1_national.py do so in their import preambles). This file checks that each stage
importing sq3_equity_core does too, the one way that cannot be fooled by the test
runner's own path: a SEPARATE, ISOLATED interpreter (`-I`: no PYTHONPATH, no cwd on
the path), cwd outside the repo, `sys.path[0]` set to `src/` exactly as script
execution sets it.

IMPORT, NOT START. The module is executed under a non-`__main__` name, so its
`if __name__ == "__main__":` guard keeps `main()` from running: this reads no data
and runs no stage (tests/test_figures_import_is_side_effect_free.py pins that guard).
Importing is also exactly where such a crash happens — at module level.
"""

from __future__ import annotations

import os
import subprocess
import sys

import pytest

_REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_REPO, "src")

# Every stage whose module level imports sq3_equity_core, directly or through a
# sibling library. 11d already appended the root and is kept as the control.
_STAGES = (
    "11_SQ3_equity.py",
    "11b_SQ3_robustness.py",
    "11c_SQ3_appendix_fiar_decomposition.py",
    "11d_SQ3_crs_context.py",
    "11e_SQ3_appendix_mandatory_purchase.py",
    "13b_SQ3_figures.py",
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
        cwd=str(tmp_path), env=env, capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, (
        f"{stage} cannot be imported from a clean interpreter:\n{r.stderr[-2000:]}\n"
        "Append the repo root to sys.path before the stage's imports, as every "
        "other stage does (X-018).")
