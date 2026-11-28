"""#16: discrete-event simulator for a quiet, authenticated LoRa mesh (EU868). SIMULATED.

What it answers for the pitch: does a mesh of shelter, route, relay and medical-point
nodes get messages to the coordination gateway, at what airtime cost, inside the legal
duty cycle, and how fast does it notice a node that went silent? It compares our
"quiet" scheme (only rooftop relays repeat, medical points never transmit unless they
must) with Meshtastic-style managed flooding (everyone repeats, hop limit 3).

Physics (all SCENARIO assumptions, see Scenario.galati):
  - airtime: Semtech LoRa formula (SX127x/SX126x datasheets)
  - links: log-distance path loss + per-link shadowing + per-packet fading; an EW noise
    rise worsens sensitivity dB for dB (DN-RES-3: broadband EW shortens LoRa range)
  - collisions: overlapping receptions collide unless one is >= 6 dB stronger (capture)
  - duty cycle: rolling-hour airtime budget per node, enforced (Meshtasticator doesn't)
Meshtasticator (the official simulator) is not used because it does not enforce duty cycle.

    python meshsim.py                      # quiet vs flood, 6 h, Galați scenario
    python meshsim.py --ew-noise-db 15     # same under electronic-warfare noise
    python meshsim.py --events out.jsonl   # also push delivered messages through the gateway
"""

from __future__ import annotations

import argparse
import heapq
import json
import math
import random
import sys
from dataclasses import dataclass, field
from pathlib import Path

# ---------------------------------------------------------------- radio

def airtime_ms(payload: int, sf: int = 9, bw: float = 125e3, cr: int = 1, preamble: int = 8,
               explicit_header: bool = True, crc: bool = True) -> float:
    """Semtech LoRa time on air (ms). cr=1 means coding rate 4/5."""
    ts = (2 ** sf) / bw
    de = 1 if ts > 0.016 else 0  # low data rate optimisation, mandatory above 16 ms symbols
    h = 0 if explicit_header else 1
    n = 8 + max(math.ceil((8 * payload - 4 * sf + 28 + 16 * crc - 20 * h) / (4 * (sf - 2 * de))) * (cr + 4), 0)
    return ((preamble + 4.25) + n) * ts * 1000


SENSITIVITY_DBM = {7: -123.0, 8: -126.0, 9: -129.0, 10: -132.0, 11: -134.5, 12: -137.0}  # SX1262, BW125
CAPTURE_DB = 6.0


class DutyCycle:
    """Rolling one-hour airtime budget (EU868: h1.5 868.0-868.6 MHz = 1%, h1.7 869.4-869.65 = 10%)."""

    def __init__(self, limit: float):
        self.limit = limit
        self.log: list[tuple[float, float]] = []  # (start_s, airtime_ms)
        self.peak = 0.0

    def _used(self, t: float) -> float:
        self.log = [(s, a) for s, a in self.log if s > t - 3600.0]
        return sum(a for _, a in self.log)

    def allow(self, t: float, ms: float) -> bool:
        return self._used(t) + ms <= self.limit * 3_600_000

    def record(self, t: float, ms: float) -> None:
        self.log.append((t, ms))
        self.peak = max(self.peak, self._used(t) / 3_600_000)


# ---------------------------------------------------------------- scenario

@dataclass
class Node:
    name: str
    kind: str  # gateway | relay | route | shelter | medpoint
    x: float  # metres
    y: float
    rooftop: bool = False
    alive_until: float = math.inf


