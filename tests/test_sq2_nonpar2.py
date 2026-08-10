"""
TEST_SQ2_NONPAR2.PY — Hansen's distributed nonpar=2 kernel nuisance scale
=========================================================================
WHAT IS UNDER TEST

`10_SQ2_threshold.hansen_kernel_eta_hat_sq()` — a literal translation of the
`nonpar==2` branch of the vendored `hansen/thr_est.R` (L193-207) — the DEFAULT his
distributed code ships with, and a DIAGNOSTIC/REPRODUCTION here. Under D8
(2026-08-10) the PRIMARY Stage-2b nuisance scale is his nonpar=1 quadratic,
because this kernel's plug-in bandwidth degenerates on all three thesis
outcomes. That promotion is pinned by tests/test_sq2_method_lock.py; this file
pins that the kernel itself is reproduced faithfully and never repaired.

R IS NOT INSTALLED IN THIS ENVIRONMENT, AND THAT IS STATED RATHER THAN WORKED AROUND
-------------------------------------------------------------------------------------
`which R` / `which Rscript` find nothing, so no R process produced any number
here. This file therefore does NOT claim "Python == R output from a run". It
establishes the correspondence three other ways, each of which is honest about
what it does and does not prove:

  1. LINE-BY-LINE RE-TRANSCRIPTION. `_r_literal_eta2()` below is a SECOND,
     deliberately naive transcription of the same R block — written from the
     vendored file with Python loops instead of vectorised numpy, so that a
     shared vectorisation mistake cannot hide in both. The production function
     must agree with it to 1e-12. This proves the production code computes the
     transcription; it does NOT prove the transcription reads R correctly, which
     is what (2) is for.

  2. THE DURLAUF-JOHNSON EXTERNAL ORACLE. Hansen (2000) Section 5 PUBLISHES the
     result of running this exact code: a 95% LR interval of [594, 1794] with 40
     countries inside it. `sq2_validate_hansen.py` already reproduces both from
     the vendored `dur_john.dat` through the nonpar=2 path (rows 6-7 of
     output/tables/validation/hansen_replication.csv). That is a published
     oracle, not a self-comparison, and it is the strongest available evidence
     that the transcription is faithful. The test here asserts the artefact
     records those two targets as passing.

  3. THE STRUCTURAL INVARIANTS of the R block: pilot bandwidth exactly
     2.344*sd(q)/n^0.2, Epanechnikov support |u|<=1, sige with the n-3 divisor,
     R's 1-based m1[3]/m1[2] mapped to Python's m1[2]/m1[1].

WHAT ELSE THIS FILE PINS
------------------------
  * the SCALE DIAGNOSTIC (ratio vs percentage-point q) — a measurement of the
    distributed formula's behaviour, NOT a correction of it;
  * that there is NO fallback in either direction between the two options;
  * that the degeneracy check reports and never repairs.

RUN
---
  python -m pytest tests/test_sq2_nonpar2.py -v
"""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import sys

import numpy as np
import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
sys.path.insert(0, _ROOT)
sys.path.insert(0, _SRC)

_spec = importlib.util.spec_from_file_location(
    "_sq2_thr_nonpar2", os.path.join(_SRC, "10_SQ2_threshold.py"))
tr = importlib.util.module_from_spec(_spec)
sys.modules["_sq2_thr_nonpar2"] = tr
_spec.loader.exec_module(tr)

R_AVAILABLE = bool(shutil.which("R") or shutil.which("Rscript"))


