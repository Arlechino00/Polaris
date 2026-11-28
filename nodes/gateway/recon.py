"""SITE-2-NODES: emit candidate-site drone recon requests from verified node events.

When a verified node event (gas/CO/smoke hazard, road_blocked, gnss_interference, or
node_silent) hits a node bound to a candidate site (`site` in nodes.json) or within
`radius_m` (default 300 m, SCENARIO) of a candidate in `data/out/sites.geojson`, append a
deduped recon request to `data/build/site_recon_requests.jsonl` (single writer: gateway).
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from gateway import append_line

DEFAULT_RADIUS_M = 300.0  # SCENARIO proximity threshold (matches SITE-1)
LINK_LABEL = {"serial": "LIVE HW", "ble": "LIVE HW", "sim": "REPLAY", "meshsim": "SIMULATED"}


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
        if event.get("gas_alarm") or event.get("gas") or (event.get("co_ppm") or 0) >= 30:
            return True
        if (event.get("assess") or {}).get("severity", 0) >= 3:
            return True
    return False


class SiteReconTrigger:
    def __init__(self, build_dir: Path, sites_path: Path | None = None, radius_m: float = DEFAULT_RADIUS_M):
        self.log = build_dir / "site_recon_requests.jsonl"
        self.sites_path = sites_path
        self.radius_m = radius_m
        self.seen: set[tuple[str, str, str]] = set()
        if self.log.exists():
            for line in self.log.read_text().splitlines():
                try:
                    rec = json.loads(line)
                    self.seen.add((rec["site_id"], rec["node"], rec["event_type"]))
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
        lon = event.get("lon", node.get("lon"))
        lat = event.get("lat", node.get("lat"))
        if lon is not None and lat is not None:
            for sid in self._nearby_sites(float(lon), float(lat)):
                if sid not in sites:
                    sites.append(sid)
        return sites

    def maybe_emit(self, event: dict, node: dict) -> list[dict]:
        if not is_recon_event(event):
            return []
        sites = self._target_sites(event, node)
        if not sites:
            return []
        emitted = []
        assess = event.get("assess") or {}
        node_name = str(event.get("node", node.get("name", "unknown")))
        ev_type = str(event.get("type", "unknown"))
        seq_part = f"k{event.get('key_id', 0)}-{event.get('seq', 0)}" if "seq" in event else event.get("rx_ts", "")
        link = event.get("link")
        deployed_by = event.get("deployed_by") or node.get("deployed_by")
        label = "SIMULATED" if deployed_by == "drone" else LINK_LABEL.get(link, "LIVE HW" if event.get("auth") == "gateway" else "REPLAY")
        for sid in sites:
            key = (sid, node_name, ev_type)
            if key in self.seen:
                continue
            self.seen.add(key)
            rec = {
                "id": f"RECON-{sid}-{node_name}-{seq_part}",
                "ts": event.get("rx_ts"),
                "site_id": sid,
                "node": node_name,
                "event_type": ev_type,
                "esc_id": event.get("esc_id"),
                "severity": assess.get("severity"),
                "reasons": assess.get("reasons", []),
                "label": label,
            }
            if deployed_by:
                rec["deployed_by"] = deployed_by
            append_line(self.log, rec)
            emitted.append(rec)
        return emitted
