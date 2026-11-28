"""UI-1: Galileo EWSS/CAMF alert-ellipse audit for the officer console.

Reads the cordon (IFACE-3 hazard.geojson) and population blocks (blocks.geojson), computes the CAMF main
ellipse the alert would carry, and writes data/ui/alert_ellipse.json for the console:
  codes A12-A16, the decoded ellipse, a ring for drawing, km2, people alerted outside the cordon, blocks missed.
It never sends anything: RO-ALERT and EWSS stay with the authority.

CAMF (EWSS-CAMF, in force, sec. 3.6 and appendix A12-A16), as read from the spec PDF:
  A12 lat 16 bits  lat = -90 + i*180/(2^16-1);  A13 lon 17 bits  lon = -180 + i*360/(2^17-1)
  A14/A15 semi-axes 5 bits, log scale from Lmin = pi*R_E/(sqrt2*(2^16-1)) = 0.21620 km to 2500 km
  A16 azimuth 6 bits, -90 + i*180/64 deg, measured from East to the major axis, positive toward North
  "the ellipse that contains the entire polygon area and that has the smallest area"
Method: Khachiyan minimum-volume enclosing ellipse for the centre, snap the centre to the grid, then search all
64 azimuth x 32 axis codes for the smallest ellipse that still contains the polygon, checked on decoded values.
shortcut: local azimuthal-equidistant frame on a sphere; the receiver's own frame is not specified (UNVERIFIED).
shortcut: block membership by centroid; area-weighted population needs real block outlines (GHSL) first.
shortcut: no B1 resolution refinement yet (it would cut the 35 % axis step to about 4 %).

Usage: python3 agent/camf_ellipse.py [--in data/out] [--out data/ui/alert_ellipse.json]
"""
import argparse
import json
import math
import os
from datetime import datetime, timezone

R_KM = 6371.0088
L_MIN = math.pi * 6378.137 / (math.sqrt(2) * (2**16 - 1))
L_MAX = 2500.0
AXES = [10 ** (math.log10(L_MIN) + i / 31 * (math.log10(L_MAX) - math.log10(L_MIN))) for i in range(32)]
AZ = [-90 + i * 180 / 64 for i in range(64)]


# ---------------------------------------------------------------- local metric frame (km)
def fwd(lat0, lon0, lat, lon):
    p0, p, dl = math.radians(lat0), math.radians(lat), math.radians(lon - lon0)
    cc = max(-1.0, min(1.0, math.sin(p0) * math.sin(p) + math.cos(p0) * math.cos(p) * math.cos(dl)))
    c = math.acos(cc)
    k = 1.0 if c < 1e-12 else c / math.sin(c)
    return (R_KM * k * math.cos(p) * math.sin(dl),
            R_KM * k * (math.cos(p0) * math.sin(p) - math.sin(p0) * math.cos(p) * math.cos(dl)))


def inv(lat0, lon0, x, y):
    rho = math.hypot(x, y)
    if rho < 1e-12:
        return lat0, lon0
    c, p0 = rho / R_KM, math.radians(lat0)
    lat = math.asin(math.cos(c) * math.sin(p0) + y * math.sin(c) * math.cos(p0) / rho)
    lon = math.radians(lon0) + math.atan2(x * math.sin(c), rho * math.cos(p0) * math.cos(c) - y * math.sin(p0) * math.sin(c))
    return math.degrees(lat), math.degrees(lon)


# ---------------------------------------------------------------- geometry
def densify(ring, step_deg=0.002):
    """Extra vertices on long edges (~200 m) so straight lon/lat edges stay inside after projection."""
    out = []
    for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
        n = max(1, math.ceil(math.hypot(x2 - x1, y2 - y1) / step_deg))
        out += [(x1 + (x2 - x1) * t / n, y1 + (y2 - y1) * t / n) for t in range(n)]
    return out


def hull(pts):
    """Andrew's monotone chain convex hull."""
    pts = sorted(set(pts))
    if len(pts) < 3:
        return pts
    cross = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]


def area_km2(pts):
    return abs(sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]))) / 2


def in_polygon(pt, ring):
    x, y, hit = pt[0], pt[1], False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            hit = not hit
    return hit


def inv3(m):
    a, b, c, d, e, f, g, h, i = m[0][0], m[0][1], m[0][2], m[1][0], m[1][1], m[1][2], m[2][0], m[2][1], m[2][2]
    det = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)
    return [[(e * i - f * h) / det, (c * h - b * i) / det, (b * f - c * e) / det],
            [(f * g - d * i) / det, (a * i - c * g) / det, (c * d - a * f) / det],
            [(d * h - e * g) / det, (b * g - a * h) / det, (a * e - b * d) / det]]


