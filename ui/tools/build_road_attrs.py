"""Build ui/public/basemap/road_attrs.geojson from an Overpass dump: the OSM tags that matter for walking a route
(surface, lighting, steps, bridges, underpasses, sidewalks). engine/route_profile.py reads it.
Data: (c) OpenStreetMap contributors, ODbL. Label on screen: REAL DATA.

Fetch (bbox 45.39,27.96,45.48,28.12), save the response, then run:
  roads.json: [out:json][timeout:180];way["highway"](45.39,27.96,45.48,28.12);out geom tags;
  python3 ui/tools/build_road_attrs.py roads.json ui/public/basemap/road_attrs.geojson
More than one dump may be given (later dumps win per way id), e.g. a retry for the classes a mirror timed out on.

One LineString per way; properties keep only the keys below, as OSM has them. sidewalk:both/left/right fold into
`sidewalk`. A missing key means OSM does not say, never "no": a route over untagged ways reads as unknown.
"""
import json
import sys

KEEP = ("highway", "surface", "smoothness", "tracktype", "incline", "lit", "bridge", "tunnel", "sidewalk",
        "footway", "crossing", "step_count", "handrail", "ramp")
SKIP = {"proposed", "construction", "raceway", "platform", "bus_stop", "abandoned", "razed"}  # not walkable today


def sidewalk(t):
    if "sidewalk" in t or "sidewalk:both" in t:
        return t.get("sidewalk") or t["sidewalk:both"]
    left, right = t.get("sidewalk:left"), t.get("sidewalk:right")
    if left is None and right is None:
        return None
    if left == right:
        return left
    return "left" if left in ("yes", "separate") else "right" if right in ("yes", "separate") else "no"


def feature(w):
    t = w.get("tags", {})
    if t.get("highway") in SKIP or t.get("highway") is None or len(w.get("geometry") or ()) < 2:
        return None
    props = {k: t[k] for k in KEEP if k in t}
    sw = sidewalk(t)
    if sw:
        props["sidewalk"] = sw
    line = [[round(g["lon"], 5), round(g["lat"], 5)] for g in w["geometry"]]
    return {"type": "Feature", "id": w["id"], "geometry": {"type": "LineString", "coordinates": line}, "properties": props}


def main(dumps, out):
    ways = {}
    for path in dumps:
        with open(path, encoding="utf-8") as fh:
            for e in json.load(fh)["elements"]:
                if e["type"] == "way":
                    ways[e["id"]] = e
    feats = [f for f in map(feature, ways.values()) if f]
    with open(out, "w", encoding="utf-8") as fh:
        json.dump({"type": "FeatureCollection", "label": "REAL DATA", "attribution": "(c) OpenStreetMap contributors, ODbL",
                   "features": feats}, fh, ensure_ascii=False, separators=(",", ":"))
    counts = {}
    for f in feats:
        counts[f["properties"]["highway"]] = counts.get(f["properties"]["highway"], 0) + 1
    print(out, len(feats), "ways", dict(sorted(counts.items(), key=lambda kv: -kv[1])))


if __name__ == "__main__":
    assert sidewalk({"sidewalk:left": "yes", "sidewalk:right": "no"}) == "left"
    assert sidewalk({"sidewalk:both": "separate"}) == "separate" and sidewalk({}) is None
    assert feature({"id": 1, "tags": {"highway": "proposed"}, "geometry": [{"lon": 0, "lat": 0}] * 2}) is None
    if len(sys.argv) < 3:
        sys.exit("usage: build_road_attrs.py dump.json [dump2.json ...] out.geojson")
    main(sys.argv[1:-1], sys.argv[-1])
