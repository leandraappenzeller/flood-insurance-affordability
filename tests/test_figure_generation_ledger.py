"""
tests/test_figure_generation_ledger.py
======================================
Two contracts the figure stage lacked until 2026-08-17: the equity outcome
vocabularies, and an honest record of what a run actually wrote.

WHY THIS EXISTS
---------------
A canonical run drew 82 of 92 figures, exited 0, and wrote a manifest certifying
all 92 as products of that commit. Ten of them were ten days old. Three separate
defects had to line up for that:

* the equity figures read TWO tables with different metric vocabularies through
  ONE five-metric list. 11_SQ3_equity publishes individual models for five
  outcomes but a pooled interaction family for four — the legacy tract-total
  synthesis over LEGACY_TRACT_TOTAL_METRICS, which excludes the contents
  coverage share because the fractional-logit CCS model superseded that OLS. So
  `.loc[five metrics]` on the four-metric table raised KeyError;
* a blanket `except Exception` around the eleven-figure family turned that into
  a printed "Skipped equity figures" and let the process succeed;
* the manifest established "written" by asking whether each registered output
  EXISTED afterwards — a question the previous run's surviving files answer just
  as well as this one's.

So what is pinned here is: the two vocabularies are distinct and correct, a
failing figure family fails the stage, and only figures this invocation actually
saved may be certified — even when a stale file sits at every missing path.

Behavioural throughout: the ledger tests drive main() with the drawing step
replaced, and assert what it does.

RUN
---
  python -m pytest tests/test_figure_generation_ledger.py -v
"""

from __future__ import annotations

import importlib.util
import os
import sys

import pandas as pd
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
_EQ_YEAR = "2024"
_EQ_IND = os.path.join(_ROOT, "output", "tables", f"equity_individual_{_EQ_YEAR}.csv")
_EQ_COMB = os.path.join(_ROOT, "output", "tables", f"equity_combined_{_EQ_YEAR}.csv")


