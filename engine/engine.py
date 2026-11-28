"""ENGINE-1: IFACE-2 node events -> IFACE-3 files (places, assignment, routes, blocks, hazard).

Usage:
  python engine/engine.py --events data/node_events.sample.jsonl --out data/out
  python engine/engine.py --events data/build/node_events.jsonl --out data/out --watch

shortcut: walking time is straight-line distance x detour at a fixed speed (label STUB);
          upgrade to the OSMnx walk graph with Tobler speed once the graph cache lands.
margins: exponential-kernel Hawkes hazard rate + 1D Kalman holdover in engine/margin.py (parameters SCENARIO).
Thresholds are placeholders to verify before pitching.
"""
import argparse
import functools
import json
import math
import os
import sys
import time
from datetime import datetime, timezone

import networkx as nx

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from margin import MODEL_LABEL as MARGIN_MODEL, compute_margin  # noqa: E402
try:
    from route_profile import profile as _route_profile  # noqa: E402  (numpy + shapely; optional)
except ImportError:
    _route_profile = None
DEFAULT_SCENARIO = os.path.join(HERE, "scenario_galati.json")
DEFAULT_WEATHER = os.path.join(os.path.dirname(HERE), "data", "weather_galati.replay.json")
_UNSET = object()

WALK_KMH, DETOUR = 4.5, 1.3          # STUB walking model
CO_WARN, CO_ALARM = 30, 50           # ppm (CO_WARN = WHO 1 h, matches firmware/console)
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


def _resolve_weather_path(path=_UNSET):
    if path is None:
        return None
    if path is _UNSET:
        env = os.environ.get("WEATHER_FILE")
        if env is not None:
            return env.strip() or None
        return DEFAULT_WEATHER
    return path


def load_weather(path=_UNSET):
    """Load street weather JSON (never shelter-air temp_c). Returns dict or None if absent/disabled."""
    resolved = _resolve_weather_path(path)
    if not resolved or not os.path.exists(resolved):
        return None
    with open(resolved, encoding="utf-8") as fh:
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


def route_conditions(coords, weather=None):
    """What a route is like on the ground (climb, steps, unpaved, woodland, low ground, lighting, weather), or None."""
    if _route_profile is None or not coords or len(coords) < 2:
        return None
    w = None
    if weather:
        w = {k: weather[k] for k in ("t_c", "rh", "rain", "source") if k in weather and weather[k] is not None}
    try:
        return _route_profile(coords, weather=w)
    except ValueError:
        return None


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


def _nearest(graph, pt):
    """Nearest walk-graph node to {lon, lat} on the given graph (linear scan; routes.geojson has few features)."""
    return min(graph.nodes, key=lambda n: (graph.nodes[n]["x"] - pt["lon"]) ** 2 + (graph.nodes[n]["y"] - pt["lat"]) ** 2)


@functools.lru_cache(maxsize=2)
def _graph_coord_index(graph):
    return {(round(d["x"], 5), round(d["y"], 5)): n for n, d in graph.nodes(data=True)}


def _feature_edges(feature, graph):
    """Resolve a routes.geojson feature to walk-graph edges: explicit props['edge'] or LineString geometry."""
    props = feature.get("properties") or {}
    edge = props.get("edge")
    if edge is not None:
        if isinstance(edge, (list, tuple)) and len(edge) == 2 and graph.has_edge(*edge):
            u, v = edge
            return [(u, v) if u <= v else (v, u)]
        return []
    geom = feature.get("geometry") or {}
    coords = geom.get("coordinates") if geom.get("type") == "LineString" else None
    if not coords or len(coords) < 2:
        return []
    idx = _graph_coord_index(graph)
    matched, seen = [], set()
    for a, b in zip(coords, coords[1:]):
        u = idx.get((round(a[0], 5), round(a[1], 5)))
        v = idx.get((round(b[0], 5), round(b[1], 5)))
        if u is not None and v is not None and u != v and graph.has_edge(u, v):
            key = (u, v) if u <= v else (v, u)
            if key not in seen:
                seen.add(key)
                matched.append(key)
    if matched:
        return matched
    # Fallback for 2-point or differently-snapped geometries: snap endpoints within 150 m and take shortest path.
    a0, b0 = {"lon": coords[0][0], "lat": coords[0][1]}, {"lon": coords[-1][0], "lat": coords[-1][1]}
    u = _nearest(graph, a0)
    v = _nearest(graph, b0)
    if u == v:
        return []
    du = line_min(a0, {"lon": graph.nodes[u]["x"], "lat": graph.nodes[u]["y"]}) * WALK_KMH * 1000 / 60
    dv = line_min(b0, {"lon": graph.nodes[v]["x"], "lat": graph.nodes[v]["y"]}) * WALK_KMH * 1000 / 60
    if du > 150 or dv > 150:
        return []
    try:
        nodes = nx.shortest_path(graph, u, v, weight="min")
    except nx.NetworkXNoPath:
        return []
    for n0, n1 in zip(nodes, nodes[1:]):
        key = (n0, n1) if n0 <= n1 else (n1, n0)
        if key not in seen:
            seen.add(key)
            matched.append(key)
    return matched


