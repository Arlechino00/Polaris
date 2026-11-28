"""LAND-1 #1: slope and low ground at each candidate site, from Copernicus DEM GLO-30 (REAL DATA).

Reads the grid the console already ships (ui/public/terrain/, built by ui/tools/build_terrain.py):
  elev.bin           int16 decimetres, row-major from the north-west corner (GLO-30, a surface model)
  terrain.json       bbox, width, height, nodata, river_m (the Danube's level here)
  lowground.geojson  land less than low_m above the river, smoothed: the same polygons the map draws

GLO-30 includes buildings and trees, so a one-cell slope is mostly roof edges. The slope here is taken from
5 x 5-cell means (about 110 x 150 m) on either side of the site, 3 cells away: the slope of the ground the
site sits on, not of the roof next to it.

Fills, per candidate: slope (rise over run), dem_low (true inside low ground), height_above_river_m, dem_source.
A candidate outside the grid gets None and says so; screen.py then reports "DEM terrain data incomplete".

    python site/terrain.py site/candidates_galati.json            # print what it would set
    python site/terrain.py site/candidates_galati.json --write    # update the file in place (atomic)
"""

from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path

import numpy as np
from shapely.geometry import Point, shape
from shapely.prepared import prep

ROOT = Path(__file__).resolve().parents[1]
TERRAIN = ROOT / "ui" / "public" / "terrain"
SOURCE = "Copernicus DEM GLO-30 (REAL DATA, surface model)"
MEAN_R = 2  # 5 x 5 cells around each sample
STEP = 3  # cells between the site and each side sample


class Terrain:
    def __init__(self, meta: dict, z: np.ndarray, low_polygons: list):
        self.meta, self.z = meta, z
        self.w, self.s, self.e, self.n = meta["bbox"]
        self.low = [prep(p) for p in low_polygons]

    @classmethod
    def load(cls, folder: Path = TERRAIN) -> "Terrain":
        meta = json.loads((folder / "terrain.json").read_text(encoding="utf-8"))
        z = np.fromfile(folder / "elev.bin", dtype="<i2").reshape(meta["height"], meta["width"]).astype(float)
        z[z == meta["nodata"]] = np.nan
        z /= 10.0  # decimetres -> metres
        low = [shape(f["geometry"]) for f in json.loads((folder / "lowground.geojson").read_text(encoding="utf-8"))["features"]]
        return cls(meta, z, low)

    def cell(self, lon: float, lat: float) -> tuple[int, int] | None:
        if not (self.w <= lon <= self.e and self.s <= lat <= self.n):
            return None
        c = int((lon - self.w) / (self.e - self.w) * self.meta["width"])
        r = int((self.n - lat) / (self.n - self.s) * self.meta["height"])
        return min(r, self.meta["height"] - 1), min(c, self.meta["width"] - 1)

    def mean(self, r: int, c: int) -> float:
        h, w = self.z.shape
        win = self.z[max(0, r - MEAN_R):min(h, r + MEAN_R + 1), max(0, c - MEAN_R):min(w, c + MEAN_R + 1)]
        return float(np.nanmean(win)) if np.isfinite(win).any() else math.nan

    def at(self, lon: float, lat: float) -> dict:
        rc = self.cell(lon, lat)
        if rc is None:
            return {"slope": None, "dem_low": None, "height_above_river_m": None, "dem_source": "outside the GLO-30 grid"}
        r, c = rc
        h, w = self.z.shape
        rl, rr = max(0, r - STEP), min(h - 1, r + STEP)
        cl, cr = max(0, c - STEP), min(w - 1, c + STEP)
        dx = (cr - cl) * (self.e - self.w) / w * 111320 * math.cos(math.radians(lat))  # metres between the side samples
        dy = (rr - rl) * (self.n - self.s) / h * 110574
        gx = (self.mean(r, cr) - self.mean(r, cl)) / dx if dx else math.nan
        gy = (self.mean(rr, c) - self.mean(rl, c)) / dy if dy else math.nan
        slope = math.hypot(gx, gy)
        here = self.mean(r, c)
        p = Point(lon, lat)
        return {
            "slope": round(slope, 3) if math.isfinite(slope) else None,
            "dem_low": any(poly.contains(p) for poly in self.low),
            "height_above_river_m": round(here - self.meta["river_m"], 1) if math.isfinite(here) else None,
            "dem_source": SOURCE,
        }


def fill(candidates: list[dict], terrain: Terrain) -> list[dict]:
    """The candidates with slope, dem_low, height_above_river_m and dem_source set from the DEM."""
    return [{**c, **terrain.at(c["lon"], c["lat"])} for c in candidates]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("candidates", type=Path)
    ap.add_argument("--terrain", type=Path, default=TERRAIN)
    ap.add_argument("--write", action="store_true", help="update the candidates file in place")
    a = ap.parse_args()
    doc = json.loads(a.candidates.read_text(encoding="utf-8"))
    out = fill(doc["candidates"], Terrain.load(a.terrain))
    for c in out:
        print(f"{c['id']}: slope {c['slope']}  low ground {c['dem_low']}  {c['height_above_river_m']} m above the river")
    if a.write:
        doc["candidates"] = out
        doc["dem"] = SOURCE
        tmp = a.candidates.with_name(a.candidates.name + ".tmp")
        tmp.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, a.candidates)
        print(f"wrote {a.candidates}")


if __name__ == "__main__":
    main()
