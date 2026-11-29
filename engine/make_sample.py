"""Write the IFACE-3 sample (engine -> UI) to data/out/sample/.

All places, capacities, blocks and verdicts are fictional (SCENARIO), placed around Galati.
Stdlib only, so UI-1 can regenerate it without the engine environment. With networkx and a walk graph
(data/build/walk_galati.pkl, e.g. `python engine/walkgraph.py --basemap ui/public/basemap/galati.geojson`),
walking paths, route segments and walk minutes follow real OSM streets instead of straight lines.
Usage: python engine/make_sample.py [out_dir]
"""
import argparse
import json
import os
import sys
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_WEATHER = os.path.join(os.path.dirname(HERE), "data", "weather_galati.replay.json")

_ap = argparse.ArgumentParser()
_ap.add_argument("out_dir", nargs="?", default=os.path.join("data", "out", "sample"))
_ap.add_argument("--weather", help="street weather JSON file (defaults to WEATHER_FILE env or data/weather_galati.replay.json)")
_ap.add_argument("--no-weather", action="store_true", help="disable street weather loading")
_args = _ap.parse_args()

OUT = _args.out_dir
NOW = datetime(2026, 11, 28, 15, 0, tzinfo=timezone.utc).isoformat().replace("+00:00", "Z")
LABEL = "SCENARIO"


def point(lon, lat, props):
    return {"type": "Feature", "geometry": {"type": "Point", "coordinates": [lon, lat]}, "properties": props}


def place(pid, name, kind, lon, lat, capacity, occupancy, m_lo, m_hi, conf, fresh, status, reason, source):
    return point(lon, lat, {
        "id": pid, "name": name, "kind": kind, "label": LABEL,
        "capacity": capacity, "occupancy": occupancy,
        "margin_h_low": m_lo, "margin_h_high": m_hi, "confidence": conf,
        "freshness": fresh, "status": status, "status_reason": reason, "status_source": source,
    })


# One of each status, one stale feed, one medical tent (coordinator build only).
places = [
    place("S1", "Shelter S1 (fictional)", "shelter", 28.040, 45.435, 120, 64, 6.0, 10.0, "medium", "LIVE", "ok", None, LABEL),
    place("S2", "Shelter S2 (fictional)", "shelter", 28.052, 45.428, 80, 80, 2.0, 5.0, "low", "LIVE", "degraded", "co2_ppm", LABEL),
    place("S3", "Shelter S3 (fictional)", "shelter", 28.031, 45.442, 150, 41, 0.0, 0.0, "high", "LIVE", "unusable", "gas", LABEL),
    place("S4", "Shelter S4 (fictional)", "shelter", 28.060, 45.440, 60, None, 1.5, 7.0, "low", "STALE", "degraded", "stale_feed", LABEL),
    place("M1", "Medical tent M1 (fictional)", "medical_tent", 28.046, 45.446, 20, 9, 4.0, 8.0, "medium", "ESTIMATED", "ok", None, LABEL),
]

# Block -> place flows. S3 is unusable, so its former blocks go to S1/S4; S2 is full.
assignment = {
    "generated_at": NOW, "label": LABEL, "solver": "sample (no solve)",
    "flows": [
        {"block": "B01", "place": "S1", "people": 30, "walk_min": 7, "reason": "nearest with space",
         "path": [[28.036, 45.432], [28.040, 45.435]], "path_edges": [], "route_ids": ["R1"]},
        {"block": "B02", "place": "S1", "people": 26, "walk_min": 9, "reason": "S3 unusable (gas)",
         "path": [[28.030, 45.440], [28.035, 45.4375], [28.040, 45.435]], "path_edges": [], "route_ids": []},
        {"block": "B03", "place": "S4", "people": 22, "walk_min": 11, "reason": "S2 full; S4 stale, buffer applied",
         "path": [[28.056, 45.432], [28.060, 45.440]], "path_edges": [], "route_ids": ["R3"]},
        {"block": "B04", "place": None, "people": 12, "walk_min": None, "reason": "unassigned: no place within time limit",
         "path": None, "path_edges": None, "route_ids": []},
    ],
    "evacuation_requests": [
        {"place": "S3", "reason": "gas", "status": "awaiting_officer_approval"},
    ],
}