def _route_edge_map(features):
    """Map undirected walk-graph edge (min(u,v), max(u,v)) -> route segment IDs."""
    graph = _load_graph()
    out = {}
    for feature in features:
        props = feature.get("properties") or {}
        rid = props.get("id")
        if not rid:
            continue
        if graph:
            edges = _feature_edges(feature, graph)
        else:
            edge = props.get("edge")
            edges = [(edge[0], edge[1]) if edge[0] <= edge[1] else (edge[1], edge[0])] \
                if isinstance(edge, (list, tuple)) and len(edge) == 2 else []
        for key in edges:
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
        edges = _feature_edges(feature, graph)
        if not edges:
            missing += 1
        elif props["verdict"] == "BLOCKED":
            blocked.update(edges)
        elif props["verdict"] == "UNSURE":
            unsure.update(edges)
    walk = _walk_with_verdicts(graph, frozenset(blocked), frozenset(unsure)) if blocked or unsure else walk_min
    return walk, len(blocked) + len(unsure), missing  # applied = edges changed; CLEAR changes nothing


# #18: route-node road reports (IFACE-2) -> route segments. Debris matches verdict/precompute.py.
NODE_ROAD_VERDICT = {"road_blocked": "BLOCKED", "debris": "BLOCKED", "passage_confirmed": "CLEAR"}


def _on_graph(coords, graph):
    """True only if every vertex is a graph node and consecutive vertices share an edge: no snapping."""
    idx = _graph_coord_index(graph)
    ids = [idx.get((round(c[0], 5), round(c[1], 5))) for c in coords]
    return len(ids) >= 2 and None not in ids and all(graph.has_edge(a, b) for a, b in zip(ids, ids[1:]))


def node_road_features(events, graph):
    """Latest report per route-node segment -> (routes.geojson features, rejected reports with a reason)."""
    latest = {}
    for e in events:  # the event file is in arrival order, so the last report per segment wins
        if e.get("type") in NODE_ROAD_VERDICT and e.get("auth") == "ok":
            latest[f"{e.get('node')}:{e.get('edge_ref')}"] = e
    feats, rejected = [], []
    for seg, e in latest.items():
        edge = e.get("edge") if isinstance(e.get("edge"), dict) else {}
        coords = edge.get("coords")
        if not coords:
            reason = "segment not in the gateway edge map (nodes/gateway/edge_map.json)"
        elif not graph:
            reason = "no walk graph loaded"
        elif not _on_graph(coords, graph):
            reason = f"segment not on this walk graph (mapped on {edge.get('graph')}); re-run map_edges.py"
        elif (e.get("assess") or {}).get("label") == "sensor_fault":
            reason = "gateway assessed the report as a sensor fault"
        else:
            reason = None
        if reason:
            rejected.append({"segment": seg, "node": e.get("node"), "type": e["type"], "rx_ts": e.get("rx_ts"),
                             "reason": reason})
            continue
        src = LINK_SOURCE.get(e.get("link"), "SCENARIO")
        feats.append({"type": "Feature", "geometry": {"type": "LineString", "coordinates": coords},
                      "properties": {"id": seg, "verdict": NODE_ROAD_VERDICT[e["type"]],
                                     "conf": (e.get("assess") or {}).get("conf"), "source": src,
                                     "label": edge.get("label", "SCENARIO"), "evidence": "NODE",
                                     "node": e.get("node"), "name": edge.get("name"), "obs_ts": e.get("rx_ts"),
                                     "edge": None}})
    return feats, rejected