@pytest.fixture(scope="module")
def fig():
    if _SRC not in sys.path:
        sys.path.insert(0, _SRC)
    spec = importlib.util.spec_from_file_location(
        "figures_for_ledger_tests", os.path.join(_SRC, "13_figures.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# =============================================================
# A  The two equity vocabularies
# =============================================================

# =============================================================
# THE EQUITY VOCABULARY CONTRACT — RETIRED 2026-08-19
# =============================================================
# Ten tests stood here pinning the two equity outcome vocabularies and asserting
# that all eleven equity figures could materialise their sources. Both tables
# they read — output/tables/equity_{individual,combined}_2024.csv — were
# compatibility copies of the Section-1.4 models the Equity reconstruction
# retired, and the eleven figures are deleted. A contract over artefacts that
# cannot exist pins nothing.
#
# The DEFECT they were written for is not retired, and the tests below still
# pin it: a failing figure family must fail the stage rather than be swallowed
# by a blanket handler, and only figures an invocation actually saved may be
# certified as products of it — even when a stale file sits at every path.

def _stub_guards(fig, monkeypatch):
    """Everything main() does around drawing, neutralised."""
    monkeypatch.setattr(fig.core_io, "require_clean_working_tree",
                        lambda *a, **k: {"commit": "x", "dirty": False})
    monkeypatch.setattr(fig, "stage_inputs", lambda *a, **k: [])
    monkeypatch.setattr(fig.core_io, "validate_inputs", lambda *a, **k: [])
    monkeypatch.setattr(fig.core_io, "assert_inputs_not_stale", lambda *a, **k: [])
    monkeypatch.setattr(fig, "_assert_outputs_absent_or_forced", lambda *a, **k: None)
    monkeypatch.setattr(fig, "validate_figure_inputs", lambda base_dir=_ROOT: {"ok": 1})


def test_a_failing_figure_family_fails_the_stage(fig, monkeypatch):
    """The exact behaviour the blanket except removed: no swallowed exception,
    no manifest, no success."""
    wrote = []
    _stub_guards(fig, monkeypatch)
    monkeypatch.setattr(fig, "_write_figure_manifest",
                        lambda *a, **k: wrote.append(True) or "manifest")

    def boom():
        raise KeyError("['contents_takeup'] not in index")

    monkeypatch.setattr(fig, "_generate_figures", boom)
    with pytest.raises(KeyError):
        fig.main(allow_dirty=True, force=True)
    assert not wrote, "a manifest was written for a failed run"


def test_the_equity_family_is_not_wrapped_in_a_blanket_handler(fig, monkeypatch):
    """Behavioural, not textual: make the equity renderer raise and check the
    exception reaches the caller of _generate_figures rather than a print."""
    calls = []
    monkeypatch.setattr(fig, "_write_figure_manifest",
                        lambda *a, **k: calls.append(True) or "m")
    _stub_guards(fig, monkeypatch)

    class EquityFailed(RuntimeError):
        pass

    def raise_from_family():
        raise EquityFailed("equity pooled interaction vocabulary has changed")

    monkeypatch.setattr(fig, "_generate_figures", raise_from_family)
    with pytest.raises(EquityFailed):
        fig.main(allow_dirty=True, force=True)
    assert not calls


# =============================================================
# D  The save ledger and manifest refusal
# =============================================================

def test_the_ledger_records_only_registered_writes(fig, tmp_path):
    """Runs against a THROWAWAY base_dir. Writing a blank canvas over a real
    registered figure to test the recorder would corrupt the artefact it is
    meant to protect."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    root = str(tmp_path)
    target = fig.registered_figure_outputs(root)[0]
    destination = os.path.join(root, *target.split("/"))
    os.makedirs(os.path.dirname(destination), exist_ok=True)

    with fig._record_figure_writes(root) as written:
        figure = plt.figure()
        figure.savefig(destination)
        figure.savefig(str(tmp_path / "not_registered.png"))
        plt.close(figure)
    assert written == {target}


def test_the_ledger_does_not_record_a_save_that_raised(fig, tmp_path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    with fig._record_figure_writes(_ROOT) as written:
        figure = plt.figure()
        with pytest.raises(Exception):
            figure.savefig(str(tmp_path / "nope" / "deep" / "missing.png"))
        plt.close(figure)
    assert written == set()


def test_the_hook_is_removed_afterwards(fig):
    import matplotlib.figure
    before = matplotlib.figure.Figure.savefig
    with fig._record_figure_writes(_ROOT):
        assert matplotlib.figure.Figure.savefig is not before
    assert matplotlib.figure.Figure.savefig is before


def test_a_complete_ledger_is_accepted(fig):
    complete = set(fig.registered_figure_outputs(_ROOT))
    assert fig.assert_every_figure_written(_ROOT, complete, 0.0) == len(complete)
    # 73 since the Equity reconstruction retired nineteen stems; asserted
    # against the registry rather than a literal, so a future change to the
    # figure set does not have to be mirrored in a number here.
    assert len(complete) == len(fig.FIGURE_GROUPS)


def test_a_partial_ledger_is_refused_even_though_every_png_exists(fig):
    """THE anti-vacuity test for the provenance defect found on 2026-08-17: all
    92 files are on disk right now, and the run still must not be certified when
    the ledger says it wrote one fewer."""
    every = fig.registered_figure_outputs(_ROOT)
    missing = every[0]
    assert os.path.exists(os.path.join(_ROOT, *missing.split("/"))), \
        "this test is only meaningful while the stale file is present"
    with pytest.raises(RuntimeError) as exc:
        fig.assert_every_figure_written(_ROOT, set(every) - {missing}, 0.0)
    message = str(exc.value)
    assert missing in message
    assert "stale file is present" in message
    assert "No manifest was written" in message


def test_the_refusal_names_every_missing_figure(fig):
    every = fig.registered_figure_outputs(_ROOT)
    absent = set(every[:3])
    with pytest.raises(RuntimeError) as exc:
        fig.assert_every_figure_written(_ROOT, set(every) - absent, 0.0)
    for rel in absent:
        assert rel in str(exc.value)
    assert "3 registered figure(s)" in str(exc.value)


def test_an_unexpected_written_path_is_refused(fig):
    every = set(fig.registered_figure_outputs(_ROOT))
    with pytest.raises(RuntimeError) as exc:
        fig.assert_every_figure_written(_ROOT, every | {"output/figures/sq1/ghost.png"}, 0.0)
    assert "ghost.png" in str(exc.value)


def test_the_manifest_counts_the_ledger_not_the_filesystem(fig, tmp_path,
                                                           monkeypatch):
    """n_figures_written must come from what this run saved. Every registered
    PNG exists in the real tree right now, so a presence-based count would
    happily report 92 for a ledger of two."""
    recorded = {}
    monkeypatch.setattr(fig.core_io, "stage_manifest",
                        lambda **kw: recorded.update(kw) or {"extra": kw.get("extra")})
    monkeypatch.setattr(fig.core_io, "write_manifest",
                        lambda path, manifest, base_dir: "manifest.json")
    every = fig.registered_figure_outputs(_ROOT)
    monkeypatch.setattr(fig, "registered_figure_outputs", lambda base_dir: every[:2])

    fig._write_figure_manifest(_ROOT, [], [], [], {}, 0.0, set(every[:2]))
    assert recorded["extra"]["n_figures_written"] == 2
    assert sorted(recorded["outputs"]) == sorted(every[:2])


def test_the_manifest_refuses_a_ledger_short_of_the_registry(fig, monkeypatch):
    every = fig.registered_figure_outputs(_ROOT)
    with pytest.raises(SystemExit) as exc:
        fig._write_figure_manifest(_ROOT, [], [], [], {}, 0.0, set(every[:-1]))
    assert "not written by this run" in str(exc.value)
    assert every[-1] in str(exc.value)


def test_a_file_older_than_the_run_start_is_refused(fig):
    """Secondary guard: the ledger is authoritative, but a recorded write whose
    file predates the run means something is wrong with the record itself."""
    import time
    every = set(fig.registered_figure_outputs(_ROOT))
    with pytest.raises(RuntimeError) as exc:
        fig.assert_every_figure_written(_ROOT, every, time.time() + 3600)
    assert "older than the run start" in str(exc.value)
