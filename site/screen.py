"""SITE-1: screen fictional shelter and medical tent sites in Galati."""

import argparse
import json
import math
import sys
from collections import Counter
from datetime import timedelta
from pathlib import Path

import numpy as np
from shapely.geometry import Point, shape

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine.engine import WALK_KMH, line_min, parse_ts, walk_min, walk_model


NODE_RADIUS_M = 300  # SCENARIO
RECENT = timedelta(minutes=15)  # SCENARIO replay window
CO_WARN = 30  # SITE-1 threshold, also used by the IFACE-2 gateway
MAX_SLOPE = 0.15
MAX_WALK_MIN = 20  # SCENARIO, the engine's sample walking limit
UNKNOWN_SENSOR_COST = 0.5
STABILITY_DRAWS = 1000
STABILITY_SEED = 42


def vikor(costs):
    """Score four [0, 1] cost criteria with equal weights and v=0.5."""
    weighted = np.asarray(costs, dtype=float) * 0.25
    utility = weighted.sum(axis=1)
    regret = weighted.max(axis=1)
    # The worst possible utility and regret are 1 and 0.25 for every candidate set.
    return 0.5 * utility + 0.5 * regret / 0.25


def vikor_stability(costs, warning_penalties=None, draws=STABILITY_DRAWS, seed=STABILITY_SEED):
    """Return (rank_first_pct, top2_pct) arrays over Dirichlet(1,1,1,1) weight draws (DN-RES-4)."""
    cost_arr = np.asarray(costs, dtype=float)
    n_sites = cost_arr.shape[0]
    if n_sites == 0:
        return [], []
    if n_sites == 1:
        return [100], [100]
    penalties = np.zeros(n_sites, dtype=float) if warning_penalties is None else np.asarray(warning_penalties, dtype=float)
    rng = np.random.default_rng(seed)
    weights = rng.dirichlet(np.ones(cost_arr.shape[1]), size=draws)  # (draws, 4)
    # weighted shape: (draws, n_sites, 4)
    weighted = weights[:, None, :] * cost_arr[None, :, :]
    utility = weighted.sum(axis=2)
    w_max = weights.max(axis=1)[:, None]
    regret = weighted.max(axis=2) / np.where(w_max > 0, w_max, 1.0)
    q = 0.5 * utility + 0.5 * regret + penalties[None, :]
    order = np.argsort(q, axis=1, kind="stable")
    first_counts = np.bincount(order[:, 0], minlength=n_sites)
    top2_counts = np.bincount(order[:, :min(2, n_sites)].ravel(), minlength=n_sites)
    first_pct = [int(round(100.0 * c / draws)) for c in first_counts]
    top2_pct = [int(round(100.0 * c / draws)) for c in top2_counts]
    return first_pct, top2_pct


def exclusion(candidate, hazard, point):
    reasons, evidence = [], []
    if any(polygon.covers(Point(point)) for polygon in hazard):
        reasons.append("inside hazard polygon")
    if candidate.get("ems_inside") is not None:
        evidence.append("EMS")
        if candidate["ems_inside"]:
            reasons.append("inside EMS footprint")
    water = candidate.get("s1_water")
    if water is not None:
        evidence.append("S1")
        if water >= 0.5:
            reasons.append(f"S1 water {water:g}")
    slope = candidate.get("slope")
    low = candidate.get("dem_low")
    if slope is not None or low is not None:
        evidence.append("DEM")
    if low:
        reasons.append("low DEM terrain")
    if slope is not None and slope > MAX_SLOPE:
        reasons.append(f"slope {slope:g} exceeds {MAX_SLOPE:g}")
    return reasons, evidence


def event_matches(candidate, event, places):
    lon, lat = event.get("lon"), event.get("lat")
    if lon is None or lat is None:
        location = places.get(event["node"])
        if location is None:
            return event.get("site") == candidate["id"]
        lon, lat = location
    meters = line_min(candidate, {"lon": lon, "lat": lat}) * WALK_KMH * 1000 / 60
    return meters <= NODE_RADIUS_M or math.isclose(meters, NODE_RADIUS_M)


def sensor_costs(candidate, events, places, now, props):
    matched = [(ts, e) for ts, e in events if event_matches(candidate, e, places)]
    props["nodes"] = sorted({e["node"] for _, e in matched})
    if not matched:
        props["reasons"].append("not sensed")
        return UNKNOWN_SENSOR_COST, 1.0, 0.0

    last_observation = None
    gas_alarms, smoke, interference, peak_co = set(), set(), set(), {}
    for ts, event in matched:
        if now - ts > RECENT:
            continue
        node, co = event["node"], event.get("co_ppm")
        gas_alarm = event.get("gas_alarm")
        if event["type"] == "gas_alarm" or gas_alarm is True:
            gas_alarms.add(node)
            gas_alarm = True
        smoke_detected = True if event["type"] == "smoke" else event.get("smoke")
        if smoke_detected is True:
            smoke.add(node)
        gnss = event["type"] == "gnss_interference"
        if gnss:
            interference.add(node)
        if co is not None and co >= CO_WARN:
            peak_co[node] = max(co, peak_co.get(node, co))
        if co is not None or gas_alarm is not None or smoke_detected is not None or gnss:
            last_observation = ts

    if last_observation is None:
        props["reasons"].append("no recent sensor readings")
        return UNKNOWN_SENSOR_COST, 1.0, 0.0

    props["evidence"].append("NODE")
    reasons = props["reasons"]
    reasons.extend(f"gas alarm at {node}" for node in sorted(gas_alarms))
    reasons.extend(f"CO {co:g} ppm at {node}" for node, co in sorted(peak_co.items()))
    reasons.extend(f"smoke at {node}" for node in sorted(smoke))
    reasons.extend(f"GNSS interference at {node}" for node in sorted(interference))
    if gas_alarms:
        props["suitability"] = "REJECTED"
    alerts = len(peak_co) + len(smoke) + len(interference)
    # Add the full base VIKOR range so a warning cannot be offset by better access or fresher data.
    return min(alerts / 3, 1.0), (now - last_observation) / RECENT, float(bool(alerts))