def read_jsonl(path):
    out = []
    if not path or not os.path.exists(path):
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


read_events = read_jsonl


def point_in_polygon(lon, lat, poly):
    """Ray-casting point-in-polygon test on [[lon, lat], ...]."""
    inside = False
    n = len(poly)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if ((yi > lat) != (yj > lat)) and (lon < (xj - xi) * (lat - yi) / (yj - yi) + xi):
            inside = not inside
        j = i
    return inside


def fold_registry(path, scn):
    """Fold append-only data/ui/registry.jsonl into (extra_places, node_id->place binds)."""
    places, binds, bind_ids = {}, {}, {}
    skipped = 0
    min_lo = min(p["margin_h"][0] for p in scn["places"])
    min_hi = min(p["margin_h"][1] for p in scn["places"])
    for rec in read_jsonl(path):
        op = rec.get("op")
        if op == "create" and rec.get("kind") == "shelter" and rec.get("id") and isinstance(rec.get("data"), dict):
            d = rec["data"]
            try:
                places[rec["id"]] = {
                    "id": rec["id"], "name": d.get("name") or rec["id"], "kind": "shelter",
                    "lon": float(d["lon"]), "lat": float(d["lat"]), "capacity": int(d["capacity"]),
                    "margin_h": [min_lo, min_hi], "label": rec.get("label") or "OFFICER ENTRY",
                }
            except (KeyError, TypeError, ValueError):
                skipped += 1  # one bad console line must not stop the engine
        elif op == "bind" and rec.get("node_id") is not None and rec.get("place"):
            nid = rec["node_id"]
            binds[nid] = rec["place"]
            if rec.get("id"):
                bind_ids[rec["id"]] = nid
        elif op == "retire" and rec.get("id"):
            rid = rec["id"]
            places.pop(rid, None)
            if rid in bind_ids:
                binds.pop(bind_ids.pop(rid), None)
            binds = {nid: pid for nid, pid in binds.items() if pid != rid}
    # a bind to an unknown place would re-key a node's alarms away from its real shelter
    known = {p["id"] for p in scn["places"]} | set(places)
    dropped = {nid for nid, pid in binds.items() if pid not in known}
    binds = {nid: pid for nid, pid in binds.items() if nid not in dropped}
    if skipped or dropped:
        print(f"registry: skipped {skipped} malformed create, {len(dropped)} bind(s) to unknown place", file=sys.stderr)
    return list(places.values()), binds


def live_l3_overrides(path, now):
    """Return place IDs with an unexpired L3 (hazard-polygon) officer override."""
    out = set()
    for rec in read_jsonl(path):
        if rec.get("rule") == "L3" and rec.get("place") and rec.get("expires"):
            try:
                if parse_ts(rec["expires"]) > now:
                    out.add(rec["place"])
            except ValueError:
                pass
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


