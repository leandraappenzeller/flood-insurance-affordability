"""test_hansen_replication.py - the Hansen (2000) Section 5 replication

COVERS    10_SQ2_threshold._null_design; core_io.load_sibling;
          sq2_build_durlauf_johnson; sq2_validate_hansen
PINS      source text read by the tests (text pins)
FIXTURES  hv, tr, design, split1, vtable, written
DATA      synthetic only
REGISTER  D4

WHAT THIS PROVES. That `src/10_SQ2_threshold.py`'s threshold machinery reproduces
results Bruce Hansen published in 2000, on his own Durlauf-Johnson data: the
threshold estimate, the sample split it induces, the confidence interval his LR
inversion implies, and the critical value that inversion uses. These are external
truths, not a second implementation of the same idea, so a regression here means
the estimator has genuinely broken rather than merely changed.

WHAT THIS DELIBERATELY DOES NOT PROVE.

  * P-VALUE MAGNITUDES. The bootstrap p-values are Monte-Carlo quantities and
    carry two declared divergences (the +1 estimator against Hansen's raw
    proportion, and residuals drawn from the null model). Only the DECISION at
    alpha = 0.10 is asserted, and only for the two blocks that are reachable.
  * THE LR INTERVAL UNDER THE PROJECT'S OWN eta^2. Hansen's published interval
    uses his nonpar=2 Epanechnikov kernel; this project uses a quadratic
    polynomial, a declared class-(b) divergence. The interval is therefore pinned
    against HIS eta^2, computed by the runner. That is the honest pin: it holds
    the LR machinery to Hansen's answer while leaving the nuisance-scale
    estimator free, which is exactly where the two are known to differ.
  * ANYTHING ABOUT THE LITERACY THRESHOLD. Hansen thresholds on literacy while
    keeping a five-column x; this estimator's _null_design is [1, q, X], so the
    threshold variable is always a regressor and his literacy model cannot be
    expressed. Those targets are unreachable, not merely untested.

The design and tolerances were fixed in `docs/decisions_sq2.md` before any of
these numbers were computed.

This test WRITES NOTHING. It calls the runner's block functions directly rather
than its main(), so the repository's no-writes guard stays green.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

_SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

_REF_CSV = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "data", "reference", "dur_john_python.csv")

# Bootstrap draws for the two decision assertions. 1000 is the declared final
# value, and it is used here rather than a cheaper number because the split-1
# p-value sits near 0.08 and alpha is 0.10: at a smaller draw count the DECISION
# itself becomes a coin flip and the test would flake for no good reason. Two
# existence runs at this size cost a few seconds, which keeps the suite tolerable
# without a `slow` marker.
N_BOOT_TEST: int = 1000
SEED: int = 42

pytestmark = pytest.mark.skipif(
    not os.path.exists(_REF_CSV),
    reason=("data/reference/dur_john_python.csv is absent -- build it with "
            "`python src/sq2_build_durlauf_johnson.py` (it is rebuilt from the tracked "
            "hansen/dur_john.dat and anchored to Hansen's published n = 96)."))


@pytest.fixture(scope="module")
def hv():
    """The replication runner. It has no digit prefix precisely so this import
    needs no importlib shim."""
    import sq2_validate_hansen
    return sq2_validate_hansen


@pytest.fixture(scope="module")
def tr(hv):
    """10_SQ2_threshold.py, loaded once for the module."""
    import core_io
    return core_io.load_sibling("10_SQ2_threshold.py", "_threshold_for_hansen_test")


@pytest.fixture(scope="module")
def design(hv):
    """Hansen's Section-5 design on the reference sample."""
    return hv.hansen_design(hv.load_reference(hv.BASE_DIR))


@pytest.fixture(scope="module")
def split1(hv, tr, design):
    """Split-1 estimation block: deterministic, so computed once."""
    rows, tau = hv.block_estimation_split1(tr, design)
    return {r["target"]: r for r in rows}, tau


# =============================================================
# The sample itself — Hansen's published n, and the anchors under it
# =============================================================

class TestReferenceSample:
    def test_sample_is_hansens_published_n(self, hv):
        df = hv.load_reference(hv.BASE_DIR)
        assert len(df) == hv.HANSEN_N == 96

    def test_threshold_neighbours_are_adjacent_unique_values(self, design):
        # The anchor the EXACT gamma-hat tolerance rests on: 863 is a real,
        # isolated grid value, so landing on it is not a rounding accident.
        u = np.unique(design["q_level"])
        i = int(np.flatnonzero(u == 863.0)[0])
        assert (u[i - 1], u[i], u[i + 1]) == (846.0, 863.0, 879.0)

    def test_no_grid_cap_binds(self, tr, design):
        """Since D4 the point estimator searches every admissible observed value
        (GRID_MAX_POINTS is None), so nothing can truncate Hansen's candidate set
        here. Kept as an assertion rather than deleted: if a cap is ever
        reintroduced, this replication must be the first thing to notice."""
        assert (tr.GRID_MAX_POINTS is None
                or len(np.unique(design["q_model"])) < tr.GRID_MAX_POINTS)


