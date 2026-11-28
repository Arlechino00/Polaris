"""#18: route-node road reports close real walk-graph edges; unknown segments are rejected visibly."""

import copy
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "nodes", "gateway"))

import engine  # noqa: E402

SAMPLE = os.path.join(ROOT, "data", "node_events.sample.jsonl")


def _events():
    return engine.read_events(SAMPLE)


def _run(events, routes=None):
    with tempfile.TemporaryDirectory() as d:
        ev = os.path.join(d, "events.jsonl")
        with open(ev, "w", encoding="utf-8") as fh:
            fh.writelines(json.dumps(e) + "\n" for e in events)
        rp = None
        if routes is not None:
            rp = os.path.join(d, "routes.geojson")
            with open(rp, "w", encoding="utf-8") as fh:
                json.dump(routes, fh)
        engine.run_once(ev, engine.DEFAULT_SCENARIO, d, routes_path=rp)
        out = {n: json.load(open(os.path.join(d, n), encoding="utf-8"))
               for n in ("assignment.json", "routes.geojson", "manifest.json")}
    engine._walk_with_verdicts.cache_clear()
    return out


def _b03_edges(out):
    flow = next(f for f in out["assignment.json"]["flows"] if f["block"] == "B03")
    return {tuple(sorted(e)) for e in flow["path_edges"]}


def _segment_edges(graph, coords):
    idx = engine._graph_coord_index(graph)
    ids = [idx[(round(c[0], 5), round(c[1], 5))] for c in coords]
    return {tuple(sorted(p)) for p in zip(ids, ids[1:])}


def test_blocked_report_closes_its_graph_edges():
    graph = engine._load_graph()
    if not graph:
        return
    events = _events()
    feats, rejected = engine.node_road_features(events, graph)
    by_id = {f["properties"]["id"]: f["properties"] for f in feats}
    assert rejected == [], rejected
    assert by_id["R7:1"]["verdict"] == "BLOCKED" and by_id["R7:2"]["verdict"] == "CLEAR", by_id
    assert by_id["R7:1"]["source"] == "REPLAY" and by_id["R7:1"]["evidence"] == "NODE"

    blocked = next(e for e in events if e["type"] == "road_blocked")
    lane = _segment_edges(graph, blocked["edge"]["coords"])
    without = _run([e for e in events if e["type"] != "road_blocked"])
    assert lane & _b03_edges(without), "R7:1 should lie on B03's walk before it is reported blocked"

    out = _run(events)
    assert not lane & _b03_edges(out), "B03 still walks through the blocked lane"
    assert out["manifest.json"]["node_closures"] == {"accepted": ["R7:1", "R7:2"], "rejected": []}
    assert out["manifest.json"]["routes_missing"] == 0 and out["manifest.json"]["routes_applied"] == len(lane)
    flow = next(f for f in out["assignment.json"]["flows"] if f["block"] == "B03")
    assert "R7:2" in flow["route_ids"], flow["route_ids"]  # the detour takes the street R7 confirmed walkable


def test_unknown_or_off_graph_segment_is_rejected_not_guessed():
    graph = engine._load_graph()
    if not graph:
        return
    events = _events()
    blocked = next(e for e in events if e["type"] == "road_blocked")
    unknown = dict(blocked, edge_ref=9, edge=None)  # the gateway found no edge_map entry
    shifted = copy.deepcopy(dict(blocked, edge_ref=8))
    shifted["edge"]["coords"] = [[x + 0.00005, y] for x, y in shifted["edge"]["coords"]]  # ~4 m off every vertex
    feats, rejected = engine.node_road_features([unknown, shifted], graph)
    assert feats == []
    reasons = {r["segment"]: r["reason"] for r in rejected}
    assert "edge map" in reasons["R7:9"] and "not on this walk graph" in reasons["R7:8"], reasons

    out = _run([e for e in events if e["type"] != "road_blocked"] + [unknown])
    assert [r["segment"] for r in out["manifest.json"]["node_closures"]["rejected"]] == ["R7:9"]
    assert "R7:9" not in {f["properties"]["id"] for f in out["routes.geojson"]["features"]}


def test_latest_report_wins_and_feedback_does_not_duplicate():
    graph = engine._load_graph()
    if not graph:
        return
    events = _events()
    blocked = next(e for e in events if e["type"] == "road_blocked")
    cleared = dict(blocked, type="passage_confirmed", rx_ts="2026-11-29T10:09:00.000Z", seq=99)
    feats, _ = engine.node_road_features(events + [cleared], graph)
    assert {f["properties"]["id"]: f["properties"]["verdict"] for f in feats}["R7:1"] == "CLEAR"

    first = _run(events)
    again = _run(events, routes=first["routes.geojson"])  # scenario.py feeds data/out/routes.geojson back in
    ids = [f["properties"]["id"] for f in again["routes.geojson"]["features"]]
    assert sorted(ids) == ["R7:1", "R7:2"], ids


def test_committed_edge_map_lies_on_the_graph():
    graph = engine._load_graph()
    if not graph:
        return
    import map_edges
    emap = json.load(open(map_edges.EDGE_MAP, encoding="utf-8"))
    assert map_edges.check(graph, emap) == []


if __name__ == "__main__":
    test_blocked_report_closes_its_graph_edges()
    test_unknown_or_off_graph_segment_is_rejected_not_guessed()
    test_latest_report_wins_and_feedback_does_not_duplicate()
    test_committed_edge_map_lies_on_the_graph()
    print("#18 node road closure tests passed")
