"""Fetch the console's offline satellite layer once: Sentinel-2 cloudless mosaic tiles for the Galați bbox.

Source: EOX Sentinel-2 cloudless (https://s2maps.eu), a cloud-free yearly MOSAIC of 10 m Sentinel-2 imagery.
Licence: CC BY-NC-SA 4.0 for the 2018+ mosaics (non-commercial demo use, credit kept on screen).
Credit: "Sentinel-2 cloudless - https://s2maps.eu by EOX IT Services GmbH (Contains modified Copernicus Sentinel data <year>)".
The tiles stay local (ui/public/sat/ is gitignored): this repo never redistributes them.
Zoom is capped at 14 (10 m pixels): it cannot show doors, cars or damage, and it is not current conditions.

Usage: python3 ui/tools/fetch_imagery.py [--year 2024] [--out ui/public/sat]
"""
import argparse
import json
import math
import os
import time
import urllib.request

BBOX = (27.96, 45.39, 28.12, 45.48)  # W, S, E, N
URL = "https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless-{year}_3857/default/g/{z}/{y}/{x}.jpg"


def tile(lon, lat, z):
    n = 2**z
    return int((lon + 180) / 360 * n), int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", type=int, default=2024)
    ap.add_argument("--zmin", type=int, default=10)
    ap.add_argument("--zmax", type=int, default=14)
    ap.add_argument("--out", default=os.path.join("ui", "public", "sat"))
    a = ap.parse_args()
    got = 0
    for z in range(a.zmin, a.zmax + 1):
        x0, y0 = tile(BBOX[0], BBOX[3], z)
        x1, y1 = tile(BBOX[2], BBOX[1], z)
        for x in range(x0, x1 + 1):
            for y in range(y0, y1 + 1):
                path = os.path.join(a.out, str(z), str(x), f"{y}.jpg")
                if os.path.exists(path):
                    continue
                os.makedirs(os.path.dirname(path), exist_ok=True)
                req = urllib.request.Request(URL.format(year=a.year, z=z, x=x, y=y), headers={"User-Agent": "offline-console-tile-fetch/0.1"})
                with urllib.request.urlopen(req, timeout=30) as r, open(path, "wb") as fh:
                    fh.write(r.read())
                got += 1
                time.sleep(0.2)  # polite: one small area, once
    meta = {"source": f"Sentinel-2 cloudless {a.year} (EOX)", "kind": "mosaic", "year": a.year, "minzoom": a.zmin, "maxzoom": a.zmax,
            "bbox": list(BBOX), "licence": "CC BY-NC-SA 4.0", "label": "REAL DATA",
            "attribution": f"Sentinel-2 cloudless - s2maps.eu by EOX IT Services GmbH (Contains modified Copernicus Sentinel data {a.year})"}
    with open(os.path.join(a.out, "imagery.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=1)
    print(f"fetched {got} new tiles into {a.out}; {json.dumps(meta)}")


if __name__ == "__main__":
    assert tile(0, 0, 1) == (1, 1) and tile(-180, 85, 2) == (0, 0)
    main()
