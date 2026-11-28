"""Sentinel-1 before/after change score (ROUTE-1, item 8).

Geocodes two same-orbit GRD VV COGs with their GCPs onto one lon/lat grid, converts them to dB,
and scores change = clip(|after_dB - before_dB| / FULL_DB, 0, 1) after a 9x9 intensity mean (speckle).
Then writes s1_change into verdict/scenario_routes.json for each segment (edge midpoint, REAL DATA).
Usage: python verdict/s1_change.py before_vv.tiff after_vv.tiff [--bbox 27.7 45.38 28.12 45.70]
"""
import argparse
import json
import os
import pickle

import numpy as np
import rasterio
from rasterio.transform import from_bounds
from rasterio.warp import Resampling, reproject
from scipy.ndimage import uniform_filter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RES = 0.0002   # ~20 m at 45N, GRD is 10 m pixels
WIN = 9
FULL_DB = 6.0  # a 6 dB drop or rise counts as full change (open-water floods drop VV by more)


def geocode(path, bbox):
    x0, y0, x1, y1 = bbox
    w, h = int((x1 - x0) / RES), int((y1 - y0) / RES)
    dst = np.zeros((h, w), np.float32)
    with rasterio.open(path) as s:
        gcps, crs = s.gcps
        reproject(rasterio.band(s, 1), dst, gcps=gcps, src_crs=crs, dst_crs="EPSG:4326",
                  dst_transform=from_bounds(x0, y0, x1, y1, w, h), resampling=Resampling.average, dst_nodata=0)
    return dst, from_bounds(x0, y0, x1, y1, w, h)


def to_db(dn):
    # shortcut: uncalibrated DN^2 in dB; both scenes share orbit and processing, so the offset cancels in the ratio
    with np.errstate(divide="ignore"):
        return np.where(dn > 0, 10 * np.log10(dn.astype(np.float64) ** 2), np.nan)


def change_score(before, after, drop=False):
    valid = (before > 0) & (after > 0)
    # speckle: mean intensity over WIN x WIN pixels (~180 m) before going to dB
    b = to_db(np.sqrt(uniform_filter(before.astype(np.float64) ** 2, WIN)))
    a = to_db(np.sqrt(uniform_filter(after.astype(np.float64) ** 2, WIN)))
    # drop=True scores only darkening (open water lowers VV); default scores any change
    score = np.clip(((b - a) if drop else np.abs(a - b)) / FULL_DB, 0, 1)
    score[~valid] = np.nan
    return score.astype(np.float32)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--bbox", nargs=4, type=float, default=[27.7, 45.38, 28.12, 45.70])
    ap.add_argument("--drop", action="store_true", help="score only backscatter decrease (flood water)")
    ap.add_argument("--out", default=os.path.join(ROOT, "data", "build", "s1_change.tif"))
    a = ap.parse_args()

    # self-check: same image -> zero change, a 10x amplitude drop (20 dB) -> full change
    t = np.full((10, 10), 100, np.uint16)
    assert np.nanmax(change_score(t, t)) == 0 and np.nanmin(change_score(t, (t // 10).astype(np.uint16))) == 1

    before, tr = geocode(a.before, a.bbox)
    after, _ = geocode(a.after, a.bbox)
    score = change_score(before, after, a.drop)
    assert np.isfinite(score).mean() > 0.5, "scenes barely overlap the bbox: check footprint"
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with rasterio.open(a.out, "w", driver="GTiff", height=score.shape[0], width=score.shape[1], count=1,
                       dtype="float32", crs="EPSG:4326", transform=tr, nodata=np.nan, compress="deflate") as d:
        d.write(score, 1)
    print(f"{a.out}: valid {np.isfinite(score).mean():.0%}, mean {np.nanmean(score):.2f}, "
          f">0.5 {np.nanmean(score > 0.5):.1%}")

    # sample at each scenario segment's edge midpoint
    scn_path = os.path.join(HERE, "scenario_routes.json")
    scn = json.load(open(scn_path, encoding="utf-8"))
    G = pickle.load(open(os.path.join(ROOT, "data", "build", "walk_galati.pkl"), "rb"))  # own build output
    segs = scn["segments"] if isinstance(scn, dict) else scn
    for s in segs:
        u, v = s["edge"]
        lon = (G.nodes[u]["x"] + G.nodes[v]["x"]) / 2
        lat = (G.nodes[u]["y"] + G.nodes[v]["y"]) / 2
        r, c = rasterio.transform.rowcol(tr, lon, lat)
        win = score[max(r - 2, 0):r + 3, max(c - 2, 0):c + 3]
        val = float(np.nanmean(win)) if np.isfinite(win).any() else None
        s["s1_change"] = None if val is None else round(val, 3)
        s["s1_label"] = "REAL DATA"
        print(s["id"], s["s1_change"])
    with open(scn_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(scn, fh, indent=1)