# =============================================================
# The EXACT quantities — no legitimate divergence source exists for these
# =============================================================

class TestExactTargets:
    def test_gamma_hat_split_1_is_863(self, split1):
        rows, _ = split1
        r = rows["gamma-hat, split 1 (GDP1960)"]
        assert r["realised"] == 863.0
        assert r["verdict"] == "pass"

    def test_regime_counts_are_18_and_78(self, split1):
        rows, _ = split1
        assert rows["regime counts, split 1"]["realised"] == "18 / 78"

    def test_split_2_subsample_is_78_countries(self, design, split1):
        # growth.R: indx <- (q > qhat1), strictly above the first threshold.
        _, tau = split1
        assert int((design["q_model"] > tau).sum()) == 78

    def test_lr_interval_under_hansens_eta2_is_594_to_1794(self, split1):
        rows, _ = split1
        r = rows["95% LR interval, split 1 [Hansen nonpar=2 kernel eta^2]"]
        assert r["realised"] == "[594.0, 1794.0]"
        assert r["verdict"] == "pass"

    def test_forty_countries_inside_that_interval(self, split1):
        rows, _ = split1
        r = rows["countries inside CI, split 1 [Hansen nonpar=2 kernel eta^2]"]
        assert r["realised"] == 40

    def test_critical_value_is_hansens_735(self, tr):
        assert tr.LR_CRITICAL_VALUE == pytest.approx(7.35, abs=5e-3)
        assert tr.LR_CRITICAL_VALUE == pytest.approx(
            -2.0 * np.log(1.0 - np.sqrt(0.95)), rel=0, abs=1e-12)


# =============================================================
# The qualitative decisions — magnitudes are NOT asserted
# =============================================================

class TestExistenceDecisions:
    """Only the alpha = 0.10 decision, and only for the two reachable blocks.

    Hansen reports four existence tests; two threshold on literacy and cannot be
    expressed by this estimator (see the module docstring), so two decisions are
    unreachable rather than untested."""

    def test_split_1_output_rejects_at_ten_percent(self, hv, tr, design):
        n = len(design["y"])
        rows = hv.block_existence(tr, design, "split 1, GDP1960", np.arange(n),
                                  N_BOOT_TEST, hv.T_P_SPLIT1_OUTPUT)
        p = rows[0]["realised"][str(SEED)]
        assert p < hv.T_ALPHA, f"p_robust_iid = {p} should reject at alpha = {hv.T_ALPHA}"
        assert (p < hv.T_ALPHA) == (hv.T_P_SPLIT1_OUTPUT < hv.T_ALPHA)

    def test_split_2_output_does_not_reject_at_ten_percent(self, hv, tr, design, split1):
        _, tau = split1
        sub = np.flatnonzero(design["q_model"] > tau)
        rows = hv.block_existence(tr, design, "split 2, output", sub,
                                  N_BOOT_TEST, hv.T_P_SPLIT2_OUTPUT)
        p = rows[0]["realised"][str(SEED)]
        assert p > hv.T_ALPHA, f"p_robust_iid = {p} should NOT reject at alpha = {hv.T_ALPHA}"
        assert (p < hv.T_ALPHA) == (hv.T_P_SPLIT2_OUTPUT < hv.T_ALPHA)


# =============================================================
# The declared divergence stays declared
# =============================================================

class TestDeclaredDivergence:
    def test_project_eta2_differs_from_hansens_and_is_labelled_class_b(self, split1):
        # Not a bug and not a pass: the pre-declared class-(b) divergence. If this
        # ever starts matching, the tolerances entry needs updating rather than
        # this test being deleted.
        rows, _ = split1
        r = rows["95% LR interval, split 1 [project quadratic eta^2]"]
        assert r["attribution"] == "b"
        assert r["realised"] != "[594.0, 1794.0]"

    def test_gamma_hat_is_untouched_by_the_eta2_choice(self, split1):
        # The declared divergence says eta^2 affects the CI width and the robust
        # p-values but NOT gamma-hat. That is the part worth pinning.
        rows, _ = split1
        assert rows["gamma-hat, split 1 (GDP1960)"]["realised"] == 863.0


# =============================================================
# The unreachable targets stay visible
# =============================================================