def seg(sid, coords, verdict, conf, source, evidence, s1, osnma, frame, label=LABEL):
    return {"type": "Feature", "geometry": {"type": "LineString", "coordinates": coords},
            "properties": {"id": sid, "verdict": verdict, "conf": conf, "source": source, "label": label,
                           "evidence": evidence, "s1_change": s1, "osnma": osnma, "frame_id": frame, "edge": None}}


routes = {"type": "FeatureCollection", "features": [
    seg("R1", [[28.036, 45.432], [28.040, 45.435]], "CLEAR", 0.91, "REPLAY", "DRONE", 0.12, True, "10781", "SIMULATED"),
    seg("R2", [[28.031, 45.442], [28.038, 45.439]], "BLOCKED", 0.86, "REPLAY", "EMS", 0.71, None, None),
    seg("R3", [[28.052, 45.428], [28.060, 45.440]], "UNSURE", 0.48, "REPLAY", "S1", 0.55, None, None),
]}

def square(lon, lat, d=0.004):
    return [[[lon - d, lat - d], [lon + d, lat - d], [lon + d, lat + d], [lon - d, lat + d], [lon - d, lat - d]]]


# Ingredients for UI-1's CAMF ellipse (IFACE-3 ellipse split): blocks + hazard area.
blocks = {"type": "FeatureCollection", "features": [
    {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": square(lon, lat)},
     "properties": {"id": bid, "pop": pop, "label": LABEL}}
    for bid, lon, lat, pop in [("B01", 28.036, 45.432, 30), ("B02", 28.030, 45.440, 26),
                               ("B03", 28.056, 45.432, 22), ("B04", 28.070, 45.450, 12)]
]}

hazard = {"type": "FeatureCollection", "features": [
    {"type": "Feature",
     "geometry": {"type": "Polygon", "coordinates": square(28.033, 45.441, 0.006)},
     "properties": {"source": "fictional debris cordon", "label": LABEL, "issued_at": NOW}},
]}



def _load_weather_stdlib():
    if _args.no_weather:
        return None
    path = _args.weather
    if path is None:
        env = os.environ.get("WEATHER_FILE")
        path = (env.strip() or None) if env is not None else DEFAULT_WEATHER
    if not path or not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as fh:
        raw = json.load(fh)
    if not isinstance(raw, dict):
        return None
    return {
        "t_c": raw.get("t_c"),
        "rh": raw.get("rh"),
        "rain": bool(raw["rain"]) if raw.get("rain") is not None else None,
        "source": raw.get("source"),
        "ts": raw.get("ts"),
    }


def on_streets(weather):
    """Redraw the hand-placed lines along the walk graph's streets, keeping their ends, ids and verdicts."""
    try:
        import engine  # networkx; optional
    except ImportError:
        return False
    graph = engine._load_graph()
    if not graph:
        return False

    def ll(c):
        return {"lon": c[0], "lat": c[1]}
    # verdict/precompute.py owns the route verdicts once it has run (LADI-v2 frames carry a frame_id): keep its
    # segments rather than overwrite them with the hand-placed R1-R3 below
    pre = os.path.join(OUT, "routes.geojson")
    if os.path.exists(pre):
        with open(pre, encoding="utf-8") as fh:
            kept = json.load(fh).get("features", [])
        if any("frame_id" in (f.get("properties") or {}) for f in kept):
            routes["features"] = kept
    if not any("frame_id" in (r.get("properties") or {}) for r in routes["features"]):
        for r in routes["features"]:
            cs = r["geometry"]["coordinates"]
            path, _ = engine.walk_path(ll(cs[0]), ll(cs[-1]), graph=graph)
            if path:
                r["geometry"]["coordinates"] = path  # several street edges, so "edge" stays None
    # walks go around BLOCKED segments, as the engine's solve does, and name only the segments they really use
    working = graph.copy()
    working.remove_edges_from([e for r in routes["features"] if r["properties"].get("verdict") == "BLOCKED"
                               for e in engine._feature_edges(r, graph)])
    route_edges = engine._route_edge_map(routes["features"])
    for fl in assignment["flows"]:
        if fl["path"]:
            a, b = ll(fl["path"][0]), ll(fl["path"][-1])
            path, edges = engine.walk_path(a, b, graph=working)
            if path:
                fl["path"], fl["path_edges"] = path, edges
                fl["walk_min"] = round(engine.walk_min(a, b, graph=working, dist={}))
                fl["conditions"] = engine.route_conditions(path, weather=weather)  # None without numpy + shapely
                fl["route_ids"] = engine._match_route_ids(edges, route_edges)
    assignment["walk_model"] = engine.walk_model()
    return True


