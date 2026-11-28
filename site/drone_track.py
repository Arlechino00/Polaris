"""DRONE-TRACK-1: 1 Hz append-only track producer for our civil recon drone.

Writes fixes to data/out/drone_track.jsonl (one writer, append-only) following the
agreed DRONE-TRACK-1 schema:
    {"ts", "drone", "lon", "lat", "alt_m", "heading_deg", "speed_ms",
     "phase", "task", "osnma", "label", ...}

When time_scale > 1, includes `"time_scale": <value>` on every fix so the console
tags sped-up demo sorties explicitly (e.g. "x10").

Civil scope (FIELD-1): this models our own recon drone only, never a tracked threat.
"""

import argparse
import json
import math
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path


# ISU Galati (OpenStreetMap, amenity=fire_station, REAL DATA)
DEFAULT_LAUNCH = (28.055864, 45.447872)
DEFAULT_DRONE_ID = "D1"
DEFAULT_CRUISE_MS = 15.0
DEFAULT_ALT_M = 60.0
DEFAULT_HOVER_S = 20
DEFAULT_DROP_S = 5
DEFAULT_LAUNCH_S = 6
DEFAULT_LAND_S = 6


def _parse_ts(value):
    if value is None:
        return datetime.now(timezone.utc)
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _distance_bearing_m(lon1, lat1, lon2, lat2):
    """Return (distance_m, bearing_deg) using local equirectangular approximation."""
    mean_lat = math.radians(0.5 * (lat1 + lat2))
    dx = (lon2 - lon1) * 111_320.0 * math.cos(mean_lat)
    dy = (lat2 - lat1) * 110_574.0
    dist = math.hypot(dx, dy)
    bearing = (math.degrees(math.atan2(dx, dy)) + 360.0) % 360.0
    return dist, bearing


def build_sortie_fixes(
    target_lon,
    target_lat,
    task,
    *,
    launch=DEFAULT_LAUNCH,
    drone=DEFAULT_DRONE_ID,
    start_ts=None,
    cruise_ms=DEFAULT_CRUISE_MS,
    alt_m=DEFAULT_ALT_M,
    hover_s=DEFAULT_HOVER_S,
    drop_s=DEFAULT_DROP_S,
    osnma=True,
    label="SIMULATED",
    time_scale=1.0,
    include_drop=True,
):
    """Generate 1 Hz sortie fixes and return (fixes, metadata) with exact drop_ts.

    Phases: launch -> transit -> recon -> [drop] -> return -> landed.
    """
    t0 = _parse_ts(start_ts)
    launch_lon, launch_lat = float(launch[0]), float(launch[1])
    target_lon, target_lat = float(target_lon), float(target_lat)
    dist_m, out_heading = _distance_bearing_m(launch_lon, launch_lat, target_lon, target_lat)
    ret_heading = (out_heading + 180.0) % 360.0
    transit_s = max(1, int(math.ceil(dist_m / max(cruise_ms, 0.1))))

    fixes = []
    sec = 0
    drop_ts = None

    def add_fix(lon, lat, alt, heading, speed, phase):
        nonlocal sec
        fix = {
            "ts": _iso(t0 + timedelta(seconds=sec)),
            "drone": drone,
            "lon": round(lon, 6),
            "lat": round(lat, 6),
            "alt_m": round(alt, 1),
            "heading_deg": round(heading, 1),
            "speed_ms": round(speed, 1),
            "phase": phase,
            "task": task,
            "osnma": bool(osnma),
            "label": label,
        }
        if time_scale and float(time_scale) > 1.0:
            ts_val = int(time_scale) if float(time_scale).is_integer() else round(float(time_scale), 2)
            fix["time_scale"] = ts_val
        fixes.append(fix)
        sec += 1
        return fix

    # 1. Launch climb at ISU Galati / staging point
    for i in range(1, DEFAULT_LAUNCH_S + 1):
        frac = i / DEFAULT_LAUNCH_S
        add_fix(launch_lon, launch_lat, alt_m * frac, out_heading, 0.0, "launch")

    # 2. Transit to candidate site
    for i in range(1, transit_s + 1):
        frac = i / transit_s
        lon = launch_lon + (target_lon - launch_lon) * frac
        lat = launch_lat + (target_lat - launch_lat) * frac
        add_fix(lon, lat, alt_m, out_heading, cruise_ms, "transit")

    # 3. Recon hover
    for i in range(int(hover_s)):
        heading = (out_heading + i * 18.0) % 360.0
        add_fix(target_lon, target_lat, alt_m, heading, 0.0, "recon")

    # 4. Sensor drop (optional; default True for SITE-2 recon + sensor drop)
    if include_drop and int(drop_s) > 0:
        for i in range(int(drop_s)):
            alt = max(15.0, alt_m * (1.0 - 0.5 * (i + 1) / drop_s))
            fix = add_fix(target_lon, target_lat, alt, out_heading, 0.0, "drop")
            if i == int(drop_s) - 1:
                drop_ts = fix["ts"]

    # 5. Return to launch
    for i in range(1, transit_s + 1):
        frac = i / transit_s
        lon = target_lon + (launch_lon - target_lon) * frac
        lat = target_lat + (launch_lat - target_lat) * frac
        add_fix(lon, lat, alt_m, ret_heading, cruise_ms, "return")

    # 6. Descend and landed
    for i in range(1, DEFAULT_LAND_S):
        frac = 1.0 - i / DEFAULT_LAND_S
        add_fix(launch_lon, launch_lat, alt_m * frac, ret_heading, 0.0, "return")
    add_fix(launch_lon, launch_lat, 0.0, ret_heading, 0.0, "landed")

    meta = {
        "drone": drone,
        "task": task,
        "launch": [launch_lon, launch_lat],
        "target": [target_lon, target_lat],
        "distance_m": round(dist_m, 1),
        "drop_ts": drop_ts,
        "start_ts": fixes[0]["ts"],
        "end_ts": fixes[-1]["ts"],
        "fix_count": len(fixes),
        "time_scale": time_scale,
    }
    return fixes, meta


