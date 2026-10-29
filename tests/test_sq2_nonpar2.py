"""Tests for Hansen's nonpar=2 kernel nuisance scale in 10_SQ2_threshold.

hansen_kernel_eta_hat_sq translates the nonpar==2 branch of the vendored
hansen/thr_est.R (L193-207), the default of Hansen's distributed code.
Here it is a diagnostic: the primary Stage-2b scale is the nonpar=1
quadratic, because this kernel's plug-in bandwidth degenerates on all
three thesis outcomes (pinned by tests/test_sq2_method_lock.py). The tests
pin that the kernel is reproduced faithfully and never repaired, that
neither option falls back to the other, and they measure how the
distributed bandwidth behaves when q is a ratio or in percentage points.

Notes
-----
R is not installed in this environment, so no number here comes from an
R run. The tests establish the correspondence in three other ways:

1. `_r_literal_eta2` transcribes the R block a second time with plain
   loops, so that a shared vectorisation mistake cannot hide in both; the
   production function must agree with it to 1e-12. This shows that the
   code computes the transcription, not that the transcription reads R
   correctly.
2. Hansen (2000) Section 5 publishes the result of this exact code: a
   95% LR interval of [594, 1794] with 40 countries inside it.
   sq2_validate_hansen.py reproduces both from the vendored dur_john.dat
   through the nonpar=2 path, and the tests check that the replication
   artefact records both targets as passing. This published oracle is
   the strongest evidence that the transcription is faithful.
3. The structural invariants of the R block: pilot bandwidth
   2.344*sd(q)/n^0.2, Epanechnikov support |u|<=1, sige with the n-3
   divisor, and R's 1-based m1[3]/m1[2] mapped to Python's m1[2]/m1[1].

Synthetic data, except TestDurlaufJohnsonOracle, which reads the tracked
hansen_replication.csv under output/ and is skipped when it is absent.
"""

from __future__ import annotations

import importlib.util
import os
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


# ===========================================================================
# Independent literal re-transcription (module docstring, route 1)
# ===========================================================================
def _r_literal_eta2(q, r1, resid, gamma_hat):
    """Compute thr_est.R L193-207 a second time with explicit loops.

    The code is not vectorised and shares no line with the production
    implementation, so that agreement is evidence rather than tautology.

    Parameters
    ----------
    q : numpy.ndarray
        Threshold variable.
    r1 : numpy.ndarray
        Squared regime difference per observation.
    resid : numpy.ndarray
        Residuals of the threshold fit.
    gamma_hat : float
        Threshold estimate at which the kernel is centred.

    Returns
    -------
    dict
        The intermediates of the R block (hband_pilot, f, df, sige, hband,
        g1, g2, eta_hat_sq, n_in_band, m1) for term-by-term comparison.
    """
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
    """Fit a synthetic threshold case on which the kernel does not collapse.

    q lies in the hundreds, like the scale of Hansen's published growth
    application, so the plug-in bandwidth stays usable and the arithmetic
    can be compared term by term rather than only at a degenerate point.

    Parameters
    ----------
    seed : int, default 11
        Seed of the simulation.
    n : int, default 300
        Sample size.

    Returns
    -------
    q : numpy.ndarray
        Threshold variable, uniform on [200, 2000].
    r1 : numpy.ndarray
        Squared regime difference from the fit.
    fit : dict
        Threshold fit from estimate_threshold.
    tau : float
        Threshold estimate.
    sse_seq : numpy.ndarray
        SSE profile over `grid`.
    grid : numpy.ndarray
        Threshold grid.
    y : numpy.ndarray
        Outcome.
    X : numpy.ndarray
        Empty control matrix of shape (n, 0).
    """
    rng = np.random.default_rng(seed)
    q = rng.uniform(200.0, 2000.0, n)
    gamma = 900.0
    y = np.where(q <= gamma, 1.0 + 0.004 * q, 3.0 + 0.001 * q) + rng.normal(0, 0.4, n)
    X = np.empty((n, 0))
    grid = tr.build_threshold_grid(q, None, tr.MIN_REGIME_FRAC)
    tau, sse_seq, fit = tr.estimate_threshold(y, q, X, grid)
    r1 = tr._regime_difference(q, X, fit["coef"]) ** 2
    return q, r1, fit, tau, sse_seq, grid, y, X


# ===========================================================================
class TestRCorrespondence:
    """Check that the production function computes the transcribed R block."""

    def test_every_intermediate_matches_the_literal_transcription(self):
        q, r1, fit, tau, *_ = _well_scaled_case()
        prod = tr.hansen_kernel_eta_hat_sq(q, r1, fit["resid"], tau)
        lit = _r_literal_eta2(q, r1, fit["resid"], tau)
        # eta_hat_sq is compared as the raw ratio g2/g1, because the
        # degeneracy check may refuse to publish a value; that check is
        # about meaning, and this test is about arithmetic.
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
        """Check that R's m1[3] is the quadratic and m1[2] the linear term.

        Swapping them would mistranslate the bandwidth line without raising.
        """
        q, r1, fit, tau, *_ = _well_scaled_case()
        out = tr.hansen_kernel_eta_hat_sq(q, r1, fit["resid"], tau)
        m1 = out["m1"]
        expected = out["sige"] / (4 * out["f"] * ((m1[2] + (m1[1] + 2 * m1[2] * tau)
                                                   * out["df"] / out["f"]) ** 2))
        assert out["hband"] == pytest.approx(expected, rel=1e-12)

    def test_the_kernel_support_is_epanechnikov(self):
        """Check the |u| <= 1 support; observations outside get weight 0."""
        q, r1, fit, tau, *_ = _well_scaled_case()
        out = tr.hansen_kernel_eta_hat_sq(q, r1, fit["resid"], tau)
        inside = np.abs(tau - q) / out["hband"] <= 1
        assert out["n_in_band"] == int(inside.sum())
        assert 0 < out["n_in_band"] < len(q), "the case must be non-degenerate to test this"


