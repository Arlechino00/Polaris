"""ENGINE-1: IFACE-2 node events -> IFACE-3 files (places, assignment, routes, blocks, hazard).

Usage:
  python engine/engine.py --events data/node_events.sample.jsonl --out data/out
  python engine/engine.py --events data/build/node_events.jsonl --out data/out --watch

shortcut: walking time is straight-line distance x detour at a fixed speed (label STUB);
          upgrade to the OSMnx walk graph with Tobler speed once the graph cache lands.
shortcut: margins are scenario constants scaled by status/staleness, not a Hawkes model yet.
Thresholds are placeholders to verify before pitching.
"""
import argparse
import functools
import json
import math
import os
import time
from datetime import datetime, timezone

import networkx as nx

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_SCENARIO = os.path.join(HERE, "scenario_galati.json")

WALK_KMH, DETOUR = 4.5, 1.3          # STUB walking model
CO_WARN, CO_ALARM = 35, 50           # ppm, placeholders (verify)
CO2_WARN = 1500                      # ppm, placeholder (verify)
CONFIRM_S = 120                      # a second signal within this window confirms an alarm
# truth label from how the event arrived (gabi200 #19); an unknown link never reads as live
LINK_SOURCE = {"serial": "LIVE HW", "ble": "LIVE HW", "sim": "REPLAY", "meshsim": "SIMULATED"}
CERTIFIED = {"gas_alarm"}            # certified detector: one trip makes the shelter unusable (officer still approves evacuation)
STALE_S = 90                         # no frame for this long -> STALE (matches gateway silence)
UNASSIGNED_COST = 10_000


def parse_ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def iso(dt):
    return dt.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def line_min(a, b):
    lat = math.radians((a["lat"] + b["lat"]) / 2)
    dx = (a["lon"] - b["lon"]) * 111.32 * math.cos(lat)
    dy = (a["lat"] - b["lat"]) * 110.57
    return math.hypot(dx, dy) / WALK_KMH * 60


# Walk graph from engine/walkgraph.py (OSM + DEM, Tobler). Missing file -> STUB straight line x DETOUR.
WALK_GRAPH = os.environ.get("WALK_GRAPH", os.path.join(os.path.dirname(HERE), "data", "build", "walk_galati.pkl"))
_graph, _dist = None, {}


def _load_graph():
    global _graph
    if _graph is None:
        _graph = False
        if os.path.exists(WALK_GRAPH):
            import pickle
            with open(WALK_GRAPH, "rb") as fh:
                _graph = pickle.load(fh)  # own build output, not untrusted input
    return _graph


@functools.lru_cache(maxsize=4096)
def _snap(lon, lat):
    # shortcut: linear scan (~10k nodes, cached per point); upgrade to a KD-tree for a county graph
    G = _graph
    n = min(G.nodes, key=lambda k: (G.nodes[k]["x"] - lon) ** 2 + (G.nodes[k]["y"] - lat) ** 2)
    return n, line_min({"lon": lon, "lat": lat}, {"lon": G.nodes[n]["x"], "lat": G.nodes[n]["y"]})


def walk_model():
    return "OSM walk graph + Tobler (DEM)" if _load_graph() else "STUB straight line x1.3"


def walk_min(a, b, *, graph=None, dist=None):
    """Walking minutes from a to b; b is a place, so its Dijkstra tree is cached across solves."""
    if graph is None:
        graph, dist = _load_graph(), _dist
    if not graph:
        return line_min(a, b) * DETOUR
    na, ma = _snap(a["lon"], a["lat"])
    nb, mb = _snap(b["lon"], b["lat"])
    if nb not in dist:
        dist[nb] = nx.single_source_dijkstra_path_length(graph, nb, cutoff=120, weight="min")
    d = dist[nb].get(na)
    return math.inf if d is None else d + ma + mb


def walk_path(a, b, *, graph=None):
    """Shortest walking path (coords, edges) from a to b on the active walk graph."""
    if graph is None:
        graph = _load_graph()
    start = [round(a["lon"], 6), round(a["lat"], 6)]
    end = [round(b["lon"], 6), round(b["lat"], 6)]
    if not graph:
        return [start, end], []
    na, _ = _snap(a["lon"], a["lat"])
    nb, _ = _snap(b["lon"], b["lat"])
    try:
        _, nodes = nx.bidirectional_dijkstra(graph, na, nb, weight="min")
    except nx.NetworkXNoPath:
        return None, None
    coords = [start]
    for n in nodes:
        pt = [round(graph.nodes[n]["x"], 6), round(graph.nodes[n]["y"], 6)]
        if pt != coords[-1]:
            coords.append(pt)
    if end != coords[-1]:
        coords.append(end)
    edges = [[nodes[i], nodes[i + 1]] for i in range(len(nodes) - 1)]
    return coords, edges