def node_states(events, now, binds=None):
    """Fold events into per-node state: occupancy, status, freshness."""
    st = {}
    for e in sorted(events, key=lambda e: e.get("rx_ts", "")):
        if e.get("auth") not in ("ok", "gateway"):
            continue
        nid = e.get("node_id")
        target = e["node"]
        if binds and nid is not None:
            if nid in binds:
                target = binds[nid]
            elif str(nid) in binds:
                target = binds[str(nid)]
        n = st.setdefault(target, {"space_left": None, "capacity": None, "status": "ok",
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


def build_places(scn, states, extra_places=(), events=(), now=None, binds=None):
    all_places = list(scn["places"]) + list(extra_places)
    place_coords = {p["id"]: {"lon": p["lon"], "lat": p["lat"]} for p in all_places}
    feats = {}
    for p in all_places:
        n = states.get(p["id"])
        plabel = p.get("label", scn["label"])
        cap = (n and n["capacity"]) or p["capacity"]
        occ = cap - n["space_left"] if n and n["space_left"] is not None else None
        status, reason = (n["status"], n["reason"]) if n else ("ok", None)
        fresh = n["fresh"] if n else "ESTIMATED"
        lo, hi, hazard_rate_h, sigma_h = compute_margin(
            p, n, events=events, now=now, place_coords=place_coords, binds=binds
        )
        if fresh == "STALE" and status == "ok":
            status, reason = "degraded", "stale_feed"
        conf = "low" if fresh != "LIVE" or (reason or "").startswith("suspect") else "medium"
        feats[p["id"]] = {"type": "Feature", "geometry": {"type": "Point", "coordinates": [p["lon"], p["lat"]]},
                          "properties": {"id": p["id"], "name": p["name"], "kind": p["kind"], "label": plabel,
                                         "capacity": cap, "occupancy": occ,
                                         "margin_h_low": lo, "margin_h_high": hi,
                                         "hazard_rate_h": hazard_rate_h, "margin_sigma_h": sigma_h,
                                         "margin_model": MARGIN_MODEL,
                                         "confidence": conf, "freshness": fresh, "status": status,
                                         "status_reason": reason,
                                         "status_source": LINK_SOURCE.get(n["link"], plabel) if n else plabel}}
    return feats


def _hazard_blocked(pid, f, poly, l3_overrides):
    if not poly or (l3_overrides and pid in l3_overrides):
        return False
    lon, lat = f["geometry"]["coordinates"]
    return point_in_polygon(lon, lat, poly)


def assign(scn, places, walk=walk_min, route_edges=None, l3_overrides=None, weather=None):
    """Capacity-limited min-cost flow: blocks + evacuees of unusable shelters -> usable shelters."""
    limit, buf = scn["walk_limit_min"], scn["buffer_people"]
    poly = (scn.get("hazard") or {}).get("polygon")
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
            # medical tents take critical cases only; stale or hazard-polygon shelters take no new arrivals
            if (pr["kind"] != "shelter" or pr["status"] == "unusable" or pr["freshness"] == "STALE"
                    or _hazard_blocked(pid, f, poly, l3_overrides)):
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
                              "reason": _unassigned_reason(G, sid, loc, places, walk, limit, poly, l3_overrides),
                              "path": None, "path_edges": None, "route_ids": [], "conditions": None})
            else:
                f = places[dst]
                ploc = {"lon": f["geometry"]["coordinates"][0], "lat": f["geometry"]["coordinates"][1]}
                m = walk(loc, ploc)
                coords, edges = walk_path(loc, ploc, graph=active_graph)
                flows.append({"block": sid, "place": dst, "people": q, "walk_min": round(m, 1),
                              "reason": "evacuating unusable shelter" if sid.startswith("evac:") else "lowest walk time with space",
                              "path": coords, "path_edges": edges,
                              "route_ids": _match_route_ids(edges, route_edges),
                              "conditions": route_conditions(coords, weather=weather)})
    return flows


def _unassigned_reason(G, sid, loc, places, walk, limit, poly=None, l3_overrides=None):
    """Say why people are left over: places in reach are full, or every usable shelter is too far."""
    if any(n != "sink" for n in G.successors(sid)):
        return "unassigned: shelters within reach are full"
    times = [(walk(loc, {"lon": f["geometry"]["coordinates"][0], "lat": f["geometry"]["coordinates"][1]}), pid)
             for pid, f in places.items()
             if f["properties"]["kind"] == "shelter" and f["properties"]["status"] != "unusable"
             and f["properties"]["freshness"] != "STALE"
             and not _hazard_blocked(pid, f, poly, l3_overrides)]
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


