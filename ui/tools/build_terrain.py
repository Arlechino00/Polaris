"""Build the console's offline terrain layer from Copernicus DEM GLO-30 (ui/public/terrain/).

Source: Copernicus DEM GLO-30, public on AWS Open Data (no account), 1x1 degree COG tiles:
  https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_N45_00_E028_00_DEM/Copernicus_DSM_COG_10_N45_00_E028_00_DEM.tif
  (and ..._E027_00_DEM for the west edge of the bbox)
GLO-30 is a surface model: it includes buildings and trees. A shaded relief of it is mostly roof noise, so the console
shows what an officer can use instead:
  contours.geojson  elevation contours every 10 m from the smoothed model (the Danube bluff reads as tight lines)
  lowground.geojson polygons of land less than LOW_M above the Danube water level (basements that flood first)
  elev.bin          little-endian int16 decimetres, row-major from the north-west corner (point lookups)
  terrain.json      bbox, size, river level, sources, attribution
Usage: python ui/tools/build_terrain.py <dem.tif> [<dem.tif> ...] --water ui/public/basemap/galati.geojson --out ui/public/terrain
Needs: numpy, rasterio, shapely, scikit-image.
"""
import argparse
import json
import math
import os

import numpy as np
import rasterio
from rasterio.features import rasterize, shapes
from shapely.geometry import mapping, shape
from skimage.morphology import remove_small_holes, remove_small_objects
from rasterio.merge import merge
from skimage.filters import gaussian
from skimage.measure import find_contours

BBOX = (27.96, 45.39, 28.12, 45.48)  # W, S, E, N
STEP_M = 10    # contour interval
LOW_M = 5      # "low ground": less than this above the river surface
ATTRIBUTION = ("Copernicus DEM GLO-30: © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 "
               "provided under COPERNICUS by the European Union and ESA")


def load(paths):
    srcs = [rasterio.open(p) for p in paths]
    data, transform = merge(srcs, bounds=BBOX)
    z = data[0].astype("float64")
    if srcs[0].nodata is not None:
        z[z == srcs[0].nodata] = np.nan
    return z, transform


def water_mask(path, shape, transform):
    with open(path, encoding="utf-8") as fh:
        fc = json.load(fh)
    geoms = [f["geometry"] for f in fc["features"] if f["properties"].get("kind") == "water"]
    return rasterize(((g, 1) for g in geoms), out_shape=shape, transform=transform, fill=0, dtype="uint8").astype(bool)


def contours(z, transform, step):
    feats = []
    lo, hi = math.ceil(np.nanmin(z) / step) * step, math.floor(np.nanmax(z) / step) * step
    for level in range(int(lo), int(hi) + 1, step):
        for c in find_contours(z, level):
            if len(c) < 6:  # drop specks: a contour this short is a roof or a tree, not ground
                continue
            coords = [[round(transform.c + (col + 0.5) * transform.a, 5), round(transform.f + (row + 0.5) * transform.e, 5)] for row, col in c[::2]]
            feats.append({"type": "Feature", "geometry": {"type": "LineString", "coordinates": coords}, "properties": {"elev": level}})
    return feats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dems", nargs="+")
    ap.add_argument("--water", required=True, help="basemap GeoJSON with kind=water polygons")
    ap.add_argument("--out", default=os.path.join("ui", "public", "terrain"))
    a = ap.parse_args()
    z, transform = load(a.dems)
    filled = np.where(np.isnan(z), np.nanmedian(z), z)
    smooth = gaussian(filled, sigma=2.0, preserve_range=True)  # ~60 m: wipes single buildings, keeps the bluff
    water = water_mask(a.water, z.shape, transform)
    river = float(np.median(filled[water])) if water.any() else float(np.nanpercentile(z, 2))
    os.makedirs(a.out, exist_ok=True)

    lines = contours(smooth, transform, STEP_M)
    with open(os.path.join(a.out, "contours.geojson"), "w", encoding="utf-8") as fh:
        json.dump({"type": "FeatureCollection", "features": lines}, fh, separators=(",", ":"))

    # low ground as clean vector polygons: specks under ~10 cells (single yards, roofs) are dropped, small holes filled
    low = (smooth - river < LOW_M) & ~water
    low = remove_small_holes(remove_small_objects(low, min_size=10), area_threshold=10)
    polys = []
    for geom, val in shapes(low.astype("uint8"), mask=low, transform=transform):
        g = shape(geom).simplify(0.0002, preserve_topology=True)  # ~15 m
        if not g.is_empty and g.area > 4e-7:
            polys.append({"type": "Feature", "geometry": mapping(g), "properties": {}})
    with open(os.path.join(a.out, "lowground.geojson"), "w", encoding="utf-8") as fh:
        json.dump({"type": "FeatureCollection", "features": polys}, fh, separators=(",", ":"))

    dm = np.where(np.isnan(z), -32768, np.round(z * 10)).astype("<i2")
    dm.tofile(os.path.join(a.out, "elev.bin"))
    h, w = z.shape
    west, north = transform.c, transform.f
    east, south = west + w * transform.a, north + h * transform.e
    meta = {"bbox": [west, south, east, north], "width": w, "height": h, "units": "decimetres", "nodata": -32768,
            "river_m": round(river, 1), "low_m": LOW_M, "step_m": STEP_M, "contours": len(lines),
            "low_share": round(float(low.mean()), 3), "low_polygons": len(polys),
            "source": "Copernicus DEM GLO-30 (surface model, includes buildings), smoothed 60 m", "label": "ESTIMATED",
            "attribution": ATTRIBUTION, "elev_m": [round(float(np.nanmin(z)), 1), round(float(np.nanmax(z)), 1)]}
    with open(os.path.join(a.out, "terrain.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=1, ensure_ascii=False)
    print(json.dumps(meta))


if __name__ == "__main__":
    # self-check: a 0-40 m ramp gives contours at 10, 20, 30 and a low-ground band only at the bottom
    ramp = np.tile(np.linspace(0, 40, 50), (20, 1))
    t = rasterio.transform.from_bounds(0, 0, 0.01, 0.004, 50, 20)
    assert {10, 20, 30} <= {f["properties"]["elev"] for f in contours(ramp, t, 10)}
    main()
