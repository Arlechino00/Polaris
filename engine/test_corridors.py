"""CORRIDOR-1 acceptance checks. Run: python engine/test_corridors.py"""
import json
import os
import sys
import tempfile

import networkx as nx

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import corridors  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLE_PLACES = os.path.join(ROOT, "data", "out", "sample", "places.geojson")
SAMPLE_ROUTES = os.path.join(ROOT, "data", "out", "sample", "routes.geojson")
SAMPLE_ENDPOINTS = os.path.join(ROOT, "engine", "corridor_endpoints.sample.json")


def make_stub_graph():
    G = nx.Graph()
    G.add_node(1, x=28.040, y=45.440)
    G.add_node(2, x=28.050, y=45.440)
    G.add_node(3, x=28.045, y=45.445)
    G.add_edge(1, 2, min=5.0)   # direct route
    G.add_edge(1, 3, min=6.0)   # detour leg 1
    G.add_edge(3, 2, min=6.0)   # detour leg 2 (total 12.0)
    return G


def route_feat(rid, edge, verdict, source="REPLAY"):
    return {
        "type": "Feature",
        "geometry": {"type": "LineString", "coordinates": [[28.04, 45.44], [28.05, 45.44]]},
        "properties": {"id": rid, "edge": list(edge), "verdict": verdict, "source": source, "label": "SCENARIO"},
    }


G = make_stub_graph()
endpoints = [
    {"id": "MP1", "kind": "medpoint", "lon": 28.040, "lat": 45.440},
    {"id": "H1", "kind": "hospital", "lon": 28.050, "lat": 45.440},
]

# 1. CLEAR baseline on direct segment.
fc_clear = corridors.plan_corridors(endpoints, [route_feat("R1", (1, 2), "CLEAR")], graph=G)
assert len(fc_clear["features"]) == 1
f_clear = fc_clear["features"][0]
p_clear = f_clear["properties"]
assert f_clear["geometry"]["type"] == "LineString", f_clear
assert p_clear["status"] == "OPEN", p_clear
assert p_clear["from"] == "MP1" and p_clear["to"] == "H1", p_clear
assert p_clear["minutes"] == 5.0, p_clear
assert p_clear["route_ids"] == ["R1"] and p_clear["unsure_segments"] == 0, p_clear
assert p_clear["role"] == "courier" and p_clear["visibility"] == "officer", p_clear
assert p_clear["label"] == "SCENARIO", p_clear

# 2. UNSURE is penalised (x2) versus CLEAR.
fc_unsure = corridors.plan_corridors(endpoints, [route_feat("R1", (1, 2), "UNSURE")], graph=G)
p_unsure = fc_unsure["features"][0]["properties"]
assert p_unsure["status"] == "OPEN", p_unsure
assert p_unsure["minutes"] == 10.0 and p_unsure["minutes"] > p_clear["minutes"], p_unsure
assert p_unsure["route_ids"] == ["R1"] and p_unsure["unsure_segments"] == 1, p_unsure
assert p_unsure["visibility"] == "officer", p_unsure

# 3. BLOCKED segment forces a detour (minutes increase, blocked segment avoided).
fc_blocked = corridors.plan_corridors(endpoints, [route_feat("R1", (1, 2), "BLOCKED")], graph=G)
f_blocked = fc_blocked["features"][0]
p_blocked = f_blocked["properties"]
assert p_blocked["status"] == "OPEN", p_blocked
assert p_blocked["minutes"] == 12.0 and p_blocked["minutes"] > p_clear["minutes"], p_blocked
assert "R1" not in p_blocked["route_ids"] and p_blocked["unsure_segments"] == 0, p_blocked
assert f_blocked["geometry"]["type"] == "LineString" and len(f_blocked["geometry"]["coordinates"]) >= 3, f_blocked
assert p_blocked["visibility"] == "officer", p_blocked

# 4. All routes blocked gives NO_CORRIDOR with null geometry.
fc_none = corridors.plan_corridors(
    endpoints,
    [route_feat("R1", (1, 2), "BLOCKED"), route_feat("R2", (1, 3), "BLOCKED")],
    graph=G,
)
f_none = fc_none["features"][0]
p_none = f_none["properties"]
assert f_none["geometry"] is None, f_none
assert p_none["status"] == "NO_CORRIDOR" and p_none["to"] is None and p_none["minutes"] is None, p_none
assert p_none["route_ids"] == [] and p_none["unsure_segments"] == 0, p_none
assert p_none["role"] == "courier" and p_none["visibility"] == "officer" and p_none["label"] == "SCENARIO", p_none

# 5. End-to-end run with sample files (works with walk_galati.pkl or STUB fallback).
with tempfile.TemporaryDirectory() as d:
    out_path = os.path.join(d, "corridors.geojson")
    corridors.run(SAMPLE_PLACES, SAMPLE_ROUTES, SAMPLE_ENDPOINTS, out_path)
    with open(out_path, encoding="utf-8") as fh:
        sample_fc = json.load(fh)
    assert sample_fc["type"] == "FeatureCollection" and len(sample_fc["features"]) == 2, sample_fc
    for feat in sample_fc["features"]:
        pr = feat["properties"]
        assert pr["visibility"] == "officer" and pr["role"] == "courier" and pr["label"] == "SCENARIO", pr
        assert pr["status"] in ("OPEN", "NO_CORRIDOR"), pr

print("all CORRIDOR-1 checks passed (CLEAR, UNSURE penalty, BLOCKED detour, NO_CORRIDOR, officer visibility)")