# ===========================================================================
# The independent literal re-transcription (see docstring, route 1)
# ===========================================================================
def _r_literal_eta2(q, r1, resid, gamma_hat):
    """thr_est.R L193-207, transcribed a SECOND time with explicit loops.

    Deliberately not vectorised and deliberately not sharing a line with the
    production implementation, so that agreement is evidence rather than
    tautology. Returns the same intermediates for term-by-term comparison."""
    q = [float(v) for v in q]
    r1 = [float(v) for v in r1]
    r2 = [r1[i] * float(resid[i]) ** 2 for i in range(len(q))]
    n = len(q)

    # qx = cbind(q^0, q^1, q^2) ; m1 = qr.solve(qx, r1)
    qx = np.array([[1.0, v, v * v] for v in q])
    m1 = np.linalg.lstsq(qx, np.array(r1), rcond=None)[0]

    qbar = sum(q) / n
    sigq = (sum((v - qbar) ** 2 for v in q) / n) ** 0.5     # sqrt(mean((q-mean(q))^2))
    hband = 2.344 * sigq / (n ** 0.2)

    f_acc, df_acc = 0.0, 0.0
    for v in q:
        u = (gamma_hat - v) / hband
        inside = 1.0 if u * u <= 1 else 0.0
        f_acc += (1.0 - u * u) * inside
        df_acc += -(-u * inside)
    f = (f_acc / n) * (0.75 / hband)
    df = (df_acc / n) * (1.5 / (hband ** 2))

    fitted = qx @ m1
    eps = [r1[i] - float(fitted[i]) for i in range(n)]
    sige = sum(e * e for e in eps) / (n - 3)

    hband2 = sige / (4.0 * f * ((m1[2] + (m1[1] + 2.0 * m1[2] * gamma_hat) * df / f) ** 2))

    g1_acc, g2_acc, n_in = 0.0, 0.0, 0
    for i, v in enumerate(q):
        u2 = ((gamma_hat - v) / hband2) ** 2
        if u2 <= 1:
            kh = (1.0 - u2) * 0.75 / hband2
            n_in += 1
        else:
            kh = 0.0
        g1_acc += kh * r1[i]
        g2_acc += kh * r2[i]
    g1, g2 = g1_acc / n, g2_acc / n
    return {"hband_pilot": hband, "f": f, "df": df, "sige": sige, "hband": hband2,
            "g1": g1, "g2": g2, "eta_hat_sq": (g2 / g1) if g1 else float("nan"),
            "n_in_band": n_in, "m1": m1}


def _well_scaled_case(seed: int = 11, n: int = 300):
    """A synthetic case on a q scale where the distributed plug-in bandwidth does
    NOT collapse — so the arithmetic can be compared term by term rather than
    only at a degenerate point. q is on a Hansen-growth-like scale (hundreds),
    which is exactly the regime his published application sits in."""
    rng = np.random.default_rng(seed)
    q = rng.uniform(200.0, 2000.0, n)
    gamma = 900.0
    y = np.where(q <= gamma, 1.0 + 0.004 * q, 3.0 + 0.001 * q) + rng.normal(0, 0.4, n)
    X = np.empty((n, 0))
    grid = tr.build_threshold_grid(q, tr.TRIM_FRACTION, None, tr.MIN_REGIME_FRAC)
    tau, sse_seq, fit = tr.estimate_threshold(y, q, X, grid)
    r1 = tr._regime_difference(q, X, fit["coef"]) ** 2
    return q, r1, fit, tau, sse_seq, grid, y, X