WEATHER = _load_weather_stdlib()
assignment["weather"] = WEATHER
STREETS = on_streets(WEATHER)

files = {
    "places.geojson": {"type": "FeatureCollection", "features": places},
    "assignment.json": assignment,
    "routes.geojson": routes,
    "blocks.geojson": blocks,
    "hazard.geojson": hazard,
}

# Self-check: required IFACE-3 fields and enums.
PLACE_KEYS = {"capacity", "occupancy", "margin_h_low", "margin_h_high", "confidence",
              "freshness", "status", "status_reason", "status_source"}
for f in places:
    p = f["properties"]
    assert PLACE_KEYS <= p.keys(), p["id"]
    assert p["freshness"] in {"LIVE", "ESTIMATED", "STALE"}
    assert p["status"] in {"ok", "degraded", "unusable"}
    assert p["status_source"] in {"LIVE HW", "REPLAY", "SIMULATED", "SCENARIO"}
    assert p["status"] == "ok" or p["status_reason"], p["id"]
    assert p["status"] != "unusable" or p["margin_h_high"] == 0, p["id"]
for r in routes["features"]:
    rp = r["properties"]
    assert rp["verdict"] in {"CLEAR", "BLOCKED", "UNSURE"} and rp["evidence"] in {"EMS", "DRONE", "S1"}, rp
    assert rp["label"] in {"SCENARIO", "SIMULATED", "REAL DATA"} and rp["osnma"] in {True, False, None}, rp
    assert rp["verdict"] == "UNSURE" or rp["conf"] >= 0.7, rp  # 0.7 rule
    assert rp["evidence"] != "DRONE" or rp["frame_id"], rp
    assert rp["evidence"] != "DRONE" or rp["osnma"] or rp["verdict"] == "UNSURE", rp  # Galileo cap
unusable = {f["properties"]["id"] for f in places if f["properties"]["status"] == "unusable"}
assert not any(fl["place"] in unusable for fl in assignment["flows"]), "flow into unusable place"
route_id_set = {r["properties"]["id"] for r in routes["features"]}
for fl in assignment["flows"]:
    assert {"path", "path_edges", "route_ids"} <= fl.keys(), fl
    if fl["place"] is None:
        assert fl["path"] is None and fl["path_edges"] is None and fl["route_ids"] == [], fl
    else:
        assert isinstance(fl["path"], list) and len(fl["path"]) >= 2, fl
        assert isinstance(fl["path_edges"], list), fl
        assert set(fl["route_ids"]) <= route_id_set, fl
assert all(isinstance(b["properties"]["pop"], int) for b in blocks["features"])
assert {"source", "label", "issued_at"} <= hazard["features"][0]["properties"].keys()

os.makedirs(OUT, exist_ok=True)


def write_atomic(name, obj):
    path = os.path.join(OUT, name)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


for name, obj in files.items():
    write_atomic(name, obj)
write_atomic("manifest.json", {"generated_at": NOW, "iface": "IFACE-3", "version": 1, "label": LABEL,
                               "files": sorted(files)})
print(f"wrote {len(files) + 1} files to {OUT}" + (" (paths on OSM streets)" if STREETS else " (straight-line paths)"))