class TestBlockedTargetsAreRecorded:
    def test_literacy_targets_are_reported_as_blocked(self, hv):
        rows = hv.block_blocked("reason")
        assert len(rows) == 5
        assert all(r["attribution"] == "blocked" for r in rows)
        assert all(r["verdict"] == "BLOCKED" for r in rows)

    def test_null_design_puts_the_threshold_variable_in_the_regression(self, tr):
        # The structural fact that makes Hansen's literacy model unreachable,
        # pinned so a future change to _null_design is noticed here.
        q = np.array([1.0, 2.0, 3.0])
        X = np.array([[10.0], [20.0], [30.0]])
        Z = tr._null_design(q, X)
        assert Z.shape == (3, 3)
        assert np.allclose(Z[:, 1], q)      # column 1 IS the threshold variable


# =============================================================
# The validation artefact (author decision, 2026-08-24)
# =============================================================
# `--emit validation` reshapes the SAME estimation into target / ours / diff /
# verdict form. The risk it carries is not arithmetic but LABELLING: a table
# whose verdict column disagreed with the pins above would look like a passing
# validation while asserting something else. Every test here therefore compares
# the artefact's own rows against the same numbers the classes above pin.

@pytest.fixture(scope="module")
def vtable(hv, tr, design):
    """The validation table, built once at the declared B."""
    return hv.build_validation_table(tr, design, hv.FINAL_N_BOOT)


def _vt_row(vt, target, variant="(none)"):
    m = vt[(vt["target"] == target) & (vt["eta_variant"] == variant)]
    assert len(m) == 1, (target, variant, len(m))
    return m.iloc[0]


class TestValidationTablePins:
    """The artefact reproduces the pins above, per variant."""

    def test_gamma_hat_row_is_863_and_passes(self, vtable):
        r = _vt_row(vtable, "gamma_hat, split 1 (GDP1960 level)")
        assert r["ours"] == 863.0 and r["target_value"] == 863.0
        assert r["diff"] == 0.0
        assert r["tolerance"] == "exact" and r["verdict"] == "pass"

    def test_regime_split_rows_are_18_and_78(self, vtable):
        lo = _vt_row(vtable, "regime count below gamma_hat")
        hi = _vt_row(vtable, "regime count above gamma_hat")
        assert (lo["ours"], hi["ours"]) == (18, 78)
        assert (lo["verdict"], hi["verdict"]) == ("pass", "pass")

    def test_kernel_variant_reproduces_the_published_interval(self, vtable):
        v = "kernel (nonpar=2)"
        assert _vt_row(vtable, "95% LR interval low, split 1", v)["ours"] == 594.0
        assert _vt_row(vtable, "95% LR interval high, split 1", v)["ours"] == 1794.0
        assert _vt_row(vtable, "countries inside 95% LR interval", v)["ours"] == 40
        for t in ("95% LR interval low, split 1", "95% LR interval high, split 1",
                  "countries inside 95% LR interval"):
            assert _vt_row(vtable, t, v)["verdict"] == "pass", t
            assert _vt_row(vtable, t, v)["diff"] == 0, t

    def test_quadratic_variant_is_labelled_a_declared_divergence(self, vtable):
        """Not "FINDING": the divergence is declared, and it is declared because
        the OTHER variant reproduces the target -- which the emitter reads off
        the run rather than hard-coding."""
        v = "quadratic (nonpar=1)"
        for t in ("95% LR interval low, split 1", "95% LR interval high, split 1",
                  "countries inside 95% LR interval"):
            r = _vt_row(vtable, t, v)
            assert r["verdict"] == "divergence (declared)", t
            assert r["diff"] != 0, t

    def test_gamma_hat_and_split_do_not_depend_on_the_eta_variant(self, vtable):
        """They are emitted once, with no variant. Emitting them per variant
        would double-count them in any tally."""
        for t in ("gamma_hat, split 1 (GDP1960 level)",
                  "regime count below gamma_hat", "regime count above gamma_hat"):
            assert set(vtable[vtable["target"] == t]["eta_variant"]) == {"(none)"}


