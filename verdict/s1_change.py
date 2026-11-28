"""Sentinel-1 before/after change score (ROUTE-1, item 8).

Geocodes two same-orbit GRD VV COGs with their GCPs onto one lon/lat grid, converts them to dB,
and scores change = clip(|after_dB - before_dB| / full_db, 0, 1) after a 9x9 intensity mean (speckle).
With --cal, uses the scene calibration XMLs and exports the unsmoothed after-scene sigma0 in dB.
Then writes s1_change into verdict/scenario_routes.json for each segment (edge midpoint, REAL DATA).
Usage: python verdict/s1_change.py before_vv.tiff after_vv.tiff [--bbox 27.7 45.38 28.12 45.70]
"""
import argparse
import json
import os
import pickle
from xml.etree import ElementTree as ET

import numpy as np
import rasterio
from rasterio.control import GroundControlPoint
from rasterio.io import MemoryFile
from rasterio.transform import from_bounds
from rasterio.warp import Resampling, reproject
from scipy.ndimage import uniform_filter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RES = 0.0002   # ~20 m at 45N, GRD is 10 m pixels
WIN = 9
FULL_DB = 6.0
CAL_STEP = 16
BUILD = os.path.join(ROOT, "data", "build")


def intensity_vrt(source, gcps, crs):
    # GDAL evaluates the square as it reads source blocks for the warp.
    vrt = ET.Element("VRTDataset", rasterXSize=str(source.width), rasterYSize=str(source.height))
    points = ET.SubElement(vrt, "GCPList", Projection=crs.to_wkt())
    for g in gcps:
        ET.SubElement(points, "GCP", Id=g.id, Pixel=str(g.col), Line=str(g.row),
                      X=str(g.x), Y=str(g.y), Z=str(g.z or 0))
    band = ET.SubElement(vrt, "VRTRasterBand", dataType="Float32", band="1")
    ET.SubElement(band, "NoDataValue").text = "0"
    mapped = ET.SubElement(band, "ComplexSource")
    ET.SubElement(mapped, "SourceFilename").text = os.path.abspath(source.name)
    for name, value in (("SourceBand", "1"), ("NODATA", "0"), ("Exponent", "2"),
                        ("SrcMin", "0"), ("SrcMax", "65535"),
                        ("DstMin", "0"), ("DstMax", str(65535 ** 2))):
        ET.SubElement(mapped, name).text = value
    return MemoryFile(ET.tostring(vrt), ext=".vrt")


def coarse_calibration(path, shape):
    vectors = ET.parse(path).findall(".//calibrationVector")
    lines = [int(v.findtext("line")) for v in vectors]
    rows, cols = [np.arange(0, size, CAL_STEP) + (CAL_STEP - 1) / 2 for size in shape]
    by_line = []
    for v in vectors:
        pixels = np.fromstring(v.findtext("pixel"), sep=" ", dtype=int)
        sigma = np.fromstring(v.findtext("sigmaNought"), sep=" ")
        by_line.append(np.interp(cols, pixels, sigma))
    a = np.empty((len(rows), len(cols)), dtype=np.float32)
    for col, values in enumerate(np.asarray(by_line).T):
        a[:, col] = np.interp(rows, lines, values)
    return np.square(a, out=a)


def calibrate_sigma0(intensity, a_squared):
    return np.divide(intensity, a_squared, out=np.zeros_like(intensity), where=a_squared > 0)


def geocode(path, bbox, calibration=None):
    x0, y0, x1, y1 = bbox
    w, h = int((x1 - x0) / RES), int((y1 - y0) / RES)
    transform = from_bounds(x0, y0, x1, y1, w, h)
    dst = np.zeros((h, w), np.float32)
    with rasterio.open(path) as s:
        gcps, crs = s.gcps
        target = dict(src_crs=crs, dst_crs="EPSG:4326", dst_transform=transform, dst_nodata=0)
        if calibration is None:
            reproject(rasterio.band(s, 1), dst, gcps=gcps, resampling=Resampling.average, **target)
            return np.square(dst, dtype=np.float64), transform

        with intensity_vrt(s, gcps, crs) as vrt, vrt.open() as intensity:
            reproject(rasterio.band(intensity, 1), dst, gcps=gcps, resampling=Resampling.average, **target)
        a_squared = coarse_calibration(calibration, s.shape)
        coarse_gcps = [GroundControlPoint(row=g.row / CAL_STEP, col=g.col / CAL_STEP,
                                         x=g.x, y=g.y, z=g.z) for g in gcps]
        dst_a_squared = np.zeros_like(dst)
        reproject(a_squared, dst_a_squared, gcps=coarse_gcps, resampling=Resampling.bilinear, **target)
    return calibrate_sigma0(dst, dst_a_squared), transform


