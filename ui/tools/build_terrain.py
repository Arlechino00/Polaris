"""Build the console's offline terrain layer from Copernicus DEM GLO-30 (ui/public/terrain/).

Source: Copernicus DEM GLO-30, public on AWS Open Data (no account), 1x1 degree COG tiles:
  https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_N45_00_E028_00_DEM/Copernicus_DSM_COG_10_N45_00_E028_00_DEM.tif
  (and ..._E027_00_DEM for the west edge of the bbox)
GLO-30 is a surface model: it includes buildings and trees, so values under a block are roof height, not ground.

Writes, for the bbox 27.96-28.12 E, 45.39-45.48 N:
  hillshade.png  RGBA, ink shadows on transparent, for a MapLibre image source (label: ESTIMATED, surface model)
  elev.bin       little-endian int16 decimetres, row-major from the north-west corner (point lookups in the browser)
  terrain.json   bbox, size, units, source, attribution
Usage: python ui/tools/build_terrain.py <dem.tif> [<dem.tif> ...] --out ui/public/terrain
Needs: numpy, rasterio, pillow.
"""
import argparse
import json
import math
import os

import numpy as np
import rasterio
from rasterio.merge import merge
from rasterio.windows import from_bounds
from PIL import Image

BBOX = (27.96, 45.39, 28.12, 45.48)  # W, S, E, N
ATTRIBUTION = ("Copernicus DEM GLO-30: © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 "
               "provided under COPERNICUS by the European Union and ESA")


def load(paths):
    srcs = [rasterio.open(p) for p in paths]
    data, transform = merge(srcs, bounds=BBOX)
    nodata = srcs[0].nodata
    z = data[0].astype("float64")
    if nodata is not None:
        z[z == nodata] = np.nan
    return z, transform


def hillshade(z, transform, az=315.0, alt=45.0):
    lat = math.radians((BBOX[1] + BBOX[3]) / 2)
    dx = abs(transform.a) * 111320 * math.cos(lat)  # metres per pixel, east
    dy = abs(transform.e) * 110570                  # metres per pixel, north
    zf = np.where(np.isnan(z), np.nanmean(z), z)
    gy, gx = np.gradient(zf, dy, dx)
    slope = np.arctan(np.hypot(gx, gy))
    aspect = np.arctan2(-gx, gy)
    a, h = math.radians(az), math.radians(alt)
    shade = np.sin(h) * np.cos(slope) + np.cos(h) * np.sin(slope) * np.cos(a - aspect)
    return np.clip(shade, 0, 1), np.degrees(slope)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dems", nargs="+")
    ap.add_argument("--out", default=os.path.join("ui", "public", "terrain"))
    a = ap.parse_args()
    z, transform = load(a.dems)
    shade, slope = hillshade(z, transform)
    os.makedirs(a.out, exist_ok=True)

    # ink shadows only: flat ground is fully transparent, so the chart paper stays clean
    flat = math.sin(math.radians(45))
    dark = np.clip((flat - shade) / flat, 0, 1)
    rgba = np.zeros(z.shape + (4,), dtype=np.uint8)
    rgba[..., 0], rgba[..., 1], rgba[..., 2] = 0x12, 0x32, 0x4A
    rgba[..., 3] = (dark * 150).astype(np.uint8)
    img = Image.fromarray(rgba)  # uint8 HxWx4 is RGBA
    img = img.resize((img.width * 3, img.height * 3), Image.BILINEAR)  # smoother at street zoom
    img.save(os.path.join(a.out, "hillshade.png"), optimize=True)

    dm = np.where(np.isnan(z), -32768, np.round(z * 10)).astype("<i2")
    dm.tofile(os.path.join(a.out, "elev.bin"))
    h, w = z.shape
    # the merged grid's own extent (pixel edges), which can differ from BBOX by under one pixel
    west, north = transform.c, transform.f
    east, south = west + w * transform.a, north + h * transform.e
    meta = {"bbox": [west, south, east, north], "width": w, "height": h, "units": "decimetres", "nodata": -32768,
            "source": "Copernicus DEM GLO-30 (surface model, includes buildings)", "label": "ESTIMATED",
            "attribution": ATTRIBUTION,
            "elev_m": [round(float(np.nanmin(z)), 1), round(float(np.nanmax(z)), 1)],
            "slope_deg_p95": round(float(np.nanpercentile(slope, 95)), 1)}
    with open(os.path.join(a.out, "terrain.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=1, ensure_ascii=False)
    print(json.dumps(meta))


if __name__ == "__main__":
    # self-check: a plane tilted east gives uniform slope and no NaN
    zz = np.tile(np.arange(10, dtype="float64") * 3, (10, 1))
    t = rasterio.transform.from_bounds(0, 0, 10 * 30 / 111320, 10 * 30 / 110570, 10, 10)
    s, sl = hillshade(zz, t)
    assert not np.isnan(s).any() and abs(sl[5, 5] - math.degrees(math.atan(0.1 / math.cos(math.radians((BBOX[1] + BBOX[3]) / 2)) * 1))) < 6
    main()
