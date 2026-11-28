"""ENGINE-1 acceptance checks (PR #3 row). Run: python engine/test_engine.py"""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAMPLE = os.path.join(ROOT, "data", "node_events.sample.jsonl")


def ev(node, typ, ts, **kw):
    return {"v": 1, "node": node, "type": typ, "rx_ts": ts, "auth": "ok", **kw}


def run(events, out):
    path = os.path.join(out, "events.jsonl")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(json.dumps(e) for e in events) + "\n")
    ms = engine.run_once(path, engine.DEFAULT_SCENARIO, out)
    load = lambda n: json.load(open(os.path.join(out, n), encoding="utf-8"))
    places = {f["properties"]["id"]: f["properties"] for f in load("places.geojson")["features"]}
    return ms, places, load("assignment.json")


with tempfile.TemporaryDirectory() as d:
    base = [ev("S3", "shelter_status", "2026-11-29T10:00:00Z", space_left=100, capacity=150),
            ev("S1", "shelter_status", "2026-11-29T10:00:00Z", space_left=90, capacity=120),
            ev("S2", "shelter_status", "2026-11-29T10:00:00Z", space_left=60, capacity=80),
            ev("S4", "shelter_status", "2026-11-29T10:00:00Z", space_left=50, capacity=60)]

    # 0. status_source follows the event link: sim -> REPLAY, ble -> LIVE HW, none -> scenario label.
    _, p, _ = run([dict(base[0], link="sim"), dict(base[1], link="ble"), base[2]], d)
    assert (p["S3"]["status_source"], p["S1"]["status_source"], p["S2"]["status_source"]) == ("REPLAY", "LIVE HW", "SCENARIO"), p

    # 1a. A single cheap-sensor spike (CO) is only a suspect fault, not an evacuation.
    _, p, a = run(base + [ev("S3", "shelter_env", "2026-11-29T10:00:30Z", co_ppm=61)], d)
    assert p["S3"]["status"] == "degraded" and p["S3"]["status_reason"].startswith("suspect_fault"), p["S3"]
    assert not a["evacuation_requests"]
    # 1b. A single certified gas detector trip makes the shelter unusable; the officer still approves.
    _, p, a = run(base + [ev("S3", "shelter_env", "2026-11-29T10:00:30Z", gas_alarm=True)], d)
    assert p["S3"]["status"] == "unusable" and p["S3"]["status_reason"] == "gas_alarm", p["S3"]
    assert a["evacuation_requests"][0]["status"] == "awaiting_officer_approval"

    # 2. Acceptance: a confirmed alarm makes S3 unusable within 1 s, evacuees and arrivals go elsewhere.
    ms, p, a = run(base + [ev("S3", "shelter_env", "2026-11-29T10:00:30Z", gas=True),
                           ev("S3", "shelter_env", "2026-11-29T10:00:50Z", gas_alarm=True, co_ppm=61)], d)
    assert ms < 1000, ms
    assert p["S3"]["status"] == "unusable" and p["S3"]["margin_h_high"] == 0, p["S3"]
    assert not any(f["place"] == "S3" for f in a["flows"]), "flow into unusable shelter"
    assert any(f["block"] == "evac:S3" and f["place"] for f in a["flows"]), "evacuees not reassigned"
    assert a["evacuation_requests"][0]["status"] == "awaiting_officer_approval"
    for pid, pr in p.items():  # capacity respected
        got = sum(f["people"] for f in a["flows"] if f["place"] == pid)
        assert got <= pr["capacity"] - (pr["occupancy"] or 0), (pid, got)
    for fl in a["flows"]:
        assert {"path", "path_edges", "route_ids"} <= fl.keys(), fl
        if fl["place"] is None:
            assert fl["path"] is None and fl["path_edges"] is None and fl["route_ids"] == [], fl
        else:
            assert isinstance(fl["path"], list) and len(fl["path"]) >= 2, fl
            assert isinstance(fl["path_edges"], list), fl
            assert fl["route_ids"] == [], fl

    # 3. A stale feed widens margins and stops new arrivals there, but does not fail.
    _, fresh, _ = run(base, d)
    _, p, a = run(base + [ev("S1", "heartbeat", "2026-11-29T10:05:00Z")], d)  # others now 300 s old
    assert p["S2"]["freshness"] == "STALE"
    assert p["S2"]["margin_h_low"] < fresh["S2"]["margin_h_low"] and p["S2"]["margin_h_high"] > fresh["S2"]["margin_h_high"]
    assert not any(f["place"] == "S2" for f in a["flows"])

    # 4. Gabi's IFACE-2 sample runs end to end.
    out = os.path.join(d, "sample")
    ms = engine.run_once(SAMPLE, engine.DEFAULT_SCENARIO, out)
    s1 = {f["properties"]["id"]: f["properties"] for f in
          json.load(open(os.path.join(out, "places.geojson"), encoding="utf-8"))["features"]}["S1"]
    assert s1["status"] == "unusable" and s1["status_reason"] in ("gas_alarm", "co_ppm"), s1
    print(f"all ENGINE-1 checks passed (confirmed-alarm solve {ms} ms on sample)")

    if not os.path.isfile(engine.WALK_GRAPH):
        print("skipping ROUTE-1 checks: walk_galati.pkl is absent")
    else:
        import networkx as nx

        _, _, assignment = run(base, d)
        original = next(f for f in assignment["flows"] if f["block"] == "B01" and f["place"])
        with open(engine.DEFAULT_SCENARIO, encoding="utf-8") as fh:
            scenario = json.load(fh)
        block = next(b for b in scenario["blocks"] if b["id"] == "B01")
        shelter = next(p for p in scenario["places"] if p["id"] == original["place"])
        start, _ = engine._snap(block["lon"], block["lat"])
        end, _ = engine._snap(shelter["lon"], shelter["lat"])
        graph = engine._load_graph()
        path = nx.shortest_path(graph, start, end, weight="min")
        # The detour around this shelter approach costs more than doubling the edge.
        u, v = path[-3:-1]
        feature = {
            "type": "Feature",
            "geometry": {"type": "LineString", "coordinates": [
                [graph.nodes[n]["x"], graph.nodes[n]["y"]] for n in (u, v)
            ]},
            "properties": {"id": "test-edge", "edge": [u, v], "evidence": "DRONE",
                           "label": "SIMULATED", "source": "REPLAY", "frame_id": "test-frame"},
        }
        missing = {**feature, "properties": {"id": "missing-edge", "edge": [-1, -2], "verdict": "BLOCKED"}}
        routes = {"type": "FeatureCollection", "features": [feature, missing]}
        routes_path = os.path.join(d, "input-routes.geojson")

        def load_output(name):
            with open(os.path.join(d, name), encoding="utf-8") as fh:
                return json.load(fh)

        for verdict in ("BLOCKED", "CLEAR", "UNSURE"):
            feature["properties"]["verdict"] = verdict
            with open(routes_path, "w", encoding="utf-8") as fh:
                json.dump(routes, fh)
            engine.run_once(os.path.join(d, "events.jsonl"), engine.DEFAULT_SCENARIO, d, routes_path=routes_path)
            flow = next(f for f in load_output("assignment.json")["flows"] if f["block"] == "B01")
            edge_pair = {u, v}
            if verdict == "BLOCKED":
                assert flow["place"] != original["place"] or flow["walk_min"] > original["walk_min"], flow
                assert "test-edge" not in flow["route_ids"], flow
                assert all(set(e) != edge_pair for e in flow["path_edges"]), flow
                blocked = flow
            elif verdict == "CLEAR":
                assert {k: v for k, v in flow.items() if k != "route_ids"} == {
                    k: v for k, v in original.items() if k != "route_ids"
                }, flow
                assert flow["route_ids"] == ["test-edge"], flow
                assert any(set(e) == edge_pair for e in flow["path_edges"]), flow
            else:
                assert flow["place"] == original["place"] and flow["walk_min"] > original["walk_min"], flow
                assert flow["route_ids"] == ["test-edge"], flow
                if blocked["place"] == original["place"]:
                    assert flow["walk_min"] < blocked["walk_min"], (flow, blocked)
            assert load_output("routes.geojson") == routes
            manifest = load_output("manifest.json")
            want = 0 if verdict == "CLEAR" else 1  # CLEAR changes no edge
            assert (manifest["routes_applied"], manifest["routes_missing"]) == (want, 1), manifest

        _, _, assignment = run(base, d)
        assert next(f for f in assignment["flows"] if f["block"] == "B01") == original
        print("all ROUTE-1 checks passed (BLOCKED, CLEAR, UNSURE, path/route_ids, passthrough, and missing edges)")
