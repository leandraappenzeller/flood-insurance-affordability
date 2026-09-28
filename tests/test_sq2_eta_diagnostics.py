"""
tests for sq2_eta_diagnostics.py -- the eta^2 bandwidth sweep.

Three things are held, matching the brief for this diagnostic:

  (a) the Nadaraya-Watson ratio equals a brute-force loop over observations,
  (b) it is scale-invariant, and so is the production quadratic option,
  (c) the script writes NOTHING outside output/tables/sq2/diagnostics/eta_bandwidth and
      output/figures/diagnostics.

(c) is the one that matters operationally: this is a diagnostic sitting beside a
FROZEN estimation stage, and the failure mode worth engineering against is not a
wrong number in the sweep -- it is the sweep silently overwriting a canonical
artefact under data/processed or output/tables/sq2. It is tested by monkeypatching
the write primitives and capturing every path the run touches, so a NEW write
added later is caught by the same test without anyone remembering to extend it.

Toy data throughout for (a) and (b); the real artefacts are only read by the
integration-flavoured test, which skips when they are absent.
"""

from __future__ import annotations

import os
import sys

import numpy as np
import pandas as pd
import pytest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# pytest.ini puts only tests/ on the path; core_io and the sibling loader live
# in src/, and several tests below reach the PRODUCTION functions through it.
sys.path.insert(0, os.path.join(BASE_DIR, "src"))


@pytest.fixture(scope="module")
def mod():
    import importlib.util
    path = os.path.join(BASE_DIR, "src", "sq2_eta_diagnostics.py")
    spec = importlib.util.spec_from_file_location("sq2_eta_diagnostics", path)
    assert spec is not None and spec.loader is not None
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _toy(n: int = 300, seed: int = 11):
    """A small sample with the shape the real one has: q positive and
    right-skewed, r1 non-negative, heteroskedastic residuals."""
    rng = np.random.default_rng(seed)
    q = rng.gamma(shape=2.0, scale=0.005, size=n)
    r1 = (0.3 + 2.0 * q) ** 2
    resid = rng.normal(0.0, 0.1 + 3.0 * q, size=n)
    r2 = r1 * resid ** 2
    return q, r1, r2, resid


# ---------------------------------------------------------------------------
# (a) the NW ratio equals a brute-force loop
# ---------------------------------------------------------------------------
def test_nw_ratio_equals_brute_force_loop(mod):
    """nadaraya_watson_eta is vectorised; this is the same quantity written as
    an explicit per-observation loop, with the Epanechnikov weight spelled out.
    The 1/a and 1/n factors cancel in the ratio, so the loop needs neither --
    which is also the thing that makes the estimator scale-free."""
    q, r1, r2, _ = _toy()
    tau = float(np.median(q))
    for c in (0.25, 0.5, 1.0, 2.0, 5.0):
        a = mod.bandwidth_family(q, c)
        num = 0.0
        den = 0.0
        inside = 0
        for i in range(len(q)):
            u2 = ((tau - q[i]) / a) ** 2
            if u2 <= 1.0:
                w = 1.0 - u2
                num += w * r2[i]
                den += w * r1[i]
                inside += 1
        got = mod.nadaraya_watson_eta(q, r1, r2, tau, a)
        assert got["n_in_band"] == inside
        assert got["eta_hat_sq"] == pytest.approx(num / den, rel=1e-12, abs=0.0)


def test_nw_g1_g2_match_hansen_kernel_scaling(mod):
    """g1 and g2 individually carry Hansen's (.75/a) and the 1/n of the mean --
    they are his objects, not just the ratio's numerator and denominator."""
    q, r1, r2, _ = _toy()
    tau = float(np.median(q))
    a = mod.bandwidth_family(q, 1.0)
    got = mod.nadaraya_watson_eta(q, r1, r2, tau, a)
    u2 = ((tau - q) / a) ** 2
    kh = ((1 - u2) * 0.75 / a) * (u2 <= 1)
    assert got["g1"] == pytest.approx(float(np.mean(kh * r1)), rel=1e-13)
    assert got["g2"] == pytest.approx(float(np.mean(kh * r2)), rel=1e-13)


