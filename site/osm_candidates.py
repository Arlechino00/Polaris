"""LAND-1 #3: extract real OpenStreetMap candidate facilities and ISU Galati launch point from a PBF.

Usage:
    python site/osm_candidates.py D:/Projects/cassini-data/raw/galati_city.osm.pbf \
        --bbox 27.96 45.39 28.12 45.48
"""

import argparse
import json
from pathlib import Path


AMENITY_TYPES = {"school", "college", "university", "community_centre"}
LEISURE_TYPES = {"sports_centre", "stadium", "park"}
DEFAULT_BBOX = (27.96, 45.39, 28.12, 45.48)
ISU_GALATI_OSM = {
    "name": "ISU Galați",
    "osm_id": "node/isu-galati",
    "lon": 28.055864,
    "lat": 45.447872,
    "label": "REAL DATA",
    "source": "OpenStreetMap (amenity=fire_station)",
}


def extract_osm_features(pbf_path, bbox=DEFAULT_BBOX):
    """Return (candidates, fire_stations) extracted from an OSM PBF file inside bbox."""
    import osmium

    lon0, lat0, lon1, lat1 = bbox

    class Collector(osmium.SimpleHandler):
        def __init__(self):
            super().__init__()
            self.places = []
            self.stations = []
            self._seen_names = set()

        def _visit(self, tags, lon, lat, osm_id):
            if not (lon0 <= lon <= lon1 and lat0 <= lat <= lat1):
                return
            name = (tags.get("name") or "").strip()
            amenity = tags.get("amenity", "")
            leisure = tags.get("leisure", "")
            if amenity == "fire_station":
                self.stations.append({
                    "name": name or "Fire station",
                    "osm_id": osm_id,
                    "lon": round(lon, 6),
                    "lat": round(lat, 6),
                    "label": "REAL DATA",
                    "source": "OpenStreetMap (amenity=fire_station)",
                })
            if not name or name in self._seen_names:
                return
            if amenity in AMENITY_TYPES or leisure in LEISURE_TYPES:
                self._seen_names.add(name)
                self.places.append({
                    "name": name,
                    "osm_id": osm_id,
                    "osm_type": amenity or leisure,
                    "lon": round(lon, 5),
                    "lat": round(lat, 5),
                    "location_source": "OpenStreetMap (REAL DATA)",
                })

        def node(self, n):
            if n.location.valid():
                self._visit(n.tags, n.location.lon, n.location.lat, f"node/{n.id}")

        def area(self, a):
            try:
                coords = [(n.lon, n.lat) for ring in a.outer_rings() for n in ring]
                if coords:
                    lon = sum(c[0] for c in coords) / len(coords)
                    lat = sum(c[1] for c in coords) / len(coords)
                    self._visit(a.tags, lon, lat, f"way/{a.orig_id()}")
            except Exception:
                return

    collector = Collector()
    collector.apply_file(str(pbf_path), locations=True)
    return collector.places, collector.stations


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pbf", type=Path, help="Path to OSM PBF file")
    parser.add_argument("--bbox", type=float, nargs=4, default=list(DEFAULT_BBOX),
                        metavar=("LON0", "LAT0", "LON1", "LAT1"))
    parser.add_argument("--out", type=Path, help="Optional JSON file to write extracted features")
    args = parser.parse_args()

    places, stations = extract_osm_features(args.pbf, tuple(args.bbox))
    payload = {"bbox": args.bbox, "fire_stations": stations, "places": places}
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Wrote {len(places)} OSM places and {len(stations)} fire stations to {args.out.as_posix()}")
    else:
        print(f"Found {len(places)} OSM places and {len(stations)} fire stations")
        for st in stations:
            print("  STATION:", st["name"], st["lon"], st["lat"], st["osm_id"])


if __name__ == "__main__":
    main()
