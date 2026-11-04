"""Check that the baseline capture scripts start from a clean interpreter.

Both run directly (python tests/capture_sq1_baseline.py), not under pytest,
so pytest.ini's pythonpath does not reach them. After the src/ restructure
(fc692f2) both still looked for core_io in src/ and failed at import; this
test runs their module code without PYTHONPATH and without main().
"""

from __future__ import annotations

import os
import subprocess
import sys

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.mark.parametrize("script", ["capture_sq1_baseline.py", "capture_sq2_baseline.py"])
def test_the_capture_script_imports_without_pytest_paths(script: str) -> None:
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    path = os.path.join(REPO_ROOT, "tests", script)
    code = f"import runpy; runpy.run_path({path!r}, run_name='capture_import_check')"
    out = subprocess.run([sys.executable, "-c", code], cwd=REPO_ROOT, env=env,
                         capture_output=True, text=True, timeout=120, check=False)
    assert out.returncode == 0, out.stderr[-2000:]