def _route_edge_map(features):
    """Map undirected walk-graph edge (min(u,v), max(u,v)) -> route segment IDs."""
    out = {}
    for feature in features:
        props = feature.get("properties") or {}
        edge, rid = props.get("edge"), props.get("id")
        if rid and isinstance(edge, (list, tuple)) and len(edge) == 2:
            u, v = edge
            key = (u, v) if u <= v else (v, u)
            out.setdefault(key, []).append(rid)
    return out


def _match_route_ids(edges, route_edges):
    if not edges or not route_edges:
        return []
    seen, out = set(), []
    for u, v in edges:
        for rid in route_edges.get((u, v) if u <= v else (v, u), ()):
            if rid not in seen:
                seen.add(rid)
                out.append(rid)
    return out


@functools.lru_cache(maxsize=1)
def _walk_with_verdicts(graph, blocked, unsure):
    working = graph.copy()
    for u, v in unsure:
        working[u][v]["min"] = 2 * graph[u][v]["min"]
    working.remove_edges_from(blocked)
    return functools.partial(walk_min, graph=working, dist={})


def _route_walk(features):
    graph = _load_graph()
    if not graph:
        return walk_min, 0, len(features)
    blocked, unsure = set(), set()
    missing = 0
    for feature in features:
        props = feature["properties"]
        edge = props.get("edge")
        if edge is None or not graph.has_edge(*edge):
            missing += 1
        elif props["verdict"] == "BLOCKED":
            blocked.add(tuple(edge))
        elif props["verdict"] == "UNSURE":
            unsure.add(tuple(edge))
    walk = _walk_with_verdicts(graph, frozenset(blocked), frozenset(unsure)) if blocked or unsure else walk_min
    return walk, len(blocked) + len(unsure), missing  # applied = edges changed; CLEAR changes nothing


def read_events(path):
    out = []
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError:
                    pass  # a half-written last line; the writer appends whole lines, so it lands next poll
    return out


def env_level(e):
    """Classify one shelter_env reading: (level, reason). Missing fields mean 'not sensed'."""
    if e.get("gas_alarm") or e.get("smoke") or e.get("water"):
        return "alarm", next(k for k in ("gas_alarm", "smoke", "water") if e.get(k))
    if e.get("co_ppm") is not None and e["co_ppm"] >= CO_ALARM:
        return "alarm", "co_ppm"
    if e.get("door") == "locked":
        return "alarm", "door"
    if e.get("gas") or (e.get("co_ppm") is not None and e["co_ppm"] >= CO_WARN):
        return "warn", "gas" if e.get("gas") else "co_ppm"
    if e.get("co2_ppm") is not None and e["co2_ppm"] >= CO2_WARN:
        return "warn", "co2_ppm"
    if e.get("power") == "lost":
        return "warn", "power"
    return "ok", None


def node_states(events, now):
    """Fold events into per-node state: occupancy, status, freshness."""
    st = {}
    for e in sorted(events, key=lambda e: e.get("rx_ts", "")):
        if e.get("auth") not in ("ok", "gateway"):
            continue
        n = st.setdefault(e["node"], {"space_left": None, "capacity": None, "status": "ok",
                                      "reason": None, "last_rx": None, "silent": False, "last_bad": None, "link": None})
        ts = parse_ts(e["rx_ts"])
        n["link"] = e.get("link") or n["link"]
        t = e["type"]
        if t == "node_silent":
            n["silent"] = True
            continue
        if t == "node_back":
            n["silent"] = False
            continue
        n["last_rx"] = ts
        if t == "shelter_status":
            n["space_left"], n["capacity"] = e.get("space_left"), e.get("capacity")
        elif t == "shelter_env" and n["status"] != "unusable":  # unusable latches until an officer clears it
            level, reason = env_level(e)
            recent_bad = n["last_bad"] and (ts - n["last_bad"]).total_seconds() <= CONFIRM_S
            # a certified gas detector trip stands alone (team decision); cheap sensors need a second signal
            if level == "alarm" and (recent_bad or reason in CERTIFIED):
                n["status"], n["reason"] = "unusable", reason
            elif level == "alarm":
                n["status"], n["reason"] = "degraded", f"suspect_fault:{reason}"  # single spike, unconfirmed
            elif level == "warn":
                n["status"], n["reason"] = "degraded", reason
            else:
                n["status"], n["reason"] = "ok", None
            n["last_bad"] = ts if level != "ok" else None
    for n in st.values():
        age = (now - n["last_rx"]).total_seconds() if n["last_rx"] else None
        n["age_s"] = age
        n["fresh"] = "STALE" if n["silent"] or age is None or age > STALE_S else "LIVE"
    return st