def append_fixes(out_path, fixes, *, live=False, time_scale=1.0, on_drop=None):
    """Append fixes to out_path (one writer, line-buffered). Optional on_drop(fix) callback."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sleep_s = (1.0 / max(float(time_scale), 0.1)) if live else 0.0
    drop_emitted = False
    with out_path.open("a", encoding="utf-8", newline="\n") as fh:
        for idx, fix in enumerate(fixes):
            fh.write(json.dumps(fix, ensure_ascii=False) + "\n")
            fh.flush()
            if on_drop and fix["phase"] == "drop" and not drop_emitted:
                # Fire callback on the last drop fix so deployed_ts matches meta["drop_ts"]
                next_phase = fixes[idx + 1]["phase"] if idx + 1 < len(fixes) else None
                if next_phase != "drop":
                    on_drop(fix)
                    drop_emitted = True
            if sleep_s > 0.0 and idx + 1 < len(fixes):
                time.sleep(sleep_s)


def _lookup_target(sites_path, task):
    data = json.loads(Path(sites_path).read_text(encoding="utf-8"))
    if "features" in data:
        for feat in data["features"]:
            if feat["properties"].get("id") == task:
                lon, lat = feat["geometry"]["coordinates"]
                return float(lon), float(lat)
    elif "candidates" in data:
        for cand in data["candidates"]:
            if cand.get("id") == task:
                return float(cand["lon"]), float(cand["lat"])
    raise ValueError(f"Target {task!r} not found in {sites_path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", required=True, help="Target site or route ID (e.g. C-004)")
    parser.add_argument("--sites", type=Path, help="sites.geojson or candidates JSON to look up --task coordinates")
    parser.add_argument("--target", type=float, nargs=2, metavar=("LON", "LAT"),
                        help="Explicit target lon lat (alternative to --sites)")
    parser.add_argument("--launch", type=float, nargs=2, default=list(DEFAULT_LAUNCH),
                        metavar=("LON", "LAT"), help="Launch lon lat (default: ISU Galati OSM)")
    parser.add_argument("--drone", default=DEFAULT_DRONE_ID)
    parser.add_argument("--start-ts", default=None, help="ISO-8601 UTC start timestamp")
    parser.add_argument("--speed", type=float, default=DEFAULT_CRUISE_MS, help="Cruise speed in m/s")
    parser.add_argument("--alt", type=float, default=DEFAULT_ALT_M, help="Cruise altitude in m")
    parser.add_argument("--hover", type=int, default=DEFAULT_HOVER_S, help="Recon hover seconds")
    parser.add_argument("--drop", type=int, default=DEFAULT_DROP_S, help="Sensor drop seconds (0 to skip)")
    parser.add_argument("--no-osnma", action="store_true", help="Mark fix as osnma=false")
    parser.add_argument("--label", default="SIMULATED", choices=("SIMULATED", "REPLAY"))
    parser.add_argument("--time-scale", type=float, default=1.0,
                        help="Playback speedup factor (>1 writes time_scale field on each fix)")
    parser.add_argument("--live", action="store_true", help="Sleep 1/time_scale s between fixes")
    parser.add_argument("--out", type=Path, default=Path("data/out/drone_track.jsonl"))
    args = parser.parse_args()

    if args.target:
        target_lon, target_lat = args.target
    elif args.sites:
        target_lon, target_lat = _lookup_target(args.sites, args.task)
    else:
        parser.error("Provide either --target LON LAT or --sites PATH")

    fixes, meta = build_sortie_fixes(
        target_lon,
        target_lat,
        args.task,
        launch=tuple(args.launch),
        drone=args.drone,
        start_ts=args.start_ts,
        cruise_ms=args.speed,
        alt_m=args.alt,
        hover_s=args.hover,
        drop_s=args.drop,
        osnma=not args.no_osnma,
        label=args.label,
        time_scale=args.time_scale,
        include_drop=args.drop > 0,
    )
    append_fixes(args.out, fixes, live=args.live, time_scale=args.time_scale)
    print(
        f"Appended {meta['fix_count']} fixes for {meta['drone']} -> {meta['task']} "
        f"({meta['distance_m']} m, drop_ts={meta['drop_ts']}) to {args.out.as_posix()}"
    )


if __name__ == "__main__":
    main()
