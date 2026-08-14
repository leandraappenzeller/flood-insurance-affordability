"""
SQ4_D1_SPATIAL_INFERENCE.PY
===========================
**DIAGNOSTIC ONLY - NOTHING PROMOTED, NOTHING FROZEN, NO CANONICAL WRITES.**

County-clustered inference versus spatial-HAC (Conley-style) inference for the
HARD-LOCKED final SQ4 D1 Part-2 model B1.

    log(cov_sum_y1) ~ poverty_pct + log_owner_occ + flood_eal + State FE
    sample: eligible tracts with cov_sum_y1 > 0        (n = 64,015 / 2,927 counties)

The COEFFICIENT MODEL IS NOT TOUCHED. Only the covariance estimator changes, so
every row of every table below carries the SAME beta by construction; the script
asserts that rather than assuming it.

WHAT THE TWO COVARIANCE ESTIMATORS ASSUME
-----------------------------------------
County clustering  allows ARBITRARY covariance between two tracts in the same
                   county and sets covariance to zero across county lines.
Spatial HAC        lets covariance decay with geographic distance, across county
                   lines included, and to zero beyond a cutoff L.

Neither nests the other: clustering is unrestricted-but-bounded-by-a-polygon,
spatial HAC is restricted-in-shape-but-not-by-geography.

METHODOLOGICAL PROVENANCE  (see the report and d1_spatial_kernel_sensitivity.csv)
--------------------------------------------------------------------------------
Conley, T.G. (1999), "GMM Estimation with Cross Sectional Dependence",
    Journal of Econometrics 92(1):1-45.  The spatial analogue of Newey-West
    (1987): a PSD class of covariance estimators formed from kernel-weighted
    cross-products of moment contributions in a metric space. For the
    two-dimensional case Conley's PSD construction is the PRODUCT of two
    univariate Bartlett kernels on the two coordinate axes -- PSD by
    construction, but not invariant to rotation of the axes.
Kelejian, H.H. & Prucha, I.R. (2007), "HAC estimation in a spatial framework",
    Journal of Econometrics 140(1):131-154.  The RADIAL-distance SHAC form
    Psi = (1/n) sum_i sum_j h_i h_j' K(d_ij / d_n): consistency under general
    spatial dependence, several distance measures, distances measured with
    error. This is the form applied work almost always labels "Conley SEs", and
    it is NOT guaranteed PSD for an arbitrary radial kernel.

Both are implemented and reported SEPARATELY under their own names. This script
never calls two different kernels "Conley SE" without saying which is which.

NOT DONE HERE, DELIBERATELY
---------------------------
No bandwidth is selected. No estimator is promoted. Part-1 (logit) spatial HAC
is REVIEWED FOR FEASIBILITY ONLY and not implemented. The combined two-part
county-block bootstrap is untouched.
"""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import time
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.neighbors import BallTree

warnings.filterwarnings("ignore")

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_SRC = os.path.join(_ROOT, "src")
sys.path.insert(0, _ROOT)
sys.path.insert(0, _SRC)
import core_geo                                          # noqa: E402
import core_stats                                        # noqa: E402


def _load(f, a):
    s = importlib.util.spec_from_file_location(a, os.path.join(_SRC, f))
    m = importlib.util.module_from_spec(s)
    sys.modules[a] = m
    s.loader.exec_module(m)
    return m


def _load_script(f, a):
    """Same, for a sibling file in scripts/. Used only to READ the D1 final
    audit's own SPECS so the covariate list is tied to it rather than retyped;
    that module runs nothing at import (its main() is guarded)."""
    s = importlib.util.spec_from_file_location(
        a, os.path.join(os.path.dirname(os.path.abspath(__file__)), f))
    m = importlib.util.module_from_spec(s)
    sys.modules[a] = m
    s.loader.exec_module(m)
    return m


eq = _load("12_SQ4_equity.py", "_sp_eq")

FIG = os.path.join(_ROOT, "output", "figures", "sq4")
TAB = os.path.join(_ROOT, "output", "tables", "sq4", "diagnostics", "spatial_inference")
TAG = "DIAGNOSTIC - NOT A THESIS FIGURE"
GREY, ACC, ACC2, PUR, GRN = "#6b7178", "#1f6f8b", "#c1666b", "#7a5195", "#2e7d5b"

CORE = ["poverty_pct", "log_owner_occ", "flood_eal"]
SHP = os.path.join(_ROOT, "data", "raw", "geo", "us_tracts", "cb_2020_us_tract_500k.shp")
RAW = os.path.join(_ROOT, "data", "raw")

# Mean Earth radius (IUGG). Haversine on a sphere of this radius is the distance
# engine; validated against the WGS84 ellipsoid geodesic in Section 9.
R_EARTH_KM = 6371.0088

# Equal-area projected CRS used to place the tract representative point. A naive
# centroid of a lon/lat polygon is a planar centroid in DEGREE space, which is
# not an area centroid on the sphere; each region is projected to an equal-area
# system first so the point is the area centroid of the tract as drawn.
EQUAL_AREA = {"02": "EPSG:3338",        # NAD83 / Alaska Albers
              "15": "ESRI:102007",      # Hawaii Albers Equal Area Conic
              "_": "EPSG:5070"}         # NAD83 / Conus Albers

CUTOFFS_KM = [25.0, 50.0, 100.0, 200.0, 500.0]
BANDS_KM = [0.0, 25.0, 50.0, 100.0, 200.0, 500.0]
MAX_RADIUS_KM = 500.0 * np.sqrt(2.0)    # covers the axis-product kernel's square
PAIR_TARGET = 6_000_000                 # pairs per chunk (memory governor)


def _save(d, n):
    d.to_csv(os.path.join(TAB, n), index=False)
    print(f"  Saved: {n}")


# =====================================================================
# KERNELS   w(d; L)
# =====================================================================
# Every kernel below satisfies w(0) = 1, so the i = j term contributes the
# heteroskedasticity-only outer product u_i u_i' exactly once.

def k_bartlett_radial(d, L, dns=None, dew=None):
    """Radial Bartlett / triangular:  w = max(0, 1 - d/L).

    Kelejian & Prucha (2007) SHAC form; the kernel applied work calls "Conley".
    NOT guaranteed positive semi-definite on R^2 -- checked numerically."""
    return np.maximum(0.0, 1.0 - d / L)


def k_uniform_radial(d, L, dns=None, dew=None):
    """Rectangular / uniform:  w = 1 for d <= L, else 0.

    A hard-cutoff sensitivity. Discontinuous and not PSD-guaranteed."""
    return (d <= L).astype(float)


def k_conley1999_axis(d, L, dns=None, dew=None):
    """Conley (1999) two-dimensional PSD construction: the PRODUCT of univariate
    Bartlett kernels on the two coordinate axes,

        w = (1 - |d_ns|/L)_+ * (1 - |d_ew|/L)_+

    with d_ns, d_ew the north-south and east-west separations IN KILOMETRES.
    PSD by construction; not rotation-invariant. Its support is the square of
    half-width L, so it reaches sqrt(2)*L radially -- which is why the neighbour
    search runs to sqrt(2)*max(L)."""
    return (np.maximum(0.0, 1.0 - np.abs(dns) / L)
            * np.maximum(0.0, 1.0 - np.abs(dew) / L))


KERNELS = {"bartlett_radial": (k_bartlett_radial, "max(0, 1 - d/L)",
                               "Kelejian & Prucha (2007) radial SHAC", "PRIMARY"),
           "conley1999_axis_product": (k_conley1999_axis,
                                       "(1-|d_ns|/L)_+ * (1-|d_ew|/L)_+",
                                       "Conley (1999) 2-D PSD product form",
                                       "SENSITIVITY"),
           "uniform_radial": (k_uniform_radial, "1{d <= L}",
                              "hard-cutoff sensitivity", "SENSITIVITY")}
PRIMARY_KERNEL = "bartlett_radial"


# =====================================================================
# SAMPLE  (rebuilt independently, then asserted against the D1 audit)
# =====================================================================

def build_sample():
    du, _ = eq.prepare_analysis_universe()
    assert du["fips"].is_unique, "tract key not unique"
    d = du.copy()
    d["log_owner_occ"] = np.log1p(d["owner_occupied"].astype(float))
    p1 = d.dropna(subset=CORE).reset_index(drop=True)
    p2 = p1[p1["cov_sum_y1"] > 0].reset_index(drop=True)
    p2["county"] = p2["fips"].str[:5]
    p2["y"] = np.log(p2["cov_sum_y1"].astype(float))
    assert p2["fips"].is_unique, "part-2 tract key not unique"
    assert (p2["cov_sum_y1"] > 0).all(), "non-positive coverage in part 2"
    assert p2[CORE].notna().all().all(), "missing core regressor"
    assert p2["state_fips"].notna().all(), "missing State"
    assert p2["county"].str.len().eq(5).all(), "malformed county key"
    return p1, p2


# =====================================================================
# THE LOCKED FIT, TWICE: full design and FWL   (Section 15)
# =====================================================================

def fit_full(p2):
    """The project's own estimator on the full design, county-clustered."""
    sd = pd.get_dummies(p2["state_fips"], prefix="state", drop_first=True)
    X, names = eq._design(p2, CORE, sd)
    y = p2["y"].to_numpy(float)
    tidy = eq.ols(y, X, names, cluster=p2["county"].to_numpy())
    return {"X": X, "names": names, "y": y, "tidy": tidy,
            "beta": np.asarray(tidy.attrs["beta"], float),
            "cov": np.asarray(tidy.attrs["cov"], float),
            "rank": int(np.linalg.matrix_rank(X)), "n": X.shape[0], "k": X.shape[1]}


