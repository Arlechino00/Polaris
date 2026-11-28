"""CORRIDOR-1 acceptance checks. Run: python engine/test_corridors.py"""
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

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
assert p_clear["id"] == "K-MP1", p_clear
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
assert p_none["id"] == "K-MP1", p_none
assert p_none["status"] == "NO_CORRIDOR" and p_none["to"] is None and p_none["minutes"] is None, p_none
assert p_none["route_ids"] == [] and p_none["unsure_segments"] == 0, p_none
assert p_none["role"] == "courier" and p_none["visibility"] == "officer" and p_none["label"] == "SCENARIO", p_none

# 5. IFACE-3 emits a medical_tent, which must produce a corridor without extra arguments.
sample_fc = corridors.run(SAMPLE_PLACES, SAMPLE_ROUTES)
assert any(
    f["properties"]["id"] == "K-M1" and f["properties"]["from"] == "M1"
    and f["properties"]["status"] == "OPEN"
    for f in sample_fc["features"]
), sample_fc

with tempfile.TemporaryDirectory() as d:
    out_path = os.path.join(d, "corridors.geojson")
    sample_fc = corridors.run(SAMPLE_PLACES, SAMPLE_ROUTES, SAMPLE_ENDPOINTS, out_path)
    with open(out_path, encoding="utf-8") as fh:
        assert json.load(fh) == sample_fc
    pr = sample_fc["features"][0]["properties"]
    assert [f["properties"]["id"] for f in sample_fc["features"]] == ["K-M1"], sample_fc
    assert pr["visibility"] == "officer" and pr["role"] == "courier" and pr["label"] == "SCENARIO", pr

# 6. Rewriting routes between runs changes the published path.
with tempfile.TemporaryDirectory() as d:
    endpoints_path = Path(d) / "endpoints.json"
    routes_path = Path(d) / "routes.geojson"
    out_path = os.path.join(d, "corridors.geojson")
    endpoints_path.write_text(json.dumps(endpoints), encoding="utf-8")
    routes = {"type": "FeatureCollection", "features": [route_feat("R1", (1, 2), "CLEAR")]}
    routes_path.write_text(json.dumps(routes), encoding="utf-8")
    with patch.object(corridors.engine, "_load_graph", return_value=G), \
         patch.object(corridors.engine, "_graph", G), patch.object(corridors.engine, "_dist", {}), \
         patch.object(corridors, "FACILITIES_PATH", Path(d) / "missing.geojson"):
        first = corridors.run(routes_path=routes_path, endpoints_path=endpoints_path, out_path=out_path)
        routes["features"][0]["properties"]["verdict"] = "BLOCKED"
        routes_path.write_text(json.dumps(routes), encoding="utf-8")
        second = corridors.run(routes_path=routes_path, endpoints_path=endpoints_path, out_path=out_path)
    corridors.engine._snap.cache_clear()
    corridors.engine._walk_with_verdicts.cache_clear()
    assert first == fc_clear and second == fc_blocked, (first, second)
    with open(out_path, encoding="utf-8") as fh:
        assert json.load(fh) == second

# 7. The OSM point layer uses kind and name but has no feature IDs.
with tempfile.TemporaryDirectory() as d:
    facilities_path = Path(d) / "facilities.geojson"
    facilities = []
    for props, lon in [
        ({"kind": "hospital", "name": "Example Hospital"}, 28.050),
        ({"amenity": "hospital", "name": "Other Hospital"}, 28.045),
        ({"kind": "fuel"}, 28.040),
    ]:
        facilities.append({
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [lon, 45.44]},
            "properties": props,
        })
    facilities_path.write_text(json.dumps({"features": facilities}), encoding="utf-8")
    with patch.object(corridors, "FACILITIES_PATH", facilities_path):
        loaded = corridors.load_endpoints()
    assert {e["name"] for e in loaded} == {"Example Hospital", "Other Hospital"}, loaded
    assert all(e["kind"] == "hospital" and e["label"] == "REAL DATA" for e in loaded), loaded
    hospital_fc = corridors.plan_corridors([endpoints[0], *loaded], graph=G)
    hospital = hospital_fc["features"][0]["properties"]
    assert hospital["to_label"] == "REAL DATA", hospital
    assert hospital["to_attribution"] == "\u00a9 OpenStreetMap contributors, ODbL", hospital

print("all CORRIDOR-1 checks passed (verdicts, M1, route rewrite, OSM hospitals, officer visibility)")