# ===========================================================================
class TestRCorrespondence:
    """Route 1: the production function computes the transcribed R block."""

    def test_every_intermediate_matches_the_literal_transcription(self):
        q, r1, fit, tau, *_ = _well_scaled_case()
        prod = tr.hansen_kernel_eta_hat_sq(q, r1, fit["resid"], tau)
        lit = _r_literal_eta2(q, r1, fit["resid"], tau)
        # Every intermediate of the R block, term by term. eta_hat_sq is compared
        # as the RAW RATIO g2/g1 rather than through prod["eta_hat_sq"], because
        # the production function's degeneracy check may (correctly) refuse to
        # publish a value — that check is about meaning, not arithmetic, and this
        # test is about arithmetic.
        for key in ("hband_pilot", "f", "df", "sige", "hband", "g1", "g2"):
            assert prod[key] == pytest.approx(lit[key], rel=1e-12, abs=0.0), (
                f"{key}: production {prod[key]!r} vs literal R transcription {lit[key]!r}")
        assert prod["n_in_band"] == lit["n_in_band"]
        assert prod["g2"] / prod["g1"] == pytest.approx(
            lit["g2"] / lit["g1"], rel=1e-12, abs=0.0), "the eta^2 ratio itself"
        if prod["ok"]:
            assert prod["eta_hat_sq"] == pytest.approx(lit["eta_hat_sq"],
                                                       rel=1e-12, abs=0.0)

    def test_pilot_bandwidth_is_exactly_hansens_expression(self):
        q, r1, fit, tau, *_ = _well_scaled_case()
        out = tr.hansen_kernel_eta_hat_sq(q, r1, fit["resid"], tau)
        n = len(q)
        sigq = float(np.sqrt(np.mean((q - q.mean()) ** 2)))
        assert out["hband_pilot"] == pytest.approx(2.344 * sigq / (n ** 0.2), rel=1e-14)

    def test_sige_uses_the_n_minus_3_divisor(self):
        q, r1, fit, tau, *_ = _well_scaled_case()
        out = tr.hansen_kernel_eta_hat_sq(q, r1, fit["resid"], tau)
        qx = np.column_stack([np.ones_like(q), q, q ** 2])
        m1 = np.linalg.lstsq(qx, r1, rcond=None)[0]
        eps = r1 - qx @ m1
        assert out["sige"] == pytest.approx(float(eps @ eps / (len(q) - 3)), rel=1e-12)

    def test_the_r_one_based_indices_map_correctly(self):
        """R's m1[3] is the QUADRATIC coefficient and m1[2] the LINEAR one.
        Getting this backwards is the single easiest way to mistranslate the
        bandwidth line, and it would not raise."""
        q, r1, fit, tau, *_ = _well_scaled_case()
        out = tr.hansen_kernel_eta_hat_sq(q, r1, fit["resid"], tau)
        m1 = out["m1"]
        expected = out["sige"] / (4 * out["f"] * ((m1[2] + (m1[1] + 2 * m1[2] * tau)
                                                   * out["df"] / out["f"]) ** 2))
        assert out["hband"] == pytest.approx(expected, rel=1e-12)

    def test_the_kernel_support_is_epanechnikov(self):
        """|u| <= 1 support, 0.75 constant. Observations outside get weight 0."""
        q, r1, fit, tau, *_ = _well_scaled_case()
        out = tr.hansen_kernel_eta_hat_sq(q, r1, fit["resid"], tau)
        inside = np.abs(tau - q) / out["hband"] <= 1
        assert out["n_in_band"] == int(inside.sum())
        assert 0 < out["n_in_band"] < len(q), "the case must be non-degenerate to test this"

    @pytest.mark.skipif(R_AVAILABLE, reason="R present: prefer a live R comparison")
    def test_r_is_absent_and_that_is_recorded_not_hidden(self):
        """Documents the environment fact this file's whole strategy rests on."""
        assert not R_AVAILABLE
        assert shutil.which("Rscript") is None


class TestDurlaufJohnsonOracle:
    """Route 2: Hansen's PUBLISHED result for this exact code path."""

    ARTEFACT = os.path.join(_ROOT, "output", "tables", "validation",
                            "hansen_replication.csv")

    @pytest.mark.skipif(not os.path.exists(ARTEFACT), reason="replication not run")
    def test_the_published_nonpar2_targets_are_reproduced(self):
        import pandas as pd
        df = pd.read_csv(self.ARTEFACT)
        rows = df[df["target"].str.contains("nonpar=2", regex=False)]
        assert len(rows) == 2, (
            "the replication must carry BOTH published nonpar=2 targets "
            "(the 95% LR interval and the count of countries inside it)")
        for _, r in rows.iterrows():
            assert r["verdict"] == "pass", (
                f"published nonpar=2 target not reproduced: {r['target']} — "
                f"target {r['target_value']}, realised {r['realised']}")

    @pytest.mark.skipif(not os.path.exists(ARTEFACT), reason="replication not run")
    def test_the_oracle_is_hansens_published_interval_not_a_self_comparison(self):
        import pandas as pd
        df = pd.read_csv(self.ARTEFACT)
        r = df[df["target"].str.contains("nonpar=2 kernel", regex=False)
               & df["target"].str.contains("interval", regex=False)].iloc[0]
        assert str(r["target_value"]) == "[594.0, 1794.0]"
        assert "published" in str(r["target_provenance"]).lower() or \
               "as reported" in str(r["target_provenance"]).lower()