def fwl(p2):
    """Frisch-Waugh-Lovell: sweep out [intercept + State FE] by within-State
    demeaning, which IS the projection onto that block.

    For OLS the first-block row of inv(X'X) X' equals A Xt', with A = inv(Xt'Xt)
    and Xt the residualised core block, so for ANY meat matrix M the core block
    of the full sandwich is EXACTLY

        V_core = A Xt' E W E Xt A ,     E = diag(resid).

    That identity is what makes the k = 3 spatial computation equivalent to the
    k = 54 one, and it is verified numerically against the full design below."""
    g = p2["state_fips"].to_numpy()
    f = pd.DataFrame(p2[CORE].to_numpy(float), columns=CORE)
    f["_y"] = p2["y"].to_numpy(float)
    f["_g"] = g
    dm = f.groupby("_g", sort=False)[CORE + ["_y"]].transform("mean")
    Xt = (f[CORE] - dm[CORE]).to_numpy(float)
    yt = (f["_y"] - dm["_y"]).to_numpy(float)
    A = np.linalg.inv(Xt.T @ Xt)
    beta = A @ (Xt.T @ yt)
    resid = yt - Xt @ beta
    return {"Xt": Xt, "yt": yt, "A": A, "beta": beta, "resid": resid,
            "U": Xt * resid[:, None]}


def cluster_meat(U, groups):
    s = pd.DataFrame(U)
    s["_g"] = groups
    S = s.groupby("_g", sort=False).sum().to_numpy()
    return S.T @ S, S.shape[0]


# =====================================================================
# COORDINATES   (Section 8)
# =====================================================================

def tract_points(p2):
    """One representative point per sample tract, from the project's canonical
    tract geometry (cb_2020_us_tract_500k, the same file 13_figures.py maps).

    Connecticut: the sample keys tracts by 2022 PLANNING-REGION GEOID while the
    2020 cartographic-boundary file keys them by legacy-county GEOID. core_geo
    owns the proven bijection between the two (a pure rename over the 879
    non-water CT tracts, no allocation and no reallocation of area), so the CT
    polygons are RE-KEYED rather than re-downloaded."""
    import geopandas as gpd

    g = gpd.read_file(SHP, engine="pyogrio", columns=["GEOID"])
    src_crs = str(g.crs)
    ctmap = core_geo.ct_tract_map(
        os.path.join(RAW, "tab20_tract20_tract10_natl.txt"),
        os.path.join(RAW, core_geo.CT_RELATIONSHIP_FILENAME))
    g["key"] = g["GEOID"].map(lambda x: ctmap.get(x, x))
    g["ct_renamed"] = g["GEOID"] != g["key"]
    assert g["key"].is_unique, "geometry key not unique after the CT rename"

    sub = g[g["key"].isin(set(p2["fips"]))].copy()
    sub["region"] = np.where(sub["key"].str[:2].isin(["02", "15"]),
                             sub["key"].str[:2], "_")
    parts = []
    for reg, grp in sub.groupby("region"):
        crs = EQUAL_AREA[reg]
        pr = grp.to_crs(crs)
        cen = pr.geometry.centroid
        inside = pr.geometry.contains(cen)
        rep = pr.geometry.representative_point()
        pt = gpd.GeoSeries(np.where(inside, cen, rep), crs=crs)
        dist_m = pt.distance(pr.geometry.reset_index(drop=True).set_axis(pt.index))
        ll = pt.to_crs("EPSG:4269")
        parts.append(pd.DataFrame({
            "fips": grp["key"].to_numpy(), "region": reg, "equal_area_crs": crs,
            "point_method": np.where(inside.to_numpy(), "area_centroid",
                                     "representative_point"),
            "lon": ll.x.to_numpy(), "lat": ll.y.to_numpy(),
            "dist_to_own_polygon_m": dist_m.to_numpy(),
            "ct_geoid_renamed": grp["ct_renamed"].to_numpy()}))
    return pd.concat(parts, ignore_index=True), src_crs


def validate_points(p2, co, src_crs):
    m = p2[["fips", "state_fips", "county"]].merge(co, on="fips", how="left",
                                                   validate="1:1")
    bad = ((~np.isfinite(m["lon"])) | (~np.isfinite(m["lat"]))
           | (m["lat"].abs() > 90) | (m["lon"].abs() > 180))
    # A point on the wrong continent would still be "valid"; bound it by the
    # actual US envelope, Alaska's Aleutian tail and Hawaii included.
    env = ~(m["lat"].between(17.0, 72.0) & m["lon"].between(-180.0, -64.0))
    rep = pd.DataFrame([{
        "geometry_source": os.path.relpath(SHP, _ROOT),
        "geometry_vintage": "Census 2020 cartographic boundary, 1:500k",
        "already_used_by": "src/13_figures.py (tract choropleths)",
        "source_crs": src_crs,
        "point_method": "area centroid in an equal-area projection; "
                        "representative_point() where the centroid falls outside "
                        "its own polygon",
        "equal_area_crs_conus": EQUAL_AREA["_"],
        "equal_area_crs_ak": EQUAL_AREA["02"],
        "equal_area_crs_hi": EQUAL_AREA["15"],
        "output_crs": "EPSG:4269 (lon/lat degrees)",
        "n_sample_tracts": len(p2), "n_matched": int(m["lon"].notna().sum()),
        "n_unmatched": int(m["lon"].isna().sum()),
        "coverage_share": float(m["lon"].notna().mean()),
        "n_invalid_coordinates": int(bad.sum()),
        "n_outside_us_envelope": int(env.sum()),
        "n_duplicate_coordinates": int(m.duplicated(subset=["lon", "lat"]).sum()),
        "n_duplicate_fips": int(m["fips"].duplicated().sum()),
        "n_area_centroid": int((m["point_method"] == "area_centroid").sum()),
        "n_representative_point": int((m["point_method"] == "representative_point").sum()),
        "max_dist_point_to_own_polygon_m": float(m["dist_to_own_polygon_m"].max()),
        "n_point_outside_own_polygon": int((m["dist_to_own_polygon_m"] > 0).sum()),
        "n_ct_regeoided": int(m["ct_geoid_renamed"].sum()),
        "ct_method": core_geo.CT_HARMONISATION_METHOD,
        "n_alaska": int((m["state_fips"] == "02").sum()),
        "n_hawaii": int((m["state_fips"] == "15").sum()),
        "lat_min": float(m["lat"].min()), "lat_max": float(m["lat"].max()),
        "lon_min": float(m["lon"].min()), "lon_max": float(m["lon"].max()),
        "note": "DIAGNOSTIC ONLY"}])
    return m, rep


# =====================================================================
# DISTANCE ENGINE   (Sections 9 and 10)
# =====================================================================

def haversine_km(lat1, lon1, lat2, lon2):
    """Great-circle distance in KILOMETRES on a sphere of radius R_EARTH_KM.
    Inputs are DEGREES; the conversion to radians is the whole point of the
    unit guard in Section 26-D."""
    p1, p2_, l1, l2 = map(np.radians, (lat1, lat2, lon1, lon2))
    a = (np.sin((p2_ - p1) / 2.0) ** 2
         + np.cos(p1) * np.cos(p2_) * np.sin((l2 - l1) / 2.0) ** 2)
    return 2.0 * R_EARTH_KM * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))


def axis_separations_km(lat_i, lon_i, lat_j, lon_j):
    """North-south and east-west separations in km for the Conley (1999) axis
    product. The east-west arm is scaled by cos(mean latitude), the standard
    local-tangent approximation."""
    dns = R_EARTH_KM * np.radians(lat_j - lat_i)
    dew = (R_EARTH_KM * np.radians(lon_j - lon_i)
           * np.cos(np.radians(0.5 * (lat_i + lat_j))))
    return dns, dew


