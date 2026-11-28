"""Regenerate data/node_events.sample.jsonl through the real gateway code path.

Everything here is SCENARIO data: a throwaway key, a fixed clock and a scripted
timeline, with the #13 local assessment and the #15 escalation queue (plus one officer
decision) attached. Two nodes:
  S1  shelter node: fills up, CO and gas rise, the certified detector trips, full.
  R7  route node on the mesh: a blocked segment, GNSS interference, a confirmed
      passage, then silence (lost, maybe destroyed) and back.
Route segments use the real walk-graph stretches in nodes/gateway/edge_map.json (#18, map_edges.py).

    nodes/gateway/.venv/bin/python nodes/gateway/make_sample.py
"""

from __future__ import annotations

import json
import secrets
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

from frame import seal
from assess import Assessor
from escalation import EscalationQueue
from second_opinion import SecondOpinion, SvmStandIn
from gateway import REPO, Gateway, Registry

OUT = REPO / "data" / "node_events.sample.jsonl"
OUT_ESC = REPO / "data" / "escalations.sample.jsonl"
OUT_DEC = REPO / "data" / "officer_decisions.sample.jsonl"
OUT_SO = REPO / "data" / "second_opinions.sample.jsonl"
T0 = datetime(2026, 11, 29, 10, 0, 0, tzinfo=timezone.utc)

NODES = [
    {"node_id": 1, "name": "S1", "kind": "shelter", "heartbeat_s": 30},
    {"node_id": 7, "name": "R7", "kind": "route", "heartbeat_s": 60},
]
# R7 watches two streets on the B03 approach (SCENARIO placement on the real walk graph, #18).
EDGE_MAP = json.loads((Path(__file__).resolve().parent / "edge_map.json").read_text(encoding="utf-8"))

# (seconds after T0, node_id, msg_type, fields)
TIMELINE = [
    (0, 1, "heartbeat", {"uptime_s": 120, "reset_reason": 1, "sensor_ok": 0x1F}),
    (5, 7, "heartbeat", {"uptime_s": 900, "reset_reason": 1, "sensor_ok": 0x00}),
    (20, 1, "shelter_status", {"space_left": 40, "capacity": 120}),
    (40, 1, "shelter_env", {"co_ppm": 4, "gas": False, "gas_rel": 3, "gas_alarm": False, "pm25": 12,
                            "temp_c": 9.5, "rh": 71, "presence": "moving"}),
    (60, 7, "road_blocked", {"edge_ref": 1}),          # debris on the service lane (R7:1)
    (80, 1, "shelter_status", {"space_left": 12, "capacity": 120}),
    (90, 7, "gnss_interference", {"cn0_drop_db": 12, "agc_drop": 8}),
    (100, 1, "shelter_env", {"co_ppm": 38, "gas": True, "gas_rel": 64, "gas_alarm": False, "pm25": 18,
                             "temp_c": 11.0, "rh": 74, "presence": "still"}),
    (120, 1, "shelter_env", {"co_ppm": 61, "gas": True, "gas_rel": 88, "gas_alarm": True, "pm25": 22,
                             "temp_c": 11.4, "rh": 75, "presence": "still"}),
    (140, 7, "passage_confirmed", {"edge_ref": 2}),    # the parallel pedestrian street is walkable (R7:2)
    (180, 1, "shelter_status", {"space_left": 0, "capacity": 120}),
    (200, 7, "heartbeat", {"uptime_s": 1100, "reset_reason": 1, "sensor_ok": 0x00}),
    # R7 then goes quiet: node_silent after 3 x 60 s; it comes back later.
    (460, 7, "heartbeat", {"uptime_s": 15, "reset_reason": 3, "sensor_ok": 0x00}),
]
# S1 keeps its 30 s heartbeat for the whole timeline, so only R7 goes silent.
TIMELINE += [(at, 1, "heartbeat", {"uptime_s": 120 + at, "reset_reason": 1, "sensor_ok": 0x1F})
             for at in range(30, 481, 30) if at not in {t[0] for t in TIMELINE if t[1] == 1}]
TIMELINE.sort(key=lambda e: (e[0], e[1]))
LIVENESS_CHECK_AT = [390]  # seconds after T0


def main() -> None:
    t = [0.0]

    def wall() -> str:
        return (T0 + timedelta(seconds=t[0])).isoformat(timespec="milliseconds").replace("+00:00", "Z")

    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "keys").mkdir()
        keys = {}
        for n in NODES:
            keys[n["node_id"]] = secrets.token_bytes(32)
            (d / "keys" / f"node{n['node_id']}_k1.key").write_text(keys[n["node_id"]].hex())
        (d / "nodes.json").write_text(json.dumps({"nodes": NODES}))
        (d / "edge_map.json").write_text(json.dumps(EDGE_MAP))
        queue = EscalationQueue(d / "build", ui_decisions=None)  # no machine-local UI decisions in the sample
        gw = Gateway(Registry(d / "nodes.json", d / "keys", d / "edge_map.json"), d / "build",
                     clock=lambda: t[0], wallclock=wall, assessor=Assessor.trained(), escalations=queue,
                     second_opinion=SecondOpinion(d / "build", vakyn=None, standin=SvmStandIn.trained(),
                                                  background=False))

        seqs = {n["node_id"]: 0 for n in NODES}
        checks = list(LIVENESS_CHECK_AT)
        for at, node_id, msg_type, fields in TIMELINE:
            while checks and checks[0] <= at:
                t[0] = checks.pop(0)
                gw.check_liveness()
            t[0] = at
            seqs[node_id] += 1
            if gw.handle(seal(keys[node_id], node_id, 1, seqs[node_id], msg_type, fields), "sim") is None:
                raise SystemExit(f"sample frame rejected at t={at}: see {d / 'build' / 'node_rejects.log'}")
        # One officer decision (#15): the certified-detector alarm is confirmed as real.
        import escalation

        escalation.utc_now = lambda: (T0 + timedelta(seconds=150)).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        alarm = next(e for e in queue.pending() if e["event"].get("gas_alarm"))
        queue.decide(alarm["id"], "confirm", officer="ISU duty officer (SCENARIO)", note="staff report gas smell")
        OUT.write_text((d / "build" / "node_events.jsonl").read_text())
        OUT_ESC.write_text(queue.queue.read_text())
        OUT_DEC.write_text(queue.decisions.read_text())
        OUT_SO.write_text((d / "build" / "second_opinions.jsonl").read_text())
    print(f"wrote {OUT}, {OUT_ESC.name}, {OUT_DEC.name}, {OUT_SO.name}")


if __name__ == "__main__":
    main()
