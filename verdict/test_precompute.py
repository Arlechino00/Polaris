"""Run the ROUTE-1 replay checks with python verdict/test_precompute.py."""

import json
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

if __package__:
    from . import precompute
else:
    import precompute


def event(kind, time, edge=None, **fields):
    row = {"type": kind, "node": "R7", "rx_ts": time, "auth": "ok"}
    if edge is not None:
        row["edge"] = {"u": edge, "v": edge + 1, "key": 0}
    return {**row, **fields}


def run(out, events=None, now=None):
    args = ["--from-masks", "--out", str(out)]
    if events is not None:
        path = out / "events.jsonl"
        path.write_text("".join(json.dumps(row) + "\n" for row in events), encoding="utf-8")
        args.extend(["--events", str(path)])
    if now is not None:
        args.extend(["--now", now])
    with redirect_stdout(StringIO()):
        precompute.main(args)
    features = json.loads((out / "routes.geojson").read_text(encoding="utf-8"))["features"]
    return {p["id"]: p for p in (feature["properties"] for feature in features)}


def main():
    blocked = event("road_blocked", "2026-11-29T10:01:00Z", 900001)
    passed = event("passage_confirmed", "2026-11-29T10:02:20Z", 900002)
    silent = event("node_silent", "2026-11-29T10:06:30Z")
    back = event("node_back", "2026-11-29T10:07:40Z")
    with TemporaryDirectory(dir=precompute.BUILD) as temp:
        out = Path(temp)
        baseline = run(out)
        assert {p["verdict"] for p in baseline.values()} == {"CLEAR", "BLOCKED", "UNSURE"}
        assert baseline["R7"]["verdict"] == "UNSURE"
        if precompute.TRIAGE_PATH.is_file():
            assert isinstance(baseline["R5"]["triage_note"], str) and baseline["R5"]["triage_note"], baseline["R5"]
            assert isinstance(baseline["R6"]["triage_note"], str) and baseline["R6"]["triage_note"], baseline["R6"]
            assert baseline["R1"]["triage_note"] is None and baseline["R3"]["triage_note"] is None
        ranked = sorted((p for p in baseline.values() if p["s1_rank"]), key=lambda p: p["s1_rank"])
        assert ranked and all(x["s1_change"] >= y["s1_change"] for x, y in zip(ranked, ranked[1:]))  # S1 orders the queue

        rows = run(out, [passed, blocked, {**silent, "auth": "gateway"}], silent["rx_ts"])
        for segment, verdict, row in [("R7", "BLOCKED", blocked), ("R4", "CLEAR", passed)]:
            p = rows[segment]
            assert (p["verdict"], p["evidence"], p["node"], p["obs_ts"]) == (
                verdict, "NODE", "R7", row["rx_ts"]
            ), p
            assert p["drone_rank"] < rows["R6"]["drone_rank"]
        assert rows["R3"]["evidence"] == "EMS"
        assert rows["R3"]["verdict"] == baseline["R3"]["verdict"]
        assert rows["R3"]["conf"] == baseline["R3"]["conf"]
        assert rows["R1"]["verdict"] == baseline["R1"]["verdict"]  # fresh drone frame, no node on R1
        assert rows["R1"]["node"] is None and rows["R1"]["obs_ts"] == "2026-11-29T09:30:00Z"
        assert run(out, [blocked], "2026-11-29T10:31:00Z")["R1"]["verdict"] == "UNSURE"  # 61 min old

        rows = run(out, [back, silent, blocked, passed], "2026-11-29T10:07:00Z")
        for segment in ("R4", "R7"):
            assert rows[segment]["verdict"] == "UNSURE"
            assert rows[segment]["obs_ts"] == silent["rx_ts"]
        assert run(out, [back, silent, blocked, passed])["R7"]["verdict"] == "BLOCKED"
        assert run(out, [blocked], "2026-11-29T11:01:00Z")["R7"]["verdict"] == "BLOCKED"
        assert run(out, [blocked], "2026-11-29T11:02:00Z")["R7"]["verdict"] == "UNSURE"

        cleared = event("passage_confirmed", "2026-11-29T10:02:00Z", 900001)
        debris = event("debris", "2026-11-29T10:03:00Z", 900001)
        assert run(out, [cleared, blocked])["R7"]["verdict"] == "CLEAR"
        assert run(out, [debris, cleared])["R7"]["verdict"] == "BLOCKED"
        late_bad = {**debris, "auth": "bad", "rx_ts": "2026-11-29T12:03:00Z"}
        assert run(out, [cleared, late_bad])["R7"]["verdict"] == "CLEAR"
        assess = {**debris, "type": "sensor_fault", "verdict": "BLOCKED"}
        assert run(out, [cleared, assess])["R7"]["verdict"] == "CLEAR"
        assert run(out, [cleared, {**assess, "officer_confirmed": True}])["R7"]["verdict"] == "BLOCKED"

        scenario = {
            "edge_map": {"label": "SCENARIO", "nodes": {"R7": {"900001,900002,0": "R1"}}},
            "segments": [{"id": "R1", "galileo_fix": {"time": "2026-11-28T15:00:00Z"}}],
        }
        close = {**blocked, "rx_ts": "2026-11-28T15:15:00Z"}
        drone = dict(baseline["R1"])
        precompute.apply_events(scenario, [drone], [close])
        assert drone["verdict"] == "UNSURE", drone
        drone = dict(baseline["R1"])
        precompute.apply_events(scenario, [drone], [{**close, "rx_ts": "2026-11-28T15:15:01Z"}])
        assert drone["verdict"] == "BLOCKED", drone
        drone = dict(baseline["R1"])
        jam = event("gnss_interference", "2026-11-28T15:01:00Z")
        precompute.apply_events(scenario, [drone], [jam])
        assert (drone["verdict"], drone["evidence"]) == ("UNSURE", "DRONE"), drone
        ems = dict(baseline["R3"])
        scenario["segments"] = [{"id": "R3", "ems": {}}]
        scenario["edge_map"]["nodes"]["R7"]["900001,900002,0"] = "R3"
        precompute.apply_events(scenario, [ems], [cleared, silent])
        assert (ems["verdict"], ems["evidence"]) == ("BLOCKED", "EMS"), ems

    print("ROUTE-1 checks passed (mask replay, NODE, silence, decay, conflict, EMS, drone queue)")


if __name__ == "__main__":
    main()