def validate_distance_engine(m):
    """Spot-check haversine against the WGS84 ellipsoid geodesic (pyproj.Geod)
    on interpretable pairs, and assert the unit guard."""
    from pyproj import Geod
    geod = Geod(ellps="WGS84")
    lat = m["lat"].to_numpy(); lon = m["lon"].to_numpy()
    cty = m["county"].to_numpy(); st = m["state_fips"].to_numpy()
    fips = m["fips"].to_numpy()

    def _pick(mask_i, mask_j, want, require=None, cap=500):
        """The pair from two masks whose haversine distance is closest to *want*,
        optionally constrained to lie inside one county or to straddle two."""
        ii, jj = np.flatnonzero(mask_i), np.flatnonzero(mask_j)
        if not len(ii) or not len(jj):
            return None
        rng = np.random.default_rng(7)
        ii = rng.permutation(ii)[:cap]
        jj = rng.permutation(jj)[:cap]
        D = haversine_km(lat[ii][:, None], lon[ii][:, None], lat[jj], lon[jj])
        same = cty[ii][:, None] == cty[jj][None, :]
        bad = D <= 0
        if require == "same_county":
            bad |= ~same
        elif require == "diff_county":
            bad |= same
        obj = np.where(bad, np.inf, np.abs(D - want))
        if not np.isfinite(obj).any():
            return None
        a, b = np.unravel_index(np.argmin(obj), D.shape)
        return int(ii[a]), int(jj[b])

    conus = ~np.isin(st, ["02", "15"])
    c0 = m["county"].value_counts().index[0]          # the largest county
    cases = [
        ("same county, adjacent tracts",
         _pick(cty == c0, cty == c0, 3.0, "same_county")),
        # nearest cross-county pair anywhere in CONUS: two tracts that touch the
        # same county line, which county clustering treats as independent
        ("different counties, ~5 km apart",
         _pick(conus, conus, 5.0, "diff_county", cap=1500)),
        ("different counties, ~50 km apart",
         _pick(conus, conus, 50.0, "diff_county", cap=1500)),
        ("distant States (CA-NY)", _pick(st == "06", st == "36", 4000.0)),
        ("Alaska internal", _pick(st == "02", st == "02", 500.0)),
        ("Hawaii internal", _pick(st == "15", st == "15", 200.0)),
        ("Hawaii to CONUS", _pick(st == "15", st == "06", 4000.0)),
        ("Alaska to CONUS", _pick(st == "02", st == "53", 2500.0))]

    rows = []
    for label, pr in cases:
        if pr is None:
            continue
        i, j = pr
        hv = float(haversine_km(lat[i], lon[i], lat[j], lon[j]))
        _, _, gd_m = geod.inv(lon[i], lat[i], lon[j], lat[j])
        gd = gd_m / 1000.0
        rows.append({"case": label, "fips_i": fips[i], "fips_j": fips[j],
                     "lat_i": lat[i], "lon_i": lon[i], "lat_j": lat[j],
                     "lon_j": lon[j], "haversine_km": hv,
                     "wgs84_geodesic_km": gd, "abs_diff_km": abs(hv - gd),
                     "rel_diff_pct": 100.0 * abs(hv - gd) / max(gd, 1e-9),
                     "same_county": bool(cty[i] == cty[j]),
                     "same_state": bool(st[i] == st[j])})
    out = pd.DataFrame(rows)
    out["units"] = "kilometres"
    out["engine"] = f"haversine, R = {R_EARTH_KM} km (IUGG mean radius)"
    out["reference"] = "pyproj.Geod(ellps='WGS84').inv (ellipsoidal geodesic)"
    out["note"] = "DIAGNOSTIC ONLY"
    return out


# =====================================================================
# THE CHUNKED SPATIAL PASS   (Sections 10, 12, 21)
# =====================================================================
# A dense 64,015 x 64,015 weight matrix would be 32.8 GB. Instead the pairs are
# enumerated in row blocks by a BallTree radius query under the haversine
# metric, and every quantity that needs them -- the kernel meats, the banded
# residual covariogram, the same/different-county split -- is accumulated in a
# SINGLE pass. Nothing of size O(n^2) is ever materialised.
#
# Complexity: BallTree build O(n log n); the query is O(n log n + P) with P the
# number of returned pairs; the accumulation is O(P k) with k = 3 after FWL.

