"""Build the console's offline basemap (ui/public/basemap/galati.geojson) from two Overpass JSON dumps.

Data: (c) OpenStreetMap contributors, ODbL. Label on screen: REAL DATA.
Fetch (bbox 45.39,27.96,45.48,28.12), save the responses, then run:
  water_rel.json: [out:json];(rel["natural"="water"](bbox);rel["waterway"="riverbank"](bbox););(._;>;);out body;
  ways.json:      [out:json];(way["natural"="water"](bbox);way["highway"~"^(motorway|trunk|primary|secondary|tertiary|
                  residential|unclassified|living_street|pedestrian)$"](bbox);way["railway"="rail"](bbox););out geom tags;
  river.json:     [out:json];way["waterway"="river"](bbox);out geom tags;
  python3 ui/tools/build_basemap.py water_rel.json ways.json river.json ui/public/basemap
Writes galati.geojson (water, roads, rail, the Danube fairway line with 1 km hairline ticks) and labels.json.
OSM carries no Danube river-km markers here, so the ticks are unlabelled distance marks, not official river-km.
"""
import json
import math
import os
import sys

MAJOR = {"motorway", "trunk", "primary", "secondary", "tertiary"}


def r5(c):
    return [round(c[0], 5), round(c[1], 5)]


def stitch(chains):
    """Join open way chains end to end into closed rings; drop what never closes."""
    rings, chains = [], [list(c) for c in chains if len(c) > 1]
    while chains:
        ring = chains.pop()
        while ring[0] != ring[-1]:
            for i, c in enumerate(chains):
                if c[0] == ring[-1]:
                    ring += c[1:]
                elif c[-1] == ring[-1]:
                    ring += c[-2::-1]
                elif c[-1] == ring[0]:
                    ring = c[:-1] + ring
                elif c[0] == ring[0]:
                    ring = c[:0:-1] + ring
                else:
                    continue
                chains.pop(i)
                break
            else:
                break  # open chain: incomplete relation data
        if ring[0] == ring[-1] and len(ring) > 3:
            rings.append(ring)
    return rings


def inside(pt, ring):
    x, y, hit = pt[0], pt[1], False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            hit = not hit
    return hit


def water_relations(dump):
    nodes = {e["id"]: (e["lon"], e["lat"]) for e in dump["elements"] if e["type"] == "node"}
    ways = {e["id"]: e["nodes"] for e in dump["elements"] if e["type"] == "way"}
    out = []
    for rel in (e for e in dump["elements"] if e["type"] == "relation"):
        by_role = {"outer": [], "inner": []}
        for m in rel["members"]:
            if m["type"] == "way" and m["ref"] in ways and m.get("role") in by_role:
                by_role[m["role"]].append([nodes[n] for n in ways[m["ref"]] if n in nodes])
        outers, inners = stitch(by_role["outer"]), stitch(by_role["inner"])
        polys = [[o] + [i for i in inners if inside(i[0], o)] for o in outers]
        if polys:
            geom = {"type": "MultiPolygon", "coordinates": [[[r5(c) for c in ring] for ring in p] for p in polys]}
            out.append({"type": "Feature", "geometry": geom, "properties": {"kind": "water", "name": rel.get("tags", {}).get("name")}})
    return out


def ways_features(dump):
    out = []
    for w in dump["elements"]:
        if w["type"] != "way" or "geometry" not in w:
            continue
        t, line = w.get("tags", {}), [r5((g["lon"], g["lat"])) for g in w["geometry"]]
        if t.get("natural") == "water":
            if line[0] == line[-1] and len(line) > 3:
                out.append({"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [line]}, "properties": {"kind": "water"}})
            continue
        kind = "rail" if t.get("railway") == "rail" else "major" if t.get("highway") in MAJOR else "minor"
        out.append({"type": "Feature", "geometry": {"type": "LineString", "coordinates": line}, "properties": {"kind": kind}})
    return out


def km(a, b):
    k = math.cos(math.radians((a[1] + b[1]) / 2))
    return math.hypot((b[0] - a[0]) * 111.32 * k, (b[1] - a[1]) * 110.57)


def fairway(dump, name="Dunărea", every_km=1.0, tick_km=0.06):
    """The named river centreline, plus a short perpendicular tick every `every_km` along it."""
    line = []
    for w in dump["elements"]:
        if w["type"] == "way" and w.get("tags", {}).get("name") == name and "geometry" in w:
            seg = [(g["lon"], g["lat"]) for g in w["geometry"]]
            line = seg if not line else line + (seg[1:] if seg[0] == line[-1] else seg)
    if len(line) < 2:
        return [], None
    feats = [{"type": "Feature", "geometry": {"type": "LineString", "coordinates": [r5(c) for c in line]}, "properties": {"kind": "fairway"}}]
    total, nxt, mid = 0.0, every_km, None
    length = sum(km(a, b) for a, b in zip(line, line[1:]))
    for a, b in zip(line, line[1:]):
        d = km(a, b)
        while d and total + d >= nxt:
            t = (nxt - total) / d
            x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
            k = math.cos(math.radians(y))
            nx, ny = -(b[1] - a[1]) * 110.57, (b[0] - a[0]) * 111.32 * k  # perpendicular, in km
            n = math.hypot(nx, ny) or 1
            dx, dy = nx / n * tick_km / (111.32 * k), ny / n * tick_km / 110.57
            feats.append({"type": "Feature", "geometry": {"type": "LineString", "coordinates": [r5((x - dx, y - dy)), r5((x + dx, y + dy))]},
                          "properties": {"kind": "tick"}})
            nxt += every_km
        if mid is None and total + d >= length / 2:
            mid = r5(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
        total += d
    return feats, {"name": name, "lnglat": mid, "line": [r5(c) for c in line]}


def main(rel_path, ways_path, river_path, out_dir):
    with open(rel_path, encoding="utf-8") as fh:
        water = water_relations(json.load(fh))
    with open(ways_path, encoding="utf-8") as fh:
        lines = ways_features(json.load(fh))
    with open(river_path, encoding="utf-8") as fh:
        fair, label = fairway(json.load(fh))
    fc = {"type": "FeatureCollection", "attribution": "(c) OpenStreetMap contributors, ODbL", "label": "REAL DATA",
          "features": water + lines + fair}
    out_path = os.path.join(out_dir, "galati.geojson")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(fc, fh, separators=(",", ":"))
    with open(os.path.join(out_dir, "labels.json"), "w", encoding="utf-8") as fh:
        json.dump({"water": [label] if label else []}, fh, ensure_ascii=False)
    kinds = {}
    for f in fc["features"]:
        kinds[f["properties"]["kind"]] = kinds.get(f["properties"]["kind"], 0) + 1
    print(f"{out_path}: {kinds}")


if __name__ == "__main__":
    # self-check: two half-rings stitch into one closed ring, and the point test works
    sq = stitch([[(0, 0), (1, 0), (1, 1)], [(0, 0), (0, 1), (1, 1)]])
    assert len(sq) == 1 and sq[0][0] == sq[0][-1] and inside((0.5, 0.5), sq[0]) and not inside((2, 2), sq[0])
    assert abs(km((28.0, 45.0), (28.0, 45.01)) - 1.1057) < 1e-3
    main(*sys.argv[1:5])
