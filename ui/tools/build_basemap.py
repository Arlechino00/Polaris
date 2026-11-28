"""Build the console's offline basemap (ui/public/basemap/galati.geojson) from two Overpass JSON dumps.

Data: (c) OpenStreetMap contributors, ODbL. Label on screen: REAL DATA.
Fetch (bbox 45.39,27.96,45.48,28.12), save the responses, then run:
  water_rel.json: [out:json];(rel["natural"="water"](bbox);rel["waterway"="riverbank"](bbox););(._;>;);out body;
  ways.json:      [out:json];(way["natural"="water"](bbox);way["highway"~"^(motorway|trunk|primary|secondary|tertiary|
                  residential|unclassified|living_street|pedestrian)$"](bbox);way["railway"="rail"](bbox););out geom tags;
  python3 ui/tools/build_basemap.py water_rel.json ways.json ui/public/basemap/galati.geojson
"""
import json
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


def main(rel_path, ways_path, out_path):
    with open(rel_path, encoding="utf-8") as fh:
        water = water_relations(json.load(fh))
    with open(ways_path, encoding="utf-8") as fh:
        lines = ways_features(json.load(fh))
    fc = {"type": "FeatureCollection", "attribution": "(c) OpenStreetMap contributors, ODbL", "label": "REAL DATA",
          "features": water + lines}
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(fc, fh, separators=(",", ":"))
    kinds = {}
    for f in fc["features"]:
        kinds[f["properties"]["kind"]] = kinds.get(f["properties"]["kind"], 0) + 1
    print(f"{out_path}: {kinds}")


if __name__ == "__main__":
    # self-check: two half-rings stitch into one closed ring, and the point test works
    sq = stitch([[(0, 0), (1, 0), (1, 1)], [(0, 0), (0, 1), (1, 1)]])
    assert len(sq) == 1 and sq[0][0] == sq[0][-1] and inside((0.5, 0.5), sq[0]) and not inside((2, 2), sq[0])
    main(*sys.argv[1:4])