@dataclass
class Scenario:
    nodes: list[Node]
    mode: str = "quiet"  # quiet | flood
    hours: float = 6.0
    seed: int = 1
    sf: int = 9
    tx_dbm: float = 14.0  # 25 mW e.r.p. h1.5 limit; used directly as EIRP in the link budget (~2.15 dB below 16.15 dBm EIRP)
    duty_limit: float = 0.01
    ew_noise_db: float = 0.0
    hop_limit: int = 3
    # Reporting periods on LoRa (s). The BLE demo uses 30 s heartbeats; on a shared 1%
    # channel that would not fit, which is one of the things this simulator shows.
    heartbeat_s: dict = field(default_factory=lambda: {"relay": 300, "route": 300, "shelter": 300})
    shelter_env_s: float = 600
    route_event_rate_h: float = 1.0
    medpoint_status_s: float = 2400  # sparse status, no heartbeat: emission discipline
    kill: tuple[str, float] | None = None  # (node, time_s): it goes silent for good
    # Header bytes added to each 28-44 B NODES-1 frame. Meshtastic's packet header is 16 B.
    mesh_header: dict = field(default_factory=lambda: {"quiet": 4, "flood": 16})

    @classmethod
    def galati(cls, mode: str = "quiet", hours: float = 6.0, seed: int = 1, ew_noise_db: float = 0.0) -> "Scenario":
        """SCENARIO layout: coordination gateway at the ISU, three rooftop relays, four
        route nodes on approach roads, two shelters, one medical point. Not real sites."""
        nodes = [
            Node("GW", "gateway", 0, 0, rooftop=True),
            Node("X1", "relay", 1800, 900, rooftop=True),
            Node("X2", "relay", -1500, 1400, rooftop=True),
            Node("X3", "relay", 400, -2000, rooftop=True),
            Node("R1", "route", 3000, 1500),
            Node("R2", "route", -2600, 2300),
            Node("R3", "route", 900, -3300),
            Node("R4", "route", 2200, -1200),
            Node("S1", "shelter", 1100, 600),
            Node("S2", "shelter", -1900, 2600),
            Node("M1", "medpoint", 2600, 2100),
        ]
        return cls(nodes=nodes, mode=mode, hours=hours, seed=seed, ew_noise_db=ew_noise_db,
                   kill=("R2", hours * 3600 / 2))


def path_loss_db(d_m: float, rooftop_link: bool) -> float:
    """Log-distance model at 868 MHz (SCENARIO): ground-ground urban n=3.5, a rooftop end n=2.7."""
    d_km = max(d_m, 10.0) / 1000.0
    return (120.0 + 27.0 * math.log10(d_km)) if rooftop_link else (128.0 + 35.0 * math.log10(d_km))


# ---------------------------------------------------------------- simulation

FRAME_BYTES = {"heartbeat": 32, "shelter_env": 44, "shelter_status": 31, "road_blocked": 30, "medpoint_status": 31}