class TestScaleDiagnostic:
    """§10 — a MEASUREMENT of the distributed formula, not a correction of it.

    Nothing in this class changes the estimator. It records what Hansen's
    distributed plug-in bandwidth does when the SAME model is expressed with q as
    a ratio (0.012) versus percentage points (1.2)."""

    def _paired(self):
        rng = np.random.default_rng(5)
        n = 800
        q_ratio = rng.uniform(0.002, 0.030, n)
        gamma = 0.012
        y = np.where(q_ratio <= gamma, 0.1 + 2.0 * q_ratio, 0.2 + 0.5 * q_ratio) \
            + rng.normal(0, 0.02, n)
        out = {}
        for tag, scale in (("ratio", 1.0), ("percentage_points", 100.0)):
            q = q_ratio * scale
            X = np.empty((n, 0))
            grid = tr.build_threshold_grid(q, tr.TRIM_FRACTION, None, tr.MIN_REGIME_FRAC)
            tau, sse_seq, fit = tr.estimate_threshold(y, q, X, grid)
            r1 = tr._regime_difference(q, X, fit["coef"]) ** 2
            out[tag] = {"tau": tau, "fit": fit, "sse_seq": sse_seq, "grid": grid,
                        "kern": tr.hansen_kernel_eta_hat_sq(q, r1, fit["resid"], tau),
                        "quad": tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"],
                                                       tau, nonpar=tr.ETA_NONPAR_QUADRATIC)}
        return out

    def test_tau_hat_itself_is_exactly_equivariant(self):
        """The POINT ESTIMATE rescales exactly — so any non-equivariance found
        below belongs to the nuisance-scale step, not to Stage 2a."""
        o = self._paired()
        assert o["percentage_points"]["tau"] == pytest.approx(
            o["ratio"]["tau"] * 100.0, rel=1e-12)

    def test_the_distributed_plug_in_bandwidth_is_NOT_scale_equivariant(self):
        """FINDING, recorded not fixed. An equivariant bandwidth would scale by
        exactly 100 with q. Hansen's does not, because the second `hband` line
        carries no n^(-1/5) and no fifth root — it is a raw ratio whose units are
        those of sige, not of q."""
        o = self._paired()
        h_ratio = o["ratio"]["kern"]["hband"]
        h_pp = o["percentage_points"]["kern"]["hband"]
        assert np.isfinite(h_ratio) and np.isfinite(h_pp)
        # Compared as a RATIO. An absolute tolerance is meaningless here: both
        # bandwidths are ~1e-30, so pytest.approx's default abs=1e-12 would call
        # any two of them equal.
        factor = h_pp / (h_ratio * 100.0)
        assert not (0.999 < factor < 1.001), (
            "the distributed bandwidth turned out equivariant; the recorded "
            "finding would need revisiting")
        # Recorded for the report: how far from equivariant it actually is.
        print(f"\n  scale diagnostic: h(ratio)={h_ratio:.4e}  h(pp)={h_pp:.4e}  "
              f"equivariant would be {h_ratio * 100:.4e}  factor={factor:.4e}")

    def test_the_pilot_bandwidth_IS_equivariant(self):
        """Isolates the cause: 2.344*sd(q)/n^0.2 scales correctly, so the
        non-equivariance enters at the SECOND bandwidth line and nowhere else."""
        o = self._paired()
        assert o["percentage_points"]["kern"]["hband_pilot"] == pytest.approx(
            o["ratio"]["kern"]["hband_pilot"] * 100.0, rel=1e-10)

    def test_the_quadratic_option_is_scale_equivariant_in_its_accepted_set(self):
        """Reference point: nonpar=1 has no bandwidth, so its accepted set is a
        set of the same GRID POINTS under either representation."""
        o = self._paired()
        sets = {}
        for tag in ("ratio", "percentage_points"):
            d = o[tag]
            if not d["quad"]["ok"]:
                pytest.skip("quadratic eta^2 invalid on this synthetic case")
            lr = tr.lr_sequence_and_ci(d["sse_seq"], d["grid"], d["fit"]["sse"],
                                       len(d["grid"]), d["quad"]["eta_hat_sq"])
            sets[tag] = int(lr["n_accepted_robust"])
        assert sets["ratio"] == sets["percentage_points"]


