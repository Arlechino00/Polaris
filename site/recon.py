"""Evaluate drone recon and dropped-node reports for SITE-2 candidates."""

import argparse
import json
import math
import os
import re
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import engine
from engine.engine import CO_WARN, parse_ts

read_jsonl = getattr(engine, "read_jsonl", engine.read_events)
DEFAULT_REQUESTS = ROOT / "data" / "build" / "site_recon_requests.jsonl"
SCENARIO = {
    "settle": timedelta(minutes=10),
    "co_warn_ppm": min(30, CO_WARN),  # The original engine checkout uses 35 ppm.
}
SITE1_AWAITING_SENSOR = "drone frame clear; awaiting drone sensor"
DRONE_STATUS_REASON = re.compile(
    r"awaiting drone sortie|awaiting drone sensor \(\d+ min left\)|awaiting drone sensor \(settle report\)"
    r"|drone fix not authenticated|drone sensor silent|drone frame blocked|drone recon clear and sensor settled"
)


@dataclass
class Deployment:
    site: str
    at: datetime
    reported: bool = False
    last_report_at: datetime | None = None
    silent: bool = False
    hazard: str | None = None


def timestamp(value):
    parsed = parse_ts(value)
    return parsed if parsed.tzinfo is not None else parsed.replace(tzinfo=timezone.utc)


def hazard_reason(event):
    node = event["node"]
    if event.get("gas_alarm"):
        return f"gas alarm at {node}"
    co = event.get("co_ppm")
    if co is not None and co >= SCENARIO["co_warn_ppm"]:
        return f"CO {co:g} ppm at {node}"
    if event.get("smoke"):
        return f"smoke at {node}"
    if event["type"] == "gnss_interference" or event.get("gnss_interference"):
        return f"GNSS interference at {node}"
    return None


def dropped_nodes(events, now):
    reports = [(timestamp(event["rx_ts"]), event) for event in events if event.get("auth") in ("ok", "gateway")]
    reports = [report for report in reports if report[0] <= now]
    drops = {}
    for received, event in reports:
        if event.get("deployed_by") != "drone" or not event.get("site") or not event.get("deployed_ts"):
            continue
        node = event["node"]
        deployed = timestamp(event["deployed_ts"])
        if deployed <= received and (node not in drops or deployed >= drops[node].at):
            drops[node] = Deployment(event["site"], deployed)

    for received, event in sorted(reports, key=lambda report: report[0]):
        drop = drops.get(event["node"])
        if drop is None or received < drop.at:
            continue
        if event.get("deployed_by", "drone") != "drone" or event.get("site", drop.site) != drop.site:
            continue
        if event.get("deployed_ts") and timestamp(event["deployed_ts"]) != drop.at:
            continue
        if event["type"] == "node_silent":
            drop.silent = True
        elif event["type"] == "node_back":
            drop.silent = False
        else:
            drop.reported = True
            if drop.last_report_at is None or received > drop.last_report_at:
                drop.last_report_at = received
            drop.hazard = hazard_reason(event) or drop.hazard

    by_site = defaultdict(dict)
    for node, drop in drops.items():
        by_site[drop.site][node] = drop
    return by_site


def decision(frame, drops, now, require_settled_report=False):
    for drop in drops.values():
        if drop.hazard:
            return "REJECTED", drop.hazard
    if frame is None:
        return "RANKED", "awaiting drone sortie"
    if frame["verdict"] == "BLOCKED":
        return "REJECTED", "drone frame blocked"
    if frame["osnma"] is not True:
        return "RANKED", "drone fix not authenticated"
    if frame["verdict"] != "CLEAR" or not drops:
        return "RANKED", "awaiting drone sortie"

    waiting = []
    awaiting_settle_report = False
    for drop in drops.values():
        if drop.silent:
            continue
        settle_end = drop.at + SCENARIO["settle"]
        remaining = (settle_end - now).total_seconds()
        if remaining > 0:
            waiting.append(math.ceil(remaining / 60))
        elif drop.reported:
            if require_settled_report and (drop.last_report_at is None or drop.last_report_at < settle_end):
                awaiting_settle_report = True
            else:
                return "VERIFIED", "drone recon clear and sensor settled"
    if waiting:
        return "RANKED", f"awaiting drone sensor ({min(waiting)} min left)"
    if awaiting_settle_report:
        return "RANKED", "awaiting drone sensor (settle report)"
    return "RANKED", "drone sensor silent"


def queue_sites(sites, requests, drops, now):
    queue = {}
    seen = set()
    for request in requests:
        if request["id"] in seen or timestamp(request["ts"]) > now:
            continue
        seen.add(request["id"])
        site = request["site_id"]
        if site in sites:
            queue[site] = None

    def vikor_key(site):
        q = sites[site].get("vikor_q")
        return (math.inf if q is None else q, site)

    ranked = (site for site, props in sites.items() if props["suitability"] == "RANKED" and site not in drops)
    for site in sorted(ranked, key=vikor_key):
        queue[site] = None
    for rank, site in enumerate(queue, start=1):
        sites[site]["drone_rank"] = rank


def evaluate(sites, frames, events, requests, now, require_settled_report=False):
    """Return a GeoJSON snapshot evaluated against information available at now."""
    now = timestamp(now)
    latest = {}
    for frame in frames:
        at = timestamp(frame["ts"])
        site = frame["site"]
        if at <= now and (site not in latest or at >= latest[site][0]):
            latest[site] = (at, frame)

    drops = dropped_nodes(events, now)
    eligible_sites = {}
    features = []
    for feature in sites["features"]:
        props = {**feature["properties"], "drone_rank": None}
        site = props["id"]
        features.append({**feature, "properties": props})
        if props["suitability"] in ("EXCLUDED", "REJECTED"):
            continue
        eligible_sites[site] = props
        frame = latest[site][1] if site in latest else None
        nodes = drops.get(site, {})
        evidence = list(props["evidence"])
        if frame is not None and "DRONE" not in evidence:
            evidence.append("DRONE")
        if nodes and "NODE" not in evidence:
            evidence.append("NODE")
        suitability, reason = decision(frame, nodes, now, require_settled_report=require_settled_report)
        sensor_outcome_known = suitability != "RANKED" or reason == "drone sensor silent"
        reasons = [
            existing for existing in props["reasons"]
            if not DRONE_STATUS_REASON.fullmatch(existing)
            and not (sensor_outcome_known and existing == SITE1_AWAITING_SENSOR)
        ]
        props.update(
            suitability=suitability,
            reasons=[*reasons, reason],
            evidence=evidence,
            nodes=list(dict.fromkeys([*props["nodes"], *nodes])),
        )

    queue_sites(eligible_sites, requests, drops, now)
    return {**sites, "features": features}


def write_atomic(path, result):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                            prefix=f".{path.name}.", suffix=".tmp", delete=False) as temp:
        tmp = Path(temp.name)
        try:
            json.dump(result, temp, indent=2, ensure_ascii=False)
            temp.write("\n")
            temp.close()
            os.replace(tmp, path)
        finally:
            temp.close()
            tmp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sites", type=Path, required=True)
    parser.add_argument("--frames", type=Path, required=True)
    parser.add_argument("--events", type=Path, required=True)
    parser.add_argument("--requests", type=Path, default=DEFAULT_REQUESTS)
    parser.add_argument("--now", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    sites = json.loads(args.sites.read_text(encoding="utf-8"))
    frames = json.loads(args.frames.read_text(encoding="utf-8"))
    result = evaluate(sites, frames, read_jsonl(args.events), read_jsonl(args.requests), args.now)
    write_atomic(args.out, result)


if __name__ == "__main__":
    main()
