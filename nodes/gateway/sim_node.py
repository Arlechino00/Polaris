"""Simulated node: seals frames exactly like the firmware and sends them over UDP.

Lets the gateway, routing and UI streams work before the hardware arrives.
Every event it produces is SCENARIO data, not a sensor reading.

    python provision.py --node-id 1 --key-id 9   # a replay key, separate from the board's
    python sim_node.py --node-id 1 scenario      # scripted shelter sequence (key id 9)
    python sim_node.py --node-id 1 send shelter_env gas_alarm=true co_ppm=35
    python sim_node.py --node-id 1 heartbeat --every 10
"""

from __future__ import annotations

import argparse
import json
import socket
import time
from pathlib import Path

from frame import FIELD_TAGS, FIELDS, seal
from gateway import BUILD, KEYS


class SimNode:
    def __init__(self, node_id: int, key_id: int, build: Path, keys: Path, host: str, port: int,
                 ledger: Path | None = None):
        self.node_id, self.key_id = node_id, key_id
        # A key flashed on a real board must never be used here: this counter starts again at 1,
        # so it would reuse nonces the board already sent. Use a separate replay key id.
        ledger = ledger if ledger is not None else keys.parent / "flashed.txt"
        if ledger.exists() and any(line.startswith(f"node={node_id} key={key_id} ")
                                   for line in ledger.read_text().splitlines()):
            raise SystemExit(f"node={node_id} key={key_id} is flashed on hardware ({ledger}); "
                             f"provision a separate replay key, e.g. --key-id 9")
        self.key = bytes.fromhex((keys / f"node{node_id}_k{key_id}.key").read_text().strip())
        # Mirrors the firmware's NVS counter so restarts never reuse a seq.
        self.seq_path = build / "sim" / f"node{node_id}_k{key_id}.seq"
        self.seq_path.parent.mkdir(parents=True, exist_ok=True)
        self.seq = int(self.seq_path.read_text()) if self.seq_path.exists() else 0
        self.addr = (host, port)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def send(self, msg_type: str, **fields) -> bytes:
        self.seq += 1
        self.seq_path.write_text(str(self.seq))  # commit before use
        frame = seal(self.key, self.node_id, self.key_id, self.seq, msg_type, fields)
        self.sock.sendto(frame, self.addr)
        return frame


def parse_value(name: str, text: str):
    kind = FIELDS[FIELD_TAGS[name]][2]
    if kind == "bool":
        return text.lower() in ("1", "true", "yes", "on")
    if kind == "x10":
        return float(text)
    if kind == "enum":
        return text
    return int(text)


SCENARIO = [
    # (delay before, msg_type, fields): a shelter filling up, then going unusable.
    (0, "heartbeat", {"uptime_s": 120, "batt_pct": 96}),
    (1, "shelter_status", {"space_left": 40, "capacity": 120}),
    (1, "shelter_env", {"co_ppm": 4, "pm25": 12, "temp_c": 9.5, "rh": 71, "presence": "moving", "door": "open", "power": "ok"}),
    (2, "shelter_status", {"space_left": 12, "capacity": 120}),
    (2, "shelter_env", {"co_ppm": 38, "gas": True, "gas_rel": 64, "pm25": 18, "temp_c": 11.0, "rh": 74, "presence": "still"}),
    (1, "shelter_env", {"co_ppm": 61, "gas": True, "gas_rel": 88, "gas_alarm": True, "pm25": 22, "temp_c": 11.4, "rh": 75}),
    (2, "shelter_status", {"space_left": 0, "capacity": 120}),
]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--node-id", type=int, default=1)
    ap.add_argument("--key-id", type=int, default=9, help="replay key id; never one flashed on a board")
    ap.add_argument("--build", default=str(BUILD))
    ap.add_argument("--keys", default=str(KEYS))
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--udp-port", type=int, default=47110)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("send")
    s.add_argument("msg_type")
    s.add_argument("fields", nargs="*", help="name=value")
    hb = sub.add_parser("heartbeat")
    hb.add_argument("--every", type=float, default=10)
    sub.add_parser("scenario")
    a = ap.parse_args()

    node = SimNode(a.node_id, a.key_id, Path(a.build), Path(a.keys), a.host, a.udp_port)
    if a.cmd == "send":
        fields = {k: parse_value(k, v) for k, v in (f.split("=", 1) for f in a.fields)}
        frame = node.send(a.msg_type, **fields)
        print(json.dumps({"seq": node.seq, "bytes": len(frame), "frame": frame.hex()}))
    elif a.cmd == "heartbeat":
        start = time.monotonic()
        while True:
            node.send("heartbeat", uptime_s=int(time.monotonic() - start))
            time.sleep(a.every)
    else:
        for delay, msg_type, fields in SCENARIO:
            time.sleep(delay)
            frame = node.send(msg_type, **fields)
            print(f"seq={node.seq} {msg_type} {len(frame)} B")


if __name__ == "__main__":
    main()
