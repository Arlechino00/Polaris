"""DEMO-1: "Galați under attack" — 7-act live demo driver for Polaris.

    python nodes/demo/scenario.py          # interactive: press Enter between acts
    python nodes/demo/scenario.py --auto   # unattended: runs all 7 acts and exits 0

Reuses the real gateway (v2 47 B frames), engine, SITE-1/SITE-2 screening & recon,
DRONE-TRACK-1 track emitter, and CORRIDOR-1 planner, updating data/out/ atomically so
the officer console (http://127.0.0.1:5173) updates live. Each act falls back to its
data/out/sample/ file (labelled REPLAY) if its stage fails.

Civil only: no targeting, no live threat positions, and never the word "safe".
Every layer carries its label: REAL DATA, REPLAY, SCENARIO, or SIMULATED.
"""

from __future__ import annotations

import argparse
import json
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
PY = sys.executable

sys.path.insert(0, str(REPO / "nodes" / "gateway"))
try:
    from assess import Assessor  # noqa: E402
except ImportError:
    Assessor = None  # optional ML assessor when scikit-learn is not installed
from frame import seal_v2  # noqa: E402
from gateway import Gateway, Registry, append_line  # noqa: E402
from recon import SiteReconTrigger  # noqa: E402

ISU_GALATI_LAUNCH = (28.055864, 45.447872)  # OSM REAL DATA: ISU Galați station


def _say(act: str, msg: str) -> None:
    print(f"[DEMO-1 {act}] {msg}", flush=True)


def _pause(auto: bool, label: str) -> None:
    if not auto:
        try:
            input(f"  --> Press Enter for {label} ... ")
        except EOFError:
            pass


def _fallback(sample_dir: Path, out_dir: Path, names: list[str]) -> list[str]:
    copied = []
    out_dir.mkdir(parents=True, exist_ok=True)
    for name in names:
        src = sample_dir / name
        if src.exists():
            shutil.copy2(src, out_dir / name)
            copied.append(name)
    return copied


def _run_py(script: Path, args: list[str], cwd: Path = REPO) -> None:
    subprocess.run([PY, str(script), *args], cwd=cwd, check=True, capture_output=True, text=True)


def _emit_simulated_track(track_path: Path, site_id: str, target_lon: float, target_lat: float,
                          t0: datetime, time_scale: float = 15.0) -> None:
    """Emit a DRONE-TRACK-1 sortie (launch -> transit -> recon -> drop -> return -> landed)."""
    drone_track_mod = REPO / "site" / "drone_track.py"
    if drone_track_mod.exists():
        try:
            _run_py(drone_track_mod, [
                "--task", site_id,
                "--target", str(target_lon), str(target_lat),
                "--start-ts", t0.isoformat(timespec="seconds").replace("+00:00", "Z"),
                "--time-scale", str(time_scale),
                "--out", str(track_path),
            ])
            return
        except subprocess.CalledProcessError:
            pass  # fall through to lightweight built-in emitter with identical schema

    lon0, lat0 = ISU_GALATI_LAUNCH
    phases = [
        ("launch", 0.0, 0.0, 5.0, 0.0),
        ("transit", 0.35, 15.0, 60.0, 5.0),
        ("transit", 0.75, 15.0, 60.0, 10.0),
        ("recon", 1.0, 0.0, 60.0, 15.0),
        ("drop", 1.0, 0.0, 25.0, 20.0),
        ("return", 0.45, 15.0, 60.0, 25.0),
        ("landed", 0.0, 0.0, 0.0, 30.0),
    ]
    for phase, frac, spd, alt, dt_s in phases:
        rec = {
            "ts": (t0 + timedelta(seconds=dt_s)).isoformat(timespec="seconds").replace("+00:00", "Z"),
            "drone": "D1",
            "lon": round(lon0 + (target_lon - lon0) * frac, 6),
            "lat": round(lat0 + (target_lat - lat0) * frac, 6),
            "alt_m": alt,
            "heading_deg": 240.0 if frac < 1.0 else 60.0,
            "speed_ms": spd,
            "phase": phase,
            "task": site_id,
            "osnma": True,
            "label": "SIMULATED",
        }
        if time_scale > 1:
            rec["time_scale"] = time_scale
        append_line(track_path, rec)


