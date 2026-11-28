"""LAND-1 #1 checks. Run: python site/test_terrain.py"""

import json
import math
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from terrain import TERRAIN, Terrain, fill  # noqa: E402


def synthetic(folder: Path, slope: float):
    """A 100 x 100 grid over 0.01 deg rising eastward at `slope`, with one low-ground square in the south-west."""
    w, s, e, n = 28.0, 45.0, 28.01, 45.01
    size = 100
    dx = (e - w) / size * 111320 * math.cos(math.radians(45.005))  # metres per column
    z = np.tile(np.arange(size) * dx * slope, (size, 1)) + 10.0
    (folder / "elev.bin").write_bytes(np.round(z * 10).astype("<i2").tobytes())
    (folder / "terrain.json").write_text(json.dumps({"bbox": [w, s, e, n], "width": size, "height": size, "nodata": -32768, "river_m": 1.0}))
    low = {"type": "Polygon", "coordinates": [[[w, s], [w + 0.002, s], [w + 0.002, s + 0.002], [w, s + 0.002], [w, s]]]}
    (folder / "lowground.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": low, "properties": {}}]}))
    return w, s, e, n


def test_slope_and_low_ground():
    with tempfile.TemporaryDirectory() as d:
        w, s, e, n = synthetic(Path(d), 0.08)
        t = Terrain.load(Path(d))
        mid = t.at((w + e) / 2, (s + n) / 2)
        assert abs(mid["slope"] - 0.08) < 0.01, mid  # an 8 % ramp reads as 8 %, give or take decimetre rounding
        assert mid["dem_low"] is False and mid["dem_source"].startswith("Copernicus"), mid
        corner = t.at(w + 0.001, s + 0.001)
        assert corner["dem_low"] is True, corner
        out = t.at(29.0, 45.005)
        assert out["slope"] is None and out["dem_low"] is None and "outside" in out["dem_source"], out


def test_flat_ground_has_no_slope():
    with tempfile.TemporaryDirectory() as d:
        w, s, e, n = synthetic(Path(d), 0.0)
        got = Terrain.load(Path(d)).at((w + e) / 2, (s + n) / 2)
        assert got["slope"] == 0.0 and got["height_above_river_m"] == 9.0, got


def test_real_grid_fills_every_candidate():
    if not (TERRAIN / "elev.bin").is_file():
        return  # the console's terrain files are not in this checkout
    doc = json.loads((Path(__file__).with_name("candidates_galati.json")).read_text(encoding="utf-8"))
    out = fill(doc["candidates"], Terrain.load())
    for c in out:
        assert c["slope"] is not None and 0 <= c["slope"] < 1, c
        assert isinstance(c["dem_low"], bool) and c["height_above_river_m"] is not None, c
        assert c["id"].startswith("C-"), c


if __name__ == "__main__":
    test_slope_and_low_ground()
    test_flat_ground_has_no_slope()
    test_real_grid_fills_every_candidate()
    print("LAND-1 terrain tests passed (3 cases)")