class TestDurlaufJohnsonOracle:
    """Check the replication against Hansen's published nonpar=2 result."""

    ARTEFACT = os.path.join(_ROOT, "output", "tables", "sq2", "diagnostics", "hansen_replication",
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
    """Measure the distributed formula under a change of the scale of q.

    Nothing here changes the estimator. The class records what Hansen's
    plug-in bandwidth does when the same model has q as a ratio (0.012)
    or in percentage points (1.2).
    """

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
            grid = tr.build_threshold_grid(q, None, tr.MIN_REGIME_FRAC)
            tau, sse_seq, fit = tr.estimate_threshold(y, q, X, grid)
            r1 = tr._regime_difference(q, X, fit["coef"]) ** 2
            out[tag] = {"tau": tau, "fit": fit, "sse_seq": sse_seq, "grid": grid,
                        "kern": tr.hansen_kernel_eta_hat_sq(q, r1, fit["resid"], tau),
                        "quad": tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"],
                                                       tau, nonpar=tr.ETA_NONPAR_QUADRATIC)}
        return out

    def test_tau_hat_itself_is_exactly_equivariant(self):
        """Check that the point estimate rescales exactly.

        Any non-equivariance found below therefore belongs to the
        nuisance-scale step, not to Stage 2a.
        """
        o = self._paired()
        assert o["percentage_points"]["tau"] == pytest.approx(
            o["ratio"]["tau"] * 100.0, rel=1e-12)

    def test_the_distributed_plug_in_bandwidth_is_NOT_scale_equivariant(self):
        """Record that the plug-in bandwidth does not scale with q.

        An equivariant bandwidth would scale by exactly 100 with q. Hansen's
        does not, because the second `hband` line has no n^(-1/5) and no
        fifth root: it is a raw ratio in the units of sige, not of q. The
        test records this and does not fix it.
        """
        o = self._paired()
        h_ratio = o["ratio"]["kern"]["hband"]
        h_pp = o["percentage_points"]["kern"]["hband"]
        assert np.isfinite(h_ratio) and np.isfinite(h_pp)
        # Compare as a ratio: both bandwidths are ~1e-30, so pytest.approx's
        # default abs=1e-12 would call any two of them equal.
        factor = h_pp / (h_ratio * 100.0)
        assert not (0.999 < factor < 1.001), (
            "the distributed bandwidth turned out equivariant; the recorded "
            "finding would need revisiting")
        # Print how far from equivariant the bandwidth is.
        print(f"\n  scale diagnostic: h(ratio)={h_ratio:.4e}  h(pp)={h_pp:.4e}  "
              f"equivariant would be {h_ratio * 100:.4e}  factor={factor:.4e}")

    def test_the_pilot_bandwidth_IS_equivariant(self):
        """Check that the pilot bandwidth 2.344*sd(q)/n^0.2 scales correctly.

        The non-equivariance therefore enters at the second bandwidth line.
        """
        o = self._paired()
        assert o["percentage_points"]["kern"]["hband_pilot"] == pytest.approx(
            o["ratio"]["kern"]["hband_pilot"] * 100.0, rel=1e-10)

    def test_the_quadratic_option_is_scale_equivariant_in_its_accepted_set(self):
        """Check that nonpar=1 accepts the same number of grid points.

        nonpar=1 has no bandwidth, so its accepted set covers the same grid
        points under either scale of q.
        """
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
    """Check that nonpar=2 never silently becomes nonpar=1."""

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
        """Check that a collapsed kernel fails instead of borrowing nonpar=1.

        On the FIAR ratio scale the plug-in bandwidth collapses. The result
        must be a stated failure, never the nonpar=1 value under the
        kernel's method label.
        """
        rng = np.random.default_rng(3)
        n = 600
        q = rng.uniform(0.002, 0.030, n)
        y = np.where(q <= 0.012, 0.1 + 2.0 * q, 0.2 + 0.5 * q) + rng.normal(0, 0.02, n)
        X = np.empty((n, 0))
        grid = tr.build_threshold_grid(q, None, tr.MIN_REGIME_FRAC)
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
        """Check that the failure reason explains itself without a re-run."""
        rng = np.random.default_rng(3)
        n = 600
        q = rng.uniform(0.002, 0.030, n)
        y = np.where(q <= 0.012, 0.1 + 2.0 * q, 0.2 + 0.5 * q) + rng.normal(0, 0.02, n)
        X = np.empty((n, 0))
        grid = tr.build_threshold_grid(q, None, tr.MIN_REGIME_FRAC)
        tau, _s, fit = tr.estimate_threshold(y, q, X, grid)
        k = tr.estimate_eta_hat_sq(q, X, fit["coef"], fit["resid"], tau, nonpar=2)
        if k["ok"]:
            pytest.skip("kernel did not degenerate on this synthetic draw")
        assert "bandwidth" in k["failure_reason"]
        assert "NOT repaired" in k["failure_reason"]


class TestPrimaryMethodWiring:
    def test_the_primary_stage2b_method_is_nonpar_1(self):
        """Check that the kernel is reported as a diagnostic, not as primary."""
        assert tr.ETA_NONPAR_PRIMARY == 1
        assert tr.ETA_NONPAR_DIAGNOSTIC == 2
        assert "nonpar=1" in tr.TAU_CI_METHOD
        assert "nonpar=2" not in tr.TAU_CI_METHOD
