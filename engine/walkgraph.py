"""Build the walking graph the engine uses for walk times (ENGINE-1).

OSM walk network (OSMnx) + Copernicus DEM GLO-30 node elevations -> Tobler walking time per edge.
Output: a pickled undirected networkx Graph, nodes have x/y (lon/lat), edges have `min` (minutes).
Usage (cassini-data venv, Python 3.12):
  python engine/walkgraph.py city.osm.pbf dem1.tif [dem2.tif ...] --out data/build/walk_galati.pkl
Without OSMnx or a download (networkx only), from the console's own OSM road lines and GLO-30 grid,
so walking paths sit on the streets the chart draws:
  python engine/walkgraph.py --basemap ui/public/basemap/galati.geojson --out data/build/walk_galati.pkl
"""
import argparse
import json
import math
import os
import pickle
import sys
from array import array

FLAT_KMH = 4.5  # same as engine.WALK_KMH, so flat ground matches the stub


def tobler_kmh(grade):
    # Tobler's hiking function scaled so flat ground = FLAT_KMH (crowd pace, not a lone hiker)
    return 6 * math.exp(-3.5 * abs(grade + 0.05)) * FLAT_KMH / (6 * math.exp(-0.175))


def build(pbf, dems):
    import networkx as nx
    import osmnx as ox
    G = ox.graph.graph_from_pbf(pbf, network_type="walk")
    G = ox.elevation.add_node_elevations_raster(G, dems if len(dems) > 1 else dems[0])
    G = ox.elevation.add_edge_grades(G, add_absolute=False)
    H = nx.Graph()
    for n, d in G.nodes(data=True):
        H.add_node(n, x=d["x"], y=d["y"])
    for u, v, d in G.edges(data=True):
        grade = d.get("grade") or 0.0
        if not math.isfinite(grade):  # DEM nodata
            grade = 0.0
        grade = max(-0.5, min(0.5, grade))  # 30 m DEM on short edges gives spikes
        m = d["length"] / 1000 / tobler_kmh(grade) * 60
        if not H.has_edge(u, v) or m < H[u][v]["min"]:
            H.add_edge(u, v, min=m)
    return H


def _haversine_m(a, b):
    p1, p2 = math.radians(a[1]), math.radians(b[1])
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(b[0] - a[0]) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


def _elevation(terrain_dir):
    """lon, lat -> metres from the console's GLO-30 grid (int16 decimetres), 3x3 mean; None outside or nodata."""
    with open(os.path.join(terrain_dir, "terrain.json"), encoding="utf-8") as fh:
        meta = json.load(fh)
    z = array("h")
    with open(os.path.join(terrain_dir, "elev.bin"), "rb") as fh:
        z.frombytes(fh.read())
    if sys.byteorder != "little":
        z.byteswap()  # elev.bin is little-endian
    w, s, e, n = meta["bbox"]
    W, H = meta["width"], meta["height"]

    def at(lon, lat):
        if not (w <= lon <= e and s <= lat <= n):
            return None
        c = min(int((lon - w) / (e - w) * W), W - 1)
        r = min(int((n - lat) / (n - s) * H), H - 1)
        vals = [z[rr * W + cc] for rr in range(max(0, r - 1), min(H, r + 2))
                for cc in range(max(0, c - 1), min(W, c + 2)) if z[rr * W + cc] != meta["nodata"]]
        return sum(vals) / len(vals) / 10.0 if vals else None
    return at


NOT_WALKABLE = {"motorway", "motorway_link", "trunk", "trunk_link"}
STEPS_FACTOR = 3.0  # crowds with elderly, prams and stretchers: steps take ~3x the flat time, so only a long detour loses


def build_from_basemap(geojson, terrain_dir, road_attrs=None):
    """Walk graph from the basemap's OSM road lines plus walkable footways/steps from road_attrs.geojson.

    Every vertex is kept so paths follow curves; ways meet where they share a vertex (OSM intersections are
    shared nodes). Only the largest connected piece is kept, so a block never snaps onto an isolated fragment.
    """
    import networkx as nx
    z = _elevation(terrain_dir)
    with open(geojson, encoding="utf-8") as fh:
        features = json.load(fh)["features"]
    G, ids = nx.Graph(), {}

    def node(c):
        k = (round(c[0], 5), round(c[1], 5))
        if k not in ids:
            ids[k] = len(ids)
            G.add_node(ids[k], x=k[0], y=k[1])
        return ids[k]

    def add_line(cs, factor=1.0):
        for a, b in zip(cs, cs[1:]):
            u, v = node(a), node(b)
            length = _haversine_m(a, b)
            if u == v or length <= 0:
                continue
            za, zb = z(*a), z(*b)
            grade = max(-0.5, min(0.5, (zb - za) / length)) if za is not None and zb is not None else 0.0
            m = length / 1000 / max(tobler_kmh(grade), tobler_kmh(-grade)) * 60 * factor  # undirected: the easier direction
            if not G.has_edge(u, v) or m < G[u][v]["min"]:
                G.add_edge(u, v, min=m)

    for f in features:
        if (f.get("properties") or {}).get("kind") not in ("major", "minor") or f["geometry"]["type"] != "LineString":
            continue
        add_line(f["geometry"]["coordinates"])

    if road_attrs is None:
        candidate = os.path.join(os.path.dirname(os.path.abspath(geojson)), "road_attrs.geojson")
        if os.path.isfile(candidate):
            road_attrs = candidate
    if road_attrs:
        with open(road_attrs, encoding="utf-8") as fh:
            attr_features = json.load(fh)["features"]
        for f in attr_features:
            hw = (f.get("properties") or {}).get("highway")
            if not hw or hw in NOT_WALKABLE or f["geometry"]["type"] != "LineString":
                continue
            add_line(f["geometry"]["coordinates"], STEPS_FACTOR if hw == "steps" else 1.0)

    return G.subgraph(max(nx.connected_components(G), key=len)).copy()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("pbf", nargs="?")
    ap.add_argument("dems", nargs="*")
    ap.add_argument("--basemap", help="console road lines (ui/public/basemap/galati.geojson) instead of a .pbf")
    ap.add_argument("--road-attrs", default=None,
                    help="OSM highway attributes GeoJSON for footways/steps (auto-detected next to --basemap)")
    ap.add_argument("--no-road-attrs", action="store_true", help="skip road_attrs.geojson footways/steps")
    ap.add_argument("--terrain", default=os.path.join("ui", "public", "terrain"), help="GLO-30 grid for --basemap")
    ap.add_argument("--out", default=os.path.join("data", "build", "walk_galati.pkl"))
    a = ap.parse_args()
    assert abs(tobler_kmh(0) - FLAT_KMH) < 1e-9 and tobler_kmh(0.2) < tobler_kmh(-0.05)
    if a.basemap:
        road_attrs = False if a.no_road_attrs else a.road_attrs
        H = build_from_basemap(a.basemap, a.terrain, road_attrs=road_attrs)
    else:
        if not a.pbf or not a.dems:
            ap.error("give a .pbf and DEM tiles, or --basemap")
        H = build(a.pbf, a.dems)
    assert H.number_of_edges(), "empty walk graph"
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "wb") as fh:
        pickle.dump(H, fh, protocol=pickle.HIGHEST_PROTOCOL)
    print(f"walk graph: {H.number_of_nodes()} nodes, {H.number_of_edges()} edges -> {a.out}")