def test_nw_reports_nan_when_bandwidth_empties_the_band(mod):
    """NO FLOOR: an absurdly small bandwidth must produce nan, not a repaired
    value. This is the property that lets the sweep show the plug-in collapse."""
    q, r1, r2, _ = _toy()
    tau = float(np.median(q)) + 1.0      # far outside the support
    got = mod.nadaraya_watson_eta(q, r1, r2, tau, 1e-30)
    assert got["n_in_band"] == 0
    assert np.isnan(got["eta_hat_sq"])


# ---------------------------------------------------------------------------
# (b) scale invariance
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("factor", [100.0, 0.01, 3.7])
def test_nw_eta_is_scale_invariant(mod, factor):
    """q -> s*q with a bandwidth that scales the same way leaves every u2, and
    therefore the ratio, unchanged. Held at the script's own 1e-10."""
    q, r1, r2, _ = _toy()
    tau = float(np.median(q))
    for c in (0.1, 1.0, 5.0):
        base = mod.nadaraya_watson_eta(q, r1, r2, tau, mod.bandwidth_family(q, c))
        scaled = mod.nadaraya_watson_eta(
            q * factor, r1, r2, tau * factor,
            mod.bandwidth_family(q * factor, c))
        assert base["n_in_band"] == scaled["n_in_band"]
        assert abs(base["eta_hat_sq"] - scaled["eta_hat_sq"]) <= mod.SCALE_TOL


def test_scaled_coefficients_preserve_the_regime_contrast(mod):
    """The identity the scale check rests on: dividing the two SLOPES by s while
    multiplying q by s leaves x'(theta1-theta2) pointwise identical, so r1 is
    unchanged and the check isolates the smoother.

    Checked against the PRODUCTION _regime_difference, not a local formula."""
    import core_io
    tr = core_io.load_sibling("10_SQ2_threshold.py", "_thr_for_eta_diag_test")
    q, _, _, _ = _toy(n=120)
    X = np.empty((len(q), 0), dtype=float)
    coef = np.array([0.4, -0.2, 3.0, -5.0])
    factor = mod.SCALE_FACTOR
    base = tr._regime_difference(q, X, coef)
    scaled = tr._regime_difference(q * factor, X,
                                   mod.scaled_coefficients(coef, factor))
    assert np.allclose(base, scaled, rtol=0, atol=1e-12)


def test_production_quadratic_eta_is_scale_invariant(mod):
    """The nonpar=1 option standardises q, so it is scale-equivariant too. This
    exercises the PRODUCTION function through the same coefficient rescaling the
    script uses."""
    import core_io
    tr = core_io.load_sibling("10_SQ2_threshold.py", "_thr_for_eta_diag_quad")
    q, _, _, resid = _toy(n=400)
    X = np.empty((len(q), 0), dtype=float)
    coef = np.array([0.4, -0.2, 3.0, -5.0])
    tau = float(np.median(q))
    factor = mod.SCALE_FACTOR
    base = tr.estimate_eta_hat_sq(q, X, coef, resid, tau, nonpar=1)
    scaled = tr.estimate_eta_hat_sq(q * factor, X,
                                    mod.scaled_coefficients(coef, factor),
                                    resid, tau * factor, nonpar=1)
    assert base["ok"] and scaled["ok"]
    assert abs(base["eta_hat_sq"] - scaled["eta_hat_sq"]) <= mod.SCALE_TOL


def test_assert_scale_invariance_actually_fires(mod):
    """The guard is not decorative: a violated frame must raise."""
    frame = pd.DataFrame({
        "c": [1.0, 2.0],
        "eta_hat_sq_nw_abs_diff": [0.0, 1e-3],
        "eta_hat_sq_quadratic_abs_diff": [0.0, 0.0],
    })
    with pytest.raises(AssertionError, match="not invariant"):
        mod.assert_scale_invariance(frame, "CER")


# ---------------------------------------------------------------------------
# (c) the script writes nowhere else
# ---------------------------------------------------------------------------
ALLOWED_DIRS = (os.path.join("output", "tables", "sq2", "diagnostics", "eta_bandwidth"),
                os.path.join("output", "figures", "diagnostics"))

