"""SITE-2-NODES: emit candidate-site drone recon requests from verified node events.

When a verified node event (gas/CO/smoke hazard, road_blocked, gnss_interference, or
node_silent) hits a node bound to a candidate site (`site` in nodes.json) or within
`radius_m` (default 300 m, SCENARIO) of a candidate in `data/out/sites.geojson`, append a
deduped recon request to `data/build/site_recon_requests.jsonl` (single writer: gateway).

Coordinates stay in `nodes.json` and `sites.geojson`, never in IFACE-2 events.
"""

from __future__ import annotations

import json
import math
from datetime import datetime
from pathlib import Path

from gateway import append_line

DEFAULT_RADIUS_M = 300.0  # SCENARIO proximity threshold (matches SITE-1)
DEDUP_WINDOW_S = 1800.0   # 30 min per (site, node, event_type) when no esc_id is present
CO_WARN_PPM = 30          # matches engine/engine.py CO_WARN and firmware config.h CO_WARN_PPM
LINK_LABEL = {"serial": "LIVE HW", "ble": "LIVE HW", "sim": "REPLAY", "meshsim": "SIMULATED"}


def _parse_ts(ts: str | None) -> float | None:
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def haversine_m(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    r = 6_371_000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(min(1.0, math.sqrt(a)))


def is_recon_event(event: dict) -> bool:
    t = event.get("type")
    if t in ("road_blocked", "gnss_interference", "node_silent"):
        return True
    if t == "shelter_env":
        if event.get("gas_alarm") or event.get("gas") or (event.get("co_ppm") or 0) >= CO_WARN_PPM:
            return True
        if (event.get("assess") or {}).get("severity", 0) >= 3:
            return True
    return False


class SiteReconTrigger:
    def __init__(self, build_dir: Path, sites_path: Path | None = None,
                 radius_m: float = DEFAULT_RADIUS_M, dedup_window_s: float = DEDUP_WINDOW_S):
        self.log = build_dir / "site_recon_requests.jsonl"
        self.sites_path = sites_path
        self.radius_m = radius_m
        self.dedup_window_s = dedup_window_s
        self.seen_esc: set[tuple[str, str]] = set()
        self.last_emitted: dict[tuple[str, str, str], float] = {}
        if self.log.exists():
            for line in self.log.read_text().splitlines():
                try:
                    rec = json.loads(line)
                    sid = rec["site_id"]
                    if rec.get("esc_id"):
                        self.seen_esc.add((sid, rec["esc_id"]))
                    t = _parse_ts(rec.get("ts"))
                    if t is not None:
                        k = (sid, rec["node"], rec["event_type"])
                        self.last_emitted[k] = max(self.last_emitted.get(k, -math.inf), t)
                except (json.JSONDecodeError, KeyError, TypeError):
                    continue

    def _nearby_sites(self, lon: float, lat: float) -> list[str]:
        if self.sites_path is None or not self.sites_path.exists():
            return []
        try:
            fc = json.loads(self.sites_path.read_text())
        except (OSError, json.JSONDecodeError):
            return []
        hits = []
        for feat in fc.get("features", []):
            geom = feat.get("geometry") or {}
            props = feat.get("properties") or {}
            if geom.get("type") != "Point" or not props.get("id"):
                continue
            coords = geom.get("coordinates") or []
            if len(coords) < 2:
                continue
            if haversine_m(lon, lat, float(coords[0]), float(coords[1])) <= self.radius_m:
                hits.append(str(props["id"]))
        return hits

    def _target_sites(self, event: dict, node: dict) -> list[str]:
        sites: list[str] = []
        explicit = event.get("site") or node.get("site")
        if explicit:
            sites.append(str(explicit))
        # Coordinates live in nodes.json only, never in IFACE-2 events.
        lon, lat = node.get("lon"), node.get("lat")
        if lon is not None and lat is not None:
            for sid in self._nearby_sites(float(lon), float(lat)):
                if sid not in sites:
                    sites.append(sid)
        return sites

    def maybe_emit(self, event: dict, node: dict, last_link: str | None = None) -> list[dict]:
        if not is_recon_event(event):
            return []
        sites = self._target_sites(event, node)
        if not sites:
            return []
        emitted = []
        assess = event.get("assess") or {}
        node_name = str(event.get("node", node.get("name", "unknown")))
        ev_type = str(event.get("type", "unknown"))
        esc_id = event.get("esc_id")
        now_ts = _parse_ts(event.get("rx_ts"))
        seq_part = f"k{event.get('key_id', 0)}-{event.get('seq', 0)}" if "seq" in event else event.get("rx_ts", "")
        link = event.get("link") or last_link
        deployed_by = event.get("deployed_by") or node.get("deployed_by")
        label = "SIMULATED" if deployed_by == "drone" else LINK_LABEL.get(link, "UNKNOWN")
        for sid in sites:
            if esc_id:
                if (sid, esc_id) in self.seen_esc:
                    continue
                self.seen_esc.add((sid, esc_id))
            else:
                key = (sid, node_name, ev_type)
                prev = self.last_emitted.get(key)
                if prev is not None and (now_ts is None or now_ts - prev < self.dedup_window_s):
                    continue
                if now_ts is not None:
                    self.last_emitted[key] = now_ts
            rec = {
                "id": f"RECON-{sid}-{node_name}-{seq_part}",
                "ts": event.get("rx_ts"),
                "site_id": sid,
                "node": node_name,
                "event_type": ev_type,
                "esc_id": esc_id,
                "severity": assess.get("severity"),
                "reasons": assess.get("reasons", []),
                "label": label,
            }
            if deployed_by:
                rec["deployed_by"] = deployed_by
            append_line(self.log, rec)
            emitted.append(rec)
        return emitted
