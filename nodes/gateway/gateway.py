"""NODES-1 gateway: receive frames, verify them, write IFACE-2 events.

    frames (BLE | USB serial | UDP sim)
        -> v2: pseudonym lookup (pseudonyms.py) | v1 (legacy): clear header
        -> key -> ChaCha20-Poly1305 open -> replay check
        -> verified event -> data/build/node_events.jsonl (append-only)
        -> any failure    -> data/build/node_rejects.log (never the event file)
    liveness: a node quiet for 3 heartbeat intervals -> node_silent; next frame -> node_back

Run:  python gateway.py --link sim          (UDP 127.0.0.1:47110, see sim_node.py)
      python gateway.py --link serial --port /dev/ttyACM0
      python gateway.py --link ble
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from frame import VERSION2, FrameError, open_frame, open_v2, parse_header
from pseudonyms import Pseudonyms
from replay import ReplayGuard

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
BUILD = REPO / "data" / "build"
# Real keys live outside the repo (DoubleNico, IFACE-2 decision); .gitignore is only a safety net.
KEYS = Path(os.environ.get("CASSINI_KEYS", Path.home() / ".config" / "cassini" / "keys"))

# BLE identifiers shared with the firmware (nodes/firmware/).
BLE_SERVICE_UUID = "6e0d0001-5a1b-4c3e-9f00-6361737331a1"
BLE_FRAME_CHAR_UUID = "6e0d0002-5a1b-4c3e-9f00-6361737331a1"

SILENT_AFTER_HEARTBEATS = 3


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def append_line(path: Path, obj: dict) -> None:
    """Single writer, one write per full line, fsync'd: readers never see half a line."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (json.dumps(obj, separators=(",", ":")) + "\n").encode()
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
    try:
        os.write(fd, data)
        os.fsync(fd)
    finally:
        os.close(fd)


class Registry:
    """nodes.json (committed, no secrets) + keys from $CASSINI_KEYS (outside the repo)."""

    def __init__(self, nodes_path: Path, keys_dir: Path, edge_map_path: Path):
        raw = json.loads(nodes_path.read_text())
        self.nodes = {int(n["node_id"]): n for n in raw["nodes"]}
        self.keys_dir = keys_dir
        self.edge_map = json.loads(edge_map_path.read_text()) if edge_map_path.exists() else {}

    def key(self, node_id: int, key_id: int) -> bytes | None:
        p = self.keys_dir / f"node{node_id}_k{key_id}.key"
        if not p.exists():
            return None
        key = bytes.fromhex(p.read_text().strip())
        return key if len(key) == 32 else None

    def all_keys(self) -> dict[tuple[int, int], bytes]:
        """Every key on disk for a registered node: what version-2 pseudonyms are matched against."""
        out = {}
        for p in sorted(self.keys_dir.glob("node*_k*.key")) if self.keys_dir.exists() else []:
            try:
                node_id, key_id = (int(x) for x in p.stem[4:].split("_k"))
            except ValueError:
                continue
            key = self.key(node_id, key_id) if node_id in self.nodes else None
            if key:
                out[(node_id, key_id)] = key
        return out


