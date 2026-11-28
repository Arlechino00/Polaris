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
    # #51 review: healthy shelters keep margin_h_low > 0, so blocks still get a destination
    sp = {f["properties"]["id"]: f["properties"] for f in
          json.load(open(os.path.join(out, "places.geojson"), encoding="utf-8"))["features"]}
    assert all(q["margin_h_low"] > 0 for q in sp.values() if q["status"] == "ok" and q["freshness"] != "STALE"), sp
    sa = json.load(open(os.path.join(out, "assignment.json"), encoding="utf-8"))
    assert sum(fl["people"] for fl in sa["flows"] if fl["place"]) >= 22, sa["flows"]

    # 5. REG-1: CO_WARN = 30 (WHO 1 h), registry create/bind/retire, hazard exclusion + L3 override.
    _, p, _ = run(base + [ev("S1", "shelter_env", "2026-11-29T10:00:30Z", co_ppm=29),
                          ev("S2", "shelter_env", "2026-11-29T10:00:30Z", co_ppm=30)], d)
    assert p["S1"]["status"] == "ok" and p["S2"]["status"] == "degraded" and p["S2"]["status_reason"] == "co_ppm", p

    # S3 lies inside scenario_galati.json hazard polygon -> excluded from new arrivals without live L3 override.
    _, _, a_haz = run(base, d)
    assert not any(f["place"] == "S3" for f in a_haz["flows"]), a_haz["flows"]
    ovr_path = os.path.join(d, "overrides.jsonl")
    with open(ovr_path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"place": "S3", "rule": "L3", "code": "checked_on_site",
                             "expires": "2026-11-29T09:59:59Z"}) + "\n")
    engine.run_once(os.path.join(d, "events.jsonl"), engine.DEFAULT_SCENARIO, d, overrides_path=ovr_path)
    a_exp = json.load(open(os.path.join(d, "assignment.json"), encoding="utf-8"))
    assert not any(f["place"] == "S3" for f in a_exp["flows"]), "expired L3 override must not allow S3"
    with open(ovr_path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"place": "S3", "rule": "L3", "code": "checked_on_site",
                             "expires": "2026-11-30T10:00:00Z"}) + "\n")
    engine.run_once(os.path.join(d, "events.jsonl"), engine.DEFAULT_SCENARIO, d, overrides_path=ovr_path)
    a_live = json.load(open(os.path.join(d, "assignment.json"), encoding="utf-8"))
    assert any(f["place"] == "S3" for f in a_live["flows"]), "live L3 override should allow S3"

    # Registry: create P-0001 near B04 (outside hazard), bind node_id 7, then retire P-0001.
    reg_path = os.path.join(d, "registry.jsonl")
    with open(reg_path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"op": "create", "id": "P-0001", "kind": "shelter", "label": "OFFICER ENTRY",
                             "data": {"name": "School gym", "lon": 28.070, "lat": 45.450, "capacity": 50}}) + "\n")
        fh.write(json.dumps({"op": "bind", "id": "N-7", "node_id": 7, "place": "P-0001"}) + "\n")
    ev_bound = os.path.join(d, "events_bound.jsonl")
    with open(ev_bound, "w", encoding="utf-8") as fh:
        for e in base + [ev("N7", "shelter_status", "2026-11-29T10:00:00Z", node_id=7, space_left=40, capacity=50, link="ble")]:
            fh.write(json.dumps(e) + "\n")
    engine.run_once(ev_bound, engine.DEFAULT_SCENARIO, d, registry_path=reg_path)
    pl_reg = {f["properties"]["id"]: f["properties"] for f in
              json.load(open(os.path.join(d, "places.geojson"), encoding="utf-8"))["features"]}
    a_reg = json.load(open(os.path.join(d, "assignment.json"), encoding="utf-8"))
    assert "P-0001" in pl_reg and pl_reg["P-0001"]["label"] == "OFFICER ENTRY", pl_reg.get("P-0001")
    assert (pl_reg["P-0001"]["margin_h_low"], pl_reg["P-0001"]["margin_h_high"]) == (4.0, 8.0), pl_reg["P-0001"]
    assert pl_reg["P-0001"]["occupancy"] == 10 and pl_reg["P-0001"]["status_source"] == "LIVE HW", pl_reg["P-0001"]
    assert any(f["block"] == "B04" and f["place"] == "P-0001" for f in a_reg["flows"]), a_reg["flows"]
    with open(reg_path, "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"op": "retire", "id": "P-0001", "reason": "closed"}) + "\n")
    engine.run_once(ev_bound, engine.DEFAULT_SCENARIO, d, registry_path=reg_path)
    pl_ret = {f["properties"]["id"] for f in
              json.load(open(os.path.join(d, "places.geojson"), encoding="utf-8"))["features"]}
    assert "P-0001" not in pl_ret, pl_ret

    # #38 review: a malformed create is skipped, and a bind to an unknown place must not hide a node's alarm.
    with open(reg_path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps({"op": "create", "id": "P-0002", "kind": "shelter", "data": {"lat": 45.45, "capacity": 5}}) + "\n")
        fh.write(json.dumps({"op": "bind", "id": "N-3", "node_id": 3, "place": "S9"}) + "\n")
    ev_bad = os.path.join(d, "events_badbind.jsonl")
    with open(ev_bad, "w", encoding="utf-8") as fh:
        for e in base + [ev("S3", "shelter_env", "2026-11-29T10:00:30Z", node_id=3, co_ppm=61)]:
            fh.write(json.dumps(e) + "\n")
    engine.run_once(ev_bad, engine.DEFAULT_SCENARIO, d, registry_path=reg_path)
    pl_bad = {f["properties"]["id"]: f["properties"] for f in
              json.load(open(os.path.join(d, "places.geojson"), encoding="utf-8"))["features"]}
    assert "P-0002" not in pl_bad, "malformed create should be skipped"
    assert pl_bad["S3"]["status"] != "ok", ("bind to unknown S9 hid S3's CO reading", pl_bad["S3"])

    print(f"all ENGINE-1 + REG-1 checks passed (confirmed-alarm solve {ms} ms on sample)")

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