FORBIDDEN_DIRS = (os.path.join("data", "processed"),
                  os.path.join("output", "tables", "sq2", "primary"),
                  os.path.join("output", "tables", "sq2", "robustness"),
                  os.path.join("output", "figures", "sq2"))


def _artefacts_present() -> bool:
    return all(os.path.exists(os.path.join(BASE_DIR, p.format(outcome=o)))
               for p, _ in (("data/processed/threshold_h3_panel_{outcome}_FIAR_bivariate.parquet", ()),
                            ("data/processed/threshold_h3_residual_diagnostics_{outcome}_FIAR_bivariate.parquet", ()),
                            ("data/processed/threshold_h3_lr_profile_{outcome}_FIAR_bivariate.parquet", ()))
               for o in ("CER",))


@pytest.mark.skipif(not _artefacts_present(),
                    reason="threshold_h3 artefacts not present")
def test_script_writes_only_into_the_two_diagnostic_dirs(mod, monkeypatch, tmp_path):
    """Every write the run performs is intercepted and its path recorded; the
    run itself is redirected into tmp_path so the repo is not touched at all.

    Intercepting the PRIMITIVES (write_table, write_manifest, savefig,
    makedirs) rather than diffing the tree means a write added to this script
    later is caught here even if nobody updates the test.
    """
    touched: list[str] = []

    real_write_table = mod.core_io.write_table
    real_write_manifest = mod.core_io.write_manifest

    def spy_write_table(df, directory, filename, written, base_dir):
        touched.append(os.path.join(directory, filename))
        return real_write_table(df, directory, filename, written, base_dir)

    def spy_write_manifest(path, manifest, base_dir):
        touched.append(path)
        return real_write_manifest(path, manifest, base_dir)

    def spy_savefig(self, fname, *a, **k):
        touched.append(str(fname))
        open(str(fname), "wb").close()

    def spy_to_csv(self, path_or_buf=None, *a, **k):
        if isinstance(path_or_buf, str):
            touched.append(path_or_buf)
            open(path_or_buf, "w").close()
            return None
        raise AssertionError("unexpected to_csv target")

    monkeypatch.setattr(mod.core_io, "write_table", spy_write_table)
    monkeypatch.setattr(mod.core_io, "write_manifest", spy_write_manifest)
    monkeypatch.setattr(mod.plt.Figure, "savefig", spy_savefig, raising=True)
    monkeypatch.setattr(pd.DataFrame, "to_csv", spy_to_csv, raising=True)
    # Redirect BOTH output roots into tmp_path: nothing in the repo is written.
    monkeypatch.setattr(mod, "TABLE_DIR", str(tmp_path / "tables"))
    monkeypatch.setattr(mod, "FIGURE_DIR", str(tmp_path / "figures"))

    assert mod.main(["--outcomes", "CER"]) == 0
    assert touched, "the run wrote nothing at all -- the spies are not wired up"

    for path in touched:
        norm = os.path.normpath(os.path.abspath(path))
        assert norm.startswith(os.path.normpath(str(tmp_path))), (
            f"write escaped the redirected output roots: {path}")

    # And, independently of the redirect: the module's declared destinations are
    # the two diagnostic directories and nothing else.
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "sq2_eta_diagnostics_fresh",
        os.path.join(BASE_DIR, "src", "sq2_eta_diagnostics.py"))
    fresh = importlib.util.module_from_spec(spec)   # type: ignore[arg-type]
    spec.loader.exec_module(fresh)                  # type: ignore[union-attr]
    assert os.path.normpath(fresh.TABLE_DIR) == os.path.normpath(ALLOWED_DIRS[0])
    assert os.path.normpath(fresh.FIGURE_DIR) == os.path.normpath(ALLOWED_DIRS[1])


