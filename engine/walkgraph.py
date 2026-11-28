"""Build the walking graph the engine uses for walk times (ENGINE-1).

OSM walk network (OSMnx) + Copernicus DEM GLO-30 node elevations -> Tobler walking time per edge.
Output: a pickled undirected networkx Graph, nodes have x/y (lon/lat), edges have `min` (minutes).
Usage (cassini-data venv, Python 3.12):
  python engine/walkgraph.py city.osm.pbf dem1.tif [dem2.tif ...] --out data/build/walk_galati.pkl
"""
import argparse
import math
import os
import pickle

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


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("pbf")
    ap.add_argument("dems", nargs="+")
    ap.add_argument("--out", default=os.path.join("data", "build", "walk_galati.pkl"))
    a = ap.parse_args()
    assert abs(tobler_kmh(0) - FLAT_KMH) < 1e-9 and tobler_kmh(0.2) < tobler_kmh(-0.05)
    H = build(a.pbf, a.dems)
    assert H.number_of_edges(), "empty walk graph"
    os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
    with open(a.out, "wb") as fh:
        pickle.dump(H, fh, protocol=pickle.HIGHEST_PROTOCOL)
    print(f"walk graph: {H.number_of_nodes()} nodes, {H.number_of_edges()} edges -> {a.out}")