def _find_site_coords(sites_path: Path, site_id: str) -> tuple[float, float]:
    if sites_path.exists():
        fc = json.loads(sites_path.read_text(encoding="utf-8"))
        for f in fc.get("features", []):
            if f.get("properties", {}).get("id") == site_id:
                c = f["geometry"]["coordinates"]
                return float(c[0]), float(c[1])
    return 28.045, 45.438


def run_scenario(
    auto: bool = True,
    settle_s: float = 2.0,
    build_dir: Path | None = None,
    out_dir: Path | None = None,
    ui_dir: Path | None = None,
) -> dict:
    """Execute all 7 acts of DEMO-1 and return a structured report."""
    build = build_dir or (REPO / "data" / "build")
    out = out_dir or (REPO / "data" / "out")
    ui = ui_dir or (REPO / "data" / "ui")
    sample = REPO / "data" / "out" / "sample"
    build.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    ui.mkdir(parents=True, exist_ok=True)

    events_path = build / "node_events.jsonl"
    routes_path = out / "routes.geojson"
    places_path = out / "places.geojson"
    hazard_path = out / "hazard.geojson"
    blocks_path = out / "blocks.geojson"
    sites_path = out / "sites.geojson"
    corridors_path = out / "corridors.geojson"
    track_path = out / "drone_track.jsonl"
    registry_path = ui / "registry.jsonl"

    # Start clean for this scenario run (never touching committed data/out/sample/).
    for p in (events_path, build / "gateway_state.json", build / "site_recon_requests.jsonl", track_path):
        p.unlink(missing_ok=True)

    report: dict = {"acts": [], "ok": True, "labels": ["REAL DATA", "REPLAY", "SCENARIO", "SIMULATED"]}
    t_start = time.monotonic()

    def record(act_num: int, name: str, status: str, dt: float, detail: str) -> None:
        report["acts"].append({"act": act_num, "name": name, "status": status, "s": round(dt, 2), "detail": detail})
        _say(f"ACT {act_num}", f"{name} [{status}, {dt:.2f}s]: {detail}")

    # ── ACT 1: Attack cordon + CAMF ellipse ─────────────────────────────────
    _pause(auto, "ACT 1: Attack cordon")
    t0 = time.monotonic()
    try:
        route_args = []
        if (sample / "routes.geojson").exists():
            shutil.copy2(sample / "routes.geojson", routes_path)
            route_args = ["--routes", str(routes_path)]
        _run_py(REPO / "engine" / "engine.py", ["--events", str(events_path), *route_args, "--out", str(out)])
        record(1, "Attack cordon", "live", time.monotonic() - t0,
               "SCENARIO hazard polygon written to data/out/hazard.geojson; Galileo CAMF ellipse ready")
    except Exception as e:
        _fallback(sample, out, ["hazard.geojson", "blocks.geojson", "places.geojson", "routes.geojson",
                                "assignment.json", "manifest.json"])
        record(1, "Attack cordon", "fallback (REPLAY)", time.monotonic() - t0, f"fallback: {e}")

    # ── ACT 2: Shelter alarm (S1 UNUSABLE) + officer approval + road detour ─
    _pause(auto, "ACT 2: S1 gas alarm & road detour")
    t0 = time.monotonic()
    try:
        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            keys = tdp / "keys"
            keys.mkdir()
            s1_key = secrets.token_bytes(32)
            (keys / "node1_k9.key").write_text(s1_key.hex())
            nodes_json = tdp / "nodes.json"
            nodes_json.write_text(json.dumps({
                "nodes": [{"node_id": 1, "name": "S1", "kind": "shelter", "heartbeat_s": 30},
                          {"node_id": 7, "name": "R7", "kind": "route", "heartbeat_s": 60}]
            }))
            r7_key = secrets.token_bytes(32)
            (keys / "node7_k9.key").write_text(r7_key.hex())
            gw = Gateway(Registry(nodes_json, keys, REPO / "nodes" / "gateway" / "edge_map.json"), build,
                         assessor=Assessor.trained(seed=7) if Assessor else None,
                         recon=SiteReconTrigger(build, sites_path))
            gw.handle(seal_v2(s1_key, 1, 9, 1, "shelter_env",
                              {"co_ppm": 4, "gas": False, "gas_rel": 3, "gas_alarm": False}), "sim")
            gw.handle(seal_v2(s1_key, 1, 9, 2, "shelter_env",
                              {"co_ppm": 9, "gas": True, "gas_rel": 82, "gas_alarm": True}), "sim")
            gw.handle(seal_v2(s1_key, 1, 9, 3, "shelter_env",
                              {"co_ppm": 12, "gas": True, "gas_rel": 88, "gas_alarm": True}), "sim")
            # #18: route node R7 reports the B03 approach lane blocked; the engine closes its real graph edges.
            gw.handle(seal_v2(r7_key, 7, 9, 1, "road_blocked", {"edge_ref": 1}), "sim")

        # Mark one route segment BLOCKED so engine detours around it.
        if routes_path.exists():
            rf = json.loads(routes_path.read_text(encoding="utf-8"))
            if rf.get("features"):
                rf["features"][0]["properties"]["verdict"] = "BLOCKED"
                rf["features"][0]["properties"]["label"] = "REPLAY"
                routes_path.write_text(json.dumps(rf, indent=2) + "\n", encoding="utf-8")

        _run_py(REPO / "engine" / "engine.py", [
            "--events", str(events_path), "--routes", str(routes_path), "--out", str(out),
        ])
        if not auto:
            _say("ACT 2", ">>> Presenter: click Approve evacuation on the console (S1), then press Enter <<<")
            _pause(False, "after Approve evacuation")
        record(2, "Shelters & detour", "live", time.monotonic() - t0,
               "REPLAY 47 B v2 alarm -> S1 UNUSABLE, arrivals rerouted, R1 BLOCKED, R7 road report closes R7:1"
               + (" (human approval skipped in --auto; never scripted)" if auto else " (officer approved on console)"))
    except Exception as e:
        _fallback(sample, out, ["places.geojson", "assignment.json", "routes.geojson"])
        record(2, "Shelters & detour", "fallback (REPLAY)", time.monotonic() - t0, f"fallback: {e}")

    # ── ACT 3: Satellite site screening + VIKOR ranking (SITE-1) ────────────
    _pause(auto, "ACT 3: Satellite site screening (SITE-1)")
    t0 = time.monotonic()
    try:
        _run_py(REPO / "site" / "screen.py", [
            "--candidates", str(REPO / "site" / "candidates_galati.json"),
            "--hazard", str(hazard_path),
            "--events", str(events_path),
            "--blocks", str(blocks_path),
            "--out", str(sites_path),
        ])
        fc = json.loads(sites_path.read_text(encoding="utf-8"))
        ranked = [f["properties"]["id"] for f in fc["features"] if f["properties"]["suitability"] == "RANKED"]
        excluded = [f["properties"]["id"] for f in fc["features"] if f["properties"]["suitability"] == "EXCLUDED"]
        record(3, "Satellite siting", "live", time.monotonic() - t0,
               f"SITE-1 screened {len(fc['features'])} candidates: {len(excluded)} EXCLUDED, {len(ranked)} RANKED ({', '.join(ranked)})")
    except Exception as e:
        _fallback(sample, out, ["sites.geojson"])
        record(3, "Satellite siting", "fallback (REPLAY)", time.monotonic() - t0, f"fallback: {e}")

    # ── ACT 4: Drone recon + SIMULATED sensor drops (C-004 clear, C-005 CO 45)
    _pause(auto, "ACT 4: Drone recon & sensor drop")
    t0 = time.monotonic()
    try:
        drop_t0 = datetime(2026, 11, 29, 10, 0, 0, tzinfo=timezone.utc)
        t_mid = (drop_t0 + timedelta(minutes=4)).isoformat().replace("+00:00", "Z")
        t_settled = (drop_t0 + timedelta(minutes=12)).isoformat().replace("+00:00", "Z")

        c4_lon, c4_lat = _find_site_coords(sites_path, "C-004")
        _emit_simulated_track(track_path, "C-004", c4_lon, c4_lat, drop_t0, time_scale=15.0)

        with tempfile.TemporaryDirectory() as td:
            tdp = Path(td)
            keys = tdp / "keys"
            keys.mkdir()
            k4, k5 = secrets.token_bytes(32), secrets.token_bytes(32)
            (keys / "node94_k9.key").write_text(k4.hex())
            (keys / "node95_k9.key").write_text(k5.hex())
            nodes_json = tdp / "nodes.json"
            nodes_json.write_text(json.dumps({"nodes": [
                {"node_id": 94, "name": "D4", "kind": "medpoint", "heartbeat_s": 30,
                 "deployed_by": "drone", "deployed_ts": drop_t0.isoformat().replace("+00:00", "Z"), "site": "C-004"},
                {"node_id": 95, "name": "D5", "kind": "medpoint", "heartbeat_s": 30,
                 "deployed_by": "drone", "deployed_ts": drop_t0.isoformat().replace("+00:00", "Z"), "site": "C-005"},
            ]}))
            clock_ts = [t_mid]
            gw = Gateway(Registry(nodes_json, keys, tdp / "none.json"), build,
                         wallclock=lambda: clock_ts[0],
                         assessor=Assessor.trained(seed=7) if Assessor else None,
                         recon=SiteReconTrigger(build, sites_path))
            # Mid-window clean reading on C-004 + CO 45 ppm on C-005.
            gw.handle(seal_v2(k4, 94, 9, 1, "shelter_env",
                              {"co_ppm": 3, "gas": False, "gas_rel": 4, "gas_alarm": False, "pm25": 14}), "sim")
            gw.handle(seal_v2(k5, 95, 9, 1, "shelter_env",
                              {"co_ppm": 45, "gas": False, "gas_rel": 18, "gas_alarm": False, "pm25": 16}), "sim")

            frames_path = tdp / "recon_frames.json"
            frames_path.write_text(json.dumps([
                {"site": "C-004", "ts": t_mid, "verdict": "CLEAR", "osnma": True, "label": "REPLAY"},
                {"site": "C-005", "ts": t_mid, "verdict": "CLEAR", "osnma": True, "label": "REPLAY"},
            ]))
            # Stage 4a: mid settle window (C-004 awaiting sensor settle, C-005 REJECTED).
            _run_py(REPO / "site" / "recon.py", [
                "--sites", str(sites_path), "--frames", str(frames_path),
                "--events", str(events_path), "--requests", str(build / "site_recon_requests.jsonl"),
                "--now", t_mid, "--out", str(sites_path),
            ])
            if settle_s > 0:
                _say("ACT 4", f"Accelerated settle clock: compressing 10 min settle window to {settle_s:.1f}s (SIMULATED)")
                time.sleep(settle_s)

            # Stage 4b: post-settle clean report on C-004 -> VERIFIED.
            clock_ts[0] = t_settled
            gw.handle(seal_v2(k4, 94, 9, 2, "shelter_env",
                              {"co_ppm": 3, "gas": False, "gas_rel": 4, "gas_alarm": False, "pm25": 14}), "sim")
            _run_py(REPO / "site" / "recon.py", [
                "--sites", str(sites_path), "--frames", str(frames_path),
                "--events", str(events_path), "--requests", str(build / "site_recon_requests.jsonl"),
                "--now", t_settled, "--out", str(sites_path),
            ])

        fc = json.loads(sites_path.read_text(encoding="utf-8"))
        st = {f["properties"]["id"]: f["properties"]["suitability"] for f in fc["features"]}
        record(4, "Drone recon & drop", "live", time.monotonic() - t0,
               f"SIMULATED 47 B v2 drops via real gateway: C-004={st.get('C-004')}, C-005={st.get('C-005')} (CO 45 ppm)")
    except Exception as e:
        _fallback(sample, out, ["sites_verified.geojson"])
        if (out / "sites_verified.geojson").exists():
            shutil.copy2(out / "sites_verified.geojson", sites_path)
        record(4, "Drone recon & drop", "fallback (REPLAY)", time.monotonic() - t0, f"fallback: {e}")

    # ── ACT 5: Officer approves VERIFIED site C-004 ─────────────────────────
    _pause(auto, "ACT 5: Approve site C-004")
    t0 = time.monotonic()
    try:
        c4_lon, c4_lat = _find_site_coords(sites_path, "C-004")
        if auto:
            append_line(registry_path, {
                "ts": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
                "op": "create", "id": "P-9001", "kind": "shelter", "site": "C-004",
                "data": {"name": "Site C-004", "lon": c4_lon, "lat": c4_lat, "capacity": 40},
                "by": "scenario.py (scripted)", "label": "SCENARIO",
            })
        else:
            _say("ACT 5", ">>> Presenter: open the Sites tab and click Approve site for C-004, then press Enter <<<")
            _pause(False, "after Approve site")
        _run_py(REPO / "engine" / "engine.py", [
            "--events", str(events_path), "--routes", str(routes_path),
            "--registry", str(registry_path), "--out", str(out),
        ])
        p_ids = {f["properties"].get("id") for f in json.loads(places_path.read_text(encoding="utf-8")).get("features", [])}
        if auto and "P-9001" not in p_ids:
            raise RuntimeError("P-9001 not found in places.geojson after REG-1 create")
        record(5, "Approve site", "live", time.monotonic() - t0,
               "C-004 promoted via REG-1 create (P-9001 in places.geojson)" if auto
               else "officer approved C-004 on console -> places.geojson updated")
    except Exception as e:
        record(5, "Approve site", "fallback (REPLAY)", time.monotonic() - t0, f"fallback: {e}")

    # ── ACT 6: Humanitarian corridor + live re-plan on segment block ────────
    _pause(auto, "ACT 6: Humanitarian corridor & live re-plan")
    t0 = time.monotonic()
    try:
        ep = REPO / "engine" / "corridor_endpoints.sample.json"
        _run_py(REPO / "engine" / "corridors.py", [
            "--places", str(places_path), "--routes", str(routes_path),
            "--endpoints", str(ep), "--out", str(corridors_path),
        ])
        fc1 = json.loads(corridors_path.read_text(encoding="utf-8"))
        # Block a second route segment and re-plan live.
        if routes_path.exists():
            rf = json.loads(routes_path.read_text(encoding="utf-8"))
            if len(rf.get("features", [])) > 1:
                rf["features"][1]["properties"]["verdict"] = "BLOCKED"
                rf["features"][1]["properties"]["label"] = "REPLAY"
                routes_path.write_text(json.dumps(rf, indent=2) + "\n", encoding="utf-8")
        _run_py(REPO / "engine" / "corridors.py", [
            "--places", str(places_path), "--routes", str(routes_path),
            "--endpoints", str(ep), "--out", str(corridors_path),
        ])
        fc2 = json.loads(corridors_path.read_text(encoding="utf-8"))
        record(6, "Humanitarian corridor", "live", time.monotonic() - t0,
               f"CORRIDOR-1 planned {len(fc1['features'])} -> re-planned {len(fc2['features'])} courier corridors")
    except Exception as e:
        _fallback(sample, out, ["corridors.geojson"])
        record(6, "Humanitarian corridor", "fallback (REPLAY)", time.monotonic() - t0, f"fallback: {e}")

    # ── ACT 7: Close ────────────────────────────────────────────────────────
    _pause(auto, "ACT 7: Close")
    total_s = round(time.monotonic() - t_start, 2)
    record(7, "Close", "live", 0.0,
           'Satellites pick the candidates. A drone checks the site and drops the sensor. People go in only after the sensor reports.')
    report["total_s"] = total_s
    report["live_acts"] = [a["act"] for a in report["acts"] if a["status"] == "live"]
    report["fallback_acts"] = [a["act"] for a in report["acts"] if a["status"] != "live"]
    _say("DONE", f"total={total_s}s live={report['live_acts']} fallback={report['fallback_acts']}")
    return report


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--auto", action="store_true", help="run all 7 acts unattended without pausing for Enter")
    ap.add_argument("--settle-s", type=float, default=None,
                    help="seconds to wait for accelerated settle window (default: 2.0 with --auto, 10.0 interactive)")
    ap.add_argument("--json", action="store_true", help="print final JSON summary to stdout")
    a = ap.parse_args()
    settle = a.settle_s if a.settle_s is not None else (2.0 if a.auto else 10.0)
    res = run_scenario(auto=a.auto, settle_s=settle)
    if a.json:
        print(json.dumps(res, indent=2))
    sys.exit(0 if res["ok"] else 1)


if __name__ == "__main__":
    main()