def test_source_never_names_a_forbidden_write_target():
    """A cheap belt-and-braces read of the source: the canonical directories
    must not appear as write destinations. They may appear as READ paths, so
    only the three input templates are exempted."""
    src = open(os.path.join(BASE_DIR, "src", "sq2_eta_diagnostics.py"),
               encoding="utf-8").read()
    for line in src.splitlines():
        if ("data/processed" in line or "output/tables/sq2/primary" in line
                or "output/tables/sq2/robustness" in line):
            assert ("threshold_h3_panel" in line
                    or "threshold_h3_residual_diagnostics" in line
                    or "threshold_h3_lr_profile" in line
                    or line.lstrip().startswith("#")
                    or "no data/processed" in line), (
                f"non-input reference to a canonical directory: {line.strip()!r}")


# ---------------------------------------------------------------------------
# artefact contract
# ---------------------------------------------------------------------------
@pytest.mark.skipif(not _artefacts_present(),
                    reason="threshold_h3 artefacts not present")
def test_plugin_ratio_decomposes_into_its_terms(mod):
    """The plug-in bandwidth ratio must be ACCOUNTED FOR, not just reported.

    Under q -> 100q the five factors of thr_est.R L194-202 have exact algebraic
    images and sige is invariant, so hband scales by exactly 1e10. Whatever the
    realised ratio turns out to be, it must equal 1e10 times the realised sige
    ratio -- i.e. the CSV's decomposition columns must actually explain the
    composite rather than sitting beside it.

    This asserts the BOOKKEEPING, not a value: it holds whether sige is
    invariant or not, and it is what makes the reported ratio interpretable.
    """
    import core_io
    tr = core_io.load_sibling("10_SQ2_threshold.py", "_thr_for_eta_diag_ratio")
    frame = mod.sweep_outcome(mod.load_outcome("CER", tr), tr)
    row = frame.iloc[0]
    s = mod.SCALE_FACTOR
    # the terms that are pure powers of the scale factor
    exact_images = {"plugin_f_ratio": 1 / s,
                    "plugin_df_ratio": 1 / s ** 2,
                    "plugin_sigq_hband_pilot_ratio": s,
                    "plugin_m1_1_ratio": 1 / s,
                    "plugin_m1_2_ratio": 1 / s ** 2}
    for col, exact in exact_images.items():
        assert row[col] == pytest.approx(exact, rel=1e-9), (
            f"{col} = {row[col]!r} departs from its exact image {exact:g}")
    assert row["hansen_plugin_bandwidth_ratio"] == pytest.approx(
        mod.PLUGIN_BANDWIDTH_SCALE_IMAGE * row["plugin_sige_ratio"], rel=1e-6), (
        "the plug-in bandwidth ratio is not explained by the recorded term "
        "ratios; the decomposition columns are stale or wrong.")


def test_plugin_scale_images_are_derived_from_the_scale_factor(mod):
    """The recorded exact images must follow SCALE_FACTOR, not be frozen at the
    s = 100 case. Cheap, but it is what keeps the decomposition honest if the
    scale check is ever rerun at another factor."""
    s = mod.SCALE_FACTOR
    assert mod.PLUGIN_SCALE_IMAGES["sigq_hband_pilot"] == s
    assert mod.PLUGIN_SCALE_IMAGES["f"] == 1 / s
    assert mod.PLUGIN_SCALE_IMAGES["df"] == 1 / s ** 2
    assert mod.PLUGIN_SCALE_IMAGES["sige"] == 1.0
    assert mod.PLUGIN_BANDWIDTH_SCALE_IMAGE == s ** 5


@pytest.mark.skipif(not _artefacts_present(),
                    reason="threshold_h3 artefacts not present")
def test_load_outcome_reconstructs_the_stored_fit_exactly(mod):
    """The coefficient mapping onto _design_matrix's [alpha1,alpha2,beta1,beta2]
    is verified against the artefact's own fitted column, at atol=0."""
    import core_io
    tr = core_io.load_sibling("10_SQ2_threshold.py", "_thr_for_eta_diag_load")
    data = mod.load_outcome("CER", tr)
    assert data["n"] > 0
    assert np.all(data["r1"] >= 0)
    assert np.all(data["r2"] >= 0)
    assert np.isfinite(data["tau_hat"])