class Gateway:
    def __init__(self, registry: Registry, build_dir: Path = BUILD, clock=time.monotonic, wallclock=utc_now,
                 assessor=None, escalations=None, second_opinion=None, recon=None):
        self.reg = registry
        self.events = build_dir / "node_events.jsonl"
        self.rejects = build_dir / "node_rejects.log"
        self.replay = ReplayGuard(build_dir / "gateway_state.json")
        self.replay.rebuild_from_log(self.events)
        self.clock = clock
        self.wallclock = wallclock
        self.assessor = assessor  # assess.Assessor: adds the IFACE-2 `assess` object (#13)
        self.escalations = escalations  # escalation.EscalationQueue: officer queue (#15)
        self.second_opinion = second_opinion  # second_opinion.SecondOpinion: VAKYN or SVM (#14)
        self.recon = recon  # recon.SiteReconTrigger: SITE-2 candidate-site recon requests
        # Seeded for every registered node, so one that never speaks after startup is still
        # flagged node_silent (last_rx_ts None = not heard since the gateway started).
        start = self.clock()
        self.last_rx: dict[int, tuple[float, str | None]] = {n: (start, None) for n in registry.nodes}
        self.last_link: dict[int, str] = {}
        self.silent: set[int] = set()
        self.pseudonyms = Pseudonyms(registry.all_keys(), self.replay, clock)
        self.legacy_warned: set[int] = set()

    def reject(self, reason: str, link: str, frame: bytes, node_id: int | None = None) -> None:
        append_line(
            self.rejects,
            {"rx_ts": self.wallclock(), "reason": reason, "link": link, "node_id": node_id, "frame": frame.hex()},
        )

    def _open_v2(self, frame: bytes, link: str):
        cands = self.pseudonyms.lookup(frame[1:7])
        if not cands and self.reg.all_keys().keys() != self.pseudonyms.pkeys.keys():
            self.pseudonyms = Pseudonyms(self.reg.all_keys(), self.replay, self.clock)  # a key was added
            cands = self.pseudonyms.lookup(frame[1:7])
        if not cands:
            self.reject("unknown_pseudonym", link, frame)
            return None
        last = None
        for node_id, key_id, seq in cands:
            try:
                return open_v2(self.reg.key(node_id, key_id), node_id, key_id, seq, frame)
            except FrameError as e:
                last = (e.reason, node_id)
        self.reject(last[0], link, frame, last[1])
        return None

    def _open_v1(self, frame: bytes, link: str):
        try:
            h = parse_header(frame)
        except FrameError as e:
            self.reject(e.reason, link, frame)
            return None
        if h.node_id not in self.reg.nodes:
            self.reject("unknown_node", link, frame, h.node_id)
            return None
        key = self.reg.key(h.node_id, h.key_id)
        if key is None:
            self.reject("unknown_key", link, frame, h.node_id)
            return None
        try:
            opened = open_frame(key, frame)
        except FrameError as e:
            self.reject(e.reason, link, frame, h.node_id)
            return None
        if h.node_id not in self.legacy_warned:
            self.legacy_warned.add(h.node_id)
            print(f"gateway: node {h.node_id} sends version-1 frames: its id and counter are readable on air. "
                  "Reflash it for NODES-2 (nodes/QUIET.md).", file=sys.stderr)
        return opened

    def handle(self, frame: bytes, link: str) -> dict | None:
        """Process one frame. Returns the event written, or None if rejected."""
        opened = self._open_v2(frame, link) if frame[:1] == bytes([VERSION2]) else self._open_v1(frame, link)
        if opened is None:
            return None
        h, msg_type, fields = opened
        node = self.reg.nodes[h.node_id]
        # Replay is checked only after authentication, so forged frames can't poison the window.
        why = self.replay.check(h.node_id, h.key_id, h.seq)
        if why:
            self.reject(why, link, frame, h.node_id)
            return None
        self.replay.accept(h.node_id, h.key_id, h.seq)
        self.pseudonyms.accepted(h.node_id, h.key_id, h.seq)

        rx_ts = self.wallclock()
        if h.node_id in self.silent:
            self.silent.discard(h.node_id)
            last_t, last_ts = self.last_rx[h.node_id]
            silent_s = round(self.clock() - last_t, 1)
            self._write(self._liveness("node_back", node, h.node_id, last_ts, silent_s), node)
        self.last_rx[h.node_id] = (self.clock(), rx_ts)
        self.last_link[h.node_id] = link

        event = {"v": 1, "node": node["name"], "node_id": h.node_id, "key_id": h.key_id, "type": msg_type}
        event.update(fields)
        if "edge_ref" in fields:
            event["edge"] = self.reg.edge_map.get(f"{node['name']}:{fields['edge_ref']}")
        for meta in ("deployed_by", "deployed_ts", "site"):
            if meta in node:
                event[meta] = node[meta]
        event.update({"rx_ts": rx_ts, "seq": h.seq, "auth": "ok", "link": link})
        self._write(event, node)
        return event

    def _write(self, event: dict, node: dict) -> None:
        feats = None
        if self.assessor is not None:
            try:
                event["assess"] = self.assessor.assess(event, kind=node.get("kind"))
                feats = self.assessor.last_features
            except Exception as e:  # fail closed: a broken classifier costs an officer question, never an event
                event["assess"] = {"label": "unknown", "severity": 2, "conf": 0.0, "escalate": True, "source": "error",
                                   "model": None, "reasons": [f"assessor failed: {e.__class__.__name__}"]}
        queue = self.escalations is not None and event.get("assess", {}).get("escalate")
        if queue:
            from escalation import esc_id

            # One open escalation per node, type and label: a repeat updates it rather than adding a card.
            event["esc_id"] = self.escalations.open_for(event) or esc_id(event)  # consumers wait for the officer
        append_line(self.events, event)
        if queue:
            self.escalations.add(event, feats)
            if self.second_opinion is not None:
                self.second_opinion.submit(event, feats)
        if self.recon is not None:
            try:
                self.recon.maybe_emit(event, node, last_link=self.last_link.get(event.get("node_id")))
            except Exception as e:
                print(f"gateway: recon trigger failed: {e!r}", file=sys.stderr)

    def _liveness(self, kind: str, node: dict, node_id: int, last_rx_ts: str, silent_s: float) -> dict:
        ev = {
            "v": 1, "node": node["name"], "node_id": node_id, "type": kind,
            "last_rx_ts": last_rx_ts, "silent_s": silent_s, "rx_ts": self.wallclock(), "auth": "gateway",
        }
        for meta in ("deployed_by", "deployed_ts", "site"):
            if meta in node:
                ev[meta] = node[meta]
        return ev

    def check_liveness(self) -> list[dict]:
        """Call periodically. Emits node_silent once per silence."""
        out = []
        now = self.clock()
        for node_id, (t, ts) in self.last_rx.items():
            node = self.reg.nodes[node_id]
            limit = SILENT_AFTER_HEARTBEATS * node.get("heartbeat_s", 60)
            if node_id not in self.silent and now - t > limit:
                self.silent.add(node_id)
                ev = self._liveness("node_silent", node, node_id, ts, round(now - t, 1))
                self._write(ev, node)
                out.append(ev)
        return out