def run(sc: Scenario, gateway_events: Path | None = None) -> dict:
    rnd = random.Random(sc.seed)
    nodes = {n.name: n for n in sc.nodes}
    if sc.kill:
        nodes[sc.kill[0]].alive_until = sc.kill[1]
    names = list(nodes)
    end = sc.hours * 3600.0

    # Static per-link shadowing (symmetric), drawn once.
    shadow = {}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            shadow[(a, b)] = shadow[(b, a)] = rnd.gauss(0, 6.0)

    # One fading draw per (transmission, receiver) so collision checks don't depend on order.
    fade: dict[tuple[int, str], float] = {}

    def rssi(tx_id: int, a: str, b: str) -> float:
        na, nb = nodes[a], nodes[b]
        d = math.hypot(na.x - nb.x, na.y - nb.y)
        key = (tx_id, b)
        if key not in fade:
            fade[key] = rnd.gauss(0, 3.0)
        return sc.tx_dbm - path_loss_db(d, na.rooftop or nb.rooftop) + shadow[(a, b)] + fade[key]

    sens = SENSITIVITY_DBM[sc.sf] + sc.ew_noise_db
    duty = {n: DutyCycle(sc.duty_limit) for n in names}
    seq = 0
    q: list = []

    def push(t, kind, **data):
        nonlocal seq
        seq += 1
        heapq.heappush(q, (t, seq, kind, data))

    # Origination schedules.
    def jit(p):
        return p * rnd.uniform(0.8, 1.2)

    for n in sc.nodes:
        if n.kind in sc.heartbeat_s:
            push(rnd.uniform(0, sc.heartbeat_s[n.kind]), "originate", node=n.name, msg="heartbeat")
        if n.kind == "shelter":
            push(rnd.uniform(0, sc.shelter_env_s), "originate", node=n.name, msg="shelter_env")
        if n.kind == "route":
            push(rnd.expovariate(sc.route_event_rate_h / 3600), "originate", node=n.name, msg="road_blocked")
        if n.kind == "medpoint":
            push(rnd.uniform(0, sc.medpoint_status_s), "originate", node=n.name, msg="medpoint_status")

    period = {"heartbeat": None, "shelter_env": sc.shelter_env_s, "medpoint_status": sc.medpoint_status_s}
    msgs: dict[int, dict] = {}  # msg id -> origin info + delivery
    seen: dict[str, set] = {n: set() for n in names}
    pending_rebroadcast: dict[tuple[str, int], bool] = {}
    on_air: list[tuple[float, float, str, int, int]] = []  # (start, end, sender, msg, tx_id)
    stats = {n: {"tx": 0, "relay_tx": 0, "airtime_ms": 0.0, "dc_dropped": 0} for n in names}
    next_msg = 0
    next_tx = 0

    def transmit(t: float, sender: str, mid: int, hops_left: int, relay: bool):
        nonlocal next_tx
        size = FRAME_BYTES[msgs[mid]["msg"]] + sc.mesh_header[sc.mode]
        ms = airtime_ms(size, sc.sf)
        if not duty[sender].allow(t, ms):
            stats[sender]["dc_dropped"] += 1
            return
        duty[sender].record(t, ms)
        stats[sender]["tx"] += 1
        stats[sender]["relay_tx"] += int(relay)
        stats[sender]["airtime_ms"] += ms
        next_tx += 1
        tx_id = next_tx
        on_air.append((t, t + ms / 1000, sender, mid, tx_id))
        push(t + ms / 1000, "rx_end", sender=sender, mid=mid, start=t, hops_left=hops_left, tx_id=tx_id)

    while q:
        t, _, kind, d = heapq.heappop(q)
        if t > end:
            break
        if kind == "originate":
            n = nodes[d["node"]]
            p = sc.heartbeat_s.get(n.kind) if d["msg"] == "heartbeat" else period.get(d["msg"])
            nxt = t + (jit(p) if p else rnd.expovariate(sc.route_event_rate_h / 3600))
            push(nxt, "originate", **d)
            if t >= n.alive_until:
                continue
            next_msg += 1
            msgs[next_msg] = {"origin": n.name, "msg": d["msg"], "t0": t, "delivered": None}
            seen[n.name].add(next_msg)
            transmit(t, n.name, next_msg, sc.hop_limit, relay=False)
        elif kind == "rx_end":
            s, mid, start, tx_id = d["sender"], d["mid"], d["start"], d["tx_id"]
            on_air[:] = [o for o in on_air if o[1] > t - 5]  # keep recent for collision checks
            for r in names:
                if r == s or t >= nodes[r].alive_until:
                    continue
                p = rssi(tx_id, s, r)
                if p < sens:
                    continue
                # Collision or half-duplex: r cannot receive while transmitting, nor if an
                # overlapping audible transmission prevents capture.
                lost = False
                for (os_, oe, osnd, omid, otx) in on_air:
                    if otx == tx_id or oe <= start or os_ >= t:
                        continue
                    if osnd == r:
                        lost = True
                        break
                    if osnd == s:
                        continue
                    po = rssi(otx, osnd, r)
                    if po >= sens and p - po < CAPTURE_DB:
                        lost = True
                        break
                if lost:
                    continue
                if nodes[r].kind == "gateway":
                    if msgs[mid]["delivered"] is None:
                        msgs[mid]["delivered"] = t
                    continue
                if mid in seen[r]:
                    # Managed flooding: hearing someone else repeat it cancels our pending repeat.
                    if sc.mode == "flood":
                        pending_rebroadcast[(r, mid)] = False
                    continue
                seen[r].add(mid)
                repeats = (sc.mode == "flood") or (sc.mode == "quiet" and nodes[r].kind == "relay")
                if repeats and d["hops_left"] > 1:
                    pending_rebroadcast[(r, mid)] = True
                    push(t + rnd.uniform(0.1, 1.5), "rebroadcast", node=r, mid=mid, hops_left=d["hops_left"] - 1)
        elif kind == "rebroadcast":
            key = (d["node"], d["mid"])
            if pending_rebroadcast.pop(key, False) and t < nodes[d["node"]].alive_until:
                transmit(t, d["node"], d["mid"], d["hops_left"], relay=True)

    return _report(sc, nodes, msgs, stats, duty, gateway_events)


