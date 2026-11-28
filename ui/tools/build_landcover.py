"""Build the console's offline land cover (ui/public/basemap/landcover.geojson) from one Overpass JSON dump.

Data: (c) OpenStreetMap contributors, ODbL. Label on screen: REAL DATA.
Fetched once on 28 Nov 2026 (bbox 45.39,27.96,45.48,28.12), saved as landcover.json, then:
  [out:json][timeout:180];
  (nwr["landuse"~"^(forest|grass|meadow|farmland|farmyard|orchard|vineyard|allotments|cemetery|quarry|recreation_ground|
                   village_green|greenhouse_horticulture|plant_nursery|industrial)$"](45.39,27.96,45.48,28.12);
   nwr["natural"~"^(wood|scrub|heath|grassland|wetland|sand|beach)$"](45.39,27.96,45.48,28.12);
   nwr["leisure"~"^(park|garden)$"](45.39,27.96,45.48,28.12);
   nwr["amenity"="grave_yard"](45.39,27.96,45.48,28.12););
  out geom tags;
  python3 ui/tools/build_landcover.py landcover.json ui/public/basemap
Nodes are ignored. Closed ways and multipolygon relations become polygons, clipped to the bbox.
Each point carries one kind: kinds are dissolved, then each takes only the ground no higher kind already holds
(PRIORITY order, so woods inside a park read as forest). Properties: kind (one of KINDS) and tag (the OSM tag it came from).
The route-profile code reads `kind`, so keep KINDS stable.
Needs: shapely.
"""
import json
import os
import sys

from shapely import set_precision
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from build_basemap import stitch  # same folder: joins relation member ways into closed rings

BBOX = (27.96, 45.39, 28.12, 45.48)  # W, S, E, N
KINDS = ["forest", "scrub", "park", "grass", "wetland", "farmland", "orchard", "vineyard", "cemetery", "sand", "other"]
PRIORITY = ["forest", "wetland", "scrub", "sand", "cemetery", "orchard", "vineyard", "grass", "park", "farmland", "other"]
TAGS = {
    "natural=wood": "forest", "landuse=forest": "forest",
    "natural=scrub": "scrub", "natural=heath": "scrub",
    "leisure=park": "park", "leisure=garden": "park", "landuse=recreation_ground": "park",
    "landuse=grass": "grass", "landuse=meadow": "grass", "natural=grassland": "grass", "landuse=village_green": "grass",
    "natural=wetland": "wetland",
    "landuse=farmland": "farmland", "landuse=greenhouse_horticulture": "farmland", "landuse=plant_nursery": "farmland",
    "landuse=orchard": "orchard", "landuse=vineyard": "vineyard",
    "landuse=cemetery": "cemetery", "amenity=grave_yard": "cemetery",
    "natural=sand": "sand", "natural=beach": "sand",
    "landuse=allotments": "other", "landuse=industrial": "other", "landuse=quarry": "other", "landuse=farmyard": "other",
}
SIMPLIFY = 0.00003  # degrees, about 2-3 m: keeps field and wood edges, drops survey jitter
MIN_AREA = 2e-8     # degrees², about 150 m²: slivers left by the priority cut


def tag_of(tags):
    for k in ("landuse", "natural", "leisure", "amenity"):
        t = f"{k}={tags.get(k)}"
        if t in TAGS:
            return t
    return None


def polygon(el):
    """A closed way or a multipolygon relation as a shapely geometry, or None."""
    if el["type"] == "way":
        ring = [(g["lon"], g["lat"]) for g in el.get("geometry") or []]
        return Polygon(ring) if len(ring) > 3 and ring[0] == ring[-1] else None
    roles = {"outer": [], "inner": []}
    for m in el.get("members", []):
        if m["type"] == "way" and m.get("role") in roles and m.get("geometry"):
            roles[m["role"]].append([(g["lon"], g["lat"]) for g in m["geometry"] if g])
    outer = unary_union([Polygon(r).buffer(0) for r in stitch(roles["outer"])])
    inner = unary_union([Polygon(r).buffer(0) for r in stitch(roles["inner"])])
    return None if outer.is_empty else outer.difference(inner)


def layer(groups):
    """{(kind, tag): geometry} -> [(kind, tag, geometry)] with no overlaps; higher PRIORITY keeps the ground."""
    out, taken = [], None
    for (kind, tag) in sorted(groups, key=lambda kt: (PRIORITY.index(kt[0]), kt[1])):
        g = groups[(kind, tag)] if taken is None else groups[(kind, tag)].difference(taken)
        taken = groups[(kind, tag)] if taken is None else taken.union(groups[(kind, tag)])
        out.append((kind, tag, g))
    return out


def r5(ring):
    return [[round(x, 5), round(y, 5)] for x, y in ring.coords]


def features(kind, tag, geom):
    geom = set_precision(geom.simplify(SIMPLIFY, preserve_topology=True), 1e-5)  # snaps to the 5-decimal grid, stays valid
    for p in getattr(geom, "geoms", [geom]):
        if p.geom_type == "Polygon" and p.area >= MIN_AREA:
            yield {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [r5(p.exterior)] + [r5(i) for i in p.interiors]},
                   "properties": {"kind": kind, "tag": tag}}


def main(dump_path, out_dir):
    with open(dump_path, encoding="utf-8") as fh:
        dump = json.load(fh)
    clip = box(*BBOX)
    parts = {}
    for el in dump["elements"]:
        tag = tag_of(el.get("tags", {}))
        if el["type"] == "node" or not tag:
            continue
        g = polygon(el)
        if g is None:
            continue
        g = g.buffer(0).intersection(clip)  # buffer(0) repairs self-touching rings
        if not g.is_empty:
            parts.setdefault((TAGS[tag], tag), []).append(g)
    groups = {kt: unary_union(gs) for kt, gs in parts.items()}
    feats = [f for kind, tag, g in layer(groups) for f in features(kind, tag, g)]
    assert {f["properties"]["kind"] for f in feats} <= set(KINDS)
    fc = {"type": "FeatureCollection", "attribution": "(c) OpenStreetMap contributors, ODbL", "label": "REAL DATA",
          "bbox": list(BBOX), "kinds": KINDS, "features": feats}
    out_path = os.path.join(out_dir, "landcover.geojson")
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(fc, fh, separators=(",", ":"), ensure_ascii=False)
    kinds = {}
    for f in feats:
        kinds[f["properties"]["kind"]] = kinds.get(f["properties"]["kind"], 0) + 1
    print(f"{out_path}: {len(feats)} polygons, {os.path.getsize(out_path)} bytes, {kinds}")


if __name__ == "__main__":
    # self-check: every mapped tag has a known kind, and where a wood overlaps a park the wood keeps the ground
    assert set(TAGS.values()) <= set(KINDS) and sorted(PRIORITY) == sorted(KINDS)
    cut = {k: g for k, _, g in layer({("park", "leisure=park"): box(0, 0, 2, 1), ("forest", "natural=wood"): box(1, 0, 3, 1)})}
    assert abs(cut["forest"].area - 2) < 1e-9 and abs(cut["park"].area - 1) < 1e-9
    main(*sys.argv[1:3])