class TestNoFallbackAndHonestFailure:
    """§7 — nonpar=2 never silently becomes nonpar=1."""

    def test_the_two_methods_are_selected_only_by_the_nonpar_argument(self):
        q, r1, fit, tau, *_ = _well_scaled_case()
        X = np.empty((len(q), 0))
        k = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau,
                                   nonpar=tr.ETA_NONPAR_KERNEL)
        p = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau)   # default
        assert k["nonpar"] == 2, "an explicit kernel request must give the kernel"
        assert p["nonpar"] == tr.ETA_NONPAR_PRIMARY == 1, (
            "the DEFAULT must be the primary method, nonpar=1 since D8")
        qd = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau,
                                    nonpar=tr.ETA_NONPAR_QUADRATIC)
        assert qd["nonpar"] == 1

    def test_an_unknown_nonpar_raises_rather_than_defaulting(self):
        q, r1, fit, tau, *_ = _well_scaled_case()
        X = np.empty((len(q), 0))
        with pytest.raises(ValueError, match="nonpar must be"):
            tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau, nonpar=3)

    def test_a_degenerate_kernel_fails_and_does_not_return_a_quadratic_value(self):
        """On the FIAR ratio scale the plug-in bandwidth collapses. The result
        must be a stated failure, never the nonpar=1 number wearing the kernel's
        method string."""
        rng = np.random.default_rng(3)
        n = 600
        q = rng.uniform(0.002, 0.030, n)
        y = np.where(q <= 0.012, 0.1 + 2.0 * q, 0.2 + 0.5 * q) + rng.normal(0, 0.02, n)
        X = np.empty((n, 0))
        grid = tr.build_threshold_grid(q, tr.TRIM_FRACTION, None, tr.MIN_REGIME_FRAC)
        tau, _sse, fit = tr.estimate_threshold(y, q, X, grid)
        k = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau,
                                   nonpar=tr.ETA_NONPAR_KERNEL)
        qd = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau,
                                    nonpar=tr.ETA_NONPAR_QUADRATIC)
        if k["ok"]:
            pytest.skip("kernel did not degenerate on this synthetic draw")
        assert np.isnan(k["eta_hat_sq"]), "a failed kernel must not carry a value"
        assert k["nonpar"] == 2, "the failure must still be attributed to nonpar=2"
        assert "degenerate" in k["failure_reason"] or "invalid" in k["failure_reason"]
        assert "n_in_band" in k, "the failure must expose why it failed"
        if qd["ok"]:
            assert k["eta_hat_sq"] is not qd["eta_hat_sq"]

    def test_the_degeneracy_message_names_the_bandwidth_and_the_count(self):
        """A reader must be able to see WHY without re-running anything."""
        rng = np.random.default_rng(3)
        n = 600
        q = rng.uniform(0.002, 0.030, n)
        y = np.where(q <= 0.012, 0.1 + 2.0 * q, 0.2 + 0.5 * q) + rng.normal(0, 0.02, n)
        X = np.empty((n, 0))
        grid = tr.build_threshold_grid(q, tr.TRIM_FRACTION, None, tr.MIN_REGIME_FRAC)
        tau, _s, fit = tr.estimate_threshold(y, q, X, grid)
        k = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau, nonpar=2)
        if k["ok"]:
            pytest.skip("kernel did not degenerate on this synthetic draw")
        assert "bandwidth" in k["failure_reason"]
        assert "NOT repaired" in k["failure_reason"]

    def test_no_bandwidth_floor_or_rule_substitution_exists_in_the_source(self):
        """Source-level: the forbidden repairs must not appear."""
        import inspect
        src = inspect.getsource(tr.hansen_kernel_eta_hat_sq)
        body = src.split('"""')[-1]          # strip the docstring
        for banned in ("silverman", "dpill", "cross_val", "** 0.2)  # fifth",
                       "max(hband", "np.maximum(hband"):
            assert banned.lower() not in body.lower(), (
                f"a bandwidth repair ({banned!r}) appears in the nonpar=2 body")


class TestPrimaryMethodWiring:
    def test_the_primary_stage2b_method_is_nonpar_1(self):
        """D8: the kernel is reproduced and reported, but it is NOT primary."""
        assert tr.ETA_NONPAR_PRIMARY == 1
        assert tr.ETA_NONPAR_DIAGNOSTIC == 2
        assert "nonpar=1" in tr.TAU_CI_METHOD
        assert "nonpar=2" not in tr.TAU_CI_METHOD
        assert "nonpar=2" in tr.TAU_CI_DIAGNOSTIC_NOTE

    def test_the_validator_does_not_keep_a_second_kernel_copy(self):
        path = os.path.join(_SRC, "sq2_validate_hansen.py")
        with open(path, encoding="utf-8") as fh:
            body = fh.read()
        assert "def hansen_kernel_eta2(" not in body, (
            "the validator must delegate to the estimator's kernel, not hold a copy")
        assert "tr.hansen_kernel_eta_hat_sq(" in body