def _pct(xs: list[float], p: float) -> float | None:
    if not xs:
        return None
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(p / 100 * (len(xs) - 1))))]


def _report(sc, nodes, msgs, stats, duty, gateway_events) -> dict:
    origins = [m for m in msgs.values()]
    delivered = [m for m in origins if m["delivered"] is not None]
    lat = [m["delivered"] - m["t0"] for m in delivered]
    total_tx = sum(s["tx"] for s in stats.values())
    total_air = sum(s["airtime_ms"] for s in stats.values())

    # Liveness at the gateway: silent after 3 missed heartbeats, checked every 10 s.
    end = sc.hours * 3600
    rx_times: dict[str, list[float]] = {}
    for m in delivered:
        rx_times.setdefault(m["origin"], []).append(m["delivered"])
    false_flags, periods, detect = 0, 0, None
    for name, n in nodes.items():
        hb = sc.heartbeat_s.get(n.kind)
        if hb is None:
            continue
        times = sorted(rx_times.get(name, []))
        limit = 3 * hb
        last, flagged = 0.0, False
        t = 0.0
        while t <= end:
            while times and times[0] <= t:
                last, flagged = times.pop(0), False
            if not flagged and t - last > limit:
                flagged = True
                if t >= n.alive_until:
                    if detect is None and sc.kill and name == sc.kill[0]:
                        detect = t - n.alive_until
                else:
                    false_flags += 1
            t += 10.0
        alive_s = min(end, n.alive_until)
        periods += alive_s / hb

    hours = sc.hours
    med = [s for nm, s in stats.items() if nodes[nm].kind == "medpoint"]
    med_tx_h = sum(s["tx"] for s in med) / max(len(med), 1) / hours
    med_relays = sum(s["relay_tx"] for s in med)
    beacon_s = 900  # ASSUMED reference: a Meshtastic-style node beaconing position every 15 min
    beacon_bytes = 44 + sc.mesh_header["flood"]

    report = {
        "mode": sc.mode, "hours": hours, "sf": sc.sf, "ew_noise_db": sc.ew_noise_db, "label": "SIMULATED",
        "messages": len(origins), "delivery_ratio": round(len(delivered) / max(len(origins), 1), 4),
        "latency_p50_s": _pct(lat, 50), "latency_p95_s": _pct(lat, 95),
        "tx_per_message": round(total_tx / max(len(origins), 1), 3),
        "airtime_ms_per_message": round(total_air / max(len(origins), 1), 1),
        "duty_cycle_peak": {nm: round(duty[nm].peak, 5) for nm in nodes if nodes[nm].kind != "gateway"},
        "duty_limit": {nm: sc.duty_limit for nm in nodes},
        "dc_dropped": {nm: s["dc_dropped"] for nm, s in stats.items() if s["dc_dropped"]},
        "heartbeat_s": sc.heartbeat_s,
        "silence_detect_s": detect, "killed": sc.kill[0] if sc.kill else None,
        "false_silence_rate": round(false_flags / max(periods, 1), 5),
        "medpoint": {"tx_per_hour": round(med_tx_h, 2), "relays": med_relays,
                     "airtime_s_per_hour": round(sum(s["airtime_ms"] for s in med) / 1000 / hours, 2)},
        "baseline_beacon": {"tx_per_hour": round(3600 / beacon_s, 2), "assumed_interval_s": beacon_s,
                            "airtime_s_per_hour": round(3600 / beacon_s * airtime_ms(beacon_bytes, sc.sf) / 1000, 2),
                            "note": "ASSUMED own beacons only; repeats of others' traffic come on top in flood mode"},
    }
    if gateway_events is not None:
        _feed_gateway(sc, nodes, msgs, gateway_events)
    return report