class TestValidationTolerances:
    def test_every_fixed_target_passes_in_at_least_one_variant(self, vtable):
        """The brief's stop condition, as a test: a target failing in BOTH
        variants would have to be reported, not tuned away."""
        for t in ("95% LR interval low, split 1", "95% LR interval high, split 1",
                  "countries inside 95% LR interval"):
            assert (vtable[vtable["target"] == t]["verdict"] == "pass").any(), t

    def test_existence_p_split_1_is_within_the_fixed_band(self, vtable, hv):
        rows = vtable[vtable["target"].str.startswith("existence p (split 1, output)")]
        assert len(rows) == len(hv.SEEDS)
        assert (rows["tolerance"] == hv.TOL_BAND).all()
        for _, r in rows.iterrows():
            assert abs(float(r["ours"]) - hv.T_P_SPLIT1_OUTPUT) <= hv.EXISTENCE_BAND
            assert r["verdict"] == "pass"

    def test_split_2_band_is_marked_as_not_author_fixed(self, vtable):
        """It was fixed for the 0.088 target only. A row that missed it must not
        read as a failure against a declared tolerance."""
        rows = vtable[vtable["target"].str.startswith("existence p (split 2, output)")]
        assert len(rows) > 0
        assert rows["tolerance"].str.contains("NOT author-fixed").all()
        for _, r in rows.iterrows():
            assert r["verdict"] in ("pass", "outside band (band not author-fixed)")
            assert "MC s.e." in r["note"]

    def test_the_declared_band_is_the_one_the_brief_fixed(self, hv):
        assert hv.EXISTENCE_BAND == 0.02
        assert hv.TOL_EXACT == "exact"


class TestValidationProvenanceAndScope:
    def test_only_gamma_hat_is_sourced_inside_the_repository(self, vtable, hv):
        """863 is printed by hansen/growth.R itself; every other target is
        author-confirmed and still to be page-verified. The artefact says so per
        row, not in a docstring."""
        g = _vt_row(vtable, "gamma_hat, split 1 (GDP1960 level)")
        assert g["target_provenance"] == hv.PROV_IN_REPO
        others = vtable[vtable["target"] != "gamma_hat, split 1 (GDP1960 level)"]
        assert (others["target_provenance"] == hv.PROV_AUTHOR).all()
        assert "page-verified" in hv.PROV_AUTHOR

    def test_growth_r_contains_863(self, hv):
        """The one in-repo provenance claim, checked against the file."""
        path = os.path.join(hv.BASE_DIR, "hansen", "growth.R")
        if not os.path.exists(path):
            pytest.skip("hansen/growth.R absent")
        assert "863" in Path(path).read_text(encoding="utf-8", errors="replace")

    def test_literacy_targets_stay_blocked_in_the_artefact(self, vtable):
        blocked = vtable[vtable["verdict"] == "blocked"]
        assert len(blocked) == 5
        assert (blocked["ours"] == "not run").all()

    def test_the_validation_emitter_cannot_touch_the_legacy_artefact(self, hv):
        """Two emitters, two directories. Neither path is a prefix of the other,
        so neither can overwrite the other's file."""
        legacy = hv.OUT_DIR.replace(os.sep, "/")
        new = hv.VALIDATION_OUT_DIR.replace(os.sep, "/")
        assert legacy != new
        assert not new.startswith(legacy + "/")
        assert not legacy.startswith(new + "/")
        assert hv.VALIDATION_CSV != hv.OUT_CSV


@pytest.fixture(scope="module")
def written(hv):
    """The artefact as it sits on disk, or a skip when it has not been emitted."""
    path = os.path.join(hv.BASE_DIR, hv.VALIDATION_OUT_DIR, hv.VALIDATION_CSV)
    if not os.path.exists(path):
        pytest.skip("hansen_validation.csv absent; run "
                    "src/sq2_validate_hansen.py --emit validation")
    return pd.read_csv(path, comment="#", float_precision="round_trip")


class TestValidationArtefactOnDisk:
    """If the artefact has been written, it must agree with a fresh build."""

    def test_the_written_table_carries_the_same_verdicts(self, written, vtable):
        key = ["target", "eta_variant"]
        got = written.set_index(key)["verdict"].to_dict()
        want = vtable.set_index(key)["verdict"].to_dict()
        assert got == want

    def test_the_header_states_the_provenance_split(self, hv):
        path = os.path.join(hv.BASE_DIR, hv.VALIDATION_OUT_DIR, hv.VALIDATION_CSV)
        if not os.path.exists(path):
            pytest.skip("hansen_validation.csv absent")
        head = Path(path).read_text(encoding="utf-8")[:6000]
        assert "PAGE-VERIFIED" in head
        assert "863" in head
        assert "not held in this repository" in head

    def test_the_manifest_declares_the_artefact(self, hv):
        path = os.path.join(hv.BASE_DIR, hv.VALIDATION_OUT_DIR, hv.VALIDATION_MANIFEST)
        if not os.path.exists(path):
            pytest.skip("hansen_validation_manifest.json absent")
        man = json.loads(Path(path).read_text(encoding="utf-8"))
        rel = (hv.VALIDATION_OUT_DIR.replace(os.sep, "/") + "/" + hv.VALIDATION_CSV)
        assert man["outputs"] == [rel]
        assert man["n_boot"] == hv.FINAL_N_BOOT
        assert man["seeds"] == list(hv.SEEDS)
        assert man["tolerances"]["existence_p"] == hv.TOL_BAND
