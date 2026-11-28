"""CORRIDOR-1: Humanitarian corridors between medical points and hospitals/depots.

Usage:
  python engine/corridors.py --places data/out/sample/places.geojson \
      --routes data/out/sample/routes.geojson \
      --endpoints engine/corridor_endpoints.sample.json \
      --out data/out/sample/corridors.geojson
"""
import argparse
import functools
import json
import math
import os

try:
    from . import engine
except ImportError:
    import engine

UNSURE_FACTOR = 2  # SCENARIO exposure multiplier (matches engine._walk_with_verdicts)
FROM_KINDS = {"medpoint"}
TO_KINDS = {"hospital", "depot"}
ALL_KINDS = FROM_KINDS | TO_KINDS


def load_endpoints(places_path=None, endpoints_path=None):
    """Collect medpoint, hospital, and depot endpoints from places GeoJSON and/or JSON list."""
    by_id = {}
    if places_path:
        with open(places_path, encoding="utf-8") as fh:
            data = json.load(fh)
        for feat in data.get("features", []):
            props = feat.get("properties") or {}
            coords = (feat.get("geometry") or {}).get("coordinates")
            if props.get("kind") in ALL_KINDS and props.get("id") and coords:
                by_id[props["id"]] = {
                    "id": props["id"],
                    "kind": props["kind"],
                    "lon": coords[0],
                    "lat": coords[1],
                }
    if endpoints_path:
        with open(endpoints_path, encoding="utf-8") as fh:
            items = json.load(fh)
        for item in items:
            if item.get("kind") in ALL_KINDS and item.get("id"):
                by_id[item["id"]] = {
                    "id": item["id"],
                    "kind": item["kind"],
                    "lon": item["lon"],
                    "lat": item["lat"],
                }
    return list(by_id.values())


def _corridor_source(route_ids, route_sources):
    sources = {route_sources[rid] for rid in route_ids if route_sources.get(rid)}
    for src in ("LIVE HW", "REPLAY", "SIMULATED", "SCENARIO"):
        if src in sources:
            return src
    return "SCENARIO"


def plan_corridors(endpoints, route_features=(), *, graph=None):
    """Compute least-exposed corridor from each medpoint to any hospital or depot."""
    prev_graph, prev_dist = engine._graph, engine._dist
    if graph is not None:
        engine._graph, engine._dist = graph, {}
        engine._snap.cache_clear()
        engine._walk_with_verdicts.cache_clear()
    try:
        walk, _, _ = engine._route_walk(route_features)
        active_graph = walk.keywords.get("graph") if isinstance(walk, functools.partial) else None
        route_edges = engine._route_edge_map(route_features)
        unsure_ids = {
            f["properties"]["id"]
            for f in route_features
            if (f.get("properties") or {}).get("verdict") == "UNSURE" and f["properties"].get("id")
        }
        route_sources = {
            f["properties"]["id"]: f["properties"].get("source")
            for f in route_features
            if (f.get("properties") or {}).get("id")
        }

        medpoints = [e for e in endpoints if e.get("kind") in FROM_KINDS]
        targets = [e for e in endpoints if e.get("kind") in TO_KINDS]

        features = []
        for src in medpoints:
            best = None
            for dst in targets:
                cost = walk(src, dst)
                if math.isfinite(cost):
                    cand = (cost, dst["id"], dst)
                    if best is None or cand[:2] < best[:2]:
                        best = cand

            if best is not None:
                cost, _, dst = best
                coords, edges = engine.walk_path(src, dst, graph=active_graph)
            else:
                cost, dst, coords, edges = None, None, None, None

            if coords is None:
                features.append({
                    "type": "Feature",
                    "geometry": None,
                    "properties": {
                        "id": f"C-{src['id']}",
                        "from": src["id"],
                        "to": None,
                        "minutes": None,
                        "route_ids": [],
                        "unsure_segments": 0,
                        "status": "NO_CORRIDOR",
                        "role": "courier",
                        "visibility": "officer",
                        "source": "SCENARIO",
                        "label": "SCENARIO",
                    },
                })
            else:
                rids = engine._match_route_ids(edges, route_edges)
                features.append({
                    "type": "Feature",
                    "geometry": {"type": "LineString", "coordinates": coords},
                    "properties": {
                        "id": f"C-{src['id']}",
                        "from": src["id"],
                        "to": dst["id"],
                        "minutes": round(cost, 1),
                        "route_ids": rids,
                        "unsure_segments": sum(1 for rid in rids if rid in unsure_ids),
                        "status": "OPEN",
                        "role": "courier",
                        "visibility": "officer",
                        "source": _corridor_source(rids, route_sources),
                        "label": "SCENARIO",
                    },
                })
        return {"type": "FeatureCollection", "features": features}
    finally:
        if graph is not None:
            engine._graph, engine._dist = prev_graph, prev_dist
            engine._snap.cache_clear()
            engine._walk_with_verdicts.cache_clear()


def run(places_path=None, routes_path=None, endpoints_path=None, out_path=None):
    endpoints = load_endpoints(places_path, endpoints_path)
    route_features = []
    if routes_path:
        with open(routes_path, encoding="utf-8") as fh:
            route_features = json.load(fh).get("features", [])
    fc = plan_corridors(endpoints, route_features)
    if out_path:
        os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
        engine.write_atomic(out_path, fc)
    return fc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--places", help="places.geojson with medpoint/hospital/depot features")
    ap.add_argument("--routes", help="routes.geojson with route verdicts")
    ap.add_argument("--endpoints", help="JSON list of SCENARIO endpoints")
    ap.add_argument("--out", default=os.path.join("data", "out", "sample", "corridors.geojson"))
    a = ap.parse_args()
    fc = run(a.places, a.routes, a.endpoints, a.out)
    print(f"wrote {len(fc['features'])} corridors -> {a.out}")


if __name__ == "__main__":
    main()