def _feed_gateway(sc, nodes, msgs, out: Path) -> None:
    """Push delivered messages through the real NODES-1 gateway path (seal -> verify -> events)."""
    import secrets
    import tempfile
    from datetime import datetime, timedelta, timezone

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gateway"))
    from frame import seal
    from gateway import Gateway, Registry

    t0 = datetime(2026, 11, 29, 10, 0, 0, tzinfo=timezone.utc)
    clock = [0.0]

    def wall():
        return (t0 + timedelta(seconds=clock[0])).isoformat(timespec="milliseconds").replace("+00:00", "Z")

    fields = {
        "heartbeat": ("heartbeat", {"uptime_s": 0}),
        "shelter_env": ("shelter_env", {"co_ppm": 4, "pm25": 12, "temp_c": 10.0, "rh": 70}),
        "road_blocked": ("road_blocked", {"edge_ref": 1}),
        "medpoint_status": ("medpoint_status", {"space_left": 3}),
    }
    ids = {name: i + 1 for i, name in enumerate(n for n in nodes if nodes[n].kind != "gateway")}
    with tempfile.TemporaryDirectory() as d:
        d = Path(d)
        (d / "keys").mkdir()
        keys = {}
        reg = []
        for name, nid in ids.items():
            keys[nid] = secrets.token_bytes(32)
            (d / "keys" / f"node{nid}_k1.key").write_text(keys[nid].hex())
            reg.append({"node_id": nid, "name": name, "kind": nodes[name].kind,
                        "heartbeat_s": sc.heartbeat_s.get(nodes[name].kind, 10 ** 9)})
        (d / "nodes.json").write_text(json.dumps({"nodes": reg}))
        gw = Gateway(Registry(d / "nodes.json", d / "keys", d / "none.json"), d / "build",
                     clock=lambda: clock[0], wallclock=wall)
        seqs = {nid: 0 for nid in ids.values()}
        delivered = sorted((m for m in msgs.values() if m["delivered"] is not None), key=lambda m: m["delivered"])
        next_check = 10.0
        for m in delivered:
            while next_check <= m["delivered"]:
                clock[0] = next_check
                gw.check_liveness()
                next_check += 10.0
            clock[0] = m["delivered"]
            nid = ids[m["origin"]]
            seqs[nid] += 1
            mt, f = fields[m["msg"]]
            if m["msg"] == "heartbeat":
                f = {"uptime_s": int(m["t0"])}
            gw.handle(seal(keys[nid], nid, 1, seqs[nid], mt, f), "meshsim")
        out.write_text((d / "build" / "node_events.jsonl").read_text())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--hours", type=float, default=6)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--ew-noise-db", type=float, default=0.0)
    ap.add_argument("--events", type=Path, help="also write delivered messages as gateway events (quiet mode)")
    a = ap.parse_args()
    for mode in ("quiet", "flood"):
        sc = Scenario.galati(mode=mode, hours=a.hours, seed=a.seed, ew_noise_db=a.ew_noise_db)
        r = run(sc, gateway_events=a.events if mode == "quiet" else None)
        print(json.dumps(r, indent=1))


if __name__ == "__main__":
    main()