def to_db(intensity):
    log_intensity = np.full_like(intensity, np.nan)
    np.log10(intensity, out=log_intensity, where=intensity > 0)
    return 10 * log_intensity


def change_score(before, after, drop=False, full_db=FULL_DB):
    valid = (before > 0) & (after > 0)
    # speckle: mean intensity over WIN x WIN pixels (~180 m) before going to dB
    b = to_db(uniform_filter(before, WIN, output=np.float64))
    a = to_db(uniform_filter(after, WIN, output=np.float64))
    # drop=True scores only darkening (open water lowers VV); default scores any change
    score = np.clip(((b - a) if drop else np.abs(a - b)) / full_db, 0, 1)
    score[~valid] = np.nan
    return score.astype(np.float32)


WATER_HI, WATER_LO = -12.0, -18.0  # dB: score 0 at -12, 0.5 at -15, 1 at -18 (EMSR758: -15 dB holds 52% flooded vs 20% dry)


def water_score(after):
    """Open-water score from calibrated after-scene sigma0 (needs --cal). Water is dark in VV."""
    db = to_db(uniform_filter(after, WIN, output=np.float64))
    score = np.clip((WATER_HI - db) / (WATER_HI - WATER_LO), 0, 1)
    score[~(after > 0)] = np.nan
    return score.astype(np.float32)


def write_raster(path, data, transform, **tags):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with rasterio.open(path, "w", driver="GTiff", height=data.shape[0], width=data.shape[1], count=1,
                       dtype="float32", crs="EPSG:4326", transform=transform, nodata=np.nan, compress="deflate") as d:
        d.write(data, 1)
        d.update_tags(**tags)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--bbox", nargs=4, type=float, default=[27.7, 45.38, 28.12, 45.70])
    ap.add_argument("--drop", action="store_true", help="score only backscatter decrease (flood water)")
    ap.add_argument("--cal", nargs=2, metavar=("BEFORE_XML", "AFTER_XML"), help="calibrate intensity to sigma0")
    ap.add_argument("--full-db", type=float, default=FULL_DB, help="change in dB that maps to score 1 (default: 6)")
    ap.add_argument("--mode", choices=["change", "water"], default="change",
                    help="change: before/after dB change; water: dark after-scene sigma0 (flood default, needs --cal)")
    ap.add_argument("--out", default=os.path.join(BUILD, "s1_change.tif"))
    a = ap.parse_args()
    if not np.isfinite(a.full_db) or a.full_db <= 0:
        ap.error("--full-db must be finite and positive")
    if a.mode == "water" and not a.cal:
        ap.error("--mode water needs --cal (absolute sigma0)")

    # self-check: same image -> zero change, a 10x amplitude drop (20 dB) -> full change
    dn = np.full((10, 10), 100, dtype=np.float32)
    power = np.square(dn)
    assert np.nanmax(change_score(power, power)) == 0 and np.nanmin(change_score(power, power / 100)) == 1
    np.testing.assert_allclose(calibrate_sigma0(power, np.full_like(power, 25)), (dn / 5) ** 2)
    assert np.allclose(water_score(np.full((10, 10), 10 ** -1.5)), 0.5)  # -15 dB -> 0.5

    before_xml, after_xml = a.cal or (None, None)
    before, tr = geocode(a.before, a.bbox, before_xml)
    after, _ = geocode(a.after, a.bbox, after_xml)
    score = water_score(after) if a.mode == "water" else change_score(before, after, a.drop, a.full_db)
    assert np.isfinite(score).mean() > 0.5, "scenes barely overlap the bbox: check footprint"
    if a.cal:
        write_raster(os.path.join(BUILD, "s1_after_sigma0_db.tif"), to_db(after), tr, UNITS="dB")
    tags = {"MODE": a.mode, "CALIBRATED": "YES" if a.cal else "NO"}
    if a.mode == "change":
        tags["FULL_DB"] = a.full_db
    write_raster(a.out, score, tr, **tags)
    print(f"{a.out}: valid {np.isfinite(score).mean():.0%}, mean {np.nanmean(score):.2f}, "
          f">0.5 {np.nanmean(score > 0.5):.1%}")

    # sample at each scenario segment's edge midpoint
    scn_path = os.path.join(HERE, "scenario_routes.json")
    scn = json.load(open(scn_path, encoding="utf-8"))
    G = pickle.load(open(os.path.join(BUILD, "walk_galati.pkl"), "rb"))  # own build output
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