# --- transports --------------------------------------------------------------

async def run_sim(gw: Gateway, host: str, port: int) -> None:
    loop = asyncio.get_running_loop()

    class Proto(asyncio.DatagramProtocol):
        def datagram_received(self, data, addr):
            report(gw.handle(data, "sim"))

    await loop.create_datagram_endpoint(Proto, local_addr=(host, port))
    print(f"gateway: listening for simulated nodes on udp://{host}:{port}", file=sys.stderr)
    await asyncio.Event().wait()


async def run_serial(gw: Gateway, port: str, baud: int) -> None:
    import serial  # pyserial

    ser = serial.Serial(port, baud, timeout=0.2)
    print(f"gateway: reading F1:<hex> lines from {port}", file=sys.stderr)
    while True:
        line = await asyncio.to_thread(ser.readline)
        line = line.strip()
        if not line.startswith(b"F1:"):
            continue  # firmware debug output shares the port
        try:
            frame = bytes.fromhex(line[3:].decode())
        except ValueError:
            gw.reject("bad_hex", "serial", line)
            continue
        report(gw.handle(frame, "serial"))


async def run_ble(gw: Gateway) -> None:
    from bleak import BleakClient, BleakScanner

    while True:
        print("gateway: scanning for nodes by service UUID", file=sys.stderr)
        dev = await BleakScanner.find_device_by_filter(
            lambda d, ad: BLE_SERVICE_UUID in [u.lower() for u in ad.service_uuids], timeout=10
        )
        if dev is None:
            continue
        try:
            async with BleakClient(dev) as client:
                # Frames are up to 51 B: the default ATT MTU (23) would truncate them to 20.
                mtu = getattr(client, "mtu_size", 0)
                print(f"gateway: connected {dev.address} mtu={mtu}", file=sys.stderr)
                if mtu and mtu - 3 < 51:
                    print("gateway: WARNING negotiated MTU too small for full frames", file=sys.stderr)
                await client.start_notify(
                    BLE_FRAME_CHAR_UUID, lambda _c, data: report(gw.handle(bytes(data), "ble"))
                )
                while client.is_connected:
                    await asyncio.sleep(1)
        except Exception as e:  # reconnect on any BLE error
            print(f"gateway: BLE error {e!r}, rescanning", file=sys.stderr)


def report(event: dict | None) -> None:
    if event:
        print(json.dumps(event), flush=True)


async def liveness_loop(gw: Gateway) -> None:
    while True:
        for ev in gw.check_liveness():
            report(ev)
        await asyncio.sleep(1)


async def main_async(args) -> None:
    reg = Registry(HERE / "nodes.json", Path(args.keys), HERE / "edge_map.json")
    assessor = escalations = second = None
    if not args.no_assess:
        from assess import Assessor  # needs scikit-learn
        from escalation import EscalationQueue

        escalations = EscalationQueue(Path(args.build))
        # Retrain at start on every recorded officer decision (#15 learning loop).
        officer = escalations.training_data()
        assessor = Assessor.trained(extra=officer)
        if not args.no_second_opinion:
            from second_opinion import SecondOpinion, SvmStandIn, VakynClient

            vakyn = VakynClient.from_env()
            second = SecondOpinion(Path(args.build), vakyn=vakyn, standin=SvmStandIn.trained(extra=officer))
            print("gateway: second opinion from " + ("VAKYN (data boundary: allow-listed fields only)"
                  if vakyn else "local SVM stand-in (no VAKYN_API_KEY)"), file=sys.stderr)
        print(f"gateway: assessing events with {assessor.version} (synthetic SCENARIO data"
              " + officer decisions)", file=sys.stderr)
    from recon import SiteReconTrigger

    recon = SiteReconTrigger(Path(args.build), sites_path=REPO / "data" / "out" / "sites.geojson")
    gw = Gateway(reg, Path(args.build), assessor=assessor, escalations=escalations,
                 second_opinion=second, recon=recon)
    tasks = [asyncio.create_task(liveness_loop(gw))]
    if args.link == "sim":
        tasks.append(asyncio.create_task(run_sim(gw, args.host, args.udp_port)))
    elif args.link == "serial":
        tasks.append(asyncio.create_task(run_serial(gw, args.port, args.baud)))
    else:
        tasks.append(asyncio.create_task(run_ble(gw)))
    await asyncio.gather(*tasks)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--link", choices=["sim", "serial", "ble"], default="sim")
    ap.add_argument("--build", default=str(BUILD), help="output dir (events, rejects, replay state)")
    ap.add_argument("--keys", default=str(KEYS), help="key dir, default $CASSINI_KEYS or ~/.config/cassini/keys")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--udp-port", type=int, default=47110)
    ap.add_argument("--port", default="/dev/ttyACM0", help="serial port")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--no-assess", action="store_true", help="write events without the #13 assess object")
    ap.add_argument("--no-second-opinion", action="store_true", help="skip the #14 VAKYN / SVM second opinion")
    try:
        asyncio.run(main_async(ap.parse_args()))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