def run_once(events_path, scenario_path, out_dir, now=None, routes_path=None, registry_path=None,
             overrides_path=None, weather_path=_UNSET):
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
    else:
        features = [{"type": "Feature", "geometry": e["geometry"],
                     "properties": {"id": e.get("segment", e["node"]), "verdict": e["verdict"], "conf": e.get("conf"),
                                    "source": e.get("source", "REPLAY"), "label": e.get("label", "REPLAY")}}
                    for e in events if e.get("type") == "route_verdict" and "geometry" in e]
        routes = {"type": "FeatureCollection", "features": features}
    node_feats, node_rejected = node_road_features(events, _load_graph())
    if node_feats:  # replace by id: the demo feeds data/out/routes.geojson back in as --routes
        ids = {f["properties"]["id"] for f in node_feats}
        routes["features"] = [f for f in routes["features"] if (f.get("properties") or {}).get("id") not in ids]
        routes["features"] += node_feats
    for r in node_rejected:
        print(f"engine: road report {r['segment']} ({r['type']}, {r['rx_ts']}) not applied: {r['reason']}",
              file=sys.stderr)
    if routes_path is not None or node_feats:
        walk, routes_applied, routes_missing = _route_walk(routes["features"])
    extra_places, binds = fold_registry(registry_path, scn) if registry_path else ([], {})
    l3_overrides = live_l3_overrides(overrides_path, now) if overrides_path else set()
    weather = load_weather(weather_path)
    places = build_places(scn, node_states(events, now, binds=binds), extra_places=extra_places, events=events, now=now, binds=binds)
    flows = assign(scn, places, walk, route_edges=_route_edge_map(routes["features"]),
                   l3_overrides=l3_overrides, weather=weather)
    gen = iso(now)
    evac = [{"place": pid, "reason": f["properties"]["status_reason"], "status": "awaiting_officer_approval"}
            for pid, f in places.items() if f["properties"]["status"] == "unusable"]
    lbl = scn["label"]
    files = {
        "places.geojson": {"type": "FeatureCollection", "features": list(places.values())},
        "assignment.json": {"generated_at": gen, "label": lbl, "solver": "networkx min_cost_flow",
                            "walk_model": walk_model(), "weather": weather,
                            "flows": flows, "evacuation_requests": evac},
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
    if routes_path is not None or node_feats:
        manifest.update(routes_applied=routes_applied, routes_missing=routes_missing)
    manifest["node_closures"] = {"accepted": [f["properties"]["id"] for f in node_feats], "rejected": node_rejected}
    write_atomic(os.path.join(out_dir, "manifest.json"), manifest)
    return ms


def _watch_key(paths):
    return tuple(os.path.getmtime(p) if p and os.path.exists(p) else None for p in paths)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", required=True)
    ap.add_argument("--scenario", default=DEFAULT_SCENARIO)
    ap.add_argument("--out", default=os.path.join("data", "out"))
    ap.add_argument("--routes", help="precomputed route verdict GeoJSON")
    ap.add_argument("--registry", help="officer place/node register JSONL (data/ui/registry.jsonl)")
    ap.add_argument("--overrides", help="officer location-check overrides JSONL (data/ui/overrides.jsonl)")
    ap.add_argument("--weather", help="street weather JSON file (defaults to WEATHER_FILE env or data/weather_galati.replay.json)")
    ap.add_argument("--no-weather", action="store_true", help="disable street weather loading")
    ap.add_argument("--watch", action="store_true", help="re-solve whenever events, routes, registry, overrides or weather change")
    a = ap.parse_args()
    weather_path = None if a.no_weather else (a.weather if a.weather is not None else _UNSET)
    if not a.watch:
        ms = run_once(a.events, a.scenario, a.out, routes_path=a.routes,
                      registry_path=a.registry, overrides_path=a.overrides, weather_path=weather_path)
        print(f"solved in {ms} ms -> {a.out}")
        return
    watched = (a.events, a.routes, a.registry, a.overrides, _resolve_weather_path(weather_path))
    last = None
    while True:
        key = _watch_key(watched)
        if key != last:
            last = key
            ms = run_once(a.events, a.scenario, a.out, now=datetime.now(timezone.utc),
                          routes_path=a.routes, registry_path=a.registry, overrides_path=a.overrides,
                          weather_path=weather_path)
            print(f"solved in {ms} ms")
        time.sleep(0.25)


if __name__ == "__main__":
    main()
