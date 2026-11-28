"""Tests for engine/walkgraph.py --basemap footways and steps support."""

import os
import sys

import networkx as nx

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import route_profile as rp  # noqa: E402
import walkgraph as wg  # noqa: E402

BASEMAP = os.path.join(ROOT, "ui", "public", "basemap", "galati.geojson")
TERRAIN = os.path.join(ROOT, "ui", "public", "terrain")
# OSM way 91591982: 123 concrete steps near Faleza Dunarii
STEPS_START = (28.03469, 45.41893)
STEPS_END = (28.03535, 45.41827)


def _nearest(G, pt):
    return min(G.nodes, key=lambda n: (G.nodes[n]["x"] - pt[0]) ** 2 + (G.nodes[n]["y"] - pt[1]) ** 2)


def test_basemap_includes_footways_and_steps():
    roads_only = wg.build_from_basemap(BASEMAP, TERRAIN, road_attrs=False)
    with_footways = wg.build_from_basemap(BASEMAP, TERRAIN)
    assert with_footways.number_of_nodes() > roads_only.number_of_nodes()
    assert with_footways.number_of_edges() > roads_only.number_of_edges()

    u = _nearest(with_footways, STEPS_START)
    v = _nearest(with_footways, STEPS_END)
    path_nodes = nx.shortest_path(with_footways, u, v, weight="min")
    coords = [[with_footways.nodes[n]["x"], with_footways.nodes[n]["y"]] for n in path_nodes]
    prof = rp.profile(coords)
    assert prof["steps"] >= 1, prof
    assert any(f["code"] == "steps" and f["level"] == "danger" for f in prof["flags"]), prof["flags"]



def test_steps_cost_three_times_their_walk(monkeypatch):
    # #55 review: a crowd (elderly, prams, stretchers) takes steps only when the step-free way is much longer
    import json
    with open(os.path.join(ROOT, "ui", "public", "basemap", "road_attrs.geojson"), encoding="utf-8") as fh:
        way = next(f for f in json.load(fh)["features"] if f["properties"].get("highway") == "steps"
                   and len(f["geometry"]["coordinates"]) >= 2)
    a, b = [(round(x, 5), round(y, 5)) for x, y in way["geometry"]["coordinates"][:2]]
    weights = {}
    for factor in (1.0, wg.STEPS_FACTOR):
        monkeypatch.setattr(wg, "STEPS_FACTOR", factor)
        G = wg.build_from_basemap(BASEMAP, TERRAIN)
        ids = {(d["x"], d["y"]): n for n, d in G.nodes(data=True)}
        weights[factor] = G[ids[a]][ids[b]]["min"]
    assert wg.STEPS_FACTOR == 3.0
    assert abs(weights[3.0] / weights[1.0] - 3.0) < 1e-6, weights


if __name__ == "__main__":
    test_basemap_includes_footways_and_steps()
    print("walkgraph footways + steps test passed (run pytest for the steps-cost test)")
