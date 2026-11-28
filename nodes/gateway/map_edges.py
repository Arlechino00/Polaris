"""#18: map a route node's watched road stretch onto the walk graph, once per graph build.

    python nodes/gateway/map_edges.py set R7:1 --from 28.0550,45.4310 --to 28.0540,45.4300 --name "..."
    python nodes/gateway/map_edges.py check     # every segment still lies on the current graph

Each nodes/gateway/edge_map.json entry stores the stretch as the graph's own vertices (lon/lat, 5 dp),
so the gateway can name it in road events without loading the graph, and the engine matches it
vertex for vertex. A stretch that no longer lies on the graph is reported, never re-guessed.
"""

from __future__ import annotations

import argparse
import json
import math
import pickle
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
EDGE_MAP = HERE / "edge_map.json"
GRAPH = REPO / "data" / "build" / "walk_galati.pkl"
SNAP_M = 25  # an end further than this from any graph vertex is a mistake in the coordinates, not a snap


def _m(a, b):
    lat = math.radians((a[1] + b[1]) / 2)
    return math.hypot((a[0] - b[0]) * 111320 * math.cos(lat), (a[1] - b[1]) * 110570)


def load_graph(path: Path = GRAPH):
    if not path.exists():
        raise SystemExit(f"{path} missing: python engine/walkgraph.py --basemap ui/public/basemap/galati.geojson")
    with open(path, "rb") as fh:
        return pickle.load(fh)  # own build output (engine/walkgraph.py), not untrusted input


def fingerprint(graph) -> str:
    return f"{graph.number_of_nodes()} nodes / {graph.number_of_edges()} edges"


def xy(graph, n):
    return [round(graph.nodes[n]["x"], 5), round(graph.nodes[n]["y"], 5)]


def snap(graph, pt):
    n = min(graph.nodes, key=lambda k: _m(pt, (graph.nodes[k]["x"], graph.nodes[k]["y"])))
    d = _m(pt, (graph.nodes[n]["x"], graph.nodes[n]["y"]))
    if d > SNAP_M:
        raise SystemExit(f"{pt} is {d:.0f} m from the nearest walk-graph vertex (limit {SNAP_M} m)")
    return n


def segment(graph, name: str, start, end, label: str) -> dict:
    import networkx as nx
    u, v = snap(graph, start), snap(graph, end)
    if u == v:
        raise SystemExit("both ends snap to the same vertex: pick ends further apart")
    nodes = nx.shortest_path(graph, u, v, weight="min")
    coords = [xy(graph, n) for n in nodes]
    length = sum(_m(a, b) for a, b in zip(coords, coords[1:]))
    # u/v/key keep the IFACE-2 edge shape (verdict/precompute.py); coords are what routing matches on
    return {"u": nodes[0], "v": nodes[-1], "key": 0, "name": name, "coords": coords,
            "length_m": round(length), "graph": fingerprint(graph), "label": label}


def check(graph, emap: dict) -> list[str]:
    idx = {(round(d["x"], 5), round(d["y"], 5)): n for n, d in graph.nodes(data=True)}
    bad = []
    for seg, e in emap.items():
        if seg.startswith("_"):
            continue
        if not e or not e.get("coords"):
            bad.append(f"{seg}: not mapped")
            continue
        ids = [idx.get(tuple(c)) for c in e["coords"]]
        if None in ids or any(not graph.has_edge(a, b) for a, b in zip(ids, ids[1:])):
            bad.append(f"{seg}: not on this walk graph ({fingerprint(graph)}; mapped on {e.get('graph')})")
    return bad


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("set")
    s.add_argument("segment", help="NODE:edge_ref, e.g. R7:1")
    s.add_argument("--from", dest="start", required=True, help="lon,lat")
    s.add_argument("--to", dest="end", required=True, help="lon,lat")
    s.add_argument("--name", required=True)
    s.add_argument("--label", default="SCENARIO", help="truth label of the placement (SCENARIO until a node is installed)")
    sub.add_parser("check")
    ap.add_argument("--graph", type=Path, default=GRAPH)
    ap.add_argument("--edge-map", type=Path, default=EDGE_MAP)
    a = ap.parse_args()

    graph = load_graph(a.graph)
    emap = json.loads(a.edge_map.read_text(encoding="utf-8")) if a.edge_map.exists() else {}
    if a.cmd == "check":
        bad = check(graph, emap)
        for line in bad:
            print(line, file=sys.stderr)
        print(f"{len([k for k in emap if not k.startswith('_')]) - len(bad)} segments on the graph, {len(bad)} not")
        raise SystemExit(1 if bad else 0)
    pt = lambda s: tuple(float(x) for x in s.split(","))  # noqa: E731
    emap[a.segment] = segment(graph, a.name, pt(a.start), pt(a.end), a.label)
    a.edge_map.write_text(json.dumps(emap, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    e = emap[a.segment]
    print(f"{a.segment}: {len(e['coords']) - 1} graph edges, {e['length_m']} m, {e['name']}")


if __name__ == "__main__":
    main()