def build_places(scn, states):
    feats = {}
    for p in scn["places"]:
        n = states.get(p["id"])
        lo, hi = p["margin_h"]
        cap = (n and n["capacity"]) or p["capacity"]
        occ = cap - n["space_left"] if n and n["space_left"] is not None else None
        status, reason = (n["status"], n["reason"]) if n else ("ok", None)
        fresh = n["fresh"] if n else "ESTIMATED"
        if status == "degraded":
            lo, hi = lo * 0.5, hi * 0.5
        if fresh == "STALE":  # uncertainty grows with silence: widen both ends
            w = 1 + (n["age_s"] or STALE_S) / 600 if n else 1.5
            lo, hi = lo / w, hi * w
            if status == "ok":
                status, reason = "degraded", "stale_feed"
        if status == "unusable":
            lo = hi = 0.0
        conf = "low" if fresh != "LIVE" or (reason or "").startswith("suspect") else "medium"
        feats[p["id"]] = {"type": "Feature", "geometry": {"type": "Point", "coordinates": [p["lon"], p["lat"]]},
                          "properties": {"id": p["id"], "name": p["name"], "kind": p["kind"], "label": scn["label"],
                                         "capacity": cap, "occupancy": occ,
                                         "margin_h_low": round(lo, 2), "margin_h_high": round(hi, 2),
                                         "confidence": conf, "freshness": fresh, "status": status,
                                         "status_reason": reason,
                                         "status_source": LINK_SOURCE.get(n["link"], scn["label"]) if n else scn["label"]}}
    return feats


def assign(scn, places, walk=walk_min, route_edges=None):
    """Capacity-limited min-cost flow: blocks + evacuees of unusable shelters -> usable shelters."""
    limit, buf = scn["walk_limit_min"], scn["buffer_people"]
    active_graph = walk.keywords.get("graph") if isinstance(walk, functools.partial) else None
    G = nx.DiGraph()
    G.add_node("sink", demand=0)
    sources = [(b["id"], b, b["pop"]) for b in scn["blocks"]]
    for pid, f in places.items():
        pr = f["properties"]
        if pr["kind"] == "shelter" and pr["status"] == "unusable" and pr["occupancy"]:
            loc = {"lon": f["geometry"]["coordinates"][0], "lat": f["geometry"]["coordinates"][1]}
            sources.append((f"evac:{pid}", loc, pr["occupancy"]))
    total = 0
    for sid, loc, people in sources:
        G.add_node(sid, demand=-people)
        total += people
        G.add_edge(sid, "sink", capacity=people, weight=UNASSIGNED_COST)  # overflow: never infeasible
        for pid, f in places.items():
            pr = f["properties"]
            # medical tents take critical cases only; stale shelters count as full for new arrivals
            if pr["kind"] != "shelter" or pr["status"] == "unusable" or pr["freshness"] == "STALE":
                continue
            ploc = {"lon": f["geometry"]["coordinates"][0], "lat": f["geometry"]["coordinates"][1]}
            m = walk(loc, ploc)
            if m <= limit and m <= pr["margin_h_low"] * 60:
                G.add_edge(sid, pid, capacity=people, weight=round(m * 10))
    for pid, f in places.items():
        pr = f["properties"]
        if G.has_node(pid):
            free = pr["capacity"] - (pr["occupancy"] or 0) - buf
            G.add_edge(pid, "sink", capacity=max(0, free), weight=0)
    G.nodes["sink"]["demand"] = total
    flow = nx.min_cost_flow(G)
    flows, srcs = [], {s[0]: s for s in sources}
    for sid, (_, loc, people) in srcs.items():
        for dst, q in flow[sid].items():
            if not q:
                continue
            if dst == "sink":
                flows.append({"block": sid, "place": None, "people": q, "walk_min": None,
                              "reason": _unassigned_reason(G, sid, loc, places, walk, limit),
                              "path": None, "path_edges": None, "route_ids": []})
            else:
                f = places[dst]
                ploc = {"lon": f["geometry"]["coordinates"][0], "lat": f["geometry"]["coordinates"][1]}
                m = walk(loc, ploc)
                coords, edges = walk_path(loc, ploc, graph=active_graph)
                flows.append({"block": sid, "place": dst, "people": q, "walk_min": round(m, 1),
                              "reason": "evacuating unusable shelter" if sid.startswith("evac:") else "lowest walk time with space",
                              "path": coords, "path_edges": edges,
                              "route_ids": _match_route_ids(edges, route_edges)})
    return flows


