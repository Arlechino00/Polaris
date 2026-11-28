"""LAND-1 #2: sample Sentinel-1 open-water raster and Copernicus EMSR758 polygons for candidates.

Usage:
    python site/sat_sample.py site/candidates_galati.json \
        --s1 data/build/s1_change_galati.tif \
        --ems D:/Projects/cassini-data/raw/emsr758/del/EMSR758_AOI03_DEL_PRODUCT_observedEventA_v1.json \
        --ems-aoi D:/Projects/cassini-data/raw/emsr758/del/EMSR758_AOI03_DEL_PRODUCT_areaOfInterestA_v1.json
"""

import argparse
import json
import math
from pathlib import Path

from shapely.geometry import Point, shape
from shapely.prepared import prep


DEFAULT_S1_SOURCE = "Copernicus Sentinel-1A IW GRD VV 2024-09-21 (REAL DATA)"
DEFAULT_EMS_SOURCE = "Copernicus EMS EMSR758 AOI03 2024-09-15 (REPLAY)"


def _load_polygons(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    features = data["features"] if isinstance(data, dict) and "features" in data else data
    return [prep(shape(f["geometry"])) for f in features if f.get("geometry")]


def sample_s1(candidates, raster_path, source_label=DEFAULT_S1_SOURCE):
    """Populate `s1_water` and `s1_source` on each candidate dict from a GeoTIFF."""
    import rasterio

    raster_path = Path(raster_path)
    with rasterio.open(raster_path) as ds:
        bounds = ds.bounds
        for cand in candidates:
            lon, lat = float(cand["lon"]), float(cand["lat"])
            if not (bounds.left <= lon <= bounds.right and bounds.bottom <= lat <= bounds.top):
                cand["s1_water"] = None
                cand["s1_source"] = f"{source_label} (outside raster bounds)"
                continue
            val = float(next(ds.sample([(lon, lat)]))[0])
            if math.isnan(val) or (ds.nodata is not None and val == ds.nodata):
                cand["s1_water"] = None
                cand["s1_source"] = f"{source_label} (nodata)"
            else:
                cand["s1_water"] = round(max(0.0, min(1.0, val)), 4)
                cand["s1_source"] = source_label
    return candidates


def sample_ems(candidates, ems_path, aoi_path=None, source_label=DEFAULT_EMS_SOURCE):
    """Populate `ems_inside` and `ems_source` from Copernicus EMS GeoJSON polygons."""
    flood_polys = _load_polygons(ems_path)
    aoi_polys = _load_polygons(aoi_path) if aoi_path else None
    for cand in candidates:
        pt = Point(float(cand["lon"]), float(cand["lat"]))
        if aoi_polys is not None and not any(poly.covers(pt) for poly in aoi_polys):
            cand["ems_inside"] = False
            cand["ems_source"] = f"{source_label} (outside AOI)"
            continue
        cand["ems_inside"] = any(poly.covers(pt) for poly in flood_polys)
        cand["ems_source"] = source_label
    return candidates


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidates", type=Path, help="Candidates JSON file to enrich")
    parser.add_argument("--s1", type=Path, help="Path to Sentinel-1 water score GeoTIFF")
    parser.add_argument("--ems", type=Path, help="Path to Copernicus EMS observed-event GeoJSON")
    parser.add_argument("--ems-aoi", type=Path, help="Optional EMS area-of-interest GeoJSON")
    parser.add_argument("--out", type=Path, help="Output path (defaults to in-place update)")
    args = parser.parse_args()

    payload = json.loads(args.candidates.read_text(encoding="utf-8"))
    candidates = payload["candidates"]
    if args.s1:
        sample_s1(candidates, args.s1)
    if args.ems:
        sample_ems(candidates, args.ems, aoi_path=args.ems_aoi)

    out_path = args.out or args.candidates
    tmp = out_path.with_name(out_path.name + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    tmp.replace(out_path)
    print(f"Sampled satellite layers for {len(candidates)} candidates -> {out_path.as_posix()}")


if __name__ == "__main__":
    main()
