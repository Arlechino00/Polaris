"""SITE-2-NODES: node-to-site recon trigger and SIMULATED drone-placed sensor flow."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "demo"))

from assess import Assessor  # noqa: E402
from drone_drop import simulate_drone_drop  # noqa: E402
from escalation import EscalationQueue  # noqa: E402
from frame import seal_v2  # noqa: E402
from gateway import Gateway, Registry  # noqa: E402
from recon import SiteReconTrigger  # noqa: E402


def _setup_gateway(tmp_path: Path, node_entry: dict, sites_geojson: dict | None = None,
                   clock=None, wallclock=None):
    key = bytes(range(32))
    (tmp_path / "keys").mkdir()
    (tmp_path / "keys" / f"node{node_entry['node_id']}_k1.key").write_text(key.hex())
    nodes = tmp_path / "nodes.json"
    nodes.write_text(json.dumps({"nodes": [node_entry]}))
    sites_path = None
    if sites_geojson is not None:
        sites_path = tmp_path / "sites.geojson"
        sites_path.write_text(json.dumps(sites_geojson))
    recon = SiteReconTrigger(tmp_path, sites_path=sites_path)
    kwargs = {}
    if clock is not None:
        kwargs["clock"] = clock
    if wallclock is not None:
        kwargs["wallclock"] = wallclock
    gw = Gateway(Registry(nodes, tmp_path / "keys", tmp_path / "none.json"), tmp_path,
                 assessor=Assessor.trained(seed=7),
                 escalations=EscalationQueue(tmp_path, ui_decisions=None),
                 recon=recon, **kwargs)
    return gw, key


def test_site_bound_hazard_emits_deduped_recon_and_hides_coords(tmp_path):
    gw, key = _setup_gateway(tmp_path, {
        "node_id": 7, "name": "N7", "kind": "medpoint", "heartbeat_s": 30,
        "deployed_by": "drone", "deployed_ts": "2026-11-29T10:00:00.000Z",
        "site": "C-001", "lon": 28.045, "lat": 45.438,
    })
    # Calm reading: no recon request; metadata passes through but lon/lat NEVER leak into IFACE-2.
    ev_ok = gw.handle(seal_v2(key, 7, 1, 1, "shelter_env", {"co_ppm": 3, "gas": False, "gas_alarm": False}), "sim")
    assert ev_ok["deployed_by"] == "drone" and ev_ok["site"] == "C-001" and ev_ok["deployed_ts"]
    assert "lon" not in ev_ok and "lat" not in ev_ok
    assert not (tmp_path / "site_recon_requests.jsonl").exists()

    # Hazard reading: emits one recon request for the escalation episode; repeat with same esc_id is deduped.
    gw.handle(seal_v2(key, 7, 1, 2, "shelter_env", {"co_ppm": 62, "gas": True, "gas_rel": 85, "gas_alarm": True}), "sim")
    gw.handle(seal_v2(key, 7, 1, 3, "shelter_env", {"co_ppm": 64, "gas": True, "gas_rel": 88, "gas_alarm": True}), "sim")
    recs = [json.loads(x) for x in (tmp_path / "site_recon_requests.jsonl").read_text().splitlines()]
    assert len(recs) == 1
    assert recs[0]["site_id"] == "C-001" and recs[0]["node"] == "N7" and recs[0]["deployed_by"] == "drone"
    assert recs[0]["label"] == "SIMULATED" and recs[0]["event_type"] == "shelter_env"


def test_proximity_trigger_matches_sites_geojson_and_window_expires(tmp_path):
    sites = {
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "geometry": {"type": "Point", "coordinates": [28.0450, 45.4380]},
             "properties": {"id": "C-NEAR", "kind": "medpoint"}},
            {"type": "Feature", "geometry": {"type": "Point", "coordinates": [28.0900, 45.4600]},
             "properties": {"id": "C-FAR", "kind": "shelter"}},
        ],
    }
    ts = ["2026-11-29T10:00:00.000Z"]
    gw, key = _setup_gateway(tmp_path, {
        "node_id": 8, "name": "R8", "kind": "route", "heartbeat_s": 30,
        "lon": 28.0455, "lat": 45.4382,  # ~45 m from C-NEAR, >4 km from C-FAR
    }, sites_geojson=sites, wallclock=lambda: ts[0])
    ev = gw.handle(seal_v2(key, 8, 1, 1, "road_blocked", {"edge_ref": 1}), "serial")
    assert "lon" not in ev and "lat" not in ev
    # Within 30 min window: deduped.
    ts[0] = "2026-11-29T10:05:00.000Z"
    gw.handle(seal_v2(key, 8, 1, 2, "road_blocked", {"edge_ref": 1}), "serial")
    # After 30 min window: new episode emits again.
    ts[0] = "2026-11-29T10:35:00.000Z"
    gw.handle(seal_v2(key, 8, 1, 3, "road_blocked", {"edge_ref": 1}), "serial")
    recs = [json.loads(x) for x in (tmp_path / "site_recon_requests.jsonl").read_text().splitlines()]
    assert [r["site_id"] for r in recs] == ["C-NEAR", "C-NEAR"]
    assert recs[0]["label"] == "LIVE HW"


def test_silence_uses_last_link_or_unknown(tmp_path):
    t = [0.0]
    gw, key = _setup_gateway(tmp_path, {
        "node_id": 9, "name": "S9", "kind": "shelter", "heartbeat_s": 30, "site": "C-003",
    }, clock=lambda: t[0])
    # Replay node speaks once, then goes silent -> label must be REPLAY, never LIVE HW.
    gw.handle(seal_v2(key, 9, 1, 1, "heartbeat", {"uptime_s": 5}), "sim")
    t[0] = 100.0
    gw.check_liveness()
    recs = [json.loads(x) for x in (tmp_path / "site_recon_requests.jsonl").read_text().splitlines()]
    assert len(recs) == 1 and recs[0]["event_type"] == "node_silent" and recs[0]["label"] == "REPLAY"


def test_drone_drop_simulation_uses_real_v2_gateway():
    calm = simulate_drone_drop(site_id="C-001", hazard=False)
    assert calm["label"] == "SIMULATED" and calm["frame_bytes"] == [47, 47]
    assert all(e["deployed_by"] == "drone" and e["site"] == "C-001" and e["deployed_ts"] and e["auth"] == "ok"
               and "lon" not in e and "lat" not in e for e in calm["events"])
    assert calm["recon_requests"] == []

    alarm = simulate_drone_drop(site_id="C-002", hazard=True)
    assert len(alarm["recon_requests"]) == 1 and alarm["recon_requests"][0]["site_id"] == "C-002"
