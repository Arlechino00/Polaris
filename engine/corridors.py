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
import sys
import time
from pathlib import Path

try:
    from . import engine
except ImportError:
    import engine

UNSURE_FACTOR = 2  # SCENARIO exposure multiplier (matches engine._walk_with_verdicts)
FROM_KINDS = {"medpoint", "medical_tent"}
TO_KINDS = {"hospital", "depot"}
ALL_KINDS = FROM_KINDS | TO_KINDS
ROOT = Path(__file__).resolve().parent.parent
SAMPLE_PLACES = ROOT / "data" / "out" / "sample" / "places.geojson"
SAMPLE_ENDPOINTS = ROOT / "engine" / "corridor_endpoints.sample.json"
FACILITIES_PATH = ROOT / "ui" / "public" / "basemap" / "facilities.geojson"


def load_endpoints(places_path=None, endpoints_path=None):
    """Collect medical points, hospitals, and depots from places, scenario, and OSM data."""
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
    if endpoints_path is None and places_path and Path(places_path).resolve() == SAMPLE_PLACES:
        endpoints_path = SAMPLE_ENDPOINTS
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
                    "name": item.get("name"),
                    "label": item.get("label"),
                }
    if FACILITIES_PATH.is_file():
        with FACILITIES_PATH.open(encoding="utf-8") as fh:
            facilities = json.load(fh)
        for feat in facilities.get("features", []):
            props = feat.get("properties") or {}
            geom = feat.get("geometry") or {}
            if geom.get("type") != "Point" or "hospital" not in (props.get("amenity"), props.get("kind")):
                continue
            lon, lat = geom["coordinates"][:2]
            hospital_id = str(props.get("id") or feat.get("id") or f"OSM-hospital-{lon},{lat}")
            by_id[hospital_id] = {
                "id": hospital_id,
                "kind": "hospital",
                "lon": lon,
                "lat": lat,
                "name": props.get("name"),
                "label": "REAL DATA",
                "attribution": "\u00a9 OpenStreetMap contributors, ODbL",
            }
    return list(by_id.values())


def _corridor_source(route_ids, route_sources):
    sources = {route_sources[rid] for rid in route_ids if route_sources.get(rid)}
    for src in ("LIVE HW", "REPLAY", "SIMULATED", "SCENARIO"):
        if src in sources:
            return src
    return "SCENARIO"


def plan_corridors(endpoints, route_features=(), *, graph=None, weather=engine._UNSET):
    """Compute least-exposed corridor from each medpoint to any hospital or depot."""
    if weather is engine._UNSET:
        weather = engine.load_weather()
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
                        "id": f"K-{src['id']}",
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
                destination_metadata = {
                    f"to_{key}": dst[key] for key in ("name", "label", "attribution")
                    if dst.get(key) is not None
                }
                features.append({
                    "type": "Feature",
                    "geometry": {"type": "LineString", "coordinates": coords},
                    "properties": {
                        "id": f"K-{src['id']}",
                        "from": src["id"],
                        "to": dst["id"],
                        **destination_metadata,
                        "minutes": round(cost, 1),
                        "route_ids": rids,
                        "unsure_segments": sum(1 for rid in rids if rid in unsure_ids),
                        "status": "OPEN",
                        "role": "courier",
                        "visibility": "officer",
                        "source": _corridor_source(rids, route_sources),
                        "label": "SCENARIO",
                        "conditions": engine.route_conditions(coords, weather=weather),
                    },
                })
        return {"type": "FeatureCollection", "weather": weather, "features": features}
    finally:
        if graph is not None:
            engine._graph, engine._dist = prev_graph, prev_dist
            engine._snap.cache_clear()
            engine._walk_with_verdicts.cache_clear()


def run(places_path=None, routes_path=None, endpoints_path=None, out_path=None, weather_path=engine._UNSET):
    endpoints = load_endpoints(places_path, endpoints_path)
    route_features = []
    if routes_path:
        with open(routes_path, encoding="utf-8") as fh:
            route_features = json.load(fh).get("features", [])
    weather = engine.load_weather(weather_path)
    fc = plan_corridors(endpoints, route_features, weather=weather)
    if out_path:
        os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
        engine.write_atomic(os.fspath(out_path), fc)
    return fc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--places", help="places.geojson with medical_tent/medpoint/hospital/depot features")
    ap.add_argument("--routes", help="routes.geojson with route verdicts")
    ap.add_argument("--endpoints", help="JSON list of SCENARIO endpoints")
    ap.add_argument("--out", default=os.path.join("data", "out", "sample", "corridors.geojson"))
    ap.add_argument("--weather", help="street weather JSON file (defaults to WEATHER_FILE env or data/weather_galati.replay.json)")
    ap.add_argument("--no-weather", action="store_true", help="disable street weather loading")
    ap.add_argument("--watch", action="store_true", help="Replan when an input file changes")
    a = ap.parse_args()
    weather_path = None if a.no_weather else (a.weather if a.weather is not None else engine._UNSET)

    def replan():
        fc = run(a.places, a.routes, a.endpoints, a.out, weather_path=weather_path)
        print(f"wrote {len(fc['features'])} corridors -> {a.out}", flush=True)

    if not a.watch:
        replan()
        return

    resolved_weather = engine._resolve_weather_path(weather_path)
    inputs = [Path(path) for path in (a.places, a.routes, a.endpoints) if path]
    if resolved_weather and os.path.exists(resolved_weather):
        inputs.append(Path(resolved_weather))
    previous = None
    try:
        while True:
            try:
                mtimes = tuple(path.stat().st_mtime_ns for path in inputs)
                if mtimes != previous:
                    replan()
                    previous = mtimes
            except (FileNotFoundError, json.JSONDecodeError) as exc:
                print(f"waiting for corridor inputs: {exc}", file=sys.stderr)
            time.sleep(1)
    except KeyboardInterrupt:
        return


if __name__ == "__main__":
    main()