def _unassigned_reason(G, sid, loc, places, walk, limit):
    """Say why people are left over: places in reach are full, or every usable shelter is too far."""
    if any(n != "sink" for n in G.successors(sid)):
        return "unassigned: shelters within reach are full"
    times = [(walk(loc, {"lon": f["geometry"]["coordinates"][0], "lat": f["geometry"]["coordinates"][1]}), pid)
             for pid, f in places.items()
             if f["properties"]["kind"] == "shelter" and f["properties"]["status"] != "unusable"
             and f["properties"]["freshness"] != "STALE"]
    if not times:
        return "unassigned: no usable shelter"
    m, pid = min(times)
    if m > limit:
        return f"unassigned: beyond the {limit} min walk limit (nearest usable {pid}, {m:.1f} min)"
    return f"unassigned: nearest usable {pid} ({m:.1f} min) runs out of time margin first"


def block_square(b, d=0.004):
    # shortcut: fixed-size square around the block centre; upgrade to GHSL cell outlines with real blocks
    x, y = b["lon"], b["lat"]
    return [[x - d, y - d], [x + d, y - d], [x + d, y + d], [x - d, y + d], [x - d, y - d]]


def write_atomic(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=1, ensure_ascii=False)
    os.replace(tmp, path)


def run_once(events_path, scenario_path, out_dir, now=None, routes_path=None):
    t0 = time.perf_counter()
    with open(scenario_path, encoding="utf-8") as fh:
        scn = json.load(fh)
    events = read_events(events_path)
    if now is None:  # replay files: use the newest event as 'now' so results are reproducible
        stamps = [parse_ts(e["rx_ts"]) for e in events if "rx_ts" in e]
        now = max(stamps) if stamps else datetime.now(timezone.utc)
    walk = walk_min
    if routes_path is not None:
        with open(routes_path, encoding="utf-8") as fh:
            routes = json.load(fh)
        walk, routes_applied, routes_missing = _route_walk(routes["features"])
    else:
        features = [{"type": "Feature", "geometry": e["geometry"],
                     "properties": {"id": e.get("segment", e["node"]), "verdict": e["verdict"], "conf": e.get("conf"),
                                    "source": e.get("source", "REPLAY"), "label": e.get("label", "REPLAY")}}
                    for e in events if e.get("type") == "route_verdict" and "geometry" in e]
        routes = {"type": "FeatureCollection", "features": features}
    places = build_places(scn, node_states(events, now))
    flows = assign(scn, places, walk, route_edges=_route_edge_map(routes["features"]))
    gen = iso(now)
    evac = [{"place": pid, "reason": f["properties"]["status_reason"], "status": "awaiting_officer_approval"}
            for pid, f in places.items() if f["properties"]["status"] == "unusable"]
    lbl = scn["label"]
    files = {
        "places.geojson": {"type": "FeatureCollection", "features": list(places.values())},
        "assignment.json": {"generated_at": gen, "label": lbl, "solver": "networkx min_cost_flow",
                            "walk_model": walk_model(), "flows": flows, "evacuation_requests": evac},
        "routes.geojson": routes,
        "blocks.geojson": {"type": "FeatureCollection", "features": [
            {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [block_square(b)]},
             "properties": {"id": b["id"], "pop": b["pop"], "label": lbl}} for b in scn["blocks"]]},
        "hazard.geojson": {"type": "FeatureCollection", "features": [
            {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [scn["hazard"]["polygon"]]},
             "properties": {"source": scn["hazard"]["source"], "label": lbl, "issued_at": scn["hazard"]["issued_at"]}}]},
    }
    os.makedirs(out_dir, exist_ok=True)
    for name, obj in files.items():
        write_atomic(os.path.join(out_dir, name), obj)
    ms = round((time.perf_counter() - t0) * 1000, 1)
    manifest = {"generated_at": gen, "iface": "IFACE-3", "version": 1, "label": lbl,
                "files": sorted(files), "solve_ms": ms, "events_read": len(events), "walk_model": walk_model()}
    if routes_path is not None:
        manifest.update(routes_applied=routes_applied, routes_missing=routes_missing)
    write_atomic(os.path.join(out_dir, "manifest.json"), manifest)
    return ms


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", required=True)
    ap.add_argument("--scenario", default=DEFAULT_SCENARIO)
    ap.add_argument("--out", default=os.path.join("data", "out"))
    ap.add_argument("--routes", help="precomputed route verdict GeoJSON")
    ap.add_argument("--watch", action="store_true", help="re-solve whenever the events file changes")
    a = ap.parse_args()
    if not a.watch:
        print(f"solved in {run_once(a.events, a.scenario, a.out, routes_path=a.routes)} ms -> {a.out}")
        return
    last = None
    while True:
        m = os.path.getmtime(a.events) if os.path.exists(a.events) else None
        if m != last:
            last = m
            ms = run_once(a.events, a.scenario, a.out, now=datetime.now(timezone.utc), routes_path=a.routes)
            print(f"solved in {ms} ms")
        time.sleep(0.25)


if __name__ == "__main__":
    main()