def spatial_pass(m, U, resid, cutoffs, bands, max_radius_km, pair_target,
                 kernels=None, verbose=True):
    kernels = kernels or KERNELS
    lat = m["lat"].to_numpy(float)
    lon = m["lon"].to_numpy(float)
    ccode = pd.factorize(m["county"].to_numpy())[0]
    n, k = len(lat), U.shape[1]

    t0 = time.time()
    tree = BallTree(np.radians(np.c_[lat, lon]), metric="haversine")
    t_build = time.time() - t0

    rng = np.random.default_rng(0)
    probe = rng.choice(n, min(300, n), replace=False)
    avg_nb = float(tree.query_radius(np.radians(np.c_[lat[probe], lon[probe]]),
                                     r=max_radius_km / R_EARTH_KM,
                                     count_only=True).mean())
    step = max(1, int(pair_target / max(avg_nb, 1.0)))

    meats = {(kn, L): np.zeros((k, k)) for kn in kernels for L in cutoffs}
    wsum = {(kn, L): 0.0 for kn in kernels for L in cutoffs}
    nb = len(bands) - 1
    b_cnt = np.zeros(nb); b_ee = np.zeros(nb)
    b_cnt_s = np.zeros(nb); b_ee_s = np.zeros(nb)
    n_pairs_seen = 0
    t0 = time.time()

    for lo in range(0, n, step):
        idx = np.arange(lo, min(lo + step, n))
        ind, dst = tree.query_radius(np.radians(np.c_[lat[idx], lon[idx]]),
                                     r=max_radius_km / R_EARTH_KM,
                                     return_distance=True)
        cnts = np.fromiter((len(a) for a in ind), int, len(ind))
        rows = np.repeat(idx, cnts)
        cols = np.concatenate(ind)
        d = np.concatenate(dst) * R_EARTH_KM
        n_pairs_seen += len(d)
        dns, dew = axis_separations_km(lat[rows], lon[rows], lat[cols], lon[cols])
        Ur, Uc = U[rows], U[cols]

        for kn, (kf, _f, _s, _r) in kernels.items():
            for L in cutoffs:
                sup = ((np.abs(dns) < L) & (np.abs(dew) < L)
                       if kn == "conley1999_axis_product" else d <= L)
                if not sup.any():
                    continue
                w = kf(d[sup], L, dns[sup], dew[sup])
                meats[(kn, L)] += (Ur[sup] * w[:, None]).T @ Uc[sup]
                wsum[(kn, L)] += float(w.sum())

        # banded residual covariogram, i != j only, measured out to bands[-1]
        off = (rows != cols) & (d <= bands[-1])
        if off.any():
            bi = np.digitize(d[off], bands[1:-1], right=True)
            ee = resid[rows[off]] * resid[cols[off]]
            sm = ccode[rows[off]] == ccode[cols[off]]
            b_cnt += np.bincount(bi, minlength=nb)
            b_ee += np.bincount(bi, weights=ee, minlength=nb)
            b_cnt_s += np.bincount(bi[sm], minlength=nb)
            b_ee_s += np.bincount(bi[sm], weights=ee[sm], minlength=nb)
        if verbose and (lo // step) % 10 == 0:
            print(f"    rows {lo:>7,}/{n:,}  pairs so far {n_pairs_seen/1e6:8.1f}M"
                  f"  {time.time()-t0:6.1f}s", flush=True)

    return {"meats": meats, "wsum": wsum, "b_cnt": b_cnt, "b_ee": b_ee,
            "b_cnt_same": b_cnt_s, "b_ee_same": b_ee_s, "bands": bands,
            "n_pairs_seen": int(n_pairs_seen), "chunk_rows": step,
            "avg_neighbours_at_max_radius": avg_nb, "tree_build_s": t_build,
            "pass_seconds": time.time() - t0, "max_radius_km": max_radius_km}


def band_table(sp, resid, county):
    """Empirical residual covariogram by distance band.

    The final ">500 km" row is not searched for: it is obtained EXACTLY by
    complement, using sum_ij e_i e_j = (sum_i e_i)^2 over all n^2 ordered pairs
    and the same identity within counties. That gives the far field without a
    second pass and without truncating it at the search radius."""
    bands = sp["bands"]
    n = len(resid)
    tot_all = float(resid.sum()) ** 2 - float((resid ** 2).sum())
    n_all = float(n) ** 2 - n
    g = pd.DataFrame({"e": resid, "c": county}).groupby("c")["e"]
    s, sz = g.sum().to_numpy(), g.size().to_numpy()
    tot_same = float((s ** 2).sum()) - float((resid ** 2).sum())
    n_same = float((sz.astype(float) ** 2).sum()) - n

    rows = []
    for b in range(len(bands) - 1):
        rows.append({"band_km": f"{bands[b]:g}-{bands[b+1]:g}",
                     "lo_km": bands[b], "hi_km": bands[b + 1],
                     "n_pairs": sp["b_cnt"][b], "sum_ee": sp["b_ee"][b],
                     "n_pairs_same_county": sp["b_cnt_same"][b],
                     "sum_ee_same_county": sp["b_ee_same"][b]})
    rows.append({"band_km": f">{bands[-1]:g}", "lo_km": bands[-1],
                 "hi_km": float("inf"),
                 "n_pairs": n_all - sp["b_cnt"].sum(),
                 "sum_ee": tot_all - sp["b_ee"].sum(),
                 "n_pairs_same_county": n_same - sp["b_cnt_same"].sum(),
                 "sum_ee_same_county": tot_same - sp["b_ee_same"].sum()})
    t = pd.DataFrame(rows)
    var = float((resid ** 2).mean())
    t["n_pairs_diff_county"] = t["n_pairs"] - t["n_pairs_same_county"]
    t["sum_ee_diff_county"] = t["sum_ee"] - t["sum_ee_same_county"]
    for tag in ("", "_same_county", "_diff_county"):
        c, s_ = t[f"n_pairs{tag}"], t[f"sum_ee{tag}"]
        t[f"mean_ee{tag}"] = np.where(c > 0, s_ / np.where(c > 0, c, 1), np.nan)
        t[f"corr{tag}"] = t[f"mean_ee{tag}"] / var
    t["share_pairs_same_county"] = np.where(
        t["n_pairs"] > 0, t["n_pairs_same_county"] / t["n_pairs"].replace(0, np.nan), np.nan)
    t["resid_variance_denominator"] = var
    # Beyond ~150 km a "same county" pair means one of the few enormous western
    # counties and Alaskan boroughs, so those cells rest on a handful of pairs.
    # Flagged rather than dropped: the count is the reader's warning.
    t["same_county_cell_thin"] = t["n_pairs_same_county"] < 10_000
    t["statistic"] = ("mean cross-product of B1 OLS residuals over ordered tract "
                      "pairs in the band; corr = that divided by mean(e^2)")
    t["note"] = "DIAGNOSTIC ONLY - descriptive, NOT a bandwidth-selection rule"
    return t


def boundary_table(sp, resid, county, cutoffs):
    """Cumulative same- vs different-county composition of the neighbour set at
    each radial cutoff, plus the residual association on each side of the line."""
    bands = sp["bands"]
    rows = []
    for L in cutoffs:
        j = int(np.searchsorted(np.asarray(bands[1:]), L, side="left") + 1)
        c = sp["b_cnt"][:j].sum(); cs = sp["b_cnt_same"][:j].sum()
        e = sp["b_ee"][:j].sum(); es = sp["b_ee_same"][:j].sum()
        cd, ed = c - cs, e - es
        rows.append({"cutoff_km": L, "n_neighbour_pairs": c,
                     "n_same_county": cs, "n_diff_county": cd,
                     "share_same_county": cs / c if c else np.nan,
                     "share_crossing_county_line": cd / c if c else np.nan,
                     "mean_ee_same_county": es / cs if cs else np.nan,
                     "mean_ee_diff_county": ed / cd if cd else np.nan,
                     "corr_same_county": (es / cs) / float((resid ** 2).mean()) if cs else np.nan,
                     "corr_diff_county": (ed / cd) / float((resid ** 2).mean()) if cd else np.nan})
    t = pd.DataFrame(rows)
    t["ratio_corr_diff_over_same"] = t["corr_diff_county"] / t["corr_same_county"]
    t["pairs_are"] = "ordered, i != j, excluding self-pairs"
    t["note"] = ("DIAGNOSTIC ONLY - descriptive. County clustering can represent "
                 "the same-county column and sets the other column to zero.")
    return t


# =====================================================================
# INFERENCE TABLES
# =====================================================================

def inference_row(label, cov_kind, cutoff, kernel, beta, V, i, dof, dist):
    se = float(np.sqrt(max(V[i, i], 0.0)))
    b = float(beta[i])
    crit = (stats.norm.ppf(0.975) if dist == "normal" else stats.t.ppf(0.975, dof))
    tv = b / se if se > 0 else np.nan
    p = (2 * stats.norm.sf(abs(tv)) if dist == "normal"
         else 2 * stats.t.sf(abs(tv), dof))
    return {"label": label, "covariance": cov_kind, "kernel": kernel,
            "cutoff_km": cutoff, "beta": b, "se": se,
            "ci_lo": b - crit * se, "ci_hi": b + crit * se,
            "t_or_z": tv, "reference_dist": dist, "dof": dof, "p": p,
            "ci_width": 2 * crit * se, "ci_excludes_zero": bool((b - crit * se) * (b + crit * se) > 0),
            "pct_per_10pp_poverty": 100.0 * np.expm1(10 * b)}


# =====================================================================
# NUMERICAL VALIDATION   (Section 26)
# =====================================================================

def brute_force_meat(coords, U, L, kernel):
    """Transparent O(n^2) reference implementation."""
    kf = KERNELS[kernel][0]
    lat, lon = coords[:, 0], coords[:, 1]
    D = haversine_km(lat[:, None], lon[:, None], lat[None, :], lon[None, :])
    dns, dew = axis_separations_km(lat[:, None], lon[:, None], lat[None, :], lon[None, :])
    W = kf(D, L, dns, dew)
    return (U * 1.0).T @ (W @ U)


def validation_tests(m, fw, full, sp, cutoffs, resid, county):
    """The mandatory checks A-F. Every row carries its own pass criterion."""
    out = []
    U, A, beta = fw["U"], fw["A"], fw["beta"]
    rng = np.random.default_rng(11)

    # --- F: coefficient invariance --------------------------------------
    bf = full["beta"][1:4]
    out.append({"test": "F_coefficient_invariance",
                "what": "FWL core beta vs full-design beta (State FE in the design)",
                "statistic": float(np.max(np.abs(bf - beta))),
                "criterion": "max |diff| < 1e-10", "units": "log points",
                "passed": bool(np.max(np.abs(bf - beta)) < 1e-10)})
    rf = full["y"] - full["X"] @ full["beta"]
    out.append({"test": "F_residual_invariance",
                "what": "FWL residuals vs full-design residuals",
                "statistic": float(np.max(np.abs(rf - fw["resid"]))),
                "criterion": "max |diff| < 1e-9", "units": "log points",
                "passed": bool(np.max(np.abs(rf - fw["resid"])) < 1e-9)})

    # --- FWL covariance equivalence on the county-cluster meat -----------
    cm, G = cluster_meat(U, county)
    n, kk = full["n"], full["k"]
    adj = (G / (G - 1)) * ((n - 1) / (n - kk))
    V_fwl = A @ cm @ A * adj
    se_fwl = np.sqrt(np.diag(V_fwl))
    se_full = np.sqrt(np.diag(full["cov"]))[1:4]
    out.append({"test": "FWL_equals_full_design_cluster_SE",
                "what": "county-cluster SE of the 3 core coefficients: FWL route "
                        "vs full 54-column design",
                "statistic": float(np.max(np.abs(se_fwl / se_full - 1.0))),
                "criterion": "max relative difference < 1e-10", "units": "ratio-1",
                "passed": bool(np.max(np.abs(se_fwl / se_full - 1.0)) < 1e-10)})

    # --- A: cutoff -> 0 collapses to the heteroskedasticity-only sandwich -
    hc0 = U.T @ U
    tiny = spatial_pass(m.iloc[:4000], U[:4000], resid[:4000], [1e-9], [0.0, 1e-9],
                        1e-6, 10_000, kernels={PRIMARY_KERNEL: KERNELS[PRIMARY_KERNEL]},
                        verbose=False)
    hc0s = U[:4000].T @ U[:4000]
    dA = float(np.max(np.abs(tiny["meats"][(PRIMARY_KERNEL, 1e-9)] - hc0s))
               / max(np.max(np.abs(hc0s)), 1e-300))
    out.append({"test": "A_zero_cutoff_equals_HC0_meat",
                "what": "spatial meat at L -> 0 vs sum_i u_i u_i' (HC0 meat), "
                        "first 4,000 tracts",
                "statistic": dA, "criterion": "max relative |diff| < 1e-12",
                "units": "relative", "passed": bool(dA < 1e-12)})

    # --- B: sparse vs brute force on a small synthetic set ---------------
    ns = 400
    lats = 34.0 + rng.normal(0, 1.2, ns)
    lons = -118.0 + rng.normal(0, 1.2, ns)
    Us = rng.normal(size=(ns, 3))
    sm = pd.DataFrame({"lat": lats, "lon": lons,
                       "county": rng.integers(0, 9, ns).astype(str)})
    es = rng.normal(size=ns)
    for kn in KERNELS:
        Lb = 120.0
        sp_s = spatial_pass(sm, Us, es, [Lb], [0.0, Lb], Lb * np.sqrt(2), 100_000,
                            kernels={kn: KERNELS[kn]}, verbose=False)
        bmt = brute_force_meat(np.c_[lats, lons], Us, Lb, kn)
        rel = float(np.max(np.abs(sp_s["meats"][(kn, Lb)] - bmt))
                    / max(np.max(np.abs(bmt)), 1e-300))
        out.append({"test": f"B_sparse_vs_bruteforce[{kn}]",
                    "what": f"chunked BallTree meat vs dense O(n^2) reference, "
                            f"n=400 synthetic, L={Lb:g} km",
                    "statistic": rel, "criterion": "max relative |diff| < 1e-12",
                    "units": "relative", "passed": bool(rel < 1e-12)})

    # --- C: ordering invariance -----------------------------------------
    perm = rng.permutation(ns)
    sp_p = spatial_pass(sm.iloc[perm].reset_index(drop=True), Us[perm], es[perm],
                        [120.0], [0.0, 120.0], 120.0 * np.sqrt(2), 100_000,
                        kernels={PRIMARY_KERNEL: KERNELS[PRIMARY_KERNEL]}, verbose=False)
    sp_o = spatial_pass(sm, Us, es, [120.0], [0.0, 120.0], 120.0 * np.sqrt(2),
                        100_000, kernels={PRIMARY_KERNEL: KERNELS[PRIMARY_KERNEL]},
                        verbose=False)
    relC = float(np.max(np.abs(sp_p["meats"][(PRIMARY_KERNEL, 120.0)]
                               - sp_o["meats"][(PRIMARY_KERNEL, 120.0)]))
                 / max(np.max(np.abs(sp_o["meats"][(PRIMARY_KERNEL, 120.0)])), 1e-300))
    out.append({"test": "C_row_order_invariance",
                "what": "meat after a random row permutation vs original order",
                "statistic": relC, "criterion": "max relative |diff| < 1e-12",
                "units": "relative", "passed": bool(relC < 1e-12)})

    # --- D: coordinate-unit guard ---------------------------------------
    # One degree of latitude is ~111 km. An implementation that fed DEGREES to a
    # kilometre-scaled kernel, or forgot the radian conversion, fails this.
    d1 = float(haversine_km(40.0, -100.0, 41.0, -100.0))
    d_deg = float(np.hypot(1.0, 0.0))
    ok_units = (110.0 < d1 < 112.0) and abs(d1 - d_deg) > 100
    out.append({"test": "D_coordinate_unit_guard",
                "what": "haversine(40N,100W -> 41N,100W); a degrees-as-km bug "
                        "would return ~1 instead of ~111",
                "statistic": d1, "criterion": "110 < km < 112 and clearly != 1",
                "units": "km", "passed": bool(ok_units)})
    lat_ok = bool(m["lat"].abs().max() <= 90 and m["lon"].abs().max() <= 180)
    out.append({"test": "D_coordinates_are_degrees",
                "what": "|lat| <= 90 and |lon| <= 180 for every sample tract",
                "statistic": float(m["lat"].abs().max()),
                "criterion": "max |lat| <= 90", "units": "degrees", "passed": lat_ok})

    # --- E: symmetry and PSD of every reported covariance ----------------
    for (kn, L), M in sp["meats"].items():
        V = A @ M @ A
        asym = float(np.max(np.abs(V - V.T)) / max(np.max(np.abs(V)), 1e-300))
        ev = np.linalg.eigvalsh(0.5 * (V + V.T))
        mn = float(ev.min()); mx = float(ev.max())
        out.append({"test": f"E_symmetry[{kn}@{L:g}km]",
                    "what": "max |V - V'| relative to max |V|",
                    "statistic": asym, "criterion": "< 1e-10", "units": "relative",
                    "passed": bool(asym < 1e-10)})
        out.append({"test": f"E_psd_min_eigenvalue[{kn}@{L:g}km]",
                    "what": "smallest eigenvalue of the symmetrised covariance; "
                            "negative would mean an invalid variance",
                    "statistic": mn, "criterion": ">= -1e-12 * max eigenvalue",
                    "units": "eigenvalue", "passed": bool(mn >= -1e-12 * max(mx, 1e-300))})
        out.append({"test": f"E_variances_positive[{kn}@{L:g}km]",
                    "what": "all diagonal variances strictly positive",
                    "statistic": float(np.min(np.diag(V))), "criterion": "> 0",
                    "units": "variance", "passed": bool(np.min(np.diag(V)) > 0)})
    t = pd.DataFrame(out)
    t["note"] = "DIAGNOSTIC ONLY"
    return t


# =====================================================================
# DISTANCE STRUCTURE   (Section 11)
# =====================================================================

def distance_structure(m):
    lat = m["lat"].to_numpy(float)
    lon = m["lon"].to_numpy(float)
    tree = BallTree(np.radians(np.c_[lat, lon]), metric="haversine")
    dd, _ = tree.query(np.radians(np.c_[lat, lon]), k=2)
    nn = dd[:, 1] * R_EARTH_KM

    # exact within-county pairwise distances (capped for the few huge counties)
    rng = np.random.default_rng(3)
    wc, diam = [], []
    for _c, g in m.groupby("county"):
        if len(g) < 2:
            continue
        gi = g if len(g) <= 1200 else g.iloc[rng.permutation(len(g))[:1200]]
        la, lo_ = gi["lat"].to_numpy(), gi["lon"].to_numpy()
        D = haversine_km(la[:, None], lo_[:, None], la[None, :], lo_[None, :])
        iu = np.triu_indices(len(gi), 1)
        v = D[iu]
        wc.append(v.mean()); diam.append(v.max())
    wc = np.asarray(wc); diam = np.asarray(diam)

    def q(a, name, unit="km"):
        return {"measure": name, "unit": unit, "n": int(len(a)),
                "mean": float(np.mean(a)), "p25": float(np.percentile(a, 25)),
                "median": float(np.median(a)), "p75": float(np.percentile(a, 75)),
                "p90": float(np.percentile(a, 90)), "p95": float(np.percentile(a, 95)),
                "p99": float(np.percentile(a, 99)), "max": float(np.max(a))}

    rows = [q(nn, "nearest-neighbour distance (tract to nearest other tract)"),
            q(wc, "county mean within-county tract-pair distance"),
            q(diam, "county maximum within-county tract-pair distance (diameter)")]
    t = pd.DataFrame(rows)
    t["note"] = ("DIAGNOSTIC ONLY - describes the physical scale of the design; "
                 "NOT a bandwidth-selection rule")
    return t, nn, wc, diam


# =====================================================================
# INDEPENDENT SOFTWARE CROSS-CHECK   (Section 27)
# =====================================================================
# No spatial-HAC-for-OLS routine exists in this environment: PySAL's spreg
# (spreg.OLS(robust='hac', gwk=...), the established Python implementation of
# the Kelejian-Prucha estimator) is NOT installed, and nothing was installed to
# make it appear. What IS installed is libpysal, which builds distance kernel
# weights through an entirely separate code path -- its own KD-tree, its own
# arc-distance routine, its own triangular-kernel arithmetic. Cross-checking the
# weights and the resulting meat against it therefore exercises everything this
# script does spatially, on a subsample small enough for a dense weight matrix.

def software_crosscheck(m, U, A, se_county, states=("09", "44", "34", "10"),
                        cutoffs=(25.0, 50.0)):
    from libpysal.weights import Kernel
    import libpysal

    rows = []
    for stt in states:
        sel = np.flatnonzero(m["state_fips"].to_numpy() == stt)
        if len(sel) < 50:
            continue
        sm = m.iloc[sel].reset_index(drop=True)
        Us = U[sel]
        for L in cutoffs:
            try:
                W = Kernel(np.c_[sm["lon"].to_numpy(), sm["lat"].to_numpy()],
                           bandwidth=L, fixed=True, function="triangular",
                           distance_metric="arc", radius=R_EARTH_KM).full()[0]
            except Exception as exc:
                # libpysal 4.15 raises inside _eval_kernel when a point has no
                # neighbour but itself inside the bandwidth. Recorded, not hidden.
                rows.append({"package": "libpysal", "version": libpysal.__version__,
                             "subsample_state_fips": stt, "n_subsample": len(sel),
                             "cutoff_km": L, "status": f"libpysal error: {exc}",
                             "materially_different": False})
                continue
            meat_ext = Us.T @ W @ Us
            sp_s = spatial_pass(sm, Us, np.zeros(len(sm)), [L], [0.0, L],
                                L, 2_000_000,
                                kernels={PRIMARY_KERNEL: KERNELS[PRIMARY_KERNEL]},
                                verbose=False)
            meat_own = sp_s["meats"][(PRIMARY_KERNEL, L)]
            denom = max(np.max(np.abs(meat_ext)), 1e-300)
            se_ext = np.sqrt(np.diag(A @ meat_ext @ A))
            se_own = np.sqrt(np.diag(A @ meat_own @ A))
            rows.append({
                "package": "libpysal", "version": libpysal.__version__,
                "function": "libpysal.weights.Kernel(function='triangular', "
                            "fixed=True, distance_metric='arc')",
                "implements": "w_ij = 1 - d_ij/L for d_ij <= L, arc distance",
                "assumptions": "same sphere radius passed explicitly "
                               f"({R_EARTH_KM} km) so only the IMPLEMENTATION "
                               "differs; libpysal uses its own KD-tree and an "
                               "eps=1.0000001 inclusion tolerance",
                "subsample_state_fips": stt, "n_subsample": len(sel),
                "cutoff_km": L, "kernel": PRIMARY_KERNEL, "status": "compared",
                "max_abs_meat_diff": float(np.max(np.abs(meat_ext - meat_own))),
                "max_rel_meat_diff": float(np.max(np.abs(meat_ext - meat_own)) / denom),
                "max_rel_se_diff": float(np.max(np.abs(se_ext / se_own - 1.0))),
                "n_nonzero_weights_libpysal": int((W > 0).sum()),
                "materially_different": bool(
                    np.max(np.abs(meat_ext - meat_own)) / denom > 1e-8)})
    t = pd.DataFrame(rows)
    t["scope"] = ("state subsamples only - a dense n x n weight matrix is "
                  "impossible at n = 64,015, so the cross-check validates the "
                  "weights and meat construction, not the full-sample run")
    t["note"] = "DIAGNOSTIC ONLY"
    return t


# =====================================================================
# PART-1 LOGIT FEASIBILITY REVIEW   (Section 24) - REVIEW ONLY
# =====================================================================

def part1_feasibility():
    rows = [
        {"item": "estimator",
         "finding": "binomial logit, poverty_pct + log_owner_occ + flood_eal + State FE, "
                    "county-clustered (scripts/sq4_d1_final_parsimonious.py logit_fit)"},
        {"item": "can the spatial-HAC principle be applied at all",
         "finding": "YES IN PRINCIPLE. Logit is an M-estimator with observation-level "
                    "score s_i(b) = x_i (y_i - mu_i); the Conley/Kelejian-Prucha "
                    "argument is stated for GMM/moment conditions, and the logit score "
                    "IS a moment condition, so the same kernel-weighted meat applies."},
        {"item": "exact sandwich that would be required",
         "finding": "V = H^-1 [ sum_i sum_j K(d_ij; L) s_i s_j' ] H^-1, with "
                    "s_i = x_i (y_i - mu_i), mu_i = Lambda(x_i'b), and the bread "
                    "H = sum_i mu_i (1 - mu_i) x_i x_i' (the observed/expected "
                    "information, which coincide for canonical-link logit). This is "
                    "NOT the OLS formula with residuals swapped in: the bread is the "
                    "information matrix, not (X'X)^-1."},
        {"item": "primary methodological source for the nonlinear case",
         "finding": "Conley (1999) develops the estimator for GMM generally, so the "
                    "moment-based extension is in the original source rather than "
                    "improvised. Applied M-estimator statements: Conley (2008), "
                    "'Spatial Econometrics', New Palgrave Dictionary of Economics; "
                    "Kelejian & Prucha (2007) is stated for a vector of sample moments "
                    "and so also covers it."},
        {"item": "additional condition specific to logit",
         "finding": "The State-FE logit is estimated jointly (no FWL analogue exists "
                    "for a nonlinear model), so the spatial meat must be formed on the "
                    "FULL 54-column score matrix. That is a 54 x 54 accumulation over "
                    "the same ~0.5 x 10^9 neighbour pairs - roughly 18x the OLS cost "
                    "here, feasible but not free."},
        {"item": "can the current stack implement it correctly",
         "finding": "TECHNICALLY YES: the same BallTree pass and the same kernels "
                    "would serve; statsmodels GLM exposes the score contributions and "
                    "the Hessian. No package in this environment (statsmodels 0.14.6, "
                    "linearmodels absent) ships a spatial-HAC covariance for GLM, so it "
                    "would be a bespoke implementation."},
        {"item": "numerical validation available",
         "finding": "PARTIAL. The cutoff -> 0 case must reproduce the GLM's own "
                    "heteroskedasticity-robust sandwich, which statsmodels can produce "
                    "(cov_type='HC0'), and the county-cluster limit must reproduce "
                    "cov_type='cluster'. Those two independent anchors exist; a "
                    "third-party spatial-HAC-for-logit cross-check does NOT exist in "
                    "this environment."},
        {"item": "PSD status",
         "finding": "Inherits the OLS situation exactly: guaranteed only for the "
                    "Conley (1999) axis-product kernel; the radial Bartlett and uniform "
                    "kernels would again need a numerical eigenvalue check."},
        {"item": "reported quantity is an APE, not a coefficient",
         "finding": "The Part-1 headline is an average partial effect obtained by the "
                    "delta method on the covariance. A spatial-HAC covariance would "
                    "propagate through the SAME delta-method gradient unchanged, so no "
                    "new formula is needed there - but the APE gradient itself is "
                    "estimated, and its own sampling variation is ignored under "
                    "clustering today and would remain ignored."},
        {"item": "VERDICT",
         "finding": "REQUIRES METHODS WORK - NOT IMPLEMENTED HERE. The methodology is "
                    "established and the formula is identified above, but implementing "
                    "it inside this diagnostic would mean shipping a bespoke nonlinear "
                    "covariance estimator with no independent implementation to check "
                    "it against, which Section 24 forbids. It is a well-defined piece "
                    "of work, not a blocked one."}]
    t = pd.DataFrame(rows)
    t["status"] = "REVIEW ONLY - NO PART-1 SPATIAL COVARIANCE COMPUTED"
    t["note"] = "DIAGNOSTIC ONLY"
    return t


def bootstrap_feasibility():
    rows = [
        {"item": "what the existing combined interval does",
         "finding": "The final D1 combined +10pp poverty association resamples WHOLE "
                    "COUNTIES with replacement and re-estimates both parts inside every "
                    "draw. UNCHANGED by this diagnostic."},
        {"item": "conceptual flag (required by Section 25)",
         "finding": "County-block resampling allows dependence within counties but does "
                    "not directly preserve arbitrary local correlation across adjacent "
                    "county boundaries: two tracts 5 km apart in different counties are "
                    "resampled independently, so any dependence between them is not "
                    "carried into the replicate distribution."},
        {"item": "would a spatial-block bootstrap be a theoretical alternative",
         "finding": "YES. Established sources exist - the overlapping/moving spatial "
                    "block bootstrap of Lahiri (2003, 'Resampling Methods for Dependent "
                    "Data', Springer, ch. 12) and Bester, Conley & Hansen (2011, J. "
                    "Econometrics 165(2):137-151) on cluster covariance estimators for "
                    "dependent data, which motivates blocks defined by CONTIGUOUS "
                    "GEOGRAPHIC REGIONS rather than administrative units."},
        {"item": "what it would require",
         "finding": "A geographic block construction that is not the county: e.g. "
                    "square kilometre-grid tiles of side ~2L, or a k-means/quadtree "
                    "partition of the tract points into compact blocks of comparable "
                    "size, resampled with replacement. Block size becomes a second "
                    "bandwidth-like choice and would need its own sensitivity grid."},
        {"item": "VERDICT",
         "finding": "FEASIBILITY NOTE ONLY - NOT IMPLEMENTED, NOT RECOMMENDED WITHOUT "
                    "AUTHOR APPROVAL. The existing bootstrap is untouched."}]
    t = pd.DataFrame(rows)
    t["note"] = "DIAGNOSTIC ONLY"
    return t


# =====================================================================
# FIGURE   (Section 28)
# =====================================================================

def make_figure(bt, pov, bd, moran_I, path):
    fig, ax = plt.subplots(1, 3, figsize=(16.5, 5.4))

    # ---- Panel A: residual association by distance ----
    a = ax[0]
    b = bt[np.isfinite(bt["corr"])].copy()
    # bands are ordered categories of unequal width; a distance axis would put
    # five of the six points in the left tenth of the panel
    mid = np.arange(len(b), dtype=float)
    a.axhline(0, color=GREY, lw=.8, ls=":")
    a.plot(mid, b["corr"], "o-", color=ACC, lw=1.8, ms=6, label="all pairs")
    # same-county cells beyond ~150 km rest on a few thousand pairs inside a
    # handful of enormous counties; plotting them would read as a trend
    thin = b["same_county_cell_thin"].to_numpy()
    a.plot(np.where(thin, np.nan, mid), np.where(thin, np.nan, b["corr_same_county"]),
           "s--", color=GRN, lw=1.4, ms=5, label="same county")
    a.plot(mid[thin], b["corr_same_county"].to_numpy()[thin], "s", color=GRN,
           ms=4, mfc="none", alpha=.45, label="same county (thin cell, <10k pairs)")
    a.plot(mid, b["corr_diff_county"], "^--", color=ACC2, lw=1.4, ms=5,
           label="different county")
    a.set_xticks(mid)
    a.set_xticklabels(b["band_km"], fontsize=8.5)
    a.set_xlabel("tract-pair distance band (km)")
    a.set_ylabel("mean $e_i e_j$ / mean $e_i^2$")
    a.set_title("A. Residual association by distance\n"
                f"county-block Moran's I = {moran_I:.4f}", fontsize=10.5)
    a.legend(fontsize=8, frameon=False)
    a.grid(alpha=.25, lw=.5)
    for xi, nn_ in zip(mid, b["n_pairs"]):
        a.text(xi, a.get_ylim()[0], f"{nn_/1e6:,.0f}M", ha="center", va="bottom",
               fontsize=6.5, color=GREY, rotation=90)

    # ---- Panel B: poverty SE / CI across covariance estimators ----
    a = ax[1]
    lab = pov["label"].tolist()
    ypos = np.arange(len(pov))[::-1]
    cols = [ACC2 if "county-clustered" in s else PUR if "State-clustered" in s
            else ACC for s in lab]
    a.axvline(0, color=GREY, lw=.8, ls=":")
    for yy, (_, r), c in zip(ypos, pov.iterrows(), cols):
        a.plot([r["ci_lo"], r["ci_hi"]], [yy, yy], color=c, lw=2.4, solid_capstyle="butt")
        a.plot(r["beta"], yy, "o", color=c, ms=5.5)
    a.set_yticks(ypos)
    a.set_yticklabels(lab, fontsize=8)
    a.set_xlabel("poverty_pct coefficient, 95% CI (log points per pp)")
    a.set_title("B. Same point estimate, alternative covariances\n"
                "(no significance stars)", fontsize=10.5)
    a.grid(axis="x", alpha=.25, lw=.5)
    for yy, (_, r) in zip(ypos, pov.iterrows()):
        a.text(r["ci_hi"] + 0.0004, yy, f"SE {r['se']:.5f}", va="center",
               fontsize=7.2, color=GREY)
    a.set_xlim(pov["ci_lo"].min() - 0.002, pov["ci_hi"].max() + 0.004)

    # ---- Panel C: share of neighbour pairs crossing county lines ----
    a = ax[2]
    x = np.arange(len(bd))
    a.bar(x, bd["share_same_county"], color=GRN, label="same county", width=.62)
    a.bar(x, bd["share_crossing_county_line"], bottom=bd["share_same_county"],
          color=ACC2, label="crosses a county line", width=.62)
    for xi, v in zip(x, bd["share_crossing_county_line"]):
        a.text(xi, 1.012, f"{v:.1%}", ha="center", fontsize=8, color=ACC2)
    a.set_xticks(x)
    a.set_xticklabels([f"{int(v)} km" for v in bd["cutoff_km"]])
    a.set_ylim(0, 1.09)
    a.set_xlabel("spatial cutoff L")
    a.set_ylabel("share of neighbour pairs")
    a.set_title("C. What county clustering cannot represent\n"
                "composition of the neighbour set", fontsize=10.5)
    a.legend(fontsize=8, frameon=False, loc="lower right")
    a.grid(axis="y", alpha=.25, lw=.5)

    fig.suptitle("SQ4 D1 - spatial inference sensitivity of the FINAL Part-2 B1 model "
                 "(identical coefficients throughout)", fontsize=12, y=1.005)
    fig.tight_layout()
    fig.text(.5, -.015, TAG, ha="center", fontsize=9, color=ACC2, weight="bold")
    fig.savefig(path, dpi=170, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"  Saved figure: {os.path.relpath(path, _ROOT)}")


# =====================================================================
# MAIN
# =====================================================================

def main():
    os.makedirs(TAB, exist_ok=True)
    os.makedirs(FIG, exist_ok=True)
    T0 = time.time()
    print("=" * 88)
    print("SQ4 D1 - SPATIAL INFERENCE DIAGNOSTIC")
    print("  county-clustered vs spatial-HAC covariance for the IDENTICAL B1 fit")
    print("=" * 88)

    # ---------------- 1. repository baseline --------------------------
    def _git(*a):
        return subprocess.run(["git", *a], cwd=_ROOT, capture_output=True,
                              text=True).stdout.strip()
    head = _git("log", "-1", "--format=%H|%s").split("|")
    base = pd.DataFrame([{
        "branch": _git("rev-parse", "--abbrev-ref", "HEAD"), "head": head[0],
        "subject": head[1] if len(head) > 1 else "",
        "status_short": _git("status", "--short").replace("\n", " ; "),
        "diff_stat_tracked": _git("diff", "--stat") or "(clean)",
        "python": sys.version.split()[0], "executable": sys.executable,
        "numpy": np.__version__, "pandas": pd.__version__,
        "timestamp": pd.Timestamp.now().isoformat(timespec="seconds"),
        "note": "DIAGNOSTIC ONLY - no commits, no canonical writes"}])
    print(f"\nbranch {base.at[0,'branch']} | HEAD {base.at[0,'head'][:10]} "
          f"| python {base.at[0,'python']}")
    _save(base, "d1_spatial_repository_baseline.csv")

    # ---------------- 2. sample ---------------------------------------
    p1, p2 = build_sample()
    county = p2["county"].to_numpy()
    n, G = len(p2), p2["county"].nunique()
    print(f"\nSAMPLE  Part1 {len(p1):,} | Part2 {n:,} tracts | {G:,} counties "
          f"| {p2['state_fips'].nunique()} States")
    assert n == 64015, f"expected 64,015 Part-2 tracts, got {n:,}"
    assert G == 2927, f"expected 2,927 county clusters, got {G:,}"

    # Tie the rebuilt sample back to the FINAL parsimonious D1 audit rather than
    # only to two round numbers: the covariate list is read from that script's
    # own SPECS, and n / clusters from the accounting CSV it wrote.
    fp = _load_script("sq4_d1_final_parsimonious.py", "_sp_fp")
    acc_path = os.path.join(_ROOT, "output", "tables", "sq4", "diagnostics",
                            "d1_final", "d1_final_sample_accounting.csv")
    tie = {"core_covariates_here": ",".join(CORE),
           "core_covariates_in_d1_final": ",".join(fp.SPECS["B1"]),
           "covariates_match": CORE == fp.SPECS["B1"],
           "n_here": n, "n_counties_here": G}
    if os.path.exists(acc_path):
        a = pd.read_csv(acc_path).iloc[0]
        tie.update({"n_in_d1_final": int(a["part2_positive_n"]),
                    "n_counties_in_d1_final": int(a["part2_clusters"]),
                    "n_matches": n == int(a["part2_positive_n"]),
                    "clusters_match": G == int(a["part2_clusters"])})
        assert tie["n_matches"] and tie["clusters_match"], \
            "Part-2 sample disagrees with d1_final_sample_accounting.csv"
    assert tie["covariates_match"], \
        f"covariate list drifted from d1_final SPECS['B1']: {fp.SPECS['B1']}"
    tie["outcome_here"] = "log(cov_sum_y1)"
    tie["note"] = "DIAGNOSTIC ONLY - sample identity tie-out to the D1 final audit"
    _save(pd.DataFrame([tie]), "d1_spatial_sample_tieout.csv")
    print(f"  tie-out to d1_final: covariates {tie['covariates_match']}, "
          f"n {tie.get('n_matches')}, clusters {tie.get('clusters_match')}")

    # ---------------- 3. the locked fit, both routes -------------------
    full = fit_full(p2)
    fw = fwl(p2)
    resid = fw["resid"]
    print(f"design: n={full['n']:,} k={full['k']} rank={full['rank']} "
          f"(full rank: {full['rank'] == full['k']})")
    assert full["rank"] == full["k"], "design matrix is rank deficient"
    tid = full["tidy"].set_index("term")
    print(f"\nREPRODUCTION (county-clustered, project estimator):")
    for c in CORE:
        print(f"  {c:16s} beta {tid.at[c,'coef']:+.6f}  SE {tid.at[c,'se']:.6f}  "
              f"t {tid.at[c,'t']:+8.3f}")
    b_pov = float(tid.at["poverty_pct", "coef"])
    print(f"  +10pp poverty  ->  {100*np.expm1(10*b_pov):+.4f}%   "
          f"(reference: -17.8375%)")
    assert abs(b_pov - (-0.019647)) < 5e-6, f"poverty beta {b_pov} != reference"
    assert abs(100 * np.expm1(10 * b_pov) - (-17.837487)) < 1e-3, "semi-elasticity drift"

    cm, Gc = cluster_meat(fw["U"], county)
    adj_c = (Gc / (Gc - 1)) * ((n - 1) / (n - full["k"]))
    V_cty = fw["A"] @ cm @ fw["A"] * adj_c
    sm, Gs = cluster_meat(fw["U"], p2["state_fips"].to_numpy())
    adj_s = (Gs / (Gs - 1)) * ((n - 1) / (n - full["k"]))
    V_st = fw["A"] @ sm @ fw["A"] * adj_s
    V_hc0 = fw["A"] @ (fw["U"].T @ fw["U"]) @ fw["A"]

    ref = pd.DataFrame([
        inference_row("county-clustered (CURRENT PRIMARY)", "cluster", np.nan,
                      "-", fw["beta"], V_cty, i, Gc - 1, "t")
        for i in range(3)])
    ref["term"] = CORE
    ref["n"] = n; ref["n_counties"] = Gc; ref["n_states"] = Gs
    ref["k_full_design"] = full["k"]
    ref["se_from_full_design"] = np.sqrt(np.diag(full["cov"]))[1:4]
    ref["se_ratio_fwl_vs_full"] = ref["se"] / ref["se_from_full_design"]
    ref["r2"] = full["tidy"].attrs["r2"]
    ref["finite_sample_adj"] = f"G/(G-1)*(n-1)/(n-k) = {adj_c:.6f}"
    ref["note"] = "DIAGNOSTIC ONLY - reproduces the canonical D1 final B1 fit"
    _save(ref, "d1_spatial_county_reference.csv")

    # ---------------- 4. Moran reproduction ----------------------------
    mI, mE, mz, mp = core_stats.morans_i_block_residuals(resid, county)
    print(f"\nMORAN (county-block co-membership weights): I={mI:.5f} z={mz:.2f} "
          f"(reference 0.33569)")
    assert abs(mI - 0.33569) < 1e-4, f"Moran I {mI} != reference 0.33569"
    _save(pd.DataFrame([{
        "statistic": "block Moran's I of B1 Part-2 OLS residuals",
        "implementation": "src/core_stats.morans_i_block_residuals",
        "weights": "county CO-MEMBERSHIP, row-standardised w_ij = 1/(m_c - 1) for "
                   "i != j in county c; ZERO across counties; NOT distance-based",
        "islands": "single-tract counties retained; they enter z'z but not z'Wz, "
                   "which deflates I toward zero (conservative)",
        "p_from": "normal approximation (Cliff & Ord 1972)",
        "morans_I": mI, "expected_I": mE, "z": mz, "p": mp, "n": n, "n_counties": Gc,
        "reference_value_in_d1_final_part2_diagnostics": 0.33569,
        "interpretation": "Residual spatial dependence motivates assessing whether "
                          "inference is sensitive to allowing dependence across "
                          "county boundaries. It is NOT comparable in units to a "
                          "Conley standard error.",
        "note": "DIAGNOSTIC ONLY"}]), "d1_spatial_moran_reference.csv")

    # ---------------- 5. coordinates ----------------------------------
    print("\nCOORDINATES")
    co, src_crs = tract_points(p2)
    m, crep = validate_points(p2, co, src_crs)
    print(f"  matched {crep.at[0,'n_matched']:,}/{n:,} "
          f"({crep.at[0,'coverage_share']:.4%}) | unmatched {crep.at[0,'n_unmatched']} "
          f"| invalid {crep.at[0,'n_invalid_coordinates']} "
          f"| duplicate {crep.at[0,'n_duplicate_coordinates']} "
          f"| CT re-GEOIDed {crep.at[0,'n_ct_regeoided']}")
    assert crep.at[0, "n_unmatched"] == 0, "tracts without coordinates - do not drop"
    assert crep.at[0, "n_invalid_coordinates"] == 0
    assert crep.at[0, "n_outside_us_envelope"] == 0
    assert crep.at[0, "n_duplicate_coordinates"] == 0
    assert len(m) == n and m["fips"].is_unique
    assert (m["fips"].to_numpy() == p2["fips"].to_numpy()).all(), "row order broke"
    _save(crep, "d1_spatial_coordinate_validation.csv")

    # ---------------- 6. distance engine + structure -------------------
    dv = validate_distance_engine(m)
    print("\nDISTANCE ENGINE (haversine vs WGS84 geodesic)")
    print(dv[["case", "haversine_km", "wgs84_geodesic_km", "rel_diff_pct"]]
          .to_string(index=False, float_format=lambda v: f"{v:12,.4f}"))
    _save(dv, "d1_spatial_distance_engine_validation.csv")

    ds, nn, wc, diam = distance_structure(m)
    print("\nDISTANCE STRUCTURE (km)")
    print(ds[["measure", "p25", "median", "p75", "p90", "p95", "p99"]]
          .to_string(index=False, float_format=lambda v: f"{v:10,.2f}"))
    _save(ds, "d1_spatial_distance_summary.csv")

    # ---------------- 7. the spatial pass ------------------------------
    print(f"\nSPATIAL PASS  (BallTree/haversine, radius {MAX_RADIUS_KM:.1f} km, "
          f"chunked; no dense n x n matrix)")
    sp = spatial_pass(m, fw["U"], resid, CUTOFFS_KM, BANDS_KM, MAX_RADIUS_KM,
                      PAIR_TARGET)
    print(f"  {sp['n_pairs_seen']:,} ordered pairs enumerated in "
          f"{sp['pass_seconds']:.1f}s (chunk = {sp['chunk_rows']:,} rows, "
          f"~{sp['avg_neighbours_at_max_radius']:,.0f} neighbours/tract)")

    bt = band_table(sp, resid, county)
    print("\nRESIDUAL ASSOCIATION BY DISTANCE")
    print(bt[["band_km", "n_pairs", "corr", "corr_same_county", "corr_diff_county",
              "share_pairs_same_county"]]
          .to_string(index=False, float_format=lambda v: f"{v:14,.5f}"))
    _save(bt, "d1_spatial_residual_distance_dependence.csv")

    bd = boundary_table(sp, resid, county, CUTOFFS_KM)
    print("\nCOUNTY BOUNDARY vs PHYSICAL PROXIMITY")
    print(bd[["cutoff_km", "n_neighbour_pairs", "share_same_county",
              "share_crossing_county_line", "corr_same_county", "corr_diff_county"]]
          .to_string(index=False, float_format=lambda v: f"{v:14,.5f}"))
    _save(bd, "d1_spatial_county_boundary_pairs.csv")

    # ---------------- 8. inference tables ------------------------------
    covs = [("county-clustered (CURRENT PRIMARY)", "cluster", np.nan, "-",
             V_cty, Gc - 1, "t"),
            ("State-clustered (coarse benchmark only)", "cluster", np.nan, "-",
             V_st, Gs - 1, "t"),
            ("HC0 (no dependence, anchor)", "heteroskedastic", 0.0, "-",
             V_hc0, n - full["k"], "normal")]
    for L in CUTOFFS_KM:
        covs.append((f"Conley/SHAC {L:g} km [{PRIMARY_KERNEL}]", "spatial-HAC", L,
                     PRIMARY_KERNEL,
                     fw["A"] @ sp["meats"][(PRIMARY_KERNEL, L)] @ fw["A"],
                     n - full["k"], "normal"))

    se_c = np.sqrt(np.diag(V_cty))
    pov = pd.DataFrame([inference_row(lb, ck, L, kn, fw["beta"], V, 0, dof, dst)
                        for lb, ck, L, kn, V, dof, dst in covs])
    pov["se_ratio_vs_county"] = pov["se"] / se_c[0]
    pov["ci_width_ratio_vs_county"] = pov["ci_width"] / pov.loc[0, "ci_width"]
    pov["term"] = "poverty_pct"
    pov["n"] = n; pov["n_counties"] = Gc
    pov["convention"] = np.where(pov["covariance"] == "spatial-HAC",
                                 "V = A [sum_ij w_ij u_i u_j'] A, no dof rescaling; "
                                 "w(0)=1 so i=j enters once", "project estimator")
    pov["note"] = "DIAGNOSTIC ONLY - beta identical in every row by construction"
    assert pov["beta"].nunique() == 1, "BETA MOVED - the model or sample changed"
    print("\nPOVERTY COEFFICIENT UNDER ALTERNATIVE COVARIANCES")
    print(pov[["label", "beta", "se", "se_ratio_vs_county", "ci_lo", "ci_hi",
               "t_or_z", "p"]].to_string(index=False,
                                         float_format=lambda v: f"{v:12,.6f}"))
    _save(pov, "d1_spatial_conley_poverty.csv")

    allc = []
    for i, term in enumerate(CORE):
        for lb, ck, L, kn, V, dof, dst in covs:
            r = inference_row(lb, ck, L, kn, fw["beta"], V, i, dof, dst)
            r["term"] = term
            r["se_county_clustered"] = se_c[i]
            r["se_ratio_vs_county"] = r["se"] / se_c[i]
            allc.append(r)
    allc = pd.DataFrame(allc)
    allc["note"] = "DIAGNOSTIC ONLY - State dummy coefficients are NOT interpreted"
    print("\nSE RATIO vs COUNTY CLUSTERING, ALL CORE COEFFICIENTS")
    print(allc.pivot_table(index="label", columns="term", values="se_ratio_vs_county",
                           sort=False).to_string(float_format=lambda v: f"{v:10,.4f}"))
    _save(allc, "d1_spatial_conley_all_core_coefficients.csv")

    ks = []
    for kn, (_kf, form, srcs, role) in KERNELS.items():
        for L in CUTOFFS_KM:
            V = fw["A"] @ sp["meats"][(kn, L)] @ fw["A"]
            for i, term in enumerate(CORE):
                r = inference_row(f"{kn} {L:g} km", "spatial-HAC", L, kn,
                                  fw["beta"], V, i, n - full["k"], "normal")
                r.update({"term": term, "kernel_role": role,
                          "kernel_formula": form, "methodological_source": srcs,
                          "se_county_clustered": se_c[i],
                          "se_ratio_vs_county": r["se"] / se_c[i],
                          "sum_of_weights": sp["wsum"][(kn, L)],
                          "psd_min_eigenvalue": float(
                              np.linalg.eigvalsh(0.5 * (V + V.T)).min())})
                ks.append(r)
    ks = pd.DataFrame(ks)
    ks["note"] = "DIAGNOSTIC ONLY - two kernels are NEVER both called 'Conley SE'"
    print("\nKERNEL SENSITIVITY - poverty SE ratio vs county clustering")
    print(ks[ks["term"] == "poverty_pct"]
          .pivot_table(index="kernel", columns="cutoff_km", values="se_ratio_vs_county",
                       sort=False).to_string(float_format=lambda v: f"{v:9,.4f}"))
    _save(ks, "d1_spatial_kernel_sensitivity.csv")

    # ---------------- 9. validation -----------------------------------
    print("\nNUMERICAL VALIDATION")
    vt = validation_tests(m, fw, full, sp, CUTOFFS_KM, resid, county)
    fails = vt[~vt["passed"]]
    for _, r in vt[~vt["test"].str.startswith("E_")].iterrows():
        print(f"  [{'PASS' if r['passed'] else 'FAIL'}] {r['test']:42s} "
              f"{r['statistic']:.3e}  ({r['criterion']})")
    print(f"  [{'PASS' if vt[vt.test.str.startswith('E_')]['passed'].all() else 'FAIL'}]"
          f" E_* symmetry / PSD / positive-variance      "
          f"{int(vt.test.str.startswith('E_').sum())} checks over "
          f"{len(KERNELS)} kernels x {len(CUTOFFS_KM)} cutoffs")
    _save(vt, "d1_spatial_validation_tests.csv")
    if len(fails):
        print("\n  *** FAILING CHECKS ***")
        print(fails[["test", "statistic", "criterion"]].to_string(index=False))

    xc = software_crosscheck(m, fw["U"], fw["A"], se_c)
    print("\nINDEPENDENT SOFTWARE CROSS-CHECK (libpysal weights)")
    print(xc[["package", "version", "subsample_state_fips", "n_subsample",
              "cutoff_km", "status", "max_rel_meat_diff", "max_rel_se_diff"]]
          .to_string(index=False, float_format=lambda v: f"{v:12,.3e}"))
    assert not xc["materially_different"].any(), \
        "libpysal and the in-script weights disagree materially - STOP"
    _save(xc, "d1_spatial_software_crosscheck.csv")

    # ---------------- 10. feasibility notes ----------------------------
    p1f = part1_feasibility()
    _save(p1f, "d1_spatial_part1_feasibility.csv")
    _save(bootstrap_feasibility(), "d1_spatial_bootstrap_feasibility.csv")
    print(f"\nPART-1 SPATIAL HAC: {p1f.iloc[-1]['finding'].split('.')[0]}")

    # ---------------- 11. figure --------------------------------------
    make_figure(bt, pov, bd, mI,
                os.path.join(FIG, "sq4_d1_spatial_inference_sensitivity.png"))

    # ---------------- 12. decision-card inputs -------------------------
    cn = pov[pov["covariance"] == "spatial-HAC"]
    card = pd.DataFrame([{
        "coefficient_model_changed": "NO",
        "poverty_beta": float(pov.loc[0, "beta"]),
        "county_cluster_se": float(pov.loc[0, "se"]),
        "conley_se_min": float(cn["se"].min()), "conley_se_max": float(cn["se"].max()),
        "se_ratio_min": float(cn["se_ratio_vs_county"].min()),
        "se_ratio_max": float(cn["se_ratio_vs_county"].max()),
        "any_ci_crosses_zero": bool((~pov["ci_excludes_zero"]).any()),
        "all_ci_negative": bool((pov["ci_hi"] < 0).all()),
        "max_abs_t": float(pov["t_or_z"].abs().max()),
        "min_abs_t": float(pov["t_or_z"].abs().min()),
        "share_pairs_crossing_county_at_50km": float(
            bd.loc[bd["cutoff_km"] == 50.0, "share_crossing_county_line"].iloc[0]),
        "share_pairs_crossing_county_at_100km": float(
            bd.loc[bd["cutoff_km"] == 100.0, "share_crossing_county_line"].iloc[0]),
        "morans_I_county_block": mI,
        "all_validation_tests_passed": bool(vt["passed"].all()),
        "part1_spatial_hac": "REQUIRES METHODS WORK - NOT IMPLEMENTED",
        "combined_bootstrap_modified": "NO",
        "note": "DIAGNOSTIC ONLY - the agent recommends, the author decides"}])
    _save(card, "d1_spatial_decision_card.csv")

    print(f"\n{'='*88}\nDONE in {time.time()-T0:.1f}s - "
          f"{len(os.listdir(TAB))} tables in {os.path.relpath(TAB, _ROOT)}")
    print("NO canonical outputs written. NO commits. Coefficient model UNCHANGED.")
    print("=" * 88)


if __name__ == "__main__":
    main()