def mvee(pts, tol=1e-9, max_iter=20000):
    """Khachiyan's algorithm in 2D. Returns centre c and 2x2 A with (x-c)^T A (x-c) <= 1 for all points."""
    n, d = len(pts), 2
    q = [(x, y, 1.0) for x, y in pts]
    u = [1.0 / n] * n
    for _ in range(max_iter):
        X = [[sum(u[k] * q[k][r] * q[k][s] for k in range(n)) for s in range(3)] for r in range(3)]
        Xi = inv3(X)
        M = [sum(q[k][r] * Xi[r][s] * q[k][s] for r in range(3) for s in range(3)) for k in range(n)]
        j = max(range(n), key=M.__getitem__)
        step = (M[j] - d - 1) / ((d + 1) * (M[j] - 1))
        nu = [(1 - step) * w for w in u]
        nu[j] += step
        moved = math.sqrt(sum((a - b) ** 2 for a, b in zip(nu, u)))
        u = nu
        if moved < tol:
            break
    cx = sum(w * p[0] for w, p in zip(u, pts))
    cy = sum(w * p[1] for w, p in zip(u, pts))
    sxx = sum(w * p[0] * p[0] for w, p in zip(u, pts)) - cx * cx
    sxy = sum(w * p[0] * p[1] for w, p in zip(u, pts)) - cx * cy
    syy = sum(w * p[1] * p[1] for w, p in zip(u, pts)) - cy * cy
    det = sxx * syy - sxy * sxy
    A = [[syy / det / d, -sxy / det / d], [-sxy / det / d, sxx / det / d]]
    r = max(A[0][0] * (x - cx) ** 2 + 2 * A[0][1] * (x - cx) * (y - cy) + A[1][1] * (y - cy) ** 2 for x, y in pts)
    s = max(r, 1.0)  # Khachiyan is approximate: inflate so every point is inside
    return (cx, cy), [[A[0][0] / s, A[0][1] / s], [A[1][0] / s, A[1][1] / s]]


def rot(x, y, az_deg):
    t = math.radians(az_deg)
    return x * math.cos(t) + y * math.sin(t), -x * math.sin(t) + y * math.cos(t)


def inside_ellipse(dec, lat, lon):
    x, y = fwd(dec["lat"], dec["lon"], lat, lon)
    xr, yr = rot(x, y, dec["az_deg"])
    return (xr / dec["a_km"]) ** 2 + (yr / dec["b_km"]) ** 2 <= 1 + 1e-12


# ---------------------------------------------------------------- CAMF encoding
def encode(ring_ll):
    """ring_ll: closed [(lon, lat), ...]. Returns (codes, decoded, densified points)."""
    dens = densify(ring_ll)
    lat0 = sum(p[1] for p in ring_ll[:-1]) / (len(ring_ll) - 1)
    lon0 = sum(p[0] for p in ring_ll[:-1]) / (len(ring_ll) - 1)
    hull_km = hull([fwd(lat0, lon0, lat, lon) for lon, lat in dens])
    (cx, cy), _ = mvee(hull_km)
    clat, clon = inv(lat0, lon0, cx, cy)
    i12 = round((clat + 90) * (2**16 - 1) / 180)
    i13 = round((clon + 180) * (2**17 - 1) / 360)
    dlat, dlon = -90 + i12 * 180 / (2**16 - 1), -180 + i13 * 360 / (2**17 - 1)
    hull_ll = [inv(lat0, lon0, x, y) for x, y in hull_km]
    pts = [fwd(dlat, dlon, lat, lon) for lat, lon in hull_ll]
    best = None
    for k, az in enumerate(AZ):
        rp = [rot(x, y, az) for x, y in pts]
        xmax = max(abs(x) for x, _ in rp)
        for ia, a in enumerate(AXES):
            if xmax >= a:
                continue
            need_b = max(abs(y) / math.sqrt(1 - (x / a) ** 2) for x, y in rp)
            ib = next((i for i, b in enumerate(AXES) if b >= need_b * (1 + 1e-9)), None)
            if ib is None or ib > ia:  # A14 (major) >= A15 (minor)
                continue
            if best is None or a * AXES[ib] < best[0]:
                best = (a * AXES[ib], k, ia, ib)
    if best is None:
        raise ValueError("polygon needs a semi-axis above 2500 km")
    _, k, ia, ib = best
    dec = {"lat": dlat, "lon": dlon, "a_km": AXES[ia], "b_km": AXES[ib], "az_deg": AZ[k]}
    # the contract: the decoded ellipse contains every densified polygon vertex
    leaks = [p for p in dens if not inside_ellipse(dec, p[1], p[0])]
    assert not leaks, f"decoded ellipse leaks {len(leaks)} polygon points"
    return {"A12": i12, "A13": i13, "A14": ia, "A15": ib, "A16": k}, dec