def apply_drone(drone, props):
    if drone is None:
        return
    props["evidence"].append("DRONE")
    verdict = drone.get("verdict")
    if drone.get("osnma") is not True:
        props["reasons"].append("drone fix not authenticated")
    elif verdict in ("CLEAR", "VERIFIED"):
        props["reasons"].append("drone frame clear; awaiting drone sensor")
    elif verdict == "REJECTED":
        props["suitability"] = verdict
        props["reasons"].append("drone inspection rejected site")



def screen_sites(candidates, hazard, events, blocks, places=None):
    hazard = [shape(f["geometry"]) for f in hazard]
    block_centers = []
    for block in blocks:
        if (block["properties"].get("pop") or 0) > 0:
            center = shape(block["geometry"]).centroid
            block_centers.append({"lon": center.x, "lat": center.y})
    places = {} if places is None else places
    events = sorted(
        ((parse_ts(e["rx_ts"]), e) for e in events if e.get("auth") == "ok"),
        key=lambda observation: observation[0],
    )
    now = events[-1][0] if events else None
    features, remaining, costs, warning_penalties = [], [], [], []
    for candidate in candidates:
        lon, lat = candidate["lon"], candidate["lat"]
        reasons, evidence = exclusion(candidate, hazard, (lon, lat))
        kind = candidate["kind"]
        has_real_data = bool(
            candidate.get("location_source") or candidate.get("dem_source") or candidate.get("s1_source")
        )
        props = {
            "id": candidate["id"], "kind": kind,
            "suitability": "EXCLUDED" if reasons else "RANKED",
            "rank": None, "vikor_q": None, "rank_first_pct": None, "top2_pct": None,
            "reasons": reasons, "evidence": evidence,
            "nodes": [], "drone_rank": None, "capacity": candidate["capacity"],
            "source": "OSM + Copernicus (REAL DATA); capacity SCENARIO" if has_real_data else "SCENARIO",
            "label": "REAL DATA" if has_real_data else "SCENARIO",
            "visibility": {"shelter": "public", "medpoint": "officer"}[kind],
        }
        for meta_key in ("name", "osm_id", "osm_type", "location_source", "dem_source", "s1_source", "ems_source"):
            if candidate.get(meta_key) is not None:
                props[meta_key] = candidate[meta_key]
        features.append({
            "type": "Feature", "geometry": {"type": "Point", "coordinates": [lon, lat]},
            "properties": props,
        })
        if reasons:
            continue

        sensor, freshness, warning_penalty = sensor_costs(candidate, events, places, now, props)
        slope = candidate.get("slope")
        if slope is None or candidate.get("dem_low") is None:
            terrain = 1.0
            reasons.append("DEM terrain data incomplete")
        else:
            terrain = max(0.0, slope / MAX_SLOPE)
        reasons.append("hazard-excluded / terrain-screened")
        if props["suitability"] == "REJECTED":
            continue

        walk = min((walk_min(block, candidate) for block in block_centers), default=math.inf)
        remaining.append((props, candidate.get("drone")))
        costs.append((min(walk / MAX_WALK_MIN, 1.0), terrain, sensor, freshness))
        warning_penalties.append(warning_penalty)

    if remaining:
        scores = vikor(costs) + warning_penalties
        first_pct, top2_pct = vikor_stability(costs, warning_penalties)
        for (props, _), f_pct, t2_pct in zip(remaining, first_pct, top2_pct, strict=True):
            props["rank_first_pct"] = f_pct
            props["top2_pct"] = t2_pct
        ranked = sorted(zip(scores, remaining, strict=True), key=lambda item: (item[0], item[1][0]["id"]))
        for rank, (score, (props, drone)) in enumerate(ranked, start=1):
            props.update(rank=rank, vikor_q=round(float(score), 6))
            apply_drone(drone, props)
        queue = [props for _, (props, _) in ranked if props["suitability"] == "RANKED"]
        queue.sort(key=lambda props: bool(props["nodes"]))  # stable sort preserves VIKOR order within each group
        for drone_rank, props in enumerate(queue, start=1):
            props["drone_rank"] = drone_rank
    return {"type": "FeatureCollection", "features": features}


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("candidates", "hazard", "events", "blocks", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()

    # Legacy IFACE-2 samples identify fixed nodes by their place ID.
    places_path = args.blocks.with_name("places.geojson")
    places = {}
    if places_path.is_file():
        places = {f["properties"]["id"]: f["geometry"]["coordinates"]
                  for f in load_json(places_path)["features"] if f["geometry"]["type"] == "Point"}
    with args.events.open(encoding="utf-8") as stream:
        output = screen_sites(
            load_json(args.candidates)["candidates"], load_json(args.hazard)["features"],
            (json.loads(line) for line in stream if line.strip()),
            load_json(args.blocks)["features"], places,
        )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    tmp = args.out.with_name(args.out.name + ".tmp")  # atomic like every IFACE-3 file: the console never reads half a file
    tmp.write_text(json.dumps(output, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    tmp.replace(args.out)
    counts = Counter(feature["properties"]["suitability"] for feature in output["features"])
    summary = ", ".join(f"{counts[state]} {state}" for state in ("EXCLUDED", "RANKED", "REJECTED"))
    print(f"Wrote {args.out.as_posix()} ({summary}) using {walk_model()}")


if __name__ == "__main__":
    main()
