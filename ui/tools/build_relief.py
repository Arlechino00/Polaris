"""Build the console's shaded relief (ui/public/terrain/relief.png) from the committed GLO-30 grid (elev.bin).

GLO-30 is a surface model: roofs and tree crowns stand 10-30 m proud of the ground, and a plain hillshade of it is mostly
roof noise. So the grid is first opened (grey erosion then dilation) with a disc about 300 m across, which removes blocks
of flats and tree clumps but keeps the Danube bluff and the terraces (an opening keeps any slope wider than its disc),
then smoothed ~45 m, upsampled 3x and shaded from the north-west at 4x vertical exaggeration.
The PNG is transparent where the ground is flat: slopes facing away from the light are navy chart ink at up to 34 %
alpha, slopes facing it are white at up to 24 %, so land cover and the buff chart land show through.
It covers terrain.json's bbox exactly (north-west corner first), for a MapLibre image source.
Data: Copernicus DEM GLO-30 (see terrain.json for the attribution). Label on screen: REAL DATA.
Usage: python ui/tools/build_relief.py [ui/public/terrain]   (after build_terrain.py, which rewrites terrain.json)
Needs: numpy, scipy, Pillow.
"""
import json
import math
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

INK = (18, 50, 74)    # navy chart ink, #12324A
UP = 3                # upsample factor: smoother shading edges at street zoom
EXAG = 4.0            # vertical exaggeration: 90 m of relief over 12 km is otherwise invisible
AZ, ALT = 315, 45     # light from the north-west, the cartographic convention
SHADOW, LIGHT = 0.34, 0.24  # alpha ceilings


def disc(r):
    y, x = np.ogrid[-r:r + 1, -r:r + 1]
    return x * x + y * y <= r * r


def ground(z):
    """Surface model to a smooth bare-ground estimate: open away roofs and crowns, then blur."""
    opened = ndimage.grey_opening(z, footprint=disc(6))  # 6 cells: ~130 m east-west, ~185 m north-south radius
    return ndimage.gaussian_filter(opened, sigma=1.5)


def shade(z, dx, dy):
    """Hillshade minus the flat-ground value: negative faces away from the light, positive faces it."""
    gy, gx = np.gradient(z, dy, dx)  # rows run north to south
    nx, ny, nz = -EXAG * gx, EXAG * gy, np.ones_like(z)  # surface normal, x east, y north
    n = np.sqrt(nx * nx + ny * ny + nz * nz)
    az, alt = math.radians(AZ), math.radians(ALT)
    lx, ly, lz = math.cos(alt) * math.sin(az), math.cos(alt) * math.cos(az), math.sin(alt)
    return (nx * lx + ny * ly + nz * lz) / n - lz


def rgba(d):
    """Shade delta to RGBA: ink shadow, white light, clear on the flat."""
    a_dark = np.clip(-d * 1.6, 0, SHADOW)
    a_lite = np.clip(d * 1.8, 0, LIGHT)
    out = np.zeros(d.shape + (4,), np.uint8)
    dark = a_dark >= a_lite
    out[dark, :3] = INK
    out[~dark, :3] = 255
    out[..., 3] = np.round(np.maximum(a_dark, a_lite) * 255)
    return out


def main(folder):
    with open(os.path.join(folder, "terrain.json"), encoding="utf-8") as fh:
        t = json.load(fh)
    w, h = t["width"], t["height"]
    raw = np.fromfile(os.path.join(folder, "elev.bin"), dtype="<i2").reshape(h, w).astype("float64")
    raw[raw == t["nodata"]] = np.nan
    z = np.where(np.isnan(raw), np.nanmedian(raw), raw) / 10  # decimetres to metres
    west, south, east, north = t["bbox"]
    lat = math.radians((south + north) / 2)
    dx = (east - west) / w * 111320 * math.cos(lat) / UP
    dy = (north - south) / h * 110574 / UP
    g = ndimage.zoom(ground(z), UP, order=3)
    img = rgba(shade(g, dx, dy))
    out = os.path.join(folder, "relief.png")
    Image.fromarray(img).save(out, optimize=True)
    t["relief"] = {"file": "relief.png", "size": [img.shape[1], img.shape[0]], "exaggeration": EXAG, "light": [AZ, ALT],
                   "method": "grey opening r=6 cells, gaussian 1.5 cells, x3 cubic upsample, ink/white alpha hillshade",
                   "label": "REAL DATA"}
    with open(os.path.join(folder, "terrain.json"), "w", encoding="utf-8") as fh:
        json.dump(t, fh, indent=1, ensure_ascii=False)
    print(f"{out}: {img.shape[1]}x{img.shape[0]}, {os.path.getsize(out)} bytes")


if __name__ == "__main__":
    # self-check: flat ground is clear, a south-east-facing slope is in shadow, a 10 m roof on flat ground is opened away
    flat = np.zeros((20, 20))
    assert np.allclose(shade(flat, 30, 30), 0)
    ramp = np.tile(np.linspace(40, 0, 20), (20, 1)).T + np.tile(np.linspace(40, 0, 20), (20, 1))  # falls to the SE
    assert (shade(ramp, 30, 30)[5:15, 5:15] < 0).all()
    roof = flat.copy()
    roof[9:11, 9:11] = 10
    assert ground(roof).max() < 0.5
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join("ui", "public", "terrain"))