def ellipse_ring(dec, n=128):
    out = []
    for i in range(n + 1):
        t = 2 * math.pi * i / n
        xr, yr = dec["a_km"] * math.cos(t), dec["b_km"] * math.sin(t)
        x, y = rot(xr, yr, -dec["az_deg"])
        lat, lon = inv(dec["lat"], dec["lon"], x, y)
        out.append([round(lon, 6), round(lat, 6)])
    return out


def audit(hazard_fc, blocks_fc):
    feat = hazard_fc["features"][0]
    ring = [tuple(c) for c in feat["geometry"]["coordinates"][0]]
    codes, dec = encode(ring)
    cordon_km2 = area_km2([fwd(dec["lat"], dec["lon"], lat, lon) for lon, lat in ring[:-1]])
    outside, missed, pop_out = [], [], 0
    for b in blocks_fc.get("features", []):
        r = b["geometry"]["coordinates"][0][:-1]
        lon, lat = sum(p[0] for p in r) / len(r), sum(p[1] for p in r) / len(r)
        in_e, in_h = inside_ellipse(dec, lat, lon), in_polygon((lon, lat), ring)
        if in_e and not in_h:
            outside.append(b["properties"]["id"])
            pop_out += b["properties"].get("pop", 0)
        if in_h and not in_e:
            missed.append(b["properties"]["id"])
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "label": feat["properties"].get("label"),
        "hazard_issued_at": feat["properties"].get("issued_at"),
        "codes": codes,
        "decoded": {k: round(v, 6) for k, v in dec.items()},
        "ring": ellipse_ring(dec),
        "cordon_km2": round(cordon_km2, 2),
        "ellipse_km2": round(math.pi * dec["a_km"] * dec["b_km"], 2),
        "pop_alerted_outside": pop_out,
        "blocks_alerted_outside": outside,
        "blocks_missed": len(missed),
        "blocks_missed_ids": missed,
        "method": "Khachiyan MVEE centre, CAMF grid snap, exhaustive 64x32 code search, checked on decoded values",
        "frame": "local azimuthal equidistant on a sphere at the decoded centre (receiver frame UNVERIFIED)",
        "membership": "block centroids",
    }


def write_atomic(path, obj):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


def self_test():
    assert abs(AXES[1] - 0.292) < 5e-4 and abs(AXES[30] - 1848.727) < 5e-3, (AXES[1], AXES[30])
    rect = [(-4, -1.5), (4, -1.5), (4, 1.5), (-4, 1.5)]  # 8 x 3 km: MVEE semi-axes are w/sqrt2, h/sqrt2
    (cx, cy), A = mvee(rect)
    assert abs(cx) < 1e-6 and abs(cy) < 1e-6
    assert abs(1 / math.sqrt(A[0][0]) - 4 * math.sqrt(2)) < 1e-3 and abs(1 / math.sqrt(A[1][1]) - 1.5 * math.sqrt(2)) < 1e-3
    lat, lon = inv(45.43, 28.05, *fwd(45.43, 28.05, 45.47, 28.11))
    assert abs(lat - 45.47) < 1e-9 and abs(lon - 28.11) < 1e-9
    # a rotated 12 x 5 km SIMULATED blob near Galati: contained after quantisation, nothing missed
    blob = [inv(45.43, 28.05, *rot(6 * math.cos(t), 2.5 * math.sin(t), -30)) for t in (i * math.pi / 20 for i in range(40))]
    ring = [(lon, lat) for lat, lon in blob] + [(blob[0][1], blob[0][0])]
    codes, dec = encode(ring)
    assert dec["a_km"] >= dec["b_km"] and 0 <= codes["A16"] < 64


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="src", default=None, help="IFACE-3 folder (default data/out, else data/out/sample)")
    ap.add_argument("--out", default=os.path.join("data", "ui", "alert_ellipse.json"))
    a = ap.parse_args()
    src = a.src or ("data/out" if os.path.exists("data/out/hazard.geojson") else "data/out/sample")
    with open(os.path.join(src, "hazard.geojson"), encoding="utf-8") as fh:
        hazard = json.load(fh)
    with open(os.path.join(src, "blocks.geojson"), encoding="utf-8") as fh:
        blocks = json.load(fh)
    res = audit(hazard, blocks)
    res["source"] = src
    write_atomic(a.out, res)
    print(f"{a.out}: ellipse {res['ellipse_km2']} km2 for a {res['cordon_km2']} km2 cordon, "
          f"{res['pop_alerted_outside']} people alerted outside, {res['blocks_missed']} blocks missed, codes {res['codes']}")


if __name__ == "__main__":
    self_test()
    main()
